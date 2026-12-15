# Certificate Revocation — Digital Certificate Revocation in Authentication

> **Chapter:** Certificate authentication  
> **Topic:** Certificate revocation  
> **Scope:** This lesson belongs to the SECURITY_AUTHENTICATION_FUNDAMENTALS module, exploring identity authentication via credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. This lesson focuses on how a PKI system declares a certificate no longer trusted before or after its expiration date, how verifiers check revocation status, and the impact on TLS/mTLS authentication.

## 1. What is certificate revocation?

**Certificate revocation** is the process by which an authoritative Certificate Authority (CA) or PKI system marks an issued certificate as **no longer acceptable before the expiration time recorded in the certificate**. Verifiers check revocation status to decide whether to continue trusting the certificate during an authentication attempt.

An X.509 certificate typically contains a public key, subject, issuer, serial number, validity period, intended usage, extensions, and the CA's signature. A valid signature only indicates that the certificate was signed by the corresponding issuer and its content has not been modified. It **does not prove that the certificate is still permitted for use**. The private key may have been compromised, a device may have been lost, an employee may have left the organization, or the CA may have discovered an error during issuance.

For example: an internal server has a client certificate used for mTLS authentication with an API. The server is compromised and the private key may have been copied. The organization asks the CA to revoke that certificate. Once policy takes effect, verifiers must reject the revoked certificate, even if its signature and expiration date are still valid.

**Revocation differs from expiration:**

- **Expiration:** the certificate naturally expires per its `NotAfter` field; verifiers reject it after that point.
- **Revocation:** a published or queried status announcing that the certificate is no longer trusted prior to expiration.
- **Suspension/hold:** some systems support a temporary hold state (e.g., reason code certificateHold); the certificate can be released from hold per PKI rules, unlike permanent revocation.
- **Reissuance:** issuing a new certificate does not automatically revoke the old certificate. If the old key carries risk, it must be explicitly revoked and its status checked.

### Learning objectives

After this lesson, learners will be able to:

1. Explain why a signed and unexpired certificate may still need to be rejected.
2. Distinguish expiration, revocation, suspension, and certificate replacement.
3. Describe CRLs, delta CRLs, OCSP, and OCSP stapling.
4. Design hard-fail/soft-fail policies based on risk and service type.
5. Understand detection, publication, caching, and distribution timing for revocation status.
6. Assess the impact of revocation on TLS, mTLS, client authentication, and internal systems.
7. Build procedures for compromised private keys, revocation, reissuance, monitoring, and testing.

## 2. Why does PKI need a revocation mechanism?

PKI establishes trust through certificate chains: the verifier trusts a trust anchor and validates intermediate certificates and the end-entity (leaf) certificate per policy. However, trust can change before a certificate expires.

Common scenarios requiring revocation:

| Scenario | Reason for revocation | Follow-up action |
| --- | --- | --- |
| Private key compromised or suspected copied | Attacker can sign or authenticate as the owner | Revoke quickly, replace keys, investigate blast radius. |
| Device/server lost or decommissioned | Control over key and operating environment is lost | Revoke device certificate, reissue if a replacement device is valid. |
| Employee leaves or changes roles | Identity/delegation tied to certificate is no longer appropriate | Revoke personal or device certificate, remove access in related systems. |
| Certificate issued with wrong subject/SAN | Identity in the certificate is wrong or over-scoped | Revoke and reissue with verified identity. |
| CA detects issuance or verification error | Certificate may not satisfy policy | Revoke per CA procedure, notify, and replace. |
| Algorithm/key no longer secure | Credential protection fails requirements | Revoke/migrate per crypto-agility plan. |
| Service or workload decommissioned | Credential is no longer needed | Revoke, securely delete keys, update inventory. |
| Intermediate certificate or CA compromised | May affect many certificates in the chain | Handle trust anchor/intermediate, update trust stores, and execute broad response. |

Revocation is part of the **credential lifecycle**. If an organization only issues and renews certificates without inventory, owners, key-loss reporting processes, and verifier status checks, PKI may continue accepting compromised credentials.

### Revoking a certificate does not erase permissions everywhere

