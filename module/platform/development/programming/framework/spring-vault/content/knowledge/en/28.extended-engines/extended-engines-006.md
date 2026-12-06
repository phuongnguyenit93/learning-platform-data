# Mapping Engine-Specific Responses

Java applications using **Spring Vault** often access multiple HashiCorp Vault secrets engines: KV for reading configuration, Database for short-lived accounts, Transit for encryption, PKI for issuing certificates, and occasionally extended engines/plugins such as AWS, SSH, or a custom-built engine. All of them go through the Vault HTTP API, yet **the data inside the response does not share a single unified schema**.

This lesson belongs to the **Extended Engines** chapter of the `SPRING_VAULT` module. Its goal is to show **which parts of a response to map**, when to use `VaultTemplate`/`VaultOperations` with `VaultResponse` or `VaultResponseSupport<T>`, when to use specialized interfaces like `VaultVersionedKeyValueOperations`, `VaultTransitOperations`, and `VaultPkiOperations`, and how to preserve operationally meaningful attributes such as versions, leases, TTLs, and certificate metadata.

> **Principle:** Choose your adapter based on the **specific engine and endpoint**. A `data` field from KV v2, a `data` field from Transit, and a `data` field from Database differ in both structure and lifecycle. Never lump everything into a single DTO containing `username`, `ciphertext`, and `certificate` while accepting all fields as `null`.

## 1. Two Structural Layers in a Vault Response

Most successful Vault HTTP API responses carry outer envelope fields such as `request_id`, `lease_id`, `renewable`, `lease_duration`, `data`, `auth`, `warnings`, or `wrap_info`. However, **not every endpoint returns all fields**, and some endpoints return HTTP 204 or a different data object.

Generic response example:

```json
{
  "request_id": "example-request-id",
  "lease_id": "database/creds/readonly/example-lease",
  "renewable": true,
  "lease_duration": 3600,
  "data": {
    "username": "v-example",
    "password": "<redacted>"
  },
  "warnings": null,
  "auth": null
}
```

This is an **illustrative example**. Never log actual `password` values when inspecting a similar response.

In Spring Vault:

| Component | Contains | Typical API |
|---|---|---|
| `VaultResponse` | Envelope and `data` as `Map<String, Object>` | `vault.read(path)` or `vault.write(path, body)` |
| `VaultResponseSupport<T>` | Envelope and `data` mapped to `T` | `vault.read(path, T.class)` or `opsForKeyValue(...).get(path, T.class)` |
| `Versioned<T>` | `T` along with **KV v2-specific version/metadata** | `opsForVersionedKeyValue(mount).get(path, T.class)` |
| `Ciphertext` / `Plaintext` | Specialized types for Transit encryption/decryption | `opsForTransit(mount).encrypt/decrypt(...)` |
| `VaultCertificateResponse` | Envelope and `CertificateBundle` when PKI issues a cert | `opsForPki(mount).issueCertificate(...)` |

`VaultResponseSupport<T>` **only provides strong typing for the `data` value**. It does not magically turn a PKI response into database credentials or guarantee that all fields inside `data` satisfy business rules.

At the same time, distinguish between:

- `data` is the payload that may contain secrets; **its type and meaning depend on the engine**.
- `auth` holds login details in **authentication** responses and may contain the Vault client token; never assume tokens always reside in `data.token`.
- `lease_id` and `lease_duration` in the **envelope** describe the secret's lease when issued by a leased engine; they are **not** the TTL of the Vault client token in `auth`.
- `wrap_info` appears when a response is response-wrapped, not as an unwrapped payload for domain parsers to consume directly.

## 2. Quick Overview of Differences Across Engines

