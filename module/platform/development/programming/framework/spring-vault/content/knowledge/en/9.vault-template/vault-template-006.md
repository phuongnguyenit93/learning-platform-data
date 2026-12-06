# Empty Responses, Non-Existent Data, and Required Fields in Spring Vault

When a Java application calls `VaultTemplate.read()`, Vault does not always return a complete secret. The key may not exist yet, a KV v2 version may have been soft-deleted, the token may lack read permission, or the secret may exist while missing a required field. **These situations must be distinguished**: turning every error into `null` or falling back to arbitrary defaults can easily cause the application to run with misconfigured settings or mask security incidents.

This lesson belongs to the **VaultTemplate** chapter of the **SPRING_VAULT** module, covering Java access to HashiCorp Vault via `VaultTemplate`, workload authentication and authorization policies, KV secrets, token/lease lifecycles, Transit encryption, PKI, error handling, monitoring, and integration testing. The focus here is on **empty responses, non-existent data, and required fields** when reading KV secrets; other endpoints may have their own response structures and conventions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish `VaultResponse == null`, `getData() == null`, an empty map, and a map missing required keys.
2. Identify the correct `data` layer for KV v1 and KV v2 before validating schemas.
3. Handle absent fields, `null`, blank strings, wrong types, or invalid values with safe error messages.
4. Distinguish a missing secret from authentication errors, insufficient permissions, connection losses, and data conversion errors.
5. Design a Java service and integration tests to **fail closed** on required secrets while allowing optional values under explicit rules.

## 1. What Outcomes Can a Read Operation Produce?

Basic example:

```java
VaultResponse response = vaultTemplate.read("legacy/app/db");
```

`VaultTemplate.read(path)` queries a relative API path on Vault, excluding the `/v1/` prefix. With KV v1 on mount `legacy`, `legacy/app/db` is the direct read path. After calling it, several states must be distinguished:

| State | Example Observation | Meaning for the Application |
|---|---|---|
| Response present with complete data | `response.getData()` contains `username`, `password` | Can proceed **after validating schema** |
| Response is `null` | Endpoint has no available data; some HTTP 404 flows convert to `null` | Can be treated as **not found** per the operation's contract |
| Response present, `getData() == null` | JSON lacks `data` or endpoint returned an unexpected structure | **Do not conclude** the key does not exist without checking the contract |
| Response present, `getData().isEmpty()` | `"data": {}` | Secret may exist, yet **missing required fields** |
| Map has field equal to `null` or blank string | `"password": null` or `"password": ""` | Field is **invalid**, even though the key is present |
| Map has wrong value type | `"password": 123` | Schema mismatch; do not silently coerce to a string |
| API throws exception | HTTP 403, token error, timeout, TLS, mapper | Classify the error and handle it at the appropriate layer |

**Caution regarding HTTP 404:** For certain `read` operations, Spring Vault interprets "not found" as a `null` return value; for other endpoints, library versions, or error-handler configurations, the application may receive an exception. Do not assume every Vault HTTP 404 results in `null` across all APIs.

```mermaid
flowchart TD
    A["VaultTemplate.read(path)"] --> B{"API call succeeded?"}
    B -->|"Exception"| C["Classify auth / policy / network / server"]
    B -->|"Yes"| D{"response == null?"}
    D -->|"Yes"| E["Not found per endpoint contract"]
    D -->|"No"| F{"Is response.getData() valid?"}
    F -->|"No"| G["Response missing data / contract mismatch"]
    F -->|"Yes"| H{"Required fields present and properly typed?"}
    H -->|"No"| I["Invalid secret schema"]
    H -->|"Yes"| J["Return valid config to business logic"]
```

A critical service, such as a database connectivity service, must generally **halt or report an explicit error** when secrets are missing or malformed. Supplying a default username/password to "keep running temporarily" can connect to the wrong environment or introduce hard-to-spot security flaws.

