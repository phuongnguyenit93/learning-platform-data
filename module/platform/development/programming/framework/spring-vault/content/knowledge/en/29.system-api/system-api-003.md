# Distinguishing Active, Standby, and Unready Servers in the Vault System API

A Java application connecting to **HashiCorp Vault** via **Spring Vault** and `VaultTemplate` can encounter very different situations: a Vault node handling requests normally, a node in standby (*standby*) mode, or a node unable to serve traffic because it is uninitialized, sealed, or disconnected from the active node. Collapsing all non-`200` HTTP responses into "Vault is dead" easily produces false alerts, mistakenly removes standby nodes from an HA architecture, or mishandles a genuine incident.

This lesson belongs to the **System API** chapter of the `SPRING_VAULT` module and focuses on `GET/HEAD /v1/sys/health`, how to read node status, how to configure health checks for load balancers/Kubernetes, how to observe status via Spring Vault, and how to test HA failover scenarios. The goal is **distinguishing a node's role from its readiness to serve each request type**, rather than just reading a single HTTP code.

## 1. Active, Standby, and Unready Are Three Different State Groups

In a Vault cluster running **High Availability (HA)**, one node holds the **active** role and the remaining HA nodes are typically **standby**. When the active node fails, an eligible standby can be elected as the new active node. These two roles belong to **cluster coordination**.

An "unready" node can experience conditions independent of its HA role: uninitialized, sealed, newly started, unable to reach the active node, or removed from the cluster. These states must be investigated according to their specific root cause.

| State | Practical Meaning | Should It Be Treated as an Immediate Failure? |
| --- | --- | --- |
| **Active** | Node is initialized, unsealed, and holds the active role in an HA cluster or is a standalone operating node | No; this is the primary path for read/write operations. |
| **Regular standby** | Node is initialized and unsealed, but does not hold the active role | No; a normal backup member as long as it remains connected and can forward/redirect requests. |
| **Performance standby** | Enterprise node able to serve certain read-only requests locally; write requests are forwarded to active | No; depends on cluster design and request path. |
| **DR secondary** | Secondary cluster in Disaster Recovery replication, distinct from the primary cluster's active node | Not by default a serving endpoint for primary business traffic. |
| **Uninitialized** | Vault has not been initialized | Not ready to serve workloads; requires administrator bootstrap workflow. |
| **Sealed** | Vault has not unlocked its data to serve regular requests | Not ready; check unseal/auto-unseal mechanism and root cause. |
| **HA unhealthy** | Standby cannot communicate with active | Problem with cluster participation; investigate HA connectivity. |
| **Removed from cluster** | Node has been removed from the HA cluster | Should not receive normal application traffic. |

**Two questions must be asked separately:** "What role is the node playing?" and "Can this node serve the business flow being observed?" A standby can satisfy a request by forwarding to the active node, yet still report HTTP `429` on the default health endpoint.

```mermaid
flowchart TD
    A["HTTP GET /v1/sys/health"] --> B{"initialized?"}
    B -->|"false"| U["501: uninitialized"]
    B -->|"true"| C{"sealed?"}
    C -->|"true"| S["503: sealed"]
    C -->|"false"| D{"Cluster role / condition?"}
    D -->|"active"| E["200: active"]
    D -->|"HA standby"| F["429: standby"]
    D -->|"performance standby"| G["473: performance standby"]
    D -->|"DR secondary"| H["472: DR secondary"]
    D -->|"standby lost link to active"| I["474: HA unhealthy"]
    D -->|"removed"| J["530: removed"]
```

The diagram expresses **how to interpret the logical outcome**, not the exact internal branch order inside Vault. Codes shown are defaults; operators can customize them via query parameters.

## 2. Standard Endpoint: `GET` and `HEAD /v1/sys/health`

The Vault System API provides:

```http
GET /v1/sys/health HTTP/1.1
Host: vault.example.internal:8200
```

And a status-code-only variant:

```http
HEAD /v1/sys/health HTTP/1.1
Host: vault.example.internal:8200
```

- **`GET`** returns an HTTP status and JSON containing flags such as `initialized`, `sealed`, `standby`, `performance_standby`, along with version- and deployment-mode-dependent fields.
- **`HEAD`** serves the same HTTP status classification purpose but **has no response body**. Ideal for probes that only need the status code.
- This is a **per-Vault-node health** endpoint. When sent through a load balancer, you are observing whichever node the load balancer selected, not necessarily a fixed node.
- According to current Vault documentation, this endpoint is called from the **root namespace**. With Vault Enterprise namespaces, pay attention to namespace configuration and request paths; do not treat a child namespace's health as the health of the entire cluster.

