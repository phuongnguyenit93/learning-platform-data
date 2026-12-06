# Roles, Kubernetes Namespaces, and Allowed ServiceAccount Names

When a Java application running in Kubernetes accesses HashiCorp Vault via **Spring Vault**, the first question is not "which role name does the client send?", but rather **"which Kubernetes identity is actually permitted by Vault to use that role?"**. If a Vault role grants permission to read billing data while allowing every ServiceAccount in every namespace to log in, Vault-side policy protection alone is not tight enough: any workload with an accepted JWT can obtain a token carrying that policy.

This lesson belongs to the **Kubernetes and JWT** chapter of the **SPRING_VAULT** module. Its focus is configuring the **Vault Kubernetes authentication role**, restricting **ServiceAccount names** and **Kubernetes namespaces**, and combining **audience**, **Vault policy**, and the Pod's actual identity. Only from within this boundary does `VaultTemplate` access KV secrets, Transit encryption, or PKI per granted permissions; the Vault token lifecycle and secret leases are still managed separately.

After this lesson, you will be able to:

1. Distinguish between Kubernetes ServiceAccount, namespace, JWT, Vault auth role, Vault policy, and Vault token.
2. Write roles using `bound_service_account_names` and `bound_service_account_namespaces` following the principle of least privilege.
3. Predict accurately which Pods can log in to a role, even when ServiceAccount names match across different namespaces.
4. Understand the effects of `audience`, namespace label selectors, the `*` wildcard, and Vault identity aliases.
5. Configure Pods and Spring Vault to match the Vault role; verify 403 errors at login vs. KV read steps.
6. Design tests validating allowed/denied cases, monitor failures, and safely modify roles.

## 1. Who Checks What?

A typical system has four components:

| Component | Represents | Responsibility |
| --- | --- | --- |
| **Kubernetes ServiceAccount** | Workload identity, e.g., `apps-prod/orders-api`. | Kubernetes issues a JWT to Pods running with that SA. |
| **Kubernetes TokenReview** | API that validates JWT identity. | Tells Vault whether the JWT is valid, bound to the expected SA/namespace, and carries a matching audience. |
| **Vault Kubernetes auth role** | Rules for *who may log in* to a role. | Checks SA name, namespace, and audience; determines the policies/TTL of the Vault token to issue. |
| **Vault policy** | Rules for *what the post-login token may do*. | Allows/denies Vault endpoints: reading KV v2, Transit, PKI, etc. |

```mermaid
flowchart LR
    P["Pod: apps-prod/orders-api"] --> J["ServiceAccount JWT"]
    J --> L["Spring Vault: role=orders-prod-read"]
    L --> A["Vault auth/kubernetes/login"]
    A --> R["Kubernetes TokenReview"]
    R --> B{"Vault role:<br/>SA, namespace,<br/>audience match?"}
    B -->|No| N["403: deny login"]
    B -->|Yes| V["Vault token with policy orders-prod-read"]
    V --> Q["VaultTemplate calls KV/Transit/PKI"]
    Q --> C{"Policy allows<br/>exact API path?"}
    C -->|Yes| Y["Execute operation"]
    C -->|No| X["403: deny operation"]
```

Each layer's role cannot replace another:

- **Kubernetes RBAC** controls SA permissions when calling the *Kubernetes API*, such as reading a ConfigMap or calling `TokenReview`. RBAC does **not** automatically grant permission to read secrets in Vault.
- **Vault role** binds *which Kubernetes identity* may receive a particular Vault token.
- **Vault policy** controls the *permissions of the Vault token* after authentication; the application cannot pick arbitrary policies when sending `role`.
- **Kubernetes namespace** (`apps-prod`) is different from a **Vault Enterprise namespace** (if the organization uses Vault Enterprise). The `bound_service_account_namespaces` field always refers to the *Kubernetes ServiceAccount's namespace*, not Vault's `X-Vault-Namespace` header.

## 2. ServiceAccounts with the Same Name in Two Namespaces Are Two Different Identities

In Kubernetes, a ServiceAccount is a **namespaced** resource. The following two objects are two separate identities even though their names match:

```text
system:serviceaccount:apps-prod:orders-api
system:serviceaccount:apps-staging:orders-api
```

