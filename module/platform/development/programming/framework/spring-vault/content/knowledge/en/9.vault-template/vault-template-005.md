# Reading Data into Specific Java Types with Spring Vault

`VaultTemplate.read(path)` can return a `VaultResponse` containing a `Map<String, Object>`. That approach is flexible, but when a Java application needs to use a secret as configuration with a stable structure, manually extracting keys, casting types, and handling `null` becomes error-prone. **Reading data into a specific Java type** turns the secret data into a DTO/POJO/record with clear business meaning, making validation and usage much easier.

This lesson belongs to the **VaultTemplate** chapter of the **SPRING_VAULT** module. The module covers accessing HashiCorp Vault from Java via `VaultTemplate`, combining workload authentication, authorization policies, KV secrets, token/lease lifecycles, Transit encryption, PKI, error handling, monitoring, and integration testing. In this lesson, the focus is on **reading secrets and mapping them to Java types**, especially the differences between **KV v1 and KV v2**. We assume the application already connects to Vault over TLS and uses a workload identity with appropriate permissions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish `VaultResponse` from `VaultResponseSupport<T>` and explain what `getData()` returns.
2. Use `VaultTemplate.read(path, MyType.class)` to read typed data on suitable endpoints such as KV v1.
3. Read KV v2 into a DTO via `VaultKeyValueOperations.get(key, MyType.class)`, avoiding confusion with the API's nested `data` layer.
4. Design DTOs/records matching secret JSON and validate required fields, data types, and missing-secret states.
5. Write code for error handling, authorization, and integration testing without leaking sensitive data.

## 1. Why Map to Java Types?

Suppose a secret in Vault stores connection details for a database (illustrative values only):

```json
{
  "username": "demo_user",
  "password": "demo-only",
  "host": "db.internal",
  "port": 5432
}
```

If read with the untyped API, the application has to inspect a `Map` manually:

```java
VaultResponse response = vaultTemplate.read("legacy/app/database");
Map<String, Object> data = response.getData();

String username = (String) data.get("username");
String password = (String) data.get("password");
int port = (Integer) data.get("port");
```

This example is **not safe enough**: `response` or `data` can be `null`, fields can be missing or have the wrong type, and the numeric type returned can depend on JSON deserialization settings. A direct cast can throw `NullPointerException` or `ClassCastException`.

We want the data represented by a Java type:

```java
public record DatabaseSecret(
        String username,
        String password,
        String host,
        Integer port) {

    @Override
    public String toString() {
        return "DatabaseSecret[REDACTED]";
    }
}
```

When mapped properly, the business layer can use `secret.host()` or `secret.port()` without manually casting from a `Map`. However, **successful mapping does not mean the data is valid**: you must still check required fields, blank values, and constraints such as `1 <= port <= 65535`. Overriding `toString()` helps reduce accidental password logging; it is not a complete security measure.

## 2. `VaultResponse` vs. `VaultResponseSupport<T>`

Two result types to distinguish are:

| API | Return Type | Typical Extracted Content |
|---|---|---|
| `vaultTemplate.read(path)` | `VaultResponse`, nullable | `Map<String, Object>` via `getData()` |
| `vaultTemplate.read(path, MyType.class)` | `VaultResponseSupport<MyType>`, nullable | `MyType` instance via `getData()` |
| `kvOperations.get(key, MyType.class)` | `VaultResponseSupport<MyType>`, nullable | `MyType` instance, with KV operations aware of backend version |

### `VaultResponse`: Accessing Data as a Map

```java
VaultResponse response = vaultTemplate.read("legacy/app/database");
if (response == null || response.getData() == null) {
    throw new IllegalStateException("Secret data not found");
}
Map<String, Object> values = response.getData();
```

`VaultResponse` is appropriate when you need to inspect an endpoint's response structure, or when a secret has a dynamic schema. The developer is responsible for checking nesting levels and mapping values.

### `VaultResponseSupport<T>`: Typed Data

```java
VaultResponseSupport<DatabaseSecret> response =
        vaultTemplate.read("legacy/app/database", DatabaseSecret.class);

if (response == null || response.getData() == null) {
    throw new IllegalStateException("Secret data not found");
}

DatabaseSecret secret = response.getData();
```

`VaultResponseSupport<T>` represents a response whose `data` portion has been mapped to type `T`. It can also carry general Vault response metadata depending on the endpoint; the key point here is that `getData()` is already a `DatabaseSecret`. For other secrets engines, the `data` JSON structure can still differ; passing `MyType.class` **does not automatically fix a wrong path or unwrap arbitrary nested JSON layers**.

