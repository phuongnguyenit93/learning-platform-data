# Separating Vault Login Credentials from Target Secrets

In Java applications using **Spring Vault**, two concerns are frequently mixed together: **proving the application is allowed into Vault** and **fetching the secret the application needs for business logic**. For example, `payments-api` needs a partner API key from KV v2 at `kv/payments-api/partner`. Moving that API key into Vault while hardcoding a **long-lived Vault token** in Java or a Docker image merely swaps one static secret for another—often with even broader privileges.

A proper design separates three layers: **initial identity proof** (bootstrap credential), **the Vault token issued after authentication**, and **the business secret** retrieved from a secrets engine. Each layer has a different issuer, purpose, scope, and lifecycle. Spring Vault helps the application manage login and API calls through `ClientAuthentication`, `SessionManager`, and `VaultTemplate`, while trust boundaries must be designed across the workload, Vault auth role, and policies.

This lesson belongs to the **Authentication Foundations** chapter and focuses on separating these three layers across design, code, configuration, authorization, operations, and testing, while connecting them to KV secrets, Transit encryption, PKI, and dynamic leases.

## 1. Three Secret Layers with Distinct Roles

Suppose `payments-api` runs in Kubernetes namespace `production` and must retrieve an API key to call a payment partner.

| Layer | Question it answers | Example | Primary owner |
|---|---|---|---|
| **Initial proof** (*bootstrap credential*) | How does Vault know the caller is the right workload? | Projected Kubernetes ServiceAccount JWT | Issued by Kubernetes; verified by Vault Kubernetes auth |
| **Vault token** (*session credential*) | What authenticates subsequent requests to Vault? | Token issued by `auth/kubernetes/login` | Issued by Vault; managed by Spring Vault session manager/Agent per design |
| **Business secret** (*target secret*) | What data does the application need to do its job? | `apiKey` at KV v2 `kv/payments-api/partner` | Stored by KV secrets engine; readable per policy |

With AppRole login, the bootstrap credential changes to **RoleID + SecretID**; with cloud IAM, it is cloud identity proof; with Vault Agent auto-auth, Agent can handle the first two stages and hand a token to the app. **The three-layer separation remains unchanged.**

```mermaid
flowchart TD
    I["Platform issues workload identity"] --> B["Bootstrap credential: JWT / IAM / SecretID / cert"]
    B --> A["Vault auth method verifies"]
    A --> T["Vault token with TTL and policies"]
    T --> S["Spring Vault SessionManager"]
    S --> V["VaultTemplate / VaultOperations"]
    V --> P{"Policy allows API path?"}
    P -->|Yes| K["KV / Transit / PKI / Dynamic secrets"]
    P -->|No| D["Vault denies"]
    K --> X["Secret or business output"]
```

**Vault login credentials are not business secrets.** Both may be sensitive strings, yet they are never interchangeable. A Kubernetes JWT is not a Vault token; a Vault token is not a partner API key; a partner API key grants no right to log in to Vault.

### Comparing Boundaries

| Property | Bootstrap credential | Vault token | Target secret |
|---|---|---|---|
| Issuer | Kubernetes/IAM/CI/provisioning/CA | Vault auth method or token provisioning | KV, database, PKI, or other engine |
| Purpose | Obtain a Vault token | Authenticate requests to Vault | Call partner, connect to DB, run business logic |
| Where it is sent | Auth login endpoint / identity attestation | `X-Vault-Token` header on Vault APIs | Target system or internal use; never sent to auth endpoints |
| Governing controls | Auth role, claims, audience, TTL, identity binding | Vault policies, token TTL, revocation | Target system rules, engine lease/certificate validity |
| How it changes | Workload identity/provisioning rotation | Renew, re-login, or re-issuance | Secret rotation or dynamic engine issuance |
| Impact if leaked | Can obtain Vault tokens while still valid | Can call Vault APIs permitted by policy | Can use credential against target system per its scope |

One layer expiring **does not mean** the other two expire immediately. Still, they can **depend on one another**: revoking a Vault token can trigger revocation of dynamic leases issued under that token.

## 2. The Secret Zero Problem: Avoiding Circular Dependencies

If an application needs a credential to read from Vault, that first credential must have a **source of trust outside that secret-reading flow**.

**Design with a circular dependency:**

```text
payments-api needs to fetch API key from KV
  -> Reading KV requires a Vault token
    -> Getting a Vault token requires reading the token from KV itself
      -> Back to "reading KV requires a Vault token"
```

Another variant also fails to solve the problem: the application hardcodes a root token and uses it to read another Vault token from KV. That merely moves where the secret is kept while inflating the privileges of the initial credential.

**Design with a clear starting point:**

