# Diagnosing Identity, Purpose, Validity Period, and Revocation Status Errors

When certificate authentication fails, generic messages like "certificate invalid" are rarely enough to pinpoint the cause. A certificate may carry a valid signature while its name fails to match the service, remain within validity yet be disallowed for the current purpose, or build a trusted path yet be revoked. Conversely, an OCSP query error or CRL download failure does not mean a certificate has been revoked.

To troubleshoot accurately, separate four verification groups: **identity, purpose, validity period, and revocation status**. Prior to those checks, the system must also build and verify a path to an accepted trust anchor. In mTLS, each side can validate the peer's certificate under its own role, so you must clarify which side is rejecting which certificate.

This lesson outlines a layered diagnostic workflow, how to read common symptoms, how to distinguish data errors from environment issues, and how to collect evidence during incidents. The content applies to digital certificate authentication generally, independent of programming language and deployment platform.

## 1. Start by Identifying Who Is Verifying Which Certificate

Before reading logs, determine the connection roles:

- In one-way TLS, the client typically verifies the server certificate. The server may not verify client identity at the TLS layer.
- In mutual TLS (mTLS), the client verifies the server and the server verifies the client. The two directions may use different trust stores, CAs, purposes, and policies.
- When TLS terminates at a proxy, the proxy may directly verify the client certificate; the backend receives an identity assertion from the proxy across a separate trust boundary.

A "certificate rejected" error at the client usually relates to the server certificate. An error at the server in mTLS usually relates to the client certificate. Do not alter trust stores or reissue certificates for the wrong party before identifying the verifier and rejected certificate.

Record at minimum:

1. Component logging the failure: client, server, proxy, gateway, or backend.
2. That component's role in the TLS session.
3. Which certificate was rejected: server, client, or intermediate CA.
4. When the error occurred and whether it affects all connections or only specific nodes/clients.
5. TLS version, authentication method, and endpoint involved.
6. Most recent change events: renewal, key rotation, CA change, trust store change, revocation, or verification config change.

## 2. Layered Certificate Verification Flow

An effective diagnostic process follows a logical order. If the path is untrusted, do not jump to conclusions about names or usage rights yet. Once the path passes, analyze subsequent conditions.

```text
Certificate presented in connection
              │
              ▼
1. Build path to trust anchor
              │
              ├─ Fail → check issuer, intermediate, trust store
              │
              ▼
2. Verify expected identity
              │
              ├─ Mismatch → check SAN and target name
              │
              ▼
3. Verify purpose and constraints
              │
              ├─ Unsuitable → check KU, EKU, Basic Constraints
              │
              ▼
4. Verify validity period
              │
              ├─ Invalid → check notBefore, notAfter, and clock
              │
              ▼
5. Check revocation status
              │
              ├─ Revoked → reject
              ├─ Unknown/unavailable → handle per policy
              │
              ▼
6. Complete auth and proceed to authorization checks
```

This is a conceptual diagnostic sequence. A library may run certain checks in a different internal order or collapse multiple failures into one code. What matters is gathering enough evidence to classify the root cause rather than guessing from a generic message.

## 3. First Verify the Trust Path

Before diagnosing SAN, EKU, validity, or revocation, confirm the certificate can chain to a trust anchor accepted by the verifier.

Check:

- Is the target certificate the expected certificate being presented?
- Are required intermediate CA certificates available and matching the issuer?
- Do Subject/Issuer and AKI/SKI identify the proper issuing CA?
- Does the signature on each subordinate certificate verify under its issuer's public key?
- Does the intermediate CA hold `Basic Constraints` and `Key Usage` fitting its issuing role?
- Does the trust anchor sit inside the trust store configured for the right application and role?
- Do multiple paths or cross-signed certificates cause nodes to select different outcomes?

| Symptom | Possible Cause | Inspection Direction |
|---|---|---|
| `unable to get issuer` or missing intermediate CA | Missing issuer certificate or unavailable distribution source | Check sent chain, intermediate repo, and allowed AIA sources |
| `unknown CA` or `untrusted root` | Trust anchor absent from store or wrong trust domain | Check trust store of the actual verifier and CA policy |
| Invalid certificate signature | Wrong or altered certificate, or mismatched issuer | Check signature, AKI/SKI, and issuance source |
| Failure on only some nodes | Inconsistent trust store, cache, or certificate chain across nodes | Compare configurations and trust data versions across nodes |

