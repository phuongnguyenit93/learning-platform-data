# Sealed, Uninitialized, or Role-Changing Vault Servers

## 1. Practical Challenges When Spring Vault Depends on a Vault Cluster

A Java application using **Spring Vault** may read KV secrets via `VaultTemplate`/`VaultOperations`, receive dynamic credentials, call Transit encryption, or request PKI certificate issuance. Workloads authenticate to Vault using Kubernetes auth, AppRole, or an appropriate mechanism and may operate only on endpoints allowed by Vault policies. However, **a valid token cannot make requests succeed when Vault is uninitialized, sealed, or undergoing HA role changes**.

Consider an `orders-api` service running across multiple pods. It reads `secret/data/orders/payment` from KV v2 at startup and continuously calls Transit while processing orders. During maintenance, the Vault cluster changes leaders. Some requests land on a standby node, some time out, while monitoring still shows one node returning HTTP 200. If the application simply "retries all errors" or "restarts pods when Vault temporarily fails", the incident can cascade.

The lesson **"Sealed, Uninitialized, or Role-Changing Vault Servers"** in the **Errors and Resilience** chapter addresses three goals:

1. **Accurately identify state** using health/init/seal signals and actual errors from business calls.
2. **Recover within bounds**: timeouts, conditional retries, backoff/jitter, circuit breakers, HA endpoint selection, and readiness policies.
3. **Preserve correctness and security**: avoid initializing/unsealing from business code, avoid blind retries on secret-issuing APIs, and avoid leaking tokens/private keys/plaintext in logs.

> **Key takeaway:** `/sys/health` status codes describe the **Vault node**; errors from `VaultOperations.read/write` describe **a specific transaction**. Both signals complement each other, but must not be treated as identical.

## 2. Distinguish Three State Categories Before Choosing a Response

### 2.1. Uninitialized Vault

A Vault running on a fresh or unconfigured storage backend has `initialized=false`. At this point, baseline data and required key material have not been initialized. `GET /v1/sys/init` reports this state, while `GET /v1/sys/health` typically returns **501** when uninitialized.

**Do not execute `POST /sys/init` from a Spring Boot application or health check.** Initialization is a highly sensitive administrative operation that must be performed in a controlled way on the right storage and only during initial Vault deployment. If a previously working production cluster suddenly reports uninitialized, suspect storage configuration, namespace/path, backend data, or connecting to the wrong node/endpoint before concluding "the cluster needs to be re-initialized".

### 2.2. Sealed Vault

Vault may be initialized yet `sealed=true`. When sealed, Vault cannot use its keys to access protected data; most secrets and auth endpoints cannot serve normal requests. `GET /v1/sys/seal-status` reads this state; `GET /v1/sys/health` typically returns **503**.

Possible causes include:

- Vault recently restarted and is awaiting Shamir unseal.
- Auto Unseal cannot reach or authenticate with the KMS/HSM used as the seal backend.
- Operations intentionally sealed the node.
- Storage/seal layer malfunction or an ongoing seal migration.

**Never pass unseal keys or recovery keys through business applications, metrics, logs, or retry handlers.** A recovery key in some Auto Unseal setups is not equivalent to a Shamir unseal key. Unsealing under proper procedures and administrative roles belongs to the Vault operations team; Java workloads only diagnose and choose safe behavior.

### 2.3. Standby Node or HA Role Transition

In a Vault HA cluster, nodes may all have `initialized=true` and `sealed=false`, with one **active** node and **standby** nodes; Vault Enterprise may also include performance standbys or DR secondaries. During a leader change, a node may lose active status, standbys begin forwarding requests, or clients experience brief errors/redirects.

Conceptual diagram:

~~~mermaid
sequenceDiagram
    participant App as Spring Vault client
    participant LB as Vault load balancer
    participant A as Node A (old active)
    participant B as Node B (new active)
    App->>LB: KV read / Transit request
    LB->>A: Send request
    Note over A,B: Leader changing, HA roles not yet stabilized
    A-->>LB: Timeout / 5xx / redirect (depending on timing)
    LB-->>App: Request failed or outcome unknown
    App->>App: Classify operation + error, check retry budget
    App->>LB: Bounded retry when safe
    LB->>B: Route to new active
    B-->>App: API result
~~~

A standby node **is not automatically a broken node**: Vault supports request forwarding to the active node, or in some configurations returns a redirect to active. Evaluation depends on topology, forwarding health, health policy, and request type. A **DR secondary** is a disaster-recovery replication role and should not be treated as a primary active node for write traffic.

## 3. Diagnosing by Signal: Health, Init, Seal, and Actual Calls

### 3.1. Read-Only Endpoints to Know

| API | Purpose | Important Data or State |
| --- | --- | --- |
| `GET /v1/sys/health` | Classify health and node role | HTTP code plus flags `initialized`, `sealed`, `standby` if response has a body |
| `HEAD /v1/sys/health` | Status-only probe, no body | HTTP code, suited for lightweight health checks |
| `GET /v1/sys/init` | Check initialized state | `{"initialized": true/false}` |
| `GET /v1/sys/seal-status` | Check seal/unseal state | `initialized`, `sealed`, `type`, `t`, `n`, `progress`, and other fields depending on Vault |
| Business APIs (KV/Transit/PKI/auth) | Check ability to serve a specific task | HTTP status, error type, ACL permissions, schema, mount, and latency |

