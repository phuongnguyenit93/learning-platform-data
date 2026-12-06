# VaultResponse, VaultResponseSupport, and Business Data

## Lesson Objectives

When a Java application accesses HashiCorp Vault using Spring Vault, the returned result contains more than just the information the application needs (passwords, API keys, connection settings). Vault also returns **response envelope metadata** such as request IDs, lease details, warnings, and sometimes authentication information. The two types `VaultResponse` and `VaultResponseSupport<T>` allow Java to represent these parts without mixing them with business data.

After this lesson, you will be able to:

1. Distinguish `VaultResponse` from `VaultResponseSupport<T>` and determine the data type returned by `getData()`.
2. Separate business data from metadata, lease details, and authentication information in a Vault response.
3. Read secrets using `VaultOperations`/`VaultTemplate` and `VaultKeyValueOperations`, including the differences between KV v1 and KV v2.
4. Map secrets into a `Map<String, Object>` or a specific Java type while handling missing or invalid data.
5. Avoid leaking secrets during error diagnostics, logging, and testing.

> **Scope:** This lesson focuses on **response structure and data mapping** in Spring Vault. Setting up workload authentication methods, issuing policies, renewing tokens/leases, Transit encryption, and issuing PKI certificates are mentioned for context; each of those topics requires its own workflow. The examples assume the application already has a properly configured `VaultOperations`/`VaultTemplate` and a Vault policy allowing reads on the corresponding paths.

## 1. Understanding Vault Responses Before Mapping

Vault exposes its API over HTTP. A successful response from many endpoints has a general JSON shape similar to the following (values are illustrative only):

```json
{
  "request_id": "request-example",
  "lease_id": "",
  "renewable": false,
  "lease_duration": 0,
  "data": {
    "apiKey": "<secret-value>",
    "endpoint": "https://payments.internal.example"
  },
  "warnings": null
}
```

Read the structure above in **two layers**:

```text
Vault Response
├── request_id, lease_id, lease_duration, renewable, warnings, ...
│   └── Envelope information: request tracking and secret lifecycle
└── data
    └── Data returned by the secrets engine
        ├── apiKey
        └── endpoint
```

`data` is the name of a **field in the Vault response**; it does not automatically equate to a validated Java object. For some secrets engines, the `data` field itself contains additional nested structural layers. For certain authentication APIs, the key payload may live under `auth`; for some PKI responses, the payload contains certificate and key fields. Therefore, you should understand the endpoint being called before deciding how to map it.

In the payment service example, the business data consists of `apiKey` and `endpoint`. `request_id` helps with tracing, while `lease_id` and `lease_duration` describe the lifecycle of a leased secret when the endpoint provides that information. Do not put envelope fields into the `PaymentSecret` class just because they appear in the same JSON response.

## 2. How Do `VaultResponseSupport<T>` and `VaultResponse` Differ?

Both classes are in the `org.springframework.vault.support` package:

```java
public class VaultResponseSupport<T> { /* data of type T */ }

public class VaultResponse
        extends VaultResponseSupport<Map<String, Object>> { /* ... */ }
```

The snippet above illustrates the **type relationship**, not code to rewrite in your project. `VaultResponseSupport<T>` is the generic type holding data of type `T` and the response envelope information; `VaultResponse` is the specialized variant where `data` is mapped into a `Map<String, Object>`.

| Aspect | `VaultResponse` | `VaultResponseSupport<T>` |
|---|---|---|
| Return type of `getData()` | `Map<String, Object>` | `T` |
| Common use cases | Reading secrets without a predefined schema, working directly with the API | Reading secrets with a defined Java schema, or responses from specialized APIs |
| Advantages | Flexible with varying keys | Easy to use typed properties, reduces manual casting |
| What to watch out for | Must check keys, value types, and data existence | Must ensure the JSON structure matches the target Java type |
| Envelope information | Yes | Yes |

### 2.1. Key Methods to Remember

| Method | Meaning | Notes |
|---|---|---|
| `getData()` | Gets the response data payload, which may be `null` | Does not guarantee that the secret exists or contains all business fields |
| `getRequiredData()` | Gets the data and requires it to be non-`null` | Throws `IllegalStateException` if **the response's data payload** is `null`; does not handle the case where **the response itself** is `null` |
| `getRequestId()` | Gets the request ID returned by Vault, if present | Useful for correlating with Vault-side logs without logging secret values |
| `getLeaseId()` | Gets the lease ID, if present | Not all secrets have a lease |
| `getLeaseDuration()` | Gets the lease duration provided by the response, in seconds | Should not be treated as the lifetime of every KV value |
| `isRenewable()` | Indicates whether the lease in the response can be renewed | Does not mean the application has already renewed the lease successfully |
| `getWarnings()` | Gets warnings returned by Vault, if any | Inspect messages before writing them to logs |
| `getAuth()` | Gets the authentication payload, if returned by the endpoint | May contain tokens or sensitive data; do not log raw contents |
| `getMetadata()` | Gets the response metadata, if present | Do not assume it is KV v2 version metadata |

