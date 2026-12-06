# Certificate Rotation, Transition Windows, and Configuration Recovery

## 1. Why Is Changing a Certificate in a SOAP System a Risky Change?

In a **Spring Web Services (Spring-WS)** system built **contract-first**, XSD/WSDL guarantees SOAP request/response structure, yet integration continuity also depends on **X.509 certificates, private keys, keystores, truststores, TLS/mTLS, and WS-Security**. A certificate expires; a key may be compromised; a CA changes; a partner swaps servers or upgrades cryptographic policies. If the system only works with **one single certificate** and waits until expiration day to change it, an unsynchronized cutover can break every SOAP call.

Real-world failure scenarios:

- Partner rotates its **HTTPS server certificate** before the application updates its truststore/pinning: the HTTP handshake fails and requests never reach the SOAP endpoint.
- Application rotates its **mTLS client certificate**, yet the partner has not added the new identity to its allowlist: TLS handshake or authorization is rejected.
- SOAP provider swaps its **XML signing key/certificate**; the SOAP client still trusts only the old signer: `wsse:Security` signatures are mathematically valid yet rejected by trust policy.
- SOAP client begins **encrypting the SOAP Body with the provider's new public key**, while the provider does not yet hold the matching private key: `xenc:EncryptedKey` cannot be decrypted.
- The old key is deleted immediately after rollout, while queued SOAP messages remain encrypted for the old public key: backlogged payloads become **unreadable**.
- An application version is rolled back without synchronously restoring certificate aliases, secret versions, WSS4J `Crypto`, HTTP client TLS context, and proxy routes: the old version boots, yet the integration remains broken.

Therefore, **certificate/key rotation** must be treated as a **coordinated security protocol change**, not just swapping a `.p12` file.

### Objectives

After this lesson, you will be able to:

1. Distinguish certificates/keys for HTTPS, mTLS, XML Signature, and XML Encryption.
2. Build an inventory: key alias, thumbprint, issuer, SAN, EKU, `notBefore/notAfter`, trust anchors, partners, and deployment points.
3. Design **transition/overlap windows**: adding trust and decryption capability before switching the sender/signer/encryptor.
4. Execute rotations in phases: **prepare → pre-trust → switch → verify → retire**.
5. Explain why you **sign with one key yet verify with multiple keys**, and **encrypt for one recipient yet temporarily retain multiple private keys to decrypt**.
6. Configure Spring-WS/WSS4J, Java keystores/truststores, and HTTP TLS clients for your running stack version.
7. Design safe rollback and recovery procedures, including when certificates are compromised or expired.
8. Test positive/negative cases, multi-instance certificate rotation, SOAP Faults, and interoperability.
9. Author an operational runbook with monitoring, security owners, change windows, and completion evidence.

**Scope:** this lesson focuses on **certificate/key rotation and recovery in SOAP integrations**. Aliases, filenames, certificate fingerprints, and URLs are illustrative only; never put real keys or real passwords in source code. APIs and reload behavior vary by Spring Boot, Spring-WS, Apache WSS4J, servlet container, and HSM versions—always verify against your BOM and real infrastructure.

## 2. Four Commonly Confused Certificate Flows

A SOAP service may require four kinds of identity/trust across distinct paths:

| Scenario | Who Holds the Private Key? | Who Holds/Trusts the Public Cert? | When Is It Used? |
|---|---|---|---|
| HTTPS server certificate | SOAP provider or gateway/load balancer | SOAP client trusts via CA/PKIX or pinning policy | TLS handshake to endpoint |
| mTLS client certificate | SOAP client | SOAP server/gateway trusts via CA/allowlist/identity policy | TLS handshake authenticating client |
| WS-Security XML Signature | Party **signing** SOAP request/response | Party **receiving** uses signer cert + trust policy to verify | WSS4J sign/verify SOAP message |
| WS-Security XML Encryption | **Recipient** holding private decrypt key | **Sender** uses recipient's public encryption cert | Encrypting/decrypting SOAP parts |

Key differences:

- **Signing:** sender uses **sender's private key**; receiver uses **sender's public key/certificate** to verify.
- **Encryption:** sender uses **receiver's public key/certificate**; receiver uses **receiver's private key** to decrypt.
- **TLS server cert:** caller verifies HTTPS server identity via trust and hostname validation.
- **mTLS client cert:** server authenticates the client at the transport layer, which may differ from the XML signing certificate inside the SOAP Header.

A legacy system may reuse one key pair across multiple purposes, yet that is **not a good default**. Separate TLS, signing, and encryption keys by key usage/EKU, scope, and blast radius wherever policies and partners support it. Never use a `serverAuth` certificate to justify XML signing just because the key material looks similar.

### 2.1. Trust Boundary Diagram

```mermaid
flowchart LR
    A["SOAP consumer"] -->|HTTPS / mTLS| G["Gateway / LB"]
    G -->|HTTPS / mTLS| B["Spring-WS provider"]
    A -.->|SOAP message: XML Signature, XML Encryption| B
    A --> AS["Client TLS keystore"]
    A --> AT["Trust CA/provider"]
    A --> AX["Signing private key"]
    A --> AE["Provider encryption public cert"]
    B --> BT["Server TLS keystore"]
    B --> BV["Trusted signer certs/CA"]
    B --> BD["Decryption private key"]
    B --> BA["Authorization"]
```

A gateway may **terminate TLS**, meaning the certificate presented at the outer edge is not necessarily configured on the Spring-WS servlet. Meanwhile, **WS-Security operates at the SOAP message level** and may be validated by the provider/WSS4J behind the gateway. Before rotating anything, verify **where each certificate lives and which path uses it**.

### 2.2. Do Not Equate a Certificate with a Private Key

A `.crt`/`.cer` file usually contains only a **public certificate**. A `.p12`/`.pfx` file can hold a private key, certificate chain, and other entries depending on creation. `.jks` is Java's traditional keystore format. PEM files may contain a certificate, chain, or key and must be inspected carefully.

- Adding a new certificate to a truststore **does not give you** a private key to sign or decrypt.
- Installing a new private key in a keystore **does not mean** the partner already trusts the corresponding certificate.
- A new certificate with the same Subject CN is **not** the same key or the same partner-authorized identity.
- An unexpired certificate is **not guaranteed** to satisfy domain, EKU, key usage, or revocation policies.

## 3. Rotation Happens for More Reasons Than Expiration

Common rotation triggers:

1. **Approaching expiration:** `notAfter` is nearing its end date.
2. **Proactive key rotation:** limiting private key lifetime or upgrading algorithms/key sizes.
3. **Suspected key compromise:** private key or keystore password may have been exposed.
4. **CA change:** old CA expiring or revoked, switching trust chains.
5. **Hostname/endpoint change:** TLS certificate SAN needs updating.
6. **Partner identity change:** new service account, tenant, pinning, or issuer policy.
7. **Security profile upgrade:** updating XML Signature, encryption key-transport algorithms, or WS-SecurityPolicy.
8. **Infrastructure migration:** moving SOAP endpoints behind a gateway, service mesh, HSM/KMS, or cloud LB.
9. **Mandatory revocation:** cert revoked or weak key/algorithm banned by policy.
10. **Recovery drills:** verifying recoverability even if keystores are corrupted or lost.

Do not use one single runbook for every trigger. For **routine rotation**, overlap prevents downtime. For **compromise**, keeping an exposed key/cert active during overlap may be unacceptable; prioritize revocation, isolation, and incident response per policy even if controlled downtime is required.

### 3.1. Two Risks to Manage Separately

- **Availability:** can the application and partners keep calling SOAP while certificates change?
- **Security:** does accepting both old and new extend the window of an exposed, weak, or revoked certificate?

Transition designs must balance both, with an explicit *end of overlap* and proof that all parties have migrated.

## 4. Inventory and Ownership Before Making Changes

Before generating new keys/certificates, know everything depending on the current certificate. Example inventory table:

| Field | Illustrative Example | Meaning |
|---|---|---|
| Partner/Service | `OrderPartner-A` | Integration partner |
| Contract/endpoint | `CancelOrder v1`, `https://partner.example.org/ws` | Affected operation/URL |
| Purpose | `TLS server` / `mTLS client` / `XML sign` / `XML decrypt` | Prevents swapping the wrong type |
| Owner | Platform Security + Integration Team | Approver and executor |
| Deployment point | LB, Spring Boot, WSS4J, sidecar, HSM | Where the key actually runs |
| Key alias | `signing-2026a` | Selector for private key/public cert |
| Certificate serial | X.509 serial | Issuer-scoped certificate ID |
| SHA-256 fingerprint | Recomputed fingerprint | Cross-checked against partner-supplied cert |
| Subject/SAN/Issuer | Host/partner identity | Verifies identity and chain |
| `notBefore/notAfter` | Actual certificate validity | Rotation schedule and alerts |
| Key usage/EKU | `digitalSignature`, `keyEncipherment`, `clientAuth`/`serverAuth`... | Permitted purposes |
| Trust source | CA bundle, pinned certificate | Trust policy |
| Password source | Secret manager/HSM | Never store plaintext in the table |
| Consumers | SOAP clients/providers/reports | Impacted parties |
| Rotation deadline | Ahead of expiry and change freezes | Deployment schedule |
| Rollback artifact | Keystore/truststore/secret version | Synchronized config recovery |