Never add a root CA to a trust store solely to make errors disappear. Before altering trust anchors, verify CA origin, issuance scope, and governance approval.

## 4. Diagnosing Identity Errors

Identity errors occur when a certificate passes path validation yet the identity inside the certificate does not match what the verifier expects. For TLS server certificates, expected identity is usually the DNS name or IP address the client connects to. For mTLS client certificates, identity may be a service, device, or principal identifier per organizational profile.

### 4.1. Checking Subject Alternative Name

Subject Alternative Name (SAN) contains typed identifiers such as `dNSName`, `iPAddress`, `rfc822Name`, or URI. For modern TLS service identity verification, check the SAN matching the identity type being verified.

Examples:

| Verified Entity | SAN Type to Compare | Example Value |
|---|---|---|
| Hostname | `dNSName` | `api.example.org` |
| IP address | `iPAddress` | `192.0.2.10` |
| Service identity per internal profile | URI SAN or defined identifier type | `spiffe://example.org/ns/payments/sa/ledger` |
| Email address | `rfc822Name` | `operator@example.org` |

Never compare an IP address against `dNSName` solely because the string resembles an IP address. Never substitute a URI SAN for a DNS SAN when the protocol requires DNS hostname verification. The GeneralName type must match the identity type being checked.

### 4.2. Checking the Actual Target Name

A common mistake is comparing a certificate against an internal backend hostname when the client connects to the public name of a proxy/load balancer. Determine the exact reference identity the application intends to reach, then compare according to protocol rules.

Check:

- Name requested by user or application configuration.
- SNI name sent in TLS, if any.
- Endpoint name used by the application to verify the certificate.
- Certificate selected by proxy or server for the virtual host.
- Whether SAN contains the exact target name and right name type.
- Whether wildcard rules apply within valid scope.

Wildcards are not arbitrary wildcards across all domain levels. Follow name-matching rules specified by the protocol and certificate profile; never expand wildcard matching to accept out-of-scope names.

### 4.3. Do Not Use CN as a Fallback for SAN Errors

CN in the Subject DN was historically used for hostnames, yet CN must not be used as a fallback when SAN is missing or mismatched in modern service verification. If SAN fails to satisfy reference identity, fix the certificate or target name configuration per approved design.

For mTLS, Subject DN or CN may be descriptive data, while mapping to principals should rely on CA-verified identifiers clearly defined by issuance profiles. Never use duplicate CNs as the sole basis for granting permissions.

### 4.4. Distinguishing Identity Errors from Trust Errors

A certificate may have a matching SAN yet still be rejected because the CA is untrusted. Conversely, a certificate may be signed by a trusted CA yet have a SAN mismatching the target name. Both require different remedies.

| Outcome | Appropriate Conclusion |
|---|---|
| Path valid, SAN mismatch | Identity error; issue certificate with proper name or fix endpoint config if misconfigured |
| SAN matches, path fails to reach accepted trust anchor | Trust/path error; check CA and trust store |
| SAN matches, path valid, unsuitable EKU | Intended purpose error |
| SAN matches, path valid, certificate expired | Validity period error |

## 5. Diagnosing Intended Purpose Errors

A certificate can have valid signatures and identity yet remain disallowed for the current operation. Purpose is defined by the certificate profile, notably Key Usage (KU), Extended Key Usage (EKU), Basic Constraints, and application policy.

### 5.1. Key Usage

Key Usage restricts permitted operations with the public key. Common bits include:

- `digitalSignature`: used for digital signatures within permitted scope.
- `keyEncipherment`: used in certain protocol key-transport mechanisms.
- `keyAgreement`: used for key agreement.
- `keyCertSign`: used to sign subordinate certificates when acting as a CA.
- `cRLSign`: used to sign CRLs.

When diagnosing errors, compare the actual operation against set KU bits. For example, a CA certificate verifying subordinate certificates requires appropriate certificate-signing rights. A client certificate used in TLS authentication typically needs digital signature capability per the negotiated auth mechanism.

Never assume a specific bit is universally required across all TLS versions and cipher suites. Cross-check against the protocol, algorithm, issuance profile, and library requirements.

### 5.2. Extended Key Usage

EKU defines extended usage purposes; common ones include:

| EKU | OID | Meaning |
|---|---|---|
| `serverAuth` | `1.3.6.1.5.5.7.3.1` | TLS server authentication |
| `clientAuth` | `1.3.6.1.5.5.7.3.2` | TLS client authentication |
| `codeSigning` | `1.3.6.1.5.5.7.3.3` | Code signing |
| `emailProtection` | `1.3.6.1.5.5.7.3.4` | Email protection |

