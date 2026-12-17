# Proof of Key Possession and Signature Binding to the Handshake Session

In TLS certificate authentication, the server sending a valid certificate is still not enough to prove that the connected server is the entity controlling the corresponding private key. A certificate can be copied and made public; any party can send that copy. Therefore, the protocol needs a fresh proof generated for the current connection session to demonstrate that the sender holds the right to use the private key.

TLS 1.3 accomplishes this with the **CertificateVerify** message. The server uses the private key corresponding to the public key in the certificate to sign data bound to the handshake session transcript. The client uses the public key in the certificate to verify the signature. Because the signed data depends on the handshake session itself, a signature cannot be taken from an old session and reused for another session.

Two things must be checked separately:

- **Certificate validation:** determines which public key is bound to which identity and whether the certificate path is trusted.
- **Proof of key possession:** determines whether the connected party can perform an operation requiring the corresponding private key in the current session.

This lesson explains the role of CertificateVerify, how the signature is bound to the TLS transcript, the difference between a certificate signature and a handshake signature, and the conditions to verify when authenticating a server or client. The content focuses on general security mechanisms, independent of programming languages or deployment platforms.

## 1. Why Sending a Certificate Does Not Prove Key Ownership

An X.509 certificate typically contains the declared identity, the subject's public key, validity period, intended usage, and the issuing organization's signature. The certificate does not contain the corresponding private key. Because a certificate is public data, it can be downloaded, copied, or forwarded.

Suppose a client connects to a service that has a certificate for the DNS name `service.example`. An intermediary could copy that certificate and send it back to the client. If the client only checks that the certificate has a valid CA signature without requiring proof of private key possession, it has not determined whether the responding party actually controls the service's key.

To solve this problem, TLS requires the authenticated party to generate cryptographic proof using the corresponding private key. The other party verifies it using the public key taken from the certificate. The proof must be bound to the current session to prevent replay.

### Two Independent Questions

| Question | Proof | Key used |
|---|---|---|
| Does the certificate bind the public key to a trusted identity? | Issuer signature, certificate path, SAN, and policy checks | CA/issuer public key to verify the certificate signature |
| Does the connected party control the subject's private key? | CertificateVerify signature over session handshake data | Subject's private key to sign; public key in the certificate to verify |

If only the first question is checked, an attacker can send a copy of the certificate without having the private key. If only the second question is checked without verifying the identity and path, the client only knows the other side controls some key, without knowing which service that key belongs to.

## 2. Keys and Signatures Have Different Roles

In a TLS session using certificate authentication, there may be multiple keys and multiple signatures. They should not be conflated into a single general concept.

| Component | Role |
|---|---|
| CA private key | Signs certificates or subordinate CA certificates |
| CA public key | Verifies signatures on certificates in the path |
| Server private key | Creates the CertificateVerify signature to prove key control |
| Server public key in SPKI | Verifies CertificateVerify |
| Ephemeral session private key | Participates in key exchange or establishes session secrets per negotiated mechanism |
| TLS traffic keys | Protect application data after the handshake |

The CA signature on the certificate and the CertificateVerify signature are two different signatures:

- The CA signs the certificate contents upon issuance, before the current TLS session begins.
- The server signs handshake data in the current session to prove control of the private key.

The server's private key used for CertificateVerify is not the CA's private key. Nor is this key necessarily the key used to establish session secrets. In TLS 1.3 with ephemeral key exchange, the certificate key primarily serves signature authentication, while session secrets are established via the negotiated key exchange mechanism.

## 3. Where Does CertificateVerify Appear in TLS 1.3?

In a TLS 1.3 session with certificate-based server authentication, the high-level message flow is as follows:

~~~text
Client                                          Server
   |                                               |
   |--------------- ClientHello ------------------>|
   |                                               |
   |<-------------- ServerHello -------------------|
   |<-------------- EncryptedExtensions -----------|
   |<-------------- Certificate -------------------|
   |<-------------- CertificateVerify -------------|
   |<-------------- Finished ----------------------|
   |                                               |
   |  Verify certificate and CertificateVerify     |
   |                                               |
   |---------------- Finished -------------------->|
   |                                               |
   |========== TLS channel established ============|
~~~

In some sessions, the server may send a CertificateRequest to request certificate-based client authentication. In that case, the client may send Certificate, CertificateVerify, and Finished in its response. Whether the client must send a certificate depends on the server's requirement and authentication policy.

