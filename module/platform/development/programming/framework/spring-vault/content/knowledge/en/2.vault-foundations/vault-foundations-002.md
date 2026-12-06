# Auth methods, roles, and their relationship to application identity in HashiCorp Vault

A Java application that wants to read secrets from HashiCorp Vault must prove **which workload it is** before being granted access. Vault performs this step through an **authentication method (auth method)**. Each method can define **roles** to bind runtime identities to token issuance policies. After authenticating, the application uses a **Vault token** to call secrets engines, such as KV, Transit, or PKI.

In **Spring Vault**, this relates directly to `ClientAuthentication`, session/token management, and `VaultTemplate`. Understanding the exact relationship between auth method, role, identity, token, and policy helps prevent two common mistakes: a workload can log in but cannot read secrets, or a role is configured too broadly so the workload receives more permissions than needed.

## 1. Learning objectives

After this lesson, you can:

- Distinguish between auth method, **auth mount path**, auth role, Vault Identity entity/alias, token, and ACL policy.
- Explain how Vault matches application identities from Kubernetes, AppRole, or JWT against role conditions.
- Trace a workload's authentication flow from the login request to `VaultTemplate` accessing a secrets engine.
- Write an example KV v2 read-only policy and associate it with an authentication role.
- Understand why token lifecycle differs from dynamic secret lease lifecycle, and identify where to check when encountering `403` errors.

## 2. Concepts that must be kept distinct

| Concept | Role | Example |
|---|---|---|
| **Auth method** | Mechanism that verifies credentials/identity | Kubernetes, AppRole, JWT, AWS, TLS |
| **Auth mount path** | Path where an auth method instance is enabled | `auth/k8s/`, `auth/workload-approle/` |
| **Auth role** | Set of workload acceptance conditions and issued token parameters, belonging to a specific auth mount | `auth/k8s/role/catalog-api` |
| **External identity** | Identity originating from the runtime environment or identity provider | Kubernetes ServiceAccount, JWT subject, AWS role |
| **Identity entity/alias** | Internal identity model allowing Vault to link one or more login identities to a single entity | Entity ID, alias per auth mount |
| **Vault token** | Proof of an authenticated session, sent with API requests | Token with TTL and applied policies |
| **ACL policy** | Defines allowed actions on Vault paths | `read` at `apps/kv/data/catalog/config` |
| **Secrets engine** | Component that executes operations on secrets | KV v2 at `apps/kv/`, Transit at `crypto/` |

**The auth method answers “how does a workload prove its identity?”; the role answers “which identities are accepted under what conditions?”; the policy answers “once it has a token, what can the workload do?”.**

An authentication role is **not** a secret, not a token, and not a policy. A role can reference policies so Vault attaches permissions when issuing a token. Depending on the auth method, a role also contains specific conditions such as namespace, ServiceAccount, JWT claims, CIDR restrictions, or token lifetime.

### Auth mounts and secrets mounts are two different kinds of paths

```text
auth/k8s/                           <- auth mount (Kubernetes)
auth/k8s/role/catalog-api           <- role configuring how login works
auth/k8s/login                      <- login endpoint

apps/kv/                            <- secrets engine mount (KV v2)
apps/kv/data/catalog/config         <- KV v2 data read endpoint
```

Vault can run multiple instances of the same auth method type, such as `auth/k8s-dev/` and `auth/k8s-prod/`. A role named `catalog-api` on those two mounts represents **two distinct roles** whose configuration and permissions can be completely different. Never infer permissions from a role name without confirming the auth mount.

## 3. A workload's login flow

Suppose the Catalog service runs in Kubernetes, using ServiceAccount `catalog-api` in namespace `apps`. Vault is configured with Kubernetes auth at `auth/k8s/`; role `catalog-api` only allows this identity to log in.

```mermaid
sequenceDiagram
    participant App as Catalog Pod / Spring Vault
    participant Auth as Vault auth/k8s
    participant IdP as Kubernetes API
    participant ACL as Vault ACL / Identity
    participant KV as KV v2 apps/kv
    App->>Auth: Login(role=catalog-api, ServiceAccount JWT)
    Auth->>IdP: Verify JWT identity per auth config
    IdP-->>Auth: Verification result
    Auth->>Auth: Match ServiceAccount, namespace, role constraints
    Auth-->>App: Vault token, TTL, policies, identity metadata
    App->>KV: GET /v1/apps/kv/data/catalog/config + token
    KV->>ACL: Evaluate read capability on API path
    ACL-->>KV: Allow or deny
    KV-->>App: Secret (if allowed)
```

