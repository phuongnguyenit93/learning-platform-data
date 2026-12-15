# Certificate Request and Issuance Workflow in Network PKI: From Keys and CSR to Secure Deployment

In the **PKI and Certificates for Networks** chapter of the **SECURITY_NETWORK_SECURITY** module, the **certificate request and issuance workflow** is the sequence of activities enabling a system to obtain a digital certificate aligned with its **identity, intended usage, trust policy, and key lifecycle**. Certificates are usually **X.509 certificates** used in TLS/HTTPS, VPNs, service-to-service mTLS, enterprise Wi-Fi authentication with EAP-TLS, network devices, or management connections.

Many incidents described as “TLS broken,” “VPN won't log in,” or “Wi-Fi warns untrusted certificate” actually originate in one of these stages: **key generation**, **CSR creation**, **request authorization**, **CA profile/signing selection**, **chain installation**, **trust store setup**, **renewal**, or **revocation**. Receiving a `.crt` file can never be treated as the end of certificate issuance.

This lesson aims to help you design a **self-service or approval-gated** workflow that retains auditability, least-privilege controls, and safe operations. It ties PKI into layered network defense: firewalls, VPN/ZTNA, IDS/IPS, DNS, Wi-Fi, network segmentation, and cloud infrastructure.

After this lesson, you will be able to:

- Distinguish **public key, private key, certificate, CSR, CA, RA, root CA, intermediate CA, and relying party**.
- Identify details requiring approval before issuance: **identity, DNS/IP names in SAN, key usage, extended key usage, validity period, and certificate profile**.
- Execute safe steps to **generate a keypair, create a CSR, inspect a CSR, verify ownership, and issue a certificate**.
- Explain **certificate chain, trust anchor, hostname verification, key matching**, and causes of TLS verification failures.
- Compare **manual, ACME, EST, SCEP**, and controlled enterprise network enrollment workflows.
- Build mechanisms for **expiry tracking, renewal/rekey, CA rotation, revocation, and private-key compromise response**.
- Analyze issuance logs and evidence, and run **positive/negative tests** before placing a certificate into production.

## 1. A Certificate Is a Bounded Attestation, Not a Generic “Security File”

### 1.1. Participating Entities

| Entity | Primary Role | What Not to Misunderstand |
| --- | --- | --- |
| **Subject / subscriber** | Identity or system described by the certificate and responsible for using it | A name in a certificate does not prove the endpoint runs securely |
| **Private key** | Secret used to sign/prove key possession or participate in key exchange per mechanism | Must never be placed in a CSR or sent to a CA just to get a leaf certificate |
| **Public key** | Corresponding public key bound by the certificate to an identity/metadata | Shareable publicly, but must be verified as belonging to the right certificate and system |
| **CSR (Certificate Signing Request)** | Certificate request, typically PKCS#10, containing the public key and proposed attributes | A CSR signed by the private key does not prove domain ownership or employment |
| **RA (Registration Authority)** | Performs/coordinates identity, authorization, and policy checks before CA issuance | The RA does not necessarily hold the CA signing key |
| **CA (Certificate Authority)** | Constructs and signs the certificate per approved profile and policy | The CA must not accept every SAN/EKU merely because it appears in the CSR |
| **Root CA** | Root of trust, typically with a self-signed certificate installed as a trust anchor | Any arbitrary self-signed certificate does not become trusted automatically |
| **Intermediate/issuing CA** | Authorized by a parent CA to sign certificates within a defined scope | Holds strong authority; protect its key and apply proper CA constraints |
| **Relying party** | Client/service deciding whether to trust the certificate when authenticating a peer | Valid signature is only one step; also check name, purpose, time, and trust policy |

**PKI (Public Key Infrastructure)** encompasses all people, processes, keys, systems, policies, and operations around issuing/verifying/revoking certificates—not merely CA software.

### 1.2. How Do a Certificate and a CSR Differ?

A CSR can be signed by the requester using the **private key corresponding to the enclosed public key**. Verifying the CSR signature detects tampering and can support **proof of possession** of the private key; it **does not validate external identity** such as domain ownership, employee status, or permission to obtain a production certificate.

A CA-signed certificate contains the **public key along with subject, issuer, validity, serial, extensions, and the CA's signature**. The relying party validates the chain and applicable conditions to decide whether to trust the certificate for a **specific purpose**.

~~~mermaid
flowchart LR
    S["System owner / requestor"] --> K["Generate keypair securely"]
    K --> Q["CSR: public key + proposed info"]
    Q --> R["RA / Policy engine: verify authorization"]
    R --> C["Issuing CA: issue and sign certificate"]
    C --> D["Return leaf cert + intermediate chain"]
    D --> E["Install on VPN/TLS/802.1X/service"]
    E --> T["Client checks chain + identity + usage"]
    T --> M["Monitor, renew, and revoke when needed"]
~~~

If an endpoint is expected to prove possession of the private key, the certificate must be paired with the **matching private key on that exact endpoint**. Simply copying a `.crt` file onto a server does not enable the server to complete a TLS handshake.

## 2. Define the Issuance Target Before Generating Keys

Before technical steps, answer: **who is the certificate for, where may it be used, and who will trust it?** A sound review process avoids overly broad or mispurposed certificates.

### 2.1. Categorizing Use Cases

| Use Case | Entity Using Certificate | Key Decisions |
| --- | --- | --- |
| **HTTPS / TLS server** | Reverse proxy, web server, VPN portal, API gateway | DNS/IP SAN, `serverAuth` EKU, client-trusted CA, TLS termination point |
| **Mutual TLS (mTLS)** | Server and/or service clients performing two-way auth | Server trust store, client certificate identity, `clientAuth` EKU, authorization mapping |
| **VPN client authentication** | Laptop/device or user identity via certificate | Issuing CA, `clientAuth`, user/device mapping, revocation, remote wipe, session policy |
| **Wi-Fi 802.1X/EAP-TLS** | Supplicant/client and EAP/RADIUS server per profile | Client cert/key, server certificate validation, EKU, mapping policy, device lifecycle |
| **Managed network devices** | Switch, router, firewall, controller, or NMS | Management-plane TLS, admin SANs, auto-renewal, device accountability |
| **Service mesh / cloud workloads** | Workload identity, sidecar, service-to-service TLS | Short-lived workload identity, key isolation, issuance API, rotation, trust domain |
| **Code/document signing** | Artifact/document signing systems | Profile and keyUsage/EKU differ from TLS server; never reuse a web-server cert |

**One certificate should not be reused across all needs** merely because it can be loaded onto multiple systems. Intended usage must match policy, profile, extensions, and relying-party validation.

### 2.2. Request Record

A ticket/enrollment record should contain:

~~~yaml
# Example business request, not a standard API across all CAs.
request_id: PKI-REQ-003
requested_by: "VPN Service Owner"
asset_id: "VPN-EDGE-01"
environment: "production"
use_case: "TLS server authentication"
requested_names:
  dns_san:
    - "vpn.example.test"
  ip_san: []
requested_profile: "internal-server-tls"
key_custody: "Generate on VPN endpoint or approved HSM"
key_algorithm_policy: "Organization-approved algorithm and strength"
desired_validity: "Within issuing CA policy"
approver: "Network Security Service Owner"
deployment_owner: "VPN Operations"
renewal_owner: "Certificate Automation / VPN Operations"
evidence_location: "Restricted PKI audit case"
~~~

**`example.test`** is a reserved domain for testing/documentation; this sample illustrates **private PKI**, not a request to a public CA for a publicly trusted certificate covering an unauthorized internal name.

