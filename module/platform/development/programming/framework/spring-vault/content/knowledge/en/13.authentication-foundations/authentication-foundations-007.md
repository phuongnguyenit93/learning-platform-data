# Supplying Authentication Configuration Outside Source Code

In a Java application using **Spring Vault** to access HashiCorp Vault, developers are often tempted to place login details into `application.yml`, Java code, or Docker images for quick local testing. When those values are **Vault tokens**, **AppRole SecretIDs**, **Kubernetes/JWT tokens**, or certificate private keys, this shortcut easily leaks sensitive material into Git, CI/CD artifacts, container image layers, logs, or shared config files.

**Externalized authentication configuration** lets the **application runtime platform** supply credentials at deployment or runtime. Spring Vault obtains the credential from a controlled source, performs authentication if needed, receives a Vault token, and uses `SessionManager`/`VaultTemplate` to access KV secrets, Transit encryption, PKI, or other APIs within the token's policy.

This lesson belongs to the **Authentication Foundations** chapter and answers three questions:

1. Which **types of information** belong in normal application configuration, and which must arrive through credential-protection channels?
2. Which **credential delivery channels** exist for Java/Spring Boot, and how do they connect to `ClientAuthentication`?
3. When a credential changes or expires, how do you ensure the application **actually picks up the new value** without creating a circular dependency on Vault itself?

> **Scope:** This lesson focuses on the initial credential intake point and Spring Vault/Spring Cloud Vault runtime configuration. Where KV data lives or how dynamic secret leases are renewed happens after authentication. Putting a secret inside Vault does not solve how the application **logs in to Vault the first time**.

## 1. The Nature of Externalized Configuration

**Externalized configuration** means the application reads configuration values from a source supplied **at runtime or deployment time**, instead of hardcoding them in Java classes. Sources can include:

- Environment variables or JVM system properties injected by the runtime;
- Configuration files mounted into containers/VMs with restricted permissions;
- Kubernetes Secret volumes or projected ServiceAccount tokens;
- Credentials written by Vault Agent to a sink file or delivered through another integration contract;
- Cloud workload identity mechanisms such as managed identities, IAM metadata, or OIDC JWTs;
- Provisioning/CI systems supplying SecretIDs, certificates, or tokens over a secure channel.

**Moving a credential from Java code into an environment variable does not automatically make it secure.** Protection depends on how that source is generated, which processes or management tools can read it, whether it can appear in logs, change history, and revocation mechanisms.

### Classifying Configuration Up Front

| Value | Sensitive? | Recommended source | Example |
|---|---|---|---|
| Vault address | Usually config, though it can reveal topology | Non-credential config file or platform config | `https://vault.internal.example:8200` |
| Auth method | Not a credential | `application.yml` or environment variable | `KUBERNETES`, `APPROLE` |
| Auth mount path | Usually operational metadata | External config or managed config file | `k8s-prod`, `approle-jobs` |
| Auth role name | Usually operational metadata | External config or managed config file | `orders-api` |
| AppRole RoleID | Role identifier; control disclosure | Controlled provisioning/config | RoleID for a job |
| AppRole SecretID | **Yes** | Secret volume/provisioning/response wrapping | Never put real values in source |
| Vault token | **Yes** | Vault Agent sink, short-TTL token provider | Used as a bearer token |
| Kubernetes ServiceAccount JWT | **Yes** | Projected token volume from Kubernetes | `/var/run/secrets/vault-identity/token` |
| CI OIDC JWT / cloud identity proof | **Yes** | Workload identity provider | JWT valid only per issuer/audience |
| Private key for cert auth | **Yes, high protection** | Keystore, key manager, or protected volume | Never bake into images |
| CA trust certificate | Usually public info; integrity must be ensured | Managed truststore/volume | Verifies Vault's TLS |

A role name does not need to be treated like a password, yet you still shouldn't broadcast infrastructure topology unnecessarily. Conversely, **tokens and SecretIDs must never be treated as ordinary configuration just because they appear as strings**.

## 2. Placing Credential Intake Correctly in the Auth Chain

Each auth method requires a different proof. **Spring Vault does not invent workload identity**: credentials must originate from Kubernetes, cloud IAM, CI/OIDC systems, Vault/provisioning, or certificate infrastructure.

```mermaid
flowchart TD
    A[Runtime platform or provisioning] --> B{Type of proof issued}
    B -->|ServiceAccount JWT| K[Kubernetes or JWT authentication]
    B -->|RoleID and SecretID| R[AppRole authentication]
    B -->|IAM or cloud proof| C[Cloud authentication]
    B -->|Client certificate and private key| P[Cert authentication]
    B -->|Pre-issued Vault token| T[TokenAuthentication]
    K --> V[Vault verifies and issues Vault token]
    R --> V
    C --> V
    P --> V
    V --> S[SessionManager]
    T --> S
    S --> O[VaultTemplate / VaultOperations]
    O --> E[KV / Transit / PKI per policy]
```

