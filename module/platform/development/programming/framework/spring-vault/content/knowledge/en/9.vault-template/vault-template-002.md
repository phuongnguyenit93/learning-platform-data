# Writing Data with `write()` and Input Objects in Spring Vault

In **Spring Vault**, `VaultTemplate` lets a Java application send requests to HashiCorp Vault without writing an HTTP client from scratch. After reading via `read()`, the next essential skill is **writing data** with `write(path, body)`: choosing the right API path, preparing a Java object to be serialized into JSON, and understanding the response as well as error cases.

This lesson belongs to the **VaultTemplate** chapter of the **SPRING_VAULT** module. The module scope covers accessing Vault from Java, workload authentication, authorization policies, KV secrets, token and lease lifecycles, Transit encryption, PKI, error handling, monitoring, and integration testing. This lesson dives into **`write()` and input objects**, primarily with KV v1/KV v2; differences across other secrets engines are noted when deciding on request structures.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how `VaultTemplate.write(String path, Object body)` sends a request to Vault.
2. Use a `Map` or a Java object (POJO/record) as the request body and accurately predict the resulting JSON.
3. Distinguish the API paths and payloads required to write KV v1 versus KV v2.
4. Apply KV v2 **check-and-set (CAS)** when you need to prevent unintended overwrites.
5. Configure minimal write policies, handle errors, and test without exposing secrets.

## 1. What Does `VaultTemplate.write()` Do?

At the API level, the operation looks like this:

```java
VaultResponse response = vaultTemplate.write(
        "legacy/app/db",
        Map.of("username", "demo_user", "password", "demo-only"));
```

- `path` is the **relative API path** after `/v1/`. Do not pass the server URL or `/v1/` at the start of the path.
- `body` is a Java object converted by Spring Vault's HTTP converter into the request content, usually **JSON**.
- For an appropriate KV path, Vault creates or updates the secret if the identity has permission.
- `write()` returns a `VaultResponse` when the endpoint returns a response payload; **some endpoints succeed on write without returning any content**. Therefore, do not use `response != null` as a universal success criterion.
- When Vault or the HTTP layer rejects the request, the operation may throw an exception; you need to distinguish data errors, permission errors, and infrastructure errors.

For the endpoints discussed in this lesson, the equivalent HTTP request is `POST /v1/{path}` with a JSON body. This is an operation that invokes an API endpoint; `write()` **does not mean** every endpoint stores a key/value pair. For example, with the Transit engine, the same `write()` mechanism can send data to an encryption endpoint and receive ciphertext back rather than creating a KV secret.

```mermaid
sequenceDiagram
    participant App as Java Application
    participant VT as VaultTemplate
    participant Vault as HashiCorp Vault
    participant KV as KV secrets engine
    App->>VT: write(path, Java object)
    VT->>VT: Serialize object to JSON
    VT->>Vault: POST /v1/{path} + auth
    Vault->>Vault: Check policy + body
    Vault->>KV: Create or update secret
    KV-->>Vault: Result / metadata (API-dependent)
    Vault-->>VT: HTTP 2xx or error
    VT-->>App: VaultResponse / null or exception
```

The default examples assume `VaultTemplate` is already configured with an HTTPS endpoint, TLS certificates, and an appropriate workload identity (such as Kubernetes Auth or AppRole). **Never embed Vault tokens, real credentials, or sensitive administrative endpoints in source code.**

## 2. How Input Objects Are Represented as JSON

The `Object body` argument can be a `Map` or an object with properties supported by the JSON converter. The JSON shape is the **Vault endpoint's contract**, so verify it before choosing a Java type.

### Approach 1: Using a `Map`

```java
Map<String, Object> credentials = Map.of(
        "username", "demo_user",
        "password", "demo-only"
);

vaultTemplate.write("legacy/app/db", credentials);
```

When converted to JSON, the body corresponds to:

```json
{
  "username": "demo_user",
  "password": "demo-only"
}
```

The advantage of `Map` is that it is fast, flexible, and easy to represent nested bodies. On the other hand, key names are strings and prone to typos; the code author must manually ensure the schema is correct. Note that `Map.of(...)` **does not accept `null` keys or values**; validate inputs before constructing the map.

