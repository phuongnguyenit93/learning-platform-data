# Recipient Verification

> **Chapter:** Key distribution  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — Cryptographic Key Management Fundamentals

## 1. Who Is the Recipient and Why Must It Be Verified Before Issuing Keys?

In **key distribution**, the **recipient** is the **intended entity receiving usage rights or key material**: a service, device, user, partner system, HSM partition, or organization responsible for managing keys. A recipient may receive a **wrapped/encrypted key**, a **KMS key handle/grant**, a temporary secret via an authenticated protocol, or simply permission to invoke specific cryptographic operations. The recipient **does not necessarily receive raw secret keys**.

**Recipient verification** is the process of confirming that **the exact entity, exact identity, exact public key/trusted destination, exact permitted scope, and exact timeframe** apply for receiving or using a key. It must execute **before** creating grants, wrapping DEKs for the target's public key, distributing PSKs, granting `Decrypt/Unwrap/Sign`, or sending key material over a channel.

**Example:** Billing service needs to send a wrapped DEK to a partner processing invoice data. An attacker submits their own public key claiming to be `partner-payments`. If Billing only checks that the key is a valid 3072-bit RSA key and encrypts the DEK for it, the data goes to the attacker. **A cryptographically valid public key does not mean it belongs to a valid or authorized recipient.**

Recipient verification must answer at least **five questions**:

1. **WHO:** which identity is receiving? Which person, workload, device, organization, or HSM partition?
2. **WHICH KEY:** which public key/certificate, key ID/version, or endpoint genuinely belongs to that identity?
3. **WHY:** is that identity permitted to receive **this key type, data, tenant, purpose, and duration**?
4. **HOW:** is the key distributed via an approved **channel and cryptographic mechanism**?
5. **WHEN/PROOF:** are identity evidence, key binding, authorization, and recipient status still valid at issuance time?

**Core message:** *Recipient verification is a combined control spanning identity, trust, authorization, and key lifecycle*, not a standalone `"validate public key"` call.

### Learning Objectives

After this lesson, you will distinguish **authentication**, **authorization**, **key-to-identity binding**, and **proof of possession (PoP)**; verify certificate chains/SANs/EKUs/key usages and revocation status; select appropriate DEK/KEK/PSK distribution or KMS-grant mechanisms; defend against **public-key substitution, MITM, cross-tenant breaches, replays, and TOCTOU**; record audits; and handle recipient rotation/revocation. The lesson includes **Java 17** examples and multi-tenant operational scenarios.

## 2. Four Controls That Must Hold Simultaneously

| Control | Question | Necessary condition | Failure if skipped |
| --- | --- | --- | --- |
| **Authentication** | Who is this truly? | mTLS, verified workload identity, PKI, identity provider, attested device... | Attacker impersonates recipient |
| **Key-to-identity binding** | Whose key/endpoint is this? | Certificate/SAN, trusted registry, process-pinned fingerprint/key ID, HSM attestation if needed | Public key is swapped |
| **Authorization** | May that principal receive this key? | Key owner policy, IAM, tenant/resource/purpose scope, approvals | Genuine recipient lacks permission |
| **Freshness & suitability** | Is the decision still valid? | Expiry, revocation, algorithm/key usage, key version, replay/rotation checks | Stale certs, permissions, or old keys used |

**Never infer authorization from authentication.** A valid mTLS certificate for `service-reports` proves identity under trusted PKI; it **does not automatically grant permission** to retrieve `tenant-payments`'s DEK.

### 2.1. Recipient Identity Is Not a Network Address

IP addresses, hostnames, URLs, and queue topics are merely **routing targets**. Hostnames can be misconfigured in DNS, proxies, or service discovery; they never replace **endpoint authentication**. With TLS, clients must check hostname/expected service identity via **standard TLS stack mechanisms**, trust anchors, and certificate chains; never disable verification merely because traffic runs inside a VPC/private network.

### 2.2. Recipients May Receive a *Capability* Instead of Key Bytes

When KMS grants a workload **`Unwrap` on a KEK** or a **scoped grant**, the recipient receives the **ability to execute operations** under IAM/KMS policy, not necessarily raw KEKs. When an HSM signs on request, the authorized party receives **signature output**, never the private signing key.

Therefore, explicitly specify **what is distributed**: raw secrets, wrapped secrets, private-key import blobs, public keys, key references, KMS grants, temporary tokens, or key agreement outputs. Each carries different risks and verification criteria.

## 3. Threat Model When Selecting the Wrong Recipient

| Attack / mistake | Scenario | Impact |
| --- | --- | --- |
| **Public-key substitution** | Attacker swaps public key in registry or request | DEK gets wrapped for attacker's private key |
| **MITM** | Client fails to authenticate peer in TLS/(EC)DH | Attacker intercepts/swaps keys or session secrets |
| **Wrong tenant / cross-tenant** | Tenant A workload receives tenant B wrapped DEK | Cross-tenant data exposure |
| **Confused deputy** | KMS-authorized service serves unauthorized callers | KMS becomes an `Unwrap`/decrypt oracle |
| **Stale certificate** | Recipient cert revoked, expired, or key-rotated | Secret handed to untrusted target |
| **Replay** | Replaying an earlier grant/token/wrapped secret | Re-enables access or provisions expired keys |
| **Downgrade** | Sender falls back to weak algorithms/channels | Easier decryption, tampering, or data substitution |
| **TOCTOU** | Recipient valid at approval yet offboarded before sending | Distributed after permissions were revoked |
| **Key misuse** | Using a signing public key for key transport off-policy | Key usage mismatch, cross-protocol risks |
| **Wrong HSM partition** | Sending wrapped key to another partition/slot | Key enters wrong trust domain or fails restore |
| **Compromised recipient** | Valid target entity yet host compromised | Secret still stealable upon receipt |

### 3.1. Public-Key Substitution Diagram

~~~mermaid
sequenceDiagram
    participant App as Sender / Data service
    participant Attacker as Attacker
    participant Registry as Trusted recipient registry
    participant Recipient as Legitimate recipient
    Attacker->>App: "I am Recipient B; here is my public key"
    Note over App,Attacker: Trusting keys from requests can wrap DEK for attacker
    App->>Registry: Lookup B + tenant + purpose + approved key version
    Registry-->>App: B identity + certified key + status + policy revision
    App->>Recipient: Authenticate endpoint / PoP per protocol if needed
    App->>App: Match recipient identity, key binding, authorization, freshness
    App-->>Attacker: Reject key mismatching registry
    App->>Recipient: Send wrapped DEK under verified key
~~~

**Decision point:** the sender **never pulls the target's public key from an untrusted message and assumes it belongs to the recipient**. Use an independent trust chain/registry/key binding with policies and revisions.

## 4. Recipient Verification Workflow Before Distribution

A **fail-closed** workflow can follow these steps:

1. **Classify the key:** is it a DEK, KEK, PSK, session secret, or private signing key? Is export/wrap allowed?
2. **Authenticate requester:** who requests sharing or granting? Do they hold rights to the data/tenant?
3. **Resolve recipient from trusted source:** recipient ID, tenant, organization, workload identity, environment, and purpose.
4. **Verify binding:** certificate/public key, key handle, HSM partition, or account principal belongs to the approved recipient.
5. **Check suitability:** algorithm, strength, key usage/EKU, chain, expiry, revocation, and proof of possession when needed.
6. **Authorize distribution:** exact `keyId/version`, recipient, purpose, data classification, duration, and key owner approval/quorum.
7. **Revalidate before execution:** confirm eligibility, key state, policy revision, and credential/recipient versions have not changed.
8. **Wrap/provision access:** execute via KMS/HSM or an approved protocol; never export raw KEKs off-policy.
9. **Binding and delivery:** attach recipient/context/operation ID to the envelope; send over an authenticated channel.
10. **Record receipts and audits:** who requested, who received, which key version, which decision/policy, timestamps, and real outcome.

~~~mermaid
flowchart TD
    Req[Distribution request + requester identity] --> P[Validate requester / tenant / data scope]
    P -->|Deny| X[Reject + audit]
    P -->|Allow| R[Resolve recipient in trusted registry]
    R --> ID[Authenticate identity + public key/cert binding]
    ID -->|Fail| X
    ID -->|Pass| S[Check expiry, revocation, key usage, key version]
    S -->|Fail| X
    S -->|Pass| A[Authorize recipient, purpose, classification, policy]
    A -->|Deny| X
    A -->|Allow| J[Revalidate before issuance; request binding]
    J -->|Stale| X
    J -->|Valid| K[KMS/HSM wrap / scoped grant / AKE]
    K --> D[Authenticated delivery + correlation ID]
    D --> Audit[Audit receipt + lifecycle tracking]
