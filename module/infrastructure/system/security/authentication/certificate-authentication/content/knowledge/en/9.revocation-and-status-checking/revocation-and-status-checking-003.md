# OCSP and the Meaning of good, revoked, and unknown

OCSP (Online Certificate Status Protocol) is a protocol that allows a checking party to query the revocation status of a specific certificate from a responder. Instead of downloading an entire revocation list like a CRL, the checking party sends certificate identification information and receives a signed response. The response typically indicates whether the certificate is reported as `good`, `revoked`, or `unknown`.

These three statuses only describe the revocation status lookup result for the requested certificate. They do not replace verification of the certificate signature, the path to a trust anchor, validity period, identity, usage purpose, or algorithm policy. Specifically, `good` does not mean the certificate is definitely valid for every purpose; `unknown` does not mean the certificate has not been revoked; and an OCSP response with status `revoked` must be handled as revocation information according to policy.

This lesson belongs to module `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION`, chapter `Certificate Revocation and Status`. The content presents OCSP and certificate status management at a general PKI level, independent of programming language and deployment platform.

After this lesson, learners will be able to:

- Describe the role of OCSP and the main components of a request/response.
- Distinguish the certificate statuses `good`, `revoked`, and `unknown` from the outer OCSP response processing status.
- Verify responses, responder identity, certificate scope, and data freshness.
- Handle stale, invalid-signature, unauthorized, or indeterminate responses.
- Explain OCSP stapling, caching, nonce, and privacy considerations.
- Build safe policies and tests when the OCSP service is unavailable.

## 1. What Problem Does OCSP Solve?

An X.509 certificate has a validity period recorded in `notBefore` and `notAfter`. However, situations can arise where a certificate needs to be revoked before its expiration date: private key compromise, subject leaving the organization, lost device, misissued certificate, or the CA discovering an issuance incident.

The authenticating party needs to know whether the certificate has been revoked at the time of checking. A CRL (Certificate Revocation List) provides a list of revoked certificates. OCSP enables querying the status of a specific certificate, typically based on issuer and serial number.

Basic OCSP flow:

```text
Checking Party                       OCSP Responder
     |                                      |
     |---- CertID status request ---------->|
     |                                      |
     |                  Identify issuer and serial
     |                  look up certificate status
     |                                      |
     |<--- Signed OCSP response ------------|
     |                                      |
     | Verify responder, signature,         |
     | CertID, and response timestamps      |
     |                                      |
     | Evaluate good / revoked / unknown    |
     | per authentication policy            |
```

OCSP can reduce the amount of data that must be downloaded compared to CRLs and provide information for an individual certificate. However, it introduces dependencies on the responder, status data sources, response freshness, and policies for handling query failures.

OCSP does not by itself verify the entire certificate. A party may receive a `good` response while the certificate must still be rejected because the CA is untrusted, the certificate signature is invalid, the target name does not match, the certificate is expired, or the EKU is inappropriate.

## 2. Identifying a Certificate with CertID

An OCSP request must accurately identify the certificate the checking party wants to look up. In OCSP, the `CertID` structure typically includes:

- `hashAlgorithm`: the hash algorithm used to generate identification values.
- `issuerNameHash`: the hash value of the issuer name encoded as specified by the standard.
- `issuerKeyHash`: the hash value of the issuer's public key component per OCSP rules.
- `serialNumber`: the serial number of the certificate to look up.

Combining issuer information with the serial number distinguishes the certificate within the issuing CA's scope. A serial number alone is insufficient to uniquely identify a certificate across the entire PKI because different CAs can issue certificates with the same serial number.

The checking party must ensure that CertID is constructed from the correct issuer certificate. If the wrong issuer is used, the responder may return `unknown` or a mismatched response. A response for a different CertID must not be interpreted as the status of the certificate being authenticated.

Conceptual example:

- End-entity certificate has issuer Intermediate CA A and serial number 1234.
- Checking party constructs CertID from Intermediate CA A's name and public key along with serial number 1234.
- The OCSP responder looks up the status for this exact identifier.
- The checking party verifies that the response contains the CertID matching the request.

This is why CertID must be checked in the response, rather than merely reading the `good` or `revoked` string returned by the responder.

## 3. Distinguishing Response Status and Certificate Status

An OCSP message has two distinct layers of results:

1. **Response status:** indicates whether the responder could process the request at the protocol level.
2. **Certificate status:** indicates the status of the certificate identified by CertID within a successful response.

Outer response statuses can include:

| Response status | General Meaning | Handling |
|---|---|---|
| `successful` | The responder generated a response to the request | Proceed to check signature, CertID, timestamps, and certificate status |
| `malformedRequest` | The request is malformed or invalid | Fix the request; do not infer certificate status |
| `internalError` | The responder encountered an internal error | Treat as a service error; apply fallback policy |
| `tryLater` | The responder asks to try again later | May retry within limits; do not treat as good |
| `sigRequired` | The request requires a signature per responder policy | Construct an appropriate request if permitted |
| `unauthorized` | The responder does not accept or is not permitted to process the request | Do not use the response to conclude status |

Only when response status is `successful` and valid response data is present does the checking party evaluate the certificate status. A `tryLater` response does not contain a conclusion that the certificate is `unknown`; it is a protocol-layer error or processing status.

Three main certificate statuses:

| Certificate status | Meaning |
|---|---|
| `good` | The responder has no record of the certificate being revoked according to the data and scope it manages at the response time. |
| `revoked` | The responder indicates the certificate has been revoked; the response may include revocation time and reason. |
| `unknown` | The responder does not have sufficient information to determine the status of the requested certificate. |

These two layers must be kept separate in design, logs, and testing. Do not turn protocol errors into certificate statuses, and do not treat every unsuccessful response as `unknown`.

## 4. The good Status

`good` is typically the expected result when checking revocation status, but its meaning is limited. It indicates the responder has no information showing that the certificate identified by CertID has been revoked within the scope of data the responder provides.

`good` does not assert any of the following:

- That the certificate was definitely validly issued.
- That the CA signature on the certificate is definitely valid.
- That the certificate path terminates at a trust anchor accepted by the checking party.
- That the certificate is still within its validity period at the time of use.
- That the identity in the certificate matches the server, user, or workload being authenticated.
- That Key Usage and EKU are appropriate for the current purpose.
- That algorithms and key sizes meet policy.
- That the private key has never been copied or used without authorization.
- That all status sources across the entire system are synchronized.

In particular, according to OCSP semantics, `good` is not necessarily confirmation that the certificate was actually issued. It is a revocation status result for the queried identifier. The authenticating party must still build and verify the certificate path according to policy.

Example: a responder returns `good` for a certificate with the queried serial number. However, that certificate was signed by a test CA that is not in the production service's trust store. The production service must still reject it because the path is untrusted.

Another example: the responder returns `good`, but the certificate's SAN does not match the service name the client wants to connect to. Identity authentication still fails.

Therefore, `good` should not be logged or displayed as "certificate comprehensively valid". It should be accurately described as the revocation status reported by the responder, with the overall certificate verification result recorded separately.

## 5. The revoked Status

`revoked` means the responder reports that the certificate has been revoked. The response may include:

- `revocationTime`: the recorded time of revocation.
- `revocationReason`: the revocation reason if provided.
- Additional information per the response structure and applicable profile.

Common revocation reasons include:

| Reason | Meaning |
|---|---|
| `keyCompromise` | Corresponding private key compromised |
| `CACompromise` | CA private key compromised |
| `affiliationChanged` | Subject's relationship or organizational unit changed |
| `superseded` | Certificate has been replaced |
| `cessationOfOperation` | Subject or related operation has ceased |
| `privilegeWithdrawn` | Related privilege or status has been withdrawn |
| `certificateHold` | Certificate is temporarily suspended per policy |

If the response is valid and the status is `revoked`, the authenticating party must reject the certificate per applicable policy. The session must not proceed merely because the certificate is not yet expired or the CA signature still verifies.

The revocation time is significant in historical evaluation. For example, a signature created before the key compromise time may need to be evaluated based on a trusted timestamp, status evidence at signing time, and long-term signature policy. Current `revoked` status does not automatically answer every question about a past signature's validity.

The `certificateHold` reason has a temporary suspension nature depending on the applicable mechanism and policy. Lifting a hold status or changing status must follow defined procedures; one must not infer that every `revoked` status can be restored to `good`.

## 6. The unknown Status

`unknown` indicates that the responder does not have enough information to determine the status of the queried certificate. This can occur when:

- The responder does not manage the issuing CA or has no data about that issuer.
- The certificate or serial number is not in the status database the responder queries.
- CertID was constructed from the wrong issuer.
- The responder cannot map the request to the certificate data it manages.
- The status data infrastructure is not yet synchronized or lacks necessary information.

`unknown` is not synonymous with `good`. The responder is not confirming that the certificate has not been revoked; it is stating that it cannot reach a conclusion. If a system accepts `unknown` as `good`, an attacker could exploit a responder that does not know the certificate to bypass status checks.

When receiving `unknown`, the authenticating party needs to:

1. Check whether CertID was built from the right issuer and serial number.
2. Verify whether the responder is an accepted status source for that CA.
3. Check whether another responder or status source permitted by policy exists.
4. Possibly use a valid CRL if that is a pre-designed fallback option.
5. If status still cannot be determined, apply the policy for indeterminate status.

`unknown` must not be automatically converted to `good`, nor should issuer or serial number be altered to retry until a favorable result is obtained.

## 7. Verifying the Authenticity of an OCSP Response

An OCSP response has a digital signature. The checking party must verify the signature and the responder's authority before trusting the status.

The responder may be the certificate-issuing CA or an authorized responder. If using a delegated responder, the checking party must verify the responder certificate per OCSP rules and relevant policies. The responder certificate must have the appropriate OCSP Signing purpose and be issued by the CA with authority to answer for that status.

Key verification steps:

- **Response status:** confirm the protocol status layer is successful before processing certificate status.
- **Response signature:** verify the signature using the appropriate responder public key.
- **Responder identity:** verify the responder is the CA or an authorized responder, not just any certificate with a usable key.
- **Responder certificate:** check chain, validity period, purpose, and related conditions per OCSP rules.
- **CertID:** ensure the response corresponds to the exact issuer and serial number requested.
- **Freshness:** check response timestamps and cache limits.
- **Scope:** ensure the responder has authority to provide status for that issuer/certificate.
- **Nonce if used:** check that the nonce in the response matches the corresponding request.

A valid OCSP signature does not by itself make the status meaningful if the responder lacks authority. Similarly, the right responder with an overly old response is insufficient to prove current status.

A response must not be accepted solely based on a TLS connection to the responder. Transport channel protection does not replace signature verification of the OCSP data; responses may be cached, forwarded, or received from an intermediary, requiring authenticity checks at the message level.

## 8. Response Freshness: producedAt, thisUpdate, and nextUpdate

An OCSP response has timestamps to help the checking party evaluate whether the status data is still suitable.

| Time Field | Meaning |
|---|---|
| `producedAt` | Time the responder generated the OCSP response |
| `thisUpdate` | Time at which the status information in the response is known to be accurate or updated |
| `nextUpdate` | Expected time when newer status information will be available; this field may be absent |

The checking party needs to apply time limits matching the policy and profile. A correctly signed but overly old response may not reflect a revocation that just occurred. If `nextUpdate` is present, verify the response is still within the accepted window. If `nextUpdate` is absent, policy must define the maximum age a response is permitted to be used.

Clock skew between the checking party and the responder must be considered. Incorrect system time can cause a fresh response to be seen as stale or a stale response to be accepted. Clocks of critical components must be synchronized and monitored.

### Response Caching

Caching helps reduce responder load and latency. However, caching extends the window during which an old status can be used after the CA has revoked a certificate.

Cache policy needs to define:

- Maximum duration a response can be used.
- How `nextUpdate` and internal limits are applied.
- How responses missing `nextUpdate` are handled.
- How refreshing works during emergency revocations.
- Cache scope by CertID, issuer, and responder.
- How responses no longer valid are evicted.

A cache should not be used solely because the responder is failing if the response has exceeded the accepted validity period. If a stale response mechanism exists for certain cases, limits, certificate types, maximum duration, and policy approvers must be clearly defined.

## 9. Nonce and Replay Risk

OCSP can use the nonce extension to bind a response to a specific request. The sender generates a nonce in the request; the responder includes the corresponding value in the response. The checking party compares the nonce to confirm the response was generated for that request, helping reduce the risk of reusing an old response in certain direct-exchange models.

Nonce is not always mandatory. Using a nonce can affect caching capability and responder compatibility. A system must decide based on its threat model, profile, and support across parties.

If using a nonce:

- The value must be sufficiently unpredictable and fresh for each request per policy.
- The checking party must verify that the response nonce matches the sent nonce.
- Reject responses missing or having the wrong nonce when policy requires it.
- Do not reuse nonces in a way that defeats detection of old responses.

If not using a nonce, the checking party must rely more heavily on the response signature, timestamps, cache limits, and freshness policies. One should not think that a nonce replaces all timestamp checks or responder authentication.

## 10. OCSP Stapling and Privacy

In direct OCSP queries, the checking party sends a request to the responder. This can leak to the responder information about the certificate the checking party is verifying, potentially revealing part of the connection history or service relationships.

OCSP stapling allows the server to fetch a signed OCSP response from the responder and attach it during secure connection establishment. The client checks the signature, responder identity, CertID, and freshness of the attached response.

Common benefits:

- Reduces direct queries from clients to the responder.
- Reduces latency and client connection dependencies during the handshake.
- Limits the responder's ability to observe individual clients checking the server's certificate.
- Allows the server to proactively distribute fresh status responses.

Stapling does not mean the client trusts the response unconditionally. The client must still verify the signature, responder, scope, and timestamps. If the response is missing, invalid, or overly old, behavior must follow the authentication policy. A server attaching an invalid OCSP response cannot make the certificate trustworthy.

OCSP stapling also depends on the server updating the response before the old response expires. If the server fails to obtain a fresh response, there must be a clear policy on whether to continue sending a still-valid cached response or reject/limit connections.

## 11. When OCSP Is Unavailable

A responder may be temporarily unreachable due to network errors, maintenance, overload, or operational incidents. In that case, the authenticating party receives no fresh status. This situation differs from `revoked` and `unknown`.

Common policy options include:

**Fail-closed:** if sufficiently trustworthy status is unavailable, reject or pause authentication. This approach reduces the risk of accepting a revoked certificate but can affect availability.

**Bounded fail-open:** allow proceeding under certain approved conditions, such as using a cached response still within its validity period. This approach increases availability but must bound duration, resource types, and risk scope.

**Fallback sources:** use a CRL or a managed backup responder if policy permits. The fallback source must still have its signature, issuer, scope, and freshness verified.

No single policy fits every environment. Privileged systems, high-value transactions, or CA authentication may need stricter handling than low-risk services. Regardless of the choice, connection errors must not be silently turned into `good`.

Distinctions must be maintained:

| Situation | Meaning | Behavior |
|---|---|---|
| Responder returns `revoked` | Information indicates certificate is revoked | Reject per policy |
| Responder returns `unknown` | Status cannot be determined | Do not treat as good; apply unknown policy |
| Responder returns protocol error | Request could not be completed | Handle service error; do not infer certificate status |
| Cannot connect to responder | No fresh response | Use still-valid cache/fallback source or apply approved fail-closed/fail-open |
| Response has bad signature or wrong CertID | Status data cannot be authenticated | Reject response; do not use internal status |

## 12. Scenario Examples

### Scenario A: good response but wrong certificate name

A client receives a server certificate with a valid trust chain and OCSP returns `good`. However, the requested hostname does not appear in the SAN under matching rules.

Result: reject hostname authentication. The `good` status only indicates the responder does not report the certificate as revoked; it does not verify the target name.

### Scenario B: revoked response due to key compromise

A CA records that a subject's private key was compromised and revokes the certificate. OCSP returns `revoked`, along with the revocation time and corresponding reason.

Result: the authenticating party rejects the certificate, updates status per policy, and moves the subject to a key/certificate replacement process. Do not continue using the old certificate simply because it still has validity remaining.

### Scenario C: responder returns unknown

An OCSP request uses a CertID built from the wrong issuer. The responder does not find a matching status and returns `unknown`.

Result: re-check issuer, CertID, and responder scope. Do not convert the result to `good`; if the correct status cannot be determined through an authorized source, apply the unknown policy.

### Scenario D: response with valid signature but overly old

The checking party receives a response with a valid signature, but `nextUpdate` has passed or the response exceeds internal cache limits.

Result: do not use the response as current status. Re-query or use a still-valid fallback status source; if none exists, apply the policy for when status cannot be checked.

### Scenario E: response status is tryLater

The responder returns response status `tryLater`, with no trustworthy certificate status.

Result: may retry within operational limits and policy. Do not record the certificate as `unknown` or `good` solely from a protocol error code.

