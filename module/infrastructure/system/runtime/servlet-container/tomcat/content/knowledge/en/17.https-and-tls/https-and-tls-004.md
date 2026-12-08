# JKS, PKCS12, and Certificate Material in Supported Configurations

A Tomcat Connector serving HTTPS must have a **server identity**: a private key and its matching TLS certificate, usually accompanied by intermediate CA certificates. When client certificate authentication (mutual TLS — mTLS) is enabled, Tomcat also needs a **list of trusted CAs** or another verification mechanism to validate certificates presented by clients. This TLS material can be stored in a Java KeyStore (JKS), PKCS#12, PEM files, or a store managed by a provider or operating system.

In practice, it is not just a choice between a `.jks` or `.p12` file. Operators must also determine the actual keystore type, private key alias, keystore password, private key password, certificate chain, SAN/Extended Key Usage, SNI name, and the TLS implementation Tomcat uses. A seemingly valid configuration missing a private key or specifying the wrong alias can prevent the Connector from starting; an unexpired certificate missing a SAN or intermediate will still cause clients to reject the connection.

This lesson focuses on **JKS, PKCS12, and certificate material in configurations supported by Tomcat**. Examples correspond to Apache Tomcat 11.0.x with the NIO Connector, using illustrative values with no real secrets. When using Tomcat 9/10, different patches/JDKs/providers, or reverse proxy setups, consult documentation for your exact environment.

## 1. Components That Actually Participate in TLS

### 1.1. Server Certificate and Private Key

A server X.509 certificate provides information about:

- **Subject / SAN (Subject Alternative Name):** DNS names or IPs clients can use to verify the server name.
- **Public key:** the public key bound to the certificate.
- **Issuer:** the CA that issued the certificate.
- **Validity:** `Not Before` and `Not After` timestamps.
- **Key Usage / Extended Key Usage (EKU):** permitted uses, typically including `serverAuth` for TLS servers.
- **Digital signature:** the issuer's signature allowing clients to verify the trust chain.

The corresponding private key must be kept secret by the server. The certificate and private key form a **key pair**: the public certificate can be distributed to clients, whereas the private key must **never** be sent to clients.

Structural example:

```text
TLS server identity
├── Private key                     SECRET
└── Leaf/server certificate         Can be public
    ├── SAN = orders.example.test
    ├── EKU = serverAuth
    └── Issuer = Intermediate CA
```

You cannot drop a certificate-only file into a server keystore in place of a private key. Because the TLS handshake requires the server to prove key possession, the configuration must supply the matching private key.

### 1.2. Certificate Chain and Trust Anchor

A common PKI has three tiers:

```mermaid
flowchart TB
    R[Root CA certificate<br/>Client trusts from trust store]
    I[Intermediate CA certificate]
    L[Server leaf certificate<br/>orders.example.test]
    R -->|Signs intermediate certificate| I
    I -->|Signs server certificate| L
    L -->|Server sends during handshake| C[TLS client verifies chain + name + validity]
    I -->|Server usually sends intermediate| C
    R -.->|Client already has trust anchor| C
```

The server normally sends the **leaf and required intermediates**, without necessarily sending the root CA. The client uses trust anchors from **its own** OS/browser/JVM truststore to evaluate the chain.

Distinguish between:

- **Leaf certificate:** the HTTPS domain certificate.
- **Intermediate chain:** intermediate CA certificates used to construct the trust path.
- **Root CA:** trust anchor managed by the verifying party.
- **Private key:** proof the server owns the corresponding key; never part of the public chain.

Missing intermediates can cause some clients to fail with `unable to get local issuer certificate` even while other browsers succeed due to cached intermediates.

### 1.3. Keystore and Truststore

| Component | What Does It Contain? | What Does Tomcat Use It For? |
|---|---|---|
| **Server keystore** | `PrivateKeyEntry` with private key + certificate chain; may have other entries | Proving the **Tomcat server's** identity |
| **Server truststore** | Trusted CA certificates and trust policies | Verifying **client certificates** when mTLS is enabled |
| **Client truststore** | CAs trusted by the client | Verifying the **server certificate** sent by Tomcat |
| **Client keystore** | Client's private key + certificate | Client proving its identity when Tomcat requires mTLS |

One store can hold multiple entry types, but production designs should separate responsibilities cleanly. **A keystore is not automatically a truststore.** If an operator only adds a root CA to the server keystore without a server `PrivateKeyEntry`, the Connector still lacks a private key for HTTPS.

### 1.4. Who Actually Terminates TLS?

```text
Model A — Direct TLS at Tomcat:
Browser -- HTTPS --> Tomcat :8443 -- Servlet

Model B — TLS terminated at proxy:
Browser -- HTTPS --> Nginx/LB -- HTTP --> Tomcat :8080

Model C — Re-encryption:
Browser -- HTTPS --> Nginx/LB -- HTTPS --> Tomcat :8443
```

In Model B, the public certificate seen by the browser belongs to the **proxy**, not Tomcat. You do not need to configure an HTTPS server keystore on a plain HTTP Connector just because external users visit an `https://` URL. In Model C, the proxy acts as a TLS client on the backend hop and must verify the backend certificate per policy; if backend mTLS is used, both sides need the appropriate TLS material.

Attributes like `scheme`, `secure`, `proxyName`, `proxyPort`, and forwarded headers govern how Servlets perceive the external URL; they **do not replace** performing a TLS handshake or validating certificates.

## 2. Comparing JKS, PKCS12, PEM, and Other Key Stores

### 2.1. JKS

**JKS (Java KeyStore)** is Java's traditional keystore format. It is primarily managed with `keytool` and `java.security.KeyStore` APIs.

Advantages:

- Compatible with many legacy Java applications.
- Supports trusted certificate entries and private keys.
- Easy to inspect aliases and certificate chains with `keytool`.

Limitations:

- Java-specific, harder to exchange directly with non-Java TLS software.
- Password protection on a JKS file should not be mistaken for a secret manager or HSM.
- Can create maintenance friction when certificate issuance pipelines only emit PEM/PFX files.

JKS remains supported in Tomcat; there is no need to migrate every legacy system immediately if key management policies and compatibility tests are already in place. For new cross-platform provisioning pipelines, PKCS12 is usually preferable.

### 2.2. PKCS12

**PKCS#12** is a standard key/certificate exchange format, commonly carrying `.p12` or `.pfx` extensions. A single file can contain a private key, certificate chain, and metadata like alias/friendly name.

Advantages:

- Interoperates with Java `keytool`, OpenSSL, Windows ecosystems, and many certificate tools.
- Packages a server identity into one trackable/versionable artifact.
- Fits CI/CD pipelines well when a CA delivers PEM certificates and keys.

Notes:

- A `.p12` file still holds a **sensitive private key**; protect its password and ACLs.
- Some tools/providers require the private key password and store password to match.
- A PKCS12 file can hold multiple key entries; you must identify which alias is selected.
- Compatibility of internal PKCS12 encryption algorithms depends on the JDK/provider/OpenSSL version.

### 2.3. PEM

**PEM** is Base64 encoding with markers separating certificate and private key blocks. This documentation omits private key blocks—even dummy keys—to avoid confusion with usable secrets.

```text
server.crt     PEM-encoded X.509 certificate (public)
server.key     PEM-encoded private key (secret)
chain.pem      PEM-encoded issuer/intermediate certificates (public)
```

A PEM file can hold one or more certificates; a PEM key file holds a private key that may or may not be passphrase-encrypted.

