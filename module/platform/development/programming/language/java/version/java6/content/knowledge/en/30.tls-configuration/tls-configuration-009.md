# TLS Configuration — Testing Handshakes, Truststores, and Hostnames by Tool in Use

## Objectives

"SSL handshake failed" is a symptom, not a single root cause. To diagnose HTTPS/TLS, at least three separate questions must be answered:

1. **Is a TLS handshake feasible?** Have both TCP endpoints connected, do they share a TLS protocol and cipher suites, and do they have compatible key agreement and certificates?
2. **Which truststore is the client using?** Does the `TrustManager` actually trust the server's certificate chain; are the issuer, chain, validity dates, `KeyUsage`/`EKU`, and algorithm constraints valid?
3. **Does the hostname/IP match the certificate SAN?** A trusted certificate **must still** be checked against the URL's host or the hostname expected by the client. When a server certificate is issued for `localhost` while the URL uses `127.0.0.1`, a separate **IP SAN** may be required.

This lesson focuses on **which tool is actually making the call**: Java `HttpClient`, `HttpsURLConnection`, low-level `SSLSocket`, JDK `keytool`, curl, OpenSSL `s_client`, and browsers/GUIs. These tools **do not share a single truststore by default**. A certificate check can succeed in OpenSSL yet fail in Java because they use different trust anchors, or vice versa.

After studying this lesson, you can:
- Distinguish TCP/DNS/proxy errors, TLS version/cipher mismatches, certificate trust failures, hostname/SAN mismatches, and missing client certificates in mTLS.
- Use `keytool` to inspect SAN, issuer, fingerprint, validity, and `PrivateKeyEntry` vs. `trustedCertEntry` in PKCS12 stores.
- Export public certificates using `-exportcert -rfc` and build two separate truststores for valid/invalid trust testing **without exporting the server private key**.
- Build an `SSLContext` using `TrustManagerFactory` for clients, distinguishing it from `KeyManagerFactory` for endpoint identity.
- Use `HttpClient.newBuilder().sslContext(...)` and `HttpResponse.sslSession()` to observe the actual TLS protocol/cipher.
- Use `HttpsURLConnection` with instance-level `setSSLSocketFactory`, keeping default hostname verification intact.
- Use raw `SSLSocket` with `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` before the handshake, never assuming a raw TLS socket verifies hostnames by default.
- Use curl `--cacert` and `--resolve` without disabling certificate/hostname verification; inspect the TLS backend via `curl -V`.
- Use OpenSSL `s_client -CAfile -verify_return_error -verify_hostname/-verify_ip`, distinguishing `-servername` (SNI) from hostname verification.
- Run a Java 17+ fixture over HTTPS loopback testing **36/36 assertions** across truststore, hostname, mTLS, and protocol mismatch, executed on OpenJDK 24.

**Special Note:** Present only current knowledge. Use TLS 1.2/1.3, JSSE, `SSLContext`, `SSLParameters`, `TrustManagerFactory`, `KeyManagerFactory`, `PKCS12`, SAN, and still-supported tools. Never recommend SSLv3/TLS 1.0/TLS 1.1, weak ciphers, trust-all, `curl --insecure`, or modifying the host machine's `cacerts` to mask errors. For `HttpsServer`, direct setters on `HttpsParameters` have been deprecated since JDK 23; configure through `SSLParameters` and `setSSLParameters(...)`.

## 1. Layer-by-Layer Handshake Breakdown

```text
https://127.0.0.1:8443/probe
         |
         +--> DNS/proxy routing and TCP connect
         |       FAIL: refused, timeout, bad host, proxy
         v
       TLS hello / supported versions / cipher suites
         |       FAIL: protocol mismatch, cipher mismatch
         v
       Server certificate chain
         |       FAIL: unknown CA, expiry, certificate constraints
         v
       Endpoint identification: URL hostname/IP vs SAN
         |       FAIL: certificate trusted but wrong server name
         v
       Optional client authentication (mTLS)
         |       FAIL: client cert missing/untrusted
         v
       Verified TLS session
         |       HTTP method / route / auth / response
         v
       HTTP 200 / 401 / 403 / 404 / 5xx
```

This is a diagnostic model, not the exact order of every TLS 1.3 handshake message. TLS 1.3 can raise alerts after a point the client views as finishing `startHandshake()`, so mTLS tests must check **both sides exchanging application data** or receiving a valid HTTPS response.

| Observation | Insufficient to Conclude | Check Next |
| --- | --- | --- |
| TCP port open | Valid TLS | Perform TLS handshake |
| Server presents a certificate | Certificate is trusted | Validate chain + trust anchors |
| `keytool -printcert` reads file | Client trusts certificate | Check truststore actually used by the client |
| Trusted cert | URL hostname matches | Compare DNS SAN/IP SAN |
| OpenSSL `s_client` prints "CONNECTED" | Certificate verified | `-verify_return_error` and name check |
| Curl works | Java must work | Compare TLS backend and truststore |
| HTTP 403 | TLS handshake failed | Check application authorization |
| `SSLSession` has protocol | Resource permission is granted | Check authorization separately |

### Why Can Two Different TLS Clients Yield Different Results?

Java SunJSSE typically gets default trust material from JDK `jssecacerts`/`cacerts` or `javax.net.ssl.trustStore`. Curl may use an OpenSSL CA bundle or the Windows native CA store (Schannel). Browsers may use OS trust or their own root program. A Java client may also pass **custom `TrustManager`s** to `SSLContext.init`. Hence "installing an SSL certificate into Java" does not make curl or a browser trust that certificate.

## 2. Distinguishing Server Keystore and Client Truststore

| File in Lesson | Purpose | Contains Private Key? |
| --- | --- | --- |
| `server.p12` | Server TLS identity (`PrivateKeyEntry` + certificate) | **Yes** |
| `other.p12` | Test server identity with a different SAN | **Yes** |
| `client.p12` | Client identity for mTLS | **Yes** |
| `server.pem` | Public certificate exported via `keytool` | No |
| `other.pem` | Different public certificate for negative test | No |
| `trust-good.p12` | Client trusts the exact public server certificate | No |
| `trust-other.p12` | Client trusts only an unrelated public certificate | No |

**`KeyManagerFactory`** supplies the private key/certificate chain so an endpoint **proves its own identity**. **`TrustManagerFactory`** supplies trust anchors and logic so an endpoint **verifies the peer's certificate**.

```text
One-way HTTPS:
server.p12 --> KeyManagerFactory --> server SSLContext
trust-good.p12 --> TrustManagerFactory --> client SSLContext

Mutual TLS:
server.p12 --> server KeyManager
client.p12 --> client KeyManager
trust-good.p12 --> client TrustManager (trusts server)
client certificate --> server TrustManager (trusts client)
```

A standard HTTPS client **never needs the server private key**. If someone suggests copying `server.p12` containing the private key to the client just to fix a PKIX error, that violates secret boundaries. Exporting the public certificate with `keytool -exportcert -rfc` omits the private key and can serve as a PEM test file for curl/OpenSSL.

