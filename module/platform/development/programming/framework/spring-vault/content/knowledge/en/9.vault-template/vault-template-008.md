# Choosing the Matching `opsFor` Group for Each Secrets Engine in Spring Vault

When using **Spring Vault**, developers can call `VaultTemplate.read()`, `write()`, and `delete()` directly by Vault HTTP path. However, each **secrets engine** has its own API and data rules: KV v2 has a `data` layer and versioning, Transit handles cryptography, PKI issues certificates, and the database engine can issue dynamic credentials with leases. Therefore, Spring Vault provides **`opsFor...`** operation groups so applications can work at a clearer business level.

This lesson belongs to the **VaultTemplate** chapter of the **SPRING_VAULT** module. The module covers using Java to access HashiCorp Vault via `VaultTemplate`, workload authentication and policy-based authorization, KV secrets, token and lease lifecycles, Transit encryption, PKI, error handling, monitoring, and integration testing. In this lesson, the primary goal is **choosing the right `opsFor` group for each secrets engine and task**, while knowing when to fall back to low-level APIs or dedicated lease management mechanisms.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between low-level `VaultTemplate` calls and facades such as `opsForKeyValue`, `opsForTransit`, and `opsForPki`.
2. Choose the right `KeyValueBackend.KV_1` or `KeyValueBackend.KV_2` for the corresponding KV mount.
3. Distinguish mount paths, logical keys, and API paths to avoid targeting the wrong endpoint.
4. Identify token/system operations and dynamic secrets that should not be mapped onto the wrong `opsFor` group.
5. Write a Java service using operation groups, assign appropriate policies, and test misconfiguration, missing permissions, and wrong engine versions.

## 1. Why Are `opsFor` Groups Needed?

`VaultTemplate` implements the `VaultOperations` interface, providing both path-based calls and specialized operation groups. For instance, to read a KV v2 key via the low-level API, the application must know the endpoint:

```java
VaultResponse raw = vaultTemplate.read("secret/data/app/database");
```

The path `secret/data/app/database` is the KV v2 API path. `raw.getData()` contains a wrapper map with `data` and `metadata`, so code also has to inspect the structure to extract the secret. Using the KV v2 facade instead:

```java
VaultKeyValueOperations kv2 = vaultTemplate.opsForKeyValue(
        "secret", KeyValueBackend.KV_2);

VaultResponseSupport<DatabaseSecret> response =
        kv2.get("app/database", DatabaseSecret.class);
```

Here `"secret"` is the mount and `"app/database"` is the **logical key**; Spring Vault handles KV v2 semantics to extract the data into a Java type.

```mermaid
flowchart TD
    A["Application need"] --> B{"Engine / task?"}
    B -->|"KV v1/v2"| C["opsForKeyValue(mount, backend)"]
    B -->|"Transit"| D["opsForTransit(mount)"]
    B -->|"PKI"| E["opsForPki(mount)"]
    B -->|"Token"| F["opsForToken()"]
    B -->|"Vault system API"| G["opsForSys()"]
    B -->|"Dynamic credentials / other API"| H["Path-based read/write or dedicated lease mechanism"]
    C --> I["Use logical key"]
    D --> J["Use encryption key name"]
    E --> K["Use role and certificate parameters"]
    H --> L["Understand endpoint path and contract"]
```

**Facades do not automatically enable engines or grant permissions.** Before calling them, the Vault server must have the mount, matching key/role configuration, and the workload token must hold capabilities for the actual API path. Successfully instantiating a facade in Java does not prove the endpoint exists on the server.

## 2. Quick Operation Group Selection Table

| Need | Example Mount or API | Spring Vault Choice | What to Distinguish |
|---|---|---|---|
| Read/write/delete KV **v1** key | `legacy/app/database` | `opsForKeyValue("legacy", KV_1)` | Logical key is `app/database`; no KV v2 versioning |
| Read/write KV **v2** key | `secret/data/app/database` | `opsForKeyValue("secret", KV_2)` | Facade takes logical key and handles `data` layer |
| Encrypt/decrypt with **Transit** | `transit/encrypt/app-key` | `opsForTransit("transit")` | Uses encryption key name; ciphertext differs from a KV secret |
| Manage certificates with **PKI** | `pki/issue/web` | `opsForPki("pki")` | Mind role, CN/SAN, TTL, and private key |
| Work with **Vault tokens** | `auth/token/...` | `opsForToken()` | Token API; not equivalent to KV lifecycle |
| Administer **Vault system** | `sys/...` | `opsForSys()` | System tasks, typically requiring dedicated admin permissions |
| Read **database dynamic credentials** | `database/creds/app-reader` | `VaultTemplate.read(path)` or lease management | Do not assume a standard `opsForDatabase` exists |
| Engine endpoint without matching facade | Engine-dependent API | `read()`, `write()`, `delete()` accordingly | Manage path, JSON body, response, and errors yourself |