The Certificate message carries the certificate chain. The client parses and verifies the path, identity, validity period, usage purpose, and status according to policy. Afterward, CertificateVerify provides proof that the server controls the private key corresponding to the public key in the leaf certificate.

### Client-Side Processing Sequence

1. Receive the certificate chain from the server.
2. Parse the certificates and build a path to an accepted trust anchor.
3. Verify the expected server name against the identity in the SAN.
4. Check validity period, revocation status, Key Usage, Extended Key Usage, and algorithm policy.
5. Extract the subject's public key from SPKI in the leaf certificate.
6. Verify the CertificateVerify signature over the session handshake data.
7. Proceed only when all mandatory checks succeed.

A certificate with a valid path but an invalid CertificateVerify must be rejected. Likewise, a valid CertificateVerify signature cannot salvage a certificate with the wrong name, an expired validity period, or an untrusted issuer.

## 4. What Data Does TLS 1.3 Sign in CertificateVerify?

CertificateVerify does not sign the entire certificate, nor does it sign a standalone server name string. It signs a data structure constructed from the authentication context and the handshake session transcript.

For TLS 1.3, the signature input has the general form:

~~~text
64 bytes of 0x20
|| context_string
|| 0x00
|| Transcript-Hash(handshake_messages)
~~~

Where:

- **64 bytes of 0x20:** fixed padding consisting of 64 space characters in bytes.
- **context_string:** a context string identifying which role the signature is being used for.
- **0x00:** a separator byte following the context string.
- **Transcript-Hash:** the hash of the handshake messages exchanged up to the point of signature generation, using the hash function selected for the session cipher suite.

For the server signature, the context string is `TLS 1.3, server CertificateVerify`. For the client signature, the context string is `TLS 1.3, client CertificateVerify`. Two distinct strings separate the purpose and role of the signature.

The transcript contains handshake messages in protocol order. Thus, the signed data depends on the information negotiated and exchanged in the session, such as ClientHello/ServerHello parameters, key shares, certificates, and handshake messages prior to CertificateVerify. CertificateVerify does not include the current CertificateVerify message itself in the signed transcript.

### Why Is a Context String Needed?

The context string separates signature purposes. A signature created for the server role cannot be interpreted as a signature for the client role merely because the same key pair or algorithm is used. This is a defense layer against context confusion between signature types.

### Why Is a Transcript Hash Needed?

If the signature only covered a fixed value, an attacker could record a valid signature and replay it in another session. The transcript hash causes the signed data to change per session and per sequence of exchanged messages.

For example, two sessions with the same server and the same certificate still have different ClientHello, ServerHello, ephemeral keys, or negotiated parameters. Their transcript hashes will differ. The CertificateVerify signature from the first session therefore cannot verify against the transcript of the second session.

## 5. How Does the Transcript Bind the Signature to the Handshake Session?

The transcript is the sequence of handshake messages recorded in exact protocol order. These messages not only describe identity but also reflect the negotiation of security parameters and key establishment.

When CertificateVerify is generated, the transcript hash binds the signature to the handshake that has taken place. This helps detect alterations such as:

- Modifying negotiated parameters between the client and server.
- Modifying ephemeral key exchange values or related handshake data.
- Replacing or modifying the contents of the certificate sent in the session.
- Moving a signature from another session or role into the current session.

If an intermediary alters a message already included in the transcript, the recomputed hash value will differ. The original signature can no longer verify over the altered transcript.

### Example of Two Independent Sessions

Suppose the same server uses the same certificate in two connections:

| Component | Session A | Session B |
|---|---|---|
| Server identity | service.example | service.example |
| Certificate | Same certificate | Same certificate |
| Nonce / random parameters | Value A | Value B |
| Ephemeral key exchange | Value A | Value B |
| Transcript hash | H(A) | H(B) |
| CertificateVerify | Signed over H(A) | Signed over H(B) |

Even when the certificate is identical, a CertificateVerify signature generated for Session A cannot be substituted for Session B's signature. The signature needs to match the specific transcript that the verifier is checking.

## 6. How Does CertificateVerify Differ from Finished?

TLS 1.3 also has the Finished message. Both CertificateVerify and Finished protect the integrity of the handshake process, but they use different keys and prove different things.

