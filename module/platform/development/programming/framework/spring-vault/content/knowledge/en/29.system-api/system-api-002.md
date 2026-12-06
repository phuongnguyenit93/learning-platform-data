# Reading Health, Initialized, and Seal Status

## 1. Context: When Is Vault Actually Ready?

In **Spring Vault**, Java applications typically access HashiCorp Vault via `VaultTemplate` (`VaultOperations` interface) to retrieve KV secrets, use Transit, request PKI certificates, or work with tokens and leases. Those operations depend on Vault being initialized, unlocked (*unsealed*), having a node serving requests, and having a healthy connection to Vault. Workload authentication and Vault policies determine which APIs an application may call; they do not turn a sealed Vault into a ready one.

For example: the `orders` service starts in Kubernetes. If Vault is uninitialized, sealed after a restart, or a standby node cannot reach the leader, reading `secret/data/orders` can fail even though TCP port 8200 is open. The operations team needs to distinguish:

- **`initialized`**: whether Vault's storage backend has had its initial key material and required structure set up.
- **`sealed`**: whether Vault is currently unlocked to perform cryptographic operations and handle secrets.
- **Health/node role**: whether the node is active, standby, performance standby, DR secondary, removed from the cluster, or experiencing an HA failure.
- **Ability to serve business requests**: beyond the three items above, this also depends on TLS, networking, workload authentication, policies, mount paths, the state of the secrets engine, and dependent services.

This lesson focuses on three **read-only** System Backend APIs: `GET/HEAD /v1/sys/health`, `GET /v1/sys/init`, and `GET /v1/sys/seal-status`. You will read them via HTTP/CLI, use Spring Vault to query the corresponding information, classify responses, and design purpose-built health probes.

> **Target outcome:** Inspect actual state to answer "Is Vault initialized?", "Is Vault sealed?", "What role does this node hold?", and "Should the load balancer/monitoring route requests here?" without triggering dangerous administrative operations.

## 2. State Model: Three Different Questions

### 2.1. `initialized` Is Not Synonymous with `unsealed`

A freshly deployed Vault that has not been configured is typically in the `initialized=false` state. The **initialization** operation generates key material and foundational data for Vault. In self-managed systems, this is a controlled provisioning task, normally performed once on a new storage backend.

Once initialized, Vault can still enter the **sealed** state, such as upon restart or when the Auto Unseal backend is unreachable. The sealed state blocks most business APIs. You must complete the **unseal** procedure corresponding to the configured seal mechanism, or wait for Auto Unseal to succeed, before secrets can be served.

~~~mermaid
stateDiagram-v2
    [*] --> Uninitialized
    Uninitialized: initialized=false
    Uninitialized --> InitializedSealed: Initialize Vault (admin)
    InitializedSealed: initialized=true / sealed=true
    InitializedSealed --> Unsealed: Unseal or Auto Unseal
    Unsealed: initialized=true / sealed=false
    Unsealed --> InitializedSealed: Seal or restart requiring unseal
~~~

The diagram illustrates conceptual state transitions. Vault using **Shamir seal**, **Auto Unseal**, and other deployment options each have their own key management workflows. Do not infer from `sealed=true` that you should call the unseal API with a recovery key; in some Auto Unseal configurations, a recovery key does not play the same role as a Shamir unseal key.

### 2.2. `unsealed` Is Still Not Enough to Conclude a Node Is Active

In HA mode, multiple nodes can have `initialized=true` and `sealed=false`, yet **only the active node** holds the leader role; regular standby nodes can forward certain requests to the active node. In Vault Enterprise, performance standby nodes can serve certain read flows, whereas a DR secondary exists for replication/recovery and is not equivalent to the primary's active node.

| initialized | sealed | Role/Additional Condition | Assessment |
| --- | --- | --- | --- |
| `false` | Usually `true` | No initialization data yet | Not ready; requires provisioning workflow |
| `true` | `true` | Regardless of prior leader/standby role | Cannot serve secrets yet; needs seal handling |
| `true` | `false` | Active | Can serve requests if network, auth, policy, and secrets engines are healthy |
| `true` | `false` | Standby | Can forward requests; suitability depends on routing/HA |
| `true` | `false` | Performance standby | Capable of handling certain requests; requires appropriate health policy |
| `true` | `false` | DR secondary | DR role; do not place in the primary write pool |
| Unknown | Unknown | TLS, network, or proxy error | **Unknown**; must not be assumed healthy |

