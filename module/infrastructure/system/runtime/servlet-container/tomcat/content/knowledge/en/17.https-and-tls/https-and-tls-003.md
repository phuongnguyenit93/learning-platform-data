# Keystore, Truststore, and Certificate Chain

When a Java web application running on Apache Tomcat serves HTTPS, a successful TLS connection does not depend solely on opening port 8443. The server must have a **private key and certificate matching the hostname**, send a **certificate chain** that clients can verify, and use the right **trust anchors** when verifying peer certificates. In Java, these concepts typically involve `keystore`, `truststore`, and formats like `PKCS#12`/`JKS`.

The most common confusion is treating **keystore and truststore as synonymous**: in a TLS server example, the keystore holds Tomcat's private key and server certificate chain, whereas the truststore holds trusted CA certificates used to verify the peer. For standard one-way HTTPS, **the browser verifies Tomcat's certificate using the browser/OS trust store**, not a truststore sitting on Tomcat. When mutual TLS (mTLS) is enabled, Tomcat then needs to verify client certificates against a set of CAs trusted on the server side.

This lesson explains the role of each component, how to build a trust chain, configuring `SSLHostConfig` in `server.xml`, using `keytool` and OpenSSL to inspect/create artifacts, handling certificate renewals, and troubleshooting TLS errors in production.

Examples target Tomcat using the HTTP/1.1 NIO Connector and modern TLS configuration; exact syntax, support levels, and defaults must be verified against your actual **Tomcat version, JDK, and SSL implementation**. The domain `example.test` is used for illustration only.

## 1. What Problems Does TLS Solve?

HTTPS is HTTP transmitted over a TLS channel. Modern TLS protects three main properties:

- **Endpoint authentication:** the client can verify it is connecting to a server possessing a valid certificate for the expected hostname.
- **Data confidentiality in transit:** HTTP content is encrypted between the two ends of that TLS hop.
- **Data integrity:** unauthorized modification of data in transit can be detected through the TLS session's protection mechanisms.

Direct HTTPS flow:

```mermaid
sequenceDiagram
    participant B as Browser / Java Client
    participant T as Tomcat HTTPS Connector
    participant A as Web Application
    B->>T: TLS ClientHello (SNI, versions, cipher suites)
    T-->>B: Server certificate and intermediates
    B->>B: Verify hostname, validity, trust chain
    B->>T: Complete TLS handshake
    B->>T: HTTP request over TLS channel
    T->>A: Invoke Servlet / Filter
    A-->>T: HTTP response
    T-->>B: Response over TLS channel
```

The private key is **never sent to the client** during the handshake. Tomcat uses the private key to prove ownership of the server identity according to the TLS handshake algorithm; after the handshake, application data is protected using the established session keys.

Without TLS or proper certificate verification, the application is exposed to eavesdropping or endpoint impersonation on untrusted networks.

## 2. Three Concepts to Distinguish

| Component | What Does It Contain? | Primary Purpose |
|---|---|---|
| **Keystore** | Can hold private keys and certificate chains; may also hold other entries | Provides identity and private key for the party presenting a certificate |
| **Truststore** | Trusted CA certificates/trust anchors, usually without private keys | Verifies certificates presented by the peer |
| **Certificate chain** | Leaf certificate and intermediate CA certificates linked by digital signatures | Helps the verifier build a trust path from leaf to trust anchor |

A PKCS#12 or JKS file is a **cryptographic data container**; it does not inherently define its purpose. A PKCS#12 file can act as a keystore or truststore depending on its entries and how the application loads it.

One-way HTTPS example:

```mermaid
flowchart LR
    SERVER["Tomcat server"]
    KS["Server keystore<br/>private key + leaf + intermediates"]
    CERT["TLS Certificate message"]
    BROWSER["Browser"]
    TS["Browser/OS trust store<br/>trusted root CAs"]
    SERVER --- KS
    SERVER --> CERT --> BROWSER
    BROWSER --- TS
    TS -. "Verify chain" .-> CERT
```

Core takeaway: a truststore on Tomcat is not a tool to force browsers to trust a self-signed server certificate. If a browser needs to trust a private CA, the trust anchor must be distributed to the **client** via an approved trust-management process, or the server needs a certificate from a CA the client already trusts.

## 3. Four Elements of a TLS Server Identity

A TLS server identity configuration typically consists of:

1. **Private key:** secret; generated, stored, and protected on the server or in a key management system.
2. **Public key:** embedded in the certificate, corresponding to the private key.
3. **Leaf/server certificate:** binds the public key to a hostname/identity; signed by a CA.
4. **Intermediate chain:** intermediate CA certificates needed for clients to build a trust path.

X.509 certificates have several important fields:

| Field | Why Inspect It |
|---|---|
| Subject / Issuer | Shows the described identity and the issuing authority |
| Subject Alternative Name (SAN) | List of valid DNS names/IPs for hostname verification |
| Not Before / Not After | Validity window of the certificate |
| Public Key and Signature Algorithm | Algorithm, key length, and signature |
| Basic Constraints | Distinguishes CA certificates from end-entity certificates |
| Key Usage / Extended Key Usage | Permitted purposes, such as TLS server authentication |
| Serial Number / Authority Key Identifier | Assists with identification, chain building, and validation |

**SAN is the primary basis for hostname verification.** Setting only `CN=app.example.test` without a matching SAN is likely to cause modern clients to reject the certificate.

For example, requests to `https://api.example.test` must be covered by a matching SAN in the certificate for `api.example.test`. A certificate for `www.example.test` is not automatically valid for `api.example.test`. Wildcards also follow DNS matching rules and do not match arbitrary subdomain depths.

## 4. Certificate Chain: Leaf, Intermediate, and Root

A typical certificate chain:

```mermaid
flowchart TB
    ROOT["Root CA<br/>Trust anchor at client"]
    INTER["Intermediate CA<br/>Signed by Root"]
    LEAF["Server leaf certificate<br/>SAN = app.example.test"]
    ROOT -->|"Signs"| INTER
    INTER -->|"Signs"| LEAF
    CLIENT["Client trust store"] -. "Has trusted Root CA" .-> ROOT
    TOMCAT["Tomcat TLS endpoint"] -. "Presents leaf + intermediate" .-> LEAF
```

The **leaf** identifies the specific server. The **intermediate** is an intermediate CA that signs the leaf or another intermediate. The **root** is typically a self-signed CA certificate already installed on the client as a trust anchor.

A server typically presents:

- The leaf certificate first.
- Required intermediate CA certificates next, following the proper chain order.
- **No need to send the root** in most cases, because the client must already have its own trust anchor; sending a root from the server does not make the client trust it.

If an intermediate is missing, a client may fail to build the chain even when the root CA exists in its trust store. Some browsers automatically fetch intermediates while Java clients or isolated networks do not; therefore, never use "it opens in my browser" as proof that the chain is complete.

### A Trust Chain Is More Than a List of Files

Clients also check signatures, certificate purpose, validity dates, algorithms, hostname, and trust/revocation policies depending on the implementation and policy. A complete chain whose leaf has the wrong hostname will still be rejected.

## 5. Role of the Keystore on a Tomcat HTTPS Connector

When Tomcat terminates TLS directly, the connector needs the server identity along with its corresponding private key. A common setup uses a PKCS#12 keystore:

```text
tomcat-server.p12
  alias: tomcat-server
    Entry type: PrivateKeyEntry
    Private key: (secret)
    Certificate chain:
      [1] Leaf: app.example.test
      [2] Intermediate CA
      [3] Another Intermediate CA, if any
```

In a Java KeyStore:

- **PrivateKeyEntry** is the primary entry type required for TLS server identity, containing the private key and certificate chain.
- **trustedCertEntry** stores only a trusted certificate; it **does not contain a private key**.
- **Alias** is the lookup name of the entry inside the keystore.
- **Keystore password** and **private key password** may be identical or distinct depending on the format and tooling.

If `certificateKeyAlias` points to a `trustedCertEntry` instead of a `PrivateKeyEntry`, Tomcat cannot use that entry to prove ownership of the server's private key.

Do not casually share the same private key across multiple environments; separate keys for dev, staging, and production and maintain replacement/revocation policies.

## 6. PKCS#12 and JKS Keystores: How Do They Differ?

| Property | PKCS#12 | JKS |
|---|---|---|
| Format | Standard packaging for keys and certificates, usually `.p12`/`.pfx` | Traditional Java keystore format, usually `.jks` |
| Interoperability | Supported by many tools such as OpenSSL and Java | Tied to the Java ecosystem |
| Holds private key + chain | Yes | Yes |
| Can act as truststore | Yes | Yes |
| Recommendation for new setups | Generally preferred for interoperability | Useful for legacy systems or existing constraints |

Modern JDKs typically default to PKCS12 as the keystore type, but do not rely on defaults when moving across JDK/Tomcat environments. Explicitly declare **`certificateKeystoreType="PKCS12"`** or the actual type in use.

