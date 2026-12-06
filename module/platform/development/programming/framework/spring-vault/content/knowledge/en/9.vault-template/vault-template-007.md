# Reading Metadata, Warnings, and Lease Information in Spring Vault Responses

When calling **`VaultTemplate`**, a Java application usually focuses first on the secret data. However, a HashiCorp Vault response carries additional details essential for proper operation: **request metadata**, **warnings (`warnings`)**, and **lease information** for time-limited secrets. With KV v2, there is also a **version metadata** layer inside `data`. Confusing these concepts can cause an application to try renewing a lease-less secret, overlook warnings, or misread configuration versions.

This lesson belongs to the **VaultTemplate** chapter of the **SPRING_VAULT** module: using Java and Spring Vault to access HashiCorp Vault via `VaultTemplate`, workload authentication, least-privilege policies, KV secrets, token/lease lifecycles, Transit encryption, PKI, error handling, monitoring, and integration testing. In this lesson, we focus on **how to observe and interpret metadata, warnings, and leases in responses**; actual lease renewal and revocation are explained at the lifecycle level so they are not confused with read calls.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Vault response-level fields** from **KV v2 version metadata** in `data.metadata`.
2. Read `request_id`, `warnings`, `lease_id`, `lease_duration`, and `renewable` via `VaultResponse`/`VaultResponseSupport<T>`.
3. Explain when a lease is meaningful; distinguish dynamic secret leases, token lifetimes, and KV versioning.
4. Write Java code that extracts only necessary operational information, validates `null`/mistyped values, and avoids logging secret contents.
5. Design tests for responses with warnings, with/without leases, KV v2 with metadata, and common Vault errors.

## 1. Structure of a Vault Response

Example request reading a KV v2 key in mount `secret`:

```java
VaultResponse response =
        vaultTemplate.read("secret/data/app/database");
```

Suppose key `app/database` is at version 4; Vault's HTTP response may have an **abbreviated** shape like:

```json
{
  "request_id": "example-request-id",
  "lease_id": "",
  "renewable": false,
  "lease_duration": 0,
  "data": {
    "data": {
      "username": "demo_user",
      "password": "demo-only"
    },
    "metadata": {
      "created_time": "2026-01-15T09:30:00Z",
      "deletion_time": "",
      "destroyed": false,
      "version": 4,
      "custom_metadata": null
    }
  },
  "warnings": null
}
```

This is an illustrative example, **not a fixed schema for every endpoint**. Some fields may be absent, empty, or returned differently depending on the engine, operation, and Vault version. When mapped by Spring Vault, common response fields live on `VaultResponse`, while `response.getData()` is the map corresponding to the outer JSON `data` field.

| Field | Level in Vault JSON | Meaning |
|---|---|---|
| `request_id` | Top level | Trace identifier for the request to Vault |
| `warnings` | Top level | Warnings/messages from Vault, may be empty or absent |
| `lease_id` | Top level | Lease identifier for **leased secrets**; may be empty |
| `lease_duration` | Top level | Lease duration returned by Vault, usually in **seconds** |
| `renewable` | Top level | Indicates whether Vault marks the lease in the response as renewable |
| `data` | Top level | Endpoint payload; in KV v2 it contains inner `data` and `metadata` |
| `data.metadata` | Inside KV v2 `data` | Version, creation time, deletion status, and custom metadata for the **KV key** |

**Key distinction:** Top-level `lease_duration` and KV v2's `metadata.version` serve **two different mechanisms**. KV versioning records the history of a static secret; a lease describes the validity window and lifecycle of a leased secret.

```mermaid
flowchart TD
    A["Vault API response"] --> B["request_id"]
    A --> C["warnings"]
    A --> D["lease_id / lease_duration / renewable"]
    A --> E["data"]
    E --> F{"Secrets engine?"}
    F -->|"KV v1"| G["Secret fields"]
    F -->|"KV v2"| H["data.data: secret fields"]
    F -->|"Dynamic engine"| I["Credential/certificate fields and engine data"]
    H --> J["data.metadata: version / created_time / destroyed"]
```

## 2. Reading General Metadata via `VaultResponse`

`VaultResponse` lets you access data and common response properties without parsing raw JSON. A Java example:

```java
VaultResponse response =
        vaultTemplate.read("secret/data/app/database");

if (response == null) {
    throw new IllegalStateException(
            "Vault returned no usable data at the requested key");
}

String requestId = response.getRequestId();
String leaseId = response.getLeaseId();
long leaseDurationSeconds = response.getLeaseDuration();
boolean renewable = response.isRenewable();
```

