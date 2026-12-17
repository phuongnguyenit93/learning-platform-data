# Checking Signatures, Validity Periods, and Clocks on Certificate Paths

When verifying a digital certificate, reading a subject name or seeing an apparently valid signature is not enough to accept the certificate. The verifier must check the signature of every certificate along the path, ensure certificates are within their validity period at the evaluation time, and use a trustworthy time source. An inaccurate clock can cause valid certificates to be rejected or expired certificates to be accepted by mistake.

A certification path links the subject's certificate to a trust anchor through one or more intermediate CAs. The signature on each subordinate certificate is verified using the corresponding issuer's public key. Validity periods of certificates in the path must also be checked against the evaluation time. These steps must be combined with checks for identity, intended usage, CA constraints, revocation status, and algorithm policy.

This lesson presents the principles of checking signatures, validity periods, and clocks on X.509 paths at a general PKI level, independent of programming language and deployment platform.

## 1. Certification Paths and Verification Objectives

An end-entity certificate is typically issued by an intermediate CA. An intermediate CA may be signed by a higher-level CA, continuing until the path terminates at a trust anchor accepted by the verifier.

General model:

```
End-entity certificate
       |
       | signature checked using key of
       v
Intermediate CA
       |
       | signature checked using key of
       v
Higher-level CA
       |
       v
Configured trust anchor
```

In a simple model, the path has three certificates: the end-entity certificate, an intermediate CA certificate, and a root CA certificate. In practice, a CA may have multiple certificates, be cross-signed, or have multiple possible paths. The path builder finds a suitable path; the path validator evaluates that path against standards and policies.

Path verification aims to answer the questions:

- Is the certificate signed by the corresponding issuer's public key?
- Does the issuer's key belong to a CA authorized to issue subordinate certificates?
- Are all certificates requiring inspection within their validity period at the evaluation time?
- Are the algorithms, parameters, and key sizes accepted by policy?
- Does the path terminate at a trusted trust anchor?
- Are constraints and intended usage satisfied?

A valid signature and valid period are necessary conditions, but do not by themselves prove the entire path is trustworthy. A certificate may be properly signed by an untrusted key, or still within validity yet have the wrong hostname or wrong purpose.

## 2. Where Is the Signature Located in an X.509 Certificate?

An X.509 certificate generally consists of three parts:

1. `tbsCertificate`: the certificate contents to be signed, containing Subject, Issuer, Validity, SubjectPublicKeyInfo, and extensions.
2. `signatureAlgorithm`: the algorithm and parameters used to generate the certificate's signature.
3. `signatureValue`: the digital signature value over the `tbsCertificate` content.

The signature is computed over the DER representation of `tbsCertificate`. DER is a deterministic ASN.1 encoding. When verifying, the recipient must use the exact bytes that were signed according to standard rules; it must not decode and then reorder fields or alter the representation before checking.

The verifier also needs to inspect two algorithm fields:

- `signature` inside `tbsCertificate`.
- `signatureAlgorithm` outside `tbsCertificate`.

These two fields must contain the same algorithm identifier and parameters according to the `AlgorithmIdentifier` structure. If they do not match or the parameters are inappropriate, the certificate should not be accepted.

### Certificate Signature Differs from Document Signature

The signature on a certificate is created by a CA to protect the certificate's contents. A signature on a document or message is created by the subject to protect their data. The two signatures may use different keys and algorithms.

For example:

- The CA signs the server's certificate using the CA private key.
- The server uses its own private key in an authentication protocol.
- A user may use another key to sign documents.

When verifying a path, we check the CA's signature on the certificate. When verifying a signed document, we check the signer's signature on the document while also verifying the certificate binding the signer's public key to the appropriate identity.

## 3. Verifying the Signature of Each Certificate

For each subordinate certificate in the path, the verifier uses the Issuer's public key to check the signature on that certificate's `tbsCertificate`. The Issuer's public key is usually contained in the CA certificate that issued the subordinate certificate.

