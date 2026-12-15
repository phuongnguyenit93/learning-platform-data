# Role of Public Key Infrastructure (PKI) in Network Security

**Public Key Infrastructure (PKI)** is the collection of **people, policies, procedures, software, hardware, and services** used to establish, verify, distribute, manage, and revoke the binding between an **identity** and a **public key**. PKI helps a device or application answer a critical question: *“Can I trust that this public key truly belongs to the server, user, or device I intend to connect to?”*

PKI is not just a certificate-issuing server. It includes a Certificate Authority (*CA*), identity verification operations, trust policies, certificate repositories, private key protection, an issuance–renewal–revocation lifecycle, certificate status checking mechanisms, and incident monitoring. Across the Internet and enterprises, many deployments use **X.509 certificates**; however, not every system that uses public-key cryptography uses X.509 or the same PKI model.

Within the **SECURITY_NETWORK_SECURITY** module, PKI connects directly to **TLS/HTTPS, VPNs, enterprise Wi-Fi, 802.1X/NAC, firewalls/NGFWs, DNS, IDS/IPS, Zero Trust, server administration, and cloud architectures**. PKI provides a cryptographically verifiable identity foundation; **routing, segmentation, and authorization** still determine where a device can go and what it can do after authentication.

This lesson focuses on the **role of PKI**, auditable design and operations, commonly misunderstood limitations, and safe diagnostic methods on authorized assets. Domain names, keys, and addresses used in examples are illustrative only.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why knowing only a **public key** is insufficient to trust the owner's identity and how PKI solves the identity–key binding problem.
2. Distinguish **Root CA, Intermediate CA, Registration Authority (RA), relying party, trust anchor, certificate repository, HSM, and certificate status services**.
3. Read key fields of an **X.509 certificate** and understand **PKIX/certificate path validation**.
4. Distinguish **authentication, confidentiality, integrity, digital signature, key agreement, and authorization**.
5. Map the certificate lifecycle: **enrollment → verification → issuance → deployment → monitoring → renewal/rekey → revocation → retirement**.
6. Understand **CRL, OCSP, OCSP stapling, short-lived certificates, Certificate Transparency (CT)**, and the limitations of each mechanism.
7. Apply PKI in **TLS/mTLS, IPsec/IKEv2, Wi-Fi 802.1X/EAP-TLS, VPNs, internal servers, cloud workloads, and IoT**.
8. Diagnose errors such as **unknown CA, hostname mismatch, certificate expired, incorrect EKU, incomplete chain, and revocation issues**.
9. Propose controls for **private/CA key protection, operational separation of duties, automation, and incident response**.
10. Test both **validly trusted** and **must-be-rejected** cases without disabling certificate verification.

## 2. Root Problem: Having a Public Key Does Not Guarantee Trusting the Right Party

Public-key cryptography uses a **key pair**: a *private key* and a *public key*. The public key can be shared; the private key must be protected.

Suppose a client wants to access **api.example.net**. It is given a public key by a server to secure the communication channel. Without a verification mechanism, an intermediary device could provide **its own public key** and impersonate the real server. The client could then establish an encrypted connection **to the wrong party**.

PKI solves this problem with a **chain of evidence**:

- An authority verifies the identity request according to policy.
- The Certificate Authority **digitally signs** a certificate binding a specific identity to the public key.
- The client already has or is configured with a **trusted trust anchor**.
- The client verifies the signature, certificate path, validity period, intended usage, and **expected identity**.
- During the protocol exchange, the peer must also **prove possession of the corresponding private key**, according to the handshake mechanism.

```mermaid
flowchart LR
    A["Identity to authenticate\napi.example.net"]
    B["Server public key"]
    C["CA verifies per policy\nand signs certificate"]
    D["X.509 certificate\nidentity + public key + signature"]
    E["Client has trust anchor"]
    F["Client verifies path,\nhostname, policy, and proof"]
    G["Connects to the right peer\nif all checks PASS"]
    A --> C
    B --> C --> D --> F
    E --> F --> G
```

**A certificate does not turn a public key into a secret.** It gives the relying party a basis to verify **who is authorized to associate which identity with that public key**, within the limits of the trust model and validation policy.

### 2.1. Four Security Questions That Must Be Separated

| Question | Solving Layer | Example |
| --- | --- | --- |
| **Identity:** Who is the peer? | PKI, certificate, IdP, device management | Certificate records the expected identity api.example.net |
| **Possession:** Does the peer hold the corresponding private key? | Signature in handshake, proof-of-possession | Server signs the matching TLS transcript |
| **Transport:** How is the channel protected? | TLS, IPsec, WireGuard, relevant protocol | Client/server use AEAD and traffic keys |
| **Authorization:** What is the peer allowed to do? | Firewall, NAC, application, IAM, RBAC/ABAC | Service A may only read API X, not delete the DB |

PKI typically contributes to **identity and possession**. It can support transport protection and access policy, but it **does not replace authorization**.

## 3. Essential PKI Components

| Component | Function | Common Misconception |
| --- | --- | --- |
| **Root CA** | Root of trust in a CA hierarchy; typically self-signed | A self-signed root is **not automatically trusted** unless the client installs/allows the trust anchor |
| **Intermediate/Issuing CA** | CA authorized by a higher CA, typically used to sign end-entity certificates | Broad CA authority should not be granted indiscriminately to every intermediate |
| **Registration Authority (RA)** | Verifies identity/enrollment conditions before the CA issues a certificate | The RA does not necessarily hold the CA private key |
| **End-entity/Leaf certificate** | Certificate of a server, client, device, user, or workload | Not permitted by default to sign other certificates |
| **Relying party** | Party relying on a certificate to make a trust decision | Must verify chain, identity, and policy; must not trust every certificate presented |
| **Trust store/trust anchor** | Set of roots or trust points configured by the system/administrator | Adding a new root can significantly expand the scope of what may be trusted |
| **Certificate repository** | Storage/distribution location for certificates, intermediates, CRLs, or metadata | Holding public certificates does not mean holding private keys |
| **OCSP responder/CRL distribution** | Publishes or returns revocation status information | Does not guarantee every client checks online on every connection |
| **HSM/KMS/secure element** | Protects key operations, reducing the risk of private key export | Requires policies, backups, access controls, and lifecycle management |
| **Policy/audit systems** | Manages issuance conditions, changes, logs, and evidence | PKI is not inherently secure if organizational operations are weak |

### 3.1. PKI Is a Governance System, Not Just Technology

A CA with strong signing algorithms can still misissue certificates if:

- Staff improperly verify domain control or identity.
- A CA administrator account is compromised.
- Issuance policies are overly broad or a single person can approve requests unilaterally.
- The CA private key is compromised.
- Templates allow issuing certificates with unintended EKU, SAN, or CA privileges.
- Auditing is absent and unauthorized issuance goes undetected.

Therefore, **the RA, CA, approval workflows, and key management** are just as critical as cryptographic algorithms.

## 4. Root CA, Intermediate CA, and Hierarchical Trust Model

An X.509 PKI is commonly structured hierarchically:

```mermaid
flowchart TB
    Root["Offline/Protected Root CA\nTrust anchor"]
    A["Intermediate CA\nPublic Web TLS"]
    B["Intermediate CA\nEnterprise Client Auth"]
    C["Intermediate CA\nInternal Services"]
    Web["api.example.net\nServer leaf certificate"]
    Client["Managed-Laptop-023\nClient certificate"]
    Service["Service-A\nWorkload certificate"]
    Root -->|"CA certificate signing"| A
    Root -->|"CA certificate signing"| B
    Root -->|"CA certificate signing"| C
    A --> Web
    B --> Client
    C --> Service
```

This diagram is illustrative. Public Internet Web PKI, private enterprise PKI, service mesh CAs, and device CAs can be **independent systems** and do not necessarily share a single Root CA as depicted.