~~~

### 4.1. Order Is Not Mere Bureaucracy

If **KMS `Unwrap` or raw DEK export happens before authorization**, the secret already exited the protected boundary. Returning HTTP 403 afterward **does not retrieve** leaked bytes. Therefore authentication/authorization checks must execute **before sensitive cryptographic side effects**.

### 4.2. Never Treat the Registry as Invulnerable

Recipient registries need role-separated write access, versioned changes, approvals, auditing, and anti-**key substitution** controls. If an attacker can overwrite a partner's public key in the registry with theirs, lookups "succeed" while still delivering to the wrong target. Securing registry/key enrollment is part of securing key distribution.

## 5. Recipient Types and Matching Verification Methods

| Recipient | Common distributed items | Required verification |
| --- | --- | --- |
| **Internal workload** | KMS grants, wrapped DEK/PSK, session secrets | Workload identity, mTLS, tenant/purpose IAM, deployment/environment |
| **External partner** | Wrapped DEKs, public-key-encrypted messages | Organization/contract, certificate chain, public-key binding, key usage, expiry |
| **IoT device** | Per-device PSKs, key-agreement identities | Device enrollment, unique ID, credentials/attestation, firmware posture per risk |
| **End user** | Encrypted file keys, recovery capabilities | Strong AuthN, file/record permissions, account recovery policy, target device |
| **HSM partition / KMS tenant** | Wrapped key objects, imported keys, backups | Partition ID, ownership, attestation/approved transfer, operator/quorum |
| **Microservice API** | Tokens/grants or session keying material | Service identity, audience, mTLS/SPIFFE where used, least privilege |
| **CA / signing service** | Private-key handles or signing capability | Trust domain, certificate issuance authority, key usage, HSM policy |
| **Backup/DR environment** | Wrapped keys, restore capability | DR role, environment/region, recovery quorum, encryption context |

### 5.1. Distributing *Public Keys* vs. *Secret Keys* Has Different Goals

Public keys in principle **do not require confidentiality**, yet need **source authentication and key-to-identity binding**. If attackers swap a recipient's public key, they read secrets encrypted by the sender. If attackers swap a verification public key, they trick apps into accepting fake signatures.

Secret keys/DEKs/PSKs require confidentiality in transit and limiting recipients; the more parties hold raw keys, the harder trust and revocation become. **Never send private signing keys to verifiers**: verifiers need only trusted public keys/certificates.

### 5.2. One Recipient Holding Multiple Key Versions

A recipient may actively use `recipient-encryption-key/v3` while retaining `v2` to decrypt old data. For new distributions, use the **version approved for new receipts**, never blindly picking a `current` alias without state checks. Old payloads must reference exact versions or use formats enabling safe routing.

## 6. Verifying Certificates and Identity Binding via PKI

If a recipient presents an **X.509 certificate**, validation steps typically include:

1. **Trust anchor:** certificate chain leads to a policy-configured CA/trust anchor; never accept and trust a root CA sent by the recipient.
2. **Path validation:** signatures across certs, basic constraints, CA key usage, name constraints, policies, and algorithms per implementation.
3. **Validity:** `notBefore`/`notAfter` cover verification time; clock skew handling defined.
4. **Subject Alternative Name (SAN):** exact expected identity (DNS/IP/URI/SPIFFE ID...), never merely "Trusted" in text or arbitrary CNs.
5. **Extended Key Usage (EKU) and Key Usage:** certificate authorized for the **exact purpose**; key transport, TLS client/server auth, and code signing are distinct usages.
6. **Revocation:** CRL/OCSP or policy-required status mechanisms; never use revoked certs just because they are unexpired.
7. **Public key strength and algorithm:** RSA/ECDSA/Ed25519/X25519 per profile, with sufficiently strong curves/key sizes/parameters.
8. **Recipient authorization:** permitted tenant, service, data, and operation—**this step is not performed by certificate path validators**.

### 6.1. A Valid Chain Does Not Mean the Right Recipient

A CA can issue certificates to many partners. A valid certificate chain for `partner-B` does not authorize wrapping `partner-A`'s DEKs with it. Match the **SAN/subject to the recipient ID in the trusted registry**, then check **data/tenant permissions**.

### 6.2. TLS Certificates Differ From Key-Transport Certificates

mTLS certificates are for **authenticating transport channel endpoints**. Certificates carrying RSA public keys to **wrap DEKs** must carry key usage/algorithms suited to **key encipherment** and system policies. **Never automatically reuse one private key for TLS authentication, digital signatures, and key transport** unless permitted by profile: key separation lowers cross-protocol misuse risks.

Required EKU depends on certificate profile; never assume every RSA cert carries a "key wrapping" EKU. If a specialized profile mandates a specific EKU OID, **define it explicitly in policy**, validate it, and govern issuance.

### 6.3. SAN and SPIFFE IDs

A workload may be identified by a **URI SAN** like `spiffe://prod.example/ns/billing/sa/exporter` when the organization operates a corresponding trust domain and workload identity system. This value is trustworthy only when the certificate is authenticated by the **exact trust domain** and mapped to approved key-distribution rights.

Never treat a self-asserted `spiffe://...` string in a JSON request as identity proof, and never "substring match" so any URI containing `billing` passes.

### 6.4. Revocation and Unavailable Status Data

Certificates can be revoked prior to `notAfter`. Policies must define **how CRL/OCSP is fetched/checked, cache TTLs, network failures, and soft-fail/hard-fail per risk level**. For broad-scope DEK issuance, skipping revocation checks just to maintain availability is usually unwise.

A demo setting `setRevocationEnabled(false)` **is not complete recipient verification**. Production requires revocation status design and trust anchor/issuer updates.

## 7. Proof of Possession (PoP): Does the Recipient Truly Control the Key?

**Proof of possession** is evidence that the recipient can use the **private key corresponding** to a registered public key, or controls a key handle/capability per a designed protocol. PoP helps during enrollment or when senders want to avoid distributing secrets to misregistered public keys the recipient cannot actually use.

### 7.1. Challenge–Response Example

1. Server resolves the **recipient ID and public key already verified by registry/PKI**.
2. Server generates a **CSPRNG random challenge** with nonce, expiry, request ID, and domain separation.
3. Recipient signs the challenge using the **identity-proving private key** or executes the protocol-specified PoP mechanism.
4. Server verifies the proof with the **trusted public key**, checking unused challenge, expiry, and matching identity/tenant.
5. If valid, server proceeds with authorization and key distribution via the proper mechanism.

**Never automatically reuse the same key for both PoP signing and RSA-OAEP unwrapping** if policy forbids it. A design can separate **authentication keys** from **recipient encryption keys**, linking both via enrollment/trust binding records.

### 7.2. What PoP Proves—and Does Not Prove

| PoP can support | PoP **does not prove on its own** |
| --- | --- |
| The participant can use the matching private key/credential | That party has permission to read another tenant's data |
| Enrollment is not solely based on an uploaded public key | That the private key resides in an HSM or wasn't copied |
| Challenge was answered within an authenticated session | That the host is free from malware/attacker control |
| Recipient can unwrap a test object per protocol | That certificate chains, key usages, and revocation are valid |

**Proving key control alone does not prove the right entity.** If an attacker generates a key pair and signs a challenge they triggered, PoP passes yet **the key is not bound to a valid recipient**.

### 7.3. When PoP Is Built Into the Protocol

Some protocols like **mTLS with certificate-bound identities** or **authenticated key establishment** already incorporate private-key proofs and freshness. Never add redundant bespoke challenges that increase complexity and bugs. Pick **standard protocols, vetted libraries, and expected peer identities**; use separate PoP in key enrollment/ceremonies when required by policy.

## 8. Authorization: Is the Recipient Permitted to Receive *That Exact Key*?

A recipient with a genuine identity and valid public key may still **not be authorized** to receive a specific record's DEK. Recipient authorization must bind at least:

| Policy attribute | Example |
| --- | --- |
| `recipientId` | `partner-acquirer-07` |
| `recipientType` | `PARTNER_WORKLOAD` |
| `tenantScope` | `production/tenant-42` |
| `dataClassification` | `CONFIDENTIAL_PAYMENTS` |
| `purpose` | `SETTLEMENT_EXPORT` |
| `keyClass` | `DEK`, not root KEK |
| `allowedOperations` | `RECEIVE_WRAPPED_DEK` or `KMS_UNWRAP` |
| `recipientKeyId/version` | `partner-07-encryption/v3` |
| `issuer/trustDomain` | Approved trust domain or CA |
| `validFrom/until` | Relationship and receipt validity window |
| `policyRevision/approvalRef` | Approved, auditable change |