Do not collapse `initialized`, `sealed`, and `standby` into a single boolean "Vault healthy": each signal reflects a different layer of the system.

## 3. Three Read-Only Endpoints and Their Uses

| HTTP method | Path | Response Content | Purpose |
| --- | --- | --- | --- |
| `GET /v1/sys/health` | System health | HTTP status + JSON containing `initialized`, `sealed`, `standby`, node/cluster info | Classify node health, HA, load balancer routing, alerting |
| `HEAD /v1/sys/health` | System health | HTTP status only, **no JSON body** | Lightweight probe when only the status code is needed |
| `GET /v1/sys/init` | Initialization status | `{"initialized": true/false}` | Determine whether Vault has been initialized |
| `GET /v1/sys/seal-status` | Seal status | JSON containing `initialized`, `sealed`, seal/unseal info | Diagnose seal state and unseal progress |

These status-reading endpoints can be called **without a Vault token** under Vault's unauthenticated access model. However, `sys/health` and `sys/init` require access via the **root namespace** per current API documentation; Vault Enterprise environments using namespaces must configure paths/clients according to organizational setup. "Unauthenticated" **does not mean you should expose the endpoints to the public Internet**. Enforce HTTPS, CA verification, restricted monitoring networks, and proper target node endpoints.

**Distinguish methods:** `GET /sys/init` reads status, whereas `POST /sys/init` performs **Vault initialization**, which has a drastically different effect. Likewise, `GET /sys/seal-status` is observation-only, whereas `PUT /sys/seal` or `POST /sys/unseal` mutates state and requires separate administrative procedures. Health probes must only use read methods.

## 4. Reading `GET/HEAD /sys/health`

### 4.1. Default HTTP Status Codes and Meanings

Unlike APIs that simply return 200 when everything is fine, `sys/health` intentionally uses status codes to reflect node state. By default, per Vault documentation:

| HTTP Code | Meaning | Interpretation Hint |
| --- | --- | --- |
| **200** | Initialized, unsealed, **active** | Active and healthy at the Vault health level |
| **429** | Unsealed, **standby** | Do not automatically treat as a rate-limit error; standby node, check whether HA forwarding is supported |
| **472** | **DR secondary** | Node belongs to a DR secondary site; not equivalent to primary active |
| **473** | **Performance standby** | May be eligible for certain request types depending on architecture |
| **474** | Standby cannot connect to active | Notable HA failure; do not assume forwarding works |
| **501** | Vault **uninitialized** | Requires administrator to perform initialization |
| **503** | Vault **sealed** | Business APIs unavailable; requires seal/backend handling |
| **530** | Node **removed** from HA cluster | Do not include node in normal serving pool |

During certain cluster transitions, a DR secondary or performance standby node may also return `429`. Do not build logic asserting a node's role from a single read alone. Codes can be **customized via query parameters**, so monitoring systems must standardize expected URLs/codes and prefer parsing the JSON body when details are needed.

### 4.2. HTTP and JSON Example

~~~http
GET /v1/sys/health HTTP/1.1
Host: vault-node-1.internal:8200
Accept: application/json
~~~

Illustrative response for an active node:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "initialized": true,
  "sealed": false,
  "standby": false,
  "performance_standby": false,
  "replication_dr_mode": "disabled",
  "replication_performance_mode": "disabled",
  "server_time_utc": 1709559327,
  "version": "1.16.0",
  "cluster_name": "vault-demo",
  "cluster_id": "11111111-2222-3333-4444-555555555555"
}
~~~

This is **illustrative data**, not output from your actual project's Vault. Present fields depend on the Vault version, Enterprise/Community edition, node state, and configuration. For instance, a standby node may include `ha_connection_healthy` and `last_request_forwarding_heartbeat_ms`; Enterprise adds replication fields. Do not write parsers that require every optional field to be present.

If you only want to check the status code:

~~~http
HEAD /v1/sys/health HTTP/1.1
Host: vault-node-1.internal:8200
~~~

`HEAD` does not return a JSON body. Use `GET` when you need to inspect `initialized`, `sealed`, `standby`, or HA warning fields.

### 4.3. Query Parameters to Customize the Health Probe

Vault supports customizing response codes per request:

| Parameter | Default | Effect |
| --- | --- | --- |
| `standbyok=true` | `false` | Allows regular standby to return the active code instead of `429`; does not apply to performance standby |
| `perfstandbyok=true` | `false` | Allows performance standby to return the active code instead of `473` |
| `activecode=<int>` | `200` | Code for active |
| `standbycode=<int>` | `429` | Code for standby |
| `drsecondarycode=<int>` | `472` | Code for DR secondary |
| `performancestandbycode=<int>` | `473` | Code for performance standby |
| `haunhealthycode=<int>` | `474` | Code when standby cannot reach active |
| `sealedcode=<int>` | `503` | Code when sealed |
| `uninitcode=<int>` | `501` | Code when uninitialized |
| `removedcode=<int>` | `530` | Code when node has been removed from the cluster |

Examples:

~~~bash
# Regular standby may be acceptable for a pool supporting request forwarding.
curl -sS -i \
  "$VAULT_ADDR/v1/sys/health?standbyok=true"

# Accept performance standby for a suitably designed read pool.
curl -sS -i \
  "$VAULT_ADDR/v1/sys/health?perfstandbyok=true"
~~~

**Changing the status code does not change the node's capabilities.** Setting `standbyok=true` returning `200` does not turn a standby into an active node; if a DR secondary still returns `472`, you should not force it to 200 just to make the load balancer green. Choose probes according to traffic type and cluster topology, rather than tuning all codes to "get 200".

### 4.4. A `429` Code Can Have Multiple Meanings

On `/sys/health`, `429` defaults to **standby**. In other Vault APIs, `429` can also relate to quotas or request limits. When diagnosing, log **endpoint + HTTP method + code + sanitized body**. A generic error handler must not automatically treat every `429` from Vault as "Too Many Requests" and back off as rate limiting.

By the same principle, a `503` from `/sys/health` usually means sealed, whereas a `503` from another API may be a transient error, overload, or maintenance. Codes returned by an upstream proxy do not necessarily carry standard health JSON either.

## 5. Reading `GET /sys/init`: Is Vault Initialized?

~~~http
GET /v1/sys/init HTTP/1.1
Host: vault-node-1.internal:8200
Accept: application/json
~~~

Example response:

~~~json
{
  "initialized": true
}
~~~

`initialized=true` confirms that Vault's storage has gone through initialization. It **does not guarantee** that the node is unsealed, there is an active leader, workload policies are in place, or secrets engines are working. `initialized=false` occurs when Vault has not been initialized on the storage the node sees. In an environment expected to be running, this is a signal to alert and inspect storage/mount configuration; do not automatically run initialize inside the application.

**Especially critical for HA deployments:** multiple nodes share one synchronized storage backend; initialization is not something repeated per pod. If an application receives `initialized=false` in a previously operating production cluster, it could indicate the wrong storage backend/namespace or deployment misconfiguration—investigate rather than **creating a new Vault instance** on the wrong storage.

CLI or HTTP:

~~~bash
# Returns a single important boolean without generating keys.
curl -sS "$VAULT_ADDR/v1/sys/init" | jq -r '.initialized'
~~~

In Spring Vault, the equivalent call is `vaultOperations.opsForSys().isInitialized()`.

## 6. Reading `GET /sys/seal-status`: Is Vault Sealed?

~~~http
GET /v1/sys/seal-status HTTP/1.1
Host: vault-node-1.internal:8200
Accept: application/json
~~~

Illustrative response of a **sealed** node using Shamir seal:

~~~json
{
  "initialized": true,
  "sealed": true,
  "type": "shamir",
  "t": 2,
  "n": 3,
  "progress": 1,
  "nonce": "<session-unseal-nonce>",
  "migration": false,
  "recovery_seal": false,
  "storage_type": "raft",
  "version": "1.19.0"
}
~~~

