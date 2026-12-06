# Namespaces and organizational boundaries by HashiCorp Vault version and edition

When multiple teams share HashiCorp Vault, placing secrets under paths such as `catalog/`, `billing/`, or `production/` helps organize data, but it does not fully solve administrative delegation. A team may need to manage its own auth methods, secrets engines, policies, roles, and tokens within an isolated scope without sharing the entire Vault configuration space with other teams. **Vault namespaces** address this need when supported by the version and edition in use.

For **Spring Vault**, the namespace determines *the context in which a request is processed*, whereas `VaultTemplate` and its operations determine *which API is called within that context*. Confusing a namespace with a mount path, a Kubernetes namespace, or a secret path leads to `403` and `404` errors and occasionally reading data from an unintended environment.

This lesson belongs to **Vault Foundations**, preparing Java applications for workload authentication, KV secret access, ACL policy compliance, token and lease management, Transit/PKI usage, and clearly bounded integration testing.

## 1. Learning objectives

After this lesson, you can:

1. Explain what a **Vault namespace** is, its isolation scope, and how it differs from a secrets engine path.
2. Distinguish a Vault namespace from a **Kubernetes namespace**, **auth mount**, **Vault policy**, and **Vault cluster**.
3. Identify how to select a namespace via `VAULT_NAMESPACE` or the `X-Vault-Namespace` header without accidentally concatenating it into secret paths.
4. Recognize differences in namespace availability across Vault Community/OSS, Vault Enterprise, and managed Vault services, taking **specific versions and editions** into account.
5. Design scopes for tokens, auth roles, policies, and KV v2 mounts across teams and environments.
6. Test and verify that the same relative path can point to independent secrets in two different namespaces.

## 2. What is a Vault namespace?

A **Vault namespace** is a logical organizational boundary inside a Vault deployment that supports this feature. Namespaces allow dividing multiple Vault administrative objects into separate contexts, typically including:

- **Secrets engine mounts** (KV, Database, Transit, PKI, etc.) and their configurations.
- **Auth method mounts** (Kubernetes, AppRole, JWT, etc.) along with roles belonging to those auth methods.
- **ACL policies**, tokens, and related identity objects, within the granted scope and permissions.
- Operational resources and privileges inside the namespace, governed by an authorized administrative tier.

For example, an organization might use a namespace tree like this:

```text
Administrative root namespace of the Vault deployment
└── acme/
    ├── catalog/
    │   ├── dev/
    │   └── prod/
    └── billing/
        ├── dev/
        └── prod/
```

Each child namespace can mount a KV engine with the same name `apps/kv/` without sharing data, auth roles, or ACL policies with another namespace. The path `apps/kv/data/config` therefore uniquely identifies a resource only when the **namespace** and **Vault deployment** are also known.

```mermaid
flowchart TD
    R["Vault Admin Root"] --> A["Namespace acme"]
    A --> C["catalog"]
    A --> B["billing"]
    C --> CD["dev"]
    C --> CP["prod"]
    B --> BD["dev"]
    B --> BP["prod"]
    CP --> K1["KV v2: apps/kv"]
    BP --> K2["KV v2: apps/kv"]
    K1 --> S1["config: Catalog secrets"]
    K2 --> S2["config: Billing secrets"]
```

A namespace provides **logical separation and administrative scoping within the same Vault deployment**. It is not a guarantee that namespaces have completely separate servers, storage backends, CPU resources, unseal mechanisms, or physical failure domains. If you need infrastructure-level blast-radius isolation, you may need **separate Vault clusters**.

## 3. Distinguishing namespaces from similar concepts

| Concept | Example | What does it separate? | Does it replace a Vault namespace? |
|---|---|---|---|
| **Vault namespace** | `acme/catalog/prod` | Logical administrative space and Vault resources by context | This is the feature under study |
| **Secrets mount path** | `apps/kv/` | Secrets engine instance within a namespace | No, only organizes engines and API paths |
| **Secret relative path** | `config/payment` | Name of a secret inside a mount | No, only names data |
| **Auth mount path** | `auth/k8s/` | Vault authentication method instance | No, only authenticates workloads per mount config |
| **ACL policy** | `catalog-read` | Capabilities on API paths | No, it is an authorization mechanism |
| **Kubernetes namespace** | `catalog-prod` | Kubernetes resource scope | No, belongs to another system |
| **Vault cluster** | Dedicated production Vault | Deployment/infrastructure scope and system lifecycle | Can provide stronger infrastructure isolation, with different operational cost |

