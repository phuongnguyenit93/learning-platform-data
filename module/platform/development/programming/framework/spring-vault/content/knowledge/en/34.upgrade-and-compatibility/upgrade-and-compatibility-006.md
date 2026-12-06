# Reviewing Serialization, Nullability Contracts, and Data Models

## 1. Objectives When Upgrading Spring Vault

In the **SPRING_VAULT** module, Java applications communicate with HashiCorp Vault via `VaultTemplate` / `VaultOperations` and specialized APIs to read KV secrets, authenticate workloads, manage tokens/leases, and use Transit encryption or PKI. When upgrading **Spring Vault**, **Spring Boot / Spring Cloud Vault**, Jackson, the JDK, or the Vault server, an API call may still return HTTP 200 while **the data entering the application takes a different shape than expected**.

Real-world examples:

- Previously, a service read KV v1 with `VaultOperations.read("secret/orders")`; after moving the mount to KV v2, the JSON response introduces `data.data` and `data.metadata` layers.
- `(String) response.getData().get("maxAttempts")` throws `ClassCastException` because the JSON field is numeric rather than a string.
- Previously, `clientToken` was always present; after a fixture or policy change, the payload contains `null`, omits the key, or the read response returns `null`.
- A Java `record` deserialized from JSON gets instantiated even though a required field is missing; the failure surfaces only later when the app calls a URL or opens a connection.
- A newer Spring Vault method adds explicit nullability contracts; static analyzers start flagging code that previously assumed responses were never null.
- Adopting DTOs or specialized PKI/Transit types eliminates untyped map lookups that previously bypassed type safety.

Therefore, **“Reviewing Serialization, Nullability Contracts, and Data Models”** is not merely changing packages or imports. This lesson focuses on establishing **verifiable data contracts** between Vault and your application so valid operations keep succeeding after upgrades, missing-data cases are classified accurately, and secrets never leak in error messages.

### Learning Outcomes

After this lesson, you should be able to:

1. Describe the three data layers: Vault HTTP JSON, Spring Vault response models, and business DTOs.
2. Distinguish `VaultResponse`, `VaultResponseSupport<T>`, `Versioned<T>`, and secrets-engine-specific APIs.
3. Classify **null response**, **null data**, **missing field**, **explicit JSON null**, **wrong field type**, and **HTTP errors**.
4. Write Java code that maps KV v2 through the right APIs without unchecked map casts.
5. Design regression tests and migration checklists for JSON shape, naming, data types, nullability, and error changes.

## 2. Three Distinct Contracts That Must Not Be Conflated

~~~mermaid
flowchart LR
    A["Vault HTTP API: JSON envelope"] --> B["Spring Vault HTTP client / Jackson"]
    B --> C["VaultResponse / VaultResponseSupport / Versioned"]
    C --> D["Application-owned mapper/validation"]
    D --> E["Immutable DTOs and business logic"]
    F["KV v1 / KV v2 / Transit / PKI / Database"] --> A
    G["Vault ACL + auth + server version"] --> A
~~~

| Layer | Input / Output | Owner | Contract to Verify |
|---|---|---|---|
| Vault HTTP | JSON body, status, headers, mount path | Vault server and API version | `data`, `auth`, `lease_id`, `errors`, nested fields, and error codes |
| Spring Vault | `VaultResponse`, `VaultResponseSupport<T>`, `Versioned<T>`, exceptions | Spring Vault and configured HTTP converters | Nullability, typed mapping, KV abstractions, error handling |
| Application DTO | `OrdersSettings`, `DatabaseCredential`, business config | Application team | Required/optional fields, formats, bounds, validation, compatibility |
| Spring Cloud Vault Config Data (if used) | `Environment` / property sources | Spring Cloud Vault + Spring Boot | Value types and property precedence; startup binding |
| Runtime infrastructure | Token sessions, TLS, PKI certificates, DB pools | App + Vault + backends | Lifecycle and validity differ from JSON parsing succeeding |

**The same JSON does not always require manual map unwrapping.** With direct `VaultOperations.read`, the app handles the HTTP structure itself. With `opsForKeyValue(..., KV_2)`, Spring Vault already resolves the KV v1/v2 difference. Unwrapping a second time in application code can mistakenly yield `null` even when the secret exists.

## 3. Standardizing Terminology Before Evaluating Compatibility

| Term | Example | Mistake If Misunderstood |
|---|---|---|
| Serialization | Java object/Map → JSON on `put` or `write` | Wrong field names, nulls, or field counts sent |
| Deserialization | JSON → `VaultResponse` / DTO | Type mismatch, lost metadata, unintended defaults |
| JSON envelope | `request_id`, `data`, `lease_duration` | Confusing business payload with Vault metadata |
| Business payload | `data.apiUrl` or `data.data.apiUrl` | Reading at the wrong nesting level yields null |
| Nullability | Method may return `null` | NPE or silently turning missing data into defaults |
| Backward compatibility | New client reads data produced by older server/fixtures | Production breaks during staggered rollouts |
| Forward compatibility | Client tolerates new non-breaking fields | Deserialization fails on unknown properties |
| Error contract | 403 vs. 404 vs. timeout vs. validation | Misdiagnosing ACL denial as “secret not found” |

An upgrade request should list exact **before/after versions** for Spring Vault, Vault server, JDK, Jackson, and Spring Cloud Vault starters. Never infer from version numbers alone that all behavior stayed identical; read migration guides, Javadocs, and test with the actual versions in your system.

## 4. Understanding Vault HTTP JSON Structure

Many Vault API JSON responses include **outer envelope** fields:

~~~json
{
  "request_id": "sample-request-id",
  "lease_id": "",
  "renewable": false,
  "lease_duration": 0,
  "data": {
    "example": "value"
  },
  "auth": null,
  "warnings": null
}
~~~

