# TrustedCertificateEntry

`TrustedCertificateEntry` is a Java `KeyStore` entry type used to store a digital certificate that an application or administrator has decided to trust. This entry contains a public certificate—typically a root CA certificate, an intermediate CA certificate, or in some designs a directly trusted end-entity certificate. It contains no private key.

In the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module, `TrustedCertificateEntry` illustrates how an application establishes a trust boundary for public keys and identities. Placing a certificate in a trust store is a security decision: the application may use that certificate as a trust anchor when validating certificate chains. Therefore, certificate provenance, fingerprints, trust scope, store modification permissions, and update workflows must all be controlled.

## 1. What is `TrustedCertificateEntry`?

Java defines `KeyStore.TrustedCertificateEntry` as an entry holding a `Certificate` marked as trusted. With the JKS format, `keytool -importcert` typically creates this entry type when the target alias does not yet exist and the certificate is imported as a standalone trusted certificate.

Entries are identified by an alias, for example:

- `corp-root-ca`: the organization's Root CA certificate.
- `partner-intermediate-ca`: a partner's intermediate CA certificate.
- `legacy-device-01`: an end-entity certificate directly trusted by the application under a special policy.

An alias is just a name to look up the entry. It neither verifies the certificate's provenance nor establishes cryptographic trust. Trust decisions depend on the actual certificate, how the certificate was verified prior to import, and how the application uses the trust store.

A `TrustedCertificateEntry` contains exactly one certificate. If a private key must be stored alongside a certificate chain, the appropriate entry type is `PrivateKeyEntry`. If a symmetric secret key must be stored, a format/provider supporting `SecretKeyEntry` is required; standard JKS implementations do not support this entry type.

## 2. Distinguishing KeyStore entry types

| Entry type | Contents | Has private key? | Common purpose |
|---|---|---|---|
| `PrivateKeyEntry` | Private key and corresponding certificate chain | Yes | Provides identity for TLS or digital signing |
| `TrustedCertificateEntry` | A public certificate marked as trusted | No | Provides trusted certificates for verification |
| `SecretKeyEntry` | A symmetric secret key | Has secret key | Symmetric data encryption/decryption; requires supporting format/provider |

Do not confuse `TrustedCertificateEntry` with a certificate residing in the certificate chain of a `PrivateKeyEntry`. The chain in a `PrivateKeyEntry` describes certificates bound to the public key of that private key entry. A `TrustedCertificateEntry` is a standalone entry that the application can use as trust data.

A trust store typically holds multiple `TrustedCertificateEntry` entries; an identity keystore typically holds one or more `PrivateKeyEntry` entries. Both roles can be stored in the same file, but separating identity keystores from trust stores helps restrict permissions, simplify updates, and reduce the risk of one administrative operation altering both identities and the set of trusted CAs.

## 3. Trusted certificates and trust anchors

A trust anchor is a starting point that the verifier already trusts before beginning certificate path validation. In common PKI setups, the trust anchor is typically a Root CA. The client checks signatures along the certificates in the chain, enforces constraints, and verifies that the path terminates at a configured trust anchor.

A certificate inside a `TrustedCertificateEntry` may be:

- **Root CA certificate:** the most common case. The root CA certificate is distributed through a trusted administrative channel and installed in the trust store.
- **Intermediate CA certificate:** can be configured as a direct trust point in some systems. This changes the path termination point and requires careful evaluation of trust scope.
- **End-entity certificate:** can be directly trusted in certain pinning models or partner integrations. This binds trust to a specific certificate, meaning replacing the certificate may require updating the trust store.

Merely having a `TrustedCertificateEntry` does not mean every certificate issued by that entity is automatically valid in all applications. The trust manager, path-building algorithm, key usage, policies, and runtime configuration govern how the entry is applied. Test with the exact provider and deployment configuration.

Root certificates are typically self-signed, but a self-signed signature does not make a certificate trustworthy. It is trusted because the organization verified and distributed the fingerprint/certificate through a trusted channel and installed it into the trust store. If an attacker can replace the trust store with another file, they can add a rogue CA and cause the application to trust identities issued by that CA.

## 4. How `TrustedCertificateEntry` is used during TLS verification

When a Java application makes a TLS connection, `TrustManagerFactory` can be initialized from a `KeyStore` containing trusted certificates. The trust manager uses this set of certificates as input to validate peer certificates according to the provider's algorithms and policies.

```mermaid
flowchart TD
    A[Application loads truststore] --> B[TrustManagerFactory]
    B --> C[TrustManager]
    D[Server sends leaf and intermediate certificates] --> C
    C --> E{Build path and check policies}
    E -->|Valid and terminates at trust point| F[Accept peer]
    E -->|Signature, validity, usage, or name fails| G[Reject connection]
```

