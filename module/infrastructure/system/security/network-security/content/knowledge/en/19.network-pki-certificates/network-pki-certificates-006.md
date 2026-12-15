# OCSP, CRL, and Certificate Status Checking

**OCSP (Online Certificate Status Protocol)** and **CRL (Certificate Revocation List)** are the two primary mechanisms in a **Public Key Infrastructure (PKI)** for checking whether a digital certificate has been **revoked** prior to its expiration date. They help a verifier evaluate whether the CA or an authorized status authority still permits the certificate to be used per policy.

An X.509 certificate defines a validity window from **Not Before** to **Not After**, yet a certificate within that window is **not automatically trustworthy**. For example, a server's private key may be compromised, a device decommissioned, or a CA discovers misissuance: the organization may need to declare the certificate **no longer valid for use** before its expiration date arrives. This is the problem of **certificate revocation**.

In the **PKI and Certificates for Networks** chapter of **SECURITY_NETWORK_SECURITY**, certificate status checking is an important defensive layer for **TLS/HTTPS, APIs, mTLS, VPNs, Enterprise Wi-Fi/802.1X, network devices, encrypted DNS, cloud workloads**, and services relying on certificate-based identity. However, **OCSP/CRL do not replace** verifying CA chain signatures, hostnames/SANs, EKUs, user authorization, firewalls, or intrusion monitoring.

> **Key principle:** An OCSP **good** response or a certificate **absent from a CRL** only reports revocation status **per the verified source, scope, and timestamp**. It does not prove the certificate was issued for the right name, that the private key remains uncompromised, or that the service behind it is benign.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish certificates that are **time-valid**, **PKI-chain trusted**, **identity-matched**, and **unrevoked**.
2. Explain when and why a CA performs revocation, including serial numbers, issuers, and revocation reasons.
3. Describe CRLs, CRL Distribution Points, `thisUpdate`/`nextUpdate`, full CRLs, delta CRLs, and how clients evaluate lists.
4. Describe OCSP requests/responses, `CertID`, **good/revoked/unknown** statuses, responder signatures, and freshness checks.
5. Explain **OCSP stapling**, limits of TLS Feature/Must-Staple, and differences between TLS 1.2 and TLS 1.3.
6. Analyze trade-offs in latency, caching, privacy, availability, and operational cost between OCSP and CRL.
7. Distinguish **soft-fail** and **hard-fail** when status cannot be determined, along with impacts on security and availability.
8. Build certificate status checking policies for HTTPS, mTLS, VPNs, RADIUS/EAP-TLS, and internal services.
9. Read existing certificates, CRLs, and OCSP responses with OpenSSL in an authorized lab.
10. Diagnose revocation errors, plan monitoring, and build runbooks for certificate or CA compromises.

## 2. Where Does Revocation Fit in Certificate Verification?

Suppose a client connects to **api.company.example** over HTTPS. Certificate verification typically evaluates:

1. **Building the certificate chain:** leaf → intermediate CA → trust anchor.
2. **Verifying signatures and CA constraints:** certificates in the chain are properly signed, CAs hold signing authority, and algorithms/scope match.
3. **Verifying validity time:** Not Before and Not After hold per clock and validation rules.
4. **Verifying identity:** SAN/hostname or service identity matches the name the client actually requested.
5. **Verifying purpose:** Key Usage, EKU, and application policy match, e.g., TLS server authentication.
6. **Verifying revocation status:** check OCSP, CRL, or platform-accepted mechanism per policy.
7. **Verifying handshake:** server proves possession of the certificate's private key per TLS protocol.

Exact ordering depends on library and handshake flow, yet **revocation results must never be used to skip identity or CA chain checks**.

~~~mermaid
flowchart TD
    A["Client receives certificate chain"] --> B["Verify trust anchor, signatures, and CA constraints"]
    B --> C["Check hostname/SAN, EKU, and validity"]
    C --> D["Query or receive revocation status per policy"]
    D --> E{"Status and evidence sufficiently trustworthy?"}
    E -->|Pass| F["Complete handshake auth and accept channel"]
    E -->|"Revoked or mandatory check failed"| G["Reject connection"]
    E -->|"Status unreachable"| H["Apply controlled fail-open/fail-closed policy"]
~~~

This diagram is a **logical model**, not a prescription of TLS API call order across all protocol versions. In practice, TLS 1.3 transmits certificates inside the encrypted portion of the handshake, and clients may perform multiple checks before allowing apps to send sensitive data.

### 2.1. Four Questions That Must Not Be Conflated

| Question | Primary Mechanism | Why OCSP/CRL Cannot Replace It |
| --- | --- | --- |
| Is the certificate within its validity window? | Not Before / Not After | A certificate can be unexpired yet revoked |
| Was the certificate validly issued by a trusted CA? | Path validation / trust store | OCSP `good` does not create a trust anchor or fix invalid signatures |
| Does the certificate represent the right endpoint? | SAN/hostname or service identity | OCSP `good` for a different name is still invalid |
| Has the certificate been revoked per chosen mechanism? | CRL, OCSP, or equivalent status data | Status has freshness, scope, and client-support limits |

**Revocation is one check within certificate evaluation**, not a “clean-website malware scanner.”

## 3. Why Are Certificates Revoked?

Situations calling for revocation include:

- **Private key compromised or suspected compromised:** an unauthorized party may use the key to impersonate the certificate holder within scope.
- **CA misissuance:** the certificate holds an unauthorized identity or violated issuance policy.
- **Change of ownership/control:** the certificate is no longer authorized for the former service or user.
- **Device retired or employee offboarded:** client certificate is no longer valid for corporate network access.
- **Key or profile replacement:** old certificate may need revocation per operational policy.
- **CA/intermediate compromise:** affects a broad set of certificates; recovery may require replacing trust anchors or issuing new chains.

### 3.1. Revocation Differs from Expiration and Account Disabling

**Expiration** is the validity boundary encoded inside the certificate. **Revocation** is a pre-expiry status change published by the CA or an authorized system through an appropriate mechanism. **Account disabling** in an IdP or application is an account-authorization decision that does not automatically update a CA's revocation list.

For example, an employee's AD account is disabled while an mTLS client certificate remains on their device: if the app relies solely on the certificate without checking current authorization/status, access may remain unrevoked longer than intended.

### 3.2. Revocation Is Not Enforced Identically by All Clients

Browsers, TLS libraries, VPN gateways, RADIUS servers, and embedded devices behave differently. Some platforms do not check revocation by default in certain contexts, or check only under specific configuration flags. **Never state “once the CA revokes it, every app blocks it immediately.”**

## 4. Identifying Certificates: Issuer and Serial Number

In X.509, the **serial number** is assigned by the CA to distinguish certificates within that **issuer's** scope. Reading a serial number alone does not uniquely identify a certificate across the Internet: different CAs can assign identical serial numbers.

When checking CRL or OCSP, identify the **actual issuing CA** and matching identifiers—never compare display Subject strings alone.

