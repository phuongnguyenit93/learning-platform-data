# Configuring TLS, Timeouts, Retries, and JDK Compatibility

> **Chapter:** Java Client  
> **Scope:** Configuring secure connections and reliability for InfluxDB Java clients: TLS certificate verification, using private CAs, distinguishing server TLS from mTLS, setting connect/read/write/query timeouts, designing write retries, and choosing a JDK compatible with client v1, v2, or v3.
>
> **Expected outcomes:** Use HTTPS with hostname/certificate verification; configure truststores or PEM CAs per client; understand mTLS support limitations; set timeouts per operation type; avoid retries that cause duplicate writes or data loss; and choose a JDK meeting both library and TLS runtime requirements.

## 1. Security and Connection Reliability Model

A Java connection to InfluxDB typically spans several independent layers:

1. **TCP connect:** opening a socket to the endpoint.
2. **TLS handshake:** negotiating protocol, cipher suite, and verifying the server certificate.
3. **Application authentication:** sending tokens or credentials at the HTTP/gRPC layer.
4. **Request/response:** sending Line Protocol, receiving write results, or reading query streams.
5. **Retry:** deciding whether to resend a request after transient failures.

Do not collapse these layers into a single timeout value or a single SSL switch.

| Mechanism | Purpose | Configuration example |
| --- | --- | --- |
| TLS server authentication | Client verifies the connected server is a valid endpoint | HTTPS, truststore/JVM trust roots, PEM CA |
| mTLS | Server verifies client identity via certificate | Client certificate + private key in keystore |
| Token authentication | Server authorizes database/API access | Authorization token |
| Connect timeout | Caps connection establishment time | 5 seconds |
| Read/query timeout | Caps waiting time for data or query results | 30–60 seconds |
| Write timeout | Caps time to send a batch/request | 15–30 seconds |
| Retry policy | Retries transient errors within a defined budget | Exponential backoff, jitter, Retry-After |

TLS does not replace tokens. mTLS does not replace database permissions. A timeout does not cancel a write already committed by the server; the client may simply have lost the response. Retries must therefore account for the possibility that the initial request already succeeded.

### 1.1. TLS Server Authentication and mTLS Differ

With standard TLS:
- The server presents its certificate.
- The client validates the certificate chain against its trust store.
- The client verifies the hostname matches the Subject Alternative Name (SAN).
- Once the handshake completes, both sides use an encrypted channel.

With mTLS:
- The client also presents its own certificate.
- The server validates the client certificate against the server-side trust store.
- The corresponding private key must be held on the client and used during the handshake.

A PEM CA file used to trust the server certificate is not a client certificate. Adding a CA to the truststore alone does not enable mTLS.

### 1.2. Common TLS Errors

| Error | Common cause | Troubleshooting direction |
| --- | --- | --- |
| PKIX path building failed | JVM does not trust the CA that signed the server certificate | Check chain and truststore |
| Certificate expired/not yet valid | Certificate expired or machine clock is wrong | Check certificate validity dates and NTP |
| No subject alternative DNS name | Host in URL does not match SAN | Use a hostname matching the certificate |
| Handshake failure | Incompatible TLS version/cipher or server requires mTLS | Check TLS policy and client certificate |
| Unknown CA | Missing root/intermediate CA in trust chain | Install the complete CA chain |
| Connection reset during handshake | Proxy, firewall, or server closed the socket | Check network and proxy logs |

Never resolve PKIX errors by disabling certificate checks in production. Fix the trust chain, hostname, or server certificate instead.

---

## 2. Configuring TLS for the InfluxDB 3 Java Client

### 2.1. Using HTTPS with a Public CA

If the server uses a certificate signed by a public CA trusted by the JDK, simply use an HTTPS URL:

~~~java
ClientConfig config = new ClientConfig.Builder()
    .host("https://influx.example.com")
    .token(System.getenv("INFLUX_TOKEN").toCharArray())
    .database("telemetry")
    .build();

try (InfluxDBClient client = InfluxDBClient.getInstance(config)) {
    // Perform writes/queries here.
}
~~~

The JVM uses the runtime's default trust roots. The hostname in the URL must match the certificate's SAN.