This is an **illustrative schema**; not every endpoint returns all fields. Some successful operations return an empty body (e.g., HTTP 204) or custom shapes. `lease_id` may be absent or empty for static KV secrets while being populated and meaningful for dynamic database credentials.

### Core Spring Vault Models

- `VaultResponse` is the generic model using `Map<String, Object>` for `data`.
- `VaultResponseSupport<T>` lets `data` be typed as `T` when supported by specialized APIs or typed reads.
- Properties such as `getRequestId()`, `getLeaseId()`, `getLeaseDuration()`, `isRenewable()`, and `getAuth()` belong to the envelope, **not** to business fields inside the `data` map.
- `getData()` may return `null`; in supported versions, `getRequiredData()` throws `IllegalStateException` when data is missing.
- Versioned KV v2 APIs can return `Versioned<T>` to keep **content** and **version/metadata** distinct.

Do not treat `getAuth()` and `getData()` as aliases for the same payload. Token-issuing responses place the token under `auth`, whereas KV reads place secrets under `data`.

### Two Types of Metadata That Must Not Be Mixed

1. **Envelope metadata:** outer request ID, lease ID, duration, warnings, and wrap info.
2. **KV v2 metadata:** version number, creation/deletion timestamps, `destroyed` flag, and custom metadata of **a secret version**.

For instance, `VaultResponseSupport.getMetadata()` is not automatically the same as `data.metadata` when calling KV v2 directly via HTTP. To work with versions, prefer `VaultVersionedKeyValueOperations`.

## 5. KV v1 vs. KV v2: The Biggest Data-Shape Shift

A logical secret stored at key `apps/orders/settings` under mount `kv` contains:

~~~json
{
  "apiUrl": "https://orders.internal.example.test",
  "maxAttempts": 3,
  "enabled": true
}
~~~

With KV **v1**, the HTTP response looks like:

~~~json
{
  "data": {
    "apiUrl": "https://orders.internal.example.test",
    "maxAttempts": 3,
    "enabled": true
  }
}
~~~

With KV **v2**, calling `GET /v1/kv/data/apps/orders/settings` returns:

~~~json
{
  "data": {
    "data": {
      "apiUrl": "https://orders.internal.example.test",
      "maxAttempts": 3,
      "enabled": true
    },
    "metadata": {
      "created_time": "2026-11-25T08:00:00Z",
      "deletion_time": "",
      "destroyed": false,
      "version": 2
    }
  }
}
~~~

Both responses omit outer envelope fields to focus on the data section. **KV v2 has two `data` layers when called directly over HTTP.**

| Comparison Point | KV v1 | KV v2 |
|---|---|---|
| Raw read path | `kv/apps/orders/settings` | `kv/data/apps/orders/settings` |
| Raw payload path | `response.data.apiUrl` | `response.data.data.apiUrl` |
| Version metadata | No version model | `response.data.metadata.version` |
| Raw write | Body is the secret content | Body `{"data": {...}}`, optional CAS |
| Delete | Per KV v1 endpoint | Soft-delete/destroy/undelete with distinct semantics |
| Recommended Spring API | `opsForKeyValue("kv", KV_1)` | `opsForKeyValue("kv", KV_2)` or `opsForVersionedKeyValue("kv")` |

**Rule:** When using `VaultKeyValueOperations` with `KV_2`, read `getData()` on the `VaultResponse` returned by **that abstraction** instead of looking up another `"data"` key inside it. Spring Vault unwraps KV v2 for you. Conversely, when calling `VaultOperations.read("kv/data/...")` directly, the `getData()` map still contains the two keys `data` and `metadata`.

### Fragile Code After Switching KV v1 → KV v2

~~~java
VaultResponse raw = vault.read("kv/data/apps/orders/settings");

// WRONG: raw KV v2 payload does not place apiUrl directly at this level.
String url = (String) raw.getRequiredData().get("apiUrl");

// WRONG: unchecked cast without verifying nested map and element types.
@SuppressWarnings("unchecked")
Map<String, String> payload =
    (Map<String, String>) raw.getRequiredData().get("data");
~~~

Casting to `Map<String, String>` is erased at runtime; values inside can still be numbers, Booleans, nested maps, or null. The cast often explodes only when reading a specific key.

## 6. Using Specialized KV APIs to Keep Contracts Stable

When reading logical secrets, `VaultKeyValueOperations` isolates Java code from KV v1/v2 path and envelope differences:

~~~java
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

VaultKeyValueOperations kv =
    vaultOperations.opsForKeyValue("kv", KeyValueBackend.KV_2);

VaultResponse response = kv.get("apps/orders/settings");

if (response == null) {
    throw new IllegalStateException("Required Vault secret is absent");
}

Object attempts = response.getRequiredData().get("maxAttempts");
~~~

Java code passes the logical key `apps/orders/settings` without prepending `data/` to `get`. This syntax matches the API pattern documented for `VaultKeyValueOperations`.

### Mapping Directly to a Typed DTO

Spring Vault supports the `get(path, Class<T>)` overload. Define a JSON-compatible DTO:

~~~java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record OrdersSettings(
        String apiUrl,
        Integer maxAttempts,
        Boolean enabled) {

    public OrdersSettings {
        if (apiUrl == null || apiUrl.isBlank()) {
            throw new IllegalArgumentException("apiUrl is required");
        }
        if (maxAttempts == null || maxAttempts < 1 || maxAttempts > 10) {
            throw new IllegalArgumentException("maxAttempts must be 1..10");
        }
        if (enabled == null) {
            throw new IllegalArgumentException("enabled is required");
        }
    }
}
~~~

Reader:

~~~java
import java.util.Objects;

import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponseSupport;

public final class OrdersSettingsRepository {

    private final VaultKeyValueOperations kv;

    public OrdersSettingsRepository(VaultOperations vault) {
        this.kv = Objects.requireNonNull(vault)
                .opsForKeyValue("kv", KeyValueBackend.KV_2);
    }

