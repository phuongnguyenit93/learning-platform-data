# KeyStore, Certificates, TLS, and Server Identity Verification

In Java 27 applications, **HTTPS/TLS** protects network connections against eavesdropping and data tampering. However, transport encryption **is meaningful only when the application actually connects to the intended trusted server**. If a program accepts every certificate or skips hostname verification just to make a connection “stop throwing SSL errors,” it may hand sensitive data to an impersonator.

This lesson belongs to the **Java Application Security** chapter and explains how Java manages keys and certificates via **KeyStore**, establishes trust via **TrustManager**, implements TLS via **JSSE**, and verifies endpoint identity over HTTPS. Examples use official APIs current in Java 27; outdated weak configurations or code that disables certificate verification are avoided.

After this lesson, you will be able to:

- Distinguish private keys, public keys, X.509 certificates, CAs, trust anchors, and certificate chains.
- Distinguish an *identity keystore* from a *truststore containing trust anchors*.
- Use **PKCS12** and **keytool** to create, inspect, export, and import certificates for practice environments.
- Understand server authentication, including certificate chains and **Subject Alternative Name (SAN)**.
- Use **HttpClient** with **SSLContext** and **TrustManagerFactory** while preserving hostname verification.
- Configure **KeyManagerFactory** when client certificates must be presented in **mTLS**.
- Understand the difference between high-level HTTPS clients and low-level **SSLSocket/SSLEngine**.
- Classify TLS errors, apply safe remediation steps, and test connections.

## 1. What Does TLS Protect?

TLS (*Transport Layer Security*) is a protocol that establishes a protected communication channel between two endpoints. In HTTPS, HTTP runs on top of TLS.

Three primary goals:

| Goal | Explanation | Condition |
|---|---|---|
| **Confidentiality** | Parties lacking session keys cannot read data in transit | TLS algorithms and parameters are securely configured |
| **Integrity** | Tampering that alters messages is detected | Record authentication/integrity protection mechanisms |
| **Peer authentication** | The client has proof that the endpoint matches the expected identity | **Trusted certificate** and **matching hostname** |

TLS **does not** decide by itself which invoice a user is allowed to view. User authentication and business authorization must still be solved at the application layer.

TLS also does not prevent data from leaking on the client/server host itself, in logs, memory, databases, or a reverse proxy authorized to terminate the connection.

### 1.1. Visualizing the HTTPS Flow

~~~mermaid
flowchart LR
    C["Java HttpClient"] --> H["TLS handshake"]
    H --> V["Verify certificate chain"]
    V --> N["Verify hostname / SAN"]
    N --> K["Establish secure session keys"]
    K --> A["Send HTTP inside TLS channel"]
    A --> S["HTTPS server"]
~~~

In reality, steps may interleave under the TLS 1.3 protocol; the diagram illustrates **security responsibilities**, not every wire-level message.

## 2. Distinguishing Keys, Certificates, and CAs

### 2.1. Asymmetric Keys

A key pair consists of:

- **Private key**: secret; the subject must protect it and never send it out just to prove identity.
- **Public key**: can be published; used in signature verification or corresponding security agreement mechanisms.

A peer should not trust a public key merely because someone sent it over. It needs a way to verify that the public key belongs to the expected subject.

### 2.2. X.509 Certificates

An **X.509 certificate** binds a public key to information about its subject, issuer, and usage constraints. Certificates typically carry:

| Field/Extension | Meaning |
|---|---|
| **Subject** | Identity describing the certificate subject |
| **Issuer** | The entity that issued/signed the certificate |
| **Validity (Not Before / Not After)** | Time window during which the certificate is valid |
| **Subject Public Key Info** | Public key and associated algorithm |
| **Subject Alternative Name (SAN)** | DNS names/IPs the certificate represents |
| **Basic Constraints** | Indicates whether the certificate can act as a CA |
| **Key Usage / Extended Key Usage** | Key usage purposes, e.g., **serverAuth** |
| **Signature Algorithm** | Algorithm used to sign the certificate |

A certificate **does not contain the private key**. A **.pem/.crt/.cer** file holding only a public certificate does not contain the corresponding private key.

### 2.3. CAs and Certificate Chains

In a typical PKI model:

~~~text
Root CA (configured trust anchor)
    |
    v
Intermediate CA (intermediate CA certificate)
    |
    v
Server certificate (leaf/end-entity)
    |
    v
Server proves possession of the corresponding private key
~~~

The server typically sends the **leaf** and necessary **intermediate** certificates; the root CA **does not have to** be sent over the network. The client validates the certificate path up to a **trust anchor** it already trusts.

A *self-signed* certificate does not become trustworthy merely because its own signature validates. For closed lab use, the client must trust that certificate/CA **deliberately and after verification**.

## 3. Trust and Hostname Are Two Independent Checks

When a client connects to:

~~~text
https://api.example.com/orders
~~~

It must answer two separate questions:

1. **Is this certificate chain trusted?** Does the path validate to an accepted CA/trust anchor, is the certificate within its validity window, and does it satisfy relevant constraints?
2. **Does the certificate represent `api.example.com`?** Does endpoint identity match the host in the URL against appropriate identity fields on the certificate?

Possible outcomes:

| Certificate Chain | Hostname | Correct Outcome |
|---|---|---|
| Trusted | Matches | TLS can succeed if other checks pass |
| Trusted | **Mismatch** | **Reject** |
| **Untrusted** | Matches | **Reject** |
| **Untrusted** | Mismatch | **Reject** |

For example, a valid certificate for **payments.example.com** is not a valid certificate for **api.example.com** simply because both were issued by the same public CA.

**Importing the CA into the truststore does not fix a hostname mismatch.** The proper fix is issuing/using a certificate with the right SAN, or connecting to a hostname actually authorized in the certificate's identities.