### 2.2. Using a Private CA in PEM Format

The InfluxDB 3 Java client provides **sslRootsFilePath** to point to a certificate roots file in PEM format. Example:

~~~java
ClientConfig config = new ClientConfig.Builder()
    .host("https://influx.internal.example")
    .token(System.getenv("INFLUX_TOKEN").toCharArray())
    .database("telemetry")
    .sslRootsFilePath("/etc/pki/influxdb/internal-ca-chain.pem")
    .disableServerCertificateValidation(false)
    .build();

try (InfluxDBClient client = InfluxDBClient.getInstance(config)) {
    // Perform writes/queries.
}
~~~

Key points to remember:
- The PEM file contains the CA(s) to trust when verifying the server certificate.
- The path must exist and be readable by the Java process.
- The server certificate must supply the full intermediate chain per deployment configuration.
- **disableServerCertificateValidation** defaults to `false`; keep certificate validation enabled.
- Do not confuse the CA file with the private key or client certificate used for mTLS.

### 2.3. Do Not Unintentionally Leave Query Timeouts Unbounded

In the v3 client's `ClientConfig`:
- **writeTimeout** sets the default timeout for the REST Write API.
- **queryTimeout** sets the default gRPC deadline for the Query API.
- If `queryTimeout` is `null`, queries may wait or run indefinitely.
- The legacy **timeout()** property was deprecated as of v1.4.0; use the clearer `writeTimeout()` and `queryTimeout()`.

Example:

~~~java
ClientConfig config = new ClientConfig.Builder()
    .host("https://influx.example.com")
    .token(System.getenv("INFLUX_TOKEN").toCharArray())
    .database("telemetry")
    .sslRootsFilePath("/etc/pki/influxdb/internal-ca-chain.pem")
    .writeTimeout(Duration.ofSeconds(20))
    .queryTimeout(Duration.ofSeconds(45))
    .build();
~~~

Choosing 20 seconds for writes and 45 seconds for queries is an illustrative baseline only. Measure batch durations, response sizes, and real latencies before setting production values.

### 2.4. Limitations on mTLS in the v3 Client

`ClientConfig` exposes properties for CA roots, server certificate verification, timeouts, proxies, and interceptors. This configuration API does not expose dedicated setters for a client certificate/private key.

Therefore:
- Do not treat **sslRootsFilePath** as mTLS configuration.
- If mTLS is mandatory, verify transport configuration capabilities in the exact client version being used and test the handshake end-to-end before deploying.
- If the transport does not support client certificates in a documented way, consider an internal gateway/proxy handling client-side mTLS and fully verified TLS to InfluxDB.
- Never substitute disabling server certificate validation for mTLS.

### 2.5. No Built-In General Retry Policy in ClientConfig

v3 `ClientConfig` offers separate write/query timeouts, but does not expose a builder option group equivalent to the v2 client's `WriteOptions` retry settings. Do not copy v2 retry APIs into the v3 client.

If the application needs retries:
- Place retry logic in the layer calling the client.
- Cap the retry count and total retry duration.
- Honor `Retry-After` when returned by the API.
- Retry only potentially transient errors.
- Design idempotent writes or reconciliation mechanisms when it is unknown whether the server committed the request.

---

## 3. Configuring TLS and Timeouts for the InfluxDB 2 Java Client

### 3.1. Using HTTPS with Default CAs

For servers with valid public certificates, configure an HTTPS endpoint:

~~~java
InfluxDBClientOptions options = InfluxDBClientOptions.builder()
    .url("https://influx.example.com")
    .authenticateToken(System.getenv("INFLUX_TOKEN").toCharArray())
    .org("operations")
    .bucket("telemetry")
    .build();

try (InfluxDBClient client = InfluxDBClientFactory.create(options)) {
    // Query or write.
}
~~~

The client uses an OkHttp-based HTTP transport. When a custom trust manager is needed, client options allow passing an **OkHttpClient.Builder**.

### 3.2. Setting Connect/Read/Write Timeouts

The InfluxDB 2 Java client supports connection string parameters:
- **connectTimeout:** connection establishment timeout.
- **readTimeout:** timeout waiting for read data.
- **writeTimeout:** timeout sending the request.
- Connection string values are in milliseconds; properties files may use `ms`, `s`, or `m` units per the README.

