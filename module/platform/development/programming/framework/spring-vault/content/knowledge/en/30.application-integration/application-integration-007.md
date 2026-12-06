# Vault Agent and Separating Authentication Responsibilities

**Chapter:** Application Integration  
**Module:** SPRING_VAULT

## 1. The Integration Question: Should the App or Infrastructure Log Into Vault?

When a Java application needs to read an API key from KV, obtain dynamic database credentials, encrypt via Transit, or issue PKI certificates, the system must answer two distinct questions:

1. **Who authenticates to HashiCorp Vault, holds, and renews the Vault token?**
2. **Who fetches, consumes, and refreshes secrets or applies Vault operation outputs inside the application?**

In **Spring Vault**, `VaultTemplate` and `VaultOperations` normally access Vault over a session authenticated via `ClientAuthentication` and `SessionManager`. With **Vault Agent**, a companion process running alongside the workload performs **Auto-Auth**, obtains/renews tokens, and either **renders secrets to files** or supplies tokens to another client. A third pattern uses **Vault Proxy** (or the legacy Agent API proxy) so the application calls the Vault HTTP API without attaching a Vault token to every request itself.

These mechanisms solve different parts of the secret-retrieval journey. Choosing poorly often leads to two components managing tokens simultaneously, tokens leaking into files/logs, applications reading expired secrets, or mistakenly assuming updating a file automatically makes Spring Boot and connection pools pick up new values.

This lesson belongs to the **Application Integration** chapter of SPRING_VAULT: using Spring Vault for Java with workload authentication and Vault ACLs, connecting concepts learned about KV secrets, tokens/leases, Transit encryption, PKI, error handling, observability, and integration testing.

**After this lesson, you will be able to:** distinguish the three integration architectures; configure Vault Agent Auto-Auth + templates on Kubernetes; define Spring Vault's role when Agent/Proxy handles authentication; handle tokens, secret TTLs, and safe reloads; and design policies and tests around proper responsibility boundaries.

## 2. What Is Vault Agent and What Can It Do?

**Vault Agent** is a client daemon running close to the application—usually on the same VM or Pod—that connects to the Vault server using an appropriate auth method. Key capabilities include:

| Capability | What Agent handles | What the application remains responsible for |
| --- | --- | --- |
| **Auto-Auth** | Reads environment identity proof (Kubernetes service account JWT, AppRole, etc.), logs into Vault, and maintains the token within limits | Choosing the trust model; preventing other processes from abusing credentials |
| **Token sink** | Writes newly obtained tokens to a configured destination, such as a file | Restricting read permissions, detecting token changes, and managing lifecycle if a client uses the token directly |
| **Templating** | Calls Vault using the token, renders secrets into templates and files; fetches/renews based on secret type | Reading files at the right time, reloading config/connection pools, protecting rendered secrets |
| **Caching** | Caches eligible responses/tokens/leases per Agent configuration | Never assuming every secret or request is cached |
| **API proxy** | HTTP proxy capability inside Vault Agent **is deprecated** | New deployments should evaluate **Vault Proxy** for proxying |
| **Process Supervisor** | Can launch child processes with secrets injected via supervisor mode | Controlling process environment, lifecycle, and secret-exposure risks via env vars |

**Vault Agent is not the Vault server**: Agent does not own secret storage, does not replace the policy engine, and cannot grant permissions beyond what Vault authorizes for the authenticated identity. Auto-Auth creates and manages the **client token** per config; dynamic secrets receive their own **leases**; PKI certificates have their own **`NotAfter`**. These are separate lifecycles.

Per current documentation, **Vault Agent's API proxy feature is deprecated**; **Vault Proxy** is HashiCorp's recommended choice when a Vault HTTP proxy is needed. Because many existing systems still run Agent API proxy, this lesson explains the legacy pattern for recognition, while new proxy examples use Vault Proxy configuration.

## 3. Three Authentication and Responsibility Models

### Model A — Spring Vault Authenticates and Calls Vault Directly

```mermaid
flowchart LR
    A["Java workload<br/>Spring Vault"] --> B["ClientAuthentication<br/>Kubernetes / AppRole / Cloud"]
    B --> C["SessionManager<br/>tokens and refresh"]
    C --> D["VaultTemplate / VaultOperations"]
    D --> E["Vault server<br/>ACL + secrets engines"]
```