## 4. SAN, DNS, IP, CN, and SNI

### 4.1. Subject Alternative Name

A modern HTTPS certificate should include the **SAN** extension listing the names by which the system is actually accessed.

Example of semantically valid entries:

~~~text
DNS:api.internal.example
DNS:api-backup.internal.example
IP:192.0.2.10
~~~

If clients connect using hostname **api.internal.example**, the certificate must contain a matching DNS identity.

If connecting by IP address, the certificate needs a matching **iPAddress SAN**; never assume a DNS SAN or **CN** field is sufficient. The address **192.0.2.10** in this example belongs to a documentation range, not a real host to connect to.

Internationalized domain names and wildcards follow specific standard rules; never write custom **String.contains()**, ad-hoc regex, or “matching domain suffix is good enough” checks. Let the standard TLS/HTTPS implementation verify names per standards.

### 4.2. CN Does Not Replace SAN

**Common Name (CN)** is part of the Subject DN. For new server certificates, always configure an appropriate **SAN** for the real hostname; never create CN-only certificates and rely on inconsistent fallback behavior across clients/providers.

### 4.3. SNI Differs from Hostname Verification

**Server Name Indication (SNI)** lets the client send the intended hostname during TLS setup so the server can select the right certificate when hosting multiple sites on one address.

**SNI is not identity verification.** The client must still verify that the returned certificate actually represents the hostname it intended to reach.

## 5. What Is a KeyStore?

In Java, **java.security.KeyStore** provides an API for storing and accessing a collection of key and certificate entries. It is an **abstraction**; backing storage in a file, hardware token, or another security provider depends on keystore type and provider.

Common entry types:

| Entry Type | Contents | Example |
|---|---|---|
| **PrivateKeyEntry** | Private key and corresponding certificate chain | HTTPS server or mTLS client identity |
| **TrustedCertificateEntry** | Certificate stored as input to trust decisions | Approved private CA |
| **SecretKeyEntry** | Symmetric secret key | Secret storage needs outside TLS identity |

`KeyStore` also provides methods such as **aliases()**, **containsAlias()**, **isKeyEntry()**, **isCertificateEntry()**, **getCertificate()**, and **getCertificateChain()** to inspect storage structure.

### 5.1. PKCS12 Is the Current Standard Choice

In JDK 27, **PKCS12** is the default keystore format and is recommended in current JCA documentation.

~~~java
import java.security.KeyStore;

System.out.println(KeyStore.getDefaultType());
KeyStore store = KeyStore.getInstance("PKCS12");
~~~

In standard JDK configurations, **getDefaultType()** is typically **pkcs12**, though code should not assume this is immutable if an environment has changed the **keystore.type** security property.

**JKS** is an older proprietary format; Java 27 guidance recommends migrating to **PKCS12** for new keystore/truststore files. Retain JKS only if a legacy compatibility requirement forces it and maintain a controlled migration plan.

Do not confuse:

- **PKCS12**: container format for key/certificate entries.
- **X.509**: public certificate format/profile.
- **PEM**: Base64-encoded representation with header/footer lines.
- **PKCS11**: interface to tokens/HSMs, not the same as the PKCS12 file format.

## 6. Identity Keystores vs. Truststores

In JSSE, two roles are commonly distinguished:

| Role | Purpose | Common Entry | Used By |
|---|---|---|---|
| **Identity keystore** | Supplies certificate **and private key** to prove one's own identity | **PrivateKeyEntry** | **KeyManager** |
| **Truststore** | Supplies trusted certificates/CAs used to verify peers | **TrustedCertificateEntry** | **TrustManager** |

**Keystore** and **truststore** are not two different Java classes. Both are usually loaded using **KeyStore**, then passed to different factory managers with distinct responsibilities.

~~~mermaid
flowchart LR
    K["Identity PKCS12: private key + certificate chain"] --> KM["KeyManagerFactory"]
    T["Trust PKCS12: CA / trusted certificates"] --> TM["TrustManagerFactory"]
    KM --> SSL["SSLContext"]
    TM --> SSL
    SSL --> C["TLS client or server"]
~~~

### 6.1. When Is a Client Keystore Needed?

For ordinary **one-way** HTTPS:

- The server presents its certificate and proves possession of the corresponding private key.
- The client verifies the server's identity and trust chain.
- The client **does not need** its own certificate.

For **mutual TLS (mTLS)**:

- The server still authenticates to the client.
- The server requests a client certificate.
- The client needs an appropriate private key and certificate chain.
- The server must have a trust policy for client certificates and check application permissions after authentication.

Do not attach a client keystore to every `HttpClient` if the system does not use mTLS.

## 7. Java's Default Truststore

An ordinary Java HTTPS client typically **does not need to configure a truststore manually** when connecting to a server with a valid certificate issued by a public CA already trusted by the JDK.

Example:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

try (HttpClient client = HttpClient.newHttpClient()) {
    HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/"))
        .GET()
        .build();

    HttpResponse<Void> response = client.send(
        request, HttpResponse.BodyHandlers.discarding()
    );

    System.out.println(response.statusCode());
}
~~~

In a networked environment, this relies on the JDK's **default SSLContext** and preserves all standard security checks.

In SunJSSE, locating the default truststore generally follows this order:

1. The file specified by the system property **javax.net.ssl.trustStore** (if configured).
2. **java.home/lib/security/jssecacerts** if present.
3. **java.home/lib/security/cacerts** if present.

Keep in mind:

- If **javax.net.ssl.trustStore** points to a **nonexistent** file, JSSE may use an empty trust set instead of silently falling back to **cacerts**.
- Truststores can differ across JDK distributions, container images, or runtime environments.
- Avoid editing the JDK's **cacerts** directly for individual application needs: it complicates configuration management, upgrades, and trust scoping.

