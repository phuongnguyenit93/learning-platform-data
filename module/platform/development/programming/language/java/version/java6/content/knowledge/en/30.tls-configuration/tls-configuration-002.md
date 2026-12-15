# TLS Configuration in Java: Protocols, Cipher Suites, and Client Authentication Requirements

## Lesson Objectives

Configuring TLS is not simply calling an API to turn on `https://`. When establishing a connection, both sides must agree on the **TLS protocol version**, **cipher suite**, and **certificate-based authentication flow**. In Java 17+ and current JDKs, the class **`javax.net.ssl.SSLParameters`** represents these choices; `SSLContext` provides key/trust managers, while `SSLSocket`, `SSLServerSocket`, `SSLEngine`, Java `HttpClient`, or `HttpsConfigurator` apply the configuration to a concrete connection.

This lesson raises three practical questions:

1. **Which protocols are allowed?** `TLSv1.3`, `TLSv1.2`, or a compatibility list? You must understand that `supported`, `enabled`, and `disabled by security policy` are not the same set.
2. **Which cipher suites are allowed?** `TLS_AES_128_GCM_SHA256` is a TLS 1.3 suite; `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256` is an example of a TLS 1.2 suite. Suite names must match the TLS version and certificate/key constraints.
3. **Must the client present a certificate?** `setWantClientAuth(true)` requests it optionally; `setNeedClientAuth(true)` requires it mandatorily. The server needs a **TrustManager** to trust/verify client certificates, and the client needs a **KeyManager** to present a certificate if mTLS is used.

By the end of this lesson, you can:

- Create `SSLContext.getInstance("TLS")` and distinguish `getDefaultSSLParameters()` from `getSupportedSSLParameters()`.
- Configure `SSLParameters.setProtocols(...)`, `setCipherSuites(...)`, `setWantClientAuth(...)`, and `setNeedClientAuth(...)` with their exact semantics.
- Apply `SSLParameters` to `SSLServerSocket`/`SSLSocket` and via `HttpsParameters.setSSLParameters(...)` in `HttpsConfigurator`.
- Read `SSLSession.getProtocol()` and `getCipherSuite()` to see what was **actually negotiated**, instead of inferring from the requested configuration.
- Explain why **supported != enabled != negotiated**, and why `jdk.tls.disabledAlgorithms` can block application configuration.
- Understand why TLS 1.3 cipher suite names do not include the key-exchange/authentication portions found in some TLS 1.2 suites.
- Distinguish mTLS identity from application authorization; do not treat a client certificate DN as an implicit role.
- Create two test PKCS12 certificates using `keytool` with IP/DNS SANs, containing no production keys.
- Run real Java 17+ loopback TLS sockets: TLS 1.3 succeeds, TLS 1.2 succeeds, WANT without cert succeeds, NEED without cert fails, NEED with trusted cert succeeds; protocol/suite mismatch and hostname mismatch are rejected.
- Verify **38 real assertions**, compiled with `javac --release 17` and executed on OpenJDK 24.

**Special Note:** Use only **currently valid** Java/TLS knowledge. Prefer TLS 1.3/TLS 1.2, authenticated and secure encryption cipher suites, `SSLParameters`, `KeyManagerFactory`, `TrustManagerFactory`, and the PKCS12 standard. Do not enable SSLv3/TLS 1.0/1.1, RC4, 3DES, anonymous/NULL ciphers; do not weaken `jdk.tls.disabledAlgorithms` to "fix" a handshake; do not use trust-all or disable hostname checking. Direct setters `HttpsParameters.setProtocols`, `setCipherSuites`, `setNeedClientAuth`, and `setWantClientAuth` have been **deprecated since JDK 23**, so HTTPS server configuration should go through `SSLParameters`.

## 1. Three Independent TLS Configuration Axes That Jointly Determine the Handshake

```text
SERVER SSLParameters                      CLIENT SSLParameters
  enabled protocols                        enabled protocols
  enabled cipher suites                    enabled cipher suites
  NONE / WANT / NEED client auth            client identity (if any)
      |                                          |
      +--------------------+---------------------+
                           |
                           v
                   TLS negotiation
                           |
              +------------+-------------+
              |                          |
         Overlap exists             No overlap /
         + cert/trust OK             invalid cert/trust
              |                          |
              v                          v
         SSLSession                    TLS handshake
         protocol+cipher               fails
         verified principals          (no HTTP response yet)
```

TLS succeeds when all compatibility conditions are met, not merely because both sides called `SSLContext.getInstance("TLS")`. Certificate chain and endpoint identity validation are **mandatory** when a peer is authenticated. mTLS also requires the server to verify the client cert if `needClientAuth` is enabled.

A TLS handshake can fail because:

- No TLS protocol version is **allowed by both ends and permitted by security policy**.
- There is no common cipher suite compatible with the protocol/keys.
- The cipher suite uses an algorithm or key length disabled by security policy.
- The server lacks a private key or matching certificate.
- The client does not trust the server certificate chain or the hostname/IP SAN does not match.
- The server requires a client certificate, but the client does not send one or the server does not trust the certificate chain.
- Providers, disabled algorithms, signature algorithms, groups, certificate EKU, and policies are incompatible.

**HTTP 401/403 is not returned when a TLS handshake fails**, because no HTTP request has succeeded yet for a handler to return a status code.

## 2. `SSLContext` and `SSLParameters` Are Not the Same Object

`SSLContext` is the JSSE foundation that creates TLS sockets/engines with key/trust managers:

```java
SSLContext context = SSLContext.getInstance("TLS");
context.init(keyManagers, trustManagers, new SecureRandom());
```

This is a **snippet** with `keyManagers`/`trustManagers` set according to the client/server role. Calling `SSLContext.getInstance("TLS")` does not mean an HTTPS server's private key has been loaded; a server `SSLContext.init(...)` must receive key material from `KeyManagerFactory`. For mTLS, the server also needs `TrustManagers` to verify client certificates.

`SSLParameters` describes **how a specific connection is configured**:

```java
SSLParameters params = context.getDefaultSSLParameters();
params.setProtocols(new String[] {"TLSv1.3", "TLSv1.2"});
params.setNeedClientAuth(true); // Meaningful only in server mode.
```

This is a snippet illustrating an mTLS policy, not a standalone runnable program. Calling setters on an `SSLParameters` object **does not automatically alter all previously created sockets**: it must be applied via `setSSLParameters` on the target socket/engine or via `HttpsParameters.setSSLParameters` in the configurator before the handshake.

### 2.1. Three Levels: `supported`, `enabled`, `negotiated`

| Level | Java API | Meaning |
| --- | --- | --- |
| **Supported** | `context.getSupportedSSLParameters()` | Which protocols/suites the provider knows how to support; not necessarily permitted |
| **Default-enabled** | `context.getDefaultSSLParameters()` | Default set appropriate for context/provider; may vary by version/security policy |
| **Explicit-enabled** | `socket.setSSLParameters(params)` | App specifies the options to attempt negotiating for the connection |
| **Disabled** | `Security.getProperty("jdk.tls.disabledAlgorithms")` | Security policy can block a protocol/suite even if the provider recognizes the name |
| **Negotiated** | `socket.getSession().getProtocol()/getCipherSuite()` | Actual outcome of a successful handshake |

Do not conclude "suite X is secure and in use" merely because it appears in `getSupportedSSLParameters().getCipherSuites()`. `supported` can include legacy or non-enabled algorithms; `disabledAlgorithms` can block them during the handshake.

### 2.2. Inspecting at Runtime Rather Than Hardcoding Assumptions

