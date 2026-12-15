# Certificate Revocation in Machine Identity Lifecycle Management and IAM

## 1. What Is Certificate Revocation?

**Certificate revocation** is the act of declaring that a digital certificate **must no longer be trusted before the expiration timestamp written on the certificate**, typically because its private key was compromised, the identity or relationship is no longer valid, the workload was decommissioned, or a Public Key Infrastructure (PKI) incident occurred.

In **Machine Identity** management, X.509 certificates commonly authenticate **servers, applications, services, workloads, devices, and mTLS connections**, and sometimes serve as the basis for identifying machines calling APIs. Revocation informs certificate verifiers (*relying parties*) that a certificate still within its `notBefore–notAfter` window **should no longer be accepted**.

For example: service `payment-worker` uses an mTLS client certificate with two months remaining validity to call a payment API. When the private key leaks into logs, Security requests the CA to revoke the certificate. Yet the job is unfinished if the target API **does not check CRL/OCSP**, caches stale status, or keeps TLS connections open that were authenticated prior to revocation.

**Core takeaways:**

- **Certificate issued:** the CA signed the certificate.
- **Certificate valid by time:** the certificate sits within its validity interval.
- **Certificate revoked:** the CA or relevant trust authority recorded the revocation decision.
- **Revocation published:** status data is retrievable by relying parties.
- **Revocation enforced:** target systems actively reject the revoked certificate.
- **Access terminated:** associated sessions, tokens, and permissions are handled within scope.

Never collapse these distinct states into a single `REVOKED` flag.

### 1.1. Why Does This Topic Tie Into the IAM Lifecycle?

Under **Joiner–Mover–Leaver (JML)**, a certificate may belong to an employee-managed workload, a user-assigned device, or a technical team's service account. When subjects, owners, duties, or trust levels change, certificate usage rights and **effective target access** must be re-evaluated.

This bridges **PKI, machine identity, IdP, IAM/IGA, PAM, RBAC/ABAC, service accounts, auditing, and reducing residual access**.

## 2. Digital Certificates, Private Keys, and Machine Identity

An X.509 certificate typically contains:

| Component | Role | Significance for Revocation |
|---|---|---|
| **Subject/SAN** | Identifying data attested by the CA per policy | The certificate may no longer represent a valid workload |
| **Public key** | Public key bound to the certificate | If the matching private key leaks, remediation is required |
| **Issuer** | CA that signed the certificate | Determines authority and serial scope |
| **Serial number** | Unique serial within the issuer's scope | Primary lookup key during revocation |
| **`notBefore`/`notAfter`** | Time validity window | Revocation happens prior to expiration |
| **Key Usage/EKU** | Intended cryptographic/application uses | Relying parties must check intended purpose |
| **Authority Key Identifier** | Identifies the issuer's signing key | Prevents issuer confusion across complex chains |
| **CRL Distribution Points** | CRL fetch location if included | Where to look up revocation lists |
| **Authority Information Access (AIA)** | May specify OCSP/CA issuer access | Aids live status queries |
| **Signature** | Issuer signature protecting certificate data | Does not prove the certificate is unrevoked |

**The private key is not stored inside the public certificate.** It is generated and protected in key management systems: applications, secrets managers, KMS/HSM, TPM, or similar mechanisms.

### 2.1. Machine Identity Is Not a PEM File

A machine identity may be:

- Workload `svc-payment-worker`.
- A certificate Subject/SAN carrying a service identifier.
- A SPIFFE ID bound to a workload.
- A device with a hardware-bound identity.
- A cloud or cluster service account.
- A registration entry in a service catalog/CMDB.

One identity can span **multiple certificate versions**. Changing certificates does not automatically require changing the identity ID or business permissions; conversely, **revoking one certificate** does not automatically delete all other credentials belonging to that identity.

## 3. Revocation vs. Expiration, Key Rotation, and Deleting Certificates

| Concept | Action | How Relying Parties Know |
|---|---|---|
| **Expiration** | Certificate passes `notAfter` | Checking time validity |
| **Revocation** | Revoking trust prior to `notAfter` | Configured CRL/OCSP or equivalent mechanism |
| **Certificate renewal** | Issuing a new cert, same or new key per policy | Target validates new cert; old cert retains its own state |
| **Key rotation/rekey** | Replacing private/public keys | Issuing new certificate bound to the new key |
| **Service disable** | Stopping workload/identity in control plane | Policy/issuer/target must enforce |
| **Trust-store change** | Updating trusted CAs/trust anchors | Relying parties update trust config |
| **File deletion** | Deleting cert/private key files on one machine | Does not prove other copies are gone |
| **Session termination** | Closing already-authenticated connections | Endpoints, gateways, brokers must execute |
| **Permission revoke** | Removing RBAC/ABAC/entitlements | Backend enforces permissions; cert may remain valid for other purposes |

**Issuing a new certificate does not automatically revoke the old certificate.** If the old cert leaked, you must reissue and **enforce revocation** via supported mechanisms. When urgent immediate cutoff is needed and relying parties do not check revocation, apply an **additional blocking layer** at gateways/APIs/meshes or trust policies.

## 4. Scenarios Requiring Revocation

Common reasons include:

1. **Private key compromise:** private key leaked or stolen.
2. **Machine or workload compromise:** host, container, runner, or device hijacked.
3. **Service decommission:** workload permanently retired.
4. **Ownership/affiliation change:** certified subject or organizational link changed and no longer justified.
5. **Incorrect issuance:** wrong subject, SAN, EKU, or target issued.
6. **Certificate superseded:** old cert replaced per policy.
7. **CA compromise:** CA key or issuance pipeline compromised.
8. **Violation of trust policy:** certificate issued or used contrary to rules.
9. **Emergency containment:** must block an exploited machine authentication path.
10. **Device retirement/loss:** device holding certificate lost or disposed of.

### 4.1. Never Use Revocation as the Sole Tool

When a workload is compromised, revoking a certificate addresses only **one credential**. The attacker may still hold **API keys, OAuth tokens, PATs, SSH keys, sessions, roles, or vault credentials**. Incident response must inventory all related access paths.

### 4.2. Classifying Causes Helps Pick the Right Action

- Private key **possibly leaked**: treat old key as untrusted, issue a new key, never reuse.
- Service **transfers owner** while workload stays valid: may require **owner handover and permission review**, not necessarily revoking all running certs.
- Service **decommissioned**: revoke certs and remove other roles/trust/credentials; verify at targets.
- **CA compromised**: revoking individual leaf certs is insufficient; execute trust-anchor/issuing-CA replacement strategy.

## 5. PKI Architecture and Trust Flow

```mermaid
flowchart TD
    CA["Issuing CA / Certificate authority"] --> CERT["X.509 certificate + serial + issuer"]
    CA --> CRL["Signed CRL / delta CRL distribution"]
    CA --> OCSP["OCSP responder"]
    REG["Machine identity registry / service catalog"] --> IAM["IAM / IGA policy + owner"]
    IAM --> CA
    CERT --> W["Workload / Device with private key"]
    W -->|"TLS/mTLS handshake"| RP["Relying party / API / Gateway"]
    CRL --> RP
    OCSP --> RP
    RP -->|"Chain, EKU, SAN, expiry, revocation, authz"| DEC{"Accept?"}
    DEC -->|No| DENY["Reject / terminate according to policy"]
    DEC -->|Yes| AUTHZ["RBAC/ABAC/PBAC + resource checks"]
    AUTHZ --> AUD["Audit / monitoring"]
    CA --> AUD
    RP --> AUD
```

### 5.1. Who Decides Revocation, and Who Enforces It?

