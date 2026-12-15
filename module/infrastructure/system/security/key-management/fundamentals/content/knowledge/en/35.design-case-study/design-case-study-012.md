# Designing Java KeyStore Deployment

This case study designs a Java KeyStore deployment for a production Java service providing HTTPS, authenticating internal clients with mutual TLS (mTLS), and verifying certificates of partner services. The design covers where private keys are generated and stored, how keystores are provisioned, how the application loads keys, how truststores are managed, container deployment, rotation workflows, and failure testing.

The objective is keeping private keys inside an approved protection boundary, delivering the right identity to the right workload, deploying replaceable certificates safely, and maintaining availability as keys or certificates expire. Java KeyStore is an API and storage format; using KeyStore does not automatically guarantee keys are protected. Actual security depends on keystore type, provider, password distribution, file permissions, KMS/HSM, TLS configuration, and operational procedures.

This lesson sits in the **Design Case Study** chapter of **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**. It connects symmetric and asymmetric cryptography, digital signatures, certificates/PKI, KMS/HSM, envelope encryption, access control, backups, rotation, auditing, and the risks of mismanaging keys.

## 1. System Context

Suppose the organization operates a Java service named `orders-api`. The service terminates HTTPS from external clients, calls internal services over mTLS, and connects to a payment partner operating a private CA.

Key requirements:

- The server must present a TLS certificate matching the hostname clients connect to.
- Certain internal endpoints accept only clients carrying certificates issued by the internal CA.
- Outbound connections must verify the partner's certificate chain.
- Server private keys must be protected and kept out of source code and container images.
- Each environment has its own identities and trust configurations.
- Certificates can rotate without rebuilding images.
- Audits must identify which certificate/key version is currently deployed.
- Must allow upgrading to HSMs for higher-criticality keys.

This is a sample service. In real applications, exact numbers of keystores, truststores, aliases, CAs, and consumers come from your organization's inventory and architecture.

## 2. Distinguishing KeyStore, TrustStore, and Secret Store

Three concepts frequently confused:

| Component | Contents | Role |
|---|---|---|
| KeyStore | May hold private keys, certificate chains, and trusted certificate entries | Provides identity/key entries to the application |
| TrustStore | Typically holds trusted certificates or trust anchors | Defines which CAs/certificates the application trusts |
| Secret Store | Stores passwords, tokens, PINs, or secrets used to unlock keystores/connect to backends | Distributes sensitive credentials and configuration |

A single KeyStore can hold multiple entry types. A `PrivateKeyEntry` pairs a private key with its certificate chain; a `TrustedCertificateEntry` holds a trusted public certificate. A TrustStore is a KeyStore used for trust verification, not a separate cryptographic file format.

The password unlocking a PKCS#12 file is not the private key. It protects the container contents per the format/provider mechanism; a weak password or one stored beside the file substantially undermines protection.

## 3. Choosing the KeyStore Type

Common options:

| Type | Characteristics | When to Consider |
|---|---|---|
| PKCS#12 | Standardized format supporting private keys and certificates; broadly supported in Java | Practical default for most file-based deployments |
| JKS | Legacy Java keystore format | Retain only for legacy compatibility or specific justification |
| PKCS#11 | Connects Java to cryptographic tokens/HSMs via a provider | When private keys must remain inside an HSM/token |
| Provider-specific keystore | Tied to a cloud vendor or platform | When platform features are required; verify portability and support |

For new file-based deployments, select PKCS#12 and declare the type explicitly in configuration. Never rely on the runtime's default keystore type because defaults vary across JDK versions and environments.

When using an HSM, a `PKCS11` KeyStore typically represents handles/objects on the token. Private keys may be non-exportable; the application instructs the provider to run signing or TLS operations directly inside the HSM. Never assume every provider shares identical alias, mechanism, or `KeyManagerFactory` semantics.

## 4. Designing Identity and Trust Boundaries

Separate four zones clearly:

1. **PKI/issuance:** generate key pairs, generate CSRs, approve, and issue certificates.
2. **Key protection:** keep private keys in an HSM or protected keystore.
3. **Deployment:** distribute keystores/certificates to the right workloads and environments.
4. **Runtime:** Java loads key/trust material and uses it via JCA/JSSE.