### 4.1. Why Not Use the Root CA to Sign Every Leaf Certificate?

A root trusted by many devices has a **very large blast radius**. If the root is used routinely to sign leaf certificates, its private key must be present in daily operations and faces a broader attack surface.

Common practice:

- Protect the **Root CA private key**, keeping it offline when appropriate.
- Have the root sign **intermediate CA certificates** under strict procedures.
- Use intermediate/issuing CAs for day-to-day certificate issuance.
- Separate intermediates by **purpose, administrative group, device/application, or trust zone**.
- Use **Basic Constraints, Key Usage, pathLenConstraint, and Name Constraints** when appropriate to limit delegated authority.

**A compromised intermediate** is still a severe incident, but it can be revoked/replaced by design without necessarily replacing every root trust anchor, provided the hierarchy and validation enforcement support it.

### 4.2. Self-Signed Is Different from Trusted

A root certificate is usually **self-signed**, however:

- Anyone can generate a self-signed certificate; self-signing **does not prove trust**.
- A client trusts a root because the **trust anchor is configured/controlled**, not because Issuer equals Subject.
- A private enterprise root may be valid for managed machines, but is **not implicitly trusted by public browsers**.
- A system's trust anchor may carry custom metadata/policies outside the certificate; interpretation depends on the PKIX implementation.

## 5. What Information Does an X.509 Certificate Contain?

An **X.509 certificate** is a data structure digitally signed by a CA to bind an identity and public key with usage conditions. Key fields to inspect:

| Field/extension | Role | Risk When Misunderstood |
| --- | --- | --- |
| **Version/Serial Number** | Structure version, identifier assigned by the CA | Serial alone does not prove the certificate is valid |
| **Issuer** | CA identity recorded as the issuer | An Issuer string matching a CA name does not replace signature verification |
| **Subject** | Partial subject information | For HTTPS, do not rely solely on Common Name for hostname matching |
| **Subject Public Key Info** | Public key and key algorithm | The public key may be published; the private key is not in the certificate |
| **Not Before / Not After** | Certificate validity period | An expired certificate may still have a valid CA signature but is **no longer valid** |
| **Subject Alternative Name (SAN)** | DNS names, IP addresses, URIs, and extended identities | Must be matched against the expected identity for the connection type |
| **Basic Constraints** | Distinguishes CA from end-entity, limits chain depth in some cases | A leaf should not have arbitrary CA signing capability |
| **Key Usage (KU)** | Marked permitted key usages | A key for certificate signing is not automatically valid for TLS server auth |
| **Extended Key Usage (EKU)** | Application purposes such as serverAuth/clientAuth | A client cert lacking the appropriate EKU may be rejected |
| **Authority/Subject Key Identifier** | Aids certificate path selection and construction | Does not replace signature/chain verification |
| **AIA/CDP** | Hints for locating intermediates, OCSP, or CRL | Does not guarantee every client can fetch or reach them automatically |
| **Signature Algorithm/Signature** | How the CA signed and the signature protecting certificate contents | Must evaluate algorithm, CA key, and chain |

### 5.1. Subject Alternative Name Matters More Than a Human-Readable Name

For example, a client opens **https://api.example.net/**. A certificate with SAN **DNS:api.example.net** is an identity-matching candidate. A certificate issued for **DNS:admin.example.net** is not valid for api.example.net simply because both share an IP or organization.

If a client connects to a **direct IP**, hostname/IP matching policies differ from DNS names; a **DNS SAN** cannot simply be substituted for an **IP SAN** in all situations. Use a **standard TLS library** to verify names rather than custom string-comparison logic.

### 5.2. Wildcards and Their Limitations

A certificate with SAN **DNS:*.example.net** has matching scope according to application/standard rules; it does not automatically cover **example.net** or multi-level names such as **deep.api.example.net**.

A certificate containing too many SANs increases the blast radius if the private key is compromised and complicates domain-change lifecycles. Consider **separating certificates by service/trust zone** where appropriate.

## 6. Certificate Path Validation: Why Does a Client Trust a Leaf?

When a client initiates a TLS connection to a server, the server may send a **leaf certificate and several intermediate certificates**. The client builds a certification path to a trusted trust anchor and verifies the applicable conditions.

```mermaid
sequenceDiagram
    participant C as Client / Relying Party
    participant S as TLS Server
    participant T as Trust Store / Validator
    C->>S: TLS ClientHello + SNI
    S-->>C: Certificate chain + handshake proofs
    C->>T: Path building, signature, constraints, time, purpose
    T-->>C: Chain validation result
    Note over C: Verify hostname/SAN and application policy
    alt All checks pass
        C->>S: Continue TLS and application protocol
    else Any check fails
        C--xS: Reject/close session per policy
    end
```

Exact TLS message details depend on TLS 1.2/1.3 and session resumption; this example does not depict the full key schedule or every mTLS branch.

### 6.1. Fundamental Validation Checks

1. **Signature chain:** each certificate is signed by the appropriate issuing CA, linking up to parent certificates and a trust anchor.
2. **Validity:** certificate lifetimes are valid according to the clock and policy.
3. **CA constraints:** intermediates are authorized to sign certificates and do not violate relevant path length/name constraints.
4. **Key usage/EKU:** key/certificate usages satisfy the application performing verification.
5. **Certificate identity:** hostname/IP/URI or client identity matches the expected peer.
6. **Security policy:** algorithms, key lengths, trust anchor, policy OIDs, and custom requirements if enforced.
7. **Revocation status:** check revocation status according to the client's actual mechanism/policy.
8. **Proof-of-possession:** the handshake proves the peer holds the corresponding private key per the protocol.

One must never infer that “the server sent a certificate” means **the client accepted the certificate**. If the client disables verification or trusts all certificates, an encrypted connection may occur **with an untrusted peer**.

### 6.2. Trust Anchors and Trust Stores Can Differ

Operating systems, browsers, Java runtimes, container images, VPN clients, and IoT devices may use **separate trust stores**. Thus, the exact same server certificate may be:

- Trusted by a browser on a corporate laptop.
- Rejected by a Java service in a container due to a missing internal CA.
- Rejected by a legacy IoT device due to a missing intermediate or trust anchor.
- Rejected by a mobile app when pinning policy differs or the certificate changes.

Troubleshooting requires identifying **which exact process is verifying and which trust store it uses**, rather than installing a certificate in one place and assuming all clients trust it.

## 7. PKI, Digital Signatures, Encryption, and TLS: Separated Responsibilities

PKI relies on public-key mechanisms but does not by itself perform every cryptographic task.

### 7.1. Digital Signature

The CA uses its private key to sign the certificate contents. The relying party uses the **CA public key** to verify the signature. If the content is altered after signing or the signature is invalid, verification fails under cryptographic assumptions.

### 7.2. Key Agreement and Session Keys

In TLS 1.3, both endpoints typically use **(EC)DHE** to establish a shared secret and **HKDF** to derive traffic keys. Certificates and long-term private keys support **peer authentication**; the certificate itself **does not carry a symmetric session key**.

### 7.3. Encryption Alone Is Not Authentication

A connection using strong encryption that skips certificate checks may protect data from a passive observer, yet remains vulnerable to an **active intermediary impersonating the server**. Always evaluate all of the following:

- Is an encrypted channel established with proper algorithms?
- Is the **right peer identity** authenticated?
- Does the client verify SAN, chain, and trust policy?
- After peer authentication, does the application enforce **authorization**?

### 7.4. Forward Secrecy

With a full TLS handshake properly using ephemeral key agreement, a **future compromise of the server certificate private key** does not automatically decrypt previously captured sessions. However, if the endpoint or traffic secrets are compromised while a session is active, data may still be exposed.

**PKI does not inherently provide PFS**: that is a property of the protocol/key exchange and configuration.

