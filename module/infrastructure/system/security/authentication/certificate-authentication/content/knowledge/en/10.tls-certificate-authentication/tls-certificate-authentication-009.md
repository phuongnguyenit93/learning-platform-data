# Key Differences Between TLS 1.2 and TLS 1.3 Handshake Mechanisms

TLS (Transport Layer Security) establishes a protected communication channel between two endpoints. During the handshake, both sides negotiate the protocol version and algorithms, establish secrets used to derive session keys, and may authenticate the server as well as perform mutual authentication using digital certificates.

Both TLS 1.2 and TLS 1.3 use X.509 certificates for authentication, yet how the handshake, key exchange, message protection, and algorithm negotiation are organized differs significantly. TLS 1.3 removes many legacy mechanisms, encrypts most handshake messages earlier, and uses a new key schedule structure. Therefore, one cannot read a TLS 1.3 handshake trace by applying the message sequence or semantics of TLS 1.2 verbatim.

This lesson focuses on key differences between TLS 1.2 and TLS 1.3 handshake mechanisms, particularly the placement and role of certificates, authentication signatures, Finished messages, key exchange, client authentication, and session resumption. The content falls within general security and PKI, independent of programming languages and deployment platforms.

## 1. Goals of the TLS Handshake

The TLS handshake performs several related tasks:

- Negotiating the TLS version, cipher suite, and required parameters.
- Establishing a shared secret to generate encryption and data authentication keys.
- Authenticating the server using a certificate or a pre-established mechanism such as PSK.
- Optionally authenticating the client using a certificate when required by the service.
- Confirming that both sides computed identical secrets and no handshake messages were modified.
- Transitioning to application data exchange using session keys.

Three concepts must be distinguished:

1. **Key exchange:** generating or establishing a shared secret used to derive session keys.
2. **Identity authentication:** determining whether the other end is indeed the entity the application expects.
3. **Handshake integrity protection:** confirming that negotiated messages were not altered and both sides share the same cryptographic state.

Certificates primarily support identity authentication and bind a public key to a subject. They do not by themselves generate session secrets. In handshakes using (EC)DHE, session secrets are formed from ephemeral key exchange; the certificate's private key is used to prove control of the signing key.

## 2. Overview of Differences Between TLS 1.2 and TLS 1.3

| Aspect | TLS 1.2 | TLS 1.3 |
|---|---|---|
| Handshake structure | Includes messages such as ServerHelloDone, ClientKeyExchange, and ChangeCipherSpec | Streamlined sequence; no ServerHelloDone or ChangeCipherSpec used to switch encryption state |
| Key exchange | Supports multiple legacy modes, including RSA key transport and DHE/ECDHE | Uses (EC)DHE or PSK; eliminates static RSA key transport |
| Certificate-based authentication | Server may use signed ServerKeyExchange with DHE/ECDHE; certificate and auth messages vary by cipher suite | Certificate normally pairs with CertificateVerify to prove private key control |
| Handshake encryption timing | Most initial handshake is sent before ChangeCipherSpec | After ServerHello, subsequent handshake messages are encrypted |
| Cipher suite negotiation | Cipher suite typically bundles key exchange, authentication, encryption, and hash algorithms | Cipher suite mainly specifies AEAD and key schedule hash; key groups and signature algorithms are negotiated separately |
| Client authentication | CertificateRequest in handshake; CertificateVerify proves key control when needed | CertificateRequest and Certificate/CertificateVerify; may support post-handshake authentication |
| Session resumption | Session ID or session ticket with abbreviated handshake | PSK and session ticket; may support 0-RTT early data |
| Renegotiation | Has renegotiation mechanism, requiring protection under safe rules | Does not support renegotiation; has dedicated post-handshake mechanisms |
| Full handshake latency | Typically requires one extra round trip compared to TLS 1.3 | Typically completes in one RTT if HelloRetryRequest is not needed |
| Cipher suites | Retains many legacy choices depending on implementation | Retains only modern choices defined by TLS 1.3 |

This table describes protocol-level differences. Actual behavior also depends on the chosen cipher suite, whether client certificates are required, whether PSK/session resumption is used, and endpoint configurations.

## 3. Full TLS 1.2 Handshake with ECDHE

A modern TLS 1.2 configuration typically uses ECDHE or DHE for ephemeral key exchange and uses a server certificate for authentication. High-level sequence:

~~~text
Client                                      Server
  |                                           |
  | -------- ClientHello -------------------> |
  |                                           |
  | <------- ServerHello -------------------- |
  | <------- Certificate -------------------- |
  | <------- ServerKeyExchange -------------- |
  | <------- [CertificateRequest] ----------- |
  | <------- ServerHelloDone ---------------- |
  |                                           |
  | -------- [Certificate] ----------------> |
  | -------- ClientKeyExchange ------------> |
  | -------- [CertificateVerify] ----------> |
  | -------- ChangeCipherSpec -------------> |
  | -------- Finished ---------------------> |
  |                                           |
  | <------- ChangeCipherSpec --------------- |
  | <------- Finished ----------------------- |
  |                                           |
  | <======= Application Data =============> |
~~~

Messages in brackets are optional, depending on whether the server requests client authentication.

### 3.1. ClientHello

The client sends ClientHello, typically including:

- Highest TLS version proposed by the client per TLS 1.2 negotiation style.
- Client Random.
- List of supported cipher suites.
- Extensions such as supported groups, signature algorithms, server name indication (SNI), and ALPN.
- Parameters or data needed for further negotiation.

ClientHello informs the server of the client's options and capabilities. It does not yet prove the client's identity.

### 3.2. ServerHello

The server chooses the version, cipher suite, and matching negotiated parameters, then sends ServerHello along with Server Random. Both random values participate in generating TLS 1.2 session secrets and keys.

### 3.3. Certificate

The server sends its X.509 certificate, typically accompanied by intermediate CA certificates needed for the recipient to build an authentication path. Root certificates are generally already configured in the trust store and therefore usually do not need to be sent as intermediate certificates.

The client must verify the path, validity period, revocation status per policy, intended usage, and reference server name. Merely receiving a certificate with a valid CA signature is insufficient to accept the server.

### 3.4. ServerKeyExchange

With DHE/ECDHE cipher suites, the server sends ephemeral key exchange parameters in ServerKeyExchange. This message is signed using the private key corresponding to the server certificate to bind the key exchange parameters to the current handshake.

The ServerKeyExchange signature enables the client to detect an intermediary substituting key exchange parameters. The client verifies the signature using the public key in the server certificate after checking the certificate.

Not every TLS 1.2 cipher suite has ServerKeyExchange. In static RSA key transport, the server generally does not send this message because the RSA public key in the certificate is used to encrypt the premaster secret.

### 3.5. CertificateRequest and ServerHelloDone

If certificate-based client authentication is required, the server sends CertificateRequest to request a certificate and accepted signature algorithms. ServerHelloDone concludes the server's handshake message flight in this type of TLS 1.2 full handshake.

### 3.6. ClientKeyExchange

The client sends key exchange data. With ECDHE, the message contains the client's ephemeral public key share. Both sides use their own ephemeral private key and the other side's ephemeral public key to compute the same shared secret.

This shared secret is combined with random values and TLS 1.2 key derivation rules to generate the master secret, and then derive record protection keys.

### 3.7. Client CertificateVerify

If the server requested a client certificate and the key type requires proving private key control via signature, the client sends CertificateVerify. The signature binds to previously exchanged handshake messages, proving the sender has the right to use the private key corresponding to the client certificate.

Sending Certificate alone merely provides the public key and certificate info. CertificateVerify serves as the client's signature proof in standard certificate authentication flows.

### 3.8. ChangeCipherSpec and Finished

Once both sides have the necessary secrets, ChangeCipherSpec signals switching to the negotiated record protection state. The client sends Finished protected with the new keys. The server verifies Finished and then sends its ChangeCipherSpec and Finished.

Finished confirms the integrity of the handshake transcript and that both sides share the same secret state. It does not replace certificate identity checks.

## 4. RSA Key Transport in TLS 1.2

TLS 1.2 historically supported RSA key transport, in which the client generates a premaster secret and encrypts it using the RSA public key in the server certificate. The server uses its RSA private key to decrypt it.

Abbreviated sequence:

~~~text
Client                                      Server
  | -------- ClientHello -------------------> |
  | <------- ServerHello -------------------- |
  | <------- Certificate (RSA) -------------- |
  | <------- ServerHelloDone ---------------- |
  | -------- ClientKeyExchange ------------> |
  |          encrypted premaster secret      |
  | -------- ChangeCipherSpec -------------> |
  | -------- Finished ---------------------> |
  | <------- ChangeCipherSpec --------------- |
  | <------- Finished ----------------------- |
~~~

In this mechanism, ClientKeyExchange carries the RSA-encrypted premaster secret. There is no DHE/ECDHE ephemeral key exchange as in the previous example.

A critical limitation is the lack of forward secrecy for session data: if an attacker records traffic and later obtains the server's long-term RSA private key, they may be able to decrypt the recorded RSA key transport sessions. This is a major reason RSA key transport was removed from TLS 1.3 and modern deployments prefer ephemeral key exchange.

