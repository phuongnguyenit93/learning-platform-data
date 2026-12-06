# Versioned and Keeping Metadata Separate from Values

## Lesson Objectives

With HashiCorp Vault KV v2, every secret write can create a new **storage version**. A Java application using **Spring Vault** needs more than just business fields such as `api_key` or `jdbc_url`; sometimes it also needs to know which version the data belongs to, when it was created, whether it was marked deleted, or how to guard an update against concurrent writers.

Spring Vault provides the `Versioned<T>` type and the `VaultVersionedKeyValueOperations` API to model this case. The key principle is **keeping the value `T` separate from version and metadata**: an application credential is not Vault metadata, and a storage version number is not a business property of a credential.

After this lesson, you will be able to:

1. Distinguish KV v1 and KV v2 regarding versioning, and recognize the `data`/`metadata` layers in KV v2 JSON.
2. Explain the role of `Versioned<T>`, `VaultVersionedKeyValueOperations`, and how they differ from `VaultResponse`/`VaultResponseSupport<T>`.
3. Read KV v2 secrets in a versioned manner, retrieving business values, versions, and metadata separately when needed.
4. Define DTO boundaries: fields required to run the application belong to `T`, while version details belong to the state/source management layer.
5. Distinguish **KV storage version**, **schema version**, **data creation time**, and **lease/token lifetime**.
6. Understand how versions support concurrent write checks (*compare-and-set*, CAS), testing, monitoring, and error diagnostics without leaking secrets.

> **Context:** This lesson belongs to the **Data Mapping** chapter of the **SPRING_VAULT** module. The module covers Java applications accessing HashiCorp Vault through `VaultTemplate`/`VaultOperations`, workload authentication, and policy scoping, as well as KV secrets, token/lease lifecycles, Transit encryption, PKI, error handling, monitoring, and integration testing. Examples here assume connectivity, workload authentication, and KV read permissions are already configured; the focus is on mapping data and version metadata.

## 1. Why Care About Versions When Reading Secrets?

Suppose a payment application stores at KV v2 mount `secret`, logical path `payments/gateway`:

```json
{
  "api_key": "<secret-value>",
  "endpoint": "https://payments.internal.example",
  "timeout_seconds": 15
}
```

Initially, the secret is at **storage version 6**. After the system rotates `api_key`, Vault writes a new value at **storage version 7** while the JSON structure stays identical. Another worker may still hold the version 6 configuration in memory. When investigating an incident, knowing which version a configuration instance came from helps determine whether a worker has loaded the new secret.

In another scenario, an automated tool and an operator attempt to edit the secret simultaneously. If both read version 7 and write based on stale data, one write can overwrite the other's changes. KV v2 provides version-based conditional writes (*check-and-set*) to reduce lost-update risks.

There are two separate questions:

- **What is the value?** The business data an application client needs: `api_key`, `endpoint`, `timeout_seconds`.
- **What storage state does that value belong to?** The KV version, timestamps, and version status. This information serves read/write control, observability, and lifecycle management.

Do not force every service to depend on metadata structures just to obtain an endpoint or API key.

### 1.1. Sound Data Flow

```text
Vault KV v2
   │
   ├── Secret value (JSON object)
   │       ├── api_key
   │       ├── endpoint
   │       └── timeout_seconds
   │
   └── Storage version info
           ├── version
           ├── created_time
           ├── deletion_time (if any)
           └── destroyed
                 │
                 ▼
          Spring Vault Versioned<T>
                 ├── data: T
                 │    └── GatewaySecretDto
                 └── version/metadata
                      └── integration and config management layer
```

This is a conceptual model, not a promise that every Spring Vault release exposes all metadata fields through the same set of accessors. Check the API reference for your exact library version when specialized fields are needed.

## 2. How KV v1 and KV v2 Differ on Versioning

| Aspect | KV v1 | KV v2 |
|---|---|---|
| Stores multiple versions per secret | Does not provide engine-level version history like KV v2 | Maintains configurable version history |
| HTTP path for reading | e.g., `legacy-kv/payments/gateway` | e.g., `secret/data/payments/gateway` |
| Response data payload | `data` directly contains business fields | Response `data` contains business `data` and version `metadata` |
| Reading a specific version | Not supported under the KV v2 model | Supported when the version remains available and policy permits reads |
| Concurrent write protection via version (CAS) | No KV v2 version-based CAS semantics | Engine-supported CAS mechanism |
| Soft delete, version destroy | Not part of the KV v2 multi-version model | Per-version deletion/destruction state and retention policies |

