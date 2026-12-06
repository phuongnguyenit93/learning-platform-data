# Auth Method Mount Path and Target Role

In **Spring Vault**, Java applications commonly call `VaultTemplate` to read KV secrets, encrypt via Transit, or request PKI certificates. Before calling these APIs, the application must authenticate to HashiCorp Vault and receive a **Vault token**. Two parameters that are very easy to confuse during login setup are the **auth method mount path** and the **role used at that mount**.

For example, the `orders-api` service on Kubernetes logs in using role `orders-api` at mount `auth/k8s-prod`. If Java sends a valid JWT to `auth/kubernetes/login`, or calls the right mount while specifying role `orders-staging`, login can still fail. Changing the mount path does not mean changing the auth method type; changing the role can alter which principals are accepted and which policies are granted.

This lesson belongs to the **Authentication Foundations** chapter. The focus is on understanding **mount path -> login endpoint -> auth role -> Vault token/policy**, and configuring them consistently across the Vault server, Spring Vault/Spring Cloud Vault, and the workload. These concepts apply to Kubernetes, AppRole, JWT, and other role-based auth methods.

## 1. Distinguishing Four Core Concepts

| Concept | Question answered | Example |
|---|---|---|
| **Auth method type** | Which mechanism does Vault use to verify proof? | `kubernetes`, `approle`, `jwt`, `aws`, `cert` |
| **Auth mount path** | At what path is that auth method instance mounted in Vault? | `k8s-prod`, corresponding to API prefix `auth/k8s-prod` |
| **Auth role** | Which workload proofs are accepted, and what policies/TTL does the token get? | `orders-api` restricted to the exact ServiceAccount and namespace |
| **Vault policy** | Which APIs may the issued token call? | `read` capability at `kv/data/orders-api/database` |

Add two related components with different roles:

- **Login endpoint** is the specific URL of the auth method where the application sends login requests, such as `POST /v1/auth/k8s-prod/login`.
- **Secrets engine mount** is where post-login APIs operate, such as `kv` (KV v2), `transit`, or `pki`. A secrets engine mount is **not** an authentication mount.

A brief diagram:

```mermaid
flowchart LR
    W[Workload identity: Kubernetes JWT] --> C[Spring Vault ClientAuthentication]
    C --> M[Auth mount: k8s-prod]
    M --> R[Role: orders-api]
    R --> T[Vault token + TTL + policies]
    T --> S[SessionManager]
    S --> V[VaultTemplate]
    V --> E[Secrets engine: kv / transit / pki]
```

A **role name** like `orders-api` is not globally unique: the same Vault namespace can have a role named `orders-api` under two different auth mounts. Those two roles and their permissions remain independent.

### How to Read the API Paths

For Kubernetes auth mounted at path `k8s-prod`:

```text
/v1/auth/k8s-prod/login
│   │    │        └─ login endpoint defined by the auth method
│   │    └────────── mount path of the Kubernetes auth instance
│   └─────────────── API prefix for authentication backends
└─────────────────── Vault HTTP API prefix

auth/k8s-prod/role/orders-api
│    │        │    └── role name
│    │        └─────── Kubernetes auth role management API
│    └──────────────── mount path
└───────────────────── auth mount prefix
```

The leading `/v1` is the HTTP API prefix and is **not** placed in Spring Cloud Vault's `kubernetes-path` property. Similarly, `kubernetes-path` typically takes `k8s-prod`, not `auth/k8s-prod/login`.

## 2. Auth Method Type and Mount Path Are Not the Same Thing

Vault can enable the same **auth method type** multiple times at different mount paths. Each enable operation creates a separate mount with its own configuration and roles inside that namespace.

For example, an administrator separates staging/dev and production environments within the same Vault namespace:

```bash
# Illustrative admin operation; run by someone with auth mount management privileges.
vault auth enable -path=k8s-dev kubernetes
vault auth enable -path=k8s-prod kubernetes

# List enabled mounts and their actual types.
vault auth list -detailed
```

The expected output table can be interpreted as follows (not exact output from a specific Vault server):

| Auth mount | Type | Intended role |
|---|---|---|
| `auth/k8s-dev/` | `kubernetes` | Authenticates Pods from dev clusters/workloads |
| `auth/k8s-prod/` | `kubernetes` | Authenticates production Pods |
| `auth/approle-jobs/` | `approle` | Authenticates batch jobs provisioned with RoleID/SecretID |

In this example:

- **`k8s-prod` is a mount name chosen by the administrator**, not an auth method type.
- **`kubernetes` is the backend type**, not a mandatory default path. Many guides mount the Kubernetes type at `kubernetes` by default, yet operators can choose another name.
- The `-path=k8s-prod` flag in the enable command specifies the path **relative under `auth/`**.
- The value `k8s-prod` is meaningful only when that mount actually exists in the target Vault namespace.

Enabling the mount **does not finish login configuration**. Kubernetes auth still requires configuring connectivity and Kubernetes API/token verification per version, Vault roles, and binding constraints. JWT auth requires issuer/keys/JWKS and roles; AppRole requires role config and a SecretID delivery channel.

### Can the Mount Path Be Changed Later?

Vault provides administrative remount/move mechanisms depending on version and permissions. Even so, a mount path is an **addressing contract** among servers, applications, Agents, CLIs, and automation. Changing a path requires auditing client configs, health checks, audit dashboards, runbooks, and path-dependent integrations. Never delete an old mount just to "rename" it: doing so can destroy auth configs, bindings, and associated state.

Vault also exposes a **mount accessor** (visible in mount-listing APIs): this is an internal identifier for the mount used by Vault Identity in certain alias mappings. **A mount accessor is neither a mount path nor a Vault token.** Never put an accessor into `kubernetes-path` or `jwt-path`.

## 3. Where Are Roles Stored and What Do They Govern?

An auth role defines **acceptance conditions for initial identity** and **attributes of issued tokens**. The details depend on the auth method:

| Auth method | How the role identifies workloads | Typical role config path | Typical login payload |
|---|---|---|---|
| Kubernetes | ServiceAccount, namespace, audience | `auth/<mount>/role/<name>` | `role` + `jwt` |
| JWT | Bound claims, subject, audience, issuer per config | `auth/<mount>/role/<name>` | `role` + `jwt` |
| AppRole | RoleID and SecretID per role | `auth/<mount>/role/<name>` | `role_id` + `secret_id` |
| AWS IAM | IAM principal/account/ARN and bound constraints | `auth/<mount>/role/<name>` | SigV4 proof, plus role when protocol requires |
| Cert auth | Certificate/CA and mapping constraints | Mount's cert role/certificate config API | TLS client certificate; role specification varies by setup |
| Token auth | Pre-issued token | No role-based login flow like the methods above | Sends Vault token directly to authenticated APIs |

Placeholders `<mount>` and `<name>` are substitutions, not literal strings sent to Vault.

**A role is more than just a name.** Two identically named roles on two mounts can admit different workloads and grant different policies. A weakly configured role (for example accepting every namespace) remains weak even if the mount is named `k8s-prod`. Conversely, a mount named `kubernetes` can be completely secure when identity sources, bindings, TLS, roles, and policies are properly designed.

**Roles and policies are separate:** an auth role only attaches policies to issued tokens, while policies determine which endpoints are permitted. A role might grant a narrow policy, yet the initial credential must still pass authentication; a good policy cannot fix broken login settings.

## 4. Complete Example: Kubernetes Auth at a Custom Mount

Suppose the Java service `orders-api` runs in Kubernetes namespace `production` under a ServiceAccount of the same name. Vault uses auth method type `kubernetes` mounted at **`k8s-prod`**. The application needs to read only the KV v2 key `orders-api/database` from secrets engine `kv`.

### Step 1: Administrator Enables the Mount and Configures Verification

```bash
# Example run once when creating the mount, with appropriate admin privileges.
vault auth enable -path=k8s-prod kubernetes

# Verify the mount exists; do not create a second mount if one already exists.
vault auth list
```

Next, Kubernetes auth must be configured—such as Kubernetes API host, CA, and how Vault performs TokenReview/reviewer authentication appropriate to the cluster, version, and deployment model. Because those values cannot be deduced from the mount name alone, this lesson assumes **Kubernetes token verification has already been completed by an administrator**. Never copy a long-lived reviewer JWT into Git files or runbooks.

### Step 2: Create a Policy for the Target API

```hcl
# KV v2 mount is "kv", logical key is "orders-api/database".
# The path below is the actual API path evaluated by the policy.
path "kv/data/orders-api/database" {
  capabilities = ["read"]
}
```

For example, this policy may be named `orders-prod-read` and written to Vault by an administrator via the organization's policy deployment workflow. The policy does **not** grant permission to list all of `kv/metadata/`, read other keys, or call Transit/PKI.

