# Verifying Configuration When Changing HTTP Clients or Upgrading Versions

## 1. Why Can Changing the HTTP Client Alter Spring Vault Behavior?

In a Java application, **Spring Vault** is the integration layer enabling `VaultTemplate` to call HashiCorp Vault for workload authentication, reading KV secrets, using Transit, PKI, and managing tokens/leases. Beneath that API sits the **HTTP transport**, responsible for TCP connections, TLS, proxies, timeouts, connection pools, redirects, and HTTP headers.

When switching from a JDK-based HTTP client to Apache HttpClient, swapping `ClientHttpRequestFactory`, or upgrading Spring Boot/Spring Framework/Spring Vault, calling code like:

```java
var response = vaultTemplate.read("secret/data/app/config");
```

may stay unchanged, yet **the conditions required for the request to succeed have changed**. For example, the app might suddenly fail to trust the internal CA, bypass the egress proxy, wait longer on the pool, drop `X-Vault-Namespace`, use a different auth configuration, or fail to recover connections after a Vault HA node switch.

The goal of verification is proving **observable behavioral equivalence** before and after the change, not merely proving the application compiles.

### Layers to Verify

| Layer | Typical Components | Risk When Changing Clients / Upgrading |
| --- | --- | --- |
| Vault API | `VaultTemplate`, `VaultOperations`, KV v1/v2 operations | Paths, serialization, exceptions, or methods may change. |
| HTTP integration | `RestTemplate`, request factory, HTTP interceptors | Dropped headers, altered URI construction, or response handling changes. |
| HTTP transport | JDK client, Apache HttpClient, Jetty/Reactor Netty where used | Timeouts, pooling, retries, redirects, and proxies behave differently. |
| TLS | SSL context, truststore, hostname verification, mTLS keystore | Untrusted CA, SAN mismatch, or client certificate not selected. |
| Vault auth/session | Kubernetes, AppRole, token, cert auth; session manager | Login/renewal uses another client; failures surface only after TTL expires. |
| Infrastructure | Vault HA, ingress, forward proxy, service mesh | Routing, health checks, idle timeouts, or redirects behave differently. |

Never assume two configurations with the same **property name** carry identical semantics across every version.

## 2. Start with a Pre-Change Inventory

Before bumping dependencies or swapping request factories, document the running application's actual state. A minimum inventory should record:

1. **Versions:** JDK, Spring Boot, Spring Framework, Spring Vault, Spring Cloud Vault if used, HTTP client, and dependency management/BOM.
2. **Integration style:** manually constructed `VaultTemplate` or Spring Cloud Vault auto-configuration; whether `spring.config.import: "vault://"` is enabled.
3. **Endpoint:** `https://...`, port, DNS name, namespace (if supported by Vault Enterprise/HCP), and path through ingress/LB.
4. **Actual HTTP transport:** concrete class of `ClientHttpRequestFactory` and underlying HTTP client; whether separate transports handle login, operations, and renewal.
5. **TLS:** CA/truststore source, client keystore if mTLS is required, hostname verification, and protocol/cipher policy.
6. **Proxy:** direct or forward proxy, proxy authentication, bypass/no-proxy rules, and TLS termination at gateways.
7. **Timeouts/pool:** connect, read/response, pool acquire wait, TTL/idle eviction, and overall business deadline.
8. **Authentication:** Kubernetes/AppRole/token/cert, auth mount path, session lifecycle, and corresponding roles/policies.
9. **Baseline metrics:** p50/p95/p99 latency, login errors, `403`/`404`, timeouts, pool pending counts, and renewal success rate.

### Sample Baseline Table

| Field | Before Change | After Change | How to Prove |
| --- | --- | --- | --- |
| Vault URI | `https://vault.example.internal:8200` | Must stay fixed or change deliberately | Log endpoint with sensitive details redacted. |
| Client/transport | e.g., JDK URLConnection | e.g., Apache HttpClient 5 | Inspect runtime beans and dependency tree. |
| TLS trust | Internal CA | Same approved trust anchor | Handshake against valid and untrusted-CA certs. |
| Namespace | `engineering/payments` | No unintended change | Capture `X-Vault-Namespace` on HTTP mock. |
| Auth method | Kubernetes | Keep identical or separate migration | Login and token lookup with test role. |
| Connect/read timeouts | Measured values | Equivalent semantics | Network fault injection. |
| Pool limits | Actual numbers | Numbers accounting for replicas | Concurrency/load tests. |

