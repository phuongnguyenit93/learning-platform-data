# Impact on Certificates When a Key Is Compromised or Revoked

One day, operations discovers that the **API Gateway's private key** may have been copied off a server via an unprotected configuration backup. The TLS certificate issued by the CA to the gateway **still has three months left before expiration**, the hostname matches, the CA signature is valid, and TLS operations continue succeeding. Is the system still safe?

**No.** A certificate is a **signed attestation** binding a public key to an identity and specific usage attributes. If the corresponding private key leaked, an attacker can impersonate the endpoint or perform operations that key permits under certain conditions, **even though the certificate has not expired**. Administrators must **isolate the suspected key, assess scope, revoke the certificate, issue a new keypair/certificate, distribute updated trust state, and verify actual behavior of relying parties**.

The problem is especially tricky because:

- **Revoking a certificate does not erase a stolen private key.**
- **Deploying a new certificate does not automatically stop clients from trusting the old certificate.**
- **OCSP/CRL may be cached**, interrupted, or skipped by some clients.
- **Open TLS connections, resumed sessions, or already-issued tokens** may have lifecycles distinct from initial certificate checks.
- If the exposed key is an **Intermediate CA private key**, scope goes beyond one service: the attacker can mint forged certificates under the affected trust chain.
- A digital signature made prior to the incident may still need **signing-time proof and historical trust status**, rather than being equated with accepting new signatures post-compromise.

**Impact on certificates** in the **Revocation and compromise** chapter connects **key lifecycles, PKI/X.509 systems, KMS/HSM, workload authentication, digital signatures, access control, and auditing**. The lesson belongs to the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, covering key management from generation, provisioning, storage, usage, and rotation to revocation/destruction; the goal is designing workflows that **respond to real incidents, not merely flipping a status flag**.

## 1. Learning objectives

After this lesson, you can:

1. Explain relationships among **private keys, public keys, X.509 certificates, issuing CAs, trust anchors, certificate chains**, and verifying parties (**relying parties**).
2. Distinguish **key compromise, certificate revocation, certificate expiration, certificate renewal, certificate reissuance, key rotation, and key disable/destroy**.
3. Classify impact when **TLS server private keys, mTLS client private keys, code/document signing keys, Intermediate CA keys, or Root CA keys** are compromised.
4. Describe workflows to **validate certificate paths, identity/SAN, KeyUsage/EKU, validity periods, and revocation status**.
5. Understand how **Certificate Revocation Lists (CRL)**, **Online Certificate Status Protocol (OCSP)**, **OCSP stapling**, caching, and freshness affect time-to-effective-revocation.
6. Distinguish **OCSP good / revoked / unknown** and choose **fail-open / fail-closed** per threat model.
7. Design an **incident runbook**: isolate identities, stop KMS/HSM abuse, issue new keypair/certificate, revoke old certificate, update trust stores, and test.
8. Evaluate revocation impact on **TLS/mTLS, JWT/JWS, historical document signatures, certificate pinning, workload identities, API gateways, and backup/DR**.
9. Read **Java 17** examples of certificate evaluation policy and JCA **PKIXRevocationChecker**, understanding the boundary between policy simulation and real X.509 certificate validation.

## 2. What does a certificate actually certify?

### 2.1. A certificate is not the private key

An X.509 certificate typically contains:

| Component | Role | Needs secrecy? |
|---|---|---|
| **Subject/SAN** | Identity certified by CA per policy | Usually no |
| **Subject public key** | Public key corresponding to subject's private key | No |
| **Issuer, serial number** | Identifies issuing CA and certificate within issuer scope | No |
| **Validity: notBefore/notAfter** | Certificate validity interval | No |
| **KeyUsage/EKU** | Constrains usage types per certificate profile | No |
| **BasicConstraints, pathLen** | Distinguishes CA capability and chain depth | No |
| **Authority/Subject Key Identifiers** | Aids building/validating certificate paths | No |
| **CRL Distribution Points / AIA OCSP** | Hints status/issuer sources to validators | No |
| **Issuer CA signature** | Allows verifying certificate was signed by CA | No |
| **Corresponding private key** | Secret proving possession, signing, or decrypting per algorithm | **Yes, must be protected** |

Certificates **can be published publicly**, yet public keys and metadata must be authenticated via a **trusted path** and **exact target identity**. The private key normally resides separately on a **service, HSM/TPM, or provider key handle**; it is not inside the public X.509 certificate.

### 2.2. Trust chain

~~~mermaid
flowchart TD
    Root["Root CA / Trust anchor in trust store"] --> I["Intermediate CA certificate"]
    I --> L["Leaf certificate: api.example.internal"]
    L --> S["Service holding corresponding private key"]
    C["TLS Client / Relying party"] --> V["Path validation + hostname/SAN + EKU + revocation"]
    V --> Root
    V --> I
    V --> L
    S --> H["TLS handshake proof of possession"]
    H --> C
~~~

A relying party does not ask only **is the CA signature on the certificate valid?** It must simultaneously check:

1. Is there a valid **certificate path** to a trust anchor the relying party already trusts?
2. Does the certificate match the expected **hostname, URI/SPIFFE identity, or subject**?
3. Is it within its **validity period**, using permitted algorithms and key sizes?
4. Do **KeyUsage, ExtendedKeyUsage (EKU), BasicConstraints, policy constraints, and name constraints** conform to profile?
5. Is the certificate/CA **revoked or distrusted** under policy?
6. Did the peer actually **prove control of the corresponding private key** in the protocol?
7. Post-authentication, does the caller hold **business/IAM permission** to access that resource?

A certificate with SAN **api.example.internal** must never be trusted to authenticate **payments.example.internal**. Nor does a `clientAuth` mTLS certificate automatically grant access to every tenant or KMS Decrypt permission.

### 2.3. Mathematically valid certificate differs from trusted for use

The CA's signature on a certificate can still verify mathematically after the certificate is revoked. **Revocation does not alter the signed certificate bytes**; it supplies additional information so relying parties decide **to stop accepting the certificate**.

~~~text
Signature chain mathematically valid?   May be YES
Certificate within notBefore/notAfter?  May be YES
Certificate listed as revoked?          May be YES

=> Trusted for a new TLS connection?    NO under revocation-checking policy
~~~

That is why **calling `certificate.verify(issuerPublicKey)` alone** is not complete PKIX validation, much less a full revocation management system.

## 3. Five situations very easy to confuse

| Situation | What happens | Impact on certificate | What must be done |
|---|---|---|---|
| **Certificate expiration** | Past **notAfter** | Certificate no longer time-valid for new use | Renew/reissue per policy; verify historical signatures separately |
| **Certificate revocation** | CA publishes status withdrawing trust before expiry | Relying parties check CRL/OCSP/trust policy to reject | Revoke exact issuer/serial, monitor propagation |
| **Private key compromise** | Private key potentially fell into unauthorized hands | Bound certificate loses trust basis even before expiry | Incident response, new keypair, revoke cert, check trust |
| **Certificate reissue/renewal** | CA issues a new certificate | Old certificate can remain valid unless revoked/expired | Transition consumers, assess revoking old, check key reuse |
| **Key rotation** | Generates/introduces new material | Usually needs new CSR/certificate if public key changes | Replace keypair/permissions, update services/trust/metadata |

Additionally, **KMS DisableKey/DestroyKey** controls key objects or crypto API usage inside KMS—it **does not automatically revoke X.509 certificates** checked by relying parties. Conversely, revoking a certificate **does not destroy exported raw private keys** or prevent KMS Sign on a non-exportable key object if IAM still permits it.

### 3.1. When is a new keypair needed?

When a **private key is exposed or credibly suspected exposed**, prioritize **generating an independent new keypair**, never just requesting a new certificate for the **same public/private key**.

~~~text
Wrong when private key leaked:
    Reissue new certificate using the same old public key
    Service keeps using old private key

Right per incident policy:
    Generate fresh keypair inside approved boundary
    Create CSR with new private key
    CA validates subject/SAN and issues new certificate
    Deploy/activate new keypair and certificate
    Revoke/distrust old certificate + block old IAM/credentials
~~~

Reissuance with the **same keypair** may appear in some routine renewals, yet **does not remediate key compromise**.

### 3.2. Revoked certificate differs from expired certificate

- **Expired:** Certificate passed the validity date inside the certificate itself. Validators can reject via **time validation** without needing CRL/OCSP.
- **Revoked:** The CA or trust authority determined the certificate must stop being accepted **before `notAfter`**. Relying parties must obtain revocation info per policy.
- **Suspended/Hold:** Some PKIs have a temporary hold state/corresponding CRL reason; not all profiles or validators handle “un-holding” identically.
- **Locally distrusted:** An enterprise can remove an issuer/public key/certificate from trust stores or denylists **independently** of whether the CA has published CRL/OCSP yet.

**Having a new certificate does not prove the old certificate was revoked.** During an intentional overlap, both may still be accepted. On suspected compromise, avoid routine-style overlaps.

## 4. Impact scope depends on which key is compromised

### 4.1. Leaf TLS server certificate

If the private key of **api.example.internal** leaks:

- An attacker can use the private key to **prove keypair possession** in a spoofed connection if they control routing/DNS/connection endpoints and clients still trust the certificate.
- Unexpired certificates can continue being accepted by clients **that fail to check or learn revocation**.
- Under cipher suites and protocols with proper **forward secrecy** (e.g., TLS 1.3), stealing the server's private signing key later **does not automatically decrypt previously captured TLS sessions**. Yet the exposed key still creates **present/future impersonation risk**.
- If the system used legacy versions/cipher suites with **static RSA key exchange**, historical traffic decryption risk differs; inspect actual TLS configuration.
- Resumed sessions may continue per TLS/client design and policy without full certificate re-validation on every request.

Typical actions: isolate affected endpoints and credentials, **new keypair + certificate**, revoke old certificate, invalidate/rotate session tickets as needed, update certificate pinning/trust, monitor CT/logs, and test client behavior.

### 4.2. Leaf mTLS client certificate

If the private key of **billing-service** used for mTLS leaks:

- An attacker can **impersonate the client workload** against endpoints trusting that issuer/SAN while the certificate remains accepted.
- If mTLS identity maps to **KMS Sign/Decrypt grants**, impact can cross from network into key usage.
- **Revoking the certificate** makes revocation-enforcing endpoints reject new connections; it does not automatically erase **tokens, sessions, cached DEKs**, or IAM grants issued under that identity.
- A sidecar/proxy may authenticate mTLS at the network layer while the application must still check **caller identity → tenant/record/operation authorization**.

Actions: revoke cert, issue fresh keypair/cert to legitimate workload, stop/restart compromised instances, revoke/rotate affected tokens and IAM grants, inspect KMS data-plane logs and service-to-service sessions.

### 4.3. Code signing / document signing certificate

If a private key used to sign code or documents leaks:

- An attacker can sign **new artifacts** appearing to come from the publisher.
- Historical signatures can still **verify mathematically**, yet trust depends on **signing time evidence, certificate status at the relevant time, trusted timestamps, revocation info, and validation policy**.
- Never automatically mark **all previously signed artifacts forged**; nor blindly trust all signatures on unexpired certificates when the key leaked.
- Publish the new key to verifiers and release pipelines; halt new Sign under the old key, revoke the certificate, and address suspected forged artifacts/tokens.

With **long-term validation (LTV)**, retain certificate chains, CRL/OCSP evidence, timestamps, and validation policies from signing time. **Never trust a signature creation time merely because it sits in a self-declared timestamp field.**

### 4.4. Intermediate CA compromise

If an **Intermediate CA** private key is compromised, an attacker may be able to **issue fraudulent certificates** within chain/constraints accepted by relying parties. Impact is no longer confined to a single leaf certificate.

The runbook is far more severe:

1. Halt new CA issuance/signing and isolate HSM/KMS operator credentials.
2. Analyze **issuer hierarchy, path constraints, cross-signing, and all leaf certificates** issued by that Intermediate.
3. Publish **revocation of the Intermediate** via the parent issuer and coordinate with trust store owners.
4. Create a new Intermediate keypair/certificate if recovery policy permits; reissue needed leaf certificates.
5. Update chain distribution, appliances/firewalls/gateways, CRL/OCSP responders, and client trust stores.
6. Reconcile **Certificate Transparency** where applicable for public Web PKI, issuer logs, and mis-issuance detection.
7. Consider emergency distrust/denylists for clients not processing revocation as expected.

**Do not claim every leaf certificate under a compromised Intermediate was definitely forged**; yet the organization may need **broad reissuance/distrust** because it can no longer be sure the issuer key was used exclusively by the legitimate CA.

### 4.5. Root CA compromise

A Root CA public certificate is usually a **trust anchor** installed via OS/browser/application trust stores. When a **Root CA private key** leaks, impact can be massive: certificate chains beneath that root may be forged depending on constraints and which relying parties trust the root.

**There is no universal “Root CA CRL” sufficient to fix trust anchor compromise.** Trust anchors are typically provisioned and managed **out-of-band**. Required actions:

- Isolate root keys/HSM/recovery/quorum.
- Coordinate **emergency distrust/removal** from relying-party trust stores.
- Build a new root hierarchy, distribute trusted trust anchors, cross-sign/transition where policy allows, and assess risk.
- Replace affected Intermediate and leaf certificates; verify clients update.
- Test offline, IoT, mobile devices, custom Java truststores, and pinned roots.

Rotating a Root CA is **a trust migration**, not just a `RotateKey` call in KMS.

## 5. Certificate chains and how revocation affects paths

~~~mermaid
flowchart LR
    R["Root trust anchor"] --> I1["Intermediate CA v1"]
    R --> I2["Intermediate CA v2"]
    I1 --> L1["Old Leaf A"]
    I1 --> L2["Old Leaf B"]
    I2 --> L3["New Leaf C"]
    X["Intermediate CA v1 revoked/distrusted"] -.-> I1
    I1 -.-> Y["Relying parties must find/validate a new path or reject"]
~~~

In principle, a relying party must **validate the full path**, CA constraints, and revocation per policy. However:

- **Not every trust engine/application checks revocation identically**.
- A certificate may have **multiple possible chains** via cross-signing; inspect issuer, trust anchor, constraints, and policy on the selected path.
- If an Intermediate is revoked, leaf certificates under that chain may fail validation **along the affected path**. Another valid chain may exist depending on infrastructure; never assume automatically.
- Applications **pinning** a specific public key/CA may need pin updates even when Web PKI has a new chain.
- Legacy/offline devices may fail to download updated CRLs or trust stores, so **CA revocation does not mean all clients immediately stop trusting**.

**Certificate revocation is not a substitute for DNS/route isolation, IAM revocation, credential rotation, session termination, or business-level authorization.**

## 6. CRL: Certificate Revocation List

### 6.1. How does a CRL work?

A **Certificate Revocation List (CRL)** is a list signed by an **issuer/CRL issuer** publishing revoked certificates within that CRL's scope. Typical fields:

| Component | Meaning |
|---|---|
| **Issuer** | CRL issuing entity; verify CRL signing authorization and chain |
| **thisUpdate** | Publication/update timestamp of CRL info |
| **nextUpdate** | Expected next update time, used to evaluate freshness |
| **Revoked certificate entry** | Serial and revocation time for each revoked certificate |
| **Reason code** | Reason such as `keyCompromise`, `cACompromise`, `superseded`, `cessationOfOperation`... if present |
| **CRL Number / Delta CRL Indicator** | Supports versioning and delta processing when used by profile |
| **Signature** | Authenticates CRL integrity, yet requires verifying issuer and path |

~~~mermaid
sequenceDiagram
    participant CA as Issuer CA / CRL issuer
    participant P as Publication endpoint
    participant V as Relying party
    CA->>CA: Record revocation of certificate serial X
    CA->>P: Publish new signed CRL
    V->>P: Fetch CRL per policy/CDP/cache
    P-->>V: Signed CRL, thisUpdate, nextUpdate
    V->>V: Verify CRL signature, scope, freshness
    V->>V: Look up issuer+serial X
    V-->>V: REVOKED -> reject per policy
~~~

**Serial numbers are not globally unique**; they must be interpreted within the **issuer** context. Never write logic “serial X appears in some CRL => every certificate with serial X is revoked.”

### 6.2. CRLs can lag behind the revocation decision

Illustrative timeline:

~~~text
10:00  Security confirms private key likely exposed
10:02  CA records revocation
10:05  New CRL signed and published
10:08  Some proxy/CDN caches begin fetching new CRL
11:00  An offline/caching client finally refreshes old copy
~~~

Timestamps are illustrative only. **Revocation recorded in the CA database does not ensure all relying parties know immediately.** Latency depends on **CRL publication cadence, caching, `nextUpdate`, endpoint availability, client fetch policy, and trust stores**.

**A signed CRL does not mean the CRL is fresh.** Validators must verify **issuer/scope, signature, timestamps, and delta/indirect CRL semantics when used**.

### 6.3. Delta CRLs, partitioned CRLs, and indirect CRLs

Large PKIs may use:

- **Full CRL:** snapshot of entries within a CRL's scope.
- **Delta CRL:** incremental changes over a base CRL under appropriate conditions/profiles.
- **Partitioned CRLs / distribution points:** splits certificate/issuer scope to reduce size.
- **Indirect CRL:** CRL issuer differs from the certificate issuer; path/authorization must be properly authenticated.

**Never manually merge CRL bytes as arbitrary serial lists.** CRL processing is more complex than downloading a file and searching strings. In production, use a **maintained PKIX validator/library** with standard policy configuration.

### 6.4. Certificate revocation reasons

Common X.509 CRL reason codes:

| Reason | General meaning | Notes |
|---|---|---|
| **keyCompromise** | Grounds that subject's private key leaked/lost trust | Requires new keypair, never reuse material |
| **cACompromise** | CA key compromised | Broader issuance/trust chain impact |
| **affiliationChanged** | Organization or identity affiliation changed | Does not imply private key leaked |
| **superseded** | Certificate replaced by another | New certificate does not auto-revoke the old one |
| **cessationOfOperation** | Entity/function ceased operating | Clean up associated identities and endpoints |
| **certificateHold** | Temporary hold where profile permits | Un-holding support is not universal |
| **privilegeWithdrawn** | Associated authorization withdrawn | Relying parties must still enforce |
| **removeFromCRL** | Used in delta CRLs to remove certain entries | Never treat as a generic “unrevoke” operation |

On **compromise**, record **incident time, suspected time material lost trust (if determinable), reason, and evidence**. Some PKIs populate **invalidityDate** to indicate when the key/certificate is believed no longer trustworthy, which may differ from **revocationDate**; evaluation depends on PKIX policy and signature type.

### 6.5. What CRLs cannot do

A CRL does not:

- Erase externally copied private keys.
- Guarantee every relying party fetched the latest CRL.
- Automatically close existing TLS sessions.
- Stop a KMS Sign API from running if IAM still permits it.
- Determine business validity of signed JWTs/invoices.
- Replace updating trust anchors during a Root CA compromise.

## 7. OCSP: Per-certificate status checking

### 7.1. OCSP request/response

**Online Certificate Status Protocol (OCSP)** lets relying parties query a responder for the status of a specific certificate, typically identified via **issuer and serial information**.

~~~mermaid
sequenceDiagram
    participant C as TLS Client / Validator
    participant O as Authorized OCSP Responder
    participant CA as Issuer status database
    C->>O: OCSP request issuer+serial
    O->>CA: Lookup revocation data
    CA-->>O: Current status source
    O-->>C: Signed OCSP response + validity times
    C->>C: Verify signer authority, signature, freshness, status
    C->>C: Good / Revoked / Unknown -> policy decision
~~~

An OCSP response must be verified for **responder authorization**, signature, queried certificate, issuer, freshness, and policy. Never trust an arbitrary server returning plain text **good**.

### 7.2. What do Good, Revoked, and Unknown mean?

| OCSP status | Interpretation | What must not be inferred |
| --- | --- | --- |
| **good** | Responder does not report the certificate revoked within that status scope | Does not prove private key never leaked; does not replace identity/path validation |
| **revoked** | Responder reports the certificate revoked | Do not retry handshake hoping it “passes” |
| **unknown** | Responder cannot determine the certificate's status | Never treat as good by default |

Beyond certificate statuses, **OCSP transaction failures** exist: invalid response, untrusted signer, expired, timeout, DNS/outage, or stale cache. **“Unknown” and “OCSP responder unreachable” are distinct conditions**, even though policy may reject both.

### 7.3. Freshness and response caching

Key timestamps:

- **producedAt:** when the response was generated.
- **thisUpdate:** when status was known true per responder.
- **nextUpdate:** when an update is expected; may be absent in some profiles.
- **revocationTime:** when certificate was reported revoked; may include reason.

Validators need **reasonable freshness bounds**, clock skew policies, and issuer bindings. Never treat a **good** response produced days ago as adequate for a new high-risk connection merely because the OCSP signature still validates.

### 7.4. OCSP stapling

In **OCSP stapling**, the TLS server can attach a **pre-signed OCSP response** during the handshake when supported by client/protocol.

~~~text
Without stapling:
  Client -> TLS Server: Handshake
  Client -> OCSP responder: query certificate serial X

With stapling:
  TLS Server periodically fetches OCSP response
  TLS Server -> Client: Certificate + stapled OCSP response
  Client verifies response signature, status, freshness, policy
~~~

Benefits can include reduced online dependence on responders, lower latency, and better client privacy. Yet **a server can send a stale cached response**, so clients must still check **freshness**; **stapling never turns a revoked certificate into a valid one**.

**TLS 1.2/TLS 1.3 and different stacks vary in stapling transport/support.** Never assume “server enabled OCSP stapling” guarantees **every client checks status**. Some profiles include **TLS Feature/Must-Staple** requiring stapling where supported, yet actual client, CA, and TLS implementation behavior must be tested rather than universally assumed.

### 7.5. OCSP, privacy, and availability

Online OCSP can reveal to the responder **which certificates a client is checking**. OCSP stapling mitigates that. Conversely, full dependence on live OCSP means a responder outage causes **TLS connection failures** under fail-closed policies. This trade-off must be **engineered and rehearsed**, never resolved by skipping all revocation checks.

## 8. Fail-open, fail-closed, and soft-fail

### 8.1. Three ways to handle unknown status

| Policy | Behavior when trustworthy status cannot be obtained | Risk |
|---|---|---|
| **Fail-closed (hard fail)** | Rejects certificate/connection when required evidence is missing | Can harm availability during OCSP/CRL outages |
| **Fail-open (soft fail)** | Permits continuing on certain status-retrieval errors | May accept a certificate that was actually revoked |
| **Controlled fallback** | Uses CRL when OCSP fails or vice versa per validator/profile | Must ensure equivalent source, freshness, and policy semantics |

**Fail-open** must never mean “accept even when a verified response clearly says revoked.” That is a severe validation bug; soft-fail refers to **status-lookup failures**, never turning **revoked** into **good**.

### 8.2. Choosing policy by risk level

Examples:

- **mTLS between financial/key-management systems:** consider fail-closed paired with **short-lived identities, HA status endpoints, early renewal, controlled caching**, and an approved DR path.
- **Public clients accessing diverse websites:** real browser/platform behavior varies; never assume all browsers hard-fail OCSP in every scenario.
- **Offline verifiers checking historical artifacts:** need dedicated policy for preserved **revocation evidence/timestamps**; cannot always query live OCSP.
- **IoT/embedded clients:** design trust-anchor updates, CRLs, firmware, and clock/trust bootstrapping before deployment.

No single switch fits every program. What matters is **threat model, desired reaction time, valid cache lifetimes, and resilience when external dependencies fail**.