Connection string example with illustrative values:

~~~java
InfluxDBClientOptions options = InfluxDBClientOptions.builder()
    .connectionString(
        "https://influx.example.com" +
        "?connectTimeout=5000" +
        "&readTimeout=30000" +
        "&writeTimeout=15000"
    )
    .authenticateToken(System.getenv("INFLUX_TOKEN").toCharArray())
    .org("operations")
    .bucket("telemetry")
    .build();
~~~

The v2 client README states default connect/read/write timeouts are 10,000 ms. Do not rely on defaults for all workloads; large queries, streaming, and batch writes have different timing profiles.

### 3.3. Customizing OkHttp for a Private CA

When a PKCS12/JKS truststore or custom TLS context is required, build an `OkHttpClient.Builder` and pass it into client options. The following snippet illustrates a truststore containing the CA signing the server certificate:

~~~java
KeyStore trustStore = KeyStore.getInstance("PKCS12");
try (InputStream in = Files.newInputStream(
        Path.of("/etc/pki/influxdb/truststore.p12"))) {
    trustStore.load(in, System.getenv("TRUSTSTORE_PASSWORD").toCharArray());
}

TrustManagerFactory tmf = TrustManagerFactory.getInstance(
    TrustManagerFactory.getDefaultAlgorithm());
tmf.init(trustStore);

X509TrustManager trustManager =
    (X509TrustManager) tmf.getTrustManagers()[0];

SSLContext sslContext = SSLContext.getInstance("TLS");
sslContext.init(null, new TrustManager[] { trustManager }, new SecureRandom());

OkHttpClient.Builder http = new OkHttpClient.Builder()
    .sslSocketFactory(sslContext.getSocketFactory(), trustManager)
    .connectTimeout(5, TimeUnit.SECONDS)
    .readTimeout(30, TimeUnit.SECONDS)
    .writeTimeout(15, TimeUnit.SECONDS);

InfluxDBClientOptions options = InfluxDBClientOptions.builder()
    .url("https://influx.internal.example")
    .authenticateToken(System.getenv("INFLUX_TOKEN").toCharArray())
    .org("operations")
    .bucket("telemetry")
    .okHttpClient(http)
    .build();
~~~

The code above configures server trust only. Retain OkHttp's default hostname verification; do not add a `HostnameVerifier` that accepts all hostnames.

### 3.4. mTLS with Custom OkHttp Transport

To use mTLS, in addition to the server truststore, you need a keystore containing the client certificate and private key. Load a `KeyManagerFactory` and pass both key managers and trust managers into the same `SSLContext`:

~~~java
KeyStore clientKeyStore = KeyStore.getInstance("PKCS12");
try (InputStream in = Files.newInputStream(
        Path.of("/run/secrets/influx-client-identity.p12"))) {
    clientKeyStore.load(in, System.getenv("CLIENT_KEYSTORE_PASSWORD").toCharArray());
}

KeyManagerFactory kmf = KeyManagerFactory.getInstance(
    KeyManagerFactory.getDefaultAlgorithm());
kmf.init(clientKeyStore,
    System.getenv("CLIENT_KEYSTORE_PASSWORD").toCharArray());

SSLContext mtlsContext = SSLContext.getInstance("TLS");
mtlsContext.init(
    kmf.getKeyManagers(),
    tmf.getTrustManagers(),
    new SecureRandom()
);

OkHttpClient.Builder mtlsHttp = new OkHttpClient.Builder()
    .sslSocketFactory(
        mtlsContext.getSocketFactory(),
        trustManager
    )
    .connectTimeout(5, TimeUnit.SECONDS)
    .readTimeout(30, TimeUnit.SECONDS)
    .writeTimeout(15, TimeUnit.SECONDS);

InfluxDBClientOptions mtlsOptions = InfluxDBClientOptions.builder()
    .url("https://influx.mtls.internal")
    .authenticateToken(System.getenv("INFLUX_TOKEN").toCharArray())
    .org("operations")
    .bucket("telemetry")
    .okHttpClient(mtlsHttp)
    .build();
