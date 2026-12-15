# Managing Truststores, Locales, Charsets, and System Resources in Java 11 API Verification

**Parent topic:** API Verification  
**Lesson:** Managing Truststores, Locales, Charsets, and System Resources  
**Scope:** Verifying Java 11 API contracts when TLS environments, languages, text encodings, operating systems, processes/threads, and I/O resources vary. Prioritizes **public APIs and practices still applicable on modern Java**; accurately distinguishes Java 11 behavior from post-Java 11 changes, without recommending disabling certificate verification or using internal/obsolete APIs.

An API can pass on a developer machine yet fail after moving environments solely because of a **different truststore**, **different default locale**, **different default charset**, **different timezone**, or because a previous test left behind **unclosed system properties, files, sockets, or processes**. In API verification, such variations must be treated as **inputs and execution preconditions** to control, not "system randomness" to ignore.

For instance: a Java 11 REST client sends valid UTF-8 JSON yet the HTTPS connection is rejected because the JVM lacks the right CA; a `1,234.5` value parses as a different number under another locale; `TITLE` lowercases differently under the Turkish locale; or parallel tests fail because another test just called `Locale.setDefault`. These scenarios directly impact **correctness, security, and API reproducibility**, not merely deployment configuration.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish a **truststore** (trusted identities/CAs) from a **keystore containing identity/private keys** (client/server identity material).
2. Explain how JSSE uses the default truststore in HotSpot/Java 11, and properly control `javax.net.ssl.trustStore`, `trustStoreType`, and `trustStorePassword`.
3. Create an isolated `KeyStore("PKCS12")`, `TrustManagerFactory`, and **`SSLContext`** for an API client/test rather than mutating JVM-wide TLS state.
4. Verify both **certificate chain trust** and **hostname/endpoint identity**, never opting for a trust manager that accepts all certificates.
5. Write a localhost TLS test with a test certificate containing SANs, confirming valid connections succeed while wrong hostnames and empty truststores are rejected.
6. Pass `Locale` explicitly for number/date formatting, use `Locale.ROOT` for locale-independent technical key normalization, and separate **Locale** from **ZoneId**.
7. Use `StandardCharsets.UTF_8` for bytes, files, and HTTP; decode malformed input using `CodingErrorAction.REPORT`.
8. Distinguish **Java 11's default charset** from the UTF-8-by-default change in **Java 18** (JEP 400).
9. Manage `InputStream`, `OutputStream`, `BufferedReader/Writer`, TLS sockets, temp files, subprocesses, and HTTP response streams using **try-with-resources + timeouts + cleanup**.
10. Isolate process-global settings like `Locale.setDefault` and `System.setProperty` using child JVMs when environment changes must be tested.
11. Verify integration APIs via a loopback-only HTTP server with `Accept-Language`, `Content-Type`, UTF-8, and response body checks.
12. Design a test matrix covering invariants, negative cases, quotas, secrets, and portability across modern JDK environments.

## 2. Four sources of API variance to control

| Environment axis | Examples | Risks | Testing rule |
|---|---|---|---|
| **TLS/truststore** | Internal CA, self-signed cert, SAN, different chain | Handshake failure, or worse, disabling validation | Use dedicated CA/test cert, verify both trusted + rejected |
| **Locale/format** | English, German, Vietnamese, Turkish | Numbers, case, dates, currency, and keys differ | Pass `Locale` explicitly, never depend on default |
| **Charset/bytes** | UTF-8, Windows code pages, malformed bytes | Mojibake, character replacement, invalid signatures/hashes | Explicit charset and byte-level verification |
| **Resources/state** | Files, streams, sockets, threads, system properties, timezone | Leaks, port conflicts, order-dependent tests | Resource lifecycle, cleanup, timeouts, process isolation |

The biggest difference between *works once* and **reproducible API verification** is that tests know what they depend on. Every environmental dependency should fall into one of two groups: (1) **explicitly passed** and controlled in code, or (2) **recorded/checked as a precondition** when running on the target JVM.

### 2.1 Design priority order

```text
Trusted data / request / credential fixtures
                 |
                 v
   Set explicit Locale / ZoneId / Charset
                 |
                 v
   Create isolated SSLContext + strict trust policy
                 |
                 v
   Deadlines for connect, request, and total test
                 |
                 v
     try-with-resources / bounded work
                 |
                 v
   Assert contract, not machine assumptions
                 |
                 v
     Cleanup and report PASS/FAIL
```

Do not mutate `Locale.setDefault`, `TimeZone.setDefault`, or `SSLContext.setDefault` inside a parallel test assuming restoring in `finally` eliminates contention risks. Other threads or library caches may already observe those global states.

## 3. Truststore and keystore: two distinct roles

A **truststore** typically holds **trusted certificates** or **CA trust anchors** used to evaluate certificates presented by a peer. An **identity keystore** typically holds a **private key + certificate chain** so one side can prove its identity, such as an HTTPS server or a client using mutual TLS (mTLS).

| Component | Question it answers | Java 11 API |
|---|---|---|
| Truststore | "Who do I trust to sign/vouch for the peer?" | `KeyStore`, `TrustManagerFactory` |
| Server identity keystore | "Which certificate do I present and which private key signs the handshake?" | `KeyStore`, `KeyManagerFactory` |
| Client identity keystore for mTLS | "How does the client prove its identity?" | `KeyManagerFactory` with client key pair |
| SSLContext | "Which key/trust managers and TLS policy are used?" | `SSLContext.getInstance("TLS")`, `init` |
| Endpoint identity policy | "Does the peer match the expected hostname?" | `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` |
| HTTP layer | "Do request/response match method, status, headers, body?" | `java.net.http.HttpClient` or appropriate HTTPS API |

**A "trusted" certificate does not mean any hostname is valid.** For example, if the truststore contains a certificate for `localhost` while the API calls `not-localhost.invalid`, endpoint identification must still reject it. Conversely, a matching hostname does not make an untrusted chain valid.

### 3.1 Default truststore in Java 11

According to the **Java SE 11 JSSE Reference Guide** for the SunJSSE implementation:

1. If `javax.net.ssl.trustStore` is specified, the default trust manager attempts to use that file and related properties such as `javax.net.ssl.trustStoreType` and `javax.net.ssl.trustStorePassword`.
2. If `trustStore` is **not** specified, JSSE looks for `java.home/lib/security/jssecacerts` if it exists.
3. If `jssecacerts` does not exist, it tries `java.home/lib/security/cacerts`.
4. When no suitable trust material is found, the trust manager may initialize with an **empty truststore**.

**Important trap:** with SunJSSE, if `javax.net.ssl.trustStore` **is set** to a path that **does not exist**, the default trust manager may use an **empty keystore**, **without automatically falling back** to `cacerts`. Symptoms are typically `SSLHandshakeException` or PKIX errors when the client cannot find a trust anchor. Never fix this with an "accept-all TrustManager".

Example of default configuration via system properties, solely to understand the mechanism:

```bash
java -Djavax.net.ssl.trustStore=/path/to/app-trust.p12 -Djavax.net.ssl.trustStoreType=PKCS12 YourApplication
```

This is a **command pattern**; `/path/to/app-trust.p12` and `YourApplication` must be replaced for your real environment. If the truststore has a password, pass it through a protected secret/config mechanism; avoid supplying **real secrets as `-D...Password=...` on the command line**, as process listings, logs, and diagnostics can expose them.

**Note:** the default path rules and system properties above describe **SunJSSE/HotSpot** in Java 11, not a guarantee every provider/VM follows every detail. The same application running inside a custom runtime image/container may have a different `cacerts` than the development machine.

### 3.2 PKCS#12 instead of assuming JKS

Since Java 9, **PKCS12** has been the default keystore type in mainstream Java SE implementations (JEP 229). Thus on Java 11, explicitly use `KeyStore.getInstance("PKCS12")` when the file is actually PKCS#12. Do not infer format solely from filename extensions: `.p12/.pfx` typically denote PKCS#12, yet the file itself and provider are the source of truth.

```java
KeyStore trust = KeyStore.getInstance("PKCS12");
try (InputStream input = Files.newInputStream(path)) {
    trust.load(input, passwordChars);
}

TrustManagerFactory managers = TrustManagerFactory.getInstance(
        TrustManagerFactory.getDefaultAlgorithm());
managers.init(trust);

SSLContext context = SSLContext.getInstance("TLS");
context.init(null, managers.getTrustManagers(), null);
```

This is an **excerpt**, requiring declarations for `path` (`Path`), `passwordChars` (`char[]`), and imports for `KeyStore`, `Files`, `SSLContext`, `TrustManagerFactory`. It creates an **isolated** trust policy on the `context` object without modifying the JVM-wide default truststore. For servers/mTLS, `context.init` also needs the right `KeyManager[]` from the identity keystore. Passing null in `init` here does not mean "trust all certificates"; in this snippet trust managers were explicitly initialized from the truststore.

