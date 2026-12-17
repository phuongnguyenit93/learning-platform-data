# CertificateVerify and Proof of Private Key Usage on the Handshake Transcript

In TLS, sending a digital certificate does not prove that the sender controls the corresponding private key. A certificate contains a public key and a CA signature, so anyone can copy the certificate and send it in a connection. To prove the right to use the private key, TLS uses the **CertificateVerify** message in certificate-based authentication flows.

CertificateVerify carries a signature generated with the private key corresponding to the public key in the certificate. Critically, the signature is bound to the **handshake transcript**: a cryptographic record of the handshake messages exchanged in the current session. As a result, the signature proves not only that the sender can use the private key, but also ties that proof to the exact role and exact TLS session being established.

This lesson focuses on the purpose, signed data, verification method, and limitations of CertificateVerify, primarily under TLS 1.3, while distinguishing the mechanism in TLS 1.2. The content is presented at a general protocol and security level, independent of programming languages or deployment platforms.

## 1. Why Is a Certificate Insufficient for Authentication?

A digital certificate typically contains the subject's identity or attributes, public key, issuing CA info, validity period, and extensions such as Subject Alternative Name, Key Usage, or Extended Key Usage. A CA signs the certificate to confirm the binding between the public key and identifying information per issuance policy.

A certificate is public data. An intermediary can copy a legitimate server's certificate and send that copy to another connecting party. If the recipient checks only the CA signature and accepts it, they have only verified that the certificate has a trusted issuance chain. They have not proved that the connected party can use the corresponding private key.

TLS needs a fresh proof generated in the current session. The party proving identity uses its private key to sign handshake data; the other party uses the public key in the certificate to verify the signature. Without the corresponding private key, copying a certificate is insufficient to complete this proof step.

### Three Concepts to Separate

| Concept | Question answered | Related mechanism |
|---|---|---|
| Certificate validation | Was the certificate issued via an accepted CA chain and does it satisfy policy? | Certificate path construction and validation |
| Proof of key control | Can the connected party use the private key corresponding to the public key in the certificate? | CertificateVerify |
| Target identity verification | Does the certificate represent the expected hostname or client identity? | Matching SAN or identifying attributes against the target |

These steps complement each other. A CertificateVerify signature can be mathematically valid while the certificate is still untrusted, has the wrong name, or is not permitted for the current authentication purpose.

## 2. What Is the Handshake Transcript?

The handshake transcript is the sequence of handshake messages fed into a hash function by the protocol so both sides can bind negotiation and authentication steps to the same session. The transcript is not merely application content or a summary crafted by the sender. It is formed from handshake messages in the exact order and encoding specified by TLS.

In TLS 1.3, the transcript hash is computed over the handshake messages that have occurred up to the point of verification, using the hash function selected for the session cipher suite. Key messages may include:

- ClientHello, containing proposed versions, cipher suites, key exchange groups, random values, and extensions.
- ServerHello, specifying the server's selections and key exchange data.
- EncryptedExtensions and related handshake messages.
- CertificateRequest if the server requests certificate-based client authentication.
- Certificate, containing the presented certificate chain.
- Other prior handshake messages according to the exact flow and role of the session.

The transcript ties the signature to the specific negotiation context. If an adversary alters a negotiated message, certificate, extension, or handshake data included in the transcript, the hash value changes; a signature created over the original transcript will fail to verify against the modified transcript.

### The Transcript Is Not an Arbitrary Record

Both sides must use the exact same rules defining which messages belong in the transcript, their order, and their encoding. One must not concatenate displayed fields manually, omit messages, or substitute semantically equivalent data. Hashing operates on protocol-specified byte representations.

TLS 1.3 also has special handling rules when `HelloRetryRequest` occurs. The transcript after this step is formed using the `message_hash` mechanism defined by the standard; it cannot be assumed that simply concatenating all received messages in a naive manner is equivalent. Implementations must strictly follow how the protocol constructs the transcript.

## 3. What Task Does CertificateVerify Perform?

CertificateVerify is a handshake message containing a signature produced with the private key corresponding to the public key in the subject certificate. The signature is computed over data bound to the current transcript and a context identifying the signer's role.

This message provides cryptographic proof that the sender can use the private key. Because the signed data depends on the transcript, the signature is also bound to the specific handshake session. A signature from another session generally cannot be moved into the current session because the transcripts differ.

### Server Authentication Flow in TLS 1.3

When the server authenticates with a certificate, the high-level flow includes:

```text
Client                                          Server
------                                          ------
ClientHello  ------------------------------------>
                         <------------------------ ServerHello
                         <------------------------ EncryptedExtensions
                         <------------------------ Certificate
                         <------------------------ CertificateVerify
                         <------------------------ Finished

Verify certificate chain and identity
Verify CertificateVerify signature
Verify Finished
Complete handshake and start data exchange
```

The server sends the certificate, then uses the corresponding private key to generate CertificateVerify. The client checks the certificate against its trust store and policy, matches the server identity to the target name, and verifies the CertificateVerify signature using the public key in the certificate. The client also checks Finished before treating the handshake as complete.

### Client Certificate Authentication Flow

TLS 1.3 can allow the server to request certificate-based client authentication. In that case, the handshake flow includes CertificateRequest. The client responds with Certificate and, if a matching certificate exists, CertificateVerify generated with the client's private key.

The server checks the client certificate chain per policy, maps the client identity to an internal account or workload, verifies CertificateVerify, and checks Finished. If the client lacks a matching certificate and sends an empty certificate list, the server handles it according to the application's client authentication policy; an empty list must not be treated as proof of certificate authentication.

## 4. Data Signed in TLS 1.3

In TLS 1.3, CertificateVerify does not sign an arbitrary message chosen by the application. The signer constructs the signature input from three components in a prescribed order:

1. 64 bytes of value `0x20` (ASCII space character).
2. A context string identifying the role, either `TLS 1.3, server CertificateVerify` or `TLS 1.3, client CertificateVerify`.
3. A single `0x00` byte, followed by the transcript hash of the current handshake context.

This can be described conceptually as follows:

```text
SignatureInput =
    64 bytes 0x20
    || ContextString
    || 0x00
    || Transcript-Hash(Handshake Context)

Signature = Sign(PrivateKey, SignatureInput)
```

`ContextString` separates server signatures from client signatures. The transcript hash binds the signature to messages exchanged in the session. The separator and fixed padding are components of the standard-defined input format; they must not be omitted or altered.

### Why Is a Context String Necessary?

The context string separates signature purposes. A signature created for the server role should not be accepted as a client signature merely because both sides use the same key type or algorithm. Distinguishing roles reduces the risk of cross-context signature transfer between different authentication contexts.

The fixed context portion also distinguishes CertificateVerify signatures from signatures of other protocols or purposes. A valid signature in one domain does not automatically become valid proof in another domain.

### Why Sign the Transcript Hash Instead of Signing Only the Certificate?

If the sender only signed a fixed value or re-sent the certificate's signature, the proof could be copied and reused in another session. Signing the transcript hash makes the input vary by session and handshake choices. Thus, the signature is bound to the exact protocol version, negotiated parameters, certificate message, and participating role.

## 5. CertificateVerify Generation and Verification Workflow

### On the Identity-Proving Side

1. Receive and check handshake state per the exact TLS role.
2. Identify the certificate and corresponding private key permitted for use.
3. Determine the hash function and signature scheme compatible with negotiation and key type.
4. Build the transcript hash per current session TLS rules.
5. Construct the signature input consisting of padding, context string, separator byte, and transcript hash.
6. Use the private key to generate the signature.
7. Send the CertificateVerify message at the proper position in the handshake flow.

The private key may reside in a keystore or hardware security device. The TLS component only needs to request a signing operation via a permitted mechanism; it does not need to read the raw private key. However, permission to invoke signing operations and the input data must still be controlled.

### On the Verifying Side

1. Verify that Certificate was received and validate the certificate per policy.
2. Identify the public key in the subject certificate appropriate for the purpose.
3. Identify the role of the party sending CertificateVerify.
4. Reconstruct the transcript hash from received handshake messages per TLS rules.
5. Rebuild the signature input with the exact context string and separator byte.
6. Verify the signature using the public key in the certificate.
7. Reject if the signature is wrong, the signature scheme is disallowed, or the message appears out of position.
8. Continue checking Finished and handshake completion conditions.

The two sides do not share the private key. The verifier only needs the public key reliably bound to the identity via the certificate and policy.

## 6. Signature Schemes and Key Compatibility

TLS 1.3 negotiates signature schemes supported by both sides. CertificateVerify must use a permitted scheme compatible with the public key in the certificate. A certificate having a valid CA signature does not mean every signing algorithm is permitted for CertificateVerify.

Points to check:

- Is the chosen signature scheme in the negotiated set and accepted by policy?
- Is the public key type in the certificate compatible with the scheme?
- Do key parameters and size meet the required security level?
- Is the algorithm prohibited or deprecated in trust level?
- Is the signer actually using the private key corresponding to the public key in the certificate?