A `.jks` file extension does not guarantee the file's real format is JKS, just as `.p12` is only a naming convention. Use `keytool -list -storetype ...` to verify.

Never store keystores or private keys in Git, inside a WAR, or in an application's public resource directory.

## 7. Inspecting Keystore Contents with keytool

Java provides the `keytool` utility to inspect keystores and entries.

Overview listing example:

```bash
keytool -list \
  -keystore conf/tomcat-server.p12 \
  -storetype PKCS12
```

View alias and chain details:

```bash
keytool -list -v \
  -keystore conf/tomcat-server.p12 \
  -storetype PKCS12 \
  -alias tomcat-server
```

The tool will prompt for the appropriate password if required. Never pass real passwords directly on the command line or leave them in shell history.

When reading the output, verify:

1. Entry type is **PrivateKeyEntry**.
2. Alias matches the Tomcat configuration.
3. Certificate chain length and issuer/subject form a valid path.
4. SAN includes the actual hostname in use.
5. `Not After` is not expired and aligns with the rotation schedule.
6. Certificate and key algorithms are supported by Tomcat/JDK.

If the keystore holds multiple entries, specify the proper alias. Without an explicit alias, the container may pick according to KeyManager rules, causing mismatches when multiple RSA/ECDSA or per-hostname certificates exist.

## 8. Generating Keys and a CSR for a CA Certificate

This is a conceptual workflow for test environments or controlled issuance processes.

### Step 1: Create a Private Key and Temporary Certificate in PKCS#12

```bash
keytool -genkeypair \
  -alias tomcat-server \
  -keyalg RSA \
  -keysize 3072 \
  -sigalg SHA256withRSA \
  -validity 30 \
  -storetype PKCS12 \
  -keystore tomcat-server.p12 \
  -dname "CN=app.example.test,O=Example Test" \
  -ext "SAN=dns:app.example.test"
```

This interactive command prompts for a keystore password. The new entry initially contains a self-signed certificate, **suitable only for testing** until signed by a CA and the certificate reply is installed.

### Step 2: Create a Certificate Signing Request (CSR)

```bash
keytool -certreq \
  -alias tomcat-server \
  -keystore tomcat-server.p12 \
  -storetype PKCS12 \
  -file tomcat-server.csr \
  -ext "SAN=dns:app.example.test"
```

Submit the CSR to the CA per organizational procedure. Never send the private key to the CA. Verify the issued leaf certificate has the required SAN, Key Usage, Extended Key Usage, and validity period.

### Step 3: Install the CA-Issued Certificate Chain

You can import the CA certificate and certificate reply via `keytool`, or export a fresh PKCS#12 combining the private key, leaf, and intermediates with OpenSSL as shown next.

**Important:** if you generated the key in a keystore and sent a CSR to the CA, you must import the certificate reply into that exact alias/key. Creating a new keystore holding only the public certificate without the private key will not provide a usable TLS server identity.

Production workflows must address key generation location, backups, HSM/secret managers, file permissions, and rotation. Never issue self-signed certificates for public production websites.

## 9. Packaging Certificates and Private Keys into PKCS#12 with OpenSSL

Suppose you received from the PKI team:

- `server.key`: protected private key.
- `server.crt`: CA-issued leaf certificate.
- `intermediates.pem`: intermediate CA certificates to send along.

You can create a PKCS#12 file:

```bash
openssl pkcs12 -export \
  -inkey server.key \
  -in server.crt \
  -certfile intermediates.pem \
  -name tomcat-server \
  -out tomcat-server.p12
```

OpenSSL prompts for any required passphrases; never hardcode secrets in commands. Never share `server.key` over insecure email or chat.

Next, verify with `keytool`:

```bash
keytool -list -v \
  -keystore tomcat-server.p12 \
  -storetype PKCS12 \
  -alias tomcat-server
```

The resulting PKCS#12 must have a `PrivateKeyEntry` and the proper chain. If the CA provided a multi-certificate bundle, distinguish leaf, intermediate, and root before packaging; never assume a third-party bundle is already in the right order.

### Does the Private Key Actually Match the Certificate?

The public/private key pair must match. You can compare the public key digest extracted from the certificate and the private key, performing sensitive operations only in authorized environments without printing the private key.

Example comparing public key digests:

```bash
openssl x509 -in server.crt -pubkey -noout |
  openssl pkey -pubin -outform DER |
  openssl dgst -sha256

openssl pkey -in server.key -pubout -outform DER |
  openssl dgst -sha256
```