When connecting to internal services using a private CA, manage an application-specific truststore or an approved equivalent trust mechanism.

## 8. keytool on Java 27

**keytool** is the JDK's official utility for generating keys, CSRs, inspecting, importing, and exporting certificates. The following commands are **sample commands for learners**; they were not executed while authoring this document.

### 8.1. Inspecting a Received Certificate

Suppose the organization provides **company-ca.crt** containing the CA certificate:

~~~bash
keytool -printcert -file company-ca.crt
~~~

Inspect:

- **SHA-256 fingerprint**
- Subject and Issuer.
- Validity period.
- Key Usage, Basic Constraints, and relevant extensions.

**Mandatory trust step:** verify the SHA-256 fingerprint against the value provided by the organization over an **independent authenticated channel**, not solely from the same email or link that could be spoofed.

A certificate that parses cleanly and “looks reasonable” does not prove its issuer was authenticated.

### 8.2. Creating a Dedicated PKCS12 Truststore

After **verifying** that the CA certificate is indeed a trust anchor the application is authorized to trust:

~~~bash
keytool -importcert -alias company-ca -file company-ca.crt -keystore app-trust.p12 -storetype PKCS12
~~~

**Do not** use **-noprompt** when onboarding an unverified certificate. Read the displayed fingerprint, compare it, and confirm import only when exact.

When `keytool` prompts for a password, enter it interactively to avoid putting secrets in shell history or process arguments.

Verify contents after import:

~~~bash
keytool -list -v -keystore app-trust.p12 -storetype PKCS12
~~~

This truststore contains only the CAs/certificates you imported. **It does not automatically include the JDK's public roots.**

### 8.3. Creating a Self-Signed Certificate Only for Lab Environments

To practice TLS with a **localhost** server, you can generate a self-signed certificate with an exact SAN:

~~~bash
keytool -genkeypair -alias localhost -keyalg EC -groupname secp256r1 -sigalg SHA256withECDSA -validity 30 -dname "CN=localhost" -ext "SAN=DNS:localhost,IP:127.0.0.1" -ext "EKU=serverAuth" -keystore dev-server.p12 -storetype PKCS12
~~~

This creates **dev-server.p12** containing a private key and self-signed certificate, strictly for **local lab/testing**, not production certificate issuance.

Export the **public certificate** (without exporting the private key):

~~~bash
keytool -exportcert -rfc -alias localhost -keystore dev-server.p12 -storetype PKCS12 -file dev-server.crt
~~~

Inspect the certificate:

~~~bash
keytool -printcert -file dev-server.crt
~~~

For this lab, once you have verified the exported file came from the keystore you just created and control its lifecycle, you can import it into a **lab-only** truststore:

~~~bash
keytool -importcert -alias dev-localhost -file dev-server.crt -keystore dev-trust.p12 -storetype PKCS12
~~~

Never copy a lab truststore into production. Never trust arbitrary self-signed certificates pulled from the network as a way to “fix SSL.”

### 8.4. Checking Aliases and Entry Types

~~~bash
keytool -list -v -keystore dev-server.p12 -storetype PKCS12
keytool -list -v -keystore dev-trust.p12 -storetype PKCS12
~~~

In the server keystore, expect alias **localhost** to be a **PrivateKeyEntry** with its certificate chain.

In the lab truststore, expect alias **dev-localhost** to be a **trustedCertEntry**.

Mixing up the two files causes the client to miss its trust anchor or the server to lack a private key to prove identity.

## 9. Loading a PKCS12 KeyStore in Java

Example loading a password-protected file:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;

static KeyStore loadPkcs12(
        Path path, char[] password
) throws Exception {
    KeyStore store = KeyStore.getInstance("PKCS12");

    try (InputStream input = Files.newInputStream(path)) {
        store.load(input, password);
    }

    return store;
}
~~~

**KeyStore.getInstance(...)** only creates the abstraction; **load(...)** reads the actual file contents. If you need a new empty keystore, Java allows **load(null, password)** per implementation rules.

### 9.1. Do Not Confuse Passwords with Access Control

A PKCS12 password protects or integrity-checks data per provider/format features, but you also need:

- File read/write permissions at the OS and deployment environment level.
- Appropriate secret storage (secrets manager, HSM/KMS where suitable).
- Lifecycle management and rotation for keys/certificates.
- Never committing **.p12** files containing private keys into repositories or public artifacts.

### 9.2. `char[]` and Secret Handling

In security examples, passwords are passed as **char[]** so the caller can clear the array after use:

~~~java
char[] password = console.readPassword("Keystore password: ");

try {
    KeyStore store = loadPkcs12(path, password);
    // Use store as needed.
} finally {
    java.util.Arrays.fill(password, '\0');
}
~~~

This snippet assumes **console != null**, **password != null**, and **path** is resolved. In IDEs or services without a terminal, **System.console()** may return **null**. In that case, obtain secrets from the environment's secure provisioning mechanism—never hardcode them in source.

Zeroing **char[]** shortens how long the secret remains in the application-owned array, though it **does not guarantee** that every temporary copy inside providers or the heap has been erased.

## 10. TrustManagerFactory and KeyManagerFactory

JSSE uses **managers** to separate the two responsibilities.

### 10.1. TrustManagerFactory

~~~java
import java.security.KeyStore;
import javax.net.ssl.TrustManagerFactory;

KeyStore trustedRoots = loadPkcs12(
    Path.of("app-trust.p12"), trustPassword
);

TrustManagerFactory tmf = TrustManagerFactory.getInstance(
    TrustManagerFactory.getDefaultAlgorithm()
);

tmf.init(trustedRoots);
~~~

