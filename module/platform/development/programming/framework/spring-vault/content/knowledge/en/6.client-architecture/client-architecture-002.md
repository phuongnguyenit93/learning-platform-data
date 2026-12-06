# VaultTemplate and Specialized Operation Groups

In **Spring Vault**, `VaultTemplate` is the standard synchronous implementation of the `VaultOperations` interface, enabling Java applications to call **HashiCorp Vault** without building individual HTTP requests by hand. A key strength of the template is that beyond general-purpose operations such as `read`, `write`, `list`, and `delete`, it also provides **specialized operation groups** for specific Vault capabilities: KV secrets, Transit encryption, PKI, tokens, and system administration.

This lesson belongs to the **Client Architecture** chapter. It places `VaultTemplate` in the context of workload authentication, authorization policies, versioned secrets, token/lease lifecycles, error handling, observability, and integration testing. The focus is on **choosing the right API group**, understanding responsibility boundaries, and structuring Java code to minimize coupling to Vault's raw HTTP structure.

After this lesson, you can:

- Explain why a single `VaultTemplate` can serve multiple secrets engines while each operation group enforces its own contract.
- Choose between `VaultOperations.read/write` and `opsForKeyValue`, `opsForVersionedKeyValue`, `opsForTransit`, and `opsForPki`.
- Write Java code to read KV v2 secrets and encrypt/decrypt via Transit without manually constructing JSON bodies or endpoints.
- Distinguish application operations from token issuance/renewal, lease management, and policy configuration.
- Design a testable Vault access layer that limits exposure of sensitive data.

## 1. From VaultOperations to operation groups

`VaultOperations` is the contract that application code can depend on; `VaultTemplate` implements that contract. The `opsFor...` methods on the template return objects that expose APIs closer to the domain. They still reuse the client's connection infrastructure, endpoint configuration, and authentication credentials, while encapsulating engine-specific rules.

```mermaid
flowchart TB
    APP["Java application / business service"] --> VOPS["VaultOperations"]
    VOPS -.-> VT["VaultTemplate: HTTP, token, response, error mapping"]
    VOPS --> RAW["read / write / list / delete"]
    VOPS --> KV["opsForKeyValue / opsForVersionedKeyValue"]
    VOPS --> TRANSIT["opsForTransit"]
    VOPS --> PKI["opsForPki"]
    VOPS --> ADMIN["opsForToken / opsForSys"]
    RAW --> VAULT["HashiCorp Vault"]
    KV --> VAULT
    TRANSIT --> VAULT
    PKI --> VAULT
    ADMIN --> VAULT
```

From the application's perspective, these operation objects are **access gateways** to Vault's API; they are neither local replicas of secret data nor implicit caches. Every call remains a synchronous operation that may wait on the network, be rejected by policy, or fail with a timeout.

| API | Typical purpose | Strengths | Important notes |
|---|---|---|---|
| `read/write/list/delete` | Custom endpoints or engines without a dedicated API | Flexible, close to the Vault HTTP API | Must understand paths, HTTP semantics, and JSON envelopes |
| `opsForKeyValue(mount, backend)` | Standard KV v1/v2 | Handles path and payload differences between KV versions | Must declare the right mount and `KV_1`/`KV_2` |
| `opsForVersionedKeyValue(mount)` | KV v2 with versions/CAS | Works with specific versions and metadata | Suitable for KV v2 only |
| `opsForTransit()` | Encrypt/decrypt and key operations via the Transit API | Avoids bringing raw encryption keys into the app | Vault still checks permissions on Transit paths |
| `opsForPki(...)` | Issue/manage certificates from the PKI engine | Expresses operations in terms of certificates and roles | Role, mount, TTL, and PKI policy determine outcomes |
| `opsForToken()` | Vault-supported token endpoints | Separates token operations from regular requests | Create, lookup, renew, and revoke permissions are not granted by default |
| `opsForSys()` | Vault system administration endpoints | Supports intentional administrative/configuration tasks | Often requires elevated privileges; avoid in business services |