General procedure:

1. Identify the subordinate certificate to check and the candidate Issuer certificate.
2. Verify the issuing relationship via Issuer/Subject and relevant key identifiers if present.
3. Check whether the Issuer CA is permitted to sign subordinate certificates.
4. Extract the public key from SubjectPublicKeyInfo of the Issuer certificate.
5. Read the signature algorithm and parameters of the subordinate certificate.
6. Verify the signature over the exact DER data of `tbsCertificate`.
7. Continue checking the Issuer CA certificate along the path using the higher-level CA's key.

The Issuer DN of the subordinate certificate typically corresponds to the Subject DN of the CA certificate that issued it. Authority Key Identifier and Subject Key Identifier can assist in selecting the right Issuer certificate when multiple certificates have similar names. However, these names and identifiers only assist path building; they do not replace signature verification.

### Example of a Three-Tier Path

Suppose:

- Certificate `service.example.invalid` is issued by `Intermediate CA A`.
- `Intermediate CA A` is issued by `Root CA R`.
- `Root CA R` is installed as a trust anchor.

The verifier performs:

| Certificate to Check | Public Key Used to Verify Signature |
|---|---|
| Service certificate | Public key in Intermediate CA A certificate |
| Intermediate CA A certificate | Public key of Root CA R |
| Trust anchor Root CA R | Obtained from governed trust configuration |

An end-entity certificate does not verify itself using its own key in the standard model. It is verified using its Issuer's key. Likewise, an intermediate CA certificate is verified using the higher-level CA's key.

### Trust Anchors Are Trusted Inputs

In PKI-model path verification, the trust anchor is a pre-established trusted input. It is not necessarily processed as a subordinate certificate in the path. If a trust anchor is represented by a self-signed root certificate, checking the self-signed signature can be useful for detecting data corruption, but a self-signed signature does not establish trust for the root.

Trust in a trust anchor comes from how the public key or root certificate was verified and installed into the trust configuration. Policy may impose additional requirements on the trust anchor's validity period, algorithms, or constraints; follow that policy rather than assuming identical rules apply as to subordinate certificates.

## 4. Checking That a CA Is Authorized to Sign Subordinate Certificates

A mathematically valid signature is not enough to prove the signer is authorized to issue certificates. The Issuer certificate must satisfy CA constraints and intended usage.

Important fields and extensions include:

- **Basic Constraints:** indicates whether the certificate is a CA via `CA:TRUE` or `CA:FALSE`; may contain `pathLenConstraint` limiting the number of intermediate CAs below it.
- **Key Usage:** if this extension is present, a CA certificate used to sign subordinate certificates must have the `keyCertSign` bit enabled per the applicable profile.
- **Name Constraints:** restricts the namespaces a subordinate CA is permitted to issue for.
- **Certificate Policies:** may restrict accepted certificate policies.
- **Path length:** limits intermediate CA depth according to configuration and validation rules.

For example, an end-entity certificate might be validly signed by a key in an Issuer certificate whose `CA:FALSE` is set. In that case, the path is invalid because the Issuer is not authorized to act as a CA under Basic Constraints.

The verifier must enforce constraints across the entire path. It must not merely verify individual certificate signatures while ignoring CA roles and authority.

## 5. Signature Algorithms and Parameters Must Be Accepted

A signature can verify mathematically yet still fail to meet security policy. For instance, the algorithm may have been deprecated, the key may be too short, or parameters may no longer be secure.

When evaluating a signature, check:

- The OID of the signature algorithm.
- Algorithm parameters and parameter encoding.
- Public key type and key size.
- Strength of the hash function if the signature algorithm uses one.
- Curve or domain parameters for the corresponding cryptosystem.
- Limits defined by organizational standards and policies.

RSA, ECDSA, EdDSA, and other signature schemes have distinct verification rules. Do not guess combinations of hash functions, padding, or parameters. Use a standards-compliant verifier and an organization-approved algorithm list.