~~~

This example shows how to combine TLS key managers and trust managers at the Java/OkHttp layer. The client certificate must be trusted by the server or proxy and granted appropriate permissions. Tokens may still be required for authorization at the InfluxDB layer.

### 3.5. Client Versions and mTLS Support

v2 client 8.0.0 supports providing a custom `OkHttpClient.Builder`. The 8.1.0 changelog currently lists native TLS/mTLS configuration as unreleased; do not assume 8.1.0 native APIs exist in the 8.0.0 artifact.

When using 8.0.0, custom OkHttp transport is the controllable point for TLS configuration. When upgrading to a release with native TLS/mTLS support, read the release notes and remove duplicate configuration per that version's instructions.

---

## 4. Configuring TLS and Timeouts for the InfluxDB 1 Java Client

### 4.1. Using a Custom OkHttpClient.Builder

The v1 client accepts an OkHttp builder directly when creating a connection:

~~~java
OkHttpClient.Builder http = new OkHttpClient.Builder()
    .connectTimeout(5, TimeUnit.SECONDS)
    .readTimeout(30, TimeUnit.SECONDS)
    .writeTimeout(15, TimeUnit.SECONDS)
    .retryOnConnectionFailure(true);

InfluxDB influx = InfluxDBFactory.connect(
    "https://influx-v1.example.com",
    http
);
~~~

This separates connect, read, and write durations. If no builder is passed, the client uses its default transport; production applications should configure values explicitly if latency or payload profiles demand it.

### 4.2. Adding a Truststore for an Internal CA

The v1 client also uses OkHttp. You can create an `SSLContext` from a truststore the same way as in the v2 client section, then configure:

~~~java
OkHttpClient.Builder http = new OkHttpClient.Builder()
    .sslSocketFactory(sslContext.getSocketFactory(), trustManager)
    .connectTimeout(5, TimeUnit.SECONDS)
    .readTimeout(30, TimeUnit.SECONDS)
    .writeTimeout(15, TimeUnit.SECONDS)
    .retryOnConnectionFailure(true);

InfluxDB influx = InfluxDBFactory.connect(
    "https://influx-v1.internal.example",
    http
);
~~~

Use only certificate chains issued by your organization. Keep default hostname verification. Do not copy SSL snippets with no-op hostname verifiers or trust-all managers from test scripts into production.

### 4.3. Transport Retries and Batch Retries Are Two Different Layers

OkHttp's **retryOnConnectionFailure** option handles certain connection failures at the HTTP transport layer. It is not a business retry policy for every HTTP status code or batch write.

The v1 client has a batch mode that retries on write errors. When batching is enabled, data accumulates in a buffer; if a batch fails due to network/server overload, the client can wait a batch interval and resend. The buffer is bounded; when full, the oldest data may be discarded according to configuration.

Do not treat enabling `retryOnConnectionFailure` as a guarantee that all points were written. Use batch error callbacks/logs and proper lifecycle flush/close to verify outcomes.

---

## 5. Timeouts: Choosing by Operation Type

### 5.1. Distinguishing Timeout Types

| Timeout | When measurement starts | When exceeded |
| --- | --- | --- |
| Connect | When opening socket to server | Connection could not be established in allowed time |
| TLS handshake | During TLS handshake phase | Secure connection failed to complete; typically affected by transport connect/network timeouts |
| Read | When waiting for next bytes from server | Response stalled or server sent no more data within limit |
| Write | When sending request body | Client did not finish sending payload within allowed time |
| Query deadline | When starting query RPC | Query is canceled when deadline is reached |
| Retry budget | From first failure until retry time expires | Client stops retrying batch |

Read timeout is not necessarily the total duration of a streaming query. As long as the server continues sending data steadily, a long response can run longer than the read timeout. Query deadline or call timeout is what caps total operation duration.

### 5.2. Choosing Timeouts by Workload

The following values are starting points for benchmarking, not universal defaults for every server:

| Workload | Connect | Read/query | Write |
| --- | ---: | ---: | ---: |
| Health check | 2–5 seconds | 2–5 seconds | Not applicable |
| Short dashboard | 5 seconds | 10–30 seconds | Not applicable |
| Medium analytical query | 5–10 seconds | 30–60 seconds | Not applicable |
| Batch telemetry | 5 seconds | Per expected response | 15–30 seconds |
| Large backfill | 10 seconds | Per partition size | Per batch size |

Do not set timeouts so low that normal batches time out and retry endlessly. Also do not leave timeouts unbounded for synchronous calls on web request threads.

### 5.3. Calculating Total Time Budget

If a write has:
- Per-attempt timeout of 15 seconds.
- 5 retries.
- Increasing backoff between attempts.

Total elapsed time can be many times longer than 15 seconds. Therefore:
- The retry budget must be smaller than or aligned with the caller's deadline.
- Background writers can have longer budgets than synchronous web requests.
- On application shutdown, allow enough flush/close time to send pending batches.
- Do not allow infinite retries that hold buffers and memory indefinitely.

---

## 6. Retries: Distinguishing Transient Errors from Permanent Errors

### 6.1. Errors to Consider Retrying

| Error | Recommended action |
| --- | --- |
| HTTP 429 / server backpressure | Honor `Retry-After`; retry with backoff |
| HTTP 5xx | Bounded retry if request is safe to repeat |
| Connection reset / temporary network error | Bounded retry with jitter |
| Transient DNS/network | Bounded retry; simultaneously inspect infrastructure |
| HTTP 400 from Line Protocol/schema | Do not retry raw payload; fix data |
| HTTP 401/403 | Do not retry; fix token/permissions |
| Invalid TLS certificate | Do not retry continuously; fix trust chain/hostname/certificate |
| Query syntax error | Do not retry; fix query |

Retrying a configuration error or malformed data only increases load and obscures the root cause.

### 6.2. Exponential Backoff and Jitter

Exponential backoff increases wait time across consecutive failures. Jitter adds randomness so multiple clients do not retry at the same instant.

An illustrative strategy:
- First wait around 1–2 seconds.
- Next wait around 2–4 seconds.
- Next wait around 4–8 seconds.
- Cap at a ceiling, e.g., 30 seconds.
- Stop after a fixed attempt count or total elapsed time.

If the server returns `Retry-After`, honor the server-requested delay rather than retrying earlier.

### 6.3. Retries Do Not Guarantee Exactly-Once

Common scenario:
1. Client sends a batch.
2. Server writes the batch successfully.
3. Response is lost due to a network reset.
4. Client sees a timeout and resends.

The client cannot be certain whether the first request committed. Retrying can therefore repeat the write.

To mitigate risk:
- Use stable timestamps for the same event/measurement.
- Keep tag set and field identity stable.
- Use an event ID or sequence tag when business deduplication is required.
- Do not retry side effects outside InfluxDB without an idempotency key.
- Monitor retried batch counts and permanently failed write counts.

In InfluxDB, points sharing the same measurement/table, tag set, and timestamp have field-merging semantics; that can make retrying certain metric writes safer, though it does not turn every pipeline into exactly-once. If a retry carries a different payload, fields may be overwritten/merged per engine semantics and processing order.

---

## 7. Retries in Each Java Client

### 7.1. InfluxDB 2: WriteOptions for Batched Write API

The v2 client provides `WriteOptions` to control batching and retries. Options include:
- `batchSize`.
- `flushInterval`.
- `retryInterval`.
- `jitterInterval`.
- `maxRetries`.
- `maxRetryDelay`.
- `maxRetryTime`.
- `exponentialBase`.
- `bufferLimit`.
- backpressure strategy.

Example configuration for `WriteApi`:

~~~java
WriteOptions writeOptions = WriteOptions.builder()
    .batchSize(1000)
    .flushInterval(1000)
    .retryInterval(5000)
    .maxRetries(5)
    .maxRetryDelay(125000)
    .maxRetryTime(180000)
    .exponentialBase(2)
    .bufferLimit(10000)
    .build();

WriteApi writeApi = client.makeWriteApi(writeOptions);
~~~

Time values in `WriteOptions` are in milliseconds. The example values express up to 5 retries, a 125-second maximum delay, and a 180-second total retry budget; tune according to SLA and ingest capacity.

