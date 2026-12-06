# Seal, unseal, and readiness states of a HashiCorp Vault server

HashiCorp Vault protects secrets with an encryption layer called the **security barrier**. After a Vault server starts, simply having the process running and its HTTP port open is **not enough** for applications to read secrets. The server must be **initialized** and **unsealed**; in an HA cluster, you also need to consider whether a node is **active** or **standby** to route requests properly.

For Java applications using **Spring Vault**, this is foundational knowledge before configuring `ClientAuthentication` and `VaultTemplate`. If Vault is not ready, workload login, KV reads, token/lease renewals, Transit calls, and PKI issuance can all fail. Accurately identifying server status separates infrastructure issues from token, policy, secret path, and API errors.

This lesson belongs to **Vault Foundations**. Sensitive administrative commands are illustrated solely for an **authorized Vault lab**, never for a cluster serving real applications.

## 1. Learning objectives

After this lesson, you can:

1. Explain **seal**, **unseal**, **initialized**, **active**, and **standby** according to the exact role of each state.
2. Distinguish **Shamir unseal** from **auto-unseal via KMS/HSM**, especially the difference between unseal keys and recovery keys.
3. Use `vault status`, `vault operator unseal`, `/v1/sys/seal-status`, and `/v1/sys/health` for their intended purposes.
4. Understand Vault's default health status codes and why a standby node is not necessarily broken.
5. Design availability/readiness checks, retries, and error handling for Spring Vault applications without storing or leaking unseal keys.
6. Design integration tests that verify behavior when Vault is sealed, unsealed, receives an invalid token, or switches HA roles.

## 2. What is sealing and what problem does it solve?

When Vault is **sealed**, the security barrier is locked: Vault cannot serve most operations that access secret data inside its storage backend. Data remains encrypted in storage; **sealing does not delete data**. Specific status diagnostic endpoints may still respond so operators can tell whether the server is sealed or uninitialized.

Vault typically enters the sealed state in these situations:

- The process has just started or restarted and has not yet been unsealed.
- An authorized administrator **explicitly seals** Vault during an operational procedure.
- An event or error occurs in the seal mechanism, depending on seal type and system state.
- A node in a cluster has just been brought up, while other nodes may still be serving normally.

When **unsealed**, Vault can use the required keys to open the security barrier and handle normal requests, **provided** other components such as storage, HA, networking, TLS, and access policies are also healthy. Being unsealed **does not mean** every API returns `200 OK`: requests can still be rejected by auth methods, tokens, ACL policies, or nonexistent paths.

### Visualizing the security barrier

```mermaid
flowchart LR
    A["Vault storage<br/>data stored encrypted"] --> B["Security barrier"]
    K["Unseal mechanism<br/>Shamir or KMS/HSM"] --> B
    B --> C{"Barrier open?"}
    C -->|No: sealed| D["Most secrets APIs unavailable"]
    C -->|Yes: unsealed| E["Auth, ACL, and secrets engines"]
    E --> F["VaultTemplate / Java application"]
```

Viewed along the lifecycle:

```text
Start Vault server
         |
         v
   Initialized?
     |       |
    No      Yes
     |       |
     v       v
 Needs init Sealed?
             |     |
            Yes    No
             |     |
             v     v
          Unseal  Check HA / health
            |              |
            +--------------+
                           v
           Serve permitted APIs
```

Sealing protects access to data inside Vault. It **does not automatically erase** static credentials already read into client memory, does not replace ACL policies, and does not guarantee an external dynamic Database account is invalidated the instant Vault is sealed.

## 3. Distinguishing initialized, sealed, unsealed, and HA role

These are four separate questions:

| Question | State/attribute | Meaning |
|---|---|---|
| Has Vault been set up with initial security material? | `initialized: true/false` | **Initialize** creates the initial structure and foundational key material for the deployment |
| Is the security barrier open? | `sealed: true/false` | **Seal/unseal** governs whether Vault can process most secret operations |
| Which role does this node currently hold? | **active**, **standby**, other HA roles per edition | **HA role** governs request handling/forwarding in a multi-node cluster |
| Is the API the application needs usable? | Health + network/TLS/token/policy/backend | **Purpose-specific readiness**; must account for application context |

