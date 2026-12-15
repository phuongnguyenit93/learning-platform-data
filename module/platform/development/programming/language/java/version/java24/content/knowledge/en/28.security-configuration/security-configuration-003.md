# Disabling TLS Cipher Suites by Pattern in `jdk.tls.disabledAlgorithms`

> **Chapter: JDK 24 Security Configuration.** Starting in **JDK 24**, **JDK-8341964 — Mechanism to Disable TLS Cipher Suites by Pattern Matching** allows using the wildcard character `*` in **TLS cipher suite names starting with `TLS_`** in **SunJSSE's** `jdk.tls.disabledAlgorithms` security property. For instance, `TLS_RSA_*` blocks the entire group of TLS cipher suites using **static RSA key exchange**; also starting in JDK 24, `TLS_RSA_*` suites are **disabled by default** per **JDK-8245545** because they lack *forward secrecy*. This is a **JSSE deployment configuration** enhancement, not a Java language preview feature, and does not require `--enable-preview`. As of **2026-11-29**, the pattern mechanism remains documented in **JDK 25 LTS and JDK 27**; for long-term deployments, choose a JDK/vendor still receiving security updates and **inspect the actual build's configuration** rather than copying a cipher list verbatim from Java 24.

## 1. Why disable by pattern?

In TLS, a **cipher suite** names a set of algorithms used as specified by the protocol version. For example:

- `TLS_RSA_WITH_AES_128_GCM_SHA256` — TLS 1.2 suite name using **static RSA key exchange** and AES-GCM.
- `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256` — TLS 1.2 suite name using **ephemeral ECDHE key exchange** with RSA authentication; **distinct from** `TLS_RSA_*`.
- `TLS_AES_128_GCM_SHA256` — **TLS 1.3** suite name, which does not encode key exchange or signature algorithms in the suite name the way TLS 1.2 does.

When excluding a **family** of suites, listing every individual name is error-prone and hard to maintain. Before this mechanism, a security property entry such as `RSA` could block **too broadly**, affecting other RSA components the application still needed. Patterns allow banning **precisely those suite names** sharing a prefix or segment.

For example, `TLS_RSA_*` does not mean banning every form of RSA in TLS. Specifically:

| Cipher suite name | Matches `TLS_RSA_*`? | Reason |
| --- | --- | --- |
| `TLS_RSA_WITH_AES_128_GCM_SHA256` | **Yes** | Starts with `TLS_RSA_` |
| `TLS_RSA_WITH_AES_256_CBC_SHA256` | **Yes** | Starts with `TLS_RSA_` |
| `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256` | **No** | Starts with `TLS_ECDHE_`; RSA here is the authentication mechanism |
| `TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256` | **No** | Does not match the `TLS_RSA_` prefix |
| `TLS_AES_128_GCM_SHA256` | **No** | TLS 1.3 suite does not contain an `RSA_` segment in that position |

**Key point:** `TLS_RSA_*` removes the **static RSA key exchange** group; it **does not exclude all TLS sessions using RSA certificates**, nor is it **a policy disabling all RSA across Java**.

## 2. Scope and behavior of the security property

`jdk.tls.disabledAlgorithms` is a **security property** configuring algorithm constraints for **TLS/DTLS negotiation in SunJSSE**. Its default value is declared in:

```text
<JAVA_HOME>/conf/security/java.security
```

Since Java 9, this has been the standard location in common JDKs; vendors may apply custom policies or patches. The property can contain **many types of conditions**, not only cipher suite patterns:

```properties
# Structural example ONLY — DO NOT replace the current JDK's full value with this:
jdk.tls.disabledAlgorithms=SSLv3, TLSv1, TLSv1.1, \
    RC4, DES, DH keySize < 1024, EC keySize < 224, TLS_RSA_*
```

The comment above **is not a complete, safe configuration to copy-paste**: an actual JDK release may also disable DTLSv1.0, MD5withRSA, 3DES, NULL, anonymous, ECDH, and newer signature schemes/constraints.

### Commonly seen constraint types

| Restriction type | Example | Meaning |
| --- | --- | --- |
| Protocol version | `TLSv1`, `TLSv1.1`, `SSLv3`, `DTLSv1.0` | Disallows negotiating that protocol |
| Algorithm or component | `RC4`, `3DES_EDE_CBC`, `ECDH` | Excludes options relying on the banned component |
| Key size limit | `DH keySize < 1024` | Disallows DH keys smaller than the specified size |
| **Suite name pattern** from JDK 24 | `TLS_RSA_*` | Blocks an entire cipher suite family with matching names |
| Patch-level policy additions | E.g. `rsa_pkcs1_sha1 usage HandshakeSignature` in JDK 27 | Controls signature algorithms in the handshake context |

**Important currency note:** Oracle JDK 27 documentation adds restrictions on **SHA-1 handshake signatures** compared with the JDK 24 default list. Therefore, never take an old list, overwrite the entire security property on a newer JDK, and inadvertently **re-allow** algorithms that the vendor just blocked in a patch.