Key steps:

1. The workload obtains **identity proof** from its runtime environment, such as a Kubernetes ServiceAccount JWT. This is **not yet** a Vault token.
2. The workload sends that proof to the login endpoint of the **right auth mount** and specifies the role.
3. Vault verifies the credentials via the auth method, then checks the role constraints. If verification fails, Vault does not issue a token.
4. If successful, Vault issues a **Vault token** with a lifetime and permissions determined by the role, policies, and related identity configuration.
5. The application uses the token to call secrets engine APIs. Vault evaluates the **API path and capability** at operation time; logging in successfully does not guarantee every request is allowed.

Note: the exact JWT verification mechanism depends on plugin configuration and Vault/Kubernetes versions. The diagram shows logical responsibilities; not every plugin calls the Kubernetes API directly in the same way for every request.

## 4. Common auth methods for Java applications

| Auth method | How workload proves identity | How role binds identity | When appropriate |
|---|---|---|---|
| **Kubernetes** | Pod's ServiceAccount JWT | ServiceAccount name, namespace, and configured conditions | Applications running on Kubernetes |
| **AppRole** | `role_id` and usually `secret_id` | AppRole credential pair, usage/lifetime limits, and extra conditions | Self-managed workloads, batch jobs, environments without a suitable platform identity |
| **JWT** | JWT signed by a trusted issuer | Issuer, audience, claims, and role type | CI/CD, workloads with pre-issued OIDC/JWT |
| **AWS** | Request signature or AWS credentials matching login type | IAM principal/role or infrastructure conditions | Workloads on AWS |
| **TLS certificate** | Client certificate during TLS handshake | Trusted certificate/CA and certificate role constraints | Workloads with an mTLS management system |
| **Token** | Pre-existing Vault token | No new auth role check per request | Testing or integrations intentionally provisioned with a token |

No single auth method fits every system automatically. Prefer methods that leverage workload identities already provided by the platform, avoiding additional long-lived credentials that must be distributed manually. With Spring Vault, the authentication mechanism's job is to supply a valid token for the session; reading KV/Transit/PKI can continue using `VaultTemplate`.

### 4.1. Kubernetes auth: identity bound to a Pod

A Pod typically uses a ServiceAccount specified in the Kubernetes configuration. When Kubernetes auth is configured, Vault can inspect the ServiceAccount JWT and match that identity against a role:

```text
Pod catalog-api
  namespace: apps
  serviceAccountName: catalog-api
       |
       | ServiceAccount JWT
       v
POST /v1/auth/k8s/login
  role: catalog-api
       |
       v
Role auth/k8s/role/catalog-api
  bound_service_account_names: catalog-api
  bound_service_account_namespaces: apps
  token_policies: catalog-read
       |
       v
Vault token for the Catalog application
```

**The role name does not have to match the ServiceAccount name.** They are identical here for readability; the security binding lies in the `bound_service_account_*` fields and verification settings, not in string equality of names.

A role that allows any ServiceAccount or any namespace has a broader trust scope than a role explicitly naming the workload. In multi-tenant environments, bind specifically and consider the JWT audience, Kubernetes auth configuration, and token lifetime.

### 4.2. AppRole: application identity using controlled credentials

AppRole typically uses two values:

- `role_id`: role identifier; **should not be treated as the primary secret** and does not allow login on its own when Secret ID is required.
- `secret_id`: additional credential, must be treated as a **secret**; can have a TTL, usage count limit, and secure distribution controls.

```mermaid
flowchart LR
    A["Application"] --> B["role_id + secret_id"]
    B --> C["auth/workload-approle/login"]
    C --> D{"Role and credentials valid?"}
    D -->|Yes| E["Vault token + policies"]
    D -->|No| F["Reject login"]
    E --> G["Call VaultTemplate / secrets engine"]
```