### 8.3. Freshness and propagation window

~~~text
T0: CA receives revocation request
T1: CA updates CA database
T2: OCSP responder publishes revoked status
T3: New CRL published, CDN caches update
T4: Relying party refreshes status
T5: Relying party rejects new connection
~~~

**Never equate T0, T1, T2, T3, T4, and T5.** During incident response, measure **effective distrust time** at critical relying parties rather than merely marking the ticket **revoked** when the CA API returns success.

### 8.4. Configuring revocation in Java applications

Never assume every Java certificate verification path **enables OCSP/CRL automatically**. Behavior depends on how the application configures **JSSE, PKIX, PKIX parameters, trust managers**, providers, and system/security properties. Test **real TLS handshakes** with revoked certificates and unreachable OCSP rather than inferring from code calling `checkValidity()`.

## 9. TLS/mTLS: What changes after revoking a certificate?

### 9.1. New connections vs already-open connections

| Target | Effect when certificate is revoked | Additional steps potentially needed |
|---|---|---|
| **New full TLS handshake** | Can be rejected if validator knows revocation and policy enforces | CRL/OCSP/trust-store propagation tests |
| **Already-open TLS connection** | Not closed automatically just because CA published CRL | Terminate/drain sessions/connection pools per incident |
| **TLS resumed session** | May skip full certificate validation compared to full handshake | Session ticket/key lifetimes, resumption invalidation, restarts |
| **Long-lived HTTP/2/gRPC channel** | An authenticated channel can outlive revocation time | Disconnect/re-authenticate per policy |
| **Proxy/mesh sidecar** | The proxy itself may govern identity/trust | Reload cert/CRL/trust configs, mTLS testing |
| **Application access token** | Previously issued tokens have separate TTLs and revocation | Revoke/rotate tokens, sessions, IAM grants |
| **KMS/HSM grant** | Not automatically revoked by X.509 revocation | Remove Sign/Decrypt/Unwrap rights, audit |

An HTTP **200 OK** from a CA or ACME issuance **does not prove** all service instances loaded the new certificate, old connections closed, or clients rejected the old certificate.

### 9.2. Forward secrecy and TLS traffic history

A common misconception is “if the TLS private key leaks, years of traffic can be decrypted.” Exact impact depends on **TLS version, key exchange, session secrets, transcripts, and what data the attacker holds**:

- With **TLS 1.3** and properly deployed ephemeral key-exchange suites, later exposure of the server's authentication private key **does not automatically decrypt previously captured traffic**.
- If **session secrets, ticket encryption keys, or host memory** were also exposed, scope changes; never rely on forward secrecy to declare host compromise harmless.
- With **legacy static RSA key exchange**, recorded traffic can face higher risk if the RSA private key leaks later.
- Regardless of forward secrecy, **impersonation on new connections** is a major risk while the attacker holds the private key and clients still trust the certificate.

During an incident, separate **key compromise**, **host compromise**, **TLS session-key compromise**, and **CA compromise**.

### 9.3. mTLS and workload identity

An mTLS certificate usually attests a **service/workload identity**. When that certificate is revoked:

1. Infrastructure must **stop accepting the old certificate** per trust/revocation policy.
2. Legitimate workloads must **re-enroll via trusted identity bootstrap** with a fresh keypair.
3. Verify **SAN/URI, `clientAuth` EKU, issuer/trust domain, and certificate validity** on the new certificate.
4. Revoke or reassess **KMS grants, access tokens, and API sessions** tied to that identity.
5. Enforce **business tenant/record authorization** post-mTLS rather than granting Decrypt merely because the connection succeeded.

If the private key sits in a non-exportable **HSM/TPM** and only the service handle was abused, investigate the **operation oracle** and attacker privileges; do not automatically conclude the raw private key was exported. Depending on the incident, cert revocation or workload credential rotation may still be necessary.

### 9.4. Certificate pinning

Clients **pinning leaf certificates**, **public keys/SPKI**, or **CAs** experience rotation differently:

| Pin type | When replacing keypair/certificate | Risk |
|---|---|---|
| **Pin leaf certificate bytes** | Reissuing even with the same key can break connections | Service breaks during renewal |
| **Pin SPKI/public key** | New keypair mismatches old pin | Cannot rotate urgently without backup pin/update channel |
| **Pin issuer/CA** | CA migration may be rejected by clients | CA compromise, hard trust-store transitions |

When compromise risk exists, **never retain an exposed keypair just to stay compatible with old pins**. Design **backup pins, secure app updates, rollouts, monitoring, and emergency recovery paths** ahead of time.

## 10. Routine certificate renewal/rotation without an incident

### 10.1. Creating a new certificate does not automatically expire the old one

During **routine renewal**, a CA issues a new certificate with a new validity window. You may:

1. **Reuse the keypair** per policy if uncompromised and rules allow; or
2. **Generate a fresh keypair** to limit lifetime of old material.

For high-assurance systems, there is usually strong reason to **rotate the keypair** alongside the certificate, though specifics depend on policy, algorithms, client compatibility, and providers.

~~~mermaid
sequenceDiagram
    participant S as Service / Certificate agent
    participant K as HSM/TPM/KMS or local key store
    participant CA as Issuing CA / Enrollment
    participant P as Load balancer / Service mesh
    participant C as Relying party
    S->>K: Generate fresh keypair when policy requires
    K-->>S: Key handle / public key
    S->>CA: CSR + authenticated workload identity
    CA->>CA: Verify SAN/EKU/ownership/policy
    CA-->>S: New leaf certificate + chain
    S->>P: Deploy key handle/private key + certificate
    P->>C: New TLS handshake using new certificate
    C->>C: Validate chain, SAN/EKU, validity, status
    S->>CA: Revoke old certificate if policy/compromise requires
~~~

**A requester-signed CSR proves only possession** of the corresponding private key; it does not prove the requester is authorized to claim SAN **billing.production**. Enrollment servers must bind subjects/SANs to **authenticated workload identities** and approvals.

### 10.2. Safe overlap for scheduled renewal

In renewal **with no suspected compromise**, an old/new overlap can be approved to:

- Roll out across multiple pods/regions and endpoints.
- Give relying parties time to update CA chains, trust stores, or pins.
- Avoid downtime while the old cert remains valid and the new cert is active.
- Test across diverse client versions.

During **key compromise**, the goal is **shortening acceptance of the old certificate**. Never use the same long overlap as routine renewal if it prolongs the impersonation window.

### 10.3. Short-lived certificates

Some service mesh/workload identity systems issue **short-lived certificates**. Benefits:

- Shrinks how long a stolen credential stays valid.
- Can reduce reliance on online revocation if designed with matching TTLs, renewal, distribution, and risk.

However:

- Short-lived certificates **do not instantly neutralize a leaked private key** during its remaining validity.
- Some PKI profiles/browsers have specific policies on revocation even for short-lived certs; never assume “short-lived” exempts checks universally.
- **Issuer/CA compromise** remains severe; attackers can mint new certs until the issuer is isolated.
- **Clock skew, renewal outages, offline devices, and session resumption** must be accounted for.

### 10.4. Certificate lifecycles and key lifecycles differ

~~~text
X.509 Certificate:
    issued -> valid -> renewed/revoked/expired

Private key:
    generated -> stored -> used -> rotated/revoked in KMS -> destroyed

Workload identity / authorization:
    enrolled -> role/grants -> token/cert sessions -> deprovisioned
~~~

These three tracks **interact yet do not synchronize automatically**. For example, a certificate may be revoked while its KMS key object stays enabled; or a KMS key may be disabled while its mTLS certificate remains trusted by clients.

## 11. Runbook for responding to a leaked leaf certificate private key

### 11.1. Key decision milestones to distinguish

| Milestone | Definition | What to record |
|---|---|---|
| **T_detected** | Indicator or evidence of compromise found | Alert, source, logs, and owner |
| **T_suspected_exposure** | Timeframe when key may have stopped being trustworthy | Evidence, confidence level |
| **T_contained** | Credentials/service/network isolated | Host/role/tokens/actions |
| **T_revocation_requested** | Revocation command sent to CA | Ticket, issuer, serial, reason |
| **T_status_published** | CA/OCSP/CRL published info | Responder/CRL, timestamps |
| **T_clients_reject_old** | Critical relying parties actually reject old cert | Per-client test evidence |
| **T_new_credential_active** | Service uses new keypair/certificate | Deployment/pod/version evidence |
| **T_old_key_disabled** | Old provider key/grants disabled | KMS/HSM audit |

Never equate **T_revocation_requested = T_clients_reject_old**. Only testing and monitoring confirm status propagated to the clients needing protection.

### 11.2. Eight-step runbook

**Step 1 — Identify asset and scope.** Record **certificate issuer + serial**, SANs, EKUs, key type/fingerprint, where the private key lives, key custodian (HSM/local), endpoints, consumers, owner, trust anchors, and systems using the certificate.

**Step 2 — Contain and preserve evidence.** Isolate host/pod or restrict network paths as appropriate; revoke human/workload sessions, backup credentials, and CI access as needed. Collect logs over secure channels; **never copy the private key into tickets or chat**.

**Step 3 — Generate an independent new keypair.** Create material with an approved CSPRNG or provider/HSM; never reissue a certificate on the old public key when the private key may be exposed.

**Step 4 — Re-enroll certificate.** Verify workload identity, SAN/EKU, key usage, and issuer hierarchy. Issue the new certificate; verify chain, expiry, revocation distribution endpoints, and auditing.

**Step 5 — Revoke old certificate.** Request exact issuer/serial with reason **keyCompromise** if appropriate, archive revocation evidence; update CRL/OCSP and prepare **emergency distrust** for clients lacking timely status propagation.

**Step 6 — Cut other abuse paths.** Disable/restrict old key handles or KMS Sign permissions, rotate API tokens, session tickets, and mTLS trust/grants where related. **X.509 revocation does not automatically handle these.**

**Step 7 — Positive and negative testing.** New certificate must connect cleanly to legitimate clients; old certificate must be rejected by critical clients; expired/revoked/unknown/stale status behaviors must align with policy.

**Step 8 — Reconcile and post-incident review.** Reconcile OCSP/CRL freshness, application trust stores, API logs, long-lived connections, rollback plans, backups holding old keys, and other issuance risks.

### 11.3. Parallel execution

In severe incidents, **you do not necessarily wait sequentially for CA revocation before generating keys**, or wait for new rollout before blocking the exposed key. Tracks can run in parallel depending on urgency:

~~~mermaid
flowchart TD
    A["Suspected key compromise"] --> B["Isolate affected workload/credentials"]
    A --> C["CA revoke old issuer+serial"]
    A --> D["Generate new keypair + issue certificate"]
    B --> E["Audit sessions, KMS operations, tokens"]
    C --> F["Verify CRL/OCSP and relying-party distrust"]
    D --> G["Deploy and verify new cert/identity"]
    E --> H["Assess data/signature exposure"]
    F --> I["Revoke/distrust old credential effectively"]
    G --> I
    H --> J["Recovery + monitoring + independent review"]
    I --> J
~~~

For critical APIs, **shutting down the endpoint** causes downtime; **leaving the endpoint serving with a leaked private key** prolongs risk. The incident commander chooses based on severity, routing isolation capability, and approved contingencies.

### 11.4. RACI and separation of duties

| Role | Responsibilities | Permissions not granted by default |
|---|---|---|
| **Service owner** | Identifies endpoints, downtime, client compatibility, and rollout | Issue CA certificates arbitrarily |
| **Security/Incident commander** | Sets severity, containment, revocation deadlines | Suppress audits or export root keys |
| **PKI/CA operator** | Revokes exact issuer/serial, verifies CRL/OCSP, issues per policy | Decrypt customer data |
| **KMS/HSM operator** | Disables grants, rotates/restores keys per approval | Issue CA certificates bypassing policy |
| **Identity/IAM operator** | Revokes workload tokens/sessions, rotates service identities | Unrestricted Sign/Decrypt usage |
| **Platform/SRE** | Rolls out certs, reloads proxies, terminates sessions, validates clients | Read raw private CA keys |
| **Independent auditor** | Reconciles evidence, status propagation, impact, and approvals | Modify PKI logs or Sign with private keys |

