# Connection Timeout, Read Timeout, and Transport Wait Limits

## 1. Why Does Spring Vault Need Timeouts?

A Java application using **Spring Vault** sends HTTP requests to **HashiCorp Vault** to log in, read KV secrets, create tokens, renew leases, invoke Transit encryption, or request PKI certificates. These operations can happen both at application startup and while handling business requests. If the connection to Vault stalls or the server stops responding, a synchronous `VaultTemplate` call can block a thread longer than the application can tolerate.

A **timeout** sets a wait limit in the HTTP transport. It helps:

- Quickly detect unreachable connections or endpoints that stop sending data.
- Limit how long threads remain held, especially when multiple Vault calls slow down simultaneously.
- Produce a clear signal for error-handling, retry, and operational observability strategies.

Timeouts do **not** replace policies, workload authentication, token/lease lifetimes, or Vault cluster fault tolerance. To configure them properly, you must identify **which stage** of the HTTP request is waiting.

## 2. Stages of an HTTP Call

A request from `VaultTemplate` may pass through the following stages:

```text
Java / VaultTemplate
  |
  +-- [1] Wait for an idle connection from the HTTP connection pool (if pooled)
  |
  +-- [2] DNS resolution and TCP setup to host:port (if a new connection is needed)
  |
  +-- [3] TLS handshake and certificate verification (when using HTTPS)
  |
  +-- [4] Send the HTTP request
  |
  +-- [5] Wait for the response and read the response body bytes
  |
  v
Vault API / Load balancer / Reverse proxy
```

Not every request goes through every step. For instance, when an HTTP client reuses a keep-alive connection, it can skip creating a new TCP/TLS connection. Depending on the HTTP library, DNS resolution, TLS handshake, and request writing may also have separate timeout controls.

| Limit | Where Does It Apply? | What It Does **Not** Guarantee |
| --- | --- | --- |
| **Connect timeout** | When establishing the network connection to the endpoint. | Does not cap the total execution time of a Vault API call. |
| **Read/socket timeout** | When waiting for data on an established connection. | Not necessarily a deadline for the **entire** HTTP response. |
| **Connection-request / pool-acquire timeout** | When waiting for an available connection from the connection pool. | Not the TCP handshake time with Vault. |
| **Overall timeout / deadline** | Time limit for the entire operation, **if supported by the client or caller layer**. | Does not arise automatically from setting only connect and read timeouts. |

Property names and exact timing boundaries depend on the HTTP client (JDK, Apache HttpClient, etc.) and library version. Do not assume every `ClientHttpRequestFactory` exposes all four limits.

## 3. Connect Timeout: Waiting to Establish a Connection

**Connect timeout** bounds the phase of connecting to the Vault endpoint, such as `vault.example.internal:8200`. It helps when the network path fails, the target address is unresponsive, or a proxy cannot reach the backend.

Suppose the connect timeout is configured to 3 seconds. If the TCP connection does not complete within the threshold enforced by the HTTP client, the call typically fails with a connection-related I/O error. However:

- `Connection refused` can occur **immediately** when no listener is active on the port, without waiting the full 3 seconds.
- DNS lookup and TLS handshake may have separate limits, so `3 seconds` is not a guarantee that the whole attempt finishes in exactly 3 seconds.
- When reusing an existing HTTP connection, the connect timeout generally does not apply to that request.
- When connecting through a load balancer, the target Java connects to directly is the load balancer's address, not necessarily an individual Vault node.

Crucially, **connect timeout addresses the risk of failing to establish a connection**, whereas a slow Vault response belongs to the data-reading phase.

## 4. Read Timeout: Waiting for Response Data

Once connected and the request is sent, Vault may take time to process operations such as authentication, reading secrets, or issuing certificates. **Read timeout** limits waiting for data from the HTTP connection according to transport semantics.

For example, setting a read timeout of 10 seconds detects cases where the connection remains open but Vault or a proxy sends no data within the allowed wait window.

A common misconception:

> Read timeout is usually a limit on **a single read wait interval** on the socket. If the server keeps sending chunks of data before each wait interval expires, the total time to receive the response can exceed the read timeout value.

Thus, setting `connectTimeout = 3000` and `readTimeout = 10000` **does not mean** a hard 13-second deadline. DNS, TLS handshake, connection-pool wait, multiple reads, retries, and application-layer processing can all push the total time higher.

A read timeout that is too low easily triggers false failures when Vault is under load or PKI operations need extra processing time. Conversely, an overly long timeout can cause application threads to pile up during a Vault outage.

## 5. Connection Pool Wait Limits and Overall Deadlines