An AppRole role does not carry the same meaning as a Kubernetes ServiceAccount. It is a **Vault-managed authentication profile** using credentials that the workload must receive through a secure delivery channel. In real deployments, restrict how `secret_id` is generated and distributed, apply appropriate TTLs and usage limits, and avoid logging it or committing it to repositories.

### 4.3. JWT auth: claims-based identity

With JWT auth, a role can specify `bound_audiences`, `bound_claims`, `user_claim`, and other conditions. For example, a JWT with `sub=ci-catalog` is **not sufficient** to log in: Vault must also verify the signature, issuer, audience, validity window, and configured role constraints.

Do not confuse the **identity provider's JWT** with the **Vault token** returned after login. A JWT with a valid signature can still be rejected if it lacks the required audience or claims.

## 5. What is an auth role and what is it not?

A role is configuration **belonging to an auth mount**. Role path formats vary by backend; for example:

```text
auth/k8s/role/catalog-api             # Kubernetes auth role
auth/workload-approle/role/catalog-api # AppRole auth role
```

In both examples, the role name is `catalog-api`, yet the login conditions, input credentials, and issued tokens can differ.

A role typically controls two sets of factors:

1. **Who can log in:** binding to a Kubernetes ServiceAccount, JWT claims, `role_id`/`secret_id`, IAM principal, or auth-method-specific attributes.
2. **Which token is issued:** set of policies, TTL/max TTL, token type, and supported constraints such as CIDR depending on the auth method.

Do not equate auth roles with roles located **inside secrets engines**:

| Path | Role type | Effect |
|---|---|---|
| `auth/k8s/role/catalog-api` | Auth role | Allows a Kubernetes workload to log in and receive a token |
| `auth/workload-approle/role/catalog-api` | Auth role | Defines the AppRole login mechanism and issued token |
| `database/roles/reporting` | Database secrets role | Defines how database credentials are issued |
| `certs/roles/service` | PKI secrets role | Specifies certificate issuance conditions |

A workload can **log in via an auth role** and then use the token to call a **database role** for credentials or a **PKI role** for a certificate. The two types of roles serve two different stages.

## 6. Vault Identity: entities, aliases, and permission groups

Vault provides an **Identity** model to represent a logical principal (user or workload) more independently of the login mechanism. Core components:

| Component | Meaning |
|---|---|
| **Entity** | Canonical identity inside Vault, with an entity ID and optional attached metadata/policies |
| **Entity alias** | Identity recognized by an auth method; tied to the auth mount's **mount accessor** and corresponding alias name |
| **Group** | Collection of entities/subgroups, used to manage permissions in aggregate |
| **Group alias** | Links an external group from an identity provider to a corresponding Vault group, when configured |
| **Identity policy** | Policy that can be attached to an entity/group and evaluated alongside token permissions |

For example, a service might log in via Kubernetes at `auth/k8s/` when running on a cluster and via JWT auth at `auth/ci-jwt/` in a pipeline. If the organization **deliberately maps** both identity aliases to the same entity, Vault can treat them as the same logical principal for identity management.

```mermaid
flowchart TD
    K["Kubernetes alias (mount accessor + alias name)"] --> E["Vault Identity Entity: catalog-service"]
    J["JWT alias (mount accessor + alias name)"] --> E
    E --> G["Identity group: catalog-readers"]
    G --> P["Identity policies"]
    E --> T["Token issued after login"]
    T --> A["ACL: permissions from token and identity"]
```

**Do not merge two identities simply because both use the string `catalog-api`.** An alias also depends on the auth mount accessor and the auth method's naming rules. Incorrectly merging identities can cause one workload to inherit another workload's permissions. Depending on the method/configuration, Vault may auto-create entities/aliases on login or administrators may manage mappings; inspect the actual Identity state rather than assuming.

### Token policies and identity policies

Policies on a Vault token can come from multiple sources. To interpret effective permissions, distinguish:

- **Token policies:** policies attached to the token at issuance, typically coming from role configuration or token-creation rules.
- **Identity policies:** policies attached to the entity or identity group associated with the token's identity.
- **Effective capabilities:** permissions for an API path decided by Vault after applying all policies and relevant access controls. In ACLs, `deny` overrides other granted permissions.

