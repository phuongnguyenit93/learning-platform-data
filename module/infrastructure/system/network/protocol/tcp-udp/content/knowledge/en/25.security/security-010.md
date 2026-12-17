# Application-Layer Message Authentication and Authorization

TCP and UDP transport data between endpoints, yet merely receiving bytes or datagrams does not prove who the sender is, whether they are authorized to perform an operation, or whether the content remained unmodified. Applications must authenticate identity or message origin, verify integrity when needed, prevent replay, and enforce access control before executing actions.

**Authentication** answers "who is sending this request?" or "was this message created by a party holding valid credentials?". **Authorization** answers "is this principal allowed to perform this action on this specific resource in the current context?". The two steps are related but do not replace each other.

TCP can provide a reliable ordered channel; TLS can protect channel confidentiality, integrity, and peer authentication. UDP sends independent datagrams, so applications often must actively handle authentication, anti-spoofing, duplicates, reordering, and replay. Regardless of whether TCP or UDP is used, access rights must still be enforced at the application layer per operation.

## 1. How Authentication Differs from Authorization

A secure system must distinguish at least three questions:

- **Authentication:** Is the credential valid and which principal does it belong to?
- **Message integrity/origin authentication:** Was the content modified, and was it created by the party holding the corresponding key/credential?
- **Authorization:** Is that principal permitted to perform this action on this resource?

For example, a client has logged into a service successfully. Logging in only establishes the principal as user A. It does not automatically permit user A to read every record, modify every setting, or access another tenant's data.

| Scenario | Authentication | Authorization |
|---|---|---|
| API receives a valid access token | Token is valid and identifies the subject | Does the subject hold the scope/role required for the endpoint? |
| UDP telemetry has a valid HMAC | Datagram was created by a party with the shared key | Is that device allowed to submit this telemetry type for this tenant? |
| TLS mutual authentication connection | Client certificate is verified | Which operations is that certificate identity allowed to invoke? |
| User logs in successfully | User identity is verified | Does the user have permission to edit the requested resource? |

Do not collapse these steps into one condition like "connected implies permitted." Connectivity is merely part of the communication context.

## 2. Identity, Principal, and Credential

A **Principal** is an entity on which the system bases security decisions, such as a user, service account, IoT device, process, or workload. A **Credential** is proof used to authenticate a principal:

- Password or passkey.
- Access token or certificate.
- API key.
- Secret key used for HMAC.
- Private key used for digital signing.
- Session state established via a secure protocol.

An IP address or UDP source port is not a credential. NAT, proxies, DHCP, VPNs, and spoofing can cause observed addresses to differ from true identity. An IP allowlist can act as an extra policy layer, but should not be the sole proof of user or device identity.

Applications must map verified credentials to a stable principal. Authorization decisions then rely on that principal rather than trusting an arbitrary `user_id` or `tenant_id` field inside the payload.

## 3. Transport-Layer vs. Application-Layer Authentication

TLS can authenticate the server via certificates. With mutual TLS (mTLS), the client also presents a certificate for server verification. However, a valid certificate only identifies the peer under trust policy; the application still needs to map certificate identity to a principal and check permissions.

~~~text
Client ===== TLS session ===== Server
        protects transport channel

Application:
  1. Verify TLS peer / certificate
  2. Map peer to principal
  3. Authenticate request or token if protocol requires
  4. Check permissions on resource and action
  5. Execute business logic
~~~

TLS protects data within a single TLS connection. If TLS terminates at a reverse proxy and the proxy opens a new TLS connection to the backend, there are two TLS sessions and two authentication domains. The backend must explicitly trust the proxy by configuration; if end-user identity is needed, the proxy must pass verified info via a trusted mechanism and the backend must accept it only from authorized proxies.

With UDP, DTLS can provide datagram protection under an analogous security model, or a protocol such as QUIC running over UDP can provide built-in TLS 1.3 security. If building a custom UDP protocol, do not design custom cryptographic algorithms; use vetted libraries and protocols.

