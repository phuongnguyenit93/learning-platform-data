# Verifying TLS Trust Chains with a Managed Truststore

## 1. Why Verify the Trust Chain Rather Than Just "Having a Truststore File"?

A Java service calling HTTPS cannot simply see **an X.509 certificate** and blindly trust the server. The TLS validator must confirm that the server certificate matches a **certification path** leading to a **trust anchor** permitted by the application, then verify **endpoint identity** and related security constraints.

Typical diagram:

~~~text
                 CLIENT TRUSTSTORE
                 +------------------------+
                 | Lab Root CA certificate |
                 | public / trusted anchor |
                 +-----------+------------+
                             |
                      signs Intermediate CA
                             |
                             v
                 +------------------------+
                 | Intermediate CA cert   |
                 | CA=true; keyCertSign   |
                 +-----------+------------+
                             |
                      signs Server cert
                             |
                             v
                 +------------------------+
                 | Server leaf cert       |
                 | SAN=127.0.0.1          |
                 | EKU=serverAuth         |
                 +-----------+------------+
                             |
                  Corresponding private key
                             |
                             v
                         TLS SERVER

     TLS CLIENT:
       1. Receives leaf and relevant intermediates
       2. Verifies digital signature path to a trusted root
       3. Checks validity period, constraints, and algorithms
       4. Checks SAN/hostname for the target endpoint
       5. Exchanges application data only after a valid handshake
~~~

A **managed truststore** is more than just an arbitrary `.p12` file. It requires **a trusted root CA provenance, usage scope, fingerprint verification, update permissions, versioning, a rotation process, controlled deployment, and verification from the actual runtime**.

Lesson context: **"Comprehensive Hands-on Project"**, Java 10. Direct topic: **"Verifying TLS trust chains with a managed truststore"**.

Related Java 10 milestone: **JEP 319 — Root Certificates** populated OpenJDK's `cacerts` with a set of public root CAs. In modern JDKs, root CA programs, `cacerts`, and algorithm constraints continue to evolve. This lesson focuses on **JSSE, PKIX, PKCS12, and trust-anchor governance still applicable today**, and never suggests re-enabling deprecated TLS protocols or weak algorithms.

### Learning Objectives

- Distinguish root CA, intermediate CA, server leaf certificate, private key, certificate chain, and trust anchor.
- Understand how **PKIX certificate path validation** differs from **HTTPS hostname verification**.
- Understand why a missing intermediate certificate can cause failures even when the root CA is already in the truststore.
- Know that a truststore holds **public trusted certificates** and never needs a root CA private key to verify a server.
- Create a custom **PKCS12** truststore that trusts only approved CAs.
- See how `KeyStore`, `TrustManagerFactory`, `KeyManagerFactory`, `SSLContext`, `SSLParameters`, and `SSLSocket` work together.
- Know that JSSE by default looks up `jssecacerts` then `cacerts` when no explicit truststore path is configured.
- Understand why setting a custom `javax.net.ssl.trustStore` **does not automatically merge** the JDK's default CAs.
- Execute **four real tests**: valid chain, wrong-CA truststore, hostname mismatch, and server missing intermediate.
- Read `keytool -list -v`, `keytool -printcert`, SHA-256 fingerprints, and JSSE debug logs purposefully.
- Manage a truststore with **version, owner, checksum, secret mounts, change review, CA rotation, restart/reload, and rollback**.
- Distinguish CA trust, direct leaf trust/pinning, and authorization; avoid "trust-all" shortcuts.
- Run a **Java 17+** program compiled with `--release 17`, matching stdout verified on OpenJDK 21.
- Diagnose causes of `PKIX path building failed`, hostname mismatches, algorithm constraints, expiry, and revocation.
- Recognize the lab's limits: this is a locally built PKI, not a public CA or production issuance policy.

## 2. PKI Concepts Before Running the Lab

### 2.1. Root CA: Where Trust Begins

A **Root Certificate Authority (root CA)** is a CA chosen by the application or operator as a **trust anchor**. A root certificate may be self-signed, yet **being self-signed never automatically implies trustworthiness**.

A truststore may hold:

~~~text
Alias: lab-root
Entry type: trustedCertEntry
Subject: CN=Lab Root,O=Example
Public key: RSA ...
~~~

The client needs the root CA's **public certificate**. The client **neither needs nor should receive** the root CA private key. Signatures on the server certificate and intermediate certificate are verified using public keys along the chain and the trust anchor.

In Java, `java.security.cert.TrustAnchor` models a trusted CA, specified via an X.509 certificate or CA name/public key. The decision to trust is a **policy choice**, not a consequence of a certificate being self-signed.

### 2.2. Intermediate CA: A Constrained Bridge

The root CA does not usually sign every server certificate directly. An intermediate CA can be signed by the root and in turn sign leaf certificates.

Typically an intermediate requires:

- `BasicConstraints` indicating `CA=true`.
- `KeyUsage` permitting `keyCertSign`.
- Constraints such as **path length constraint**, name constraints, or certificate policies per PKI rules.
- Valid signature from the issuing CA above it.
- Permitted validity window and cryptographic algorithms per runtime policy.

This lab signs the intermediate with `BC:c=ca:true,pathlen:0`, meaning the intermediate **cannot issue further subordinate CAs** under the path length constraint; it can still sign leaf certificates.

**Missing intermediate** is a common deployment error: the client has the root CA in its truststore, yet the server sends only the leaf certificate, leaving the path builder unable to bridge from leaf to root.

### 2.3. Leaf Certificate: Server Identity

The server's leaf certificate carries:

- The public key matching the private key held by the server.
- Subject/Issuer, signature, and validity dates.
- **Subject Alternative Name (SAN)** listing the DNS names or IP addresses issued to the server.
- `ExtendedKeyUsage=serverAuth` when required by PKI/TLS server validation.
- `KeyUsage` appropriate for the key type and TLS protocol.
- Other certificate policies/constraints per the system.

Do not rely on `CN=localhost` as a substitute for SAN in modern TLS design. Because the client connects to `127.0.0.1`, this lab issues a leaf certificate containing `IP:127.0.0.1` in its SAN.

The **private key** is not inside the certificate and is never transmitted during the handshake. The server uses it to prove possession of the corresponding identity according to the TLS protocol.

### 2.4. Certificate Chain ≠ Truststore

| Component | Where It Lives in the Example | Meaning |
| --- | --- | --- |
| `server-identity.p12` | Server side | Server private key + certificate chain. |
| Server leaf | Server side and may be sent in the handshake | Server identity being verified. |
| Intermediate CA certificate | Sent by server with leaf, or obtained by client from trusted/available source | Bridges signatures from leaf up to root. |
| Root CA certificate | `managed-trust.p12` on client | Managed trust anchor; public certificate. |
| `wrong-trust.p12` | Client negative test | Intentionally trusts a different root CA; must reject the lab server. |

A server's `KeyStore.PrivateKeyEntry` **may contain a chain of leaf, intermediate, and root**. However, the **certification path** validated by `CertPathValidator` typically **does not include the trust anchor itself as an element validated inside the path**. The root is the preconfigured point of trust.

Sending a root CA from the server in the handshake **does not make that root trusted** if the client is not already configured to trust it.

## 3. At Least Four Distinct Verification Layers Exist

An HTTPS client should distinguish:

| Layer | Question | Example Failure |
| --- | --- | --- |
| **Path building / PKIX trust** | Does the certificate chain back to an allowed trust anchor? | Root CA absent from the managed truststore. |
| **Certificate / path constraints** | Do signatures, validity, CA constraints, KU/EKU, algorithms, and policies pass? | Intermediate lacks `CA=true`; cert expired; invalid signature. |
| **Endpoint identity** | Does the server's SAN match the hostname/IP the client intended to reach? | Connecting to `api.example` when the cert only has SAN for `other.example`. |
| **Application authorization** | Is the authenticated endpoint allowed to invoke this resource/method? | TLS succeeds, yet the account/API principal lacks business permission. |

**TLS trust does not replace authorization.** A valid certificate for `service.example` does not itself authorize that service to call a specific internal API. Furthermore, **HTTPS hostname verification is distinct from PKIX path validation**: a valid path to a CA will still be rejected if the SAN does not match the endpoint.

### 3.1. Path Building and Path Validation

- **Path building:** discovering a candidate chain from the leaf through issuing CAs to a trust anchor.
- **Path validation:** checking signatures, validity dates, constraints, policies, and certification path rules.
- **TLS peer validation:** JSSE applies TLS-specific checks such as KU/EKU, disabled algorithms, and endpoint identification during the handshake.

Java provides `java.security.cert.CertPathBuilder`, `CertPathValidator`, `PKIXBuilderParameters`, and `TrustAnchor`. In typical TLS code, applications let **JSSE's `X509ExtendedTrustManager`** handle validation during the handshake instead of writing a custom path builder.

### 3.2. Even a Correct Truststore May Not Be Enough

Suppose the managed truststore holds the exact right root CA, yet the server:

- Sends only the leaf without the intermediate.
- Sends an intermediate with a mismatched issuer or missing constraints.
- Uses an expired certificate.
- Has a wrong or missing SAN.
- Uses an algorithm disabled by JDK security policy.
- Has a revoked status under organizational policy.

Any of those conditions can break the handshake. **Never "fix" this by importing random certificates or disabling hostname validation.**

### 3.3. Revocation Checking Must Not Be Assumed Automatic

According to the **SunJSSE Java SE 25 Reference Guide**, when `TrustManagerFactory` uses PKIX and is initialized via `init(KeyStore)`, that default setup **does not enable revocation checking**.

Therefore, **do not claim** that merely putting a root CA in a truststore makes the client check CRL/OCSP and reject all revoked certificates. When policy requires revocation checking, explicitly configure and test PKIX/OCSP/CRL behavior, including how to behave when revocation responders are unreachable.

Never use a `trust-all TrustManager` or bypass chain validation to work around revocation, SAN, or missing-CA errors.

## 4. How Is a Managed Truststore Different from an Arbitrary File?

A **managed truststore** should have these operational properties:

1. **Clear owner:** PKI/security team or authorized custodian governing CA trust.
2. **Trusted CA provenance:** root certificate obtained from an approved source, with SHA-256 fingerprint verified over an **independent channel**.
3. **Minimal scope:** trust only the CAs required for the intended endpoints/workloads.
4. **Explicit format:** e.g., PKCS12 with a known type/provider.
5. **Integrity protection:** versioned artifacts, checksum/signature, read-only mounts, and change control.
6. **Appropriate confidentiality:** public CA certificates are not private keys, yet attackers must never be able to alter the truststore.
7. **Secret/password handling:** protect keystore passwords per policy; never hard-code in Git, logs, or production process arguments.
8. **Secure deployment:** container paths, file permissions, ownership, and SELinux/AppArmor where applicable.
9. **Rotation:** an approved overlap period supporting both old and new CAs, testing, and retirement of the old anchor.
10. **Validation:** verify manifests/metadata, alias counts, fingerprints, expiry, and live TLS connections.
11. **Audit/rollback:** change logs, artifact versioning, and fast recovery from misdistribution.
12. **Monitoring:** TLS validation failures, certificate expirations, root CA updates, and JDK vendor updates.

**"Managed" does not mean "trust ever more CAs".** Good governance means a controlled set of anchors, appropriate trust scope, and negative tests proving **untrusted servers are still rejected**.

### 4.1. Avoid Modifying the JDK's `cacerts` Per Application

The JDK includes a default `cacerts` store, yet importing an internal CA directly into `$JAVA_HOME/lib/security/cacerts` can:

- Affect multiple applications sharing the same JDK image.
- Complicate audits and build comparisons.
- Be overwritten or changed during JDK/container image upgrades.
- Mix public root CA policy with internal CAs.
- Leave dev/CI/prod with divergent CA sets.

**Recommendation:** Use a dedicated application managed truststore or explicit trust configuration via your framework/`SSLContext`. If your organization manages `cacerts` centrally, version and control it at the image/runtime build level rather than patching post-deploy manually.

### 4.2. An Explicit Truststore Can Replace Default Roots

In SunJSSE, setting:

~~~text
-Djavax.net.ssl.trustStore=/run/secrets/app-trust.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

directs the default trust manager to use the specified truststore. It does **not automatically merge** with the default root CAs in `cacerts`.

If an application calls both public websites and internal services, a truststore holding only internal CAs can cause public calls to fail with `PKIX path building failed`. Design a **deliberate** trust policy rather than blindly importing every CA from everywhere.

### 4.3. A Bad Truststore Path Is Not a Reliable Fallback

The Oracle JSSE Guide notes that if `javax.net.ssl.trustStore` **is set** to a path whose file **does not exist**, SunJSSE may initialize the default trust manager with an **empty keystore** rather than falling back to `cacerts`.

In Kubernetes, this commonly happens due to:

- Unmounted Secret/volume.
- Container path mismatch against host path.
- Filename typo or Linux case sensitivity.
- Wrong ownership or permissions.
- Startup race before the truststore is provisioned.

Therefore, **validate path and file type before creating `SSLContext`** rather than waiting for handshake errors and importing extra certs.

### 4.4. SunJSSE Default Lookup Behavior

When `javax.net.ssl.trustStore` is **unset**, SunJSSE searches in order:

1. `<java-home>/lib/security/jssecacerts` if it exists.
2. Otherwise, `<java-home>/lib/security/cacerts`.
3. Without suitable trust material, the app will not invent trust for arbitrary root CAs.

This describes the **SunJSSE reference implementation**, not a guarantee that every JSSE provider shares identical paths or behavior. Verify your actual JDK vendor, security provider, and framework.

### 4.5. A Truststore Need Not Hold Only Roots

A `KeyStore.TrustedCertificateEntry` can represent any certificate an organization chooses to trust, including intermediate CAs or direct leaf trust in specific models. However, trusting an intermediate CA directly alters trust scope, while leaf/public-key pinning requires a dedicated rotation strategy.

In this lab, the cleanest and most verifiable design is a **truststore containing only the public root CA certificate**. Never put a root private key in a truststore.

## 5. Relevant Java APIs

| API | Role | Used in Lab? |
| --- | --- | --- |
| `KeyStore.getInstance("PKCS12")` | Loads certificates/keys from a PKCS12 file. | Yes. |
| `KeyStore.PrivateKeyEntry` | Entry containing a private key and certificate chain. | Checks server identity. |
| `KeyStore.TrustedCertificateEntry` | Entry containing a trusted public certificate. | Checks client truststore. |
| `KeyManagerFactory` | Creates key managers supplying local identity for the TLS server. | Yes. |
| `TrustManagerFactory` | Creates trust managers from the managed truststore. | Yes. |
| `SSLContext` | Creates TLS socket factories with configured managers. | Yes. |
| `SSLServerSocket` | TLS server listening on loopback. | Yes. |
| `SSLSocket` | TLS client connecting and performing the handshake. | Yes. |
| `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` | Enables HTTPS hostname/IP verification during the TLS handshake. | Yes. |
| `X509ExtendedTrustManager` | JSSE implementation performing peer validation in socket/engine contexts. | Used indirectly. |
| `CertPathValidator` / `PKIXParameters` | Lower-level APIs for certification path validation. | Not called directly in lab. |
| `TrustAnchor` | Models a trusted CA for PKIX path validation. | Core concept. |

### 5.1. Distinguishing the Two Manager Factories

~~~java
KeyManagerFactory kmf = KeyManagerFactory.getInstance(
        KeyManagerFactory.getDefaultAlgorithm());
kmf.init(serverIdentityStore, privateKeyPassword);

TrustManagerFactory tmf = TrustManagerFactory.getInstance(
        TrustManagerFactory.getDefaultAlgorithm());
tmf.init(managedTruststore);
~~~

**This is a configuration snippet**; `serverIdentityStore`, `privateKeyPassword`, and `managedTruststore` must be loaded by the application. The full program later performs those steps.

- **Server `KeyManager`:** picks the private key and certificate chain to present server identity.
- **Client `TrustManager`:** verifies the server certificate against trust anchors.
- **Never distribute the root CA private key to clients.**
- For standard one-way server-authenticated TLS, a client can call `SSLContext.init(null, trustManagers, null)`: no local key managers supplied, while still verifying the server.

### 5.2. Hostname Checking Must Be Explicitly Enabled on Raw Sockets

With manually constructed `SSLSocket` instances, JSSE does not automatically infer every application hostname-checking requirement. Enable it explicitly:

~~~java
SSLParameters parameters = client.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
client.setSSLParameters(parameters);
client.startHandshake();
~~~

`client` here is an `SSLSocket` created with the matching **expected hostname**. Never write a custom `TrustManager` accepting all certificates or skip hostname checks just because the lab server uses a self-generated cert.

`HttpsURLConnection` and modern HTTP clients configure hostname verification via their own APIs. When using frameworks, verify the exact `SSLContext`/`TrustManager` initialization path and name-verification policy rather than relying solely on system properties.

### 5.3. Truststores Are Read When Managers/Contexts Are Initialized

When Java code calls:

~~~java
TrustManagerFactory tmf = TrustManagerFactory.getInstance(
        TrustManagerFactory.getDefaultAlgorithm());
tmf.init(truststore);
SSLContext context = SSLContext.getInstance("TLS");
context.init(null, tmf.getTrustManagers(), null);
~~~

`context` is initialized with that snapshot of managers. **Overwriting the truststore file on disk does not guarantee** that existing contexts or pooled connections will pick up the updated file.

During CA rotation, verify whether your framework/JDK provides **reload hooks** or requires creating a new context or restarting processes; test with fresh full handshakes so reused TLS sessions do not mask failures.

## 6. Lab Design: Trust Only the Managed Root CA

All artifacts are generated **locally** with `keytool`, requiring zero external network access, running TLS strictly over `127.0.0.1`.