For example, the trust store contains `corp-root-ca`. The server sends its leaf and intermediate certificates. The client verifies the leaf's signature using the intermediate's public key, validates the intermediate certificate along the appropriate path, and checks whether the termination point is accepted by the trust store. For server TLS, the application must also verify the target hostname or IP against the Subject Alternative Name (SAN), validity period, Key Usage, Extended Key Usage, and algorithm policies.

The trust store only supplies trust data for the verification step. It does not automatically guarantee the hostname matches, the certificate is unexpired, the server private key is uncompromised, or revocation status has been checked. Those conditions must be enforced through the application's TLS/PKI configuration.

## 5. Creating a trust store and importing certificates with keytool

`keytool` comes with the JDK and supports importing certificates into a keystore. Before importing, obtain the certificate from an authentic source and verify its fingerprint through an independent channel, such as signed internal documentation, an authenticated admin portal, or direct confirmation from the CA administrator.

### Inspecting the certificate and fingerprint before importing

```bash
keytool -printcert -file corp-root-ca.pem -v
```

Minimum checks:

- Do Subject and Issuer match the expected CA?
- Are the serial number and validity window appropriate?
- Does Basic Constraints indicate `CA:TRUE` if this is a CA?
- Is Key Usage appropriate for a CA role, such as `keyCertSign`?
- Does the SHA-256 fingerprint match the value obtained via an independent channel?

Never confirm an import simply because the filename, alias, or Subject looks right. An attacker can craft a certificate with the same Subject as a real CA but a different public key and fingerprint.

### Creating a JKS trust store by importing a certificate

```bash
keytool -importcert \
  -alias corp-root-ca \
  -file corp-root-ca.pem \
  -keystore truststore.jks \
  -storetype JKS
```

If the file does not exist yet, `keytool` creates a new keystore. The tool prompts for a password and displays certificate details for the operator to confirm. Accept only after cross-checking the fingerprint and certificate source. Never use `-noprompt` in workflows without independent verification and explicit approval.

When the alias does not yet exist, importing a standalone certificate creates a `TrustedCertificateEntry`. If the alias is already a key entry, `keytool -importcert` may interpret it as importing a certificate reply for that key pair; confirm the right alias and intent before running.

### Listing and verifying the entry after import

```bash
keytool -list \
  -keystore truststore.jks \
  -storetype JKS

keytool -list -v \
  -alias corp-root-ca \
  -keystore truststore.jks \
  -storetype JKS
```

The output should show the entry type as `trustedCertEntry`. Recheck Subject, Issuer, serial number, validity period, and fingerprint in the store to confirm the exact certificate was imported.

### Exporting a public certificate for inspection or distribution

```bash
keytool -exportcert -rfc \
  -alias corp-root-ca \
  -file exported-corp-root-ca.pem \
  -keystore truststore.jks \
  -storetype JKS
```

This command exports only the public certificate. You can compare the exported file's fingerprint against the source certificate. Certificates are not secrets, but distribution must ensure integrity and authenticity.

### Deleting a trusted certificate

```bash
keytool -delete \
  -alias old-corp-root-ca \
  -keystore truststore.jks \
  -storetype JKS
```

Deleting an entry from a trust store alters the set of certificates used by applications. Before performing this, identify applications, connections, and certificate chains depending on that CA. If a CA is compromised or distrusted, coordinate updating trust stores across all relevant systems.

## 6. Accessing `TrustedCertificateEntry` with the Java API

The `java.security.KeyStore` API provides methods to check entry types and retrieve certificates:

- `isCertificateEntry(alias)` indicates whether the alias is a certificate entry.
- `getCertificate(alias)` retrieves the certificate associated with the alias.
- `getEntry(alias, null)` can retrieve a `TrustedCertificateEntry` without needing a `ProtectionParameter` for a private key.
- `TrustedCertificateEntry.getTrustedCertificate()` returns the trusted certificate.
- `setCertificateEntry(alias, certificate)` adds or replaces a trusted certificate entry.
- `deleteEntry(alias)` removes an entry.

Example loading JKS, confirming the entry is a trusted certificate, and printing the SHA-256 fingerprint:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.MessageDigest;
import java.security.cert.Certificate;
import java.util.Arrays;