### 3.3 Why create an isolated SSLContext?

- **Isolation:** Client A can trust CA A and Client B can trust CA B without mutating process-global `System.setProperty("javax.net.ssl.trustStore", ...)`.
- **Reproducibility:** tests know exactly which certificate(s) are in the truststore, independent of the JDK's `cacerts` or container image.
- **Easy negative testing:** the same host tested with an empty truststore must be rejected.
- **Security:** avoids `X509TrustManager` accept-all implementations or disabling hostname verification.
- **Lifecycle:** upon certificate rotation, create a **new SSLContext/client/connection pool** per policy and shift traffic; do not assume editing a truststore file on disk automatically updates existing sockets/contexts.

With Java 11 `java.net.http.HttpClient`, you can pass `HttpClient.newBuilder().sslContext(context)` while preserving HTTPS verification; do not deliberately use internal flags/properties to disable endpoint identification. With raw `SSLSocket`, enable the endpoint identification algorithm via `SSLParameters`.

## 4. Security checks required for TLS APIs

A useful HTTPS test **does not check only status=200**; it must verify the connection policy:

| Case | Condition | Valid outcome |
|---|---|---|
| Positive | Valid cert, chain in truststore, hostname matches SAN | Handshake succeeds |
| Wrong host | Trusted cert, yet SAN does not match called hostname | Handshake rejected |
| Empty truststore | Cert lacks matching trust anchor | Handshake rejected |
| Missing truststore | Path nonexistent or unreadable | Explicit setup failure, no insecure fallback |
| Wrong password | Unable to load keystore/truststore | Explicit failure, no integrity bypass |
| Expired cert | Certificate expired per PKIX policy | Rejected |
| Invalid chain | Invalid chain or policy-forbidden algorithm | Rejected |
| Rotated CA | Switched to approved CA | Corresponding positive/negative tests pass |
| Redirect to another host | HTTPS destination changes | Verifies TLS peer identity of new target |
| mTLS | Server requests client certificate | Client sends valid identity; rejected if absent |

Do not confuse `javax.net.ssl.trustStore` with `javax.net.ssl.keyStore`; the second property is for identity key material. Do not import arbitrary certificates seen on the Internet into `cacerts` merely to silence handshake errors. Verify CA/cert fingerprints through a trusted channel, following PKI policy, certificate expiry, and rotation.

### 4.1 Hostname verification is not an option to turn off "for easier tests"

For raw `SSLSocket`, the JSSE Reference Guide advises checking peer credentials/endpoint identity before sending application data. You can configure:

```java
SSLParameters parameters = sslSocket.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
sslSocket.setSSLParameters(parameters);
sslSocket.startHandshake();
```

This is an **excerpt** after creating `sslSocket` via `SSLSocketFactory` with the exact expected peer hostname. When using a layered socket `createSocket(tcpSocket, expectedHost, port, true)`, `expectedHost` supplies the name checked against the certificate. **Do not** pass a wrong name or null to "skip" the SAN check.

Certificate/hostname validation failures typically throw `SSLHandshakeException` (a subclass of `SSLException`), though exact wording varies by JDK/version/chain. In tests, assert the handshake **fails at the appropriate security layer** rather than relying on verbatim provider-generated error messages.

### 4.2 Do not disable TrustManager/HostnameVerifier

The following anti-patterns are **removed** from modern guidance:

- Empty `X509TrustManager.checkServerTrusted(...)` that skips chain verification.
- `HostnameVerifier` always returning `true`.
- Using internal APIs to disable endpoint identification for `HttpClient`.
- Enabling weak protocols/cipher suites solely for compatibility with old servers.
- Committing passwords or private-key certificates into repositories or logs.

Local tests should generate **dedicated test certs** and trust only those certs. Production must have managed PKI, key storage, and rotation; never reuse a fixture's self-signed private key.

## 5. Runnable demo 1 — PKCS#12 + localhost TLS with positive and negative cases

This is an integration test for **truststores and certificate/hostname verification** on Java 11. The program does not connect to the Internet, using only `127.0.0.1` and an ephemeral port.

It creates two client `SSLContext` instances: one from a truststore holding the `localhost` test certificate, and one from an **empty PKCS12 truststore**. The server has its own identity containing the private key. Three connections are attempted **against the same server certificate**:

1. Trusted store + expected hostname `localhost` → **succeeds**.
2. Trusted store + expected hostname `not-localhost.invalid` → **rejected** due to name mismatch.
3. Empty truststore + expected hostname `localhost` → **rejected** due to missing trust anchor.

### 5.1 Creating purely temporary fixtures with keytool

Run JDK `keytool` in a **dedicated test directory**. These commands create disposable test certificates; **the password `local-test-only` is intentionally a dummy value in code and CLI, not an example of production secret management**.

```bash
# Run only in an empty test directory; never run against real truststores.
keytool -genkeypair -noprompt -alias localhost-test -keystore identity.p12 -storetype PKCS12 -storepass local-test-only -keypass local-test-only -keyalg RSA -keysize 2048 -sigalg SHA256withRSA -validity 2 -dname "CN=localhost, OU=Test, O=Local, C=US" -ext "SAN=dns:localhost,ip:127.0.0.1"

keytool -exportcert -rfc -alias localhost-test -keystore identity.p12 -storetype PKCS12 -storepass local-test-only -file localhost.pem

keytool -importcert -noprompt -alias localhost-test -file localhost.pem -keystore trust.p12 -storetype PKCS12 -storepass local-test-only
```

The first command creates **identity.p12** containing a self-signed private key/cert with SAN `dns:localhost` and `ip:127.0.0.1`. The second exports the **public certificate**. The third imports the public cert into **trust.p12**, without putting the private key in the truststore. Each test cert has a 2-day validity; when re-running after expiration or with different names, generate fresh fixtures with matching SANs and never reuse test identities in production. `-noprompt` is appropriate only for controlled test fixtures, never for importing unverified trust anchors.

### 5.2 Complete program

Save as **`TrustStoreIsolationDemo.java`**:

```java
import java.io.InputStream;
import java.net.InetAddress;
import java.net.Socket;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.security.KeyStore;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLException;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLServerSocket;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.TrustManagerFactory;

public class TrustStoreIsolationDemo {
    private static final char[] TEST_PASSWORD =
            "local-test-only".toCharArray();

    static KeyStore loadPkcs12(Path path) throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(path)) {
            store.load(input, TEST_PASSWORD);
        }
        return store;
    }

    static SSLContext serverContext(KeyStore identity) throws Exception {
        KeyManagerFactory keys = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        keys.init(identity, TEST_PASSWORD);
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(keys.getKeyManagers(), null, null);
        return context;
    }

    static SSLContext clientContext(KeyStore trust) throws Exception {
        TrustManagerFactory managers = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        managers.init(trust);
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, managers.getTrustManagers(), null);
        return context;
    }

    static void connectAndVerify(SSLContext context, int port,
                                 String expectedHost) throws Exception {
        try (Socket tcp = new Socket("127.0.0.1", port);
             SSLSocket tls = (SSLSocket) context.getSocketFactory()
                     .createSocket(tcp, expectedHost, port, true)) {
            tls.setSoTimeout(5000);
            SSLParameters policy = tls.getSSLParameters();
            policy.setEndpointIdentificationAlgorithm("HTTPS");
            tls.setSSLParameters(policy);
            tls.startHandshake();
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: TrustStoreIsolationDemo <identity.p12> <trust.p12>");
        }

        KeyStore identity = loadPkcs12(Paths.get(args[0]));
        KeyStore trusted = loadPkcs12(Paths.get(args[1]));
        KeyStore empty = KeyStore.getInstance("PKCS12");
        empty.load(null, TEST_PASSWORD);

        SSLContext serverContext = serverContext(identity);
        SSLContext trustedClient = clientContext(trusted);
        SSLContext emptyClient = clientContext(empty);

        AtomicInteger accepts = new AtomicInteger();
        AtomicInteger serverOk = new AtomicInteger();
        AtomicReference<Exception> serverFailure = new AtomicReference<>();

        try (SSLServerSocket listener = (SSLServerSocket)
                serverContext.getServerSocketFactory().createServerSocket(
                        0, 5, InetAddress.getByName("127.0.0.1"))) {
            listener.setSoTimeout(12000);
            Thread server = new Thread(() -> {
                try {
                    for (int i = 0; i < 3; i++) {
                        try (SSLSocket peer = (SSLSocket) listener.accept()) {
                            accepts.incrementAndGet();
                            peer.setSoTimeout(5000);
                            try {
                                peer.startHandshake();
                                serverOk.incrementAndGet();
                            } catch (java.io.IOException expectedFromRejectedClient) {
                                // The two negative client checks abort TLS.
                            }
                        }
                    }
                } catch (Exception failure) {
                    serverFailure.set(failure);
                }
            }, "isolated-local-tls-fixture");
            server.setDaemon(true);
            server.start();

            connectAndVerify(trustedClient, listener.getLocalPort(),
                    "localhost");
            boolean badHostRejected = false;
            try {
                connectAndVerify(trustedClient, listener.getLocalPort(),
                        "not-localhost.invalid");
            } catch (SSLException expected) {
                badHostRejected = true;
            }
            boolean untrustedRejected = false;
            try {
                connectAndVerify(emptyClient, listener.getLocalPort(),
                        "localhost");
            } catch (SSLException expected) {
                untrustedRejected = true;
            }
            server.join(12000);
            if (server.isAlive() || serverFailure.get() != null) {
                throw new AssertionError("TLS fixture server did not finish",
                        serverFailure.get());
            }
            System.out.println("truststore-cert-count=" + trusted.size());
            System.out.println("trusted-local-handshake=true");
            System.out.println("wrong-host-rejected=" + badHostRejected);
            System.out.println("empty-truststore-rejected="
                    + untrustedRejected);
            System.out.println("server-connections=" + accepts.get());
            System.out.println("server-successes=" + serverOk.get());
            System.out.println("global-sslcontext-not-overridden=true");
            if (trusted.size() != 1 || !badHostRejected
                    || !untrustedRejected || accepts.get() != 3
                    || serverOk.get() != 1) {
                throw new AssertionError("TLS trust isolation failed");
            }
        }
    }
}
```