**A CA operator able to issue certs and a Security admin able to grant IAM** are highly sensitive control planes. Protect, audit, and gate approvals separately; never use permanent shared admin tokens.

## 12. Key material: KMS/HSM and certificate revocation do not replace each other

### 12.1. Where are certificate private keys generated and stored?

| Location | Benefits | Risks to manage |
|---|---|---|
| **Non-exportable HSM/TPM** | Reduces likelihood of raw private key entering application | Signing/decrypt oracle if permissions abused; hardware/provider limits |
| **KMS asymmetric key handle** | IAM, auditing, managed key lifecycle | Not all KMSs support TLS handshakes/CSR/certificate enrollment |
| **Java KeyStore/PKCS#12 file** | Broad legacy app support | File/password backups, build artifacts, disk/process compromise |
| **Filesystem PEM** | Simple for apps/proxies | Secret leaks, permissions, logs, image/CI copies |
| **Workload sidecar/agent** | Runtime issuance/renewal, less app touch | Sidecar trust, process access, stale sockets, agent compromise |

**A non-exportable private key does not mean it cannot be abused.** If an attacker holds permission to invoke **Sign** on the key handle, they can generate signatures/TLS proofs within protocol rules. Enforce **operation scopes, workload identities, rate limits, business checks, and auditing**.

### 12.2. Three distinct actions

~~~text
Revoke certificate:
    Relying parties are instructed to stop trusting that issuer+serial.

Disable/rotate private key:
    KMS/HSM/application stops using the old material.

Revoke session/credential:
    Users/apps stop using access tokens/sessions
    created while the old credential was accepted.
~~~

Doing just one of the three **is not always enough**. Tailor by key role:

- TLS/mTLS: certificate, private key, sessions/identities, and authorization.
- Code/document signing: certificate trust, signing key, release pipeline, artifact provenance.
- CA compromise: issuer hierarchy, trust stores, issuance logs, and issued certificates.
- Envelope encryption: KEK/DEK compromise and encrypted data dependencies **are not fixed by revoking a TLS certificate**.

### 12.3. BYOK/PKCS#11/JCA and replacing keys without losing data

If a certificate's key also **decrypts historical data**, destroying the key can impact data accessibility. Check **key usage**:

- **TLS Ed25519/ECDSA signing private key:** usually not needed to **verify old TLS signatures** post-handshake, though session/resumption/trust evidence requires governance.
- **S/MIME/email encryption private key:** may be needed to decrypt old messages; evaluate **recovery/retention** before destroying while addressing compromise.
- **Document signing private key:** not needed to verify old signatures; public certificate/trust evidence may need retention.
- **CA private key:** governs issuance/CRL signing/OCSP delegation/backups; unscheduled destruction can cripple PKI operations.

**Never apply a generic “destroy all private keys right after revoke” runbook to every purpose.** Key destruction must factor in confidentiality, integrity, recoverability, and retention.

## 13. Distributing trust status to relying parties

### 13.1. The CA saying “revoked” is not enough

Relying parties can include:

- Browsers, operating systems, and mobile clients.
- Java **`cacerts` truststore** or custom application truststores.
- API gateways, reverse proxies, load balancers, and service mesh sidecars.
- HSM/KMS clients, PKCS#11 consumers, and hardware security appliances.
- Microservices using mTLS/SPKI pinning.
- IoT/offline clients, firmware updaters, and certificate pinning inside mobile apps.
- Signature validators, document archives, and JWT verifiers.

**Each group has different trust policies, caches, and update channels.** Inventory and test representative clients to prove the old certificate is rejected.

### 13.2. Trust-store migration when a CA is exposed

~~~text
CA-v1 compromised / distrusted
    |
    +-- Suspend issuance under CA-v1
    +-- Identify every issued intermediate/leaf and active client
    +-- Publish revocation/distrust data
    +-- Generate CA-v2 keys in approved HSM/quorum
    +-- Distribute trusted CA-v2 anchor/path
    +-- Re-enroll leaf certificates under approved issuer
    +-- Test clients with old-v1 and new-v2 paths
    +-- Remove CA-v1 trust when policy and migration permit
~~~

If a **Root CA** leaks, relying parties normally must **update trust anchors** via a separate administrative channel. An old self-signed root certificate has no higher issuer in standard PKIX paths to simply publish a CRL and expect all devices to stop trusting it.

### 13.3. Trust-anchor distribution channels are security assets too

If an attacker controls the **software update channel** distributing trust stores, they can inject a fake root or block distrust updates. Therefore:

- Trust-store updates require **authenticated/signed distribution**.
- Separate CA management, update signing, and client deployment permissions.
- Check integrity/versions and protect trust packages against downgrade.
- Maintain **offline/embedded device recovery** and rollout/rollback safety.
- Audit clients unable to update, with compensating controls.

### 13.4. Certificate Transparency (CT) and revocation

**Certificate Transparency** helps detect unauthorized public Web PKI certificate issuance and monitor issuance. Yet **CT logs are not CRL/OCSP**, and a certificate's presence in CT **does not prove it is currently trusted or unrevoked**. For **private PKIs**, use internal issuance transparency/auditing; never assume public CT covers internal mTLS certs.

### 13.5. Certificate pinning and emergency migration

For clients pinning an old SPKI, a new certificate signed properly by a CA can still be rejected. Therefore:

1. Design **backup pins/approved public keys** before an incident where appropriate.
2. Maintain an independent **secure app/firmware update** channel.
3. Test **old leaf rejected**, **new leaf accepted**, and verify pin updates.
4. Never “solve” this by disabling hostname verification or trusting every certificate.

**An emergency is never an excuse to install an always-true TrustManager.** That turns a private-key incident into a long-term MITM vulnerability.

## 14. Historical signatures: does a revoked certificate invalidate all old signatures?

This matters most when certificates back **document, firmware, or code signing**, rather than only ephemeral TLS handshakes.

### 14.1. Two separate questions

A verifier must separate:

1. **Cryptographic signature verification:** Does the signature match the message and the **public key** inside the certificate?
2. **Trust validation at the relevant time:** At the relevant time, were the certificate/key/issuer trusted, was the key uncompromised beforehand, and which timestamp/revocation evidence is trustworthy?

~~~text
Signer signs Document A at T1.
Certificate revoked at T3 due to key compromise.

At T4:
    Signature.verify(documentA, publicKey) -> true

Yet:
    "Should Document A be accepted?"
    -> depends on T1 evidence, compromise interval,
       revocation reason, trusted timestamp, and validation policy.
~~~

**A self-declared timestamp in a document or signed payload is insufficient to prove a signature predates compromise.** Long-term signature solutions may need a **trusted timestamp authority**, signed validation evidence, and evaluation-time policies.

### 14.2. Revocation time vs invalidity date

The CA records **revocationDate** as when revocation was processed/published. Some profiles/evidence carry **invalidityDate** indicating when the private key is believed to have actually lost trustworthiness. The two timestamps need not match.

If an incident was detected on **Day 10** yet logs show the key could have been stolen on **Day 3**, you cannot assume every signature dated Day 8 is trustworthy merely because **revocationDate = Day 10**.

### 14.3. Long-Term Validation (LTV)

A long-term archive record may require:

| Data/evidence | Role |
|---|---|
| **Signed artifact and digest** | Signed content and data to verify |
| **Signer certificate + chain** | Builds path to trust anchor trusted at relevant time |
| **Authenticated OCSP/CRL evidence** | Checks certificate status, freshness, and applicable time |
| **Trusted timestamp** | Third-party proof that signature existed at a milestone |
| **Algorithm policy / archival renewal** | Handles algorithms weakening over time |
| **Revocation reason/incident evidence** | Distinguishes expiry, superseded, compromise |
| **Validation policy version** | Explains why a signature was accepted/rejected at review time |

**A certificate currently expired does not prove a document signature created while valid is forged.** Conversely, a mathematically verifying signature can still be rejected if trust/time cannot be proven or the private key leaked prior to signing.

### 14.4. JWTs and certificate trust

JWTs/JWS may carry public keys/certificates in **JWKS**, **x5c** headers, or other trust representations. An attacker can forge JWTs with an exposed private key until verifiers reject the key and update policies.

- **JWT `kid`/`x5c` come from untrusted token headers**; never blindly treat arbitrary URLs or certificate chains as trust anchors.
- Verifiers must check **issuer, audience, algorithm allowlist, signature, expiry, token type, key trust**, and application revocation/session state.
- **Certificate revocation** affects signer trust, yet does not automatically **revoke every already-issued JWT** inside the application.
- An old certificate needed to verify unexpired tokens under routine rotation may stay in a bounded trust store; **compromise** usually requires urgent handling rather than habitual grace windows.

### 14.5. Code signing and firmware updates

An exposed private code-signing key lets an attacker create **malicious artifacts with cryptographically valid signatures**. Revoking the certificate alone is insufficient if offline updaters skip revocation checks.

Defense in depth:

- Issue a new keypair/code-signing certificate.
- Publish **distrust/revocation** to artifact validators and device trust stores.
- Use **signed release metadata, artifact digests, allowlisted publisher identities, and monotonic versions/counters** when anti-rollback is required.
- Audit build provenance, CI/CD access, release approvals, and logs.
- Maintain a firmware recovery path when updating trust anchors to avoid “bricking” devices by revoking old keys before devices trust new ones.

**A digital signature proves a mathematical key–content link, not that a release was authorized by the organization.** Combine release governance with certificate trust.

## 15. Java 17: Simulating certificate decisions across validity, purpose, and revocation

The example below is a **self-contained JDK 17 policy exercise**; it does not load real certificates. It models the inputs a validator evaluates:

- Exact **issuer+serial binding** for evidence.
- Path and certificate signatures validated by a **real PKIX engine** (simulated here via an illustrative boolean flag).
- Exact **SAN/expected service identity**, purpose **TLS_SERVER / MTLS_CLIENT / CODE_SIGNING**.
- Valid **notBefore/notAfter** and peer **proof of possession**.
- Revocation status **GOOD, REVOKED, UNKNOWN**, and **UNAVAILABLE**.
- OCSP-like evidence carrying valid **responder authorization/signature, `thisUpdate`, and `nextUpdate`**.
- **Fail-closed** when status cannot be determined; simulated soft-fail applies only to **network unavailable**, never explicit REVOKED.