Tomcat 11 supports PEM-style configuration **directly** via `certificateFile`, `certificateKeyFile`, and `certificateChainFile`. This is the **OpenSSL attribute style**, though Tomcat documentation confirms modern TLS Connectors support both JSSE and OpenSSL configuration styles regardless of TLS implementation, provided the two styles are not mixed within the same group.

### 2.4. PKCS11, Windows Certificate Store, and Providers

Beyond JKS/PKCS12, Java providers can supply:

- **PKCS11:** keys stored in an HSM/token accessed through a provider, typically non-exportable to files.
- **Windows-MY / Windows-MY-LOCALMACHINE:** certificates and private keys from the Windows Certificate Store.
- **DKS or provider-specific stores:** require matching URIs, providers, and configurations.

Do not assume every provider supports the same capabilities or syntax. For `Windows-MY`, Tomcat 11 recommends pinning the JSSE Java TLS implementation because private keys in the Windows store cannot be returned in encoded form to the OpenSSL implementation.

### 2.5. Quick Selection Table

| Criterion | JKS | PKCS12 | Direct PEM |
|---|---|---|---|
| Stores server private key + chain | Yes | Yes | Yes, typically separate files |
| Management tools | `keytool` | `keytool`, `openssl` | `openssl`, CA tools |
| Portability | Mainly Java | Broad | Broad |
| Tomcat configuration | `certificateKeystoreType="JKS"` | `certificateKeystoreType="PKCS12"` | `certificateFile` + `certificateKeyFile` |
| Key selection via alias | Yes | Yes | Does not use Java keystore key aliases |
| Common risks | Legacy store/passwords | Alias, password, PKCS12 encryption compatibility | Key exposure via ACLs, misassembled chain/key, PEM parsing |
| Best used when | Maintaining legacy Java systems | New Java setups, cross-platform artifacts | CA pipeline emits PEMs and TLS endpoint supports them directly |

**An important trap:** modern JDK `keytool` defaults to creating PKCS12; in Tomcat 11 specifically, if `certificateKeystoreType` is omitted and the system property `javax.net.ssl.keyStoreType` is unset, Tomcat's documented default remains **JKS**. To avoid mismatches, always declare the type explicitly when using PKCS12.

## 3. Inspecting Certificates Before Configuring Tomcat

### 3.1. SAN Matters More Than Common Name

Modern HTTPS clients verify hostnames primarily via **Subject Alternative Name**. A certificate with only `CN=orders.example.test` and no matching DNS SAN may be rejected.

Example:

```text
Subject: CN=orders.example.test
X509v3 Subject Alternative Name:
    DNS:orders.example.test
    DNS:api.orders.example.test
```

If clients connect directly by IP, the SAN must contain the corresponding IP address; a DNS entry containing an IP string is not necessarily treated as a valid IP SAN.

Wildcards like `*.example.test` only match within standard hostname-verification rules; do not expect them to match `a.b.example.test` or the apex domain `example.test`.

### 3.2. Certificates Must Be Suitable for TLS Server Authentication

For a server certificate, verify:

- The key pair actually matches.
- The certificate is unexpired and already within its validity window.
- SAN covers the hostname clients request.
- EKU permits `serverAuth`, if EKU is present.
- Key Usage and algorithms match the handshake/TLS stack.
- The issuer chain builds to a CA trusted by clients.
- Algorithm and key length comply with current security policy.

When Tomcat 11 auto-selects an alias, it checks EKU `serverAuth`/`anyExtendedKeyUsage` or certificates without EKU. However, if you **configure an explicit alias**, Tomcat generally uses that alias even if the certificate is unsuitable; validate beforehand in the pipeline.

### 3.3. Inspecting PEM Certificates with OpenSSL

```bash
# View subject, issuer, dates, and SAN/EKU details.
openssl x509 -in server.crt -noout -text

# Print validity dates only.
openssl x509 -in server.crt -noout -dates

# Check if the certificate remains valid for at least 30 more days.
openssl x509 -in server.crt -noout -checkend 2592000

# View the public SHA-256 fingerprint.
openssl x509 -in server.crt -noout -fingerprint -sha256
```

`openssl x509` reads public certificates; there is no need—and no reason—to send private keys to external analysis tools.

### 3.4. Verifying That the Private Key Matches the Certificate

You can compare the public key exported from the certificate against the public key of the private key:

```bash
# Print SHA-256 hash of public key extracted from certificate.
openssl x509 -in server.crt -pubkey -noout |
  openssl pkey -pubin -outform DER |
  openssl dgst -sha256

# Print SHA-256 hash of public key derived from private key.
openssl pkey -in server.key -pubout -outform DER |
  openssl dgst -sha256
```

Both hashes must be identical. The second command may prompt for a passphrase to read the private key. Never print keys to terminals/logs or use `-nodes` to export sensitive material in uncontrolled environments.

For non-exportable keys in an HSM/Windows store, use provider-supported verification methods instead of attempting to export the key.

### 3.5. A Complete Chain Does Not Mean Unconditional Trust

A chain can be ordered properly yet still be rejected by clients if:

- The root CA is missing from the client's truststore.
- The certificate is revoked or not yet valid.
- The hostname/SAN does not match.
- The algorithm violates security policy.
- The chain lacks an intermediate, is out of order, or contains the wrong issuer.

Always verify using **real client tooling** and the actual production hostname, not just `openssl x509 -text`.

## 4. TLS Configuration Architecture of a Tomcat Connector

### 4.1. `Connector` → `SSLHostConfig` → `Certificate`

In Tomcat 11, HTTPS configuration resides in `server.xml` with this hierarchy:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate ... />
    </SSLHostConfig>
</Connector>
```

This is only a structural skeleton; certificate material must replace `...`. Responsibilities:

- `Connector`: port/protocol, enabling TLS, setting HTTPS request attributes.
- `SSLHostConfig`: TLS virtual host (SNI) config, protocol versions, mTLS, truststore, and cipher policy.
- `Certificate`: server key/certificate and loading method via JKS/PKCS12/PEM/provider.

Every TLS Connector requires at least one `SSLHostConfig`; every `SSLHostConfig` normally requires at least one `Certificate` (except PreSharedKey configurations with OpenSSL).

### 4.2. JSSE Implementation vs. JSSE Configuration Style

These two concepts are distinct:

- **TLS implementation:** Java JSSE, OpenSSL via Tomcat Native, or OpenSSL FFM when supported by the runtime.
- **Configuration style:** Java keystore attributes (JSSE style) or PEM files (OpenSSL style).

Tomcat 11 allows either attribute style on NIO/NIO2 TLS Connectors regardless of TLS implementation, provided each attribute group is used **consistently**; never mix `certificateKeystoreFile` and `certificateKeyFile` to define a single identity.

If you need to pin a specific implementation:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true"
           sslImplementationName="org.apache.tomcat.util.net.jsse.JSSEImplementation">
    <SSLHostConfig>
        <Certificate ... />
    </SSLHostConfig>
</Connector>
```

Pinning an implementation is not required for every application. However, when relying on the Windows certificate store or a non-exportable key provider, pinning Java JSSE may be necessary.

### 4.3. Key Attributes for Keystore Style

| Attribute in `<Certificate>` | Meaning |
|---|---|
| `certificateKeystoreFile` | JKS/PKCS12 file or provider store URI |
| `certificateKeystoreType` | Type, e.g., `JKS` or `PKCS12` |
| `certificateKeystorePassword` | Keystore password (avoid embedding plaintext in XML) |
| `certificateKeystorePasswordFile` | File containing keystore password, takes precedence over inline password |
| `certificateKeyAlias` | `PrivateKeyEntry` alias used for the TLS server |
| `certificateKeyPassword` | Private key password if different from store password |
| `certificateKeyPasswordFile` | File containing private key password |
| `certificateKeystoreProvider` | Java provider if not using the default |
| `type` | Certificate type: `RSA`, `EC`, `DSA`, `MLDSA`, or `UNDEFINED` |