If you do not know **which client is actually running**, do not guess from dependencies in the build file. An app can have Apache HttpClient on the classpath while still using another request factory, or run **two clients** because bootstrap config loading and business beans configure transports separately.

## 3. Check the Version Compatibility Matrix

Major version bumps change **API contracts and dependencies**, not just version numbers:

| Scenario | What to Cross-Check | Do Not Assume |
| --- | --- | --- |
| Spring Framework 5.x → 6.x | Required Java version, compatible HTTP request factories and client libraries | Apache HttpClient 4 and 5 are drop-in replacements via import changes. |
| Apache HttpClient 4.x → 5.x | `org.apache.http...` vs. `org.apache.hc...` packages, connection manager, and timeout APIs | Constructors, timeout units, and pooling stay unchanged. |
| Spring Boot 2.x → 3.x | BOM, Spring Framework, JDK, and integration libraries | Pinning old Spring Vault/Spring Cloud Vault versions stays safe. |
| Spring Vault core upgrade | Constructors/HTTP client abstractions, exceptions, and session management | Old configs or extension points automatically keep working. |
| Spring Cloud Vault upgrade | Auto-configuration, Config Data, namespace/TLS/auth properties | Custom beans created after startup govern Config Data import. |
| JDK upgrade | Default truststore, TLS algorithms, disabled algorithms, security providers | The same certificate chain is guaranteed to be accepted by the newer JVM. |

**Follow compatible dependency management/BOMs** for your Spring Boot and Spring Cloud release train. Do not upgrade individual artifacts arbitrarily when they are managed as a synchronized suite.

Specifically, **Apache HttpClient 5** uses `org.apache.hc.client5...` and `org.apache.hc.core5...` packages, unlike HttpClient 4. On Spring Framework 6, `HttpComponentsClientHttpRequestFactory` targets Apache HttpClient 5; older snippets written for HttpClient 4 may not compile or behave as expected.

When libraries span multiple minor/patch releases, consult the API of the **exact version pinned in your project**. Never apply a snippet from the latest docs to an older release and assume the migration is complete.

## 4. Verify Which HTTP Transport Is Actually in Use

Spring Vault can be constructed directly with `VaultEndpoint`, `ClientAuthentication`, and `ClientHttpRequestFactory`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

@Configuration(proxyBeanMethods = false)
class VaultJdkTransportConfiguration {
    @Bean
    VaultTemplate vaultTemplate(ClientAuthentication authentication) {
        VaultEndpoint endpoint = new VaultEndpoint();
        endpoint.setScheme("https");
        endpoint.setHost("vault.example.internal");
        endpoint.setPort(8200);

        SimpleClientHttpRequestFactory factory =
                new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(3_000);
        factory.setReadTimeout(10_000);

        return new VaultTemplate(endpoint, authentication, factory);
    }
}
```

This illustrates a transport backed by the JDK HTTP stack. `authentication` is injected by Spring from a **separately configured valid `ClientAuthentication` bean**, never taken from user input. For production, prefer workload authentication and complete TLS setup.

When migrating from `SimpleClientHttpRequestFactory` to Apache HttpClient, verify in practice:

- Did the **`VaultTemplate` bean used by services** actually receive the new factory?
- Do **login and token renewal** requests use the new client/factory, or still the old transport?
- Does Spring Cloud Vault Config Data create its own early client before custom beans exist?
- Were any interceptors/headers, error handlers, converters, or custom SSL contexts lost in the new config?

**Never** swap dependencies alone and assume Spring automatically switches every client in the application to the newly added implementation.

## 5. Example Apache HttpClient 5 Configuration for Spring Vault

This example targets **Spring Framework 6.x + Apache HttpClient 5.x** with a compatible Spring Vault version. It focuses on pooling and timeouts; the workload `ClientAuthentication` is defined in another bean.

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

@Configuration(proxyBeanMethods = false)
public class VaultTransportConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient vaultHttpClient() {
        ConnectionConfig connectionConfig = ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(3))
                .setSocketTimeout(Timeout.ofSeconds(10))
                .setTimeToLive(TimeValue.ofMinutes(5))
                .build();

        PoolingHttpClientConnectionManager pool =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setMaxConnTotal(32)
                        .setMaxConnPerRoute(16)
                        .setDefaultConnectionConfig(connectionConfig)
                        .build();

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(2))
                .setResponseTimeout(Timeout.ofSeconds(10))
                .build();

        return HttpClients.custom()
                .setConnectionManager(pool)
                .setDefaultRequestConfig(requestConfig)
                .evictExpiredConnections()
                .evictIdleConnections(TimeValue.ofSeconds(30))
                .build();
    }

    @Bean
    VaultTemplate vaultTemplate(
            CloseableHttpClient vaultHttpClient,
            ClientAuthentication authentication) {
        VaultEndpoint endpoint = new VaultEndpoint();
        endpoint.setScheme("https");
        endpoint.setHost("vault.example.internal");
        endpoint.setPort(8200);

        HttpComponentsClientHttpRequestFactory requestFactory =
                new HttpComponentsClientHttpRequestFactory(vaultHttpClient);

        return new VaultTemplate(endpoint, authentication, requestFactory);
    }
}
```