For instance, a certificate containing an ECDSA key cannot be used as if it were an RSA key merely because both sides support some RSA signature algorithm. Similarly, a key might be structurally valid yet fail policy on size or parameters.

### Certificate Signature and CertificateVerify Signature Are Distinct

The CA signature on the certificate protects the certificate contents and confirms the issuing CA per policy. The CertificateVerify signature is created by the subject to prove the right to use the private key in the handshake session. The two signatures may use different algorithms and are verified with different keys:

| Signature | Who creates it? | Data signed | Key used to verify |
|---|---|---|---|
| Certificate signature | Issuing CA | Certificate contents | Issuing CA's public key |
| CertificateVerify | Server or client proving identity | Input containing transcript hash and context string | Subject's public key in the certificate |

Verifying the CA signature must not be confused with verifying CertificateVerify. Success in the first step does not replace the second step.

## 7. CertificateVerify and Finished: Two Different Proofs

In TLS 1.3, CertificateVerify and Finished appear close together in the handshake flow yet serve different purposes.

**CertificateVerify** is a digital signature created with the private key corresponding to the certificate. It proves the sender can use the private key and binds that proof to the handshake transcript.

**Finished** is a handshake authentication message created with an authentication key derived from the handshake secret. It uses a MAC key (`finished key`) to produce an authenticator over the transcript. Finished confirms handshake integrity and that the sender holds the required session secrets per the key schedule.

| Property | CertificateVerify | Finished |
|---|---|---|
| Proof type | Digital signature | Session-key-based message authentication code |
| Creation key | Subject's private key in the certificate | Finished key derived from handshake secret |
| Verification key | Public key in the certificate | Corresponding session finished key |
| What is proved | Right to use private key and binding to transcript | Ability to authenticate transcript with handshake secret and handshake integrity |
| Depends on certificate? | Yes, in certificate-based authentication | Not directly; uses session-derived keys |

If CertificateVerify is valid yet Finished is wrong, the handshake still cannot be considered complete. If Finished is valid under another authentication method, that alone does not prove certificate identity. TLS must verify all messages required by the authentication flow.

## 8. How Does CertificateVerify Prevent Cross-Session Signature Transfer?

The transcript hash changes with handshake messages. Two TLS sessions normally have different ClientHello, ServerHello, random values, key exchange parameters, extensions, or certificates. Because CertificateVerify signs the transcript hash, a signature created for one session cannot be moved to another session with a different transcript and still verify successfully.

The context string also separates server and client roles. This prevents using one role's signature as proof for the other role within the same protocol structure.

### Example of a Replay Attempt

Suppose an adversary records a valid CertificateVerify from Session A. Later, they attempt to resend that message in Session B. Session B has a different transcript hash due to fresh handshake data. The recipient rebuilds the signature input from transcript B, so the old signature mismatches and is rejected.

```text
Session A: Transcript-Hash A -> Signature A

Session B: Transcript-Hash B -> requires Signature B

Send Signature A into Session B
          |
          v
Verify Signature A over Transcript-Hash B
          |
          v
Mismatch -> reject
```

Anti-replay resistance relies on the transcript being built properly and containing fresh values per protocol. If an implementation omits messages from the transcript, improperly reuses state, or verifies over data differing from what was negotiated, this protection can be weakened.

### Transcript Binding Does Not Replace All Anti-Replay Mechanisms

CertificateVerify binds the signature to the handshake. It does not replace nonces, sequence numbers, or application-layer anti-replay checks for transactions that could be re-sent after the handshake completes. If an application message is signed independently and can be used outside the TLS session, that message needs context binding appropriate to the application protocol.

## 9. CertificateVerify in TLS 1.2 and TLS 1.3

The name CertificateVerify appears in both TLS 1.2 and TLS 1.3, yet its role and transcript structure are not identical. One version's signature construction must not be applied to the other version.

### TLS 1.3

In TLS 1.3, CertificateVerify is used to prove the right to use the private key of the certificate sender, including both server and client when client authentication is requested. The signature covers the transcript hash in an input structure containing padding and a role-specific context string. Afterward, Finished further authenticates the transcript using derived handshake keys.

### TLS 1.2

In TLS 1.2, the CertificateVerify message primarily appears in client authentication with signing-capable certificates. The client signs prior handshake data per the structure and algorithms specified by TLS 1.2. For server authentication using ephemeral key exchange cipher suites such as DHE or ECDHE, the server typically proves control of the certificate key via a signature over the key exchange parameters in `ServerKeyExchange`. With other key exchange types, the server's key proof mechanism may differ.