| Component | Role |
| --- | --- |
| **Issuer** | Issuing CA or issuer-identifying name |
| **Serial number** | Certificate identifier within the issuer's scope |
| **Authority Key Identifier (AKI)** | Links to the issuing CA key in many workflows |
| **Subject Key Identifier (SKI)** | Identifies the subject's published public key |
| **CRL issuer / scope** | Defines which certificates a revocation list applies to |
| **OCSP CertID** | Identifies the queried cert via issuer name hash, issuer key hash, serial, and hash algorithm |

**Never use a CA PEM filename or URL alone as the sole trusted identifier** when verifying status.

## 5. What Is a CRL?

A **Certificate Revocation List (CRL)** is a **digitally signed** list publishing certificates within an applicable scope that have been revoked. Commonly, the CA issues a CRL listing revoked serial numbers, timestamps, and optional reasons.

Clients must evaluate the **CRL signature, CRL issuer authority, CRL scope, freshness, and link to the certificate's issuer** before acting on it.

~~~mermaid
sequenceDiagram
    participant CA as CA / CRL issuer
    participant DP as CRL Distribution Point
    participant C as Validating client
    CA->>DP: Publish signed CRL (revoked serials + metadata)
    C->>DP: Fetch CRL from appropriate distribution point
    DP-->>C: CRL and signature
    Note over C: Verify signature, issuer, scope, thisUpdate/nextUpdate
    Note over C: Check target certificate serial
    Note over C: Decide per policy and revocation status
~~~

### 5.1. Key Fields in a CRL

| Field / Extension | Meaning |
| --- | --- |
| **Issuer** | Identity of the CRL publisher |
| **thisUpdate** | Timestamp when the CRL information takes effect/is issued |
| **nextUpdate** | Expected timestamp of the next CRL; supports freshness evaluation per profile |
| **Revoked certificates** | List of revoked serial numbers within scope |
| **revocationDate** | Recorded revocation timestamp for an entry |
| **Reason code** | Optional reason, e.g., `keyCompromise` or `cessationOfOperation` |
| **CRL Number** | Monotonically increasing version aiding identification and sync |
| **Authority Key Identifier** | Links the CRL to the matching issuer key |
| **Issuing Distribution Point** | Can scope the CRL to a specific subset of certificates or reasons |
| **Delta CRL Indicator** | Marks a delta CRL referencing a compatible base CRL |

A CRL **omitting the queried certificate's serial** does not prove validity if the CRL is expired, from the wrong issuer, out of scope, or fails signature verification.

### 5.2. CRL Distribution Point (CDP)

An X.509 certificate may include a **CRL Distribution Points** extension listing one or more locations where clients can find the matching CRL. Locations may use HTTP/HTTPS, LDAP, or other PKI-defined transports.

CDP is **locator metadata**, not proof that content at that URL is trustworthy. The client must still validate the CRL's signature and scope. Not all libraries auto-download CRLs from CDPs by default.

### 5.3. Full CRL vs. Delta CRL

- **Full/base CRL:** baseline revocation dataset covering the defined scope.
- **Delta CRL:** contains incremental status changes relative to a base CRL per standard rules, reducing download size.

When using delta CRLs, the validator must hold the **matching base CRL**, validate both, and combine them properly. A standalone delta CRL **cannot replace a full CRL** when baseline data is needed.

### 5.4. Maintaining and Distributing CRLs

A large CA may accumulate many revoked certificates. CRLs must be:

1. Published on schedule and refreshed before going stale.
2. Signed with a key authorized for CRL signing in the PKI.
3. Hosted on endpoints sufficiently available to network clients.
4. Reachable through firewalls/proxies per requirements.
5. Monitored for size, download time, signature validity, and publication lag.

In segmented enterprises with multiple zones or sites, confirm **clients can actually reach the CRL** from their execution path—not merely from an admin laptop in the management VLAN.

## 6. Interpreting CRL Outcomes Properly

| Situation | What Can Be Concluded | What Cannot Be Concluded |
| --- | --- | --- |
| Serial appears in valid CRL with matching issuer/scope | Certificate is reported revoked per that list | Does not reveal who used the key |
| Serial absent from fresh, valid CRL | Not listed as revoked within CRL scope and time | Does not prove key safety or valid issuance |
| CRL passed `nextUpdate` per policy | Data may be too stale to decide | Must not assume certificate is unrevoked |
| Failed to download CRL | No fresh revocation proof from that source | Does not mean CA reported `good` |
| Invalid CRL signature | CRL content cannot be trusted under trust path | Must not use content to allow or deny as verified data |
| Valid CRL signature yet wrong issuer or scope | Data does not apply to target certificate | Must not use to determine that cert's status |

**Distinguishing “not listed,” “not checked,” “unknown,” and “revoked”** is an operational necessity. If software did not perform a CRL check, never log “not revoked” as if verified.

## 7. What Is OCSP?

**Online Certificate Status Protocol (OCSP)** lets a client query an **OCSP responder** for the status of a specific certificate. Rather than downloading a full CRL, the client sends certificate identifiers and receives a **digitally signed status response** per supported profile.

~~~mermaid
sequenceDiagram
    participant C as Validating client
    participant S as TLS server
    participant O as OCSP responder
    C->>S: Initiate TLS and receive certificate
    Note over C: Build chain, identify issuer and CertID
    C->>O: OCSP request (leaf CertID)
    O-->>C: Signed OCSP response, status + timestamps
    Note over C: Verify authorized responder, signature, CertID, freshness
    Note over C: Combine with path/hostname validation and policy
~~~

This depicts **direct OCSP** from client to responder. With **OCSP stapling**, the server supplies a signed status response so clients need not query the responder on every connection.

### 7.1. OCSP `CertID`

An OCSP request identifies the target certificate via:

- Hash algorithm identifying the issuer.
- **`issuerNameHash`** and **`issuerKeyHash`**.
- Certificate **`serialNumber`**.

These fields tell the responder and client which issuer and certificate are queried. **The certificate's private key is never sent** in an OCSP request.

### 7.2. Three Certificate Status Values

| OCSP Status | Protocol Meaning | Proper Interpretation |
| --- | --- | --- |
| **good** | Responder has no record of revocation for this cert within its response context | Does not prove proper issuance, matching hostname, or safe website |
| **revoked** | Responder reports the cert is revoked, optionally with time and reason | Client should reject per policy, investigate, and rotate key/cert |
| **unknown** | Responder does not know status within its authority/scope | Not `good`; do not treat as valid when policy requires status proof |

**`good` does not mean “the CA certifies this site is clean.”** Under standard OCSP semantics, `good` mainly indicates no revocation record at the responder; **path, identity, and other controls** remain essential.

Some responders follow policies returning **`revoked`** for never-issued serial numbers per protocol extensions. Therefore, never build logic assuming **every nonexistent serial returns `unknown`**.

### 7.3. OCSP Response Status Differs from Certificate Status

