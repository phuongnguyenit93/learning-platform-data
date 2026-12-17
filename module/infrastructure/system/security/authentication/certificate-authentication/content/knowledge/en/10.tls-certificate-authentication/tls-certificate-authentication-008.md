# Finished and Integrity Verification of the TLS Handshake Process

In TLS, both sides not only need to agree on algorithms and establish session keys. They also must confirm that the handshake process occurred in the proper order, critical messages were not altered, and both sides are computing over the same handshake history. The `Finished` message handles this critical cryptographic check.

`Finished` contains a verification value computed from session secrets and a hash of prior handshake messages. The recipient independently computes the expected value and compares it to the received value. If they differ, the recipient must not treat the handshake as having completed successfully. This mechanism binds session keys to the handshake transcript, helping detect modification, omission, insertion, or reordering of messages within the scope protected by the protocol.

This lesson focuses on TLS protocol and security principles, independent of programming languages and deployment platforms.

## 1. What Is the Handshake Transcript?

The transcript is the sequence of TLS handshake messages fed into a hash function in the exact order and encoding specified by the protocol. The transcript reflects what the two sides exchanged during negotiation and authentication.

Messages that may appear in the transcript depending on TLS version and handshake type include, for example:

- `ClientHello`: proposed versions, cipher suites, extensions, and parameters from the client.
- `ServerHello`: server's selection of handshake parameters.
- `EncryptedExtensions`: extensions selected by the server in TLS 1.3.
- `Certificate`: certificate chain presented to authenticate identity.
- `CertificateVerify`: signature proving control of the private key and bound to the transcript in TLS 1.3 handshakes.
- `ServerKeyExchange`, `ClientKeyExchange`, or messages related to key exchange in the corresponding versions/mechanisms.
- Client's `CertificateRequest`, `Certificate`, and `CertificateVerify` during mutual authentication.

The transcript is not merely text displayed in logs. It is based on the exact protocol representation of each message, including headers and payloads encoded in TLS format. Changing a single byte, dropping a message, or altering order can change the hash value.

### 1.1. Transcript Hash

Rather than keeping the entire history to pass directly into every computation, TLS uses a hash function specified by the cipher suite or protocol version. The result is `Transcript-Hash` or the corresponding digest of the handshake message sequence.

Conceptually:

```text
Transcript = HandshakeMessage_1 || HandshakeMessage_2 || ... || HandshakeMessage_n
TranscriptHash = Hash(Transcript)
```

The `||` symbol denotes byte concatenation in exact protocol order. Two sides obtain the same transcript hash only if both process an identical sequence of handshake messages under the same rules.

The transcript hash is not a hash of all application data transmitted after the handshake. It binds the handshake messages within the scope specified by the TLS version. After the handshake, TLS record protection protects application data using separate record-layer keys and authentication mechanisms.

## 2. Role of the Finished Message

`Finished` is a handshake message used to verify that the sender possesses the proper cryptographic session secrets and confirms the same transcript. The value inside the message is typically called `verify_data`.

Upon receiving `Finished`, the recipient must:

1. Identify the exact verification secret and key per the TLS version and current key schedule state.
2. Compute the transcript hash of the handshake messages within the specified scope prior to the `Finished` message being checked.
3. Compute the expected `verify_data` value per the TLS version's algorithm.
4. Compare the expected value with the received value using an appropriate safe comparison.
5. Proceed only if verification succeeds; if it fails, terminate the handshake per the TLS version's error rules.

`Finished` creates cryptographic proof that the sender holds the session-related secrets and confirms the transcript it processed. This helps prevent an adversary from altering handshake messages while still leading both sides to believe they negotiated the same configuration.

### 2.1. Finished Does Not Replace Certificate Validation

In certificate-based handshakes, the verifier must still check the certificate chain, validity period, name or identifier, intended usage, and revocation status per policy. In TLS 1.3, `CertificateVerify` provides a signature over the transcript to prove the certificate presenter controls the corresponding private key. `Finished` then confirms the transcript and session secrets.

The two messages have related yet distinct roles:

| Mechanism | Primary proof |
| --- | --- |
| Certificate validation | The certificate binds a public key to an identity per trust chain and policy. |
| `CertificateVerify` in TLS 1.3 | The sender controls the corresponding private key and signed the exact transcript context. |
| `Finished` | The sender holds the appropriate session secrets and confirms the handshake transcript. |

A valid `Finished` does not automatically turn a wrong-name or untrusted certificate into a valid one. Likewise, a valid certificate cannot compensate for an invalid `Finished`. Session acceptance must rely on all checks required by TLS and the application.

## 3. How Finished Is Computed in TLS 1.2

In TLS 1.2, `verify_data` is computed from `master_secret`, a label distinguishing the sender, and the hash of handshake messages prior to `Finished`.

In general form per RFC 5246:

```text
verify_data = PRF(
    master_secret,
    finished_label,
    Hash(handshake_messages)
)[0..verify_data_length-1]
```

Where:

- `master_secret` is the session secret derived from the key establishment process.
- `finished_label` distinguishes the client's Finished message (`client finished`) from the server's (`server finished`).
- `handshake_messages` are the handshake messages in exact order, starting from `ClientHello` and ending at the handshake message immediately before the `Finished` being computed.
- `PRF` is the pseudorandom function defined by the TLS 1.2 cipher suite.
- In TLS 1.2 per RFC 5246, `verify_data_length` defaults to 12 bytes.

Different labels between client and server ensure both sides compute values for the proper role. A client's `Finished` value cannot be substituted for the server's value.

### 3.1. Message Order and Transcript Scope

Each side computes `Finished` based on handshake messages sent and received prior to its own Finished message. Therefore, the server's `Finished` typically includes the client's `Finished` if that message was sent earlier. The two sides do not necessarily compute the same transcript at the same moment; each message confirms the corresponding handshake history at the point where it appears.

In a typical TLS 1.2 handshake, negotiation and authentication messages are exchanged first. Each side then transitions to the negotiated record protection state and sends `Finished`. The record layer protects the `Finished` message under the session's encryption state. The recipient must verify both record protection and the inner `verify_data` value.

### 3.2. Why Does Finished Detect Transcript Alterations?

Suppose an adversary alters an extension in `ClientHello`, swaps the selected cipher suite, or modifies a key exchange message. When the two sides process different sequences, their transcript hashes differ. Because `verify_data` depends on the transcript hash, the `Finished` values computed on both sides will also differ with overwhelming probability.

The adversary cannot simply alter the transcript while keeping the old `Finished` and still pass verification, unless they break the security assumptions of the hash function, PRF, or session secrets. This is a key component enabling TLS to resist tampering with the handshake process.

## 4. How Finished Is Computed in TLS 1.3

TLS 1.3 uses an HKDF-based key schedule. The `Finished` verification key is derived separately from the traffic secret of the corresponding direction. Conceptually, TLS 1.3 performs:

```text
finished_key = HKDF-Expand-Label(
    base_key,
    "finished",
    "",
    Hash.length
)

verify_data = HMAC(
    finished_key,
    Transcript-Hash(Handshake Context)
)
```

Where:

- `base_key` is the client or server handshake traffic secret matching the sender.
- `HKDF-Expand-Label` is the key derivation operation defined by TLS 1.3 based on HKDF.
- `Hash` is the hash function of the selected cipher suite.
- `Handshake Context` is the handshake transcript up to the position before the `Finished` being computed.
- `HMAC` generates the verification value based on the Finished key and transcript hash.

Unlike TLS 1.2, TLS 1.3 does not use the PRF formula above with `master_secret` and client/server labels. It derives `finished_key` from a direction-specific traffic secret and then uses HMAC over the transcript hash. The length of `verify_data` equals the output length of the selected hash function.

### 4.1. Server and Client Finished

In a full TLS 1.3 handshake, the server sends `Finished` after the server handshake messages, including authentication messages if present. The client verifies the server's `Finished` before completing server authentication. Afterward, the client sends its own `Finished`; the client Finished transcript includes the received server Finished.

TLS 1.3 protects handshake messages after `ServerHello` with handshake traffic keys. Thus, `Finished` normally resides inside TLS records encrypted and authenticated at the record layer. Verifying record protection and verifying the Finished value are related yet separate layers.