**Limitations:** Flags **`chainValidated`, `peerProvedKeyPossession`, `responderSignatureValidated`** are set in code for policy practice. They **are not real signature/PKIX verification** and must never be accepted from request bodies as security proof. Real certificate status must be gathered via trusted CA/CRL/OCSP and proper validation libraries.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class CertificateRevocationImpactDemo {

    enum Usage {
        TLS_SERVER, MTLS_CLIENT, CODE_SIGNING
    }

    enum Status {
        GOOD, REVOKED, UNKNOWN
    }

    record CertificateMetadata(
            String issuerId,
            String serialNumber,
            String subjectIdentity,
            Usage usage,
            Instant notBefore,
            Instant notAfter,
            boolean chainValidated,
            boolean peerProvedKeyPossession) {

        CertificateMetadata {
            Objects.requireNonNull(issuerId);
            Objects.requireNonNull(serialNumber);
            Objects.requireNonNull(subjectIdentity);
            Objects.requireNonNull(usage);
            Objects.requireNonNull(notBefore);
            Objects.requireNonNull(notAfter);
            if (issuerId.isBlank()
                    || serialNumber.isBlank()
                    || subjectIdentity.isBlank()
                    || !notAfter.isAfter(notBefore)) {
                throw new IllegalArgumentException(
                        "Invalid certificate metadata");
            }
        }
    }

    // Simulates evidence fetched from OCSP/CA.
    // Never use this boolean in place of real OCSP signature verification!
    record StatusEvidence(
            String issuerId,
            String serialNumber,
            Status status,
            Instant thisUpdate,
            Instant nextUpdate,
            boolean responderSignatureValidated) {

        StatusEvidence {
            Objects.requireNonNull(issuerId);
            Objects.requireNonNull(serialNumber);
            Objects.requireNonNull(status);
            Objects.requireNonNull(thisUpdate);
            Objects.requireNonNull(nextUpdate);
        }
    }

    record Policy(
            Usage requiredUsage,
            String expectedIdentity,
            Duration maximumEvidenceAge,
            Duration clockSkew,
            boolean failClosedOnUnavailable) {
        Policy {
            Objects.requireNonNull(requiredUsage);
            Objects.requireNonNull(expectedIdentity);
            Objects.requireNonNull(maximumEvidenceAge);
            Objects.requireNonNull(clockSkew);
            if (maximumEvidenceAge.isNegative()
                    || maximumEvidenceAge.isZero()
                    || clockSkew.isNegative()) {
                throw new IllegalArgumentException("Invalid policy");
            }
        }
    }

    record Decision(boolean accepted, String reason) {}

    static Decision validate(
            CertificateMetadata certificate,
            StatusEvidence evidence,
            Policy policy,
            Instant now) {

        Objects.requireNonNull(certificate);
        Objects.requireNonNull(policy);
        Objects.requireNonNull(now);

        if (!certificate.chainValidated()) {
            return new Decision(false, "PATH_OR_SIGNATURE_INVALID");
        }
        if (certificate.usage() != policy.requiredUsage()
                || !certificate.subjectIdentity().equals(
                        policy.expectedIdentity())) {
            return new Decision(false, "IDENTITY_OR_USAGE_MISMATCH");
        }
        if (now.isBefore(certificate.notBefore())
                || !now.isBefore(certificate.notAfter())) {
            return new Decision(false, "CERTIFICATE_NOT_TIME_VALID");
        }
        if (!certificate.peerProvedKeyPossession()) {
            return new Decision(false, "NO_PRIVATE_KEY_PROOF");
        }

        if (evidence == null) {
            return policy.failClosedOnUnavailable()
                    ? new Decision(false, "STATUS_UNAVAILABLE_FAIL_CLOSED")
                    : new Decision(true, "STATUS_UNAVAILABLE_SOFT_FAIL");
        }

        if (!certificate.issuerId().equals(evidence.issuerId())
                || !certificate.serialNumber().equals(
                        evidence.serialNumber())) {
            return new Decision(false, "WRONG_REVOCATION_EVIDENCE");
        }
        if (!evidence.responderSignatureValidated()) {
            return new Decision(false, "UNTRUSTED_STATUS_RESPONSE");
        }

        // Reject future thisUpdate beyond clock skew.
        if (evidence.thisUpdate().isAfter(
                now.plus(policy.clockSkew()))) {
            return new Decision(false, "FUTURE_STATUS_RESPONSE");
        }
        if (!evidence.nextUpdate().isAfter(evidence.thisUpdate())
                || !now.isBefore(
                        evidence.nextUpdate().plus(policy.clockSkew()))
                || evidence.thisUpdate().isBefore(
                        now.minus(policy.maximumEvidenceAge()))) {
            return new Decision(false, "STATUS_EVIDENCE_STALE");
        }

        return switch (evidence.status()) {
            case GOOD -> new Decision(true, "GOOD_STATUS_UNDER_POLICY");
            case REVOKED -> new Decision(false, "CERTIFICATE_REVOKED");
            case UNKNOWN -> new Decision(false, "CERTIFICATE_STATUS_UNKNOWN");
        };
    }

    private static StatusEvidence status(
            CertificateMetadata certificate, Status state,
            Instant now) {
        return new StatusEvidence(
                certificate.issuerId(),
                certificate.serialNumber(),
                state,
                now.minus(Duration.ofMinutes(5)),
                now.plus(Duration.ofHours(1)),
                true);
    }

    private static void show(
            String description,
            CertificateMetadata cert,
            StatusEvidence evidence,
            Policy policy,
            Instant now) {
        Decision d = validate(cert, evidence, policy, now);
        System.out.println(description + ": "
                + d.accepted() + " / " + d.reason());
    }

    public static void main(String[] args) {
        // Fixed timestamp so illustrative outputs are repeatable.
        Instant now = Instant.parse("2026-11-28T00:00:00Z");

        CertificateMetadata serviceCertificate =
                new CertificateMetadata(
                        "internal-intermediate-ca-v2",
                        "serial-0042",
                        "billing.service.internal",
                        Usage.TLS_SERVER,
                        now.minus(Duration.ofDays(3)),
                        now.plus(Duration.ofDays(4)),
                        true,
                        true);

        Policy highRiskTLS = new Policy(
                Usage.TLS_SERVER,
                "billing.service.internal",
                Duration.ofHours(12),
                Duration.ofMinutes(2),
                true);

        show("Fresh good", serviceCertificate,
                status(serviceCertificate, Status.GOOD, now),
                highRiskTLS, now);
        show("Explicit revoked", serviceCertificate,
                status(serviceCertificate, Status.REVOKED, now),
                highRiskTLS, now);
        show("Unknown status", serviceCertificate,
                status(serviceCertificate, Status.UNKNOWN, now),
                highRiskTLS, now);
        show("OCSP unavailable (hard fail)",
                serviceCertificate, null, highRiskTLS, now);

        Policy softFailDemo = new Policy(
                Usage.TLS_SERVER,
                "billing.service.internal",
                Duration.ofHours(12),
                Duration.ofMinutes(2),
                false);
        show("Network unavailable (soft fail demo)",
                serviceCertificate, null, softFailDemo, now);

        // Soft-fail MUST NOT accept an explicit REVOKED response.
        show("Revoked even with soft-fail policy",
                serviceCertificate,
                status(serviceCertificate, Status.REVOKED, now),
                softFailDemo, now);

        StatusEvidence oldGood = new StatusEvidence(
                serviceCertificate.issuerId(),
                serviceCertificate.serialNumber(),
                Status.GOOD,
                now.minus(Duration.ofDays(2)),
                now.minus(Duration.ofDays(1)),
                true);
        show("Stale good cannot bypass",
                serviceCertificate, oldGood, softFailDemo, now);

        StatusEvidence wrongSerial = new StatusEvidence(
                serviceCertificate.issuerId(),
                "serial-OTHER",
                Status.GOOD,
                now.minus(Duration.ofMinutes(2)),
                now.plus(Duration.ofHours(1)),
                true);
        show("Wrong issuer-serial evidence",
                serviceCertificate, wrongSerial, highRiskTLS, now);

        Policy wrongHost = new Policy(
                Usage.TLS_SERVER,
                "other.service.internal",
                Duration.ofHours(12),
                Duration.ofMinutes(2),
                true);
        show("Wrong expected identity",
                serviceCertificate,
                status(serviceCertificate, Status.GOOD, now),
                wrongHost, now);

        CertificateMetadata expired =
                new CertificateMetadata(
                        serviceCertificate.issuerId(),
                        serviceCertificate.serialNumber(),
                        serviceCertificate.subjectIdentity(),
                        serviceCertificate.usage(),
                        now.minus(Duration.ofDays(10)),
                        now.minus(Duration.ofHours(1)),
                        true,
                        true);
        show("Expired despite good OCSP",
                expired,
                status(expired, Status.GOOD, now),
                highRiskTLS, now);

        CertificateMetadata noKeyProof =
                new CertificateMetadata(
                        serviceCertificate.issuerId(),
                        serviceCertificate.serialNumber(),
                        serviceCertificate.subjectIdentity(),
                        serviceCertificate.usage(),
                        serviceCertificate.notBefore(),
                        serviceCertificate.notAfter(),
                        true,
                        false);
        show("No private-key proof",
                noKeyProof,
                status(noKeyProof, Status.GOOD, now),
                highRiskTLS, now);
    }
}
~~~

Save the code above as **CertificateRevocationImpactDemo.java** and run with JDK 17+:

~~~bash
javac CertificateRevocationImpactDemo.java
java CertificateRevocationImpactDemo
~~~

Expected logical output:

~~~text
Fresh good: true / GOOD_STATUS_UNDER_POLICY
Explicit revoked: false / CERTIFICATE_REVOKED
Unknown status: false / CERTIFICATE_STATUS_UNKNOWN
OCSP unavailable (hard fail): false / STATUS_UNAVAILABLE_FAIL_CLOSED
Network unavailable (soft fail demo): true / STATUS_UNAVAILABLE_SOFT_FAIL
Revoked even with soft-fail policy: false / CERTIFICATE_REVOKED
Stale good cannot bypass: false / STATUS_EVIDENCE_STALE
Wrong issuer-serial evidence: false / WRONG_REVOCATION_EVIDENCE
Wrong expected identity: false / IDENTITY_OR_USAGE_MISMATCH
Expired despite good OCSP: false / CERTIFICATE_NOT_TIME_VALID
No private-key proof: false / NO_PRIVATE_KEY_PROOF
~~~

### 15.1. What the example accurately models at the policy layer

| Situation | Result | Meaning |
|---|---|---|
| Cert matches identity, purpose, validity; fresh good status | ALLOW | Multiple checks must pass simultaneously |
| Responder confirms revoked | DENY | Never turn revoked into good via soft-fail |
| Status unknown | DENY | Never confuse unknown with good |
| Status unavailable, high-risk policy | DENY | Fail-closed |
| Network unavailable, deliberate soft-fail policy | ALLOW with warning | Conscious availability/identity risk trade-off |
| Status good yet evidence expired | DENY | OCSP signature alone is insufficient if freshness fails |
| Evidence for different certificate serial | DENY | Never reuse another key's CRL/OCSP info |
| Different expected host/SAN identity | DENY | Do not validate chain alone |
| Certificate expired despite good OCSP | DENY | Validity and revocation are separate checks |
| Peer lacks private-key possession proof | DENY | Public certificate alone does not authenticate peer |

### 15.2. What the example does not prove

1. **Does not parse real X.509.** Subject identity here is an exact string comparison, not RFC/profile hostname/SAN validation.
2. **Does not verify CA/OCSP signatures.** Booleans are hardcoded and untrustworthy if received from a network.
3. **Does not build certificate paths** with BasicConstraints, name constraints, policy OIDs, KeyUsage/EKU, algorithms, strengths, or trust anchors.
4. **Does not handle CRLs, delta/indirect CRLs, delegated OCSP signing, responder certificates, nonces, or OCSP `producedAt`.**
5. **Does not implement a JSSE/TLS handshake.** Does not check resumed sessions, endpoint identification, session ticket lifetimes, or SNI.
6. **Does not manage trust-store updates/CA compromise** or cross-signed chains.
7. **Does not check client app-specific authorization**, tenant/IAM grants, or workload tokens.
8. **Does not handle `certificateHold`/`removeFromCRL`, `invalidityDate`, or long-term signature validation.**
9. **Timing and freshness values are illustrative policies**, not mandatory standards across all CAs/clients.
10. **Do not enable soft-fail by default**: the demo illustrates trade-offs, not a recommendation for high-risk TLS.

**Never build production validation by passing `certificateIsValid=true` from callers into a function as in the demo.** Use a properly configured **PKIX validator/JSSE trust manager** and test against real certificates.

## 16. Practical Java 17: PKIXRevocationChecker and remaining checks

### 16.1. Why is `checkValidity()` insufficient?

An **X509Certificate** in JCA supports:

- **`checkValidity(Date)`:** checks `notBefore`/`notAfter`.
- **`getKeyUsage()`:** reads KeyUsage bit flags.
- **`getExtendedKeyUsage()`:** reads EKU OIDs.
- **`getSubjectAlternativeNames()`:** reads SAN entries.
- **`verify(PublicKey)`:** checks the certificate signature against the supplied issuer public key.