Algorithm policies must be updated over time. A certificate issued when an algorithm was still accepted may no longer satisfy a new policy. In that case, the organization may need to reissue the certificate using an appropriate key or algorithm.

Do not confuse a valid signature with a sufficiently strong algorithm. These two steps are related but represent different decisions: signature verification checks cryptographic consistency; algorithm policy evaluates whether that mechanism is still permitted for use.

## 6. The Validity Field: notBefore and notAfter

Each X.509 certificate has a `Validity` field containing two timestamps:

- `notBefore`: the time when validity begins.
- `notAfter`: the time when validity ends.

Under standard validity checking, a certificate is temporally valid at evaluation time `t` when:

`notBefore <= t <= notAfter`

The evaluation time must fall within the validity interval. If the evaluation time is earlier than `notBefore`, the certificate is not yet valid. If the evaluation time is later than `notAfter`, the certificate has expired.

Example:

```
Validity:
    Not Before: 2026-04-01 00:00:00 UTC
    Not After : 2027-04-01 00:00:00 UTC
```

If the evaluation time is 2026-06-15 UTC, the certificate is within its validity period. If the system clock thinks the current time is 2026-03-31 UTC, it may reject the certificate as not yet valid. If the clock runs slow and shows 2027-03-30 while real time has passed `notAfter`, the system may mistakenly accept an expired certificate.

Timestamps are encoded using appropriate ASN.1 time types, usually UTCTime or GeneralizedTime. Tools may render them as human-readable dates and times; the verifier must parse values and time zones accurately according to standards.

## 7. Checking Validity Periods Across the Entire Path

Not only the end-entity certificate needs to be unexpired. Intermediate CA certificates along the path must also satisfy validity checks at the evaluation time according to verification rules.

Example:

| Component | Validity | Outcome at Evaluation Time |
|---|---|---|
| Service certificate | Unexpired | Passes time check |
| Intermediate CA A | Expired | Fails |
| Root CA R | Configured trust anchor | Evaluated per trust anchor policy |

In this example, the service certificate is unexpired, but the intermediate CA certificate is expired. Under standard validity checking, the path cannot be accepted simply because the end-entity certificate is still valid.

A trust anchor is a special case because it is a trusted input, not necessarily a subordinate certificate processed in the path. If the trust anchor is represented by a certificate, system policy may explicitly stipulate whether to check the root certificate's validity period and what constraints apply. Do not automatically skip or automatically apply the exact same rules to a root without considering the trust model.

### Checking Every Certificate Against the Same Evaluation Time

When evaluating a path for a current connection, certificates in the path should be checked against the same trustworthy evaluation time. Avoid inadvertently using different times for different certificates due to clock changes or components independently reading their own clocks.

For historical verification, the evaluation time may be a past point in time established by trusted evidence and archival policy. This differs from verifying a new connection at the current time.

## 8. How Does the System Clock Affect Verification?

Certificates use absolute times, typically represented in UTC. The verifier compares `notBefore` and `notAfter` against what the system believes is the current time.

If the clock is inaccurate, verification results can be wrong:

- **Clock running fast:** valid certificates may be treated as expired.
- **Clock running slow:** expired certificates may be treated as valid; not-yet-valid certificates may be accepted prematurely.
- **Clock stepped backward:** the system may revert to accepting certificates or tokens that have expired in real time.
- **Clock jumping suddenly:** sessions, renewal schedules, and status checks may yield inconsistent results.
- **Wrong time zone or time interpretation:** a UTC value may be misread as local time, causing an offset of several hours.

Therefore, the clock is part of the security foundation. It affects certificate verification, tokens, timestamps, logs, incident detection, and many other expiration policies.

### UTC and Time Zones

Timestamps in certificates are interpreted according to standard encoding rules, typically normalized to UTC. Servers can display local time to operators, but comparisons must use properly normalized time values.

Do not manually add or subtract time zones if libraries and parsers already handle UTC properly. Distinguish clock offset errors from time zone display formatting.