| Field | Meaning | Correct Interpretation |
| --- | --- | --- |
| `initialized` | Whether Vault is initialized | Can be true even while sealed |
| `sealed` | Whether the node is still locked or unlocked | `true`: cannot yet serve most secrets APIs |
| `type` | Configured seal mechanism | E.g., `shamir`, specific Auto Unseal type; determines operational workflow |
| `t` | Threshold of key shares associated with the seal | Not TTL, and not the number of nodes to run |
| `n` | Total configured shares | Shares cannot be retrieved from this endpoint; metadata only |
| `progress` | Number of key shares provided in the current unseal attempt (Shamir) | Used to diagnose progress; do not request unsealing via monitoring |
| `nonce` | Unseal session identifier if present | Not an unseal key |
| `migration` | Status relating to seal migration | Requires administrative procedure during migration |
| `recovery_seal` | Metadata about seal/recovery mode | Do not assume recovery keys are always used to unseal |
| `storage_type` | Storage backend type | E.g., `raft`; helpful for environment diagnostics |
| `version`, `cluster_id`, `cluster_name` | Node/cluster metadata if present | Useful for verifying connection to the right cluster |

Fields can vary across Vault versions, seal mechanisms, and initialization states. With **Auto Unseal**, `n`/`t` or recovery key fields may reflect the recovery key management model, so **never infer a manual unseal procedure** from a JSON sample alone. Consult your platform runbook before intervening.

An **unsealed** node typically returns:

~~~json
{
  "initialized": true,
  "sealed": false,
  "type": "shamir",
  "t": 2,
  "n": 3,
  "progress": 0,
  "nonce": "",
  "storage_type": "raft"
}
~~~

`sealed=false` indicates the node can process Vault transactions with respect to sealing, but you still need `health` to know its HA role/forwarding capability, and to check networking/auth when a workload actually requests a secret.

## 7. Hands-On Status Reading with CLI and HTTP

### 7.1. Preparation

This exercise assumes `VAULT_ADDR` points to **a test Vault node or an authorized monitoring endpoint**, connecting over HTTPS with a valid CA. Do not use `curl -k` to skip certificate verification; if Vault uses an internal CA, configure `VAULT_CACERT` or `CURL_CA_BUNDLE` per administrative guidelines.

~~~bash
# Bash shell example; replace with your test address.
export VAULT_ADDR="https://vault-node-1.internal:8200"
export CURL_CA_BUNDLE="/path/to/approved-vault-ca.pem"
~~~

### 7.2. Three Corresponding Read Commands

~~~bash
# 1) Check health: -i displays both status line and headers.
# DO NOT use -f / --fail in this example because 429/501/503 are signals to read.
curl -sS -i "$VAULT_ADDR/v1/sys/health"

# Check status code only, without body (HEAD).
curl -sS -I "$VAULT_ADDR/v1/sys/health"

# 2) Check initialized.
curl -sS "$VAULT_ADDR/v1/sys/init" \
  | jq '{initialized}'

# 3) Check seal.
curl -sS "$VAULT_ADDR/v1/sys/seal-status" \
  | jq '{initialized, sealed, type, t, n, progress, storage_type}'
~~~

These commands can read status without supplying a root token. In some environments, a reverse proxy, network policy, or Vault namespace may restrict access paths; use an administrator-approved monitoring endpoint.

### 7.3. Cross-Checking with `vault status`

~~~bash
vault status
~~~

This CLI summarizes seal and HA details: `Initialized`, `Sealed`, `Seal Type`, `HA Mode`, `Storage Type`, and version/cluster if available. The exit codes of `vault status` mean: **0 = unsealed**, **2 = sealed**, **1 = error**. Monitoring scripts must not treat every non-zero exit code as the same incident.

Note that `vault status` does not fully replace `/sys/health`: the CLI focuses on seal and cluster details, whereas HTTP health codes are designed for load balancers and distinguishing standby/performance standby/DR roles.

## 8. Reading in Java with `VaultTemplate` / `VaultSysOperations`

### 8.1. Built-in Spring Vault APIs

In Spring Vault, obtain `VaultSysOperations` from `VaultOperations.opsForSys()`. Three key methods:

| Spring Vault | Return Type | API Equivalent |
| --- | --- | --- |
| `opsForSys().isInitialized()` | `boolean` | `GET /sys/init` |
| `opsForSys().getUnsealStatus()` | `VaultUnsealStatus` | Seal/unseal info, same purpose as reading seal status |
| `opsForSys().health()` | `VaultHealth` | `GET /sys/health` |

`VaultHealth` provides `isInitialized()`, `isSealed()`, `isStandby()`, `isPerformanceStandby()`, `isRecoveryReplicationSecondary()`, `getVersion()`, and `getServerTimeUtc()`. `VaultUnsealStatus` provides `isSealed()`, `getSecretShares()`, `getSecretThreshold()`, and `getProgress()`.