The API names above illustrate common Spring Vault interface families. During implementation, verify the API provided by **your actual dependency version**; some overloads and advanced features vary by version. In particular, **`opsFor...` is not an arbitrary naming convention**: do not assume every engine has a corresponding `opsFor<Engine>()` method.

## 3. Before Choosing an API: Identify Mount, Backend, and Operation

In Vault, a **mount** is the path where a secrets engine is enabled, for example:

```text
legacy/             KV v1
secret/             KV v2
transit/            Transit
pki/                PKI
database/           Database secrets engine
```

This is only an example configuration. Mount names can be customized by your organization to `kv/`, `application-secrets/`, `crypto/`, or something else; **never assume every cluster has a mount named `secret`**. Each mount serves only one configured engine type/version.

For every operation, answer three questions:

1. **Which engine?** KV v1, KV v2, Transit, PKI, database engine, token API, or system API?
2. **Which mount path?** Such as `secret`, `transit`, or `pki` as configured by the Vault admin.
3. **Which operation and contract?** `get/put/delete/list` a KV key, `encrypt/decrypt` with a Transit key, requesting a certificate from a PKI role, or requesting dynamic credentials from a database role?

For example, the same string `"app/database"` plays different roles:

| Context | How `"app/database"` Is Interpreted |
|---|---|
| `kv2.get("app/database")` | Logical key inside the chosen KV v2 mount |
| `vaultTemplate.read("secret/data/app/database")` | Trailing portion of the KV v2 API path |
| `transit.encrypt("app/database", plaintext)` | **Should not be treated like a KV path**; Transit takes a key name per its own contract |
| `pki` issue certificate | Not a password-storing key; PKI uses roles/certificate parameters |

Do not pass a full URL like `https://vault.example/v1/secret/data/app/database` into `opsForKeyValue().get()`, and do not manually prepend `/data/` or `/metadata/` to the logical key in the KV v2 facade.

## 4. KV v1 and KV v2: Choosing the Right `KeyValueBackend`

Spring Vault provides `VaultKeyValueOperations` for KV operations. The `KeyValueBackend` enum tells the library how to build requests for the engine version.

### KV v1: `KV_1`

Suppose mount `legacy` is KV v1. Java object and read/write code:

```java
import java.util.Map;

import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

VaultKeyValueOperations kv1 = vaultTemplate.opsForKeyValue(
        "legacy", KeyValueBackend.KV_1);

kv1.put("app/database", Map.of(
        "username", "demo_user",
        "password", "demo-only"
));

VaultResponse response = kv1.get("app/database");
if (response == null || response.getData() == null) {
    throw new IllegalStateException("KV v1 secret not found");
}

Object username = response.getData().get("username");
```

KV v1 stores key/value pairs directly with no versioning. When calling `kv1.get("app/database")`, the facade routes to the API path of mount `legacy`.

### KV v2: `KV_2`

Suppose mount `secret` is KV v2:

```java
import java.util.Map;

import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponseSupport;

VaultKeyValueOperations kv2 = vaultTemplate.opsForKeyValue(
        "secret", KeyValueBackend.KV_2);

kv2.put("app/database", Map.of(
        "username", "demo_user",
        "password", "demo-only"
));

VaultResponseSupport<DbSecret> response =
        kv2.get("app/database", DbSecret.class);

if (response == null || response.getData() == null) {
    throw new IllegalStateException("KV v2 secret not found");
}

DbSecret secret = response.getData();
```

DTO `DbSecret` for the example:

```java
public record DbSecret(String username, String password) {
    @Override
    public String toString() {
        return "DbSecret[REDACTED]";
    }
}
```

`KV_2` instructs the library to use KV v2 endpoints such as `secret/data/app/database` and the `data` wrapper for basic operations. The typed `get(...)` result targets the actual secret, avoiding manual `response.data.data` handling in business code.