A single certificate may be used to authenticate to multiple services. Revocation at the CA only provides a certificate status signal; each relying party must actually check and enforce that signal. Additionally, if an application already created a session or token after an earlier authentication, revoking the certificate **does not automatically cancel issued sessions/tokens**. Independent session, token, and permission revocation policies are required.

## 3. Where revocation sits in certificate verification

A verifier must not check only signatures. Certificate verification typically involves multiple conditions:

1. Build and validate the certification path to a configured trust anchor.
2. Check each certificate's signature, `NotBefore/NotAfter` validity, Basic Constraints, Key Usage, and Extended Key Usage.
3. Check subject/SAN and map identity per intended usage.
4. Check algorithms, key sizes, CA policies, and relying-party constraints.
5. Check revocation status of required certificates per policy.
6. Only after all conditions pass should the certificate be accepted to authenticate the principal.

~~~mermaid
flowchart TD
    A["Receive certificate chain"] --> B["Build path to trust anchor"]
    B --> C{"Signatures and path valid?"}
    C -- "No" --> X["Reject"]
    C -- "Yes" --> D["Check validity, usage, identity"]
    D --> E{"Certificate conditions pass?"}
    E -- "No" --> X
    E -- "Yes" --> F["Check revocation per policy"]
    F --> G{"Status trusted and not revoked?"}
    G -- "No / revoked" --> X
    G -- "Yes" --> H["Authenticate certificate / principal"]
    H --> I["Authorization and session/token creation per policy"]
~~~

**Note:** not every certificate in every path has revocation handled identically in every profile. Verification scope depends on standards, certificate type, CA policy, trust anchors, and applications. Verifiers must follow the selected profile and policy rather than assuming checking only the leaf is always sufficient or that every certificate in the chain must always be queried.

## 4. Certificate Revocation List (CRL)

A **CRL** is a CA-signed list enumerating serial numbers of revoked certificates along with related metadata. Clients/verifiers download the CRL from distribution points published in the certificate (typically via CRL Distribution Points) or from a preconfigured trusted source.

A CRL typically contains:

- **Issuer:** the CA issuing the CRL.
- **This Update:** timestamp when the current CRL was issued.
- **Next Update:** timestamp when a new CRL is expected.
- **Revoked Certificates:** serial numbers and revocation dates; may include reason codes and extensions.
- **Signature:** signature of the CA/CRL issuer so verifiers can confirm source and integrity.
- **CRL Number:** sequence number identifying versions and detecting rollbacks per policy.
- **Issuing Distribution Point:** may restrict the CRL scope (e.g., certificate types or partitions).

### How verifiers use CRLs

1. Identify the appropriate CRL issuer for the certificate being checked.
2. Fetch the CRL from a permitted source; verify signature, issuer, scope, and timestamps.
3. Check whether the CRL is still fresh per policy or past `NextUpdate`.
4. Search for the certificate's serial number in the list.
5. If found, apply the corresponding reason/status and reject or handle per policy.
6. If the serial is absent from a valid, full-scope CRL, the verifier can treat the certificate as not listed as revoked as of that CRL's issuance timestamp.

### Advantages and limitations

| Advantages | Limitations |
| --- | --- |
| Verifiers can pre-fetch and check offline while the CRL remains fresh | CRLs grow large when a CA issues many certificates and revokes frequently. |
| One download can check many certificates within the same scope | New statuses do not reach verifiers instantaneously; depends on publication/distribution schedules. |
| CRL signature enables source and integrity verification | Expired or unreachable CRLs require explicit handling policies. |
| Fits internal/low-churn networks or environments requiring caching | Can increase bandwidth, memory usage, and update latency. |

### Delta CRL

A **Delta CRL** contains only changes since a base CRL, reducing transfer size when a CA has many certificates and large revocation lists. The verifier must combine the delta CRL with the exact matching base CRL, checking CRL number, issuer, scope, and validity period; a delta must not be used standalone as a complete list if the profile requires a base.

CRL partitioning or indirect CRLs may also be used in large PKIs. These mechanisms make selecting the right issuer/scope even more critical; if a verifier downloads the wrong CRL or misses a partition, "serial not found" does not mean the certificate is valid.