Therefore, it should not be assumed that TLS 1.2 and TLS 1.3 always use CertificateVerify in the same position, over the same signed data, or for the same roles. When analyzing a connection, the TLS version and negotiated cipher suite must be identified before concluding which message provides key proof.

## 10. CertificateVerify Does Not by Itself Verify Identity or Grant Permissions

A valid CertificateVerify signature indicates the sender can use the private key corresponding to the public key in the certificate and signed the proper handshake data for the role. It does not by itself prove all other attributes are valid.

The verifier still needs to:

- Verify the certificate path to an accepted trust anchor.
- Check validity period, revocation status, algorithms, and extensions.
- Match SAN or identifying attributes against the authentication target.
- Check that the certificate is permitted for server or client authentication per policy.
- Map client identity to an authorized account, device, or workload.
- Check account or subject status if required by policy.
- Evaluate permissions on resources and actions after authentication.

For example, a server may present a certificate issued by a trusted CA and generate a valid CertificateVerify. If the SAN does not contain the hostname the client is accessing, the client must still reject it. Similarly, a client may prove the right to use a private key while its corresponding account is disabled; the server must not grant access based on the signature alone.

## 11. Common Verification Errors

| Error | Possible cause | Outcome or handling |
|---|---|---|
| Invalid CertificateVerify signature | Wrong key used, wrong transcript data, or altered signature | Reject handshake and investigate key pair, transcript, and messages |
| No matching certificate | Client sends no certificate or lacks a certificate meeting requirements | Handle per client authentication policy; do not assume certificate authentication |
| Unaccepted signature scheme | Scheme not in negotiated set or violates policy | Reject; check compatibility and algorithm configuration |
| Incompatible key in certificate | Key type does not support selected scheme | Select compliant configuration per standards; do not arbitrarily downgrade |
| Inconsistent transcript | Missing, reordered, or misprocessed handshake messages | Reject and inspect transcript construction |
| Wrong context string | Mixed up client/server roles or malformed input | Signature fails verification; check role and TLS 1.3 format |
| Valid certificate yet wrong name | Checked only CA without matching target identity | Reject due to identity mismatch |
| Valid CertificateVerify yet invalid Finished | Error or attack on transcript/session key verification | Do not complete handshake |
| Using TLS 1.2 logic for TLS 1.3 | Assuming identical placement and signed data | Implement per the negotiated version |
| Private key abused via signing interface | Application or session authorized to call the key is hijacked | Revoke calling permission, investigate signatures, and rotate key if needed |

CertificateVerify failures must not be fixed by bypassing signature verification, accepting every signature scheme, or disabling certificate checks. Those workarounds remove the very proof TLS needs for authentication.

## 12. Private Keys Held in Hardware or Keystores

The private key used to generate CertificateVerify does not need to be exported into the memory of the TLS component. It can be held in a security hardware device or controlled keystore; the protocol component sends a request to sign the transcript hash and receives the signature.

This reduces the risk of exposing key material, yet usage permissions still must be controlled. If the TLS process or service allowed to invoke the key is compromised, an adversary could attempt to ask the device to sign data. Policy must restrict caller identity, purpose, algorithms, and usage context, while monitoring anomalous requests.

### Areas Requiring Protection

- Private keys are generated and stored in an appropriate protected domain.
- Only authorized components may request signing operations.
- The calling component must verify the exact transcript and role before sending a request.
- The signing interface must not become an arbitrary signing oracle for an untrusted process.
- Key usage should be appropriately logged without exposing keys or session secrets.
- Upon detecting abuse, calling permissions can be revoked and the certificate/key handled per incident procedures.

Hardware key protection is one layer of defense. It does not replace CertificateVerify verification on the recipient side and does not guarantee every signing request reflects legitimate subject intent.

## 13. Tying CertificateVerify to Other Authentication Layers

A secure TLS session is the result of multiple coordinated mechanisms:

1. **Protocol negotiation:** both sides agree on version, cipher suite, key exchange group, and permitted parameters.
2. **Certificate validation:** recipient checks CA chain, purpose, validity, and status.
3. **Identity verification:** recipient checks expected hostname or client identifier.
4. **CertificateVerify:** sender proves the right to use the private key and binds the signature to the transcript.
5. **Finished:** both sides authenticate the transcript with handshake secrets.
6. **Authorization:** application decides which actions the authenticated identity is permitted to perform.

Steps may execute in protocol- and role-specific order, yet they must not be collapsed into a single conclusion. A CertificateVerify signature does not replace trust chain checks; Finished does not replace the private-key-proof signature; and TLS authentication does not itself determine business permissions.

## 14. Testing CertificateVerify