Relative paths are normally resolved from `$CATALINA_BASE`. Use absolute paths or intentional relative paths; never rely on a terminal's current working directory or an admin's home directory.

### 4.4. Key Attributes for PEM Style

| Attribute | Meaning |
|---|---|
| `certificateFile` | PEM file containing the server leaf certificate |
| `certificateKeyFile` | PEM file containing the matching private key |
| `certificateChainFile` | PEM file containing the issuing CA chain; **do not place the leaf first** |
| `certificateKeyPassword` | Passphrase of the PEM private key, if any |
| `certificateKeyPasswordFile` | File containing the PEM key passphrase |
| `type` | Certificate type when distinguishing multiple key types |

Pair `certificateFile="conf/tls/server.crt"` with `certificateKeyFile="conf/tls/server.key"`. Do not merge the private key into the certificate file just to reduce file count; Tomcat documentation notes this fallback behavior but **does not recommend it**.

## 5. Configuring HTTPS with PKCS12

### 5.1. File Layout

Example placement of TLS material:

```text
$CATALINA_BASE/
├── conf/
│   ├── server.xml
│   └── tls/
│       ├── orders-server.p12
│       └── orders-server.p12.pass
├── logs/
├── temp/
└── webapps/
    └── orders.war
```

The `.p12` file holds the server `PrivateKeyEntry` and certificate chain. The `.pass` file is a secret—**never** package it in a WAR, commit it to Git, or leave it readable over HTTP endpoints. Configure ACLs so only the Tomcat service account and secret-provisioning system can read it.

### 5.2. Example SSLHostConfig Using PKCS12

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">

    <SSLHostConfig hostName="_default_"
                   protocols="TLSv1.2,TLSv1.3">

        <Certificate
            certificateKeystoreFile="conf/tls/orders-server.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePasswordFile="conf/tls/orders-server.p12.pass"
            certificateKeyAlias="orders-server"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

Explanation:

1. `port="8443"`: internal or testing HTTPS port. Listening on 443 may require OS-level privileges/configuration.
2. `SSLEnabled="true"`: enables TLS for the Connector.
3. `scheme="https" secure="true"`: Servlets see the request as secure.
4. `protocols="TLSv1.2,TLSv1.3"`: enables only TLS 1.2/1.3 if supported by the JDK/TLS implementation and clients.
5. `certificateKeystoreFile`: path to PKCS12 relative to `CATALINA_BASE`.
6. `certificateKeystoreType="PKCS12"`: **explicitly declared** to avoid defaulting to JKS.
7. `certificateKeystorePasswordFile`: Tomcat reads the password from a read-protected file.
8. `certificateKeyAlias="orders-server"`: selects the exact `PrivateKeyEntry`.
9. `type="RSA"`: because the example certificate uses RSA.

If the private key entry uses a separate password from the store password, configure `certificateKeyPasswordFile` or the appropriate attribute. With PKCS12 files generated by many tools, the same password is often used for both store and key for compatibility; verify in practice.

### 5.3. Checking the Alias in PKCS12

```bash
keytool -list -v \
  -keystore /srv/tomcat-orders/conf/tls/orders-server.p12 \
  -storetype PKCS12
```

When the right password is entered, output should contain:

```text
Alias name: orders-server
Entry type: PrivateKeyEntry
Certificate chain length: 2
```

This is **illustrative** output. Chain length depends on the CA and imported files. What matters is that the entry type is `PrivateKeyEntry`, not just `trustedCertEntry`.

If multiple `PrivateKeyEntry` items exist, set `certificateKeyAlias` to select the exact one with the right SAN/EKU. Do not depend on keystore alias listing order.

### 5.4. JDK and Tomcat Defaults May Differ

Oracle `keytool` docs for modern JDKs state `keystore.type=pkcs12` as the default. Tomcat 11 docs state that when `certificateKeystoreType` is omitted, Tomcat defaults to `JKS` unless overridden by a system property.

A file named `server.jks` does not guarantee JKS format; likewise, `server.p12` does not prove PKCS12 if someone renamed it manually. **Inspect the real format and declare the type explicitly in configuration.**

Some JDK providers include a compatibility mode to read a different format than requested; do not rely on auto-detection as a production contract.

## 6. Configuring HTTPS with JKS

### 6.1. Intentional JKS Example

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="conf/tls/orders-server.jks"
            certificateKeystoreType="JKS"
            certificateKeystorePasswordFile="conf/tls/orders-server.jks.pass"
            certificateKeyAlias="orders-server"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

When using JKS, ensure alias `orders-server` holds a `PrivateKeyEntry` and a valid certificate chain. Do not point `certificateKeystoreFile` to a CA-only truststore expecting Tomcat to invent a server identity.

### 6.2. Why Keep the Type Explicit?

Even though Tomcat 11 defaults to JKS, explicitly setting `certificateKeystoreType="JKS"`:

- Prevents misinterpretation when moving files across environments with different JDKs.
- Tells operators the real format without guessing from file extensions.
- Makes release manifests unambiguous.
- Reduces errors when migrating to PKCS12 or other providers.

Never treat keystore type as a security control in place of protecting secrets and private keys.

### 6.3. Migrating JKS → PKCS12

If a legacy application uses JKS, you can convert it using `keytool -importkeystore`:

```bash
keytool -importkeystore \
  -srckeystore orders-server.jks \
  -srcstoretype JKS \
  -destkeystore orders-server.p12 \
  -deststoretype PKCS12
```

The tool prompts for the required passwords. Ensure:

- The destination file has no unintended entry/alias conflicts.
- Full chain and private key are intact after import.
- A protected backup copy of the original artifact is retained for rollback.
- Password policy is applied to the destination file.
- `server.xml` is updated to `certificateKeystoreType="PKCS12"` and the new file path.
- Handshake, hostname, chain, and app functionality are tested before production.

Do not delete the old JKS immediately after running the command; inspect the new keystore and roll it out in staging first.

## 7. Creating a Self-Signed PKCS12 for a Lab Environment

### 7.1. Why Self-Signed Should Only Be Used in Labs

Self-signed certificates help you learn keystore structure and TLS handshakes without a production CA. However, standard browsers and clients will not trust them unless explicitly added to a truststore. **Never use self-signed certificates and disable TLS verification in production.**

### 7.2. Creating with `keytool -genkeypair`

Example on a JDK supporting RSA and SAN:

```bash
keytool -genkeypair \
  -alias orders-server \
  -keyalg RSA \
  -keysize 3072 \
  -validity 30 \
  -dname "CN=localhost, OU=Lab, O=Example, C=VN" \
  -ext "SAN=dns:localhost,ip:127.0.0.1" \
  -storetype PKCS12 \
  -keystore orders-lab.p12
```

The command prompts for passwords interactively. Do not pass passwords via `-storepass` in shared commands or CI logs.

Lab contents:

- Alias `orders-server`.
- 3072-bit RSA key.
- Self-signed certificate valid for 30 days.
- SANs for `localhost` and `127.0.0.1`.
- PKCS12 rather than relying on `keytool` defaults.

If clients connect via `orders.example.test` rather than `localhost`, the SAN must include that name. Changing the `Host` header or using `curl --resolve` does not alter a certificate's SAN.