The method names above belong to Spring Vault's response-getter methods. In projects using a different Spring Vault version, check the actual dependency API before using advanced features. **You do not need to print the entire `response` to inspect these fields.**

### What Is `request_id` For?

`request_id` is generated by Vault to help correlate operational events and investigate errors. If present on the response, it can be included in **controlled internal logs** or tracing systems along with the operation name and outcome. A `request_id`:

- Is not a secret path or business key.
- Is not a lease ID or token.
- Does not prove the application read schema-valid data.
- May be absent in some branches lacking a response payload; always handle `null`.

When returning errors to end users, prefer an **internal correlation ID** instead of exposing raw Vault details. Do not use `request_id` as an identifier in business logic.

### `data` Is Not General Metadata

`response.getData()` holds the endpoint's payload per its contract. With KV v2, this map contains both secret `data` and version `metadata`. With dynamic database credentials, `data` may contain `username` and `password`; it **does not contain lease metadata in the same structure as KV v2**. Do not apply one map-casting pattern to every secrets engine.

## 3. KV v2-Specific Metadata

KV v2 version metadata lives in the `data.metadata` layer of the response JSON. When using raw `VaultTemplate.read()`, unwrap the outer map:

```java
VaultResponse response =
        vaultTemplate.read("secret/data/app/database");

if (response == null || response.getData() == null) {
    throw new IllegalStateException("KV v2 secret not found");
}

Map<String, Object> envelope = response.getData();
Object rawMetadata = envelope.get("metadata");

if (!(rawMetadata instanceof Map<?, ?> metadata)) {
    throw new IllegalStateException(
            "KV v2 response is missing version metadata");
}

Object rawVersion = metadata.get("version");
if (!(rawVersion instanceof Number number)) {
    throw new IllegalStateException(
            "KV v2 metadata is missing a valid version number");
}

int version = number.intValue();
```

Above, the example intentionally highlights **the data traversal path**. In production, verify the version is a positive integer and avoid `intValue()` truncating fractional values or overflowing; the full service example in a later section performs strict validation.

Common fields in KV v2 read metadata:

| Field | Common Type | Interpretation |
|---|---|---|
| `version` | Integer | Version of the secret just read |
| `created_time` | RFC 3339 timestamp string | When the version was created |
| `deletion_time` | Timestamp string or empty | When soft deletion was scheduled/marked; empty usually means not deleted |
| `destroyed` | Boolean | Whether the version's data has been destroyed |
| `custom_metadata` | Object or `null` | Custom metadata for the key, if configured |

This `metadata` field **does not replace** calling dedicated KV v2 metadata management endpoints, such as `GET secret/metadata/app/database`, when you need version history, CAS settings, or multi-version status. The dedicated metadata endpoint requires `read` policy on `secret/metadata/...`, whereas reading KV v2 secret values uses `secret/data/...`.

### KV v2 Metadata Is Not a Lease

Suppose `version=4` and `created_time` was several days ago. That does not mean the secret has a four-day lease, nor that the application should renew it based on `created_time`. Versioning is a write-history mechanism. **A standard KV secret is not a dynamic secret with an automatic lease**; to update KV data, the application must write a new version via its own rotation workflow.

When the latest version is soft-deleted, a value read may return no usable content even though key metadata still exists. Thus, "unable to read secret" does not equal "metadata was permanently deleted".

## 4. Reading and Handling `warnings`

Vault can attach `warnings` in a response to report noteworthy conditions without **necessarily turning the request into an error**. Warnings can describe configuration, API policy, or operational status, depending on the endpoint. Simplified JSON example:

```json
{
  "request_id": "example-request-id",
  "data": {
    "result": "example"
  },
  "warnings": [
    "Example warning from Vault endpoint"
  ]
}
```

In Spring Vault, you can read the warnings list from the response:

```java
VaultResponse response = vaultTemplate.read("some/endpoint");
if (response != null) {
    List<String> warnings = response.getWarnings();

    if (warnings != null && !warnings.isEmpty()) {
        // Record warning count or classification code.
        // Avoid printing the entire response or secrets to logs.
    }
}
```

**Note:** The path `some/endpoint` only illustrates the API; replace it with a supported endpoint path, proper policy, and real meaning in your environment. There is no guarantee Vault will always return `warnings` for a given call. Do not write unit tests expecting every KV read to include warnings.

Handling principles:

1. **Warnings do not equal HTTP errors.** If an endpoint succeeds with a warning, whether to halt or proceed depends on the warning type and application requirements.
2. **Expect `null` and empty lists.** Not every response contains warnings.
3. **Do not log verbatim by default.** Messages can include paths, mount names, or operational details; classify, bound length, and sanitize sensitive data before sending to observability systems.
4. **Do not ignore all warnings.** Repeated or spiking warnings warrant operational alerts, but do not couple system behavior to free-form text strings that are not guaranteed stable.
5. **Distinguish warnings from exceptions.** HTTP 403, timeouts, or TLS errors still require separate exception handling.

If the application must react differently to specific warnings, rely on the endpoint's official contract and structured signals if available, rather than matching substrings in warning text.

## 5. What Is a Lease in a Response?

A **lease** is Vault's mechanism for attaching a lifecycle to certain dynamically issued secrets, such as credentials from the database secrets engine. Responses may include three fields:

- `lease_id`: lease identifier issued by Vault, used in appropriate lease management operations.
- `lease_duration`: lease duration returned in the response, typically in **seconds**; not an absolute timestamp.
- `renewable`: indicates whether the lease is eligible for renewal per Vault's contract; **does not guarantee** a future renewal attempt will succeed.

Hypothetical example reading dynamic database credentials from mount `database`:

```java
VaultResponse response =
        vaultTemplate.read("database/creds/app-reader");

if (response == null || response.getData() == null) {
    throw new IllegalStateException(
            "Vault did not return credential details");
}

String leaseId = response.getLeaseId();
long ttlSeconds = response.getLeaseDuration();
boolean renewable = response.isRenewable();
Map<String, Object> credentials = response.getData();
```

A simplified JSON response might look like:

```json
{
  "request_id": "example-dynamic-request",
  "lease_id": "database/creds/app-reader/example-lease",
  "lease_duration": 3600,
  "renewable": true,
  "data": {
    "username": "v_example_user",
    "password": "example-only"
  }
}
```

The path `database/creds/app-reader` is only valid if the database secrets engine and matching role have been configured. The example above **does not set up an engine or issue real secrets**; all values are dummy data. For other engines such as PKI, data fields, lifetimes, and revocation mechanisms can differ. For Transit, encrypt/decrypt operations returning ciphertext do not carry the same lease semantics as dynamic database credentials.

### Interpreting Duration

If Vault returns `lease_duration = 3600`, this is a **duration of roughly one hour in seconds**, not "expires at second 3600 of the day". By the time the application receives the response, time has already elapsed; do not add the duration to client parse time and treat it as an exact hard deadline. Account for network latency, clock skew, processing overhead, and early lease revocation.

If there is a `lease_id` with `renewable=false`, the application may need to request fresh credentials before the lease expires, per engine policy. If `renewable=true`, still use managed renewal/revocation mechanisms and handle permission errors or expired leases. Never build an infinite renewal loop around a single read call.

### KV Secrets Typically Have No Dynamic Lease

A KV v1/v2 read typically returns an empty `lease_id`, `lease_duration` of `0`, and `renewable=false`. This **does not mean the secret is missing** or "already expired"; it simply means that KV read does not issue a dynamic lease like database credentials do.

| Data Type | Expiration/Version Info to Track | Appropriate Handling |
|---|---|---|
| Static KV v1/v2 | KV v2 version, separate rotation process | Re-read/refresh as needed; do not try to renew a KV lease |
| Dynamic database credentials | Lease ID, TTL, renewable flag, renew/revoke errors | Manage lease lifecycle and swap credentials promptly |
| Vault access token | Token TTL/renewability per authentication method | Manage token/session per auth lifecycle |
| Transit encrypt/decrypt | Encryption response and key status | Do not treat ciphertext as a leased dynamic credential |

**Tokens differ from secret leases.** The identity/token Spring Vault uses to call `read()` has its own TTL and renewal mechanism. Never use `response.getLeaseDuration()` from a KV read to infer token TTL. Responses from authentication endpoints may carry token details under `auth` with a separate representation; use the appropriate auth lifecycle APIs to manage tokens.

## 6. Java Example: Separating Secret Content and Operational Info

