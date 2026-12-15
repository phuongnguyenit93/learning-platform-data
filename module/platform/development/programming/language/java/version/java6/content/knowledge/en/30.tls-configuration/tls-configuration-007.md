# Trust Manager, Key Manager, and Certificate Configuration Roles in TLS (Java 17+)

## 1. Objectives and Mental Model

TLS does more than encrypt bytes: a secure connection must also authenticate **who you are connecting to**. In Java Secure Socket Extension (**JSSE**), two similarly named components answer two completely different questions:

- **`KeyManager`: "Which identity do I present?"** Selects the certificate chain and private key of **this Java process** to participate in the TLS handshake.
- **`TrustManager`: "Do I trust the peer's identity?"** Checks whether the **peer's** certificate chain is trusted according to trust anchors/policies.

Two factories, **`KeyManagerFactory`** and **`TrustManagerFactory`**, create the corresponding managers from `KeyStore`/trust material. `SSLContext` uses them to construct TLS sockets/engines; `SSLParameters` adds connection-specific decisions such as endpoint hostname verification or client authentication. These are standard APIs still supported in Java 17, 21, and modern JDKs; do not use legacy trust-all approaches, TLS 1.0, or weak certificates.

**After this lesson, you can:** distinguish keystores from truststores, configure server-authenticated TLS/mTLS, use PKCS#12 with `keytool`, enable hostname verification on raw `SSLSocket`, read and verify certificate errors, test real Java TLS clients/servers, and design safe rotation/authorization.

## 2. KeyManager and TrustManager: Never Swap Their Roles

| Question | What Does the Java Side Do? | Component | Material Typically Required |
| --- | --- | --- | --- |
| How does the **server prove it is the server**? | Selects server certificate and uses matching private key in handshake. | `KeyManager`, usually `X509KeyManager`. | Server identity keystore with `PrivateKeyEntry` and certificate chain. |
| How does the **client trust the right server**? | Validates server certificate/path to trusted CA/anchor, then checks server name. | `TrustManager`/`X509TrustManager` and endpoint identification. | Client truststore or trusted default trust; SAN matching hostname/IP. |
| How does the **client prove its identity in mTLS**? | Selects client certificate and private key when requested by server. | Client `KeyManager`. | Client identity keystore, private key, and client cert chain. |
| How does the **server trust the client certificate** in mTLS? | Requests client certificate, then verifies chain/purpose. | Server `TrustManager` + `needClientAuth`. | Server truststore containing the CA/anchor issuing client certs. |
| Which resources may an authenticated client read/modify? | Enforces business authorization per identity/tenant/role. | Application/gateway logic. | Principal, SAN/issuer, policy, and protected resources. |

**`KeyManager` is not responsible for trusting peer certificates.** **`TrustManager` does not supply a private key to prove your own identity.** An mTLS endpoint usually needs **both**, whereas a typical HTTPS client only needs a trust manager to verify the server and **does not necessarily have a client certificate**.

### 2.1. One-Way HTTPS/TLS (Server Authentication)

```text
HTTPS client                                     HTTPS server
+----------------------------+                   +---------------------------+
| TrustManager               |                   | KeyManager                |
| Trusts selected CA/anchor  |                   | Server private key        |
| Checks server cert chain   |                   | Server certificate chain  |
| Checks hostname/IP via     |                   +---------------------------+
| endpoint identification    |                               |
+----------------------------+                               |
              | ------ ClientHello / TLS negotiation ------->|
              |<----- server certificate + proof of key -----|
              |  verify chain/validity/policy/SAN             |
              |<======= encrypted, authenticated traffic ====>|
```

In public HTTPS, a Java client typically relies on the default truststore/provider. The client **never needs to possess the server's private key**, and the server **never sends its private key over the network**.

### 2.2. Mutual TLS (mTLS)

```text
mTLS client                                          mTLS server
  KeyManager: client identity                         KeyManager: server identity
  TrustManager: server CA/anchor                       TrustManager: client CA/anchor
          |                                                    |
          |------------- ClientHello ------------------------->|
          |<------------ server certificate + proof ----------|
          | Verify chain + server hostname                     |
          |<------------ CertificateRequest ------------------|
          |------------- client certificate + proof ---------->|
          |                                 Verify client cert |
          |<========== encrypted connection =================>|
          | Application authorization remains necessary        |
```

mTLS simultaneously requires: the client has an identity and private key, the server has an identity and private key, both sides trust each other's issuer/anchor, and **the server actually enables client authentication**, e.g., `SSLServerSocket.setNeedClientAuth(true)`. Creating a server trust manager alone **does not** automatically enforce mandatory mTLS.

## 3. X.509 Certificates, Private Keys, and Trust Anchors

An **X.509 certificate** contains a public key, subject, issuer, validity period (`NotBefore`/`NotAfter`), extensions such as **Subject Alternative Name (SAN)**, Extended Key Usage (EKU), Key Usage, Basic Constraints, and the issuer's signature. It **does not** contain the private key. The private key must stay confidential at the endpoint owning that identity.

An **identity keystore** typically has this structure:

```text
server.p12
  alias = server
  entry type = PrivateKeyEntry
  private key = confidential
  certificate chain = server leaf + optional intermediates
```

A **truststore** typically has this structure:

```text
client-trust.p12
  alias = trusted-server-ca
  entry type = trustedCertEntry
  public certificate = trusted CA/anchor (or explicit test leaf)
  private key = NONE
```