    public OrdersSettings loadRequired() {
        VaultResponseSupport<OrdersSettings> result =
                kv.get("apps/orders/settings", OrdersSettings.class);

        if (result == null) {
            throw new IllegalStateException("Orders settings not found");
        }

        OrdersSettings settings = result.getData();

        if (settings == null) {
            throw new IllegalStateException("Orders settings data is null");
        }

        return settings;
    }
}
~~~

Benefits:

- Application code works with `OrdersSettings` rather than scattered `Map<String,Object>` lookups.
- Business logic does not need to know about KV v2's `data.data` wrapper.
- The DTO enforces clear invariants on required fields: rejecting blank URLs or negative retry counts.
- Extra fields from the server are ignored **by explicit DTO choice** via `@JsonIgnoreProperties(ignoreUnknown=true)`.

Be careful: Jackson may wrap constructor-validation exceptions inside its mapping exception rather than surfacing the bare `IllegalArgumentException` from the record. Test by **boundary deserialization/contract failure category** rather than overly brittle exception-class assertions.

### Should You Allow Unknown Fields?

| Policy | Benefit | Risk |
|---|---|---|
| `ignoreUnknown=true` | Tolerant reader; new metadata/business fields do not break older apps | Misspelled field names can go unnoticed |
| Strict unknown-field validation | Catches schema typos early | Adding fields in Vault can break older clients |
| Explicit schema/allowlist check in CI | Separates compatibility from data approval policy | Adds schema-management overhead |

No single default fits every system. High-assurance credentials may require strict schemas; frequently evolving config payloads may tolerate extra fields while still **validating every required field**.

## 7. Versioned KV v2: A Metadata-Rich Data Model

If the application needs CAS/version management or reading secret history, use `VaultVersionedKeyValueOperations`:

~~~java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultVersionedKeyValueOperations;
import org.springframework.vault.support.Versioned;

VaultVersionedKeyValueOperations kv =
        vaultOperations.opsForVersionedKeyValue("kv");

Versioned<OrdersSettings> versioned =
        kv.get("apps/orders/settings", OrdersSettings.class);

if (versioned == null) {
    throw new IllegalStateException("Secret version was not found");
}

OrdersSettings settings = versioned.getData();
if (settings == null) {
    throw new IllegalStateException(
        "Version exists without readable data (deleted/destroyed?)");
}

Versioned.Version version = versioned.getVersion();
// Check version per contract; never log secret contents.
~~~

Here `versioned.getData()` can be `null` for deleted or destroyed version states. `versioned.getMetadata()` can supply metadata per Spring Vault's model. For CAS writes, consult the exact `Versioned.create(...)` / `put(...)` API in your version: version metadata and write preconditions must be managed deliberately.

**Never map** `Versioned<OrdersSettings>` down to `OrdersSettings` and discard the version if your app must prevent lost updates. Preserving version metadata and CAS checks is a core part of the contract when moving from KV v1 to KV v2.

## 8. Classifying Nulls: At Least Six Distinct Cases

At the Vault boundary, `null` has multiple origins and meanings.

| Case | Example | How the App Should Handle It |
|---|---|---|
| **No read response** | `kv.get(path) == null` for a nonexistent path | Classify as `SecretNotFound` or approved fallback |
| **Response present, `data == null`** | Envelope lacks a payload | Distinguish metadata-only endpoints from missing required secrets |
| **Map has key with null value** | `{"enabled":null}` | Check whether null violates schema rules |
| **Map lacks key** | `{"apiUrl":"..."}` missing `enabled` | Schema error or explicit app-defined default |
| **Empty list / empty string** | `[]` / `""` | Do not assume “no data”; validate per business rules |
| **Typed mapping constructs object with null field** | `new OrdersSettings(..., null)` when validation is missing | Validate before use |
| **KV version deleted/destroyed** | Version metadata exists, data is unreadable | Handle via KV v2 lifecycle; do not equate with never-created |
| **HTTP 403, timeout, TLS failure** | Vault denies read or is unreachable | This is **not** `null`; handle as a dedicated exception |

**Core rule:** “does not exist” differs from “not authorized to read” and from “unreadable due to outage”. If a catch block turns every exception into `Optional.empty()`, the app can swallow ACL denials or network failures and trigger dangerous fallbacks.

### Java: Distinguishing an Absent Key from an Explicit Null

~~~java
import java.util.Map;

Map<String, Object> payload = response.getRequiredData();

if (!payload.containsKey("enabled")) {
    throw new IllegalStateException("Missing required field: enabled");
}

Object enabledValue = payload.get("enabled");

if (enabledValue == null) {
    throw new IllegalStateException("enabled must not be null");
}

if (!(enabledValue instanceof Boolean enabled)) {
    throw new IllegalStateException("enabled must be JSON boolean");
}

// enabled is true/false and type-checked.
~~~

`Map.get("enabled") == null` cannot tell an absent key apart from an explicit JSON `null`. Use `containsKey` whenever that distinction matters to your contract.

If the contract permits omitting `enabled` with a default (for example, older schema versions lacking the field), document and test that default explicitly. Never replace `null` with `false` automatically if doing so alters access control or security behavior.

## 9. Spring Vault Return Contracts Can Shift Across Versions

When upgrading Spring Vault, read the **target version's Javadoc** rather than relying on memory or compiler warnings.