### Effect of the security property on handshakes

A suite can fall into three categories:

1. **Supported**: the JSSE provider implements the suite name.
2. **Enabled / not enabled**: application configuration or defaults decide which suites are offered.
3. **Disabled by security policy**: the suite is excluded by `jdk.tls.disabledAlgorithms` constraints even if the application tries to request it.

When an application calls `SSLSocket.setEnabledCipherSuites(...)` or `SSLParameters.setCipherSuites(...)`, the call **may succeed** for a suite the provider knows, yet a **suite banned by security policy still will not be negotiated during the handshake**. Therefore, **printing supported/enabled lists is insufficient to prove** a suite is actually permitted.

## 3. Wildcard `*` syntax in JDK 24+

**JDK-8341964** supports **one or more `*` asterisks** inside **cipher suite names starting with `TLS_`**. The `*` acts as a **wildcard for a character sequence**, **not** a Java regex and not an OS glob expression.

| Pattern | What names does it match? | Notes |
| --- | --- | --- |
| `TLS_RSA_*` | Names starting with `TLS_RSA_` | **Already in Oracle/SunJSSE defaults since JDK 24+** |
| `TLS_*_CBC_*` | Many TLS suite names containing the `_CBC_` segment | Example policy to remove CBC suites; **must test compatibility** |
| `TLS_ECDHE_RSA_WITH_AES_*_CBC_*` | CBC suites using ECDHE_RSA and AES | Contains **multiple wildcards**; verify actual suite names |
| `TLS_AES_*` | Several TLS 1.3 AES suites | **Too broad unless intended**: can reduce TLS 1.3 options |
| `TLS_*` | Many suites with the `TLS_` prefix | **Dangerous**, can leave no cipher suites in common |
| `RSA*` | Does not start with `TLS_` | **Not a valid suite-name pattern under the new mechanism** |
| `TLS_RSA_.*` | Uses familiar regex syntax | **Not regex syntax**; the dot does not mean “any character” |

### Do not use `*` to “match” arbitrary other algorithms

Only **cipher-suite names starting with `TLS_`** can use wildcards under this mechanism. Do not assume you can write `SHA*`, `*RSA`, or `RSA keySize *` to replace the existing constraint parser. Algorithm, key-size, and usage constraints continue to follow **security-property syntax**.

**Pattern matching does not invent custom TLS group names**: only cipher suites actually supported by the JSSE provider can participate in negotiation. If another vendor/JSSE provider does not read this property, a JVM flag does not guarantee the policy is enforced.

## 4. Why does JDK 24 block `TLS_RSA_*` by default?

Two changes in the JDK 24 release notes must be kept distinct:

| Change ID | Content | Impact |
| --- | --- | --- |
| **JDK-8341964** | Supports **wildcard patterns** in `jdk.tls.disabledAlgorithms` | Allows writing policies by cipher suite family |
| **JDK-8245545** | Adds **`TLS_RSA_*` to the default disabled list** | Removes TLS 1.2 **static RSA key-exchange suites** |

**Security rationale:** static RSA key exchange does not provide **forward secrecy**; if the server's long-term private key is later compromised, an attacker who recorded past TLS sessions can decrypt the data under the corresponding threat model. Suites with **ephemeral (EC)DHE** provide a different property when properly implemented and operated.

**Do not misinterpret suite names:**

- `TLS_RSA_WITH_AES_128_GCM_SHA256` — RSA used for **static key exchange**.
- `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256` — ECDHE for key exchange, RSA **for signature authentication**; not blocked by `TLS_RSA_*` merely because it contains `RSA`.
- `TLS_AES_128_GCM_SHA256` — TLS 1.3, where key exchange and authentication are negotiated in other handshake extensions rather than in the cipher suite name.

This is why **you should not replace the `TLS_RSA_*` pattern with `RSA`** when the policy's goal is only to disable **static RSA key exchange**.

### Behavior when a legacy peer only supports static RSA

If a client or server only supports suites in `TLS_RSA_*`, starting with JDK 24 you may encounter:

```text
javax.net.ssl.SSLHandshakeException:
    no cipher suites in common
```

Or another handshake failure message depending on which side sends the alert, the TLS version, and the JSSE implementation. **Do not remove the restriction as a “quick fix” in production**: upgrade the peer to support TLS 1.2 ECDHE + AEAD or TLS 1.3 suites and verify appropriate certificates/algorithms.

## 5. Three control groups: disabled, enabled, legacy

Properties and APIs have **different roles**:

| Tool / property | Scope | Can it override the disabled list? |
| --- | --- | --- |
| **`jdk.tls.disabledAlgorithms`** — security property | Bans protocols/suites/algorithms/keys per SunJSSE policy | **No**: this constraint takes precedence during handshake |
| `jdk.tls.client.cipherSuites` — system property | Default enabled suites on the client side | **No** |
| `jdk.tls.server.cipherSuites` — system property | Default enabled suites on the server side | **No** |
| `SSLParameters.setCipherSuites(...)` | Configures suites per connection/context | **No** |
| `SSLSocket.setEnabledCipherSuites(...)` | Configures suites per socket | **No** |
| `SSLParameters.setAlgorithmConstraints(...)` | Adds constraints for a single connection | Can **restrict further**, cannot remove baseline policy |
| `jdk.tls.legacyAlgorithms` — security property | Legacy algorithms given lower priority during negotiation | **No**: disabled entries remain banned |
| `jdk.certpath.disabledAlgorithms` — security property | Certificate path validation rules | **Does not replace** JSSE cipher suite policy |

