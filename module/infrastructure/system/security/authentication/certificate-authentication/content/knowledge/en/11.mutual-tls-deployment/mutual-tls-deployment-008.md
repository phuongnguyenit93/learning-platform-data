# Rejecting Clients with Missing, Wrong-Purpose, or Incompatible Certificates

In mutual TLS (mTLS), the server requires the client to present a digital certificate and prove control of the corresponding private key. The server should accept the connection only when the certificate complies with trust policy, fits the client authentication purpose, and is compatible with the negotiated cryptographic mechanisms. If the client sends no certificate, sends a wrong-purpose certificate, or uses an incompatible certificate, the system must reject it according to defined policy.

Rejection must occur at the right layer. A missing certificate on a mandatory-mTLS endpoint is an authentication failure during the TLS handshake. A valid certificate whose identity lacks permission to invoke a function is an authorization decision at the application layer. Both cases may lead to denied access, yet their causes, handling, and audit evidence differ.

This content presents certificate verification and mTLS deployment principles at a general security level, independent of programming language or deployment platform.

## 1. What Does mTLS Require from the Client?

In standard TLS with server authentication, the client verifies the server certificate. With mTLS, the server also requires the client to supply a certificate to verify the caller's identity.

Conceptually, client authentication proceeds through these steps:

1. Server sends a certificate request (`CertificateRequest`) during the handshake.
2. Client selects a certificate matching the request, policy, and supported algorithms.
3. Client sends the required certificate chain. If no suitable certificate exists, the protocol permits sending an empty `Certificate` message in certain versions and contexts.
4. Client proves control of the corresponding private key, usually via a `CertificateVerify` message.
5. Server verifies the trust chain, validity period, revocation status, identity, intended usage, and key proof.
6. If all mandatory conditions pass, the server binds the certificate to an identity (`principal`) for downstream steps to enforce policy.

The sent certificate contains only the public key and identifying information. It does not prove the sender controls the private key. Signature proof during the handshake is what confirms the ability to use the corresponding private key.

## 2. Mandatory mTLS and Optional mTLS Must Be Distinguished

Before handling cases where a client sends no certificate, the system must define the policy for the endpoint or service.

### Mandatory mTLS

If an endpoint is reserved solely for certificate-authenticated clients, the server must reject the connection when the client fails to provide a suitable certificate. Never silently fall back to an anonymous identity or skip verification just to keep the connection alive.

In TLS 1.3, if a server requires client authentication and receives an empty `Certificate`, the server can terminate the handshake with a `certificate_required` alert. Specific error representation can vary by TLS version and failure detection point.

### Optional mTLS

Some services allow both certificate-bearing clients and uncertificated clients. In this case, the server can complete the handshake when the client sends no certificate, yet that connection must be treated as unauthenticated by certificate. The application may grant permissions only for public or low-sensitivity functions per policy.

Never describe an endpoint as mandatory mTLS while actually accepting uncertificated connections due to an optional authentication setting. If a service supports both authenticated and anonymous modes, clearly separate endpoints, listeners, or access policies to avoid confusion.

### Certificate Sent but Invalid

If a client sends a certificate that has a bad chain, wrong purpose, expiration, revocation, or incompatibility, the system should not automatically treat the client as an anonymous connection. Ignoring invalid certificates can hide misconfigurations or create an authentication bypass. The safe default is rejection; exceptions must be explicitly designed and applied only to endpoints genuinely permitting anonymous mode.

## 3. Rejecting When the Client Sends No Certificate

A client may fail to send a certificate for several reasons:

- No certificate has been issued for that identity or device.
- A certificate exists, but does not match the CA, purpose, or algorithm requested by the server.
- The certificate is not installed or not provided to the component making the connection.
- The client lacks permission to access the private key or cannot unlock it to produce proof.
- Client-side configuration does not enable selecting the right certificate.
- The server did not request a certificate at the right endpoint or handshake stage.

The server must distinguish "no certificate" from "certificate present but unverified." Under mandatory mTLS, neither is granted access. However, logs and diagnostics should record the exact reason so operations can remediate: issue a certificate, install chains, fix certificate-selection config, or resolve key access rights.

In TLS 1.3, when a client has no certificate matching `CertificateRequest`, it can send an empty `Certificate`. If a certificate is mandatory, the server ends the handshake with `certificate_required`. In other versions or configs, the client may send an empty message and the server decides to terminate with an appropriate alert. Do not depend on a single error code across all versions.

## 4. Rejecting When a Certificate Has the Wrong EKU or Key Usage

A certificate can be signed by a trusted CA and still within validity yet remain unsuitable for client authentication. Two extensions requiring verification are Extended Key Usage (EKU) and Key Usage (KU).

### Extended Key Usage

EKU specifies the permitted purposes or roles of a certificate. The OID commonly used for TLS client authentication is:

`clientAuth` — `1.3.6.1.5.5.7.3.2`

If EKU is present and lists only other purposes, such as `serverAuth` (`1.3.6.1.5.5.7.3.1`), the certificate does not fit the client role under policies requiring `clientAuth` and must be rejected.

If EKU is absent, you cannot automatically conclude the certificate is always invalid or always permitted. The verifier must apply its certificate profile and policy. An internal mTLS profile may mandate that the `clientAuth` EKU be present; in that case, a certificate missing EKU is rejected per profile.

### Key Usage

KU restricts the types of cryptographic operations a key is allowed to perform. In signature-based TLS client authentication, the client typically must use its private key to sign authentication data in `CertificateVerify`. If KU is present without `digitalSignature`, the certificate does not permit the required signing operation and must be rejected.

Do not infer KU requirements solely from the key type. Determine the actual authentication mechanism and cryptographic operation of the TLS session. If a profile requires a specific KU and the certificate omits KU, handle per profile policy; if KU is present without the mandatory bit, the certificate is unfit for that operation.

### Both KU and EKU Must Fit

When both extensions are present, both must permit the requested purpose. A valid EKU cannot compensate for an invalid KU; a valid KU cannot compensate for an invalid EKU.

| Situation | Assessment | Action |
| --- | --- | --- |
| EKU has `clientAuth`, KU has `digitalSignature`, other checks pass | Matches purpose and signing operation | Continue verification |
| EKU only has `serverAuth` | Wrong client role | Reject certificate |
| KU present without `digitalSignature` in a mechanism requiring signature-based `CertificateVerify` | Key is not permitted to perform the required operation | Reject certificate for that mechanism |
| EKU absent while profile mandates `clientAuth` | Missing mandatory extension | Reject per policy |
| EKU valid, KU unsuitable | Meets purpose condition, fails operation condition | Reject |

## 5. Rejecting When a Certificate Is Incompatible

"Incompatible" can refer to several issues. The server must check certificate structure, trust path, and session cryptographic capabilities.

### Trust Chain Incompatibility

- Issuing CA is not in the configured trust store.
- Client fails to send sufficient intermediate certificates and the server has no suitable supplementary source.
- Signature of an intermediate certificate is invalid.
- CA certificate fails Basic Constraints or lacks `keyCertSign` when KU is enforced.
- Path violates path length limits, Name Constraints, or certificate policies.

These cases typically produce errors like `unknown_ca`, `bad_certificate`, or another certificate-verification alert, depending on version and detection point.

### Validity or Status Incompatibility

- Certificate is before `Not Before` or past `Not After`.
- Certificate has been revoked per CRL, OCSP, or internal status policy.
- CRL or OCSP response is invalid, out of scope, or too stale under policy.
- System clock skew renders time evaluation unreliable.

An expired or revoked certificate cannot be accepted merely because the client proved control of the private key.

### Identity Incompatibility

The certificate must represent the exact expected client or service. Organizations may use SAN, URI identifier, DNS name, device ID, or other attributes per profile. If the certificate belongs to another subject or maps to an unauthorized principal, the connection must be rejected per policy.

Do not rely solely on a display name or a generic Subject field to identify subjects. Use verified attributes and unambiguous mapping rules, preventing two certificates for different subjects from mapping inadvertently to the same identity.

### Algorithm and Certificate Type Incompatibility

The server and client must be able to use a compatible signature mechanism. A certificate may be unsuitable if:

- Public key type or curve is not accepted by the TLS version or policy.
- Certificate signature algorithm or algorithm used in `CertificateVerify` is unsupported.
- Key parameters or length fail minimum security requirements.
- The server requires a set of signature algorithms that the key in the certificate cannot use.
- Certificate structure or format is unsupported by the implementation.

In some cases, the client selects no certificate because it finds none matching the CA list or algorithms requested by the server. The result can be an empty `Certificate` rather than an invalid certificate being sent.

## 6. Proof of Private Key Control Is a Separate Requirement

Even when a certificate has a valid trust chain, right EKU/KU, and session compatibility, the server must verify the client controls the corresponding private key. In TLS, this proof is typically sent in `CertificateVerify` and verified using the public key in the certificate.

Cases that must be rejected include:

- Invalid `CertificateVerify` signature.
- Client unable to generate a signature with the corresponding private key.
- Signature algorithm in the proof does not match the negotiated set of algorithms.
- Proof is not bound to the exact handshake transcript.

Never accept a certificate merely because it was sent in the `Certificate` message. Skipping the private-key proof step allows a party to copy another subject's public certificate and attempt to impersonate that subject.

## 7. Distinguishing Authentication Errors from Authorization Errors

Certificate verification answers whether the client is authenticated according to identity and trust policy. Afterwards, the application or access control system decides which actions the principal is allowed to perform.