Meaning of this example:

1. `maxConnTotal=32` and `maxConnPerRoute=16` are pool **connection ceilings**, not limits on thread counts or total Vault operations across all replicas.
2. `connectionRequestTimeout` caps **waiting for a connection from the pool**; `connectTimeout` covers establishing a new connection.
3. `socketTimeout`/`responseTimeout` follow the semantics of your exact Apache HttpClient 5 API/version and are **not an absolute deadline** for the whole request.
4. Evicting idle and expired connections reduces the risk of reusing sockets already closed by Vault, gateways, or load balancers.
5. `CloseableHttpClient` has a clear bean lifecycle and closes on application shutdown.

These are **illustrative** settings, not universal tuning numbers. For internal CAs, proxies, or mTLS, configure **TLS material and proxies on the project's actual connection manager/HTTP client**. The snippet neither creates a trust-all SSL context nor disables hostname verification.

### 5.1. Common Timeout Migration Pitfalls

| Goal | What to Check on the New HTTP Client | Proof Test |
| --- | --- | --- |
| Waiting for TCP connect | Time units, defaults, and where connect timeout is set | Blackhole TCP / unreachable endpoint. |
| Waiting for data | Which stage starts the read/socket/response timeout | Server accepts connection, delays response. |
| Waiting on pool | Whether a separate pool-acquire timeout exists | Exhaust all connections, then issue another request. |
| Overall deadline | Whether business-layer deadline enforcement exists | Cover DNS, pool wait, retries/backoff, and response. |
| Retries | Whether the client auto-retries any operation by default or policy | Inject resets/timeouts and count emitted requests. |

**3-second connect timeout + 10-second response timeout does not mean requests always finish under 13 seconds.** Pool waits, retries, and other phases can extend total duration.

## 6. Checking TLS, CAs, and mTLS After Switching Transports

A common mistake is swapping transports without carrying over the **SSL context**. Connecting to `https://vault.example.internal:8200` must continue to satisfy all of:

- Server certificate chains to a CA trusted by the new HTTP client.
- Certificate is within validity dates and SAN matches `vault.example.internal`.
- TLS protocol/ciphers are mutually supported by JDK, HTTP client, and listener/gateway.
- If the listener enforces **mTLS**, the new client holds a keystore with `PrivateKeyEntry`, client certificate, and full chain.

Keep the two files distinct:

```text
Truststore (Java trusts server):
  /etc/vault/tls/vault-truststore.p12

Keystore (Java presents identity for mTLS):
  /etc/vault/tls/vault-client.p12
```

These JVM properties apply to **HTTP clients relying on default JSSE configuration**:

```text
-Djavax.net.ssl.trustStore=/etc/vault/tls/vault-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12

-Djavax.net.ssl.keyStore=/etc/vault/tls/vault-client.p12
-Djavax.net.ssl.keyStoreType=PKCS12
```

Supply passwords via your environment's secure mechanism; never place real passwords in command lines, documentation, or Git. **HTTP clients with custom SSL contexts may ignore** these JVM properties. Therefore, when migrating to Apache HttpClient 5 or another client, prove the truststore/keystore is actually loaded rather than merely checking startup flags.

### Minimum TLS Test Matrix

| Scenario | Expected Behavior |
| --- | --- |
| Trusted CA + valid hostname | TLS succeeds; proceed to Vault auth/API checks. |
| Untrusted CA | TLS rejected; no request carrying a token is sent. |
| SAN/hostname mismatch | TLS rejected, even when signed by a trusted CA. |
| Expired certificate | Rejected under real TLS validation policy. |
| Server requires mTLS, client lacks key/cert | Handshake fails; cannot be bypassed with a Vault token. |
| CA/client certificate rotation | New client loads updated material after refresh/rollout; does not rely on stale sockets. |

