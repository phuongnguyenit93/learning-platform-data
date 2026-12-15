# Inspecting Certificates and Fingerprints with keytool (Java 10+)

## 1. Why Inspect Root Certificates Instead of Just "Seeing That HTTPS Works"?

When a Java application opens a TLS connection, it must decide **whether to trust the server certificate**. That depends on multiple factors: the X.509 certificate chain, the issuing authority (CA), the **trust anchor** trusted by the application, validity period, algorithm policy, server identity, and in some configurations certificate revocation status.

The `keytool` utility bundled with the JDK helps **read, list, export, import, and inspect certificate fields**. In this lesson, the primary tasks are:

- Inspect the contents of a PEM or DER certificate file.
- Find the **SHA-256 certificate fingerprint** and compare it against an independent source.
- List a certificate in Java's `cacerts` truststore or a custom truststore.
- Distinguish **root CA, intermediate CA, and leaf/server certificate**.
- Understand that reading a fingerprint **does not mean trustworthiness has been verified**.
- Create and inspect a **lab-only** root CA without modifying the system truststore.
- Recognize common TLS/truststore verification errors on current JDKs.

### Java 10 Context: JEP 319

**JEP 319 — Root Certificates** was delivered in **JDK 10** to provide a **default set of root CA certificates** in appropriate OpenJDK builds. Previously, some OpenJDK builds shipped an empty `cacerts`, making standard TLS connections difficult without configuring a custom truststore.

That knowledge **still applies today**, yet must not be misunderstood as "the root CA list has remained fixed from Java 10 to the present." JDK vendors can add, remove, restrict, or change policies for trust anchors over time. **Inspect the exact JDK runtime that is running** rather than relying on a certificate list from an older JDK version.

**Module Special Note:** This lesson uses `keytool`, X.509, SHA-256, PKCS#12, and Java 17+ APIs that remain relevant. It does not recommend MD5/SHA-1 hashes as the basis for new security verification, does not teach disabling TLS verification, and does not treat blindly importing certificates into `cacerts` as a fix for connection errors.

## 2. Background: Root, Intermediate, Leaf, and Trust Anchor

A simple TLS chain can be visualized as:

```text
Root CA (configured as a trusted trust anchor)
    |
    | signs and issues
    v
Intermediate CA
    |
    | signs and issues
    v
Leaf certificate / TLS server certificate
    |
    | certifies public key for a server identity
    v
HTTPS server: api.example.test
```

### 2.1. Root CA Certificate

A **root CA** typically has a **self-signed** certificate, meaning subject and issuer are the same entity and the signature can be verified using that certificate's own public key. It may carry:

- `Basic Constraints: CA:TRUE`;
- `Key Usage: keyCertSign`, optionally `cRLSign`;
- the CA's public key and other X.509 identifiers.

**Important:** anyone can create an arbitrary root CA named `CN=Famous Root CA`. Being **self-signed and passing its own signature verification** does not make it automatically trustworthy. **Trust** comes from the decision to place the appropriate certificate/public key as a **trust anchor** inside a trusted truststore/policy.

### 2.2. Intermediate CA Certificate

An intermediate is signed by another CA and may be used to sign leaves or subsequent intermediates within the bounds of `BasicConstraints`, `KeyUsage`, and other constraints. It **is not a trust anchor by default**, even though it may appear in the chain sent by the server.

### 2.3. Leaf/Server Certificate

This is the certificate of a specific server, typically containing:

- `Subject Alternative Name (SAN)` with the DNS/IP in use;
- `Extended Key Usage (EKU): serverAuth` if required by policy;
- `Key Usage` matching the key and algorithm;
- `Not Before`/`Not After` validity period;
- issuer pointing to the issuing CA.

**Do not** use common name (`CN`) alone to skip SAN/hostname checking in modern TLS applications. Even a certificate signed by a trusted CA **can have the wrong hostname**, be expired, be revoked, or violate algorithm policies.

### 2.4. Truststore and Keystore

In Java operations, the two terms are normally used by **role**:

- **Truststore:** holds certificates/trust anchors the application trusts to verify peers.
- **Keystore:** can hold private keys, certificate chains, trusted certificate entries, and key data depending on store type/provider.

The same `KeyStore` API can serve both roles. **Never define `.jks` files as always truststores and `.p12` files as always private-key keystores.** Both formats serve multiple purposes; the **entry type** inside is what must be checked.

Key entry types:

| Entry type | Meaning |
| --- | --- |
| `trustedCertEntry` | Holds a trusted certificate, with **no** private key attached to the entry |
| `PrivateKeyEntry` | Holds a private key and corresponding certificate chain |
| `SecretKeyEntry` | Holds a secret key, not a standard X.509 root CA |

**Never upload/share a file containing a private key publicly** simply because it ends in `.p12` or because someone needs to "view the fingerprint."

## 3. What Is a SHA-256 Fingerprint?

A **certificate fingerprint** is the hash value of the **entire DER-encoded certificate**, usually displayed as colon-separated pairs of hex bytes.

```text
SHA-256 certificate fingerprint = SHA-256(X.509 Certificate DER bytes)
```

SHA-256 produces **32 bytes = 256 bits**, displayed as **64 hex digits**. When separated into pairs by `:`, the string has **95 characters**: 64 hex characters + 31 colons.

**Structural example, not a real CA's fingerprint:**

```text
SHA256: AA:BB:CC:...:11:22:33
```

In `keytool` output, the line usually starts with `SHA256:` followed by the full string; the example with `...` above **only illustrates formatting**, not a value to compare against.

### 3.1. What Does a Fingerprint Help Verify?

It checks whether **two sources describe the exact same certificate bytes**:

- A CA file you downloaded and the SHA-256 published by the CA owner through an **independent, trusted channel**.
- A certificate exported from a truststore and the authoritative certificate under inspection.
- PEM and DER copies of the same certificate; the fingerprint must match if the certificate DER is unchanged.
- A certificate in the running JDK image/runtime and the artifact approved by the security team.

### 3.2. A Fingerprint Does Not Prove Trust by Itself

Suppose an attacker replaces the downloadable certificate **and** replaces the fingerprint displayed on the same compromised page. The two values match, yet **there is no independent trust source**.

To trust a root CA, verify its fingerprint from an **independently authenticated channel** or a managed truststore. Reading `Subject=Trusted CA` and seeing self-signed is **not enough**.

### 3.3. Do Not Confuse Certificate Fingerprint with Public-Key/SPKI Fingerprint

Two certificates can share the **same public key** yet differ in validity period, issuer, extensions, or signature. In that case:

- **Certificate SHA-256 fingerprints may differ.**
- The SHA-256 hash of the key's **SubjectPublicKeyInfo (SPKI)** may match.

`keytool -printcert` displays the **certificate** fingerprint, not automatically an SPKI pin. Do not compare a system's SPKI pin string against a certificate fingerprint as if they were the same kind of value.

### 3.4. SHA-1 and Signature Algorithms

`keytool -v` may display both `SHA1` and `SHA256` fingerprints. SHA-1 is not recommended for new security verification due to collision-resistance limitations. Use **SHA-256** or current applicable policy.

A separate field such as `Signature algorithm name: SHA256withRSA` describes the **certificate's signature algorithm**, **not** the name of the certificate fingerprint. You can see a `SHA256 fingerprint` on a certificate with a different signature algorithm: the two concepts are distinct.

## 4. `keytool` Commands to Remember

According to Oracle **Java SE 26 — The keytool Command**, current read commands include:

| Command | When to use |
| --- | --- |
| `keytool -printcert -file cert.pem` | Read a certificate directly from a PEM/DER file |
| `keytool -printcert -v -file cert.pem` | View detailed fields/extensions |
| `keytool -printcert -rfc -file cert.der` | Output PEM (RFC-style) representation, not verbose info output |
| `keytool -list -cacerts` | List root/trusted entries in the `cacerts` truststore of the invoked JDK |
| `keytool -list -v -cacerts -alias alias` | View details of a single entry in `cacerts` |
| `keytool -list -v -keystore trust.p12 -alias name` | View an entry in a custom keystore/truststore |
| `keytool -exportcert -rfc -alias name -file cert.pem ...` | Export a **public certificate** to PEM |
| `keytool -printcert -sslserver host:443` | Inspect the certificate presented by a server over TLS (requires network) |

**Essential syntax rules:**

1. Each `keytool` invocation takes **one command**: e.g., `-list` or `-printcert`.
2. `-printcert -file` **needs no keystore or password**.
3. `-list -cacerts` targets the default JDK truststore; **do not combine `-cacerts` with `-keystore` or `-storetype`**.
4. With `-list`, `-v` and `-rfc` **cannot be used together**; one prints verbose details, the other prints PEM.
5. `-printcert -file` and `-printcert -sslserver` **cannot be combined in one command**.
6. `-alias` is the **entry name** inside the keystore, not the certificate's CN, subject, serial number, or fingerprint.
7. For private-key files, avoid passing literal `-storepass` on the command line. The JDK supports `-storepass:env NAME` or `-storepass:file PATH`; the actual choice should follow secret-management policy.
8. `-printcert -rfc` prints PEM for backup/format conversion; if you want to read validity/fingerprints, omit `-rfc` or use `-v`.

### 4.1. Identifying the Right JDK/keytool

```bash
java -version
keytool -help
```

On Windows PowerShell:

```powershell
Get-Command java
Get-Command keytool
```

On POSIX:

```bash
command -v java
command -v keytool
```

**Do not assume** `keytool` on `PATH` belongs to the same JDK running the Java application. Container images/build agents may have multiple runtimes. When precision is needed, invoke `$JAVA_HOME/bin/keytool` on POSIX or the equivalent Windows path of the **JDK actually used to run the service**.

Do not rely on the root certificate count on another machine to conclude your machine has the same entries.

## 5. Inspecting a PEM or DER Certificate File

### 5.1. What Is PEM?

PEM is typically Base64 text with markers:

```text
-----BEGIN CERTIFICATE-----
...base64...
-----END CERTIFICATE-----
```

The markers and `...` above **illustrate format**, not a valid certificate. A PEM file may contain **multiple certificate blocks**; know **which certificate in the chain** you are inspecting.

### 5.2. What Is DER?

DER is the **canonical binary** representation of an ASN.1 X.509 certificate. `keytool -printcert -file` accepts either PEM or DER per documentation. When exporting the same certificate to PEM and DER, **the PEM file's bytes differ from the DER file's bytes**, yet the encoded DER certificate object inside is the exact same certificate, so the certificate fingerprint must match.

### 5.3. Certificate Reading Commands

```bash
keytool -printcert -file lab-root.pem
keytool -printcert -v -file lab-root.pem
keytool -printcert -file lab-root.der
```

When reading the output, look for fields:

- `Owner` or `Subject`: DN of the certified entity.
- `Issuer`: DN of the issuing entity.
- `Serial number`: serial number of the certificate.
- `Valid from` / `until`: `Not Before` and `Not After` validity dates.
- `Certificate fingerprints` → `SHA256` line.
- `Signature algorithm name`: signature algorithm.
- `Subject Public Key Algorithm`: public key information.
- `Extensions`: `BasicConstraints`, `KeyUsage`, `SubjectAlternativeName`, `ExtendedKeyUsage`, and related extensions.