The system-status read APIs above usually allow unauthenticated access without a Vault token; network/TLS policies must still protect them. `/sys/health` may not work as expected through namespaces or misconfigured reverse proxies. Keep per-node endpoints when diagnosing; health through a load balancer only shows that **one path** is currently serving.

### 3.2. Default Status Codes of `/sys/health`

| HTTP Code | Default Health State | Operational Hint |
| --- | --- | --- |
| **200** | Active, initialized, unsealed | Capable of accepting requests at the node level; does not prove policies/secret engines work |
| **429** | Standby | Do not immediately assume rate limiting; check HA forwarding |
| **472** | DR secondary | Use only according to an approved DR architecture |
| **473** | Performance standby | Suitable for select read flows depending on topology |
| **474** | Standby unable to reach active | HA incident alert; do not assume healthy forwarding |
| **501** | Uninitialized | Check provisioning/storage; do not auto-initialize |
| **503** | Sealed | Follow seal/Auto Unseal runbook |
| **530** | Removed node | Remove from serving pool; check membership state |

These codes are the **health endpoint defaults**. Query parameters such as `standbyok=true`, `perfstandbyok=true`, and `activecode`/`standbycode`/`sealedcode`... can **change the status code the endpoint returns**; they do not change the node's actual role. Therefore, dashboards and load balancers must know the exact probe URL in use.

**Do not infer business API errors from health codes:** `429` on `/sys/health` usually means standby, whereas `429` on another API can relate to quota/rate limiting. Similarly, `503` on `/sys/health` usually means sealed; a `503` from a proxy or a KV command can have other causes. To classify reliably, combine **endpoint + method + status + error type + node health**.

### 3.3. Non-Mutating Diagnostic Commands

Use a test Vault address or an authorized monitoring endpoint; TLS CA must be trusted:

~~~bash
# VAULT_ADDR is configured to the HTTPS URL of the node to inspect.
# Never add -k or --insecure to bypass TLS errors.
curl -sS -i "$VAULT_ADDR/v1/sys/health"

curl -sS "$VAULT_ADDR/v1/sys/init" \
  | jq '{initialized}'

curl -sS "$VAULT_ADDR/v1/sys/seal-status" \
  | jq '{initialized, sealed, type, progress, storage_type}'

# Health with default status codes (HTTP status only), without swallowing non-2xx.
curl -sS -o /dev/null -w 'health_http=%{http_code}\n' \
  "$VAULT_ADDR/v1/sys/health"
~~~

Do not use `curl --fail` when you need to read `429/501/503` alongside the body during investigation; `curl -sS -i` shows the full HTTP status. Some environments use `VAULT_NAMESPACE` or special ingress: verify the client targets the right node/cluster/root namespace. If health returns 200 while the application receives 403 on `secret/data/...`, check **token, Vault ACL, KV mount, namespace**; retries cannot fix permission errors.

### 3.4. Error-Handling Decision Tree

~~~mermaid
flowchart TD
    A[Spring Vault call fails] --> B{HTTP response from Vault?}
    B -->|No| C[Check DNS, TLS, timeout, LB, network; state UNKNOWN]
    B -->|Yes| D{Config/permission error 400, 403, 404?}
    D -->|Yes| E[Check token, policy, mount, request, and schema; no blind retry]
    D -->|No| F[Read health/init/seal via observability channel]
    F --> G{initialized=false?}
    G -->|Yes| H[Report provisioning/storage error; do not call init]
    G -->|No| I{sealed=true?}
    I -->|Yes| J[Seal / Auto Unseal incident; fail closed or degraded]
    I -->|No| K{Failover / HA degraded?}
    K -->|Yes| L[Wait bounded backoff; retry only safe tasks]
    K -->|No| M[Check secret engine, quota, proxy, and application]
~~~

**UNKNOWN** is a valid state: when network connectivity drops or TLS handshake fails, the client **has no evidence** whether Vault is sealed or uninitialized. Never turn every exception into `initialized=false` or fabricate a "Vault is sealed" message.

## 4. Application Behavior When Vault Is Sealed

### 4.1. At Startup

If the application needs keys/tokens/credentials to serve core functionality, missing secrets due to a sealed Vault should leave **readiness unmet** or terminate startup with a controlled error. The design should:

1. Enforce `connect timeout`, `read timeout`, and an **overall deadline** for the secret-loading phase.
2. Perform short retries with backoff/jitter when errors may be transient, without waiting indefinitely.
3. Refuse traffic depending on secrets until required values are loaded and validated.
4. Alert operations about the sealed Vault state along with endpoint/node info and timestamp, without attaching tokens/secrets.
5. Once Vault is unsealed and the workload still holds a valid identity, re-read secrets according to the application lifecycle.

For example: if the payment API needs a key from KV while a reporting job does not, allow the reporting job to start independently; do not let a Vault failure on an optional branch crash-loop the entire deployment.

### 4.2. While Serving Traffic

If certain KV secrets were already loaded and **remain valid under policy**, a request that does not need Vault at that moment can continue running. However, never default to infinite caching:

- **Static KV**: you may consider stale-if-error within age bounds and allowed rotation/revocation policies.
- **Dynamic database credentials**: have a `lease_duration` and can be revoked; caching cannot extend the credential's login validity.
- **Vault token**: tokens/sessions require independent renewal or re-login; an expired TTL cannot be "extended" via KV cache.
- **Transit**: if the design requires Vault for encrypt/decrypt, no new cryptographic operations are possible while Vault is sealed; never export master keys into the JVM as a fallback.
- **PKI/TLS**: already-installed certificates and private keys can continue functioning until revoked/expired depending on validation mechanisms, but re-issuance must be possible before `notAfter`.

An application can remain **liveness-healthy** while Vault-dependent features lose **readiness** or report degraded status. Do not tie liveness directly to a Vault request and cause mass pod restarts during every seal incident.

### 4.3. What Not to Do

- Never call `POST /sys/unseal`/`PUT /sys/seal` from the business layer.
- Never log unseal keys, recovery keys, private keys, dynamic passwords, or Vault session tokens for "debugging".
- Never switch automatically to another Vault cluster with non-equivalent data/policies without an approved DR/failover design.
- Never treat 503 as a reason to re-initialize Vault, wipe tokens, or purge valid caches.
- Never keep network requests hanging indefinitely waiting for an administrator to finish unsealing.

## 5. Behavior When Vault Is Uninitialized

### 5.1. Why This Is Usually a Provisioning Incident

`initialized=false` is not an ordinary "login failure". It indicates Vault finds no initialized data on the backend storage visible to that node. On a previously running production cluster, inspect these possibilities:

| Symptom | Causes Worth Checking | Owner |
| --- | --- | --- |
| New node returns `initialized=false` | Pointing at wrong storage backend, wrong persistent volume/cluster | Platform/Vault admin |
| All nodes report uninitialized after restart | Storage replaced, wrong data path config, backend incident | Platform/Vault admin |
| One endpoint returns 501, VIP returns 200 | LB routing across different clusters/nodes, misconfigured route | Platform/network |
| `sys/init` disagrees with dashboard | Wrong address, namespace, reverse proxy, monitoring cache | Platform/observability |
| 403 on secret call while `init=true` | Auth/ACL/mount error, **unrelated** to initialization | Application/platform |

**Do not self-recover by initializing** storage that may be wrong: doing so does not restore old data, does not fix a wrong endpoint, and can create a completely separate Vault causing confusion. For a brand-new installation, operations must perform provisioning, protect key material, and execute bootstrap steps per Vault documentation.

### 5.2. Java Workload Reaction

The application has only two responsibilities:

1. **Fail closed / unready** for secret-dependent features, with clear domain error codes and monitoring signals.
2. **Retry boundedly** only if confirmed to be a fresh deployment waiting for a platform-executed initialization workflow; bound deployment wait time and never invoke initialize directly.

In an environment that was previously healthy, an `initialized=false` alert should take higher priority than a single timeout because it may mean the application is pointing at the **wrong Vault**. Verify hostname, cluster ID, and storage via operations channels before granting data access.

## 6. Behavior During Vault HA Leader Change

### 6.1. What Can Happen During Role Transitions?

Observable behaviors depend on topology:

- Requests sent to a standby are **forwarded** to the active node; the client may be unaware another node handled it.
- A standby node responds with a redirect to the active `api_addr`; the HTTP client must handle TLS and destination validation properly.
- The old active leaves the cluster or drops connections mid-request; the client receives a timeout or connection reset without knowing whether the request executed.
- Node health shifts rapidly between active, standby, and HA degraded; health endpoints may emit `429`/`474` while data APIs return different codes.
- Tokens issued before failover can remain valid after failover if backend state is consistent, yet a token near TTL or a lease expired during the outage still requires renewal, re-auth, or rotation.

**Do not assume a leader switch invalidates tokens.** Nor assume every failed request means the server did not process it: timeouts occurring **after** Vault has already generated a SecretID, certificate, or credential are a classic case.

### 6.2. Using an Appropriate HA Endpoint

For Spring Vault, the configured client URL should be an **HA-supported endpoint**, such as an internal Vault load balancer/ingress or a multi-node connection mechanism supported by the library and operations. The endpoint needs:

- Valid TLS matching the configured hostname; the client trusts the CA serving that endpoint.
- Health probes aligned with the routing strategy: active-only, standby forwarding, or performance standby where appropriate.
- Clear timeout, connection draining, and leader-refresh rules; never keep `removed` nodes in the pool.
- Ability to route to the new active during failover, while never routing to a DR secondary before DR activation.
- Consistent namespaces, mounts, tenancy, and security domains across nodes.
- Explicit redirect policy: follow only **approved** `api_addr` targets, never forward `X-Vault-Token` to hosts dictated by untrusted responses.

A standby node returning **429 on `sys/health`** can be completely valid for a pool configured for forwarding; to return 200 on health, pass `?standbyok=true`. However, this flag only **changes how the probe reports status**—it does not make a standby active or fix broken forwarding. For performance standbys, the corresponding parameter is `perfstandbyok=true`, and you must know which request types it can serve.

### 6.3. Preventing a "Retry Storm"

During leader failover, hundreds of pods failing simultaneously and retrying immediately can create a traffic spike right as Vault recovers. Combine:

- **Exponential backoff + jitter** so instances do not retry in lockstep.
- **Attempt/total-duration caps** per request and concurrency limits.
- **Circuit breakers** on Vault-dependent services to stop hammering a persistently failing endpoint, probing again after a controlled open interval.
- **Single-flight** cache refreshes so concurrent requests inside a pod share one reload when cache expires.
- Staggered async startup requests, spread-out job schedules, and readiness gating to shed traffic when unready.
- Where HTTP `Retry-After` applies in specific contexts, honor it strictly per endpoint and policy without overriding overall system deadlines.

Backoff coordinates recovery for **recoverable errors**; it never fixes `403 permission denied`, `404 missing key`, or `400 invalid schema`.

## 7. Retry Policy Matrix by Error Type and Operation Type

### 7.1. Classify the Error First

| Signal on Actual Request | Conservative Interpretation | Automatic Retry? |
| --- | --- | --- |
| DNS error / connect timeout / connection reset | Network/LB glitch or failover; unknown whether server processed | **Conditional** on operation repeatability |
| TLS handshake failure due to wrong CA/hostname | Invalid trust configuration or certificate | **No**; fix TLS/endpoint |
| HTTP 400 | Invalid input/role/path/format | **No**, unless proven transient |
| HTTP 401/403 | Invalid/expired token or missing ACL | **No** with the same credentials; re-auth only if token expired and cause confirmed |
| HTTP 404 | Wrong path/mount, missing KV entry or version | **No**; inspect target entity |
| HTTP 429 from a **business API** | May indicate quota/rate limit; health 429 means standby | Bounded retry only per endpoint contract |
| HTTP 500/502/503/504 from a business API | Temporary server/proxy failure, sealed, or failover | Bounded retry only if operation is safe |
| `/sys/health` 501 | Uninitialized | Do not infinite-loop retry; alert provisioning |
| `/sys/health` 503 | Sealed | Observe, wait for operations remediation; bounded checks only |
| `/sys/health` 474/530 | HA unhealthy/removed | Fix routing or wait for cluster; do not route to unhealthy node |

In Spring Vault, an HTTP failure may be represented by exceptions from Spring Web or Spring Vault depending on version and client layer. **Do not hardcode assumptions from exception class names alone**; when classifying HTTP codes, walk the cause chain, inspect the error handler configuration, and correlate with health probes. Never parse error message strings containing sensitive data to guess Vault state.

### 7.2. Repeatable Operations vs. State-Creating Operations

This is the most critical decision when a request was sent and the client never received a response:

| API or Task | Consequence of Calling Again | Policy on Timeout / HA Failover |
| --- | --- | --- |
| **KV v2 GET** `secret/data/...` | Re-reads data without creating new secrets | Bounded retry allowed; re-check consistency/version when needed |
| **Transit decrypt** | Typically a read/decrypt operation; same ciphertext/context yields corresponding plaintext | Bounded retry allowed; protect plaintext/logs |
| **Transit encrypt** | May produce different ciphertext due to fresh IV/nonce even for identical plaintext | Retry only if business transaction is uncommitted and downstream idempotency is controlled |
| **KV v2 write** | Writes a new version, causing side effects | No blind retry; use **CAS** and read back version/content to reconcile after timeout |
| **Database dynamic credentials** `database/creds/...` | May create a new account/lease each time | Avoid blind retries; enforce quotas, audits, and cleanup |
| **PKI issue** `pki/issue/:role` | May issue a new certificate + private key with a new serial | No blind retry; if response was lost, do not assume the private key can be recovered |
| **AppRole SecretID issue** | May create a new SecretID | No blind retry; use issuance/revocation workflows and audit reconciliation |
| **Token create** | May create a new token | No blind retry; track accessor/issuance workflow |
| **Lease renew/revoke** | Mutates secret lifecycle | Check current state/TTL before retrying per policy |
| **Response wrapping unwrap** | Single-use token; first call may have consumed it | **No blind retry** with the same token after timeout; verify delivery workflow |

**Idempotency** means repeated calls cause no unintended effects. An HTTP method that looks "read-only" can still mutate state in Vault: dynamic credential endpoints often use HTTP GET, yet reading **creates a new credential and lease**. Never infer "GET is always safe to retry" from the HTTP method.

### 7.3. Example: Why Retrying PKI Issuance Can Be Dangerous

1. `orders-api` requests `pki/issue/orders-role`.
2. Vault generates a key pair, signs certificate serial A, and sends the response.
3. The connection drops before the client receives the private key.
4. The client auto-retries; Vault generates certificate B, private key B, and serial B.
5. The application only has B; A may still exist in the PKI system and require tracking/revocation per policy.

If such a request genuinely needs retry across ambiguous network failures, design an **issuance workflow with business identifiers**, auditing, timeouts, attempt caps, cleanup, and duplicate-issuance handling; never install a global retry interceptor over all `VaultOperations`.

## 8. Java Pattern: Reading KV v2 with Bounded Retries and Error Classification

The example uses **Java 17+, Spring Vault, and Spring Web**; `VaultOperations` is preconfigured with TLS, workload authentication, and appropriate timeouts. It reads only **KV v2** at an allowlisted path. The code isolates retry logic to a safe operation instead of attaching a blanket interceptor to every endpoint.

### 8.1. Business Data Reader with Structural Validation

~~~java
import java.util.Map;
import java.util.Objects;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

public final class OrdersConfigReader {

    private static final String PATH = "secret/data/orders/config";
    private final VaultOperations vault;

    public OrdersConfigReader(VaultOperations vault) {
        this.vault = Objects.requireNonNull(vault);
    }

