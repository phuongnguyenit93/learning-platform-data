# Direct Client Calls vs. Reading Agent-Rendered Data

In the **Application Integration** chapter, a key architectural decision is whether **the Java application calls HashiCorp Vault directly** or **reads secret files prepared by Vault Agent**. Both approaches can deliver the same data from KV, Database, or PKI, yet they differ in where authentication happens, when reads occur, token/lease lifecycles, data freshness, and how the application handles errors.

In the **SPRING_VAULT** module, we use Spring Vault with `VaultTemplate`/`VaultOperations`, workload authentication, least-privilege policies, KV secrets, Transit encryption, PKI, tokens/leases, and integration testing. Not every service needs to speak Vault's API: a legacy service, a third-party binary, or an app reading config only at startup can consume Agent-rendered files. Conversely, apps that actively read secrets, invoke Transit, request certificates, or control API errors per operation typically need a direct client.

Throughout this lesson, assume KV v2 is mounted at `secret/`, and a record containing `apiKey` for the `orders` service resides at logical path `orders/config`. The same key can be retrieved via:

- **Direct client**: `VaultOperations.opsForKeyValue("secret", KV_2).get("orders/config")`.
- **Vault Agent template**: Agent reads `secret/data/orders/config` and writes `apiKey` to `/vault/secrets/orders-api-key`; Java reads that file.

Examples use dummy key strings in a test environment. Never place real API keys, Vault tokens, or private keys into source code, logs, or Git repositories.

## 1. Two Different Data Flows

### Model A — Java Application Calls Vault Directly

~~~mermaid
sequenceDiagram
    participant App as Spring Boot + Spring Vault
    participant Auth as Vault Auth
    participant KV as Vault KV v2
    App->>Auth: Log in with workload identity
    Auth-->>App: Vault token + policies + TTL
    App->>KV: GET secret/data/orders/config
    KV-->>App: data.data.apiKey
    App->>App: Validate and use apiKey
    Note over App,Auth: Spring Vault manages session/token per config
~~~

The application knows where Vault lives, which authentication method to use, and which engine to call. Spring Vault builds the HTTP client, attaches tokens, and parses responses. For KV v2, the higher-level API handles the `data/` path difference and JSON structure; business code does not manually concatenate every endpoint.

When business code calls `get(...)`, it performs **one Vault query at the moment of the call**. If the application caches the result or loads it via a startup config class, later uses can still see stale data. Thus "calling directly" **does not automatically** mean every request queries the latest value.

### Model B — Vault Agent Reads and Writes Files for the App

~~~mermaid
sequenceDiagram
    participant Agent as Vault Agent
    participant Auth as Vault Auth
    participant KV as Vault KV v2
    participant File as Shared secret volume
    participant App as Spring Boot
    Agent->>Auth: Auto-auth with workload identity
    Auth-->>Agent: Vault token + TTL
    Agent->>KV: GET secret/data/orders/config
    KV-->>Agent: data.data.apiKey
    Agent->>File: Render /vault/secrets/orders-api-key
    App->>File: Read string from file
    File-->>App: apiKey
    Note over Agent,File: Agent handles updates/renewals per secret type
    Note over File,App: Java must apply the new data
~~~

Vault Agent runs alongside the application, typically as a separate process or a Kubernetes **sidecar**. Agent can auto-authenticate, fetch secrets, maintain tokens/leases per secret type, and render data into files via Consul Template. Java simply reads a file and may not need the Spring Vault dependency on this secret-consumption path.

With the Kubernetes Vault Agent Injector, an **init container** typically prepares secrets before the app container starts, while a **sidecar** continues rendering while the app runs; exact behavior depends on annotations and configuration. Data is commonly shared under `/vault/secrets`. Agent can serve only the secrets permitted by **Agent's identity policy**. The app does not need a Vault token if it only reads rendered files.

**Decision point:** Agent writing a new file does not mean Spring Boot beans, connection pools, or HTTP clients automatically re-read the file. Updating in-memory state or opening new connections remains the responsibility of the application/platform.

## 2. Comparison Table for Choosing