### Approach 2: Using a POJO or Java Record

With Java 17+ and a JSON converter that supports records (such as Jackson configured in the HTTP client), you can use a type with explicit field names:

```java
public record DbCredentials(String username, String password) {
    public DbCredentials {
        if (username == null || username.isBlank()
                || password == null || password.isBlank()) {
            throw new IllegalArgumentException("Missing required secret field");
        }
    }

    @Override
    public String toString() {
        return "DbCredentials[REDACTED]";
    }
}

DbCredentials credentials = new DbCredentials("demo_user", "demo-only");
vaultTemplate.write("legacy/app/db", credentials);
```

If the serializer behaves as expected, the `DbCredentials` object produces JSON with the two fields `username` and `password`, identical to the `Map` example above. Check the actual field names if you use annotations that rename properties, custom Jackson configurations, date/time types, or complex objects.

**Protecting input data:** a `record` generates a default `toString()` containing all fields; overriding it in the example reduces the risk of printing passwords into logs. However, a safe `toString()` does not prevent all leaks: never print the full body, raw exceptions, HTTP traces, or debug logs containing the request.

## 3. KV v1 vs. KV v2: Same Write Intent, Different API Path and Body

Suppose we use **two separate mounts** to illustrate: `legacy` is KV v1 and `secret` is KV v2. For the logical key `app/db`:

| Property | KV v1 (`legacy`) | KV v2 (`secret`) |
|---|---|---|
| `write(...)` path | `legacy/app/db` | `secret/data/app/db` |
| JSON body | Secret key/value pairs at the outer level | Secret must be wrapped inside the `data` field |
| Version metadata | No versioning | Produces version and metadata after writing |
| CAS option | Does not support KV v2 CAS | Supports `options.cas` |
| Rewriting an existing key | Replaces current contents | Creates a new version with the submitted contents |
| Policy path for writing | `legacy/app/db` | `secret/data/app/db` |

### Writing KV v1

```java
vaultTemplate.write(
        "legacy/app/db",
        Map.of("username", "demo_user", "password", "demo-only"));
```

The request sent to `POST /v1/legacy/app/db` has the body:

```json
{
  "username": "demo_user",
  "password": "demo-only"
}
```

With KV v1, the data sent is the content of the secret. A new write replaces the data currently stored at that key; **do not assume fields omitted from the new body are automatically preserved**. To add one field while keeping others, the application must implement a read-merge-write flow and accept contention risks without CAS.

### Writing KV v2

KV v2 requires the data portion to be placed **inside `data`**:

```java
vaultTemplate.write(
        "secret/data/app/db",
        Map.of("data", Map.of(
                "username", "demo_user",
                "password", "demo-only"
        )));
```

The request sent to `POST /v1/secret/data/app/db` has the body:

```json
{
  "data": {
    "username": "demo_user",
    "password": "demo-only"
  }
}
```

The `/data/` segment in the URL is part of the KV v2 **API path**; `data` in the JSON is part of the **request body**. These two places have distinct meanings and **both must be right** when calling `write()` directly. If you only pass `Map.of("username", ...)` to the KV v2 API, Vault will not receive the required `data` structure.

A successful KV v2 write response usually includes metadata about the new version, as in this abbreviated example:

```json
{
  "data": {
    "created_time": "2026-01-01T00:00:00Z",
    "version": 2
  }
}
```

This is **metadata about the write**, not the secret content. With `VaultResponse`, metadata like this is read via `response.getData()` when the endpoint returns a payload. KV v1 may return a successful HTTP response with no body, causing `write()` to return `null`.

> **Note on updates:** With KV v2, writing a new `data` object creates **a version containing the entire submitted object**; this operation does not automatically merge individual fields with the previous version. If you need to patch only part of the data, consider the KV v2 PATCH API and the endpoint's version/policy requirements instead of assuming `write()` performs a merge.

## 4. Spring Java Example: Writing `Map`, Records, and Guarding with CAS