### 7.3. Inspecting the Created File

```bash
keytool -list -v -keystore orders-lab.p12 -storetype PKCS12

# Export only the public certificate (not the private key).
keytool -exportcert -rfc \
  -alias orders-server \
  -keystore orders-lab.p12 \
  -storetype PKCS12 \
  -file orders-lab.crt
```

Then inspect the certificate:

```bash
openssl x509 -in orders-lab.crt -noout -subject -issuer -dates
```

Never put `orders-lab.p12` or its password in documentation or repositories. A self-signed lab certificate never substitutes for a production CA.

### 7.4. Configuring the Connector for the Lab

Move `orders-lab.p12` into the authorized TLS directory, create the password file using your lab secret-provisioning method, and configure as in Section 5 with `certificateKeyAlias="orders-server"`.

Verify with:

```bash
curl --cacert orders-lab.crt \
  https://localhost:8443/
```

This tells the client to trust the supplied lab certificate as the CA/trust anchor for this check. Never use `curl -k` to "fix" chain/hostname errors; `-k` skips certificate verification and defeats one of HTTPS's primary protections.

## 8. From CSR to a CA-Issued Certificate

### 8.1. Creating a Key Pair and CSR Inside the Keystore

When using `keytool` with a PKCS12 server identity, you can generate a CSR from the existing key:

```bash
keytool -certreq \
  -alias orders-server \
  -keystore orders-server.p12 \
  -storetype PKCS12 \
  -file orders-server.csr \
  -ext "SAN=dns:orders.example.test"
```

This step runs **after creating the `PrivateKeyEntry`** in the keystore via `-genkeypair`; it does not generate a new private key during CSR creation.

Send the CSR to the CA through your approved process. The CA must verify domain ownership and issue a certificate containing the required SANs and EKU. Do not assume every CA honors every extension requested in a CSR verbatim.

### 8.2. Importing the CA Reply into the Same Alias

Once the CA issues the certificate or chain, import it into the **alias already holding the private key**:

```bash
keytool -importcert \
  -alias orders-server \
  -file orders-ca-reply.pem \
  -keystore orders-server.p12 \
  -storetype PKCS12
```

`orders-ca-reply.pem` must be in a format supported by `keytool` with the full chain or trusted root/intermediates per the import method. When the alias is a `PrivateKeyEntry`, importing the certificate reply updates that entry's certificate chain rather than creating a standalone `trustedCertEntry`.

If you import the leaf under a brand-new alias (e.g., `-alias new-leaf`) instead of the alias holding the private key, you may create only a trusted certificate entry, leaving Tomcat without the expected key/cert pair.

### 8.3. Verifying After Import

```bash
keytool -list -v \
  -alias orders-server \
  -keystore orders-server.p12 \
  -storetype PKCS12
```

Check:

- `Entry type: PrivateKeyEntry`.
- Certificate chain contains the required intermediates.
- SAN matches the hostname.
- Issuer, validity, EKU, and signature algorithm.
- No stale file or alias is still referenced by Tomcat.

Never deploy a new certificate to production before verifying the CA reply matches the private key in the keystore.

## 9. Building PKCS12 from PEM with OpenSSL

### 9.1. Typical CA-Issued File Set

A certificate bundle from a CA or ACME client may include:

```text
server.crt              # Leaf certificate for orders.example.test
server.key              # Matching private key
intermediates.pem       # One or more issuing CA intermediates
fullchain.pem           # Usually leaf + intermediate(s)
```

These are illustrative names; many CAs use different names. Always verify file order and contents rather than assuming from filenames.

### 9.2. Importing with OpenSSL

If you have `server.key`, `server.crt`, and `intermediates.pem`:

```bash
openssl pkcs12 -export \
  -inkey server.key \
  -in server.crt \
  -certfile intermediates.pem \
  -name orders-server \
  -out orders-server.p12
```

OpenSSL prompts for the private key passphrase if present and an export password to protect the PKCS12 output. Never pass passwords inline via options like `-passout pass:...` on shared shells.

This keeps the private key and chain together in one artifact. Afterward, verify with `keytool -list -v -storetype PKCS12`. If the keystore uses encryption algorithms unsupported by the target JDK, Tomcat may fail to read the store; generate PKCS12 using tools/algorithms compatible with your live Java runtime.

### 9.3. Avoid Duplicating the Leaf in the Chain

When passing `-in server.crt`, `intermediates.pem` should contain only the issuing CA intermediates. Do not prepend the leaf certificate again.

In Tomcat's **direct PEM** configuration, `certificateChainFile` must also not have the leaf as its first entry. If a CA delivers `fullchain.pem` containing leaf + intermediate, you may need to split leaf and intermediate to match `certificateFile` / `certificateChainFile`.

### 9.4. Verifying the Chain from a Client Perspective

After Tomcat loads the new PKCS12 file, test from a client without cached intermediates:

```bash
openssl s_client \
  -connect orders.example.test:443 \
  -servername orders.example.test \
  -verify_hostname orders.example.test \
  -verify_return_error \
  -showcerts < /dev/null
```

If TLS terminates at a proxy, this checks the **proxy's** certificate, not necessarily Tomcat's backend. For direct Tomcat checks, adjust address/port accordingly or target a private node using controlled DNS/SNI.

## 10. Direct PEM Configuration Instead of a Keystore

### 10.1. Example Using Three PEM Files

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">

    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateFile="conf/tls/server.crt"
            certificateKeyFile="conf/tls/server.key"
            certificateChainFile="conf/tls/intermediates.pem"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

Advantages:

- No need to convert PEM to PKCS12 when your pipeline already issues PEMs.
- Easy to swap leaf/chain per issuance workflow.
- Fits volume/secret-mount certificate management well.

Requirements:

- Key and cert must match.
- Server process must be able to read the private key.
- Chain file must have the right format and order.
- If the key is encrypted, passphrase must be configured via a Tomcat-supported mechanism.
- Prevent runtime users or web apps from accessing TLS files unnecessarily.

### 10.2. Avoid Mixing PEM and Keystore Styles

**Wrong:**

```xml
<Certificate
    certificateKeystoreFile="conf/tls/orders.p12"
    certificateKeystoreType="PKCS12"
    certificateKeyFile="conf/tls/server.key"
    type="RSA" />
```

This mixes identifying attributes from two different configuration styles. Tomcat 11 requires using one consistent style for a given certificate/key group.

**Right:** use either `certificateKeystoreFile` + type + alias + password, **or** `certificateFile` + `certificateKeyFile` + `certificateChainFile`.

### 10.3. JSSE Provider Does Not Mean "Reads JKS Only"

Tomcat 11 can use the Java JSSE TLS implementation with PEM-style certificate configuration; conversely, it can use the OpenSSL TLS implementation with Java keystore style. Do not conclude from the TLS library name that you must convert every artifact between PEM and PKCS12.

When a TLS provider depends on private key exportability (such as Windows store or PKCS11), check specific support. Never change production providers based solely on general compatibility assumptions.

## 11. SNI: Multiple Certificates on One Port

### 11.1. Role of SNI

Server Name Indication (SNI) is a TLS `ClientHello` extension letting the client announce its desired hostname before the handshake finishes. Tomcat uses SNI to select the matching `SSLHostConfig` and certificate.

SNI selects the **TLS certificate**; the HTTP `Host` header or HTTP/2 `:authority` is used afterward to select the HTTP virtual host. These are two separate decisions, so ensure hostname/certificate configurations and application `Host` definitions remain aligned.