The protocol also defines **OCSP-level response statuses** such as `successful`, `malformedRequest`, `internalError`, `tryLater`, `sigRequired`, or `unauthorized` where applicable.

**An OCSP response status of `successful` only means the protocol message was processed cleanly**, not that the certificate is `good`. Clients must still inspect **`SingleResponse`, signature, responder validity, and certificate status**.

## 8. Who Is Authorized to Sign OCSP Responses?

A status response is trustworthy only when signed by an **entity with proper authority** for the queried certificate and verified accurately by the validator.

Common models:

- **The issuing CA** signs responses directly.
- **A CA-delegated OCSP responder**, carrying an authorized signing certificate typically containing EKU **`id-kp-OCSPSigning`**, properly chained to the issuer and honoring delegation rules.
- Certain deployments use a **locally trusted responder** per custom client policy, which must be designed and audited carefully.

**Never trust a response solely because the responder's HTTPS URL looks valid.** Transport origin and **inner OCSP signature** are distinct. If a responder lacks authority to sign for that issuer, reject the data per validation rules.

### 8.1. OCSP Timestamp Fields

| Field | Meaning |
| --- | --- |
| **producedAt** | Time the OCSP response was generated |
| **thisUpdate** | Time as of which the status is known to be current |
| **nextUpdate** | Time when newer status is expected; may be absent in some profiles, requiring max-age limits |
| **revocationTime** | Timestamp of revocation for a `revoked` response |
| **revocationReason** | Optional revocation reason code |

A validly signed response that is **stale or not yet valid per policy** must not be reused indefinitely. Clients must check timestamps, permitted clock skew, and maximum response age.

### 8.2. OCSP Nonce and Caching

A **nonce** is an optional extension binding a response to a specific request, mitigating certain replay scenarios. However:

- Not all responders or clients support or require nonces identically.
- Per-request unique nonces can defeat shared response caching.
- A response lacking a nonce **is not automatically forged**, provided signature, timestamps, and policy verify.
- A nonce does not prove the CA private key is safe or prevent reuse within a validity window.

Evaluate the **trade-off between freshness, availability, and cacheability** for each system.

## 9. Comparing OCSP and CRL

| Criterion | CRL | OCSP |
| --- | --- | --- |
| Query model | Fetch list of revoked serials within scope | Query status for one or more `CertID`s |
| Primary proof | CRL signed by authorized issuer | OCSP response signed by authorized responder |
| Data size | Can grow large with many revocations | Typically small per certificate |
| Caching | Entire CRL cacheable up to validity limit | Individual responses cacheable per validity window |
| Privacy | Shared CRL reveals no specific site being visited | Direct queries can expose queried cert/issuer |
| Bottlenecks | CRL distribution, size, update frequency | Responder availability, request load, latency |
| Freshness | Tied to CRL/delta publication and distribution cycle | Tied to responder updates, response age, caching |
| Network failure | Cannot fetch fresh CRL; relies on cache | Cannot reach responder; stapling/cache may help |
| Client policy | Must support fetching, signature, issuer/scope checks | Must support OCSP verification and optional stapling |
| Common usage | Prevalent in internal PKI, CRL-capable devices/apps | Common in TLS/PKI, varying by platform and profile |

**Neither wins universally in every environment.** Many PKIs publish both CRL and OCSP; clients may consult only one, combine them, or skip checks in specific contexts. Evaluate **actual client behavior and service requirements**, not only what the CA publishes.

## 10. OCSP Stapling

**OCSP stapling** allows a TLS server to fetch a pre-signed OCSP response and **attach it inside the TLS handshake** for the client to verify, avoiding per-connection client lookups to the responder.

~~~mermaid
sequenceDiagram
    participant O as OCSP responder
    participant S as TLS server / edge proxy
    participant C as TLS client
    S->>O: Fetch OCSP response on schedule
    O-->>S: Signed response with validity window
    Note over S: Cache and refresh before expiration
    C->>S: TLS ClientHello (signals stapling support)
    S-->>C: Certificate + stapled OCSP status response
    Note over C: Verify chain, hostname, responder, status, freshness
    C->>S: Complete handshake if all required checks pass
~~~

### 10.1. Benefits

- **Lower latency** since clients do not make separate responder requests.
- **Reduced tracking exposure** to CA responders compared to direct client OCSP queries.
- **Lower responder load** because servers refresh responses periodically.
- **Fewer direct OCSP reachability failures** when clients cannot reach the responder while servers hold fresh responses.

### 10.2. Limitations

OCSP stapling **cannot fix a revoked, expired, wrong-SAN, or untrusted-CA certificate**. A stapled response itself can also be expired, mismatched on `CertID`, improperly signed, or inapplicable to the presented chain.

Not every client requires or checks stapled responses uniformly. If a server has not yet fetched an OCSP response, behavior varies by client and profile. **Enabling stapling on a server does not guarantee all clients perform revocation checking.**

### 10.3. How TLS 1.2 and TLS 1.3 Carry Responses Differently

- **TLS 1.2** uses the *certificate status request* extension and, when negotiated, can send a **`CertificateStatus`** handshake message.
- **TLS 1.3** carries OCSP response extensions inside **`CertificateEntry`** rather than a separate TLS 1.2 `CertificateStatus` message.

When diagnosing, inspect **TLS version, client/server support, and actual responses** rather than expecting one identical message name across every session.

### 10.4. Must-Staple / TLS Feature

An X.509 certificate can include the **TLS Feature extension**, commonly known as **OCSP Must-Staple**, requiring status proof via stapling where enforced.

Key cautions:

- **Not all clients/browsers enforce Must-Staple equally.**
- If strict clients enforce it while the server lacks a fresh response, **connectivity will break**.
- Must-Staple does not replace CA chain, hostname, validity, or other checks.
- Enable only with **automated refresh, monitoring, failover, and testing** across all relevant TLS endpoints.

## 11. Caching, Freshness, and Response Replay Risks

Both OCSP and CRL carry **validity intervals**. This enables caching and reduces load, yet creates a **window between certificate revocation and when clients observe the updated status**.

Suppose a `good` OCSP response was signed before a key compromise. While that response remains fresh under client policy, clients may accept it until re-checking is due. That alone does not prove an attack occurred; it is an operational property to account for in risk modeling.

### 11.1. Parameters to Manage

- **`thisUpdate`/`nextUpdate`** and maximum response/CRL age limits.
- Refreshing stapled OCSP responses well before expiration.
- Distribution lag for new CRLs across sites.
- Clock skew across clients, CAs, responders, and servers.
- Client caching causing **delayed visibility** after CA status changes.
- Handling stale responses, omitted `nextUpdate`, or time discrepancies.

### 11.2. Do Not Pick “Freshness” Arbitrarily

An organization may enforce strict freshness on admin or client mTLS certificates while balancing availability differently for public web traffic. Age limits must reflect **risk policy, certificate profile, protocol rules, and client capabilities**, not one arbitrary number for every system.

