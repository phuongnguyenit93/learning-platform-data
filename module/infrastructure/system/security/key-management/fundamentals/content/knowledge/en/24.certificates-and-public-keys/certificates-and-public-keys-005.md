# Trust Store

Within the **Certificates and Public Keys** chapter of the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module, this lesson explains trust stores and their role in identity verification using digital certificates. A trust store provides the trust points an application uses to evaluate certificates of servers, users, or other services. Misconfiguring a trust store can cause an application to accept forged certificates, reject legitimate services, or continue trusting a compromised CA.

## 1. What Is a Trust Store?

A **trust store** is a repository of digital certificates or public keys regarded as trusted by an application, operating system, or runtime environment. Trusted entries are typically root CA certificates or trust points directly configured by an organization. They serve as the basis for validating certificate chains presented by a connecting party.

For example, when a Java application makes an HTTPS connection to `api.example.com`, the server sends its certificate and may also send intermediate CA certificates. The application checks this chain to determine whether a valid path can be constructed from the server certificate to a trust anchor present in the trust store. Only if other checks also pass does the application have grounds to accept the certificate.

A trust store usually holds CA certificates, though a trust store can also be configured with self-signed certificates or internal trust points per policy. A trust store is not a list of every certificate an application will accept unconditionally: certificates must still pass checks for signatures, validity, intended usage, hostname, revocation status, and other constraints.

## 2. Trust Store, Keystore, and Trust Anchor

These terms are related but serve distinct roles.

| Concept | Typical Contents | Primary Purpose |
|---|---|---|
| Trust store | Root CA certificates, internal CA certificates, or trust anchors | Defines the trust points used to validate peer certificates |
| Keystore | Private keys along with corresponding certificates and certificate chains; depending on format, may contain multiple entry types | Holds the cryptographic identity of the application or subject itself for signing, decryption, or mutual authentication |
| Trust anchor | Root point at which certificate chain validation is anchored to a trust domain | Serves as the basis for deciding whether a certificate chain leads to a configured trusted source |
| Certificate chain | Server/subject certificate and intermediate CA certificates leading to a trust anchor | Provides the path to verify signatures and issuance relationships among certificates |

In Java, `KeyStore` is both an API and a storage format capable of holding multiple entry types. The name `truststore` describes how an application uses a keystore to obtain trust anchors; it is not a separate file format. A JKS or PKCS#12 file can be used as a trust store or a keystore depending on its contents and configuration.

Do not place an application's private key into a trust store merely because both are called key stores. Private keys must be protected as secrets granting the ability to perform cryptographic operations. A trust store used for verification normally needs only certificates and corresponding public keys.

## 3. How Does a Trust Store Participate in Certificate Verification?

When establishing a TLS connection, the verifier receives the peer's certificate and constructs a certificate path to a matching trust anchor. The verification process typically includes:

1. **Chain building:** identify which CA issued which certificate, locate required intermediate certificates, and connect the path to a trust anchor.
2. **Signature verification:** verify signatures of certificates in the path using the corresponding issuer public keys. The trust anchor is the configured anchor point for verification and does not necessarily need to be checked like an ordinary certificate in the chain.
3. **Validity checking:** confirm the current time falls within the `Not Before` and `Not After` range of the relevant certificates.
4. **CA constraint checking:** confirm CA certificates have appropriate `Basic Constraints`, `Key Usage` allows certificate signing, and path length or name constraints are respected.
5. **Usage purpose checking:** verify `Extended Key Usage` and `Key Usage` of the end-entity certificate match the role, such as TLS server authentication or client authentication.
6. **Policy and revocation status checking:** enforce certificate policies, CRL, or OCSP according to configuration and system requirements.
7. **Peer identity checking:** for HTTPS/TLS servers, verify that the requested hostname or address matches the certificate's Subject Alternative Name (SAN).

The trust store provides trust points for the path-building and validation step. It does not perform all the checks above by itself. In particular, hostname verification is a separate service identity check; a certificate with a valid chain whose SAN does not match the hostname must still be rejected.

```mermaid
flowchart TD
    A[Application receives peer certificate] --> B[Collect intermediate certificates]
    B --> C[Build certificate chain]
    D[Trust store] --> E[Trust anchors]
    C --> F[Validate path to trust anchor]
    E --> F
    F --> G[Verify signatures, validity, and constraints]
    G --> H[Verify purpose, revocation, and hostname]
    H --> I{All checks pass?}
    I -->|Yes| J[Accept certificate and continue TLS]
    I -->|No| K[Reject connection]
```