> **Important:** The read methods above can return `null` when a resource is not found, depending on the endpoint and HTTP error-handling configuration. Permission, authentication, connection, or deserialization errors may throw exceptions. Never catch all errors and label them "secret does not exist".

## 3. KV v1: Direct Mapping of the `data` Field

Suppose mount `legacy` is configured as KV v1, storing logical key `app/database`. The simplified HTTP response from `GET /v1/legacy/app/database` looks like:

```json
{
  "data": {
    "username": "demo_user",
    "password": "demo-only",
    "host": "db.internal",
    "port": 5432
  }
}
```

The outer-level `data` block directly contains the business fields to map. In this case, use the overload taking `Class<T>`:

```java
VaultResponseSupport<DatabaseSecret> response =
        vaultTemplate.read("legacy/app/database", DatabaseSecret.class);

if (response == null || response.getData() == null) {
    throw new IllegalStateException("KV v1: database secret not found");
}

DatabaseSecret credentials = response.getData();
```

To illustrate creating the data in a test Vault:

```bash
# Run only if mount legacy does not already exist.
vault secrets enable -path=legacy -version=1 kv

vault kv put -mount=legacy app/database \
  username=demo_user password=demo-only host=db.internal port=5432
```

**Note:** In the Vault CLI, entering `port=5432` may store it as a string depending on how the data is created. If the DTO declares `Integer port`, mapping results can depend on the JSON mapper's type coercion configuration; it is best to verify the actual data type via tests, or store JSON with proper numeric types when creating the secret. Avoid assuming the CLI always produces an integer from text input.

## 4. KV v2: Respecting the Inner `data` Layer

In KV v2, the API path for logical key `app/database` in mount `secret` is `secret/data/app/database`. Simplified response:

```json
{
  "data": {
    "data": {
      "username": "demo_user",
      "password": "demo-only",
      "host": "db.internal",
      "port": 5432
    },
    "metadata": {
      "version": 3,
      "destroyed": false,
      "deletion_time": ""
    }
  }
}
```

There are **two `data` layers**: the outer layer belongs to Vault's general response envelope, while the inner layer is the KV v2 secret content. If you call directly:

```java
// Do not assume this maps the KV v2 database secret properly.
vaultTemplate.read("secret/data/app/database", DatabaseSecret.class);
```

then the target Java type may be applied to the KV v2 wrapper object instead of the object containing `username`, `password`, `host`, and `port`. The outcome depends on the mapper and library version; fields may be lost or mapping errors may occur. **The preferred approach is to use the dedicated KV v2 API** so the library handles the wrapper layer.

### Recommended Approach: `VaultKeyValueOperations`

```java
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponseSupport;

VaultKeyValueOperations kv2 = vaultTemplate.opsForKeyValue(
        "secret", KeyValueBackend.KV_2);

VaultResponseSupport<DatabaseSecret> response =
        kv2.get("app/database", DatabaseSecret.class);

if (response == null || response.getData() == null) {
    throw new IllegalStateException("KV v2: database secret not found");
}

DatabaseSecret secret = response.getData();
```

In this API:

- `"secret"` is the **KV v2 mount name**.
- `"app/database"` is the **logical key**, without the `secret/data/` prefix.
- `KV_2` tells the library the backend uses API version 2.
- `get(..., DatabaseSecret.class)` returns the mapped secret directly, without requiring business code to unwrap `response.data.data`.
- The structure and lifetime of KV data are separate from the **token/session** used to authenticate the request.

Example creating the secret in a test environment:

```bash
# Run only if mount secret does not already exist.
vault secrets enable -path=secret -version=2 kv

vault kv put -mount=secret app/database \
  username=demo_user password=demo-only host=db.internal port=5432

vault kv get -mount=secret app/database
```

The `vault kv` CLI command takes the mount and logical key; do not pass `secret/data/app/database` as the logical key. Never let real secret data appear in shell history, build logs, or public test fixtures.

### Low-Level Approach: Unwrapping `data` and Converting to a DTO

If the application must use raw `VaultTemplate.read(path)` for KV v2, unwrap the second `data` layer before converting with an appropriate mapper:

```java
import java.util.Map;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.vault.support.VaultResponse;

public DatabaseSecret readKv2Manually(
        VaultTemplate vaultTemplate, ObjectMapper mapper) {

    VaultResponse response =
            vaultTemplate.read("secret/data/app/database");

    if (response == null || response.getData() == null) {
        throw new IllegalStateException("KV v2 secret not found");
    }

    Object nested = response.getData().get("data");
    if (!(nested instanceof Map<?, ?>)) {
        throw new IllegalStateException("KV v2: invalid data layer");
    }

    DatabaseSecret secret = mapper.convertValue(
            nested, DatabaseSecret.class);
    validate(secret);
    return secret;
}
```

The `validate(secret)` helper in the example is an application-defined DTO validation function; a full implementation is shown in the next section. The `ObjectMapper` must be configured compatibly with the project's DTOs. Manual unwrapping is helpful for understanding the JSON, but it easily duplicates logic, so prefer `VaultKeyValueOperations` for routine KV operations.

## 5. Complete Java Example: Typed Reader with Validation

The following example uses Java 17+, Spring Vault, and Jackson with Java record support. The mounts `legacy` (KV v1) and `secret` (KV v2) are illustrative names. The `VaultTemplate` bean is already configured with TLS endpoints and workload authentication matching the application environment.

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponseSupport;

@Service
public class DatabaseSecretReader {

    private final VaultTemplate vaultTemplate;
    private final VaultKeyValueOperations kv2;

    public DatabaseSecretReader(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
        this.kv2 = vaultTemplate.opsForKeyValue(
                "secret", KeyValueBackend.KV_2);
    }

    public DatabaseSecret readKv1() {
        VaultResponseSupport<DatabaseSecret> response =
                vaultTemplate.read(
                        "legacy/app/database", DatabaseSecret.class);
        return requireValidData(response);
    }

    public DatabaseSecret readKv2() {
        VaultResponseSupport<DatabaseSecret> response =
                kv2.get("app/database", DatabaseSecret.class);
        return requireValidData(response);
    }

    private static DatabaseSecret requireValidData(
            VaultResponseSupport<DatabaseSecret> response) {

        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                    "Database secret not found");
        }

        DatabaseSecret secret = response.getData();
        validate(secret);
        return secret;
    }

    private static void validate(DatabaseSecret secret) {
        if (secret.username() == null || secret.username().isBlank()
                || secret.password() == null || secret.password().isBlank()
                || secret.host() == null || secret.host().isBlank()
                || secret.port() == null
                || secret.port() < 1 || secret.port() > 65535) {

            throw new IllegalStateException(
                    "Database secret is missing fields or has invalid values");
        }
    }

    public record DatabaseSecret(
            String username,
            String password,
            String host,
            Integer port) {

        @Override
        public String toString() {
            return "DatabaseSecret[REDACTED]";
        }
    }
}
```

Service flow:

```mermaid
flowchart TD
    A["Choose mount and key"] --> B{"KV backend?"}
    B -->|"KV v1"| C["VaultTemplate.read(path, DTO.class)"]
    B -->|"KV v2"| D["opsForKeyValue(mount, KV_2).get(key, DTO.class)"]
    C --> E{"response and data exist?"}
    D --> E
    E -->|"No"| F["Report missing data"]
    E -->|"Yes"| G["Mapped DTO"]
    G --> H{"Valid schema?"}
    H -->|"No"| I["Report invalid secret"]
    H -->|"Yes"| J["Return DTO to business logic"]
```

**Why does validation happen after mapping?** Depending on configuration, a mapper may instantiate a DTO even when some fields are `null` or data is missing. Because this secret is used to connect to a system, validating all required values before use is essential.

**Why not log the DTO?** Types like Java records auto-generate a `toString()` containing every field. The example overrides it to mask values, but log formatters, HTTP debug logging, and serialization elsewhere can still expose secrets. Restrict observability to operation names, latency, status, and sanitized error codes.

## 6. Designing Java Types to Match Real Secrets

### Records, POJOs, and JSON Field Names

Java records work well for small, relatively stable configurations; POJOs with constructors/getters/setters suit projects on older Java/Jackson versions or with custom mapping rules. Java properties should match JSON field names or use annotations to rename them.

Example JSON using `db_host`, `max_connections`:

```json
{
  "db_host": "db.internal",
  "max_connections": 15
}
```

An explicit record:

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public record PoolConfig(
        @JsonProperty("db_host") String host,
        @JsonProperty("max_connections") Integer maxConnections) {
}
```

If you omit the annotation when the serializer has no `snake_case`-to-`camelCase` naming strategy, data may map incorrectly or be rejected.

