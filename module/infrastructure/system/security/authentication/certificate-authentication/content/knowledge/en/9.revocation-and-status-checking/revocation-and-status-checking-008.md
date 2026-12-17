# Verifying Source, Signature, and Validity Period of OCSP Responses

OCSP (Online Certificate Status Protocol) allows a verifying party to query the revocation status of a certificate without downloading an entire Certificate Revocation List (CRL). An OCSP response can indicate that a certificate is in `good`, `revoked`, or `unknown` status. However, the recipient cannot trust the result merely because it received a well-formed message or one with a mathematically valid cryptographic signature.

To use a response safely, the verifying party needs to determine that the response speaks about the right certificate under check, verify that the signer is authorized by a legitimate CA to answer, verify the signature over the response content, and evaluate timestamps to ensure the information is still fresh. A valid signature proves origin and integrity relative to the signing key; it does not by itself prove the response remains valid at the current time.

This lesson presents OCSP verification principles at a general protocol and security level, independent of programming language and deployment platform.

## 1. Role of OCSP in Certificate Status Checking

Once a certificate is issued, it can be revoked before its expiration date. For example, the private key is compromised, the subject no longer controls the name, a device is lost, or the CA discovers erroneous issuance information. The verifying party needs to know whether the certificate has been revoked before accepting it.

With OCSP, the verifying party sends a request to an OCSP responder. The request identifies the certificate to check. The responder returns the status along with supporting verification data. In many protocols, the responder address is published in the certificate via Authority Information Access (AIA), yet the address source only helps locate the service; it does not by itself make responses from that service trustworthy.

An OCSP response needs to be evaluated against at least four questions:

1. Is the response for the exact certificate and exact issuer?
2. Is the response signer the issuer or a responder authorized by the issuer?
3. Is the signature valid over the response content itself?
4. Is the status information sufficiently fresh and still within the accepted time window?

If any critical condition fails, the verifying party should not use the status in the response as trustworthy evidence.

## 2. OCSP Response Structure

An OCSP response has an ASN.1 structure. At a high level, the outer response contains the request processing status. If processing succeeded, the data portion may contain a `BasicOCSPResponse`:

```text
OCSPResponse
|
|-- responseStatus
|
|-- responseBytes (when responseStatus = successful)
    |
    |-- responseType: id-pkix-ocsp-basic
    |
    |-- BasicOCSPResponse
        |-- tbsResponseData
        |   |-- version
        |   |-- responderID
        |   |-- producedAt
        |   |-- responses [one or more SingleResponse]
        |   |   |-- certID
        |   |   |-- certStatus
        |   |   |-- thisUpdate
        |   |   |-- nextUpdate (optional)
        |   |   |-- singleExtensions
        |   |-- responseExtensions
        |
        |-- signatureAlgorithm
        |-- signature
        |-- certs (optional, may contain responder certificate)
```

The signature in `BasicOCSPResponse` protects the `ResponseData` portion (the signed content). The `certs` field, if present, only supplies certificates assisting in identifying the signer. Attached certificates remain input data requiring verification; their presence does not automatically create trust.

### 2.1. Outer Response Processing Status

`responseStatus` indicates whether the responder processed the request successfully. Possible values include `successful`, `malformedRequest`, `internalError`, `tryLater`, `sigRequired`, and `unauthorized`.

Only when the response is successful and has a supported response data type does the recipient proceed to parse `BasicOCSPResponse`. A `tryLater` or `unauthorized` response is not a `good` result; it is a request processing error or status. An error response must not be interpreted as evidence that the certificate has not been revoked.

### 2.2. ResponderID

`responderID` identifies the party signing the response. Per OCSP, the identifier can be based on the responder's name (`byName`) or the responder's key hash (`byKey`). The verifying party uses this field to identify the matching signing certificate and verify the signature.

ResponderID is only signer identification information. It does not prove that party is authorized to answer for the certificate being checked. This authority must be verified separately based on the relationship with the issuing CA and OCSP policy.

## 3. Determining Whether the Response Matches the Right Certificate: CertID

Each `SingleResponse` contains `CertID`, consisting of the main components:

- `hashAlgorithm`: the hash algorithm used to compute issuer identification values.
- `issuerNameHash`: hash value of the issuer name encoded per OCSP rules.
- `issuerKeyHash`: hash value of the issuer's public key per OCSP rules.
- `serialNumber`: serial number of the certificate to check.

The verifying party needs to compute or extract the corresponding values from the certificate under check and confirm that `CertID` in the response matches. Comparing only the serial number is insufficient, because two different CAs can issue certificates with overlapping serial numbers. Combining issuer name, issuer key, and serial binds the response to the right certificate in the right CA context.

Conceptual example:

| Component | Certificate Under Check | CertID in Response |
| --- | --- | --- |
| Issuer name hash | Value computed from certificate's issuer | Must match |
| Issuer key hash | Value computed from issuer's public key | Must match |
| Serial number | Certificate serial number | Must match |
| Hash algorithm | Algorithm used to construct CertID | Must be supported and accepted |

If the response contains multiple `SingleResponse` entries, the verifying party must select the entry whose CertID matches the certificate under check exactly. One must not take the status of the first entry or of another certificate in the same response.

## 4. Determining Whether the Signer Is Authorized to Answer OCSP

A response with a valid signature can still be untrustworthy if the signature was created by an unauthorized key. OCSP allows two common models:

1. The certificate-issuing CA directly signs the response.
2. The CA delegates a separate OCSP responder to sign the response.

### 4.1. Issuing CA Directly Signs the Response

If the response is signed with the issuing CA's key, the verifying party must determine that the signing key belongs to the exact CA that issued the certificate under check and is accepted for this purpose. The trust chain and CA policies must still be applied.

One must not pick an arbitrary CA certificate simply because its display name resembles the issuer. The exact issuing key and CA context matching CertID must be verified.

### 4.2. Delegated Responder

A CA can issue a dedicated certificate for an OCSP responder. Under OCSP's delegation model, the responder certificate must be issued directly by the CA that issued the certificate under check and must permit the OCSP signing purpose via Extended Key Usage `id-kp-OCSPSigning` (`1.3.6.1.5.5.7.3.9`). The verifying party also needs to check the validity period and related constraints of the responder certificate per applicable rules.

Points to check:

- The responder certificate was signed by the exact CA that issued the target certificate.
- EKU includes the `OCSPSigning` purpose.
- If Key Usage is present, it permits appropriate signature operations.
- The responder certificate is valid at the response signing time per verification policy.
- ResponderID in the response identifies the right key or name of the signer.
- Signing key and signature algorithm meet current security policy.

The responder certificate may be included in the response, yet the certificate signature and delegation authority must still be verified. One must not trust the responder certificate simply because it resides in the `certs` field of the very response needing verification.

### 4.3. Distinguishing Responder Authentication from Target Certificate Authentication

These are two distinct subjects:

- The target certificate is the certificate whose revocation status the verifying party wants to know.
- The responder certificate is the certificate identifying the key used to sign the OCSP response, if the responder is delegated.

The verifying party must authenticate the response signer before trusting the supplied status. If the responder uses a separate certificate, it must also check the chain and OCSP signing authority of the responder certificate. The status of the responder must not be confused with the status of the target certificate.

## 5. Verifying the Signature on BasicOCSPResponse

After identifying the signer and checking answering authority, the verifying party verifies the cryptographic signature over `ResponseData` using `signatureAlgorithm` and the signer's public key.

General procedure:

1. Identify the signer certificate based on ResponderID and accepted certificate sources.
2. Verify the signer is the issuer or a responder delegated by the issuer for OCSP.
3. Check the signer certificate and algorithm per trust policy.
4. Obtain the exact public key of the signer.
5. Verify the signature over the standard-encoded ResponseData portion.
6. Reject the response if the signature fails, the algorithm is unsupported, or the signer lacks authority.

A valid signature indicates that the signed content was not altered after signing and was created by a party controlling the corresponding private key, under cryptographic assumptions. It does not prove that the response speaks about the right certificate, that the responder is allowed to answer, or that the information is still fresh. CertID, delegation, and timing steps must still be checked separately.

### 5.1. Signature Algorithms and Policy

The verifying party must check the signature algorithm and its parameters. Weak, deprecated, or insecurely parameterized algorithms should not be accepted simply because a library verification call returns success. Policy may restrict algorithms, key lengths, parameters, and acceptance timeframes.