Both digests must match if the keys correspond. This checks public key identity, **not** CA chain trust or hostname validity.

## 10. Configuring Tomcat's HTTPS Connector with PKCS#12

Example `server.xml` using the HTTP/1.1 NIO Connector, port 8443, and a PKCS#12 keystore:

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    scheme="https"
    secure="true">

    <SSLHostConfig protocols="TLSv1.3,TLSv1.2">
        <Certificate
            certificateKeystoreFile="conf/tomcat-server.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="${tls.keystore.password}"
            certificateKeyAlias="tomcat-server"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

Key details:

- `SSLEnabled="true"` enables TLS on the Connector.
- `scheme="https"` and `secure="true"` describe the request on the TLS Connector.
- `SSLHostConfig` holds protocol/certificate settings.
- `Certificate` selects key material from the keystore.
- `certificateKeystoreFile` is typically resolved relative to `CATALINA_BASE` when not absolute.
- `certificateKeyAlias` must point to the exact `PrivateKeyEntry`.
- `type="RSA"` must match the actual certificate/private key type; EC configs differ.

`${tls.keystore.password}` is a **configuration placeholder**, not a real password. Tomcat resolves placeholders only when a corresponding property is supplied via configured property replacement (system properties or a configured property source). Never assume an arbitrary environment variable is substituted automatically without configuration. In production, provide secrets via a managed secret/property source, restrict read permissions, and avoid putting real passwords in repositories or process arguments.

This example illustrates structure only. Before applying, confirm your Tomcat/JDK supports the chosen TLS versions and attributes; check HTTP/2/ALPN if using h2.

## 11. Using PEM Instead of a Java-Style Keystore

Modern Tomcat versions can configure TLS identity directly from PEM files depending on the SSL implementation/version. Example separating leaf, key, and intermediates:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">
    <SSLHostConfig protocols="TLSv1.3,TLSv1.2">
        <Certificate
            certificateFile="conf/server.crt"
            certificateKeyFile="conf/server.key"
            certificateChainFile="conf/intermediates.pem"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

**Do not mix both identity configuration styles in the same `Certificate`** (keystore attributes and PEM attributes) for the same key material; choose one clear model.

PEM private key files require strict filesystem permissions. If the key has a passphrase, configuration and loading must match what your Tomcat/SSL implementation supports. For systems using JSSE that prefer an easily verifiable setup, PKCS#12 is often a good fit.

PEM configuration details can vary across Tomcat versions. Check the `Certificate` documentation for your running branch before deploying.

## 12. What Is a Truststore and What Entry Types Does It Hold?

A truststore is a repository of **certificates/CAs that one party accepts as trust anchors** to verify peer certificates. Normally it contains no private keys.

Example truststore used for mTLS on Tomcat:

```text
client-ca-truststore.p12
  alias: corporate-client-root
    Entry type: trustedCertEntry
    Subject: Example Internal Client Root CA
  alias: partner-client-ca
    Entry type: trustedCertEntry
    Subject: Approved Partner Client CA
```

When a client presents a certificate, Tomcat validates it against the configured trust material and the TLS implementation's policies.

**A truststore is not a user/role list:** it only evaluates certificate trust. Once a certificate is valid, mapping the TLS identity to a `Principal` and roles in the application may require configuring `CLIENT-CERT` authentication, a `Realm`, or a matching security mechanism.

Never import arbitrary Internet certificates into a truststore just to make errors go away. Every trust anchor widens the set of certificates the system trusts; additions must be intentional, fingerprint-verified, and approved by PKI administrators.

## 13. Creating a CA Truststore with keytool

Suppose your organization provides a root CA that issues client certificates for mTLS. Before importing, verify the CA certificate and its fingerprint via a trusted out-of-band channel.

Inspect the certificate:

```bash
keytool -printcert -file trusted-client-root.pem
```

Create/import the trusted certificate into PKCS#12:

```bash
keytool -importcert \
  -alias approved-client-root \
  -file trusted-client-root.pem \
  -keystore client-ca-truststore.p12 \
  -storetype PKCS12
```

`keytool` may ask to confirm trust and enter a password. Never disable fingerprint verification just to automate a script.

Verify the entry:

```bash
keytool -list -v \
  -keystore client-ca-truststore.p12 \
  -storetype PKCS12 \
  -alias approved-client-root
```