## 5. Online Certificate Status Protocol (OCSP)

**OCSP** is a protocol allowing a verifier to query a responder for the status of a specific certificate rather than downloading an entire CRL. Requests typically identify the certificate's issuer and serial; responses return statuses such as:

- **good:** the responder has no record of the certificate being revoked within its scope and at the response time. Do not over-interpret this as "the certificate is definitely valid in every respect."
- **revoked:** the certificate has been revoked; responses may include revocation time and reason.
- **unknown:** the responder cannot determine the status from its available data.

OCSP responses must have their signatures and responder identity verified per PKI rules. A responder may be delegated by the CA, and the responder's certificate must have the appropriate purpose. Never trust a response solely because it came from a CA-looking URL.

### OCSP request/response

~~~mermaid
sequenceDiagram
    participant V as Verifier
    participant O as OCSP Responder
    V->>O: OCSPRequest (issuer + serial)
    O->>O: Look up certificate status
    O-->>V: OCSPResponse (good/revoked/unknown)
    V->>V: Verify signature, responder, freshness
    V->>V: Apply hard-fail / soft-fail policy
~~~

Key timestamp fields include:

- **producedAt:** when the responder created the response.
- **thisUpdate:** timestamp at which the status was confirmed.
- **nextUpdate:** expected timestamp for a new response, if present.
- **revocationTime:** time of revocation in a revoked response.
- **nonce:** can bind request/response to mitigate replay when supported by profile; using nonces impacts caching and scalability.

Verifiers must check freshness per policy, confirm the response matches the right certificate/issuer, and reject stale or replayed responses beyond allowed windows. `good` is a status statement from the responder, not a substitute for path, validity, usage, and identity checks.

### Advantages and limitations

| Advantages | Limitations |
| --- | --- |
| Queries status of a single certificate; responses are usually small | Verifier depends on responder connectivity or valid cache. |
| Can update faster than CRLs if CA/responder publishes promptly | Generates query traffic and load on the responder. |
| Explicit good/revoked/unknown statuses | Exposes metadata about certificates/services being accessed to the responder depending on architecture. |
| Responses can be cached for an appropriate period | Stale cache delays revocation awareness; fresh responses may be unavailable. |

## 6. OCSP stapling

**OCSP stapling** lets a TLS server fetch a signed OCSP response from the responder and attach it during the TLS handshake, so clients do not need to query the responder directly on every connection. The server acts as the response carrier; the client must still verify the signature, certificate status, and freshness.

Basic flow:

1. The TLS server retrieves an OCSP response for its certificate from the responder.
2. The server caches the valid response and refreshes it before expiration.
3. During the handshake, the server sends the response in TLS CertificateStatus/OCSP stapling per supported TLS version and profile.
4. The client verifies the response, checks that it corresponds to the presented certificate, and evaluates freshness.
5. If the response is revoked, the client rejects the certificate. If the response is missing/stale/invalid, the client applies its policy.

### Benefits

- Reduces direct query volume from clients to the OCSP responder.
- Reduces latency and avoids certain privacy issues since the responder does not see each client access.
- Allows servers to prepare responses ahead of time and distribute them over the TLS handshake.

### Limitations

- The server must proactively refresh responses; if a stapled response expires, clients may reject or handle per policy.
- Not all clients/servers support it identically; actual behavior must be tested.
- A stapled response does not replace verifying signatures, freshness, chains, and other certificate conditions.
- **Must-Staple** (TLS Feature extension) can require clients to accept only when the server supplies an appropriate status response; understand client support and profiles before deploying.
- Stapling typically applies to TLS server certificates; do not assume it solves every client certificate revocation case in mTLS.

## 7. Comparing CRL, OCSP, and OCSP stapling

