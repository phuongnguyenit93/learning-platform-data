# Managing Multiple Identities, Namespaces, and Mounts in One Application

A Java application using **Spring Vault** sometimes needs to access multiple data domains: reading configuration for an order service, retrieving connection credentials for a billing system, calling Transit to encrypt data, and fetching certificates from PKI. These operations may reside across **multiple namespaces, multiple secrets engine mounts**, and execute under **different Vault identities**. If the application relies on a single `VaultTemplate` and an overly permissive token, a path-selection bug or tenant mix-up can cause secrets from one domain to be used in another.

This lesson belongs to the **Application Integration** chapter of the `SPRING_VAULT` module. It covers separating the three dimensions—**identity, namespace, and mount**—designing clearly scoped clients, calling KV/Transit/PKI via `VaultTemplate`, managing tokens/leases, testing authorization, and operating safely. Namespaces in the examples are a feature of **Vault Enterprise or HCP Vault Dedicated**; if using Vault Community, you can still apply the same separation of identities and mounts within an existing namespace.

## 1. Three Non-Interchangeable Configuration Dimensions

| Component | Question it answers | Example | Risk if misconfigured |
| --- | --- | --- | --- |
| **Identity / token** | Who is calling Vault and what are they permitted to do? | Workload `order-api`, role `billing-reader` | Over-privileged access, wrong token used, or inability to revoke the right session. |
| **Namespace** | Which Vault domain handles the request? | `commerce/`, `finance/` | Reading the wrong domain, logging into the wrong auth mount, or failing despite a valid path. |
| **Mount path** | Which secrets engine or auth method serves the API? | `config/` (KV v2), `transit-pay/` (Transit), `auth/kubernetes/` | Calling the wrong backend, mixing KV v1/v2, or writing policies against the wrong path. |
| **Endpoint** | Which Vault cluster are we connecting to? | `https://vault.example.internal:8200` | Hitting the wrong environment, TLS errors, or loss of connectivity. |

**A real request has at least four coordinates:** endpoint + namespace + token/identity + API path. For example:

```text
Endpoint:    https://vault.example.internal:8200
Namespace:   commerce/
Identity:    order-api (Kubernetes auth → Vault token)
API path:    config/data/app/runtime
Method:      GET
```

Another request inside the same process:

```text
Endpoint:    https://vault.example.internal:8200
Namespace:   finance/
Identity:    billing-reader (AppRole auth → Vault token)
API path:    config/data/app/runtime
Method:      GET
```

Even though `config/data/app/runtime` is identical, **the namespace and token differ**, so access results and policies also differ.

```mermaid
flowchart LR
    APP["Spring Boot Application"] --> ORDER["Orders VaultOperations"]
    APP --> BILL["Billing VaultOperations"]
    ORDER --> OID["Identity order-api"]
    ORDER --> ONS["Namespace commerce/"]
    BILL --> BID["Identity billing-reader"]
    BILL --> BNS["Namespace finance/"]
    ONS --> OCFG["config/ KV v2"]
    ONS --> OTRANS["transit-pay/ Transit"]
    BNS --> BCFG["config/ KV v2"]
    BNS --> BPKI["pki-internal/ PKI"]
    OID -.-> OCFG
    BID -.-> BCFG
```

The diagram depicts **logical scope**, not a requirement that each backend use a separate TCP connection. Multiple clients can hit the same Vault cluster and share securely configured HTTP infrastructure, but **tokens, namespaces, and session lifecycles must never bleed into one another**.

## 2. When Do You Need Multiple Vault Identities?

Having multiple features in one application does not automatically require multiple tokens. There are three design options:

| Design | Best fit when | Trade-offs |
| --- | --- | --- |
| **Single workload identity, minimal policy** | Same trust boundary, shared lifecycle, permissions across a few mounts | Simpler; blast radius equals the sum of permissions granted to the workload. |
| **Multiple separate identities/sessions** | Need permission isolation across features, accounts, or namespaces; distinct logins and TTLs | More complex; all identities still live inside the same process unless services are split. |
| **Split into separate services/processes** | Data domains require strong isolation or distinct operational ownership | Cleaner boundary; adds inter-service communication and deployment overhead. |

**Multiple `VaultTemplate` beans do not create a process-level security boundary.** If a process suffers code execution, any tokens loaded in memory can be abused. When two domains have strict trust separation, split them into two workloads with distinct service accounts rather than just creating two beans.

With multiple identities inside one application, clarify:

1. Which identity initializes via AppRole / Kubernetes / IAM or equivalent workload auth?
2. Which namespace does each identity's token belong to, what policies does it carry, and what are its TTL/renewal rules?
3. Is an identity permitted to call parent/child or cross-namespace APIs under administrator-approved rules?
4. Who decides which identity a business operation uses? This must be trusted server logic, never chosen arbitrarily from user parameters.
5. If one identity is revoked, should other features continue running per dependency rules?

Workload identities must follow **least privilege**. Never use a `root` token, namespace admin token, or human operator token just to simplify application setup.

## 3. Namespace: Vault Enterprise Isolation Scope

Vault Enterprise namespaces provide isolated logical spaces for secrets engines, auth methods, ACL policies, identity entities/groups, and tokens. A namespace is specified via `X-Vault-Namespace` or a fully qualified API path; with Spring Vault, pick one consistent convention for the client.

Example HTTP request to a KV mount inside namespace `commerce/`:

```http
GET /v1/config/data/app/runtime HTTP/1.1
Host: vault.example.internal:8200
X-Vault-Namespace: commerce
X-Vault-Token: <token-of-order-api>
```

For namespace `finance/`, the API path can look identical:

```http
GET /v1/config/data/app/runtime HTTP/1.1
Host: vault.example.internal:8200
X-Vault-Namespace: finance
X-Vault-Token: <token-of-billing-reader>
```

**Namespace is not automatically inferred from mount name** `config`. The header or full path determines where Vault routes the request. For nested namespaces such as `organization/commerce`, supply the full namespace path matching the listener and deployment policy.

Practical notes:

- **Vault Community** does not support Enterprise namespaces; do not configure a namespace header expecting Enterprise-grade tenant isolation.
- On **HCP Vault Dedicated**, the top-level admin namespace is typically `admin`, so the effective path may be `admin/commerce`; never assume every cluster uses a top-level `root` like self-managed Vault Enterprise.
- The caller must hold a token/identity authorized inside the target namespace. Setting the header correctly **does not grant permission**.
- Namespaces may have their own `auth/kubernetes/` or `auth/approle/` mounts; login requests must also execute in the right namespace context, not only subsequent secret reads.
- Certain `sys/` endpoints are namespace-restricted, especially cluster-wide administrative endpoints. Never use application tokens to attempt administrative operations.

### Verifying Context with the CLI

Assuming operations has created namespaces `commerce` and `finance`, two CLI sessions using appropriate identities:

```bash
# Inspect namespace/mount metadata in an Enterprise test environment.
VAULT_NAMESPACE=commerce vault secrets list
VAULT_NAMESPACE=finance  vault secrets list

# Two mounts with the same name "config" can hold different data.
VAULT_NAMESPACE=commerce vault kv get -mount=config app/runtime
VAULT_NAMESPACE=finance  vault kv get -mount=config app/runtime
```

These commands succeed **only if** the CLI token holds permissions for the corresponding namespace and path. Never use a root token's output to conclude that a workload can read the path. When logging in via CLI per identity, verify which namespace the token belongs to and where commands are sent.

## 4. Mount: Auth Mounts vs. Secrets Engine Mounts

In Vault, a mount is the path where a backend is registered. Two categories are easily confused:

| Mount type | Examples | Typical API | Used for |
| --- | --- | --- | --- |
| **Authentication** | `auth/kubernetes/`, `auth/approle-billing/` | `auth/kubernetes/login` | Authenticating workloads and issuing Vault tokens. |
| **KV v1** | `legacy-config/` | `legacy-config/app/runtime` | Storing unversioned key/value pairs. |
| **KV v2** | `config/` | `config/data/app/runtime` | Versioned secrets; read/write APIs include `/data/`. |
| **Transit** | `transit-pay/` | `transit-pay/encrypt/orders` | Encrypting/decrypting while Vault retains key material. |
| **PKI** | `pki-internal/` | `pki-internal/issue/order-service` | Issuing certificates from a configured role. |
| **Database** | `db-creds/` | `db-creds/creds/report-reader` | Issuing leased dynamic credentials. |

An organization might have `config/` in **both namespaces** and `transit-pay/` in one namespace. A single namespace can also host `config/` and `config-secondary/`; **each mount is an independent logical backend**.

Specifically for KV v2:

```text
CLI:       vault kv get -mount=config app/runtime
HTTP GET:  /v1/config/data/app/runtime
Vault ACL: path "config/data/app/runtime" { capabilities = ["read"] }
```