## 3. Inspecting Certificates with JDK keytool

`keytool` is the JDK's current certificate/keystore management tool. Below is a **local** fixture: RSA 2048 and SHA256withRSA, 2-day certificate validity, using **loopback `127.0.0.1`**, not for the public Internet. The password `demo-only-331-not-for-production` is for testing only; `-storepass` on the command line can be exposed in process listings or shell history. In production, use a secret manager and proper key policies.

### 3.1. Creating Three Identity Certificates (Windows PowerShell)

In a new test directory (containing no real keystores):

```powershell
$env:TLS_DEMO_PASSWORD = "demo-only-331-not-for-production"

keytool -genkeypair -alias server -keyalg RSA -keysize 2048 -sigalg SHA256withRSA -validity 2 -storetype PKCS12 -keystore server.p12 -storepass $env:TLS_DEMO_PASSWORD -keypass $env:TLS_DEMO_PASSWORD -dname "CN=localhost, OU=Test, O=Demo, L=HCMC, ST=HCMC, C=VN" -ext "SAN=ip:127.0.0.1,dns:localhost" -ext "EKU=serverAuth" -noprompt

keytool -genkeypair -alias other -keyalg RSA -keysize 2048 -sigalg SHA256withRSA -validity 2 -storetype PKCS12 -keystore other.p12 -storepass $env:TLS_DEMO_PASSWORD -keypass $env:TLS_DEMO_PASSWORD -dname "CN=other.test, OU=Test, O=Demo, L=HCMC, ST=HCMC, C=VN" -ext "SAN=dns:other.test" -ext "EKU=serverAuth" -noprompt

keytool -genkeypair -alias client -keyalg RSA -keysize 2048 -sigalg SHA256withRSA -validity 2 -storetype PKCS12 -keystore client.p12 -storepass $env:TLS_DEMO_PASSWORD -keypass $env:TLS_DEMO_PASSWORD -dname "CN=demo-client, OU=Test, O=Demo, L=HCMC, ST=HCMC, C=VN" -ext "EKU=clientAuth" -noprompt
```

`server.p12` has both DNS SAN `localhost` **and** IP SAN `127.0.0.1`. `other.p12` intentionally has only DNS SAN `other.test`; when an HTTPS client calls IP URL `127.0.0.1`, this cert must be rejected **even when trusted**. `client.p12` has EKU `clientAuth` for testing mTLS. Never use self-signed test fixtures as public TLS certificates.

### 3.2. Exporting PEM Certificates, Inspecting Fingerprints and SANs

```powershell
keytool -exportcert -rfc -alias server -keystore server.p12 -storetype PKCS12 -storepass $env:TLS_DEMO_PASSWORD -file server.pem
keytool -exportcert -rfc -alias other -keystore other.p12 -storetype PKCS12 -storepass $env:TLS_DEMO_PASSWORD -file other.pem

keytool -printcert -v -file server.pem
keytool -printcert -v -file other.pem
keytool -list -v -keystore server.p12 -storetype PKCS12 -storepass $env:TLS_DEMO_PASSWORD
```

In `-printcert` output, inspect subject, issuer, SHA-256 fingerprint, Valid from/until, **SubjectAlternativeName**, and ExtendedKeyUsage. Do not read CN alone; for a URL with IP `127.0.0.1`, the certificate must carry the matching **IP address SAN**. For `https://localhost`, DNS SAN `localhost` matches.

`-printcert` only **prints contents** and does not verify whether a client trusts that cert. `-exportcert -rfc` exports the public PEM certificate, **never exporting the private key**.

### 3.3. Creating Good and Wrong Truststores (Test)

```powershell
keytool -importcert -alias server -file server.pem -keystore trust-good.p12 -storetype PKCS12 -storepass $env:TLS_DEMO_PASSWORD -noprompt
keytool -importcert -alias other -file other.pem -keystore trust-other.p12 -storetype PKCS12 -storepass $env:TLS_DEMO_PASSWORD -noprompt

keytool -list -v -keystore trust-good.p12 -storetype PKCS12 -storepass $env:TLS_DEMO_PASSWORD
keytool -list -v -keystore trust-other.p12 -storetype PKCS12 -storepass $env:TLS_DEMO_PASSWORD
```

`trust-good` contains alias `server` as a `trustedCertEntry` with no private key; `trust-other` contains only an unrelated certificate. `-noprompt` is appropriate only for **a certificate you generated for testing**, or one whose fingerprint was verified via a trusted channel. Never use it to import an unverified CA into a production truststore.

### 3.4. Linux/macOS Shell

`keytool` commands use identical flags; environment variable export syntax differs. For example:

```bash
export TLS_DEMO_PASSWORD='demo-only-331-not-for-production'

keytool -exportcert -rfc -alias server -keystore server.p12 -storetype PKCS12 -storepass "$TLS_DEMO_PASSWORD" -file server.pem
keytool -printcert -v -file server.pem
keytool -importcert -alias server -file server.pem -keystore trust-good.p12 -storetype PKCS12 -storepass "$TLS_DEMO_PASSWORD" -noprompt
keytool -list -v -keystore trust-good.p12 -storetype PKCS12 -storepass "$TLS_DEMO_PASSWORD"
```

To run the full fixture on POSIX, create all three `.p12` files and export both `.pem` files as on Windows, replacing `$env:TLS_DEMO_PASSWORD` with `"$TLS_DEMO_PASSWORD"`. Do not overwrite files belonging to real services.

## 4. Java HttpClient: Right Truststore, Right SSLContext, Right Hostname

### 4.1. Loading a Dedicated PKCS12 via TrustManagerFactory

```java
KeyStore trust = KeyStore.getInstance("PKCS12");
try (InputStream in = Files.newInputStream(Path.of("trust-good.p12"))) {
    trust.load(in, password);
}
TrustManagerFactory tmf = TrustManagerFactory.getInstance(
        TrustManagerFactory.getDefaultAlgorithm());
tmf.init(trust);

SSLContext tls = SSLContext.getInstance("TLS");
tls.init(null, tmf.getTrustManagers(), new SecureRandom());

HttpClient client = HttpClient.newBuilder()
        .sslContext(tls)
        .connectTimeout(Duration.ofSeconds(3))
        .build();
```

This is a **snippet** (requiring imports and an existing `char[] password`), not a standalone class. Initialize `SSLContext` with **`TrustManager`s holding explicit trust anchors**; never create an `X509TrustManager` that always accepts certificates.

For mTLS, call `SSLContext.init(clientKeyManagers, trustServerManagers, ...)`; `clientKeyManagers` must be loaded from `client.p12` holding the matching private key/cert.

### 4.2. Sending an HTTPS Request and Inspecting the TLS Session

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://127.0.0.1:8443/probe"))
        .timeout(Duration.ofSeconds(6))
        .GET().build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

