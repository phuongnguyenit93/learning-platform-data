# Distinguishing Private Key Stores from Trust Stores — Root Certificates, Java KeyStore, and TLS

## 1. Core Question

When configuring HTTPS, TLS, or mutual TLS (mTLS) for a Java application, we frequently encounter two names:

- **Keystore / identity store:** where the application accesses its **private key** along with the **certificate chain authenticating its own identity**.
- **Truststore / trust store:** where the application finds the **certificates or trust anchors** it trusts to **verify the identity of the connecting peer**.

This is a **separation by security role**, not necessarily two different file types. Both are typically **`java.security.KeyStore`** in **PKCS#12** format. Technically, a single file can still hold both key entries and trusted certificate entries; Java does not automatically assign an "identity store" role solely from the `.p12` extension.

The context of this lesson is **"Root Certificates"** in Java 10, under the topic **"Distinguishing Private Key Stores from Trust Stores."** A related milestone in **Java 10 — JEP 319: Root Certificates** was that OpenJDK received a default set of root CA certificates in `cacerts`. However, **actual trust anchors vary by JDK vendor, updates, and governance policies**; do not treat Java 10's CA list as a fixed list for modern Java.

**Easy rule to remember:**

> **Identity keystore:** "Who am I? For which certificate can I prove I possess the corresponding private key?"  
> **Truststore:** "Which CAs/certificates do I trust to verify the other party's certificate?"

### Objectives After This Lesson

- Distinguish **private key**, **public key**, **X.509 certificate**, **root CA**, **intermediate CA**, and **server/client leaf certificate**.
- Distinguish `KeyStore.PrivateKeyEntry`, `KeyStore.TrustedCertificateEntry`, and the roles of `KeyManager` / `TrustManager`.
- Understand the **certificate chain** presented by the identity-proving party and the **trust anchor** chosen by the verifying party.
- Grasp the relationship between private-key stores, root certificate stores, and the JDK's default **`cacerts`**.
- Know that **PKCS12** is the default and recommended format since **JDK 9**, without continuing to recommend JKS as the default choice for new stores.
- Understand JSSE configuration via `javax.net.ssl.keyStore`, `javax.net.ssl.trustStore`, and their respective factories.
- Understand that standard HTTPS authenticates only the server; **mTLS** has both sides presenting certificates.
- Distinguish **trusting a CA** from **directly trusting a leaf certificate** and the risks of overly broad trust.
- Practice using `keytool` to create a test root CA, generate a server key, sign a certificate, and create two PKCS12 stores with different roles.
- Run a **Java 17+** program that performs an actual TLS handshake over loopback, enables hostname verification, and prints exact stdout.
- Know how to diagnose `PKIX path building failed`, `UnrecoverableKeyException`, `No subject alternative names`, and TLS configuration errors.
- Manage passwords, private keys, CA trust, expired certificates, recovery, and rotation according to current best practices.

**Special Note:** Use only knowledge that still applies to modern Java/JSSE. Legacy TLS protocol versions, weak algorithms, and "trust-all certificates" settings are **not** considered production fixes.

## 2. PKI Components to Understand First

### 2.1. Private Key and Public Key

In an asymmetric key pair:

- **Private key:** secret data allowing signature creation or cryptographic operations per algorithm. Must be protected.
- **Public key:** a key that can be shared to verify signatures or support the appropriate protocol; embedded in an X.509 certificate.

If you have an RSA private key and a certificate, **simply putting both into the same file does not make them a valid pair**. The public key in the certificate must correspond to the private key, and the certificate's intended usage must match.

**Never** export a private key and put it into a truststore just to "make the client trust the server." Verifying a server does not require the client to possess the private key of the server or of the CA that signed the server.

### 2.2. What Is an X.509 Certificate?

An X.509 certificate may contain:

- **Subject:** certified identity information.
- **Issuer:** the entity that issued/signed the certificate.
- **Subject public key:** the subject's public key.
- **Validity:** `NotBefore` and `NotAfter`.
- **Signature:** the issuer's signature, or self-signed in some cases.
- **Extensions:** such as `BasicConstraints`, `KeyUsage`, `ExtendedKeyUsage`, `SubjectAlternativeName`, certificate policies, and other constraints.

**A certificate does not contain a private key.** A normal `server.crt` or `root-ca.cer` file contains the certificate's public data, not the corresponding private key.

### 2.3. Root Certificate, Intermediate Certificate, and Leaf Certificate

A common TLS chain:

~~~text
ROOT CA (root certificate)
  Subject = Demo Root CA
  configured by the application as a trust anchor
          |
          | signs or certifies intermediate CA
          v
INTERMEDIATE CA
  permitted to sign leaf certificates per constraints
          |
          | signs leaf certificate
          v
END-ENTITY / LEAF CERTIFICATE
  SAN = DNS:api.example.com
  EKU = serverAuth
  Server's public key
          |
          | Matching private key, possessed only by the server
          v
TLS SERVER
~~~

A **Root CA certificate** is usually self-signed, yet **"self-signed" does not automatically mean "trusted."** Trust comes from the user/application/administrator **accepting it as a trust anchor**, after verifying its provenance and policy.

An **Intermediate CA** is generally not automatically trusted simply for having "CA" in its name. It is validated through a valid certification path to a trust anchor, or configured for direct trust by a system under a specific policy.

A **Leaf certificate** is the certificate of the endpoint presenting its identity. The server needs the **matching private key** to prove its right to use that identity in TLS.

### 2.4. A Trust Anchor Does Not Have to Be a Self-Signed Certificate

Java provides the **`java.security.cert.TrustAnchor`** class, which can represent a trusted CA via:

- An accepted X.509 certificate, or
- A CA name and public key along with related constraints.

Hence **a trust anchor is a trust-configuration decision**, not a comparison checking whether a cert is self-signed. A truststore may contain **trusted certificates that are not root CAs** per system requirements; doing so changes the trust scope and requires caution.

## 3. Quick Comparison: Identity Keystore vs. Truststore

| Criterion | Identity keystore | Truststore |
| --- | --- | --- |
| Primary purpose | Provides the **JVM's own identity and private key** to present to the peer. | Provides **trust anchors/trusted certificates** to verify the peer. |
| Core data | **Private key + corresponding certificate chain**. | **Public X.509 certificates**, usually root CAs. |
| Typical entry type | `PrivateKeyEntry`. | `TrustedCertificateEntry`. |
| Common Java API | `KeyManagerFactory` → `KeyManager[]`. | `TrustManagerFactory` → `TrustManager[]`. |
| Which side uses it? | Server normally; client if mTLS/client authentication. | Client when verifying server; server if mTLS. |
| Needs CA's private key? | **No** for a normal server: only needs the server's private key. | **No**: only needs the root CA **certificate/public key**. |
| Sent over TLS? | The **certificate chain** may be sent; the private key is **never sent**. | **Never sends the entire truststore** to the peer. |
| Access permissions | Highly sensitive: private key must be protected by password, file permissions, HSM if needed. | Contains no private key in standard configs, though modifying trust anchors poses impersonation risk. |
| Common file format | `.p12` / `PKCS12`. | `.p12` / `PKCS12`, or the JDK's `cacerts` store. |
| Filenames | `server-identity.p12`, `client-identity.p12`... | `client-trust.p12`, `server-trust.p12`... |

**Important exception:** `KeyStore` is an API storing **multiple entry types**; there is no separate Java `TrustStore` class. An identity store can also hold a `TrustedCertificateEntry` to build the certificate chain; a file ending in `.p12` does not guarantee it contains only keys or only trusted certs.

In the lab, `server-identity.p12` holds a `PrivateKeyEntry` and a public root certificate entry to assist chain building. `client-trust.p12` holds only the root certificate, **with no private key**. It is each store's role in `KeyManagerFactory` or `TrustManagerFactory` that determines how it is used.

