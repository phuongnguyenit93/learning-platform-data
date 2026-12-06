# Choosing Between User-Based and Service Identity Authentication

## 1. The Architectural Problem to Solve

In the **Certificates and Accounts** chapter, the critical decision when using **Spring Vault** is not merely picking a HashiCorp Vault login method, but answering accurately: **who or what is requesting the secret, on whose behalf, and which permissions are allowed?**

A developer logging into the Vault CLI to inspect configuration and a Java application running continuously on Kubernetes both need Vault tokens. However, the two principals have completely different characteristics:

- **Human identity**: an accountable individual interacting directly, belonging to mutable groups/roles, typically authenticating via SSO, OIDC, or LDAP and potentially requiring MFA.
- **Service identity (workload/machine identity)**: represents an application, job, or process; needs to log in automatically at startup, operate unattended, refresh tokens on its own, and be scoped per workload/environment.

This lesson guides selecting and implementing the right authentication model for Java applications using `VaultTemplate` / `VaultOperations`, KV secrets, Transit, PKI, and leased dynamic secrets. It also distinguishes **TLS certificates**, **client identity certificates**, and **Vault PKI-issued certificates** so security mechanisms are not misapplied.

After studying this lesson, you can:

1. Choose **OIDC/LDAP or equivalent** for human Vault operators and **Kubernetes/cloud IAM/AppRole/cert auth or equivalent** for workloads.
2. Separate authentication for *user → application* from *application → Vault*, designing authorization without scope creep.
3. Map an identity to a Vault auth role, token, identity/entity, and policy with sound lifecycles.
4. Configure Spring Cloud Vault/Spring Vault for Java applications, verify KV v2 permissions, and handle token renewal.
5. Explain why certificates/passwords/API keys are **proofs of identity** and not by themselves sufficient to determine authorization.

## 2. Distinguishing Identity Layers and Authentication Credentials

Commonly conflated terms:

| Concept | Question It Answers | Example |
|---|---|---|
| **Principal / identity** | Who is acting? | Employee `alice@company.example`; service account `orders-api` |
| **Credential** | How is identity proven? | OIDC login, Kubernetes service account JWT, IAM-signed JWT, TLS client certificate, AppRole SecretID |
| **Authentication method** | Which mechanism does Vault use to verify the credential? | `oidc`, `ldap`, `kubernetes`, `aws`, `gcp`, `approle`, `cert` |
| **Vault auth role/binding** | Which identities satisfy login conditions? | Vault role accepting only Kubernetes SA `orders-api` in namespace `payments` |
| **Vault token** | Session output used to call Vault | Token with TTL, policies, and renewability/revocation |
| **Vault policy** | What is allowed after login? | Only `read` one KV v2 path, only `encrypt` with one Transit key |
| **Vault identity entity/alias** | How does Vault link identities across multiple auth methods? | Human entity with alias from OIDC; workload entity with alias from Kubernetes auth |

**Authentication** identifies and verifies identity; **authorization** decides permissions. A workload that successfully authenticates to Vault must still be denied when reading secrets outside its policy.

In Vault, `auth/<mount>/login` typically returns a token bound to policies, TTL, and metadata. The application uses that token for subsequent calls. Never expose raw credentials or Vault tokens in logs, traces, URLs, crash reports, or end-user responses.

### Diagram of Two Common Flows

```mermaid
flowchart TB
    subgraph Human["Human Operator Flow"]
      H["Engineer / SRE"] --> CLI["Vault CLI / UI"]
      CLI --> SSO["OIDC / LDAP / SSO"]
      SSO --> VA["Vault auth method"]
      VA --> HT["Vault token + user policies"]
    end
    subgraph Workload["Java Application Flow"]
      U["Application End User"] --> API["orders-api<br/>separate end-user auth"]
      API --> SV["Spring Vault session manager"]
      ID["Kubernetes SA / Cloud IAM / AppRole / cert"] --> SV
      SV --> WA["Vault workload auth method"]
      WA --> WT["Vault token + service policies"]
      WT --> SEC["KV v2 / Transit / PKI / Database secrets"]
    end
```