### Step 3: Create the Auth Role in the **Exact Mount**

```bash
vault write auth/k8s-prod/role/orders-api \
  bound_service_account_names=orders-api \
  bound_service_account_namespaces=production \
  audience=vault \
  policies=orders-prod-read \
  ttl=15m

# Read back the role configuration for verification.
vault read auth/k8s-prod/role/orders-api
```

Two values share the name `orders-api`, yet they are not the same entity: the **ServiceAccount** is managed by Kubernetes and the **Vault role** is managed by the Vault auth method. Deployers can use different names (such as ServiceAccount `orders-workload` and Vault role `orders-production`) as long as bindings match accurately.

Here, `audience=vault` must match the audience of the JWT used by the Pod. If the Pod receives a token with a different audience, having the right role name still will not allow login to succeed.

### Step 4: Deliver Identity Proof to the Pod

The YAML snippet below is an **excerpt inside PodSpec/Deployment Pod template**, not a complete Deployment manifest:

```yaml
spec:
  serviceAccountName: orders-api
  automountServiceAccountToken: false
  volumes:
    - name: vault-jwt
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: vault
              expirationSeconds: 600
  containers:
    - name: orders-api
      image: registry.example.invalid/orders-api:1.0
      volumeMounts:
        - name: vault-jwt
          mountPath: /var/run/secrets/vault-identity
          readOnly: true
```

The file `/var/run/secrets/vault-identity/token` contains a **Kubernetes ServiceAccount JWT**, **not** a Vault token. This data is a sensitive credential; the platform must protect file permissions and rotate the token over time. The Pod must genuinely run under ServiceAccount `orders-api` in namespace `production`.

### Step 5: Send the Login Request to the Right Address

```http
POST /v1/auth/k8s-prod/login
Content-Type: application/json

{
  "role": "orders-api",
  "jwt": "<projected ServiceAccount JWT, do not log>"
}
```

Vault uses **mount path `k8s-prod` to select the auth method instance**, and uses the **`role` field in the body** to look up role `orders-api` within that mount. Vault verifies the JWT and role bindings before issuing a token.

Abbreviated example response with credentials redacted:

```json
{
  "auth": {
    "client_token": "REDACTED",
    "policies": ["default", "orders-prod-read"],
    "lease_duration": 900,
    "renewable": true
  }
}
```

Actual token state, renewable flag, TTL, and policy list depend on Vault configuration. Never assume every token receives the `default` policy or is renewable; the JSON here is illustrative only.

### Step 6: Application Uses the Token to Call the Secrets Engine

After login, the Spring Vault session manager supplies the Vault token to API requests; when reading KV v2, the path is completely separate from the login path:

```text
Login:       POST /v1/auth/k8s-prod/login
Read secret: GET /v1/kv/data/orders-api/database
                 ^ secrets engine mount "kv", not the auth mount

Vault checks:
  login:  role + JWT + verification conditions
  KV:     Vault token + read policy on kv/data/orders-api/database
```

If login succeeds while KV returns `403`, check the KV policy and API path rather than assuming `kubernetes-path` is wrong.

## 5. Mapping Mount and Role into Spring Cloud Vault

For a Spring Boot application with a compatible **Spring Cloud Vault** dependency, the configuration for the Kubernetes example is:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      authentication: KUBERNETES
      kubernetes:
        kubernetes-path: k8s-prod
        role: orders-api
        service-account-token-file: /var/run/secrets/vault-identity/token
```

The settings correspond one-to-one with Vault and Kubernetes:

| Spring Cloud Vault property | Value | Server/platform side that must match |
|---|---|---|
| `spring.cloud.vault.uri` | `https://vault.internal.example:8200` | Real Vault endpoint and TLS certificate/truststore |
| `authentication` | `KUBERNETES` | Vault auth method **type** `kubernetes` |
| `kubernetes.kubernetes-path` | `k8s-prod` | Instance mount `auth/k8s-prod` |
| `kubernetes.role` | `orders-api` | Role `auth/k8s-prod/role/orders-api` |
| `kubernetes.service-account-token-file` | JWT path inside the Pod | Projected token with matching ServiceAccount/namespace/audience |

**Common mistakes:**

```yaml
# Examples that are INCORRECT for the mount in this scenario:
kubernetes:
  kubernetes-path: kubernetes          # actual mount is k8s-prod
  role: orders-staging                 # different or nonexistent role

# Also do NOT include "auth/" or "/login" in the path value:
# kubernetes-path: auth/k8s-prod/login
```