### 4.2. HelloRetryRequest and Special Transcript

TLS 1.3 may use `HelloRetryRequest` when the server needs the client to resend ClientHello with more suitable parameters. In this case, the transcript is not simply a concatenation of all messages like a handshake without retry. TLS 1.3 defines a transcript transformation using a synthetic `message_hash` message representing the hash of the first ClientHello, before continuing with HelloRetryRequest and the subsequent ClientHello.

This rule maintains cryptographic binding to the initial ClientHello without arbitrary transcript handling. Verifiers must follow TLS 1.3's exact rule; manually concatenating or dropping retry messages will produce the wrong Finished value.

## 5. Finished Across Different Handshake Types

TLS has multiple handshake types, yet the role of Finished remains confirming the transcript and session secrets per the protocol version.

### 5.1. Certificate-Based Handshakes

In certificate-based authentication, the certificate presenter supplies a certificate chain. The other side checks the chain and identity per policy. In TLS 1.3, `CertificateVerify` signs the transcript to prove control of the private key. `Finished` then confirms that the sender holds the right traffic secret and processed transcript.

If the certificate chain is valid yet `CertificateVerify` is wrong, proof of private key control fails. If `CertificateVerify` is valid yet `Finished` is wrong, the transcript or session secret is not confirmed. Both cases must cause the handshake to fail.

### 5.2. Mutual Authentication

When the server requests a client certificate, both sides may present certificates and prove control of their private keys via corresponding workflows. `Finished` is still sent separately in each direction, using the appropriate secret and transcript. Verifying the client certificate does not replace the client's Finished; conversely, Finished does not replace certificate chain and identity checks.

### 5.3. PSK-Based or Resumed Handshakes

TLS 1.3 can authenticate using a Pre-Shared Key (PSK), including certain session resumption cases. In cases where certificates are not presented, Finished remains crucial: the verification value depends on the traffic secret derived from the PSK and the handshake transcript. It proves the sender holds the appropriate secret and binds that secret to the current session.

If early data is present in TLS 1.3, early data has separate limitations and protection rules. Sending or receiving early data does not eliminate the requirement to verify Finished to complete the handshake. Applications must understand the replay risk of early data and not treat Finished as a mechanism eliminating all application-layer replay risks.

## 6. When Finished Is Invalid

If the Finished value mismatches, the recipient must treat the handshake as failed. Errors must not be ignored, a substitute value crafted, or the session continued as though authentication succeeded.

Possible causes include:

- One side computed a different transcript because a message was modified, missing, or out of order.
- Both sides disagreed on cipher suite, hash function, or key schedule state.
- Session keys or traffic secrets were derived differently due to key exchange errors or secret handling bugs.
- A message was truncated, spliced, replayed, or misbound to another session.
- Record protection state fell out of sync, causing messages to decrypt or authenticate incorrectly.
- Implementation bugs in updating the transcript, handling HelloRetryRequest, or transitioning handshake states.

TLS 1.3 defines a Finished verification failure as a fatal error, normally reported with a `decrypt_error` alert. TLS 1.2 has corresponding alert rules by version and scenario, in which a Finished check failure leads to a fatal handshake error. Applications should not assume a session can continue after this error.

### 6.1. Do Not Disclose Secret Details in Error Messages

External error messages should avoid exposing secrets, key values, full transcripts, or internal details that could assist an adversary. Diagnostic logs may record error codes, TLS version, cipher suite, handshake stage, and correlation IDs, but access must be protected and key material must not be logged.

Finished errors can arise from misconfiguration or implementation bugs on one side. Recording full state milestones helps investigation, yet verification must never be disabled as a temporary workaround.

## 7. What Does Finished Protect and What Does It Not Protect?