RSA used for signing must be distinguished from RSA used for key transport. An RSA certificate can be used for signatures in an appropriate configuration; that does not mean the handshake is using RSA key transport.

## 5. Full TLS 1.3 Handshake

TLS 1.3 reorganizes the handshake and moves most messages after ServerHello into an encrypted channel. For a full handshake using certificates and (EC)DHE, the basic sequence is:

~~~text
Client                                      Server
  |                                           |
  | -------- ClientHello -------------------> |
  |          supported_versions              |
  |          key_share                       |
  |          signature_algorithms             |
  |                                           |
  | <------- ServerHello -------------------- |
  |          selected key_share              |
  |                                           |
  | <======= EncryptedExtensions ============ |
  | <======= [CertificateRequest] =========== |
  | <======= Certificate ==================== |
  | <======= CertificateVerify ============== |
  | <======= Finished ======================== |
  |                                           |
  | -------- [Certificate] ----------------> |
  | -------- [CertificateVerify] ----------> |
  | -------- Finished ---------------------> |
  |                                           |
  | <======= Application Data =============> |
~~~

Messages in brackets appear only when the server requests client authentication and the client has a suitable certificate. The server may send application data after its Finished while awaiting handshake completion from the client, per TLS 1.3 rules.

### 5.1. ClientHello and key_share

TLS 1.3 ClientHello uses the `supported_versions` extension to propose versions and `key_share` to send ephemeral public key shares for one or more supported key exchange groups. The client also sends `signature_algorithms` to list the signature algorithms it can verify.

Sending `key_share` enables the server to usually pick a suitable group without an extra negotiation round trip. If no matching key share is present, the server may send `HelloRetryRequest` to ask the client to send a new ClientHello with the required group or data.

### 5.2. ServerHello

ServerHello selects TLS 1.3, the cipher suite, and corresponding key exchange or PSK data. For a full handshake using (EC)DHE, both sides compute the shared secret from their own ephemeral private key and the other side's key share.

After ServerHello, both sides have enough information to derive handshake traffic keys. Consequently, subsequent handshake messages are protected with encryption and authentication.

### 5.3. EncryptedExtensions

EncryptedExtensions carries extensions selected or responded to by the server that do not belong in ServerHello. Examples may include ALPN info or other extended protocol parameters.

This message is already encrypted in TLS 1.3. That differs from many corresponding handshake messages in TLS 1.2, which were sent prior to ChangeCipherSpec.

### 5.4. CertificateRequest

If the server wants to authenticate the client with a certificate in the current handshake, it sends CertificateRequest. This request lists accepted certificate types or signature algorithms per protocol rules.

### 5.5. Certificate

The server sends Certificate containing the leaf certificate and usually the necessary certificate chain. When certificate authentication is used, the client checks the certificate per PKI: building a path to a trust anchor, verifying signatures, validity period, revocation status per policy, service name, intended usage, and other constraints.

In TLS 1.3, the Certificate message is encrypted using handshake traffic keys. Passive network observers cannot directly read certificate identities from this handshake portion without appropriate decryption keys.

### 5.6. CertificateVerify

After Certificate, the server sends CertificateVerify. This message contains a signature created using the private key corresponding to the public key in the certificate. The signature is computed per TLS 1.3 rules over the handshake transcript along with the prescribed authentication context.

CertificateVerify proves the server controls the private key and binds that proof to the current handshake. If the signature is missing or invalid during certificate-based authentication, the client must reject the handshake.

### 5.7. Finished

The server sends Finished to confirm the transcript and handshake secrets. The client verifies Finished before trusting that the server handshake portion is complete.

If the server requested client authentication, the client proceeds to send Certificate, CertificateVerify when required, and then Finished. The server verifies the client certificate and signature per policy before accepting the client identity.

## 6. How Do Certificate and CertificateVerify Differ?

These two messages are related yet cannot replace each other.

| Message | Content or proof | Purpose |
|---|---|---|
| Certificate | X.509 certificate and optionally certificate chain | Provides public key and CA-attested identity |
| CertificateVerify | Signature using the certificate's private key over the transcript in TLS context | Proves private key control and binds to the current handshake |
| Finished | Authenticator based on handshake traffic secret and transcript | Confirms handshake integrity and that both sides hold the same session secrets |

A certificate can be completely valid while the sender lacks the corresponding private key. In that case, sending Certificate alone does not prove the sender controls the identity recorded in the certificate.

CertificateVerify provides proof of key possession in the session. Finished confirms the cryptographic state of the entire handshake per protocol rules. The three messages fulfill complementary roles.

### Role Differences Between the Two Versions