## 9. Time Synchronization and Protecting Time Sources

Systems need a reliable time source and drift-monitoring mechanisms. Depending on the environment, an organization's time synchronization infrastructure or a managed time service may be used. Crucially, the time source, transmission path, configuration, and modification permissions must be controlled.

Operational principles:

- Synchronize time from organization-approved sources.
- Have multiple suitable reference sources to detect when one source is faulty or unavailable.
- Monitor clock offset and alert when thresholds are exceeded.
- Protect time synchronization configuration and time server administrative access.
- Use appropriate authentication or protection mechanisms for the sync protocol if supported by the environment.
- Log events where the clock is adjusted, stepped backward, or loses sync.
- Check the clock after machine recovery, device migration, or virtualization configuration changes.
- Ensure logging systems, CAs, OCSP responders, and verifiers have consistent time.

A system may synchronize with a time source and still be wrong if that source itself is faulty or manipulated. Thus, cross-monitoring, privilege restrictions, and procedures for handling untrusted time sources are necessary.

### NTP and Synchronization Mechanisms

NTP is a common protocol for synchronizing clocks over a network. In high-security environments, consider how time sources are authenticated or protected, such as Network Time Security (NTS) when appropriate. Merely configuring a time server address does not guarantee that time source is trustworthy.

Not all systems require the same time precision. Requirements depend on certificate lifetimes, token lifetimes, timestamping needs, and service risk. However, every verifying system needs to know its current clock offset and have a clear handling policy.

## 10. Clock Skew and Tolerance Policies

Clock skew is the discrepancy between a system's clock and a trusted reference time. Some protocols or applications may allow a small tolerance to handle operational drift, but should not arbitrarily extend certificate validity periods.

For example, if a certificate has `notBefore` at 10:00 UTC while the client displays 09:59 UTC, the connection may fail because the client believes the certificate is not yet valid. If the system has a tolerance policy, its scope and rationale must be clearly defined.

When designing a tolerance, consider:

- Actual clock drift across systems.
- Accuracy of time sources.
- Certificate lifetime and service sensitivity.
- Behavior of relevant verifiers and protocols.
- Potential creation of an acceptance window before or after validity.
- Compliance requirements and organizational policies.

Tolerance should not be used to mask prolonged clock failures. If a not-yet-valid or expired certificate had to be accepted because of a wrong clock, address the time root cause instead of endlessly widening the validity window.

### Do Not Apply One Tolerance Number to Every System

There is no universal clock skew value suitable for all certificates and all protocols. Each policy must specify whether tolerance is allowed, which step it applies to, how much is permitted, and how it is logged. If standards or verification profiles require rejecting outside validity boundaries, the verifier must comply with that requirement.

## 11. Current-Time Verification vs. Historical Verification

For a new connection, the evaluation time is typically the verifier's current time. However, for documents or software signed in the past, the question may be: was the signature created while the certificate was still valid?

Distinguish between:

- **Current verification time:** the current time used when evaluating a certificate for a new connection or transaction.
- **Claimed signing time:** time information recorded by the signer in data or signature attributes; by itself it does not prove that time is true.
- **Trusted timestamp:** evidence signed by a Time-Stamping Authority (TSA), binding a timestamp to data or a signature according to a standard protocol.
- **Historical evaluation time:** a point in time chosen by policy when verifying old signatures, based on available trusted evidence.

A self-declared `signingTime` field from a signer is not equivalent to a trusted timestamp. A signer can enter any timestamp. To prove data existed at a given time, the system needs a timestamp from a TSA or accepted independent evidence.

### Example of Verifying a Signed Document

A document was signed in May while the signer's certificate was valid. In August, the certificate expired. If the document has a trusted timestamp proving the signature existed in May and policy allows historical verification, the certificate's expiration in August does not automatically invalidate the historical signature.

