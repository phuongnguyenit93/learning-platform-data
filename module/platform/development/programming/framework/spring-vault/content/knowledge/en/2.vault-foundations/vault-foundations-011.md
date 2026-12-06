# Roles of the CLI, HTTP API, and Java library when working with HashiCorp Vault

A Java application may read secrets using **Spring Vault**, while an operator runs `vault kv get`, and an integration script sends an HTTP request `GET /v1/...`. All three approaches talk to **HashiCorp Vault**, yet sit at different levels of abstraction: the **CLI** is convenient for operations and diagnostics, the **HTTP API** is the foundational protocol, and the **Spring Vault Java library** integrates Vault into the application lifecycle with authentication, session/token handling, data mapping, and error handling.

The key is not picking “which approach is better,” but knowing **which interface suits each task** and **never mixing up paths, data formats, or security responsibilities** when moving between them. For instance, in KV v2, the CLI automatically inserts `data/` into the underlying API, whereas calling `VaultTemplate.read(...)` directly requires passing the exact logical API path; with `opsForKeyValue(..., KV_2)`, Spring Vault handles that detail for you.

This lesson belongs to the **Vault Foundations** chapter of **Spring Vault**. Examples use Java, KV secrets, workload authentication, least-privilege policies, token/lease lifecycles, Transit encryption, and PKI to build a foundation for error handling, observability, and integration testing.

## 1. Learning objectives

After completing this lesson, you can:

1. Explain the roles and responsibility boundaries of the **Vault CLI**, **Vault HTTP API**, **Spring Vault**, and, where relevant, **Spring Cloud Vault**.
2. Map the same operation across CLI commands, HTTP methods/URLs, and Java calls.
3. Distinguish server URL, `/v1/` prefix, mount path, engine API path, and relative secret path.
4. Understand why KV v2, Database dynamic credentials, Transit, and PKI do not share the same endpoint structure.
5. Configure `VaultTemplate` around HTTPS, workload authentication, and ACL policies rather than hardcoded root tokens.
6. Understand the differences among raw HTTP API JSON responses, `VaultResponse`, and specialized operations.
7. Run integration tests and troubleshoot issues via a CLI → HTTP API → Java comparison workflow without exposing secrets.

## 2. Three interfaces, one Vault server

```mermaid
flowchart LR
    O["Operator / SRE"] --> CLI["Vault CLI\nvault kv get / vault status"]
    T["Integration tool / Script"] --> HTTP["HTTP client\ncurl / REST"]
    J["Java application"] --> SV["Spring Vault\nVaultTemplate"]
    CLI --> API["Vault HTTP API\n/v1/..."]
    HTTP --> API
    SV --> API
    API --> AUTH["Auth + token + ACL"]
    AUTH --> SE["Secrets engines\nKV / Database / Transit / PKI"]
```

| Interface | Typical user | Strengths | Limitations and responsibilities |
|---|---|---|---|
| **Vault CLI** | SRE, security, developers in a lab | Task-oriented commands, admin and status checks | Not suitable for embedding batches of admin shell commands inside a Java service |
| **HTTP API** | Integration tools, scripts, multi-language clients | Transparent protocol; method, URL, headers, and payload are explicit | Must manually handle encoding, tokens, timeouts, responses, errors, and lifecycle without a library |
| **Spring Vault** | Java/Spring applications | Integrates `VaultTemplate`, `ClientAuthentication`, session manager, and engine operations | Does not replace ACLs, TLS, secret lifecycles, or application security policies |
| **Spring Cloud Vault** | Spring apps using Vault as a configuration source | Integrates secrets into Spring configuration loading and property sources | Serves a different goal from programmatic `VaultTemplate` usage; configuration varies by version |

**Both the CLI and Spring Vault ultimately call the Vault API.** They carry no special privileges simply by being HashiCorp's CLI or a Java library. Vault still authenticates the token and enforces policies on the requested endpoint.

## 3. Distinguishing server URL, API prefix, mount, and relative path

Suppose Vault runs at `https://vault.example.internal:8200`; KV v2 is mounted at `apps/kv/`; and the key to read is `catalog/config`.