A Kubernetes ServiceAccount in namespace `catalog-prod` **does not automatically select the Vault namespace** `acme/catalog/prod`. When using Kubernetes auth, the Vault role can bind `bound_service_account_namespaces`, yet choosing which Vault namespace to send requests to is **a separate configuration decision**.

Similarly, you cannot turn `apps/kv/catalog/prod` into a Vault namespace by adding extra segments to a secret key. That is simply a data path under a mount.

## 4. Why must Vault version and edition be considered?

**Namespace support must never be assumed to exist in every Vault installation.** Availability and administration depend on the product line, license, service tier, server release, and sometimes service provider configuration. Distinguish three concepts:

1. **Software version (release version):** for example, the Vault server version the cluster is running. Releases can change APIs, limits, and behavior.
2. **Product edition/tier/license:** determines which commercial or administrative features are enabled.
3. **KV engine version:** KV v1 and KV v2 differ only in KV API/data mechanics; they **do not determine** whether Vault namespaces are supported.

### Guidance by deployment type

| Environment/product | Expectation for Vault namespaces | What to verify before designing |
|---|---|---|
| **Vault Community / traditional OSS** | Do not assume **Vault Enterprise namespaces** exist. Typically uses one Vault space with mounts and policies to separate teams | Confirm features provided in the actual release/distribution; if unavailable, choose mount/policy separation or separate clusters |
| **Self-managed Vault Enterprise** | Provides Vault namespaces within supported package and license scope | Active license, namespace admin privileges, release/server API, limits, and related features |
| **HCP Vault Dedicated / equivalent managed Vault** | Service can provide namespaces, while root context, admin privileges, and limits depend on the specific tier | Initial admin namespace name, service tier, managed version, and provider documentation |
| **HCP Vault Secrets** | A different product/service with its own API and permission model; not equivalent to Vault Dedicated or Vault Enterprise namespaces | Identify the exact product you are connecting to and its exposed APIs |
| **Vault dev server in a lab** | Depends on the binary/edition running the dev server; enabling dev mode does not unlock features from another edition | Verify binary, license, deployment type, and token permissions in the lab |

Package names, license terms, and deployment capabilities can change over time. **Never choose a namespace architecture based solely on a version number or “we use Vault.”** Before real deployment, check the *release notes*, **Vault Enterprise Namespaces** documentation, tier feature matrix, and corresponding managed service documentation.

In some managed Vault deployments, users start inside a provider-designated administrative namespace (for example, a namespace named `admin`) rather than assuming global root privileges. Use only **the actual namespace path provided by your deployment**; `acme/` examples in this lesson are illustrative only.

### Checking reality without guessing from API errors

```bash
# Confirm the connected Vault server and running release.
vault status

# Meaningful only when the deployment supports namespaces and the token has sufficient permissions.
vault namespace list
```

A failed namespace command alone is not enough to pinpoint the cause:

- **`403`** may indicate the token lacks namespace management/list permissions.
- **`404` or unsupported path** may indicate the edition, release, API endpoint, or calling context does not support it.
- **Connection/TLS errors** tell you nothing about licensing or namespace support.

Verify **both product capabilities and deployment permissions**. Never use a production root token just to test whether a feature exists.

## 5. How is a namespace selected when calling APIs?

For the Vault HTTP API, an explicit way to specify context is the **`X-Vault-Namespace`** header. Example:

```http
GET /v1/apps/kv/data/catalog/config
X-Vault-Namespace: acme/catalog/prod
X-Vault-Token: <VAULT_TOKEN>
```

The **`/v1/apps/kv/data/catalog/config`** portion is the HTTP API path for the KV v2 mount `apps/kv/` **within the selected namespace**. The namespace header tells Vault where to resolve mounts, policies, and identities/tokens. The token must still have valid permissions in the requested context.

Separating the layers:

```text
Vault server URL:        https://vault.example.internal:8200
Vault namespace:         acme/catalog/prod
Secrets engine mount:    apps/kv
KV v2 endpoint:          data/
Secret relative path:    catalog/config

GET https://vault.example.internal:8200/v1/apps/kv/data/catalog/config
X-Vault-Namespace: acme/catalog/prod
X-Vault-Token: <VAULT_TOKEN>
```