## 8. Certificate Enrollment and Issuance: Who Is Authorized for Which Identity?

In the issuance workflow, the question is not merely “Is the CSR well-formed?” but **is the requester authorized to receive a certificate for the claimed identity?**

### 8.1. The RA and Verification Process

The **Registration Authority (RA)** or registration component verifies information and authorization per policy. In public Web PKI, domain control validation methods are subject to appropriate operational requirements; in private PKI, verification may tie into asset inventory, MDM, HR/IdP, system accounts, or bootstrap certificates.

Do not assume **domain validation (DV)** equates to legal-entity identity verification. DV primarily proves domain control at the required level; other organizational validation types follow different procedures.

### 8.2. Certificate Signing Request (CSR)

A **CSR** typically contains a public key, requested identity/attributes, and a signature demonstrating ability to use the corresponding private key. However:

- A CSR **is not itself a CA-approved certificate**.
- SAN/Subject contents in a CSR are **requests**; the CA/RA must enforce policy before accepting them.
- A CSR does not guarantee the private key was generated securely, was not copied, or resides in an HSM.
- The CA may modify, add, remove, or reject extensions according to an approved profile.

### 8.3. Issuance Lifecycle Example

```mermaid
flowchart TD
    A["Device/service needs an identity"]
    B["Generate/keep private key\nin keystore/HSM/TPM"]
    C["Create CSR with public key\nand identity request"]
    D["RA/CA verifies\nauthorization, policy, ownership"]
    E{"Meets issuance criteria?"}
    F["CA signs certificate\nwith appropriate profile"]
    G["Install leaf + chain,\ndistribute trust policy"]
    H["Test in practice\nmTLS/HTTPS/VPN"]
    I["Monitor expiry,\nrotate/revoke/retire"]
    R["Reject, log reason,\ndo not issue"]
    A --> B --> C --> D --> E
    E -- Yes --> F --> G --> H --> I
    E -- No --> R
```

Some automated enrollment mechanisms generate/provision keys differently, such as hardware that generates non-exportable keys. This diagram illustrates trust stages and does not mandate a single protocol or endpoint for every CA.

## 9. Certificate Policy, CPS, and Operational Access Control

PKI quality depends heavily on **rules governing who can obtain certificates, for what purpose, and who can change those rules**.

- **Certificate Policy (CP):** describes the rules/assurances for a class of certificates.
- **Certification Practice Statement (CPS):** describes how the CA implements and manages processes, depending on the organizational model.
- **Issuance profile/template:** constrains SAN, EKU, KeyUsage, validity, CA constraints, key types, and issuance conditions.
- **RBAC:** separates roles for requester, approver, CA operator, PKI security officer, and auditor.
- **Separation of duties:** sensitive operations are not decided by a single all-powerful account.
- **Audit:** logs issuance, renewal, revocation, template changes, actors, and access to key systems.

### 9.1. Risk of Overly Broad Templates

A certificate template allowing ordinary users to request any **subject/SAN/clientAuth identity** can create a path to **account or server impersonation** if controls are lax. Likewise, a template accidentally granting **CA:TRUE** or KeyUsage **keyCertSign** can delegate unintended signing authority.

Defenders should audit permissions to **enroll/auto-enroll, modify templates, manage the CA, approve/deny requests, and alter SANs**. Do not assume “only internal users can reach the CA” is sufficient.

## 10. Protecting Private Keys, CA Keys, and Hardware Security Modules

**The private key is the most sensitive asset** of a public-key identity. A compromised leaf private key can enable impersonation of that leaf under certain conditions; a compromised CA private key can undermine a far broader trust scope.

### 10.1. Key Protection Principles

1. Prefer generating private keys **where they will be protected**, limiting export or copying.
2. Use an **HSM/KMS/TPM/secure enclave** according to risk level, features, and operational requirements.
3. Grant key-usage permissions only to processes/personnel that need them, separating **use**, **export**, **delete**, and **administer** rights where possible.
4. Never place private keys in Git, tickets, CI/CD logs, or screenshots.
5. Encrypt backups, control recovery, and conduct audited **key ceremonies** for critical CAs.
6. Maintain **rotation/renewal** and a key-replacement plan upon suspected exposure.
7. Control endpoints that invoke keys: a compromised service can still abuse signing operations even if the raw key cannot be exported.
8. Alert on anomalous access, out-of-process signing operations, and key-store policy changes.

### 10.2. An HSM Does Not Mean Invulnerable

An HSM can hold key material in hardware and perform cryptographic operations, yet if an administrative account is compromised or signing rules are misconfigured, the CA can still issue unauthorized certificates. Comprehensive assessment must cover **physical access, quorum, backups, firmware, APIs, operator roles, CA issuance policy, and log integrity**.

### 10.3. Offline Root CA

In private enterprise PKI, the root is commonly designed to be **rarely active and strictly protected**, often kept offline. An online issuing CA handles routine issuance and renewal.

The benefit is reduced exposure of the root key; the trade-off is needing procedures for maintenance, intermediate renewal, disaster recovery, and incident handling. Do not copy an offline-root strategy from elsewhere without a **rollover plan, DR plan, and availability requirements**.

## 11. Certificate Lifecycle: Issuance, Deployment, Renewal, Revocation

A certificate may be valid at issuance yet become a risk when a device changes owner, domain ownership changes, a private key is suspected compromised, or a user leaves.

| Stage | Key Activities | Evidence/Criteria |
| --- | --- | --- |
| **Inventory/request** | Identify asset, service, SAN/identity, owner, purpose | Ticket/CMDB, risk classification |
| **Key generation** | Generate appropriate key type, store in protected key store | Key ownership, location, access controls |
| **Registration** | Verify right to receive the identity | Approved identity evidence |
| **Issuance** | Sign certificate with proper profile, EKU, validity | Issuance/audit event, serial, issuer |
| **Deployment** | Install leaf, intermediate, configure TLS/mTLS/802.1X | Handshake tests and app SLO |
| **Monitoring** | Track expiry, trust, CT where applicable, revocation | Alerts, dashboards, inventory reconciliation |
| **Renew/rotate** | Replace certificate, optionally rotate private key, safe rollout | New fingerprint, validation, rollback |
| **Revoke** | Mark certificate untrusted per policy | CRL/OCSP status, response/propagation |
| **Retire** | Remove leftover certificates/keys/trust per lifecycle | Audit and rejection testing |

### 11.1. Renewal vs. Rekey

- **Renewal/reissuance** issues a new certificate per policy, which may reuse the existing public key in some systems if permitted.
- **Rekey/key rotation** generates a new key pair, eliminating continued reliance on the old private key.
- **Revocation** signals that a certificate should no longer be trusted, though it does not automatically erase copies of the private key from every device.
- **Trust anchor rotation** shifts a broader trust layer; it requires a trust-store compatibility plan.

In a private key exposure incident, **merely renewing the certificate with the same old key does not address the root cause**.

## 12. Certificate Automation: ACME and Enrollment Systems

In environments with hundreds or thousands of services, manual certificate handling easily leads to **expirations, desynchronization, wrong SANs, and downtime**. Automation reduces operational error when authorization and auditing are well-designed.

### 12.1. ACME in Web PKI and Private PKI

**Automated Certificate Management Environment (ACME)** supports requesting, validating control via appropriate mechanisms, issuing, and renewing certificates via an automated protocol. Some public CAs and private PKIs support ACME, though **not every CA or identity type uses the same challenges**.

Questions to verify:

- Which ACME clients are authorized to create/renew certificates?
- Who is allowed to request certificates for a given hostname or namespace?
- Do challenge mechanisms fit the DNS/web architecture?
- How are account keys, CA endpoints, DNS provider credentials, and automation secrets protected?
- Are rate limits, authentication, and authorization enforced to prevent arbitrary issuance?
- Does rollout include **atomic reload, health checks, and rollback**?
- Have certificate chains and client trust stores been accounted for?

