# Reading Data with `read()` and `VaultResponse` in Spring Vault

`VaultTemplate` is the primary entry point of Spring Vault when a Java application needs to work directly with HashiCorp Vault. A fundamental operation is calling `read(path)` to retrieve a secret by its Vault API path, then reading the data inside the `VaultResponse` object. Understanding these two steps is especially important when working with KV secrets: KV version 1 and version 2 paths differ, and the returned `data` structure also differs.

This lesson belongs to the **VaultTemplate** section of the **SPRING_VAULT** module. The module focuses on having Java applications access HashiCorp Vault via `VaultTemplate`, using workload-based authentication and authorization policies, as well as exploring token/lease lifecycles, Transit encryption, PKI, error handling, monitoring, and integration testing. In this lesson, we focus on **safely reading data with `read()` and properly interpreting `VaultResponse`**; other authentication mechanisms and engines serve as supporting context.

## Learning Objectives

After this lesson, you will be able to:

- Explain which API `VaultTemplate.read(path)` calls and what `VaultResponse` contains.
- Distinguish between KV v1 and KV v2 paths and data structures.
- Write Java code to read secrets and validate missing or incorrectly typed data before use.
- Identify missing secret errors, insufficient permission errors, authentication errors, and connection errors without exposing sensitive information.
- Design secret-reading tests and configure minimal `read` permissions.

## 1. Secret Reading Flow: From Java to Vault

`VaultTemplate` implements the `VaultOperations` interface, providing methods to interact with Vault. The method used in this lesson is:

```java
VaultResponse response = vaultTemplate.read("secret/data/app/db");
```

The argument passed in is the **relative Vault API path**, without the server URL and without the `/v1/` prefix. With the example above, Spring Vault issues an HTTP request equivalent to `GET /v1/secret/data/app/db` to the configured Vault server. `VaultTemplate` uses the authentication mechanism wired into it to send the request; Vault evaluates the policy before returning data.

```mermaid
flowchart LR
    A[Java Application] --> B["VaultTemplate.read(path)"]
    B --> C["GET /v1/{path}"]
    C --> D["Vault: authenticate and check policy"]
    D --> E[Secrets engine]
    E --> F["VaultResponse"]
    F --> G["response.getData()"]
```

The example above assumes the application already has a `VaultTemplate` bean configured with a valid endpoint, TLS, and authentication method. In operational environments, you should use a workload identity (such as Kubernetes or an appropriate AppRole) and a policy that only allows reading the necessary paths. **Never place a Vault token or production password directly in source code.**

### What Data Does `VaultResponse` Contain?

Vault typically returns JSON containing top-level fields such as `request_id`, `lease_id`, `renewable`, `lease_duration`, `data`, `warnings`, and other related fields depending on the endpoint. Spring Vault maps the response into `VaultResponse`; the secret portion is accessed via:

```java
Map<String, Object> data = response.getData();
```

Key point to remember: `getData()` returns **a map of the outer-level `data` field of the HTTP response**, which is not guaranteed to directly contain business keys like `username` or `password`. The map shape depends on the secrets engine and API path. The `VaultResponse` object may also carry lease information from the response, but **a regular KV secret is not a dynamic credential with a lease that needs renewal**; do not infer secret lifecycle solely from the presence of lease fields.

## 2. KV v1 vs. KV v2 Paths and Data

Suppose the logical key the application needs is `app/db` in a KV engine. We use two *different* mounts to illustrate because KV v1 and KV v2 cannot be configured simultaneously on the same mount:

| Aspect | KV v1 | KV v2 |
|---|---|---|
| Example mount | `legacy` | `secret` |
| Logical key | `app/db` | `app/db` |
| `read(...)` path | `legacy/app/db` | `secret/data/app/db` |
| `response.getData()` | Key/value pairs of the secret | Map containing `data` (secret) and `metadata` (version, timestamps, ...) |
| Versioning support | No | Yes |
| Example read ACL | `legacy/app/db` | `secret/data/app/db` |

Reference CLI commands for a test Vault environment (omit `secrets enable` if the mount already exists):

```bash
# KV v1: mounted at legacy
vault secrets enable -path=legacy -version=1 kv
vault kv put -mount=legacy app/db username=demo_user password=demo-only

# KV v2: mounted at secret
vault secrets enable -path=secret -version=2 kv
vault kv put -mount=secret app/db username=demo_user password=demo-only
vault kv get -mount=secret app/db
```

`demo-only` is purely an illustrative value, not real login credentials. With the `vault kv` CLI, you enter the *mount* and *logical key*; when calling `VaultTemplate.read()` directly, you must use the **corresponding API path**. For KV v2, the `/data/` segment is an essential part of the API.

### KV v1 Case

Reading `legacy/app/db` may return simplified JSON like the following:

```json
{
  "data": {
    "username": "demo_user",
    "password": "demo-only"
  }
}
```

In this case, `response.getData().get("username")` is `"demo_user"`.

### KV v2 Case

