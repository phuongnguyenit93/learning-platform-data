# Distinguishing Vault Health from an Application's Ability to Keep Serving

**Chapter:** Observability and Performance  
**Module:** SPRING_VAULT

## 1. Why a "Healthy" Vault Does Not Guarantee the Application Can Serve

Suppose a Java service `orders-api` uses **Spring Vault** via `VaultTemplate`/`VaultOperations` to read KV v2 configuration, fetch dynamic database credentials, encrypt data via Transit, and possibly obtain PKI certificates. Monitoring calls `GET /v1/sys/health` and sees **HTTP 200** on an active Vault node. Yet user payment requests can still fail: the workload's token was revoked, its policy forbids `transit/encrypt/payments`, the Vault role issuing database credentials was deleted, the network path from that specific application Pod broke, or a previously fetched credential's lease expired.

The reverse also happens. Vault may be sealed, temporarily unreachable, or failing over its active node; **the application can still serve certain requests** using startup-loaded configuration, existing connections, or secrets still valid under policy. Turning every Vault interruption into a failing liveness probe makes Kubernetes restart healthy Pods en masse, worsening the outage.

This lesson clarifies the boundary between:

- **Vault health:** technical status of the inspected Vault node/cluster, e.g., initialized, unsealed, active, standby, HA.
- **Workload Vault reachability:** whether the Java application can connect, authenticate with workload identity, and execute the right operations under the right Vault ACLs.
- **Ability to keep serving (*application availability*):** which application capabilities still meet business contracts using usable data/secrets/leases/certificates.
- **Liveness, readiness, and startup:** three signals telling the orchestrator whether to restart a container, route traffic to it, or wait for it to boot.

These are related but **not equivalent**. When observing and tuning `SPRING_VAULT` performance, combine these layers to decide fail-fast behavior, recovery, and alerting properly.

**Objectives:** interpret `/sys/health` status codes, design Spring Boot Actuator probes, choose when to check Vault directly, track readiness of secrets/tokens/leases/Transit/PKI, and write tests verifying the application keeps serving properly when Vault is unstable.

## 2. Four Health Questions to Answer Separately

| Question | Appropriate Check | Meaning | What It Does Not Prove |
| --- | --- | --- | --- |
| **What state is the Vault node in?** | `GET/HEAD /v1/sys/health` | initialized, sealed, active/standby, HA | Does not prove a workload has a valid token or permission to read secrets |
| **Can the workload use Vault?** | An authenticated call on the right path, from the workload itself, rate-limited | connectivity + auth + ACL + specific endpoint | Does not prove every engine and every operation works |
| **Does the app have enough resources to serve?** | Local state of config/credentials/leases/certs, features, and required dependencies | Ability to handle core functionality *right now* | Does not prove Vault is currently active |
| **Is the app internally healthy?** | Spring Boot liveness, event loop/thread pool, unrecoverable failures | Should this process be restarted? | Does not evaluate network reachability of Vault/DB |

The distinction is shown in this flow:

```mermaid
flowchart LR
    V["Vault node / cluster"] --> H["/v1/sys/health<br/>infrastructure status"]
    V --> A["Spring Vault client<br/>TLS + auth + ACL"]
    A --> O["KV / Transit / PKI operations"]
    O --> R["App: can it handle<br/>core requests?"]
    C["Secrets/leases/certs<br/>held by the app"] --> R
    R --> P["Readiness / capability"]
    L["Can the JVM<br/>self-recover?"] --> Q["Liveness"]
    H -.->|"not equivalent"| P
```

For example, node health reports `200`, yet `VaultOperations.opsForTransit("transit").encrypt(...)` still gets `403 permission denied` because it lacks `update` on `transit/encrypt/payments`. That is a **workload permission error**, not a sealed Vault. Another time, health reports `503 sealed`, yet the app can still serve public data or validly cached config; features that **require live Transit calls right now** cannot run without an available Vault path.

## 3. Properly Understanding Vault's `GET /v1/sys/health`

Vault exposes a status endpoint:

```http
GET /v1/sys/health HTTP/1.1
Host: vault.internal.example
```

Use `HEAD` if only the status code is needed. The `sys/health` endpoint must be called in the **root namespace**; when using Vault Enterprise namespaces, do not assume a health path under an application namespace reflects whole-cluster health. A `GET` response contains fields such as `initialized`, `sealed`, `standby`, `performance_standby`, `replication_dr_mode`, and HA/cluster metadata depending on version.

### 3.1. Default HTTP Codes and Meanings

