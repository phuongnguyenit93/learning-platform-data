# Certificate Revocation Before Destruction — Revoking Trust Before Destroying Keys

## 1. Why Revocation Before Destruction?

**Certificate revocation** is when the issuing certificate authority or an authoritative trust mechanism declares a certificate **no longer trusted prior to the expiration date recorded in the certificate**. **Key destruction** is the process of destroying secret key material (or eliminating the ability to recover that material) per policy. These two actions are related but do not replace each other:

- **Revocation changes relying parties' trust decisions** regarding the certificate/public key/identity.
- **Destruction eliminates private key material** in locations controlled by the organization.

For example, a payment service uses an **X.509 certificate** for server authentication and a private key in an HSM for TLS handshakes. When the private key is suspected exposed, the organization must **stop using the key for new handshakes, revoke the certificate, distribute the revocation status, and replace the certificate/key**. Destroying the private key before preserving evidence, reconciling dependencies, and deploying a replacement can lose investigative capability or cause outages. Conversely, merely destroying the key without updating revocation/trust can leave relying parties accepting the old certificate until expiry or until they manually update trust.

In the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module, this lesson belongs to the **Key destruction** chapter. The topic connects key lifecycle, PKI, digital signatures, KMS/HSM, access control, rotation, revocation, backup/recovery, and auditing.

> **Principle:** Before destroying a private key bound to a certificate, determine who still trusts that certificate, how revocation status is published, whether relying parties have enforced it, and what historical evidence must be retained. For compromised keys posing active risk, containment must occur immediately; never delay blocking usage merely to finish paperwork sequences.

### 1.1. Four Concepts to Distinguish

| Concept | Target | Meaning |
| --- | --- | --- |
| **Certificate expiry** | Certificate | Validity `notAfter` elapsed; not necessarily due to an incident |
| **Certificate revocation** | Certificate trust status | Certificate is declared no longer valid before expiry |
| **Key disable/retirement** | Key operations at KMS/HSM | Halts one or more operations such as Sign/Decrypt/Agree |
| **Key destruction** | Private/secret key material | Destroys key material per procedure; may be irreversible |

**A certificate is not a private key.** An X.509 certificate typically contains a public key, subject/issuer, validity, key usage, extensions, and the CA's signature. Destroying a private key **does not delete already-issued certificates**, does not automatically update CRL/OCSP, and does not inform all clients that the certificate was revoked.

### 1.2. Why "Just Destroy the Key and Be Done" Is Wrong

Suppose an attacker copied the private key before the organization destroyed it. The attacker can still use their copy to sign or perform corresponding operations outside the system. If relying parties still trust the certificate, forged signatures or identities can be accepted.

Conversely, if a certificate is revoked while the private key remains in the HSM, an application with Sign permission can still produce mathematically valid signatures. **Revocation does not erase the key, and destruction does not automatically revoke trust.** Both must be executed according to objectives.

## 2. Relationship Between Certificate, Public Key, and Private Key

### 2.1. Components of an X.509 Certificate

A certificate typically contains:

- **Subject:** identity or name of the certified entity.
- **Subject Public Key Info (SPKI):** public key and algorithm.
- **Issuer:** CA that issued the certificate.
- **Validity:** `notBefore` and `notAfter`.
- **Key Usage / Extended Key Usage:** permitted usages, such as `digitalSignature`, `keyEncipherment`, `serverAuth`, or `clientAuth`.
- **Subject Alternative Name (SAN):** DNS name, URI, or other identity per profile.
- **Serial Number:** unique certificate identifier within the issuer's scope.
- **Extensions:** policies, CRL distribution points, Authority Information Access/OCSP, constraints, and other fields.
- **Issuer Signature:** CA signature protecting certificate contents.

The certificate publishes the public key. The corresponding private key is usually stored in an **HSM, KMS, keystore, or controlled device**. A certificate may be copied to many verifiers; the private key does not need to be distributed to them.

### 2.2. Revocation Affects Certificate/Identity, Not Deleting the Public Key

After a certificate is revoked:

- The public key can still be read from the certificate.
- Signature `Verify` operations using the public key may still return **true**.
- Relying parties must apply **certificate status/revocation policies** before trusting results.
- The private key may still exist in HSM/backups and must be handled separately.
- Certificates and metadata may need retention for auditing, historical signature verification, or investigation.

Therefore, **cryptographic verification** and **trust validation** are two layers. A successful signature verification alone does not prove the certificate is still trusted.

### 2.3. Certificate Revocation Differs from Key Revocation

In operations, people often say "revoke key," yet PKI typically publishes **certificate** status. One key pair can be bound to multiple certificates across different profiles/issuers. Revoking one certificate does not automatically revoke every certificate using the same public key.

The inventory must trace:

- Key ID/material version in KMS/HSM.
- Public key fingerprint/SPKI hash.
- Certificate serial number and issuer.
- Other certificates sharing the same public key.
- Workloads/hosts/clients using each certificate.
- Aliases, backups, and private-key copies.

If the same private key was reused across multiple certificates, assess **all certificates and relying parties**; do not revoke only the first serial number.

## 3. When Is Certificate Revocation Necessary?

Certificate revocation is typically needed when one or more assumptions about identity, authorization, or private key protection no longer hold.

| Cause | Example | Assessment direction |
| --- | --- | --- |
| **Private key compromise** | Private key appeared in logs/public repository | Revoke promptly, replace key/certificate, investigate scope |
| **Unauthorized key use** | Abnormal Sign/TLS authentication via HSM | Revoke when trust is no longer assured; investigate API abuse |
| **Incorrect identity/subject info** | DNS domain or subject no longer belongs to entity | Revoke/reissue accurate certificate |
| **Subscriber relationship ended** | Partner or personnel no longer authorized to represent | Terminate certificate per policy/contract |
| **CA compromise** | Intermediate CA private key exposed | Handle certificate subtree/trust per PKI incident plan |
| **Algorithm/profile no longer compliant** | Key size, signature algorithm, or extension violates new policy | Migrate, revoke/reissue per risk level |
| **Certificate issued in error** | CA issued wrong subject/SAN/EKU | Revoke and investigate issuance workflow |
| **Device/service decommissioned** | Host or device removed from service | Revoke if certificate is unneeded and policy requires |
| **Private key lost** | Lost control of key and unable to prove custody | May require revocation as usage rights cannot be assured |

### 3.1. Compromise vs Routine Retirement

**Compromise** prioritizes stopping attackers from continuing to use the key. **Routine retirement** can be scheduled ahead of expiry with rollout overlap if the key remains safe.

Never grant a grace period for a confirmed-exposed private key simply because clients haven't updated yet. If availability forces maintaining compatibility, require incident commander approval with explicit compensating controls, scope, and deadline.

### 3.2. Expired Certificate Is Not the Same as Revoked

Once validity `notAfter` passes, the certificate is no longer valid under normal validity checking. However:

- A certificate may be revoked **before** its expiration date.
- An expired certificate does not automatically generate a CRL entry.
- Historical signature validation may need to evaluate certificate status **at signing time**, per policy and time evidence.
- Never rely on waiting for expiry to handle a compromise if the key remains trusted during the remaining period.

## 4. CRL: Certificate Revocation List

A **CRL** is a list signed by a CA/CRL issuer publishing revoked certificates within an applicable scope and time period. Relying parties can download the CRL, verify its signature, and check the serial number of the certificate being validated.

### 4.1. How CRL Works

```mermaid
sequenceDiagram
    participant CA as CA / CRL issuer
    participant DP as CRL Distribution Point
    participant RP as Relying Party
    CA->>CA: Record revoked certificate
    CA->>CA: Generate new CRL and sign CRL
    CA->>DP: Publish CRL
    RP->>DP: Fetch CRL per certificate extension/config
    DP-->>RP: CRL + issuer/signature metadata
    RP->>RP: Verify CRL signature, issuer, time, and scope
    RP->>RP: Look up serial number
    RP-->>RP: Reject or continue validation per policy
```