The expected result for an imported CA is `trustedCertEntry`. It contains neither the server's nor the client's private key. If using an intermediate CA directly as a trust anchor, understand the policy implications of trusting that intermediate directly.

## 14. One-Way HTTPS vs. Mutual TLS (mTLS)

In common one-way HTTPS, **the client verifies the server**:

```mermaid
flowchart LR
    T["Tomcat server"]
    K["Server keystore"]
    C["Browser/HTTP client"]
    ROOT["Client trust store"]
    T --- K
    T -->|"Server certificate chain"| C
    C --- ROOT
```

In **mTLS**, in addition to the above, **the server verifies the client certificate**:

```mermaid
sequenceDiagram
    participant C as mTLS client
    participant T as Tomcat TLS Connector
    participant CT as Client truststore on Tomcat
    C->>T: ClientHello
    T-->>C: Server certificate chain
    C->>C: Verify server via client trust store
    T-->>C: Request client certificate
    C->>T: Client certificate chain + proof of key ownership
    T->>CT: Verify client chain against trusted CAs
    CT-->>T: Valid / rejected
    T-->>C: Continue or terminate handshake
```

Comparison table:

| Function | One-Way HTTPS | mTLS |
|---|---|---|
| Tomcat presents server cert + private key | Required | Required |
| Client has CA trust to verify Tomcat | Required | Required |
| Client presents client cert + private key | Not required | Required when server requests it |
| Tomcat trusts CA to verify client | Not needed for one-way inbound server auth | Required or per mTLS trust configuration |
| Mapping client certificate to user/role | Not applicable | Needed if certificate identity drives authorization |

A TLS handshake verifying a client certificate **does not automatically grant every application role**. Permissions must still be enforced by policy.

## 15. Configuring Client Certificate Verification in Tomcat

Illustrative mTLS configuration on port 8443:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">
    <SSLHostConfig
        protocols="TLSv1.3,TLSv1.2"
        certificateVerification="required"
        truststoreFile="conf/client-ca-truststore.p12"
        truststoreType="PKCS12"
        truststorePassword="${tls.client.truststore.password}">
        <Certificate
            certificateKeystoreFile="conf/tomcat-server.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="${tls.keystore.password}"
            certificateKeyAlias="tomcat-server"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

Meaning:

- `certificateVerification="required"` requires the client to supply a valid certificate for the TLS session per Tomcat configuration.
- `truststoreFile` points to the CA trust anchors used to verify client certificates.
- `Certificate` still configures the **server's** certificate and private key, not the client's.
- Both passwords are placeholders; a property source must be configured to resolve them.

Optional verification modes exist in some configurations, but "client cert present or not" must align with endpoint security requirements. Never enable optional mode and then assume every request was certificate-authenticated.

If the application wants to use the client certificate's `Principal`, configure an appropriate authentication mechanism (such as `CLIENT-CERT` in `web.xml` with a compatible `Realm`) or handle identity through a verified model. Never use an arbitrary HTTP header in place of TLS authentication results.

## 16. Java Client Keystore/Truststore vs. Tomcat Inbound

Many Tomcat applications also **make outbound HTTPS calls** to database proxies, payment APIs, or internal services. When Tomcat acts as an **HTTP client**, trust runs in the opposite direction from inbound server TLS.

Example:

```mermaid
flowchart LR
    APP["Servlet / Java HTTP client"]
    OUT["Outbound TLS connection"]
    PEER["Internal HTTPS API"]
    TRUST["Java client truststore"]
    APP --> OUT --> PEER
    APP --- TRUST
    TRUST -. "Verify peer API certificate" .-> PEER
```

Common Java system properties:

```text
javax.net.ssl.trustStore
javax.net.ssl.trustStoreType
javax.net.ssl.trustStorePassword
javax.net.ssl.keyStore
javax.net.ssl.keyStoreType
javax.net.ssl.keyStorePassword
```

These properties can affect the JVM's default JSSE context depending on the library and `SSLContext` used by the application. When set at the Tomcat process level, **multiple web applications may be affected simultaneously**. Some HTTP client libraries build custom trust managers/`SSLContext` instances and ignore default system properties.

Therefore:

- The keystore in `SSLHostConfig`/`Certificate` provides the **inbound server** identity for that Connector.
- The truststore in `SSLHostConfig` handles verification of **inbound client certificates**.
- The Java truststore for **outbound HTTPS** serves Java applications verifying external servers.

These are three separate flows to manage independently. Never add a CA to Tomcat's mTLS truststore assuming every Java HTTP client inside a WAR will automatically trust that CA.