**Choosing the wrong backend causes real failures:** if mount `secret` is KV v2 but you use `KV_1`, code may hit the wrong endpoint, receive 404/400, or misparse the payload. Do not guess the version from the mount name. Verify the enabled mount on Vault against application configuration.

### Comparison Table: Raw API vs. KV Facade

| Task | Raw `VaultTemplate` KV v2 | `VaultKeyValueOperations` KV v2 |
|---|---|---|
| Read | `read("secret/data/app/database")` | `kv2.get("app/database")` |
| Typed read | Manually unwrap response `data` layer | `kv2.get("app/database", DbSecret.class)` |
| Write | `write("secret/data/app/database", Map.of("data", values))` | `kv2.put("app/database", values)` |
| Delete latest | `delete("secret/data/app/database")` | `kv2.delete("app/database")` |
| List keys | `list("secret/metadata/app")` | Choose matching list API for your library version or use raw API on the metadata path |

**Limitation:** The KV convenience API does not replace all version-management endpoints. When you need mandatory CAS, deleting/destroying multiple versions, or reading detailed version history metadata, inspect your library interface/version and pick an API matching the contract; do not assume a plain `put()` enables CAS or merges prior contents.

## 5. Transit: Choosing `opsForTransit` for Encryption and Decryption

The **Transit secrets engine** performs cryptographic operations and manages encryption keys inside Vault. It is not a KV store where applications write and later read back plaintext. With Transit, clients send plaintext to an encrypt endpoint and receive ciphertext; to decrypt, they send ciphertext and receive plaintext if policy allows.

Suppose the mount is `transit` and a Transit key named `app-key` has been created with appropriate policies:

```java
import org.springframework.vault.core.VaultTransitOperations;

VaultTransitOperations transit =
        vaultTemplate.opsForTransit("transit");

String ciphertext =
        transit.encrypt("app-key", "demo-only");

String plaintext =
        transit.decrypt("app-key", ciphertext);
```

In this example:

- `"transit"` is the **mount**; `"app-key"` is the **Transit key name**, not a KV logical key.
- `encrypt()`/`decrypt()` express clear business intent; the facade manages the request/response format for supported operations.
- Vault Transit works with Base64-encoded plaintext/ciphertext at the **raw HTTP API**. When using the facade, avoid double-Base64-encoding if the Java API already handles it per your version's contract.
- Ciphertext has its own format and key version, such as `vault:v1:...`; this is **not** a KV v2 JSON wrapper. Do not parse it or conflate it with KV `metadata.version`.
- The example uses `"demo-only"` solely for API learning. In production, never log plaintext, sensitive ciphertext, tokens, or full requests/responses; protect data in memory and in transit.

If the Transit key does not exist yet or policy lacks permission on the encrypt/decrypt endpoints, the operation will fail. Obtaining a `VaultTransitOperations` instance does not automatically initialize the Transit engine or key.

## 6. PKI: Choosing `opsForPki` for Certificate Operations

The **PKI secrets engine** enables Vault to issue and manage certificates according to configured roles/CAs. Typical tasks are requesting a certificate for a service, retrieving the certificate chain, and handling lifetimes/revocation—not reading `username` and `password` from a KV key.

```java
import org.springframework.vault.core.VaultPkiOperations;

VaultPkiOperations pki =
        vaultTemplate.opsForPki("pki");
```

`"pki"` is the mount enabled for PKI. Specialized methods on `VaultPkiOperations` express certificate operations using matching objects/contracts. Before calling an issuance or revocation method, determine the **role**, valid CN/SANs, allowed TTL, CA/issuer, key format, and private key type required by your environment.

Low-level HTTP API equivalent when **requesting issuance** using a test role `web` (purely to illustrate the contract, not a command for production):

```java
import java.util.Map;
import org.springframework.vault.support.VaultResponse;

VaultResponse issued = vaultTemplate.write(
        "pki/issue/web",
        Map.of(
                "common_name", "service.internal",
                "ttl", "1h"));
```

Response data from a certificate-issuance endpoint can include a **private key**. Never log `issued` or leak results into HTTP responses or monitoring. When using `opsForPki`, select the method matching your requirement and supported by your current Spring Vault version; the raw HTTP example above simply shows that **PKI roles and API paths** are completely different from KV logical keys.

