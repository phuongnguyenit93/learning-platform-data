# ClientOptions, TLS Configuration, and HTTP Transport

With Spring Vault, a Java application can read KV secrets, invoke Transit encryption, or issue PKI certificates through `VaultTemplate`. Every call, however, still traverses the network and depends on the **HTTP transport**: whether a connection to Vault can be opened, whether the server certificate is trusted, how long to wait for a response, and how network failures are handled.

In the **Client Architecture** chapter of **SPRING_VAULT**, three core concepts stand out:

- **`ClientOptions`**: basic connection settings, specifically connection timeout and read timeout.
- **`SslConfiguration`**: truststore configuration to verify Vault's TLS certificate, and keystore configuration when the client must present a certificate/private key.
- **HTTP transport**: the component that executes requests, integrated via `ClientHttpRequestFactory` and the client API appropriate for your Spring Vault version.

This lesson aims to teach how to configure a secure synchronous client, understand timeout/retry boundaries, choose the right HTTP library, test TLS failures, and connect transport setup to workload authentication, token/lease lifecycles, and KV, Transit, and PKI policies.

## 1. Layering when Java calls Vault

`VaultOperations` is the Vault operations interface; `VaultTemplate` is the standard synchronous implementation. Beneath it sits the HTTP client with endpoint, TLS, and timeout configuration. `ClientAuthentication` and `SessionManager` provide tokens for requests, while the Vault server validates tokens and policies.

```mermaid
flowchart TB
    APP["Java Service: KV, Transit, PKI"] --> OPS["VaultOperations / VaultTemplate"]
    OPS --> CLIENT["VaultClient or RestClient/RestTemplate"]
    CLIENT --> FACTORY["HTTP request factory / HTTP transport"]
    FACTORY --> OPT["ClientOptions: timeout"]
    FACTORY --> SSL["SslConfiguration: truststore/keystore"]
    FACTORY --> NET["DNS + TCP + TLS + HTTP"]
    NET --> VAULT["HashiCorp Vault API"]
    SESSION["ClientAuthentication + SessionManager: token"] --> OPS
    VAULT --> POLICY["Token policy + secrets engines"]
```

| Component | Scope of responsibility | Does not handle on its own |
|---|---|---|
| `VaultEndpoint` | Vault scheme, host, port | CA configuration, permissions, or token TTL |
| `ClientOptions` | Connection/read timeouts | Total budget across retries, pool size |
| `SslConfiguration` | Truststore, keystore, and certain TLS parameters | Supplying Vault tokens or defining policies |
| HTTP client / request factory | Connecting, sending requests, reading responses, managing pools/proxies per library | Renewing every credential or lease |
| `SessionManager` | Supplying session tokens | Fixing DNS/TLS failures |
| `VaultTemplate` | Calling Vault APIs and handling responses | Granting permissions beyond Vault policies |

A request can fail before Vault ever receives a token (for example, DNS or TLS errors), or Vault can receive the token and deny it due to policy (`403`). Identifying **which layer failed** is an essential operational skill.

## 2. ClientOptions: connect timeout and read timeout

`org.springframework.vault.support.ClientOptions` configures connection parameters. Both Spring Vault 3.2 and 4.1 accept two `Duration` values:

```java
import java.time.Duration;
import org.springframework.vault.support.ClientOptions;

ClientOptions options = new ClientOptions(
    Duration.ofSeconds(3),  // connection timeout
    Duration.ofSeconds(10)  // read timeout
);
```

According to the `ClientOptions` Javadoc, the no-arg constructor defaults to **5 seconds for connect** and **15 seconds for read**. These are class defaults, not an SLA for a full Vault operation; the underlying HTTP client controls how these values apply at each phase.