### 8.1. RACI: Who Makes Decisions?

| Role | Responsibilities |
| --- | --- |
| **Data owner** | Decides whether data may be shared, tenant/purpose/retention |
| **Key owner** | Defines key class, recipient scope, cryptoperiod, wrapping/export policy |
| **Security/PKI** | Trust anchors, certificate profiles, identity binding, revocation |
| **Key custodian / KMS operator** | Configures IAM/key grants, HSM controls, executes approved workflows |
| **Distribution service** | AuthN/AuthZ, recipient checks, request binding, wrapping/delivery, auditing |
| **Recipient admin** | Manages private keys/endpoints, rotation, receiving environment security |
| **Auditor** | Verifies evidence and drift; holds no default `Decrypt` permission |

**Never grant raw KEKs or `DeleteKey` just because a recipient may read a few ciphertexts.** Enforce **least privilege scoped by tenant/service/operation/time**; for root-key distribution, key exports, or trust-root changes, require **quorum approvals** per risk tier.

### 8.2. Cross-Tenant Authorization

If a shared KMS KEK serves multiple tenants, a principal with `Unwrap` on that KEK **is not permitted** to unwrap every tenant's records. Application resource authorization and KMS encryption context/tenant binding (if supported) must work together to prevent **confused deputy**.

### 8.3. Permission Lifecycle Is Independent of Key Lifecycle

A recipient's contract may end today while the KEK remains active for three more months. **Recipient authorization expiry/revocation** must be checked separately from **key cryptoperiods**. Conversely, an authorized recipient must not request revoked keys or keys past `newUseUntil` for new distributions.

## 9. Channels and Mechanisms to Distribute Keys to the Right Recipient

**Never design distribution as "just send secrets over HTTPS".** HTTPS authenticates and protects the channel when configured properly, yet whether secrets should leave KMS/HSM, which recipients are allowed, how keys are wrapped, and post-receipt persistence still require design decisions.

| Option | When appropriate | Recipient verification & limits |
| --- | --- | --- |
| **KMS grant/permission** | Workload uses keys via API without raw KEK | IAM principal, tenant/conditions, key ID/version, grant lifetime, audit |
| **KMS/HSM wrap DEK** | Sending wrapped DEKs to authorized systems | Recipient key binding or provider context, wrap mechanism, key version |
| **HPKE (RFC 9180)** | Standardized hybrid public-key encryption suite | Recipient public key must be verified/authorized, context/`info` binding, standard library |
| **CMS EnvelopedData / JWE** | Standard key/content exchange for PKI/web ecosystems | Certificate/JWK trust, alg allowlist, `kid`/recipient binding, replay defense |
| **Authenticated TLS/mTLS** | Sending provisioned secrets between trusted endpoints | Chain + expected identity, E2E boundary, authz, and secret lifecycle |
| **Authenticated (EC)DH/handshake** | Two peers establishing session secrets | Peer authentication, anti-MITM, HKDF/key schedule, transcript binding |
| **HSM-to-HSM secure transfer** | Moving/backing up key objects per policy | Partition/recipient HSM identity, wrapped transfer, operator approval, evidence |
| **PSK provisioning** | Devices/partners under evaluated protocols | Per-device identity, secure enrollment, unique keys, rotate/revoke |

### 9.1. Never Wrap Root KEKs Like Ordinary DEKs

A high-level **KEK** protecting many DEKs has a wide blast radius. If policy demands non-extractable KEKs, **never export raw KEKs simply because one recipient was granted data read access**. Across environments, consider **KMS grants, secure HSM import/transfer, rewrapping, or issuing narrow-scope DEKs** instead of spreading root keys.

### 9.2. Public-Key Encryption Does Not Replace Trust

RSA-OAEP, HPKE, or JWE can encrypt for a recipient's public key, yet if that public key belongs to an attacker, strong algorithms **deliver the secret securely to the attacker**. Coupling cryptography with **PKI/registries, authorization proof, and exact recipient key versions** is mandatory.

### 9.3. Never Design Custom Key Agreement

With ECDH/X25519, both sides compute a shared secret, yet if **exchanged public keys are unauthenticated**, attackers execute MITM attacks. Use **TLS 1.3 or an evaluated AKE protocol**, standard key schedules/KDFs with context separation; never arbitrarily use raw ECDH secrets directly as AES keys.

## 10. Binding Recipients Into Envelopes and Anti-Replay

When distributing **wrapped DEKs** or grants, an envelope might contain:

~~~json
{
  "formatVersion": 2,
  "operationId": "dist-20261128-0012",
  "issuer": "payments-key-distributor",
  "recipientId": "partner-acquirer-07",
  "recipientKeyId": "partner-07-encryption",
  "recipientKeyVersion": "v3",
  "recipientKeyFingerprint": "<verified-public-key-digest>",
  "tenantScope": "production/tenant-42",
  "purpose": "SETTLEMENT_EXPORT",
  "dataKeyRef": "invoice-batch-2026-11-28/dek-01",
  "wrappingAlgorithm": "APPROVED_HPKE_SUITE_OR_KMS_BLOB",
  "wrappedDek": "<base64-of-wrapped-dek>",
  "issuedAt": "2026-11-28T03:00:00Z",
  "expiresAt": "2026-11-28T03:10:00Z",
  "policyRevision": 17,
  "evidenceRef": "recipient-approval-1093"
}
~~~

**Data is an illustrative schema**, not a standard JWE/HPKE/KMS API. Placeholders are not valid ciphertexts. `recipientKeyFingerprint` is the digest of the **approved public key**, never a fingerprint made by exporting raw private keys/KEKs.

### 10.1. Metadata Must Be Protected From Modification/Swapping

If an attacker alters `recipientId`, `tenantScope`, `purpose`, or `keyVersion` in headers while the wrapped DEK remains accepted, **confusion or unauthorized distribution** can result.

**Cryptographically bind** context to messages via AEAD AAD, appropriate HPKE `info`/AAD, protected protocol transcript/recipient headers, or **KMS encryption context** per provider semantics. **Never assume basic AES-KW has AAD**; when wrapping mechanisms lack context binding, use **trusted containers/authorization** and protocol-level integrity measures against header swapping.

### 10.2. Exact Versions, Never Just Aliases

Recipient public keys and sender KEKs rotate. Every envelope/receipt must identify the **exact key identity/version** or carry a blob for trusted provider routing. A `current` alias can change after approval; it is not proof of which specific material was used.

### 10.3. Replay Protection and Expiry

A wrapped DEK validly issued to a recipient yesterday **does not become harmless today**. Depending on the threat model:

- Use unique `operationId` or `messageId`.
- Include `issuedAt`, `expiresAt`, expected audience/purpose.
- If single-use, store **single-use/consumption state** transactionally.
- Bound KMS permissions/grants by TTL/scope and revoke when unneeded.
- Prevent re-accepting envelopes after recipient offboarding or key revocation.

**Header TTLs work only if recipients/protocols check and enforce them**, and do not make ciphertexts undecryptable past expiry if private keys/DEKs were already captured. **Revocation never erases secret copies the recipient already obtained.**

## 11. Identities, Keys, and Authorizations Can Change Mid-Flight

**TOCTOU (time-of-check to time-of-use)** happens when the system approves a recipient under one state, yet **before execution**, certificates/key versions, IAM, tenant ownership, or partner status are revoked/changed.

Secure distribution requires:

1. Binding approvals to **request digests**, recipient ID, exact key/version, tenant, data classification, action, policy revision, and expiry.
2. Before KMS `Wrap` or issuing grants, **revalidating** recipient status, key suitability, trust, and permissions.
3. Avoiding trusting caches beyond acceptable revocation/rotation windows.
4. Using **compare-and-swap/conditional issuance** or transactions over recipient/grant state where supported.
5. Recording evidence post-issuance and reconciling **actual provider responses** against requests.

### 11.1. Race Condition Example

At 10:00, recipient `partner-07` is under contract using key `v3`. At 10:02, key `v3` is revoked due to an incident. At 10:03, a worker processes the request approved at 10:00. Without revalidating, the DEK could be wrapped for a compromised key.

**Mitigation:** check at execution time, issue short-lived permits bound to policy revision and key version, and invalidate state upon revocation.

### 11.2. No Default Distributed Transaction Across Registry, KMS, and Network

KMS may succeed in creating a grant before the response times out; a recipient may receive a wrapped DEK while the audit service fails. Use **idempotency/operation IDs, reconciliation, and audit receipts**, avoiding blind retries or raw secret copies to "guarantee redelivery".

## 12. Java 17: Verifying Certificate Binding Before Key Wrapping