| Representative Engine/Endpoint | Location of Business Data in JSON | Important Additional Metadata | Spring Vault Mapping Approach |
|---|---|---|---|
| KV v1 `GET /v1/legacy/apps/orders` | `data.endpoint`, `data.timeoutSeconds` | Usually no version | `VaultKeyValueOperations`, `VaultResponseSupport<AppSettings>` |
| KV v2 `GET /v1/secret/data/apps/orders` | `data.data.endpoint`; metadata at `data.metadata` | `version`, `deletion_time`, `destroyed` | `VaultVersionedKeyValueOperations` → `Versioned<AppSettings>` |
| Transit `POST /v1/transit/encrypt/customer-pii` | `data.ciphertext` | Prefix `vault:vN:...`; key version | `VaultTransitOperations` → `Ciphertext` |
| Transit `POST /v1/transit/decrypt/customer-pii` | `data.plaintext` (Base64) | Decrypt permission and context if used | `VaultTransitOperations` → `Plaintext` |
| PKI `POST /v1/pki/issue/service` | `data.certificate`, `data.private_key`, `data.serial_number` | CA chain, X.509 validity, key info | `VaultPkiOperations` → `VaultCertificateResponse`/`CertificateBundle` |
| Database `GET /v1/database/creds/readonly` | `data.username`, `data.password` | `lease_id`, `lease_duration`, `renewable` | `VaultResponseSupport<DatabaseLogin>` + lease |
| AWS or extended plugin | Fields depend on role/engine, e.g., access key or token | Expiration/revocation behavior depends on engine | **Endpoint-specific** DTO/adapter; start with typed read or raw response |

The paths above are examples using hypothetical mounts `legacy/`, `secret/`, `transit/`, `pki/`, and `database/`. Actual mounts are configured on the Vault server; **never hardcode mount names in business parsers if deployment environments configure them differently**.

## 3. Why a Single Generic DTO Corrupts Data Semantics

Suppose you write a shared parser:

```java
// ANTI-PATTERN: trying to reuse a single type across all secrets engines.
record AnyVaultData(
    String username,
    String password,
    String ciphertext,
    String certificate,
    Integer version
) {}
```

It does not tell you whether `version` belongs to KV v2 or Transit, whether a `lease_id` is present, and ignores the sensitivity of `password`/private keys. For KV v2, there is also a nested `data` layer. As a result, a mapper can silently return every field as `null` while the application thinks the request succeeded.

A better way to organize code is to **separate DTOs by domain meaning**:

```text
Spring Vault APIs
    │
    ├── KV adapter ──────────> AppSettings + KvVersion
    ├── Database adapter ────> LeasedDatabaseLogin
    ├── Transit adapter ─────> OpaqueCiphertext
    ├── PKI adapter ─────────> IssuedCertificate
    └── Custom-engine adapter -> CustomEngineResult
                                  │
                                  ▼
                         Business services
```

Each adapter owns three responsibilities: **selecting the right endpoint**, **parsing the right structure**, and **validating mandatory invariants**. Business services receive validated types instead of an untyped `Map<String, Object>`.

A possible package layout:

```text
com.example.vault
  kv/KvSettingsAdapter.java
  database/DatabaseCredentialAdapter.java
  transit/TransitCryptoAdapter.java
  pki/CertificateIssueAdapter.java
  custom/CustomEngineAdapter.java
```

The code examples below are **standalone** illustrations assuming Spring Vault already has a workload-authenticated `VaultOperations` bean and provisioned mounts/keys/roles.

## 4. KV v1 and KV v2: Same Data, Different Wrapping Layers

### 4.1. KV v1 Has `data` Directly

Example KV v1 engine mounted at `legacy/`, key `apps/orders`:

```json
{
  "data": {
    "endpoint": "https://internal.example",
    "timeoutSeconds": 10
  }
}
```

With KV v1, `VaultKeyValueOperations` maps the payload into a Java POJO:

```java
import java.util.Objects;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponseSupport;

// Illustrative DTO; field names match keys in the KV payload.
record AppSettings(String endpoint, int timeoutSeconds) {}

class KvV1SettingsAdapter {
    private final VaultKeyValueOperations kv;

    KvV1SettingsAdapter(VaultOperations vault) {
        kv = vault.opsForKeyValue("legacy", KeyValueBackend.KV_1);
    }

    AppSettings read() {
        VaultResponseSupport<AppSettings> response =
            Objects.requireNonNull(
                kv.get("apps/orders", AppSettings.class),
                "KV v1 key is absent"
            );
        return Objects.requireNonNull(
            response.getData(), "KV v1 payload is absent"
        );
    }
}
```

In this API, the path `apps/orders` is **relative** to the `legacy` mount. Do not pass `legacy/apps/orders` a second time into `get(...)`.

### 4.2. KV v2 Has `data.data` and `data.metadata`

KV v2 uses a different JSON structure:

```json
{
  "data": {
    "data": {
      "endpoint": "https://internal.example",
      "timeoutSeconds": 10
    },
    "metadata": {
      "version": 7,
      "created_time": "2026-01-01T00:00:00Z",
      "deletion_time": "",
      "destroyed": false
    }
  }
}
```

You cannot arbitrarily feed this JSON into the KV v1 DTO because `endpoint` moved down to `data.data.endpoint`. Spring Vault provides the versioned API:

```java
import java.util.Objects;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultVersionedKeyValueOperations;
import org.springframework.vault.support.Versioned;

record VersionedAppSettings(AppSettings settings, int version) {}

class KvV2SettingsAdapter {
    private final VaultVersionedKeyValueOperations kv;

    KvV2SettingsAdapter(VaultOperations vault) {
        kv = vault.opsForVersionedKeyValue("secret");
    }

    VersionedAppSettings read() {
        Versioned<AppSettings> result = Objects.requireNonNull(
            kv.get("apps/orders", AppSettings.class),
            "KV v2 key or requested version is absent"
        );
        AppSettings settings = Objects.requireNonNull(
            result.getData(),
            "KV v2 version exists but has no readable payload"
        );
        return new VersionedAppSettings(
            settings,
            result.getVersion().getVersion()
        );
    }
}
```

Here `Versioned<AppSettings>` holds the unwrapped KV v2 data alongside its version. `result.getData()` can lack data if the version was soft-deleted or destroyed, so never skip `null` or version-state checks.

**If intentionally using the generic `VaultTemplate.read(...)` API**, you must unwrap the nested data yourself:

```java
import java.util.Map;
import org.springframework.vault.support.VaultResponse;

VaultResponse response = vault.read("secret/data/apps/orders");
if (response == null || response.getData() == null) {
    throw new IllegalStateException("KV v2 secret not available");
}
Object nested = response.getData().get("data");
if (!(nested instanceof Map<?, ?> values)) {
    throw new IllegalStateException("Unexpected KV v2 payload");
}
Object endpoint = values.get("endpoint");  // Type checking required.
```

The raw pattern is useful when exploring an API, but it introduces more manual checks and makes it easier to mishandle metadata. When an engine already has specialized operations, prefer them.

## 5. Transit: Data Wrapped as Cryptographic Types

A Transit encrypt response typically looks like:

```json
{
  "data": {
    "ciphertext": "vault:v3:<illustrative-ciphertext>",
    "key_version": 3
  }
}
```

The key point is that `ciphertext` contains an **opaque string** prefixed with the key version. `key_version` refers to the **Transit key version**, not a KV version. A decrypt response contains `data.plaintext` in Base64; it is not immediately a raw UTF-8 plaintext string ready for direct consumption.

With Spring Vault, use the typed API:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTransitOperations;
import org.springframework.vault.support.Ciphertext;
import org.springframework.vault.support.Plaintext;

class TransitCryptoAdapter {
    private final VaultTransitOperations transit;

    TransitCryptoAdapter(VaultOperations vault) {
        transit = vault.opsForTransit("transit");
    }