- In TLS 1.2 with ECDHE/DHE, the server typically uses the signature in ServerKeyExchange to authenticate key exchange parameters; CertificateVerify typically appears on the client side when client certificate authentication requires a signature.
- In TLS 1.3, CertificateVerify is used after Certificate to prove private key control in certificate authentication of the sender, covering both server and client when requested.

Therefore, when analyzing a trace, one should not look for a ServerKeyExchange message in TLS 1.3. Key exchange parameter authentication and transcript authentication are organized under the new structure.

## 7. When Are Handshake Messages Encrypted?

A major difference is when handshake message protection begins.

### TLS 1.2

In a typical full handshake, ClientHello, ServerHello, Certificate, and initial handshake messages are sent before ChangeCipherSpec switches the record protection state. After sending ChangeCipherSpec, Finished and subsequent data are protected by the established session keys.

### TLS 1.3

After ServerHello, handshake traffic keys are derived. Subsequent messages such as EncryptedExtensions, CertificateRequest, Certificate, CertificateVerify, and Finished are encrypted.

This provides better privacy for handshake information, including the server certificate in a standard full handshake. ClientHello and ServerHello still have portions visible on the network; TLS 1.3 does not mean the entire handshake is hidden.

| Message | Typical TLS 1.2 full handshake | Typical TLS 1.3 full handshake |
|---|---|---|
| ClientHello | Unencrypted | Unencrypted in basic handshake |
| ServerHello | Unencrypted | Unencrypted |
| Server Certificate | Typically unencrypted before ChangeCipherSpec | Encrypted after ServerHello |
| Key exchange parameters | ServerKeyExchange typically before ChangeCipherSpec | Key share negotiated in ClientHello/ServerHello |
| CertificateVerify | Depends on placement and role; in client auth sent before ChangeCipherSpec | Encrypted in handshake |
| Finished | Protected with new keys after ChangeCipherSpec | Encrypted with handshake traffic key |
| Application Data | After completing protection state switch | After having application keys; may have early data in 0-RTT resumption |

In TLS 1.3, the server may send application data after its first flight (after server Finished) and before receiving Finished from the client. At that moment, the server lacks assurance of client identity or liveness because ClientHello could be replayed. If the application requires client authentication, process data requiring that identity only after client authentication completes; early-sent data must be restricted according to the risk model. Applications also need to understand precisely when the handshake completes for each endpoint's role.

## 8. Key Exchange and Forward Secrecy

TLS 1.2 supports multiple key exchange methods. Among them, ECDHE and DHE use ephemeral keys to generate a shared secret, whereas RSA key transport uses the server's long-term RSA public key to encrypt the premaster secret.

TLS 1.3 eliminates static RSA key transport and legacy static key exchange methods. Normal full handshakes use (EC)DHE; session resumption handshakes may use PSK, with or without combining an ephemeral Diffie-Hellman key exchange.

### Forward Secrecy

Forward secrecy (FS) is a property that protects the confidentiality of past sessions even if the long-term private key used for authentication is later compromised, provided ephemeral keys were properly generated and deleted.

- TLS 1.2 using ECDHE/DHE can achieve forward secrecy.
- TLS 1.2 using RSA key transport lacks forward secrecy for recorded data under the attack model above.
- TLS 1.3 full handshakes using (EC)DHE provide forward secrecy when properly implemented.
- TLS 1.3 resumption using PSK combined with DHE can maintain forward secrecy for application data under the corresponding model.
- PSK-only resumption does not offer the same guarantees as a fresh ephemeral key exchange; 0-RTT early data has separate protection limits.

Forward secrecy does not replace identity authentication. It protects session confidentiality against future compromise of long-term keys, while certificates and authentication signatures help identify the communicating party.

## 9. Cipher Suites and Algorithm Negotiation

In TLS 1.2, a cipher suite name typically reflects multiple components: key exchange method, authentication mechanism, encryption algorithm, and hash function. For example, an `ECDHE_RSA` suite combines ECDHE key exchange with RSA signature authentication, then uses an encryption mechanism and hash function specified in the suite name.

In TLS 1.3, the cipher suite specifies only the AEAD record protection algorithm and the hash function used in the key schedule. Key exchange groups are negotiated via `supported_groups`/`key_share`; signature algorithms are negotiated via `signature_algorithms`.

Illustrative examples:

| TLS 1.2 | General meaning |
|---|---|
| ECDHE_RSA_WITH_AES_128_GCM_SHA256 | ECDHE key exchange, RSA signature auth, AES-GCM record protection, SHA-256 involved in key derivation |

| TLS 1.3 | General meaning |
|---|---|
| TLS_AES_128_GCM_SHA256 | AES-128-GCM record protection; SHA-256 used in key schedule |