## 2. Distinguishing `null`, Empty Maps, and Invalid Fields

The three states below are very easy to conflate:

### Secret Does Not Exist or No Version Is Available

Suppose the application looks up key `app/db`, which has not been created yet:

```java
VaultResponse response = vaultTemplate.read("legacy/app/db");
if (response == null) {
    // Resource-absent case according to client/endpoint read behavior.
}
```

In this flow, `response == null` can be interpreted as **not found** once you have verified the API contract and error handler behavior of the Spring Vault version in use.

### Secret Exists Without Properly Structured Data

Simplified JSON response example:

```json
{
  "data": {}
}
```

The application receives a non-null `VaultResponse`, yet `response.getData().isEmpty()` is `true`. If `username` and `password` are required, this is an **invalid secret schema**; do not report it the same way as "key does not exist".

Another case is an endpoint returning `"data": null` or omitting the `data` field. With a KV read API whose contract is known, handle this deliberately: it may indicate an unavailable data version, an anomalous response, or how the endpoint represents a special state. Inspect the API and metadata if business logic requires pinpointing the exact cause.

### Map Has Key, Unusable Value

```json
{
  "data": {
    "username": "demo_user",
    "password": ""
  }
}
```

`containsKey("password")` returns `true`, yet an empty password still violates required constraints. Likewise, `null`, integers, or whitespace-only strings must not be accepted for a password when the contract requires a non-blank string.

| Check | Detects | Insufficient to Confirm |
|---|---|---|
| `response != null` | Response object exists | `data` exists and has valid type |
| `response.getData() != null` | Data map exists | Map has all fields or valid values |
| `!data.isEmpty()` | Map has at least one entry | **All** required fields are present |
| `data.containsKey("password")` | Map has key `password` | Value is non-null, non-empty, right type |
| `value instanceof String text && !text.isBlank()` | Value is a non-blank string | Satisfies all additional business rules |

**Principle:** Validate from the outside in: response → data layer → individual fields → business constraints. Never chain `response.getData().get(...).toString()` without checking prior conditions first.

## 3. KV v1 and KV v2 Place Data at Different Levels

Suppose there are two independent test mounts: `legacy` is KV v1, `secret` is KV v2. The logical key in both is `app/db`.

| Property | KV v1 | KV v2 |
|---|---|---|
| Read path with `VaultTemplate.read()` | `legacy/app/db` | `secret/data/app/db` |
| Contents of `response.getData()` | Direct secret map | Map containing `data` and `metadata` |
| How to retrieve `username` | `response.getData().get("username")` | `((Map<?, ?>) response.getData().get("data")).get("username")`, after type check |
| Version deletion state | No KV v2 versioning | Versions can be soft-deleted/destroyed; metadata remains separately |

### KV v1: `data` Is Directly the Secret

```json
{
  "data": {
    "username": "demo_user",
    "password": "demo-only"
  }
}
```

With KV v1, after confirming response and map validity, read `username` and `password` directly from `getData()`.

### KV v2: `data.data` Is the Actual Secret

```json
{
  "data": {
    "data": {
      "username": "demo_user",
      "password": "demo-only"
    },
    "metadata": {
      "version": 4,
      "destroyed": false,
      "deletion_time": ""
    }
  }
}
```

When calling:

```java
VaultResponse response =
        vaultTemplate.read("secret/data/app/db");
```

`response.getData()` is the **outer wrapper map**. To get `username`, verify `response.getData().get("data")` is a `Map`, then read the business fields. Do not read `username` directly from the outer map and conclude the field is missing.

KV v2 also allows the latest version to be soft-deleted. In that state, a read operation may return no usable version even though metadata and earlier versions remain stored. **Do not infer "key was permanently deleted" from `read()` returning no data.** If you need to inspect history, use the metadata endpoint with appropriate permissions; routine value-reading workloads do not need metadata permissions just to guess state.

### Typed KV API Helps Avoid Unwrapping Mistakes