## 4. Message Integrity and Origin Authentication

A checksum or unkeyed hash can detect some random data corruption, yet does not prove who created the message. An attacker can alter the payload and recompute the hash.

Common mechanisms:

| Mechanism | Content Confidentiality | Tamper Detection | Origin Authentication |
|---|---|---|---|
| Unkeyed hash, e.g., SHA-256 | No | Detectable if hash is separately protected | No |
| HMAC with shared secret | No | Yes | Yes, for parties holding the shared secret |
| Digital signature | Not encrypted by itself | Yes | Yes, if public key is authenticated |
| AEAD | Yes | Yes | Authenticated via session symmetric key |
| TLS/DTLS | Yes | Yes | Peer authenticated per certificate/PSK config |

HMAC uses the same secret key to create and verify a message authentication code. Any party holding the key can produce valid tags; thus HMAC does not provide non-repudiation among parties sharing the key.

Digital signatures use a private key to sign and a public key to verify. This fits when multiple parties must verify messages without having permission to create signatures. Trusting the public key still requires PKI, certificate pinning, or trustworthy key distribution.

AEAD (Authenticated Encryption with Associated Data) combines encryption and authentication. It protects ciphertext alongside associated data; an invalid tag must cause the application to reject the message. Nonces/IVs must obey the algorithm's uniqueness requirements per key.

## 5. HMAC for Application Messages

HMAC fits well when sender and receiver share management of a secret key. The sender computes the tag over a canonicalized byte representation; the receiver recomputes the tag with the matching key and compares in constant time.

An authenticated message might include:

~~~text
protocol_version
key_id
message_type
sender_id
tenant_id
sequence_number
timestamp
payload_length
payload
~~~

The HMAC tag should cover all fields affecting message semantics or routing. If only the payload is signed while omitting `message_type`, `tenant_id`, or `sequence_number`, an attacker can shift a valid payload into a different context.

### Example Checking HMAC Using Standard Libraries

The following Python example illustrates computing and verifying HMAC-SHA-256. This demonstrates tag checking; in real systems, keys must be provisioned and stored securely, message encoding must be precisely specified, and replay protection must be added.

~~~python
import hashlib
import hmac

def make_tag(secret: bytes, canonical_message: bytes) -> bytes:
    return hmac.new(secret, canonical_message, hashlib.sha256).digest()

def verify_tag(
    secret: bytes,
    canonical_message: bytes,
    received_tag: bytes,
) -> bool:
    expected = make_tag(secret, canonical_message)
    return hmac.compare_digest(expected, received_tag)
~~~

Do not use standard string or byte equality operators when the library provides a suitable constant-time comparison function. Never roll your own HMAC or hash primitive. Tags must have a well-defined length and encoding; never accept arbitrarily truncated tags.

HMAC authenticates that a message was produced by a party holding the shared secret, yet does not encrypt the payload. If sensitive contents require confidentiality, use TLS/DTLS or suitable AEAD.

## 6. Canonicalizing Messages Before Signing or MACing

Both parties must compute the tag over the exact same byte sequence. If one side signs JSON serialized with field order A, B, and the other parses and re-serializes as B, A, the tag can mismatch despite identical logical data.

The protocol must define **canonical encoding**:

- Fixed field ordering.
- Byte order and integer width rules.
- String and Unicode representation rules.
- Distinguishing null, empty string, and missing fields.
- Escaping and whitespace rules.
- Concatenation rules avoiding boundary ambiguity.
- Protocol version and message type.

Do not naively concatenate strings like `user + action + resource` without separators or length prefixes. For instance, `AB + C` and `A + BC` produce the same byte sequence. Use structured encoding or length prefixes per field.

Illustrative canonical representation example:

~~~text
version=1
message_type=telemetry
sender_id=device-42
sequence=1058
timestamp=1780000000
payload_length=12
payload=<12 bytes>
~~~

The actual representation must be a deterministic binary/byte format, not dependent on screen printing. Both sides should have test vectors verifying identical inputs yield identical byte sequences and tags.

## 7. Anti-Replay: Valid Messages Can Still Be Resent

A valid HMAC or signature does not prove a message was just created. An attacker can record a valid message and resend it later. If the message means "unlock door," "transfer funds," or "reset state," replay can cause repeated side effects.

A **replay attack** resends a previously observed valid message or token. Freshness must be bound into the protocol, with sufficient state retained to detect duplicates.

Common approaches:

- Single-use nonces stored in a replay cache for their validity window.
- Monotonically increasing sequence numbers per sender/session/key, rejecting already-seen or out-of-window values.
- Timestamps paired with an allowed time window, usually combined with nonces or sequence numbers.
- Challenge-response proving the sender is answering a fresh challenge.
- Tokens with short expirations, audiences, and nonces where protocol-supported.

Timestamps alone do not eliminate replay. A message remains valid throughout the acceptance window; an attacker can replay it repeatedly during that interval unless the receiver stores nonce or sequence state.

## 8. Sequence Numbers and Replay Windows for UDP

UDP does not guarantee ordering and can lose or duplicate datagrams. If a protocol needs anti-replay, each sender or security association can use sequence numbers:

1. Sender increments the sequence number for each message.
2. Sender includes the sequence number in the MAC/signed/authenticated data.
3. Receiver verifies the tag before accepting content.
4. Receiver verifies the sequence number has not been used and lies within the replay window.
5. Receiver atomically updates the anti-replay window.
6. Receiver discards duplicate or overly old datagrams.

~~~text
Example 8-sequence replay window:

Received:  100  101  103  104
Unseen:    102  105  106  107

Packet 103 resent -> reject (duplicate)
Packet 99         -> reject (too old)
Packet 105        -> acceptable if tag is valid
~~~

Because UDP can reorder packets, the receiver need not accept only sequence numbers higher than the maximum seen so far. A sliding window allows slightly delayed packets within the window. Window size must balance realistic reordering against replay risk.

Sequence state must be scoped to the specific principal, key, or session. Never share one counter across all senders. During key rotation, define sequence initialization and overlap periods between old/new keys to prevent accepting stale packets.

## 9. Authentication on TCP Streams

TCP guarantees byte order within a connection, yet the application still needs to determine message boundaries. If the application authenticates individual messages, the MAC or signature must cover the complete frame per defined framing.

Do not authenticate individual `recv()` chunks independently, because a chunk may hold a partial header, partial payload, or multiple concatenated frames. The parser must:

1. Read a complete frame per length-prefix/delimiter rules.
2. Authenticate header and payload with the chosen mechanism.
3. Check sequence/request ID and freshness if required.
4. Map credential to principal.
5. Check permissions on action/resource.
6. Only then execute side effects.

TLS normally provides record integrity on the connection. However, if messages are queued, forwarded via brokers, or written to disk for processing elsewhere, applications may need message-level signatures/MACs to preserve authentication across those boundaries.

## 10. Authentication on UDP Datagrams

Each UDP datagram is an independent unit. If using application-layer HMAC or AEAD, each datagram must carry enough metadata for the receiver to identify:

- Key ID or security association.
- Sender/principal ID protected by the tag.
- Message type and protocol version.
- Sequence number or nonce.
- Timestamp/expiration if used.
- Payload and authentication tag.

Source IP and source port can guide response routing or rate limiting, but are not authenticated identities. UDP source addresses can be spoofed on certain paths; NAT can also rewrite tuples.

Datagrams must be dropped if the tag fails, key is invalid, sequence is replayed, version is unsupported, or length is invalid. Do not process payloads before verifying the tag if parsing can trigger side effects or consume significant resources.