A TLS 1.3 cipher suite name does not indicate whether the certificate uses RSA or ECDSA, nor does it specify the ECDHE group. One must read the corresponding negotiation extensions to know those choices.

TLS 1.3 also removes many legacy algorithms and modes, such as RSA key transport, CBC suites, RC4, and 3DES from the TLS 1.3 cipher suite set. This removal reduces weak options and simplifies protocol structure.

## 10. Certificate-Based Client Authentication

TLS primarily requires the client to authenticate the server. Some environments require mutual authentication (mutual TLS, mTLS), where the server also verifies the client certificate.

### In TLS 1.2

The server sends CertificateRequest in the handshake. The client returns Certificate if a matching certificate exists, performs ClientKeyExchange, and typically sends CertificateVerify to prove private key control. Both sides then complete ChangeCipherSpec and Finished.

The server must check the client certificate path, identity, intended usage, revocation status, and authorization policy. A valid certificate does not automatically mean the subject is allowed to access every resource.

### In TLS 1.3

The server sends an encrypted CertificateRequest after ServerHello. The client sends Certificate and CertificateVerify when needed, then sends Finished. The server verifies the client's certificate and signature before accepting the client identity.

TLS 1.3 can support post-handshake client authentication when properly negotiated and configured. This mechanism allows the server to request client authentication after the main handshake has completed, under TLS 1.3's specific rules.

### Key Usage and Certificate Purpose

When a certificate is used to sign CertificateVerify, the key needs appropriate digital signing rights. If Key Usage is present, the `digitalSignature` bit must satisfy the applicable profile. For legacy TLS 1.2 RSA key transport, a server certificate might need `keyEncipherment`; this requirement does not apply in the same way to TLS 1.3 because TLS 1.3 does not use RSA key transport.

Extended Key Usage also needs to fit the role, such as `serverAuth` or `clientAuth` per the certificate purpose and applicable profile.

## 11. Session Resumption in TLS 1.2 and TLS 1.3

Session resumption helps reduce handshake overhead when both sides already have previously established session state or secrets.

### TLS 1.2

TLS 1.2 can use Session IDs or session tickets. An abbreviated handshake typically skips re-sending the entire certificate chain and full key exchange. Both sides use stored session state to generate new keys or resume per defined mechanisms.

### TLS 1.3

TLS 1.3 uses a Pre-Shared Key (PSK), typically formed from a session ticket issued in a previous session. ClientHello may contain a PSK identity and binder to prove ability to use the PSK. The server selects an appropriate PSK and may combine it with a fresh key share.

Because a resumed handshake may not re-send Certificate, operators must understand ticket lifetime policies, the scope of resumed identities, and handling when the original certificate or account is revoked. Session resumption should not be interpreted as a completely fresh identity authentication.

## 12. TLS 1.3 0-RTT Early Data

TLS 1.3 may allow the client to send early data immediately after ClientHello when resuming a session with PSK and signaling the `early_data` extension in ClientHello. This mechanism is called 0-RTT because application data can be sent before completing the new handshake.

The benefit is reduced latency for suitable requests. However, early data carries replay risk. An attacker can record and re-send early data under certain conditions, depending on anti-replay mechanisms and the server's implementation.

Therefore:

- Permit early data only for operations that can be handled safely if replayed.
- Avoid sending non-idempotent state-changing requests, such as money transfers or creating transactions without deduplication keys.
- Do not send secrets or sensitive data if the protection model does not meet requirements.
- The server needs an appropriate anti-replay policy and must not assume every implementation can eliminate the risk completely.
- Applications must distinguish early data from data sent after the handshake completes.

0-RTT is not a feature of TLS 1.2. Nor is it a new certificate authentication mode; it is a latency optimization mechanism based on a previously established PSK. Because early traffic keys are derived from the PSK prior to fresh ephemeral key exchange, 0-RTT early data does not have forward secrecy like application data protected after a handshake using PSK combined with DHE.

## 13. Renegotiation and Post-Handshake Mechanisms

TLS 1.2 has renegotiation, allowing both sides to perform a new handshake inside an existing connection to renegotiate parameters or request additional authentication. Renegotiation must be protected per safe rules, as the legacy mechanism had risks of exploitation if not properly bound to the prior handshake.

TLS 1.3 removes renegotiation. Instead, the protocol provides dedicated post-handshake mechanisms:

- **Post-handshake authentication:** the server can request a client certificate after the main handshake when protocol conditions and configuration allow.
- **KeyUpdate:** both sides update traffic keys for application data without re-running an entire handshake.
- **NewSessionTicket:** the server issues ticket info to support future session resumption.