In this model, the application embeds the **Spring Vault client** and manages its own login/token-rotation cycle through Spring Vault infrastructure. It also receives PKI, Transit, KV, or lease responses directly from the API. To manage dynamic secret leases, configure appropriate lease management or re-issuance logic—such as `SecretLeaseContainer` in Spring Vault / Spring Cloud Vault.

Pros: typed APIs, clear per-workload authorization, fewer runtime components. Cost: the application must configure auth/TLS and handle Vault dependencies at startup or runtime.

### Model B — Vault Agent Auto-Auth Renders Files, Java Reads Files

```mermaid
flowchart LR
    K["Pod service account"] --> G["Vault Agent<br/>Auto-Auth"]
    G --> V["Vault server<br/>ACL + KV/Database/PKI"]
    V --> G
    G --> T["Template renderer"]
    T --> F["Secret file<br/>shared memory volume"]
    F --> J["Java/Spring Boot<br/>reads config"]
```

Agent handles **authentication** and **fetching/rendering** configured secrets. The application might **not even need the Spring Vault library** if it only reads files. This helps legacy apps, libraries lacking Vault support, or startup configs loaded from files.

However, when Agent writes a new version of a file after a secret rotates, **the JVM does not automatically update beans, HikariCP `DataSource`, `SSLContext`, or connection pools** simply because the file changed. The application needs an explicit reload mechanism or a planned restart/rollout.

### Model C — Application Uses Spring Vault Through Vault Proxy

```mermaid
flowchart LR
    A["Java workload<br/>Spring Vault authentication=NONE"] --> P["Vault Proxy<br/>localhost listener"]
    I["Workload identity<br/>service account / AppRole"] --> P
    P --> V["Vault server<br/>ACL + engines"]
    V --> P
    P --> A
```

The proxy performs **Auto-Auth** and attaches managed tokens to outbound Vault requests. The application still invokes `VaultOperations` / `VaultTemplate` for KV, Transit, PKI, etc., without logging in or managing `X-Vault-Token` itself.

In Spring Cloud Vault, `spring.cloud.vault.authentication: NONE` is intended for calling through an authenticated Agent/Proxy. For it to work, **the proxy listener must actually be configured** to inject its auto-auth token for requests lacking `X-Vault-Token`; changing Spring properties alone is insufficient. When running Agent API proxy on older infrastructure, check the running Agent version's options and plan migration to Vault Proxy.

### Quick Comparison

| Question | Direct Spring Vault | Agent file rendering | Spring Vault via Vault Proxy |
| --- | --- | --- | --- |
| Who logs in and renews the client token? | Spring Vault client / `SessionManager` | Agent Auto-Auth | Proxy Auto-Auth |
| Does the app hold a Vault token? | Spring Vault client holds token in session | No, if reading rendered files only | No, when proxy injects auto-auth token |
| Does the app open HTTP connections to Vault API? | Yes | No, if consuming rendered files only | Yes, routed through the proxy listener |
| Who maps KV/Transit/PKI APIs? | Spring Vault | Agent templates or secret-provisioning infra | Spring Vault |
| Who updates `DataSource`/`SSLContext` on secret change? | Application / lease integration | Application / reload orchestration | Application / lease integration |
| Auxiliary runtime component | None required | Agent | Vault Proxy |
| Best fit | Java apps heavily using Vault APIs directly | Apps needing only file-based config | Java apps needing Vault APIs while delegating auth to a proxy |

## 4. Separating Authentication, Authorization, Tokens, and Secret Lifecycles

| Concept | What is managed | Typical owner |
| --- | --- | --- |
| **Workload identity** | Service account, AppRole RoleID/SecretID, cloud IAM credentials | Hosting platform + security setup |
| **Vault authentication** | Exchanging identity for a Vault client token | Spring Vault **or** Agent/Proxy per architecture |
| **Vault token** | TTL, renewal, re-login, revocation per policy | `SessionManager` or Auto-Auth; avoid overlapping managers |
| **Vault ACL** | Permissions on API paths: `read`, `update`, `list`, etc. | Vault server, configured by operators |
| **Secret lease** | TTL/renew/revoke for dynamic credentials | Engine/Vault; Agent template/cache or app lease component per config |
| **Secret consumption** | Loading values into `DataSource`, TLS clients, config | Application and framework |
| **Secret reload** | Swapping active credentials, reopening connections | App / rollout infrastructure; Agent only updates the source |
| **Audit / monitoring** | Access logs, auth errors, latency, certificate expiry | Vault audit, Agent/Proxy metrics, application observability |