    public OrdersConfig readFresh() {
        VaultResponse response = vault.read(PATH);

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Orders KV configuration missing");
        }

        Object nested = response.getData().get("data");
        if (!(nested instanceof Map<?, ?> values)) {
            throw new IllegalStateException("Invalid KV v2 response shape");
        }

        Object region = values.get("region");
        if (!(region instanceof String text) || text.isBlank()) {
            throw new IllegalStateException("Invalid orders.region");
        }

        return new OrdersConfig(text);
    }

    public record OrdersConfig(String region) {}
}
~~~

`VaultResponse.getData()` on `secret/data/...` typically contains a map holding `data` (the key/value pairs) and `metadata` (KV v2 version info), so the application must call `.get("data")`. The example uses a non-sensitive dummy `region` for readability; if real payloads include passwords/API keys, keep them out of record `toString()`, exceptions, and HTTP responses.

**A missing path or invalid schema is not a transient failure.** The reader throws `IllegalStateException` intentionally so callers treat it as a data/configuration error, separate from retryable network errors.

### 8.2. Retrying Up to Three Times, Only on Confirmed Transient Errors

~~~java
import java.net.ConnectException;
import java.net.SocketException;
import java.net.SocketTimeoutException;
import java.util.concurrent.ThreadLocalRandom;

import javax.net.ssl.SSLException;

import org.springframework.web.client.RestClientResponseException;

public final class RetryingOrdersConfigReader {

    private final OrdersConfigReader delegate;

    public RetryingOrdersConfigReader(OrdersConfigReader delegate) {
        this.delegate = delegate;
    }

    public OrdersConfigReader.OrdersConfig read() {
        for (int attempt = 1; attempt <= 3; attempt++) {
            try {
                return delegate.readFresh();
            } catch (RuntimeException failure) {
                if (attempt == 3 || !isRetryable(failure)) {
                    throw failure;
                }

                long baseMillis = 100L << (attempt - 1);
                long jitterMillis =
                        ThreadLocalRandom.current().nextLong(20L, 101L);
                try {
                    Thread.sleep(baseMillis + jitterMillis);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(
                            "Interrupted while retrying Vault read",
                            interrupted);
                }
            }
        }

        throw new IllegalStateException("Unreachable");
    }

    private static boolean isRetryable(Throwable failure) {
        // TLS identity/trust mismatches require fixing config, not retrying.
        for (Throwable cause = failure;
             cause != null; cause = cause.getCause()) {
            if (cause instanceof SSLException) {
                return false;
            }
        }

        for (Throwable cause = failure;
             cause != null; cause = cause.getCause()) {
            if (cause instanceof RestClientResponseException httpError) {
                int status = httpError.getStatusCode().value();
                return status == 429
                        || status == 502
                        || status == 503
                        || status == 504;
            }
            if (cause instanceof ConnectException
                    || cause instanceof SocketTimeoutException
                    || cause instanceof SocketException) {
                return true;
            }
        }
        return false;
    }
}
~~~

**Intentional limitations of this example:**

- Retries at most **three total attempts** with backoff/jitter; wraps only a **KV read** confirmed safe to repeat. Never reuse this wrapper for PKI issuance, database credentials, or unwrap calls.
- Classifies HTTP `429/502/503/504` on **business APIs**, rather than calling `/sys/health` and treating 429 as rate limiting. Under strict quota limits, inspect `Retry-After` and budgets instead of retrying immediately.
- Depending on the Spring Vault version, HTTP errors may be wrapped in `VaultException` or another exception without preserving `RestClientResponseException` in the cause chain. Unrecognized errors are **not retried** in this example; tailor the classifier to the exact exception types observed and tested in your version.
- The example uses `Thread.sleep` to illustrate backoff on a synchronous thread. For high-throughput applications, pick an appropriate resilience/scheduler library and **never block an event-loop** in a reactive stack.
- You must configure **connect/read timeouts on the HTTP client**; three attempts alone do not enforce an overall deadline. If a single request waits 30 seconds, three attempts will blow past your SLO.
- Vault paths and identities are statically configured; never accept raw paths from users. Never serialize exceptions containing request headers or secrets.

You can use **Spring Retry**, **Resilience4j**, or an equivalent library to implement retry policies and circuit breakers with metrics, while still binding **which APIs may retry** to each specific operation.

### 8.3. Separating Vault Errors from Application Errors

For a payment API depending on KV, the service layer can map exceptions into a safe application outcome:

~~~java
public enum SecretAvailability {
    READY,
    TEMPORARILY_UNAVAILABLE,
    CONFIGURATION_ERROR
}
~~~

- `READY`: secret read and validated; consumers may proceed.
- `TEMPORARILY_UNAVAILABLE`: network error, 503, or failover in progress; secret-dependent features can return a temporary error (e.g., application HTTP 503) and emit degraded metrics.
- `CONFIGURATION_ERROR`: 403, missing path, or invalid schema; requires config/permission remediation, no infinite retries.

This is an **illustrative application enum**, not a built-in Spring Vault type. For sensitive workloads, user-facing responses should state only that the service is temporarily unavailable along with a safe correlation ID; token/policy/mount details belong strictly in access-controlled monitoring systems.

## 9. Probing Node State in Java While Preserving Non-2xx HTTP Codes