System.out.println(response.statusCode());
response.sslSession().ifPresent(session -> {
    System.out.println(session.getProtocol());
    System.out.println(session.getCipherSuite());
});
```

Snippet requires a server on port 8443. `HttpResponse.sslSession()` returns `Optional<SSLSession>` for HTTPS responses; the TLS version/cipher is not fixed across all environments. When testing, record what was **actually negotiated**, not just the requested protocol set.

### 4.3. Matrix of Important Positive/Negative Tests

| Server Certificate | Client Trust | URL Host | Expected |
| --- | --- | --- | --- |
| `server.p12` IP SAN=127.0.0.1 | `trust-good` | `127.0.0.1` | **PASS** |
| `server.p12` self-signed | JDK default trust lacking test cert | `127.0.0.1` | **FAIL trust** |
| `server.p12` | `trust-other` | `127.0.0.1` | **FAIL trust** |
| `other.p12` SAN `other.test` only | `trust-other`, trusts exact other cert | `127.0.0.1` | **FAIL hostname** |
| `server.p12`, server NEED client cert | `trust-good`, client lacks keypair | `127.0.0.1` | **FAIL mTLS** |
| `server.p12`, server NEED client cert | `trust-good` + `client.p12` identity, server trusts client | `127.0.0.1` | **PASS mTLS** |
| Server `TLSv1.2` only | Client `TLSv1.3` only | Valid SAN/trust | **FAIL protocol** |

**Key takeaway:** Both the trust-mismatch and hostname-mismatch rows fail, **but for different reasons**. Do not fix a broken SAN by adding another CA; do not fix broken trust by changing the hostname to match CN.

### 4.4. Where Does `javax.net.ssl.trustStore` Apply?

For Java code using the default JSSE trust context, the JVM can be configured via startup options:

```text
-Djavax.net.ssl.trustStore=trust-good.p12
-Djavax.net.ssl.trustStoreType=PKCS12
-Djavax.net.ssl.trustStorePassword=demo-only-331-not-for-production
```

These are **three illustrative startup options**, not three standalone shell commands. Passwords on the command line can be exposed; use only for test fixtures. When an application has passed `builder.sslContext(customTls)`, those JVM options **do not automatically swap** the `TrustManager`s initialized inside `customTls`. Always verify the actual JVM/process/`SSLContext` of the failing client.

**Never import a test leaf certificate into `$JAVA_HOME/lib/security/cacerts` or run `keytool -cacerts`** to alter trust for other applications. Use a separate truststore with fingerprint verification.

## 5. HttpsURLConnection and Raw SSLSocket Differ

### 5.1. HttpsURLConnection

`HttpsURLConnection` remains available in current Java. It performs HTTPS endpoint verification by default. When a custom truststore is needed:

```java
HttpsURLConnection conn = (HttpsURLConnection)
    new URL("https://127.0.0.1:8443/probe").openConnection();
conn.setSSLSocketFactory(tls.getSocketFactory());
conn.setConnectTimeout(3000);
conn.setReadTimeout(6000);
try {
    int status = conn.getResponseCode();
    try (InputStream input = conn.getInputStream()) {
        byte[] payload = input.readAllBytes();
    }
} finally {
    conn.disconnect();
}
```

This is a snippet requiring `SSLContext tls` and imports; the server must be listening on port 8443. **Never** call `conn.setHostnameVerifier((h, s) -> true)` or replace the default verifier to bypass errors. The runnable lesson verifies `HttpsURLConnection` works with valid trust + SAN.

### 5.2. Raw SSLSocket

`SSLSocket` and `SSLEngine` are low-level JSSE APIs. Per the JSSE reference, **raw sockets do not automatically enforce HTTPS hostname identification** like specialized HTTP clients. Before the handshake:

```java
try (SSLSocket socket = (SSLSocket) tls.getSocketFactory()
        .createSocket("127.0.0.1", 8443)) {
    socket.setSoTimeout(5000);
    SSLParameters params = socket.getSSLParameters();
    params.setEndpointIdentificationAlgorithm("HTTPS");
    socket.setSSLParameters(params);
    socket.startHandshake();
    SSLSession session = socket.getSession();
    System.out.println(session.getProtocol());
}
```

This snippet requires `tls` with proper trust managers. `setEndpointIdentificationAlgorithm("HTTPS")` causes trust/hostname validation to run during the TLS handshake per HTTPS rules. If certificate `other.p12` is trusted by the client yet lacks an IP SAN, a raw socket with endpoint identification must **fail**.

### 5.3. SNI Is Not Hostname Verification

SNI tells the server which virtual host name to select a certificate for, yet **does not prove** the selected certificate matches the URL name the user wants to reach. Endpoint identification must still check the SAN. Use matching URL hostname/IP, SNI, and truststore; never skip verification just because SNI was sent.

## 6. Curl: `--cacert` and `--resolve` (Depending on TLS Backend)

First inspect the exact binary being invoked:

```powershell
curl.exe -V
```

In Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`, so use `curl.exe` to invoke the curl CLI. On the QA machine, `curl.exe` was **8.21.0 with the Schannel backend**; `openssl` was not on PATH. Do not assume every machine uses Schannel: OpenSSL-backed curl and the Windows native CA store enforce different policies.

### 6.1. Sample CLI Connection with Explicit Trust

The commands below assume **a separate HTTPS test server is listening on `127.0.0.1:8443`** with the corresponding `server.pem` certificate. The main Java program in Section 8 binds a random port and exits once finished; **you cannot curl it after the program has exited**. To run real CLI commands, keep a separate test server running or adapt the test harness to wait.

```powershell
curl.exe --verbose --cacert server.pem https://127.0.0.1:8443/probe
```

`--cacert` supplies PEM certificate/CA data to verify the peer. For an IP URL, the cert must have **IP SAN=127.0.0.1**. `--verbose` prints TLS/HTTP traces; do not store private data. Never use `curl -k` or `curl --insecure`: disabling peer verification renders positive tests meaningless.

### 6.2. `--resolve` Changes Connection Address, Not URL Hostname

```powershell
curl.exe --verbose --cacert server.pem --resolve localhost:8443:127.0.0.1 https://localhost:8443/probe
```

`--resolve host:port:IP` directs curl to connect to the specified IP address while **keeping the host from the URL** for HTTPS name checking and HTTP `Host` semantics. This is how to test a virtual host before public DNS updates **without bypassing TLS identity**.

Negative case, when the server presents only a cert with SAN `localhost`/`127.0.0.1`:

```powershell
curl.exe --verbose --cacert server.pem --resolve wrong.test:8443:127.0.0.1 https://wrong.test:8443/probe
```

`wrong.test` is not present in the cert, so verification must fail, provided the server does not switch to another cert via SNI. If proxy variables exist in the environment, `--noproxy "*"` forces loopback tests to bypass proxies.

### 6.3. curl (60) Does Not Automatically Mean a Protocol Bug

curl exit code 60 typically indicates a **certificate verification** error, including unknown CA or hostname mismatch depending on backend. Check cert/chain/SAN/trust source first; never fix it with `--insecure`. Schannel curl typically uses native Windows roots, while OpenSSL-backed curl typically uses a CA bundle/file; a JDK `trust-good.p12` **does not automatically become curl's truststore**.