If a certificate issued for `serverAuth` is used as a client certificate in mTLS, the system may reject it due to unsuitable purpose. Likewise, a `clientAuth`-only certificate should not serve as a server certificate when profiles and policies require server EKU.

When EKU is absent, interpretation depends on applicable profile and policy; do not assume either every purpose is allowed or every purpose is forbidden. Check specific issuance rules and validation policies.

### 5.3. Basic Constraints and CA Purpose

If a certificate acts as a CA to verify subordinate certificates, check `Basic Constraints` (`cA`) and KU `keyCertSign` along with associated constraints. An end-entity certificate must never act as a CA solely because its signature is valid.

### 5.4. Checking Issuance Profiles and Application Config

Purpose errors can originate from:

- CA issuing under the wrong certificate profile.
- Signing request selecting the wrong template or policy.
- Server presenting a client certificate instead of a server certificate.
- Proxy or gateway selecting the wrong certificate when holding multiple certificate/key pairs.
- Application requiring a purpose differing from the certificate's EKU.
- Missing EKU or KU due to misconfigured issuance.

Do not remediate by disabling EKU/KU checks in the application if the certificate was genuinely not issued for that purpose. Reissue under the proper profile or fix usage configuration if the application picked the wrong role.

## 6. Diagnosing Validity Period Errors

An X.509 certificate contains two primary time bounds:

- `notBefore`: validity start time.
- `notAfter`: validity end time.

A certificate is within validity only when verification time satisfies standard and policy conditions. A certificate prior to `notBefore` or past `notAfter` may be rejected despite valid signatures and names.

### 6.1. Checking Component Clocks

Wrong clocks are a common cause of "not yet valid" or "expired" errors. Inspect:

- System time on the client.
- System time on the verifying server or proxy.
- Time synchronization against trusted sources and latest sync status.
- Time zones and timestamp display formats in logs.
- Clock skew across cluster nodes.
- Actual event timestamp relative to `notBefore` and `notAfter`.

X.509 encodes times in standard UTC formats; logs may render local time zones. When comparing, normalize to the same reference clock rather than comparing display strings.

### 6.2. Checking All Certificates Along the Path

Inspect more than the target certificate. An expired or not-yet-valid intermediate CA also causes path rejection. Record the validity bounds of every certificate in the path and isolate which certificate fails.

Trust anchors are configured trusted inputs, and root validity handling can depend on trust anchor models and implementations. Do not mechanically apply identical rules to every root certificate; verify trust anchor policies and validator behavior.

### 6.3. Errors from Unsynchronized Renewal and Rollout

Common causes:

- New certificate issued yet not deployed across all proxies or servers.
- One node continues presenting the expired old certificate.
- New certificate's `notBefore` lies in the future relative to some clients' clocks.
- New intermediate CA not distributed alongside the chain.
- Caches or session resumption keep reusing prior validation state per policy.
- Systems using multiple certificate stores updated only one store.

Inspect the actual certificate presented at every TLS termination endpoint rather than checking files on a single host.

## 7. Diagnosing Revocation Status

Revocation allows a CA or issuer to mark a certificate unacceptable prior to `notAfter`. A certificate may still be within validity yet revoked due to key exposure, misissuance, privilege changes, or other reasons.

Common mechanisms:

- **CRL (Certificate Revocation List):** list of revoked certificates issued and signed by the CA.
- **OCSP (Online Certificate Status Protocol):** queries a responder for a specific certificate's status.
- **OCSP stapling:** presenting party attaches a responder-signed OCSP response for the verifier to validate.

Distinguish statuses:

| Status | Meaning | General Handling |
|---|---|---|
| `good` | Responder indicates certificate is not revoked within response scope | Continue remaining checks; `good` does not replace chain, name, purpose, or validity checks |
| `revoked` | Certificate has been revoked | Reject per policy; investigate reason and blast radius |
| `unknown` | Responder cannot determine certificate status | Handle per policy; never interpret as `good` |
| Responder/CRL unreachable | Cannot obtain status evidence due to network, DNS, timeout, or data source failure | Distinguish availability failure from revocation status; apply fail-open/fail-closed only per approved policy |

Never collapse `unknown`, timeout, or missing data into `good`. Never treat `revoked` as a transient network error to ignore.

## 8. Checking OCSP

OCSP lets verifiers query a responder on certificate status. Troubleshooting requires inspecting both the queried certificate and the received response.