public class ReadTrustedCertificate {
    public static void main(String[] args) throws Exception {
        char[] storePassword = obtainStorePassword();
        try {
            KeyStore trustStore = KeyStore.getInstance("JKS");
            try (InputStream input = Files.newInputStream(
                    Path.of("truststore.jks"))) {
                trustStore.load(input, storePassword);
            }

            String alias = "corp-root-ca";
            if (!trustStore.isCertificateEntry(alias)) {
                throw new IllegalStateException(
                        "Alias is not a trusted certificate entry");
            }

            KeyStore.TrustedCertificateEntry entry =
                    (KeyStore.TrustedCertificateEntry)
                            trustStore.getEntry(alias, null);
            Certificate certificate = entry.getTrustedCertificate();

            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(certificate.getEncoded());
            System.out.println("Alias: " + alias);
            System.out.println("Certificate type: " + certificate.getType());
            System.out.println("SHA-256: " + toHex(digest));
        } finally {
            Arrays.fill(storePassword, '\0');
        }
    }

    private static String toHex(byte[] bytes) {
        StringBuilder result = new StringBuilder(bytes.length * 2);
        for (byte value : bytes) {
            result.append(String.format("%02X", value & 0xff));
        }
        return result.toString();
    }

    private static char[] obtainStorePassword() {
        // Retrieve from a secret manager or controlled secret source.
        throw new UnsupportedOperationException("Configure secret source");
    }
}
```

`obtainStorePassword()` is an integration point with a secret manager, not a place to hardcode passwords. The `char[]` array is cleared after loading the store to reduce secret retention time in memory; this does not guarantee all copies in the JVM have been erased. Certificates are public data and do not require a separate key password. The store password still plays an integrity-checking role according to the keystore mechanism.

### Adding a trusted certificate via API

The following snippet is the body of an update operation, run after `trustStore` has been loaded and the certificate verified. Required imports are `java.io.OutputStream`, `java.nio.file.Files`, and `java.nio.file.Path`.

```java
Certificate certificate = loadAndVerifyCertificate("corp-root-ca.pem");
trustStore.setCertificateEntry("corp-root-ca", certificate);

try (OutputStream output = Files.newOutputStream(
        Path.of("truststore.jks"))) {
    trustStore.store(output, storePassword);
}
```

`loadAndVerifyCertificate` is what the application must implement to read the certificate and verify its provenance, fingerprint, and purpose before adding it to the store. `setCertificateEntry` replaces an existing certificate entry with the same alias; if the alias currently holds an incompatible entry type, the operation may fail. When updating a trust store, write the file safely so applications never read a partially written file.

## 7. Integrating a trust store with TrustManagerFactory

To use a custom trust store in TLS, initialize `TrustManagerFactory` from a `KeyStore` containing `TrustedCertificateEntry` items:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

char[] trustStorePassword = obtainTrustStorePassword();
try {
    KeyStore trustStore = KeyStore.getInstance("JKS");
    try (InputStream input = Files.newInputStream(
            Path.of("truststore.jks"))) {
        trustStore.load(input, trustStorePassword);
    }

    TrustManagerFactory trustManagers = TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm());
    trustManagers.init(trustStore);

    SSLContext sslContext = SSLContext.getInstance("TLS");
    sslContext.init(
            null,
            trustManagers.getTrustManagers(),
            null);
} finally {
    java.util.Arrays.fill(trustStorePassword, '\0');
}
```

This snippet illustrates configuring trust managers for an `SSLContext`; client applications can use this context for TLS connections. On a server, if server identity must be presented, `KeyManager` must also be configured from an identity keystore. In mutual TLS, the server also requires a trust manager to verify client certificates.

The default algorithm of `TrustManagerFactory` and path validation behavior depend on the JDK/provider. If specific PKIX policies are needed, the application must configure and test the corresponding parameters, including algorithm policies, TLS-layer hostname checks, and revocation status. Simply loading a trust store does not mean CRL/OCSP checks are enabled or executed as required by the system.

## 8. Verifying certificates before adding to a trust store

A certificate import workflow should include these steps:

1. **Obtain the certificate from an authentic source.** For example, an internal CA portal, signed configuration repository, or controlled distribution channel.
2. **Verify the fingerprint via an independent channel.** Use the SHA-256 fingerprint and compare it against the value published by the CA administrator over a trusted channel.
3. **Inspect identity and role.** Check Subject, Issuer, SAN, Basic Constraints, Key Usage, EKU, and validity period according to certificate type.
4. **Inspect the issuing chain.** Verify signatures and path to an organizationally accepted CA; check algorithm policies.
5. **Assess trust scope.** Determine whether the certificate needs to be a trust anchor or if a more restricted configuration exists. Never add a global root CA just to fix one connection.
6. **Approve and import.** Record approver, alias, fingerprint, source, purpose, environment, and timestamp.
7. **Verify post-import.** List entries, cross-check fingerprints, and test the application with the exact trust manager/provider.