**Disabled differs from “not enabled by default”.** A cipher suite that is **supported but not enabled** can be enabled by the application via API if policy allows it. However, a cipher suite that is **disabled by policy** does not become valid merely by calling a setter.

**A successful TLS/DTLS handshake does not guarantee a sound configuration** if you only check that the connection stays up: you must verify the **TLS version, negotiated cipher suite, authentication, certificate validation, and signing algorithms/key-exchange groups** against organizational policy.

## 6. Where to configure without weakening default policy?

The safe approach is to **preserve every constraint provided by the JDK/vendor build** and only **append** the desired restrictions. If applications from multiple teams share a JDK, configure per deployment/runtime image rather than silently modifying a shared installation.

### Method A — Edit `java.security` in an application-owned runtime image

On a separately managed JDK/runtime image, back up and inspect:

```text
<JAVA_HOME>/conf/security/java.security
```

Find the `jdk.tls.disabledAlgorithms` key and append a **comma-separated entry** to the **entire existing list**, such as `TLS_*_CBC_*`, **without removing default entries**. Pay attention to `\` line continuations in Java properties files.

**Conceptual illustration, not a configuration file to copy verbatim:**

```properties
# Before: full value shipped by the JDK/vendor:
jdk.tls.disabledAlgorithms=<FULL_ORIGINAL_VALUE_OF_TARGET_JDK>

# After: retain all old restrictions and append the new entry:
jdk.tls.disabledAlgorithms=<FULL_ORIGINAL_VALUE_OF_TARGET_JDK>, TLS_*_CBC_*
```

In a real configuration there is **only one final value**; do not keep both “before/after” lines in the file. `<...>` is a **placeholder** that must be replaced with the **full value from the exact target runtime**.

**Do not delete existing bans** (such as `TLS_RSA_*`, `TLSv1`, or new signature-scheme restrictions) just to let an old server connect. Re-enabling weak algorithms is **a separate security policy change** requiring approval and testing.

### Method B — Use an application-specific security-properties overlay

You can load an additional file at startup:

```sh
java -Djava.security.properties=file:/opt/myapp/jsse-extra.security -jar app.jar
```

PowerShell on Windows:

```powershell
& "$env:JAVA_HOME\bin\java.exe" '-Djava.security.properties=file:C:/app/config/jsse-extra.security' -jar .\app.jar
```

**Understand the exact semantics:**

- `-Djava.security.properties=file:...` with **one equals sign**: loads **additional security configuration** on top of the default policy.
- If the additional file sets the **same key** `jdk.tls.disabledAlgorithms`, the new value **replaces the entire previous value**; **it does not auto-append the two lists**.
- Therefore, the additional file must copy **all original restrictions from that exact JDK/vendor/patch + the added pattern**. Whenever upgrading the JDK, review and update the overlay to retain newly added bans.
- `-Djava.security.properties==...` with **two equals signs** means **replace the entire security configuration**, risking the loss of JCA providers and baseline policies — **do not use as a default**.
- Do not mistakenly write `-Djdk.tls.disabledAlgorithms=TLS_RSA_*`: `jdk.tls.disabledAlgorithms` is a **security property**, not recommended to be set directly as a plain system property.

**Operational tip:** for containers or application images, version the overlay file alongside the JDK/vendor revision, record checksums, and test policy from startup. Do not copy Java 24 values to Java 27 and drop restrictions added in Java 27.

### Method C — Append restrictions from Java before JSSE initializes

In programs that **precisely control when TLS initializes**, you can append restrictions to the baseline right as the JVM starts:

```java
import java.security.Security;

// Must run BEFORE creating SSLContext/JSSE or library TLS caches.
String property = "jdk.tls.disabledAlgorithms";
String baseline = Security.getProperty(property);
if (baseline == null || baseline.isBlank()) {
    throw new IllegalStateException("Cannot determine TLS baseline");
}
Security.setProperty(property, baseline + ", TLS_*_CBC_*");
```

This **preserves all existing restrictions**, yet **is not live reconfiguration**: libraries may already have cached the policy. Run it at startup **before** creating `SSLContext`, `SSLSocketFactory`, `SSLEngine`, `HttpClient`, or TLS endpoints.

Distinguish the two APIs:

```java
Security.getProperty("jdk.tls.disabledAlgorithms");  // Correct: Security property
System.getProperty("jdk.tls.disabledAlgorithms");    // Does NOT read security properties
```

Do not mutate `Security.setProperty` while a service is running and expect active TLS sessions to adopt the new policy immediately. During deployment, use controlled restarts/canaries.

## 7. Complete Java 24 example: read policy and inspect cipher suites

This program:

1. Prints the **actual security property value active in the JVM**.
2. Optionally appends `TLS_*_CBC_*` to the baseline **before JSSE initializes**, without modifying the JDK on disk.
3. Prints supported/default-enabled suites and illustrates why **a setter accepting a suite name does not prove a handshake is allowed**.

Create **`TlsCipherPolicyProbe.java`**:

```java
import java.security.Security;
import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLEngine;
import javax.net.ssl.SSLParameters;