| HTTP Code | Vault Node State | How to Read It Operationally |
| --- | --- | --- |
| **200** | Initialized, unsealed, **active** | Node is active and reports healthy per this endpoint; **does not test** business paths |
| **429** | Unsealed, **standby** | This is the *standby health code*, **not automatically rate limiting** when calling `/sys/health` itself |
| **472** | Disaster Recovery secondary | DR secondary does not mean it serves all primary operations |
| **473** | Performance standby | May serve certain reads under Vault Enterprise rules; do not assume all writes work on it |
| **474** | HA standby disconnected from active, unhealthy HA participant | Alert on node/HA; consider draining from load balancing |
| **501** | Vault **uninitialized** | Not ready for normal secret operations |
| **503** | Vault **sealed** | Cannot serve normal secret requests via a sealed node |
| **530** | Node removed from cluster | Should not be treated as a normal target |

These are the **default codes** of `/sys/health`. Vault allows query parameters to override returned HTTP codes; when monitoring, check **both the endpoint and exact query parameters**, not just the status code. Meanwhile, `429` on *other APIs* can still mean rate limiting/quota; never equate it with `/sys/health`'s `429 standby`.

Illustrative trimmed JSON response:

```json
{
  "initialized": true,
  "sealed": false,
  "standby": false,
  "performance_standby": false,
  "replication_dr_mode": "disabled",
  "version": "1.x.x",
  "cluster_name": "vault-cluster-example"
}
```

**Values are illustrative only.** `version`, `cluster_name`, and detailed metadata vary by config and version. Do not expose this full system metadata on a public application health endpoint unnecessarily.

### 3.2. `standbyok` and `perfstandbyok` Only Change Status Reporting

Example:

```bash
curl --silent --show-error --output /dev/null --write-out '%{http_code}\n' \
  'https://vault.internal.example:8200/v1/sys/health?standbyok=true&perfstandbyok=true'
```

- `standbyok=true` lets standby nodes return the active success code instead of the standby code, useful for certain load balancers; does not apply to **performance standby** nodes.
- `perfstandbyok=true` lets **performance standby** nodes return the active success code.
- Parameters such as `activecode`, `standbycode`, and `performancestandbycode` can also override returned status codes.

**Returning HTTP 200 via query flags does not turn a standby into an active node.** It merely defines **node selection criteria for a load balancer**, relying on your topology's request forwarding/HA behavior. A load balancer checking only for 200 can route traffic to an unsuitable node if the health query is misconfigured.

In HA environments, beyond node health, verify active routing, TLS, DNS, request forwarding, the path from each application, and real API calls. Never treat `curl /sys/health` from an admin laptop as proof a Java Pod can call Vault.

## 4. Vault Health 200 Can Coexist With an Unusable Application

Consider a business endpoint `POST /orders/{id}/confirm` that must sign/encrypt data with Vault Transit:

```mermaid
sequenceDiagram
    participant C as Client
    participant J as orders-api
    participant V as Vault

    C->>J: POST /orders/{id}/confirm
    J->>V: POST /v1/transit/encrypt/payments
    V-->>J: 403 permission denied
    J-->>C: Cannot perform Transit-dependent function
    C->>V: GET /v1/sys/health
    V-->>C: HTTP 200 (active/unsealed)
    Note over J,V: Node health is fine but workload lacks ACL
```

Common causes even when `/sys/health` returns 200:

| Cause | Application Symptom | What to Inspect |
| --- | --- | --- |
| **Wrong token / auth role** | Login `403`, token expired or not renewed | Kubernetes/AppRole/IAM, `SessionManager`, policies |
| **Missing ACL** | Only one API like Transit/PKI/KV returns `403` | `read`/`update` capability on the exact path |
| **Wrong mount/namespace** | `404` or secret/role not found | KV v2 `data/`, mount name, Vault namespace |
| **Network broken only from Pod** | DNS/TLS/connect timeouts, connection resets | `NetworkPolicy`, proxy, service mesh, DNS, CA trust |
| **Engine/backend fault** | Database secrets engine fails to issue credentials | Backend plugin, DB connectivity, role, quota |
| **Token valid yet secret lease expired** | New DB logins fail | Lease ID/TTL/renew/revoke, which credential the pool holds |
| **Cert rotated yet JVM hasn't reloaded** | mTLS handshake fails | `NotAfter`, chain/trust, `SSLContext`, and rollout |
| **Overload/rate limit** | `429` on business APIs, high P99 latency | Vault quotas, request rate, retry storms |

