# Testing Recovery After Vault or Network Connectivity Returns

> **Chapter:** Errors and Resilience  
> **Lesson:** Testing Recovery After Vault or Network Connectivity Returns  
> **Context:** In the **SPRING_VAULT** module, Java applications use `VaultTemplate`, workload authentication, and Vault ACLs to access KV secrets, database credentials, Transit encryption, and PKI while managing tokens and leases. This lesson focuses on **verifying behavior across all three phases—before, during, and after an incident**, especially recovery when Vault **or the network path to Vault** comes back online.

Never treat "Vault returned HTTP 200" as proof that the application has fully recovered: tokens may have expired; database leases may have been revoked; JDBC pools may still hold stale passwords; TLS clients may still hold expired certificates; or retry jobs may have created duplicate resources.

## 1. Objectives and Testing Scope

After this lesson, you will be able to:

1. Separate **Vault unavailability**, **network failures**, **sealed/standby Vault**, and **authentication/authorization** from business errors.
2. Design tests across three phases—**NORMAL → OUTAGE → RECOVERY**—measuring detection time, emitted errors, recovery time, and data consistency.
3. Verify `VaultTemplate` restores connectivity after a network partition or Vault restart without restarting the Java process when the architecture supports it.
4. Test **token TTL expiring during disconnection**, **revoked dynamic secret leases**, **rotated static database passwords**, and **expired PKI certificates**.
5. Apply conditional retries, backoff, timeouts, circuit breakers, readiness, and traffic ramp limits while avoiding duplicate side effects.
6. Write integration test scenarios against an **isolated** Vault environment using Testcontainers/Toxiproxy or a controllable proxy.
7. Confirm the application **leaks no secrets** and never downgrades security under failure.

**Scope:** Tests use dummy data and a lab Vault service. Stopping nodes, sealing/unsealing, revoking tokens, or changing credentials **must run only in test environments** with appropriate operational privileges.

## 2. Recovery Model: Collect Evidence for Every Phase

A solid test starts from a **known healthy baseline**, injects a **controlled fault**, and proves **the business flow succeeds again**.

```mermaid
stateDiagram-v2
    [*] --> Healthy: Vault can serve workload
    Healthy --> Degraded: Network drop / Vault down / sealed
    Degraded --> Recovering: Network or Vault returns
    Recovering --> Healthy: Auth + secret read + consumer all PASS
    Recovering --> Degraded: Token expired / lease revoked / retry failed
```

| Phase | Action in Test | Evidence to Collect |
| --- | --- | --- |
| **Baseline** | Valid workload token; execute `VaultTemplate.read(...)`; consumer uses secret successfully | Expected value, latency, KV/lease version, readiness `UP` |
| **Injection** | Block network path or make **lab Vault** stop serving requests | Bounded-time failure, no hung threads, no plaintext/token in logs |
| **Outage** | Send a defined batch of requests while disconnected | Accurate error classification; bounded retries; circuit breaker/backpressure; accurate readiness |
| **Restore transport/server** | Remove network fault or restart/unseal lab Vault | Endpoint truly reachable and health status accurate |
| **Re-auth/reconcile** | Re-verify tokens, leases, new secret versions, and client state | Never blindly use expired tokens/credentials; never issue unbounded credentials |
| **Application recovery** | Re-run a **real business operation** through `VaultTemplate` and consumer | Operation succeeds, data valid, pool/client updated |
| **Stabilization** | Sustain additional requests across an observation window | No recurring errors, no resource leaks, metrics and readiness restored |

Useful timestamps:

```text
t0 = last valid read/write before failure
t1 = start of network loss or Vault down
t2 = first failure detected by application
t3 = moment network/lab Vault is restored
t4 = moment login/secret lifecycle is ready
t5 = first business operation succeeds again

Detection latency = t2 - t1
Application recovery latency = t5 - t3
```

Set pass/fail thresholds **according to your system's SLO targets**, rather than treating lab figures as Spring Vault defaults. For instance, a lab test might require connection timeouts within 3 seconds and a valid read succeeding within 30 seconds after `t3`. In real production systems, also measure p95/p99 latency, retry counts, rejected request volume, and teardown time for old resources.

## 3. Accurate Diagnosis: Vault, Network, or Permissions?

No single HTTP status code suffices to identify the root cause. When the network drops, Java may encounter connect timeouts, read timeouts, TLS handshake failures, or DNS errors with **no HTTP response at all**. When Vault is reachable, `/v1/sys/health` reports node/cluster state under its own semantics.

### 3.1. Health API and Inference Limits

Common default status codes returned by `GET /v1/sys/health`:

| HTTP Code | Typical Meaning |
| --- | --- |
| `200` | Node initialized, unsealed, active |
| `429` | Standby node (on the **health endpoint**; does not automatically mean rate limiting) |
| `472` | Disaster-recovery secondary |
| `473` | Performance standby |
| `474` | Standby unable to reach active |
| `501` | Uninitialized |
| `503` | Sealed |
| `530` | Node removed from cluster |

Codes can be customized by health API query parameters, proxy/load-balancer config, and Vault version. `standbyok`/`perfstandbyok` alter health interpretation in some setups; a **normal** API request returning `429` can also indicate rate/quota limits. Always combine **endpoint + code + response + context** rather than hardcoding `429 = Vault error` everywhere.

```bash
# Run against lab Vault URL; no Vault token needed to read health:
curl --silent --show-error --max-time 3 \
  http://127.0.0.1:8200/v1/sys/health

# Checks only seal status, not workload capabilities:
curl --silent --show-error --max-time 3 \
  http://127.0.0.1:8200/v1/sys/seal-status
```

In production, enforce HTTPS, CA validation, authorized network paths, and careful exposure of health endpoints. `/sys/health` returning `200` is only a **baseline precondition**; application tests still need an actual transaction **using the right Vault token and right secret path**.