| Setting | Purpose | Examples to observe |
|---|---|---|
| `connectionTimeout` | Wait limit for establishing a connection per client mechanism | Node refuses TCP, network drop, unresponsive port |
| `readTimeout` | Wait limit for reading a response per client mechanism | Vault accepted the request but responds too slowly |
| Pool acquisition timeout | Time waiting to borrow a connection from a pool | Pool exhausted by high concurrency |
| Overall task deadline | Total time for DNS, login, request, backoff, and retries | User request exceeds SLA |

**The last two rows are not properties of `ClientOptions`.** They must be configured on the HTTP client, retry layer, or business layer. `readTimeout` also is not necessarily “the maximum time from method invocation to completion”, as it may apply per read operation depending on the transport.

### Which stages make up a single call?

```mermaid
flowchart LR
    DNS["DNS / endpoint"] --> CON["TCP connect"]
    CON --> TLS["TLS handshake"]
    TLS --> SEND["Send HTTP request"]
    SEND --> RESP["Wait / read response"]
    RESP --> MAP["Map JSON"]
```

Keep-alive connections can skip several steps when subsequent requests reuse sockets. A request backed by `SessionManager` might also need to **log into Vault** before calling the engine; login adds another HTTP round trip. Therefore, never simply add `connectionTimeout + readTimeout` to predict total latency reliably.

Timeout budgets should reflect latency targets, network placement, and real p95/p99 measurements. KV reads at startup, Transit encryption on transaction paths, PKI issuance, and admin operations may warrant different budgets.

## 3. HTTP transport: which library executes the request?

Depending on the version, Spring Vault selects and configures HTTP clients differently:

| Spring Vault line | Common HTTP architecture | Extension point |
|---|---|---|
| 3.x | `RestTemplate` with JDK `HttpURLConnection` or Apache Http Components/supported transports per version | `ClientHttpRequestFactory` |
| 4.0 | Transitioning toward `RestClient` | Check exact version Javadoc |
| 4.1 | `VaultClient` as the Vault HTTP interface, supporting JDK `HttpClient`, Apache Http Components, Reactor Netty, and Jetty per classpath | `VaultClient.Builder`, request factory |

**Choose your transport intentionally.** Adding an HTTP client dependency can change which factory is selected. Pooling, redirects, proxies, timeout handling, and TLS contexts are **transport-dependent features**.

With Maven, if Apache Http Components 5 is needed for Spring Vault's specialized SSL configuration, add the dependency:

```xml
<dependency>
  <groupId>org.apache.httpcomponents.client5</groupId>
  <artifactId>httpclient5</artifactId>
</dependency>
```

Let the BOM aligned with Spring Vault manage dependency versions. Do not pile on multiple HTTP libraries “just in case”. **Per Spring Vault 4.1 documentation, `SslConfiguration` is applied via supported client wiring only when Apache Http Components is present**; otherwise, explicitly verify the transport and SSL context actually used by the client.

### Wiring the transport with a request factory

Example using Spring Vault 3.x APIs:

```java
import java.time.Duration;
import java.util.Objects;

import org.springframework.http.client.ClientHttpRequestFactory;
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.authentication.SimpleSessionManager;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.ClientHttpRequestFactoryFactory;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.ClientOptions;
import org.springframework.vault.support.SslConfiguration;

public final class VaultTransportFactory {
    public static VaultTemplate create() {
        ClientOptions options = new ClientOptions(
            Duration.ofSeconds(3), Duration.ofSeconds(10));

        // Uses JVM-trusted CAs; for internal CAs see section 4.
        SslConfiguration ssl = SslConfiguration.unconfigured();
        ClientHttpRequestFactory factory =
            ClientHttpRequestFactoryFactory.create(options, ssl);

        VaultEndpoint endpoint =
            VaultEndpoint.create("vault.service.internal", 8200);
        endpoint.setScheme("https");

        String token = Objects.requireNonNull(
            System.getenv("VAULT_TOKEN"), "Missing lab token");
        SessionManager sessions = new SimpleSessionManager(
            new TokenAuthentication(token));

        return new VaultTemplate(endpoint, factory, sessions);
    }
}
```