Get the method names exact: **`getUnsealStatus()`** reads status, whereas **`unseal(String keyShare)`**, **`seal()`**, and **`initialize(...)`** mutate state. A monitoring-only service must never accidentally invoke mutating administrative methods.

### 8.2. Java Example: Reading System Metadata

The following Java 17+ example assumes `VaultOperations` has been created via `VaultTemplate` with CA-verified endpoint/TLS settings. It neither uses a root token nor implements initialize/seal logic:

~~~java
import java.util.Objects;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultSysOperations;
import org.springframework.vault.support.VaultHealth;
import org.springframework.vault.support.VaultUnsealStatus;

public final class VaultSystemStatusReader {

    private final VaultSysOperations sys;

    public VaultSystemStatusReader(VaultOperations vaultOperations) {
        this.sys = Objects.requireNonNull(vaultOperations).opsForSys();
    }

    public SystemSnapshot read() {
        boolean initialized = sys.isInitialized();
        VaultUnsealStatus unseal = sys.getUnsealStatus();

        boolean sealed = unseal.isSealed();

        // Only query health after Vault is initialized and unsealed.
        // Non-2xx from some health states can cause the client to throw.
        if (!initialized || sealed) {
            return new SystemSnapshot(
                    initialized, sealed, null, null, null);
        }

        VaultHealth health = sys.health();
        return new SystemSnapshot(
                initialized,
                sealed,
                health.isStandby(),
                health.isPerformanceStandby(),
                health.getVersion());
    }

    public record SystemSnapshot(
            boolean initialized,
            boolean sealed,
            Boolean standby,
            Boolean performanceStandby,
            String version) {
    }
}
~~~

**How to interpret the result:**

- `initialized=false` indicates provisioning/storage action is needed; `sealed=true` indicates the node is not ready to serve secrets.
- `standby=null` in the record means **the health role was not read**, not `standby=false`.
- Only when `initialized=true` and `sealed=false` does the code call `sys.health()` to retrieve the role. However, some clients/environments may treat HTTP codes like `429`/`472`/`473` as errors and **throw an exception** before mapping `VaultHealth`. Thus, this snippet suits simple diagnostics; to classify every health code accurately, use an HTTP status probe as shown in the next section.

Also catch network/TLS errors, `VaultException`, or timeouts at the caller layer to report **UNKNOWN**, rather than returning `initialized=false` or `sealed=true` when the real issue is a lost connection. When implementing an actuator health indicator, avoid turning exceptions into "Vault is sealed", as that masks the root cause.

### 8.3. When You Need to Preserve Non-2xx HTTP Status Codes

`VaultSysOperations.health()` is a convenient high-level API, but a dedicated health monitor needs to distinguish **429 standby**, **472 DR**, **473 performance standby**, **474 HA unhealthy**, **501 uninitialized**, **503 sealed**, and **530 removed**. Use a separate JDK HTTP client to read the status without depending on SDK exception mapping; this call also does not need a Vault token.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class VaultHealthHttpProbe {

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    // baseUri is a trusted, configured node URL.
    // E.g. URI.create("https://vault-node-1.internal:8200/").
    public HealthResult probe(URI baseUri)
            throws IOException, InterruptedException {

        URI healthUri = baseUri.resolve("/v1/sys/health");

        HttpRequest request = HttpRequest.newBuilder(healthUri)
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

        // Do not read the body in an example that only needs the HTTP status code.
        HttpResponse<Void> response = client.send(
                request, HttpResponse.BodyHandlers.discarding());

        int status = response.statusCode();
        String state = switch (status) {
            case 200 -> "ACTIVE";
            case 429 -> "STANDBY";
            case 472 -> "DR_SECONDARY";
            case 473 -> "PERFORMANCE_STANDBY";
            case 474 -> "HA_UNHEALTHY";
            case 501 -> "UNINITIALIZED";
            case 503 -> "SEALED";
            case 530 -> "REMOVED";
            default -> "UNKNOWN";
        };
        return new HealthResult(status, state);
    }

    public record HealthResult(int httpStatus, String state) {}
}
~~~

**Pattern limitations:** States are derived from the **default codes** of `/sys/health`. If the URL uses `standbyok=true` or overrides `activecode`/`sealedcode`, the mapping table must change to match the probe contract. `UNKNOWN` includes reverse proxy errors or unexpected responses; do not treat it as active. This code does not parse JSON, so to verify `initialized`/`sealed`/`standby` flags you still need a `GET` with body parsing when required. Hostname configuration, TLS trust, and timeouts are the deployment environment's responsibility.