### 6.4. mTLS with curl

curl provides `--cert` and `--key` for client identity matching the backend/format. Never extract production private keys just to run debug commands. If using authorized test PEM keys/certs, restrict file permissions and avoid password/history exposure. The Java fixture below tests mTLS using `KeyManagerFactory` from `client.p12` without exporting private keys.

## 7. OpenSSL `s_client`: Enforce Real Verification, Not Just CONNECTED

`openssl s_client` is a TLS diagnostic tool, **not a full HTTP client**. Per the OpenSSL 3.5 manual, it may continue past verification errors to print diagnostics; **`-verify_return_error`** is required to fail when certificate verification fails. `-servername` only sends SNI and does not replace `-verify_hostname`.

**The OpenSSL commands below are based on official documentation and were not executed in the QA environment because no `openssl` executable was installed.** They assume a test TLS server listening on port 8443 serving a cert matching `server.pem`.

### 7.1. Checking Trusted Certificate and IP SAN

```bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -CAfile server.pem \
  -verify_ip 127.0.0.1 \
  -verify_return_error \
  -brief
```

`-CAfile` accepts PEM CA/trusted certs, not a PKCS12 holding a server private key. `-verify_ip` requires the certificate to match the IP. `-verify_return_error` causes the command to fail on verification errors instead of only printing a warning.

### 7.2. Checking DNS Hostname and SNI Independently

```bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername localhost \
  -CAfile server.pem \
  -verify_hostname localhost \
  -verify_return_error \
  -brief
```

`-servername localhost` = SNI. `-verify_hostname localhost` = check certificate SAN. Negative test:

```bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername wrong.test \
  -CAfile server.pem \
  -verify_hostname wrong.test \
  -verify_return_error \
  -brief
```

When the server still presents a cert valid only for `localhost`/`127.0.0.1`, a wrong hostname must fail. If SNI causes a virtual host to serve another cert, verify the **actual** presented certificate before drawing conclusions.

### 7.3. `-showcerts` Does Not Mean the Chain Is Trusted

`-showcerts` displays certificates sent by the server, without proving those certificates belong to trusted anchors. Also `s_client` may handshake without sending an HTTP request. To check HTTP status/body, use curl or `HttpClient`. When debugging pure TLS, OpenSSL helps separate certificate/handshake issues from routing layers.

## 8. Java 17+ Program Testing Real Handshakes/Truststores/Hostnames

### 8.1. Setup and Methodology

The file **`TlsTrustHostnameDemo.java`** below uses:
- `HttpsServer` (JDK module `jdk.httpserver`) bound solely to `127.0.0.1`, OS-assigned port `0`.
- `java.net.http.HttpClient` sending real HTTPS, no TLS mocking.
- `HttpsURLConnection` with a custom `SSLContext`.
- `SSLSocket` with HTTPS endpoint identification.
- Three certificates `server.p12`/`other.p12`/`client.p12` and two PKCS12 truststores `trust-good.p12`/`trust-other.p12`.
- `SSLContext` + `KeyManagerFactory`/`TrustManagerFactory`; mTLS server requires client identity.
- Timeouts, try-with-resources, and server/executor shutdown after each scenario.

Negative tests **do not require exact exception messages** because TLS messages depend on the JSSE provider/JDK. They verify no valid HTTPS response is received when trust, hostname, or protocol fails. Positive tests verify HTTP 200, UTF-8 body, TLS session, cipher suite, and server principal. Both sides verify mTLS via a request and response body containing the verified client principal.

### 8.2. Complete Source `TlsTrustHostnameDemo.java`