If the signature is invalid, the error must not be ignored to continue using `good`, `revoked`, or `unknown` inside the response body. The entire response has no verification value for status checking purposes.

## 6. Meaning of Timestamps in an OCSP Response

OCSP has multiple time fields with different meanings. They must be distinguished to avoid accepting a stale response or one created at an unreasonable time.

| Field | Meaning |
| --- | --- |
| `producedAt` | Time the responder generated the response, i.e., when the response content was signed/issued. |
| `thisUpdate` | Time at which the status in `SingleResponse` is known to be accurate or confirmed. |
| `nextUpdate` | Time at which newer status information is expected to be available; this field is optional. |
| `revocationTime` | Recorded revocation time when status is `revoked`. |

`producedAt` does not replace `thisUpdate`. A newly generated response (recent `producedAt`) can still contain old status information (`thisUpdate` too far in the past). Conversely, a recent `thisUpdate` does not prove the response was recently signed if `producedAt` is unreasonable. Timestamps must be evaluated according to their exact roles.

### 6.1. Checking thisUpdate

`thisUpdate` indicates when the status in the response entry is considered accurate. The verifying party must check:

- `thisUpdate` does not lie too far in the future relative to the current clock, accounting for clock skew margin permitted by policy.
- Information is not too old relative to freshness limits required by the verifying party.
- Timestamp is consistent with response issuance time and query context.

If `thisUpdate` is too old, the signature may still be valid yet the information is no longer sufficiently fresh for a current decision.

### 6.2. Checking nextUpdate

When `nextUpdate` is present, it indicates when newer status information is expected to be available. Verifying parties typically treat the response as expired when current time exceeds `nextUpdate`, possibly applying a small clock skew tolerance per policy.

The relationship between `thisUpdate` and `nextUpdate` must be checked; an inverted or unreasonable interval must be rejected. A response past `nextUpdate` should not be accepted simply because its signature is valid.

If `nextUpdate` is absent, that does not mean the response is valid indefinitely. Under OCSP semantics, the responder did not provide an explicit mark for when newer information will be available. The verifying party must apply its own policy on maximum age, cache lifetime, or re-querying; one must not default to keeping the response forever.

### 6.3. Checking producedAt and Clocks

`producedAt` helps the recipient evaluate when the response was generated. A value lying too far in the future may indicate the responder's clock is wrong or the data is invalid. An overly old value may indicate the response was replayed or cached too long.

Clocks of the responder and verifying party must be synchronized to an appropriate degree. Clock skew tolerance must be bounded and documented in policy. If tolerance is too wide, old responses may be accepted longer than expected; if too narrow, slight clock offsets can cause valid verification failures.

## 7. Freshness, Caching, and Anti-Replay

OCSP responders often generate responses periodically or serve multiple requests with a cached response. Caching reduces load and latency, yet creates the requirement to check timestamps.

A cached response should only be used when:

- Signature and responder authority have been verified.
- CertID matches the target certificate exactly.
- `thisUpdate` is sufficiently fresh.
- If `nextUpdate` is present, current time has not exceeded that limit per policy.
- The cache has not retained the response longer than permitted by policy.

### 7.1. OCSP Nonce

An OCSP request can contain a random nonce. If supported by the responder, the response carries the matching nonce in an extension to bind the response to a specific request. The verifying party can check the nonce to reduce the risk of an old response being replayed for a new request.

A nonce does not replace signature or timestamp checks. It must be generated with sufficient randomness, appropriate length, and exact match to the sent value. A responder not supporting nonces may omit this extension; the verifying party needs an explicit policy on whether to accept responses lacking a nonce, especially when using caching or OCSP stapling.

### 7.2. OCSP Stapling

In OCSP stapling, the server attaches the OCSP response during the handshake instead of forcing each client to query the responder. The client must still verify CertID, signer, signature, status, and freshness. The response being attached by the server does not make it automatically trustworthy.

The client must verify the response is bound to the exact server certificate being verified. If the server rotates certificates or uses multiple certificates, an old response from a different certificate cannot be substituted. Time limits and cache policies still apply.