Relying parties must check at minimum:

- The CRL is signed by the **right issuer/CRL issuer** with a valid signature.
- The CRL matches the right **scope**, such as CA, distribution point, certificate type, or reason coverage.
- `thisUpdate` and `nextUpdate` match current time.
- Whether the certificate serial number appears in the list.
- If using delta CRLs, base CRL and delta CRL were properly combined per profile.
- Cache/refresh behavior satisfies freshness policy.

### 4.2. CRLs May Not Update Instantly

A CA may publish CRLs only on a schedule or after an interval. If a new CRL has not been issued yet, relying parties using an old CRL may **not yet know** the certificate was revoked.

Therefore, after a compromise, check:

- Can the CA/issuer publish an emergency CRL?
- Are CRL Distribution Points reachable across all networks/regions?
- How long do clients cache CRLs?
- Do clients check `nextUpdate` and reject overly stale CRLs?
- Are delta CRLs or other status update mechanisms available?
- Do offline clients have a way to receive updates upon reconnecting?

### 4.3. A CRL Is Not a List of Destroyed Private Keys

CRLs typically contain **certificate serial numbers and revocation metadata**, not private keys. A certificate serial may be revoked while the private key still exists. Conversely, a private key may be destroyed because it is no longer needed while the certificate is not necessarily placed on a CRL if lifecycle/policy chooses another handling.

### 4.4. CRLs and the CA Hierarchy

CRLs must be verified by exact issuer and scope. For an **intermediate CA**, the parent CA can issue a CRL revoking the intermediate's certificate. For a **self-signed root CA**, a "root revoking itself" does not automatically force relying parties to remove the trust anchor. Root trust is normally managed via trust-store distribution and dedicated governance.

Do not assume every CA revocation can be handled by adding a serial number to a single CRL.

## 5. OCSP: Online Certificate Status Protocol

**OCSP** allows a relying party to query a responder for a certificate's status, usually by issuer and serial number. The responder replies such as **good**, **revoked**, or **unknown** inside a signed response with a validity interval.

### 5.1. Basic OCSP Flow

```mermaid
sequenceDiagram
    participant RP as Relying Party
    participant OR as OCSP Responder
    participant CA as Issuer / PKI
    RP->>OR: OCSP request (issuer + serial)
    OR->>CA: Retrieve status from revocation database/cache
    CA-->>OR: Certificate status and revocation metadata
    OR-->>RP: Signed OCSP response
    RP->>RP: Verify responder authorization/signature
    RP->>RP: Check certID, thisUpdate, nextUpdate
    RP-->>RP: Apply status and local policy
```

### 5.2. Meaning of Statuses

| OCSP status | General meaning | Decision |
| --- | --- | --- |
| **good** | Responder does not report the certificate revoked within response scope | Still must verify signature, freshness, issuer, and policy |
| **revoked** | Certificate has been revoked | Reject per validation policy; check timestamp/reason |
| **unknown** | Responder does not know or cannot supply status for the certificate | Do not interpret as good; apply fail policy |

**OCSP `good` is not an independent certificate affirming every aspect of a certificate is valid.** Chain, validity, name, key usage, algorithm, issuer, and other checks must still be verified.

### 5.3. OCSP Response Freshness

Relying parties must verify:

- The response is signed by an authorized responder (e.g., CA or delegated responder).
- `CertID` matches the issuer and serial under check.
- `thisUpdate`, `nextUpdate`, and `producedAt` align with policy/clock.
- Responder's signature and certificate are valid.
- The response does not belong to another issuer or certificate.

A stale `good` response may fail to reflect recent revocations. **Cache TTL** must balance freshness, availability, and privacy; never extend it indefinitely to avoid querying the responder.

### 5.4. OCSP Privacy and Availability

OCSP requests can reveal to the responder which website/service a client is accessing. They also depend on network and responder availability. Some systems use **OCSP stapling** so the server sends a signed response during the TLS handshake, reducing direct queries from individual clients.

However, stapling requires appropriate freshness and validation policies; a stale stapled response does not guarantee current status.

## 6. OCSP Stapling and Must-Staple

### 6.1. OCSP Stapling

In OCSP stapling, the server fetches a valid OCSP response for its certificate and attaches it in the TLS handshake. The client verifies the response instead of necessarily querying the OCSP responder directly.

Benefits:

- Reduces OCSP query volume from clients.
- Reduces client exposure to the responder regarding visited websites.
- Can improve performance and reduce direct dependency on the responder at handshake time.

Limitations:

- Server must refresh responses before expiry.
- Clients must actually verify signature, issuer, and freshness.
- If clients **soft-fail** when no stapled response is present, revocation may not be enforced as expected.
- Not all TLS stacks/clients support or apply the same policy.

### 6.2. Must-Staple

Some PKI/TLS profiles support an extension requiring servers to supply an OCSP response in the handshake (often called **TLS Feature/Must-Staple**). When clients support and enforce the extension, missing a valid response can cause the handshake to fail.

Must-Staple can reduce the risk of clients silently ignoring revocation status, but increases availability and operational demands on OCSP stapling. Verify actual **client support, certificate profile, and TLS implementation**.

### 6.3. Do Not Confuse Stapling with Certificate Replacement

Stapling only distributes **status evidence**. It does not replace certificates, erase private keys, or switch services to a new key. After a certificate is revoked, the server still needs to **stop presenting the old certificate/key** and install a new certificate per rollout.

## 7. Revocation Reason and Revocation Time

Certificate revocation is not just a true/false flag. CRLs can record a **reason code**, timestamps, and related extensions explaining why the certificate was revoked.

### 7.1. Common Reason Codes

| Reason | General meaning | Scenario |
| --- | --- | --- |
| **keyCompromise** | Corresponding private key is compromised | Private key appeared outside boundary |
| **cACompromise** | CA private key is compromised | Intermediate/CA signing key exposed |
| **affiliationChanged** | Subject's organizational relationship changed | Subject no longer belongs to old organization |
| **superseded** | Certificate has been replaced | New certificate issued per rollover |
| **cessationOfOperation** | Activity supported by certificate ceased | Service/device decommissioned |
| **certificateHold** | Certificate temporarily placed on hold per profile | Under investigation, final decision pending |
| **privilegeWithdrawn** | Privileges bound to certificate withdrawn | Subject no longer permitted to perform operation |
| **aACompromise** | Attribute authority key compromised | System uses attribute certificates |
| **unspecified** | No specific reason indicated | Policy does not require or no reason fits |

Reason codes and usage must follow the system's **X.509/PKI profile**. Never pick **certificateHold** for a confirmed-compromised private key merely to "unhold" it later, if policy mandates permanent revocation.

### 7.2. Revocation Date and Invalidity Date

Distinguish:

- **Revocation date:** Timestamp recorded in revocation information per issuer workflow.
- **Invalidity date:** Extension that may indicate an earlier time when the certificate/private key is believed to have become invalid or compromised.
- **Detection time:** When the organization discovered the incident.
- **Publication time:** When the CRL/OCSP/trust update was actually issued.
- **Enforcement time:** When relying parties actually began rejecting the certificate per policy.

For example, a private key might be copied on Nov 10, detected on Nov 14, recorded revoked by the CA on Nov 14, a new CRL published on Nov 14, and some clients only reload the CRL on Nov 15. **Do not collapse these timestamps into a single point in time.**

### 7.3. Why Compromise Time Matters