| Criterion | Direct Spring Vault calls | Reading Vault Agent-rendered files |
| --- | --- | --- |
| Who authenticates to Vault? | Application process / Spring Vault client | Vault Agent auto-auth |
| Who holds the Vault token? | App client's session/token manager | Agent; app reading files needs no token |
| Who calls secret engine APIs? | Spring Vault code (`VaultOperations`, `VaultTemplate`) | Agent templates calling `secret` / `pkiCert` |
| Data read by the app | Live response from Vault at call time, unless cached | Snapshot of file contents at read time |
| When Vault is briefly down | New calls may fail immediately | Rendered file may still be readable, though freshness/TTL may no longer hold |
| When a secret changes | App must re-call or refresh per design | Agent may re-render; app still has to reload/re-read |
| When token expires | Client/session manager handles renewal/login per config | Agent auto-auth/renews per config |
| When a dynamic lease expires | App/secret-lease component must renew or issue new credentials | Agent manages the template's secret lease; app must adopt new values |
| Dynamic operations like Transit sign/encrypt | Well-suited since each call needs per-request input/output | Template files cannot replace per-request cryptographic operations |
| Secret surface on filesystem | Avoids secret files unless app writes them itself | Secret exists in file/volume: must control UID/GID, permissions, backups |
| Error visibility | Vault errors surface directly in Java code/metrics | Must monitor Agent, rendering, files, and Java runtime |
| Reuse with non-Vault-aware apps | Requires API/SDK integration | Easier: app just reads regular files |

**Neither choice is universally best.** If business logic must call Transit per transaction to encrypt payloads, a direct client is usually cleaner. If an app only reads config files or is third-party software without a Vault SDK, Agent templates reduce integration work. Many systems combine both: Agent provides static startup files while Java calls Vault directly for parameterized runtime operations.

## 3. Preparing the Same Secret and Read Permissions

Suppose KV **version 2** is mounted at `secret/` with logical key `orders/config`. Sample lab payload:

~~~json
{
  "apiKey": "DEMO_ONLY_NOT_A_REAL_SECRET"
}
~~~

In the Vault CLI, an operator creates the test entry:

~~~bash
# Use dummy values only in labs; never pass real secrets on a public CLI.
vault kv put -mount=secret orders/config \
  apiKey="DEMO_ONLY_NOT_A_REAL_SECRET"

vault kv get -mount=secret orders/config
~~~

The underlying KV v2 HTTP API reads via `GET /v1/secret/data/orders/config`. Relevant Vault ACL policy:

~~~hcl
# Minimal policy for the role/workload reading data.
path "secret/data/orders/config" {
  capabilities = ["read"]
}
~~~

In the **direct** approach, this policy attaches to the token Spring Vault receives through application auth. In the **Agent** approach, this policy attaches to Agent's Vault role, such as a Kubernetes role bound to the Pod's service account. The data-path policy is identical, while token ownership and observability differ.

Path distinctions:

| Context | Path |
| --- | --- |
| KV logical path, used with `VaultKeyValueOperations` | `orders/config` |
| KV mount, passed to `opsForKeyValue` | `secret` |
| KV v2 HTTP API | `secret/data/orders/config` |
| Vault Agent template `secret` function | `secret/data/orders/config` |
| Local rendered file | `/vault/secrets/orders-api-key` |

On KV v1, endpoint structure and response mapping **differ from KV v2**. Never blindly use `.Data.data` across every engine, and never prepend `data/` to `get(...)` when using Spring Vault's `KV_2` API.

## 4. Approach A: Direct Reads with `VaultOperations`

A Spring Boot app configured with Vault endpoint, CA trust, workload authentication, and a `VaultOperations` bean can read data like this:

~~~java
import java.util.Map;

import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

// Shared interface for both secret-retrieval approaches in this lesson.
interface OrdersApiKeySource {
    String currentApiKey();
}

@Service
@Profile("vault-direct")
public class DirectVaultApiKeySource implements OrdersApiKeySource {

    private final VaultKeyValueOperations kv;