```text
Vault base URL       https://vault.example.internal:8200
HTTP API prefix      /v1/
KV mount path        apps/kv/
KV v2 API segment    data/
Secret relative path catalog/config

Final HTTP URL:
https://vault.example.internal:8200/v1/apps/kv/data/catalog/config
```

Interpreted layer by layer:

| Component | Example | Where does it appear? |
|---|---|---|
| **Server URL** | `https://vault.example.internal:8200` | Client/CLI configuration |
| **HTTP prefix** | `/v1/` | Vault HTTP request URL |
| **Mount path** | `apps/kv` | Identifies the secrets engine instance |
| **KV v2 operation** | `data/` | KV v2 API endpoint for reading/writing data |
| **Relative path** | `catalog/config` | Secret name inside the mount |
| **ACL path** | `apps/kv/data/catalog/config` | Policy stanza path, **without** `/v1/` |

Not every engine uses `data/`. Database uses endpoints like `creds/`, Transit uses `encrypt/`, and PKI uses `issue/`. What comes **after the mount** depends on the engine's API contract.

### A common mistake across all three interfaces

```text
KV v2 CLI:
  mount: apps/kv
  key:   catalog/config

Low-level VaultTemplate.read(...):
  path:  apps/kv/data/catalog/config

Spring Vault KV operations:
  mount: apps/kv, backend KV_2
  key:   catalog/config
```

If you put `data/` into the key passed to `VaultKeyValueOperations.get(...)`, or prepend `/v1/` to `VaultTemplate.read(...)`, you easily produce requests targeting the wrong path.

## 4. Vault CLI: operational tool and hypothesis checker

The **Vault CLI** is Vault's command-line interface. It is handy when operators need to inspect server status, mount lists, token permissions, lab secrets, or configured roles. It also helps determine **whether an issue lies in Vault infrastructure or the Java integration**.

Bash shell example:

```bash
export VAULT_ADDR="https://vault.example.internal:8200"
export VAULT_CACERT="/etc/company/certs/company-ca.pem"

# Check Vault status and HA role.
vault status

# Inspect mounts, engine types, and versions.
vault secrets list -detailed

# Check current CLI token capabilities on the actual API path.
vault token capabilities apps/kv/data/catalog/config
```

In a lab, the CLI also simplifies KV v2 operations:

```bash
vault kv put -mount=apps/kv catalog/config username=demo
vault kv get -mount=apps/kv catalog/config
vault kv metadata get -mount=apps/kv catalog/config
vault kv list -mount=apps/kv catalog
```

Here `-mount=apps/kv` explicitly specifies the **mount path**; `catalog/config` is the **relative path**, excluding `apps/kv/data/`.

### The CLI does not waive security requirements

- The CLI must connect over HTTPS and trust Vault's CA like any other client. Never use flags that skip certificate verification to work around TLS errors.
- The token used with the CLI must have appropriate permissions. **Root tokens are inappropriate** for verifying a workload's least-privilege policy.
- Secret-writing commands can enter shell history; run them only with **dummy data** in labs or use organization-approved input/secret-protection mechanisms.
- Administrative commands such as enabling mounts, editing policies, changing auth roles, or sealing Vault have operational impact; never embed them into application startup scripts to “auto-fix” errors.

**Best role of the CLI in development:** verify mount paths, server status, auth roles, policies, and API path values before configuring Java. The CLI never replaces testing with the **actual workload token**.

## 5. HTTP API: the foundational protocol and exact contract

Vault's HTTP API uses URLs prefixed with `/v1/`. A typical request includes:

- **HTTP method:** `GET`, `POST`, `DELETE`, or the endpoint's expected method.
- **URL path:** `/v1/<mount>/<endpoint>`.
- **Vault token:** usually in the `X-Vault-Token` header for authenticated endpoints.
- **Namespace (if supported by deployment):** e.g., the `X-Vault-Namespace` header.
- **Payload:** JSON for many write or login operations.
- **Response:** HTTP status, JSON body, token/lease metadata, and payload data.

Example KV v2 read:

```http
GET /v1/apps/kv/data/catalog/config
X-Vault-Token: <VAULT_TOKEN>
```