For historical signatures, the time a private key may have been exposed affects evaluating whether signatures created before/after compromise are trustworthy. Without trusted timestamps or independent evidence, you cannot rely solely on an application-recorded `signedAt` field.

In incident reports, record **earliest known compromise, earliest observed misuse, detection, revocation publication, and consumer enforcement** alongside each milestone's certainty level.

## 8. Certificate Revocation Workflow Before Key Destruction

Exact ordering depends on key/certificate type and scenario, yet you must ensure **trust is revoked and relying parties can enforce it** before ending the key lifecycle. With ongoing compromises, containment must happen immediately and can run in parallel with issuing revocation.

### 8.1. Planned Retirement

1. **Inventory:** list key ID/version, certificate serial/issuer, public key fingerprint, hosts, services, and relying parties.
2. **Prepare replacement:** generate new key if needed, issue new certificate, update trust/consumers.
3. **Cutover:** stop using old certificate/private key for new handshakes/signing.
4. **Revoke:** revoke old certificate when policy requires; publish CRL/OCSP status.
5. **Propagate:** verify relying parties, caches, proxies, and partner systems have applied it.
6. **Preserve evidence:** store certificate/public key, chain, serial, status responses, timestamps, and audit per retention.
7. **Disable:** block Sign/Decrypt/Agree with the old private key in KMS/HSM per policy.
8. **Dependency review:** check historical data/signatures, backups, DR, and legal holds.
9. **Destroy:** destroy private key material and controlled copies once eligible.
10. **Verify:** check key is no longer usable/recoverable within defined scope and report residual copies.

### 8.2. Emergency Revocation Upon Compromise

```mermaid
flowchart TD
    A["Detect key/certificate compromise"] --> B["Contain immediately: block new Sign/handshakes,<br/>revoke needed credentials/grants"]
    B --> C["Preserve evidence and identify<br/>certificate serial + issuer + key version"]
    C --> D["Request CA/issuer to revoke certificate"]
    D --> E["Publish CRL/OCSP or trust update"]
    E --> F["Issue replacement key/certificate<br/>and update relying parties"]
    F --> G["Check caches, offline clients,<br/>TLS sessions, and consumer acknowledgements"]
    G --> H["Preserve public cert, chain,<br/>revocation evidence, and audit"]
    H --> I["Dependency, backup/DR,<br/>legal hold, and destruction review"]
    I --> J["Disable/destroy old private key<br/>when eligible"]
    J --> K["Negative tests + residual risk report"]
```

During a compromise, do not wait to publish a CRL before blocking the key in the HSM if it may be actively abused. **Containment at the key-use boundary and revocation at PKI** are two coordinated streams, not necessarily strictly sequential steps.

### 8.3. Why Retain the Public Certificate After Destruction?

The private key may be destroyed, yet the public certificate may need retention to:

- Verify historical signatures.
- Investigate key usage and certificate issuance.
- Prove serial/issuer/validity/revocation reason.
- Support long-term validation or dispute resolution.
- Cross-check truststores, CRLs, OCSP, and certificate versions.

**Do not delete certificates/public keys from the evidence store simply because the private key was destroyed.** Public material is not secret; however, records may still contain sensitive metadata and require retention/access policies.

## 9. Certificate Revocation Does Not Automatically Propagate to Every Relying Party

Putting a certificate on a CRL or updating OCSP is **publishing status**, yet client enforcement depends on configuration, cache durations, network, and policy.

### 9.1. Points That Can Delay Enforcement

- Client does not check revocation.
- Client uses **soft-fail** when CRL/OCSP is unavailable.
- CRL/OCSP cache TTL has not expired.
- Stapled OCSP response remains within accepted validity.
- Client is offline or blocked from reaching distribution points.
- TLS connection/session was established prior to revocation time.
- Application uses its own truststore/JWKS cache outside the PKIX validator.
- A region/proxy/partner has not received the new certificate.

### 9.2. Soft-Fail vs Hard-Fail

| Policy | When revocation status cannot be retrieved | Trade-off |
| --- | --- | --- |
| **Soft-fail** | May continue validation if other checks pass | Increases availability, yet may accept revoked certificates during status service failures |
| **Hard-fail** | Rejects when status cannot be verified per policy | Strengthens enforcement, yet OCSP/CRL outages can disrupt service |

No single choice fits every environment. For **high-risk client authentication or CA trust**, policy may require hard-fail. For other environments, analyze availability and compensating controls. Decisions must be documented, tested, and approved.

### 9.3. Closing Existing Connections and Sessions

Revocation checks typically happen during certificate validation/handshake and do not automatically drop open TLS connections. When a certificate is compromised:

- Consider **draining/closing existing connections**.
- Invalidate session tickets/resumption per TLS implementation when needed.
- Revoke application sessions/tokens if they rely on the compromised identity.
- Roll out new certificates/keys to load balancers, proxies, sidecars, and backends.
- Check mTLS peer authentication on both client and server sides.

Never assume replacing certificate files on disk automatically updates certificates in already-created **SSLContexts/connection pools**.

### 9.4. Measuring Revocation Propagation

Track metrics:

- Timestamp CA recorded revocation and published CRL/OCSP.
- Timestamp each region/client downloaded new status.
- Ratio of verifiers rejecting the old certificate in negative tests.
- Number of offline/unacknowledged clients.
- Ratio of handshakes still presenting the old certificate serial.
- Cache age and response freshness.

**"CRL published" does not equate to "all relying parties rejected the certificate."**

## 10. CA Certificate Revocation and Trust Anchor Removal

Revocation of a leaf certificate differs from revocation of an intermediate/root CA certificate because **CAs sit inside the issuance chain and can affect many child certificates**.

### 10.1. Leaf Certificate

A leaf certificate usually represents a server, client, user, or service. Upon revocation:

- The issuer places the leaf serial in a CRL or OCSP status.
- Relying parties check chain and revocation per policy.
- Services replace certificate/private key and update endpoints.
- Historical signatures or sessions are evaluated per time/trust policy.

### 10.2. Intermediate CA Certificate

An intermediate CA is issued a certificate by a parent CA and uses its private key to sign other certificates. If an intermediate private key is compromised:

1. Stop issuance/CA signing with that key.
2. Parent CA considers revoking the **intermediate CA certificate**.
3. Publish status and guide relying parties on handling the chain.
4. Assess certificates issued by the intermediate.
5. Create a new intermediate/key and update the CA hierarchy/trust.
6. Retain certificate issuance evidence, CRLs, OCSP, and historical artifacts.

If an intermediate key is compromised, child certificates may have been issued by attackers outside the CA system. Revoking just one specific leaf certificate is insufficient without evaluating the full issuance scope.

### 10.3. Root Trust Anchor

A root CA is typically configured as a **trust anchor** outside normal path validation. A root certificate appearing on a CRL or self-signing a revocation notice **does not automatically cause relying parties to remove it from trust stores**.

Root key compromise usually requires:

- PKI governance decision to stop trusting the root.
- Distributing trust-store updates/removals to relying parties.
- Establishing a new root/key and replacement certificate hierarchy.
- Handling dependent intermediate/leaf certificates.
- Addressing offline devices, legacy clients, and pinned roots.

### 10.4. How Must CA Signing Keys Handle CRL/OCSP?

A CA normally uses a signing key to sign certificates and possibly CRLs; an OCSP responder may use a separate key or delegated responder certificate. When a CA key is compromised:

- Do not keep trusting new CRL/OCSP responses merely because cryptographic signatures are valid if the signer lost trust.
- Determine whether delegated CRL signers/OCSP responders were affected.
- Use the parent CA or trust governance to publish appropriate status.
- Handle certificate chains and trust anchors per the PKI incident plan.

**Never assume a revoked CA can still use the same compromised CA key to publish trustworthy revocation status.**

## 11. Certificate Revocation and Historical Signature Validation