The health endpoint normally does not consume a workload token or test per-engine ACLs. To test specific functionality, you can run a **transactional probe** from a test identity, but it still proves only that specific identity and API—never treat it as a blanket guarantee for every workload.

## 5. Vault Fails Yet the Application Can Keep Serving

The opposite scenario matters greatly for high-availability architecture:

- The app loaded KV config at startup. Vault drops connectivity for 2 minutes, yet **no KV re-read is needed** to serve requests in that window. The app can keep serving business traffic within its configuration freshness rules.
- The app holds a dynamic database credential whose lease has not expired and which the DB still accepts. It **can continue operating** until renewal/rotation is due; this is not a license to keep using credentials past lease expiration.
- A TLS certificate was issued, installed on the server, and has not expired. Vault downtime does not alter `X509Certificate.getNotAfter()`. The service can keep completing TLS handshakes with the existing cert, subject to revocation/trust policies.
- Endpoints serving public data or internal cached data that do not touch Transit can continue returning results even while Transit encryption is unavailable.
- A request that **must decrypt via Transit at execution time** will fail or must be deferred by design if no healthy Vault route exists; never replace Vault with a hardcoded fallback key.

**Warning:** "remaining TTL" is not absolute proof a credential has not been revoked; passwords can change on the backend, certificates can be revoked, and tokens can be revoked early. If accepting local material while Vault is unreachable, define an explicit **freshness/staleness policy** paired with backend status and feature degradation.

### Incident Decision Matrix

| Vault State | Application State | Appropriate Application Signal |
| --- | --- | --- |
| Vault 200 but workload lacks `transit/encrypt` permission | Encrypt-dependent features **down**; independent features may work | Liveness can stay UP; readiness or feature status depends on criticality |
| Vault 503 sealed, app holds valid loaded KV config | Config-only features can continue | Need not fail liveness DOWN; mark dependency degraded |
| Vault unreachable and database lease expired | Features needing new DB connections cannot guarantee service | Readiness for core features may go DOWN |
| Vault 200, database backend fails to issue credentials | Vault infrastructure is active yet DB login path fails | Dependency/operation-specific health DOWN |
| Vault standby 429, client routed/forwarded to healthy active | Many APIs still work per topology | Never declare app DOWN solely from node 429s |
| Vault fails over active node in 20s, app has valid request cache | App serves partially or fully | Prioritize bounded recovery windows; avoid mass restarts |

## 6. Liveness, Readiness, and Startup in Spring Boot

Spring Boot Actuator provides **Application Availability** and dedicated health groups for Kubernetes environments:

- **Liveness:** is the application internally healthy enough to keep running and self-recover? Repeated liveness failures prompt Kubernetes to **restart** the container.
- **Readiness:** should this instance **receive new traffic via a Service**? Readiness failures pull the Pod out of service endpoints temporarily without necessarily restarting it.
- **Startup probe:** should the application receive **extra startup time** before liveness/readiness checks start enforcing thresholds? Useful for slow startups fetching config or generating TLS material.

**Crucial principle:** **never put live Vault or DB network checks directly into liveness**. An outage of a shared dependency is not a "wedged JVM." Restarting every instance when Vault is unreachable triggers a thundering herd, multiplying concurrent logins/token refreshes and prolonging the outage.

Spring Boot does not automatically include every external health indicator in the readiness group. When needed, **explicitly** wire appropriate custom indicators for critical capabilities.

### 6.1. Configuring Spring Boot Actuator Probes

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,vaultCapability
  endpoints:
    web:
      exposure:
        include: health,info
```

This example assumes a `HealthIndicator` bean named `vaultCapability`, implemented in the next section. Typical paths:

- `GET /actuator/health/liveness` — used for **`livenessProbe`**.
- `GET /actuator/health/readiness` — used for **`readinessProbe`**.
- `GET /actuator/health` — reflects overall health; may include multiple indicators and is not synonymous with readiness.

On Kubernetes, Spring Boot enables probe groups automatically; declaring `probes.enabled` explicitly makes test environments behave identically. Paths/mappings may differ in your setup. If the management port **differs** from the main application port, health endpoints can keep returning 200 even when the main HTTP connector fails; consider `additional-path` health groups on the main port and test the real kubelet probe path.

Example `Deployment`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels: { app: orders-api }
  template:
    metadata:
      labels: { app: orders-api }
    spec:
      containers:
        - name: orders-api
          image: registry.example.internal/orders-api:1.0.0
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 5
            failureThreshold: 24
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
            failureThreshold: 2
```