Example KV v2 write:

```http
POST /v1/apps/kv/data/catalog/config
X-Vault-Token: <VAULT_TOKEN>
Content-Type: application/json

{
  "data": {
    "username": "demo"
  }
}
```

**Note:** the KV v2 write payload wraps fields inside `data`, whereas the KV v1 API uses a different contract. Calling the API with `curl` gives full visibility and control, yet requires choosing the right endpoint, capability, JSON shape, timeout, and response parsing yourself.

### Using curl carefully

```bash
# Request illustration only; use a test token and secure credential delivery.
curl --silent --show-error \
  --cacert "$VAULT_CACERT" \
  --header "X-Vault-Token: $VAULT_TOKEN" \
  "$VAULT_ADDR/v1/apps/kv/data/catalog/config"
```

Never put real tokens into documentation, public scripts, or logs. On shared machines, shell variables, headers, and command lines carry exposure risks; use your environment's approved client/secret injection mechanisms. **Never print responses containing plaintext secrets to shared terminals or pipeline logs.**

### The HTTP API prefix is not the KV version

`/v1/` still appears when using KV v2. `v1` here is the **HTTP API version prefix**, whereas `KV_2` is the **secrets engine API version**. They operate at two different layers.

## 6. Comparing the same KV operation across CLI, HTTP, and Java

With KV v2 at `apps/kv/` and key `catalog/config`:

| Purpose | CLI | HTTP API | Spring Vault |
|---|---|---|---|
| Read data | `vault kv get -mount=apps/kv catalog/config` | `GET /v1/apps/kv/data/catalog/config` | `opsForKeyValue("apps/kv", KV_2).get("catalog/config")` |
| Write data | `vault kv put -mount=apps/kv catalog/config username=demo` | `POST /v1/apps/kv/data/catalog/config` with JSON `data` | `opsForKeyValue("apps/kv", KV_2).put("catalog/config", map)` |
| Read metadata | `vault kv metadata get -mount=apps/kv catalog/config` | `GET /v1/apps/kv/metadata/catalog/config` | Use metadata-supporting KV operations per library version |
| List keys | `vault kv list -mount=apps/kv catalog` | `LIST /v1/apps/kv/metadata/catalog` or `GET ?list=true` | Use corresponding list operations |
| Check permissions | `vault token capabilities apps/kv/data/catalog/config` | Token capabilities API | Use client or test the authorized operation directly |

Across all three interfaces, a typical KV v2 read policy is:

```hcl
path "apps/kv/data/catalog/config" {
  capabilities = ["read"]
}
```

If the application needs `list`, the ACL must grant `list` on the corresponding **`metadata/`** endpoint. `read` on `data/` does not automatically grant `list` on `metadata/`.

## 7. Reading responses: API JSON does not immediately match Java objects

A KV v2 HTTP API response typically has an outer `data` wrapper holding both the secret's `data` map and version `metadata`:

```json
{
  "lease_id": "",
  "lease_duration": 0,
  "renewable": false,
  "data": {
    "data": {
      "username": "demo"
    },
    "metadata": {
      "version": 1
    }
  }
}
```

Fields to distinguish:

| Field | Meaning | Is it a newly issued credential? |
|---|---|---|
| `data.data.username` | Secret value stored in KV | No, just stored data |
| `data.metadata.version` | KV v2 data revision number | No |
| Empty `lease_id` | Standard KV does not issue dynamic secret leases | No |
| `lease_duration=0` | No secret lease TTL under this dynamic model | Does not mean KV has “expired” |

When using low-level `VaultTemplate.read("apps/kv/data/catalog/config")`, `VaultResponse.getData()` represents the outer `data` object, meaning it may still contain nested `data` and `metadata` structures. With `VaultKeyValueOperations` properly configured for `KV_2`, the library unwraps the KV v2 envelope and exposes the secret data map through the KV operations response.

Do not copy KV v2 JSON parsing logic directly onto specialized `VaultResponse` callers without considering the client's abstraction level.

## 8. Authentication: CLI, HTTP, and Java all need a Vault identity

