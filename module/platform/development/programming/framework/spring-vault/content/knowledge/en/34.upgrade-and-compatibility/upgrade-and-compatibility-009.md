# Preserving Path Semantics, Namespaces, and Engine Versions When Upgrading Spring Vault

> **Chapter:** Upgrade and Compatibility  
> **Lesson:** Preserving Path Semantics, Namespaces, and Engine Versions  
> **Scope:** The **SPRING_VAULT** module enables Java applications to access HashiCorp Vault via `VaultTemplate`, authenticating by workload and ACLs while practicing KV, tokens/leases, Transit encryption, PKI, error handling, and integration tests. Here, the focus goes beyond bumping library versions: **a single path string can change meaning when the mount, namespace, engine type, or Spring Vault routing behavior changes**.

**Safety principle:** before any upgrade, pin down *Vault endpoint*, *namespace*, *mount path*, *engine type/version*, *relative path inside the engine*, *HTTP operation*, *ACL policy*, and *response format*. Run tests using a **real test-environment workload identity**, never solely with a root token.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Decompose a Vault operation into **server address → API prefix → namespace → mount → engine route → relative path / version / arguments**, avoiding mixing concepts across layers.
2. Explain the differences between Vault HTTP API `/v1/`, **KV v1/KV v2** in mount `options.version`, and **secret version N** inside KV v2.
3. Understand why `vault kv get -mount=...`, `VaultTemplate.read(...)`, `opsForKeyValue(...)`, and Spring Cloud Vault config represent paths differently.
4. Identify `X-Vault-Namespace` (Vault Enterprise), namespace boundaries on tokens/policies, and how to avoid duplicating namespaces in URIs.
5. Plan a KV v1 → v2 upgrade or mount migration without accidentally breaking ACLs, response schemas, or app deployment ordering.
6. Test compatibility across the Java Spring Vault client, Spring Cloud Vault config, Vault server, secrets engines, and dependent plugins/versions.
7. Design smoke tests, negative tests, canary rollouts, and evidence-backed rollbacks without exposing credentials during troubleshooting.

## 2. Six-Layer Model for Reading a Vault Request

Suppose `order-api` belongs to Enterprise namespace `org/payments/`, has a KV v2 mount named `payments-kv/`, and a relative secret `order-api/db`. The read API call is:

```http
GET /v1/payments-kv/data/order-api/db HTTP/1.1
Host: vault.example.internal
X-Vault-Namespace: org/payments/
X-Vault-Token: <workload-token>
```

This is an **illustrative request only**; in real deployments, use HTTPS, proper CA/TLS, and secure client authentication rather than typing or logging tokens.

```mermaid
flowchart LR
    A["Endpoint<br/>https://vault.example.internal:8200"] --> B["HTTP API prefix<br/>/v1/"]
    B --> C["Namespace context<br/>org/payments/"]
    C --> D["Mount inside namespace<br/>payments-kv/"]
    D --> E["KV v2 engine route<br/>data/"]
    E --> F["Relative secret path<br/>order-api/db"]
    F --> G["Read op: GET<br/>optionally ?version=N"]
```

Logical structure:

```text
VAULT_ADDR
  + "/v1/"
  + [Vault namespace context: HTTP header or Vault-supported routing]
  + MOUNT_PATH
  + ENGINE_SPECIFIC_ROUTE
  + RELATIVE_SECRET_PATH
  + [query parameters / request body / HTTP method]
```

**Do not treat this as a manual string-concatenation recipe.** Namespaces are normally passed via headers and handled by Vault at the routing layer. Spring Vault abstractions handle `/v1`, encoding, session tokens, and per-engine paths.

### 2.1. Matrix of Similarly Named Concepts

| Component | Example | Meaning | Common Mistake |
| --- | --- | --- | --- |
| Vault URL | `https://vault.example.internal:8200` | Cluster/listener address | Appending `/v1` to `VaultEndpoint` and letting the library append `/v1` again |
| Vault API prefix | `/v1/` | HTTP API route version | Confusing `/v1/` with KV v1 |
| Namespace | `org/payments/` | Isolation scope for mounts, auth, policies (Enterprise) | Putting it in both URI and `X-Vault-Namespace`, routing into the wrong namespace |
| Mount path | `payments-kv/` | Secrets engine address **within the namespace** | Hardcoding default `secret/` when actual mount is `payments-kv/` |
| Engine route | `data/`, `metadata/` in KV v2 | Distinguishes secret data from metadata/listing | Using KV v1 raw paths after the mount is upgraded to KV v2 |
| Relative secret path | `order-api/db` | Key name inside the mount | Passing `payments-kv/data/order-api/db` to `opsForKeyValue`, duplicating prefixes |
| KV engine version | `options.version="2"` | HTTP/storage semantics of the **KV mount** | Confusing with individual secret version |
| KV secret version | `metadata.version=7` | Content revision of **one key** | Putting `version=7` into mount configuration |
| Spring Vault version | e.g., library release 3.x/4.x | Java APIs, JDK/Spring baseline, dependency compatibility | Upgrading library without checking breaking changes |
| Vault server version | HashiCorp Vault product release | Server capabilities and enterprise/API limits | Assuming a newer client library makes an older server support every endpoint |

A request can be wrong in **just one layer** and still return `403`, `404`, or data from a different location with the same key name. Never assume `404 = secret has not been created yet`.

## 3. A Mount Path Is Neither a Secret Path Nor a Namespace

Vault can mount multiple instances of the same engine type at different paths:

```text
root namespace:
  kv1-legacy/       -> KV v1
  shared-kv/        -> KV v2
  transit/          -> Transit
  pki-int/          -> PKI
  database/         -> Database

Enterprise namespace org/payments/:
  payments-kv/      -> KV v2
  crypto/           -> Transit
  certs/            -> PKI
  database/         -> Database
```

Two mounts both named `database/` in different namespaces are **completely separate configurations and resource scopes**. With the wrong namespace, the same string `database/creds/read-only` can point to a **different dynamic role** or fail to exist.

**Never infer the engine from the mount name.** `secret/` can be KV v1 or v2, `apps/` can be KV v2, and `crypto/` can be Transit. `data/` can be a **folder name inside KV v1** while serving as a **special KV v2 API route**. Only the actual mount configuration decides.

Operators (not application workloads) inspect mounts via CLI:

```bash
# Requires an operator token with permissions in the target namespace.
vault secrets list -detailed

# In Vault Enterprise, target the right namespace first:
VAULT_NAMESPACE=org/payments vault secrets list -detailed

# Inspect a specific mount's tuning, if permitted by token:
VAULT_NAMESPACE=org/payments vault read sys/mounts/payments-kv/tune
```

Example key mount details:

```json
{
  "path": "payments-kv/",
  "type": "kv",
  "options": {
    "version": "2"
  }
}
```

This **illustrates key fields** from mount info rather than the full JSON of every endpoint. Use `vault secrets list -detailed -format=json` or `/v1/sys/mounts` to inspect real data; Vault typically reports a KV mount with `type=kv` and `options.version=2`. Never guess the version from key names or because `vault kv get` returns data.

### 3.1. Mounts Can Live at Multi-Segment Paths

Suppose a mount is at `platform/apps/` and the relative secret path is `order-api/db`. For KV v2, the API path is:

```text
/v1/platform/apps/data/order-api/db
    |-----------| |--| |----------|
        mount     API    key path
                 route
```

With the specialized API, call `opsForKeyValue("platform/apps", KV_2).get("order-api/db")`. Never pass `"platform/apps/data"` as the mount unless **Vault actually mounted the engine at that literal path**.

Having `/` characters inside a mount path does not turn it into a namespace: namespaces are a distinct construct. When moving mounts, re-evaluate policies, templates, app configs, leases, secrets, and routing; **never treat moving a mount as simply renaming a folder**.

## 4. The Three Most Important Uses of “Version”

### 4.1. Vault HTTP API `/v1/`

The Vault HTTP API uses the `/v1/` prefix across endpoints. This prefix **does not change** when a `kv` mount runs version 2, nor does it mean Vault server 1.x.

```http
GET /v1/kv1-legacy/order-api/db
GET /v1/payments-kv/data/order-api/db
GET /v1/transit/keys/customer-pii
```

All three sit under `/v1/`, even though their engines and path semantics differ.

### 4.2. KV Engine Version on the Mount

`KV v1` and `KV v2` denote the two modes of the KV secrets engine:

| Operation | KV v1 at `kv1-legacy/` | KV v2 at `payments-kv/` |
| --- | --- | --- |
| GET value | `GET kv1-legacy/order-api/db` | `GET payments-kv/data/order-api/db` |
| POST value | `POST kv1-legacy/order-api/db` | `POST payments-kv/data/order-api/db` |
| LIST folder | `LIST kv1-legacy/order-api` | `LIST payments-kv/metadata/order-api` |
| Read metadata | No equivalent versioned metadata | `GET payments-kv/metadata/order-api/db` |
| Soft-delete latest | No v2 versioning model | `DELETE payments-kv/data/order-api/db` |
| Undelete/destroy | No equivalent v2 API | `POST payments-kv/undelete/...`, `POST payments-kv/destroy/...` |
| CAS write | No native CAS | `options.cas` in payload to `data/...` |

Paths in the table omit `/v1/` to highlight routing. When making raw HTTP calls, prepend `/v1/`; when using `VaultTemplate` or Spring Vault KV abstractions, **do not** prepend `/v1/`.

### 4.3. Version of a **Single Secret Entry** in KV v2

KV v2 tracks `metadata.version` for the current key, such as `7`; `GET /v1/payments-kv/data/order-api/db?version=5` reads an older version if still retained and permitted. `options.cas=7` on PUT permits the update only if **the current secret version is 7**, creating version 8 on success.

**Do not confuse:**
- `options.version="2"` in mount metadata → KV engine **v2 mode**.
- `metadata.version=7` in a response → key `order-api/db` is at **secret version 7**.
- `?version=5` on `GET data/...` → reads **a historical revision**.
- `options.cas=7` on POST → conditional write against **the current version**.

```mermaid
flowchart TD
    A["GET /v1/payments-kv/data/order-api/db"] --> B["engine=KV v2"]
    B --> C["metadata.version=7"]
    C --> D["GET ...?version=5<br/>read older revision if retained"]
    C --> E["POST ... options.cas=7<br/>update only if current=7"]
    E --> F["Success => current=8"]
```

Key takeaway when upgrading: `?version=5` **does not** put the engine into “KV v5”, and upgrading the Spring Vault library **does not** alter the version numbers of stored secrets.

## 5. HTTP Requests and Responses: KV v1 and v2 Differ in Both Path and Schema

### 5.1. KV v1: Data Lives Directly Under `data`

```http
GET /v1/kv1-legacy/order-api/db HTTP/1.1
X-Vault-Token: <workload-token>
```

Illustrative partial response:

```json
{
  "data": {
    "username": "order_reader",
    "password": "example-only"
  }
}
```

In KV v1, `POST` writes the map directly as the body:

```json
{
  "username": "order_reader",
  "password": "changed-in-lab"
}
```

Writing to the same path **overwrites** it without KV v2's native version history. An app calling raw `VaultTemplate.read("kv1-legacy/order-api/db")` and `response.getData().get("username")` must update both its path and response unwrapping when that mount upgrades to KV v2.

### 5.2. KV v2: Separating `data` and `metadata`

```http
GET /v1/payments-kv/data/order-api/db HTTP/1.1
X-Vault-Namespace: org/payments/
X-Vault-Token: <workload-token>
```

Illustrative response:

```json
{
  "data": {
    "data": {
      "username": "order_reader",
      "password": "example-only"
    },
    "metadata": {
      "version": 7,
      "created_time": "2026-11-25T00:00:00Z",
      "deletion_time": "",
      "destroyed": false
    }
  }
}
```

A KV v2 write request wraps the **payload inside `data`**, with optional CAS under `options`:

```http
POST /v1/payments-kv/data/order-api/db HTTP/1.1
Content-Type: application/json
X-Vault-Namespace: org/payments/
X-Vault-Token: <workload-token>

{
  "options": { "cas": 7 },
  "data": {
    "username": "order_reader",
    "password": "changed-in-lab"
  }
}
```

Never send a KV v1 body to KV v2, and never wrap `data` twice. `payments-kv/data/...` is simply KV v2's API route; the **relative secret path** remains `order-api/db`.

### 5.3. ACLs Must Match the Actual API Route

Policy created in the **target namespace** `org/payments/` restricting an app to reading KV v2:

```hcl
path "payments-kv/data/order-api/*" {
  capabilities = ["read"]
}
```