For KV v2, instead of unwrapping maps manually, you can use:

```java
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponseSupport;

VaultKeyValueOperations kv2 =
        vaultTemplate.opsForKeyValue("secret", KeyValueBackend.KV_2);

VaultResponseSupport<DbSecret> typed =
        kv2.get("app/db", DbSecret.class);

DbSecret secret = typed == null ? null : typed.getData();
```

Here `"secret"` is the **mount** and `"app/db"` is the **logical key**. The KV API understands KV v2 data wrapping and versioning. However, it can still return `null` when no secret is available, or map an object with missing fields. Therefore, **typed DTOs do not replace required-field validation**.

## 4. Designing Required and Optional Fields

Suppose the application needs a connection secret:

```json
{
  "username": "demo_user",
  "password": "demo-only",
  "host": "db.internal",
  "port": 5432,
  "connection_label": "staging-db"
}
```

Illustrative schema specification:

| Field | Required? | Expected Type | Validation |
|---|---|---|---|
| `username` | Yes | `String` | Non-null, non-empty, not all whitespace |
| `password` | Yes | `String` | Non-null, non-empty, not all whitespace |
| `host` | Yes | `String` | Non-null, non-empty; disallow arbitrary strings if an allowlist is required |
| `port` | Yes | Integer | Within range 1–65535 |
| `connection_label` | No | `String` | If present, must be non-blank; must not hold secrets |

An **optional** field does not mean any type is allowed. Adopt an explicit policy: **absent** uses a non-sensitive default; **present with the wrong type** raises a schema error. For example, defaulting `connection_label="unnamed"` is safe if used only for display, whereas defaulting `password="admin"` is unsafe.

Never coerce arbitrary types using `String.valueOf(...)`. If `password` is the number `123`, coercing it to `"123"` hides a broken contract. For `port`, a JSON number may be represented by the mapper as `Integer`, `Long`, or another `Number` subtype; code should verify it is within range and an **exact integer**, without silently truncating decimals.

## 5. Java Example: Validating Responses and Failing Closed

The example below uses Java 17+, Spring Vault, and a preconfigured `VaultTemplate` bean. To illustrate each data layer clearly, the code reads **raw `VaultResponse`**, distinguishes missing keys from malformed maps, and never logs secret values. `Optional.empty()` is reserved strictly for when `read()` returns `null` under the defined contract; cases where a response exists with an invalid structure throw a dedicated exception.