| Scenario | What role does Finished play? | Additional checks needed |
| --- | --- | --- |
| Handshake message modified | Transcript hash changes, leading to Finished mismatch. | Record protection and verification of related messages. |
| A handshake message dropped or reordered | Both sides process different transcripts. | Enforcing TLS state machine and message ordering. |
| Adversary replays message from another session | Current session's secrets and transcript cause value mismatch. | Nonces, distinct session keys, and anti-replay rules in relevant layers. |
| Certificate has wrong name or is untrusted | Finished does not detect wrong identity semantics if verification steps are skipped. | Verify chain, hostname/IP, validity, EKU, and policy. |
| Certificate private key not controlled by sender | In TLS 1.3, CertificateVerify provides signing proof; Finished confirms session secret. | Verify CertificateVerify signature and certificate chain. |
| Application data modified after handshake | Finished does not directly protect individual application records post-completion. | TLS record protection with application keys. |
| Application misprocesses authenticated data | Finished does not inspect application business logic. | Input validation and business controls at the application layer. |

Finished is one link in TLS's protection system. It does not replace identity authentication, application permission checks, or post-handshake data protection.

## 8. Distinguishing Finished from TLS Record Protection

The TLS record layer packages handshake messages and application data into records. Depending on version and stage, records can be protected by encryption and authentication mechanisms. Finished is a message belonging to the handshake protocol, whereas record protection is the layer protecting the transport of those messages and application data.

In TLS 1.3, handshake messages after ServerHello are protected by handshake traffic keys. After the handshake completes, both sides use application traffic secrets to protect application data. In TLS 1.2, record encryption state is activated via the ChangeCipherSpec sequence of traditional cipher suites before sending the protected Finished.

Therefore, the recipient must handle both layers properly:

1. Verify the record is protected with the right state and key for the sending direction.
2. Parse the handshake message inside the record.
3. Compute and verify Finished against the appropriate transcript and secret.
4. Transition to application state only when the TLS state machine permits.

Successful record authentication does not by itself prove the inner Finished content is valid. Conversely, a valid Finished value does not permit bypassing record authentication failures.

## 9. The State Machine and Accepting Finished Only at the Right Time

TLS is a stateful protocol. A message is valid only when it appears at the prescribed stage and order. Finished must not be treated as a token receivable at any arbitrary time.

Implementations must ensure:

- Finished is processed in the right sending direction and right handshake stage.
- The transcript is updated accurately as each handshake message is sent or received.
- The Finished being verified is not included in the input transcript of its own computation.
- After verifying Finished, the transcript is updated for subsequent messages per rules.
- Application data is not accepted before necessary handshake completion conditions are met.
- Transcript state or traffic secrets are not reused across unrelated sessions.

Updating the transcript out of order is a subtle bug source. An implementation may pass simple environments yet fail when client certificates, HelloRetryRequest, session resumption, or additional extensions are present. Testing must cover all handshake types the system actually supports.

## 10. Diagnosing Finished Failures Safely

When a handshake fails at Finished, investigate layer by layer rather than disabling verification:

1. Identify the negotiated TLS version and cipher suite.
2. Identify which side sent Finished and which side rejected it.
3. Check handshake message ordering against the TLS version's state machine.
4. Confirm both sides processed the same messages, including extensions and retry messages if any.
5. Check hash function, key schedule, and traffic secret selection per the exact version.
6. Check record protection and encryption state transitions at the right moments.
7. Check handling of CertificateVerify, certificates, or PSKs prior to Finished if required by the handshake type.
8. Use secret-redacted traces or logs to compare metadata and failure stages.

Session keys, master secrets, private keys, or full sensitive payloads must not be logged for "quick comparison." When deep analysis is required, use a controlled test environment, test data, and proper secret-handling procedures.

## 11. Example Walkthrough of a TLS 1.3 Handshake

Suppose a client connects to a service and the server presents a certificate:

```text
Client                         Server
  |                               |
  |-------- ClientHello --------->|
  |<------- ServerHello ----------|
  |<--- EncryptedExtensions ------|
  |<--------- Certificate --------|
  |<----- CertificateVerify ------|
  |<---------- Finished ----------|
  |                               |
  |  Check chain, identity,       |
  |  CertificateVerify, Finished  |
  |                               |
  |----------- Finished --------->|
  |                               |
  |<==== Application Data =======>|
```

The client first checks the server certificate against its trust store, hostname, and policy. It checks CertificateVerify to confirm the signature over the transcript context using the certificate's public key. It then verifies the server's Finished using the server handshake traffic secret and corresponding transcript. If successful, the client sends its own Finished using the client handshake traffic secret. Once both sides complete per rules, the session transitions to protecting application data.