Exact method lists and overloads may vary across Spring Vault versions. When using newer or specialized APIs, check the Javadoc for the **dependency version currently running**.

## 2. Where do VaultTemplate's responsibilities end?

A `VaultTemplate` requires connection settings and a mechanism for supplying tokens on requests. When the application calls an operation group, the template uses these components to dispatch requests to Vault and map the results.

```mermaid
sequenceDiagram
    autonumber
    participant S as InventoryService
    participant K as VaultKeyValueOperations
    participant T as VaultTemplate
    participant A as SessionManager
    participant V as Vault server
    S->>K: get("inventory/db")
    K->>T: KV v2 operation on mount "secret"
    T->>A: obtain session token
    A-->>T: Vault token
    T->>V: GET /v1/secret/data/inventory/db
    Note over T,V: TLS, X-Vault-Token
    V-->>T: status + JSON
    T-->>K: response or exception
    K-->>S: VaultResponse or null
```

Keep the following responsibilities strictly separated:

1. **`VaultTemplate` and operation groups** are responsible for invoking the API, normalizing parts of requests/responses, and raising corresponding exceptions.
2. **`ClientAuthentication` and `SessionManager`** determine how session tokens are acquired, retained, and (depending on implementation/configuration) renewed for requests. A static token does not automatically become renewable.
3. **The Vault server** validates tokens, enforces policies, and executes engines. Having a `put`, `encrypt`, or `issueCertificate` method on the client does not mean the workload is authorized for it.
4. **Lease management** for dynamic secrets/certificates has its own lifecycle; a successful `get` or `issue` call does not automatically rotate secrets at the consumption site.

`VaultTemplate` methods are **blocking**. If Vault responds slowly, the calling Java thread waits until the request completes or times out. For high-traffic applications, configure timeouts, connection pools, and concurrency limits; avoid letting each user request trigger arbitrary numbers of Vault calls.

## 3. Organizing clients and dependencies by role

In Spring, the infrastructure layer owns the `VaultOperations` or `VaultTemplate` bean, while business services only accept the configured interface. If the application uses Spring Cloud Vault auto-configuration, reuse the auto-configured bean instead of accidentally creating multiple clients with different token configurations.

The following example builds a dedicated KV adapter. It assumes a working `VaultOperations` bean and KV v2 mounted at `secret`:

```java
import java.util.Map;
import java.util.Optional;

import org.springframework.stereotype.Repository;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Repository
public class InventorySecretRepository {

    private final VaultKeyValueOperations kv;

    public InventorySecretRepository(VaultOperations vault) {
        this.kv = vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    public Optional<String> findJdbcUrl() {
        VaultResponse response = kv.get("inventory/db");
        if (response == null || response.getData() == null) {
            return Optional.empty();
        }

        Object value = response.getData().get("jdbcUrl");
        return value instanceof String ? Optional.of((String) value) : Optional.empty();
    }

    public void saveDbConfig(Map<String, Object> config) {
        kv.put("inventory/db", config);
    }
}
```

**Why use an adapter?** Business services do not need to know the `secret` mount, the KV version, the `data/` path segment, or the `VaultResponse` structure. When adding schema validation, error handling, bounded caching, or switching engines, you change one place. In an application that only needs to **read** secrets, omit `saveDbConfig` from the business interface and issue a token policy with read-only permissions.

The example uses `Map<String, Object>` for KV data. For stable schemas, map directly to a DTO and validate required fields before returning to services.

## 4. The KV group: two versions and two abstraction levels

KV is where the **logical secret path** and the **actual HTTP path** are most commonly confused. Suppose Vault mounts KV at `secret` and the logical secret is `inventory/db`:

| Approach | Java call (illustrative) | Relevant HTTP path |
|---|---|---|
| KV v1 | `opsForKeyValue("secret", KV_1).get("inventory/db")` | `secret/inventory/db` |
| KV v2 | `opsForKeyValue("secret", KV_2).get("inventory/db")` | `secret/data/inventory/db` |
| Low-level, KV v2 | `read("secret/data/inventory/db")` | Must specify `data/` explicitly |
| List key names, KV v2 | KV v2 metadata/list API | `secret/metadata/inventory` |