Listing keys requires `list` on the corresponding **metadata path** (note patterns must cover the listed folder):

```hcl
path "payments-kv/metadata/order-api" {
  capabilities = ["list"]
}

path "payments-kv/metadata/order-api/*" {
  capabilities = ["list"]
}
```

Managing key metadata or altering CAS rules requires separate permissions; value-reading workloads should not receive `delete`, `destroy`, or `update` on metadata. Legacy KV v1 policies like `path "kv1-legacy/order-api/*"` **do not automatically apply** to a KV v2 mount `payments-kv/data/order-api/*`.

When a policy resides inside the **current namespace**, paths start from the **mount inside that namespace**. Never prepend `org/payments/` arbitrarily into policy paths inside that same namespace. Cross-namespace/admin permissions follow separate rules designed by Vault operators; never take a token from one namespace and expect access to every other namespace.

## 6. Namespaces: Routing Scope, Not an Arbitrary Prefix

**Vault Enterprise namespaces** isolate configurations, auth methods, secrets engines, policies, and administrative scopes within a single Vault cluster. Standard Vault Community/Open Source does not provide Enterprise namespaces in this form. When testing on Community dev Vault, **omit namespace headers** instead of expecting them to work.

### 6.1. Three Namespace Routing Forms Resolving to the Same Target

Suppose Vault Enterprise defines `org/payments/` with mount `payments-kv/` inside it. Per Vault docs, multiple forms route to the same target, for example:

```http
GET /v1/org/payments/payments-kv/data/order-api/db
X-Vault-Token: <authorized-token>
```

```http
GET /v1/payments-kv/data/order-api/db
X-Vault-Namespace: org/payments/
X-Vault-Token: <authorized-token>
```

```http
GET /v1/payments/payments-kv/data/order-api/db
X-Vault-Namespace: org/
X-Vault-Token: <authorized-token>
```

**In applications, pick one consistent convention:** point the URI at the Vault server, use the **`X-Vault-Namespace` header for the target namespace**, and keep paths relative to the mount. Never put `org/payments/` into both the raw path and the `org/payments/` header, which routes into a nonexistent nested namespace. Relative vs. absolute namespace routing can also depend on the caller's token namespace; operators should verify against the exact namespace tree and prefer unambiguous routing.

```bash
# CLI against Vault Enterprise. Lab-only synthetic data.
export VAULT_ADDR="https://vault.example.internal:8200"
export VAULT_NAMESPACE="org/payments"

vault secrets list -detailed
vault kv get -mount=payments-kv order-api/db
```

In Windows PowerShell, set `$env:VAULT_NAMESPACE = "org/payments"` in the test terminal. In Spring Cloud Vault, configure `spring.cloud.vault.namespace`; do not expect a Java app to pick up `VAULT_NAMESPACE` automatically like the CLI.

### 6.2. Token Permissions and Namespaces Are Separate Controls

- `X-Vault-Namespace` only **selects routing context**; the header is neither a secret nor a privilege-escalation mechanism.
- The token must still be **valid** and authorized for the target endpoint; a workload token from namespace A gains no rights in namespace B.
- A policy `path "payments-kv/data/*"` in the target namespace differs from a same-named policy in another namespace.
- `auth/kubernetes/login` or `auth/approle/login` must also route to the configured namespace and auth mount; logging in against the wrong namespace can return a token that cannot see the application's mounts.
- Audit records should capture namespace and mount without leaking tokens or payloads. Check `request.namespace`/audit metadata as supported by your version rather than guessing namespaces from raw path prefixes in logs.
- Certain system-administration endpoints are **restricted to the root or administrative namespace**; do not assume every `/sys/` API works from a child namespace.

### 6.3. Namespace Mistakes Create Misleading Errors

| Symptom | Likely Cause | Diagnostic Check |
| --- | --- | --- |
| CLI sees the key, Spring Vault gets 404 | CLI sets `VAULT_NAMESPACE`, Spring misses `spring.cloud.vault.namespace` | Print **non-sensitive namespace config**; compare routes and tokens |
| Same `payments-kv/` name yet different data | Mounts exist in different namespaces | Verify namespace and mount accessor/ID with an operator |
| 403 in only one environment | Token bound to policy in a different namespace or wrong auth path | Test login and token capabilities in the exact target namespace |
| Request doubles the namespace | Both header and URI include namespace | Pick a single routing style and inspect credential-redacted request URLs |
| Community Vault ignores `X-Vault-Namespace` unlike Enterprise | Lab lacks Enterprise namespaces | Remove namespace header; run Enterprise tests separately with a license |
| KV path looks right and health passes, read still fails | Health endpoint does not prove read permission on a mount | Test exact API/path using the workload token |

Never “fix” this by handing a root token to the Java app: that masks namespace misconfiguration and creates a severe security hole.

## 7. `vault kv` CLI, Raw `VaultTemplate`, and KV Operations Use Different Paths

### 7.1. CLI Actively Separates Mount and Key

```bash
# KV v2 mounted at payments-kv/ in the current namespace:
vault kv get -mount=payments-kv order-api/db

# Lab-only write example:
vault kv put -mount=payments-kv order-api/db \
  username=order_reader password=example-only
```

The `vault kv` CLI inspects the KV version and hits the right endpoint; for KV v2, the actual request goes to `payments-kv/data/order-api/db`. For the same relative key in KV v1 mount `kv1-legacy/`, the actual request goes to `kv1-legacy/order-api/db`.

Be careful **not to pass** `payments-kv/data/order-api/db` as the key when `-mount=payments-kv` is set: `data/` would be treated as **part of the key name**.

### 7.2. Raw `VaultTemplate.read` Needs the Engine API Route

`VaultTemplate.read("...")` sends requests **by relative HTTP API path**; it does not infer whether a KV mount is v1 or v2 on each read call.

```java
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

class RawVaultReadExample {
    private final VaultTemplate vault;

    RawVaultReadExample(VaultTemplate vault) {
        this.vault = vault;
    }

    VaultResponse readLegacyKv1() {
        return vault.read("kv1-legacy/order-api/db");
    }

    VaultResponse readKv2() {
        return vault.read("payments-kv/data/order-api/db");
    }
}
```

With raw `readKv2()`, `response.getData()` holds a map containing **`data` and `metadata`**, while business values live in the nested map `response.getData().get("data")`. With raw KV v1, `response.getData()` holds the business map directly.