| Situation | Decision Layer | Appropriate Action |
| --- | --- | --- |
| No certificate sent to mandatory mTLS endpoint | TLS authentication | Reject handshake |
| Certificate lacks trust chain, is expired, or has wrong EKU/KU | TLS authentication | Reject certificate and connection per policy |
| Valid certificate, invalid `CertificateVerify` | TLS key-control proof | Reject handshake |
| Valid certificate, authenticated identity, principal lacks function permission | Application authorization | Deny operation, typically via application-layer denial response |
| Endpoint allows anonymous and client sends no certificate | Optional authentication policy | Grant only public or designated permissions for anonymous identity |

For example, a service may successfully authenticate `inventory-reporting-service` via a valid client certificate. However, that principal may only read inventory, not delete items. A delete request must be denied at the authorization layer, even though the mTLS handshake succeeded.

Do not use authorization errors to mask authentication errors. If an endpoint requires mTLS, a client missing a certificate or holding an invalid certificate must be rejected right at authentication.

## 8. Common TLS Alerts

TLS defines several certificate-related alerts. Alert names and generation depend on protocol version, context, and failure detection point. Common alerts include:

| Alert | General Meaning | Possible Scenarios |
| --- | --- | --- |
| `certificate_required` | Mandatory certificate not provided | TLS 1.3 server requests client cert but receives empty `Certificate` |
| `bad_certificate` | Certificate invalid or unacceptable | Issue with certificate structure, signature, or content |
| `unsupported_certificate` | Certificate type unsupported | Certificate type or structure unsupported by recipient |
| `certificate_expired` | Certificate expired or outside validity window | Verification timestamp falls outside certificate validity |
| `certificate_revoked` | Certificate has been revoked | Revocation status confirms certificate is revoked |
| `unknown_ca` | No suitable trusted CA found | Path does not terminate at an accepted trust anchor |
| `certificate_unknown` | Other unspecified certificate-related issue | Policy or certificate attribute unacceptable |
| `access_denied` | Policy forbids continuing | Verifier rejects for policy reasons |
| `handshake_failure` | Handshake cannot complete because security conditions are unmet | No compatible configuration or mechanism |

Not every error must map to a dedicated alert. Some checks occur at the application layer post-handshake, and a denial response may be an application response instead of a TLS alert. Logs should save the detailed internal cause, while information sent to peers should avoid overly disclosing sensitive config or policy.

## 9. Safe Rejection Policy

An explicit mTLS policy should define:

- Which endpoints or service groups mandate client certificates.
- Which CAs or trust anchors are accepted.
- Whether `clientAuth` EKU is required to be present.
- Which KU is needed for the authentication mechanism used.
- Which algorithms, key types, curves, and key sizes are accepted.
- Which identity attribute is used to map certificates to principals.
- How validity and revocation status are checked.
- Behavior when a certificate is missing, invalid, or status sources are unavailable.
- How authenticated principals lacking permissions are distinguished from unauthenticated clients.

For mandatory mTLS endpoints, the default must be rejection if any mandatory check fails to complete. Never silently downgrade to anonymous auth, skip CA validation, bypass EKU/KU, or accept all certificates to fix connection errors.

If optional mode is needed, explicitly separate the policy and restrict permissions of anonymous identities. Do not infer optional mode from a client sending an invalid certificate.

## 10. Operations When Client Certificates Are Rejected

Accurate rejection is necessary, yet the system must also provide sufficient information for operations to remediate. Internal causes should be categorized:

- `NO_CLIENT_CERTIFICATE`: no certificate received on a mandatory endpoint.
- `UNTRUSTED_CHAIN`: chain does not terminate at an accepted trust anchor.
- `INVALID_PURPOSE`: EKU inappropriate or missing mandatory purpose.
- `INVALID_KEY_USAGE`: KU does not permit required cryptographic operation.
- `CERTIFICATE_EXPIRED` or `CERTIFICATE_REVOKED`: certificate is no longer acceptable.
- `IDENTITY_MISMATCH`: certificate identity does not match expected subject.
- `UNSUPPORTED_ALGORITHM`: algorithm or key type incompatible.
- `PROOF_OF_POSSESSION_FAILED`: invalid proof of private key control.
- `AUTHORIZATION_DENIED`: identity authenticated, but lacks permission for the action.

These codes are examples of internal log classifications, not mandatory protocol error codes. Logs should record timestamp, endpoint, issuer, appropriate serial or fingerprint, failed check type, and correlation ID. Never log private keys, session secrets, unlock passwords, or full sensitive handshake data.

When a certificate is rejected, remediation workflows can include issuing a certificate with the right purpose, installing missing intermediate chains, replacing incompatible keys or algorithms, updating trust stores, checking revocation status, or fixing identity mapping. Never fix by disabling certificate verification.