When requesting a **publicly trusted certificate** for a real Internet name, comply with current CA/browser-ecosystem policies and requirements along with domain control validation. Internal workflows can add service approval, authorization, and asset checks.

### 2.3. Scope-Limitation Principles

- **Names:** request only the DNS/IP identities the asset is actually authorized to serve.
- **Purpose:** `serverAuth`, `clientAuth`, or corresponding profile; never issue a CA certificate to an ordinary endpoint.
- **Lifetime:** keep validity within policy bounds, balancing rotation and reliability.
- **Keys:** generate algorithms/lengths compliant with client and CA policy, keeping private keys in appropriate storage.
- **Owner:** every certificate needs an owning system, accountable person, and recovery path.
- **Environment:** separate test/staging/production; prevent lab root CAs from being trusted in production.

## 3. X.509 Fields You Must Understand Before Issuance

An X.509 certificate holds multiple attributes; checking the right fields determines **what it is trusted for**.

| Field / extension | Function | Impact of Mismatch |
| --- | --- | --- |
| **Subject** | Identity carried by certificate per profile rules | Wrong owner, wrong account mapping, or unsuitable metadata |
| **Issuer** | Issuing CA name | Untrusted CA or incomplete chain |
| **Serial Number** | Unique certificate ID within the issuing CA scope per rules | Difficult audit/revocation if mismanaged; serial is not a secret |
| **Not Before / Not After** | Validity window | Clock errors, not yet valid, or expired |
| **Subject Public Key Info (SPKI)** | Public key and algorithm/parameters | Key does not match deployed private key |
| **Signature Algorithm/Value** | CA signature over certificate content | Chain fails verification if signature or algorithm is rejected |
| **Subject Alternative Name (SAN)** | Identities such as DNS or `iPAddress` in extension form | Hostname verification fails even if Common Name looks right |
| **Key Usage (KU)** | Permitted key operations, e.g., `digitalSignature`, `keyEncipherment`, `keyCertSign` | Certificate unusable for handshake or grants unintended privileges |
| **Extended Key Usage (EKU)** | Application purposes, commonly `serverAuth`/`clientAuth` | Relying party rejects due to wrong purpose or policy |
| **Basic Constraints** | Distinguishes CA certificate from end-entity; may limit CA depth | End-entity granted unintended CA authority |
| **Subject/Authority Key Identifier** | Aids chain building and subject/issuer key identification | Hard to pick chains when multiple keys/CAs exist |
| **AIA / CRL Distribution Points** | Hints to fetch intermediates or check status | Clients cannot build chains/check revocation if endpoints fail |
| **Certificate Policies / Name Constraints** | Policy and scope constraints per CA configuration | Certificate used outside intended domain, tenant, or purpose |

### 3.1. SAN Matters More Than a “Nice-Looking” Common Name

For modern TLS server verification, the **DNS name/IP address must appear in SAN** as supported by clients and required by policy. Setting only **`CN=vpn.example.test`** with **no `dNSName` SAN** is not a sound request for a modern TLS server.

Example:

~~~text
Subject:
  CN = vpn.example.test

Subject Alternative Name:
  DNS:vpn.example.test
  DNS:remote.example.test
~~~

Connections by **IP literal** may require an **`iPAddress` SAN** rather than a DNS SAN containing an IP-like string. Do not add extra wildcards or environment names merely for convenience; every SAN expands the identities the certificate can represent.

**SNI** in TLS helps the server pick the right certificate when multiple names share one IP, yet **SNI does not replace hostname validation** at the client.

### 3.2. KU/EKU by Use Case

Typical profiles:

- **Server TLS:** end-entity certificate with **Basic Constraints `CA:FALSE`**, EKU **`serverAuth`** per policy, KU compatible with algorithms and TLS version.
- **mTLS client or EAP-TLS client:** EKU **`clientAuth`** and matching identity mapping; certificate may carry device/user identifiers instead of server DNS names.
- **CA certificate:** **Basic Constraints `CA:TRUE`**, KU may include **`keyCertSign`/`cRLSign`**, path length constraint where appropriate.

In modern TLS, **`digitalSignature`** matters across many cipher/key-exchange modes; do not copy an outdated KU/EKU template across all algorithms and protocols. The CA must issue using a **profile tested against target clients/relying parties**, not blindly copy extensions from an arbitrary CSR.

### 3.3. CA Signature and Trust

A certificate may have a **cryptographically valid signature** yet still be rejected because:

- The chain does not lead to a client-permitted trust anchor.
- The target name misses the SAN or the app requires a different identity.
- EKU/KU/constraints forbid the intended use.
- The certificate is expired, not yet valid, or affected by clock skew.
- The certificate/issuer is revoked under the client's validation policy.
- An authorized CA issued it **outside** name constraints or policy.

Conversely, an application disabling **certificate verification** may connect using an invalid certificate; that is a **trust-check bypass**, not a successful issuance or deployment.

## 4. Generating the Keypair: The Step Requiring Strictest Protection

**The private key should be generated and stored within a control boundary matching the asset using it.** Normally, the CA receives the CSR/public key and **never needs a leaf certificate's private key**. If a PKI offers centralized key generation, treat it as a sensitive key-custody and transfer process with dedicated controls.

### 4.1. Key Storage Options

| Where Key Is Generated/Held | Advantages | Risks and Requirements |
| --- | --- | --- |
| **HSM / TPM / secure element** | Reduces private key export risk; supports key provenance where available | Needs backup/HA, access policy, device admin; does not protect a compromised app |
| **OS-managed keystore** | Integrates with machine identity, service permissions, and hardware if present | Needs least privilege, patching, controlled backup |
| **Software key file** | Simple for labs and some services | Needs strict file permissions, encryption where suitable, restricted copying/backup, rotation |
| **Cloud managed CA/secret service** | Automates lifecycle, IAM, and audit depending on service | Assess trust boundaries, IAM roles, regions, key export policy, lock-in |

**An HSM is not an absolute guarantee.** If a compromised application can ask the HSM to sign arbitrarily without authorization, an attacker still abuses the key without extracting the private key bytes.

### 4.2. Algorithms and Key Policy

Common choices are **RSA** and **Elliptic Curve Cryptography (ECC)** with parameters aligned to standards and software support. Choose per **CA policy, security baseline, HSM capability, and client compatibility**, avoiding legacy algorithms or short keys by default.

Workflow should:

1. Generate keys using a **cryptographically secure random generator** in a trusted environment.
2. Avoid sharing one private key across multiple endpoints unless approved by design and risk assessment.
3. Protect with HSM/OS keystore or properly permissioned file storage.
4. Record **key ID, owner, generation location, purpose, and timestamp** in an access-controlled inventory.
5. Prohibit committing private keys, seeds, passphrases, or PFX files into repositories, tickets, chat, or public container images.
6. Provide recovery without **broadening key export privileges** excessively.

### 4.3. Example: Generating a Key and CSR with OpenSSL

Example for a **lab/private PKI environment** with **`vpn.example.test`**; run only on an authorized host. The command creates an **RSA private key requiring a passphrase** and a CSR; it does not issue a certificate:

~~~bash
# Run on an authorized host with OpenSSL supporting -addext.
# Never put private keys, passphrases, or sensitive CSRs into git.
umask 077

openssl req -new -newkey rsa:3072 \
  -keyout vpn.example.test.key \
  -out vpn.example.test.csr \
  -subj "/CN=vpn.example.test" \
  -addext "subjectAltName=DNS:vpn.example.test"

# Inspect CSR structure and requested attributes.
openssl req -in vpn.example.test.csr -noout -text

# Verify CSR signature (does not prove domain ownership).
openssl req -in vpn.example.test.csr -noout -verify
~~~