This is a **component-wiring learning example**, using a static token strictly for lab environments; production workloads should authenticate via Kubernetes identity, AppRole, or an appropriate auth method. In Spring Vault 4.1, the `VaultTemplate(endpoint, factory, sessions)` constructor is deprecated in favor of `VaultClient`.

Spring Vault 4.1 API style example, assuming `endpoint`, `factory`, and `sessions` are already created:

```java
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.core.VaultTemplate;

VaultClient client = VaultClient.builder()
    .endpoint(endpoint)
    .requestFactory(factory)
    .build();

VaultTemplate template = new VaultTemplate(client, sessions);
```

KV, Transit, and PKI adapters above only need `VaultOperations`. They do not need to know whether the transport is Apache, JDK, or another library, as long as the client is configured correctly.

## 4. TLS: truststore, keystore, and workload identity

Every Vault request carrying tokens or secret data must be protected in transit. In real environments, use **HTTPS**, verify certificate chains, and check hostnames. Never skip certificate verification just to make connection errors go away.

### 4.1. Truststore to trust the Vault server

The **truststore** holds CAs/certificates that the Java client trusts when Vault or a reverse proxy presents its server certificate. If Vault uses a public CA already in the JDK truststore, a separate file may not be needed. For internal CAs, provide an appropriate CA bundle or truststore.

```text
Java client                                  Vault / LB
    |                                            |
    | ---------- TLS ClientHello -------------> |
    | <--------- Server certificate chain ----- |
    |                                            |
    | Verify CA chain, validity, hostname/SAN    |
    |                                            |
    | ====== HTTPS connection verified ========= |
    | ------- X-Vault-Token + HTTP request ----> |
```

If the client calls `https://vault.service.internal:8200`, the certificate must be valid for `vault.service.internal` (typically via Subject Alternative Name). Never disable hostname verification, trust all certificates, or route HTTPS through an untrusted proxy.

Example truststore configuration:

```java
import java.util.Objects;

import org.springframework.core.io.FileSystemResource;
import org.springframework.vault.support.SslConfiguration;

String trustStorePassword = Objects.requireNonNull(
    System.getenv("VAULT_TRUSTSTORE_PASSWORD"),
    "Missing truststore password"
);

SslConfiguration ssl = SslConfiguration.forTrustStore(
    new FileSystemResource("/etc/vault/tls/truststore.p12"),
    trustStorePassword.toCharArray()
);
```

This assumes the file exists and the keystore type matches the runtime; in production applications, verify PKCS12/JKS format, file permissions, rotation, and how the Apache HTTP client loads `SslConfiguration`. Replacing a truststore file on disk **does not guarantee** an active connection pool or SSL context reloads automatically.

If your platform distributes the CA in PEM format, Spring Vault supports configuring a truststore from PEM:

```java
import org.springframework.core.io.FileSystemResource;
import org.springframework.vault.support.SslConfiguration;
import org.springframework.vault.support.SslConfiguration.KeyStoreConfiguration;

KeyStoreConfiguration ca = KeyStoreConfiguration
    .of(new FileSystemResource("/etc/vault/tls/ca.pem"))
    .withStoreType("PEM");

SslConfiguration pemTls = SslConfiguration.forTrustStore(ca);
```

This CA bundle must be available **before the first connection to Vault**; it cannot depend on fetching the CA over the very HTTPS connection it is supposed to verify.

### 4.2. Keystore when the client presents a certificate

A **keystore** can hold a private key and client certificate for **mutual TLS (mTLS)**. It differs from a truststore:

| TLS store | Contains | Used for |
|---|---|---|
| Truststore | Trusted CAs or certificates | Verifying the server certificate |
| Keystore | Client certificate and private key (when applicable) | Presenting a client certificate during TLS handshake |