`KeyStore` is an abstract API; a `PKCS12 (.p12)` file can contain private key entries, trusted cert entries, and provider-supported entries. **The filename does not determine the role** — passing a store to `KeyManagerFactory` vs. `TrustManagerFactory` and the entry type determine how JSSE uses it. Although both kinds of material can technically live in one store, operational best practice separates identity and trust to reduce privilege, prevent key mix-ups, and simplify rotation.

### 3.1. Dangerous Misconceptions

- **Importing `client.crt` into a truststore does not create a client identity**: a certificate is public material with no matching private key.
- **Exporting `server-cert.pem` does not export the private key**: `keytool -exportcert` exports only the public certificate.
- **Having a keystore with the server key does not mean the client trusts the server**: the client side needs its own chain/trust anchors.
- **Having the client's CA in the truststore does not mean the server requires a client cert**: client authentication must be enabled.
- **A trusted certificate chain does not mean the hostname/IP matches**: endpoint identification is required.
- **A successful mTLS handshake does not mean every client has equal permissions**: authorization mapping is still required.

### 3.2. Self-Signed Leaf in Labs vs. Production CAs

For a deterministic demo, you can generate self-signed **server leaf** and **client leaf** certificates, then import the server's public cert into the client truststore and the client's into the server truststore. Each side then trusts that specific certificate, which suffices for learning. **Never default to this leaf-pinning style in production**: certificate rotation, multi-tenant authorization, and CA policy become hard to manage.

In production, use managed CAs/PKI, issuance with accurate SAN/EKU, full certificate chains including intermediates, trust anchors with clear lifecycles, revocation/expiry monitoring, least privilege, and secret storage/HSMs when needed.

## 4. JSSE Classes and How They Wire Together

### 4.1. KeyManagerFactory and X509KeyManager

`KeyManagerFactory` reads identity material (private key + chain). With Java 17+:

```java
KeyManagerFactory kmf = KeyManagerFactory.getInstance(
        KeyManagerFactory.getDefaultAlgorithm());
kmf.init(identityKeyStore, identityPassword);

KeyManager[] keyManagers = kmf.getKeyManagers();
```

**Snippet:** `identityKeyStore` is a loaded `KeyStore`, `identityPassword` is the `char[]` for the key entry. `getDefaultAlgorithm()` selects the default algorithm per Java provider/security properties instead of hardcoding a provider name. `X509KeyManager` chooses the server/client alias, certificate chain, and matching private key; `X509ExtendedKeyManager` extends selection with `SSLSocket`/`SSLEngine` context, useful when SNI and multiple aliases require deliberate handling.

A keystore with multiple `PrivateKeyEntry` entries can serve multiple domains/tenants, but **never assume the first alias will be selected**. Key type, certificate issuer, signature schemes, TLS handshake context, and SNI all influence selection. Test that the right certificate is presented for each hostname.

### 4.2. TrustManagerFactory and X509TrustManager

`TrustManagerFactory` initializes trust policy from a truststore/trusted cert entries:

```java
TrustManagerFactory tmf = TrustManagerFactory.getInstance(
        TrustManagerFactory.getDefaultAlgorithm());
tmf.init(trustStore);

TrustManager[] trustManagers = tmf.getTrustManagers();
```

**Snippet:** `trustStore` is loaded and contains trust anchors; `X509TrustManager` validates server/client chains via `checkServerTrusted(...)`, `checkClientTrusted(...)`, and `getAcceptedIssuers()`. `X509ExtendedTrustManager` adds verification within the TLS `Socket`/`SSLEngine` context, which is especially important for endpoint identity and algorithm constraints.

The trust manager validates the **peer** and never sends the application's own private key. Never replace it with a custom manager having empty `checkServerTrusted` or `checkClientTrusted` methods: that is **trust-all**, inviting man-in-the-middle attacks and spoofing.

### 4.3. SSLContext

`SSLContext` wires the managers and secure random together:

```java
SSLContext context = SSLContext.getInstance("TLS");
context.init(keyManagers, trustManagers, new SecureRandom());
```

`SSLContext` creates `SSLSocketFactory`, `SSLServerSocketFactory`, or `SSLEngine`; the TLS protocol is negotiated from versions/algorithms permitted by the provider/JDK/policy. In modern Java, secure operation centers on **TLS 1.2 and TLS 1.3** — never enable SSLv3/TLS 1.0/1.1 or disabled cipher suites just to clear errors.

`SSLContext.init(null, null, ...)` uses provider defaults, **not a universal trust-all configuration**. Do not assume every OS ships the same root CAs: Java truststores, vendor providers, container images, and system properties can differ.

### 4.4. SSLParameters and Endpoint Verification

A chain may have a valid CA, yet the certificate belongs to `files.example.com`, not `payments.example.com`. A client connecting to the latter **must still reject it**. With raw `SSLSocket` in client mode, enable name verification:

```java
SSLParameters params = client.getSSLParameters();
params.setEndpointIdentificationAlgorithm("HTTPS");
client.setSSLParameters(params);
client.startHandshake();
```

This is a snippet with an already-created `SSLSocket client`; order matters: configure before the handshake. `SSLParameters` also supports protocols, cipher suites, SNI, algorithm constraints, and client-auth flags. For normal HTTPS using Java `HttpClient`/`HttpsURLConnection`, endpoint verification is part of the HTTP/TLS stack; **never disable it to bypass certificate errors**.

### 4.5. SSLServerSocket and SSLSession

A TLS server enables mandatory mTLS with:

```java
SSLServerSocket server = /* initialized TLS server socket */;
server.setNeedClientAuth(true); // Require valid client certificate
```

**Snippet:** full code initializes the server socket via `serverContext.getServerSocketFactory()`. Difference:
- `setWantClientAuth(true)`: server **requests** a client cert; connection may proceed if the client supplies none.
- `setNeedClientAuth(true)`: server **requires** client auth; missing a valid identity/certificate causes the handshake to fail.