| Criterion | CRL | OCSP | OCSP stapling |
| --- | --- | --- | --- |
| How status is obtained | Download list of revoked serials | Query responder for specific certificate | Server sends pre-fetched OCSP response |
| Data | List that can grow large | Per-certificate response | Per-certificate stapled response |
| Network load | Periodic download, cache shared across many certs | Can generate per-cert queries | Server refreshes; client makes no direct queries |
| Freshness | Based on thisUpdate/nextUpdate and CRL schedule | Based on response timestamps | Based on server-cached OCSP response |
| Privacy | Downloading list leaks less about individual cert usage | Responder may see queried certs | Reduces direct client queries |
| Offline capability | Checkable while CRL stays fresh | Requires cached or stapled response | Client receives response from server in handshake |
| Operational focus | Size, issuance schedule, distribution | Responder availability and load | Refresh/caching and client compatibility |

No mechanism guarantees instantaneous revocation status updates on its own. Freshness depends on detection time, CA processing time, status publication time, caching, distribution, and how verifiers perform checks.

## 8. Hard-fail and soft-fail when status cannot be checked

A tough decision in revocation checking is: **what should the verifier do if it cannot fetch or verify revocation status?**

- **Hard-fail:** if required status cannot be verified, reject the certificate or refuse the connection.
- **Soft-fail:** if the status service is unavailable, proceed under an exception policy, potentially relying on sufficiently trusted cached responses or temporary allowance.

There is no single right answer for every system. Hard-fail strengthens protection when knowing revocation status is critical, though responder/network outages can disrupt availability. Soft-fail improves availability, yet risks accepting a revoked certificate during uncheckable intervals.

| Context | Typical policy direction | Rationale |
| --- | --- | --- |
| mTLS for admin or privileged APIs | Prefer hard-fail or tightly controlled status/cache sources | Mistakenly accepting a certificate could open high privileges. |
| Client certificates for critical internal systems | Hard-fail with redundant CRL/OCSP infrastructure | Requires trustworthy revocation status and engineered availability. |
| General web browsing | Behavior depends on browser and policy; may use fallbacks | Availability and UX are balanced against risk. |
| Isolated/offline environments | Use pre-distributed CRLs with age limits; reject when too old per policy | No online responder exists, so freshness must be explicitly governed. |
| Sensitive payment/identity systems | Avoid unbounded soft-fail; use caches/replicas with SLAs | Prevent outages from becoming revocation bypasses. |

### Soft-fail does not mean ignoring every error

You can distinguish:
- **Revoked:** must reject per policy; never treat as a network error to soft-fail.
- **Unknown:** responder cannot determine status; needs explicit policy, usually should not be treated as good.
- **Unavailable/timeout:** unable to fetch response; handle per hard/soft-fail and freshness rules.
- **Stale response:** response past acceptable age; do not use as current status.
- **Invalid signature/wrong issuer:** untrusted data; reject that response.

A safe design may soft-fail only when a response cannot be fetched due to a temporary outage, while still bounding duration and scope; never soft-fail on a revoked status or forged response. Every fallback must be logged and alerted.

## 9. Freshness, caching, and revocation latency

Revocation is not an instantaneous network-wide event. There are multiple milestones:

~~~text
T0: Private key compromised / device lost
T1: Organization detects and requests revocation
T2: CA verifies request and updates status
T3: New CRL/OCSP response is published
T4: Caches, proxies, servers, and verifiers receive new status
T5: Subsequent authentications reject the certificate
~~~

The interval from T0 to T5 is the **revocation propagation window**. During this window, a verifier may not yet know the certificate has been revoked. The operational goal is to shrink this window according to risk and infrastructure capability.

### What rules does caching need?

- Cache keys must bind the exact issuer/serial and response scope, not serial alone if collisions across CAs are possible.
- Never use responses past `nextUpdate` or freshness policy.
- Revoked status can be cached longer than good status, per policy; revoked status should not be "forgotten" merely because of a short cache TTL.
- Never serve stale cache when a newer revocation signal exists.
- Synchronize server/responder clocks; clock skew can cause valid responses to appear future-dated or expired.
- Refresh corresponding caches whenever CAs/issuers or trust configurations change.
- Distinguish OCSP response caching from path/certificate caching and application session caching.

**Caching must not turn stale-good into indefinitely good.** If the status source is unavailable, the verifier must know the response age and apply hard/soft-fail per policy.