**Never put passwords or private keys into the inventory.** Store only secret *references* (access-controlled secret names/version IDs), certificate fingerprints, and verification metadata.

### 4.1. Fingerprints Do Not Replace Trust Validation

A SHA-256 fingerprint confirms a certificate file matches what was exchanged over an authenticated channel. However, a fingerprint alone does not prove the certificate chain is approved, the hostname is valid, the issuer is trusted, revocation is clean, or the private key is uncompromised.

With certificate pinning, fingerprint/key updates must include **overlap** or pre-deployed pin sets to avoid locking out all SOAP clients.

### 4.2. WSDL and Policy Can Impact Rotation

XSD/WSDL usually defines **SOAP Body and bindings** without carrying private keys. Still, some WSDL/policy metadata, security bootstrap configs, or partner settings **publish certificate identities or policies**.

Check whether:

- WS-SecurityPolicy mandates specific X.509 tokens, signed/encrypted parts, algorithms, or issuers.
- WSDL or policy embeds/references public certs that need updating.
- Partners pin a leaf cert, subject, issuer, serial, or thumbprint in local config.
- Endpoint addresses or SNI change alongside the certificate.
- Generated SOAP clients bundle a truststore inside their artifacts.

Do not alter XSD/WSDL just to "rotate a key" when the message contract is unchanged; however, if published policy/identity metadata changes, version and synchronize it properly.

## 5. Core Rule: The Receiver Must Be Ready Before the Sender Switches

In a routine, non-compromise rotation, the golden rule is:

> **Pre-trust / pre-decrypt first, switch sender second, retire old last.**

### 5.1. For XML Signature

In most systems, the sender **chooses only one active signing key** per message, whereas the receiver can be configured to **trust both old and new signers** during overlap (when policy permits).

```text
Initial:
  Sender signs Old
  Receiver verifies Old

Pre-trust phase:
  Sender signs Old
  Receiver verifies Old + New

Switch phase:
  Sender signs New
  Receiver verifies Old + New

Completion phase:
  Sender signs New
  Receiver verifies New
```

**If the sender switches to New before the receiver trusts New**, WSS4J rejects messages even though the signature is cryptographically valid.

### 5.2. For XML Encryption

The sender **encrypts for the receiver's public key**. During overlap, the receiver must hold **private decryption keys for both Old and New** if messages encrypted under both keys are still in flight.

```text
Initial:
  Sender encrypts for Receiver Old public key
  Receiver decrypts with Old private key

Preparation:
  Receiver installs Old + New private keys
  Sender still encrypts for Old public key

Switch:
  Sender encrypts for New public key
  Receiver can decrypt Old + New messages

Completion:
  Sender encrypts for New
  Receiver removes Old decrypt key only after drain/retention policy
```

Crucial distinction: **signature verification** needs only public certs/trust, whereas **decrypting historical/backlogged messages** requires the old private decryption key. Deleting the old key prematurely without policy-compliant key escrow/retention risks permanent data loss for backlogged messages.

### 5.3. For TLS Server Certificates

The verifier (SOAP client) must trust the new CA/chain/leaf per trust/pinning policy **before** the HTTPS endpoint swaps certificates. During distributed rollouts, load-balancer nodes may serve Old or New certs concurrently; the client must accept both if overlap is permitted.

Each TLS connection is authenticated at handshake time. Existing keep-alive connections **do not automatically re-handshake** when the server swaps certificates. Tests must open **fresh TLS connections** to verify the new cert, not just reuse an existing connection pool.

### 5.4. For mTLS Client Certificates

The SOAP provider/gateway must update its CA/allowlist/identity mapping to accept the **New client certificate** before the client switches its active key alias. During a multi-replica client rollout, replicas may present Old and New simultaneously. The server must accept those exact two identities per policy—**never open wildcard trust** for arbitrary client certs.

## 6. What States Make Up a Transition Window (Overlap)?

A rotation plan can be expressed as a state matrix:

| State | Signing Requests With | Receiver Trusts Signer | Sender Encrypts For | Receiver Holds Decrypt Key | Result |
|---|---|---|---|---|---|
| S0 — initial | Old | Old | Old | Old | Operational |
| S1 — pre-provision | Old | Old + New | Old | Old + New | Operational; ready to switch |
| S2 — rolling switch | Old or New | Old + New | Old or New | Old + New | Operational if both sides support it |
| S3 — stabilized | New | Old + New | New | Old + New | Observe and verify |
| S4 — retired | New | New | New | New* | Operational, Old cleaned up |

Footnote `*`: remove the old decrypt key only when **no messages encrypted with Old remain** in queues, retries, storage, disaster recovery, or retention paths. Some systems must retain the old private key in a **restricted archive store for historical decryption** long after the old signer stops being accepted for new requests.

### 6.1. Illustrative Timeline

```mermaid
gantt
    title Phased X.509 Rotation (Illustrative Model)
    dateFormat YYYY-MM-DD
    axisFormat %d/%m
    section Preparation
    Inventory, verify New :a, 2026-12-01, 4d
    section Receiver
    Pre-trust and install New decrypt key :b, after a, 4d
    section Sender
    Switch active signing/encryption :c, after b, 3d
    section Verification
    Observe and test recovery :d, after c, 5d
    section Completion
    Retire old per policy :e, after d, 2d
```

Dates are **illustrative assumptions**; production timelines must account for `notAfter`, real partner certs, change-approval lead times, pre-expiry buffers, multi-region/replica propagation, and queue drain times.

### 6.2. Never Treat Overlap as Indefinite Acceptance

- Define an explicit start date and **exit criteria** for overlap.
- Restrict trust strictly to the approved old and new certs/trust anchors.
- Alert if the old signer still appears after cutover.
- Once migration is verified, revoke access to the old signing alias and remove old trust from active verification policy on schedule.
- Confirm historical decryption capability before destroying decrypt keys.
- If a compromise is detected, switch immediately to incident response rather than keeping overlap "for availability".

## 7. End-to-End Runbook: prepare → pre-trust → switch → verify → retire

```mermaid
flowchart TD
    A["Inventory and verify New certificate"] --> B["Backup versioned config / secrets"]
    B --> C["Pre-trust New signer/TLS cert"]
    C --> D["Pre-install New decrypt private key"]
    D --> E["Integration test Old/New pairing"]
    E --> F{"Ready to switch?"}
    F -->|No| G["Halt, fix preconditions, do not switch sender"]
    F -->|Yes| H["Switch outbound signing/encryption alias"]
    H --> I["Rolling deploy / drain TLS connections"]
    I --> J{"SOAP + TLS + WSS4J metrics healthy?"}
    J -->|No| K["Rollback per playbook"]
    J -->|Yes| L["Observe overlap + queued messages"]
    L --> M["Retire Old per security policy"]
```

### 7.1. Phase 0 — Approvals, Inventory, Recovery Prep

1. Identify **owners** for SOAP client/server, gateway, certificates, secrets, WSS4J crypto, key management, and partner contacts.
2. Record SHA-256 fingerprint, serial, Subject, SAN, issuer, `notAfter`, key usage/EKU, and current aliases.
3. Capture a full inventory of dependent routes, operations, and partners; review signed/encrypted message policies.
4. Confirm cutover schedule, new cert, trust profile, and acceptance tests with the partner.
5. Build **versioned immutable artifacts**: new keystore/truststore, config commit/secret version references, and rollback revision.
6. Back up old keys/configs **per security policy** (encrypted, least privilege); never copy private keys into chat, logs, or unmanaged machines.
7. Define change window, go/no-go criteria, pre-change baseline metrics, and rollback authority.
8. Verify the old certificate has enough remaining validity for a bounded rollback; **never rely on an expired or revoked key as a rollback plan**.

### 7.2. Phase 1 — Generate and Verify New

1. Generate a **new key pair** per policy (do not merely reissue a cert on the old key if policy requires re-keying).
2. Create a CSR with purpose-matched Subject/SAN/KeyUsage/EKU.
3. Have CA/PKI issue the certificate and export public cert + chain.
4. Verify the fingerprint over an independent trusted channel.
5. Verify certificate matches private key; validate trust path, algorithms, EKU, and hostname/partner identity.
6. Store New key in HSM/KMS or protected keystore under an explicit alias like `signing-2026b`.
7. Never overwrite the active Old alias before readiness completes.

### 7.3. Phase 2 — Update the Receiver First

