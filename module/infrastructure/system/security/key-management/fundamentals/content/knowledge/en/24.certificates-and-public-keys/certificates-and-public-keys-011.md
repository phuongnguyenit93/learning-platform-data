# OCSP

When a server presents a TLS certificate, the browser must determine whether that certificate was issued by a trusted CA and is still permitted for use. The CA's signature, validity period, and domain name in the certificate are vital pieces, yet they do not answer another question: **Has the CA revoked this certificate prior to its expiration date?**

OCSP (Online Certificate Status Protocol) is a protocol enabling a verifier to query a CA's service regarding the revocation status of an X.509 certificate. OCSP directly connects certificate issuance, usage, and revocation to key management operations: the CA must maintain accurate status data, protect response-signing keys, and provide responses fresh enough for recipients to trust.

## 1. What Problem Does OCSP Solve?

A certificate may still lie within its `Not Before` and `Not After` window yet no longer be safe to use. For example:

- The private key corresponding to a server certificate is exposed.
- A server or device issued a certificate is no longer under the organization's control.
- The certificate was issued in error, or identifying information in the certificate is no longer accurate.
- The CA detects an incident requiring the certificate to be revoked before expiration.

The CA records the revocation decision and publishes status so parties relying on the certificate can check it. Without a checking mechanism, a party might continue accepting a revoked certificate until its expiration date.

Before OCSP, a common method was downloading a **CRL (Certificate Revocation List)**, i.e., a list of revoked certificates. OCSP allows querying the status of a specific certificate on demand. Thus, a verifier usually does not have to download an entire large revocation list just to check one certificate.

OCSP only provides revocation status information. It **does not replace** other certificate verification steps such as building a trust chain, checking signatures, validity, intended usage, hostname, and recipient policy.

## 2. Participants

| Component | Role |
|---|---|
| Certificate holder | Server, user, or device owning the certificate to be checked. |
| OCSP client | Browser, TLS library, operating system, or application sending an OCSP request. |
| OCSP responder | Service receiving requests and returning certificate status. The responder may be operated by the CA or delegated by the CA. |
| Issuing CA | CA that issued the certificate; responsible for revocation status and authorizing responders. |
| Relying party | Party relying on the certificate to establish a connection or authenticate an identity. In many cases, this is also the OCSP client. |

X.509 certificates often contain the **Authority Information Access (AIA)** extension. Within AIA, there may be a URI with the OCSP access method (`id-ad-ocsp`). The OCSP client reads this URI to know where to send requests. Not every certificate contains an OCSP AIA; applications must handle its absence according to policy.

An OCSP request identifies a certificate by `CertID`. This information consists of a hash algorithm, hash of the issuer's name, hash of the issuer's key, and the certificate's serial number. Pairing issuer with serial number helps the responder locate the exact certificate to query, even when different CAs might issue certificates with identical serial numbers.

## 3. OCSP Verification Flow

A direct verification flow typically proceeds as follows:

```mermaid
sequenceDiagram
    participant C as OCSP client
    participant S as Target server
    participant R as OCSP responder
    participant CA as Issuing CA
    S-->>C: Send X.509 certificate
    C->>C: Read AIA and construct CertID
    C->>R: OCSPRequest for CertID
    R->>CA: Look up CA-managed status data
    CA-->>R: Latest revocation status
    R-->>C: Signed OCSPResponse
    C->>C: Verify signature, responder, CertID, and timestamps
    C->>S: Proceed with or reject authentication per policy
```

Key steps:

1. The server sends its certificate during a TLS handshake or another authentication flow.
2. The client reads AIA to locate the OCSP responder, then constructs a request containing the `CertID` of the certificate to check.
3. The client sends the request using HTTP GET or HTTP POST. For POST, the body is typically ASN.1 DER data with content type `application/ocsp-request`.
4. The responder looks up status and generates an `OCSPResponse`. The response is usually digitally signed; the corresponding HTTP content type is `application/ocsp-response`.
5. The client verifies the response: signature, responder identity and authorization, `CertID`, certificate status, and information validity window.
6. The client applies policy to decide whether to continue or reject authentication.