```java
SSLParameters supported = context.getSupportedSSLParameters();
SSLParameters defaults = context.getDefaultSSLParameters();

System.out.println(Arrays.toString(supported.getProtocols()));
System.out.println(Arrays.toString(defaults.getProtocols()));
System.out.println(Arrays.toString(defaults.getCipherSuites()));
System.out.println(Security.getProperty("jdk.tls.disabledAlgorithms"));
```

This is an **inspection snippet**, whose output varies by JDK/provider/security properties; do not assume a single list is "correct for every runtime". If you need to ensure a profile is present, assert the protocol/suite names in `getSupported...` and **run a real handshake** on the target platform.

## 3. Protocol Versions: TLS 1.3 and TLS 1.2

`SSLParameters.setProtocols(String[])` specifies the versions enabled on an endpoint:

```java
SSLParameters params = context.getDefaultSSLParameters();
params.setProtocols(new String[] {"TLSv1.3", "TLSv1.2"});
serverSocket.setSSLParameters(params);
```

This is a snippet requiring `SSLContext context` and `SSLServerSocket serverSocket` already created. TLS 1.3 is the modern choice; TLS 1.2 remains widely supported with a strong cipher configuration. If all clients support TLS 1.3, a `TLSv1.3`-only profile can be used after interoperability testing.

### 3.1. Protocol Overlap Is a Necessary Condition

| Server enables | Client enables | Expected outcome |
| --- | --- | --- |
| `TLSv1.3` only | `TLSv1.3` only | Common protocol exists; still must satisfy cipher/cert conditions |
| `TLSv1.2` only | `TLSv1.2` only | Common protocol exists |
| `TLSv1.3` and `TLSv1.2` | `TLSv1.2` only | Can negotiate TLS 1.2 |
| `TLSv1.3` only | `TLSv1.2` only | **Handshake fails** |
| Disabled legacy version only | Corresponding version | **Cannot be re-enabled by app setters** |

Oracle JDK 26 documentation lists many protocol names supported at the provider layer, but `jdk.tls.disabledAlgorithms` blocks obsolete versions like TLS 1.0/1.1 in modern configurations. **Do not** remove bans in `java.security` or lower security levels just to stay compatible with old clients; upgrade the clients.

### 3.2. Negotiation Does Not Necessarily Pick Versions in Array Order

The list of enabled protocols is a **set of choices**, not a guarantee that the "first in the array" algorithm will be selected in every JSSE provider. TLS handshake/protocol logic and both sides' policies determine the result. Read `SSLSession.getProtocol()` after the handshake succeeds instead of logging the requested values.

### 3.3. TLS 1.3 Introduces Substantive Changes

TLS 1.3 changes key exchange, the handshake, and cipher-suite naming compared to TLS 1.2. Do not assume suites with suffixes like `ECDHE_RSA` belong to TLS 1.3; server certificate authentication and signature algorithms are negotiated through separate mechanisms.

## 4. Cipher Suites: Names Mean Different Things by TLS Version

A **cipher suite** specifies the combination of cryptographic algorithms used for a TLS session. It is not "a single AES cipher". For example, JDK SunJSSE supports the following suites in the fixture:

| Protocol | Example cipher suite | General meaning |
| --- | --- | --- |
| TLS 1.3 | `TLS_AES_128_GCM_SHA256` | AEAD AES-128-GCM + HKDF hash SHA-256; authentication/key exchange chosen separately |
| TLS 1.2 | `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256` | Ephemeral ECDHE key exchange, RSA certificate authentication, AES-128-GCM, SHA-256 |
| TLS 1.2 | `TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384` | ECDHE/RSA + AES-256-GCM, SHA-384 |

These names exist in **OpenJDK 24 SunJSSE**, which was used to test this lesson. Another JDK/FIPS provider may restrict certain suites; run provider-policy checks before deciding on an allowlist.

### 4.1. TLS 1.3 Does Not Encode RSA/ECDHE in the Suite Name

`TLS_AES_128_GCM_SHA256` **does not** mean key exchange is RSA or that the certificate uses a fixed algorithm. TLS 1.3 negotiates key shares and signature algorithms via other extensions/handshake messages. Therefore, do not read it like a TLS 1.2-style `TLS_ECDHE_RSA_WITH_...`.

### 4.2. AES-GCM Is Authenticated Encryption

AES-GCM is **AEAD** (Authenticated Encryption with Associated Data). When designing modern profiles, AES-GCM or provider-appropriate AEAD suites are generally preferred over older problematic cipher suites; however, **do not hardcode all suites into every service**. TLS 1.3 also supports other suites depending on the provider, such as ChaCha20-Poly1305. Consider client compatibility, compliance, hardware, and security patches.

### 4.3. `setCipherSuites` Only Restricts Attempted Suites, Without Bypassing Security Policy

```java
SSLParameters server = context.getDefaultSSLParameters();
server.setProtocols(new String[] {"TLSv1.2"});
server.setCipherSuites(new String[] {
    "TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256"
});
socket.setSSLParameters(server);
```

This is a snippet requiring a `socket` that supports `setSSLParameters`. It **does not** alter JVM-wide security properties. If `jdk.tls.disabledAlgorithms` prohibits a cryptographic component, passing a suite name through `setCipherSuites` does not allow it to complete a handshake.

### 4.4. Cipher Mismatch Even When the Protocol Matches

For example, if the server enables only `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256` and the client enables only `TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384`, while both enable `TLSv1.2` only: both suites may be supported, yet **there is no common suite**, so the handshake must fail. The fixture tests this exact case.

### 4.5. Do Not Promise Default Cipher Suites Are Immutable

The set of default-enabled suites may change across JDK updates, provider/FIPS modes, certificate algorithms, and security properties. **Verify at runtime** and run real tests before deploying. If a service has no special compliance mandate, keeping secure JSSE defaults and configuring TLS versions is more sensible than copying an old allowlist lacking TLS 1.3.

## 5. Distinguishing the Three Client Authentication Modes

`SSLParameters` has two important setters for **server mode**:

```java
ssl.setNeedClientAuth(true); // require client certificate verification
ssl.setWantClientAuth(true); // request optionally only
```

These are **two lines illustrating alternative policies**, and **must not be called consecutively** expecting both to be true: the later setter resets the earlier one. In real code, choose **one** state:

| Mode | Server `SSLParameters` configuration | Client missing certificate | Does server have peer principal? |
| --- | --- | --- | --- |
| NONE | `setNeedClientAuth(false)` | Handshake can succeed if server cert/trust are valid | No |
| WANT | `setWantClientAuth(true)` | **Handshake can still succeed** | Yes, if the client actually presents a trusted cert |
| NEED | `setNeedClientAuth(true)` | **Handshake must fail** | Yes, when the client is successfully verified |

### 5.1. WANT Is Not Mandatory mTLS

`wantClientAuth` is useful for protocols that allow **optional** client-certificate identity, but the app must explicitly handle the case where `getPeerPrincipal()` is absent. Do not use WANT if the business requirement is "every client must have a certificate".

**A client presenting an untrusted certificate** can still fail the TLS handshake during certificate verification, even under WANT; "optional" does not mean "trust every submitted certificate".

### 5.2. NEED Truly Requires Both Sides to Be Configured Properly

For NEED to succeed:
- The server `SSLContext` must have `KeyManagers` presenting the **server identity**.
- The server needs `TrustManagers` **trusting the client CA/certificate**.
- The client needs `TrustManagers` trusting the **server CA/certificate** and checking SAN/hostname.
- The client needs `KeyManagers` presenting the **client private key + certificate**.
- `SSLParameters.setNeedClientAuth(true)` must be **applied before the handshake**.

If the client only has a truststore trusting the server but **lacks a client identity**, mTLS NEED will fail (tested).

### 5.3. WANT/NEED Setters Override Each Other

The `SSLParameters` and `SSLServerSocket` Javadocs describe the two client-auth flags as mutually exclusive states. The fixture includes three checks:

```java
SSLParameters auth = context.getDefaultSSLParameters();
auth.setNeedClientAuth(true);
assert auth.getNeedClientAuth() && !auth.getWantClientAuth();

auth.setWantClientAuth(true);
assert auth.getWantClientAuth() && !auth.getNeedClientAuth();
```

This is a standalone snippet using the same `context`, not code for a complete `main`. **Do not call want after need** in production config and assume the server still enforces mandatory client certificates.

## 6. `SSLContext`: Identity Material and Trust Material

### 6.1. Server Keystore

Use `KeyStore.getInstance("PKCS12")` and `KeyManagerFactory` to load the certificate/private-key entry:

```java
KeyStore store = KeyStore.getInstance("PKCS12");
try (InputStream in = Files.newInputStream(serverPath)) {
    store.load(in, password);
}
KeyManagerFactory keys = KeyManagerFactory.getInstance(
        KeyManagerFactory.getDefaultAlgorithm());
keys.init(store, password);

SSLContext serverContext = SSLContext.getInstance("TLS");
serverContext.init(keys.getKeyManagers(), trustManagers, new SecureRandom());
```

This is a snippet; `serverPath`, `password`, and `trustManagers` must be supplied by the application. For a server authenticating clients, `trustManagers` come from a `TrustManagerFactory` containing **trusted client certificates/CAs**. For one-way HTTPS without NEED, the server can use default trust managers if it does not request peer certs.

### 6.2. Client Truststore Does Not Contain the Server Private Key

`TrustManagerFactory` takes a truststore containing trusted certificates or CA anchors. With the self-signed fixture, the client trusts the exact test cert, not trust-all. In production, trust anchors should be issued/managed via PKI rather than copying the server private key to every client.

### 6.3. Client Keystore for mTLS

An mTLS client has a keystore `client.p12` containing a private key and client cert, loaded into `KeyManagerFactory`; the client calls `SSLContext.init(clientKeyManagers, serverTrustManagers, ...)`. The server verifies the client cert chain through the server's trust manager.

### 6.4. Do Not Equate Certificate Identity with Role

A client cert whose subject DN contains `CN=demo-client` is only a **verified peer identity** under the TLS trust policy. The app must map it to a service account/user principal and then enforce **authorization** on methods/resources. TLS and RBAC/ABAC are two separate layers.

## 7. Applying SSLParameters to the Right Object Before Handshake

### 7.1. SSLServerSocket

```java
SSLServerSocket listener = (SSLServerSocket)
        serverContext.getServerSocketFactory()
            .createServerSocket(0, 5, InetAddress.getByName("127.0.0.1"));

SSLParameters p = listener.getSSLParameters();
p.setProtocols(new String[]{"TLSv1.3", "TLSv1.2"});
p.setNeedClientAuth(true);
listener.setSSLParameters(p);
```

This is a snippet requiring `serverContext` to have **server `KeyManagers` and `TrustManagers` trusting client certs**; otherwise NEED will cause the handshake to fail. `SSLServerSocket` applies the configuration to **subsequently accepted sockets**. Do not think `listener.setSSLParameters(p)` modifies connections accepted earlier.

### 7.2. SSLSocket on the Client Side

```java
SSLParameters client = socket.getSSLParameters();
client.setProtocols(new String[]{"TLSv1.3", "TLSv1.2"});
client.setEndpointIdentificationAlgorithm("HTTPS");
socket.setSSLParameters(client);
socket.startHandshake();
```

This is a snippet requiring an `SSLSocket socket`. When using **low-level `SSLSocket`**, enable **HTTPS endpoint identification** against the target hostname/IP if the socket is used for HTTPS-like validation. Do not confuse trusting a certificate with verifying the target name; they are two distinct requirements.

**Java `HttpClient` HTTPS performs endpoint hostname verification by default**; this snippet is especially relevant when using `SSLSocket`/`SSLEngine` directly instead of a managed HTTP client.

### 7.3. HttpsServer + HttpsConfigurator

When using `com.sun.net.httpserver.HttpsServer`:

```java
server.setHttpsConfigurator(new HttpsConfigurator(sslContext) {
    @Override
    public void configure(HttpsParameters params) {
        SSLParameters policy = getSSLContext().getDefaultSSLParameters();
        policy.setProtocols(new String[]{"TLSv1.3", "TLSv1.2"});
        policy.setNeedClientAuth(true);
        params.setSSLParameters(policy);
    }
});
```

This is a snippet with `HttpsServer server` and an initialized `SSLContext sslContext`; `SSLContext` must have a server `KeyManager` and a server `TrustManager` to verify client certs. **Do not** use `params.setProtocols(...)` or `params.setNeedClientAuth(...)` in new code because direct setters on `HttpsParameters` have been deprecated since JDK 23.

`HttpsConfigurator.configure` is a TLS **connection-level** callback and is not guaranteed to be invoked again for each HTTP request when connections are reused. Protocol/cipher/clientAuth settings belong to the handshake, not parameters that change between requests on the same connection.

### 7.4. SSLEngine and Nonblocking Applications

`SSLEngine` also supports `setSSLParameters` and `setUseClientMode`; it is the TLS state machine API for nonblocking transports. This lesson uses `SSLSocket` to observe the handshake clearly with minimal ceremony; **do not** build a half-implemented `SSLEngine` to handle nonblocking TLS in production.

## 8. Security Properties: Blocking Ciphers/Protocols at the JDK Level

`jdk.tls.disabledAlgorithms` is a JSSE **Java security property** (Oracle/OpenJDK implementation) that can restrict protocols, cipher suites, keys, and signature algorithms. `jdk.certpath.disabledAlgorithms` can restrict algorithms/key sizes when validating certificate chains. Specific settings live in `<java-home>/conf/security/java.security` and may be managed by infrastructure policy.

```java
String disabled = Security.getProperty("jdk.tls.disabledAlgorithms");
System.out.println(disabled);
```

This is a **snippet** whose value varies by JDK/distribution/runtime. Do not hardcode a property string and claim all JDKs are identical.

### Disabled Differs from Not-Enabled

- **Supported:** the provider has an implementation.
- **Not-enabled:** the app/provider has not included it in the default attempted suite set; it can be enabled if policy allows.
- **Disabled:** blocked by security property; passing the name via `setCipherSuites` or `setProtocols` **does not allow the handshake to use that algorithm**.

Do not disable security properties to make an SSL 3.0/TLS 1.0 or RC4 test pass. That goes directly against the Special Note.

### JDK 26 Providers

SunJSSE documentation still lists `TLSv1`/`TLSv1.1` in provider protocol lists, but they are **disabled by default by security constraints**. Reading a "supported" table and concluding "should enable" is wrong. Choose TLS 1.2/1.3 and update real environments.

### System Properties and Precedence

Java has provider-specific properties such as `jdk.tls.client.protocols`, `jdk.tls.server.cipherSuites`, and security properties. Applying explicit `SSLParameters` can affect enabled choices; security constraints must still be respected. Application order and option semantics vary by provider/JDK, so manage configuration in one clear place and test at runtime instead of "guessing" precedence from property names.

### Do Not Hardcode All Cipher Suites Across Every System

In the test fixture, **each scenario intentionally sets a single cipher suite** to prove handshake pass/fail cleanly. Production **should not** lock to a single cipher by default: a verified provider/interoperability policy and the ability to receive TLS security updates via JDK patches are needed.

## 9. Matrix of TLS Behaviors to Test

