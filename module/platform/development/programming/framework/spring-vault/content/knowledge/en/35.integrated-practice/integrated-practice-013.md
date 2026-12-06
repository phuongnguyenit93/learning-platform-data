# Reproducing Disconnection, Token Expiration, and Recovery in Spring Vault

> **Chapter:** Integrated Practice  
> **Lesson:** Reproducing disconnection, token expiration, and recovery  
> **Technologies:** HashiCorp Vault, Spring Vault `VaultTemplate`, AppRole/workload authentication, token/lease lifecycle, KV v2, Toxiproxy, Testcontainers, JUnit 5, and Awaitility.

This integrated practice ties together the **SPRING_VAULT** module: a Java application accesses Vault using a workload identity and constrained policies, reads KV secrets, and handles timeouts, token expiration, secret leases, Transit/PKI, and outage recovery. The focus goes beyond getting Vault to respond again—it proves **the application genuinely resumes serving with the right permissions and valid data** once connectivity returns.

**Safety scope:** use only an **isolated lab/dev/test Vault** and dummy data; never cut networks, revoke tokens, seal Vault, or rotate passwords on production systems. Never commit root tokens, AppRole SecretIDs, DB credentials, or plaintext into docs, repositories, or CI logs.

## 1. Goals and Acceptance Criteria

Upon completion, you must prove:

1. **Baseline:** The Java application uses **AppRole** to obtain a short-lived service token and reads `lab-kv/data/recovery/marker` via `VaultTemplate`; zero root tokens in the workload.
2. **Network outage:** Toxiproxy blocks **application → Vault** traffic while Vault stays running, counting down token TTLs and managing leases.
3. **Token expiration:** Outage duration exceeds the old token's hard maximum lifetime; the app cannot renew during the outage.
4. **Recovery:** Once connectivity returns, the session manager acquires a **new token via AppRole** if RoleID/SecretID remain valid, and then reads KV successfully.
5. **Real application health:** A business operation and readiness state return to normal; never declare success solely from HTTP `/sys/health`.
6. **Incident classification:** Distinguish transport errors, timeouts, sealed/503 Vault, token/policy 403s, expired SecretIDs, and expired dynamic secret leases.
7. **Safety:** Never bypass Vault with root tokens, hardcoded credentials, or plaintext caching; avoid infinite retries or runaway token/credential creation.
8. **Measurement:** Record timestamps, PASS/FAIL assertions, redacted evidence, and fault cleanup in `finally`.

**Target outcome:** *The exact same Java process* resumes reading KV and executing business work after the network is restored, even though its previous token expired. If the chosen library/session strategy fails to recover automatically, tests must catch it and the team must fix configuration or re-authentication before declaring PASS.

## 2. Context, Architecture, and Event Sequence

Assume `order-worker` reads a marker in KV v2 to decide whether it may process jobs. Its token is issued via AppRole `order-recovery-role` with a short TTL, and all requests to Vault traverse Toxiproxy.

```mermaid
flowchart LR
    T["JUnit 5 / Lab Operator"] --> P["Toxiproxy Control API"]
    A["Spring Boot order-worker<br/>VaultTemplate + SessionManager"] --> P2["Toxiproxy data port"]
    P2 --> V["Test Vault instance<br/>AppRole + lab-kv/"]
    V --> KV["lab-kv/data/recovery/marker"]
    V --> TK["Service token TTL / revocation"]
    T --> M["Assertions + timing + metrics"]
    A --> M
```

**Two paths to keep strictly separate:**

- **Admin/provisioning path:** the test operator communicates directly with the lab Vault to create the KV mount, policy, AppRole, and RoleID/SecretID. This channel bypasses the proxy during the outage test so we can still observe the running Vault.
- **Workload path:** every Java request for **AppRole login, token renewal, and KV reads** must traverse Toxiproxy. If login goes direct while KV reads go through the proxy, token recovery testing no longer models a real workload outage.

Target timeline:

```text
t0  AppRole login succeeds -> token A, KV read PASS
t1  Test blocks proxy upstream/downstream
t2  VaultTemplate begins timing out; readiness degrades
t3  Token A expires in Vault while proxy remains blocked
t4  Test restores proxy; Vault remains initialized and unsealed
t5  Session manager re-logs in -> token B, exact policy
t6  VaultTemplate reads marker and real business check PASSES
t7  Readiness returns to UP; metrics/retries stabilize
```

```mermaid
sequenceDiagram
    participant Test as Test runner
    participant App as Spring Vault workload
    participant Proxy as Toxiproxy
    participant Vault as Lab Vault
    App->>Proxy: POST auth/approle/login
    Proxy->>Vault: Forward
    Vault-->>App: Token A, short TTL
    App->>Proxy: GET lab-kv/data/recovery/marker
    Vault-->>App: marker=ready
    Test->>Proxy: CUT network
    App-xProxy: KV read / token renew
    Note over Vault: Token A expires and becomes invalid
    Test->>Proxy: RESTORE network
    App->>Proxy: POST auth/approle/login
    Proxy->>Vault: Forward
    Vault-->>App: Token B
    App->>Proxy: GET lab-kv/data/recovery/marker
    Vault-->>App: marker=ready
    App-->>Test: Business PASS, readiness UP
```

Do not rely purely on imprecise scheduler timing to assume token expiration: verify via redacted lookup/status or test audit logs. Even a **renewable** token hits `max_ttl` and cannot renew further; an active token at outage start does not guarantee validity after restore.

## 3. Distinguishing Three Clocks to Test

| Clock | Belongs to | What expiration means | How recovery works |
| --- | --- | --- | --- |
| **Vault auth token TTL** | Token `VaultTemplate` uses to call Vault | Vault rejects requests using expired/revoked tokens | `LifecycleAwareSessionManager` renews if eligible; otherwise **re-logs in via AppRole/workload identity** |
| **AppRole SecretID TTL / uses** | Source credential for AppRole | Cannot use that SecretID to mint new tokens once expired/exhausted | Issue/deliver a fresh SecretID via secure bootstrap flow |
| **Dynamic secret lease TTL** | Credentials issued by Database/Cloud/PKI engines | Credential can be revoked or rotated; DB user may be dropped/disabled | Renew or request a new credential per engine; swap active consumers |

This explains three very different post-restore outcomes:

- Token A **still valid** → Java can keep using A or renew it without necessarily logging in again.
- Token A **expired**, but AppRole SecretID **still valid** → Java can log in again to acquire token B.
- Token A **expired** and AppRole SecretID **also expired/exhausted** → Java **cannot self-recover** merely from network restoration; a fresh auth source must be provisioned.