Typical states:

| Initialized | Sealed | Observed state | Operational meaning |
|---|---|---|---|
| `false` | Cannot serve secrets yet | **Uninitialized** | Run init only once for a fresh storage/deployment |
| `true` | `true` | **Initialized, sealed** | Requires successful unsealing or fixing auto-unseal failure |
| `true` | `false` | **Unsealed, active** | Node currently serves the active role when HA is in effect |
| `true` | `false` | **Unsealed, standby** | HA node waiting or forwarding; not inherently an error |

An active node also needs healthy storage and networking to serve requests. A standby node may be unsealed yet not handle every operation directly the way the active node does. Depending on HA configuration and request type, Vault may **forward** or **redirect** to active; clients/load balancers must understand the topology.

> **Do not confuse:** `sealed=false` only answers about the security barrier. A `403` from missing token permissions, a `404` from a wrong KV path, or a DNS/TLS issue can all occur while Vault is completely unsealed.

## 4. Initialize vs. unseal

**Initialize (`vault operator init`)** is the **one-time initial setup** for fresh, uninitialized Vault storage. It generates key material and required bootstrap information. In the Shamir model, this process generates **unseal key shares** according to the configured share count and threshold, along with an initial root token.

**Unseal** is the step that opens the barrier for an already initialized Vault. When a node restarts and becomes sealed again, you **do not re-run init**; you run the unseal procedure matching the seal type. In an HA cluster sharing storage, initialized state belongs to the deployment/storage; do not re-initialize individual nodes.

### Initialize example only for a Shamir-sealed Vault lab

```bash
# Run only once on fresh, uninitialized Vault storage in a lab.
vault operator init -key-shares=5 -key-threshold=3
```

Meaning:

- `-key-shares=5`: generates 5 Shamir unseal key shares.
- `-key-threshold=3`: requires at least 3 **distinct** valid shares to reach the unseal threshold.
- The command may also display an **initial root token** and highly sensitive material.

Never run this command against an already initialized Vault or a production Vault holding data. Never copy output containing unseal shares or root tokens into CI logs, tickets, chat, terminal recordings, or repositories. Multi-person key custody/escrow must follow your organization's dedicated security procedures.

With **auto-unseal**, bootstrap output and key types differ: typically **recovery key shares** for quorum-protected administrative tasks, rather than Shamir unseal shares used directly to open the barrier. Never blindly apply Shamir example flags to an auto-unseal deployment.

## 5. Manual unsealing with Shamir shares

In the Shamir model, Vault splits unseal key material into multiple shares and requires reaching a **threshold** to restore barrier unlocking. For instance, `5 shares, threshold 3` requires **3 distinct valid shares**. Submitting the same share repeatedly makes no valid progress.

```mermaid
flowchart TD
    S["Initialized and sealed Vault node"] --> A["Receive valid share #1"]
    A --> B["Receive valid share #2"]
    B --> C["Receive valid share #3"]
    C --> D["Threshold reached"]
    D --> E["Vault unsealed"]
    E --> F["Evaluate active/standby role and health"]
```

Procedure observed in a lab:

```bash
vault status

# Enter shares via interactive prompt; never pass keys as command-line arguments.
vault operator unseal
vault operator unseal
vault operator unseal

vault status
```

Running `vault operator unseal` without a key argument uses the CLI's interactive prompt to accept the share. The example runs three times because the lab threshold is 3; the actual threshold comes from configuration. **Never place real shares into examples, shared environment variables, or command history**. Shares are distributed to key holders under real operational procedures rather than collected onto one machine or person just to complete the command.