- SOAP receiver validation: add New signer certificate/CA or pin; keep Old while overlap is permitted.
- SOAP receiver decryption: install New private decrypt key while **keeping Old** for in-flight/queued messages.
- HTTPS SOAP client: update trust chain/pin policy to accept New TLS server cert.
- mTLS provider: update allowlist/CA/client identity mapping to accept New client cert.
- Verify config propagation across **all** regions, replicas, and gateway nodes without ever falling back to trust-all.
- Run positive and negative tests for Old/New and untrusted signers.

### 7.4. Phase 3 — Switch the Sender

- Switch active signing alias from Old to New.
- Switch recipient public encryption cert from Old to New after the receiver confirms holding the private key.
- Switch mTLS client key alias after server pre-trust is verified.
- Gateway switches TLS server certificate after clients support the New trust chain.
- Roll out via rolling/canary deployment and emit identity/certificate version telemetry **without leaking secrets**.
- Confirm `SOAPAction`, JAXB/XSD, WSDL publication, endpoint URLs, and WS-Security signed parts did not inadvertently change during certificate rotation.

### 7.5. Phase 4 — Verify and Measure

- Test **fresh** TLS/mTLS handshakes from real client locations.
- Send signed/encrypted SOAP requests from canary and verify both SOAP responses and Faults.
- Monitor invalid signatures, untrusted certs, decrypt failures, TLS handshakes, expired timestamps, replays, and 4xx/5xx/SOAP Fault rates.
- Check queues, retries, and async pipelines for remaining Old-encrypted messages.
- Confirm partners have cut over to New across all sources, including regional and failover endpoints.
- Do not proceed to retirement until telemetry and tests confirm every criterion is met.

### 7.6. Phase 5 — Retire Old

1. Block new signatures from using the old signing alias.
2. Remove Old from **active signer trust** once no legitimate callers send Old and policy allows.
3. Remove old TLS pins/identity allowlists per schedule.
4. Stop encrypting outbound messages with the Old encryption cert.
5. Retain the old decrypt key in a secure store if needed for historical/queued payloads; never use it to sign new messages.
6. Update inventory, audit trail, certificate expiry alerts, and runbooks.
7. Delete or archive secrets/versions per retention/incident response policy—never recklessly destroy irrecoverable keys.

## 8. Inspecting Certificates/Keystores Without Exposing Private Keys

### 8.1. Inspecting Certificate Metadata with OpenSSL

Checking a public certificate on an authorized workstation:

```bash
openssl x509 -in partner-new.crt \
  -noout -subject -issuer -serial -dates \
  -fingerprint -sha256

openssl x509 -in partner-new.crt \
  -noout -ext subjectAltName

openssl x509 -in partner-new.crt \
  -noout -ext keyUsage

openssl x509 -in partner-new.crt \
  -noout -ext extendedKeyUsage
```

These commands read only the **public cert**. For chains, verify signatures and paths against a policy-approved CA—never assume "trusted" from `issuer` text matching a name.

### 8.2. Inspecting the Partner's Live HTTPS Certificate

```bash
openssl s_client \
  -connect partner.example.org:443 \
  -servername partner.example.org \
  -showcerts \
  -verify_hostname partner.example.org \
  -verify_return_error \
  -CAfile trusted-ca-chain.pem
```

This observes the TLS handshake and certificate chain against **verified trust anchors**. When the server requires mTLS, supply a valid client cert/key per profile without storing private keys in unauthorized directories. Confirm the connected endpoint matches the right SNI/hostname rather than a default virtual host.

**Never equate** a passing TLS handshake with passing WS-Security XML Signature; the two layers operate independently.

### 8.3. Inspecting Java PKCS#12 Keystore Metadata

```bash
keytool -list -v \
  -storetype PKCS12 \
  -keystore /secure/config/soap-client-keys.p12 \
  -alias signing-2026b
```

`keytool` prompts for the password when needed; **never put passwords into shell command history** via `-storepass plaintext`. Output may include certificate chains and metadata; do not paste into public tickets/chats if prohibited by policy.

### 8.4. Verifying Serial, Fingerprint, and Key Matching

Cross-check a new certificate for:

- SHA-256 fingerprint supplied by a trusted person/PKI over an independent channel.
- Subject/SAN matching the service or partner identity.
- Issuer and chain terminating at an approved CA.
- `notBefore` already active and `notAfter` leaving ample rollout runway.
- KeyUsage/EKU matching TLS client/server or XML signing/encryption purpose.
- Public key in the certificate matching the intended private key entry in the keystore/HSM.
- Alias/token reference picked by SOAP/WSS4J resolving to the right key rather than a similarly named entry.

**Never export a private key to a file just for a "quick comparison".** Use keystore/HSM APIs to test key possession via a test sign/verify operation or follow approved PKI procedures.

## 9. Versioned Configuration and Secrets: Never Overwrite Live Files In-Place

In reliable deployments, avoid overwriting a keystore currently open by an application with a non-atomic "file copy".

Conceptual layout:

```text
/secure/soap/
  keystores/
    soap-keys-v2026a.p12
    soap-keys-v2026b.p12
  trust/
    partners-v2026a.p12
    partners-v2026b.p12

Externalized config (secret references):
  signingKeyAlias: signing-2026b
  keyStoreRef: secret://soap-client-keys/v2026b
  verifyTrustRef: secret://partner-trust/v2026b
  encryptRecipientAlias: partner-encrypt-2026b
```

These paths and secret refs are **conceptual illustrations**, not built-in Spring Boot/WSS4J syntax. The application needs matching bindings and secret-store integration.

### 9.1. Rollout Atomicity

A switch must update together:

- Keystore/truststore version.
- Key alias used by WSS4J.
- Encryption recipient certificate alias.
- TLS `SSLContext`/trust manager/key manager or SSL bundle reference.
- Container/ingress/gateway secrets and reload policies.
- Monitoring labels and deployment revision.

If the alias flips before the keystore version containing that alias reaches every replica, some nodes fail signing. If only the truststore updates while `HttpClient` retains the old `SSLContext`, new HTTPS connections continue failing.

### 9.2. Never Assume Live Reload Happens Automatically

Changes on disk or in Secret Manager **do not necessarily take effect immediately inside the JVM**:

- A loaded Java `KeyStore` may remain an old in-memory object.
- A WSS4J `Crypto` instance may cache initialized keystore/cert lookups.
- `SSLContext`/`KeyManager`/`TrustManager` may remain bound to old stores.
- Existing pooled HTTPS connections do not re-handshake automatically.
- Gateways/Ingress controllers have their own certificate reload mechanisms.
- Spring Boot SSL bundles support reload in some versions/stacks, yet **not every consumer auto-reloads**.

Determine explicitly whether your transport/WS-Security components require **hot reload**, **atomic swap**, **rolling restart**, or **full restart**. After reloading, test a **fresh TLS handshake** and a **fresh SOAP message signature**, rather than merely calling an operation over an existing keep-alive socket.

### 9.3. Never Store Secrets in Plain Properties Files

Anti-pattern:

```yaml
# Do NOT do this: unsafe example
soap:
  keystore-password: "plaintext-production-password"
  private-key-password: "same-password-in-git"
```

Use a secret manager/HSM or encrypted config with narrow access controls, auditing, and credential rotation. Never print private key paths, keystore passwords, or full WSS4J `Crypto` properties in debug logs.

## 10. Configuring Spring-WS/WSS4J for Old/New Aliases

In Spring-WS with Apache WSS4J, certificate rotation impacts **two separate configurations**: selecting the local private key during securement and validating trusted partner certificates during validation. Neither substitutes for the other.

### 10.1. Client Side: Active Signing Alias

Illustrative configuration (Spring-WS/WSS4J; verify exact API names on your active version):

```java
import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.context.annotation.Bean;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Bean
public Wss4jSecurityInterceptor outboundWss4j(
        Crypto localSigningCrypto) {

    Wss4jSecurityInterceptor interceptor =
        new Wss4jSecurityInterceptor();

    interceptor.setSecurementActions("Timestamp Signature");
    interceptor.setSecurementSignatureCrypto(localSigningCrypto);

    // Depending on rollout phase, alias is Old or New.
    interceptor.setSecurementSignatureUser("signing-2026b");

    // Password callback / private key unlock comes from secret manager.
    // Never hard-code the private key password here.
    return interceptor;
}
```

During pre-trust, the receiver already accepts New, while the client still signs with `signing-2026a`. Switch to `signing-2026b` only after partner readiness and canary tests PASS.

**`setSecurementSignatureUser(...)` picks the outbound signing alias**; it does not add New to the SOAP partner's truststore. Updating trust requires updating **validation `Crypto`** on the receiver.

### 10.2. Provider Side: Validating Multiple Signers During Overlap