These mechanisms have distinct purposes. KeyUpdate does not re-authenticate identity; NewSessionTicket is not a new certificate; post-handshake authentication is not renegotiation under the TLS 1.2 model.

## 14. Version Negotiation and Downgrade Protection

TLS 1.2 and TLS 1.3 use different version negotiation methods. TLS 1.3 uses the `supported_versions` extension in ClientHello to state supported versions. ServerHello identifies the selected version per protocol rules.

TLS 1.3 also includes a downgrade protection mechanism when a server supports the newer version yet must negotiate down to an older version. The server can place a special sentinel value in ServerHello random so TLS 1.3 clients can detect certain abnormal downgrade scenarios.

Clients and servers must:
- Enable TLS versions accepted by the organization.
- Disable legacy versions no longer suitable.
- Not automatically downgrade versions solely to work around connection errors without policy.
- Check `supported_versions` and negotiation outcomes in traces.
- Alert on signs of downgrade or inconsistent version configurations.

One should not infer the TLS version merely from a cipher suite or a `legacy_version` field. Negotiation fields must be read according to each version's rules.

## 15. Certificate Checking: Commonalities and Differences

Whether using TLS 1.2 or TLS 1.3, the recipient still needs to verify certificates according to basic PKI principles:

1. Build an authentication path to an accepted trust anchor.
2. Verify signatures on subordinate certificates.
3. Check `notBefore` and `notAfter` validity periods.
4. Check revocation status per policy.
5. Match the server name or reference identity against SAN per the authentication profile.
6. Check Basic Constraints, Key Usage, EKU, and Name Constraints.
7. Evaluate algorithms, parameters, and key sizes.
8. Check certificate policies and critical extensions.

The difference lies in how the certificate's key is used during the handshake:

- TLS 1.2 with ECDHE/DHE uses the server certificate key to verify the ServerKeyExchange signature.
- TLS 1.2 RSA key transport uses the RSA public key to encrypt the premaster secret in the legacy mechanism.
- TLS 1.3 uses CertificateVerify to prove private key control over the transcript; certificates are not used to encrypt premaster secrets via RSA key transport.

Consequently, appropriate Key Usage and key type configurations depend on version, cipher suite, and certificate role. An old certificate profile should not be reused without re-evaluation when migrating to TLS 1.3.

## 16. Trace Analysis: Identifying Messages by Version

When reading packet captures or handshake logs, first identify the negotiated version and handshake type. Only then interpret the messages.

| Indicator | TLS 1.2 | TLS 1.3 |
|---|---|---|
| ServerHelloDone | Present in traditional-style full handshake | Absent |
| ServerKeyExchange | Present in DHE/ECDHE suites | No separate message |
| ClientKeyExchange | Present in full handshake | Absent |
| ChangeCipherSpec | Used to switch record protection state | Not used for state switching as in TLS 1.2 |
| EncryptedExtensions | Absent | Present |
| Server-side CertificateVerify | Not the corresponding server auth message as in TLS 1.3 | Used to prove private key control |
| CertificateRequest | May appear in handshake | May appear after ServerHello and is encrypted |
| NewSessionTicket | Has TLS 1.2 ticket mechanism | Has TLS 1.3 NewSessionTicket message |
| 0-RTT early data | Absent | May appear in PSK resumption |

TLS 1.3 may use certain values for middlebox compatibility. For example, some implementations send a dummy ChangeCipherSpec (compatibility mode) at specific points. This message does not mean TLS 1.3 is switching encryption state in the TLS 1.2 sense. It must be interpreted in protocol context rather than by message name alone.

## 17. Common Mistakes When Migrating from TLS 1.2 to TLS 1.3

| Mistake | Consequence | Handling |
|---|---|---|
| Expecting ServerKeyExchange in TLS 1.3 | Misreads handshake or treats connection as broken | Use `key_share` and CertificateVerify per TLS 1.3 structure |
| Thinking Certificate alone proves key possession | May accept a sender without private key control | Check CertificateVerify and Finished |
| Treating Finished as a certificate signature | Confuses transcript authentication with identity signature | Distinguish Finished from CertificateVerify |
| Using RSA key transport in TLS 1.3 | Protocol-incompatible configuration | Choose (EC)DHE or PSK per policy |
| Thinking TLS 1.3 cipher suite dictates certificate type | Selects wrong key or authentication algorithm | Inspect `signature_algorithms` and certificates separately |
| Skipping SAN check because CertificateVerify is valid | Authenticates the right key for the wrong service identity | Match reference identity against SAN |
| Treating 0-RTT like fully authenticated post-handshake data | May cause replays or duplicate transaction processing | Restrict early data to replay-safe operations |
| Assuming session resumption always re-sends certificate | Misses PSK/ticket lifecycle policies | Manage tickets and lifetimes per policy |
| Using renegotiation in TLS 1.3 | Incompatible configuration or application | Use appropriate post-handshake mechanisms |
| Assuming TLS 1.3 handshake always hides all metadata | Misjudges privacy | Understand ClientHello/ServerHello and metadata protection limits |