A signature created before the revocation date may still need verification years later. Hence, **current revocation** and **evaluating a signature at signing time** are two separate questions.

### 11.1. Signature Verification Differs from Checking Certificate Status

A digital signature verification workflow may include:

1. Verify the signature over exact message/document bytes using the public key.
2. Build and validate the certificate path to an accepted trust anchor.
3. Check validity, key usage, extended key usage, name constraints, and policies.
4. Check revocation status as required.
5. For historical verification, evaluate certificate/key **at signing time** using appropriate timestamps and evidence.

A `Verify` returning true only proves the signature math matches the public key and tested bytes. It does not prove the certificate wasn't revoked, the signer had business authority, or the signature predates compromise.

### 11.2. What Does a Trusted Timestamp Support?

A timestamp token from a **Time-Stamp Authority (TSA)** can provide evidence that a message imprint/signature existed no later than a time certified by the TSA, per applicable profile and trust policy.

Timestamps can help distinguish signatures created before vs after compromise, yet:

- The TSA certificate and timestamp token also require validation/revocation checks.
- Application clocks or self-declared `signedAt` fields do not replace a TSA.
- Timestamps do not prove the signer had business-owner approval.
- If key compromise may have occurred before the timestamp, evidence and policy still require evaluation.

### 11.3. Retaining Public Evidence After Private-Key Destruction

For signatures needing long-term verification, consider retaining:

- Original signed bytes and signature.
- Certificate and related chain, serial/issuer/fingerprint.
- Public key or reconstructible trust reference.
- CRL/OCSP responses and collection timestamps.
- Timestamp tokens, validation data, and algorithms.
- Audit events regarding signer principal, key ID/version, request/approval.
- Revocation reason, revocation date, and invalidity date when present.

**Do not retain a private signing key solely to verify historical signatures.** Keeping the private key enables creating new signatures; public evidence and validation data serve verification.

### 11.4. Revoked Certificates Can Still Mathematically Verify

Post-revocation, a library may still run `Verify` using the public key in the certificate and return true. Applications must separate outcomes:

| Check | Possible outcomes | Meaning |
| --- | --- | --- |
| Signature math | Valid | Signature matches public key/message |
| Certificate path | Valid/Invalid | Whether chain is trusted to a trust anchor |
| Certificate status | Good/Revoked/Unknown | Status evidence per issuer and policy |
| Time validation | Valid/Invalid/Indeterminate | Whether sufficient basis exists for check/signing time |
| Business authorization | Allowed/Denied | Whether signer/content is authorized |

Never collapse these checks into a single generic boolean if the application makes legal or payment decisions.

## 12. KMS/HSM: Disable, Revoke, Delete, and Destroy

KMS/HSM manages **key material and permission to run crypto operations**; PKI manages certificate issuance/trust/revocation. Both control planes must be coordinated.

### 12.1. States Are Not Synonymous

| Action/state | Common meaning | Questions to verify |
| --- | --- | --- |
| **Disable** | Blocks operations via backend | Which Sign/Decrypt/Agree ops are blocked? Is there propagation delay? |
| **Retire** | Stops new operations per internal policy | Do historical Decrypt/Verify/Unwrap rights remain? |
| **Certificate revoke** | Issuer publishes certificate is no longer trusted | Have CRL/OCSP/trust updates been applied by relying parties? |
| **Schedule deletion** | Schedules deletion per provider mechanism | Is there a waiting period/cancel window? |
| **Pending deletion** | Awaiting deletion | Can key material still be recovered/disabled? |
| **Destroy** | Material destroyed per provider semantics | What backups, replicas, imports, and recovery copies remain? |

Do not infer from `PendingDeletion` that the key is permanently deleted. Do not infer from `Disabled` that external raw key copies are useless.

### 12.2. Separating Certificate Lifecycle from Key Lifecycle

A management workflow should track two state chains:

```text
CERTIFICATE:
  ISSUED -> ACTIVE -> REVOKED / EXPIRED -> ARCHIVED

PRIVATE KEY:
  GENERATED -> ACTIVE -> DISABLED/RETIRED
           -> DESTROY_PENDING -> DESTROYED
```

Both chains link via **key ID, public key fingerprint, certificate serial/issuer, and purpose**. One private key may bind to multiple certificates; one certificate may be replaced by a new certificate using the same key or a new key. Policy must define which scenarios are permitted.

### 12.3. Do Not Use Certificate Revocation to Replace IAM Revocation

If an attacker holds permission to call the HSM Sign API, revoking the certificate may cause relying parties to reject the certificate, yet **the HSM can still execute Sign**. Revoke IAM grants/sessions, block signer workloads, and disable corresponding key operations.

Conversely, revoking an IAM principal does not make relying parties stop trusting the old certificate if the private key was copied. Publish revocation/trust updates.

### 12.4. Destroying Keys and Copies

Before destruction, know:

- Does key material exist in HSM replicas, backup blobs, or disaster recovery domains?
- Are there export files, PKCS#12/PEM, keystores, secret manager versions, or process dumps?
- Does the provider use a logical key with multiple material versions or separate resources?
- What are deletion propagation and retention periods?
- Can a recovery key/backup domain restore the material?
- Which certificates/public evidence must be retained?

If you cannot prove all copies were destroyed, reports must state **verified scope and residual copies/unknowns**. Never claim "key deleted everywhere" based on one successful Delete API call.

## 13. Destruction Readiness: Conditions Before Destroying a Private Key

Certificate revocation is an important condition, yet not the sole condition. A key is eligible for destruction only when **trust, dependencies, evidence, backup/DR, and retention** have been addressed.

### 13.1. Pre-Destruction Checklist

1. **Identity:** identify exact key ID/version, public key fingerprint, and all certificates using that key.
2. **Issuer:** identify authoritative CA/issuer and corresponding revocation workflow.
3. **Revocation request:** has the CA accepted the request with accurate serial/reason/time?
4. **Publication:** have CRL/OCSP or trust-store updates been published?
5. **Propagation:** have relying parties/regions/partners applied it or approved residual risk?
6. **Use containment:** have new HSM/KMS Sign/handshake/operations been blocked per goal?
7. **Replacement:** has a new certificate/key been deployed if service must continue?
8. **Historical evidence:** are certificates, public keys, chains, CRL/OCSP, timestamps, and audits preserved?
9. **Data dependencies:** do encrypted data, signed records, or protocol dependencies need the old private key?
10. **Backups:** have snapshots, replicas, HSM backup domains, and exported copies been inventoried?
11. **Recovery:** do any valid recovery needs remain? If so, is a safe plan in place?
12. **Legal/retention:** have legal holds, contracts, regulatory retention, and evidence needs been checked?
13. **Approval:** have Owner, Security/PKI, Data owner, and operator approved per separation of duties?
14. **Destruction:** has the provider operation completed, no longer pending?
15. **Verification:** does evidence show the key is no longer usable/recoverable in controlled scope, with residual copies reported?

### 13.2. When Might an Old Key Need Longer Retention?

Certain **decryption keys** may need retention to open historical data; certain **CA signing keys** may be needed to finish CA operations or issue CRLs/OCSP during a transition plan. For typical leaf signing private keys, retaining the private key solely for historical Verify is usually unwarranted since the public key suffices for Verify.

If an old key must be retained temporarily for migration:

- Allow only **minimal operations**.
- Separate migration operator privileges from business signers.
- Enforce time limits, approvals, and auditing.
- Never use a compromised key to generate new signatures.
- Keep the key inside the HSM boundary with a clear destruction schedule.

### 13.3. When to Revoke Immediately Even Before Destruction Is Possible

If a private key is compromised, the certificate must be revoked per incident policy as soon as an authorized decision is made, even if:

- Historical data still needs processing.
- Backups/DR have not yet migrated.
- Evidence collection is not yet 100% complete.
- The private key remains in the HSM for containment/migration.

**Revocation does not require destroying the private key first.** You can revoke trust, disable Sign, preserve the key inside the boundary for investigation/migration, and then destroy when eligible.

## 14. Java 17: Policy Gate for Certificate Status and Destruction

The following example models two separate decisions:

- **Certificate acceptance:** can a relying party accept certificate status evidence?
- **Private-key destruction:** is the key eligible for destruction?

It does not fetch CRL/OCSP itself, call KMS/HSM, or replace PKIX validation. Its goal is to demonstrate **revocation status must be handled before destruction**, while destruction requires additional conditions.

~~~java
import java.time.Instant;
import java.util.Objects;

public final class CertificateRevocationDestructionPolicy {
    private CertificateRevocationDestructionPolicy() {}

    enum CertificateStatus {
        GOOD, REVOKED, UNKNOWN, UNAVAILABLE
    }

    enum FailureMode {
        HARD_FAIL, SOFT_FAIL
    }

    record StatusEvidence(
            CertificateStatus status,
            boolean issuerVerified,
            boolean signatureVerified,
            Instant thisUpdate,
            Instant nextUpdate,
            Instant revocationTime
    ) {}

    record TrustDecision(boolean accepted, String reason) {}

    record DestructionPrerequisites(
            boolean certificateRevocationRequirementSatisfied,
            boolean relyingPartiesReviewed,
            boolean keyUseDisabled,
            boolean replacementReady,
            boolean publicEvidencePreserved,
            boolean backupAndReplicaReviewed,
            boolean dependenciesResolved,
            boolean retentionAndLegalHoldCleared,
            boolean independentApproval
    ) {}

    record DestructionDecision(boolean allowed, String reason) {}

    static TrustDecision evaluateCertificateStatus(
            StatusEvidence evidence,
            Instant now,
            FailureMode failureMode
    ) {
        Objects.requireNonNull(evidence);
        Objects.requireNonNull(now);
        Objects.requireNonNull(failureMode);

        if (!evidence.issuerVerified() ||
                !evidence.signatureVerified()) {
            return new TrustDecision(false, "STATUS_EVIDENCE_NOT_AUTHENTIC");
        }
        if (evidence.status() == CertificateStatus.REVOKED) {
            return new TrustDecision(false, "CERTIFICATE_REVOKED");
        }
        boolean fresh = evidence.thisUpdate() != null &&
                evidence.nextUpdate() != null &&
                !now.isBefore(evidence.thisUpdate()) &&
                now.isBefore(evidence.nextUpdate());
        if (!fresh || evidence.status() == CertificateStatus.UNKNOWN ||
                evidence.status() == CertificateStatus.UNAVAILABLE) {
            if (failureMode == FailureMode.HARD_FAIL) {
                return new TrustDecision(false, "STATUS_UNKNOWN_OR_STALE");
            }
            return new TrustDecision(false,
                    "SOFT_FAIL_REQUIRES_SEPARATE_LOCAL_RISK_DECISION");
        }
        return new TrustDecision(true, "STATUS_GOOD_AND_FRESH");
    }

    static DestructionDecision evaluateDestruction(
            DestructionPrerequisites p
    ) {
        Objects.requireNonNull(p);
        if (!p.certificateRevocationRequirementSatisfied()) {
            return new DestructionDecision(false, "REVOCATION_REQUIREMENT_NOT_SATISFIED");
        }
        if (!p.relyingPartiesReviewed()) {
            return new DestructionDecision(false, "RELYING_PARTIES_NOT_REVIEWED");
        }
        if (!p.keyUseDisabled()) {
            return new DestructionDecision(false, "KEY_USE_NOT_DISABLED");
        }
        if (!p.replacementReady()) {
            return new DestructionDecision(false, "REPLACEMENT_NOT_READY");
        }
        if (!p.publicEvidencePreserved()) {
            return new DestructionDecision(false, "PUBLIC_EVIDENCE_NOT_PRESERVED");
        }
        if (!p.backupAndReplicaReviewed()) {
            return new DestructionDecision(false, "BACKUPS_NOT_REVIEWED");
        }
        if (!p.dependenciesResolved()) {
            return new DestructionDecision(false, "DEPENDENCIES_REMAIN");
        }
        if (!p.retentionAndLegalHoldCleared()) {
            return new DestructionDecision(false, "RETENTION_OR_LEGAL_HOLD");
        }
        if (!p.independentApproval()) {
            return new DestructionDecision(false, "APPROVAL_MISSING");
        }
        return new DestructionDecision(true, "READY_FOR_CONTROLLED_DESTRUCTION");
    }

    public static void main(String[] args) {
        Instant now = Instant.parse("2026-11-28T10:00:00Z");
        StatusEvidence revoked = new StatusEvidence(
                CertificateStatus.REVOKED, true, true,
                Instant.parse("2026-11-28T09:00:00Z"),
                Instant.parse("2026-11-28T11:00:00Z"),
                Instant.parse("2026-11-28T08:30:00Z"));

        DestructionPrerequisites incomplete =
                new DestructionPrerequisites(
                        true, false, true, true, true,
                        false, false, true, false);

        System.out.println("Certificate accepted: " +
                evaluateCertificateStatus(
                        revoked, now, FailureMode.HARD_FAIL).accepted());
        System.out.println("Destruction allowed: " +
                evaluateDestruction(incomplete).allowed());
        System.out.println("Destruction reason: " +
                evaluateDestruction(incomplete).reason());
    }
}
~~~

Illustrative output:

~~~text
Certificate accepted: false
Destruction allowed: false
Destruction reason: RELYING_PARTIES_NOT_REVIEWED
~~~

### 14.1. Limitations of the Example

1. **StatusEvidence** is mocked metadata; production must verify CRL/OCSP signatures, issuer, CertID, freshness, and chain using PKI libraries/providers.
2. Code treats **SOFT_FAIL** as a state needing a separate decision rather than auto-accepting. This is intentional to avoid turning unavailable into good.
3. **certificateRevocationRequirementSatisfied** means revocation was published when policy required, or evidence/approval confirmed no revocation entry was needed; it does not prove all clients enforced it.
4. **keyUseDisabled** must be confirmed at HSM/KMS and workloads, not just in an application database.
5. Boolean prerequisites must come from authoritative evidence/approval services, never directly from clients.
6. Code does not check CA hierarchy, trust anchor removal, certificate paths, or historical timestamps.
7. Code does not execute Destroy; it only makes a policy decision prior to a controlled operation.

### 14.2. When to Use Hard-Fail?

For certificates authenticating **high-risk service identities, administrative access, or CA relationships**, failing to obtain status may require rejection. For other systems, soft-fail may be considered yet requires **risk acceptance, cache freshness, outage handling, and monitoring**.

Never configure soft-fail solely to avoid downtime without documenting under which conditions an attacker could continue having a revoked certificate trusted.

## 15. Java 17: PKIX Revocation Checking with CRL

Java PKI provides **CertPathValidator** and **PKIXRevocationChecker** to validate certificate paths and revocation status. The example below illustrates configuring CRL preference without fallback to other mechanisms.

~~~java
import java.security.GeneralSecurityException;
import java.security.cert.CertPath;
import java.security.cert.CertPathValidator;
import java.security.cert.PKIXCertPathValidatorResult;
import java.security.cert.PKIXParameters;
import java.security.cert.PKIXRevocationChecker;
import java.security.cert.TrustAnchor;
import java.util.EnumSet;
import java.util.Set;

public final class PkixCrlValidation {
    private PkixCrlValidation() {}