The following example **only illustrates the recipient certificate verification layer for RSA key transport**. It validates the **PKIX certificate path, sufficient RSA public key strength, key usage for key encipherment, matching URI SAN identity**, and EKU if required by profile.

**Important:** the example **does not call KMS, does not distribute DEKs, and intentionally disables revocation so it can run offline**. Never use verbatim in production; production requires **CRL/OCSP/PKIXRevocationChecker** or organizational status/trust mechanisms, properly profiled certificates, managed trust anchors, and **separate authorization** over tenants/DEKs. The code never fetches certificates from untrusted sources or creates trust anchors from the recipient's own certificate.

~~~java
import java.security.cert.CertPath;
import java.security.cert.CertPathValidator;
import java.security.cert.CertificateFactory;
import java.security.cert.PKIXParameters;
import java.security.cert.TrustAnchor;
import java.security.cert.X509Certificate;
import java.security.interfaces.RSAPublicKey;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Date;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class RecipientCertificateCheck {
    private static final int SAN_URI = 6;
    // X.509 KeyUsage bit #2 = keyEncipherment, for this RSA wrap profile.
    private static final int KEY_ENCIPHERMENT_BIT = 2;

    // intermediates ordered leaf -> issuer -> ... (excluding root).
    static void validateForRsaKeyTransport(
            X509Certificate recipientLeaf,
            List<X509Certificate> intermediates,
            X509Certificate configuredTrustRoot,
            String expectedRecipientUri,
            String requiredEkuOid,
            Instant now) throws Exception {
        Objects.requireNonNull(recipientLeaf);
        Objects.requireNonNull(intermediates);
        Objects.requireNonNull(configuredTrustRoot);
        Objects.requireNonNull(now);
        if (expectedRecipientUri == null || expectedRecipientUri.isBlank()) {
            throw new IllegalArgumentException("Missing trusted recipient ID");
        }

        recipientLeaf.checkValidity(Date.from(now));
        if (!(recipientLeaf.getPublicKey() instanceof RSAPublicKey rsa)
                || rsa.getModulus().bitLength() < 3072) {
            throw new SecurityException("Unsupported recipient RSA key");
        }

        boolean[] usage = recipientLeaf.getKeyUsage();
        if (usage == null || usage.length <= KEY_ENCIPHERMENT_BIT
                || !usage[KEY_ENCIPHERMENT_BIT]) {
            throw new SecurityException("Key encipherment not permitted");
        }

        boolean matchingSan = false;
        Collection<List<?>> names =
                recipientLeaf.getSubjectAlternativeNames();
        if (names != null) {
            for (List<?> san : names) {
                if (san.size() >= 2
                        && san.get(0) instanceof Integer type
                        && type == SAN_URI
                        && expectedRecipientUri.equals(san.get(1))) {
                    matchingSan = true;
                }
            }
        }
        if (!matchingSan) {
            throw new SecurityException("Recipient URI SAN mismatch");
        }

        if (requiredEkuOid != null) {
            List<String> ekus = recipientLeaf.getExtendedKeyUsage();
            if (ekus == null || !ekus.contains(requiredEkuOid)) {
                throw new SecurityException("Recipient EKU mismatch");
            }
        }

        List<X509Certificate> pathCerts = new ArrayList<>();
        pathCerts.add(recipientLeaf);
        pathCerts.addAll(intermediates);
        CertificateFactory factory =
                CertificateFactory.getInstance("X.509");
        CertPath path = factory.generateCertPath(pathCerts);
        PKIXParameters params = new PKIXParameters(
                Set.of(new TrustAnchor(configuredTrustRoot, null)));
        params.setDate(Date.from(now));

        // OFFLINE DEMO ONLY. Production requires revocation policy
        // and CRL/OCSP checks or equivalent mechanisms.
        params.setRevocationEnabled(false);
        CertPathValidator.getInstance("PKIX").validate(path, params);
    }

    // Caller proceeds to check verified recipient ID,
    // tenant/resource authorization, key version, approval, and state.
}
~~~

### 12.1. Notes When Applying This Code

- **`configuredTrustRoot`** must be pre-configured by authorized operators/PKI, never accepted arbitrarily from request senders.
- **`expectedRecipientUri`** must come from a **trusted recipient registry/authorization decision**, not a client-modifiable field.
- **`keyEncipherment`** fits the RSA key-transport profile in this example; certificates for EC agreement, mTLS, or signatures need **different checks**.
- **`requiredEkuOid`** must match the EKU defined by certificate issuance policy. If the profile requires an EKU yet the caller passes `null`, an outer policy gate must block it.
- **Use the exact verified key:** the public key used to wrap the DEK must be the exact public key inside the verified certificate/registry (or have an approved binding to it). Never validate certificate A and then encrypt with public key B from a client payload.
- **`setRevocationEnabled(false)`** is a **critical limitation**: used to demonstrate offline PKIX, **not a safe general configuration**.
- Code does not verify PoP, assess HSM/non-extractability, authorize DEKs, or guard against all cross-protocol issues.
- In standard mTLS/HTTPS systems, prefer **standard TLS stacks with endpoint identity verification** rather than writing a partial certificate checker that inadvertently skips hostname/revocation checks.

**This is a technical verification layer**, not the complete decision of "which key may the recipient receive". Valid certificate verification must still **link to key-issuance policy** and recipient state at wrap time.

## 13. Java 17: Binding a DEK to the Exact Recipient via RSA-OAEP

The code below illustrates **RSA-OAEP key transport** with a recipient record **already verified by a trusted registry/authorization service**. It does not replace mTLS/PKIX and involves no real KMS:

- Sender **never accepts arbitrary public keys from clients**, retrieving keys from `RecipientBinding` verified at the trust layer.
- Before wrapping, sender checks **verified identity, tenant, recipient status, scope, expiry, and key version**.
- Uses RSA-OAEP with **SHA-256 for both OAEP digest and MGF1**, placing **recipient ID, tenant, version, and domain separator** in the OAEP label.
- Receiver must decrypt with the matching private key and exact **context**; tampering with context fails decryption.
- Both sides use **dedicated RSA KeyPairs for key transport**; e.g., never reusing them to sign approvals or authenticate TLS.

**Warning:** this illustrates **a principle**, not a production distribution protocol. In practice, prefer **HPKE/CMS/JWE, KMS/HSM, or evaluated protocols** with authenticated delivery and replay protection. RSA-OAEP **protects DEK confidentiality for the recipient**, **does not authenticate the sender's identity**, and does not prove the receiver is authorized to read business data.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.Key;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.interfaces.RSAPublicKey;
import java.security.spec.MGF1ParameterSpec;
import java.time.Instant;
import java.util.Arrays;
import java.util.Objects;
import javax.crypto.BadPaddingException;
import javax.crypto.Cipher;
import javax.crypto.spec.OAEPParameterSpec;
import javax.crypto.spec.PSource;

public final class VerifiedRecipientDeliveryDemo {
    private static final SecureRandom RNG = new SecureRandom();

    // Binding must come from verified registry + identity + authorization.
    record RecipientBinding(
            String recipientId,
            String tenant,
            String publicKeyVersion,
            PublicKey wrappingPublicKey,
            Instant permissionExpiresAt,
            boolean identityVerified,
            boolean allowedToReceiveDek) {}

    record Delivery(
            String recipientId,
            String tenant,
            String wrappingKeyVersion,
            byte[] wrappedDek) {
        Delivery {
            wrappedDek = Objects.requireNonNull(wrappedDek).clone();
        }
        @Override public byte[] wrappedDek() {
            return wrappedDek.clone();
        }
    }

    static void writeField(DataOutputStream out, String value)
            throws Exception {
        byte[] data = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(data.length);
        out.write(data);
    }

    static byte[] recipientContext(
            String recipientId, String tenant, String version)
            throws Exception {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(buffer);
        writeField(out, "KEY-DISTRIBUTION/DEK-TRANSPORT/V1");
        writeField(out, recipientId);
        writeField(out, tenant);
        writeField(out, version);
        out.flush();
        return buffer.toByteArray();
    }

    static Cipher oaep(
            int mode, Key key, byte[] context) throws Exception {
        OAEPParameterSpec spec = new OAEPParameterSpec(
                "SHA-256", "MGF1", MGF1ParameterSpec.SHA256,
                new PSource.PSpecified(context));
        Cipher cipher = Cipher.getInstance("RSA/ECB/OAEPPadding");
        cipher.init(mode, key, spec);
        return cipher;
    }