- **CA/PKI operator:** records certificate status and signs/publishes CRLs or serves OCSP per policy.
- **Certificate/service owner:** identifies causes and submits valid revocation requests.
- **IAM/IGA:** checks relationships, permissions, and JML duties.
- **Relying party:** **performs** certificate status checks and rejects where appropriate.
- **Gateway/mesh/API:** can add denylists, block principals, or terminate sessions.
- **Reconciliation/Audit:** proves CA **and** target states have converged.

**CA signing a CRL does not automatically push a disconnect signal to every client/server on the network.** Relying parties need mechanisms to refresh and enforce status.

## 6. Certificate Lifecycle State Model

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VERIFIED_IDENTITY: Attestation / owner / policy
    VERIFIED_IDENTITY --> ISSUED: CA signs certificate
    ISSUED --> ACTIVE: Deployed and trusted
    ACTIVE --> RENEWING: Near expiry / planned replacement
    RENEWING --> ACTIVE: New certificate verified
    ACTIVE --> REVOKE_REQUESTED: Compromise / retire / policy
    REVOKE_REQUESTED --> CA_REVOKED: CA records revocation
    CA_REVOKED --> STATUS_PUBLISHED: CRL/OCSP available
    STATUS_PUBLISHED --> ENFORCEMENT_PENDING: Relying parties updating
    ENFORCEMENT_PENDING --> REVOKED_VERIFIED: Target tests and session control
    ACTIVE --> EXPIRED: notAfter reached
    EXPIRED --> RETIRED: No longer trusted
    REVOKED_VERIFIED --> RETIRED
    RETIRED --> [*]
```

**This is a governance model**, not a universal CA state schema. Some PKIs publish status instantaneously; others issue short-lived certificates without per-leaf CRLs.

### 6.1. Never Skip States Without Evidence

- `REVOKE_REQUESTED`: ticket/API call exists only.
- `CA_REVOKED`: CA confirmed the cert is marked revoked in records.
- `STATUS_PUBLISHED`: revocation data published and checked for integrity/freshness.
- `ENFORCEMENT_PENDING`: some relying parties have not updated yet.
- `REVOKED_VERIFIED`: targets rejected the old cert within test scope, and live sessions were handled separately.

An incident may remain **`UNVERIFIED`** if a device is offline or a legacy API does not support revocation checks.

## 7. What Is a Certificate Revocation List (CRL)?

A **Certificate Revocation List (CRL)** is a CA-issued, signed list containing serial numbers of revoked certificates within an issuer's scope alongside timestamps and optional reasons in supported formats.

When verifying a certificate, a relying party can:

1. Build and validate the chain up to a trust anchor.
2. Identify the cert's CA/issuer.
3. Locate configured/published CRL sources.
4. **Verify CRL signature**, issuer, scope, and freshness.
5. Check the serial number of the certificate being verified.
6. Combine revocation status with SAN/EKU/time/policy checks.
7. Return the result to the enforcement component.

### 7.1. Key CRL Components

| Field/Concept | Meaning |
|---|---|
| **CRL issuer** | Authority issuing the list |
| **`thisUpdate`** | Timestamp when CRL data took effect/was generated |
| **`nextUpdate`** | Expected time of the next CRL update |
| **Revoked certificate serials** | Listed revoked certificates |
| **`revocationDate`** | Timestamp when revocation was recorded |
| **`reasonCode`** | Reason for revocation if present |
| **CRL signature** | Protects integrity of the list |
| **CRL Number** | Supports list versioning |
| **Issuing Distribution Point** | Can scope which certificates a CRL covers |
| **Delta CRL indicator** | Marks delta CRLs when used |

### 7.2. Limitations

- CRLs can grow large for high-volume CAs.
- CRLs must be **fetched and refreshed** per policy.
- Nodes holding stale CRLs continue accepting newly revoked certs.
- Skipping signature/scope validation enables spoofed or wrong-CA CRLs to mislead decisions.
- CRLs do not terminate previously authenticated connections.

**A CRL is not a global serial list**: serials must always be matched alongside their exact issuer/authority.

## 8. Base CRLs, Delta CRLs, and Distribution

Some PKIs deploy:

- **Base CRL:** full baseline list valid per issuance policy.
- **Delta CRL:** incremental changes since a referenced base CRL to reduce bandwidth.
- **CRL Distribution Point (CDP):** CRL URL/location embedded in certificates or configured externally.
- **CRL cache:** integrity- and freshness-verified local copy serving subsequent checks.

### 8.1. Delta CRLs Are Not Self-Sufficient

When using delta CRLs, relying parties must combine **matching-scope and matching-version base + delta**, never concluding absence from a delta alone means good standing.

### 8.2. Distribution Point Availability

- CRL endpoints must be reachable from every environment performing checks, including segmented networks if required.
- Monitor publication and distribution timing.
- Plan caching/offline behavior aligned with approved freshness.
- Never accept severely stale CRLs merely because a download endpoint failed when policy mandates fresh status.
- Never disable CRL checks because a firewall blocks the endpoint; design proper trusted paths.

### 8.3. CRLs in Internal Networks

In internal mTLS PKIs, CRLs may be served inside private networks. Having a CDP URL inside a cert **does not guarantee** every service can reach it or has revocation checking enabled.

## 9. What Is OCSP?

**Online Certificate Status Protocol (OCSP)** lets clients query the **revocation status of a specific certificate** from a trusted OCSP responder under response-validation rules.

Certificate-level responses typically include:

- `good`: the responder knows of no revocation for that cert per service semantics; **does not prove the cert was legitimately issued** in every context.
- `revoked`: the certificate is recorded as revoked.
- `unknown`: the responder does not know the certificate's status.

### 9.1. Conceptual OCSP Flow

```mermaid
sequenceDiagram
    autonumber
    participant W as Client / Workload
    participant RP as Relying party / TLS verifier
    participant O as OCSP responder
    participant CA as CA / Revocation database
    W->>RP: Present X.509 certificate
    RP->>RP: Verify chain, time, identity, EKU
    RP->>O: OCSP status query for issuer + serial
    O->>CA: Consult status/source as designed
    CA-->>O: Revocation status data
    O-->>RP: Authenticated response: good/revoked/unknown + timestamps
    alt Revoked
        RP-->>W: Reject authentication
    else Good and response valid/fresh
        RP->>RP: Continue authorization checks
        RP-->>W: Accept or deny by policy
    else Unknown/stale/unavailable
        RP-->>W: Apply explicit failure policy
    end
