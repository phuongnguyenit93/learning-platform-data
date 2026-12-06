# Choosing an Authentication Method by Runtime Environment

A Java application using **Spring Vault** can read KV secrets via `VaultTemplate`, request Transit encryption, or obtain PKI certificates only after acquiring a **valid Vault token**. Where does that initial token come from? The answer depends on **the environment actually running the workload**, the available identity sources, how login proof is protected, and how the token is maintained throughout the application's lifecycle.

In the **Authentication Foundations** chapter, this lesson focuses on **the decision of choosing an authentication method** for HashiCorp Vault: Kubernetes, cloud identity, JWT/OIDC, AppRole, certificates, pre-issued tokens, and Vault Agent. The goal is to be able to explain *why* a choice fits a given system, *who* verifies the identity, *where* the proof is delivered, and *what conditions* cause Vault to reject a login. After authentication, Vault policies still govern access to KV, Transit, PKI, and other APIs.

## 1. Selection Principle: Leverage Workload Identity Already Attested by the Platform

An `orders-api` service running on Kubernetes should not carry a Vault root token inside its container image. Likewise, an EC2 instance with an IAM identity does not necessarily need a long-lived stored AppRole SecretID if Vault is already configured to verify AWS identity. For a batch job on a host without a trustworthy workload identity, AppRole can make sense **if** the system solves secure SecretID distribution.

Start by asking: **"Which platform can prove this is the right workload without embedding a long-lived secret in source code?"**

```mermaid
flowchart TD
    A[Application needs Vault access] --> B{Is there a trustworthy workload identity?}
    B -->|Kubernetes ServiceAccount| K[Kubernetes auth or suitable JWT auth]
    B -->|AWS / Azure / GCP identity| C[Corresponding cloud auth method]
    B -->|Platform-signed OIDC/JWT| J[JWT auth with issuer, audience, and bound claims]
    B -->|Client cert issued by trusted CA| M[Cert auth via mTLS]
    B -->|Not available| D{Is there a secure credential delivery channel for the workload?}
    D -->|Yes| R[AppRole: distribute SecretID with bounded TTL and uses]
    D -->|No| X[Design an identity source and provisioning flow first]
    K --> V[Vault role & policy]
    C --> V
    J --> V
    M --> V
    R --> V
    V --> T[Short-lived Vault token]
    T --> S[SessionManager / Vault Agent]
    S --> P[VaultTemplate calls KV, Transit, PKI per policy]
```

This diagram is a **decision workflow**, not an absolute ranking. A Kubernetes Pod running on AWS can use either its ServiceAccount identity or a cloud mechanism depending on the architecture; evaluate the **trust boundaries and privileges** of each option rather than picking one solely because the platform name matches.

## 2. Separating Three Layers: Proof, Login, and Access Permissions

| Layer | Question | Example |
|---|---|---|
| **Identity and initial proof** | Who asserts who this workload is? | Kubernetes issues a projected ServiceAccount JWT; cloud provides IAM proof |
| **Vault authentication** | By what rules does Vault verify the proof? | `auth/kubernetes` + role `orders-api`, or `auth/jwt` + bound claims |
| **Vault authorization** | What may the token do after logging in? | Policy `orders-read` allowing `read` at `kv/data/orders-api/database` |

You cannot treat a self-declared `application.name=orders-api` string from the application as trustworthy proof. Vault must verify signatures, certificates, an identity service, or credentials delivered over a controlled channel. Conversely, **a successful login does not grant every permission by default**: a Vault token can be valid and still be denied Transit calls or secrets outside its policy scope.

A typical login response includes `auth.client_token`, `lease_duration`, `renewable`, and associated policies. In Spring Vault, `ClientAuthentication.login()` returns a `VaultToken`; many auth methods return `LoginToken` carrying TTL/renewability data. `SessionManager` supplies the token for subsequent requests, while `VaultTemplate` interacts with Vault APIs. The authentication method chosen here governs **how a token is obtained**, not session management or policy enforcement.

## 3. Selection Matrix by Runtime Environment