Several API-documented defaults:
- `batchSize` 1000.
- `flushInterval` 1000 ms.
- `retryInterval` 5000 ms.
- `jitterInterval` 0.
- `bufferLimit` 10,000.
- Default backpressure strategy `DROP_OLDEST`.

Pay special attention to `DROP_OLDEST`: if the buffer fills, older data may be discarded to accept newer data. If losing metrics is unacceptable, monitor buffers/backpressure, choose a suitable strategy, and place a durable queue in the ingest layer.

When the application shuts down, flush/close `WriteApi` and close the client per lifecycle. If using blocking `WriteApi`, check synchronous error handling; do not assume every Write API variant shares the same retry behavior.

### 7.2. InfluxDB 2: Retry-After and Bounding Retries

`WriteOptions` honors `Retry-After` returned by the server when present. The configured retry interval acts as the fallback delay when the server omits this header.

Do not increase `maxRetries` indefinitely. Excessive retries can:
- Leave batches stale longer.
- Consume extra buffer memory.
- Increase telemetry latency.
- Trigger a burst when the server recovers.

Bound retries by total time and buffer capacity; emit metrics for retry counts, dropped batches, and flush durations.

### 7.3. InfluxDB 1: Batch Retries

The v1 client has `BatchOptions` and batch writing. Client docs describe two handling modes:
- One-shot: report errors to the application when a batch fails.
- Retry-on-error: wait a batch interval and resend the batch when errors may be transient.

Example enabling batching:

~~~java
InfluxDB influx = InfluxDBFactory.connect(
    "https://influx-v1.example.com",
    http
);

influx.enableBatch(
    BatchOptions.DEFAULTS
        .actions(1000)
        .jitterDuration(500)
);
~~~

Batch buffers are bounded. For the queue accumulating pending writes, `dropActionsOnQueueExhaustion` defaults to `false`, meaning write calls can block waiting for space; if enabled, new writes may be dropped and `droppedActionHandler` is called. Separately, the retry buffer holding points from failed batches is also bounded; if the retry buffer fills, the oldest points may be discarded. Monitor errors/backpressure and call `close`/`flush` in the lifecycle to avoid losing buffered data.

### 7.4. InfluxDB 3: Application-Layer Retries

The v3 client `ClientConfig` currently provides `writeTimeout`/`queryTimeout` and TLS roots, but does not expose a general retry settings group like v2's `WriteOptions`.

With the v3 client:
- Wrap write operations with an application-layer retry policy if required by business needs.
- Retry HTTP 429 after waiting `Retry-After`.
- Retry certain 5xx or transient connection errors with backoff and jitter.
- Do not retry 400, 401, 403, or certificate validation errors.
- Keep timestamps/point identity stable and account for the possibility that the server committed before the response was lost.
- Check `writeAcceptPartial`; if the batch allows partial writes, an error response may not mean the entire batch went unwritten.

Do not copy v2's `WriteOptions` API onto the v3 client. Check the public API and release notes of your exact version before adding retries.

---

## 8. JDK and TLS Compatibility

### 8.1. JDK Matrix by Client

| Client | Published baseline | Notes |
| --- | --- | --- |
| InfluxDB 3 Java | Java 17; README states compatibility up to Java 25 | Apache Arrow requires opening JDK internals; JDK 25 needs an extra flag per README |
| InfluxDB 2 Java 7.x/8.x | Java 17+ | 7.0.0 dropped support for JDK 8 and 11 |
| InfluxDB 1 Java 2.25 | Java 8+ | Older JDKs need security updates and an appropriate TLS provider |

Do not infer that the v3 client runs on Java 26 just because Java 25 is listed as compatible. When upgrading the JDK, review release notes for the client, Apache Arrow, gRPC, OkHttp, and TLS libraries.

### 8.2. How Does the JDK Affect TLS?

The JDK provides:
- TLS providers and cryptographic algorithms.
- Default trust store.
- Certificate parsing and hostname verification.
- Cipher/protocol policies.
- Security properties.

Even a recent Java client can fail if the runtime uses a very old JDK with expired root CAs, weak cipher suites, or TLS protocols incompatible with the server.