## 17. TLS Termination at a Reverse Proxy and the Proxy → Tomcat Hop

Many production deployments terminate HTTPS at Nginx, Apache HTTP Server, an ingress controller, or a load balancer:

```mermaid
flowchart LR
    BROWSER["Browser"]
    EDGE["Reverse proxy / TLS edge"]
    TOMCAT["Tomcat backend"]
    EDGEKEY["Edge certificate + private key"]
    BROWSER -->|"HTTPS :443"| EDGE
    EDGE --- EDGEKEY
    EDGE -->|"HTTP or HTTPS depending on architecture"| TOMCAT
```

When TLS terminates at the proxy:

- The certificate the browser sees usually belongs to the **proxy**, not Tomcat.
- The browser only verifies the proxy's chain and hostname on the first HTTPS hop.
- The proxy → Tomcat hop may be HTTP on a controlled network or HTTPS with its own trust policy.
- If the proxy connects to Tomcat over HTTPS, the proxy acts as a TLS client and must verify the backend certificate per its configuration.
- If using mTLS at the proxy, Tomcat should only trust forwarded client-identity metadata when anti-spoofing and transport protections are in place.

When testing chains with `openssl s_client -connect ...:443`, determine whether you are inspecting the **proxy** or **Tomcat**. A passing check at the edge does not prove the backend Connector TLS is configured correctly.

If the proxy sends `X-Forwarded-Proto` or similar headers so Tomcat knows the original scheme, configure trusted proxies/`RemoteIpValve` properly. Proxy headers never substitute for certificate or TLS verification between hops.

## 18. Verifying Certificate Chains with OpenSSL

### Inspecting Certificate Contents

```bash
openssl x509 -in server.crt -noout \
  -subject -issuer -dates \
  -ext subjectAltName
```

Use the output to confirm hostname, issuer, and validity window. Check Key Usage, Extended Key Usage, and Basic Constraints as needed:

```bash
openssl x509 -in server.crt -noout -text
```

### Offline Chain Verification

If you have verified root and intermediate certificates:

```bash
openssl verify \
  -CAfile trusted-root.pem \
  -untrusted intermediates.pem \
  server.crt
```

An `OK` result proves the chain matches the trust anchor in the test executed, but **does not automatically prove the hostname is right** or that all production client policies will accept it.

### Testing a Live TLS Endpoint

```bash
openssl s_client \
  -connect app.example.test:8443 \
  -servername app.example.test \
  -showcerts \
  -verify_return_error
```

`-servername` sends **SNI**, allowing the server to select the certificate for that hostname when multiple virtual hosts exist. `-showcerts` displays the certificates sent by the server. Verification results also depend on OpenSSL's trust store and the CA parameters provided on the test machine.

If using a private CA, specify the trusted CA file:

```bash
openssl s_client \
  -connect app.example.test:8443 \
  -servername app.example.test \
  -CAfile trusted-root.pem \
  -verify_hostname app.example.test \
  -verify_return_error
```

Never disable hostname/certificate checks to treat a connection as secure. Test with the hostname and trust anchor matching the production path as closely as possible.

## 19. Testing from a Java Client

A certificate may be accepted by OpenSSL yet rejected by a Java client if the two use different truststores, algorithms, JDK policies, or chain-building behaviors.

You can view an endpoint's certificate via `keytool`:

```bash
keytool -printcert \
  -sslserver app.example.test:8443 \
  -rfc
```

To test a Java handshake with a specific trust configuration, use a Java program/HTTP client representative of your real application. In staging, JSSE offers a debug option:

```text
-Djavax.net.debug=ssl,handshake,trustmanager
```

**Caution:** TLS debugging can produce massive logs and potentially expose sensitive connection/metadata details in live environments. Do not enable it broadly in production without time bounds, log access controls, and a plan to turn it off.

Useful diagnostic messages include `PKIX path building failed`, `unable to find valid certification path`, `No subject alternative DNS name matching`, or `handshake_failure`; each points to a different remediation path.