### 12.2. Alerting Before Expiration

A system can monitor **NotAfter** and raise pre-expiration alerts at multiple thresholds, such as 30/14/7 days if appropriate for the organization. Do not apply a single fixed threshold to every certificate: offline IoT devices, short-lived workloads, and cross-region rollouts have different needs.

When confirming certificate replacement, verify **the certificate actually being served by the endpoint**. A new file on disk does not prove a reverse proxy reloaded or that other nodes behind a load balancer are serving the new certificate.

### 12.3. Short-Lived Credentials

Short-lived certificates can **shrink the window of exposure** when keys/identities change, but require highly reliable enrollment and renewal. Short-lived certificates do not mean **revocation or incident response are unnecessary** in all environments; impact depends on lifetime, certificate type, and security requirements.

## 13. Revocation: CRL, OCSP, and Real-World Status Checking

**Revocation** is the CA marking a certificate so it should no longer be trusted before expiration—for instance, when a private key is compromised, a device is decommissioned, or an identity is no longer valid.

### 13.1. Certificate Revocation List (CRL)

A **CRL** is a CA-signed list containing revoked certificate entries and related metadata. Clients/validators download or are provided the CRL, verify its signature and timestamps, and check for the certificate under evaluation.

Strengths: distributable/cacheable; valuable for offline systems or centrally controlled environments. Limitations: large lists, update intervals, distribution, and caching may prevent clients from seeing revocations immediately.

### 13.2. Online Certificate Status Protocol (OCSP)

**OCSP** enables querying a certificate's status via an authorized responder. Common statuses include **good, revoked, and unknown**, though client behavior on network errors, missing data, or policy varies by implementation.

**OCSP good does not prove a certificate meets every identity/authorization condition**; it only reflects status according to the responder's source and scope.

### 13.3. OCSP Stapling

In some TLS implementations, the server can attach an OCSP response in the handshake so the client receives status data without querying the responder directly. This can reduce latency and privacy exposure, though not all clients/servers support or enforce checks identically.

### 13.4. Fail-Open vs. Fail-Closed

When certificate status cannot be checked due to DNS/network/OCSP/CRL failures:

- **Fail-open/soft-fail** may allow the connection to proceed to prioritize availability.
- **Fail-closed/hard-fail** may reject the connection when status cannot be confirmed per policy.

No single option fits **every** system. Sensitive admin devices, service-to-service accounts, and public browsers have distinct risk/availability profiles. Document clearly **which events cause denial, what risks are accepted, and how recovery works if revocation infrastructure fails**.

### 13.5. Revocation Is Not an Instant “Kill Switch”

A client with an existing session or cached status may not re-check the certificate immediately. To reduce impact upon private key compromise, combine **revoke + key/certificate rotation + session termination + gateway/application peer/resource blocking** according to incident severity.

## 14. Certificate Transparency: Detecting Public Misissuance

**Certificate Transparency (CT)** uses auditable logs to improve detection of unexpectedly issued public TLS certificates. In the Web PKI ecosystem, browsers and root program policies may require CT logging evidence for in-scope certificates.

CT helps domain owners and security teams:

- Monitor public certificates containing domains they own.
- Detect unfamiliar CAs/issuers, unexpected SANs, or issuance without a ticket.
- Correlate CT with CA records, DNS changes, domain inventory, and applications.

However, CT **does not by itself prevent CA misissuance** nor prove a certificate's private key is protected. CT also does not mean **every private enterprise certificate must appear in public logs**; publishing internal hostnames can leak metadata and must follow PKI design.

### 14.1. Distinguishing CT and Revocation

| Mechanism | Primary Question | Limitation |
| --- | --- | --- |
| **CT** | Was a public certificate issued/logged for a domain? | Primarily aids detection/audit; does not invalidate a certificate |
| **CRL/OCSP** | Has a specific certificate been revoked? | Depends on updates, checking, reachability, and client policy |
| **CA audit** | Did the CA follow issuance, key, and control processes? | Does not replace per-connection checks |
| **Certificate inventory** | Which internal endpoints use which certs, and when do they expire? | Requires continuous discovery and reconciliation |

## 15. PKI in TLS/HTTPS: Authenticating the Right Domain

For HTTPS, PKI's clearest role is helping the client verify the server certificate during the **TLS handshake**:

1. The client knows the target name, e.g., **api.example.net**.
2. The server sends the certificate/chain appropriate for the handshake.
3. The client verifies **certificate path, trust anchor, validity, SAN/hostname, EKU, algorithms, and policy**.
4. The server proves possession of the private key in the protocol exchange.
5. Both sides derive traffic keys and exchange protected data.
6. The application proceeds to authenticate the **user/API token**, authorize the request, and log audit records.

**PKI does not authenticate web users** in a server-only TLS model. Cookies, OIDC, sessions, or app mechanisms handle that unless mTLS client authentication is explicitly designed.

### 15.1. SNI and Certificate Selection

A reverse proxy can serve multiple hostnames on one IP, using **SNI** in the TLS ClientHello to choose a certificate. If the client omits or sends the wrong SNI, the proxy may return a default certificate resulting in a **hostname mismatch**.

SNI is not proof of client authorization; it is a virtual-host/certificate selection hint. Also verify HTTP Host/`:authority` and proxy routing policies.

### 15.2. TLS Termination and WAF

```mermaid
flowchart LR
    Browser["Browser / API client"]
    WAF["CDN / WAF / TLS gateway\nPublic server certificate"]
    Backend["Backend API\nPrivate/managed cert"]
    DB["Database / downstream"]
    Browser -->|"TLS A: public Web PKI"| WAF
    WAF -->|"TLS B: private PKI or mTLS"| Backend
    Backend -->|"TLS C if per policy"| DB
```

An authenticated TLS connection from browser to WAF **does not guarantee** the WAF–backend leg verified certificates or encrypted traffic. Each hop may have a **different issuer, SAN, CA trust, and certificate**. A WAF sees HTTP bodies because it terminates TLS; this also creates requirements to protect logs, access rights, and decrypted data.

## 16. mTLS and Workload/Service Identity

**Mutual TLS (mTLS)** requires both sides to present and verify certificates according to design. It is a common foundation for **service-to-service**, enterprise APIs, admin devices, and service meshes.

### 16.1. Who Does mTLS Authenticate?

A workload may have a certificate with a DNS/URI SAN or an identity issued by a management system. If service A connects to service B:

- A authenticates B using the certificate, trust bundle, and expected name/identity.
- B authenticates A using the client certificate and applicable trust policy.
- Service authorization checks **whether A is allowed to call B's endpoint/action**.
- Proxies/service meshes may distribute short-lived certificates and rotate them automatically.

**mTLS does not authorize every request.** A client with a valid certificate must still be denied a data-deletion endpoint if it lacks the required role/scope.

### 16.2. Do Not Blindly Accept Every Certificate from the Same CA

One CA trust bundle may issue certificates for many different workloads. If a server only checks “client certificate signed by an internal CA” without checking **specific identity, EKU, group/namespace, and resource policy**, access may be overly broad.

Verify:

- Which CA/issuer is trusted for **client authentication**.
- Which SAN/URI/identity is allowed for a specific service/tenant.
- Certificate lifecycle and peer removal when a workload retires.
- Whether any bypass path reaches the app without going through the mTLS proxy.
- Whether the app reads identity from proxy-injected headers, and whether **header spoofing** from outside the proxy is blocked.

## 17. PKI in Enterprise Wi-Fi, 802.1X, and NAC

**IEEE 802.1X** uses a client/supplicant, **authenticator** (switch/AP), and **authentication server** (typically RADIUS) to control network access.