For large payloads, avoid designs forcing IP fragmentation of a datagram. Losing one fragment renders the whole datagram unusable. Keep messages compact, cap sizes, and consider DTLS/QUIC or standardized security protocols for complex needs.

## 11. TLS, DTLS, QUIC, and Application-Layer MAC

| Mechanism | Transport | Primary Protection | Notes |
|---|---|---|---|
| TLS | Typically TCP | Confidentiality, integrity, peer auth per config | Protects a single stream connection |
| DTLS | Datagram transport, typically UDP | Datagram protection, peer auth, and anti-replay per config | Handles loss and reordering suited to datagrams |
| QUIC | UDP | Integrated TLS 1.3, streams, reliability, and packet protection | Apps use QUIC APIs rather than building transport |
| Application-layer HMAC | TCP or UDP | Integrity and auth of parties with shared key | Does not encrypt payload |
| Application-layer digital signature | TCP or UDP | Public-key origin auth and integrity | Suits independent verification, higher cost |

Choose mechanisms based on requirements. If TLS/DTLS/QUIC already satisfies channel authentication and protection, avoid adding unnecessary custom crypto. If message verification is needed after traversing multiple systems, message-level signatures or MACs may be required.

Never assemble encryption, hashes, and nonces into a bespoke protocol. Use evaluated libraries, profiles, and protocols; misconfiguration can undermine guarantees that individual primitives possess.

## 12. Tokens: Verify Before Trusting Claims

APIs commonly use bearer tokens to identify principals. Anyone possessing the token can use it within its granted scope and lifetime, so tokens must be protected like credentials.

When using signed or MAC-protected JWTs, the server must verify:

- Signature/MAC using the configured algorithm for a trusted issuer.
- Correct issuer (`iss`).
- Audience (`aud`) includes the current service.
- Expiration (`exp`) has not passed and `nbf` is active if present.
- Subject (`sub`) maps to the proper principal.
- Scopes/roles/claims were issued by a trusted source and match policy.
- Key ID (`kid`) is used only to look up keys in a trusted key set.

Never merely decode a JWT payload and trust its claims. Decoding does not equal signature verification. Never accept arbitrary algorithms self-declared by the token; servers must enforce an algorithm allowlist and issuer configuration.

API keys typically identify integrating applications or clients rather than necessarily identifying end users. Do not share one API key across all tenants when separate authorization and auditing are required.

## 13. Authorization: Checking Principal, Action, and Resource

After authentication, the application must evaluate permissions against at least three elements:

- **Principal:** Who is requesting?
- **Action:** What do they want to do, e.g., read, update, delete, publish?
- **Resource:** Which object, belonging to which tenant or owner?

Context can add tenant, resource state, time, network zone, device, risk level, or session state.

A simple decision flow:

~~~text
authorize(principal, action, resource, context):
    if principal is not active:
        DENY
    if resource does not belong to an allowed tenant:
        DENY
    if policy does not permit action on resource:
        DENY
    if context conditions are not met:
        DENY
    ALLOW
~~~

This is an illustrative model. In real deployments, policies must be managed centrally or follow consistent rules, avoiding divergent role interpretations per endpoint.

### RBAC and ABAC

| Model | Decision Based On | Example |
|---|---|---|
| RBAC | Roles assigned to principal | Operator role is allowed to view device status |
| ABAC | Attributes of principal, resource, action, and context | Employees read only records in their own unit during work hours |

RBAC is straightforward to manage for stable permission groups. ABAC is more flexible when permissions depend on owner, tenant, data classification, or context. Systems can combine both.

## 14. Check Permissions Per Resource, Not Just Per Endpoint

An endpoint may allow any logged-in user to call `GET /documents/{id}`, yet that does not mean everyone can read every document. The server must verify the document belongs to the user/tenant or is shared with the current principal.

Example:

~~~text
Request:
  principal = user-17
  action = document.read
  resource = document-900