| API | Key Contract | Upgrade Checkpoint |
|---|---|---|
| `VaultOperations.read(String)` | May return `null` when the path does not exist | Do callers check for null before calling `getData()`? |
| `VaultOperations.read(String, Class<T>)` | May return `VaultResponseSupport<T>` or null | Does the DTO define null contracts for its fields? |
| `VaultKeyValueOperations.get(String)` | May return `VaultResponse` or null | Using the right KV version and logical key? |
| `VaultKeyValueOperations.get(String, Class<T>)` | Typed deserialization, nullable | Are Jackson DTO constructors/records compatible? |
| `VaultVersionedKeyValueOperations.get(...)` | May return `Versioned<T>` or null; data may be absent by version state | Must deleted/destroyed states and metadata be distinguished? |
| `VaultOperations.list(String)` | May return null when path has no entries | Do callers distinguish null from an empty list? |
| `VaultResponseSupport.getData()` | Nullable data in newer docs | Are callers dereferencing it unchecked? |
| `VaultResponseSupport.getRequiredData()` | Throws `IllegalStateException` when data is null | Use only when a secret is mandatory |
| `VaultResponseSupport.hasData()` | Convenience method in newer releases (e.g., 4.1) | Do not copy to older versions where it does not exist |
| `VaultOperations.readRequired(...)` | Helper API in newer lines (e.g., 4.x) | Do not use if code must still build on older versions |

**Important:** `@Nullable` annotations shown in Javadocs can adopt different annotation frameworks across major releases. The Java compiler does not enforce non-nullness on its own; changes in NullAway, Checker Framework, JSpecify, or IDE inspections can start flagging previously ignored call sites.

For a shared SDK supporting multiple major versions, rely on a stable common interface or define an internal adapter. Never introduce new-version methods into a shared source module if a production service still runs an older library.

## 10. Numbers, Booleans, and Timestamps: Never Cast Arbitrarily

Vault JSON contains numbers, strings, Booleans, objects, and arrays. When parsed into `Map<String,Object>`, concrete numeric types depend on the JSON converter and its settings:

- `"maxAttempts": 3` might arrive as `Integer`, `Long`, or another `Number`; never assume it is always `Integer`.
- `"maxAttempts": "3"` is a **string** and requires an explicit compatibility decision before numeric parsing.
- `"enabled": true` is a Boolean; `"enabled": "true"` is a string that can mislead naive code.
- `"created_time": "2026-11-25T08:00:00Z"` is an ISO-8601 timestamp; do not cast straight to `Instant` unless the mapper is configured for it.
- `lease_duration` in the envelope is measured in **seconds** in the JSON API; never treat `3600` as milliseconds.
- Request TTLs may be formatted as strings like `"1h"`, while response TTLs are integer seconds; never apply one parser blindly to both.

### Safe Numeric Mapping When Reading from a Map

~~~java
import java.math.BigDecimal;

Object raw = payload.get("maxAttempts");

if (!(raw instanceof Number number)) {
    throw new IllegalStateException("maxAttempts must be JSON number");
}

// Use BigDecimal to avoid silent rounding of decimals.
// intValueExact throws ArithmeticException if non-integer
// or out of int range.
int attempts;
try {
    attempts = new BigDecimal(number.toString()).intValueExact();
} catch (NumberFormatException | ArithmeticException ex) {
    throw new IllegalStateException(
        "maxAttempts is not an exact integer", ex);
}

if (attempts < 1 || attempts > 10) {
    throw new IllegalStateException("maxAttempts out of range");
}
~~~

Adjust this logic if your data source intentionally permits stringified numbers like `"3"`. Never call `String.valueOf(raw)` indiscriminately and parse it: for `null` it produces `"null"`, hiding missing data, and for decimals unchecked conversion can alter values.

### Parsing Timestamps with the Right Model

To read KV v2 metadata, use `Versioned.Metadata`; when parsing raw strings, use `Instant.parse(...)` after validating ISO-8601 format. Preserve UTC timezone and precision, and never assume Vault timestamps represent the application host's local timezone.

## 11. Writing Data: Serialization Is Also a Contract

For KV v2, `VaultKeyValueOperations.put(path, Object)` accepts an object serialized into the body by Spring Vault's abstraction. Example:

~~~java
VaultKeyValueOperations kv =
        vaultOperations.opsForKeyValue("kv", KeyValueBackend.KV_2);

OrdersSettings desired = new OrdersSettings(
        "https://orders.internal.example.test", 3, true);

kv.put("apps/orders/settings", desired);
~~~

Writing via a clearly typed model and reading back into the same DTO provides a clean round-trip check.

If instead of the KV API you call `VaultOperations.write` directly, Vault KV v2 expects a body shaped as:

~~~json
{
  "data": {
    "apiUrl": "https://orders.internal.example.test",
    "maxAttempts": 3,
    "enabled": true
  }
}
~~~

Example:

~~~java
vaultOperations.write(
    "kv/data/apps/orders/settings",
    java.util.Map.of("data", java.util.Map.of(
        "apiUrl", "https://orders.internal.example.test",
        "maxAttempts", 3,
        "enabled", true)));
~~~

**Never pass the same object to both APIs without checking the envelope.** Passing `{"data": {...}}` into `kv.put(...)` can store a literal business field named `data` or produce an unintended JSON shape because the abstraction already adds the KV v2 wrapper.

### Jackson Considerations During Upgrades

Evaluate:

1. **Field naming:** camelCase, snake_case, `@JsonProperty`, global naming strategies.
2. **Constructors/records:** Does the active Jackson version support your record/creator signatures?
3. **Null serialization:** Do `@JsonInclude` or global inclusion rules omit null fields?
4. **Unknown properties:** Strict or tolerant reader?
5. **Date/time modules:** `Instant`, `Duration`, Java Time module registration, and timezone handling.
6. **Enums:** Should unknown enum values fail or map to a fallback?
7. **Binary data:** `byte[]` is typically Base64-encoded by JSON converters; never assume raw UTF-8 strings.
8. **Property visibility:** Getter/field visibility changes can alter serialized JSON output.
9. **Polymorphic types:** Never enable untrusted default typing for secret payloads without strict origin and subtype controls.
10. **`ObjectMapper` ownership:** Spring Boot's custom `ObjectMapper` may differ from the mapper inside Spring Vault's HTTP converter; test **through the real Vault client**, not just with a unit-test mapper.