```java
import com.sun.net.httpserver.Headers;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpsConfigurator;
import com.sun.net.httpserver.HttpsExchange;
import com.sun.net.httpserver.HttpsParameters;
import com.sun.net.httpserver.HttpsServer;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.URL;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.security.cert.Certificate;
import java.security.cert.X509Certificate;
import java.time.Duration;
import java.util.List;
import java.util.Arrays;
import java.util.Collection;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLPeerUnverifiedException;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.TrustManagerFactory;

public final class TlsTrustHostnameDemo {
    private static final String BODY = "HTTPS verified 🌏";

    private static KeyStore load(String path, char[] password) throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(Path.of(path))) {
            store.load(in, password);
        }
        return store;
    }

    private static KeyManagerFactory keyManagers(KeyStore store,
                                                  char[] password)
            throws Exception {
        KeyManagerFactory factory = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        factory.init(store, password);
        return factory;
    }

    private static TrustManagerFactory trustManagers(KeyStore store)
            throws Exception {
        TrustManagerFactory factory = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        factory.init(store);
        return factory;
    }

    private static SSLContext serverContext(KeyStore serverKeys, char[] password,
                                            KeyStore trustedClients)
            throws Exception {
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(keyManagers(serverKeys, password).getKeyManagers(),
                trustedClients == null ? null
                        : trustManagers(trustedClients).getTrustManagers(),
                new SecureRandom());
        return context;
    }

    private static SSLContext clientContext(KeyStore serverTrust,
                                            KeyStore clientIdentity,
                                            char[] password)
            throws Exception {
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(clientIdentity == null ? null :
                        keyManagers(clientIdentity, password).getKeyManagers(),
                trustManagers(serverTrust).getTrustManagers(),
                new SecureRandom());
        return context;
    }

    private static final class Fixture implements AutoCloseable {
        final HttpsServer server;
        final ExecutorService workers = Executors.newFixedThreadPool(4);

        Fixture(SSLContext tls, boolean needClientCertificate,
                String[] protocols) throws IOException {
            server = HttpsServer.create(new InetSocketAddress(
                    InetAddress.getByName("127.0.0.1"), 0), 0);
            server.setHttpsConfigurator(new HttpsConfigurator(tls) {
                @Override
                public void configure(HttpsParameters params) {
                    SSLParameters policy =
                            getSSLContext().getDefaultSSLParameters();
                    policy.setProtocols(protocols);
                    policy.setNeedClientAuth(needClientCertificate);
                    params.setSSLParameters(policy);
                }
            });
            server.createContext("/probe", exchange -> {
                try (exchange) {
                    if (!exchange.getRequestMethod().equals("GET")) {
                        exchange.getResponseHeaders().set("Allow", "GET");
                        byte[] bytes = "Method Not Allowed".getBytes(
                                StandardCharsets.UTF_8);
                        exchange.sendResponseHeaders(405, bytes.length);
                        try (OutputStream out = exchange.getResponseBody()) {
                            out.write(bytes);
                        }
                        return;
                    }
                    HttpsExchange tlsRequest = (HttpsExchange) exchange;
                    String principal;
                    try {
                        principal = tlsRequest.getSSLSession()
                                .getPeerPrincipal().getName();
                    } catch (SSLPeerUnverifiedException ignored) {
                        principal = "none";
                    }
                    String answer = "body=" + BODY + "\n"
                            + "tls=" + tlsRequest.getSSLSession().getProtocol()
                            + "\nclient=" + principal + "\n";
                    byte[] bytes = answer.getBytes(StandardCharsets.UTF_8);
                    Headers response = exchange.getResponseHeaders();
                    response.set("Content-Type", "text/plain; charset=UTF-8");
                    exchange.sendResponseHeaders(200, bytes.length);
                    try (OutputStream out = exchange.getResponseBody()) {
                        out.write(bytes);
                    }
                }
            });
            server.setExecutor(workers);
            server.start();
        }

        int port() {
            return server.getAddress().getPort();
        }

        @Override
        public void close() {
            server.stop(0);
            workers.shutdownNow();
        }
    }

    private static HttpClient client(SSLContext tls, boolean tls13Only) {
        HttpClient.Builder builder = HttpClient.newBuilder()
                .sslContext(tls)
                .connectTimeout(Duration.ofSeconds(3))
                .version(HttpClient.Version.HTTP_1_1);
        if (tls13Only) {
            SSLParameters policy = tls.getDefaultSSLParameters();
            policy.setProtocols(new String[]{"TLSv1.3"});
            builder.sslParameters(policy);
        }
        return builder.build();
    }

    private static HttpRequest get(int port) {
        return HttpRequest.newBuilder(URI.create(
                "https://127.0.0.1:" + port + "/probe"))
                .timeout(Duration.ofSeconds(6)).GET().build();
    }

    private static HttpResponse<String> send(HttpClient client, int port)
            throws Exception {
        return client.send(get(port), HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));
    }

    private static boolean sendFails(HttpClient client, int port) {
        try {
            send(client, port);
            return false;
        } catch (IOException expected) {
            return true;
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new AssertionError(interrupted);
        } catch (Exception unexpected) {
            throw new AssertionError(unexpected);
        }
    }

    private static boolean httpsUrlWorks(SSLContext tls, int port)
            throws IOException {
        HttpsURLConnection conn = (HttpsURLConnection)
                new URL("https://127.0.0.1:" + port + "/probe")
                        .openConnection();
        conn.setSSLSocketFactory(tls.getSocketFactory());
        conn.setConnectTimeout(3000);
        conn.setReadTimeout(6000);
        try {
            if (conn.getResponseCode() != 200) return false;
            try (InputStream in = conn.getInputStream()) {
                return new String(in.readAllBytes(), StandardCharsets.UTF_8)
                        .contains("body=" + BODY);
            }
        } finally {
            conn.disconnect();
        }
    }

    private static String rawSocketProtocol(SSLContext tls, int port)
            throws IOException {
        try (SSLSocket client = (SSLSocket) tls.getSocketFactory()
                .createSocket("127.0.0.1", port)) {
            client.setSoTimeout(5000);
            SSLParameters policy = client.getSSLParameters();
            policy.setEndpointIdentificationAlgorithm("HTTPS");
            client.setSSLParameters(policy);
            client.startHandshake();
            return client.getSession().getProtocol();
        }
    }

    private static boolean rawSocketFails(SSLContext tls, int port) {
        try {
            rawSocketProtocol(tls, port);
            return false;
        } catch (IOException expected) {
            return true;
        }
    }

    private static boolean hasIpSan(X509Certificate cert)
            throws Exception {
        Collection<List<?>> names = cert.getSubjectAlternativeNames();
        if (names == null) return false;
        for (List<?> name : names) {
            if (Integer.valueOf(7).equals(name.get(0))
                    && "127.0.0.1".equals(name.get(1))) {
                return true;
            }
        }
        return false;
    }

    private static void check(String name, boolean result) {
        if (!result) throw new AssertionError(name);
        System.out.println(name + "=true");
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 6) {
            throw new IllegalArgumentException(
                    "server.p12 other.p12 client.p12 trust-good.p12 "
                            + "trust-other.p12 server.pem");
        }
        String secret = System.getenv("TLS_DEMO_PASSWORD");
        if (secret == null || secret.isBlank()) {
            throw new IllegalStateException("Set TLS_DEMO_PASSWORD for demo");
        }
        char[] password = secret.toCharArray();
        try {
            KeyStore serverKeys = load(args[0], password);
            KeyStore otherKeys = load(args[1], password);
            KeyStore clientKeys = load(args[2], password);
            KeyStore trustGood = load(args[3], password);
            KeyStore trustOther = load(args[4], password);
            Certificate serverCert = serverKeys.getCertificate("server");
            Certificate otherCert = otherKeys.getCertificate("other");
            Certificate clientCert = clientKeys.getCertificate("client");
            check("serverPrivateKeyPresent",
                    serverKeys.isKeyEntry("server"));
            check("otherPrivateKeyPresent", otherKeys.isKeyEntry("other"));
            check("clientPrivateKeyPresent", clientKeys.isKeyEntry("client"));
            check("trustGoodContainsCertOnly",
                    trustGood.isCertificateEntry("server")
                    && !trustGood.isKeyEntry("server"));
            check("trustOtherContainsCertOnly",
                    trustOther.isCertificateEntry("other")
                    && !trustOther.isKeyEntry("other"));
            check("trustedServerCertMatches",
                    serverCert.equals(trustGood.getCertificate("server")));
            check("unrelatedCertDiffers", !serverCert.equals(otherCert));
            check("serverIpSanPresent",
                    hasIpSan((X509Certificate) serverCert));
            check("otherIpSanMissing",
                    !hasIpSan((X509Certificate) otherCert));
            ((X509Certificate) serverCert).checkValidity();
            check("serverCertCurrentlyValid", true);
            check("serverPemExported",
                    Files.readString(Path.of(args[5]),
                            StandardCharsets.US_ASCII)
                            .contains("BEGIN CERTIFICATE"));

            SSLContext trusted = clientContext(trustGood, null, password);
            SSLContext unrelated = clientContext(trustOther, null, password);
            SSLContext withIdentity = clientContext(trustGood, clientKeys, password);
            SSLContext plainServer = serverContext(serverKeys, password, null);
            SSLContext wrongNameServer = serverContext(otherKeys, password, null);
            SSLContext mtlsServer = serverContext(serverKeys, password, clientKeys);

            try (Fixture server = new Fixture(plainServer, false,
                    new String[]{"TLSv1.3", "TLSv1.2"})) {
                check("serverLoopbackOnly",
                        server.server.getAddress().getAddress().isLoopbackAddress());
                check("serverPortEphemeral", server.port() > 0);
                check("httpsConfiguratorInstalled",
                        server.server.getHttpsConfigurator() != null);
                HttpResponse<String> ok = send(client(trusted, false), server.port());
                check("trustedClientHttp200", ok.statusCode() == 200);
                check("trustedBodyVisible",
                        ok.body().contains("body=" + BODY));
                check("serverPeerClientNone",
                        ok.body().contains("client=none\n"));
                check("responseContentType",
                        ok.headers().firstValue("Content-Type").orElse("")
                            .equalsIgnoreCase("text/plain; charset=UTF-8"));
                check("clientSslSessionAvailable", ok.sslSession().isPresent());
                String proto = ok.sslSession().orElseThrow().getProtocol();
                check("negotiatedProtocolModern",
                        proto.equals("TLSv1.3") || proto.equals("TLSv1.2"));
                check("serverPeerCertSubject",
                        ok.sslSession().orElseThrow().getPeerPrincipal()
                                .getName().contains("CN=localhost"));
                check("cipherSuiteNotEmpty", !ok.sslSession()
                        .orElseThrow().getCipherSuite().isBlank());
                check("httpsUrlConnectionWorks",
                        httpsUrlWorks(trusted, server.port()));
                String rawProto = rawSocketProtocol(trusted, server.port());
                check("rawSocketEndpointVerified",
                        rawProto.equals("TLSv1.3") || rawProto.equals("TLSv1.2"));
                check("defaultTrustRejectsSelfSigned",
                        sendFails(HttpClient.newHttpClient(), server.port()));
                check("unrelatedTrustRejectsServer",
                        sendFails(client(unrelated, false), server.port()));
            }

            try (Fixture server = new Fixture(wrongNameServer, false,
                    new String[]{"TLSv1.3", "TLSv1.2"})) {
                check("wrongNameServerCertTrustedButMismatch",
                        otherCert.equals(trustOther.getCertificate("other")));
                check("httpClientRejectsWrongIpSan",
                        sendFails(client(unrelated, false), server.port()));
                check("rawSocketRejectsWrongIpSan",
                        rawSocketFails(unrelated, server.port()));
            }

            try (Fixture server = new Fixture(mtlsServer, true,
                    new String[]{"TLSv1.3", "TLSv1.2"})) {
                check("mutualTlsRejectsNoClientIdentity",
                        sendFails(client(trusted, false), server.port()));
                HttpResponse<String> mtls =
                        send(client(withIdentity, false), server.port());
                check("mutualTlsHttp200", mtls.statusCode() == 200);
                check("mutualTlsPeerPrincipal",
                        mtls.body().contains("CN=demo-client"));
                check("mutualTlsPayloadCorrect",
                        mtls.body().contains("body=" + BODY));
            }

            try (Fixture server = new Fixture(plainServer, false,
                    new String[]{"TLSv1.2"})) {
                HttpResponse<String> v12 =
                        send(client(trusted, false), server.port());
                check("tls12OnlyServerSuccess", v12.statusCode() == 200);
                check("tls12Negotiated",
                        v12.sslSession().orElseThrow()
                                .getProtocol().equals("TLSv1.2"));
                check("tls13OnlyClientRejected",
                        sendFails(client(trusted, true), server.port()));
            }
        } finally {
            Arrays.fill(password, '\0');
        }
    }
}
```