### 3.2. Root-Cause Classification Matrix

| Java Client Symptom | Common Root Cause | Response Policy |
| --- | --- | --- |
| `ConnectException`, connect timeout | DNS, listener, routing, network, or Vault not started | Bounded retry + backoff/jitter; update readiness |
| Read timeout / connection reset | Network dropped **after request sent**, or server overloaded | Check side effects before retrying resource-creating calls |
| HTTP `503` from Vault | Sealed, maintenance, overloaded, or backend unavailable | Backoff; check health/ops; never attempt unseal from workload |
| HTTP `500`/`502` | Internal/plugin/external backend error | Retry only when operation is safe; log redacted event |
| HTTP `403` | Expired/revoked token, missing policy, or auth error | Verify auth/role; do not retry endlessly with same token |
| HTTP `400` | Invalid payload, missing field, or wrong endpoint/format | Fix request; never treat as transient network glitch |
| HTTP `404` | Missing path **or** Vault masking existence due to permissions | Inspect mount/policy safely; no blind retries |
| HTTP `429` from a **business API** | Configured quota/rate limiting | Honor signals/wait intervals, shed load, retry with backoff |
| Vault health healthy yet `VaultTemplate` still fails | Credentials/policies/leases/client connections not recovered yet | Test each layer explicitly; never declare `UP` prematurely |

**Key reminder:** 403 and 404 must never be solved by silently switching to a **root token**. Workloads must use only an appropriately scoped identity, such as a configured Kubernetes Auth or AppRole identity.

## 4. Data Type Dictates Recovery Strategy

| Source / Object | While Disconnected | After Vault Returns | Pass Criteria |
| --- | --- | --- | --- |
| **KV v2** holding config/secrets | May keep **verified snapshot** while time policy allows; cannot fetch new values | Re-read `secret/data/...`; compare `metadata.version`; validate and publish snapshot atomically | Workload uses valid version, never overwrites with null, never uses expired cache |
| **Transit encrypt/decrypt** | Vault-dependent ops fail; never fall back to weak local encryption | Re-send permitted requests, preserving `vault:vN:` format | Crypto outputs verify; plaintext never buffered insecurely |
| **Database dynamic creds** | Cannot issue creds or renew leases; open DB connections may continue per TTL and server | Re-check token/lease; if old is invalid, fetch new creds and swap pool | **New** connections log in cleanly; old users closed/revoked properly |
| **Database static creds** | Client may hold old password; Vault may have rotated it during outage | Re-read `database/static-creds/...`, verify new username/password, swap pool | New DB logins succeed; do not confuse rotation TTL with a lease ID |
| **PKI/certificate** | Cannot re-issue certificates; old cert still has its expiry date | Re-issue/validate chain, rebuild SSL context/clients as needed | New TLS handshakes succeed with valid certificate |
| **Vault workload token** | Cannot renew or re-login while network is down | Renew or re-auth per auth method; verify active permissions | `VaultTemplate` succeeds with **workload token**, never admin credentials |
| **Secret lease** | TTL keeps ticking; may expire or be revoked when token expires | Renew/recreate matching lease type, process events, start new consumer | No new connections opened with invalidated credentials |

If the application uses **secret caching**, define time limits, scope, and revocation rules. Secrets subject to immediate revocation (API keys, revoked mTLS certificates) do not fit a "keep using cached credentials indefinitely" strategy. When no valid authentication material remains, **fail closed** and report controlled errors.

In Spring Vault, `SecretLeaseContainer` manages **leased** secrets; `SessionManager` and `LifecycleAwareSessionManager` manage auth tokens. `SessionLeaseContainer` or authentication listeners (depending on version) help restore secret lifecycles after re-login. Never assume that obtaining a new token automatically revives old leases.

## 5. Preparing an Isolated Lab Environment

### 5.1. Required Components

```mermaid
flowchart LR
    T["JUnit 5 / Test runner"] --> A["Spring Boot test application"]
    A --> P["Toxiproxy (controls TCP path)"]
    P --> V["Vault test container"]
    V --> K["Test KV v2 path"]
    V --> D["Database / PKI / Transit (added per test)"]
    A --> M["Metrics + Redacted logs"]
```

Use a **dedicated dev/test Vault instance**, Java JUnit 5, Testcontainers, and Toxiproxy (or a toggleable proxy). A Vault dev container is convenient for testing **network loss and reconnection to the same Vault process** because it needs no manual init/unseal. It **does not** prove data survives a Vault restart on persistent storage: dev mode typically uses ephemeral storage and auto-initializes, so restarts can wipe secrets and tokens.

To test **real Vault restarts while preserving state**, use a staging/lab cluster running Integrated Storage (Raft) or durable storage with its own **init/unseal/auto-unseal** workflow. Never run destructive seal/restart tests on clusters serving real workloads.

### 5.2. Dummy Test Fixtures and Minimal Permissions

Example once lab Vault is running with KV v2 mounted at `secret/`:

```bash
# Provisioning step executed by a TEST admin token:
vault kv put -mount=secret recovery-lab marker=ready version-note=baseline

# Workload reads only one KV v2 path:
# File recovery-lab.hcl
```

```hcl
path "secret/data/recovery-lab" {
  capabilities = ["read"]
}
```

```bash
# Test operator writes policy and issues a dedicated role/token for the workload.
vault policy write recovery-lab recovery-lab.hcl

# Lab-only: issue a short-TTL service token for testing.
vault token create -type=service -policy=recovery-lab -ttl=30m
```

Test `vault read secret/data/recovery-lab` with the **workload token** before cutting the network. With Java `VaultTemplate.read("secret/data/recovery-lab")`, KV v2 returns `data.data.marker` and `data.metadata`; distinguish the JSON envelope from the `marker` value.