In a Pod's JWT, the `sub` claim usually takes this form. Namespace and SA info also appear in token metadata or TokenReview responses. Vault Kubernetes auth verifies the actual identity proven by the token and **does not trust** an arbitrary namespace string sent by Java.

Example with three Pods:

| Pod | Namespace | `serviceAccountName` | SA Identity |
| --- | --- | --- | --- |
| `orders-prod-...` | `apps-prod` | `orders-api` | `apps-prod/orders-api` |
| `orders-staging-...` | `apps-staging` | `orders-api` | `apps-staging/orders-api` |
| `report-prod-...` | `apps-prod` | `report-api` | `apps-prod/report-api` |

If a role only allows `orders-api` in `apps-prod`, the first Pod can log in (if other conditions hold), whereas **both of the other Pods are rejected**. Restricting only `bound_service_account_names=orders-api` while opening all namespaces gives staging a chance to obtain a production role token.

**A Vault role name is not a Kubernetes identity.** The role `orders-prod-read` is a resource name in Vault; the JWT does not contain this role. The client sends the role at login, while Vault still verifies all constraints independently using a valid JWT.

## 3. Authorization Logic of a Kubernetes Auth Role

The two primary fields are:

- `bound_service_account_names`: list of **ServiceAccount names** allowed to use the role; required when creating a role.
- `bound_service_account_namespaces`: list of allowed **Kubernetes namespaces**; `bound_service_account_namespace_selector` can be used to match namespaces by labels instead of a fixed list.

The `audience` field restricts the JWT's `aud` claim. An easy-to-remember model:

```text
Login succeeds when:
  JWT is valid via TokenReview
  AND ServiceAccount name matches bound_service_account_names
  AND namespace matches (allowed list OR namespace selector)
  AND audience matches role configuration
  AND auth method / reviewer / TLS / network are working

After login:
  Vault token can only perform actions permitted by its policy.
```

For a role using only a namespace list:

```hcl
# Illustrative notation (not HCL policy file syntax)
serviceAccountAllowed = name in ["orders-api"]
namespaceAllowed      = namespace in ["apps-prod"]
audienceAllowed       = jwt.aud contains "vault"
allowLogin            = validJwt && serviceAccountAllowed
                      && namespaceAllowed && audienceAllowed
```

Do not confuse **AND between SA name and namespace** with **OR when combining a namespace list and selector**. In Vault versions supporting `bound_service_account_namespace_selector`, setting both means a namespace satisfying **either** condition is allowed; this must be examined carefully when configuring access.

### Matrix for a Production Role

Suppose the `orders-prod-read` role has:

```yaml
bound_service_account_names:
  - orders-api
bound_service_account_namespaces:
  - apps-prod
audience: vault
token_policies:
  - orders-prod-read
```

This represents **logical values** for readability; the YAML above is not a Kubernetes manifest or a Vault config file loaded directly.

| Namespace | ServiceAccount | JWT audience | Login to `orders-prod-read` |
| --- | --- | --- | --- |
| `apps-prod` | `orders-api` | `vault` | **Allowed** if JWT/TokenReview is valid. |
| `apps-staging` | `orders-api` | `vault` | **Denied**: wrong namespace. |
| `apps-prod` | `report-api` | `vault` | **Denied**: wrong ServiceAccount name. |
| `apps-staging` | `report-api` | `vault` | **Denied**: both name and namespace are wrong. |
| `apps-prod` | `orders-api` | `other-service` | **Denied**: audience mismatch. |
| `apps-prod` | `orders-api` | `vault` but JWT expired/revoked | **Denied**: invalid JWT despite matching name and namespace. |

Key point: **login success** only indicates that Vault verified a valid identity and accepted the bound constraints. A request to read `kv/data/...` can still receive `403 permission denied` if the Vault policy does not grant permission.

## 4. Complete Least-Privilege Role Configuration

**Lab scenario:** the `orders-api` application runs in the `apps-prod` namespace and needs to read only the `kv/prod/orders/config` configuration from the KV v2 secrets engine. Vault Kubernetes auth is mounted at `auth/kubernetes`. All Vault commands are run by an operator logged in with appropriate privileges; the Java application has no permission to create roles or edit policies.

### 4.1. Prepare Kubernetes Resources

Create a dedicated namespace and ServiceAccount:

```bash
kubectl create namespace apps-prod
kubectl -n apps-prod create serviceaccount orders-api
```

The `create` commands are for a sandbox where resources do not yet exist; in a GitOps-managed environment, create manifests and apply them via an authorized pipeline. If the namespace/SA already exists, inspect and reuse the exact object to avoid duplicates.

The `orders-api` Pod uses that ServiceAccount and declares a projected JWT dedicated to Vault:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: apps-prod
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      automountServiceAccountToken: false
      containers:
        - name: orders-api
          image: registry.example.com/orders-api:1.0.0
          env:
            - name: VAULT_URI
              value: "https://vault.vault.svc:8200"
            - name: VAULT_K8S_ROLE
              value: "orders-prod-read"
          volumeMounts:
            - name: vault-auth
              mountPath: /var/run/secrets/vault
              readOnly: true
      volumes:
        - name: vault-auth
          projected:
            sources:
              - serviceAccountToken:
                  path: jwt
                  audience: vault
                  expirationSeconds: 3600
```

In this example, the URL and image are deployment environment **placeholders**; replace them with a Vault endpoint with valid TLS and a real image. The Kubernetes API issues the JWT for the **ServiceAccount used by the Pod**, not for the Vault role name. The token file is mounted at `/var/run/secrets/vault/jwt`; the application must read that file when logging in.

### 4.2. Configure Kubernetes Auth and TokenReview

An operator enables the auth method if it is not yet enabled:

```bash
vault auth enable -path=kubernetes kubernetes
```

Vault needs the Kubernetes API info, CA, and an identity permitted to call `TokenReview`. If Vault runs **inside Kubernetes** with a dedicated `vault/vault-auth` SA, one way is:

```bash
kubectl create clusterrolebinding vault-auth-token-review \
  --clusterrole=system:auth-delegator \
  --serviceaccount=vault:vault-auth

vault write auth/kubernetes/config \
  kubernetes_host="https://kubernetes.default.svc:443"
```

This assumes the Vault Pod actually runs with the `vault-auth` SA in the `vault` namespace and has a local SA token and CA mounted; supported Vault versions can use the local credential and re-read the reviewer token after rotation. If Vault is **outside the cluster**, operators must configure connectivity, CA verification, and an appropriate reviewer token provider. In a setup using a dedicated reviewer, the **`orders-api` Pod does not need** Kubernetes RBAC `system:auth-delegator`.

Do not run `vault auth enable` or `clusterrolebinding` a second time if the resources already exist; check with `vault auth list` and `kubectl get clusterrolebinding` before applying in a shared environment. The reviewer permission is for **verifying JWTs**, not for giving the application extra KV permissions in Vault.

### 4.3. Create the Secret and Policy

Enable KV v2 if the `kv` mount does not exist yet and create test data:

```bash
vault secrets enable -path=kv kv-v2

vault kv put -mount=kv prod/orders/config \
  username="orders-demo" \
  mode="readonly"
```

The two values above are **dummy data**. Never pass real passwords on a command line that enters shell history or CI logs.

Save `orders-prod-read.hcl` to create the policy:

```hcl
path "kv/data/prod/orders/config" {
  capabilities = ["read"]
}
```

Write the policy:

```bash
vault policy write orders-prod-read orders-prod-read.hcl
```

KV v2 has the data-read endpoint `kv/data/prod/orders/config`. This path differs from the CLI display `kv/prod/orders/config`; metadata/listing permissions reside at a different API path and are **not automatically granted** by this data read-only policy.

### 4.4. Create the Vault Kubernetes Role

```bash
vault write auth/kubernetes/role/orders-prod-read \
  bound_service_account_names="orders-api" \
  bound_service_account_namespaces="apps-prod" \
  audience="vault" \
  token_policies="orders-prod-read" \
  token_no_default_policy=true \
  token_ttl="15m" \
  token_max_ttl="1h"