**Crucial limitation:** configuring `TokenAuthentication` with a static token means expiration is **not** resolved by the same `SessionManager` flow as AppRole. Static tokens have no mechanism to mint new tokens. This lab requires an auth method supporting re-authentication with valid source credentials.

## 4. Layers to Measure During Recovery

| Layer | Indicator | What is still unproven? |
| --- | --- | --- |
| L1 — Vault process/network | TCP reconnects, `/v1/sys/health` reports healthy | Whether the workload token is still valid |
| L2 — Authentication | AppRole login/renew succeeds, new token holds right policies | Whether KV mount/path and ACLs work |
| L3 — Secret API | `VaultTemplate.read("lab-kv/data/recovery/marker")` gets `marker=ready` | Whether JDBC pools/TLS clients use fresh credentials |
| L4 — Business consumer | Test job executes cleanly with valid data | Whether all cluster instances recovered |
| L5 — Stability | Error/retry rates return to baseline; no thread/lease/token leaks | Recovery considered complete per SLO |

In HA Vault, `/sys/health` defaults to `200` (active), `429` (standby), `501` (uninitialized), `503` (sealed), plus DR/performance standby variants; exact codes depend on query params and proxies. In our single-node dev Vault lab, expect `initialized=true`, `sealed=false` before and after the outage, since the fault lives in Toxiproxy rather than Vault.

Before picking retries, remember `GET database/creds/<role>` can mint a new credential **on every call**. It is not a pure read-only health probe, and a timeout after the server creates a user leaves the client unaware of the side effect. Simple smoke probes should use a **read-only KV test path**.

## 5. Prerequisites and Lab Boundaries

**Required:** Java 17+; compatible Spring Boot + Spring Vault/Spring Cloud Vault versions; JUnit 5; Testcontainers Vault + Toxiproxy; a supported Docker/Podman runtime; an isolated dev or staging Vault instance; and test timing/assertion tooling.

**Scope distinctions:**

| Environment | Good for | Not valid for concluding |
| --- | --- | --- |
| Vault **dev container** (non-persistent storage) | Network outages while Vault stays up; token TTL expiration | That Vault restarts preserve data and tokens |
| Lab Vault with **Raft/persistent storage** | Restarts, seal/unseal, HA, and data recovery | That production auto-recovers identically under different config |
| Vault Enterprise staging | Real namespaces, replication, and policies | That Community dev containers support full Enterprise namespaces |
| Dedicated Database/PKI tests | Lease rotation, SSL certificates, pool cutovers | That testing KV alone covers every secrets engine |

**Important:** never use `vault server -dev` to practice init/unseal, because dev mode starts pre-initialized and unsealed. This lab **does not seal Vault**: it only blocks app-side traffic while Vault continues running and expiring TTLs. To test sealing or restarts, build a separate scenario with dedicated operator steps.

## 6. Provisioning the Lab Vault: KV v2, Policy, and Short-TTL AppRole

Assume the **lab operator's** `VAULT_ADDR` points directly at the dev Vault instance. Commands here use a **test-only** admin token and contain no real SecretIDs. Never print returned values to CI stdout or public shell history.

### 6.1. Create an Isolated KV Fixture

```bash
# LAB Operator: dedicated mount, independent of default secret/.
vault secrets enable -path=lab-kv -version=2 kv

# Purely synthetic values for read testing.
vault kv put -mount=lab-kv recovery/marker marker=ready stage=baseline

# Read back via admin CLI to prove the fixture exists.
vault kv get -mount=lab-kv recovery/marker
```

Path mapping:

```text
CLI:            vault kv get -mount=lab-kv recovery/marker
HTTP:           GET /v1/lab-kv/data/recovery/marker
VaultTemplate:  read("lab-kv/data/recovery/marker")
KV v2 response: response.data.data.marker = "ready"
```

Do not use `lab-kv/data` as the mount, and never pass `recovery/marker` to raw `VaultTemplate.read()` without the `lab-kv/data/` prefix.

### 6.2. Single-Path Read-Only Policy

Lab file `order-recovery-read.hcl`:

```hcl
path "lab-kv/data/recovery/marker" {
  capabilities = ["read"]
}
```

Apply policy as operator:

```bash
vault policy write order-recovery-read order-recovery-read.hcl
```

This policy grants **no** rights to modify secrets, inspect auth roles, mint tokens, operate Transit/PKI/Database, or seal Vault. When testing, use the AppRole-issued token to confirm `read` succeeds and `write` is denied. Never use a root token for permission assertions.

### 6.3. AppRole Issuing Service Tokens with a Hard Maximum TTL

```bash
# LAB Operator: enable AppRole auth only if mount does not exist yet.
vault auth enable approle

# Service token with 30s default TTL and 60s hard cap
# so an outage >60s reliably passes expiration.
vault write auth/approle/role/order-recovery-role \
  token_type=service \
  token_policies=order-recovery-read \
  token_ttl=30s \
  token_max_ttl=60s \
  token_explicit_max_ttl=60s \
  secret_id_ttl=30m \
  secret_id_num_uses=0
```

**Two intentional test settings:** `token_explicit_max_ttl=60s` imposes a hard lifetime cap on issued tokens; `secret_id_num_uses=0` permits repeated logins during the lab. These are **not** production defaults, where SecretIDs should have short TTLs, limited uses, and secure delivery or response wrapping.

Fetch both source credentials as test operator:

```bash
vault read auth/approle/role/order-recovery-role/role-id
vault write -f auth/approle/role/order-recovery-role/secret-id
```

The second command outputs a **sensitive SecretID**. Keep the result inside the test harness's in-memory secret injection mechanism—never in logs, commits, or screenshots. If the SecretID expires or runs out of uses mid-outage, the recovery test must **FAIL** and trigger a SecretID re-issuance workflow rather than widening ACLs or switching to a root token.

**Condition for isolating failures:** at outage start, confirm token A was freshly issued and valid. Keep the outage longer than the **60s hard TTL**, plus a margin for CI scheduler jitter; this is deliberate lab tuning, never a production TTL recommendation.
## 7. Configuring Spring Vault: Workload Login Through the Proxy

Create a test Spring Boot app or reuse a Java test app with `VaultTemplate`. Configure AppRole authentication through **one single proxy URI**:

```yaml
spring:
  config:
    import: "optional:vault://"
  cloud:
    vault:
      uri: ${LAB_VAULT_URI}
      authentication: APPROLE
      app-role:
        app-role-path: approle
        role-id: ${LAB_VAULT_ROLE_ID}
        secret-id: ${LAB_VAULT_SECRET_ID}
      kv:
        enabled: false
```

In this lab, `spring.cloud.vault.kv.enabled=false` only **disables automatic KV loading into Spring property sources** so measurements focus on explicit `VaultTemplate.read(...)` calls. It **does not disable** using `VaultTemplate` directly to read `lab-kv/data/recovery/marker`.

- `LAB_VAULT_URI`: URL of **Toxiproxy's data port**, never the direct Vault container URL.
- `LAB_VAULT_ROLE_ID` and `LAB_VAULT_SECRET_ID`: AppRole values injected by the test harness; never write real literals into YAML.
- `optional:vault://` is a lab ConfigData choice. Production should evaluate fail-fast requirements for mandatory secrets rather than hiding startup failures behind `optional`.
- `app-role-path=approle` is the **auth** mount, not the `lab-kv/` KV mount.
- If using pure Spring Vault without Spring Cloud Vault, configure `AppRoleAuthentication` and `LifecycleAwareSessionManager` via `AbstractVaultConfiguration` matching your version; **never substitute static `TokenAuthentication`** when testing re-login.

### 7.1. Business Code Proving the Secret Is Actually Read

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public final class RecoveryMarkerService {

    private static final String PATH =
            "lab-kv/data/recovery/marker";

    private final VaultOperations vault;

    public RecoveryMarkerService(VaultOperations vault) {
        this.vault = vault;
    }

    public String currentMarker() {
        VaultResponse response = vault.read(PATH);

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Vault marker unavailable");
        }
        Object inner = response.getData().get("data");
        if (!(inner instanceof Map<?, ?> fields)) {
            throw new IllegalStateException("Unexpected KV v2 envelope");
        }
        Object marker = fields.get("marker");
        if (!(marker instanceof String value) || value.isBlank()) {
            throw new IllegalStateException("Vault marker invalid");
        }
        return value;
    }

    public boolean canProcessOrder() {
        // Simple business check; never use a root token.
        return "ready".equals(currentMarker());
    }
}
```

`VaultOperations` is the interface implemented by `VaultTemplate`. With proper Spring Boot Vault wiring, the service shares the session/token lifecycle managed by Spring Vault. If a project also defines a separate `VaultTemplate` with a hardcoded token, fix the test architecture to ensure **the injected bean uses AppRole**, not a side client.

**Test condition:** call `currentMarker()` during baseline to confirm `"ready"`, and call it again **on the same bean in the same process** post-outage. Never spin up a fresh `VaultTemplate` with a root token just to pass recovery assertions.

### 7.2. Setting Request Timeouts so Network Faults Never Hang Tests

Example configuring Spring's HTTP request factory in a standalone test client:

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;

SimpleClientHttpRequestFactory factory =
        new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(500);
factory.setReadTimeout(1_500);
```

When building the client manually, pass `ClientHttpRequestFactory` **and `SessionManager`** to `VaultTemplate` so identical timeouts govern both API calls and authentication. With Spring Cloud Vault, configure timeouts via properties and HTTP client factories **supported by your exact version**. Verify via real fault injection that **login, renew, and KV reads** never block indefinitely.

Never replace session management with `SimpleSessionManager` just to apply timeouts: `SimpleSessionManager` does not renew or re-login tokens. For re-login in this exercise, use `LifecycleAwareSessionManager` or compatible auto-configured session management.

## 8. Wiring Vault to Toxiproxy and Controlling Faults

Toxiproxy is a **TCP proxy**, letting us sever traffic without stopping Vault. In Testcontainers for Java, place the Vault container and Toxiproxy container on the **same Docker network**, proxying port `8666` to `vault:8200`.

### 8.1. Testcontainers Fixture Skeleton

```java
import java.net.URI;

import eu.rekawek.toxiproxy.ToxiproxyClient;
import eu.rekawek.toxiproxy.model.Proxy;
import org.testcontainers.containers.Network;
import org.testcontainers.containers.ToxiproxyContainer;
import org.testcontainers.vault.VaultContainer;

// Fixture snippet for JUnit 5 integration test setup.
// Pin image/dependency versions per your tested BOM.
Network network = Network.newNetwork();

VaultContainer<?> vault = new VaultContainer<>(
        "hashicorp/vault:1.18")
        .withVaultToken("root-token-only-inside-lab")
        .withNetwork(network)
        .withNetworkAliases("vault");

ToxiproxyContainer toxiproxy = new ToxiproxyContainer(
        "ghcr.io/shopify/toxiproxy:2.5.0")
        .withNetwork(network);

vault.start();
toxiproxy.start();

ToxiproxyClient control = new ToxiproxyClient(
        toxiproxy.getHost(),
        toxiproxy.getControlPort());

Proxy dataProxy = control.createProxy(
        "vault-workload",
        "0.0.0.0:8666",
        "vault:8200");

URI workloadUri = URI.create(
        "http://" + toxiproxy.getHost()
                + ":" + toxiproxy.getMappedPort(8666)
);

// Inject workloadUri into LAB_VAULT_URI before the Spring Context
// initializes; every workload request must flow through this URI.
```

This is a **setup skeleton** to integrate into a JUnit fixture, not a standalone runnable class. In a real project, declare dependencies, provision the AppRole, capture RoleID/SecretID in memory-only test state, wire `@DynamicPropertySource` or an initializer **before** Spring constructs Vault beans, and stop containers/networks on teardown. Align APIs and image tags with your BOM—never treat example tags as recommended production versions.

**Important networking note:** JUnit running on the **host** uses `toxiproxy.getHost()` and `getMappedPort(8666)`. If the Java app also runs inside a container on the same Docker network, it must target **the proxy's Docker network hostname and internal port `8666`**, not the host-mapped port.

### 8.2. Cutting and Restoring Connections with Toxiproxy

Using the Toxiproxy Java client, add a zero-bandwidth toxic in both directions:

```java
import eu.rekawek.toxiproxy.model.ToxicDirection;

// Assuming Proxy dataProxy from the fixture:
dataProxy.toxics().bandwidth(
        "cut-downstream", ToxicDirection.DOWNSTREAM, 0);
dataProxy.toxics().bandwidth(
        "cut-upstream", ToxicDirection.UPSTREAM, 0);

try {
    // Run the test's out-of-service assertions here.
    // Vault keeps running, while the app cannot reach it through the proxy.
} finally {
    // Never leak active faults into subsequent tests.
    dataProxy.toxics().get("cut-downstream").remove();
    dataProxy.toxics().get("cut-upstream").remove();
}
```