**Some field names/formatting vary by JDK/locale.** Do not write tests matching the entire character-for-character output; extract the fields you need.

### 5.4. An Unexpired Certificate Can Still Be Invalid

`Not Before <= now <= Not After` is **one condition**, not the entirety of PKIX/TLS validation. An unexpired certificate can still be rejected because:

- no path can be built to a trust anchor;
- it uses an algorithm/key size rejected by policy;
- the domain name does not match the SAN;
- KeyUsage/EKU does not fit the purpose;
- the certificate is revoked under enabled revocation checks;
- basic constraints/path length or name constraints are invalid;
- the chain omits an intermediate or is misordered;
- the trust anchor has been restricted by JDK security policy.

`keytool -printcert` **displays data**; it does not replace an application's full PKIX validation and TLS hostname verification.

## 6. Inspecting Root Certificates in `cacerts`

### 6.1. Safe, Read-Only Listing

```bash
keytool -list -cacerts
```

Per current JDK documentation, `cacerts` is typically located at:

```text
$JAVA_HOME/lib/security/cacerts             (Linux/macOS)
%JAVA_HOME%\lib\security\cacerts          (Windows)
```

However, a runtime build may have a symlink, a link to a distro-managed store, or a custom truststore. **Prefer `-cacerts`** to access the store of the JDK that `keytool` is using; do not guess paths from older JRE directory layouts.

`keytool` may prompt for a **store password**. When reading without supplying a password, it may print a warning that data integrity was not verified. **Do not confuse "able to list entries" with "store integrity verified."**

### 6.2. Inspecting a Specific Alias

Once you know the alias from the list:

```bash
keytool -list -v -cacerts -alias my-trusted-ca
```

`my-trusted-ca` here is an **illustrative alias name**; replace it with a real alias shown by `-list -cacerts`. Do not run it verbatim and conclude that CA is missing.

If an alias has multiple certificates or is a `PrivateKeyEntry`, inspect **chain length** and each corresponding certificate. For root CAs in normal `cacerts`, the entry type is usually `trustedCertEntry`, yet do not let that assumption replace actual inspection.

### 6.3. Default Password and Security

Many JDKs ship `cacerts` with the initial password `changeit`. **This is not a trustworthy production security secret simply because it has six characters.** Nor does it guarantee the image/distro in use has not changed the password.

- Avoid writing real passwords directly into shell history, CI logs, process arguments, or READMEs.
- Use environment secret injection, or `-storepass:env`/`-storepass:file` per policy.
- Restrict permissions to modify `cacerts` and audit trust anchor changes.
- Do not use `-noprompt` on a **production certificate import** without verifying the certificate's source independently.
- Do not modify `cacerts` solely to "clear `PKIX path building failed`" before identifying the real cause.

### 6.4. If a Root Is in `cacerts`, Is It Guaranteed to Be Used?

**No.** There are other truststore sources:

- the application sets `-Djavax.net.ssl.trustStore=...`;
- a framework creates a custom `SSLContext` or `TrustManager`;
- the JDK distribution or OS image uses a customized truststore;
- the container runtime has a different `cacerts` than the host;
- JDK security policy may distrust/restrict certain CAs in specific contexts.

An alias appearing in `cacerts` **does not prove the application's TLS connection selected it as a trust anchor**. You must inspect the actual JVM and JSSE/SSL context configuration.

## 7. Safe Hands-On Lab: Creating a Simulated Root CA and Inspecting It with keytool

This lab **does not** issue certificates for real websites and **does not** modify the JDK's `cacerts`. All files are created in a **separate test directory** that can be deleted after the lesson.

**Lab goal:** practice all steps of reading fingerprints and distinguishing `PrivateKeyEntry` from `trustedCertEntry`. The self-signed certificate in the lab will only be trusted by a custom truststore if we **intentionally import it into that truststore**.

### 7.1. Preparing the Lab Directory and Password

Create an empty directory:

```bash
mkdir cert-lab
cd cert-lab
```

On PowerShell:

```powershell
New-Item -ItemType Directory -Path cert-lab
Set-Location cert-lab
$env:LAB_CERT_PASS = 'Training-Only-385!'
```

On POSIX shell:

```bash
export LAB_CERT_PASS='Training-Only-385!'
```

**The password `Training-Only-385!` is a public value strictly so the lab can run, not a real secret.** Never use it in production. Environment variables are not a perfect place to store secrets; secret managers, file descriptors, or protected prompts are more appropriate depending on policy. After the lab, clear the environment variable and delete the test files inside the dedicated directory.

### 7.2. Generating the Simulated Root Key and Certificate

Run on **one line** (works in PowerShell/POSIX):

```text
keytool -genkeypair -alias labroot -keyalg RSA -keysize 3072 -sigalg SHA256withRSA -dname "CN=Lab Root CA, O=Training Only, C=VN" -validity 30 -ext "bc=ca:true" -ext "ku=keyCertSign,cRLSign" -keystore lab-root.p12 -storetype PKCS12 -storepass:env LAB_CERT_PASS -noprompt
```

Explanation:

- `-genkeypair` creates a public/private key pair and a self-signed certificate for the alias when no signer is specified.
- `-keyalg RSA -keysize 3072` uses 3072-bit RSA for the lab; avoid weak key sizes.
- `-sigalg SHA256withRSA` uses a signature algorithm still suitable in demos.
- `-dname` sets the subject/issuer of the self-signed certificate.
- `-validity 30` sets a validity period of roughly 30 days from execution time.
- `-ext bc=ca:true` marks the certificate as CA-capable in Basic Constraints.
- `-ext ku=keyCertSign,cRLSign` sets key usages for signing certificates/CRLs.
- `-keystore lab-root.p12 -storetype PKCS12` stores the **private key** in a dedicated PKCS#12 file.
- `-storepass:env LAB_CERT_PASS` reads the password from the set environment variable.
- `-noprompt` here only skips the prompt in a **self-created lab**; it is not advice to skip verification when importing unverified certificates.