The **end user → `orders-api`** authentication path and the **`orders-api` → Vault** authentication path do not by default share the same identity. In most backends, the application authenticates users with an IdP/API gateway, enforces business authorization, and then uses a **dedicated workload identity** to call Vault.

## 3. Quick Selection Rules by Scenario

**First question:** *Who directly initiates a Vault session, and can a human participate interactively at login time?* If a person is working via CLI/UI, prefer human identity. If an application/job runs unattended, prefer a server-verified workload identity.

| Context | Recommended Identity | Typically Suitable Auth Method | Rationale |
|---|---|---|---|
| Engineer logging into Vault CLI/UI | Individual from IdP | OIDC/SSO, LDAP | Per-person auditing, group-based permissions, access ends when leaving group |
| SRE performing emergency operations | Individual with privilege elevation workflow | OIDC + privileged access controls | Traceability and time-bound elevated permissions |
| Spring Boot running on Kubernetes | Service account attached to Pod | Kubernetes auth | Proof bound to workload, no passwords baked into images |
| Java service running on AWS/GCP/Azure | Cloud workload identity | Native cloud/IAM auth integration | Avoids static credential issuance, scoped by cloud identity |
| Batch/CI with OIDC workload token | Specific pipeline/job identity | JWT/OIDC auth or cloud equivalent | Constrains repository, branch, environment, audience |
| JVM on VM/on-prem without platform workload identity | Dedicated service identity | AppRole, or cert auth with lifecycle management | Enables automated login when SecretID/keys are securely delivered |
| Agent or app with managed client certificate | Certificate-mapped service identity | Cert auth when TLS and CA governance exist | Proves private key possession, certificate rotation/revocation |
| End customer calling business API | **Application** customer identity | OIDC/JWT at API gateway/Spring Security | Application enforces business authorization; normally no Vault token per customer |

Do not pick `userpass` for every actor simply because setup is easy. A shared Vault account across microservices makes permission separation, credential revocation, and audit attribution difficult. Likewise, never use an engineer's token as a background credential for production applications.

### Decision Tree

```mermaid
flowchart TD
    A{"Who directly<br/>logs into Vault?"}
    A -->|"Individual"| H{"IdP / LDAP available?"}
    H -->|"Yes"| HO["OIDC/LDAP + groups + appropriate MFA"]
    H -->|"Not yet"| HP["Establish managed personal identities<br/>avoid shared accounts"]
    A -->|"Application/Job"| W{"Does platform provide<br/>workload identity?"}
    W -->|"Kubernetes"| K["Kubernetes auth + ServiceAccount"]
    W -->|"Cloud IAM"| C["Appropriate AWS/GCP/Azure auth"]
    W -->|"CI OIDC/JWT"| J["JWT/OIDC auth + bound claims"]
    W -->|"No"| N{"Managed CA /<br/>client certificate available?"}
    N -->|"Yes"| T["Cert auth + certificate lifecycle"]
    N -->|"No"| R["AppRole + secure SecretID delivery"]
```

This serves as an initial selection filter, not a substitute for threat modeling. Final choices also depend on Vault/Spring Vault version support, IAM policies, and organizational key/credential governance.

## 4. User-Based Authentication: OIDC, LDAP, and Individual Accountability

When users work directly with Vault via **CLI, UI, or an authorized tool**, the goal is to tie every session to the individual operator and their authorized groups.

### 4.1. OIDC/SSO Is Usually the Preferred Option

OIDC auth lets Vault rely on centralized organizational identity management. A typical flow:

1. An engineer runs `vault login -method=oidc` or signs in from the Vault UI.
2. The IdP authenticates the individual, potentially enforcing MFA and access policies.
3. Vault validates the IdP token/claims against the configured OIDC role and resolves alias/entity/groups.
4. Vault issues a token with corresponding policies/TTL; the CLI/UI uses that token for operations.

Illustrative CLI example:

```bash
# Role preconfigured by an operator on the oidc auth mount.
vault login -method=oidc role=developers
```

In production, strictly configure `bound_audiences`/issuer, callback/redirect URIs, username and group claim mappings, and environment-appropriate token TTLs. Never blindly accept a claim like `role=admin` from an unverified JWT as Vault permissions.