In this table, `secret` is the **mount path**, and `inventory/db` is the **logical path**. Do not pass `secret/data/inventory/db` into `opsForKeyValue("secret", KV_2)`, because this group already applies KV v2 path rules.

### 4.1. Standard KV API

Common operations:

```java
VaultKeyValueOperations kv =
    vaultOperations.opsForKeyValue("secret", KeyValueBackend.KV_2);

VaultResponse response = kv.get("inventory/db");
if (response != null) {
    Object jdbcUrl = response.getData().get("jdbcUrl");
    // Use only needed values; never log the entire response.
}

kv.put("inventory/db", Map.of("jdbcUrl", "jdbc:postgresql://db.local/inventory"));
kv.delete("inventory/db");
```

*Main imports in the snippet above:* `org.springframework.vault.core.VaultKeyValueOperations`, `org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend`, `org.springframework.vault.support.VaultResponse`, and `java.util.Map`. The `vaultOperations` variable represents an injected bean.

With KV v2, understand delete semantics: **deleting the current version (soft delete)**, **permanently destroying specific versions**, and **deleting metadata/all history** are separate endpoints. Do not assume that calling standard `delete` irreversibly destroys all versions of a secret.

### 4.2. Versioned KV v2 and CAS

When you need to read a specific version, use the dedicated operations on `VaultVersionedKeyValueOperations` instead of manually appending query parameters to URLs. This API models secrets with data and version metadata, typically via `Versioned<T>`. It is useful when you want to:

- Inspect a previous version of sensitive configuration.
- Allow writes only when the current version matches the version you read (**check-and-set**, CAS).
- Distinguish a nonexistent secret, a deleted version, or metadata in another state.

Conceptual example:

```java
VaultVersionedKeyValueOperations versioned =
    vaultOperations.opsForVersionedKeyValue("secret");

Versioned<Map<String, Object>> current = versioned.get("inventory/db");
if (current != null) {
    // Inspect data and metadata/version per the Versioned contract.
    // For concurrent updates, use the corresponding CAS write API.
}
```

*Additional imports:* `org.springframework.vault.core.VaultVersionedKeyValueOperations` and `org.springframework.vault.support.Versioned`.

**Key point:** a plain `get` followed by `put` is **not a transaction**. If two instances read configuration and both write back, the second write can overwrite the first. KV v2 supports server-side CAS; the application must use the appropriate API and supply the expected version when preventing lost updates.

## 5. The Transit group: encrypting without exporting root keys

The **Transit secrets engine** provides cryptography as a service through Vault: encrypt, decrypt, and additional capabilities depending on key/engine configuration. Instead of downloading secret keys to the application, the workload sends data to Vault and receives ciphertext or plaintext according to its permissions.

`VaultTransitOperations` hides Transit request details such as encoding and payload structure:

```java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTransitOperations;

public final class FieldCipher {
    private final VaultTransitOperations transit;

    public FieldCipher(VaultOperations vault) {
        this.transit = vault.opsForTransit();
    }

    public String encrypt(String plaintext) {
        return transit.encrypt("customer-pii", plaintext);
    }

    public String decrypt(String ciphertext) {
        return transit.decrypt("customer-pii", ciphertext);
    }
}
```

This example assumes a Transit key named `customer-pii` already exists at the default `transit` mount and the token has the required permissions. Transit ciphertext typically carries a key-version prefix such as `vault:v1:...`; store the ciphertext intact so it can be decrypted later. Do not try to split or modify this string.

