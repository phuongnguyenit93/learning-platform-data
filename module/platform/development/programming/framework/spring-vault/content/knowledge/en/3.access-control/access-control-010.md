# Designing Policies per Service and per Environment in Spring Vault

Suppose an organization runs two Java applications: `orders-api` handling orders and `invoices-api` issuing invoices. Both use **Spring Vault** to read secret configuration from **HashiCorp Vault**; `orders-api` also uses Transit encryption, while `invoices-api` needs mTLS certificates from PKI. Each application is deployed across **development**, **staging**, and **production**. If every process shared one Vault token or received `path "secret/*"`, a bug or compromise in a test environment could create unintended access to production secrets.

The solution is to design **ACL policies per service, per environment, and per responsibility**. The `orders-api` token in development can only perform operations approved in development; production tokens access only production resources; and secret-rotation jobs use a separate identity and policy from runtime services. More importantly, permissions must be verified against the **actual API paths** called by `VaultTemplate`, not just policy names or secret names in docs.

This lesson belongs to the **Access Control** chapter of the **SPRING_VAULT** module. It walks through the design and rollout workflow from permission matrices, naming conventions, Kubernetes/AppRole auth roles, HCL policies, KV v2, Transit, PKI, and tokens/leases to integration testing, monitoring, and troubleshooting.

## 1. Learning Outcomes

After this lesson, you can:

- Design a **service × environment × operation × API path** permission matrix instead of sharing one policy across all workloads.
- Distinguish **isolation by Vault cluster**, **Vault namespace**, **mount path**, and **KV prefix**, along with the protection limits of each.
- Write minimal ACLs for KV v2 `data/`/`metadata/`, Transit encrypt/decrypt, PKI issue, and dynamic database credentials.
- Separate **runtime readers**, **rotation writers**, **certificate issuers**, and **operators** into distinct identities and roles.
- Attach the right policies to Kubernetes auth roles or AppRoles per environment; manage token TTLs/leases independently.
- Supply mounts and logical keys via Spring Vault configuration without putting tokens or root credentials in source code.
- Use positive and negative tests to confirm no cross-service/cross-environment access and no unnecessary write/delete permissions.
- Roll out policies via IaC with change reviews, monitoring, and controlled rollbacks.

## 2. Permission Model: Identity First, Path Second

Vault decisions flow through independent layers:

```mermaid
flowchart TD
    A["orders-api Pod in production"] --> B["Kubernetes auth role orders-api-prod"]
    B --> C["Vault token + orders-api-prod-runtime policy"]
    C --> D{"Vault ACL: method + path + capability"}
    D -->|"read: kv-prod/data/orders-api/runtime"| E["Production config KV v2"]
    D -->|"update: transit-prod/encrypt/orders-pii"| F["Allowed Transit key"]
    D -->|"Missing permission / wrong path"| G["403 permission denied"]
    H["orders-rotation Job in production"] --> I["Separate auth role + token"]
    I --> J["orders-api-prod-writer policy"]
    J --> K["create/update: kv-prod/data/orders-api/runtime"]
```

To design cleanly, distinguish:

| Component | Function | What it does NOT guarantee by itself |
| --- | --- | --- |
| **Workload identity** | Identifies the logging-in Pod/ServiceAccount or AppRole | Does not grant secret-read permissions |
| **Auth role** | Binds identity, issues tokens with policies and TTL | Not equivalent to a PKI/database engine role |
| **Vault token** | Credential carrying effective permissions and lifecycle | A valid token does not mean every secret is readable |
| **ACL policy** | Defines allowed API paths and capabilities | Does not guarantee key existence, CAS match, or PKI role acceptance |
| **Secrets engine** | Handles KV/Transit/PKI/database after ACL | Does not replace workload identity controls |

In this model, **a policy name creates no permission boundary**. A policy named `orders-api-prod-runtime` containing `path "kv-prod/data/*"` still has a wide blast radius. Real protection comes from the **HCL rules** and **which identity receives that policy**.

## 3. Choose Environment Boundaries Before Writing HCL

Not every system uses the same Vault layout. Isolation can be structured in several ways:

| Isolation style | Example | Strengths | Notes |
| --- | --- | --- | --- |
| **Independent clusters** | Separate Vault dev and Vault prod | Clean infrastructure, token, and admin separation | Requires separate IaC/configs; a dev token cannot normally work on prod cluster |
| **Vault namespaces** (when supported) | Namespaces `team/dev`, `team/prod` | Partitions auth mounts, secrets engines, and policies within supported deployments | Vault namespaces **differ** from Kubernetes namespaces; verify client/header namespace |
| **Dedicated mounts in one cluster** | KV v2 `kv-dev/` and `kv-prod/` | Distinct API paths, easy per-environment policies | Permissions and admin accounts still require review against cross-access |
| **Different prefixes in one mount** | `kv/data/dev/orders-api` and `kv/data/prod/orders-api` | Convenient when sharing one mount | Boundary relies solely on ACL/paths; wildcards can easily over-expose |

You do not have to combine every layer at once. For security-sensitive products, production usually needs stronger administrative separation than dev; the exact choice depends on deployment topology and organizational requirements. Regardless of layout, verify **a token in environment A has no business permissions in environment B**.

In the examples below, we assume **one Vault cluster using separate mounts**:

| Environment | KV v2 mount | Transit mount | PKI mount | Services |
| --- | --- | --- | --- | --- |
| Development | `kv-dev/` | `transit-dev/` | `pki-dev/` | `orders-api`, `invoices-api` |
| Staging | `kv-stage/` | `transit-stage/` | `pki-stage/` | `orders-api`, `invoices-api` |
| Production | `kv-prod/` | `transit-prod/` | `pki-prod/` | `orders-api`, `invoices-api` |

These mount names are **architectural illustrations** only. In real systems, confirm exact mount names, secrets engine types, and KV versions from administrator-verified Vault config; never assume mounts are always named `secret`.

## 4. Build an Access Matrix Before Granting Permissions

Each row captures a **workload identity + environment + action**. Start from the real requests Java emits, not from a "just-in-case" list of capabilities.

| Workload | Environment | Business action | API path (excluding `/v1/`) | Capability |
| --- | --- | --- | --- | --- |
| `orders-api` runtime | Dev | Read config | `kv-dev/data/orders-api/runtime` | `read` |
| `orders-api` runtime | Dev | Encrypt PII | `transit-dev/encrypt/orders-pii` | `update` |
| `orders-api` runtime | Prod | Read config | `kv-prod/data/orders-api/runtime` | `read` |
| `orders-api` runtime | Prod | Encrypt PII | `transit-prod/encrypt/orders-pii` | `update` |
| `invoices-api` runtime | Prod | Read config | `kv-prod/data/invoices-api/runtime` | `read` |
| `invoices-api` certificate job | Prod | Request cert | `pki-prod/issue/invoices-client` | `update` |
| `orders-rotation` job | Prod | Create/update config | `kv-prod/data/orders-api/runtime` | `create`, `update` |
| `orders-db-client` (if used) | Prod | Fetch dynamic creds | `db-prod/creds/orders-ro` | `read` |

Turn the matrix into **negative rules**:

- `orders-api` runtime must not read `kv-prod/data/invoices-api/runtime`.
- A development token must not read `kv-prod/data/orders-api/runtime` if environments share a cluster.
- A read-only config runtime must not POST/DELETE at `kv-prod/data/orders-api/runtime`.
- An encrypt-only token must not decrypt via `transit-prod/decrypt/orders-pii` if business logic does not need it.
- Runtime must not modify `auth/kubernetes/role/*`, `sys/policies/acl/*`, or `sys/mounts/*`.
- A rotation job needs neither `list` across all keys nor `destroy` on KV versions.

For every permission, record **business justification, owner, and review cadence**. Permissions without a clear use case should be removed rather than "kept in case we need them later".

## 5. HCL Policies per Service and Environment

### 5.1. `orders-api` in Development

```hcl
# orders-api-dev-runtime.hcl
# Use only when KV v2 is actually mounted at kv-dev/.
path "kv-dev/data/orders-api/runtime" {
  capabilities = ["read"]
}

# Service only encrypts data; cannot decrypt or administer Transit keys.
path "transit-dev/encrypt/orders-pii" {
  capabilities = ["update"]
}
```

A token carrying only this policy cannot read production data, has no `list` in KV metadata, and cannot modify secrets.

### 5.2. `orders-api` in Production

```hcl
# orders-api-prod-runtime.hcl
path "kv-prod/data/orders-api/runtime" {
  capabilities = ["read"]
}

path "transit-prod/encrypt/orders-pii" {
  capabilities = ["update"]
}
```

Similar naming keeps management tidy, yet the ACL contents **must point to the matching environment's mounts**. Never attach both `orders-api-dev-runtime` and `orders-api-prod-runtime` to an auth role just because they belong to the same application.

### 5.3. `invoices-api` in Production

```hcl
# invoices-api-prod-runtime.hcl
path "kv-prod/data/invoices-api/runtime" {
  capabilities = ["read"]
}
```