When using `opsForKeyValue("config", KeyValueBackend.KV_2)`, Spring Vault handles the KV v2 `/data/` prefix automatically. **Never pass** `"config/data/app/runtime"` into `get(...)`, because the library builds the path from the mount and API version.

### Policies Scoped by Namespace and Mount

Example policy for identity `order-api` in **namespace `commerce`**:

```hcl
# Read only the order service configuration.
path "config/data/app/runtime" {
  capabilities = ["read"]
}

# Encrypt data via Transit; no key administration rights.
path "transit-pay/encrypt/orders" {
  capabilities = ["update"]
}
```

Policy for `billing-reader` in **namespace `finance`**:

```hcl
path "config/data/app/runtime" {
  capabilities = ["read"]
}

path "db-creds/creds/report-reader" {
  capabilities = ["read"]
}
```

The HCL blocks can share **identical relative paths** while belonging to two different namespaces. Actual policies must be authored and attached in the right namespace (or under an admin-approved parent policy model). Never use wildcards like `config/*` or `secret/*` merely to save typing.

## 5. Mapping Application Features to Vault Contexts

Before writing code, build a mapping table using only trusted configuration values:

| Feature | Vault namespace | Workload identity | Mount | Effective permission |
| --- | --- | --- | --- | --- |
| Read order config | `commerce` | `order-api` | `config` (KV v2) | `read config/data/app/runtime` |
| Encrypt order reference | `commerce` | `order-api` | `transit-pay` | `update transit-pay/encrypt/orders` |
| Read reporting config | `finance` | `billing-reader` | `config` (KV v2) | `read config/data/app/runtime` |
| Fetch reporting DB creds | `finance` | `billing-reader` | `db-creds` | `read db-creds/creds/report-reader` |

From this table, each business operation picks a **fixed context**: `orderService.readConfig()` uses `ordersVault`, while `billingService.readConfig()` uses `billingVault`. If dynamic tenants are added later, use a provisioned and audited registry rather than building namespaces/mounts from arbitrary request input.

Context selection is a **server-controlled decision**. A user must never be able to submit `"namespace": "finance"` to trick the application into using `billing-reader`'s token when they are only authorized to view orders.

## 6. Creating Two Independent `VaultTemplate` Beans in Spring Vault 4.1

The example below uses **Spring Vault 4.1+** with `VaultClient.builder().defaultNamespace(...)` and `VaultTemplate(VaultClient, ClientAuthentication)`. For brevity, each identity uses an **externally provided test token**. In real systems, replace that with AppRole/Kubernetes/IAM workload authentication and an appropriate session manager.

```java
import java.net.URI;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

@Configuration
public class MultiVaultClientsConfiguration {

    @Bean("ordersVault")
    VaultOperations ordersVault(
            @Value("${app.vault.endpoint}") URI uri,
            @Value("${app.vault.orders.namespace}") String namespace,
            @Value("${app.vault.orders.token}") String token) {
        return scopedTemplate(uri, namespace, token);
    }

    @Bean("billingVault")
    VaultOperations billingVault(
            @Value("${app.vault.endpoint}") URI uri,
            @Value("${app.vault.billing.namespace}") String namespace,
            @Value("${app.vault.billing.token}") String token) {
        return scopedTemplate(uri, namespace, token);
    }

    // Helper strictly for integration test examples using pre-supplied tokens.
    private static VaultOperations scopedTemplate(
            URI uri, String namespace, String token) {

        if (namespace.isBlank() || token.isBlank()) {
            throw new IllegalArgumentException("Incomplete Vault context");
        }

        VaultClient client = VaultClient.builder()
                .endpoint(VaultEndpoint.from(uri))
                .defaultNamespace(namespace)
                .build();

        return new VaultTemplate(client, new TokenAuthentication(token));
    }
}
```

Sample configuration:

```yaml
app:
  vault:
    endpoint: ${VAULT_ADDR}
    orders:
      namespace: ${ORDERS_VAULT_NAMESPACE}
      token: ${ORDERS_VAULT_TOKEN}
    billing:
      namespace: ${BILLING_VAULT_NAMESPACE}
      token: ${BILLING_VAULT_TOKEN}
```

**Place these token variables only in test environments or runtime secret sources.** Never commit tokens or place real tokens into `application.yml` in a repository. This illustration highlights **two identities and two namespaces**; in production, static tokens limit rotation/renewal and increase credential exposure risk.