## 4. Java KeyStore: Model of Entry Types

The primary API is **`java.security.KeyStore`**. Relevant entries:

### 4.1. `KeyStore.PrivateKeyEntry`

Contains a **`PrivateKey` and its corresponding `Certificate[]` chain**, where the private key is secret information. In TLS, `KeyManager` can select an appropriate alias and use the private key during the handshake when proving identity.

Example alias:

~~~text
Alias name: server
Entry type: PrivateKeyEntry
Certificate chain length: 2
~~~

The chain has **2** elements in the lab because the endpoint certificate was signed directly by the test root CA. In real infrastructure, the chain typically has **leaf + one or more intermediate CAs**, and the root does not necessarily have to be sent in the handshake.

Note: a private key entry is not necessarily used for a TLS server; it may be used for document signing, client authentication, or other purposes, depending on `KeyUsage`/`ExtendedKeyUsage`/application.

### 4.2. `KeyStore.TrustedCertificateEntry`

Contains **a public certificate imported into the truststore as a trusted certificate**:

~~~text
Alias name: demo-root
Entry type: trustedCertEntry
~~~

This entry **contains no private key**. When Java builds a certification path under PKIX, trusted certificates can serve as anchors according to trust manager/validator configuration.

Do not confuse **`trustedCertEntry`** with a **`PrivateKeyEntry` holding a certificate chain**: both contain certificates, yet only one holds a private key.

### 4.3. `KeyStore.SecretKeyEntry`

`KeyStore` can also hold symmetric keys in a `SecretKeyEntry`. This type is useful for certain cryptographic tasks, yet **is not** what a certificate-based TLS `X509KeyManager` needs to present an X.509 server certificate.

### 4.4. Two Safe Inspection Methods

~~~java
KeyStore store = KeyStore.getInstance("PKCS12");
// After loading the proper file and password:
boolean identityEntry = store.entryInstanceOf(
        "server", KeyStore.PrivateKeyEntry.class);
boolean trustedCertificate = store.entryInstanceOf(
        "demo-root", KeyStore.TrustedCertificateEntry.class);
~~~

This is an **illustrative snippet**, not yet a standalone program because `store` needs `load` and exception handling. A later section has a complete, tested Java 17+ program.

Other methods:

- `isKeyEntry(alias)`: whether the alias is a key entry.
- `isCertificateEntry(alias)`: whether the alias is a trusted certificate entry.
- `getCertificateChain(alias)`: the certificate chain of a key entry when present.
- `getCertificate(alias)`: the certificate associated with the alias per entry type.
- `getEntry(alias, protection)`: retrieves the entry with appropriate protection if a real application needs access.

**Do not print `PrivateKey.getEncoded()`, do not log private keys, and do not carelessly expose aliases/filenames if they contain sensitive information.**

## 5. One-Way TLS: Server and Client Play Different Roles

Common HTTPS scenario:

~~~text
         HTTPS CLIENT                              HTTPS SERVER
   +-----------------------+                 +-------------------------+
   | client-trust.p12      |                 | server-identity.p12     |
   | Root CA public cert   |                 | Server private key      |
   | (TrustManager)        |                 | Server cert + chain     |
   +-----------+-----------+                 +------------+------------+
               |                                          |
               |  ClientHello                         ServerHello / Certificate
               |<-----------------------------------------|
               |         server certificate chain          |
               |                                          |
               |  TrustManager verifies path and policy   |
               |  HTTPS hostname verification via SAN    |
               |                                          |
               |  TLS key agreement / handshake completes |
               +------------------------------------------+
~~~

In this scenario:

1. **The server** needs credentials: a private key and corresponding certificate chain.
2. **The client** needs a set of trust anchors to verify the server.
3. The server **does not send its private key**; it proves possession through cryptographic operations during the handshake.
4. The client **does not send its truststore**; it uses its local truststore.
5. HTTPS also requires **hostname verification**, typically based on Subject Alternative Name (SAN), alongside certificate chain validation.
6. The TLS handshake uses modern mechanisms permitted by the JDK; this lesson does not advise re-enabling disabled protocols or algorithms.

**Consequence:** Installing a public root certificate into the client truststore can enable the client to trust **server certificates issued by that CA**, provided the certificate chain and validation policy are valid. There is **no need** to copy `server-identity.p12` containing the private key from the server to the client.

### 5.1. Why Does a Truststore **Not** Replace Hostname Verification?

Suppose a server presents a valid certificate signed by a trusted CA, yet its SAN is `api.other.example` while the client connects to `payments.example`. **Trusting the CA does not mean the hostname matches.**

In Java, `X509ExtendedTrustManager` and HTTPS/JSSE mechanisms can enforce endpoint identity checking. With a manually created `SSLSocket`, you can configure:

~~~java
SSLParameters p = socket.getSSLParameters();
p.setEndpointIdentificationAlgorithm("HTTPS");
socket.setSSLParameters(p);
socket.startHandshake();
~~~

This is an **illustrative snippet**; `socket` must be an already-created `SSLSocket`. The lab below applies this on a real socket. **Never** skip hostname verification when the system reports a name error.

### 5.2. Does Every TLS Server Send the Root CA Certificate?

**No.** Servers typically send the **leaf + intermediate certificates** needed for the client to build a trust path; the root CA is usually already in the client's truststore. A server may include or omit the root depending on configuration, yet doing so **does not make the root trusted** if the client has not chosen it as a trust anchor.

Do not take the list of certificates sent by a server and **automatically import all of them** into the truststore. Always verify provenance and the CA scope to trust first.

## 6. Mutual TLS (mTLS): Each Side Both Presents Identity and Verifies the Peer

With **mTLS**, both sides need both roles:

| Side | Identity keystore | Truststore |
| --- | --- | --- |
| **Server** | Server's private key + certificate chain. | Root/intermediate trust anchors to verify the **client certificate**. |
| **Client** | Client's private key + certificate chain. | Root/intermediate trust anchors to verify the **server certificate**. |

Diagram:

~~~text
CLIENT                                          SERVER
  client identity key + chain     ---->        server trust manager
  client trust manager            <----        server identity key + chain
       |                                           |
       +-------- TLS mutual authentication --------+
~~~

In JSSE:

- The server typically calls `SSLServerSocket.setNeedClientAuth(true)` or the equivalent configuration on `SSLEngine`/framework.
- The client needs a `KeyManager` with an appropriate client identity if the server requires a certificate.
- The server needs a `TrustManager` with trust anchors accepting the client CA.
- Both sides must check proper **certificate usage**, validity period, policies, and identity per business requirements.
- The client still must verify the server just like standard HTTPS.

**Do not confuse:** When client authentication is not enabled, the client does not necessarily need a private-key keystore. When mTLS is enabled, having only a truststore is **not enough** for the client to prove its own identity.

## 7. `KeyManagerFactory` and `TrustManagerFactory` in JSSE

Java Secure Socket Extension (JSSE) separates responsibilities using two manager types:

| API | Responsibility | Common data source |
| --- | --- | --- |
| **`KeyManagerFactory`** | Creates `KeyManager` to select **the running party's own private key and certificate chain**. | Identity keystore. |
| **`TrustManagerFactory`** | Creates `TrustManager` to decide **whether to accept the peer's certificate**. | Truststore. |
| **`SSLContext`** | Uses managers to create sockets/engines and run TLS. | `SSLContext.init(keyManagers, trustManagers, random)`. |
| **`X509ExtendedKeyManager`** | Can select identity based on connection/SNI/signature algorithms. | Suitable key entries. |
| **`X509ExtendedTrustManager`** | Can verify certificate chains in socket/engine and endpoint context. | Trust anchors plus policies. |

Pattern:

~~~java
KeyManagerFactory kmf =
        KeyManagerFactory.getInstance(KeyManagerFactory.getDefaultAlgorithm());
kmf.init(identityStore, identityKeyPassword);

TrustManagerFactory tmf =
        TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
tmf.init(trustStore);

SSLContext context = SSLContext.getInstance("TLS");
context.init(kmf.getKeyManagers(), tmf.getTrustManagers(), null);
~~~

This is a **configuration pattern**, omitting initialization of `identityStore`, `trustStore`, and `identityKeyPassword`. The lab section uses the complete APIs.

### 7.1. Typical HTTPS Client Configuration

A client that only needs to verify the server and does not present a client certificate can initialize:

~~~java
SSLContext clientContext = SSLContext.getInstance("TLS");
clientContext.init(null, tmf.getTrustManagers(), null);
~~~

In this context, `null` in the **key managers** position means no personal credentials are supplied through that array; **it does not mean disabling server authentication**. The trust managers still operate.

### 7.2. Typical Server Configuration

An HTTPS server that does not require client authentication can initialize:

~~~java
SSLContext serverContext = SSLContext.getInstance("TLS");
serverContext.init(kmf.getKeyManagers(), null, null);
~~~

Here the server has identity key managers; a default trust manager may be selected by the provider, yet **calling this must not be mistaken for enabling mTLS**. Only when server configuration requests/requires client auth must a client certificate be presented and checked through that workflow.

### 7.3. Never Write a TrustManager That Accepts All Certificates

Some old examples disable `checkServerTrusted` and accept every certificate just to "get rid of the PKIX error." That is a **security vulnerability**, as it breaks server authentication and creates a man-in-the-middle opportunity.

Proper practice is:

1. Inspect the chain presented by the server.
2. Check certificate validity, SAN, expiration, algorithms, and issuer.
3. Verify the CA public certificate is authorized to be trusted.
4. Place the **right, verified** trust anchor into the truststore or fix the PKI configuration.
5. Never skip hostname validation to make the protocol "work."

## 8. Formats: PKCS12 and JKS Are **Not** Names of Two Roles

Since **JDK 9**, **`PKCS12`** is the default keystore type in Java/JDK. Oracle Java SE 25 continues to recommend PKCS12. It can store private keys, certificates, and secret entry types supported by the provider.

`JKS` is a Java-proprietary format that has existed for a long time. Legacy systems may still use it, yet you should not **choose JKS simply because of Java 8 examples** when creating new keystores.

| Concept | Example | Key point to remember |
| --- | --- | --- |
| **Store role** | Identity keystore, truststore. | Defines **data and intended use**. |
| **Store format** | PKCS12, JKS, PKCS11 (provider-backed). | Defines **how keys/certs are stored and accessed**. |
| **File extension** | `.p12`, `.pfx`, `.jks`, `cacerts`. | Merely a naming convention; does not reliably reflect actual format. |
| **Entry type** | `PrivateKeyEntry`, `TrustedCertificateEntry`. | Must be inspected with `keytool -list -v` or the Java `KeyStore` API. |
| **Trust policy** | Which Root CAs are trusted, which hostnames are accepted. | Cannot be inferred from the file extension. |

### 8.1. Why Not Conclude `.jks` Holds Private Keys and `.p12` Is a Truststore?

Both formats can hold multiple entry types depending on the provider. Some files ending in `.jks` are actually PKCS12 under the hood due to non-standard naming.

When diagnosing, run:

~~~bash
keytool -list -v -storetype PKCS12 -keystore server-identity.p12
~~~

The tool may prompt for a password. Do not treat file extensions as a contract. **Do not print private key material** in bug reports; `keytool -list` is primarily used to observe entry types, aliases, and certificate metadata.

### 8.2. HSM/PKCS11 Remains Relevant Today

In environments with an HSM or smartcard, the private key may be stored inside a **cryptographic token**, and `KeyStore` accesses it via the **PKCS11 provider** instead of a regular `.p12` file.

Therefore, defining a keystore as "necessarily a file on disk" is too narrow. Its role remains **supplying key material and an identity chain**; how the private key is stored depends on the threat model, provider, and system capabilities.

## 9. JDK Default Root Certificates: JEP 319, `cacerts`, and `jssecacerts`

### 9.1. Java 10 — JEP 319

**JEP 319 — Root Certificates** added a default set of root CA certificates to OpenJDK distributions so Java TLS clients can validate certificate chains of public services when no custom truststore is supplied.

However:

- **JDK 10 does not generate root CA private keys for applications.**
- `cacerts` is a **trusted certificate store**, not a server private-key store.
- The root CA list changes across JDK releases, vendors, security updates, and compliance needs.
- Do not import an untrusted certificate into `cacerts` solely because you hit a TLS error.

### 9.2. Where JSSE Finds the Default Truststore

According to **SunJSSE** documentation in Oracle Java SE 25, when using the default trust manager and **not** specifying `javax.net.ssl.trustStore`:

1. JSSE may look for `java.home/lib/security/jssecacerts` if that file exists.
2. If not, JSSE looks for `java.home/lib/security/cacerts`.
3. When no suitable trust material is found, default behavior depends on the provider; do not assume every server certificate connection is accepted.

`jssecacerts` allows configuring a JSSE-specific trust store; `cacerts` is the root certificate store typically distributed with the JDK.

To safely list the JDK-provided CA store:

~~~bash
keytool -list -cacerts
~~~

The command may ask for a password to verify store integrity. **There is no need** to modify the original `cacerts` file just to follow this lesson.

### 9.3. An Explicit Truststore **Does Not Automatically Add** Roots from `cacerts`

When setting:

~~~text
-Djavax.net.ssl.trustStore=client-trust.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

the default JSSE trust manager normally uses the **specified file** as its truststore. Do not assume it automatically merges all CAs in `cacerts` with `client-trust.p12`.

**Important consequence:** A truststore containing only an internal root CA can cause connections to external websites to fail with `PKIX path building failed` because the public CAs normally in `cacerts` are absent. To trust both CA sets, prepare valid trust material per application policy or configure trust managers explicitly; **do not add arbitrary CAs carelessly**.

### 9.4. A Wrong Explicit Truststore Path Is Also Dangerous

According to SunJSSE documentation, if `javax.net.ssl.trustStore` is set yet the path **does not exist**, the default trust manager may be created with an **empty keystore** rather than falling back to `cacerts`.

Thus when encountering `PKIX path building failed`, check **file mounts/paths/permissions** before blaming the server's certificate. This case is especially common in Docker/Kubernetes when an app starts with a configured truststore path whose volume was not properly mounted.

## 10. Lab: Creating a Root CA, Server Identity, and Client Truststore with `keytool`

The lab will produce the following artifacts:

~~~text
ca-private.p12          PRIVATE — root CA private key, used only for signing in the lab
demo-root.cer           PUBLIC — exported root CA certificate
server-identity.p12     PRIVATE — server private key + signed certificate chain
client-trust.p12        PUBLIC CERTS — trusted root CA certificate, no private key
server.csr              PUBLIC request — request to issue server certificate
server-signed.cer       PUBLIC — server leaf certificate signed by demo root
~~~

**Verified environment:** HotSpot/OpenJDK **24.0.2**, Java 17+ compatible Java program, using `keytool` bundled with the JDK.

**Important for security:** All passwords such as `DemoOnly123` are strictly for the **local lab**. Do not use this password outside the lab, and never copy commands containing passwords into production/CI logs. `keytool` can accept passwords via prompt or appropriate protection mechanisms; in real environments use secrets management/HSM, access controls, and rotation policies.

### 10.1. Step 1 — Generate a **Lab-Only** Root CA

In an **empty directory dedicated** to this lesson:

~~~bash
keytool -genkeypair -alias demo-root -keyalg RSA -keysize 3072 -sigalg SHA256withRSA -dname "CN=DemoRoot,O=Example" -ext "BC:c=ca:true" -ext "KU:c=keyCertSign,cRLSign" -validity 365 -keystore ca-private.p12 -storetype PKCS12 -storepass DemoOnly123 -keypass DemoOnly123 -noprompt
~~~

Meaning:

- `-genkeypair`: creates an RSA public/private key pair.
- `-keysize 3072` and `SHA256withRSA`: chooses parameters strong enough for a modern example.
- `-dname`: Subject name of the test root CA.
- `BC:c=ca:true`: Basic Constraints for a CA, marked critical.
- `KU:c=keyCertSign,cRLSign`: KeyUsage for a CA signing certificates/CRLs.
- `-keystore ca-private.p12`: holds the **root CA private key**.
- `-storetype PKCS12`: selects the store format.
- `-validity 365`: 365-day validity, lab only.

**Do not copy `ca-private.p12` onto production servers or clients.** A CA private key is one of the most strictly protected assets in PKI.

### 10.2. Step 2 — Export the **Public Certificate** of the Root CA

~~~bash
keytool -exportcert -alias demo-root -keystore ca-private.p12 -storetype PKCS12 -storepass DemoOnly123 -rfc -file demo-root.cer
~~~

`demo-root.cer` holds the **root CA certificate** in PEM format thanks to `-rfc`, without the private key. You can inspect its details:

~~~bash
keytool -printcert -file demo-root.cer
~~~

For real CA certificates, always verify the **SHA-256 fingerprint** and published source through an independent trusted channel before adding to a trust store. In the lab, we created the CA ourselves so we know its source.

### 10.3. Step 3 — Generate the Server Identity Keypair

~~~bash
keytool -genkeypair -alias server -keyalg RSA -keysize 3072 -sigalg SHA256withRSA -dname "CN=localhost,O=Example" -ext "SAN=dns:localhost,ip:127.0.0.1" -validity 365 -keystore server-identity.p12 -storetype PKCS12 -storepass DemoOnly123 -keypass DemoOnly123 -noprompt
~~~

This creates a `PrivateKeyEntry` named `server` with a private key and a **temporary self-signed certificate** (not yet signed by the demo root). The SAN includes both `DNS:localhost` and `IP:127.0.0.1` so the TLS lab can enable hostname checking against the IPv4 loopback address.

**Warning:** `CN=localhost` cannot substitute for SAN in modern TLS guidance. Always issue the exact SAN matching the hostname/IP clients will connect to.

### 10.4. Step 4 — Generate a CSR Requesting the CA to Sign the Server Certificate

~~~bash
keytool -certreq -alias server -keystore server-identity.p12 -storetype PKCS12 -storepass DemoOnly123 -file server.csr
~~~

`server.csr` contains request details and the public key/identity; **not the private key**. In a real PKI workflow, the CSR goes through CA approval flows rather than self-issuance using a root key on an application machine.

### 10.5. Step 5 — Test Root CA Signs the Server Certificate

~~~bash
keytool -gencert -alias demo-root -keystore ca-private.p12 -storetype PKCS12 -storepass DemoOnly123 -infile server.csr -outfile server-signed.cer -rfc -validity 120 -ext "SAN=dns:localhost,ip:127.0.0.1" -ext "KU:c=digitalSignature,keyEncipherment" -ext "EKU=serverAuth"
~~~

The new end-entity certificate has:

- Issuer `DemoRoot`.
- SAN for `localhost` and `127.0.0.1`.
- KeyUsage and EKU suitable for **TLS server authentication** in the example.
- Certificate signature by the CA private key in `ca-private.p12`.

**Note:** This command signs a leaf certificate in a minimal lab PKI. In production, you should normally use a CA system managing issuance policy, auditing, rotation, and revocation rather than placing a root private key inside every application build workflow.

### 10.6. Step 6 — Load the Public Root into the Identity Store to Build the Chain

~~~bash
keytool -importcert -alias demo-root -file demo-root.cer -keystore server-identity.p12 -storetype PKCS12 -storepass DemoOnly123 -noprompt
~~~

This adds a **public certificate entry** to the server store. **It does not put the CA private key into the server identity store.** Its purpose is so `keytool` recognizes the CA certificate when importing the server certificate signed by that CA.

This very step illustrates an important point: **an identity keystore can also contain a trusted certificate entry**, even though its primary role remains supplying the server's `PrivateKeyEntry`.

### 10.7. Step 7 — Import the Signed Server Certificate into the **Same `server` Alias**

~~~bash
keytool -importcert -alias server -file server-signed.cer -keystore server-identity.p12 -storetype PKCS12 -storepass DemoOnly123 -noprompt
~~~

Because the alias `server` is already a key entry, this command performs a **certificate reply import**, replacing the initial self-signed certificate with the proper certificate chain. The server's private key is **not copied to the client truststore**.

**Verified `keytool -list -v` output:**

~~~text
Entry type: PrivateKeyEntry
Certificate chain length: 2
~~~

Verification command:

~~~bash
keytool -list -v -alias server -keystore server-identity.p12 -storetype PKCS12 -storepass DemoOnly123
~~~

`Certificate chain length: 2` appears in the lab because the chain consists of the server certificate and the root CA certificate. Do not require a production TLS server to send the root CA in the handshake; that is a different question from the internal chain structure of the key entry.

### 10.8. Step 8 — Create the **Client Truststore**, Importing **Only the Public Certificate**

~~~bash
keytool -importcert -alias demo-root -file demo-root.cer -keystore client-trust.p12 -storetype PKCS12 -storepass DemoOnly123 -noprompt
~~~

`client-trust.p12` is created if not yet present. It holds a lab-accepted root certificate, **with no private key**. Inspect:

~~~bash
keytool -list -v -alias demo-root -keystore client-trust.p12 -storetype PKCS12 -storepass DemoOnly123
~~~

Verified entry type result:

~~~text
Entry type: trustedCertEntry
~~~

**In production, never use `-noprompt` to import a certificate obtained from an unverified source.** When importing a real root CA, check the fingerprint from an independent trusted source. Enabling `-noprompt` just to bypass trust warnings can introduce a forged root CA into your truststore.

### 10.9. Why Is Creating a Root CA Certificate Different from Creating a Root CA Private Key?

In the lab:

- `ca-private.p12`: contains the **CA's private key**, which can issue certificates. Must be highly secured.
- `demo-root.cer`: contains the **CA's public certificate**, used to establish trust.
- `server-identity.p12`: contains the **server's private key**, along with its public chain.
- `client-trust.p12`: contains the **root CA certificate** to verify the server.

**Do not send `ca-private.p12` or `server-identity.p12` to the client just so the client trusts the server.** The client only needs the appropriate trust anchor.

## 11. Complete Java 17+ Program: Inspecting Entries and Running a Real TLS Handshake

To avoid drawing conclusions solely from filenames, we use **Java SE APIs** to:

1. Load the identity store and truststore as PKCS12.
2. Inspect `PrivateKeyEntry` and `TrustedCertificateEntry`.
3. Create a `KeyManagerFactory` from the identity keystore.
4. Create a `TrustManagerFactory` from the truststore.
5. Start a TLS server and TLS client on **127.0.0.1** in the same process.
6. Enable **HTTPS endpoint identification** on the client.
7. Run the handshake and transmit a byte **42** after the client verifies the server.

Save as **`KeyStoreRolesDemo.java`**:

~~~java
import java.io.InputStream;
import java.net.InetAddress;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.util.concurrent.*;
import javax.net.ssl.*;