Production applications should obtain tokens via **workload authentication**, such as Kubernetes auth, AppRole, or JWT/OIDC according to deployment standards. Successful authentication only establishes a session/token; **ACL policies** govern permissions per API path.

```mermaid
sequenceDiagram
    participant W as Java Workload
    participant A as Vault auth method
    participant V as Vault API
    participant K as KV v2
    W->>A: Login with workload credentials + auth role
    A-->>W: Vault token + TTL/policies
    W->>V: GET /v1/apps/kv/data/catalog/config + token
    V->>V: Verify token and ACL path
    alt Permitted read
        V->>K: Read secret
        K-->>W: Permitted data
    else Missing capability
        V-->>W: 403 permission denied
    end
```

### Kubernetes auth at the HTTP level

If the auth method is mounted at `auth/k8s/`, the login endpoint is:

```http
POST /v1/auth/k8s/login
Content-Type: application/json

{
  "role": "catalog-api",
  "jwt": "<SERVICE_ACCOUNT_JWT>"
}
```

The response contains `auth.client_token`, `auth.lease_duration`, `auth.renewable`, and policy details. **Never log raw JWTs or client tokens.** A Vault Kubernetes auth role can bind ServiceAccounts, Kubernetes namespaces, audiences, and other constraints; an auth role is neither an ACL policy nor a Database secrets role.

### How does Java handle authentication?

Spring Vault provides the **`ClientAuthentication`** interface and implementations for multiple auth methods. Rather than sending login JSON manually in every business class, applications configure the appropriate authentication method and let the session manager supply tokens to `VaultTemplate`.

This does not eliminate credential protection: JWTs, Role ID/Secret IDs, or tokens must still come from securely managed environment sources. **Never hardcode root tokens** just to make Java examples “work.”

## 9. How do Spring Vault and Spring Cloud Vault differ?

**Spring Vault** is the Java library for programmatic interaction with the Vault API. Core abstractions include:

| Component | Role |
|---|---|
| `VaultEndpoint` | Vault server address and client-side endpoint settings |
| `ClientAuthentication` | How the application acquires a Vault token |
| Session manager | Supplies tokens for requests; lifecycle varies by implementation/config |
| `VaultTemplate` | Central client for reading/writing API paths and acquiring engine operations |
| `VaultKeyValueOperations` | Operations following KV v1/KV v2 semantics |
| `VaultResponse` | Generic response wrapper holding data and metadata when present |
| `SecretLeaseContainer` | Assists with lease lifecycle management for properly registered secrets |

**Spring Cloud Vault** integrates Vault into the Spring Cloud/Spring Boot ecosystem as a configuration/property source. It is useful when an application wants to load configuration from Vault at startup and manage properties using framework conventions.

The two tools are related but **not the same**:

- When you need to programmatically **call Transit, read a KV key on business demand, issue Database credentials, or manage PKI**, Spring Vault and `VaultTemplate` are typically the starting point.
- When you need to **inject Vault configuration keys into the Spring Environment**, Spring Cloud Vault may be the better fit.
- A project may use both, yet must align endpoint, namespace, TLS, auth, and lifecycle settings; never assume a manually instantiated `VaultTemplate` inherits every setting from another component.

Spring Cloud Vault configuration syntax and engine integrations evolve across Spring Cloud/Spring Boot releases. In real projects, consult documentation for your exact project version rather than copying settings from another release.

## 10. Java: reading KV v2 safely with `VaultTemplate`