For interactive CLI logins, browser-based auth flows may require redirects or hardware devices depending on IdP rules. Vault tokens issued after login still have their own lifetimes; logging out of an app or IdP does not mean all issued Vault tokens are immediately revoked, so TTL limits and revocation procedures remain essential.

### 4.2. When to Use LDAP and userpass?

- **LDAP** fits when the organization already runs a central directory with account provisioning/deprovisioning and group mappings. Enforce encrypted connections, account lockout policies, and supporting-layer MFA.
- **Userpass** authenticates with Vault-managed usernames/passwords; convenient for labs, narrow environments, or special cases, yet requires password lifecycle management. Never turn userpass into a shared service account/password across multiple JVMs.
- **Direct tokens** suit tasks with specialized delegation workflows; root/administrator tokens must never be placed in production application environment variables or container images.

Operators may need permissions to view metadata, list certain paths, or perform time-bound maintenance. Separate **secret read access** from **auth/policy/PKI administration** so not every engineer can read production plaintext credentials.

## 5. Service Identity Authentication: Bind to the Runtime Environment

Workloads must start and self-heal without waiting for a human to enter an OTP, open a browser, or manually rotate a password. Therefore, the auth method should rely on evidence issued by the platform specifically to **that workload** and verifiable by Vault.

### 5.1. Kubernetes Authentication

When `orders-api` runs in the `payments` namespace, the Pod uses Kubernetes service account `orders-api` and a matching projected service-account JWT. Vault Kubernetes auth verifies the JWT and binds a role to authorized service accounts and namespaces.

Conditions to verify:

- The workload genuinely runs under the intended service account; do not infer identity from Deployment names.
- Vault has the Kubernetes auth method, Kubernetes API/token reviewer, or appropriate verification mechanism configured.
- The role permits only service account `orders-api` in namespace `payments`, uses an intentional `audience`, and caps Vault token TTL.
- The token is mounted/delivered only where the application or sidecar reads it; never copy tokens into repository files.

If using Kubernetes projected tokens with a Vault-specific audience, configure **both** the token issuer side and the Vault role compatibly. Do not assume default tokens across every cluster share the right audience.

### 5.2. Cloud IAM and CI Identity

On AWS/GCP/Azure, select the auth method matching the platform's native workload identity. For instance, a service on GCP can use GCP IAM auth to sign via its service account, log in to Vault, and obtain a Vault token. On AWS or Azure, identity proofs and role-binding details differ: **do not apply one sign-in pattern blindly across every cloud**.

For CI/CD pipelines receiving OIDC tokens, configure Vault JWT/OIDC auth to validate issuer, audience, and **bound claims** such as repository, environment, branch, or workflow. An artifact-publishing pipeline and a production-deployment pipeline should have separate identities and permissions. Never put long-lived production Vault tokens in CI variables when per-job identities are available.

### 5.3. AppRole in Environments Without Platform Identity

AppRole uses a **RoleID** (role identifier) and **SecretID** (secret proving login authorization). When choosing AppRole, the primary risk is *bootstrapping*: where does the application get its initial SecretID?

Deliver SecretIDs via an authorized secure distribution channel, enforce TTL/use-count limits, CIDR binding where appropriate, response wrapping, and rotation/revocation mechanisms. If a SecretID is embedded statically in an image, source code, or widely shared config file, AppRole merely replaces one static password with another static secret.

### 5.4. Certificate Authentication

Vault cert auth can authenticate services via **TLS client certificates**. Verify trusted CAs, role/identity bindings, private key protection, and certificate constraints (CN/SAN/subject or extensions per configuration).

With certificates:

- Private keys must be protected and issued per workload/instance per trust model; avoid sharing one cert/key pair across all services.
- Plan for issuance, renewal, rollover, revocation, and expired certificate handling.
- Understand TLS handshake behavior when using client certificates and configuring Vault listeners/proxies; never disable TLS verification to "make login easier."
- Control post-revocation impact; revoking a certificate does not immediately erase all previously issued Vault tokens without proper token revocation or short TTLs.

Cert auth fits organizations with mature PKI/mTLS infrastructure, though it is not automatically superior to Kubernetes/cloud IAM. If an application already has native workload identity, adding long-lived client private keys can increase operational burden.

## 6. Certificates Do Not Equal Accounts; Vault PKI Does Not Equal Cert Auth