### 8.3. Compile and Run

Generate the fixtures using `keytool` in Section 3 first. Once `TLS_DEMO_PASSWORD` matches the keystore password and the files are in the same test directory:

```bash
javac --release 17 TlsTrustHostnameDemo.java
java TlsTrustHostnameDemo server.p12 other.p12 client.p12 trust-good.p12 trust-other.p12 server.pem
```

No framework or Internet connection is required; the runtime must include `jdk.httpserver` and `java.net.http`. With named modules, declare `requires jdk.httpserver;` and `requires java.net.http;`. The app stops the server/executor automatically after the test. Temporary certificate/class files from the QA run were cleaned up in a random directory under `TEMP`; the repository was unmodified.

### 8.4. Actual Stdout on Windows OpenJDK 24

```text
serverPrivateKeyPresent=true
otherPrivateKeyPresent=true
clientPrivateKeyPresent=true
trustGoodContainsCertOnly=true
trustOtherContainsCertOnly=true
trustedServerCertMatches=true
unrelatedCertDiffers=true
serverIpSanPresent=true
otherIpSanMissing=true
serverCertCurrentlyValid=true
serverPemExported=true
serverLoopbackOnly=true
serverPortEphemeral=true
httpsConfiguratorInstalled=true
trustedClientHttp200=true
trustedBodyVisible=true
serverPeerClientNone=true
responseContentType=true
clientSslSessionAvailable=true
negotiatedProtocolModern=true
serverPeerCertSubject=true
cipherSuiteNotEmpty=true
httpsUrlConnectionWorks=true
rawSocketEndpointVerified=true
defaultTrustRejectsSelfSigned=true
unrelatedTrustRejectsServer=true
wrongNameServerCertTrustedButMismatch=true
httpClientRejectsWrongIpSan=true
rawSocketRejectsWrongIpSan=true
mutualTlsRejectsNoClientIdentity=true
mutualTlsHttp200=true
mutualTlsPeerPrincipal=true
mutualTlsPayloadCorrect=true
tls12OnlyServerSuccess=true
tls12Negotiated=true
tls13OnlyClientRejected=true
```

**36/36 PASS**. Each `name=true` line prints only when the condition holds; `check` throws `AssertionError` otherwise. These are results from real HTTPS sockets using Java 17-compatible source on OpenJDK 24, not mocks or guessed stdout examples. Negative cases verify that the **connection failed**; exact SSL exception messages (which depend on provider/JDK) are not hardcoded.

### 8.5. Meaning of Results

| Group | Characteristic Assertions | Conclusion |
| --- | --- | --- |
| PKCS12 | `serverPrivateKeyPresent`, `trustGoodContainsCertOnly` | Identity has key; truststore holds cert only |
| Trust anchors | `trustedServerCertMatches`, `unrelatedCertDiffers` | Correct vs. wrong stores are distinct |
| SAN | `serverIpSanPresent`, `otherIpSanMissing` | Distinguishes server cert SAN with vs. without IP |
| PEM | `serverPemExported` | `keytool` exports public certificate |
| HTTPS session | `trustedClientHttp200`, `clientSslSessionAvailable` | TLS and HTTP 200 succeed |
| Negotiation | `negotiatedProtocolModern`, `cipherSuiteNotEmpty` | TLS 1.2/TLS 1.3 and cipher negotiated |
| Java client alternatives | `httpsUrlConnectionWorks`, `rawSocketEndpointVerified` | `HttpsURLConnection` and `SSLSocket` accept valid trust+SAN |
| Trust negative | `defaultTrustRejectsSelfSigned`, `unrelatedTrustRejectsServer` | Default/unrelated trust does not trust server |
| Hostname negative | `wrongNameServerCertTrustedButMismatch`, `httpClientRejectsWrongIpSan`, `rawSocketRejectsWrongIpSan` | **Trusting the right certificate still fails when SAN is wrong** |
| mTLS negative | `mutualTlsRejectsNoClientIdentity` | Server NEED cert rejects client lacking key |
| mTLS positive | `mutualTlsHttp200`, `mutualTlsPeerPrincipal` | Server trusts client cert, reads principal, returns body |
| Protocol mismatch | `tls12Negotiated`, `tls13OnlyClientRejected` | TLS 1.2-only server and TLS 1.3-only client share no protocol |