Then **tmf.getTrustManagers()** supplies managers that check remote certificates per configuration.

In SunJSSE JDK installations, **PKIX** is the typical default trust manager algorithm, but calling **getDefaultAlgorithm()** avoids hardcoding a provider-specific choice.

### 10.2. KeyManagerFactory

~~~java
import javax.net.ssl.KeyManagerFactory;

KeyStore identity = loadPkcs12(
    Path.of("client-identity.p12"), storePassword
);

KeyManagerFactory kmf = KeyManagerFactory.getInstance(
    KeyManagerFactory.getDefaultAlgorithm()
);

kmf.init(identity, privateKeyPassword);
~~~

**kmf.getKeyManagers()** helps select the private key and certificate chain your endpoint presents when authentication is required.

**storePassword** and **privateKeyPassword** may be identical in some keystores, yet they are two distinct concepts; never assume every system uses the same password for both.

### 10.3. Summary Table

| Component | Responsibility | Source Input |
|---|---|---|
| **KeyStore** | Load/store entries | PKCS12 file or another provider |
| **KeyManagerFactory** | Create KeyManagers | Identity keystore |
| **TrustManagerFactory** | Create TrustManagers | Truststore or default trust |
| **SSLContext** | Combine key managers, trust managers, and randomness for TLS | JSSE configuration |
| **SSLParameters** | Per-connection TLS settings, including endpoint identification | Socket/engine or client config |
| **HttpClient** | Perform HTTPS and manage HTTP requests/responses | SSLContext and HTTP policy |

## 11. SSLContext and Secure TLS Configuration

**javax.net.ssl.SSLContext** brings together authentication components and algorithm configuration.

~~~java
import javax.net.ssl.SSLContext;

SSLContext context = SSLContext.getInstance("TLS");

context.init(
    null,
    tmf.getTrustManagers(),
    null
);
~~~

In this example:

- **KeyManager[] = null**: provides no client identity; suited for one-way HTTPS.
- **TrustManager[]**: uses the verified truststore.
- **SecureRandom = null**: uses the provider-selected default source.

The name **"TLS"** lets the provider choose versions configured and permitted by current policy. Never specify **"SSL"**, **"SSLv3"**, **"TLSv1"**, or **"TLSv1.1"** to accommodate legacy systems.

In Java SE 27, TLS 1.2 and TLS 1.3 are the supported versions. **TLS 1.3** is usually preferred when endpoints and policies allow; **TLS 1.2** remains current where required. Never disable **jdk.tls.disabledAlgorithms** security properties to re-enable weak ciphers or protocols.

### 11.1. Never Write a Trust-All Manager

A `TrustManager` implementation whose **checkServerTrusted** returns normally for everything defeats TLS server authentication.

**Never** use that in application code, even when a self-signed certificate causes a connection failure. The proper fix is verifying and configuring an appropriate trust anchor **while keeping hostname verification enabled**.

### 11.2. Do Not Merge Truststores Uncontrolled

When initializing **TrustManagerFactory** with a **specific KeyStore**, the resulting trust managers rely exclusively on that set. It does not automatically append the JDK's default trust anchors.

If an application needs to trust both public CAs and a private CA:

1. Design the trust anchor set per contract and security policy.
2. Build a managed truststore containing approved CAs, or use a vetted composite trust manager mechanism.
3. Never widen it unconditionally to accept arbitrary certificates.
4. Write tests for both public endpoints and private endpoints as required.

## 12. Complete Example: HTTPS Client Using a Custom Truststore

Create **TrustedHttpsClient.java**. This example:

- Accepts a PKCS12 truststore path and HTTPS URI from command-line arguments.
- Reads the password interactively via console, without hardcoding.
- Uses **TrustManagerFactory** and **SSLContext** with verified CAs/certificates.
- Builds **java.net.http.HttpClient** and **does not disable hostname verification**.
- Never logs body contents or tokens.

~~~java
import java.io.Console;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.time.Duration;
import java.util.Arrays;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class TrustedHttpsClient {

    private static SSLContext createSslContext(
            Path truststorePath,
            char[] password
    ) throws Exception {
        KeyStore truststore = KeyStore.getInstance("PKCS12");

        try (InputStream in = Files.newInputStream(truststorePath)) {
            truststore.load(in, password);
        }

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm()
        );

        tmf.init(truststore);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, tmf.getTrustManagers(), null);

        return context;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            System.err.println(
                "Usage: java TrustedHttpsClient trust.p12 https://host/"
            );
            return;
        }

        Path truststorePath = Path.of(args[0]);
        URI uri = URI.create(args[1]);

        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null) {
            throw new IllegalArgumentException(
                "Must provide an HTTPS URI with a hostname"
            );
        }

        Console console = System.console();

        if (console == null) {
            throw new IllegalStateException(
                "Interactive terminal required to enter password"
            );
        }

        char[] password = console.readPassword(
            "Truststore password: "
        );

        if (password == null) {
            throw new IllegalStateException("No password received");
        }

        SSLContext tls;

        try {
            tls = createSslContext(truststorePath, password);
        } finally {
            Arrays.fill(password, '\0');
        }

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        try (HttpClient client = HttpClient.newBuilder()
                .sslContext(tls)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build()) {

            HttpResponse<Void> response = client.send(
                request,
                HttpResponse.BodyHandlers.discarding()
            );

            System.out.println("HTTP " + response.statusCode());
            System.out.println("URI: " + response.uri());
        }
    }
}
~~~

Compile:

~~~bash
javac TrustedHttpsClient.java
~~~

With your HTTPS lab at **localhost:8443** and verified truststore:

~~~bash
java TrustedHttpsClient dev-trust.p12 https://localhost:8443/
~~~

