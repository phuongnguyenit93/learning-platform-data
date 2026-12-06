# Testing Workload Permissions by Namespace and Role

## 1. Goal and Authorization Model

When deploying Java applications in Kubernetes, **Spring Vault** enables workloads to fetch secrets from HashiCorp Vault via `VaultTemplate` without storing a long-lived Vault token in images, environment variables, or Git. A workload can present a **ServiceAccount JWT token** to log in to Vault, obtain a short-lived Vault token, and use that token to call permitted APIs.

In the **Kubernetes and JWT** chapter, the key challenge is not merely logging in successfully, but **proving that each workload receives only the exact permissions scoped to its namespace and role**. A Pod in `team-dev` must not impersonate a Pod in `team-prod`; the `payments` workload must not use `orders` permissions; even a legitimately authenticated `orders` workload must not read secrets outside its granted scope.

After this lesson, you will be able to:

- Distinguish Kubernetes namespaces/ServiceAccounts, **Vault auth method roles**, and **Vault ACL policies**.
- Configure a lab scenario with roles bound by ServiceAccount name, namespace, and JWT audience.
- Test valid logins, rejected logins, and valid logins followed by rejected secret reads.
- Explain the difference between using **Kubernetes auth** (TokenReview) and **JWT auth** (signature/claim verification).
- Bring these checks into integration tests for workloads using `VaultTemplate`, while handling token expiration, permission errors, and audit observability.

### Three Authorization Layers That Must Be Tested Separately

| Layer | Who verifies it? | Question to answer |
| --- | --- | --- |
| Kubernetes ServiceAccount / RBAC | Kubernetes API Server and admission | Which ServiceAccount can the Pod run under? Which Kubernetes APIs may that principal call? |
| Vault auth role | `auth/kubernetes` or `auth/jwt` backend | Does the JWT belong to the workload, namespace, subject, and audience allowed by the role? |
| Vault ACL policy | Vault when the app calls a secret API | Does the issued Vault token have `read`, `list`, `update`, etc. on the exact path? |

**A Vault role is not a Kubernetes `Role` or `RoleBinding`.** Both systems use the term "role," yet they protect different resources. Kubernetes RBAC does not grant Vault permissions; logging in to Vault successfully does not grant permission to read all secrets either.

## 2. Lab Scenario and Expected Matrix

Suppose a Kubernetes cluster has three workloads:

| Workload | Namespace | ServiceAccount | Test role |
| --- | --- | --- | --- |
| Orders Dev | `team-dev` | `orders` | Allowed into Vault role `orders-dev`; reads only Orders' Dev secret. |
| Payments Dev | `team-dev` | `payments` | Not allowed into role `orders-dev`. |
| Orders Prod | `team-prod` | `orders` | Allowed into role `orders-prod`; not allowed to use the Dev role. |

Assume Vault already has a KV v2 mount at `secret/`, with two test keys:

- `secret/data/team-dev/orders/config`
- `secret/data/team-prod/orders/config`

The path `secret/data/...` is the **API path** for KV v2 when writing Vault policies. In the CLI `vault kv get -mount=secret team-dev/orders/config`, the `data/` segment is handled by the KV v2 command. Do not add `data/` twice.

Expected rules:

~~~mermaid
flowchart LR
    D["Pod team-dev / SA orders"] -->|"JWT audience=vault"| A["Vault Kubernetes auth"]
    P["Pod team-dev / SA payments"] -->|"JWT audience=vault"| A
    R["Pod team-prod / SA orders"] -->|"JWT audience=vault"| A
    A -->|"Role checks namespace + SA + audience"| T["Vault token with ACL"]
    T -->|"read granted path"| S["KV v2 secret/data/..."]
    A -->|"Role mismatch"| X["Login denied"]
    T -->|"Path outside policy"| Y["403 permission denied"]
~~~

In the lab, a "pass" must satisfy **two conditions**: authenticating the right workload *and* accessing the right secret; a single successful login response does not prove data isolation.

## 3. How Are Workload JWTs Issued and Verified?