In **EAP-TLS**, certificates enable mutual authentication, letting the organization authenticate the device/user and the client authenticate the RADIUS server per policy.

```mermaid
flowchart LR
    Client["Managed Laptop\nSupplicant + client cert"]
    AP["Wi-Fi AP / Switch\nAuthenticator"]
    RADIUS["RADIUS / EAP server\nserver cert"]
    CA["Enterprise PKI\nRoot/Issuing CAs"]
    NAC["NAC Policy\nVLAN / role / ACL"]
    Client <-->|"EAP-TLS over 802.1X"| AP
    AP <-->|"RADIUS/EAP transport"| RADIUS
    CA -. "issues certificates and trust" .-> Client
    CA -. "issues certificates and trust" .-> RADIUS
    RADIUS --> NAC
    NAC -. "access decision" .-> AP
```

This diagram omits EAPOL/RADIUS details, EAP-TLS variants, and Wi-Fi encryption mechanics. **The AP does not need to possess client or RADIUS private keys** merely because it relays authentication messages.

### 17.1. Both Trust Directions Matter

**The client must verify the authentication server's certificate**: chain, approved server name, and applicable conditions. If a laptop trusts any “RADIUS server with some certificate,” an attacker could set up a rogue access point/authentication server to deceive users or create risk depending on protocol/configuration.

**RADIUS/NAC must verify the client certificate** and bind the identity to a device/user, policy, validity, and revocation status. A valid certificate may map to:

- A VLAN or network role for managed employees.
- A dedicated IoT VLAN by device certificate/profile.
- Quarantine when posture is non-compliant.
- Deny when the certificate is revoked or outside an authorized group.

### 17.2. EAP-TLS Does Not Replace Policy

A client certificate is PKI identity evidence and **does not grant access to all subnets**. After 802.1X succeeds, firewall/NAC policies, zone-appropriate DNS, logging, and application-level authorization remain necessary.

### 17.3. Operational Challenges

- Client lacks intermediate/root CA, or RADIUS rotates its certificate before MDM updates trust.
- Device client certificate expires while offline from the enrollment service.
- Laptop changes owner/is returned while the certificate remains installed.
- Device clock drift causes validation failure.
- Revocation responder is unreachable due to overly restrictive network policy.
- Mismatches in identity mapping, SAN/EKU, or NAC group.

Provide a controlled **onboarding/quarantine network** so devices can receive trust configurations without disabling EAP certificate validation.

## 18. PKI in VPNs and IPsec/IKEv2

For **site-to-site VPNs**, two gateways can use certificates instead of a long-lived shared PSK. For **remote access VPNs**, machine/user certificates can combine with **IdP/MFA, posture, and authorization**.

In **IKEv2**, certificates authenticate peers according to negotiated identities, CA trust, and configured policies. However, a successful tunnel only means:

- The gateway or client **authenticated the peer** per policy.
- Security Associations and algorithms were negotiated.
- **Routing, subnet selectors, NAT, firewalls, and applications** are not automatically verified as correct.

### 18.1. Peer Identity Must Match Policy

A VPN gateway should not trust every certificate signed by a corporate CA as a **partner gateway**. Match **expected identity**, EKU, and technology-specific constraints.

### 18.2. MFA and Certificates Do Not Replace Each Other

- A device certificate helps prove authority to use a private key.
- MFA authenticates the user with appropriate factors.
- Firewalls/IdP/NAC/applications determine **which resources are accessible**.

A device holding a client certificate does not prove the person using it is still an active employee; user/device lifecycles must be linked and revoked accurately.

### 18.3. WireGuard and Other Key Models

**WireGuard** uses peer public keys and does not natively integrate X.509 CA chains in the same way as TLS/IPsec. Organizations can build key-issuance/revocation management around public keys, but should not equate importing a WireGuard public key with a **signed and validated PKIX certificate**.

## 19. PKI in Cloud, Containers, and Kubernetes

Cloud and microservice architectures typically feature large numbers of workloads, rapid churn, short certificate lifetimes, and multiple trust domains.

### 19.1. Identity Layers

| Layer | Possible Certificates | Operational Risk |
| --- | --- | --- |
| Public HTTPS ingress | Public CA certificate for domain | Expired cert, wrong SNI, broken chain |
| Internal ingress/backend | Private CA server cert or mTLS | Proxy skips upstream hostname verification |
| Service-to-service | Workload identity certificate | Overly broad CA trust, sidecar bypass, stale identity |
| Kubernetes ingress | TLS Secret or certificate controller integration | Unauthorized Secret read, renewal fails to reload |
| IoT/edge devices | Device identity certificate | No revocation/reprovisioning when device is lost |
| B2B APIs | Server + client certificates | Partner key rotation, trust onboarding, and AuthZ |
| Database connections | Server cert, sometimes client cert | App sets “encrypt=true” but skips server verification |
| Administrative APIs | mTLS or private PKI | Operator empowered to issue certs for wrong identities |

In Kubernetes, a **certificate Secret** may hold private keys. Secrets are not automatically fully secure: apply **RBAC, encryption at rest where applicable, auditing, and restricted pod/controller access**.

### 19.2. Identity Federation and Service Mesh

A service mesh can use workload identities such as a **URI SAN** with a defined trust domain, short-lived certificates, and automatic rotation. However:

- Workload trust domains may differ across clusters/tenants.
- Proper sidecar/agent configuration does not guarantee every flow traverses the mesh.
- AuthZ policies must map identity to destination/action.
- CA compromise or wrong trust bundles affect many services.
- Certificate expiration/rotation failures can cause widespread outages if the control plane breaks.

### 19.3. Cloud KMS and Managed CAs

Cloud services may manage CAs, private keys, or certificate issuance. Distinguish a **managed certificate service** (issuance/deployment) from **KMS** (key management/cryptographic operations), and check:

- Who can issue/revoke certificates?
- Where are private keys generated, stored, and exported?
- Which cloud IAM/roles can sign, rotate, delete, or change policies?
- Is there a complete audit trail?
- During a provider/region outage, do services hold valid certificates safely?
- On vendor migration, is there a plan to migrate trust anchors and secrets?

## 20. PKI vs. DNSSEC, RPKI, SSH CAs, and Other Trust Models

The term “PKI” is sometimes used broadly for public-key infrastructure, yet **not every signature-verification system is an X.509 tree like public Web PKI**.

| Mechanism | What It Typically Binds | How It Differs from X.509 TLS PKI |
| --- | --- | --- |
| **Web PKI/X.509** | Hostname/domain or appropriate identity to public key | Browser/OS trust stores, CA chain, TLS validation |
| **Private enterprise X.509 PKI** | Server, user, device, workload identities | Trust anchors managed and distributed by the organization |
| **DNSSEC** | Signed DNS RRsets and zone delegation chain | DNSKEY/DS/RRSIG records and separate trust anchors; does not replace TLS certs |
| **RPKI** | Authorized origin AS for an IP prefix in a ROA | IP/AS resource attestation and ROV; does not authenticate HTTPS hostnames |
| **SSH certificates** | SSH user/host identity per SSH CA format | Does not use X.509 certificates or browser trust stores by default |
| **OpenPGP** | User keys/identities under its own trust model | Not equivalent to PKIX chains |
| **WireGuard peer keys** | Configured peer public keys | No default CA hierarchy or X.509 leaf |
| **OAuth/OIDC tokens** | Identity/claims/permissions in signed tokens per IdP architecture | Signing keys differ in lifecycle and purpose from TLS certificates |

### 20.1. DNSSEC Does Not Replace TLS Certificates

DNSSEC helps resolvers verify signed DNS data along the DNS chain of trust, but **does not prove** the website at the returned IP holds the right TLS identity or a secure application. Conversely, an HTTPS certificate can authenticate an endpoint even if the DNS query passed through a non-DNSSEC resolver, subject to connection path assumptions and limits.