### CRL schedules and OCSP SLAs

CAs should publish issuance schedules, thisUpdate/nextUpdate, revocation request processing times, and emergency channels. Verifiers should monitor:
- age of CRL/OCSP responses in use,
- time from revocation request to publication,
- distribution latency to verifiers,
- timeout/unknown/stale rates,
- soft-fail counts,
- certificates rejected as revoked.

## 10. Certificate status does not replace other PKI checks

A certificate with OCSP `good` or absent from a CRL may still be invalid for a transaction:

- Invalid CA signature or chain does not lead to a trust anchor.
- Certificate expired or prior to NotBefore.
- SAN/subject does not match expected hostname or client identity.
- Key Usage or Extended Key Usage does not allow the authentication purpose.
- Basic Constraints/path length or name constraints violated.
- Disallowed cryptographic algorithms/policies.
- Certificate issued by a CA not in the verifier's trust store.
- Mapped account/identity disabled in the application, even if the certificate is not yet revoked.

Revocation is **one check within validation**, not a replacement for certificate path validation and application authorization.

## 11. Revocation in TLS server authentication

When a browser or client connects over TLS to a server, the server presents its certificate chain. The client may check revocation status using CRL/OCSP/stapling depending on platform, trust store, and policy.

If a server certificate is revoked due to private key compromise, the organization must:
1. Stop using the affected key/certificate.
2. Revoke the certificate at the CA and issue a new certificate with a new key.
3. Update load balancers, reverse proxies, CDNs, ingresses, and every endpoint using the certificate.
4. Confirm stapling responses are refreshed; stop serving old responses.
5. Monitor client rejections and lingering deployments of the old certificate.
6. If the key was exposed, investigate other services using the same key or credentials.

Some clients may soft-fail when OCSP is unreachable; never assume every browser checks revocation identically. Behavior depends on platform, caches, policies, and mechanisms like stapling/CRLite or proprietary status lists.

## 12. Revocation in mTLS and client certificate authentication

In **mutual TLS (mTLS)**, both client and server can present certificates. The server authenticates the client certificate, then maps the certificate identity to an account, device, or workload. Client certificate revocation is especially critical when:
- a laptop/agent is lost,
- a workload is compromised,
- an employee leaves the organization,
- a private key is exposed,
- a device is decommissioned,
- a certificate was issued with wrong permissions.

mTLS flow:

~~~mermaid
sequenceDiagram
    participant C as Client / Workload
    participant S as API Server
    participant P as PKI status service
    C->>S: TLS ClientHello + certificate chain
    S->>S: Validate chain, SAN, EKU, policy
    S->>P: Check CRL/OCSP/cache according to policy
    P-->>S: good / revoked / unknown / unavailable
    S->>S: Apply revocation policy
    alt certificate trusted and not revoked
        S-->>C: TLS established
        S->>S: Map certificate identity to principal
        S->>S: Authorization for API action
    else revoked or unacceptable status
        S-->>C: Abort handshake / reject
    end
~~~

**Do not blindly use subject DN as a unique identifier.** Define mappings via issuer, serial/fingerprint, or SAN/URI SAN per an explicit profile; verify EKU, trust chain, and certificate status. A valid certificate still does not grant all API permissions: the principal must be authorized by resource and tenant.

### Revoking a certificate does not automatically revoke created sessions

Suppose an mTLS client authenticated at 09:00 and received an access token valid for 30 minutes. At 09:05, the CA revokes the client certificate. If the API only verifies the JWT and does not bind the token to certificate status, the token can still be used until it expires or is revoked via another mechanism.

Options to shrink this window:
- short-lived access tokens,
- certificate-bound/sender-constrained tokens where supported by architecture,
- server-side introspection or credential/session state checks,
- revoking sessions/tokens upon receiving revocation events,
- checking certificate status on every new handshake,
- restricting scopes/audiences and lifetimes.

Do not assume revocation status is re-checked on every HTTP request if a TLS connection is long-lived or tokens are independent of the certificate.

## 13. Revoking CA and intermediate CA certificates