Policy:
  document-900.tenant_id == user-17.tenant_id
  AND user-17 has document.read

Result:
  ALLOW if all conditions hold
  DENY if any mandatory condition fails
~~~

Never trust `tenant_id`, `owner_id`, or `role` sent by the client in body/query without reconciling against the authenticated identity and server-side data. A common bug is checking only that a user is logged in while forgetting object-level permission checks, causing IDOR/BOLA vulnerabilities.

All sensitive operations must enforce authorization on the server, even if the client UI hides buttons or routes. Client-side checks improve UX only; they are not security boundaries.

## 15. Deny by Default and Least Privilege

Policies should be **deny by default**: absent an explicit allow rule, deny. Permissions should follow **least privilege**: each principal holds only the minimum permissions required for its task.

Practices:

- Separate read, write, admin, and operational roles.
- Restrict API tokens by scope, tenant, service, and lifetime.
- Never grant admin rights merely because a service needs to read telemetry.
- Avoid wildcard resources without clear justification and controls.
- Revoke credentials when devices or personnel leave the system.
- Audit sensitive operations.
- Re-evaluate permissions when resources or ownership change.

Authorization should be enforced close to execution, within the same transaction or with mechanisms ensuring state does not change between check and write (TOCTOU).

## 16. Device Authentication and Telemetry Over UDP

A device sending telemetry via UDP can use a dedicated shared key. Each datagram carries sender ID, sequence number, timestamp, payload, and HMAC. The server:

1. Checks datagram length and version.
2. Looks up the key by key ID in a trusted key store.
3. Recomputes HMAC over the canonical message.
4. Compares tags using constant-time comparison.
5. Checks sequence/nonce to prevent replay.
6. Maps key to device principal.
7. Verifies the device is allowed to send that telemetry type for the target tenant.
8. Enforces rate/size limits before storing data.

~~~mermaid
flowchart TD
    A["Receive UDP datagram"] --> B["Check length/version"]
    B --> C["Look up key by key ID"]
    C --> D["Verify HMAC/AEAD tag"]
    D -->|Invalid| X["Drop and record safe metric"]
    D -->|Valid| E["Check nonce/sequence replay"]
    E -->|Replay| X
    E -->|Fresh| F["Map credential to device principal"]
    F --> G["Authorize device, tenant, message type"]
    G -->|Deny| X
    G -->|Allow| H["Validate payload and process"]
~~~

Do not provision one shared key across all devices if per-device revocation is needed. Individual keys per device or small groups limit blast radius if one device's key leaks.

## 17. Preventing UDP Spoofing and Reflection

UDP has no default handshake. A server can receive datagrams from a spoofed source address and send larger replies to a victim, enabling reflection/amplification.

Measures:

- Never send large responses before verifying source or completing an appropriate challenge.
- Cap response size for unauthenticated requests.
- Use MAC-protected challenge cookies bound to address/nonce when appropriate.
- Apply multi-dimensional rate limits: source, principal, key, and global service.
- Never trust source IP as identity.
- Use network ingress filtering to curb spoofing where possible.
- Avoid public UDP endpoints returning large payloads for small unauthenticated requests.

Challenge cookies must use standard cryptographic mechanisms, carry expirations, and bind to necessary fields. Never use weak random numbers or unauthenticated cookies.

## 18. Key Management and Credential Lifecycle

Every HMAC, AEAD, signed token, or mTLS mechanism depends on key management:

- Generate keys with a cryptographically secure random generator.
- Store secrets in a secret manager/KMS or suitable secure vault.
- Restrict key read access by service and environment.
- Never commit secrets to source code, logs, images, or public configs.
- Use key IDs to support rotation and identify which key to verify against.
- Plan short overlap windows between old and new keys when zero-downtime rotation is needed.
- Revoke compromised keys and deactivate decommissioned credentials.
- Never reuse the same key across different protocols or purposes.