    static Delivery issue(
            RecipientBinding verifiedRecipient,
            String requestedRecipientId,
            String requestedTenant,
            byte[] rawDek,
            Instant now) throws Exception {
        Objects.requireNonNull(verifiedRecipient);
        Objects.requireNonNull(rawDek);
        Objects.requireNonNull(now);
        if (!verifiedRecipient.identityVerified()
                || !verifiedRecipient.allowedToReceiveDek()
                || !verifiedRecipient.recipientId()
                        .equals(requestedRecipientId)
                || !verifiedRecipient.tenant().equals(requestedTenant)
                || verifiedRecipient.publicKeyVersion() == null
                || verifiedRecipient.publicKeyVersion().isBlank()
                || verifiedRecipient.wrappingPublicKey() == null
                || !(verifiedRecipient.wrappingPublicKey()
                        instanceof RSAPublicKey rsa)
                || rsa.getModulus().bitLength() < 3072
                || verifiedRecipient.permissionExpiresAt() == null
                || !now.isBefore(
                        verifiedRecipient.permissionExpiresAt())
                || rawDek.length != 32) {
            throw new SecurityException("Recipient policy denied");
        }

        byte[] label = recipientContext(
                requestedRecipientId, requestedTenant,
                verifiedRecipient.publicKeyVersion());
        byte[] wrapped = oaep(
                Cipher.ENCRYPT_MODE,
                verifiedRecipient.wrappingPublicKey(),
                label).doFinal(rawDek);
        return new Delivery(
                requestedRecipientId, requestedTenant,
                verifiedRecipient.publicKeyVersion(), wrapped);
    }

    // Receiving side: key belongs to recipient; never share private key with sender.
    static byte[] receive(
            Delivery delivery,
            Key recipientPrivateKey,
            String trustedRecipientId,
            String trustedTenant,
            String expectedKeyVersion) throws Exception {
        Objects.requireNonNull(delivery);
        if (!delivery.recipientId().equals(trustedRecipientId)
                || !delivery.tenant().equals(trustedTenant)
                || !delivery.wrappingKeyVersion().equals(expectedKeyVersion)) {
            throw new SecurityException("Recipient context mismatch");
        }
        byte[] label = recipientContext(
                trustedRecipientId, trustedTenant, expectedKeyVersion);
        return oaep(Cipher.DECRYPT_MODE, recipientPrivateKey, label)
                .doFinal(delivery.wrappedDek());
    }

    public static void main(String[] args) throws Exception {
        // DEMO ONLY: recipient generates keypair; production keys may sit in HSM.
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(3072, RNG);
        KeyPair recipientKeys = generator.generateKeyPair();

        Instant now = Instant.parse("2026-11-28T03:00:00Z");
        RecipientBinding fromTrustedRegistry = new RecipientBinding(
                "partner-07", "tenant-42", "v3",
                recipientKeys.getPublic(), now.plusSeconds(600),
                true, true);

        byte[] dek = new byte[32];
        RNG.nextBytes(dek);
        byte[] recovered = null;
        try {
            Delivery delivery = issue(
                    fromTrustedRegistry, "partner-07",
                    "tenant-42", dek, now);
            recovered = receive(
                    delivery, recipientKeys.getPrivate(),
                    "partner-07", "tenant-42", "v3");
            if (!Arrays.equals(dek, recovered)) {
                throw new AssertionError("DEK recovery mismatch");
            }

            // Recipient/tenant metadata swapped, keeping RSA blob unchanged.
            Delivery wrongTenant = new Delivery(
                    delivery.recipientId(), "tenant-99",
                    delivery.wrappingKeyVersion(),
                    delivery.wrappedDek());
            boolean blocked = false;
            try {
                receive(wrongTenant, recipientKeys.getPrivate(),
                        "partner-07", "tenant-99", "v3");
            } catch (BadPaddingException expected) {
                blocked = true; // OAEP label mismatch.
            }
            if (!blocked) {
                throw new AssertionError("Wrong recipient context accepted");
            }

            // Sender refuses issuing DEK for unapproved recipient ID.
            boolean denied = false;
            try {
                issue(fromTrustedRegistry, "attacker-recipient",
                        "tenant-42", dek, now);
            } catch (SecurityException expected) {
                denied = true;
            }
            if (!denied) {
                throw new AssertionError("Untrusted recipient accepted");
            }
            System.out.println("Recipient binding demo: PASS");
        } finally {
            Arrays.fill(dek, (byte) 0);
            if (recovered != null) {
                Arrays.fill(recovered, (byte) 0);
            }
        }
    }
}
~~~

### 13.1. Why Does the Example Bind Context Into the OAEP Label?

OAEP has a **label** parameter verified during decryption. Constructing the label using **length-prefixed fields and a domain separator** helps the receiver detect an envelope attached to the wrong recipient/tenant/version when checked against the right context. This complements the policy of **fetching verified public keys from a registry**.

**An OAEP label is not a sender signature**, does not defend against someone crafting a brand-new ciphertext using the recipient's public key, and does not replace authenticated transport or application authorization. Not every vendor/KMS API supports custom OAEP labels; verify interoperability and format standards before relying on it.

### 13.2. What the Code Does *Not* Yet Guarantee

- `identityVerified` and `allowedToReceiveDek` **are simulated trusted results**, never to be accepted verbatim as `true` from client inputs.
- `wrappingPublicKey` in the binding must **be verified by PKIX/registry**, never swapped for a client-supplied public key after decision approval. The 3072-bit RSA check in the demo checks minimum strength only, not certificate validation.
- The code does not verify PKIX, revocation, PoP, issuer, key usage, trust domain, KMS IAM, approvals, or root-KEK export policies; those belong in the **policy/PKI/KMS workflow**.
- `permissionExpiresAt` is checked at send time, yet cannot **delete the DEK** from the device post-receipt. There is no replay store/one-time envelope.
- Demo RSA private keys are generated inside the JVM, **not non-extractable HSM keys**.
- The code uses `RSA/ECB/OAEPPadding` as a JCA transformation name; `"ECB"` here is a provider naming convention for RSA, **not a recommendation for AES-ECB**.
- Zeroing `dek` is **best effort** and does not guarantee erasing copies inside JVM/providers. Production should limit raw DEK lifetimes.
- Production distributions should use **standardized formats/protocols**, key version/issuer/sender authentication, rate limits, auditing, and uniform error handling.

## 14. Recipients in KMS/HSM and Envelope Encryption

In **envelope encryption**, DEKs encrypt data via AEAD and KEKs protect DEKs; recipients can receive **wrapped DEKs or unwrap capabilities**. The choice depends on the **recipient's trust boundary** and KMS permissions.

~~~mermaid
sequenceDiagram
    participant Requester as Caller / business workflow
    participant Sender as Data service
    participant Registry as Recipient registry + policy
    participant KMS as KMS/HSM holding KEK
    participant Recipient as Verified recipient
    Requester->>Sender: Request sharing data/DEK
    Sender->>Registry: AuthZ caller, tenant, recipient, purpose
    Registry-->>Sender: Approved identity + public key/version + constraints
    Sender->>Recipient: Authenticated handshake / PoP if needed
    Recipient-->>Sender: Identity/capability proof
    Sender->>Registry: Revalidate before distribution
    Registry-->>Sender: Fresh permission + policy revision
    Sender->>KMS: Wrap scoped DEK / issue limited grant
    KMS-->>Sender: Wrapped blob / grant reference
    Sender->>Recipient: Authenticated delivery + bound metadata
    Sender->>Registry: Audit exact key, recipient, scope, outcome
~~~

### 14.1. Distributing DEKs Is Not Distributing KEKs

If data belongs to tenant A and a partner only needs to decrypt one batch, **never hand over the entire tenant's raw KEK**. Provide a **batch-scoped DEK wrapped for the recipient's key** or a scoped capability; the exact design depends on architecture and sharing policies.

### 14.2. KMS `Unwrap` Does Not Decide Which Records Belong to Which Recipient

A service holding KMS `Unwrap` permissions must still obey **data owner authorization, tenant binding, classification, and purpose**. If the service accepts caller-supplied wrapped DEKs and unwraps unconditionally, it becomes a **confused deputy**.

### 14.3. Encryption Context/AAD

Where KMS supports **encryption context**, pass trusted context binding `tenantId`, `purpose`, resource, or recipient per provider semantics. When DEKs are wrapped with basic AES-KW **lacking AAD**, use integrity-protected containers/protocols and authorization to guard contextual metadata.

**Data AAD** of AES-GCM ciphertexts is a separate layer. Data-layer AAD does not replace authenticated recipient identity when provisioning DEKs.

### 14.4. HSM Partitions and Recipient Custody

When the recipient is an HSM partition in another system, verify **partition identity, target HSM provenance, import/transfer support, exportability, and operator permissions**. A key protected inside a source HSM yet imported via a host holding the raw key **is not equivalent to HSM-to-HSM secure transfer**.