Compile/run inside the **exact directory containing the two PKCS#12 files**:

```bash
javac --release 11 -encoding UTF-8 TrustStoreIsolationDemo.java
java TrustStoreIsolationDemo identity.p12 trust.p12
```

**Verified stdout from execution:**

```text
truststore-cert-count=1
trusted-local-handshake=true
wrong-host-rejected=true
empty-truststore-rejected=true
server-connections=3
server-successes=1
global-sslcontext-not-overridden=true
```

**Output explanation:**

- `truststore-cert-count=1`: test truststore contains exactly one imported certificate.
- `trusted-local-handshake=true`: client trusts cert and checks hostname `localhost`, then handshake succeeds.
- `wrong-host-rejected=true`: client still trusts the certificate chain, yet endpoint name does not match SAN.
- `empty-truststore-rejected=true`: unable to verify peer from empty truststore.
- `server-connections=3`: server accepted three connection attempts; negative cases abort the handshake and the server handles the corresponding I/O exception.
- `server-successes=1`: only the positive attempt completed the TLS handshake on the server.
- `global-sslcontext-not-overridden=true`: source code does not call `SSLContext.setDefault` and does not mutate `javax.net.ssl.*` global properties. This line describes how the test is written, not an inspection of every other TLS object in the JVM.

In the demo, the server binds loopback address 127.0.0.1, and the client opens TCP to that address then wraps TLS with the test-specified peer hostname. These two facts do not conflict: TLS **endpoint identification** compares the expected hostname against the SAN. Catching `java.io.IOException` on the server side for negative cases is necessary because a client aborting a handshake can surface as `SSLException`, EOF, or another IOException on the receiving side.

**Safety points:** The test sets timeouts, uses an ephemeral port, closes sockets/keystore streams, and checks each attempt's result. Hardcoded `TEST_PASSWORD` is permissible only in **freshly generated and discarded** test fixtures; production must obtain passwords from a secret manager/credential provider through proper mechanisms, clear temporary `char[]` arrays when possible, restrict file permissions, and never log passwords.

### 5.3 Why not manipulate the global truststore at runtime?

An erroneous pattern in parallel tests:

```java
System.setProperty("javax.net.ssl.trustStore", "a.p12");
// Later test B sets "b.p12" inside the same JVM.
```

This is an anti-pattern excerpt. Depending on the provider and initialization order, the default `SSLContext` or connection pools may already be created/cached; changing properties at runtime **carries no guarantee** that existing connections will pick up the new file. Two tests in the same process can race. Better approach: create isolated `SSLContext` instances as shown, inject them into clients, and verify with negative tests.

## 6. Locale: a formatting input parameter, not an incidental detail

`java.util.Locale` governs language/region conventions, affecting:

- Day/month names, formatting of numbers, currencies, percentages, and separators.
- Uppercase/lowercase conversions when calling overloads accepting `Locale`.
- Selection of resource bundles/localized messages.
- Certain default-locale parsing/formatting operations.
- Values sent over HTTP such as `Accept-Language` when required by the app.

**Locale does not automatically determine time zone.** `Locale.forLanguageTag("vi-VN")` is a region/language; `ZoneId.of("Asia/Ho_Chi_Minh")` is a time zone. Keep the two separate. A `vi-VN` user may live in Tokyo, and an API may store all data in UTC; never implicitly infer a zone from a locale.

### 6.1 Default Locale is process-global state

Methods like `Locale.getDefault()` and `Locale.setDefault(...)` read/mutate the process-wide default, affecting other threads. `Locale.getDefault(Locale.Category.FORMAT)` and `Locale.getDefault(Locale.Category.DISPLAY)` further allow distinguishing functional default categories. Relying on defaults in libraries/tests can make results vary across environments.

**Recommended practice:** pass `Locale` directly:

```java
NumberFormat n = NumberFormat.getNumberInstance(Locale.US);
DateTimeFormatter dt = DateTimeFormatter.ofPattern(
        "uuuu-MM-dd", Locale.ROOT);
String normalized = "TITLE".toLowerCase(Locale.ROOT);
```

These are excerpts; imports `NumberFormat`, `DateTimeFormatter`, `Locale`. For machine-readable API payloads (ISO 8601, JSON numbers, HTTP headers), prefer standard contracts and dedicated parsers rather than UI-locale formatting.

### 6.2 When to use Locale.ROOT?

`Locale.ROOT` is the language-neutral locale, usually sensible for normalizing **technical** names such as protocol tokens/identifiers when the spec calls for simple case-insensitivity. For example, `"TITLE".toLowerCase(Locale.ROOT)` returns `"title"`; the Turkish locale has special rules for `I`/`i`, so `toLowerCase(Locale.getDefault())` can produce a different key.

**Boundary:** `Locale.ROOT` does not replace full Unicode case-folding/normalization algorithms. For multilingual usernames/identifiers, validation must follow the **protocol/security spec** rather than assuming simple case normalization is safe Unicode comparison across all languages.

### 6.3 NumberFormat and DateTimeFormatter

- `NumberFormat.getNumberInstance(Locale.US)` formats `1234.5` as `1,234.5`.
- `NumberFormat.getNumberInstance(Locale.GERMANY)` typically formats it as `1.234,5`.
- `DateTimeFormatter.ofPattern("MMMM", Locale.US)` uses English month names.
- `DateTimeFormatter.ofPattern("MMMM", Locale.forLanguageTag("vi-VN"))` uses Vietnamese locale month names.
- `DateTimeFormatter.withZone(ZoneId.of(...))` sets the zone; **not synonymous with Locale**.

`NumberFormat`/`DecimalFormat` are mutable and must not be shared across threads without synchronization. `DateTimeFormatter` is immutable and thread-safe, suitable for reuse once format/zone are defined. In multi-JDK unit tests, localized text can change across **CLDR/locale data updates**; assert exact translated strings only when that is the API contract under test, while business-value tests should verify semantic equivalence.

## 7. Runnable demo 2 — locale, Turkish case, numbers, and timezone

This program explicitly creates `Locale` and `ZoneId` instances without reading or altering the default locale. Tests use a fixed date/time to run identically regardless of current date, CI machine, or OS timezone.

Save as **`LocaleExplicitDemo.java`**:

```java
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class LocaleExplicitDemo {
    public static void main(String[] args) {
        Locale us = Locale.US;
        Locale de = Locale.GERMANY;
        Locale tr = Locale.forLanguageTag("tr-TR");
        Locale vi = Locale.forLanguageTag("vi-VN");

        NumberFormat usNumber = NumberFormat.getNumberInstance(us);
        NumberFormat deNumber = NumberFormat.getNumberInstance(de);
        usNumber.setMinimumFractionDigits(1);
        usNumber.setMaximumFractionDigits(1);
        deNumber.setMinimumFractionDigits(1);
        deNumber.setMaximumFractionDigits(1);
        System.out.println("us-number=" + usNumber.format(1234.5));
        System.out.println("de-number=" + deNumber.format(1234.5));

        String key = "TITLE";
        System.out.println("root-normalized="
                + key.toLowerCase(Locale.ROOT));
        System.out.println("turkish-lower-different="
                + !key.toLowerCase(tr).equals(
                        key.toLowerCase(Locale.ROOT)));

        LocalDate calendarDate = LocalDate.of(2026, 11, 7);
        DateTimeFormatter monthEnglish =
                DateTimeFormatter.ofPattern("MMMM", us);
        DateTimeFormatter monthVietnamese =
                DateTimeFormatter.ofPattern("MMMM", vi);
        System.out.println("month-us=" + monthEnglish.format(calendarDate));
        System.out.println("month-vi=" + monthVietnamese.format(calendarDate));

        DateTimeFormatter fixedZone =
                DateTimeFormatter.ofPattern(
                        "uuuu-MM-dd HH:mm XXX", Locale.ROOT)
                        .withZone(ZoneId.of("Asia/Ho_Chi_Minh"));
        System.out.println("zone-explicit="
                + fixedZone.format(Instant.parse(
                        "2026-11-07T08:15:00Z")));
        System.out.println("root-decimal="
                + String.format(Locale.ROOT, "%.2f", new BigDecimal("2.5")));
        System.out.println("de-decimal="
                + String.format(de, "%.2f", new BigDecimal("2.5")));

        if (!"1,234.5".equals(usNumber.format(1234.5))
                || !"1.234,5".equals(deNumber.format(1234.5))
                || !"title".equals(key.toLowerCase(Locale.ROOT))
                || key.toLowerCase(tr).equals(key.toLowerCase(Locale.ROOT))
                || !"2026-11-07 15:15 +07:00".equals(
                        fixedZone.format(
                                Instant.parse("2026-11-07T08:15:00Z")))) {
            throw new AssertionError("Locale formatting mismatch");
        }
    }
}
```