The service below demonstrates how to use a typed object with KV v1 and how to wrap the same object into a KV v2 request. The example uses Java 17+, a configured `VaultTemplate`, and the two mounts from the previous section.

```java
import java.util.Map;
import java.util.OptionalInt;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class DatabaseSecretWriter {

    private final VaultTemplate vaultTemplate;

    public DatabaseSecretWriter(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    // KV v1: Object is serialized directly into the secret JSON.
    public void replaceKv1(DbCredentials secret) {
        vaultTemplate.write("legacy/app/db", secret);
    }

    // KV v2: cas=0 only allows creating the key if it does not already exist.
    public OptionalInt createKv2(DbCredentials secret) {
        return writeKv2(secret, 0);
    }

    // KV v2: updates only when the current version matches expectedVersion.
    public OptionalInt replaceKv2(DbCredentials secret, int expectedVersion) {
        if (expectedVersion <= 0) {
            throw new IllegalArgumentException("expectedVersion must be greater than 0");
        }
        return writeKv2(secret, expectedVersion);
    }

    private OptionalInt writeKv2(DbCredentials secret, int cas) {
        Map<String, Object> payload = Map.of(
                "data", secret,
                "options", Map.of("cas", cas));

        VaultResponse response = vaultTemplate.write(
                "secret/data/app/db", payload);

        // An empty response body does not automatically mean failure.
        if (response == null || response.getData() == null) {
            return OptionalInt.empty();
        }

        // KV v2 typically returns the version at response.data.version.
        Object version = response.getData().get("version");
        if (version instanceof Number number) {
            return OptionalInt.of(number.intValue());
        }
        return OptionalInt.empty();
    }

    public record DbCredentials(String username, String password) {
        public DbCredentials {
            if (username == null || username.isBlank()
                    || password == null || password.isBlank()) {
                throw new IllegalArgumentException(
                        "Secret is missing a valid username or password");
            }
        }

        @Override
        public String toString() {
            return "DbCredentials[REDACTED]";
        }
    }
}
```

Here `OptionalInt` only indicates **whether a version number could be read from the response**. A response without metadata is not enough to conclude the operation failed; error information must be handled via exceptions/HTTP status of the call. Never log `secret`, `payload`, or `response`.

The example uses a record to keep the schema stable; `Map.of("data", secret, ...)` lets the serializer convert the nested record inside `data` into JSON. If your project's HTTP message converter does not support this object type, pass a `Map<String, Object>` containing simple values instead and verify the actual JSON via integration tests.

### Why Is `cas` Needed?

KV v2 supports **Check-And-Set** (checking the version before writing). `options.cas` prevents two concurrent writers from overwriting each other unchecked:

| `cas` Value | Meaning in KV v2 |
|---|---|
| Omitted | Writes according to mount configuration; if `cas_required=true`, Vault rejects requests missing CAS |
| `0` | Writes only if the key has no current data; typically used for creation |
| Positive integer `N` | Writes only if the key's current version equals `N` |

For example, two workloads both read version 4. Workload A writes with `cas=4` and creates version 5. Workload B still sends `cas=4`: Vault rejects it, helping B detect that the data changed instead of silently creating a new version that overwrites A's result.

```mermaid
sequenceDiagram
    participant A as Workload A
    participant B as Workload B
    participant V as Vault KV v2
    A->>V: Read version = 4
    B->>V: Read version = 4
    A->>V: write(data, cas=4)
    V-->>A: Success, version = 5
    B->>V: write(data, cas=4)
    V-->>B: CAS mismatch error
```

Before calling `replaceKv2(..., expectedVersion)`, the application must obtain the expected version from **a reliable read/metadata check**. If a CAS mismatch occurs, re-read the latest version and resolve the conflict according to business rules. Do not automatically drop CAS or retry the same version forever.

If the design must ensure every writer uses CAS, Vault KV v2 has a `cas_required` configuration option at the mount or key level; the Java example still sends CAS explicitly to avoid relying on defaults. Depending on the version and key state, deleting/destroying versions affects recreation ability; test these cases against the actual Vault setup.

## 5. Write Permissions Apply to the API Path, Not the Logical Key