**Certificate lifetimes differ from KV versions:** PKI certificates carry validity periods inside the X.509 certificate itself; some operations also carry lease info or separate revocation rules. Never treat KV v2 `metadata.version` as a certificate lifetime, and never use KV refresh schedules to drive certificate renewal plans.

## 7. Token, System APIs, and Dynamic Secrets: Do Not Misassign to KV

Not every `opsFor` group maps to a secrets engine. There are operation groups for the **Vault token API** and **Vault system API**:

```java
import org.springframework.vault.core.VaultTokenOperations;
import org.springframework.vault.core.VaultSysOperations;

VaultTokenOperations tokens = vaultTemplate.opsForToken();
VaultSysOperations sys = vaultTemplate.opsForSys();
```

- **`opsForToken()`**: operations on Vault tokens per the interface and granted permissions. This manages the **identity/session token** lifecycle, not reading a KV key or managing dynamic secret leases.
- **`opsForSys()`**: system tasks such as configuring/managing Vault components supported by the API. Usually requires dedicated admin permissions; business applications that only read secrets should never receive admin privileges.
- **Database dynamic secret**: a path like `database/creds/app-reader` is an endpoint where Vault generates leased credentials on read. When using the low-level API:

```java
import org.springframework.vault.support.VaultResponse;

VaultResponse credentials =
        vaultTemplate.read("database/creds/app-reader");

if (credentials == null || credentials.getData() == null) {
    throw new IllegalStateException(
            "Vault did not issue dynamic credentials");
}

// Process credentials.getData() per the database secrets engine contract.
// Lease ID/TTL must be managed separately if required by the workflow.
```

**Do not assume `opsForDatabase()` or `opsForLease()` exists in `VaultTemplate`.** If an engine lacks a dedicated facade in your version, call `VaultTemplate` using its official endpoint or use a lease issuance/monitoring mechanism like `SecretLeaseContainer` where appropriate.

With dynamic credentials, `lease_id`, `lease_duration`, and `renewable` govern refresh/renew/revoke planning. With KV v1/v2, reading a static secret typically does not issue a similar dynamic lease; the token used to access Vault has its own TTL and lifecycle. Choose APIs based on **data type and behavior**, not just because a variable is named `secret`.

## 8. Java Service Example Combining Two Facades Properly

An application might read database configuration from KV v2 and use Transit to encrypt another value. To avoid mixing semantics, the service below constructs each operations object from its corresponding mount:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.core.VaultTransitOperations;
import org.springframework.vault.support.VaultResponseSupport;

@Service
public class ApplicationVaultService {

    private final VaultKeyValueOperations kv2;
    private final VaultTransitOperations transit;

    public ApplicationVaultService(VaultTemplate vaultTemplate) {
        this.kv2 = vaultTemplate.opsForKeyValue(
                "secret", KeyValueBackend.KV_2);
        this.transit = vaultTemplate.opsForTransit("transit");
    }

    public DatabaseSecret loadDatabaseSecret() {
        VaultResponseSupport<DatabaseSecret> response =
                kv2.get("app/database", DatabaseSecret.class);

        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                    "Database configuration not found");
        }

        DatabaseSecret secret = response.getData();
        if (secret.username() == null || secret.username().isBlank()
                || secret.password() == null
                || secret.password().isBlank()) {
            throw new IllegalStateException(
                    "Database secret missing required fields");
        }
        return secret;
    }

    public String encryptReference(String plaintext) {
        if (plaintext == null || plaintext.isBlank()) {
            throw new IllegalArgumentException(
                    "Content to encrypt is invalid");
        }
        return transit.encrypt("app-key", plaintext);
    }

    public record DatabaseSecret(
            String username, String password) {
        @Override
        public String toString() {
            return "DatabaseSecret[REDACTED]";
        }
    }
}
```

Responsibilities are cleanly separated: `loadDatabaseSecret()` fetches the **logical key** `app/database` from KV v2; `encryptReference()` sends plaintext to the **Transit key** `app-key`. Both operations require a workload identity with appropriate capabilities, but they do not share a request schema. Never log sensitive inputs/outputs from either method.

**Operational note:** A DTO read from KV does not auto-update after secret rotation. Transit ciphertext and encryption key versions have their own semantics and do not refresh KV secrets. If the application needs refresh support, manage cache/TTL and rotation per data type.

## 9. Writing Policies for the **Actual API Path**

`opsFor...` facades simplify Java code, but Vault still enforces policies on HTTP endpoints. Example HCL policy for a workload that **only reads one KV v2 key and uses Transit key `app-key` to encrypt**:

```hcl
path "secret/data/app/database" {
  capabilities = ["read"]
}