Compile/run:

```bash
javac --release 11 -encoding UTF-8 LocaleExplicitDemo.java
java LocaleExplicitDemo
```

**Verified stdout on runtime:**

```text
us-number=1,234.5
de-number=1.234,5
root-normalized=title
turkish-lower-different=true
month-us=November
month-vi=tháng 11
zone-explicit=2026-11-07 15:15 +07:00
root-decimal=2.50
de-decimal=2,50
```

Explanation:

1. One mathematical value `1234.5` yields two different character representations, so never parse UI-locale numbers as invariant machine-readable API strings.
2. `turkish-lower-different=true` proves calling `String.toLowerCase()` without a locale can be dangerous for identifiers.
3. `month-vi=tháng 11` is current localized display; month translation wording can depend on the JDK's locale data.
4. `zone-explicit` converts `2026-11-07T08:15:00Z` to Vietnam time `+07:00` without calling `TimeZone.setDefault`.
5. `String.format(Locale.ROOT,"%.2f",...)` yields `2.50`, whereas German locale yields `2,50`. Never rely on `Locale.getDefault()` in assertions meant to be stable across machines.

**Separate contract from display:** If the API contract requires `2026-11-07T08:15:00Z`, compare `Instant.parse(...)` or `OffsetDateTime` rather than comparing a locale-dependent display string. When testing localized UX, only compare exact strings after pinning localization data versions.

## 8. Charset: Java strings differ from bytes on the network/disk

Java `String` represents Unicode characters per JVM internals, yet when crossing files, HTTP bodies, networks, or digital signatures, data must be **encoded into bytes**. `Charset` defines the mapping between characters and bytes.

### 8.1 Java 11 and the change in Java 18

**In Java 11** and JDKs before Java 18, the **default charset can depend on OS/locale/startup configuration**, especially on Windows with varying code pages. Thus `new String(bytes)`, `string.getBytes()`, and `new InputStreamReader(stream)` **without passing a Charset** can produce different results across environments.

Starting in **Java 18**, **JEP 400** specifies UTF-8 as the default charset for Java SE APIs under default conditions. This is a current change to know when upgrading JDKs, **not a reason to omit encoding specifications for data crossing API boundaries**. Compatibility/operational modes can still alter results; code expresses contracts more clearly when passing charsets explicitly.

```java
byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
String restored = new String(bytes, StandardCharsets.UTF_8);
```

This is an excerpt; requires `StandardCharsets` import and `value` variable. When sending HTTP, set the proper header (`Content-Type: application/json; charset=UTF-8` if required by contract) and verify the actual bytes. Modern JSON interop should use UTF-8 per protocol; never silently encode as ISO-8859-1 due to an OS default.

**Helpful exception note:** `Files.newBufferedReader(Path)` and `Files.newBufferedWriter(Path,...)` in `java.nio.file.Files` already use UTF-8 when no charset is passed per Java 11's contract; even so, passing `StandardCharsets.UTF_8` explicitly keeps code reviews consistent and avoids confusion with `FileReader`/`InputStreamReader`, which follow different rules.

### 8.2 Strict decoding vs replacement

Some decoding APIs silently substitute malformed byte sequences with a replacement character (like `�`) instead of throwing an error, causing silent data loss. When verifying payloads that must strictly adhere to UTF-8, use:

```java
CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);
CharBuffer characters = decoder.decode(ByteBuffer.wrap(bytes));
```

This is an **excerpt** requiring imports for `CharsetDecoder`, `CodingErrorAction`, `StandardCharsets`, `CharBuffer`, `ByteBuffer`, and variable `bytes`. For invalid bytes, `decode` throws `CharacterCodingException`; the program must reject/report the input error instead of silently altering content. For APIs receiving raw bytes to verify signatures/hashes, **verify the raw bytes before converting**.

### 8.3 UTF-8 BOM, line endings, and configuration files

- UTF-8 BOM is optional; some parsers keep BOM as the first character while others strip it. Do not arbitrarily add/strip BOM if the contract demands exact bytes.
- `System.lineSeparator()` returns the environment's newline; for protocols/file formats specifying `\n` or `\r\n`, use the exact contract characters.
- `Properties.load(InputStream)` uses **ISO-8859-1** with escape sequences per specification; when needing UTF-8 properties files with `Properties`, open via `InputStreamReader(..., StandardCharsets.UTF_8)` and call `load(Reader)`. Do not assume every Java properties parser reads UTF-8 just because Java 18 changed the default charset.
- `Files.writeString/readString` exist in Java 11 and have overloads taking `Charset`; for important config files, pass `StandardCharsets.UTF_8` explicitly.
- Concatenated/digitally signed data must specify normalization/newlines/charset so both sides produce the **exact same byte sequence**. Locale does not replace charset, and charset does not replace choosing normalization/contract rules.

## 9. Runnable demo 3 — UTF-8, malformed bytes, and closing resources

This demo:

1. Creates an isolated temporary directory for one test run.
2. Writes text containing Vietnamese diacritics, dashes, and Japanese using `BufferedWriter` with explicit UTF-8.
3. Reads it back using UTF-8 `BufferedReader`, verifying content and EOF.
4. Uses `InputStream.transferTo(OutputStream)` (available since Java 9) to copy bytes and verify both files match identically.
5. Decodes a malformed UTF-8 byte sequence using `CodingErrorAction.REPORT` and requires an exception.
6. Closes streams via `try-with-resources` and deletes test files/directories; zero leaked file handles.

Save as **`CharsetResourcesDemo.java`**:

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;