The response's digital signature protects data integrity and provenance. Transporting OCSP over HTTPS can add transport protection and privacy, yet the client must still verify the response signature under OCSP rules; relying solely on TLS of the connection to the responder is insufficient.

## 4. Distinguishing Response Status from Certificate Status

OCSP has two status layers that are easily confused.

**The first layer is the request processing status (`OCSPResponseStatus`).** It indicates whether the responder could process the message.

| Protocol Status | Meaning |
|---|---|
| `successful` | Responder generated an OCSP response. Client must proceed to read the certificate status inside. |
| `malformedRequest` | Request was malformed. |
| `internalError` | Responder encountered an internal error. |
| `tryLater` | Responder asks the client to try again later. |
| `sigRequired` | Responder requires requests to be signed. |
| `unauthorized` | Responder is not authorized to process that request. |

**The second layer is the certificate status (`CertStatus`)**, which appears inside a successfully processed response.

| Certificate Status | Meaning and Interpretation |
|---|---|
| `good` | Responder has no record that the certificate was revoked at the time status was determined. This does not prove the certificate is valid in every aspect, nor does it by itself prove the certificate was properly issued or that its trust chain is trustworthy. |
| `revoked` | The certificate has been revoked. The response may state the revocation time and reason. The client must reject the certificate per applicable policy. |
| `unknown` | Responder lacks sufficient information to determine that certificate's status. Do not interpret `unknown` as `good`. |

For example, `OCSPResponseStatus=successful` merely means the responder answered the request. If `CertStatus=revoked`, the certificate is still revoked. Conversely, a `tryLater` error is a request-processing failure, not a conclusion that the certificate has been revoked.

Common revocation reasons include `keyCompromise` (private key exposed), `cACompromise` (CA key exposed), `superseded` (replaced by another certificate), `cessationOfOperation` (ceased operation), and `certificateHold` (temporarily suspended). Revocation reasons help governance systems understand the event and follow the corresponding response workflow.

## 5. Response Signatures and Responder Trustworthiness

An OCSP response is not simply a text string saying `good` or `revoked`. A basic response (`BasicOCSPResponse`) contains status data, signature algorithm, digital signature, and optionally the responder's certificate. The status data identifies the responder, queried certificate, status, and relevant timestamps.

Two common response-signing models exist:

- **CA directly signs responses:** the CA's signing key is used to sign OCSP data. This model simplifies trust relationships but increases the number of operations performed with the CA key.
- **Delegated responder signs responses:** the CA issues a dedicated certificate to the OCSP responder. This certificate must permit OCSP signing, typically expressed by the Extended Key Usage `id-kp-OCSPSigning`. The client verifies the responder certificate and response signature per OCSP rules, and checks that the responder is properly authorized by the issuing CA.

With a delegated responder, the OCSP signing key should be separated from the root CA key. Organizations can place this key in an HSM or a KMS service with appropriate signing capabilities, restrict permissions to invoke signing operations, log users or services requesting signatures, and monitor anomalies. Separating keys reduces the number of places and processes requiring the high-impact CA key.

Some responder certificates may contain the `id-pkix-ocsp-nocheck` extension. This extension indicates that clients do not need to check revocation on the responder certificate itself via the specified mechanism, avoiding status-checking loops. This is an implementation choice to weigh in PKI policy; it does not remove the requirement to verify the responder's signature and OCSP signing authorization.

If a responder's signing key is compromised, an attacker can forge responses within the scope where that key is trusted. Therefore, responder keys need clear owners, usage purposes, validity periods, access permissions, rotation schedules, monitoring, and incident response plans just like other critical keys.

## 6. Validity Windows, Caching, and Nonce

Revocation status changes over time. An OCSP response must carry sufficient time information for clients to judge whether data is still fresh.

| Time Field | Meaning |
|---|---|
| `producedAt` | Timestamp when the responder generated the response. |
| `thisUpdate` | Most recent timestamp at which the status was known to be correct. |
| `nextUpdate` | Expected timestamp when new status information will be available. This field may be absent; in that case clients must apply their own freshness policy. |