**Do not allow external users to supply `baseUri`:** this code uses a trusted client to access the Vault host. If the source URL is uncontrolled, it can become an unauthorized internal network access vector (SSRF). When using node URIs, enforce an allowlist of approved addresses and proper CA TLS configuration.

### 8.4. Sensible Use in Spring Boot Actuator

A Spring Boot application can publish `vault_dependency_reachable`, `vault_initialized`, `vault_sealed`, `vault_node_role`, latency, and consecutive failure count via metrics or a HealthIndicator. Clearly separate:

- **Application liveness**: the Java process is running and able to continue; normally it **does not directly depend** on whether Vault is down, avoiding cascading restart loops.
- **Application readiness**: may depend on Vault if the service must fetch fresh secrets to handle traffic; however, if valid cached tokens/secrets are available, readiness rules should reflect actual serving capability.
- **Vault node health for load balancers**: use HTTP `/sys/health` directly with the appropriate active/standby/perf standby/DR policy.

Do not place a blocking Vault call with a long timeout inside every Kubernetes liveness check. If polling is needed, set appropriate intervals, jitter, timeouts, and short caching; a failing health probe must emit a clear monitoring signal without infinitely retrying logins/token renewals.

## 9. Designing Health Checks for HA and Load Balancers

### 9.1. Choose Criteria Before Choosing the URL

An illustrative topology:

~~~text
                     Load Balancer
                    /      |      \
                   v       v       v
              Vault A   Vault B   Vault C
              ACTIVE    STANDBY   STANDBY
                200       429       429

       /v1/sys/health (default): node A is eligible
       /v1/sys/health?standbyok=true: may accept B/C
       when request forwarding and topology allow
~~~

| Goal | Strategy to Consider | Why |
| --- | --- | --- |
| Pool accepting only active leader | Default `/v1/sys/health`, expect `200` | Avoid sending requests directly to standby nodes |
| Pool designed for standby forwarding | `?standbyok=true` or custom code rule | Admits healthy standbys into the pool after verifying forwarding |
| Pool accepting Enterprise performance standby | `?perfstandbyok=true` if requests are compatible | Do not equate performance standby with active for all operations |
| DR site receiving traffic after controlled failover | Dedicated health check and DR runbook | `472` is not a signal that the DR site is permitted to serve production writes |
| Health monitoring/alerting | Keep default codes and read GET JSON | Distinguish roles, sealed, initialized, HA degraded, and removed |

A standby node can return `429` while still being a **healthy, functioning** cluster member. Conversely, if `ha_connection_healthy=false` or `474`, you should not expect the node to forward requests. Therefore, distinguish "node is not active" from "node is unhealthy".

### 9.2. Do Not Collapse All Nodes into a Single Probe

Calling `/sys/health` through a VIP or ingress only proves **that path reaches one responding target**, because the load balancer may pick a healthy node instead of a failing one. In HA operations, observe all three layers:

- **Node endpoint**: individual node state, seal, HA connectivity, removed status.
- **Client endpoint**: the URL used by Spring Vault/workloads can actually serve requests.
- **Business application**: authentication, policy, KV/Transit/PKI, and dependencies can perform specific tasks.

Do not publish the same metric name `"vault_up"` for all three layers without distinguishing labels; otherwise it will be hard to tell whether a failure is in networking, seal, HA, token, or secrets engine.

## 10. Access Control, Namespaces, and Status Information Security

`GET /sys/health`, `GET /sys/init`, and `GET /sys/seal-status` typically do not require a Vault token. **Do not grant a root policy to monitoring** just to call these three endpoints. For administrative APIs such as initialize, seal, unseal, rotate, mount, or policy changes, use separate identities and approval workflows.

Areas to protect:

1. **Network and TLS**: only expose monitoring endpoints to authorized load balancers, runtimes, and monitoring systems; verify Vault's TLS certificate.
2. **Metadata**: health and seal status can reveal Vault version, cluster ID/name, storage type, and HA architecture. Restrict access if this is internal information.
3. **Root namespace**: `/sys/health` and `/sys/init` require API paths from the root namespace per current API docs; do not guess system state when requests are sent to the wrong namespace.
4. **Workload credentials**: APIs that do not require a token should never have a root token embedded in health URLs, shell scripts, ConfigMaps, or dashboards.
5. **Logging**: log only status, approved node ID, timestamp, latency, and error status. Never print session tokens, unseal keys, recovery keys, or sensitive request headers.
6. **Separate observation from mutation**: read-only monitors must not be able to call `POST /sys/init`, `PUT /sys/seal`, or `POST /sys/unseal`.
7. **Do not auto-remediate dangerous states**: if `initialized=false` or `sealed=true`, automated services must report a clear error and follow the runbook rather than submitting unseal shares or re-initializing storage.

In Vault Enterprise with namespaces, verify how root/system endpoints are configured and how ingress handles `X-Vault-Namespace`; namespace mismatches can cause clients to read unexpected state or be rejected.

## 11. Common Error Handling

| Symptom | Possible Cause | How to Distinguish / Resolve |
| --- | --- | --- |
| `sys/health` returns `429` | Healthy standby node | Check HA and forwarding; do not default to rate-limit retry |
| `sys/health` returns `472` | DR secondary | Cross-check DR plan; do not place in primary pool |
| `sys/health` returns `473` | Enterprise performance standby | Verify whether the pool allows traffic through this node |
| `sys/health` returns `474` | Standby cannot reach active | Inspect HA networking, leader, and request forwarding |
| `sys/health` returns `501` or `sys/init` returns `false` | Uninitialized, possibly pointing to wrong storage | Inspect backend and deployment config; do not auto-initialize |
| `sys/health` returns `503`, `seal-status.sealed=true` | Vault sealed | Check seal mechanism, Auto Unseal backend/HSM/KMS, operational runbook |
| `sys/health` returns `530` | Node removed from cluster | Do not route traffic; check node replacement/cluster config |
| TCP 8200 open but APIs fail | Seal, HA, proxy, policy, or session token | Use GET health/init/seal, then inspect auth and target endpoint |
| GET via load balancer returns `200` yet one node is broken | Load balancer keeps picking healthy nodes | Probe each node via its identified internal address |
| Java `health()` throws on standby | Non-2xx HTTP status converted to exception by client/SDK | Read raw `/sys/health` HTTP status when full classification is needed |
| Request to `/sys/init` returns 403/404 | Proxy, namespace, network policy, or wrong URL path | Check root namespace, base URL, and HTTP method |
| `curl -f` errors on `429/503` health responses | `-f` flag treats non-2xx as failure and hides body | Use `curl -i`/`-w` and handle codes explicitly |
| TLS handshake fails | Wrong CA/hostname, expired cert, misconfigured proxy | Fix truststore/endpoint; do not use `-k` to bypass TLS |
| `vault status` exits with code `2` | Vault sealed per CLI convention | Distinguish from exit `1` caused by other errors |

**Distinguish three failure categories:** (1) HTTP health returns a meaningful code about **Vault state**, (2) HTTP client/transport throws a **connection or TLS error**, (3) business secret logic hits **auth/policy/lease/mount issues**. Even though the final symptom is that the app cannot read secrets, the remediation and owner differ.

## 12. Hands-On Lab and Integration Testing

Prepare an isolated dev/test Vault or test container with read access to the proper endpoints. This lesson **does not need** a root token and **does not require** performing seal/unseal on any live system. If you want to test sealed/uninitialized states, use a dedicated test instance controlled by an administrator.

### 12.1. Lab Steps

1. Start an initialized and unsealed dev/test Vault. Call the three endpoints; expect `/sys/init` to return `true`, `/sys/seal-status` to return `sealed=false`, and the active node to return `/sys/health` code `200`.
2. Issue `HEAD /sys/health`; verify an HTTP status is returned with no body.
3. Issue `GET /sys/health`; compare `initialized`/`sealed` with the results from the two dedicated APIs.
4. Use Spring Vault `opsForSys().isInitialized()` and `getUnsealStatus()` to read back the status flags. Test `health()` in the active state to inspect `VaultHealth`.
5. In a test HA topology, query active and standby directly. Verify that a standby's `429` differs from a network error; try `?standbyok=true` on the standby node and observe the code change.
6. If an Enterprise environment has a performance standby or DR secondary, confirm `473`/`472` and observe behavior with appropriate query parameters. Do not trigger a DR failover just for the exercise.
7. Simulate lost connectivity or untrusted TLS and verify the application classifies it as **UNKNOWN** rather than returning `initialized=false`.
8. Test a client with the same configuration after its workload token expires: the three status-reading APIs may still succeed, while KV/Transit calls fail due to auth. Do not treat that as proof that the secrets engine is healthy.