```java
@Bean
public Wss4jSecurityInterceptor inboundWss4j(
        Crypto trustedOldAndNewSigners) {

    Wss4jSecurityInterceptor interceptor =
        new Wss4jSecurityInterceptor();

    interceptor.setValidationActions("Timestamp Signature");
    interceptor.setValidationSignatureCrypto(
        trustedOldAndNewSigners);

    return interceptor;
}
```

`trustedOldAndNewSigners` is a `Crypto` provisioned under a trust policy holding **only approved identities/CAs/leaf certs**. The name "OldAndNew" describes intent; it is **not** a magic WSS4J flag trusting every certificate in a folder.

Beyond verifying the signature, also confirm:

- The real SOAP Body and required headers are inside signed parts.
- The New cert represents the **same authorized partner identity** or an approved new partner ID.
- Certificate chain, key usage/EKU, and revocation checks match policy.
- Timestamp, nonce, and replay checks run properly.
- The authenticated principal is authorized for the specific operation.

A valid signature created with an attacker-supplied self-signed certificate **must never** be trusted.

### 10.3. Outbound Encryption: Recipient Cert Alias

If the SOAP client encrypts the Body for the provider:

```java
interceptor.setSecurementActions(
    "Timestamp Signature Encrypt");
interceptor.setSecurementSignatureCrypto(localSigningCrypto);
interceptor.setSecurementSignatureUser("signing-2026b");

interceptor.setSecurementEncryptionCrypto(
    trustedRecipientEncryptionCrypto);
interceptor.setSecurementEncryptionUser(
    "partner-encrypt-2026b");
```

This fragment assumes `Crypto` instances and aliases are verified, and sign/encrypt parts + action order match WS-SecurityPolicy. It **does not hold the provider's private key**; the sender needs only the partner's public encryption certificate.

### 10.4. Inbound Decryption: Retaining Needed Private Keys

```java
interceptor.setValidationActions(
    "Timestamp Signature Encrypt");
interceptor.setValidationSignatureCrypto(
    trustedOldAndNewSigners);
interceptor.setValidationDecryptionCrypto(
    localDecryptionCrypto);
```

During overlap, `localDecryptionCrypto` must locate either the **Old or New** private key based on the key identifier/alias/reference in the inbound message, along with matching password/unlock callbacks. Putting **two** private keys into a keystore is not enough if your resolver/callback/provider always returns one hard-coded alias: test actual decryption of payloads encrypted under both keys.

### 10.5. WSS4J `Crypto` and TLS `SSLContext` Are Separate Configurations

Even when both read the same PKCS#12 file, `Wss4jSecurityInterceptor` and the Apache HTTP client/embedded server `SSLContext` have **distinct object lifecycles**. Reloading WSS4J `Crypto` does not reload the TLS client cert; swapping the TLS keystore does not change the XML Signature alias.

Runbooks must therefore list **WSS4J signing/decryption** and **TLS/mTLS** separately along with post-switch tests for each.

### 10.6. A Truststore Does Not Create "Dual Signing"

A SOAP message normally carries one primary signer per active profile. Holding two signer certificates in a truststore only allows **verifying** Old/New—it does not make the sender sign twice. If a partner requires dual signatures on one message, that is a **different security profile change** requiring WS-SecurityPolicy design and interop testing, not an outcome of dual-trust rotation.

## 11. Rotating TLS Server Certificates Across Gateways and Spring Boot

In many SOAP deployments, TLS terminates at an **ingress, API gateway, or load balancer**, not at `MessageDispatcherServlet`. Before swapping any keystore, verify which **TLS termination point** serves the certificate.

```mermaid
flowchart LR
    C["SOAP consumer"] -->|"TLS #1 - gateway cert"| G["Gateway / LB"]
    G -->|"TLS #2 - backend cert"| B["Spring-WS provider"]
    G --> L["Gateway keystore/secret"]
    B --> K["Backend SSLContext/keystore"]
    C --> T["Client truststore/pin policy"]
```

If TLS runs on both hops, rotating the gateway cert does not rotate the backend cert. Each hop has its own SNI, chain/CA, hostname validation, private key, server trust policy, and reload lifecycle.

### 11.1. Spring Boot SSL Bundle (Illustrative Example)

When the app listens on HTTPS directly, newer Spring Boot versions support SSL Bundles:

```yaml
spring:
  ssl:
    bundle:
      jks:
        soap-server:
          keystore:
            location: file:/secure/tls/soap-server-2026b.p12
            password: ${SOAP_TLS_KEYSTORE_PASSWORD}
            type: PKCS12
server:
  port: 8443
  ssl:
    bundle: soap-server
```

This example **depends on Spring Boot version** and keystore structure. A keystore with multiple private-key entries may require specifying the key alias in the SSL bundle/container config. Never mix parallel TLS config properties like `server.ssl.key-store` expecting the framework to pick the right one automatically.

- If TLS terminates at a gateway, rotate the **gateway's** secret/certificate rather than just updating the Spring Boot bundle.
- If mTLS is required, add trust policy/`client-auth` per your stack; the snippet above **does not enable mTLS**.
- Replacing the PKCS#12 file on disk **does not guarantee** the running `SSLContext` or embedded server reloads.
- Never use trust-all SSL or disable hostname verification during CA/certificate changes.

### 11.2. Verifying via a Fresh TLS Handshake

After the server/gateway switches certificates:

1. Open a **new TLS connection** from a caller using a production-like truststore; never rely only on an existing HTTP keep-alive connection.
2. Inspect the certificate chain, SAN/hostname, issuer, expiry, and fingerprint of the **on-wire certificate**.
3. For mTLS, verify the server receives the New client certificate and maps the right account/authorization.
4. Send a real SOAP operation matching WSDL/QName/`SOAPAction` to validate the SOAP layer.
5. Verify across all ingress nodes, availability zones, and failover endpoints.
6. Drain/refresh TLS pools per plan without severing active in-flight calls.

**TLS certificates are selected at handshake time.** Existing pooled connections can keep working after a new certificate is deployed, so a succeeding call on an old socket never proves rotation worked.

### 11.3. When Changing CAs / Trust Anchors

- Pre-provision the New CA/intermediate chain in client truststores before the gateway switches certificates.
- With certificate pinning, deploy Old+New pin sets or transition pins per policy rather than opening wildcard trust.
- Verify SANs and key usage/EKU for server authentication, not merely Subject CN.
- With cross-signed intermediates, Java/JDK and other HTTP clients may construct different trust paths: test on the **actual JVM**.
- When an Old CA is revoked or untrusted, do not retain it indefinitely just to avoid downtime.

## 12. mTLS Client Certificates: Trust and Identity Mapping

When a SOAP client presents an mTLS client certificate:

```text
Client private key + client certificate
    ↓ TLS handshake
Partner gateway/server validates CA/allowlist + identity
    ↓
SOAP request delivered to Spring-WS endpoint
```

Safe sequence:

1. Partner pre-registers the New client certificate or CA/identity mapping while continuing to accept Old during overlap if policy allows.
2. Verify New cert has valid chain, key usage, and `clientAuth` EKU, and approved subject/SAN/identity mapping.
3. Client builds a versioned keystore holding the New private key + certificate chain.
4. Select the New key alias on a canary and open a **fresh TLS handshake**.
5. Confirm the partner not only validates the chain but also grants the expected account/tenant/operation permissions.
6. Rolling-deploy remaining replicas; partner accepts both Old/New per allowlist.
7. Monitor authentication/authorization errors and SOAP traffic.
8. Only after Old traffic stops, remove Old from the allowlist/trust per schedule.

**A valid certificate chain does not prove the client is authorized to invoke an operation.** Many gateways pin certificates by serial/fingerprint, Subject, or account mapping; the New cert must be explicitly registered when pinning is used.

### 12.1. Picking an mTLS Alias Is Not Picking a WSS4J Alias

In Java, `KeyManager`/`SSLContext` chooses a client certificate based on issuer hints, key algorithms, and keystore setup. WSS4J picks the XML Signature private key via `securementSignatureUser`. The two mechanisms can use **different certificates** even inside one PKCS#12 file.

Never assume changing the XML signing alias changes the mTLS certificate. To pin an mTLS alias intentionally, configure your SSL bundle/container/custom `KeyManager` for your exact version—never install a trust-all `X509TrustManager` to mask alias errors.

## 13. Rollback or Roll Forward When a Switch Fails?

**Rolling back configuration** does not always permit returning to the **old key/certificate**. Eligibility depends on whether Old remains unexpired, unrevoked, trusted, and uncompromised.

### 13.1. Preconditions to Start Switching (Go/No-Go)