### 7.3. `opsForKeyValue` Avoids Manual `data/` Prefixing

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public final class OrderDbSecretReader {

    private final VaultKeyValueOperations legacy;
    private final VaultKeyValueOperations payments;

    public OrderDbSecretReader(VaultTemplate vault) {
        this.legacy = vault.opsForKeyValue(
                "kv1-legacy", KeyValueBackend.KV_1);
        this.payments = vault.opsForKeyValue(
                "payments-kv", KeyValueBackend.KV_2);
    }

    public String readLegacyUser() {
        return requiredUsername(legacy.get("order-api/db"));
    }

    public String readPaymentsUser() {
        return requiredUsername(payments.get("order-api/db"));
    }

    private static String requiredUsername(VaultResponse response) {
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("KV secret not found");
        }

        Object value = response.getData().get("username");
        if (!(value instanceof String user) || user.isBlank()) {
            throw new IllegalStateException("KV username is missing");
        }
        return user;
    }
}
```

Key point: with the **KV abstraction** `opsForKeyValue("payments-kv", KV_2)`, `get("order-api/db")` normalizes the result into the KV data map without manually unwrapping two JSON `data` layers. With **raw `VaultTemplate.read`**, you still have to unwrap `data.data`.

Using two mounts above is strictly for **comparison**; never have a production workload read both legacy and new mounts concurrently without an explicit authorization and cutover plan.

### 7.4. Versioned API for CAS

```java
import java.util.Map;

import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.core.VaultVersionedKeyValueOperations;
import org.springframework.vault.support.Versioned;

class VersionedSnapshotReader {

    private final VaultVersionedKeyValueOperations kv2;

    VersionedSnapshotReader(VaultTemplate vault) {
        this.kv2 = vault.opsForVersionedKeyValue("payments-kv");
    }

    Versioned<Map<String, Object>> latest() {
        Versioned<Map<String, Object>> current =
                kv2.get("order-api/db");
        if (current == null) {
            throw new IllegalStateException("Missing versioned secret");
        }
        return current;
    }
}
```

`Versioned<Map<...>>` carries both **secret data** and the observed version. For optimistic concurrency, supply the **actual observed version** during CAS writes via the `Versioned` API. Never pass KV engine version `2` as the CAS value for a key currently at version `7`.

Some Spring Vault versions provide `opsForKeyValue("mount")` that auto-detects the backend version via mount introspection; that depends on API support and mount-read permissions. For predictability during upgrades, **explicitly declare `KeyValueBackend.KV_1` or `KV_2`** and verify it matches Vault configuration.

## 8. Spring Cloud Vault Property Sources: Logical Paths vs. HTTP Paths

For Spring Boot apps using Spring Cloud Vault Config, an illustrative **Vault Enterprise** configuration looks like:

```yaml
spring:
  application:
    name: order-api
  config:
    import: "vault://"
  cloud:
    vault:
      uri: https://vault.example.internal:8200
      namespace: org/payments
      authentication: KUBERNETES
      kubernetes:
        kubernetes-path: kubernetes
        role: order-api
      kv:
        enabled: true
        backend: payments-kv
        backend-version: 2
        application-name: order-api
        default-context: application
```

Key constraints:
- **Namespace:** `spring.cloud.vault.namespace=org/payments` attaches `X-Vault-Namespace` to requests managed by Spring Cloud Vault. **Remove this property** when testing against Community Vault without Enterprise namespaces.
- **Mount:** `spring.cloud.vault.kv.backend=payments-kv` is the mount name inside the namespace, **not `payments-kv/data`**.
- **Engine version:** `backend-version: 2` is the **KV engine version**, **not the secret entry's version**.
- **App context:** `application-name=order-api` together with active profiles and `default-context` determines property-source paths, unlike raw `VaultTemplate.read`.
- **Auth mount:** `kubernetes-path: kubernetes` is the **auth backend** path (`auth/kubernetes/login`), not a secrets engine.
- **Security:** never store Vault tokens, Kubernetes service account JWTs, passwords, or certificate material in YAML files or logs. For Kubernetes Auth, run Spring Vault in an environment with a valid workload identity and policy.

With `vault://` configured, Spring Cloud Vault accesses paths such as `payments-kv/data/order-api` or matching profile contexts. **Never** enter `payments-kv/data/` as `backend` assuming Spring will strip `data`. Property-source loading and profile precedence depend on your Spring Cloud Vault version; verify in integration tests.

If your app **does not use Spring Cloud Vault** and builds `VaultTemplate` manually, `spring.cloud.vault.namespace` **does not automatically apply** to a hand-built client. Configure namespaces through Spring Vault client infrastructure (such as `VaultClient`/headers or supported customizers) and test real requests. Avoid injecting headers inconsistently on isolated calls where login hits one namespace and secret reads hit another.

## 9. Compatibility Across Non-KV Secrets Engines

A Spring Vault application can use multiple engines and custom-named mounts. Below are illustrative routes **within the same namespace**, excluding `/v1/`:

| Engine | Illustrative Mount | Operation | API Path |
| --- | --- | --- | --- |
| KV v1 | `kv1-legacy/` | Read value | `kv1-legacy/order-api/db` |
| KV v2 | `payments-kv/` | Read value | `payments-kv/data/order-api/db` |
| KV v2 | `payments-kv/` | Read metadata | `payments-kv/metadata/order-api/db` |
| Transit | `crypto/` | Encrypt | `crypto/encrypt/customer-pii` |
| Transit | `crypto/` | Decrypt | `crypto/decrypt/customer-pii` |
| PKI | `certs/` | Issue certificate | `certs/issue/order-api` |
| Database | `database/` | Dynamic credentials | `database/creds/order-readonly` |
| Database | `database/` | Static credentials | `database/static-creds/order-service` |
| Token auth | `auth/token/` | Lookup self | `auth/token/lookup-self` |
| Kubernetes auth | `auth/kubernetes/` | Login role | `auth/kubernetes/login` |

**Mount-move pitfall:** if Transit is mounted at `crypto/` rather than `transit/`, calling `vaultTemplate.opsForTransit()` with no mount argument targets the wrong path. Spring Vault provides `opsForTransit("crypto")` for custom mounts (version-dependent), and likewise `opsForPki("certs")` for non-default PKI mounts. **Never** fix path issues by renaming keys or roles: Transit key `customer-pii` and PKI role `order-api` are resource names **inside** the engine.