**Note:** OpenSSL will prompt for a private key passphrase per the command and version behavior. For services unable to supply interactive passphrases, consider **OS keystores, HSMs, or key management systems**; if unencrypted keys at rest are unavoidable, protect files/volumes, service identities, and backups carefully. Do not remove protection by embedding passphrases in shell history.

Output:

~~~text
vpn.example.test.key   # PRIVATE KEY: held only by authorized entity
vpn.example.test.csr   # CSR: submitted to approved enrollment/CA workflow
~~~

**The CSR contains no private key.** A validly signed CSR still requires RA/domain/device identity verification before CA issuance.

## 5. Checking the CSR Before Forwarding to RA/CA

A CSR should be checked across **cryptographic, structural, and business** dimensions.

### 5.1. Technical Checks

| Check | Question | Action on Failure |
| --- | --- | --- |
| **CSR signature** | Is the CSR intact and validly signed for its enclosed public key? | Reject; regenerate CSR on endpoint |
| **Public key algorithm/strength** | Does it satisfy algorithm and key-size policy? | Require new keypair generation |
| **Requested SAN** | Are all DNS/IPs necessary and within the requestor's authority? | Strip unauthorized names or reject |
| **Subject/identity** | Does system, user, or device name match managed records? | Re-verify with owner/inventory |
| **Requested extensions** | Does it request `CA:TRUE`, `keyCertSign`, or overly broad EKU? | Do not issue invalid request; enforce safe profile |
| **CSR duplication** | Is the key/name duplicated or are requests anomalous? | Cross-check ticket, frequency, key lifecycle |
| **Request origin** | Who sent it, from which device/automation identity, in which env? | Verify authorization before approval |

**The CA determines final certificate content.** SAN, KU, EKU, and validity in a CSR (if requested) **are not mandatory orders the CA must obey**. The issuance profile must override or reject non-compliant extensions.

### 5.2. Confirming CSR and Key Belong to the Same Endpoint

Once issued, you can compare the **public key** of the CSR, certificate, and private key on the authorized endpoint to avoid deploying a mismatched pair. You do not need to export the private key to pass to reviewers.

~~~bash
# Compare the SHA-256 fingerprint of the public key in the CSR.
openssl req -in vpn.example.test.csr -pubkey -noout |
  openssl pkey -pubin -outform DER |
  openssl dgst -sha256

# After issuance, compare the public key fingerprint of the leaf certificate.
openssl x509 -in vpn.example.test.crt -pubkey -noout |
  openssl pkey -pubin -outform DER |
  openssl dgst -sha256
~~~

If the **SPKI/public key** fingerprints differ, the issued certificate does not match the keypair represented by the original CSR, or the wrong file is in use. This comparison is a **key-matching check** and does not replace identity or CA policy validation.

## 6. RA: Verifying the Requester and Authority Over the Identity

The **Registration Authority (RA)** may be a PKI operations team, helpdesk/IAM approval workflow, or an **automated policy engine**. Its goal is ensuring **the requesting person/device/workload is authorized to receive a certificate for the proposed identity**.

### 6.1. How Public and Internal Certificates Differ

| Case | What Must Be Verified? | Typical Evidence |
| --- | --- | --- |
| **Publicly trusted TLS server certificate** | Domain control per CA/ecosystem-accepted methods and policies | Domain control validation per CA, CAA where applicable, audit |
| **Internal HTTPS/VPN server** | Does the system owner hold authority over the DNS/service name and asset? | CMDB, DNS zone owner, service approval, automated workload identity |
| **EAP-TLS device certificate** | Is the device managed and eligible for the identity? | MDM enrollment, device attestation if available, inventory, issuance policy |
| **User certificate** | Is employee/contractor identity active with proper permissions and recovery? | IAM/HR identity, MFA/approval, role assignment |
| **mTLS workload certificate** | Which workload/service account/namespace/cluster may hold which identity? | Workload attestation, trusted orchestrator, short-lived enrollment token |

**Proving domain control** does not mean the requester is authorized to deploy certificates for an organization's production system. An internal CA may require **both DNS/domain verification and service-owner approval**.

### 6.2. Example Authorization Check for a VPN Gateway

Suppose a ticket requests a certificate for **`vpn.example.test`**:

1. Confirm gateway **VPN-EDGE-01** is still managed and uses that FQDN.
2. Verify the name resides in an organization-managed **private DNS zone**, not confused between test and production views.
3. Verify the requestor/automation account is authorized to request certificates for that asset.
4. Check that the CSR carries **only the approved SAN**, without adding `admin.example.test` or a broad wildcard.
5. Ensure the profile is **server TLS end-entity** with no CA signing rights.
6. Record approval, asset record, and validation results prior to issuance.

With policy-as-code, maintain explicit bindings between **requestor identity → asset/workload → allowed SANs → issuing profile**, rather than an API token able to request any name.

### 6.3. Domain Validation in ACME

**ACME (Automatic Certificate Management Environment)** automates proving domain control via **challenges** accepted by the CA/ACME server, such as:

- **HTTP-01:** proves control of an HTTP endpoint for the domain via the protocol's challenge response.
- **DNS-01:** publishes a specific DNS challenge record, commonly useful for wildcards and non-HTTP-exposed environments.
- **TLS-ALPN-01:** proves control via TLS ALPN and matching challenge data on a controlled endpoint.

No single challenge fits every certificate type. **Permitted mechanisms, supported identifiers, and issuance rules** are governed by the CA/ACME server. A DNS API token capable of editing an entire zone poses high risk: scope permissions tightly to zones/records where possible and protect issuance secrets.

For public certificates, evaluate **DNS CAA** where applied to restrict which CAs may issue for the domain; CAA is a DNS policy layer, **not user authentication**, and does not replace domain-control verification.

## 7. CA Review, Signing, and Issuance

### 7.1. What Does the Issuing CA Do?

After issuance conditions are met, the CA:

1. Receives the **CSR/public key and RA/authorization result**.
2. Selects the **certificate profile**: approved subject/SAN, KU, EKU, basic constraints, validity, policies, and required extensions.
3. Confirms **key algorithm/strength and format** compliance.
4. Assigns a valid, unique **serial number** within the CA's scope per rules.
5. Assembles the certificate with **issuer, validity, public key**, and extensions.
6. Uses the protected **CA private key** to sign the certificate.
7. Stores the **issuance audit record**, request/approval correlation, and issuance state.
8. Returns the **leaf certificate and required chain/intermediates** to the requestor or deployment automation.

In production, issuing CAs require **restricted privileges and per-issuance auditing**. A template allowing requesters to supply arbitrary SANs or powerful EKUs lets low-privilege actors obtain certificates for privileged names/identities.

### 7.2. Root, Intermediate, and End-Entity

~~~mermaid
flowchart TD
    ROOT["Root CA / trust anchor\nstrictly protected private key"] --> INT["Issuing Intermediate CA\nCA:TRUE, keyCertSign"]
    INT --> L1["TLS Server Certificate\nCA:FALSE, serverAuth"]
    INT --> L2["VPN / Device Certificate\nCA:FALSE, clientAuth if applicable"]
    INT --> L3["mTLS Workload Certificate\nCA:FALSE, usage per service policy"]
    L1 --> CL["TLS client checks chain and SAN"]
    L2 --> AUTH["VPN/RADIUS checks chain and identity"]
    L3 --> MTLS["Service checks chain and workload identity"]
~~~

The **root key** is operated under strict controls, often offline for rare signing events, while issuing/intermediate CAs handle daily policy-governed issuance. This limits impact if an issuing CA fails or must be revoked.