The command creates `lab-root.p12`. **Protect this file as holding a private key**, even though it is only a demo key.

### 7.3. Exporting the Public Certificate to PEM and DER

```bash
keytool -exportcert -alias labroot -rfc -file lab-root.pem -keystore lab-root.p12 -storepass:env LAB_CERT_PASS
keytool -exportcert -alias labroot -file lab-root.der -keystore lab-root.p12 -storepass:env LAB_CERT_PASS
```

- `lab-root.pem` is the public certificate in PEM format.
- `lab-root.der` is the public certificate in binary DER format.
- `lab-root.p12` holds the private key and certificate.

**`-exportcert` does not export the private key.** Do not send the entire `lab-root.p12` simply because someone needs the public certificate; send `.pem` or `.der` when permitted, along with the fingerprint from a trusted source.

### 7.4. Checking the Fingerprint Directly from Both Files

```bash
keytool -printcert -file lab-root.pem
keytool -printcert -file lab-root.der
```

Both commands must display the **exact same SHA-256 certificate fingerprint**. They are reading the same certificate exported in two encodings.

**Do not copy a fixed SHA-256 value into lab outputs**: each `-genkeypair` run generates a new key, so the certificate and fingerprint differ. What needs verification is **equality across representations**, not every learner producing the same fingerprint.

View detailed extensions:

```bash
keytool -printcert -v -file lab-root.pem
```

Look for `BasicConstraints` with `CA:true` and `KeyUsage` containing `Key_CertSign` in JDK notation. This sample certificate also has matching `Owner` and `Issuer`, because it is self-signed.

### 7.5. Reading the Certificate from the Keystore Containing the Private Key

```bash
keytool -list -v -alias labroot -keystore lab-root.p12 -storepass:env LAB_CERT_PASS
```

Look for:

```text
Alias name: labroot
Entry type: PrivateKeyEntry
```

Additionally, the certificate inside the entry must have the **same SHA-256 fingerprint** as `lab-root.pem`/`lab-root.der`.

**Warning:** `PrivateKeyEntry` means the keystore contains a private key. `-list` only reads information; do not expose the keystore publicly or paste passwords into tickets/chats.

### 7.6. Importing the Public Certificate into a **Separate** Test Truststore

Once certain this certificate was **created by you in the lab**, run:

```bash
keytool -importcert -alias labroot -file lab-root.pem -keystore lab-trust.p12 -storetype PKCS12 -storepass:env LAB_CERT_PASS -noprompt
```

The command creates/updates only `lab-trust.p12` in the lab directory. **Do not** pass `-cacerts` and do not touch the system store.

Verify:

```bash
keytool -list -v -alias labroot -keystore lab-trust.p12 -storepass:env LAB_CERT_PASS
```

In the tested lab, the output showed:

```text
Alias name: labroot
Entry type: trustedCertEntry
```

The SHA-256 fingerprint remains identical, yet the **entry type has changed**. The test truststore contains the **public certificate**, not the CA's private key; regarding trust, it establishes a trust anchor **only for applications that actually use this test truststore**.

**Do not carry `-noprompt` into importing certificates downloaded from the internet into production.** When managing real root CAs, verify the fingerprint via an independent channel **before** deciding to add a trust anchor.

### 7.7. Diagram of Four Ways to Read the Same Certificate

```text
                       lab-root.p12
             PrivateKeyEntry + certificate
                          |
                       exportcert
                  /                    \
                 v                      v
          lab-root.pem             lab-root.der
              |                         |
              | printcert               | printcert
              v                         v
         SHA256 = F                 SHA256 = F
              |
              | importcert into lab-trust.p12
              v
         trustedCertEntry
         SHA256 = F
         no private key
```

**F is a newly randomly generated fingerprint each time**, not a constant in documentation. All four places must show the **same F** provided none of the files were altered.

## 8. Java 17+ Program to Independently Verify SHA-256 and Entry Type

`keytool` is the primary tool of this lesson; this supplementary program uses **standard Java SE APIs**, demonstrating that the fingerprint is computed from the DER X.509 certificate rather than inferred arbitrarily from filenames.

It performs:

1. Reads the certificates from PEM and DER via `CertificateFactory`.
2. Compares the decoded DER bytes.
3. Computes `SHA-256(cert.getEncoded())` and checks its length.
4. Verifies self-issued, verifies its signature using its own public key, and checks BasicConstraints/KeyUsage.
5. Checks validity at runtime.
6. Reads `lab-trust.p12` via `KeyStore` and confirms the alias is a trusted certificate entry, not a key entry.
7. Compares the truststore certificate's fingerprint with the PEM file.

**Save as `CertAudit385.java`:**

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.MessageDigest;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.util.HexFormat;

public final class CertAudit385 {
    private static X509Certificate readCertificate(String file) throws Exception {
        try (InputStream in = Files.newInputStream(Path.of(file))) {
            return (X509Certificate) CertificateFactory
                    .getInstance("X.509").generateCertificate(in);
        }
    }