Normally, you do not need to send a Vault client token just to read health. Do not embed root tokens or workload tokens in probes unnecessarily. At the same time, restrict access to monitoring endpoints under organizational network policy, as the metadata can disclose cluster details.

### Default HTTP Codes

| HTTP status | Vault State | Interpretation in Monitoring |
| --- | --- | --- |
| `200` | **Initialized, unsealed, active** | Node is active and can receive requests; does not yet prove all business operations will succeed. |
| `429` | **Regular standby** | Valid HA state if the node still communicates with active; does not mean "server overloaded" on this endpoint. |
| `472` | **DR secondary** | Do not treat as a direct substitute endpoint for primary; apply separate DR policy. |
| `473` | **Performance standby** | Enterprise node serving certain reads locally; decide routing based on topology. |
| `474` | **HA unhealthy** | Standby/performance standby cannot reach active; alert if persistent. |
| `501` | **Uninitialized** | Not initialized; bootstrap must complete before using secrets. |
| `503` | **Sealed** | Node is sealed and not serving regular application requests. |
| `530` | **Removed** | Node has been removed from the HA cluster; do not route workloads to it. |

These codes carry **semantics specific to `/sys/health`**. On **other business APIs**, `429` can still mean rate limiting/quota; `503` can also relate to overload or service outage. Do not write a blanket rule that "every HTTP 429 from Vault means standby".

In particular, during periods of cluster instability, Vault may temporarily return `429` for a node whose role is DR secondary/performance standby. Combine JSON, topology, and state-change history rather than drawing permanent conclusions from a single sample.

## 3. Reading JSON Fields in the Right Order

Illustrative response from an active node:

```json
{
  "initialized": true,
  "sealed": false,
  "standby": false,
  "performance_standby": false,
  "replication_performance_mode": "disabled",
  "replication_dr_mode": "disabled",
  "server_time_utc": 1790000000,
  "version": "1.x.x",
  "cluster_name": "vault-lab"
}
```

Illustrative response from a regular standby:

```json
{
  "initialized": true,
  "sealed": false,
  "standby": true,
  "performance_standby": false,
  "version": "1.x.x"
}
```

These examples contain only **selected fields**; actual JSON and metadata values depend on Vault version, HA/Enterprise mode, and node startup state. The `server_time_utc` field is a sample timestamp and carries no meaning for asserting node health.

Reliable reading order:

1. If `initialized=false`, the node is **uninitialized**; do not interpret it further as an available active/standby.
2. If `sealed=true`, the node **cannot serve normal workloads**, even though metadata may be present.
3. Only when `initialized=true` and `sealed=false` should you distinguish HA role via the HTTP code and `standby`, `performance_standby`, and replication mode flags.
4. If the HTTP code is `474` or `530`, prioritize handling the abnormal cluster state, even if individual flags look like a normal standby state.
5. If there is no response due to timeout/TLS/DNS, the state is **unknown**; do not hardcode it as `sealed` or `standby`.

Do not rely solely on `standby=false` to conclude "primary active": a node in a DR secondary cluster or transitional state may require separate analysis.

## 4. Checking with cURL and Vault CLI

Assume `VAULT_ADDR` points to the **exact node to check**, such as `https://vault-a.example.internal:8200`, and `VAULT_CACERT` points to a trusted CA if the organization uses a private CA.

### Status Code Only

```bash
# Do not use --fail: 429/472/503 are expected check results to observe.
curl --silent --show-error \
  --cacert "$VAULT_CACERT" \
  --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  "${VAULT_ADDR%/}/v1/sys/health"
```

If the certificate is trusted by the OS, `--cacert` can be omitted. **Do not use `-k`/`--insecure` in official monitoring workflows**, as it bypasses TLS verification.

To view both JSON and status in one call:

```bash
curl --silent --show-error \
  --cacert "$VAULT_CACERT" \
  --include \
  "${VAULT_ADDR%/}/v1/sys/health"
```

For a regular standby node, the response may be `HTTP/1.1 429` with JSON `initialized=true`, `sealed=false`, `standby=true`. This is a **valid standby** condition. Do not use `curl --fail` as proof that Vault is unreachable: that option treats HTTP 4xx/5xx as curl failures.