For Java 8:
- Use a vendor-supported Java 8 update release.
- Verify TLS 1.2 and updated CA roots.
- Do not weaken security properties just to connect to old servers.
- Plan a JDK upgrade if the application must enforce modern TLS policies.

### 8.3. JDK 25 and Apache Arrow in the v3 Client

The v3 client README currently requires the JVM argument:

~~~bash
java \
  --add-opens=java.base/java.nio=ALL-UNNAMED \
  -jar application.jar
~~~

For JDK 25, the README also requires:

~~~bash
java \
  --add-opens=java.base/java.nio=ALL-UNNAMED \
  --sun-misc-unsafe-memory-access=allow \
  -jar application.jar
~~~

Place these flags in the application's launcher/container/service configuration. Do not use these flags to disable TLS verification; they are JDK internal access requirements for Arrow.

---

## 9. Connection and Retry Testing Procedure in Test Environments

### Step 1 — Confirm Endpoint and Certificate

- Use an HTTPS URL whose hostname matches the certificate SAN.
- Check certificate expiration and chain completeness.
- Identify whether it uses a public CA or an internal CA.
- If using mTLS, verify client certificate, private key, and server trust policy.

### Step 2 — Verify Truststore

- For v3, configure PEM via `sslRootsFilePath` if a private CA is needed.
- For v2/v1, use the JVM truststore or custom OkHttp `SSLContext`.
- Do not enable `disableServerCertificateValidation`.
- Do not use a no-op `HostnameVerifier`.

### Step 3 — Set Distinct Timeouts

Choose connect/read/write/query timeouts per workload. Set a query deadline for the v3 client since a `null` default `queryTimeout` allows unbounded query execution.

### Step 4 — Simulate Failures

In a test environment:
- Temporarily block the endpoint to test connect timeout.
- Run a sufficiently slow query to test the query deadline.
- Lower the write timeout to observe write failures.
- Send large batches or simulate HTTP 429 to test retries.
- Note that batches may have been accepted by the server before the client timed out.

Never test by breaking TLS or turning off certificate verification in production.

### Step 5 — Verify Data After Retries

- Query back points within the test time range.
- Compare point counts and timestamps.
- Check duplicate event IDs if used.
- Check whether batch buffers still hold pending points or dropped any.
- Correlate server and client logs to determine which writes succeeded.

---

## 10. Practice: Connecting InfluxDB 3 with a Private CA and Explicit Timeouts

Suppose a Java 17 service connects to an internal InfluxDB 3 Core instance:
- Endpoint: `https://influx.internal.example`.
- Server uses a certificate signed by an internal CA.
- CA file mounted at `/etc/pki/influxdb/internal-ca-chain.pem`.
- Write timeout: 20 seconds.
- Query deadline: 45 seconds.

Create the configuration:

~~~java
ClientConfig config = new ClientConfig.Builder()
    .host("https://influx.internal.example")
    .token(System.getenv("INFLUX_TOKEN").toCharArray())
    .database("telemetry")
    .sslRootsFilePath("/etc/pki/influxdb/internal-ca-chain.pem")
    .disableServerCertificateValidation(false)
    .writeTimeout(Duration.ofSeconds(20))
    .queryTimeout(Duration.ofSeconds(45))
    .build();

try (InfluxDBClient client = InfluxDBClient.getInstance(config)) {
    // Write/query test points here.
}
~~~

### Completion Criteria

- [ ] Distinguish TLS server authentication from mTLS.
- [ ] Know how to use HTTPS and verify hostnames.
- [ ] Know how to configure a PEM CA for the v3 client.
- [ ] Know how to use custom OkHttp transport for v2/v1 clients.
- [ ] Know the difference between a truststore and a keystore.
- [ ] Set separate connect/read/write/query timeouts.
- [ ] Know that a `null` `queryTimeout` in the v3 client can leave queries unbounded.
- [ ] Distinguish transport retries from batch retries.
- [ ] Know `WriteOptions` in the v2 client.
- [ ] Know batch retries in the v1 client.
- [ ] Design bounded retries with backoff/jitter while honoring `Retry-After`.
- [ ] Do not assume retries provide exactly-once semantics.
- [ ] Choose a JDK matching the client baseline.
- [ ] Check Arrow JVM flags when using the v3 client.

