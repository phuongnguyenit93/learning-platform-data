# Mapping Responses to DTOs Instead of Passing Maps Through the Application

## Lesson Objectives

When using **Spring Vault**, a Java application often receives secrets from HashiCorp Vault as a `VaultResponse`, where the `data` field is a `Map<String, Object>`. This reading approach is convenient for exploring the API, but if you pass that `Map` from the Vault integration layer through services, HTTP clients, and business classes, each layer ends up extracting keys, casting values, and guessing the data structure on its own. A typo in a key name or a secret schema change might only surface at runtime.

The solution is to **map the response to a typed DTO right at the integration boundary**, validate it, and then pass a well-defined configuration object into the application. Here, DTO stands for *Data Transfer Object*: a data structure describing the fields to exchange, not an object managing tokens, leases, or the entire Vault response.

After this lesson, you will be able to:

1. Explain why `Map<String, Object>` should stop at the integration layer rather than leaking into business code.
2. Distinguish `VaultResponse`, `VaultResponseSupport<T>`, secret-holding DTOs, and validated configuration objects.
3. Read KV v2 secrets into DTOs using `VaultKeyValueOperations.get(path, Class<T>)`.
4. Design DTOs with nested fields, collections, and nullable types to catch missing configuration.
5. Place validation and error handling at the proper boundary while avoiding leaking tokens, passwords, or API keys in logs.
6. Test behavior when Vault data is missing, mistyped, undergoes schema changes, or requires rotation.

> **Context:** This lesson belongs to the **Data Mapping** chapter of the `SPRING_VAULT` module. The module covers accessing Vault from Java via `VaultTemplate`, workload-based authentication, and Vault policies, as well as KV, token/lease lifecycle, Transit, PKI, error handling, observability, and integration testing. In this lesson, connectivity, authentication, and secret read policies are assumed to be configured properly. We focus on the data boundary in Java.

## 1. The Problem with Passing `Map<String, Object>` Across the Application

Suppose a payment service reads a KV v2 secret with the following business payload:

```json
{
  "apiKey": "<secret-value>",
  "endpoint": "https://payments.internal.example/api",
  "timeoutSeconds": 15,
  "retry": {
    "maxAttempts": 3
  },
  "regions": ["ap-southeast-1", "eu-west-1"]
}
```

The application might read the data section into a `Map` and pass it along:

```java
// Example of an organization pattern that needs improvement.
Map<String, Object> secretData = response.getRequiredData();
paymentService.initialize(secretData);
```

Inside `PaymentService`, one developer writes:

```java
String endpoint = (String) secretData.get("endpoint");
Integer timeout = (Integer) secretData.get("timeoutSeconds");
```

Another class reads `retry.maxAttempts` by casting into a `Map<String, Object>`. Several bugs can occur:

- Misspelling `timeoutSeconds` as `timeOutSeconds`: `Map.get(...)` returns `null`, and the compiler does not catch it.
- The timeout value is deserialized as a `Long` or `String`: casting to `Integer` fails or masks unexpected behavior.
- `retry` is missing or is a string: casting and nested access can cause a `NullPointerException` or `ClassCastException`.
- Multiple classes choose different default timeouts, producing inconsistent behavior.
- `Map.toString()` or logging an internal request can expose `apiKey`.
- Business logic becomes coupled to Vault paths, key names, and response structures, making it harder to swap in another configuration source during testing.

The biggest issue is not `Map` itself: it is a reasonable structure for dynamic data. The issue is the **lack of a typed contract and a single owner responsible for validating data**. When the schema is clear, a DTO centralizes mapping and validation in one place.

### Comparing the Two Data Flows

```text
Passing a Map across the application:
Vault → VaultResponse → Map<String, Object>
                           ├── PaymentService casts manually
                           ├── HttpClientFactory reads keys directly
                           └── RetryPolicyService traverses nested Maps

Mapping at the boundary:
Vault → VaultResponseSupport<PaymentSecretDto>
                           └── validate + convert
                                 └── PaymentGatewaySettings (typed, validated)
                                       ├── PaymentService
                                       └── HttpClientFactory
```

In the second flow, only the adapter layer knows that the secret came from KV v2. Business components receive an explicit Java contract. Changing the Vault path or KV read mechanism no longer forces changes to the public APIs of business classes.

## 2. Four Object Roles to Distinguish

Spring Vault defines response types in the `org.springframework.vault.support` package:

| Object | Role | Where Should It Appear? |
|---|---|---|
| `VaultResponse` | Response whose `data` payload is `Map<String, Object>`; suited for untyped operations | Vault integration layer, adapter |
| `VaultResponseSupport<T>` | Response whose `data` payload has type `T`; still carries response metadata like request ID/lease when provided by the endpoint | Vault integration layer, adapter |
| `PaymentSecretDto` (custom) | Holds only the business fields stored by Vault, e.g., `apiKey`, `timeoutSeconds`, `retry` | Configuration mapping layer |
| `PaymentGatewaySettings` (custom) | Validated and normalized Java object for application use | Components requiring validated configuration |

Generic types express this relationship:

```java
// Illustrates the type relationship; not a declaration to add to your project.
class VaultResponseSupport<T> { /* getData() returns T */ }
class VaultResponse extends VaultResponseSupport<Map<String, Object>> {}
```

This leads to two reading styles:

```java
VaultResponse raw = kv.get("payment/gateway");
Map<String, Object> rawData = raw.getRequiredData();

VaultResponseSupport<PaymentSecretDto> typed =
        kv.get("payment/gateway", PaymentSecretDto.class);
PaymentSecretDto typedData = typed.getRequiredData();
```

Both snippets illustrate the **result types**, assuming the responses exist. In real code, check `raw == null` and `typed == null` before calling accessors. `getRequiredData()` does not handle a `null` response variable; it requires the response's `data` section to be non-`null`.

**A DTO does not need `request_id`, `lease_id`, or `warnings`** just because those fields appear in the response envelope. Those belong to request tracking or Vault's data lifecycle. When reading leased dynamic secrets, the adapter or lease-management component must handle the associated metadata rather than packing it into a business DTO.

## 3. Designing a DTO That Reflects the Secret Schema

For the JSON in Section 1, create a JavaBean DTO. The example uses Java 17+ and standard types, avoiding any dependency on Lombok:

```java
import java.util.List;

public class PaymentSecretDto {

    private String apiKey;
    private String endpoint;
    private Integer timeoutSeconds;
    private RetryDto retry;
    private List<String> regions;

    public PaymentSecretDto() {
        // No-arg constructor for JavaBean-style mapping.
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

    public RetryDto getRetry() {
        return retry;
    }

    public void setRetry(RetryDto retry) {
        this.retry = retry;
    }

    public List<String> getRegions() {
        return regions;
    }

    public void setRegions(List<String> regions) {
        this.regions = regions;
    }

    public static class RetryDto {
        private Integer maxAttempts;

        public RetryDto() {
        }

        public Integer getMaxAttempts() {
            return maxAttempts;
        }

        public void setMaxAttempts(Integer maxAttempts) {
            this.maxAttempts = maxAttempts;
        }
    }
}
```

This DTO has five notable characteristics:

1. **Property names match the schema:** `apiKey` in JSON maps to the `apiKey` property in the JavaBean. If Vault stores `api_key`, configure naming rules or field mappings explicitly; do not assume the converter automatically handles every convention.
2. **Use `Integer` instead of `int` on input:** When `timeoutSeconds` is omitted, the DTO holds `null` so the validation step can detect it. With `int`, a default `0` can be confused with a provided value.
3. **Typed nested object:** `retry` maps to `RetryDto` instead of a nested `Map`.
4. **Element-typed collection:** `regions` is `List<String>`, not `List<Object>`. The mapper must support this property type; you still need to check for empty collections and invalid elements.
5. **No string representation exposing secrets:** The DTO does not declare a `toString()` that prints fields. Avoid adding `@Data` or auto-generating `toString()` listing `apiKey` if the DTO might ever pass through logs.

The DTO is a data-transfer structure, **not a guarantee of validity**. An `Integer` field does not prevent negative timeouts; a `String` does not guarantee `endpoint` is a valid URL; a `List<String>` does not prevent an empty list.

### Can You Use a `record` DTO?

A Java `record` reduces boilerplate:

```java
public record RetryDto(Integer maxAttempts) {}
```

However, constructor/record mapping support depends on the Java version and the converter configured in Spring Vault. A JavaBean with a no-arg constructor and getters/setters is easy to follow for examples; verify compatibility with your project's dependency versions before converting all DTOs to `record`s. In particular, a `record` auto-generates `toString()` from its components: do not keep that default on DTOs containing API keys or passwords.