`VaultOperations.opsForSys().isInitialized()` and `getUnsealStatus()` are useful for reading initialized/sealed information. `opsForSys().health()` can also return `VaultHealth` in appropriate states. However, when you need to distinguish **429/472/473/474/501/503/530**, an HTTP client with an error handler converts non-2xx responses into exceptions before JSON mapping.

A read-only probe using the JDK HTTP client preserves raw status codes and requires no root token:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class VaultNodeHealthProbe {

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    // nodeBaseUri is statically configured/allowlisted, using a valid HTTPS CA.
    public ProbeResult probe(URI nodeBaseUri)
            throws IOException, InterruptedException {

        URI target = nodeBaseUri.resolve("/v1/sys/health");
        HttpRequest request = HttpRequest.newBuilder(target)
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

        HttpResponse<Void> response = client.send(
                request,
                HttpResponse.BodyHandlers.discarding());

        int status = response.statusCode();
        NodeState state = switch (status) {
            case 200 -> NodeState.ACTIVE;
            case 429 -> NodeState.STANDBY;
            case 472 -> NodeState.DR_SECONDARY;
            case 473 -> NodeState.PERFORMANCE_STANDBY;
            case 474 -> NodeState.HA_UNHEALTHY;
            case 501 -> NodeState.UNINITIALIZED;
            case 503 -> NodeState.SEALED;
            case 530 -> NodeState.REMOVED;
            default -> NodeState.UNKNOWN;
        };
        return new ProbeResult(status, state);
    }

    public enum NodeState {
        ACTIVE, STANDBY, PERFORMANCE_STANDBY, DR_SECONDARY,
        HA_UNHEALTHY, UNINITIALIZED, SEALED, REMOVED, UNKNOWN
    }

    public record ProbeResult(int httpCode, NodeState state) {}
}
~~~

**Conditions of use:**

- Probes the **default health URL**; if `standbyok=true` or HTTP code overrides are enabled, adjust the classifier or parse the JSON body.
- `nodeBaseUri` must come from trusted configuration to prevent SSRF; hostname/TLS must be verified. For internal CAs, configure the Java truststore or `SSLContext` per policy; never disable certificate verification.
- `HttpClient` only observes node status. Even when `ACTIVE`, a `VaultOperations.read()` call can still fail with `403` or a timeout due to tokens, policies, or networking.
- If the health request **fails at the TCP/TLS layer** and throws `IOException`, callers must map it to **UNKNOWN** and record error type/latency rather than fabricating `SEALED`. If interrupted, preserve the interrupt flag in the orchestration layer.
- A `200` from a load balancer may come from a different node than the one failing for the application. To investigate failover, probe **each node** via its named internal address.
- `GET /sys/init` and `GET /sys/seal-status` cross-verify both states; use `VaultSysOperations` or dedicated HTTP calls to inspect JSON when needed.

This probe does not unseal, initialize, mount engines, or alter policies.

## 10. Readiness, Liveness, and Circuit Breakers When Vault Is Unavailable

### 10.1. Layering Signals

| Layer | Question Answered | Recommended Strategy |
| --- | --- | --- |
| **Vault node health** | Is the node sealed, uninitialized, active, standby, or HA degraded? | Probe per node, preserve default codes, route by topology |
| **Vault client reachability** | Can the application's configured endpoint be reached? | Track TLS, timeouts, DNS, latency, and HTTP codes |
| **Application readiness** | Does the application hold valid secrets/leases to serve requests? | Base on **ability to serve critical features** and valid cache policies |
| **Application liveness** | Is the JVM/process still running normally? | Do not restart the JVM over a transient Vault outage |
| **Business operation** | Did KV/Transit/PKI/DB credential calls succeed? | Separate metrics per API type and actual outcome |

A service can be **live yet unready**: a sealed Vault prevents loading keys needed to serve payments. If tokens/secrets are cached and still valid per policy, the service may remain ready for requests that do not require Vault interaction, while not promising new Transit/PKI operations.

### 10.2. Circuit Breaker

A circuit breaker limits request pressure against Vault during sustained failures, for example:

~~~text
CLOSED   -- consecutive failures exceed threshold --> OPEN
  ^                                                   |
  |                                                   | after open wait interval
  +--- success from HALF_OPEN <--- HALF_OPEN ---------+
                   |
         continued failure --> OPEN
~~~

- **Closed**: normal requests, tracking real errors.
- **Open**: fast-fail requests likely to fail with a temporary error instead of sending them.
- **Half-open**: allow a small probe volume to check whether the backend has recovered.

Configure separate circuit breakers for KV reads, Transit, certificate issuance, and lease operations because retry/idempotency rules differ. **Never use a circuit breaker to hide 403 or wrong KV paths**: those are configuration errors that must be fixed. Never turn half-open probes into hundreds of dynamic credential issuance calls.

### 10.3. Handling Vault Recovery

When the cluster returns to active/unsealed:

1. Confirm the actual endpoint, TLS connectivity, and auth work.
2. Check whether session tokens remain valid; re-authenticate if needed, **without assuming all existing tokens were lost**.
3. For dynamic credentials, check whether leases remain valid or need renewal/rotation; refresh connection pools before serving.
4. For KV, reload per TTL/version/invalidation rules and validate schema; if stale cache exceeded its allowed window, stop using it.
5. For PKI, re-issue identities if certificates are near expiration or private keys were lost; verify the full CA chain.
6. For Transit, resume normal operations; never move key material into the application.
7. Close the circuit breaker based on real outcomes, ramp traffic gradually, and cap concurrency right after backend recovery.