Therefore, reading only the `token_policies` field of an auth role is **not enough** to conclude every permission a workload has after logging in. You must inspect the token/identity and effective access capabilities.

## 7. From authentication to authorization: Catalog KV v2 example

Suppose Vault already has a **KV v2** mount at `apps/kv/`, where Catalog's secret resides at logical path `catalog/config`. The corresponding secret read API is `apps/kv/data/catalog/config`.

### 7.1. Create an ACL policy restricting to read access

Contents of policy `catalog-read`:

```hcl
path "apps/kv/data/catalog/config" {
  capabilities = ["read"]
}
```

Write the policy from an HCL file using a privileged admin account:

```bash
vault policy write catalog-read catalog-read.hcl
```

The command assumes the HCL content above has been saved to `catalog-read.hcl` in the lab environment. For KV v2, the policy path needs the **`data/`** segment for reading/writing data. `read` permission on this secret does not automatically grant `list` on keys, overwrite access, or access to other secrets.

### 7.2. Configure the Kubernetes role

The example below applies only to a **Vault lab** with auth method administrative permissions:

```bash
# Enable Kubernetes auth at a custom mount if this mount does not exist yet.
vault auth enable -path=k8s kubernetes

# After an administrator has configured auth/k8s/config to verify JWTs:
vault write auth/k8s/role/catalog-api \
    bound_service_account_names="catalog-api" \
    bound_service_account_namespaces="apps" \
    token_policies="catalog-read" \
    token_ttl="30m"
```

Meaning of the values in the example:

| Setting | Meaning |
|---|---|
| `auth/k8s/` | Selected auth mount, distinct from the type name `kubernetes` |
| `catalog-api` after `/role/` | Auth role name for login requests |
| `bound_service_account_names` | Accepts only matching ServiceAccounts |
| `bound_service_account_namespaces` | Accepts only matching namespaces |
| `token_policies` | Policies attached to tokens issued by the role |
| `token_ttl` | Requested token lifetime; still subject to system limits |

Simply enabling the auth mount and creating the role is **not enough** for Kubernetes login to succeed. `auth/k8s/config` must be properly configured with the Kubernetes API/issuer/CA and a token reviewer mechanism or suitable verification setup. Additionally, parameters such as JWT audience must match the deployment configuration.

Read back the role and mount configuration:

```bash
vault auth list -detailed
vault read auth/k8s/role/catalog-api
```

### 7.3. Login request and returned token

The workload sends the following logical request, with the JWT obtained from Kubernetes identity provisioning:

```http
POST /v1/auth/k8s/login
Content-Type: application/json

{
  "role": "catalog-api",
  "jwt": "<SERVICE_ACCOUNT_JWT>"
}
```

Illustrative `auth` portion of Vault's response:

```json
{
  "auth": {
    "client_token": "<VAULT_TOKEN>",
    "policies": ["default", "catalog-read"],
    "lease_duration": 1800,
    "renewable": true,
    "entity_id": "<ENTITY_ID>"
  }
}
```

Values in `<...>` are placeholders, while `renewable`, the policy list, and duration in an actual response depend on configuration. The `client_token` field is a **secret that must be protected**; do not log the request JWT or the returned token. The token is used in subsequent requests, typically in the `X-Vault-Token` header.

After login:

```http
GET /v1/apps/kv/data/catalog/config
X-Vault-Token: <VAULT_TOKEN>
```

Vault evaluates the `read` capability on `apps/kv/data/catalog/config`. If the same token calls `apps/kv/data/billing/config` without permission, Vault rejects it even though the token is valid and unexpired.

### 7.4. AppRole example with the same policy

A workload not running on Kubernetes can use AppRole with a similar Catalog read policy:

```bash
vault auth enable -path=workload-approle approle

vault write auth/workload-approle/role/catalog-api \
    token_policies="catalog-read" \
    token_ttl="30m" \
    secret_id_ttl="10m" \
    secret_id_num_uses=1
```

Depending on the configured issuance mechanism, the client receives `role_id` and `secret_id` over a secure channel to call:

```http
POST /v1/auth/workload-approle/login
Content-Type: application/json

{
  "role_id": "<ROLE_ID>",
  "secret_id": "<SECRET_ID>"
}
```