~~~mermaid
flowchart TD
    A["PKI / Certificate Authority"] --> B["Issue server certificate"]
    C["HSM or controlled key generation"] --> D["Private key + certificate chain"]
    B --> D
    D --> E["Protected deployment secret"]
    F["Secret manager / CSI integration"] --> E
    E --> G["Java workload"]
    H["Trust bundle from approved CA"] --> G
    G --> I["JSSE SSLContext"]
    I --> J["HTTPS / mTLS"]
    K["Audit and monitoring"] --> E
    K --> G
~~~

Private keys need not pass through the PKI after CSR creation if key pairs are generated in an HSM. The CA receives only the CSR and returns the certificate. With file-based PKCS#12, private keys can be generated in a controlled pipeline and packaged into a keystore; both the file and password must be distributed through controlled channels.

## 5. Deciding Between File-Based and HSM-Backed

Not every Java service requires an HSM. Choose the backend based on protection requirements, threat model, performance, and operational capacity.

| Criterion | File-Based PKCS#12 | HSM / PKCS#11 |
|---|---|---|
| Private key location | Protected file on filesystem/secret volume | Object inside HSM/token |
| Exportability | Extractable if entry/provider allows and password is known | Often configurable as non-extractable |
| Deployment | Distributes file and password | Configures provider, token sessions, and HSM permissions |
| Availability | Depends on volumes, secret delivery, and process | Depends on HSM cluster/sessions/network |
| Portability | Relatively high | Vendor/provider dependent |
| Auditing | File access and application audits | Capable of device-level operation audits |
| Cost / operations | Lower; requires strong file protection | Higher; requires HSM administration and ceremonies |

Case study decisions:

- Use PKCS#12 for service TLS identities when risk assessments and policies allow file-based keys.
- Use dedicated truststores for internal CAs and partner CAs.
- Use HSM-backed keys for code signing, root/intermediate CAs, or keys requiring strict non-exportability.
- If policy demands non-exportable TLS private keys, replace PKCS#12 files with HSM/PKCS#11 or managed TLS termination offering equivalent protection.

Never claim PKCS#12 is equivalent to an HSM. PKCS#12 is an encryptable container; an HSM is a cryptographic module with hardware protection boundaries and enforcement controls.

## 6. Naming Conventions and Environment Separation

Every key/certificate needs an explicit identity and purpose. Example:

| Environment | Key Alias | Certificate Subject / SAN | Trust Bundle |
|---|---|---|---|
| Development | orders-api-dev | dev-orders.example.internal | Dev CA |
| Staging | orders-api-stg | stg-orders.example.internal | Staging CA |
| Production | orders-api-prod | orders.example.com | Production/internal partner CA |

Never reuse the same private key across development, staging, and production merely to reduce operational effort. Separation bounds blast radius and prevents test certificates from being trusted in production.

An alias is a keystore lookup name, not identity proof. TLS identity is verified via certificate chain, SANs, validity, key usage, and trust policies.

## 7. Generating Key Pairs and Issuing Certificates

Issuance flow for file-based keystores:

1. Owner defines hostname, SANs, key usage, algorithm, key size, and certificate validity.
2. An approved process generates the key pair inside a controlled environment.
3. The private key is protected inside a PKCS#12 keystore.
4. Generate a CSR carrying the public key and required identity attributes.
5. The CA validates the request and issues the certificate and chain.
6. Import the certificate chain into the matching keystore alias.
7. Verify the private key matches the public key inside the certificate.
8. Record in inventory: key ID/alias, certificate serial/fingerprint, owner, and expiry.
9. Distribute the artifact through a secret delivery channel to the target workload.

When keys live in an HSM, generate the key pair inside the token and generate the CSR via the HSM provider. Private keys never leave the HSM; only CSRs/public keys reach the CA.

## 8. Example Using keytool to Inspect and Generate a CSR

The commands below illustrate administrative operations. `keytool` prompts interactively for passwords if omitted from the command line. Never place passwords directly in shell history, scripts, CI logs, or process arguments.