However, revocation status and revocation time, certification chain, algorithms, timestamps, and evidence stored at the relevant time must also be evaluated. Without trustworthy evidence of signing time, relying solely on a date/time written by the signer is insufficient to conclude the signature was created while the certificate was valid.

## 12. Issuer Certificate Validity and CA Chains

An end-entity certificate may still be valid while the intermediate CA certificate has expired. In that case, the path may no longer be valid at the current time. Similarly, if the intermediate CA is unexpired but a higher-level CA certificate in the path fails validity or policy, the path may also be rejected.

Example:

- Service certificate: 2026-06-01 to 2027-06-01.
- Intermediate CA: 2025-01-01 to 2026-01-01.
- Verification time: 2026-09-01.

The service certificate is unexpired, but the Intermediate CA expired before the verification time. Under typical policy, the path fails the intermediate certificate validity check.

When issuing certificates, a CA must ensure subordinate certificate validity periods do not exceed limits permitted by policy and the issuing CA's own validity period. However, a subordinate certificate having an earlier `notAfter` than the CA certificate does not replace validity checking at the verifier.

For trust anchors, trust policy may specify separate validity and constraint rules. Distinguish root certificates stored in the trust store from intermediate CA certificates verified as part of a path.

## 13. Revocation Differs from Validity Period and Signatures

The following three checks answer three distinct questions:

| Check | Question | Example Failure Result |
|---|---|---|
| Signature | Was the certificate content signed by the corresponding Issuer's key? | Invalid signature or modified data |
| Validity | Does the certificate fall within the notBefore–notAfter range at evaluation time? | Not yet valid or expired |
| Revocation | Has the CA marked the certificate as no longer accepted? | Present in CRL or OCSP returns revoked |

A certificate with a valid signature and unexpired validity period can still be revoked. A certificate that has not been revoked but has expired must still be rejected by validity checks. A certificate that is unexpired and unrevoked but has an invalid signature also cannot be accepted.

Revocation status is commonly checked via CRL, OCSP, or another policy-specified mechanism. The freshness of revocation information also depends on time. The verifier should not treat inability to reach a revocation service as proof that the certificate is unrevoked.

## 14. Common Clock Errors and Remediation

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Certificate reported not yet valid right after issuance | Verifier clock running slow or notBefore set in the future | Check UTC, time source, and issuance time |
| Certificate reported expired prematurely | Clock running fast or validity misconfigured | Cross-check time source and notAfter value |
| Some machines succeed verification while others fail | Clocks skewed across machines or differing tolerance policies | Synchronize and monitor time across the entire system |
| Logs show events out of order | Clock jumps or unsynchronized machines | Use a unified time source and log adjustments |
| Tokens or sessions expire inconsistently | Services using different times | Check clocks, caches, and expiration calculations |
| Historical certificate rejected even though signature preceded expiry | Missing trusted timestamp or policy only evaluates current time | Determine verification type required and retain appropriate evidence |

Do not alter the date/time of a single machine just to make a certificate "work" without identifying the root cause. Changing clocks can affect authentication, logs, transactions, tokens, and dependent systems.

## 15. Signature and Validity Verification Workflow on a Path

A path evaluation workflow can be organized into these steps:

1. **Receive inputs:** end-entity certificate, necessary intermediate CA certificates, and trust anchors from trusted configuration.
2. **Build candidate path:** identify matching Issuers for each certificate, using names and key identifiers to assist CA selection.
3. **Verify signature of each subordinate certificate:** use the Issuer's public key to verify the signature over DER `tbsCertificate`.
4. **Check algorithms and parameters:** reject algorithms, keys, or parameters that do not meet policy.
5. **Check CA authority:** confirm Basic Constraints, Key Usage, Name Constraints, and path length limits.
6. **Check validity periods:** compare notBefore/notAfter of each certificate requiring evaluation against the same trustworthy time.
7. **Check revocation status:** apply CRL, OCSP, or required status mechanisms.
8. **Check purpose and identity:** confirm EKU, Key Usage, SAN, or reference identifier matches the transaction.
9. **Evaluate trust anchor:** ensure the path terminates at an accepted trust anchor and meets configuration constraints.
10. **Produce outcome:** accept, reject, or return indeterminate status per policy; record reasons.