public final class TlsCipherPolicyProbe {
    private static final String PROPERTY = "jdk.tls.disabledAlgorithms";
    private static final String EXTRA = "TLS_*_CBC_*";

    public static void main(String[] args) throws Exception {
        boolean addCbc = args.length == 1
                && args[0].equals("--add-cbc");

        if (args.length != 0 && !addCbc) {
            throw new IllegalArgumentException(
                    "Only --add-cbc or no arguments are supported");
        }

        String current = Security.getProperty(PROPERTY);
        if (current == null || current.isBlank()) {
            throw new IllegalStateException(
                    "Missing TLS disabledAlgorithms baseline");
        }

        System.out.println("Before: " + current);

        if (addCbc) {
            Set<String> terms = Arrays.stream(current.split(","))
                    .map(String::trim)
                    .collect(Collectors.toSet());
            if (!terms.contains(EXTRA)) {
                Security.setProperty(PROPERTY, current + ", " + EXTRA);
            }
        }

        // Only initialize TLS/JSSE here.
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, null, null);

        SSLParameters supported = context.getSupportedSSLParameters();
        SSLParameters defaults = context.getDefaultSSLParameters();

        System.out.println("After: " + Security.getProperty(PROPERTY));
        System.out.println("Provider: " + context.getProvider().getName());
        System.out.println("Supported suites: "
                + supported.getCipherSuites().length);
        System.out.println("Default-enabled suites: "
                + defaults.getCipherSuites().length);

        Arrays.stream(supported.getCipherSuites())
                .filter(name -> name.startsWith("TLS_RSA_"))
                .limit(5)
                .forEach(name ->
                        System.out.println("Supported RSA-name: " + name));

        String candidate = Arrays.stream(supported.getCipherSuites())
                .filter(name -> name.startsWith("TLS_RSA_"))
                .findFirst()
                .orElse(null);

        if (candidate != null) {
            SSLEngine engine = context.createSSLEngine();
            engine.setUseClientMode(true);
            engine.setEnabledCipherSuites(new String[] { candidate });
            System.out.println("Configured engine suite: " + candidate);
            System.out.println("Setter is NOT a handshake proof");
        } else {
            System.out.println("No TLS_RSA_* suite exposed as supported");
        }
    }
}
```

Compile and run with JDK 24:

```sh
javac --release 24 TlsCipherPolicyProbe.java

# Only read policy, supported, and default-enabled lists.
java TlsCipherPolicyProbe

# In a fresh test JVM: append blocking of CBC suites.
java TlsCipherPolicyProbe --add-cbc
```

**Interpretation:** seeing `TLS_RSA_WITH_AES_128_GCM_SHA256` in the **supported** list does not mean that suite is **allowed to negotiate**. The example only configures an `SSLEngine`; **it does not perform a handshake**. You must run the negative/positive tests in the next section.

## 8. Verifying with a real TLS handshake

**Final proof** is not the supported/default list, but rather the **negotiated cipher suite** or a **failed handshake** when a peer only allows a blocked group.

### 8.1. Java client with certificate and hostname verification

Create **`TlsHandshakeProbe.java`**:

```java
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;

public final class TlsHandshakeProbe {
    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: java TlsHandshakeProbe <host> <port>");
        }

        String host = args[0];
        int port = Integer.parseInt(args[1]);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, null, null); // Default trust managers.

        try (SSLSocket socket = (SSLSocket)
                context.getSocketFactory().createSocket(host, port)) {
            socket.setSoTimeout(10_000);

            SSLParameters params = socket.getSSLParameters();
            params.setEndpointIdentificationAlgorithm("HTTPS");
            socket.setSSLParameters(params);

            socket.startHandshake();

            String version = socket.getSession().getProtocol();
            String suite = socket.getSession().getCipherSuite();

            System.out.println("TLS version: " + version);
            System.out.println("Negotiated suite: " + suite);

            if (suite.startsWith("TLS_RSA_")) {
                throw new AssertionError(
                        "Unexpected static RSA key exchange suite");
            }
        }
    }
}
```

Run against a **test endpoint you manage** with a certificate trusted by the JDK:

```sh
javac --release 24 TlsHandshakeProbe.java

java -Djavax.net.debug=ssl,handshake \
     TlsHandshakeProbe test.example.com 443