This role belongs to `auth/workload-approle/` and is not directly linked to the same-named role under `auth/k8s/`. The two auth methods merely share the **ACL policy `catalog-read`** as configured in the example. Never print real `secret_id` or JWT values in shell history, logs, tickets, shared screens, or source code.

## 8. Where does Spring Vault place auth methods and roles?

In a Java application using Spring Vault, responsibilities can be pictured as follows:

```text
Authentication material from environment
  ├── Kubernetes ServiceAccount JWT
  ├── AppRole role_id + secret_id
  └── JWT/OIDC or other supported method
            |
            v
ClientAuthentication + auth mount / role config
            |
            v
SessionManager (manages Vault token/session)
            |
            v
VaultTemplate
            |
            +--> KV v2: apps/kv/data/catalog/config
            +--> Transit: crypto/encrypt/...
            +--> PKI: certs/issue/...
```

`ClientAuthentication` is the authentication abstraction Spring Vault uses to log in via the configured method. The session manager supplies tokens to `VaultTemplate` requests; how tokens are cached, renewed, or re-acquired depends on the implementation and lifecycle configuration. `VaultTemplate` focuses on Vault API operations and **does not decide which auth role Vault accepts**.

The Java code below shows the business logic for reading KV once a `VaultTemplate` bean has been configured with appropriate workload authentication:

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
        this.kv = vaultTemplate.opsForKeyValue("apps/kv", KeyValueBackend.KV_2);
    }

    public String readUsername() {
        VaultResponse secret = kv.get("catalog/config");
        if (secret == null || secret.getData() == null) {
            throw new IllegalStateException("Catalog Vault secret not found");
        }
        Object username = secret.getData().get("username");
        if (!(username instanceof String)) {
            throw new IllegalStateException("Missing valid username");
        }
        return (String) username;
    }
}
```

In this example, **`apps/kv` is the secrets engine mount**, completely separate from **`auth/k8s`, which is the auth mount**. The `get("catalog/config")` call uses the logical path relative to the KV v2 mount; Spring Vault handles the `data/` API layer. The Java service code does not need to know the ServiceAccount JWT or Secret ID; those belong to connection and authentication configuration.

For long-running deployments, ensure you have a token session management mechanism compatible with the auth method, satisfy TLS requirements, supply credentials via the platform, and avoid using root tokens or hardcoded tokens. Spring Vault has session lifecycle mechanisms and supports secret lease management, yet **token renewal** and **dynamic credential lease renewal** are two separate responsibilities.

## 9. Token, TTL, lease, and identity: where do they differ?

Login typically returns a Vault token with a TTL and fields such as policies, entity ID, or renewability. These fields serve different roles:

| Attribute | Description |
|---|---|
| **Token TTL** | How long the token can still be used; constrained by TTL/max TTL, token type, and system configuration |
| **Token renewability** | Whether the token can be renewed via the appropriate mechanism; not every token is renewable |
| **Token revocation** | Invalidates the token and can affect associated leases per Vault mechanics |
| **Entity ID / alias** | Connects the token to an identity recognized in Vault |
| **Secret lease TTL** | Validity period of dynamic credentials issued by a secrets engine; conceptually independent of token TTL |
| **KV v2 version** | Version number of key–value data; not a session/token lifetime or secret lease |

For instance, Catalog's token may have a 30-minute TTL, yet a static password read from KV is not automatically rotated or erased when the token expires. With dynamic Database credentials, a lease issued by the Database engine can expire or be revoked under its own policy. Applications must handle both lifecycles if they use both tokens and dynamic secrets.

When a token expires, requests to a secrets engine fail because authentication is no longer valid. That differs from a token that is still valid but lacks policy permission on an API path. Both situations can manifest as access errors and should be diagnosed in order.

## 10. Checking permissions and diagnosing errors

In a test environment, use the **failing workload's token**, or a test token with equivalent conditions, to observe results. Avoid using an admin/root token to prove an application has access, because admin permissions differ from workload permissions.

```bash
# Check current auth mounts and role config (requires appropriate read permissions).
vault auth list -detailed
vault read auth/k8s/role/catalog-api