If no real server is running at that address, the connection fails; the program does not start a server itself. The example **did not** make network calls or read external files during lesson authoring.

### 12.1. Why Does the Example Still Check Hostname?

**TrustManagerFactory** returns trust managers backed by trusted certificate chains; **HttpClient** enforces HTTPS/TLS with endpoint identity verification by default. Replacing **SSLContext** merely to supply custom trust anchors **does not** disable hostname verification.

To test an identity mismatch in the lab, configure a certificate with only **DNS:localhost** and try connecting with a host not listed in SAN. The client must reject it even though the certificate is in the truststore.

**Do not** use internal JDK switches such as **jdk.internal.httpclient.disableHostnameVerification** in applications. That is not a way to fix a truststore or secure a connection.

### 12.2. Note on Custom Truststores

**dev-trust.p12** only trusts endpoints verified against the file/cert inside that truststore. If you use it to call another public website, that site may be reported untrusted because public root CAs **are not in that file**. That is the expected boundary of a custom truststore, not a reason to turn on trust-all.

## 13. Local TLS Server Lab (Optional)

To provide a test endpoint for the code above, you can stand up a simple HTTPS server using the JDK's **jdk.httpserver**. It is suitable for learning and small integration tests, **not as a drop-in replacement for production HTTPS gateway/server setups**.

Create **LocalHttpsServer.java**:

~~~java
import com.sun.net.httpserver.HttpsConfigurator;
import com.sun.net.httpserver.HttpsServer;
import java.io.Console;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.util.Arrays;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;

public final class LocalHttpsServer {

    public static void main(String[] args) throws Exception {
        Console console = System.console();

        if (console == null) {
            throw new IllegalStateException(
                "Run from a terminal with an interactive console"
            );
        }

        char[] password = console.readPassword(
            "Dev server keystore password: "
        );

        if (password == null) {
            throw new IllegalStateException("Missing password");
        }

        KeyManagerFactory kmf;

        try {
            KeyStore identity = KeyStore.getInstance("PKCS12");

            try (InputStream in = Files.newInputStream(
                    Path.of("dev-server.p12"))) {
                identity.load(in, password);
            }

            kmf = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm()
            );

            kmf.init(identity, password);
        } finally {
            Arrays.fill(password, '\0');
        }

        SSLContext tls = SSLContext.getInstance("TLS");
        tls.init(kmf.getKeyManagers(), null, null);

        HttpsServer server = HttpsServer.create(
            new InetSocketAddress("127.0.0.1", 8443), 0
        );

        server.setHttpsConfigurator(new HttpsConfigurator(tls));

        server.createContext("/", exchange -> {
            byte[] bytes = "Hello over TLS\n"
                .getBytes(StandardCharsets.UTF_8);

            exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=UTF-8"
            );

            exchange.sendResponseHeaders(200, bytes.length);

            try (OutputStream body = exchange.getResponseBody()) {
                body.write(bytes);
            }
        });

        server.start();
        System.out.println("Lab HTTPS server on 127.0.0.1:8443");
    }
}
~~~

Because `HttpsServer` belongs to module **jdk.httpserver**, compile and run with the module explicitly added:

~~~bash
javac --add-modules jdk.httpserver LocalHttpsServer.java
java --add-modules jdk.httpserver LocalHttpsServer
~~~

Run **TrustedHttpsClient** in another terminal while the server is running.

Prerequisites:

- **dev-server.p12** was created in section 8.3.
- The entered password matches the lab keystore and private key.
- **dev-trust.p12** has imported the valid **dev-server.crt** certificate.
- The name **localhost** has a matching SAN; **127.0.0.1** also has an IP SAN in the example.
- Port **8443** is not already in use by another program.

When finished, stop the lab server process from the terminal. The lab code intentionally simplifies thread and lifecycle management; do not use it as a production HTTPS server without proper resource limits, logging, and shutdown design.

## 14. mTLS: When the Client Must Also Present a Certificate

**Mutual TLS** requires **two-way** authentication:

~~~mermaid
sequenceDiagram
    participant C as Java client
    participant S as TLS server
    C->>S: ClientHello
    S-->>C: Server certificate and client certificate request (when mTLS configured)
    Note over C: Verify server trust chain + hostname
    C->>S: Client certificate and proof of private key possession
    Note over S: Verify client certificate chain/identity
    S-->>C: Complete handshake if valid
    C->>S: HTTP request inside TLS session
~~~

This is a conceptual diagram; actual TLS 1.3 message ordering is more detailed.

For the client to present a certificate, it needs an **identity keystore** containing a **PrivateKeyEntry**. When building `SSLContext`:

~~~java
KeyStore clientIdentity = loadPkcs12(
    Path.of("client-identity.p12"), identityStorePassword
);

KeyManagerFactory kmf = KeyManagerFactory.getInstance(
    KeyManagerFactory.getDefaultAlgorithm()
);

kmf.init(clientIdentity, privateKeyPassword);

KeyStore remoteTrust = loadPkcs12(
    Path.of("app-trust.p12"), truststorePassword
);

TrustManagerFactory tmf = TrustManagerFactory.getInstance(
    TrustManagerFactory.getDefaultAlgorithm()
);

tmf.init(remoteTrust);

SSLContext mtlsContext = SSLContext.getInstance("TLS");

mtlsContext.init(
    kmf.getKeyManagers(),
    tmf.getTrustManagers(),
    null
);
~~~

The snippet above is part of an application method (password variables already loaded securely), not a standalone Java file.

Then:

~~~java
HttpClient client = HttpClient.newBuilder()
    .sslContext(mtlsContext)
    .build();
~~~

With mTLS:

- The client's **KeyManager** determines the private key/certificate chain used to authenticate to the server.
- The client's **TrustManager** still verifies the **server**.
- The server must be configured to require a client certificate, trust the CA issuing client certificates, and map that identity to access permissions.
- mTLS **does not replace authorization**. A client with a valid certificate may still lack permission to call a particular endpoint.

### 14.1. Certificate Identity Differs from Application Account

In internal systems, a certificate may represent a workload/service or organization. The server must define an identity policy based on certificates and validate trust chains, EKUs, extensions, and appropriate identity fields.

Never extract an arbitrary **CN** from a certificate issued by any CA and grant full privileges. Scope CAs, identities, validity windows, and access permissions per the application contract.

## 15. HTTPS vs. Raw SSLSocket

With **HttpClient** over HTTPS, the JDK handles high-level behavior, including endpoint verification rules during HTTPS connection setup. You normally **do not write SAN-matching code yourself**.

With **SSLSocket** or **SSLEngine** directly, JSSE **does not enforce HTTPS-style hostname verification by default**. You must configure endpoint identification explicitly.

Example **raw SSLSocket** client:

~~~java
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;

SSLContext context = SSLContext.getDefault();

try (SSLSocket socket = (SSLSocket)
        context.getSocketFactory().createSocket(
            "api.example.com", 443)) {

    SSLParameters parameters = socket.getSSLParameters();
    parameters.setEndpointIdentificationAlgorithm("HTTPS");
    socket.setSSLParameters(parameters);

    socket.startHandshake();

    System.out.println(
        "Protocol: " + socket.getSession().getProtocol()
    );
}
~~~

**Important:**

- Supply the exact **expected hostname** when creating the socket.
- Call **setSSLParameters** **before** starting the TLS handshake.
- **"HTTPS"** is the standard endpoint identification algorithm name supported by JSSE.
- If the server uses a private CA, configure `SSLContext` trust as in earlier examples.
- The snippet only demonstrates the handshake; it does not send a structured HTTP request.

**SSLSocket.getSession()** can report the negotiated protocol/cipher suite after handshake, but receiving a session **is not a guarantee** that the application performed all identity checks properly. On raw sockets, you must enable appropriate endpoint identification beforehand.

## 16. SSLParameters, TLS Versions, and Hostname Checking

**SSLParameters** lets you configure:

- Allowed protocol and cipher suite lists per policy.
- Endpoint identification algorithm.
- SNI server names.
- Other policies for `SSLSocket`, `SSLEngine`, and applicable environments.

~~~java
SSLParameters parameters = socket.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
socket.setSSLParameters(parameters);
~~~

With **HttpClient.Builder.sslParameters(...)**, the JDK documents that certain parameters managed internally by the HTTP client may be ignored. Therefore, **do not treat calling `sslParameters()` as the sole mechanism for changing or proving `HttpClient`'s hostname verification policy**. Proper HTTPS defaults and valid trust managers remain the primary path.

### 16.1. Never Re-Enable Deprecated Protocols

On Java 27, JSSE enforces security restrictions via security properties, notably **jdk.tls.disabledAlgorithms**.

If a server forces an algorithm or certificate rejected by the JDK, the right fix is **upgrading the server's configuration and certificate**. Never remove weak-algorithm restrictions just to make a connection succeed.

### 16.2. A Successful Handshake Does Not Replace Other Security Controls

Also evaluate:

- Certificate revocation policies (OCSP/CRL) if required by the system.
- Certificate rotation and revocation mechanisms.
- TLS version/cipher restrictions aligned with organizational policy.
- Trust anchor configuration and certificate issuance controls.
- DNS/redirect controls when URLs are supplied externally.
- Application-layer authentication and authorization after TLS.

Do not assume every JSSE configuration automatically checks certificate revocation. In the common PKIX setup using **TrustManagerFactory.init(KeyStore)**, JSSE documentation notes that revocation checking is disabled by default; to ensure revocation checking, design and configure PKIX/CRL/OCSP appropriately and verify with tests.

## 17. Inspecting Certificates with X509Certificate

Java provides **java.security.cert.X509Certificate** to read certificate attributes.

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;

static void inspectCertificate(Path path) throws Exception {
    CertificateFactory factory =
        CertificateFactory.getInstance("X.509");

    try (InputStream in = Files.newInputStream(path)) {
        X509Certificate certificate =
            (X509Certificate) factory.generateCertificate(in);

        System.out.println(
            "Subject: " + certificate.getSubjectX500Principal()
        );
        System.out.println(
            "Issuer: " + certificate.getIssuerX500Principal()
        );
        System.out.println(
            "NotAfter: " + certificate.getNotAfter()
        );
        System.out.println(
            "SAN: " + certificate.getSubjectAlternativeNames()
        );

        certificate.checkValidity();
    }
}
~~~

**checkValidity()** only checks whether the current time falls within the certificate's validity period. It **does not** automatically verify the chain to a trusted CA, certificate chain signatures, key usage, hostname identity, or revocation policy.

Also do not build a custom “TLS verifier” out of a few calls to **getSubjectAlternativeNames()** and **checkValidity()**. Use standard JSSE `TrustManager` + endpoint identification when establishing real connections.

## 18. Common TLS Errors