Some TLS libraries may retrieve intermediate certificates from the server or certificate repositories outside the trust store. That does not mean intermediate certificates automatically become trust anchors. Trust anchors must still be determined by verification policy.

## 4. Trust Stores in Common Environments

Trust stores can belong to an operating system, runtime, browser, or individual application. Each environment may have its own trust anchor source and update mechanism.

| Environment | Common Usage | Things to Note |
|---|---|---|
| Windows | Certificate Store across scopes such as Current User and Local Computer; applications can use Windows certificate APIs | Install certificates into the right store and scope; control modification permissions and Group Policy |
| macOS | System or user Keychain and trust settings | Trust configuration may vary by keychain and device management policies |
| Linux | Distribution-managed CA bundle or certificate directory | Update methods and bundle paths vary by distro; applications may use custom bundles |
| Java | A `KeyStore` supplied via configuration or API, commonly JKS/PKCS#12 | Java runtime may include `cacerts`; applications may load a custom trust store and ignore default config |
| Browsers | Built-in CA list or OS trust store, depending on browser and platform | Do not assume all browsers use the same certificate source |
| Containers | CA bundle installed in the image or mounted from the deployment environment | Old images may contain outdated trust anchors; image and runtime updates must be managed |
| Enterprise apps | Custom trust store containing internal or partner CAs | Requires version management, distribution, access control, and revocation workflows |

An application may use a custom trust store rather than the operating system's trust store. For example, a Java service running in a container might use the JRE's `cacerts` inside the image, a PKCS#12 file mounted by operations, or a trust store loaded directly in source code. When troubleshooting TLS errors, identify the exact trust manager the application is using.

## 5. Trust Store Example in Java

### Listing Certificates in a Trust Store

The following command lists entries in a PKCS#12 trust store:

```bash
keytool -list -v \
  -keystore /etc/my-service/truststore.p12 \
  -storetype PKCS12
```

The output displays alias, entry type, subject, issuer, validity, and fingerprint. Verify the fingerprint via another trusted channel before accepting a new CA.

### Adding a Verified CA Certificate

```bash
keytool -importcert \
  -alias internal-root-ca-2026 \
  -file internal-root-ca.pem \
  -keystore /etc/my-service/truststore.p12 \
  -storetype PKCS12
```

The import command only places the certificate into the store. Before running it, the administrator must verify the issuing source, fingerprint, or hash of the certificate through an independent channel and obtain approval per policy. Do not accept a CA merely because the `keytool` prompt asks whether to trust it.

### Explicitly Loading a Trust Store in Java

The following example creates a `TrustManagerFactory` from a custom trust store:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class TlsTrustConfiguration {
    public static SSLContext create(Path trustStorePath, char[] password)
            throws Exception {
        KeyStore trustStore = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(trustStorePath)) {
            trustStore.load(input, password);
        }

        TrustManagerFactory factory = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        factory.init(trustStore);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, factory.getTrustManagers(), null);
        return context;
    }
}
```

The snippet above configures trust managers for `SSLContext`; it does not replace HTTPS client hostname identity verification requirements. Applications must use an HTTP/TLS client with hostname verification enabled and must not install a verifier that accepts all hostnames. The trust store password must be retrieved from a proper secrets management mechanism, not hardcoded in source code or logs.

Java also supports configuring the default trust store using properties such as `javax.net.ssl.trustStore` and `javax.net.ssl.trustStorePassword`. This affects components using the JSSE default context; libraries that create their own `SSLContext` or `TrustManager` may not use those properties. Verify the application's actual behavior rather than assuming setting system properties will alter every TLS connection.

## 6. Trust Anchors and Certificate Chains

In a hierarchical PKI model, the root CA typically self-signs its own certificate and is distributed as a trust anchor. Intermediate CAs are signed by higher-level CAs, and intermediate CAs issue certificates to servers or users.

Example of a simple chain:

```text
Root CA (trust anchor)
    |
    +-- Intermediate CA
            |
            +-- api.example.com (server certificate)