Key rotation needs clear sequence/replay state rules. If the receiver accepts both old and new keys during an overlap period, bound the duration strictly and never leave old keys active indefinitely.

## 19. Handling Authentication and Authorization Errors

If authentication fails, never process the request as an authenticated principal. If authorization fails, never execute side effects.

| Error | Desired Behavior |
|---|---|
| Missing or invalid credential | Reject; never fabricate a placeholder principal |
| Invalid HMAC/signature | Drop or return a generic protocol error; do not process payload |
| Expired token/wrong audience | Reject and require valid credentials |
| Reused nonce/sequence | Reject replay |
| Unauthorized principal | Deny; do not leak out-of-scope data |
| Unknown key ID | Reject; do not trial arbitrary keys |
| Policy service error or timeout | Fail closed for sensitive operations |

For UDP, returning error replies to every bad datagram can cause amplification or leak information. Many systems should silently drop unauthenticated packets and increment aggregate metrics only. For TCP/HTTP, return suitable status codes without revealing details like "user exists but password is wrong" or internal policy rules.

## 20. Pre-Authentication and Post-Authentication Rate Limiting

Cryptographic verification and payload parsing consume CPU/memory. Systems must cap pre-authentication requests against DoS while enforcing per-principal quotas post-authentication.

Limiting layers can include:

- Packet/connection limits at the network edge.
- Byte and unauthenticated request limits.
- Parsing cost limits and credential attempt caps.
- Limits by API key, device, user, tenant, or service.
- Limits by operation type and resource.
- Global system limits to protect backends.

Do not rate limit solely by source IP: many users can share NAT, and one source can rotate IPs. Combine source addresses, authenticated principals, and global limits.

## 21. Auditing and Security Logging

Audit logs answer who did what, to which resource, when, and with what outcome. Record:

- Authenticated principal and credential type/key ID (never log secrets).
- Action and resource identifier.
- Tenant or security domain.
- Allow/deny outcome and standardized policy reason code.
- Request/correlation ID.
- Timestamp, observed source, and handling service.
- Credential rotation/revocation events.

Never log access tokens, passwords, HMAC secrets, private keys, or sensitive payloads. Logs must be tamper-protected, access-restricted, and subject to appropriate retention.

For UDP, do not emit verbose logs for every invalid packet when floods are possible. Use counters, sampling, and rate-limited events to preserve visibility without turning logging into a DoS vector.

## 22. Testing Authentication and Authorization

Tests must cover both allow and deny paths:

1. Valid credential and valid permissions.
2. Invalid, missing, expired, or revoked credential.
3. Single-bit flipped HMAC or invalid signature.
4. Message type, tenant, or resource tampered after signing.
5. Replay with identical nonce/sequence.
6. Out-of-order UDP datagrams still within the replay window.
7. Duplicate or overly stale UDP datagrams.
8. Valid principal lacking permission on the target object.
9. Valid token with wrong issuer or audience.
10. Policy service unavailable.
11. Key rotation during overlap and after old-key expiration.
12. Rate limits under floods of unauthenticated packets.

Negative-path testing is just as critical as happy-path testing. A system that only proves valid requests succeed has not proven invalid requests are properly rejected.

## 23. Real-World Scenarios

### TCP API Over TLS

A client establishes TLS with an API gateway. The gateway verifies the token, maps the subject to a user principal, and checks scopes. When the request asks to read a document, the backend further checks that the document belongs to the tenant or is shared with the user. Successful TLS does not replace per-document authorization.

### UDP Telemetry from Many Devices

Each device holds a unique key and an incrementing sequence number. The server verifies the HMAC, drops replayed packets, and then checks whether the device is permitted to send metrics for the registered tenant. Source IP is used only for routing/rate limiting, never as sole identity.

### TCP Proxy Terminating TLS