| Scenario | Server | Client | Expected |
| --- | --- | --- | --- |
| TLS 1.3 succeeds | `TLSv1.3` only, `AES_128_GCM_SHA256` | Same protocol/suite, trusts server | Succeeds |
| TLS 1.2 succeeds | `TLSv1.2` only, `ECDHE_RSA AES_128_GCM_SHA256` | Same protocol/suite | Succeeds |
| WANT missing cert | `wantClientAuth=true` | Trusts server, **no client cert** | Succeeds, no peer principal |
| NEED missing cert | `needClientAuth=true` | No client cert | Fails |
| NEED with cert | Server trusts client cert | Client has keypair/cert and trusts server | Succeeds, peer principal present |
| No protocol overlap | `TLSv1.3` only | `TLSv1.2` only | Fails |
| No cipher suite overlap | `TLSv1.2/C12A` | `TLSv1.2/C12B` | Fails |
| Hostname mismatches SAN | Cert SAN `127.0.0.1`/`localhost` | Expects hostname `wrong.example`, endpoint check on | Fails |
| Consecutive NEED/WANT setters | `setNeed` then `setWant` | Unrelated | Later setter replaces policy |
| Disabled TLS version | Name in supported but blocked by policy | App tries to enable | Policy cannot be bypassed |

**Warning:** Handshake failures do not share a single exception message across all providers; tests should assert **no successful TLS session**, rather than hardcoding an English message from a specific JDK release.

## 10. Safe Test Certificates Using keytool

The test uses two **ephemeral loopback-only** keystores containing no production secrets:

- `server.p12`: RSA 2048, SHA256withRSA, CN=localhost, `SAN=ip:127.0.0.1,dns:localhost`, `EKU=serverAuth`, validity 2 days.
- `client.p12`: RSA 2048, SHA256withRSA, CN=demo-client, `EKU=clientAuth`, validity 2 days.

These are **self-signed test certificates**; the client trusts only the explicitly pinned certificate in an in-memory truststore. **Do not** use trust-all or disable hostname verification.

### Windows PowerShell

Create a **new test directory** and place the Java file below there:

```powershell
$env:TLS_DEMO_PASSWORD = "demo-only-324-not-for-production"

keytool -genkeypair -alias server -keyalg RSA -keysize 2048 -sigalg SHA256withRSA -validity 2 -storetype PKCS12 -keystore server.p12 -storepass $env:TLS_DEMO_PASSWORD -keypass $env:TLS_DEMO_PASSWORD -dname "CN=localhost, OU=Test, O=Demo, L=HCMC, ST=HCMC, C=VN" -ext "SAN=ip:127.0.0.1,dns:localhost" -ext "EKU=serverAuth" -noprompt

keytool -genkeypair -alias client -keyalg RSA -keysize 2048 -sigalg SHA256withRSA -validity 2 -storetype PKCS12 -keystore client.p12 -storepass $env:TLS_DEMO_PASSWORD -keypass $env:TLS_DEMO_PASSWORD -dname "CN=demo-client, OU=Test, O=Demo, L=HCMC, ST=HCMC, C=VN" -ext "EKU=clientAuth" -noprompt

javac --release 17 TlsPolicyMatrixDemo.java
java TlsPolicyMatrixDemo server.p12 client.p12
```

### POSIX Shell (Linux/macOS)

```bash
export TLS_DEMO_PASSWORD='demo-only-324-not-for-production'

keytool -genkeypair -alias server \
  -keyalg RSA -keysize 2048 -sigalg SHA256withRSA \
  -validity 2 -storetype PKCS12 -keystore server.p12 \
  -storepass "$TLS_DEMO_PASSWORD" -keypass "$TLS_DEMO_PASSWORD" \
  -dname "CN=localhost, OU=Test, O=Demo, L=HCMC, ST=HCMC, C=VN" \
  -ext "SAN=ip:127.0.0.1,dns:localhost" -ext "EKU=serverAuth" -noprompt

keytool -genkeypair -alias client \
  -keyalg RSA -keysize 2048 -sigalg SHA256withRSA \
  -validity 2 -storetype PKCS12 -keystore client.p12 \
  -storepass "$TLS_DEMO_PASSWORD" -keypass "$TLS_DEMO_PASSWORD" \
  -dname "CN=demo-client, OU=Test, O=Demo, L=HCMC, ST=HCMC, C=VN" \
  -ext "EKU=clientAuth" -noprompt

javac --release 17 TlsPolicyMatrixDemo.java
java TlsPolicyMatrixDemo server.p12 client.p12
```

**Security:** `keytool -storepass` on the command line and demo environment variables are unsafe for production credentials; use proper secret-management mechanisms/permissions and key management policies. Run `keytool -genkeypair` only in a temporary directory containing no service files. Delete test keystores after testing; do not commit or upload them.

## 11. Complete Java 17+ Example: TLS Protocol/Cipher/Client-Auth Matrix

### 11.1. Purpose and What Was Executed

A single file **`TlsPolicyMatrixDemo.java`** launches **real `SSLSocket` <-> `SSLServerSocket` TLS connections** over `127.0.0.1`. Server and client are configured with `SSLParameters` before the handshake. The server thread reads byte `65` from the client and replies with byte `66` **only after TLS succeeds**, avoiding mistaking cases where the handshake appears finished on one side while the peer actually rejects it.

The fixture includes timeouts, executor cleanup, closing of sockets/streams, and makes no remote connections; the client uses `setEndpointIdentificationAlgorithm("HTTPS")`. All 38 checks must PASS for the program to exit normally. The two `PKCS12` files must be generated beforehand per Section 10.

Results were executed on Windows **OpenJDK 24**, compiled with `javac --release 17`. The suite names `TLS_AES_128_GCM_SHA256`, `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256`, and `TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384` are supported by SunJSSE in the test environment. On another provider/FIPS environment, the test may need suite names matching its actual security profile — **do not enable weak suites just to pass**.

### 11.2. Complete File `TlsPolicyMatrixDemo.java`