```

The trust store usually holds the Root CA. The server sends the `api.example.com` certificate along with the Intermediate CA certificate. The verifier validates signatures and constraints along the chain up to the Root CA configured as a trust anchor.

It is not necessary to put every intermediate certificate into the trust store. TLS servers usually need to send all intermediate certificates so clients can build the chain. If an intermediate is missing, some clients may find it in caches or other sources, but applications should not depend on such inconsistent behavior.

A trust anchor can be a root CA certificate or a public key/trusted identity configured directly through a platform mechanism. When trusting an anchor, the organization accepts the scope of certificates that anchor can certify under applicable constraints. Therefore, installing a broadly authorized root CA can significantly expand the set of servers or subjects the application accepts.

## 7. Trust Stores and Other Verification Types

A trust store is part of the verification process, not the sole mechanism.

| Mechanism | Question Answered | Relationship to Trust Store |
|---|---|---|
| Certificate path validation | Is the certificate chain valid and does it lead to an accepted trust anchor? | Uses trust anchors from the trust store |
| Hostname verification | Does the certificate represent the exact hostname the client is connecting to? | A separate step that must run in addition to finding a trust anchor |
| Revocation checking | Has the certificate been revoked? | Typically checked via CRL/OCSP or corresponding status mechanisms |
| Certificate pinning | Does the certificate or public key match a value pinned for the service? | An additional constraint; does not replace full path validation in all designs |
| Mutual TLS (mTLS) | Is the client certificate accepted by the server, and vice versa? | Each side can use its own trust store to verify the peer |
| Application authorization | Is the authenticated identity permitted to perform the action? | Occurs after authentication; the trust store does not determine business permissions |

A certificate can have a valid signature and chain yet still fail to represent the right server. Likewise, a client certificate with a valid chain does not automatically grant a user API access; the application must still check identity and permissions.

## 8. Managing and Updating Trust Stores

A trust store is critical security configuration and must be lifecycle-managed. Changes typically arise when:

- The organization deploys a new internal CA or integrates with a new partner.
- A root CA or intermediate CA is replaced, expires, or migrates to a new algorithm.
- A CA is compromised or declared untrustworthy by an authority.
- An application migrates to a new runtime, container image, or operating system.
- One environment requires a different trust policy than another.

An update process should include:

1. Identify affected applications, environments, and trust stores.
2. Obtain the CA certificate from an official source or authenticated channel.
3. Verify fingerprint, subject, issuer, validity, Basic Constraints, and intended usage.
4. Assess the trust scope the CA will grant to the application.
5. Approve the change and test in a controlled environment.
6. Distribute the trust store as a traceable versioned artifact with write-access control and integrity protection.
7. Roll out in stages, monitor TLS errors, and maintain a proper rollback plan.
8. Record audit logs of added, replaced, or removed certificates.

Do not add every available CA from an uncontrolled source into every application's trust store. Each application should trust only the CAs necessary for its intended connections. A narrow trust scope reduces the likelihood that a compromised CA affects unrelated services.

## 9. Replacing CAs and Transitioning Trust Anchors

When a root CA nears expiration or an organization migrates to a new CA, trust store changes must be coordinated with server and client certificate deployments.

A common transition approach is an overlap period:

1. Distribute the new CA into clients' trust stores before services begin using the new chain.
2. Verify clients have received and trust the new CA.
3. Deploy server certificates issued by the new CA.
4. Monitor legacy clients, offline devices, and integrated systems that have not yet updated.
5. Once no services require the old chain, remove the old CA as planned.

If the old CA is compromised, you cannot by default retain that CA during an overlap window. You must assess the incident, remove the affected trust anchor or apply distrust via an appropriate mechanism, and migrate services to the new chain. Replacing a CA requires an emergency plan because it can disrupt many connections simultaneously.

## 10. Revoking and Removing Untrusted CAs

When a CA is compromised, an organization may need to remove the root or intermediate CA from trust stores, update distrust policies, block specific certificates, or apply appropriate revocation mechanisms. Deleting the CA certificate from a single server does not guarantee all clients will stop trusting that CA.

Remediation steps should include:

- Identify the CA, fingerprint, serial number, chain, and dependent services.
- Determine scope of impact: which certificates were issued by the CA, during what period, and for which systems.
- Update trust stores, certificate denylists, or platform distrust mechanisms per policy.
- Revoke and reissue certificates for affected services.
- Distribute updated configurations to servers, clients, containers, devices, and offline environments.
- Verify clients have stopped accepting the affected chain.
- Retain evidence, deployment timestamps, and un-updated exceptions.

CRLs and OCSP typically check revocation status of end-entity or intermediate certificates under the PKI model. They do not replace trust anchor management. If the root CA itself is no longer trusted, the organization must update trust stores or distrust policies, rather than relying solely on checking the revocation status of server certificates.

## 11. Protecting Trust Stores

While a trust store may not contain private keys, modifying its contents changes which identities the application accepts. An attacker adding an untrusted CA to a trust store can enable man-in-the-middle attacks or certificate spoofing.

Key protective measures include:

- Restrict write permissions on trust stores to authorized administrators.
- Protect files, directories, certificate stores, and update mechanisms against unauthorized modification.
- Distribute trust stores over authenticated channels with independently verified signatures or checksums.
- Manage versions, certificate provenance, fingerprints, and change history.
- Do not place trust store passwords in source code, image layers, or logs.
- Monitor for anomalous modifications, newly added CAs, and removed trust anchors.
- Separate trust stores by environment, tenant, or application group when trust requirements differ.
- Maintain a verified configuration recovery procedure that does not automatically restore distrusted CAs.

Read permissions on a trust store are usually less sensitive than write permissions, yet a list of trusted CAs can still reveal internal structure or connectivity policies. Protect integrity and restrict information disclosure on a need-to-know basis.

## 12. Common Mistakes When Using Trust Stores

- **Empty or misconfigured trust store path:** TLS handshakes fail because no matching trust anchor can be found.
- **Application uses a different trust store than expected:** runtime, container, or library creates a custom `SSLContext` bypassing OS configuration.
- **Missing intermediate certificate:** client cannot build the chain even though the root CA is trusted.
- **Adding the wrong CA:** application accepts a broader trust domain than policy allows.
- **Not verifying fingerprints:** forged certificates or certificates from unverified sources get imported.
- **Skipping hostname verification:** chain is valid, yet connections to the wrong server can still be accepted.
- **Failing to update new CAs:** server certificates switch to a new chain, preventing older clients from connecting.
- **Retaining a compromised CA:** connections may continue trusting certificates issued by that CA.
- **Installing a CA in the wrong scope:** other users or services fail to receive the intended config, or trust scope becomes broader than planned.
- **Treating successful import as completed testing:** the actual application may not be using the newly updated trust store.

## 13. Practical Example: Internal Application Connecting to an Enterprise API

An enterprise has an internal API issued a certificate by a private CA. Java services running in containers need to make HTTPS connections to that API.

A deployment workflow might look like:

1. The PKI team provides the root CA certificate and fingerprint via an authenticated administrative channel.
2. The platform team verifies the fingerprint, validity, and CA attributes, then builds a dedicated PKCS#12 trust store for the service.
3. The trust store is stored as a versioned artifact that only administrators can update.
4. Containers mount the trust store at the configured path; the password is retrieved from a secret manager.
5. The Java service loads the trust store using `TrustManagerFactory` and uses a TLS client with hostname verification enabled.
6. Test connections against a valid certificate, untrusted certificate, expired certificate, and mismatched hostname.
7. When a new CA is rolled out, the new trust store is distributed first; then servers switch to the new chain.
8. Once transition completes, the old CA is removed as planned and instances still using the old version are monitored.

If you only add the new CA while the application still loads the JRE's default trust store, the change may have no effect. If you disable hostname verification to resolve connection errors, the application may accept the wrong server. Verify actual runtime configuration and TLS client behavior in the deployment environment.

## 14. Trust Store Operations Checklist

- [ ] Identify the exact trust store used by the application or runtime.
- [ ] Distinguish the trust store from keystores containing private keys.
- [ ] Define trust anchors and the trust scope of each CA.
- [ ] Verify the fingerprint and provenance of certificates before importing.
- [ ] Verify certificate chain, validity, Basic Constraints, Key Usage, and EKU.
- [ ] Enable hostname verification for TLS server authentication.
- [ ] Define CRL/OCSP mechanisms or appropriate revocation policies.
- [ ] Version and distribute trust stores over authenticated channels.
- [ ] Maintain procedures to add, replace, and remove CAs.
- [ ] Test CA transitions and handling of compromised CAs.
- [ ] Protect write access, maintain audit logs, and monitor changes.
- [ ] Verify backups/rollbacks do not resurrect distrusted trust anchors.

A trust store is the foundation upon which an application decides whether a peer's certificate can be trusted. Effective trust store management requires defining the right trust anchors, thoroughly checking certificate chains and peer identities, protecting modification permissions, and updating or removing CAs throughout their lifecycle. When trust stores are managed with proper controls, applications can verify certificates consistently and reduce the risk of accepting forged identities.