public class KeyStoreRolesDemo {
    private static KeyStore read(String path, char[] password)
            throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(Path.of(path))) {
            store.load(in, password);
        }
        return store;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "identity.p12 trust.p12");
        }

        String secret = System.getenv("LAB_STORE_PASSWORD");
        if (secret == null || secret.isBlank()) {
            throw new IllegalStateException("Set LAB_STORE_PASSWORD");
        }
        char[] pass = secret.toCharArray();

        KeyStore identity = read(args[0], pass);
        KeyStore trusted = read(args[1], pass);

        System.out.println("identity.privateKeyEntry=" +
                identity.entryInstanceOf(
                        "server", KeyStore.PrivateKeyEntry.class));
        System.out.println("identity.chainLength=" +
                identity.getCertificateChain("server").length);
        System.out.println("trust.trustedCertEntry=" +
                trusted.entryInstanceOf(
                        "demo-root", KeyStore.TrustedCertificateEntry.class));
        System.out.println("trust.hasPrivateKey=" +
                trusted.isKeyEntry("demo-root"));

        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(identity, pass);

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trusted);

        SSLContext serverTls = SSLContext.getInstance("TLS");
        serverTls.init(kmf.getKeyManagers(), null, null);

        SSLContext clientTls = SSLContext.getInstance("TLS");
        clientTls.init(null, tmf.getTrustManagers(), null);

        InetAddress local = InetAddress.getByName("127.0.0.1");

        try (SSLServerSocket listener =
                     (SSLServerSocket) serverTls.getServerSocketFactory()
                             .createServerSocket(0, 1, local)) {
            ExecutorService threads = Executors.newSingleThreadExecutor();
            try {
                Future<Boolean> serverDone = threads.submit(() -> {
                    try (SSLSocket peer =
                                 (SSLSocket) listener.accept()) {
                        peer.startHandshake();
                        peer.getOutputStream().write(42);
                        peer.getOutputStream().flush();
                        return true;
                    }
                });

                try (SSLSocket client =
                             (SSLSocket) clientTls.getSocketFactory()
                                     .createSocket(
                                             local, listener.getLocalPort())) {
                    SSLParameters parameters = client.getSSLParameters();
                    parameters.setEndpointIdentificationAlgorithm("HTTPS");
                    client.setSSLParameters(parameters);

                    client.startHandshake();

                    System.out.println("client.verifiedServer=" +
                            (client.getSession()
                                    .getPeerCertificates().length > 0));
                    System.out.println("client.received=" +
                            client.getInputStream().read());
                }

                System.out.println("server.handshakeCompleted=" +
                        serverDone.get(10, TimeUnit.SECONDS));
            } finally {
                threads.shutdownNow();
            }
        }
    }
}
~~~

### 11.1. Compiling and Configuring the **Lab-Only** Password

~~~bash
javac -encoding UTF-8 KeyStoreRolesDemo.java
export LAB_STORE_PASSWORD='DemoOnly123'
java KeyStoreRolesDemo server-identity.p12 client-trust.p12
~~~

On Windows PowerShell:

~~~powershell
javac -encoding UTF-8 KeyStoreRolesDemo.java
$env:LAB_STORE_PASSWORD = 'DemoOnly123'
java KeyStoreRolesDemo server-identity.p12 client-trust.p12
Remove-Item Env:LAB_STORE_PASSWORD
~~~

The password is passed via an environment variable **solely to avoid hardcoding it in Java code and to simplify the lab**. Environment variables are not a perfect secret store either; in production use managed secret retrieval, identity/tokens/HSM, and solutions appropriate for your threat model. Never save passwords in Git or logs.

**Do not run the program with a `server-identity.p12` from a different set than `client-trust.p12`**, because verification results depend on the signing CA and actual truststore.

### 11.2. Stdout Verified on HotSpot/OpenJDK 24.0.2

~~~text
identity.privateKeyEntry=true
identity.chainLength=2
trust.trustedCertEntry=true
trust.hasPrivateKey=false
client.verifiedServer=true
client.received=42
server.handshakeCompleted=true
~~~

These are **actual observed results** after executing the eight `keytool` steps on JDK 24.0.2 and running the program.

Line by line:

- `identity.privateKeyEntry=true`: alias `server` has a private key entry.
- `identity.chainLength=2`: the private key entry contains the lab's server + root chain.
- `trust.trustedCertEntry=true`: alias `demo-root` in the truststore is a trusted public certificate.
- `trust.hasPrivateKey=false`: the truststore holds no CA private key.
- `client.verifiedServer=true`: after `client.startHandshake()` succeeds with the custom `TrustManager` and HTTPS endpoint identification, the client sees the peer certificate; this boolean **does not itself substitute for validation**—validation happens during the handshake.
- `client.received=42`: the client reads the exact byte the server wrote after the handshake.
- `server.handshakeCompleted=true`: the server-side handshake completed.

### 11.3. Why Is This Stronger Proof Than Just Looking at Two Files?

The program performed:

1. **Key selection from the identity store** for the server via `KeyManagerFactory`.
2. **Trust path validation** from the client truststore via `TrustManagerFactory`.
3. **Hostname/IP verification** using the `HTTPS` algorithm and a SAN containing IP `127.0.0.1`.
4. Byte transmission over an established TLS channel.

The program **did not transmit the root private key** to the client, and **the client did not transmit its truststore** to the server.

**Limitation:** The lab authenticates the **server**, not mTLS. Doing mTLS requires adding client identity, a server truststore, and enabling required client authentication. Do not infer from a one-way test that the client was also authenticated by the server.

### 11.4. Cleaning Up Test Data

After finishing, delete the lab artifacts inside the **exact test directory you created** according to system policy. In particular, `ca-private.p12` and `server-identity.p12` contain lab private keys.

**Do not put bulk delete commands with guessed paths** into production scripts. Never upload test private keys to repositories or shared document stores.

## 12. JSSE System Properties When Using Default Configuration

Many Java frameworks allow specifying stores via their own config files. For the **default JSSE `SSLContext`**, common properties are:

| Property | Role |
| --- | --- |
| `javax.net.ssl.keyStore` | Path to default identity keystore. |
| `javax.net.ssl.keyStoreType` | Format/provider type of identity store, such as PKCS12. |
| `javax.net.ssl.keyStorePassword` | Password to read identity store per provider. |
| `javax.net.ssl.trustStore` | Path to default truststore. |
| `javax.net.ssl.trustStoreType` | Format/provider type of truststore. |
| `javax.net.ssl.trustStorePassword` | Password to verify integrity/read truststore. |

Example **illustrating only paths and roles, without password management**:

~~~bash
java -Djavax.net.ssl.keyStore=server-identity.p12 -Djavax.net.ssl.keyStoreType=PKCS12 -Djavax.net.ssl.trustStore=client-trust.p12 -Djavax.net.ssl.trustStoreType=PKCS12 -jar app.jar
~~~

**Do not take this command as a complete production configuration.** A TLS server usually needs only an identity store; a client's truststore must be configured on the **client process**, not necessarily on the same command line. The command above merely gathers the property names together to show the difference.

**Do not pass passwords directly in `-Djavax.net.ssl.keyStorePassword=...` via terminal/CI if there is risk of exposure in process arguments, logs, or tools.** Use secret management or secure configuration APIs.

### 12.1. Do Properties Change Manually Created `SSLContext`s?

Do not assume so. If an application creates an `SSLContext` manually and calls `init(kmf.getKeyManagers(), tmf.getTrustManagers(), ...)`, the managers supplied by the application determine the key/trust material for that context.

Some frameworks have **their own TLS configurations** and do not even read default JSSE system properties. When `-Djavax.net.ssl.trustStore` appears to have "no effect," inspect how the library/framework constructs its `SSLContext`.

### 12.2. `null` in `TrustManagerFactory.init` Is a Different Case

In SunJSSE, `TrustManagerFactory.init((KeyStore) null)` enables lookup of **default trust material**, normally following the order of truststore system property then `jssecacerts`/`cacerts`.