Standard verifiers typically perform many of these checks as part of the path validation algorithm. The list above helps operators understand the required conditions; do not replace a standard verifier with a manual set of checks missing constraints.

### High-Level Processing Diagram

```mermaid
flowchart TD
    A[Receive certificates and trust anchor] --> B[Build candidate path]
    B --> C[Verify signature of each subordinate certificate]
    C --> D{Signature and algorithm valid?}
    D -- No --> X[Reject path]
    D -- Yes --> E[Check CA authority and constraints]
    E --> F{Constraints satisfied?}
    F -- No --> X
    F -- Yes --> G[Read trustworthy evaluation time]
    G --> H[Check notBefore and notAfter]
    H --> I{All checked certificates unexpired?}
    I -- No --> X
    I -- Yes --> J[Check revocation and purpose]
    J --> K{Meets policy and trust anchor?}
    K -- No --> X
    K -- Yes --> L[Accept path]
```

The diagram illustrates general logic. An actual implementation may build paths and evaluate certain conditions in a different internal order, but the final outcome must meet standard and policy requirements.

## 16. Handling Errors and Indeterminate Results

Not all verification failures share the same cause or handling. Classification helps avoid bypassing security errors or causing unnecessary disruptions.

| Outcome | Meaning | Handling Direction |
|---|---|---|
| Invalid signature | Data may be modified or verification key is wrong | Reject; check source and path |
| Issuer not found | Missing intermediate certificate or candidate path | Obtain certificate from trusted source or check configuration |
| Certificate not yet valid | Evaluation time is before notBefore | Check clock and issuance time; do not bypass arbitrarily |
| Certificate expired | Evaluation time is after notAfter | Reissue or use historical verification workflow if appropriate |
| Disallowed algorithm | Signature may verify mathematically but violates policy | Reissue with an accepted algorithm |
| CA not authorized to sign | Basic Constraints or Key Usage unsatisfied | Reject path |
| Revocation status unknown | Insufficient info from CRL/OCSP | Handle per approved hard-fail/soft-fail policy |
| Untrustworthy clock | Cannot reliably determine evaluation time | Restore time source before making sensitive decisions |

Do not collapse every error into a generic "certificate invalid" message in operational logs. External responses may remain at a safe high level, but internal logs must record error codes and sufficient context for investigation without exposing secrets.

## 17. Testing Signatures, Validity Periods, and Clocks

Testing must confirm the verifier properly rejects invalid paths and accepts valid paths under controlled time conditions.

| Test Case | Expected Result |
|---|---|
| Subordinate certificate signed by valid Issuer key | Signature passes verification step |
| One byte in signed data modified | Signature becomes invalid |
| Subordinate certificate uses key not matching Issuer | Reject path |
| Intermediate CA certificate has invalid signature | Reject path |
| Signature algorithm prohibited by policy | Reject even if math verifies |
| Certificate before notBefore | Reject per validity check |
| Evaluation time exactly at notBefore | Passes time check per applicable boundary rule |
| Certificate exactly at notAfter | Passes time check per applicable boundary rule |
| Evaluation time after notAfter | Reject due to expiration |
| End-entity unexpired but intermediate CA expired | Reject path per validity check |
| Clock running slow | Detect offset; do not extend validity beyond policy |
| Clock running fast | Detect offset; do not falsely reject without investigation |
| Clock stepped backward abruptly | Record and handle per time policy |
| OCSP/CRL unavailable | Apply indeterminate status policy |
| Historical certificate with trusted timestamp | Evaluate per historical verification policy |

Maintain a test suite containing valid certificates, modified certificates, expired certificates, not-yet-valid certificates, and paths missing intermediate CAs. Clocks in test environments should be controllable or mockable to test boundary timestamps without altering production system time.