Assume the application has a `VaultTemplate` bean configured with HTTPS, appropriate CA trust, and workload-based `ClientAuthentication`. A service that only reads secrets can be written as:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class CatalogConfigurationReader {

    private final VaultKeyValueOperations kv;

    public CatalogConfigurationReader(VaultTemplate vaultTemplate) {
        this.kv = vaultTemplate.opsForKeyValue("apps/kv", KeyValueBackend.KV_2);
    }

    public String readUsername() {
        VaultResponse response = kv.get("catalog/config");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Catalog configuration not found");
        }

        Object value = response.getData().get("username");
        if (!(value instanceof String)) {
            throw new IllegalStateException("Invalid username field");
        }
        return (String) value;
    }
}
```

Points to remember:

1. `"apps/kv"` is the **mount path**, not a full URL.
2. `KeyValueBackend.KV_2` indicates the KV backend uses APIs with `data/` and `metadata/`.
3. `kv.get("catalog/config")` takes the **relative path**, without `/v1/`, `apps/kv/`, or `data/`.
4. The library receives the HTTP response and unwraps it according to the chosen operations.
5. The service **never logs the full response** because it can contain secrets.

If the token lacks `read` on `apps/kv/data/catalog/config`, Vault rejects the operation even though the Java class compiles and the TLS connection succeeds.

### When to use low-level `VaultTemplate.read(...)`?

When calling an endpoint directly without specialized operations, pass Vault's internal API path:

```java
VaultResponse raw =
        vaultTemplate.read("apps/kv/data/catalog/config");
```

`VaultTemplate` adds the HTTP API prefix automatically; never pass `"v1/apps/kv/data/catalog/config"`. With KV v2, the low-level response retains the endpoint's wrapper structure, so for pure KV data access, `VaultKeyValueOperations` is usually clearer.

## 11. Java: requesting Database credentials on demand

Not every Vault `GET` request means “reading pre-existing data.” For example, the Database secrets engine exposes:

```http
GET /v1/database/creds/reporting
X-Vault-Token: <VAULT_TOKEN>
```

This endpoint can create a new database account for role `reporting`, returning username/password **and a lease**:

```json
{
  "lease_id": "database/creds/reporting/EXAMPLE_LEASE",
  "lease_duration": 1200,
  "renewable": true,
  "data": {
    "username": "v-reporting-demo",
    "password": "EXAMPLE_ONLY"
  }
}
```

API-level Java code:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class ReportingCredentialRequester {

    private final VaultTemplate vaultTemplate;

    public ReportingCredentialRequester(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public VaultResponse requestNewCredential() {
        VaultResponse response = vaultTemplate.read("database/creds/reporting");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Vault did not issue credentials");
        }
        if (response.getLeaseId() == null || response.getLeaseId().isBlank()) {
            throw new IllegalStateException("Dynamic credential is missing lease ID");
        }

        // Pass response to a protected lifecycle-management component.
        // Never log passwords, tokens, or the full VaultResponse.
        return response;
    }
}
```

This is **strictly an issuance request example**—it does not handle refresh/renew/reissue or updating connection pools. Calling this endpoint on every incoming user HTTP request can create excessive credentials and leases; a proper lifecycle strategy is required.

Comparison:

| Call | Typical effect | Lifecycle management type |
|---|---|---|
| `kv.get("catalog/config")` | Reads stored KV data | Versions, rotation, and caching per policy |
| `vaultTemplate.read("database/creds/reporting")` | May issue a new Database credential | Lease ID, TTL, renew/reissue/revoke, and connection pool |

## 12. Transit and PKI: each engine has its own API contract

Other engines do not use KV v2 API paths:

| Purpose | Illustrative Vault CLI | HTTP API | Typically required capability |
|---|---|---|---|
| Encrypt with Transit key `payment-key` at `crypto/` | `vault write crypto/encrypt/payment-key plaintext=...` | `POST /v1/crypto/encrypt/payment-key` | `update` |
| Request certificate via PKI role `service-client` at `certs/` | `vault write certs/issue/service-client common_name=...` | `POST /v1/certs/issue/service-client` | `update` |
| Read KV v2 at `apps/kv/` | `vault kv get -mount=apps/kv catalog/config` | `GET /v1/apps/kv/data/catalog/config` | `read` |
| Request Database credentials at `database/` | `vault read database/creds/reporting` | `GET /v1/database/creds/reporting` | `read` |

### Transit HTTP example

```http
POST /v1/crypto/encrypt/payment-key
X-Vault-Token: <VAULT_TOKEN>
Content-Type: application/json

{
  "plaintext": "SGVsbG8="
}
```