With `HEAD`, only headers are returned without JSON:

```bash
curl --silent --show-error --head \
  --cacert "$VAULT_CACERT" \
  "${VAULT_ADDR%/}/v1/sys/health"
```

### Reading with `jq` and Classifying Explicitly

```bash
# Print key fields while keeping the outer HTTP status intact.
curl --silent --show-error \
  --cacert "$VAULT_CACERT" \
  "${VAULT_ADDR%/}/v1/sys/health" \
  | jq '{initialized, sealed, standby, performance_standby,
         replication_dr_mode, replication_performance_mode}'
```

Example monitoring script printing only **non-sensitive status labels**:

```bash
#!/usr/bin/env bash
set -u

endpoint="${VAULT_ADDR%/}/v1/sys/health"
code="$(curl --silent --show-error \
  --cacert "$VAULT_CACERT" \
  --output /dev/null \
  --write-out '%{http_code}' "$endpoint")" || {
  echo "UNKNOWN: transport/TLS/DNS/timeout"
  exit 2
}

case "$code" in
  200) echo "ACTIVE";;
  429) echo "STANDBY";;
  472) echo "DR_SECONDARY";;
  473) echo "PERFORMANCE_STANDBY";;
  474) echo "HA_UNHEALTHY";;
  501) echo "UNINITIALIZED";;
  503) echo "SEALED";;
  530) echo "REMOVED";;
  *)   echo "UNKNOWN_HTTP_$code";;
esac
```

This script is **only a default-code classifier**. If the health query customizes status codes, if an intermediary proxy exists, or if the endpoint is not `/sys/health`, you cannot apply this mapping mechanically. In real environments, include timeouts, measurement timestamps, node differentiation, bounded retries, and proper TLS handling.

The `vault status` command also aids manual diagnostics (`Initialized`, `Sealed`, `HA Enabled`, `HA Mode`, active address, etc.). However, CLI output can vary across versions/deployments; load balancers should rely on the health API with its explicit status contract.

## 5. Why Standby Is Not Automatically an Error

In a standard Vault HA cluster, the active node handles operations while standby nodes stand ready as backups. When a request reaches a standby:

- If **request forwarding** is available, the standby can forward the request to the active node over the cluster channel, receive the response, and return it to the client.
- If request forwarding is disabled or fails, the standby may return an **HTTP `307` redirect** to the active node's `api_addr`. The client must be able to reach that address and handle redirects properly.
- If the standby cannot reach the active node, health may return `474`; request forwarding or redirection is no longer reliable.

Therefore, **a `429` on `/sys/health` and the outcome of an application's KV/Transit call are two separate things**: a standby can forward requests successfully even though its default health status is not `200`.

```mermaid
flowchart LR
    A["Java Application"] --> LB["Load balancer / Vault endpoint"]
    LB --> Active["Active Vault"]
    LB --> Standby["HA standby: /sys/health = 429"]
    Standby -->|"Forward over cluster channel"| Active
    Standby -.->|"Fallback HTTP 307"| A
    Active --> Store[("Vault storage / Raft")]
```

The diagram shows two request-handling mechanisms; it does not mean a single request always both forwards and redirects. In practice, the choice depends on cluster state, configuration, and connectivity.

With **performance standby** (Vault Enterprise), certain non-storage-writing requests can be handled locally on that node; write requests are forwarded to active. Yet even a performance standby does not grant unrestricted read/write access: the client still needs a valid token and Vault ACLs for the exact path.

With **DR secondary**, nodes belong to a separate replication topology. Do not place a DR secondary cluster into the primary's active pool just to add another backup machine; DR promotion/failover requires its own runbook.

## 6. Load Balancer Health Checks: Pick the Right Target

You must decide whether the load balancer uses the health check to **select only the active node** or **allow requests into healthy standbys as well**.

| Goal | Suggested Probe Endpoint | What `200` Indicates |
| --- | --- | --- |
| Route directly to active only | `/v1/sys/health` | With default codes, only a healthy active node is eligible. |
| Accept regular standbys capable of forward/redirect | `/v1/sys/health?standbyok=true` | Active and regular standbys can return the active code; must ensure HA forwarding/redirect works. |
| Accept performance standbys | `/v1/sys/health?perfstandbyok=true` | Active and eligible performance standbys can return the active code; does not automatically include regular standbys. |
| Accept both regular and performance standbys | `/v1/sys/health?standbyok=true&perfstandbyok=true` | All three roles can return the active code, barring other abnormal conditions. |