### 11.2. Two-Hostname Example

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true"
           defaultSSLHostConfigName="orders.example.test">

    <SSLHostConfig hostName="orders.example.test"
                   protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="conf/tls/orders.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePasswordFile="conf/tls/orders.pass"
            certificateKeyAlias="orders-server"
            type="RSA" />
    </SSLHostConfig>

    <SSLHostConfig hostName="admin.example.test"
                   protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="conf/tls/admin.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePasswordFile="conf/tls/admin.pass"
            certificateKeyAlias="admin-server"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

In this setup:

- SNI `orders.example.test` selects the orders certificate.
- SNI `admin.example.test` selects the admin certificate.
- Clients sending no SNI or an unmatched hostname fall back to `defaultSSLHostConfigName` if properly configured.
- Ensure the intended applications actually serve those domains and Host mappings do not inadvertently expose unauthorized access.

### 11.3. Testing Each Hostname

```bash
openssl s_client -connect 127.0.0.1:8443 \
  -servername orders.example.test \
  -verify_hostname orders.example.test \
  -showcerts < /dev/null

openssl s_client -connect 127.0.0.1:8443 \
  -servername admin.example.test \
  -verify_hostname admin.example.test \
  -showcerts < /dev/null
```

If certificates are issued by a private CA, pass the matching CA trust file (e.g., `-CAfile internal-root.pem`) to verify the chain; otherwise, trust errors do not by themselves prove SNI picked the wrong certificate.

Never run `openssl s_client -connect 127.0.0.1:8443` **without `-servername`** when verifying virtual hosts, as it may return the default certificate instead of the target virtual host's certificate.

### 11.4. Multiple Key Types for the Same SNI Hostname

Tomcat permits multiple `Certificate` elements inside one `SSLHostConfig`, such as one RSA and one EC certificate. When multiple Certificates are declared, `type` is required and must be unique:

```xml
<SSLHostConfig hostName="orders.example.test">
    <Certificate certificateKeystoreFile="conf/tls/orders-rsa.p12"
                 certificateKeystoreType="PKCS12"
                 certificateKeystorePasswordFile="conf/tls/orders-rsa.pass"
                 certificateKeyAlias="orders-rsa" type="RSA" />

    <Certificate certificateKeystoreFile="conf/tls/orders-ec.p12"
                 certificateKeystoreType="PKCS12"
                 certificateKeystorePasswordFile="conf/tls/orders-ec.pass"
                 certificateKeyAlias="orders-ec" type="EC" />
</SSLHostConfig>
```

The certificate `type` must match the public key algorithm, and certificates for the same hostname should cover the domain with proper SANs. Do not enable dual certificates without a clear need and thorough client compatibility testing.

## 12. Mutual TLS: Truststore to Verify Client Certificates

### 12.1. What Is mTLS?

Standard TLS: **client verifies server**.

mTLS: **server also verifies client certificate**. Tomcat must have trust material for the CA issuing client certificates, and the client must hold its own private key and certificate.

```mermaid
sequenceDiagram
    participant C as mTLS client
    participant T as Tomcat HTTPS Connector
    participant TS as Server truststore
    C->>T: ClientHello + SNI
    T-->>C: Server certificate chain
    C->>C: Verify server chain and SAN
    T-->>C: Request client certificate
    C->>T: Client certificate and proof of private key ownership
    T->>TS: Verify client chain against trusted CAs
    TS-->>T: Accepted / rejected
    T-->>C: TLS handshake completes or fails
```

This diagram outlines both TLS 1.2 and 1.3 conceptually rather than detailing every record message.

### 12.2. Creating a Truststore with Client CAs Only

Example using an internal CA with a verified fingerprint:

```bash
keytool -importcert \
  -alias trusted-client-issuing-ca \
  -file client-ca.pem \
  -keystore client-truststore.p12 \
  -storetype PKCS12
```

`client-ca.pem` must be a CA authorized to issue client certificates for this use case. Never import every public CA into the truststore just to "make mTLS work"; overly broad trust scope can admit unauthorized third-party client certificates.

Verify:

```bash
keytool -list -v \
  -keystore client-truststore.p12 \
  -storetype PKCS12
```

Entries should be `trustedCertEntry`; that is the right state for a CA truststore. Conversely, a server keystore requires a `PrivateKeyEntry`.

### 12.3. JSSE-Style mTLS Configuration Example

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">

    <SSLHostConfig
        protocols="TLSv1.2,TLSv1.3"
        certificateVerification="required"
        truststoreFile="conf/tls/client-truststore.p12"
        truststoreType="PKCS12"
        truststorePassword="${MTLS_TRUSTSTORE_PASSWORD}">

        <Certificate
            certificateKeystoreFile="conf/tls/orders-server.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePasswordFile="conf/tls/orders-server.p12.pass"
            certificateKeyAlias="orders-server"
            type="RSA" />

    </SSLHostConfig>
</Connector>
```

This is a **template**. Tomcat requires a property source to substitute `${MTLS_TRUSTSTORE_PASSWORD}`; Tomcat does not automatically expand arbitrary environment variables by default. If a truststore password must be supplied in configuration, use an approved secret injection mechanism, strict file permissions, and secret auditing; never commit real values.

Attributes on `SSLHostConfig`: `certificateVerification` and `truststoreFile`. Attributes on `Certificate`: `certificateKeystoreFile`, `certificateKeystoreType`, `certificateKeyAlias`, and keystore password.

### 12.4. What Modes Does `certificateVerification` Have?

| Mode | Meaning |
|---|---|
| `none` | Default: no client cert required, except when requests are protected by a container `CLIENT-CERT` security constraint |
| `optional` | Requests a certificate if the client has one; does not fail merely because the client sends none |
| `required` | Client must present a certificate with an accepted chain |
| `optionalNoCA` | Special state skipping normal CA verification; OpenSSL supports it specifically, JSSE treats it as `optional` |

Never use `optionalNoCA` for production authentication just to bypass chain errors. When mTLS must genuinely authenticate clients, use `required` with a truststore specifying the exact CAs.

### 12.5. mTLS Does Not Replace Business Authorization

A client holding a valid certificate might still lack permission to:

- Read another tenant's orders.
- Call admin endpoints.
- Execute high-risk transactions.
- Act on behalf of another user.

Pair TLS identity with an appropriate application/container Authenticator or policy mapping, then enforce authorization in the API/service. `certificateVerification="required"` checks connection prerequisites, not a complete IAM system.

### 12.6. Do Not Confuse Server Truststore with Java HTTP Client Truststore

`SSLHostConfig`'s `truststoreFile` on a Connector verifies certificates **sent by clients into Tomcat**. It does not govern the truststore used by `java.net.http.HttpClient` or JDBC drivers when **Tomcat makes outbound calls**.

Outbound TLS from Java HTTP clients or JDBC drivers uses the client/JVM's own trust manager and properties, often `javax.net.ssl.trustStore`. When a custom CA is needed for outbound connections, configure the client/truststore directly rather than assuming the mTLS Connector truststore covers it.

## 13. Windows Certificate Store and HSM

### 13.1. Windows-MY on Tomcat

Tomcat 11 can use the Windows certificate store via the SunMSCAPI provider, for example:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https" secure="true"
           sslImplementationName="org.apache.tomcat.util.net.jsse.JSSEImplementation">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreType="Windows-MY-LOCALMACHINE"
            certificateKeystoreFile=""
            certificateKeystorePassword=""
            certificateKeyAlias="tomcat"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

Notes:

- No physical keystore file: `certificateKeystoreFile=""`.
- No password file: `certificateKeystorePassword=""` if the provider does not require one.
- Must specify the exact alias visible to Java.
- The Tomcat service account must have read permission on the corresponding **private key**.
- Because Windows store keys are not returned by Java in encoded form, pin the JSSE Java implementation rather than OpenSSL.
- Ability for non-elevated processes to read the local machine store depends on JDK patches; Tomcat 11 notes Java 17.0.17, 21.0.9, Java 24, or newer.

Never treat the friendly name in the Windows GUI as proof of the alias Java actually sees. When Windows auto-renews a certificate, verify the alias and ACLs on the new key.

### 13.2. PKCS11/HSM

For an HSM with a PKCS11 provider, the general architecture is:

```text
Tomcat JSSE
  └── Java KeyStore provider (PKCS11)
       └── HSM/token
            ├── Non-exportable private key
            └── Certificate identity