| Preconditions | If Not Met |
|---|---|
| New fingerprint and identity verified independently | Do not use New |
| New private key present at right alias and uncompromised | Do not switch signing/decryption |
| Receiver pre-trusts New signer | Do not switch signing alias |
| Receiver installed New decrypt private key | Do not switch recipient encryption cert |
| SOAP client trusts New TLS server cert/chain | Do not switch gateway TLS cert |
| mTLS partner allowlisted New cert | Do not switch client TLS alias |
| Reload/rolling restart plan tested | Do not switch |
| Positive + negative integration tests PASS | Do not switch |
| Monitoring/runbook and owners ready | Do not switch |

### 13.2. When Rolling Back to Old Is Still Permitted

You may roll back signer/transport to Old **only if** Old is unexpired, unrevoked, uncompromised, and still accepted by the partner. Steps:

1. Halt canary/rolling rollout.
2. Revert active signing alias to Old using an **approved config/secret revision**.
3. Keep receiver trusting Old+New while New-signed messages may still be in flight.
4. If messages were already encrypted for the New recipient, **keep the New private decrypt key** to decrypt late New messages.
5. On TLS/mTLS alias rollback, verify with a fresh handshake rather than old keep-alive sockets.
6. Confirm SOAP signature/encryption, responses/Faults, and domain operations succeed.
7. Monitor metrics until stable; record root cause and change timestamps.

**Never** delete the New decrypt key immediately when rolling back an outbound encryption alias, because queues may still hold ciphertexts encrypted for New.

### 13.3. When Returning to Old Is Forbidden

If Old is expired, revoked, or suspected of private key compromise:

- Never "re-enable" Old trust/signing by disabling validation.
- Isolate traffic and trigger severity-appropriate incident response.
- Issue an Emergency/New certificate and exchange fingerprints/trust securely with the partner.
- Audit payloads signed/encrypted with the affected key for forgery or replay.
- **Roll forward** with a fixed configuration, or accept controlled planned downtime.
- Route legacy ciphertext/key recovery through a dedicated security-approved workflow.

Never use trust-all or disable WS-Security validation to "recover" at all costs.

### 13.4. Rolling Forward Is Sometimes Safer

If the New cert is valid yet a few partner nodes missed pre-trust:

1. Pause canary expansion.
2. Add New trust to the missing nodes.
3. Verify across all regions.
4. Resume rollout if security profile and change owners approve.

Decide based on root cause, capacity, and security incident status—not a blanket "revert deployment" button for every scenario.

## 14. Retaining Old Decryption Keys for Backlogged Messages

Unlike signature verification (which uses a **public cert**), decrypting encrypted messages requires the **private key matching the public cert used to encrypt them**.

Where Old-encrypted ciphertexts can still reside:

- Message broker queues, delayed/retry queues, and dead-letter queues (DLQs).
- Database outboxes or encrypted SOAP request/response archives.
- Pending scheduled batch jobs.
- Backups/snapshots or disaster-recovery regions.
- In-flight requests while the receiver rotated keys.
- MTOM/WS-Security encrypted attachments when the profile protects attachments.

### 14.1. Criteria for Retiring a Private Decrypt Key

Do not delete the Old private decrypt key merely because clients began using New. Before retiring, confirm:

1. No outbound producers still emit ciphertexts for Old.
2. Queues/retries have drained, or an Old-decryption handler remains until message TTL expires.
3. Historical data requiring decryption has been handled per retention policy.
4. For migrated data, decrypt → re-encrypt verified checksums and record counts.
5. HSM/KMS/keystore backups and DR restores are tested.
6. Old key was not compromised; compromise may mandate different containment under incident response.
7. Owners sign off on deleting/archiving Old.

You can **stop accepting Old for new signatures** early while retaining the Old private decrypt key in a **restricted archive/recovery role** longer. That does not mean trusting new signatures from the Old cert.

### 14.2. Controlled Re-Encryption Pattern

```mermaid
flowchart LR
    A["Ciphertext encrypted for Old"] --> B["Decrypt with Old private key"]
    B --> V["Verify content/hash/metadata"]
    V --> C["Encrypt for New public cert/key"]
    C --> D["Persist new ciphertext + key version"]
    D --> E["Verify readback"]
    E --> F["Retire old ciphertext per retention policy"]
```

Never delete old data before verifying the new copy is durably persisted; jobs must be idempotent and audited. Private keys inside an HSM may be **non-exportable**, so recovery must use HSM backup/replication APIs rather than assuming `.p12` file copies.

## 15. Reproducible Configuration Recovery

A backup containing only `keystore-old.p12` is **insufficient**. You also need aliases, trust policies, WSS4J `Crypto` settings, `SSLContext`/bundle versions, partner identity mappings, and deployment revisions to rebuild the exact system.

### 15.1. Recovery Manifest (Containing No Secrets)

```yaml
# Illustrative model, not default Spring secret:// syntax.
environment: production
service: orders-soap-client
deploymentRevision: release-2026-12-r4
tls:
  clientKeyStoreRef: secret://orders-mtls/v2026b
  trustStoreRef: secret://partner-ca/v2026b
  expectedServerName: partner.example.org
wsSecurity:
  signingKeyStoreRef: secret://orders-signing/v2026b
  signingAlias: signing-2026b
  verificationTrustRef: secret://partner-signers/v2026b
  recipientEncryptionCertRef: secret://partner-encrypt/v2026b
  recipientAlias: partner-encrypt-2026b
  profileRevision: wssecurity-orders-v1-r7
rollback:
  previousApprovedRevision: release-2026-12-r3
  requiresOldCertificateStillTrusted: true
```

Each `secret://...` here is an **illustrative reference**. Spring Boot/WSS4J does not natively understand this namespace; platform/application secret integration is required. Manifests must never contain private keys or passwords.

### 15.2. Recovery Drill

1. Provision a clean instance in a controlled DR/staging environment.
2. Pull the approved manifest and secret versions.
3. Initialize keystores, truststores, WSS4J `Crypto`, and `SSLContext` without logging secrets.
4. Verify X.509 fingerprints, aliases, and private key access via test sign/decrypt operations.
5. Open a **fresh** TLS/mTLS handshake to an authorized stub or partner.
6. Send a signed SOAP request and verify the signed response if required by policy.
7. Decrypt test messages using both Old and New decrypt keys.
8. Confirm untrusted signers, expired timestamps, and XML Signature Wrapping are rejected.
9. Measure recovery time, queue/retry catch-up, and compare against RTO/RPO.
10. Update runbooks and owners, and purge temporary secrets after the drill.

Never blindly restore a revoked/compromised certificate or an old truststore removed after a security incident, even if an older manifest references it.

## 16. Monitoring Certificate Expiry and Proving Rotation Succeeded

There are two separate questions:

1. When does the **certificate in the keystore/secret manager** expire?
2. Which **actual certificate is served on the wire** by the gateway, mTLS client, or XML Signature?

They can diverge if the app has not reloaded `SSLContext`/WSS4J `Crypto`, an alias is misconfigured, replicas still read an old secret version, or the HTTP client reuses pooled TLS connections.

### 16.1. Reading Certificate Metadata in Java

The Java snippet below reads a certificate's expiration date by alias **without reading the private key**:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.cert.Certificate;
import java.security.cert.X509Certificate;
import java.time.Duration;
import java.time.Instant;
import java.util.Arrays;

public final class CertificateExpiryProbe {