```mermaid
sequenceDiagram
    participant App as Java application
    participant Transit as VaultTransitOperations
    participant Vault as Vault Transit engine
    App->>Transit: encrypt("customer-pii", "sensitive")
    Transit->>Vault: transit/encrypt/customer-pii
    Vault-->>Transit: ciphertext (vault:vN:...)
    Transit-->>App: ciphertext
    App->>App: Store ciphertext in database
    App->>Transit: decrypt("customer-pii", ciphertext)
    Transit->>Vault: transit/decrypt/customer-pii
    Vault-->>Transit: plaintext
    Transit-->>App: plaintext
```

**Protection scope:** Transit reduces the need to manage raw encryption keys inside the application. However, plaintext still exists in application memory during encryption/decryption, and payloads traverse the connection to Vault. Therefore, still enforce TLS, restrict decrypt permissions, exclude payloads from logs/traces, and evaluate the sensitivity of outbound data.

**Policy design:** for workloads that only encrypt, grant `update` on `transit/encrypt/customer-pii`. Grant `update` on `transit/decrypt/customer-pii` only to workloads that genuinely need decryption. Creating, modifying, rotating, or exporting keys are separate permissions and unnecessary for normal encrypt/decrypt flows.

Not all Transit methods share the same semantics: hash/HMAC, sign/verify, rewrap, and key management must be reviewed individually against your Spring Vault version and enabled engine features. `opsForTransit` expresses cryptographic operations clearly, but does not replace explicitly specifying algorithms, formats, and rotation policies.

## 6. The PKI group: working with certificates and roles

Vault's **PKI secrets engine** issues short-lived certificates based on roles and CA configuration. `VaultPkiOperations` lets applications express operations using certificate/request objects rather than building JSON manually for `pki/issue/{role}`.

Typical workflow:

1. Operations configures the PKI mount, CA, and roles; a role defines allowed domains, maximum TTL, and issuance constraints.
2. The application authenticates under its workload identity; its token holds policies for the appropriate issue/sign endpoints.
3. The application calls PKI operations to request a certificate for a role, receiving the certificate, chain, private key, or metadata depending on the API and configuration.
4. The application loads the certificate into its TLS client/server while protecting the private key, monitors expiration, and rotates certificates before they expire.

```mermaid
flowchart LR
    WORKLOAD["Workload + Vault token"] --> CLIENT["VaultPkiOperations"]
    CLIENT --> ROLE["PKI mount + role"]
    ROLE --> CERT["Certificate + chain / key material"]
    CERT --> TLS["Application TLS"]
    TLS --> RENEW["Monitor expiry / re-issue"]
    RENEW --> CLIENT
```

Example of obtaining the right operation group:

```java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultPkiOperations;

VaultPkiOperations pki = vaultOperations.opsForPki("pki-internal");
// Use issueCertificate/sign... APIs matching the role,
// VaultCertificateRequest, and PKI setup for your Spring Vault version.
// Handle certificate, chain, private key, and expiration per the actual response.
```

The snippet intentionally focuses on the entry point; check the library Javadoc for certificate issuance method overloads and request/response types in your version. Never place received key material directly into logs, telemetry, or long-lived environment variables. A PKI certificate's TTL is **independent** of the TTL of the token used to issue it; an expired token does not immediately invalidate issued certificates, and an expired certificate will not renew automatically just because the token remains valid.

When certificate lifecycle management is required, design an active **re-issuance and redeployment** mechanism into your TLS stack. Avoid assuming `VaultTemplate` or `VaultPkiOperations` will automatically swap your application's keystore or TLS context.

## 7. Token operations, Sys operations, and related groups

Two groups frequently misused in business code:

**`opsForToken()`:** accesses server-permitted token features, such as inspecting token info, creating child tokens, or renewing/revoking tokens per caller permissions. This API **invokes Vault's token endpoints**; it is not the `SessionManager` supplying authentication tokens for every request.

**`opsForSys()`:** targets system endpoints, such as managing mounts or inspecting Vault configuration within permitted bounds. Many system operations require high privileges and should not be embedded in services handling per-user HTTP requests.

The following table clarifies commonly confused concepts:

| Need | Appropriate component | Boundary |
|---|---|---|
| Attach a valid token to every request | Configured `SessionManager`/`ClientAuthentication` | Client authentication flow |
| Create/lookup/revoke tokens via Vault API | `VaultTokenOperations` | Requires dedicated policies; does not replace session management |
| Read system configuration or manage mounts | `VaultSysOperations` | Primarily for administrative/automation apps |
| Track and renew dynamic secret leases | Lease lifecycle mechanism, e.g., `SecretLeaseContainer` | Does not happen automatically from `VaultOperations.read` |
| Use dynamic database credentials | Read the database secret engine endpoint or use a dedicated integration | TTL/lease and credential rotation must be managed |

When an engine lacks a dedicated operation group for a specific need, low-level `read`/`write` with the right API path and request body remains valid. Do not force every endpoint through `opsForKeyValue`, because KV handles only the KV engine.

## 8. When to use the low-level API?

Suppose you need to read dynamic database credentials from `database/creds/reporting` and the application does not use a specialized integration. The low-level API can fit well:

```java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

public final class ReportingLeaseClient {
    private final VaultOperations vault;

    public ReportingLeaseClient(VaultOperations vault) {
        this.vault = vault;
    }

    public VaultResponse requestCredentials() {
        return vault.read("database/creds/reporting");
    }
}
```

The response may contain `data`, `lease_id`, `lease_duration`, and `renewable`. When credentials are generated dynamically, **each request may produce a new credential pair** with its own lease. The caller must decide who holds them, how long they are used, and how to renew/revoke them—never just read `username/password` and ignore expiration.

For low-level API calls, verify:

- Which engine and mount own the endpoint, and whether the corresponding HTTP method is supported?
- What fields the request body requires, and how many `data` layers the response contains?
- Does it create a resource, lease, or side effect? If a request times out, could retrying duplicate resources?
- Which Vault policy capabilities apply at the **actual path**?
- Which secrets or leases must never appear in logs?

Specialized APIs clarify contracts and reduce formatting errors, yet the low-level API remains a valid tool for endpoints not covered by wrappers. Choose an API based on engine semantics rather than whether a method signature looks shorter.

## 9. Policies tie directly to operation groups

A single `VaultTemplate` instance can use one token across multiple operation groups. **Actual permissions do not live in the Java object**; they reside in the policies attached to the token and workload identity.

For example, suppose a `reporting` service needs to read a KV v2 secret, encrypt data via Transit, and issue a TLS certificate from PKI. Sample least-privilege policy:

```hcl
path "secret/data/reporting/app" {
  capabilities = ["read"]
}

path "transit/encrypt/reporting-fields" {
  capabilities = ["update"]
}

path "pki-internal/issue/reporting-service" {
  capabilities = ["update"]
}
```

This policy does **not** allow Transit decryption, KV writes, or mount administration. If the service needs decryption, evaluate the requirement separately and explicitly grant `transit/decrypt/reporting-fields`. If it needs to list KV v2 secret names, evaluate policies on `secret/metadata/...`; granting `read` under `data/` does not implicitly grant `list` on metadata.

Never create a single workload token with blanket `sys`, `token`, KV, Transit, and PKI privileges simply because `VaultTemplate` can reach all of them. You can share one template for operations within the same trust boundary, or separate workload identities and policies when tasks carry different sensitivity levels.

## 10. Results, exceptions, and reliability

A common design mistake is treating any Vault call that yields no data as "not found". Distinguish clearly:

| Situation | Interpretation | Application handling |
|---|---|---|
| KV `get` returns `null` | Secret/path has no data under that API contract | Return `Optional.empty()` or report missing required configuration |
| KV returns data but required key is missing | Secret exists but violates schema | Report configuration error; do not fabricate default sensitive values |
| `403` or authentication error | Invalid token, policy, identity, or path | Surface as access/configuration error; do not convert to "not found" |
| `404` on low-level endpoint | Wrong mount/path/engine or resource missing | Check logical path and engine API, especially KV v1/v2 |
| Timeout, TLS error, connection failure, `429`, `5xx` | Client, network, or Vault issue | Explicit timeouts, bounded retries when appropriate, metrics |
| Timeout after PKI issue or dynamic credential creation | Server may have processed the request even though the client missed the response | Treat as indeterminate outcome; avoid blind retries creating extra resources |