**Three mistakes to avoid:**

- **A renewed token does not mean a DB password was renewed.** Database credentials carry their own leases; rewriting a password file does not automatically switch an active pool's existing connections.
- **Agent Auto-Auth never widens ACLs.** Tokens issued by Vault carry only the role/identity's policies; workloads still read only authorized paths.
- **Agent templates do not guarantee JVM reloads.** Updated file contents and live runtime config objects are two separate states.

## 5. Kubernetes Example: Agent Auto-Auth with a Service Account

Suppose `orders-api` runs on Kubernetes and needs `db.password` from KV v2 mount `secret` at logical path `apps/orders`. Operators provision:

- Kubernetes auth method on Vault, binding role `orders-api` to **service account** `orders-api` in namespace `payments`.
- A Vault policy granting only `read` on `secret/data/apps/orders`.
- Vault Agent Injector deployed and connecting to Vault over valid TLS.
- The Pod only reads secrets belonging to its own workload.

Minimal Vault policy example:

```hcl
path "secret/data/apps/orders" {
  capabilities = ["read"]
}
```

Trimmed Kubernetes Deployment manifest highlighting annotations and Pod identity:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: payments
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
      annotations:
        vault.hashicorp.com/agent-inject: "true"
        vault.hashicorp.com/role: "orders-api"
        vault.hashicorp.com/agent-inject-secret-db-password: "secret/data/apps/orders"
        vault.hashicorp.com/agent-inject-template-db-password: |
          {{- with secret "secret/data/apps/orders" -}}
          {{ .Data.data.db_password }}
          {{- end -}}
    spec:
      serviceAccountName: orders-api
      containers:
        - name: orders-api
          image: registry.example.internal/orders-api:1.0.0
          # Ports, resources, and securityContext omitted.
```

**Configuration breakdown:**

1. `agent-inject: "true"` instructs the injector webhook to inject Agent and the secret volume.
2. `role: "orders-api"` is the **Vault Kubernetes auth role** used for login—not a PKI role, and it does not have to share the exact same name as the service account.
3. `agent-inject-secret-db-password` targets the **KV v2 API path** `secret/data/apps/orders`, not KV v1's `secret/apps/orders`.
4. The template reads `.Data.data.db_password` because KV v2 responses nest `data` twice.
5. The rendered file defaults to `/vault/secrets/db-password`. The filename comes from the annotation suffix and can be overridden with `agent-inject-file-*`.
6. An init Agent can render before the app starts; a sidecar Agent can update files while the app runs, depending on injector mode. Do not assume every Pod gets a sidecar, as init-only modes exist.
7. Files/volumes must have permissions readable by the Java container's UID/GID. Use `runAsUser`/`fsGroup`/permissions matching your deployment model; never loosen permissions broadly just to silence file-read errors.

The injector normally uses an **in-memory shared volume** for rendered data, reducing disk persistence inside containers, though it **does not eliminate** the risk of sibling processes in the same Pod reading the volume, pod debugging, or memory dumps. TLS to Vault must also verify the CA; never enable `tls-skip-verify` in production.

### Equivalent HCL Without the Injector

A standalone Vault Agent can also log in via Kubernetes and render files. The example below shows the core layout (CA/volume paths are environment assumptions):

```hcl
vault {
  address = "https://vault.internal.example:8200"
  ca_cert = "/etc/vault/ca.pem"
}

auto_auth {
  method "kubernetes" {
    mount_path = "auth/kubernetes"
    config = {
      role = "orders-api"
      token_path = "/var/run/secrets/kubernetes.io/serviceaccount/token"
    }
  }
}

template {
  contents = <<EOT
{{- with secret "secret/data/apps/orders" -}}
{{ .Data.data.db_password }}
{{- end -}}
EOT
  destination = "/run/secrets/db-password"
  perms = "0400"
  error_on_missing_key = true
}
```

In **template-only rendering mode**, a token sink is usually unnecessary: Agent uses its internal Auto-Auth token to fetch secrets and write files. When you genuinely need to hand a token to another app, configure `sink "file"`, recognizing the token file is a highly sensitive credential and token-reload handling must be explicitly designed.

Example launching Agent with an operator-supplied `agent.hcl`:

```bash
vault agent -config=/etc/vault/agent.hcl
```

Specify the exact role and path configured for Kubernetes auth; never commit service account JWTs into HCL or Git. Restrict permissions on `/run/secrets` and run Agent under an appropriate process identity so file ownership aligns cleanly.

## 6. Java Reading Secret Files: Where Does Agent's Boundary End?

With the template above, Java can read `/vault/secrets/db-password` without calling the Vault HTTP API. Example Spring component:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.springframework.stereotype.Component;

@Component
public class DatabasePasswordSource {

    private static final Path PASSWORD_FILE =
        Path.of("/vault/secrets/db-password");

    public String currentPassword() {
        try {
            String password =
                Files.readString(PASSWORD_FILE, StandardCharsets.UTF_8);

            if (password.isEmpty()) {
                throw new IllegalStateException(
                    "Rendered database password is empty");
            }

            // Content is secret; never log or embed in exceptions.
            return password;
        } catch (IOException ex) {
            throw new IllegalStateException(
                "Rendered database password is unavailable");
        }
    }
}
```