    String encrypt(String secret) {
        Ciphertext encrypted = transit.encrypt(
            "customer-pii",
            Plaintext.of(secret, StandardCharsets.UTF_8)
        );
        // Store the vault:vN:... string intact; never parse or strip the prefix.
        return encrypted.getCiphertext();
    }

    String decrypt(String storedCiphertext) {
        Plaintext value = transit.decrypt(
            "customer-pii",
            Ciphertext.of(storedCiphertext)
        );
        return value.asString(StandardCharsets.UTF_8);
    }
}
```

Never log the `secret` input or `decrypt` output. If the data is binary, use `Plaintext.of(byte[])` and retrieve bytes instead of forcing it to `String`. When using derived keys/context, the context must be passed via the Transit API; do not drop it when migrating from raw responses to typed operations.

**Authorization is also part of the adapter contract:** an encrypt-only workload holds `update` on `transit/encrypt/customer-pii`; a workload authorized to decrypt needs `update` on `transit/decrypt/customer-pii`. A mapper must never assume that holding `ciphertext` implies permission to decrypt.

## 6. Database: Credential Data Accompanied by a Lease

After an operator configures the Database secrets engine and the `readonly` role, the application calls `GET /v1/database/creds/readonly`. A sample response with the **password redacted**:

```json
{
  "lease_id": "database/creds/readonly/example-lease",
  "lease_duration": 3600,
  "renewable": true,
  "data": {
    "username": "v-readonly-example",
    "password": "<redacted>"
  }
}
```

`username` and `password` live inside `data`, whereas `lease_id` and TTL sit **outside**. If you only parse `data` into `DatabaseLogin` and discard the envelope, the application loses the ability to track the credential's lifetime.

DTO and adapter example:

```java
import java.time.Duration;
import java.util.Objects;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponseSupport;

record DatabaseLogin(String username, String password) {
    // Auto-generated record toString() would expose the password in logs.
    @Override
    public String toString() {
        return "DatabaseLogin[REDACTED]";
    }
}

record LeasedDatabaseLogin(
    DatabaseLogin credentials,
    String leaseId,
    Duration ttl,
    boolean renewable
) {
    @Override
    public String toString() {
        return "LeasedDatabaseLogin[REDACTED]";
    }
}

class DatabaseCredentialAdapter {
    private final VaultOperations vault;

    DatabaseCredentialAdapter(VaultOperations vault) {
        this.vault = vault;
    }