For example, when integrating with a partner API, first identify the CA the partner uses and its certificate issuance practices. Trusting the partner's root CA may allow the application to accept multiple valid certificates issued by that CA, within other policy constraints. Directly trusting a leaf certificate limits trust to that specific certificate, but requires updates when the partner renews or replaces the certificate. The decision depends on operational requirements and the risk model.

## 9. Risks when managing TrustedCertificateEntry

| Risk | Consequence | Control |
|---|---|---|
| Accidentally importing a spoofed certificate | The application may trust a CA or peer controlled by an attacker | Verify fingerprint and provenance via an independent channel prior to import |
| Adding an overly broad root CA | Many identities issued by that CA may be accepted | Scope trust stores by application, environment, and business boundary |
| Unauthorized modification of the trust store | An attacker can add, replace, or delete trusted certificates | Restrict file permissions, change control, artifact signing/approval, and auditing |
| Expired certificate or compromised CA | Connections may fail or continue trusting improperly if policies are not updated | Monitor validity, revocation/distrust, and trust anchor replacement workflows |
| Deleting an entry currently in use | The application can no longer verify valid peers | Maintain dependency inventory, test, and roll out in phases |
| Unexpectedly using the default trust store | The application trusts a different set of CAs than designed | Explicitly configure trust stores and verify the actual runtime |

Although a trust store may contain only public certificates, its integrity is critical. An attacker does not need to steal an application's private key if they can alter the list of trust anchors used by the application.

## 10. Updating, revoking, and rotating trusted certificates

Trusted certificates must be managed across their lifecycle. A CA may rotate keys, change certificates, expire, be compromised, or be distrusted by the organization. When that happens, trust store updates must be coordinated with the CA, applications, and dependent services.

Typical update workflow:

- Verify the new CA certificate and fingerprint through an independent channel.
- Evaluate the transition between old and new CAs, including old chains, new chains, and client compatibility.
- Import the new certificate under a meaningful alias, inspect contents, and deploy by environment.
- Test connections using the new trust store.
- Remove the old certificate only once dependent services have migrated and policy permits.
- Record the change, approver, timestamp, and test results.

When a CA is compromised or distrusted, prioritize removing trust according to incident response plans. Deleting an alias from a single file does not update copies of the trust store inside container images, hosts, devices, or running processes. Application redeployment, configuration reloads, or process restarts may be necessary for changes to take effect.

## 11. Common errors

| Symptom | Possible cause | Check / Remediation |
|---|---|---|
| `Certificate was added to keystore` yet the application still does not trust it | The application is loading a different trust store or has not reloaded configuration | Check path, store type, alias, and actual runtime |
| `trustedCertEntry` has no private key | This is the expected behavior for this entry type | Use `PrivateKeyEntry` in the identity keystore if a private key is needed |
| `Alias ... already exists` | Alias is already used by an entry | Check the current entry type before updating or pick another alias |
| TLS reports `PKIX path building failed` | No valid path to a trust anchor or missing intermediate | Inspect trust store, server-sent chain, and PKIX policy |
| TLS reports hostname mismatch | SAN does not match the target name | Check hostname and request a certificate with the right SAN |
| Certificate has right Subject but different fingerprint | May be a different or spoofed certificate | Do not import until provenance and fingerprint are verified |
| Connections fail after deleting an entry | A chain depended on the deleted certificate | Restore per approved workflow or deploy a replacement trust anchor after verification |

Never resolve errors by importing every server certificate into the trust store, disabling hostname verification, or installing a `TrustManager` that accepts all certificates. Those approaches defeat peer identity validation.

## 12. Operational checklist

- [ ] Clearly define which application and environment each `TrustedCertificateEntry` serves.
- [ ] Verify certificate source, SHA-256 fingerprint, Subject, Issuer, and validity period before import.
- [ ] Inspect Basic Constraints, Key Usage, EKU, and certificate chain per certificate role.
- [ ] Determine whether the entry is a root, intermediate, or directly trusted leaf; document trust scope.
- [ ] Separate the trust store from the identity keystore when independent permission limits and change lifecycles are needed.
- [ ] Restrict write permissions on trust store files and protect artifacts during distribution.
- [ ] Record alias, fingerprint, approver, reason, and timestamp of import/deletion.
- [ ] Monitor certificate expiration, CA compromise events, and trust policy changes.
- [ ] Test `TrustManagerFactory`, PKIX, hostname, and revocation status in the exact runtime.
- [ ] Maintain procedures to update, replace, and remove trust anchors across all dependent systems.

`TrustedCertificateEntry` stores public certificates chosen by an application as trust data. Safe usage requires verifying provenance and fingerprints prior to import, scoping trust anchors, protecting trust store integrity, and maintaining update workflows when certificates or CA policies change.