After the handshake, `SSLSession.getPeerPrincipal()`/`getPeerCertificates()` can provide the TLS-authenticated identity. The application must still map that identity to access rights for the right tenant/resource; never trust a self-asserted `X-Client-Cert` HTTP header from an untrusted proxy as proof of mTLS.

## 5. Trust Chain, Hostname/SAN, EKU, and Certificate Validation

### 5.1. Trust Chain != Endpoint Name

A certificate signed by a trusted CA whose SAN lists only `files.example.com` **must not be allowed** to authenticate `payments.example.com`. When a client connects using the **IP literal** `127.0.0.1`, the certificate must carry an **`IP Address:127.0.0.1`** SAN, not merely `CN=localhost`.

The lab uses:

```text
Server subject: CN=localhost
SAN:
  DNS:localhost
  IP Address:127.0.0.1
Extended Key Usage: serverAuth

Client subject: CN=demo-client
Extended Key Usage: clientAuth
```

**SNI** helps the server pick a certificate when hosting multiple names on one endpoint; SNI does not replace hostname verification and does not itself authenticate the caller. Use `X509ExtendedKeyManager` when alias selection requires complex context rules; never write custom code that bypasses certificate usage checks.

### 5.2. Validity, Purpose, and Cryptographic Policy

During validation:
- Check certificate validity dates; wrong NTP/system clocks can render a certificate `not yet valid` or `expired`.
- EKU `serverAuth`/`clientAuth` must fit the role.
- Key Usage and Basic Constraints/CA flags must match.
- The chain must lead to an intended trust anchor per policy; missing intermediates can cause `PKIX path building failed`.
- Disabled algorithms/weak key sizes may be rejected by the provider/JDK even if the anchor was imported.
- Online revocation via CRL/OCSP **must not be assumed to happen automatically in every environment**; if compliance requires it, configure `PKIX` revocation checkers/CRL/OCSP per provider and policy, and test network failures/timeouts/unavailable responders.

### 5.3. Default Truststore vs. Explicit Truststore

For public HTTPS, clients typically rely on default trust material managed by the JVM/provider. To inspect defaults via the factory:

```java
TrustManagerFactory factory = TrustManagerFactory.getInstance(
        TrustManagerFactory.getDefaultAlgorithm());
factory.init((KeyStore) null);
TrustManager[] defaults = factory.getTrustManagers();
```

**Snippet:** passing `null` asks the provider for **default trust material**, which does not mean trusting every certificate. Common related properties:
- `javax.net.ssl.trustStore`, `javax.net.ssl.trustStorePassword`, `javax.net.ssl.trustStoreType`.
- `javax.net.ssl.keyStore`, `javax.net.ssl.keyStorePassword`, `javax.net.ssl.keyStoreType`.

**Global system properties affect the JVM process** and can impact multiple clients. With multiple upstreams or private CAs, prefer creating a dedicated `SSLContext` per client/service when the framework supports it. Updating a truststore file on disk **does not make already-created `SSLContext` instances reload it**; controlled lifecycle reloading and tested rollouts are needed.

## 6. Certificate Matrix for Three Scenarios

| Scenario | Client KeyManager | Client TrustManager | Server KeyManager | Server TrustManager |
| --- | --- | --- | --- | --- |
| Public HTTPS server auth | Usually no client identity needed. | Trusts server CA and checks SAN hostname. | Presents server private key/cert chain. | Not used to verify client certs unless mTLS is requested. |
| Private server HTTPS with private CA | Not needed unless mTLS. | Trusts private server CA, checks SAN. | Server identity from private PKI. | Needed only when client auth is enabled. |
| Service-to-service mTLS | Client private key/cert chain. | Trusts server CA + hostname verification. | Server private key/cert chain. | Trusts client CA and enforces client auth. |

**A server having a client CA truststore without calling `setNeedClientAuth(true)` cannot be assumed to enforce mTLS.** Conversely, putting a certificate into `client-trust.p12` does not allow the client to prove possession of a private key; there must be a `PrivateKeyEntry` in an identity store or provider such as an HSM.

## 7. PKCS#12 Lab with keytool: Creating Your Own Keystores/Truststores

Create a new directory `tls-lab` using **JDK 17+** with `keytool`, `javac`, and `java` on PATH. Four files to create:
1. `server.p12`: server identity, self-signed leaf, RSA 3072 private key, SAN DNS `localhost` + IP `127.0.0.1`, EKU `serverAuth`.
2. `client.p12`: client identity, self-signed leaf, RSA 3072 private key, EKU `clientAuth`.
3. `client-trust.p12`: public server certificate explicitly trusted by the client.
4. `server-trust.p12`: public client certificate explicitly trusted by the server.

### 7.1. Verified PowerShell Commands

```powershell
New-Item -ItemType Directory -Path tls-lab -Force | Out-Null
Set-Location tls-lab
$pass = "changeit"

keytool -genkeypair -alias server -keyalg RSA -keysize 3072 -sigalg SHA256withRSA -validity 30 -dname "CN=localhost, OU=Demo, O=Training, C=VN" -ext "SAN=dns:localhost,ip:127.0.0.1" -ext "EKU=serverAuth" -storetype PKCS12 -keystore server.p12 -storepass $pass -keypass $pass -noprompt
keytool -genkeypair -alias client -keyalg RSA -keysize 3072 -sigalg SHA256withRSA -validity 30 -dname "CN=demo-client, OU=Demo, O=Training, C=VN" -ext "EKU=clientAuth" -storetype PKCS12 -keystore client.p12 -storepass $pass -keypass $pass -noprompt

keytool -exportcert -rfc -alias server -keystore server.p12 -storepass $pass -file server-cert.pem
keytool -exportcert -rfc -alias client -keystore client.p12 -storepass $pass -file client-cert.pem

keytool -importcert -alias trusted-server -file server-cert.pem -keystore client-trust.p12 -storetype PKCS12 -storepass $pass -noprompt
keytool -importcert -alias trusted-client -file client-cert.pem -keystore server-trust.p12 -storetype PKCS12 -storepass $pass -noprompt
```