**Why both directions?** In partial TCP drops, requests may reach the server while responses are dropped, or vice versa. Blocking both directions creates a clean network outage test, though it still models **uncertainty over whether the server processed an in-flight call**. Therefore, stick to read-only KV GETs for smoke probes; never retry `GET database/creds/...`, `POST pki/issue/...`, or `sys/wrapping/unwrap` unboundedly.

To test **connection refused** or **RST**, disable the proxy or close sockets cleanly instead of zero-bandwidth toxics; those errors differ from blackhole timeouts. Also test latency+jitter, as slow networks trigger timeouts even when TCP connects.

### 8.3. Provisioning Without Interfering with Fault Tests

Create mounts, policies, and AppRoles over the **direct operator path** before starting the Spring Boot test context. The test harness should not recreate roles on every readiness poll.

You can use `VaultContainer.withInitCommand(...)` to enable the KV mount and seed lab data, e.g.:

```java
VaultContainer<?> vault = new VaultContainer<>(
        "hashicorp/vault:1.18")
        .withVaultToken("lab-only-root")
        .withInitCommand(
                "secrets enable -path=lab-kv -version=2 kv",
                "kv put -mount=lab-kv recovery/marker marker=ready");
```

Once the container starts, use an operator client (not the workload client) to configure auth/policies and fetch **RoleID + SecretID** in memory. Never print SecretIDs or tokens into JUnit logs. Only then initialize the Spring context with injected env/properties.

**Note:** Docker/Testcontainers must place containers on the same network with valid aliases. `withInitCommand` is a `VaultContainer` helper, not a production Vault bootstrapping or Shamir init/unseal mechanism.

## 9. Reproducing **Outage While Token Remains Valid** (Control Case)

**Purpose:** verify the HTTP client layer reconnects cleanly without needing re-authentication yet. Run this case **separately** so transport bugs are not confused with token bugs.

| Step | Action | Assertion |
| --- | --- | --- |
| A1 | AppRole login, verify `currentMarker()=="ready"` | PASS; issued token still has plenty of TTL |
| A2 | Block proxy for 5–10s (shorter than token TTL) | `VaultTemplate` cannot read fresh KV values |
| A3 | Call `currentMarker()` during outage | Exception/timeout within deadline; never returns fake `"ready"` |
| A4 | Re-open proxy in `finally` | Fault cleanly removed |
| A5 | Read again in the **same Java process** | Returns `"ready"` within SLO |
| A6 | Run 10–20 consecutive reads post-recovery | Zero lingering errors or connection/thread leaks |

In Case A, **token B does not need to differ from A**: token A remains valid and reusable. This proves transport reconnection and active read permissions. It serves as the baseline control so that if the token-expiry case fails, we know **authentication lifecycle**—not socket reconnection—is the culprit.

**Never enable infinite retries in business code:** give every operation per-call timeouts and an overall deadline. Any cached KV fallback is acceptable only if policy permits stale reads during outages; it never replaces proving real `VaultTemplate.read` recovery.

## 10. Reproducing **Outage Longer Than Token TTL** (Primary Case)

### 10.1. Setup and Preconditions

1. Use service token **A** minted via AppRole in step 6.3. At t0, `VaultTemplate.read` succeeds.
2. Initial token TTL ~30s, explicit max TTL ~60s. Token may renew partway, yet **cannot exceed hard max TTL**.
3. The login SecretID must stay valid **longer than the test** with remaining uses. This is deliberate test scaffolding; never deploy `secret_id_num_uses=0` to production.
4. Block **all auth + data traffic** to Vault via the proxy so the session manager can neither renew nor re-login.
5. Hold the outage **longer than 60s plus a safety margin** (e.g., 75–90s in lab) so token A is guaranteed unusable based on observed TTL.
6. Remove the fault and retry until a **real business operation** succeeds or the recovery deadline expires.

### 10.2. Waiting for Token Expiration Without Flaky Tests

Never simply `Thread.sleep(61_000)` and assume token A expired:

- Vault may have issued a shorter/different TTL due to mount/system policies.
- JVM scheduling, CI load, and renewal timers shift relative timing.
- If initial login finished later than t0, the cut window is miscalculated.
- In Vault Enterprise/HA, token routing and state carry additional nuances.

**Reliable verification:** before the fault, inspect token TTL metadata or login events via a **safe test observability channel** without printing raw tokens. Hold the outage past token A's explicit max TTL **measured from when token A was issued**, not from an arbitrary request timestamp. After recovery, inspect **redacted** audit/accessor records to confirm a fresh login occurred rather than trusting KV read success alone.

### 10.3. Expected Outcomes and Failure Signals

| Milestone | Expected behavior | When does the test FAIL? |
| --- | --- | --- |
| Before outage | AppRole login + KV read succeed | Wrong mount, root token, traffic bypassed proxy |
| During outage | Transport/timeout errors within deadline; monitored login/renew failures | Hung threads, retry storms, plaintext fallbacks |
| Token A passes hard TTL | Vault no longer accepts A | A still accepted or test pretends it expired |
| After restore | Session manager re-logs in using valid AppRole | Keeps reusing expired A; endless 403 loop |
| Fresh KV read | Returns `marker=ready` using `read`-authorized token B | Checks only Vault health, skips target path |
| Business check | `canProcessOrder()==true` and readiness `UP` | New token works, yet downstream consumers remain broken |
| Post-stabilization | Retry/login storms subside; resources freed | Resource leaks or re-authenticating on every HTTP request |

**Actual Spring Vault behavior depends on your version and session configuration.** `LifecycleAwareSessionManager` supports token renewal and re-login at limits; however, long outages, bootstrap issues, or expired SecretIDs can prevent recovery. The lab must **measure**, never blindly assume every Spring Cloud Vault version auto-recovers.

## 11. Controlled-Phase JUnit Tests Without Fixed Sleeps

An E2E test requires prepared fixtures:

- `RecoveryMarkerService markerService` using **`VaultTemplate`** through the proxy.
- `Proxy dataProxy` controlling the exact TCP path used by Spring Vault.
- `VaultLabAdmin admin` or fixture hook to **independently inspect** token metadata/audit without leaking tokens.
- Clear TTL/timeout deadlines; `VaultContainer` stays up throughout the test.

Example **assertion skeleton** to embed in a Spring Boot integration test:

```java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class TokenExpiryRecoveryIT {

    @Autowired
    RecoveryMarkerService markerService;

    // In real fixtures, dataProxy must be created by Testcontainers setup
    // before the Spring Context resolves LAB_VAULT_URI.
    private Proxy dataProxy;

    @Test
    void reauthenticatesAfterLongNetworkOutage() throws Exception {
        assertEquals("ready", markerService.currentMarker());

        // Test preconditions configured separately:
        // AppRole service token explicit max TTL = 60s.
        // SecretID remains valid with unlimited uses (lab only).
        long tokenHardTtlMillis = 60_000L;
        long safetyMarginMillis = 20_000L;

        dataProxy.toxics().bandwidth(
                "cut-downstream", ToxicDirection.DOWNSTREAM, 0);
        dataProxy.toxics().bandwidth(
                "cut-upstream", ToxicDirection.UPSTREAM, 0);

        try {
            assertThrows(RuntimeException.class,
                    () -> markerService.currentMarker());

            // Real harness should use a monotonic clock and await observed
            // TTL expiration; below illustrates waiting past the hard cap.
            Thread.sleep(tokenHardTtlMillis + safetyMarginMillis);
        } finally {
            dataProxy.toxics().get("cut-downstream").remove();
            dataProxy.toxics().get("cut-upstream").remove();
        }

        await()
            .atMost(Duration.ofSeconds(45))
            .pollInterval(Duration.ofSeconds(2))
            .untilAsserted(() -> {
                assertEquals("ready", markerService.currentMarker());
                assertTrue(markerService.canProcessOrder());
            });
    }
}
```

This is an **orchestration skeleton**, intentionally omitting `dataProxy` initialization, `@DynamicPropertySource`, and token-inspection fixtures: wire those to section 8's setup before running rather than expecting this snippet to run standalone. To prevent flakiness, **replace `Thread.sleep` with recorded TTL clocks and Awaitility**, while keeping an overall deadline inside each HTTP call. Replace `assertThrows(RuntimeException.class, ...)` with project-specific transport exception assertions (never let an accidental `NullPointerException` pass the test).

Never wrap an unbounded-timeout HTTP call inside `await().atMost(...)`. In slow CI environments, validate realistic per-request timeouts first before setting the recovery SLO.
## 12. Recovery Is Not Just Login: Reconcile KV, Leases, and Consumers

In the basic lab, the KV marker is **versioned static data**. KV v2 does not attach dynamic leases per `read`. Thus, once the network returns and AppRole re-logs in, Java can read the marker immediately.

Yet when a service combines **KV + Transit + PKI + databases**, a new token **does not automatically heal** every component that relied on token A.

| Component | When token A expires mid-outage | After logging in with token B |
| --- | --- | --- |
| `VaultTemplate` KV v2 reads | Requests using A are rejected | Re-read with B; validate `data.data` and `metadata.version` |
| Transit encrypt/decrypt | Vault-dependent crypto fails during outage | Resume calling endpoints with B under matching ACLs; never fall back to plaintext |
| Dynamic DB credentials issued under A | Leases may expire or be revoked with parent token | Issue fresh credentials under B, test **new JDBC connection**, swap pool, close old pool |
| Static DB credentials | Vault may have rotated the fixed account's password during outage | Read `database/static-creds/...`, refresh DataSource if password changed |
| PKI certificate/key | Certificate keeps its own validity; cannot reissue while Vault unreachable | If near/past expiry, reissue, verify chain/SANs, and swap `SSLContext`/client |
| Token A's Cubbyhole | Data scoped to token A vanishes on A's expiry/revocation | Token B gets a **different** Cubbyhole; never store durable state in Cubbyhole |
| Response wrapping token | Independent TTL and typically single-use | Check expiry/unused status; never blindly retry unwrap or synthesize tokens |

**Safe recovery sequence:**

```mermaid
flowchart TD
    A["Network RESTORED"] --> B["Vault health & endpoint reachable"]
    B --> C["AppRole login/renew -> valid token"]
    C --> D["Re-fetch KV + verify policies"]
    D --> E["Reconcile dynamic leases / static rotation / PKI"]
    E --> F["Build & verify downstream resources"]
    F --> G["Atomically swap consumer generations"]
    G --> H["Readiness UP; accept traffic"]
    E -- "Error or missing permission" --> X["DEGRADED / NOT_READY"]
    F -- "Candidate check failed" --> X
```

A test can **PASS at the KV layer** while **FAILING at the DataSource layer**. Never collapse both into an unconditional `vaultRecovered=true` flag. Non-critical Vault features can enter `DEGRADED` per product requirements; mandatory capabilities lacking valid credentials must **fail closed**.

### 12.1. Extending the Lab with the Database Secrets Engine

To test deeper integration, add a lab PostgreSQL instance and a dynamic Vault role:

```text
Vault:       database/creds/orders-readonly
Response:    data.username, data.password
Metadata:    lease_id, lease_duration, renewable
Consumer:    HikariCP/DataSource
```

Scenario:

1. Token A acquires DB credential A with an active lease, builds Hikari pool A, and runs `SELECT 1`.
2. Block Java → Vault traffic and wait past token A / lease A TTL so the old credential is no longer reliable.
3. Restore traffic; re-login via AppRole to receive token B.
4. Request **one** DB credential B per secret lifecycle; never poll `GET database/creds/...` as a health probe.
5. Build candidate pool B, test a **new connection**, and run a query verifying SQL permissions.
6. Shift new requests to B, drain active transactions on A, close A, and revoke lease A if authorized.
7. Confirm zero new queries hit credential A and zero leaked test DB users remain after cleanup.

Spring Vault provides `SecretLeaseContainer` to manage renewable leases, emitting events like `SecretLeaseCreatedEvent`, `AfterSecretLeaseRenewedEvent`, and `SecretLeaseExpiredEvent`. These events signal the app to **update resources**—they do not automatically swap passwords inside arbitrary JDBC pools. If Spring Cloud Vault already manages that path, do not instantiate a second parallel `SecretLeaseContainer` that double-mints credentials.

### 12.2. Extending with Transit Encryption and PKI

**Transit:** encrypt a test ciphertext before the outage. While the proxy is blocked, new encrypt/decrypt calls must fail cleanly. After restoring the proxy and acquiring token B:

- Encrypt a fresh dummy payload under the same Transit key/policy.
- Decrypt the pre-outage ciphertext and confirm identical plaintext (in memory/tests only).
- If the key rotated mid-outage, check key versions/policies; never export AES keys to Java or buffer plaintext waiting for Vault.
- If an encrypt request times out **after server execution**, do not assume retries produce identical ciphertexts. Ensure business-level single-commit semantics.