Note that this reads the file **once per invocation**, which only helps if the caller can refresh connections. When creating a `DataSource` at startup, most connection pools **do not re-call** `currentPassword()` when Agent updates the file. To rotate passwords at runtime, add a mechanism that swaps pool credentials and evicts/recreates old connections per driver/pool rules. If loading config only at boot, you may need a rolling restart of the workload when Agent writes a new file.

Templates and file readers must agree on **newlines and encoding**. Never use `trim()` to "clean" a password, since whitespace can be a valid part of a secret value. The illustrative template uses whitespace-trimming markers at template boundaries; for secrets containing newlines or structured payloads, pick an explicit escaped format and matching parser.

**Spring Boot config import** can also read files at startup—for example via `configtree` when filenames match property names. However, importing config **does not automatically refresh live beans** when Agent rewrites files. Standardize on a single explicit reload mechanism rather than assuming two tools synchronize automatically.

### What Must Happen When Agent Updates a Secret?

| Secret | What Agent can update | What the application still must do |
| --- | --- | --- |
| KV v2 | Re-render values on static secret polling interval | Reload config or rolling restart if values were snapshotted at boot |
| Dynamic database credentials | Renew/re-fetch per lease and render new username/password | Swap pool credentials, open new connections, close old ones |
| PKI cert/private key | Render cert/key/chain per backend and template semantics | Reload `SSLContext`, server certificate, or restart/reload listener |
| API key | Render new value from Vault when data changes | Refresh HTTP client/config; retire old key per target system |
| Transit key | Normally **no need to render private encryption keys** | Java calls Transit API via Spring Vault / proxy for crypto operations |

Never use Agent to export raw Transit encryption keys to files just because the application needs encryption: the safe pattern keeps Transit keys inside Vault and invokes encrypt/decrypt APIs under scoped permissions.

## 7. Integrating Spring Cloud Vault with an Authenticated Proxy

If Java still needs `VaultOperations` to call KV, PKI, Transit, or other engines, you can let **Vault Proxy** maintain the Auto-Auth token and route API requests through the proxy.

### 7.1. Vault Proxy Performs Auto-Auth and Attaches Tokens

Illustrative **Vault Proxy** HCL config with a loopback-only listener and an appropriately authorized Kubernetes service:

```hcl
vault {
  address = "https://vault.internal.example:8200"
  ca_cert = "/etc/vault/ca.pem"
}

auto_auth {
  method "kubernetes" {
    mount_path = "auth/kubernetes"
    config = {
      role = "orders-api"
    }
  }
}

listener "tcp" {
  address = "127.0.0.1:8100"
  tls_disable = true
}

api_proxy {
  use_auto_auth_token = "force"
}
```

**`use_auto_auth_token = "force"`** instructs the proxy to always use the Auto-Auth token for requests forwarded to Vault, even if a client supplies another `X-Vault-Token`. If set only to `true`, the proxy uses the auto-auth token when the client sends **no** token, whereas requests carrying a token may use the client's token. When delegating all authentication to the proxy, `force` keeps the responsibility boundary cleaner.

`tls_disable = true` applies strictly to the proxy's **loopback listener** in this example, not the connection from proxy to Vault. Upstream Vault still uses **HTTPS with valid CA verification**. If the proxy could be reached over any network outside the Pod/host, secure or block external exposure immediately: any process able to hit the listener gains **the Proxy identity's permissions** across its ACL scope. Containers inside a Kubernetes Pod share a network namespace, so audit every process running in the Pod.

### 7.2. Spring Cloud Vault App Without Self-Login

Example `application.yml`:

```yaml
spring:
  cloud:
    vault:
      uri: http://127.0.0.1:8100
      authentication: NONE
      fail-fast: true
      kv:
        enabled: true
        backend: secret
```

With `authentication: NONE`, Spring Cloud Vault does not activate `ClientAuthentication`/`SessionManager` to log in. Client requests go to the proxy; **the proxy owns the token**. `fail-fast` simply makes the app fail startup if Vault is unreachable during initialization; adjust if degraded startup is intended.

Use `authentication: NONE` **only when the local endpoint provides proxy-layer authentication**; pointing directly at the Vault server without a token causes ACL-protected APIs to fail. In plain Spring Vault without Spring Cloud Vault, configure a client without token-session management pointing to the proxy per your version's API. Do not copy `spring.cloud.vault.*` properties into a project lacking Spring Cloud Vault and expect them to take effect.

**On the Java side**, once `VaultOperations` is properly wired, the app uses standard Vault APIs:

```java
import java.nio.charset.StandardCharsets;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTransitOperations;
import org.springframework.vault.support.VaultTransitContext;

@Service
public class PaymentReferenceEncryption {

    private final VaultTransitOperations transit;

    public PaymentReferenceEncryption(VaultOperations vault) {
        this.transit = vault.opsForTransit("transit");
    }

    public String encryptReference(String reference) {
        return transit.encrypt(
            "payments",
            reference.getBytes(StandardCharsets.UTF_8),
            VaultTransitContext.empty());
    }
}
```

From the Java code's perspective, it never needs the proxy's client token. However, it still must handle Vault errors, keep sensitive plaintext/ciphertext out of logs, and apply operation-appropriate timeouts/retries. Proxy token/lease renewal does not mean Vault Transit stores encrypted data for you: **the application still persists its own ciphertext**.

### 7.3. Legacy Agent API Proxy

If existing infrastructure runs **Vault Agent listener + API proxy**, Spring Cloud Vault can work similarly with `authentication: NONE`. However, per current Vault documentation, **Agent's API proxy is deprecated**; plan migrating proxying to Vault Proxy while keeping Vault Agent for template rendering where needed. Never assume every `api_proxy` and `cache` parameter behaves identically across versions—verify against your actual Vault/Agent/Proxy release.

## 8. Token Sink: When Does an Application Need the Raw Token?

A token sink lets Agent write newly minted tokens to a location readable by another program. Example:

```hcl
auto_auth {
  method "kubernetes" {
    config = {
      role = "orders-api"
    }
  }

  sink "file" {
    config = {
      path = "/run/vault-auth/token"
    }
  }
}
```

This is an **illustrative sink snippet** that must be combined with `vault` blocks and proper container/mount settings; never paste multiple arbitrary `auto_auth` blocks into one file.

Cautions:

- A token is a **bearer credential**: any process able to read the file gains that token's policy scope.
- The sink requires tight file permissions, an appropriate volume, and consistent owner/UID/GID. Never put token files in images, Git, ConfigMaps, stdout, or logs.
- Agent may write a **new token** upon re-authentication. A client reading the token **only once at startup** keeps the stale token and hits 403s after rotation; design active change detection and refresh.
- Spring Vault `authentication: TOKEN` uses a configured token; it **does not automatically become a file-watching token-sink manager** just because a token file exists. If avoiding token observation is the goal, the proxy model is usually cleaner.
- Sinks support wrapping/encryption options, but the reader must handle the format and lifecycle properly. When a sink writes a wrapped token, `creation_path` is typically `sys/wrapping/wrap`, not the underlying login path.
- Using the `token_file` auto-auth method to read an existing token is handy for learning, yet HashiCorp **does not recommend it for production**; in production prefer real workload authentication methods.

In template-only workflows, consider **omitting token sinks entirely** if Java doesn't need a token; fewer credential copies are easier to govern.

## 9. Combining with KV, Transit, PKI, and Leases

Larger architectures often combine patterns by secret category:

| Need | Typical integration | Notes |
| --- | --- | --- |
| Startup-only KV secret | Agent renders to volume; Spring Boot reads at boot | KV updates do not auto-refresh all beans |
| KV v2 with writes / versioning / CAS | Direct Spring Vault or via proxy | Client needs typed KV v2 APIs and read/update ACLs |
| Dynamic database credentials | Agent templates or Spring Vault + lease integration | Design pool renewal/recreation, expiry, and revocation |
| Transit encrypt/decrypt | Direct Spring Vault `opsForTransit` or via proxy | Never render Transit keys to files; protect plaintext and ciphertext |
| PKI certificates | Agent cert/key/chain templates or Spring Vault `opsForPki` | Monitor `NotAfter`, TLS reload, and revocation |
| Wrapping token / AppRole bootstrap | Agent Auto-Auth or Spring Vault AppRole auth | Distinguish single-use wrapping tokens from login tokens |
| Token rotation | Agent/Proxy or `SessionManager` per architecture | Avoid two token managers fighting on the same call path |