Each PowerShell command above is written on one line to avoid continuation-syntax differences between shells; on bash/zsh, use the same `keytool` arguments with shell-appropriate variable syntax. **`changeit` is only a temporary demo password**; never use it in production or commit private keys to repositories. Commands with `-storepass` can leak in command history/process lists, so production requires approved secret managers/credentials tooling.

### 7.2. Inspecting Public Certs and Private Key Entries

```powershell
keytool -list -v -keystore server.p12 -storepass $pass
keytool -list -v -keystore client.p12 -storepass $pass
keytool -list -v -keystore client-trust.p12 -storepass $pass
keytool -list -v -keystore server-trust.p12 -storepass $pass
```

Verify:
- `server.p12` and `client.p12` contain `PrivateKeyEntry` and certificate chains.
- `client-trust.p12` and `server-trust.p12` contain `trustedCertEntry`, **with no** peer private keys.
- Server certificate has SAN `IP:127.0.0.1` and `DNS:localhost`; EKU `serverAuth`.
- Client certificate has EKU `clientAuth`.
- Certificates are within their 30-day validity from creation.

**Lab limitation:** importing self-signed **leaf** certs directly as trust anchors is for testing only and does not replace production CAs/issuance, intermediate chains, rotation, or revocation policies. Production normally trusts CAs verified out-of-band with issuance/revocation/key-rotation processes.

## 8. Runnable Java 17+ Program: TlsManagersDemo.java

### 8.1. Test Design

The program below:
- Loads the four PKCS12 stores.
- Initializes separate `KeyManagerFactory` and `TrustManagerFactory` instances for both sides.
- Creates two `SSLContext`s (server/client).
- Server binds **127.0.0.1:0** (OS-assigned ephemeral port) and requires a client certificate via `setNeedClientAuth(true)`.
- Client `SSLSocket` enables `HTTPS endpoint identification`, connects via **IP 127.0.0.1** (matching the IP SAN), and handshakes.
- Both sides read `SSLSession.getPeerPrincipal()` after handshake and echo the bytes `HELLO`.
- Negative test: creates a client with the **wrong truststore** (trusting only the client leaf, not the server leaf) and verifies the server certificate is rejected at handshake.
- Prints **9 fixed stdout lines** and exits, without printing certificates, private keys, passwords, or negotiated ciphers.
- Closes sockets/executors using try-with-resources/`finally`.

### 8.2. Complete File TlsManagersDemo.java