Spring Cloud Vault constructs the auth call path according to its implementation. The `kubernetes-path` value denotes the **mount**, not a full HTTP URL. When Vault is mounted at the default path `kubernetes`, you can rely on the property's default value; when using a custom mount, declare it explicitly to avoid logging into the wrong mount.

Example business code:

```java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

public final class OrdersSecretReader {
    private final VaultOperations vault;

    public OrdersSecretReader(VaultOperations vault) {
        this.vault = vault;
    }

    public VaultResponse readDbSecret() {
        // This is the KV v2 API path; it does not use the auth mount path.
        return vault.read("kv/data/orders-api/database");
    }
}
```

The Java snippet only illustrates a `VaultOperations` call after authentication and session management are configured. It does not mint tokens, verify TLS, or unpack secret contents; those concerns must be configured and verified at the integration layer. Merely adding `spring.cloud.vault.*` properties to an application using **plain Spring Vault** without Spring Cloud Vault will not make them take effect automatically.

### When Configuring Plain Spring Vault

At the Spring Vault layer, the `ClientAuthentication` implementation takes **path and role** as auth method options, and `SessionManager` supplies tokens to `VaultTemplate`. Exact classes and builder options vary by version; the mapping principle remains:

```text
auth method = Kubernetes
path        = "k8s-prod"   (mount path)
role        = "orders-api" (auth role)
jwt source  = projected token file
    ↓
ClientAuthentication.login() -> VaultToken / LoginToken
    ↓
SessionManager.getSessionToken()
    ↓
VaultTemplate / VaultOperations
```

If an application writes its own HTTP authentication adapter, use an HTTP client with TLS verification and call **`/v1/auth/k8s-prod/login`**, returning tokens per Spring Vault's contract. Avoid hardcoding a default mount path inside business code if target environments can vary.

## 6. AppRole: Has a Role Name, Yet Does **Not** Send Role Name on Login

AppRole can also have a custom mount, such as `approle-jobs`:

```bash
vault auth enable -path=approle-jobs approle

vault write auth/approle-jobs/role/reconciliation \
  token_policies=job-reconcile-read \
  token_ttl=20m \
  secret_id_ttl=30m \
  secret_id_num_uses=2
```

Three endpoints/paths to understand clearly:

| Path | Role |
|---|---|
| `auth/approle-jobs/role/reconciliation` | Configures the AppRole role named `reconciliation` |
| `auth/approle-jobs/role/reconciliation/role-id` | Endpoint to fetch the RoleID with appropriate permissions |
| `auth/approle-jobs/role/reconciliation/secret-id` | Endpoint to generate a SecretID with appropriate permissions; sensitive output |
| `auth/approle-jobs/login` | Endpoint where the application sends **RoleID + SecretID** |

Illustrative request:

```http
POST /v1/auth/approle-jobs/login
Content-Type: application/json

{
  "role_id": "REDACTED_ROLE_ID",
  "secret_id": "REDACTED_SECRET_ID"
}
```

**There is no `role: "reconciliation"` field in a standard AppRole login request.** Vault looks up the role from **RoleID** and verifies the SecretID. The role name is used in administrative/lookup operations and helps operators understand intent, yet **RoleID is not necessarily equal to the role name**.

By contrast, with Kubernetes/JWT auth, the login request typically includes a **`role` field equal to the role name**. When migrating an application from Kubernetes to AppRole, you cannot just swap `authentication: APPROle` and keep the same payload structure; credentials, mount, role bindings, and lifecycle must all match the AppRole protocol.

Never put real SecretIDs in shell commands recorded in history, logs, URLs, or test reports. Response wrapping, bounded TTL/uses, and targeted SecretID delivery reduce exposure; roles and policies must still enforce least privilege.

## 7. JWT Auth: One Mount Can Host Multiple Roles by Workload Type

Suppose an organization enables JWT auth for CI-issued OIDC JWTs at mount `ci-jwt`:

```bash
vault auth enable -path=ci-jwt jwt
```

Configuring the **issuer, JWKS/public keys**, and JWT verification rules must be completed before login. On the same mount, operators can create separate roles for build/test pipelines and production deployments:

```text
auth/ci-jwt/role/build-readonly
auth/ci-jwt/role/deploy-production

POST /v1/auth/ci-jwt/login
  role = "build-readonly"    -> JWT must match build claims
  role = "deploy-production" -> JWT must match deploy claims
```