| Workload environment | Typically suitable method | Initial proof | Conditions / risks to control |
|---|---|---|---|
| **Kubernetes / OpenShift** | Kubernetes auth | Projected ServiceAccount JWT | Vault verifies via TokenReview; bind ServiceAccount, namespace, and audience; protect token inside the Pod |
| **Kubernetes with suitable JWT issuer/JWKS** | JWT auth | Cluster-signed JWT | Verify issuer, signature, audience, and claims; note differences from TokenReview regarding live validity/revocation |
| **AWS EC2/ECS or workload with AWS identity** | AWS IAM auth; EC2 auth where appropriate | SigV4-signed identity request or corresponding instance proof | Bind IAM principal/account/role; protect metadata/credentials; avoid overly broad roles |
| **Azure workload with managed identity** | Azure auth | Identity proof provided by Azure | Restrict identity/subscription/resource group/VM/VMSS as supported by the auth role |
| **GCP VM/workload with GCP identity** | GCP auth (IAM/GCE depending on case) | Signed service account or instance proof | Bind project/service account/instance; grant only needed permissions and APIs |
| **CI/CD with OIDC workload token** | JWT auth | Short-lived OIDC JWT from CI platform | Bind issuer, audience, repository/project, and branch/ref/environment; guard against untrusted PRs |
| **Hosts with managed client certificates** | Cert auth | Client certificate + private key | CA, EKU/identity mapping, private key protection, revocation/rotation, and mTLS |
| **VMs, batch schedulers, legacy systems without built-in identity** | AppRole | RoleID + SecretID | Requires a SecretID delivery channel, TTL, use limits, CIDR restrictions, and response wrapping |
| **Vault Agent already logs in for the app** | Client-supplied token from Agent, or a suitable Agent/proxy pattern | Vault token managed by Agent | Sink file permissions, mechanism for app to pick up new tokens, single owner for renew/revoke |
| **Developer running locally** | Human identity via Vault OIDC/CLI or narrowly scoped dev token | Personal credentials or short-lived token | Separate dev/prod; never use root tokens; never commit or leak in shell history |

This matrix does not guarantee that every method is auto-configured in **every version** of Spring Vault or Spring Cloud Vault. When choosing, verify capabilities against the exact version used in your application; you can use the Spring Vault client directly or Vault Agent where a higher-level integration is unavailable.

### Evaluation Criteria When Multiple Options Exist

| Criterion | Verification question | Preference when choosing |
|---|---|---|
| **Root of trust** | Which system issues the proof and how does Vault verify it? | An identity source with verifiable attestation, never self-asserted by the app |
| **Secret zero** | Must another static credential be baked into the image/Git? | Minimize static credentials; use workload identity whenever feasible |
| **Identity scope** | To which app, namespace, account, or project does the role bind? | Separate identity and role per workload and environment |
| **Time bounds** | How long do bootstrap credentials and Vault tokens live, and who rotates them? | Sufficiently short TTLs, safe refresh, and revocability |
| **Operations** | What happens if Vault or the identity provider is disrupted? | Retry with backoff and alerting; never fall back to high-privilege tokens |
| **Auditability** | Can workload A be distinguished from workload B? | Traceability by role/identity without logging raw tokens |
| **Client support** | Does Spring Vault or Agent support this flow? | Clear, testable integration path |

## 4. Kubernetes: Common Choice for Pod-Based Java Services

For Pods running under a dedicated Kubernetes ServiceAccount, **Kubernetes auth** is usually the natural starting point. The platform issues a JWT to the Pod, and Vault connects to the Kubernetes API to verify the token using TokenReview. The Vault role binds the ServiceAccount and namespace—optionally adding an audience—and issues tokens with configured policies.

```mermaid
sequenceDiagram
    participant K as Kubernetes API / Token projection
    participant A as orders-api (Spring Vault)
    participant V as Vault auth/kubernetes
    participant E as KV v2 engine
    K-->>A: Projected ServiceAccount JWT
    A->>V: POST login {role, jwt}
    V->>K: TokenReview with appropriate verification config
    K-->>V: Verification of ServiceAccount, namespace, audience
    V-->>A: Vault token + TTL + policies
    A->>E: GET kv/data/orders-api/database (Vault token)
    E-->>A: Secret if permitted by policy
```

### 4.1. Issuing a ServiceAccount Token with the Right Audience

Abbreviated **YAML** snippet in a Deployment's Pod template (other fields such as `containers.image` and `selector` must be declared in a complete manifest):

```yaml
spec:
  serviceAccountName: orders-api
  automountServiceAccountToken: false
  volumes:
    - name: vault-workload-token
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
        - name: vault-workload-token
          mountPath: /var/run/secrets/vault-identity
          readOnly: true
```