```

Verify the result:

```bash
vault read auth/kubernetes/role/orders-prod-read
vault policy read orders-prod-read
```

| Parameter | Meaning | Security note |
| --- | --- | --- |
| `bound_service_account_names` | Only SA named `orders-api`. | Do not grant `*` if only one workload needs access. |
| `bound_service_account_namespaces` | Only the `apps-prod` namespace. | Prevents an identically named SA in staging from obtaining the production role. |
| `audience` | JWT must have a matching `vault` audience. | Use an explicit projected token to control audience. |
| `token_policies` | Policy attached to the Vault token after login. | Grant only required paths; never attach admin policies. |
| `token_no_default_policy` | Do not automatically attach Vault's `default` policy. | This is a strict choice in the example; if the app needs endpoints granted by `default`, grant them intentionally. |
| `token_ttl`, `token_max_ttl` | Initial TTL and renewal ceiling per role. | Actual TTL is also subject to mount/system limits; this is not the SA JWT's TTL. |

The actual Vault role is a server-side administrative object. The `role=orders-prod-read` parameter sent by Spring Vault at login **cannot bypass** the constraints above.

## 5. How Does Spring Vault Use the Role?

In `KubernetesAuthentication`, Java needs the **role name**, the **auth mount** path, and the JWT read from the ServiceAccount token file. Spring Vault 4.1.x example with `spring-vault-core`:

```java
import java.net.URI;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.KubernetesAuthentication;
import org.springframework.vault.authentication.KubernetesAuthenticationOptions;
import org.springframework.vault.authentication.KubernetesServiceAccountTokenFile;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class VaultKubernetesConfiguration extends AbstractVaultConfiguration {

    @Value("${VAULT_URI}")
    private URI vaultUri;

    @Value("${VAULT_K8S_ROLE:orders-prod-read}")
    private String role;

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(vaultUri);
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        KubernetesAuthenticationOptions options =
            KubernetesAuthenticationOptions.builder()
                .path("kubernetes")
                .role(role)
                .jwtSupplier(new KubernetesServiceAccountTokenFile(
                    "/var/run/secrets/vault/jwt"))
                .build();

        return new KubernetesAuthentication(options, vaultClient());
    }
}
```

`path("kubernetes")` is the auth mount name in Vault (`auth/kubernetes`), **not** a path to a Kubernetes namespace. `role("orders-prod-read")` selects the role to log in to; `jwtSupplier(...)` retrieves the Pod's actual JWT. Spring Vault reads the updated credential whenever login occurs, fitting projected tokens rotated by the kubelet. If using an older Spring Vault version, check the appropriate constructor overload taking `RestOperations`/`RestClient`.

After logging in, `VaultTemplate`/`VaultOperations` sends the **Vault token** to read KV v2:

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.Versioned;

@Service
public class OrdersConfigReader {
    private final VaultOperations vault;

    public OrdersConfigReader(VaultOperations vault) {
        this.vault = vault;
    }

    public String mode() {
        Versioned<Map<String, Object>> secret =
            vault.opsForVersionedKeyValue("kv").get("prod/orders/config");
        if (secret == null || secret.getData() == null) {
            throw new IllegalStateException("Missing Vault configuration");
        }
        Object value = secret.getData().get("mode");
        if (!(value instanceof String)) {
            throw new IllegalStateException("Invalid Vault configuration");
        }
        return (String) value;
    }
}
```

This assumes the application already has the session manager provided by `AbstractVaultConfiguration`; there is no need to manually add `X-Vault-Token` to requests. Login success is **not enough** to guarantee KV read success; the read must still match `kv/data/prod/orders/config` in the policy.

### Spring Cloud Vault Variant

If the project uses **Spring Cloud Vault** instead of manually registering `AbstractVaultConfiguration` beans:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.vault.svc:8200
      authentication: KUBERNETES
      kubernetes:
        role: orders-prod-read
        kubernetes-path: kubernetes
        service-account-token-file: /var/run/secrets/vault/jwt
```

These properties only configure the client; if Vault does not yet have the corresponding role and policy, changing YAML in Java **will not create** them. Choose one application configuration approach that fits your existing stack to avoid duplicate auth/session beans.

## 6. When Multiple Namespaces or Multiple ServiceAccounts Are Needed

A Vault role can accept **lists** of SAs and namespaces. For example, two ServiceAccounts `orders-api` and `orders-worker` in two namespaces `apps-prod-a` and `apps-prod-b`:

```bash
vault write auth/kubernetes/role/orders-shared \
  bound_service_account_names="orders-api,orders-worker" \
  bound_service_account_namespaces="apps-prod-a,apps-prod-b" \
  audience="vault" \
  token_policies="orders-shared"