### Scenario F: invalid OCSP stapling

The server sends a stapled OCSP response, but the signature cannot be verified or CertID does not match the server certificate.

Result: reject the stapled response. The client may only use another status source if policy permits and all checks are still fully performed.

## 13. Testing OCSP

Testing should cover all three certificate statuses, protocol statuses, responder authenticity, and response timestamps.

| Test Case | Setup | Expected Result |
|---|---|---|
| Valid good | Response successful, right CertID, valid signature and time, status good | Pass revocation check step; continue other certificate checks |
| Revoked | Valid response reporting revoked | Reject certificate per policy |
| Unknown | Responder cannot identify CertID | Do not treat as good; apply unknown policy |
| Wrong CertID | Response belongs to different issuer or serial | Reject response |
| Invalid signature | Altered response content or wrong key used | Reject response |
| Unauthorized responder | Response-signing certificate lacks appropriate OCSP authority | Reject response |
| Expired responder cert | Responder certificate no longer valid | Reject response per verification rules |
| Error response status | malformedRequest, internalError, tryLater, or unauthorized | Handle protocol error; do not infer good/revoked/unknown |
| Response too old | thisUpdate/nextUpdate exceeds time policy | Do not use as current status |
| Clock skew | Checking party's time is inaccurate | Detect or monitor skew; do not loosen arbitrarily |
| Valid nonce | Response echoes matching request nonce | Accept nonce if other checks pass |
| Wrong or missing nonce | Policy requires nonce but response does not match | Reject response |
| Missing nextUpdate | Response does not specify next update time | Apply maximum age limit per policy |
| Responder unavailable | Connection error or timeout | Use valid fallback/cache or defined fail-closed/fail-open policy |
| Valid stapling | Server sends fresh response matching certificate | Client verifies and uses result |
| Invalid stapling | Invalid signature, CertID, or time | Do not accept response |
| Status changed | Stale good cache while certificate was just revoked | Refresh within limits; do not use over-aged cache |
| Multiple issuers | Two CAs may issue the same serial number | Distinguish via CertID containing issuer info |

In addition to functional testing, operational checks are needed:

- Logs distinguish response status from certificate status.
- `unknown` or responder errors are not recorded as `good`.
- Caches have age limits and are refreshed properly.
- Responders are monitored for availability, latency, and update times.
- Stapled responses are verified just like regular OCSP responses.
- Query information does not leak sensitive data beyond operational needs.
- During incidents, authentication points apply the same policy and do not invent their own fallbacks.

## 14. Design and Operations Checklist

Before putting OCSP into use, check:

1. Is CertID constructed from the right issuer and serial number?
2. Does the responder have authority to provide status for that CA?
3. Is the response signature verified with a valid responder key?
4. Does the responder certificate have the OCSP Signing purpose and an appropriate chain?
5. Are response status and certificate status handled separately?
6. Is `good` properly understood as a revocation status result, not a comprehensive validity conclusion?
7. Does `revoked` lead to rejection and appropriate handling procedures?
8. Is `unknown` kept as an indeterminate status rather than automatically converted to good?
9. Are thisUpdate, nextUpdate, and producedAt checked per policy?
10. Does the cache have age limits and refresh mechanisms during emergency revocations?
11. Is nonce used and checked properly when required by the profile?
12. Is OCSP stapling fully verified and handled when missing/invalid?
13. Is the policy for when the responder is unavailable approved and tested?
14. Are CRLs or fallback sources properly governed and verified?
15. Do logs contain sufficient diagnostic information without leaking sensitive data?

## Conclusion

OCSP provides revocation status for a certificate identified by CertID. In a successful response, `good` indicates the responder has no record of the certificate being revoked according to the data it manages; `revoked` indicates the certificate has been revoked; `unknown` indicates the responder cannot determine the status. These statuses differ from the protocol-layer response status and do not replace verification of path, identity, validity period, or usage purpose.

The authenticating party must verify responder signature and authority, CertID, freshness, scope, and nonce if used. Overly old responses, invalid signatures, wrong CertIDs, or unauthorized responses cannot be used as status evidence. When the responder is unavailable, the system must apply approved cache, fallback source, or fail-closed/fail-open policies; never silently treat errors as good. Properly understanding the limits of each status helps maintain consistent and secure authentication decisions.