Do not substitute `Map<String,Object>` for business DTOs simply for convenience; field-name drift and runtime type errors become hard to control as schemas evolve.

## 12. Distinguishing “Nullable” and “Optional” Contracts

A secret may be absent for multiple reasons, so the application must define explicit behavior:

| Context | Recommended Contract | Rationale |
|---|---|---|
| Required `spring.datasource.password` at startup | **Required**: fail fast if missing | Cannot connect to DB or risk falling back to wrong credentials |
| Non-critical feature flag | **Optional** with an approved default | Allows gradual rollout without breaking startup |
| Workload token | Required and lifecycle-managed by `SessionManager` | Never fall back to a root token |
| Dynamic DB credentials | Required username/password + lease metadata | Never treat an empty password as success |
| Transit ciphertext | Required and matching `vault:vN:...` format | Cannot decrypt invalid payloads |
| PKI certificate/private key | Required per endpoint; verify SAN/validity | Never use a cert missing a key or wrong usage |
| Destroyed KV version | Data may be unreadable; expose explicit state | Never equate with never-existed |

Two common repository patterns:

- `loadRequired()` returns a non-null DTO and **throws a controlled exception** when the secret is absent or invalid.
- `findOptional()` returns `Optional<DTO>` **only** when “not found” is a valid business outcome.

Never write:

~~~java
// Anti-pattern: every Vault error becomes "secret does not exist".
try {
    return Optional.ofNullable(kv.get("apps/orders/settings"));
} catch (Exception ignored) {
    return Optional.empty();
}
~~~

Consequence: a 403, TLS handshake failure, or server outage tricks the app into believing the secret is absent. If the service continues with defaults or broader privileges, that becomes a serious security bug.

With `VaultOperations.readRequired(...)` in supported versions, the API throws `SecretNotFoundException` when a path is absent; however, code that must stay compatible with Spring Vault 3.x should not use methods introduced in 4.x.

## 13. HTTP Status Codes, JSON Errors, and Client Errors Differ

When inspecting an exception, classify the **failing layer** before deciding on fallbacks or retries:

| Symptom | Layer | Interpretation |
|---|---|---|
| `null` from `get(path)` | Read method contract | Path may not exist; check mount, role, and fixtures |
| HTTP 404 from raw endpoint | Vault HTTP/engine | Path/key/version not found; check whether abstraction returns null or throws |
| HTTP 403 `permission denied` | ACL/auth | Not null, and never a reason to bypass policy |
| HTTP 400 with `errors` | Request validation/engine | Invalid payload, body, role, version, or schema |
| Timeout, SSL, connection refused | Transport | Vault may not have received the request; retry boundedly per idempotency |
| Jackson mapping exception | Converter/model | JSON does not match constructor/field types |
| `ClassCastException` | Manual cast in app code | Usually untyped map access, not necessarily a Vault bug |
| `IllegalStateException` from `getRequiredData()` | Required-data contract | Response lacks expected data payload |
| Secret exists but `enabled == null` | Business payload | Missing schema field or explicit JSON null; enforce validation |

A negative test asserting only `assertThrows(Exception.class)` is insufficient: it could pass because Vault is offline rather than because of the schema or ACL condition under test.

**Never infinitely retry KV writes, PKI certificate issuance, or dynamic database credential creation.** The first request may have succeeded on Vault while the response was lost, causing repeated side effects. A deserialization error after a POST also does not guarantee the request had no effect.

### Distinction When Using Spring Cloud Vault

Spring Cloud Vault can load keys into property sources during Config Data resolution. When values flow through Spring Boot binding (`@ConfigurationProperties`), errors can shift from Jackson mapping errors to **conversion/binding exceptions**. Test separately:

- Runtime `VaultTemplate` / `VaultKeyValueOperations` calls.
- Startup `spring.config.import=vault://` configuration.
- Property precedence and binding failures when the same key appears across multiple sources.

Do not assume that deserializing a DTO at runtime proves `@ConfigurationProperties` binds the same types and semantics.

## 14. Auditing Data Models Per Secrets Engine

A single `VaultResponse<Map<String,Object>>` is rarely ideal across all endpoints:

| Engine / Endpoint | Key Data / Types | Post-Upgrade Risk |
|---|---|---|
| KV v1 | `data` is the business map | Keys changing types, missing fields |
| KV v2 | `data.data` + `data.metadata` (raw); `Versioned<T>` (typed) | Wrong nesting level, dropped version/CAS, deleted states |
| Transit encrypt/decrypt | Base64 plaintext (HTTP API), `vault:vN:...` ciphertext | Confusing `byte[]` with text, default charset issues, lost context |
| PKI issue/sign | PEM certificate, private key, serial, lease info | Unverified CA chain, SAN, validity; private key leaks |
| Database dynamic creds | `username`, `password`, lease ID, duration, renewable | Null password, wrong lease-seconds unit, broken renewal |
| Kubernetes/AppRole login | `auth.client_token` / auth metadata | Reading `data.client_token` by mistake, logged tokens |
| System API ACL policies | `data.policy` / endpoint-specific fields | Mixing legacy `sys/policy` and `sys/policies/acl` |
| Token/lease APIs | TTL metadata, policies, flags | Nullability, seconds vs. other units, booleans |

### Transit: Binary Nature

When using the raw Transit HTTP API, input `plaintext` must be Base64-encoded. Spring Vault offers `Plaintext`, `Ciphertext`, and `VaultTransitOperations` for safer binary handling. Never call `new String(bytes)` with the default charset or serialize `byte[]` on unchecked assumptions; whenever converting to/from `String`, specify `StandardCharsets.UTF_8` explicitly.

### PKI: Metadata vs. Secrets