| Error / Symptom | Possible Causes | Proper Remediation |
|---|---|---|
| **PKIX path building failed** | Missing trust anchor or misconfigured intermediate/chain | Inspect chain, issuer, truststore, and CA via trusted channel |
| **unable to find valid certification path** | Trust manager cannot build a valid path | Verify root/intermediate certificates and trust anchors |
| **No subject alternative DNS name matching ...** | SAN does not include requested hostname | Issue certificate with matching SAN or connect to the right hostname |
| **No subject alternative names present** | Certificate lacks appropriate SAN | Issue a new certificate with SAN |
| **CertificateExpiredException** | Past **NotAfter** | Replace/rotate certificate on time |
| **CertificateNotYetValidException** | Before **NotBefore** or skewed system clock | Check issuance date and system clock |
| **bad_certificate / certificate_unknown** | Peer rejected certificate/chain | Check CA, EKU, chain, client-auth policy |
| **handshake_failure** | Algorithm/cert/cipher/policy mismatch or missing client certificate | Cross-check TLS configs, mTLS, and safe logs |
| **protocol_version** | No mutually permitted protocol version | Upgrade peer to support current TLS |
| **UnrecoverableKeyException** | Wrong private key password or unloadable entry | Verify alias, keystore password, and key password |
| **KeyStoreException / IOException on load** | Wrong file format, password, permissions, or path | Check PKCS12, path, ACLs, and secret provisioning |
| Works on laptop but fails in container | Different JDK truststore, clock, CA, or base image | Compare actual runtime and trust configuration |
| CA in truststore yet hostname still fails | Trust chain and hostname are separate checks | Fix SAN/hostname; never disable hostname checking |

### 18.1. `PKIX path building failed` Does Not Mean “Just Import the Leaf”

Possible causes include:

- The certificate was signed by a CA the client is not configured to trust.
- The server omitted a required intermediate certificate.
- The chain contains an expired certificate or one invalid under policy.
- Key/signature algorithms are blocked by JDK security policy.
- Truststore misconfigured to the wrong file, wrong password, or empty store.

Blindly importing a **leaf certificate** received over the network into a truststore is not a general solution. Doing so can turn an attacker-supplied certificate into a trusted identity in future configurations.

## 19. Safe Diagnostics with keytool and JSSE Debug

### 19.1. Inspecting Endpoint Certificates

~~~bash
keytool -printcert -sslserver api.example.com:443
~~~

This command inspects the certificate presented by the endpoint at connection time. **It does not replace trust and hostname verification in the application.**

Inspect the application's own truststore file:

~~~bash
keytool -list -v -keystore app-trust.p12 -storetype PKCS12
~~~

Cross-check:

1. Is the intended trust anchor present?
2. Does the server certificate have a SAN for the real hostname?
3. Are validity dates and the certificate chain accurate?
4. Are key usage, CA basic constraints, and algorithms valid?
5. Was a lab truststore or stale config accidentally used?

### 19.2. JSSE Debug

To investigate handshake issues in a **controlled test environment**, you can enable:

~~~bash
java -Djavax.net.debug=ssl,handshake,trustmanager TrustedHttpsClient app-trust.p12 https://api.example.com/
~~~

Or when diagnosing certificate paths:

~~~bash
java -Djava.security.debug=certpath TrustedHttpsClient app-trust.p12 https://api.example.com/
~~~

**Never enable verbose handshake debugging by default in production.** Debug output may expose certificate details, endpoints, connection metadata, or diagnostic data unsuitable for public logs.

Never log passwords, private keys, token values, or full sensitive requests/responses solely to debug TLS.

## 20. Testing Both Success and Failure Cases

For an HTTPS client with custom trust configuration, test everything that **must be rejected**:

| Test | Scenario | Expected Result |
|---|---|---|
| 1 | Unexpired cert, valid chain, matching SAN, trusted CA | TLS succeeds |
| 2 | Certificate issued by untrusted CA | TLS fails |
| 3 | Trusted CA but SAN mismatches hostname | TLS fails |
| 4 | Expired certificate | TLS fails |
| 5 | Server omits required intermediate | Fails if client cannot build path |
| 6 | Server uses policy-prohibited algorithm | TLS fails |
| 7 | mTLS server requires client cert but client lacks one | Handshake rejected per configuration |
| 8 | Client cert passes trust check but lacks API permission | Authorization layer rejects |
| 9 | Wrong/missing truststore path | Valid trust config cannot initialize |
| 10 | HTTPS endpoint redirects to a different name | Re-verify identity and target policy |

Use a **controlled HTTPS test server**, dedicated lab certificates, and appropriate clock/CA fixtures. Never build tests relying on public websites whose certificates can change at any time.

### 20.1. Distinguishing Unit Tests from Integration Tests

**Unit tests** can verify URI validation logic, truststore selection, configuration parsing, and business rules.

**Integration tests** must execute a real TLS handshake to prove:

- The JSSE trust manager actually rejects untrusted certificates.
- Hostname verification actually catches SAN mismatches.
- mTLS actually requires a matching private key and certificate chain.
- Timeouts, identity, and HTTP requests work properly with the server.

Never mock away all TLS components and conclude the program verifies servers properly.

## 21. Certificate Management in Production

A long-lived operational design requires policy rather than just password-protected files.

### 21.1. Separation of Responsibilities

- **PKI / infrastructure team:** issues, rotates, and revokes CA/leaf certificates.
- **Application team:** selects trust anchors, configures endpoints, and enforces permissions.
- **Operations team:** protects private keys, manages file/secret permissions, and monitors expiration.
- **Security team:** sets TLS version, cipher suite, revocation, and audit policies.

### 21.2. Rotation

Never wait until **NotAfter** to replace a certificate. Plan re-issuance, certificate chain updates, and client interoperability checks well ahead of expiry.

Do not assume overwriting a **.p12** file automatically updates every already-created **SSLContext/HttpClient**. Depending on loading and caching, the application may need to recreate contexts/clients or use framework-provided reload hooks.

### 21.3. Protecting Private Keys

- Keep private keys in a suitable secrets store or HSM.
- Restrict ACLs on files containing private keys.
- Never commit **.p12**, **.key**, private PEMs, or passwords to Git.
- Never embed real passwords in CLI arguments, container images, or logs.
- On signs of key compromise, follow revocation/rotation incident procedures.