During unsealing, `vault status` displays **unseal progress** and **threshold**; once the threshold is met and the barrier opens, `Sealed` changes to `false`. If you mistype or need to restart a partial unseal session, the CLI offers a progress reset mechanism; use it only according to your environment's runbook.

In a manually unsealed HA cluster, nodes typically must be unsealed appropriately after startup; one unsealed node **does not prove** every other node is also unsealed.

## 6. Auto-unseal with KMS/HSM and recovery keys

**Auto-unseal** uses a trusted service or device, such as a cloud KMS or HSM supported by Vault, to open the security barrier on startup without operators entering Shamir shares each time.

```mermaid
sequenceDiagram
    participant Node as Newly started Vault node
    participant Seal as Seal configuration
    participant KMS as Configured KMS / HSM
    participant Store as Vault Storage
    Node->>Seal: Read seal configuration
    Node->>KMS: Request key operation per seal mechanism
    KMS-->>Node: Result if permissions and service are valid
    Node->>Store: Open security barrier
    Store-->>Node: Barrier ready
    Node->>Node: Sealed=false
```

Auto-unseal provides operational benefits: it reduces manual intervention on node restarts and supports automated recovery in many scenarios. However, it introduces a **dependency** on the KMS/HSM, key configuration, API permissions, and network connectivity. If the key is disabled, permissions are revoked, or the KMS service is unavailable at node startup, auto-unseal fails and Vault stays sealed.

### Unseal keys and recovery keys are not interchangeable

| Mechanism | Managed keys | Purpose |
|---|---|---|
| Shamir manual unseal | **Unseal key shares** | Combined to meet threshold and unseal |
| Auto-unseal via KMS/HSM | Seal provider's key/hardware protection | Assists Vault in unsealing per configuration |
| Auto-unseal | **Recovery key shares** (when configured/issued) | Used for supported administrative/quorum operations, **does not replace** KMS/HSM for routine unsealing |

**Recovery keys do not open an auto-unsealed security barrier when the KMS is lost.** Therefore, backups and recovery plans must cover the availability and permissions of the seal provider, not just safeguarding recovery keys. Migrating seal providers, rotating seal keys, or recovering from KMS/HSM loss requires runbooks verified for your exact Vault release; never simply edit the `seal` stanza and restart a production cluster.

## 7. HA states: active, standby, and other roles

In Vault HA, multiple nodes join a cluster while only one node holds the **active** role at a time under standard HA mechanics. **Standby** nodes can already be unsealed, follow leadership, and take over when active changes.

Some commercial editions/tiers also offer **performance standby** or **disaster recovery secondary** modes with distinct semantics. Do not assume every unsealed node handles the same request types or that every standby node can serve as a direct read/write endpoint.

```text
Vault cluster (example)
├── node-1   initialized=true, sealed=false, active
├── node-2   initialized=true, sealed=false, standby
└── node-3   initialized=true, sealed=true, not ready
```

Nodes in the same cluster are not three independent secret stores. Applications and load balancers must distinguish:

- **Node liveness:** are the process and network stack still responsive?
- **Node seal/readiness:** is the node initialized, unsealed, and participating in the cluster in an appropriate role?
- **Service availability:** is there a valid route for requests to reach active or a node able to serve that operation?
- **Application authorization:** do the token and policies allow the API call?

These concepts are related but distinct. A standby node returning an HTTP health status other than `200` by default **does not mean** it is sealed or must be restarted.

## 8. Quick checks with `vault status` and `sys/seal-status`

With the Vault CLI and an appropriate server address:

```bash
vault status
vault status -format=json
```

Commonly useful fields:

| CLI/JSON field | Meaning |
|---|---|
| `Initialized` / `initialized` | Whether Vault storage has completed initialization |
| `Sealed` / `sealed` | Whether the security barrier is locked or open |
| `Seal Type` / `type` | Seal type in use, e.g., Shamir or provider-integrated seal |
| `Total Shares` / `n` | Total share count in the relevant configuration |
| `Threshold` / `t` | Required share threshold for the corresponding seal type |
| `Unseal Progress` | Share entry progress during a manual unseal |
| `HA Enabled`, `HA Mode` | HA role details, when applicable |