## 15. mTLS, Workload Identity, and Service-to-Service Distribution

When the recipient is a microservice, **mTLS** helps authenticate both endpoints. Yet a successful mTLS connection still requires **identity → authorization mapping**:

1. TLS stack checks trust anchor/certificate chain, validity, key usage, and identity per profile.
2. Application extracts **verified peer identity** from trusted TLS/security context, never self-asserted headers.
3. Policy engine checks **recipient service, tenant, audience, purpose, operation, and key type**.
4. When distributing key references/grants, credentials are scoped to the specific workload, short-lived, with explicit key versions.
5. Audits correlate mTLS identity, distribution request, key ID/version, and KMS outcome.

### 15.1. "Inside the Same VPC" Is Not an Identity

Private networks, VPCs, Kubernetes namespaces, and source IPs **do not guarantee cryptographic identity**. DNS/routes/service-mesh configs can change. Enforce **TLS endpoint identity**, IAM/workload identity, and resource/tenant permissions; network isolation is a secondary defense layer.

### 15.2. Forward Proxies and TLS Termination

If TLS terminates at a gateway/proxy, the backend needs a **trusted way to receive verified client identity** from the proxy: protected internal links, header-stripping configs against spoofing, trust boundary policies, or evaluated identity propagation mechanisms. **Never accept `X-Recipient-Id` from the Internet simply because the proxy also sets a header with that name.**

### 15.3. Never Tie Key Distribution to Unstable Names

Workload identities can be URI SANs, service accounts, namespaces, and trust domains; instance IDs, pod IPs, and hostnames fluctuate during autoscaling. Mappings must separate **long-lived workload identities** from **ephemeral instances**, ensuring rollouts/rotations never issue DEKs to the wrong workload.

## 16. Enrollment, Rotation, Offboarding: Recipient Lifecycle

Recipients also have **their own lifecycle**, not just key material:

~~~mermaid
flowchart TD
    Request[Recipient enrollment request] --> Verify[Identity proofing + key binding]
    Verify --> Policy[Authorize tenant/purpose/key type]
    Policy --> Active[Recipient ACTIVE with exact key version]
    Active --> Rotate[Rotate recipient public key/cert]
    Rotate --> Overlap[Controlled overlap for old envelopes]
    Overlap --> Active
    Active --> Suspended[Suspend / revoke recipient permission]
    Suspended --> Assess[Audit grants, cached secrets, issued envelopes]
    Assess --> Retire[Offboard / expire / destroy per policy]
~~~

### 16.1. Enrollment and Key Registration

When a recipient registers a public key, require **identity proofing**, evidence/approvals per risk tier, certificate validation, PoP if needed, key usage checks, and pinning/registry update audits. **Never permit unauthenticated or weakly authorized `PUT /recipient/key` APIs** to swap public keys and keep issuing DEKs to the new key.

### 16.2. Recipient Public Key Rotation

Switching from `recipient-key/v2` to `v3` requires:

- Verifying **`v3` belongs to the same valid recipient** and is approved for new distributions.
- Publishing `v3` via a trusted registry/channel, never just an emailed PEM.
- Switching primary to **new distributions**, while retaining old-envelope opening via `v2` if policy allows.
- Tracking **key references in issued envelopes**, retention, and controlled rollback.
- Revoking `v2` if exposed; avoid overlap in compromise scenarios.

### 16.3. Offboarding a Recipient

When a partner's contract ends:

1. Stop issuing new grants/wrapped DEKs to the recipient.
2. Revoke KMS IAM/grants, tokens, and certificates/trust bindings as appropriate.
3. Account for **issued or cached secret copies** the recipient may still retain.
4. Assess DEKs/KEKs and data needing **rotation/re-encryption** to restrict future access.
5. Safeguard backups and retention obligations, reporting termination/incidents per contract.

**Revocation does not pull back secrets already clearly received by the recipient.** If they retain the DEK and old ciphertexts, they can still decrypt matching data regardless of sender-side IAM blocks.

## 17. Multi-Recipient Distribution: Multiple Recipients for the Same Data

A document shared among three organizations can be encrypted **once with a DEK**, then the DEK wrapped **separately for each recipient's public key**. A design can look like:

~~~text
              AEAD_Encrypt(DEK, document)
                       |
                   Ciphertext
                       |
        +--------------+---------------+
        |              |               |
 Wrap DEK for A   Wrap DEK for B   Wrap DEK for C
  public key A     public key B     public key C
        |              |               |
  Wrapped DEK A    Wrapped DEK B    Wrapped DEK C
~~~

### 17.1. What Must Be Verified for Each Recipient?

**Every recipient must be verified independently**: identity, key version, key usage, policy scope, expiry, and trust status. One valid recipient never authorizes duplicating wrapped DEKs for every name in a recipient list. Use **domain/context binding** so each encrypted key entry ties to its exact intended recipient.

### 17.2. Adding a New Recipient

If the DEK is uncompromised and policy allows, the system can wrap the **same DEK** for a new recipient without re-encrypting the data. However, this **expands the set of parties able to decrypt all ciphertexts under that DEK**, requiring data owner approval, auditing, and blast-radius awareness.

### 17.3. Removing a Recipient

Deleting recipient A's wrapped DEK from the database **does not make A lose the ability to read copies already downloaded**. To block reading **future** data, consider a **new DEK, re-encrypting**, splitting documents into new versions, and halting sending new ciphertexts to A. Data A already held previously cannot be remotely erased via cryptography alone.

### 17.4. Avoid Sharing One PSK Across Multiple Recipients

A shared PSK across systems causes pain when one recipient leaks or is revoked; all other recipients may have to rotate keys. For devices/partners, prefer **dedicated per-recipient secrets/keys** or suitable authenticated key establishment protocols, unless group/multicast designs feature vetted membership management.

## 18. Attestation and Recipient Security Posture

In some environments, verifying "right identity" is not enough. Policy may require the recipient to hold private keys inside a **TPM, HSM, secure enclave, or trusted execution environment**.

**Remote attestation** can support evaluating hardware/configuration boundaries and measured boot states per device model, yet know:

- Which **device/instance or key** does attestation evidence bind to?
- Are roots of trust, verifiers, freshness/nonces, and measurement policies trustworthy?
- Does the report prove the DEK-receiving private key **is non-exportable**, or only attest the image/firmware?
- Is there binding between the **attested key, recipient identity, and public encryption key**?
- At distribution time, is the attestation fresh and unrevoked?

**Attestation does not grant data access rights on its own** and cannot prevent an authorized recipient from deliberately copying plaintext outward. It is an auxiliary **assurance signal**; identity, authorization, and protocol binding remain essential.

### 18.1. Do Not Over-Trust Soft Assumptions

A virtual HSM might be a hardware-backed partition or a software token on a VM. Seeing a working PKCS#11 API **does not prove** the recipient holds private keys inside a hardware security boundary. Require provider/device evidence and matching verification policies.

### 18.2. When Attestation Is Absent

Never set `recipientAttested=true` merely because an app sent a valid certificate. If a risk tier does not demand attestation, record **`NOT_REQUIRED`**; if required without evidence, **deny** or route through an approved exception workflow.

## 19. Auditing and Recipient Decision Evidence

For a critical distribution request, auditing should at minimum answer:

| Evidence category | Recommended attributes |
| --- | --- |
| **Intent** | `requestId`, key ID/version/class, purpose, tenant/data scope |
| **Requester** | Authenticated principal, data permissions, approval reference |
| **Recipient** | ID/trust domain, type, verified public key fingerprint/version |
| **PKI/identity** | Issuer/trust profile, cert serial/fingerprint, validation status/expiry |
| **Authorization** | Policy revision, role constraints, decision, approver/quorum if needed |
| **Issuance** | KMS/HSM operation ID, wrapping mechanism, grant scope and TTL |
| **Delivery** | Channel type, recipient endpoint identity, receipt/ack, retry/reconcile state |
| **Lifecycle** | Recipient/key rotation, revocation/offboarding, dependent envelopes |
| **Outcome** | Success/deny, error class, timestamp/clock source, audit integrity |

### Illustrative Event JSON