### 12.2. Recommended Test Matrix

| Input State | API/Probe | Expected Outcome |
| --- | --- | --- |
| Vault active, initialized, unsealed | `GET /sys/health` | `200` and expected JSON |
| Same active node | `GET /sys/init`, `GET /sys/seal-status` | `true`, `sealed=false` |
| Healthy standby node | Default `GET /sys/health` | `429`, not mapped to a network error |
| Healthy standby node with `standbyok=true` | Standby-enabled health URL | May return `200`; still a standby |
| Uninitialized (dedicated test) | `GET /sys/init` | `initialized=false`, does not trigger init |
| Sealed (dedicated test) | `GET /sys/seal-status` | `sealed=true`, does not alter seal state |
| Health API returns 503 or 501 | HTTP client with default error handler | Logic still records exact code, not mistaken for transport error |
| Wrong TLS CA or timeout | All three APIs | UNKNOWN/timeout and alert; do not guess boolean values |
| Wrong root namespace or proxy block | Health/init | Classified as access error, not treated as sealed |
| `HEAD /sys/health` | Status code only | Does not expect JSON body |
| DNS/VIP behind LB | Health on VIP and per node | Distinguishes aggregate endpoint health from individual node health |

For automated Java tests, separate **unit tests** for the HTTP code mapping table from **integration tests** against a real Vault. Unit tests do not require spinning up Vault; integration tests verify real parser/SDK compatibility with the library version, HTTP policy, and TLS environment. Never write tests that mutate shared Vault state just to seed data.

## 13. Operations Checklist

- [ ] Identified whether the URL is a node, VIP, or ingress; understood the monitoring meaning of each.
- [ ] Used `GET/HEAD /sys/health` to observe status codes per HA role.
- [ ] Used `GET /sys/init` to check initialization; never call `POST /sys/init` in a health probe.
- [ ] Used `GET /sys/seal-status` to check seal state and metadata; never submit unseal keys.
- [ ] Distinguished initialized, sealed, standby, performance standby, and DR secondary.
- [ ] Handled all default health codes `200/429/472/473/474/501/503/530`.
- [ ] Preserved non-2xx codes without losing them to error handlers, proxies, or `curl -f`.
- [ ] Allowed `standbyok`/`perfstandbyok` only if topology and traffic type permit.
- [ ] Called Spring Vault `opsForSys().isInitialized()`, `getUnsealStatus()`, and `health()` appropriately; connection failures map to UNKNOWN.
- [ ] Separated application liveness, serving readiness, and Vault node health probes.
- [ ] Monitored over HTTPS with an approved CA and restricted network; avoided using a root token for status-reading APIs.
- [ ] Configured clean alerts/logs for seal, uninitialized, HA loss, timeout, TLS, namespace mismatch, and client path.
- [ ] Kept Auto Unseal, storage, HA, and incident runbooks under the authorized operations team.

## References

- HashiCorp Vault, [`/sys/health` API](https://developer.hashicorp.com/vault/api-docs/system/health) — HTTP codes by HA state, GET/HEAD, and query parameters.
- HashiCorp Vault, [`/sys/init` API](https://developer.hashicorp.com/vault/api-docs/system/init) — GET to check initialized status and distinguish from initialization.
- HashiCorp Vault, [`/sys/seal-status` API](https://developer.hashicorp.com/vault/api-docs/system/seal-status) — initialized, sealed, seal type, threshold, shares, and progress.
- HashiCorp Vault, [`vault status` CLI](https://developer.hashicorp.com/vault/docs/commands/status) — status output and CLI exit codes.
- HashiCorp Vault, [System Backend HTTP API](https://developer.hashicorp.com/vault/api-docs/system) — catalog of system endpoints.
- Spring Vault, [`VaultSysOperations` Java API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultSysOperations.html) — isInitialized, getUnsealStatus, health.
- Spring Vault, [`VaultHealth` Java API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultHealth.html) and [`VaultUnsealStatus` Java API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultUnsealStatus.html) — meaning of status fields.