`standbyok=true` changes a regular standby's health code to the **configured active code** (default `200`); it **does not turn a standby into active** and does not apply to performance standbys. `perfstandbyok=true` applies to performance standbys; DR secondary, sealed, uninitialized, unhealthy, or removed nodes should not be treated as primary-ready via these two options.

Codes can be customized using query parameters such as `activecode`, `standbycode`, `performancestandbycode`, `drsecondarycode`, `haunhealthycode`, `sealedcode`, `uninitcode`, and `removedcode`. For example:

```http
GET /v1/sys/health?standbyok=true
GET /v1/sys/health?perfstandbyok=true
GET /v1/sys/health?standbycode=204
```

**Caution:** if you set `sealedcode=200` or `uninitcode=200`, a monitor checking only HTTP `200` can mark a node unable to return secrets as ready. Some Kubernetes bootstrap workflows intentionally configure probes to "accept sealed/uninitialized" during initial setup, but that is a **different objective** from confirming Vault is ready to serve applications.

When using a load balancer, measure health on **each backend node** and track roles per node, rather than calling the load balancer address once and concluding the whole cluster is active.

## 7. Kubernetes: Distinguishing Startup, Liveness, and Readiness

In Kubernetes, three operational questions are distinct:

- **Startup:** has the process started far enough to begin ongoing checks?
- **Liveness:** is the process still running or wedged and needing a restart?
- **Readiness:** should business requests be routed to this Pod right now?

If using `/sys/health` for Vault Pod readiness so a load balancer lets standbys accept requests, configure it to match your cluster design, for example:

```yaml
# Excerpt of a probe configuration for a Vault Pod/StatefulSet;
# apply only when environment TLS and networking are configured accordingly.
readinessProbe:
  httpGet:
    path: /v1/sys/health?standbyok=true&perfstandbyok=true
    port: 8200
    scheme: HTTPS
  periodSeconds: 10
  timeoutSeconds: 3
  failureThreshold: 3
```

**Do not copy this snippet as a "universal configuration for every system".** If you only want the active node in the pool, keep the default endpoint. If you want standbys in the pool, verify request forwarding/redirects, `api_addr`, `cluster_addr`, TLS, and inter-node connectivity. Some deployments use a separate probe for bootstrap/unseal or a TCP check for liveness to avoid restart loops while sealed during startup.

Do not force a sealed node's readiness probe to return `200` just so the Pod shows `Ready`, unless the explicit goal is to support a bootstrap step rather than serve secrets. And **the readiness of a Spring Boot application that depends on Vault** is a separate check from Vault Pod readiness: the app needs to verify it can access the required KV/Transit/PKI paths with its workload token.

## 8. Classifying via Spring Vault in a Java Application

Spring Vault provides `VaultOperations.opsForSys().health()`, which returns `VaultHealth`. The `VaultHealth` interface exposes `isInitialized()`, `isSealed()`, `isStandby()`, `isPerformanceStandby()`, and `isRecoveryReplicationSecondary()`.

Example of a **node state classification** component:

```java
import org.springframework.stereotype.Component;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultHealth;

@Component
public class VaultNodeStateReader {

    private final VaultOperations vault;

    public VaultNodeStateReader(VaultOperations vault) {
        this.vault = vault;
    }

    public NodeState readState() {
        VaultHealth health = vault.opsForSys().health();

        if (!health.isInitialized()) {
            return NodeState.UNINITIALIZED;
        }
        if (health.isSealed()) {
            return NodeState.SEALED;
        }
        if (health.isRecoveryReplicationSecondary()) {
            return NodeState.DR_SECONDARY;
        }
        if (health.isPerformanceStandby()) {
            return NodeState.PERFORMANCE_STANDBY;
        }
        return health.isStandby() ? NodeState.STANDBY : NodeState.ACTIVE;
    }

    public enum NodeState {
        ACTIVE,
        STANDBY,
        PERFORMANCE_STANDBY,
        DR_SECONDARY,
        SEALED,
        UNINITIALIZED
    }
}
```

Key implementation considerations:

1. This **classifies a `VaultHealth` object when a response is read**; if Spring Vault throws an exception due to HTTP, TLS, network, or 4xx/5xx, handle it separately. Never convert every exception into `SEALED`.
2. `VaultHealth` does not expose every granular state such as `HA_UNHEALTHY=474` or `REMOVED=530` via the flags in this example. For complete monitoring, collect the **raw HTTP status** from `/sys/health` on each node.
3. If `VaultOperations` connects via a load balancer, two consecutive calls may land on different nodes; the result describes **the node that answered**, not the entire cluster.
4. Avoid calling health on every business request path unless necessary. Use a monitoring component with appropriate timeouts, short caching, or scheduled checks so you do not generate extra load on Vault.
5. `opsForSys().health()` is **not** authorization for an application to call `initialize`, `seal`, or `unseal`: administrative actions require separate permissions and operational procedures.

Below is an example error-handling boundary at the caller layer:

```java
import org.springframework.vault.VaultException;

public final class VaultHealthBoundary {

    public static VaultNodeStateReader.NodeState inspectOrReportUnknown(
            VaultNodeStateReader reader) {
        try {
            return reader.readState();
        } catch (VaultException ex) {
            // Failure to query health differs from a confirmed sealed/standby state.
            // Record UNKNOWN status in the monitoring system.
            throw new IllegalStateException(
                    "Vault health cannot be determined", ex);
        }
    }
}
```

In this final snippet, `UNKNOWN` is a **suggested monitoring label**, not a value returned by `VaultHealth` itself. When logging exceptions, scrub sensitive data so you do not leak internal URIs, tokens, or payloads from other requests. To monitor independently of Spring Vault's exception layer, use a dedicated HTTP client/probe to capture exact status codes.

## 9. Node Status Does Not Replace Business Verification

Even when `/sys/health` returns `200`, an application can still fail due to:

- Expired workload token, failed renewal, or policy disallowing KV reads.
- Wrong mount path, KV v1 vs. v2 mismatch, deleted secret, or non-existent secret.
- Transit key minimum version restriction, wrong context, or PKI role disallowing certificate issuance.
- Network path failure between the app and Vault load balancer, even while directly probed nodes are healthy.
- Storage/cluster just switched active nodes, causing a business request to fail even though health has transitioned.

Therefore, maintain **two observation layers**:

| Layer | Check | Question Answered |
| --- | --- | --- |
| Node/cluster | `/sys/health`, role, HA status, connectivity | Is the node initialized/unsealed and what role does it hold? |
| Workload transaction | Login, read a test KV per policy, encrypt/decrypt test Transit, appropriate PKI check if needed | Can this workload complete real tasks with its assigned permissions? |

Transactional checks should use **least privilege** and synthetic secrets or controlled test resources. Never log real keys, real passwords, or tokens. Never let a health check modify critical data or issue unrestricted certificates just to probe availability.

## 10. Common Diagnostic Scenarios

### Case A: A Node Returns `429`, Yet the Application Still Reads Secrets

This is usually an HA standby forwarding requests to active. Check `initialized=true`, `sealed=false`, `standby=true`; verify `api_addr`/`cluster_addr` and observe forwarding behavior. A `429` on the **health endpoint** alone is insufficient to conclude an application failure.

### Case B: Load Balancer Considers Only `200` Healthy; Two Standbys Are Dropped

If the goal is to **route strictly to active**, this behavior may be intended. If the architecture requires standbys to receive requests for forwarding, consider `standbyok=true` after testing forwarding/redirects. Do not alter status codes blindly, as doing so masks abnormal conditions.

### Case C: Node Returns `503`, `sealed=true`

Temporarily remove from the business request flow. Inspect auto-unseal, KMS/HSM, storage, and restart events. Never automatically call `unseal` with root privileges from normal Java requests.

### Case D: Node Returns `501`, `initialized=false`

The cluster or new storage has not been initialized, or backend configuration points to a data space without Vault state. Investigate the cause and verify topology before running an initialization procedure. **Never re-initialize a live operating cluster just because one node returns `501`**.

### Case E: Node Returns `474` Persistently

This indicates an HA standby cannot connect to the active node. Inspect cluster port (usually `8201`), inter-node TLS, internal routing, `cluster_addr`, and leader election status. Do not treat it as a healthy standby merely because the node is unsealed.

### Case F: After Failover, Health Oscillates `200 ↔ 429`

During a leader election, transient role switches between nodes are normal. Track the time series by **node ID/timestamp**, comparing against lease/leader election duration and outage window. Only trigger alerts or change probes after understanding what the oscillations mean.

## 11. Integration Testing Plan