In Spring Vault, `VaultKeyValueOperations` hides KV v1/KV v2 path differences when you only need logical data reads and writes. When your application needs to operate with awareness of **KV v2 versions**, use `VaultVersionedKeyValueOperations`.

### 2.1. Logical Paths Differ from HTTP Paths

Suppose the KV v2 mount is `secret`:

```text
Logical path in Spring Vault API:     payments/gateway
HTTP path to read KV v2 data:         secret/data/payments/gateway
HTTP path to read KV v2 metadata:     secret/metadata/payments/gateway
```

Do not pass `"data/payments/gateway"` to high-level methods that already accept the `secret` mount: the `data/` segment belongs to KV v2's HTTP API structure, not the logical secret name.

Vault policies for KV v2 are typically written against **HTTP paths** containing `data/` or `metadata/` depending on the action; calling logical paths from Java does not alter granted policies.

## 3. Inspecting a Raw KV v2 Response Directly

An abbreviated HTTP response from a KV v2 data endpoint looks like this:

```json
{
  "request_id": "request-example",
  "data": {
    "data": {
      "api_key": "<secret-value>",
      "endpoint": "https://payments.internal.example",
      "timeout_seconds": 15
    },
    "metadata": {
      "created_time": "2026-11-20T09:00:00Z",
      "deletion_time": "",
      "destroyed": false,
      "version": 7
    }
  }
}
```

In this JSON, there are **three regions** to distinguish:

1. **Vault response envelope fields**: `request_id` and other HTTP response fields depending on the endpoint.
2. **The `data.data` section**: the object defined by the secret writer, used to configure a service or obtain credentials.
3. **The `data.metadata` section**: metadata for the **KV v2 version** returned by this read, such as version, creation timestamp, and deletion/destruction status.

When calling the generic API:

```java
VaultResponse raw =
        vaultOperations.read("secret/data/payments/gateway");

if (raw == null || raw.getData() == null) {
    throw new IllegalStateException("No data at the requested path");
}

Map<String, Object> outerData = raw.getRequiredData();
Object business = outerData.get("data");
Object versionMetadata = outerData.get("metadata");
```

Here:

- `outerData` holds KV v2's `data` and `metadata` keys.
- `business` has not been type-checked; before using it, verify it is `Map<?, ?>` or convert it to the expected DTO.
- `versionMetadata` has not been type-checked; do not cast it to a business DTO.

**Do not call `raw.getData().get("api_key")` in this direct read**: `api_key` belongs inside the nested `data` map. Never confuse KV v2's internal `metadata` with envelope metadata supported by Spring Vault response types.

### 3.1. Metadata Must Not Be Treated as "Completely Non-Sensitive"

Version numbers, write timestamps, and deletion states are generally not secret values; however, path names, custom metadata, writer identities, and operational context can still reveal internal system structure. Log only metadata fields that serve a real need under an appropriate log-access policy.

## 4. `Versioned<T>`: Pairing a Typed Value with Version Info

Spring Vault provides `org.springframework.vault.support.Versioned<T>` to represent a value `T` together with its version and related version info. For KV v2, `VaultVersionedKeyValueOperations` lets you work with this type.

Mental model:

```text
Versioned<GatewaySecretDto>
├── getData()       → GatewaySecretDto
│     ├── apiKey
│     ├── endpoint
│     └── timeoutSeconds
├── getVersion()    → KV version identifier
└── getMetadata()   → version metadata (if present)
```

Unlike `VaultResponseSupport<T>`, `Versioned<T>` is designed around **the version of a value**. Do not assume `Versioned<T>` carries all HTTP response fields such as request ID or auth payloads.

| Type | Primary Data | Usage Context |
|---|---|---|
| `VaultResponse` | `Map<String, Object>` | Untyped response reads or generic API calls |
| `VaultResponseSupport<T>` | `T` | Typed business data reads with standard response info |
| `Versioned<T>` | `T` and version/metadata | Reading KV v2 values when storage version matters |
| `GatewaySecretDto` (application-defined) | Business secret fields | Application data mapping layer, independent of Vault version |