Environments using **Kubernetes/AppRole authentication** typically only verify server TLS and use workload credentials to log into Vault, without requiring a client TLS certificate. If Vault's `cert` auth method is enabled, the client certificate can serve as login proof for Vault to issue a token. **TLS client identity and Vault token/policy remain separate layers.**

Example configuring both stores:

```java
import org.springframework.core.io.FileSystemResource;
import org.springframework.vault.support.SslConfiguration;

SslConfiguration mtls = SslConfiguration.create(
    new FileSystemResource("/etc/vault/tls/client-identity.p12"),
    System.getenv("VAULT_KEYSTORE_PASSWORD").toCharArray(),
    new FileSystemResource("/etc/vault/tls/truststore.p12"),
    System.getenv("VAULT_TRUSTSTORE_PASSWORD").toCharArray()
);
```

In production, verify environment variables/passwords are non-empty, keep private keys out of logs and repositories, restrict file permissions, and clarify how the TLS context refreshes after rotation. With Spring Vault 4.1, verify Apache Http Components is on the classpath when relying on Spring Vault's `SslConfiguration`.

### 4.3. JVM-wide configuration or Vault-specific?

Java allows process-wide configuration via `javax.net.ssl.trustStore` or the JVM truststore. That affects other HTTP clients in the same process. `SslConfiguration` defines TLS **specifically for the Vault client**, when applied properly by the transport. Avoid altering the global truststore without evaluating the impact on the application's other connections.

TLS protocols and cipher suites can be constrained via `SslConfiguration` or the HTTP client API, guided by security policy and mutual compatibility. Never enable weak protocols or disable certificate verification just to pass a test.

## 5. Configuring with Spring Cloud Vault

When using Spring Cloud Vault auto-configuration, prefer the properties matching your running version. Example connecting to Vault via internal DNS, Kubernetes auth, and a PKCS12 truststore:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.service.internal:8200
      connection-timeout: 3000    # milliseconds
      read-timeout: 10000         # milliseconds
      authentication: KUBERNETES
      kubernetes:
        role: payments-api
      ssl:
        trust-store: file:/etc/vault/tls/truststore.p12
        trust-store-type: PKCS12
        trust-store-password: ${VAULT_TRUSTSTORE_PASSWORD}
```

`${VAULT_TRUSTSTORE_PASSWORD}` is resolved by Spring from an environment variable or configuration source; never commit real truststore passwords or Vault tokens to Git.

`connection-timeout` and `read-timeout` in Spring Cloud Vault are in **milliseconds**. `uri` determines the address, while `authentication` and `kubernetes` determine how tokens are obtained. None of these replace Vault policies.

The example assumes the Kubernetes role, Vault auth method, and internal CA are configured properly. If the application also loads properties from Vault via Spring Boot Config Data, `spring.config.import` is needed as well; that is separate from initializing `VaultOperations` for services.

## 6. Pooling, proxies, and Vault HA

A single `VaultEndpoint` can point to a stable DNS name or load balancer backed by multiple Vault nodes. The HTTP client connects through DNS, proxies, service meshes, or LBs according to the real topology.

```mermaid
flowchart LR
    APP["Java application"] --> POOL["HTTP client + connection pool"]
    POOL --> LB["Vault DNS / Load balancer"]
    LB --> A["Vault node A"]
    LB --> B["Vault node B"]
    A --> HA["Vault HA"]
    B --> HA