**Important rule:** pass only **an already-issued Vault token** into `TokenAuthentication`. A Kubernetes JWT or AppRole SecretID is **proof for logging in** at its corresponding auth method, not yet a Vault token. If you pass a JWT into `TokenAuthentication`, the Java object may initialize fine, yet Vault will reject it when sent as a bearer token.

### Minimal Chain of Responsibilities

| Component | Responsibility |
|---|---|
| Kubernetes, cloud platform, CI, provisioning, or Agent | Supplies/delivers the initial credential to the right workload |
| `ClientAuthentication` | Uses proof to log in, or returns an already-issued Vault token |
| `VaultToken` / `LoginToken` | Represents the token and optionally TTL/renewability metadata |
| `SessionManager` | Supplies the token for requests; some implementations manage renew/re-login |
| `VaultTemplate` / `VaultOperations` | Calls Vault APIs using the session token |
| Vault auth role / policy | Verifies identity at login and limits token API permissions |

Roles, policies, and Vault endpoints are typically managed separately from the credential itself. Rotating a token may not require changing a role; changing a policy on Vault does not mean Java automatically receives broader permissions in every context.

## 3. Evaluating Credential Delivery Channels

No single channel is optimal for every environment. Choose based on **who can read it**, **whether the credential needs rotation**, and **whether the runtime provides native identity**.

| Channel | Advantages | Limitations / risks | Best fit |
|---|---|---|---|
| **Environment variables** | Easy to inject in containers, CI, and JVM | Observable via process inspection, dumps/debugging, or deployment specs; updating values does not update running processes | Short-lived jobs, controlled dev/test |
| **System properties** `-D...` | Easy Java configuration | Command lines/process lists and launch logs can expose values | Non-sensitive config; avoid for credentials |
| **Read-only file mounts** | Restricts owner/permissions; keeps secrets out of images | Requires handling startup file presence, atomic replacement, and Java reload | Secret volumes, token sinks, certificates |
| **Kubernetes Secrets** | Pod-native integration via secretKeyRef or volumes | `data` values are base64-encoded, **not encrypted by default**; RBAC, etcd, and node access must be protected | AppRole SecretID or credentials that must be provisioned into a cluster |
| **Projected ServiceAccount tokens** | Kubernetes issues workload/audience/TTL-bound JWTs and rotates them | Token can still be stolen if Pod is compromised; Vault role must bind tightly | Kubernetes auth or JWT auth |
| **Cloud managed identities** | Grounded in cloud trust, avoiding static Vault tokens | Depends on API/metadata credentials, IAM bindings, and Vault config | AWS/Azure/GCP workloads |
| **Vault Agent auto-auth** | Agent can handle login, renewal, and token sinks | App needs a way to pick up new tokens if Agent re-logs in; sink permissions and ownership must be clear | Workloads with a suitable Agent setup |
| **CI/OIDC systems** | Short-lived JWTs with job/repository claims | Must bind issuer/audience/ref/environment; block untrusted job contexts | Build/deploy jobs |

### Why Avoid Environment Variables for Long-Lived Credentials?

Environment variables are often mistaken for a way to "hide secrets" because they sit outside source code. In reality, all of the following can observe or record their values:

- Container/orchestration control planes and accounts allowed to view Pod specs or deployments;
- Process diagnostic tools, crash dumps, Java diagnostics, or operational scripts;
- CI/CD pipelines accidentally configured to print the full environment;
- Startup config logs, actuator endpoints, or debug libraries not configured to scrub secrets.

Therefore, **externalized environment configuration is not the same as a secure secret store**. For sensitive credentials, evaluate permissions and lifecycle across the entire pipeline before choosing environment variables or files.

## 4. Spring Boot and Spring Cloud Vault: Separating Public Config from Credentials

Example: `orders-api` runs in production Kubernetes. Vault has Kubernetes auth enabled at mount `k8s-prod`, with role `orders-api` bound to the right ServiceAccount and namespace. The application uses **Spring Cloud Vault** to configure the underlying `ClientAuthentication`.

Properties **without raw credentials** can live in `application.yml`:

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

In this example:

1. `uri` is the Vault endpoint; CA/truststore and hostname verification must be configured properly.
2. `authentication: KUBERNETES` selects the auth method **type**.
3. `kubernetes-path: k8s-prod` is the **relative mount path under `auth/`**, not the URL `/v1/auth/k8s-prod/login`.
4. `role: orders-api` is the role name residing in that exact mount on Vault.
5. `service-account-token-file` points to the **JWT issued by Kubernetes at runtime**, not a Vault token and not stored in the repository.