public class CharsetResourcesDemo {
    public static void main(String[] args) throws Exception {
        Path dir = Files.createTempDirectory("java11-encoding-");
        Path original = dir.resolve("unicode.txt");
        Path copy = dir.resolve("copy.txt");
        String message = "Tiếng Việt – café – 日本語";
        boolean readAfterClose = false;
        boolean copiedExactly = false;

        try {
            try (BufferedWriter writer = Files.newBufferedWriter(
                    original, StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE)) {
                writer.write(message);
                writer.newLine();
                writer.write("Line two");
            }

            try (BufferedReader reader = Files.newBufferedReader(
                    original, StandardCharsets.UTF_8)) {
                readAfterClose = message.equals(reader.readLine())
                        && "Line two".equals(reader.readLine())
                        && reader.readLine() == null;
            }

            long bytesCopied;
            try (InputStream input = Files.newInputStream(original);
                 OutputStream output = Files.newOutputStream(
                         copy, StandardOpenOption.CREATE_NEW,
                         StandardOpenOption.WRITE)) {
                bytesCopied = input.transferTo(output); // Java 9+
            }
            copiedExactly = bytesCopied == Files.size(original)
                    && Arrays.equals(Files.readAllBytes(original),
                                     Files.readAllBytes(copy));

            byte[] brokenUtf8 = {(byte) 0xC3, (byte) 0x28};
            boolean malformedRejected = false;
            try {
                StandardCharsets.UTF_8.newDecoder()
                        .onMalformedInput(CodingErrorAction.REPORT)
                        .onUnmappableCharacter(CodingErrorAction.REPORT)
                        .decode(ByteBuffer.wrap(brokenUtf8));
            } catch (CharacterCodingException expected) {
                malformedRejected = true;
            }

            System.out.println("utf8-roundtrip=" + readAfterClose);
            System.out.println("stream-copy-exact=" + copiedExactly);
            System.out.println("malformed-utf8-rejected="
                    + malformedRejected);
            System.out.println("utf8-alias="
                    + java.nio.charset.Charset.forName("utf8")
                            .equals(StandardCharsets.UTF_8));
            System.out.println("default-charset-is-used=false");

            if (!readAfterClose || !copiedExactly || !malformedRejected) {
                throw new AssertionError("Charset/resource test failed");
            }
        } finally {
            Files.deleteIfExists(copy);
            Files.deleteIfExists(original);
            Files.deleteIfExists(dir);
        }
        System.out.println("temporary-directory-deleted="
                + Files.notExists(dir));
    }
}
```

Run:

```bash
javac --release 11 -encoding UTF-8 CharsetResourcesDemo.java
java CharsetResourcesDemo
```

**Verified stdout:**

```text
utf8-roundtrip=true
stream-copy-exact=true
malformed-utf8-rejected=true
utf8-alias=true
default-charset-is-used=false
temporary-directory-deleted=true
```

**Explanation:** `utf8-roundtrip=true` proves test text is preserved identically when both sides use UTF-8. `stream-copy-exact=true` compares bytes, not merely strings. `malformed-utf8-rejected=true` confirms the decoder throws instead of silently replacing data. The line `default-charset-is-used=false` describes the test source explicitly specifying the charset; it does not inspect `Charset.defaultCharset()` JVM-wide.

**Do not use `Files.readAllBytes` to copy huge files in production**: the demo calls it only to verify small fixtures. When an API must handle large bodies/files, use streaming with byte limits. `InputStream.transferTo` can copy data until EOF, so untrusted input needs quotas/limits to prevent uncontrolled disk consumption.

## 10. System resources: lifecycle is part of the API contract

A stable integration test must manage **streams, sockets, files, background threads, processes, and HTTP connections**. Use `try-with-resources` for `AutoCloseable` types:

```java
try (InputStream in = Files.newInputStream(source);
     OutputStream out = Files.newOutputStream(target)) {
    in.transferTo(out);
}
```

This is an excerpt requiring valid `source/target`. Java 11 `InputStream.transferTo` is a still-recommended public API; no internal APIs needed.

| Resource | Java 11 rule | Failure symptom |
|---|---|---|
| File input/output stream | `try-with-resources` | Locked files, FD/handle leaks |
| BufferedReader/Writer | `try-with-resources`, flush when needed | Truncated output, file cannot be deleted |
| SSLSocket/Socket/ServerSocket | `try-with-resources` + connect/read timeouts | Test hangs, port busy, pending handshake |
| HttpResponse.BodyHandlers.ofInputStream | **Close body InputStream** after reading | Connection/resource never released |
| Java 11 `HttpClient` | Reuse, manage lifecycle by client design | Creating excessive clients/connections/executors |
| ExecutorService | `shutdown`/`awaitTermination`, fallback `shutdownNow` | Threads alive after test |
| Process from ProcessBuilder | `waitFor(timeout,unit)`, destroy on timeout | Zombie/hanging child JVM |
| `Files.list/walk/lines` streams | Close `Stream` with try-with-resources | Open file/directory handles held too long |
| Temp files/directories | Unique names, `finally` cleanup | Non-idempotent tests, full disk |
| CharsetDecoder/DateTimeFormatter | No file handles | Follow contract/thread-safety rules |

**Version-specific:** `HttpClient` in **Java 11** **does not yet** have a `close()`/`AutoCloseable` lifecycle like newer JDKs; do not write `try (HttpClient c = ...)` in Java 11-targeted code. It still manages internal connections; instantiate clients with a reasonable lifecycle and close the **response InputStream** when streaming bodies. Similarly, Java 11 `ExecutorService` **cannot be used as an AutoCloseable resource**; call shutdown and await rather than writing `try (ExecutorService e=...)` from newer JDK APIs.

### 10.1 Timeouts are not optional

- `HttpClient.Builder.connectTimeout(Duration)` limits connection establishment time.
- `HttpRequest.Builder.timeout(Duration)` sets an appropriate per-request timeout.
- `Socket.setSoTimeout` bounds blocking socket read durations.
- `Process.waitFor(timeout, TimeUnit)` prevents tests from hanging indefinitely.
- Test servers should bind an **ephemeral port** (port 0), never hardcoding 8080/8443 and causing CI conflicts.
- For reading/writing long responses, bound **byte count, total duration, and rate**, not just connection establishment timeout.

When a timeout occurs, tests must **clean up** workers, files, and sockets and fail clearly. Never treat "waiting long enough" as a fix for races/concurrency bugs or unresponsive dependencies.

### 10.2 Temp paths and security

- Use `Files.createTempDirectory`/`createTempFile` for unique names, preventing fixed filenames from being overwritten by other tests.
- Close streams before calling `Files.deleteIfExists`, especially on Windows where open files usually cannot be deleted.
- Never concatenate paths from untrusted user input and write to the filesystem; prevent path traversal and symlink attacks via validation/policy.
- When creating temp files holding sensitive keys/certs/responses, apply proper permissions, clean up after tests, and never upload them to public artifacts.
- Do not change `System.setProperty("java.io.tmpdir",...)` mid-test expecting all JDK APIs to switch temp directories immediately; pass explicit directories in tests.

## 11. Process-global configuration and test isolation

Beyond the default TLS context, the following settings have JVM-wide effects:

| API/Property | Scope of impact |
|---|---|
| `Locale.setDefault(...)` | **Process** default locale, can affect multiple threads |
| `Locale.setDefault(Locale.Category.FORMAT,...)` | Process default format category |
| `TimeZone.setDefault(...)` | Process default time zone |
| `System.setProperty("user.language",...)` | Process-wide property, no guarantee cached objects update |
| `System.setProperty("file.encoding",...)` | Not a portable way to change already-initialized default charset |
| `System.setProperty("javax.net.ssl.trustStore",...)` | May affect new default JSSE contexts, while cached/old contexts remain |
| `SSLContext.setDefault(...)` | Replaces JVM-wide default SSL context |
| `System.setOut(...)` | Global stdout, can interfere with parallel tests |
| `Security.setProperty(...)` | Broadly affects security algorithms/JCA policy |

If a test must simulate a different system environment, a cleaner approach is to **spawn a separate JVM** with the desired process/system properties. Use `ProcessBuilder` with **separate argument strings**, never concatenating shell commands from user strings. Within the same process, pass `Locale`, `ZoneId`, `Charset`, and `SSLContext` into components rather than relying on defaults.

### 11.1 Example of why restoring defaults is not enough

```java
Locale original = Locale.getDefault();
try {
    Locale.setDefault(Locale.GERMANY);
    // Test something.
} finally {
    Locale.setDefault(original);
}
```

This code **cleans up yet remains an anti-pattern for parallel tests**: another thread may format data precisely while the German default is active, or a library may cache a formatter/locale during that window. Use a child JVM or dependency injection; if mutating global state is unavoidable, run tests serially under proper test isolation.

## 12. Runnable demo 4 — isolating Locale and System properties via child JVM

This example launches a child Java process via `ProcessBuilder`. The child changes `Locale.setDefault(Locale.FRANCE)` and a test-named system property. The parent waits up to 15 seconds, reads small output, and verifies the child genuinely changed **its own** state while the parent's locale and property remained unchanged.

Save as **`SystemResourceIsolationDemo.java`**:

```java
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Locale;
import java.util.concurrent.TimeUnit;

public class SystemResourceIsolationDemo {
    public static void main(String[] args) throws Exception {
        if (args.length > 0 && "child".equals(args[0])) {
            Locale.setDefault(Locale.FRANCE); // changes this process globally
            System.setProperty("training.api.mode", "child-only");
            System.out.println("child-locale="
                    + Locale.getDefault().toLanguageTag());
            System.out.println("child-property="
                    + System.getProperty("training.api.mode"));
            return;
        }

        Locale parentLocale = Locale.getDefault();
        String parentProperty =
                System.getProperty("training.api.mode");

        boolean windows = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT).contains("windows");
        Path javaExecutable = Paths.get(System.getProperty("java.home"),
                "bin", windows ? "java.exe" : "java");
        ProcessBuilder builder = new ProcessBuilder(
                javaExecutable.toString(),
                "-cp", System.getProperty("java.class.path"),
                SystemResourceIsolationDemo.class.getName(), "child");
        builder.redirectErrorStream(true);
        Process child = builder.start();
        child.getOutputStream().close();

        boolean finished = child.waitFor(15, TimeUnit.SECONDS);
        if (!finished) {
            child.destroyForcibly();
            child.waitFor();
            throw new IllegalStateException("Child JVM exceeded 15 seconds");
        }
        String output;
        try (InputStream stream = child.getInputStream()) {
            output = new String(stream.readAllBytes(),
                    StandardCharsets.UTF_8);
        }

        boolean childSucceeded = child.exitValue() == 0;
        boolean childLocale = output.contains("child-locale=fr-FR");
        boolean childProperty = output.contains(
                "child-property=child-only");
        boolean unchangedLocale =
                Locale.getDefault().equals(parentLocale);
        boolean unchangedProperty =
                java.util.Objects.equals(parentProperty,
                        System.getProperty("training.api.mode"));