```mermaid
sequenceDiagram
    participant K as Kubernetes
    participant J as payments-api
    participant A as Vault Kubernetes auth
    participant Q as Vault KV v2
    participant P as Payment partner
    K-->>J: ServiceAccount JWT with matching audience
    J->>A: Log in with role + JWT
    A-->>J: Vault token with TTL and policies
    J->>Q: Read kv/data/payments-api/partner with Vault token
    Q-->>J: Partner API key per policy
    J->>P: Call partner with partner API key
```

This chain makes everything explicit:

1. **Kubernetes** attests to the workload; the application does not simply claim to be `payments-api` and get trusted.
2. **Vault** verifies the identity and role bindings, then issues a Vault token with scoped permissions.
3. **Vault KV** returns the secret only if the token has `read` on the exact API path.
4. **The payment partner** receives the business credential; it has no reason to ever see the Pod's JWT or Vault token.

A hallmark of a sound design is being able to explain **who issues, who holds, who verifies, who rotates, and who revokes** at every step without using a downstream secret to bootstrap an upstream step.

## 3. Separating the Authentication Path from the Secret-Reading Path

HashiCorp Vault hosts many mounts, among which **auth method mounts** and **secrets engine mounts** are two distinct categories.

Example:

```text
POST /v1/auth/k8s-prod/login
     \__________________/
       Auth mount: "k8s-prod" (type: kubernetes)
       Request: role + Kubernetes JWT
       Response: Vault token

GET  /v1/kv/data/payments-api/partner
     \______________________________/
       Secrets mount: "kv" (type: KV v2)
       Request: Vault token in X-Vault-Token
       Response: secret permitted by policy
```

Do not treat `kv/data/...` as an auth mount path, and do not treat `auth/k8s-prod/role/payments-api` as a path for reading an API key. Administrators can rename both mount types independently, while their responsibilities remain separate.

| Component | Example | Why are they different? |
|---|---|---|
| Auth method type | `kubernetes` | Mechanism Vault uses to verify the JWT |
| Auth mount path | `k8s-prod` | Auth method instance at `auth/k8s-prod` |
| Auth role | `payments-api` | Which ServiceAccount/namespace/audience is accepted |
| Token policy | `payments-partner-read` | Which API paths are allowed |
| Secrets engine mount | `kv` | Engine storing and returning secrets |
| Target secret path | `payments-api/partner` | Logical key inside KV |
| KV v2 API path | `kv/data/payments-api/partner` | Actual path requiring `read` in policy |

**Roles are not policies.** A role attaches policies to an issued token, whereas policies determine which endpoints that token may read, write, list, or invoke. A token that logged in successfully can still receive `403` on an unauthorized KV path.

## 4. Trust Boundaries When the Application Uses the Target Secret

Separating the three layers also establishes clean access boundaries across systems.

```mermaid
flowchart LR
    subgraph Runtime["Runtime: Kubernetes"]
        SA["ServiceAccount JWT"]
        APP["Java application"]
        SA --> APP
    end
    subgraph Vault["HashiCorp Vault"]
        AUTH["Auth role and token issuance"]
        POL["Token policy"]
        KV["KV v2: partner key"]
        AUTH --> POL
        POL --> KV
    end
    subgraph Partner["Partner system"]
        API["Payment API"]
    end
    APP -->|Log in with JWT| AUTH
    APP -->|Vault token + read| KV
    KV -->|Secret payload| APP
    APP -->|Partner API key| API
```

Reading a secret via Vault **does not make that secret safe to leave unprotected afterward**. Once returned to the Java process, the API key resides in application memory. It can leak via logs, traces, serialized exceptions, HTTP responses, debug endpoints, or heap dumps.

Conversely, leaking the partner API key **should not automatically allow an attacker to read other secrets in Vault**, because the API key is not a Vault token. That is the design benefit of **authorization scoping and blast-radius reduction**. However, if an attacker gains full control over the process or Pod holding both the JWT and Vault token, they can abuse any credentials still valid there; layer separation limits privilege scope rather than making a compromised process unconditionally safe.

### Never Mix System Inputs

- Vault tokens are used only to authenticate to **Vault APIs**, never sent in requests to the payment partner.
- Partner API keys are used only per the **partner API** contract, never used as Vault login proof.
- Kubernetes ServiceAccount JWTs are used only with the auth method/verifier accepting that audience, never placed in `X-Vault-Token`.
- SecretIDs are used to **log in to AppRole**, never passed to `VaultTemplate.read()`.
- Client certificate private keys prove possession in mTLS and should never be sent verbatim to a business endpoint.

## 5. Reference Design: Kubernetes Workload Reading an API Key from KV v2

Assumptions:

- The `payments-api` application runs in namespace `production` under ServiceAccount `payments-api`.
- Vault auth method type `kubernetes` is mounted at `auth/k8s-prod` with **TokenReview/Kubernetes connectivity already configured**.
- KV v2 is mounted at `kv`; the logical secret is `payments-api/partner`.
- The application only needs to read the secret; it needs no permission to write, list the entire KV store, or issue Vault tokens to others.