Root tokens belong strictly to provisioning/test harnesses. Never use root tokens for the workload under test when verifying policies, session renewal, or leases; never commit tokens/passwords into production source, CI logs, or test reports. Choose token TTLs deliberately: **test A** uses a TTL long enough to survive the outage; **test B** uses a very short TTL to verify re-authentication.

### 5.3. What Must the Baseline Verify?

1. Using the workload token, call `VaultTemplate.read("secret/data/recovery-lab")`.
2. Assert the response contains `data.data.marker=ready`.
3. Record `t0`, version number if present, and request latency.
4. Verify the application **actually uses the secret** (e.g., connects to the DB or calls Transit if the test includes that dependency).
5. Save evidence **containing no plaintext/tokens/lease IDs**; you may save status enums, versions, HTTP status classes, and sanitized correlation IDs.

## 6. Simulating Network Loss and Recovery with Toxiproxy

Toxiproxy is an API-controlled TCP proxy. With Testcontainers, the test runner places Toxiproxy between the Java app and the Vault container. When the proxy is disabled, Vault **remains running**; once re-enabled, the app must execute fresh requests cleanly. This cleanly separates **network outages** from **Vault downtime**.

```mermaid
sequenceDiagram
    participant Test as JUnit runner
    participant Java as Spring Vault app
    participant Proxy as Toxiproxy
    participant Vault as Vault test instance
    Test->>Java: Baseline KV read
    Java->>Proxy: GET /v1/secret/data/recovery-lab
    Proxy->>Vault: Forward
    Vault-->>Java: marker=ready
    Test->>Proxy: Disable / toxic network cut
    Test->>Java: KV read during outage
    Java-xProxy: Connect / read timeout
    Java-->>Test: Bounded error, no secret leaked
    Test->>Proxy: Enable / remove toxic
    Test->>Java: Scheduled retry with backoff
    Java->>Proxy: GET /v1/secret/data/recovery-lab
    Proxy->>Vault: Forward
    Vault-->>Java: marker=ready
    Java-->>Test: Recovered
```

**Three network fault types to test separately:**

1. **Connection refused/reset:** sever connections before sending requests or drop open sockets; ideal for testing reconnects and connection pools.
2. **Blackhole/timeout:** TCP never responds; ideal for testing `connectTimeout`, `readTimeout`, overall deadlines, and thread bounds.
3. **Latency + jitter:** Vault remains reachable yet slow; ideal for testing backoff, circuit breakers, and preventing synchronized pod retries.

Testcontainers for Java supports `ToxiproxyContainer` and the Toxiproxy Java client; exact versions, imports, and minor APIs may vary. Sample setup:

```java
// Toxiproxy is attached to the same Docker network as Vault:
ToxiproxyClient control = new ToxiproxyClient(
        toxiproxy.getHost(), toxiproxy.getControlPort());

Proxy proxy = control.createProxy(
        "vault-proxy",
        "0.0.0.0:8666",   // Port inside the proxy container
        "vault:8200");    // Vault network alias hostname

String vaultUrl = "http://" + toxiproxy.getHost()
        + ":" + toxiproxy.getMappedPort(8666);

// All Spring Vault clients must connect via vaultUrl.
proxy.disable();    // Cut traffic in a controlled test.
proxy.enable();     // Remove fault, restore normal connectivity.
```

Ensure the test never accidentally calls `vault.getHttpHostAddress()` directly when measuring proxy recovery. If the application runs in a **container on the same network**, its URI must use the proxy's internal hostname/port rather than the host-mapped port.

### 6.1. Automated Test with JUnit 5 + Testcontainers

The following is an **integration test for the connection layer and `VaultTemplate.read`**. Token/secret setup lives inside the dev Vault test container. Adjust dependencies/imports to match your Testcontainers/Spring Vault versions before running.

```java
import java.net.URI;
import java.time.Duration;
import java.util.Map;

import eu.rekawek.toxiproxy.ToxiproxyClient;
import eu.rekawek.toxiproxy.model.Proxy;
import org.junit.jupiter.api.Test;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;
import org.testcontainers.containers.Network;
import org.testcontainers.containers.ToxiproxyContainer;
import org.testcontainers.vault.VaultContainer;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

class VaultNetworkRecoveryIT {

    private static final String TEST_TOKEN = "local-lab-token";

    @Test
    void readsKvAgainAfterNetworkRestored() throws Exception {
        try (Network network = Network.newNetwork();
             VaultContainer<?> vault = new VaultContainer<>(
                     "hashicorp/vault:1.13")
                     .withNetwork(network)
                     .withNetworkAliases("vault")
                     .withVaultToken(TEST_TOKEN)
                     .withInitCommand(
                             "kv put secret/recovery-lab marker=ready");
             ToxiproxyContainer toxiproxy =
                     new ToxiproxyContainer(
                             "ghcr.io/shopify/toxiproxy:2.12.0")
                             .withNetwork(network)) {

            vault.start();
            toxiproxy.start();

            ToxiproxyClient control = new ToxiproxyClient(
                    toxiproxy.getHost(), toxiproxy.getControlPort());

            Proxy proxy = control.createProxy(
                    "vault-recovery", "0.0.0.0:8666", "vault:8200");

            String proxiedUrl = "http://" + toxiproxy.getHost()
                    + ":" + toxiproxy.getMappedPort(8666);

            // Use the proxied URI before constructing VaultTemplate.
            VaultTemplate vaultOps = new VaultTemplate(
                    VaultEndpoint.from(URI.create(proxiedUrl)),
                    new TokenAuthentication(TEST_TOKEN));

            // Important: configure connect/read timeouts on the HTTP client
            // in real tests; library defaults may wait too long.
            assertEquals("ready", readMarker(vaultOps));

            proxy.disable();
            try {
                // Network lost. Exact exception depends on HTTP transport.
                assertThrows(RuntimeException.class,
                        () -> readMarker(vaultOps));
            } finally {
                // Never let a test failure leave the proxy stuck disabled.
                proxy.enable();
            }

            // Verify a real request succeeds again after reconnection.
            await()
                    .atMost(Duration.ofSeconds(30))
                    .pollInterval(Duration.ofMillis(250))
                    .untilAsserted(() ->
                            assertEquals("ready", readMarker(vaultOps)));
        }
    }

    private static String readMarker(VaultTemplate vaultOps) {
        VaultResponse response =
                vaultOps.read("secret/data/recovery-lab");
        assertNotNull(response);
        assertNotNull(response.getData());

        Object inner = response.getData().get("data");
        assertInstanceOf(Map.class, inner);
        Object marker = ((Map<?, ?>) inner).get("marker");
        assertInstanceOf(String.class, marker);
        return (String) marker;
    }
}
```