~~~bash
# Create a PKCS#12 keystore and key pair in a controlled provisioning environment.
keytool -genkeypair \
  -alias orders-api-prod \
  -keyalg RSA \
  -keysize 3072 \
  -sigalg SHA256withRSA \
  -validity 90 \
  -dname "CN=orders.example.com, OU=Platform, O=Example" \
  -ext "SAN=dns:orders.example.com,dns:orders" \
  -storetype PKCS12 \
  -keystore orders-api-prod.p12

# Generate a CSR to submit to an approved CA.
keytool -certreq \
  -alias orders-api-prod \
  -file orders-api-prod.csr \
  -storetype PKCS12 \
  -keystore orders-api-prod.p12 \
  -ext "SAN=dns:orders.example.com,dns:orders"

# Inspect metadata and certificate chain after importing.
keytool -list -v \
  -alias orders-api-prod \
  -storetype PKCS12 \
  -keystore orders-api-prod.p12
~~~

The algorithm and key size shown are illustrative profile values. Organizations must select profiles matching current policy and CA/client compatibility. For RSA, check compatibility and signature profiles; ECDSA may fit if all clients/providers support it. Never use self-signed certificates for production trust merely because key generation succeeded.

## 9. Importing Certificate Chains Properly

Once the CA issues a certificate:

- Verify certificate serial, issuer, subject, SANs, validity, and key usage.
- Verify chain builds to the intended trust anchor.
- Verify public key in the certificate matches the private key entry.
- Import the leaf certificate along with intermediate chain into the corresponding alias.
- Prevent importing a certificate from the wrong environment.
- Never replace trust anchors solely from files sent over email/chat.

A private key entry requires an accurately ordered certificate chain per provider expectations. If the chain omits an intermediate, some clients fail path building even with a valid leaf certificate.

## 10. Organizing KeyStores and TrustStores

For `orders-api`, separate files:

- `orders-api-identity.p12`: server private key and certificate chain.
- `orders-api-trust.p12`: internal CAs and partner CAs the application intends to trust.
- Separate client identity if the service must present a different certificate from its server identity.

Benefits:

- Read permissions on the identity keystore can be tighter than on the trust bundle.
- Rotating server certificates does not force modifying truststores.
- Partner CAs can update through a dedicated trust review workflow.
- Reduces risk of the application inadvertently trusting a certificate merely because it sits beside the private key.

Never import every certificate the application encounters into the truststore. Truststores must reflect deliberate trust policies.

## 11. Deployment Configuration Design

Application configuration holds only keystore type, path, alias, and non-secret parameters. Passwords are retrieved from a secret provider at runtime.

~~~yaml
security:
  tls:
    identity:
      type: PKCS12
      path: /var/run/key-material/identity/orders-api-identity.p12
      alias: orders-api-prod
    trust:
      type: PKCS12
      path: /var/run/key-material/trust/orders-api-trust.p12
    protocols:
      - TLSv1.3
      - TLSv1.2
    client-auth: need
~~~

This is conceptual configuration; property names map to your actual framework or application config. Never place store passwords, key passwords, PINs, or tokens in YAML files, Dockerfiles, image layers, or repositories.

If a service requires mTLS only on specific endpoints, configure `client-auth` per listener/route. Never enforce client certificates across an entire ingress serving public endpoints that do not require mTLS.

## 12. Distributing KeyStores to Containers

Never bake PKCS#12 files or passwords into container images. Images contain only application binaries and non-secret configuration.

Deployment pipeline:

1. Build an immutable image containing zero key material.
2. Workload authenticates via workload identity.
3. Secret manager/CSI provider delivers keystore and truststore files to the right workload.
4. Passwords are delivered separately via a secret provider or dedicated secret file mechanism.
5. Mount volumes read-only, readable solely by the required process user.
6. Application validates files/aliases/certificates before passing readiness checks.
7. Audits log secret version, certificate fingerprint, and deployment revision.

When using Kubernetes Secrets, enable encryption at rest on the datastore, restrict RBAC, keep secrets out of manifests/Helm values, and govern cluster backups. For stricter needs, prefer external secret stores/CSI integration paired with workload identity. A secret volume does not turn a file into an HSM-protected key.

## 13. Kubernetes Volume and Security Context Example