The service below uses Java 17+, a configured `VaultTemplate`, and a KV v2 key structured with `username`/`password`. It **exposes only selected operational fields**, without returning raw maps or logging passwords. Metadata version is validated as an integer, warnings are only counted, and lease info is summarized as a boolean and a duration.

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.util.List;
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class VaultResponseInspector {

    private final VaultTemplate vaultTemplate;

    public VaultResponseInspector(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public InspectedSecret readKv2DatabaseSecret() {
        VaultResponse response =
                vaultTemplate.read("secret/data/app/database");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                    "KV v2 data not found");
        }

        Map<String, Object> envelope = response.getData();
        Map<?, ?> values = requireMap(
                envelope.get("data"), "KV v2 data");
        Map<?, ?> metadata = requireMap(
                envelope.get("metadata"), "KV v2 metadata");

        DatabaseSecret secret = new DatabaseSecret(
                requiredString(values, "username"),
                requiredString(values, "password"));

        int version = requiredVersion(metadata.get("version"));

        ResponseInfo info = summarize(response);
        return new InspectedSecret(secret, version, info);
    }

    public ResponseInfo inspectDynamicCredentialResponse() {
        VaultResponse response =
                vaultTemplate.read("database/creds/app-reader");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                    "Dynamic credentials not received");
        }

        // Summarize metadata only; never log or return
        // username/password contents from response.getData().
        return summarize(response);
    }

    private static ResponseInfo summarize(VaultResponse response) {
        String leaseId = response.getLeaseId();
        boolean hasLease = leaseId != null && !leaseId.isBlank();

        long rawSeconds = response.getLeaseDuration();
        long seconds = Math.max(0L, rawSeconds);

        List<String> warnings = response.getWarnings();
        int warningCount = warnings == null ? 0 : warnings.size();

        String requestId = response.getRequestId();

        return new ResponseInfo(
                requestId,
                hasLease,
                Duration.ofSeconds(seconds),
                hasLease && response.isRenewable(),
                warningCount);
    }

    private static Map<?, ?> requireMap(
            Object value, String field) {
        if (!(value instanceof Map<?, ?> result)) {
            throw new IllegalStateException(
                    "Vault response missing structure: " + field);
        }
        return result;
    }

    private static String requiredString(
            Map<?, ?> values, String field) {
        Object value = values.get(field);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalStateException(
                    "Secret missing valid field: " + field);
        }
        return text;
    }

    private static int requiredVersion(Object raw) {
        if (!(raw instanceof Number number)) {
            throw new IllegalStateException(
                    "Missing numeric KV version");
        }

        final int version;
        try {
            version = new BigDecimal(number.toString()).intValueExact();
        } catch (NumberFormatException | ArithmeticException ex) {
            throw new IllegalStateException(
                    "KV version is not a valid integer");
        }

        if (version < 1) {
            throw new IllegalStateException(
                    "KV version must be a positive integer");
        }
        return version;
    }

    public record DatabaseSecret(
            String username, String password) {
        @Override
        public String toString() {
            return "DatabaseSecret[REDACTED]";
        }
    }

    public record ResponseInfo(
            String requestId,
            boolean hasLease,
            Duration leaseDuration,
            boolean renewable,
            int warningCount) {}

    public record InspectedSecret(
            DatabaseSecret secret,
            int kvVersion,
            ResponseInfo responseInfo) {
        // Prevent toString() of the record wrapping DatabaseSecret
        // from leaking info or accidentally expanding in logs.
        @Override
        public String toString() {
            return "InspectedSecret[REDACTED]";
        }
    }
}
```

The example intentionally checks `response.getLeaseId()` to determine **whether a lease ID exists**. It **does not return the raw lease ID** in the summary DTO: lease IDs can be used in administrative actions and should not be shared unnecessarily. `requestId` is included in the operational DTO, though its consumers should be restricted; there is usually no need to expose it to external clients.

`Duration.ofSeconds(...)` makes the TTL unit explicit. For KV, `hasLease=false` is usually a clearer signal than `0`. Still, `ResponseInfo` is only a **point-in-time snapshot of the response** and does not perform renew/revoke, refresh, or caching on its own.

### Choosing a Typed Response

With the typed `VaultResponseSupport<T>` API, general response fields can still be inspected via `VaultResponseSupport`, while `getData()` is mapped to type `T`. For KV v2, use `VaultKeyValueOperations` matching the backend so the library unwraps `data`, and use dedicated APIs/responses if detailed version metadata is needed. Do not expect a secret DTO to contain `lease_id` or `version` fields when those live at different JSON levels.

## 7. Observing Leases via Lifecycle Management Mechanisms

Reading `lease_id`, `lease_duration`, and `renewable` only supplies initial input. An application using dynamic credentials needs a lifecycle management workflow:

1. **Obtain leased secret:** issue dynamic credentials with an appropriate identity/policy.
2. **Track remaining TTL:** use safety margins; never treat the returned TTL as an exact deadline starting from client processing time.
3. **Renew when permitted and appropriate:** when `renewable=true`, use the corresponding lease management API; handle max TTL limits, permissions, and renewal outcomes.
4. **Re-issue when necessary:** for non-renewable leases, renewal failures, or expiring credentials, fetch fresh credentials and update active consumers.
5. **Revoke and close connections:** when credentials are no longer needed or have been replaced, run revoke/cleanup procedures supported by the engine.
6. **Monitor renewal/revocation failures:** track latency, active managed leases, credential swap readiness, and alert before connectivity breaks.

Spring Vault provides secret/lease lifecycle support (such as `SecretLeaseContainer`) when applications need managed issuance and renewal. Design caching, rotation, and target-service connection handling specifically for each secrets engine. Never write a timer driven by `getLeaseDuration()` from **a KV read** to renew KV keys.

```mermaid
flowchart TD
    A["Read dynamic secret"] --> B{"Has lease_id?"}
    B -->|"No"| C["Do not manage via lease loop"]
    B -->|"Yes"| D["Track TTL with safety margin"]
    D --> E{"renewable?"}
    E -->|"Yes"| F["Attempt renew via lease API"]
    E -->|"No"| G["Schedule secret re-issuance"]
    F --> H{"Renew succeeded?"}
    H -->|"Yes"| D
    H -->|"No"| G
    G --> I["Swap credentials and update connections"]
    I --> J["Revoke/cleanup if applicable"]