    private static byte[] sha256(X509Certificate cert) throws Exception {
        return MessageDigest.getInstance("SHA-256").digest(cert.getEncoded());
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                    "Usage: java CertAudit385 lab-root.pem lab-root.der lab-trust.p12");
        }
        String password = System.getenv("LAB_CERT_PASS");
        if (password == null) {
            throw new IllegalStateException("LAB_CERT_PASS not set");
        }

        X509Certificate pem = readCertificate(args[0]);
        X509Certificate der = readCertificate(args[1]);
        byte[] fingerprint = sha256(pem);
        String formatted = HexFormat.ofDelimiter(":")
                .withUpperCase().formatHex(fingerprint);

        System.out.println("pemAndDerSameBytes=" +
                MessageDigest.isEqual(pem.getEncoded(), der.getEncoded()));
        System.out.println("sha256Bytes=" + fingerprint.length);
        System.out.println("sha256FingerprintCharacters=" + formatted.length());
        System.out.println("sameFingerprintFromBothFiles=" +
                MessageDigest.isEqual(fingerprint, sha256(der)));
        System.out.println("subjectEqualsIssuer=" +
                pem.getSubjectX500Principal().equals(pem.getIssuerX500Principal()));

        pem.verify(pem.getPublicKey());
        System.out.println("selfSignatureVerifies=true");
        System.out.println("caConstraintPresent=" + (pem.getBasicConstraints() >= 0));
        boolean[] usage = pem.getKeyUsage();
        System.out.println("keyCertSignPermitted=" +
                (usage != null && usage.length > 5 && usage[5]));

        pem.checkValidity();
        System.out.println("validNow=true");

        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(Path.of(args[2]))) {
            store.load(in, password.toCharArray());
        }
        X509Certificate trusted = (X509Certificate) store.getCertificate("labroot");
        System.out.println("trustedCertificateEntry=" +
                store.isCertificateEntry("labroot"));
        System.out.println("truststoreCertMatchesFile=" +
                (trusted != null && MessageDigest.isEqual(
                        fingerprint, sha256(trusted))));
        System.out.println("keyEntryInTruststore=" + store.isKeyEntry("labroot"));
    }
}
```

### 8.1. Compile and Run

Still in `cert-lab`, after running the `keytool` commands in Section 7:

```bash
javac --release 17 -encoding UTF-8 CertAudit385.java
java CertAudit385 lab-root.pem lab-root.der lab-trust.p12
```

With PowerShell, the two commands are similar. `LAB_CERT_PASS` must remain set in the process environment.

### 8.2. Exact Verified Stdout on OpenJDK 24.0.2

```text
pemAndDerSameBytes=true
sha256Bytes=32
sha256FingerprintCharacters=95
sameFingerprintFromBothFiles=true
subjectEqualsIssuer=true
selfSignatureVerifies=true
caConstraintPresent=true
keyCertSignPermitted=true
validNow=true
trustedCertificateEntry=true
truststoreCertMatchesFile=true
keyEntryInTruststore=false
```

**Why not print a specific SHA-256?** The certificate is freshly generated with a random key, so the fingerprint changes on every lab run. The program prints the fingerprint length and equality checks so stdout is reliable without forcing everyone to generate the same key.

### 8.3. Interpreting Each Result Accurately

- `pemAndDerSameBytes=true`: the certificates decoded from PEM/DER yield identical DER bytes.
- `sha256Bytes=32`: a SHA-256 digest is 32 bytes.
- `sha256FingerprintCharacters=95`: formatting 32 hex pairs with 31 `:` separators yields 95 characters.
- `sameFingerprintFromBothFiles=true`: fingerprints from both files match.
- `subjectEqualsIssuer=true`: this is a **self-issued** certificate by DN name.
- `selfSignatureVerifies=true`: verifying the signature with the certificate's own public key succeeded; **does not** prove this CA is trusted by an independent organization.
- `caConstraintPresent=true` and `keyCertSignPermitted=true`: the lab certificate has CA Basic Constraints and certificate-signing KeyUsage.
- `validNow=true`: the lab certificate is not outside its validity period per the runtime clock; **does not** prove the certificate is unrevoked or satisfies every PKIX policy.
- `trustedCertificateEntry=true`: the lab truststore contains a trusted certificate entry.
- `truststoreCertMatchesFile=true`: it is the exact exported certificate.
- `keyEntryInTruststore=false`: the alias in the custom truststore has no private key.

### 8.4. Critical Limitations of the Demo

The program **does not perform** TLS chain verification to a public CA, DNS hostname verification, CRL/OCSP checks, or full `PKIXCertPathValidator` checks. It only verifies a few specific properties of a **self-signed lab certificate** and the consistency of its copies.

A certificate can pass every assertion in the demo without **being a trusted public CA at all**. That is precisely why an independent fingerprint verification channel and trust policy are needed.

The program uses `java.security.cert.X509Certificate`, `CertificateFactory`, `MessageDigest`, `KeyStore`, and `HexFormat`—public APIs still supported in Java 17+.

## 9. Inspecting a TLS Server's Certificate with `-sslserver`

`keytool` provides:

```bash
keytool -printcert -sslserver example.com:443
```

This command **requires network connectivity** and can fail due to proxy, DNS, firewall, TLS negotiation, or server configuration. It reads certificate/chain info presented by the server. **Never use this command as complete TLS trust validation for an application.**

### 9.1. Why Can't an Arbitrary Server Fingerprint Serve as Proof of Trust?

If you reach the server through an intercepted connection (for example, an unacknowledged TLS proxy), you may see the certificate presented by the proxy. The fingerprint then hashes the **observed** certificate, not necessarily the expected one.

Independently verify:

1. Exact hostname and port you intend to check.
2. Whether a legitimate proxy/SSL inspection exists in the infrastructure.
3. Which certificates the server presents and whether an intermediate is missing.
4. What expected fingerprint the owner published through a trusted channel.
5. What **the application's own** truststore/`SSLContext` is.
6. Whether a **real** TLS connection passes hostname, chain, and policy checks.

`keytool -printcert -sslserver` helps with diagnosis, yet **does not** replace `HttpsURLConnection`/an HTTP client using properly configured JSSE.

### 9.2. Do Not Rely Only on Leaf Fingerprints When Servers Rotate

Leaf certificates can be renewed and replaced periodically while the root/intermediate CA stays the same. If a monitoring process demands a **fixed leaf fingerprint** without a rotation plan, it can cause outages when a valid certificate renewal occurs.

Conversely, a **CA root fingerprint** can also change due to root/trust anchor update programs. Choose what to pin/compare based on threat model and governance policy; do not blindly pin every certificate forever.

## 10. Reading a Certificate Chain and Distinguishing "Issuer" from "Trusted"

Suppose `-printcert` shows:

```text
Owner: CN=api.example.test
Issuer: CN=Example Intermediate CA
```

This only states the **issuer DN** claimed by the leaf. To determine a valid chain, you need:

- the appropriate issuer public key certificate;
- signature verification of the leaf using the issuer public key;
- `BasicConstraints`/`KeyUsage`/`pathLen` validation of intermediate CAs;
- verification of every link up to an application-accepted **trust anchor**;
- validity period and algorithm policy checks;
- hostname/SAN verification when used for a TLS server;
- revocation checks per configured policy.

**Do not read** "`Issuer` looks like a major CA" as "the certificate was signed by a trusted CA and verified."

### 10.1. Self-Signed Root vs. Trust Anchor

Public root CAs are typically self-signed. However, a trust anchor is **defined by trust configuration policy**, not solely by a certificate having `Subject=Issuer`.

A lab-generated self-signed certificate can pass `pem.verify(pem.getPublicKey())` without being trusted by the default JDK. When we imported it into `lab-trust.p12`, we made a **local trust decision for a dedicated truststore**, without turning the certificate into a public root accepted by every browser/JDK.

### 10.2. What Does `trustedCertEntry` Mean?

It is an **entry held by a truststore**. If a program uses that truststore under policy, the certificate can act as a trust anchor. It **does not** mean that certificate exists in every Java truststore, nor prove the issuing CA keeps its private key secure.

### 10.3. Cross-Signing Cases

An intermediate/root CA may have multiple certificate versions using the same public key yet signed by different issuers or carrying different extensions/validity periods. **Different certificate fingerprints** do not necessarily mean different public keys.

When comparing, know whether you are checking:

- the exact **certificate DER**;
- the SPKI public key;
- subject/issuer;
- accepted trust anchor;
- the chain actually used by the server/app.

Do not jump to assuming a fingerprint mismatch is definitely an attack: first verify whether you are comparing the same certificate type/chain and issuance; however, **never ignore a mismatch** when you already have an independent expected fingerprint.

## 11. Why Java May Report `PKIX path building failed`

Common example:

```text
sun.security.provider.certpath.SunCertPathBuilderException:
    unable to find valid certification path to requested target