## 20. Common Keystore and Certificate Errors

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Tomcat fails to start HTTPS Connector | Wrong keystore path, password, type, or alias | Catalina logs; `keytool -list`; file read permissions |
| `UnrecoverableKeyException` | Key/keystore password mismatch or cannot decrypt key | Key entry and separate key password if set |
| `Keystore was tampered with, or password was incorrect` | Wrong password or invalid file/type | Open with `keytool` using the exact `storetype` |
| Alias exists but has no private key | Entry is `trustedCertEntry` instead of `PrivateKeyEntry` | `keytool -list -v -alias ...` |
| Browser reports certificate expired | Leaf/intermediate expired or system clock wrong | `Not After`, chain, and NTP sync |
| Browser reports hostname mismatch | SAN does not cover URL hostname | SAN, SNI, DNS, actual host |
| Java client reports `PKIX path building failed` | Missing trust anchor/intermediate or wrong chain | Client truststore, server-sent chain, CA policy |
| One browser works while another client fails | Missing intermediate, differing trust stores/policies | Test endpoint across multiple clients |
| Server sends unexpected certificate | Wrong SNI/`SSLHostConfig`/alias | `openssl s_client -servername ...`, hostname mapping |
| mTLS reports `bad_certificate` / `unknown_ca` | Server truststore does not trust client CA or unsuitable cert | Client CA chain, truststore, EKU, policy |
| TLS handshake succeeds but app returns 403 | Client cert trusted but lacks Principal/role | `CLIENT-CERT` auth, Realm, and authorization |
| TLS reports `protocol_version` | No overlapping TLS versions between client/server | Protocols, JDK/SSL implementation, and policy |
| Certificate updated but clients see old version | Right TLS endpoint not reloaded/restarted or hitting proxy | Process, Connector, edge cert, and deployment |
| `permission denied` reading key | Tomcat account lacks read permission | Owner, ACLs, and filesystem permissions |

Never resolve trust errors by configuring a `TrustManager` that accepts all certificates, enabling a no-op hostname verifier, or turning off verification in production. Those bypasses defeat TLS authentication.

## 21. Layered Diagnostic Workflow

When HTTPS fails, proceed in order:

1. **Identify the TLS endpoint:** browser → proxy or proxy → Tomcat, exact port, and hostname.
2. **Check networking:** is the port listening, are routes/firewalls open, where do timeouts occur?
3. **Check protocol:** TLS versions and SNI sent, compatible cipher groups/algorithms.
4. **Check server identity:** keystore holds a `PrivateKeyEntry`, right alias, key matches certificate.
5. **Check certificate:** SAN, validity dates, EKU, chain from leaf to intermediate.
6. **Check trust anchor:** which truststore the client actually uses; is the root CA trusted?
7. **If mTLS:** does the client have the matching private key and certificate; which truststore does Tomcat use to verify the client?
8. **Check application auth:** if the handshake succeeds but returns 401/403, inspect `Realm`/Principal/roles rather than tweaking TLS.
9. **Correlate logs:** Tomcat connector logs, reverse proxy logs, and client TLS diagnostics via timestamps/correlation IDs.
10. **Reproduce with production-like config:** real hostname, same SNI, same CA, without disabling verification.

An HTTP 502 at a reverse proxy may stem from backend connection/TLS failure, but 502 does not pinpoint which certificate or key failed. Check logs at **both the proxy and Tomcat**.

## 22. Rotation, Renewal, and Certificate Revocation

Certificates expire, private keys may require rotation per policy, and CAs may update chains. TLS management is an ongoing operational process, not a one-time setup.

A safe workflow:

1. Maintain an inventory: hostname, port, SNI, TLS termination point, CA, certificate serial, expiry, alias, keystore path, and owner.
2. Issue or generate new keys/certificates per policy; protect private keys from creation.
3. Verify leaf, intermediate, SAN, EKU, and key matching with offline tools.
4. Package the new keystore or update PEMs at a **managed path**; never overwrite live files without a rollback plan.
5. Distribute secrets and files over secure channels; restrict owner/read access to the required service account only.
6. Test on staging using the actual JDK/Tomcat/SSL implementation.
7. Roll out node-by-node in clusters; update proxies/ingresses if they terminate TLS.
8. Reload/restart Connectors or instances via a **supported, verified procedure**; never assume every Tomcat version auto-reloads keys.
9. Verify the live endpoint externally with SNI and on the proxy → backend hop if applicable.
10. Retain old artifacts for rollback per security policy, then revoke/delete old keys cleanly.

Automated alerts at multiple thresholds before expiry help prevent outages. Monitor **both leaf and intermediate** certificates and target the actual endpoint, rather than inspecting files on disk while missing what the live process actually serves.

### Revocation Is Necessary but Does Not Replace Expiry

CRL/OCSP and revocation mechanisms vary in support, policy, and enforcement across clients and SSL stacks. Never assume all clients perform online revocation checks. If a private key may be compromised, trigger the PKI incident response process, revoke, and replace keys and certificates—do not wait for expiry.