Here, `application.yml` holds only the address and instructions for locating the proof. The actual JWT is supplied separately at runtime. Even so, if your organization's security policy treats endpoints and role names as internal details, those can also be moved into deployment configuration.

**Prerequisite:** This example applies only if the application includes a Spring Cloud Vault dependency compatible with Spring Boot. A project using only `spring-vault-core` will not automatically interpret `spring.cloud.vault.*` properties. Furthermore, if you want Spring Cloud Vault to load secrets into Spring Boot **Config Data / PropertySources**, configure the import/bootstrap mechanism appropriate for your Spring Cloud Vault version; configuring auth alone does not automatically populate every KV secret into `Environment`.

### When Configuration Comes from Environment Variables

Spring Boot supports property binding from environment variables. For example, at deployment time you can set:

```text
SPRING_CLOUD_VAULT_URI=https://vault.internal.example:8200
SPRING_CLOUD_VAULT_AUTHENTICATION=KUBERNETES
SPRING_CLOUD_VAULT_KUBERNETES_KUBERNETES_PATH=k8s-prod
SPRING_CLOUD_VAULT_KUBERNETES_ROLE=orders-api
SPRING_CLOUD_VAULT_KUBERNETES_SERVICE_ACCOUNT_TOKEN_FILE=/var/run/secrets/vault-identity/token
```

These are **mapped property names** for illustration, not real credentials. To avoid discrepancies in canonical property names and precedence across versions, verify the mapping in the exact Spring Boot/Spring Cloud Vault version your application uses.

Spring Boot merges multiple property sources with distinct precedence levels. When the same key appears in config files, profiles, environment variables, and command-line arguments, higher-precedence sources override lower ones. For login settings, an unexpected override can route the workload to **the wrong Vault server, auth mount, or role**.

Do not debug override issues by printing the entire Spring `Environment` or actuator `/env` to logs. Inspect only **non-sensitive fields** after excluding tokens, SecretIDs, JWTs, and private keys.

## 5. Using Projected ServiceAccount JWTs Instead of Static Secrets on Kubernetes

For `orders-api`, a safer external source than baking a JWT into an image is a **projected ServiceAccount token** issued per workload by Kubernetes.

The YAML snippet below is an excerpt of a **Pod spec** (such as `spec.template.spec` inside a Deployment), not a standalone Deployment manifest:

```yaml
spec:
  serviceAccountName: orders-api
  automountServiceAccountToken: false
  volumes:
    - name: vault-identity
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
        - name: vault-identity
          mountPath: /var/run/secrets/vault-identity
          readOnly: true
```

Kubernetes places the JWT at `/var/run/secrets/vault-identity/token` and rotates it via the projected volume mechanism. The Pod must run under the exact ServiceAccount in the exact namespace accepted by the Vault role. The role must also accept `audience=vault` (or the actual audience agreed upon by both sides).

Illustrative Vault role, assuming the auth mount and Kubernetes TokenReview integration are already configured:

```bash
vault write auth/k8s-prod/role/orders-api \
  bound_service_account_names=orders-api \
  bound_service_account_namespaces=production \
  audience=vault \
  policies=orders-read \
  ttl=15m
```

Policy for reading one KV v2 secret:

```hcl
path "kv/data/orders-api/database" {
  capabilities = ["read"]
}
```

Even when the app retrieves the JWT, Vault issues a token only if **TokenReview/JWT verification and role bindings** pass. A valid Vault token is still denied when calling other KV paths not allowed by policy.

### Handling JWT Rotation

Projected tokens are rotated by Kubernetes and rewritten into the volume. Crucially, **the authentication implementation must read a fresh, valid JWT when re-logging in**, rather than reusing an expired JWT copy cached at startup. Verify this behavior with your exact Spring Vault version and token supplier mechanism.

The TTL of the **Kubernetes JWT** and the TTL of the **Vault token** are two separate lifetimes. For example, if the JWT has a 600-second lifetime and the Vault token has a 900-second TTL, once the Vault token reaches its renewal limit and must re-login, the JWT source must be re-read to pick up a fresh valid token.

## 6. AppRole SecretID Provisioned via Files Outside Source Code

Not every workload has Kubernetes or managed identities. For VMs and legacy jobs, **AppRole** can fit when a secure credential provisioning system already exists.

In AppRole:

- `RoleID` identifies the role and can be managed as distribution-controlled configuration;
- `SecretID` is a sensitive credential requiring a dedicated provisioning channel, TTL, use limits, and revocability;
- The Vault auth method accepts `role_id` and `secret_id` at `auth/<approle-mount>/login` and issues a **Vault token**;
- SecretID must **never** be passed to `TokenAuthentication` as if it were a Vault token.