In **certificates and accounts** design, distinguish three functions frequently lumped together as "using certificates for security."

| Mechanism | What Purpose Does It Serve? | Example |
|---|---|---|
| **Server TLS certificate** | Client verifies the Vault server and encrypts transport | `VaultTemplate` connects via HTTPS to `vault.internal.example`, checking CA/SAN |
| **Client TLS certificate + Vault cert auth** | Client proves identity to Vault via mTLS/certificate-based login | JVM presents cert/key accepted by a `cert` role and receives a Vault token |
| **Vault PKI secrets engine** | Vault issues/manages X.509 certificate lifecycles for workloads or other systems | An app already holding a Vault token calls `pki/issue/service-role` for a TTL-bound cert |

**Ordering matters:** when an application calls **Vault PKI** to request a certificate, the application **must already have** a way to authenticate to Vault (unless a separate bootstrap workflow is designed). You cannot simply say "use PKI to get a certificate, then use that certificate to log in to Vault" while ignoring how the first certificate is obtained.

Similarly, Vault Transit encryption is a **cryptographic service invoked after login**. Calling `transit/encrypt/...` is not a user or workload authentication method. Vault policies govern which workloads may call PKI/Transit endpoints.

## 7. Designing Two Boundaries When a Java API Serves End Users

Suppose user `customer-123` logs into an ordering API using an IdP-issued access token. The API needs a partner API key stored in Vault. There are two separate boundaries:

```mermaid
sequenceDiagram
    participant User as End User
    participant App as Orders API / Spring Security
    participant Auth as Vault Kubernetes auth
    participant Vault as Vault KV v2
    participant Partner as Partner API
    User->>App: POST /orders + user access token
    App->>App: Authenticate user and check order permissions
    App->>Auth: Workload service account JWT (when login needed)
    Auth-->>App: Vault token per orders-api policy
    App->>Vault: GET secret/data/orders/prod/partner-api
    Vault-->>App: Partner API key (if policy permits)
    App->>Partner: Call partner service for use case
    Partner-->>App: Result
    App-->>User: Return business data
```

The application **never sends the Vault token to the user**, never treats the user's access token as a Vault token, and never lets clients choose Vault paths. A service may hold a Vault policy to read a production secret to do its job; that **does not entitle every customer** to make the service read/print/leak the secret.

**Business authorization** checks must happen before sensitive operations: users may only access order data they are authorized for. Vault adapters should expose narrow business methods such as `PartnerCredentialsProvider.current()` or `TransitProtectionService.encryptPaymentPayload(...)` instead of `getSecret(pathFromRequest)`.

### When Is Per-User Vault Identity Truly Needed?

Choose per-user Vault authentication/tokens when **Vault itself enforces per-user authorization** and there is an explicit requirement: for example, an admin portal letting engineers access different Vault paths by group, or a control system allowing individuals to issue certificates under personal permissions.

In that case, design OIDC/entity/group bindings, TTLs, token delegation, policies, and per-user auditing. Never take one broad workload token and merely log `username` as a substitute for Vault enforcement. For standard web applications, handling user authorization in the service and workload authentication in Vault remains simpler and safer.

## 8. Implementation Example: Spring Boot on Kubernetes

Goal: `orders-api` in namespace `payments` needs to read a KV v2 secret to call a partner. All users sign in to the API through the application; **Vault only sees the workload identity** when the application reads the secret.

### 8.1. Vault-Side Configuration

Example policy created by an operator:

```hcl
# orders-api-prod.hcl
path "secret/data/orders/prod/partner-api" {
  capabilities = ["read"]
}
```

After ensuring KV v2 is mounted at `secret`, create the policy and Kubernetes auth role:

```bash
# The commands below are for operators authorized to configure Vault.
vault policy write orders-api-prod orders-api-prod.hcl

# Run once if auth/kubernetes mount does not exist yet.
vault auth enable -path=kubernetes kubernetes

# Assumes auth/kubernetes/config is already configured for the Kubernetes cluster.
vault write auth/kubernetes/role/orders-api \
  bound_service_account_names=orders-api \
  bound_service_account_namespaces=payments \
  token_policies=orders-api-prod \
  token_ttl=20m
```