`automountServiceAccountToken: false` prevents auto-mounting the default ServiceAccount token; the projected volume above explicitly requests a dedicated token. Kubernetes manages rotating the projected token over time. This remains a **sensitive credential** for any process allowed to read files inside the Pod.

The `vault` audience is only meaningful if the Vault role and verification config accept that same audience. Never assume the default auto-mounted token at `/var/run/secrets/kubernetes.io/serviceaccount/token` carries the right audience for every Vault role.

### 4.2. Binding Vault Roles and Policies

CLI example **assuming an admin has already enabled the auth method and configured Kubernetes API integration**:

```bash
vault write auth/kubernetes/role/orders-api \
  bound_service_account_names=orders-api \
  bound_service_account_namespaces=production \
  audience=vault \
  policies=orders-read \
  ttl=15m
```

This role restricts access specifically to ServiceAccount `orders-api` in the `production` namespace. Allowing `*` for both names and namespaces vastly widens scope; use wildcards only with clear justification and additional controls. Vault also requires proper Kubernetes host/CA/TokenReview reviewer configuration; creating the role alone is not enough for auth to work.

Example policy allowing the application to read **one** KV v2 secret:

```hcl
path "kv/data/orders-api/database" {
  capabilities = ["read"]
}
```

The KV v2 policy path includes `/data/` for the secret-version read API; when running `vault kv get kv/orders-api/database` via CLI, the displayed path may omit that segment. This policy grants no access to `transit/encrypt/*`, `pki/issue/*`, or other applications' secrets.

### 4.3. Configuring Spring Cloud Vault

Example for a Spring Boot application with a compatible **Spring Cloud Vault** dependency:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.example.internal:8200
      authentication: KUBERNETES
      kubernetes:
        role: orders-api
        kubernetes-path: kubernetes
        service-account-token-file: /var/run/secrets/vault-identity/token
```

Applications using **plain** Spring Vault must instantiate and wire the corresponding `ClientAuthentication` with `SessionManager`/`VaultTemplate` using the API of their library version; adding `spring.cloud.vault.*` YAML has no effect without Spring Cloud Vault. The endpoint must use TLS, and the truststore must recognize Vault's CA and hostname.

After login, business code should be unaware of how login happened:

```java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

public final class DatabaseSettingsReader {
    private final VaultOperations vault;

    public DatabaseSettingsReader(VaultOperations vault) {
        this.vault = vault;
    }

    public VaultResponse readSettings() {
        // Requires read policy on the KV v2 API path.
        return vault.read("kv/data/orders-api/database");
    }
}
```

`VaultOperations` must already be configured with proper session and auth management; this class simply calls the API. The result may be `null` if no data exists; production code should inspect the KV v2 `data` structure and never log secret values.

### When to Choose JWT Auth Instead of Kubernetes Auth?

Vault **JWT auth** can validate JWTs using keys, JWKS, or an issuer configuration, binding `iss`, `aud`, and claims. This helps when a platform issues compatible workload JWTs but cannot or will not integrate TokenReview. With Kubernetes ServiceAccount tokens, JWT auth lacks the live TokenReview verification semantics: a validly signed JWT may continue to be accepted until it expires even if the ServiceAccount was modified or deleted, depending on configuration. Therefore, weigh short TTLs and rapid revocation requirements carefully.

**Kubernetes auth** and **JWT auth** are two different auth methods; do not configure a single path/role and assume they behave identically.

## 5. AWS, Azure, GCP: Leveraging Cloud Managed Identities

For workloads with native cloud identities, Vault provides built-in auth methods. The objective is for Vault to verify cloud-provided identity proof, avoiding embedding long-lived Vault tokens in images or app configurations.

| Platform | Approach | Conditions to review |
|---|---|---|
| **AWS** | AWS IAM auth typically uses a SigV4-signed STS `GetCallerIdentity` request; some cases use AWS EC2 auth | Exact account/ARN/principal, how AWS credentials are obtained, metadata/role permissions, trust policies |
| **Azure** | Azure auth relies on managed identity and identity metadata verified by Vault | Subscription, resource group, VM/VMSS/managed identity, access to metadata endpoint |
| **GCP** | GCP IAM/GCE auth relies on signed service account or instance identity proofs | Service account/project, role scope, token source, and lifetime |

Conceptual sequence:

```text
Cloud runtime / identity provider
    -> attests instance, task, or workload identity
    -> Spring Vault auth adapter or Vault Agent
    -> Vault cloud auth mount + role binding
    -> Vault token with TTL/policies
    -> VaultTemplate calls secrets engine