Example container file layout:

```text
/run/vault-bootstrap/
├── role-id       # AppRole identifier
└── secret-id     # sensitive credential, tight file permissions
```

Neither value needs to live in `application.yml` or a Dockerfile. Provisioning or a secret volume supplies them at runtime. When integrating with plain Spring Vault, the Java configuration layer **reads both files safely**, builds the AppRole `ClientAuthentication` implementation per your version's API, and passes it to `SessionManager`.

Sequence diagram:

```mermaid
sequenceDiagram
    participant P as Provisioning service
    participant F as Runtime secret volume
    participant J as Java / Spring Vault
    participant V as Vault AppRole auth
    P->>F: Deliver RoleID and SecretID
    J->>F: Read credentials at runtime
    J->>V: Log in with RoleID and SecretID
    V-->>J: Vault token + TTL/policies
    J->>V: Call Vault API with token
    Note over P,F: Requires SecretID rotation and TTL/use planning
```

**Key operational point:** if the SecretID has a limited use count, a long-running application can succeed on its first login yet fail to re-login after its Vault token reaches end of life. Provisioning must supply a fresh SecretID, or another auth method should be chosen.

### Using Spring Cloud Vault AppRole

Properties for configuring AppRole in Spring Cloud Vault typically include auth method `APPROLE`, mount path, `role-id`, and `secret-id`, for example:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      authentication: APPROLE
      app-role:
        app-role-path: approle-jobs
        role-id: EXTERNAL_ROLE_ID_PLACEHOLDER
        secret-id: EXTERNAL_SECRET_ID_PLACEHOLDER
```

**This is a structural example, not a config file to commit verbatim with real SecretIDs.** In real applications, bind credential fields via configured secure property sources and double-check exact property names and AppRole strategies in your Spring Cloud Vault version. Do not assume a mounted SecretID file is automatically loaded by Spring Cloud Vault unless a corresponding file-reading layer or property source is configured.

Spring Boot's `configtree:` option can map files in a directory into properties when properly configured as a config import. However, Config Data loading and Spring Cloud Vault bootstrap have initialization ordering nuances that must be tested per version; **never** assume every mounted file automatically becomes `spring.cloud.vault.app-role.secret-id`.

## 7. Reading a Pre-Issued Vault Token from a File in Plain Spring Vault

If **Vault Agent** or provisioning has already written a **Vault token** to a file, Spring Vault can use `TokenAuthentication`. This applies when the application **does not send Kubernetes/AppRole logins itself**.

Example creating a `VaultTemplate` from a file-supplied token:

```java
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

public final class ExternalVaultTokenConfiguration {
    private ExternalVaultTokenConfiguration() {}

    public static VaultTemplate create(String vaultUri, Path tokenFile)
            throws IOException {

        URI uri = URI.create(vaultUri);
        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException("Vault URI must use HTTPS");
        }

        String token = Files.readString(tokenFile, StandardCharsets.UTF_8).strip();
        if (token.isBlank()) {
            throw new IllegalStateException("Vault token source is empty");
        }

        // tokenFile contains an issued Vault token, not a Kubernetes JWT.
        ClientAuthentication authentication = new TokenAuthentication(token);
        VaultEndpoint endpoint = VaultEndpoint.from(uri);
        return new VaultTemplate(endpoint, authentication);
    }
}
```

**Technical assumptions:** the URI has the right hostname, the TLS truststore trusts the CA, and the file has appropriate read permissions. `Files.readString()` allocates a sensitive `String` in the JVM; Java does not guarantee wiping it from memory dumps. Never log the `token` variable or put it in exceptions, traces, or debug output.

This code **reads the file once at client creation**. It does not watch the file when Agent writes a new token; switching from token A to token B requires a client/session update mechanism, a controlled restart, or an integration supporting dynamic token reloads.

### Comparing Files Containing JWTs vs. Vault Tokens

| Platform-supplied file | Use with | What NOT to do |
|---|---|---|
| `/var/run/secrets/vault-identity/token` containing ServiceAccount JWT | `KubernetesAuthentication`/JWT auth | Pass the JWT straight to `TokenAuthentication` |
| `/run/secrets/vault/client-token` containing Agent-issued Vault token | `TokenAuthentication` | Assume `login()` fetches a new token from the server |
| `/run/vault-bootstrap/secret-id` containing AppRole SecretID | AppRole auth together with RoleID | Put SecretID into the `X-Vault-Token` header |
| `/run/vault-bootstrap/client.key` containing private key | Cert authentication over TLS | Send the private key in JSON login bodies or print to logs |

A file simply named `token` does not indicate **which credential type** is inside. Document the exact provisioning contract: JWT, Vault token, or another identity provider's token.

## 8. Integrating Kubernetes Secrets: Using Proper Protection Levels

When you must distribute a **SecretID** (or pre-issued token), a Kubernetes Secret can expose data via a **file mount**:

```yaml
# PodSpec excerpt, assuming Secret "orders-approle" has already been provisioned.
spec:
  volumes:
    - name: app-role-bootstrap
      secret:
        secretName: orders-approle
        items:
          - key: role-id
            path: role-id
          - key: secret-id
            path: secret-id
  containers:
    - name: orders-api
      image: registry.example.invalid/orders-api:1.0
      volumeMounts:
        - name: app-role-bootstrap
          mountPath: /run/vault-bootstrap
          readOnly: true