These calls **do not assemble a complete trust decision**. An attacker can hand the application a self-signed certificate paired with their own private key; **`verify`** using their supplied public key succeeds mathematically while **lacking an approved trust anchor**.

**PKIX path validation** must check the chain up to a trust anchor, constraints, and certificate status per policy. **Hostname/SAN endpoint identification** and **business IAM** remain separate steps.

### 16.2. Example integrating PKIX revocation checking

This is an **integration helper** for a system already holding an **ordered valid CertPath and securely configured TrustAnchors**, not a standalone program. It shows how to instruct the Java PKIX validator to run a revocation checker rather than checking validity alone.

~~~java
import java.security.GeneralSecurityException;
import java.security.cert.CertPath;
import java.security.cert.CertPathValidator;
import java.security.cert.PKIXCertPathValidatorResult;
import java.security.cert.PKIXParameters;
import java.security.cert.PKIXRevocationChecker;
import java.security.cert.TrustAnchor;
import java.util.Date;
import java.util.EnumSet;
import java.util.Set;

public final class PkixRevocationValidation {

    private PkixRevocationValidation() {}

    public static PKIXCertPathValidatorResult validatePath(
            CertPath path,
            Set<TrustAnchor> approvedAnchors,
            Date validationTime)
            throws GeneralSecurityException {

        // Caller must build path leaf -> intermediates,
        // never trusting trust anchors fetched from untrusted network.
        PKIXParameters parameters =
                new PKIXParameters(approvedAnchors);
        parameters.setDate(validationTime);

        // Disable default auto-checker to configure explicit checker;
        // this does NOT disable revocation.
        parameters.setRevocationEnabled(false);

        CertPathValidator validator =
                CertPathValidator.getInstance("PKIX");
        PKIXRevocationChecker revocation =
                (PKIXRevocationChecker) validator.getRevocationChecker();

        // Do NOT enable SOFT_FAIL.
        // For providers supporting PKIXRevocationChecker,
        // empty options normally use defaults:
        // prefer OCSP and potentially fall back to CRL.
        revocation.setOptions(
                EnumSet.noneOf(
                        PKIXRevocationChecker.Option.class));
        parameters.addCertPathChecker(revocation);

        return (PKIXCertPathValidatorResult)
                validator.validate(path, parameters);
    }
}
~~~

**Conditions for this integration snippet to work properly in practice**:

1. **CertPath** must be ordered properly from leaf through intermediates; the root trust anchor is normally supplied by **approvedAnchors**, not necessarily inside the path.
2. **approvedAnchors** must come from an approved trust store/config, never blindly trusted from the server's presented chain.
3. The provider must support **PKIXRevocationChecker**, status URLs/infrastructure, and/or CRL/OCSP data. Network/config behavior can vary by provider and runtime.
4. This code **does not enable hostname/SAN verification**; TLS clients need **endpoint identification** and/or an appropriate hostname verifier.
5. This code **does not check application-specific `clientAuth`/`serverAuth` EKUs or tenant authorization** beyond what the validator/profile checks.
6. **Do not enable `SOFT_FAIL`** if hard-fail on status retrieval errors is required. If an organization deliberately enables **`Option.SOFT_FAIL`**, document the threat model, monitoring, and tests.
7. This code **does not guarantee CRL/OCSP responder endpoint availability**; configure and test in reality.
8. **`validationTime`** requires a trusted time source for live checks; never let clients backdate timestamps arbitrarily.

### 16.3. Options on `PKIXRevocationChecker`

Options include:

| Option | Primary effect | Notes |
|---|---|---|
| **PREFER_CRLS** | Prefers CRL over OCSP when supported by checker | Does not guarantee CRLs are fresh/downloaded |
| **NO_FALLBACK** | Disables fallback after primary mechanism fails | Increases hard failures if primary source errs |
| **SOFT_FAIL** | Permits ignoring certain status-determination errors per checker spec | Does NOT mean accepting an explicitly REVOKED certificate |
| **ONLY_END_ENTITY** | Checks revocation only on end-entity certificates | Unsuitable when Intermediate CA compromise is in threat model |

**Never choose `ONLY_END_ENTITY` out of habit** in PKIs where Intermediate CA compromise matters. Validate CA chain certificates per policy.

### 16.4. JSSE and hostname verification

When using **SSLSocket** directly, ensure the TLS client enforces **endpoint identification** against the expected hostname. Brief illustration:

~~~java
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;

// Socket must come from an SSLSocketFactory configured with
// trusted TrustManager/KeyManager and trust store.
static void requireHttpsIdentity(SSLSocket socket) {
    SSLParameters parameters = socket.getSSLParameters();
    parameters.setEndpointIdentificationAlgorithm("HTTPS");
    socket.setSSLParameters(parameters);
    // Start handshake afterward in the proper flow.
}
~~~

**This function does not add revocation checking to the TLS stack.** Configure **trust managers/PKIX validation, hostname verification, client certificate auth, and revocation** as one cohesive system, and test real handshakes.

### 16.5. Never build an unconditional TrustManager

A dangerous anti-fix:

~~~text
CA revocation service temporarily unreachable
    -> developer replaces X509TrustManager with accept-all
    -> every certificate is accepted
~~~

At that point **issuer, hostname, and revocation checks** can all vanish. For availability, design **HA/approved CRL caching/OCSP stapling/short-lived certs/DR** and explicitly bound soft-fail scope—never disable PKIX validation wholesale.

## 17. Threat model: Certificate risks after compromise/revocation

| Mistake / threat | Consequence | Control |
|---|---|---|
| **Checking only expiry** | Accepts revoked certificates | Path + revocation + SAN/EKU validation |
| **Verifying only CA signature** | Trusts wrong issuer/identity/policy | Trusted path/anchors, constraints, and endpoint identity |
| **Reissuing on same leaked keypair** | Attacker still knows new cert's private key | Generate independent new keypair |
| **CA marks revoked yet CRL/OCSP unpublished** | Clients keep accepting old cert | Monitor publication, propagation, and negative tests |
| **Trusting expired OCSP good** | Misses revocations after cache time | `thisUpdate`/`nextUpdate`/max-age policy |
| **Treating OCSP unknown as good** | Accepts cert lacking verified status | Default deny per risk |
| **Skipping OCSP signature/issuer binding** | Attacker injects response from another cert | Verify responder authority and issuer+serial |
| **Soft-failing every error, including revoked** | Defeats revocation | Restrict soft-fail to status-lookup failures per policy |
| **Skipping Intermediate CA revocation** | Leaf chaining to compromised CA accepted | PKIX chain checks per profile |
| **Publishing only CRL on Root CA compromise** | Root stays in trust anchors | Emergency distrust/trust-store update |
| **Pinning old leaf/SPKI with no rollout path** | Cannot rotate keypair in emergencies | Backup pins/secure app updates |
| **Not closing long-lived TLS/gRPC sessions** | Old sessions persist past revocation | Session invalidation, restart/drain |
| **Not rotating workload tokens/KMS grants** | Old mTLS identity still calls crypto APIs | IAM revoke + token/session cleanup |
| **KMS key keeps Signing after X.509 revoke** | Attacker uses signing oracle | Disable/restrict key operations and audit |
| **Private key PEM in image/CI log** | Uncontrolled copies of raw material | HSM/provider handles, secure enrollment, secret hygiene |
| **Trusting caller-asserted CSR SAN** | CA issues spoofed cert for another service | Authenticated enrollment + SAN policy |
| **Browsers/clients ignore revocation** | Old cert accepted despite CA publishing revoked | Relying party tests + emergency distrust |
| **New cert uses issuer absent from old trust stores** | Post-migration outage | Trusted chain distribution and client compatibility |
| **Trusting public keys from arbitrary JWT `x5c`/`kid`** | Algorithm/key substitution | Fixed issuer/trust source, allowlist |
| **Claiming all old signatures invalid post-revoke** | Rejects valid artifacts, legal errors | LTV, trusted timestamps, incident time |
| **Trusting old signatures merely via math Verify** | Accepts forged signatures from leak window | Revocation/invalidity evidence and signing-time trust |
| **No firmware anti-rollback** | Attacker downgrades to old validly signed artifact | Signed versions/anti-rollback policy |
| **Revocation logs contain private keys/dumps** | Causes another key exposure | Metadata-only audits, protected forensics |
| **Testing issuance only, not revoked handshakes** | System silently skips revocation checks | Positive/negative integration tests |
| **Deleting CA/HSM keys without a DR plan** | Cannot issue/revoke/verify as needed | Key lifecycle, backup quorum, dependency reviews |
| **Not monitoring mTLS cert expiry/revocation** | Whole service mesh fails on mass expiry | Short-lived rotation automation/HA |

### 17.1. Why is OCSP `good` not enough?

**GOOD** means the responder **reports not revoked within that dataset**; it does not prove:

- The private key never leaked.
- SAN/hostname was properly verified.
- The certificate chain leads to an allowed trust anchor.
- The certificate carries the right EKU/key usage.
- The caller has permission for KMS Sign/Decrypt.
- The response is fresh enough for right now.

Notably, a `good` response may have been produced **before the CA learned of the compromise**, and sit in cache afterward. **Revocation latency** is part of the threat model.

### 17.2. Why is PKIX-valid insufficient for authorization?

An mTLS identity **customer-reader** can present a valid certificate issued by an internal CA. Yet that certificate **does not specify which records the reader may Decrypt**. To prevent confused deputy:

~~~text
TLS/PKIX:
    Identity = customer-reader (trusted)

Application:
    May caller read record tenant-A/invoice-123?

KMS:
    Does customer-reader hold Unwrap grant for that KEK/tenant?

Audit:
    Identity + recordRef + keyRef + action + decision
~~~

**A certificate is proof of identity within a trust domain, not unlimited access to every resource.**

### 17.3. Three timeframes of “revocation”

For a compromised certificate, measure:

1. **Administrative revocation:** CA accepted request and recorded status.
2. **Published revocation:** CRL/OCSP carries new status with valid freshness.
3. **Effective relying-party rejection:** critical clients actually reject the old cert; related sessions/tokens handled.

Only level 3 provides concrete evidence that target authentication paths are blocked at tested clients. **You cannot prove with certainty that every offline device updated unless an appropriate control/observation channel exists.**

## 18. Test matrix for certificate revocation and compromise

### 18.1. Positive/negative tests for a TLS server

| Test | Expected | What it proves |
|---|---|---|
| Valid server cert, right SAN, right EKU, trusted chain, GOOD status | **ALLOW** | Normal verification path |
| Unexpired cert yet issuer reports REVOKED | **DENY** | Revocation enforced |
| Cert past `notAfter`, OCSP still GOOD | **DENY** | Validity independent of status |
| Cert before `notBefore` | **DENY** | Not yet valid |
| Cert SAN differs from expected hostname | **DENY** | Endpoint identification |
| Cert with `clientAuth` EKU failing server profile | **DENY per TLS profile** | Purpose/usage |
| Cert signed by CA outside approved truststore | **DENY** | Trust anchor |
| Intermediate CA revoked | **DENY per chain policy** | CA-path revocation |
| OCSP returns UNKNOWN | **DENY per high-risk policy** | Never confuse unknown with good |
| OCSP unreachable | **Fail-closed or approved soft-fail** | Availability vs security |
| OCSP GOOD yet response expired | **DENY if no valid status source remains** | Freshness |
| Stapled OCSP response for different serial | **DENY** | Issuer+serial binding |
| Invalid CRL signature/issuer | **DENY/retry trusted source** | CRL authenticity |
| Cert revoked yet existing HTTP/2 channel alive | **Close channel per incident policy** | Session invalidation |
| New cert active while client pins old SPKI | **Fails before pin update**; passes after update | Pin migration |
| New keypair/cert deployed to one pod, old pod remains | **Stale pod detected** | Fleet-wide rollout |
| Attacker knows key ID/public cert without private key | **Cannot prove peer possession** | Proof-of-possession |