Illustrative request:

```http
POST /v1/auth/ci-jwt/login
Content-Type: application/json

{
  "role": "deploy-production",
  "jwt": "<CI OIDC JWT with matching issuer/audience/claims>"
}
```

The Vault role for production deployment must tightly bind `aud`, repository/project, workflow/ref, environment, or whatever claims the CI platform actually emits. The role name `deploy-production` **does not prove** the sender is authorized to deploy; Vault issues a token only if every binding condition passes verification.

With JWT auth, a `default_role` setting (if configured) can take effect when the client omits `role`. For applications requiring clear traceability of the chosen role, configure an **explicit role** so audits and diagnostics avoid ambiguity. Never route a token signed for a different audience into an overly broad role merely because its signature is valid.

## 8. Not Every Auth Method Uses the Same Role Parameters

A common misconception is "every auth mount calls `/login` with a `role` field". That is false.

| Auth method | Common auth address | Important distinction |
|---|---|---|
| **Kubernetes** | `POST auth/<mount>/login` | Body contains `role` (name) and `jwt` |
| **JWT** | `POST auth/<mount>/login` | Body typically contains `role` and `jwt`, depending on default role config |
| **AppRole** | `POST auth/<mount>/login` | Body contains `role_id` and `secret_id`; role name is not a login field |
| **AWS** | `POST auth/<mount>/login` | Payload proves AWS IAM/EC2 depending on auth type; role may be included per protocol |
| **Userpass** | `POST auth/<mount>/login/<username>` | Username sits in the URL; does not follow Kubernetes' role pattern |
| **Cert** | Typically authenticates via mTLS at the mount's login endpoint | Proof is the client certificate/private key; separate role rules |
| **Token** | Does not exchange credentials via another login endpoint | Uses an already-issued Vault token when calling other APIs |

Select the **auth type**, read the login API contract for that exact type, determine the **actual mount path**, and only then assemble the endpoint. Do not build a generic helper that always hits `auth/{mount}/login` and always sends `role`; such a helper breaks on Userpass, AppRole, or methods with different proof formats.

## 9. Do Not Confuse Auth Roles with Secrets Engine Roles

Vault uses the word "role" across **different backends**:

| Role | Example management/usage endpoint | Purpose |
|---|---|---|
| Kubernetes **auth role** | `auth/k8s-prod/role/orders-api` | Defines which Pods can log in and which policies they receive |
| AppRole **auth role** | `auth/approle-jobs/role/reconciliation` | Defines RoleID/SecretID rules and token parameters |
| PKI **issuance role** | `pki/roles/web-server` and `pki/issue/web-server` | Defines certificate issuance rules and the issue API |
| Database secrets engine **role** | `database/roles/orders-readonly` and `database/creds/orders-readonly` | Generates database credentials per engine configuration |
| Vault **policy** | e.g., `orders-prod-read` | Defines capabilities on API endpoints |

An auth role and a PKI role might coincidentally share the name `web-server`, yet they **do not reference each other by name**. To request a certificate at `pki/issue/web-server`, the application must first log in via **any valid auth method** and receive a token whose policy grants access to that PKI endpoint.

Two completely distinct paths:

```hcl
# Workload token is permitted to read the KV v2 secret:
path "kv/data/orders-api/database" {
  capabilities = ["read"]
}

# If the application also needs to issue PKI certificates under a separate role:
path "pki/issue/orders-client" {
  capabilities = ["update"]
}
```

The policy above does not create an auth mount or auth role. Every secrets engine path must be checked against the **actual mount** and API version (such as KV v1 vs. KV v2); not every secrets engine has a `/data/` segment.

## 10. Environment Separation and Vault Enterprise Namespaces

Two layouts are commonly seen:

### Same Namespace, Multiple Auth Mounts

```text
Current Vault namespace
├── auth/k8s-dev/role/orders-api
├── auth/k8s-prod/role/orders-api
├── kv-dev/data/orders-api/database
└── kv-prod/data/orders-api/database
```

Role names may be identical while residing in two separate mounts. Access to `kv-dev` and `kv-prod` is still controlled by the token's policies. Do **not** assume logging into mount `k8s-prod` automatically restricts reads to secrets engine `kv-prod`; role policies must enforce that boundary.

### Separate Vault Namespaces

In Vault Enterprise or environments supporting namespaces:

```text
Namespace: team-a/dev
  auth/kubernetes/role/orders-api
  kv/data/orders-api/database

Namespace: team-a/prod
  auth/kubernetes/role/orders-api
  kv/data/orders-api/database
```

Two paths that look identical are resolved **within two different Vault namespaces**. When configuring the client, specify the Vault namespace (for instance via the `X-Vault-Namespace` header or library namespace configuration), endpoint, and auth mount accurately. A `role` created in `team-a/dev` does not automatically exist in `team-a/prod`.

Record the complete set of identifiers in deployment documentation:

```text
Vault address        = https://vault.internal.example:8200
Vault namespace      = team-a/prod  (if used)
Auth method type     = kubernetes
Auth mount path      = k8s-prod
Auth role            = orders-api
Workload credential  = projected Kubernetes JWT
Secrets mount        = kv
Allowed API path     = kv/data/orders-api/database
```

Do not rely on standalone strings like `orders-api` or `production` to infer the server, namespace, or role binding.

## 11. Wrong Mount, Wrong Role, and Wrong Policy: Three Distinct Scenarios

A token is issued only when reaching **the right auth mount**, presenting **valid proof**, and satisfying **the right role**. Only after that is the **token's policy** evaluated at the target API.

| Symptom | Likely cause | What to check |
|---|---|---|
| Login route missing, e.g. "no handler for route" | Wrong mount path or auth method not enabled | `vault auth list -detailed` and client path |
| Login reaches backend, but role does not exist | Wrong role name in that mount; role only exists on another mount | `vault read auth/<mount>/role/<role>` with proper permissions |
| Role exists, yet login is rejected | JWT has wrong ServiceAccount/namespace/audience; AppRole SecretID wrong/expired; JWT claims mismatch | Role bindings, credential source, and method-specific issuer/TokenReview |
| Login succeeds, yet reading `kv/data/...` returns `403` | Token lacks capability or uses wrong path | Token policies and secrets engine API path |
| Service works initially, then fails after minutes | Vault token TTL expired; renew/re-login failed; bootstrap credential rotation broken | SessionManager, TTL, renewable flag, how new tokens are loaded |
| Same config works in dev but fails in prod | Different namespace, auth mount, role, identity issuer, Vault server, or policy | Compare config fields per environment; never copy tokens |
| TLS handshake fails | Wrong CA/truststore/hostname/route | Fix TLS; never disable certificate verification |

HTTP status codes alone do not uniquely pinpoint the root cause. Depending on the backend and case, Vault may return `400`, `403`, `404`, or other errors. Correlate **the endpoint called**, **the failing stage**, credential-scrubbed error messages, mount/role config, and authorized audit logs.

### Practical Diagnostic Sequence

1. **Verify Vault address and namespace.** An application pointing at the wrong namespace can see "role not found" even though an operator just created the role in another namespace.
2. **List auth mounts with appropriate admin rights.** Run `vault auth list -detailed` to check paths and types. Never enable a duplicate mount just because client login failed.
3. **Inspect the exact role on that mount.** For Kubernetes, compare ServiceAccount name, namespace, audience, and TTL. For JWT, inspect issuer/bound claims. For AppRole, inspect the role and SecretID issuance without exposing SecretIDs.
4. **Inspect the login request.** Confirm the client calls `/v1/auth/<mount>/login` matching the method type with exact payload field names. Log only the path, non-sensitive role, and error code; never print tokens or JWTs.
5. **Separate login from the target API.** Once login succeeds, inspect policies/capabilities on the KV/Transit/PKI API path instead of repeatedly tweaking mount/role.
6. **Check lifecycle.** If failures appear only after some time, verify renew/re-login, token TTL, token type, and whether the initial credential is still valid.

This sequence locates the exact broken boundary without "opening up all permissions" as a temporary workaround.

## 12. Security Considerations When Designing Auth Mounts and Roles

An auth mount path is a **routing address**, not a "security through obscurity" secret. An attacker may know `auth/k8s-prod/login` and still be unable to obtain a Vault token without valid proof and matching role bindings.

A secure design must ensure:

- **Separate roles by workload and environment.** A ServiceAccount shared by untrusted Pods makes it hard for Vault to distinguish individual workloads.
- **Specific identity bindings.** For Kubernetes, bind exact ServiceAccount/namespace/audience; for JWT, check issuer, audience, and claims; for AWS/cloud, bind exact cloud principals; for AppRole, protect SecretIDs.
- **Minimal policies.** Attach only necessary policies to roles; avoid wildcards across secrets mounts and Vault admin rights.
- **Appropriate TTLs.** Keep token TTLs short with a renew/re-login plan; Vault token TTL, workload JWT TTL, and secret lease TTL are separate lifecycles.
- **Clear session management ownership.** Spring Vault `SessionManager` or Vault Agent owns tokens per the chosen architecture; prevent two mechanisms from accidentally revoking or overwriting each other.
- **Verified TLS.** Never let tokens or JWTs traverse connections that skip hostname or CA verification.
- **No credential logging.** Exclude raw Vault tokens, JWTs, SecretIDs, private keys, and login responses from logs, traces, crash reports, and metric labels.
- **Controlled mount changes.** Changing a path or role changes the client contract; update configs, roll out safely, and test negative cases in order.

If an auth method at `k8s-prod` issues a token with policy `orders-prod-read`, that policy—not the mount name—governs access to `kv`, Transit, and PKI. Naming a mount `k8s-prod` **does not automatically restrict** resources to prod; explicit policies and namespace/tenant boundaries are required.

## 13. Integration Testing Mount Paths and Roles

Unit tests can verify that an application constructs the expected mount name and role from configuration, but that is **not enough** to prove Vault accepts the credentials. In an isolated test environment, maintain an integration matrix covering both allowed and rejected cases:

| Case | Setup | Expected result |
|---|---|---|
| **Positive** | Valid Pod JWT, mount `k8s-prod`, role `orders-api` | Login returns token; reading policy-permitted KV path succeeds |
| **Wrong mount path** | Call `auth/kubernetes/login` when only `k8s-prod` is enabled | Login fails; no token issued |
| **Wrong role** | Right mount, nonexistent role | Login is rejected |
| **Wrong namespace/ServiceAccount** | JWT from another workload despite matching role name | Kubernetes auth rejects |
| **Wrong audience** | JWT carries an audience other than `vault` | Auth role rejects during audience check |
| **Wrong CI JWT claims** | Selects deploy role, but JWT comes from a build job lacking required bindings | JWT auth rejects |
| **AppRole missing SecretID** | Sends only RoleID or an expired SecretID | AppRole auth rejects |
| **Valid login, missing policy** | Token from the right role calls `kv/data/other-team/...` | Secrets engine returns authorization error |
| **Token TTL expired** | Runs past TTL without successful renew/re-login | Vault API rejects the old token |
| **Intentional mount/role change** | Changes server path in test environment and updates client | Only the updated configuration works as expected |

During testing, use identities and tokens dedicated to the test environment. Never run tests with a Vault root token to get past `403` errors, as doing so hides policy defects.

### What to Monitor

Observe login success/failure rates by **auth mount and role** (using non-sensitive labels only), HTTP status codes, login latency, renew/re-login counts, secrets engine `403` counts, and TLS errors. Vault audit logs reveal which mount/endpoint rejected a request, though read access to audit logs must be tightly governed. Never include JWTs, Vault tokens, or SecretIDs in telemetry.

## 14. Design Lab: Finding Mismatched Configuration

**Context.** A team deploys `invoices-api` in Kubernetes namespace `finance-prod`. On Vault, the administrator enabled Kubernetes auth at mount `auth/k8s-finance` and created role `invoices-prod` binding ServiceAccount `invoices-api`, namespace `finance-prod`, and audience `vault`. The role grants policy `invoices-read`, allowing reads only on `kv/data/finance/invoices-db`.

The Spring Cloud Vault application is configured as:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      authentication: KUBERNETES
      kubernetes:
        kubernetes-path: kubernetes
        role: invoices-api
        service-account-token-file: /var/run/secrets/vault-identity/token
```

The Pod receives a projected JWT for audience `vault`. Java code calls:

```java
vaultOperations.read("kv/data/finance/invoices-db");
```

**Tasks:**

1. Identify the **two** auth configuration mismatches between Java and Vault.
2. Rewrite the YAML snippet correctly without altering Kubernetes identity or widening role bindings.
3. State the HTTP login URL that Spring Vault needs to call.
4. Explain what can happen if you fix the role name while keeping the wrong mount path.
5. Distinguish a login failure caused by wrong mount/role from a policy failure after obtaining a token.
6. Propose three negative tests to confirm other workloads are not granted access.

### Reference Solution

**Two errors:** `kubernetes-path: kubernetes` does not match the actual mount `k8s-finance`; `role: invoices-api` does not match the actual Vault role `invoices-prod`. Having a ServiceAccount named `invoices-api` does not force the Vault role to share that name.

Corrected configuration:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      authentication: KUBERNETES
      kubernetes:
        kubernetes-path: k8s-finance
        role: invoices-prod
        service-account-token-file: /var/run/secrets/vault-identity/token
```