## 4. Reading a DTO with Spring Vault's KV API

Suppose the system uses KV v2 mounted at `secret`. The secret's logical path is `payment/gateway`. At the HTTP level, the corresponding KV v2 data path is `secret/data/payment/gateway`; calling `VaultKeyValueOperations` handles that `data/` segment automatically.

```java
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponseSupport;

public final class PaymentVaultReader {

    private final VaultKeyValueOperations kv;

    public PaymentVaultReader(VaultOperations vaultOperations) {
        this.kv = vaultOperations.opsForKeyValue(
                "secret", KeyValueBackend.KV_2);
    }

    public PaymentSecretDto readDto() {
        VaultResponseSupport<PaymentSecretDto> response =
                kv.get("payment/gateway", PaymentSecretDto.class);

        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                    "Missing payment/gateway configuration in Vault");
        }

        return response.getRequiredData();
    }
}
```

In this example, `VaultOperations` is typically injected by the application; `VaultTemplate` is a standard implementation. The `get(path, Class<T>)` method represents the business data as `T` inside `VaultResponseSupport<T>`. The path `payment/gateway` is relative to the `secret` mount; do not pass `data/payment/gateway` to the high-level KV v2 API.

For a KV v2 secret, the raw HTTP response looks roughly like:

```json
{
  "request_id": "request-example",
  "data": {
    "data": {
      "apiKey": "<secret-value>",
      "endpoint": "https://payments.internal.example/api",
      "timeoutSeconds": 15,
      "retry": { "maxAttempts": 3 },
      "regions": ["ap-southeast-1", "eu-west-1"]
    },
    "metadata": {
      "version": 4
    }
  }
}
```

If you call `vaultOperations.read("secret/data/payment/gateway")` directly, `VaultResponse.getData()` holds an object with KV v2's `data` and `metadata`; to read `apiKey`, you must step into the inner `data` layer. In contrast, `kv.get("payment/gateway", PaymentSecretDto.class)` handles the KV structure and returns a DTO populated directly with the business fields. That is a practical reason to choose the dedicated KV API.

> **Distinction:** `metadata.version` in a KV v2 response is secret version metadata. If the application needs to read a specific version or manage metadata, consider `VaultVersionedKeyValueOperations`. Do not add `version` to `PaymentSecretDto` assuming it sits alongside `apiKey` in the business data.

### Policy and Identity Requirements

Vault KV v2 policy paths follow the engine API—for instance, read access corresponds to `secret/data/payment/gateway`. The path in `kv.get(...)` is the logical path `payment/gateway`. The two path formats serve different purposes and should not be concatenated manually.

The Java code contains no Vault token. The application must use an appropriate workload authentication method, scope policies using least privilege, and manage token lifecycles via Spring Vault configuration. Switching from `Map` to a DTO **does not** alter access permissions, secret lifetimes, or lease renewal behavior.

## 5. Deserialized DTOs Still Require a Validation Step

Even when `readDto()` returns a `PaymentSecretDto`, the application must validate the data contract before constructing the payment HTTP client. You can introduce an **immutable** configuration class built from the DTO after validation:

```java
import java.net.URI;
import java.time.Duration;
import java.util.List;

public final class PaymentGatewaySettings {

    private final URI endpoint;
    private final String apiKey;
    private final Duration timeout;
    private final int maxAttempts;
    private final List<String> regions;

    private PaymentGatewaySettings(
            URI endpoint,
            String apiKey,
            Duration timeout,
            int maxAttempts,
            List<String> regions) {
        this.endpoint = endpoint;
        this.apiKey = apiKey;
        this.timeout = timeout;
        this.maxAttempts = maxAttempts;
        this.regions = regions;
    }

    public static PaymentGatewaySettings from(PaymentSecretDto dto) {
        if (dto == null) {
            throw new IllegalArgumentException("PaymentSecretDto is missing");
        }

        String apiKey = requireText(dto.getApiKey(), "apiKey");
        String endpointText = requireText(dto.getEndpoint(), "endpoint");

        URI endpoint;
        try {
            endpoint = URI.create(endpointText);
        } catch (IllegalArgumentException invalidUri) {
            // Do not concatenate endpointText or the raw parser exception into logs.
            throw new IllegalArgumentException("endpoint is not a valid URI");
        }

        if (!"https".equalsIgnoreCase(endpoint.getScheme())
                || endpoint.getHost() == null
                || endpoint.getUserInfo() != null) {
            throw new IllegalArgumentException(
                    "endpoint must be an HTTPS URL with a hostname and no userinfo");
        }

        Integer seconds = dto.getTimeoutSeconds();
        if (seconds == null || seconds < 1 || seconds > 120) {
            throw new IllegalArgumentException(
                    "timeoutSeconds must be between 1 and 120");
        }

        PaymentSecretDto.RetryDto retry = dto.getRetry();
        if (retry == null
                || retry.getMaxAttempts() == null
                || retry.getMaxAttempts() < 1
                || retry.getMaxAttempts() > 5) {
            throw new IllegalArgumentException(
                    "retry.maxAttempts must be between 1 and 5");
        }

        List<String> regions = dto.getRegions();
        if (regions == null || regions.isEmpty()) {
            throw new IllegalArgumentException("regions must not be empty");
        }
        for (int i = 0; i < regions.size(); i++) {
            if (regions.get(i) == null || regions.get(i).isBlank()) {
                throw new IllegalArgumentException(
                        "regions[" + i + "] must be a non-empty string");
            }
        }

        return new PaymentGatewaySettings(
                endpoint,
                apiKey,
                Duration.ofSeconds(seconds),
                retry.getMaxAttempts(),
                List.copyOf(regions));
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    field + " must be a non-empty string");
        }
        return value;
    }

    public URI endpoint() {
        return endpoint;
    }

    public String apiKey() {
        return apiKey;
    }

    public Duration timeout() {
        return timeout;
    }

    public int maxAttempts() {
        return maxAttempts;
    }

    public List<String> regions() {
        return regions;
    }

    @Override
    public String toString() {
        return "PaymentGatewaySettings[redacted]";
    }
}
```

This code intentionally separates three responsibilities:

- **Deserialize:** convert the JSON `data` payload into `PaymentSecretDto`.
- **Validate:** enforce required secrets, HTTPS URLs, timeout/retry bounds, and the region list.
- **Normalize:** convert the `String` endpoint into a `URI`, seconds into a `Duration`, and copy the collection with `List.copyOf(...)` to prevent accidental mutation.

`PaymentGatewaySettings` is structurally immutable, though `String apiKey` still resides in JVM memory for use by the integration component that genuinely needs it. There is no guarantee a `String` can be wiped from the heap after use. Therefore, control how widely it is passed, how long references are held, logging, and rotation lifecycles appropriately.

This validation is **illustrative**; production systems may also enforce an allowlisted host, check scheme/port/path, restrict query strings and fragments, and apply different timeout policies. If downstream components log `URI` values or URLs with sensitive query parameters, control and redact that output accordingly.

## 6. Putting the DTO Behind an Adapter to Provide Typed Configuration to Business Logic

Combine the read and validation steps in a configuration provider:

```java
public interface PaymentSettingsProvider {
    PaymentGatewaySettings load();
}
```

```java
import org.springframework.stereotype.Component;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponseSupport;

@Component
public final class VaultPaymentSettingsProvider implements PaymentSettingsProvider {

    private final VaultKeyValueOperations kv;

    public VaultPaymentSettingsProvider(VaultOperations vaultOperations) {
        this.kv = vaultOperations.opsForKeyValue(
                "secret", KeyValueBackend.KV_2);
    }

    @Override
    public PaymentGatewaySettings load() {
        VaultResponseSupport<PaymentSecretDto> response =
                kv.get("payment/gateway", PaymentSecretDto.class);

        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                    "payment/gateway configuration not found");
        }

        PaymentSecretDto dto = response.getRequiredData();
        return PaymentGatewaySettings.from(dto);
    }
}
```

`PaymentSettingsProvider` is an application-defined interface. Only `VaultPaymentSettingsProvider` depends on Spring Vault APIs and knows the KV v2 path. Usage inside a service:

```java
public final class PaymentService {

    private final PaymentSettingsProvider settingsProvider;

    public PaymentService(PaymentSettingsProvider settingsProvider) {
        this.settingsProvider = settingsProvider;
    }

    public void initializeClient() {
        PaymentGatewaySettings settings = settingsProvider.load();
        // Configure the HTTP client with endpoint(), timeout(), and maxAttempts().
        // Only the request-sending component retrieves apiKey() to attach to the header.
        // Do not log settings or apiKey().
    }
}
```

The dependency structure looks like this:

```text
             ┌────────────────────────────────┐
             │         PaymentService         │
             │ uses PaymentGatewaySettings    │
             └──────────────┬─────────────────┘
                            │
                     interface load()
                            │
             ┌──────────────▼─────────────────┐
             │     PaymentSettingsProvider    │
             └──────────────▲─────────────────┘
                            │
             ┌──────────────┴─────────────────┐
             │  VaultPaymentSettingsProvider  │
             │  KV_2.get(..., DTO.class)      │
             │  validate + normalize          │
             └──────────────┬─────────────────┘
                            │
                       Spring Vault
                            │
                         Vault KV v2
```

Because `PaymentService` depends only on the interface, unit tests can supply a stub returning a valid `PaymentGatewaySettings`. You do not need a live Vault connection to test payment logic. Conversely, integration tests for the adapter focus on mounts, paths, policies, mapping, and Vault access errors.

**Note when to call `load()`:** the example calls it during client initialization; that does not mean every payment request should reload the secret. Caching or refresh strategies must match usage requirements, latency targets, rotation schedules, leases, and organizational policy. A typed DTO does not automatically refresh credentials when Vault updates a value.

## 7. When Is `Map` Still the Right Choice?

A DTO is not a mandatory replacement for every JSON response. Choose based on schema stability:

| Case | Reasonable Choice | Explanation |
|---|---|---|
| Secret with fixed structure used by a service | `VaultResponseSupport<PaymentSecretDto>` | Typed mapping right at the boundary; easy to validate and refactor |
| Deserialized DTO whose constraints are not yet checked | DTO + validate/normalize step | Separates mapping errors from business configuration errors |
| Adapter reading multiple paths with different key sets | `VaultResponse`/`Map` inside the adapter | Flexible data; perform type checks per operation |
| Inspecting exact API structure when integrating a new secrets engine | Untyped response read in a test environment | Helpful for learning the schema; never print secret values to logs |
| Needing KV v2 metadata or reading specific versions | Specialized API, such as `VaultVersionedKeyValueOperations` | Version metadata differs from business DTOs |
| Receiving leased dynamic credentials | Appropriate API and lease/token management component | Business DTOs do not replace credential lifecycle management |

A DTO may contain a `Map<String, String>` **when that itself is the business contract**, such as a set of arbitrary custom headers. What to avoid is turning the entire Vault result into `Map<String, Object>` and expecting every class to figure out the schema on its own.

### Considerations When Passing a DTO Directly to the Business Layer

For small applications, `PaymentSecretDto` may be sufficient for configuring a client once validated. Introducing a separate `PaymentGatewaySettings` pays off when:

- You need to convert units or types, such as `timeoutSeconds → Duration`.
- You want to prevent business code from seeing setters or nullable nested objects.
- You want to hide Vault field names from application interfaces.
- You want to decouple the storage data contract from the business contract so KV schemas can evolve without rippling across many classes.

Do not add extra layers merely to copy identical properties. The goal is **a clear, controlled boundary**, not maximizing the number of DTOs.

## 8. Schema Evolution and Data Compatibility

When Vault secrets change, a typed DTO highlights what needs attention:

| JSON Change in Vault | Potential Impact | How to Handle |
|---|---|---|
| Adding an optional `description` field | Existing DTO can ignore it if the converter allows unknown fields | Verify unknown-property policy before relying on that behavior |
| Renaming `timeoutSeconds` to `timeoutMillis` | Older DTO receives `null` for the required field | Coordinate schema and mapping code changes; support both names temporarily if a transition period is needed |
| Changing `retry` from an object to a string | Deserialization or validation fails | Reject mismatched types; never fall back silently to defaults |
| Removing the `apiKey` field | Client cannot be initialized | Fail fast with a missing-field error; never fall back to a hardcoded token |
| Adding a region to `regions` | New collection remains valid | Continue validating elements and business constraints |
| Rotating `apiKey` without changing the schema | DTO still maps successfully | Needs an in-memory refresh strategy aligned with rotation |

**Unknown fields:** whether new fields are tolerated depends on the actual converter and configuration. Never assume every Spring Vault setup silently ignores or rejects unknown fields by default. Verify the behavior with integration tests, especially before rolling out intentional schema changes.

**Missing versus null:** `PaymentSecretDto` has `apiKey == null` both when the field is absent and when it is set to JSON `null`, so properties alone usually cannot distinguish the two states. If business logic must distinguish "absent" from "present with null", design the contract and deserialization mechanism accordingly, or check `Map.containsKey(...)` at the boundary.