**Do not prepend `acme/catalog/prod` to `kv.get("catalog/config")`** if the client already selects the namespace via the header. If you manually insert the namespace into the secret path, Vault will look for a completely different secret inside the same mount.

### Using the Vault CLI

The Vault CLI accepts namespace context via the `VAULT_NAMESPACE` environment variable (or namespace flags supported by your CLI version). Example in a Bash-style shell:

```bash
export VAULT_ADDR="https://vault.example.internal:8200"
export VAULT_NAMESPACE="acme/catalog/prod"

vault secrets list
vault kv get -mount=apps/kv catalog/config
```

The last two commands execute within the specified namespace using the CLI session's token. Setting `VAULT_NAMESPACE` **grants no extra permissions** to the token; if the token is rejected or policy denies access, the operation still fails.

If using PowerShell:

```powershell
$env:VAULT_ADDR = "https://vault.example.internal:8200"
$env:VAULT_NAMESPACE = "acme/catalog/prod"
vault secrets list
```

On deployments with specialized namespace hierarchies, such as a managed service's admin namespace prefix, use **the exact namespace value provided by your administrator**. Do not guess prefixes from team names or URLs.

### Same path under two namespaces

| Attribute | Request A | Request B |
|---|---|---|
| Vault server | `https://vault.example.internal:8200` | Same server |
| `X-Vault-Namespace` | `acme/catalog/prod` | `acme/billing/prod` |
| API path | `/v1/apps/kv/data/config` | `/v1/apps/kv/data/config` |
| KV mount | Catalog's `apps/kv/` | Billing's `apps/kv/` |
| Token/policy | Per Catalog's context and permissions | Per Billing's context and permissions |
| Received secret | Catalog configuration data | Billing configuration data |

Even when the server and API path are **identical**, the accessed resources can remain independent due to different namespaces. This is why namespaces should be explicitly included in configuration and test criteria.

## 6. Namespace trees, administrative tiers, and delegation

Vault namespaces can be organized in a parent–child hierarchy. Administrators at an appropriate tier can be delegated permission to create and manage child namespaces according to the deployment's capabilities and governance model. However:

- **A child namespace does not become root over the entire system.** Administrative scope remains bounded by parent tiers and deployment-level grants.
- **Policies inside a child namespace do not grant permissions up into parent namespaces** or sibling namespaces.
- **Matching policy, role, or mount names do not make them shared resources** across independent namespaces.
- Administrators at a parent tier may have mechanisms or privileges to operate on child namespaces when authorized; do not treat namespaces as an isolation boundary against administrators who already control the parent tier or cluster.
- Tokens, identities, and auth methods must be scoped according to namespace boundaries and actual authorization rules. Never assume a token from namespace A works in namespace B.

An illustrative delegation model:

| Level | Responsible team | Example responsibilities |
|---|---|---|
| Vault deployment | Platform/Security | Cluster operations, licensing, audit, backup, root/admin namespace, auth standards |
| Organization namespace `acme/` | Org security team | Manage delegation policies, child namespace structure |
| Service namespace `acme/catalog/` | Catalog team per permissions | Manage authorized mounts and policies within service scope |
| Environment namespace `acme/catalog/prod/` | Production ops team | Auth roles and secrets for production workloads, least privilege |

This is an example hierarchy, not a requirement to create a namespace per team or environment. Overly granular namespaces can multiply mounts, roles, policies, and operational overhead unnecessarily. Choose granularity based on delegation needs, change control, environment separation, and licensing.

## 7. How do namespaces affect auth methods and identity?

Suppose the Catalog team has namespace `acme/catalog/prod` and the Kubernetes auth method is mounted at `auth/k8s/` **inside that namespace**:

```text
Vault namespace:  acme/catalog/prod
Auth mount:       auth/k8s/
Auth role:        auth/k8s/role/catalog-api
Secrets mount:    apps/kv/
Secret API path:  apps/kv/data/catalog/config
```

The Catalog Pod runs in Kubernetes namespace `apps-prod` with ServiceAccount `catalog-api`. When logging in, the client must target the right Vault namespace:

```http
POST /v1/auth/k8s/login
X-Vault-Namespace: acme/catalog/prod
Content-Type: application/json

{
  "role": "catalog-api",
  "jwt": "<SERVICE_ACCOUNT_JWT>"
}
```

Vault validates credentials against the auth method and role configuration inside the resolved namespace. For example, the role binds Kubernetes ServiceAccount `catalog-api` in Kubernetes namespace `apps-prod`; **these two values do not automatically determine the Vault namespace**.

```mermaid
flowchart LR
    P["Kubernetes Pod\nnamespace: apps-prod\nServiceAccount: catalog-api"]
    P --> J["ServiceAccount JWT"]
    J --> V["Vault namespace\nacme/catalog/prod"]
    V --> A["Auth mount\nauth/k8s"]
    A --> R["Auth role\ncatalog-api"]
    R --> T["Vault token"]
    T --> K["KV v2 mount\napps/kv"]
    K --> S["catalog/config"]
```

Once login succeeds, the token must be used consistently with the namespace and authentication/authorization rules. Auth role paths, role names, and policies in `acme/billing/prod` may use identical strings to Catalog's yet remain completely independent configurations.

### Vault Identity and namespaces

Vault Identity entities, aliases, and groups can attach policies to identities according to the mechanisms supported in your deployment. Identity management scope and cross-namespace referencing capabilities depend on your specific edition's documentation and configuration. **Never merge identities between two teams simply because both use the same ServiceAccount name or alias**. Permissions must always be verified in the context of the relevant namespace, auth mount, and identity.

## 8. ACL policies and API paths within a namespace

With KV v2 `apps/kv/` inside `acme/catalog/prod`, a policy to read a single secret:

```hcl
path "apps/kv/data/catalog/config" {
  capabilities = ["read"]
}
```

Policies are managed **within the appropriate namespace context**. Paths in stanzas do not include the `/v1/` HTTP prefix, and typically you do not prepend `acme/catalog/prod/` before `apps/kv/` when the policy applies to a mount located inside that namespace.

Verification example:

```bash
export VAULT_NAMESPACE="acme/catalog/prod"
vault token capabilities apps/kv/data/catalog/config
vault token capabilities apps/kv/data/billing/config
```

Verification commands should be run with the **workload token or a test token carrying equivalent policies**, not an admin/root token. Permission to read Catalog never grants permission to read Billing automatically, even when both share the same Vault server or parent namespace.

### Context-scoped policies, tokens, and leases

- **Tokens:** after authentication, a token is issued with the scope and permissions of that auth method; changing the namespace header in a request does not turn an unprivileged token into a privileged one.
- **ACL policies:** capabilities are evaluated against the mount's actual endpoint inside the namespace context; KV v2 data reads use `<mount>/data/<key>`, while listings typically use `<mount>/metadata/<prefix>`.
- **Secret leases:** dynamic credential lease IDs belong to the issued resource and must be managed within their authorized context. Do not assume identically named Database roles in two namespaces return the same credentials or leases.
- **Transit/PKI:** `crypto/` or `certs/` mounts can exist independently in each namespace. The namespace selects the engine instance, while policies decide whether the application can call `encrypt/`, `issue/`, or other endpoints.

## 9. Practice creating namespaces in a supported environment

**Prerequisites:** Perform only on Vault Enterprise or a compatible service confirmed to support namespaces, in an **authorized lab environment**, with a token holding administrative rights to create namespaces and mounts. Never create or delete production namespaces to test a lesson. If your product does not support namespaces, use the alternative simulation approach in section 12.

### 9.1. Create a child namespace