        System.out.println("child-exit-zero=" + childSucceeded);
        System.out.println("child-locale-updated=" + childLocale);
        System.out.println("child-property-updated=" + childProperty);
        System.out.println("parent-locale-unchanged=" + unchangedLocale);
        System.out.println("parent-property-unchanged=" + unchangedProperty);
        if (!childSucceeded || !childLocale || !childProperty
                || !unchangedLocale || !unchangedProperty) {
            throw new AssertionError("Global state leaked between processes");
        }
    }
}
```

Compile/run:

```bash
javac --release 11 -encoding UTF-8 SystemResourceIsolationDemo.java
java SystemResourceIsolationDemo
```

**Verified stdout:**

```text
child-exit-zero=true
child-locale-updated=true
child-property-updated=true
parent-locale-unchanged=true
parent-property-unchanged=true
```

**Explanation:** `ProcessBuilder` locates the `java` binary under `java.home/bin`, reuses the current classpath, and runs the class with argument `child`. Only the child calls `Locale.setDefault`/`System.setProperty`; the parent compares against its initial values. This is a far more reliable *isolation* check than trying to verify property restoration inside the same JVM when tests run in parallel.

**Demo limitation:** The child prints only a few lines, so the parent waits for exit and calls `InputStream.readAllBytes()` without filling the pipe buffer. In production, **read/redirect stdout and stderr concurrently** if the child might print substantial data rather than waiting for exit on a full pipe; you can use `ProcessBuilder.redirectOutput/redirectError` to managed temp files with size monitoring. `Process.waitFor(timeout)` must pair with `destroyForcibly()` and cleanup if the child hangs; check the process exit code rather than relying on arbitrary message substrings when output protocols are complex.

## 13. Verifying HTTP APIs: locale, charset, and stream body

Java 11 includes the public HTTP Client in `java.net.http`:

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(4))
        .build();

HttpRequest request = HttpRequest.newBuilder(URI.create(url))
        .header("Accept-Language", "vi-VN")
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();

HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());
try (InputStream body = response.body()) {
    // Decode response according to Content-Type/charset contract.
}
```

This is an **excerpt**, requiring imports for `HttpClient`, `HttpRequest`, `HttpResponse`, `InputStream`, `Duration`, `URI`, and variable `url`. `HttpClient` does not automatically infer the caller's locale to add `Accept-Language` per business contract; tests must set the header if the service expects it. And `BodyHandlers.ofInputStream` delegates **reading/closing the body** to the caller.

### 13.1 Runnable demo 5 — local HTTP API without external network

The final demo uses `jdk.httpserver` (a module included in JDK 11) to spin up a server listening only on `127.0.0.1` on an ephemeral port. The API returns `Content-Type: text/plain; charset=UTF-8` and body `Xin chào – locale=vi-VN`. The Java 11 client sends `Accept-Language: vi-VN`, sets timeouts, and closes the response body stream before stopping the server.

Save as **`ApiHttpLocalDemo.java`**:

```java
import com.sun.net.httpserver.HttpServer;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Locale;

public class ApiHttpLocalDemo {
    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress(
                        InetAddress.getByName("127.0.0.1"), 0), 4);
        server.createContext("/hello", exchange -> {
            String language = exchange.getRequestHeaders()
                    .getFirst("Accept-Language");
            String text = "Xin chào – locale=" + language;
            byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=UTF-8");
            exchange.sendResponseHeaders(200, bytes.length);
            try (OutputStream response = exchange.getResponseBody()) {
                response.write(bytes);
            } finally {
                exchange.close();
            }
        });
        server.start();
        try {
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(4))
                    .build();
            URI url = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/hello");
            HttpRequest request = HttpRequest.newBuilder(url)
                    .header("Accept-Language",
                            Locale.forLanguageTag("vi-VN").toLanguageTag())
                    .timeout(Duration.ofSeconds(5)).GET().build();
            HttpResponse<InputStream> result = client.send(request,
                    HttpResponse.BodyHandlers.ofInputStream());

            String payload;
            try (InputStream body = result.body()) {
                payload = new String(body.readAllBytes(),
                        StandardCharsets.UTF_8);
            }

            boolean typeMatches = "text/plain; charset=UTF-8".equals(
                    result.headers().firstValue("Content-Type")
                            .orElse(""));
            boolean bodyMatches =
                    "Xin chào – locale=vi-VN".equals(payload);
            System.out.println("http-status=" + result.statusCode());
            System.out.println("explicit-charset-response="
                    + typeMatches);
            System.out.println("explicit-locale-request=true");
            System.out.println("utf8-payload-matches=" + bodyMatches);
            System.out.println("body-stream-closed=true");
            if (result.statusCode() != 200 || !typeMatches
                    || !bodyMatches) {
                throw new AssertionError("Local API contract mismatch");
            }
        } finally {
            server.stop(0);
        }
    }
}
```

Compile/run:

```bash
javac --release 11 --add-modules jdk.httpserver -encoding UTF-8 ApiHttpLocalDemo.java
java --add-modules jdk.httpserver ApiHttpLocalDemo
```

**Verified stdout:**

```text
http-status=200
explicit-charset-response=true
explicit-locale-request=true
utf8-payload-matches=true
body-stream-closed=true
```

**Reading the output:** `http-status=200` confirms the status, yet the API contract also verifies `Content-Type`, the locale sent in the request, **UTF-8 bytes of the response body**, and closing the stream. The line `explicit-locale-request=true` in the demo describes the explicit request construction; the Vietnamese text appearing in the body confirms the server received the header and responded accordingly.

**Do not turn a server fixture into a production server:** `com.sun.net.httpserver.HttpServer` is a public API in the `jdk.httpserver` module, convenient for local testing, yet this illustrative program is intentionally minimal with no authentication, throttling, request size limits, or logging policy for Internet exposure. It binds loopback only and never exposes to a public network.

### 13.2 From local HTTP to production HTTPS

For real HTTPS APIs, add:

- `HttpClient.newBuilder().sslContext(customContext)` with `TrustManagerFactory` initialized from the appropriate truststore.
- Keep default TLS/hostname verification active; never use properties to "disable hostname verification".
- Control redirects and target hosts so Authorization headers/credentials are never accidentally forwarded to another origin.
- Ensure body charset/schema adhere to Content-Type/JSON contracts and handle error statuses properly.
- Apply timeouts and bounded body processing; for large bodies use streaming/streaming JSON parsers instead of `readAllBytes`.
- Test servers via localhost SAN certificates as verified in the TLS demo; never use those generated test certificates in production.

## 14. Managing truststores as deployment resources

### 14.1 Certificate provenance and trust management

A production truststore should contain **only approved trust anchors**. Management workflow:

1. Obtain CA/root/intermediate certificates through official channels and verify fingerprints/chains against an independent source.
2. Store the truststore in an appropriate location rather than directly overwriting `cacerts` inside the JDK image without an upgrade management strategy.
3. Apply minimal file permissions, protect secrets, and control container mounts/volumes.
4. Track certificate expiry/algorithm constraints and plan rotation ahead of expiration.
5. Create a new truststore/SSLContext on updates, test handshakes, and only then switch clients/connection pools to the new trust policy.
6. Never mix dev/test CAs with production CAs by default.
7. Log **non-sensitive metadata** (aliases/counts/certificate fingerprints if policy permits), never private keys, passwords, or raw tokens.
8. With mTLS, manage identity keystores and truststores separately with independent key/permission lifecycles.

**A truststore password does not equate to encryption protecting a private key** — a truststore may hold only public certs, with the password mostly guarding file integrity. An identity keystore holds far more sensitive private keys and demands stronger protection. Never use "it's only a test cert" as an excuse to commit a production private key to Git.

### 14.2 Fail-fast truststore path testing

When configuring a custom path, verify the file exists/is readable during setup and `KeyStore.load`, rather than letting the first outbound request fail later with a hard-to-trace PKIX error. For files updated while running, implement controlled reloading to avoid reading a partially written file. One operational pattern is an **atomic swap** of the new config file on the same filesystem where supported, followed by creating a new client/context.

Do not rely on a Java client automatically watching and reloading a truststore when the file on disk changes. SSL sessions/connection pools may keep using old state; measure, test, and implement an explicit lifecycle.

### 14.3 TLS diagnostics without leaking secrets

On SunJSSE/HotSpot, diagnostic logging can be enabled such as:

```bash
java -Djavax.net.debug=ssl,handshake YourApplication
```

This is a **command pattern**, not a complete program. TLS debug logs can be huge and contain internal details like hostnames, certificates, and session metadata. Enable only in controlled environments, bound duration and retention, and redact before sharing. Never leave verbose TLS logging permanently enabled in production just to catch errors.

Common error classification:

| Error message/category | Common cause | Check |
|---|---|---|
| `PKIX path building failed` | Missing CA/cert, invalid chain | Correct truststore file and approved CAs |
| `No subject alternative DNS name matching` | SAN does not match hostname | Expected peer hostname and cert SAN |
| `Keystore was tampered with, or password was incorrect` | Wrong password/type or corrupted data | Keystore format, secret, checksum, provider |
| `No such file`/`AccessDenied` | Wrong path/permissions | Filesystem/mount/permissions |
| `handshake_failure` | Cert, auth, protocol, or cipher mismatch | SSL debug, provider, and TLS policy |
| `certificate expired` | Expired | Rotation/certificate validity |
| Connection hangs | Missing timeout/unresponsive dependency | Connect/read/request timeouts and process budget |

Messages can vary across JDKs/providers, so tests should assert **error type/behavior** rather than hardcoding verbatim exception text.

## 15. Portability: Java 11 vs newer JDKs

| Topic | Java 11 | Modern Java | Durable practice |
|---|---|---|---|
| Default charset | Can vary by OS/locale/startup | JEP 400: UTF-8 default since Java 18 | Pass `StandardCharsets.UTF_8` |
| Default keystore | PKCS12 per JEP 229 | PKCS12 remains standard | Specify type explicitly on load |
| Default truststore | JSSE properties/jssecacerts/cacerts | Depends on VM/image/provider | Use per-app truststore/context when needed |
| TLS | JSSE supports TLS 1.3 in Java 11 | Security/algorithm configs evolve across JDKs | Never hardcode weak ciphers; test handshakes |
| Locale data | JDK/vendor CLDR data | May be updated | Pin locale and test semantics |
| Zone rules | JDK tzdb | May be updated | Use explicit `ZoneId`; test specific dates intentionally |
| HttpClient | Java 11 API, not AutoCloseable | Lifecycle APIs extended later | Code to actual baseline |
| Resource streams | `AutoCloseable` standard | Still standard | try-with-resources |
| ExecutorService | Manual shutdown in Java 11 | Newer APIs in later JDKs | Shutdown/await for Java 11 |
| System properties | Process-global | Still process-global | Inject config or use child JVM |

**Do not write tests that "only pass if default charset is UTF-8"** for a Java 11 codebase serving multiple environments, unless that is an **intentional precondition** enforced at runtime. It is more durable not to depend on defaults when protocol/file encodings are defined. Conversely, when upgrading to Java 18+, test older code relying on default charsets because behavior may change; this is an important modern compatibility check.

### 15.1 Locale can affect parsing but should never affect numeric JSON

Per JSON rules, the decimal separator is a dot, independent of UI locale. If a program uses `String.format(Locale.GERMANY, "%.2f", value)` to build JSON numbers, it can emit `2,50` instead of `2.50` and produce invalid JSON. Use a compliant JSON serializer or locale-independent numeric serialization; never assemble JSON responses from localized text.

### 15.2 Time zones and clocks must be controlled dependencies

Verification of timestamped APIs should use `Clock.fixed(Instant, ZoneId)` or inject a `Clock` into testable code, instead of assuming `LocalDateTime.now()` yields consistent instants across machines. `Instant` suits absolute timestamps, while `OffsetDateTime`/`ZonedDateTime` suit contracts carrying offsets/zones. Never call `TimeZone.setDefault` in parallel tests to "stabilize" timestamps.

### 15.3 Command line and console encoding

Consoles/terminals on Windows and Linux can render Unicode differently depending on encoding and locale even when file bytes are right. When testing APIs, prefer comparing **Unicode strings** or **UTF-8 bytes** read from I/O rather than relying solely on how a console renders characters. Compile with `javac -encoding UTF-8` and specify file encodings explicitly. Java 11 has JDK-specific console behavior; never infer from `Charset.defaultCharset()` that all consoles share the same encoding.

## 16. Pre-run checklist for API tests

- **Trust material:** right truststore file, explicit type, valid password/permissions, unexpired test cert, accurate SAN.
- **TLS:** verify chain and hostname, test rejection cases too, never disable validation.
- **Locale:** locales used in requests and number/date formatting passed explicitly.
- **Time zone/clock:** fixed ZoneId and test instant, or injected Clock.
- **Charset:** explicit byte encoding and Content-Type charset; strict decoder when malformed bytes must be rejected.
- **File resources:** close InputStream/OutputStream/Reader/Writer and clean up temp artifacts.
- **Socket resources:** loopback/ephemeral port for tests, timeouts for connect/read/handshake.
- **HTTP client:** response body read/closed; avoid needlessly creating a new client per request.
- **Global state:** never mutate defaults in parallel tests; use child processes when changes must be tested.
- **Concurrency:** bounded executors/queues, shutdown and await, prevent thread leaks.
- **Secrets:** never log passwords/keys/tokens or embed real credentials in command lines/test fixtures.
- **Portability:** test on target JDK/vendor/OS, especially charset/CLDR/tzdb and TLS defaults.
- **Assertions:** check behavior/status/headers/bytes and negative security cases; avoid brittle error messages or localized strings when not part of the contract.
- **Quotas:** bound response bytes, time, file/process counts, disk, and test-runner permissions.
- **Cleanup:** test results must be order-independent, repeatable, and leave user state intact.

## 17. Recommended QA matrix

| Group | Scenario | Expected outcome to verify |
|---|---|---|
| TLS/truststore | PKCS12 with 1 localhost cert | Loads cleanly, cert count=1 |
| TLS/truststore | Client with matching truststore | Handshake succeeds |
| TLS/identity | Hostname mismatches SAN | Handshake rejected |
| TLS/trust | Empty truststore | Rejected |
| TLS/config | Nonexistent path | Fails fast, no unwanted trust-all/fallback |
| TLS/config | Wrong password | Clear load failure |
| TLS/lifecycle | Cert rotation in deployment | New context/client created & tested |
| TLS/security | SSLParameters hostname check | `HTTPS` endpoint identification enabled |
| Locale | US/German number format | Separators match locale |
| Locale | Turkish uppercase I | ROOT normalization differs from Turkish |
| Locale | English/Vietnamese month | Localized data matches JDK |
| Time zone | Fixed Instant + Asia/Ho_Chi_Minh | Explicit offset/time, independent of system default |
| Charset | Vietnamese/Japanese UTF-8 | Roundtrip and byte comparison match |
| Charset | Invalid UTF-8 | Strict decoding throws error |
| Charset | Non-UTF-8 default | App still works via explicit charset |
| Files | BufferedReader/Writer closed | No open handles left, cleanup succeeds |
| Files | Stream copy | Byte-for-byte equal |
| Process | Child changes Locale | Parent locale unchanged |
| Process | Child changes system property | Parent property unchanged |
| Process | Hanging child | Timeout/kill/cleanup |
| HTTP | Local server `127.0.0.1:0` | Does not touch Internet or hardcoded ports |
| HTTP | Accept-Language vi-VN | Server reads header accurately |
| HTTP | Content-Type UTF-8 | Client verifies response metadata |
| HTTP | UTF-8 payload | Body read and Unicode matched accurately |
| HTTP | BodyHandlers.ofInputStream | InputStream closed after reading |
| Resources | Server/client closed | No orphaned resources left after test |

If a test mutates system properties and only passes when run in isolation, **test isolation** is likely insufficient. If the same returned body differs due to default Locale/charset, check input/headers/encoding contracts rather than loosening assertions to "make it pass". For TLS errors, never disable validation just to turn the suite green.

## 18. Common mistakes

| Mistake | Consequence | Proper practice |
|---|---|---|
| Confusing identity keystore with truststore | Has key pair yet doesn't trust peer | Distinguish KeyManager and TrustManager |
| Setting bad trustStore path expecting fallback to `cacerts` | May initialize an empty truststore | Fail-fast path check, validate material |
| Importing every encountered cert | Uncontrolled expansion of trust anchors | Verify fingerprints and least trust |
| Disabling hostname verification | MITM/peer spoofing | Check SAN/HTTPS endpoint identification |
| Writing a trust-all X509TrustManager | Every cert accepted | Properly configured PKIX trust manager |
| Loading PKCS12 file assuming JKS default | Load error/provider mismatch | Explicit `KeyStore.getInstance("PKCS12")` |
| Committing private key to Git | Secret exposure | Secret manager, ephemeral test fixtures |
| Using `System.setProperty` for TLS in parallel tests | Races/cached contexts | Per-client `SSLContext` |
| Editing truststore file expecting live clients to update immediately | Connections keep old trust policy | Manage rotation/context lifecycle |
| Calling `String.toLowerCase()` on technical keys | Turkish-I bug | `Locale.ROOT` when contract permits |
| Using default `NumberFormat` for JSON numbers | Commas break JSON | Standard serializer, locale-invariant |
| Inferring timezone from `Locale` | Wrong user date/time | Explicit `ZoneId` |
| Sharing `NumberFormat` across threads | Races/malformed output | Per-thread/per-call or synchronized |
| Using `new String(bytes)` when API charset is fixed | Mojibake across OS/JDKs | `new String(bytes, UTF_8)` |
| Decoding malformed UTF-8 via silent replacement | Silent data loss | `CodingErrorAction.REPORT` when contract requires |
| Treating JDK 18 default UTF-8 as a Java 11 property | Fails on older Windows/runtimes | Check version or specify charset explicitly |
| Calling `Properties.load(InputStream)` expecting default UTF-8 | Misreads Vietnamese | `load(Reader)` with explicit UTF-8 |
| Forgetting to close `HttpResponse<InputStream>.body()` | Connection/resource leaks | Try-with-resources |
| Using `try(HttpClient c=...)` from newer APIs | Does not compile on Java 11 | Lifecycle matching baseline |
| Using `try(ExecutorService e=...)` in Java 11 | Java 11 lacks AutoCloseable contract | Shutdown/awaitTermination |
| No timeouts on TLS/HTTP/processes | CI hangs indefinitely | Connect/read/request/wait timeouts |
| Binding fixed ports in integration tests | Collisions between suites | Loopback + ephemeral port 0 |
| Not deleting temp files after tests | Leaks secrets/disk/FDs | Finally cleanup after closing |
| Calling `Locale.setDefault` then restoring in parallel tests | Races still occur | Child JVM or inject locale |
| Leaving response size unbounded | Exhausts memory/disk | Bound bytes/streaming |
| Hardcoding TLS exception messages | Flaky across JDKs/providers | Check behavior/exception class |
| Treating Content-Type header as proof of body charset | Body bytes might still be wrong | Check bytes and decode properly |
| Skipping negative security tests | Validation disabled silently passes positive tests | Assert rejection of wrong host/CA |