Avoid using the **root CA private key directly to sign large numbers of leaf certificates** when governance, isolation, and per-issuer revocation are required.

### 7.3. Different Trust Profiles

- **Public TLS:** relying parties trust only CAs present in browser/OS trust stores per policy. An organization's private CA is not automatically trusted by browsers worldwide.
- **Private PKI:** the organization distributes root/intermediate trust anchors to target entities, such as managed laptops, VPN gateways, RADIUS, or service meshes.
- **Cross-signing or multiple chains:** multiple paths to different trust anchors may exist; check chain compatibility for the target client fleet.

**Never install the organization's root CA on systems/devices that do not need it.** A widely trusted root widens blast radius if CA policy or keys are compromised.

### 7.4. Certificate Transparency and Privacy

In **publicly trusted TLS**, many certificates must comply with **Certificate Transparency (CT)** rules set by root/browser programs. CT helps detect unintended issuance, though it **does not prevent issuance** or replace domain authorization.

For **private PKI**, do not submit internal hostnames or corporate certificates to public CT logs by default. Review CA policy, hostname leakage via SANs, and observability goals before choosing an issuance service.

## 8. Certificate Handoff: More Than Mailing a `.crt` File

Minimum issuance outputs typically include:

~~~text
Leaf certificate   -> identity and public key for vpn.example.test
Intermediate chain -> issuing CA certificate(s) needed by clients to build chain
Private key        -> stays securely on endpoint; NOT sent from CA
Root trust anchor  -> resides in relying party's trust store per policy
~~~

**The Root CA certificate does not always need to be sent in the TLS handshake.** Servers normally send the leaf and required intermediates while clients rely on roots in their trust store. Misconfigured chains can cause some clients to fail even while certificates remain unexpired.

### 8.1. Common Formats

| Format/Extension | Typical Contents | Caution |
| --- | --- | --- |
| **PEM (.pem, .crt, .cer)** | Base64 data labeled `BEGIN CERTIFICATE` or `BEGIN PRIVATE KEY` | File extension alone does not reveal contents; inspect headers |
| **DER (.der, .cer)** | ASN.1 binary encoding of cert/key | Must know data type to parse properly |
| **PKCS#7 (.p7b, .p7c)** | Can carry certificates/chain; typically does not hold private keys in common use | Does not replace the server's private key file |
| **PKCS#12 (.p12, .pfx)** | Container holding private key, certificate, and chain, usually password-protected | Treat as a **highly sensitive secret**; never upload to tickets/chat |
| **JKS/PKCS#12 keystore** | Trust/private-key store for Java apps or other services | Distinguish **keystore (private key)** from **truststore (trusted CAs)** |

**File extensions are not authoritative.** A `.pem` file can contain a leaf, intermediate, or private key; never publish an entire file assuming `.pem` means public certificate.

### 8.2. Installing the Right Artifacts in the Right Places

- **TLS server:** configure leaf + intermediate chain plus matching private key; restrict key readability.
- **TLS client:** use the proper CA trust store and verify SAN/hostname, KU/EKU, and protocol policy.
- **mTLS server:** besides server cert, configure trust store/policy for **client certificates** and identity-to-authorization mapping.
- **VPN gateway:** server certificate for TLS/IKE per solution; client certificates on laptops/devices; bind certificate identity to user/device and revocation policy.
- **Enterprise Wi-Fi:** client must verify the EAP/RADIUS server certificate; EAP-TLS also requires a valid client cert/key when required by profile.
- **Proxy/load balancer:** identify exact TLS termination and backend TLS points; whichever point terminates TLS holds the leaf + private key.

**Successfully issuing a certificate does not create a secure encrypted channel.** You still need proper protocols, ciphers, hostname validation, root trust, TLS termination design, and network/app access controls.

## 9. Trust Chain and Post-Issuance Verification

A certificate is not trusted merely because its internal signature is “valid.” The relying party must construct and verify a **certification path** from the leaf through appropriate issuers to an **accepted trust anchor**, alongside identity and purpose checks.

### 9.1. End-to-End Verification Checklist

1. **Cryptographic signatures:** each link in the chain verifies under its issuer's public key.
2. **Trust anchor:** the chain terminates at a root/trust anchor the application actually trusts.
3. **Validity:** all involved certificates are within validity bounds per policy.
4. **SAN/identity:** DNS/IP name or user/device identity matches the peer the client intends to reach.
5. **KU/EKU:** the certificate is permitted for the corresponding server/client/CA purpose.
6. **Constraints/path:** Basic Constraints, `keyCertSign`, name constraints/path length, and policies are honored.
7. **Revocation policy:** status checked per client capability, CA, and system policy.
8. **Key possession:** endpoint actually holds and uses the private key matching the leaf.
9. **Protocol configuration:** approved TLS/IKE/EAP version/ciphers, SNI, and correct certificate selected.
10. **App authorization:** mTLS identity or VPN user certificate maps strictly to required privileges.

### 9.2. Offline Verification with OpenSSL

Run these on **authorized files** after receiving the certificate:

~~~bash
# Inspect subject/issuer/serial, validity, and extensions of the leaf.
openssl x509 -in vpn.example.test.crt -noout -text

# Verify chain against root trust anchor and CA-provided intermediate.
# Filenames are illustrative; no CA private key is used here.
openssl verify -purpose sslserver \
  -CAfile internal-root.pem \
  -untrusted issuing-intermediate.pem \
  vpn.example.test.crt

# Check validity start/end dates.
openssl x509 -in vpn.example.test.crt -noout -dates
~~~

Passing verification on a test machine **does not mean every client will succeed**: trust stores, algorithms, revocation policies, extension support, and connection hostnames can differ per client. Furthermore, **`openssl verify`** primarily checks chain/purpose; testing a live TLS endpoint requires verifying **hostname/IP and protocol** with appropriate tools.

### 9.3. Testing the Live Server Handshake

~~~bash
# Test only authorized endpoints.
# Replace hostname and CAfile with real environment values.
openssl s_client \
  -connect vpn.example.test:443 \
  -servername vpn.example.test \
  -showcerts \
  -verify_return_error \
  -verify_hostname vpn.example.test \
  -CAfile internal-root.pem
~~~

Here **`-servername`** sends the SNI, while **`-verify_hostname`** enforces certificate name matching. For lab tests using internal DNS domains, the test host must resolve/route to the target endpoint. Check:

- Is the server sending the **leaf matching the FQDN** or a default virtual-host certificate?
- Are **required intermediates** sent, and does client root trust match?
- Do validity, EKU/`serverAuth`, hostname verification, and revocation policy pass?
- Does the server support policy-approved protocols/ciphers?
- Behind a multi-node load balancer, is one node still serving an old certificate?

Never disable certificate checks to turn a test “green.” That hides broken chains, endpoint spoofing, or CA misuse.

## 10. Automated Issuance: ACME, SCEP, EST, and Device Management Systems

Automation is highly valuable when hundreds of certificates require **issuance, deployment, renewal, and revocation**. Yet automation must be scoped by **identity and policy**, preventing a single token from requesting certificates across the entire enterprise.

| Mechanism | Common Pattern | Core Security Conditions |
| --- | --- | --- |
| **ACME** | Web/API/TLS certificate enrollment and renewal via ACME-capable CA | Account keys, domain authorization, challenge credentials, rate/issuance policy |
| **EST (Enrollment over Secure Transport)** | Device/enterprise enrollment over a TLS channel and workflow | Bootstrap trust, client authentication, authorization mapping, re-enrollment |
| **SCEP (Simple Certificate Enrollment Protocol)** | Device/network appliance/MDM issuance per platform | Enrollment authorization/challenge, secret/RA protection, validation, protocol support |
| **CMP/CMC and internal CA APIs** | Complex enterprise PKI with registration, issuance, renewal | Authentication, policy engine, audit, access control, client support |
| **MDM/Identity workload controllers** | Automated certificate issuance tied to device/workload identity | Attestation/registration, revocation lifecycle, group policy, name restrictions |