These intervals are **examples** only—tune them to your startup time and SLOs. Probes must never cause every Pod to continuously request new dynamic credentials from Vault. **Never emulate** a `startupProbe` by issuing PKI certs/tokens or triggering AppRole logins every 5 seconds.

## 7. What Role Does Spring Cloud Vault's HealthIndicator Play?

When using Spring Cloud Vault with Spring Boot Actuator, the library can register a **Vault health indicator** inside Spring Boot health. Per Spring Cloud Vault docs, it is toggled via:

```yaml
management:
  health:
    vault:
      enabled: true
```

`management.health.vault.enabled` typically defaults to `true` when the corresponding auto-configuration is active. That only means an indicator is **registered** in the health system—**not** that Vault's health equals your app's readiness or liveness. Inspect your actual health groups via endpoints and documentation for your exact Spring Boot/Spring Cloud Vault versions.

For instance, `/actuator/health` may show `DOWN` when Vault is unreachable while `/actuator/health/liveness` stays `UP`. That is **not a contradiction**: an aggregated dependency check and a process-health check mean different things.

In applications using **Vault Agent templates** where Java only reads rendered files, there is no need to probe the Vault server continuously from Java just to prove readiness; instead monitor file freshness, credentials, TLS material, and Agent status. When using **Vault Proxy**, proxy health, Auto-Auth status, and whether Spring Vault operations succeed through the proxy all matter; an open loopback port alone does not prove the proxy holds a valid token or business API permissions.

**Observability warning:** `/actuator/health`, Vault `/sys/health`, and business endpoints often emit **different signals**. Name metrics and dashboards clearly so they are never collapsed into one misleading green light.

## 8. Designing Readiness Around Available Capability, Avoiding Expensive Live Probes

### 8.1. Choosing Readiness for Vault-Dependent Services

Group capabilities:

1. **Required for every core request:** without the required credentials/keys, the application cannot fulfill its purpose. Readiness can go `DOWN` when **no valid material remains** or core functions fail.
2. **Only specific endpoints need live Vault:** isolate evaluation by capability, fail only those APIs cleanly, and keep other endpoints serving where appropriate rather than taking the whole Pod unready.
3. **Valid cached data:** keep readiness `UP` during brief outages if policy allows last-known-good material and its age limit has not passed.
4. **Unverifiable validity:** if an operation requires live verification at use time, do not keep readiness green based on untrusted caches.

### 8.2. Example `HealthIndicator` Reading Only Local State

The Java 17 / Spring Boot Actuator example below **does not call Vault on each probe**. The component provisioning new credentials calls `markMaterialReadyUntil(...)` **only after successfully installing and verifying the material**. When refresh fails, existing usable material is preserved; readiness turns DOWN automatically as the safety buffer approaches.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("vaultCapability")
public class VaultCapabilityHealthIndicator implements HealthIndicator {

    private static final long SAFETY_MARGIN_SECONDS = 30;

    private final Clock clock = Clock.systemUTC();
    private final AtomicReference<Instant> usableUntil =
        new AtomicReference<>();

    // Call only after validating and installing credentials/certs successfully.
    public void markMaterialReadyUntil(Instant expiresAt) {
        usableUntil.set(expiresAt);
    }

    // Refresh failure: do not erase still-usable material.
    // Refresh failure monitoring must be a separate signal.