In this test, `TEST_TOKEN` acts as a **dev-container-only root token** to isolate network-layer testing. Tests covering auth permissions or token refresh must **provision a separate workload token and real role** rather than using `TEST_TOKEN` and assuming production policies work. To fail fast, inject an HTTP request factory with explicit timeouts into the Spring Vault client; unbounded waits will hang the test.

Do not cram too many variables into one test: **network drop while token remains valid** is one case; **network drop during which token expires** is another case requiring its own auth fixture and TTL. Separating them pinpoints where failures arise.

### 6.2. Pass/Fail Criteria for Network Recovery

- **PASS:** baseline reads the right marker; outage requests fail within deadline; after `proxy.enable()`, a real `VaultTemplate` call succeeds within threshold; no unbounded growth in threads, sockets, or timers.
- **FAIL:** requests hang past timeouts, exceptions are swallowed to return dummy data, the app requires a restart to reconnect (when hot recovery is required), or recovery uses the wrong token/credential.
- **What to observe:** circuit breaker closing, retry count, post-restore p95 latency, active connection pool state, and actual traffic path through the proxy.

## 7. Simulating Vault Itself Going Down and Returning

Cutting the network does not prove Vault can restart cleanly. Vault down/restart scenarios must be tested separately because the server may change leaders, enter sealed state, swap certificates, or invalidate permissions/leases during the outage.

### 7.1. Vault Temporarily Unavailable Scenario

In an isolated test Vault environment, e.g., a containerized Vault with appropriate state:

1. Read/verify baseline marker with workload token; measure health and transaction.
2. Temporarily stop the **lab** Vault from serving requests, e.g., pausing the container in a test with cleanup, or using an intentionally sealed Vault instance.
3. Verify Java requests time out / fail in a controlled way; readiness transitions appropriately.
4. Restore the process/node and wait for `initialized=true`, `sealed=false`, and valid HA role.
5. Re-verify tokens, leases, and certificates. If the token expired during the outage, **re-authenticate** via workload identity.
6. Read KV and run a business operation through the client/consumer. Measure elapsed time from server readiness to application recovery.

**Pause/unpause vs. stop/start:** `docker pause` preserves the container process and tests brief interruptions. Stop/start tests state survival only when durable storage and proper unseal steps exist. Vault **dev mode** wipes data/tokens on restart; fixtures must be recreated in that case and never mistaken for "storage recovery".

### 7.2. Shamir vs. Auto-Unseal on Restart

- **Shamir:** restarted Vault nodes remain sealed until enough unseal key shares are entered; an operator unseals the **lab** per separate runbooks. Java workloads have no privilege or reason to submit shares.
- **Auto-unseal:** nodes depend on KMS/HSM/seal backends; if that backend fails, Vault stays sealed even though the process runs. Operators must fix the seal backend first.
- **HA:** losing an active node can trigger leader election/role transition; cluster availability may differ from individual node health. Test through the exact load balancer/service endpoint Java uses.
- **Root of trust:** Never try to fix a sealed Vault by running `vault operator init` on initialized storage. That does not recover data and risks corrupting state if misused.

### 7.3. Recovery Latency Is More Than HTTP Health

```mermaid
sequenceDiagram
    participant Ops as Operator/Test runner
    participant Vault as Vault
    participant Auth as Spring SessionManager
    participant Lease as SecretLeaseContainer
    participant App as DataSource / Service
    Ops->>Vault: Restore node/network
    Vault-->>Ops: sys/health active + unsealed
    Auth->>Vault: Renew token or re-login
    Vault-->>Auth: Valid token
    Lease->>Vault: Renew/recreate secrets
    Vault-->>Lease: Valid credential + lease
    Lease->>App: New credential event
    App->>App: Build and test new resource; cutover
    App-->>Ops: Business call succeeds
```

`Vault sys/health=200` **can arrive before** the `DataSource` has switched to new credentials. Base application readiness on **actual serving capability**, including a `RECOVERING` transition window.

## 8. Responsible Retry, Timeout, and Circuit Breaker Design

### 8.1. Retry Only Eligible Errors and Operations

Never assume "HTTP GET is always idempotent" in Vault: `GET database/creds/<role>` **issues a fresh dynamic credential on every read**; an earlier request may have created a database user whose response dropped on the wire.