```

With this pattern, the Pod reads `/run/vault-bootstrap/role-id` and `/run/vault-bootstrap/secret-id`. The example **does not create a Kubernetes Secret holding real credentials**; provisioning must operate under dedicated permissions and policies.

Key security facts to understand:

- Base64 data inside a Kubernetes Secret's `data` field is **encoding**, not encryption.
- Enable and manage **encryption at rest** for the API server/etcd per infrastructure design, enforce RBAC on who can `get/list/watch` Secrets, and control which Pods may mount which Secrets.
- Use dedicated ServiceAccounts and restrict permissions to create Pods or mount Secrets; permission to create workloads can effectively expose Secrets those workloads can mount.
- Volume file permissions follow Pod security context, user/group, and filesystem settings; never assume `readOnly: true` means only one process can read the contents.
- Secrets mounted via volumes sync updates through Kubernetes, yet the application must **re-read the file**; applications consuming Secrets as environment variables generally require a restart to pick up new values.
- If files are mounted individually using `subPath`, Secret volume updates are not propagated automatically like whole-volume mounts; design rollouts accordingly.

**Do not default to Kubernetes Secrets holding static Vault tokens** when reliable Kubernetes ServiceAccount JWTs and Vault Kubernetes auth are available. Workload identity usually eliminates distributing long-lived Vault tokens.

## 9. Vault Agent Sink: Avoiding Dual Token Ownership

Vault Agent can log in to Vault using a configured auth method and write the Vault token to a **token sink** for an application or sidecar to consume. This is one way to supply credentials outside Java.

```mermaid
sequenceDiagram
    participant A as Vault Agent
    participant V as Vault
    participant F as Token sink
    participant J as Spring Vault client
    A->>V: Auto-auth with workload credential
    V-->>A: Vault token A
    A->>F: Write A
    J->>F: Read A at startup
    J->>V: Call KV with A
    A->>V: Renew A or re-authenticate
    alt Renew same token
        V-->>A: A's TTL is updated
    else Re-authenticate
        V-->>A: Vault token B
        A->>F: Replace file with B
    end
    Note over J,F: Java keeps A unless reloaded/swapped
```

Establish clear **ownership**:

- Agent typically owns login, renewal, and re-authentication per its auto-auth configuration.
- The Java application owns reading the token from the sink per the agreed contract and **switching to the new token** when the sink updates.
- If Spring Vault's lifecycle manager is also used, define each side's renew/revoke role clearly so Agent and Java never overwrite or revoke tokens out of sync.

**Common failure scenario:** at 09:00 Java reads token A; at 09:30 Agent re-authenticates and writes token B; at 09:35 A expires. Java continues sending A because `TokenAuthentication(A)` and the active session do not re-read the file automatically, so Vault rejects requests.

Solutions depend on availability requirements: restart the workload on token replacement, use a thread-safe client/session reload mechanism, or adopt an Agent/proxy architecture where the application never holds long-lived tokens. Always test **during file rotation** with concurrent in-flight requests. Arbitrary `Thread.sleep()` calls or reading files on every request are no substitute for proper synchronization.

## 10. Configuration Loading Timing and Precedence

Externalizing credentials only works if the application picks up the right value **before performing Vault login**.

### Three Distinct Stages

```text
1. Before the Java process starts
   Runtime/CI/Agent creates required credentials or file paths

2. Spring ApplicationContext initialization
   Spring Boot Environment / ClientAuthentication reads configuration

3. Application runtime
   SessionManager uses the token and renews/re-logins as needed
   Credential sources may rotate independently