**PKI:** issue a test certificate with a short validity window and record `notAfter`. During the outage, let the certificate enter its reissue window. After restore, validate the replacement certificate, CA chain, matching private key, and SAN/hostname, then rebuild the TLS client and verify a handshake. Never update PEM files on disk while leaving the old `SSLContext` active, and never use `trustAll` or skip hostname verification.

### 12.3. Why a KV Marker Alone Cannot Prove Token Expiration

A KV v2 secret persists across multiple tokens whenever policies allow reading it. Reading `marker=ready` **proves the active token can read**, not that token A expired or token B was issued. Use independent, safely redacted auth/audit evidence—such as login counts or hashed/truncated token accessors.

Conversely, a **token-scoped Cubbyhole** is unsuitable for cross-relogin fixture checks: token B sees a brand-new empty Cubbyhole, misleadingly suggesting Vault lost data. KV v2 allows testing recovery cleanly across authentication sessions.

## 13. Distinguishing "Vault Recovered," "Network Recovered," and "Secret Is Valid"

### 13.1. Observable State Matrix

| Symptom | Operator `sys/health` | Workload via proxy | Interpretation |
| --- | --- | --- | --- |
| Java network blocked, Vault running | `200` (active dev lab) | Timeout | Network outage on workload path |
| Vault process down | Connection refused/timeout | Transport error | Not merely a proxy issue |
| Vault sealed (non-dev lab) | Typically `503` | Secret APIs unavailable | Operator must unseal; Java cannot |
| Vault unsealed, token A expired | `200` | 403 using token A | Auth/session issue, not Vault down |
| Vault unsealed, token B has wrong policy | `200` | 403 on KV path | ACL/auth role misconfiguration |
| Vault unsealed, AppRole SecretID expired | `200` | AppRole login fails | No valid re-authentication source |
| KV readable, old DB user revoked | `200` | KV `200`, DB login error | Business consumer not yet recovered |
| New token + KV + DB/TLS all valid | `200` | Business requests PASS | Full application recovery complete |

`GET /sys/health` carries special active/standby semantics. In Vault HA, codes like `429` on the **health endpoint** or `472/473/474` reflect node role/connectivity; never equate a health-check `429` with rate limiting across other APIs. Always interpret status codes in context.

### 13.2. Error Type Determines Retry Policy

| Error | Retry? | Rationale / handling |
| --- | --- | --- |
| Connection refused/reset, connect/read timeout on **KV read** | Yes, bounded with backoff+jitter | Read-only KV GET creates no new credentials |
| HTTP 503 sealed/unavailable | Wait for operator/cluster ready; bounded retries | Never grant unseal rights to workloads |
| HTTP 429 rate-limited API | Bounded, respecting retry hints if present | Avoid thundering herd when Vault returns |
| HTTP 403 expired token | Requires valid session re-auth | Repeating token A infinitely accomplishes nothing |
| HTTP 403 missing policy | Never blindly retry | Fix policy or workload identity |
| HTTP 400 invalid schema | Do not retry | Fix request or config |
| `GET database/creds/role` timeout | Caution; reconcile side effects | Server may have created a DB user before response dropped |
| `POST pki/issue/role` timeout | Caution | Server may have minted a cert/serial |
| `POST sys/wrapping/unwrap` timeout | Never blindly retry | Wrapping tokens are typically single-use |
| DB login error after Vault recovery | Do not spam KV reads to "fix" it | Reconcile leases/rotation and swap pools |

**Timeout discipline:** `connectTimeout`, `readTimeout`, overall deadline, and retry budget must fit within the business HTTP request deadline. An outer `await().atMost(30s)` is meaningless if *every* inner HTTP request has an infinite read timeout.

## 14. SLOs, Readiness, and Logs to Conclude PASS

Measure up to **business transaction recovery**, not simply when the proxy re-opens.

```text
t1 = proxy CUT starts
t2 = first failure detected by workload
t3 = proxy RESTORED
t4 = session holds valid token
t5 = VaultTemplate KV read succeeds
t6 = business consumer succeeds
t7 = readiness returns to UP

Detection latency = t2 - t1
Auth recovery latency = t4 - t3
Business recovery latency = t6 - t3
```

Illustrative **lab targets** (for designing assertions, not Spring Vault defaults):

| Metric | Example threshold | Notes |
| --- | --- | --- |
| Outage request deadline | Each GET fails within 2s | Configure HTTP request factory timeouts properly |
| Token hard cap | 60s | Test outage must exceed measured expiration |
| Business recovery | 45s after proxy restore | Measured from t3 to passing business call |
| Retry budget | Max 2–3 attempts per read | With jitter and concurrency caps |
| Readiness | `NOT_READY` if mandatory feature unusable | Never continuously restart JVM while Vault is down |
| Stability | At least 20 consecutive business reads succeed | Zero recurring errors post-recovery |

### 14.1. Safe Metrics and Auditing

- `vault_network_failure_total{kind}`: timeout/reset counts during the fault window.
- `vault_login_attempt_total{result}` and `vault_token_renewal_error_total`: separate fresh logins from renewals.
- `vault_recovery_latency_seconds`: recovery duration from t3 to t6.
- `vault_kv_read_success_total`, `vault_kv_read_error_total`: secret-read outcomes.
- `secret_lease_expired_total`: dynamic leases needing reconciliation.
- `jdbc_connection_auth_errors_total`, `tls_handshake_failure_total`: unrecovered downstream consumers.
- `application_readiness_state`: `UP`, `DEGRADED`, `RECOVERING`, `NOT_READY`.

**Never** place tokens A/B, SecretIDs, JWTs, root tokens, full `lease_id`s, passwords, private keys, KV payloads, or Transit plaintexts into logs, metric labels, or traces. To distinguish sessions A and B, compare protected `accessor`s or scoped one-way test fingerprints—never output raw tokens in evidence.

**Suggested readiness states:**

```text
NORMAL:
  Vault reachable; token and consumers are all valid.

DEGRADED:
  An optional Vault-dependent feature is unavailable.

NOT_READY:
  Mandatory operations cannot run safely, e.g., lacking valid credentials.

RECOVERING:
  Vault reachable; re-authenticating, refreshing leases, or cutting over resources.
```

Liveness should reflect JVM/process health rather than trigger crash loops during short network partitions. If an app cannot operate safely while Vault is down, reject traffic via readiness (or explicit business errors) instead of falling back to admin credentials.