Benefits of this setup:

1. Bean `ordersVault` always sends `X-Vault-Namespace: commerce` with the token issued to identity `order-api`.
2. Bean `billingVault` always sends `X-Vault-Namespace: finance` with the token issued to identity `billing-reader`.
3. Both target the same endpoint while **sharing neither `SessionManager` nor token**.
4. `VaultClient` can be reused across threads within its scope; never mutate its default namespace while handling requests.

Note: the `VaultClient`/builder API above is from **Spring Vault 4.1+**. If a project uses Spring Vault 3.x, use that version's `RestTemplate`/client namespace-header configuration, or configure Spring Cloud Vault for a **single default namespace**. Do not copy 4.1 APIs straight into a 3.x project without checking the actual version.

### Reading KV v2 Through Explicitly Named Beans

```java
import java.util.Map;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class ApplicationSecretReaders {

    private final VaultOperations ordersVault;
    private final VaultOperations billingVault;

    public ApplicationSecretReaders(
            @Qualifier("ordersVault") VaultOperations ordersVault,
            @Qualifier("billingVault") VaultOperations billingVault) {
        this.ordersVault = ordersVault;
        this.billingVault = billingVault;
    }

    public String ordersDatabaseHost() {
        return readString(ordersVault, "config", "app/runtime", "db-host");
    }

    public String billingDatabaseHost() {
        return readString(billingVault, "config", "app/runtime", "db-host");
    }

    private static String readString(
            VaultOperations vault, String mount, String path, String field) {
        VaultResponse response = vault.opsForKeyValue(
                mount, KeyValueBackend.KV_2).get(path);
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Vault secret missing");
        }
        Object value = response.getData().get(field);
        if (!(value instanceof String) || ((String) value).isBlank()) {
            throw new IllegalStateException("Required secret field missing");
        }
        return (String) value;
    }
}
```

`get("app/runtime")` is a **relative path inside the mount**. The exact same Java expression targeting a different `VaultOperations` reads a separate secret because the namespace and token differ. Validate returned schema fields before use, and never log the response or password/API key fields.

If both datasets reside **in the same namespace and under the same identity**, you can reuse one `VaultOperations` and simply vary the mount via `opsForKeyValue("config-a", KV_2)` and `opsForKeyValue("config-b", KV_2)`. Multiple clients are only needed when identity, namespace, or session lifecycle truly differ.

## 7. Combining Multiple Secrets Engines in the Same Namespace

