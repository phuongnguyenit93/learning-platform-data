# Certificate Revocation

Certificate revocation is the act by a Certificate Authority (CA) of marking an X.509 certificate as no longer accepted prior to the expiration date recorded in the certificate. Verifiers need a mechanism to learn this status so they stop trusting the certificate when a private key is exposed, the certificate was misissued, or usage authorization has changed.

Within the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module, certificate revocation bridges PKI, digital signatures, and key lifecycle management. A certificate may still be within its validity period yet no longer safe to use. When a private key is compromised, revoking the certificate alone is insufficient: the organization must also replace the key pair, issue a new certificate, deploy the replacement, and investigate the scope of impact.

## 1. Why Must Certificates Be Revoked?

An X.509 certificate typically has `Not Before` and `Not After` fields defining its validity interval. Expiration is the scheduled mechanism for ending validity. Revocation handles situations arising before that milestone.

Common reasons include:

- **Key compromise:** the corresponding private key has been exposed, copied, or shows signs of unauthorized use.
- **CA compromise:** the CA's private key has been compromised, allowing an attacker to issue forged certificates.
- **Inaccurate information or misissuance:** the certificate was issued for the wrong subject, wrong domain, wrong public key, or violated issuance policy.
- **Privilege and relationship changes:** a user leaves the organization, a device is lost, a domain changes ownership, or the subject is no longer authorized to use the certificate.
- **Replacement or service decommissioning:** the certificate has been replaced by a new one, or the service no longer requires that identity.
- **Policy violation:** the certificate is discovered to have been issued or used in violation of CA or organizational rules.

For example, an HTTPS server has a certificate valid for another six months, but the private key was extracted from the server. An attacker could use that key to impersonate the server under suitable conditions. The organization must revoke the old certificate, generate a new key pair, request a new certificate, and deploy it. Waiting for the old certificate to expire leaves an unnecessary window of risk.

## 2. How Revocation Differs from Expiration, Key Deletion, and Account Disabling

| Mechanism | What Changes? | Limitations |
|---|---|---|
| Expiration | Certificate passes `Not After` | Does not address incidents requiring response before the expiration date |
| Certificate revocation | CA publishes that the certificate is no longer accepted | Clients must receive and enforce revocation information per policy |
| Deleting or destroying private key | Private key is removed from storage or rendered unusable | Does not erase copies an attacker may have already taken; does not automatically notify clients |
| Disabling an account | Login or application permissions of an account are revoked | Does not necessarily invalidate already-issued X.509 certificates |

These mechanisms complement each other. For example, when an employee leaves a company, the organization can disable the account, revoke user certificates, revoke or rotate associated tokens, and handle private keys on devices per policy. For a compromised key, deleting the copy on the server does not prove all copies have vanished.

## 3. Mechanisms for Communicating Revocation Status

Two common mechanisms in PKI are Certificate Revocation Lists (CRLs) and the Online Certificate Status Protocol (OCSP). CAs typically publish related locations in certificate extensions:

- `CRL Distribution Points` (CDP) points to where to retrieve the CRL.
- `Authority Information Access` (AIA) may contain the OCSP responder address and information to fetch the issuer certificate.

Clients must verify the source and signature of status data, confirm the data matches the exact issuer/certificate being queried, and evaluate data freshness. Simply downloading a CRL file or receiving an OCSP response does not mean status has been properly verified.

## 4. CRL — Certificate Revocation List

A CRL is a list of revoked certificates issued and digitally signed by a CA or designated CRL issuer. Each entry typically contains the certificate's serial number and revocation timestamp; a revocation reason may also be included. A client downloads the CRL, verifies the signature using the appropriate CRL issuer's public key, checks scope and update validity window, and looks up the serial number of the certificate being verified.

```mermaid
sequenceDiagram
    participant CA as Certificate Authority
    participant Repo as CRL Distribution Point
    participant Client as Verifying client
    CA->>CA: Record revocation decision
    CA->>CA: Generate and sign CRL
    CA->>Repo: Publish new CRL
    Client->>Repo: Download CRL per CDP
    Repo-->>Client: Signed CRL
    Client->>Client: Verify signature, issuer, and validity window
    Client->>Client: Look up certificate serial number
```

### Key Fields in a CRL