That is **different** from creating an empty `KeyStore` yourself and passing it to `TrustManagerFactory.init(emptyStore)`: an empty store does not automatically contain the JDK's root CAs.

Do not try to make an application "trust every server" by creating an empty truststore and assuming Java will skip verification.

## 13. Not Every Certificate in a Truststore Is a Root CA

A truststore can hold:

- Root CA certificates approved for trust by the organization/vendor.
- An intermediate CA that an organization chooses to **trust directly** by policy, though this expands trust anchor scope.
- A leaf certificate **trusted directly** in a specialized private/internal or pinning model (requiring careful lifecycle and scope management).

**Risk:** Importing a certificate from an unverified email and treating it as a trusted anchor can cause the client to accept an impersonator or an unintended set of certificates.

Questions to ask before importing:

1. Is the certificate a root CA, intermediate CA, or leaf?
2. From which source was the certificate obtained?
3. Has the SHA-256 fingerprint been verified **out-of-band**?
4. Does the certificate have appropriate `BasicConstraints`, `KeyUsage`, and `ExtendedKeyUsage`?
5. Should the entire CA be trusted or only a single endpoint? What is the corresponding risk scope?
6. What will the rotation/revocation/expiry policy be?
7. Do we need to avoid replacing all JDK roots?
8. Which side needs that certificate — the TLS client or a server requiring mTLS?

### 13.1. A Truststore Does Not Replace PKIX Policy

Java PKIX also evaluates:

- Certificate signatures and path construction.
- Validity and chain constraints.
- `BasicConstraints` and `KeyUsage`.
- `ExtendedKeyUsage` matching TLS server/client.
- Algorithm restrictions and security properties such as `jdk.certpath.disabledAlgorithms`.
- Applicable name/policy constraints per validator/provider.
- Hostname verification when required by the protocol.
- Revocation checks if configured and required data is available.

**Note:** According to Oracle JSSE documentation, PKIX `TrustManagerFactory` when initialized via `init(KeyStore)` normally **does not enable revocation checking by default**. Do not state "just putting the root CA in the truststore guarantees Java always catches every revoked certificate." If OCSP/CRL is required, configure and verify it according to organizational policy and runtime.

### 13.2. Root CA vs. "Pinning" Are Not Identical

- **CA trust:** trusting a suitable CA to issue certificate chains under constraints.
- **Leaf trust or pinning:** trusting a specific certificate/public key per policy.
- **Direct intermediate trust:** can establish a trust anchor mid-chain with a different scope.

Do not adopt a strategy of importing a leaf into global `cacerts` just to "fix every TLS error"; doing so creates a hard-to-manage trust policy when certificates expire or rotate.

## 14. Distinguishing Chains Sent over TLS from Files on Disk

A server may have files such as:

~~~text
server.key          PEM private key (confidential)
server.crt          leaf certificate
intermediate.crt    intermediate CA cert (public)
server-identity.p12 PKCS12 bundling private key + chain
~~~

In Java, `server-identity.p12` is one way to store credentials. Meanwhile the client uses:

~~~text
client-trust.p12    root CA public certificates (trust anchors)
~~~

**Private keys are never sent in TLS.** Usually the server sends its leaf certificate and required intermediates. The client builds a path to the **client's own trust anchor**; the truststore itself is not transmitted to the server.

A server that fails to send the proper intermediate certificate can prevent the client from building a path even when the **root CA is already in `cacerts`**. Thus not every `PKIX path building failed` is "fixed" by adding a new root; sometimes you must fix the **server certificate chain**.

## 15. Common Errors and How to Diagnose Them

| Message / symptom | Primary possibility | Proper fix |
| --- | --- | --- |
| `PKIX path building failed`, `SunCertPathBuilderException` | Could not build certification path to an appropriate trust anchor. | Check server-sent chain, source CA, active truststore, intermediate, expiry, and policy. |
| `unable to find valid certification path to requested target` | Client could not find a valid certificate path. | Verify root/intermediate and truststore; never trust-all. |
| `No subject alternative names present` | Server certificate lacks appropriate SAN. | Issue certificate with proper DNS/IP SAN. |
| `No name matching ... found` | Target hostname is not in SAN. | Fix SAN or endpoint name; never disable hostname verification. |
| `UnrecoverableKeyException` | Password/entry or key material did not decrypt properly. | Check store password vs. key password, format, alias, and secret source. |
| `Keystore was tampered with, or password was incorrect` | Wrong password, format/keystore integrity issue, or corrupted file. | Check right file/type/password, backup; do not brute-force. |
| `no suitable certificate` / `handshake_failure` | No identity matching required algorithms/issuers, or wrong mTLS setup. | Check key entry, SAN, KU/EKU, `clientAuth`, and signature algorithms. |
| `bad_certificate` | Peer rejected the presented certificate. | Inspect specific peer error and peer's trust/policy. |
| TLS works on laptop, fails in container | Different truststore path/mount/JDK roots, missing secret, or different chain. | Identify actual JVM and files inside container. |
| `-Djavax.net.ssl.trustStore` has no effect | Framework creates custom `SSLContext` or property placed on wrong process. | Read framework config and runtime flags. |
| New truststore breaks public websites | Explicit truststore replaced default CA roots. | Build proper composite trust policy, do not assume auto-merge. |
| `.p12` file has cert yet server fails handshake | Missing matching `PrivateKeyEntry`. | Run `keytool -list -v`; need private key matching leaf certificate. |

**Do not** treat every TLS error as "certificate expired"; errors can stem from chain, hostname, algorithm constraints, key entry, mTLS, or selecting the wrong truststore.

### 15.1. Using `keytool` to Check Entry Types

~~~bash
keytool -list -v -keystore server-identity.p12 -storetype PKCS12
keytool -list -v -keystore client-trust.p12 -storetype PKCS12
~~~

Check:

- Is `Entry type: PrivateKeyEntry` in the identity store?
- Does the certificate chain contain the right leaf and required CA intermediates?
- Is `Entry type: trustedCertEntry` in the truststore?
- Are subject, issuer, SHA-256 fingerprint, validity, SAN, and key usage appropriate?
- Does the alias selected by code/`KeyManager` match?

**Do not** share outputs containing secret paths, usernames, or unnecessary internal details.

### 15.2. Enabling Limited JSSE Diagnostic Logging

In a controlled test environment:

~~~bash
java -Djavax.net.debug=ssl,handshake,trustmanager -jar app.jar
~~~

This is a **diagnostic template**; `app.jar` must exist and use JSSE for the logs to be meaningful. Logs can be very verbose and expose certificate subjects, paths, endpoints, and configuration details. **Do not keep it enabled permanently in production.**

When reading, pay attention to:

- Which trust material was loaded?
- Which party sent which certificate chain?
- Did the server request a client certificate?
- Did the client have a matching key/certificate?
- Where did PKIX/hostname checking fail?
- Were any algorithms/protocols disabled by policy?

Do not abuse debug flags as a way to dump private keys. Normal TLS logs **must not** output private keys for diagnostic convenience.

## 16. Workflow for Handling an Internal Root CA Certificate

Suppose a Java application needs to call `https://internal.example` with a certificate signed by an **internal CA**. A sound operational workflow:

1. Identify the JVM/JDK vendor/build and the **actual truststore** of the process, not just the development machine.
2. Fetch the chain from the endpoint via a TLS inspection tool and cross-check with PKI records.
3. Verify the server sends the proper **leaf + intermediate**; confirm SAN and expiry.
4. Identify the root CA the organization intends to trust per approval policy.
5. Obtain the root CA public cert from a **trusted** administrative source and verify its SHA-256 fingerprint over an independent channel.
6. Prepare a dedicated truststore or composite trust policy per application config; do not edit global `cacerts` without organizational justification.
7. Import the CA public certificate, **not the private key**.
8. Mount the truststore at a runtime path with appropriate permissions.
9. Confirm that truststore is actually used by `TrustManager`; note that an explicit property may replace JDK roots.
10. Verify HTTPS hostname verification and chain validation **remain enabled**.
11. Establish CA rotation processes and certificate expiration monitoring.
12. Retest from the exact runtime image/container under production-like network policies.