~~~json
{
  "eventType": "KEY_DISTRIBUTION_ISSUED",
  "requestId": "dist-20261128-0012",
  "requesterPrincipal": "billing-exporter",
  "recipientId": "partner-acquirer-07",
  "recipientTrustDomain": "partner-registry-approved",
  "recipientKeyId": "partner-07-encryption",
  "recipientKeyVersion": "v3",
  "recipientKeyFingerprint": "sha256:<public-key-digest>",
  "recipientVerification": "PKIX_AND_POLICY_VERIFIED",
  "keyClass": "DEK",
  "tenantScope": "production/tenant-42",
  "purpose": "SETTLEMENT_EXPORT",
  "wrappingMechanism": "RSA-OAEP-SHA256",
  "senderKeyRef": "data-dek-batch-08",
  "policyRevision": 17,
  "recipientApprovalRef": "recipient-approval-1093",
  "kmsOperationRef": "kms-wrap-9032",
  "deliveryState": "DELIVERED",
  "recordedAt": "2026-11-28T03:00:00Z"
}
~~~

Values are illustrative only. `PKIX_AND_POLICY_VERIFIED` must rest on **actual validation evidence and decisions**; never write a success label if revocation/identity checks per policy were skipped. `senderKeyRef` in the example is a **DEK reference**, not a secret.

### 19.1. Safe Audits Contain No Key Material

**Never log** private keys, raw DEKs/KEKs/PSKs, unwrapped secrets, plaintexts, PINs, bearer tokens, challenge secrets, or partner sensitive data. Public-key fingerprints, tenant IDs, and recipient metadata can still be **sensitive structural/traffic-frequency info**: apply read RBAC, retention, and redaction.

### 19.2. Evidence Integrity

A `status=VERIFIED` field can be altered if attackers have write access to audits/inventories. Use **protected append-only logs, signed events/hash-chains with proper trust anchors, independent provider audit checks, and role-separated write permissions**. A SHA-256 digest of a record **is not immutable** if an attacker can modify both the record and its digest.

### 19.3. Timestamps and Cryptoperiods

Separate `requestedAt`, `validatedAt`, `issuedAt`, `deliveredAt`, and `acknowledgedAt` (if available). A distribution may be **approved** before a recipient key is revoked yet **executed** afterward; auditing only the approval timestamp hides TOCTOU. Keep timestamps in UTC from trusted clocks, linking request and provider operation IDs.

## 20. Idempotency, Retries, and Delivery Failures

A distribution service might successfully issue a wrapped DEK/grant before a **network response drops**. Bad retries can issue duplicate grants, replay expired secrets, or make audits claim "FAIL" even though the recipient received it.

### 20.1. Suggested State Machine

~~~text
RECEIVED
  -> AUTHENTICATED
  -> RECIPIENT_VERIFIED
  -> AUTHORIZED
  -> WRAPPED_OR_GRANTED
  -> DELIVERY_ATTEMPTED
  -> DELIVERED / ACKNOWLEDGED
  -> CLOSED

From any step:
  DENIED / EXPIRED / REVOKED / NEEDS_RECONCILIATION
~~~

Never treat `DELIVERED` as meaning the recipient used the secret properly or wiped temporary copies. `ACKNOWLEDGED` is only protocol or business proof depending on design.

### 20.2. Retry Invariants

- Stable `requestId` and **canonicalized/hashed** request payload, preventing recipient or key-version changes.
- Before retrying, verify **recipient remains active**, grant is unrevoked, and policy revision remains valid.
- When KMS APIs support **idempotency tokens**, use them per actual semantics; otherwise query operation state before creating extra grants.
- Never drop raw DEKs into queues/dead-letter queues just to "avoid losing messages".
- Never silently switch recipient key versions across retries; if the registry rotated keys, **re-authorize and re-bind the request**.
- Never return plaintexts/wrapped keys to callers lacking permission to see results.

### 20.3. Unresponsive Recipients

An offline client may miss the envelope within its window; never preserve raw secret privileges indefinitely. Use **expiry, retry limits, queued encrypted blobs with recipient binding, pre-resend revocation checks**, and archival policies. Never resend under an expired recipient certificate simply because the job started last week.

## 21. Real-World Scenario: Distributing DEKs to a Payment Partner

Suppose a multi-tenant SaaS shares an invoice dataset with partner `Acquirer-07` for reconciliation. Each batch is encrypted with an **AES-256 DEK**, protected inside KMS/HSM, and must go only to the contracted partner.

### Phase A — Recipient Enrollment

Partner Operations verifies the organization, **recipient owner, and contacts**. Security checks certificate chain, URI SAN, algorithm/key usage, issuer/trust profile, and PoP evidence when required. A **trusted registry** records `recipientId`, public encryption key/version, tenant scope, purpose, expiry, and approval reference.

**Never accept a new PEM from email** and update the registry directly without independent identity proofing/approvals; that is a classic public-key substitution path.

### Phase B — Export Request

Billing requester creates a batch for `tenant-42`. Data owner approves purpose `SETTLEMENT_EXPORT`; Key owner confirms **only the batch DEK**, not the root KEK, is distributed. Policy engine verifies the partner is Active, authorized for the right tenant/classification, and uses the right recipient key version.

### Phase C — Wrap and Send

Service encrypts payloads via AEAD with nonce/AAD; the DEK is wrapped for the verified recipient public key or via an approved standard mechanism. The envelope carries recipient ID/key version, batch/resource ID, purpose, policy revision, and timestamps; sensitive metadata is integrity-protected. Data travels over **authenticated TLS/mTLS**.

### Phase D — Detecting a Key Substitution Attempt

An attacker compromises a support account and submits a request to swap `Acquirer-07`'s public key for theirs. If the system only checked public key formatting, DEKs would encrypt for the attacker. With the proper workflow, key updates demand **re-proofing identity, approved signers, key binding, PoP, independent review, and auditing**, so the request is rejected or held for verification.

### Phase E — Rotation and Offboarding

The partner rotates encryption keys from `v3` to `v4`. New batches use `v4` post-validation; old envelopes still reference `v3` per retention. When the contract ends, the SaaS **halts new sends, revokes KMS grants and key registry bindings**, evaluates shared DEKs, and prepares re-encrypting future data if needed.

**You cannot guarantee the partner loses access to batches whose DEKs were already delivered** merely by deleting sender KMS permissions. Establish data sharing/retention agreements and scope/cryptoperiod design from day one.

## 22. Security Incidents: Responses Differ by Compromise Type

| Incident | What to triage | Primary response |
| --- | --- | --- |
| **Recipient private key exposed** | Which wrapped DEKs/envelopes were sent to that key? | Revoke key binding/grants, stop issuing, assess new DEK/re-encrypt and old ciphertexts |
| **Recipient endpoint compromised** | Were plaintexts/DEKs/cached secrets read? | Isolate endpoint, revoke credentials, assess data scope |
| **Public key registry altered** | Which keys were swapped, since when, which DEKs wrapped wrongly? | Freeze enrollment, restore bindings, audit, notify/rotate |
| **Certificate revocation lagging** | Which senders still use old cert/key? | Update trust/caches, block at issuance, negative tests |
| **KMS unwrap principal compromised** | Which raw DEKs were returned via API? | Revoke principal, inspect logs, replace DEK/re-encrypt as needed |
| **Raw KEK exposed** | Which wrapped DEKs, backups, ciphertexts does attacker hold? | Replace KEK, assess old DEKs/attacker copies, do not just rewrap |
| **Wrong-tenant distribution** | Did recipient get another tenant's secret/ciphertext? | Containment, scope assessment, rotate DEKs, notify per workflow |
| **Replayed grant/token** | Were permissions reused past TTL/scope? | Invalidate grants, replay store, protocol binding, and auditing |

### 22.1. Limits of Revocation After Issuing Raw Secrets

A recipient who received a **raw DEK** and ciphertext can keep copies of both. Revoking certificates, changing key aliases, revoking IAM, or deleting sender-side envelopes **cannot erase bytes already in the recipient's hands**. To restrict future access, create **new DEKs and new ciphertexts**, stop sending to the revoked recipient, and protect snapshots/backups per retention.

### 22.2. Never "Just Rewrap" When a Recipient Key Leaks

If attackers stole the recipient's private encryption key and old wrapped DEKs, they can still unwrap the old ones. Rewrapping that DEK for a new recipient public key **does not strip the old DEK from the attacker**. Assess **new DEK + re-encryption** and captured-data exposure; never overclaim recovered confidentiality.