From an organization-permitted admin namespace (a deployment's default admin space is not necessarily global root), typical CLI commands look like:

```bash
# Illustrative example for a deployment allowing creation of child namespace "team-a".
vault namespace create team-a
vault namespace list
```

Next, with a suitably privileged token in namespace `team-a`:

```bash
export VAULT_NAMESPACE="team-a"

# Enable a dedicated KV v2 for team-a if this mount does not exist yet.
vault secrets enable -path=apps/kv -version=2 kv

# Use dummy data in the lab.
vault kv put -mount=apps/kv catalog/config username=team-a-demo
vault kv get -mount=apps/kv catalog/config
```

If `apps/kv` is already enabled, do not re-run `enable`; use `vault secrets list -detailed` to check the engine type/version. Namespace names are illustrative: in an existing tree, full names may have multiple levels, and the admin token must hold permissions on the target parent tier.

### 9.2. Create the same mount and key in another namespace

With a second validly created namespace `team-b`, switch context:

```bash
export VAULT_NAMESPACE="team-b"
vault secrets enable -path=apps/kv -version=2 kv
vault kv put -mount=apps/kv catalog/config username=team-b-demo
vault kv get -mount=apps/kv catalog/config
```

The two values `team-a-demo` and `team-b-demo` merely demonstrate that two namespaces can share the same relative path while storing independent data. A token issued in one namespace must not be assumed to have access to the other.

### 9.3. In which namespace are policies created?

Both namespaces can contain a policy with the same name `catalog-read` and content:

```hcl
path "apps/kv/data/catalog/config" {
  capabilities = ["read"]
}
```

However, **identical policy names do not mean identical operational policies or shared resources**: they live in two separate namespace contexts. Issue workload tokens using roles/policies in the right namespace, then verify capabilities and access with that token.

## 10. Spring Vault must keep the namespace consistent across login and secret reads

In a Spring Vault application, keep at least these settings distinct:

```text
Vault endpoint:          https://vault.example.internal:8200
Vault namespace:         acme/catalog/prod
Auth mount:              auth/k8s
KV mount:                apps/kv
Secret relative path:    catalog/config
```

The namespace is applied at the **client/request context** layer, typically via the `X-Vault-Namespace` header or equivalent configuration provided by the library version in use. It is not a string appended to the `VaultEndpoint` host or secret name.

The Java example below assumes the `VaultTemplate` bean has already been configured with TLS connectivity, workload authentication, **and the target namespace** consistently across both login and subsequent requests:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class CatalogSecretReader {

    private final VaultKeyValueOperations kv;

    public CatalogSecretReader(VaultTemplate vaultTemplate) {
        // KV v2 mount inside the selected Vault namespace.
        this.kv = vaultTemplate.opsForKeyValue("apps/kv", KeyValueBackend.KV_2);
    }

    public String getUsername() {
        // Relative path inside the KV mount, without namespace or /data/.
        VaultResponse response = kv.get("catalog/config");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Catalog secret not found");
        }

        Object value = response.getData().get("username");
        if (!(value instanceof String)) {
            throw new IllegalStateException("Missing a valid username field");
        }
        return (String) value;
    }
}
```

In this example:

| Config/operation | Value | Role |
|---|---|---|
| Server URL | `https://vault.example.internal:8200` | Vault cluster address |
| Namespace | `acme/catalog/prod` | Vault context for the entire workflow |
| Auth method | `auth/k8s` | Where the workload logs in within the selected context |
| KV operations | `opsForKeyValue("apps/kv", KV_2)` | Selects KV v2 mount |
| Read secret | `get("catalog/config")` | Selects relative path |
| Target HTTP path | `/v1/apps/kv/data/catalog/config` | KV v2 API handled by Spring Vault |

**Do not manually prepend the namespace to** `kv.get("acme/catalog/prod/catalog/config")`. Likewise, do not assume Spring Cloud Vault's namespace configuration automatically applies to a manually instantiated `VaultTemplate` elsewhere in the application. Namespace configuration APIs can vary across **Spring Vault/Spring Cloud Vault versions**; verify your project version's configuration mechanism and test actual requests.

### Avoid mixing auth paths and KV paths

If login happens at `auth/k8s/login` in one namespace while secret reads are sent to another namespace, Vault may reject the token or hit a different mount than intended. When configuring `ClientAuthentication`, the session manager, and `VaultTemplate`, ensure all steps use **the exact same namespace context**, unless multi-namespace access is explicitly designed and authorized.

If an application genuinely must access multiple namespaces, separate configuration and sessions/tokens per context, name clients or adapters clearly, and test permissions for each flow. **Never use a global mutable namespace variable mutated across threads** to route requests: race conditions can send requests to the wrong namespace.

## 11. Namespace organization strategies for multiple environments

A typical design organizes namespaces by organization, service, and environment:

```text
company/
├── catalog/
│   ├── dev/
│   ├── staging/
│   └── prod/
└── billing/
    ├── dev/
    ├── staging/
    └── prod/
```