Spring Vault provides `VaultPkiOperations` and specialized `CertificateBundle`/response models. When upgrading to typed certificate models, do not write code that only checks “response contains a certificate string”; verify the private key (when returned by issue), SANs, issuer, `NotAfter`, and trust chain. Never log full certificate response objects since they can include the private key.

### Database Credentials: Data Bound to a Lease

A valid username and password alone are not enough: you need the lease ID, duration, and renewability to schedule credential rotation. Mapping `VaultResponse` to a DTO with just two strings strips lease metadata and breaks lifecycle management. The JDBC pool must rotate credentials safely rather than assuming JSON parsing alone updates active connections.

## 15. Review Workflow When Upgrading Libraries

A repeatable workflow instead of “bump dependency and hope for a green build”:

~~~mermaid
flowchart TD
    A["Lock baseline: Vault / Spring Vault / Jackson / JDK"] --> B["Inventory active APIs and DTOs"]
    B --> C["Read Javadocs, migration notes, nullability"]
    C --> D["Compare JSON envelopes and field types"]
    D --> E["Run unit contract tests: JSON fixtures"]
    E --> F["Run integration tests against real Vault"]
    F --> G{"Missing, null, error, and version cases pass?"}
    G -->|No| H["Fix adapter/DTO + migration tests"]
    H --> E
    G -->|Yes| I["Canary deploy with safe metrics/logging"]
    I --> J["Roll back per runbook if regressions appear"]
~~~

### Step 1 — Inventory Called APIs

Locate all usages of `VaultOperations.read/write/list`, `opsForKeyValue`, `opsForVersionedKeyValue`, `opsForTransit`, `opsForPki`, and `VaultResponse`. Pay special attention to:

- `Map<String,Object>` with direct `(String)` / `(Map)` / `(Long)` casts.
- `response.getData().get(...)` without null checks.
- Custom hand-written JSON envelope parsing.
- Broad `catch (Exception) { ... }` fallbacks.
- Entities/DTOs bound via `@ConfigurationProperties` from Vault imports.
- DTOs exposing secrets in `toString()`, `equals`, loggers, or exception messages.

### Step 2 — Pin Versions and Differences

Build a table:

| Item | Current Version | Target Version | What Must Be Proven |
|---|---|---|---|
| Vault server | Fill actual | Fill actual | API responses/statuses unchanged outside approved scope |
| Spring Vault | Fill actual | Fill actual | Methods/annotations/models remain compatible |
| Spring Boot / Spring Cloud Vault | Fill actual | Fill actual | Config Data / property binding compatible |
| Jackson | Fill actual | Fill actual | Records, timestamps, unknown fields, null behavior stable |
| JDK | Fill actual | Fill actual | Reflection/records/module serialization intact |
| Auth method | Fill actual | Fill actual | Workload tokens retain expected policies and TTL |
| KV mounts/engines | v1/v2 per mount | Post-upgrade mount | JSON shape and path semantics accurate |

Do not fill in version numbers without checking your project's dependency tree/BOM. Examples in this lesson illustrate **API contracts described in official documentation**, not a compatibility matrix covering every version combination.

### Step 3 — Compare Data Across States

Mandatory test cases:

- Complete valid object.
- Object with an unused new field.
- Missing optional field.
- Missing required field.
- Required field set to explicit JSON `null`.
- Wrong field type: number as string, Boolean as string.
- Boundary values: out-of-range numbers, empty strings, TTL of 0.
- 404 / missing secret and deleted/destroyed KV v2 versions.
- 403 / invalid token and transport failures.
- Secrets with new versions, CAS writes, and reading older versions in KV v2.
- Transit binary encryption and PKI certificates if used by the app.

### Step 4 — Read Back Output and Measure Impact

After writing secrets or switching converters, verify the raw JSON in a test Vault rather than only round-tripping through the same mock mapper. Sometimes both write and read paths in a unit test share the same buggy logic and pass, while another production workload fails to read the secret.

## 16. Unit Contract Tests for JSON Schemas

The tests below exercise Jackson with the `OrdersSettings` DTO above. They verify the **DTO** contract, not end-to-end communication through a real Vault HTTP client.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class OrdersSettingsJsonContractTest {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void acceptsKnownFieldsAndIgnoresApprovedNewField() throws Exception {
        String json = """
            {
              "apiUrl": "https://orders.internal.example.test",
              "maxAttempts": 3,
              "enabled": true,
              "newServerField": "metadata-only"
            }
            """;

        OrdersSettings settings =
                mapper.readValue(json, OrdersSettings.class);

        assertEquals(3, settings.maxAttempts());
        assertTrue(settings.enabled());
    }

    @Test
    void rejectsMissingRequiredBoolean() {
        String json = """
            {
              "apiUrl": "https://orders.internal.example.test",
              "maxAttempts": 3
            }
            """;

        assertThrows(JsonProcessingException.class,
                () -> mapper.readValue(json, OrdersSettings.class));
    }

    @Test
    void rejectsExplicitNullBoolean() {
        String json = """
            {
              "apiUrl": "https://orders.internal.example.test",
              "maxAttempts": 3,
              "enabled": null
            }
            """;

        assertThrows(JsonProcessingException.class,
                () -> mapper.readValue(json, OrdersSettings.class));
    }

    @Test
    void rejectsInvalidAttemptCount() {
        String json = """
            {
              "apiUrl": "https://orders.internal.example.test",
              "maxAttempts": 0,
              "enabled": true
            }
            """;

        assertThrows(JsonProcessingException.class,
                () -> mapper.readValue(json, OrdersSettings.class));
    }
}
~~~

These cases test record constructor and Jackson behavior on your active version. When upgrading Jackson, re-run them to confirm exception classes and creator behavior match expectations. Never assert on or log raw exception message text that might include source JSON or secret fields.