```

`test.example.com` is a **placeholder hostname**: replace it with a real test server; do not expect the illustrative hostname to connect. For an internal CA, configure a **truststore with the proper CA**; **do not build a “trust-all” TrustManager** to make tests pass.

To prove the `TLS_*_CBC_*` restriction, enable it from the **startup of the test JVM** and confirm the negotiated cipher suite does not match the pattern. A successful TLS 1.3 handshake with GCM only proves **that connection** selected a valid suite; it does not prove every TLS 1.2/mTLS/legacy peer will succeed.

### 8.2. Negative test with a peer supporting only blocked suites

In an **isolated environment**, a mock TLS 1.2 server allowing only `TLS_RSA_*` is a useful fixture to verify:

- SunJSSE on JDK 24+ has `TLS_RSA_*` disabled by default, so it **must not negotiate** that suite.
- The handshake typically fails with `SSLHandshakeException`, possibly with `no cipher suites in common` or another TLS alert depending on both sides.
- **Do not remove restrictions in production** to construct the test case. A test fixture can run using a separate test library/peer with restricted configuration and access credentials.

**Do not treat a handshake exception as sole proof**: failures can also come from untrusted certificates, hostname mismatches, TLS versions, named groups, or signatures. Inspect logs and configuration on both sides.

### 8.3. Enabling JSSE logs for proper observation

```sh
java -Djavax.net.debug=ssl,handshake -jar app.jar
```

Inspect:

- **ClientHello**: proposed TLS versions and suites.
- **ServerHello**: **chosen** TLS version and suite.
- **Disabled cipher suite / algorithm constraints** messages if present.
- Errors like `no cipher suites in common`, `handshake_failure`, or certificate validation errors.

**Protect logs:** JSSE debug output can contain endpoint identifiers, certificates, hostnames, and handshake metadata. Enable briefly on test/staging, restrict access, and never publish raw debug logs.

## 9. Limitations of wildcards in TLS 1.2 and TLS 1.3

The subtlety is that **cipher suite names do not describe the same amount of information across TLS versions**.

### TLS 1.2

Suite names can encode:

```text
TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256
    ^^^^^  ^^^       ^^^^^^^ ^^^^^^
    KEX    auth      cipher  hash/PRF
```

For instance, `TLS_RSA_*` blocks **static RSA key exchange**, whereas `TLS_ECDHE_RSA_*` uses **ephemeral ECDHE** and can still use an RSA certificate for authentication. Therefore, distinguish **key exchange** from **authentication** in suite names.

### TLS 1.3

Examples:

```text
TLS_AES_128_GCM_SHA256
TLS_AES_256_GCM_SHA384
TLS_CHACHA20_POLY1305_SHA256
```

TLS 1.3 suite names focus on **symmetric encryption / integrity**, while key exchange, signature schemes, and named groups are handled elsewhere in the handshake. Patterns behave as follows:

- `TLS_RSA_*` **does not by itself block a TLS 1.3 handshake using an RSA certificate**.
- `TLS_*_CBC_*` **is not meant to block TLS 1.3 GCM/ChaCha20-Poly1305**.
- `TLS_AES_*` can block **TLS 1.3 AES-GCM** options — very broad and can leave a client with no common suite.
- `TLS_*` can block both TLS 1.2 and TLS 1.3 suites implemented by SunJSSE — **do not use as a production policy template**.

If the goal is to prevent **weak signature schemes**, unacceptable **key exchange groups**, or specific **TLS protocol versions**, do not try to infer everything from suite names; use the corresponding security constraints/JSSE settings and verify the target JSSE build.

### Do not confuse “TLS using RSA” with “TLS_RSA_*”

A TLS 1.3 or TLS 1.2 ECDHE website can still validly use an **RSA** certificate without negotiating **static RSA key exchange**. This is normal and does not conflict with JDK 24 blocking `TLS_RSA_*`.

## 10. Checking currency between Java 24 and newer JDKs

| Milestone/version | Relevant mechanism | What to do when applying today |
| --- | --- | --- |
| Older JDKs before JDK 24 mainline | No wildcard suite pattern in mainline before JDK-8341964 | **Do not copy patterns blindly**; LTS updates may have backported it |
| **JDK 24 (2025-03)** | **JDK-8341964** supports one/more `*` wildcards in suite names starting with `TLS_` | Pattern can be applied; verify SunJSSE provider |
| **JDK 24 (2025-03)** | **JDK-8245545** adds `TLS_RSA_*` to default disabled algorithms | Do not re-enable static RSA just to pass tests |
| **JDK 25 LTS (2025-09)** | Pattern mechanism continues; defaults include `TLS_RSA_*` | Prefer a JDK/vendor still receiving security patches; keep version-matched policy |
| **JDK 27 (2026-09)** | Patterns still apply; default list adds **SHA-1 signature restrictions in HandshakeSignature** | **Do not overwrite JDK 27 values with an old JDK 24 baseline** |
| Vendor updates of JDK 8/11/17/21 | May receive backports of JDK-8341964/JDK-8245545 | Check patch release/JSSE implementation instead of guessing by major version |

**Do not treat JDK 24 as a required production choice just to get wildcards**: use a supported JDK with appropriate capabilities. Also **do not assume all 17/21 builds lack pattern support**; vendor patches can differ.

### What is “current” actually lives in the running binary

An application might be built with JDK 27 yet **run on JDK 25**, a container might install a different vendor's JDK, or a native TLS stack might completely ignore SunJSSE configuration. Therefore verify:

- `java --version` of the **runtime**.
- `java.home` and the corresponding `conf/security/java.security` file.
- `Security.getProperty("jdk.tls.disabledAlgorithms")` before JSSE initializes.
- The provider name in `SSLContext.getProvider().getName()`.
- Actual TLS handshake results between real peers and the negotiated cipher name.
- Whether the library/network stack uses **SunJSSE** or **OpenSSL/tcnative/another provider**.

## 11. Verifying policy scope in a multi-layered system

Not all TLS traffic in infrastructure is handled by a Java process:

| Connection or component | Who typically handles TLS? | Does `jdk.tls.disabledAlgorithms` apply directly? |
| --- | --- | --- |
| Default Java `HttpClient` with SunJSSE | JDK's JSSE | **Yes**, within the provider's scope |
| Java `HttpsURLConnection` with SunJSSE | JDK's JSSE | **Yes** |
| Java `SSLSocket`/`SSLEngine` with SunJSSE | JDK's JSSE | **Yes** |
| Netty using **JDK SSL provider** | `SSLEngine`/JSSE | **Yes**, per provider |
| Netty using **OpenSSL/native provider** | Native OpenSSL | **Not by default**; must be configured separately |
| Reverse proxy/ingress (NGINX/Envoy) | Proxy's TLS stack | **No**; configure on the proxy |
| External load balancer outside JVM | TLS termination outside Java | **No** |
| Third-party client (browser/curl) | Client's TLS implementation | **No**; it has its own policy |

Sometimes **a single request traverses multiple TLS hops**:

```mermaid
flowchart LR
    C["Browser TLS policy"] --> P["Ingress / LB TLS policy"]
    P --> J["Java service - SunJSSE policy"]
    J --> D["Upstream service - separate TLS policy"]