```

The critical control is **binding the role to real identity**, not just a self-assigned instance name. In AWS environments, access to the metadata service or IAM credentials can be abused if an application has SSRF or remote code execution vulnerabilities; tight Vault role bindings and least-privilege workload permissions shrink the blast radius. In Azure/GCP, similarly protect identity-issuing endpoints and credentials.

If your version of Spring Vault / Spring Cloud Vault lacks an adapter or config style matching the cloud identity variant you need, consider Vault Agent or a compatible official integration. **Never assume** that deploying on AWS/Azure/GCP makes an auth method work automatically without configuring trust and roles in Vault.

### Workloads Running on Cloud-Managed Kubernetes

A Pod on EKS, AKS, or GKE may hold multiple identities (Kubernetes ServiceAccount, cloud workload identity, IAM service account). Choose **the exact identity actually used to obtain tokens and configured for Vault verification**, and bind it minimally. Do not mix Kubernetes token claims with AWS IAM/Azure/GCP auth expectations unless they share the same protocol.

## 6. CI/CD and JWT/OIDC-Issuing Platforms

Many CI/CD systems issue **short-lived OIDC JWTs** per job instead of letting pipelines store long-lived SecretIDs or Vault tokens. When Vault can verify the issuer and signature, **JWT auth** is a strong fit.

For example, a `deploy-production` job carries claims representing repository, ref/branch, environment, and audience; the Vault role must bind **the exact claims issued by the real issuer**, such as:

```text
iss:  https://issuer.ci.example.invalid
aud:  vault-prod
sub:  repo:team/orders:ref:refs/heads/main
environment: production
exp:  (expiration timestamp)
```

This is an **illustrative** format, not the exact claim schema of every CI provider. Check JWK/issuer, audience, token signing, token lifetimes, and `bound_claims` or `bound_subject` against your Vault role config and your CI platform's official contract.

```mermaid
sequenceDiagram
    participant CI as CI Job
    participant O as OIDC Issuer
    participant V as Vault JWT auth
    participant K as Secrets Engine
    CI->>O: Request workload JWT with target audience
    O-->>CI: Short-lived signed JWT
    CI->>V: Login with JWT and role
    V->>V: Verify signature, issuer, aud, bound claims, exp
    V-->>CI: Vault token + job policy
    CI->>K: Read only secrets needed for the job
    K-->>CI: Authorized result
```

**Especially for pipelines accepting external contributions:** a job running for an untrusted pull request must never inherit the same bound claims and role as a production deployment job. Claims such as `repository/project`, `ref`, `environment`, `workflow`, or equivalents must be bound and governed by the platform. Vault roles should separate secrets readable for build/test from production deployment.

JWT auth is intended for workloads receiving JWTs from an **issuer trusted by Vault**; never self-sign JWTs using a secret embedded in an image and treat that as solving initial identity bootstrap.

## 7. AppRole: When the Environment Lacks Native Workload Identity

**AppRole auth** fits hosts, batch schedulers, agents, or legacy systems that have a **trusted provisioning channel** but lack convenient JWT/managed identities. A Vault role is identified by a RoleID; login also requires a separately issued SecretID that must be protected as a credential.

```mermaid
flowchart LR
    O[Operator / Provisioning] --> RI[RoleID]
    O --> SI[SecretID with bounded TTL / uses]
    RI --> W[Workload]
    SI --> W
    W --> L[auth/approle/login]
    L --> T[Vault token with role policies]
    T --> V[VaultTemplate]
```

### Conditions for AppRole to Be a Sound Choice

- The SecretID is delivered to **the right workload** over a secure channel, never stored in Git, Docker images, or logs.
- The SecretID has an appropriately short lifetime and use count, issued per instance/job whenever possible.
- SecretID replacement and re-login workflows handle re-authenticating after token TTL expiration.
- If using **response wrapping**, the recipient authenticates the Vault source, enforces short wrapping TTLs, and unwraps once properly; wrapping does not magically solve verifying the workload itself.
- Roles and policies restrict the application, environment, and actual API paths.

Example creating an AppRole for a batch reconciliation job (assuming Vault already has the AppRole mount enabled):

```bash
vault write auth/approle/role/batch-reconciler \
  token_policies=batch-reconciler-read \
  token_ttl=15m \
  secret_id_ttl=30m \
  secret_id_num_uses=5