    public static PKIXCertPathValidatorResult validate(
            CertPath certificatePath,
            Set<TrustAnchor> approvedTrustAnchors
    ) throws GeneralSecurityException {
        CertPathValidator validator =
                CertPathValidator.getInstance("PKIX");

        PKIXParameters parameters =
                new PKIXParameters(approvedTrustAnchors);
        parameters.setRevocationEnabled(true);

        PKIXRevocationChecker checker =
                (PKIXRevocationChecker) validator.getRevocationChecker();
        checker.setOptions(EnumSet.of(
                PKIXRevocationChecker.Option.PREFER_CRLS,
                PKIXRevocationChecker.Option.NO_FALLBACK
        ));
        parameters.addCertPathChecker(checker);

        return (PKIXCertPathValidatorResult)
                validator.validate(certificatePath, parameters);
    }
}
~~~

### 15.1. How to Read This Example

- **Trust anchors** must come from an approved trust store; never take them directly from peer-sent certificates.
- **CertPath** must be built from the right certificate chain; the trust anchor is normally supplied separately.
- **PREFER_CRLS** instructs the checker to prefer CRLs.
- **NO_FALLBACK** prevents falling back to another revocation mechanism when CRLs are unavailable.
- Actual revocation checking depends on **JDK provider, CRL distribution points, configuration, and status sources**.
- When validation fails, applications must distinguish **revoked, status unavailable, invalid chain, expired certificate, and config errors** in handling/logs.

### 15.2. Additional Production Configurations Needed

1. Protected trust stores and trust anchors updated per governance.
2. CRL distribution points reachable from the runtime environment, or CRLs supplied via verified offline sources.
3. CRL signature, issuer, scope, and `thisUpdate`/`nextUpdate` checked.
4. Explicit policies for cache/refresh, network timeouts, and stale status.
5. Audits do not log private keys, credentials, or sensitive handshake data.
6. Unit/integration tests cover revoked certificates, good certificates, stale CRLs, wrong-issuer CRLs, and unavailable CRLs.
7. If using OCSP, configure and test separately; never infer from a CRL example that OCSP is verified.

**Never use SOFT_FAIL as a workaround for OCSP/CRL connectivity issues** when security policy mandates hard-fail. Any soft-fail exception requires risk acceptance and telemetry.

## 16. Certificate Renewal, Reissue, and Rekey Before Destruction

Before destroying an old private key, determine whether the replacement certificate uses **new key material** or merely reissues a certificate with the same public key.

| Action | Certificate | Public/private key | Meaning |
| --- | --- | --- | --- |
| **Renew/reissue with same key** | New certificate; serial/validity may differ | Key pair unchanged | Does not satisfy policies requiring key material replacement |
| **Rekey** | New certificate | New key pair generated | Transitions identity/certificate to a new public key |
| **Replace issuer/CA** | Chain or issuer changes | May change leaf and/or CA keys | Trust hierarchy migration |
| **Revoke old certificate** | Old serial marked revoked | Key may still exist | Relying parties need status updates |
| **Destroy old private key** | Certificate/public evidence may still be retained | Private material destroyed | Prevents reusing key within controlled boundary |

### 16.1. Risk of Reissuing with the Same Key After Compromise

If a private key was exposed, requesting a new certificate with the **same public key** does not remediate the compromise. The attacker still possesses the corresponding private key and can use the new certificate if the issuer reissues it.

In a compromise, **truly rekey**: generate a new key pair, issue a new certificate with the new public key, update clients, and revoke the old certificate. Check the SPKI fingerprint to verify the key changed.

### 16.2. When Can You Reissue with the Same Key?

Some routine situations may reissue with the same key if:

- The private key remains protected and within its cryptoperiod.
- Only certificate attributes or validity need updating per policy.
- PKI profile/algorithm and risk assessment allow it.
- No mandatory time-based or incident-based rekey requirement applies.

Never confuse **certificate renewal** with **key rotation** in inventories and reports.

### 16.3. Changing Keys Requires Downstream Checks

When rekeying:

- Update certificates on load balancers, ingress, proxies, sidecars, and services.
- Update client trust/pinning if present.
- Update bidirectional mTLS peer configurations.
- Check HSM key aliases/versions and workload IAM.
- Drain connection pools or TLS sessions as needed.
- Retain old public certificates for historical Verify when required.

## 17. Destroying Private Keys by Certificate Type

### 17.1. TLS Server/Client Authentication Key

When a leaf certificate is revoked:

1. Stop presenting the old certificate/private key for new handshakes.
2. Revoke the certificate and publish status.
3. Deploy the new certificate/key.
4. Update sessions/caches and verify mTLS peers.
5. Retain certificate chain/status evidence.
6. Disable/destroy old private key after dependency/backup review.

TLS traffic keys of already-established sessions are **session-specific keys**, not the certificate's private key. Handle session resumption/connection draining separately.

### 17.2. Code-Signing Key

A revoked code-signing certificate can affect whether OSes, package managers, or deployment pipelines trust signed artifacts. Steps:

- Stop signing new releases with the old key/certificate.
- Revoke the certificate and update trust/status per distribution platform.
- Inventory signed artifacts, timestamps, and release provenance.
- Create a new signer in the HSM/signing service.
- Decide handling for old artifacts: continue trusting, block, or re-sign per release policy.
- Destroy the private key after evidence/backup review.

**Re-signing old artifacts** does not erase the fact they were once signed with the old key; preserve provenance and release history.

### 17.3. Document/Electronic Signing Key

For document signing, certificate revocation can impact current and historical signature evaluation. Retain:

- Original document and signature container.
- Certificate chain, OCSP/CRL evidence.
- Trusted timestamps and validation material if required by profile.
- Revocation decisions and timeline milestones.

Do not delete the private key before preserving needed evidence, yet also **do not retain the private signer solely for Verify**. The public key suffices for verification math; trust evaluation needs separate evidence.

### 17.4. Intermediate CA Signing Key

When an intermediate key is retired/compromised:

- Parent CA handles the intermediate's certificate per PKI policy.
- Assess leaf certificates issued by the intermediate.
- Switch issuance to a new intermediate.
- Ensure CRL/OCSP responders and certificate statuses remain trustworthy.
- Retain CA databases, serial allocations, audits, and needed signed artifacts.
- Destroy the old private key after migration/retention completion and approval.

### 17.5. Root CA Signing Key

Root keys are normally offline and follow dedicated procedures. When retiring:

- Create a new root hierarchy and distribute the trust anchor via governance channels.
- Plan cross-signing/transition if the profile permits.
- Notify relying parties and address devices unable to update automatically.
- Retain root certificate, policy, ceremony evidence, and historical certificate chains.
- Destroy the root private key via key ceremony and quorum.

If a root key is compromised, **trust anchor removal/replacement** is a broader governance decision than revoking a leaf certificate. Never rely on CRL alone as the sole mechanism.

## 18. Case Study: Revoking a Payments API Certificate Before Key Destruction

A Java payments platform runs a **Payments API** using an X.509 certificate for mTLS. The private key stays in an HSM; the certificate was issued by an enterprise intermediate CA. Partners may cache chains and OCSP responses.

### 18.1. Detection

A security scanner discovers the private key was exported into a build artifact with broad read access. There is no proof partners downloaded the artifact, yet the key appeared outside approved boundaries.

**Initial conclusion:** Private key exposure is confirmed in the artifact; external reading or usage is unconfirmed. The certificate must be treated as compromised per incident policy.

### 18.2. Containment and Revocation

1. Block build artifact downloads and preserve evidence in a controlled store.
2. Revoke credentials/grants of the involved pipeline.
3. Stop using the old private key/certificate for new handshakes.
4. Request the intermediate CA revoke the old certificate serial with an appropriate reason.
5. Publish CRL/OCSP updates and verify response/CRL signatures, issuer, and freshness.
6. Generate a new key pair in the HSM, obtain a new certificate, and deploy to Payments API.
7. Notify partners; check OCSP caches and client adoption.