## 12. Soft-Fail and Hard-Fail

A difficult scenario arises when a client **cannot obtain trustworthy revocation evidence** due to timeouts, error responses, expired caches, or unreachable responders/CRL servers.

**Soft-fail** and **hard-fail** are the two main strategies:

| Strategy | Behavior When Status Cannot Be Determined | Benefit | Risk |
| --- | --- | --- | --- |
| **Soft-fail** | May continue connection when status check is unavailable per policy | Reduces outages during responder/CRL downtime | May accept a revoked certificate whose status was unreachable |
| **Hard-fail** | Rejects connection when satisfactory status evidence is missing | Stricter enforcement of revocation guarantees | Can cause widespread outages if status infrastructure fails |

**Soft-fail never means ignoring a verified `revoked` result.** A well-designed system distinguishes:

- **Verified `revoked`:** deny per security policy.
- **Verified `good` and fresh:** continue with remaining checks.
- **`unknown`, protocol errors, bad signatures, unreachable responders, or stale data:** handle under **explicit distinct rules**, never lumping them together as `good`.

Policies may also define **intermediate states** such as “unreachable yet valid unexpired cache exists” or “remediation access only,” rather than a single binary switch.

### 12.1. Availability Is Security Too

For a corporate VPN, if all gateways hard-fail and the internal OCSP responder saturates, remote employees cannot log in. For Enterprise Wi-Fi, if RADIUS cannot reach a mandatory CRL, devices lose network access.

The answer is not **disabling revocation checking by default**. Deploy redundant status sources, valid caching, SLA monitoring, clean management network paths, and approved emergency procedures.

## 13. CRL, OCSP, and Enterprise Private PKI

In an internal PKI, an enterprise may operate:

- A **Root CA**, tightly protected and rarely used directly.
- **Issuing/intermediate CAs** issuing server, device, and user certificates.
- **CRL distribution services** for clients fetching lists.
- **OCSP responders** where profiles/stacks require them.
- **Trust distribution** via MDM, GPO, OS packages, container images, or managed service configs.
- **Inventory and monitoring** by serial, issuer, SAN, expiration, and revocation status.

~~~mermaid
flowchart TD
    ROOT["Root CA / securely distributed trust anchor"] --> ISS["Issuing CA"]
    ISS --> SRV["Server certificate: TLS / VPN"]
    ISS --> CLI["Client certificate: mTLS / Wi-Fi"]
    ISS --> CRL["CRL service: signed revocation list"]
    ISS --> OCSP["Authorized OCSP responder"]
    SRV --> V["Client verifies server"]
    CLI --> G["Gateway / RADIUS verifies client"]
    CRL -. "Revocation evidence" .-> V
    CRL -. "Revocation evidence" .-> G
    OCSP -. "Status response" .-> V
    OCSP -. "Status response" .-> G
    V -. "Security events" .-> SOC["SOC / PKI Monitoring"]
    G -. "Authentication events" .-> SOC
~~~

### 13.1. Client Certificates Often Have Different Requirements Than Server Certificates

With mTLS, the gateway/API server checks the **client** certificate; with browser HTTPS, the browser checks the **server** certificate. The party verifying revocation is whichever party performs **certificate validation on that leg**.

For example:

- Browsers check HTTPS server certificates.
- API servers check mTLS workload client certificates.
- VPN gateways check client certificates when certificate authentication is active.
- Enterprise Wi-Fi RADIUS/EAP servers check client certificates per EAP method.

**Merely because a CA publishes OCSP/CRL does not mean all these systems enable checks.** Verify features, scope, checked certificates, and fail modes on each component.

### 13.2. Never Confuse Certificate Revocation with Application Authorization Revocation

If a client certificate remains valid while an account is removed from a VPN access group, the application/gateway must still deny per IAM policy. Conversely, removing a user from an IAM group **does not automatically place their certificate serial in a CRL**.

The sound model is **certificate status + identity mapping + authorization + session revocation**, especially for privileged or sensitive services.

## 14. Status Distribution Across Segmented Networks, Firewalls, and VPNs

OCSP/CRL may rely on **network paths outside the main application flow**. For example, an app behind a firewall only opens HTTPS to an API, yet its validator must download a CRL over HTTP or reach an OCSP responder.

When designing segmentation:

| Access Source | Required Destination | What to Verify |
| --- | --- | --- |
| Browser / TLS client | OCSP responder or CRL DP per policy | DNS, routing, firewall/proxy, privacy constraints |
| Reverse proxy | OCSP responder to refresh stapled responses | Refresh capability, cache, expiry monitoring |
| RADIUS server | PKI CRL/OCSP service | Prevent Enterprise Wi-Fi auth failures from missing status paths |
| VPN gateway | CA revocation endpoints | Avoid unplanned remote-access hard-fails |
| Workload mTLS | PKI endpoints or status-distribution proxies | Each peer verifies the certificates it receives |
| PKI/CA | CRL publishing / OCSP responders | Write and signing access controls for status data |

**Do not open outbound ports to the entire Internet just to “make OCSP work.”** Identify exact endpoints, protocols, DNS, supported proxies, and least-privilege egress policies per zone.

### 14.1. VPN Bootstrap and Circular Dependencies

A client-cert VPN may need to verify CRL/OCSP **before the tunnel comes up**. If the gateway can reach the responder only through the very tunnel waiting to be established, a **circular dependency** breaks authentication.

In your architecture, map **who queries status, on which side of the tunnel, and when**. Test from the gateway's real network path, not just from a laptop inside the LAN.

### 14.2. Enterprise Wi-Fi and Devices Without Full Network Access

In 802.1X, a device is in EAP authentication before gaining normal network access. The **RADIUS/EAP server** typically validates the client certificate in EAP-TLS; that server's own path to the responder or CRL must exist and satisfy policy.

When the client validates the EAP server certificate, client-side status checks and intermediate downloads face constraints because the device lacks full network connectivity. Inspect **actual OS/supplicant behavior** and ensure MDM manages trust profiles; never assume every OS queries OCSP over the network mid-EAP.

### 14.3. Cloud and Service Mesh

Cloud load balancers, API gateways, or service meshes may terminate TLS on one leg and initiate mTLS on another. Each hop has its own **certificate verifier and status policy**. Some platforms use **short-lived certificates and automated rotation** instead of relying heavily on OCSP/CRL within short lifetimes.

Short-lived certificates cap maximum exposure windows, yet **do not make private keys uncompromisable**, nor replace identity/authorization or revoking active sessions.

## 15. Certificate Status Decision Model

A validation policy can be modeled as follows:

~~~mermaid
flowchart TD
    A["Certificate to verify"] --> B{"Path, hostname, time, EKU valid?"}
    B -->|No| X["Reject: not an issue fixed by OCSP"]
    B -->|Yes| C{"Policy requires revocation check?"}
    C -->|No| N["Log not-checked; evaluate overall policy"]
    C -->|Yes| D["Obtain matching staple / OCSP / CRL"]
    D --> E{"Evidence signed, right scope, fresh?"}
    E -->|No| U["Status unavailable/unknown/stale"]
    U --> POLICY{"Risk-based fail mode"}
    POLICY -->|Hard-fail| DENY["Deny"]
    POLICY -->|Conditional soft-fail| ALLOW2["Proceed with logging and compensating controls"]
    E -->|Yes| F{"Verified status"}
    F -->|Revoked| DENY
    F -->|Not revoked per evidence| ALLOW["Proceed with handshake and authorization"]
~~~

Note: this diagram labels the outcome **Not revoked per evidence** to prevent misunderstanding OCSP `good` as proof of full identity or key safety. Production implementations also handle **`unknown`**, fallback chains, and specific responder/client behaviors.

### 15.1. Do Not Merge Technical Results with Policy Decisions

Monitoring should separate:

- **`certificateValidationStatus`:** whether path/name/time/EKU passed.
- **`revocationEvidenceStatus`:** `good`, `revoked`, `unknown`, `not-checked`, `stale`, `fetch-error`, `invalid-signature`, etc.
- **`policyDecision`:** `allow`, `deny`, `defer`, `limited-access`.
- **`policyReason`:** exact rule and policy version driving the decision.

Logging only a boolean **`valid=true`** leaves the SOC unable to tell whether access was permitted due to verified `good` evidence or soft-fail.

## 16. Vendor-Neutral Operational Policy Template

The YAML below expresses **control intent**, not syntax to paste into OpenSSL, Nginx, Java, Windows PKI, VPNs, or RADIUS:

~~~yaml
pkiRevocationPolicy:
  name: certificate-status-validation
  environment: authorized-training
  trust:
    trustAnchors: organization-approved
    verifyCertificatePath: true
    verifyHostnameOrServiceIdentity: true
    verifyIntendedUsage: true
    verifyValidityPeriod: true
  certificateStatus:
    enabled: true
    acceptedSources:
      - validated-ocsp-response
      - validated-crl-with-correct-scope
    requireMatchingIssuerAndCertificateId: true
    requireAuthorizedResponseSigner: true
    requireFreshEvidence: true
    maxStaleness: defined-by-risk-and-client-capability
    revokedDecision: deny
    unknownDecision: review-client-profile
    timeoutDecision: policy-specific
  edgeTls:
    ocspStapling: enable-if-supported-and-monitored
    refreshBeforeExpiry: true
    monitorStapleValidity: true
    tlsFeatureMustStaple: only-with-tested-client-support
  internalMtls:
    validateClientCertificates: true
    revocationMode: strict-when-supported-and-high-availability
    sessionReauthorization: defined-by-service-risk
  availability:
    redundantResponders: evaluate
    crlDistributionMonitoring: enabled
    detectUnreachableRevocationEndpoints: true
    testHardFailAndSoftFail: true
  operations:
    requireChangeApproval: true
    recordEvidenceAndDecisionSeparately: true
    monitorKeyCompromiseIncidents: true
    protectResponderSigningKeys: true
    keepRecoveryRunbook: true
~~~

Writing **`revokedDecision: deny`** in descriptive YAML has zero technical effect by itself. Translate each requirement into **verified client capabilities**, inspect library/device support, and test actual outcomes.

### 16.1. Policies Differ by Use Case

| Use Case | Priority | Decisions to Evaluate |
| --- | --- | --- |
| Public HTTPS site | Availability and safety across diverse clients | Which sources do clients actually check? Where is stapling supported? |
| Admin VPN | Sensitive identity and privileges | Hard-fail, HA responders, controlled break-glass procedure |
| Employee Wi-Fi EAP-TLS | Block revoked certs while keeping valid access stable | CRL/OCSP availability at RADIUS, client profiles |
| Payment mTLS API | Workload identity and client cert control | Combine revocation, short-lived certs, and authorization |
| Offline IoT devices | Restricted network access and poor connectivity | CRL distribution or tailored rekey/revocation design |
| Cloud service mesh | Rapid rotation and high workload count | Certificate lifetime, identity policy, supported status features |

## 17. OpenSSL: Safely Inspecting and Checking CRLs

These commands are for **authorized labs**, using legitimately created or supplied PEM/DER files. They are solely for **inspection**, never revoking or forging certificates outside administrative authority.

### 17.1. Reading Certificate Information

~~~bash
# leaf.pem holds only the public certificate, NOT the private key.
openssl x509 -in leaf.pem -noout -subject -issuer -serial -dates

# View CRL and OCSP distribution extensions if present.
openssl x509 -in leaf.pem -noout -ext crlDistributionPoints
openssl x509 -in leaf.pem -noout -ext authorityInfoAccess

# Check extended key usage.
openssl x509 -in leaf.pem -noout -ext extendedKeyUsage
~~~

These extensions may **be absent** from some certificates; lacking AIA/CDP does not mean no status mechanism applies. Out-of-band data or platform-specific policies may govern checks.

### 17.2. Reading a Local PEM CRL

~~~bash
# Read a PEM-formatted CRL downloaded from lab PKI infrastructure.
openssl crl -in issuer.crl.pem -noout -text

# Check CRL issuer and update schedule.
openssl crl -in issuer.crl.pem -noout -issuer -lastupdate -nextupdate
~~~

If stored in **DER** format, specify the input format:

~~~bash
openssl crl -inform DER -in issuer.crl.der -noout -text
~~~

**Reading a CRL does not prove it is trustworthy or matches a given certificate.** Verify its signature, issuer/scope, and trust chain with a proper validator; never glance at serial numbers and jump to conclusions.

### 17.3. Checking Status Against a CRL in the Lab

Given a lab-issued CRL matching the certificate's scope, check OpenSSL CRL validation:

~~~bash
# Example for a lab with matching CA chain and CRL.
# This does not auto-download CRLs from CDP URLs.
openssl verify \
  -CAfile trusted-ca-bundle.pem \
  -CRLfile issuer.crl.pem \
  -crl_check \
  leaf.pem
~~~

**`-crl_check`** checks revocation of the **end-entity certificate** against the supplied data; checking CRLs across intermediate CAs in the chain requires additional flags/policies (such as **`-crl_check_all`**) and corresponding CRLs.

**Never assume `verify OK` proves OCSP or hostname was checked**, as those checks were not requested above. To check hostname, add the appropriate name-verification option for your OpenSSL version and protocol context.

## 18. OpenSSL: Checking OCSP Responses

### 18.1. Inspecting a Saved OCSP Response

In a test environment with **`response.der`**, leaf certificate, and issuer certificate:

~~~bash
# Inspect a saved lab response without sending Internet traffic.
openssl ocsp \
  -respin ocsp-response.der \
  -issuer issuing-ca.pem \
  -cert leaf.pem \
  -CAfile trusted-ca-bundle.pem \
  -resp_text
~~~