```

This is an **example message type**, not a fixed lab output. It may relate to:

- the server failing to send all required intermediate certificates;
- the needed root/intermediate CA missing from the **truststore used by the application**;
- the application running on a different JDK image than the JDK you just ran `keytool -list -cacerts` on;
- `javax.net.ssl.trustStore` pointing to a wrong or modified file;
- algorithm constraints/CA distrust policy rejecting the chain;
- the certificate failing validity/chain/path constraints.

**Do not solve this by importing every leaf certificate into global `cacerts`.** Doing so can unintentionally expand trust and mask server configuration errors.

### 11.1. A Responsible Diagnostic Workflow

1. Identify the exact process/JDK and `java.home` of the application.
2. Identify the truststore **actually** used by JSSE/`SSLContext`.
3. Inspect the server's chain with `keytool -printcert -sslserver` (and other TLS tools when needed).
4. Inspect a CA certificate file with `-printcert -file`.
5. Compare the **SHA-256 fingerprint** with a verified independent source.
6. Run `-list -v -cacerts -alias ...` or check the custom truststore to verify the right trust anchor.
7. Check validity, SAN, chain, KeyUsage/EKU, algorithm constraints, and revocation policy.
8. Fix the exact gap: have the server supply the intermediate, fix truststore configuration, or manage the CA through approved procedures.
9. Re-run a **real verified TLS connection** from the application itself.
10. Document changes for review when CA roots or server certificates rotate.

### 11.2. Do Not Disable TLS Verification

Never use a `TrustManager` that "trusts all certificates" or a `HostnameVerifier` returning `true` unconditionally as a "solution" for PKIX errors. That strips TLS's protection and opens the path to man-in-the-middle attacks.

`keytool` is a tool to **identify the right certificate/configuration**, not an excuse to disable checks.

## 12. SHA-256 Fingerprints and Fields to Record in an Audit Log

When an operations team needs to verify a root CA before adding it to a truststore, a minimal record might include:

| Field | Example value type | Purpose |
| --- | --- | --- |
| Source file | `partner-root.pem` | Where was the certificate received from? |
| Independent fingerprint channel | Verified CA website/docs | Who published the expected value? |
| Certificate SHA-256 | 32-byte digest as colon-separated hex | Matches exact DER certificate |
| Subject DN | `CN=...` | Presented identity |
| Issuer DN | `CN=...` | Claimed issuer |
| Serial number | Hex number | Distinguishes issuance |
| Not Before / Not After | Validity dates | Checks whether still valid in time |
| BasicConstraints | `CA:true/false` | Permitted as CA per extension? |
| KeyUsage | `keyCertSign` or `digitalSignature` | Fits certificate-signing/TLS role? |
| Signature algorithm/public key | E.g., `SHA256withRSA` / RSA 3072 | Violates any policy? |
| Alias and entry type | `labroot`/`trustedCertEntry` | How is it stored? |
| Runtime truststore | JDK `cacerts` or `app-trust.p12` | Which store does the app actually rely on? |
| JDK vendor/build | Running JDK | CA defaults/policies per version |
| Approval/review | Approver + timestamp | Trust anchor governance |

**Never record private keys or keystore passwords in a certificate-inspection audit log.** Certificates are public information; private keys are secrets requiring separate protection.

### 12.1. Do Not Match Fingerprints While Ignoring Everything Else

Two certificates with different SHA-256 hashes are **two distinct DER certificates** with overwhelming probability. Yet a certificate matching the expected fingerprint must still be used **for its intended purpose**. For example, a test root CA should not casually become a trust anchor for production connections.

### 12.2. Expiration, Weak Algorithms, Distrust

The JDK includes security properties such as `jdk.certpath.disabledAlgorithms` and mechanisms to restrict trust in certain CAs by release/policy. A certificate's **presence** in `cacerts` does not mean the application will accept every chain containing it at all times.

Do not use `-printcert` as complete proof of **OCSP/CRL revocation status**. Revocation checking in Java depends on API/configuration and policy; verify separately if required.

## 13. Common Mistakes

**Mistake 1 — "The certificate has `Owner=Trusted Root`, so it is trustworthy."**  
False. Subject/Owner is metadata; trust requires an independent decision and fingerprint verification.

**Mistake 2 — "`Subject=Issuer` means this is a publicly trusted root CA."**  
False. Anyone can generate a self-signed certificate.

**Mistake 3 — "Matching the fingerprint on the same download page is safe."**  
Insufficient. Both on the page could be replaced; an independent verification channel is required.

**Mistake 4 — "SHA1 and SHA256 offer equal security strength for new decisions."**  
False. Use SHA-256 to compare certificate identity per current policy.

**Mistake 5 — "Signature algorithm SHA256withRSA is the SHA256 certificate fingerprint."**  
False. One describes the X.509 signature; the other hashes the entire DER certificate.

**Mistake 6 — "The keystore alias is the certificate's DNS hostname."**  
False. Alias is an entry label, separate from subject/SAN/fingerprint.

**Mistake 7 — "Listing `-list -cacerts` on a laptop means the server uses the same `cacerts`."**  
Uncertain. JDK vendor/build, container image, and truststore overrides may differ.

**Mistake 8 — "Because `cacerts` has the root, the TLS server is always valid."**  
False. Chain, SAN, EKU, validity, revocation/policies, and the app's truststore selection still matter.

**Mistake 9 — "`keytool -printcert -file` automatically validates a safe CA chain."**  
False. It is mainly a display command, not a substitute for PKIX validation.

**Mistake 10 — "PEM and DER of the same certificate must be byte-identical files."**  
False. File encodings differ; the parsed certificate DER bytes match.

**Mistake 11 — "A `.p12` file holds only public certificates."**  
False. It can hold private keys, secret keys, or trusted certificate entries.

**Mistake 12 — "`-exportcert` and exporting the keystore are the same operation."**  
False. `-exportcert` exports a public certificate; copying/sharing the keystore file can leak private keys.

**Mistake 13 — "Having only the leaf certificate is enough to know the full chain."**  
No. You need the matching issuer/intermediate/trust anchor and validation policy.

**Mistake 14 — "Adding the certificate to global `cacerts` fixes all TLS errors."**  
False. Expanding trust requires verification and approval; fixing the true root cause is better.

**Mistake 15 — "`-noprompt` is safe to auto-import any CA."**  
False. This option skips interaction and can bypass the chance to spot a suspicious certificate.

**Mistake 16 — "Checking SHA-256 verifies the server's hostname."**  
False. Fingerprint identity is not hostname verification.

**Mistake 17 — "Root CAs added by JEP 319 will stay forever in every JDK."**  
False. Truststores and security policies continue updating after Java 10.

**Mistake 18 — "A lab certificate has a valid signature, meaning the internet trusts it too."**  
False. It is only self-signed/self-verifiable; trust anchors are decided by applications.

**Mistake 19 — "The password `changeit` is a production secret safe to hardcode."**  
False. It is a historical default, not a substitute for secret/truststore management.

**Mistake 20 — "A leaf fingerprint that never changes is always safer."**  
Not necessarily. Leaf certificate rotation is normal; pinning requires a proper strategy and rollout capability.

## 14. Self-Check Questions

**Question 1.** Does `keytool -printcert -file root.pem` require a keystore password?  
**Answer:** No, because it reads a public certificate file directly.

**Question 2.** Which command lists the JDK's root CA entries?  
**Answer:** `keytool -list -cacerts`, using `-v` and `-alias` for details when needed.

**Question 3.** Can `-cacerts` and `-keystore custom.p12` be used simultaneously?  
**Answer:** No. Pick one explicit keystore source.

**Question 4.** Which commands display the SHA-256 fingerprint?  
**Answer:** `keytool -printcert -file cert.pem` or `keytool -list -v -keystore store.p12 -alias name`.

**Question 5.** Why do certificate fingerprints of PEM and DER match?  
**Answer:** When both files represent the same certificate, the decoded DER bytes are identical.

**Question 6.** How many bytes is a SHA-256 certificate fingerprint?  
**Answer:** 32 bytes, equivalent to 64 hex characters or 95 characters with `:` separators.

**Question 7.** Is a certificate fingerprint the hash of the SPKI public key?  
**Answer:** No; the two hashes take different input data.

**Question 8.** Is a self-signed root enough for every Java runtime to trust it?  
**Answer:** No. The root must be configured as a trust anchor under policy, and the chain must be valid.

**Question 9.** Does `trustedCertEntry` contain a private key?  
**Answer:** No; it is a certificate entry, distinct from `PrivateKeyEntry`.

**Question 10.** What does `-exportcert -rfc` output?  
**Answer:** A public certificate in PEM format, not a private key.

**Question 11.** If `keytool -printcert -sslserver` displays a certificate, has the TLS app authenticated the hostname?  
**Answer:** Not yet; that command primarily fetches/displays data for inspection.

**Question 12.** Why is `Not After` not yet passed insufficient to prove a certificate is valid?  
**Answer:** There are also chain/trust, algorithm policy, SAN/hostname, usage, and revocation policy.

**Question 13.** If an app uses a custom `javax.net.ssl.trustStore`, is checking `-cacerts` alone enough?  
**Answer:** No. You must inspect the truststore the application actually selects.

**Question 14.** Can `keytool -list -v` and `-list -rfc` be combined?  
**Answer:** No; `keytool` documentation states `-v` and `-rfc` are mutually exclusive with `-list`.

**Question 15.** What is the safe way to import a real CA?  
**Answer:** Verify the fingerprint via an independent source, evaluate trust scope/policy, obtain approval, import into the appropriate truststore, and test real TLS.

**Question 16.** What causes two certificates with the same public key to have different fingerprints?  
**Answer:** They can differ in serial number, issuer, validity period, extensions, or DER signature.

**Question 17.** Why does the lab not have a fixed SHA-256 to copy?  
**Answer:** Each time a new keypair/certificate is generated, the DER certificate changes randomly; only the PEM/DER/truststore copies from the same run must match.

**Question 18.** Which JEP relates to integrating the root CA certificate set into JDK 10?  
**Answer:** **JEP 319 — Root Certificates**.

**Question 19.** How do you prove the test truststore does not carry the CA's private key?  
**Answer:** `keytool -list -v` reports entry type `trustedCertEntry`; the program also verifies `isKeyEntry("labroot") == false`.

**Question 20.** Should you disable hostname verification to bypass a PKIX error?  
**Answer:** No. Identify and fix the exact chain/trust/hostname error.

## 15. Quick Operational Checklist

- Identify the **exact JDK/`keytool` of the application**, do not mistakenly use the host's JDK.
- Identify the **exact certificate file/alias/truststore**, distinguishing root, intermediate, and leaf.
- Run `keytool -printcert -v -file` or `keytool -list -v ...`.
- Record the **SHA-256 certificate fingerprint** and compare it with an **independent, verified** source.
- Confirm entry type `trustedCertEntry`/`PrivateKeyEntry`; never expose private keys.
- Check `Subject`, `Issuer`, serial, validity period, BasicConstraints, KeyUsage/EKU.
- For TLS servers, verify SAN/hostname, chain, trust anchor, and revocation/algorithm policies.
- Inspect the `cacerts` or custom truststore configuration **actually used by the runtime**.
- Avoid adding roots to global `cacerts` without approval and clear justification.
- Use `-noprompt` only in automation that has already verified the certificate/trust decision.
- Never place real passwords in shell history/CI logs; use secrets management.
- After root/truststore changes, re-run **real verified TLS connections** from the application.
- Plan for root CA updates, certificate rotation, and JDK security updates.

## 16. Takeaways

1. **Java 10/JEP 319** introduced a default root CA set into appropriate OpenJDK builds; truststores and policies continue evolving in newer JDKs.
2. **`keytool -printcert -file`** reads PEM/DER and displays the **SHA-256 certificate fingerprint** without needing a private key.
3. **`keytool -list -cacerts`** inspects the JDK root truststore; for custom truststores use `-keystore`/`-alias`.
4. **SHA-256 fingerprint = SHA-256 of the DER certificate**, not an SPKI pin, serial number, or signature algorithm name.
5. Comparing fingerprints is trustworthy only with an **expected fingerprint from an independent source**.
6. **Self-signed ≠ trusted.** Manage trust anchors and verify CA extensions and PKIX chains per policy.
7. **`trustedCertEntry` differs from `PrivateKeyEntry`**; PEM/DER certificate files hold no private key, whereas PKCS#12 keystores may.
8. `keytool` helps inspect certificates, yet **does not replace full TLS chain, hostname, EKU, and revocation validation**.
9. **Never fix `cacerts` by blindly importing leaves/roots**, and never skip TLS verification to bypass errors.
10. Generating a simulated root in a lab with Java 17+ gives consistent test results without **touching system root certificates**.

## Still-Applicable Official References

- OpenJDK **JEP 319 — Root Certificates**, implemented in Java 10: https://openjdk.org/jeps/319
- Oracle **Java SE 26 — The keytool Command** (`-list`, `-printcert`, `-exportcert`, `-importcert`, `-cacerts`, `-storepass:env`): https://docs.oracle.com/en/java/javase/26/docs/specs/man/keytool.html
- Oracle **Java SE 24 — The keytool Command**, compatible with current inspection syntax: https://docs.oracle.com/en/java/javase/24/docs/specs/man/keytool.html
- Oracle **Java SE 10 — keytool**, context on Java 10 syntax and root certificates: https://docs.oracle.com/javase/10/tools/keytool.htm
- OpenJDK **JDK 10 Release Notes — JEP 319**: https://www.oracle.com/java/technologies/javase/10all-relnotes.html
- Java SE **`X509Certificate`** API: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/X509Certificate.html
- Java SE **`KeyStore`** API: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/KeyStore.html
- Java SE **`CertificateFactory`** API: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/CertificateFactory.html
- Java SE **`MessageDigest`** API: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/MessageDigest.html
- Java SE **`HexFormat`** API (Java 17+): https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/HexFormat.html
- Oracle **Java PKI/CertPath APIs**, `CertPathValidator`/`PKIXParameters`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/CertPathValidator.html