## 15. Integrated Test Matrix: One Fault, One Conclusion

| ID | Fault or variation in lab | During fault | Post-restore PASS criteria |
| --- | --- | --- | --- |
| **T01** | 5s outage, token still valid | KV read times out | Same JVM reads KV again; new token not required |
| **T02** | Outage > token hard TTL | A expires; renew/login blocked | AppRole issues token B; KV + business PASS |
| **T03** | SecretID expires mid-outage | Cannot obtain new token | Fails closed + alerts; passes once new SecretID provisioned |
| **T04** | Restore fault with narrowed AppRole policy | Login may succeed; KV returns 403 | Reports missing permission, never uses root, passes only after policy fix |
| **T05** | Vault sealed (non-dev lab) | 503 / secret operations fail | Operator unseals; workload auth + business recover |
| **T06** | Vault restart with persistent storage | Temporarily unreachable | No re-init; seal/unseal handled cleanly, KV intact |
| **T07** | Vault dev restart (ephemeral storage) | Tokens/fixtures may vanish | Test documents scope limit rather than claiming durable recovery |
| **T08** | Latency toxic triggers read timeouts | Deadlines and backoff engage | Remove latency; p95 returns to baseline |
| **T09** | Block response direction only | Unclear if server processed request | Side-effecting calls are never retried blindly |
| **T10** | Token A explicitly revoked | A returns 403 | AppRole re-authenticates with valid identity if design supports |
| **T11** | Dynamic DB lease expires | New connections may fail | Credential B issued and pool B connects cleanly |
| **T12** | Static DB password rotated mid-outage | Pool retains old password | Reads new `static-creds`, swaps pool, new connections succeed |
| **T13** | PKI cert expires mid-outage | TLS handshake fails | Reissues, validates, new SSL context/client succeeds |
| **T14** | Transit key rotated mid-outage | Encrypt/decrypt temporarily fails | Encrypts with new version, decrypts old per policy; no plaintext fallback |
| **T15** | 30 Pods reconnect simultaneously | Risk of login storm | Backoff+jitter and rate/concurrency limits; all converge ready |
| **T16** | Vault health=200 while DB remains down | KV succeeds, DB fails | Readiness stays down if DB is mandatory |
| **T17** | KV v2 response lacks data/marker | Schema validation fails | Never publishes invalid snapshot; passes once fixture fixed |
| **T18** | Toxiproxy fault left active | Subsequent tests keep failing | `finally` teardown always clears toxics and reopens proxy |
| **T19** | Different Spring Vault/session version | Renew/re-login behavior differs | Auth and business assertions verified on target library version |
| **T20** | Concurrent reconnect + retry post-expiry | Multiple threads seek session | No token/login storm; post-recovery calls PASS |

**Test reports must record** both outage-phase and recovery-phase outcomes. If T02 merely states "timed out first, read marker after restore" without proving **token A actually expired and token B was issued**, it is **not** a complete token-expiry recovery test.
## 16. End-to-End Practice Runbook

Execute steps in order and **record safe evidence** after each stage. Run either via a JUnit harness with Testcontainers/Toxiproxy or under supervision in an equivalent lab environment.

### Phase 0 — Preparation

1. Start an isolated dev Vault container or lab Vault; inspect `/v1/sys/health` and `vault status` to confirm initialized/unsealed.
2. Create KV v2 mount `lab-kv/` and write `recovery/marker` with `marker=ready`.
3. Create policy `order-recovery-read` granting only `read` on `lab-kv/data/recovery/marker`.
4. Enable AppRole and create `order-recovery-role` with 30s service token TTL and 60s hard max; SecretID stays valid throughout the run.
5. Run Toxiproxy on the same network as Vault exposing a data port; configure Java's `LAB_VAULT_URI` to go through the **proxy**.
6. Inject RoleID/SecretID into the app via test harness without saving to repo or logs.
7. Enable redacted logging, metrics, request timeouts, and overall deadlines; set a recovery SLO (e.g., 45s post-restore).

### Phase 1 — Baseline Verification

1. Start the Spring Boot test app **after** proxy and fixtures are ready.
2. Call `RecoveryMarkerService.currentMarker()` and assert `"ready"`.
3. Call `canProcessOrder()` and assert `true`.
4. Record t0 and redacted operator evidence confirming token A was issued by AppRole with its TTL/expiry.
5. Attempt a **write** to `lab-kv/data/recovery/marker` using the workload token and confirm HTTP 403, proving narrow ACLs.
6. Record baseline latency and connection/thread counts without logging secrets or tokens.

### Phase 2 — Fault Injection and Token Expiration

1. Test runner blocks both directions of the proxy and records `network_cut_at`.
2. Fire a fresh read request. Assert transport/timeout failure **within budget**; never read cached data in place of real HTTP calls.
3. Observe retry budgets, renewal/login attempts failing during outage, and readiness `NOT_READY` when essential work stops.
4. Hold the fault past **token A's actual hard max TTL** plus safety margin.
5. Via the **direct operator channel** (bypassing proxy) or test audit logs, verify token A is no longer valid without printing token A or SecretID.
6. Keep the Vault process running throughout to separate network faults from restart/storage faults.

### Phase 3 — Restore and Business Recovery

1. Remove all toxics in `finally` and record `network_restored_at`.
2. Verify Vault health via operator channel; expect `initialized=true`, `sealed=false` in dev lab.
3. Allow the same Spring process to retry through Toxiproxy; session manager must renew/login as needed.
4. Once token A expired, confirm a valid AppRole login minted token B rather than looping infinitely with A.
5. Poll `currentMarker()` until `"ready"` or deadline; on timeout, FAIL and log the error category.
6. Run `canProcessOrder()` and any extended business transactions; record `business_recovered_at` only now.
7. Execute 20 consecutive successful calls confirming no ongoing retry storms.
8. If the lab includes dynamic DB/PKI, verify fresh credentials/certificates and **new** connections, not just secret API reads.

### Phase 4 — Cleanup and Reporting

1. Stop scheduled retries and shut down the app/test context cleanly so background renewal tasks do not linger post-test.
2. Remove toxics/proxies, tear down containers/networks, and revoke test credentials/secrets where supported.
3. Never delete shared mounts or namespaces; clean up only test-owned fixtures.
4. Compare remaining connections, threads, and tokens/leases against baseline; never claim `no leak` without checking.
5. Report pass/fail, SLOs, reproducible faults, mitigations, and residual risks. Leave no RoleID/SecretID or root tokens in build artifacts.