`getData()` returning `null` is a valid case at the object level. `getRequiredData()` is simply a way to assert the assumption that "this response must have data" and fails when that assumption does not hold. Neither method **replaces** business validation, such as verifying that `apiKey` is not blank or that a URL is properly formatted.

### 2.2. Avoiding Confusion Between Response Metadata and Business Data

Suppose Vault returns database account credentials from a dynamic secrets engine:

```json
{
  "request_id": "request-db-example",
  "lease_id": "database/creds/reporting/lease-example",
  "lease_duration": 3600,
  "renewable": true,
  "data": {
    "username": "generated-user",
    "password": "<secret-value>"
  }
}
```

Here, `username` and `password` are the data used to connect to the database. `lease_id`, `lease_duration`, and `renewable` describe the lifecycle of the credentials issued by Vault. If you only store the two business fields and ignore the lease, the application may continue using expired credentials. Tracking, renewing, and revoking leases require Spring Vault's appropriate lifecycle management mechanisms rather than assuming every read result has the same lifespan.

Conversely, a static secret stored in KV typically does not have a renewable lease like dynamic credentials. Do not use `getLeaseDuration() == 0` to infer that KV secrets "never need rotation"; your system's rotation policy may still require periodic value updates.

## 3. Reading Flexible Data with `VaultResponse`

When you do not yet need a dedicated DTO or when secrets have flexible attributes, `VaultResponse` is a straightforward starting point. The following snippet uses KV v1 mounted at `legacy-kv`:

```java
import java.util.Map;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

public final class LegacyPaymentReader {
    private final VaultKeyValueOperations keyValue;

    public LegacyPaymentReader(VaultOperations vaultOperations) {
        this.keyValue = vaultOperations.opsForKeyValue(
                "legacy-kv", KeyValueBackend.KV_1);
    }

    public String readEndpoint() {
        VaultResponse response = keyValue.get("payments/runtime");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Payment configuration not found");
        }

        Map<String, Object> data = response.getRequiredData();
        Object endpoint = data.get("endpoint");

        if (!(endpoint instanceof String url) || url.isBlank()) {
            throw new IllegalStateException("Missing valid endpoint");
        }

        return url;
    }
}
```

The example uses Java 16+ pattern matching for `instanceof`; on older Java versions, check the type and cast using traditional syntax.

The reading flow has four steps: (1) choose the KV mount and version; (2) read the path **relative to the mount**; (3) verify that the result exists; (4) retrieve `data` and validate each business value. `getRequiredData()` only prevents `data == null`; it does not guarantee that the `endpoint` key exists or holds a string.

### When Should You Choose `Map`?

- The system must read secrets whose key sets vary by environment or by customer.
- You are writing a generic adapter without knowing the Java object type ahead of time.
- You need to inspect a response structure while integrating a new endpoint **in a test environment**, without printing secret values to logs.

Once the structure stabilizes, a typed DTO usually makes business code clearer. With `Map` data, avoid using `String.valueOf(data.get("apiKey"))` to mask a `null` value: the literal string `"null"` could be mistaken for a valid secret.

## 4. Typed Mapping with `VaultResponseSupport<T>`

Suppose KV v2 is mounted at `secret`, and the logical path `payments/runtime` contains the following fields:

```json
{
  "apiKey": "<secret-value>",
  "endpoint": "https://payments.internal.example",
  "timeoutSeconds": 5
}
```

A Java 17+ application can describe the business data with a `record`:

```java
public record PaymentSecret(
        String apiKey,
        String endpoint,
        Integer timeoutSeconds
) {}
```

This is **business data**—it does not include `request_id`, `lease_id`, or other internal response attributes. Keeping `timeoutSeconds` as `Integer` instead of `int` in this example lets you detect when the property is missing (`null`), rather than silently receiving a default value of `0`.

Use the `get(path, Class<T>)` overload on `VaultKeyValueOperations`:

```java
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponseSupport;

public final class PaymentSecretReader {
    private final VaultKeyValueOperations keyValue;

    public PaymentSecretReader(VaultOperations vaultOperations) {
        this.keyValue = vaultOperations.opsForKeyValue(
                "secret", KeyValueBackend.KV_2);
    }

    public PaymentSecret load() {
        VaultResponseSupport<PaymentSecret> response =
                keyValue.get("payments/runtime", PaymentSecret.class);

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("No secret found for payment service");
        }

        PaymentSecret secret = response.getRequiredData();

        if (secret.apiKey() == null || secret.apiKey().isBlank()) {
            throw new IllegalStateException("Secret is missing apiKey");
        }
        if (secret.endpoint() == null || secret.endpoint().isBlank()) {
            throw new IllegalStateException("Secret is missing endpoint");
        }
        if (secret.timeoutSeconds() == null || secret.timeoutSeconds() <= 0) {
            throw new IllegalStateException("timeoutSeconds must be a positive number");
        }

        return secret;
    }
}
```

`VaultResponseSupport<PaymentSecret>` represents **the entire response with metadata**; `PaymentSecret` is only the object returned from `response.getData()`. Spring Vault converts the read data into `PaymentSecret.class` according to the configured JSON/mapping settings. Properties in the secret must match the data types and naming conventions supported by the mapper; on Java versions that do not support `record`, you can use a POJO with an appropriate constructor and accessors.

Key takeaway to remember:

```text
VaultKeyValueOperations.get("payments/runtime", PaymentSecret.class)
                │
                ▼
VaultResponseSupport<PaymentSecret>
                │
                ├── getRequestId()      → envelope information (if present)
                ├── getLeaseDuration()  → lease information (if present)
                └── getData()           → PaymentSecret
                                             ├── apiKey
                                             ├── endpoint
                                             └── timeoutSeconds
```

**The main benefit of typed reading** is that the rest of the application does not need to work with `Map<String, Object>` and repeat manual casts. However, a typed data class does not replace validation. For example, a misspelled field name, an unconvertible numeric value, or a nested structure mismatch can cause mapping failures; having a Java type does not prove a secret is valid from a business standpoint.

## 5. Most Common Pitfall: KV v1, KV v2, and the Two `data` Layers

Vault KV supports two API styles. **KV v1** does not store version history for each secret. **KV v2** supports versioning and returns a nested JSON structure from its data endpoint.

### 5.1. KV v1: Data Sits Directly Under `data`

For an example endpoint `secret/orders`, a KV v1 response might look like this:

```json
{
  "data": {
    "apiKey": "<secret-value>"
  }
}
```

When using `vaultOperations.read("secret/orders")`, `VaultResponse.getData()` provides a `Map` containing the `apiKey` key (assuming the secret exists and Vault permits access).

### 5.2. KV v2: An Extra `data` Layer Nested Inside the Response Data Payload

With a KV v2 mount named `secret`, the actual HTTP endpoint for reading a secret has a path like `secret/data/orders`. Abbreviated response:

```json
{
  "data": {
    "data": {
      "apiKey": "<secret-value>"
    },
    "metadata": {
      "version": 3,
      "created_time": "2026-01-01T00:00:00Z"
    }
  }
}
```

Therefore, if you call the generic `vaultOperations.read("secret/data/orders")` API, pay attention to the structure:

```text
VaultResponse.getData()
    └── map containing KV v2 "data" and "metadata"
        ├── "data"     → map containing apiKey (business data)
        └── "metadata" → KV v2 version metadata
```

Direct read example:

```java
VaultResponse response = vaultOperations.read("secret/data/orders");
if (response == null || response.getData() == null) {
    throw new IllegalStateException("Orders secret not found");
}

Map<String, Object> outerData = response.getRequiredData();
Object innerData = outerData.get("data");
if (!(innerData instanceof Map<?, ?> values)) {
    throw new IllegalStateException("KV v2 response is missing valid data");
}

Object key = values.get("apiKey");
if (!(key instanceof String apiKey) || apiKey.isBlank()) {
    throw new IllegalStateException("Missing valid apiKey");
}

// Use apiKey internally; never log the value directly.
```

In this example, `outerData.get("metadata")` is the **KV v2 secret version metadata**. This is different from arbitrarily assuming that `response.getMetadata()` on `VaultResponseSupport` always contains the version. The two structures come from different sources and must be read according to the API being used.

### 5.3. Choosing `VaultKeyValueOperations` to Avoid Manual Unwrapping