If certificate issuance runs in a **separate job**, keep PKI permissions out of the runtime service. Policy for the job:

```hcl
# invoices-cert-prod-issuer.hcl
path "pki-prod/issue/invoices-client" {
  capabilities = ["update"]
}
```

The `invoices-client` PKI role still governs subjects, allowed domains/SANs, and TTLs. An ACL allowing `issue/` **does not mean** the job can edit `pki-prod/roles/invoices-client` or request certificates for arbitrary domains.

### 5.4. KV Rotation Job Must Have Its Own Identity

```hcl
# orders-api-prod-writer.hcl
path "kv-prod/data/orders-api/runtime" {
  capabilities = ["create", "update"]
}
```

With KV v2, `create` and `update` cover creating new keys or updating existing contents. They differ from `read`. If the job simply pushes new configuration from an approved source, it does not need to read old secrets. If it must inspect current CAS/version, review the exact request and **add only** the relevant metadata/data read permission when required.

Do not grant:

```text
kv-prod/metadata/orders-api/*
kv-prod/delete/orders-api/runtime
kv-prod/destroy/orders-api/runtime
kv-prod/data/invoices-api/*
```

These paths are listed for **reviewing unnecessary permissions**, not as an HCL policy. In particular, soft-deleting the latest version via DELETE `kv-prod/data/<key>` and permanently destroying versions via POST `kv-prod/destroy/<key>` use different paths/capabilities; a writer does not need either.

## 6. Per-Environment Permissions Must Match Exact KV v2 APIs

Even a clearly named policy fails if `data/` is omitted. Example:

```hcl
# ANTI-PATTERN for KV v2:
path "kv-prod/orders-api/runtime" {
  capabilities = ["read"]
}
```

Meanwhile Spring Vault calls:

```text
GET /v1/kv-prod/data/orders-api/runtime
```

The right rule is:

```hcl
path "kv-prod/data/orders-api/runtime" {
  capabilities = ["read"]
}
```

Commonly needed KV v2 paths:

| Operation | API path on mount `kv-prod/` | Capability |
| --- | --- | --- |
| Read content | `kv-prod/data/orders-api/runtime` | `read` |
| Create/update content | `kv-prod/data/orders-api/runtime` | `create`/`update` as needed |
| Soft-delete latest version | `kv-prod/data/orders-api/runtime` (DELETE) | `delete` |
| View metadata/version history | `kv-prod/metadata/orders-api/runtime` | `read` |
| List key names under prefix | `kv-prod/metadata/orders-api` (LIST) | `list` |
| Soft-delete specified versions | `kv-prod/delete/orders-api/runtime` (POST) | `update` |
| Undelete versions | `kv-prod/undelete/orders-api/runtime` (POST) | `update` |
| Permanently destroy versions | `kv-prod/destroy/orders-api/runtime` (POST) | `update` |
| Delete metadata and all versions | `kv-prod/metadata/orders-api/runtime` (DELETE) | `delete` |

**Never grant `list` just so a service can read one fixed key.** LIST on KV v2 hits `metadata/`, returning **key names** that can disclose system structure. If an inventory tool genuinely needs listing in production, assign a dedicated inventory policy/identity scoped to the approved prefix.

## 7. Use Distinct Auth Roles to Bind Distinct Policies

HCL policies only take effect when bound to the right workload's token. With Kubernetes auth—assuming the auth mount is `auth/kubernetes/`—administrators can define independent roles:

```bash
# Administrative commands in an authorized environment.
# Assumes Kubernetes auth backend is configured and policies already exist.

vault write auth/kubernetes/role/orders-api-dev \
  bound_service_account_names=orders-api \
  bound_service_account_namespaces=development \
  token_policies=orders-api-dev-runtime \
  token_ttl=30m

vault write auth/kubernetes/role/orders-api-prod \
  bound_service_account_names=orders-api \
  bound_service_account_namespaces=production \
  token_policies=orders-api-prod-runtime \
  token_ttl=30m

vault write auth/kubernetes/role/orders-rotation-prod \
  bound_service_account_names=orders-rotation \
  bound_service_account_namespaces=production \
  token_policies=orders-api-prod-writer \
  token_ttl=15m
```

In this example, the same ServiceAccount name `orders-api` appears in two different **Kubernetes namespaces**, yet maps to two Vault auth roles with different policies. Kubernetes namespace names **do not automatically isolate Vault namespaces**; the final boundary still depends on actual auth role bindings, token policies, and cluster/mount separation.