## 23. Secrets and File Access Permissions

A keystore containing a private key is a sensitive asset. If an attacker obtains the private key, they can impersonate the endpoint under the right conditions. Therefore:

- Never commit PKCS#12 files containing private keys, PEM private keys, or passwords to source repositories.
- Never package private keys into WARs, public Docker image layers, or web-served directories.
- Use file permissions/ACLs restricted to the service account and approved operations groups.
- Separate secrets across dev, staging, and production.
- Never use sample passwords like `changeit` for production keys.
- Prefer secret managers, managed identities, or HSMs when security requirements demand them.
- Avoid passing passwords in command-line arguments or debug logs.
- Encrypt backups and enforce access controls and recovery/rotation procedures.
- When sharing public certificate files, remember that **a certificate is not a private key**; still verify the file does not accidentally contain the private key.

In containers/Kubernetes, mounting secrets onto the filesystem must pair with proper permissions, rotation monitoring, and a reload mechanism. A platform updating a secret file does not guarantee Tomcat has loaded the new key material.

## 24. End-to-End Verification Lab

Practice on a staging Tomcat instance:

1. Prepare a test hostname `app.example.test` with valid DNS/hosts mapping.
2. Create a PKCS#12 keystore and CSR, and have an internal CA sign a leaf with a matching SAN.
3. Import/package the complete leaf and intermediates, keeping the private key in the keystore.
4. Verify `PrivateKeyEntry`, alias, chain length, and expiry using `keytool`.
5. Configure `SSLHostConfig` in Tomcat with the keystore, a securely supplied password, and suitable TLS versions.
6. Start Tomcat and use OpenSSL with SNI to verify the certificate sent by the server.
7. Install the trust anchor into the **test client** via an approved process; verify an HTTPS request succeeds **without disabling verification**.
8. Intentionally test with a different hostname (in staging) to observe the SAN mismatch error.
9. Temporarily omit an intermediate from the chain in the test environment to observe client behavior; restore immediately after testing.
10. Create a CA truststore for client certificates, enable mTLS on the staging Connector, and test clients with and without certificates.
11. If routing through a reverse proxy, verify both TLS hops separately; compare edge and backend certificates.
12. Rehearse rotating to a new keystore and rolling back, verifying the live endpoint after deployment.

Record in your notes: hostname/SNI, certificate serial and expiry, issuer, intermediate list, trust anchor, alias and entry type, TLS version, TLS termination point, handshake status, and response time. Never record passwords or private keys in lab reports.

## 25. Pre-Production HTTPS/TLS Checklist

- [ ] Exact TLS termination point identified: proxy/ingress or Tomcat Connector.
- [ ] Server holds the private key matching the leaf certificate with restricted access permissions.
- [ ] Keystore contains `PrivateKeyEntry` with the right alias, right store type, and valid chain.
- [ ] Leaf SAN matches every allowed hostname.
- [ ] Certificate is unexpired, valid for `serverAuth`, and uses policy-compliant algorithms.
- [ ] Server presents all required intermediate chains without relying on browser auto-fetching.
- [ ] Clients verify certificates using valid trust anchors without disabling hostname verification.
- [ ] Server keystore is kept distinct from Tomcat's truststore used for client mTLS.
- [ ] If using mTLS, server-side CA trust and Principal/role mapping are clearly configured.
- [ ] If using outbound HTTPS, Java HTTP client truststore is managed separately from inbound Connectors.
- [ ] If using SNI/multiple hostnames, each `SSLHostConfig` certificate is verified.
- [ ] TLS versions and ciphers are restricted per policy on a supported JDK/SSL implementation.
- [ ] Property/secret source actually resolves password placeholders.
- [ ] Filesystem permissions on private keys/keystores checked and no secrets committed.
- [ ] End-to-end connectivity through proxy and backend tested matching production topology.
- [ ] Rotation schedule, expiry alerts, revocation procedure, and rollback plan are in place.
- [ ] Logs from client, proxy, and Tomcat reviewed when handshake/PKIX errors occur.
- [ ] No trust-all `TrustManager` or disabled hostname verification used in production.

**The keystore provides the keys and certificates for Tomcat to prove its identity; the truststore defines which CAs a party agrees to trust; the certificate chain connects the leaf to a trust anchor already held by the verifying party.** When all three are managed properly, HTTPS configurations are more reliable, easier to renew, and simpler to troubleshoot across reverse proxy, direct TLS, or mutual TLS setups.