```

| Topic | Where configured | Risk |
|---|---|---|
| Max pool size, idle/TTL | HTTP client (Apache/JDK/Netty/Jetty per version) | Socket exhaustion, long connection waits |
| DNS cache, health checks | Infrastructure, JVM, LB | Sending requests to a failed node for too long |
| Redirects when HA changes active node | Vault, proxy, and HTTP client | Forwarding tokens to untrusted hosts or wrong semantics |
| Keep-alive | HTTP client and LB | Reusing broken sockets across node switches |
| TLS termination | Vault/proxy/service mesh | Plaintext leaving the trust boundary or logged headers |

**`ClientOptions` does not configure pool sizes or full proxy settings.** When using Apache Http Components or another transport, configure pooling and connection lifecycles using that library's native API. Never assume adding a dependency automatically produces an optimal production pool.

If Vault HA requires redirects or forwarding, verify how the client handles redirects to another host, especially the `X-Vault-Token` header. Never allow unrestricted automatic redirects outside authorized Vault endpoints, and never send plaintext HTTP over untrusted networks.

Additionally, **Apache HTTP wire logging can expose tokens, secrets, and plaintext in request bodies**. Never enable wire logging in production; diagnostics must enforce redaction, restricted access, and bounded log retention.

## 7. Timeouts and retries must follow Vault semantics

When a client times out, you cannot always assume the request never reached Vault. For operations with side effects, the server may have executed the request while the response was lost in transit:

| Vault API | Retry perspective |
|---|---|
| KV read or metadata list | Can retry briefly on transient errors with an overall deadline and backoff |
| KV write | Check CAS/versioning, idempotency, and overwrite risk |
| Transit decrypt | Bound retries and keep plaintext out of logs/traces |
| Transit encrypt | Consider request volume, payloads, and specific semantics before retrying |
| PKI issue certificate | Timeout may occur after the certificate has already been issued |
| Create token / dynamic credentials | Blind retries may generate a second token or lease |

Minimal resilient design:

1. Set **bounded connect/read timeouts**.
2. Measure actual latency, retry counts, pool saturation, and errors by operation type.
3. Retry only recoverable transient errors with bounded attempts and exponential backoff/jitter.
4. Keep the **business request deadline** separate from individual HTTP attempts.
5. Never retry indefinitely on `403`, bad CA, hostname mismatch, wrong auth role, or policy errors.
6. If a write request times out after sending, verify server-side state before replaying when correctness matters.

Vault token renewal managed by `SessionManager` is not the HTTP transport's job. Dynamic credential leases and PKI certificate lifetimes also have independent lifecycles; adjusting network timeouts does not address TTLs of those resources.

## 8. Diagnosing errors by layer

| Symptom | Stage | Appropriate action |
|---|---|---|
| Cannot resolve Vault DNS | DNS | Check `VaultEndpoint` and service discovery |
| `ConnectException`, connect timeout | TCP | Check routing, Vault port, network policies, and LB |
| `SSLHandshakeException` / `PKIX path building failed` | TLS trust | Check CA chain, truststore, and active SSL context |
| Hostname/SAN mismatch | TLS verification | Issue a certificate matching the DNS name; never disable hostname checks |
| HTTP `401/403` | Vault auth/authorization | Check token TTL, namespace, role, policy, and path |
| HTTP `404` | Vault API | Check mount, KV v1/v2, `data/`, and namespace |
| HTTP `429/5xx` | Server/proxy | Controlled backoff/retry and health monitoring |
| Read timeout | Network/Vault latency | Inspect latency, timeouts, pool, and side-effect outcomes |

**Do not turn every error into “secret not found”.** For instance, `opsForKeyValue("secret", KV_2).get("payments/db")` may return `null` when the path has no data per the API contract, whereas `403` and TLS/timeout failures must be handled separately.

For monitoring, collect metrics on request counts, p95/p99 latency, timeouts, TLS handshake failures, active/waiting pool connections, and retry counts. Tag metrics by operation with bounded cardinality; avoid placing tokens, sensitive secret paths, Transit plaintext, or PKI private keys in labels. Never log `X-Vault-Token` or full auth response bodies.

## 9. Integration testing for TLS and HTTP transport

Unit tests can verify that `ClientOptions` preserves `Duration` values, yet **cannot prove** that the HTTP client actually enforces timeouts or applies the truststore. Test against a dev/test Vault and fault-injecting endpoints:

1. **Successful HTTPS:** test Vault serves a certificate trusted by the truststore with matching SAN; test token reads KV v2.
2. **Invalid CA:** swap the certificate chain and verify the client rejects the handshake before sending a Vault request.
3. **Hostname mismatch:** serve a certificate omitting the target DNS name; confirm hostname verification fails.
4. **Connect timeout:** point to an unresponsive test endpoint and measure failure time.
5. **Read timeout:** accept the request at the endpoint and hold the response; verify actual transport timeout.
6. **Insufficient permissions:** TLS succeeds, but a token lacking `read` receives `403`.
7. **Pool under load:** send concurrent requests and measure active/waiting connections.
8. **HA failover:** switch active nodes behind the LB and verify subsequent recovery; never auto-retry certificate issuance blindly.
9. **Truststore rotation:** replace CA/certificates and verify SSL context reload and stale connection eviction per design.
10. **Log protection:** assert that Vault tokens, KV secrets, Transit plaintext, and PKI private keys never appear in test output.

Never use a root token to test policies; provision dedicated test workload identities and least-privilege policies. Keep TLS/timeout tests separate from database lease and token-renewal tests so failure causes stay unambiguous.

## 10. Practice exercise: configuring payments-api

**Scenario:** `payments-api` runs on Kubernetes; HA Vault is exposed at `https://vault.service.internal:8200` using an internal CA. The app needs to read `secret/data/payments/db` and call `transit/encrypt/payments`, requiring full in-transit protection.