```java
import javax.net.ssl.KeyManager;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLHandshakeException;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLServerSocket;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.TrustManager;
import javax.net.ssl.TrustManagerFactory;
import javax.net.ssl.X509KeyManager;
import javax.net.ssl.X509TrustManager;
import java.io.IOException;
import java.io.InputStream;
import java.net.InetAddress;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class TlsManagersDemo {

    private static KeyStore loadStore(Path path, char[] password)
            throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(path)) {
            store.load(in, password);
        }
        return store;
    }

    private static KeyManager[] keyManagers(
            Path identityStore, char[] password) throws Exception {
        KeyManagerFactory factory = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        factory.init(loadStore(identityStore, password), password);
        return factory.getKeyManagers();
    }

    private static TrustManager[] trustManagers(
            Path trustStore, char[] password) throws Exception {
        TrustManagerFactory factory = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        factory.init(loadStore(trustStore, password));
        return factory.getTrustManagers();
    }

    private static SSLContext context(
            KeyManager[] keys, TrustManager[] trusts) throws Exception {
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(keys, trusts, new SecureRandom());
        return context;
    }

    private static SSLSocket connect(SSLContext context, int port)
            throws Exception {
        SSLSocket client = (SSLSocket) context.getSocketFactory()
                .createSocket("127.0.0.1", port);
        client.setSoTimeout(8000);
        SSLParameters params = client.getSSLParameters();
        params.setEndpointIdentificationAlgorithm("HTTPS");
        client.setSSLParameters(params);
        return client;
    }

    private record Result(boolean clientSawServer,
                          boolean serverSawClient,
                          boolean echoMatches) {}

    private static Result runMutualTls(
            SSLContext serverContext, SSLContext clientContext)
            throws Exception {
        try (SSLServerSocket server = (SSLServerSocket) serverContext
                .getServerSocketFactory().createServerSocket(
                        0, 10, InetAddress.getByName("127.0.0.1"))) {
            server.setNeedClientAuth(true);
            ExecutorService executor = Executors.newSingleThreadExecutor();
            try {
                Future<Boolean> sawClient = executor.submit(() -> {
                    try (SSLSocket incoming =
                                 (SSLSocket) server.accept()) {
                        incoming.setSoTimeout(8000);
                        incoming.startHandshake();
                        boolean peerPresent = incoming.getSession()
                                .getPeerPrincipal() != null;
                        byte[] message = incoming.getInputStream().readNBytes(5);
                        incoming.getOutputStream().write(message);
                        incoming.getOutputStream().flush();
                        return peerPresent;
                    }
                });
                try (SSLSocket client =
                             connect(clientContext, server.getLocalPort())) {
                    client.startHandshake();
                    boolean sawServer = client.getSession()
                            .getPeerPrincipal() != null;
                    byte[] sent = "HELLO".getBytes(StandardCharsets.US_ASCII);
                    client.getOutputStream().write(sent);
                    client.getOutputStream().flush();
                    byte[] reply = client.getInputStream().readNBytes(5);
                    boolean ok = Arrays.equals(sent, reply);
                    return new Result(sawServer, sawClient.get(
                            10, TimeUnit.SECONDS), ok);
                }
            } finally {
                executor.shutdownNow();
            }
        }
    }

    private static boolean rejectsUntrustedServer(
            SSLContext serverContext, SSLContext wrongClientContext)
            throws Exception {
        try (SSLServerSocket server = (SSLServerSocket) serverContext
                .getServerSocketFactory().createServerSocket(
                        0, 10, InetAddress.getByName("127.0.0.1"))) {
            server.setNeedClientAuth(false);
            ExecutorService executor = Executors.newSingleThreadExecutor();
            try {
                Future<?> serverTask = executor.submit(() -> {
                    try (SSLSocket incoming =
                                 (SSLSocket) server.accept()) {
                        incoming.setSoTimeout(8000);
                        incoming.startHandshake();
                    } catch (IOException expectedForRejectedClient) {
                        // Client rejects server; server may see a TLS alert.
                    }
                });
                boolean rejected = false;
                try (SSLSocket client = connect(
                        wrongClientContext, server.getLocalPort())) {
                    try {
                        client.startHandshake();
                    } catch (SSLHandshakeException expected) {
                        rejected = true;
                    }
                }
                serverTask.get(10, TimeUnit.SECONDS);
                return rejected;
            } finally {
                executor.shutdownNow();
            }
        }
    }

    private static void check(boolean value, String label) {
        if (!value) throw new AssertionError(label);
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 4) {
            throw new IllegalArgumentException(
                    "Usage: java TlsManagersDemo server.p12 client.p12 "
                    + "client-trust.p12 server-trust.p12");
        }
        String secret = System.getenv("DEMO_STORE_PASS");
        if (secret == null || secret.isBlank()) {
            throw new IllegalStateException("Missing DEMO_STORE_PASS");
        }
        char[] password = secret.toCharArray();
        try {
            KeyManager[] serverKeys = keyManagers(
                    Path.of(args[0]), password);
            TrustManager[] serverTrust = trustManagers(
                    Path.of(args[3]), password);
            KeyManager[] clientKeys = keyManagers(
                    Path.of(args[1]), password);
            TrustManager[] clientTrust = trustManagers(
                    Path.of(args[2]), password);

            boolean hasServerKeys = Arrays.stream(serverKeys)
                    .anyMatch(k -> k instanceof X509KeyManager);
            boolean hasServerTrust = Arrays.stream(serverTrust)
                    .anyMatch(t -> t instanceof X509TrustManager);
            boolean hasClientKeys = Arrays.stream(clientKeys)
                    .anyMatch(k -> k instanceof X509KeyManager);
            boolean hasClientTrust = Arrays.stream(clientTrust)
                    .anyMatch(t -> t instanceof X509TrustManager);
            check(hasServerKeys && hasServerTrust && hasClientKeys
                    && hasClientTrust, "JSSE manager configuration");

            SSLContext serverContext = context(serverKeys, serverTrust);
            SSLContext clientContext = context(clientKeys, clientTrust);

            Result result = runMutualTls(serverContext, clientContext);
            check(result.clientSawServer && result.serverSawClient
                    && result.echoMatches, "mutual TLS exchange");

            SSLContext wrongClient = context(clientKeys, serverTrust);
            boolean rejected = rejectsUntrustedServer(
                    serverContext, wrongClient);
            check(rejected, "untrusted server must fail");

            System.out.println("serverKeyManagerLoaded="
                    + hasServerKeys);
            System.out.println("serverTrustManagerLoaded="
                    + hasServerTrust);
            System.out.println("clientKeyManagerLoaded="
                    + hasClientKeys);
            System.out.println("clientTrustManagerLoaded="
                    + hasClientTrust);
            System.out.println("mutualTlsHandshake=true");
            System.out.println("serverSawClientCertificate="
                    + result.serverSawClient);
            System.out.println("clientSawServerCertificate="
                    + result.clientSawServer);
            System.out.println("messageRoundTrip="
                    + result.echoMatches);
            System.out.println("untrustedServerRejected="
                    + rejected);
        } finally {
            Arrays.fill(password, '\0');
        }
    }
}
```

### 8.3. Compilation, Execution, and Explanation

After saving `TlsManagersDemo.java` in the same directory as the 4 PKCS#12 stores:

```powershell
javac --release 17 -encoding UTF-8 TlsManagersDemo.java
$env:DEMO_STORE_PASS = "changeit"
java TlsManagersDemo server.p12 client.p12 client-trust.p12 server-trust.p12
Remove-Item Env:\DEMO_STORE_PASS
```

The program uses `KeyManagerFactory.getDefaultAlgorithm()` and `TrustManagerFactory.getDefaultAlgorithm()`, without hardcoding provider names. `SSLContext.getInstance("TLS")` lets the provider select allowed protocols; `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` makes the raw `SSLSocket` validate the **IP literal `127.0.0.1`** in the server certificate's SAN.

The server mandates a client cert. In the negative test, `wrongClient` uses `serverTrust` as the **client's** truststore: that store trusts only the **client leaf**, lacking the server leaf, so the server-auth handshake must fail. Never alter the trust manager to accept-all, disable hostname verification, or fall back to insecure TLS.