    LeasedDatabaseLogin request() {
        VaultResponseSupport<DatabaseLogin> response =
            Objects.requireNonNull(
                vault.read("database/creds/readonly", DatabaseLogin.class),
                "Database credential response is absent"
            );

        DatabaseLogin login = Objects.requireNonNull(
            response.getData(), "Database credential data is absent"
        );
        if (login.username() == null || login.username().isBlank()
                || login.password() == null || login.password().isBlank()) {
            throw new IllegalStateException("Incomplete database credentials");
        }

        String leaseId = response.getLeaseId();
        long seconds = response.getLeaseDuration();
        if (leaseId == null || leaseId.isBlank() || seconds <= 0) {
            throw new IllegalStateException("Missing dynamic credential lease");
        }

        return new LeasedDatabaseLogin(
            login, leaseId, Duration.ofSeconds(seconds), response.isRenewable()
        );
    }
}
```

**Scope note:** this example applies to **dynamic database credentials** roles that return a lease. A **static credentials** role has a different lifecycle and metadata shape; do not enforce a mandatory `lease_id` rule across all `database/*` endpoints.

The application needs a strategy for lease management, renew/revoke per token permissions, and connection pool reconnection. **Never assume database connections stay valid forever simply because the credential was mapped into a POJO.** Never place credential DTOs into API JSON responses, metric labels, tracing spans, or unprotected caches.

## 7. PKI: CertificateBundle and Data with Its Own Lifecycle

PKI returns yet another structure: for `pki/issue/<role>`, the payload may contain `certificate`, `issuing_ca`, `ca_chain`, `serial_number`, `private_key`, `private_key_type`, and `expiration`.

Abbreviated example:

```json
{
  "data": {
    "certificate": "-----BEGIN CERTIFICATE-----...",
    "issuing_ca": "-----BEGIN CERTIFICATE-----...",
    "private_key": "-----BEGIN PRIVATE KEY-----...",
    "private_key_type": "rsa",
    "serial_number": "12:34:56",
    "expiration": 1770000000
  }
}
```

You cannot reuse `DatabaseLogin` for this response. With Spring Vault's dedicated PKI API, request a certificate by role:

```java
import java.util.Objects;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultPkiOperations;
import org.springframework.vault.support.CertificateBundle;
import org.springframework.vault.support.VaultCertificateRequest;
import org.springframework.vault.support.VaultCertificateResponse;

class PkiCertificateAdapter {
    private final VaultPkiOperations pki;

    PkiCertificateAdapter(VaultOperations vault) {
        pki = vault.opsForPki("pki");
    }

    CertificateBundle issue(String serverDns) {
        // The server role is pre-created by operators with policy and domain restrictions.
        VaultCertificateRequest request =
            VaultCertificateRequest.create(serverDns);

        VaultCertificateResponse response =
            pki.issueCertificate("server", request);

        CertificateBundle bundle = Objects.requireNonNull(
            response.getData(), "PKI did not issue a certificate bundle"
        );
        if (bundle.getCertificate() == null || bundle.getSerialNumber() == null) {
            throw new IllegalStateException("Incomplete issued certificate");
        }
        return bundle;
    }
}
```

`CertificateBundle` lets the application access `getCertificate()`, `getIssuingCaCertificate()`, `getSerialNumber()`, and `getPrivateKey()` when the `issue` API actually generates a private key. **Private keys are secrets**: never write them to logs or return them through admin endpoints. Storing them in a keystore requires proper passwords, file permissions, and rotation procedures.

Never rely on a generic TTL assumption to determine certificate validity. For X.509, inspect the certificate's **actual `notBefore/notAfter`**, serial number, and certificate chain. If the flow uses `sign` with a CSR, the private key is normally **generated and kept on the client side**, so the signed certificate DTO has no reason to require a private key. Mapping `issue` and `sign` must match each endpoint's exact response.

## 8. For Engines Without Dedicated Spring Vault Operations

Spring Vault cannot provide a dedicated class for every Vault engine/plugin. For **GET** APIs returning `data`, you can use `VaultOperations.read(path, Class<T>)`; for endpoints requiring a body/POST, use `vault.write(path, body)` or an appropriate session-aware HTTP client with a dedicated parser.

Suppose an **illustrative engine** mounted at `custom/` has a GET endpoint `custom/items/order-123` returning:

```json
{
  "data": {
    "item_id": "order-123",
    "state": "READY",
    "expires_at": "2026-12-31T00:00:00Z"
  }
}
```

This is a **hypothetical schema for learning how to map responses**, not a built-in Vault engine. When working with a real plugin, use that plugin's published schema and test against that version.

You can map directly using JSON properties:

```java
import java.time.Instant;
import java.util.Objects;
import com.fasterxml.jackson.annotation.JsonProperty;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponseSupport;

record CustomItemPayload(
    @JsonProperty("item_id") String itemId,
    String state,
    @JsonProperty("expires_at") Instant expiresAt
) {}

class CustomEngineAdapter {
    private final VaultOperations vault;

    CustomEngineAdapter(VaultOperations vault) {
        this.vault = vault;
    }

    CustomItemPayload read(String trustedItemId) {
        // trustedItemId is validated/constrained before appending to the path.
        VaultResponseSupport<CustomItemPayload> response =
            Objects.requireNonNull(
                vault.read("custom/items/" + trustedItemId,
                           CustomItemPayload.class),
                "Custom item not found"
            );
        CustomItemPayload item = Objects.requireNonNull(
            response.getData(), "Custom payload missing"
        );
        if (item.itemId() == null || item.expiresAt() == null) {
            throw new IllegalStateException("Custom payload has missing fields");
        }
        return item;
    }
}
```

This example uses Jackson `@JsonProperty` and `Instant`; mapper configuration for Java Time/records depends on your actual Jackson/Spring Vault stack. Do not assume every library version supports the same date/time types out of the box. If an engine returns timestamps as Unix seconds or non-ISO-8601 strings, convert them explicitly according to the schema.

**When is a Map appropriate?** During initial engine exploration or when a payload has role-dependent dynamic fields, you can read `VaultResponse`, inspect `getData()`, and extract fields one by one. As soon as the contract stabilizes, create a dedicated DTO, validate required fields, and deliberately ignore extra fields; avoid passing raw Maps across multiple business layers.

### Special Case: POST Responses Do Not Always Contain `data`

`VaultOperations.write(path, body)` returns a `VaultResponse` when the endpoint returns a mappable response; some successful operations return only a status code with **no body**. Therefore:

```java
// Generic example for a POST endpoint; makes no claim about a specific engine.
VaultResponse response = vault.write("custom/actions/validate", requestBody);

// response can be null when Vault returns no body.
// Never treat null as automatically indicating failure:
// you must understand the HTTP contract of that exact endpoint.
```

Do not call `vault.read(...)` on endpoints that only accept POST. Also do not treat HTTP `200` as proof that the payload contains all fields: an HTTP-successful API response can still lack domain fields required by your application.

## 9. Safe Mapping Rules: Data, Metadata, and Errors

### 9.1. Validate Structure Before Using Data

When reading a response, an adapter should verify in order:

1. **Right endpoint and mount:** distinguish KV v2's `secret/data/...` from `database/creds/...` or `transit/encrypt/...`.
2. **Right HTTP method:** GET, POST, and DELETE have distinct behaviors and responses.
3. **Right envelope:** identify `data`, `auth`, `wrap_info`, or empty body per contract.
4. **Right DTO:** required fields must be present and correctly typed, including timestamps, version numbers, and certificates.
5. **Right lifecycle metadata:** lease ID, duration, key version, X.509 `notAfter`, or plugin revision.
6. **Right permissions and scope:** workload token, tenant, role, and path; never allow clients to pick an arbitrary Vault mount.

Do not coerce every missing field to an empty string or `0`. For instance, `lease_duration=0` must not be interpreted as "valid forever". For a dynamic role requiring a valid lease, that is a contract violation that must be handled.

### 9.2. Distinguishing Access Errors from Missing Data

| Outcome | Things to Check | How to Handle |
|---|---|---|
| No data / `404` | Wrong mount/path, deleted version, nonexistent key | Cross-check path, version, and contract; only treat as "not found" with proper evidence |
| `403 permission denied` | Token lacks capability or policy does not match endpoint | Do not assume the key is absent; fix policy/role and inspect effective policies |
| `400` | Bad payload, schema mismatch, missing Transit context, or invalid PKI parameters | Fix input per API docs; do not retry blindly |
| `429`, `5xx`, or connection loss | System overload or Vault/network outage | Bounded retries with backoff and timeouts; never expose payload in logs |
| HTTP success but `data=null` | Endpoint returns no body, wrong parser, or incomplete response | Distinguish expected-empty from missing-required per endpoint contract |
| `data` populated but `lease_id` empty | Secret may be non-leased or parser called the wrong endpoint | Verify engine type; do not apply a single lease rule everywhere |
| Decrypted payload has invalid format | Wrong key/version/context or corrupted data | Fail closed, inspect ciphertext source, never substitute fallback plaintext |

In some Spring Vault versions, read methods may return `null` for missing paths; newer versions provide helpers like `readRequired(...)` to throw errors. Use the API and semantics matching your project's dependency version; never collapse every exception into a generic `RuntimeException` that leaks raw server responses externally.

### 9.3. Keeping Secrets Out of Logs and Domain Errors

A DTO `record DatabaseLogin(String username, String password)` auto-generates a `toString()` containing the password unless overridden. The same risk applies to PKI data classes holding private keys and Transit decrypt responses. Therefore:

- Never log raw `VaultResponse` or `getData()`.
- Avoid `@Data`, default `record toString()`, or auto-logging tools on secret-bearing DTOs without redaction.
- Log only the operation, normalized engine/mount name, request correlation ID, latency, and error category.
- Never place tokens, passwords, private keys, plaintext, or dynamic credential secrets in exception messages, metric labels, or trace attributes.
- Mapped data may need to live in memory to function, but must have a clear lifecycle, refresh, and eviction strategy.

## 10. Recommended Architecture for a Java Module

```mermaid
flowchart LR
    V["VaultTemplate / VaultOperations"] --> K["KV typed operations"]
    V --> D["Database typed read"]
    V --> T["Transit operations"]
    V --> P["PKI operations"]
    V --> X["Custom engine read/write"]

    K --> K2["AppSettings + Version"]
    D --> D2["Credentials + Lease"]
    T --> T2["Ciphertext / Plaintext"]
    P --> P2["CertificateBundle"]
    X --> X2["Custom DTO"]

    K2 --> S["Business service"]
    D2 --> S
    T2 --> S
    P2 --> S
    X2 --> S
```

For Spring Boot applications, mount, role, and key configurations in properties **contain no secrets**, while Vault tokens are obtained through workload authentication (Kubernetes/JWT/AppRole or equivalent). Separate permissions:

| Workload | Illustrative Least Privilege | Reason |
|---|---|---|
| Config service | `read` on `secret/data/apps/orders` | Only needs to read KV v2 |
| Database service | `read` on `database/creds/readonly` | Requests dynamic accounts |
| Encryption service | `update` on `transit/encrypt/customer-pii` | Does not automatically get decrypt permission |
| Certificate consumer service | `update` on `pki/issue/server` | Only issues for its constrained role |
| Plugin service | Permission on exact plugin endpoint and role | Avoids wildcards across the entire mount |

Vault policies **control endpoints**, while Java adapters control data structure. Both layers must align: using the right DTO with an overly broad token policy still leaves risk exposed.

## 11. Practice: Verifying Mappings

The commands below assume an operator has already configured the engines, keys, and roles **in a test Vault instance**. Sample data is synthetic. Never create production PKI or database roles just to run this exercise.

### Step 1 — Compare JSON Shapes of KV v2 and Database

```bash
# KV v2: read the HTTP endpoint directly via vault CLI.
vault read -format=json secret/data/apps/orders

# Database: only works if the role already exists to issue credentials.
vault read -format=json database/creds/readonly
```

When reading the output, locate KV v2's `.data.data`, `.data.metadata.version`, and Database's `.data.username/password`. For Database, separately observe the top-level `.lease_id`, `.lease_duration`, and `.renewable` fields. **Never paste output containing real passwords into tickets, chat, or logs.**

### Step 2 — Inspect Transit Encrypt Data

```bash
# "demo" in UTF-8 Base64-encodes to ZGVtbw==.
vault write -format=json transit/encrypt/customer-pii plaintext=ZGVtbw==
```

Observe `.data.ciphertext` prefixed with `vault:vN:...`. Never compare two ciphertexts with `equals` to infer whether their plaintexts match, because Transit uses non-deterministic encryption by default.

### Step 3 — Observe a PKI Response in a Lab Environment

```bash
# Assumes a PKI role named server allows domain lab.example.test.
vault write -format=json pki/issue/server common_name=app.lab.example.test
```

Observe the field names `certificate`, `issuing_ca`, `serial_number`, and `expiration`, **but never print or save responses containing `private_key` into shared artifacts**. In real deployments, use the Java PKI API to receive the bundle in memory and install keys/certs where needed.

### Step 4 — Cross-Check JSON Against Java Types

Write an integration test for each adapter using credentials/tokens permitted only on the corresponding endpoint:

| Adapter | Positive Check | Negative Check |
|---|---|---|
| KV v1 | `endpoint` and `timeoutSeconds` map accurately | Missing key / wrong type yields clear error handling |
| KV v2 | Version N and settings are accurate | Soft-deleted latest or unreadable version |
| Database | Username/password present; valid lease ID and TTL | Token lacking policy and response missing mandatory lease |
| Transit | Encrypt → decrypt returns exact bytes; ciphertext preserves `vault:vN:` | Encrypt-only token cannot call decrypt; tampered ciphertext rejected |
| PKI | Bundle has certificate/serial, X.509 parses cleanly | Disallowed role/domain; response missing fields |
| Custom | `item_id` / `expires_at` map accurately | Renamed field, bad timestamp format, or denied path |

If multiple plugin versions exist, save **redacted** schema-representative JSON in test fixtures and run contract tests for supported versions. Never snapshot raw secrets or private keys into the repository.

### Step 5 — Verify Lifecycle and Logging

Also test token expiration, Vault connectivity interruptions, response wrapping, and wrong engine permissions. Confirm logs record only error codes/request IDs—never `data`, `auth.client_token`, or `private_key`. For dynamic credentials, test renew/rotate or reconnect upon lease expiration; for PKI, check certificate validity via `notAfter`.

## 12. Self-Check Questions

1. Why are `VaultResponseSupport<AppSettings>` reading KV v1 and `Versioned<AppSettings>` reading KV v2 not interchangeable wrappers?
2. In a raw KV v2 response, does `endpoint` live at `data.endpoint` or `data.data.endpoint`?
3. Why must a Database adapter retain `lease_id` and `lease_duration` in addition to `username/password`?
4. Which system's version is encoded in Transit's `vault:v3:...`? Is it a KV v2 version?
5. When issuing certificates via PKI, why must `private_key` never be logged, and why should validity be read from the X.509 certificate?
6. When a custom plugin returns HTTP 204 with no `data`, can we conclude the request failed simply because `VaultResponse` is null?
7. A mapper returns a valid DTO, yet the workload token has an overly broad `secret/*` policy: is the design secure?
8. A plugin's timestamp field changes from an ISO-8601 string to epoch seconds; how would you catch this change?

**Key Takeaway:** A Vault response consists of a **common envelope** and an **engine-specific payload**. KV v2 requires handling versions and the nested `data` layer, Database requires retaining leases, Transit requires cryptographic types, PKI requires managing certificates/private keys, and extended engines require parsers built against each endpoint's exact contract. Use dedicated APIs whenever available, and always validate data before passing it into Java business logic.

## Official Documentation

- [Spring Vault — Secrets engines and specialized operations](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [Spring Vault — `VaultOperations` Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html)
- [Spring Vault — `VaultResponseSupport<T>` Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultResponseSupport.html)
- [Spring Vault — `VaultVersionedKeyValueOperations` Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultVersionedKeyValueOperations.html)
- [Spring Vault — `VaultTransitOperations` Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTransitOperations.html)
- [Spring Vault — `VaultPkiOperations` Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultPkiOperations.html)
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2)
- [HashiCorp Vault — Transit API](https://developer.hashicorp.com/vault/api-docs/secret/transit)
- [HashiCorp Vault — Database secrets engine API](https://developer.hashicorp.com/vault/api-docs/secret/databases)
- [HashiCorp Vault — PKI API](https://developer.hashicorp.com/vault/api-docs/secret/pki)