The role above does not specify an explicit `audience` claim; in systems requiring audience binding, issue projected service-account tokens with the target audience and configure the role accordingly. You must also configure the Kubernetes auth backend (API endpoint, CA, and service-account token verification) for your actual environment before logging in.

### 8.2. Spring Cloud Vault Configuration

In an environment using Spring Cloud Vault with Kubernetes authentication support, illustrative configuration:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      authentication: KUBERNETES
      kubernetes:
        kubernetes-path: kubernetes
        role: orders-api
        service-account-token-file: /var/run/secrets/kubernetes.io/serviceaccount/token
```

`service-account-token-file` depends on how Kubernetes mounts tokens into the Pod. If using a projected token with a custom path or audience, configure the matching file rather than assuming the default path. TLS configuration must trust Vault's CA; never disable certificate verification.

Spring Cloud Vault creates and manages the Vault connection via version-compatible auto-configuration. When using standalone Spring Vault, configure `KubernetesAuthentication`, `ClientAuthentication`, `VaultTemplate`, and `SessionManager` accordingly. Never manually re-authenticate with Vault on every Java method call.

### 8.3. Secret Access Class in Java

```java
import java.util.Map;

import org.springframework.stereotype.Component;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

@Component
public final class VaultPartnerCredentialsProvider {
    private final VaultOperations vaultOperations;

    public VaultPartnerCredentialsProvider(VaultOperations vaultOperations) {
        this.vaultOperations = vaultOperations;
    }

    public String currentApiKey() {
        VaultResponse response = vaultOperations
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("orders/prod/partner-api");

        Map<String, Object> data = response == null
                ? null : response.getData();
        if (data == null || !(data.get("apiKey") instanceof String)
                || ((String) data.get("apiKey")).isBlank()) {
            throw new IllegalStateException(
                    "Missing or invalid partner API key");
        }
        return (String) data.get("apiKey");
    }
}
```

In the Java code:

- `VaultOperations` does not require controllers to supply a Vault token; the token is supplied and attached to Vault requests by the session manager.
- For KV v2, the adapter takes `mount="secret"` and logical path `orders/prod/partner-api`; the **Vault policy** must use API path `secret/data/orders/prod/partner-api`.
- Controllers/use cases should verify user permissions before invoking the provider. Never let incoming requests dictate raw Vault paths or token details.
- The returned value is a secret; never print this method's result in logs, exceptions, metrics, or HTTP responses.

To avoid keeping plaintext secrets in memory for too long, cache only when rotation SLAs, TTL limits, and refresh-failure behaviors are explicitly defined. If Vault issues **dynamic database credentials** with leases, use lease renewal/revocation and connection-pool lifecycle handling, distinct from KV v2 versioned secrets.

## 9. Separating Human Policies from Application Policies

**Least privilege** limits not only who can log in, but also which resources can be used after login.

The `orders-api-prod` workload policy above permitted exactly one key. For a developer team, you can provide a **separate** policy allowing only *dev* reads and *dev* metadata listing:

```hcl
# orders-dev-read.hcl (attached to an IdP user group)
path "secret/data/orders/dev/*" {
  capabilities = ["read"]
}

path "secret/metadata/orders/dev" {
  capabilities = ["list"]
}