**Test scope:** 36 tests verify the OpenJDK 24 fixture; they do not evaluate public CAs, CRL/OCSP, certificate rotation, proxies, public TLS termination, browser policies, the OpenSSL executable, HTTP body quotas, or a production security audit.

## 9. Troubleshooting Real-World Errors

### 9.1. `PKIX path building failed` in Java While curl Connects

First check curl's TLS backend: on Windows, Schannel may use native Windows roots, while Java uses the JDK truststore or a custom `SSLContext`. Inspect JVM startup options and client-builder code, verify the authorized CA/certificate chain, and import it **into the app's dedicated truststore**. Never edit global JDK `cacerts` if only one app needs trust, and never use a trust-all `X509TrustManager`.

### 9.2. Java Reports "No subject alternative names matching"

Trusting the chain is not enough. Check whether the URL host is an IP or DNS name, inspect SANs via `keytool -printcert -v`, and consider SNI if a virtual host serves multiple certificates. `https://127.0.0.1` requires an IP SAN for `127.0.0.1`; a certificate with only DNS SAN `localhost` must not be assumed to match the IP. Fix the SAN/certificate or target URL properly rather than disabling `HostnameVerifier`.

### 9.3. `s_client` Displays the Cert, Yet Java Does Not Trust It

Did the OpenSSL command pass `-verify_return_error` and `-verify_hostname`/`-verify_ip`? If only `-servername` was passed, that is just SNI. Java's `SSLContext` also uses its own `TrustManager`s, not OpenSSL's `-CAfile`. Test both against their respective tool-specific truststores and policies.

### 9.4. mTLS Reports Handshake Failure

Does the server call `setNeedClientAuth(true)` and have a `TrustManager` trusting the client CA/cert? Does the client have a `KeyManagerFactory` loaded with the right `client.p12` keypair? Does the certificate have EKU `clientAuth` and valid dates? If TLS terminates at a gateway, check which component actually verifies the client certificate; never trust a client-supplied forwarded identity header directly.

### 9.5. Server Is TLS 1.2-Only, Client Is TLS 1.3-Only

There is no common protocol, so the handshake fails **even if trust+SAN are valid**. Check enabled protocols, suites, `jdk.tls.disabledAlgorithms`, and provider policies. Use a supported TLS 1.3/TLS 1.2 profile; never enable SSLv3 or TLS 1.0/1.1 just to connect.

### 9.6. HTTP 401/403 After TLS Succeeds

This is the HTTP/application authentication/authorization layer. Certificate/trust/hostname are likely fine. Do not import CAs or change TLS ciphers to fix a business authorization error.

## 10. Proper JSSE Debugging

When observing handshakes and trust decisions in a test JVM:

```text
-Djavax.net.debug=ssl,handshake,trustmanager
```

This is a **JVM startup argument**, not a standalone shell command. You can add `keymanager` when debugging client certificate selection. Modes like `all`/`packet`/`plaintext` produce very sensitive logs; never enable them uncontrolled on production traffic. JSSE debug output formats change across JDKs; never write business logic parsing exact debug log lines.

Always record:
- Runtime/JDK version.
- Endpoint URL hostname/IP, port, SNI, and proxy.
- Sanitized cert subject/issuer/fingerprint/SAN.
- Which truststore/`SSLContext`/provider/TLS backend was used.
- Negotiated protocol/cipher or handshake failure category.
- HTTP status if the handshake succeeded.

Never print private keys, passwords, full `Authorization` headers, or request bodies.

## 11. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Good Practice |
| --- | --- | --- |
| Thinking `keytool -printcert` means cert is trusted | Only prints certificate | Inspect the actual client truststore |
| Importing server private key to client | Private key exposure | Import public cert/CA only |
| `-noprompt` on unverified cert | Trusts attacker cert | Verify SHA-256 fingerprint/issuer first |
| Importing test cert into global `cacerts` | Affects multiple applications | Dedicated truststore |
| Assuming Java truststore equals curl truststore | Different backends | Check `curl -V` and separate trust policy |
| Assuming curl OK means Java OK | Different TLS implementations | Test the real Java client |
| `curl -k` to "fix" | Disables certificate verification | Fix issuer/SAN properly |
| OpenSSL printing CONNECTED = trusted | `s_client` can continue past errors | Use `-verify_return_error` |
| Using `-servername` alone | SNI does not verify cert name | Add `-verify_hostname`/`-verify_ip` |
| Calling an IP URL when cert has only DNS SAN | Hostname mismatch | Issue IP SAN or use matching DNS URL |
| Disabling `HttpsURLConnection` `HostnameVerifier` | MITM risk | Keep default verification |
| Raw `SSLSocket` without endpoint check | Trusts cert for wrong name | `setEndpointIdentificationAlgorithm("HTTPS")` |
| Using a trust-all `X509TrustManager` | Trusts forged certs | `TrustManagerFactory` from controlled store |
| Changing JVM `trustStore` when code uses custom context | No effect | Check `builder.sslContext`/actual context |
| Hardcoding SSL exception string | Varies across JDKs/providers | Test pass/fail + cause |
| Assuming one-sided handshake suffices for mTLS | TLS alerts can arrive later | Verify HTTP response and peer principal |
| Treating mTLS certificate as authorization | Missing permission mapping | Separate app RBAC/ABAC |
| Replacing PKCS12 file expecting context auto-reload | Key/trust managers already initialized | Rotation/reload strategy |
| Running TLS tests on different runtime than production | Different trust roots/providers | Run CI on matching JDK/OS/policy |
| Treating HTTP 403 as TLS failure | Wrong layer | Inspect authZ |
| Enabling weak TLS protocols to debug | Security degradation | Use TLS 1.2/1.3 and upgrade clients |

## 12. Checklist for Running TLS Tests by Tool

1. Know **which tool and TLS backend** is running: Java JDK/provider, curl Schannel/OpenSSL, OpenSSL version, or browser policy.
2. Identify exact URL/host/IP/port/proxy/SNI; verify TCP listener.
3. Know the **actual** certificate presented by the server and its chain/intermediates/issuer.
4. Inspect validity, EKU, key constraints, SHA-256 fingerprint, and SAN.
5. Inspect trust anchors of the **actual client**, not just the server file or another tool.
6. If the URL uses an IP, an IP SAN is needed; if DNS, a DNS SAN is needed.
7. Never disable certificate trust or hostname verification.
8. For mTLS, verify client has private key/cert and server has matching `TrustManager`.
9. Check TLS protocols/ciphers intersect and are not disabled by policy.
10. Verify negotiated TLS session and send a real HTTP request when HTTP is the goal.
11. Include negative tests: unknown CA, wrong truststore, wrong SAN, missing client cert, and protocol mismatch.
12. Never put credentials/private keys into logs, shell history, or CI artifacts.
13. Re-run the full matrix after JDK/CA/provider/OS updates, not just the happy path.
14. If TLS terminates at a proxy, verify trust on every network hop.
15. Maintain separate policies for certificate rotation/revocation/expiry and authorization.