## 18. Version-Specific Handshake Inspection Procedure

An analysis or operational procedure can follow this order:

1. **Identify version:** read negotiation outcome and `supported_versions` extension.
2. **Identify handshake type:** full handshake, resumption, PSK, with or without 0-RTT.
3. **Read ClientHello:** check cipher suites, `key_share`, `supported_groups`, `signature_algorithms`, and relevant extensions.
4. **Read ServerHello:** determine selected version, cipher suite, key share, or PSK.
5. **Identify encryption start point:** for TLS 1.2 at ChangeCipherSpec; for TLS 1.3 after ServerHello for subsequent handshake messages.
6. **Read certificate messages:** determine whether Certificate was sent and which chain was provided.
7. **Verify authentication signature:** TLS 1.2 checks ServerKeyExchange signature when using DHE/ECDHE; TLS 1.3 checks CertificateVerify.
8. **Check identity and path:** verify X.509, SAN, validity, revocation, purpose, and trust anchor.
9. **Check Finished:** confirm transcript and handshake secret state.
10. **Evaluate application data:** determine whether data is sent only post-handshake or includes 0-RTT early data.
11. **Check session policy:** resumption tickets, lifetimes, client authentication, and session termination mechanisms.
12. **Record findings:** log version, suite, key group, signature algorithm, verification outcome, and failure reason if any.

## 19. Testing TLS 1.2 and TLS 1.3 Differences

Testing must cover successful handshakes, failed negotiations, and certificates failing policy.

| Case | Expected result |
|---|---|
| TLS 1.2 with ECDHE and valid server certificate | Verifies ServerKeyExchange signature and certificate path successfully |
| TLS 1.2 with RSA key transport disabled | Does not negotiate RSA key transport suites |
| TLS 1.3 full handshake with suitable `key_share` | Completes handshake and verifies CertificateVerify |
| TLS 1.3 requiring HelloRetryRequest | Client sends follow-up ClientHello as requested |
| TLS 1.3 receives Certificate yet lacks CertificateVerify in cert auth flow | Rejects handshake |
| Certificate with valid CA signature yet wrong SAN | Rejects server identity authentication |
| Expired or revoked certificate | Rejected per policy |
| Server requests client certificate | Client sends matching certificate and proves key control |
| Client certificate wrong purpose | Rejects client authentication |
| TLS 1.3 PSK resumption | Verifies binder and ticket policy |
| TLS 1.3 0-RTT | Processes early data only per anti-replay policy |
| Server supports TLS 1.3 yet connection is abnormally downgraded | Detects and handles per downgrade protection mechanism |
| Client supports only prohibited versions | Does not establish connection |
| TLS 1.3 compatibility ChangeCipherSpec | Not misinterpreted as a TLS 1.2 state switch |

Testing should be run across different devices and library versions to spot configuration discrepancies. Do not rely solely on connection success; confirm the actual version, key group, signature algorithm, and certificate policy used.

## 20. Practice Scenarios

**Scenario 1: Cannot find ServerKeyExchange in TLS 1.3**

An analyst reviewing a TLS 1.3 trace sees ServerHello, EncryptedExtensions, Certificate, CertificateVerify, and Finished, but no ServerKeyExchange. They conclude the server skipped key exchange. Is this conclusion correct?

No. TLS 1.3 has no separate ServerKeyExchange message like TLS 1.2. Key exchange data resides in `key_share` of ClientHello and ServerHello, or the handshake may use PSK.

**Scenario 2: Valid certificate yet invalid CertificateVerify**

The server sends a certificate with a valid path, matching SAN name, and within validity. However, the CertificateVerify signature fails to verify. Should the client proceed?

No. The certificate only binds a public key to an identity. CertificateVerify proves the current server controls the corresponding private key and binds the proof to the handshake. If the signature is invalid, the handshake must be rejected.

**Scenario 3: TLS 1.2 using ECDHE**

In a TLS 1.2 trace, the server sends Certificate and a signed ServerKeyExchange. What must the client check?

The client must verify the certificate path, hostname, validity period, revocation status, and purpose. Then it must verify the ServerKeyExchange signature using the public key in the certificate to ensure the ECDHE parameters belong to the server being authenticated.