`vault status` may return a **non-zero exit code when Vault is sealed**, so monitoring scripts must not treat every non-zero exit with seal info as an unreadable command failure. Handle both the exit code and the parsed payload rather than assuming exit code `0` in every state.

An HTTP endpoint dedicated to observing seal state:

```http
GET /v1/sys/seal-status
```

Illustrative response (trimmed):

```json
{
  "type": "shamir",
  "initialized": true,
  "sealed": true,
  "t": 3,
  "n": 5,
  "progress": 1
}
```

`progress=1` in the example indicates manual unseal progress, **not** token TTL or lease TTL. Actual fields returned depend on version, seal type, and state. Status endpoints work while Vault is sealed, yet provide no ability to read secrets.

**Security rule:** Seal status and cluster metadata are still valuable to outsiders. Even though health/status endpoints can be accessed without a Vault token in many deployments, restrict network access to appropriate management/monitoring networks and protect logs.

## 9. `/v1/sys/health`: HTTP statuses for traffic routing

The health endpoint is a useful tool for load balancers, Kubernetes probes, and monitoring:

```bash
curl --silent --show-error --include \
  "$VAULT_ADDR/v1/sys/health"
```

In this example, `VAULT_ADDR` is the Vault base URL, such as `https://vault.example.internal:8200`, **without** a trailing `/v1/`. Always use TLS with a trusted CA; never disable certificate verification to “pass” a health check.

**Common default HTTP status codes:**

| Code | Vault state | Interpretation |
|---|---|---|
| `200` | Initialized, unsealed, active | Active node under standard health semantics |
| `429` | Initialized, unsealed, standby | Standby node; not necessarily unhealthy |
| `472` | DR secondary | Disaster recovery secondary node state, when supported |
| `473` | Performance standby | Performance standby role, when supported by edition/config |
| `501` | Uninitialized | Vault has not been initialized |
| `503` | Sealed | Security barrier is currently sealed |

Specific codes and semantics can be **customized via query parameters** and also depend on Vault version/edition. Some HA modes do not appear in every deployment; this table guides common health configurations rather than promising fixed behavior on every server.

### Adjusting standby evaluation

Vault provides query parameters such as `standbyok` and `perfstandbyok` to customize how the health endpoint reports HTTP status for standbys:

```bash
curl --silent --show-error --include \
  "$VAULT_ADDR/v1/sys/health?standbyok=true&perfstandbyok=true"
```

Depending on the probe's purpose, treating unsealed standbys as healthy can make sense—for example, when HA request forwarding handles traffic. Conversely, a load balancer that **must pick only the active node** may want to preserve the distinction between `200` and `429`. **Do not lump every non-200 into “sealed”**; `429`, `472`, and `473` mean something different from `503`.

### Health status does not prove a token has permissions

A successful `GET /v1/sys/health` only reports Vault's general condition according to that endpoint's criteria. It **does not prove** the Java token can log in, read `kv/data/...`, or invoke Transit/PKI. To verify real access paths, add authentication and least-privilege checks using workload credentials.

## 10. Liveness, readiness, and startup probes

In Kubernetes or similar orchestrators, three observability goals may apply:

| Probe type | Question | How to apply |
|---|---|---|
| **Startup** | Has the node had a chance to finish startup? | Prevent restart loops when boot/unseal takes time |
| **Liveness** | Is the process healthy enough to keep checking/recovering? | Restart only with clear justification; sealed does not always mean the process is broken |
| **Readiness** | Can the node accept expected traffic right now? | Remove sealed/uninitialized nodes from service endpoints; handle standbys per HA strategy |

Example readiness logic for **an access path accepting active or properly forwarding standbys**:

```text
GET /v1/sys/health?standbyok=true&perfstandbyok=true
    HTTP 200 -> node meets this probe's health criteria
    HTTP 501 -> uninitialized, not ready
    HTTP 503 -> sealed, not ready
    other codes -> evaluate HA role, DR, network errors, and configuration individually
```

If an access path should select only active, a separate probe can keep `429` to distinguish standbys. Depending on the product, health codes and query flags can be customized. When designing Kubernetes probes, test against your actual cluster—accounting for startup time, active/standby failovers, TLS, and storage health.

**Common operational mistake:** setting an overly strict liveness probe so that whenever Vault is sealed or KMS is slow, Kubernetes repeatedly kills and restarts the process. That can make the outage worse. Liveness should reflect process recoverability; readiness is responsible for taking the node out of traffic until it can serve.

## 11. How does Spring Vault react when Vault is sealed?

`VaultTemplate` cannot unseal Vault on its own by default. It sends requests to Vault using a Vault token supplied by the session manager; when Vault is sealed, login and secrets engine APIs generally cannot serve normally. Operations such as KV reads, `Transit encrypt`, PKI certificate issuance, or token/secret lease renewals fail until Vault becomes available.

### Applications should separate three error layers

```mermaid
flowchart TD
    A["Java application calls Vault"] --> B{"Network/TLS working?"}
    B -->|No| N["Network/TLS error: bounded retry"]
    B -->|Yes| C{"Vault initialized/unsealed?"}
    C -->|No| D["Availability error: wait for infrastructure recovery"]
    C -->|Yes| E{"Token valid, ACL allows?"}
    E -->|No| F["Auth/policy error: fix credentials or config"]
    E -->|Yes| G["Call secrets engine: KV, Transit, PKI..."]
```

Classify before retrying:

- **Vault sealed (`503` on health)**: availability issue requiring manual/auto-unseal operations; do not edit policies to “fix” it.
- **Uninitialized (`501` on health)**: deployment has not been bootstrapped; applications must never run `operator init` themselves.
- **Standby (`429` health)**: HA role; check forwarding, redirects, and load balancer behavior.
- **`403` on API calls**: likely missing permissions, invalid token, or wrong auth context; inspect auth/token/policy.
- **`404` when reading KV**: likely wrong mount, KV v1/v2 segment, secret name, or namespace.
- **TLS/DNS/connection refused errors**: connectivity issue; investigate before blaming seal status.

### Readiness in a Spring Boot application

A service may need to track Vault's health to reflect the availability of Vault-dependent features. The example below uses **Java 11+ and Spring Boot Actuator**, actively querying the health endpoint with `HttpClient`. It illustrates **cluster-state readiness**, does not perform login, and does not replace real ACL checks.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("vaultAvailability")
public class VaultAvailabilityHealthIndicator implements HealthIndicator {

    private final HttpClient client;
    private final URI healthUri;

    public VaultAvailabilityHealthIndicator(
            @Value("${app.vault.health-url}") String healthUrl) {
        this.client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();
        this.healthUri = URI.create(healthUrl);
    }

    @Override
    public Health health() {
        try {
            HttpRequest request = HttpRequest.newBuilder(healthUri)
                    .timeout(Duration.ofSeconds(3))
                    .GET()
                    .build();
            int status = client.send(
                    request, HttpResponse.BodyHandlers.discarding())
                    .statusCode();

            return (status == 200 ? Health.up() : Health.down())
                    .withDetail("vaultHealthHttpStatus", status)
                    .build();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            return Health.down().withDetail("cause", "interrupted").build();
        } catch (IOException ex) {
            return Health.down().withDetail("cause", "network").build();
        }
    }
}
```

Example health URI configuration per environment:

```yaml
app:
  vault:
    health-url: "https://vault.example.internal:8200/v1/sys/health?standbyok=true&perfstandbyok=true"