Compatibility also depends on semantics:
- `database/creds/order-readonly` **mints a new leased credential** on every read; never call it as a health check.
- `database/static-creds/order-service` reads a fixed account password plus rotation metadata; do not treat its rotation TTL as a dynamic lease.
- PKI certificates, Transit key versions, and response wrapping have distinct lifecycles; they do not share KV v2 `data/metadata` semantics.
- Do not treat `auth/kubernetes/login` as a KV secret path; auth backends can also be mounted at custom paths such as `auth/k8s-prod/`.

A Vault server or plugin upgrade can alter **endpoint schemas and capabilities** even when the mount name stays identical. Write contract tests for every engine your application calls.

## 10. Upgrading KV v1 to KV v2 Without Breaking Paths

**Scenario:** production currently runs KV v1 mount `kv1-legacy/` serving Java `order-api` at `kv1-legacy/order-api/db`. Operations wants versioning and CAS, so they upgrade **this same mount** to KV v2.

**Actual changes:**

```text
Before migration (KV v1):
  GET /v1/kv1-legacy/order-api/db
  ACL: path "kv1-legacy/order-api/*"
  JSON: response.data.username

After migration (KV v2, SAME mount):
  GET /v1/kv1-legacy/data/order-api/db
  ACL: path "kv1-legacy/data/order-api/*"
  JSON: response.data.data.username
  Metadata: response.data.metadata.version
```

The mount name **remains `kv1-legacy`**, yet its internal API changed. Keeping `VAULT_ADDR`, policies, and key names alone is insufficient; you must update the client's backend version, all raw API paths, ACLs, and response parsing.

### 10.1. Phased Plan

| Phase | Actions | Exit Evidence / Gate |
| --- | --- | --- |
| **Discovery** | Inventory namespaces, KV v1 mounts, read/written paths, clients, policies, Spring config | Complete view of consumers and env variants; no hidden paths |
| **Staging test** | Clone **synthetic or sanitized** data; upgrade lab mount v1 → v2 | Evidence of data integrity plus path/ACL changes |
| **Policy prep** | Add KV v2 ACLs `.../data/...` and `.../metadata/...` as needed under least privilege | Test token has expected access and is denied out of scope |
| **App prep** | Client supports KV_1/KV_2 config, schema tests, readiness, feature flag/canary plan | New binary/config runs cleanly against target backend in staging |
| **Controlled maintenance** | Freeze writes to mount; schedule maintenance/cutover as mount is **temporarily unavailable** during upgrade | No unscheduled writers and verified backup/DR ready |
| **Upgrade** | Operator runs `vault kv enable-versioning kv1-legacy/` **once** in right namespace | `options.version=2` confirmed, conversion complete |
| **Cut over consumers** | Deploy KV v2 config/code and matching policies per plan | All consumers read `data/` cleanly; no legacy v1 raw reads remain |
| **Post-verification** | Read data with workload token; verify version/CAS, auth, audit, and error rates | Payloads, permissions, versions, and business behavior match baseline |
| **Stabilize** | Monitor errors, secret freshness, performance, and downstream behavior | Zero old instances using v1 routes; all services meet SLO |

**Do not launch the upgrade** just because the CLI reads secrets with `vault kv get`: the CLI auto-adapts to version, while raw Java clients and policies may still assume v1 paths.

### 10.2. Upgrade Commands on a Test Mount

```bash
# In lab, run with an operator token in the right namespace.
# Before:
vault secrets list -detailed
vault kv get -mount=kv1-legacy order-api/db

# Perform KV v1 -> KV v2 conversion (one-time; disrupts mount availability):
vault kv enable-versioning kv1-legacy/

# After:
vault secrets list -detailed
vault kv get -mount=kv1-legacy order-api/db
vault kv metadata get -mount=kv1-legacy order-api/db
```

`vault kv enable-versioning` **upgrades the engine on the mount**, unlike `vault kv metadata put` (which edits metadata for one key). Depending on data volume, conversion can take noticeable time and makes the mount unavailable while running. **Never blindly retry, kill the conversion, or delete the mount/storage to “fix” errors.** Monitor logs/status and follow your Vault version's official runbook.

In preparation, audit ACLs and active clients. Migrating KV v1 → v2 is not trivially reversible via `options.version=1`; prepare backup/restore and cutover fallbacks before running it.

### 10.3. What Must Change in the Spring Vault App

| Component | Before | After Mount Upgrade |
| --- | --- | --- |
| Raw read | `vault.read("kv1-legacy/order-api/db")` | `vault.read("kv1-legacy/data/order-api/db")` |
| KV ops | `opsForKeyValue("kv1-legacy", KV_1)` | `opsForKeyValue("kv1-legacy", KV_2)` |
| KV versioned ops | No native CAS | `opsForVersionedKeyValue("kv1-legacy")` if CAS needed |
| Spring Cloud Vault backend | `kv.backend=kv1-legacy` | **Keep same mount name** |
| Spring Cloud Vault `backend-version` | `1` | `2` |
| Read ACL | `kv1-legacy/order-api/*` | `kv1-legacy/data/order-api/*` |
| List ACL | `kv1-legacy/order-api/*` | `kv1-legacy/metadata/order-api/*` |
| Raw response JSON parser | `data.username` | `data.data.username` |
| Secret data version | None | Per-key version metadata now exists |

**Watch out for `data/`:** after upgrading, `opsForKeyValue(..., KV_2).get("order-api/db")` inserts `data/` automatically once. Do not change the **relative path** to `data/order-api/db`.

### 10.4. When Near-Zero Downtime Is Required: Parallel Migration to a New Mount

An alternative strategy is to **keep the old KV v1 mount**, create a new KV v2 mount (e.g., `payments-kv/`), and migrate consumers incrementally:

1. Operator creates the new KV v2 mount in the target namespace.
2. Select keys to migrate and use a controlled migration tool to read from source and write to target; never print secret payloads to consoles or CI logs.
3. Reconcile key counts, schemas, and values **via protected verification**; version history/metadata does not carry over automatically between mounts.
4. Create KV v2 read policies for target workload tokens without carrying over overly broad legacy permissions.
5. Canary one workload group on the new mount and verify data and functionality.
6. Manage *writes during transition*: freeze writes, perform reconciled dual-writes, or enforce a single source of truth so source and target never drift.
7. Move all consumers, revoke legacy read permissions, and retire the old mount per governance after the rollback window closes.