```

### 9.2. Fields to Verify

- Responder/signature authorization and chain.
- Certificate identifier matching issuer/serial.
- `producedAt`, `thisUpdate`, `nextUpdate` when present.
- Response scope, plus nonce when used and supported.
- Status `good`/`revoked`/`unknown`.
- Transport/timeout errors and fallback behavior.
- Cache TTL per policy and data freshness.

Never assume OCSP responders always reflect instantaneous real-time updates; understand **CA-to-responder propagation lag and caching policies**.

## 10. OCSP Stapling and Limitations in Machine Identity

**OCSP stapling** allows a server to attach an OCSP response directly during the TLS handshake, reducing direct client queries to the responder where supported.

### 10.1. Benefits

- Reduces OCSP query traffic from clients to responders.
- Can improve privacy since clients do not reveal visited endpoints to responders.
- Reduces client latency and network dependencies.
- Lets servers proactively refresh "stapled" status responses.

### 10.2. Limitations to Distinguish

- Not all TLS stacks, clients, servers, **mTLS client-certificate verifiers**, or service meshes support stapling uniformly.
- A stapled response still requires integrity, status, and freshness validation.
- Never accept an indefinitely stale stapled OCSP response.
- **TLS Feature / OCSP Must-Staple** applies only in compatible contexts and software; never assume all mTLS deployments enforce it.
- Stapling does not revoke or close already-authenticated sessions.

**Never treat OCSP stapling as a universal default for all machine identities**, particularly when certificates authenticate mTLS clients rather than only TLS servers.

## 11. CRL vs. OCSP: How to Choose and Combine

| Criterion | CRL | OCSP |
|---|---|---|
| Model | List of many revoked serials | Single-certificate status query |
| Data transfer | Potentially large, cached longer per policy | Smaller per-certificate response |
| Network dependency | Periodic list downloads | May require online queries or stapled responses |
| Freshness | Depends on CRL schedule and caches | Depends on responder, caches, and source sync |
| Offline capability | Can use signed, still-fresh CRLs | Harder without response caching or stapling |
| Privacy | Doesn't leak which cert is checked per lookup once fetched | Direct queries can reveal which cert is being validated |
| Scale | Large CRLs on high-volume CAs | OCSP responder must handle query load |
| Failure mode | CRL stale/unreachable | OCSP timeout, `unknown`, or stale response |

No choice is universally optimal. A system may combine **CRL, OCSP, short-lived certificates, trust-store updates, or additional deny controls** per risk model and technical capability.

### 11.1. "Not Listed in CRL" Is Insufficient if the CRL Is Stale

Verify the CRL matches the exact issuer and scope, has a valid signature, and is fresh before concluding a certificate is unrevoked.

### 11.2. "OCSP `good`" Does Not Replace Chain Validation

Even when OCSP returns `good`, relying parties must still validate **certificate chain, intended purpose, identity binding, and authorization**. OCSP does not confirm a service is allowed to call `payment:approve`.

## 12. Fail-Open, Fail-Closed, and Soft-Fail

When revocation status is unreachable, systems must decide whether **to deny or continue safely**.

| Policy | Behavior When Check Fails | Risk |
|---|---|---|
| **Hard-fail / fail-closed** | Reject cert when mandatory status proof is missing | Curbs revoked-cert abuse, yet can cause outages |
| **Soft-fail** | Proceeds despite certain fetch errors per policy | Newly revoked certs may still be trusted |
| **Controlled grace period** | Uses signed data within an approved window | Widens revocation latency |
| **Alternate check** | Falls back to approved CRL/OCSP or alternate source | Must maintain equivalence and freshness |
| **Local emergency deny** | Immediately blocks serial/identity at gateway while PKI converges | Requires distribution and update controls |

### 12.1. Never Use Soft-Fail to Bypass Security

For high privileges like **production admin, payment services, or IAM policy deployment**, failing open on revocation-check errors creates severe vulnerabilities. Risk policies must match sensitivity.

### 12.2. Hard-Fail Can Impact Availability

If an OCSP endpoint crashes, thousands of services may fail to open new connections under hard-fail. Solve this with **high availability, governed caching, redundant responders, readiness checks, monitoring, and runbooks**—never by disabling checks indefinitely.

### 12.3. Never Equate an HTTP Timeout With `"good"`

Distinguish:

- `GOOD`: valid, fresh response for the certificate.
- `REVOKED`: evidence the certificate was revoked.
- `UNKNOWN`: status cannot be determined.
- `UNREACHABLE`: connection failed.
- `INVALID_RESPONSE`: invalid signature/issuer/timestamps.

Error states **must never silently convert into `GOOD`**.

## 13. Revocation Checking in TLS/mTLS

When certificates authenticate TLS or **mutual TLS (mTLS)**, the verifier must combine multiple checks.

### 13.1. Logical Order

```text
1. Receive certificate chain from peer.
2. Build trust path to an authorized trust anchor.
3. Verify signatures, time validity, and Basic Constraints.
4. Verify Key Usage/EKU for server/client auth.
5. Verify hostname/SAN or workload identity binding.
6. Check revocation status per policy.
7. Reject if revoked or any verification requirement fails.
8. If valid, map principal and evaluate RBAC/ABAC/PBAC.
9. Emit minimal audit logs; never log private keys/tokens.
```

### 13.2. mTLS Authentication Does Not Grant API Permissions

A service holding a valid cert for `svc-report-reader` must not call `report:delete` just because mTLS succeeded. **Resource APIs/PEPs** must verify action, tenant, resource, and role.

### 13.3. Not Every TLS Stack Enables Revocation by Default

Verify the **actual configuration of runtimes, gateways, service meshes, and client/server TLS libraries**. A `"verify certificate"` checkbox often checks only chain/time without fetching CRLs/OCSP.

## 14. Java: What to Check When Using JSSE/PKIX

In Java applications, revocation checking can involve **JSSE, PKIX `CertPathValidator`, `PKIXParameters`, and `PKIXRevocationChecker`**, though exact behavior depends on **JDK, security providers, trust managers, and runtime configuration**.

### 14.1. Verifier Design Pseudocode

```java
// PSEUDOCODE: illustrates flow, not directly compilable Java API code.
CertificateDecision verifyPeerCertificate(
        X509Certificate[] peerChain,
        TrustPolicy policy,
        PeerIdentity expectedIdentity) {

    PkixResult chain = pkixValidator.validate(
        peerChain,
        policy.allowedTrustAnchors(),
        policy.requiredKeyUsage()
    );

    if (!chain.valid()) {
        return CertificateDecision.DENY;
    }

    if (!identityMatcher.matches(peerChain[0], expectedIdentity)) {
        return CertificateDecision.DENY;
    }

    RevocationResult status = revocationChecker.check(
        peerChain,
        policy.crlOrOcspSources(),
        policy.freshnessRequirements()
    );

    if (status == RevocationResult.REVOKED) {
        return CertificateDecision.DENY;
    }
    if (status != RevocationResult.GOOD && policy.mustHaveFreshStatus()) {
        return CertificateDecision.DENY;
    }

    return policy.authorizationEngine().evaluate(expectedIdentity);
}
```

The goal is **separating certificate validation, revocation checking, and authorization**. Production code must use properly configured, tested libraries rather than writing a PKIX verifier from scratch when trusted stacks exist.

### 14.2. Questions for Java Teams

1. Which JVM/JDK version, security provider, and truststore are used?
2. Is the client or server checking **which side's certificate**?
3. Is revocation checking genuinely enabled, and which CRL/OCSP is used?
4. Is revocation checked for **intermediate CAs** per policy?
5. Where are OCSP/CRL caches stored and with what TTLs?
6. Is `SOFT_FAIL` or equivalent enabled, and under what conditions?
7. Are hostname/SAN/EKU all strictly verified?
8. Do connection pools retain connections after a certificate is revoked?
9. Are there negative tests using genuinely revoked certs in test environments?
10. Are policy version, issuer/serial, and denial reasons audited?

### 14.3. Avoid Disabling Verification in Java

Workarounds like **an all-trusting `TrustManager`** or skipping hostname checks to "fix an OCSP error" are dangerous. Fix trust chains, endpoint availability, and policies instead of turning TLS into fake protection.

## 15. Certificate Revocation in Kubernetes and Service Meshes

Machine-to-machine traffic in Kubernetes or service meshes often uses **automated mTLS**, short-lived certificates, and internal CAs.

### 15.1. Components Requiring Governance

| Component | Risks to Monitor |
|---|---|
| Workload identity | Service/namespace/cluster IDs mis-mapped |
| Issuing CA | Mis-issued certs or compromised private key |
| Workload certificate | Copied or reused post-decommission |
| Mesh sidecar/proxy | Whether trust, revocation, and authz execute per policy |
| Certificate rotation agent | Whether new certs issue and old certs retire cleanly |
| Service discovery | Old endpoints continuing to receive traffic |
| Network policy | Paths bypassing the mesh or gateway |
| Long-lived connections | Holding old sessions after trust changes |

### 15.2. Never Assume a Mesh Supports Full CRL/OCSP

Many internal mTLS designs rely heavily on **short-lived certificates and rotation** instead of per-request CRL/OCSP lookups. Understand the real architecture:

- What is the cert TTL?
- Does the CA publish revocation status for leaf certs?
- Do proxies check it?
- Is there a way to **push deny policies/trust bundles** when a workload is compromised?
- Can existing connections be closed?

Without revocation checks, **remaining certificate validity** is an accepted risk requiring compensating controls.

## 16. SPIFFE/SPIRE and SVID Certificates

In **SPIFFE**, a workload may hold an identity such as:

```text
spiffe://example.org/ns/payments/sa/payment-worker
```

An **X.509-SVID** binds the workload identity to a short-lived certificate per issuance rules; **SPIRE** is one system capable of issuing and rotating them.

### 16.1. Characteristics to Understand

- A SPIFFE ID is an **identifier**, not a permission.
- Attestation and trust domains require governance.
- SVIDs are time-bounded and rotated while workloads run.
- Many deployments do not rely on **per-SVID CRL/OCSP** to invalidate individual certificates.
- Halting issuance or deleting registration entries does not invalidate **existing SVIDs** prior to `notAfter`.
- Relying parties must validate trust bundles and scoped authorization.

### 16.2. When Immediate SVID Blocking Is Needed

Platform-dependent actions may include:

- Blocking the service identity in mesh/API authorization policies.
- Revoking trust at issuer/trust-domain level if necessary and impact-assessed.
- Stopping/quarantining the compromised workload or node.
- Rotating keys/certs and terminating existing connections.
- Shortening TTLs for higher-risk workloads.
- Verifying relying parties received policy updates.

**Never promise "instant SPIFFE certificate revocation"** if the architecture lacks a matching revocation-checking mechanism.

## 17. Cloud PKI, Private CAs, and Off-Network Devices

An organization may obtain certificates from:

- Public CAs for TLS servers.
- Enterprise/private CAs for internal mTLS.
- Cloud private CAs/managed certificate services.
- Endpoint/device PKIs.
- Service mesh or platform CAs/issuers.
- IoT/OT-specific CAs.

### 17.1. Key Differences

Public TLS certificates and internal client certs differ in **issuance rules, lifetimes, CRL/OCSP endpoints, and client behavior**. Never assume public CA rules apply identically to private PKIs.

### 17.2. Frequently Offline Devices

IoT/OT devices may lack OCSP reachability when needed. Design **revocation status distribution, bounded caches, gateway checks, or quarantine** aligned with safety and availability needs. For critical control systems, evaluate fail modes ahead of time rather than blindly accepting all certs during network loss.

### 17.3. Certificate Pinning Does Not Replace Revocation

Pinning binds keys/certs, yet if **the pinned certificate's private key leaks**, the system still must update pins/trust and reject the old certificate. Poorly managed pinning causes outages on rotation.

## 18. CA Compromise and Trust-Anchor Changes

**CA private key compromise** differs fundamentally from a leaf certificate compromise.

### 18.1. Why Revoking One Leaf Cert May Not Suffice

If an attacker controls an issuing CA, they can mint arbitrary certificates from that CA. Even if one specific serial is revoked, relying parties will still trust **other rogue certificates** signed by the compromised CA.

### 18.2. Actions Potentially Required

1. Identify the affected CA/trust domain and certificate set.
2. Halt issuance and isolate CA infrastructure.
3. Manage CA status per appropriate PKI mechanisms.
4. Issue/rekey under a fresh trusted CA.
5. Distribute new trust stores/trust bundles.
6. Remove trust in the compromised CA across relying parties.
7. Reissue workload certificates and transition traffic safely.
8. Inspect paths still trusting the old CA, nested/intermediate trust, and cached sessions.
9. Execute auditing, incident response, and recovery governance.

### 18.3. Root CAs Are Not "Revoked" Like Leaf Certs Everywhere

Trust anchors are local trust configurations; many verifiers **do not check root revocation the same way they check leaves**. When a root becomes untrusted, you must **update trust stores/anchors** rather than publishing a CRL expecting clients to drop root trust automatically.

### 18.4. Blast Radius Assessment

Rotating a CA can impact thousands of services. Phase the transition, support dual trust chains temporarily where safe and appropriate, test compatibility, yet avoid trusting a compromised CA longer than risk appetite permits.

## 19. Revocation Latency: From Decision to Enforcement

**Revocation latency** is the time from when an authoritative source determines a certificate must become invalid until relevant enforcement points actually reject it.

Milestones to separate:

| Milestone | Example | Not Yet Guaranteed |
|---|---|---|
| `t0_detected` | Key leak discovered | CA knows |
| `t1_requested` | Revocation request logged | CA processed |
| `t2_ca_revoked` | CA marked revoked | Status distributed |
| `t3_published` | Fresh CRL/OCSP published | Nodes updated |
| `t4_relying_party_updated` | Gateway/mesh fetched fresh status | Old connections closed |
| `t5_enforcement_verified` | Negative tests and readback pass | Unobserved targets are safe |
| `t6_sessions_terminated` | Target sessions closed | Non-certificate credentials also revoked |

### 19.1. Conceptual Formula

```text
end_to_end_revocation_latency =
    detection_to_request
  + CA_processing_delay
  + status_publication_delay
  + relying_party_cache_and_refresh_delay
  + enforcement_and_session_termination_delay