Reading `secret/data/app/db` may return simplified JSON like the following:

```json
{
  "data": {
    "data": {
      "username": "demo_user",
      "password": "demo-only"
    },
    "metadata": {
      "version": 1,
      "destroyed": false,
      "deletion_time": ""
    }
  }
}
```

For KV v2, the expression `response.getData().get("username")` typically returns `null`: the `username` key resides inside **`response.getData().get("data")`**. The outer `data` level is Vault's general response field; the inner `data` level is the KV v2 secret content. The `metadata` field contains version information, not credential data.

> **Note:** The JSON snippets above are abbreviated for structural clarity. Actual responses contain additional top-level fields, and KV v2 metadata may include many other attributes. Do not tightly couple your code to an exact illustrative JSON shape.

## 3. Java Example: Safely Reading `VaultResponse`

The example below uses Java 17+, Spring, and a **preconfigured** `VaultTemplate` bean. The service supports both KV engines to demonstrate differences in paths and data extraction. Reading a secret is a point-in-time operation; the code does not automatically watch for subsequent changes in Vault.

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class DatabaseSecretReader {

    private final VaultTemplate vaultTemplate;

    public DatabaseSecretReader(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    // Example when mount "legacy" uses KV v1.
    public DbSecret readKv1() {
        VaultResponse response = vaultTemplate.read("legacy/app/db");
        return toDbSecret(requiredData(response));
    }

    // Example when mount "secret" uses KV v2.
    public DbSecret readKv2() {
        VaultResponse response = vaultTemplate.read("secret/data/app/db");
        Map<?, ?> envelope = requiredData(response);

        Object nestedData = envelope.get("data");
        if (!(nestedData instanceof Map<?, ?> secretData)) {
            throw new IllegalStateException("Vault KV v2 returned an invalid data structure");
        }

        return toDbSecret(secretData);
    }

    private static Map<?, ?> requiredData(VaultResponse response) {
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Secret data not found in Vault");
        }
        return response.getData();
    }

    private static DbSecret toDbSecret(Map<?, ?> values) {
        return new DbSecret(
                requiredString(values, "username"),
                requiredString(values, "password"));
    }

    private static String requiredString(Map<?, ?> values, String key) {
        Object value = values.get(key);
        if (value instanceof String text && !text.isBlank()) {
            return text;
        }
        throw new IllegalStateException("Secret is missing a valid field: " + key);
    }

    public record DbSecret(String username, String password) {
        // Prevent the record's default toString() from accidentally printing the password to logs.
        @Override
        public String toString() {
            return "DbSecret[REDACTED]";
        }
    }
}
```

Reading `VaultResponse` as shown above provides three layers of defense: verifying that the response/`data` exists, verifying the nested `data` wrapper of KV v2, and validating the type and value of required fields. Error messages only state the **field name and status**, without putting secret values into exceptions or logs.

In a Spring application, `DatabaseSecretReader` can be injected into other services to retrieve connection credentials when needed. Before deploying, choose an appropriate configuration loading and refresh strategy; reading once at startup will not automatically pick up values updated later in Vault.

### When to Use Typed APIs or KV Operations?

`VaultOperations` also provides APIs that map data into Java types, for example `read(path, MyType.class)` returning `VaultResponseSupport<MyType>`. This mapping mechanism requires understanding the endpoint's exact JSON; with KV v2, there is an extra inner `data` layer, so do not assume the mapping works the same as KV v1.

If the application works primarily with KV v2, consider `vaultTemplate.opsForKeyValue("secret", KeyValueBackend.KV_2)` and the `get(...)` operations of `VaultKeyValueOperations`. This API understands KV engine semantics and reduces the risk of mixing up API paths and logical keys. Whichever API you choose, you must still handle missing data, access permissions, and protecting sensitive information.

## 4. Policies and Authentication Determine Whether `read()` Succeeds

A valid Vault token **does not mean** the token has permission to read every secret. Vault checks capabilities on the actual API path. For example, to allow a workload to read only the KV v2 key `app/db` in mount `secret`, you can use an HCL policy:

```hcl
path "secret/data/app/db" {
  capabilities = ["read"]
}
```

If reading KV v1 at `legacy/app/db`, the corresponding policy path is `legacy/app/db`. With KV v2, granting permission on `secret/app/db` will not match the data-read API path `secret/data/app/db`. The `list` capability on the metadata path is a separate need; reading a specific key here does not require broadening permissions just to list keys.

Workloads receive policies through the organization's deployed authentication method, such as Kubernetes authentication or AppRole. Grant permissions to the right application identity, review policies periodically, and ensure sessions/tokens remain valid. An expired or revoked token can cause `read()` to fail even when the path and data structure are correct.

## 5. Distinguishing Missing Data from Access Errors

`VaultTemplate.read()` is not guaranteed to always return an object containing a valid map. Depending on the endpoint and error type, you may receive `null` or encounter an exception from the Vault/HTTP/connection layer. In particular, **never catch all exceptions and turn them into "secret does not exist"**: doing so hides access permission errors and system failures.

| Symptom | Common Cause | How to Handle |
|---|---|---|
| `response == null` or no `data` | No data found at the path being read; KV v2 version deleted or key not yet created | Check mount, key, version, and endpoint behavior; return a controlled business error |
| Response has `data` but misses `username` | Confused KV v1/KV v2 or secret does not match expected schema | Check KV v2's nested `data` layer and required schema |
| HTTP 403 / permission-related exception | Policy lacks `read` on the API path, or identity does not match | Check ACL and workload identity; do not over-privilege |
| HTTP 401 or token/session error | Invalid authentication, expired or revoked token | Check authentication configuration and session/token lifecycle |
| Timeout, connection loss, Vault 5xx | Network, TLS, Vault server, or service status | Observe metrics/logs with sensitive data stripped; retry with limits only for transient errors |

In many Spring Vault read flows, a 404 response is interpreted as `null`; however, exact behavior depends on the endpoint, library version, and error-handling configuration. Test against the actual version you are using. Do not rely on a single return type to classify all errors.

### Application Error-Handling Principles

1. **Classify errors:** separate missing data, schema mismatch, missing permissions, authentication errors, and service errors; return consistent internal error codes to callers.
2. **Limit retries:** apply backoff and a maximum retry count only for transient errors (such as timeouts/5xx). Never retry indefinitely on 403 or malformed secrets.
3. **Keep secrets out of logs:** never log `VaultResponse`, the entire map from `getData()`, `password` values, tokens, or `toString()` of DTOs containing secrets.
4. **Observe without leaking data:** you can record the operation name, success/failure status, latency, and error category; consider restricting even the path if the path name is sensitive.
5. **Secure configuration:** configure HTTPS endpoints, trust store/TLS, and workload identity in infrastructure; avoid hardcoding access credentials.

## 6. Hands-On Practice: Testing Secret Reads

Use a dedicated test Vault instance, create a KV v2 mount named `secret`, store the key `app/db` with dummy values, and grant a policy with only the `read` capability on `secret/data/app/db` to the test identity. Then call `readKv2()` from an application configured with `VaultTemplate` and verify that the DTO receives both fields properly. Try updating the values using `vault kv put -mount=secret app/db ...` and read again to confirm the application receives the new version on the next read.

Scenarios to test:

| Scenario | Expected Result |
|---|---|
| KV v2 key exists, valid policy | Reads `username` and `password`; unwraps the inner `data` layer properly |
| Accessing KV v1 on mount `legacy` | Reads keys directly from `response.getData()` |
| Non-existent path | Application classifies as missing secret without throwing `NullPointerException` |
| Token has permission on wrong path, e.g., `secret/app/db` | Vault denies KV v2 access; application identifies a permission error |
| Secret missing `password` or `password` is not a string | Application rejects malformed schema with a message containing no secret values |
| Vault temporarily unreachable | Application reports a controlled service error without infinite retries |
| Inspect logs across all scenarios | No tokens, passwords, or full response contents appear |

Integration tests should run against a real Vault or an isolated Vault container to verify the API path, policy, and KV v2 data layer together. Unit tests with a mocked `VaultTemplate` are useful for `null` branches and schema checks, but they cannot replace integration tests for ACLs and API paths.

## 7. Common Pitfalls

**Confusing the logical key with the API path.** `vault kv get -mount=secret app/db` uses the logical key; `vaultTemplate.read("secret/data/app/db")` uses the KV v2 API path. Omitting `/data/` usually hits the wrong endpoint.

**Assuming `VaultResponse.getData()` is always the actual secret.** With KV v2, you must fetch the nested `data` field; with other engines like Transit or PKI, the response structure can differ even further. Always follow the contract of the endpoint being called.

**Assuming read permission is automatically included.** Successful authentication only provides an identity/token; policies govern which operations are allowed. Grant permissions on specific paths following the principle of least privilege.

**Confusing metadata/lease with KV lifecycle.** KV v2 versioning and version deletion status differ from dynamic secrets with lease durations. The token/session used to access Vault also has an independent lifecycle from the stored KV values.

**Using `read()` as an auto-sync mechanism.** Each `read()` is an on-demand data fetch; to handle secret changes, the application must actively design re-reading, caching/TTL (if appropriate), or another configuration strategy.

## Self-Check Questions

1. Why is `vaultTemplate.read("secret/app/db")` not the right KV v2 read path when the mount is named `secret`?
2. For a KV v2 `VaultResponse`, through which map layers do you access `username`?
3. How should a read failure caused by a missing secret and one caused by a token lacking `read` permission be handled differently?
4. Why should you never directly log a `VaultResponse` object or a Java record containing a password?

**Reference Hints:** KV v2 requires the path `secret/data/app/db`; the data resides at `response.getData().get("data")`; missing secrets must be distinguished from ACL/authentication errors; logging the full response or DTO can expose secret values. Once you master these points, you have the foundation to continue with writing data, specialized KV APIs, and other Spring Vault secrets engines.