    public static long secondsUntilExpiry(
            Path keyStorePath,
            char[] passwordOwnedByCaller,
            String alias) throws Exception {

        char[] password = passwordOwnedByCaller.clone();
        try {
            KeyStore keyStore = KeyStore.getInstance("PKCS12");
            try (InputStream input = Files.newInputStream(keyStorePath)) {
                keyStore.load(input, password);
            }

            Certificate cert = keyStore.getCertificate(alias);
            if (!(cert instanceof X509Certificate x509)) {
                throw new IllegalArgumentException(
                    "Configured X.509 certificate is missing");
            }

            Instant expires = x509.getNotAfter().toInstant();
            return Duration.between(
                Instant.now(), expires).getSeconds();
        } finally {
            Arrays.fill(password, '\0');
        }
    }
}
```

This Java 17+ example checks only the **certificate entry stored at the alias**; it does not prove PKIX/hostname trust, key usage, revocation, or which certificate WSS4J/TLS actively serves. `passwordOwnedByCaller` is not mutated because the method clones and clears its copy; the caller must manage the original secret's lifecycle and never log it.

### 16.2. Milestone-Based Alerting

An **illustrative** policy, adjusted for CA issuance lead times and partner approvals:

| Time Remaining Before Expiry | Action |
|---|---|
| 90 days | Confirm owner, CA/partner readiness, and rotation schedule |
| 60 days | Initiate issuance and schedule integration tests |
| 30 days | Complete pre-trust + pre-decrypt; ready to switch |
| 14 days | Escalate if New is not yet active or is blocked |
| 7 days | Prepare emergency change window / contingency |
| 1 day | Trigger emergency handling; do not wait for next maintenance cycle |
| Expired | Stop accepting/signing with expired certs outside policy; handle as outage/incident |

This is **not a universal SLA**. Short-lived certificates (such as ACME or automated issuance) use different thresholds; align monitoring and automation with actual certificate lifetimes.

### 16.3. Post-Switch Monitoring

| Metric/Signal | Problem Category |
|---|---|
| `tls.handshake.failure` | Server trust chain, client identity, or proxy |
| `mtls.client.cert.rejected` | mTLS allowlist / client certificate mismatch |
| `soap.security.invalid_signature` | XML signing alias / trust / signed parts |
| `soap.security.untrusted_signer` | Certificate chain, issuer/pin/identity |
| `soap.security.decrypt_failure` | Wrong recipient cert / decrypt key |
| `soap.security.timestamp_expired` | Queue delay / clock skew / TTL |
| `soap.security.replay_rejected` | Nonce / message ID cache behavior |
| `soap.client.transport_error` | TLS/HTTP error, not necessarily a SOAP Fault |
| `soap.client.fault_rate` | SOAP Faults returned by partner |
| `cert.seconds_to_expiry` | Certificate version remaining lifetime |
| `cert.active.version` | Active certificate version actually served |
| `old.signer.usage` | Callers still emitting old signatures |
| `old.decrypt.messages.pending` | Cannot retire old decrypt key yet |

Never put full raw certificates, PII-bearing Subject DNs, or random SOAP message IDs into metric labels. Use governed partner IDs and certificate version IDs. If tracking fingerprints, check security/privacy policy and label cardinality; restrict visibility to authorized roles.

### 16.4. Inspect the Wire, Not Just Secret Files

- **TLS:** initiate a fresh handshake with SNI and hostname verification to read the endpoint's live cert chain.
- **mTLS:** provider logs the verified handshake certificate identity, never untrusted HTTP headers.
- **XML Signature:** verify which Certificate/`KeyInfo` reference WSS4J emits in SOAP messages and which signer certificate version the receiver accepts.
- **XML Encryption:** verify `EncryptedKey`/recipient key reference and test decryption with the New private key.
- **Server pools:** after reload, verify fresh TLS connections because existing keep-alive sockets retain old sessions.
- **Multi-region:** verify canary and production nodes per region, not just a single gateway node.

## 17. Rolling Deployments, Failover, and Multi-Instance Consistency

A rollout often spans multiple replicas and regions, e.g.:

```text
Region A:
  instance 1 -> signs New
  instance 2 -> signs New
  instance 3 -> signs Old

Region B:
  instance 1 -> signs Old
  instance 2 -> signs Old

Receiver during overlap:
  verify Old + New
  decrypt Old + New where encrypted messages exist