Exact exception types depend on the Spring Vault and HTTP client versions. Classify failures at least into **missing data**, **access denied**, **configuration error**, and **transient failure**, preserving the root cause for diagnostics. Never use `catch (Exception)` to return `null` or an empty string across all situations.

### Timeouts, retries, and caching

Because `VaultTemplate` methods are blocking, network latency directly impacts the calling thread. Configure connect and read timeouts on the HTTP client, and measure p50/p95/p99 latency by operation group (KV, Transit, PKI) and status code. Use only safe metric dimensions—avoid using secret paths containing sensitive details or payloads as labels.

- **KV reads** can typically perform brief retries on transient errors with backoff, jitter, and a capped total wait time.
- **Transit encrypt/decrypt** and calls with side effects require checking operation semantics and idempotency before retrying.
- **PKI issue**, **token create**, and **dynamic credential issue** can create new objects or leases; a timeout does not prove the server did not execute them.
- Caching should only be used with explicit requirements for TTL, in-memory data protection, revocation lifecycle, and how the application reacts when a secret changes.

## 11. Testing operation group architecture

**Unit tests for adapters:** mock `VaultOperations` and the returned operation groups. Verify the adapter targets the expected mount, backend, and path; test valid data, missing data, and permission/timeout failures. A live Vault instance is not needed to verify DTO mapping or business decisions.

**Integration tests with a dedicated Vault instance:** set up a KV v2 mount, Transit key, and PKI role for tests; seed dummy secrets, create least-privilege policies, and test these scenarios:

1. Use `opsForKeyValue("secret", KV_2)` to read an existing secret, then try a nonexistent path.
2. Use `opsForVersionedKeyValue` to verify versions; attempt a CAS write with a mismatched expected version and observe Vault rejecting it.
3. Use `opsForTransit` to encrypt/decrypt with an allowed key; try an encrypt-only token to confirm decryption is denied.
4. Issue a PKI certificate using the test role, inspect certificate/TTL fields against role policy, and do not save private keys into test reports.
5. Test a token lacking KV `write` permission, a wrong mount path, an expired token, and an unresponsive Vault instance.

**Operational testing:** enforce tight timeouts to verify the application breaks free from hung requests; verify retry counts, alerts, and logs. Ensure `password` values, Transit plaintext, PKI private keys, and `X-Vault-Token` never appear in test output, logs, or traces.

## 12. Practice exercise: choosing operation groups by requirement

You need to implement `ReportingService` with three requirements:

- Read `reporting/app` from KV v2 mount `secret` to retrieve a downstream service address.
- Encrypt a customer identifier before writing to the database using Transit key `reporting-fields`.
- Request a short-lived TLS certificate from PKI mount `pki-internal`, role `reporting-service`.

Organize three adapters: `ReportingConfigRepository` using `VaultKeyValueOperations`; `ReportingFieldCipher` using `VaultTransitOperations`; `ReportingCertificateProvider` using `VaultPkiOperations`. Each adapter exposes only domain methods and handles errors relevant to callers. Place endpoint configuration, workload authentication, and client TLS in the infrastructure layer; grant policies only for the Vault paths genuinely required.

After running integration tests, answer four questions:

1. Why does `opsForKeyValue("secret", KV_2).get("reporting/app")` omit the `data/` prefix while low-level `read(...)` requires the exact API path?
2. Why does successful `encrypt` not imply the same token can call `decrypt`?
3. Why is an expiring PKI certificate not resolved simply by renewing the Vault token?
4. When a certificate issuance request times out, why must retries be controlled and issued resources tracked?

Once you grasp these points, you can use `VaultTemplate` as a **unified access gateway** while preserving the distinct semantics, authorization boundaries, and lifecycles of every Spring Vault operation group.