### 5.1. Pool-Acquire Timeout Differs from Connect Timeout

In applications handling many concurrent requests, the HTTP client may reuse a **connection pool**. When all connections are busy and the pool hits its limit, new requests must **wait for a connection**, even when Vault itself is healthy.

For example:

```text
10 max connections to Vault
10 requests holding connections
11th request -> waits for pool to lease a connection -> then sends HTTP request
```

With a pooling client, configure both the connection limit and the **pool-acquire timeout** (often named `connectionRequestTimeout`, `poolAcquireTimeout`, or similar). This differs from connect timeout: no new TCP connection may have even been attempted while the request sits in the pool queue.

When using `SimpleClientHttpRequestFactory` as in the example below, you only configure connect/read timeouts directly. If you need pool-acquire timeout control, choose a pooled HTTP client (for example, an Apache HttpClient version compatible with your Spring Framework version) and configure connection acquisition **directly on that client**. Do not assume Spring Cloud Vault's `connection-timeout` property automatically applies to every queue in every type of connection pool.

### 5.2. Deadline for a Business Operation

An application might have a requirement such as: “each payment request may spend at most 2 seconds looking up secrets”. That goal is a business **time budget**. Connect and read timeouts are lower-level settings and do not automatically enforce that deadline.

If a true total cap is required, use an overall request deadline/timeout feature supported by the HTTP client, or an appropriate timing control at the calling layer. For synchronous calls, simply wrapping a `Future` with an external timeout and cancelling the task may not interrupt blocking I/O: verify the actual client's cancellation and resource-cleanup behavior.

When retries are enabled, the time budget must also account for **all attempts and backoff delays**. For instance, two attempts with a 10-second read timeout each plus backoff sleep can far exceed a 10-second response target, even if the connect timeout is only 3 seconds.

## 6. Configuring Timeouts When Using Spring Vault Directly

In **Spring Vault** with `VaultTemplate`, timeouts are set via the HTTP request factory passed to the template. The example below uses Spring Web's `SimpleClientHttpRequestFactory` to clearly show the two basic limits:

```java
import java.util.Objects;

import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

VaultEndpoint endpoint = new VaultEndpoint();
endpoint.setScheme("https");
endpoint.setHost("vault.example.internal");
endpoint.setPort(8200);

SimpleClientHttpRequestFactory httpFactory =
        new SimpleClientHttpRequestFactory();
httpFactory.setConnectTimeout(3_000);  // 3 seconds
httpFactory.setReadTimeout(10_000);    // 10 seconds

// Token from environment only to demonstrate creating ClientAuthentication.
String token = Objects.requireNonNull(
        System.getenv("VAULT_TOKEN"), "Missing VAULT_TOKEN");
ClientAuthentication authentication = new TokenAuthentication(token);

VaultTemplate vaultTemplate =
        new VaultTemplate(endpoint, authentication, httpFactory);
```

In this configuration:

1. `VaultEndpoint` defines Vault's **scheme, host, and port**.
2. `SimpleClientHttpRequestFactory` applies connect and read timeouts in **milliseconds** to the HTTP client used by `VaultTemplate`.
3. `ClientAuthentication` supplies the authentication mechanism. A token is used here only for illustration; production deployments should prefer workload authentication such as Kubernetes authentication or AppRole where appropriate.

**Important note on TLS:** HTTPS still requires a valid server certificate and a CA trusted by the JVM/HTTP client. Timeouts do not fix `SSLHandshakeException`. When using an internal CA, configure the truststore or SSL settings on the proper client; never disable certificate verification to “fix timeouts”.

If the application has multiple `VaultTemplate` instances, session managers, or custom HTTP clients, verify **which call path uses which HTTP client**. Setting timeouts on one template does not guarantee that login, token renewal, and other lease-management tasks share the same request factory.

### When to Choose a Pooled HTTP Client?

The example above clearly demonstrates setting connect and read timeouts. Under high traffic, a pooled HTTP client helps control connection counts, pool-acquire wait times, and resource usage. When switching to Apache HttpClient or another library, check compatibility between **Spring Framework/Spring Vault** and the **HTTP client version** before configuring timing properties. Class names and timeout units can vary across versions.

## 7. Configuration When Using Spring Cloud Vault

If the application uses **Spring Cloud Vault** with its corresponding auto-configuration mechanism, you can configure these properties:

```yaml
spring:
  cloud:
    vault:
      uri: "https://vault.example.internal:8200"
      connection-timeout: 3000 # milliseconds
      read-timeout: 10000      # milliseconds
```