`plaintext` here is illustrative data encoded in **base64** per the Transit API contract. It is neither a Database password nor a secret key returned directly to Java. The response contains ciphertext and key-version metadata; policies must restrict which endpoints/keys can be used for encryption. Never log sensitive plaintext or ciphertext if data governance forbids it.

### PKI HTTP example

```http
POST /v1/certs/issue/service-client
X-Vault-Token: <VAULT_TOKEN>
Content-Type: application/json

{
  "common_name": "service.lab.example",
  "ttl": "1h"
}
```

The PKI role must be configured to allow the requested domain, TTL, and certificate attributes. Do not assume every PKI certificate follows Database credential lease semantics; manage `NotBefore`, `NotAfter`, and certificate revocation/validation via PKI mechanisms.

In Spring Vault, prefer specialized operations supported by your library version; if using low-level `VaultTemplate.write(...)`, pass the **exact API path and JSON body**. Never insert KV's `data/` into Transit or PKI paths.

## 13. Access permissions: interfaces do not grant extra capabilities

Vault ACLs evaluate requests by **API path**, not by whether the request came from the CLI, curl, or Java. For a Catalog application that only needs to read KV and encrypt via Transit:

```hcl
path "apps/kv/data/catalog/config" {
  capabilities = ["read"]
}

path "crypto/encrypt/payment-key" {
  capabilities = ["update"]
}
```

This policy does not permit:

- Reading `apps/kv/data/billing/config`.
- Listing keys under `apps/kv/metadata/catalog`.
- Decrypting via `crypto/decrypt/payment-key`.
- Issuing certificates at `certs/issue/service-client`.
- Administering mounts, policies, or auth roles.

With the workload's token:

```bash
vault token capabilities apps/kv/data/catalog/config
vault token capabilities crypto/encrypt/payment-key
vault token capabilities apps/kv/data/billing/config
```

Never test with a root token and conclude the application holds equivalent permissions. If using Vault namespaces in a supported deployment, keep **namespace + token + mount path** consistent across all three interfaces.

## 14. Token TTL differs from lease TTL: the library does not do everything automatically

Spring Vault can use a session manager to maintain the **Vault token** per configuration, while a **dynamic secret lease** has a separate lifecycle.

```text
ClientAuthentication
    |
    v
Vault token + token TTL
    |
    v
VaultTemplate --> Database creds endpoint
                     |
                     v
              Dynamic credential
              lease_id + lease_duration + renewable
                     |
              Renew / reissue / revoke
```

| Issue | Relevant interface/handling |
|---|---|
| Token expired | Auth API, session manager, or re-login |
| Secret lease nearing expiration | Lease lifecycle manager / `SecretLeaseContainer` or custom logic |
| KV key rotated | Read new version, update cache and application |
| Database credential changed | Receive new secret, rotate connection pool, handle old lease |
| PKI certificate nearing expiration | Reissue/renew via PKI mechanism; update connections/certificates |

**Renewing a Vault token does not automatically renew Database leases.** Also do not assume every response from `VaultTemplate.read(...)` is automatically registered with `SecretLeaseContainer` for renewal. Leased secret management must be explicitly configured and tested against real application behavior.

## 15. TLS, timeouts, retries, and logging: cross-cutting requirements

| Topic | CLI | Manual HTTP API | Spring Vault |
|---|---|---|---|
| **TLS** | `VAULT_ADDR=https://...`, proper CA trust | HTTP client verifies CA, SAN, and TLS version | JVM truststore/SSL context for client, HTTPS endpoint |
| **Token** | CLI session uses environment token | `X-Vault-Token` header when endpoint requires it | `ClientAuthentication` and session manager |
| **Timeout** | Per CLI configuration | Manually set connection/read timeouts | Configure HTTP client, timeouts, and pool resources |
| **Retry** | Operator-initiated | Script must classify errors itself | Requires operation-appropriate retry policy |
| **Secret data** | Never print to logs/tickets | Never dump sensitive bodies/headers | Never log `VaultResponse`, tokens, or payload-bearing exceptions |
| **Observability** | `vault status`, `vault token capabilities` | Status/headers/request ID when available | Sanitized business logs, metrics/tracing, and Vault audits |

### Exercise extra caution with retries