```

If the receiver retires Old while Region B still signs with Old, SOAP calls fail **intermittently by routing**, which is hard to diagnose without version metrics.

### 17.1. Rolling/Canary Checklist

1. Every deployment exposes its **configuration/secret version** via safe metadata.
2. Canary with New signing alias, encryption recipient, or TLS cert sends real SOAP requests.
3. Confirm partner accepts the identity and signed parts.
4. Run negative tests confirming untrusted certificates are still rejected; never broaden trust blindly.
5. Ramp traffic through approved stages; check failover routes, SNI, proxies, and TLS pools.
6. Check queues/retries, including background consumers/producers outside the main HTTP path.
7. Once all replicas/scheduled jobs run New, keep overlap for a safe margin.
8. Retire Old only after confirming zero Old usage and no loss of historical decryption capability.

### 17.2. Autoscaling and Recovery Images Are Overlooked Sources of Old

An autoscaled instance may boot with an old secret reference if Helm values, ConfigMaps, or TaskDefinitions were missed. Likewise, a DR region may hold an older config snapshot.

Test:

- Scaling from 0 to multiple instances after rotation.
- Rolling back application code while **retaining current security material** when Old is revoked.
- Failing over to the secondary region and sending signed/encrypted requests.
- Re-running scheduled jobs after downtime to verify they use the New alias.
- Checking which cert revision long-lived HTTP connections vs fresh handshakes receive.

### 17.3. Zero-Downtime Is a Goal, Not a Guarantee

If the stack supports reload/rolling restarts and partners allow overlap, transitions can be near-seamless. However, if:

- The old cert was compromised and revoked immediately,
- An HSM key is unavailable,
- The partner disallows dual-trust,
- SecurityPolicy upgrades to an incompatible algorithm,
- The gateway lacks atomic reload,

then planned downtime / fail-closed behavior is **safer** than bypassing security checks.

## 18. Two Critical Recovery Scenarios

### 18.1. Scenario A — Partner Switches Signer Cert Too Early

**Symptom:** SOAP client/provider reports Invalid Signature or Untrusted Certificate right after the partner begins signing with New. XSD/WSDL and SOAP Body are unchanged.

Step-by-step diagnosis:

1. Identify which signer cert the partner is actually signing with (serial/fingerprint/identity).
2. Verify the signer certificate's trust chain, validity, key usage, and identity.
3. Check whether the receiver's validation `Crypto`/truststore already holds New.
4. Check whether some application replicas still cache an Old-only WSS4J `Crypto`.
5. Check timestamps and signed parts to distinguish cryptographic errors from trust errors.
6. If New is valid yet the receiver has not reloaded trust, **pre-trust New** across all replicas and retry.
7. If trust cannot roll out quickly and Old remains valid, the partner can revert to signing with Old per rollback plan.
8. If Old was compromised/revoked, never re-enable Old trust; execute roll-forward / incident response.

**Never fix this by:** disabling Signature validation, trusting all signer certificates, changing `SOAPAction` blindly, or sending private keys to the partner.

### 18.2. Scenario B — SOAP Body Fails to Decrypt After Rollback

**Symptom:** partner/client already sent SOAP messages encrypted for the New receiver cert. Receiver rolls back code along with the Old keystore holding only the Old private key, so `EncryptedKey` targeting New fails to decrypt.

Remediation path:

1. Stop purging queues/DLQs or dropping failing messages.
2. Identify the ciphertext's key identifier/recipient cert version without logging plaintext.
3. Restore the New private decrypt key from an **approved secret version/HSM backup**, granting only required decrypt access.
4. Run full integrity and WS-Security validation post-decryption; never skip signatures or authorization.
5. Reprocess messages honoring idempotency keys and business transaction rules.
6. If re-encrypting to New, verify hashes, record counts, and storage consistency.
7. Retain Old+New decryption capability until drain/retention finishes.
8. Update the rollback manifest: code rollbacks **must never** strip away the New decrypt key.

If the New private key is unrecoverable and no plaintext, escrow, or recovery policy exists, those ciphertexts may be **computationally unrecoverable**. Never claim editing a truststore can recover missing decryption keys.

### 18.3. When the Incident Is a Certificate Compromise

Exposing a certificate's **public part** is not the same as compromising its private key; classify incidents accurately. If a **private key** is leaked or suspected compromised:

- Coordinate with Security/PKI owners; assess scope across signing, decryption, and TLS.
- Revoke/disable per policy and issue fresh keys.
- Never keep a compromised signer active in overlap just to avoid an outage.
- Audit for forged signatures, replays, or abused permissions.
- Lock down archive/historical decrypt access per incident protocol; consider re-encrypting data.
- Preserve audit/forensic evidence without spreading private keys in tickets or chats.
- If the old key is needed to rescue ciphertexts, use an **approved isolated recovery plan**—never restore it as an active signing key.

## 19. Pre- and Post-Rotation Test Matrix

| # | Test Case | Expected |
|---|---|---|
| 1 | Old signer → receiver Old trust | PASS prior to rotation |
| 2 | Old signer → receiver Old+New trust | PASS during overlap |
| 3 | New signer → receiver Old trust | FAIL as expected; catches missing pre-trust |
| 4 | New signer → receiver Old+New trust | PASS |
| 5 | New signer → receiver New-only trust | PASS after retirement |
| 6 | Old signer → receiver New-only trust | FAIL after retirement |
| 7 | Untrusted self-signed signer | FAIL in every phase |
| 8 | Expired / not-yet-valid certificate | FAIL per policy |
| 9 | Certificate with wrong key usage / EKU | FAIL per policy |
| 10 | New signer with unauthorized identity | Domain logic never runs despite valid signature |
| 11 | Ciphertext for Old → Old decrypt private key | PASS |
| 12 | Ciphertext for New → New decrypt private key | PASS |
| 13 | Ciphertext for Old → New private key only | FAIL unless recovery exists |
| 14 | Ciphertext for New → rolled-back Old-only keystore | FAIL; runbook must catch |
| 15 | Decrypt succeeds yet signature/timestamp invalid | FAIL prior to domain processing |
| 16 | TLS server cert Old/New, client trusts both | Fresh handshakes succeed |
| 17 | New TLS cert with mismatched SAN | FAIL hostname validation |
| 18 | New mTLS client cert not yet allowlisted | FAIL as expected |
| 19 | New mTLS client cert pre-trusted | Fresh handshake + SOAP call PASS |
| 20 | TLS connection reuse across cert swap | Never treat reuse as proof of New |
| 21 | WSS4J `Crypto` fails to reload | Monitoring/tests catch stale Old alias |
| 22 | One Old replica remains after switch | Do not retire Old prematurely |
| 23 | DR/failover region holds stale secret version | Readiness/rotation tests catch it |
| 24 | Business SOAP Fault with signed response | Client verifies response per contract |
| 25 | SOAP security fault for invalid signature | Domain endpoint never invoked |
| 26 | SOAP 1.1/1.2 and WS-SecurityPolicy interop | PASS per binding without silent downgrade |
| 27 | Queue holds Old ciphertext post-switch | Old decrypt key remains available |
| 28 | Rollback before Old expiry/revocation | PASS only while Old remains permitted |
| 29 | Old private key revoked/compromised | Old blocked from active signing |
| 30 | Autoscaled instance boots post-rotation | Uses New approved secret revisions |
| 31 | On-disk certificate fingerprint differs from wire | FAIL rollout verification |
| 32 | XSD/WSDL unchanged during cert-only rotation | Contract regression PASS |

**Tests must prove security posture**, not merely HTTP 200. A SOAP Fault may arrive over HTTP 500; a TLS handshake failure happens before HTTP/SOAP XML exists; classify each properly.

### 19.1. Mandatory Minimum Negative Tests

- Mathematically valid signature whose signer cert is untrusted.
- Trusted signer unauthorized for the operation/tenant.
- Tampered signature, missing signature, or wrong signed Body.
- Expired or replayed Timestamp.
- Decryption with wrong key/algorithm.
- New TLS cert with invalid SAN/chain.
- mTLS identity absent from allowlist.
- Rollback blocked when Old is already revoked.
- Deployment referencing stale secret versions fails readiness/release gates.

### 19.2. Do Not Rely Solely on Spring-WS Mocks

`MockWebServiceClient`/`MockWebServiceServer` test SOAP XML, WSS4J interceptors, and Faults within the `ApplicationContext`, yet **do not simulate real TLS handshakes, gateway cert chains, HTTP connection pooling, or external partner behavior**.

Include at least:

1. Unit tests for config/alias metadata.
2. Spring context integration tests for WSS4J signed/encrypted SOAP.
3. HTTP/TLS/mTLS tests against a real servlet or test server stub.
4. Partner staging/interop tests with non-Spring-WS SOAP toolkits in heterogeneous integrations.
5. Canary production verification (fresh handshake and real SOAP call).
6. DR recovery drills from manifests and secret versions.

## 20. Recurring Design Mistakes

### 20.1. Switching Sender Before Receiver

Using New signer or New encryption recipient before the receiver trusts New or holds New's decrypt key → SOAP security failures. Fix with **receiver readiness before sender cutover**, never by disabling validation.

### 20.2. Removing Old Keys Immediately After Canary Passes

A canary proves only one path runs New. Replicas, queues, scheduled jobs, DR regions, and external clients may still use Old. Use inventory, metrics, queue drain, and explicit overlap exit criteria before retiring.

### 20.3. Assuming a New Keystore File Is Automatically Active in Runtime

`KeyStore`, WSS4J `Crypto`, `SSLContext`, HTTP senders, or gateways may cache old config. Verify reload/restart per component and test the **on-wire certificate**.

### 20.4. Dumping Every Certificate into Truststores and Calling It Safe

An overly broad truststore trusts unintended identities/CAs. Constrain trusted certs/CAs, enforce partner identity mapping, key usage, algorithm policies, and authorization. Never trust a certificate merely because a signature is cryptographically valid.

### 20.5. Reusing One Private Key for All Purposes

Reusing a TLS signing key for XML encryption/signing widens blast radius and tangles lifecycles. Whenever possible, separate key pairs by purpose, EKU, and rotation window.

### 20.6. Backing Up Plaintext Private Keys to Uncontrolled Locations

Backups are necessary, yet dropping private keys in shared folders, chats, or tickets breaks the security model. Use secret managers/HSMs, encryption at rest, least privilege, auditing, and approved DR processes.

### 20.7. Rolling Back to a Revoked/Expired Certificate

This triggers further outages or reopens compromise risk. Rollbacks must check **policy status of the Old key**; when invalid, roll forward or execute incident recovery.

### 20.8. Failing to Retain Keys for Historical Message Decryption

Switching encryption recipients to New and deleting Old's decrypt key leaves DLQs full of unreadable Old messages. Prevent with queue inventories, restricted archive keys, retention windows, and recovery tests.

### 20.9. Ignoring Hostname/SNI and Checking Only Issuer

A trusted TLS cert chain is still invalid for `partner.example.org` if its SAN mismatches. Test fresh handshakes with the exact hostname/SNI—never use trust-all or disable hostname verification.

### 20.10. Lumping SOAP Faults, TLS Errors, and Signing Errors Together as "Certificate Errors"

A business SOAP Fault like `ORDER_ALREADY_CANCELLED` does not need a truststore edit. Each layer has its own metrics and error logs; never prolong an outage swapping certificates when the bug sits in JAXB/XSD or domain logic.

## 21. Lab Exercise: Zero-Downtime Old → New Rotation

Perform in an **isolated local/staging environment** with a Spring-WS SOAP provider/client, contract-first XSD/WSDL, and WSS4J—never using production keys or partner credentials.

### 21.1. Prepare Test Keys and Certificates

1. Create a test CA and separate **Old** and **New** key pairs for SOAP client signing.
2. Create separate Old/New receiver encryption keys.
3. If the lab covers HTTPS/mTLS, issue test TLS server and `clientAuth` certificates with proper SAN/EKU.
4. Store test private keys in PKCS#12 keystores using passwords from a test secret store; never commit passwords/keys to the repo.
5. Record fingerprints/serials/issuers/subjects/SANs/EKUs/`notBefore/notAfter` and key aliases in a **secret-free** inventory.
6. Author XSD/WSDL for `CancelOrderRequest`, `CancelOrderResponse`, and a business fault; generate JAXB classes.
7. Stand up SOAP endpoints/test partners over the matching HTTP/TLS stack.
8. Enable WSS4J securement/validation for Timestamp and Signature, plus Encryption in a dedicated test profile.

### 21.2. Verify the Old Baseline

9. Client signs SOAP requests with the Old private key.
10. Provider validates the Old signer under Old trust policy and processes valid operations.
11. Client encrypts a message for the Old recipient public key; provider decrypts with the Old private key.
12. For mTLS, test handshakes with Old client cert and Old provider allowlist.
13. For HTTPS server certs, test client trust/hostname against Old.
14. Record baseline metrics: SOAP success/faults, signature errors, TLS handshakes, latency, and active cert version.

### 21.3. Pre-Trust / Pre-Decrypt New

15. Add New signing certificate or CA/trust policy on the receiver; **retain Old** when overlap is permitted.
16. Install the New private decrypt key on the receiver while retaining the Old decrypt key.
17. Pre-trust the New HTTPS server certificate chain on the client.
18. Pre-allowlist the New mTLS client cert at the gateway/provider.
19. Verify both Old-signed messages and New-signed **fixtures** pass validation while untrusted signers fail.
20. Verify ciphertexts encrypted for both Old and New decrypt cleanly on the receiver when policy requires.
21. Confirm all replicas/regions hold the right secret versions.

### 21.4. Canary Sender Cutover

22. Switch the active signing alias on one canary from Old to New.
23. Send New-signed SOAP requests and verify SOAP responses/Faults and domain outcomes.
24. Switch the encryption recipient certificate to New once the receiver holds the key.
25. For mTLS, switch the client key alias and verify a fresh TLS handshake.
26. For HTTPS server certs, swap the gateway/server certificate and test SNI/hostname on a fresh handshake.
27. Monitor invalid signature/decrypt/TLS errors against baseline.
28. Rolling-deploy remaining replicas; ensure background jobs and DR regions do not remain on Old.
29. Test failover and autoscaling post-switch to catch stale secret references.

### 21.5. Failure and Recovery Drills

30. Intentionally deploy the New signer before pre-trust on a test receiver; confirm it is **rejected**.
31. Restore receiver Old+New trust and verify New requests succeed.
32. Intentionally roll back the receiver to an Old-only decrypt key while a queue holds New ciphertexts; observe decryption failure.
33. Restore the New private decrypt key from an **approved secret version** and reprocess messages idempotently.
34. Test the recovery manifest on a clean instance, verifying both fresh TLS handshakes and XML Signature/Encryption.
35. Simulate a revoked/compromised signer cert (via policy); confirm rolling back to Old is **disallowed**.
36. Draft a roll-forward / emergency certificate runbook without trust-all.
37. Test a signed SOAP request with XML Signature Wrapping or an unsigned Body; WSS4J must reject it.
38. Trigger a business SOAP Fault after request authentication and confirm the client handles it per contract.

### 21.6. Finish and Retire Old

39. Prove no production-like replicas or jobs emit Old signatures.
40. Prove no active producers encrypt for Old.
41. Audit queues/DLQs/archives for remaining Old ciphertexts; decide between retaining a restricted decrypt key or re-encrypting.
42. Remove Old from active signer trust/pins/allowlists once criteria and policy allow.
43. Verify New-only success, Old signer rejection, and untrusted signer rejection.
44. Update inventory, expiry alerts, configuration manifests, and recovery test logs.
45. Write a change report detailing timeline, cert versions, rollback decisions, and acceptance evidence.

### 21.7. Self-Check Questions

1. Why must the New signer certificate be added to receiver trust before the sender signs with New?
2. When the sender encrypts with the New public key, which key must the receiver hold?
3. Can the Old signer cert be removed from active trust before removing the Old private decrypt key? When?
4. Why does inspecting a `.p12` on disk not prove WSS4J is actively signing with New?
5. How can TLS connection pooling cause false-positive rotation tests?
6. Why might a gateway TLS cert and a backend TLS cert need separate rotation plans?
7. Does a New cert sharing the same Subject DN as Old guarantee mTLS identity mapping works?
8. When is rolling back to Old **unsafe**?
9. If Old cert expired yet the app rolls back to old code, what happens to TLS/WS-Security?
10. When using certificate pinning, why must the New pin be provisioned ahead of time?
11. When does rotating a CA trust chain impact more services than rotating a single leaf cert?
12. If a queue holds New ciphertexts yet the receiver rolled back to Old-only, what is the right recovery step?
13. Why does a non-exportable HSM key need a different DR plan than a PKCS#12 file?
14. Can you delete the Old private decrypt key as soon as Old signatures stop arriving?
15. What is the difference between **trusted certificate** and **authorized partner**?
16. Which logs/metrics show traffic still using the Old certificate?
17. How do you verify the New signer on the real SOAP wire rather than checking alias names?
18. When WSS4J Signature validation succeeds yet an XSD-invalid SOAP Fault occurs, should you rotate certs?
19. Why test both SOAP 1.1/1.2 and non-Spring-WS clients if both parties support them?
20. What evidence suffices to retire Old after overlap?

## 22. Definition of Done — Rotation, Overlap, and Recovery

A certificate/key change in Spring-WS is technically complete **only when all criteria below are verified**, not simply because a new secret was deployed.

### 22.1. Preparation and Approval

- [ ] Scope identified: HTTPS server, mTLS client, SOAP Signature, XML Encryption, or multiple.
- [ ] Owners and list of affected partners, services, operations, and endpoints documented.
- [ ] Inventory captures old/new serials, fingerprints, issuers, SANs, EKUs, purposes, aliases, and expirations.
- [ ] New certificate verified over a trusted channel; private key at right alias and secured.
- [ ] Keystores, truststores, and secret references versioned; live files never overwritten unsafely.
- [ ] Security/partner approvals, change window, and rollback/roll-forward policies documented.
- [ ] XSD/WSDL, `SOAPAction`, and WS-SecurityPolicy checked for identity/algorithm/endpoint metadata dependencies.

### 22.2. Transition Window

- [ ] Receiver pre-trusts New signer within a bounded trust policy while retaining Old during permitted overlap.
- [ ] Receiver can decrypt both Old and New before the sender switches encryption recipients.
- [ ] Client trusts New HTTPS server chain before server/gateway switch.
- [ ] Provider allowlists/trusts New mTLS client cert before client switches aliases.
- [ ] Overlap has an explicit end date, bounded trust, and Old-usage telemetry.
- [ ] Zero silent downgrades: untrusted/expired/revoked certs are always rejected.
- [ ] All regions, replicas, and gateways completed receiver readiness prior to sender cutover.

### 22.3. Cutover and Runtime

- [ ] Active signing alias in use is New, verified directly in SOAP messages.
- [ ] Encryption recipient certificate is New; receiver decrypts with the New private key.
- [ ] New TLS/mTLS certificate observed via a **fresh handshake** with right hostname/SNI/identity.
- [ ] WSS4J `Crypto`, `SSLContext`, `KeyManager`/`TrustManager`, and gateway secrets reloaded/restarted per real APIs.
- [ ] Existing HTTP connection pools drained/cycled per plan without severing in-flight work.
- [ ] Canary and rolling deployment completed; background jobs, DR, and autoscaling do not resurrect Old.
- [ ] SOAP success, business faults, WSS4J validation, encryption/decryption, and HTTP/TLS metrics match baselines/SLOs.
- [ ] Positive and negative tests passed across SOAP 1.1/1.2 bindings and partner interoperability.

### 22.4. Recovery and Historical Retention

- [ ] Rollback permitted only if Old is unexpired, unrevoked, uncompromised, and still partner-trusted.
- [ ] Roll-forward / emergency procedure ready if Old cannot be reused.
- [ ] Code/config rollbacks **never drop the New decrypt private key** while queues hold New ciphertexts.
- [ ] Queues, DLQs, retries, archives, and backups checked for remaining Old-encrypted messages.
- [ ] Old private decrypt key archived/restricted, or payloads re-encrypted/purged per retention and security policy.
- [ ] HSM/non-exportable keys have matching DR replication/recovery plans.
- [ ] Secret-free recovery manifest maintained and tested via clean-instance restore drills.
- [ ] RTO/RPO, business processing, and idempotency verified post-recovery.

### 22.5. Completion and Operations

- [ ] Zero active callers emit Old signatures or encrypt for Old (outside approved retention exceptions).
- [ ] Old removed from active trust/pins/allowlists per schedule, avoiding indefinite dual-trust.
- [ ] Expiry monitoring covers both inventories and **on-wire** certificates.
- [ ] Secret/key access, rotation events, and signing/decryption usage audited securely.
- [ ] Zero private keys, keystore passwords, WS-Security tokens, or decrypted payloads in logs/tickets.
- [ ] Inventory, change records, cert fingerprints, owners, incident playbooks, and test fixtures updated.
- [ ] Automated tests guard against stale config, duplicate IDs, invalid signatures, wrong recipient certs, expired/revoked certs, mismatched SANs, SOAP faults, and invalid rollbacks.

**Remember:** safe certificate rotation is a **coordinated state transition**, not a single file swap. **Prepare the receiver first, switch the sender second, maintain bounded Old/New overlap, and retire Old only with evidence.** Upon key compromise or revocation, prioritize **safe recovery / roll forward**—never silently re-enable compromised keys for uptime.

## 23. References

- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/): Spring-WS contract-first SOAP, client/server, message security, and WSS4J integration.
- [Spring-WS — Wss4jSecurityInterceptor API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/soap/security/wss4j2/Wss4jSecurityInterceptor.html): securement/validation actions, `Crypto`, signing, and encryption settings.
- [Apache WSS4J — Official Project](https://ws.apache.org/wss4j/): WS-Security implementation and `Crypto`/key/trust configuration.
- [Apache WSS4J — Configuration](https://ws.apache.org/wss4j/config.html): security actions, crypto properties, signing/encryption aliases, and callbacks.
- [Spring Boot — SSL Bundles](https://docs.spring.io/spring-boot/reference/features/ssl.html): configuring SSL bundles and version-specific TLS consumer behavior.
- [Oracle/OpenJDK — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html): `SSLContext`, key/trust managers, certificate validation, and TLS.
- [Oracle/OpenJDK — keytool](https://docs.oracle.com/en/java/javase/21/docs/specs/man/keytool.html): inspecting and managing Java keystores/certificates.
- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280): X.509 chains, extensions, validity, and revocation.
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): hostname/service identity verification.
- [RFC 8446 — TLS Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS handshakes and certificate authentication.
- [OASIS — WS-Security SOAP Message Security 1.1.1](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-SOAPMessageSecurity-v1.1.1-os.html): SOAP tokens, Signature, Encryption, and references.
- [OASIS — WS-SecurityPolicy 1.3](https://docs.oasis-open.org/ws-sx/ws-securitypolicy/200702/ws-securitypolicy-1.3-spec-os.html): security bindings, signed/encrypted parts, and X.509 token requirements.
- [W3C — XML Signature Syntax and Processing 1.1](https://www.w3.org/TR/xmldsig-core1/): XML signatures and references.
- [W3C — XML Encryption Syntax and Processing 1.1](https://www.w3.org/TR/xmlenc-core1/): encryption keys and encrypted data.
- [OWASP — Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html): key lifecycle, backups, rotation, and compromise handling.
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): TLS config, certificate validation, and operations.
- [OWASP — Web Service Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Web_Service_Security_Cheat_Sheet.html): SOAP authentication, message security, and input validation.