## 8. Interpreting good, revoked, and unknown

Only after verifying source, signature, CertID, and timestamps can the recipient interpret `certStatus`:

| Status | Meaning | General Handling |
| --- | --- | --- |
| `good` | Responder has no information indicating the certificate has been revoked within the scope and time of the response. | May proceed with other certificate checks; `good` does not by itself prove the certificate was validly issued or meets all conditions. |
| `revoked` | Certificate has been revoked; response may include time and reason. | Reject certificate per policy, even if expiration date has not arrived. |
| `unknown` | Responder lacks sufficient information to determine certificate status. | Do not interpret as `good`; handle per policy, typically requiring another status source or rejection. |

`good` is not a comprehensive confirmation of the certificate. It does not replace checking certificate signature, trust chain, validity period, names, Key Usage, Extended Key Usage, or application policy. Nor does it necessarily prove the responder holds a complete issuance record for that certificate; its primary meaning is that the responder does not report the certificate as revoked within its answering scope.

For `revoked`, inspect `revocationTime` and reason code if present. Revocation time can affect how a certificate is evaluated in a historical transaction, yet for typical new connections, a valid revoked status is grounds not to accept the certificate. Any historical exceptions require a separate policy and audit evidence.

## 9. When Must an OCSP Response Be Rejected?

The verifying party must reject or refrain from using a response as trustworthy status evidence in cases such as:

- `responseStatus` is not `successful` or response data type is unsupported.
- No `SingleResponse` with an exactly matching CertID is found.
- ResponderID does not match the signer or a trusted signer certificate cannot be identified.
- Signer is not the issuer and lacks a valid OCSP delegation certificate.
- Responder certificate lacks EKU `OCSPSigning` or fails delegation requirements.
- Response signature is invalid or uses an unaccepted algorithm.
- `thisUpdate` lies too far in the future or data is too old.
- `nextUpdate` has passed or timestamps are inconsistent.
- `producedAt` is unreasonable relative to clock and tolerance policy.
- Mandatory nonce mismatches or response is not bound to the current request per policy.
- Status is `unknown` and no accepted alternative information source exists.

A verification failure must not be turned into `good` status. A revoked certificate must be distinguished from inability to obtain status information. These are two different situations, yet neither permits asserting that the certificate has been verified as not revoked.

## 10. Hard-Fail and Soft-Fail When OCSP Service Is Unavailable

When the responder cannot be contacted or no verifiable response is received, the system needs a policy defining how to proceed:

- **Hard-fail:** reject the connection or transaction if revocation status cannot be verified. This approach suits high-assurance environments, yet can reduce availability when the responder or network fails.
- **Soft-fail:** allow proceeding under certain conditions when status cannot be fetched, usually accompanied by bounds, monitoring, and risk assessment. This approach increases availability, yet may allow a revoked certificate to keep being used while checks fail.

Soft-fail must not be applied implicitly to all errors. Distinguish:

1. Responder unreachable or timeout.
2. Response has bad signature or unauthorized signer.
3. Response is expired or CertID mismatches.
4. Responder returns `revoked` status.
5. Responder returns `unknown` status.

Specifically, signature errors, CertID mismatches, or untrusted signers are evidence of an invalid response; they must not be ignored to proceed as if a `good` status were received. If the organization permits soft-fail when unable to query, scope, duration, certificate types, and exception conditions must be bounded and audited.

## 11. Example of Evaluating a Response

Suppose a verifying party needs to check a certificate with serial `4201`, issued by `Example Issuing CA`. It receives a BasicOCSPResponse with status `good`.

Before using the result, the verifying party performs:

1. Check responseStatus is `successful` and responseType is a supported Basic OCSP Response.
2. Locate SingleResponse whose issuerNameHash, issuerKeyHash, and serial match certificate serial `4201`.
3. Identify responder via ResponderID.
4. Check signer is the exact issuing CA or a responder delegated by that CA; if a delegated responder, verify the certificate was directly issued by that CA and has EKU `OCSPSigning`.
5. Verify signature on ResponseData using signer's public key and an accepted algorithm.
6. Check `producedAt` is reasonable against current time.
7. Check `thisUpdate` is sufficiently fresh and not too far in the future.
8. If `nextUpdate` is present, confirm the response has not expired; if absent, apply response age limit per policy.
9. Check nonce if the request used a nonce and policy requires the response to match.
10. Only after these steps, interpret `good` as the responder not reporting the certificate as revoked within the response scope.