```java
import java.io.InputStream;
import java.io.IOException;
import java.net.InetAddress;
import java.net.Socket;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.security.Security;
import java.security.cert.Certificate;
import java.util.Arrays;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLPeerUnverifiedException;
import javax.net.ssl.SSLServerSocket;
import javax.net.ssl.SSLServerSocketFactory;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;
import javax.net.ssl.TrustManagerFactory;

public final class TlsPolicyMatrixDemo {
    private static final String TLS13 = "TLSv1.3";
    private static final String TLS12 = "TLSv1.2";
    private static final String C13 = "TLS_AES_128_GCM_SHA256";
    private static final String C12A = "TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256";
    private static final String C12B = "TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384";

    private enum ClientAuth { NONE, WANT, NEED }
    private record ServerResult(boolean success, String protocol,
                                String cipher, String peerPrincipal) {}
    private record Attempt(boolean success, String protocol, String cipher,
                           String peerPrincipal, boolean need, boolean want,
                           boolean endpointIdentification) {}

    private static KeyStore load(Path path, char[] password) throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(path)) {
            store.load(input, password);
        }
        return store;
    }

    private static TrustManagerFactory trust(Certificate certificate)
            throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        store.load(null, null);
        store.setCertificateEntry("trusted", certificate);
        TrustManagerFactory factory = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        factory.init(store);
        return factory;
    }

    private static SSLContext serverContext(KeyStore serverKeys,
                                            char[] password,
                                            Certificate clientCertificate)
            throws Exception {
        KeyManagerFactory keys = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        keys.init(serverKeys, password);
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(keys.getKeyManagers(),
                clientCertificate == null ? null
                        : trust(clientCertificate).getTrustManagers(),
                new SecureRandom());
        return context;
    }

    private static SSLContext clientContext(Certificate serverCertificate,
                                            KeyStore clientKeys,
                                            char[] password)
            throws Exception {
        KeyManagerFactory keys = null;
        if (clientKeys != null) {
            keys = KeyManagerFactory.getInstance(
                    KeyManagerFactory.getDefaultAlgorithm());
            keys.init(clientKeys, password);
        }
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(keys == null ? null : keys.getKeyManagers(),
                trust(serverCertificate).getTrustManagers(), new SecureRandom());
        return context;
    }

    private static Attempt attempt(SSLContext serverCtx, SSLContext clientCtx,
                                   String[] serverProtocols,
                                   String[] clientProtocols,
                                   String[] serverSuites,
                                   String[] clientSuites,
                                   ClientAuth auth, boolean wrongHostname)
            throws Exception {
        SSLServerSocketFactory listenerFactory = serverCtx.getServerSocketFactory();
        ExecutorService service = Executors.newSingleThreadExecutor();
        try (SSLServerSocket listener = (SSLServerSocket)
                listenerFactory.createServerSocket(0, 5,
                        InetAddress.getByName("127.0.0.1"))) {
            listener.setSoTimeout(4000);
            SSLParameters serverParams = listener.getSSLParameters();
            serverParams.setProtocols(serverProtocols);
            serverParams.setCipherSuites(serverSuites);
            if (auth == ClientAuth.NEED) {
                serverParams.setNeedClientAuth(true);
            } else if (auth == ClientAuth.WANT) {
                serverParams.setWantClientAuth(true);
            } else {
                serverParams.setNeedClientAuth(false);
            }
            listener.setSSLParameters(serverParams);
            boolean need = listener.getNeedClientAuth();
            boolean want = listener.getWantClientAuth();

            Future<ServerResult> pending = service.submit(() -> {
                try (SSLSocket serverSide = (SSLSocket) listener.accept()) {
                    serverSide.setSoTimeout(4000);
                    serverSide.startHandshake();
                    String protocol = serverSide.getSession().getProtocol();
                    String cipher = serverSide.getSession().getCipherSuite();
                    String principal;
                    try {
                        principal = serverSide.getSession()
                                .getPeerPrincipal().getName();
                    } catch (SSLPeerUnverifiedException noClientCert) {
                        principal = "none";
                    }
                    int requestByte = serverSide.getInputStream().read();
                    if (requestByte != 65) {
                        throw new IOException("bad test data");
                    }
                    serverSide.getOutputStream().write(66);
                    serverSide.getOutputStream().flush();
                    return new ServerResult(true, protocol, cipher, principal);
                } catch (IOException ex) {
                    return new ServerResult(false, "", "", "");
                }
            });

            SSLSocketFactory factory = clientCtx.getSocketFactory();
            boolean clientOk = false;
            boolean verifyHost = false;
            String clientProtocol = "";
            String clientCipher = "";
            try {
                SSLSocket client;
                int port = listener.getLocalPort();
                if (wrongHostname) {
                    Socket transport = new Socket("127.0.0.1", port);
                    client = (SSLSocket) factory.createSocket(
                            transport, "wrong.example", port, true);
                } else {
                    client = (SSLSocket) factory.createSocket("127.0.0.1", port);
                }
                try (client) {
                    client.setSoTimeout(4000);
                    SSLParameters params = client.getSSLParameters();
                    params.setProtocols(clientProtocols);
                    params.setCipherSuites(clientSuites);
                    params.setEndpointIdentificationAlgorithm("HTTPS");
                    client.setSSLParameters(params);
                    verifyHost = "HTTPS".equals(client.getSSLParameters()
                            .getEndpointIdentificationAlgorithm());
                    client.startHandshake();
                    clientProtocol = client.getSession().getProtocol();
                    clientCipher = client.getSession().getCipherSuite();
                    client.getOutputStream().write(65);
                    client.getOutputStream().flush();
                    clientOk = client.getInputStream().read() == 66;
                }
            } catch (IOException expectedHandshakeFailure) {
                // A rejection is a normal result in the negative scenarios.
            }

            ServerResult server = pending.get(7, TimeUnit.SECONDS);
            boolean success = clientOk && server.success();
            String negotiatedProtocol = success ? server.protocol() : clientProtocol;
            String negotiatedCipher = success ? server.cipher() : clientCipher;
            return new Attempt(success, negotiatedProtocol, negotiatedCipher,
                    server.peerPrincipal(), need, want, verifyHost);
        } finally {
            service.shutdownNow();
        }
    }

    private static void check(String name, boolean value) {
        if (!value) throw new AssertionError(name);
        System.out.println(name + "=true");
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2)
            throw new IllegalArgumentException("server.p12 client.p12 required");
        String secret = System.getenv("TLS_DEMO_PASSWORD");
        if (secret == null || secret.isBlank())
            throw new IllegalStateException("TLS_DEMO_PASSWORD is required");
        char[] password = secret.toCharArray();
        try {
            KeyStore serverKeys = load(Path.of(args[0]), password);
            KeyStore clientKeys = load(Path.of(args[1]), password);
            Certificate serverCert = serverKeys.getCertificate("server");
            Certificate clientCert = clientKeys.getCertificate("client");
            check("serverPrivateKeyPresent", serverKeys.isKeyEntry("server"));
            check("clientPrivateKeyPresent", clientKeys.isKeyEntry("client"));
            check("serverCertificatePresent", serverCert != null);
            check("clientCertificatePresent", clientCert != null);
            SSLContext serverNormal = serverContext(serverKeys, password, null);
            SSLContext serverWithClientTrust = serverContext(
                    serverKeys, password, clientCert);
            SSLContext clientNoIdentity = clientContext(
                    serverCert, null, password);
            SSLContext clientWithIdentity = clientContext(
                    serverCert, clientKeys, password);
            SSLParameters supported = serverNormal.getSupportedSSLParameters();
            SSLParameters defaults = serverNormal.getDefaultSSLParameters();

            check("tls13Supported",
                    Arrays.asList(supported.getProtocols()).contains(TLS13));
            check("tls12Supported",
                    Arrays.asList(supported.getProtocols()).contains(TLS12));
            check("tls13GcmSuiteSupported",
                    Arrays.asList(supported.getCipherSuites()).contains(C13));
            check("tls12Gcm128SuiteSupported",
                    Arrays.asList(supported.getCipherSuites()).contains(C12A));
            check("tls12Gcm256SuiteSupported",
                    Arrays.asList(supported.getCipherSuites()).contains(C12B));
            check("defaultProtocolsNonempty", defaults.getProtocols().length > 0);
            check("defaultCipherSuitesNonempty", defaults.getCipherSuites().length > 0);
            check("disabledAlgorithmsPolicyPresent",
                    Security.getProperty("jdk.tls.disabledAlgorithms") != null);

            SSLParameters authPolicy = serverNormal.getDefaultSSLParameters();
            authPolicy.setNeedClientAuth(true);
            check("needFlagTrue", authPolicy.getNeedClientAuth());
            check("needClearsWant", !authPolicy.getWantClientAuth());
            authPolicy.setWantClientAuth(true);
            check("wantFlagTrue", authPolicy.getWantClientAuth());
            check("wantClearsNeed", !authPolicy.getNeedClientAuth());
            authPolicy.setNeedClientAuth(true);
            check("needCanBeRestored",
                    authPolicy.getNeedClientAuth() && !authPolicy.getWantClientAuth());

            Attempt v13 = attempt(serverNormal, clientNoIdentity,
                    new String[]{TLS13}, new String[]{TLS13},
                    new String[]{C13}, new String[]{C13},
                    ClientAuth.NONE, false);
            check("tls13HandshakeSuccess", v13.success());
            check("tls13Negotiated", TLS13.equals(v13.protocol()));
            check("tls13GcmCipherNegotiated", C13.equals(v13.cipher()));
            check("tls13ClientNotRequired", !v13.need() && !v13.want());
            check("tls13PeerUnauthenticated", "none".equals(v13.peerPrincipal()));
            check("clientEndpointIdentificationOn", v13.endpointIdentification());

            Attempt v12 = attempt(serverNormal, clientNoIdentity,
                    new String[]{TLS12}, new String[]{TLS12},
                    new String[]{C12A}, new String[]{C12A},
                    ClientAuth.NONE, false);
            check("tls12HandshakeSuccess", v12.success());
            check("tls12Negotiated", TLS12.equals(v12.protocol()));
            check("tls12GcmCipherNegotiated", C12A.equals(v12.cipher()));

            Attempt want = attempt(serverWithClientTrust, clientNoIdentity,
                    new String[]{TLS13}, new String[]{TLS13},
                    new String[]{C13}, new String[]{C13},
                    ClientAuth.WANT, false);
            check("wantWithoutCertificateSucceeds", want.success());
            check("wantFlagOnServer", want.want() && !want.need());
            check("wantPeerAbsent", "none".equals(want.peerPrincipal()));

            Attempt needMissing = attempt(serverWithClientTrust, clientNoIdentity,
                    new String[]{TLS13}, new String[]{TLS13},
                    new String[]{C13}, new String[]{C13},
                    ClientAuth.NEED, false);
            check("needWithoutCertificateRejected", !needMissing.success());
            check("needFlagOnServer", needMissing.need() && !needMissing.want());

            Attempt needVerified = attempt(serverWithClientTrust, clientWithIdentity,
                    new String[]{TLS13}, new String[]{TLS13},
                    new String[]{C13}, new String[]{C13},
                    ClientAuth.NEED, false);
            check("needWithCertificateSucceeds", needVerified.success());
            check("needClientPrincipalVerified",
                    needVerified.peerPrincipal().contains("CN=demo-client"));
            check("needProtocolTls13", TLS13.equals(needVerified.protocol()));

            Attempt noSharedProtocol = attempt(serverNormal, clientNoIdentity,
                    new String[]{TLS13}, new String[]{TLS12},
                    new String[]{C13, C12A}, new String[]{C13, C12A},
                    ClientAuth.NONE, false);
            check("noSharedProtocolRejected", !noSharedProtocol.success());

            Attempt noSharedCipher = attempt(serverNormal, clientNoIdentity,
                    new String[]{TLS12}, new String[]{TLS12},
                    new String[]{C12A}, new String[]{C12B},
                    ClientAuth.NONE, false);
            check("noSharedCipherRejected", !noSharedCipher.success());

            Attempt badHostname = attempt(serverNormal, clientNoIdentity,
                    new String[]{TLS13}, new String[]{TLS13},
                    new String[]{C13}, new String[]{C13},
                    ClientAuth.NONE, true);
            check("wrongHostnameRejected", !badHostname.success());
            check("hostnameVerificationStayedOn",
                    badHostname.endpointIdentification());
        } finally {
            Arrays.fill(password, '\0');
        }
    }
}
```