Using **Agent rendering** for dynamic DB passwords does not turn them into static secrets. Vault can still revoke or expire leases; Agent can render a new username/password while the pool holds old connections. Testing rotation at the application connection layer is mandatory before claiming credential rotation works.

For **PKI**, Agent writing a new certificate/key file does not mean the HTTPS server loaded it. For **Transit**, Agent may authenticate a proxy, while Spring Vault still invokes encryption operations and the application manages plaintext/ciphertext.

## 10. Which Model Should Your Java Application Choose?

| Situation | Well-founded choice |
| --- | --- |
| New Spring Boot app heavily using Vault APIs (KV v2, Transit, PKI) | Direct Spring Vault when workload auth/TLS is straightforward to configure |
| Legacy app without a Vault client needing a few file-based secrets | Vault Agent Auto-Auth + templates |
| Organization centralizes auth/renewal outside apps while Java still calls Vault APIs | Spring Vault via **Vault Proxy** |
| Kubernetes setup injecting secret files without changing Java code | Vault Agent Injector + volume + templates |
| App needs runtime password/cert rotation | Choose a model with tested **reload/reconnect** mechanics; Agent alone won't solve that step |
| Workload cannot share identity/process trust with a sidecar proxy in the same Pod | Revisit deployment boundaries; consider direct Spring Vault authentication |

No single option always wins. The deciding factors are **who owns the client token**, **who calls Vault APIs**, **who installs fresh secrets into live components**, and **what trust boundaries exist among processes sharing Vault permissions**.

### Architecture Questions Before Deciding

1. Is the workload identified via service account, AppRole, or cloud IAM?
2. Does it need direct Transit/PKI/KV-version APIs or just a few secret files?
3. If Agent/Proxy stops, how long can the app keep operating on existing secrets?
4. If the token is revoked, which component re-logs in?
5. If a database lease expires, which component swaps pool credentials?
6. If a template updates, what triggers Java to reload or restart?
7. Which processes/containers can read the token sink, secret volume, or loopback listener?
8. Are policies scoped strictly to the exact mounts, paths, and capabilities needed?

## 11. Vault Permissions and Runtime Configuration

On the Vault side, bind the Kubernetes auth role to the **designated service account and allowed namespace**, attaching a policy limited to required endpoints. Example workload both reading KV v2 and encrypting via Transit:

```hcl
path "secret/data/apps/orders" {
  capabilities = ["read"]
}

path "transit/encrypt/payments" {
  capabilities = ["update"]
}
```

Never grant `transit/decrypt/payments` if the workload only encrypts. Never grant `sys/mounts/*`, `auth/token/create`, `pki/roles/*`, or `database/config/*` just because Agent or Proxy performs Auto-Auth. Authenticating via Agent does not change which capabilities Vault checks on each request.

Inside a Pod, rendered files and loopback listeners usually sit inside the **shared trust boundary of the Pod**. If the Pod runs other sidecars or multiple app processes, verify whether they can read volumes or call the listener. Bind listeners strictly to loopback, restrict file permissions, dedicate namespaces/service accounts, and apply container security contexts and network policies. Never place a broad-privilege Agent token into an environment mixing untrusted workloads.

### Sound Startup Flow

```mermaid
sequenceDiagram
    participant K as Kubernetes identity
    participant A as Vault Agent/Proxy
    participant V as Vault server
    participant J as Java application

    K->>A: Provides service account identity
    A->>V: Kubernetes login
    V-->>A: Vault token + policies + TTL
    A->>V: Read secrets / proxy ready
    V-->>A: Secrets or responses
    A-->>J: Render files or serve proxy requests
    J->>J: Validate and load configuration
    Note over A,J: Token renewal and secret reload are two separate tasks
    A->>V: Renew/re-login per config
    V-->>A: Extended token / fresh token
```