Revoking a leaf certificate is one case; when a CA or intermediate CA is compromised, the blast radius is much wider.

- If an **intermediate CA** is compromised, it may be necessary to remove the intermediate from trust stores, push new trust configurations, revoke or replace affected leaf certificates, and investigate certificates issued during the exposure window.
- If a **root CA** is no longer trusted, removing the root from trust stores is a trust anchor change, not merely revoking a leaf certificate. Processes are needed to update trust stores on clients/servers, devices, and offline systems.
- If a CA certificate is revoked within a PKI hierarchy, verifiers must handle it per profile and path validation policy; do not assume leaf OCSP/CRL checks alone suffice.

CA incidents may require coordinating many teams: PKI, security operations, platform, endpoint management, application owners, and vendors. Maintain an inventory of certificates, issuers, serials, subjects/SANs, deployment locations, and owners to contain impact.

## 14. Operational revocation and reissuance workflow

A controlled workflow should include:

### 14.1. Detection and intake

Request sources: lost device reports, EDR alerts, employee offboarding, key leak detection, audits, CA notifications, or automation from certificate inventory. Identify the specific certificate using issuer + serial/fingerprint; never rely solely on a common name that may collide.

### 14.2. Authority verification

Verify that the requester has authority to request revocation per policy. For private key compromise, prioritize emergency handling under incident response; do not let slow approval chains widen the exposure window. For routine changes, record evidence and approver.

### 14.3. Revocation at the CA

The CA updates status, reason code, and revocation timestamp; publishes updated CRL/OCSP responses per SLA. If multiple CAs or intermediates exist, identify the exact issuer and status channel. Record the request ID and CA outcome for auditing.

### 14.4. Distribution and enforcement

- Ensure updated CRL/OCSP responses are published and responders are operational.
- Refresh caches/OCSP stapling on servers.
- Update verifiers, trust stores, or policies if needed.
- Verify endpoints actually reject the revoked certificate.
- Revoke related sessions/tokens and application permissions if applicable.
- Deactivate the old certificate in inventory/configuration management.

### 14.5. Credential reissuance

Generate a new key pair in a secure environment, re-verify identity/ownership, and issue a new certificate with the minimum necessary SAN, EKU, validity, and policy. Never reuse a private key suspected of compromise. Update secret stores/HSMs/devices, deploy the new certificate, and test connectivity before closing the incident.

### 14.6. Investigation and post-incident review

Determine time of compromise, which systems accepted the certificate during the window, which tokens/sessions were created, and what data may have been accessed. Preserve logs without private keys; improve detections, shorten propagation windows, or refine inventory/SLAs.

## 15. Reason codes and revocation status

CRLs/OCSP can provide reason codes describing why a certificate was revoked. Common X.509 reasons include:
- **keyCompromise:** private key may have been compromised.
- **cACompromise:** CA key compromised.
- **affiliationChanged:** organizational affiliation changed.
- **superseded:** certificate replaced.
- **cessationOfOperation:** operations ceased.
- **certificateHold:** temporary hold under permitted mechanisms.
- **privilegeWithdrawn:** associated privileges withdrawn.
- **removeFromCRL:** used in certain delta CRL/hold workflows per standard rules.

Not every CA or profile uses all reason codes; exact meaning and reversibility depend on standards and policies. Verifiers generally should not decide on their own that a "less severe" reason code permits continuing to trust a certificate once its status is determined to be revoked/unacceptable.

**CertificateHold** may have handling different from permanent revocation, but must follow the exact profile; never assume a serial once placed on hold and later absent from a newer CRL is valid without checking delta/base mechanisms and updated status.

## 16. Testing revocation and failure modes