**Verified 9-line stdout when compiled with `javac --release 17` and run on a modern JDK:**

```text
serverKeyManagerLoaded=true
serverTrustManagerLoaded=true
clientKeyManagerLoaded=true
clientTrustManagerLoaded=true
mutualTlsHandshake=true
serverSawClientCertificate=true
clientSawServerCertificate=true
messageRoundTrip=true
untrustedServerRejected=true
```

Meaning:
1. Both sides obtained X.509 `KeyManager`/`TrustManager` instances.
2. **`mutualTlsHandshake=true`**: the mTLS handshake succeeded with server `needClientAuth`.
3. **`serverSawClientCertificate=true`**: the server obtained a peer principal after verifying the client.
4. **`clientSawServerCertificate=true`**: the client obtained a peer principal from the server cert matching trust/SAN.
5. **`messageRoundTrip=true`**: the bytes `HELLO` were actually exchanged over the TLS socket, not just `SSLContext` initialization.
6. **`untrustedServerRejected=true`**: the wrong truststore actually blocked the handshake.

The test ran on loopback and sent no traffic to external websites. The random TCP port, negotiated cipher suite, and exact protocol version are **not** printed because they depend on provider/JDK/OS. This is a TLS transport example and does not implement HTTP routing.

## 9. HTTP Clients and Servers in Real Applications

### 9.1. Java HttpClient with a Dedicated SSLContext

```java
SSLContext tls = /* properly configured KeyManagers/TrustManagers */;
HttpClient client = HttpClient.newBuilder()
        .sslContext(tls)
        .connectTimeout(Duration.ofSeconds(10))
        .build();
```

**Snippet:** requires `javax.net.ssl.SSLContext`, `java.net.http.HttpClient`, `java.time.Duration`; `tls` is already built from factories. `HttpClient.Builder.sslContext(...)` lets you configure TLS per client rather than replacing the JVM-wide truststore. For mTLS, the client context needs **both an identity `KeyManager` and a `TrustManager` for the server**. For standard public HTTPS, the default HTTPS client/trust can be used with no client key manager.

### 9.2. HTTPS Server

An HTTPS server or framework requires server identity material (private key + chain) via a key manager. For mTLS, also configure a server trust manager trusting the client CA and enable **required client authentication**. Merely placing the client cert into the server keystore file does not make the server enforce mTLS.

The server-side app must:
- Read the peer identity after a successful handshake.
- Map SAN/issuer/cert identity to a service account/tenant and enforce per-resource authorization.
- Enforce deployment-appropriate TLS protocol/algorithm constraints.
- Manage CA trust, certificate renewal, expiry alerts, and graceful reloading.
- Never log private keys/passwords; never expose `.p12` files through static file endpoints.

### 9.3. Multi-Tenant, SNI, and Multiple Aliases

When a server has multiple DNS identities:
- SNI and JSSE key selection decide which certificate is presented.
- Clients must still verify the SAN of the server name they call.
- A default `KeyManager` can select the right alias during handshake, but integration tests with multiple names/certs are necessary.
- If custom alias selection is needed, consider `X509ExtendedKeyManager` with thorough testing and proper delegation, rather than hardcoding the first alias.
- Separate trust policies when tenants have distinct CAs/partners to avoid **overly broad trust**.

## 10. Failure Modes and Troubleshooting

| Symptom | Possible Cause | Safe Resolution |
| --- | --- | --- |
| `PKIX path building failed` / `unable to find valid certification path` | Missing matching CA/anchor, missing intermediate, wrong truststore. | Verify chain/CA from trusted source, fix truststore, no trust-all. |
| `No subject alternative names present` / `No name matching ...` | Server cert lacks a SAN matching hostname/IP. | Issue cert with right SAN or call right DNS name. |
| `Received fatal alert: certificate_required` / mTLS fail | Server needs client cert, but client lacks key/cert or no alias matched. | Check `PrivateKeyEntry`, client EKU, `KeyManager`, and trust issuer. |
| `certificate_unknown` / `bad_certificate` | Peer rejected chain, validity, usage, or algorithm. | Compare server/client logs, certs, EKU, trust manager, provider policy. |
| `UnrecoverableKeyException` | Wrong private key entry password. | Fix key password/credential source; never log passwords. |
| `Keystore was tampered with, or password was incorrect` | Incorrect store file/type/password. | Check path, PKCS12 format, file integrity/permissions. |
| `handshake_failure` / `no cipher suites in common` | Incompatible TLS version/cipher/signature scheme/key type/algorithm constraints. | Compare JDK versions/security policies; never re-enable weak protocols. |
| Certificate expired/not yet valid | Validity window or wrong system clock. | Renew certificate; check NTP and expiry alerts. |
| Certificate chain accepted yet request returns 403 | TLS authenticated identity, but app authorization denied access. | Check role/tenant/SAN mapping in app. |
| Truststore replaced yet connections still use old config | `SSLContext`/managers were built from prior state before reload. | Build new `SSLContext`, roll out/rotate per lifecycle. |
| HTTPS port runs yet client fails to verify name | Raw `SSLSocket` lacks endpoint identification. | Set `setEndpointIdentificationAlgorithm("HTTPS")` before handshake. |

**Diagnostic workflow**: check which certificate the server presents -> client trust anchors -> chain/validity/EKU -> SAN hostname/IP -> TLS versions/ciphers -> mTLS `needClientAuth` -> client key manager -> server truststore -> app authorization. Never resolve a certificate error by disabling both trust verification and hostname verification.

In an authorized test environment, JSSE debugging can be enabled:

```bash
java -Djavax.net.debug=ssl,handshake TlsManagersDemo server.p12 client.p12 client-trust.p12 server-trust.p12
```

**Illustrative command**, not executed output. Requires the password in `DEMO_STORE_PASS`. Debug logs can reveal certificate identities, hostnames, session metadata, and sensitive details; never publish raw logs in public places.

## 11. Modern Operational Considerations

### 11.1. A Truststore Is Not a "List of Every Cert Ever Seen"

A certificate sent by a peer **does not automatically become trusted**. Importing without verifying provenance can cause the client to trust an attacker. In production, manage trusted CAs/anchors by policy with reviews and audits; never import by "copying the chain from an untrusted website and retrying".

### 11.2. Rotation and Keystore Reloading

- Private keys and certificates expire; renew proactively before expiry.
- In mTLS, rotating client certs/CAs requires coordinated identity/trust rollout between both sides.
- Keep backup trust anchors/certs during migration windows per policy, then revoke/remove old ones.
- Replacing `.p12` files on disk does not ensure old `SSLContext`s auto-update; recreate factories/contexts and transition connection lifecycles.
- Monitor handshake failures after rotation; never roll back to trust-all.

### 11.3. Private Keys and Password Handling

- Store secrets in a secret manager/KMS or HSM/PKCS#11 provider where required.
- Restrict file permissions to the service account.
- Never use `changeit`, test private keys, or self-signed test certs in production.
- Never commit key material to Git or attach it to bug reports.
- `char[]` can be zeroed after use, whereas `System.getenv` returns an immutable `String`, so the demo **does not** achieve peak secret hygiene; real environments should use secure credential interfaces.
- Command-line `-storepass` can appear in shell history/process lists; use enterprise tooling to supply passwords without exposure.

### 11.4. Revocation and Certificate Policies

Do not claim every Java `TrustManager` checks OCSP/CRL online by default. If revocation compliance is required, design `PKIX` revocation checkers/CRL/OCSP per provider and regulations, testing offline/timeout cases as well. Certificate validation also includes key usage/EKU, algorithm constraints, SAN identity, and chain/trust anchors; each layer must be tested properly.

### 11.5. TLS 1.2, TLS 1.3, and Provider Differences

TLS 1.2/1.3 form the modern baseline; supported providers and enabled cipher suites may differ across JDK vendors/FIPS/container images. Never hardcode "TLS 1.3 is always negotiated" or one fixed cipher in exercise outputs; let the runtime select per policy, then observe protocols/ciphers and run real interop tests. SSLv3, TLS 1.0/1.1, MD5/SHA-1 for new certificates, or overly weak keys should not be re-enabled as a compatibility trick.

## 12. Test Matrix and Exercises

| Scenario | Expected Outcome |
| --- | --- |
| Server-auth with trusted server CA/cert + valid SAN | Handshake succeeds. |
| mTLS with both identities/trusts and `needClientAuth` | Both server/client see peer certificates; data transfers cleanly. |
| Client uses wrong truststore | Server certificate is rejected. |
| Server uses wrong client truststore | Client certificate is rejected. |
| mTLS client has only public cert, no matching private key | Cannot prove identity. |
| Server sets `wantClientAuth` only, client lacks cert | Can continue without client identity; insufficient for mandatory mTLS. |
| Server cert missing IP SAN while client connects to `127.0.0.1` | Endpoint identification rejects. |
| Server cert expired/not yet valid | Validation fails. |
| Client cert has wrong EKU | Client auth rejected per policy/provider. |
| Wrong keystore password | Load/`KeyManagerFactory` init fails, no fallback to trust-all. |
| Certificate chain missing intermediate | PKIX validation can fail. |
| Truststore rotated without reloading `SSLContext` | New connections may still use old material. |
| Trusted CA yet principal lacks resource permission | Application authorization must reject. |
| JDK upgraded and algorithm disabled | Handshake may fail; update cert/cipher policy instead of weakening security. |
| Debug log contains secret/private key | Protect/redact; never expose in public CI. |

**Exercise 1:** Write a server-auth-only test disabling client cert requirement, where the client has no identity key but trusts the server CA; verify server authentication and endpoint SAN.

**Exercise 2:** Enable `setNeedClientAuth(true)` and remove the client key manager, asserting handshake rejection; note TLS 1.3 may deliver the alert to the client during post-handshake I/O, so check the server side too.

**Exercise 3:** Create a server certificate with only `SAN DNS:localhost` while the raw client connects to `127.0.0.1`; assert rejection for missing `IP:127.0.0.1` without disabling the endpoint check.

**Exercise 4:** Create a private test CA, issue server/client certs, and import the **CA cert** into truststores; rotate leaf certificates without re-importing each leaf.

**Exercise 5:** Create two different mTLS client certificates signed by the same CA, allowing only one principal to call a sensitive endpoint; verify application authorization works.

**Exercise 6:** Add multiple cert aliases/SNI and verify the server picks the cert with the matching SAN for each name; if using a custom `KeyManager`, delegate all other behavior per the JSSE contract.

**Exercise 7:** Practice truststore rotation and recreating `SSLContext` in a controlled integration test; prove before/after connections do not mix trust policies.

**Exercise 8:** Test an expired certificate, wrong EKU, missing intermediate, and wrong key password; inspect error messages without enabling trust-all.

**Exercise 9:** Record the negotiated protocol/cipher in tests while avoiding putting them into deterministic expected stdout across all providers.

**Exercise 10:** Read revocation documentation and configure a test CA with OCSP or CRL per enterprise policy; test unavailable-responder behavior too.

## 13. FAQ