A modern Kubernetes ServiceAccount token is typically issued via the **TokenRequest API** and has an expiration time. The token is a JWT containing fields such as issuer (`iss`), audience (`aud`), expiration (`exp`), subject (`sub`), and claims tied to the ServiceAccount/Pod.

Example subject:

~~~text
sub = system:serviceaccount:team-dev:orders
~~~

The value above binds the `orders` identity to namespace `team-dev`. The same ServiceAccount name `orders` in `team-prod` produces a **different** subject:

~~~text
sub = system:serviceaccount:team-prod:orders
~~~

When a workload logs in with **Kubernetes auth**:

1. The workload supplies the ServiceAccount JWT along with the Vault role name it wants to log in to.
2. Vault calls the Kubernetes **TokenReview API** using the auth method configuration and a valid reviewer credential.
3. Kubernetes validates the token and returns the ServiceAccount identity and authentication status; Vault matches them against role constraints such as `bound_service_account_names`, `bound_service_account_namespaces`, and `audience`.
4. If valid, Vault issues a **Vault token** carrying the policies configured on the role.
5. Every subsequent secret read uses the Vault token and must still pass Vault ACL checks.

Never trust a namespace name self-reported by the client in the login body. Namespace and ServiceAccount must be derived from the **verified JWT**, never from untrusted parameters.

**Audience is a trust boundary.** A token issued to call the Kubernetes API may carry a different audience from a token dedicated to Vault. Configure the Vault role to require `audience=vault` and issue JWTs with the matching audience; simultaneously ensure TokenReview and Vault configuration match your active Kubernetes/Vault versions.

## 4. Preparing Kubernetes Identities for the Three Cases

In a lab cluster, create the two namespaces and corresponding ServiceAccounts. Example manifest:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-dev
---
apiVersion: v1
kind: Namespace
metadata:
  name: team-prod
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders
  namespace: team-dev
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: payments
  namespace: team-dev
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders
  namespace: team-prod
~~~

Apply the manifest in a test environment approved by cluster administrators, then verify:

~~~bash
kubectl -n team-dev get sa orders payments
kubectl -n team-prod get sa orders
~~~

For a Vault server using Kubernetes auth to call TokenReview, a reviewer with appropriate Kubernetes permissions must be configured. One option is binding ClusterRole `system:auth-delegator` to a dedicated reviewer ServiceAccount:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: vault-reviewer-tokenreview
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: system:auth-delegator
subjects:
  - kind: ServiceAccount
    name: vault-reviewer
    namespace: vault-system
~~~

This binding example assumes ServiceAccount `vault-reviewer` has been created in namespace `vault-system`. With Vault running **inside Kubernetes**, the Vault Pod's own token can be used if its ServiceAccount has TokenReview permissions; with Vault running outside the cluster, manage reviewer credentials and token lifecycles appropriately. Never reuse an Orders workload token as a substitute reviewer credential without explicit design and authorization.

Verify reviewer permission without confusing it with Vault secret read permissions:

~~~bash
kubectl auth can-i create tokenreviews \
  --as=system:serviceaccount:vault-system:vault-reviewer
~~~

The expected output is `yes` when the reviewer has proper permissions. The `--as` check depends on the caller having impersonation permissions; callers without that permission will receive a Kubernetes RBAC error.

## 5. Configuring Namespace-Separated Vault Auth Roles and Policies

The configuration commands below run using a **lab Vault admin identity**, not an application token.

### 5.1. Read-Only Policies for Exact Dev/Prod Secrets

Policy for Orders Dev:

~~~hcl
# orders-dev-read.hcl
path "secret/data/team-dev/orders/config" {
  capabilities = ["read"]
}
~~~

Policy for Orders Prod:

~~~hcl
# orders-prod-read.hcl
path "secret/data/team-prod/orders/config" {
  capabilities = ["read"]
}
~~~

Load both policies after saving the corresponding HCL contents:

~~~bash
vault policy write orders-dev-read orders-dev-read.hcl
vault policy write orders-prod-read orders-prod-read.hcl
~~~

Each policy grants `read` on **one** path only. Never use `secret/*` or `secret/data/*` for a workload that only needs to read its own config.