Depending on environment configuration, also verify audience/JWT issuer, bound service accounts, TTL, and Kubernetes auth backend settings. Most importantly, a workload must not be able to freely pick a role outside the identity Vault binds to it.

### When Using AppRole Instead of Kubernetes

Batch jobs or services outside Kubernetes can use AppRole. Create **separate AppRoles per service/environment**, protect RoleID/SecretID, and attach the corresponding policy. Never reuse a production SecretID in dev, and never put RoleIDs/SecretIDs into Git or CI logs.

Keep the roles clearly separated:

| Role kind | Example | Responsibility |
| --- | --- | --- |
| Auth role | `auth/kubernetes/role/orders-api-prod` | Binds workload and issues Vault tokens/policies |
| PKI role | `pki-prod/roles/invoices-client` | Restricts certificate attributes allowed for issuance |
| Database role | `db-prod/roles/orders-ro` | Defines how dynamic DB credentials are created |

**Sharing the word "role" does not link these objects.** Token ACLs must permit the business endpoints such as `pki-prod/issue/invoices-client` or `db-prod/creds/orders-ro`.

## 8. Configure Spring Vault per Environment Without Embedding Tokens

In Spring Vault, `VaultKeyValueOperations` works with KV v2 using **mount** and **logical key**. Once `KV_2` is selected, the library handles `data/` for read/write operations; do not add `data/` to the key manually.

Example service reading mount/key from deployment configuration:

```java
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public final class OrdersRuntimeSecrets {

    private final VaultKeyValueOperations kv;
    private final String runtimeKey;

    public OrdersRuntimeSecrets(
            VaultTemplate vaultTemplate,
            @Value("${app.vault.kv-mount}") String kvMount,
            @Value("${app.vault.runtime-key}") String runtimeKey) {
        // These values are managed by deployment config, never taken from user requests.
        this.kv = vaultTemplate.opsForKeyValue(kvMount, KeyValueBackend.KV_2);
        this.runtimeKey = runtimeKey;
    }

    public Map<String, Object> load() {
        VaultResponse response = kv.get(runtimeKey);
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Missing required runtime configuration");
        }
        return response.getData();
    }
}
```

Example configuration **containing no token**:

```yaml
# application-dev.yml
app:
  vault:
    kv-mount: kv-dev
    runtime-key: orders-api/runtime
```

```yaml
# application-prod.yml
app:
  vault:
    kv-mount: kv-prod
    runtime-key: orders-api/runtime
```

With the dev config, the emitted request is `GET /v1/kv-dev/data/orders-api/runtime`. With the prod config, it is `GET /v1/kv-prod/data/orders-api/runtime`. Tokens are obtained through environment-appropriate **ClientAuthentication/session management**; never let clients accept a mount name from an external user's query parameter.

**Spring profile configuration is not an authorization mechanism.** Even if code or profiles are altered to point at `kv-prod`, a dev token must still lack permission to read `kv-prod/data/...` (if sharing a cluster). True isolation is enforced by **Vault auth identities and ACLs**.

### When Using Spring Cloud Vault

Spring Cloud Vault loads configuration via backend/context/profile rules, unlike manual `VaultTemplate` calls. An application may automatically fetch shared contexts like `application` depending on config. Therefore:

1. Check the configured KV backend and version.
2. Record **every API path** actually generated for application/context/profile.
3. Grant `read` only for the required context list; avoid opening `kv-prod/data/*` out of habit.
4. Test startup with the actual workload token and deployed profiles/environments.

Never assume that just because `VaultTemplate.opsForKeyValue("kv-prod", KV_2).get("orders-api/runtime")` succeeds, every property source Spring Cloud Vault loads will also succeed.

## 9. Transit, PKI, and Database: One Endpoint per Permission, One Boundary per Environment

### 9.1. Encrypt-Only Transit for `orders-api`

```hcl
# Dev
path "transit-dev/encrypt/orders-pii" {
  capabilities = ["update"]
}

# Production: place in a separate production policy, never attach to dev tokens.
path "transit-prod/encrypt/orders-pii" {
  capabilities = ["update"]
}
```

These two blocks are shown side by side for comparison, **not as a recommendation to put both into one policy for the same token**. If a producer only encrypts, do not grant `transit-prod/decrypt/orders-pii`. Transit keys and management rights at `transit-prod/keys/orders-pii` belong strictly to operators.

### 9.2. PKI Roles per Environment

```hcl
path "pki-dev/issue/invoices-client" {
  capabilities = ["update"]
}
```