| Operation | On Timeout / Unknown Outcome | Strategy |
| --- | --- | --- |
| `GET secret/data/app` (KV v2) | Read, issues no new credentials | Bounded retry allowed; check version after restore |
| `GET sys/health` | Health read | Bounded retry; classify standby/sealed |
| `GET database/creds/role` | May have created a new user and lease before response dropped | No rapid blind retries; reconcile leases/DB users, rate-limit, clean up via TTL |
| `GET database/static-creds/role` | Reads current password without creating new user | Bounded retry; then verify real password against DB |
| `POST transit/encrypt/key` | May have succeeded while ciphertext never reached client | Never assume next output is byte-identical; commit only received valid ciphertext and avoid double writes |
| `POST pki/issue/role` | May have issued a certificate | Track serials/issuance; never keep issuing on timeouts |
| `POST sys/wrapping/unwrap` | Wrapping token is single-use | Never blindly repeat; investigate and restart credential delivery |
| `POST auth/.../login` | May have issued token before response dropped | Rate-limit, protect credentials, clean up surplus sessions per policy |

**Rule:** retries for transient errors must pair with an **overall deadline** and side-effect handling, especially when request outcome is **uncertain**. Never endlessly retry 400/403/404 from misconfigurations; remember 404 can also mask missing permissions.

### 8.2. Budgeting Time

Suppose the application API request budget is only **2 seconds**, allocated as:

```text
Vault connect timeout:        200 ms
Vault read timeout:           500 ms
Retries:                      2 attempts total (1 initial + 1 retry)
Backoff (jitter):             100–300 ms
Remainder:                    validation/cache/consumer/business logic
```

This is a **design example**, not a default preset. If each attempt sets `readTimeout=5s` while the outer HTTP request times out at 2s, retrying 3–4 times is pointless and piles load onto Vault during recovery. Combine end-to-end deadlines, error classification, exponential backoff with jitter, and concurrency limits.

### 8.3. Circuit Breakers and Readiness

- **Circuit breaker OPEN:** halt Vault calls when the backend fails continuously, preventing every request from fueling a retry storm.
- **HALF_OPEN:** admit a tiny probe volume using the **exact workload identity**. Close only when the required real operation succeeds.
- **CLOSED:** resume normal traffic while still watching errors/latency post-restore.
- **Readiness:** transition to `NOT_READY` when mandatory capabilities cannot run safely (e.g., no valid DB credentials). If only a secondary Vault-dependent feature fails, report `DEGRADED` and fence that feature per design.
- **Liveness:** never kill the JVM repeatedly just because Vault is temporarily unreachable; restart loops worsen recovery.

Never leave a circuit breaker **permanently OPEN** with zero recovery probes after Vault returns; ensure half-open probing or controlled reset scheduling.

## 9. Token and Lease Recovery: The Most Critical Case in Spring Vault

Losing Vault for 30 seconds with 20 minutes left on the token TTL behaves completely differently from losing Vault for 10 minutes with only 2 minutes left. Tests must deliberately cover both cases.

### 9.1. Token Still Valid When Connectivity Returns

- `LifecycleAwareSessionManager` can keep using or renewing the same token depending on auth method and token policy.
- `VaultTemplate` can call KV/Transit immediately once HTTP connectivity returns, provided the token and ACLs remain valid.
- Dynamic secret leases may be near expiry; never infer `valid token => every credential is still valid`.
- Verify no requests/connections remain wedged, retry schedulers keep running, and secret consumers hold valid data.

### 9.2. Token Expired or Revoked During Disconnection

- Once Vault returns, `VaultTemplate` may receive 403 for the old token.
- With **workload auth methods** (Kubernetes Auth/AppRole, etc.), the session manager must re-login to obtain a fresh token if permissions and source credentials remain valid.
- `SessionLeaseContainer` and appropriate authentication listeners can restart lease management after re-login; verify against your exact Spring Vault version.
- Vault may revoke leases tied to the old token; re-issue dynamic credentials and swap JDBC pools or affected resources.
- Never just repeat requests with an expired token, and never fall back to a root token.

Example sequence to test:

```text
t0: login -> token A (TTL 45 s); dynamic DB lease A
t1: network blocked, token A cannot renew
t2: token A expires during network outage
t3: network restored, Vault reachable
t4: session manager logs in -> token B
t5: dynamic DB credential B issued; build/test pool B
t6: service executes SELECT successfully on pool B
```

Anchor **success at t6**, not merely at `token B` or `sys/health=200`. To avoid flaky tests, use sensible clocks and TTLs rather than 1–2 second TTLs vulnerable to CI CPU jitter.

### 9.3. Events to Monitor

| Signal / Event | Interpretation | Expected Reaction |
| --- | --- | --- |
| Authentication success after re-login | Fresh workload token issued | Verify policies, restart required secret lifecycles |
| Authentication/renewal error | Failed to acquire/extend token | Degrade readiness, retry per auth policy; never expose credentials |
| `SecretLeaseCreatedEvent` / `SecretLeaseRotatedEvent` | Fresh dynamic credential may be ready | Build, test candidate resource, and cut over |
| `AfterSecretLeaseRenewedEvent` | Existing lease renewed | Update deadline; username rotation not necessarily needed |
| `SecretLeaseExpiredEvent` | Old lease expired | Stop opening new connections with old credentials |
| `SecretLeaseErrorEvent` | Renewal/rotation failing | Alert, gate readiness, avoid synchronized retries |

Listener registration and `SecretLeaseContainer` startup order must align with framework lifecycle. When Spring Cloud Vault already manages leases, **never instantiate a second competing container** watching the same path and minting unexpected credentials.

## 10. Recovering Stateful Components: JDBC, PKI, and Transit

### 10.1. Dynamic Database Credentials and JDBC Pools

Suppose `order-api` obtained `database/creds/orders-readonly` and built a `HikariDataSource` with user A. During a Vault disconnect, lease A expires or its parent token is revoked. Vault coming back online **does not restore login permissions to pool A**.

Testing must follow this cycle:

```mermaid
flowchart TD
    A["Before outage: DB pool A logs in cleanly"] --> B["Vault/network outage"]
    B --> C["Token or lease A may expire"]
    C --> D["Vault returns; re-auth if needed"]
    D --> E["Fetch credential B, valid lease B"]
    E --> F["Build pool B and run SELECT 1"]
    F --> G{"Pool B succeeds?"}
    G -->|Yes| H["Atomically route new requests to B"]
    H --> I["Drain transactions on A; close/revoke A"]
    G -->|No| J["NOT_READY; bounded retry"]
    J --> E
```

**Mandatory test condition:** requests using a **new connection** must succeed with credential B; running one query on an already-open pre-outage connection does not prove the pool rotated. If in-flight requests still run on A, draining the old pool needs a grace period/transaction boundary rather than killing committing transactions mid-flight.

During recovery, do not continuously poll `database/creds/role`: each GET can spawn another DB user/lease. Use lease lifecycles/events, reconcile/revoke surplus users, and confirm connection counts and active leases stabilize after the test.

### 10.2. Static Database Credentials Rotated During an Outage

Static roles have a **fixed username** whose password Vault rotates on schedule. Test scenario:

1. `orders_app` uses password P1, pool A healthy.
2. Java→Vault network drops while Vault keeps running and rotates `orders_app` to P2.
3. Java opening new connections with P1 begins hitting authentication failures.
4. Network recovers; application re-reads `database/static-creds/orders-app`.
5. Seeing the changed password, build/refresh the pool and verify **new connections** log in cleanly using P2.
6. Verify every instance sharing that role switched to P2, not just the first test instance.

`ttl` in `static-creds` is time remaining until the next rotation—**not** a lease ID you can pass to `vault lease renew`. If rotation failed on Vault, never treat the scheduled rotation timestamp as proof P2 exists; always verify the actual credential and Vault response.

### 10.3. PKI and TLS Certificates Expiring While Vault Is Unreachable

If an mTLS workload's Vault PKI certificate expires during an outage, recovery may require **re-issuing the certificate and building a new `SSLContext`**. Simply re-reading the certificate or replacing PEM files on disk without refreshing the client's trust/key manager can leave the old TLS config active.

Tests should cover: intentionally use a short-lived test certificate; extend an outage past the refresh window; restore Vault; re-issue and validate cert/key/chain/SANs; build new TLS clients; verify handshakes; close old clients. Track `notAfter`, handshake failure rates, `certificate_days_to_expiry`, and permitted certificate usage.

Never weaken security via `trustAll`, `tls_disable`, skipping hostname verification, or continuing with expired certificates in real environments.

### 10.4. Transit Encryption Returning After an Outage

Transit key material stays inside Vault. While Vault is unreachable, `transit/encrypt`, `transit/decrypt`, and `transit/sign` fail; **never** fall back to storing sensitive data in plaintext or encrypting with hardcoded AES keys.

After recovery:

- Encrypt a test payload with a **properly scoped workload token**; ciphertext carries the Transit format prefix (`vault:vN:...`).
- Decrypt an older test ciphertext using a decrypt-authorized workload and verify original bytes match if that key version remains permitted.
- If operators rotated the key during the outage, the app needs no local key swap, though new ciphertexts use the new version.
- If policy raised `min_decryption_version`, older ciphertexts can fail decryption: that is a key-lifecycle/policy change, **not a network error**.
- When retrying an encrypt call after a timeout, never assume Vault returns the exact same ciphertext; persist only the ciphertext actually received and prevent duplicate business commits.

### 10.5. KV and Caching Right After Connectivity Returns

For KV v2, applications may keep a **verified snapshot** within freshness bounds during outages. Once Vault returns, compare `data.metadata.version`, schema, and policy conditions before publishing a new snapshot.

An in-flight request must see **one consistent snapshot**, avoiding mixing an API key from v2 with an endpoint/tenant policy from v1. If v2 fails to load, never overwrite v1 with `null`. If v1 was revoked leaving no valid value, fail cleanly in a controlled manner; never treat a syntactically valid cache as authorization to run forever.

## 11. Safe Recovery Across Multi-Instance Deployments

One instance passing tests does not mean the whole fleet recovered. Across many Java replicas, simultaneous re-logins, retries, and pool swaps can stampede Vault.

**Multi-pod scenarios to measure:**

| Scenario | Risk | Verification Target |
| --- | --- | --- |
| 30 pods lose connectivity to Vault together | Each pod holds failing sockets/threads; 30 breakers open | Request/thread counts stay bounded; cluster does not hang |
| All 30 pods reconnect simultaneously | Retry storm triggers rate limits / 429 | Backoff+jitter, capped concurrent refreshes, no login loops |
| Some pods have expired tokens, others still valid | Pods follow different recovery paths | Expired pods re-auth; valid pods proceed with scoped permissions |
| Dynamic DB role issues credentials per pod | DB user count spikes on retries | Each pod manages leases cleanly without continuous credential polling |
| Static DB password rotated during outage | Some pools retain stale passwords | All pods swap pools or transition to NOT_READY |
| PKI certificate rotation | Pods hold inconsistent trust chains | Fresh handshakes succeed across all instances post-cutover |
| One Vault node standby, another active | Bad LB health checks route traffic to unready nodes | Test through the real application endpoint and load balancer |

For high-availability workloads, apps may keep serving **partial** functionality during brief Vault outages (e.g., permitted cached data), provided each capability keeps strict security boundaries and freshness limits. Never write Transit-protected data unencrypted or execute DB queries using credentials confirmed revoked.

## 12. Readiness, Metrics, and Recovery Evidence

### 12.1. Avoid Single-Layer Health Checks

Observe at least three distinct layers:

- **Vault infrastructure:** process/cluster, storage, seal, HA state via `/sys/health` and `/sys/seal-status`.
- **Vault workload access:** whether the active session token can access an authorized endpoint; policy 403 differs from unreachable Vault.
- **Consumer readiness:** whether `DataSource`, PKI/TLS clients, API key providers, or job processors actually hold fresh valid data.