A single-node dev Vault normally only has an active node, so it is **insufficient for verifying standby states and failover**. For realistic HA cases, you need a test cluster with at least two or three nodes and HA-capable storage; perform seal/unseal, node stops, or leader elections only on a **dedicated test environment**.

| Test | Condition/Action | Expected Outcome |
| --- | --- | --- |
| H01 | Call GET health on active node | Default `200`; `initialized=true`, `sealed=false`, active role. |
| H02 | Call GET health on healthy standby | Default `429`; standby is not treated as a cluster outage. |
| H03 | Standby with `standbyok=true` | Returns configured active code, while role flags do not become active. |
| H04 | Enterprise performance standby | Default `473`; can return active code if `perfstandbyok=true`. |
| H05 | Fresh uninitialized Vault node | Default `501`; must not serve workloads. |
| H06 | Node sealed in lab | Default `503`; must not serve workloads. |
| H07 | Disconnect standby from active in lab | May return `474`; monitoring does not label it healthy standby. |
| H08 | Perform controlled failover | New active node appears; routing updates; no verified data loss. |
| H09 | Sever Java client's connection to Vault | Receives network/timeout error; does not mark `SEALED` without an HTTP response. |
| H10 | Active healthy but workload lacks KV policy | Health may still be `200`; business logic reports permission denied and handles separately. |
| H11 | Load balancer with 1 active + 2 standbys | Per-backend probes distinguish nodes; app requests are forwarded/redirected properly. |
| H12 | Customize `standbycode=204` | Test recognizes the customized code rather than classifying by default codes. |

### A Simple Shell Check for Active

```bash
code="$(curl --silent --show-error \
  --cacert "$VAULT_CACERT" \
  --output /dev/null \
  --write-out '%{http_code}' \
  "${VAULT_ADDR%/}/v1/sys/health")" || exit 2

if [ "$code" = "200" ]; then
  echo "PASS: target node reports active health"
else
  echo "INFO: target reports HTTP $code; inspect role and topology"
fi
```

Do not consider forced `501`, `503`, or `474` test cases passing merely because cURL exits with an error. You must prove requests hit the **exact node/component you intentionally modified**, observe the exact code/status, then restore topology and retest the business flow.

For Java, unit tests can mock `VaultHealth` to verify the classification logic in Section 8. Integration tests should run against a real Vault to verify health parsing, forwarding, TLS, and failover; mocks do not substitute for HA verification.

## 12. Operations and Security Checklist

- **Track per node:** node address, role, timestamp, HTTP code, `initialized/sealed/standby`, replication mode, and response latency.
- **Choose the right probe:** active-only vs. standby-eligible is an architectural decision, not a universal default for every cluster.
- **Separate failure causes:** sealed/uninitialized/HA-unhealthy/removed differ from healthy standby, network timeout, missing permissions, or business API rate limits.
- **Protect TLS:** use a valid CA and sensible timeouts; never disable certificate verification to "fix" a health check.
- **Enforce least privilege:** health checks do not need a root token; administrative initialize/unseal/seal APIs require controlled procedures.
- **Observe HA transitions:** alert based on incident duration and request-serving impact, avoiding noise on every brief role change.
- **Test from the workload's perspective:** after health checks, verify KV/Transit/PKI access using test resources and actual workload identities.

**Key takeaway:** `active` and `standby` are HA roles; `uninitialized`, `sealed`, lost HA connectivity, and removed are distinct reasons for unavailability. `/sys/health` classifies the node, while answering "can the Java application use secrets?" requires additionally verifying business flows through Spring Vault.

## References

- HashiCorp Vault — [System health API](https://developer.hashicorp.com/vault/api-docs/system/health): full response codes, `standbyok`/`perfstandbyok` parameters, and JSON structure.
- HashiCorp Vault — [High Availability](https://developer.hashicorp.com/vault/docs/concepts/ha): active/standby, forwarding, redirects, and HA configuration.
- HashiCorp Vault — [Performance standby](https://developer.hashicorp.com/vault/docs/enterprise/performance-standby): local reads and write forwarding in Vault Enterprise.
- Spring Vault — [`VaultSysOperations`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultSysOperations.html) and [`VaultHealth`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultHealth.html).
- HashiCorp Vault — [Monitoring and observability](https://developer.hashicorp.com/validated-designs/vault/administration-guide/monitoring-and-observability): monitoring nodes, clusters, and synthetic transactions.