**Benefit:** consumers can cut over independently without forcing all clients to change simultaneously. **Cost:** you must manage consistency, permissions, and temporary secret duplication; copying v1 secrets to v2 does not migrate historical versions automatically.

### 10.5. What Rollback Actually Means

- **Binary/config rollback:** you can revert to the previous app version **only if the mount/API and old data remain compatible**. After an in-place KV v2 upgrade, a binary expecting raw KV v1 **will not work by redeploying alone**.
- **KV v2 data rollback:** reading an older retained version and writing its payload as a **new version** (preferably with CAS) is an intentional data recovery action that does not change engine version.
- **Mount/cluster rollback:** requires backups/snapshots, DR procedures, and dedicated risk planning—not simply flipping `enable-versioning` backwards.
- **Parallel-mount rollback:** apps can switch back to the old mount only if data remained complete, synced, and properly permissioned; verify before shifting traffic.

**Rule:** always specify “rolling back what”—binary, config, secret content, mount, or Vault server—because each has a different lifecycle and risk profile.

## 11. Spring Vault / Vault Server Upgrades: Verifying Compatibility Contracts

Upgrading **Spring Vault**, **Spring Cloud Vault**, **Spring Framework/Boot**, **JDK**, **HashiCorp Vault server**, or **secrets engine plugins** are distinct changes. Some differences introduce breaking changes even when the `/v1/` URI prefix stays unchanged.

### 11.1. Dependency Matrix to Record in the Runbook

| Component | Pin / Verify | Why |
| --- | --- | --- |
| Vault server | Deployed version, edition, seal/HA/replication settings | APIs may add behaviors or restrict endpoints, namespaces, and auth |
| Secrets engine mount | Type, path, `options.version`, plugin/running version | Alters routing/responses, TTLs, and capabilities |
| Spring Vault | Artifact/release, JDK baseline, Spring Framework compatibility | Alters Java APIs, HTTP clients, and KV ops/session manager behavior |
| Spring Cloud Vault | Release train/BOM compatible with Spring Boot | Property names, ConfigData, profile paths, auth/session lifecycle |
| Auth plugin | `auth/...` mount, role, token policies, namespace | Login path differs from secret path; token scope affects every call |
| PKI/Transit/Database | Mount/role/key paths, lease/rotation/algorithms | Non-KV response semantics may change |
| TLS and HTTP client | CA chain, hostname verification, proxy/sidecar behavior | Even right paths fail if clients cannot connect/handshake |

**Read release notes for the exact source-to-target version pair**; never apply “current” documentation blindly to an older system. Use a verified dependency BOM rather than mixing arbitrary versions of Spring Vault, Spring Cloud Vault, and Boot.

### 11.2. Contract Tests Must Verify *Behavior*, Not Just Compilation

A test that compiles against a new library does not guarantee **runtime behavior**:

- KV v1/v2 routes match real mounts and responses parse accurately.
- Token logins use the right namespace and auth role; renewal/re-auth preserves permissions.
- KV v2 CAS conflicts reject stale writers without silent retries causing lost updates.
- Dynamic credentials retain lease TTL/renew/revoke; DB user rotation updates connection pools.
- Static DB credentials return current passwords without mistaking rotation TTL for leases.
- Transit encrypt/decrypt targets the right mount/key/version; PKI certificates have valid chains/SANs/expiry.
- URL path encoding, TLS, service mesh/proxies, and HA/standby redirects match client settings.
- ConfigData/profiles resolve in the right precedence order without accidentally reading a different default context.

Newer library releases may add, rename, deprecate, or alter defaults on APIs. For example, newer Spring Vault provides an overload that auto-detects KV versions, yet older apps cannot rely on nonexistent overloads or mount-detection calls when tokens lack introspection rights. **Test against your project's actual library version**, rather than copying examples written for the latest release.

## 12. Integration Test Scenarios by Namespace and Engine

### 12.1. Two Separate Lab Environments

**Vault Community lab:** create `kv1-legacy/` (v1) and `payments-kv/` (v2) in the root namespace; use a Testcontainers Vault dev instance to test engine routing, CAS, and ACLs. **Do not test Enterprise namespaces** on Community and assume namespace features are verified.

**Vault Enterprise staging:** create two isolated namespaces (such as `org/payments/` and `org/billing/`), each mounting KV v2 under the same name `payments-kv/` with distinct synthetic data and separate auth roles/policies. Authenticate with each namespace's workload identity and verify neither can read the other's keys.

### 12.2. Java Integration Test Verifying Paths

JUnit 5 example assuming the test harness already builds `VaultTemplate` **with the right auth and namespace** and provisions both mounts via a **test** admin setup. This core assertion block plugs into a suitable Testcontainers/staging setup:

```java
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.core.VaultVersionedKeyValueOperations;
import org.springframework.vault.support.VaultResponse;
import org.springframework.vault.support.Versioned;

import static org.junit.jupiter.api.Assertions.*;

final class VaultPathCompatibilityIT {

    private final VaultTemplate vault;

    VaultPathCompatibilityIT(VaultTemplate vault) {
        this.vault = vault;
    }

    @Test
    void bothMountsReturnExpectedSchema() {
        VaultKeyValueOperations oldOps = vault.opsForKeyValue(
                "kv1-legacy", KeyValueBackend.KV_1);
        VaultKeyValueOperations newOps = vault.opsForKeyValue(
                "payments-kv", KeyValueBackend.KV_2);

        VaultResponse oldValue = oldOps.get("order-api/db");
        VaultResponse newValue = newOps.get("order-api/db");

        assertNotNull(oldValue);
        assertNotNull(newValue);
        assertEquals("legacy-reader", oldValue.getData().get("username"));
        assertEquals("new-reader", newValue.getData().get("username"));

        VaultVersionedKeyValueOperations versioned =
                vault.opsForVersionedKeyValue("payments-kv");
        Versioned<Map<String, Object>> current =
                versioned.get("order-api/db");

        assertNotNull(current);
        assertTrue(current.getVersion().getVersion() >= 1);
        assertEquals("new-reader", current.getData().get("username"));
    }
}
```