A client authenticates TLS to a reverse proxy. The proxy forwards requests to the backend over a separate TLS session. The backend trusts client identity forwarded by the proxy only when the connection comes from an authenticated proxy and forwarding headers are overwritten per policy. Otherwise, clients can spoof forwarding headers.

### User with Valid Token Alters Object ID

A token successfully authenticates user A. User A swaps `document_id` in the request to read user B's document. If the server checks only the token without checking ownership/tenant, the system suffers an object-level authorization flaw. Resource permissions must be enforced after authenticating the principal.

### Replayed UDP Request

A control command with a valid HMAC is recorded and replayed. If the server checks only the HMAC, the command executes again. Add sequence numbers or nonces with receiver-side replay state, and execute operations only after freshness checks pass.

## 24. Common Misconceptions

- **An established TCP connection means the client is authenticated:** Incorrect. The TCP handshake does not authenticate application identity.
- **A valid TLS certificate means the principal has admin rights:** Incorrect. Certificate identity must be mapped and authorized separately.
- **A SHA-256 hash alone authenticates the sender:** Incorrect. Anyone can recompute the hash without a secret or private key.
- **HMAC encrypts the payload:** Incorrect. HMAC provides authentication and integrity, not content confidentiality.
- **A valid HMAC prevents replay:** Incorrect. Nonces, sequences, stateful timestamps, or freshness mechanisms are required.
- **UDP source IP is device identity:** Incorrect. Addresses can be spoofed or altered by NAT.
- **Decoding a JWT makes its claims usable:** Incorrect. Verify signatures/MACs, issuer, audience, expiration, and policy.
- **Holding a role grants access to every object:** Incorrect. Check permissions on the specific resource and tenant/owner.
- **If the client hides a button, the server needs no permission check:** Incorrect. Authorization must be enforced on the server.
- **One shared API key works for all devices:** Incorrect when per-device revocation and auditing are required.
- **Every auth error should return detailed diagnostics:** Incorrect. Overly verbose errors leak info or enable amplification.
- **TCP retransmission equals business retry:** Incorrect. TCP retransmission recovers bytes within a connection; application retries can re-execute side effects.

## 25. Takeaways

- Authentication identifies the principal; message authentication verifies origin/integrity; authorization decides what the principal may do on a resource.
- TCP handshakes do not authenticate applications. TLS/mTLS secures channels and authenticates peers per config, yet does not replace authorization policies.
- Unkeyed hashes do not authenticate origins; HMAC uses shared secrets; digital signatures use private/public keys; AEAD combines encryption and authentication.
- HMAC does not encrypt payloads and does not inherently stop replay. Use constant-time comparisons and canonical message encoding.
- Canonical encoding must fix ordering, byte order, lengths, version, type, and field representation.
- TCP parsers must authenticate complete frames; never treat individual `recv()` chunks as messages.
- UDP requires per-datagram authentication and handling of spoofing, duplicates, reordering, loss, and replay per requirements.
- Nonces, sequence numbers, replay caches, or sliding windows prevent replay; timestamps alone are insufficient in many cases.
- TLS, DTLS, and QUIC are standardized choices; never design custom cryptography or security protocols.
- Tokens require signature/MAC, issuer, audience, expiry, subject, and scope checks before trusting claims.
- Authorization must check principal, action, resource, and tenant/owner server-side; enforce deny by default and least privilege.
- Key management requires secure random generation, safe storage, key IDs, rotation, and revocation.
- Rate limit both pre- and post-authentication; audit logs must never record secrets or tokens.
- Test valid requests, bad credentials, replays, cross-tenant access, and policy failures.

When building TCP or UDP protocols, explicitly define which credentials establish a principal, which messages are protected, how replay is prevented, and which policy authorizes actions on resources. Execute business logic only after server-side authentication and authorization succeed. This separation prevents confusing a packet arriving at a machine, a peer holding valid credentials, and a principal genuinely permitted to perform an action.