## 23. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Trusting caller-uploaded public keys as approved recipient keys | Public-key substitution | Trusted PKI/registry, binding, and enrollment approval |
| Validating cert chains without checking SAN/identity | Delivers to wrong recipient under same CA | Exact expected identity matching |
| Skipping EKU/key usage checks | Key misused across purposes/protocols | Certificate profiles, allowlisted algorithms/usages |
| Disabling TLS hostname verification | MITM | Standard TLS stack checks expected peer |
| Treating mTLS = permission to read all tenants | Confused deputy and cross-tenant exposure | Separate resource authorization and KMS policies |
| Skipping CRL/OCSP/status checks | Accepts revoked keys | Revocation policies and failure modes per risk |
| Using expired certs due to stale caches | Sends DEKs to stale keys | Revalidate close to issuance, bound cache TTLs |
| Proof of possession alone without identity checks | Attacker self-signs challenge and passes | PoP + verified identity binding + authz |
| Reusing signing keys as wrapping keys off-policy | Cross-protocol misuse | Key separation and purpose-bound profiles |
| Sending raw KEKs when recipients only need DEKs | Severe blast radius | Scoped wrapped DEKs/KMS grants |
| Sending secrets via email/chat/logs | Unbounded exposure | Authenticated protected distribution channels |
| Storing only `current` alias | Wrong key version on rotation | Exact key ID/version and provider references |
| Not binding tenant/purpose/recipient into envelopes | Context swapping or mis-granted permissions | AEAD context, standard authenticated formats |
| Using AES-KW assuming built-in recipient AAD | False binding assumptions | Protocol metadata integrity + policy checks |
| Using expiration solely inside JSON headers | Recipients still decrypt post-expiry | Enforce TTL/grants and acknowledge limits on issued secrets |
| Retrying after timeout without reconciling | Duplicate grants or wrong keys | Idempotency, operation tracking, revalidation |
| One account manages registry, approves, and grants | No independent control | SoD/quorum as needed, independent audits |
| Setting `attested=true` without verification | False boundary assurance | Evidence chains and policy verifiers |
| Non-exportable HSM key so skipping app authorization | API misuse | Least privilege, transaction authorization, monitoring |
| Rewrapping DEK for new recipient key after old key leaks | Attacker still holds old DEK | Assess re-encrypting data with new DEKs |
| Logging only success/fail without recipient key version | Cannot trace misdistributions | Key binding, policy revisions, evidence/receipts |
| Auditing raw DEKs to "prove delivery" | Creates new secret leak vector | Log references/statuses, never key material |
| Waiting on quorums blocks all emergency actions | Attackers keep receiving secrets | Narrowly scoped break-glass with post-review |

## 24. Recipient Verification Implementation Checklist

- [ ] Identified whether recipient is **human, workload, device, partner, or KMS/HSM partition**, and whether item is key material or capability?
- [ ] Threat-modeled **MITM, public-key substitution, cross-tenant, API misuse, replay, and TOCTOU**?
- [ ] Recipient ID comes from a **trusted registry/identity provider**, never untrusted requests?
- [ ] Distinguished **authentication, key-to-identity binding, PoP, and authorization**?
- [ ] Public keys/certs verified for **trust anchor, chain, SAN/URI/DNS, key usage/EKU, validity, and revocation**?
- [ ] Algorithms, key sizes/curves, protocols, and `recipientKeyVersion` allowlisted per profile?
- [ ] When PoP is used, challenges carry CSPRNG nonces, TTLs, domain/request bindings, and anti-replay?
- [ ] Never use PoP instead of **identity proofing or tenant/data permissions**?
- [ ] Recipient key/certificate updates require **enrollment approval, registry versioning, auditing, and review**?
- [ ] Pre-issuance checks verify **requester identity, data owner policy, key owner rules, tenant/resource, and purpose**?
- [ ] Revalidates recipient state, authorization, and key version **close to wrap/grant execution**?
- [ ] Sends only **wrapped DEKs or scoped KMS grants** where feasible; never exports raw KEKs off-policy?
- [ ] Wrapped envelopes use **approved mechanisms/standard formats** binding recipient/tenant/purpose/key version?
- [ ] Encryption context/AAD comes from trusted metadata and is verified at receipt/unwrap?
- [ ] Transport uses authenticated TLS/mTLS or equivalent protocol, **never disabling identity verification**?
- [ ] Recipient private keys kept in proper protected boundaries, with attestation verified if required by policy?
- [ ] Multi-recipient distribution enforces **per-recipient approval**, avoiding arbitrary shared PSKs/KEKs?
- [ ] TTL/grant scopes, replay defense, idempotency, and offline resend controls in place?
- [ ] Never log raw DEKs/KEKs/PSKs, PINs, bearer tokens, or plaintexts in logs/queues/traces?
- [ ] Audits link **requester, recipient, key ID/version, key fingerprint, policy revision, provider operation, and outcome**?
- [ ] On recipient offboarding or key compromise, **revoke/contain, invalidate caches, and assess issued DEKs**?
- [ ] Negative tests cover **wrong SAN, wrong tenant, expired cert, revoked key, changed public key, replay, wrong policy revision, and direct bypass**?
- [ ] Assessed **cryptoperiods, rotation, envelope dependencies, backup/retention, and key inventory** end-to-end?
- [ ] Runbook ready for cases where recipients held raw DEKs and **revocation cannot erase existing secrets**?

## 25. Self-Check Questions

**1. Is recipient verification merely checking a valid certificate?**  
No. You must authenticate identity, verify key-to-identity binding, verify permission to receive that key/data/tenant, check validity/status, and verify distribution channels/mechanisms.

**2. Why can a valid RSA public key still be dangerous?**  
It might belong to an attacker or an unauthorized recipient. If the sender wraps a DEK for the wrong key, the cryptography succeeds while the secret goes to the wrong person.

**3. Does successful PKIX path validation grant the recipient data-read permissions?**  
No. It is only part of certificate/trust verification; authorization by tenant, purpose, key class, and resource must be checked separately.

**4. What does PoP prove?**  
That a party can use the key/credential matching the proof per protocol. It does not prove organizational identity, authorization, or that the key sits in an HSM.

**5. Why can we not rely solely on a recipient's hostname/IP?**  
DNS, routes, proxies, and IPs can change or be misconfigured. Enforce authenticated peer identities, certificate validation, and mapping to exact permissions.

**6. When should you use a KMS grant instead of sending a raw KEK?**  
When the recipient only needs valid API operations on a key inside KMS; grant scopes/TTLs and IAM prevent spreading root KEK material.

**7. Does AES-KW inherently bind tenant or recipient IDs?**  
Not in basic form. Require protocol/header integrity, trusted context/authorization, or wrapping mechanisms supporting AAD per design.

**8. If a recipient cert is revoked after approval yet before wrapping, what should happen?**  
Revalidate close to execution, reject issuance, and require key rotation/fresh approval. Never treat old approvals as permanent licenses.

**9. Why avoid sharing the same private key for PoP signing and DEK unwrapping?**  
Key usages differ and can induce cross-protocol misuse; prefer key separation and approved profiles/protocols.

**10. A recipient holding a DEK is offboarded. Does revoking KMS make them forget the DEK?**  
No. If they retain the DEK and ciphertexts, they can keep decrypting existing copies. Scope DEKs upfront, rotate/re-encrypt future data, and enforce confidentiality/retention obligations.

**11. Why require exact recipient key versions instead of `current`?**  
Aliases can change during rotation, causing approval and actual wrapping to diverge; legacy envelopes also need exact key versions to unwrap properly.

**12. With multiple recipients sharing one DEK, is removing one recipient easy?**  
No. They may retain the DEK and ciphertexts. Halt new deliveries, evaluate key scope, and consider new DEKs/re-encryption for subsequent data.

**13. Does a non-exportable recipient key in an HSM make all requests safe?**  
No. A compromised principal can invoke valid APIs to unwrap/decrypt, or hosts might receive plaintext/DEKs in memory by design. Enforce IAM, operation authorization, and auditing.

**14. Why do OAEP labels or AAD not replace sender authentication and replay protection?**  
They protect context at their respective cryptographic layers, yet neither identify who created a message nor block replaying valid ciphertexts. Proper identity/protocol authentication and replay state remain necessary.

**15. When a recipient's private key is exposed, are publishing a new public key and rewrapping DEKs enough?**  
Not by default. Attackers may retain the old private key and old wrapped DEKs; evaluate new DEKs/re-encryption and already-read data.

## Takeaways

**Recipient verification is a mandatory step before distributing keys or granting key-usage capabilities.** A safe recipient must be verified for **identity, data permissions, public-key/certificate-to-identity binding, key usage/algorithm, revocation status, validity window, and receiving context**. A valid certificate chain, passing PoP, or established mTLS connection **does not guarantee authorization**. In practice, combine **trusted registries/PKI, IAM, key owner/data owner approvals, KMS/HSM, authenticated distribution protocols, exact key versions, context binding, anti-replay, and auditing**; revalidate close to execution to prevent TOCTOU. Simultaneously manage **enrollment, rotation, offboarding, cryptoperiods, DEKs/KEKs, envelope encryption, PSKs, key agreement, backups, and incident response**. A secret encrypted perfectly yet sent to the **wrong recipient** remains a key-exposure incident.