### Clock Testing Requires Monitoring

Beyond functional tests, confirm:

- Does the clock synchronize with an approved time source?
- How is offset measured and alerted?
- How does the system handle loss of the time source?
- Are clock adjustment events logged?
- Do dependent services share the same time base?
- After restoring synchronization, do verification outcomes return to consistency?

## 18. Example Path Analysis

Suppose a service has an end-entity certificate with:

```
Subject: service.example.invalid
Issuer: Intermediate CA A
Validity:
    Not Before: 2026-05-01 00:00:00 UTC
    Not After : 2027-05-01 00:00:00 UTC
Signature Algorithm: Algorithm A
```

The Intermediate CA A certificate has:

```
Subject: Intermediate CA A
Issuer: Root CA R
Validity:
    Not Before: 2025-01-01 00:00:00 UTC
    Not After : 2027-01-01 00:00:00 UTC
Basic Constraints: CA:TRUE
Key Usage: keyCertSign
```

Root CA R has been verified by administrators and installed as a trust anchor per policy. The verifier's trustworthy time is 2026-10-01 UTC.

Analysis:

1. The service certificate is within validity at 2026-10-01.
2. Intermediate CA A is also within validity at that time.
3. The service certificate signature must verify using Intermediate CA A's public key.
4. Intermediate CA A's certificate signature must verify using Root CA R's public key.
5. Intermediate CA A has Basic Constraints and Key Usage appropriate for its CA role per the example.
6. Signature algorithms and parameters of both certificates must be accepted by policy.
7. The verifier still must check revocation, SAN/service identifier, EKU, and other constraints.

If the verifier machine's clock runs fast at 2027-06-01 UTC, the service certificate may be reported expired even though real time is still 2026-10-01. If the clock runs slow at 2026-04-01 UTC, the service certificate may be reported not yet valid. Both outcomes stem from an inaccurate time base, not from any change to the certificate signature.

If Intermediate CA A expired on 2026-01-01, the path will fail the validity check at 2026-10-01 even though the service certificate is unexpired. This demonstrates the need to check all evaluated certificates on the path, not only the end-entity certificate.

## 19. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| A valid certificate signature means the certificate is trustworthy | Must verify Issuer key and path to trust anchor |
| Only the end-entity certificate signature needs checking | Signatures of subordinate certificates along the path must be checked |
| Issuer DN matching Subject DN is sufficient | Must verify signature, key identifiers, and constraints |
| If the end-entity is unexpired, the path is valid | Intermediate CAs must also pass validity checks |
| A self-verifying root signature creates a trust anchor | Trust anchors must be established via a trust governance process |
| Local clock looking correct is enough | UTC time and protected, monitored time sources are needed |
| Adding a few minutes avoids notBefore errors | Tolerance must be permitted by policy and verification profile |
| Self-declared signingTime is proof of time | A trusted timestamp or independent evidence is needed |
| Expired certificates always invalidate old document signatures | Historical verification can use timestamps and dedicated policies |
| A valid signature means the algorithm is still secure | Algorithms and parameters must be checked against policy |
| Unreachable CRL/OCSP means not revoked | This is an indeterminate state, requiring policy-based handling |

## 20. Operational Checklist

Before accepting a certificate path, verify:

- Does the path terminate at a configured and accepted trust anchor?
- Is every subordinate certificate's signature verified using the appropriate Issuer key?
- Does the DER data verified match the exact signed content?
- Are the two signature algorithm fields consistent?
- Do algorithms, parameters, and key sizes meet policy?
- Do Issuer CAs have appropriate Basic Constraints and Key Usage?
- Are Name Constraints and path length limits enforced?
- Do notBefore and notAfter of each evaluated certificate cover the evaluation time?
- Does the trust anchor have separate validity policies or constraints?
- Is the clock synchronized with a trusted time source?
- Is clock offset monitored and alerted?
- Is there a clear policy for clock skew and indeterminate time states?
- Are CRL/OCSP fresh and valid per policy?
- Do identity, SAN, EKU, and intended usage match the transaction?
- For historical signatures, are trusted timestamps and required evidence present?
- Are verification outcomes and rejection reasons logged appropriately?