Spring Vault provides `VaultKeyValueOperations` to abstract away path construction and data structure differences between KV v1 and KV v2:

```java
VaultKeyValueOperations kv = vaultOperations.opsForKeyValue(
        "secret", KeyValueBackend.KV_2);

VaultResponse response = kv.get("orders");
if (response == null) {
    throw new IllegalStateException("Orders secret does not exist");
}

Map<String, Object> businessData = response.getRequiredData();
Object key = businessData.get("apiKey");
```

In this case, `businessData` holds business fields such as `apiKey`; the caller does not need to prepend `data/` to the path or unwrap `data.data` manually. Similarly, the `kv.get("orders", PaymentSecret.class)` overload returns data already mapped to a typed Java object.

| Reading Approach | Path Passed In | Data to Extract |
|---|---|---|
| `vaultOperations.read(...)` with KV v1 | Full path, e.g., `legacy-kv/orders` | `response.getData().get("apiKey")` |
| `vaultOperations.read(...)` with KV v2 | Full API path, e.g., `secret/data/orders` | `response.getData().get("data")`, then retrieve `apiKey` from the inner map |
| `opsForKeyValue("secret", KV_2).get(...)` | Relative logical path, e.g., `orders` | `response.getData().get("apiKey")` |
| `opsForKeyValue("secret", KV_2).get(..., PaymentSecret.class)` | Relative logical path, e.g., `payments/runtime` | `response.getData()` typed as `PaymentSecret` |

Do not call `opsForKeyValue("secret", KV_2).get("data/orders")`: `data/` belongs to the KV v2 HTTP API path, not the logical path passed to Spring Vault's KV API. If you need to query a **specific version** or explicitly manipulate version metadata, use the dedicated `VaultVersionedKeyValueOperations` API.

## 6. Handling Missing Data, Mapping Errors, and Authorization Boundaries

A secret-reading method in a real-world application should distinguish at least three scenarios:

| Scenario | Possible Symptoms | Recommended Handling |
|---|---|---|
| No secret exists at the read path | `get(...)`/`read(...)` returns `null` when not found | Check `response == null` first; decide whether missing configuration is a startup failure |
| Response exists, but `data` is empty, missing fields, or wrong type | `getData() == null`, missing keys, mismatched value types, or DTO conversion failure | Validate schema, data types, and required fields; report errors referencing the field name, not the secret value |
| Insufficient permissions, authentication failure, lost connection, or server error | Vault/Spring Vault throws an access, authentication, or I/O exception | Categorize failures by authorization, authentication, and connectivity; avoid treating all errors as "secret does not exist" |

Key principle: **never turn a 403 error into `null` data** just to keep running. Vault policy permissions, workload identity, and mount/path names should be investigated for the root cause. Likewise, a deserialization error must not be turned into an empty default value for a required credential.

A typed read validation pattern should follow this sequence:

1. Identify the correct mount and engine version, and use the appropriate path.
2. Read the secret and handle a missing response separately.
3. Check `response.getData()` or use `getRequiredData()` once `response != null` is guaranteed.
4. Validate business values (non-blank, valid format, allowed range).
5. Pass only the validated object to the consuming component; avoid keeping unnecessary copies of secrets.

### Safe Logging and Monitoring

**Do not** log the entire `VaultResponse`, `VaultResponseSupport<T>`, `response.getData()`, or a DTO containing a password/token/API key. Also avoid relying on the auto-generated `toString()` of a Java `record`: it can expose all field values, including `apiKey`.

You may log controlled details such as the operation name, **non-sensitive** mount/path names, success/failure status, query duration, and request ID from `getRequestId()` if operational policy permits. Before logging any metadata, warnings, or auth payloads, consider whether they could contain sensitive information. Never log `getAuth()` or raw secret values.

If a secret has a dynamic lease, the lease information in the response helps observe its lifecycle. However, renewal and revocation are usually managed through Spring Vault's dedicated mechanisms, such as lease and session management; do not assume that every call to `getData()` also renews a lease or token.

## 7. Integration Example: Which Class Should a Java Service Choose?

Suppose a Spring service needs configuration to call a payment gateway:

```text
Java Application
    │
    ├── Authenticate with Vault using a method suited to the workload
    │
    └── VaultOperations / VaultTemplate
            │
            └── opsForKeyValue("secret", KV_2)
                    │
                    └── get("payments/runtime", PaymentSecret.class)
                            │
                            └── VaultResponseSupport<PaymentSecret>
                                    └── getRequiredData()
                                            └── PaymentSecret → PaymentClient
```