**Note on strict typing:** Under some configurations, Jackson may **coerce** `"3"` into `Integer 3` or `"true"` into Boolean by default. If your contract must strictly reject mismatched JSON types, **configure mapper coercion rules explicitly or validate at the `JsonNode` layer** and test it. Do not assume DTO field types alone reject string inputs.

## 17. Integration Tests Against Real Vault

Start a test Vault instance (e.g., a dev container via Testcontainers) with a KV v2 mount `kv-it`, fixtures, and a workload token holding `read`. The next test proves the typed KV overload unwraps `data.data` accurately:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponseSupport;

@SpringBootTest
class VaultDataContractIT {

    @Autowired
    VaultOperations vault;

    @Test
    void typedKvV2ReadUsesBusinessPayload() {
        // Fixture provisions apps/orders/settings in mount kv-it.
        VaultKeyValueOperations kv =
            vault.opsForKeyValue("kv-it", KeyValueBackend.KV_2);

        VaultResponseSupport<OrdersSettings> response =
            kv.get("apps/orders/settings", OrdersSettings.class);

        assertNotNull(response);
        OrdersSettings data = response.getData();
        assertNotNull(data);
        assertEquals("https://orders.internal.example.test", data.apiUrl());
        assertEquals(3, data.maxAttempts());
        assertTrue(data.enabled());
    }

    @Test
    void missingPathIsNotAnEmptySettingsObject() {
        VaultKeyValueOperations kv =
            vault.opsForKeyValue("kv-it", KeyValueBackend.KV_2);

        VaultResponseSupport<OrdersSettings> result =
            kv.get("apps/orders/not-created", OrdersSettings.class);

        assertNull(result);
    }
}
~~~

**Prerequisites:** `@SpringBootTest` must target the test Vault (never production) using a workload token, and the fixture must create the mount/secret with matching payload before the context reads it. Run a separate 403 test with an unprivileged token and verify exception types/HTTP statuses; testing a missing key does not replace authorization testing.

A solid regression suite also verifies:

| Test ID | Fixture | Pass Evidence |
|---|---|---|
| K01 | KV v1 + valid secret | Typed `get` returns expected DTO |
| K02 | KV v2 + valid secret | Typed `get` unwraps envelope cleanly; version metadata does not pollute DTO |
| K03 | KV v2 older and newer versions | `Versioned<T>` returns accurate version; CAS is respected |
| K04 | Never-created key | Read returns null or dedicated not-found per chosen API |
| K05 | Soft-deleted/destroyed key | Handled per KV v2 lifecycle without serving stale data |
| K06 | Token without `read` | Vault denies request; never mapped to empty/null |
| K07 | Non-sensitive new field | Tolerant DTO parses and validates required fields |
| K08 | Missing/JSON-null required field | Validation fails cleanly |
| K09 | Wrong number/boolean type | Fails or coerces per approved policy |
| K10 | Write typed DTO, read via raw API | JSON shape matches `data.data` without double-wrapping |
| K11 | Transit binary round-trip | Byte arrays suffer no encoding loss |
| K12 | PKI/DB response | Preserves certificate/lease metadata; private key/password never logged |

For tests handling secrets, log only test type, test ID, outcome, Vault `request_id` when returned, and duration; never log full DTOs or response bodies.

## 18. Structuring Adapters to Reduce Upgrade Risk

Instead of letting every service call Vault and inspect maps directly, isolate that logic inside an adapter:

~~~mermaid
flowchart TD
    A["Business service"] --> B["OrdersSettingsPort: loadRequired"]
    B --> C["SpringVaultOrdersSettingsAdapter"]
    C --> D["VaultKeyValueOperations KV_2"]
    D --> E["Vault HTTP API"]
    C --> F["Validate OrdersSettings / map errors"]
    G["DTO contract tests"] --> F
    H["Vault Testcontainers IT"] --> C
    I["Migration/compatibility test"] --> D
~~~

The adapter should provide:

- **Strongly typed output:** return `OrdersSettings`, not a generic `Map`.
- **Constrained input:** controlled logical keys, never arbitrary Vault paths from external HTTP requests.
- **Null/error policy:** distinguish permissible absent secrets from failures; never swallow 403.
- **Boundary validation:** enforce required/optional fields, ranges, and formats.
- **Safe logging:** log only operations, path templates, statuses, and request IDs; never secrets.
- **Schema version policy:** for breaking changes, use versioned keys/fields or an approved migrator.
- **Dual testing:** JSON unit contract tests + real Vault integration tests.
- **Forward-friendly compatibility:** avoid relying on helpers available only in a new major version if an older major must still be supported.

**Do not freeze implementation details into the application API.** Business services should not know about `VaultResponseSupport#getData()` or `Versioned#getMetadata()`; they only need validated data or a stable business error.

## 19. Post-Upgrade Observability and Troubleshooting

| Symptom | Suspect | What to Check |
|---|---|---|
| NPE after Spring Vault upgrade | Read/data APIs now explicitly checked for null; caller lacks guard | Javadoc, nullable annotations, sanitized stack trace |
| `ClassCastException` on numbers | Map from JSON holds a `Number` rather than expected `String`/`Long` | Check schema/JSON fixture; accept `Number` and validate |
| DTO parse fails after adding field | Strict unknown-field setting | Decide tolerant vs. strict explicitly and add migration tests |
| DTO parses cleanly but field is null | Missing field, JSON null, or record constructor lacks validation | Test required-field schema rules |
| KV v2 read returns map containing `data` | Used raw `VaultOperations.read` and unwrapped incorrectly | Switch to `KV_2` or read at the right raw nesting level |
| Version metadata lost | Switched from Versioned API to generic KV `get` | Use `VaultVersionedKeyValueOperations` if CAS is required |
| 403 reported as missing secret | Catch-all exception → `Optional.empty` | Separate HTTP/auth errors from absent secrets |
| Missing secret goes undetected | Unapproved business default applied | Fail fast or enforce explicit optional contract |
| Lease renewal fails after upgrade | Lease metadata dropped from DTO; wrong duration unit | Check `lease_id` / `lease_duration` and renewal events |
| Transit decrypt breaks on UTF-8 data | Binary converted to `String` via default charset | Use `Plaintext` / `Ciphertext` and explicit charsets |
| PKI certificate unusable | DTO dropped SAN/issuer/validity, or role/issuer changed | Parse X.509 and check chain and EKU |
| Unit tests pass yet production fails | Mocks did not replicate Vault envelopes, ACLs, or real Jackson | Run Vault integration tests with target versions |