## 13. Self-Practice Exercises

**Exercise 1 — Inspect truststore:** Run `keytool -list -v` on `trust-good.p12` and `server.p12`; explain the difference between `trustedCertEntry` and `PrivateKeyEntry`.

**Exercise 2 — Compare SANs:** Inspect `server.pem` and `other.pem`. Why does IP URL `127.0.0.1` work with the server cert but not with the other cert?

**Exercise 3 — Negative trust:** Switch `HttpClient` to `trust-other` when the server uses `server.p12`. Observe the failure, then switch to `trust-good`.

**Exercise 4 — Negative hostname:** Server uses `other.p12`, client trusts the other cert properly, yet calls IP URL `127.0.0.1`. Verify it still FAILS; never turn off hostname verification.

**Exercise 5 — HttpsURLConnection:** Use a custom `SSLContext` for `HttpsURLConnection` while keeping the default hostname verifier. Compare with `HttpClient`.

**Exercise 6 — Raw SSLSocket:** Enable `setEndpointIdentificationAlgorithm("HTTPS")`; if this step is omitted, what is the risk of trusting a server with the wrong name?

**Exercise 7 — Curl:** Run `curl -V` to determine Schannel vs. OpenSSL backend. Run `--cacert` against a test server with a matching cert without using `-k`.

**Exercise 8 — `--resolve`:** Use `--resolve localhost:8443:127.0.0.1`, keeping URL host `localhost`. When is the outcome affected by SNI?

**Exercise 9 — OpenSSL:** If the executable is available, run `s_client -verify_return_error -verify_ip` and a negative wrong-hostname case. Never conclude from `CONNECTED` alone.

**Exercise 10 — mTLS:** Test both a client with `client.p12` and a client without identity against a server requiring certs; distinguish TLS failure from HTTP 403.

**Exercise 11 — Debug:** Use `-Djavax.net.debug=ssl,handshake,trustmanager` in a test environment with no real secrets, then turn debugging off.

**Exercise 12 — Regression:** Switch JDK provider/version and re-run the suite; do not require a fixed cipher suite unless production policy mandates it.

## 14. Review Questions

**1. Does a successful TCP handshake establish a TLS session?** No.

**2. Does trusting a certificate mean the hostname matches?** No. Trust and SAN checks are independent.

**3. Where does Java `HttpClient` get trust material?** From its configured `SSLContext` or default JSSE trust.

**4. Is the JDK truststore always the same as curl's truststore?** No.

**5. How does `KeyManagerFactory` differ from `TrustManagerFactory`?** Local identity/private key vs. peer trust.

**6. Does `keytool -exportcert -rfc` export the private key?** No, only the public certificate.

**7. Does `keytool -printcert` verify an HTTP endpoint?** No, it only prints certificate contents.

**8. Is `CN=localhost` sufficient for IP URL `127.0.0.1`?** No; a matching IP SAN is needed.

**9. Does raw `SSLSocket` check HTTPS hostnames automatically?** Do not assume so; enable HTTPS endpoint identification.

**10. Does `HttpsURLConnection` need trust-all for a self-signed test?** No; use a custom `TrustManager` trusting that cert with a matching SAN.

**11. Does `curl --resolve` turn off TLS name checking?** No; it overrides the network target while retaining the URL hostname.

**12. Why avoid `curl -k`?** It disables certificate verification, invalidating the security of the test.

**13. Does `openssl -servername` check SAN?** No; `-verify_hostname` or `-verify_ip` is needed.

**14. What does `openssl s_client` need to stop on verification errors?** `-verify_return_error`.

**15. Does OpenSSL `-CAfile` accept a private-key PKCS12 file?** No; use PEM trusted certificates/CA data.

**16. Does `SSLSession.getProtocol()` return an HTTP protocol?** No, the TLS protocol.

**17. What does an mTLS client need?** A private key/cert identity and trust anchors for the server.

**18. What does an mTLS server need?** Server identity, trust for the client CA/cert, and NEED policy.

**19. Does a failed TLS handshake return HTTP 401?** Usually no; no HTTP handler has processed a request yet.

**20. Do 36/36 passing tests guarantee production-readiness?** No. CA/expiry/revocation/rotation, load, proxies, and authZ still apply.

## Current Official References

- [Oracle Java SE 26 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/26/security/java-secure-socket-extension-jsse-reference-guide.html): TLS handshake, trust managers, endpoint verification, debug properties.
- [Oracle Java SE 26 — keytool](https://docs.oracle.com/en/java/javase/26/docs/specs/man/keytool.html): certificates, PKCS12 import/export/list/inspect.
- [Oracle Java SE 26 — SSLContext](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLContext.html): initializing key/trust managers.
- [Oracle Java SE 26 — SSLParameters](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLParameters.html): endpoint identification, protocols/client auth.
- [Oracle Java SE 26 — SSLSocket](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLSocket.html): `startHandshake`/`SSLSession`.
- [Oracle Java SE 26 — HttpsURLConnection](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/HttpsURLConnection.html): HTTPS connection verification.
- [Oracle Java SE 26 — KeyStore](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/KeyStore.html): PKCS12, `PrivateKeyEntry`, trusted certificate entries.
- [Oracle Java SE 26 — KeyManagerFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/KeyManagerFactory.html): private key identity.
- [Oracle Java SE 26 — TrustManagerFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html): truststore/peer verification.
- [Oracle Java SE 26 — HttpClient](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html): `SSLContext` integration.
- [Oracle Java SE 26 — HttpResponse](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpResponse.html): `sslSession()`.
- [Oracle Java SE 26 — HttpsConfigurator](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpsConfigurator.html): `TLS` parameters for `HttpsServer`.
- [OpenSSL 3.5 — openssl-s_client](https://docs.openssl.org/3.5/man1/openssl-s_client/): `verify_return_error`, `verify_hostname`, `verify_ip`, `CAfile`, `SNI`.
- [curl — SSL Certificate Verification](https://curl.se/docs/sslcerts.html): native/file CA stores, hostname validation.
- [curl — Command-line Manual](https://curl.se/docs/manpage.html): `--cacert`, `--resolve`, `--insecure`, `--noproxy`.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS handshake/authentication.

**Conclusion:** When HTTPS fails, do not ask broadly "is SSL working?" — ask **which client, which TLS backend, which truststore, which SAN/hostname, and which handshake/HTTP step failed?**. Use `keytool` to inspect/manage certs, `HttpClient`/`HttpsURLConnection`/`SSLSocket` to verify real Java behavior, curl `--cacert`/`--resolve` and OpenSSL `-CAfile -verify_return_error -verify_hostname/-verify_ip` for their respective environments. A trusted certificate is still rejected if the hostname mismatches; `mTLS` also needs a client keypair and server trust. Never use trust-all or disable hostname checks to turn a test green. The Java 17+ suite verified **36/36 assertions PASS** on OpenJDK 24.