```hcl
path "pki-prod/issue/invoices-client" {
  capabilities = ["update"]
}
```

In practice, use **two separate policies** issued to two separate auth roles. Beyond ACLs, each environment's PKI role must restrict allowed domains/SANs and TTLs appropriately. Never let a dev certificate be issued for a production domain just because both share the role name `invoices-client`.

### 9.3. Dynamic Database Credentials per Role

If production `orders-api` fetches read-only SQL users from the database engine:

```hcl
path "db-prod/creds/orders-ro" {
  capabilities = ["read"]
}
```

This permits calling the credential-issuing endpoint for the configured **database role**; it does not permit modifying `db-prod/roles/orders-ro` or `db-prod/config/...`. Issued credentials may carry a **lease ID and TTL**, whose lifecycle must be managed independently of the Vault token's TTL.

Never bundle KV, Transit, PKI, and database rights into every service. Keep only the endpoints matching the workload's **genuine needs** in that environment.

## 10. Token TTLs, Leases, and Policy Updates

A solid authorization design also defines **how long tokens and dynamic secrets live**:

| Object | Issuer / mechanism | Necessary governance |
| --- | --- | --- |
| Runtime Vault token | Kubernetes/AppRole auth role with per-service/env policy | TTL, renewable/max TTL, re-login, revocation when needed |
| KV v2 secret | KV engine, versioned | CAS, retention, workflow-controlled soft-delete/destroy |
| Dynamic DB credential | Database role via `creds/<role>` | Lease renewal/revocation or fetching fresh credentials |
| PKI certificate | PKI role via `issue/<role>` | Certificate validity, re-issuance, and keypair management |
| Transit ciphertext | `encrypt/<key>` operation | Transit key/version management under separate policy |

If Spring Vault's session manager needs self-lookup/self-renewal and effective policies lack self-service rights, consider:

```hcl
path "auth/token/lookup-self" {
  capabilities = ["read"]
}

path "auth/token/renew-self" {
  capabilities = ["update"]
}
```

In many setups, the `default` policy already supplies some self-service rights, yet tokens can be issued without `default`. Add these only if the stack genuinely needs them. Having `update` on `renew-self` does not make a non-renewable token renewable, and **renewal never expands ACLs**.

Likewise, never grant `auth/token/*` or `sys/leases/*` broadly to services. Dynamic-secret leases use dedicated endpoints like `sys/leases/renew` and `sys/leases/revoke`; because requests carry the lease ID in the payload, evaluate API scope/limits and lease-manager responsibilities before granting access.

## 11. Use Policy Templates/IaC, Yet Always Review the Final HCL

With many services and environments, copy-pasting HCL makes it easy to mix up `kv-dev` and `kv-prod`. You can use a template in an IaC pipeline:

```hcl
# PIPELINE TEMPLATE ONLY — DO NOT LOAD DIRECTLY INTO VAULT.
# The IaC renderer substitutes {{kv_mount}} and {{service}} with controlled values.
path "{{kv_mount}}/data/{{service}}/runtime" {
  capabilities = ["read"]
}
```

Example approved input values:

| Parameter | Dev | Prod |
| --- | --- | --- |
| `kv_mount` | `kv-dev` | `kv-prod` |
| `service` | `orders-api` | `orders-api` |
| Output policy name | `orders-api-dev-runtime` | `orders-api-prod-runtime` |

After rendering, inspect the generated HCL:

```hcl
# Rendered output for production:
path "kv-prod/data/orders-api/runtime" {
  capabilities = ["read"]
}
```

Vault ACL HCL **does not natively interpret** `{{kv_mount}}` or `{{service}}` as runtime variables. They are strictly template placeholders that the pipeline/IaC must substitute **before applying the policy**. Never allow path variables to accept untrusted inputs; allowlist mount and service names, since a misplaced `*` or `+` can widen scope dramatically.

### Recommended Deployment Workflow

1. **Define requirements:** build the service × environment × operation × path matrix, separating runtimes and jobs.
2. **Review boundaries:** cluster/namespace/mounts and per-environment auth role paths.
3. **Render:** from version-controlled IaC/source, generate the final HCL for each policy.
4. **Review diffs:** check policy names, actual mounts, wildcards, capabilities, and unexpected admin paths.
5. **Apply using an admin identity:** never use a runtime token to write policies.
6. **Bind auth roles:** match ServiceAccount/AppRole and policy per environment.
7. **Test permissions:** with a token issued by that role, run both allowed requests and requests that must be blocked.
8. **Deploy the application:** update mount/config matching the policy; monitor `403`, login failures, token renewal failures, and secret reads.
9. **Rollback/revoke:** if a policy is overly broad or breaks access, restore the approved version and re-verify tokens/policies; assess affected tokens/sessions.