```

**Easy to miss:** these two lists are evaluated **independently**. The role above permits up to **four combinations**, not only the specific pairs an operator might have in mind:

| Namespace | `orders-api` | `orders-worker` |
| --- | --- | --- |
| `apps-prod-a` | Considered for login | Considered for login |
| `apps-prod-b` | Considered for login | Considered for login |

If the intent is to allow only **`apps-prod-a/orders-api`** and **`apps-prod-b/orders-worker`**, create **two separate roles** for each namespace–SA pair or design another binding mechanism. A single role with list A and list B does not automatically express a 1-to-1 pairing.

### Wildcard `*` and Scope Expansion Risks

`bound_service_account_names="*"` means **every SA name** within eligible namespaces; `bound_service_account_namespaces="*"` opens **every namespace** for eligible SA names. Avoid wildcards in production unless there is a specific reason and the attached policy is tightly scoped; never open both dimensions to every workload. The API and plugin validate binding values on role creation, yet even if a single-sided wildcard is accepted, its permission impact must still be evaluated.

Example:

```bash
# OVER-BROAD PERMISSIONS: any SA named "orders-api" in any namespace
vault write auth/kubernetes/role/orders-all-namespaces \
  bound_service_account_names="orders-api" \
  bound_service_account_namespaces="*" \
  audience="vault" \
  token_policies="orders-read"
```

If `apps-staging/orders-api` holds a valid JWT with `aud=vault`, it can obtain a token for this role. Having the same ServiceAccount name in two namespaces does not mean the two workloads are equally trusted.

## 7. Namespace Label Selector: Flexible, but Understand the OR Rule

In supported Vault versions (`bound_service_account_namespace_selector` was introduced in Vault 1.16+), a role can select namespaces by **labels on the namespace itself** instead of listing names. For example, allowing only namespaces carrying both labels `environment=staging` and `team=orders`:

```bash
kubectl label namespace apps-staging \
  environment=staging \
  team=orders

vault write auth/kubernetes/role/orders-staging \
  bound_service_account_names="orders-api" \
  bound_service_account_namespace_selector='{"matchLabels":{"environment":"staging","team":"orders"}}' \
  audience="vault" \
  token_policies="orders-staging-read"
```

The role above only considers Pods with **ServiceAccount name `orders-api`** in namespaces carrying matching labels. This is a **namespace label selector**, not a Pod, Deployment, or ServiceAccount label selector. In Vault's Kubernetes auth API, `matchExpressions` is currently **not supported** for this selector; using `matchLabels` as shown in the example is the supported form.

For the selector to work, **Vault needs permission to read namespaces** from the Kubernetes API in order to inspect labels. This permission belongs to the identity Vault uses to query Kubernetes, not necessarily the application's SA. Operators must verify namespace read capability, reviewer configuration, and RBAC matching the plugin/Vault version in use.

### OR Warning When Combining Selector and Static List

If you set:

```text
bound_service_account_namespaces = ["apps-prod"]
bound_service_account_namespace_selector =
  {"matchLabels":{"environment":"staging","team":"orders"}}