A KV read call is normally an observational operation, whereas `GET /database/creds/reporting` **can create a new credential**. A retry triggered by a dropped connection after Vault already processed the request can create extra credentials and leases. Similarly, `POST` writes, certificate issuance, and Transit operations carry specific semantics.

Therefore:

1. Automatically retry only when you understand the endpoint's **idempotency and side effects**.
2. Use timeouts, backoff, and bounded attempt counts; avoid infinite retry loops.
3. If a response is lost after the request was processed, do not assume a retry is a “no-op.”
4. Monitor credential issuance counts, leases, rotation results, and backend state changes.
5. For persistent `403` errors due to missing permissions, never retry endlessly; fix policies, roles, or tokens through proper processes.

### Error-handling sequence

```mermaid
flowchart TD
    A["Error from CLI, HTTP, or Java"] --> B{"DNS / TLS / connection?"}
    B -->|Yes| C["Fix endpoint, trust, network"]
    B -->|No| D{"Vault sealed / uninitialized?"}
    D -->|Yes| E["Recover Vault infrastructure"]
    D -->|No| F{"401/403 or login error?"}
    F -->|Yes| G["Check auth, token, policies"]
    F -->|No| H{"404 or bad data?"}
    H -->|Yes| I["Check mount, API version, path"]
    H -->|No| J["Check engine/backend and lifecycle"]
```

Not every HTTP status can be interpreted from a single number alone: a `503` from Vault health when sealed differs from a load balancer `503`; a `404` may stem from a wrong mount/secret or a nonexistent key version.

## 16. Choosing the right interface for real work

| Task | Preferred interface | Why? |
|---|---|---|
| Check whether Vault is sealed or standby | CLI or HTTP health | Observes server state independently of business code |
| Enable KV mount, verify policy in a lab | CLI | Clear for operators; requires admin privileges |
| Debug KV v2 URL/method/payload | HTTP API or controlled curl | Shows the exact API contract being sent |
| Java app reading KV v2 keys | Spring Vault `VaultKeyValueOperations` | Avoids manually assembling `data/` and parsing JSON envelopes |
| Java calling an API without specialized operations | `VaultTemplate.read/write` by endpoint | Uses client/session while still requiring API contract knowledge |
| Managing leased Database credentials | Spring Vault + lifecycle integration | Tokens and leases need separate tracking; update DataSource |
| Loading Vault config into Spring Environment | Spring Cloud Vault | Property source / config integration |
| Cross-checking workload authorization errors | CLI capabilities + Vault audit + Java logs | Separates policy/path issues from code and TLS bugs |
| End-to-end testing | CLI/HTTP to provision & verify, Java to run real flows | Tests both the Vault contract and application behavior |

In production, administrative changes should flow through controlled workflows or Infrastructure as Code. Never embed `vault policy write`, `vault secrets enable`, `vault operator init`, or similar commands into service runtimes simply because Java can invoke shell processes.

## 17. Practice: aligning CLI → HTTP → Java in a Vault lab

**Prerequisites:** An initialized/unsealed Vault lab, proper HTTPS connectivity, and a least-privilege test token. KV v2 is mounted at `lab/kv/` or you have permission to create it. Use **dummy values** only.

### Step A — Verify mount and data via CLI

```bash
vault status
vault secrets list -detailed

# Run only if lab/kv does not exist yet and mounting in the lab is permitted.
vault secrets enable -path=lab/kv -version=2 kv

vault kv put -mount=lab/kv demo/service username=lab-user
vault kv get -mount=lab/kv demo/service
```

Running `vault secrets enable` on an existing mount is unnecessary; if the mount already exists, confirm it is KV v2 and skip the enable step.

### Step B — Write a policy with the exact API path

Create the policy in the lab:

```hcl
path "lab/kv/data/demo/service" {
  capabilities = ["read"]
}
```

Load the policy from an authorized lab admin session, issue a workload test token, and check:

```bash
vault token capabilities lab/kv/data/demo/service
vault token capabilities lab/kv/data/other/service
```

Expect the token to read `demo/service` only and be denied on out-of-scope paths. If the token carries extra Identity policies or additional grants, evaluate effective capabilities rather than reading a single policy file.