    @Override
    public Health health() {
        Instant expiresAt = usableUntil.get();
        Instant minimumRemaining = clock.instant()
            .plusSeconds(SAFETY_MARGIN_SECONDS);

        if (expiresAt == null || !expiresAt.isAfter(minimumRemaining)) {
            return Health.down()
                .withDetail("reason", "required-material-unavailable")
                .build();
        }

        return Health.up()
            .withDetail("source", "validated-local-material")
            .build();
    }
}
```

**Why is this safer than calling Vault GET on every readiness probe?**

- Generates zero floods of Vault requests when Kubernetes polls Pods frequently.
- Separates **provisioning failures** from whether **current material is still usable**.
- Never puts credentials, tokens, lease IDs, or private keys in health responses.
- The 30-second buffer rejects new traffic before material hits expiration.

**Crucial limitations:** this is only a **mechanism skeleton**, not production-complete. `usableUntil` must derive from **real expiration** and verified usability (database credentials, config version, lease, or cert)—not guessed TTLs. Credentials can be revoked **early**, so the service must update status when seeing auth errors from DB, TLS, Vault, or trusted operational signals. For static KV with no TTL, use a **dedicated freshness policy** instead of a fake `expiresAt`. This bean must also be wired into real provisioning/rotation loops; if `markMaterialReadyUntil` is never called, readiness stays DOWN forever.

### 8.3. When Should Vault Not Be Added to Readiness?

Spring Boot warns that tying every external dependency into readiness can take every instance out of rotation during a shared dependency outage. With zero endpoints receiving traffic, load balancers have nowhere to send even requests that **do not need Vault**. Therefore, avoid adding an unconditional "Vault network ping" indicator across multi-purpose applications. Prefer **evaluating readiness to serve essential capabilities**, and monitor Vault outages through dedicated metrics/alerts.

Decide per **API contract**: a gateway whose sole purpose is real-time Transit encryption may go unready when Vault cannot encrypt and no safe queue exists; a service reading KV only at boot can keep serving within its freshness window. Validate these choices in outage tests.

## 9. Token, Lease, Certificate, and Cache Lifecycles Determine Serviceability

A common design mistake is seeing "Vault health 200" and assuming previously fetched Vault data remains valid forever. Each artifact has its own lifecycle:

| Artifact | What to Observe | During Temporary Vault Unavailability |
| --- | --- | --- |
| **Vault client token** | TTL, renew/re-login, token permissions | Client cannot call Vault APIs once token expires; already-fetched material may still work per its own rules |
| **KV static secret** | Version/freshness, config changes, cache policy | May use last-known-good within approved bounds; never indefinitely by default |
| **Database dynamic credential** | Lease TTL/renewable, DB login acceptance, active pool credential | Usable while valid; must swap/close connections around expiry per policy |
| **Transit operation** | Live endpoint, token ACL, latency/errors | If encrypt/decrypt cannot run per request, that feature may be blocked |
| **PKI certificate/private key** | `NotBefore`, `NotAfter`, issuer/chain, reload state, revocation | Loaded certs remain usable until real expiry; cannot auto-renew while Vault is down |
| **Response wrapping token** | TTL and unwrapped/unconsumed state | Expired or already-consumed wrapping tokens cannot retrieve payloads |
| **Vault Agent/Proxy** | Auto-Auth state, template freshness, listener/proxy token | Rendered files or local proxies have independent state; an open port does not guarantee valid material |

**Token TTL differs from lease TTL and certificate validity.** An Agent/`SessionManager` renewing a Vault token does not automatically extend a DB password or X.509 certificate. Similarly, an already-open DB session may keep running after credential revocation while opening a **new connection** fails; checking readiness with one open connection can miss that failure.

For Transit, ciphertexts from earlier encryptions do not become invalid during Vault downtime. However, decrypting ciphertext requires permissions and Vault availability again; if business calls need plaintext immediately, that feature may be unavailable. Never export Transit private keys to files just to bypass the dependency.

## 10. Which Health Checks Add Unnecessary Load and Errors?

Never turn health checks into expensive workflows or operations with side effects.

| Probe | Cost / Impact | Appropriate Use |
| --- | --- | --- |
| `GET/HEAD /v1/sys/health` | Cheaper than most operations; still makes a network request | Node/cluster status, load balancers, Vault monitoring |
| `GET /v1/secret/data/test-key` | Auth + ACL + payload; normally creates no new versions | Rate-limited synthetic checks if needed |
| `GET /v1/database/creds/role` | **Can issue a brand-new credential + lease each time** | Never use as a periodic liveness/readiness probe |
| `POST /v1/pki/issue/role` | Issues a new certificate and possibly private key | Never use as a continuous health probe |
| `POST /v1/auth/approle/role/.../secret-id` | Generates a new SecretID | Never use as a health probe |
| `POST /v1/transit/encrypt/key` | Crypto work, quota/latency, and new ciphertext | Low-frequency transactional test with dummy data if needed |
| `POST /v1/sys/wrapping/unwrap` | **Consumes a single-use wrapping token** | Never use as periodic readiness |
| **Local snapshot evaluation** | Zero Vault calls; reflects true app state | Readiness when backed by proper material/lease management |

A health check calling `database/creds` every 5 seconds across 40 Pods can generate **thousands of credentials and leases** rapidly. Beyond request storms, it loads the DB backend and complicates cleanup. Test "can issue credentials" via centralized synthetic monitors, test environments, or restricted schedules, and watch real issuance signals in production.

Operator-run **synthetic/transactional monitoring** can log in with a test identity, call the target API, and verify expected output; this adds end-to-end signal. Such probes should not drive mass Pod restarts.

## 11. Handling Flow When Vault Loses Connectivity

```mermaid
flowchart TD
    A["Detect Vault error<br/>timeout/403/503"] --> B{"Which features are impacted?"}
    B -->|"Secondary features only"| C["Degrade those features<br/>keep other requests serving"]
    B -->|"Core features"| D{"Valid last-known-good<br/>material available?"}
    D -->|"Yes, policy permits"| E["Continue bounded service<br/>alert & watch TTL"]
    D -->|"No"| F["Readiness may go DOWN<br/>or endpoint returns 503"]
    C --> G["Do not fail liveness DOWN<br/>solely due to Vault outage"]
    E --> G
    F --> G
    G --> H["Recover using<br/>backoff, jitter, deadlines"]
    H --> I["Verify real operations<br/>and app reload"]