The conceptual manifest below assumes secret volumes are populated by an approved mechanism and holds no Secret payloads or passwords:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      containers:
        - name: app
          image: registry.example.com/orders-api:release-digest
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            readOnlyRootFilesystem: true
            allowPrivilegeEscalation: false
          volumeMounts:
            - name: key-material
              mountPath: /var/run/key-material
              readOnly: true
      volumes:
        - name: key-material
          csi:
            driver: secrets-store.csi.k8s.io
            readOnly: true
            volumeAttributes:
              secretProviderClass: orders-api-key-material
~~~

CSI driver and `SecretProviderClass` names are illustrative. Real configurations must verify the provider, node permissions, rotation support, and identity bindings. Mount secrets only into authorized pods; never share volumes across workloads outside the same trust boundary.

## 14. File Permissions and Runtime Users

Keystore files require:

- Ownership by the process user/group or a designated group.
- Minimal read permissions, such as `0400` or `0440` depending on mount mechanics and group access.
- Not writable by the application process.
- Never inside web roots, public temp directories, or image layers.
- Excluded from heap dumps, support bundles, or debug archives.
- Filesystem/volume encryption and access controls.

A read-only container root filesystem does not protect secret volumes if the volume mount has broad permissions. Verify effective UID/GID, `fsGroup`, mounted file modes, and permissions on underlying nodes/storage backends.

## 15. Passwords and Secret Delivery

Passwords protecting PKCS#12 files must be managed as credentials:

- Stored in an approved secret manager or secret delivery system.
- Delivered via short-lived workload identity or separate mounts.
- Never passed on command lines, in logs, exception messages, or environment dumps.
- Never stored alongside keystore files in the same artifact or repository.
- Assigned owner, version, rotation, and auditing.
- Accessible only to workloads needing to open that exact keystore.

Java APIs typically expect `char[]` for passwords. Using `char[]` lets applications overwrite buffers after use, though JVM/provider internal copies cannot be guaranteed erased.

## 16. Java: Loading PKCS#12 and Creating an SSLContext

The example below illustrates loading an identity keystore and truststore from mounted files. `SecretProvider` abstracts secret manager/CSI integration; implementations must avoid logging passwords and return secrets only to authenticated workloads.

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.util.Arrays;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

interface SecretProvider {
    char[] readChars(String secretReference);
}

SSLContext buildSslContext(
        Path identityPath,
        Path trustPath,
        SecretProvider secrets) throws Exception {

    char[] identityPassword =
            secrets.readChars("orders-api/tls/identity-password");
    char[] trustPassword =
            secrets.readChars("orders-api/tls/truststore-password");

    try {
        KeyStore identity = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(identityPath)) {
            identity.load(in, identityPassword);
        }

        KeyStore trust = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(trustPath)) {
            trust.load(in, trustPassword);
        }

        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(identity, identityPassword);

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trust);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(kmf.getKeyManagers(), tmf.getTrustManagers(), null);
        return context;
    } finally {
        Arrays.fill(identityPassword, '\0');
        Arrays.fill(trustPassword, '\0');
    }
}
~~~

This skeleton belongs inside a class with proper exception types and application-specific alias/certificate checks. The example assumes the private key entry password matches the PKCS#12 store password; if a keystore/provider uses a separate entry password, manage and supply that password accurately. Never log passwords or key objects.

`SSLContext` is only part of configuration. Servers/clients must wire the `SSLContext` into HTTP servers, `HttpClient`, or frameworks. For mTLS, verify client certificates are required and `TrustManager` trusts only approved CAs.

## 17. Validating Aliases, Certificates, and Expiry Before Serving Traffic

Readiness checks should verify:

- The identity alias exists.
- The entry is a `PrivateKeyEntry` when the server requires a private key.
- The certificate chain is non-empty with valid issuer and validity dates.
- SANs include expected hostnames.
- Key usage/EKU match TLS server or client authentication.
- Certificate is unexpired with sufficient time remaining before rotation thresholds.
- Truststore contains required CAs and zero out-of-policy trust anchors.
- Provider/backend matches the deployment profile.