If the signature is valid yet `nextUpdate` has passed, the response is no longer sufficiently fresh. If `CertID` matches yet the signer is not authorized by the issuer, the response is untrustworthy. If the signer is valid and timestamps are fresh yet status is `revoked`, the certificate must be treated as revoked. Each condition has its own meaning and cannot substitute for another.

## 12. Recording and Monitoring the Verification Process

To support auditing and incident handling, the system should log necessary metadata of the OCSP check:

- Target certificate or fingerprint, issuer, and serial number.
- Responder used and verified signer identity.
- Signature verification result and algorithm.
- `producedAt`, `thisUpdate`, `nextUpdate` if present, and local check time.
- Status `good`, `revoked`, `unknown`, or protocol error.
- Whether nonce was used and whether it matched, if policy permits recording.
- Final decision and hard-fail/soft-fail reason if applicable.

Do not write secret data or unnecessary content into logs. Logs require integrity protection, read access control, and appropriate retention periods. Tracking rates of timeouts, expired responses, signature errors, `unknown`, and revoked certificates helps detect responder failures, misconfigurations, or anomalous activity.

## 13. Common Errors

| Error | Risk | Control |
| --- | --- | --- |
| Trusting a response simply because it has a valid signature | Signature may belong to an unauthorized responder. | Verify signer is issuer or delegated responder authorized by issuer. |
| Comparing only serial number | Confuses certificates from different CAs. | Match full CertID, including issuer name hash, issuer key hash, and serial. |
| Trusting attached responder certificate | Sender may attach an untrusted certificate. | Verify chain, issuer, EKU, and OCSP signing authority. |
| Confusing producedAt with status confirmation time | Accepts newly generated response containing stale status data. | Evaluate producedAt alongside thisUpdate and nextUpdate. |
| Ignoring nextUpdate | Uses an expired response. | Check current time and cache limits. |
| Treating missing nextUpdate as indefinite | Retains stale status data without bound. | Apply maximum age policy when nextUpdate is absent. |
| Treating valid signature as proof of freshness | Old responses can be replayed. | Check timestamps, caching, and nonce when appropriate. |
| Interpreting unknown as good | Accepts certificates with undetermined status. | Use alternative source or reject per policy. |
| Soft-failing on all errors | Bypasses bad-signature or mismatched-CertID responses. | Explicitly specify which errors can be handled under exceptions. |
| Trusting OCSP stapling without verification | Server can send wrong-certificate or stale responses. | Verify signer, CertID, signature, and freshness like direct query responses. |

## 14. OCSP Response Verification Checklist

Before using an OCSP response to decide certificate acceptance, confirm:

1. Outer response has status `successful` and supported data type.
2. A `SingleResponse` exists with CertID matching exact issuer and serial of the target certificate.
3. ResponderID accurately identifies the signer.
4. Signer is the issuing CA or a responder validly delegated by that CA.
5. Delegated responder certificate was issued directly by the relevant CA and has EKU `OCSPSigning`.
6. Signature on ResponseData is valid and algorithm meets policy.
7. `producedAt` is reasonable relative to verifying party's clock.
8. `thisUpdate` is sufficiently fresh, not lying too far in the future.
9. `nextUpdate`, if present, has not passed and is consistent with `thisUpdate`.
10. When `nextUpdate` is absent, a response age limit applies per policy.
11. Nonce is checked when required by protocol and policy.
12. `good`, `revoked`, and `unknown` are interpreted properly; errors are not converted to `good`.
13. Hard-fail/soft-fail policy clearly distinguishes network errors from invalid responses.
14. Decisions and check metadata are securely recorded for audit.

Verifying an OCSP response combines checking certificate identification, responder authority, signature, and data freshness. The verifier must trust the right signing key, confirm the response speaks about the right certificate, and ensure timestamps remain suitable. Only when these conditions pass can OCSP status be used as part of the certificate verification decision; verification of trust chain, identity, validity period, and usage purpose of the certificate must still be performed separately.