### Numbers, Dates/Times, and Nested Data

| Vault JSON Data | Common Java Type | What to Validate |
|---|---|---|
| `"username": "demo_user"` | `String` | Non-null/non-blank; length limits |
| `"port": 5432` | `Integer` | Actual numeric type; range 1–65535 |
| `"enabled": true` | `Boolean` | Do not confuse with string `"true"` |
| `"timeout_ms": 1500` | `Long` or `Integer` | Value range and overflow |
| `"roles": ["read", "write"]` | `List<String>` | Valid elements; null/empty |
| `"tls": {"required": true}` | Nested record/POJO | Valid child object structure |

If a secret has optional fields, distinguish **missing fields** from **business defaults**. For example, never silently default `tls.required=false` if security policy mandates TLS. You can use Jakarta Bean Validation or explicit post-mapping logic rather than relying entirely on Jackson defaults.

### Difference Between `Class<T>` and Generic Types

`read(path, MyType.class)` uses `Class<T>`, which works for concrete DTOs. However, `List<MyType>.class` does not exist in Java due to type erasure. When a secret contains a list or map of complex elements, you can use a **wrapper DTO**:

```json
{
  "backends": [
    {"name": "primary", "host": "db-a.internal"},
    {"name": "replica", "host": "db-b.internal"}
  ]
}
```

```java
public record Backend(String name, String host) {}
public record BackendSettings(
        java.util.List<Backend> backends) {}

VaultResponseSupport<BackendSettings> response =
        vaultTemplate.read(
                "legacy/app/backends", BackendSettings.class);
```

This lets the mapper see the generic structure through the field inside the DTO. For complex or dynamic schemas, consider reading fields via `Map`, while still validating input data before use.

## 7. Read Permissions, Errors, and Secret Lifecycle

Typed reading **does not change** access policies: Vault still checks the `read` capability on the endpoint. Example HCL policies for only the `app/database` key:

```hcl
# KV v1: legacy mount
path "legacy/app/database" {
  capabilities = ["read"]
}

# KV v2: secret mount
path "secret/data/app/database" {
  capabilities = ["read"]
}
```

You do not need `list` permission just to read a key whose path is already known. Bind minimal policies to the proper workload identity. Never configure static tokens in source code, and never broaden permissions simply to silence an HTTP 403.

### Distinguishing Errors

| Situation | Common Symptom | Recommended Handling |
|---|---|---|
| Key/path missing or version unavailable | `null` result, missing `data`, or 404 depending on endpoint/client | Classify as missing secret; check mount/path and KV v2 metadata |
| JSON does not match DTO | Conversion error, type mismatch, null field, or validation failure | Verify schema and mapper config; never include secret values in error messages |
| Missing `read` permission on API path | Typically HTTP 403 | Check identity/policy; do not treat as an empty secret |
| Invalid token/session | Authentication or permission error | Manage token lifecycle and workload authentication configuration |
| TLS, timeout, or Vault 5xx | Connection/service exception | Set reasonable timeouts; bounded retries for transient errors |
| Read succeeds, but secret rotates afterward | DTO reflects data at read time | Design a re-read/refresh mechanism matching business needs |

KV v2 has versioning and soft-delete states: a **typed Java record** does not replace checking version or history when business logic requires it. Standard KV secrets also do not automatically generate dynamic leases like secrets engines that issue temporary credentials; **token**, **lease**, and **KV version** lifecycles must each be managed with the right mechanism.

### Re-Reading When Secrets Rotate

Each call to `readKv2()` queries fresh data at that moment; if the application calls it once at startup and keeps the DTO in memory, rotated values in Vault will not automatically appear in the existing Java object. When designing caching:

1. Define an acceptable staleness window based on business requirements and rotation cadence.
2. Implement a refresh strategy, bounded retries, and transient-error handling without unexpected service disruption.
3. Limit sharing of DTOs containing secrets; never expose them in logs, exceptions, or HTTP responses to clients.
4. Handle old secret data according to security requirements and Java runtime realities—do not assume `String` values can be deterministically wiped from the heap at will.

## 8. Integration Testing Typed Reads from Vault

Use a dedicated test Vault or isolated Vault container, creating both KV v1/v2 mounts and realistic policies. Never use production credentials for test data. Suggested test setup sequence:

```bash
# Create both mounts if they do not exist; avoid duplicating existing mounts.
vault secrets enable -path=legacy -version=1 kv
vault secrets enable -path=secret -version=2 kv

# Store dummy data via KV CLI.
vault kv put -mount=legacy app/database \
  username=demo_user password=demo-only host=db.internal port=5432

vault kv put -mount=secret app/database \
  username=demo_user password=demo-only host=db.internal port=5432

# Verify stored data by logical key.
vault kv get -mount=legacy app/database
vault kv get -mount=secret app/database
```

When using the CLI on Windows PowerShell, write multi-line commands on **a single line** or use PowerShell's valid line continuation character; `\` in Bash snippets is Unix shell line-continuation syntax.

After the application calls `readKv1()` and `readKv2()`, verify mapping and validation results. If you want to force `port` to be a JSON number rather than a string, create the secret via an appropriate JSON/API call or explicitly normalize the schema; do not implicitly rely on `vault kv put` type inference.

| Test Scenario | Result to Verify |
|---|---|
| KV v1 has valid schema data | `VaultTemplate.read(path, DTO.class)` returns DTO with exact fields |
| KV v2 has valid schema data | `opsForKeyValue(..., KV_2).get(key, DTO.class)` unwraps `data` properly |
| KV v2 receives API path `secret/data/...` in logical-key API | Test detects wrong key/path rather than silently returning an invalid DTO |
| Key missing or KV v2 version soft-deleted | Application handles missing data without `NullPointerException` |
| Missing `password` or `host` | Validation returns a clear error without exposing secret values |
| Invalid or out-of-range `port` | Converter/validation rejects or handles per defined schema |
| Token only has read permission on exact path | Reads allowed key; accessing another path is denied by Vault |
| Token lacks `read` permission | Authorization error is classified rather than disguised as "missing secret" |
| Rotate secret and read again | DTO receives updated values on subsequent call |
| Monitoring/logging enabled per rules | No tokens, password values, or raw responses appear |

**Unit tests** can mock `VaultTemplate` and `VaultKeyValueOperations` to test `null`, missing DTO fields, and validation logic; **integration tests** need a real Vault/container to verify the serializer, JSON contract, policies, and HTTP/404 handling. Do not assume a real Vault setup works just because a mock returns the right DTO.

## 9. Common Mistakes and Fixes

**Calling typed `read(path, DTO.class)` for KV v2 without checking JSON.** The KV v2 API has nested `data` layers; use `VaultKeyValueOperations` with `KV_2` to decouple KV mechanics from business DTOs.

**Passing an API path into `get(key, DTO.class)`.** With `opsForKeyValue("secret", KV_2)`, the `key` argument is `"app/database"`. Passing `"secret/data/app/database"` builds a malformed path.

**Assuming a mapped DTO always holds valid data.** The mapper may construct an object with `null`/default fields; validate before opening connections, calling APIs, or building sensitive config objects.

**Arbitrarily casting numbers from a `Map`.** JSON numbers, strings, and serializer conversions can differ; use appropriate DTO types and test with real data.

**Using a password-bearing record's `toString()` in logs.** Records print all fields by default; override `toString()` and guard every other path where secrets might enter logs or metrics.

**Catching all exceptions and returning a default DTO.** This hides authorization errors, schema mismatches, and Vault outages; classify errors, define explicit fallback policies, and monitor appropriately.

**Treating typed KV data like an auto-updating cache.** A DTO already read does not change when a secret rotates. Build refresh strategies and manage token/session lifecycles separately.

## Self-Check Questions

1. When should you use `VaultResponseSupport<DatabaseSecret>` instead of `VaultResponse` and `Map<String,Object>`?
2. Why does typed `VaultTemplate.read("legacy/app/database", DatabaseSecret.class)` fit KV v1, while KV v2 should use `VaultKeyValueOperations`?
3. In which APIs are `"secret/data/app/database"` and `"app/database"` used?
4. Why is it still necessary to validate `password`, `host`, and `port` after the mapper returns a `DatabaseSecret`?
5. If reading a secret fails due to a 403 policy error, why is returning a DTO with default values dangerous?
6. When a new KV v2 version is written, does a cached DTO update automatically?

**Reference Hints:** Typed APIs map `data` to a `T`; KV v1 has data directly under `data`, whereas KV v2 requires unwrapping the engine's inner `data` layer; `opsForKeyValue(..., KV_2).get(key, DTO.class)` accepts a **logical key** and manages the KV v2 wrapper; validation, ACLs, and error handling remain the application's responsibility. These principles help Java services consume typed secrets safely and cleanly with Spring Vault.