### 11.3. Compile and Run Commands

```bash
javac --release 17 TlsPolicyMatrixDemo.java
java TlsPolicyMatrixDemo server.p12 client.p12
```

`TLS_DEMO_PASSWORD` must match the password used to create the test keystores with `keytool`. The code uses `System.getenv` for a test-only password: even though the `char[]` copy is cleared via `Arrays.fill`, the Java `String` from the environment cannot be completely erased; do not treat this as a production secret manager.

### 11.4. Exact Stdout on OpenJDK 24

```text
serverPrivateKeyPresent=true
clientPrivateKeyPresent=true
serverCertificatePresent=true
clientCertificatePresent=true
tls13Supported=true
tls12Supported=true
tls13GcmSuiteSupported=true
tls12Gcm128SuiteSupported=true
tls12Gcm256SuiteSupported=true
defaultProtocolsNonempty=true
defaultCipherSuitesNonempty=true
disabledAlgorithmsPolicyPresent=true
needFlagTrue=true
needClearsWant=true
wantFlagTrue=true
wantClearsNeed=true
needCanBeRestored=true
tls13HandshakeSuccess=true
tls13Negotiated=true
tls13GcmCipherNegotiated=true
tls13ClientNotRequired=true
tls13PeerUnauthenticated=true
clientEndpointIdentificationOn=true
tls12HandshakeSuccess=true
tls12Negotiated=true
tls12GcmCipherNegotiated=true
wantWithoutCertificateSucceeds=true
wantFlagOnServer=true
wantPeerAbsent=true
needWithoutCertificateRejected=true
needFlagOnServer=true
needWithCertificateSucceeds=true
needClientPrincipalVerified=true
needProtocolTls13=true
noSharedProtocolRejected=true
noSharedCipherRejected=true
wrongHostnameRejected=true
hostnameVerificationStayedOn=true
```

**38/38 checks PASS.** Each line is printed through `check(name, value)`, throwing `AssertionError` if any condition is false. No simulated results are used; these are actual logs from TLS connections on OpenJDK 24. Cipher suite names are fixed in the **SunJSSE fixture** and are not guaranteed to be supported by every JSSE provider.

### 11.5. Explaining Results by Group

| Group | Assertions | Conclusion |
| --- | --- | --- |
| Identity materials | `serverPrivateKeyPresent`, `clientPrivateKeyPresent`, `serverCertificatePresent`, `clientCertificatePresent` | Both test PKCS12 keystores are valid |
| Runtime metadata | `tls13Supported`, `tls12Supported`, `tls13GcmSuiteSupported`, `tls12Gcm128SuiteSupported`, `tls12Gcm256SuiteSupported` | SunJSSE supports the tested protocol/suite names |
| Default & security policy | `defaultProtocolsNonempty`, `defaultCipherSuitesNonempty`, `disabledAlgorithmsPolicyPresent` | Defaults and `disabledAlgorithms` property are present |
| Setter semantics | `needFlagTrue`, `needClearsWant`, `wantFlagTrue`, `wantClearsNeed`, `needCanBeRestored` | NEED and WANT are not two independent booleans |
| TLS 1.3 | `tls13HandshakeSuccess`, `tls13Negotiated`, `tls13GcmCipherNegotiated` | Real TLS 1.3/AES-GCM handshake succeeded |
| TLS 1.3 server-auth | `tls13ClientNotRequired`, `tls13PeerUnauthenticated`, `clientEndpointIdentificationOn` | Client cert not required, but client checks hostname |
| TLS 1.2 | `tls12HandshakeSuccess`, `tls12Negotiated`, `tls12GcmCipherNegotiated` | Real TLS 1.2/ECDHE_RSA AES-GCM handshake succeeded |
| WANT client cert | `wantWithoutCertificateSucceeds`, `wantFlagOnServer`, `wantPeerAbsent` | Client without cert can still complete handshake |
| NEED client cert | `needWithoutCertificateRejected`, `needFlagOnServer` | Missing client cert causes failure |
| NEED + trusted client | `needWithCertificateSucceeds`, `needClientPrincipalVerified`, `needProtocolTls13` | mTLS verified client certificate and connected successfully |
| No overlap | `noSharedProtocolRejected`, `noSharedCipherRejected` | Both protocol mismatch and suite mismatch fail |
| Hostname mismatch | `wrongHostnameRejected`, `hostnameVerificationStayedOn` | Client rejects mismatched SAN without disabling endpoint check |

### 11.6. How Testing Avoids False Conclusions

In TLS 1.3, some client-auth errors may be reported to the client **after** the point where one side considers `startHandshake()` complete. The fixture exchanges bytes `65`/`66` between both sides and marks success only when **both server and client** have actually exchanged data and finished. This avoids turning "client did not throw immediately at `startHandshake`" into a false positive.

The wrong-hostname case uses a layered `SSLSocket` with real transport to `127.0.0.1` but an expected identity name of `wrong.example`. The test certificate does not contain that SAN, so the client is rejected **without turning off HTTPS endpoint identification**.