A read-only synthetic check should use a **minimal-privilege test workload identity** on a safe lab path. Never read production secrets merely as a health check, and never put `database/creds/role` into a liveness probe since every call can create a new credential.

Example application health state classification:

```text
UP:
  Can serve all mandatory features with valid credentials.

DEGRADED:
  A non-essential feature is temporarily failing while core features stay safe.

NOT_READY:
  Missing valid credentials or unable to execute core tasks safely.

RECOVERING:
  Vault is reachable, currently re-logging in, re-issuing/renewing leases, or cutting over pools.
```

`NOT_READY` belongs to **readiness**; liveness should still pass while the JVM runs and can self-heal. Prevent orchestrators from continuously killing pods over brief Vault disconnects, because restart loops wipe useful state and amplify retry load.

### 12.2. Suggested Metrics

| Metric / Observation | Meaning | Example Threshold to Tune |
| --- | --- | --- |
| `vault_request_errors_total{kind,status_class}` | Classifies timeout, 403, 5xx, 429 | Alert if rising continuously post-restore |
| `vault_request_duration_seconds` | p50/p95/p99 latency | Compare to baseline |
| `vault_recovery_seconds` | Time from restore to successful business call | Set per-system SLO |
| `vault_auth_relogin_total` | Post-incident re-auth count | Detect login storms |
| `secret_lease_remaining_seconds` | Remaining TTL on active dynamic leases | Warn before max TTL |
| `database_pool_cutover_seconds` | Duration to swap connection pools | Align with transaction grace period |
| `database_new_connection_errors_total` | New DB login failures after rotation | Must return to baseline |
| `tls_handshake_failures_total` | Certificate/trust errors after restore | Must not persist after reissue |
| `retries_exhausted_total` | Retry budget exhaustions | Track quality degradation |
| `readiness_state` | UP / DEGRADED / NOT_READY / RECOVERING | Update after real transaction |

Never place passwords, raw Vault tokens, full `lease_id`s, private keys, secret paths with PII, or plaintext in logs, metric labels, or traces. When logging exceptions, redact payloads and stick to non-sensitive correlation IDs and classified error codes/statuses.

## 13. Integration Test Matrix to Execute

Run each row independently against lab fixtures, automated with Testcontainers, Awaitility, and controllable proxies. Assert PASS programmatically with **assertions**, never merely eyeballing logs.

| ID | Fault Injection | Behavior During Outage | Post-Recovery Pass Condition |
| --- | --- | --- | --- |
| **T01** | Block TCP to Vault 10–15s while token stays valid | Times out within deadline, fails closed | KV read returns marker in same process without JVM restart |
| **T02** | Inject latency beyond read timeout | Timeouts/backoff active, concurrency stable | After toxic removed, p95 and errors drop, circuit breaker CLOSED |
| **T03** | Lab Vault temporarily stops serving, then returns | Scoped HTTP 503/transport error | `sys/health` healthy + workload transaction succeeds |
| **T04** | Shamir lab Vault restarts and stays sealed | Workload cannot use Vault | Operator unseals; workload recovers without re-initializing |
| **T05** | Token TTL expires during disconnection | Auth/lease calls fail cleanly | Re-logins with right auth role; KV/DB transaction succeeds |
| **T06** | Revoke workload token then restore network | Old token gets 403 | Valid auth creds acquire fresh token; root never used |
| **T07** | Dynamic DB lease expires | New connections with A fail | Credential B + pool B established, new query succeeds, pool A drained |
| **T08** | Static DB password rotates while network blocked | Some clients hold stale password | After restore all pools refresh; new DB logins succeed |
| **T09** | PKI certificate expires during outage | Old TLS sessions may be rejected | Re-issued cert, fresh SSL context, handshakes succeed |
| **T10** | Vault returns 403 due to policy even when health=200 | No infinite retries | Clear authz error; never falls back to root/broader creds |
| **T11** | KV path returns missing field/version | Broken snapshot not published | After fixture fix, valid snapshot adopted atomically |
| **T12** | Timeout after `GET database/creds/role` | Unknown whether credential issued | Bounded calls, reconciled leases/DB users, no mass credential leak |
| **T13** | Multiple pods reconnect simultaneously | Backoff and rate limits engage | No retry storm; every pod eventually serves cleanly |
| **T14** | Transit key rotates during outage | Encrypt/decrypt temporarily fail | Uses new key version per policy; old ciphertext decrypts if allowed |
| **T15** | Vault returns while DB backend stays down | Vault healthy, credential use still fails | Readiness stays NOT_READY for DB features until DB recovers |

**Asymmetric network fault tests** are also valuable: the client sends a request yet loses the response, leaving side-effecting operations **indeterminate**. For Transit/PKI POSTs, token creation, or dynamic credential GETs, design deduplication/reconciliation before enabling retries.

### 13.1. Standard Assertion Formula

For each test:

```text
GIVEN:
  Workload identity, secret fixture, and consumer all PASS at baseline.

WHEN:
  Inject one clearly defined fault for a bounded duration.

THEN DURING OUTAGE:
  Requests finish within deadline; errors match expected category;
  zero secrets leaked; no privilege escalation or plaintext writes.

WHEN RESTORED:
  Remove fault; wait for valid Vault health;
  complete re-auth/lease refresh/resource cutover as needed.

THEN AFTER RECOVERY:
  Vault call with workload token PASSES;
  real business transaction PASSES;
  metrics/readiness return to expected state;
  zero credential/connection/thread leaks.
```

Use `await().atMost(...).untilAsserted(...)` instead of fixed `Thread.sleep(...)` because recovery time varies with CI load. Still, `await()` only polls conditions; underlying HTTP calls must enforce **connect/read timeouts** and retry caps so they never hang forever.