Output can display status, `CertID`, `thisUpdate`/`nextUpdate`, responder, and verification status. **Do not stop at seeing `good` in printed text**: confirm the tool actually verified the response signature and responder authorization per policy.

### 18.2. Querying a Lab OCSP Responder

When managing a responder with authorization to test lab networking:

~~~bash
# .example URL is illustrative; replace with approved lab OCSP URL.
openssl ocsp \
  -issuer issuing-ca.pem \
  -cert leaf.pem \
  -url http://ocsp.lab.example \
  -CAfile trusted-ca-bundle.pem \
  -resp_text \
  -timeout 5
~~~

This command **sends network queries** when run. Never probe third-party systems without authorization; `*.example` URLs require lab-provided DNS/services. Depending on OpenSSL version, verifying delegated responders and chains may need extra flags; consult your version's manual.

### 18.3. OCSP Status Is Not the Only TLS Check

If OCSP returns `good` yet the TLS client reports **hostname mismatch**, fixing OCSP will not resolve it. Conversely, if hostname and trust anchor match yet OCSP returns `revoked`, **never ignore `revoked`** merely because the site loads when checks are disabled.

### 18.4. Checking OCSP Stapling on a TLS Endpoint

~~~bash
# Test only authorized endpoints; domain name is illustrative.
openssl s_client \
  -connect api.company.example:443 \
  -servername api.company.example \
  -verify_hostname api.company.example \
  -verify_return_error \
  -status </dev/null
~~~

Depending on OpenSSL/server support and TLS version, output may show **`OCSP response stapled`** or report no response sent. **Absence of a stapled response does not prove a certificate is revoked**; similarly, a stapled response present but unverified by the client is not sufficient proof.

## 19. Common Status-Checking Failures

| Symptom | Possible Cause | Priority Investigation |
| --- | --- | --- |
| OCSP responder timeout | DNS, routing, firewall, proxy, responder fault | Reachability from actual validator, HTTP status, responder telemetry |
| OCSP returns `unknown` | Responder unaware of `CertID`, wrong issuer/serial, sync lag | `CertID`, issuer hash, responder scope, CA database |
| OCSP returns `revoked` for active cert | Actually revoked, sync bug, wrong cert deployed | Serial/issuer, `revocationTime`, data source, change tickets |
| Invalid response signature | Wrong signer, wrong chain/EKU, altered data | Responder certificate, OCSP signature, delegation rights |
| OCSP `good` yet client TLS fails | Hostname, trust anchor, expiry, EKU, or handshake issue | Separate revocation from path/hostname validation |
| CRL download fails | Wrong CDP, firewall block, proxy fault, publishing down | URL, DNS, access rules, endpoint status |
| CRL past `nextUpdate` | CA publishing failure or bad caching | `thisUpdate`/`nextUpdate`, CRL Number, publication schedule |
| Serial in CRL yet system allows | Checking disabled, wrong CRL loaded, bad soft-fail | Client policy, logs, actual CRL source used |
| Only some clients report `revoked` | Different trust stores, caches, profiles, or endpoints | Client version/policy, timestamps, chain, status source |
| Must-Staple enabled, mass client errors | Unstable stapling or expired response | Staple freshness, TLS Feature support, edge replicas |
| Mass EAP-TLS/VPN failures | RADIUS/gateway cannot reach responder/CRL | PKI dependencies, fail mode, pre-tunnel reachability |
| Cert revoked yet active sessions persist | TLS session or authorization not re-evaluated | Session lifetime, reauth/revocation, app policy |

### 19.1. “OCSP Good Yet Browser Warns of Danger”

Never ignore a browser warning merely because OCSP says `good`. Check **SAN, hostname, trust store, signature, algorithms, system time, and browser policy**. OCSP is a status check and never overrides other failures.

### 19.2. “CRL Unreachable Yet App Still Connects”

This may reflect **soft-fail**, a still-valid cached CRL, or CRL checking not actually enabled. Confirm **which exact mechanism allowed the connection** before making security claims.

### 19.3. “Revoked Yet Some Clients Still Allow It”

Causes to investigate:

- Client does not enable revocation checking for that connection type.
- Client holds a CRL or OCSP response **still inside its cache window**.
- A site's responder or cache has not received the update.
- Certificate is served on another endpoint with a different chain or serial.
- Client soft-failed when unable to reach the status source.
- An already-established TLS/mTLS session was not terminated or re-checked.

Certificate revocation **does not automatically sever established connections**. Distinguish blocking **new sessions** from terminating **existing sessions** in your incident response plan.

## 20. Logging and Monitoring CRL/OCSP

To verify revocation defenses work, SOC/NOC/PKI need visibility into both **status-source health** and **client validation decisions**.

| Metric Group | Examples to Monitor | Why It Helps |
| --- | --- | --- |
| CRL publication | Last issue, `nextUpdate`, CRL Number, sign/publish errors | Prevents stale revocation lists |
| CRL distribution | HTTP availability, latency, size, download errors | Verifies client → CDP path |
| OCSP responder | Good/revoked/unknown counts, error rate, timeouts, CPU, cache hit | Detects responder or data faults |
| OCSP freshness | `thisUpdate`, `nextUpdate`, remaining validity | Prevents serving expired responses |
| OCSP stapling | Staple present/valid, refresh failures, edge coverage | Confirms proxies/CDNs refresh staples |
| Client validation | Allow/deny by reason, trust/hostname/revocation | Separates wrong-CA from revoked |
| VPN/RADIUS/mTLS | Failures due to status source, cert serial/issuer | Isolates authentication impact |
| PKI lifecycle | Key compromise, CA rollover, revoked serials, change tickets | Root-cause analysis and tracking |
| Service health | TLS handshake failures, login success, business availability | Balances security and availability |

### 20.1. Synthetic Log Example

~~~json
{
  "timestamp": "2026-11-28T15:40:00+07:00",
  "environment": "synthetic-training",
  "service": "admin-vpn-gateway",
  "verifier": "vpn-certificate-validator",
  "certificate": {
    "issuer": "Lab Issuing CA",
    "serial": "0A1F22",
    "fingerprint": "synthetic-fingerprint-not-a-real-certificate"
  },
  "certificate_path_validation": "pass",
  "revocation_source": "ocsp",
  "ocsp_response_signature": "valid",
  "ocsp_certificate_status": "revoked",
  "ocsp_revocation_time": "2026-11-28T14:55:00+07:00",
  "freshness": "acceptable",
  "policy_decision": "deny",
  "policy_rule": "vpn-client-cert-revoked-deny",
  "note": "Training data only, not a real event"
}
~~~

Logs must clearly separate **verified status evidence** from the **policy decision**. If an OCSP fetch times out and triggers soft-fail, never log **`ocsp_certificate_status: good`** because the responder never confirmed it.

### 20.2. Sensitive Data

Serials, issuers, device identifiers, and authentication details can link to individuals or assets. Log only necessary fields, enforce retention limits, and apply log RBAC. Never log **private keys, tokens, passwords, OTPs**, or full user traffic payloads just to prove OCSP/CRL works.