**Scenario 4: Does TLS 1.3 leave Certificate unencrypted?**

An operator claims Certificate in TLS 1.3 remains in plaintext because it is an X.509 certificate. Is this accurate?

No, not in a standard TLS 1.3 full handshake. Certificate is sent after ServerHello and protected by handshake traffic keys. ClientHello and ServerHello still have visible portions, yet certificate messages after ServerHello are encrypted.

**Scenario 5: Using 0-RTT for money transfers**

An application wants to send money transfer requests via TLS 1.3 early data to reduce latency. Should this be enabled?

Early data should not be used for operations that can be replayed and cause state changes. If latency optimization is needed, the application must design deduplication keys or wait for the handshake to complete before sending sensitive operations.

**Scenario 6: Client certificate lacks digital signature right**

A server requires mTLS in TLS 1.3. The client sends a certificate where Key Usage is present and does not permit `digitalSignature`. Can it proceed?

Not under authentication profiles using CertificateVerify. The key must be permitted to sign handshake authentication proofs. A certificate with appropriate Key Usage and matching `clientAuth` EKU must be issued per policy.

**Scenario 7: TLS 1.3 cipher suite does not dictate certificate type**

An operator sees `TLS_AES_128_GCM_SHA256` and concludes the server must use an RSA certificate. Is that right?

No. A TLS 1.3 cipher suite specifies AEAD and the hash function for the key schedule. Key type and signature algorithm are negotiated separately through extensions and certificate messages.

**Scenario 8: Session resumption after certificate revocation**

A TLS 1.3 session is resumed via PSK ticket without re-sending Certificate. The server's original certificate was just revoked. Can one assume the resumed session remains valid by default?

One should not assume so by default. Policy must define ticket lifetime, issuance time, expiration, and how the PSK ties to the original identity. If an incident requires blocking the credential immediately, a mechanism to revoke tickets or session state must exist per system design.

## 21. Checklist When Deploying TLS 1.2 and TLS 1.3

Before putting TLS configurations into production, check:

- Are only organization-approved TLS versions enabled?
- Do TLS 1.2 cipher suites prioritize DHE/ECDHE and modern protection algorithms?
- Have RSA key transport and unacceptable legacy suites been removed?
- Does TLS 1.3 configure appropriate `supported_groups` and `key_share`?
- Is `signature_algorithms` compatible with certificates and policy?
- Does the server certificate have the right SAN, suitable `serverAuth` EKU, and valid authentication chain?
- Does the TLS 1.3 server prove key control via CertificateVerify?
- Does the client verify CertificateVerify, Finished, and server identity?
- If using mTLS, does the client certificate have the right EKU and Key Usage?
- Are revocation policies and certificate validity enforced?
- Do session tickets and PSKs have appropriate lifetimes and scope?
- Is 0-RTT restricted to replay-safe operations?
- Have dependencies on renegotiation been disabled or replaced when moving to TLS 1.3?
- Are traces and logs interpreted accurately per protocol version?
- Are downgrade, HelloRetryRequest, resumption, and certificate error cases tested?

## 22. Decision Procedure

When analyzing a TLS handshake or choosing configuration, follow this sequence:

1. **Identify version:** distinguish TLS 1.2 and TLS 1.3 using accurate negotiation info.
2. **Identify handshake type:** full handshake, session resumption, PSK, or 0-RTT.
3. **Read key exchange:** TLS 1.2 may use ServerKeyExchange/ClientKeyExchange; TLS 1.3 uses `key_share` or PSK.
4. **Identify authentication mechanism:** certificate, CertificateVerify, ServerKeyExchange signature, or PSK depending on handshake type.
5. **Verify certificate:** check path, SAN, validity, revocation, Key Usage, EKU, and trust anchor.
6. **Check transcript protection:** verify Finished and related authentication messages.
7. **Evaluate encryption timing:** understand which messages are protected at each stage.
8. **Check session policy:** resumption, tickets, 0-RTT, post-handshake authentication, and KeyUpdate.
9. **Evaluate compatibility:** check allowed key groups, signature algorithms, cipher suites, and versions.
10. **Record decision:** save verification results, negotiated configuration, and rejection reasons if any.

Both TLS 1.2 and TLS 1.3 rely on X.509 certificates to authenticate identity in certificate-based handshakes, yet they organize authentication and key exchange differently. TLS 1.2 includes legacy mechanisms such as RSA key transport and ServerKeyExchange; TLS 1.3 uses `key_share`/PSK, CertificateVerify, and encrypts the handshake earlier. Understanding these differences accurately helps analyze traces, choose suitable certificate profiles, and avoid confusing identity proof, key control, and session cryptographic state confirmation.