Example administrative command to apply a reviewed policy:

```bash
# Operator/IaC uses an identity with policy-management rights, not an application token.
vault policy write orders-api-prod-runtime orders-api-prod-runtime.hcl
vault policy read orders-api-prod-runtime
```

Never treat "HCL loaded without syntax errors" as the definition of done: a syntactically valid policy can still grant `read` on the wrong mount or enable cross-service access.

## 12. Wildcards, `deny`, and Permissions That Easily Break Boundaries

Two anti-patterns:

```hcl
# ANTI-PATTERN: runtime token can read every production service's secrets.
path "kv-prod/data/*" {
  capabilities = ["read"]
}

# ANTI-PATTERN: overly broad; touches metadata and version-management endpoints.
path "kv-prod/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}
```

Do not rely on "there will be a `deny` rule blocking everything else" instead of writing narrow paths. Vault enforces **pattern-precedence rules** and capability merging across policies; `*`/`+` wildcards are not simple regular expressions. Even a policy containing `deny` must be tested on the exact effective API paths rather than eyeballing the HCL.

For instance, when `orders-api` only needs to read one key, **the safest and most auditable approach** is usually a single `path "kv-prod/data/orders-api/runtime" { capabilities = ["read"] }`, not `kv-prod/data/*` patched with exclusions.

Special capabilities like `sudo` are for system endpoints requiring elevated privileges, never a fix for `403` errors caused by wrong mounts or missing `data/`. Root tokens must never be used by services.

## 13. Verifying Permissions with the Right Identity and Environment

Test at two layers: the token's **effective capabilities** and **real requests**. For KV v2, `vault kv get` takes mount/logical key; `vault token capabilities` takes the **API path**.

```bash
# Run with a token obtained from the orders-api-prod auth role in an authorized test/prod Vault.
# Expected: read.
vault token capabilities kv-prod/data/orders-api/runtime

# Expected: update.
vault token capabilities transit-prod/encrypt/orders-pii

# Expected: deny.
vault token capabilities kv-dev/data/orders-api/runtime
vault token capabilities kv-prod/data/invoices-api/runtime
vault token capabilities kv-prod/metadata/orders-api
vault token capabilities kv-prod/destroy/orders-api/runtime
vault token capabilities sys/policies/acl/orders-api-prod-runtime

# Run a real secret read in the test environment.
vault kv get -mount=kv-prod orders-api/runtime
```

`vault token capabilities` calls a self-inspection capability API, which may require auxiliary rights like `sys/capabilities-self` (often provided by `default`). If the token cannot execute the command, use an admin-approved inspection method; **never grant broad administrative permissions to runtime** just to run diagnostics.

When environments live on **two independent clusters**, sending a dev token to prod may fail at authentication (because it does not exist on the prod cluster), rather than returning an ACL `403`. What matters is proving **no cross-environment access is allowed**; distinguish *unauthenticated* from *unauthorized on a path within the same cluster*.

### Minimum Test Matrix

| Test case | `orders-dev` token | `orders-prod` token | `orders-rotation-prod` token |
| --- | --- | --- | --- |
| GET `kv-dev/data/orders-api/runtime` | Allowed | Denied | Denied |
| GET `kv-prod/data/orders-api/runtime` | Denied | Allowed | Denied if writer only has write rights |
| POST write `kv-prod/data/orders-api/runtime` | Denied | Denied | Allowed when create/update fit |
| GET `kv-prod/data/invoices-api/runtime` | Denied | Denied | Denied |
| LIST `kv-prod/metadata/orders-api` | Denied | Denied | Denied |
| POST `transit-prod/encrypt/orders-pii` | Denied | Allowed | Denied |
| POST `transit-prod/decrypt/orders-pii` | Denied | Denied | Denied |
| POST `kv-prod/destroy/orders-api/runtime` | Denied | Denied | Denied |
| Edit `auth/kubernetes/role/orders-api-prod` | Denied | Denied | Denied |

This matrix assumes the auth roles live in the **same Vault cluster**, policies contain only the stated permissions, and test fixtures exist. When separate clusters are actually used, replace cross-cluster checks with tests verifying each environment's authentication and network boundaries.

## 14. Integration Testing with Spring Vault

Rather than only reading static HCL, build an integration test against a dedicated Vault instance/namespace or prepared test environment:

1. Provision separate KV v2 mounts simulating dev/prod; create keys `orders-api/runtime` and `invoices-api/runtime` with **dummy data**.
2. Create policies from IaC outputs and auth roles with separate identities for reader/writer.
3. Instantiate separate `VaultTemplate`/sessions, each logging in with its own workload token.
4. Run valid GETs, cross-service GETs, cross-environment GETs, and forbidden LIST, POST, and DELETE calls.
5. Verify allowed Transit encrypt and denied decrypt if the use case only encrypts.
6. If testing PKI/database, use a test PKI CA and test database; verify PKI roles/leases separately.
7. Assert the **authorization error code** on negative tests; never treat a `404` from a missing key as proof of ACL denial.
8. Cross-check the HTTP paths actually sent by Spring Vault against the permission matrix.

Pseudocode illustrating the idea (not a standalone runnable JUnit class):

```java
// ordersProdClient and ordersDevClient use two separate sessions/workload identities.
assertDoesNotThrow(() ->
    ordersProdClient.opsForKeyValue("kv-prod", KV_2)
                    .get("orders-api/runtime"));

assertForbidden(() ->
    ordersProdClient.opsForKeyValue("kv-prod", KV_2)
                    .get("invoices-api/runtime"));

assertForbidden(() ->
    ordersDevClient.opsForKeyValue("kv-prod", KV_2)
                   .get("orders-api/runtime"));
```

`assertForbidden` must verify the appropriate ACL error code and ensure the target key actually exists in the test; `assertThrows(Exception.class)` alone is insufficient since network errors also throw exceptions. For writer tests, use a dedicated test key and observe versions/CAS; never overwrite production secrets.

## 15. Troubleshooting by Service and Environment

| Symptom | Primary suspect | Resolution |
| --- | --- | --- |
| Works in dev, prod `403` on KV GET | Prod policy points to `kv-dev`, prod auth role lacks policy, or wrong namespace | Check mount, token effective policies, KV v2 `data/` path |
| Service A reads Service B's secret | Broad wildcard or extra unintended policy on role | Narrow ACLs, inspect all policies and auth role |
| Writer job fails on subsequent writes | Only has `create`, missing `update` | Grant per create/update workflow on that exact key |
| Runtime `list()` gets `403` while `get()` works | Lacks `list` on `metadata/` | Leave as is if key listing is unnecessary |
| Transit encrypt returns `403` | Wrong mount/key or missing `update` on `encrypt/` | Fix exact endpoint; do not grant `transit-prod/*` |
| PKI issue fails despite `update` | PKI role rejects domain/SAN/TTL or backend error | Distinguish ACL from PKI engine validation |
| KV GET returns `404` | Secret/key missing, version soft-deleted, or wrong mount | Verify backend state; never widen ACLs by guesswork |
| Works initially, fails later | Token TTL/renew/re-login or dynamic lease expired | Diagnose session and lease separately |
| CLI mount discovery fails | Auxiliary API like `sys/internal/ui/mounts`, wrong namespace, or target path permission | Inspect actual request; never grant `sys/mounts/*` to runtime |

When investigating, always record **error code, normalized API method/path, workload identity, and environment**, while keeping tokens and plaintext secrets out of logs. Some responses may not explicitly indicate whether ACLs or backend state failed; consult Vault audit logs (within operator permissions) and deployment configs.

## 16. Operations, Monitoring, and Safe Policy Changes

A seemingly small change like switching `kv-dev` to `kv-prod` can be a major permission boundary change. Therefore:

- Assign an **owner** to every policy and auth role; review unowned permissions.
- Use IaC/version control to track HCL, with automated checks flagging wildcards, `sudo`, and administrative endpoints.
- Restrict policy/role write access to authorized pipelines/operators, never application tokens.
- Use per-environment audit logs/telemetry: failed logins, `403`s on KV/Transit/PKI, failed token renewals, and expiring credential leases.
- Monitor **cross-environment or cross-service** access attempts, especially when one token probes unusual prefixes.
- When rotating secrets, plan CAS/version retention and credential rotation; never assume renewing a token extends DB leases or PKI certificates.
- When rolling back a policy, re-check effective capabilities of active tokens and reissue if needed; one ACL change can affect more sessions than expected.
- Never put client tokens, SecretIDs, ServiceAccount JWTs, passwords, private keys, or KV contents into logs, docs, or CI output.

## 17. Practice Exercises

### Exercise 1 — Designing a Read-Only Policy for Staging

`payments-api` in staging needs to read key `payments-api/runtime` on KV v2 mount `kv-stage/`. It does not need to list keys or write. Write the appropriate HCL.