Set readiness/liveness probes based on real needs: an app must not mark itself **ready** if a mandatory DB password file hasn't been rendered yet, or if the proxy it relies on isn't serving yet. However, never treat an HTTP 200 from `/sys/health` as proof that the workload has sufficient permissions, fetched the right secrets, or can execute business operations.

## 12. Troubleshooting and Observability

| Symptom | First thing to check | Resolution |
| --- | --- | --- |
| Agent fails to log in | Kubernetes service account token, auth mount, Vault role binding, TLS | Fix role/service account/CA; never hard-code a root token |
| Agent logs in but cannot read secret | Vault token policies, KV v2 path, namespace | Check `secret/data/...` and `read` capability |
| Secret file never appears | Injector annotations, mounts, template syntax, permissions, Agent logs | Inspect init/sidecar Agent and template rendering |
| File exists but Java cannot read it | Volume mount, UID/GID, file mode | Adjust file/volume permissions following least privilege |
| Agent renders new file but app uses old value | Beans/DataSource/TLS did not reload | Implement reload/rollout mechanics and test at runtime |
| Proxy accepts requests but Vault returns 403 | Proxy not injecting auto-auth token, insufficient ACLs | Check listener, `api_proxy.use_auto_auth_token`, Vault policy |
| Spring Cloud Vault `authentication: NONE` gets 403 pointing directly at Vault | No token attached to request | Point to the proxy endpoint or switch to direct Spring auth |
| App starts failing after several hours | Token renewal/re-login, secret lease/TTL, proxy down | Separate token TTL from secret leases and refresh schedules |
| DB connections fail after rotation | Pool retained stale credentials | Update credentials and evict/recreate connections cleanly |
| Failure happens on only one Pod | Sidecar Agent state, wrong identity, bad cert/trust | Compare service accounts, Vault roles, policies, Agent configs, and Pod events |

**Appropriate telemetry:** Auto-Auth state and last re-login timestamp, template error counts, age of rendered secrets, remaining cert/lease lifetime, 403/429/5xx rates, Vault latency, file-update-to-app-reload lag, and connection pool init/refresh errors.

**Never log:** Vault tokens, service account JWTs, SecretIDs, secret file contents, private keys, DB passwords, Transit plaintext, or full HTTP responses containing secrets. Vault audit logs help trace paths, operations, and identities—distinguish calls rendered by Agent, forwarded by Proxy, or issued directly by Spring Vault.

### A Subtle Design Bug: Fresh Token, Stale App Token

Agent Auto-Auth might re-login and update a token sink while a Java app running Spring Vault `TokenAuthentication` initialized from the old token at startup. Spring Vault **does not automatically pick up** the new token just because the sink file changed. Avoid this by choosing one clear architecture: either the app manages auth/sessions itself via Spring Vault, or it routes through a proxy managing tokens. If a sink is mandatory, build and test an active token-refresh mechanism.

## 13. Integration Testing: Verifying Responsibility Boundaries

Realistic tests require an isolated dev/test Vault, a test Kubernetes service account or mockable auth method, test engines, and test policies. Never rely on a root token for workload-auth tests because root tokens mask permission bugs.

| Scenario | What to verify |
| --- | --- |
| Agent Auto-Auth with `orders-api` service account | Login mints a token carrying the exact role policy and namespace |
| Pod with a different service account/namespace | Cannot obtain read access to `orders-api` secrets |
| Agent Injector KV v2 | File matches `.Data.data.db_password` with restrictive read permissions |
| KV secret updated | Agent re-renders per config; Java reloads or rolls out cleanly |
| Vault token revoked / TTL expired | Agent/Proxy re-authenticates if method and policy allow; app recovers cleanly |
| Dynamic DB password lease expires | Re-issuance + DB connections swap credentials rather than keeping broken pool |
| Spring Cloud Vault via proxy (`authentication: NONE`) | Requests without Vault tokens pass through proxy and succeed |
| `authentication: NONE` pointed straight at Vault | Rejected at token-protected endpoints; never passes accidentally via root token |
| Sibling process calling localhost listener | Evaluate blast radius under proxy identity; confirm Pod boundary |
| Proxy/Agent sidecar stops | App readiness and retry/failure policy behave as expected |
| Transit and PKI via proxy | Method-level ACLs; no unnecessary decrypt or issue capabilities |
| Missing secret file or missing field | Startup fails with a clear cause without logging secrets |