**Never** treat `--insecure`, a trust-all `TrustManager`, or a `HostnameVerifier` returning `true` as a passing migration.

## 7. Proxies, DNS, and Vault HA Paths Can Shift

When using a **forward proxy** for outbound traffic, the new HTTP client must know the proxy address, proxy credentials if needed, and bypass rules for internal Vault. Environment variables `HTTPS_PROXY` or `NO_PROXY` understood by `curl` are **not automatically** honored by every Java HTTP client.

```text
Java ── HTTPS via CONNECT ──► Egress proxy ──► Vault/Ingress

or

Java ── direct HTTPS ─────────────────────────► Vault API
```

When switching HTTP clients, check:

1. **Proxy selection:** client routes via proxy or bypasses it per topology.
2. **Proxy authentication:** distinguish HTTP `407` from the proxy from HTTP `403` from Vault.
3. **DNS resolution:** whether Vault's host resolves on the client or proxy side along the actual path.
4. **TLS termination:** whether the certificate Java sees comes from the Vault listener, ingress, or an authorized inspecting proxy.
5. **Redirects:** targets advertised by Vault HA/`api_addr` are reachable and carry valid TLS certificates.
6. **Token protection:** never allow `X-Vault-Token` to be sent to an origin outside approved Vault hosts via uncontrolled redirects or absolute URLs.

If a **reverse proxy** exposes Vault under a path prefix, test the `/v1/*` rewrite contract end-to-end. Do not assume a newer client preserves base paths in `VaultEndpoint` or `spring.cloud.vault.uri` identically if URI-building logic changed.

## 8. Headers, Namespaces, and HTTP Safeguards

Required HTTP headers where applicable:

```http
GET /v1/secret/data/app/config HTTP/1.1
Host: vault.example.internal:8200
X-Vault-Namespace: engineering/payments
X-Vault-Token: <securely-provisioned-token>
```

**Note:** `X-Vault-Namespace` applies to Vault Enterprise/HCP deployments supporting namespaces; do not add it on Vault Community assuming namespaces are enabled.

When changing request factories, `RestTemplate`, `VaultTemplate`, or `VaultClient`, ensure:

- `X-Vault-Token` is attached at the right time, never logged, and never sent to other hosts.
- `X-Vault-Namespace` is preserved across **login**, KV, Transit, PKI, and token/lease renewal.
- `Accept`, `Content-Type`, and request/response encodings match API expectations.
- URLs do not duplicate `/v1`, namespaces, KV v2 `secret/data`, or gateway path prefixes.
- Global HTTP interceptors are not blindly reused across distinct namespaces or workloads where data could bleed.

### 8.1. Spring Cloud Vault and the Config Data Phase

For applications using **Spring Cloud Vault**:

```yaml
spring:
  config:
    import: "vault://"
  cloud:
    vault:
      uri: "https://vault.example.internal:8200"
      connection-timeout: 3000
      read-timeout: 10000
      namespace: "engineering/payments"
      authentication: KUBERNETES
      kubernetes:
        role: payments
```

This example is **only for deployments with matching namespaces and Kubernetes auth configured on Vault**. Omit `namespace` if namespaces are not used; role, auth mount path, service-account token, and policies must still be provisioned accurately.

`spring.config.import: "vault://"` is the Config Data mechanism, **not a TLS URL**. Config Data can contact Vault **before regular application beans exist**. When upgrading Spring Cloud Vault, check proxy, truststore, namespace, authentication, and timeouts on the **bootstrap/config-import client**, not only on post-startup business `VaultTemplate` beans.

`spring.cloud.vault.*` properties belong to **Spring Cloud Vault**; applications including only `spring-vault-core` do not automatically read them.

## 9. Authentication and Token/Lease Lifecycles Must Be Tested Separately

Switching HTTP clients sometimes causes failures **only after the application has been running for a while**:

```text
Startup                    Runtime                  Later
   │                          │                       │
   ▼                          ▼                       ▼
Vault login ──► token ──► KV / Transit / PKI ──► renew token / lease
   │                          │                       │
   └── client A?               └── client B?           └── client C?
```

Depending on configuration and version, login, API operations, and renewal may run over different transports. Check **framework-managed call paths** as well, not just business code calling `vaultTemplate.read`.