**Example limitations:** JUnit does not inject `VaultTemplate` automatically here. Real projects use `@SpringBootTest` with Spring injection, or construct the client in setup and pass it into the fixture. Values `legacy-reader` and `new-reader` must be provisioned by the lab operator beforehand. Never use a Vault dev root token to claim ACLs or Enterprise namespaces are verified.

Alongside the positive test, include a negative test using a reader token scoped only to `payments-kv/data/order-api/*` and assert it **cannot read** `payments-kv/data/billing-api/...`, sensitive metadata/configs, or other namespaces.

### 12.3. Regression Test Table

| ID | Change or Mismatch Tested | Required Assertion |
| --- | --- | --- |
| **T01** | KV v1 right mount/path | `GET kv1-legacy/order-api/db` returns exact v1 payload |
| **T02** | KV v2 right mount/path | `GET payments-kv/data/order-api/db` returns `data.data` and metadata |
| **T03** | KV v2 raw path missing `data/` | No accidental data from other routes; test catches error |
| **T04** | Passing `data/order-api/db` to KV abstraction | Must not silently succeed as a valid key |
| **T05** | Comparing `opsForKeyValue(KV_1/KV_2)` | Matches respective fixture secrets without mixing namespaces |
| **T06** | KV v2 read version N | Returns version N data/metadata; current version unchanged |
| **T07** | KV v2 CAS with stale observed version | Conflict error; newer writer's data preserved |
| **T08** | Different v1/v2 read capabilities | Old policy cannot read KV v2 `data/...` without proper ACL |
| **T09** | `LIST` on `metadata/...` | Token lists key names yet cannot read secret contents unless granted |
| **T10** | Namespace `org/payments/` | Namespace-scoped token reads payments payload |
| **T11** | Namespace `org/billing/` with identical mount/key | Reads billing payload only; zero payments data leakage |
| **T12** | Wrong header or doubled namespace | Blocked/fails rather than misrouting and passing falsely |
| **T13** | Spring Cloud Vault `backend-version: 1 → 2` | ConfigData fetches right keys and profile order without doubling `data` |
| **T14** | Moving Transit mount `transit/ → crypto/` | `opsForTransit("crypto")` works without targeting wrong keys |
| **T15** | Custom PKI and Database mounts | `issue`, `creds`, `static-creds` match expected roles and policies |
| **T16** | In-place KV v1 → v2 staging migration | Data reconciliation PASSES; v2 clients PASS; old v1 clients FAIL cleanly |
| **T17** | New Spring Vault / Cloud Vault version | Compile + auth + request schema + startup/lease lifecycle PASS |
| **T18** | 403 policy denial vs. 404 wrong path | Properly classified without falling back to a root token |
| **T19** | Vault network interruption post-upgrade | Retries/readiness obey SLO without secret leaks or duplicate writes |
| **T20** | Canary/parallel-mount rollback | Data and ACLs stay valid without namespace drift |

**Note:** never treat `GET /sys/health=200` alone as PASS: health checks do not prove a workload token has permissions or hits the right namespace/engine.

## 13. Post-Upgrade Troubleshooting: Find the Broken Layer Before Fixing

| Symptom | First Layer to Check | Safe Verification |
| --- | --- | --- |
| Java gets 404 while `vault kv get` works | CLI handles KV v2 automatically; raw Java still uses v1 path | Compare raw API route (`.../data/...`) and `KeyValueBackend` |
| Code reports missing `username` field | Parsing KV v2 response with KV v1 JSON logic | Compare `response.data.username` vs. `response.data.data.username`; use KV abstraction |
| Data returns, yet from wrong env/team | Identical mount/key names across namespaces | Operator checks `X-Vault-Namespace`, token/auth role, mount accessor |
| 403 after migration | ACL still uses v1 path or policy lives in wrong namespace | Check ACLs on `.../data/...` and `.../metadata/...` using workload token |
| Secret missing despite right logical path | Mount moved, disabled, or different context/profile | Compare mount table, `spring.cloud.vault.kv.backend`, and app context |
| One client works while another fails | Two app/Spring config versions active during rollout | Inspect effective config per instance and credential-redacted routes |
| `vault kv get` works, `vault list` fails | KV v2 `list` requires the `metadata/` route | Grant `list` on the metadata folder without over-granting `read` |
| CAS mismatch after upgrade | Used stale secret version or passed KV engine version `2` as CAS | Re-read `metadata.version` and handle conflicts before retrying |
| Vault healthy yet auth fails | Wrong auth backend, namespace, or token role | Verify exact `auth/<mount>/login`, workload claims, and policies |
| Spring Cloud Vault misses properties | Wrong `spring.config.import`, app name, profile, default context, or namespace | Check property sources/precedence and logical paths **without** printing values |
| Transit/PKI/Database fails after move | Mount changed without updating operation backend | Check `crypto/encrypt/...`, `certs/issue/...`, `database/creds/...` |
| HTTP client TLS fails after upgrade | Changed CA chain, truststore, HTTP library, or proxy | Verify hostname, cert chain, mTLS; never disable TLS verification |
| Retries flood DB with new users | Using `GET database/creds` as health/polling | Use proper lease lifecycle and safe read-only smoke paths |

**Recommended investigation order:**

```text
1. Right Vault server / cluster / TLS?
2. Right namespace (if Enterprise)?
3. Right workload token, auth mount, and policies?
4. Right secrets engine mount, type, and engine version?
5. Right HTTP route and method?
6. Right relative path, query params, payload, and response schema?
7. Right secret version / lease / rotation lifecycle?
8. Does the Java consumer actually apply the new data?
```

Never rush to add `*` to ACLs or swap in a root token when steps 4–6 are the real culprit. When collecting evidence, log only **sanitized namespace and mount/path templates**, HTTP status class, `request_id`, non-sensitive version metadata, and test outcomes; never log tokens or secret payloads. Paths themselves can contain sensitive identifiers, so redact them per organizational policy.

## 14. Verifiable Upgrade Lab Exercise

**Assignment:** A system has Vault KV v1 `kv1-legacy/` serving Java `order-api`, and plans to move to KV v2 and prepare to run inside Enterprise namespace `org/payments/`. The semantic meaning of `order-api/db` must not change; `billing` users must never read `payments` data.

### Part A — Lock the Contract Before Upgrading