**Do not stop at unit tests calling `certificate.checkValidity()`.** True assurance needs **TLS handshakes** across supported chains, truststores, status sources, and client implementations.

### 18.2. Positive/negative tests for mTLS

| Test | Expected |
|---|---|
| Valid client cert, SAN `billing-service`, authorized route | API call allowed in scope |
| `analytics-service` client cert calls Billing KMS Sign | Denied by business/IAM policy |
| Billing client cert revoked | Rejects new handshakes/credentials when revocation enforced |
| Billing service receives new cert, old tokens unrevoked | Detects and handles tokens/sessions per incident |
| Client cert has wrong tenant/trust-domain SAN | Denied |
| Valid cert yet caller asks to read another tenant's record | Denied before KMS Unwrap |
| Service mesh holds long-lived connection post-revoke | Mechanism terminates/drains/re-authenticates |
| Identity-issuing CA compromised | Isolates trust domain, not just one leaf revocation |

### 18.3. Tests for Code/Document Signing

To test long-term signatures:

1. Artifact signed **before key compromise**, with trusted timestamp and complete revocation evidence.
2. Artifact bearing a **self-declared** timestamp lacking trusted time evidence.
3. Artifact with mathematically valid signature whose signer cert was revoked for **keyCompromise**, where compromise time is evidenced.
4. Artifact signed by fresh key and new certificate accepted by trust stores.
5. Artifact carrying a certificate chain leading to a distrusted issuer.
6. Legacy verifier skipping revocation checks and still accepting a malicious artifact.
7. Firmware updater enforcing **monotonic versions** to block rollback to valid old-signed artifacts.

Expectation is **not “all old signatures invalid” or “all old signatures valid”**; outcomes follow **validation policy, trusted time, revocation/invalidity evidence, and signing purpose**.

### 18.4. Which networks/devices should be tested?

- Chrome/Firefox/Safari or platform browsers in your supported matrix, reflecting their actual revocation behaviors.
- Java 17 JSSE clients using **default truststore** and **custom enterprise truststores**.
- API gateways, reverse proxies, load balancers, service mesh sidecars.
- Microservices mTLS, gRPC/HTTP2 channels, connection pools.
- Mobile apps and IoT devices, with or without live OCSP connectivity.
- Clients using SPKI/CA pinning or embedded certificates.
- Build/release/signature verifiers and firmware updaters.
- KMS/HSM consumers or agents relying on an mTLS certificate.

A test suite should include **genuinely revoked certificates in a test CA**, **OCSP/CRL outages**, **stale GOOD responses**, and **un-updated truststores**. Never test revocation by shifting production system clocks or putting real private keys into test fixtures.

## 19. Case study: Detecting a leaked TLS certificate private key

### 19.1. Context

An enterprise operates:

~~~text
Internet clients --TLS--> api-gateway.example.net
                              |
                              +--mTLS--> billing-service
                              +--mTLS--> customer-reader

Certificates:
  Gateway leaf: issuer public-intermediate, serial A100
  Billing mTLS leaf: issuer internal-ca-1, serial B500
  Customer mTLS leaf: issuer internal-ca-1, serial C800

Crypto keys:
  Gateway TLS private key in protected volume
  Billing signing private key in HSM
  Customer DEK/KEK in KMS
~~~

During debugging, a developer copied a **PKCS#12 bundle** from the gateway and attached it to a broadly readable internal ticket system. Both bundle and password sat in a single script file; security found it could have been downloaded. Gateway certificate serial A100 still has three months before expiry.

### 19.2. Wrong response

~~~text
1. Ask CA to issue a new certificate for the same keypair A100.
2. Deploy new certificate to gateway.
3. Do not revoke A100 out of fear of breaking old clients.
4. Do not rotate TLS ticket/session credentials.
5. Close ticket as "certificate renewed".
~~~

**Why wrong?** The private key could have been stolen. A new certificate over the same keypair **does not fix secret compromise**. Unexpired, unrevoked certificate A100 can keep being accepted; long-lived sessions and private key copies went unaddressed.

### 19.3. Better workflow

**Phase 1 — Contain**

- Restrict ticket/artifact download access and preserve forensic evidence securely.
- Isolate gateway keys/credentials and assess systems/accounts that accessed the bundle.
- Revoke related session/CI/admin credentials if impacted.
- Review traffic captures, DNS/route controls, TLS termination points, and session tickets.

**Phase 2 — Replace**

- Generate an **independent fresh gateway TLS private key** inside an approved boundary.
- Generate CSR; CA verifies SAN **api-gateway.example.net** and issues new leaf.
- Deploy new certificate across all edge nodes/load balancers; verify chain, SAN, EKU, and status.
- Update key pins/trust consumers if any; never disable hostname checks.

**Phase 3 — Revoke**

- Request revocation for **issuer public-intermediate + serial A100** with reason `keyCompromise` matching evidence.
- Verify CRL/OCSP publishes revocation and no valid GOOD evidence remains for policy-checking clients.
- Test key clients actually **reject A100**; evaluate emergency distrust if CRL/OCSP is not fast enough.

**Phase 4 — Invalidate and monitor**

- Close/recreate connections and TLS sessions per incident plan.
- Revoke or rotate other credentials potentially affected by host compromise.
- Audit HSM/KMS grants to confirm the Gateway incident **did not open access to Billing Sign or Customer KEKs**.
- Audit handshake errors, OCSP/CRL caches, cert rotation lag, and new certificate success.

### 19.4. Separate check: could the Billing mTLS certificate also be exposed?

If an attacker only took the **Gateway TLS** private key, **do not assume** Billing's HSM signing private key leaked. Yet if the attacker could pivot from the Gateway internally, check:

- Did the Billing mTLS private key live on the same host/volume?
- Did the Gateway hold authority to call Billing Sign API or customer Decrypt API?
- Which IAM roles/KMS grants could be exploited?
- Do audits show anomalous signatures or KMS Unwraps?
- Could internal tokens have been minted or cached by the Gateway?

**Assess scope by actual trust boundaries and operations**, neither assuming every company secret leaked together nor fixing only the TLS leaf while ignoring other credentials on a compromised host.

### 19.5. Escalated scenario: Internal Intermediate CA compromised

If the **internal-ca-1** private key leaked, both Billing and Customer mTLS trust domains may be impacted. Plan:

1. Halt certificate issuance from the old CA.
2. Revoke/distrust the Intermediate certificate per CA hierarchy and client capabilities.
3. Build a new CA hierarchy or Intermediate under approved root/key custodians.
4. Re-enroll all affected workload certificates via authenticated identity, never trusting self-asserted SANs.
5. Update service mesh trust bundles, Java truststores, gateway trust stores, and offline devices.
6. Test **new CA accepted / old CA denied**, for both new and resumed mTLS sessions.
7. Audit KMS/IAM grants tied to old identities; prevent a forged certificate from requesting tenant-wide Unwrap/Sign.
8. Audit issuance logs, mis-issued certificates, and CT/private-PKI monitoring.

In an Intermediate CA incident, **revoking one leaf** does not stop the hijacked issuer from minting additional leaves.

## 20. Auditing, monitoring, and evidence after revocation

### 20.1. Events to record

| Event | Metadata to record | Do not record |
|---|---|---|
| **Suspected key compromise** | KeyRef, certificate fingerprint, issuer, serial, timestamp, scope | Raw private key, HSM shares |
| **Certificate revocation request** | CA, serial, reason, actor, approval, incident ID | PIN, OCSP responder private key |
| **Revocation published** | CRL number/`thisUpdate`/`nextUpdate`, OCSP response metadata, publish time | Full unrelated customer data |
| **Keypair/certificate reissue** | New keyRef/fingerprint, SAN/EKU, issuer, validity, CSR enrollment ID | Raw private key/CSR signing secret |
| **Old key disabled** | KMS/HSM key ID, IAM grants, effective time, request result | Private key export |
| **Trust store update** | Client fleet/version, issuer add/remove, rollout and test results | Unprotected admin credentials |
| **Session invalidation** | Service, ticket/session category, cutoff time, outcome | Sensitive session tokens |
| **Historical signature review** | ArtifactRef, trust policy, timestamp/evidence status | Confidential artifact contents beyond need |
| **Break-glass** | Approvers, scope, expiry, incident ID, post-review | Shared emergency password |

Audits may contain **hostnames, identities, CA topologies, and certificate serials**, so protect confidentiality/integrity and retention. Users able to modify CA policies **must not be able to silently delete audits**.

### 20.2. Useful metrics

- **Time to revoke:** from detection to CA receipt, and from publication to client rejection.
- **Fleet certificate rollout coverage:** percentage of endpoints using the new keypair/cert.
- **Unrevoked compromised certificates:** active certs whose private keys were reported exposed.
- **CRL/OCSP publication age and response errors**, plus stale-good rates by client.
- **PKIX handshake rejects** broken down by invalid chain, wrong SAN, expired, revoked, status unknown, and unreachable.
- **Sessions/long-lived channels un-terminated** past the incident cutoff.
- **Trust stores holding distrusted issuers** and update progress per region/device.
- **Certificates nearing expiration** and renewal failure rates.
- **Keypairs permitting raw material export** outside policy.
- **KMS/HSM operations on affected key handles** during the compromise interval.
- **Documents/artifacts needing historical signature validation**.
- **Orphaned certificate/key inventory entries**, missing owners or renewal/revocation plans.
- **CA issuance anomalies** and certificates issued for SANs not matching workload identities.

**Zero OCSP errors does not mean clients enable OCSP checks.** A client that never queries the responder produces zero logs while accepting revoked certificates; run **real negative tests**.

### 20.3. Incident acceptance criteria

Close an incident only with proper evidence:

1. **Old certificate revoked/distrusted** at the CA source and critical relying parties.
2. **New keypair/certificate** deployed with right identity/EKU and legitimate traffic working.
3. **Old KMS/HSM keys and grants** restricted or handled per policy.
4. **Relevant sessions/tokens** revoked/rotated per incident scope.
5. **CRL/OCSP freshness** and caching verified with old test certs.
6. **Signer/recipient trust impact** on documents/JWTs/code signing assessed.
7. **Remaining offline/pinned clients** explicitly listed with mitigations/owners.
8. **Root cause** resolved: key export, CI artifacts, credentials, HSM permissions, CA enrollment, or host isolation.

## 21. Pre-operations certificate impact checklist