### 5.1. Provide a Workload Identity Instead of a Hardcoded Vault Token

The YAML below is an excerpt of `spec.template.spec` inside a Deployment, not a standalone Deployment manifest:

```yaml
serviceAccountName: payments-api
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
  - name: payments-api
    image: registry.example.invalid/payments-api:1.0
    volumeMounts:
      - name: vault-jwt
        mountPath: /var/run/secrets/vault-identity
        readOnly: true
```

Kubernetes issues and rotates the JWT inside the volume. `audience=vault` must match the Vault role constraint. The JWT in this file is the **bootstrap credential**, not the partner API key and not the post-login Vault token.

### 5.2. Vault Auth Role Binding Identity to a Narrow Policy

The Vault administrator creates a policy for the application:

```hcl
# KV v2 mount: "kv"; logical key: "payments-api/partner".
path "kv/data/payments-api/partner" {
  capabilities = ["read"]
}
```

After creating policy `payments-partner-read`, the administrator creates the role under **the exact auth mount**:

```bash
vault write auth/k8s-prod/role/payments-api \
  bound_service_account_names=payments-api \
  bound_service_account_namespaces=production \
  audience=vault \
  policies=payments-partner-read \
  ttl=15m
```

This example assumes Vault Kubernetes auth is enabled and configured to verify tokens. Naming the role `payments-api` to match the ServiceAccount aids readability but is not mandatory; Vault trusts **verified bindings**, not coincidental name matching.

Do not grant overly broad policies:

```hcl
# Overly broad example; DO NOT use for an application reading a single key.
path "kv/data/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}
```

A token used to fetch a partner API key does not need mount admin rights, token creation rights, or access to other teams' secrets. KV v2 `list` capability belongs on a separate metadata API path; do not add `list` just because you are reading a key.

### 5.3. Spring Cloud Vault Config Without Target Secrets

For a Spring Boot application using a compatible **Spring Cloud Vault** dependency:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      authentication: KUBERNETES
      kubernetes:
        kubernetes-path: k8s-prod
        role: payments-api
        service-account-token-file: /var/run/secrets/vault-identity/token
```

These properties instruct the client **how to log in**: endpoint, auth method, mount path, role, and JWT file. They contain neither the partner API key nor a Vault token.

**Note:** `spring.cloud.vault.*` properties take effect only when Spring Cloud Vault integration is properly configured. An application depending solely on `spring-vault-core` must provide `ClientAuthentication`, `SessionManager`, and `VaultTemplate` (or equivalent beans/configuration) itself. If the application needs to import secrets as Spring Boot properties at startup, configure Spring Cloud Vault's Config Data/bootstrap mechanism for your version; configuring auth does not automatically expose every KV key as a property.

The connection to Vault requires **TLS verifying both CA and hostname**. Never disable TLS verification to work around login errors. Grant read permission on the token volume only to the workload, and never put JWTs, tokens, or secrets into config logs.

### 5.4. Fetching the Target Secret with `VaultOperations`

Once `VaultOperations` has a valid session, the business layer simply reads the policy-permitted API path:

```java
import java.util.Map;
import java.util.Optional;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

public final class PartnerApiKeyReader {
    private final VaultOperations vault;

    public PartnerApiKeyReader(VaultOperations vault) {
        this.vault = vault;
    }

    public Optional<String> readApiKey() {
        // KV v2 API path, distinct from the auth login path.
        VaultResponse response = vault.read("kv/data/payments-api/partner");
        if (response == null || response.getData() == null) {
            return Optional.empty();
        }

        // KV v2 wraps secret data inside the "data" field.
        Object payload = response.getData().get("data");
        if (!(payload instanceof Map<?, ?> values)) {
            throw new IllegalStateException("Unexpected Vault KV v2 payload");
        }

        Object key = values.get("apiKey");
        return key instanceof String value
                ? Optional.of(value)
                : Optional.empty();
    }
}
```

The example uses Java 17+ syntax and illustrates the KV v2 JSON response; real projects can use Spring Vault's `VaultKeyValueOperations`/`opsForKeyValue` APIs to avoid manually unwrapping `data`. The `apiKey` value is assumed to reside in KV and must never be hardcoded.

This class knows nothing about Kubernetes JWTs, auth mounts, or SecretIDs. It depends only on a configured `VaultOperations`. **This is code-level separation**: switching login from Kubernetes to AppRole or Agent requires no rewrite of the partner API key extraction logic.

#### Considerations When Reading Secrets

- Decide explicitly: if the key is missing, should startup/readiness fail, report degraded status, or follow an approved business fallback—never silently substitute a hardcoded value.
- Never log `response.getData()`, API keys, or credential details inside exceptions.
- If caching data to reduce Vault calls, define a clear refresh/rotation policy. Caching must never extend indefinitely simply because Vault is temporarily unreachable.
- Add structural validation checks and handle rotated secrets before passing them to the partner client.

## 6. Do Not Let the Business Layer Log In to Vault Directly

An anti-pattern is having a controller or service grab the JWT, send a login request, extract the Vault token, and then read KV on every partner API call. This couples business logic to the auth method, mints excessive tokens, and adds load to Vault.

```mermaid
flowchart LR
    APP["PaymentService"] --> READER["PartnerApiKeyReader"]
    READER --> VO["VaultOperations"]
    VO --> SM["SessionManager"]
    SM --> CA["ClientAuthentication"]
    CA --> VAULT["Vault auth method"]
    VO --> KV["Vault KV v2"]