```

The Java class uses the default SSL truststore/context; if your organization uses an internal CA, configure appropriate TLS trust. To include this indicator in Spring Boot Actuator **readiness**, configure health groups/probes per your deployment setup and keep it distinct from liveness. If a temporary Vault outage flips the entire Java service's readiness to DOWN, Kubernetes may stop routing traffic to the service; choose that behavior only when the service **genuinely cannot operate** while Vault is unavailable. An application that safely caches data and continues serving requests may need a different health policy.

Never include tokens in health URLs or log responses containing secrets. Health endpoints do not replace testing `VaultTemplate` secret reads with a least-privilege token.

## 12. Recovery, restarts, and impact on tokens/leases

Sealing Vault does not destroy safely stored data merely because the barrier closed; however, applications **cannot expect** Vault APIs to keep functioning while sealed. Some consequences:

| Dependent component | Potential impact | How to prepare |
|---|---|---|
| **Workload login** | Cannot obtain new Vault tokens while server is unavailable | Bounded retries, observe health, avoid login storms |
| **Token renewal** | Cannot renew on time during Vault outage | Appropriate TTLs, re-login after recovery, handle expired tokens |
| **Dynamic secret lease** | Cannot request renewal/reissuance during outage | Monitor TTLs, design credential rotation/pool behavior and graceful degradation |
| **KV secret** | Cannot re-read while sealed | Identify which features may use valid caching and sensitive-data retention limits |
| **Transit encrypt/decrypt** | Cannot invoke encryption key APIs | Design explicit failure behavior; never expose keys to bypass Vault |
| **PKI issue/revoke** | Cannot call corresponding PKI APIs | Manage certificate lifetimes and recovery mechanisms |
| **HA failover** | Active node changes; requests may be interrupted | Proper endpoints/forwarding and bounded-timeout retries |

**Token TTL and secret lease TTL are two separate lifecycles.** Unsealing does not automatically extend expired tokens, regenerate invalidated dynamic credentials, or fix missing-permission policies. Once Vault recovers, Spring Vault must restore its session and the lease management layer must decide whether to renew or reissue based on actual state.

### What should an operational runbook include?

1. Identify node/cluster URLs, TLS, storage, and HA roles.
2. Check `vault status`, `sys/seal-status`, and `sys/health` for **every relevant node**, not only behind a load balancer.
3. If using Shamir, trigger a controlled unseal procedure with key share holders.
4. If using auto-unseal, check KMS/HSM connectivity, permissions, and key status—do not attempt to substitute recovery shares.
5. Verify nodes return to unsealed state and expected HA roles; then verify workload authentication and a safe API call under least privilege.
6. Monitor login errors, `403`, `503`, token renewals, dynamic leases, and application health after recovery.

Changing seal providers, switching seal types, rotating root key material, or altering quorum are specialized operations requiring release-verified procedures; never extrapolate those commands from a foundational lesson.

## 13. Practice in a Vault lab

The steps below are strictly for a **dedicated lab authorized for init/seal/unseal**, never a shared or production cluster. If your lab uses `vault server -dev`, the server usually starts pre-initialized and unsealed; that mode is convenient for testing APIs, yet **does not reflect production unseal procedures**.

### Exercise A — Observe state before changing anything

1. Point `VAULT_ADDR` to a lab Vault with proper TLS/endpoint.
2. Run `vault status` and `vault status -format=json` to record `Initialized`, `Sealed`, `Seal Type`, and HA mode.
3. Call `GET /v1/sys/seal-status` and `GET /v1/sys/health`.
4. Compare results: sealed appears in the JSON field and status `503`; uninitialized typically corresponds to `501` on health; active unsealed is normally `200`.
5. Explain why `sys/health` responding does not mean secrets can be read.

### Exercise B — Init and manual unseal if the lab uses Shamir

1. Confirm lab storage is **uninitialized**; only under that condition run `vault operator init -key-shares=5 -key-threshold=3`.
2. Store unseal shares and the initial root token in a lab-dedicated secure store, never in submitted coursework.
3. Run `vault operator unseal` via interactive prompt for the required number of shares.
4. Between entries, observe `vault status`; once the threshold is reached, confirm `Sealed=false`.
5. Check `/v1/sys/health` and explain the difference between “unsealed” and “request is authorized.”

### Exercise C — Test one seal/recovery cycle in the lab

**Only in a private lab with a recovery plan and key holders ready:**

```bash
# This operation stops the targeted node from serving most Vault APIs.
vault operator seal