A system can use `VaultResponseSupport<GatewaySecretDto>` when only the value is needed, and switch to the versioned API when pinning versions or tracking changes. **You do not need to cram `version` into the DTO to gain this capability.**

## 5. Reading a KV v2 Secret as `Versioned<Map<String, Object>>`

The Java snippet below shows how to read a secret by logical path, where `vaultOperations` is provided by the application:

```java
import java.util.Map;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultVersionedKeyValueOperations;
import org.springframework.vault.support.Versioned;

VaultVersionedKeyValueOperations versionedKv =
        vaultOperations.opsForVersionedKeyValue("secret");

Versioned<Map<String, Object>> result =
        versionedKv.get("payments/gateway");

if (result == null || result.getData() == null) {
    throw new IllegalStateException("Missing secret payments/gateway");
}

Map<String, Object> businessData = result.getData();
var storageVersion = result.getVersion();
var metadata = result.getMetadata();
```

Line-by-line meaning:

- `opsForVersionedKeyValue("secret")` selects the KV v2 mount that Spring Vault operates on with versioning.
- `get("payments/gateway")` reads the secret using the logical path relative to the mount.
- `result.getData()` is the business data already unwrapped from the KV v2 envelope; when reading as a Map, validate each key/value.
- `result.getVersion()` represents the **version of the value read**, useful for change control, state comparison, or diagnostics.
- `result.getMetadata()` represents version metadata when returned by the API; handle the possibility that some fields may be absent.

**Note:** `var` (Java 10+) is used for the last two variables so the example does not assume metadata or version is a plain integer directly. In production code, use the exact types and accessors of your Spring Vault version; do not force `storageVersion` to `int` without checking the version API type.

### 5.1. Map Reads Still Require Schema Validation

Suppose `businessData` holds the values shown at the start of the lesson. Safe extraction:

```java
Object apiKey = businessData.get("api_key");
Object timeout = businessData.get("timeout_seconds");

if (!(apiKey instanceof String key) || key.isBlank()) {
    throw new IllegalArgumentException("Invalid api_key");
}
if (!(timeout instanceof Number)) {
    throw new IllegalArgumentException("timeout_seconds must be a number");
}
```

For timeout, continue validating integrality and range `1..120` before configuring the HTTP client. Never log `businessData`, `key`, or the entire `result` if it contains secrets.

`Versioned<Map<String, Object>>` provides version metadata; it does **not** turn `Map` data into a typed schema or validate values by default.

## 6. Reading `Versioned<T>` with a Business DTO

When the schema is stable, read directly into a concrete DTO type. Example business JSON:

```json
{
  "apiKey": "<secret-value>",
  "endpoint": "https://payments.internal.example",
  "timeoutSeconds": 15
}
```

JavaBean DTO:

```java
public class GatewaySecretDto {

    private String apiKey;
    private String endpoint;
    private Integer timeoutSeconds;

    public GatewaySecretDto() {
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
}
```