Never check merely that the file exists. A PKCS#12 file can parse cleanly yet hold the wrong alias, an expired certificate, or a broken chain. Readiness should fail if mandatory identity validation fails; log only metadata like alias, serial, fingerprint, and expiry.

## 18. TLS Server and mTLS Client Authentication

TLS servers use `KeyManager` to select the private key/certificate chain presented to clients. Clients validate hostname, chain, and validity. Under mTLS, the server requires clients to present certificates; `TrustManager` verifies chains against trust policy.

Checks to enforce:

- SANs match hostnames; never fall back to legacy Common Name when clients enforce SANs.
- Server certificates include EKU `serverAuth` when required by profile.
- Client certificates include EKU `clientAuth` when required by profile.
- Truststores contain only CAs appropriate for trusted peers.
- Never disable hostname verification in outbound clients.
- Never deploy a `TrustManager` accepting all certificates.
- TLS protocols/cipher suites comply with the security baseline.

When holding multiple certificates/aliases, define alias selection and SNI rules explicitly. Never assume the default `KeyManager` selects the right alias across all virtual hosts.

## 19. Separating Server Identity, Client Identity, and Signing Keys

One service may require several key purposes:

| Key | Purpose | Suggested Backend |
|---|---|---|
| Server TLS key | Authenticates `orders-api` to inbound clients | PKCS#12 or HSM per policy |
| Client mTLS key | Authenticates `orders-api` to internal services | Separate keystore per trust boundary |
| Document signing key | Signs vouchers or events | Non-exportable HSM if high criticality |
| Data encryption KEK | Wraps DEKs for stored data | KMS/HSM |
| Trust anchor | Identifies trusted CAs | Managed truststore; holds no private keys |

Never reuse TLS private keys for document signing or encryption solely because key types match. Purpose separation bounds blast radius, supports distinct policies, and enables independent rotation.

## 20. Java Providers and PKCS#11/HSM

When using an HSM, Java applications typically configure a PKCS#11 provider and access keys through `PKCS11` KeyStores or equivalent APIs.

Architecture:

1. HSM administrator provisions partitions/tokens and roles per security domain.
2. Key pairs are generated inside the HSM with non-extractable attributes if required by policy.
3. CA issues certificates from CSRs built over the public keys.
4. Certificate chains are linked to private key objects inside the HSM.
5. Java provider logs into the token using protected workload identities/credentials.
6. `KeyManager` or `Signature` operates via key handles; private key bytes never enter the JVM.
7. HSM audits log operations and principals/sessions per device capability.

Provider configuration, PIN/session lifecycles, allowed mechanisms, failover, and HSM auditing depend on the vendor. Verify compatibility matrices across JDK, provider, HSM firmware, and TLS algorithms. Never fall back automatically to software providers when the HSM is unavailable.

## 21. Zero-Disruption Certificate Rotation

Rotation should create a controlled overlap:

1. Monitor certificate expiry and start renewal ahead of thresholds.
2. Generate a new key pair if policy requires key rotation alongside certificate renewal.
3. Issue a new certificate with proper SANs/EKU/issuer.
4. Package the new version and distribute to the secret store.
5. Verify file, alias, chain, and password via deployment preflight checks.
6. Roll out workloads via rolling updates or supported live reload.
7. Verify real client TLS/mTLS handshakes.
8. Shift traffic completely to the new version.
9. Revoke the old certificate if needed and per PKI policy.
10. Retain old keys/certificates only as long as needed for rollback or compatibility.
11. Dispose of old copies per retention and destruction policies.

Never overwrite a file actively read by a running process unless the application supports safe live reloading. Use versioned secret paths or atomic swaps, then verify processes loaded the new version.

## 22. TrustStore Rotation and CA Rollover

When an internal CA or partner CA changes:

- Add the new trust anchor/intermediate before the partner switches certificates.
- Retain the old trust anchor across an approved overlap window.
- Validate chains for both old and new certificates.
- Update all consumers and deployment regions.
- Monitor handshake failures and certificate paths.
- Remove the old trust anchor once no valid consumers depend on it.
- Record fingerprints, serials, owners, and change records.

Truststore updates can impact many outbound connections. Assess impact and roll out in workload waves; never remove an old CA the moment a new certificate is issued.