```

This is a **root-cause analysis model**, not an exact sum when tasks run in parallel.

### 19.2. Never Treat `"CA revoke API 200"` as the Final SLA

For a payment service, a 1-minute CA `SUCCESS` means little if proxies cache CRLs for 24 hours and keep old sessions alive. Base SLAs on **effective access cutoff**, not CA API response speed.

## 20. Caches, `nextUpdate`, and Revocation Data Freshness

CRL/OCSP caching improves performance and reduces availability coupling. However, caching creates a **window where revoked certificates remain trusted**.

### 20.1. Potential Cache Layers

- CRL caches in JVMs/proxies/gateways.
- OCSP response caches in clients, reverse proxies, or stapling servers.
- Trust bundle caches in service meshes.
- Authorization decision caches per service identity.
- Connection pooling / resumed TLS sessions.
- Token issuer / resource server caches.

### 20.2. Design Requirements

- Define risk-appropriate freshness limits.
- Never use expired responses past policy allowances.
- Monitor per-node cache refresh lag.
- Support cache invalidation or restarts/rotation when needed.
- On severe incidents, apply supplemental **deny controls** while caches converge.
- Log `status_source_version`, `thisUpdate`/`nextUpdate`, and policy for investigations.

**CRL/OCSP having a validity timestamp does not mean every relying party updated at that timestamp.**

## 21. Long-Lived TLS Connections, Session Resumption, and TOCTOU

Certificates are typically checked during **handshake establishment**. An authenticated mTLS connection can keep sending requests after its certificate is revoked unless the endpoint re-evaluates identity/authorization or terminates the connection.

### 21.1. Time-of-Check vs. Time-of-Use

```text
09:00 - Workload opens mTLS connection using cert A
09:05 - Private key A is exposed
09:06 - CA revokes cert A
09:07 - Gateway updated CRL and rejects NEW handshakes
09:08 - Old pooled connection may still be active
```

This demonstrates why **blocking new handshakes is insufficient** for existing connections.

### 21.2. Supplemental Controls

- Cap maximum connection/session ages for sensitive operations.
- Actively drain/terminate connections on key compromise.
- Enforce **live request-time authorization** at APIs where feasible.
- Bound session resumption/ticket lifetimes per risk.
- Push deny policies for compromised identities/serials where supported.
- Inspect access paths bypassing gateways/meshes.

### 21.3. Never Claim Full Cutoff From a Negative Handshake Test Alone

Testing a **new connection** with a revoked cert and seeing rejection is valuable evidence, yet **does not prove existing live connections lost access**. Verify session scope separately.

## 22. Certificate Revocation and RBAC/ABAC/PBAC

Certificates primarily answer **machine authentication**. Business permissions are governed by **authorization policy**.

| Layer | Example | Role |
|---|---|---|
| **mTLS/PKI** | `svc-orders` authenticated by cert | Verifies workload/peer |
| **CRL/OCSP** | Cert A unrevoked per verifiable status | Evaluates credential trustworthiness |
| **RBAC** | Service holds `order_reader` role | Defines allowed action groups |
| **ABAC** | Restricted to tenant A and project P1 | Constrains by attributes |
| **PBAC** | `order:read` policy + risk conditions | Governed access decision |
| **PEP** | API/gateway enforces `DENY`/`PERMIT` | Blocks actions at target |
| **Reconciliation** | Compares desired vs observed | Detects residual privileges |

### 22.1. Cert Revoked Yet Roles Remain

If the CA revokes cert A while `svc-orders` holds another unrevoked OAuth token, the workload or attacker can still call APIs via that token. Inventory and handle **all related credentials/roles**.

### 22.2. Role Revoked Yet Cert Remains Valid

In some systems, keeping a cert so a workload can authenticate for another purpose is valid once sensitive roles are removed. You do not always need to revoke every cert just to drop one permission, provided APIs **enforce authorization accurately**.

## 23. Joiner: Issuing Machine Certificates at the Right Time to the Right Identity

While "Joiner" usually refers to employees, IAM lifecycles also cover **establishing ownership and administrative access to machine identities**.

### 23.1. Service Onboarding Workflow

1. Service owner registers workload with ID, purpose, tenant, and environment.
2. Security/Platform approves source of trust, CA/profile, and access policy.
3. Verify machine/workload attestation.
4. Generate keys in a protected location per design.
5. CA issues certificate with appropriate SAN/EKU.
6. Workload receives cert over a protected channel without exposing private keys.
7. Relying parties trust the exact CA and enforce least-privilege authz.
8. Audit issuer, serial, expiry, owner, and targets.
9. Test that wrong SAN/expired/revoked certs are rejected.

### 23.2. New Staff Do Not Automatically Gain Private-Key Access

A Joiner granted a service-operator role does not automatically gain rights to **export private keys** or approve arbitrary certificates. Separate **service owner / credential operator / CA administrator** and check SoD.

### 23.3. Never Issue Certificates Before Workloads Are Trusted

If a pod/job/host lacks valid attestation evidence, the issuer must not issue a cert merely because the client declares `service_name=payment-service`.

## 24. Mover: Changing Owners or Service Functions

When an employee administering a service changes duties, govern **human permissions and machine cert lifecycles** independently.

For instance, engineer An moves from Payments to Reporting:

- IAM revokes An's rights to edit PKI policies or request certs for payment services.
- Service catalog updates owner/backup owner.
- Inspect private keys/keystores/CI tokens An could previously access.
- If exposure risk exists or shared keys were known, **rekey/reissue/revoke** per risk.
- Review API permissions of the payment service against its current purpose.
- If the service continues legitimately, avoid breaking running certs solely because the owner Moved.
- Reassign rotation/approval jobs from the former owner to the new owner.

### 24.1. Service-Side Mover

When a workload moves from project P1 to P2, its certificate SAN/identity, tenant binding, or roles may no longer fit. Determine:

1. Does service identity stay the same?
2. Do trust domain/namespace/issuer change?
3. Is a new cert needed with a different SAN or policy?
4. Should the old cert be revoked?
5. Have P1 access paths been revoked?
6. Do other sessions and credentials still carry P1 scope?

**Never merely add a new cert while leaving the old cert empowered.**

## 25. Leaver: Revoking Owner Access and Reducing Certificate Risk

When an employee Leaves, handle related components:

1. Disable IdP and revoke personal admin access to CA, vault, CI/CD, and service deployments.
2. Revoke PATs, API keys, SSH keys, and personal credentials.
3. Identify private keys, certificates, or keystores the person **could have copied**.
4. Rekey/reissue/revoke at-risk certificates per policy.
5. Hand over ownership of active service identities.
6. Never blindly shut down production services still holding valid purposes and new owners.
7. Review service groups/roles and target direct grants.
8. Verify old certs are rejected along paths requiring cutoff.
9. Reconcile independent sessions/tokens.
10. Retain offboarding evidence and open exceptions.

### 25.1. Never Confuse Human Leaver With Machine Decommissioning

Service `invoice-batch` may need to keep processing invoices after its engineer leaves. The right response is **transferring ownership and revoking personal access**, alongside rotating/revoking exposed credentials.

### 25.2. Leaver With Multiple Valid Engagements

A contractor finishes contract A while continuing contract B; identify **the exact scope tied to A**. Do not blindly revoke certs of services validly shared with B without basis, yet block all access paths violating contract A's policy.

## 26. Service Decommission and Revoking All Related Certificates

When a workload is retired, the workflow must cover:

| Object | Action | Evidence |
|---|---|---|
| Service catalog | Transition identity to retired | Owner/approval |
| Deployment | Stop workload, job, or endpoint | Deployment/readiness |
| Certificate inventory | List issuer+serial of active certs | Inventory snapshot |
| CA | Revoke leaf certs per policy | CA record/CRL/OCSP |
| Trust policy | Block identity from requesting new certs | Issuer registration/policy |
| API/mesh | Remove roles and block connections | Authorization/readback |
| Secret store | Revoke related keys/leases | Vault metadata and targets |
| Sessions | Terminate necessary connections | Session tracking |
| Tokens/API keys | Revoke at issuer/target | Target readback |
| Audit | Log source event and verification scope | Evidence correlation |

### 26.1. Preventing Reissuance Post-Decommission

A `RETIRED` workload may face stale jobs retrying cert requests. Issuers must check **live source of truth and current policy**, not last month's cert approval.

### 26.2. Deleting Certificate Files Is Not Offboarding

Copies of certs/keys may linger in images, backups, secret stores, or other pods. Revoking at the CA and blocking identity/permissions at relying parties mitigates use of those copies.

## 27. Incident: Private Key Leaked in a Pipeline

Suppose `payment-worker` uses mTLS cert A with 60 days remaining validity. A build log accidentally prints the private key, or an artifact leaks an unprotected keystore.

### 27.1. Timeline Scenario

```text
09:00 - Security finds leaked key for certificate A
09:02 - Credential owner + incident commander notified
09:03 - Gateway temporary deny for affected machine identity
09:05 - CA revocation requested for issuer + serial A
09:07 - CA records revoked, publishes updated status
09:09 - New key pair B issued through trusted channel
09:11 - Authorized workloads switch to B
09:13 - Critical relying parties reject A on new handshakes
09:15 - Existing A sessions drained/terminated
09:18 - Target policy and token paths reconciled
09:20 - Incident status VERIFIED within declared coverage
```

**All timestamps are hypothetical.** Real timings and sequence depend on systems; switching to cert B early or immediate quarantining may be needed to reduce risk.

### 27.2. Response Procedure

1. Confirm issuer, serial, subject/SAN, key version, and exposure scope.
2. Immediately restrict exposed credential paths via existing controls.
3. Request CA revocation with appropriate `revocation reason`.
4. Generate a **new private key**, never re-signing a new cert with the leaked key.
5. Distribute the new certificate to legitimate workloads.
6. Verify mTLS and authorization with B.
7. Check CRL/OCSP/trust/deny controls at relying parties.
8. Terminate active connections using A where needed.
9. Inspect other tokens, roles, and credentials on impacted hosts.
10. Scrub logs/artifacts/backups per retention/incident policy; never assume deleting logs makes the old key safe.
11. Record audits and fix leak root cause: logging, CI runners, file permissions, secret handling.
12. Close only after **negative tests show A rejected** across in-scope targets and remaining exceptions have owners.

### 27.3. Rollbacks Must Never Restore Compromised Keys

If deploying B hits an error, **never re-enable leaked private key A** to "save the service." Fix consumer/trust issues or issue a fresh key C per approved runbook.

## 28. Classifying Revocation Verification Evidence

To prevent false reporting, stratify evidence:

| Level | Evidence | What It Proves |
|---|---|---|
| **1. Requested** | Ticket, API request to CA | Revocation was requested |
| **2. CA recorded** | CA database/status response | CA recorded revoked status |
| **3. Published** | Updated CRL/OCSP, signed/fresh | Revocation data is retrievable |
| **4. Distributed** | Target fetched/received new version | Data reached target system |
| **5. Enforced** | TLS handshake with A rejected | New connections blocked at tested target |
| **6. Session handled** | Connection drain/terminate/readback | In-scope open sessions addressed |
| **7. Effective access verified** | Target action/permission checks | Target usage rights gone within scope |
| **8. Residual risk tracked** | Exception list with owner/deadline | Unchecked paths are not concealed |

### 28.1. Negative Tests Must Be Safe

Never test a revoked certificate by **executing real payments, deleting data, or editing production policies**. Use handshake tests, read-only/non-destructive permission checks, or appropriate test environments.

### 28.2. Evidence Does Not Cover Unchecked Systems

One gateway blocking A does not prove an internal API bypassing that gateway also blocks it. **Inventory relying parties** and explicitly state verification scope.

## 29. Certificate Inventory: Prerequisite for Accurate Revocation

To revoke certificates cleanly, know **which certificates exist, who uses them, which CA issued them, and where they live**.

### 29.1. Fields to Store

| Field | Purpose |
|---|---|
| `machine_identity_id` | Stable logical identity |
| `service_id` / `workload_id` | Consuming workload |
| `owner_team` / `business_owner` | Accountable parties |
| `issuer_id` / `authority_key_id` | CA and issuing key |
| `certificate_serial` | Cert identifier within issuer |
| `certificate_fingerprint` | Specific cert reference |
| `subject_san` | Certified identity |
| `key_usage` / `extended_key_usage` | Intended purposes |
| `issued_at`, `not_before`, `not_after` | Validity dates |
| `deployment_targets` | Where cert/key is installed |
| `status_source` | CA CRL/OCSP or other model |
| `revocation_policy` | Check mode, freshness/fail behavior |
| `last_status_check_at` | Most recent status check |
| `last_rotation_at` | Most recent replacement |
| `revoked_at` / `reason` | Revocation timestamp and cause |
| `verification_scope` | Verified relying parties |

**Never store private keys in the certificate inventory.** Store only references to key management locations if needed.

### 29.2. Discovering Unmanaged Certificates

Collect from CA issuance logs, service mesh inventories, authorized TLS scans, cloud cert stores, Kubernetes resources, IoT platforms, and app configs. Flag **`unknown owner`** or **`unobserved target`** instead of assuming safety.

## 30. Audit Logs for Certificate Revocation

A revocation audit event should connect:

- Business/incident reason.
- Identity and owner.
- Issuer + serial/fingerprint.
- Requesting human or system.
- Policy-compliant decision/approval.
- CA processing and publication timestamps.
- Relying-party statuses.
- Negative verification and session handling.
- Exceptions / unverified gaps.

### 30.1. Example Audit JSON

```json
{
  "event_id": "cert-revoke-2026-0117",
  "machine_identity_id": "svc-payment-worker",
  "certificate": {
    "issuer_ref": "internal-issuing-ca-02",
    "serial_ref": "7B3A1F",
    "fingerprint_ref": "sha256:<redacted-fingerprint>"
  },
  "reason": "keyCompromise",
  "source_event": "INC-2026-0281",
  "requested_at": "2026-11-23T09:05:00Z",
  "ca_revoked_at": "2026-11-23T09:07:00Z",
  "status_published_at": "2026-11-23T09:08:00Z",
  "relying_party_checks": [
    {
      "target": "payment-api-gateway",
      "verification": "OLD_CERT_REJECTED",
      "verified_at": "2026-11-23T09:13:00Z"
    },
    {
      "target": "legacy-payment-node",
      "verification": "UNVERIFIED",
      "owner": "legacy-platform"
    }
  ],
  "overall_status": "PARTIALLY_VERIFIED"
}
```

This is **synthetic data**, not a universal schema. Never put **private keys, bearer tokens, session cookies, or passwords** into audits.

### 30.2. Protecting Audits

- Restrict who can view/alter events.
- Record reason codes and valid source events.
- Enforce integrity controls, retention, and trusted timestamps.
- Never rewrite history to match final state.
- Monitor all certificate reissuances or trust-policy edits.

## 31. Certificate Reason Codes and Usage

Across X.509/CRL/PKI mechanisms, common **reason codes** include:

| Reason Code | Standard Meaning | Notes |
|---|---|---|
| `unspecified` | Detailed reason not specified | Record business context in governance system |
| `keyCompromise` | Entity's key compromised | Requires rekey; never reuse old private key |
| `cACompromise` | CA key compromised | Threatens all certs signed by that CA |
| `affiliationChanged` | Subject's organizational affiliation changed | Review owner/service scope |
| `superseded` | Cert replaced by another cert | Does not prove old cert is rejected at targets |
| `cessationOfOperation` | Subject ceased operations | Related to service decommissioning |
| `certificateHold` | Temporary hold/suspension where CA supports | Never treat as default permanent revocation |
| `removeFromCRL` | Delta CRL status-change code | Never an arbitrary "un-revoke" for leaked certs |
| `privilegeWithdrawn` | Privileges withdrawn | Not identical to target RBAC revocation everywhere |
| `aACompromise` | Attribute authority compromised | Applies to relevant PKI contexts |

### 31.1. Never Arbitrarily Reinstate a Compromised Certificate

If a private key leaked, **generate a new key and certificate**. Hold/remove-from-CRL mechanics follow specific rules and must never be used like an `Undo Revoke` button.

### 31.2. Never Confuse Reason Codes With Endpoint State

Recording `cessationOfOperation` at the CA does not mean the workload stopped or API roles were removed. **Separate verification** is required.

## 32. Certificate Revocation in OAuth/SSO and IdP

Certificates participate in diverse flows:

- TLS server certificates protecting HTTPS.
- mTLS client certificates authenticating services to APIs/authorization servers.
- Public keys/certificates verifying assertion or token signatures.
- Certificates bound to OAuth clients or proof-of-possession.
- Device/employee certificates authenticating to the IdP.
- Private PKIs for service meshes.

### 32.1. Non-Equivalent Mechanisms

| Mechanism | What It Handles | What It Does Not Automatically Do |
|---|---|---|
| **Revoke TLS client cert** | Blocks mTLS principal at relying parties | Does not revoke issued access tokens |
| **Revoke OAuth access token** | Resource server learns token is invalid | Does not revoke mTLS certificates |
| **Remove JWK signing key** | Changes signature verification trust | Differs from X.509 CRL/OCSP |
| **Disable IdP account** | Blocks logins/issuance per policy | Does not close all local SaaS sessions |
| **SCIM deprovision** | Disables/removes users/groups at target | Not a certificate revocation standard |
| **Rotate SAML signing cert** | Changes assertion signing trust | Does not automatically kill active SP sessions |
| **RBAC/ABAC role revoke** | Removes business permissions | Does not block cert use for other purposes |

### 32.2. Machine-to-Machine Does Not Necessarily Use Human SSO

OAuth client credentials and service-to-service mTLS authenticate **service principals**, not an SSO-authenticated human. Never use an operator's ID token as a long-lived service credential.

### 32.3. IdPs Using Client Certificates

If an IdP authenticates devices/users via certificates, Leaver lifecycles must coordinate **certificate revocation, account state, and sessions**. Revoking the cert alone does not guarantee all active access tokens or SaaS sessions terminate.

## 33. Reconciliation and Checking Residual Access

**Desired state** is what service catalogs/IAM and policies permit. **Observed state** is the real state of certs, trust, sessions, and permissions.

Example:

```text
Desired after service decommission:
  svc-payment-worker = RETIRED
  certificate A = REVOKED
  new certificate issuance = DISABLED
  active mTLS sessions = NONE
  API permissions = NONE