### Suggested Logging and Metrics

- Count `vault_read_contract_failures_total` by bounded labels: `engine`, `schema`, `reason`.
- Measure `vault_client_request_duration_seconds` and outcome to separate network errors from mapping errors.
- Include Vault's `request_id` in investigation logs when present, never in metric labels.
- Never log raw JSON, tokens, database passwords, PKI private keys, Transit plaintext/ciphertext, or full DTOs.
- When fixture tests fail, report endpoint template, engine, test environment, and error type—**never print secret values**.

Making a field non-null in code does not mean existing production data already satisfies the contract. Before rollout, audit/migrate existing keys (via controlled safe procedures) and use canary deployments to catch issues early.

## 20. Practice Exercises

### Exercise A — Fix a Double-Unwrapping KV v2 Reader

Given:

~~~java
VaultResponse response = vault.opsForKeyValue(
    "kv", KeyValueBackend.KV_2)
    .get("apps/orders/settings");

Map<?, ?> nested = (Map<?, ?>) response.getData().get("data");
String url = (String) nested.get("apiUrl");
~~~

Task: explain why this snippet can throw `null`/`ClassCastException` even for a valid secret; fix it to use `response.getRequiredData().get("apiUrl")` with type checking, or `get(path, OrdersSettings.class)` with validation.

**Pass criteria:** returns accurate `OrdersSettings` from KV v2 without unsafe raw casts, and fails cleanly when the path or field is absent.

### Exercise B — Add Explicit Null Contracts

Create four JSON payloads: all fields present, missing `enabled`, `enabled=null`, and `maxAttempts="3"`. Pick a strict/tolerant policy and write matching JUnit assertions. Use a DTO with constructor validation and prove coercion is explicitly controlled in the real mapper.

**Pass criteria:** no required field silently accepts null or out-of-policy mismatched types.

### Exercise C — Test KV v1 → KV v2

Start a Vault test container, create two mounts `kv1` and `kv2` with equivalent data, and compare raw HTTP JSON, `VaultKeyValueOperations`, and `VaultVersionedKeyValueOperations`. Verify the `data/` path, metadata, and at least one older version.

**Pass criteria:** the business layer receives identical DTOs for the same schema while the adapter preserves version metadata when needed.

### Exercise D — Regression for Transit, PKI, or Database

Pick one engine used by your application. Write tests for valid payloads, invalid payloads, and missing data, ensuring secrets never appear in logs. If choosing database, verify lease duration in seconds and credential rotation; if PKI, verify X.509 SAN, serial, and validity; if Transit, verify binary round-trips and Base64.

**Pass criteria:** verifies values, data types, metadata, and error semantics.

## 21. Self-Check Questions

1. Why does a KV v2 response contain `data.data` in raw HTTP while `kv.get(...)` returns the unwrapped payload?
2. Do `response == null`, `response.getData() == null`, and `response.getData().get("enabled") == null` always mean the same thing?
3. Why does casting a JSON map to `Map<String,String>` not protect against `ClassCastException` on numeric fields?
4. When you need CAS writes or reading older versions, should you use `VaultKeyValueOperations` or `VaultVersionedKeyValueOperations`?
5. How does `getRequiredData()` differ from `getData()` when data is null?
6. Why can adding a new field break DTO deserialization even when the HTTP status is 200?
7. Should a 403 error ever be converted into `Optional.empty()` so the application falls back to a default secret?
8. When JSON contains `3600` in `lease_duration`, is the unit seconds or milliseconds?
9. If unit tests pass using the same `ObjectMapper` for both writing and reading, why is a Vault integration test still required?
10. How do you prevent credential values and private keys from appearing in logs when a validator raises an error?

## 22. Summary

During **upgrades and compatibility checks** in **SPRING_VAULT**, treat serialization, nullability, and data models as **versioned contracts**. Vault APIs define the JSON envelope; Spring Vault provides `VaultResponse`, `VaultResponseSupport<T>`, KV abstractions, and `Versioned<T>`; the application owns mapping and validation into business DTOs.

The most important rules are **never double-unwrapping KV v2 when using the `KV_2` abstraction**, never casting `Map` values without checks, separating missing/explicit null from HTTP 403 and transport failures, preserving version/lease metadata when needed, and testing Jackson behavior on the real target version. For Transit, PKI, and dynamic credentials, also verify binary handling, X.509 fields, and lease lifecycles.

An upgrade is truly verified only when **JSON contract tests**, **Vault integration tests**, null/error edge cases, and post-rollout monitoring confirm the expected behavior; “the build succeeded” is not enough.

### References

- [Spring Vault — Vault Secrets Engines (KV v1/v2, Transit, PKI)](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [Spring Vault — VaultOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html)
- [Spring Vault — VaultKeyValueOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultKeyValueOperations.html)
- [Spring Vault — VaultVersionedKeyValueOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultVersionedKeyValueOperations.html)
- [Spring Vault — VaultResponse API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultResponse.html)
- [Spring Vault — VaultResponseSupport API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultResponseSupport.html)
- [Spring Vault — Versioned API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/Versioned.html)
- [HashiCorp Vault — KV v2 HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2)
- [HashiCorp Vault — KV v2 Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2)