| Property | CertificateVerify | Finished |
|---|---|---|
| Mechanism | Digital signature | MAC based on the Finished key |
| Key used | Private key bound to the certificate | Key derived from the handshake traffic secret |
| Proof | Sender controls the private key corresponding to the certificate | Sender possesses the required session secret and confirms the transcript |
| Bound data | Role context and transcript hash | Transcript hash per Finished rules |
| Role | Authentication using the certificate key | Confirming handshake integrity and session secret possession |

CertificateVerify ties the certificate identity to the transcript via a signature with the subject's private key. Finished confirms that the sender can compute a MAC using the session's Finished key and the transcript at that point.

Finished must not be treated as a certificate signature, nor should CertificateVerify be treated as a replacement for Finished. In TLS 1.3, the two messages complement each other during authentication and handshake confirmation.

## 7. The Server Proves Control of the Private Key

When the server sends CertificateVerify, it uses the private key corresponding to the public key in the leaf certificate. The verifier retrieves the public key from SPKI and checks the signature using the negotiated or permitted signature scheme.

To verify properly, the client needs to confirm:

- The leaf certificate is the certificate being used for the server role.
- The certificate path and server identity have passed the required checks.
- Key Usage and Extended Key Usage allow server authentication per policy.
- The signature scheme is compatible with the key and permitted by policy.
- The signature verifies over the exact CertificateVerify data built from the current transcript.

If the server only possesses a copy of the certificate without the private key, it cannot generate a signature matching the fresh transcript. If an intermediary relays the server's certificate without being able to relay private key usage legitimately, authentication will fail.

### Certificate Key and Ephemeral Exchange Key

In common TLS 1.3 cipher suites using ephemeral key exchange, the certificate private key signs the transcript, while ephemeral key exchange keys participate in generating session secrets. Separating these two roles prevents the certificate key from directly encrypting all application data.

Ephemeral exchange keys typically have a short lifetime and are used to establish session secrets. Certificate keys may persist across many sessions and are used to authenticate identity. Thus, protecting, rotating, and revoking the certificate key remains critical even though session keys are generated separately for each connection.

## 8. Certificate-Based Client Authentication (mTLS)

In standard server authentication, the client verifies the server. Some systems also need to verify the client, such as service-to-service communication, managed devices, or partner connections. TLS can require the client to present a certificate and prove control of the private key.

High-level flow:

1. The server sends CertificateRequest to request client authentication.
2. The client selects a certificate matching the request and policy.
3. The client sends its certificate chain.
4. The client creates CertificateVerify with the corresponding private key, signing data bound to the transcript and client context.
5. The server verifies the path, identity, purpose, and CertificateVerify signature.
6. Both sides complete the handshake confirmation steps.

If the client does not send a certificate or sends an unsuitable one, the server handles it according to policy. Some systems allow connections without a client certificate; other systems mandate mTLS.

### Client Authentication Does Not Automatically Grant Business Permissions

A client certificate can authenticate a service or device. After successful authentication, the server still needs to map that identity to specific access permissions.

For example, a reporting service may authenticate with a valid certificate yet only be permitted to read report data. The certificate does not automatically grant permission to modify data, manage accounts, or invoke administrative APIs.

## 9. TLS 1.2 and TLS 1.3 Have Differences

The TLS 1.3 description of CertificateVerify should not be applied verbatim to every TLS version.

- **TLS 1.3:** CertificateVerify is used in certificate authentication to sign handshake data according to the specified format and context string. Both server authentication and client authentication can use this message when certificates are used.
- **TLS 1.2:** how control of the key is proved depends on the cipher suite and role. In some ephemeral key exchange cipher suites, the server signs parameters in ServerKeyExchange. CertificateVerify typically appears in client certificate authentication to prove control of the private key via a signature over the handshake transcript.

When analyzing a session, the TLS version and cipher suite must be identified before concluding which message proves key possession. It must not be assumed that all sessions share the same message order or signed data format.

## 10. Cases Not Using CertificateVerify Under the Standard Certificate Model

TLS 1.3 also supports other authentication methods, such as pre-shared key (PSK) authentication in certain sessions or session resumption. In those cases, authentication may rely on a binder and Finished bound to the PSK secret rather than proving a certificate's private key via CertificateVerify.

Therefore:

- Not seeing CertificateVerify does not automatically prove that a TLS session is broken.
- It is necessary to identify the negotiated authentication model: certificate, PSK, or another supported mechanism.
- If policy requires certificate authentication, a session authenticated solely by PSK must not be silently accepted unless policy permits it.
- Resumed sessions still need to be evaluated against identity, validity, and status policies of the associated credentials.

## 11. Common Mistakes When Verifying CertificateVerify

| Mistake | Risk | Handling |
|---|---|---|
| Checking only the certificate without checking CertificateVerify | Accepts a party that only holds a copy of the certificate | Require and verify proof of private key possession |
| Using the CA public key to verify CertificateVerify | Confuses the issuing signature with the handshake signature | Use the subject's public key in the leaf certificate |
| Using the subject's public key to verify the CA signature | Confuses the two key roles | Verify the certificate signature with the issuer key; verify CertificateVerify with the subject key |
| Signing arbitrary data instead of the standard transcript | Fails to bind proof to the handshake session | Use the exact signature data construction rules of the TLS version |
| Ignoring the context string or role | Creates risk of confusion between client and server signatures | Check the proper context per the protocol |
| Reusing a signature from a previous session | May allow replay if not bound to the transcript | Verify the signature over the current session's transcript |
| Accepting an inappropriate signature scheme | Weakens authentication or creates interpretation discrepancies | Check the scheme, key, and algorithm policy |
| Treating Finished as CertificateVerify | Fails to prove the certificate key was used | Distinguish certificate key signature from session key MAC |
| Treating CertificateVerify as a replacement for SAN checks | Accepts the right key for the wrong target identity | Verify hostname independently |
| Treating mTLS as authorization | A valid identity may receive overly broad permissions | Map the identity to an access policy |
| Applying TLS 1.3 rules to TLS 1.2 | Misinterprets messages and signed data | Identify the version and cipher suite before checking |

## 12. Illustrative Scenario: An Intermediary Replays a Certificate

A client wants to connect to the service `service.example`. An intermediary has copied the valid certificate of the service and sends that certificate to the client.

If the client only checks the CA signature, hostname, and validity period, the certificate may appear valid. However, the intermediary does not possess the service's private key.

In TLS 1.3:

1. The client and the responding party perform a handshake, creating a distinct transcript for the session.
2. The responding party needs to send CertificateVerify signed with the private key corresponding to the certificate.
3. Because the intermediary only holds the public certificate, it cannot generate a valid signature over the current transcript.
4. The client verifies using the public key in the certificate and detects an invalid signature.
5. The client aborts the handshake and does not send application data over the unauthenticated session.

If the intermediary relays all messages to the real server, the outcome depends on the ability to establish two sessions and end-to-end authentication constraints. A compliant TLS connection still requires each endpoint to verify the peer's identity against the expected name and policy; encrypting only one segment of the transmission path does not guarantee that the entire application is communicating with the right entity.

## 13. TLS Certificate Authentication Verification Checklist

- [ ] Identify the TLS version and negotiated authentication model.
- [ ] Properly parse the certificate chain sent in the Certificate message.
- [ ] Build a path to an accepted trust anchor.
- [ ] Check the server name or client identity in the appropriate context.
- [ ] Check Validity, revocation status, Key Usage, EKU, and algorithm policy.
- [ ] Extract the subject's public key from SPKI in the leaf certificate.
- [ ] Verify CertificateVerify using the subject's public key.
- [ ] Verify that the signature data is built from the correct transcript and role context string.
- [ ] Distinguish CertificateVerify from the CA signature and the Finished message.
- [ ] Verify Finished against the session key and transcript.
- [ ] If using mTLS, verify the client's certificate and CertificateVerify.
- [ ] Map the authenticated identity to least-privilege access permissions.
- [ ] Reject the handshake when any mandatory check fails.

## 14. Principles to Remember

A certificate identifies a public key bound to an identity along a trusted path. CertificateVerify proves that the sender controls the corresponding private key by signing data bound to the handshake session transcript. In TLS 1.3, the context string distinguishes server and client roles, while the transcript hash ties the signature to the exact current session and exchanged messages.

Finished adds proof of transcript integrity and possession of session secrets. Both messages must be processed according to the protocol. Only when certificate validation, handshake signature, identity, validity, status, and policy all succeed does TLS have a basis to authenticate the peer before using the secure channel for application data.