**Steps:**

1. Configure `ClientOptions` with an initial 3-second connect timeout and 10-second read timeout; tune later based on p95/p99 measurements.
2. Build a truststore containing the internal CA and wire it into a transport supporting custom `SslConfiguration`; keep hostname verification enabled.
3. Configure Kubernetes authentication with a Vault-accepted service account/role and a TTL-appropriate `SessionManager`.
4. Grant least-privilege policy: `read` on `secret/data/payments/db` and `update` on `transit/encrypt/payments`.
5. Use `VaultTemplate` to read config and encrypt test data. Never log tokens or plaintext.
6. Induce CA, hostname, network, timeout, and policy errors separately; observe how the client classifies each failure.
7. Simulate failover and measure keep-alive, pool, and retry budget behavior before deploying to production.

### Self-check questions

1. Why does `ClientOptions` not guarantee that total Vault call duration equals connect timeout plus read timeout?
2. How do a truststore and keystore differ? Does a workload using Kubernetes auth necessarily need a client TLS private key?
3. Why must you test the **actual HTTP transport** when configuring `SslConfiguration`?
4. Why cannot an `SSLHandshakeException` be fixed by adding permissions to a Vault policy?
5. If `VaultTemplate.write(...)` times out after sending the body, can you conclude Vault did not perform the write?
6. Why must connection pools, proxies, and retries be configured separately from `ClientOptions`?

**Key takeaway:** `ClientOptions` describes basic timeouts; `SslConfiguration` describes trusted certificates and client TLS identity; the HTTP transport executes the connection. A reliable Spring Vault client coordinates these three with endpoint routing, workload authentication, least-privilege policies, and token/lease lifecycles, while observing network failures and side-effecting calls carefully.

## References

- [Spring Vault 4.1 — HTTP Client Support](https://docs.spring.io/spring-vault/reference/vault/client-support.html).
- [Spring Vault 3.2 — Client Support](https://docs.spring.io/spring-vault/reference/3.2-SNAPSHOT/vault/client-support.html).
- [Spring Vault API — ClientOptions](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/ClientOptions.html).
- [Spring Vault API — SslConfiguration](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/SslConfiguration.html).
- [Spring Vault API — ClientHttpRequestFactoryFactory](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/ClientHttpRequestFactoryFactory.html).
- [Spring Vault API — VaultTemplate](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html).
- [Spring Cloud Vault — Common Application Properties](https://docs.spring.io/spring-cloud-vault/reference/appendix.html).