| Test case | Expected result |
| --- | --- |
| Valid certificate, not listed in fresh CRL | Proceed to remaining validation steps. |
| Certificate serial present in valid CRL | Reject per policy. |
| Expired CRL / past NextUpdate | Do not treat status as fresh; apply configured hard/soft-fail. |
| CRL with bad signature or wrong issuer | Reject CRL; do not use as trusted status. |
| Delta CRL missing corresponding base | Do not treat delta as full list; handle error per profile. |
| OCSP returns revoked | Reject certificate. |
| OCSP returns unknown | Apply explicit policy; do not treat as good by default. |
| OCSP response with bad signature | Reject response. |
| OCSP response with wrong serial/issuer | Reject response. |
| Stale OCSP response | Do not use as current status. |
| OCSP responder timeout | Hard-fail or bounded soft-fail per policy. |
| OCSP stapling response revoked | Client rejects server certificate. |
| OCSP stapling missing/stale when profile requires it | Reject per policy/client behavior. |
| Certificate revoked while issued JWT remains unexpired | Handled separately by token/session policy; do not assume auto-revocation. |
| Client mTLS certificate revoked | Handshake or authentication rejected per policy. |
| Certificate replaced yet old key still used | Detect and reject revoked old certificate/key. |
| Issuer A's cached status used for issuer B | Disallowed; cache keys must bind issuer and serial/scope. |
| Clock skew makes response timestamp appear in future | Reject or handle per clock-skew policy; alert on clock drift. |
| CertificateHold lifted | Handle per CRL/OCSP/profile and update cache properly. |
| Intermediate CA compromised | Apply trust-store/path remediation, not just leaf checks. |

### End-to-end propagation testing

1. Issue a test certificate from a test CA and install it on client/server.
2. Confirm handshake/authentication succeeds prior to revocation.
3. Revoke the certificate via the test CA.
4. Wait for new status publication, fetch, and refresh caches per test SLA.
5. Retry handshake/validation from each verifier.
6. Confirm every verifier begins rejecting within the target propagation window.
7. Verify whether tokens/sessions issued before revocation are handled per policy.
8. Restore the test environment and record timestamps for each milestone.

Never attempt to revoke production certificates or trust anchors without proper change/incident authorization. This lesson describes the process; real operations must follow the organization's PKI governance procedures.

## 17. Designing risk-based hard-fail/soft-fail policies

A policy must clearly specify:
- certificate types (server TLS, client mTLS, user certificate, code signing, CA/intermediate),
- assets and privilege levels if a certificate is mistakenly accepted,
- status sources (CRL, OCSP, stapling, internal cache),
- maximum acceptable age of status data,
- handling of revoked, unknown, stale, invalid, and unavailable states,
- timeouts, retries, failovers, and cache behavior,
- monitoring and alerting methods,
- impact on already-issued sessions/tokens.

Illustrative policy examples:

| Certificate | Status | Illustrative handling |
| --- | --- | --- |
| Client cert for admin API | Revoked | Hard deny; revoke related sessions/tokens. |
| Client cert for admin API | OCSP unavailable, but cache still fresh within SLA | May use verified cache per policy; alert on responder status. |
| Client cert for admin API | Only stale status available | Reject or switch to approved fallback workflow; never use indefinitely. |
| Public web server certificate | OCSP response unavailable | Behavior depends on client/browser; server maintains fresh stapling and certificate rotation. |
| Device certificate in isolated network | Cannot query OCSP | Use internally distributed CRLs with explicit max age and update workflow. |
| Workload certificate with sensitive read access | Unknown | Never treat as good; use fail-closed or dedicated handling workflow. |

This table is a design guide, not a universal requirement across all standards. Final decisions must consider the threat model, availability requirements, applicable standards, and operational risks.

## 18. Key takeaways

**Certificate revocation tells verifiers that a certificate has lost trust before its expiration.** CRLs provide downloadable, cacheable revocation lists; OCSP provides per-certificate status; OCSP stapling lets servers deliver responses to clients during TLS. Regardless of the mechanism used, verifiers must validate response signatures, issuer/scope, and freshness, and apply explicit hard-fail/soft-fail policies.

Revocation is only effective when the entire operational chain works: detection, request verification, CA update, status distribution, cache refresh, verifier enforcement, revocation of related sessions/tokens, and reissuance of new credentials. When reviewing a system, ask: **Who is authorized to revoke? How soon do verifiers learn the new status? What does the system do if OCSP/CRL is unavailable? Can a revoked certificate still be used via old sessions/tokens? How do you prove every endpoint has stopped trusting that credential?**