Testing must demonstrate that signatures are generated and verified over the exact transcript, exact role, and exact key. Both valid flows and altered or incompatible scenarios should be tested.

| Test case | Expected result |
|---|---|
| Valid certificate, right name, matching private key, and right transcript | CertificateVerify verifies successfully |
| Valid certificate without corresponding private key | Cannot generate valid signature; handshake fails |
| Modify a handshake message before CertificateVerify | Transcript hash changes; signature fails verification |
| Replay CertificateVerify from another session | Different transcript; signature rejected |
| Use server context string for client or vice versa | Wrong signature input; verification fails |
| Choose unnegotiated signature scheme | Handshake rejected |
| Public key incompatible with scheme | Rejected; no automatic downgrade |
| Invalid CA chain yet valid CertificateVerify signature | Rejected because certificate is untrusted |
| Valid chain yet SAN mismatches target name | Rejected due to identity mismatch |
| Valid CertificateVerify yet invalid Finished | Handshake does not complete |
| Client fails to send certificate when requested | Handle per client authentication policy; do not count as successful certificate auth |
| Client account disabled | Rejected or restricted per identity status policy |
| Key held in hardware | Able to sign via authorized interface without exporting raw key |
| Unauthorized process requests signing | Key interface rejects operation |

### Testing the Transcript

A valuable test is creating a valid handshake in a test environment, then altering a message already in the transcript before verifying CertificateVerify. The verifier must reconstruct the transcript from received data and reject the signature that no longer matches. Altering role, message order, or negotiated data can be tested separately.

Tests must use test certificates, keys, and environments. Do not alter or replay messages in production connections to test authentication mechanisms.

## 15. Diagnostic Procedure When CertificateVerify Fails

When a handshake fails at CertificateVerify, identify which layer mismatched before changing configuration:

1. Confirm the negotiated TLS version.
2. Check that the right subject certificate is used for the role being authenticated.
3. Verify the certificate has a public key compatible with the selected signature scheme.
4. Check the signature scheme set negotiated by both sides and algorithm policy.
5. Confirm the signing component is using the exact matching private key.
6. Check that the transcript is built from the right messages in the right order per the TLS version.
7. For TLS 1.3, check exact client/server context string, padding, and separator byte.
8. Confirm the signature is verified over the transcript prior to CertificateVerify per protocol rules.
9. Separately check Finished and certificate/identity validation steps.
10. Record error codes, version, scheme, and necessary traces without logging private keys or handshake secrets.

One should not conclude a private key is corrupted from a signature error alone. The cause may be a mismatched certificate and key, incompatible scheme, inconsistent transcript, or wrong version logic. Layered diagnosis prevents loosening security to mask an implementation bug.

## 16. Deployment Checklist

Before relying on CertificateVerify for certificate-based authentication, confirm:

1. TLS version and authentication flow are clearly defined.
2. Certificates are verified for chain, validity, purpose, and status.
3. Identity in the certificate matches the expected name or subject.
4. The corresponding private key is protected and usable only by authorized components.
5. Signature schemes are compatible with the key and within permitted policy.
6. Transcript hash is constructed per exact TLS version rules.
7. For TLS 1.3, padding, role context string, and separator byte are handled accurately.
8. The verifier reconstructs the transcript from received messages rather than trusting sender-asserted values.
9. CertificateVerify is checked at the right position in the handshake.
10. Finished is verified separately before completing the handshake.
11. Client authentication is handled explicitly if client certificates are optional or unsent.
12. Account status and business permissions are evaluated post-authentication when needed.
13. Tests cover replay, transcript tampering, wrong role, wrong key, and disallowed schemes.
14. Diagnostic logs do not disclose private keys, handshake secrets, or unnecessary sensitive data.

## 17. Key Takeaways

A public certificate does not prove the sender controls the private key. CertificateVerify provides proof via a signature created with the private key corresponding to the certificate. In TLS 1.3, the signature is computed over an input consisting of fixed padding, a role-distinguishing context string, and the current handshake's transcript hash.

Transcript binding ties the signature to the exact session and negotiated messages. The context string separates server signatures from client signatures. The verifier must accurately reconstruct the transcript, choose the right public key and signature scheme, and check the signature. The CA signature on the certificate and the CertificateVerify signature are two different proofs.

CertificateVerify also differs from Finished: CertificateVerify proves the right to use the certificate's private key; Finished authenticates the transcript with handshake secrets. Both are required per the corresponding TLS 1.3 flow. Finally, a valid signature does not replace CA chain validation, identity matching, account status checks, or authorization. Separating these layers enables systems to accurately identify connecting peers and reduce risks of copied certificates or cross-session signature transfer.