```

These values are **policy illustrations** and must be tuned to how many times the job may log in. If a long-running job must re-login multiple times, `secret_id_num_uses=1` will cause subsequent logins to fail; provisioning must supply a fresh SecretID or the design must be adjusted. Avoid setting unlimited uses just to mask credential-lifecycle bugs.

At the API level, the login request looks like:

```http
POST /v1/auth/approle/login
Content-Type: application/json

{
  "role_id": "<RoleID provided by provisioning>",
  "secret_id": "<Sensitive SecretID, do not log>"
}
```

Never put real SecretIDs into examples, test reports, or shared demo environments. RoleID names may be considered less sensitive than SecretIDs, yet exposing infrastructure details should still be controlled.

## 8. Cert Auth: Suitable When Workload Certificate Management Already Exists

If a host or device is issued a **client certificate** from a trusted PKI, Vault `cert` auth can use proof of private-key possession via TLS client authentication to issue a Vault token. This makes sense when an organization already operates processes to issue, protect, and revoke certificates for the target workloads.

Key requirements:

1. Vault trusts the CA/certificate chain and configures cert auth roles binding the required identity attributes.
2. The application or Agent presents the **client certificate and private key** properly; the server truststore must still verify Vault's TLS certificate.
3. The private key lives in a secure keystore/secret store, never committed or baked directly into images.
4. Certificates are rotated before expiration; incident plans cover key compromise or certificate revocation.
5. Verify behavior when a certificate expires while a previously issued Vault token still has remaining TTL: certificate lifetimes and token lifetimes **are independent**.

Cert auth differs from the **Vault PKI secrets engine**: one uses a certificate **to log in to Vault**, while the other **issues certificates** to an application after it is authorized. Do not conflate the two concepts.

## 9. Pre-Issued Tokens and Vault Agent: When Authentication Is Delegated

If another component already logs in to Vault on the application's behalf, Java can receive an **issued Vault token** via a sink file or secure channel and use `TokenAuthentication`.

```java
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;

public final class ExternalTokenClientAuthentication {
    public static ClientAuthentication fromIssuedToken(String issuedToken) {
        if (issuedToken == null || issuedToken.isBlank()) {
            throw new IllegalArgumentException("Issued Vault token is required");
        }
        // Already a Vault token; does not perform Kubernetes/AppRole/JWT login.
        return new TokenAuthentication(issuedToken);
    }
}
```

Do **not** pass a Kubernetes JWT or AppRole SecretID into `TokenAuthentication`: they are not Vault tokens yet. When Vault Agent manages login and refresh, the application must define how **in-memory token A** is replaced by **token B from the sink file**. If `TokenAuthentication` is initialized once with A and Agent re-logs in to write B, the Java client may continue holding A until it expires.

Operational options include lifecycle-driven restarts, a safe session refresh/swap mechanism, or a supported Agent/proxy architecture. Simply changing a container environment variable or rewriting a file does not automatically turn a `TokenAuthentication(A)` instance into `TokenAuthentication(B)`.

With **Vault Agent auto-auth**, Agent can own renewal/re-login while Spring Vault simply consumes the token. Avoid letting both Agent and the application independently decide to revoke/renew in conflict; document each component's responsibilities clearly. For short-lived workloads, a dedicated short-TTL token revoked upon exit can be simpler than managing a long-lived session.

## 10. Local Development, Testing, and Avoiding Root Tokens

On developer workstations or in test environments, you need reproducible setups that remain strictly separated from production:

| Situation | Recommended choice | Constraints |
|---|---|---|
| Local developer testing KV reads | Vault CLI/OIDC personal token or narrow dev token | Never use production tokens; never commit or log; short TTL |
| Unit tests for business logic | Mock/stub `VaultOperations` or `ClientAuthentication` | Does not prove real auth/policies; tests Java logic only |
| Integration tests with isolated Vault | Vault test instance with the same auth method as production where practical | Dedicated policies/roles, dummy tokens/test data, cleanup |
| CI test pipeline needing Vault secrets | JWT/OIDC if supported by CI | Bind audience/repository/ref and secret scope; block untrusted contexts |

**Root tokens** hold sweeping privileges and belong only in controlled administrative or break-glass scenarios. Never use a root token in applications or routine integration tests to "resolve" a `403` error—it masks policy bugs and creates dangerous habits when moving to production.

## 11. After Choosing an Auth Method: Who Manages Tokens and Leases?

Choosing an authentication method only solves the first leg. A continuously running service must also account for TTL, renewability, and the lifetime of the **bootstrap credential**:

```text
Workload credential: JWT / cloud proof / SecretID / certificate
        |
        v