Observed:
  CA certificate A = REVOKED
  OCSP response = revoked
  payment-gateway = rejects A
  legacy-payment-node = has not refreshed CRL
  old mTLS connection = still active

Result:
  PARTIALLY_VERIFIED
  REMEDIATION REQUIRED for legacy node and session
```

### 33.1. Verification Sequence

1. Is the identity/owner/service lifecycle still valid?
2. What certificate status did the CA/issuer record?
3. Is revocation status properly published and fresh?
4. Do critical relying parties check status?
5. Is the old cert rejected on new connection attempts?
6. Are old connections/sessions handled?
7. Do independent API/DB/cloud permission paths remain?
8. Could stale jobs reissue certs/roles?

### 33.2. Never Delete Permissions Still Justified Elsewhere

If an API serves multiple services, decommissioning service A requires revoking **A's identity/cert/roles**, not deleting org-wide CA trust or service B's roles unnecessarily. Only CA compromise calls for broader trust replacement.

## 34. Idempotency and Stale Events During Revocation/Reissuance

Distributed PKI/credential orchestration queues often face **duplicate events, timeouts, and out-of-order jobs**.

### 34.1. Dangerous Example

1. Service A requests a fresh cert ahead of rotation.
2. System enqueues an `ISSUE_CERT` task.
3. Service A is found compromised and marked `SUSPENDED`.
4. CA revokes the old cert.
5. Queued issuance job runs and issues a fresh certificate for the suspended identity.

**Never execute issuance simply because an old request/approval remains in a queue.**

### 34.2. Controls

- Attach `source_event_id`, `service_version`, `policy_version`, `request_id`, and `idempotency_key`.
- Before issuance/renewal, read **live machine identity state**.
- For `SUSPENDED/RETIRED` services, deny issuance and mark the job `SUPERSEDED`.
- On revocation timeout, check CA/readback before retrying.
- Never revoke the wrong cert sharing a serial under a different issuer.
- Use optimistic concurrency and audit state transitions.
- Prioritize revocation for identities losing eligibility.
- Never promise end-to-end exactly-once semantics from queue idempotency alone.

### 34.3. Orchestration Pseudocode

```text
function revokeCertificate(certRef, sourceEvent):
    identity = loadAuthoritativeMachineIdentity(certRef.identityId)
    cert = loadCertificateByIssuerAndSerial(certRef.issuer, certRef.serial)

    if not sourceEvent.isAuthorizedFor(cert, identity):
        return DENY

    if cert.caStatus == REVOKED:
        continueToEnforcementVerification(cert)
        return

    result = ca.requestRevocation(cert.issuer, cert.serial, sourceEvent.reason)

    if result == TIMEOUT_OR_UNKNOWN:
        scheduleCaStatusReadback(cert)
        return PENDING

    publishRevocationStatusAndNotifyRelyingParties(cert)
    verifyOldCertificateRejectedAtCriticalTargets(cert)
    verifyRequiredSessionsTerminated(cert)
    recordEvidenceOrOpenExceptions(cert)