**Never choose a protocol purely for ease of setup.** Using SCEP does not automatically enforce SAN authorization; a misconfigured internal ACME server can still issue arbitrary certificates. Always verify *who can request what*.

### 10.1. Conceptual ACME Lifecycle

~~~mermaid
sequenceDiagram
    participant A as ACME Client / Service
    participant P as Policy/RA
    participant CA as ACME-enabled CA
    participant D as DNS/HTTP Challenge Endpoint
    A->>CA: Register account and place order for identifier
    CA-->>A: Authorization/challenge
    A->>D: Publish authorized proof
    CA->>D: Verify challenge
    CA->>P: Evaluate relevant policy/authorization
    P-->>CA: Approval result per config
    A->>CA: Finalize order with CSR
    CA-->>A: Certificate + chain
    A->>A: Install and verify service
    A->>A: Monitor expiry and schedule renewal
~~~

This diagram **combines RA governance with ACME**, not a mandatory message sequence for every ACME server. In real deployments, policy evaluation can occur at different steps without a separate RA box.

### 10.2. Automation Must Include Scope Limits

- Issue distinct **enrollment identities** per service group, environment, or namespace.
- Constrain requested **SAN patterns, profiles, key types, EKUs, validity, and quotas**.
- Do not hand zone-wide DNS API tokens to every workload.
- Record **audit correlation** tying request, person/agent, challenge, CSR fingerprint, and issued serial.
- Protect **account keys, challenge secrets, and API tokens**; rotate on compromise or owner change.
- Implement **backoff, retry, and HA** without creating infinite loops that trigger rate limits or flood the CA.
- When an agent fails or loses access, only its associated certificates should be affected; avoid cluster-wide “super-tokens.”

## 11. Zero/Low-Downtime Certificate Renewal and Rotation

Certificates expire. The goal of **renewal** is not just generating a new certificate, but **deploying it to the right endpoints, preserving key custody, verifying handshakes, and avoiding business disruptions**.

### 11.1. Renewal vs. Reissue vs. Rekey

| Concept | Practical Meaning | When to Consider |
| --- | --- | --- |
| **Renewal** | Issuing a new certificate to continue an approved identity per CA workflow | Approaching expiry, normally automated |
| **Reissue / replacement** | Issuing a replacement cert due to name, profile, or data changes | Adding/removing SANs, fixing EKU, or changing CA |
| **Rekey** | Generating a new keypair and obtaining a new certificate for the new public key | Per key rotation policy, suspected key exposure, HSM migration |
| **CA/key rollover** | Transitioning to a new issuing CA or CA key; may change chain/trust | CA expiry, algorithm upgrade, compromise, PKI migration |

CA UI terminology varies. **Never assume “renew” generates a new keypair**: verify the actual workflow and policy. When a private key **has been or may have been compromised**, reusing the old key is inappropriate; perform **rekey and revoke** per incident response.

### 11.2. Zero/Low-Downtime Workflow

1. Inventory all **endpoints/nodes/regions** using the current certificate.
2. Generate a **new CSR/key** if rekey policy requires; keep private keys within proper boundaries.
3. Verify **request authorization and contents**; CA issues the new certificate.
4. Check chain, SAN, KU/EKU, and key match **before deployment**.
5. Deploy in controlled fashion: **canary/pilot one node**, test TLS handshake and app behavior.
6. Roll out to remaining nodes using graceful reload/rolling restart per service capabilities.
7. Verify **all VIPs, SNIs, backends, regions, and client platforms** no longer unexpectedly serve the old cert.
8. Update inventory, expiry alerts, and ticket; schedule retirement/revocation of the old certificate.
9. Maintain a rollback plan, but **never roll back to a compromised private key**.

### 11.3. What Should Automated Renewal Monitor?

Useful metrics include **days-to-expiry, renewal attempt success rate, issuance rejection reasons, deployment propagation lag, count of nodes serving old serials, key rotation coverage, chain verification errors, and certificate-related outages**. Do not stop at “CA reported issue success” while the production load balancer still serves the old certificate.

## 12. Revocation: Unexpired Certificates Can Become Untrusted

**Certificate revocation** prevents verifiers from continuing to accept a certificate before its expiration date—such as upon **private key compromise, invalid identity, lost device, or misissuance**.

### 12.1. CRL, OCSP, and Practical Limits

| Mechanism | Idea | Considerations |
| --- | --- | --- |
| **CRL (Certificate Revocation List)** | CA publishes list of revoked serials on a schedule | Clients must fetch/read CRL and handle unreachable endpoints |
| **OCSP** | Client/responder exchanges status for specific certificates on demand | Caching, responder availability, client policy, privacy, failure mode |
| **OCSP stapling** | TLS server attaches signed OCSP response in handshake | Availability/support depends on TLS stack and client |
| **Short-lived certificates** | Shortens remaining lifespan of unsuitable certificates | Requires reliable automation; does not replace immediate containment for all cases |
| **Gateway/MDM/IdP policy** | Blocks specific identity/serial/key at enforcement points | Useful supplement when revocation checks are inconsistent or immediate disconnect is needed |

**Revocation does not guarantee immediate awareness across all clients**: some clients cache status, others handle timeouts differently, and established connections may persist per session rules. Upon private key compromise, combine **revoke + terminate sessions + replace key + verify each enforcement point**.

### 12.2. Private Key Compromise Workflow

1. Identify **certificate serial, issuer, public key fingerprint, SAN/identity, and deployment locations**.
2. Prioritize isolating key usage at **VPN/TLS/mTLS/802.1X gateways or services** according to risk.
3. Request CA **revocation of the affected certificate**, log reason/audit, and confirm CRL/OCSP/trust policies update as designed.
4. Generate a **new keypair on a trusted endpoint or HSM**, and request a new certificate with re-verified authorization.
5. Deploy the new certificate/key and verify handshake/identity matching.
6. Terminate or restrict **old sessions** if continued access poses risk.
7. Investigate the exposure source: repository, backup, ticket, compromised host, or over-privileged pipeline.
8. Check wherever else the same key was used and implement **preventive controls**.

If an **issuing CA key** is compromised, the blast radius is **far broader** than a leaf key; trigger the CA compromise runbook, evaluate trust anchors/issuance, and prepare bulk reissuance. Do not treat a CA key compromise like a single-leaf revocation.

## 13. Threat Model of the Request and Issuance Workflow

Certificate issuance is an **identity-granting system**: anyone controlling verification or signing steps can cause harm without compromising the application server itself.