```

Common pitfalls:

- **File missing at stage 2:** Spring Vault cannot read the JWT/SecretID/token and initialization may fail. Define readiness/startup dependencies or bounded retries.
- **Using env vars at stage 2:** updating a Pod's Secret in the orchestrator does not update environment variables already captured by the running process.
- **File changes at stage 3:** reloading files helps only if the auth/session implementation genuinely supports picking up the updated value.
- **Spring Config Data loaded after auth needs credentials:** you cannot use a secret fetched *from Vault itself* as the sole way to perform initial Vault login when no other credential exists. That creates a **bootstrap/secret-zero circular dependency**.
- **A property declared in multiple sources:** profiles, environment variables, or command-line flags can override the mount, role, or URI operators intended.

### Circular Dependency Example to Avoid

```text
Application wants to read Vault token from KV:
  -> Reading KV requires a Vault token
  -> To get a Vault token, it must read KV
  -> No independent bootstrap source: a loop with no starting point
```

The solution requires a **root of trust outside Vault login**, such as a Kubernetes JWT, cloud identity, CI JWT, certificate, or provisioned SecretID. Even a Vault Agent-supplied token relies on Agent solving that initial step first.

## 11. Handling Rotation and Failures When Credential Sources Change

**Each credential type has its own lifecycle.** For instance, a Kubernetes JWT has a lifetime set by TokenRequest/projected volumes; the Vault token issued after login has its own TTL/renewability; dynamic database credentials have secret leases; PKI certificates have expiration dates. Never collapse all of these clocks into a single `TOKEN_TTL` variable.

| Event | Source of change | Required application response |
|---|---|---|
| Projected JWT rotates | Kubernetes | Subsequent re-logins must read the still-valid JWT |
| AppRole SecretID exhausts uses or TTL | Provisioning/Vault | Receive a new SecretID before re-login is needed |
| Vault Agent renews same token | Agent/Vault | Token A may continue working as long as Vault accepts it |
| Agent issues token B replacing A | Agent token sink | Java must pick up B via designed reload/swap/restart |
| Vault token hits max TTL | Vault | Re-login using a still-valid bootstrap credential |
| Vault token is revoked | Vault/operator | Requests with old token fail; never fall back to root token |
| KV secret updated | Vault KV | Refresh business data per cache policy, independently of login |
| Dynamic secret lease expires | Secrets engine | Renew/revoke/fetch fresh dynamic credentials per engine lifecycle |

### When to Retry

Retries fit only **transient** errors like network glitches or temporary Vault unavailability, using backoff, jitter, and attempt limits. If a file is missing due to misconfiguration, audience mismatches, the role doesn't exist, or the SecretID ran out of uses, infinite retries only add load and obscure the root cause.

Never log raw HTTP login bodies for debugging. Specifically keep `jwt`, `secret_id`, `X-Vault-Token` headers, and private key strings out of logs.

## 12. Protecting the Provisioning Path from Creation to Revocation

A solid externalized-credential design protects **the entire chain**:

```mermaid
flowchart LR
    P[Identity provider / provisioning] --> D[Runtime delivery]
    D --> F[Java process]
    F --> A[Vault authentication]
    A --> T[Vault token]
    T --> S[Secrets API]