Recovery of the health endpoint **does not automatically prove** leases, tokens, or secrets are still valid. Consumers must verify their own lifecycles.

## 11. Monitoring, Alerting, and Runbook

### 11.1. Safe Metrics and Logs

| Signal | Purpose | Notes |
| --- | --- | --- |
| `vault_health_code{node}` | Classify active/standby/sealed/uninitialized/removed | Never label with secret paths or tokens |
| `vault_read_error_total{category}` | Separate 403/404/timeout/5xx/TLS | Bounded-cardinality category labels |
| `vault_request_duration_seconds` | Track latency across failover and recovery | Never log payloads or raw URLs containing PII |
| `vault_retry_attempts_total{operation}` | Track retry storms and success rates | Classify by operation `kv_read`, `transit_encrypt`, etc. |
| `vault_circuit_breaker_state` | Show when the app is shedding Vault calls | Contains no secret data |
| `vault_token_time_to_expiry` | Detect session tokens nearing expiration | Never emit tokens |
| `vault_lease_remaining_seconds` | Detect dynamic credentials needing renewal/rotation | Never emit usernames/passwords |

Diagnostic logs should include a **correlation ID**, system name, node role if known, operation type, sanitized HTTP code, attempt count, and duration. Never log `X-Vault-Token`, AppRole SecretID, response bodies containing private keys, Transit plaintext, database passwords, or unseal/recovery keys.

Alerts should distinguish:

- **Cluster-wide sealed/uninitialized**: prioritize infrastructure and Vault operational procedures.
- **One standby transitioning roles while forwarding works**: may be normal HA churn; keep monitoring.
- **Node health 474 or removed 530**: investigate routing and active reachability.
- **Spike in 403s**: inspect auth/policy/tokens before concluding Vault is sealed.
- **Rising retry attempts, rising latency, brief 5xx**: possible leader switch or overload.

### 11.2. Runbook for On-Call Operations and Application Owners

~~~text
INCIDENT: Vault API calls from the application are failing
  1. Identify Vault URL, namespace, node/LB, HTTP method, and target API.
  2. Check TCP/TLS and reachability; transport failures -> UNKNOWN.
  3. GET /sys/health on the node + GET /sys/init + GET /sys/seal-status.
  4. Uninitialized -> check backend/config; never auto-initialize.
  5. Sealed -> check seal mechanism/KMS/HSM; execute admin runbook.
  6. Standby/HA unhealthy -> check leader, forwarding, LB, routing.
  7. Healthy yet API returns 403/404 -> check workload auth, ACL, mount,
     schema, and secret data.
  8. For each failed operation, verify whether retries are permitted.
  9. On recovery, verify tokens/leases/secrets and ramp traffic gradually.
 10. Reconcile metrics/audits, stripping all secret data from reports.
~~~

**Do not turn status monitoring into operational privileges:** developers deploying ordinary Spring Vault applications do not need permissions to initialize, seal, unseal, rotate root keys, or administer policies.

## 12. Integration Testing and Fault Simulation

Exercises should use an **isolated** dev/test Vault; never trigger seal/unseal or failover on shared clusters. You can run a test Vault container alongside a Spring Vault Java app with restricted tokens/policies to observe real behavior.

### 12.1. Recommended Scenarios

| Scenario | Environment / Action | Verification Target |
| --- | --- | --- |
| Vault initialized, unsealed, active | Dev/test Vault | Health 200; KV v2 read succeeds when authorized |
| Vault sealed | Test instance via admin runbook | Health 503; app classifies sealed, never auto-unseals |
| Vault uninitialized | Fresh test storage | `/sys/init=false`, health 501; app never auto-initializes |
| Network outage | Block traffic in test container or use unreachable test endpoint | UNKNOWN + bounded retry for KV read; never guesses sealed |
| TLS wrong CA | Test with untrusted truststore | TLS fails; **no retry** with same config, never uses insecure mode |
| Missing KV permission | Token with policy omitting `secret/data/...` | 403, no retry; sanitized error message |
| Nonexistent KV path | Intentionally read a path with no data | 404/null per API, no infinite retries |
| HA leader change | Dedicated test HA cluster | LB endpoint switches active; bounded KV read retry succeeds on recovery |
| Standby health 429 | Call standby directly | Not mapped to KV rate limiting |
| `standbyok=true` | Probe standby node | Probe status changes per query, node does not become active |
| Transit encrypt timeout | Simulate lost response after server processing | Observe risk of distinct ciphertext; downstream prevents duplicate commits |
| PKI issue / SecretID issue timeout | Dedicated test role, issuance cap | No blind retry; newly issued artifacts tracked via audit |
| Wrapping token second unwrap | Short-lived test token | First succeeds, second rejected; no automatic retry |
| Dynamic credential lease expires while Vault is down | Test DB with short lease | Never reuse expired credentials; app rotates/re-acquires upon recovery |
| 50 pods/pipelines recovering together | Bounded load test in isolated environment | Retries use jitter, avoiding request cascades exceeding budget |

### 12.2. Unit Tests for Classifier and Retry Logic