| Threat | Attack Vector or Mistake | Appropriate Control |
| --- | --- | --- |
| **CSR proposes unauthorized SAN** | Requestor asks for another system's name or overly broad wildcard | RA checks asset/name authorization, pattern allowlists, approvals |
| **Over-permissive template** | End-entity issued `CA:TRUE`, arbitrary `clientAuth`/`serverAuth`, or wrong policy mapping | Fixed profiles, least-privilege templates, CA change audits |
| **CA private key compromise** | CA signing key exported or signing API abused | HSM, dual control where needed, root/issuing CA separation, audit/backup security |
| **Leaf private key exposure** | `.key`/PFX exposed via repo, image, backup, or CI logs | Non-exportable where feasible, secret scanning, OS permissions, rotation/revocation |
| **Over-broad enrollment token** | Automation account can request certs for any domain/tenant | RBAC/ABAC, SAN/profile restrictions, TTL/quotas, per-workload identity |
| **Domain validation takeover** | DNS/HTTP challenge or registrar/DNS account hijacked | MFA, least-privilege DNS API, ownership monitoring, change audit |
| **Certificate issued with wrong chain** | Clients lack matching intermediate/trust anchor | Cross-platform chain tests, CA inventory, staged rollout |
| **Clients skip name/chain checks** | “Trust all” or disabled cert validation for convenience | Code review, TLS policy, negative tests, alerts |
| **Ineffective revocation** | CRL/OCSP unreachable, long cache, or fail-open client | Monitor revocation paths, short-lived strategy where suitable, session termination |
| **Renewal failure** | ACME token lost permissions, CA outage, job error, cert expired | Renewal SLOs, expiry alerts, HA, failover/runbooks |
| **Public CT leaks sensitive names** | Using public CA for internal-only private service names | Private PKI for internal names, data minimization, policy review |
| **Improper trust anchor distribution** | Uncontrolled root CA installed on clients or added to broad truststore | Trust store management, approved root inventory, change audit |

### 13.1. Signals Warranting Priority Monitoring

A CA system should alert on:

- New certificates for **previously unapproved SANs**, wildcards, or critical administrative names.
- Requests from **unfamiliar enrollment identities**, cross-environment requests, or issuance spikes.
- **Template/profile changes** altering requester privileges, KU/EKU, Basic Constraints, validity, or approval rules.
- Changes to **CA trust anchors**, issuing CAs, CRL/OCSP endpoints, or DNS challenge credentials.
- Certificates issued for a key already used across multiple assets against policy.
- **Unusual revocations** or repeated renewal failures near expiration.
- Nodes continuing to serve **old certificate serials** post-deployment.

These are signals for investigation, not automatic proof of an attack. Correlate with tickets/change windows, owners, workload lifecycles, and cloud/MDM events.

## 14. Case Study: Issuing a New Certificate for an Internal VPN Gateway

### 14.1. Illustrative Scenario

An organization runs a **VPN gateway** at **`vpn.example.test`** for managed employee devices. The gateway uses **private PKI**, and clients are MDM-managed with the enterprise trust anchor. The TLS server certificate nears expiration and the network team wants to replace it **without disrupting remote access**.

This is a training model, **not guidance for a public CA to issue certificates for `.test`**.

### 14.2. Stages with Owners and Evidence

| Stage | Responsible Party/Function | Evidence to Retain |
| --- | --- | --- |
| **1. Request** | VPN service owner | Ticket PKI-REQ-003; asset VPN-EDGE-01, FQDN, profile, scope |
| **2. Authorization** | RA/Network Security | Name and device management check, SAN/EKU approval |
| **3. Key generation** | VPN ops/HSM automation | Key ID/attestation if any, CSR fingerprint; no private key export |
| **4. CSR validation** | PKI policy engine | CSR signature, algorithm, SAN, and requested extensions |
| **5. Certificate issuance** | Issuing CA | Serial, issuer, validity, profile, signing audit, chain |
| **6. Staged deployment** | VPN ops | Canary node, key match, chain, SNI, and handshake |
| **7. End-to-end validation** | Security/Helpdesk | Client trust tests, MFA/VPN connectivity, app/DNS access |
| **8. Rollout** | VPN ops | Per-gateway/node results, reload timestamps, actual served serials |
| **9. Retirement** | PKI/Asset owner | Updated inventory, old cert retired/revoked per policy |
| **10. Monitoring** | SOC/PKI operations | Expiry alerts, validation errors, unexpected issuance |

### 14.3. Failure Scenarios to Anticipate

1. **Valid CSR yet wrong SAN issued:** clients connect to `vpn.example.test` while leaf only has CN and lacks matching SAN → hostname verification fails.
2. **Intermediate missing on gateway:** clients with cached intermediates still connect while others report unknown issuer → fix served chain.
3. **Key mismatch:** certificate issued for public key A while gateway holds private key B → handshake fails to complete.
4. **Missing trust anchor on newly enrolled devices:** newly enrolled laptops lack the enterprise root → fix trust distribution, never disable validation.
5. **Partial node deployment:** load balancer sends some clients to an old-cert node → intermittent per-node failures.
6. **Premature revocation of old cert before full rollout:** a node still serving the old cert fails → disrupts a subset of users.
7. **Renewal succeeds yet app mapping fails:** TLS passes while VPN authentication/authorization fails → inspect IAM and policy layers separately.

### 14.4. Technical Handoff Sample

~~~yaml
case_id: PKI-REQ-003
service: "Internal remote-access VPN"
subject_identity: "vpn.example.test"
profile: "internal-server-tls"
request:
  requester: "VPN Operations"
  approved_by: "PKI Registration Authority"
  csr_fingerprint: "Stored in restricted issuance record"
issued_certificate:
  issuer: "Approved issuing CA"
  serial: "Recorded by CA"
  dns_san: ["vpn.example.test"]
  usage: "TLS server authentication"
  key_custody: "On approved VPN endpoint / HSM"
  chain: "Leaf + approved intermediate(s)"
validation:
  - "Certificate public key matches requested CSR key"
  - "Correct SAN and serverAuth profile"
  - "Chain validates from managed VPN clients"
  - "Both primary and backup gateways serve expected leaf"
  - "VPN authentication, MFA and app connectivity pass"
  - "Certificate expiry alert and renewal owner registered"
rollback:
  allowed: "Only if previous key/certificate are not compromised"
  owner: "VPN Service Owner"
~~~

Never include **private keys, passwords, PFX files, CA API tokens, or MFA codes** in report/ticket fields.

## 15. Another Case: Client Certificates for VPN and Wi-Fi EAP-TLS

Issuing **client certificates** differs from server TLS: the certified identity is usually a **user/device/workload**, not necessarily a service DNS FQDN.

### 15.1. Device Enrollment

A typical workflow:

~~~mermaid
sequenceDiagram
    participant D as Managed device / supplicant
    participant M as MDM / Enrollment service
    participant R as RA / Policy engine
    participant CA as Issuing CA
    participant V as VPN gateway / RADIUS
    D->>M: Device enrolls under management, proves required state
    M->>R: Request client certificate identity and profile
    R-->>M: Authorization combining device/user identity
    D->>D: Generate keypair in appropriate keystore
    D->>CA: CSR via controlled enrollment channel
    CA-->>D: Client certificate + chain
    D->>V: Authenticate with certificate when using service
    V->>V: Verify chain, clientAuth, revocation, and identity mapping
~~~

This diagram is a **responsibility model** and does not require MDM or devices to talk directly to the CA in all SCEP/EST setups. Some systems use an RA/proxy to submit requests on behalf of devices under management. The core requirement is that **keys, identity, and authorization align**.

### 15.2. What Happens When a Device Is Lost?

When a laptop is lost or retired from inventory:

- Identify the **certificate serial/key ID and device identity** bound to that device.
- **Revoke or reject** the old certificate at the CA/gateway/IdP policy per design.
- Terminate active **VPN sessions** and related app sessions if risk requires.
- Issue a new certificate **only on a verified trusted device**; never copy the old private key.
- Update MDM/asset inventory and verify device posture/role before restoring access.

**Do not confuse client certificates with device authorization.** The CA attests identity within its scope, while the VPN/RADIUS server still decides **which networks** that client may enter at access time.

## 16. Observability and Auditing of the Issuance Workflow

A PKI platform can issue thousands of certificates successfully yet fail incident investigations if it lacks **request-to-certificate traceability**.