Steps:

1. Identify the OCSP responder listed in the certificate's AIA extension, if present.
2. Confirm the verifying component can resolve the name and connect to the responder.
3. Verify the response matches the exact issuer and serial of the certificate being checked.
4. Verify the response signature using a responder certificate trusted under OCSP rules.
5. Check `thisUpdate`, `nextUpdate`, and related time conditions.
6. Check whether returned status is `good`, `revoked`, or `unknown`.
7. If using OCSP stapling, verify the stapled response remains valid and matches the certificate.

| Symptom | Possible Cause | Remediation Direction |
|---|---|---|
| Unreachable responder | DNS, firewall, proxy, routing, or responder down | Check network path from actual verifier and responder service health |
| Intermittent timeouts | High load, latency, connection limits, or network faults | Cross-check timing, frequency, and responder health; avoid raising timeouts unboundedly |
| Invalid response signature | Forged response, wrong responder cert, or untrusted responder chain | Verify signature, responder issuer, and OCSP signing authority |
| Response mismatches serial/issuer | Wrong cache, wrong cert queried, or pairing bug | Inspect CertID and request-response mapping |
| `unknown` | Responder lacks data or does not manage that issuer/cert | Check CA, status database, and issuance config |
| Stale response | Cache or responder not updating | Check `thisUpdate`, `nextUpdate`, cache, and clocks |
| Staple rejected | Expired response, wrong certificate, or unverifiable | Check fetch, refresh, and attachment to server certificate |

Never skip OCSP signature verification simply because the responder sits on an internal network. Status responses are cryptographic data requiring origin and freshness verification.

## 9. Checking CRLs

A CRL is a CA-signed list containing serials of revoked certificates and related metadata. When checking a CRL, verify:

- The CRL was issued by the rightful authoritative CA.
- The CRL signature is valid under an accepted public key.
- The CRL matches the issuer and certificate scope under check.
- `thisUpdate` and `nextUpdate` align with verification time.
- Whether the certificate serial appears in the revoked list.
- If partitioned, delta CRLs, or indirect CRLs are used, whether the verifier supports and combines them per policy.

Operational symptoms:

| Symptom | Possible Cause |
|---|---|
| Cannot download CRL | Distribution URL, DNS, firewall, or distribution server issue |
| Expired CRL | Publication or update schedule missed; cache retaining stale copy |
| Invalid CRL signature | Wrong CRL downloaded, altered data, or wrong issuer |
| Serial flagged revoked | Certificate revoked; inspect reason and revocation timestamp |
| CRL oversized or slow | Large CA scope, poor distribution, or lack of CRL structure support |
| Nodes yield differing outcomes | Inconsistent CRL caches, download times, or source configs |

Never edit a CRL, strip serials, or replace CRL sources with unsigned data to make a certificate pass. If a CRL is broken, restore valid distribution sources or issuance workflows.

## 10. Distinguishing `revoked` from `unknown` and Unreachable Errors

This is one of the most critical distinctions in incident response:

- `revoked` is an explicit negative status result. The certificate must not continue to be accepted under policy.
- `unknown` means the status source cannot identify the certificate. It is not confirmation that the certificate is good.
- Timeout or network failure means the system failed to retrieve status data. It proves neither good nor revoked status.

Policy may define fail-closed or fail-open behavior when status cannot be fetched, depending on risk and business needs. However:

- Fail-closed rejects when required status evidence cannot be obtained; increases assurance while potentially impacting availability.
- Fail-open permits limited continuation when status sources are unavailable; creates risk of unknowingly accepting revoked certificates.
- A `revoked` outcome must never be converted to fail-open merely to keep a service up.
- If fail-open is used, scope, duration, transaction types, and compensating controls must be explicitly approved.

Never flip fail-open/fail-closed modes mid-incident just to silence alerts. Follow approved policies and document operational decisions.

## 11. Caches, Data Freshness, and Cross-Node Differences

OCSP responses and CRLs can be cached to reduce queries. Caching boosts performance yet can cause nodes to produce different outcomes if data refreshes asynchronously.

Check:

- Age of the OCSP response or CRL currently in use.
- `thisUpdate` and `nextUpdate` timestamps.
- Cache lifetime policy and expiration handling.
- Whether caches key by issuer, serial, response type, and environment.
- Whether nodes use the same data sources and trust stores.
- Whether a recent revocation occurred that some nodes have not yet fetched.
- Whether session resumption or open TLS connections inherit prior validation state per policy.