**Endpoint:** `POST /v1/auth/k8s-finance/login` with body `role: "invoices-prod"` and the mounted JWT. Vault uses the role to check ServiceAccount `invoices-api`, namespace `finance-prod`, and audience `vault`.

**Failure separation:** calling an unmounted `kubernetes` path causes Vault to return a missing-route error; if another mount exists there without role `invoices-prod` or with different constraints, login still fails. Only after login succeeds does policy `invoices-read` determine whether `kv/data/finance/invoices-db` can be read.

**Negative tests:** use a JWT from a different ServiceAccount; use a JWT from a different namespace; use a JWT without audience `vault`. With a valid token, attempt to read `kv/data/finance/other-db` and confirm policy denial.

### Pre-Production Readiness Checklist

- [ ] Vault address and Vault namespace are explicitly identified.
- [ ] Auth method type is correct, and the mount path exists in the target namespace.
- [ ] Role exists **in the exact mount** and binds the exact workload identity.
- [ ] JWT/SecretID/cloud proof source matches the auth method and is still valid.
- [ ] Spring Vault/Spring Cloud Vault receives the mount path without HTTP prefixes/suffixes.
- [ ] Secrets engine mounts and API paths are clearly separated from auth mounts.
- [ ] Token policies are restricted to required resources.
- [ ] Token TTL, re-login/renewal, and session lifecycle ownership are defined.
- [ ] TLS and secret handling have been tested.
- [ ] Positive, wrong-mount, wrong-role, wrong-identity, and wrong-policy tests exist.

## 15. Self-Check Questions

1. What is the difference between auth method **type** `kubernetes` and mount path `k8s-prod`?
2. Why can two roles both named `orders-api` exist under two different auth mounts?
3. What `kubernetes-path` value should Spring Cloud Vault use if the login endpoint is `/v1/auth/k8s-prod/login`?
4. Must a Kubernetes ServiceAccount named `orders-api` always have a Vault role also named `orders-api`?
5. Why does AppRole login send `role_id`/`secret_id` instead of sending the role name?
6. Are auth role `pki-client` and PKI secrets engine role `pki/roles/pki-client` the same object?
7. If login succeeds yet `VaultTemplate.read("kv/data/orders-api/database")` returns `403`, which step should you inspect first?
8. What happens if the Vault Enterprise namespace used by the client does not contain the expected mount/role?
9. Is an auth mount path a sufficient "secret" to protect a login endpoint?
10. When operations moves a mount from `kubernetes` to `k8s-prod`, which places must be checked before rollout?

**Key takeaway:** **Mount path determines which auth method instance the application talks to; role determines which identities can log in and what token attributes they receive; policy determines what the token can do next.** With Spring Vault, verify the entire chain together: `Vault address/namespace -> auth method type -> mount path -> role + proof -> Vault token -> policy -> secrets engine path`. A mismatch at even one link causes access to fail.

## References

- [Spring Vault — Authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html): authentication methods, mount paths, and token lifecycle.
- [Spring Cloud Vault — Authentication](https://docs.spring.io/spring-cloud-vault/reference/authentication.html): Kubernetes/JWT/AppRole configuration and auth backend paths.
- [HashiCorp Vault — Auth Methods](https://developer.hashicorp.com/vault/docs/auth): enabling and managing auth mounts.
- [HashiCorp Vault — Kubernetes Auth](https://developer.hashicorp.com/vault/docs/auth/kubernetes): role configuration, JWT/TokenReview, audience.
- [HashiCorp Vault — JWT/OIDC Auth](https://developer.hashicorp.com/vault/docs/auth/jwt): login roles, issuer, bound claims, and audience.
- [HashiCorp Vault — AppRole Auth](https://developer.hashicorp.com/vault/docs/auth/approle): roles, RoleID, SecretID, and login requests.
- [HashiCorp Vault — Policy Concepts](https://developer.hashicorp.com/vault/docs/concepts/policies): policy paths, capabilities, and permission boundaries.
- [HashiCorp Vault — Namespaces](https://developer.hashicorp.com/vault/docs/enterprise/namespaces): mount and resource scoping per namespace.