ClientAuthentication.login() -> VaultToken / LoginToken
        |
        v
SessionManager or Vault Agent handles the session
        |
        v
VaultTemplate -> KV, Transit, PKI, database secrets engine
        |
        +--> Secret lease or certificate validity (separate lifecycle)
```

For example, a Vault token has a 15-minute TTL while dynamic database credentials carry a 1-hour lease. The two intervals are not synchronized: the session needs renewal or re-login to **call Vault**, whereas the database credentials have **their own lease** and may be affected if the token that issued them is revoked. KV v2 normally does not carry a dynamic lease like database credentials; PKI certificates carry their own validity dates.

| Component | Who creates/issues it? | How is it refreshed? | What happens when it fails? |
|---|---|---|---|
| Kubernetes JWT | Kubernetes | Kubelet/projected token rotation | Vault re-login can fail if JWT expires or audience mismatches |
| CI OIDC JWT | CI identity issuer | Job/platform mechanism issuing fresh token | Job cannot log in if it fails to obtain a valid JWT |
| AppRole SecretID | Vault/provisioning | Issue new SecretID over secure channel | Re-login fails if SecretID exceeds TTL or use count |
| Vault login token | Vault auth method | Renew if permitted, or re-login | Vault API calls are rejected when token expires/revokes |
| Dynamic secret lease | Secrets engine/Vault | Renew lease per engine/policy if supported | Credentials can expire or be revoked |

With Spring Vault, a `LifecycleAwareSessionManager` can manage tokens by TTL, yet it cannot recreate platform credentials if the underlying bootstrap source is lost. A `SimpleSessionManager` typically retains the token without scheduling TTL-based renewals. If using an externally Agent-issued token, the implementation must handle updating the token in the client per Agent's contract.

### Permissions Do Not Come from the Auth Method Type

For the same `orders-api` application, a policy might include:

```hcl
# Read a single KV v2 key
path "kv/data/orders-api/database" {
  capabilities = ["read"]
}