~~~text
tls-trust-lab/
    root-private.p12          -> Root CA private key (LAB ONLY)
    root.cer                  -> PUBLIC root certificate
    intermediate-private.p12  -> Intermediate CA private key (LAB ONLY)
    intermediate.csr
    intermediate.cer          -> PUBLIC cert signed by root
    server-identity.p12       -> server private key + chain
    server.csr
    server.cer                -> PUBLIC leaf signed by intermediate
    managed-trust.p12         -> PUBLIC trusted Root CA only
    wrong-root-private.p12    -> another CA private key (LAB ONLY)
    wrong-root.cer            -> PUBLIC wrong root
    wrong-trust.p12           -> PUBLIC wrong root only
    ManagedTrustChainLab.java -> JSSE handshake test harness
~~~

**Certificate topology:**

~~~text
Lab Root CA (CA=true)
   |
   +-- Lab Intermediate CA (CA=true, pathLen=0)
         |
         +-- Server leaf
               SAN=dns:localhost,ip:127.0.0.1
               EKU=serverAuth

ManagedTruststore:
  lab-root -> Lab Root CA public certificate

WrongTruststore:
  wrong-root -> unrelated root public certificate
~~~

**The password `LabOnlyChange123` is strictly lab data.** Never use it in production. In shells, arguments passed to `keytool -storepass` can be visible in process listings, shell history, or CI logs. Production environments must use secret management and protected password inputs per policy.

### 6.1. Prerequisites

- **JDK 17+** with `javac`, `java`, and `keytool`.
- Permission to create a fresh test directory.
- Loopback TCP ports permitted.
- Modern JSSE/PKIX runtime supporting PKCS12, RSA 3072, and TLS.
- No interfering system properties overriding AIA, revocation, or trust in the lab environment.
- The code executes three **negative TLS tests**, so rejected handshakes are **expected passes** — never "fix" them by using trust-all.

**Verified:** the full CA generation chain and Java handshakes ran on **OpenJDK 21.0.12.1 Linux** with `javac --release 17`; JDK 10 is not required to run modern APIs. The core PKI and truststore principles still tie back to Java 10 and JEP 319.

## 7. Creating the Root CA and Intermediate CA

The commands below use **Bash** on Linux/macOS. Create a **new empty directory** and work inside it:

~~~bash
mkdir tls-trust-lab
cd tls-trust-lab
export LAB_STORE_PASSWORD='LabOnlyChange123'
~~~

Do not create the directory over existing real data, and do not overwrite an existing application PKCS12 keystore. In production, never place CA private keys inside server images. This setup merely demonstrates certificate hierarchy in an isolated lab.

### 7.1. Creating the Root CA Keypair and Root Certificate

~~~bash
keytool -genkeypair \
  -alias lab-root \
  -keyalg RSA -keysize 3072 -sigalg SHA256withRSA \
  -dname "CN=Lab Root,O=Example" \
  -ext "BC:c=ca:true" \
  -ext "KU:c=keyCertSign,cRLSign" \
  -validity 365 \
  -keystore root-private.p12 -storetype PKCS12 \
  -storepass "$LAB_STORE_PASSWORD" \
  -keypass "$LAB_STORE_PASSWORD" \
  -noprompt
~~~

Purpose: create a **root private key** solely for signing lab certificates. `BC:c=ca:true` marks the root as a CA; `KU` grants certificate and CRL signing authority.

Export the **public certificate**:

~~~bash
keytool -exportcert \
  -alias lab-root \
  -keystore root-private.p12 \
  -storepass "$LAB_STORE_PASSWORD" \
  -rfc -file root.cer

keytool -printcert -file root.cer
~~~

`root.cer` **contains no root private key**. It can be distributed to clients after **verifying its fingerprint and provenance**. In this lab we generated it ourselves so provenance is known; in real systems, never grab a cert from a failing TLS connection and trust it without out-of-band verification.

### 7.2. Creating the Intermediate CA Keypair and CSR

~~~bash
keytool -genkeypair \
  -alias lab-intermediate \
  -keyalg RSA -keysize 3072 -sigalg SHA256withRSA \
  -dname "CN=Lab Intermediate,O=Example" \
  -ext "BC:c=ca:true" \
  -validity 300 \
  -keystore intermediate-private.p12 -storetype PKCS12 \
  -storepass "$LAB_STORE_PASSWORD" \
  -keypass "$LAB_STORE_PASSWORD" \
  -noprompt

keytool -certreq \
  -alias lab-intermediate \
  -keystore intermediate-private.p12 \
  -storepass "$LAB_STORE_PASSWORD" \
  -file intermediate.csr
~~~

`-genkeypair` initially attaches a temporary self-signed certificate to the keypair. Once the root CA signs the CSR and you import the certificate reply, the private key remains the intermediate's while the certificate chain reflects the true issuer.

### 7.3. Root CA Signs the Intermediate Certificate

~~~bash
keytool -gencert \
  -alias lab-root \
  -keystore root-private.p12 \
  -storepass "$LAB_STORE_PASSWORD" \
  -infile intermediate.csr -outfile intermediate.cer \
  -rfc -validity 270 \
  -ext "BC:c=ca:true,pathlen:0" \
  -ext "KU:c=keyCertSign,cRLSign"
~~~

Here:

- Issuer is **Lab Root**.
- Subject/public key belong to **Lab Intermediate** from the CSR.
- `CA=true` allows the intermediate to issue certificates.
- `pathlen:0` bounds the number of **non-self-issued subordinate CAs** permitted beneath this intermediate in a path, without blocking leaf certificates.
- `keyCertSign` matches the CA role.

This is a **self-created educational CA**, not a guide to running a production root CA. Production requires PKI policies, HSM or commensurate CA key protection, audit logging, approvals, and revocation infrastructure.

### 7.4. Importing Root and Intermediate Certificate Reply

~~~bash
keytool -importcert \
  -alias lab-root \
  -file root.cer \
  -keystore intermediate-private.p12 \
  -storepass "$LAB_STORE_PASSWORD" \
  -noprompt

keytool -importcert \
  -alias lab-intermediate \
  -file intermediate.cer \
  -keystore intermediate-private.p12 \
  -storepass "$LAB_STORE_PASSWORD" \
  -noprompt
~~~

Order matters here: when importing the certificate reply for alias `lab-intermediate`, `keytool` needs to build the chain from the intermediate to the root. Importing the public root certificate first makes that possible.

**Do not confuse** importing the public root **certificate** into the intermediate keystore with copying the root **private key**. Only the public root certificate is imported.

## 8. Creating the Server Identity with a Three-Certificate Chain

### 8.1. Creating the Server Keypair and CSR

~~~bash
keytool -genkeypair \
  -alias server \
  -keyalg RSA -keysize 3072 -sigalg SHA256withRSA \
  -dname "CN=localhost,O=Example" \
  -ext "SAN=dns:localhost,ip:127.0.0.1" \
  -validity 240 \
  -keystore server-identity.p12 -storetype PKCS12 \
  -storepass "$LAB_STORE_PASSWORD" \
  -keypass "$LAB_STORE_PASSWORD" \
  -noprompt

keytool -certreq \
  -alias server \
  -keystore server-identity.p12 \
  -storepass "$LAB_STORE_PASSWORD" \
  -file server.csr
~~~

Browsers and TLS clients **must not** trust the temporary self-signed leaf created at this step. The goal is to install the certificate reply signed by the intermediate into alias `server`.

### 8.2. Intermediate Signs the Server Leaf

~~~bash
keytool -gencert \
  -alias lab-intermediate \
  -keystore intermediate-private.p12 \
  -storepass "$LAB_STORE_PASSWORD" \
  -infile server.csr -outfile server.cer \
  -rfc -validity 120 \
  -ext "SAN=dns:localhost,ip:127.0.0.1" \
  -ext "KU:c=digitalSignature,keyEncipherment" \
  -ext "EKU=serverAuth"
~~~

The new server certificate is issued by **Lab Intermediate**, not directly by the root. Its SAN includes both DNS `localhost` and IP `127.0.0.1`.

**Note:** This is a demo issuance profile for RSA/TLS. In production, algorithms, KU/EKU, key sizes, policy constraints, and lifetimes must follow active CA policy and JDK security rules — do not copy a lab command verbatim as a production issuance template.

### 8.3. Importing Public CA Certs and the Server Reply

~~~bash
keytool -importcert \
  -alias lab-root \
  -file root.cer \
  -keystore server-identity.p12 \
  -storepass "$LAB_STORE_PASSWORD" \
  -noprompt

keytool -importcert \
  -alias lab-intermediate \
  -file intermediate.cer \
  -keystore server-identity.p12 \
  -storepass "$LAB_STORE_PASSWORD" \
  -noprompt

keytool -importcert \
  -alias server \
  -file server.cer \
  -keystore server-identity.p12 \
  -storepass "$LAB_STORE_PASSWORD" \
  -noprompt
~~~

To inspect:

~~~bash
keytool -list -v \
  -alias server \
  -keystore server-identity.p12 \
  -storetype PKCS12 \
  -storepass "$LAB_STORE_PASSWORD"
~~~

Two key verified lines:

~~~text
Entry type: PrivateKeyEntry
Certificate chain length: 3
~~~

The internal chain of the server identity entry is **leaf → intermediate → root**. In production TLS, transmitting the root CA during the handshake is usually unnecessary because the client already holds the trust anchor in its truststore. Do not confuse the **chain length inside a private key entry** with the number of certificates every server must transmit over the wire.

## 9. Creating the Managed Truststore and a Wrong Truststore for Negative Testing

### 9.1. Import **Only the Public Root** into the Managed Truststore

~~~bash
keytool -importcert \
  -alias lab-root \
  -file root.cer \
  -keystore managed-trust.p12 \
  -storetype PKCS12 \
  -storepass "$LAB_STORE_PASSWORD" \
  -noprompt
~~~

Inspect the entry:

~~~bash
keytool -list -v \
  -alias lab-root \
  -keystore managed-trust.p12 \
  -storetype PKCS12 \
  -storepass "$LAB_STORE_PASSWORD"
~~~

Expected entry type:

~~~text
Entry type: trustedCertEntry
~~~

In Java, `isKeyEntry("lab-root")` must return `false`. This truststore holds no root private key.

**Security:** `-noprompt` is acceptable here solely because **this lab generated the root cert itself** and its provenance is known. When receiving an external root CA, always verify its SHA-256 fingerprint through a trusted administrative channel **before** importing; never pass `-noprompt` to accept an unverified certificate automatically.

### 9.2. Creating a Separate, Unrelated CA

To verify negative behavior, generate a "Wrong Lab Root" with its own keypair and certificate:

~~~bash
keytool -genkeypair \
  -alias wrong-root \
  -keyalg RSA -keysize 3072 -sigalg SHA256withRSA \
  -dname "CN=Wrong Lab Root,O=Example" \
  -ext "BC:c=ca:true" \
  -validity 365 \
  -keystore wrong-root-private.p12 -storetype PKCS12 \
  -storepass "$LAB_STORE_PASSWORD" \
  -noprompt

keytool -exportcert \
  -alias wrong-root \
  -keystore wrong-root-private.p12 \
  -storepass "$LAB_STORE_PASSWORD" \
  -rfc -file wrong-root.cer

keytool -importcert \
  -alias wrong-root \
  -file wrong-root.cer \
  -keystore wrong-trust.p12 \
  -storetype PKCS12 \
  -storepass "$LAB_STORE_PASSWORD" \
  -noprompt
~~~

`wrong-trust.p12` holds a completely unrelated root CA. It serves deliberately as a **negative fixture**. If a client using this truststore accepts the server signed by Lab Root, the test suite must **FAIL** because trust validation is overly permissive or bypassed.

### 9.3. Labs Check Certificates Without Sending Private CA Keys Over TLS

At the end of this step:

| Store/File | Contents | Used By |
| --- | --- | --- |
| `root-private.p12` | **Root CA private key**, certificate. | Lab issuance workflow only. |
| `intermediate-private.p12` | **Intermediate CA private key**, chain. | Lab leaf signing workflow only. |
| `server-identity.p12` | **Server private key**, leaf + CA chain. | TLS server in the Java program. |
| `managed-trust.p12` | **Public Lab Root cert**, `trustedCertEntry`. | TLS client verifying the server. |
| `wrong-trust.p12` | **Public Wrong Root cert**, `trustedCertEntry`. | TLS client negative test. |

Never ship `*-private.p12` or `server-identity.p12` to client machines just for server verification. Client trust requires **public root certificates**, not signing private keys.

## 10. Java 17+ Program Testing Four TLS Scenarios

This lab uses one Java process launching a server on TCP loopback and four sequential client connections.

| Scenario | Client Truststore | Server Chain | Expected Hostname | Expected Outcome |
| --- | --- | --- | --- | --- |
| **Positive** | Correct managed root | Leaf + intermediate + root | `127.0.0.1` | **ACCEPTED** |
| **Negative 1 — wrongRoot** | Different root CA | Valid chain | `127.0.0.1` | **REJECTED** |
| **Negative 2 — wrongHostname** | Correct root CA | Valid chain | `wrong.example.invalid` | **REJECTED** |
| **Negative 3 — missingIntermediate** | Correct root CA | Leaf only | `127.0.0.1` | **REJECTED** |

Technical note on the negative hostname test: the code opens a TCP transport socket to **`127.0.0.1`** and wraps it in an `SSLSocket` whose expected logical peer host is `wrong.example.invalid`. It performs **no DNS lookup** for the fake hostname and opens **no outbound Internet connection**; it tests purely that SAN validation rejects a mismatched name.

The missing-intermediate test constructs an **in-memory** `KeyStore` holding the server private key plus **the leaf certificate only** without modifying the identity keystore on disk. In this isolated JSSE setup, the client trusts only the root and receives no intermediate from outside sources, so it must reject the incomplete path.

Create **`ManagedTrustChainLab.java`**:

~~~java
import java.io.InputStream;
import java.net.InetAddress;
import java.net.Socket;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.PrivateKey;
import java.security.cert.Certificate;
import java.security.cert.X509Certificate;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLException;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLServerSocket;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.TrustManagerFactory;

public class ManagedTrustChainLab {

    private static KeyStore load(String file, char[] password)
            throws Exception {
        KeyStore result = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(Path.of(file))) {
            result.load(in, password);
        }
        return result;
    }

    private static SSLContext serverContext(KeyStore store,
                                            char[] password)
            throws Exception {
        KeyManagerFactory factory = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        factory.init(store, password);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(factory.getKeyManagers(), null, null);
        return context;
    }

    private static SSLContext clientContext(KeyStore trusted)
            throws Exception {
        TrustManagerFactory factory = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        factory.init(trusted);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, factory.getTrustManagers(), null);
        return context;
    }

    private static boolean attempt(SSLContext serverCtx,
                                   SSLContext clientCtx,
                                   String endpointName)
            throws Exception {
        InetAddress loopback =
                InetAddress.getByName("127.0.0.1");

        try (SSLServerSocket listener =
                     (SSLServerSocket) serverCtx
                             .getServerSocketFactory()
                             .createServerSocket(0, 1, loopback)) {
            ExecutorService executor =
                    Executors.newSingleThreadExecutor();

            try {
                Future<Boolean> serverDone =
                        executor.submit(() -> {
                    try (SSLSocket peer =
                                 (SSLSocket) listener.accept()) {
                        peer.setSoTimeout(5000);
                        peer.startHandshake();
                        peer.getOutputStream().write(42);
                        peer.getOutputStream().flush();
                        return true;
                    } catch (java.io.IOException
                             expectedWhenRejected) {
                        return false;
                    }
                });

                boolean accepted;

                try (Socket transport =
                             new Socket(
                                     loopback,
                                     listener.getLocalPort());
                     SSLSocket client =
                             (SSLSocket) clientCtx
                                     .getSocketFactory()
                                     .createSocket(
                                             transport,
                                             endpointName,
                                             listener.getLocalPort(),
                                             true)) {

                    client.setSoTimeout(5000);

                    SSLParameters parameters =
                            client.getSSLParameters();
                    parameters.setEndpointIdentificationAlgorithm(
                            "HTTPS");
                    client.setSSLParameters(parameters);

                    client.startHandshake();

                    if (client.getInputStream().read() != 42) {
                        throw new AssertionError(
                                "Unexpected application byte");
                    }
                    if (client.getSession()
                            .getPeerCertificates().length < 1) {
                        throw new AssertionError(
                                "Peer certificate missing");
                    }
                    accepted = true;

                } catch (SSLException
                         rejectedByTlsValidation) {
                    accepted = false;
                }

                boolean serverAccepted =
                        serverDone.get(10, TimeUnit.SECONDS);

                if (accepted && !serverAccepted) {
                    throw new AssertionError(
                            "Server did not complete handshake");
                }
                return accepted;
            } finally {
                executor.shutdownNow();
            }
        }
    }

    private static void verify(
            String label, boolean actual, boolean expected) {
        if (actual != expected) {
            throw new AssertionError(
                    label + " unexpected=" + actual);
        }
        System.out.println(label + "=" +
                (actual ? "ACCEPTED" : "REJECTED"));
    }

    public static void main(String[] args)
            throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                    "Usage: identity.p12 trusted-root.p12 wrong-root.p12");
        }

        String secret =
                System.getenv("LAB_STORE_PASSWORD");

        if (secret == null || secret.isEmpty()) {
            throw new IllegalStateException(
                    "LAB_STORE_PASSWORD is required");
        }

        char[] password = secret.toCharArray();

        KeyStore identity =
                load(args[0], password);
        KeyStore trust =
                load(args[1], password);
        KeyStore wrong =
                load(args[2], password);

        Certificate[] chain =
                identity.getCertificateChain("server");

        if (chain == null || chain.length != 3) {
            throw new AssertionError(
                    "Expected leaf -> intermediate -> root");
        }

        if (!identity.entryInstanceOf(
                "server",
                KeyStore.PrivateKeyEntry.class)) {
            throw new AssertionError(
                    "Server identity must contain private key");
        }

        if (!trust.entryInstanceOf(
                "lab-root",
                KeyStore.TrustedCertificateEntry.class)) {
            throw new AssertionError(
                    "Truststore must contain trusted root certificate");
        }

        if (trust.isKeyEntry("lab-root")) {
            throw new AssertionError(
                    "Truststore should not have root private key");
        }

        System.out.println("identity.chainLength=" +
                chain.length);

        System.out.println("trust.rootIsPublicOnly=" +
                !trust.isKeyEntry("lab-root"));

        System.out.println("chain.issuerMatches=" +
                ((X509Certificate) chain[0])
                        .getIssuerX500Principal()
                        .equals(
                                ((X509Certificate) chain[1])
                                        .getSubjectX500Principal()));

        SSLContext fullServer =
                serverContext(identity, password);

        SSLContext trustedClient =
                clientContext(trust);

        SSLContext wrongClient =
                clientContext(wrong);

        verify("validRootAndChain",
                attempt(fullServer, trustedClient, "127.0.0.1"),
                true);

        verify("wrongRoot",
                attempt(fullServer, wrongClient, "127.0.0.1"),
                false);

        verify("wrongHostname",
                attempt(fullServer, trustedClient,
                        "wrong.example.invalid"),
                false);

        KeyStore leafOnly =
                KeyStore.getInstance("PKCS12");
        leafOnly.load(null, password);

        PrivateKey privateKey =
                (PrivateKey) identity.getKey("server", password);

        leafOnly.setKeyEntry("server", privateKey, password,
                new Certificate[] { chain[0] });

        verify("missingIntermediate",
                attempt(
                        serverContext(leafOnly, password),
                        trustedClient,
                        "127.0.0.1"),
                false);

        System.out.println("RESULT=PASS");
    }
}
~~~