```java
import java.math.BigDecimal;
import java.util.Map;
import java.util.Optional;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class DatabaseSecretReader {

    private final VaultTemplate vaultTemplate;

    public DatabaseSecretReader(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public Optional<DbSecret> readKv1() {
        VaultResponse response = vaultTemplate.read("legacy/app/db");

        if (response == null) {
            return Optional.empty(); // Not found per API in use
        }

        Map<String, Object> data = response.getData();
        if (data == null) {
            throw new InvalidSecretException("KV v1 missing data");
        }

        return Optional.of(toSecret(data));
    }

    public Optional<DbSecret> readKv2() {
        VaultResponse response =
                vaultTemplate.read("secret/data/app/db");

        if (response == null) {
            return Optional.empty(); // No available version
        }

        Map<String, Object> envelope = response.getData();
        if (envelope == null) {
            throw new InvalidSecretException("KV v2 missing envelope");
        }

        Object rawData = envelope.get("data");
        if (!(rawData instanceof Map<?, ?> values)) {
            throw new InvalidSecretException(
                    "KV v2 missing data or invalid structure");
        }

        return Optional.of(toSecret(values));
    }

    private static DbSecret toSecret(Map<?, ?> data) {
        String username = requiredString(data, "username");
        String password = requiredString(data, "password");
        String host = requiredString(data, "host");
        int port = requiredPort(data, "port");
        String label = optionalLabel(data, "connection_label");

        return new DbSecret(username, password, host, port, label);
    }

    private static String requiredString(Map<?, ?> data, String field) {
        if (!data.containsKey(field)) {
            throw new InvalidSecretException(
                    "Missing required field: " + field);
        }

        Object value = data.get(field);
        if (!(value instanceof String s) || s.isBlank()) {
            throw new InvalidSecretException(
                    "Required field has invalid type or is blank: " + field);
        }
        return s;
    }

    private static int requiredPort(Map<?, ?> data, String field) {
        Object value = data.get(field);
        if (!(value instanceof Number number)) {
            throw new InvalidSecretException(
                    "Invalid required numeric field: " + field);
        }

        // Accept JSON number representations without truncating fractional parts.
        final int port;
        try {
            port = new BigDecimal(number.toString()).intValueExact();
        } catch (ArithmeticException | NumberFormatException ex) {
            throw new InvalidSecretException(
                    "Non-integer numeric field: " + field);
        }

        if (port < 1 || port > 65535) {
            throw new InvalidSecretException(
                    "Numeric field out of range: " + field);
        }
        return port;
    }

    private static String optionalLabel(Map<?, ?> data, String field) {
        if (!data.containsKey(field)) {
            return "unnamed"; // Intentional non-sensitive default
        }

        Object value = data.get(field);
        if (!(value instanceof String s) || s.isBlank()) {
            throw new InvalidSecretException(
                    "Invalid optional field: " + field);
        }
        return s;
    }

    public record DbSecret(
            String username,
            String password,
            String host,
            int port,
            String connectionLabel) {

        @Override
        public String toString() {
            return "DbSecret[REDACTED]";
        }
    }

    public static final class InvalidSecretException
            extends RuntimeException {
        public InvalidSecretException(String message) {
            super(message);
        }
    }
}
```

Key highlights of the implementation:

1. **Do not interpret every `null` identically.** `response == null` means the resource is absent per the read contract; `response != null` with an unexpected `data` structure raises a schema error. If Vault/the client returns `null data` to represent a specific KV v2 state, update that branch based on the verified contract.
2. **Check field presence before casting.** `containsKey` pinpoints missing fields; `instanceof String` and `isBlank()` reject null, blank, or mistyped values.
3. **Do not round or truncate numbers.** `BigDecimal(...).intValueExact()` rejects `5432.5` or values outside Java `int` range; valid port bounds are checked afterward.
4. **Intentional defaults only.** Only `connection_label` is optional and non-sensitive. All connection fields are mandatory with no silent fallback.
5. **No secret leaks.** Exceptions include only the field name and error type; `DbSecret.toString()` is redacted. Never log `response`, maps, or passwords elsewhere.

### Callers Decide Whether a Secret Is Mandatory

For a secret **required** to start a service:

```java
DatabaseSecretReader.DbSecret dbSecret = reader.readKv2()
        .orElseThrow(() -> new IllegalStateException(
                "Missing required database configuration secret"));
```

For an **optional** feature that can be disabled when no secret exists, business logic may use `Optional.empty()` to skip enabling the feature. However, if the secret **exists with an invalid schema**, the flow should still fail loudly; never catch `InvalidSecretException` and convert it to `Optional.empty()`. Fallback decisions must reflect explicit business requirements.

## 6. Decision Table: Missing Secret, Schema Error, or System Error?

Reading a secret can fail for reasons outside the schema. The following table helps classify issues before propagating errors to the application:

| Situation | Symptom | How to Handle |
|---|---|---|
| Key does not exist | `read()` may return `null` or endpoint reports 404 | Classify as **not found** after confirming contract; never fabricate dummy credentials |
| KV v2 latest version was soft-deleted | No usable latest version content; metadata may remain | Distinguish unavailable data from **permanent deletion**; inspect metadata when permitted and needed |
| `data` empty, missing `password` | Response exists, but map fails schema | **Invalid secret**, fix source data |
| `password: null` or `password: 123` | Field present with wrong type | **Invalid secret**, do not coerce to string silently |
| `port: 5432.5` or `port: 70000` | Non-integer / out-of-range number | **Invalid secret**, reject before connecting |
| Wrong mount or wrong KV v2 path | May get 404, wrong structure, or endpoint error | Check mount, `/data/`, and KV version |
| Missing `read` policy | Typically HTTP 403 | **Permission denied**, fix ACL/identity; do not return empty |
| Expired or unauthenticated token | Auth/session/token error | Check workload auth and session lifecycle; do not treat as not found |
| TLS, network, timeout, Vault 5xx | HTTP or connection exception | **Unavailable**, enforce timeouts and bounded retries if appropriate |
| Mapper/DTO mismatches JSON | Conversion exception or object with `null` fields | **Invalid schema**, verify structure and validation |

**Never use `catch (Exception e) { return Optional.empty(); }`.** Doing so turns 403s, connection failures, and corrupted data into "no secret", making diagnosis difficult and potentially triggering unsafe fallbacks. If translating Spring Vault exceptions into business error codes, preserve cause distinction and avoid putting sensitive payloads into external error responses.

### Retry Policy

Missing fields, wrong field types, and missing policies require fixing configuration or data; continuous retries will not help. For timeouts or transient Vault 5xx responses, apply **bounded** retries, backoff, and circuit breakers per operational requirements. Measure the impact on startup time, request latency, and cache state; never allow infinite retries that hang the application.

## 7. Minimal Policies, Tokens, and Protecting Sensitive Data

To let the application read just the two illustrative paths:

```hcl
# Read KV v1 at legacy/app/db.
path "legacy/app/db" {
  capabilities = ["read"]
}

# Read KV v2 at secret/data/app/db.
path "secret/data/app/db" {
  capabilities = ["read"]
}
```

A workload that only reads `secret/data/app/db` does not inherently need `list` permission on `secret/metadata/...`. Checking version state via metadata is a separate concern that can be assigned to a dedicated testing/monitoring identity rather than widening production service permissions.

The application should authenticate with a workload identity, such as Kubernetes Auth or AppRole, so Vault checks policies at request time. **An expired or revoked token does not make KV data disappear**, though it causes subsequent read requests to fail. Standard KV secrets typically do not have dynamic leases like database credentials generated by secrets engines; do not equate missing KV data with dynamic secret lease expiration.

When logging or recording metrics:

- Log only the operation name such as `vault.kv.read`, success/failure status, duration, and error category (`not_found`, `invalid_schema`, `permission_denied`, `unavailable`).
- Avoid logging raw `VaultResponse`, entire maps, tokens, passwords, or DTOs containing secrets. Consider masking API paths too if they include tenant names or sensitive identifiers.
- Prevent parser exceptions from echoing raw input values into logs or API responses. The custom exceptions in the example include only field names, never values.
- Never place real secrets in examples, test fixtures, source control, or shell commands stored in history.

## 8. Hands-On Practice and Integration Testing

Use a dedicated test Vault or isolated Vault container. The commands below are illustrative and use dummy values; skip mount creation if the mounts already exist:

```bash
# KV v1 and KV v2 are two separate mounts.
vault secrets enable -path=legacy -version=1 kv
vault secrets enable -path=secret -version=2 kv

# Valid key in KV v1.
vault kv put -mount=legacy app/db \
  username=demo_user password=demo-only host=db.internal port=5432

# Valid key in KV v2.
vault kv put -mount=secret app/db \
  username=demo_user password=demo-only host=db.internal port=5432

# Inspect data to verify test environment.
vault kv get -mount=legacy app/db
vault kv get -mount=secret app/db
```

Note: `vault kv put` CLI may store `port=5432` as a **string**, depending on how data is supplied and the version/invocation path. The Java example in section 5 requires an actual `Number`; prepare typed JSON via an appropriate API or deliberately adjust the schema/mapper to parse string types. Do not silently convert strings to numbers if the contract specifies a JSON number.