| Flow | What Must Hold After Migration |
| --- | --- |
| Kubernetes/AppRole login | Correct auth mount, role, endpoint, namespace, and TLS/proxy. |
| Token auth | Valid token source; never hardcoded/logged; policy and TTL verified. |
| Cert auth | Client certificate actually reaches Vault; `CERT` auth method enabled/configured. |
| Token renewal | HTTP transport has valid routing/timeouts and permissions; renewal window is not missed. |
| Lease renewal/revocation | Matching namespace/lease ID and controlled timeout handling. |
| KV v2 | Correct `secret/data/...` API path; metadata not confused with secret values. |
| Transit/PKI | Side-effecting operations have careful retry/idempotency handling. |

If a PKI certificate issuance or dynamic secret request hits a read timeout, **Vault may already have succeeded** even though the client saw no response. Never blindly retry every `POST`; verify the new HTTP client's default retry strategy and application-level retry logic.

In particular, changed exception classes or error handlers can alter `catch`/retry/re-login branches. Do not compare HTTP status codes alone; inspect **root causes, distinction between transient and authorization errors**, actual request counts, and side effects on created resources.

## 10. Connection Pools and Multi-Replica Load Math

A new client may enable connection pooling by default or apply different pool limits, shifting throughput even though the Vault API has not changed.

```text
Replica A ── pool maxPerRoute=16 ─┐
Replica B ── pool maxPerRoute=16 ─┼──► Vault endpoint / LB
Replica C ── pool maxPerRoute=16 ─┘
```

Three replicas, each capping at 16 connections per route, produce a theoretical ceiling of **48 connections from those three pools**. That is neither the number of requests Vault guarantees to serve nor the total across other clients like agents, session managers, and monitoring.

Metrics to watch during testing:

- Pool `leased`, `available`, `pending`, and `max` where supported by the client.
- Count of requests exceeding **pool acquire timeout**.
- Connect/read timeouts and HTTP `429`/`5xx`.
- Separate p50/p95/p99 latencies for **login, KV, Transit, PKI, and renewal**.
- Retry counts, open sockets, and connection reset errors after idle periods.
- Traffic behavior when autoscaling up to peak expected replica counts.

Enlarging pool size can increase pressure on Vault/ingresses and does not always improve performance. When many threads queue for connections, consider adding an **application-level concurrency limit/bulkhead** with a short wait timeout rather than unbounded queueing.

## 11. Regression Suite to Run Before Cutover

Combine **multi-layer tests**: config/path unit tests, an HTTP mock server capturing requests, a real test Vault instance with matching TLS/auth/namespaces, and topology-accurate load tests.

| Test | How to Run | Pass Condition |
| --- | --- | --- |
| **Fixed endpoint** | Inspect final emitted URI | Targets only the approved Vault origin; host never shifts via input or redirects. |
| **Valid/invalid CA TLS** | TLS mock server with trusted and untrusted test CAs | Valid CA succeeds; untrusted CA is rejected. |
| **SAN mismatch** | Certificate from trusted CA with wrong hostname | Client rejects it; no trust-all bypass. |
| **mTLS if required** | Server mandates client certificate | Valid keystore succeeds; missing key/cert fails. |
| **Proxy/direct** | Test routes with and without egress proxy | New HTTP client takes the intended path; `407` classified distinctly. |
| **Namespace/headers** | Capture login and operation requests | Headers accurate, never stripped by proxy or renewal client. |
| **KV v1/v2** | Query test secrets on real mounts | No duplicated `/v1`/`data` or wrong namespace. |
| **Connect/read/pool timeouts** | Inject TCP blackhole, slow response, pool saturation | Bounded failures and properly classified exceptions. |
| **Side-effecting retries** | Inject timeout/reset during PKI issue or dynamic secret | No duplicate resources or infinite retries. |
| **Token/lease renewal** | Use short TTLs in test environment | Renewal/re-login triggers on time post-migration. |
| **Vault HA failover** | Switch active node or ingress backend | Client recovers cleanly; routes/TLS/redirects stay valid. |
| **Graceful shutdown** | Stop application with active connections | HTTP client/pool closes cleanly with no socket leaks. |

Never rely on a passing `curl` check as sole proof. `curl` can use a **different** proxy, CA, and client certificate than the JVM.

### 11.1. Verifying Outgoing HTTP Requests Match Expectations

A mock server can record:

```text
POST /v1/auth/kubernetes/login
X-Vault-Namespace: engineering/payments

GET /v1/secret/data/app/config
X-Vault-Namespace: engineering/payments
X-Vault-Token: [redacted]
```