```

Do not treat every `403` as a transient timeout. With missing ACLs, repeated retries will not grant permissions; classify root causes. For network errors, timeouts, `429`, or `5xx`, choose retries **per endpoint semantics** and overall deadlines. Certificate issuance, token creation, credential issuance, or unwrapping have side effects and **ambiguous outcomes** when responses are lost; never retry them blindly like static KV GETs.

When Vault recovers, stagger refreshes (jitter) and bound concurrency to prevent a `thundering herd`. Raise readiness back up only when **application functionality can genuinely serve**, e.g., new credentials are loaded in the DB pool or TLS listeners use the new cert—not simply because node health flipped from 503 to 200.

## 12. Splitting Dashboards and Alerts by Layer

| Metric / Signal Group | Example Metrics / Signals | When to Alert |
| --- | --- | --- |
| **Vault cluster** | Per-node `/sys/health`, active/standby/sealed, HA forwarding | Prolonged sealed node; 474 HA unhealthy; no healthy active node |
| **Network/client** | DNS/TLS failures, connect/read timeouts, P95/P99 latency per Vault op | Error spikes isolated to one namespace/Pod or request path |
| **Authentication** | Login/renewal failures, remaining token TTL, auth 403s | Token nearing expiration without successful renewal |
| **Authorization** | 403s by allowlisted operation/role | ACL/config change breaks primary business flows |
| **Secrets** | KV refresh age, lease seconds remaining, credential issuance failures | Credentials nearing expiry; repeated refresh failures |
| **PKI** | Certificate seconds until expiry, cert swap success, TLS handshake failures | Cert nearing expiry; listener failed to reload |
| **Application** | Readiness/liveness, endpoint success rate, queue backlog, pool errors | Core functionality fails even while Vault health is 200 |
| **Resilience** | Retry count, circuit breaker state, unknown outcomes, request budget | Retry storms, rising timeouts, or accumulating ambiguous outcomes |

Names like `vault_client_operation_duration_seconds` or `application_secret_freshness_seconds` are **custom metric examples**, not built-in Vault/Spring Vault names. In deployment, prefer the real metric names emitted by your libraries and collectors.

### Protecting Data During Observation

- **Never log** Vault tokens, wrapping tokens, AppRole SecretIDs, DB passwords, PKI private keys, Transit plaintext, or raw `VaultResponse`s.
- Avoid high-cardinality metric labels like tokens, lease IDs, serial numbers, or paths containing user/tenant IDs to prevent cardinality explosions and data leaks.
- Use operation categories, approved role/mount names, and error codes instead of raw URLs/queries carrying sensitive data.
- Never expose full Vault `/sys/health` JSON on public application health endpoints.
- Track safe application request/correlation IDs; Vault audit logs assist investigation, though lost responses do not guarantee the client receives a request ID.

### Setting SLOs in the Right Place

A Vault cluster reporting `sys/health` 200 for 99.99% of the time **does not imply** the application's credential-serving feature achieves 99.99%. Measure **business request completion rates** and latency by category: KV config reads, Transit encrypts, PKI issuance, and database credential refreshes. Vault status is a **diagnostic signal**, while application SLOs must reflect actual workload behavior.

## 13. Integration Testing: Infrastructure Faults vs. Serviceability

To evaluate your health model, run an isolated dev/test Vault, scoped tokens/roles, a test Java workload, and traffic tests. Never use a root token to test workload permissions: it hides ACL errors.

### 13.1. Scenario Matrix

| Fault Injection | Expected Vault Health | Application Outcome to Verify |
| --- | --- | --- |
| Vault active, Transit policy missing | `200` | Encrypt gets 403; app degrades only encrypt-dependent features |
| Vault active, wrong KV v2 secret path | `200` | 404/missing; does not report "Vault is down" |
| Vault node sealed | `503` | Features needing Vault are blocked; independent endpoints keep working |
| Vault standby | `429` default | Clients via LB/forwarding may keep serving; do not interpret health 429 as throttling |
| Vault primary active-node failover | Briefly shifts per node | App backs off/refreshes without infinite restarts |
| Network cut for Pod A only | Vault still `200` from external monitor | Pod A sees network errors; Pod B keeps serving |
| Token hits TTL, cannot renew | Vault still `200` | Workload Vault calls denied; re-login required |
| DB lease still valid during Vault outage | Vault unreachable | DB endpoints keep working with valid credentials per policy |
| DB lease expired, pool still holds old credential | Vault `200` or outage | Opening new connections may fail; readiness reflects real capability |
| Agent has new file but Java hasn't reloaded | Vault `200` | Readiness tracks active in-use material, not just file mtime |
| PKI cert `NotAfter` approaching | Vault `200` | Expiry alerts fire and TLS listener reload is checked |
| 3 Pods share a Vault outage | Vault `503`/unreachable | Liveness stays UP; readiness reflects each Pod's ability to serve |
| Proxy loopback returns HTTP 200 yet Auto-Auth broken | Vault `200` | Vault operations fail; inspect proxy auth/token |

### 13.2. Unit Testing Local Readiness

Because `VaultCapabilityHealthIndicator` above uses `Clock.systemUTC()`, **inject a `Clock`** or provide a test-only constructor for deterministic time tests. Key tests include:

1. **No material yet:** health is `DOWN`.
2. **Material installed with ample remaining validity:** health is `UP`.
3. **Vault refresh fails while existing material remains valid:** health stays `UP`; a separate signal reports the refresh error.
4. **Under 30 seconds remaining:** health turns `DOWN` per the illustrative safety margin policy.
5. **Credential confirmed revoked even though `expiresAt` is far away:** transitions to `DOWN` once business state updates.
6. **New material fetched but not yet installed into DB pool or TLS server:** readiness stays down until applied.
7. **No secret leaks:** health details contain status only—zero passwords, tokens, keys, or lease IDs.

Add fault-injection proxy tests that sever responses after Vault processes requests so business code does not mistake network errors for "never executed." For readiness/liveness, verify in real Kubernetes: a shared Vault outage **must not turn liveness probes DOWN and trigger Pod restart loops**.

### 13.3. Load Testing During Outages

Test 20–100 instances concurrently refreshing tokens/leases: measure Vault requests/sec, P95/P99, retry attempts, bulkhead saturation, time to recover, and time until apps return to ready after an outage. Watching only `/sys/health` misses request surges, quotas, and broken DB connection pools. Tune backoff/jitter, timeouts, and SLOs against **real runtime behavior**, not just green health checks.

## 14. Common Architectural Decisions

### Scenario A — Service Reads KV Only at Startup

Vault becomes temporarily unavailable at runtime, yet the KV data requires no immediate updates and policy allows caching up to 30 minutes. **Decision:** keep liveness UP, base readiness on validly loaded data and the freshness window, and alert on refresh failures separately. Once freshness expires or a secret is found revoked/invalid, degrade or reject requests needing that value.

### Scenario B — Gateway Performs Live Transit Encryption Only

Every request to the gateway requires an immediate `transit/encrypt` call with no safe queue. Vault unavailability blocks all primary functionality. **Decision:** readiness may go DOWN, while liveness stays UP if the JVM can self-recover; bound retries and watch status for Vault recovery. Never write Transit keys to files to avoid the dependency.

### Scenario C — Service Has Both Public Endpoints and Periodic PKI Certificate Issuance

Vault PKI fails to issue new certificates while public endpoints still hold valid installed certificates. **Decision:** keep working traffic flowing; alert and trigger certificate renewal earlier. Do not mark all Pods unready solely because a background cert-renewal job failed while existing material remains valid.

### Scenario D — Database Credential Lease Has Expired

Vault health reports 200 while the credential issuance path returns 403 due to policy; the old pool still holds a few open connections. **Decision:** check ability to open **new connections**, lease state, and rotation; never treat an existing pool as durable proof. If the DB is essential and no valid credentials remain, readiness must reflect that unavailability.

### Scenario E — Vault Agent/Proxy Sidecar in the Same Pod

Agent templates may retain previously rendered files; the proxy may listen on `127.0.0.1` while its Auto-Auth token expired. **Decision:** verify validity of the material or live workload API outcomes; monitor Agent/Proxy auth independently. Never rely on an open port as the sole signal.

## 15. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "`GET /sys/health` returns 200, so the app can use every secret." | False; Pod TLS, tokens, ACLs, engines, and app material state all still apply |
| "Vault standby returning 429 means all requests are rate-limited." | False; 429 on `/sys/health` indicates standby by default |
| "Vault 503 means Kubernetes must restart every app." | False; a shared Vault outage is not a JVM liveness failure |
| "Readiness must ping Vault every few seconds." | Unnecessary, adds load, and fails to reflect held material |
| "Probing GET `database/creds` is read-only." | False; that endpoint can issue new credentials/leases |
| "If the token is valid, the database password definitely still works." | False; leases and DB state are independent |
| "Vault health 200 proves `SecretLeaseContainer` renewed successfully." | False; track lease lifecycle independently |
| "Agent template updating a file means Hikari automatically swaps passwords." | False; the app must reload/recreate connections via a tested mechanism |
| "An unexpired PKI cert cannot be revoked." | False; certificate revocation operates independently |
| "Global Actuator health and liveness/readiness are always identical." | False; health groups include different indicators |
| "One transactional probe proves every Vault API works." | False; it only proves the tested path, identity, and operation |
| "Using caches indefinitely during Vault downtime equals resilience." | False if it violates lifetimes, policies, revocations, or freshness bounds |

## 16. Self-Assessment Questions

1. A Vault node returns `200` yet Spring Vault gets `403` reading KV v2. Why are these two results not contradictory?
2. Why must `429` from `/sys/health` be interpreted differently from `429` on a credential-issuing API?
3. Does `standbyok=true` turn a standby node into an active node?
4. Why should Vault HTTP calls never be placed inside a liveness probe?
5. What should an application that only reads KV at boot do during a 60-second Vault outage while its secret cache remains valid?
6. Why might an application needing Transit encryption on every request require readiness DOWN during a Vault interruption?
7. Does `management.health.vault.enabled` guarantee Vault is included in Spring Boot's readiness group?
8. What is the difference between evaluating "installed and usable material" vs. merely "rendered file exists"?
9. Why are token TTL, DB lease TTL, and `X509Certificate.getNotAfter()` not interchangeable?
10. Why is `GET database/creds/:role` unsuitable as a periodic readiness probe?
11. One Pod loses network connectivity to Vault while an external monitor still sees Vault 200. Which layers should you inspect?
12. After Vault recovers, why shouldn't readiness turn green based solely on a single health 200?
13. Design three separate dashboards/signals covering the Vault node, Spring Vault client, and application serviceability.
14. If every Pod's readiness goes DOWN simultaneously due to a shared external health check, what consequences can occur?

**Hints:** (1) Node health differs from workload auth/ACL; (2) standby health differs from quota/rate limits; (3) no, it only changes returned status codes; (4) external outages aren't fixed by JVM restarts; (5) keep serving within freshness policy; (6) core functionality cannot execute; (7) no, verify the readiness group; (8) confirm runtime actually holds usable credentials/certs/config; (9) distinct lifecycles; (10) it can mint new credentials; (11) DNS/TLS/network/namespace/token/path; (12) verify real operations and reloads; (13) node health, client errors/latency, application SLO/readiness; (14) zero Pods take traffic, causing cascading failure.

## References

- [HashiCorp Vault — System Health HTTP API](https://developer.hashicorp.com/vault/api-docs/system/health): initialized/sealed/active/standby/DR/performance states and HTTP status/query parameters.
- [HashiCorp Vault — Monitoring and Observability](https://developer.hashicorp.com/validated-designs/vault/administration-guide/monitoring-and-observability): health, node monitoring, and transactional monitoring.
- [HashiCorp Vault — General HTTP API](https://developer.hashicorp.com/vault/api-docs): handling statuses, auth/ACLs, rate limits, and errors.
- [Spring Boot — Actuator Endpoints and Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): health groups, liveness/readiness, and external dependency checks.
- [Spring Boot — Application Availability](https://docs.spring.io/spring-boot/reference/features/spring-application.html): application liveness/readiness states.
- [Spring Cloud Vault — Quick Start](https://docs.spring.io/spring-cloud-vault/reference/quickstart.html): Vault health indicator and `management.health.vault.enabled`.
- [Spring Vault — VaultOperations](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html): how the Java client invokes KV/Transit/PKI and Vault operations.
- [HashiCorp Vault — Lease, Renew and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease): TTLs and dynamic secret lifecycles.
- [HashiCorp Vault — Transit Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/transit): online encryption via Vault with application-side ciphertext storage.