```

Changing `jdk.tls.disabledAlgorithms` in a Java service only affects **TLS handled by that JVM/provider**, not external termination points or peers. If an endpoint fails, identify the **hop and negotiating side** before changing anything.

## 12. Common configuration mistakes

| Symptom | Possible cause | How to check and fix |
| --- | --- | --- |
| Passing `-Djdk.tls.disabledAlgorithms=...` does not change policy | Confused **system** with **security** property | Read `Security.getProperty`; use overlay or timely `Security.setProperty` |
| Wrote overlay file with **only** `TLS_*_CBC_*` | New value **overrides** all default restrictions | Restore/retain full target JDK baseline and append pattern |
| Accidentally used `-Djava.security.properties==...` | Replaces entire security configuration | Use **one equals sign** and a tested overlay file |
| Added `TLS_RSA_*` and legacy TLS 1.2 peer broke | Peer only has static RSA suites | Upgrade peer to ECDHE/TLS 1.3; do not arbitrarily remove defaults |
| `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256` still connects | `TLS_RSA_*` **does not match** `ECDHE_RSA` | Working as designed, not a bypass |
| TLS 1.3 still uses an RSA certificate | `TLS_RSA_*` blocks static RSA KEX, **not RSA signatures themselves** | Inspect `ServerHello` and certificate/sig scheme |
| Setter enables suite yet handshake fails | Suite is supported yet **policy-disabled** or no compatible peer | Read debug logs; do not assume setters override policy |
| Banned suite still appears in `getSupportedCipherSuites()` | Supported does not mean allowed to negotiate | Test real handshake, inspect disabled policy |
| After upgrading from JDK 24 to 27, weak suite works again | Overlay file shadows JDK 27's new restrictions | Diff/rebase entire baseline against the new JDK |
| Called `Security.setProperty` after framework initialized TLS | JSSE may already have cached constraints | Set from startup/fresh JVM and retry |
| Java process does not affect ingress TLS | TLS handled by proxy/OpenSSL | Apply policy at the right TLS termination layer |
| Handshake fails despite no pattern match | Certificates, truststore, named groups, signatures, TLS versions | Analyze full logs/certificate path and peer config |
| Setting `TLS_*` breaks all TLS | Pattern too broad | Narrow constraint; test strong suites and keep baseline |
| HTTPS test “succeeds” because a no-op TrustManager is used | Test skipped authentication | Use a proper CA truststore and hostname verification |

### Why not fix by enabling weak ciphers?

Handshake success is not the only criterion. If a peer only supports static RSA/TLS 1.0, safer options are:

1. Upgrade or replace the endpoint to support **TLS 1.2 ECDHE + AEAD**, preferring **TLS 1.3** when both sides allow it.
2. Inventory systems that still must communicate with that peer; identify owner, SLA, and sunset date.
3. If an un-upgradable system must be isolated, work with a security architect on segmentation/gateways and compensating controls; **removing `TLS_RSA_*` system-wide is not recommended**.
4. Re-test certificate/hostname verification, mTLS if applicable, and new policies after JDK patches.

## 13. Pre-deployment test matrix

| Test case | Technique | Success criterion |
| --- | --- | --- |
| Baseline security property | `Security.getProperty` on target JDK vendor/patch | Defaults keep all restrictions, including `TLS_RSA_*` if part of Oracle/SunJSSE config from 24 |
| Wildcard syntax | Append `TLS_*_CBC_*` properly | Property reflects added restriction before JSSE startup |
| Exact suite name | Compare `TLS_RSA_WITH_AES_128_GCM_SHA256` against `TLS_RSA_*` | Included in the blocked group |
| Prefix distinction | Compare `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256` | **Not** blocked solely by `TLS_RSA_*` |
| TLS 1.3 connection | Test peer supporting TLS 1.3 and GCM/ChaCha20 | Valid suite negotiated |
| TLS 1.2 ECDHE | Test peer with ECDHE + AEAD | Still connects if no other constraint blocks it |
| TLS 1.2 static RSA only | Isolated fixture with `TLS_RSA_*` | Handshake rejected |
| Disabled-vs-supported | Print lists and call setter | Do not treat setter as proof of handshake eligibility |
| Application SSLContext | Use real socket/engine | Negotiated cipher and protocol observed |
| Single-equals overlay | `-Djava.security.properties=file:...` | Key overridden cleanly while preserving baseline |
| Double-equals overlay | **Do not run in production** | Policy review rejects full-security-replacement config |
| Cross-vendor/patch | Start different JVMs in tests | Restrictions/behavior verified on the exact build |
| Other TLS providers | Test OpenSSL/native or custom JSSE | Confirm policy applied to the right provider |
| mTLS/certificates | Test truststore, signer, client auth | Certificate/hostname/algorithm constraints remain valid |
| Proxy and ingress | Test each TLS hop | Do not expect a Java property to configure an external LB |
| Regression & performance | Load test, handshake p99, connection errors | No unexpected outages; logs and metrics complete |
| New JDK upgrade | Rebase overlay from new baseline | Do not inadvertently re-enable banned ciphers/sig schemes |

**Do not use a configuration that “happens to run” on a developer machine to conclude production is safe.** Proxy paths, server TLS policies, certificate trust, JDK vendors, and load balancers can all differ.

## 14. Diagnosing `SSLHandshakeException`

An `SSLHandshakeException` alone does not prove the problem lies in a pattern. Inspection workflow:

1. Identify **client vs server JVM**, provider, JDK major/patch, and TLS termination hop.
2. Check current security properties and **`SSLParameters`** for that exact connection.
3. Inspect `ClientHello` and `ServerHello`; if there is no `ServerHello`, inspect where it stopped and the alert.
4. Classify the cause: **no common ciphers**, banned protocol, certificate/trust path, key size, signature scheme, named group, SNI, or hostname verification.
5. If attributed to the `TLS_RSA_*` pattern, verify whether the peer **supports ECDHE+AEAD/TLS 1.3**.
6. Do not bypass hostname/certificate validation to “prove the cipher worked”.
7. Fix the proper peer/dependency/provider, update security controls, and re-run integration tests.

**A real TLS connection can fail due to CertPath even when the cipher suite is completely valid**. `jdk.certpath.disabledAlgorithms` and `jdk.tls.disabledAlgorithms` have related but distinct responsibilities; do not alter one in a way that accidentally disables the other policy.

## 15. Common misconceptions

| Claim | Reality |
| --- | --- |
| “Patterns are regex, so you can write `TLS_RSA_.*`.” | **False**: the wildcard in this change is `*` |
| “Wildcards work for any algorithm name.” | **False**: only **TLS cipher suite names starting with `TLS_`** |
| “`TLS_RSA_*` blocks all RSA certificates.” | **False**: blocks **static RSA key-exchange cipher suites**, not all `ECDHE_RSA` |
| “On JDK 24 you must manually add `TLS_RSA_*` to config.” | Oracle/SunJSSE JDK 24 **already includes it by default**; only add it if a vendor policy lacks it and your org requires it |
| “Calling `SSLParameters.setCipherSuites` bypasses policy.” | **False**: JSSE may accept the setter, yet the handshake still excludes disabled suites |
| “`getSupportedCipherSuites` is the list guaranteed to negotiate.” | **False**: supported differs from enabled and policy-disabled |
| “Setting `-Djdk.tls.disabledAlgorithms=...` is enough.” | **False**: it is a **security property** and must be configured properly |
| “An overlay file auto-appends values for the same key.” | **False**: duplicate keys **replace the entire value** |
| “Keeping the JDK 24 baseline when moving to JDK 27 is fine.” | **False**: it can wipe out new SHA-1 signature restrictions |
| “Using a pattern to ban RSA key exchange turns off TLS 1.3.” | **False**: `TLS_RSA_*` is not a TLS 1.3 suite name |
| “Every TLS session in a Java app uses SunJSSE.” | **False**: another provider or proxy/native OpenSSL has its own policy |
| “Disabling `TLS_RSA_*` breaks modern HTTPS so it must be re-enabled.” | Ordinary TLS 1.3/ECDHE+AEAD **does not need static RSA**; test real peers |
| “Wildcards are a preview feature requiring `--enable-preview`.” | **False**: it is a configuration improvement **released since JDK 24** |

## 16. Sustainable security configuration checklist

- [ ] Run on a **currently updated JDK/vendor**; do not keep non-LTS JDK 24 as a default production target.
- [ ] Cross-check **JDK-8341964** (pattern matching) with **JDK-8245545** (disabling `TLS_RSA_*` by default).
- [ ] Distinguish **SunJSSE Security property** from **JVM System property**.
- [ ] Patterns use `*` properly and apply only to suite names starting with `TLS_`.
- [ ] Block needed groups **selectively**; never use `TLS_*` unconditionally.
- [ ] Verify patterns do not accidentally block **TLS 1.3 GCM** or strong suites needed for SLOs.
- [ ] When using overlays, **copy the entire baseline of that exact JDK/vendor/patch** and then append new items.
- [ ] Do not use double-equals `java.security.properties==...` unless full security-config governance is in place.
- [ ] Apply changes **before JSSE/SSLContext initializes** and restart the JVM during rollout.
- [ ] If using `Security.setProperty`, do not assume immediate effect on already-cached contexts.
- [ ] Do not confuse ***static RSA KEX*** with RSA **certificate authentication**.
- [ ] Do not rely on supported/enabled lists or setters in place of **handshake tests**.
- [ ] Include tests for TLS 1.2 ECDHE, TLS 1.3, and authorized legacy peers.
- [ ] Include negative tests banning target suites in an isolated environment.
- [ ] Enforce **hostname/certificate validation**; never use a “trust all” TrustManager.
- [ ] Verify SunJSSE vs OpenSSL/native providers, proxy/ingress, and other TLS hops.
- [ ] Monitor `SSLHandshakeException`, negotiated TLS protocol/cipher, and certificate errors in telemetry.
- [ ] Review the full property on every JDK update so new restrictions are not disabled.
- [ ] Maintain an owner, rollout/canary/rollback plan, and security team approval for crypto policy changes.

**Conclusion:** JDK 24 allows **banning groups of TLS cipher suites using `*` in `jdk.tls.disabledAlgorithms`**, rather than listing each name individually or banning too broad an algorithm. However, patterns are only **one layer of TLS policy**; actual enforcement occurs during the **SunJSSE handshake**, depending on provider, TLS version, certificate validation, and the active security baseline. Proper practice today is to **preserve restrictions from patched JDKs, add targeted patterns, verify with real handshakes, and update policies alongside the JDK lifecycle**, rather than re-enabling `TLS_RSA_*` for an outdated endpoint.

## Official and current references

- [Oracle — JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — **JDK-8341964** wildcard patterns and **JDK-8245545** default disabling of `TLS_RSA_*`.
- [OpenJDK JDK-8341964 — Mechanism to Disable TLS Cipher Suites by Pattern Matching](https://bugs.openjdk.org/browse/JDK-8341964) — original issue for wildcard syntax.
- [OpenJDK JDK-8245545 — Disable TLS_RSA Cipher Suites](https://bugs.openjdk.org/browse/JDK-8245545) — default change avoiding static RSA key exchange.
- [Inside Java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/) — explanation of both TLS enhancements and security updates in JDK 24.
- [Oracle Java 24 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/24/security/java-secure-socket-extension-jsse-reference-guide.html) — distinguishing disabled, enabled, supported/legacy, configuration, and handshakes.
- [Oracle Java 27 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html) — checking new policies, default TLS restrictions, and status on newer JDKs.
- [Oracle Java 27 — The Security Properties File](https://docs.oracle.com/en/java/javase/27/security/security-properties-file.html) — `java.security` configuration and the nature of security properties.
- [Oracle Java 24 — Security](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/Security.html) — `Security.getProperty` and `Security.setProperty`.
- [Oracle Java 24 — SSLContext](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/net/ssl/SSLContext.html) — creating contexts, providers, supported/default `SSLParameters`.
- [Oracle Java 24 — SSLParameters](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/net/ssl/SSLParameters.html) — cipher suites, endpoint identification, algorithm constraints.
- [Oracle Java 24 — SSLSocket](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/net/ssl/SSLSocket.html) — handshakes and negotiated `SSLSession`.
- [Oracle Java 24 — java Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html) — `-Djava.security.properties` and TLS debug options.
- [Oracle / ops.java — Disabling and Restricting Cryptographic Algorithms](https://ops.java/security/articles/disabling-crypto-algorithms/) — security property vs system property, file overlays, and default/override semantics; reviewed 2026-02.
- [RFC 9325 — Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325.html) — avoiding weak TLS mechanisms, including static RSA key exchange.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html) — cipher suite naming and TLS 1.3 handshake model.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — choosing a JDK still receiving security updates.