```

## 8. Permissions, Errors, and Safe Response Handling

To read KV v2 `secret/data/app/database`, a minimal policy might be:

```hcl
path "secret/data/app/database" {
  capabilities = ["read"]
}
```

To read dynamic database credentials—assuming the database engine and role are configured—an example read policy is:

```hcl
path "database/creds/app-reader" {
  capabilities = ["read"]
}
```

`read` permission on a given endpoint **does not automatically grant** lease administration, policy changes, metadata deletion, or access to other paths. If lease management or metadata APIs are needed, grant additional permissions strictly as required to the right identity; never grant broad `sudo` permissions just to inspect a response field.

### Errors to Classify

| Case | Possible Meaning | How to Handle |
|---|---|---|
| `response == null` | Resource unavailable or endpoint/client convention | Check contract; report missing data without assuming a lease exists |
| `response.getData() == null` | Missing required payload or unexpected response | Do not dig deeper into `data`; verify endpoint schema |
| KV v2 missing `metadata` or wrong `version` type | Response violates expected contract | Report schema error; never default version to `0` |
| `warnings == null` or `warnings.isEmpty()` | No warnings returned | Proceed if data/schema is valid |
| Empty `lease_id`, `lease_duration=0` | Usually no dynamic lease, especially for KV | Do not attempt to renew based on this value |
| `renewable=false` | Cannot assume lease is renewable | Plan credential re-issuance/rotation for leased engines |
| HTTP 403 | Missing path capability or mismatched identity | Check ACL; do not downgrade to a generic warning |
| Auth/token error | Workload failed authentication or token expired | Handle token/session lifecycle |
| Timeout, TLS, or Vault 5xx | Infrastructure temporarily unavailable | Enforced timeouts and bounded retries; emit sanitized metrics |

Even though metadata and warnings are not passwords, they can still reveal mount names, paths, system topology, and operational state. Therefore:

- **Never log entire `VaultResponse` or `getData()`**; raw responses may contain secrets.
- Record only metrics like `vault.read.duration`, `vault.read.success`, warning counts, lease presence flags, and error categories. Avoid attaching raw lease IDs, usernames, dynamic secret paths, or tokens as metric labels, as that leaks data and explodes cardinality.
- Avoid logging warnings verbatim; if stored for investigation, enforce access controls, scrub sensitive info, and cap retention.
- Use verified HTTPS/TLS and workload authentication. Token TTL and secret lease TTL must be observed via separate mechanisms.

## 9. Hands-On Practice and Integration Testing

Use a dedicated test Vault or isolated Vault container. To observe KV v2 metadata, you need a v2 mount and a key with at least one version:

```bash
# Enable mount only if it does not already exist (Vault dev may already have secret).
vault secrets enable -path=secret -version=2 kv

# Store a dummy secret to create version 1.
vault kv put -mount=secret app/database \
  username=demo_user password=demo-only

# Write again to create the next version.
vault kv put -mount=secret app/database \
  username=demo_user password=rotated-demo