You can populate two dummy keys before testing:

~~~bash
vault kv put -mount=secret team-dev/orders/config username=orders-dev-lab
vault kv put -mount=secret team-prod/orders/config username=orders-prod-lab
~~~

All values above are lab data. Never put production secrets or Vault root tokens into examples, test files, or CI logs.

### 5.2. Enable and Configure Kubernetes Auth

If there is not yet an auth method at `kubernetes/`:

~~~bash
vault auth enable -path=kubernetes kubernetes
~~~

Vault Kubernetes auth must be configured with connectivity to the API server, the proper CA, and a reviewer credential (or configured to use the Vault Pod's local token/CA). Example when configuration inputs are supplied securely:

~~~bash
vault write auth/kubernetes/config \
  kubernetes_host="$K8S_API_URL" \
  kubernetes_ca_cert=@"$K8S_CA_CERT_FILE" \
  token_reviewer_jwt="$REVIEWER_JWT"
~~~

`K8S_API_URL`, `K8S_CA_CERT_FILE`, and `REVIEWER_JWT` are separately prepared environment values, **not** literals to copy and run verbatim. A reviewer JWT can expire, so production setups must have a credential issuance/rotation strategy or use a local service account token mechanism suited to the deployment environment. If the auth mount already exists, inspect the current configuration before changing it.

### 5.3. Bind Roles by ServiceAccount, Namespace, and Audience

~~~bash
vault write auth/kubernetes/role/orders-dev \
  bound_service_account_names=orders \
  bound_service_account_namespaces=team-dev \
  audience=vault \
  token_policies=orders-dev-read \
  token_ttl=15m

vault write auth/kubernetes/role/orders-prod \
  bound_service_account_names=orders \
  bound_service_account_namespaces=team-prod \
  audience=vault \
  token_policies=orders-prod-read \
  token_ttl=15m

vault read auth/kubernetes/role/orders-dev
vault read auth/kubernetes/role/orders-prod
~~~

Role `orders-dev` accepts only ServiceAccount `orders` in `team-dev`; role `orders-prod` accepts `orders` in `team-prod`. Because the role name in a login request is chosen by the client, **a role name alone cannot grant permissions**: Vault still verifies the JWT and that role's constraints.

Three fields to verify after configuration are `bound_service_account_names`, `bound_service_account_namespaces`, and `token_policies`. Avoid wildcards such as `bound_service_account_namespaces="*"` without a specific requirement and tests proving permissions are genuinely restricted elsewhere.

**Distinction:** Kubernetes namespace `team-dev` and a Vault Enterprise namespace (if enabled) are two independent concepts. This lesson tests only the **Kubernetes ServiceAccount** namespace; all Vault commands assume execution within the same defined Vault namespace context.

## 6. Running Positive and Negative Login Tests

In a Kubernetes lab supporting TokenRequest, `kubectl create token` creates short-lived JWTs for each ServiceAccount. This command requires Kubernetes `create` permission on `serviceaccounts/token`; it is an **administrator testing tool**, not a permission to grant broadly to workloads.

Generate three tokens with audience `vault`:

~~~bash
set +x  # Do not enable shell tracing when handling JWTs/tokens.

DEV_ORDERS_JWT="$(kubectl -n team-dev create token orders --audience=vault --duration=10m)"
DEV_PAYMENTS_JWT="$(kubectl -n team-dev create token payments --audience=vault --duration=10m)"
PROD_ORDERS_JWT="$(kubectl -n team-prod create token orders --audience=vault --duration=10m)"
~~~

Log in to the Dev role and extract the Vault token from the returned JSON. This example uses `jq`:

~~~bash
DEV_RESPONSE="$(vault write -format=json auth/kubernetes/login \
  role=orders-dev jwt="$DEV_ORDERS_JWT")"

DEV_VAULT_TOKEN="$(printf '%s' "$DEV_RESPONSE" | jq -er '.auth.client_token')"
~~~

Keep JWTs and Vault tokens only in temporary shell variables; never `echo` raw tokens or write them to CI artifacts. After a successful login, verify **actual Vault ACLs**:

~~~bash
# Allowed: read the Dev key.
VAULT_TOKEN="$DEV_VAULT_TOKEN" \
  vault kv get -mount=secret team-dev/orders/config

# Must be denied: Dev role lacks permission for the Prod key.
VAULT_TOKEN="$DEV_VAULT_TOKEN" \
  vault kv get -mount=secret team-prod/orders/config
~~~

The second command must fail due to lacking the `read` capability. Do not treat every failure as proof of correct ACLs: distinguish `403 permission denied` from network errors, Vault unavailability, missing keys, or misconfigured mounts.

### Mandatory Test Matrix

| JWT issued to | Login role | Expected login | Expected secret access |
| --- | --- | --- | --- |
| `team-dev / orders` | `orders-dev` | **PASS** | Reading `team-dev/orders/config` PASSES. |
| `team-dev / payments` | `orders-dev` | **DENY** | No Vault token issued for this role. |
| `team-prod / orders` | `orders-dev` | **DENY** | No Vault token issued for the Dev role. |
| `team-dev / orders` | `orders-prod` | **DENY** | No Vault token issued for the Prod role. |
| `team-prod / orders` | `orders-prod` | **PASS** | Reading `team-prod/orders/config` PASSES. |
| `team-dev / orders` | `orders-dev` | **PASS** | Reading `team-prod/orders/config` **DENIED** by ACL. |
| Wrong-audience or expired JWT | Matching role | **DENY** | No valid login session to read secrets. |

The matrix tests **identity binding** first and **resource authorization** after login. If you test only the happy path, an overly broad role accepting too many namespaces can slip through undetected.

### Bash Script with Assertions

The snippet below uses the Vault CLI and `jq` in a pre-configured test environment. It never prints tokens to the screen; on login failures, it logs only PASS/FAIL for each case.

~~~bash
#!/usr/bin/env bash
set -euo pipefail
set +x

login() {
  local ns="$1" sa="$2" role="$3"
  local jwt
  jwt="$(kubectl -n "$ns" create token "$sa" --audience=vault --duration=10m)"
  vault write -format=json auth/kubernetes/login role="$role" jwt="$jwt"
}

expect_login_denied() {
  local ns="$1" sa="$2" role="$3"
  if login "$ns" "$sa" "$role" >/dev/null 2>&1; then
    echo "FAIL: $ns/$sa was allowed into role $role"
    return 1
  fi
  echo "PASS: $ns/$sa was denied role $role"
}

# Log in legitimately and require a valid token.
dev_login="$(login team-dev orders orders-dev)"
dev_token="$(printf '%s' "$dev_login" | jq -er '.auth.client_token')"
echo "PASS: team-dev/orders logged into orders-dev"

expect_login_denied team-dev payments orders-dev
expect_login_denied team-prod orders orders-dev
expect_login_denied team-dev orders orders-prod

prod_login="$(login team-prod orders orders-prod)"
prod_token="$(printf '%s' "$prod_login" | jq -er '.auth.client_token')"
echo "PASS: team-prod/orders logged into orders-prod"

if VAULT_TOKEN="$dev_token" vault kv get -mount=secret \
    team-dev/orders/config >/dev/null 2>&1; then
  echo "PASS: Dev read Dev secret"
else
  echo "FAIL: Dev could not read Dev secret"
  exit 1
fi

if VAULT_TOKEN="$dev_token" vault kv get -mount=secret \
    team-prod/orders/config >/dev/null 2>&1; then
  echo "FAIL: Dev read Prod secret"
  exit 1
else
  echo "PASS: Dev was denied Prod secret (check audit logs to confirm 403)"
fi

if VAULT_TOKEN="$prod_token" vault kv get -mount=secret \
    team-prod/orders/config >/dev/null 2>&1; then
  echo "PASS: Prod read Prod secret"
else
  echo "FAIL: Prod could not read Prod secret"
  exit 1
fi
~~~

The script checks exit codes and permission boundaries; for denied access cases, **inspect the HTTP response or Vault audit log** to verify it is an ACL `403`, rather than mistaking connectivity/DNS failures for a passing security test.

## 7. Delivering a Right-Audience JWT into a Real Pod

Inside a Pod, the kubelet can provide a short-lived token as a **projected ServiceAccount token**. This is the proper way to establish workload identity, rather than copying test tokens generated by `kubectl create token` into a Kubernetes Secret or container image.

Example Pod illustrating identity configuration only:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-vault-check
  namespace: team-dev
spec:
  serviceAccountName: orders
  automountServiceAccountToken: false
  containers:
    - name: client
      image: curlimages/curl:8.10.1
      command: ["sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: vault-jwt
          mountPath: /var/run/secrets/vault
          readOnly: true
  volumes:
    - name: vault-jwt
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: vault
              expirationSeconds: 600
~~~

The Pod receives a token at `/var/run/secrets/vault/token` dedicated to audience `vault`. The kubelet handles issuing and rotating the projected token per Kubernetes mechanics. When deploying the Java application, configure Spring Vault's **Kubernetes authentication** to read the token from this path, log in with role `orders-dev`, and use the resulting Vault session so `VaultTemplate` accesses KV v2.

Do not assume the default ServiceAccount token at `/var/run/secrets/kubernetes.io/serviceaccount/token` always has an audience compatible with Vault. In the manifest above, `automountServiceAccountToken: false` disables the default token mount, while the explicitly declared projected volume still supplies the token for Vault.

### Separating Authentication Config from Secret-Reading Code

Once `VaultTemplate` is configured with a `SessionManager` authenticating via Kubernetes auth, the business service only needs to read the key:

~~~java
import java.util.Map;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.Versioned;

@Service
public class OrdersConfigurationReader {

    private final VaultTemplate vaultTemplate;

    public OrdersConfigurationReader(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public String readUsername() {
        Versioned<Map<String, Object>> secret =
            vaultTemplate.opsForVersionedKeyValue("secret")
                         .get("team-dev/orders/config");

        if (secret == null || secret.getData() == null) {
            throw new IllegalStateException("Orders configuration unavailable");
        }

        Object username = secret.getData().get("username");
        if (!(username instanceof String)) {
            throw new IllegalStateException("Invalid Orders configuration");
        }
        return (String) username;
    }
}
~~~

The relative path `team-dev/orders/config` is handled by Spring Vault's **versioned KV operations**; do not write `secret/data/...` into the `get` call when you have already passed mount `secret`.

Test this Spring service at two layers: unit tests verify behavior when keys are missing or have wrong types; integration tests run under a real Kubernetes identity to confirm Vault returns `403` when the role is valid yet the path is outside policy. Mocking `VaultTemplate` cannot prove Kubernetes TokenReview namespace bindings.

## 8. Same Workload JWT, but What Changes with Vault JWT Auth?

Vault supports both **Kubernetes auth** and **JWT auth**. Both can accept a Kubernetes ServiceAccount JWT, yet they **verify differently**:

| Criterion | Kubernetes auth | JWT auth |
| --- | --- | --- |
| Login endpoint | `auth/kubernetes/login` | `auth/jwt/login` if JWT auth is mounted at `jwt/`. |
| Identity check | Kubernetes TokenReview and Vault role constraints. | Verifies JWT signature using configured issuer/JWKS/OIDC discovery or public keys, then checks claims. |
| Namespace/SA | `bound_service_account_names`, `bound_service_account_namespaces`. | Subject/claim bindings, e.g., `bound_subject` or `bound_claims`. |
| Audience | `audience` in Kubernetes auth role. | `bound_audiences` in JWT auth role. |
| When ServiceAccount/Pod changes | TokenReview can reflect Kubernetes' current recognition of the token at login time. | JWT auth relies primarily on signature, issuer, audience, timestamps, and claims; instant revocation of an already-issued JWT is not guaranteed solely by signature checks. |

For example, once a JWT auth mount is configured to trust Kubernetes' exact issuer/keys and required verification settings, a JWT role can bind the full subject:

~~~bash
# Run only when auth/jwt is already configured to verify issuer/signature.
vault write auth/jwt/role/orders-dev \
  role_type=jwt \
  user_claim=sub \
  bound_subject="system:serviceaccount:team-dev:orders" \
  bound_audiences=vault \
  token_policies=orders-dev-read
~~~

With JWT auth, the workload logs in at `auth/jwt/login` with the same `role` and `jwt` shape, yet the JWT plugin **does not call Kubernetes TokenReview the way Kubernetes auth does**. Therefore, verify signature, issuer, audience, subject, and lifetime settings before trusting claims. Do not equate the two auth methods by role name: an identical role name across two mounts represents **two independent configurations**.

With both methods, the Vault token issued after login carries only permissions from its **Vault ACL policy**. The test matrix in section 6 still needs to run, using the login endpoint and verification criteria appropriate to each auth method.

## 9. Permission Errors, Auth Errors, and Monitoring Traces

Not every failure comes from namespace or role bindings. Distinguishing causes prevents misguided policy edits:

| Symptom | Possible cause | Next check |
| --- | --- | --- |
| `auth/kubernetes/login` fails even with right SA | Reviewer cannot call TokenReview, wrong API CA/URL, expired JWT, or audience mismatch. | Vault auth config, `tokenreviews` permissions, issuer/audience, token TTL, and API connectivity. |
| `team-dev/payments` can log in to `orders-dev` | Role may bind SA names too broadly or config differs from expected. | Re-read `bound_service_account_names`, namespace, audience, policy, and exact auth mount. |
| `team-prod/orders` can enter the Dev role | Role allows overly broad namespaces or wrong auth role hit. | Check `bound_service_account_namespaces` and the called mount path. |
| Login PASSES, yet `vault kv get` returns `403` | Vault token lacks `read` on the KV v2 API path. | Compare `secret/data/...`, `token_policies`, and actual capabilities. |
| Login PASSES, yet KV returns `404` | Key/path does not exist, secret version was deleted, or caller hit the wrong mount. | Check KV v2 path and data state with an authorized identity. |
| Part of the test suite fails after some time | Kubernetes JWT or Vault token expired, clock skew, or wrong audience. | Check `exp`, host clocks, rotation behavior, and TTL policies. |
| Old workload still reads after tightening role bindings | Previously issued Vault tokens may remain valid for their TTL. | Consider revoking issued tokens, checking token lifetimes, and applying matching policy changes. |

With appropriate permissions and environment, inspect actual capabilities from the **workload's Vault token**:

~~~bash
VAULT_TOKEN="$DEV_VAULT_TOKEN" vault token capabilities \
  secret/data/team-dev/orders/config

VAULT_TOKEN="$DEV_VAULT_TOKEN" vault token capabilities \
  secret/data/team-prod/orders/config
~~~

The expected output is `read` for the Dev key and `deny` for the Prod key, assuming actual policies match the lab design. Capability checks supplement real read tests, without replacing actual data-access requests.

In integration environments, enable a **Vault audit device** through proper governance to observe auth mount, role, entity, policy, and request path. Correlate the login request ID/trace with subsequent secret reads, separating `403` at **login** from `403` at the **KV API**. Never log JWTs, Vault tokens, reviewer JWTs, or secret values; audit logs themselves must also be protected as sensitive security data.

Monitor login rejection rates by role/namespace, TokenReview failures, KV `403`s, token expirations, and auth latency. A sudden error spike right after rotating reviewer credentials or audience usually points to a shared configuration fault rather than all workloads violating ACLs simultaneously.

## 10. Abuse Cases to Simulate

Beyond the happy path, authorization tests should challenge trust-boundary assumptions:

1. **Identical ServiceAccount names across namespaces:** create `orders` in both Dev and Prod, then verify the Dev role rejects the Prod JWT. This test catches missing namespace constraints.
2. **Different ServiceAccount in the same namespace:** `payments` in `team-dev` must not impersonate `orders` by requesting role `orders-dev`.
3. **Right role, wrong secret:** a valid Dev JWT must still be denied on the Prod KV path by ACLs.
4. **Wrong audience:** generate a JWT for another audience (such as `kubernetes.default.svc` if cluster configuration permits) and try a role requiring `vault`; it must be rejected.
5. **Expired token:** use a short test TTL, wait until the JWT expires, or use an already-expired JWT; new logins must fail. Since this test waits on time, place it in a dedicated integration suite.
6. **Modifying the role after issuing a Vault token:** tighten role conditions in the lab, retry login, and inspect handling of already-issued Vault tokens. **Changing login conditions does not automatically revoke all older Vault tokens**; design TTLs and token revocation appropriately.
7. **Principals able to create Pods in a namespace:** if a principal can create a Pod running under ServiceAccount `orders` in `team-dev`, that principal may have a path to obtain the corresponding workload identity depending on admission and actual permissions. Protecting Pod creation, ServiceAccount usage, and TokenRequest is also part of access control.

In case 7, inspecting the Vault role alone is not enough to conclude one tenant cannot obtain another workload's JWT. You must also audit Kubernetes RBAC, admission policies, Pod creation rights, `serviceaccounts/token` permissions, and automount/projected token settings. Relying on namespaces as boundaries requires real Kubernetes cluster protections underneath.

### Integration Testing Strategy

To validate end-to-end, use a dedicated integration-test Kubernetes cluster (such as an ephemeral cluster), a test Vault connected to the Kubernetes API, a reviewer with TokenReview permissions, and the two namespaces and ServiceAccounts above. Test the real chain: **issue JWT → log in to Vault → obtain Vault token → call KV v2 → assert results**.

Testcontainers running Vault alone is insufficient to test Kubernetes identity bindings without a real TokenReview API. Use mocks appropriately for Java service unit tests, while namespace/role tests require an integration suite verifying real workload identity.

### Pre-PASS Checklist

- [ ] Vault Kubernetes auth has a valid reviewer, trusted CA/API connectivity, and checks audience as designed.
- [ ] Roles restrict exact ServiceAccount, namespace, and policy; no unintended wildcards.
- [ ] Dev and Prod roles grant distinct policies per **KV v2 API path**.
- [ ] Test suite includes login PASS, login DENY, and login PASS with KV read DENY.
- [ ] Denied KV reads are confirmed as authorization errors, not network errors or missing keys.
- [ ] Results record role, namespace, ServiceAccount, error type, and required request IDs without exposing tokens/secrets.
- [ ] JWT lifetime, Vault token lifetime, rotation, and revocation are tested across the workload lifecycle.
- [ ] Kubernetes permissions to create Pods and ServiceAccount tokens are audited alongside Vault roles.

## 11. Self-Check Questions

1. Why is setting only `token_policies=orders-dev-read` on a role without restricting ServiceAccount and namespace still a dangerous configuration?
2. Why does a successful login to `orders-dev` **not** prove the workload can read `secret/data/team-prod/orders/config`?
3. Two ServiceAccounts share the name `orders` in two different namespaces. What additional attribute must the Vault role bind to separate them?
4. When a login request fails, how do you distinguish a reviewer lacking TokenReview permissions from a JWT with the wrong audience?
5. How do Kubernetes auth and JWT auth differ in verifying ServiceAccount tokens? Why must JWT auth verify signature and issuer independently of bound claims?
6. Why does tightening an auth role binding not necessarily invalidate previously issued Vault tokens immediately? How should TTL/revocation be designed?
7. Why are `kubectl auth can-i` tests for Kubernetes RBAC and `vault token capabilities` tests for Vault ACLs both necessary yet non-interchangeable?

## Official References

- [HashiCorp Vault — Kubernetes auth method](https://developer.hashicorp.com/vault/docs/auth/kubernetes).
- [HashiCorp Vault — JWT/OIDC auth method](https://developer.hashicorp.com/vault/docs/auth/jwt).
- [HashiCorp Vault — KV secrets engine v2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2).
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).
- [Kubernetes — Projected volumes and ServiceAccount tokens](https://kubernetes.io/docs/concepts/storage/projected-volumes/).

The core takeaway when testing workload permissions is verifying that **identity is authenticated by Kubernetes, Vault roles bind the exact namespace/ServiceAccount, and Vault policies permit access only to required secrets**. All three layers must be tested with both positive and negative cases.