```

Recommended boundaries:

| Application layer | What it may know | What it must not need to know |
|---|---|---|
| `PaymentService` | Customers, transactions, partner client interface | JWT, Vault token, auth mount, SecretID |
| `PartnerApiKeyReader` | Logical secret/API path and data mapping | How Vault login works or token issuance permissions |
| `VaultOperations`/`VaultTemplate` | Vault APIs, request/response | Business meaning of the API key |
| `SessionManager` | Session token, renewal/re-login per configuration | Transaction data or partner API details |
| `ClientAuthentication` | Workload credential and login protocol | Partner API key value |

If code has to invoke `ClientAuthentication.login()` directly before **every** KV read, revisit the session design. `SimpleSessionManager` can retain a token without scheduling renewals. `LifecycleAwareSessionManager` can track TTL/renew/re-login depending on auth method and configuration. Neither replaces Vault policies.

## 7. When Using AppRole or Vault Agent?

Not every environment has Kubernetes workload identity. Secret separation still applies when using other login mechanisms.

### AppRole: Separating SecretID from Business Secrets

On legacy VMs with a provisioning service, `RoleID` and **`SecretID`** can be delivered over a secure channel so Java logs in at `auth/approle-jobs/login`.

```text
Provisioning service
    └─ RoleID + SecretID issued to the exact VM/job
       └─ AppRole login -> Vault token
          └─ Vault KV v2 -> partner API key
```

- `RoleID` and `SecretID` are **authentication method credentials**, not the partner API key.
- `SecretID` needs a TTL, use limits where appropriate, file/runtime protection, and a trustworthy provisioning channel.
- If the `SecretID` runs out of uses or hits its TTL, future re-logins will fail even though `apiKey` in KV has not changed.
- Never store the `SecretID` **solely** in KV when the application needs that exact `SecretID` to log in.
- If using response wrapping to distribute SecretIDs, secure the delivery path, keep wrapping TTL short, and unwrap safely; response wrapping alone does not verify the recipient is the right workload.

### Vault Agent: Separating Token Sinks from Secret Templates

Vault Agent can perform **auto-auth** using JWT/AppRole/cloud identity, manage tokens, and write to a **token sink**. Additionally, Agent can **render business secrets** from Vault into files via templates when configured.

The two files have different meanings:

```text
/run/vault/
  agent-token            # Vault token (for the app to call Vault APIs if needed)
  partner-credentials    # Rendered API key/secret, for the app's business logic
```

If the application only consumes `partner-credentials` rendered by Agent and never calls Vault APIs directly, it may **not need to hold a Vault token at all**. If it also uses `VaultTemplate` to call Transit/PKI/KV, design a dedicated token intake path; merely rendering a secret via template does not authenticate `VaultTemplate`.

Distinguish clearly:

1. **Credential for Agent login**: ServiceAccount JWT, AppRole SecretID, or another identity source.
2. **Vault token written by Agent to sink**: credential for calling Vault APIs.
3. **Secret rendered by Agent from KV**: data consumed by the app, such as the partner API key.

Agent may renew **the same token** or re-authenticate and write a **new** token to the sink. A `TokenAuthentication` instance initialized in memory with token A **does not automatically switch to token B** just because the sink file changed. You need a reload/session-swap mechanism or controlled restart, plus **one designated lifecycle owner** so Agent and Java never conflict.

## 8. Separate Lifecycles for Login Credentials, Tokens, and Business Secrets

Separation is more than storing three values in three places. It requires managing three (or even four) distinct lifecycles.

| Lifecycle | Who manages it? | Common events | Impact on the system |
|---|---|---|---|
| **Workload JWT/SecretID/cert** | Kubernetes, IAM, CI, provisioning, PKI | Rotate, expired, revoked, audience changed | Vault re-login may fail |
| **Vault token** | Vault + `SessionManager` or Agent | Renew, max TTL, revoked, re-login | Subsequent Vault requests may be denied |
| **Partner API key in KV** | Secret owner / partner team | Key rotated, revoked at partner | Partner calls fail if app still uses the old key |
| **Dynamic secret lease** (if used) | Vault secrets engine, lease lifecycle mechanism | Renew/revoke/expire | Dynamic credentials (e.g. DB) can become invalid |
| **PKI certificate validity** (if used) | PKI/CA and application | NotAfter, revoke, renew/re-issue | Certificate becomes unusable even if Vault token is still valid |

Example:

```text
09:00 Kubernetes issues JWT with audience=vault, 10-minute lifetime
09:00 Vault issues service token with 15-minute TTL
09:01 payments-api reads partner API key from KV
09:08 Kubernetes rotates JWT (existing Vault token may remain valid)
09:12 Spring Vault renews token, if Vault permits
09:30 Partner revokes old API key and puts new key in KV
       -> App must refresh target secret; renewing Vault token does not change the API key