Right after a certificate is revoked, propagation time depends on CA, responder, CRL schedule, caches, and verification policy. For emergency invalidation, establish status refresh mechanisms and handle old sessions or tickets rather than passively waiting for caches to expire unchecked.

## 12. Inspecting Logs and Collecting Evidence

Library error messages vary. Collect evidence categorically rather than relying on one specific error string.

### 12.1. Certificate Information

- Fingerprint of the presented certificate.
- Subject, Issuer, serial number, and SANs needed for diagnosis.
- `notBefore` and `notAfter`.
- Relevant Key Usage, EKU, and Basic Constraints.
- Actual received certificate chain and selected path.
- Trust anchor used during verification.

### 12.2. Environment Information

- Verifying component and its TLS role.
- UTC time on that component and clock sync health.
- Application, verification library, and trust store configuration versions.
- Node or deployment zone experiencing failures.
- SNI, reference identity, and actual endpoint.
- OCSP/CRL outcomes, update timestamps, and status source access errors.

### 12.3. Protecting Sensitive Data in Logs

Public certificates contain no private keys, yet Subject/SAN fields may hold personal data or internal names. Log only fields needed for investigation, restrict log access, and set retention limits. Never log private keys, passwords, secret tokens, or reusable authentication credentials. When cross-referencing certificates, fingerprints usually suffice without copying entire certificates into logs.

## 13. Ordered Practical Diagnostic Workflow

When receiving a certificate authentication incident, follow this sequence:

1. **Isolate roles:** identify who is verifying whose certificate and whether errors appear at client, server, proxy, or backend.
2. **Capture actual certificate:** retrieve fingerprint, issuer, serial, and presented chain from the exact TLS termination point.
3. **Verify path:** confirm intermediates, signatures, and proper trust anchor.
4. **Verify identity:** compare reference identity against the proper SAN type; inspect SNI and selected certificate.
5. **Verify purpose:** check KU, EKU, Basic Constraints, and certificate profile against the active role.
6. **Verify validity:** compare `notBefore`/`notAfter` of every relevant certificate against the verifier's UTC clock.
7. **Verify revocation:** check OCSP/CRL mechanism, returned status, response signature, and freshness.
8. **Inspect environment:** DNS, network, proxy, cache, trust store, and consistency across nodes.
9. **Correlate changes:** check for recent renewals, rekeys, CA swaps, revocations, or config edits near failure onset.
10. **Remediate root cause:** reissue under proper profile, fix target name, distribute intermediates, update trust store, or restore status services via approved workflows.
11. **Retest:** verify both success paths and negative cases that must reject.
12. **Monitor post-fix:** confirm all nodes share identical config and no stale cache entries or out-of-policy sessions persist.

Never disable verification, ignore name mismatches, turn off EKU/KU checks, or accept all revocation statuses to restore traffic. Any temporary mitigation must follow approved incident response policies with strict bounds.

## 14. Quick Symptom Lookup Table

| Symptom | First Group to Check | Evidence to Gather |
|---|---|---|
| Hostname mismatch | Identity | Reference identity, SNI, SAN, and presented certificate |
| Valid cert rejected in mTLS | Purpose | KU, EKU, certificate profile, and CA policy for `clientAuth` |
| `not yet valid` | Validity/clock | `notBefore` and verifier UTC time |
| `expired` | Validity/rollout | `notAfter` of leaf/intermediate and fingerprint per node |
| `revoked` | Revocation status | Serial, issuer, OCSP/CRL source, timestamp, and reason if present |
| `unknown` | Status source | CertID, managed issuer, responder, and CA configuration |
| OCSP timeout | Network/availability | DNS, routes, firewalls, proxies, latency, and responder health |
| CRL stale | Cache/distribution | `thisUpdate`, `nextUpdate`, publication schedule, and per-node cache |
| Only some clients fail | Config differences | Client trust stores, clocks, library versions, and caches |
| Only some backends fail | Rollout differences | Presented certs, trust stores, and OCSP/CRL state per node |
| Still failing after renewal | Out-of-sync rollout | Old/new certs on all endpoints, intermediates, and session tickets |

## 15. Combined Diagnostic Examples

### 15.1. Trusted Server Certificate with Name Mismatch

A client connects to `api.example.org`. The certificate chains cleanly to a trusted CA, is within validity, and has `good` revocation status, yet SAN holds only `internal-api.example.org`.