path "secret/metadata/orders/dev/*" {
  capabilities = ["list"]
}
```

KV v2 separates `data` and `metadata` endpoints: `read` on values does not automatically grant `list` on metadata. Grant `list` only when browsing lists is required, and assess potential leakage of path/metadata names.

Administrative permissions should be further split into roles for rotation/PKI/Transit or operators:

| Identity | Typical Permissions | Permissions That Should Not Be Granted by Default |
|---|---|---|
| Software engineer | Read selected *dev* secrets; dev metadata if needed | Read prod plaintext; modify auth mounts/policies |
| Production on-call engineer | Time-bound inspection/remediation permissions per procedure | Permanent root token; bulk export of prod KV |
| `orders-api` workload | `read` exact prod API credential | Bulk `list`/`write`/`delete`; manage Vault roles |
| Certificate-issuing service | `update` PKI issue endpoint on restricted role | Modify root CA, issuer, or Vault auth configuration |
| Data-encrypting service | Required `update` on Transit encrypt/decrypt endpoints | `export`/`delete` cryptographic keys |

Never merge two identities into **one token with a combined policy** just for configuration convenience. If two applications share one service account, auditing and revocation become murky; isolate identities by application, environment, and sensitivity tier.

## 10. Token, Certificate, and Secret Lifecycles and Resilience

An auth method choice is only sustainable with an explicit **lifecycle**:

| Credential or Session Type | Lifetimes to Manage | Operational Scenarios |
|---|---|---|
| Human OIDC/LDAP login | Separate IdP session and Vault token TTL | Employee leaves group, access revocation, temporary privilege elevation |
| Kubernetes/cloud workload identity | Platform JWT/assertion/metadata credential lifetime | Pod restart, projected token rotation, identity change |
| AppRole SecretID | TTL, use count, and revocation | New instance rollout, SecretID leak, replacement bootstrap |
| TLS client certificate | `notBefore`/`notAfter`, CA trust, and revocation/rotation | Renew before expiry, cert/key rollover, CA incident |
| Vault token | TTL, renewability, explicit max TTL, revocation | Session renew/re-login, outage, policy permission changes |
| Dynamic DB secret | Lease TTL, renew/revoke | Rotate credentials and refresh connection pools before expiry |
| KV v2 secret | Versions and rotation workflow; no default renewable lease | Cache invalidation, switch to new key, retire old key |

Distinguish the **TTL of the login proof** from the **TTL of the issued Vault token**. For example, a nearly expired service-account JWT does not necessarily cause an already-issued Vault token to expire at the same instant. Vault tokens may or may not be renewable depending on token type, role settings, policies, and max TTL.

For Spring Vault, use `SessionManager` and appropriate token acquisition/renewal (e.g. `LifecycleAwareSessionManager` in compatible contexts) instead of caching one Vault token in a long-lived singleton. If service credentials fail to refresh, readiness and secret-dependent operations must surface meaningful errors; never fall back to hardcoded credentials.

When rotating a certificate used for **cert auth**, you may need to refresh the TLS client connection/SSL context so new connections present the new certificate. If a certificate is revoked, check both new connection behavior **and** still-live Vault tokens from earlier sessions. Revoking a certificate and revoking a Vault token are two distinct operations.

In multi-replica systems, prefer secret rotation with an old/new overlap window when downstream supports it, then verify all instances updated before retiring the old key.

## 11. Testing and Common Design Pitfalls

### Minimum Test Suite

1. **Identity binding:** `orders-api` Pod in the right namespace obtains a Vault token; a Pod with another service account or namespace fails login.
2. **Authorization:** Workload reads `secret/data/orders/prod/partner-api`, yet gets `403` when reading out-of-scope secrets or writing/deleting keys.
3. **Human users:** Dev-group engineers log in via OIDC/LDAP, read dev but cannot read prod; group/role changes take effect per token lifecycle policy.
4. **Separation of duties:** End users cannot use application JWTs to call Vault directly and cannot choose Vault paths via HTTP requests.
5. **Resilience:** Test expired/revoked tokens, temporary Vault unavailability, identity provider failures, and retry/re-login limits; ensure no login storms when many replicas start simultaneously.
6. **Certificate lifecycle:** If using cert auth, test valid cert, wrong CA, expired, revoked, and rollover. Verify mTLS/TLS settings do not skip certificate verification.
7. **Log security:** Zero Vault tokens, SecretIDs, client private keys, signed JWTs, or plaintext secrets in logs, traces, error messages, or metric labels.
8. **Lease/rotation:** If using dynamic secrets, prove expired credentials are no longer used via connection pools.

Integration tests use Vault alongside mocked or test IdP/Kubernetes/GCP environments. Java adapter unit tests mocking `VaultOperations` only verify data mapping and error handling; they **cannot prove** that Vault policies and auth roles in real infrastructure are correct.

### Anti-Patterns to Avoid

| Mistake | Risk | Sound Design |
|---|---|---|
| Putting a developer's Vault token into production config | Poor workload traceability; uptime tied to employee lifecycle | Dedicated workload auth for the service |
| Sharing one AppRole/SecretID across all microservices | One leak compromises multiple apps; hard to revoke per service | Dedicated role and bootstrap channel per service/environment |
| Using cloud service account with project-wide IAM role | Workload can impersonate/sign for out-of-scope accounts | Bind specific service account; least-privilege IAM permissions |
| Controller forwards end-user `X-Vault-Token` into `VaultTemplate` | Crosses authorization boundaries, leaks tokens, hard to audit | Authenticate customers at API; workload manages Vault token |
| "Using TLS" and assuming that equals Vault cert auth | Confuses transport encryption with client identity authentication | Distinguish server TLS, mTLS cert auth, and PKI issuance |
| No plan to renew certificates/SecretIDs/tokens | Outage upon expiration, or lingering stale credentials | Design TTLs, renew/re-login, rotation, and monitoring |
| Granting workload `read` on `secret/data/*` | Expands access to secrets outside its use case | Pin policies to exact keys/roles |
| Granting PKI root CA rights to an app that only issues certs | Amplifies blast radius if service is compromised | Grant only `update` on the role's issue endpoint |

## 12. Design Exercise: Choosing Identities for Three Systems

**Scenario A — Operations Team Portal.** SRE staff need to view dev configuration and occasionally inspect prod during emergencies. Choose the authentication method, group/role mapping, and permission duration. Sketch how auditing identifies *individuals* rather than using one shared admin token. Explain why a portal app might need per-user Vault identity or an explicit delegation model.

**Scenario B — Java Service on Kubernetes.** `orders-api` serves thousands of customers and needs a partner API key in Vault KV v2 plus `transit/encrypt/payment` permission. Choose the customer identity and Vault identity, write two narrow policies, propose token TTLs/session manager setup, and describe how to test denial for another service account.

**Scenario C — On-Prem Batch Job and Certificates.** A Java batch job not running on cloud/Kubernetes must automatically request an mTLS certificate via Vault PKI daily. Compare AppRole and cert auth for the **initial login step**, describe bootstrapping, where SecretID/private keys are stored, the rotation workflow, and how to avoid the circular dependency of "needing a cert to log in, yet needing to log in to get a cert."

### Decision Review Checklist

An acceptable design must answer:

- **Who is the principal?** Human, application, pipeline, Pod, or instance? Can each environment be audited separately?
- **Where does the initial proof come from?** IdP, projected token, IAM credential, SecretID, or private key? Who issues and can revoke it?
- **How does Vault validate and constrain it?** Auth mount/role, claims, audience, namespace, service account, CA, or org policy?
- **What is allowed after login?** Exact policies for KV/Transit/PKI; are negative tests in place?
- **What happens when credentials/tokens expire or leak?** Rotation, renewal, revocation, Vault/IdP outage, and recovery?
- **If the app serves different users, who enforces per-user permissions?** Service or Vault; is that boundary tested?

## 13. Official References

- [Spring Vault — Authentication methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html): creating `ClientAuthentication` and using Vault tokens via sessions.
- [Spring Cloud Vault — Authentication](https://docs.spring.io/spring-cloud-vault/reference/authentication.html): configuring Kubernetes, AppRole, and cloud/IAM auth in Spring.
- [Vault — Identity secrets engine](https://developer.hashicorp.com/vault/docs/secrets/identity): entities, aliases, groups, and Vault's identity model.
- [Vault — OIDC/JWT authentication](https://developer.hashicorp.com/vault/docs/auth/jwt): human and workload JWT/OIDC authentication.
- [Vault — Kubernetes authentication](https://developer.hashicorp.com/vault/docs/auth/kubernetes): service account binding, Kubernetes TokenReview, and roles.
- [Vault — AppRole authentication](https://developer.hashicorp.com/vault/docs/auth/approle): RoleID, SecretID, response wrapping, and bootstrap policies.
- [Vault — TLS certificate authentication](https://developer.hashicorp.com/vault/docs/auth/cert): client certificate setup and Vault cert auth.
- [Vault — PKI secrets engine](https://developer.hashicorp.com/vault/docs/secrets/pki): certificate issuance as distinct from auth methods.
- [Vault — Tokens](https://developer.hashicorp.com/vault/docs/concepts/tokens): Vault token TTL, renewal, token types, and revocation.
- [Vault — KV secrets engine, version 2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2): `data`/`metadata` paths and secret versioning.