### 20.2. RPKI Does Not Replace Network Device PKI

RPKI Route Origin Validation evaluates the **origin AS** against ROAs; it does not authenticate administrator SSH sessions to a router or IKEv2 gateway certificates. Each model protects a **different trust target**.

## 21. Threat Modeling: Where Can PKI Be Broken?

PKI provides trustworthy identity evidence **when issuance, key protection, and verification are all sound**.

### 21.1. Risk Matrix

| Risk | Potential Impact | Defense |
| --- | --- | --- |
| Leaf private key compromise | Impersonation of a service/device under suitable conditions | HSM/TPM, least privilege, rotation, revocation |
| Intermediate CA key compromise | Unauthorized certificate issuance within that CA's scope | HSM, key ceremony, CA constraints, audit, incident response |
| Root CA key compromise | Widespread collapse of trust foundation | Offline/protected root, quorum, trust-reset plan |
| Abuse of RA/issuance policy | Validly signed certificates with wrong identities | Dual control, template review, IAM, audit |
| Rogue root injected into trust store | Client trusts certificates signed by that root | MDM baseline, integrity monitoring, RBAC |
| Client skips hostname verification | Encrypted connection to wrong server | Secure TLS defaults, static review, negative tests |
| Expired certificate | Service outage, EAP/VPN/API failures | Inventory, renewal automation, expiry alerts |
| Missing intermediate | Some clients fail path building | Chain deployment tests across trust stores |
| Revocation unavailable | Revoked certs go undetected or outage occurs | HA, CRL/OCSP policy, short-lived certs where suitable |
| CT detects unauthorized cert | Risk of improper domain issuance | Domain ownership review, provider escalation, revoke |
| Overly broad mTLS trust | Client signed by CA accesses wrong service | SAN/EKU mapping + AuthZ |
| Over-permissive automated CA | Arbitrary identity issuance at scale | Enrollment authorization and namespace ownership |
| Clock error | Certificates judged not-yet-valid or expired | Protected and monitored time synchronization |
| Plaintext after TLS termination | Exposure beyond the public TLS leg | Re-encryption/mTLS, network segmentation |

### 21.2. Defense in Depth

```mermaid
flowchart TD
    CA["Governance + CA/RA\nidentity issuance policy"]
    Key["Private key protection\nHSM/TPM/KMS"]
    Trust["Trust anchor distribution\nclient PKIX validation"]
    Channel["TLS / IPsec / EAP-TLS\npeer authentication"]
    Access["NAC / firewall / IAM\nresource authorization"]
    Monitor["Logs + CT + certificate inventory\nalerts + incident response"]
    CA --> Key --> Trust --> Channel --> Access --> Monitor
```

**A trusted CA alone does not make a network secure.** If an application omits AuthZ, data can still leak even when both sides complete mTLS properly. If routing or firewall rules are wrong, unintended connections may occur even with completely valid certificates.

## 22. Common Incident Scenarios and Diagnostics

### 22.1. Case A — Browser Reports Untrusted Certificate

**Symptom:** browser reports unknown issuer/unknown CA or certificate chain error when opening an internal app.

**Hypotheses:** internal root CA not installed on client; missing intermediate; server sends wrong chain; CA changed; or client uses a different trust store.

**Investigation:** identify the browser/process, hostname, actual certificate chain sent by the server, issuer, trust store, and timestamp. On managed devices, compare MDM/trust policy and CA inventory.

**Remediation:** deploy the right trust anchor via managed channels, fix the intermediate chain or certificate deployment. **Do not tell users to ignore warnings** and do not enable “trust all.”

### 22.2. Case B — Public HTTPS Works, Backend mTLS Fails

**Symptom:** client → WAF handshake succeeds, but WAF → backend returns 502 after enabling mTLS.

**Hypotheses:** WAF lacks a client certificate or private key; backend does not trust the client issuing CA; wrong EKU/SAN or identity mapping; WAF fails to verify the backend server.

**Investigation:** separate the two independent TLS sessions; inspect SNI/ALPN, SAN, trust store, `clientAuth` EKU, CertificateRequest requirement, audit logs, and firewall logs.

**Remediation:** fix certificate/trust/identity on the **failing leg**; do not downgrade the backend to plaintext HTTP to bypass the problem.

### 22.3. Case C — Mass 802.1X Wi-Fi Failures After RADIUS Cert Rotation

**Symptom:** many managed laptops fail to join Enterprise Wi-Fi while APs/switches remain healthy.

**Hypotheses:** new RADIUS certificate has an unexpected name, lacks intermediate or root trust; some clients have not received updated MDM profiles.

**Investigation:** compare the certificate from the EAP-TLS server, pinned RADIUS server names in client policy, trust anchors, RADIUS/NAC logs, client clocks, and recent changes.

**Remediation:** push updated certificate chains/profiles over trusted channels, pilot on a small device group, keep a safe enrollment path, and support controlled rollback. **Do not disable server certificate validation** across Wi-Fi.

### 22.4. Case D — Simultaneous Service Mesh Certificate Expiration

**Symptom:** many microservices start rejecting mTLS connections at the same time.

**Hypotheses:** certificate issuer/control plane stopped renewing, trust bundle rotation failed, node clocks drifted, or workload certificates failed to reload.

**Investigation:** NotAfter inventory, controller logs, CA health, actual certificates on service mesh proxies, trust roots per cluster, routing, and time sync.

**Remediation:** restore issuance/trust distribution, rotate in order, verify service-level connectivity. Do not spin up an arbitrary new CA without a trust migration plan.

### 22.5. Case E — Unscheduled Public Certificate Detected

**Symptom:** CT monitoring detects a new certificate for **api.example.net** from an issuer not listed in any change ticket.

**Competing hypotheses:** another team legitimately issued it without registering; a CDN provider manages certificates; or unauthorized issuance occurred.

**Investigation:** inspect certificate details/SAN, CA, timestamp, domain ownership, DNS/CA account logs, provider records, and release history. Conclude misissuance only with sufficient evidence.

**Remediation:** if confirmed unauthorized, coordinate with the issuer to revoke, remediate domain/account permissions, review potential usage of the certificate and identity controls, and enhance inventory/alerts. **CT detects an issuance record; it does not prove the certificate was used in an attack.**

## 23. Safe Commands to Inspect Certificates and Chains

Execute only against **endpoints/certificates you administer or are authorized to inspect**. These commands primarily **read/verify** and do not issue/revoke certificates, export private keys, or modify server configurations.

### 23.1. Inspecting Public Certificates of an HTTPS Endpoint

```bash
# TLS connect to an authorized endpoint; use SNI and verify hostname
openssl s_client -connect api.example.net:443 \
  -servername api.example.net \
  -verify_hostname api.example.net \
  -verify_return_error \
  -showcerts
```

Notes:

- The tool outputs the certificate chain **actually presented** by the endpoint; it does not prove backends behind a CDN/WAF use the same certificate.
- **`-verify_hostname`** and **`-verify_return_error`** enforce identity/chain checks according to OpenSSL version, trust store, and configured CAs.
- For **private PKI**, specify an approved CAfile/CApath rather than disabling verification.
- If the server fails due to a missing intermediate, fix the chain on the **server/gateway**, not by permanently trusting an unfamiliar leaf.

### 23.2. Inspecting an Issued Certificate

```bash
# View a public certificate in PEM format
openssl x509 -in server-cert.pem -noout -text

# Check validity dates
openssl x509 -in server-cert.pem -noout -dates

# Inspect serial/issuer/subject/SAN fields
openssl x509 -in server-cert.pem -noout -serial -issuer -subject -ext subjectAltName

# Print certificate fingerprint for inventory comparison
openssl x509 -in server-cert.pem -noout -fingerprint -sha256
```