### 10.1. Compile and Run

After generating all PKCS12 files in the lab folder:

~~~bash
javac -encoding UTF-8 --release 17 ManagedTrustChainLab.java

java ManagedTrustChainLab \
  server-identity.p12 \
  managed-trust.p12 \
  wrong-trust.p12
~~~

`LAB_STORE_PASSWORD` must be exported in **the same terminal session** as the first step. Missing password or files will raise an error; do not mistake setup errors for passing trust validation.

### 10.2. Stdout Verified on OpenJDK 21.0.12.1 Linux

~~~text
identity.chainLength=3
trust.rootIsPublicOnly=true
chain.issuerMatches=true
validRootAndChain=ACCEPTED
wrongRoot=REJECTED
wrongHostname=REJECTED
missingIntermediate=REJECTED
RESULT=PASS
~~~

**This is actual run output**, not hypothetical stdout. The certificate script used `keytool`, `javac --release 17` compiled cleanly, and `java` exited with code 0.

### 10.3. Reading Each Line

- `identity.chainLength=3`: the server private key entry holds leaf + intermediate + root.
- `trust.rootIsPublicOnly=true`: alias `lab-root` contains no private key in the truststore, only the trusted public root certificate.
- `chain.issuerMatches=true`: the leaf's Issuer DN matches the intermediate's Subject DN. That is a **name-linkage check** and by itself does not prove signature validity.
- `validRootAndChain=ACCEPTED`: handshake succeeded against the truststore with the matching root CA and endpoint identity `127.0.0.1`; afterward the client received byte `42`.
- `wrongRoot=REJECTED`: the client trusts only the wrong root, so no valid trust path exists for the server.
- `wrongHostname=REJECTED`: the chain itself is valid, yet expected hostname `wrong.example.invalid` is absent from the SAN.
- `missingIntermediate=REJECTED`: the server presents only the leaf; a root-only client cannot complete the path in this isolated lab.
- `RESULT=PASS`: all expectations held. If any case behaved oppositely, `verify` would throw `AssertionError` and skip printing `PASS`.

**Test boundary:** Negative cases catch `SSLException` to confirm rejection. To diagnose **specific failure causes** more deeply, inspect `SSLHandshakeException`, `CertPathValidatorException`, or JSSE debug output in test environments rather than catching all exceptions and declaring success blindly. This suite includes a positive control proving the server/JSSE succeeds when trust and SAN match.

### 10.4. Why Not Test Live Remote TLS Against Arbitrary Domains/IPs?

Doing so makes test results depend on the network, DNS, certificate rotation, and the learner's local root CA store. Running wholly on **loopback `127.0.0.1`** with locally issued root/intermediate/leaf makes tests deterministic. Using `wrong.example.invalid` is solely an **expected logical hostname** to test SAN mismatch without reaching any real domain.

Once the concepts are clear, operations teams can apply the same checks against real endpoints via secure configuration, using **verified-provenance public CA certificates** and authorized tools/permissions.

## 11. Negative Tests: Why Are They Just as Valuable as Positive Tests?

Testing only that a valid server connects and declaring "TLS is secure" is insufficient.

### 11.1. Wrong Root — Must Be REJECTED

~~~text
Server chain: Lab Root -> Lab Intermediate -> Server
Client truststore: Wrong Lab Root only
Expected: REJECTED
~~~

If this still passes, investigate:

- Is the client actually using `wrong-trust.p12`?
- Did another library/framework create a separate `SSLContext` using `cacerts`?
- Is a custom `TrustManager` accepting all certificates?
- Is certificate verification disabled?
- Was an old TLS session from another context reused?

This lab builds **distinct `SSLContext` instances** for the good truststore and wrong truststore, performing a fresh handshake each time to avoid confusion.

### 11.2. Wrong Hostname — Must Be REJECTED

~~~text
Trust anchor: Lab Root (correct)
Certificate SAN: DNS localhost, IP 127.0.0.1
Expected hostname: wrong.example.invalid
Expected: REJECTED
~~~

This is an **endpoint identification** failure, not necessarily a CA trust error. Fixing it by disabling hostname verification strips away a vital security check.

**Do not** treat "the CN is inside the certificate" as an excuse to ignore SAN. The name/IP the client dials must be permitted by the certificate under HTTPS matching rules.

### 11.3. Missing Intermediate — Must Be REJECTED in the Lab

~~~text
Client trust anchor: Lab Root
Server sends: server leaf only
Missing: Lab Intermediate certificate
Expected: REJECTED
~~~

In some real-world setups, a client might have cached the intermediate or fetch it via certificate store/AIA depending on provider and configuration. Thus, **never claim every client globally will definitely fail when an intermediate is missing**.

Still, a production server should serve a complete chain for normal clients rather than hoping clients happen to cache intermediates. This lab builds a root-only truststore with no external intermediates and verifies `REJECTED`.

### 11.4. Additional Negative Tests Worth Considering

Beyond the three cases executed above:

| Proposed Test | Test Setup | Expected Outcome |
| --- | --- | --- |
| Expired leaf | Certificate past `NotAfter` at test time. | Rejected by TLS peer validation per policy. |
| Not-yet-valid leaf | `NotBefore` in the future. | Rejected per certificate validity rules. |
| Invalid intermediate | Intermediate lacks proper CA/basic constraints. | PKIX rejects path. |
| Disabled algorithm | Chain uses an algorithm forbidden by security policy. | Rejected per JDK policy. |
| Wrong EKU | Certificate lacks TLS server auth when required. | Rejected. |
| Missing truststore path | App points to a nonexistent file. | Startup/config check fails fast or trust fails. |
| Unapproved CA | Cryptographically valid chain under an unapproved anchor. | REJECTED. |
| Revoked certificate | CRL/OCSP configured and revocation checking active. | Rejected per policy. |

**Cases in this table are suggested extensions, not tests already run** by `ManagedTrustChainLab`. Never report stdout for them unless you actually run them.

## 12. Why Isn't `keytool -list` Alone Enough to Prove Valid TLS?

`keytool -list -v` inspects entries and metadata, yet it cannot verify:

- Which truststore the actual `SSLContext` uses at runtime.
- What chain the server sends during the handshake.
- Which hostname/IP the client verifies against.
- Active TLS algorithms and certificate policy.
- JDK/security provider defaults.
- Session caching, proxies, or framework custom trust managers.

A sound workflow pairs **both layers**:

1. **Artifact inspection:** PKCS12 format, aliases, entry types, root fingerprint, SAN, issuer, validity, EKU.
2. **Real TLS verification:** connections with endpoint identification enabled, covering both positive and negative tests on the exact runtime JDK.

Seeing `CN=Lab Root` inside a file does not prove the client trusts it; that certificate must live inside the trust material **actually wired into `TrustManager`**.

### 12.1. Checking the SHA-256 Fingerprint

In the lab:

~~~bash
keytool -printcert -file root.cer
~~~

The tool prints Subject, Issuer, validity, and fingerprints including SHA-256 on modern JDKs. For external root CAs, verify the SHA-256 fingerprint through an **independent trusted channel**, such as a signed/approved PKI admin registry.

**Never take a fingerprint from the same unverified certificate and call it "verified".** Comparing an untrusted source against itself creates zero additional trust.

### 12.2. Checking SAN, EKU, and Intermediate Constraints