| Design decision | Questions to answer |
|---|---|
| By organization or team? | Who is delegated to manage auth methods, policies, and mounts independently? |
| By service? | Which services' secrets and encryption keys require separate operational boundaries? |
| By environment? | Should dev and production ever share identities, policies, or credentials? |
| By tenant? | What are the tenant count, license limits, mount creation overhead, operational policies, and cross-access risks? |
| By infrastructure? | Is logical namespacing enough, or are separate clusters needed for failure, backup, network, and unseal isolation? |

Benefits of namespaces:

- Scoped administrative delegation per team or environment.
- Consistent organization of policies, auth, secrets engines, and data.
- Fewer naming collisions when multiple teams want identical mount/role names.
- Enables automated administration inside a controlled hierarchy.

Costs and limitations:

- Adds namespace lifecycle, mount, policy, audit, and admin permission management.
- Must verify product tier limits, quotas, and features per release.
- Multiple namespaces still share underlying Vault infrastructure, so they do not replace HA/DR strategies.
- Renaming or moving namespace paths can impact headers, auth flows, tokens, policies, and running application configurations.

## 12. What if your version/edition does not support namespaces?

Do not try to emulate namespaces by misconfiguring `X-Vault-Namespace` or calling `/v1/sys/namespaces` on Vault Community when unsupported. Depending on required isolation, options include:

| Need | Approach | Limitations to understand |
|---|---|---|
| Separate secrets per app in one cluster | Dedicated mount paths such as `catalog/kv/`, `billing/kv/`; prefix-based ACLs | Does not create an independent namespace admin space |
| Separate tokens and identities per workload | Auth roles, Kubernetes/JWT bound claims, least-privilege token/identity policies | Still shares auth configuration within deployment scope |
| Fine-grained admin separation | Policies on admin endpoints and strict review processes | Differs from Enterprise namespaces' hierarchical delegation model |
| Strong isolation for production | Separate Vault cluster/deployment | Increases operational and config synchronization cost |
| True namespace features needed | Upgrade/license a supported edition per vendor docs | Must verify licensing, APIs, migration, and compatibility |

Example design without namespaces:

```text
Vault cluster (single Vault space)
├── catalog/kv/        -> KV v2 for Catalog
├── billing/kv/        -> KV v2 for Billing
├── auth/k8s/          -> roles binding each workload's ServiceAccount
└── ACL policies       -> allow each role to read only its granted mount
```

Catalog's policy can restrict access to:

```hcl
path "catalog/kv/data/config" {
  capabilities = ["read"]
}
```

This approach still enforces **least privilege**, yet it does not provide parent–child namespace hierarchies, admin boundaries, or the same resource separation as Enterprise namespaces. Define actual security requirements instead of calling every path prefix a “namespace.”

## 13. Troubleshooting namespace-related errors

| Symptom | Possible cause | How to verify |
|---|---|---|
| `404` on secret API | Right namespace, but mount not enabled, or wrong key/relative path | Select namespace, run `vault secrets list -detailed`; verify KV v1/v2 |
| `403` with unexpired token | Token lacks capability in that namespace/path, or wrong auth context | Inspect workload token, auth mount, and capabilities on the API path |
| CLI succeeds, yet Java gets `404` | `VAULT_NAMESPACE` is set in shell, but Java HTTP client omits the header | Compare client namespace setting with actual endpoint/mount |
| Reading wrong data from another environment | Misconfigured namespace, server URL, or deployment profile | Verify full server + namespace + mount + key |
| `vault namespace list` returns `403` | Lacks list/admin permissions | Check using an authorized account; do not escalate to a root token |
| `vault namespace list` reports unsupported | Edition/tier or API unavailable, or wrong context | Check release, license, and deployment documentation |
| Kubernetes login fails despite right ServiceAccount | Vault auth mount/role is in another namespace, or JWT conditions mismatch | Check `X-Vault-Namespace`, `auth/.../login` path, role, and bound claims |
| Policy written, yet token cannot read KV v2 | Policy created in a different namespace or missing `data/` segment | Check policy context and `<mount>/data/<secret>` |
| Secret lease renewal fails | Lease/token/permissions or namespace mismatch | Check where the lease was issued, token, TTL, permissions, and `sys/leases` API |

Recommended diagnostic order:

1. **Vault deployment:** which cluster does the URL point to, and what edition/release is it running?
2. **Namespace:** are namespaces supported, and did the request select the right namespace?
3. **Auth/token:** do the role and token belong to the right scope with valid TTL and permissions?
4. **Secrets mount:** does the engine instance exist in the selected namespace?
5. **API path:** does KV v2 have `data/` or `metadata/`; do Transit/PKI use the right endpoints?
6. **ACL capabilities:** what is the token allowed to do on the actual API path?

For audits and logs, collect namespaces, paths, and error codes per security policy, **never logging Vault tokens, ServiceAccount JWTs, passwords, plaintext, or full secret-bearing responses**. If logging namespace names could reveal sensitive organizational structure, apply appropriate access controls and retention limits.

## 14. Verified practice

This practice requires a **Vault lab that genuinely supports namespaces** and appropriate admin privileges. If your environment only has Community without namespace support, run the variant using two separate KV mounts and note the limitation explicitly.

### Part A — Two namespaces, same mount and same key

1. Create or use two approved lab namespaces: `team-a` and `team-b`.
2. In each namespace, create KV v2 mount `apps/kv/` if not already present.
3. Write dummy secrets at `catalog/config`: `username=team-a-demo` in namespace A and `username=team-b-demo` in namespace B.
4. Read via CLI with `VAULT_NAMESPACE=team-a`, then with `VAULT_NAMESPACE=team-b`.
5. Explain why `/v1/apps/kv/data/catalog/config` is identical while returned data changes when the namespace header changes.

### Part B — Application token permissions

1. In `team-a`, create a policy granting only `read` on `apps/kv/data/catalog/config`.
2. Issue a test token via the appropriate auth role mechanism in namespace A.
3. Verify the token can read A's key and cannot read another secret outside its scope.
4. Verify that token cannot be used by default to read B. If special cross-namespace policies exist under admin control, explicitly verify the token's scope rather than relying on matching names.
5. Never use a root token as evidence for least-privilege testing.

### Part C — Java and Spring Vault

1. Configure a `VaultTemplate` connecting to the right Vault server and namespace A, with valid workload authentication/token.
2. Call `opsForKeyValue("apps/kv", KeyValueBackend.KV_2).get("catalog/config")` and verify it returns A's data.
3. Create an independent client/session authorized for namespace B; repeat the query and verify B's data.
4. Intentionally supply the wrong namespace **only in the lab**; observe the resulting error or differing data. Do not expect every wrong-namespace case to return the exact same HTTP status.
5. Record your results using namespace name, mount, secret path, capability, and status, without copying real tokens or secret plaintext.

### Self-check questions

1. **Does Kubernetes namespace `apps-prod` automatically select Vault namespace `acme/catalog/prod`?** No. They are two separate namespace systems requiring explicit mapping/namespace context configuration.
2. **Do `apps/kv/` KV v2 mounts in two Vault namespaces share the same `catalog/config` secret?** Not by default; each mount in its own context holds separate data.
3. **Can you prepend `acme/catalog/prod` to `kv.get(...)` instead of setting the namespace header?** No. That corrupts the relative path.
4. **Is knowing the Vault version alone enough to conclude namespaces are usable?** No. You must verify edition/tier, licensing, deployment, and permissions.
5. **Do namespaces isolate infrastructure failures across Vault clusters?** No. Namespaces provide logical separation inside one deployment; infrastructure isolation requires considering separate clusters.
6. **Does `403` from `vault namespace list` prove the edition lacks support?** No. It may simply be due to missing ACL permissions.

## 15. Key takeaway

**A Vault namespace defines the logical space where auth methods, policies, secrets engines, tokens, and data are managed; the mount path identifies the engine inside that space; the relative path identifies the resource.** Vault namespaces differ from Kubernetes namespaces and from adding a prefix to key names. Feature availability must be confirmed against the **product line, tier/license, and release of the Vault deployment**.

For Java applications, explicitly configure **Vault server + namespace + auth mount + secrets mount + relative path**. Ensure Spring Vault uses the same namespace context during login and when `VaultTemplate` invokes APIs, and verify token permissions on the actual API paths. When an environment does not support Vault namespaces, use dedicated mounts/policies or separate clusters based on required isolation and document the limitations rather than assuming every path-splitting technique carries identical security properties.