| Field | Meaning |
|---|---|
| `issuer` | CA or CRL issuer that published the CRL |
| `thisUpdate` | Timestamp when the current CRL was issued or became effective |
| `nextUpdate` | Expected timestamp by which a new CRL should be available |
| `revokedCertificates` | Revoked certificate entries, typically identified by serial number |
| `revocationDate` | Timestamp when revocation was recorded for the certificate entry |
| `CRL Number` | Sequential CRL number helping identify newer versions |
| `Authority Key Identifier` | Assists in identifying the CA key that signed the CRL |
| `CRL Reason` | Revocation reason if provided |

CRLs must be checked for signature and freshness. An overly old CRL may not contain a revocation event that just occurred; a CRL past `nextUpdate` should not be treated as current data under normal policy. A client may cache CRLs to reduce load, but cache duration directly affects the detection delay for revocations.

### Base CRL and Delta CRL

For CAs with large certificate volumes, a full list can grow quickly. A **Base CRL** contains the status at a baseline point, while a **Delta CRL** contains changes since the referenced base CRL. Clients must properly combine the base and delta, verifying CRL numbers, issuer, scope, and related identifiers. A Delta CRL cannot be used standalone as a complete list without its corresponding base CRL.

CRLs fit scenarios where an organization wants batch status distribution, clients can download and cache data, or an environment has many clients needing the same status set. Drawbacks include list size, latency between publications, and the need to distribute data to clients.

## 5. OCSP — Online Certificate Status Protocol

OCSP allows a client to query an OCSP responder about the status of a specific certificate. The request typically identifies the certificate by `CertID`, consisting of the hash algorithm, hash of the issuer name, hash of the issuer key, and the certificate's serial number. Pairing issuer with serial number helps the responder identify the exact certificate to look up, even when different CAs might issue certificates with identical serial numbers. The responder returns a status, usually one of three values:

- **good:** the responder has no reason to believe the certificate has been revoked within the data scope it queries. `good` does not by itself prove the certificate was ever issued, is still within validity, has a valid certificate chain, has the right hostname, or satisfies any other policy.
- **revoked:** the responder indicates the certificate has been revoked; the response may include revocation time and reason. Clients must reject the certificate per applicable policy.
- **unknown:** the responder does not have enough information to determine the status of that certificate. Do not interpret `unknown` as `good`.

```mermaid
sequenceDiagram
    participant C as Client
    participant O as OCSP responder
    C->>O: OCSP request (CertID)
    O->>O: Look up certificate status
    O-->>C: Signed OCSP response (good/revoked/unknown)
    C->>C: Verify signature, responder, CertID, and freshness
    C->>C: Enforce policy on result
```

OCSP responses must be verified. A responder can sign with the issuing CA's private key or with the key of a delegated responder. In the delegated case, the responder's certificate must be validated according to OCSP rules, including appropriate authorization to sign OCSP responses (`id-kp-OCSPSigning`). The client must also check that the response matches the exact CertID and has valid timestamps.

Timestamp fields such as `producedAt`, `thisUpdate`, and `nextUpdate` help assess when the response was created and the window during which status is considered fresh. A signed response that is too old should not be accepted as current status. An OCSP nonce can bind a response to a specific request and reduce replayability in some configurations, though it impacts shared caching and requires consistent support.

OCSP eliminates downloading an entire revocation list, but relies on responder reachability, service availability, and caching policies. Direct OCSP queries can also reveal to the responder which certificates a client is checking.

## 6. OCSP Stapling and Must-Staple

With OCSP stapling, the TLS server periodically fetches a signed OCSP response from the responder and attaches that response during the TLS handshake. The client can verify the signature and timestamps of the response without querying the responder directly on every connection.

Key benefits:

- Reduces direct queries from clients to the OCSP responder.
- Reduces client latency and network dependency during the TLS handshake.
- Reduces responder visibility into individual clients connecting to the server.
- Enables the server to proactively refresh and cache responses within valid lifetimes.

Stapling is only useful when the server fetches and refreshes responses on time, sends the right certificate, and the client verifies the response per policy. Some clients may proceed with the connection when a stapled response is absent or unverifiable; behavior depends on policy and platform.

The **TLS Feature extension**, often referred to as OCSP Must-Staple in some deployment contexts, allows a certificate to indicate that clients should require a valid stapled OCSP response under the corresponding rules. Support and handling still depend on the client. Before deploying it, ensure the server can reliably provide valid responses continuously; otherwise, legitimate connections may be rejected.

## 7. Soft Fail and Hard Fail

Even when a certificate has not been revoked, a client may still fail to fetch a CRL or reach an OCSP responder due to DNS, network, proxy, service outage, or misconfiguration. Organizations must define how to handle situations where status cannot be determined.

