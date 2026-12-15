# Designing Regression Tests for Locale, TLS, Serialization, and Exception Handling

## 1. The Application Upgrade Problem: "It Runs" Does Not Prove Compatibility

When upgrading an application from JDK 17/21/23 to **Java 24**, or from Java 24 to **JDK 25 LTS, 26, 27**, seeing the right `java -version` and watching the application start only proves **startup compatibility**. More dangerous discrepancies usually occur in **outputs and interaction contracts**:

- A date formats differently, currency values change grouping/decimal separators, or a parser fails on strings produced by an older Java release.
- A previously working TLS connection fails its handshake because **certificate chain, truststore, signature algorithm, cipher suite, or protocol** no longer meets policy.
- Data written via `ObjectOutputStream` by an older version is no longer read accurately by `ObjectInputStream`, or malicious streams slip past deserialization filters.
- A business error still occurs, yet is caught/wrapped under a different **exception type, cause, suppressed exceptions, timeout, or async wrapper**, causing the API to return the wrong HTTP status or a job to silently drop failures.

This lesson belongs to the **Upgrading Applications to Java 24** chapter in module `JAVA_VERSION_JAVA24`. The explicit topic is **"Designing Regression Tests for Locale, TLS, Serialization, and Exception Handling"**. Examples focus on **Java SE APIs valid on JDK 24–27**, without achieving compatibility by enabling unsafe legacy options.

> **Principle:** Verify **user-facing and data contracts** on the target runtime, rather than blindly diffing raw log bytes, stack traces, CLDR formatting, or internal JVM ordering. Every difference must be classified as a **bug, an intentional accepted change, or unspecified behavior**.

### Learning Objectives

After this lesson, you will be able to:

1. Build a **regression matrix** across four domains: locale, TLS, Java serialization, and exception handling.
2. Select reproducible **baseline JDK**, target Java version, OS, timezone, truststore, locale, and test fixtures.
3. Use **CLDR/Javadoc** to explain date, number, and currency formatting shifts while keeping **machine-to-machine** formats locale-independent.
4. Test TLS **positive/negative handshakes**, hostname verification, certificates, trust anchors, TLS 1.2/1.3, and disabled algorithms.
5. Test **`serialVersionUID`**, fixtures created by older JDK/application builds, `ObjectInputFilter`, and corrupted-input handling.
6. Verify **exception class, cause chains, suppressed exceptions, async completion, and error mapping** without coupling to full message strings.
7. Build standalone Java test harnesses runnable on JDK 24+ **without preview features**, including controlled negative cases.
8. Distinguish points **specific to JDK 24** from guidance that remains valid through **JDK 27 (29/11/2026)**.

## 2. Scope of Changes Across JDKs and Comparison Criteria

Not every test in this lesson stems from a **brand-new JDK 24 change**. Some risks arise when upgrading from **much older** JDKs, some stem from updated security policies or CLDR data, and some represent long-standing application contracts.

| Domain | JDK 24 / relevant milestone | When running JDK 25–27 | What to check |
| --- | --- | --- | --- |
| **Locale/CLDR** | JDK 24 ships **CLDR 46**; legacy **JRE/COMPAT provider was removed in JDK 23**. | JDK 25 uses **CLDR 47**; JDK 26 **CLDR 48**; JDK 27 **CLDR 48.2**. | Formatting/parsing and display text can change across releases. |
| **Charset/timezone** | UTF-8 is the default charset since **JDK 18 (JEP 400)**; tzdb updates across JDK builds. | Do not assume OS, image, or JDK locale/timezone/tzdb match. | Specify `Charset`, `Locale`, and `ZoneId` explicitly on machine contracts. |
| **TLS/JSSE** | TLS 1.2/1.3 are current; JDK 24 adds configurable **TLS 1.3 NewSessionTicket count** and pattern-based cipher suite disablement. | Algorithms, PKIX policies, CAs, truststores, and TLS defaults may continue shifting. | Positive/negative handshakes, chains, SANs, mTLS, algorithm constraints, resumption. |
| **Java serialization** | `Serializable`, `ObjectInputStream`, and `ObjectInputFilter` remain; filtering per **JEP 290/JEP 415**. | These APIs remain, though Java serialization should not be chosen as a new format for untrusted inputs. | Backward/forward fixtures, UID, graph limits, allowlists, malformed inputs. |
| **Exceptions** | **Security Manager disabled** (JEP 486); JNI and `sun.misc.Unsafe` warn/deny per JEP 472/498. | Per-release runtime/config behaviors must be verified; business/IO/async errors still need contract tests. | Error type, cause, suppressed exceptions, cleanup, interrupts, HTTP status, retries. |