To inspect certificates:

~~~bash
keytool -printcert -v -file server.cer
keytool -printcert -v -file intermediate.cer
~~~

Check:

- The server's Issuer is Lab Intermediate.
- Intermediate Subject and public key match the path.
- SAN contains `127.0.0.1` and `localhost`.
- Server cert EKU includes `serverAuth`.
- Intermediate has `BasicConstraints` `CA=true` and `KeyUsage` `keyCertSign`.
- Validity dates fall within the allowed window.
- Signatures, chain, and policies are enforced by JSSE during the handshake.

**Never** treat matching `Issuer` and `Subject` strings as sufficient proof of a valid signature; an attacker can craft a certificate with identical text. Public keys/signatures, the path, and the trust anchor decide validity.

## 13. Diagnosing TLS in a Real Java Application

### 13.1. `PKIX path building failed`

A common error:

~~~text
javax.net.ssl.SSLHandshakeException
  caused by: sun.security.validator.ValidatorException:
  PKIX path building failed
~~~

This is an **example error format**, not guaranteed verbatim output across every environment. Exact exception subclasses and messages depend on JDK/provider.

Possible causes include:

- The root CA is missing from the **actually active** truststore.
- The server omitted an intermediate.
- The truststore path is wrong/empty or unmounted.
- The client configured a custom truststore assuming it merged with `cacerts`.
- Certificates/constraints/algorithms violate policy.
- Unknown custom trust managers or framework configuration overrides.

**Never** fix this by blindly importing the server certificate into global `cacerts`, and **never** write an accept-all `TrustManager`.

### 13.2. Hostname or IP Errors

Messages may include:

~~~text
No subject alternative names present
No subject alternative names matching IP address ... found
No name matching ... found
~~~

These are **illustrative symptom messages**, not an exact literal contract across JDKs. Check the expected endpoint name and the leaf certificate's SAN.

Fix the certificate/SAN or endpoint configuration; never remove `setEndpointIdentificationAlgorithm("HTTPS")` in raw `SSLSocket` clients.

### 13.3. Missing Server Private Key or Chain

A server configured with a truststore but missing its **server identity private key** cannot present a valid identity. Do not mix these up:

- **Server identity keystore:** private key + leaf/chain.
- **Client managed truststore:** CA public certificate.
- **Server truststore in mTLS:** CAs trusted to verify clients when mutual TLS is used.
- **Client identity keystore in mTLS:** client private key + chain.

This lab performs **one-way TLS server authentication** only. It **does not demonstrate** mTLS client authentication. Supporting mTLS requires enabling `needClientAuth` plus proper client key material and server trust policy.

### 13.4. JSSE Debug Logging

In **test environments**, you can enable:

~~~bash
java -Djavax.net.debug=ssl,handshake,trustmanager \
  ManagedTrustChainLab \
  server-identity.p12 managed-trust.p12 wrong-trust.p12
~~~

Notes:

- Debug output helps only if the app uses JSSE and the managers you are inspecting.
- Logs can be huge and expose subjects, chains, endpoints, certificate details, and paths; never leave it on routinely in production.
- Distinguish **handshake certificate processing** from **application data**; never intentionally log private keys.
- Pinpoint the exact failing step: path building, algorithm constraints, hostname, client authentication, or timeout.
- With debug enabled, lab stdout still emits its deterministic lines, while JSSE diagnostic logging adds extra lines on stderr. Do not expect the full console output to match Section 10.2.

### 13.5. Security Properties Also Take Effect

The JDK enforces policies such as:

~~~text
jdk.certpath.disabledAlgorithms
jdk.tls.disabledAlgorithms
~~~

These can reject a chain even when the truststore holds the right root. When upgrading JDKs, do not inspect only `.p12` contents — test actual TLS handshakes under the new runtime.

**Never** delete entries from `disabledAlgorithms` just to keep weak protocols or signatures working. Replace certificates, algorithms, or endpoints to satisfy current security policy.

## 14. Patterns for Deploying Managed Truststores in Applications

### 14.1. Explicit Loading via Java API

In production apps, an explicit, controllable approach loads the configured truststore file and validates it before initializing `SSLContext`:

~~~java
KeyStore trust = KeyStore.getInstance("PKCS12");
try (InputStream in = Files.newInputStream(trustPath)) {
    trust.load(in, trustPassword);
}

TrustManagerFactory factory = TrustManagerFactory.getInstance(
        TrustManagerFactory.getDefaultAlgorithm());
factory.init(trust);

SSLContext tls = SSLContext.getInstance("TLS");
tls.init(null, factory.getTrustManagers(), null);
~~~

**Illustrative snippet**: `trustPath`/`trustPassword` come from secure configuration and require exception handling. `ManagedTrustChainLab` provides a full runnable version.

Advantages:

- Know the exact truststore backing the managers.
- Verify aliases and fingerprints at startup before serving traffic.
- Avoid full dependence on default global JSSE properties.
- Easy to unit/integration test against valid and invalid CAs.

However, **this `SSLContext` does not automatically watch or reload the file periodically**. Design explicit reload hooks, session lifecycle handling, and error handling if your app requires zero-restart CA rotation.

### 14.2. Framework-Based JSSE System Properties

Clients relying on default JSSE can configure:

~~~text
-Djavax.net.ssl.trustStore=/run/secrets/managed-trust.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

Avoid putting passwords on the command line. JSSE supports `javax.net.ssl.trustStorePassword`, yet passing secrets into the runtime must keep them out of process arguments, world-readable configs, and CI logs.

HTTP clients, application servers, and service meshes often instantiate their own contexts/`TrustManager` instances; **system properties do not necessarily affect explicitly created `SSLContext` objects**. Verify via the framework's actual configuration and handshake tests.

### 14.3. Why Passwords Are Not the Only Security Control

A truststore holding public certificates typically has no private keys, yet keystore integrity/passwords still matter depending on provider/format. Even more critical:

- Prevent unauthorized processes from modifying the file.
- Produce the artifact from controlled CI/secret pipelines.
- Enforce checksums/signatures and audit trails.
- Require approval for root CA additions/removals.
- Never mount read-write from an untrusted directory.

If an attacker can inject a rogue root CA into the truststore used by your JVM, the client can accept certificates signed by that rogue root. The certs inside are public, yet **write permission to a truststore is a major security privilege**.

## 15. Truststore Lifecycle Management Process

### 15.1. Inventory and Source of Truth

Organizations should keep a manifest per trust anchor bundle:

| Field | Example | Purpose |
| --- | --- | --- |
| Artifact | `payments-trust-v4.p12` | Published bundle version. |
| Owner | PKI/security team | Who approves changes. |
| Environment/scope | staging/prod, service group | Restricts blast radius. |
| CA alias | `corp-root-2026` | Tracks identity inside the store. |
| Subject/issuer | From certificate | Reference metadata. |
| SHA-256 fingerprint | Value verified via PKI source | Prevents CA mix-ups. |
| NotBefore/NotAfter | From certificate | Validity window. |
| Reason | CA rotation/incident/new environment | Audit trail. |
| Approver/ticket | Change record | Traceability. |
| Rollback artifact | Approved prior version | Controlled recovery. |

**Never** rely on CN/subject name as the sole trust identifier; distinct certificates can share identical names. Verify fingerprint/public key and approval provenance.

### 15.2. Onboarding a New CA

1. Identify **which services need to trust it** and the threat model.
2. Obtain the CA public certificate via an approved administrative channel.
3. Verify the SHA-256 fingerprint over an independent channel.
4. Check `BasicConstraints`, `KeyUsage`, validity, and policies.
5. Decide the permitted root/intermediate/leaf trust model.
6. Review **existing CAs** to avoid over-broad imports or unneeded duplicates.
7. Package the CA into a versioned truststore in CI/secure automation.
8. Run negative tests with wrong CA, wrong hostname, expired cert, and constraint violations.
9. Deploy to staging and test handshakes from the exact target Java image.
10. Approve production rollout per deployment policy.

**Never** use `-noprompt` to bypass verification for an unapproved CA. In the lab, `-noprompt` only ensures repeatability for CAs we generated ourselves.

### 15.3. Root CA Rotation with Overlap

Suppose an internal root CA is scheduled for replacement:

~~~text
Stage A: managed truststore contains OLD root.
Stage B: after approval, contains OLD + NEW roots.
Stage C: server chain begins using NEW root.
Stage D: validate all clients and server chains.
Stage E: retire OLD root after migration and safety review.
~~~

Do not remove the old root before every endpoint and cert has migrated as planned; conversely, never retain a compromised root out of fear of an outage. For a **compromise incident**, revocation policy may require emergency steps different from scheduled rotation.

During overlap, the set of trusted CAs grows temporarily; treat that as an approved, time-bounded security change rather than indefinite trust expansion.

### 15.4. Runtime Reload and TLS Session Lifecycle

Replacing `managed-trust.p12` on disk **does not automatically update** live `SSLContext` or `TrustManager` instances.

Systems generally choose one strategy:

- Restart/redeploy the app with the updated truststore.
- Framework-specific `SSLContext`/`TrustManager` hot reload.
- Construct and verify a new context, then shift traffic per policy.

After reloading/restarting, test **fresh full handshakes** with both the new anchor and the retired anchor so reused TLS sessions do not give misleading results.

### 15.5. Rollback and Observability

Monitor:

- TLS handshake failure counts and rates per endpoint.
- Breakdown across trust path errors, SAN errors, expired certs, and algorithm policy failures.
- Upcoming CA/certificate expiration deadlines.
- Truststore version/hash drift across pods and instances.
- Traffic share still using older versions during rollout.
- Differences in JDK vendor, JSSE provider, and container image.

Before rolling back, confirm the cause: an older truststore artifact might contain a revoked CA that security policy forbids restoring.

## 16. Docker/Kubernetes: "File Mounted" Does Not Guarantee the JVM Uses It

Check every point:

- The Secret/config volume contains the right `.p12` file.
- The path inside the container matches the application config.
- The JVM user has read permission on both file and directory.
- Files are not overwritten after `SSLContext` initialization without reload support.
- App startup does not read the truststore before mounts are ready.
- Both server identity and client truststore use expected versions and ownership.
- JDK `cacerts` is not unintentionally mixed with the app-managed root set.

**Flow:**

~~~text
Versioned PKI trust artifact
           |
       CI security checks
           |
      Config/Secret distribution
           |
    /run/secrets/app-trust.p12
           |
      Java service startup
           |
      KeyStore.load(PKCS12)
           |
      TrustManagerFactory
           |
      SSLContext / TLS client
           |
      Handshake + SAN/PKIX checks
~~~

**Recommendation:** perform startup validation with clear error messages if the file is missing, malformed/wrong password, or lacks expected trust anchors. Failing closed is safer than falling back to trust-all.

### 16.1. A Truststore Must Never "Auto-Update from Failing Connections"

A system could catch `SSLHandshakeException`, download the server's certificate, and import it into its truststore. Without provenance verification, that lets a MITM attacker inject rogue roots or leaves.

Never enable trust-on-first-use for critical services without an explicit threat model and policy approval. For internal CAs, trust provenance must come from a PKI registry or authenticated admin channel.

### 16.2. Keep Lab Passwords Out of Production Startup Args

In this lab, `LAB_STORE_PASSWORD` and `-storepass` keep typing short. Production must never expose:

~~~text
-Djavax.net.ssl.trustStorePassword=actual-secret
keytool -storepass actual-secret
~~~

in logs, scripts committed to Git, or observable process command lines. Use proper secret management and keystore file permissions. **Environment variables** also require threat modeling; they are not an unconditionally secure secret vault.

## 17. Certificate Variants to Consider

### 17.1. Public CA Trust vs. Internal CAs

Apps calling public websites can rely on root certificates from JDK `cacerts`. Internal services using a private CA need deliberate policy-driven additions.

If using a **dedicated managed truststore**, define the desired CA set explicitly rather than assuming JDK roots merge automatically. If implementing composite trust managers, design and test scope and precedence carefully so an "accept if any trust manager passes" pattern never undermines security policy.

### 17.2. Leaf Pinning or Public Key Pinning

Pinning narrows trust to a specific certificate or public key rather than trusting a broader CA. However:

- Rotation is harder whenever keys or certificates change.
- Backup pins and disciplined rollout workflows are essential.
- Pinning leaves directly risks outages when leaves rotate frequently.
- Pinning does not behave identically to listing CAs in a PKCS12 store by default.

When no special requirement demands pinning, this lab uses a root CA anchor, which aligns cleanly with PKIX.

### 17.3. mTLS Is a Two-Way Problem

In **mTLS**:

- The client holds its own private key and certificate chain.
- The server has a truststore verifying client CAs.
- The client still has a truststore verifying the server.
- The server must enable client authentication properly.

This lab **does not enable mTLS**; it authenticates only the server. Never interpret `validRootAndChain=ACCEPTED` as "the server authenticated the client too".

### 17.4. Revoked and Expired Certificates

Holding the right root in a truststore does not mean a leaf cert is unexpired or unrevoked. Path validation and revocation policy are distinct checks. Where business policy requires revocation checking, explicitly configure and verify behavior per JDK/provider, OCSP/CRL reachability, and fail-open/fail-closed policy.

**Never** alter production system clocks to test expired or not-yet-valid certs. Generate test certificates with controlled validity windows in an isolated lab instead.

## 18. Common Failure Reference Table

| Symptom | Likely Cause | Proper Check |
| --- | --- | --- |
| `PKIX path building failed` | Cannot build path to a trusted anchor. | Inspect server's sent chain, root in truststore, intermediates, and provider. |
| Root exists in `cacerts` yet app still fails | App uses an explicit custom truststore lacking that root. | Check active `SSLContext`/`TrustManagerFactory`. |
| Wrong truststore path in container | Empty truststore or startup failure depending on provider. | Check mounts, paths, store type, and permissions before handshake. |
| Correct root yet missing intermediate | Path building lacks bridging cert. | Fix server chain; never import unverified CAs. |
| SAN missing hostname | Endpoint identification failed. | Reissue certificate with right SAN or dial right endpoint. |
| Certificate expired | Validity check failed. | Rotate certificate; verify trusted time sync. |
| Algorithm constraints failure | Algorithm/signature/key size violates policy. | Reissue certificates meeting current JDK policy. |
| Unknown CA injected into truststore | Unapproved trust expansion. | Audit manifest, fingerprints, access logs, and run incident response. |
| After updating truststore, app still trusts old CA | `SSLContext`/session cache not reloaded. | Restart/reinit context and test a fresh full handshake. |
| TLS succeeds yet API returns 403 | Application-layer authorization denied access. | Do not blame truststore; inspect principal/resource permissions. |
| Server lacks `PrivateKeyEntry` | Cannot present server identity. | Inspect server identity keystore, alias, and key password. |
| CA private key copied to client | Severe PKI compromise risk. | Distribute public CA cert only; execute incident response if exposed. |
| `UnrecoverableKeyException` | Key/password/format/provider mismatch. | Check protected key entries without weakening security policy. |
| Outage during new root rollout | Switched server chain too early or clients not updated. | Version control, overlap plan, and rollout tests. |
| Negative `wrongRoot` ACCEPTED | Trust-all, wrong context, or overly broad root set. | Fail deployment; inspect trust managers and properties. |
| Negative `wrongHostname` ACCEPTED | Hostname checking disabled or wrong peer host passed to socket. | Enable HTTPS endpoint identification; verify SAN/expectedName. |

## 19. Anti-Patterns to Avoid

| Anti-Pattern | Why It Is Wrong |
| --- | --- |
| "Having a `trust.p12` file means TLS is secure." | You must verify the actual trust anchors and managers in use. |
| "A certificate with `ROOT` in CN is a trusted CA." | Trust comes from policy, never Subject naming. |
| "The server sent a root cert so the client should trust it." | Roots must be pre-authorized by the client. |
| "Checking matching issuer name strings is enough." | Public-key signatures, path, and constraints must be validated. |
| "The truststore needs the root's private key." | Verification uses public CA certificates only. |
| "Just import the server leaf whenever PKIX fails." | Widens trust unpredictably and complicates rotation. |
| "Disable hostname verification since the chain passed." | Drops endpoint identity verification. |
| "Write an empty `TrustManager` accepting all servers." | Destroys TLS peer authentication. |
| "`-Djavax.net.ssl.trustStore` always merges with JDK `cacerts`." | SunJSSE explicit stores normally replace default trust material. |
| "If the truststore path is missing, Java surely falls back to `cacerts`." | With an explicit invalid path, SunJSSE can use an empty store. |
| "Having the right root CA means missing intermediates don't matter." | Not every client can obtain missing intermediates. |
| "TLS succeeded, so revocation was checked." | SunJSSE default PKIX `init(KeyStore)` does not enable revocation checking. |
| "PKCS12 is for private keys, JKS is for truststores." | File format does not dictate role; PKCS12 works for both. |
| "Java 10 root CAs are a forever-fixed list." | JDK vendors and updates change root programs over time. |
| "Replacing the truststore file updates old contexts automatically." | Frameworks require reload/restart and session checks. |
| "`wrongRoot` negative tests waste time." | They catch trust-all code and overly permissive configs. |
| "Any `SSLException` proves PKIX works properly." | Positive controls and exact cause diagnostics are needed. |
| "Lab passwords in production shell scripts are fine." | Args/history/logs leak them; secret management is required. |
| "Trusting the right CA guarantees application permissions." | TLS identity and application authorization are separate layers. |
| "Keep old CAs forever to avoid breaking anything." | Expired or compromised trust anchors need retirement policies. |

## 20. Exercises with Answers

### Question 1 — Trust Anchor

**Question:** A server presents a cryptographically valid chain to root CA R, while the client trusts only root CA S. Should it be ACCEPTED?

**Answer:** **No** under the lab's root-only policy. Root R is not a client trust anchor, so `wrongRoot` must be **REJECTED**.