<details>
<summary>Suggested answer</summary>

```hcl
path "kv-stage/data/payments-api/runtime" {
  capabilities = ["read"]
}
```

Do not grant `list` on `kv-stage/metadata/payments-api` and do not use `kv-stage/data/*`. The staging role must only receive staging policies, never production policies.

</details>

### Exercise 2 — Should a Service and Rotation Job Share a Token?

Runtime `orders-api` only reads config; `orders-rotation` job must create and update config. Should both share a token with `read/create/update` on the key?

<details>
<summary>Suggested answer</summary>

Do not share by default. Create two identities/roles and policies: runtime gets only `read`, while the writer gets only `create`/`update` if it has no read requirement. Sharing a token unnecessarily gives runtime write power and expands blast radius if the service is compromised.

</details>

### Exercise 3 — Dev Token Calling Production

In the same cluster, a dev token has `read` on `kv-dev/data/orders-api/runtime` and no rule for `kv-prod/`. A developer switches the Spring profile to production. Can it read the production secret?

<details>
<summary>Suggested answer</summary>

No, unless the token carries another policy granting it. A profile can change the URL/path the client sends, yet grants zero Vault permissions. Test with the dev token against `kv-prod/data/orders-api/runtime` and verify the ACL denies it.

</details>

### Exercise 4 — Transit and PKI per Environment

A development producer only needs to encrypt using `transit-dev/encrypt/payments-pii`. A production certificate issuer needs `pki-prod/issue/payments-client`. Should both endpoints be granted to both workloads?

<details>
<summary>Suggested answer</summary>

No. The dev producer gets only `update` on `transit-dev/encrypt/payments-pii`; the production cert job gets only `update` on `pki-prod/issue/payments-client`. For PKI, the role also constrains domains/SANs/TTLs; never grant `pki-prod/roles/*` or `transit-prod/keys/*` to workloads.

</details>

### Exercise 5 — HCL Template Containing Placeholders

A pipeline generates a file with `path "{{kv_mount}}/data/{{service}}/runtime"` and feeds it directly to `vault policy write`. Why should you not do this?

<details>
<summary>Suggested answer</summary>

`{{kv_mount}}` and `{{service}}` are **pipeline template** tokens; Vault ACLs do not interpolate them. Render the final HCL with per-environment allowlisted values, review the diff to catch wildcards or wrong mounts, and only then apply the policy.

</details>

### Exercise 6 — Does a Policy Named `prod` Guarantee Read-Only Prod Isolation?

A policy named `invoices-api-prod-runtime` contains `path "kv-prod/data/*" { capabilities = ["read"] }`. Why does the policy name fail to protect other services?

<details>
<summary>Suggested answer</summary>

Effective permissions follow HCL paths, not policy names. The `kv-prod/data/*` pattern covers production secrets of multiple services. Narrow it to `kv-prod/data/invoices-api/runtime` or the exact approved paths.

</details>

## 18. Checklist Before Granting Per-Service and Per-Environment Policies

1. **Boundaries defined:** are cluster, Vault namespace (if used), mount, or KV prefix agreed upon?
2. **Exact identities:** does each service/environment/job have its own auth role and token policy?
3. **Engine-accurate paths:** does KV v2 use `data/`/`metadata/`, Transit use `encrypt/`/`decrypt/`, and PKI use `issue/<role>`?
4. **Minimal capabilities:** do `read`, `create`, `update`, `list`, and `delete` match business APIs strictly?
5. **No scope creep:** are broad wildcards, `sudo`, root, and `sys/*` admin rights excluded from runtime?
6. **Roles separated:** do readers, writers, cert issuers, lease managers, and operators each have distinct policies?
7. **Spring config aligned:** do mount/backend version, logical key, context/profile, and Vault namespace match the ACLs?
8. **Independent tokens/leases:** are token TTL/renewal/re-login, DB leases, and certificate expirations planned separately?
9. **IaC and review:** is rendered HCL reviewed, do policies and roles have owners, and are changes/rollbacks controlled?
10. **Negative tests:** is the token blocked from reading other services/environments, administering mounts, and performing unnecessary writes/deletes?

**Remember:** A good policy is not merely a syntactically valid HCL file. It is the result of identifying the **exact workload identity, environment, endpoint, and capability**, binding the policy to the right auth role, and verifying it with a real token. With Spring Vault, designing per service and per environment enables `VaultTemplate` to access KV secrets, Transit, PKI, and dynamic credentials securely while containing incidents and keeping operations, monitoring, and testing clear.