1. Start a **Community test** Vault with two mounts, `kv1-legacy/` (v1) and `payments-kv/` (v2), with distinct synthetic values at key `order-api/db`.
2. Record `type` and `options.version` per mount from admin output; verify `/v1/` in the URI does not identify the engine version.
3. Read each mount via CLI `vault kv get -mount=...`.
4. Read via raw HTTP API and `VaultTemplate.read` using v1/v2 routes and compare response schemas.
5. Read via `opsForKeyValue(KV_1/KV_2)` using the **same relative key**, confirming accurate data without inserting `data/`.
6. Use a `read`-only token to attempt unauthorized `list`/`write` calls; confirm least privilege.

### Part B — Test In-Place Migration on a Dedicated Mount

1. Create a **migration-test-only** KV v1 mount (e.g., `migration-lab/`), write synthetic secrets, and record expected payloads.
2. Author and verify **before/after** policies using an operator; grant a workload token access only to the matching paths.
3. Ensure no writers are updating test paths concurrently.
4. Run `vault kv enable-versioning migration-lab/` during a test window.
5. Verify the mount now reports `options.version=2`; raw `migration-lab/data/...` reads work and version metadata appears.
6. Confirm old clients reading raw `migration-lab/<key>` fail, while updated KV_2 clients succeed.
7. Write a new version with `options.cas` matching the observed version; test a stale CAS write and verify zero data loss.
8. Test missing `metadata/` permissions while keeping `data/` permissions to observe how `list` and `read` ACLs differ.

### Part C — Independent Enterprise Namespace Testing

1. On **Vault Enterprise staging**, create `org/payments/` and `org/billing/`, both with mount `payments-kv/` holding distinct synthetic values.
2. Create two separate workload auth roles, tokens, and policies, and verify with matching `X-Vault-Namespace` headers.
3. Configure Spring Cloud Vault `spring.cloud.vault.namespace=org/payments` with KV backend `payments-kv`, and run smoke tests.
4. Switch to the billing token/namespace; verify it reads **only** billing fixtures and cannot read payments by guessing paths.
5. Intentionally configure a duplicated namespace prefix to verify tests catch routing mistakes.
6. Document the boundary: these steps **do not apply to Community Vault**.

### Part D — Verify Dependent Components After Cutover

1. Java workload reads the right KV v2 version/fields; readiness turns UP only after contract tests pass.
2. Transit on a custom mount encrypts/decrypts test data under proper policies.
3. PKI on a custom mount issues a synthetic certificate; verify SAN/chain/expiry.
4. Database dynamic/static credentials resolve from exact endpoints; verify lease/rotation and live JDBC connections.
5. Simulate a Vault timeout during cutover; app neither writes plaintext nor falls back to a root token.
6. Execute planned canary and rollback of **binary/config or parallel mount**; confirm no regression to stale data.

**Acceptance criteria:** every request hits the right namespace, mount, engine version, and data; path/ACL shifts are proven by negative tests; no legacy Java client still relies on v1 APIs once a mount is v2; downstream components run on valid credentials.

## 15. Pre-Upgrade Production Checklist

- [ ] Inventoried **server URL, namespace, mount, engine type/version, relative secret path, HTTP method, and schema** for every workload.
- [ ] Cross-checked actual Vault mounts and `options.version`, auditing all hardcoded raw paths.
- [ ] Confirmed everyone distinguishes `/v1/` (API prefix), `options.version=2` (KV engine mode), `metadata.version=N` (secret revision), and Java library version.
- [ ] `vault kv` CLI, Spring Vault KV ops, and raw `VaultTemplate` use proper path representations without doubling `data/`.
- [ ] For Enterprise namespaces, `X-Vault-Namespace` is configured consistently with workload tokens/auth/policies scoped to the target namespace.
- [ ] Namespace is never placed in both header and request path without an explicit routing design.
- [ ] Custom mount paths are explicitly configured for KV/Transit/PKI/Database; auth mounts are never confused with secret mounts.
- [ ] KV v1 → v2 upgrades have a scheduled maintenance window or parallel-mount strategy, plus verified backup/DR and rollback steps.
- [ ] ACLs are updated from KV v1 paths to KV v2 `data/` and `metadata/` without granting arbitrary extra privileges.
- [ ] Spring Vault, Spring Cloud Vault, Boot, JDK, and Vault server versions are pinned and cross-checked against source-to-target release notes.
- [ ] Tested with **workload identities**, covering read/write/CAS as needed, plus 403, 404, wrong namespace, and wrong path.
- [ ] ConfigData `vault://`, application/profile/default-context resolution is tested rather than guessed from secret names.
- [ ] Lease, token, PKI, Transit, and database role lifecycles are tested individually rather than assuming generic “KV semantics” everywhere.
- [ ] Canary/rolling rollout defines real readiness checks, error budgets, and binary/config rollback aligned with mount state.
- [ ] Logs, traces, and metrics contain zero tokens, plaintext, private keys, passwords, or sensitive paths.
- [ ] Post-upgrade evidence proves both schema correctness and exact **logical addressing**, not merely health 200.

## 16. References

1. [HashiCorp Vault — HTTP API and `/v1/` Prefix](https://developer.hashicorp.com/vault/api-docs)
2. [HashiCorp Vault — KV v1/v2, `data` and `metadata` Routes](https://developer.hashicorp.com/vault/docs/secrets/kv)
3. [HashiCorp Vault — KV v2 HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2)
4. [HashiCorp Vault — Upgrading KV v1 to KV v2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2/upgrade)
5. [HashiCorp Vault — Namespaces (Enterprise)](https://developer.hashicorp.com/vault/docs/enterprise/namespaces)
6. [HashiCorp Vault — Namespace Structure and Mount Paths](https://developer.hashicorp.com/vault/docs/enterprise/namespaces/namespace-structure)
7. [HashiCorp Vault — System Mounts API](https://developer.hashicorp.com/vault/api-docs/system/mounts)
8. [Spring Vault — Vault Client Access](https://docs.spring.io/spring-vault/reference/vault/vault-client.html)
9. [Spring Vault — `VaultKeyValueOperations`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultKeyValueOperations.html)
10. [Spring Vault — `VaultVersionedKeyValueOperations`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultVersionedKeyValueOperations.html)
11. [Spring Cloud Vault — Vault Enterprise Namespace Support](https://docs.spring.io/spring-cloud-vault/reference/advanced-topics.html)
12. [Spring Cloud Vault — Secret Backends and KV Properties](https://docs.spring.io/spring-cloud-vault/reference/secret-backends.html)