## 23. Rollout, Rollback, and Reloading

Rollout strategy depends on TLS material reload support:

- If the framework supports safe `SSLContext` reloading, deploy the new version and swap contexts cleanly.
- If unsupported, use rolling restarts with readiness gates and connection draining.
- Keep enough old replicas during overlap to avoid outages, while bounding overlap duration.
- Monitor handshake successes, certificate fingerprints, and client-auth failures.
- Roll back only to versions still valid and uncompromised/unrevoked.

Rollback must never restore a revoked certificate or suspected-compromised private key. When rotation responds to an incident, prioritize containment and key replacement per incident plan rather than rolling back to an old key.

## 24. KeyStore Backup and Recovery

PKCS#12 backups contain password-protected private keys. Enforce:

- Back up only when permitted by policy.
- Encrypt backup storage and restrict read access.
- Protect passwords separately; never place passwords in the same package.
- Record version, fingerprint, owner, and retention in inventory.
- Enforce immutable retention or appropriate separation of duties.
- Test restores in a controlled environment.
- Delete temporary copies and artifacts upon completion.

When private keys are generated non-exportable inside an HSM, backups must use vendor-supported backup/clone mechanisms. Never export plaintext private keys as a substitute for HSM backup procedures.

## 25. Auditing and Monitoring During Deployment

Record events for:

- Key pair generation, CSR creation, and certificate issuance.
- Creating or updating PKCS#12/truststore artifacts.
- Publishing secret versions and mounting them to workloads.
- Workload identities reading secrets and initializing keystores/providers.
- Loaded certificate fingerprints/serials.
- TLS handshakes and client-auth failures at appropriate metadata granularity.
- Rotation, rollback, revocation, and destruction.
- Changes to truststores, provider configurations, or HSM policies.

Audit events should carry service identity, environment, key alias/ID, certificate fingerprint/serial, secret version, deployment revision, timestamp, and outcome. Never log keystore passwords, PINs, tokens, or private key bytes.

Alert on approaching certificate expiry, out-of-baseline fingerprints, missing aliases, provider changes, secret mount failures, or workloads reading secrets from the wrong environment.

## 26. Threats and Mitigations

| Threat | Impact | Mitigations |
|---|---|---|
| Keystore baked into image/repository | Private keys leaked via registries/source history | External secret delivery, artifact scanning, rotate if leaked |
| Password stored beside keystore | Attacker grabs both and unlocks private key | Separate channels, workload identity, access policies |
| Overly broad file permissions | Other users/processes read keystore | Least privilege, read-only mounts, UID/GID reviews |
| Truststore holds untrusted CAs | Accepts spoofed endpoints | Trust inventory, CA approvals, periodic reviews |
| Wrong certificate SANs | Client hostname verification fails or misbinds trust | SAN validation and handshake tests |
| HSM falls back to software | Private key leaves protection boundary | Fail closed, provider pinning, outage tests |
| Incomplete rotation | Expired certificates or consumers using stale keys | Versioned rollouts, readiness gates, expiry alerts |
| Debug/heap dumps leak secrets | Passwords/keys extracted from memory | Dump access controls, redaction, retention limits |
| Unrestorable backups | Identity loss or inability to recover | Restore drills and key dependency inventory |

## 27. Pre-Production Deployment Testing

Minimum tests:

| Test | Expected Result |
|---|---|
| Load PKCS#12 with right password | Loads cleanly with exact alias |
| Wrong password | Fails clearly without fallback |
| Missing alias | Readiness fails |
| Expired certificate | Deployment blocked or alerted per policy |
| SAN mismatch | TLS hostname verification fails |
| Trust chain missing intermediate | Handshake test catches failure |
| Unapproved CA | `TrustManager` rejects |
| mTLS missing client certificate | mTLS-enforcing endpoint rejects |
| Client certificate wrong EKU/CA | Authentication fails |
| Keystore volume unmounted | Workload fails readiness |
| Password secret missing | Workload fails readiness; logs zero secrets |
| HSM unavailable | Zero out-of-policy fallback |
| New version rotation | Rolling deployment serves new fingerprint |
| Rollback | Restores only valid versions |
| Backup restore | Keystore restores and certificate/key match |