## 17. Report Template and Acceptance Checklist

### 17.1. T02 Test Report Template

```text
Test: T02 – network outage longer than Vault token hard TTL
Environment: isolated Vault dev + Toxiproxy + Spring Vault AppRole
KV mount: lab-kv (KV v2)
KV key: recovery/marker (fake marker only)
Token auth: AppRole service token; explicit max TTL configured 60s
AppRole SecretID: still valid; never logged

BASELINE:
  AppRole login: PASS
  VaultTemplate KV read: marker=ready
  Business transaction: PASS
  Workload write denied by ACL: PASS

FAULT:
  Proxy directions blocked: BOTH
  Vault process: RUNNING
  HTTP request during fault: TRANSPORT/TIMEOUT within deadline
  Token A reached hard TTL: VERIFIED through protected operator evidence
  Raw token or SecretID in logs: NONE

RECOVERY:
  Proxy toxic removal: PASS
  Vault health/operator path: AVAILABLE
  New AppRole login after A expiration: VERIFIED
  VaultTemplate KV read after restore: PASS
  Business transaction after restore: PASS
  20 subsequent transactions: PASS
  Business recovery latency: <measured duration> / SLO <configured threshold>
  Readiness: UP after business transaction

SAFETY:
  Privilege escalation/root fallback: NONE
  Secret/token leakage: NONE OBSERVED
  Resource leaks: <tested result or not measured>
  Cleanup: COMPLETE
  RESULT: PASS / FAIL
```

In real reports, replace `<measured duration>` with **actual measured values**. Never fill in PASS based on assumptions; mark unverified checks **NOT VERIFIED** and exclude them as proof.

### 17.2. Acceptance Checklist

- [ ] Separated the **Vault process** from the **workload network path**; operator can inspect Vault while proxy is blocked.
- [ ] All Java login/renew/KV requests flow through the same data proxy with zero shortcuts to Vault.
- [ ] Workload authenticates via AppRole or another re-authenticatable workload identity; never static `TokenAuthentication` or root.
- [ ] Baseline reads KV and completes business checks under least-privilege workload policy.
- [ ] Timeouts/retries enforce deadlines, backoff, and jitter; blocked network never hangs the JVM.
- [ ] Separate tests verify **short outage (token valid)** and **long outage (token expired)**.
- [ ] Token A expiration is proven rather than merely guessed via `sleep`.
- [ ] AppRole SecretID remains valid/usable; separate failure test covers expired SecretIDs.
- [ ] Post-restore evidence proves token B was minted via workload auth after A expired.
- [ ] KV v2 path/schema verified; never passes stale cached reads as proof of HTTP recovery.
- [ ] Readiness returns `UP` only when core operations succeed.
- [ ] Database leases, static rotation, Transit, and PKI/TLS are reconciled whenever included in the suite.
- [ ] Zero logged or exported tokens, SecretIDs, passwords, plaintexts, PEM/private keys, unseal shares, or sensitive lease IDs.
- [ ] Cleanup runs even on test failure; Toxiproxy toxics never leak between tests.
- [ ] Every conclusion rests on measurable assertions/evidence, never `/sys/health=200` alone.
- [ ] CI runbook saved with realistic timeouts/TTLs to avoid flakiness and test collisions.
- [ ] Zero destructive actions run against production environments.

## 18. Common Mistakes

1. **Pinging only `sys/health`:** proves the server is reachable, not that AppRole sessions, JDBC pools, or TLS consumers recovered.
2. **Using a root token as the app token:** hides 403 errors and skips real re-login testing.
3. **Blocking only KV GET while letting auth bypass the proxy:** tokens keep renewing normally, defeating the token-expiry test.
4. **Stopping and restarting the Vault dev container:** wipes in-memory storage/tokens, unlike a network outage against a live Vault.
5. **Unknowingly using a single-use or short-TTL SecretID:** token A expires and B cannot be minted—a bootstrap provisioning error, not a Vault network failure.
6. **Assuming `LifecycleAwareSessionManager` always recovers regardless of setup:** verify on your exact Spring Vault/Cloud Vault version, auth mode, and session manager.
7. **Catching generic exceptions:** `assertThrows(RuntimeException.class, ...)` can pass on broken beans or misconfiguration; verify concrete error types.
8. **Ignoring inner HTTP timeouts:** an outer Awaitility timeout cannot interrupt an infinitely blocked inner socket read.
9. **Polling dynamic database credentials as a probe:** creates piles of DB users and leases during retry storms.
10. **Stopping once token B appears:** if the JDBC pool still holds the old user, business traffic has not recovered.
11. **Rolling back to revoked credentials:** Vault does not restore revoked credentials just because the proxy reopened.
12. **Forgetting cleanup inside `finally`:** leftover toxics poison subsequent tests with confusing failures.
13. **Treating every 403 as an expired token:** it may be a bad ACL, wrong namespace, wrong auth mount, or mismatched role.
14. **Widening privileges to force tests green:** loosening policies, using root tokens, or disabling TLS creates fake passes and security holes.
15. **Measuring recovery from Vault health UP instead of passing business calls:** underestimates real recovery latency.

## 19. References

1. [HashiCorp Vault — AppRole auth method](https://developer.hashicorp.com/vault/docs/auth/approle)
2. [HashiCorp Vault — AppRole HTTP API: role, SecretID, and login](https://developer.hashicorp.com/vault/api-docs/auth/approle)
3. [HashiCorp Vault — Token lifecycle, TTL, and service tokens](https://developer.hashicorp.com/vault/docs/concepts/tokens)
4. [HashiCorp Vault — Lease lifecycle](https://developer.hashicorp.com/vault/docs/concepts/lease)
5. [HashiCorp Vault — KV secrets engine](https://developer.hashicorp.com/vault/docs/secrets/kv)
6. [HashiCorp Vault — System health API](https://developer.hashicorp.com/vault/api-docs/system/health)
7. [Spring Vault — Authentication and token lifecycle](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
8. [Spring Vault — VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
9. [Spring Vault — SecretLeaseContainer and credential rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
10. [Spring Cloud Vault — AppRole Authentication](https://docs.spring.io/spring-cloud-vault/reference/authentication.html)
11. [Testcontainers Java — Vault module](https://java.testcontainers.org/modules/vault/)
12. [Testcontainers Java — Toxiproxy module and network fault simulation](https://java.testcontainers.org/modules/toxiproxy/)
13. [Awaitility — Assertion DSL for asynchronous systems](https://github.com/awaitility/awaitility)