If an adversary modifies the `Certificate` or `EncryptedExtensions` message, the transcript hashes computed by server and client will no longer match. Neither the CertificateVerify signature nor Finished will verify. If a certificate has a SAN mismatching the hostname, a valid Finished still does not allow the client to accept that server identity.

## 12. Testing and Implementation Quality Assurance

A TLS implementation needs to test both success and failure cases related to Finished:

| Test scenario | Expected result |
| --- | --- |
| Valid handshake with identical transcripts | Both sides verify Finished successfully. |
| Modify a handshake message before Finished | Verification value mismatches; handshake aborted. |
| Drop a message or reorder messages | State machine or Finished detects error; session does not complete. |
| Use wrong traffic secret or master secret | Finished is invalid. |
| Send Finished in wrong direction or at wrong time | Rejected by TLS state machine. |
| Wrong-name certificate yet valid Finished | Identity verification still fails; server not accepted. |
| Invalid CertificateVerify signature yet Finished generated from another state | Handshake must fail at the corresponding verification step. |
| TLS 1.3 with HelloRetryRequest | Transcript uses special `message_hash` rule and Finished verifies properly. |
| PSK resumed handshake | Finished verifies against resumed session's traffic secret and transcript. |
| Record containing Finished is tampered with | Record protection or Finished verification fails; session aborted. |

Testing should cover all versions and handshake types permitted by policy. Confirm that the TLS library or component in use complies with standards, handles alerts properly, and has no code path continuing the session after a verification error.

## 13. Common Mistakes

| Mistake | Consequence | Control |
| --- | --- | --- |
| Treating Finished as a certificate signature | Confuses session key proof with identity authentication. | Distinguish certificate validation, CertificateVerify, and Finished. |
| Checking only the certificate signature | Ignores whether transcript and session secrets are confirmed. | Mandate Finished verification per protocol. |
| Ignoring Finished errors to improve compatibility | May accept a session where both sides did not confirm the same transcript. | Terminate handshake upon verification failure. |
| Hashing the wrong message scope | Two sides compute different `verify_data` or transcript is no longer properly bound. | Follow exact order, encoding, and transcript scope of each version. |
| Using TLS 1.2 formula for TLS 1.3 | Derives wrong verification value. | Use key schedule and Finished formula matching the version. |
| Ignoring HelloRetryRequest in TLS 1.3 transcript | Transcript hash is non-compliant. | Apply the `message_hash` rule defined by TLS 1.3. |
| Confusing Finished with record authentication | Skips one of the two verification layers. | Verify record protection and Finished contents separately. |
| Accepting identity merely because Finished is valid | May accept a wrong-name or untrusted certificate if other steps are skipped. | Complete all certificate and identity checks. |
| Logging session secrets for diagnostics | Creates extra leakage points for keys and sensitive data. | Log only necessary metadata, protect logs, and use secure test environments. |

## 14. Finished Verification Checklist

Before considering a TLS handshake complete, confirm:

1. Negotiated TLS version and cipher suite are supported and accepted by policy.
2. Transcript is constructed from the right handshake messages, encoding, and order.
3. Transcript scope excludes the Finished currently being computed per protocol rules.
4. TLS 1.2 uses PRF, master secret, and sender-appropriate label.
5. TLS 1.3 derives `finished_key` from the direction-appropriate traffic secret and uses HMAC over transcript hash.
6. HelloRetryRequest and special handshake types are handled per corresponding transcript rules.
7. Record protection is verified separately from the inner Finished value.
8. Finished is received in the right direction and at the right point in the state machine.
9. Certificate, identity, CertificateVerify, or PSK are verified according to handshake type.
10. Finished failure results in handshake termination, with no fallback bypassing verification.
11. Diagnostic logs do not expose keys, session secrets, or sensitive data.

`Finished` is the cryptographic confirmation step verifying that both sides established appropriate session secrets and processed the same handshake transcript per TLS rules. TLS 1.2 and TLS 1.3 derive `verify_data` differently, yet share the goal of binding session secrets to handshake history. When Finished is verified with the proper scope, key, and timing—while still independently verifying certificates and identities—the system has a solid basis to transition from negotiation to protecting application data.