**Do not** download a certificate from an endpoint undergoing MITM and immediately import it into the truststore: "seeing a certificate on the network" **does not prove** it is trustworthy.

## 17. Managing Keys and Trust Under the Principle of Least Privilege

### 17.1. Private Keys Require Stronger Security Than Public Certificates

- Private keys enable identity impersonation if stolen.
- Restrict read permissions to only the user/process that truly needs to sign/authenticate.
- Avoid committing `.p12` files containing private keys into Git, public images, tickets, or logs.
- Use a secrets manager or HSM/PKCS11 when warranted by the threat model.
- Maintain issuance, expiration, rotation, and revocation processes.
- Never use test passwords like `DemoOnly123` in real environments.

### 17.2. A Truststore Is Public Material Yet **Must Not Be Modified Arbitrarily**

Even when holding only public certificates, the truststore **decides who is trusted**. If an attacker gains write access to add a fake CA, they can cause the application to accept forged certificates.

Therefore:

- Write permissions on the truststore must be restricted.
- Require code review/change management for adding/removing trust anchors.
- Pin artifact/version or verify source checksum/signature where possible.
- Trust only the CAs actually needed to limit attack surface.
- Assign clear ownership for updates when a root CA is removed, expires, or changes policy.

### 17.3. Rotating the Right Artifact

| What changed | What needs adjustment |
| --- | --- |
| New server leaf certificate **same CA** | Replace the certificate chain in server identity; client truststore can stay the same if the CA remains trusted. |
| New server keypair | Replace **private key + matching certificate chain** in identity store. |
| New Intermediate CA | Server usually must update its intermediate chain; client may still trust the same root. |
| Root CA changed | Update truststore following a migration plan with an approved overlap period. |
| Client identity changed in mTLS | Client keystore changes; server trust policy must continue accepting the appropriate issuer/client identity. |
| JDK vendor/security update | Check root CA list and algorithm restrictions; benchmark/test compatibility. |

**Do not** treat "replacing the server private key" and "adding a root CA to the client truststore" as the same operation.

## 18. Common Misconceptions

| Misconception | Why it is wrong | Proper understanding |
| --- | --- | --- |
| "Keystore and truststore are two different file formats." | Both are usually PKCS12/`KeyStore`. | They differ in **role**, not necessarily format. |
| "Truststore must contain the CA private key to verify signatures." | Verification uses the CA's public key. | Only the appropriate CA certificate/trust anchor is needed. |
| "Server needs the root CA's private key." | Server only needs its own private key and chain. | Root private key belongs to the CA and must stay separate. |
| "Client must download the whole `server-identity.p12`." | That file holds the highly sensitive server private key. | Client uses trusted public roots/chain per policy. |
| "Any self-signed root certificate is trusted." | Self-signing does not create trust. | Trust comes from selecting verified trust anchors. |
| "Keystore holds only private keys, truststore holds only certificates." | One `KeyStore` can contain both entry types. | Check `PrivateKeyEntry`/`TrustedCertificateEntry` and managers. |
| "`.jks` means keystore, `.p12` means truststore." | Extension does not dictate purpose. | PKCS12 works for both. |
| "JKS is the newest default." | PKCS12 is the default since JDK 9. | Prefer PKCS12 when creating new stores. |
| "Adding an org root CA to a truststore auto-merges JDK public roots." | Explicit truststore usually replaces default trust material. | Define a combined policy if needed. |
| "Setting a wrong `javax.net.ssl.trustStore` makes Java fall back to `cacerts`." | SunJSSE may use an empty truststore when an explicit file does not exist. | Verify the path first. |
| "Trusting a CA means every hostname is valid." | Hostname/SAN is a separate check. | Enable HTTPS endpoint identification. |
| "Server presenting a cert means client is authenticated." | Default HTTPS authenticates only the server. | Use mTLS if the server needs to verify the client. |
| "Adding a cert to truststore enables mTLS automatically." | Server must request client cert; client must have a key. | Configure both directions explicitly. |
| "Certificate chain sent over TLS must include the root." | Root is usually already in client truststore. | Send leaf/required intermediates; trust anchor stays local. |
| "Root trust is enough; no need to check expiry/algorithms." | PKIX has multiple validation rules. | Check validity, KU/EKU, SAN, algorithm policy. |
| "Revocation is always checked automatically." | Default PKIX `TrustManager` usually skips revocation checking from `init(store)` alone. | Configure OCSP/CRL per policy. |
| "On `PKIX path building failed`, disable trust checks." | Removes authentication, creating MITM risk. | Fix chain/truststore/policy properly. |
| "`keytool -noprompt` is always safe." | Can accept unverified certificates. | Auto-import only after out-of-band fingerprint verification. |
| "Passwords in `-D...` are hidden from everyone." | Process args/logs/CI can expose them. | Use appropriate secrets management mechanisms. |
| "A self-signed leaf certificate can replace a root CA for all systems." | Direct leaf trust is narrow-scoped and complicates rotation. | Pick the right trust model; do not broaden trust arbitrarily. |
| "Changing JDK does not affect the truststore." | Root programs and algorithm restrictions update. | Verify after updating. |

## 19. Practical Exercises with Answers

### Question 1 — What Must the Server Hold?

A server must prove the identity `api.example.com`. What is the most critical data in its identity store?

**Answer:** The **server's private key** and the matching certificate chain for that public key; not the root CA private key.

### Question 2 — What Must the Client Hold?

A client wants to trust a server signed by an internal root CA. Does it need the CA's private key?

**Answer:** **No**. The client needs the CA **public certificate/trust anchor**, valid policy, and hostname verification. The CA private key must never be shared.

### Question 3 — Entry Type

~~~text
Alias: service
Entry type: PrivateKeyEntry
Certificate chain length: 3
~~~

**Answer:** This alias holds a private key corresponding to a three-certificate chain. This is an identity entry suitable for `KeyManager` according to usage/policy.

### Question 4 — Trust Entry

~~~text
Alias: organization-ca
Entry type: trustedCertEntry
~~~

**Answer:** This is a public certificate configured as trusted. There is no private key in that entry.

### Question 5 — Two Files Both PKCS12

`server-identity.p12` and `client-trust.p12` both have `storetype=PKCS12`. Is there a contradiction?

**Answer:** No. PKCS12 is the **format**; identity/trust are the **roles**.

### Question 6 — Adding a Root to a Truststore

Why should you not import a root certificate downloaded from a TLS-failing endpoint without checking its fingerprint?

**Answer:** The endpoint might be intercepted/MITM'd. Import only root CA public certificates verified through an independent trusted channel.

### Question 7 — JEP 319

What did Java 10's JEP 319 provide?

**Answer:** A **default set of root CA certificates** for OpenJDK via `cacerts`. It **does not** give Java applications the private keys of those CAs.

### Question 8 — Default Keystore Format

Since JDK 9, what is the default store type?

**Answer:** **PKCS12** (per default Java/JDK provider); do not recommend JKS as the default for newly created stores.

### Question 9 — HTTPS Hostname

A client trusts the root CA, yet connects to `api.example.com` and receives a certificate whose SAN is only `DNS:wrong.example`. Should it allow the connection?

**Answer:** No. Hostname verification must match SAN; fix by issuing a certificate with the right name or connecting to the right endpoint.

### Question 10 — mTLS