You can write pure Java unit tests for `DatabasePasswordSource` by injecting a test `Path` instead of hard-coding it—verifying empty files, Unicode characters, newlines, and read permission errors. Integration tests must also verify **re-rendering on secret updates** and **actual client behavior**, such as opening new DB connections after password rotation, since file-read unit tests cannot prove a connection pool reloaded.

### Mini Lab

A team runs `orders-api` needing Transit encryption for orders and KV v2 secret reads. They deploy Spring Boot on Kubernetes with Vault Agent Injector. Compare two options:

1. **Agent renders KV password; Spring Vault uses Kubernetes auth directly for Transit.** Two separate auth clients/tokens exist; configure distinct permissions, config, and monitoring for each identity. Agent rendering a secret does not affect Spring Vault's `SessionManager`.
2. **Vault Proxy runs Kubernetes Auto-Auth; Spring Cloud Vault (`authentication: NONE`) calls both KV and Transit through the proxy.** Proxy holds the token; Java still uses typed APIs and stores ciphertext. Agent templates aren't needed if the app fetches KV via API and manages refresh cleanly.

Pick one option and explain: which processes can exercise `transit/encrypt/payments`, who holds the token, what happens when the token is revoked, and how you would test a 403 failure occurring 30 minutes after startup.

## 14. Self-Assessment Questions

1. What shared problem do Vault Agent Auto-Auth and Spring Vault `SessionManager` both solve?
2. Why isn't Vault Agent rendering a new secret file sufficient to update a Spring Boot `DataSource`?
3. When should you pick Agent templates, when Vault Proxy, and when direct Spring Vault?
4. In the proxy model, why must `spring.cloud.vault.authentication: NONE` be paired with `use_auto_auth_token`?
5. How does `use_auto_auth_token: true` differ from `"force"` for requests already carrying a token?
6. Why must a `127.0.0.1:8100` listener inside a Pod still be treated as sensitive access?
7. Why does a token sink need a reload strategy if Agent re-logs in and writes a new token?
8. Why are token TTL and DB lease TTL not the same lifetime?
9. If an application only encrypts via Transit, which Vault policy path must NOT be granted?
10. What evidence proves a rotation test actually reached the connection pool?

**Hints:** (1) logging in, holding, and renewing client tokens; (2) beans/pools already loaded old values; (3) file-based config / proxy auth / direct typed Java auth; (4) without the proxy attaching a token, Vault rejects requests; (5) `true` only injects when missing, whereas `force` always uses the proxy's token; (6) sibling processes in the same network namespace can call it; (7) clients reading the token once retain expired tokens; (8) Vault API permission differs from credential validity lifecycle; (9) `transit/decrypt/*`; (10) new connections use new credentials and old connections are drained/handled.

## References

- [HashiCorp Vault — Vault Agent](https://developer.hashicorp.com/vault/docs/agent-and-proxy/agent): Auto-Auth, templating, caching, supervisor, and Agent API proxy deprecation status.
- [HashiCorp Vault — Auto-Auth](https://developer.hashicorp.com/vault/docs/agent-and-proxy/autoauth): auth methods, sinks, renewal, and wrapped token details.
- [HashiCorp Vault — Kubernetes Auto-Auth Method](https://developer.hashicorp.com/vault/docs/agent-and-proxy/autoauth/methods/kubernetes): token paths and Kubernetes roles.
- [HashiCorp Vault — Agent Templates](https://developer.hashicorp.com/vault/docs/agent-and-proxy/agent/template): templates, rendering, lease renewal, and static secret polling.
- [HashiCorp Vault — Agent Injector](https://developer.hashicorp.com/vault/docs/deploy/kubernetes/injector): init/sidecar modes, volumes, and Pod annotations.
- [HashiCorp Vault — Agent Injector Annotations](https://developer.hashicorp.com/vault/docs/deploy/kubernetes/injector/annotations): `agent-inject-secret`, `agent-inject-template`, `role`, and file permissions.
- [HashiCorp Vault — Vault Proxy API Proxy](https://developer.hashicorp.com/vault/docs/agent-and-proxy/agent/apiproxy): API proxy background and `use_auto_auth_token`; compare with the newer Vault Proxy.
- [Spring Cloud Vault — Authentication](https://docs.spring.io/spring-cloud-vault/reference/authentication.html): integrating Vault Agent/Proxy with `authentication: NONE`.
- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html): `ClientAuthentication`, `SessionManager`, and token auth.
- [Spring Vault — Vault Client Access](https://docs.spring.io/spring-vault/reference/vault/vault-client.html): Spring Vault client/API layers.