```

| Boundary | Concrete control |
|---|---|
| Credential issuance | Identity must bind exact workload, role, and environment; SecretIDs enforce TTL/use limits |
| Distribution | HTTPS/mTLS or protected volumes; never pass through Git, artifacts, Docker layers, or logs |
| Runtime storage | Tight file/Pod/VM permissions; avoid exposing env vars, dumps, and command lines |
| Transit to Vault | TLS verifying CA and hostname; never downgrade to HTTP on handshake errors |
| Authentication | Exact mount/role/issuer/audience/claims; Vault issues tokens only with narrow policies |
| Usage | `VaultTemplate` calls intended APIs; minimal KV/Transit/PKI policies |
| Renewal / rotation | Clear owner for renew/re-login and mechanism to pick up fresh credentials |
| Revocation | Process to revoke compromised credentials when workload loses access or job ends |
| Observability | Login/renew success/failure metrics, latency, and HTTP statuses; never use tokens/SecretIDs as labels |

### Risks by Delivery Mechanism

**Environment variables:** protect inside orchestration platforms and debugging tools; never dump raw `env`. **Secret volumes:** protect RBAC, host filesystems, and Pod process permissions. **OIDC/JWT:** align audience, issuer, expiration, and claims; never store in job artifacts. **Private keys:** use proper key management and rotation; distinguish TLS client auth certificates from the truststore verifying the Vault server. **Vault Agent:** protect the token sink, test token replacement, and clarify renewal ownership.

## 13. Diagnosing Whether Failures Stem from Config, Credential Source, or Vault

| Symptom | Suspected source | Controlled check |
|---|---|---|
| Startup reports missing property | Config not injected or wrong property name | Verify key names and property sources; print key names only |
| Token/JWT file does not exist | Wrong volume mount, Agent hasn't written yet, path mismatch | Check mount path, owner, permissions, and readiness |
| `TokenAuthentication.login()` returns an object, yet Vault requests fail | Supplied string is not a Vault token, expired, or revoked | Verify source/token type and test an authorized API; never print the token |
| Kubernetes login returns an error | Expired/wrong-audience JWT, mismatched ServiceAccount/namespace or mount/role | Check workload metadata, Vault role, and TokenReview integration |
| AppRole works initially, then re-login fails | SecretID exceeded TTL/uses or provisioning failed to rotate | Check SecretID lifecycle and rotation workflow |
| Java keeps failing even though Agent wrote a new token | Client still holds the startup token | Check session reload/swap or rollout behavior |
| Login succeeds, yet `VaultTemplate.read()` returns `403` | Policy/capabilities or API path mismatch | Check policy against KV v2 path `kv/data/...`; do not grant wildcards |
| TLS handshake fails | Wrong Vault URI, CA, or hostname | Fix truststore and endpoint; do not disable TLS verification |
| Works in dev, fails in production | Property overrides, different namespace/role/mount/identity | Diff non-sensitive config lists across environments |
| Pod doesn't see updated Secret | Used env vars or `subPath` mount | Trigger rollout/restart or redesign volume/reload |

### Safe Observability During Deployment

- Log sanitized **Vault URI (where appropriate)**, auth method, mount path (no credentials), and non-sensitive role names.
- Track login/renewal counts, latency, exception types, and HTTP status codes.
- Verify `login` calls separately from `KV/Transit/PKI` API permissions; failures have distinct root causes.
- Exclude `client_token`, JWTs, SecretIDs, private keys, and full login responses from logs, APM, traces, and test outputs.

## 14. Integration Testing from Credential Source to Vault

Unit tests can verify that Java picks the right file/property and constructs the right `ClientAuthentication`. Yet that **does not prove Vault trusts the identity or that policies are right**. Run integration tests against an isolated Vault test instance and matching identity setup using dummy credentials and least privilege.

| Test case | Setup | Expected outcome |
|---|---|---|
| Valid config and valid credential | Supply valid projected JWT/SecretID/token at runtime | Login succeeds; reads permitted KV key |
| Missing credential | Omit mounted file or required property | Startup/login fails clearly without printing secrets |
| Wrong credential format | Feed a JWT into a Vault-token path | `TokenAuthentication` does not convert JWT to Vault token; API is denied |
| JWT wrong audience | Projected JWT carries wrong audience for role | Kubernetes/JWT auth rejects |
| AppRole SecretID out of uses | Exhaust use limit, then re-login | Re-login fails; system does not fall back to root token |
| Credential replaced in file | Agent or provisioning writes token B over A | Java picks up B only when reload/restart mechanism is implemented |
| Unauthorized path | Valid token allowed only on key A tries to read key B | Vault API rejects B |
| Temporary Vault outage | Block network to test Vault | Bounded retries, classified errors, no credential logs |
| Wrong CA or hostname | Point at test endpoint with untrusted certificate | TLS verification fails |
| Config override | Profile/env specifies a different mount path | Detects wrong property source or produces diagnosable login failure |

### Unit Test Example Without a Live Vault Instance

A lightweight test verifying `TokenAuthentication` can be constructed from a fake source and needs no network call to yield a `VaultToken`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.support.VaultToken;

class ExternalCredentialWiringTest {

    @Test
    void tokenAuthenticationUsesAlreadyIssuedToken() {
        String fromTrustedTestFixture = "fake-token-for-unit-test";

        ClientAuthentication auth =
                new TokenAuthentication(fromTrustedTestFixture);

        VaultToken result = auth.login();
        assertEquals(VaultToken.of(fromTrustedTestFixture), result);
    }
}
```

This test does not validate the token against Vault and does not test Kubernetes/JWT/AppRole security. Integration tests must call an isolated real Vault instance with test-issued tokens and verify both **positive** and **negative authorization**.

## 15. Practice Lab: Migrating `orders-api` from Hardcoded Credentials to Runtime Identity

**Context.** A Spring Boot application currently contains this dangerous configuration:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      authentication: TOKEN
      token: PASTE_REAL_TOKEN_HERE