---

## 11. Production Checklist

### TLS and Certificates

- [ ] Endpoint uses HTTPS.
- [ ] Hostname matches SAN.
- [ ] Server certificate is unexpired and chain is complete.
- [ ] Internal CAs added properly to truststore/PEM.
- [ ] mTLS has a dedicated client certificate/private key if required by server.
- [ ] Certificate validation and hostname verification are not disabled.
- [ ] Tokens stored in secret manager/environment, not hard-coded.

### Timeouts

- [ ] Connect timeout fits network path.
- [ ] Read timeout suffices for responses/streams.
- [ ] Write timeout fits batch sizes.
- [ ] Query deadline set for potentially long queries.
- [ ] Total retry budget does not exceed caller deadline.
- [ ] Shutdown allows time to flush/close batches.

### Retries and Reliability

- [ ] Retries apply only to transient errors.
- [ ] `Retry-After` is honored.
- [ ] `maxRetries` and `maxRetryTime` are set.
- [ ] Exponential backoff and jitter are configured.
- [ ] Buffer overflow/backpressure is monitored.
- [ ] Permanent write failures are surfaced.
- [ ] Retries are designed for idempotency and server-already-committed scenarios.
- [ ] TLS/configuration/auth/schema errors are never retried indefinitely.

### JDK and Runtime

- [ ] Build/runtime JDK meets client baseline.
- [ ] JDK has current security updates and trust roots.
- [ ] V3 client includes version-appropriate Arrow JVM flags.
- [ ] TLS tested with a production-equivalent runtime.
- [ ] Compatibility checked before upgrading JDK or client.

**Remember:** TLS verifies the channel and server identity; mTLS adds the client certificate; tokens authorize access at the InfluxDB layer. Timeouts should separate connect, read, write, and query deadlines. Retries must be bounded, use backoff/jitter, and account for the server possibly committing data before a response was lost. Finally, the JDK is part of TLS and compatibility configuration, not just a compiler version.

## Official References

1. [InfluxDB 3 Java Client — ClientConfig.java](https://github.com/InfluxCommunity/influxdb3-java/blob/main/src/main/java/com/influxdb/v3/client/config/ClientConfig.java) — `sslRootsFilePath`, `disableServerCertificateValidation`, `writeTimeout`, and `queryTimeout`.
2. [InfluxDB 3 Java Client — README](https://github.com/InfluxCommunity/influxdb3-java) — JDK 17–25 and JVM requirements for Apache Arrow.
3. [InfluxDB 2 Java Client — InfluxDBClientOptions.Builder](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/InfluxDBClientOptions.Builder.html) — OkHttp custom transport, connection string, and timeout options.
4. [InfluxDB 2 Java Client — WriteOptions](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/WriteOptions.html) — batch, retry, backpressure, and retry limits.
5. [InfluxDB 2 Java Client — WriteOptions.Builder](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/WriteOptions.Builder.html) — `retryInterval`, `maxRetries`, `maxRetryDelay`, `maxRetryTime`, and `exponentialBase`.
6. [InfluxDB 2 Java Client — Changelog](https://github.com/influxdata/influxdb-client-java/blob/master/CHANGELOG.md) — Java 17 baseline from 7.0.0 and TLS/mTLS status in 8.1.0.
7. [InfluxDB 2 Java Client — Reactive README](https://github.com/influxdata/influxdb-client-java/blob/master/client-reactive/README.md) — default timeouts, `WriteOptions` retries, and backpressure.
8. [InfluxDB 1 Java Client — InfluxDBFactory 2.25 API](https://javadoc.io/static/org.influxdb/influxdb-java/2.25/org/influxdb/InfluxDBFactory.html) — creating connections with custom `OkHttpClient.Builder`.
9. [InfluxDB 1 Java Client — Manual](https://github.com/influxdata/influxdb-java/blob/master/MANUAL.md) — batch writes and retry-on-error.
10. [InfluxDB 1 Java Client — README](https://github.com/influxdata/influxdb-java) — v1 client scope and Java requirements.