    public DirectVaultApiKeySource(VaultOperations vault) {
        this.kv = vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    @Override
    public String currentApiKey() {
        VaultResponse response = kv.get("orders/config");
        if (response == null) {
            throw new IllegalStateException(
                    "KV secret orders/config not found");
        }

        Map<String, Object> data = response.getRequiredData();
        Object value = data.get("apiKey");
        if (!(value instanceof String key) || key.isEmpty()) {
            throw new IllegalStateException("KV secret missing apiKey");
        }

        return key;
    }
}
~~~

This example requires Java 17+ for pattern matching `instanceof String key`. `@Profile("vault-direct")` merely illustrates selecting an implementation; activate the appropriate profile and configure `VaultOperations` in a real app.

Benefits of `opsForKeyValue("secret", KV_2)`:

- Separates logical paths from KV v2 HTTP paths, reducing `/data/` mistakes.
- Returns Java response objects instead of requiring manual raw JSON parsing.
- Uses the configured Vault session manager / HTTP transport without manually attaching `X-Vault-Token` in every business method.
- Can be extended with metadata/version-aware KV APIs when version tracking or CAS conditions are needed.

However, the application must decide when `currentApiKey()` is called. Calling it on every outbound request adds a round-trip to Vault. Calling it once at startup and caching the string in a field means **the secret does not auto-update** when KV changes. You can add a TTL cache, controlled refresh, or event-driven reload, balancing freshness against Vault load.

### Token Lifecycles and Errors in a Direct Client

Spring Vault supports session management; with proper authentication/renewal configuration, the client manages tokens per policy. Never assume every token type is renewable: batch tokens, periodic tokens, `max_ttl`-capped tokens, and AppRole/Kubernetes auth each have distinct rules.

Classify at least these cases:

| Scenario | Application behavior |
| --- | --- |
| Workload login fails | No valid token; report clear failure; verify auth mount/role and policy |
| `403 permission denied` reading KV | Check `secret/data/orders/config` policy; never return an empty string as a valid secret |
| `404` / missing entry | Fail per mandatory-secret contract; never invent a default secret |
| Timeout / 429 / 5xx | Bounded retries with backoff/jitter where safe; maintain circuit breakers and load limits |
| Secret updated in KV | Re-read or refresh cache; avoid holding old keys indefinitely |
| Dynamic credential lease expired | Replace connection/credentials; never assume token renewal renews secret leases |

For Transit/PKI, APIs require dynamic per-request inputs (plaintext to encrypt, CSRs, TTLs, principals), so the KV read flow above **cannot replace** dedicated `opsForTransit()` or `opsForPki()` operations.

## 5. Approach B: Vault Agent Renders Files

Vault Agent performs **auto-auth** and uses Consul Template to read secrets and write files. The HCL example below targets Agent running inside a Pod with a Kubernetes service-account token and configured Vault Kubernetes auth; operators adjust Vault URLs, CA paths, and filesystem permissions for the real environment.

~~~hcl
vault {
  address = "https://vault.example.internal:8200"
  ca_cert = "/etc/vault/tls/ca.pem"
}

auto_auth {
  method "kubernetes" {
    mount_path = "auth/kubernetes"
    config = {
      role       = "orders-file"
      token_path = "/var/run/secrets/kubernetes.io/serviceaccount/token"
    }
  }
}

template_config {
  static_secret_render_interval = "1m"
  exit_on_retry_failure = true
}

template {
  # KV v2: values live inside .Data.data.
  contents = "{{ with secret \"secret/data/orders/config\" }}{{ .Data.data.apiKey }}{{ end }}"
  destination = "/vault/secrets/orders-api-key"
  perms = "0440"
  backup = false
  error_on_missing_key = true
}
~~~

Key details:

1. `auto_auth.method "kubernetes"` uses the Pod's service account identity to obtain a Vault token; **role `orders-file`** must be bound to the right Kubernetes service account/namespace with KV read policy.
2. `secret "secret/data/orders/config"` queries the **KV v2** endpoint. `.Data.data.apiKey` reflects the engine's response structure, not a Java property.
3. `destination` is a **local file path**, not a Vault path or application URL.
4. `perms="0440"` avoids overly permissive defaults; ensure Agent and app UIDs/GIDs can access it as designed. If users differ, configure shared groups/volume permissions properly.
5. `backup=false` prevents keeping a previous backup copy of the secret file via template backup; still review volume-level backup policies.
6. `error_on_missing_key=true` prevents missing fields from silently rendering `<no value>`. `exit_on_retry_failure` controls Agent error behavior on retry failures, though it cannot replace Java-side file validation.
7. `static_secret_render_interval="1m"` sets the polling/rendering interval for non-leased secrets like KV v2; **it is not an instant push mechanism** when Vault changes.

This example **omits a token `sink`** because it only renders secrets: the app never needs a Vault token. If Agent also proxies Vault calls or the system uses a token sink, evaluate token read permissions and auth flows as a separate design.

### Using Vault Agent Injector on Kubernetes

With Vault Agent Injector installed and configured, a Pod can request rendering via equivalent annotations:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-demo
  annotations:
    vault.hashicorp.com/agent-inject: "true"
    vault.hashicorp.com/role: "orders-file"
    vault.hashicorp.com/agent-inject-secret-orders-api-key: "secret/data/orders/config"
    vault.hashicorp.com/agent-inject-template-orders-api-key: |
      {{- with secret "secret/data/orders/config" -}}
      {{ .Data.data.apiKey }}
      {{- end -}}
    vault.hashicorp.com/agent-inject-perms-orders-api-key: "0440"
spec:
  serviceAccountName: orders-app
  containers:
    - name: orders
      image: example.invalid/orders-demo:1.0
      # App must read /vault/secrets/orders-api-key once available.
~~~

This illustrates annotations, not a complete production manifest. The image is a dummy name. Injector typically uses an init container to seed initial data and a sidecar to keep rendering; verify annotations controlling init/sidecar behavior and your actual injector version. **Init-only mode** means data renders once and never updates during the Pod's lifetime.

To write to a different filename, configure `destination` or the matching annotation and update the Java path. The default `/vault/secrets/orders-api-key` applies inside the mounted Pod/volume only. Never assume Agent writes files onto the host or another Spring Boot machine.

## 6. Java Reading Agent-Rendered Files

Sharing the same `OrdersApiKeySource` interface from Section 4, the file-based implementation needs only Java NIO:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;

@Service
@Profile("vault-file")
public class AgentFileApiKeySource implements OrdersApiKeySource {