### Question 2 — Missing Intermediate

**Question:** The client already has root R. The server sends only a leaf signed by intermediate I, and the client lacks I. Can it fail?

**Answer:** Yes. The path builder is missing the intermediate certificate. Some clients might retrieve it elsewhere; servers should send required intermediates rather than relying on caches/AIA.

### Question 3 — Wrong Hostname

**Question:** The root CA matches, SAN contains only `127.0.0.1`, and the client checks `wrong.example.invalid`. What happens?

**Answer:** **REJECTED** when HTTPS endpoint identification is enabled; a valid chain does not replace a matching name.

### Question 4 — Does the Client Need the Root Private Key?

**Answer:** **No**. The client uses the root's **public certificate** as a trust anchor; the root private key must stay secured at the CA.

### Question 5 — Why Is `chain.issuerMatches=true` Not Enough?

**Answer:** Because it only compares Issuer/Subject DNs without verifying signatures, public keys, or path policies. Only a PKIX handshake validates the chain substantively.

### Question 6 — Root Is in `cacerts` Yet the App Does Not Trust It?

**Answer:** Likely because the app configures a separate `javax.net.ssl.trustStore` or a custom `SSLContext`; inspect which trust material is actually loaded.

### Question 7 — Missing Truststore Path

**Answer:** In SunJSSE, a wrong explicit path can cause the default trust manager to use an empty truststore rather than falling back to `cacerts`.

### Question 8 — What Does "Managed" Mean?

**Answer:** Root CAs with approved provenance, verified fingerprints, scoped usage, versioning, permissions, audit trail, rotation, testing, and rollback — not simply naming a file "managed".

### Question 9 — Why Never Import `server-identity.p12` into the Client?

**Answer:** It contains the **server's private key**, which clients must never hold. Import only the approved public CA certificate / trust anchor.

### Question 10 — Which Java 10 JEP Relates to Truststores?

**Answer:** **JEP 319 Root Certificates**, which supplied OpenJDK with a default set of root CAs. Actual bundled roots depend on your current JDK release.

### Question 11 — Must the Server Send the Root Certificate During Handshake?

**Answer:** No. Servers typically send leaf + intermediates; the root is expected to reside in the client's truststore.

### Question 12 — App Replaced Truststore on Disk Yet New Connections Keep Using Old CAs?

**Answer:** Existing `SSLContext`/`TrustManagers` may have been initialized prior to the change. Check reload/restart and TLS session resumption behavior.

### Question 13 — Does `SSLContext.init(null, tmf.getTrustManagers(), null)` Turn Off Server Verification?

**Answer:** No. Passing `null` for key managers simply provides no local identity managers; the supplied trust managers still verify the peer.

### Question 14 — Is Running Only Positive Tests Enough?

**Answer:** No. Include negative `wrongRoot`, `wrongHostname`, and `missingIntermediate` tests to detect overly broad trust or disabled checks.

### Question 15 — Does a Passing PKIX Handshake Mean Revocation Was Checked?

**Answer:** No. SunJSSE PKIX `TrustManagerFactory.init(KeyStore)` does not enable revocation checking by default; configure it explicitly per policy if needed.

### Question 16 — Is Placing Any Self-Signed Root CA in a Truststore Automatically Secure?

**Answer:** No. Root provenance and fingerprints must be verified and policy-approved; self-signed does not automatically confer trust.

### Question 17 — Server Certificate Expired While Root Remains Valid

**Answer:** The TLS client will reject it due to leaf validity; a valid root never overrides an expired leaf.

### Question 18 — TLS Succeeds Yet API Returns `403 Forbidden`

**Answer:** This indicates an application-layer authorization denial; do not immediately blame the truststore or CA.

### Question 19 — Should You Blindly Copy Global `cacerts` into Every Container?

**Answer:** Not by default. CA sets should be governed by scope, provenance, vendor updates, and image policy. If combining public and private roots, do so deliberately and test thoroughly.

### Question 20 — Is an Intermediate with `CA=true,pathlen:0` Allowed to Sign a Leaf?

**Answer:** Under `BasicConstraints`, `pathlen:0` limits subordinate CAs below it, not leaf issuance. The leaf must still satisfy signatures, KU, policies, and all other rules.

## 21. Pre-Deployment Checklist

- [ ] I know the **JDK vendor/build**, JSSE provider, TLS framework, and configuration source.
- [ ] I distinguish the server identity keystore from the client managed truststore.
- [ ] I trust only public root CA certificates approved by PKI/security.
- [ ] I verified SHA-256 fingerprints through an independent channel.
- [ ] I documented root alias, validity, owner, scope, and artifact version.
- [ ] I did not include CA private keys in the client truststore.
- [ ] I verified server leaf SAN matches the real target hostname/IP.
- [ ] I verified the server sends the complete intermediate chain needed.
- [ ] I do not treat a server-sent root certificate as establishing trust.
- [ ] I checked `BasicConstraints`, `KeyUsage`, `ExtendedKeyUsage`, and algorithms.
- [ ] I confirmed explicit OCSP/CRL/revocation policy rather than assuming it is enabled by default.
- [ ] I ran positive TLS handshake tests with the right managed root.
- [ ] I ran negative **wrong root** truststore tests.
- [ ] I ran negative **wrong hostname** tests.
- [ ] I tested behavior on **missing intermediate**.
- [ ] I did not bypass errors using a trust-all `TrustManager` or disabled hostname checking.
- [ ] I understand how JSSE defaults look up `jssecacerts`/`cacerts`.
- [ ] I do not assume a custom `javax.net.ssl.trustStore` automatically merges with `cacerts`.
- [ ] I fail closed/fast when the truststore path, type, or password is invalid.
- [ ] I do not store passwords or key material in Git or logs.
- [ ] I mount the truststore read-only and verify ownership/ACLs and checksums.
- [ ] I confirmed the framework actually uses the configured `SSLContext`/`TrustManager`.
- [ ] I have a CA rotation plan with overlap and retirement dates for old anchors.
- [ ] I test reload/restart and fresh full handshakes after updates.
- [ ] I monitor certificate expirations, TLS errors, and truststore versions.
- [ ] I have a rollback policy that **never** restores a compromised CA.
- [ ] I distinguish TLS trust from mTLS and application authorization.
- [ ] I keep lab CA private keys strictly in isolated environments, never production.
- [ ] I use Java 17+ for the lab code and never re-enable legacy TLS/algorithms.

## 22. Current References

1. [Oracle Java SE 25 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html): trust managers, default stores, explicit `javax.net.ssl.trustStore`, endpoint identification, and PKIX revocation defaults.
2. [Oracle Java SE 25 — Java PKI Programmer's Guide](https://docs.oracle.com/en/java/javase/25/security/java-pki-programmers-guide.html): `TrustAnchor`, PKIX certificate path building, and validation.
3. [Oracle Java SE 25 — keytool Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/keytool.html): `-genkeypair`, `-certreq`, `-gencert`, `-exportcert`, `-importcert`, extensions, and PKCS12.
4. [Oracle Java SE 25 — KeyStore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/KeyStore.html): `PrivateKeyEntry`/`TrustedCertificateEntry` and `KeyStore.getInstance("PKCS12")`.
5. [Oracle Java SE 25 — TrustManagerFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html): trust manager initialization.
6. [Oracle Java SE 25 — SSLParameters](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLParameters.html): HTTPS endpoint identification.
7. [Oracle Java SE 25 — X509ExtendedTrustManager](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/X509ExtendedTrustManager.html): TLS peer certificate verification in socket/engine contexts.
8. [Oracle Java SE 25 — CertPathValidator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/cert/CertPathValidator.html): PKIX algorithm and revocation checker options.
9. [Oracle Java SE 25 — TrustAnchor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/cert/TrustAnchor.html): root of trust.
10. [OpenJDK JEP 319 — Root Certificates](https://openjdk.org/jeps/319): milestone adding default root CA certificates to OpenJDK in Java 10.
11. [RFC 5280 — Internet X.509 Public Key Infrastructure](https://www.rfc-editor.org/rfc/rfc5280): path validation, constraints, signatures, and the X.509 CA model.
12. [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): modern TLS protocol and handshake.
13. [Oracle Java SE 25 — java Command and Security Properties](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-D` system properties and JVM environment.
14. [Oracle Java SE 25 — CertPathBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/cert/CertPathBuilder.html): building certification paths.

**Conclusion:** Proper TLS trust checking means **verifying the certificate chain up to a managed trust anchor**, **verifying the endpoint name/IP**, and enforcing **certificate/path constraints** under JSSE/PKIX and runtime security policy. A managed PKCS12 truststore must hold only approved public CA certificates, backed by fingerprint verification, versioning, file permissions, rotation, and automated tests. This lab demonstrated via live handshakes that **a Root → Intermediate → Server chain is accepted when both the root and SAN match**, whereas **a wrong root, mismatched hostname, or missing intermediate is rejected**. Never bypass validation just to "get TLS working", never ship CA private keys to clients, and never assume the mere presence of a `truststore.p12` file proves security.