## 21. Incident Response Workflow for Compromised Certificates or Keys

### Phase 1 – Scope and Evidence

1. Record serial, issuer, SAN, asset owner, private key locations, and where the certificate is presented.
2. Determine scope: **one leaf**, a group of client certs, or an entire **issuing CA**.
3. Preserve access logs, issuance records, deployment logs, and key-exposure artifacts.
4. Audit who has permissions over the CA, responders, HSM/KMS, and secret stores.
5. Identify which apps/clients **actually check** CRL/OCSP rather than assuming CA support suffices.

### Phase 2 – Containment and Revocation

1. For a compromised leaf private key, prepare a **new key pair** and matching new certificate.
2. Revoke the old certificate at the CA **per authorized procedure**.
3. Confirm `revoked` status appears at responders/CRLs with valid signatures and freshness.
4. Rotate keys/certificates across all endpoints and verify what is actually served live.
5. For user or privileged sessions, execute **account/session/token revocation** separately in IAM.
6. On CA compromise, activate the CA-level PKI recovery plan: revoke/replace CA, update trust stores, reissue downstream certs, and coordinate wide dependencies.

**Never assume revoking an intermediate CA works identically to revoking a leaf.** Clients evaluate CA revocation differently per profile, and altering trust anchors/paths can trigger wide outages.

### Phase 3 – Post-Action Verification

- Lab clients confirm the old certificate is **rejected** per policy.
- New certificate with matching identity is **accepted**.
- All CDN/LB/reverse-proxy endpoints swapped certificates and reloaded.
- Responders, CRLs, and OCSP staples are fresh and reachable.
- VPN, RADIUS/EAP-TLS, mTLS APIs, and cloud workloads suffer no unintended disruption.
- Telemetry/detection confirms the old private key is no longer deployed or misused.

### Phase 4 – Lessons Learned

Review private-key protection, issuance privileges, certificate lifetimes, CRL/OCSP signing, responder availability, revocation SLAs, and end-to-end testing. Measure **elapsed time from revocation decision to actual client rejection**.

## 22. Safe Lab Testing

Test only against **CAs, OCSP responders, CRLs, TLS endpoints, and clients you own or are authorized to test**. Never disrupt public OCSP/CRL services, cause third-party outages, or direct real users to test endpoints.

### 22.1. Test Matrix

| Code | Scenario | Expectation |
| --- | --- | --- |
| T-01 | Leaf issued by lab CA, unrevoked, valid chain/hostname | Connection allowed per policy |
| T-02 | Leaf revoked by lab CA, OCSP reports `revoked` | Client rejects, logs exact source/status |
| T-03 | Fresh lab CRL lists leaf serial | CRL check rejects certificate |
| T-04 | Fresh CRL omits leaf, matching issuer/scope | Revocation check passes within CRL scope; path/hostname still checked |
| T-05 | CRL expired per freshness policy | Not assumed unrevoked; fail mode applied |
| T-06 | Validly signed CRL from a different issuer | Wrong CRL ignored rather than used for verdict |
| T-07 | OCSP responder returns `unknown` | Client handles explicitly, never treats as `good` |
| T-08 | OCSP response tampered post-signing in lab | Validator detects invalid signature |
| T-09 | OCSP `good` response stale per policy | Rejected as fresh status |
| T-10 | OCSP `good` yet leaf mismatches hostname | Client still rejects for hostname mismatch |
| T-11 | OCSP `good` yet leaf from untrusted CA | Client still rejects unknown CA |
| T-12 | OCSP responder offline **in isolated lab** | Hard/soft fail and alerts operate as designed |
| T-13 | Edge has valid OCSP stapling response | Supporting client receives and validates response |
| T-14 | Edge serves expired staple or wrong `CertID` | Supporting client checks and rejects per policy |
| T-15 | mTLS gateway validates revoked client cert | Client rejected; old sessions handled per runbook |
| T-16 | RADIUS/EAP-TLS encounters unreachable CRL/OCSP | Auth error/recovery follows approved fail mode |
| T-17 | Base + delta CRL in supporting lab PKI | Validator merges data and scope accurately |
| T-18 | Two edge replicas hold differing staple states | Monitoring detects skew and triggers refresh |

### 22.2. Evidence to Preserve

- Lab CA/PKI versions, leaf serials, and issuers.
- Actual client trust store and verification policy.
- Signed CRL/OCSP artifacts with `thisUpdate`/`nextUpdate`.
- TLS path/hostname validation outcomes separate from revocation outcomes.
- Policy allow/deny messages and logs from gateway/server/client.
- Cache locations and time elapsed until changes take effect.
- Legitimate service health after tightening policy and rollback readiness.

**A test suite passes only when both positive and negative tests succeed**, without breaking legitimate traffic outside lab scope.

## 23. Comprehensive Scenario: VPN Logins Fail After CA Migration

An enterprise uses client certificates for admin VPN access. After rotating the intermediate CA and migrating the OCSP service, many employees fail to log into the VPN. The primary gateway logs **`certificate status unavailable`**, while users routed to the backup gateway still succeed.

### 23.1. Hypotheses to Evaluate

1. **Network path:** primary gateway cannot reach the new OCSP responder due to ACL/proxy/DNS.
2. **Trust:** gateway does not yet trust the new CA chain or delegated responder signer.
3. **Data:** `CertID`/issuer mismatch, un-updated responder data, or `unknown` replies.
4. **Freshness:** cached response on primary expired while backup holds another cache entry.
5. **Time:** primary gateway clock skew marks OCSP responses not-yet-valid or stale.
6. **Policy:** primary gateway uses hard-fail while backup uses soft-fail or an older policy version.
7. **Client certificates:** some devices genuinely hold expired, revoked, or broken-chain certs.

### 23.2. Investigation Order

1. Record start time, gateway, lab user/session, issuer/serial, error message, and policy version.
2. Check trust anchors, issuing CA, and responder signing authority.
3. Inspect response freshness, status, and signature for the tested certificate.
4. Verify DNS, firewalls, proxies, and reachability from each gateway to the responder.
5. Diff configurations between primary and backup gateways.
6. Test one unrevoked lab cert and one revoked lab cert before and after fixes.
7. Monitor VPN login success rates and legitimate user access.

### 23.3. Mitigation Decisions

If a firewall blocks the approved OCSP URL, update the exact rule under change control. If the responder signs improperly or lacks gateway trust, fix responder/CA chain config. If a client cert is genuinely revoked, **never flip it to `good`** to restore service.

Do not solve this by **disabling all revocation checking for admins** without risk review and approval. Rely on tested redundancy/rollback plans, or strictly time-boxed emergency measures if genuinely required.

### 23.4. Recovery Confirmation

- Valid certificates log in with proper permissions.
- Revoked certificates remain rejected.
- Both gateways align on policy, responder access, and trust stores.
- No unexplained `status unavailable` errors persist.
- Session and group authorization remain enforced per security requirements.