Decouple `OrdersConfigReader` from `RetryingOrdersConfigReader` for controllable unit testing. You can inject a `Supplier<OrdersConfig>` or `Callable<OrdersConfig>` into the retry wrapper, and use a fake clock/scheduler in production-grade versions instead of real sleeps. Key assertions:

1. Succeeds on first read → **1** Vault call.
2. Connect timeout twice then succeeds → at most **3** Vault calls; no raw exception leaked to external APIs.
3. `403`, `404`, or invalid schema → only **1** call, no automatic retry.
4. TLS trust failure → no retry, error classified safely.
5. Fails after 3 retries → returns temporary error and updates metrics/circuit breaker per policy.
6. Interrupted during backoff → preserves interrupted flag, never swallows error.
7. Operations issuing PKI/SecretID/dynamic credentials → KV retry wrapper is **not** applied.
8. Health 429 → classified as standby, does not trigger rate-limiting policy of business APIs.

A test that merely "mocks `VaultOperations.read` returning a String" does not prove failover resilience. Integration tests must verify real HTTP/TLS/error handlers, request forwarding, and how Spring Vault maps exceptions. Avoid long retry loops or generating numerous dynamic secrets in tests without cleanup.

## 13. Common Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "Health 200 means any secret read will succeed." | Health reflects node status only; ACLs, tokens, mounts, and leases can still fail. |
| "Health 429 means Vault is rate-limited." | On default `/sys/health`, 429 means **standby**; other APIs may use 429 for quotas. |
| "When a node is sealed, the app should send unseal keys." | Unsealing belongs to Vault administration workflows, not business applications. |
| "Vault uninitialized means AppRole is missing; just re-init." | Initialized describes underlying storage state; re-initializing can create a separate dataset. |
| "Retrying 3 times is always safe." | For PKI issue, dynamic creds, SecretID, and unwrap, retries can cause side effects or consume tokens. |
| "Setting `standbyok=true` turns a node into active." | It only adjusts the HTTP health status conditionally; it does not change roles or fix forwarding. |
| "A timeout proves the server never processed the request." | Timeouts can occur after server completion, especially for secret-issuing operations. |
| "Once Vault unseals, leases and session tokens are automatically valid." | TTL/expiration/revocation still apply and must be re-verified. |
| "Restarting pods continuously helps Vault recover." | It increases load, triggers retry storms, and degrades application availability. |
| "A healthy VIP URL proves every node is healthy." | A VIP only proves the selected path; per-node health and cluster metrics are needed. |

## 14. Production Readiness Checklist

- [ ] Client uses an approved HA Vault endpoint, valid TLS/CA, and never forwards tokens to untrusted redirect hosts.
- [ ] Distinguishes network/TLS failures (UNKNOWN), ACL/schema errors, sealed, uninitialized, and HA failover.
- [ ] Knows default `/sys/health` status codes: 200/429/472/473/474/501/503/530.
- [ ] Does not confuse health codes with status codes of specific KV/Transit/PKI commands.
- [ ] Uses `GET/HEAD` for health and `GET` for init/seal-status; application never calls initialize/seal/unseal.
- [ ] KV reads enforce connect/read timeouts, bounded retry/backoff/jitter, and overall deadlines.
- [ ] Retry policies are bound per **operation**, never applied globally to secret-issuing APIs.
- [ ] Idempotency/reconciliation plan exists for timeouts after KV writes, PKI issue, SecretID issue, or dynamic credentials.
- [ ] JVM liveness does not depend on a single Vault call; readiness reflects ability to serve core features.
- [ ] Circuit breakers and caches follow approved secret/lease/rotation policies.
- [ ] After Vault recovers, the app validates tokens, leases, caches, and certificates before reopening traffic.
- [ ] Monitors per-node health and client endpoints; metrics never contain tokens, passwords, or sensitive tenant paths.
- [ ] Tested 403/404, TLS failures, sealed, uninitialized, failover, timeouts, and non-idempotent operations.
- [ ] Runbook defines clear boundaries among application owners, platform operators, Vault admins, and security teams.

## References

- HashiCorp, [System health API](https://developer.hashicorp.com/vault/api-docs/system/health) — active/standby/DR states, HTTP codes, and query parameters.
- HashiCorp, [Initialization status API](https://developer.hashicorp.com/vault/api-docs/system/init) — distinguishing status checks from initialization.
- HashiCorp, [Seal status API](https://developer.hashicorp.com/vault/api-docs/system/seal-status) — `initialized`, `sealed`, `type`, `progress`.
- HashiCorp, [Vault High Availability](https://developer.hashicorp.com/vault/docs/concepts/ha) and [Request Forwarding](https://developer.hashicorp.com/vault/docs/concepts/ha#request-forwarding) — leader/standby roles and request routing.
- HashiCorp, [Vault Seal/Unseal](https://developer.hashicorp.com/vault/docs/concepts/seal) — Shamir and Auto Unseal.
- HashiCorp, [Lease, Renew and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease) — dynamic secret lifecycles independent of node health.
- Spring Vault, [`VaultOperations` API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html) and [`VaultTemplate` API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html) — Java client and KV calls.
- Spring Vault, [`VaultSysOperations` API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultSysOperations.html) — `health()`, `isInitialized()`, `getUnsealStatus()`.
- Spring Vault, [`SecretLeaseContainer` API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html) — lease management and credential events.