```

Configuration may require `certificateKeystoreType="PKCS11"`, `certificateKeystoreFile=""` or `NONE`, a provider name, PIN, and external provider setup outside Tomcat. Do not copy a generic template directly into production because PKCS11 initialization varies by token, driver, and JDK.

If private keys are non-exportable, use a TLS implementation compatible with that provider rather than exporting keys to PEM/PKCS12 in violation of HSM policy.

### 13.3. Limitations Worth Testing

- Does the provider return the proper certificate chain and alias?
- Are signing algorithms supported under TLS 1.2/1.3?
- How is the PIN/secret supplied—could an interactive prompt hang the service at startup?
- Is certificate reload supported when the provider updates a key?
- Does Tomcat require an explicit `sslImplementationName`?
- Does every Tomcat node have equivalent access to the token or Windows store?

## 14. Protecting Private Keys, Passwords, and the Filesystem

### 14.1. Certificates Are Public, Private Keys Are Secrets

Never place the following into:

- Git repositories, issue trackers, or public documentation.
- WARs, broadly readable container image layers, or `webapps` directories.
- Access logs, catalina logs, or CI stdout.
- Public directories served by Nginx/CDN.
- Unencrypted backups without ACLs.

Material can still be compromised even when a keystore is password-protected if an attacker obtains both the store file and password file from the same broadly readable location. Password files avoid embedding secrets in `server.xml`, but **do not replace** filesystem/secret-manager protections.

### 14.2. Example Permissions on Linux

```bash
# Example: TLS directory traversable only by the appropriate service group.
sudo install -d -o root -g tomcat -m 0750 \
  /srv/tomcat-orders/conf/tls

# Key material: readable only by root and the tomcat group, if needed.
sudo chown root:tomcat \
  /srv/tomcat-orders/conf/tls/orders-server.p12
sudo chmod 0640 \
  /srv/tomcat-orders/conf/tls/orders-server.p12
```

These commands assume an existing `tomcat` service user/group. Password files need **equal or stricter** permissions. Never use `chmod 777`, and never run Tomcat as `root` merely to read private keys.

In container environments, mount secret volumes read-only at container runtime rather than baking them into images via `COPY` in a Dockerfile.

### 14.3. Keep Passphrases Out of Command History

Do not do this:

```bash
# NEVER pass real passwords as literal arguments.
keytool -list -keystore server.p12 -storepass super-secret
```

Use interactive prompts or a system-managed secret source. If automation needs a password, read it from a protected file/FD/provider integration; never echo passwords into logs.

### 14.4. Decouple Certificate Lifecycle from the WAR

A Connector's TLS certificate often serves multiple Contexts on the same Host/Connector. Never bundle it inside a WAR and expect the application to swap certificates on deploy.

Manage certificates at the Tomcat infrastructure layer, reverse proxy, or secret manager. Keep WARs immutable; renew TLS material through a dedicated workflow with controlled reloads/restarts.

## 15. Safe Certificate Renewal and Replacement

### 15.1. What Steps Does Renewal Include?

A production workflow:

1. Monitor `Not After` expiration and alert ahead of policy thresholds.
2. Issue a new certificate/chain, rotating the private key per policy.
3. Verify SAN, EKU, issuer, keypair match, and trust chain.
4. Build the new PKCS12/JKS or PEM set in a staging directory.
5. Verify alias/password, readability by the target Java runtime, and file permissions.
6. Move the complete artifact into place atomically/under control.
7. Reload TLS configuration or perform a rolling restart as appropriate.
8. Verify the **live served certificate** via SNI on every node.
9. Monitor handshake failures, latency, and business endpoints.
10. Record release/certificate metadata and delete old keys per retention and incident policies.

Never overwrite a private key or keystore while Tomcat might read a partially written file. Use versioned filenames and update pointers/paths in a clean, controlled step.

### 15.2. Tomcat 11's `TLSCertificateReloadListener`

Tomcat 11 includes the listener:

```xml
<Server port="-1">
    <Listener
        className="org.apache.catalina.security.TLSCertificateReloadListener"
        checkPeriod="86400"
        daysBefore="14" />
    <!-- Service/Engine/Connector configured below -->
</Server>
```

This XML snippet only illustrates Listener placement; a complete `server.xml` requires other mandatory elements.

Mechanism:

- The Listener periodically checks the expiration of certificates Tomcat expects to use.
- When a certificate is within `daysBefore` of expiring, the Listener can reload the `SSLHostConfig` to pick up certificates **already renewed and replaced on disk by another process**.
- Defaults: `checkPeriod=86400` seconds (24 hours), `daysBefore=14` days.
- The Listener **does not call ACME/CAs to renew certificates**, and **does not re-read `server.xml`**.
- If XML attributes themselves change, restart Tomcat to pick up configuration changes per documentation.
- If the provider or alias changes, verify the Listener actually loads and serves the intended certificate.

This is not an "auto-renew any certificate anytime" mechanism. A separate renewal pipeline and post-reload verification are still required.

### 15.3. Rolling Restarts and TLS Termination at the Load Balancer

In a multi-node Tomcat cluster, renew node by node:

1. Drain the node from the load balancer.
2. Install the new certificate/keystore and set permissions.
3. Restart/reload TLS as planned.
4. Verify handshake and readiness.
5. Return the node to traffic.
6. Repeat for the next node.

If browsers only see the reverse proxy's certificate, do not test the public hostname and conclude the Tomcat backend certificate changed. Check **each TLS hop** independently.

### 15.4. Certificate Rollback

Before swapping certificates, save the prior artifact and its alias/chain/password references. When rolling back, verify:

- The old certificate is still valid and unrevoked.
- The old private key has been kept secure.
- Clients still trust that issuer/chain.
- The prior release's paths and alias are restored accurately.
- You do not accidentally restore a certificate revoked during an incident.

Do not leave old private keys sitting around indefinitely in broadly readable directories just for quick rollbacks.

## 16. Verifying HTTPS from the Client Perspective

### 16.1. Testing the Right Endpoint and SNI

```bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername orders.example.test \
  -verify_hostname orders.example.test \
  -verify_return_error \
  -showcerts < /dev/null
```

For internal CAs, add `-CAfile internal-root-ca.pem` using a verified CA.

This shows which certificate the server sent and whether validation succeeds with the client's trust setup. Note `-servername` need not match the IP in `-connect`: it simulates a client reaching that domain via a specific backend.

### 16.2. Testing with curl

```bash
# Using DNS and SNI/hostname like a real user.
curl -v https://orders.example.test/

# Targeting a specific node while still verifying hostname/SNI.
curl --resolve orders.example.test:8443:127.0.0.1 \
  -v https://orders.example.test:8443/