## 14. Repeatable Hands-On Runbook

**Goal:** prove a Java service automatically recovers `VaultTemplate.read("secret/data/recovery-lab")` after a 15-second network cut while the token stays valid.

1. Start dev/test Vault container, KV v2 fixture, dedicated workload token, and Spring Vault endpoint routed through Toxiproxy.
2. Run baseline `VaultTemplate.read`, verify `data.data.marker=ready`, record timestamp and latency.
3. Enable fault: `proxy.disable()` or a timeout toxic. Send new requests; verify failures stay within budget.
4. Sustain outage long enough to exercise circuit breaker/readiness without exceeding token TTL in this test.
5. Remove fault inside cleanup (`finally`); record restore timestamp.
6. Run Awaitility polling on the **same client/workload process**, awaiting a valid `VaultTemplate.read`.
7. Verify post-restore stability: subsequent requests keep succeeding, retry rates normalize, error metrics stop climbing.
8. Run the **token expires during outage** variant requiring re-authentication and lease handling.
9. Run the **Vault process temporarily down** variant and, in a durable-storage lab, the **Vault restart/unseal** variant.
10. Clean up test containers, proxy, and test tokens/credentials; keep only redacted evidence.

**Results to record in the test report**, for example:

```text
Test ID: T01 network-return
Failure injected: proxy disabled 15s
Vault process during fault: running
Workload token at restore: valid
Baseline transaction: PASS
During outage: transport error within configured timeout
Restore time: t3
First successful business transaction: t5
Recovery latency: t5 - t3 (measured, compare to configured SLO)
Post-recovery 20 transactions: PASS
Leaked secret/token in logs: NO
Resource leaks: NONE OBSERVED (by test metrics)
Result: PASS / FAIL against explicit thresholds
```

Never record `Recovery latency=0` merely because the network came back or health returned 200. Measure up to **a successful business transaction**.

## 15. Pitfalls That Make Tests Pass While Production Still Fails

1. **Waiting only for Vault health 200:** Vault is active while Java's token, lease, or pool remains broken.
2. **Using root tokens in every integration test:** skips the exact failure modes of workload auth and policies.
3. **Putting `GET database/creds` inside health probes:** accidentally mints new DB users/leases on every check.
4. **Testing only already-open DB connections:** misses whether new connections can log in with the new password.
5. **Restarting dev Vault expecting data survival:** dev mode lacks persistent storage.
6. **Conflating standby health `429` with rate-limit `429`:** two completely different contexts.
7. **Retrying every exception:** 400/403 permission errors are not cured by retries; unknown outcomes double side effects.
8. **Failing open when Vault is down:** saving plaintext, bypassing mTLS, or falling back to hardcoded passwords breaks security guarantees.
9. **Testing only one pod:** misses retry storms, login storms, and DB user explosions when fleets recover together.
10. **Omitting fault cleanup in `finally`:** pollutes later tests and muddies root causes.
11. **Leaving HTTP timeouts unbounded:** requests hang despite `await().atMost(...)` deadlines.
12. **Assuming re-login is enough:** a new token does not revive expired DB credentials or refresh JDBC pools.
13. **Ignoring errors during credential cutover:** even when a candidate pool connects, in-flight transactions on the old pool must drain cleanly.

## 16. Recovery Acceptance Checklist

- [ ] Lab Vault, proxy, and downstream DB/PKI are isolated from production and use dummy data.
- [ ] Baseline includes a successful transaction using the **exact workload token** and real consumer.
- [ ] Tested TCP connection refused/reset, timeouts, and latency—not just one outage type.
- [ ] Tested Vault down/restart in a lab with appropriate storage; distinguished sealed, standby, and active.
- [ ] Enforced connect/read timeouts, overall deadlines, backoff+jitter, circuit breakers, and idempotency-aware retries.
- [ ] Configured session manager actually handles token renew/re-auth; tested expired tokens during outage.
- [ ] Dynamic secret leases support renew/rotate, DB pool cutover, and new-connection verification.
- [ ] Static DB passwords re-read after rotation; all instances switch credentials consistently.
- [ ] Fresh PKI certificates validated and adopted by new SSL contexts/clients.
- [ ] Transit never falls back to plaintext and avoids duplicate writes on indeterminate outcomes.
- [ ] KV publishes only valid/consistent snapshots; caches enforce freshness limits and revocation rules.
- [ ] Readiness returns UP only once mandatory business functionality works.
- [ ] Measured recovery latency, error rates, retry rates, and resource leaks.
- [ ] Logs/metrics/traces contain zero secrets, tokens, passwords, keys, or plaintext.
- [ ] Faults clean up safely; integration tests assert explicitly instead of relying on blind `sleep` calls.

## 17. References

- [HashiCorp Vault — HTTP API error codes](https://developer.hashicorp.com/vault/api-docs)
- [HashiCorp Vault — System health API](https://developer.hashicorp.com/vault/api-docs/system/health)
- [HashiCorp Vault — Seal/unseal concepts](https://developer.hashicorp.com/vault/docs/concepts/seal)
- [HashiCorp Vault — Token lifecycle](https://developer.hashicorp.com/vault/docs/concepts/tokens)
- [HashiCorp Vault — Lease lifecycle](https://developer.hashicorp.com/vault/docs/concepts/lease)
- [HashiCorp Vault — Database Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/databases)
- [HashiCorp Vault — KV secrets engine](https://developer.hashicorp.com/vault/docs/secrets/kv)
- [Spring Vault — Authentication and Token Lifecycle](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — Credentials Rotation and SecretLeaseContainer](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
- [Spring Vault — VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Testcontainers Java — Vault Module](https://java.testcontainers.org/modules/vault/)
- [Testcontainers Java — Toxiproxy Module](https://java.testcontainers.org/modules/toxiproxy/)