```

The organization is migrating `orders-api` to Kubernetes. Vault already has `auth/k8s-prod` enabled with role `orders-api` for ServiceAccount `orders-api` in namespace `production`. The application should only read `kv/data/orders-api/database`.

### Tasks

1. Explain why the old configuration easily leaks secrets even in a private repository.
2. Rewrite `application.yml` for **Kubernetes auth**, with no JWT or Vault token in the file.
3. Design the projected ServiceAccount token section in the PodSpec with audience `vault`, 600-second lifetime, and path matching the Java config.
4. Write the minimal policy for the KV v2 path.
5. Explain which component refreshes the Kubernetes JWT and which manages the Vault token after login.
6. Describe how to diagnose why a Pod runs for 15 minutes and then repeatedly fails login/KV reads.
7. Add an alternative plan if the workload must run on a VM without Kubernetes but with provisioning supplying AppRole SecretIDs.

### Reference Solution

**Spring Cloud Vault configuration:**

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

**Runtime:** The Pod uses ServiceAccount `orders-api` and a projected JWT with audience `vault` at `/var/run/secrets/vault-identity/token`. Kubernetes issues and rotates the JWT; Spring Vault/`SessionManager` uses the valid JWT for login/re-login and manages the Vault token per configuration. Never put the JWT in the image; a Kubernetes Secret is unnecessary here.

**Policy:**

```hcl
path "kv/data/orders-api/database" {
  capabilities = ["read"]
}
```

**Failures after 15 minutes:** distinguish Vault token TTL expiration/renewal failure, stale source JWT, wrong Vault auth role audience, or missing policy on the KV request. Check login and KV as two separate stages; never grant a root token for "quick verification".

**VM with AppRole:** provisioning delivers a dedicated RoleID and SecretID over a secure channel; SecretID has bounded TTL/uses and a renewal mechanism. Java/Spring Cloud Vault configures AppRole auth at the right mount, reads credentials from outside source code, and handles re-login when SecretID rotates. Never share one long-lived SecretID across all VMs.

### Completion Criteria

- [ ] Source code and container images contain no tokens, JWTs, SecretIDs, or private keys.
- [ ] The workload has a platform-issued, verifiable credential source.
- [ ] Spring Cloud Vault / Spring Vault selects the right auth type, mount path, and role.
- [ ] Runtime protects files or environment variables carrying credentials.
- [ ] Vault TLS is verified; policies cover only the exact required API paths.
- [ ] A rotation/re-login strategy picks up updated credentials.
- [ ] Positive/negative login, positive/negative policy, and token-expiration tests exist.
- [ ] Logs, metrics, and test reports never expose credentials.

## 16. Self-Check Questions

1. Why isn't placing a Vault token in an environment variable necessarily safer than placing it in a file? What sources can expose its value?
2. What is the difference between a **Vault token**, a **Kubernetes ServiceAccount JWT**, and an **AppRole SecretID** when configuring `ClientAuthentication`?
3. In Spring Cloud Vault, which type of credential does `kubernetes.service-account-token-file` point to?
4. When Vault Agent replaces token A with B, why can a previously created `TokenAuthentication(A)` keep failing?
5. Why does updating a Kubernetes Secret used as an env var typically require a process restart, whereas a Secret volume can update on the filesystem?
6. Does `readOnly: true` in `volumeMounts` guarantee no other process can read the file?
7. Why shouldn't you fetch Vault login credentials from Vault KV itself when no independent root of trust exists?
8. When an AppRole SecretID has `secret_id_num_uses`, what must you consider for re-login after the Vault token's TTL expires?
9. What can Spring Boot `Environment` and `Config Data` do for application config, and what do they **not solve on their own** regarding credential lifecycles?
10. How do you prove an error comes from mount/role/login proof rather than KV policy?
11. Beyond the initial credential, what else is required to call Transit or PKI using `VaultTemplate`?
12. How would you test that an application safely picks up a new token file while multiple Vault requests are running concurrently?

**Key takeaway:** **An externalized configuration source is one link in the trust chain, not an inherently secure secret vault on its own.** With Spring Vault, explicitly design **identity/provisioning source -> credential delivery channel -> `ClientAuthentication` -> `SessionManager` -> `VaultTemplate` -> policy/secrets engine**, while controlling read permissions, TLS, TTLs, update lifecycles, and failure handling.

## References

- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): property sources, precedence, environment variables, and Config Data.
- [Spring Vault — Authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html): `ClientAuthentication`, token lifecycle, and auth methods.
- [Spring Cloud Vault — Authentication](https://docs.spring.io/spring-cloud-vault/reference/authentication.html): Kubernetes, AppRole, token, and auth mount configuration.
- [HashiCorp Vault — Authentication](https://developer.hashicorp.com/vault/docs/auth): workload identity, auth methods, and tokens.
- [HashiCorp Vault — AppRole](https://developer.hashicorp.com/vault/docs/auth/approle): RoleID/SecretID, TTL, uses, and response wrapping.
- [HashiCorp Vault — Vault Agent Auto-Auth](https://developer.hashicorp.com/vault/docs/agent-and-proxy/autoauth): auto-auth, token sinks, and token lifecycles.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): projected JWTs, audience, and ServiceAccounts.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): secret volumes, environment variables, updates, and security limitations.