Clients must check system time, enforce acceptable clock skew limits, and reject responses that are too old or have unreasonable timestamps. If a client accepts overly stale responses, a recently revoked certificate might still be accepted based on a prior `good` status.

OCSP responders and intermediaries may cache responses to reduce load. Caching must respect `thisUpdate`, `nextUpdate`, and freshness policy; usage duration must not be extended beyond client-permitted limits. When a CA revokes a certificate, status data must be updated and caches must expire or refresh quickly enough to meet operational targets.

OCSP can use the **nonce** extension to bind a request to its corresponding response. A nonce helps reduce the risk of an attacker replaying an old response for a new request. However, nonces reduce shared cacheability because each request carries a unique value; support also depends on clients and responders. Therefore, balance response freshness, compatibility, and performance rather than enabling nonces blindly.

## 7. OCSP Stapling

In direct OCSP checking, every client may have to contact the responder. This adds latency, responder load, and can reveal to the CA which certificates clients are checking. **OCSP stapling** mitigates these issues by having the server fetch a signed OCSP response in advance, store it for an appropriate period, and attach that response during the TLS handshake.

```mermaid
sequenceDiagram
    participant S as TLS Server
    participant R as OCSP responder
    participant C as Browser / client
    S->>R: Fetch signed OCSP response
    R-->>S: Response with freshness window
    Note over S: Cache and refresh before expiration
    C->>S: Initiate TLS handshake
    S-->>C: Certificate and stapled OCSP response
    C->>C: Verify response signature and timestamps
    C->>S: Complete or reject handshake
```

The server does not sign the status itself. It only forwards the response already signed by the OCSP responder, so the client must still verify signature and freshness just as when receiving a direct response. The server must automatically refresh the response before expiration, monitor fetch failures, and alert when responses near expiry.

Stapling reduces direct queries from clients to the CA, improves latency, and limits the CA's visibility into individual client certificate checks. It also shifts part of the operational responsibility onto the TLS server: if the server fails to refresh responses, it may send stale status or omit the response altogether.

Some systems support **TLS Feature `status_request`**, often called *Must-Staple*, to require clients to accept a certificate only when the server supplies a valid stapled OCSP response. This mechanism can strengthen protection against absent responses, yet client support must be confirmed and stapling refresh pipelines must be stable. If deployed while the server frequently lacks responses, legitimate connections can be rejected.

## 8. How OCSP Differs from CRL

| Criterion | CRL | Direct OCSP | OCSP Stapling |
|---|---|---|---|
| Data received | List of many revoked certificates | Status of the queried certificate | OCSP response attached by the server |
| Distribution method | Client downloads list from CRL distribution point | Client sends request to responder | TLS server proactively fetches and sends response |
| Network load | Can be large when list grows | Usually small per query; scales with client count | Eliminates repeated queries from individual clients |
| Freshness | Depends on CRL issuance cycle and cache | Depends on responder update time and response freshness | Depends on server refresh cycle and response freshness |
| Privacy | Client downloads list, revealing less about individual checked certificates | Queries can reveal which certificate a client is interested in | Reduces clients contacting the CA directly on every check |
| Operations | Must publish, distribute, and cache lists | Must keep responder highly available | Must maintain responder and automate server-side response refresh |

No single choice fits every system. CRLs can suit environments requiring batch list distribution or when clients lack OCSP support. OCSP fits when per-certificate lookups are needed. Stapling is often useful for high-traffic TLS services capable of managing periodic response refreshes. A PKI can support multiple mechanisms to accommodate diverse client types.

## 9. Error Handling and Operational Risks

Not every OCSP check yields a valid response. Responders may go down, networks may break, responses may expire, or status may be `unknown`. Clients and applications need explicit policies for each scenario.

Two common error-handling stances are:

- **Soft-fail / fail-open:** if OCSP status cannot be retrieved or verified, the client still proceeds with certificate validation. This improves availability but risks accepting a revoked certificate during responder outages.
- **Hard-fail / fail-closed:** without trustworthy status, the client rejects the certificate. This reduces the risk of accepting revoked certificates but can disrupt connectivity during responder or network outages.