A client already has a truststore with the server's root CA. The server requires mTLS. What is the client still missing?

**Answer:** An appropriate **client private key + certificate chain** and `KeyManager` configuration; the server also needs trust material to verify the client.

### Question 11 — Wrong Truststore Path

An app sets `javax.net.ssl.trustStore=/missing/trust.p12` and throws a PKIX error. Does the JVM automatically fall back to `cacerts`?

**Answer:** No. SunJSSE may create an empty truststore when an explicit path does not exist. Check mounts/paths/permissions and runtime config.

### Question 12 — Compromised Root CA Private Key

Is updating the truststore alone enough without handling the CA key compromise?

**Answer:** No. This is a severe PKI incident; follow incident response/revocation/rotation procedures and update trust anchors in a controlled manner.

### Question 13 — PKIX Error

A server omits the intermediate certificate, while the client has the root CA in its truststore. Can `PKIX path building failed` still happen?

**Answer:** Yes. The client may fail to build the chain due to the missing intermediate if it cannot obtain it elsewhere. Fix the **server chain** before importing a new root.

### Question 14 — `trust.hasPrivateKey=false`

What does this line in the lab indicate?

**Answer:** Alias `demo-root` in the client truststore contains no private key; the client uses the public root certificate to verify the server.

### Question 15 — Rotation

The server replaces its leaf certificate while remaining signed by the same trusted CA. Must the client truststore be changed?

**Answer:** Not necessarily. If the root/trust anchor and PKIX/hostname/policy checks remain valid, the client truststore can stay unchanged. The server needs its updated identity key/chain.

### Question 16 — Revocation

Once a truststore holds the right root CA, does Java automatically check OCSP/CRL in every case?

**Answer:** No. Revocation behavior requires configuration, verification, and data per policy; default SunJSSE PKIX via `init(KeyStore)` typically does not enable revocation checking.

### Question 17 — Java KeyStore API

Can `TrustManagerFactory` use the same `KeyStore` class as `KeyManagerFactory`?

**Answer:** Yes. `KeyStore` is the abstraction for keys/certs data; **the factory and entry types** determine the role in which the data is used.

### Question 18 — Self-Signed Server Certificate

Can a client be configured to trust a self-signed leaf directly in a lab?

**Answer:** Yes, in controlled scenarios, though that is a custom trust decision with rotation/policy limitations and should not replace production PKI design. The current lab uses a **separate root CA signing a server leaf**, reflecting proper root trust structure.

## 20. Implementation and Verification Checklist

- [ ] I know which side is the **TLS client** and which is the **TLS server** in each connection.
- [ ] I distinguish **private key**, **public certificate**, **root CA**, intermediate, and leaf.
- [ ] I select an identity store containing `PrivateKeyEntry` for the party presenting a certificate.
- [ ] I select a truststore containing suitable `TrustedCertificateEntry` entries for the party verifying a peer.
- [ ] I do not put CA private keys into a truststore or copy server identity files to clients.
- [ ] I know `KeyStore` is the common API, PKCS12 is the format, and identity/trust are roles.
- [ ] I prefer PKCS12 for new stores and do not design new systems around legacy JKS.
- [ ] I know `cacerts` holds a set of root CAs managed by the JDK/vendor, related to JEP 319.
- [ ] I check `jssecacerts` and `cacerts` when using the default SunJSSE trust manager.
- [ ] I do not expect an explicit truststore to automatically merge `cacerts`.
- [ ] I verify that the `javax.net.ssl.trustStore` path is neither wrong nor missing a mount.
- [ ] I understand `KeyManagerFactory` provides local identity while `TrustManagerFactory` verifies the peer.
- [ ] I know the server does not send its private key and the client does not send its entire truststore over TLS.
- [ ] I enable hostname/IP verification against the proper SAN in HTTPS clients.
- [ ] I verify `KeyUsage`, `ExtendedKeyUsage`, validity, and algorithm constraints.
- [ ] I do not write trust-all managers or disable hostname checking to "cure" TLS errors.
- [ ] I determine whether mTLS is required, and supply both identity + trust on both sides if so.
- [ ] I do not treat a self-signed cert as naturally trustworthy unless explicitly accepted.
- [ ] I verify the root CA's SHA-256 fingerprint from an independent source before importing.
- [ ] I do not use `-noprompt` with unverified certificates.
- [ ] I keep passwords/private keys out of source control, logs, or process args wherever possible.
- [ ] I have policies for CA updates, renewal, revocation, and root rotation.
- [ ] I know PKIX path validation does not always include automatic revocation checking.
- [ ] I test connections from the exact JVM/container with actual runtime stores and security policies.
- [ ] I properly distinguish missing root, missing intermediate, SAN mismatch, wrong key alias, and wrong password errors.
- [ ] I use only current TLS algorithms/protocols permitted by the runtime.

## 21. Official Documentation and Still-Applicable Knowledge

1. [Oracle Java SE 25 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html): `KeyManager`/`TrustManager`, `KeyManagerFactory`/`TrustManagerFactory`, `SSLContext`, `jssecacerts`/`cacerts` defaults, TLS.
2. [Oracle Java SE 25 — Java PKI Programmer’s Guide](https://docs.oracle.com/en/java/javase/25/security/java-pki-programmers-guide.html): `TrustAnchor`, PKIX path building/validation, and trust anchors.
3. [Oracle Java SE 24 — keytool Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/keytool.html): PKCS12, `-genkeypair`, `-exportcert`, `-certreq`, `-gencert`, `-importcert`, `-list`, and entry types; lab syntax verified on JDK 24.
4. [OpenJDK JEP 319 — Root Certificates](https://openjdk.org/jeps/319): default set of root CA certificates introduced into OpenJDK starting in Java 10.
5. [Oracle Java SE 25 — java.security.KeyStore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/KeyStore.html): `PrivateKeyEntry`, `TrustedCertificateEntry`, `SecretKeyEntry`, and query methods.
6. [Oracle Java SE 25 — java.security.cert.TrustAnchor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/cert/TrustAnchor.html): trust anchor as a trusted CA, not merely a "self-signed certificate."
7. [Oracle Java SE 25 — X509ExtendedTrustManager](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/X509ExtendedTrustManager.html): chain validation and endpoint identity checks.
8. [Oracle Java SE 25 — javax.net.ssl.SSLParameters](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLParameters.html): `setEndpointIdentificationAlgorithm("HTTPS")` and TLS configuration.
9. [OpenJDK/JDK Operations — Trust Management](https://ops.java/security/trust/): keystore/truststore, PKCS12 default, and managing CA roots.
10. [Oracle JDK 9 Release Notes — Default Keystore Type PKCS12](https://www.oracle.com/java/technologies/javase/9-notes.html): milestone changing the default format from JKS to PKCS12.
11. [RFC 5280 — Internet X.509 PKI Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280): `BasicConstraints`, `KeyUsage`, CA chains, and path validation.
12. [Oracle Java SE 25 — JCA Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html): keystores, key management, and the security provider model.

**Conclusion:** In Java/JSSE, an **identity keystore** provides the **private key and certificate chain** for the current party to prove its identity; a **truststore** provides **public trusted certificates/trust anchors** to verify the peer. Both typically use the same `KeyStore` API and **PKCS12** format; they cannot be distinguished by file extension alone. A **Root CA certificate** may be distributed in `cacerts` since Java 10's JEP 319 or in an organizational truststore, yet the **root CA private key is never given to TLS clients/servers solely for verification**. A TLS server sends its chain rather than its private key, while the client uses its own truststore and additionally verifies SAN/hostname. With mTLS, each side may need both an identity store and a truststore. In deployment, prefer PKCS12, protect secrets, verify fingerprints and PKIX/hostnames, avoid trust-all, and verify on the actual modern JDK runtime.