Example where an identity in namespace `commerce` reads KV and calls Transit across two mounts:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Map;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrderReferenceEncryption {

    private final VaultOperations ordersVault;

    public OrderReferenceEncryption(
            @Qualifier("ordersVault") VaultOperations ordersVault) {
        this.ordersVault = ordersVault;
    }

    public String encryptReference(String reference) {
        String base64 = Base64.getEncoder().encodeToString(
                reference.getBytes(StandardCharsets.UTF_8));
        VaultResponse response = ordersVault.write(
                "transit-pay/encrypt/orders",
                Map.of("plaintext", base64));

        if (response == null || response.getData() == null
                || !(response.getData().get("ciphertext") instanceof String)) {
            throw new IllegalStateException("Transit returned no ciphertext");
        }
        return (String) response.getData().get("ciphertext");
    }
}
```

Clearly distinguish **mount path** from **key name**: in `transit-pay/encrypt/orders`, `transit-pay` is the mount and `orders` is the key name. Similarly, `pki-internal/issue/order-service` consists of mount `pki-internal` and role `order-service`. Never construct key names, roles, or mounts from unvalidated client input outside an allowlist.

Spring Vault offers typed APIs to avoid manual path concatenation (`opsForTransit("transit-pay")`, `opsForPki("pki-internal")`, `opsForKeyValue("config", KV_2)`). Direct `write` above intentionally highlights the underlying HTTP request. Transit expects Base64-encoded plaintext while Vault retains key material; business secrets must still be protected in memory and logs.

## 8. Managing `ClientAuthentication` and Token Lifecycles per Scope

Static tokens in Section 6 are strictly **test fixtures**. For real workloads, each scope should have its own authentication and token management strategy:

- **Kubernetes auth:** bind roles to the appropriate service account, Kubernetes namespace, and audience. A Kubernetes namespace is **not** a Vault Enterprise namespace.
- **AppRole:** for workloads with provisioned RoleID/SecretID pipelines; protect SecretID and consider response wrapping for delivery.
- **Cloud IAM (AWS/GCP/Azure):** leverage platform-issued identities, eliminating static Vault tokens.
- **Vault Agent:** can handle workload authentication and token renewal, though you must evaluate agent topology if one process requires two distinct identities.

Spring Vault provides `ClientAuthentication` and `SessionManager`. For renewable tokens, `LifecycleAwareSessionManager` renews tokens and handles re-login when renewal is no longer possible. **Each identity must have its own session lifecycle** so a single token is never reused across multiple namespaces or roles. Never store a shared mutable global like `currentVaultToken` and swap it per request.

When an AppRole or Kubernetes auth mount resides in another namespace, **the login request itself must also target the right namespace and auth path** before `VaultTemplate` uses the issued token for subsequent calls. With `VaultClient.builder().defaultNamespace(...)`, the default namespace applies to requests sent through that built client. If an authentication implementation creates its own HTTP client, configure the same namespace on the login channel as well—do not assume every implementation inherits headers from `VaultTemplate`.

**Dynamic leases** from database or PKI engines also require scope tracking: `lease_id`, namespace, identity, and issuing mount. If using `SecretLeaseContainer` or custom lease tracking, own separate instances/lifecycles per scope so you never renew or revoke a lease belonging to another namespace. Cache/tracking keys can be scoped by `(endpoint, namespace, identity, mount, path)` rather than `path` alone.

## 9. Context Router: Locking Down Identity Selection

A dangerous anti-pattern is a controller directly accepting:

```java
// Never do this:
// clientSuppliedNamespace + clientSuppliedMount + clientSuppliedKey
//   → selects a privileged token and calls Vault.
```

A caller could alter `namespace` or `mount`, turning the application into a *confused deputy*: the application holds permissions across multiple domains and performs unauthorized operations on behalf of a lower-privileged caller.

A safer pattern maps business actions to fixed configurations:

Use an enum or registry containing only pre-provisioned scopes, while still checking principal authorization before using any scope.

In large multi-tenant systems, a registry can map an **authenticated tenant** to a provisioned Vault context. That registry needs an allowlist, update lifecycle, auditing, and caps on created clients/sessions. Avoid creating a brand-new `VaultTemplate` per request, as that causes explosion of sessions, sockets, tokens, and renewal tasks.

## 10. Spring Cloud Vault and Multiple Namespaces: Limits of Default Configuration

When using **Spring Cloud Vault Config** to load `PropertySource` values at startup, setting:

```yaml
spring:
  cloud:
    vault:
      namespace: commerce
```

configures the `X-Vault-Namespace` header for requests managed by Spring Cloud Vault in the **default context**. This works cleanly when an application operates within **one** primary namespace.

To both load startup config from `commerce` and read runtime resources from `finance`, build a **second runtime client** with its own namespace and authentication as shown in Section 6—or split into separate services if policy dictates. Never assume declaring two `spring.cloud.vault.namespace` entries or mutating the property at runtime automatically spawns two independent auth sessions.

Spring Cloud Vault supports multiple configuration secret backends/mounts, which is separate from multiple identities. Every backend mount is read using Spring Cloud Vault's configured identity; adding another backend **does not create a new workload identity**.

## 11. Common Errors and How to Verify

| Symptom | Check | Fix |
| --- | --- | --- |
| 403 on KV/Transit | Are token, policy, HTTP method, and namespace all right? | Tighten/fix ACL in the proper scope; never add wildcard rights. |
| 404 even though secret exists | Wrong namespace, mount, KV v1/v2, or path? | Cross-check API path and mount metadata. |
| Login rejected | Auth mount, role, and namespace of the **login request**? | Fix the authentication channel; do not swap in another scope's token. |
| Token/lease expired | Can the scope's `SessionManager` still renew/re-login? | Monitor lifecycle and revoke in the matching scope. |
| One client reads another domain's data | Overly broad token or router letting clients choose scope? | Restrict ACLs, enforce business authorization, re-test with workload token. |
| Timeout / 5xx | Network, Vault cluster, or proxy? | Bounded retries; do not confuse with permission failures. |

Log and trace a non-sensitive `scope_alias`, never tokens or secret contents. When testing cross-domain denial, include positive controls for both identities so a network or auth failure isn't mistaken for isolation.

## 12. Integration Testing Against a Real Vault

Against a test Vault Enterprise/HCP instance with `commerce` and `finance` namespaces, two identities, and a `config` KV mount in each, seed distinct **dummy** data:

```bash
VAULT_NAMESPACE=commerce vault kv put -mount=config app/runtime \
  db-host=orders-db.test