| Policy | Behavior When Status Cannot Be Determined | Impact |
|---|---|---|
| Soft fail | Continue verification if other conditions pass | Improves availability, but risks accepting a revoked certificate during status service outages |
| Hard fail | Reject connection or verification | Increases protection against revoked certificates, but CRL/OCSP outages can disrupt services |

Soft fail and hard fail apply when **status cannot be determined**. If an authentic response states `revoked`, the client must act on the revocation policy and must not treat it as a network error to ignore. An `unknown` result also differs from `good`; its handling must be explicitly defined.

Policy may vary according to system sensitivity. Administrative authentication systems, critical infrastructure devices, or high-assurance services often require stricter policies. Broad consumer-facing systems may require high-availability responder designs, caching, and incident fallbacks to avoid creating a single point of failure.

## 8. Revocation Reasons and Impact Scope

A CRL may contain a reason code indicating why a certificate was revoked. Common values include:

| Reason Code | High-Level Meaning |
|---|---|
| `unspecified` | No specific reason stated |
| `keyCompromise` | Corresponding private key was compromised |
| `cACompromise` | CA key was compromised |
| `affiliationChanged` | Subject's affiliation or organization details changed |
| `superseded` | Certificate was replaced by another certificate |
| `cessationOfOperation` | Operation requiring the certificate has ceased |
| `certificateHold` | Certificate is temporarily placed on hold/unaccepted |
| `privilegeWithdrawn` | Associated rights or privileges were withdrawn |
| `AACompromise` | Attribute Authority key was compromised |

Operational semantics of each reason code must be understood according to standards and CA policy. `certificateHold` may be lifted through an appropriate workflow; `removeFromCRL` is used in some delta CRL contexts to indicate removing a held entry from the list. Not every revocation reason should be treated as reversible in the same way.

Impact scope depends on key type and certificate position in the PKI:

- **Leaf certificate revoked:** affects the identity of a single server, user, or device.
- **Intermediate CA revoked:** can affect many leaf certificates issued by that CA and dependent chains.
- **Root CA loses trust or key compromised:** impact can extend across an entire PKI branch. Because trust anchors are usually configured separately in trust stores, handling a root generally requires distributing trust store updates or distrust policies, rather than relying solely on ordinary CRLs.

## 9. Incident Response Workflow When Revocation Is Needed

The workflow requires an accountable owner, evidence, timelines, and replacement plans to avoid prolonged outages from revocation.

1. **Detect and verify the event.** Gather evidence of key compromise, issuance error, privilege change, or certificate retirement request. Record serial number, issuer, subject, timestamp, and affected systems.
2. **Assess scope.** Determine which certificates are affected, which key pairs are involved, which CA issued them, and which services trust those certificates.
3. **Immediate risk containment.** If a key was exposed, restrict access, stop using the old key, and apply service-level mitigations. Revoking a certificate does not automatically tear down all already-established connections or sessions.
4. **Approve and execute revocation.** The CA or authorized party updates revocation status per procedure, explicitly recording reason and timestamp.
5. **Publish updated status.** Issue a new CRL, update the OCSP responder, and verify publishing endpoints are reachable.
6. **Generate replacement key pair.** When a private key faces exposure risk, generate a new key in a controlled environment. Do not reuse the old key pair simply to reissue the certificate.
7. **Issue and deploy new certificate.** Update server, device, or user configuration; verify chain, hostname, purpose, and compatibility.
8. **Verify revocation enforcement.** Test from diverse clients and environments, confirming the new CRL/OCSP is received and the old certificate is no longer accepted per policy.
9. **Investigate and close records.** Inspect key usage logs, backups, access permissions, and signs of forgery; retain evidence, decisions, and remediation outcomes.

If a CA private key is compromised, the incident requires an emergency PKI-level response. The organization must identify the time window and certificates that may have been signed without authorization, evaluate dependent intermediates/leaves, address trust anchors if necessary, and coordinate updates for relying parties. Replacing a CA may require mass reissuance of certificates and distributing new trust stores.

## 10. Limitations to Understand When Checking Revocation

Revocation is a status distribution mechanism, so effectiveness depends on detection time, CA publication time, caching, and how often clients check. A newly revoked certificate may still be accepted by a client for some window if the client uses stale CRL/OCSP caches or does not enforce revocation checking.

Furthermore:

- An already-established TLS connection is not automatically terminated simply because the certificate is subsequently revoked.
- Resumed TLS sessions (session resumption), keep-alive connections, or caching mechanisms may not run the full fresh certificate validation flow like a new connection; exact behavior depends on protocol and implementation.
- `good` in OCSP only reflects that the responder has no record of revocation in its data; clients must still validate chain, hostname, validity, and purpose.
- Root CAs are usually trust anchors configured outside ordinary certificate paths. Removing or distrusting a root requires updating trust stores/policies on relevant clients.
- Deleting a key in one store does not prove that copies, snapshots, backups, or stolen copies have all been deleted.