**Version sources:** [Oracle JDK 24 Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/index.html), [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html), [LocaleServiceProvider JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/spi/LocaleServiceProvider.html), [Oracle JDK 24 Security Updates](https://docs.oracle.com/en/java/javase/24/migrate/security-updates.html).

**Apply only current practices:** `-Djava.locale.providers=JRE,CLDR` or `COMPAT` **is not a valid solution for JDK 24–27**, because legacy locale data was removed in JDK 23. Downgrading TLS to TLS 1.0/1.1 or disabling hostname validation to get "green tests" is likewise unsafe.

## 3. Designing the Regression Suite: Layered Evidence, Not Just Unit Tests

A solid design covers **three main axes**:

1. **Environment:** JDK version/vendor/build, OS/architecture, container image, timezone, locale, security properties, truststores/certificates, and dependency versions.
2. **Contract:** user-facing formatting, machine data, TLS security, serialization schemas, business/API error semantics.
3. **Test levels:** unit, component, integration, and end-to-end, including **positive cases, negative cases, and historical fixtures**.

```mermaid
flowchart TD
    A["Baseline: old JDK + app/dependencies"] --> B["Capture fixtures and approved results"]
    B --> C["Freeze test inputs: locale/zone/cert/serialized bytes"]
    C --> D["Run the same tests on JDK 24"]
    D --> E["Run next on JDK 25 LTS / 27"]
    E --> F{"Results differ from baseline?"}
    F -->|"No"| G["Pass if security negatives still fail as expected"]
    F -->|"Yes"| H["Classify: regression vs. policy/CLDR update?"]
    H --> I["Fix code/contract/fixtures with review"]
    I --> J["Repeat matrix + performance + rollout"]
```

### 3.1. Organizing Test Suites

| Suite | Typical tests | Pass criteria |
| --- | --- | --- |
| `locale-unit` | Date/number/currency/case mapping/parsing/tz | Invariants preserved, fixed clock, explicit locale/zone. |
| `locale-snapshot` | Display text in `vi-VN`, `en-US`, `tr-TR`, and product locales | Golden reviewed against **CLDR/JDK**; never treat old snapshots as immutable truth. |
| `tls-handshake` | TLS 1.3 and 1.2, SAN, CA chain, truststore, mTLS if used | Accepts valid peers, rejects invalid or untrusted peers. |
| `tls-negative` | Wrong hostname, expired/revoked cert per policy, disabled cipher, wrong client cert | Handshake **fails for the right security reason**, with zero bypasses. |
| `serialization-compat` | Read old-version fixtures; write new and read from old (if required) | Graph/fields preserve semantics; UID and schema evolution honor contract. |
| `serialization-security` | Unknown classes, excessive depth/refs/bytes, corrupted streams | Rejected/throws; no dangerous objects instantiated. |
| `exception-contract` | Validation, parsing, IO, TLS, serialization, timeouts, async | Exception/cause/status/retry/cleanup accurate; no swallowing or resource leaks. |
| `end-to-end` | Complete request combining locale, TLS, stored payload, and downstream failure | HTTP response, audit, idempotency, and latency meet SLO. |

### 3.2. Reproducing Reliable Baselines

Record in the test report, **do not hardcode in application logic**:

```text
JDK: vendor + full version/build
OS/CPU: distro/architecture; container image digest
Default Locale / FORMAT Locale / DISPLAY Locale
java.locale.providers; file.encoding; user.timezone
java.time/tzdb version (captured from runtime when needed)
JSSE provider; enabled protocols; disabled algorithms
KeyStore/TrustStore sources, certificate fingerprints + expiry
App SHA/commit, dependencies, build tool; test fixture version
GC/startup flags; security configuration additions
```

`java.version` alone is insufficient: two JDKs can share a major version while differing in **patch updates, `cacerts`, crypto providers, or CLDR/tzdata patch sets**. Never log keystore/truststore passwords, private keys, or full TLS secrets.

### 3.3. Two Control Comparisons

- **Binary compatibility test:** take the **exact same application JAR** compiled for the baseline and run it on the baseline JDK and the new JDK. Isolate the environment; detect behavioral shifts without mixing in compiler/source edits.
- **Rebuild test:** recompile source with the target toolchain and `javac --release <minimum-supported-version>`, update approved dependencies, and run the full test suite. Detects removed/deprecated APIs and linkage changes.

A JAR compiled with `--release 24` **cannot run on JDK 21**; if cross-testing against a JDK 21 baseline, compile with **`--release 21`** and avoid Java 24-only APIs in the shared artifact.

## 4. Locale: Testing Human Display Without Breaking Machine Formats

### 4.1. Why CLDR Updates Cause Regressions

Since **JDK 9**, **CLDR** provides default locale data. Because CLDR updates between JDK releases, it can change:

- Thousands/decimal separators, regular spaces vs. non-breaking spaces.
- Month, weekday, date, time zone, and language/country display names.
- Currency symbols, standard decimal digits, currency code placement.
- Language-specific upper/lower casing, collation, locale extensions.
- Localized parsing patterns selected by `DateFormat`/`DateTimeFormatter` or `NumberFormat`.

**JDK 24 = CLDR 46, JDK 25 = 47, JDK 26 = 48, JDK 27 = 48.2**, per current `LocaleServiceProvider` Javadoc. Formatting shifts from CLDR updates **are not always JDK bugs**; they often reflect updated linguistic standards. Regression suites must separate **machine contracts** from **UI display snapshots**.

### 4.2. Required Locale Test Categories

| Data | Positive cases | Negative/boundary cases | Assertion |
| --- | --- | --- | --- |
| UI dates | Fixed `LocalDate` with `vi-VN`, `en-US` | Uncommon locales, month-ends/leap years | Formats to valid string; parses under same contract; reviewed snapshot. |
| API timestamps | `Instant`/`OffsetDateTime` ISO 8601 | DST gap/overlap, missing timezone | Explicit UTC/offset, data round-trip independent of OS default. |
| Numbers | `BigDecimal` with `NumberFormat` | Negative values, zero, large values, special separators | Round-trip within specified tolerance/precision. |
| Money | Currency codes `VND`, `USD`; `BigDecimal` amounts | Negatives, rounding modes, multi-decimal values | Storage = numeric/currency code; display may evolve with CLDR. |
| Text casing | `Locale.ROOT` for keys; `tr-TR` for Turkish letters | `i/İ/ı/I`, Unicode combining marks | Internal keys stable; UI casing locale-aware. |
| Sorting/search | `Collator` with explicit locale | Vietnamese diacritics, homographs, supplementary chars | Verify expected ordering per version; never assume raw UTF-16 order equals locale collation. |
| Default locale | `Locale.getDefault()`/`FORMAT`/`DISPLAY` | OS/containers with varying `LANG`, `LC_ALL` | Never rely on defaults in persistent/API payloads. |
| Charset | UTF-8 for files/network | Invalid byte sequences, differing charsets | Use `StandardCharsets.UTF_8`; enforce error handling policy. |

### 4.3. What Should Be Pinned vs. Allowed to Vary

**Stable golden values for machine communication:**

```text
2026-08-15T10:15:30Z
12345.67
USD
```

Persist timestamps as ISO 8601/epoch, monetary values as `BigDecimal` or integer minor units + ISO 4217 code, and declare UTF-8 explicitly. Never serialize business monetary values using `NumberFormat.getCurrencyInstance(Locale.getDefault())`.

**User-facing text** is allowed to evolve across CLDR releases. When snapshots differ, review with product/i18n teams instead of blindly overwriting goldens or trying to restore the removed `COMPAT` provider.

### 4.4. Do Not Confuse Locale with Time Zone

`Locale` governs presentation; `ZoneId` governs local wall-clock rules. Example:

```java
Instant instant = Instant.parse("2026-08-15T10:15:30Z");
ZonedDateTime local =
        instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
DateTimeFormatter formatter =
        DateTimeFormatter.ofLocalizedDateTime(FormatStyle.MEDIUM)
                .withLocale(Locale.forLanguageTag("vi-VN"));
String display = formatter.format(local);
```

This is an **integration snippet** requiring `java.time.*` and `java.time.format.*` imports. The **localized pattern** may evolve with CLDR, while the underlying UTC instant remains identical. Test DST in zones with shifts (e.g., `America/New_York`) and keep tzdb updated; **never infer time zone from locale**.

## 5. Self-Contained Example: `LocaleRegressionDemo.java`

This example uses **resilient assertions** for machine data and format/parse round-trips, while **printing** localized strings so learners can produce reviewed snapshots. It **does not hardcode numeric separators or month names** from an old CLDR version.

```java
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.List;
import java.util.Locale;

public final class LocaleRegressionDemo {
    private static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        Instant fixed = Instant.parse("2026-08-15T10:15:30Z");
        require("2026-08-15T10:15:30Z".equals(fixed.toString()),
                "Instant representation changed");

        BigDecimal amount = new BigDecimal("12345.67");
        require("12345.67".equals(amount.toPlainString()),
                "Machine decimal format changed");

        LocalDate date = LocalDate.of(2026, 8, 15);
        var locales = List.of(
                Locale.forLanguageTag("vi-VN"),
                Locale.US,
                Locale.forLanguageTag("tr-TR"));

        for (Locale locale : locales) {
            var dateFmt = DateTimeFormatter
                    .ofLocalizedDate(FormatStyle.MEDIUM)
                    .withLocale(locale);

            String dateText = dateFmt.format(date);
            LocalDate restored = LocalDate.parse(dateText, dateFmt);
            require(date.equals(restored), "Date round-trip: " + locale);

            NumberFormat numberFmt =
                    NumberFormat.getNumberInstance(locale);
            numberFmt.setMinimumFractionDigits(2);
            numberFmt.setMaximumFractionDigits(2);

            String numberText = numberFmt.format(amount);
            double parsed = numberFmt.parse(numberText).doubleValue();
            require(Math.abs(parsed - 12345.67) < 0.000001,
                    "Number round-trip: " + locale);

            String zoneText = DateTimeFormatter
                    .ofLocalizedDateTime(FormatStyle.MEDIUM)
                    .withLocale(locale)
                    .format(fixed.atZone(
                            ZoneId.of("Asia/Ho_Chi_Minh")));

            System.out.printf(
                    "%s | date=%s | number=%s | localTime=%s%n",
                    locale.toLanguageTag(),
                    dateText, numberText, zoneText);
        }

        // Locale.ROOT is for machine identifiers, not UI.
        require("id".equals("ID".toLowerCase(Locale.ROOT)),
                "Case normalization");
        // Turkish casing is a test case with clear linguistic semantics.
        require("\u0130".equals("i".toUpperCase(
                Locale.forLanguageTag("tr-TR"))),
                "Turkish upper case");

        System.out.println("Locale regression invariants: PASS");
    }
}
```

On **JDK 24–27**:

```bash
javac --release 24 LocaleRegressionDemo.java
java -Duser.language=vi -Duser.country=VN \
     -Duser.timezone=Asia/Ho_Chi_Minh \
     -Dfile.encoding=UTF-8 \
     LocaleRegressionDemo
```

You can also re-run with `-Duser.language=en -Duser.country=US`. Because the demo specifies explicit `Locale`/`ZoneId` for critical parts, **assertions** should still pass; localized output may vary across CLDR/JDK releases. Save output as **review evidence**, not an immutable API contract.

**Do not use `-Djava.locale.providers=COMPAT,CLDR` to fix discrepancies on JDK 24–27:** legacy `COMPAT/JRE` providers were removed in **JDK 23**. If a legacy format is strictly required, define it explicitly via **`DateTimeFormatter.ofPattern(..., locale)`**, document it clearly, and test parsing historical data.

## 6. TLS: Defining the Security Contract Before Measuring Handshakes

A TLS test case is not just `https://...` returning 200. It must also prove **the server's identity was verified**, compliant protocols/algorithms were negotiated, and connections do not silently skip certificate validation.

**JSSE** is the primary security API on Oracle/OpenJDK. Areas to test:

- **`SSLContext`**, `SSLSocket`/`SSLEngine`, and `HttpsURLConnection`/`java.net.http.HttpClient`.
- Truststore/`TrustManagerFactory`: which CAs/certificates the application trusts.
- Keystore/`KeyManagerFactory`: server identity and client certificates for mTLS.
- **`SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")`**: hostname/IP verification when using raw `SSLSocket`/`SSLEngine`.
- **`jdk.tls.disabledAlgorithms`**: protocols, cipher suites, and signatures/key exchanges disabled by policy.
- **`jdk.certpath.disabledAlgorithms`**: algorithms restricted during certificate path validation.
- TLS 1.3 session tickets/resumption, SNI, ALPN, timeouts, and client authentication if used.

**Do not treat TLS 1.0/1.1 as viable compatibility fallbacks:** modern JDKs disable them by policy. Target **TLS 1.3**, supporting TLS 1.2 where needed for policy-compliant peers. Never erase algorithm constraints or disable trust/hostname checks just to turn tests green.

### 6.1. TLS Test Matrix

| Test | Input / condition | Expected outcome |
| --- | --- | --- |
| TLS 1.3 handshake | Server/client support TLS 1.3, valid chain | Succeeds; negotiated protocol/cipher in allowlist. |
| TLS 1.2 compatibility | Peer supports only TLS 1.2, allowed cipher | Succeeds if product supports TLS 1.2. |
| Incompatible version | One side supports only a blocked/unsupported protocol | **Fails**, no uncontrolled downgrade. |
| SAN/hostname | Connect to `127.0.0.1` with matching IP SAN cert | Succeeds after hostname verification. |
| Wrong hostname | Cert valid only for `localhost`/different IP | **Handshake must fail** with endpoint identification enabled. |
| Unknown CA | Client truststore lacks CA/server cert | **Handshake must fail**; no trust-all fallback. |
| Expired/not-yet-valid cert | Cert invalid at fixed test time | Rejected per certificate validation policy. |
| Missing intermediate | Chain cannot be built | Rejected unless a valid trust path exists per policy. |
| Disabled signature/key | Cert/cipher uses policy-banned algorithm | Fails for the right security reason. |
| mTLS | Client has valid cert and server requires client auth | Succeeds with valid identity; missing/wrong cert rejected. |
| SNI/ALPN | Virtual-hosted server or HTTP/2 if actually used | Negotiated SNI/ALPN and valid cert/server name. |
| Resumption/tickets | Two connections under explicit session ticket policy | Do not assume every connection resumes; verify real metrics. |
| Network timeout | Server stalls handshake or drops connection | Bounded timeout, socket closed, retries follow policy. |

### 6.2. JDK 24 Specifics Worth Including in Regression

[Oracle JDK 24 Security Updates](https://docs.oracle.com/en/java/javase/24/migrate/security-updates.html) highlights:

1. **Configurable New Session Tickets Count for TLSv1.3**: check **`jdk.tls.server.newSessionTicket`** if the app depends on session resumption/handshake overhead.
2. **Mechanism to Disable TLS Cipher Suites by Pattern Matching**: inspect the runtime's actual cipher suite policy and disable patterns. Never hardcode an immutable default cipher list.
3. **Support for Including Security Properties Files**: security property files/layers may differ between old and new images; audit the effective runtime configuration.

From **JDK 25** onward, further TLS/security changes occur; therefore keep running the suite on JDK 25/27 instead of treating JDK 24 as the final reference.

### 6.3. Checking Security Properties Properly

`System.getProperty("jdk.tls.disabledAlgorithms")` is **not** the standard way to read a **security property**. For code diagnostics:

```java
import java.security.Security;

System.out.println("TLS disabled policy: "
        + Security.getProperty("jdk.tls.disabledAlgorithms"));
System.out.println("PKIX disabled policy: "
        + Security.getProperty("jdk.certpath.disabledAlgorithms"));
```

This is an **integration snippet**; in production, avoid writing sensitive configurations or unnecessary internal details to public logs. `SSLContext.getDefault().getSupportedSSLParameters()` returns potentially supported capabilities, **not whether a protocol is permitted or negotiated for a specific connection**.

## 7. Loopback TLS Integration Example Without Bypassing Verification

This demo creates a **self-signed certificate strictly for practice**, using a **test-only truststore** so the client trusts only that certificate. It uses no "accept all" `TrustManager` and keeps hostname verification enabled.

### 7.1. Generating a Certificate and Truststore **for Testing Only**

In a temporary lab folder, run the JDK's `keytool`; Linux/macOS Bash example (commands can be placed on single lines in PowerShell):

```bash
keytool -genkeypair \
  -alias localhost \
  -keyalg RSA -keysize 3072 -sigalg SHA256withRSA \
  -validity 7 -dname "CN=localhost" \
  -ext "SAN=DNS:localhost,IP:127.0.0.1" \
  -storetype PKCS12 -keystore server.p12 \
  -storepass changeit -keypass changeit -noprompt

keytool -exportcert -rfc \
  -alias localhost -keystore server.p12 \
  -storepass changeit -file localhost-test.crt

keytool -importcert -noprompt \
  -alias trusted-localhost -file localhost-test.crt \
  -storetype PKCS12 -keystore trust.p12 \
  -storepass changeit
```

**`changeit` is a public demo password** — never use it as a production secret. Test keystores/truststores should be generated in isolated directories and never committed with private keys to repositories; CI should generate fresh fixtures and clean them up. `-validity 7` expires after 7 days: suitable for short demos, whereas long-lived regression pipelines should **generate fixtures dynamically per run** or rotate fixtures under policy rather than keeping permanent certificates.

### 7.2. File `LocalTlsRegressionDemo.java`

```java
import java.io.InputStream;
import java.net.InetAddress;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLServerSocket;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.TrustManagerFactory;

public final class LocalTlsRegressionDemo {
    static KeyStore load(Path path, char[] password) throws Exception {
        KeyStore ks = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(path)) {
            ks.load(in, password);
        }
        return ks;
    }

    static SSLContext serverContext(Path path) throws Exception {
        char[] password = "changeit".toCharArray(); // TEST ONLY
        KeyManagerFactory factory = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        factory.init(load(path, password), password);
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(factory.getKeyManagers(), null,
                new SecureRandom());
        java.util.Arrays.fill(password, '\0');
        return context;
    }

    static SSLContext clientContext(Path path) throws Exception {
        char[] password = "changeit".toCharArray(); // TEST ONLY
        TrustManagerFactory factory = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        factory.init(load(path, password));
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, factory.getTrustManagers(),
                new SecureRandom());
        java.util.Arrays.fill(password, '\0');
        return context;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: java LocalTlsRegressionDemo "
                  + "server.p12 trust.p12");
        }

        SSLContext serverCtx = serverContext(Path.of(args[0]));
        SSLContext clientCtx = clientContext(Path.of(args[1]));
        var loopback = InetAddress.getByName("127.0.0.1");

        try (SSLServerSocket server = (SSLServerSocket)
                    serverCtx.getServerSocketFactory()
                             .createServerSocket(0, 10, loopback);
             ExecutorService executor =
                    Executors.newVirtualThreadPerTaskExecutor()) {
            server.setEnabledProtocols(new String[] {"TLSv1.3"});
            server.setSoTimeout(10000);

            Future<String> accepted = executor.submit(() -> {
                try (SSLSocket peer = (SSLSocket) server.accept()) {
                    peer.setSoTimeout(10000);
                    peer.setEnabledProtocols(new String[] {"TLSv1.3"});
                    peer.startHandshake();
                    return peer.getSession().getProtocol();
                }
            });

            try (SSLSocket client = (SSLSocket)
                    clientCtx.getSocketFactory().createSocket(
                            "127.0.0.1", server.getLocalPort())) {
                client.setSoTimeout(10000);
                client.setEnabledProtocols(new String[] {"TLSv1.3"});

                // Raw SSLSocket must explicitly enable endpoint identity check.
                SSLParameters params = client.getSSLParameters();
                params.setEndpointIdentificationAlgorithm("HTTPS");
                client.setSSLParameters(params);
                client.startHandshake();

                String version = client.getSession().getProtocol();
                String cipher = client.getSession().getCipherSuite();
                if (!"TLSv1.3".equals(version)) {
                    throw new AssertionError("Expected TLSv1.3");
                }
                System.out.println("Client negotiated: "
                        + version + " / " + cipher);
            }

            if (!"TLSv1.3".equals(accepted.get(
                    15, TimeUnit.SECONDS))) {
                throw new AssertionError("Server TLS version mismatch");
            }
            System.out.println("Authenticated loopback TLS: PASS");
        }
    }
}
```

Compile and run on **JDK 24–27**:

```bash
javac --release 24 LocalTlsRegressionDemo.java
java LocalTlsRegressionDemo server.p12 trust.p12
```

**Contract-level expected output**: prints the negotiated TLS version/cipher and **`Authenticated loopback TLS: PASS`**. Exact cipher depends on JDK/provider/policy; do not hardcode a single cipher unless **product protocol policy** explicitly mandates it. Because TLS 1.3 details and cert/key fixtures vary by environment, do not treat the entire handshake log as a golden test.

### 7.3. Essential Negative Tests

- Swap **client truststore** to one missing the server certificate: handshake must fail; never create an "accept all" trust manager to bypass it.
- Use a cert whose SAN excludes `127.0.0.1` while connecting to that IP: with endpoint identification enabled, **wrong identity must be rejected**.
- Use an expired cert (syntactically valid fixture yet outside validity period): verifier must reject per policy.
- If the product supports **mTLS**, enable `setNeedClientAuth(true)` on the server and run both **with and without a client certificate**.
- Test TLS 1.2 **only when actually supported by the product**; never strip disabled-algorithm policies to force a weak cipher to pass.
- Test **wrong trust anchor and wrong hostname** separately so one failure does not mask the other. In CI, reset test contexts between cases.

This example **focuses on the positive path**; negative cases require dedicated certificate/SSLContext fixture setups and are not all executed by this single file alone.

## 8. Diagnosing TLS Failures Without Guessing from Error Messages

### 8.1. Distinguishing Exception Families

| Symptom | Likely causes | What to verify |
| --- | --- | --- |
| `SSLHandshakeException` | Untrusted cert, wrong SAN, protocol/cipher mismatch, signature constraints. | Cause chain, `TrustManager`, cert chain, enabled/negotiated protocols. |
| `SSLProtocolException` | Protocol message/version/state violation. | Both client/server sides and TLS handshake transcript. |
| `SSLException` | Other TLS-level failures, close/record/engine states. | Transport, handshake phase, JSSE details. |
| `CertPathValidatorException`/`CertificateException` | Cert path/time/algorithm/revocation policy failure. | Trust anchors, PKIX policy, dates, chain, revocation. |
| `UnknownHostException`/`ConnectException` | DNS/TCP connectivity failure before handshake. | DNS, network path, firewall, port. |
| `SocketTimeoutException` | Connect/read/handshake missed timeout budget. | Time budget and remote behavior; do not mislabel as cert error. |

Note: **specific exception classes may be wrapped** by `HttpClient`, frameworks, or `ExecutionException`/`CompletionException`. Tests should verify **semantics** and observable root causes rather than locking onto exact SunJSSE wording.

### 8.2. JSSE Debugging Tools

In staging/test environments:

```bash
java -Djavax.net.debug=ssl:handshake \
     LocalTlsRegressionDemo server.p12 trust.p12
```

When certificate chain policy details are needed:

```bash
java -Djavax.net.debug=ssl,handshake,trustmanager \
     -Djava.security.debug=certpath \
     LocalTlsRegressionDemo server.p12 trust.p12
```

**Caution:** JSSE debug logs can expose certificate details, server identities, handshakes, key management, and infrastructure; never enable `all`/`plaintext` in production with unbounded retention. Debug output formatting **is not guaranteed stable by JSSE across releases**.

Inspect the **runtime image's** actual `java.security`, `cacerts`/custom truststores, OS CA policies, and TLS termination proxies. A connection succeeding on a laptop yet failing in a container often stems from **different truststores, timezone/cert validity, or DNS**, not necessarily a "Java 24 TLS bug".

## 9. Java Serialization: Testing Old Data, Schema Evolution, and Safety

**Java Object Serialization** (`Serializable`, `ObjectOutputStream`, `ObjectInputStream`) remains in Java 24–27. However, it is not recommended as a format for transmitting **untrusted** payloads over APIs/public networks. The main upgrade impact involves **compatibility with previously persisted data** or RMI/cache/session paths still relying on serialization.

### 9.1. What Must Be Tested

| Aspect | Regression case | Required assertion |
| --- | --- | --- |
| **`serialVersionUID`** | Class changed or UID undeclared | Reads compatible legacy fixtures; UID mismatch throws `InvalidClassException`. |
| **Field evolution** | Added/removed fields, renamed/retyped fields, primitive defaults | Old data retains accurate semantics without silently losing mandatory data. |
| **Custom `readObject`/`writeObject`** | Logic modified between versions | Still reads and validates invariants without dangerous side effects. |
| **`Externalizable`** | Custom `readExternal`/`writeExternal` wire format | Versioned format with proper backward readers. |
| **Collections/object graphs** | Lists/Maps/nested objects, shared references/cycles | Structure, reference identity, and bounds honor contract. |
| **Serializable records** | Class converted from POJO to record or vice versa | Verify record serialization, canonical constructor, and UID semantics separately; never assume automatic compatibility. |
| **Missing classes** | Fixture references a relocated or removed class | Fails with `ClassNotFoundException` or invokes designed migration path. |
| **Corrupted/truncated bytes** | Truncated files/network streams | `EOFException`, `StreamCorruptedException`, or appropriate read failure; never returns a half-valid object. |
| **Deserialization filter** | Disallowed class, excessive depth/refs/size | Rejected with exception; no gadget/out-of-scope object graph instantiation. |
| **Cross-version fixtures** | Baseline app writes, target reads; target writes, baseline reads when required | Values/behavior accurate; test **semantic equality**, not just raw byte equality. |

**Do not check only `serialVersionUID`.** Matching UIDs do not guarantee compatibility across changes in `readObject`, field types, superclasses, or nullable assumptions.

### 9.2. Fixtures to Preserve

If the application existed on Java 17/21:

1. `order-v1.ser` generated by **the old app release on the baseline JDK**, carrying full schema metadata.
2. `order-v1-nullable.ser` to verify newly optional fields.
3. `order-v1-nested.ser` for collections and shared object references.
4. `order-v1-malformed.ser` or intentionally truncated bytes.
5. `order-unsupported-class.ser` to verify deny policy enforcement.
6. Cyclic/deep object graphs (kept small in tests to avoid DoS).

These are **suggested fixture names for test projects**. Golden fixtures must be version-controlled under test-data governance, **containing no PII, secrets, or unisolated malicious deserialization gadgets**. A `.ser` fixture is binary data tested on the target runtime, not text to compare byte-for-byte unconditionally.

## 10. Deserialization Filters: Never Let Untrusted Data Through

Since **JEP 290** and **JEP 415**, `ObjectInputFilter` provides:

- **JVM-wide filter** via `jdk.serialFilter` at startup or as a Java security property.
- **Stream-specific filter** via `ObjectInputStream.setObjectInputFilter`.
- **Filter factory** `jdk.serialFilterFactory` to compose filters per stream/context.

A filter can constrain **class types, maximum array size, graph depth, object references, and stream bytes**. However, **Java does not enable a safe filter for every application automatically**: per Oracle docs, serialization filtering must be configured explicitly; otherwise untrusted deserialization risks remain.

### 10.1. Why `UNDECIDED` Can Be Dangerous

`ObjectInputFilter.Status` includes:

- `ALLOWED`: application explicitly permits the class/limits.
- `REJECTED`: denied.
- `UNDECIDED`: filter has not decided; unless handled by a strict policy, **does not automatically mean rejected**.

For an **allowlist**, write a filter returning `REJECTED` for non-listed classes or combine with `ObjectInputFilter.rejectUndecidedClass(...)` where appropriate. Enforce byte limits **before even creating `ObjectInputStream`** on untrusted large inputs to avoid unnecessary allocation/buffering.

**Important:** A stream-level filter can override or combine with the JVM-wide filter depending on the **filter factory**. When a global policy exists, do not accidentally replace it with a weaker stream filter without review. Read [Oracle Serialization Filters](https://docs.oracle.com/en/java/javase/24/core/java-serialization-filters.html) and [ObjectInputFilter.Config JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/ObjectInputFilter.Config.html).

### 10.2. Illustrative CLI Filter Example

```bash
java '-Djdk.serialFilter=maxdepth=10;maxrefs=100;maxbytes=65536;maxarray=1024;com.example.model.*;!*' \
     -jar app.jar
```

In Bash, **semicolons must be quoted** so the shell does not split commands. This is an **illustrative pattern**; select actual packages/classes and review framework dependencies and filter factory policies. Never leave `*` at the end if aiming for deny-by-default without other validation.

### 10.3. Standalone Java Example: `SerializationRegressionDemo.java`

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InvalidClassException;
import java.io.InvalidObjectException;
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import java.io.Serial;
import java.io.Serializable;
import java.util.Arrays;

public final class SerializationRegressionDemo {
    private static final class Order implements Serializable {
        @Serial
        private static final long serialVersionUID = 7L;

        private final String id;
        private final int cents;

        Order(String id, int cents) {
            this.id = id;
            this.cents = cents;
        }

        // Invariants must be re-validated upon deserialization.
        @Serial
        private void readObject(ObjectInputStream in)
                throws java.io.IOException, ClassNotFoundException {
            in.defaultReadObject();
            if (id == null || id.isBlank() || cents < 0) {
                throw new InvalidObjectException("Invalid order state");
            }
        }

        String summary() {
            return id + ":" + cents;
        }
    }

    private static byte[] write(Serializable value) throws Exception {
        var data = new ByteArrayOutputStream();
        try (var out = new ObjectOutputStream(data)) {
            out.writeObject(value);
        }
        return data.toByteArray();
    }

    private static Object read(byte[] data, boolean allowOrder)
            throws Exception {
        if (data.length > 65536) {
            throw new IllegalArgumentException("Too many bytes");
        }

        ObjectInputFilter filter = info -> {
            if (info.depth() > 10 || info.references() > 100
                    || info.streamBytes() > 65536
                    || info.arrayLength() > 1024) {
                return ObjectInputFilter.Status.REJECTED;
            }
            Class<?> type = info.serialClass();
            if (type == null) return ObjectInputFilter.Status.UNDECIDED;

            if (allowOrder && (type == Order.class
                    || type == String.class)) {
                return ObjectInputFilter.Status.ALLOWED;
            }
            return ObjectInputFilter.Status.REJECTED;
        };

        try (var in = new ObjectInputStream(
                new ByteArrayInputStream(data))) {
            in.setObjectInputFilter(filter);
            return in.readObject();
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] fixture = write(new Order("INV-2026-01", 12345));
        try {
            Object restored = read(fixture, true);
            if (!(restored instanceof Order order)
                    || !"INV-2026-01:12345".equals(
                            order.summary())) {
                throw new AssertionError("Serialized semantics changed");
            }
            System.out.println("Allowed graph: PASS");

            try {
                read(fixture, false);
                throw new AssertionError("Missing class rejection");
            } catch (InvalidClassException expected) {
                System.out.println("Blocked class: PASS");
            }

            byte[] truncated = Arrays.copyOf(
                    fixture, fixture.length / 2);
            try {
                read(truncated, true);
                throw new AssertionError("Truncated input accepted");
            } catch (java.io.IOException expected) {
                System.out.println("Truncated stream: REJECTED");
            }
        } finally {
            Arrays.fill(fixture, (byte) 0);
        }
    }
}
```

Run:

```bash
javac --release 24 SerializationRegressionDemo.java
java SerializationRegressionDemo
```

Expected contract output:

```text
Allowed graph: PASS
Blocked class: PASS
Truncated stream: REJECTED
```

**Technical notes:**

- The example uses only **one internal `Order` class** and in-process generated bytes; **it accepts no untrusted network payloads**.
- `serialVersionUID=7L` is an **illustrative** constant, not a shared value for other classes. In real projects, preserve the exact published UID of legacy schemas.
- `ObjectInputFilter` is set **before `readObject()`**; classes outside the allowlist are rejected.
- Truncated input catches `IOException` because byte-stream errors can throw different subclasses; do not assert full message text.
- The sample filter does not substitute for full threat modeling or production allowlists and should not be copied blindly onto complex graphs.
- `readObject`/custom callbacks can execute application code. **Never deserialize untrusted input simply because the class name looks familiar**; prefer data-only/versioned schemas and input validation for new protocols.
- Zeroing `fixture` is demo hygiene, **carries no cryptographic guarantee**, and does not guarantee all graph copies were cleared.

## 11. Exception Regression: Preserve Error Contracts, Not Just Happy Paths

A migration can silently change failure behavior: timeouts get wrapped in `CompletionException`, validation flips from checked to unchecked exceptions, resources stay unclosed when both body and cleanup throw, or an API returns HTTP 500 instead of 400/422/503.

### 11.1. Exception Semantics Matrix

| Category | Negative input | What to assert |
| --- | --- | --- |
| Locale/date | Invalid date `2026-02-30` with strict parser | `DateTimeParseException` or matching domain validation. |
| Number | Grouping/decimal characters violating contract | Parse rejected, no silent truncation/partial parse. |
| TLS trust/hostname | Wrong SAN/untrusted certificate | `SSLHandshakeException` or wrapper with PKIX cause; **no bypass**. |
| Network timeout | No data arrives within deadline | `SocketTimeoutException`/`HttpTimeoutException` per API; retry honors policy. |
| Serialization UID | Serialized graph with UID mismatch | `InvalidClassException`, never instantiates a partial object. |
| Serialization class filter | Disallowed class | `InvalidClassException`/matching deserialization failure, safely logged. |
| Corrupted stream bytes | Truncated/malformed bytes | `EOFException`, `StreamCorruptedException`, or matching `IOException`. |
| I/O cleanup | Both body and resource `close` fail | **Primary** exception preserved; cleanup failure recorded in `getSuppressed()`. |
| Async futures | Task fails inside `CompletableFuture`/`Future` | `CompletionException`/`ExecutionException` with right cause, not swallowed. |
| Interruption | Task interrupted while waiting | Interrupt status preserved/propagated, resources cleaned, no accidental retry. |
| Security Manager | Calling `System.setSecurityManager` in JDK 24 | Per JEP 486: **`UnsupportedOperationException`**, API no longer sandboxes. |
| JNI/FFM denied | `--illegal-native-access=deny` on ungranted restricted op | **`IllegalCallerException`**; specialized test when app uses native code. |
| Unsafe memory denied | `--sun-misc-unsafe-memory-access=deny` | **`UnsupportedOperationException`** on restricted memory-access methods, distinct from JNI. |

**Do not equate exceptions merely because their messages look similar.** In business APIs, define an **error taxonomy** such as `VALIDATION_ERROR`, `TLS_TRUST_FAILURE`, `SERIALIZATION_INCOMPATIBLE`, `DEPENDENCY_TIMEOUT`; map them to clear HTTP/gRPC responses without leaking raw stack traces to clients.

### 11.2. Fragile Assertions to Avoid

**Avoid asserting:**

- Full `Throwable.getMessage()` text from JDK/provider errors.
- Exact line numbers in `stackTrace[0]` or stack frame counts.
- Internal implementation package names like `sun.security.provider...`.
- Exact retry counts altered by a new library unless required by contract.
- Exact wording of TLS alerts/PKIX chains rather than trust outcome.
- Exact wall-clock timings under CPU/GC load.

**Prefer asserting:** contract-level error class, *root cause* where appropriate, error codes/mappings, bounded timeout budgets, resource cleanup, and **no half-committed data state**.

## 12. Standalone Example: `ExceptionContractDemo.java`

This demo uses standard Java APIs and does not invoke Security Manager or JNI/Unsafe. It verifies strict date parsing, async exception causes, and suppressed exceptions when cleanup fails.

```java
import java.io.IOException;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public final class ExceptionContractDemo {
    private static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        DateTimeFormatter parser =
                DateTimeFormatter.ofPattern("uuuu-MM-dd")
                        .withResolverStyle(ResolverStyle.STRICT);
        try {
            LocalDate.parse("2026-02-30", parser);
            throw new AssertionError("Invalid calendar date accepted");
        } catch (DateTimeParseException expected) {
            System.out.println("Strict date error: PASS");
        }

        var async = CompletableFuture.<Integer>failedFuture(
                new IllegalArgumentException("validation"));
        try {
            async.join();
            throw new AssertionError("Expected async failure");
        } catch (CompletionException expected) {
            require(expected.getCause()
                    instanceof IllegalArgumentException,
                    "Wrong async root cause");
            System.out.println("Async cause: PASS");
        }

        AutoCloseable resource = () -> {
            throw new IOException("cleanup");
        };
        try (resource) {
            throw new IllegalStateException("primary");
        } catch (IllegalStateException expected) {
            require(expected.getSuppressed().length == 1,
                    "Missing suppressed cleanup exception");
            require(expected.getSuppressed()[0]
                    instanceof IOException, "Wrong suppressed cause");
            System.out.println("Suppressed cleanup: PASS");
        } catch (Exception unexpected) {
            throw new AssertionError(
                    "Wrong exception contract", unexpected);
        }
    }
}
```

Run on **JDK 24–27**, no preview required:

```bash
javac --release 24 ExceptionContractDemo.java
java ExceptionContractDemo
```

Expected output:

```text
Strict date error: PASS
Async cause: PASS
Suppressed cleanup: PASS
```

**Why test suppressed exceptions?** `try-with-resources` preserves the primary exception from the body and attaches `close()` failures in `Throwable.getSuppressed()`. If migrated to manual cleanup that throws the cleanup error and overwrites the body error, telemetry and retry logic can react to the **wrong root cause**.

**Why test causes?** `CompletableFuture.join()` wraps failures in `CompletionException`, whereas `Future.get()` throws `ExecutionException`; wrappers must be unwrapped accurately before mapping to API errors. Never catch `Throwable` and return success, and never auto-retry non-idempotent tasks.

## 13. Combined Test Suite Covering All Four Domains in One Business Flow

Consider an invoicing application:

1. Receives an **HTTPS** request.
2. Parses user-supplied dates and amounts in `vi-VN`, yet **writes canonical machine formats to the DB**.
3. Reads legacy state from a Java serialized cache/file.
4. Sends commands downstream over TLS.
5. Returns a response or error code after exception mapping.

A workflow regression test must validate **every boundary**, rather than testing them solely in isolated unit tests and assuming end-to-end safety.

```mermaid
flowchart LR
    A["Client input + Locale"] --> B["Validate / parse"]
    B --> C["Canonical domain model"]
    C --> D["Read historical cache fixture"]
    D --> E["TLS call / authenticated peer"]
    E --> F["Business commit"]
    B --> G["Validation exception mapping"]
    D --> H["Serialization exception mapping"]
    E --> I["TLS/network exception mapping"]
    G --> J["Stable API error contract"]
    H --> J
    I --> J
    F --> K["Canonical response + localized presentation"]
```

### 13.1. Mandatory Combined Cases

| ID | Condition | Expected outcome |
| --- | --- | --- |
| **E2E-01** | Valid `vi-VN` input, valid historical fixture, trusted TLS | Succeeds, canonical amount/date, no corrupted data. |
| **E2E-02** | Same input under `en-US` default runtime | Domain model matches E2E-01 because locale is explicit. |
| **E2E-03** | Non-existent calendar date input | 4xx domain validation; no downstream TLS call or DB write. |
| **E2E-04** | Amount input with invalid grouping symbols | Clear validation error; no partial parse into another number. |
| **E2E-05** | Valid historical serialized fixture | Reads and normalizes to current schema. |
| **E2E-06** | Fixture with wrong UID/disallowed class | Fails closed; never passes corrupt object forward. |
| **E2E-07** | Trusted TLS cert and matching hostname | Succeeds; negotiated protocol/cipher meets policy. |
| **E2E-08** | Wrong TLS CA or SAN | Authentication fails; no HTTP or trust-all fallback. |
| **E2E-09** | Downstream timeout | Returns 503/504 or domain code per policy; bounded timeout/retry without duplicate transactions. |
| **E2E-10** | Cleanup failure after primary error | Preserves primary cause; proper resource release and auditing. |
| **E2E-11** | Same fixtures across JDK 24, 25, 27 | Identical canonical outputs; localized snapshots reviewed per CLDR. |
| **E2E-12** | Rebuild with new JDK and new libraries | Zero removed APIs; green tests; security negatives still fail properly. |

**Do not make "TLS handshake succeeded" the sole success criterion for a transaction:** authorization, idempotency, canonical data, and domain exception handling are equally essential.

## 14. CI/CD Implementation: Reproducible and Fail-Fast Matrix

### 14.1. Axes to Cover

| Axis | Sample |
| --- | --- |
| Java runtime | Baseline **JDK 21 LTS**, target **JDK 24**, long-term supported **JDK 25 LTS**, current **JDK 27**. |
| OS | Production Linux OS/architecture, plus Windows/macOS if supported by product. |
| Locale | `vi-VN`, `en-US`, `tr-TR`, and a production locale. |
| Timezone | `UTC` and `Asia/Ho_Chi_Minh`; plus a DST zone like `America/New_York`. |
| TLS | 1.3, 1.2 if supported, trusted/untrusted, SAN pass/fail, client cert where needed. |
| Serialization | Fixture v1 → reader v2, reader v1 ← writer v2 if required by contract, malformed/blocked inputs. |
| Exception | Validation, TLS, IO, deserialization, async, cleanup, timeouts. |
| Dependencies | Old app JAR, recompiled new JAR, actual libraries/crypto providers, and Docker images. |

**No need for a full combinatorial explosion**: apply *pairwise coverage* for standard environments and full coverage on high-risk combinations (e.g., **JDK 27 + production OS + production truststore + mTLS**).

### 14.2. Minimal Execution Example

Once the lesson's Java files are created in a **practice directory**:

```bash
# Compile with JDK 24+.
javac --release 24 \
  LocaleRegressionDemo.java \
  LocalTlsRegressionDemo.java \
  SerializationRegressionDemo.java \
  ExceptionContractDemo.java

# Unit/component group, no server required.
java LocaleRegressionDemo
java SerializationRegressionDemo
java ExceptionContractDemo

# TLS group runs after keytool generates fixtures.
java LocalTlsRegressionDemo server.p12 trust.p12
```

To compare **unchanged binaries** from JDK 21 across JDK 24/25/27, rebuild the demos with **`--release 21`** when source uses no 24-only APIs, then execute the **same `.class` files** on each JDK (in real pipelines, track artifact SHA256/digests):

```bash
# Example on a machine with JDK 24+ javac targeting Java 21 APIs.
javac --release 21 LocaleRegressionDemo.java \
  LocalTlsRegressionDemo.java \
  SerializationRegressionDemo.java \
  ExceptionContractDemo.java

# Then invoke each JVM version by full CI-provided path:
# /path/to/jdk21/bin/java LocaleRegressionDemo
# /path/to/jdk24/bin/java LocaleRegressionDemo
# /path/to/jdk25/bin/java LocaleRegressionDemo
# /path/to/jdk27/bin/java LocaleRegressionDemo
```

Do not change only `JAVA_HOME` while letting `java`/`javac` on `PATH` point elsewhere. Record `java -version` and `javac -version` in CI logs. On Windows, use matching executable paths and adapt shell commands for PowerShell/CMD.

### 14.3. Fail-Fast and Reporting

Define **four separate result categories**:

- **FAIL_SECURITY**: invalid cert accepted, filter allows banned class, TLS downgraded, or hostname verification disabled.
- **FAIL_COMPATIBILITY**: persisted fixture unreadable, expected exception mapping broken, or machine-format output changed.
- **REVIEW_I18N**: CLDR localized text/snapshot changed while domain invariants pass; needs product/i18n review rather than blind golden updates.
- **ENVIRONMENT_ERROR**: missing test truststore, CI DNS/port glitch, JDK mismatch, expired test keystore; never conflate with product bugs.

The pipeline's purpose is **protecting contracts**, not forcing every JDK to emit identical internal output.

## 15. Diagnosing and Fixing Failing Tests

### 15.1. Quick Error Triage Table

| Symptom | First suspect | Investigation step |
| --- | --- | --- |
| Date displays differently in JDK 24 | **CLDR version / Locale / timezone** | Print explicit `Locale`/`ZoneId`, check JDK 24 CLDR 46, compare against product-approved snapshot. |
| Parser fails to read DB date | Localized string persisted as storage format | Migrate to ISO/explicit pattern; test reading historical data. |
| Currency decimal separator shifted | `NumberFormat` + differing default locale | Use `BigDecimal`, parse with explicit locale, check full string consumption. |
| TLS `PKIX path building failed` | Truststore missing CA/intermediate, expired cert, changed policy | Inspect chain/fingerprint/expiry/`cacerts` and hostname. |
| TLS `no appropriate protocol` | Only old TLS supported or algorithm constraints | Check enabled/disabled protocols; upgrade server rather than weakening policy. |
| TLS handshake succeeds against spoofed endpoint | Hostname verification disabled | Enable endpoint identification and negative SAN tests. |
| Java serialization `InvalidClassException` | UID/schema mismatch or filter rejection | Read cause/message, inspect fixture schema/filter; do not disable filter globally. |
| Java serialization `ClassNotFoundException` | Class package/module changed, missing dependency | Check classpath/module path and migration reader. |
| `StreamCorruptedException` | Wrong format or tampered/truncated input | Verify source/size; never ignore errors or return half-valid objects. |
| `CompletionException` instead of business error | Async wrapper | Inspect `getCause` and error mapping; avoid double-wrapping. |
| `UnsupportedOperationException` enabling Security Manager | JDK 24 JEP 486 | Remove Security Manager dependency; use OS/container policies. |
| `IllegalCallerException` on JNI/FFM | Native access not granted under `deny` | Audit module, selectively apply `--enable-native-access`. |
| `UnsupportedOperationException` on Unsafe under `deny` | JEP 498 | Replace memory access with `VarHandle`/FFM. |
| Passes locally, fails in container | Different JDK/OS/tzdb/locale/cacerts/CPU | Capture environment manifest and reproduce inside target image. |

### 15.2. Shortcuts That Abuse "Green Tests"

- **Do not** install a trust-all `TrustManager` or disable endpoint identification on TLS failures.
- **Do not** enable TLS 1.0/1.1 or strip algorithms from disabled lists merely to talk to weak servers.
- **Do not** fix machine data with `NumberFormat(Locale.getDefault())` or parse unversioned CLDR-dependent date patterns.
- **Do not** delete `serialVersionUID` or disable `ObjectInputFilter` to force deserialization at any cost.
- **Do not** `catch (Exception ignored)` or merely log and return success.
- **Do not** run negative tests with PII, private keys, or live malicious payloads from the internet.
- **Do not** use `-Djava.locale.providers=COMPAT` on JDK 24–27 as a current workaround: the legacy provider is gone.
- **Do not** treat `--enable-preview`/`--illegal-native-access=allow`/`--sun-misc-unsafe-memory-access=allow` as generic "fixes" for locale/TLS/serialization failures.

## 16. Practice Exercises and Release Checklist

### 16.1. Exercises

1. Run `LocaleRegressionDemo` on JDK 24 and JDK 27. Identify **two types of assertions**: those that must hold semantically and text snapshots requiring CLDR review.
2. Switch default locale from `vi-VN` to `en-US` via JVM properties; prove machine-format inputs/outputs remain stable.
3. Compare currency formatting in `vi-VN` vs. `en-US`, and explain why `NumberFormat` output must not be stored directly in a database.
4. Test `DateTimeFormatter` in `America/New_York` across DST transitions; persist timestamps using `Instant` and explain overlap windows.
5. Generate `server.p12` and `trust.p12` per instructions and run `LocalTlsRegressionDemo`. Record protocol/cipher **without logging private keys**.
6. Create a truststore missing the server certificate; verify the connection **is rejected** instead of "auto-trusting" the cert.
7. Create a cert whose SAN mismatches `127.0.0.1`; explain why `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` is a security requirement.
8. Use `-Djavax.net.debug=ssl:handshake` to diagnose a handshake failure; explain why tests must not assert the entire debug log.
9. Test `SerializationRegressionDemo` with filters allowing vs. rejecting `Order`; verify the resulting `InvalidClassException`.
10. Create a fixture from `Order` v1, change a field and UID in v2; explain the difference between a **compatible schema** and `InvalidClassException`.
11. Trigger excessive depth/refs/bytes in filter tests using small safe inputs; why is `UNDECIDED` not always equivalent to "rejected"?
12. Run `ExceptionContractDemo`; modify cleanup to throw a different exception and observe `getSuppressed()`.
13. Compare `CompletableFuture.join()` and `Future.get()` on task failure; record wrapper class and root cause.
14. Design mapping of `TLS_TRUST_FAILURE`/`DEPENDENCY_TIMEOUT`/`SERIALIZATION_INCOMPATIBLE` to API statuses without leaking stack/cert details to clients.
15. Build a baseline matrix JDK 21 → JDK 24 → JDK 25 LTS → JDK 27 incorporating OS/container truststores, CLDR, fixtures, and deliberate-change approval.
16. Explain why a `Locale.getDefault()` snapshot or exact TLS error string should not be treated as a universal **golden** across all JDKs/vendors.

### 16.2. Pre-Release Checklist

- [ ] Recorded baseline **JDK/vendor/build**, OS, container image, and dependency graph.
- [ ] Have both an **unchanged-binary test** and a **rebuild test** targeting `--release`.
- [ ] Tested `vi-VN`/`en-US`/product-specific locales with fixed clocks/zones/charsets.
- [ ] Separated **localized display snapshots** from machine persistence/API formats.
- [ ] Aware of **CLDR 46 in JDK 24**, CLDR 47 in JDK 25, CLDR 48.2 in JDK 27; removed obsolete `COMPAT` provider settings.
- [ ] Date/money/network payloads use versioned schemas/formats and explicit `UTF-8`.
- [ ] TLS has **positive and negative tests** covering cert chains, SANs, hostnames, truststores, and protocols/ciphers.
- [ ] Zero trust-all TLS or disabled hostname validation in production code.
- [ ] TLS debug/PKIX diagnostics have strict access controls and retention deletion.
- [ ] Historical Java serialized fixtures **created by older releases** tested against new readers, covering UID/schema evolution.
- [ ] `ObjectInputFilter`/factory matches real data, rejecting unknown classes and enforcing resource limits.
- [ ] Negative tests cover truncated bytes, mismatched UIDs, untrusted TLS, and invalid locale inputs.
- [ ] Verified **exception class/cause/suppressed/async wrapper/interrupt** contracts without coupling to exact JDK messages.
- [ ] Never turn business exceptions into successes or auto-retry non-idempotent operations.
- [ ] CI gates distinguish **FAIL_SECURITY**, **FAIL_COMPATIBILITY**, **REVIEW_I18N**, and **ENVIRONMENT_ERROR**.
- [ ] Canary, rollback, logs/metrics, and re-verification on **JDK 25 LTS/JDK 27** planned if upgrading further.
- [ ] No legacy flags/workarounds used as primary fixes; every intentional difference reviewed.

## 17. Official Sources and Conclusion

### 17.1. Migration and Locale

- [Oracle JDK 24 Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/index.html), [Preparing for Migration](https://docs.oracle.com/en/java/javase/24/migrate/preparing-migration.html): running the app before recompiling, comparing dependencies, and checking date/currency formatting changes.
- [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html), [Migrating from JDK 8 to Later JDK Releases](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): current status of CLDR and legacy providers.
- [Oracle JDK 24 `LocaleServiceProvider`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/spi/LocaleServiceProvider.html), [JDK 27 `LocaleServiceProvider`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/spi/LocaleServiceProvider.html): JDK/CLDR mapping (24 = 46, 25 = 47, 26 = 48, 27 = 48.2).
- [Oracle JDK 27 Internationalization Overview](https://docs.oracle.com/en/java/javase/27/intl/internationalization-overview.html): `CLDR`, `HOST`, `SPI` providers and lookup order.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset since JDK 18; explicit encoding still required on data interfaces.

### 17.2. TLS and Security

- [Oracle JDK 24 Security Updates](https://docs.oracle.com/en/java/javase/24/migrate/security-updates.html): TLS 1.3 session tickets, pattern-based cipher suite disabling, and security property file includes.
- [Oracle JDK 24 JSSE Reference Guide](https://docs.oracle.com/en/java/javase/24/security/java-secure-socket-extension-jsse-reference-guide.html), [JDK 27 JSSE Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html): `SSLContext`, identity verification, truststores, and debug flags.
- [Oracle JDK 24 TLS Protocol Overview](https://docs.oracle.com/en/java/javase/24/security/transport-layer-security-tls-protocol-overview.html): TLS 1.2/1.3 differences, half-close, cipher suites, session resumption.
- [Oracle JDK 27 Security Properties](https://docs.oracle.com/en/java/javase/27/security/security-properties-file.html): `jdk.tls.disabledAlgorithms` and `jdk.certpath.disabledAlgorithms`.

### 17.3. Serialization and Exception Handling

- [Oracle JDK 24 Java Serialization Filters](https://docs.oracle.com/en/java/javase/24/core/java-serialization-filters.html): graph limits, `jdk.serialFilter`, stream filters, filter factories.
- [Oracle JDK 24 `ObjectInputFilter`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/ObjectInputFilter.html), [JDK 27 `ObjectInputFilter.Config`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/ObjectInputFilter.Config.html): `UNDECIDED`, `REJECTED`, composition, and initialization.
- [OpenJDK JEP 290 — Filter Incoming Serialization Data](https://openjdk.org/jeps/290), [JEP 415 — Context-Specific Deserialization Filters](https://openjdk.org/jeps/415): input stream filtering policies.
- [Oracle JDK 27 `ObjectInputStream`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/ObjectInputStream.html), [`Serializable`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/Serializable.html): serial form, class evolution, and exception behavior.
- [Oracle JDK 27 `Throwable`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Throwable.html): `getCause()` and `getSuppressed()`.
- [Oracle JDK 27 `CompletableFuture`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletableFuture.html): `join()`/`CompletionException`.
- [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486), [JEP 472 — Prepare to Restrict JNI](https://openjdk.org/jeps/472), [JEP 498 — Warn upon Use of sun.misc.Unsafe Memory Access](https://openjdk.org/jeps/498): runtime changes and exceptions/warnings to validate across JDK 24+.

### 17.4. Conclusion

**Remember:** A Java 24 migration regression suite must verify **four independent contracts**: **locale** continues producing and parsing data accurately with explicit `Locale`/`ZoneId`/`UTF-8` (even though **CLDR localized display text may change**); **TLS** accepts only peers verified under **current protocol/certificate/hostname/algorithm policies**; **Java serialization** reads historical data with preserved semantics while **rejecting untrusted graphs/classes** via filters and resource bounds; and **exception handling** preserves error types, causes, suppressed exceptions, and error mappings. **Never weaken security or hide failures to make tests pass.** Run the **same inputs/fixtures** across baseline, **JDK 24**, **JDK 25 LTS**, and **JDK 27**, separate "same binary" from "rebuild", review discrepancies carefully, and deploy only when both security-negative and domain-invariant tests pass.