Each attempt creates a local server socket, uses an ephemeral port, timeouts, and an executor; sockets are closed and the executor is shut down. Exceptions caught in negative tests are expected; assertions still verify that the connection **did not** succeed.

### 11.7. Fixture Limitations

- Self-signed certificates generated in the test; does not test public CA chains, OCSP/CRL, or expiry/rotation.
- Tested on OpenJDK 24 SunJSSE; another JDK/FIPS provider may have different suites/`disabledAlgorithms` policies.
- TLS 1.3 and TLS 1.2 use single-suite allowlists **for illustration**, not as advice to freeze a production cipher list.
- Does not test TLS renegotiation, 0-RTT, session resumption, TLS exporters, ALPN, SNI-specific multi-tenancy, heavy TCP load, DTLS, or QUIC.
- Does not implement web auth; mTLS only verifies the peer certificate.
- Does not implement production private key storage, HSM, PKCS#11, or in-process certificate reloading.
- Does not attempt to enable weak protocols; does not modify security properties.

## 12. Troubleshooting Failed TLS Handshakes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `protocol_version` or `handshake_failure` | No common protocol | Compare enabled protocols on **both ends** |
| `no cipher suites in common` | No shared suite or suite is disabled | Check suites/protocols/provider/security policy |
| `PKIX path building failed` | Peer cert is untrusted | Fix CA/truststore chain, do not trust-all |
| `No subject alternative names matching...` | Hostname/IP does not match SAN | Issue cert with SAN matching URL, do not bypass |
| `certificate_required` | Server NEED, client has no cert | Client `KeyManager`/private key/cert |
| `bad_certificate` / `unknown_ca` | Peer cert rejected by trust policy | Check chain/EKU/issuer/validity |
| WANT still has no peer principal | Client did not send a cert | Valid outcome under WANT |
| NEED with missing cert still reaches HTTP | Flag not applied or TLS terminated upstream | Verify `SSLParameters` and TLS boundary |
| mTLS succeeds but API returns 403 | TLS succeeded, app authZ rejected | Check principal mapping/roles |
| TLS 1.3 succeeds, TLS 1.2 fails | Server TLS 1.2 suite/cert/key constraints | Test approved TLS 1.2-specific suites |
| TLS 1.2 succeeds, TLS 1.3 fails | Client profile, signature algorithms, suite mismatch | Check provider and TLS 1.3 support |
| `getSupportedCipherSuites` lists suite but handshake fails | Supported does not mean enabled/allowed | Check `disabledAlgorithms` and actual negotiated |
| One side reports success, other side closes | TLS alert after a handshake phase | Exchange two-way data, inspect logs |
| Port connects but HTTPS does not respond | TLS handshake failed before HTTP | Trace TLS trust/protocol/cert, not just HTTP 500 |
| After JDK upgrade, ciphers change | Security defaults changed | Regression test on target JDK/provider |

**Do not hardcode exception messages to determine "client missing cert"** in production; mTLS fails for multiple reasons. Use JSSE diagnostics in isolated tests, e.g., `-Djavax.net.debug=ssl:handshake`, but note that logs can contain certificate metadata; do not enable sensitive details on production traffic.

## 13. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Calling `SSLContext.getInstance("TLS")` and thinking TLS config is done | Missing key/trust managers and per-socket parameters | Initialize context properly, apply `SSLParameters` |
| Treating `getSupportedSSLParameters` as a security allowlist | May include legacy/disabled choices | Check defaults and security policy |
| Setting `setProtocols` only on the client | Server may lack a common protocol | Test both endpoints |
| Enabling TLSv1.0/TLSv1.1 to fix handshakes | Lowers security baseline | Upgrade client, keep TLS 1.2/1.3 |
| Treating TLS 1.3 suite names like TLS 1.2 | Wrong authentication/key-exchange semantics | Distinguish per TLS 1.3 RFC |
| Using a TLS 1.2 cipher suite for TLS 1.3-only | No compatible common suite | Align profile with TLS version |
| Hardcoding a cipher suite unsupported by provider | Handshake fails/`IllegalArgumentException` | Check supported and run real tests |
| Disabling `jdk.tls.disabledAlgorithms` | Re-enables weak crypto | Keep JDK security policy |
| Treating WANT as mandatory client certificate | WANT allows missing client cert | Use NEED if mandatory |
| Calling `setWant` after `setNeed` and thinking NEED remains true | Mutually exclusive flags | Choose one policy |
| NEED when server does not trust client cert | Handshake fails | Appropriate server `TrustManagerFactory` |
| Client only has truststore without private key | Cannot present client cert | Client `KeyManagerFactory` |
| Server lacks `PrivateKeyEntry` | Cannot authenticate server | Keystore with private key + cert chain |
| Turning off hostname verification for self-signed tests | Vulnerable to MITM | Proper SAN and explicit test cert trust |
| Trust-all `X509TrustManager` | Trusts any attacker certificate | Trust CA/cert per policy |
| Treating verified peer DN as admin privilege | No authorization binding | App principal mapping + authZ |
| Using low-level `SSLSocket` without endpoint identification | Trusted chain still accepts wrong host | `setEndpointIdentificationAlgorithm("HTTPS")` |
| Treating client `startHandshake` as success even if server rejected | TLS alerts can arrive in a later phase | Verify handshake and I/O on both sides |
| Checking only the requested suite name | Does not show negotiated suite | `SSLSession.getCipherSuite()` |
| Logging private keys/passwords/full cert chains | Secret exposure | Sanitized metrics/logging |
| Replacing PKCS12 file and thinking `SSLContext` hot-reloads | Key material was initialized separately | Certificate rotation strategy |
| Using deprecated `HttpsParameters` setters | Legacy API | Use `SSLParameters`/`setSSLParameters` |
| Binding TLS test server on all interfaces | Exposes local service | Bind `127.0.0.1` |
| Testing TLS only, forgetting body/auth/rate limits | TLS does not protect HTTP business layer | Multi-layer security policies |

## 14. Security Checklist for Real TLS Configuration

1. Identify where TLS terminates: application, gateway, load balancer, or service mesh.
2. Choose `TLSv1.3`/`TLSv1.2` per policy; do not re-enable SSLv3/TLS 1.0/1.1.
3. Use an `SSLContext` initialized explicitly with identity/trust managers, not invisible configuration.
4. Verify `getDefaultSSLParameters` and `getSupportedSSLParameters` on the real JDK/provider.
5. Configure `SSLParameters.setProtocols` and, if needed, `setCipherSuites`, avoiding suite names from old tutorials.
6. Do not bypass `jdk.tls.disabledAlgorithms`/`jdk.certpath.disabledAlgorithms`.
7. Ensure server certificates have accurate hostname/IP SANs and appropriate EKU/certificate profiles.
8. Client verifies both the cert chain **and** endpoint identity.
9. Choose NONE/WANT/NEED client authentication per business contract.
10. If NEED, server has `TrustManagers` trusting the right client CA/certs, and client has `KeyManagers` with private key/cert.
11. App enforces separate business permissions even after TLS peer identity is verified.
12. Ensure `SSLParameters` are applied **before** handshake; disallow requests over connections not conforming to TLS policy.
13. After handshake, read `SSLSession.getProtocol/getCipherSuite` to observe actual values.
14. Test both success and failure: version mismatch, suite mismatch, missing cert, broken trust, wrong SAN.
15. Control timeouts, memory, thread pools, max body, max connections, and slow clients.
16. Do not log secrets or detailed TLS debug logs on production traffic.
17. Maintain keystore/secret manager permissions and certificate renewal/rotation/revocation policies.
18. Retest after JDK patches, security provider changes, FIPS mode changes, and gateway updates.

## 15. Practice Exercises