A valid token only establishes the workload's identity; the **policy** is what allows or denies an operation. Example HCL policy granting a workload permission to create and update exactly one KV v2 key:

```hcl
path "secret/data/app/db" {
  capabilities = ["create", "update"]
}
```

For KV v1 on mount `legacy`, the corresponding path rule is:

```hcl
path "legacy/app/db" {
  capabilities = ["create", "update"]
}
```

These two capabilities serve different cases: `create` is for creating a new key; `update` is for updating an existing key. Grant only the capabilities truly required. If a writer needs to **read the current version** before performing CAS, you may also need to grant `read` on the KV v2 read path `secret/data/app/db`; if the workflow separates readers and writers, assign permissions to each identity by role.

Do not grant `list` just to write a specific key. Do not use a broad policy like `path "secret/*" { capabilities = ["sudo", ...] }` for this case. Depending on your infrastructure, bind policies to identities from Kubernetes Auth/AppRole to manage token issuance, revocation, and rotation. A written KV secret does not automatically expire with the writer token's lease; token/lease lifecycles and KV data are two separate concepts.

## 6. Handling Write Responses and Errors

A write operation can fail before Vault accepts the JSON, during policy evaluation, or during CAS/schema validation. Never catch all exceptions and report "write succeeded" or simply return `false`, as doing so hides the root cause that needs fixing.

| Situation | Common Sign | Appropriate Reaction |
|---|---|---|
| KV v1 write succeeds, endpoint returns no body | HTTP success, `VaultResponse` may be `null` | Accept the success result; do not enforce `response != null` |
| KV v2 write succeeds | Contains metadata for the new version (if returned by the endpoint) | Extract only needed metadata; do not log the full response |
| Wrong KV v2 path or missing `data` | HTTP 400/404 or endpoint/schema error | Check `secret/data/...` API path and JSON `data` layer |
| CAS mismatch or missing required CAS | Request error (typically HTTP 400) | Re-read version, handle conflict, do not drop CAS to bypass the error |
| Missing write permission | Vault denies request (typically HTTP 403) | Check `create`/`update` policy on the exact API path |
| Invalid identity/token | Authentication/permission error | Check workload authentication config and token lifecycle |
| Timeout, TLS error, Vault 5xx | Connection exception or service error | Set timeouts; monitor latency; retry cautiously because the server may have received the previous write |

A timeout after sending a POST **does not prove Vault did not write**. Blindly retrying with KV v2 can create duplicate versions; with CAS, a repeated call will usually detect that the version changed, but you still need business-level verification. When designing critical update flows, combine CAS with re-reading metadata to determine state before deciding to retry.

Service-layer error-handling guidelines:

1. Categorize authentication/authorization errors, invalid schemas, CAS conflicts, invalid keys/mounts, and infrastructure errors. Keep business error codes stable and avoid hard dependency on exact HTTP message strings.
2. Bound retries, backoff, and timeouts for recoverable errors; never retry 400/403 indefinitely.
3. Record metrics such as write success/failure counts, latency, error categories, and library version if useful. Restrict logging paths if key names are sensitive.
4. Never log raw HTTP request bodies, credentials, tokens, `Map` objects containing secrets, or formatted exceptions carrying sensitive data.
5. Use verified HTTPS/TLS and manage certificates, identities, and policies with mechanisms suited to your deployment environment.

## 7. When Should You Use `VaultKeyValueOperations`?

`VaultTemplate.write()` is a low-level API suitable when you need precise control over the endpoint **path** and **request body**. It is also useful when working with engines other than KV, though it requires the developer to understand each endpoint's contract.

If your application mainly works with KV secrets, Spring Vault offers a dedicated API:

```java
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;

VaultKeyValueOperations kv2 =
        vaultTemplate.opsForKeyValue("secret", KeyValueBackend.KV_2);

kv2.put("app/db", Map.of(
        "username", "demo_user",
        "password", "demo-only"));
```

In this API, `"secret"` is the mount and `"app/db"` is the **logical key**; the library handles the KV v2 API path/body differences for basic operations. Do not pass the raw string `secret/data/app/db` into `put()` when it expects a logical key. For CAS requirements or specialized endpoint options, check the API contract/version of Spring Vault you are using and choose a call style that supports the needed write conditions.