Therefore, for key exposure incidents, beyond revocation, disable or replace application-layer credentials, close at-risk sessions, audit logs, and rotate secrets that may have been accessed.

## 11. Practical Inspection of CRLs and Certificates with OpenSSL

The following commands use certificate and CRL files from a test environment. Filenames and paths must be replaced with real data from a CA you are authorized to inspect.

Read CRL details:

```bash
openssl crl -in intermediate.crl.pem -noout \
  -issuer -lastupdate -nextupdate -crlnumber -text
```

Verify a leaf certificate against the issuer's CRL and root trust anchor:

```bash
openssl verify -crl_check \
  -CAfile root-ca.pem \
  -untrusted intermediate-ca.pem \
  -CRLfile intermediate.crl.pem \
  server.pem
```

`-crl_check` requests revocation status checking of the end-entity certificate against the supplied CRL. To check CRLs for the entire chain, there is `-crl_check_all`, though appropriate CRLs for all involved CAs must be supplied. Results depend on the chain, CRL, trust store, and OpenSSL version.

You can query OCSP with OpenSSL when a responder URL and matching issuer certificate are available:

```bash
openssl ocsp \
  -issuer intermediate-ca.pem \
  -cert server.pem \
  -url http://ocsp.example.test \
  -CAfile root-ca.pem \
  -resp_text
```

The example above demonstrates sending a request and displaying the response. In real environments, configure the responder's trust chain properly, verify delegated responder certificates if used, check response freshness, and evaluate `good`, `revoked`, or `unknown`. Do not treat simply receiving a response as sufficient if the signature or response timestamps have not been verified.

## 12. Connection to KMS/HSM and Key Lifecycle Management

CAs sign certificates using the CA's private key; CRLs may be signed by the CA key or a designated CRL issuer's key. OCSP responders also need a key to sign responses, either the CA key or a delegated responder's key. Thus, revocation infrastructure directly depends on key protection:

- **Protecting CA signing keys:** use an HSM or appropriately controlled key management service, restrict key export, separate requester and approver roles, and enforce multi-person controls for sensitive operations.
- **Protecting OCSP responder keys:** separate response-signing permissions from CA administration permissions when architecture allows; limit responder key purpose and lifetime.
- **Auditing:** log revocation requests, approvers, serials, reason codes, CRL publication timestamps, OCSP updates, and key operations. Do not log private keys or secrets.
- **Availability and recovery:** monitor CRL/OCSP endpoints, `nextUpdate` timestamps, publication lag, and service recovery capability. Test scenarios where the responder or key store is disrupted.
- **Key rotation:** when replacing CA or responder keys, update certificates, verification configurations, and related trust paths; verify clients accept the new state.
- **Backups:** protect CA key backups per policy and test recoverability. For a compromised key, do not restore it to continue using the old key.

KMS/HSM can help protect signing operations and control private key usage permissions, yet it does not by itself revoke certificates on all clients. Conversely, CRL/OCSP can communicate revocation status but does not replace disabling, rotating keys, and investigating incidents within systems holding private keys.

## 13. Design and Operations Checklist

- [ ] Identify certificate types, issuers, owners, and systems using them.
- [ ] Publish accurate CDP/AIA and ensure CRL/OCSP endpoints are available.
- [ ] Verify signature, issuer, CertID/serial, and update timestamps of CRL/OCSP.
- [ ] Set soft fail or hard fail policy according to sensitivity and test when status services fail.
- [ ] Monitor `thisUpdate`, `nextUpdate`, CRL Number, and status publication lag.
- [ ] Protect CA and OCSP responder signing keys with least-privilege access, HSM/KMS, and audit logs.
- [ ] Maintain emergency revocation procedures for leaf key, intermediate CA key, and root CA key compromises.
- [ ] On key compromise, generate a new key pair, issue a new certificate, and rotate related credentials.
- [ ] Verify client behavior, session resumption, and active sessions after a revocation event.
- [ ] Rehearse CRL/OCSP responder recovery and procedures for distributing trust anchor changes.

Certificate revocation enables a PKI to respond to incidents before certificates expire. Actual protection depends on the CA publishing status promptly, clients verifying and enforcing the right policy, and key replacement and incident response procedures being thoroughly executed.