## 19. Exercises with answers

**Exercise 1 — Empty truststore.** A Java 11 HTTPS client sees a cert with a matching SAN, yet the truststore lacks the required CA. Should a `HostnameVerifier` that always returns `true` be enabled?  
**Answer:** No. Hostname verification and trust-chain validation are two separate conditions. Trust the proper approved CA/cert while continuing to verify hostnames.

**Exercise 2 — Default truststore.** On SunJSSE, when `javax.net.ssl.trustStore` is not declared, which files does JSSE look for?  
**Answer:** `jssecacerts` first, then `cacerts` in `java.home/lib/security`. If the property is set to a **nonexistent** file, it may create an empty truststore rather than falling back; validate paths explicitly.

**Exercise 3 — PKCS12.** Why create an isolated `SSLContext` instead of calling `SSLContext.setDefault` across parallel tests?  
**Answer:** Avoids process-global side effects, gives each client/test its own trust policy, and prevents races/caching issues with the default context.

**Exercise 4 — Keystore vs truststore.** A server holds its private key/cert in `identity.p12`; the client only wants to trust the server's public certificate. Which file does each need?  
**Answer:** The server uses the identity keystore; the client uses a truststore containing the verified public certificate or CA anchor, without the server's private key.

**Exercise 5 — SAN.** A client trusts the `localhost` certificate yet connects with `expectedHost` set to `other.invalid`. What must a proper test produce?  
**Answer:** The handshake must be rejected due to endpoint identification/hostname mismatch, even though the chain is trusted.

**Exercise 6 — Turkish.** Why might `"TITLE".toLowerCase()` produce different technical keys across machines?  
**Answer:** The no-arg overload uses the default locale, and Turkish has different rules for `I` than English. Use `Locale.ROOT` when the spec calls for neutral keys, while adhering to the application's Unicode/protocol rules.

**Exercise 7 — Zone.** Does calling `Locale.forLanguageTag("vi-VN")` ensure displayed times use Vietnam time?  
**Answer:** No. Use `ZoneId.of("Asia/Ho_Chi_Minh")` or offsets/clocks per the time contract.

**Exercise 8 — Java 11 charset.** Why does `new String(bytes)` risk differing results on Windows Java 11 compared to JDK 18?  
**Answer:** Java 11's default charset depends on the environment, whereas JEP 400 made UTF-8 the default starting in Java 18. Pass an explicit charset for stability.

**Exercise 9 — Malformed UTF-8.** An API requires rejecting non-UTF-8 bytes. Can a default decoder with replacement be used?  
**Answer:** Not when strict validation is required. Use `CodingErrorAction.REPORT` and catch `CharacterCodingException`.

**Exercise 10 — File resources.** Writing UTF-8 without closing `BufferedWriter` before reading back: what are the risks?  
**Answer:** Unflushed bytes, held file handles, and inability to delete the file. Use try-with-resources.

**Exercise 11 — HttpClient.** In Java 11, can you write `try (HttpClient client = ...)`?  
**Answer:** Not under the Java 11 API; manage client lifecycle explicitly and close the response body `InputStream` when using `BodyHandlers.ofInputStream`.

**Exercise 12 — Child process.** Why is testing `Locale.setDefault` in a child JVM more reliable than changing and restoring it in a parallel test?  
**Answer:** The child has its own process-global state, so mutations cannot be observed by test threads in the parent.

**Exercise 13 — Content-Type.** An API returns header `charset=UTF-8` yet the body is invalid UTF-8 bytes. Should this pass?  
**Answer:** No. Verify both header and payload bytes/decoding, reporting a contract violation.

**Exercise 14 — Test password.** Does the hardcoded `local-test-only` password in fixtures serve as guidance for managing production secrets?  
**Answer:** No. It is a dummy value for temporary self-generated certs; real secrets must be provisioned/protected via secret management systems and access controls.

**Exercise 15 — Default locale.** Test A temporarily sets German locale while Test B formats numbers without passing a locale. Why can Test B be flaky?  
**Answer:** Default locale is process-wide; B may execute while A has changed the default. Pass `Locale` explicitly or isolate JVMs.

**Exercise 16 — Timeouts.** When a subprocess test might print several MB of stdout, should you call `waitFor` before reading the pipe?  
**Answer:** No, the pipe buffer can fill and block the child before exit. Read output concurrently, redirect to files, or design bounded output protocols.

**Exercise 17 — Certificate rotation.** After updating `trust.p12` on disk, can you be sure a running `HttpClient` uses the new trust anchors?  
**Answer:** No. Manage `SSLContext`/client/connection pool lifecycles and verify after rotation.

**Exercise 18 — UTF-8 default in Files.** Java 11 `Files.newBufferedReader(path)` already defaults to UTF-8. Why still pass `StandardCharsets.UTF_8`?  
**Answer:** Clarifies the contract during review, avoids confusion with APIs using the default charset, and keeps test intent consistent.

## 20. Standard references and still-applicable knowledge sources

- [Java SE 11 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/11/security/java-secure-socket-extension-jsse-reference-guide.html): default truststore lookup, SSLContext, SunJSSE properties, TLS authentication.
- [Java SE 11 — SSLContext](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/net/ssl/SSLContext.html): creating custom TLS contexts.
- [Java SE 11 — SSLParameters](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/net/ssl/SSLParameters.html): `setEndpointIdentificationAlgorithm` and hostname verification.
- [Java SE 11 — TrustManagerFactory](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html): initializing trust managers.
- [Java SE 11 — KeyManagerFactory](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/net/ssl/KeyManagerFactory.html): server/client identity.
- [Java SE 11 — KeyStore](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/security/KeyStore.html): loading PKCS12, keystore entries.
- [JEP 229 — Create PKCS12 Keystores by Default](https://openjdk.org/jeps/229): default keystore type since Java 9.
- [Java SE 11 — Locale](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Locale.html): Locale.ROOT, forLanguageTag, default locale.
- [Java SE 11 — DateTimeFormatter](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/time/format/DateTimeFormatter.html): locale and zone in time formatting.
- [Java SE 11 — Charset](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/Charset.html), [StandardCharsets](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/StandardCharsets.html), [CharsetDecoder](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/CharsetDecoder.html): UTF-8, aliases, and decoding.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): change from Java 18, a key check when upgrading Java 11 to newer releases.
- [Java SE 11 — Files](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html): explicit charsets, temp files, file streams, and resource lifecycle.
- [Java SE 11 — ProcessBuilder](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/ProcessBuilder.html): subprocess isolation.
- [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html), [HttpRequest](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html), [HttpResponse](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html): timeouts, locale headers, streaming responses.
- [Java SE 11 — AutoCloseable](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/AutoCloseable.html): try-with-resources and cleanup.
- [Java SE 11 — HttpServer](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): public loopback HTTP fixture API for testing.

**Conclusion:** For accurate and reproducible Java 11 API verification, manage truststores/identities/hostname verification as a **security contract**, pass `Locale`/`ZoneId`/`Charset` explicitly as a **data contract**, and manage streams/sockets/processes/temp files as a **resource contract**. Create isolated `SSLContext` instances rather than changing JVM-wide trust; test rejected TLS connections too; use explicit UTF-8 and strict decoders; isolate global properties with processes when needed; enforce timeouts/try-with-resources/cleanup; and verify HTTP API status, headers, and bytes. These principles remain relevant on modern Java even as default charsets, security policies, and locale data evolve across JDKs.