```

This is **illustrative pseudocode**, omitting full CA workflow/transaction handling. Every operation requires authorization and must not revoke certificates beyond scope.

## 35. Monitoring SLAs/KPIs for Revocation

| KPI | Question |
|---|---|
| **Certificate inventory coverage** | Do we know every active cert and its owner? |
| **Revocation request-to-CA time** | How long from decision until CA marks revoked? |
| **CA-to-publication latency** | How fast do CRL/OCSP update? |
| **Publication-to-enforcement latency** | How fast do relying parties fetch and enforce? |
| **Revoked-cert acceptance rate** | Do any targets still accept revoked certs? |
| **CRL/OCSP freshness compliance** | How many nodes hold fresh status data? |
| **OCSP/CRL error and timeout rate** | How reliable is status checking? |
| **Revocation verification coverage** | How many targets passed negative tests? |
| **Long-lived session cleanup time** | How long to close old connections? |
| **Private key exposure response time** | From key leak discovery to effective access cutoff? |
| **Unowned certificate count** | How many certs lack owners? |
| **Orphan certificates after decommission** | Retired workloads retaining certs/permissions? |
| **CA/trust bundle version skew** | Which nodes still trust invalid issuers? |
| **Expiry-related outage count** | How many disruptions came from expired certs? |
| **Failed reissuance after revocation** | Risk of incomplete rotation/deployment? |
| **Stale issuance task count** | Old jobs able to reissue credentials post-decommission? |

### 35.1. Never Measure Only `revoked_at`

CA `revoked_at` may be fast while **effective access** persists due to caching/connections. Measure **relying-party convergence and session cleanup**.

### 35.2. Risk-Based Thresholds

Never impose one fixed TTL, freshness limit, or revocation SLA on every system. Production payment APIs, internal logging services, and offline devices have different risk/availability trade-offs requiring policy- and evidence-based thresholds.

## 36. High Availability and Disaster Recovery for Revocation

Revocation checking is a security control with major **availability** impact.

### 36.1. Designs to Prepare

- Redundant, monitored CRL/OCSP endpoints.
- Timely publication of fresh CRLs.
- Signed status caching with explicit TTLs/policies.
- Redundant DNS/TLS/network paths for OCSP/CRL.
- Automated alerts ahead of `nextUpdate` expiration.
- Controlled recovery of CA signing keys and revocation databases.
- Protected backups/trust stores avoiding restoring stale states.
- Runbooks for issuer compromise.
- Emergency quarantine/revocation paths independent of failing channels.
- Periodic negative tests with revoked certs in suitable environments.

### 36.2. Restores Can Cause Unintended Revocation Rollbacks

Restoring a CA database from an older backup risks **losing recent revocation records**. During DR, reconcile revocation history, CRL numbers, and published state; never publish a CRL that "forgets" already-revoked serials.

### 36.3. Protecting the Management Plane

Permissions to issue certs, revoke, change trust bundles, or update OCSP responders are highly sensitive. Enforce **least privilege, SoD, approvals, admin MFA, and auditing** per policy.

## 37. Certificate Revocation Test Matrix

| Scenario | Expected |
|---|---|
| Valid cert, chain/SAN/EKU match, unrevoked | Evaluated onward against authorization policy |
| Expired cert yet OCSP returns `good` | Rejected due to time validity |
| Revoked cert with valid chain | Rejected when revocation check is required |
| CRL with invalid signature | Untrusted CRL; apply failure policy |
| CRL from another issuer | Never used to verify cert |
| Same serial under different issuers | Status never confused |
| CRL past freshness limit | Never treated as live status |
| Delta CRL missing base CRL | Never conclude `good` |
| OCSP response `revoked` | Reject |
| OCSP response `unknown` | Never equate to `good` |
| OCSP responder timeout | Enforce configured hard/soft-fail policy |
| Invalid OCSP signature | Reject response |
| Stale stapled OCSP | Reject as fresh proof |
| Client lacks stapling support | Never assume checked |
| mTLS cert lacks `clientAuth` EKU | Reject per intended purpose |
| TLS server cert hostname mismatch | Reject |
| CA-trusted cert without RBAC role | API returns `DENY` |
| Tenant A service cert calls tenant B resource | ABAC returns `DENY` |
| Gateway blocks new handshake while old connection stays live | Do not mark fully verified |
| Session resumption post-revocation | Tested per TLS stack/policy |
| CA revoke API returns 200 yet proxy holds stale cache | State remains `ENFORCEMENT_PENDING` |
| CA private key compromise | Trust-anchor/issuer remediation, not just revoking one leaf |
| Root CA removed from truststore | New connections reject chain per policy |
| Mesh uses short-lived certs without CRL | Document limitations and compensating controls |
| SPIFFE ID from unauthenticated header | Untrusted |
| Decommissioned workload with pending cert job | Job marked `SUPERSEDED`, no reissuance |
| Owner Leaver while service remains valid | Transfer owner, review secrets, avoid arbitrary deletion |
| Owner copied key before leaving | Rekey/revoke per risk |
| Service Mover to another tenant | Review SAN/trust/roles, revoke old scope |
| Cert copied from backup after revocation | Relying parties still reject |
| Legacy target lacks revocation checking | `UNVERIFIED`/risk exception + compensating controls |
| CRL endpoint blocked by internal network | Never blindly disable checks |
| Java `TrustManager` accepts all certs | Flagged as dangerous configuration |
| Negative test performs real production transaction | Prohibited; use non-destructive verification |
| Independent OAuth token stays valid after cert revocation | Detected and handled separately |
| SCIM disables User while device cert stays trusted | Do not consider all access revoked |
| DR restores old revocation database | Verify no revoked serials resurrect |
| Audit log contains private key | Treated as secret leak and remediated |
| Cert revoked yet issuing CA keeps mis-issuing | Check issuer registration/attestation |
| Emergency deny pushed to one region only | Measure version skew and coverage |
| Relying party lacks cert issuer/serial | Do not conclude status; inspect mapping |

## 38. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming unexpired cert means safe | Exposed keys stay usable | Revocation checking + incident response |
| Assuming CA `revoked` means all clients block | Stale caches/trust/connections persist | Enforcement verification |
| Issuing new cert while leaving old cert valid | Attacker uses old key | Revoke/rekey and negative tests |
| Deleting PEM only on one host | Other key copies stay valid | CA/target-side revocation |
| Treating OCSP `good` as AuthZ Permit | Service privilege escalation | Backend RBAC/ABAC/PBAC |
| Skipping issuer check when reading CRL serials | Cert mix-ups | Issuer+serial mapping |
| Using expired CRLs indefinitely | Accepts newly revoked certs | Freshness policies |
| Soft-failing privileged APIs | Bypass when OCSP fails | Risk-based fail modes |
| Hard-fail without HA design | OCSP outage causes service outage | Redundant status services |
| Disabling SSL verification in Java | MITM and spoofing | Fix chains/configuration properly |
| Confusing stapling with universal client cert revocation | mTLS keeps accepting old certs | Test actual stacks |
| Testing only new handshakes, ignoring active sessions | Residual access via connection pools | Terminate/drain and API authz |
| Thinking SPIFFE short-lived certs revoke instantly | Live cert window persists | TTL + deny/trust/quarantine |
| Revoking leaf on CA compromise | Attacker mints new rogue certs | Trust-store/issuer recovery |
| Relying solely on HRIS for machine identities | Bots lack owners | Service catalog/CMDB |
| Deleting service when owner resigns | Breaks legitimate production | Owner handoff |
| Failing to inventory all issuers/serials | Missed certificates | PKI/fleet inventory |
| Retrying issuance from stale tasks | Reissues certs for retired services | Live source/version recheck |
| Using `HTTP 200` as verified proof | Unknown if targets actually block | Readback/negative tests |
| Reusing compromised private key on reissuance | Attacker impersonates with new cert | Fresh rekey |
| Failing to audit trust-bundle changes | Hard to investigate CA compromise | Versioned governance |
| Ignoring tokens/PATs outside certificates | Attacker retains access paths | Broader credential inventory |

## 39. Revocation Design Checklist for Machine Identity

Before issuing or using machine certificates in production, check:

- **Inventory:** are issuer, serial, fingerprint, SAN, owner, and targets clear?
- **Issuance:** does the CA check attestation/workload identity and scope?
- **Private keys:** generated/stored securely, never casually logged/exported?
- **Trust:** do relying parties trust only approved CAs/trust domains?
- **Identity mapping:** do SAN/SPIFFE IDs or principals bind to the right workload/tenant?
- **EKU/Key Usage:** do certs match intended mTLS/server/client purposes?
- **Revocation method:** are CRL, OCSP, short-lived certs, or deny controls active?
- **Freshness:** are `thisUpdate`/`nextUpdate`, cache TTLs, and HA measured?
- **Failure mode:** do timeouts/unknowns follow approved policy?
- **Enforcement:** have gateways/meshes/Java/clients actually enabled checks and passed negative tests?
- **Sessions:** can open connections be closed when certs are revoked?
- **Authorization:** are RBAC/ABAC/PBAC checked independently?
- **JML:** do owner Joiner/Mover/Leaver workflows cover handover and known-key risks?
- **Decommission:** is new issuance blocked, old certs revoked, and other roles/credentials removed?
- **CA compromise:** is there a plan for trust-anchor updates and mass reissuance?
- **DR:** are restores protected against losing revocation records?
- **Audit:** are source events, actors, issuer/serial, and verification scope logged?
- **Reconciliation:** can CA and target status be read back across protected paths?
- **Stale jobs:** are old issuance/renewal jobs blocked post-suspension/retirement?
- **Metrics:** are end-to-end revocation latency and non-converged nodes measured?

## 40. Principles to Remember

**Certificate revocation is part of the machine identity lifecycle, not a single command that instantly erases all access.** A certificate is blocked effectively only when **revocation data is published, relying parties check and enforce it**, and independent at-risk sessions/credentials are handled.

Key principles:

1. **Separate identity, certificate, and private key:** one service can have many certificates/credentials over time.
2. **Revocation differs from expiry/rotation:** a new cert does not automatically invalidate the old cert.
3. **Check exact issuer + serial and chain:** serials are not globally unique.
4. **CRL/OCSP depend on conditions and freshness:** signature, status, cache, and freshness all matter.
5. **OCSP stapling is not universal:** especially for mTLS client certificates and diverse proxies.
6. **Fail behavior must be risk-based:** never fail open on status loss for privileged actions.
7. **Relying parties must enforce:** CA revocation is only partial evidence.
8. **Close existing connections too:** rejecting new TLS handshakes does not prove old sessions stopped.
9. **CA compromise requires replacing trust:** address the issuer/trust anchor, not one leaf cert.
10. **Short-lived certs limit exposure without instant revocation:** understand TTLs and platform models.
11. **Separate authentication and authorization:** a valid cert does not grant business rights.
12. **Connect JML:** owner changes differ from service decommission; control previously exposed credentials.
13. **Revoke across multiple credential types:** OAuth tokens, PATs, API keys, vault leases, SSH keys, and roles have separate lifecycles.
14. **Prevent stale issuance:** never reissue certs for suspended/retired workloads.
15. **Audit and reconcile within declared scope:** from CA request through negative tests, session handling, and effective permissions.

**Conclusion:** certificate revocation achieves security when an untrusted machine identity **genuinely cannot use its old certificate to authenticate or perform unauthorized actions**. Combining **PKI, CRL/OCSP, mTLS, workload identity, IdP, IAM/IGA, RBAC/ABAC/PBAC, service account governance, auditing, and Joiner–Mover–Leaver** ensures timely revocation, uninterrupted legitimate operations, and reduced **residual access**.