## 8. Hands-On Practice and Integration Testing

In a **test** Vault environment, create v1/v2 mounts on two separate paths if those mounts do not already exist:

```bash
# Run in test Vault when legacy/secret mounts do not yet exist.
vault secrets enable -path=legacy -version=1 kv
vault secrets enable -path=secret -version=2 kv

# Verify contents after the Java service calls write().
vault kv get -mount=legacy app/db
vault kv get -mount=secret app/db

# View KV v2 versions when verifying CAS.
vault kv metadata get -mount=secret app/db
```

These CLI commands only illustrate a test environment; a Vault dev server may already have a default `secret` mount. Values like `demo-only` in this guide are dummy secrets; never enter real passwords into shell commands as they may be saved in shell history or logs.

Suggested tests to run sequentially:

| Test Case | Expected Result |
|---|---|
| `replaceKv1()` with valid record | KV v1 stores `username` and `password` as outer-level JSON |
| `createKv2()` with non-existent key | Creates version 1; JSON has the proper `data` layer |
| Call `createKv2()` again with the same key | Rejected due to `cas=0`, preventing overwrite |
| `replaceKv2()` with exact version | Creates a new version and returns metadata (if supported by endpoint) |
| `replaceKv2()` with stale version | Rejected due to CAS mismatch; current secret is not replaced |
| Missing `create` or `update` capability | Vault rejects request; application properly classifies policy error |
| Missing `data` in KV v2 payload | Rejected as an invalid request |
| Input with blank `username`/`password` | Validation rejects before sending secret |
| Simulate timeout or unavailable Vault | Receives infrastructure error and applies bounded retries; logs no secret contents |

In unit tests, you can mock `VaultTemplate` to verify paths, the `data`/`options.cas` wrapper, validation, and handling of `null` responses. For integration tests, use an isolated Vault server/container and an identity with real policies to verify the serializer, HTTP, KV v2 versioning, and ACLs; mocks cannot confirm that policies and endpoints interact properly.

## 9. Common Design Mistakes

**Sending KV v1 JSON to KV v2.** The path `secret/data/app/db` still requires a body containing `data`. The JSON field name `data` does not appear automatically when passing `DbCredentials` directly to `write()`.

**Mixing up API paths and logical keys.** `write("secret/data/app/db", ...)` uses the KV v2 HTTP path; `opsForKeyValue("secret", KV_2).put("app/db", ...)` uses the logical key.

**Treating a `null` response as a failed write.** Many write endpoints have no response body. Distinguish between HTTP success, responses with metadata, and exceptions.

**Assuming writes automatically merge old fields.** KV v1 and KV v2 version writes typically replace the secret contents. Read-merge-write without CAS also carries the risk of lost updates.

**Retrying all errors identically.** CAS mismatches, missing permissions, and malformed JSON require fixing logic/policies, whereas timeouts may require checking post-write state before retrying.

**Putting secrets into logs or source code.** Any input object may contain sensitive data; manage data lifecycles in memory, logs, and monitoring appropriately for the sensitivity level.

## Self-Check Questions

1. In `vaultTemplate.write("secret/data/app/db", body)`, what roles do `path` and `body` play? What field must the minimal KV v2 body contain?
2. Why can you use either a `Map` or a Java record as input, and what should you verify regarding the serializer?
3. How does `cas=0` differ from `cas=5`? How does CAS help handle two workloads updating the same key?
4. If `VaultTemplate.write()` returns `null` without an exception, can you conclude the operation failed?
5. Why must `create`/`update` permissions be declared on `secret/data/app/db` instead of `secret/app/db` for KV v2?

**Reference Hints:** `write()` sends the serialized object to the API path; KV v2 requires a `data` layer; CAS 0 is used for creation, positive CAS must match the version; `null` is not sufficient to conclude failure; policies must match the actual API path. Once you master these principles, you can extend to advanced KV operations and Vault endpoints that use POST for other domains like Transit or PKI.