`PaymentClient` only needs `endpoint` and `apiKey`; it does not need to know whether the raw HTTP result contained a `request_id`. The Vault reader component is responsible for choosing the path, decoding/mapping, validating data, and deciding how to report errors. This separation keeps payment logic independent of Vault's response format.

Common choices:

| Need | Type to Consider | Why |
|---|---|---|
| Exploring or reading secrets with flexible keys | `VaultResponse` | Data is `Map<String, Object>` |
| Using a business configuration with a stable schema | `VaultResponseSupport<YourDto>` | Calling code gets clear properties and types |
| Reading KV v1 or KV v2 without manually unwrapping HTTP structures | `VaultKeyValueOperations` | Paths and KV structures are handled according to the chosen version |
| Reading/writing specific KV v2 versions | `VaultVersionedKeyValueOperations` | Supports `Versioned<T>` and version metadata |
| Receiving leased dynamic secrets | Specialized response or `VaultResponseSupport<T>` with lease management | Must handle expiration and secret lifecycle |

These are design criteria, not rigid rules: the final choice depends on the Vault endpoint, Spring Vault version, data schema, and operational requirements of your application.

## 8. Practice and Self-Check Questions

### Exercise 1 — Reading a Secret as a Map

Create KV v1 at the test mount `training-kv`, with the logical path `demo/payment` and fields `endpoint` and `timeoutSeconds`. Write code using `VaultKeyValueOperations.get(...)` to read and validate both fields. Try deleting `endpoint` and observe how your validation function reacts. Do not embed real Vault tokens or secrets in source code or logs.

### Exercise 2 — Reading a Typed Secret from KV v2

Create KV v2 at the test mount `training-secret` and store the same structure. Define a `PaymentSecret` matching the schema, then call `get("demo/payment", PaymentSecret.class)`. Compare the two ways of accessing `response.getData()` between `VaultResponse` and `VaultResponseSupport<PaymentSecret>`. Try writing an incompatible type for `timeoutSeconds` to observe the mapping or validation error.

### Exercise 3 — Identifying Data Layers

Given the abbreviated KV v2 response:

```json
{
  "request_id": "req-42",
  "data": {
    "data": {
      "username": "app-user",
      "password": "<secret-value>"
    },
    "metadata": { "version": 7 }
  }
}
```

Identify:

1. Which fields are business data to map into `DatabaseCredentials`?
2. If reading with `vaultOperations.read("training-secret/data/demo/db")`, which `data` levels must you traverse to get `username`?
3. If reading with `opsForKeyValue("training-secret", KV_2).get("demo/db", DatabaseCredentials.class)`, what type does `getData()` return?
4. Can you conclude that `lease_duration == 0` means a KV value does not need rotation?

**Suggested Answers:** (1) `username`, `password`; (2) the response's `data` field, followed by the inner `data` key holding the KV v2 secret; (3) `DatabaseCredentials`, when mapping succeeds and data is present; (4) no, rotation is a separate secrets management policy and is not inferred from a response's lease duration.

## 9. Key Takeaways

- `VaultResponseSupport<T>` represents a Vault response with a data payload of type `T`; `VaultResponse` is the case where the data type is `Map<String, Object>`.
- `getData()` can return `null`; `getRequiredData()` throws `IllegalStateException` when **data** is absent, but it does not handle a `null` `response` variable.
- Business data is extracted from the `data` section at the appropriate nesting level; lease, auth, warnings, and request ID fields are envelope details with distinct purposes.
- KV v2 adds an extra `data` layer when calling the endpoint directly. `VaultKeyValueOperations` lets applications access data via logical paths and avoids manual JSON unwrapping.
- Typed mapping clarifies the data contract, but you must still validate required fields, handle access errors properly, and avoid exposing secrets in logs.

## References

- [Spring Vault — `VaultResponseSupport<T>` API](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/support/VaultResponseSupport.html): data types, metadata, leases, and accessors such as `getData()`/`getRequiredData()`.
- [Spring Vault — `VaultResponse` API](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/support/VaultResponse.html): inheritance relationship `VaultResponseSupport<Map<String, Object>>`.
- [Spring Vault — `VaultKeyValueOperations` API](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/core/VaultKeyValueOperations.html): `get(String)` and `get(String, Class<T>)` overloads.
- [Spring Vault — Vault Secrets Engines](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html): distinguishing KV v1, KV v2, versioned APIs, and direct KV reads.