# Call Transit encrypt on an authorized key
path "transit/encrypt/orders-data" {
  capabilities = ["update"]
}
```

If the service needs PKI issuance, add the **exact PKI endpoint and corresponding capability**—typically `update` on `pki/issue/<role>`—after restricting the PKI role. Do not grant wildcard or admin permissions just because the application logged in successfully. Different auth roles may map to the same policy, though workload and environment boundaries should stay explicit.

## 12. Misconfigured Selections and How to Fix Them

### Scenario A: Kubernetes Pod Uses an AppRole SecretID Baked into the Docker Image

**Problem:** static credentials can leak through image registries, CI artifacts, or developer laptops. Sharing a SecretID across many Pods also blurs per-workload attribution.

**Fix:** prefer ServiceAccount identity and Kubernetes auth; tightly bind namespace, ServiceAccount, audience, TTL, and narrow policies. If an organization still requires AppRole, distribute distinct SecretIDs via secure provisioning rather than baking them into images.

### Scenario B: CI Job Uses JWT Without Binding Ref/Environment in the Vault Role

**Problem:** a valid token from a job on an untrusted branch can receive production deployment policies if only a broad issuer/audience is bound.

**Fix:** bind claims matching the issuer's exact schema, separate roles per environment, and lock down OIDC token issuance and deployment workflows. Verify that logins from unauthorized jobs are rejected.

### Scenario C: EC2 Uses One Long-Lived Shared Vault Token Across All Instances

**Problem:** hard to trace per-instance origin, wide blast radius on compromise, and poor rotation when instances are replaced.

**Fix:** evaluate AWS IAM/EC2 auth with Vault roles bound to exact identities, or build provisioning that issues per-instance credentials with clear TTLs and revocation.

### Scenario D: Vault Agent Rotates Token, Yet Java Still Holds the Old Token

**Problem:** the app works at startup and fails once A expires; overwriting the file with B does not update the token stored inside `TokenAuthentication(A)`.

**Fix:** adopt a reload/client-swap mechanism or controlled restarts; inspect Agent's renewal and re-auth behavior. Never enter an infinite login retry loop using a revoked token.

### Scenario E: Cert Auth Chosen Without Anyone Rotating Private Keys/Certificates

**Problem:** the app cannot re-authenticate once its certificate expires, while existing Vault tokens gradually expire as well.

**Fix:** adopt Cert auth only when CA, key management, and rotate/revoke workflows have a clear owner and are tested before certificate expiration.

## 13. Testing Your Auth Method Selection

Testing must separate **proof accepted by Vault** from **post-login policies** and **session lifecycle**. Avoid using a high-privilege token to make every test pass.

| Test case | Example trigger | Expected result |
|---|---|---|
| **Positive login** | `orders-api` Pod, JWT with matching audience and namespace | Vault login succeeds and returns a token for the right role |
| **Wrong workload identity** | Different ServiceAccount, namespace, or principal | Vault rejects at the auth method |
| **Wrong audience/issuer/claim** | Validly signed CI JWT with mismatched `aud` or ref | JWT auth rejects before touching KV |
| **Expired bootstrap credential** | Stale projected JWT, AppRole SecretID past TTL/uses, expired cert | Re-login fails; no fallback to root token |
| **Valid login, missing policy** | `orders-read` token reading `other-team` secret | Secrets engine API is denied; no privilege escalation |
| **Token hits TTL/max TTL** | Auth role issuing short-lived tokens | Renews/re-logins per configuration or reports accurate error |
| **Temporary Vault unavailability** | Cut connectivity in isolated test | Bounded retries with backoff/jitter and observable errors |
| **External credential rotation** | Agent writes B while Java holds A | Reload/restart mechanism picks up B as designed |
| **TLS trust error** | Invalid CA or hostname | Connection fails; no silent downgrade to HTTP |

When evaluating results, record **auth mount, role, error type, login/renew duration, and retry count**—never log raw JWTs, SecretIDs, Vault tokens, client certificate private keys, or secret-bearing responses. Vault audit logs aid in investigating API access, though audit log read access must be tightly controlled.

### Decision Sheet Template for a New Application

Before writing code, the delivery team should fill in at least the following fields:

| Design field | Example `orders-api` |
|---|---|
| Runtime | Kubernetes namespace `production` |
| Workload identity source | ServiceAccount `orders-api`, projected JWT audience `vault` |
| Auth mount and role | `auth/kubernetes`, role `orders-api` |
| Bindings | ServiceAccount, namespace, audience; trusted cluster only |
| Token policy | `orders-read`, `read` only on required KV v2 path |
| TTL and lifecycle | Short-lived token; Spring Vault manager handles renew/re-login |
| Bootstrap credential rotator | Kubernetes/kubelet rotates projected JWT |
| TLS controls | HTTPS Vault, verified CA/truststore and hostname |
| Observability and failure modes | Login/renew failures, network errors, app readiness, and bounded retries |

## 14. Practice Lab: Choosing Auth Methods for Four Workloads

Suppose your company operates one Vault cluster (with properly administered auth mounts) and must grant least-privilege secrets to four applications:

1. `orders-api`: Spring Boot in production Kubernetes; has a dedicated ServiceAccount.
2. `ledger-worker`: Java process on AWS EC2; the instance already has a dedicated IAM role.
3. `deploy-job`: release-triggered pipeline receiving an OIDC JWT issued by the CI platform.
4. `nightly-reconciler`: batch program on an internal VM lacking cloud identity/Kubernetes, but served by a provisioning service that securely distributes SecretIDs.

**Tasks:**

- Choose an auth method for each workload and state the root of trust for its initial credential.
- Identify at least three identity bindings on the Vault role or token-issuing system for each choice.
- Propose who manages refreshing the initial proof, the Vault token, and any secret leases.
- Describe one rejected-login test case, one policy-denial test case, and one expired-token test case for each workload.
- Explain why sharing one Vault token with read access across the entire KV mount among all four workloads is wrong.

**Reference solution:**

| Workload | Suggested auth method | Priority bindings | Lifecycle responsibilities |
|---|---|---|---|
| `orders-api` | Kubernetes auth | Bound ServiceAccount, namespace, audience | Kubelet rotates JWT; Spring Vault manages Vault token |
| `ledger-worker` | AWS IAM auth | Bound IAM role/ARN, account, and environment context | Cloud supplies identity; client/Agent manages Vault token |
| `deploy-job` | JWT auth | Issuer, audience, repo/ref/environment or real claims | CI issues short-lived JWT; Vault token scoped to job lifetime |
| `nightly-reconciler` | AppRole auth | RoleID/SecretID, TTL/uses/CIDR where suitable | Provisioning issues SecretID; client/Agent refreshes Vault token |

There is no single answer for every organization: if `nightly-reconciler` actually has well-managed client certificates, Cert auth is also worth considering. If `ledger-worker` cannot use AWS identity in a given architecture, design another suitable method and verify a secure credential delivery path.

### Practice Lab Grading Rubric

| Criterion | Passing indicator |
|---|---|
| Correct identity source | Trustworthy proof derived from the actual runtime |
| Tightly bound auth role | Does not rely solely on a client-supplied application name |
| Zero secret-zero leaks | No root/Vault tokens or static SecretIDs in images or Git |
| Policy separation | Successful login can still be denied unauthorized paths |
| Clear lifecycles | Distinguishes bootstrap credentials, Vault tokens, and secret leases |
| Operational plan | TLS verification, rotation/re-login, retries, and negative testing |

## 15. Self-Check Questions

1. Why is a Kubernetes ServiceAccount JWT not yet a Vault token? Which auth method must receive it when using Kubernetes auth?
2. Under what conditions can Kubernetes auth and JWT auth consume the same Kubernetes-issued JWT, and how do they differ regarding TokenReview?
3. Must a Pod on EKS always use AWS IAM auth? What should the decision be based on?
4. For CI OIDC JWTs, are signature and issuer checks alone enough to grant production deploy permissions? Why or why not?
5. How do the roles of RoleID and SecretID differ in AppRole? Which component requires special protection?
6. If Java uses `TokenAuthentication` with an Agent-issued token, who renews the token and how does the application receive a replacement token?
7. Cert auth uses certificates to **log in**; what does the PKI secrets engine use certificates for?
8. How do auth roles and policies differ when a token can read KV yet gets `403` from Transit?
9. Why does `renewable=true` not mean a token can be renewed indefinitely?
10. In the decision sheet for a new application, which entries prove that secret zero has a clear root of trust and lifecycle?

**Core principle:** **Choose an auth method rooted in the workload's real identity source**, bind roles tightly to environment and identity attributes, and issue Vault tokens with minimal policies and TTLs. Spring Vault provides `ClientAuthentication`, `SessionManager`, and `VaultTemplate` to consume those capabilities; security depends on the entire chain **platform -> proof -> Vault auth role -> Vault policy -> token lifecycle -> secrets engine**.

## References

- [Spring Vault — Authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html): auth methods and token lifecycle in Spring Vault.
- [Spring Cloud Vault — Authentication](https://docs.spring.io/spring-cloud-vault/reference/authentication.html): Spring Boot configuration by deployment environment.
- [HashiCorp Vault — Authentication](https://developer.hashicorp.com/vault/docs/auth): auth method concepts and tokens.
- [HashiCorp Vault — Kubernetes Auth](https://developer.hashicorp.com/vault/docs/auth/kubernetes): TokenReview, role bindings, JWT, and Kubernetes integration.
- [HashiCorp Vault — JWT/OIDC Auth](https://developer.hashicorp.com/vault/docs/auth/jwt): JWT verification, issuer/audience/bound claims, and OIDC workflows.
- [HashiCorp Vault — AppRole Auth](https://developer.hashicorp.com/vault/docs/auth/approle): RoleID, SecretID, response wrapping, and constraints.
- [HashiCorp Vault — Cloud Auth Methods](https://developer.hashicorp.com/vault/docs/auth): AWS, Azure, GCP, and identity verification mechanisms.
- [HashiCorp Vault — Cert Auth](https://developer.hashicorp.com/vault/docs/auth/cert): authentication using client certificates.
- [HashiCorp Vault — Vault Agent Auto-Auth](https://developer.hashicorp.com/vault/docs/agent-and-proxy/autoauth): token sinks and automated management.