```

`--resolve` is useful for checking a node before adding it back to a load balancer. For private CAs, add `--cacert` with the appropriate CA file. Never use `--insecure`/`-k` to evaluate a configuration as "working" in production.

### 16.3. Testing TLS Protocol Versions

```bash
openssl s_client -tls1_2 \
  -connect 127.0.0.1:8443 \
  -servername orders.example.test < /dev/null

openssl s_client -tls1_3 \
  -connect 127.0.0.1:8443 \
  -servername orders.example.test < /dev/null
```

If a protocol is unsupported, the handshake fails. Validate real compatibility policies rather than re-enabling TLS 1.0/1.1 just to support a legacy client.

### 16.4. Verify the Served Certificate, Not Just Files on Disk

A keystore on disk might be updated while the TLS Connector still serves the old certificate because it has not reloaded/restarted or SNI matched a different `SSLHostConfig`. Always compare:

- The fingerprint of the certificate in the new keystore/file.
- The fingerprint of the leaf certificate presented on a fresh TLS connection.
- SAN/issuer/expiry and hostname.
- Which config version/node actually handled the request.

Checking `keytool -list` alone does not prove which certificate is live.

## 17. Diagnosing Common Errors

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Tomcat startup cannot find keystore | Wrong `certificateKeystoreFile`, different `CATALINA_BASE`, insufficient ACLs | Check absolute path/directory and service account |
| `Keystore was tampered with, or password incorrect` | Wrong store password, incompatible type/provider | Check keystore type and password via secret source |
| `UnrecoverableKeyException` | Wrong key password or provider cannot access key | Check private key password/alias |
| Connector has no matching certificate | Keystore contains only `trustedCertEntry` or lacks key | Verify `PrivateKeyEntry` and certificate chain |
| Server sends wrong certificate | Alias omitted, keystore holds multiple keys, default SNI | Set `certificateKeyAlias` and check SNI |
| Browser reports hostname mismatch | Missing/wrong SAN, client connects by IP instead of DNS | Reissue cert with proper SAN, verify hostname |
| Client reports untrusted chain | Missing intermediate or CA not trusted | Check chain and client-side truststore |
| Cert replaced on disk but client sees old cert | Not reloaded/restarted or another node serving | Check effective TLS config on every node |
| mTLS handshake fails without client cert | `certificateVerification=required` | Provision valid client cert or adjust policy as intended |
| mTLS client sends cert yet still fails | Wrong CA truststore, expired client cert, bad EKU/policy | Check client chain and server truststore |
| Windows store fails to initialize OpenSSL | Non-exportable private key | Pin Java JSSE implementation |
| Startup hangs at password prompt | Encrypted PEM/HSM requires PIN not supplied automatically | Configure secret/provider properly; no manual prompt on service |
| `Cannot find valid certification path` on outbound API call | **Outbound** Java client truststore lacks CA | Configure HTTP/JDBC client truststore, not just Connector |
| TLS 1.3 does not work | JDK/provider unsupported or protocol disabled | Check Java version/TLS implementation/cipher policy |
| Client cert valid yet Servlet returns 403 | TLS verification succeeded; role/user authorization failed | Check Realm/Authenticator and business permissions |
| Backend cert differs from public cert | TLS terminates at proxy or LB | Inspect the right TLS hop |

### 17.1. Enabling Handshake Logging When Needed

Tomcat 11 provides a handshake logger on NIO endpoints. In diagnostic environments, set `FINE` in your logging configuration:

```properties
org.apache.tomcat.util.net.NioEndpoint.handshake.level=FINE
```

For NIO2, use `Nio2Endpoint.handshake`. Enable only for as long as needed per logging policy, avoiding long-term capture of sensitive details.

### 17.2. JVM TLS Debugging

Java JSSE supports a system property to debug handshakes/certificate paths, such as `javax.net.debug=ssl,handshake`. Never leave it enabled indiscriminately in production, as logs can grow huge and expose configuration details or sensitive metadata.

When using the OpenSSL implementation, debugging differs from JSSE; verify your active TLS implementation before applying JVM debug flags.

### 17.3. Isolating Which Stage Failed

1. **TCP port not listening:** check Connector startup, binding, and firewall.
2. **Port open but TLS fails:** check cert/key, protocol/cipher, mTLS, and SNI.
3. **TLS succeeds but HTTP fails:** check Host/Context, Servlet mapping, authentication/authorization.
4. **Public TLS succeeds, backend TLS fails:** check proxy → Tomcat connection and proxy truststore.
5. **One node fails, others succeed:** check files/aliases/passwords/providers and uneven rollouts.

Do not rush to lower security settings or disable certificate verification just to make a test pass.

## 18. End-to-End Practice: PKCS12 for Staging Tomcat

### Step 1 — Inventory the Runtime

Identify:

- Tomcat version, Java vendor, and JDK patch level.
- Actual `CATALINA_HOME` and `CATALINA_BASE`.
- NIO/NIO2 Connector and `sslImplementationName` if set.
- Whether TLS terminates at Tomcat or a proxy.
- Hostnames/SNIs to serve and CAs trusted by clients.
- Service user/group, secret store, and file permissions.

### Step 2 — Prepare Keys/Certs

Use a staging CA, or self-signed for labs only. Starting from PEM key, leaf, and intermediates, build PKCS12:

```bash
openssl pkcs12 -export \
  -inkey server.key \
  -in server.crt \
  -certfile intermediates.pem \
  -name orders-server \
  -out orders-server.p12
```

Never commit private keys to repositories. When distributing files to multiple nodes, use secret distribution with proper ACLs and auditing.

### Step 3 — Inspect the Artifact

```bash
keytool -list -v \
  -keystore orders-server.p12 \
  -storetype PKCS12
```

Confirm `PrivateKeyEntry`, alias, SAN, EKU, chain, and expiry. Record the public certificate's SHA-256 fingerprint in release metadata; never publish the private key.

### Step 4 — Stage Files for Tomcat

Place `orders-server.p12` and the password file in `$CATALINA_BASE/conf/tls/` (or a secret mount) with least-privilege read access. Never copy them into a WAR, `webapps`, or static asset paths.

### Step 5 — Configure the Connector

Following Section 5, explicitly declare:

```text
SSLEnabled=true
scheme=https, secure=true
certificateKeystoreFile=conf/tls/orders-server.p12
certificateKeystoreType=PKCS12
certificateKeystorePasswordFile=conf/tls/orders-server.p12.pass
certificateKeyAlias=orders-server
protocols=TLSv1.2,TLSv1.3
```

Ensure only the intended TLS server identity is selected for your lab's SNI/hostname.

### Step 6 — Start and Observe

Restart Tomcat via your service manager. Inspect startup logs to confirm the Connector initializes cleanly with no store, key, or certificate chain errors.

Do not rely solely on "Server startup complete"; verify the actual TLS port and application response.

### Step 7 — Test from a Client

```bash
openssl s_client -connect 127.0.0.1:8443 \
  -servername orders.example.test \
  -verify_hostname orders.example.test \
  -showcerts < /dev/null

curl --resolve orders.example.test:8443:127.0.0.1 \
  --cacert staging-ca.pem \
  -v https://orders.example.test:8443/