**Exercise 1 — Supported vs enabled:** Print `getSupportedSSLParameters().getProtocols()` and `getDefaultSSLParameters().getProtocols()`. Compare them; explain why `supported` is insufficient to conclude `usable`.

**Exercise 2 — TLSv1.3 only:** In a scenario, set server/client to `TLSv1.3` only and `TLS_AES_128_GCM_SHA256`. After the handshake, verify `SSLSession.getProtocol`/`getCipherSuite`.

**Exercise 3 — TLSv1.2 only:** Use `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256`; verify cipher and protocol. Do not use a TLS 1.3 suite in a TLS 1.2-only scenario.

**Exercise 4 — Protocol mismatch:** Server allows `TLSv1.3` only, client allows `TLSv1.2` only, even with suites supported for both versions. Explain why no TLS session is established.

**Exercise 5 — Cipher mismatch:** Keep `TLSv1.2` on both sides, but give the server an AES-128-GCM suite only and the client an AES-256-GCM suite only; verify handshake fails due to no common suite.

**Exercise 6 — WANT client cert:** Server has a `TrustManager` trusting the test cert and calls `setWantClientAuth(true)`; client supplies no cert. Why is a TLS session still established while `getPeerPrincipal` has no identity?

**Exercise 7 — NEED client cert:** Switch to `setNeedClientAuth(true)` and try a client without a keypair. Define the expected failure without hardcoding exception messages.

**Exercise 8 — NEED with certificate:** Give the client a `KeyManagerFactory` from `client.p12`, and have the server trust `clientCert`; verify the peer principal. Then add a separate authorization step.

**Exercise 9 — Hostname:** Keep transport connecting to `127.0.0.1` but expect identity `wrong.example`; client uses `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` and must reject the mismatched SAN cert.

**Exercise 10 — Cipher suites and providers:** Run the same fixture on another JDK; list supported suites, compare defaults and security properties. Do not enable weak suites to force identical output.

**Exercise 11 — HttpsConfigurator:** Move the `SSLParameters` profile into `HttpsServer.setHttpsConfigurator`. Avoid deprecated direct setters on `HttpsParameters`. Test a real HTTPS endpoint using `HttpClient` with proper trust.

**Exercise 12 — Production profile:** Write a test plan covering mTLS/one-way + certificate rotation + revocation + permission mapping + gateway TLS termination; distinguish transport-level and application-level checks.

## 16. Self-Check Questions

**1. How does `SSLContext` differ from `SSLParameters`?** Context holds TLS state and key/trust managers; Parameters selects protocols/ciphers/client-auth for an endpoint/connection.

**2. Does `getSupportedSSLParameters` show currently negotiated suites?** No; to see negotiated values, use `SSLSession` after the handshake.

**3. Is `getDefaultSSLParameters` immutable across JDK releases?** No, it depends on the provider/version/security policy.

**4. Do TLSv1.3 and TLSv1.2 use the same suite naming style?** Not entirely; TLS 1.3 suites do not include key exchange/authentication in their names like TLS 1.2.

**5. Is `TLS_AES_128_GCM_SHA256` a TLS 1.3 or TLS 1.2 suite in the fixture?** TLS 1.3.

**6. What is `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256` an example of?** TLS 1.2, ECDHE RSA authentication, AES-GCM.

**7. Can app setters override `jdk.tls.disabledAlgorithms`?** No, policy still blocks the handshake.

**8. Without a common protocol, can a TLS session be created?** No, the handshake fails.

**9. What happens if there is no common cipher suite?** The handshake fails even when a common protocol exists.

**10. Does `setWantClientAuth(true)` require a client cert?** No.

**11. What does `setNeedClientAuth(true)` require?** The client must present a trusted cert, and the server must have the proper trust policy.

**12. What happens when `setWantClientAuth(true)` is called after `setNeedClientAuth(true)`?** Want replaces the need state, so client cert is no longer mandatory.

**13. Does an mTLS server need a `TrustManager`?** Yes, to verify the client cert chain.

**14. Does an mTLS client need a `KeyManager`?** Yes, if it must present a private key/cert identity.

**15. Client trusts server cert, but SAN is wrong — result?** HTTPS endpoint verification must reject it.

**16. Does low-level `SSLSocket` check HTTPS hostname by default?** Do not assume so; set the appropriate endpoint identification algorithm.

**17. Does `SSLSession.getProtocol()` return HTTP/2 or TLSv1.3?** The TLS version, e.g., `TLSv1.3`.

**18. Is an mTLS peer CN automatically an admin role?** No, application authorization is still required.

**19. Does a failed TLS handshake return HTTP 401?** Usually no HTTP response exists yet.

**20. Is passing the 38 checks enough to certify production-readiness?** No; it only verifies the fixture scenarios on the tested JDK/provider.

## Authoritative Current Sources

- [Oracle Java SE 26 — SSLParameters](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLParameters.html): `get/setProtocols`, `get/setCipherSuites`, need/want `clientAuth`, endpoint identification.
- [Oracle Java SE 26 — SSLContext](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLContext.html): `getDefaultSSLParameters`, `getSupportedSSLParameters`, key/trust managers and `init`.
- [Oracle Java SE 26 — SSLSocket](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLSocket.html): `setSSLParameters`, `startHandshake`, `SSLSession`.
- [Oracle Java SE 26 — SSLServerSocket](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLServerSocket.html): `SSLParameters` for accepted sockets, want/need semantics.
- [Oracle Java SE 26 — SSLSession](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLSession.html): negotiated protocol/cipher/peer principal.
- [Oracle Java SE 26 — SSLEngine](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLEngine.html): nonblocking TLS engine and parameters.
- [Oracle Java SE 26 — HttpsConfigurator](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpsConfigurator.html): TLS connection configuration.
- [Oracle Java SE 26 — HttpsParameters](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpsParameters.html): `setSSLParameters`, deprecated direct setters.
- [Oracle Java SE 26 — Deprecated List](https://docs.oracle.com/en/java/javase/26/docs/api/deprecated-list.html): `HttpsParameters` direct setters deprecated since 23.
- [Oracle Java SE 26 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/26/security/java-secure-socket-extension-jsse-reference-guide.html): security properties, TLS interoperability, client cert.
- [Oracle Java SE 26 — JDK Providers](https://docs.oracle.com/en/java/javase/26/security/oracle-providers.html): SunJSSE supported protocols/suites, enabled/disabled policy.
- [Oracle Java SE 26 — KeyStore](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/KeyStore.html): PKCS12 private keys and trusted certificates.
- [Oracle Java SE 26 — KeyManagerFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/KeyManagerFactory.html): endpoint identity.
- [Oracle Java SE 26 — TrustManagerFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html): peer certificate validation.
- [Oracle Java SE 26 — keytool](https://docs.oracle.com/en/java/javase/26/docs/specs/man/keytool.html): creating test certificates.
- [IETF RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): version/cipher suite/handshake rules.
- [IETF RFC 5246 — TLS 1.2](https://www.rfc-editor.org/rfc/rfc5246): TLS 1.2 legacy specification used for understanding interop; **not** recommending TLS 1.0/1.1 protocols.

**Key takeaway:** In current Java, configure `SSLParameters.setProtocols`, `setCipherSuites`, and **one** of `setWantClientAuth`/`setNeedClientAuth`, apply them to the socket/engine/configurator **before the handshake**, and verify the outcome via `SSLSession`. `Supported` does not mean `enabled`; `jdk.tls.disabledAlgorithms` can block algorithms even when enabled by the app. **WANT** does not require a mandatory cert; **NEED** requires both a client private key/cert **and** proper server trust. The client must trust the server certificate and check hostname/SAN. Do not use deprecated TLS/HTTPS APIs or disable security checks just to make a connection succeed. The exercise used 38 real checks over JSSE sockets and JDK 17+-compatible code.