### 18.3. Evidence and Destruction

Before destroying the old private key, the team verifies:

- Certificate serial, issuer, SPKI fingerprint, and all endpoints using the key.
- CRL/OCSP published and partners confirmed adoption.
- HSM disabled Sign/TLS operations with the old key.
- Connection pools/session tickets handled per runbook.
- Artifact/backup copies inventoried and access restricted.
- Public certificate, chain, revocation response, and timeline stored.
- No valid dependencies require the old private key.
- Destruction approved by owner/Security/KMS operator.

Then the HSM executes destruction per provider semantics; audits log key reference, timestamp, and outcome. The report still notes **inability to prove all copies outside the organization were deleted**, lacking evidence.

### 18.4. What Happens If Only the Key Is Destroyed?

If the private key is destroyed without revoking the certificate, an attacker holding a copy can still use the key with the old certificate against clients unaware of revocation status. Destroying in the HSM only eliminates material inside that boundary.

### 18.5. What Happens If Only the Certificate Is Revoked?

If the certificate is revoked while the private key persists and the HSM still allows Sign/handshakes, legacy services can continue performing cryptographic operations with that key. Properly configured relying parties will reject the certificate, yet private-key usage remains an operational and forensic risk.

**PKI revocation, HSM key-use disabling, replacement rollout, and controlled destruction must be coordinated.**

## 19. When Is Revocation Not a Mandatory Step?

The lesson title emphasizes **certificate revocation before destruction**, yet policy must reflect actual certificate status and purpose. Not every private key destruction requires issuing a new revocation event.

### 19.1. Cases Typically Requiring Revocation

- Certificate remains within validity and is still trusted by relying parties, while key/identity is no longer safe.
- Private key is compromised or shows signs of custody loss.
- Certificate issued in error, subject no longer authorized, or key usage no longer permitted.
- CA/intermediate key incident requiring trust hierarchy updates.
- Policy/contract mandates revocation upon decommission prior to expiry.

### 19.2. Cases Where Archiving/Retiring May Suffice

- Certificate already expired and is no longer used; policy does not require adding a revocation entry.
- Test certificate never introduced into an external trust domain.
- Key replaced in an internal environment using a dedicated trust registry without CRL/OCSP.
- Certificate never issued or trusted by any relying party.

Even without creating a revocation entry, you must **record lifecycle state, halt usage, retain necessary evidence, and process the private key**. Upon compromise, never use future expiry as an excuse to delay trust updates.

### 19.3. CertificateHold vs Permanent Revocation

Some PKI profiles support a temporary hold state; under appropriate conditions, holds can be lifted via CRL update workflows. This is not the default handling for a confirmed-compromised private key. **keyCompromise/cACompromise** usually mandates decisive revocation and key/certificate replacement; restoring trust requires independent evaluation.

## 20. Auditing and Evidence for Revocation/Destruction

A revocation and a destruction require **different evidence**. CRL/OCSP proves status published by the issuer; HSM/KMS audits prove key lifecycle operations executed in the backend.

### 20.1. Revocation Evidence

Store:

- Certificate DER/PEM or immutable reference, serial number, issuer, and fingerprint.
- Revocation request, approver, reason code, and timestamp.
- Signed CRL or signed OCSP response with `thisUpdate`/`nextUpdate`.
- CRL issuer/OCSP responder certificates and chain needed to verify responses.
- Proof that distribution points/responders published updates.
- Relying-party acknowledgements, cache age, and negative-test results.
- Milestones for containment, replacement, and effective enforcement.

### 20.2. Key Destruction Evidence

Store:

- Key ID/material version, provider, HSM partition/security domain.
- Pre/post key state, operation, and request/reference ID.
- Requester, approver, operator, and witness per policy.
- Dependency/backup/replica/retention reviews.
- Timestamps for scheduled deletion, pending period, and destruction completion.
- Evidence key can no longer be used or restored within checked scope.
- Residual copies/unknowns and risk acceptance decisions.

**Never store private key bytes or HSM PINs in audit records.** Certificates/public keys can generally be stored, though metadata, tenant identities, and system details still need classification.

### 20.3. Do Not Confuse Publishing with Enforcement

A CRL file may be published, yet:

- Distribution points are unreachable from some clients.
- Clients do not refresh or cache too long.
- Clients soft-fail when status is unavailable.
- Old TLS sessions remain unclosed.
- Separate trust anchors or pinning still allow connections.

Therefore, audits must record **publication evidence** and **consumer enforcement evidence** separately.

### 20.4. Do Not Confuse API Delete with Global Destruction

A KMS DeleteKey success proves the backend executed the operation per provider semantics. It does not by itself prove:

- No HSM backup blobs or replicas remain.
- No exported private-key files remain.
- No key copies sit in process dumps or old images.
- Attackers do not hold raw keys.
- The certificate was revoked across all relying parties.

Describe the **verified destruction scope** without overclaiming.

## 21. Test Matrix for Revocation Before Destruction

### 21.1. Certificate Status and PKI

| Test case | Expected result |
| --- | --- |
| Certificate status good, response signed by right issuer and fresh | Validation may proceed if other checks pass |
| Certificate status revoked | Relying party rejects per policy |
| OCSP status unknown | Do not interpret as good |
| CRL expired/`nextUpdate` passed | Do not accept as fresh status |
| Wrong CRL signature | Reject CRL |
| CRL issuer wrong scope | Reject or do not use that response |
| OCSP CertID mismatches issuer/serial | Reject response |
| OCSP response signed by unauthorized responder | Reject response |
| OCSP response stale | Apply failure policy; do not treat as good |
| CRL/OCSP endpoint unavailable | Hard/soft-fail per approved policy |
| Certificate serial appears in CRL | Revoked is recognized |
| CertificateHold removed | Accept only if profile and issuer policy permit |
| Leaf certificate revoked | Chain validation rejects leaf per policy |
| Intermediate CA certificate revoked | Chains depending on intermediate are re-evaluated |
| Root trust anchor compromised | Trust store update/removal, not just CRL lookup |

### 21.2. Key Use and Destruction

| Test case | Expected result |
| --- | --- |
| Certificate revoked while HSM Sign still enabled | Security control detects; block key use per incident policy |
| IAM principal revoked while raw key copy exists | Do not claim raw copy is gone; assess replacement/residual risk |
| Private key destroyed while CRL not updated | Test shows relying party may still trust; workflow must handle trust |
| CRL published while client has stale cache | Client adoption/negative test detects propagation gap |
| Key disabled while backup still restorable | Do not report destruction complete |
| Key in PendingDeletion | Do not report destroyed |
| HSM backup of revoked key restored | Restore workflow denies or keeps key inactive per policy |
| Certificate renewal using same SPKI after compromise | Check detects true rekey did not happen |
| Key-v2 deployed while a proxy still serves cert-v1 | Telemetry/canary detects old serial |
| TLS connection opened prior to revocation | Session/connection policy handled per incident plan |
| Old public certificate needed for historical Verify | Verify uses public evidence without private key |
| Legal hold still active | Destruction gate denies |
| Backups/replicas not inventoried | Destruction gate denies |
| Relying parties not reviewed | Destruction gate denies or requires approved exception |
| CA key compromised and CRL signed by that key | Do not blindly trust response; use parent/trust recovery plan |

### 21.3. End-to-End Testing

A drill should run from **revoke request → CRL/OCSP publication → relying-party rejection → key-use disable → replacement deployment → public evidence preservation → backup/retention review → destruction**. Each step needs a correlation ID and an accountable owner.