### 21.4. Do Not Over-Expand Trust

Adding a new CA to a truststore means the client can trust valid certificates that CA is permitted to issue under verification rules.

Therefore, truststores for private services should be **least-privilege and tightly scoped**. Trusting every CA across an entire internal network is not a minimal policy by default.

## 22. TLS Security Checklist

Before releasing a Java application that calls HTTPS, check:

- [ ] Uses **https://** URIs and expected hostnames.
- [ ] Server certificates have **SANs** matching accessed hostnames/IPs.
- [ ] Chain validates to an approved trust anchor.
- [ ] No **trust-all** code, unconditional `true` `HostnameVerifier`, or flags disabling hostname verification.
- [ ] Certificates are within validity and match key usage/EKU.
- [ ] TLS versions/algorithms comply with Java 27 and organizational policy.
- [ ] If using a private CA, custom truststore CA fingerprints were independently verified.
- [ ] If using mTLS, clients hold private keys and the server authenticates/authorizes client identity.
- [ ] Passwords and private keys are supplied securely, never hardcoded.
- [ ] Policies exist for rotation, certificate expiry alerts, and revocation where needed.
- [ ] HTTP client enforces timeouts, redirect policies, and URI validation for untrusted inputs.
- [ ] Integration tests cover both valid certificates **and** failure cases that must be rejected.
- [ ] TLS debug logging is access-controlled and disabled after investigation.

## 23. Practice Lab

Build a lab consisting of a **localhost HTTPS server**, **lab truststore**, and **HttpClient**:

1. Create keystore **dev-server.p12** containing a private key and certificate with **SAN=DNS:localhost,IP:127.0.0.1**.
2. Export the public certificate and verify its **SHA-256 fingerprint**.
3. Import the certificate into **dev-trust.p12** after verification.
4. Run **LocalHttpsServer** on loopback port 8443.
5. Call **https://localhost:8443/** with **TrustedHttpsClient** and confirm the connection succeeds.
6. Try a hostname absent from SAN (mapped to the lab server) and confirm TLS rejects it even though the truststore did not change.
7. Try an empty truststore or one missing the matching certificate and observe the PKIX error.
8. Generate a new certificate with a different validity and SAN to practice reading **keytool -printcert** and **-list -v**.
9. Compare **HttpClient** against **SSLSocket** with endpoint identification **HTTPS** enabled.
10. Write a report distinguishing **chain untrusted**, **hostname mismatch**, **certificate expired**, and **mTLS client certificate missing**.

### Self-Check Questions

1. Does a truststore hold private keys or only trusted certificates? Are there exceptions by `KeyStore` entry type?
2. Why does trusting a CA still prevent website A's certificate from representing website B?
3. How do SAN and CN differ in modern HTTPS certificates?
4. What is the difference between **KeyManagerFactory** and **TrustManagerFactory**?
5. In which HTTPS scenario does a client need a private key keystore?
6. Why is importing arbitrary certificates downloaded from the network dangerous?
7. Does an `SSLContext` loaded with a custom truststore automatically retain default public roots?
8. When using raw **SSLSocket**, what mechanism must be enabled before handshake to verify hostnames?
9. Why is **X509Certificate.checkValidity()** insufficient to verify an HTTPS endpoint?
10. When the JVM reports **PKIX path building failed**, which components should you investigate?

## 24. Key Takeaways

- **TLS** provides a secure transport channel; **server identity verification** requires both a trusted certificate chain and a matching hostname.
- **X.509 certificates** carry public keys and signed metadata; **private keys** must stay separate.
- **SAN** declares the DNS/IP names a certificate serves; never rely on CN as a substitute in new configurations.
- **PKCS12** is the recommended keystore format on Java 27; avoid creating new JKS files unless explicit compatibility demands it.
- **KeyStore** is an abstraction that can store **PrivateKeyEntry**, **TrustedCertificateEntry**, and other entry types.
- **KeyManagerFactory** supplies the endpoint's own identity; **TrustManagerFactory** verifies the remote peer's trustworthiness.
- **SSLContext** wires together key managers, trust managers, and TLS configuration.
- **HttpClient** verifies HTTPS hostnames by default; configuring a custom truststore does not mean turning off hostname verification.
- Low-level **SSLSocket/SSLEngine** requires configuring endpoint identification explicitly to verify hostnames per HTTPS.
- **mTLS** adds client certificate/private key authentication and requires server-side validation, but does not replace authorization.
- Never accept all certificates, disable hostname verification, or re-enable weak protocols/algorithms to “fix” TLS errors.
- In production, protect private keys, verify CA fingerprints, manage certificate lifecycles, and write tests for cases that must be rejected.

## References

- [Java SE 27 — Java Secure Socket Extension (JSSE) Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html)
- [Java SE 27 — Java Cryptography Architecture (JCA) Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html)
- [Java SE 27 API — KeyStore](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/KeyStore.html)
- [Java SE 27 — keytool Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/keytool.html)
- [Java SE 27 API — X509Certificate](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/cert/X509Certificate.html)
- [Java SE 27 API — SSLContext](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/net/ssl/SSLContext.html)
- [Java SE 27 API — SSLParameters](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/net/ssl/SSLParameters.html)
- [Java SE 27 API — KeyManagerFactory](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/net/ssl/KeyManagerFactory.html)
- [Java SE 27 API — TrustManagerFactory](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html)
- [Java SE 27 API — X509ExtendedTrustManager](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/net/ssl/X509ExtendedTrustManager.html)
- [Java SE 27 API — HttpClient.Builder](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.Builder.html)
- [Java SE 27 — Security Providers and TLS Algorithms](https://docs.oracle.com/en/java/javase/27/security/oracle-providers.html)
- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280)