## 11. Common Configuration Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Endpoint requires mandatory mTLS yet config allows no certificate | Anonymous clients can establish connections | Enable certificate-required policy at the exact TLS terminator and test empty `Certificate` case |
| Accepting certificates with wrong EKU | Certificates meant for other roles are used for client auth | Check `clientAuth` per profile and policy |
| Ignoring KU when mechanism requires signatures | Keys forbidden from the operation are still accepted | Check `digitalSignature` when signature-based `CertificateVerify` is needed |
| Checking certificate without verifying `CertificateVerify` | A party not controlling the private key may be accepted | Mandate proof of key possession verification in TLS |
| Accepting all CAs to fix `unknown_ca` error | Expands trust domain beyond intention | Configure exact trust anchors and issuance chains |
| Using weak or incompatible algorithms | Lowers security level or fails to complete handshake | Standardize allowed algorithms and key parameters |
| Treating authorization error as certificate error | Reissuing certificate does not solve missing permissions | Check principal and resource policy at application layer |
| Converting mTLS connection to anonymous on bad certificate | Creates an authentication bypass | Reject bad certificates; allow anonymous only on endpoints with separate policy |
| Trusting client-supplied cert info at application layer | Client can spoof identity if proxy does not verify | Trust only identity verified by the TLS terminator and passed over protected internal channel |

## 12. Test Cases to Include

| Case | Expected Result |
| --- | --- |
| Client sends no certificate to mandatory mTLS endpoint | Handshake rejected |
| Client sends no certificate to optional mTLS endpoint | Treated only as unauthenticated identity with limited permissions |
| Client sends certificate issued by untrusted CA | Authentication rejected |
| Client sends expired or not-yet-valid certificate | Rejected |
| Client certificate has been revoked | Rejected per status policy |
| EKU has only `serverAuth` in profile requiring `clientAuth` | Rejected for wrong purpose |
| EKU absent while profile mandates EKU | Rejected per policy |
| KU present without `digitalSignature` in mechanism requiring signatures | Rejected due to unauthorized key operation |
| Certificate has right KU/EKU, but subject name/identifier mismatches | Rejected for wrong identity |
| Unsupported signature algorithm or key type | Rejected or no matching certificate selected; no out-of-policy downgrade |
| Invalid `CertificateVerify` or fails to prove private key | Handshake rejected |
| Chain missing required intermediate CA | Do not accept path if valid chain cannot be built |
| Valid certificate, but principal lacks API call permission | Handshake may succeed; operation denied at authorization layer |
| TLS-terminating proxy forwards identity to backend service | Service trusts only information verified by proxy and passed over protected channel |
| Client sends invalid certificate on optional endpoint | Do not automatically treat as anonymous if policy requires rejecting invalid certificates |

Testing must include both handshake outcomes and post-handshake access permissions. For each case, record the rejection layer, internal cause, and connection state. Do not merely confirm the client gets a generic error; prove that mandatory endpoints never grant sessions to clients with missing or invalid certificates.

## 13. Pre-Deployment Checklist

- [ ] Classified mandatory-mTLS endpoints vs. endpoints allowing anonymous or optional authentication.
- [ ] Server sends certificate requests at the exact TLS termination point.
- [ ] Clients missing certificates are rejected on mandatory endpoints.
- [ ] Client certificates are verified to configured trust anchors.
- [ ] Validity period, revocation status, identity, and CA constraints are checked.
- [ ] EKU satisfies `clientAuth` purpose per applicable profile.
- [ ] KU permits actual cryptographic operations, including `digitalSignature` when auth signatures are needed.
- [ ] Algorithms, key types, and parameters meet compatibility policies.
- [ ] `CertificateVerify` is verified to prove private key control.
- [ ] Certificate identity is mapped to a principal per unambiguous rules.
- [ ] Application authorization is checked separately after authentication.
- [ ] Failures are logged with sufficient detail without exposing secrets or sensitive configs.
- [ ] No unintended downgrade path exists from mandatory mTLS to anonymous connections.
- [ ] Missing-certificate, wrong-purpose, incompatibility, and permission-failure cases have all been tested.

## Takeaways

- Mandatory mTLS must reject clients failing to send a suitable certificate; never silently downgrade to anonymous.
- Presenting a certificate does not prove control of the private key; TLS must verify `CertificateVerify`.
- EKU must fit the client authentication role (`clientAuth`) per profile; KU must permit actual cryptographic operations.
- Trust chain, validity, revocation, identity, and algorithm compatibility are separate conditions that must all be verified.
- A valid certificate whose principal lacks permissions is an application authorization failure, distinct from a TLS authentication error.
- Specific TLS alerts depend on version and detection point; internal logs must record the exact cause.
- Rejecting strictly per policy while providing clear diagnostics keeps the system both secure and operable.