# Inspect details of the current token itself.
vault token lookup

# Query effective capabilities on KV v2 read paths.
vault token capabilities apps/kv/data/catalog/config
vault token capabilities apps/kv/data/billing/config
```

| Symptom | What to check first | Resolution |
|---|---|---|
| `404` at login endpoint | Wrong auth mount: app calls `auth/kubernetes/login` while plugin is mounted at `auth/k8s/` | Compare `vault auth list` with the client's path configuration |
| `403` or rejected **during login** | Invalid JWT/credentials, ServiceAccount/namespace mismatch with role, wrong JWT issuer/audience, incomplete auth verification config | Check auth plugin, role binding, platform token, and redacted audit logs |
| Login succeeds, but `403` when reading KV | Token lacks `read` on the actual KV v2 API path | Compare `vault token capabilities`, ACL policy, and `data/` |
| Can read Catalog but cannot access Billing | Policy restricts scope as intended | This may be the desired security boundary; do not widen access unless needed |
| Token worked earlier, but later requests fail | Token expired/revoked or session failed to renew/re-authenticate | Check TTL, renewability, session manager, and re-login mechanism |
| Same role name, different permissions | Roles sit under different auth mounts/namespaces, or differ in identity groups/policies | Verify mount path, namespace, token policies, and identity policies |
| Token appears over-privileged | Token inherits extra policies from identity/group or broad role | Inspect both token and Identity; tighten permissions at the issuing source |

Errors occurring at the **login step** and at the **secrets engine call step** must be separated. Login is workload authentication; reading a secret requires both authentication **and** authorization on the specific endpoint.

## 11. Practice: from ServiceAccount to KV read access

Perform this in an **authorized Vault/Kubernetes lab** with dummy secrets. Requires Kubernetes auth configured for JWT verification and a KV v2 mount `apps/kv/`. No real credentials are needed.

1. **Identify both mounts:** run `vault auth list` to find the auth mount and `vault secrets list` to find the secrets engine mount. Write down how `auth/k8s/` and `apps/kv/` differ.
2. **Create a restricted policy:** add `catalog-read` with `read` at `apps/kv/data/catalog/config`. Write dummy data for `catalog/config` using a lab token with write permissions.
3. **Create a matching role:** configure `auth/k8s/role/catalog-api` with `bound_service_account_names=catalog-api`, `bound_service_account_namespaces=apps`, and `token_policies=catalog-read`.
4. **Test valid login:** from a Pod with the matching ServiceAccount/namespace, log in via the Spring Vault client or an approved test mechanism. Record the login result, TTL, and policies **without exposing the token/JWT**.
5. **Test authorization:** use `VaultTemplate` or CLI with the workload's token to read `catalog/config`; attempt to read an unauthorized key and verify the operation is denied.
6. **Test mismatched role conditions:** use a lab identity with a different ServiceAccount name or namespace and attempt login. Distinguish errors before token issuance from missing-policy errors after login.
7. **Observe lifecycle:** check TTL and session behavior as the token approaches expiration; ensure the application has a renewal/re-login strategy compatible with the environment.

Success means you can trace the full chain **ServiceAccount JWT → auth mount → auth role → Vault token → ACL policy → KV v2 path** and explain why a workload can log in successfully yet still be denied access to a specific secret.

## 12. Summary

- **Auth method** verifies a workload's identity proof; **auth mount path** identifies the authentication instance.
- **Auth role** belongs to an auth mount and controls login conditions and issued token attributes; identically named roles on different mounts are not automatically the same.
- **Identity entity/alias** represents a logical principal and can add policies via entities or groups; identity mapping must rely on the auth mount accessor and identity rules.
- **Vault token** is the output of login; **ACL policy** determines capabilities on the secrets engine's actual API paths.
- **Spring Vault** uses `ClientAuthentication` and session management to supply tokens to `VaultTemplate`; business code only needs to know the secrets engine mount and appropriate secret path.

Core principle: **verifying identity is only the entry requirement; reading or writing data always requires an appropriate policy on the specific API path**. For Java services using Spring Vault, configuring the auth method, role, identity, and token lifecycle properly is just as important as calling `VaultTemplate` correctly.