A SHA-256 fingerprint identifies **exact certificate bytes/objects**, but does not indicate whether the certificate passes **path validation**, is unrevoked, or matches a hostname.

### 23.3. Inspecting an Organization-Managed CSR

```bash
# Inspect a certificate signing request (contains no private key)
openssl req -in server-request.csr -noout -text -verify
```

Verifying the CSR signature catches formatting/proof-of-possession issues, but **does not prove the requester is authorized for that SAN**. The RA/CA must verify request authorization.

### 23.4. Verifying a Chain Against an Approved CA

```bash
# Example: root-ca.pem is an organization-approved trust anchor,
# intermediates.pem holds the required intermediate(s),
# server-cert.pem is the leaf certificate under test.
openssl verify \
  -CAfile root-ca.pem \
  -untrusted intermediates.pem \
  -purpose sslserver \
  -verify_hostname api.example.net \
  server-cert.pem
```

Verification depends on the provided inputs and OpenSSL version capabilities. **Do not assume** one command covers revocation policies, CT, pinning, application logic, or the certificate live on the actual server.

### 23.5. Viewing an Internal CRL

```bash
# Read a PEM CRL belonging to an authorized system
openssl crl -in issuing-ca.crl.pem -noout -text
```

Do not conclude “certificate not in a local CRL” means certainly safe: the CRL may be stale, cached, from the wrong issuer, or incomplete per policy. Check update times and distribution source.

### 23.6. Java Truststore and Runtime Issues

A Java service may use its own truststore instead of the OS trust store. For an **organization-managed keystore**, inspect with:

```bash
# Tool included in the JDK; may prompt for keystore password:
keytool -list -v -keystore truststore.p12 -storetype PKCS12
```

**Never pass truststore or private key passwords in logged/recorded CLI flags**, especially publicly visible arguments. Prefer secure secret-prompt mechanisms supported by the environment.

### 23.7. Windows Certificate Store

In PowerShell on an authorized device:

```powershell
# List personal certificates for the current user (metadata)
Get-ChildItem Cert:\CurrentUser\My |
  Select-Object Subject, Issuer, NotBefore, NotAfter, Thumbprint

# List Root certificates in the machine store (metadata)
Get-ChildItem Cert:\LocalMachine\Root |
  Select-Object Subject, Issuer, Thumbprint
```

A long root list is not necessarily problematic; compare against an **organization-approved baseline** and add/remove trust through change management. Do not delete production roots or certificates merely due to an unfamiliar issuer name.

## 24. Operational Guide: Inventory, Monitoring, and Runbooks

### 24.1. Minimum Inventory

| Attribute | Example | Purpose |
| --- | --- | --- |
| Asset/service ID | API-PROD-001 | Ties certificate to a real asset |
| Certificate serial/fingerprint | SHA-256 fingerprint | Avoids confusing certs with the same subject |
| SAN/identity | api.example.net | Verifies issuance scope |
| Issuer/root/intermediate | Enterprise Issuing CA 02 | Tracks trust domain |
| EKU/KeyUsage | serverAuth/digitalSignature | Controls intended usage |
| Validity | NotBefore/NotAfter | Expiry alerting |
| Key storage | HSM/TPM/managed keystore | Evaluates key protection |
| Endpoint/termination | Public WAF, internal API, VPN gateway | Identifies where the cert is presented |
| Renewal owner | Platform SRE | Ownership and accountability |
| Revocation route | CRL/OCSP/policy | Response path on suspected compromise |
| Automation source | ACME/MDM/PKI controller | Audits issuance authority |
| Last verification | Timestamp + result | Evaluates actual live state |

### 24.2. Sample Monitoring Event (Synthetic Data)

```json
{
  "timestamp": "2026-11-28T03:00:00Z",
  "event_id": "pki-demo-001",
  "asset": "API-PROD-001",
  "hostname": "api.example.net",
  "certificate_fingerprint_sha256": "example-redacted",
  "issuer": "Enterprise Intermediate CA",
  "not_after": "2027-01-15T00:00:00Z",
  "chain_validation": "pass",
  "hostname_validation": "pass",
  "deployment_point": "edge-waf",
  "alert_reason": "scheduled_expiry_review",
  "owner": "Platform-SRE",
  "key_material_logged": false
}
```

This is an **illustrative schema**, not output from a specific PKI vendor. In real systems, clearly distinguish measured fields from inventory-derived fields and record **as of what timestamp** validation occurred.

### 24.3. Runbook When Certificate Deployment Causes an Outage

1. Identify the failing **service, hostname, client group, timestamp, and termination point**.
2. Check whether clients report **network, TLS handshake, CA trust, hostname, expired, EKU, or application** errors.
3. Capture the certificate/chain **actually sent by the endpoint**, not just the file in the secrets store.
4. Compare SAN, issuer, fingerprint, validity, chain, client trust store, and deployment logs.
5. Check which nodes/regions failed to reload or receive the new certificate.
6. Check the **edge → backend** leg and mTLS client identity separately if used.
7. If caused by a recent change, roll back the **exact certificate/trust/secret/policy** using an approved procedure.
8. Re-test valid clients and clients that must be rejected; never use **disable certificate verification** as a workaround.
9. Document timeline, root cause, blast radius, certificate paths, and related trust events.
10. Update automation, alerts, ownership, and checklists to prevent recurrence.

## 25. PKI Testing Matrix for Network Security

A test suite should include both **positive tests** and **negative tests**, rather than only proving things work when everything is valid.

| ID | Context | Authorized Test Condition | Expected Result |
| --- | --- | --- | --- |
| **T01** | HTTPS | Server presents valid leaf + intermediate | Client validates chain and SAN successfully |
| **T02** | HTTPS | Server omits required intermediate, client cannot auto-fetch | Clear chain error reported |
| **T03** | HTTPS | SAN does not match hostname | Client rejects identity |
| **T04** | HTTPS | Certificate expired in lab environment | Client does not proceed as valid cert |
| **T05** | HTTPS | Root CA absent from truststore | Client reports unknown CA/issuer |
| **T06** | HTTPS | Truststore contains approved root | Client connects validly without trust-all |
| **T07** | mTLS | Trusted client cert with proper identity/role | Handshake + resource authorization allow within scope |
| **T08** | mTLS | Client cert from another CA or invalid clientAuth policy | Rejected per trust/auth policy |
| **T09** | mTLS | Valid client cert lacking resource permission | Resource denied after authentication |
| **T10** | PKI issuance | CSR requests SAN outside ownership | RA/CA refuses issuance |
| **T11** | Issuing template | User lacks CA certificate issuance permission | Cannot self-issue CA:TRUE/keyCertSign |
| **T12** | Key protection | Operator lacks export permission for leaf/CA private key | Access control blocks export as designed |
| **T13** | Renewal | Cert automatically rotates before expiration | Endpoint serves new cert; app SLO maintained |
| **T14** | Rotation | Private key rotated after suspected exposure | New certificate uses new key; old sessions/credentials handled |
| **T15** | Revocation | Test certificate revoked | Client/gateway enforces status-checking policy |
| **T16** | Revocation outage | OCSP/CRL unreachable in lab | Fail-open/closed per approved policy, with alert |
| **T17** | 802.1X | Managed device has valid EAP-TLS cert | Authenticates right server, receives proper VLAN/role |
| **T18** | 802.1X | RADIUS server cert has wrong name/CA | Supplicant rejects without disabling verification |
| **T19** | VPN IKEv2 | Gateway has valid certificate/identity | Peer auth, IPsec, and policy succeed |
| **T20** | VPN IKEv2 | Gateway cert from valid CA but wrong peer identity | Rejected per policy |
| **T21** | WAF/backend | Public TLS valid but backend cert invalid | Gateway rejects backend leg and alerts |
| **T22** | Service mesh | Workload cert rotated | Continuous mTLS within SLO; trust bundle compatible |
| **T23** | CT monitoring | Lab/audit records new public cert for org-managed domain | Review/alert triggered without jumping to attack conclusion |
| **T24** | Client diversity | Java, browser, mobile, IoT use distinct trust stores | Trust/chain differences caught pre-deploy |
| **T25** | CA outage | Issuing CA unavailable | Unexpired certs continue per policy; issuance recovery plan exists |
| **T26** | Root rotation | Install new trust anchor before switching chain | Tested transition; legacy clients do not drop unexpectedly |
| **T27** | Policy rollback | An issuer/template change breaks issuance | Restore approved version while preserving identity checks |
| **T28** | Offboarding | Device/user access revoked | Certificate/session and NAC/AuthZ handled per lifecycle |