**Lesson:** availability of PKI revocation endpoints is part of VPN reliability; security must be verified by **both blocking revoked certs and sustaining valid user access**.

## 24. Common Mistakes

| Mistake | Why It Is Risky | Correct Practice |
| --- | --- | --- |
| “Unexpired means unrevoked” | Revocation happens before Not After | Check status per policy |
| “OCSP `good` proves the website is safe” | `good` skips hostname, key compromise, malware | Enforce independent path/hostname/TLS/app checks |
| “Absent from any CRL means `good`” | CRL must match issuer, scope, signature, freshness | Verify the exact applicable CRL |
| “OCSP `successful` means certificate `good`” | Protocol status differs from certificate status | Inspect `SingleResponse` and actual status |
| “Having OCSP/CDP URLs means the app checks them” | URLs are metadata; clients may never query | Verify client features and validator logs |
| “CRL fetched over HTTPS needs no CRL signature check” | Transport does not prove CRL authority | Verify CRL signature and scope |
| “A signed OCSP response lasts forever” | Revocation changes over time | Check `thisUpdate`/`nextUpdate`/cache policy |
| “Hard-fail is always better without HA” | Responder outages break VPN/Wi-Fi | Pair strictness with HA and availability plans |
| “Soft-fail means `revoked` is allowed” | Mixes unreachable lookups with verified revocations | Separate evidence results from fail modes |
| “Stapling ensures every client verifies” | Support/enforcement varies by client and TLS version | Check actual client behavior and telemetry |
| “Just turn on Must-Staple” | Stale staples break connections | Ensure automation, HA, and support testing first |
| “Revoking a cert kills all open sessions” | Sessions may stay valid until reauth | Manage sessions/tokens separately |
| “Revoking a CA is just like revoking a leaf” | Broad trust-chain impact and policy differences | Use CA incident and trust-store rollout plans |
| “Log OCSP timeout as `good`” | No status evidence was obtained | Log `not-checked`/`unavailable` truthfully |
| “Testing from an admin workstation suffices” | Clients/gateways in other zones have different routes | Test from each real enforcement point |
| “Devices use TLS so firewalls/DNS/IAM aren't needed” | TLS does not grant privileges or protect every layer | Maintain defense in depth |

## 25. Self-Check Questions

### Question 1

A certificate is valid for another 90 days yet was revoked by the CA today. Will checking Not After catch this?

**Hint:** No. Not After only bounds time; you need revocation evidence or matching management controls.

### Question 2

Why cannot a CRL from CA X determine the status of a certificate issued by CA Y?

**Hint:** CRLs have specific issuers, signing authority, and scope; serial numbers are only part of identification.

### Question 3

How do OCSP statuses `good`, `revoked`, and `unknown` differ? Why does `good` not prove a certificate was validly issued?

**Hint:** OCSP reports revocation status according to the responder; clients still need path/hostname validation and policies.

### Question 4

How does OCSP protocol status `successful` differ from certificate status `good`?

**Hint:** One describes protocol request/response processing; the other describes a specific certificate.

### Question 5

A validly signed OCSP response has passed its `nextUpdate`. Can it be treated as fresh indefinitely?

**Hint:** No. Check timestamps, cache policy, and fail mode.

### Question 6

How does OCSP stapling improve privacy and performance? Does it fix a revoked certificate?

**Hint:** The server delivers a signed response, avoiding direct client responder queries; a revoked status must still be enforced.

### Question 7

If a revocation endpoint is unreachable, what trade-off separates soft-fail and hard-fail?

**Hint:** Security against missing status information versus service availability.

### Question 8

Why must VPN gateways and RADIUS servers reach CRL/OCSP endpoints even when user traffic is not yet flowing?

**Hint:** Certificate validation may happen before the VPN tunnel or Wi-Fi network access is granted.

### Question 9

A client certificate was revoked, yet an mTLS API still has open sessions. What else is required beyond publishing revoked status?

**Hint:** Revoke/reauthorize sessions and app permissions per runbook; certificate revocation does not sever all active links.

### Question 10

A leaf is signed by a trusted CA, has a matching SAN, and OCSP says `good`, yet the server's private key leaked. Can you conclude the server is safe?

**Hint:** No. OCSP `good` reflects responder state; execute incident response, key rotation, and revocation where appropriate.

### Design Exercise

An enterprise runs a **public HTTPS API**, **admin VPN**, **Enterprise Wi-Fi EAP-TLS**, **service-to-service mTLS**, and an **internal PKI**. Perform the following:

1. Diagram the CA, issuing CAs, CRL distribution, OCSP responders, and certificate-validating entities.
2. Build a matrix: **service → cert type → verifier → status source → fail mode**.
3. Distinguish **`revoked`, `unknown`, `stale`, `not-checked`, and `good`** in system logs.
4. Propose publication cycles, monitoring, and cache/freshness bounds for CRL or OCSP by service risk tier.
5. Explain required network paths across zones, especially pre-tunnel VPN and pre-access Wi-Fi devices.
6. Design at least **six positive/negative tests**, including revoked cert, wrong-issuer CRL, OCSP `unknown`, responder unavailable, stale stapling, and wrong-hostname cert.
7. Write a runbook revoking a VPN admin's private key and verifying the old cert is blocked **on both primary and backup gateways**.
8. Explain why OCSP/CRL cannot replace **TLS hostname validation, IAM, app authorization, firewalls, IDS/IPS, and DNS security**.

**Pass criteria:** systems use status data only from **trusted sources, matching certificate, right scope, and sufficient freshness**, behave transparently when status sources fail, and avoid breaking legitimate connections needlessly.

## 26. Key Takeaways

- **CRL and OCSP supply revocation status evidence**, forming one part of certificate checking alongside trust chain, SAN/hostname, EKU, validity, and handshake proof.
- **CRLs are signed lists scoped by issuer**, while **OCSP returns status for a `CertID`**; both demand verifying signatures, authority, and freshness.
- **OCSP `good` does not prove proper issuance, an uncompromised private key, or a benign site**; `revoked`/`unknown` must be separated cleanly.
- **OCSP response `successful` differs from `good`**, and omission from a CRL is meaningful only if the CRL matches the certificate and is fresh.
- **OCSP stapling reduces direct client responder queries**, though support, Must-Staple, and client enforcement vary.
- **Soft-fail/hard-fail balances security and availability**; never convert an unavailable lookup into `good`.
- **PKI status endpoints must be designed alongside firewalls, segmented networks, VPNs, RADIUS/EAP, and cloud**, since verification needs network reachability from the verifier's vantage point.
- **Revocation does not kill existing sessions**: manage sessions/tokens, permissions, and key-replacement workflows separately.
- **Monitor CRLs, OCSP, caches, signatures, responders, TLS handshakes, and app outcomes**; test both valid and revoked certificates in authorized labs.