Verify headers are present **and never leak to non-Vault requests**. Never dump `X-Vault-Token`, JWTs, AppRole secret IDs, or secret values into test logs or CI artifacts.

### 11.2. Compare Behavior, Not Just Exception Class Names

A newer HTTP client may wrap `SocketTimeoutException`, TLS failures, or `IOException` inside different Spring exceptions. Assertions overly coupled to a single exception class name may break, yet error checks must not be dropped entirely.

Assert **invariants**: no unsafe write retries, no tokens sent when TLS fails verification, no unbounded hangs, no wrong-namespace access, and appropriate upstream business error signals.

## 12. Controlled Client-Swap or Upgrade Workflow

A practical rollout plan:

1. **Lock the baseline:** record exact versions, client classes, TLS/proxy/auth/namespace config, metrics, and passing tests.
2. **Verify the compatibility matrix:** pick matching JDK, Boot, Framework, Spring Vault/Cloud Vault, and HTTP client versions; inspect the dependency tree and avoid unsupported major mixes.
3. **Centralize transport configuration:** manage endpoint, HTTP client, TLS, timeouts, pooling, proxies, and bean lifecycle in one place. Avoid creating clients per request.
4. **Test in an isolated environment:** verify URIs, headers, TLS, auth, KV, Transit, PKI, renewal, proxy/HA, and failure modes.
5. **Benchmark performance:** compare p95/p99, pending counts, connection counts, retries, and failure rates under equivalent load.
6. **Canary rollout:** deploy a small fraction of replicas and compare against baseline under the same workload and namespace.
7. **Observe a full token/lease lifecycle:** do not declare victory right after the first KV read succeeds.
8. **Prepare rollback:** keep old config/dependencies ready to redeploy; never let rollback require disabling TLS or loosening policies.

### When to Halt Rollout?

Stop and investigate if any of these appear: login/renewal failures, unexplained spikes in `403`/`404`, disabled TLS/hostname validation, namespace drift, client following redirects outside approved origins, sustained growth in pool pending counts, or out-of-policy retries on side-effecting requests.

Do not treat “more requests succeeded” as acceptable if the new client simultaneously leaks tokens, uses trust-all SSL, exceeds SLA latency, or creates unintended credentials/certificates.

## 13. Self-Reasoning Scenarios

**Scenario A — After a Spring Framework upgrade, Apache client code fails to compile:** the newer request factory expects Apache HttpClient 5, while the app still passes `org.apache.http.impl.client.CloseableHttpClient` from HttpClient 4. Upgrade dependencies, imports, and builders to the supported version rather than casting or mixing both clients haphazardly.

**Scenario B — KV reads work, yet the token expires after an hour:** business `VaultTemplate` uses the new transport, while the client/session manager handling login and renewal still uses old settings blocked by a proxy or missing a CA. Test the full lifecycle, not only startup KV reads.

**Scenario C — Curl HTTPS succeeds, Java throws PKIX:** curl reads `VAULT_CACERT`, whereas the new Apache HttpClient has its own SSL context lacking that truststore. Inspect the actual Java HTTP client and its trust material rather than disabling hostname verification.

**Scenario D — New pool improves p50 yet Vault `5xx` errors spike:** each replica raised `maxPerRoute` from 8 to 64, multiplying cluster-wide concurrent connections. Lower concurrency to a measured baseline, watch p95/p99, retries, and Vault/proxy limits.

**Scenario E — Spring Cloud Vault sets the right namespace, yet the app still reads root:** a manually defined post-startup `VaultTemplate` bean does not share Config Data's HTTP client/namespace. Check which bean is injected, inspect `X-Vault-Namespace` per request, and align login and operations settings.

**Scenario F — PKI issues duplicate certificates after a client upgrade:** the newer HTTP client auto-retried on a socket reset after Vault already completed the first request whose response was lost. Check idempotency, retry policies, and issuance reconciliation instead of merely raising timeouts.

### Key Takeaway

When changing HTTP clients or upgrading versions in Spring Vault, **what must be preserved is secure, context-accurate connection behavior**, not just Java method signatures. Inventory the real client, verify compatibility/BOMs, test TLS, proxies, timeouts, pooling, URIs/`X-Vault-Namespace`, Vault authentication/tokens/leases, and KV/Transit/PKI APIs. Cut over only when both success **and failure** paths pass tests on the new transport, with p95/p99 metrics observed and a clear rollback plan ready.