Conclusion: this is an identity error. Do not add CAs to the trust store or disable name checks. Issue a certificate whose SAN matches the service name verified by clients, or fix client connection configuration if pointing to the wrong name.

### 15.2. mTLS Certificate with Valid Chain Yet Wrong EKU

A server requires client certificates. The certificate is signed by the internal CA and within validity, yet EKU lists only `serverAuth`.

Conclusion: the certificate does not fit client authentication under policy. Issue a certificate using an appropriate `clientAuth` profile or fix configuration if the wrong server certificate is being presented.

### 15.3. Unexpired Certificate Reported Revoked by OCSP

A certificate has a future `notAfter`, matching SAN, and fitting EKU, yet a valid OCSP response reports `revoked`.

Conclusion: reject the certificate per policy. Investigate revocation reason and timestamp, blast radius across systems, rotate keys if needed, and deploy a new certificate after resolving root cause. Never ignore revocation merely because the certificate has not expired.

### 15.4. Some Nodes Report Unknown, Others Report Good

Nodes evaluate the same certificate yet return differing OCSP outcomes. One group reads a stale cached response while another queries an updated responder.

Conclusion: this is a freshness or state consistency issue. Compare `thisUpdate`, `nextUpdate`, caches, and network paths. Synchronize refresh mechanisms and handle responses under a unified policy; never pick `good` merely because it is convenient.

## 16. Post-Fix Regression Testing

After fixing errors, verify both valid cases and cases that must reject:

| Case | Expected Result |
|---|---|
| SAN matches reference identity and path valid | Proceed if remaining checks pass |
| SAN missing or mismatched | Reject identity authentication |
| Server cert with unsuitable EKU | Reject usage purpose |
| mTLS client cert with unsuitable EKU | Reject per client auth policy |
| Certificate prior to `notBefore` | Reject at check time |
| Certificate past `notAfter` | Reject at check time |
| Clock skew distorting validity outcomes | Detect and fix time sync; do not loosen checks indefinitely |
| OCSP returns `revoked` | Reject |
| OCSP returns `unknown` | Handle per unknown policy, never flip to `good` |
| OCSP responder timeout | Apply approved availability policy and log status source failure |
| Expired CRL or invalid signature | Do not accept CRL as valid status evidence |
| Nodes with divergent caches | Sync data and verify consistent outcomes |
| Renewed certificate fully deployed | Full handshake uses new certificate and all checks pass |

Run tests from the actual verifying side and against real nodes. A successful test from an admin workstation does not prove every client, proxy, and backend uses the same trust store or status source.

## 17. Operational Review List

When handling identity, purpose, validity, or revocation errors, confirm:

- Identified the exact verifying component and rejected certificate.
- Checked the certificate path to an accepted trust anchor.
- Clarified reference identity and SAN type to check.
- Did not fall back to CN arbitrarily when SAN mismatches.
- KU, EKU, Basic Constraints, and certificate profile fit the role.
- `notBefore`/`notAfter` of relevant certificates compared against trustworthy UTC clocks.
- Actual certificates presented across all nodes identified via fingerprint.
- OCSP/CRL responses verified for signature, issuer, serial, and freshness.
- `revoked`, `unknown`, and unreachable failures properly distinguished.
- Fail-open/fail-closed policies are approved and not altered arbitrarily mid-incident.
- Caches, session resumption, and cross-node state accounted for during revocation or replacement.
- Logs suffice for investigation without exposing private keys or auth secrets.
- Post-fix regression tests run for both accepted and rejected cases.

## 18. Key Principles to Remember

Certificate authentication failures must be classified into the right layer. Identity answers whether the certificate represents the expected peer; purpose answers whether the key/certificate is authorized for the current role; validity determines whether it is active at evaluation time; revocation status shows whether the CA still stands behind it or has invalidated it. These checks run after or alongside trust path verification and cannot substitute for each other.

When diagnosing, pinpoint the verifying side, capture the actual certificate, check SAN, KU/EKU, UTC time, and OCSP/CRL in sequence. Distinguish `revoked` from `unknown` and network errors; check caches and cross-node drift; fix the right certificate, configuration, or status source. Never bypass verification to force connectivity. Finally, certificate authentication confirms only identity and trust status; authorization must still be evaluated separately.

## Reference Standards

- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile.
- RFC 6960 — X.509 Internet Public Key Infrastructure Online Certificate Status Protocol (OCSP).
- RFC 9525 — Service Identity in TLS.
- RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3.