# Check status; then follow the appropriate unseal procedure.
vault status
```

With Shamir, run `vault operator unseal` to quorum to reopen the node; with auto-unseal, observe how the node starts and connects to KMS/HSM per lab procedures. After recovery, verify `vault status` reports unsealed and that a workload can log in and read a **dummy** secret with an appropriate policy.

Never use `vault operator seal` as a way to “refresh” `403`, `404`, or Spring Vault configuration errors. In clusters serving applications, this command causes disruption and requires high administrative privileges.

### Exercise D — Reasoning for Spring Vault and HA

Given three health results:

```text
node-a: HTTP 200, initialized=true, sealed=false
node-b: HTTP 429, initialized=true, sealed=false
node-c: HTTP 503, initialized=true, sealed=true
```

Answer:

1. Which node is most likely active? **node-a**, under default semantics.
2. Which node is standby yet unsealed? **node-b**; do not restart it by default.
3. Which node needs an unseal or seal-provider fix? **node-c**.
4. If `VaultTemplate` gets `403` from the KV API while node-a is healthy, can you conclude Vault is sealed? **No**; check token, policy, mount, and path.
5. If readiness considers standbys valid, which query flags make health report accordingly? **`standbyok=true`**, plus **`perfstandbyok=true`** if handling performance standbys.

Completion criteria require distinguishing initialized/sealed/HA states, using the proper inspection endpoints, explaining Shamir vs. auto-unseal, and describing Spring Vault's behavior before and after Vault recovery without putting sensitive credentials in reports.

## 14. Misconceptions to avoid

| Misconception | Accurate understanding |
|---|---|
| “The server answers HTTP, so Vault is ready.” | Health/status endpoints can respond even while sealed or uninitialized |
| “Once initialized, it stays unsealed forever.” | Init is a one-time setup; restarts or explicit seals require unsealing |
| “Unsealing deletes or recreates data.” | Unsealing opens the security barrier; it does not reinitialize storage |
| “Unseal with any 3 shares, even duplicates.” | Shamir requires **distinct, valid** shares reaching the threshold |
| “Auto-unseal recovery keys open the barrier instead of KMS.” | Recovery keys are for quorum/admin tasks; routine unsealing depends on the seal provider |
| “A standby returning 429 means the node is dead.” | 429 normally indicates an unsealed standby under default health rules |
| “Every application 503 comes from Vault being sealed.” | Cross-check `sys/health`, load balancers, and network/backend errors |
| “Auto-unseal removes the need for a DR plan.” | KMS/HSM and seal-provider config/permissions are critical dependencies |
| “When Vault is unsealed, Spring Vault can read any secret.” | Auth, tokens, policies, and API paths still govern authorization |
| “Renewing the Vault token automatically renews secret leases.” | Tokens and dynamic secret leases have separate lifecycles |

## 15. Key takeaway

**Initialized** indicates Vault has completed initial setup; **sealed** indicates the security barrier is locked; **unsealed** indicates the barrier is open; **active/standby** are HA roles. Shamir uses a quorum of unseal shares for manual opening, while auto-unseal relies on a configured KMS/HSM; **recovery keys do not automatically substitute for the seal provider**.

For operations and Spring Vault, use `vault status`/`sys/seal-status` to check the barrier, `sys/health` to understand service readiness and design active/standby-aware probes, and verify auth/tokens/policies separately. Avoid unsealing or initializing from Java applications; design retries, sessions, and lease management around real cluster states so applications recover safely when Vault comes back.
