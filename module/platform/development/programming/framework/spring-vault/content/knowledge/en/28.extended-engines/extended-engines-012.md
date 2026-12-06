# Choosing Dedicated Abstractions or Controlled HTTP Requests

**Chapter:** Extended Engines  
**Module:** SPRING_VAULT

## 1. The Problem: When Should You Use Spring Vault's Dedicated APIs?

A Java application integrating with HashiCorp Vault typically starts with `VaultTemplate` or the `VaultOperations` interface. When working with **KV secrets**, **Transit encryption**, **PKI**, tokens, response wrapping, and several other engines, Spring Vault offers **dedicated abstractions**: Java interfaces that understand each engine's concepts and data structures. However, Vault has more secrets engines and newer endpoints than any running version of Spring Vault covers. In those situations, the application may need to call the **HTTP API in a controlled way**.

The design question is not merely *how do we send a request to Vault?*, but rather:

- How do we ensure the exact **mount path**, HTTP method, API version, and request/response structure?
- Can we reuse Spring Vault's existing **workload authentication**, token/session management, and TLS setup?
- Who is responsible for JSON mapping, data validation, error handling, and **lease** management?
- How do we keep Vault ACLs minimal when adding support for another engine or endpoint?
- How do we test the integration without depending completely on a production Vault cluster?

This lesson helps you choose and implement cleanly between **dedicated abstractions** and **controlled HTTP requests** in the *Extended Engines* chapter, connecting across SPRING_VAULT topics: `VaultTemplate` access, workload auth, KV, tokens/leases, Transit, PKI, errors, monitoring, and integration testing.

**After this lesson, you will:**

1. Recognize the groups of dedicated APIs Spring Vault already provides.
2. Make decisions based on API coverage, versions, permissions, and operational needs.
3. Write code to read secrets via `VaultKeyValueOperations` and via `VaultOperations.read` with proper semantics.
4. Use `VaultOperations.doWithSession` when you need control over HTTP methods/headers or specialized endpoints.
5. Build a small Java adapter that governs paths/responses, TTLs, retries, logs, and access permissions.

## 2. Three Levels of Vault Access in a Java Application

| Level | Primary API | Best Suited For | What the Application Must Control |
| --- | --- | --- | --- |
| **Engine-dedicated** | `opsForKeyValue`, `opsForVersionedKeyValue`, `opsForTransit`, `opsForPki`, `opsForWrapping`... | Operations explicitly modeled by the library | Selecting the right mount/version and handling domain values |
| **Generic `VaultOperations`** | `read(path)`, `write(path, body)`, `list(path)`, `delete(path)` | Endpoints whose HTTP contract matches generic ops | Exact path, JSON shape, data/metadata, side effects |
| **Managed HTTP callback** | `doWithSession(callback)`, `doWithVault(callback)` + `RestOperations` | Needing custom verbs, headers, query params, status codes, or response types | Entire HTTP contract, headers, auth context, URL, mapping, timeouts, and errors |

**Standard selection order:** check whether Spring Vault **already has a suitable API**; if yes, use it. If not, evaluate `VaultOperations.read/write/list/delete`; if those methods cannot express the required verb, headers, query params, or response, use `doWithSession` with `RestOperations`. You rarely need to build a standalone `RestTemplate` or manually inject Vault tokens into headers.

```mermaid
flowchart TD
    A["Need to call a Vault endpoint"] --> B{"Does Spring Vault have<br/>a supporting abstraction?"}
    B -->|"Yes"| C["Use opsFor..."]
    B -->|"Not yet"| D{"Do read / write / list / delete<br/>express the contract?"}
    D -->|"Yes"| E["Use generic VaultOperations"]
    D -->|"No"| F["Use doWithSession + RestOperations<br/>to define verb/header/query/response"]
    C --> G["Verify mount, ACL, version,<br/>TTL/lease, and payload"]
    E --> G
    F --> G
    G --> H["Small Java adapter +<br/>Vault integration tests"]
```

**Boundaries to remember:** Dedicated abstractions reduce protocol mistakes; they do not grant Vault policies, enable engines, keep secrets safe if the app logs sensitive values, or solve the entire lease/certificate lifecycle by themselves.

## 3. Commonly Used Dedicated Abstractions

From a `VaultOperations` bean (typically implemented by `VaultTemplate`), representative API groups include:

| Need | Interface / Call | Notes |
| --- | --- | --- |
| KV v1/v2, reading and writing secrets by relative path | `opsForKeyValue("secret", KeyValueBackend.KV_2)` | Handles internal prefixes like `data/` or `metadata/` per KV API; must specify the right engine version |
| KV v2 requiring versions, CAS, and version management | `opsForVersionedKeyValue("secret")` | Useful for concurrent writes or working explicitly with versions |
| Transit encryption/decryption and key operations | `opsForTransit("transit")` | Maps bytes/plaintext, ciphertext, and Transit semantics |
| PKI cert issuance/signing, reading CRLs, revoking certs | `opsForPki("pki")` | Exact methods depend on Spring Vault version |
| Lookup, unwrap, rewrap | `opsForWrapping()` | Vault response-wrapping token mechanisms |
| Vault token operations | `opsForToken()` | Distinguish token permissions from secret lifecycles |
| System operations / engine administration | `opsForSys()` | Many operations require operator privileges |
| Transform secrets engine | `opsForTransform("transform")` | Depends on deployed Vault capabilities/version and license |

Exact method names and operation scopes must be checked against your **project's pinned library version**. For example, `opsForKeyValue("secret", KV_2)` has long-standing support, whereas auto-detecting `opsForKeyValue("secret")` appeared only in newer Spring Vault releases. Never write examples using Spring Vault 4.1 APIs and assume all Spring Vault 3.x projects can compile them.

**There is no universal `opsFor...` for every engine.** For instance, when working with database credentials, AWS/GCP secrets, RabbitMQ, LDAP, or new PKI/identity features not yet modeled in your Spring Vault version, you typically need generic `VaultOperations` or an HTTP callback. That extension point is intentional.

## 4. Decision Rules: Base It on the Contract, Not Just the Engine Name

Decisions should weigh at least six dimensions:

| Criterion | Prefer Dedicated Abstraction When... | Consider Controlled HTTP When... |
| --- | --- | --- |
| **Feature coverage** | A method accurately expresses the action and parameters | A new/specialized endpoint lacks a library method |
| **Data types** | Library value objects like `CertificateBundle`, `Versioned`, or `VaultResponseSupport` fit well | Custom responses, headers, byte payloads, or nested JSON require custom mapping |
| **HTTP method** | Library method already handles the verb and path | `PATCH`, custom verbs/headers/queries, or explicit status-code inspection is required |
| **Vault / Spring Vault version** | Both versions are documented compatible | Vault is newer than the library or uses newer API features |
| **Operations** | You need built-in library mechanics such as version/CAS, byte encoding, or lease integration | Extra feature has a stable HTTP contract you can maintain |
| **Maintenance & testing** | Less infrastructure code and fewer serialization pitfalls | You accept owning the adapter, contract tests, and updates when the API evolves |

Never conclude "new engine → create a new HTTP client." **`VaultOperations` still shares the Vault endpoint, session manager, workload authentication, and TLS configuration**, avoiding duplicated token and sensitive-header logic across multiple places.

Also never confuse "using Spring Vault" with "unable to make direct HTTP calls": `doWithSession` is specifically provided by Spring Vault to use `RestOperations` inside an authenticated session for unmodeled operations.

## 5. Example 1 — KV v2: Using an Abstraction to Avoid API Path Bugs