```

Vault accepts a namespace if:

```text
namespace == "apps-prod"
OR
namespace has both labels environment=staging and team=orders
```

Therefore, the role can allow **both the listed production namespace and any staging namespaces matching the labels**. Do not set both fields thinking "the namespace must both appear in the list AND carry the labels" (AND). When strict, easily auditable permissions are required, **listing fixed namespaces** or splitting roles is usually simpler than using a selector.

Selector safety also depends on **who has permission to create namespaces or edit namespace labels**. An account able to add the label `team=orders` onto an untrusted namespace could bring that namespace's workloads into the role's scope. Restrict RBAC for modifying namespace labels, enforce admission policies, and treat labels as part of your authorization policy.

## 8. Identity Aliases, SA Names, and UIDs When Objects Are Recreated

A Kubernetes ServiceAccount has both a **name** (e.g., `orders-api`) and a Kubernetes-generated **UID**. If a ServiceAccount is deleted and recreated with the same name in the same namespace, the new UID differs from the old UID. This affects Vault **identity aliases**:

- By default, `alias_name_source="serviceaccount_uid"`. Vault uses the SA UID as the alias, which is recommended because it prevents identity confusion after an SA is deleted and recreated.
- You can choose `alias_name_source="serviceaccount_name"` to base the alias on name and namespace (e.g., `apps-prod/orders-api`). This makes the alias name more stable, but carries a **risk of identity takeover** if someone can delete/recreate an SA with the same name; use it only when your organization strictly controls the SA lifecycle and accepts the risk.

An alias is part of **Vault Identity**; it does not replace `bound_service_account_names`, `bound_service_account_namespaces`, or JWT TokenReview. The fact that a role permits an SA name does not prove the SA UID matches the object from a previous deployment. For sensitive systems, control Kubernetes permissions for creating, editing, and deleting ServiceAccounts, and manage identity aliases in Vault.

## 9. Token Lifecycle and Impact of Modifying a Role

Three expiration layers must be viewed separately:

| Layer | Issuer / manager | Consequence for role/namespace |
| --- | --- | --- |
| **Kubernetes SA JWT** | Issued by API server per TokenRequest; kubelet refreshes projected token. | The JWT proves SA/namespace at **authentication time**; once expired or revoked, new logins are rejected. |
| **Vault token** | Issued by Vault after login; Spring Vault session manager can renew/re-login. | Carries its own policy/TTL; tightening a role affects future logins but **does not automatically revoke all previously issued tokens**. |
| **Secret lease** | KV/dynamic secrets/PKI/Transit depending on engine; lease manager if used by the app. | Has its own lifecycle; Kubernetes auth roles do not replace lease revoke/renew logic. |

If you discover a role mistakenly allowed `apps-staging` into production permissions, tightening `bound_service_account_namespaces` back to `apps-prod` is necessary, yet **not sufficient** to revoke access from Vault tokens already issued before the edit. In a real incident, assess active tokens and revoke related tokens/leases per Vault operational procedures. Do not delete the entire auth mount indiscriminately, as that has a broad blast radius.

A Spring Vault application can also keep an active Vault token after the SA JWT changes. `KubernetesAuthentication` only supplies the JWT when Vault login is required; do not force a new login on every `VaultTemplate` call. If a JWT is revoked, new logins will fail, while an old Vault token may remain valid according to its own policy.

## 10. Common Errors and Locating the Exact Layer

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| `auth/kubernetes/login` returns 403 for a staging Pod | Role only binds the production namespace. | Check `bound_service_account_namespaces` and the Pod's actual namespace. |
| Production Pod cannot log in despite right SA name | Pod `serviceAccountName` differs from expected; wrong namespace; JWT audience mismatch. | Check Pod spec, Vault role, and projected token configuration. |
| Logins fail across Pods right after editing the role | Bound names/namespaces list changed, audience changed, or role deleted. | Compare role config changes and audit/login errors. |
| Logins fail across Pods even though role did not change | Vault reviewer JWT expired, missing TokenReview RBAC, TLS/network error to Kubernetes API. | Check `auth/kubernetes/config`, reviewer identity, and Vault → API server connectivity. |
| Login succeeds but KV read gets 403 | Policy lacks `read` on `kv/data/prod/orders/config` or wrong path. | Check `vault policy read` and actual API path; distinct from login failure. |
| Namespace selector errors or does not match | Vault cannot read namespaces, selector syntax invalid, labels put on Pod instead of namespace. | Check RBAC namespace read permission, `kubectl get namespace --show-labels`, and `matchLabels` syntax. |
| After recreating SA with same name, Identity differs | SA UID changed; Vault alias uses UID by default. | Compare SA UID and `alias_name_source` setting; do not merge identities blindly. |
| Java reports missing JWT file | Pod disabled automount but forgot projected volume, or wrong mountPath. | Inspect `volumeMounts` and file path inside container without printing JWT contents. |

A few observation commands that do not print credentials:

```bash
# Actual SA identity and namespace of the Pod
kubectl -n apps-prod get pod -l app=orders-api \
  -o custom-columns=NAME:.metadata.name,NAMESPACE:.metadata.namespace,SA:.spec.serviceAccountName

# Inspect ServiceAccount and its current UID
kubectl -n apps-prod get serviceaccount orders-api \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid

# Inspect namespaces and labels
kubectl get namespace --show-labels