```

This is an illustrative timeline. Actual TTLs, renewal behavior, and rotation timing vary by environment. Key point: **renewing a Vault token does not automatically refresh a cached API key**, and **updating an API key in KV does not automatically expire a Vault token**.

For dynamic database credentials, the issued token and secret lease must be managed separately. Revoking a Vault token can cascade-revoke dependent leases, so never assume a dynamic secret survives to its full initial TTL if the parent token that created it is revoked.

### Two Caches That Must Never Be Conflated

- **Token cache** lives in Spring Vault/Agent's session layer to avoid logging in on every request.
- **Business secret cache** holds the API key, DB credential, or certificate for business use, with its own refresh strategy tied to rotation or lease duration.

An application with a healthy token cache can still send a **revoked partner API key** if its business secret cache is never refreshed. Conversely, an application holding a usable partner API key may still fail Vault calls if its Vault token expires.

## 9. Scoping Permissions So Leaking One Secret Does Not Open All Secrets

Granting `payments-api` a token with `read` across all of `kv/data/*` allows anyone who steals that Vault token to read other applications' secrets. Restricting the token strictly to `kv/data/payments-api/partner` keeps the blast radius narrow.

Comparison:

| Design | If the Vault token leaks | If the partner API key leaks |
|---|---|---|
| Root token / overly broad policy | Can read or manipulate many Vault resources | Key remains usable at the partner |
| Token reading only `kv/data/payments-api/partner` | Can re-read only that key while the token remains valid | Impacts only the scope the partner grants that key |
| Workload identity + short token TTL + narrow policy + key rotation | Bounded by TTL and policy; revocable and rotatable | Business key can be independently revoked/rotated at the partner |

**Do not equate policy protection with protection after retrieval:** once the application reads and holds the key in memory, revoking the Vault token prevents re-reading KV yet does not invalidate **the key at the partner**. To stop abuse of a leaked business key, revoke and rotate **the business key** in the system that owns it.

Authorization principles:

1. Each application and environment uses its own identity and auth role whenever practical.
2. Roles attach minimal token policies scoped to **the exact API paths** of the secrets engine.
3. A KV-reading app needs no rights to mint tokens, manage policies, administer auth mounts, or issue arbitrary certificates.
4. When Transit is needed, grant `update` only on the specific `transit/encrypt/<key>`/`transit/decrypt/<key>` endpoints required; holding a valid Vault token does not grant Transit access automatically.
5. When PKI is needed, restrict to `pki/issue/<role>` and authorized PKI roles; auth roles and PKI issuance roles are distinct objects.

## 10. Separating Technical Config from Secret Data in Spring Boot

An application configuration can contain:

```yaml
# application.yml: contains connection and authentication setup only.
spring:
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      authentication: KUBERNETES
      kubernetes:
        kubernetes-path: k8s-prod
        role: payments-api
        service-account-token-file: /var/run/secrets/vault-identity/token

partner:
  # This is the logical key name, NOT the API key value.
  secret-path: payments-api/partner
```

Do **not** mix the following values into source/`application.yml`:

```yaml
# Anti-pattern example: DO NOT commit real values for these fields into Git.
spring:
  cloud:
    vault:
      authentication: TOKEN
      token: DO_NOT_COMMIT_REAL_VAULT_TOKEN

partner:
  api-key: DO_NOT_COMMIT_REAL_PARTNER_KEY
```

Another trap to avoid is using **Vault-backed Config Data/PropertySources** as the *sole* source for the credential needed to **log in to Vault itself**. If a token or SecretID can only be obtained after accessing Vault, a secret-zero circular dependency emerges. Start from an external identity/provisioning source, then load business configuration from Vault.

With Spring Cloud Vault, exposing a KV secret as an `Environment` property is a bootstrap-time configuration integration. It still requires independent authentication before reading KV, and does not automatically rotate values already cached or injected into beans later on. Verify config refresh/reload behavior for your exact version and setup.

## 11. Common Anti-Patterns and Fixes

| Anti-pattern | Why it is risky | Recommended design |
|---|---|---|
| Storing a Vault root token in a Docker image to read a partner key | Root token has sweeping privileges, is hard to rotate, and leaks via images | Dedicated workload identity/role with `read` only on the exact path |
| Storing an AppRole SecretID inside the same KV that requires it to read | Circular dependency with no initial credential | Provision SecretID outside Vault login or switch auth methods |
| Passing a Kubernetes JWT into `TokenAuthentication` | A JWT is not a Vault token | `KubernetesAuthentication` or suitable JWT auth |
| Sharing one Vault token across multiple services | Hard to audit, large blast radius, tangled lifecycles | Per-workload tokens, auth roles, and narrow policies |
| Returning raw `VaultResponse` in an app's HTTP response | Can leak full secret payloads to clients | Map only needed fields; keep secrets internal |
| Logging `VaultToken.getToken()` or `response.getData()` | Exposes both tokens and business secrets | Log error codes, sanitized paths, and lifecycle events—never payloads |
| Assuming renewing the token updates the partner key | Token lifecycle differs from secret rotation | Refresh keys separately with rotation and old-key revocation |
| Granting `kv/data/*` because reading one key gave `403` | Hides path/policy bugs and over-provisions access | Check KV v2 mount and `read` on the exact API path |
| Sending a Vault token to call the partner API | Leaks internal Vault credentials externally | Send only the partner API key to the partner |
| Falling back to a hardcoded key in code when Vault is unavailable | Creates an unmanaged, eternal backdoor secret | Use an approved availability/cache policy or fail safely |

### Review Shared Caches Carefully

If multiple applications or tenants share a cache holding API keys, cache access controls can bypass boundaries enforced in Vault. Vault policies apply **only before the secret is returned**; any copy stored outside Vault needs its own access control.

Also distinguish a server-configured *secret path* from a *secret path* supplied by an API caller. Never let external clients pick arbitrary Vault paths fetched by a backend holding a broadly privileged token. For multi-tenant setups, validate and map tenants/paths explicitly instead of concatenating request strings.

## 12. Detecting Errors at the Right Boundary

A Vault `403` cannot be diagnosed accurately without knowing **whether it failed during login or during secret reading**.

| Symptom | Failure boundary | What to check first? |
|---|---|---|
| Cannot read JWT/SecretID from volume | Bootstrap credential delivery | Mount, path, file permissions, readiness, and rotation |
| `auth/k8s-prod/login` rejected | Workload identity -> Vault auth | Audience, ServiceAccount, namespace, role, TokenReview, and auth mount |
| Login succeeds, KV read gets `403` | Vault token -> policy/secret path | Token policies, `kv/data/...`, namespace, and capabilities |
| KV read returns data, yet `apiKey` is missing | Secret payload -> Java mapping | Path, KV v2 structure, key version, and schema |
| Partner API returns `401`/`403` | Business secret -> partner system | Rotated/revoked API key, scopes, partner endpoint; do not blame Vault login |
| Works for 15 minutes, then Vault APIs fail | Vault token lifecycle | TTL, renew/re-login, token type, whether bootstrap credential is still valid |
| Vault API succeeds, yet partner still rejects | Business secret lifecycle | Secret cache, key rotated or revoked on the partner side |
| TLS handshake fails | Client -> Vault channel | CA, truststore, hostname, and endpoint; never disable TLS verification |

**Three easily distinguished debugging states:**

- **Unauthenticated:** Vault rejected login due to invalid identity/credential.
- **Authenticated but unauthorized:** login yielded a token, yet policy forbids reading the target API path.
- **Authorized to read, but business secret is wrong/expired:** Vault returned the key cleanly, yet the partner rejected it. Fix at the target secret source.

Never place JWTs, Vault tokens, SecretIDs, API keys, private keys, or raw HTTP login bodies into logs, traces, or test reports. Record login/renewal success and failure counts, latency, non-sensitive auth mount/role labels, statuses, and categorized target API errors.

## 13. Operating When Vault or the Identity Source Fails

To stay resilient while preserving secret boundaries:

1. **Choose startup behavior when a target secret is missing.** If the API key is mandatory for safe operation, fail startup/readiness. If only one feature depends on it, mark that feature unavailable by design.
2. **Classify errors before retrying.** Network timeouts or Vault unavailability warrant bounded retries with backoff; invalid roles, mismatched JWT audiences, or missing policies will never succeed with infinite retries.
3. **Never fall back to a Vault root token or hardcoded API key.** That nullifies least privilege and rotation lifecycles.
4. **If caching keys to survive Vault outages**, define maximum cache age, rotation/revocation event handling, access scope, and behavior when validity can no longer be verified. Never promise a revoked key remains valid merely because it is cached.
5. **Manage shutdown/revocation by owner.** Session tokens managed by Spring Vault differ from pre-supplied Agent/provisioning tokens. Never assume shutdown always revokes every token.
6. **Test token A -> B and secret X -> Y rotations independently.** Changing the Vault token does not necessarily change the API key, and changing the API key does not change the Vault token.

If the application also uses dynamic DB credentials, manage lease lifecycles separately. With Transit, `transit/encrypt` succeeding does not mean a business key in KV was refreshed. With PKI, certificates carry independent validity dates and issue/revoke workflows.

## 14. Testing Separation in Spring Vault

Meaningful tests verify each boundary **independently**, rather than only checking "the app can read a key using a root token".

### Integration Test Matrix

| Case | Setup | Expected result |
|---|---|---|
| Valid identity + valid policy | Valid JWT, dedicated role, `read` policy on one key | Login succeeds; reading the right key succeeds |
| Wrong identity | JWT from another ServiceAccount or wrong audience | Login fails before touching KV |
| Valid identity + missing policy | Login succeeds, then calls another team's key | Vault rejects at the target API |
| Vault token expires | Short TTL on test Vault instance, controlled disabled/capped renewal | Session renews/re-logins or reports expected error |
| Secret rotates while token stays same | Write new version of `apiKey` in test KV | Reader/refresh layer picks up the new version per contract |
| Token rotates while secret stays same | Agent/provisioning swaps token A to B | App picks up B via reload mechanism and still reads the same key |
| Temporary Vault outage | Cut network to test Vault | Never switches to hardcoded secret; bounded retries |
| Partner rejects revoked key | Mock partner returns `401` for old key | System distinguishes target-credential error from Vault auth error |
| Invalid KV schema | Payload lacks `data.apiKey` | Handles missing key cleanly without logging full payload |
| Wrong credential passed | Pass Kubernetes JWT as a Vault token | Vault API rejects; does not mistake JWT for a logged-in token |

### Unit Testing Mapping Without a Live Vault Instance

Secret mapping can be separated from `VaultOperations` for easier testing. Java 17/JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Map;

import org.junit.jupiter.api.Test;

class PartnerSecretMappingTest {

    static String requireApiKey(Map<String, ?> payload) {
        Object key = payload.get("apiKey");
        if (!(key instanceof String value) || value.isBlank()) {
            throw new IllegalArgumentException("Missing partner API key");
        }
        return value;
    }

    @Test
    void mapsOnlyTheTargetField() {
        Map<String, Object> kvData = Map.of(
                "apiKey", "fake-test-key",
                "unrelatedSecret", "do-not-expose");
        assertEquals("fake-test-key", requireApiKey(kvData));
    }

    @Test
    void reportsMissingKeyWithoutLoggingPayload() {
        assertThrows(IllegalArgumentException.class,
                () -> requireApiKey(Map.of("other", "value")));
    }
}
```

This test proves only that Java reads the expected field; it **does not test Vault auth or Vault policies**. Integration tests require an isolated Vault instance with minimal auth method, role, and policy. Never put real credentials in test fixtures.

## 15. Practice Lab: Designing the Flow for `billing-api`

**Scenario:** `billing-api` runs in Kubernetes namespace `billing-prod`. It needs:

- A partner API key at KV v2 `kv/billing-api/processor`;
- Sensitive-data encryption via Transit key `billing-data`;
- Occasional client certificates from PKI role `billing-client`.

The operations team wants all tokens and partner API keys removed from Git and images. Vault integrates Kubernetes auth at mount `auth/k8s-billing`. The app runs continuously and must handle both JWT changes and partner secret rotation.

### Tasks

1. Classify **bootstrap credential, Vault token, partner API key, Transit output, and PKI certificate** across their proper boundaries.
2. Select a bootstrap identity source and design a role accepting only the exact ServiceAccount, namespace, and audience.
3. Write the minimal policy for all three API paths: KV v2 read, Transit encrypt, and PKI issue. Explain why other permissions are unnecessary.
4. Identify the two distinct refresh cycles: Vault token vs. partner API key.
5. Describe what happens if the Vault token is revoked while the application still holds the partner API key in memory.
6. Propose one rejected-login case, one rejected-policy case, and one revoked-partner-key case for testing.

### Reference Solution

**Layering:**

```text
Kubernetes ServiceAccount JWT
    -> Vault Kubernetes auth (role billing-api)
        -> Vault token (billing-api policies)
            -> KV v2: partner API key
            -> Transit encrypt: ciphertext
            -> PKI issue: client certificate and private key from response
```

A PKI-issued certificate/key is also a **sensitive output requiring protection**; it must not be used as a "Vault login credential" unless the system explicitly configures separate cert auth for that certificate. Transit ciphertext is an encryption API result; Transit key lifecycles and encrypt/decrypt permissions are managed by Vault separately from login lifecycles.

**Example policy** (assuming exact secrets mount names `kv`, `transit`, and `pki`):

```hcl
path "kv/data/billing-api/processor" {
  capabilities = ["read"]
}

path "transit/encrypt/billing-data" {
  capabilities = ["update"]
}

path "pki/issue/billing-client" {
  capabilities = ["update"]
}
```

This policy **permits only the operations specified in the prompt**. If the application later needs decrypt, metadata reads, or explicit lease renewal, evaluate requirements and add permissions for those exact API paths instead of `transit/*`, `pki/*`, or `kv/data/*`.

**Lifecycles:** Kubernetes rotates the JWT; Spring Vault/Agent manages the token; the partner API key rotates per the partner system and KV. If the Vault token is revoked, the application loses the ability to make further Vault calls until it obtains a new valid token. **The already-read API key may remain usable** at the partner until the partner revokes it; invalidating a leaked key requires revoking it at the partner, not just revoking the Vault token.

**Testing:** a JWT from another ServiceAccount is rejected by the auth role; a valid token reading `kv/data/other-team/key` is rejected by policy; a mock partner rejects the old key even when Vault login and KV reads succeed.

### Design Review Checklist

- [ ] A trustworthy workload identity root and initial credential delivery channel exist.
- [ ] Vault tokens are never hardcoded in source, images, artifacts, or HTTP responses.
- [ ] Target secrets never appear in login logic or source config files.
- [ ] Auth mount/role and secrets engine mount/path are clearly separated.
- [ ] Token policies restrict access to only required KV, Transit, and PKI operations.
- [ ] Java separates `ClientAuthentication`/`SessionManager` logic from business readers/services.
- [ ] TTL/renew/re-login and target secret rotation have clear owners.
- [ ] Negative tests exist for auth, authorization, schema, and target-system credentials.
- [ ] Logs/metrics contain no JWTs, tokens, partner API keys, or private keys.

## 16. Self-Check Questions

1. Why should a partner API key never simultaneously serve as a Vault login credential?
2. How do a Kubernetes JWT, a Vault token, and a KV v2 secret differ in issuer, target endpoint, and TTL?
3. If an application stores its Vault token inside the very KV store it needs that token to read, where does the circular dependency arise?
4. How do role `payments-api` and policy `payments-partner-read` perform two distinct jobs?
5. Why does a successful login not guarantee permission to read `kv/data/other-team/key`?
6. If `VaultTemplate` reads the API key successfully yet the partner returns `401`, which step should you check first?
7. Why doesn't `LifecycleAwareSessionManager` renewing the Vault token automatically update the `apiKey` value in a business cache?
8. When a Vault token is revoked, is the API key the application read earlier automatically revoked at the partner?
9. When using Vault Agent, how does a token sink differ from a secret template file in content and purpose?
10. Why shouldn't the token for `billing-api` have full read access to KV, decrypt on all Transit keys, and issue on all PKI roles?
11. What is the difference between a unit test mapping KV payloads and an integration test verifying auth/authorization against live Vault?
12. If a server runs in Kubernetes with its own ServiceAccount, why is a static Vault token inside a Kubernetes Secret usually unnecessary?

**Key takeaway:** Separate **the credential used to request Vault access**, **the Vault token used to call APIs**, and **the secret the application actually needs** into three distinct responsibilities. A secure system does not stop at putting secrets into Vault—it ensures **the path to fetch secrets has a root of trust, tokens carry least privilege, each credential's lifecycle is managed independently, and errors are classified at the right boundary**.

## References

- [Spring Vault — Authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html): `ClientAuthentication`, token/session lifecycle, and auth methods.
- [Spring Vault — VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/vault-template.html): Vault operations client and Spring Vault APIs.
- [Spring Cloud Vault — Authentication](https://docs.spring.io/spring-cloud-vault/reference/authentication.html): Kubernetes/AppRole/Token/JWT configuration.
- [HashiCorp Vault — Auth Methods](https://developer.hashicorp.com/vault/docs/auth): login methods and token issuance.
- [HashiCorp Vault — Policies](https://developer.hashicorp.com/vault/docs/concepts/policies): capabilities and API paths.
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2): `/data/` paths and response structure.
- [HashiCorp Vault — Token Concepts](https://developer.hashicorp.com/vault/docs/concepts/tokens): TTL, renewal, token types, and revocation.
- [HashiCorp Vault — Vault Agent Auto-Auth](https://developer.hashicorp.com/vault/docs/agent-and-proxy/autoauth): token sinks and auto-auth.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): projected JWTs and workload identity.