1. **Key identity:** Does every certificate have controlled issuer, serial, fingerprint, SAN/EKU, keyRef, and owner?
2. **Public vs private:** Are public certificates separated from private keys/KeyStore secrets needing protection?
3. **Trust roots:** Does each relying party have an approved trust-anchor list and secure update path?
4. **Path validation:** Are issuer chains, signatures, BasicConstraints, name constraints, and algorithm policies validated?
5. **Hostname/SAN:** Do clients actually validate endpoint identity rather than only certificate signatures?
6. **KeyUsage/EKU:** Are certificates restricted to approved TLS server, mTLS client, code signing, or document signing profiles?
7. **Proof of possession:** Must peers prove control of the corresponding private key per protocol?
8. **Certificate validity:** Are `notBefore`/`notAfter` checked against trusted time and clock skew policies?
9. **CRL/OCSP:** Do relying parties enforce status checks aligned with risk, not just expiry?
10. **Issuer–serial binding:** Do CRL/OCSP checks verify exact certificate/issuer and responder authority?
11. **Freshness:** Are response age, `thisUpdate`/`nextUpdate`, stale caches, and fallbacks bounded?
12. **Revoked vs unknown:** Are explicit REVOKED, UNKNOWN, responder unreachable, and invalid response distinguished?
13. **Soft-fail:** Used only when threat model allows; never accepts explicit revoked?
14. **Stapling:** Do TLS stacks/clients actually support and validate stapled status rather than just enabling a server flag?
15. **Client inventory:** Known which browsers, Java truststores, API proxies, service meshes, mobile, and offline devices use the cert?
16. **Root compromise:** Is there an emergency distrust/trust-anchor update plan beyond CRL/OCSP?
17. **Intermediate compromise:** Is there a path to reissue leaves and swap issuer hierarchies within trust constraints?
18. **No key reuse after compromise:** Never reissue a new certificate on a potentially exposed private key?
19. **HSM/KMS:** Are key handles, exportability, KMS Sign grants, and provider audits checked separately from X.509 status?
20. **No hardcoded keys:** No PKCS#12/PEM/private keys embedded in Git, images, CI logs, or tickets?
21. **Enrollment:** Are CSR SANs/subjects authenticated via workload identity rather than self-asserted?
22. **Routine renewal:** Does overlap/rollout policy avoid extending compromised key acceptance?
23. **Short-lived certs:** Are renewal HA, clock handling, and emergency revoke/distrust planned for leaks?
24. **TLS sessions:** Are long-lived connections, session resumption, and ticket secrets handled post-revocation?
25. **mTLS to IAM:** Are associated access tokens, service identities, and KMS grants revoked/reassessed?
26. **Application authorization:** Does a valid certificate avoid automatically opening cross-tenant read, Sign, or Decrypt?
27. **Pinning:** Are backup pins/secure updates ready to replace keypairs/CAs on compromise?
28. **Truststore migration:** Tested that old CA is rejected and new CA accepted across key clients?
29. **CT/issuance audit:** Is mis-issuance monitored per PKI profile without treating CT as OCSP/CRL?
30. **Document signatures:** Are crypto verification separated from trust-at-time, trusted timestamps, and revocation evidence?
31. **JWT/JWS:** No trusting arbitrary header keys; enforce issuer/audience/expiry/signature/algorithm allowlist?
32. **Code signing:** Does artifact/release authenticity add version/anti-rollback and approval policies?
33. **CRL publication:** Does CA publish signed CRLs on cadence, with delta/partition/indirect semantics supported by validators?
34. **OCSP publication:** Are responder signing authority, freshness, and outage behavior rehearsed?
35. **New certificate test:** Positive handshakes/authentication passing across coverage with new cert?
36. **Old certificate test:** Real negative handshakes with old revoked cert, not just CA API 200?
37. **Timing evidence:** Are `T_detected`/`T_revocation_requested`/`T_status_published`/`T_clients_reject_old` captured?
38. **Compromise reason:** Properly classified as `keyCompromise`, `cACompromise`, `superseded`, `certificateHold`, etc.?
39. **Invalidity date:** Was the compromise interval evaluated for historical signature handling?
40. **Backup:** Are copies of old private keys, archived certs, and HSM backups/recovery reviewed per policy?
41. **Logs:** Do logs capture actor, issuer/serial, keyRef, CA status, effective time, policy revision without private keys?
42. **Separation of duties:** Are CA operator, HSM custodian, incident commander, and auditor permissions separated?
43. **DR:** During CA/OCSP/IdP outages, is there approved HA/DR instead of an accept-all TrustManager?
44. **Certificate inventory:** Are owners, expiry monitoring, issuer/SAN tracking, revocation status, and client dependencies tracked?
45. **Final acceptance:** Is there evidence **old credentials are no longer accepted**, **new credentials work**, and **dependent permissions/tokens were addressed**?

## 22. Self-check questions

**Q1.** A TLS certificate is unexpired yet its private key leaked; can connections be considered safe because the CA signature still verifies?

**Answer:** **No.** An attacker can use the private key to impersonate under suitable conditions. Contain, generate a fresh keypair/certificate, revoke the old certificate, update relying parties, and handle sessions.

**Q2.** Does revoking a certificate delete private keys copied outside?

**Answer:** **No.** Revocation is a trust signal to relying parties; it cannot delete raw key copies. Address key material, IAM, and credentials separately.

**Q3.** How does certificate expiration differ from certificate revocation?

**Answer:** Expiration ends the validity window recorded in the certificate; revocation withdraws trust **prior to `notAfter`** per issuer/trust policy. An expired certificate is not necessarily listed in a CRL.

**Q4.** Why should you not reissue a new certificate on the same compromised keypair?

**Answer:** Because the attacker still knows the private key. Generate an independent keypair and obtain a fresh enrollment/certificate.

**Q5.** Does a certificate with a valid CA signature automatically prove the service owns the expected hostname?

**Answer:** **No.** Check SAN/endpoint identification, trust chain, KeyUsage/EKU, validity period, and revocation status.

**Q6.** Does OCSP GOOD prove the private key is completely safe?

**Answer:** **No.** It reflects revocation status published by the responder at that time; it cannot detect unreported private-key leaks.

**Q7.** Are OCSP UNKNOWN and an OCSP responder timeout the same?

**Answer:** **No.** UNKNOWN is a returned certificate status; timeout is a failure to obtain a trustworthy response. Policy may reject both, yet classification/auditing differs.

**Q8.** Should you accept an OCSP GOOD response past `nextUpdate` because its digital signature still verifies?

**Answer:** **Should not** if freshness policy demands current status. The OCSP signature proves the response was signed, not that stale information is fresh.

**Q9.** Does OCSP stapling guarantee every browser/client actually checks revocation?

**Answer:** **No.** Verify TLS stacks, client policies, stapled-response validation, and cached statuses.

**Q10.** How should fail-open behave if OCSP authentically returns REVOKED?

**Answer:** **Reject.** Soft-fail may only apply to certain status-lookup failures under policy, never overriding explicit `REVOKED`.

**Q11.** Why is a Root CA compromise not fully resolved by a standard CRL?

**Answer:** Root certificates are pre-installed trust anchors with no higher issuer in standard paths to automatically revoke the root for relying parties. Requires emergency distrust/trust-store migration.

**Q12.** Which leaves can an Intermediate CA compromise affect?

**Answer:** Certificates/paths that Intermediate could issue and relying parties could accept. Inspect chain constraints, cross-signing, trust roots, and issuance evidence.

**Q13.** Does revoking an mTLS client certificate automatically revoke access tokens or KMS Sign/Decrypt grants issued to that service?

**Answer:** **No.** Token/session/IAM lifecycles are independent and must be handled per incident scope.

**Q14.** Does an already-open TLS connection close automatically the moment the CA publishes a new CRL?

**Answer:** **Not necessarily.** Session resumption, persistent channels, and cached app identities may require active termination/re-authentication.

**Q15.** Does leaking the long-term server authentication private key in TLS 1.3 automatically decrypt all captured historical traffic?

**Answer:** **Not automatically.** When key exchange provides forward secrecy and session secrets did not leak, historical traffic decryption does not follow from the private signing key alone. Yet impersonation and host/session compromise remain severe.

**Q16.** Why must PKIX path validation verify EKU and SAN in addition to issuer signatures?

**Answer:** A certificate may be validly signed by a CA yet issued for a **different purpose or identity**. Trust must bind to the exact profile and endpoint.

**Q17.** In Java, is calling `X509Certificate.checkValidity()` alone enough to block revoked certificates?

**Answer:** **No.** `checkValidity` checks `notBefore`/`notAfter`; configure revocation checkers/path validation and endpoint identification as needed.

**Q18.** If `CertPathValidator.validate` succeeds, may the application automatically Decrypt another tenant's data?

**Answer:** **No.** Certificate validation establishes PKI identity/trust; business resource authorization and KMS IAM still require separate checks.

**Q19.** A new certificate is deployed yet clients still pin the old public key—what happens?

**Answer:** Clients may reject new connections. Update pins/trust over a secure channel or rely on pre-deployed backup pins—never revert to the compromised key.

**Q20.** Can `RevocationDate` and `InvalidityDate` differ?

**Answer:** **Yes.** `RevocationDate` records when revocation was recorded; `invalidityDate` can denote when the certificate/key is believed to have lost trust. Historical signature handling must examine evidence rather than picking whichever date is convenient.

**Q21.** If a certificate is revoked, do all document signatures created years earlier become mathematically invalid?

**Answer:** **No.** Signature verification can still succeed. Legal/business trust depends on signing time, compromise interval, trusted timestamps, revocation evidence, and validation policy.

**Q22.** Should you retain the old private signing key just to Verify old signatures?

**Answer:** For proper asymmetric signature schemes, the **public key** suffices to Verify. There is no need to retain Sign permissions or private keys solely for historical verification.

**Q23.** Why is successful CA status publication insufficient to close an incident?

**Answer:** Relying parties may cache old status or skip revocation checks, and active sessions remain alive. Verify **old rejected / new accepted** and clean up tokens/IAM.

**Q24.** Does Certificate Transparency automatically tell you whether a certificate is revoked?

**Answer:** **No.** CT provides issuance transparency within scope; revocation requires CRL/OCSP/trust policies and relying-party validation.

**Q25.** Do short-lived certificates eliminate the need to respond when a private key leaks?

**Answer:** **No.** They narrow how long credentials stay valid, yet do not erase stolen private keys, prevent issuer compromise, or close open sessions.

**Q26.** If a PKCS#12 KeyStore was password-encrypted yet both file and password leaked, what is the risk?

**Answer:** The private key inside the bundle can be decrypted; treat it as **raw private-key exposure** within actual scope, rotate the keypair, and revoke the certificate per incident procedure.

**Q27.** If an HSM keeps the private key non-exportable, can you be sure zero forged signatures occurred?

**Answer:** **No.** An attacker holding HSM Sign permissions can still abuse it as a signing oracle. Enforce operation grants, business approvals, and auditing.

**Q28.** Which statement is accurate: “CA revoked it” or “all relying parties reject the certificate”?

**Answer:** Those are **two distinct assertions**. To prove enforcement, test clients and record effective rejection/propagation.

**Q29.** Can a new leaf certificate signed by a new Intermediate work immediately on offline IoT clients trusting the old Root?

**Answer:** **Not guaranteed.** Depends on trust anchors/path constraints, caches, firmware, cross-signing, and how each client updates chains/trust stores.

**Q30.** During a PKIX status service outage, should you replace the JSSE TrustManager with an accept-all one to maintain availability?

**Answer:** **No.** That can bypass chain, identity, and revocation checks alike. Use approved HA/caching/fallback or fail-closed per threat model, never disable trust validation.

## 23. Summary

**A certificate does not contain a private key**, rather it is a trust attestation binding a **public key to an identity, issuer, usage, and validity window**. When a private key or CA key is compromised, **certificates can remain valid in signature and expiry**, yet relying parties must be notified and actually **stop trusting affected credentials** per security policy.

Core principles:

- **Revoke differs from rotate, expire, and destroy:** revocation causes relying parties to stop trusting a certificate; rotation replaces material; expiration ends validity; disabling/destroying KMS keys and revoking tokens/sessions have separate mechanisms.
- **PKI validation is multi-layered:** chain/trust anchors, SAN/endpoint identity, KeyUsage/EKU, validity period, CRL/OCSP freshness, and business authorization.
- **Revocation requires verifying propagation:** CA publication alone does not prove every client, proxy, mesh, or session stopped accepting the old certificate.
- **Compromise scope depends on key type:** TLS leaf, mTLS client, signing key, Intermediate CA, and Root CA have vastly different blast radii.
- **New keys must be independent when old keys leak:** never reissue on compromised raw material; prepare trust-store/pinning migrations and key separation.
- **Historical signatures require evaluation by time and evidence:** cryptographic Verify passing does not mean trust-at-time holds; combine timestamps, revocation/invalidity evidence, and policy.
- **KMS/HSM, IAM, and auditing complement PKI:** certificate revocation does not stop signing oracles, cached tokens, or already-decrypted data.

**Core takeaway:** During key compromise, the goal is not merely **swapping a certificate on a server**, but **moving relying parties from trusting old credentials to trusting new credentials demonstrably**, while revoking related permissions and sessions, investigating abuse scope, and preserving evidence for audit.