Reading code (using the versioned API's `get(path, Class<T>)` overload):

```java
VaultVersionedKeyValueOperations versionedKv =
        vaultOperations.opsForVersionedKeyValue("secret");

Versioned<GatewaySecretDto> result =
        versionedKv.get("payments/gateway", GatewaySecretDto.class);

if (result == null || result.getData() == null) {
    throw new IllegalStateException("Missing gateway configuration");
}

GatewaySecretDto dto = result.getData();
var version = result.getVersion();

if (dto.getApiKey() == null || dto.getApiKey().isBlank()) {
    throw new IllegalStateException("Invalid gateway apiKey");
}
if (dto.getEndpoint() == null || dto.getEndpoint().isBlank()) {
    throw new IllegalStateException("Invalid gateway endpoint");
}
if (dto.getTimeoutSeconds() == null
        || dto.getTimeoutSeconds() < 1
        || dto.getTimeoutSeconds() > 120) {
    throw new IllegalStateException("Invalid gateway timeout");
}
```

Result:

- `dto` holds **only the configuration data** stored by the KV writer.
- `version` is kept separate to track the storage version when needed.
- Metadata such as creation time, deletion, or destruction, if returned and needed, should be handled in the adapter or a dedicated secret-state component.

In this example, the DTO uses `camelCase`. If Vault keys use `snake_case` such as `api_key`, apply an appropriate name-mapping rule (such as `@JsonProperty` or `@JsonNaming` with the corresponding converter). **`Versioned` does not resolve field name mismatches automatically.**

### 6.1. Why Use `Integer` Instead of `int`?

If JSON omits `timeoutSeconds`, an `Integer` field represents `null` so the validator can reject it. Using `int` gives the JavaBean property a default of `0`, which can be mistaken for a supplied value. For fields affecting security or connectivity, enforce explicit validation for both "missing" and "out of range".

### 6.2. Not Every Typed Value Is Valid

A DTO can deserialize cleanly while `apiKey` is whitespace, `endpoint` is an HTTP URI, timeout is 0, or a collection is empty. When the schema requires HTTPS, parse the `String` as a `URI` and check scheme, host, userinfo, and an allowlist as appropriate. If the DTO contains lists of nested objects, validate every element before passing it to services.

## 7. Separating Value, Version, and Metadata in Application Architecture

An application can organize two data layers:

1. **Validated configuration values:** the fields needed by business clients, using appropriate Java types.
2. **Source state:** version and selected metadata used to detect changes or support operations, kept out of general business components.

Diagram:

```text
                     Vault KV v2
                          │
          VaultVersionedKeyValueOperations
                          │
                          ▼
              Versioned<GatewaySecretDto>
                          │
              ┌───────────┴────────────┐
              │                        │
              ▼                        ▼
         getData()              getVersion(),
              │                 getMetadata()
              ▼                        │
   validate/normalize                   │
              │                        │
              ▼                        ▼
    GatewaySettings              SecretSourceState
      (business)                (ops/refresh)
              │                        │
              └──────────┬─────────────┘
                         ▼
                Internal Adapter/API
                         │
                    PaymentClient
                 receives only Settings
```

Here `GatewaySettings` and `SecretSourceState` are **application-designed types**, not mandatory Spring Vault classes. In very small systems that do not need metadata, the adapter can return `GatewaySettings` directly without creating `SecretSourceState`.

### 7.1. A DTO Should Not Declare a `vaultVersion` Field Just to Read Metadata

Avoid this design:

```java
// Example structure causing semantic confusion.
public class GatewaySecretDto {
    String apiKey;
    String endpoint;
    int vaultVersion; // Not automatically populated from KV v2 metadata.
}
```

Because KV v2's business payload does not automatically contain a `vaultVersion` key, the DTO mapper will not pull `data.metadata.version` into this field. If a writer actually stores a `vaultVersion` key inside `data`, that is merely an **application-named business value**, not the source of truth for storage version.

### 7.2. Normalized Configuration Object

Example using a Java record to represent configuration:

```java
import java.net.URI;
import java.time.Duration;

public record GatewaySettings(
        String apiKey,
        URI endpoint,
        Duration timeout) {

    @Override
    public String toString() {
        return "GatewaySettings[redacted]";
    }
}
```

And a DTO conversion helper:

```java
static GatewaySettings validateAndMap(GatewaySecretDto dto) {
    if (dto == null) {
        throw new IllegalArgumentException("Gateway DTO is missing");
    }
    String token = dto.getApiKey();
    if (token == null || token.isBlank()) {
        throw new IllegalArgumentException("apiKey is required");
    }
    if (dto.getTimeoutSeconds() == null
            || dto.getTimeoutSeconds() < 1
            || dto.getTimeoutSeconds() > 120) {
        throw new IllegalArgumentException("timeoutSeconds is out of range");
    }

    String endpointText = dto.getEndpoint();
    if (endpointText == null || endpointText.isBlank()) {
        throw new IllegalArgumentException("endpoint is required");
    }

    URI endpoint;
    try {
        endpoint = URI.create(endpointText);
    } catch (IllegalArgumentException ex) {
        throw new IllegalArgumentException("endpoint is not a valid URI");
    }
    if (!"https".equalsIgnoreCase(endpoint.getScheme())
            || endpoint.getHost() == null
            || endpoint.getUserInfo() != null) {
        throw new IllegalArgumentException("endpoint must be an HTTPS URL");
    }

    return new GatewaySettings(
            token,
            endpoint,
            Duration.ofSeconds(dto.getTimeoutSeconds()));
}
```

This illustrative helper assumes it resides in a utility or service sharing scope with the DTO and declared imports. It distinguishes a missing endpoint from a malformed one; production code also needs domain-specific checks such as host allowlists, ports, and paths.

`GatewaySettings` holds only the configuration needed by the application; storage version stays outside the record. Avoid logging the record or auto-serializing it to public JSON, because `apiKey()` remains a sensitive accessor even when `toString()` is redacted.

## 8. Storage Version vs. Schema Version, Secret Rotation, and Leases

These four concepts are very easy to confuse:

| Concept | Example | Question It Answers | Does It Guarantee the Secret Is Still Valid? |
|---|---|---|---|
| **KV storage version** | Version 7 | Which write revision of the KV v2 record is this? | No |
| **Schema version** | `"schema_version": 2` inside `data` | Which business JSON contract does the payload follow? | No |
| **Rotation time** | When `api_key` was replaced | When did the credential value change? | No |
| **Lease/token lifecycle** | Dynamic credential with lease or expiring auth token | Is the permission/credential still active, renewable, or revocable? | Requires dedicated management |

### 8.1. Storage Version Is Not Schema Version

Example:

```text
KV version 5 → data has schema_version = 1
KV version 6 → rotate api_key, schema_version remains 1
KV version 7 → rename field, schema_version = 2
KV version 8 → rotate api_key again, schema_version remains 2
```

Every KV write can increment the storage version, whereas the schema changes only when the data contract changes. Therefore, **never write conditions like `if (kvVersion >= 7) schemaV2()`** unless a fixed, tested correspondence is enforced across all environments.

When needed, store `schema_version` as **a field inside the business data** and validate it against supported application versions:

```json
{
  "schema_version": 2,
  "api_key": "<secret-value>",
  "endpoint": "https://payments.internal.example",
  "timeout_seconds": 15
}
```

The DTO/mapper can then read `schema_version`, while `Versioned<T>` retains the storage version on the outer wrapper. Avoid collapsing these two fields into a single meaning.

### 8.2. KV v2 Does Not Create Leases for All Static Secrets

Most KV data does not carry a renewable dynamic lease like credentials issued by the database secrets engine. A version's `created_time` does not mean that credential automatically expires after a fixed interval; conversely, a newer version does not prove an external third party still accepts the API key.

Applications need their own rotation and client-refresh mechanisms aligned with system policy. The token used to authenticate **to Vault** has a separate lifecycle from an API key stored **inside Vault**. Never confuse `Versioned.getVersion()` with a token version or lease ID.

## 9. Reading a Specific Version: Reproducible Snapshots

Normally, an application reads **the latest available version**. During regression testing or deployment investigation, however, you sometimes need to read a specific KV v2 version.

Spring Vault's versioned API supports requesting a specific version via a version object matching your library version's method signature. Conceptual flow:

```text
Input: mount = "secret"
       path = "payments/gateway"
       requestedVersion = 6
             │
             ▼
VaultVersionedKeyValueOperations
  └── read with requested version
             │
             ▼
Versioned<GatewaySecretDto>
  ├── data of version 6
  └── metadata/version of version 6
```

Because versioned read overloads can vary across Spring Vault releases, consult the API reference for your exact dependency rather than guessing parameter order. The key design point is that the **requested version** is passed through the versioned API—not by adding a `version` field to the business DTO or rewriting the logical path to `data/...`.

### 9.1. Limitations When Pinning a Version

- Older versions may be **soft-deleted**, **destroyed**, or pruned by history retention limits, so they cannot be assumed always readable.
- The workload's Vault policy and the version's state determine readability.
- Reading an older version **does not reactivate** a credential revoked by an external system; an API key in version 6 may already be invalid after rotation.
- Pinning a version for too long can leave a service running with stale configuration. When pinning for reproducibility, set bounds and a plan to return to the latest version.

### 9.2. Version Metadata vs. Key-Level Metadata

KV v2 exposes multiple metadata layers:

| Information Source | Example | Scope |
|---|---|---|
| Metadata returned with a KV v2 data read | `version`, `created_time`, `deletion_time`, `destroyed` | The specific version read |
| Dedicated KV v2 key metadata API | `current_version`, `oldest_version`, `max_versions`, `cas_required`, stored versions, custom metadata | Entire history and policy governing the key |
| Vault HTTP response metadata | `request_id` and request coordination fields | Current HTTP call |
| `schema_version` field inside `data` | `schema_version = 2` | Application-defined contract |

Do not assume `getMetadata()` on a versioned value always contains **all settings and version entries** from the metadata endpoint. When you need full history or key configuration attributes, use the appropriate KV v2 metadata API with matching Vault policies rather than trying to extract them from a data DTO.

## 10. CAS: How Versions Prevent Lost Updates Under Concurrent Writes

Suppose two actors edit the same secret concurrently:

```text
Time         Writer A                          Writer B
─────────    ───────────────────────────────   ───────────────────────────────
t0           Read version 7                    Read version 7
t1           Modify retry_policy               Modify endpoint
t2           Write with expected CAS = 7
t3                                             Write with expected CAS = 7

Result:      A succeeds, creating version 8.   B is rejected by CAS because the
                                               current version has changed.
```

CAS (*check-and-set*) requires the **current version at write time** to match the version expected by the writer. It detects contention instead of silently overwriting changes.

A conceptually safe workflow:

1. Read the data along with its current storage version (e.g., 7).
2. Build the updated payload and validate its schema without accidentally dropping unrelated keys.
3. Write with `cas = 7` via the appropriate KV v2 API.
4. If Vault rejects the precondition, **re-read** the latest version, resolve conflicts, and decide whether to write again.
5. Never blindly retry the exact same payload with the new CAS, as that could overwrite another writer's valid changes.

**Note:** Exact write methods and how CAS is passed depend on the Spring Vault API/version in use. This lesson describes CAS semantics without assuming an unverified Java overload. When implementing writes, consult `VaultVersionedKeyValueOperations`/KV v2 docs for your exact dependency and test against a test Vault instance.

### 10.1. CAS Does Not Solve Every Data Problem

CAS guards against certain **lost updates**, but does not ensure the new payload matches the schema or that credentials still work. Writers must still verify:

- Which fields are preserved if the write performs a **full replacement**.
- `put` vs. `patch` semantics in KV v2, especially with new fields or nulls.
- Multi-writer coordination and precedence rules when modifying the same field.
- Rotation rules, client refresh timing, and old-version retention limits.
- Write permissions, metadata permissions, and mount/key `cas_required` settings.

Version metadata drives **write-concurrency decisions**; it should never become a password or endpoint field inside the application.

## 11. Handling Soft Deletes, Destroyed Versions, and Read Errors

A common weak pattern looks like this:

```java
try {
    return loadFromVault();
} catch (Exception ex) {
    return defaultCredentials(); // Wrong: hides permission, connection, and data errors.
}
```

Distinguish these cases clearly:

| Scenario | Possible Symptoms | Recommended Approach |
|---|---|---|
| Secret path does not exist | API returns absent value or not-found error depending on API | Check path/mount and handle missing required secret |
| Requested version does not exist | Version never existed or was pruned from history | Report version unavailable; do not silently pick another |
| Version is soft-deleted | No readable data at that version per engine state | Do not assume the old value is still usable |
| Version is destroyed | Version data is permanently destroyed per engine semantics | Do not plan recovery from the destroyed version itself |
| Workload lacks permission | Vault denies per policy | Check identity, policy, and corresponding API path |
| Vault token expired | Authentication error on request | Fix token lifecycle management; version does not replace authentication |
| Network/TLS/server unavailable | HTTP/I/O exception | Apply bounded retries and monitoring per policy |
| Data in version is missing `api_key` | Invalid DTO/Map | Validator reports schema error; never fill a default credential |
| Write CAS mismatch | Write rejected because current version differs from expected | Re-read, resolve conflicts, and write deliberately |

Never turn a 403 error into `null` and silently fall back to reading another version. Nonexistent paths and deleted versions may be surfaced differently across SDK methods and Spring Vault releases; test real engine states rather than relying on a single assumed HTTP status code.

## 12. Safe Version Logging and Monitoring

When the system needs visibility into which version was loaded, measure non-sensitive details within policy boundaries:

- Read success/failure counts, latency, and error category.
- KV version read, if needed for rollout/rotation diagnostics.
- CAS failure rates or conflict re-read counts.
- Application configuration refresh timestamps, without exposing secret values.

**Never log**:

- Entire `Versioned<T>`, `getData()`, `VaultResponse`, or DTOs containing `api_key`, passwords, tokens, or private keys.
- Auto-generated `record.toString()` or automatic JSON serialization of sensitive DTOs.
- Raw responses, converter exception payloads, stack traces containing data snippets, or auth headers without sanitization.
- Custom metadata or path names that could expose internal structure unless reviewed for sensitivity.

A newer version number also does not prove every worker is actively using it; to observe rotation, account for caching/refresh strategies and when clients are rebuilt. Never infer from an incremented KV version that old connections closed or old credentials were revoked.

### 12.1. Avoid High-Cardinality Metadata in Metrics

Putting dynamic path/secret names or request IDs into metric labels can cause label explosion, hinder monitoring, and leak information. Use coarse secret groups or stable adapter names per observability policy; keep request IDs in controlled logs/traces when tracing is needed.

## 13. Version-Aware Testing

### 13.1. Unit Testing: Keep Metadata Separate from Value Validation

For instance, a validator for the secret value inspects only business properties:

```java
import java.net.URI;

public final class GatewaySecretValidator {

    private GatewaySecretValidator() {
    }

    public static void validate(GatewaySecretDto dto) {
        if (dto == null) {
            throw new IllegalArgumentException("Missing Gateway DTO");
        }
        if (dto.getApiKey() == null || dto.getApiKey().isBlank()) {
            throw new IllegalArgumentException("apiKey is required");
        }
        if (dto.getEndpoint() == null || dto.getEndpoint().isBlank()) {
            throw new IllegalArgumentException("endpoint is required");
        }
        try {
            URI uri = URI.create(dto.getEndpoint());
            if (!"https".equalsIgnoreCase(uri.getScheme())
                    || uri.getHost() == null
                    || uri.getUserInfo() != null) {
                throw new IllegalArgumentException("endpoint must be HTTPS");
            }
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException(
                    "Invalid endpoint");
        }
        if (dto.getTimeoutSeconds() == null
                || dto.getTimeoutSeconds() < 1
                || dto.getTimeoutSeconds() > 120) {
            throw new IllegalArgumentException("timeoutSeconds is out of range");
        }
    }
}
```

`GatewaySecretValidator` depends only on `GatewaySecretDto`, not on `Versioned<T>` or Vault access APIs. It can therefore be unit-tested without running Vault:

```java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class GatewaySecretValidatorTest {

    private GatewaySecretDto validDto() {
        GatewaySecretDto dto = new GatewaySecretDto();
        dto.setApiKey("fake-key-for-test-only");
        dto.setEndpoint("https://payments.internal.example");
        dto.setTimeoutSeconds(15);
        return dto;
    }

    @Test
    void acceptsValidBusinessData() {
        assertDoesNotThrow(() ->
                GatewaySecretValidator.validate(validDto()));
    }

    @Test
    void rejectsMissingKey() {
        GatewaySecretDto dto = validDto();
        dto.setApiKey(null);

        assertThrows(IllegalArgumentException.class,
                () -> GatewaySecretValidator.validate(dto));
    }

    @Test
    void rejectsNonHttpsEndpoint() {
        GatewaySecretDto dto = validDto();
        dto.setEndpoint("http://payments.internal.example");

        assertThrows(IllegalArgumentException.class,
                () -> GatewaySecretValidator.validate(dto));
    }

    @Test
    void rejectsTimeoutOutOfRange() {
        GatewaySecretDto dto = validDto();
        dto.setTimeoutSeconds(0);

        assertThrows(IllegalArgumentException.class,
                () -> GatewaySecretValidator.validate(dto));
    }
}
```

These tests verify business-data validation independently; they do not confirm that Vault-returned metadata/versions are mapped properly.

### 13.2. Integration Testing with KV v2

In a test Vault instance, never use production credentials. Include cases such as:

| Case | Expectation |
|---|---|
| Write dummy secret initially and perform versioned read | Returns accurate `data` and matching storage version |
| Overwrite with a new value using the same schema | Version increments while DTO contract stays unchanged |
| Read a specific existing version | Receives data for the exact requested version |
| Read a soft-deleted version | Not treated as an active available secret |
| Read a destroyed version | Payload cannot be recovered by reading that version |
| Write with matching CAS | Succeeds and creates the next version |
| Write with stale CAS | Vault rejects the update without losing newer changes |
| Attempt read without policy permission | Access error kept distinct from missing data |
| JSON changes `timeoutSeconds` to an object | Mapping/validation fails |
| Set `schema_version` distinct from storage version | Both fields handled independently, never conflated |

Try both high-level reads and raw endpoint reads (when needed) to understand the `data.data`/`data.metadata` layers. If the application uses `VaultVersionedKeyValueOperations` against a KV v1 mount, check actual failure behavior and mount configuration; never assume the API turns KV v1 into KV v2.

### 13.3. Testing Rollout/Refresh When Secret Versions Change

A useful test flow:

1. Start the application reading version 4 in a test environment.
2. Write version 5 with a new dummy API key.
3. Verify the adapter reads the new version and the validator accepts the data.
4. If the application caches configuration, verify the refresh mechanism loads the new version according to policy.
5. Verify older clients do not continue using stale credentials past the allowed window.

This test exercises the application's own refresh/rotation mechanism; `Versioned<T>` only indicates which version was read.

## 14. Practice Exercises

### Exercise 1 — Separating Values and Metadata

Given the KV v2 response:

```json
{
  "data": {
    "data": {
      "api_key": "<secret-value>",
      "region": "ap-southeast-1"
    },
    "metadata": {
      "version": 8,
      "created_time": "2026-11-25T07:00:00Z",
      "destroyed": false
    }
  }
}
```

Identify:

1. Which fields belong in `GatewaySecretDto`?
2. Which fields belong to KV v2 version metadata?
3. If reading with `vaultOperations.read(...)`, how many `data` levels must be traversed?
4. If reading with `VaultVersionedKeyValueOperations`, where do you retrieve the value and where do you retrieve the version?
5. Why does `created_time` not automatically represent a lease duration?

### Exercise 2 — Two Versions Sharing the Same Schema

Version 9 stores `api_key = K1` and `timeout_seconds = 15`. Version 10 rotates `api_key = K2`, keeping timeout and schema unchanged. The application stores `schema_version = 3` in both.

Explain why storage version differs from schema version. If a worker keeps using K1, what mechanisms beyond `getVersion()` must you inspect?

### Exercise 3 — CAS and Concurrent Updates

Writers A and B both read version 10. A edits `retry_policy` and writes version 11. B edits `endpoint` and tries to write with CAS = 10.

- How should Vault respond to B's write?
- What should B do before retrying the write?
- Why should B not automatically bump CAS to 11 and resubmit its old payload?
- If B uses a `put` API instead of `patch`, what must be watched regarding fields added by A?

### Exercise 4 — Unavailable Version Scenarios

Design a function that reads configuration for a requested version 5. List expected behavior for: readable version, soft-deleted version, destroyed version, missing read permission, and network error. Never fall back to default credentials when required data cannot be read.

**Guidance:** handle version states per KV v2 semantics, keep permission/connection errors distinct, and pass only validated DTOs to business layers.

## 15. Key Takeaways

- `Versioned<T>` represents **typed data `T`** paired with version information in Spring Vault. For KV v2, use `VaultVersionedKeyValueOperations` when you need to inspect or request a version.
- `getData()` holds business data; version and metadata are storage/operational details. Do not cram them into secret DTOs just to "have every field".
- When calling KV v2 directly via its HTTP endpoint, the response `data` contains business `data` and version `metadata`. Spring Vault's versioned KV API handles this wrapper.
- **Storage version**, **`schema_version`**, **rotation time**, and **lease/token lifecycle** are four distinct concepts.
- CAS detects certain write conflicts, but does not replace schema validation, data merging, or access control.
- Old versions can be soft-deleted, destroyed, or pruned from history; never assume every version is readable or that old credentials remain valid.
- Typed mapping still requires validation, integration testing, and safe observability. Never log `Versioned<T>` or DTOs containing secrets.

## References

- [Spring Vault — `Versioned<T>` API](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/support/Versioned.html): versioned value and metadata.
- [Spring Vault — `VaultVersionedKeyValueOperations` API](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/core/VaultVersionedKeyValueOperations.html): versioned KV v2 operations.
- [Spring Vault — Vault Secrets Engines](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html): KV v1/KV v2, version reads, and data semantics.
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2): `data`/`metadata` layers, CAS, soft delete, and destroy.
- [HashiCorp Vault — KV Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/kv): purpose of the KV engine and differences between versions.