Suppose Vault has a **KV v2 mount named `secret`** and a secret at logical path `apps/orders`. The requirement is to retrieve the `api_key` field. Using the dedicated interface:

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrdersSecretReader {

    private final VaultKeyValueOperations kv;

    public OrdersSecretReader(VaultOperations vault) {
        this.kv = vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    public String loadApiKey() {
        VaultResponse response = kv.get("apps/orders");

        if (response == null) {
            throw new IllegalStateException(
                "Required Vault secret is missing");
        }

        Map<String, Object> values = response.getRequiredData();
        Object key = values.get("api_key");

        if (!(key instanceof String) || ((String) key).isBlank()) {
            throw new IllegalStateException(
                "Vault secret does not contain api_key");
        }

        return (String) key;
    }
}
```

Key point: for `VaultKeyValueOperations`, `"apps/orders"` is the **relative path inside the `secret` mount**. The library selects the right KV v2 API route, such as `GET /v1/secret/data/apps/orders`. The application does not prepend `data/` or unwrap the extra `data.data` layer of the JSON response.

If the application instead calls `VaultOperations.read("secret/data/apps/orders")` directly, the KV v2 HTTP response looks like:

```json
{
  "data": {
    "data": {
      "api_key": "<secret-value>"
    },
    "metadata": {
      "version": 3,
      "created_time": "2026-11-20T08:00:00Z",
      "deletion_time": "",
      "destroyed": false
    }
  }
}
```

Thus, with generic `VaultOperations.read`, `response.getData()` holds the **outer wrapper map** with a `data` key pointing to the secret and a `metadata` key pointing to version metadata. Calling `getData().get("api_key")` returns `null`. That is a real-world bug prevented by the dedicated abstraction.

Path comparison for mount `secret`:

| Intent | Via KV Abstraction | Direct via `VaultOperations` / HTTP |
| --- | --- | --- |
| Read KV v1 at `apps/orders` | `opsForKeyValue("secret", KV_1).get("apps/orders")` | `GET secret/apps/orders` |
| Read KV v2 | `opsForKeyValue("secret", KV_2).get("apps/orders")` | `GET secret/data/apps/orders` |
| Write KV v2 | `kv.put("apps/orders", payload)` | `POST secret/data/apps/orders` with JSON containing `data` |
| List KV v2 folder | `kv.list("apps")` | `LIST secret/metadata/apps` |
| Read detailed KV v2 metadata | `opsForVersionedKeyValue(...)` if the API covers needed ops | `GET secret/metadata/apps/orders` if not covered by an abstraction |

**Do not prepend `/v1`** to standard `VaultOperations` `path` arguments: Spring Vault already applies the configured Vault endpoint and API prefix. Also never pick the wrong backend version: KV v1 and KV v2 differ in paths, permissions, and JSON structure.

When requiring **CAS (compare-and-set) for concurrent writes**, use `VaultVersionedKeyValueOperations` instead of hand-rolling a non-atomic read-version-then-write loop. Vault's CAS mechanism prevents one writer from silently overwriting updates made by another task.

## 6. Example 2 — Engine Without a Dedicated Abstraction: Reading Database Credentials

Suppose Vault has the Database secrets engine at mount `database` and an operator-configured role `reporting-readonly`. The Vault API provides:

```http
GET /v1/database/creds/reporting-readonly
```

Each call can **issue a fresh set of dynamic credentials** along with a lease. This is a GET API, yet it is **not a pure, business-idempotent read operation**. Never retry infinitely simply because the HTTP verb is GET.

With Spring Vault, `VaultOperations.read` suffices to call this endpoint:

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class DatabaseCredentialsGateway {

    private static final String CREDS_PATH =
        "database/creds/reporting-readonly";

    private final VaultOperations vault;

    public DatabaseCredentialsGateway(VaultOperations vault) {
        this.vault = vault;
    }

    public IssuedCredentials issueCredentials() {
        VaultResponse response = vault.read(CREDS_PATH);

        if (response == null) {
            throw new IllegalStateException(
                "Vault returned no database credentials");
        }

        Map<String, Object> data = response.getRequiredData();
        Object username = data.get("username");
        Object password = data.get("password");

        if (!(username instanceof String)
                || !(password instanceof String)
                || ((String) username).isBlank()
                || ((String) password).isBlank()) {
            throw new IllegalStateException(
                "Unexpected database credentials response");
        }

        return new IssuedCredentials(
            (String) username,
            (String) password,
            response.getLeaseId(),
            response.getLeaseDuration(),
            response.isRenewable());
    }

    // Requires Java 17+; avoid automatic record serialization/logging.
    public record IssuedCredentials(
        String username,
        String password,
        String leaseId,
        long leaseDurationSeconds,
        boolean renewable
    ) {}
}
```

The raw Vault response may look like:

```json
{
  "lease_id": "database/creds/reporting-readonly/<lease-id>",
  "lease_duration": 3600,
  "renewable": true,
  "data": {
    "username": "<generated-username>",
    "password": "<generated-password>"
  }
}
```

These are **illustrative values**; real values depend on the database plugin and role. `VaultResponse.getData()` gives `username`/`password`, while `getLeaseId()`, `getLeaseDuration()` (in seconds), and `isRenewable()` read the **lease metadata** at the outer JSON level. Responses lacking a valid lease must be handled per backend contract rather than fabricating a dummy `lease_id`.

**Operational consequence:** fetching via generic `read` does not mean Spring Vault automatically renews or rotates DB connections. The application must manage the credential lifecycle: fetch when needed, refresh before expiry, safely update pools, and handle revocation; Spring Vault lease components (such as `SecretLeaseContainer`) can be integrated where appropriate. Never cache dynamic credentials indefinitely or mint a fresh credential set on every incoming HTTP request.

### Controlling Endpoint ACLs

The workload only needs to read credentials for its permitted role:

```hcl
path "database/creds/reporting-readonly" {
  capabilities = ["read"]
}
```

This token needs no permissions on `database/config/*`, `database/roles/*`, or `database/rotate-root/*`. Configuration endpoints and database admin actions belong to operators. Being able to read credentials does not make the application a Vault administrator.

## 7. Example 3 — When a Specific HTTP Header Is Needed: doWithSession

Suppose a service **issuing an AppRole SecretID** must instruct Vault to apply **response wrapping** directly on the issuance call. It must send the `X-Vault-Wrap-TTL: 5m` header with a `POST` to:

```http
POST /v1/auth/approle/role/orders-api/secret-id
X-Vault-Wrap-TTL: 5m
```

Calling `vault.write("auth/approle/role/orders-api/secret-id", ...)` alone does not let you specify per-request custom headers. This is an ideal case for **`doWithSession`**, using `RestOperations` to execute an authenticated HTTP call.

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class WrappedSecretIdIssuer {

    private final VaultOperations vault;

    public WrappedSecretIdIssuer(VaultOperations vault) {
        this.vault = vault;
    }

    public String issueWrappedSecretId() {
        return vault.doWithSession(rest -> {
            HttpHeaders headers = new HttpHeaders();
            headers.setContentType(MediaType.APPLICATION_JSON);
            headers.set("X-Vault-Wrap-TTL", "5m");

            HttpEntity<Map<String, Object>> request =
                new HttpEntity<>(Map.of(), headers);

            ResponseEntity<VaultResponse> http = rest.exchange(
                "auth/approle/role/orders-api/secret-id",
                HttpMethod.POST,
                request,
                VaultResponse.class);

            VaultResponse body = http.getBody();
            if (body == null || body.getWrapInfo() == null) {
                throw new IllegalStateException(
                    "Vault did not return a wrapping token");
            }

            String token = body.getWrapInfo().get("token");
            if (token == null || token.isBlank()) {
                throw new IllegalStateException(
                    "Missing wrapping token in Vault response");
            }

            // Deliver the token only through a protected bootstrap channel.
            // Never log the token, SecretID, or full response body.
            return token;
        });
    }
}
```

**Key points explained:**

- `doWithSession` invokes `RestOperations` inside an **authenticated session**, suitable for endpoints requiring a token. Authentication config must already exist prior to calling; never inject a hardcoded `X-Vault-Token` header.
- Path `auth/approle/role/orders-api/secret-id` is a **fixed path**, relative to the Vault API endpoint. Never assemble paths from user HTTP inputs.
- `X-Vault-Wrap-TTL` wraps the original response via Vault's wrapping mechanism when the call succeeds and wrapping is supported. The issuer receives only `wrap_info.token`; the **real SecretID** is unwrapped exactly once by the intended consumer.
- `getWrapInfo()` is strictly validated. Without a wrapping token, the application must **not** proceed as though the secret was safely handed off.
- Permission to issue a SecretID and permission to unwrap it are separate responsibilities; holding a wrapping token does not automatically grant permission to create new SecretIDs or read KV.
- If the client times out after Vault processed the `POST`, retrying cannot be assumed safe: a retry could create a **second SecretID** and leave the first one orphaned.

**This illustrates using an HTTP callback to meet a special endpoint requirement, not a recommendation to embed credentials in source code.** Production deployments must verify auth policies, wrapping TTLs, delivery channels, request bounds, and retry consequences.

## 8. What Generic VaultOperations Methods Offer and What They Lack

Generic APIs can serve many different endpoints:

| Call | Typical Behavior | What to Check |
| --- | --- | --- |
| `vault.read("path")` | GET; returns `VaultResponse` or `null` if absent | GET can still generate dynamic secrets; `data` and lease mapping vary by engine |
| `vault.write("path", body)` | POST with JSON body; may return `null` | POST can trigger rotation, issuance, revocation, or other side effects |
| `vault.list("path")` | LIST; returns list or `null` | Engine may use a dedicated list path and require the `list` capability |
| `vault.delete("path")` | DELETE | Deletion semantics depend on backend, especially KV v2 soft delete vs destroy |
| `vault.doWithSession(callback)` | REST call inside an authenticated session | Explicitly control verb, headers, query params, body type, and status handling |
| `vault.doWithVault(callback)` | REST call **without an authenticated session** | Only for endpoints permitting unauthenticated calls, e.g., configured public health |

Methods like `read`/`write` do not inherently know that `database/creds` issues dynamic credentials, `pki/issue` returns certificates, or `transit/encrypt` expects Base64 plaintext. They merely dispatch requests and map generic responses. Whenever an engine has a dedicated abstraction, prefer the types and transformations built into the library.

**Common traps:**

1. **Path off by one level:** `secret/apps/a` is a KV v1 path, whereas KV v2 requires `secret/data/apps/a` to read/write data and `secret/metadata/apps` to list.
2. **Missing nested JSON layer:** writing KV v2 directly with `{"password":"..."}` instead of `{"data":{"password":"..."}}` breaks the contract.
3. **Wrong deletion semantics:** `DELETE secret/data/a` marks a KV v2 version as soft-deleted per endpoint semantics; `DELETE secret/metadata/a` permanently deletes metadata and all versions. Never treat every `delete` as identical.
4. **Returning `null`:** some write/read calls return no body or represent a missing path. Verify the contract before treating `null` as failure or success.
5. **Assuming GET is always retryable:** `database/creds/:role` issues dynamic credentials; every retry can create an extra credential.
6. **Using a token with the wrong role:** an application token that reads secrets must not hold permissions to configure engines, create roles, revoke other workloads' leases, or rotate root passwords.
7. **Ignoring SDK version:** helpers like `readRequired` and `invoke` exist in newer Spring Vault releases and are not present in all 3.x versions.

### When Versions, CAS, or Domain Semantics Are Needed

For KV v2, `opsForVersionedKeyValue(...)` models versioning and compare-and-set better than generic `write`. For Transit, `opsForTransit(...)` avoids manually encoding/decoding plaintext/ciphertext around HTTP. For PKI, `opsForPki(...)` returns `CertificateBundle`/`Certificate`, distinguishing private-key generation from CSR signing. For wrapping, `opsForWrapping()` explicitly separates `lookup`, `unwrap`, and `rewrap` so single-use tokens are never confused with normal login tokens.

Using dedicated APIs is a way to **encode the right domain model in method signatures**, preventing upper layers from accidentally coupling to raw Vault JSON.

## 9. Boundaries of Controlled HTTP: Endpoints, Auth, and Data

An HTTP callback is considered **controlled** only when it satisfies these minimum requirements.

### 9.1. Never Let Untrusted Input Dictate URLs or Mounts

In Java adapters, **allowlist** mounts, roles, and operations from verified configuration. Never let public API callers pass an arbitrary path like `"sys/mounts"`, `"auth/token/create"`, or an external URL into `vault.read(path)`/`rest.exchange(path, ...)`.

Safer example for role selection:

```java
public enum CredentialProfile {
    REPORTING_READONLY,
    EXPORT_JOB
}

public String credsPath(CredentialProfile profile) {
    return switch (profile) {
        case REPORTING_READONLY ->
            "database/creds/reporting-readonly";
        case EXPORT_JOB ->
            "database/creds/export-job";
    };
}
```

Role/mount names must still be properly configured in Vault with matching ACLs. When dynamic path segments are genuinely needed, validate their format and URI-encode properly; never concatenate raw user input into HTTP paths. Some client versions accept full URLs even inside an authenticated session, which could leak auth headers to an unintended destination if arbitrary URLs are allowed.

### 9.2. Distinguishing Workload Credentials from API Parameters

- **Authentication:** Vault token/AppRole/Kubernetes authentication is managed by Spring Vault's `ClientAuthentication` and `SessionManager` (or an equivalent integration).
- **Authorization:** Vault ACLs check `read`/`update`/`list`/`delete` capabilities on the exact **API path**.
- **Domain constraints:** Database, PKI, or other engine roles still enforce their own rules; a passing ACL check does not guarantee payload acceptance.
- **Request data:** key names, TTLs, PEM/CSR inputs, ciphertexts, and role-specific fields are domain inputs that must be validated independently.

Never construct a global `RestTemplate` and inject tokens manually on every request. With `doWithSession`, let Spring Vault manage sessions/tokens while isolating endpoint logic inside a dedicated adapter. If using `doWithVault` for unauthenticated endpoints, never assume it automatically carries a token or session protections like `doWithSession`.

### 9.3. Validating Both Request and Response

An HTTP adapter must define a **complete contract**:

| Property | What to Define Explicitly |
| --- | --- |
| Mount + path | E.g., `database/creds/reporting-readonly`, never mixed with KV paths |
| HTTP verb | GET/POST/PATCH/DELETE/LIST per documentation |
| Headers | Content-Type, `X-Vault-Wrap-TTL`, or engine-specific headers |
| Body | Data types, required fields, Base64/PEM/nested JSON format |
| Response | `data` or `auth`? `lease_id`, `wrap_info`, error array? |
| Success | HTTP status code and payload conditions; avoid treating `null` as a secret |
| Failure | 403, 404, 400, network timeout; post-failure operation state |
| Audit | Correlation/request ID, operation name; never put secrets in logs |

Above all, **never log the entire `VaultResponse`**: it can contain DB passwords, private keys, tokens, decrypted plaintexts, or wrapped tokens. A DTO with an auto-generated `toString()` can also expose passwords if logged inadvertently; `record` types like the example above must follow this rule.

## 10. Permission Map, Mount Paths, and HTTP Contract

Suppose there are three distinct workloads:

| Workload | Required API | Vault Policy Capability | What Is Not Needed |
| --- | --- | --- | --- |
| `orders-service` | `secret/data/apps/orders` (KV v2) | `read` | No `secret/metadata/*` if not listing |
| `reports-service` | `database/creds/reporting-readonly` | `read` | No `database/config/*` or `rotate-root` |
| `bootstrap-issuer` | `auth/approle/role/orders-api/secret-id` | `update` | No AppRole role admin or `sys/mounts` |

Illustrative dedicated policy for `reports-service`:

```hcl
path "database/creds/reporting-readonly" {
  capabilities = ["read"]
}
```

Dedicated policy for `orders-service` if only reading KV v2:

```hcl
path "secret/data/apps/orders" {
  capabilities = ["read"]
}
```

Dedicated policy for `bootstrap-issuer`:

```hcl
path "auth/approle/role/orders-api/secret-id" {
  capabilities = ["update"]
}
```

Do not merge all of these permissions into one shared token if the workloads have separate responsibilities. Every request—whether via an abstraction or raw HTTP—is evaluated by Vault against the **actual token**, **actual mount path**, and corresponding **capability**. Moving from `opsFor...` to `doWithSession` **never bypasses** ACLs.

For Vault Enterprise namespaces, ensure the namespace is configured consistently at the client/transport layer and in environment policies; never construct namespace headers from untrusted inputs.

## 11. Error Handling and Retries: Valid HTTP Can Still Be Wrong Semantically

### 11.1. Error Classification

| Symptom | Causes to Check | Action |
| --- | --- | --- |
| `403 permission denied` | Workload token lacks permissions, expired token, wrong namespace/mount | Verify identity, policy, and path; never widen to wildcards |
| `404 not found` | Role/secret absent, wrong KV v2 route, empty LIST | Verify API path, mount, and engine mode; 404 is not always a network issue |
| `400 bad request` | Schema mismatch, parameters/TTL exceed role bounds | Validate JSON, field names, data types, and engine policy |
| `405 method not allowed` | Wrong HTTP method | Check endpoint docs; do not guess verbs |
| `429` or overload errors | Vault/proxy rate limiting or overload | Bounded backoff, monitor rates, avoid sudden load spikes |
| `5xx`/timeout | Vault cluster, network, proxy, TLS, or backend failure | Verify actual state and whether the operation executed before retrying |
| Empty body / missing `data` | Some successful operations return no body, or mapping bug | Check endpoint contract and inspect response before accessing fields |
| Credential stops working despite successful read | Lease expired/revoked, or DB pool retained stale credentials | Design refresh/rotate/reconnect; track lease timing |

**Never retry blindly.** `GET /database/creds/:role` can create a new credential; `POST /pki/issue/:role` issues a new certificate; `POST /auth/approle/role/.../secret-id` creates a new SecretID; `POST /transit/encrypt/:key` can return different ciphertexts due to randomness. An HTTP timeout after Vault has already executed leaves client state **indeterminate**. Choose recovery strategies per operation semantics rather than solely by HTTP verb.

### 11.2. Surfacing Errors to the Business Layer

A well-designed adapter never leaks raw `HttpStatusCodeException`, sensitive URLs/paths, or raw secret-bearing error bodies to public APIs. It maps cases to internal error codes such as `VAULT_PERMISSION_DENIED`, `SECRET_NOT_FOUND`, `INVALID_ENGINE_RESPONSE`, or `VAULT_UNAVAILABLE`, exposing only safe information. Never swallow a 403 as "value not found": the two have vastly different operational and security implications.

Add Vault client timeouts, controlled connection pooling, per-operation backoff/circuit breakers, and correlation IDs. Standardize these settings across the application's Vault configuration rather than letting each adapter spin up separate clients with inconsistent policies.

## 12. Code Organization: Small Adapters, Clear Types

A practical structure isolates Vault logic inside focused functional adapters:

```text
application/
  ports/
    DatabaseCredentialsProvider.java
    AppSecretReader.java
infrastructure/
  vault/
    VaultDatabaseCredentialsAdapter.java
    VaultKvSecretAdapter.java
    VaultWrappedSecretIdIssuer.java
    VaultApiErrorMapper.java
```

These filenames only illustrate organization; projects do not need this exact layout. Business layers receive domain types like `IssuedCredentials` without knowing engine paths or JSON nesting depths. Each adapter owns:

- Pinning endpoints and policies matching the business goal.
- Using built-in abstractions when available; reserving HTTP callbacks for cases that truly need them.
- Validating `null`, required fields, schemas, and lease/wrapping metadata.
- Classifying errors and designing retry/timeout behavior per endpoint semantics.
- Keeping secrets out of logs, metrics, exceptions, and unnecessary serialized DTOs.
- Defining clear boundaries when mounts, engine versions, or Spring Vault versions change.

For instance, when adding a new engine, create **one adapter with a stable contract** rather than scattering `vault.read("engine/...")` across controllers, schedulers, listeners, and repositories. Later, when Spring Vault introduces a dedicated abstraction for that engine, you only replace the adapter internals, re-run contract tests, and keep the business-layer API intact.

## 13. Integration Testing: Proving You Chose the Right Approach

Test at two levels:

**Unit tests for Java adapters** mock `VaultOperations`/`VaultKeyValueOperations` to test path construction, mapping, and `null`/malformed-field handling. Avoid tests that only verify a mock was invoked without checking domain behavior. For example: from `data.username/password` JSON, produce `IssuedCredentials`; missing password must be rejected; secrets must never be logged.

**Integration tests against a dedicated Vault** (Vault dev, Testcontainers, or an org-managed test environment) require real engines, roles, policies, and auth. Verify paths/versions, permissions, responses, leases, and errors per endpoint.

Suggested test matrix:

| Case | Expected Outcome |
| --- | --- |
| `opsForKeyValue("secret", KV_2).get("apps/orders")` against real KV v2 mount | Returns secret map directly, without `data.data` wrapper |
| `vault.read("database/creds/reporting-readonly")` with test DB role | Returns username/password and valid lease metadata |
| Token lacks `read` on `database/creds/...` | Vault denies access; adapter does not mask it as "secret missing" |
| Calling wrong KV v2 route `secret/apps/orders` | Error/missing; test catches path mistake |
| Wrap request with `X-Vault-Wrap-TTL` | Returns `wrap_info.token`, not the SecretID directly |
| Omitting required wrapping header in request | Adapter/policy catches flow violating requirement |
| Response missing `data.password` | Adapter throws schema error instead of returning incomplete credentials |
| Lease expires or credential revoked | App refreshes and swaps DB connections per procedure |
| Timeout after credential issuance call | No unbounded retries; handles potentially issued state safely |
| Mount config change or Vault/Spring Vault upgrade | Regression test confirms paths, methods, and DTOs remain valid |

### Example of a Meaningful Unit Test

Suppose mapping logic is isolated so it can be tested without a live Vault:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.vault.support.VaultResponse;

class VaultCredentialMappingTest {

    @Test
    void requiresUsernameAndPassword() {
        VaultResponse response = new VaultResponse();
        response.setData(Map.of("username", "report-u"));
        response.setLeaseId("database/creds/reporting-readonly/test");
        response.setLeaseDuration(3600);

        Map<String, Object> data = response.getRequiredData();

        assertEquals("report-u", data.get("username"));
        assertFalse(data.get("password") instanceof String);
        // Real adapter must reject responses missing password.
    }

    @Test
    void exposesLeaseMetadataSeparatelyFromData() {
        VaultResponse response = new VaultResponse();
        response.setData(
            Map.of("username", "report-u", "password", "dummy"));
        response.setLeaseDuration(120);
        response.setRenewable(true);

        assertEquals(120, response.getLeaseDuration());
        assertTrue(response.isRenewable());
    }
}
```

These tests only illustrate **response and metadata structure**; real adapter tests must invoke the adapter's mapping method and assert the expected exceptions or DTOs. Use dummy passwords and never place real secrets in test code.

Never run admin or rotation operations on a shared Vault just to "try things out." Side-effecting tests such as cert issuance, SecretID creation, revocation, or rotation must run in isolated test environments with cleanup and scoped permissions.

## 14. Decision Scenarios and Solutions

### Scenario A — Reading Application Data from KV v2

Requirement: read `secret/apps/orders` from Vault KV version 2, needing only secret values.  
**Choice:** `opsForKeyValue("secret", KV_2).get("apps/orders")`.  
**Why:** the library handles the `data/` route and nested response; minimal risk of schema mistakes.

### Scenario B — Updating KV v2 with Concurrent Write Protection

Requirement: update only if the version has not changed.  
**Choice:** `opsForVersionedKeyValue("secret")` and the CAS support provided by your API version.  
**Why:** avoid manually building a non-atomic read-version-then-write sequence without CAS.

### Scenario C — Fetching Dynamic Database Credentials

Requirement: retrieve username/password issued by the database engine for role `reporting-readonly`.  
**Choice:** `vault.read("database/creds/reporting-readonly")` inside an adapter.  
**Why:** the GET endpoint and `VaultResponse` sufficiently express the contract; add lease lifecycle handling.

### Scenario D — Request Requires the `X-Vault-Wrap-TTL` Header

Requirement: generate an AppRole SecretID while returning a wrapping token.  
**Choice:** `vault.doWithSession(rest -> ...)` with `POST` and the `X-Vault-Wrap-TTL` header.  
**Why:** the per-request header is essential to the contract and cannot be expressed by `write(path, body)`.

### Scenario E — Encrypting Data via Transit

Requirement: encrypt bytes and receive Vault-formatted ciphertext.  
**Choice:** `opsForTransit("transit")`.  
**Why:** provides abstractions for bytes, Base64 over HTTP, and ciphertexts, avoiding manual encoding boilerplate.

### Scenario F — New Vault Server Endpoint Not Yet in Spring Vault

Requirement: call a newly introduced API, e.g., a new engine/issuer operation absent from current interfaces.  
**Choice:** verify the HTTP contract for your Vault version, try `read/write` if sufficient, and otherwise use `doWithSession`. Place it in a dedicated adapter controlling path/headers/response, with compatibility tests.  
**Why:** avoids widening permissions or duplicating client infrastructure just to call one endpoint.

## 15. Knowledge Check Questions

1. How does `opsForKeyValue("secret", KV_2).get("a")` differ from `vault.read("secret/data/a")` in terms of work the application must handle itself?
2. Why should you avoid creating a new `RestTemplate` and hardcoding a token for every extended engine?
3. How do `doWithSession` and `doWithVault` differ in authentication context?
4. Why is `vault.read("database/creds/role")` not always idempotent despite using HTTP GET?
5. When should you use `VaultVersionedKeyValueOperations` instead of `VaultKeyValueOperations`?
6. If a request requires `X-Vault-Wrap-TTL` yet the response lacks `wrap_info.token`, what must the adapter do?
7. Does `read` permission on `secret/data/apps/a` grant `list` on `secret/metadata/apps`?
8. Why must you never pass a path directly from user parameters into `doWithSession`?
9. Why does Vault returning a `lease_id` not mean the application automatically renews credentials?
10. When a timeout occurs after a dynamic credential issuance call, why can automatic retries create multiple credentials?

**Hints:** (1) KV abstraction handles routing/JSON, while raw requires unwrapping `data.data`; (2) risks leaking tokens and scattering TLS/timeout config; (3) authenticated callback vs session-independent callback; (4) the engine may issue new credentials on every call; (5) when version/CAS is required; (6) reject the flow instead of treating the secret as wrapped; (7) no, `list` capability on the metadata path is required; (8) risk of out-of-scope access and token leakage; (9) the adapter must manage lease lifecycles or integrate a lease manager; (10) the first request may have succeeded on Vault before the client timed out.

## References

- [Spring Vault — VaultOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html): `opsFor...`, `read`, `write`, `list`, `delete`, `doWithSession`, and `doWithVault`; check version differences.
- [Spring Vault — VaultKeyValueOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultKeyValueOperations.html): versioned KV operations with relative paths.
- [Spring Vault — VaultVersionedKeyValueOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultVersionedKeyValueOperations.html): KV v2 operations with version/CAS support.
- [Spring Vault — Introduction to VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html): callback API and using `RestOperations` for endpoints without dedicated methods.
- [Spring Vault — VaultResponse API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultResponse.html): `data`, `lease_id`, `lease_duration`, `renewable`, and `wrap_info`.
- [HashiCorp Vault — HTTP API](https://developer.hashicorp.com/vault/api-docs): identifying exact HTTP methods, requests, responses, and errors per engine.
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2): `data/`, `metadata/`, versioning/CAS, and permissions.
- [HashiCorp Vault — Database secrets engine API](https://developer.hashicorp.com/vault/api-docs/secret/databases): dynamic credential issuance endpoints and role config.
- [HashiCorp Vault — Response Wrapping](https://developer.hashicorp.com/vault/docs/concepts/response-wrapping): `X-Vault-Wrap-TTL` header and wrapping tokens.