    private static final Path SECRET_FILE =
            Path.of("/vault/secrets/orders-api-key");

    @Override
    public String currentApiKey() {
        try {
            // Read on demand to pick up current file contents.
            String key = Files.readString(SECRET_FILE, StandardCharsets.UTF_8);
            if (key.isEmpty() || key.isBlank()) {
                throw new IllegalStateException(
                        "Agent secret file is empty or blank");
            }
            // Do not trim/strip the secret: that could alter the real value.
            return key;
        } catch (IOException e) {
            throw new UncheckedIOException(
                    "Unable to read Agent-rendered secret file", e);
        }
    }
}
~~~

In a single deployment, activate either `vault-direct` or `vault-file` so Spring registers one `OrdersApiKeySource` bean. With files, the app **holds no Vault token** and needs no knowledge of the `secret/` mount. However, the runtime still needs file read permissions, the right path, valid formatting, and error handling if the file is missing or unreadable.

Example using the latest value on outbound requests:

~~~java
import org.springframework.http.HttpHeaders;

HttpHeaders headers = new HttpHeaders();
headers.set("X-API-Key", apiKeySource.currentApiKey());
// Use headers inside a TLS-protected HTTP request.
~~~

If code reads the secret **once at startup** and stores it in a singleton HTTP client, Agent rendering a new file **does not update** the header cached in that client. Re-reading on demand as shown is simple for illustration; high-throughput systems can use a controlled cache/refresh with synchronized updates and bounded staleness.

### Importing Files into Spring Boot Config vs. Runtime Re-Reading

For `.properties` files rendered by Agent, an app can also configure:

~~~yaml
spring:
  config:
    import: "file:/vault/secrets/orders.properties"
~~~

Spring Boot imports the config file **while building the `Environment` at startup**. Subsequent file rewrites by Agent **do not automatically update** existing `@Value` fields, `@ConfigurationProperties` beans, or connection pools. If the file is mandatory, omit the `optional:` prefix to fail fast when missing.

When Agent templates generate `.properties`, ensure special characters in secrets are properly escaped per Java Properties rules; without safe escaping rules, prefer JSON/keystore formats or single-value files with an explicit contract. Avoid splitting tightly coupled fields across separate files when version consistency is required, since the app could read across two different render cycles.

## 7. Secret "Freshness": The Most Common Misconception

Suppose at time `t0` Agent renders API key `K1`. At `t1` an admin updates KV v2 to `K2`. At `t2` Agent reaches its polling interval and re-renders the file. At `t3` Java reads the file again.

| Time | Vault | Agent file | What Java reads |
| --- | --- | --- | --- |
| `t0` | `K1` | `K1` | `K1` |
| `t1` (KV updated) | `K2` | `K1` | `K1` while reading file |
| `t2` (Agent renders) | `K2` | `K2` | `K2` on next read |
| `t3` (app re-reads) | `K2` | `K2` | `K2` |

*This table illustrates a happy-path timeline, not an update SLA guarantee.*

With a direct client, a KV call **after `t1`** typically observes the new Vault version immediately assuming no caching/replication lag and a successful request. With Agent files, there is delay until Agent polls/renders and then until the app re-reads or reloads. This is **eventual refresh**, not instantaneous synchronous updates.

For KV v2, Agent templates treat secrets as **non-leased static secrets** and re-check on `static_secret_render_interval` (often 5 minutes by default; 1 minute in our example). Thus verifying Agent's token is valid **does not prove** the file contains the newest version.

### Dynamic Secret Leases vs. KV Refresh

- For **KV v2**, static entries have no credential lease; updates rely on Agent polling and app reloads.
- For **Database dynamic credentials**, responses include `lease_id`, `lease_duration`, and `renewable`. Agent templates can renew or fetch new credentials per lease rules. An app reading the file still must update its connection pool / active connections when username/password change, avoiding expired or revoked credentials.
- For **PKI certificates**, Agent provides `pkiCert` to manage certificate re-issuance; even after certificate/key files update, the TLS runtime must reload its SSL context or rolling-restart and verify handshakes.
- For **Transit encrypt/sign**, inputs change per operation; an Agent-rendered static file **cannot** substitute for dynamic cryptographic API responses.

A classic mistake is assuming "Vault Agent renews leases automatically" means "Spring Boot swapped JDBC credentials." Agent only handles **Agent's side** per configuration; updating HikariCP or live connections must be verified separately.

## 8. Security: Where Do Secrets Live and Who Has Access?

### 8.1. When Calling Directly

The Java process holds a Vault token or uses one via its client/session manager, and needs network reachability to Vault. Protect workload auth config, tokens, TLS trust, and in-memory secrets. Never write Vault tokens or secret values into HTTP responses, tracing baggage, exception messages, or logs.

Application policies should restrict access strictly to used endpoints—for example, `read` only on `secret/data/orders/config`. Never grant `sys/mounts`, `sys/auth`, Transit key creation, or PKI admin rights just to read an API key.

### 8.2. When Using Agent Templates

The Vault token stays in Agent, while the **plaintext secret** sits in a shared file. Therefore:

- Set file ownership/group and restrictive permissions. Templates can default to permissive modes (e.g., `0644` if new); set `perms` explicitly for your container setup.
- Control filesystems/volumes. Avoid unnecessary persistent volumes, unencrypted backups, logging file contents, heap/core dumps containing secrets, or baking files into images.
- By default Agent templates may **backup** prior file versions before rendering (`backup=true`); set `backup=false` if you don't want stale copies left behind, and check volume backup rules.
- If the app container runs under a different UID than Agent, configure a shared group or security context. `0440` will **block** the app if UID/GID mismatch.
- Never let the app write to Agent-rendered files. An attacker able to overwrite the file could substitute credentials trusted by Java without touching Vault.
- Distinguish **revoked tokens** from **persisted file data**: revoking Vault's token does not instantly erase already-rendered files from volumes. Revocation/rotation workflows must account for data already on disk and in app memory.

A recent file `mtime` suggests Agent recently rendered, not that the secret is still valid. Combine content validation, Agent health, real expiration times, and functional checks. For dynamic credentials or X.509 certs, never judge validity solely by `mtime`.

## 9. Combining Both: When Does It Make Sense?

Large systems do not have to pick one model for **every** engine:

| Need | Suggested approach | Reason |
| --- | --- | --- |
| Third-party app reading an API key at startup | Agent file rendering | Avoids modifying third-party code to understand Vault |
| Java reading KV config per request with TTL cache | Direct Spring Vault | App controls query timing and error handling |
| Per-request Transit HMAC on unique payloads | Direct Spring Vault | API consumes input and produces output per request |
| TLS cert/key for a reload-capable proxy | Agent `pkiCert` or dedicated PKI controller | File/secret volume fits TLS consumers if reload is tested |
| Java connection pool with dynamic database creds | Lease-aware Spring Vault or Agent + pool reload | Must coordinate leases and active connections together |
| Runtime network can reach local files but not Vault | Agent beside workload talks to Vault | Isolates Vault client outside app process |
| Immediate per-call error diagnosis on Vault failures | Direct client with typed exception handling | App has request context and retry control |

A third variant is **Spring Vault making HTTP calls through Vault Agent's proxy/cache**. There the app **still calls the Vault API** even though the HTTP target is Agent; never confuse this with "Java merely reads Agent-rendered files." Requests, tokens, caching, and Agent proxy behavior must be evaluated separately.

Document the design decision per workload: who authenticates, who owns tokens, who reads Vault, whether data enters via HTTP or files, who triggers refreshes, and what proves new secrets took effect.

## 10. Handling Errors by the Responsible Component

| Symptom | Direct client | Agent file |
| --- | --- | --- |
| `403` error | Check Java token's Vault role/policy, KV v2 path, and namespace | Check **Agent's** Vault role/policy/token and read Agent logs |
| Secret missing | `kv.get(...)` may return `null` or API throws | Agent template fails; file absent or retains stale version depending on state |
| File missing | Not applicable | Inspect Agent init/sidecar, destination, volume mount, UID/GID |
| Secret lacks `apiKey` | Java detects missing field in map | Template must enable `error_on_missing_key`; app still checks for empty files |
| Secret changed but app uses old value | Check cache and whether `get(...)` is re-invoked | Check Agent render interval, whether file changed, and bean/client reload |
| Vault times out | Java call may throw immediately | Agent logs timeout; old file may remain readable with staleness risk |
| Token expired | Java session manager / login | Agent auto-auth/token; file-reading Java may not immediately notice |
| Dynamic credentials revoked | App renews/fetches and updates pool | Agent refreshes; app still must update pool after file updates |

**Safety principle:** never silently substitute dummy strings or expired stale data for missing secrets just to keep running. Separate "secret unavailable," "file unreadable," "secret expired," and "successfully applied." Static configs may have pre-evaluated fallback policies; expired or revoked credentials must fail closed per security requirements.

### Monitor Both Layers

For direct clients, track request latency, auth/403/429/5xx errors, token TTL, KV read counts, and cache hit/age. For Agent, track Agent liveness, auto-auth/retries, render errors, last render timestamp, file age, and signals proving the app **loaded** the new version.

Metric names such as `vault_direct_read_failure_total`, `vault_agent_render_age_seconds`, and `secret_runtime_version_age_seconds` are illustrative Micrometer/Prometheus examples you define yourself—not built-in metrics emitted automatically by Spring Vault or Vault Agent. Never put raw tokens or secrets in metric labels.

## 11. Integration Testing Both Models

Provision a test Vault with KV v2 at `secret/`, secret `orders/config`, one role/policy for direct app access, and another role/policy for Agent. Use Testcontainers/Docker to run Vault and Agent locally, or test the injector/sidecar in a dedicated Kubernetes test namespace with its own service account.

| Test case | Direct Spring Vault | Agent-rendered file |
| --- | --- | --- |
| Initial secret | `get("orders/config")` reads exact `apiKey` | Agent renders file with expected contents |
| Missing `read` policy | Call returns permission error | Agent logs render/403 failure; valid file not created |
| Secret does not exist | Java throws mandatory-secret error | Agent fails on missing secret; app rejects dummy files |
| Missing `apiKey` field | Map validation fails | `error_on_missing_key` fails template; app rejects `<no value>` |
| KV updated from K1 to K2 | Re-calling `get(...)` observes K2 | Wait for Agent render, app re-reads, observes K2 |
| Temporary Vault network loss | `get(...)` fails; retry/circuit breaker per policy | Old file may stay; stale alert fires and validity window enforced |
| Token/role rotation | Client refreshes auth per config | Agent re-authenticates per config; verify logs/health |
| Wrong file permissions | Not applicable | Java hits `AccessDeniedException` and reports clearly |
| Agent stops | Not applicable | App may still read last file; monitoring must detect dead Agent |
| Secret loaded into bean at startup | Does not auto-update with fixed cache | Does not auto-update even after Agent renders new file |
| Never log secrets | Body/token not logged | File contents, tokens, or template values not logged |

To test **freshness**, place dummy values K1/K2 across two KV versions, record change timestamps, and prove each layer adopts K2 in turn. Never assert only that the file exists: verify the **value used by business logic** actually changed.

For leased secrets (Database) and PKI, extend tests to credential/cert expiry, rotation, pool/SSL context updates, and recovery when Vault is unavailable. Static KV tests alone do not cover those behaviors.

## 12. Pre-Deployment Design Checklist

1. **Data source?** KV v1/v2, database creds, PKI, or Transit; are logical and HTTP paths of the engine verified?
2. **Who authenticates?** Java process, Vault Agent, or both; what least-privilege policy does each identity hold?
3. **How do secrets travel?** HTTP response or file; any exposure via logs, backups, volumes, or heap dumps?
4. **When do updates happen?** API re-call, cache TTL, Agent static render interval, lease renewal, or explicit trigger?
5. **Who installs new values?** Do Spring beans, HTTP clients, Hikari pools, TLS contexts, or proxies support refresh?
6. **What if Vault disconnects?** Are failure paths, retry limits, max stale windows, and readiness defined?
7. **How is it verified?** Are K1→K2 transitions, auth failures, bad file permissions, Agent crashes, token/lease expirations, and end-to-end updates tested?

## 13. Key Takeaways

**Direct Spring Vault clients** fit when Java code calls Vault endpoints on demand, controls KV read timing, and handles responses/exceptions directly. **Vault Agent file rendering** fits when separating Vault authentication and secret retrieval from application code—especially for Vault-unaware programs.

The biggest difference lies in **update responsibility**: direct clients must decide when to re-call or refresh caches; Agent must re-fetch and re-render files, and the application must still re-read or reload runtime state. Token renewal, secret lease renewal, file writes, and application reloads are **separate steps**—never infer that one succeeding guarantees the next succeeded automatically.

### Self-Check Questions

1. When KV v2 updates `apiKey` from K1 to K2, why might Java reading an Agent-rendered file still see K1?
2. How does `VaultOperations.opsForKeyValue("secret", KV_2).get("orders/config")` differ from `secret "secret/data/orders/config"` in a template?
3. If Agent successfully renews a database lease while Java's Hikari pool keeps old connections, is the system guaranteed to use the new credentials?
4. When Agent's Vault token is revoked, does the rendered secret file vanish from the volume immediately?
5. Why does `spring.config.import=file:/vault/secrets/orders.properties` not mean all Spring beans automatically hot-reload?
6. For Transit encryption with different payloads per request, would you choose the direct API or Agent-rendered files? Why?
7. If an Agent template sets `perms="0440"` while the app runs under a different UID/GID, what configuration must you inspect?

### References

- [HashiCorp Vault — Vault Agent](https://developer.hashicorp.com/vault/docs/agent-and-proxy/agent)
- [HashiCorp Vault — Vault Agent Templates, renewal, and file permissions](https://developer.hashicorp.com/vault/docs/agent-and-proxy/agent/template)
- [HashiCorp Vault — Vault Agent Injector in Kubernetes](https://developer.hashicorp.com/vault/docs/deploy/kubernetes/injector)
- [HashiCorp Vault — Injector annotations](https://developer.hashicorp.com/vault/docs/deploy/kubernetes/injector/annotations)
- [HashiCorp Vault — Kubernetes Agent Injector examples](https://developer.hashicorp.com/vault/docs/deploy/kubernetes/injector/examples)
- [Spring Vault — Vault Secrets Engines (KV API)](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [Spring Vault — VaultKeyValueOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultKeyValueOperations.html)
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