**1. Do `KeyManager` and `TrustManager` differ only in name?** No. `KeyManager` selects **your own** identity/private key; `TrustManager` verifies the **peer's** identity/certificate.

**2. What does an HTTPS server need?** A server `KeyManager` with a private key/cert chain. When mTLS is required, the server also needs a `TrustManager` and mandatory client auth enabled.

**3. Does a public Java HTTPS client always need a client keystore?** No. Clients normally verify the server certificate against default trust and send no client certificate unless mTLS is required.

**4. With only `client.crt`, can you set up an mTLS client?** No; a matching private key (or a provider/HSM able to sign with the corresponding key) and an appropriate `KeyManager` are needed.

**5. Does `TrustManager` automatically check the hostname?** You must verify endpoint identification on the **TLS client stack**; with raw `SSLSocket`, use `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` before the handshake.

**6. Why is `CN=localhost` insufficient when connecting to IP `127.0.0.1`?** The destination is an IP literal, requiring an exact IP-type SAN.

**7. Can both an identity certificate and a CA be placed in one PKCS12 file?** Structurally yes, provided entry types and factory usage are understood. Production usually separates identity and trust by ownership.

**8. Why did the demo import self-signed leaf certs?** For a deterministic lab without CA infrastructure; production trusts controlled CAs with rotation/revocation workflows.

**9. Should a truststore contain private keys?** No. Trust anchors are public certificates; a peer's private key is never shared.

**10. Does setting a server `TrustManager` alone enable mTLS?** Not yet. Client certs must be required via `needClientAuth`, and the client needs a `KeyManager` identity.

**11. `setWantClientAuth(true)` vs. `setNeedClientAuth(true)`?** Want requests a cert optionally; need mandates it.

**12. Does `SSLContext.getInstance("TLS")` force TLS 1.3?** No. The TLS version is negotiated from provider, enabled protocols, and peer capabilities.

**13. Should hostname verification be disabled upon PKIX errors?** No. Trust chain and endpoint name are two independent checks; fix the certificate/truststore/SAN root cause.

**14. Does `TrustManagerFactory.init((KeyStore) null)` mean trust all?** No; it uses JSSE/provider/config default trust material.

**15. A new certificate was issued, yet the server still presents the old cert?** Check alias selection, `SSLContext` reloading, SNI, and connection lifecycles — not just file replacement.

**16. Does a valid client certificate guarantee business permissions?** No. TLS authenticates identity; the app must still authorize actions/resources/tenants.

**17. Should SSL debug logging be enabled in production?** Only when approved, strictly scoped in duration/scope, and with controlled certificate/session data; never log secrets.

**18. Can Java 17 be used for this code?** Yes. JSSE, PKCS12, records, and Java 17 APIs are stable; the code was compiled with `--release 17` and verified real mTLS.

## 14. Operations Checklist

- [ ] Clearly determined server-auth TLS vs. mTLS; which side presents identity and which verifies the peer.
- [ ] `KeyManager` has the right `PrivateKeyEntry`/certificate chain and matching private key.
- [ ] `TrustManager` has the right CA/trust anchors for the peer; never imports unverified certificates.
- [ ] Client checks SAN/hostname/IP without disabling endpoint identification.
- [ ] mTLS server sets `needClientAuth` when a client certificate is mandatory.
- [ ] Verified EKU, Key Usage, Basic Constraints, chain, and cert validity.
- [ ] No trust-all `X509TrustManager` or always-true `HostnameVerifier` used.
- [ ] No re-enabling TLS 1.0/1.1, weak cipher/key algorithms, or weakening JDK security properties arbitrarily.
- [ ] Production private keys and passwords never hardcoded/committed; secret manager/HSM used as needed.
- [ ] Rotation, revocation policy, expiry monitoring, and `SSLContext` reloading established.
- [ ] Verified actual default truststore and Java provider/container image.
- [ ] With multiple tenants/servers, proper `SSLContext`/trust scope and SNI/alias selection used.
- [ ] Verified certificate principal mapped to business permissions; never equate mTLS with full access.
- [ ] Both positive and negative tests run: wrong trust, wrong SAN, missing client cert, expired cert.
- [ ] Private keys/passwords or detailed production cert identities never printed to public logs.
- [ ] Maintained on currently supported Java 17+ JSSE, without applying legacy guidance.

## 15. Official Sources

- [Java 17 — SSLContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/SSLContext.html): configuring `KeyManager`, `TrustManager`, `SecureRandom`.
- [Java 17 — KeyManagerFactory](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/KeyManagerFactory.html) and [TrustManagerFactory](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html).
- [Java 17 — X509KeyManager](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/X509KeyManager.html) and [X509ExtendedKeyManager](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/X509ExtendedKeyManager.html): identity selection.
- [Java 17 — X509TrustManager](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/X509TrustManager.html) and [X509ExtendedTrustManager](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/X509ExtendedTrustManager.html): peer verification.
- [Java 17 — SSLParameters](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/SSLParameters.html): hostname verification, SNI, client auth.
- [Java 25 — SSLParameters](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLParameters.html): confirmation that the API remains supported.
- [Java 17 — SSLServerSocket](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/SSLServerSocket.html) and [SSLSocket](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/SSLSocket.html): TLS sockets/handshake.
- [Java 17 — KeyStore](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/KeyStore.html): PKCS12 and key/cert entries.
- [Java 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html): HTTPS client using `SSLContext`.
- [Oracle Java 17 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/17/security/java-secure-socket-extension-jsse-reference-guide.html).
- [Oracle Java 25 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html).
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html).
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525.html): current rules for service/hostname identity.