```

If using an internal CA, `staging-ca.pem` must come from a trusted source. Record the served certificate fingerprint, TLS version, and any errors.

### Step 8 — Controlled Failure Testing

In staging:

- Configure a nonexistent alias: the Connector should report an error or fail to serve the intended cert.
- Switch to an incorrect password: startup/reload should fail observably.
- Test with a hostname omitted from SAN: the client must raise a hostname verification error.
- Remove an intermediate: cache-clean clients should report chain failure.
- Enable mTLS with a truststore not trusting the client CA: the handshake must be rejected.
- Renew the certificate and reload: clients must see the new fingerprint after a proper reload.

Never run destructive configuration tests directly in production.

### Step 9 — Operational Readiness

Set up certificate expiry alerts, rotation schedules, rollback plans, and runbooks. Re-test with real browsers, Java `HttpClient`, and reverse proxies—not solely OpenSSL on an admin workstation.

## 19. Design Mistakes to Avoid

| Mistake | Why Is It Dangerous? | Correct Design |
|---|---|---|
| Putting only a `.crt` file in server keystore | No private key for handshake | Create `PrivateKeyEntry` or use PEM key + cert |
| Trusting `.jks`/`.p12` extension to indicate real format | Easy type/format mismatch | Inspect with tools and declare type explicitly |
| Using `keytool` defaults without declaring type in Tomcat | JDK defaults to PKCS12 while Tomcat defaults to JKS | Always declare `certificateKeystoreType` |
| Omitting key alias when multiple keys exist | Unintended certificate served | Set `certificateKeyAlias` and test |
| Placing private key under webroot or inside WAR | Key exposure via backups, deploys, or misconfig | Keep secrets/volumes outside WAR with ACLs |
| Embedding store passwords in `server.xml`/Git | Broad secret exposure | Protected password files or secret injection |
| Using root CA instead of leaf server cert | Lacks server identity SAN/role | Use leaf with `serverAuth` and private key |
| Omitting intermediates | Cache-clean clients may fail | Build and serve complete chain |
| Putting leaf first in `certificateChainFile` | Violates Tomcat's chain file format | Chain file holds only appropriate issuing intermediates |
| Mixing PEM keys with Java keystore settings | Inconsistent configuration style | Pick one style cleanly |
| Using `curl -k` to declare TLS healthy | Skips hostname/trust verification | Use valid CA trust, `--resolve`, and SNI |
| Using Connector truststore to fix outbound TLS | Wrong certificate direction | Configure outbound Java HTTP/JDBC client |
| Enabling `optionalNoCA` to fix mTLS errors | Can accept unverified client certs | Trust the proper CA with `required` |
| Renewing files without reloading | Tomcat may keep serving old cert | Reload/rolling restart and verify fingerprint |
| Testing public domain for backend cert | Proxy is terminating TLS | Inspect each hop separately |
| Enabling legacy TLS for old clients | Weakens security posture | Upgrade clients; keep policy on TLS 1.2/1.3 |
| Assuming mTLS grants app permissions | Having a cert does not imply role/tenant access | Enforce authz in container/service |

## 20. Production Checklist

### Certificate Material

- [ ] Leaf certificate has exact DNS/IP SANs.
- [ ] Certificate is unexpired; alerts exist ahead of expiry.
- [ ] EKU permits `serverAuth` and Key Usage is appropriate.
- [ ] Private key matches the certificate's public key.
- [ ] Chain includes required intermediates; clients trust the CA.
- [ ] No duplicate root/leaf entries breaking chain order.
- [ ] Keystore file contains a valid `PrivateKeyEntry`.
- [ ] Explicit alias configured when multiple keys/certificates exist.
- [ ] PKCS12/JKS/PEM validated with the target JDK/provider.

### Tomcat Configuration

- [ ] `SSLEnabled=true`, `scheme=https`, and `secure=true` when Tomcat terminates TLS.
- [ ] `SSLHostConfig` and `Certificate` placed inside the right Connector.
- [ ] `certificateKeystoreType` explicitly set to `JKS` or `PKCS12`.
- [ ] PEM style and keystore style are not mixed for the same identity.
- [ ] `certificateKeyAlias` selects the right key.
- [ ] `certificateKeystorePasswordFile`/secrets are protected.
- [ ] SNI `hostName` and `defaultSSLHostConfigName` match intended hostnames.
- [ ] TLS 1.2/1.3 and cipher policies are verified.
- [ ] For mTLS, `certificateVerification` and truststore are properly configured.
- [ ] For Windows/HSM, provider and JSSE implementation are verified.

### Operations and Verification

- [ ] Keys/stores/secrets are absent from WARs, Git, CI logs, and webroots.
- [ ] Service account has least-privilege read access to private keys.
- [ ] Automated or controlled renewal process is in place.
- [ ] If using `ReloadListener`, a **separate** CA renewal mechanism exists.
- [ ] Replacing certificate files is not confused with applying `server.xml` changes.
- [ ] Live handshake and served certificate checked after reload.
- [ ] SNI checked for every hostname and every backend node.
- [ ] Both public proxy and backend TLS hops checked.
- [ ] No `curl -k` or disabled verification in production tests.
- [ ] Rollback plan and certificate fingerprint/metadata records exist.
- [ ] Alerts configured for handshake failures, expiry, mismatches, and client auth errors.

## 21. Key Takeaways

- JKS and PKCS12 are **keystore formats**, whereas PEM is a certificate/key encoding; all have valid Tomcat TLS configurations when using matching attributes.
- A keystore for **server identity** requires a private key and leaf/chain; a truststore for **mTLS** holds trusted CAs to verify clients.
- Modern JDKs typically default to PKCS12, yet Tomcat 11's default `certificateKeystoreType` remains JKS unless configured or overridden; declare the type explicitly.
- `certificateKeystoreFile`, `certificateKeystoreType`, `certificateKeystorePasswordFile`, and `certificateKeyAlias` are the core attributes for Java keystore style.
- `certificateFile` + `certificateKeyFile` + `certificateChainFile` form the PEM style; do not mix with keystore style for a single identity.
- Java JSSE, OpenSSL, and configuration style are distinct concepts; Tomcat 11 supports both styles across TLS Connectors subject to their constraints.
- Private keys are **secrets**; a public certificate chain never substitutes for a private key.
- A valid certificate must have proper SAN/EKU/validity and be trusted by clients via its chain—not merely have the right file extension.
- With multiple certificates, specify exact aliases, SNI hostnames, and verify the live served certificate.
- mTLS requires a client-CA truststore and separate authorization; never use `optionalNoCA` to bypass verification.
- Windows Certificate Store/PKCS11/HSM setups require checking providers, key read permissions, and TLS implementations.
- Certificate renewal does not reload `server.xml`: perform an appropriate reload or rolling restart and verify the fingerprint over TLS.
- Always test at the exact TLS termination point, with the right hostname, node, and JDK/provider.

## Official References

Aligned with Apache Tomcat **11.0.29 (2026-11-09)** and Oracle JDK documentation as of **2026-11-28**. When operating Tomcat 9/10, different JDK branches, or newer Tomcat patches, verify against the Reference for your exact version.

- [Apache Tomcat 11 — SSL/TLS Configuration How-To](https://tomcat.apache.org/tomcat-11.0-doc/ssl-howto.html)
- [Apache Tomcat 11 — HTTP Connector: SSLHostConfig and Certificate](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Lifecycle Listener: TLSCertificateReloadListener](https://tomcat.apache.org/tomcat-11.0-doc/config/listeners.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — Proxy Support How-To](https://tomcat.apache.org/tomcat-11.0-doc/proxy-howto.html)
- [Oracle JDK 21 — keytool Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/keytool.html)
- [Oracle JDK 21 — KeyStore API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/KeyStore.html)
- [OpenSSL — pkcs12](https://docs.openssl.org/3.0/man1/openssl-pkcs12/)
- [OpenSSL — s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/)
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html)