| Evidence | Fields to Capture | Benefit |
| --- | --- | --- |
| **Request/ticket** | Request ID, requester, owner, asset, environment, timestamp | Traces why the certificate was requested |
| **Identity/RA check** | Verified identity, SAN/device authority, approver | Proves authorization preceded issuance |
| **CSR record** | CSR digest, public key fingerprint, requested SAN, algorithm | Detects CSR tampering or key mismatches |
| **CA issuance audit** | Issuer ID, serial, profile, final SAN/KU/EKU, validity, issuance timestamp | Confirms the exact issued certificate and governing policy |
| **Key custody metadata** | Key ID, keystore/HSM location, allowed export policy | Prevents loss of private key control |
| **Deployment evidence** | Endpoint/node, installed serial, SNI/chain, rollout revision | Tracks where the certificate is active |
| **Validation logs** | TLS/client test, trust path, hostname/EKU, verify outcome | Catches post-issuance errors |
| **Lifecycle events** | Renewal attempts, revocation reasons, CRL/OCSP updates, retirement | Supports expired-cert or abuse investigations |
| **Administrative changes** | Changes to CA templates, issuing policies, RA roles, or trust anchors | Detects unauthorized changes to issuance rights |

### 16.1. Never Log Secrets

Record **CSR/public key fingerprints, serials, key IDs, and controlled artifact paths** rather than full private keys or credentials. PEM certificates are public by design, yet **internal SANs, subjects, and topology metadata can be sensitive**; apply appropriate access controls and sharing limits.

PCAPs/TLS handshakes may reveal several certificate fields, though **that does not mean the private key was exposed**. With TLS 1.3, passive packet captures have visibility limits once the handshake is encrypted; combine endpoint logs and certificate inventory where needed.

### 16.2. Operational Metrics

- **Certificates expiring within policy alert windows** (e.g., 30/14/7 days as illustrative thresholds).
- **Renewal success and deployment success** tracked separately.
- Count of **issued certificates without owners** or asset mappings.
- Count of **rejected SAN/EKU/profile requests** and reasons.
- **Lead time from request to approval and issuance** by risk tier.
- **Ratio of endpoints serving certificates differing from inventory**.
- Health of **CRL/OCSP/RA/CA availability** and time synchronization.
- Un-ticketed changes to **trust anchors and issuer keys**.

## 17. Stage-by-Stage Troubleshooting

| Symptom | Potential Failing Stage | How to Investigate |
| --- | --- | --- |
| CA rejects CSR immediately | CSR parse/signature/key strength | Run `openssl req -verify`, check algorithm and PEM/DER format |
| Request accepted yet not issued | RA/domain authorization, template permissions, approval | Check request ID, auth identity, SAN/profile permissions |
| Certificate issued with wrong name | SAN request/profile/approval | Compare CSR, final SAN, and issuer policy |
| Service reports certificate/private key mismatch | Mismatched leaf/key deployed | Compare public key fingerprints; check keystore alias |
| Client reports unknown CA/issuer | Missing intermediate, wrong trust anchor, or wrong issuer | Check chain, client trust store, alternate chains |
| Client reports hostname mismatch | SAN lacks target FQDN/IP | Check URL/SNI, actual served leaf, and SAN |
| TLS handshake fails on EKU/KU | Wrong `serverAuth`/`clientAuth` profile or cipher/policy | Inspect extensions, client requirements, and CA template |
| Newly issued yet “expired/not yet valid” | Not Before/After or clock skew | Check client/server/CA clocks and timezones |
| Intermittent failures after rollout | Some nodes/VIPs still serve old cert | Compare serials per IP, node, SNI, and region |
| Private key lost on every reboot | Ephemeral keystore/volume or permissions | Check storage path, persistence, service account, backups |
| VPN/Wi-Fi cert auth succeeds yet denied | Client identity mapping or network authorization | RADIUS/VPN logs, role, VLAN, group, firewall |
| Certificate revoked yet sessions remain | Session lifetime/cached revocation state | Check gateway sessions, CRL/OCSP, disconnect policy |
| ACME renewal fails | Challenge/DNS/HTTP/CA API/authorization | ACME audit, DNS policy, challenge endpoint, token scope |
| CA healthy yet workload fails to deploy | Automation/CI/sidecar/reload error | Inspect deployment logs, service restart, key file ownership |

### 17.1. Quick Diagnostic Tree

~~~mermaid
flowchart TD
    A["Certificate enrollment or TLS fails"] --> B{"Did issuance succeed?"}
    B -- "No" --> C["Valid CSR? RA/authorization? CA profile/quota?"]
    B -- "Yes" --> D{"Leaf + key match and deployed to right endpoint?"}
    D -- "No" --> E["Fix deployment/keystore; do not loosen client trust"]
    D -- "Yes" --> F{"Client trusts chain + valid SAN/KU/EKU/validity?"}
    F -- "No" --> G["Fix chain/profile/trust distribution"]
    F -- "Yes" --> H{"Post-TLS protocol/auth/authorization succeeds?"}
    H -- "No" --> I["Check TLS policy, EAP/VPN, IAM, firewall, routing"]
    H -- "Yes" --> J["Record validation, monitor expiry and lifecycle"]
~~~

Investigate at the **exact failing layer**. Never resolve an “SSL error” by disabling hostname verification or setting trust-all; that exposes clients to trusting spoofed endpoints.

## 18. Safe Issuance and Deployment Test Suite

Execute tests strictly on **CAs, domains, hosts, devices, and networks you administer**. Use labs/private PKI, test identities, and authorized challenges; never attempt to request certificates for others' domains or accounts.

### 18.1. Positive/Negative Test Matrix

| Test | Condition | Expected Result |
| --- | --- | --- |
| **P1 – Valid CSR** | Asset owner generates keypair and CSR with permitted SAN | RA/CA approves; certificate issued with right profile |
| **N1 – Unauthorized SAN** | Test requestor lacks authority for proposed name | CA/RA rejects before signing |
| **N2 – Invalid CSR signature** | Tampered/corrupted lab CSR fixture | CSR rejected; no certificate issued |
| **N3 – Weak algorithm/key** | Fixture below policy minimum | Issuing policy rejects |
| **N4 – Unauthorized `CA:TRUE` request** | End-entity requester asks for `keyCertSign`/CA role | Profile strips invalid authority or request is rejected |
| **P2 – Valid chain** | Proper leaf + intermediate; root in client trust store | Relying party validates chain properly |
| **N5 – Hostname mismatch** | Client connects with name absent from SAN | TLS verification fails |
| **N6 – Missing root trust** | Lab client lacks trust for internal root CA | Certificate validation rejects without trust-all |
| **N7 – Wrong `clientAuth`/`serverAuth`** | Leaf has wrong EKU for tested mode | Relying party rejects per profile |
| **N8 – Key mismatch** | Leaf certificate does not match endpoint private key | Config/handshake fails with clear diagnostic log |
| **P3 – Renewal** | Automation issues new cert, deploys canary then cluster | All endpoints serve new serial and app stays healthy |
| **N9 – Revoked certificate** | Certificate revoked in test PKI; client checks per policy | Old certificate rejected within required scope |
| **N10 – Issuance audit** | Request has requestor, approval, CSR digest, and serial | CA log traces request → issuance → deployment |
| **P4 – EAP-TLS/VPN client** | Trusted device presents valid client certificate | Auth, role/VLAN/network policy, and app succeed |
| **N11 – Lost device certificate** | Device identity revoked in test | Gateway/RADIUS rejects and sessions handled per policy |

**Test N9 must be evaluated against the actual revocation model**: CRL/OCSP cache lifetimes, availability, and active sessions affect results. Never declare “revocation complete” while enforcement points still accept the certificate within the revocation scope.