Run tests on the exact JDK, providers, container base images, and runtime users matching production. Local file-based keystore tests do not prove an HSM/PKCS#11 deployment works properly.

## 28. Readiness and Health Checks

Liveness checks only whether the process is alive. Readiness should verify required keystores and trust material are loaded and valid. Avoid calling HSM/KMS excessively from liveness probes, which can amplify load and outages.

Readiness checks can verify:

- `SSLContext` initialized.
- Identity alias holds a valid certificate.
- Certificate meets remaining-lifetime thresholds.
- Truststore loaded.
- Provider matches configuration.
- Secret version and deployment revision are compatible.

Never expose passwords, private keys, sensitive full keystore paths, or tokens in health endpoints. Health responses should return only overall status and a correlation ID.

## 29. Operational Procedures and Ownership

Role separation:

| Role | Responsibilities |
|---|---|
| PKI owner | CA policies, CSR approvals, certificate issuance/revocation |
| Key custodian | Key generation, protection, backups, and destruction |
| Platform team | Secret delivery, mounts, container security, and rollouts |
| Application owner | Java configuration, TLS behavior, and readiness |
| Security team | Crypto baselines, access reviews, audits, and exceptions |
| Incident responder | Containment, emergency rotation, and evidence |

One person must never unilaterally generate, approve, export, and erase evidence for the same sensitive key operation. Break-glass access requires time bounds, scope limits, and auditing.

## 30. Java KeyStore Deployment Checklist

Before deploying a service to production:

- [ ] Server identity, client identity, signing keys, and trust anchors defined.
- [ ] PKCS#12, PKCS#11, or provider selected per threat model.
- [ ] Key pairs generated per procedure and approved algorithm profiles.
- [ ] Certificates have valid SANs, EKU, validity, and chains.
- [ ] KeyStores and TrustStores separated by purpose.
- [ ] Each environment holds distinct keys/certificates.
- [ ] Keystores kept out of source code, images, and public artifacts.
- [ ] Passwords distributed separately via secret providers.
- [ ] Read-only volumes, file permissions, and runtime UID/GID verified.
- [ ] Java explicitly declares keystore types/providers.
- [ ] Hostname verification and mTLS policies tested.
- [ ] No unsafe `TrustManager` or unsafe provider fallbacks.
- [ ] Rotation, CA rollover, rollback, and reloading rehearsed.
- [ ] Backup/restore has evidence and retention.
- [ ] Audits log key alias/ID, certificate fingerprint, and secret version.
- [ ] Zero passwords, PINs, tokens, or key material logged.
- [ ] Readiness detects wrong certificates/aliases/providers.
- [ ] Runbooks exist for KMS/HSM outages and secret delivery failures.

## 31. Checklist for Reviewing a Running Deployment

When auditing an existing deployment:

- [ ] Images and repositories contain zero keystores or passwords.
- [ ] Secret mounts reach only intended workloads and environments.
- [ ] Keystore files have accurate owner/mode and are non-writable by the app.
- [ ] Aliases, certificate serials/fingerprints, and SANs match inventory.
- [ ] Truststores hold zero out-of-policy CAs.
- [ ] JDK/provider/versions match compatibility baselines.
- [ ] Runtime loads the expected keystore path and type.
- [ ] TLS handshakes, hostname verification, and mTLS work properly.
- [ ] No unintended provider fallbacks to software keys.
- [ ] Certificate expiry and rotation status are monitored.
- [ ] Secret accesses and key operations are audited.
- [ ] Backup and restore tests pass.
- [ ] Old keystores, temporary files, and artifacts are disposed of per retention.

Designing a secure Java KeyStore deployment requires aligning keystore type, trust boundaries, secret delivery, file permissions, Java providers, TLS configuration, and operational lifecycles. PKCS#12 fits many file-based deployments when properly protected; HSM/PKCS#11 fits mandates keeping private keys inside cryptographic boundaries. Whichever model is chosen, private keys must have clear owners and purposes, certificates/trust must be validated, passwords must be delivered separately, rotations must include controlled overlap and rollbacks, and audits must prove workloads run only approved identities.