Do not merely test API success. Prove **actual clients reject the old certificate** and **the old key can no longer execute new operations**.

## 22. Anti-Patterns in Revocation and Destruction

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| **Destroy private key before thinking of revocation** | Attacker holding a copy may still be trusted | Contain, revoke/trust update, then destroy via gate |
| **Revoke certificate while letting HSM keep signing** | Service keeps creating new signatures with untrusted key | Revoke IAM/key-use and disable operations |
| **Delete certificate only from server** | Clients with separate caches/trust still trust old cert | CRL/OCSP/trust update and consumer verification |
| **Change certificate while keeping exposed private key** | Attacker still holds matching key | Generate new key pair and verify different SPKI |
| **Merely wait for certificate expiry** | Attacker can use key during remaining validity | Revoke promptly when risk/policy requires |
| **Treat OCSP `good` as fully valid certificate** | Skips chain, name, usage, algorithm, and validity | Perform complete PKIX validation |
| **Treat OCSP `unknown` as `good`** | Ignores indeterminate status | Apply explicit hard/soft-fail policy |
| **Use stale OCSP responses indefinitely** | Misses new revocations | Check freshness and cache TTL |
| **Publish CRL and claim all clients applied it** | Misses offline clients/caches/soft-fail | Measure consumer enforcement |
| **Assume every client checks revocation** | Some stacks skip or soft-fail | Inventory/test each relying party |
| **Neglect old TLS sessions** | Already-authenticated connections can continue | Drain/close/resumption policy as needed |
| **Revoke root CA via single CRL** | Trust anchor may persist in stores | Governance and trust-store removal/rollover |
| **Use compromised CA key to sign new CRL** | Status responses may be untrustworthy | Parent CA/delegated trusted responder plan |
| **Mark destroyed right after schedule-deletion API** | Key may stay pending/cancelable | Confirm provider destruction state |
| **Delete public certificate alongside private key** | Loses evidence for historical Verify/forensics | Keep public material and validation evidence |
| **Keep private key solely to verify old signatures** | Retains unnecessary new-signing capability | Keep public key/certificate/evidence |
| **Fail to check all certificates sharing a key** | Misses other serials/issuers | Map SPKI fingerprint to all certificates |
| **Fail to inventory HSM backups/replicas** | Key can be restored post-destruction | Dependency graph and backup review |
| **Fail to distinguish revoked vs expired** | Misreports states, mishandles historical validation | Track status and validity separately |
| **Treat soft-fail as safe default** | Status outages may keep revoked certs trusted | Risk acceptance, telemetry, and hard-fail when needed |
| **Test only with one Java client** | Misses proxies, mobile, partners, and legacy clients | Consumer matrix and end-to-end tests |
| **Fail to record revocation publication/enforcement times** | Unknown actual lag | Record each UTC milestone separately |
| **Report "deleted everywhere" after one Delete API** | Overclaims beyond evidence | State verified backend/copies and residual risk |

## 23. Operational Checklist: Certificate Revocation Before Destruction

1. **Certificate identity:** Have serial, issuer, subject/SAN, fingerprint, validity, and key usage?
2. **Key mapping:** Have matching key ID/version and SPKI fingerprint?
3. **Shared key use:** Do other certificates share the same public key?
4. **Reason:** Is revocation reason appropriate (`keyCompromise`, `cACompromise`, `superseded`, `cessationOfOperation`, or other)?
5. **Times:** Are revocation date, invalidity date, detection time, and publication time recorded separately?
6. **Authority:** Has the authoritative CA/issuer accepted the request?
7. **CRL:** Correct issuer, scope, signature, `thisUpdate`/`nextUpdate`, and serial?
8. **OCSP:** Correct CertID, responder authorization, signature, and freshness?
9. **Stapling:** Does server hold fresh responses; do clients check and enforce?
10. **Must-Staple:** Are certificate/client support aligned with profile and tested?
11. **Failure policy:** Are soft-fail/hard-fail approved per client/risk domain?
12. **CA hierarchy:** Leaf, intermediate, or root? Need parent revocation or trust-anchor removal?
13. **Trust distribution:** Have CRL/OCSP/truststore/JWKS/pinning been updated?
14. **Consumer adoption:** Are there acknowledgements and negative tests for partners/offline clients?
15. **Session handling:** Do TLS connections, tickets, tokens, and app sessions need draining/revoking?
16. **Replacement:** Have new key pair/certificate been generated and deployed?
17. **Rekey verification:** If compromised, does the new SPKI fingerprint differ from the old key?
18. **Key use:** Have HSM/KMS Sign/Agree/Decrypt operations been blocked within right scope?
19. **Public evidence:** Are certificate, public key, chain, CRL/OCSP, timestamps, and audits stored?
20. **Dependencies:** Do no valid data/protocols/operations need the old private key?
21. **Backups:** Have HSM backups, replicas, snapshots, keystores, exports, and secret versions been inventoried?
22. **Recovery:** Cannot a revoked key be restored and reactivated from old backups?
23. **Retention:** Have legal holds, contracts, audits, and historical validation obligations been handled?
24. **Approval:** Did Owner, Security/PKI, Data owner, and operator approve independently?
25. **Destruction:** Did backend confirm destroyed, not just scheduled/pending?
26. **Copies:** Does report distinguish verified copies from unverified external copies?
27. **Audit:** Are change/incident IDs, operation results, approvers, UTC timestamps, and provider references present?
28. **Post-check:** Old cert rejected, new cert accepted, old key creates no new operations?
29. **Historical verification:** Can old signatures still be checked with public evidence and proper trust policy?
30. **Closure:** Are residual risk, consumer lag, and follow-up owners documented?

## 24. Key Takeaways

- **Certificate revocation and private-key destruction are two different actions.** Revocation changes trust decisions; destruction eliminates key material within controlled scope.
- **Destroying a private key does not automatically revoke a certificate.** Attackers holding a copy can still use the key if relying parties continue trusting the certificate.
- **Revoking a certificate does not automatically block HSM Sign/Decrypt.** Revoke IAM/key-use and disable corresponding operations.
- **CRL and OCSP are status mechanisms** with scope, freshness, issuer/responder signatures, and cache behaviors requiring verification.
- **OCSP `good` does not replace full PKIX validation.** Unknown/unavailable does not automatically mean good; soft-fail/hard-fail must follow risk policy.
- **OCSP stapling distributes status responses**, does not replace certificates/keys, and does not ensure every client checks them.
- **Revocation publication does not mean global enforcement.** Caches, offline clients, TLS sessions, and soft-fail can prolong trust windows.
- **Leaf, intermediate, and root CAs require different handling.** Root trust anchors normally require trust-store governance, not just CRLs.
- **Renewing/reissuing with the same key is not rekeying.** Upon private key compromise, generate a new key pair and update public trust.
- **Historical signatures do not need the private key to Verify.** Retain public certificates, chains, CRL/OCSP, timestamps, and signed evidence per retention.
- **Never destroy keys before dependency, backup/DR, evidence, and legal reviews.** For active compromises, execute containment/revocation immediately, while destruction follows the gate.
- **Pending deletion is not destroyed.** Verify provider semantics, replicas, backups, and residual copies.
- **Final outcomes need evidence:** old certificate rejected by relying parties, old key creates no new operations, replacement works, and historical public evidence is preserved.

Before destroying a private key bound to a certificate, ask: **"Who still trusts this certificate and how do they receive revocation status?", "Has the old key been blocked from use and have dependencies/backups been handled?", "What evidence shows historical signatures can still be evaluated without keeping the private key?"** Once verified answers exist backed by **PKI status, HSM/KMS audits, consumer tests, dependency inventories, and destruction evidence**, destruction is complete without leaving behind a trusted certificate or losing needed data/evidence.