### 18.2. Acceptance Criteria

A certificate request is **technically complete** when:

1. **Identity/SAN is verified and approved** for the right owner/asset.
2. The private key is **generated and stored properly**, never copied outside policy.
3. The CSR is valid, the CA issued a **profile-compliant leaf**, and audit/serial are logged.
4. The leaf carries matching **SAN, KU/EKU, Basic Constraints, and validity**.
5. The endpoint serves **leaf + intermediate chain** with the matching key.
6. Clients/relying parties **validate chain, name, and purpose** without disabling validation.
7. Post-authentication app/VPN/Wi-Fi access aligns with segmentation and IAM policy.
8. **Inventory, owner, expiry monitoring, renewal/revocation plan**, and scoped rollback are in place.
9. Negative tests confirm **wrong-name, untrusted, or unauthorized certs** cannot pass checks.

## 19. Common Mistakes

1. **“A CSR contains the private key.”** Normally a CSR contains the public key and proposed fields, not the private key.
2. **“A validly signed CSR proves the requestor owns the domain.”** It only helps prove possession of the private key; identity/SAN authority needs RA/domain validation.
3. **“The CA must issue every extension requested in the CSR.”** The CA enforces its own profile and policy, rejecting or overriding invalid requests.
4. **“A matching Common Name suffices for HTTPS.”** Modern clients rely on SAN for DNS/IP validation per policy.
5. **“A CA-signed certificate is trusted on every machine.”** Clients require appropriate trust anchors and validation steps.
6. **“A private CA is automatically trusted by all browsers.”** Trust anchors must be pushed in a controlled manner to relying parties.
7. **“Installing the root CA on the server completes the chain.”** The server normally needs the leaf and intermediates; the client holds the trust anchor.
8. **“One certificate works for every purpose.”** KU/EKU, identity, and authorization must fit the use case.
9. **“Issuing a certificate grants subnet access.”** VPN/RADIUS/firewalls still govern post-auth access.
10. **“Once issued, private key management is done.”** The private key remains the top-sensitivity asset throughout its lifecycle.
11. **“Storing a certificate in `.pfx` means only public data is inside.”** PFX files can contain private keys and must be guarded as secrets.
12. **“Renewal always generates a new keypair.”** Verify the rekey/renewal policy of the CA and tool.
13. **“CA reporting issue success means production rotated.”** Verify deployment across every node, SNI, and client.
14. **“OCSP/CRL instantly revokes every connection.”** Caching, failure modes, and session state impose limits.
15. **“Connecting with TLS verification off means the cert error is fixed.”** That merely bypasses trust controls.
16. **“CT logs prevent rogue certificates.”** CT aids visibility/detection, not authorization or private-key security.
17. **“DNS-01 proves authority to issue any internal certificate.”** The challenge proves domain control per policy; asset/service authorization is still required.
18. **“An HSM protects keys even with an unauthenticated signing API.”** Attackers gaining API access can still abuse signing.
19. **“Copying private keys across servers makes HA safer.”** Assess blast radius, key export, and proper HSM/PKI HA designs.
20. **“No error logs means certificates are valid.”** Telemetry may be missing; proactively check expiry, chains, and endpoints.

## 20. Applied Exercises

### Exercise 1 — A CSR Alone Is Insufficient for Issuance

A developer generates a CSR listing SANs **`vpn.example.test`** and **`admin.example.test`**, signing it validly with their private key. They only own the VPN service. Should the CA issue both names?

**Hint:** No. RA/CA must verify ownership/authorization **for each SAN**; a CSR signature does not prove authority over the admin service. Reject or require a corrected, approved CSR.

### Exercise 2 — Issued Certificate Yet Client Distrusts It

An internal CA issues a valid leaf for `vpn.example.test`. Existing laptops connect, while new laptops report **unknown issuer**. Name three initial checks.

**Hint:** (1) Whether the new device's trust store contains the right enterprise root, (2) whether the server sends the required intermediate, and (3) whether the client uses the right FQDN/SNI and environment chain. Never tell users to click “ignore warning.”

### Exercise 3 — Leaf Key Exposed in a Container Image

A team discovers a TLS server private key was baked into a widely readable container image. They plan to request a new certificate using the same old key. Why is this inadequate?

**Hint:** The new public-key identity still relies on a potentially copied private key. Perform a **rekey**, revoke/retire affected certificates, fix the image/pipeline to exclude secrets, and audit everywhere the key was used.

### Exercise 4 — EAP-TLS Authenticates Yet Client Is Denied

A laptop holds a valid client certificate, and RADIUS validates the chain, yet the user cannot reach the application subnet. Is this definitely a CA issuance bug?

**Hint:** No. Check user/device identity mapping, account status, NAC VLAN/role, network segmentation, firewalls, DNS, and routing. PKI identity authentication does not grant universal resource access.

### Exercise 5 — Designing ACME Automation

A team wants certificates for many cluster workloads. Design **enrollment identity**, SAN scope, challenge secrets, expiry alerts, audit records, canary deployment, and revocation if a workload key leaks.

**Hint:** Use per-workload or per-namespace identities/roles, restrict domains/SANs, use short-lived tokens and narrow DNS rights; map request→serial→node; automate handshake verification; revoke only impacted keys/certs without disrupting all services.

### Exercise 6 — Issues After Rotating Only the Leaf Certificate

The organization switched issuing CAs, installed the new certificate on the VPN gateway, yet some legacy clients report validation failures. Distinguish **leaf mismatch, intermediate chain mismatch, and trust anchor mismatch**.

**Hint:** Check SAN/key, issuer/AKI, and served chain, then inspect client root trust stores and supported algorithms; do not blindly dump every root CA into trust stores.

### Exercise 7 — Building a Threat → Control → Evidence Matrix

For a PKI issuing certificates for **VPN, Wi-Fi EAP-TLS, internal HTTPS, and cloud mTLS**, define:

- Who can request certificates and **which SANs/identities they may request**?
- Where are keys generated/stored, and when are **non-exportable keys or HSMs** mandatory?
- Which CA/RA controls prevent wrong EKU, Basic Constraints, and validity?
- How do clients obtain the **right trust anchors, revocation policies, and hostname/identity validation**?
- When a key leaks or a certificate nears expiry, how do you **rekey/revoke/rotate** without network-wide outages?
- Which **evidence IDs, audit logs, and positive/negative tests** prove proper issuance?

**Hint:** Start from asset/identity inventory, threat boundaries, and per-use-case profiles; no single “universal” certificate profile or automation token preserves least privilege.

## 21. Summary

The **certificate request and issuance workflow** must be designed as an **identity and key-usage control chain**, not merely file generation. A secure flow covers **defining the use case → generating and protecting the keypair → creating the CSR → RA/authorization validation → issuing CA applying profile and signing → handing off leaf/chain → deploying and verifying at the relying party → monitoring, renewing, rekeying, or revoking**.

In **SECURITY_NETWORK_SECURITY**, certificates are vital to **TLS/HTTPS, VPNs, 802.1X/EAP-TLS, mTLS, network devices, and cloud workloads**, yet remain secure only when **clients verify trust anchors/SAN/KU/EKU**, private keys are protected, post-authentication access is bounded, and audit logs/evidence enable investigation. Automated issuance via **ACME, EST, SCEP, or CA APIs** demands **narrow identities and policies**, tested for both legitimate issuance and unauthorized certificate requests.

Treat certificate issuance as complete only when **endpoints actively serve the right certificate/key, authorized clients validate successfully, invalid requests are rejected, and owners have monitoring, rekeying, revocation, and recovery plans in place**.