**Perform trust changes, revocations, root rotations, or fault simulations only in lab/staging or approved production scopes.** Never install unauthorized CAs on others' devices, impersonate real peers outside your authority, or request certificates for domains you do not own.

## 26. Common Misconceptions

| Misconception | Why It Is Wrong | Correct Understanding |
| --- | --- | --- |
| “PKI is just a CA server” | Ignores RA, policy, key stores, trust distribution, and audit | PKI is both technical **and governance** infrastructure |
| “Having a public key means the peer is trusted” | Lacks verified identity binding | Requires a certificate/trust chain or managed pinning |
| “Self-signed certificates are always trusted” | Self-signing does not create a client trust anchor | Trust must be configured/controlled |
| “Root CA should sign every service certificate” | Increases root key exposure risk | Use constrained issuing intermediates |
| “Certificates contain the private key” | Certificates normally hold the **public key**; private keys are managed separately | Protect private keys in keystores/HSMs |
| “If a CA signed it, any hostname is valid” | SAN/identity validation is independent of signature | Verify exact target name and purpose |
| “A valid certificate proves the app is bug-free” | PKI does not inspect code or authz | Secure coding and service authorization remain required |
| “mTLS grants full API access to the client” | mTLS authenticates the peer, not every action | Map identity to resource policy |
| “With an internal CA, every client trusts it automatically” | Java/containers/IoT have separate trust stores | Distribute/test across each runtime |
| “Certificates only need replacement upon expiration” | Late renewal causes outages; key compromise demands immediate rotation | Automate expiry and incident response |
| “Renewing a certificate rotates the private key” | Reissuance can reuse the same public key | Verify actual rekey behavior |
| “Revocation instantly kills all active sessions” | Caching, existing sessions, check policies, and network failures apply | Combine revoke, rotate, session termination, and ACLs |
| “OCSP good proves the user is authorized” | OCSP only reflects certificate status | Authorization is independent |
| “Missing OCSP stapling means TLS is broken” | Client/policy support varies | Review specific requirements and revocation design |
| “CT prevents all rogue certificate issuance” | CT provides transparency/audit, not automatic revocation | Monitor, investigate, and escalate to the issuer |
| “An HSM automatically makes a CA secure” | Misuse of signing privileges can still occur | RBAC, quorum, issuance policy, audit |
| “TLS at the WAF means the backend is always encrypted” | TLS termination splits the path into separate legs | Validate/re-encrypt each hop per policy |
| “EAP-TLS is secure using only a client cert” | Client must also verify a trusted server | Check RADIUS certificate and name policy |
| “Valid VPN peer cert means all subnets are allowed” | Tunnel auth does not replace routing/ACLs | Filter prefixes, zones, and service AuthZ |
| “DNSSEC/RPKI share HTTPS trust stores” | Goals and trust models differ | Understand separate trust anchors per protocol |

## 27. Secure PKI Deployment Checklist

- [ ] Maintain inventory of root CAs, intermediates, certificate templates/profiles, and owners.
- [ ] Maintain **CP/CPS** or certificate issuance policy documentation aligned with risk and scope.
- [ ] Distinguish root trust anchor, issuing CA, RA, relying party, and certificate repository.
- [ ] Protect the root key strictly; constrain issuing CA privileges and ensure recovery capability.
- [ ] Control permissions to **enroll, approve, modify templates, issue, revoke, export keys, and manage CAs**.
- [ ] Have CA/RA verify **ownership** of SAN/identity rather than trusting any CSR by default.
- [ ] Ensure certificate profiles define proper SAN, Basic Constraints, KU/EKU, validity, and algorithms.
- [ ] Generate/store private keys securely, keep them out of repos/logs/tickets, and plan rotation.
- [ ] Distinguish certificate bytes, certificate fingerprint, public key, and private key in inventory.
- [ ] Distribute trust stores across OS, browsers, Java, containers, VPN, IoT, and NAC clients.
- [ ] Never install a new root CA or disable hostname/chain verification without risk approval.
- [ ] Ensure certificate path validation checks signatures, chain, time, SAN, purpose, and revocation policy.
- [ ] Operate an **issuance → deploy → renew/rekey → revoke → retire** lifecycle with owners and logs.
- [ ] Restrict renewal automation privileges, secure its secrets, and include health checks and rollback.
- [ ] Monitor certificate expiry, unknown issuers, and chain failures before outages occur.
- [ ] Design CRL/OCSP/short-lived certificate policies to match SLAs and risk models.
- [ ] Plan root/intermediate rollover with parallel trust overlap and multi-client testing.
- [ ] For public Web PKI, monitor CT to detect unscheduled issuance where applicable.
- [ ] Verify TLS endpoints have accurate SANs, complete chains, proper SNI, and matching trust anchors.
- [ ] Validate each TLS leg across WAF/CDN/LB/backend; do not default backends to plaintext.
- [ ] Map mTLS client identities to **authorization**; do not trust every leaf from the same CA.
- [ ] Configure Wi-Fi EAP-TLS/NAC to validate both RADIUS server and client certificates without broad bypasses.
- [ ] Enforce proper peer identity, trust, and ACL/routing policies on VPN IKEv2 certificates.
- [ ] Maintain inventory, identity rotation, and secret access controls for cloud workloads/Kubernetes/IoT.
- [ ] Stream CA, HSM, RA, and certificate issuance changes to audit/SIEM.
- [ ] Run positive/negative tests for CA, SAN, expired, revoked, EKU, and trust store mismatches.
- [ ] Maintain incident runbooks for leaf key compromise, CA compromise, certificate expiry, and invalid chains.
- [ ] Record timestamp, service owner, impact, conclusion, and **actual evidence** post-remediation.
- [ ] Never treat PKI as a substitute for firewalls, DNS security, routing policy, or secure coding.

## 28. Summary

**Public Key Infrastructure** provides the **mechanism for establishing and maintaining trust in identities bound to public keys**. Core elements include **CA/RA governance, root and intermediate CAs, trust anchors, X.509 certificates, certificate path validation, private key protection, and full-lifecycle issuance–renewal–revocation management**. A CA-signed certificate is only one piece of authentication evidence: the client must still verify **chain, expected identity, validity, intended usage, and trust policy**, while the protocol must prove the peer holds the matching private key.

PKI underpins **HTTPS/TLS, mutual TLS, Wi-Fi 802.1X/EAP-TLS, IPsec/IKEv2 VPNs, service-to-service communication, cloud workloads, and device identities**. Yet **identity authentication is not authorization**: firewalls, NAC, routing segmentation, IAM, and application authorization must still enforce what each peer is allowed to do.

A well-operated PKI is measured not merely by “how many certificates were issued,” but by **issuing accurate identities, protecting keys, distributing trust properly, detecting/revoking incidents, renewing without outages, and proving untrusted peers are rejected**. Combined with other network defenses in **SECURITY_NETWORK_SECURITY**, PKI turns an encrypted connection into a **justified, bounded, and auditable trust relationship**.