path "transit/encrypt/app-key" {
  capabilities = ["update"]
}
```

If the service also needs to decrypt, grant permission on the corresponding endpoint:

```hcl
path "transit/decrypt/app-key" {
  capabilities = ["update"]
}
```

A workload dedicated to requesting certificates from PKI role `web` might need:

```hcl
path "pki/issue/web" {
  capabilities = ["update"]
}
```

To read dynamic credentials from database role `app-reader`:

```hcl
path "database/creds/app-reader" {
  capabilities = ["read"]
}
```

These policies are **examples separated by role**. Only combine capabilities that are genuinely needed on the same workload identity. `opsForToken()` and `opsForSys()` have their own endpoints/capabilities; never grant broad access to `auth/token/*` or `sys/*` just so an application can read KV. Vault tokens should be managed via workload authentication methods like Kubernetes Auth or AppRole rather than hardcoded in code.

For KV v2, listing keys uses `secret/metadata/...` and the `list` capability; reading contents uses `secret/data/...` and `read`. Picking the right facade does not replace granting permissions on the right path.

## 10. Handling Errors When Choosing the Wrong Operations

| Situation | Possible Symptom | Fix |
|---|---|---|
| Choosing `KV_1` for a KV v2 mount | Endpoint error, malformed JSON structure, or failure to extract secret | Verify mount version and select `KV_2` |
| Passing `secret/data/app/database` to `kv2.get()` | Path is malformed, key not found | Pass **`app/database`** as the logical key |
| Calling `opsForTransit("secret")` when `secret` is KV | Encrypt/decrypt endpoint does not exist | Use the actual Transit mount, e.g., `transit` |
| Transit key `app-key` does not exist yet | Vault rejects encrypt/decrypt request | Verify key configuration and engine policy |
| Invalid PKI role or CN/SAN | Issuance request denied | Check role, TTL, allowed domains, and CA configuration |
| Policy only grants `read`, but Transit requires `update` | Typically 403 error | Grant the right capability on the exact endpoint without wildcards |
| Invalid or expired token | Authentication/permission error | Check workload authentication/session lifecycle |
| Vault timeout, TLS error, 5xx | Connection exception or service error | Set timeouts, monitor, and apply bounded retries when appropriate |
| KV read succeeds, but required field is missing | DTO lacks expected values | Validate schema and fail closed; never use default credentials |
| Dynamic secret lease nearing expiration | Credentials become invalid later | Implement lease renew/reacquire and connection replacement |

Classify **facade configuration errors**, **data errors**, **policy/token errors**, and **infrastructure errors** right at the integration boundary. Never catch all exceptions and return `null` or convert 403 errors into "secret not found". When retrying operations with side effects like certificate issuance or key rotation/Transit operations, check whether the prior call may have succeeded before timing out; do not assume infinite retries are safe.

### Monitoring Without Leaking Secrets

You can measure operation name, engine category, latency, success/error class, and retry counts. Avoid logging full `VaultResponse` objects, sensitive plaintext/ciphertext, private keys, tokens, lease IDs, or certificate issuance payloads. If paths contain sensitive tenant/system names, use normalized labels (like `engine=kv2`, `operation=get`) instead of raw paths to prevent data leaks and high metric cardinality.

## 11. Integration Testing Practice

Use a dedicated test Vault or isolated Vault container. Never use real production credentials, encryption keys, or certificates in exercises. First identify mounts via your environment's administrative procedure; **only enable new mounts if they do not already exist** and you are authorized to do so. Reference CLI commands for two KV mounts:

```bash
# Run on a test Vault; skip commands for mounts that already exist.
vault secrets enable -path=legacy -version=1 kv
vault secrets enable -path=secret -version=2 kv

vault kv put -mount=legacy app/database \
  username=demo_user password=demo-only

vault kv put -mount=secret app/database \
  username=demo_user password=demo-only

vault kv get -mount=legacy app/database
vault kv get -mount=secret app/database
```

In Java, call `opsForKeyValue("legacy", KV_1)` and `opsForKeyValue("secret", KV_2)` to read the same logical key. Then deliberately select the wrong backend to confirm the system **reports an explicit error** instead of returning an empty DTO as if the read succeeded.

Transit/PKI/database exercises should **only be run if the test environment already has dedicated engines, keys, CAs, roles, and policies**. With Transit, encrypt a test string using a test key and decrypt it via the facade API; with PKI, test issuance against a test role and handle the certificate/private key safely. With database dynamic credentials, inspect lease metadata and refresh strategy rather than treating the data like static KV.

| Scenario | Expected Outcome |
|---|---|
| KV v1, `KV_1` on matching mount | Reads/writes by logical key; data has no KV v2 version wrapper |
| KV v2, `KV_2` on matching mount | Reads DTO from logical key; facade handles `data` layer |
| Mismatched KV backend | Endpoint/contract error is detected rather than silently ignored |
| `kv2.get("secret/data/app/database")` | Test catches wrong path usage and corrects to `app/database` |
| Valid Transit mount/key | `encrypt` returns ciphertext, `decrypt` restores test plaintext |
| Missing Transit key or missing `update` ACL | Error is classified without logging sensitive payloads |
| PKI issue with valid role | Receives certificate per test policy; private key never appears in logs |
| Database dynamic credentials | Separates credential data and lease metadata; checks TTL/renewability |
| Token has only KV `read` | Reads granted key; does not automatically gain Transit/PKI/sys access |
| Vault 403/404/timeout | Application layer properly classifies permissions, missing endpoints, and infra errors |
| Inspect audits and metrics | No secrets, ciphertext, private keys, tokens, or lease IDs exposed |

**Unit tests** can mock `VaultTemplate`/facades to verify operation selection, logical keys, validation, and error classification. **Integration tests** against a real test Vault are necessary to verify mount versions, endpoints, serializers, ACLs, and live responses. Instantiating a Java facade cleanly in a unit test does not guarantee the engine or role is configured in Vault.

## 12. Common Misconceptions

**"Every engine has its own `opsFor...`."** No. Some tasks use built-in facades (KV, Transit, PKI), some use Vault token/sys operations, and others use the direct API or lease lifecycle containers.

**"`opsForKeyValue` auto-detects KV v1/v2 mounts."** When passing `KeyValueBackend`, the caller must pick the right backend; if a mount type changes, update configuration accordingly.

**"Paths passed to KV facades are identical to `VaultTemplate.read()` paths."** No. Facades take the mount at construction and the logical key in `get/put`; `VaultTemplate.read()` takes a relative API path.

**"Transit also stores `username/password` pairs."** Transit specializes in cryptographic operations and encryption key management; KV stores key/value data. Do not read ciphertext as a KV secret.

**"You can use `opsForSys()` to solve any permission error."** System operations belong to a separate administrative scope. Policy errors require fixing paths/capabilities following least privilege.

**"Token TTL and dynamic secret leases are the same as KV versions."** These are three distinct concepts: tokens authenticate workloads, dynamic secrets have renewable/revocable leases, and KV v2 has version history.

**"Using a facade automatically handles all errors and log security."** Facades cover common endpoint contracts; the application must still validate fields, handle `null`/exceptions, track leases, and keep sensitive data out of logs.

## Self-Check Questions

1. For a KV v2 mount named `secret` and logical key `app/database`, why should you use `opsForKeyValue("secret", KV_2).get("app/database")`?
2. When migrating from KV v1 to KV v2, what must be verified and updated in code and policies?
3. Which facade should be used to encrypt text with Transit key `app-key`? Why not use `opsForKeyValue`?
4. Why shouldn't PKI issuance and database dynamic credentials be treated as reading/writing a KV key?
5. How do `opsForToken()` and `opsForSys()` differ from operation groups tied to secrets engines?
6. Can a workload with only `read` on `secret/data/app/database` automatically issue certificates or encrypt with Transit?
7. When a facade is created successfully but an operation returns 404/403, what should you check?
8. Why are integration tests with a real Vault still required even when unit tests verify typed operations?

**Reference Hints:** Choose the facade by engine and operation: **KV v1/v2 → `opsForKeyValue`**, **Transit → `opsForTransit`**, **PKI → `opsForPki`**; tokens and system tasks use dedicated groups; dynamic secrets may need `VaultTemplate.read()` and lease management mechanisms. Mounts, backend versions, logical keys, API paths, and policies must align. Data validation, exception handling, logging hygiene, and integration testing remain the Java application's responsibility.