`spring.cloud.vault.connection-timeout` controls the connection wait time; `spring.cloud.vault.read-timeout` controls the read wait time of the HTTP client **auto-configured by Spring Cloud Vault**. These values are illustrative thresholds and should be tuned based on latency, operation type, and system requirements.

Keep these distinctions clear:

- **Spring Vault** is the library providing `VaultTemplate` and operations; if you instantiate the template manually, you supply a transport with your desired timeouts.
- **Spring Cloud Vault** integrates Vault configuration with Spring Boot/Spring Cloud; `spring.cloud.vault.*` properties only take effect when that integration component is actually active.
- **Spring Config Data `vault://`**, if enabled, is a configuration import syntax. It does not replace `https://` in `spring.cloud.vault.uri`, nor is it a timeout setting.

Do not rely on default timeout values without checking the documentation for the **deployed version**; how the HTTP client is constructed and its defaults can vary with dependencies and configuration.

## 8. Choosing Timeout Thresholds by Operation and Fault Tolerance

There is no single optimal connect/read timeout pair for every workload. Start from the **application's response time budget** and measured metrics:

| Operation | Characteristics | Considerations |
| --- | --- | --- |
| Reading KV secrets at startup | Directly affects startup duration | Set clear wait limits and decide whether startup may proceed if Vault fails. |
| Reading KV secrets during user requests | Affects latency and active thread count | Keep total time within the request budget; consider caching/architecture to reduce Vault dependency if suitable. |
| Workload authentication | Determines whether the app obtains a token | Monitor both the login request and transport wait times. |
| Token/lease renewal | Runs near expiration time | Timeouts, retries, and renewal schedule need enough safety margin before expiry; timeouts do not extend TTL. |
| Transit encryption/decryption | May sit on a latency-sensitive path | Measure p95/p99, concurrency, and latency when Vault is under load. |
| PKI issue/renew | May take longer than a KV read | Consider suitable timeouts for certificate issuance APIs and handle consequences when a client gives up. |

A practical selection workflow:

1. Measure connection time and p95/p99 latency for each call group under normal and peak load.
2. Define the business or startup time budget, including retries and backoff if used.
3. Choose a connect timeout fast enough to detect unreachable endpoints, and a read timeout suited to the slowest permitted operation.
4. If using a pool, cap the connection count and pool-acquire wait time; never let the queue grow unbounded.
5. Test scenarios with a slow Vault, network loss, standby/leader failover, proxy connection drops, and misconfigured CA/TLS.

The 3-second/10-second figures above are **not mandatory recommendations**. An application with a 500 ms SLA, a background batch job, and an automated PKI issuance service may require very different settings.

## 9. Timeouts, Retries, and Token/Lease Lifecycles

### 9.1. Do Not Retry Every Error the Same Way

A timeout is a **transport error**: the application did not receive a result in time. It **does not prove** that Vault never processed the request.

For example:

- A `GET` to read a KV value can generally be retried on transient network errors, provided attempts and backoff are bounded.
- Requests that issue tokens, generate dynamic credentials, or issue PKI certificates may have succeeded on Vault even though the client hit a read timeout waiting for the response. Uncontrolled retries can create duplicate resources.
- Retrying Transit encrypt can produce a different ciphertext due to the encryption mechanism; do not assume retrying every POST yields the same result.

Before retrying, evaluate the **idempotency** of the specific API, cap retry attempts, use backoff with jitter, and enforce a total time budget. Never turn a Vault hiccup into hundreds of concurrent retry requests.

### 9.2. TTL and HTTP Wait Time Are Different Concepts

Token TTL, lease duration, and renew/revoke timing belong to the **credential lifecycle**. Connect and read timeouts only affect the HTTP client while executing the relevant request.

For example, if a token has only 5 seconds left before expiration and a renew call has a 15-second read timeout, the request can finish after the token has already expired. Configure the renewal schedule early enough and monitor renewal errors, rather than assuming a longer timeout extends token lifetime.

**Do not use read timeout as a substitute for TTL**, and do not interpret `HTTP 403` as a timeout error: an HTTP error with a status code returned by Vault or a proxy requires inspecting authentication, policy, namespace, and token status.

## 10. Diagnostics and Error Observability

Common symptoms include:

| Symptom | Stage to Check | Suggested Action |
| --- | --- | --- |
| `UnknownHostException` | DNS | Verify hostname resolution from the application runtime and internal DNS. |
| `ConnectException: Connection refused` | TCP/port | Check listener, ingress/Service, port, and firewall. |
| `connect timed out` | TCP connection or client connect layer | Check routing, network, target address, and connect timeout. |
| `Read timed out` | Waiting for data | Check Vault latency, proxy/LB idle timeout, slow operations, and read timeout. |
| Timeout waiting for a connection from pool | Queue inside HTTP client | Check pool size, busy connections, unreleased requests, and pool-acquire timeout. |
| `SSLHandshakeException` | TLS | Check scheme, SAN hostname, CA chain, and truststore. |
| HTTP `403` or `404` | HTTP response reached the client | Check token/policy, mount, KV version, and API path; this is not a connect/read timeout. |
| HTTP `429`, `5xx` | Vault/proxy returned an error status | Check rate limits/system load and API-appropriate retry policies. |

In Spring applications, low-level network errors may be wrapped in HTTP client or Spring exceptions (such as `ResourceAccessException`). When logging, preserve the **root cause**, operation name, and timeout type for investigation, while **never logging Vault tokens, secrets, private keys, sensitive request bodies, or full authentication headers**.

Useful metrics include p50/p95/p99 Vault call duration, connect/read/pool timeout rates, queued request counts, busy and idle connection counts, per-operation failure rates, and renewals occurring near expiry. Observing these together distinguishes a genuinely slow Vault, an undersized connection pool, and network issues.

## 11. Testing and Verifying Configuration

### 11.1. Checking the Network Path with the CLI

You can use `curl` to verify the endpoint before running the Java application:

```bash
# Check the Vault HTTP API; use --cacert when the endpoint uses an internal CA.
curl --verbose \
  --connect-timeout 3 \
  --max-time 12 \
  --cacert /etc/ssl/certs/vault-ca.pem \
  "https://vault.example.internal:8200/v1/sys/health"
```

`--connect-timeout` is the connection phase limit enforced by **curl**; `--max-time` is the maximum time for the entire **curl** operation. This illustrates the difference between a connect timeout and an overall deadline; it does **not** mean Spring Vault understands those two curl flags.

The `/v1/sys/health` endpoint may return an HTTP status other than `200` depending on initialized/sealed/standby state; receiving an HTTP response proves you reached an HTTP endpoint, not that Vault is ready for every operation.

### 11.2. Testing the Application Against Each Failure Mode

| Simulated Scenario | Expected Behavior to Verify |
| --- | --- |
| Unreachable address/port | An error is reported and the thread does not block indefinitely; distinguish refused from timeout. |
| Mock HTTP server intentionally delays response | Read timeout is enforced in the client that `VaultTemplate` actually uses. |
| Connection pool exhausted | Requests waiting for a connection have a bounded wait (if supported by the client). |
| Wrong TLS hostname/CA | TLS verification error preserves its root cause; certificate checks are never silently bypassed. |
| Vault returns `403`, `404`, or `5xx` | Application handles it according to HTTP status/API rather than misclassifying it as a read timeout. |
| Vault slow during login or renew | Fail/retry policy and token/lease schedule operate within the time budget. |

When mocking slow responses, use a mock HTTP server with controlled delay on a Vault API endpoint, invoke it using the **application's actual client configuration**, and inspect the exception type, observed duration, retry count, and released connections. Integration testing against a real Vault remains necessary for authentication, KV, Transit, PKI, and renewal flows.

## 12. Three Reasoning Scenarios

**Scenario A — Vault immediately rejects TCP:** Java calls `https://vault.example.internal:8200`, the port has no listener, and `Connection refused` arrives after a few milliseconds. Even with a 3-second connect timeout, the client does not wait out the full duration; a timeout is only a **maximum threshold for that stage**, not a mandatory delay.

**Scenario B — Connection succeeds, but PKI takes too long:** Both TCP and TLS complete, and Vault sends no response data for 11 seconds while the read timeout is 10 seconds. The request can fail with a read timeout. Raising the connect timeout from 3 to 30 seconds will not fix the cause; measure latency, tune the read timeout, and assess whether the PKI operation might already have completed on the Vault side.

**Scenario C — Vault is healthy, but the pool is out of connections:** Ten requests hold all ten connections in the pool; the next request must wait. A 3-second connect timeout does not bound this queue if the pool has its own acquire mechanism. Configure a pool-acquire timeout, manage resources properly, and review concurrent load.

### Key Takeaway

When configuring Spring Vault, answer four questions: **how long to wait for TCP connection setup, how long to wait for response data, how long to wait for a connection from the pool, and how long the entire business operation may take.** Use transport connect/read timeouts for the first two stages, and add pool timeouts or an overall deadline when the architecture requires them. Finally, test login, KV, Transit, PKI, and token/lease paths to verify that wait limits and retries fit each API.