# Inspect version and metadata via CLI.
vault kv get -mount=secret app/database
vault kv metadata get -mount=secret app/database
```

This uses Bash syntax; if running in Windows PowerShell, use a single-line command or PowerShell's line continuation syntax. Values are purely dummy data. Inspecting `database/creds/app-reader` is only meaningful if you have **configured the database secrets engine and a test role**; you cannot use KV commands to create a dynamic database lease.

### Test Matrix

| Case | Expectation |
|---|---|
| Read current KV v2 version | Separates `data.data` and `data.metadata` properly |
| Read KV v2 with integer `metadata.version` | Extracts exact version without treating it as a lease TTL |
| `metadata.version` missing/mistyped/negative | Detects invalid schema without returning a default version |
| KV v2 has `lease_id=""`, `lease_duration=0`, `renewable=false` | Recognizes absence of dynamic lease while accepting valid secret |
| Response has `warnings=null` | `warningCount=0`, no null errors |
| Response has two warnings | `warningCount=2`, no raw response logged |
| Dynamic credentials with lease | Recognizes `hasLease=true`, reads TTL in seconds and renewable flag |
| Dynamic credentials with `renewable=false` | Does not mark as renewable; schedules re-issuance properly |
| Non-existent path or soft-deleted KV version | Does not dereference `null`; distinguishes from responses containing metadata |
| Token lacks `read` permission | Handles 403 error instead of returning fake operational info |
| Timeout, Vault 5xx, or TLS error | Classifies infrastructure failure with bounded retry; logs no credentials |
| Logs/metrics/audits | Contain no raw tokens, passwords, or unnecessary lease IDs |

In **unit tests**, you can mock `VaultTemplate.read()` returning `VaultResponse` objects with various metadata/warning/lease combinations to verify summarization and validation logic. **Integration tests** against a real Vault or container verify JSON shapes, field mappings, policies, KV v2 state, and real dynamic engine leases. For renewal flows, write dedicated tests for near-expiry leases, failed renewals, and credential swapping rather than inferring behavior from a mock response.

## 10. Common Pitfalls

**Equating `metadata.version` with `lease_duration`.** KV v2 version is a write counter, not a TTL. Lease duration is in seconds for a Vault-issued lease.

**Assuming a KV secret with `lease_duration=0` is expired.** KV typically does not issue dynamic leases on read. Whether a key has usable data depends on the KV contract and version state.

**Assuming `renewable=true` guarantees successful renewal.** Renewal also depends on max TTL, policies, lease state, and engine rules; handle failures and plan re-issuance.

**Using a secret's lease to measure token TTL.** Token/session and dynamic secret leases can have different durations and rules. Never mix auth lifecycle logic with lease management logic.

**Printing warnings and entire responses to logs.** `VaultResponse` often contains the secret itself; warnings may carry sensitive operational details. Extract only controlled information.

**Skipping the KV v2 `data` layer.** `response.getData()` holds the envelope; version metadata is at `response.getData().get("metadata")`, while secret values are at `response.getData().get("data")`.

**Treating warnings as exceptions, or vice versa.** A successful HTTP response can include warnings; 403s/timeouts must be handled as errors, not turned into warning strings.

**Assuming a single read suffices to manage a lease forever.** Leases require time tracking, refreshing, renewing/revoking where applicable, handling outages, and credential lifecycle management.

## Self-Check Questions

1. In KV v2 response JSON, at which levels do `request_id` and `data.metadata.version` reside? What does each field mean?
2. When `warnings` is `null`, how should the application handle it? Why should you avoid logging every warning verbatim?
3. If a KV read returns `lease_id=""` and `lease_duration=0`, can you conclude the secret has expired?
4. What does `lease_duration=3600` mean? Why should it not be treated as an absolute timestamp?
5. If `renewable=true`, what additional safeguards does the application need before relying on lease renewal?
6. Why can't you use `VaultResponse.getLeaseDuration()` from a KV secret to infer the remaining lifetime of the current token?
7. Which test scenarios help catch confusion between version metadata, warnings, and leases?

**Reference Hints:** Common fields (`request_id`, `warnings`, `lease_id`, `lease_duration`, `renewable`) sit at the Vault response level; KV v2's `data.metadata` describes the secret version. Warnings are operational signals, leases govern the lifecycle of leased secrets, and token TTL and KV versioning follow separate mechanisms. Extracting the right data layers, validating types/`null`, protecting logs, and running integration tests make Spring Vault Java applications safer.