### Matrix of Scenarios to Test

| Test Case | Expected Outcome |
|---|---|
| KV v1 has all fields with valid types | `readKv1()` returns `Optional.of(DbSecret)` |
| KV v2 has all fields with valid types | `readKv2()` unwraps `data.data` and returns DTO |
| Path has no key | May return `Optional.empty()` per read contract; no `NullPointerException` |
| Response has `data: {}` | `InvalidSecretException` due to missing required fields |
| Has `username` but missing `password` | Reports missing field name without leaking other values |
| `password` is `null`, `""`, `"   "`, or a number | Rejects invalid type/value |
| `port` is negative, 0, 70000, or 5432.5 | Rejects out-of-range / non-integer value |
| `connection_label` is absent | Uses defined default `"unnamed"` |
| `connection_label` is present as a number | Rejects as schema error |
| KV v2 latest version soft-deleted | Verify "no available version" convention and metadata via authorized test identity |
| Token lacks `read` permission | 403 error is classified rather than turned into `Optional.empty()` |
| Vault timeout or connection loss | Classified as infrastructure error with bounded retries |
| Logs/metrics across all scenarios | No usernames/passwords/tokens/raw responses appear |

**Unit tests** can mock `VaultTemplate.read(...)` with `null` responses, empty `data`, and mistyped maps to verify validation logic. **Integration tests** with a real Vault/container confirm KV v1/v2 API paths, post-soft-delete responses, auth/policy enforcement, and how the library handles HTTP 404/403. Unit tests cannot replace this.

In Windows PowerShell, trailing `\` in Bash examples is not a line continuation character; use single-line commands or valid PowerShell syntax.

## 9. Common Pitfalls

**Treating `null` and `data: {}` as identical.** A missing key differs from an existing secret with an incomplete schema. Proper classification points to the right fix: create the key or update its data.

**Reading KV v2 while forgetting the second `data` layer.** Accessing `response.getData().get("password")` may return `null` even for a valid secret; unwrap `response.getData().get("data")` or use `VaultKeyValueOperations`.

**Checking only `containsKey`.** A field can be `null`, blank whitespace, or the wrong type; verify both value and business constraints.

**Using defaults for required credentials.** Password, username, and host should fail closed if missing; unsafe defaults obscure errors and can open unintended connections.

**Swallowing all exceptions as missing secrets.** HTTP 403, invalid tokens, and network errors all need distinct classification and appropriate monitoring signals.

**Treating KV v2 metadata as proof data is still readable.** Metadata can persist after versions are soft-deleted or destroyed; readability depends on version state.

**Directly logging a DTO containing a password.** Many records/POJOs generate `toString()` with field values; keep secrets out of logs and HTTP debug traces even in error paths.

**Assuming once-read data updates itself.** When a secret rotates, existing Java objects and stale caches do not update automatically. Design a refresh strategy aligned with acceptable staleness.

## Self-Check Questions

1. How do `response == null` and `response.getData().isEmpty()` differ in meaning and handling?
2. If `password` is present as the string `"  "`, why is `containsKey("password")` insufficient?
3. What are the two `data` layers in KV v2? Why does skipping the unwrap step cause false missing-field conclusions?
4. When a token is rejected with HTTP 403, why must it not be converted to `Optional.empty()`?
5. When should optional fields use defaults, and why should sensitive credentials not have defaults?
6. If a KV v2 key has metadata while its latest version is soft-deleted, does that mean the key is guaranteed readable?
7. Which layers should be tested to verify both validation logic and real Vault error behavior?

**Reference Hints:** `read()` can return `null` per endpoint contract or throw an exception; an existing response does not guarantee valid `data`. KV v1 puts the secret directly in `data`, while KV v2 puts it in `data.data`. Required fields must be present, properly typed, and valid; 403, auth, or network failures are not missing-key cases. Combining response checks, schema validation, policies, and integration tests helps Spring Vault applications handle secret configuration reliably.