The right policy depends on service sensitivity, client capabilities, and availability requirements. Payment systems, infrastructure administration, or internal authentication may need stricter policies than public websites. Whichever policy is chosen, `revoked`, `unknown`, protocol errors, invalid signatures, and expired responses must be distinguished in logs and validation decisions.

Risks to manage include:

1. **Responder unavailability:** monitor error rates, latency, capacity, and recovery time; deploy redundancy as needed.
2. **Stale responses:** alert before `nextUpdate`, auto-refresh, and cap maximum cache age.
3. **Replaying old responses:** verify signatures, `CertID`, and timestamps; consider nonces when deployment models require them.
4. **Responder signing key exposure:** protect keys with appropriate HSM/KMS, least privilege, audit logging, signing rate limits, and responder certificate revocation procedures.
5. **Query information leakage:** consider OCSP stapling, logging policies, and protecting query data at the responder.
6. **Status divergence between CA and responder:** ensure revocation events propagate to the status system promptly, with sync checks and incident response procedures.

A `good` response must not be viewed as the sole proof of connection security. Clients must still validate the full certificate chain and other authentication conditions. Likewise, PKI operators must monitor both CA revocation workflows and the OCSP service so status is published accurately and promptly.

## 10. Practical Inspection with OpenSSL

Suppose you have three pieces of information:

- `leaf.pem`: certificate to inspect.
- `issuer.pem`: CA certificate that issued `leaf.pem`.
- `http://ocsp.example.test`: OCSP responder address obtained from the certificate's AIA (example address; replace with actual URI).

You can send an OCSP request and print the response using:

```bash
openssl ocsp \
  -issuer issuer.pem \
  -cert leaf.pem \
  -url http://ocsp.example.test \
  -CAfile issuer-chain.pem \
  -resp_text
```

Here, `-issuer` supplies the issuer certificate to construct `CertID`, `-cert` specifies the certificate to check, `-url` specifies the responder, `-CAfile` supplies trusted CAs to verify the response, and `-resp_text` prints the response content. Depending on PKI configuration, supply the right CA chain and delegated responder certificate for verification to succeed.

To check whether a TLS server sends OCSP stapling, you can run:

```bash
openssl s_client \
  -connect example.com:443 \
  -servername example.com \
  -status
```

Replace `example.com` with the hostname to check. The `-status` option requests the server to send a stapled OCSP response if available. Read the `OCSP response` section in the output to see whether the server sent a response and whether its timestamps and status match expectations. Seeing a command print a response does not replace the full validation pipeline of a real application.

## 11. Checklist for Deploying OCSP in Systems

- Retrieve responder URI from the certificate's AIA and handle certificates lacking an OCSP URI.
- Verify response signature, responder identity, OCSP signing authorization, and relationship to the issuing CA.
- Match `CertID` in the response against the certificate under check.
- Distinguish `good`, `revoked`, and `unknown` from `OCSPResponseStatus` errors.
- Check `thisUpdate`, `nextUpdate`, `producedAt`, and clock skew against freshness policy.
- Set cache limits, timeouts, retries, and fallbacks appropriate to service criticality.
- Explicitly define behavior when the responder is unreachable or responses are invalid.
- Protect responder signing keys, restrict usage permissions, maintain audit logs, and rehearse key rotation or revocation workflows.
- For OCSP stapling, automate response refreshes, monitor expiration times, and test target client behavior.
- Track latency, `unknown` response rate, signature verification errors, expired responses, and revocation status publication lag.

## 12. Relating OCSP to the Key Management Lifecycle

OCSP is part of the certificate and PKI lifecycle. When a server's private key is exposed, the organization must revoke the certificate tied to that key, update status at the CA, and ensure the responder publishes the updated status. When a responder's signing key is exposed, the organization must handle the responder certificate, replace the signing key, and audit responses issued during the at-risk window.

Therefore, OCSP design must tie into key management operations: separating CA keys and responder keys, storing signing keys in protected environments, granting least-privilege access, auditing signing operations, rotating on schedule, and having incident response procedures for key compromise. An OCSP service is only valuable when revocation status is accurate, responses are signed with trustworthy keys, and clients can verify responses in a timely manner.