**Renaming fields:** if you want to version the configuration format, include an explicit schema version field **inside the business data itself**, such as `schemaVersion`, and validate it explicitly. This differs from KV v2's `metadata.version`; version metadata tracks secret storage revisions, not DTO contract versions.

## 9. Error Handling at the Integration Boundary

Each stage produces different failures. In production observability, separating them helps pinpoint root causes and corrective actions:

| Stage | Symptoms | Recommended Handling |
|---|---|---|
| Connectivity, TLS, workload authentication, or policy | Vault/Spring Vault reports HTTP, authentication, authorization, or I/O errors | Track status and request ID where appropriate; fix credentials, policies, or connectivity based on cause |
| Path does not exist or secret unreadable | Read call may return `null` when the path does not exist; other cases throw errors | Check the response before reading data; do not lump all errors into "secret missing" |
| JSON fails to map to the DTO | Conversion/deserialization failure, wrong schema, or incompatible field type | Identify the failing field; report invalid configuration without printing payloads |
| DTO maps successfully but violates business rules | `timeoutSeconds == null`, `maxAttempts < 1`, blank `apiKey` | Explicit validation; prevent invalid configuration from reaching the client |
| Secret rotates while client still holds the old value | Client calls to downstream systems may be rejected | Design appropriate client refresh/rebuild logic; account for tokens and leases if present |

Do not write:

```java
try {
    return readFromVault();
} catch (Exception ex) {
    return new HashMap<>(); // Wrong: hides all access and schema errors.
}
```

For required secrets, returning empty data after a 403 or deserialization failure can push the system into an unsafe operating state. In high-availability systems, any *last known good* policy must be designed deliberately with explicit expiration and constraints rather than ad-hoc fallbacks.

### Avoiding Secret Leaks in Logs

- Never write `response`, `response.getData()`, `dto`, or `settings.apiKey()` directly to logs, metric labels, exception messages, traces, or application HTTP responses.
- Watch out for auto-generated `toString()` methods on `record`s, Lombok `@Data`, and automatic object serializers.
- When URL validation fails, the message should name the `endpoint` field and reason only; omit the raw URI if it could contain sensitive parameters.
- You may log the operation type and Vault request ID when observability policies allow. Keep other metadata tightly controlled, especially `auth` payloads and tokens.
- Never pass a secret DTO directly to a REST controller or public serializer just because the class exposes getters.

For leased endpoints, response metadata about leases or auth cannot be replaced by a DTO holding a username/password. When using Spring Vault to manage tokens and leases, apply the corresponding lifecycle mechanisms; never infer from successful mapping that credentials remain valid indefinitely.

## 10. Testing Strategy

Separating `PaymentGatewaySettings.from(dto)` from the Vault call allows fast, pure-Java unit tests. Your test suite should cover:

| Test Case | Expected Result |
|---|---|
| DTO with all fields and valid types | Creates `PaymentGatewaySettings` with expected URI, Duration, and values |
| `apiKey` is `null` or whitespace | Validation rejects without logging the token |
| `timeoutSeconds` is `null`, `0`, or `121` | Validation rejects |
| `retry` is `null` or `maxAttempts` outside `1..5` | Validation rejects |
| `regions` is empty, contains `null`, or contains blank strings | Validation rejects and identifies the failing index |
| `endpoint` is malformed or non-HTTPS | Validation rejects without exposing the URI value |
| JSON omits `timeoutSeconds` when reading into DTO | Missing field caught during validation, or mapping fails depending on configuration |
| JSON changes `retry.maxAttempts` to an object/list | Deserialization or validation error; does not proceed with defaults |
| Vault returns 403 due to policy | Access error is preserved; never turned into an empty DTO |
| Secret does not exist | Adapter detects missing data and reports a configuration error |

### Example Unit Test Independent of Vault

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Duration;
import java.util.List;
import org.junit.jupiter.api.Test;

class PaymentGatewaySettingsTest {

    @Test
    void mapsValidDtoToValidatedSettings() {
        PaymentSecretDto dto = new PaymentSecretDto();
        dto.setApiKey("fake-token-for-test");
        dto.setEndpoint("https://payments.internal.example/api");
        dto.setTimeoutSeconds(15);
        dto.setRegions(List.of("ap-southeast-1"));

        PaymentSecretDto.RetryDto retry = new PaymentSecretDto.RetryDto();
        retry.setMaxAttempts(3);
        dto.setRetry(retry);

        PaymentGatewaySettings settings = PaymentGatewaySettings.from(dto);

        assertEquals(Duration.ofSeconds(15), settings.timeout());
        assertEquals(3, settings.maxAttempts());
        assertEquals("PaymentGatewaySettings[redacted]", settings.toString());
    }