VAULT_NAMESPACE=finance vault kv put -mount=config app/runtime \
  db-host=billing-db.test
```

Then run the matrix using **each workload's own token** (never an admin token):

| Test ID | Action | Expected |
| --- | --- | --- |
| M01 | `ordersVault` reads `config/app/runtime` | Receives `orders-db.test`. |
| M02 | `billingVault` reads the same path | Receives `billing-db.test`. |
| M03 | `ordersVault` reads a forbidden path in `commerce` | Permission denied; receives no secret. |
| M04 | Use orders token to call `finance` namespace | Rejected by policy/namespace setup; strictly no finance data. |
| M05 | Call KV v2 using raw path without `/data/` | Fails or hits unexpected endpoint; not treated as global Vault error. |
| M06 | Valid `ordersVault` with wrong Transit mount | Fails with clear classification. |
| M07 | Revoke or expire billing token | Orders keeps working; billing reports scoped error. |
| M08 | Interrupt Vault connectivity for one client | Never overwrites the other client's token/namespace. |
| M09 | Restart application | Both clients initialize with proper token/session and namespace before use. |
| M10 | Principal lacks permission to choose `BILLING_CONFIG` | Application rejects **before** calling Vault. |
| M11 | Same-named `config` mount in two namespaces | No mixing of caches, paths, data, or audit trails. |
| M12 | Dynamic lease issued and revoked in proper scope | Never renews/revokes the other domain's lease. |

A simple JUnit 5 integration test assuming beans are configured as in Section 6 and dummy data is seeded:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class MultiVaultScopeIntegrationTest {

    @Autowired
    ApplicationSecretReaders readers;

    @Test
    void sameMountAndPathInDifferentNamespacesStayIndependent() {
        assertEquals("orders-db.test", readers.ordersDatabaseHost());
        assertEquals("billing-db.test", readers.billingDatabaseHost());
        assertNotEquals(
                readers.ordersDatabaseHost(),
                readers.billingDatabaseHost());
    }
}
```

The test above **is not sufficient** to prove ACLs deny cross-namespace access; add negative tests using the orders token against the finance namespace along with a separate positive control for finance. If a negative test fails due to timeout or broken auth/cluster downtime, never report namespace isolation as passing.

On **Vault Community**, run tests for **multiple mounts and multiple identities within one namespace** and skip Enterprise-namespace tests. Never simulate namespaces by prepending `"finance/"` to a secret path and claiming Vault Enterprise isolation is tested.

## 13. Observability, Operations, and Migration Strategy

Monitor login/renewal, token and lease TTLs, latency, and 403/404 errors by `scope_alias` and backend. Use non-sensitive labels; never record tokens, SecretIDs, plaintext, or ciphertext.

When migrating to a new namespace or mount, provision auth roles and ACLs first, test with workload tokens, migrate backend data, then update fixed mappings. Revoke old permissions after verification. **Never silently fall back** to the old namespace, as that hides migration bugs and breaks authorization boundaries.

## 14. Key Takeaways

- **Identity** determines permissions; **namespace** selects the logical domain; **mount** selects the backend.
- Maintain separate `VaultTemplate`/sessions per scope; enforce authorization in both the application and Vault ACLs.
- KV v2 uses the `/data/` HTTP prefix; `opsForKeyValue("config", KV_2)` handles it automatically. Real namespaces require Vault Enterprise/HCP Dedicated.
- Test cross-domain access with workload tokens and manage token/lease lifecycles per scope.

## References

- HashiCorp Vault — [Namespaces](https://developer.hashicorp.com/vault/docs/enterprise/namespaces) and [Best practices for namespaces and mount paths](https://developer.hashicorp.com/vault/docs/enterprise/namespaces/namespace-structure).
- HashiCorp Vault — [HTTP API](https://developer.hashicorp.com/vault/api-docs), [KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2), and [Policies](https://developer.hashicorp.com/vault/docs/concepts/policies).
- Spring Vault — [Vault Client Access](https://docs.spring.io/spring-vault/reference/vault/vault-client.html), [VaultTemplate API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html), and [Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html).
- Spring Cloud Vault — [Enterprise namespace configuration](https://docs.spring.io/spring-cloud-vault/docs/current/reference/html/index.html#vault.enterprise-namespace-support).