### Step C — Verify the HTTP API

```http
GET /v1/lab/kv/data/demo/service
X-Vault-Token: <VAULT_TOKEN>
```

Confirm the response includes `data.data.username=lab-user` and version metadata. Never print tokens or real secret responses to pipeline logs. Deliberately test an unauthorized path in the lab to observe the API error without fixing it using a root token.

### Step D — Verify Spring Vault

In a Java application configured with the lab's endpoint, TLS, and authentication:

```java
VaultResponse response = vaultTemplate
        .opsForKeyValue("lab/kv", KeyValueBackend.KV_2)
        .get("demo/service");
```

Confirm `response.getData().get("username")` matches the dummy value written earlier, and that an unprivileged token cannot read keys outside its policy. Then test reading via the low-level API:

```java
VaultResponse raw = vaultTemplate.read("lab/kv/data/demo/service");
```

Explain why `get(...)` and `read(...)` take different paths and how the KV v2 JSON envelope is handled. Never log the full response.

### Step E — Final reference table

| Question | Answer |
|---|---|
| CLI command to read the secret? | `vault kv get -mount=lab/kv demo/service` |
| HTTP endpoint? | `GET /v1/lab/kv/data/demo/service` |
| Policy path? | `lab/kv/data/demo/service` |
| Spring KV operations mount? | `lab/kv` with `KeyValueBackend.KV_2` |
| Spring KV operations key? | `demo/service` |
| Spring raw `VaultTemplate.read(...)` path? | `lab/kv/data/demo/service` |
| Who adds the `/v1/` HTTP prefix for Java? | The HTTP client beneath Spring Vault |
| Are tokens and leases automatically identical? | No. They have separate lifecycles |

**Completion criteria:** you can explain and reproduce the exact same KV read across all three interfaces; verify token capabilities properly; distinguish JSON responses from Spring operations; and explain why a Java error can stem from TLS, auth, policy, mount, or API structure.

## 18. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| “The CLI and Java have different permissions because one is an admin tool.” | Permissions are governed by token/Identity, policies, and API paths |
| “`vault kv get -mount=apps/kv catalog/config` equals raw `read("apps/kv/catalog/config")`.” | KV v2 raw API requires `data/` |
| “`VaultTemplate.read(...)` needs the `v1/` prefix.” | The HTTP prefix is managed by the client; pass the logical API path |
| “`KV_2` means endpoints begin with `/v2/`.” | KV version is not the HTTP API prefix |
| “`read` is always side-effect free.” | Database dynamic `creds/` can issue a new credential |
| “Having `VaultTemplate` automatically renews all leases.” | Secret lifecycles require explicit configuration/management |
| “Enabling Spring Cloud Vault automatically configures namespace/TLS for every `VaultTemplate` call.” | Settings must be verified on the actual client in use |
| “If CLI with a root token can read it, the workload can too.” | Must verify with the workload's own token and policies |
| “Disabling hostname verification is a valid way to fix PKIX errors.” | Fix the CA/chain/SAN and trust configuration instead |
| “Retrying a credential-issuance request endlessly is safe.” | It can create additional backend accounts and leases |

## 19. Key takeaway

The **Vault CLI** helps operators administer Vault and verify state; the **HTTP API** defines the exact endpoint contract; **Spring Vault** brings that API into Java applications via `ClientAuthentication`, the session manager, `VaultTemplate`, and engine-specific operations. **Spring Cloud Vault** adds integration with Vault as a Spring configuration source. All of them remain bound by the same authentication, authorization, and TLS security rules.

When moving from CLI/HTTP to Java, keep the layers distinct: **server URL → `/v1/` → mount path → engine endpoint → relative path**. For KV v2, prefer `opsForKeyValue(..., KeyValueBackend.KV_2)`; for low-level APIs, pass the exact logical path. For dynamic credentials, track both **lease TTL** and rotation; for Transit/PKI, follow each engine's API contract. Verifying via CLI and HTTP in a lab, testing with actual workload tokens, and never logging secrets or tokens form the basis of safe, maintainable Spring Vault applications.