# Read back the Vault role bindings and policy (requires corresponding admin privileges)
vault read auth/kubernetes/role/orders-prod-read
vault policy read orders-prod-read
```

Never decode JWTs on random websites, write JWTs into logs, or paste real tokens into tickets. You can check whether the token file **exists and is readable** using `test -r` inside the Pod or via a dedicated health diagnostic. When enabling a Vault audit device, restrict access to audit logs and configure masking/protection for sensitive fields.

## 11. Matrix-Based Authorization Testing

In a sandbox with working Vault Kubernetes auth, create test workloads using the **corresponding ServiceAccounts and namespaces**. Every case should use a valid Kubernetes-issued JWT; avoid forging fake JWTs and mistaking signature errors for proof that role bindings work.

1. **Both SA and namespace match:** `apps-prod/orders-api` with audience `vault` logs into `orders-prod-read` successfully and reads `kv/prod/orders/config`.
2. **Matching SA, wrong namespace:** `apps-staging/orders-api` with the same audience is rejected **right at login**.
3. **Wrong SA, matching namespace:** `apps-prod/report-api` is rejected at login.
4. **Matching SA and namespace, wrong audience:** token with `aud=other-service` is rejected because the role requires `vault`.
5. **Same SA name, different UID after recreation:** verify the role still binds by name/namespace and the default Vault Identity alias reflects the new UID; also evaluate Kubernetes issuance conditions.
6. **Wrong policy:** a valid SA logs in successfully, then attempts to read `kv/prod/payments/config` or write `kv/prod/orders/config`, and must be denied.
7. **Multi-namespace list role:** demonstrate the **cross-product** behavior by logging in with each SA name in each listed namespace; if any combination is unintended, split the role.
8. **Namespace selector:** add/remove labels on a sandbox namespace and verify scope changes; if a static list is also configured, demonstrate the **OR** behavior.
9. **Editing a role while Vault tokens are alive:** observe that new logins fail for the removed namespace; verify separately how already-issued Vault tokens are handled under revoke/TTL procedures.

Acceptance criteria: every failure happens at the **exact control layer** (TokenReview/role or policy), no credentials appear in logs, and normal workloads continue operating when SA JWTs/projected tokens rotate and the session manager re-authenticates.

## 12. Operational Checklist and References

Before taking a role to production:

- Use a **dedicated ServiceAccount per workload** in a specific namespace; avoid the `default` SA when unnecessary.
- Allow only the SAs and namespaces each role genuinely needs; prefer separate roles between production and staging.
- Bind `audience` explicitly, use a projected JWT dedicated to Vault, and use a supplier that re-reads the token at login.
- Grant least-privilege policies, control `token_ttl` and `token_max_ttl`, and decide intentionally whether Vault's `default` policy is needed.
- With namespace selectors, restrict permissions to edit labels/namespaces, grant Vault namespace read access, and remember the **OR** rule.
- Keep the default `alias_name_source=serviceaccount_uid` unless you have a requirement and mitigations for name-based aliases.
- Monitor login failures/successes, TokenReview, Vault sessions, and KV API errors; forbid logging JWTs, Vault tokens, and secret values.
- When editing a role or when an SA is deleted/recreated, check both **already-issued Vault tokens** and leases that may need revocation.

**Official sources to cross-check configuration for your version:**

- [HashiCorp Vault — Kubernetes auth method](https://developer.hashicorp.com/vault/docs/auth/kubernetes): `TokenReview`, reviewer JWT, role configuration.
- [HashiCorp Vault — Kubernetes auth API](https://developer.hashicorp.com/vault/api-docs/auth/kubernetes): `bound_service_account_names`, `bound_service_account_namespaces`, namespace selector, audience, identity alias, and Vault token attributes.
- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html): `KubernetesAuthentication`, `KubernetesAuthenticationOptions`, and Vault connectivity.
- [Spring Vault — KubernetesAuthenticationOptions API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/KubernetesAuthenticationOptions.html): role, auth mount path, JWT supplier.
- [Spring Cloud Vault — Authentication](https://docs.spring.io/spring-cloud-vault/reference/authentication.html): configuring role and token file via `spring.cloud.vault.kubernetes`.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) and [Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): namespaces, ServiceAccounts, projected JWTs, and audience.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): controlling permissions to create/edit ServiceAccounts, namespaces, and Kubernetes API calls.