## 21. Practice Scenarios

**Scenario 1: End-entity certificate signature is valid, but intermediate CA signature is invalid**

A server certificate has a valid signature according to the public key in the intermediate CA certificate. However, the signature on the intermediate CA certificate cannot be verified using the higher-level CA's key. Can the path be accepted?

No. The intermediate CA's key has not been authenticated along the path. A valid signature on the end-entity certificate does not establish trust for an intermediate CA whose own certificate is unverified.

**Scenario 2: End-entity certificate is unexpired, but intermediate CA is expired**

A server has an unexpired certificate, but the intermediate CA certificate expired by the verification time. Can it be accepted because the server certificate is still valid?

Not under standard path validity checking. The intermediate CA certificate must also meet validity conditions at the evaluation time, per applicable policy.

**Scenario 3: Client clock running slow**

A certificate is issued with notBefore at 12:00 UTC. The client shows 11:55 UTC while real time is 12:05 UTC. The connection is rejected as certificate not yet valid. How should this be handled?

Check the time source and clock offset first. Do not manually alter notBefore or disable validity checks. If an approved tolerance policy exists, apply it within its exact scope; otherwise, restore a trustworthy clock and re-verify.

**Scenario 4: Slow clock causes acceptance of an expired certificate**

Real time has passed notAfter, yet the verifier's clock still displays before notAfter. The system accepts the certificate. Is this a signature bug?

No. The signature may be completely valid; the fault lies in the time base. Fix the clock, identify affected decisions, and re-evaluate sessions or transactions accepted during the skewed period.

**Scenario 5: Document has signingTime prior to expiration**

A document was signed using a certificate that is now expired. The document has a self-declared `signingTime` field from the signer recording a date prior to expiration. Is this sufficient evidence for historical verification?

Not yet sufficient. Self-declared `signingTime` does not prove the signing time. A trusted timestamp or policy-accepted independent evidence is needed, along with related certificate and status information at that time.

**Scenario 6: Signature verifies, but algorithm has been removed from policy**

A certificate has a signature that verifies mathematically, yet its algorithm was deprecated by the organization. Can it be accepted?

No. Signature verification and algorithm acceptance decisions are separate steps. If the algorithm does not meet policy, the path must be rejected or handled via an approved transition workflow.

## 22. Decision Workflow

When evaluating signatures, validity periods, and clocks on a certificate path, perform:

1. **Identify trust anchor:** retrieve anchors from an approved trust configuration or process.
2. **Build path:** locate matching Issuer certificates for the end-entity and intermediate CAs.
3. **Verify signatures:** check signatures on each subordinate certificate using the corresponding Issuer public key.
4. **Check CA authority:** evaluate Basic Constraints, Key Usage, Name Constraints, and path limits.
5. **Evaluate algorithms:** check OIDs, parameters, key types, and cryptographic policy.
6. **Obtain trustworthy time:** use a synchronized and monitored clock.
7. **Check validity periods:** compare notBefore/notAfter across the entire path against the same evaluation time, per trust anchor rules.
8. **Check status and purpose:** verify revocation, SAN, EKU, and usage policy.
9. **Handle exceptions:** distinguish invalid signature, expired, not yet valid, indeterminate revocation status, and clock errors.
10. **Record results:** log the chosen path, evaluation time, check outcomes, and acceptance or rejection reasons.

A correctly verified signature indicates certificate contents match the Issuer's key; validity indicates whether the certificate is permitted for use at the evaluation time; a trustworthy clock makes time comparisons meaningful. Only by combining these checks with trust anchors, CA constraints, revocation status, identity, and algorithm policies does the verifier have a basis for evaluating certificate paths consistently.