    @Test
    void rejectsMissingApiKey() {
        PaymentSecretDto dto = new PaymentSecretDto();
        dto.setEndpoint("https://payments.internal.example/api");
        dto.setTimeoutSeconds(15);

        assertThrows(IllegalArgumentException.class,
                () -> PaymentGatewaySettings.from(dto));
    }
}
```

These unit tests verify validation and normalization logic, not that Vault returned the expected payload. Add integration tests in an isolated environment to confirm:

1. The test KV v2 mount and policy are configured properly.
2. `kv.get("payment/gateway", PaymentSecretDto.class)` produces a DTO with the expected nested fields and collections.
3. Missing or mistyped data triggers errors consistent with the configured mapper.
4. A workload lacking permissions receives a clear access error.
5. Planned schema changes do not unintentionally break the service.

Use dummy secrets and a test Vault environment; never place real production values in fixtures, assertions, snapshots, or logs. If your framework supports Vault via Testcontainers or CI environments, use it to test the full connection flow without relying on production Vault.

## 11. Practice Exercises

### Exercise 1 — Converting a `Map` to a DTO

A service currently receives a `Map<String, Object>` containing `jdbcUrl`, `username`, `password`, and `pool.maxSize`, passing that `Map` across three different classes.

1. Design a `DatabaseSecretDto` with a nested `PoolDto`.
2. Write a validator requiring a valid `jdbcUrl`, non-blank `username`/`password`, and `maxSize` within an agreed range.
3. Create `DatabaseConnectionSettings` with normalized fields and pass only this type to the datasource configuration layer.
4. Explain why the DTO's `toString()` must not display `password`.

### Exercise 2 — Distinguishing Read Errors from Data Errors

For `PaymentVaultReader` in Section 4, describe the behavior in three cases: (a) the secret does not exist, (b) the workload is denied by policy, (c) `retry.maxAttempts` is a JSON object instead of a number. Identify which cases occur before DTO mapping and which require checking after the DTO is constructed.

**Hint:** Missing data must be checked after the read call; policy denial is an access error; a wrong JSON type may be rejected by the converter or result in an invalid DTO state caught by the validator.

### Exercise 3 — Upgrading a Schema

The current secret contains `timeoutSeconds`. The updated system wants to store `timeoutMillis` and support both fields in parallel during a transition window. Propose:

- How to decide which field takes precedence when both are present.
- How to convert both into a single `Duration` type for business code.
- Conditions to detect conflicting configuration or when both fields are absent.
- A rollout plan for updating writers and readers, adding tests, and removing legacy compatibility.

Do not rely on KV v2 version metadata as the sole indicator of schema version unless your application explicitly defines that contract.

## 12. Key Takeaways

1. `Map<String, Object>` is useful at dynamic data boundaries; **typed DTOs** fit best when the secret schema is stable and shared across components.
2. `VaultResponseSupport<T>` remains a **Vault response**, while `T` is the mapped business data payload; do not pass lease/auth metadata through business layers unnecessarily.
3. With KV v2, `VaultKeyValueOperations.get(path, DTO.class)` reads by logical path and maps business data without manually unwrapping `data.data` from the raw HTTP response.
4. A DTO only verifies that a structure can be deserialized; **validation** determines whether the data satisfies business requirements.
5. An adapter that reads from Vault and returns validated configuration reduces casting errors, isolates schema changes, enables independent testing, and protects secrets.
6. Keep business data completely separate from access permissions, token/lease handling, rotation, monitoring, and Transit/PKI mechanisms; switching to a DTO does not address those workflows on its own.

## References

- [Spring Vault — `VaultKeyValueOperations` API](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/core/VaultKeyValueOperations.html): KV read methods accepting `Class<T>`.
- [Spring Vault — `VaultResponseSupport<T>` API](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/support/VaultResponseSupport.html): typed data and response metadata.
- [Spring Vault — Vault Secrets Engines](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html): KV v1/KV v2 operations and high-level APIs.
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2): `data` and `metadata` layers in KV v2 results.
