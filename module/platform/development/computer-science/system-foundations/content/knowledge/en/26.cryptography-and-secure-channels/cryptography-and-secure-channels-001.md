# Security Goals: Confidentiality, Integrity, Authentication, and Replay Protection

## 1. Why Does a System Need Security Goals?

Data in a computer system is continuously created, stored, processed, and transmitted over networks. An application may store records on disk, send requests to a server, receive data from another service, and update a database. Throughout this process, data can be eavesdropped on, modified, have its sender spoofed, or have an old message replayed to trigger an unintended action.

**Cryptography** provides algorithms and protocols to protect data against these types of threats. However, a single algorithm rarely solves the entire problem. A system must define its security goals, select appropriate mechanisms, manage keys, and apply those mechanisms properly within a protocol.

This lesson focuses on four common goals:

1. **Confidentiality:** only authorized principals can understand the data.
2. **Integrity:** unauthorized modification of data can be detected.
3. **Authentication:** verifying the identity of a principal or the origin of a message.
4. **Replay protection:** preventing a valid previously recorded message from being resent to repeat an action.

These four goals are related but not synonymous. Encryption can keep data confidential without detecting tampering; an integrity check value can detect modification without proving who sent it; and authenticating the sender does not automatically prevent an old message from being resent.

## 2. The Four Security Goals

| Goal | Question to Answer | Typical Threats | Common Mechanisms |
|---|---|---|---|
| Confidentiality | Can unauthorized parties read the content? | Eavesdropping, stealing data copies | Encryption and key management |
| Integrity | Can data be modified without detection? | Content tampering, parameter alteration, message corruption | MAC, digital signatures, AEAD; hash functions when the hash value is protected |
| Authentication | Who are we communicating with, or where did the data come from? | Server spoofing, sender spoofing, message forgery | Passwords, challenge-response protocols, MAC, digital signatures, digital certificates |
| Replay protection | Can an old request be accepted again? | Recording and re-sending a valid message | Nonce, sequence numbers, timestamps, deduplication store |

A real-world system typically combines multiple mechanisms. For example, a secure network channel may use public-key cryptography to authenticate the server and establish session keys, then use authenticated symmetric encryption to protect each message.

### 2.1. Confidentiality: Limiting Who Can Read Data

Confidentiality means content can only be understood by principals holding the necessary authority or keys. The primary cryptographic mechanism for achieving this goal is **encryption**.

An encryption algorithm takes plaintext and a key to produce ciphertext. Someone without the appropriate key only sees the ciphertext, whereas an authorized party with the key can decrypt it to recover the content.

    Plaintext + encryption key
             |
             v
         Encryption
             |
             v
         Ciphertext
             |
             | stored or transmitted over network
             v
      Recipient with matching key
             |
             v
         Decryption
             |
             v
          Plaintext

There are two common categories of mechanisms:

- **Symmetric encryption:** the sender and receiver use the same secret key or keys derived from the same secret. Algorithms such as AES and ChaCha20 are commonly used to protect large volumes of data due to high efficiency.
- **Public-key cryptography:** uses a mathematically related key pair consisting of a public key and a private key. This mechanism typically supports authentication, digital signatures, or establishing a shared secret; in modern protocols, it is usually not used to directly encrypt an entire large data stream.

In a hybrid protocol, two parties use a public-key mechanism to authenticate or agree on a session secret, then use derived symmetric keys to encrypt data. This combines the ability to establish keys between parties without a pre-shared secret with the performance of symmetric encryption.

**Encryption in transit** protects content along the path between channel endpoints. **Encryption at rest** protects copies of data on a device or storage system when an attacker obtains the storage medium or a copy without the key. The two scenarios carry different risks: disk encryption does not automatically protect data from an application already granted read permission while the system is unlocked.

Encryption also does not hide all information. Packet sizes, transmission timing, network addresses, and communication frequency may remain observable. This is **metadata**; reducing metadata leakage requires additional techniques and dedicated design.

### 2.2. Integrity: Detecting Unauthorized Modification

Integrity ensures the receiver can detect whether data was altered during storage or transmission. Alterations can include flipping a bit, changing an amount, switching a recipient, or injecting extra fields into a message.

A **cryptographic hash function** takes input data of arbitrary length and produces a fixed-length hash value. A good hash function is designed so that it is very hard to find two different inputs with the same hash value, or to find an input matching a given hash value.

For example, a system can compute the hash of a file after downloading it and compare it against a hash published through a trusted channel. If the two values differ, the file has been altered or corrupted. However, if an attacker can replace both the file and the accompanying hash, that comparison proves neither origin nor authenticity.

To resist modification by an adversary, a system must protect the check value with a secret or a private key:

- **Message Authentication Code (MAC):** the sender and receiver share a secret key. The sender computes a code from the message and key; the receiver uses that key to verify it. HMAC is a common MAC construction based on a hash function.
- **Digital signature:** the signer uses a private key to sign data; the receiver uses the corresponding public key to verify it. Signatures can support origin verification and tamper detection, provided the public key is properly bound to the trusted identity.
- **Authenticated encryption:** combines confidentiality protection with integrity/authenticity verification of the ciphertext. AEAD mechanisms such as AES-GCM and ChaCha20-Poly1305 are widely used in modern protocols.

A plain hash value is neither a MAC nor a digital signature. Without a secret key or a signature verified with a trusted key, an attacker can modify the data and recompute the hash value.

### 2.3. Authentication: Verifying Identity and Origin

**Authentication** answers the question “who is the communicating principal?” or “did this message truly come from an authoritative source?”. At least two forms should be distinguished:

- **Entity authentication:** verifying the user, server, or device participating in a communication session.
- **Data-origin authentication:** verifying that a message was created by a principal holding the appropriate key or credentials and has not been altered.

Common authentication methods include:

**Passwords.** A user proves access rights using a registered secret. The server should store password hashes using a dedicated password hashing algorithm with a unique salt per account and a sufficiently high cost configuration, rather than storing plaintext passwords or using an ordinary fast hash function. Password authentication can still be vulnerable to phishing, guessing, or theft.

**Challenge-response.** The verifier sends a fresh challenge value; the entity being authenticated produces a response depending on the challenge and its secret. If the fresh challenge is generated and checked properly, a recorded old response cannot be reused as fresh proof.

**MAC.** The receiver verifies that the message has a valid MAC. This proves the message was created by a party knowing the shared key, though if multiple parties hold the same key, a MAC does not distinguish exactly which party created the message.

**Digital signature.** The receiver verifies the signature using a public key. The signature checks the signed data and that the signer holds the corresponding private key. However, a signature is only bound to a specific identity when there is a trusted mechanism confirming the public key belongs to that identity, such as digital certificates and a Public Key Infrastructure (PKI), or an independent key verification process.

In network communications, a **digital certificate** typically binds a server name or identity to a public key. The client must verify the certificate chain, hostname, validity period, intended usage, and trust status according to policy. Simply receiving a certificate does not mean the server has been authenticated.

Server authentication is also not synonymous with application user authentication. An HTTPS connection can authenticate the right bank server, yet the bank still needs login flows, additional authentication, and authorization to determine which customer is using the service.

### 2.4. Replay Protection: Protecting Message Freshness

A **replay attack** occurs when an attacker records a valid message and resends it at another time. The attacker may not need to decrypt or modify the content. If the system accepts the old message as a new request, the action may be executed repeatedly.

For example, a signed or authenticated money transfer request can remain cryptographically valid. If the server does not check freshness and transaction state, resending the same request can lead to duplicate processing.

Common replay protection mechanisms include:

- **Nonce:** a value used once. The receiver stores or checks used nonces to reject repeated requests. In challenge-response, a fresh nonce helps prove the other party is responding to the current challenge session.
- **Sequence number:** each message carries an incrementing number or per-session counter. The receiver only accepts sequence numbers within the valid range that have not yet been processed.
- **Timestamp:** the message carries a creation time; the receiver only accepts messages within an allowed time window. This approach relies on sufficiently synchronized clocks and usually still requires storing identifiers to deduplicate within the window.
- **Transaction ID and processed state:** the server stores completed or in-flight requests. Upon receiving the same identifier again, the server returns the existing result or refuses to execute it a second time.

One must distinguish an **encryption algorithm's nonce** from **protocol-layer replay protection**. With AEAD, a nonce typically must be unique per key to preserve algorithmic security. Yet resending an old ciphertext verbatim can still pass authentication verification if the receiver lacks state or a sequence number to recognize that the message was previously accepted. Therefore, merely generating a nonce during encryption is not enough to prevent replay.

Replay protection also relates to business logic design. An API can use an idempotency key or unique transaction ID so that the same request retried due to network errors does not create another transaction. This is application-layer deduplication; it complements cryptographic protections at the channel layer.

## 3. How Are Cryptographic Mechanisms Typically Combined?

No single algorithm satisfies every goal. The following table summarizes the roles of key mechanisms:

| Mechanism | Confidentiality | Integrity | Authentication | Replay Protection |
|---|---|---|---|---|
| Plain symmetric encryption | Yes, if the key is kept secret | Not guaranteed on its own | Does not authenticate sender on its own | Does not prevent replay on its own |
| Cryptographic hash | No | Only aids comparison if the hash value is protected | Does not authenticate origin on its own | No |
| MAC / HMAC | No | Yes | Yes, in the sense that the creator knows the shared key | Does not prevent replay on its own |
| Digital signature | No | Yes, for signed data | Yes, if the public key is properly bound to an identity | Does not prevent replay on its own |
| AEAD | Yes | Yes | Authenticates data under the session key | Requires sequence numbers or protocol state |
| Nonce, counter, timestamp | No | Does not protect content on its own | Does not authenticate identity on its own | Can assist when bound to an authenticated message and verified properly |

### 3.1. Authenticated Encryption and Associated Data

AEAD stands for **Authenticated Encryption with Associated Data**. This mechanism takes plaintext, a key, a nonce, and optionally associated data (AAD). The output consists of ciphertext and an authentication tag. The receiver must verify the tag before using the plaintext.

AAD does not have to be encrypted, yet its integrity is protected. For example, a protocol can encrypt the message body while placing the protocol version, message type, or certain header fields into AAD to prevent attackers from modifying those fields.

A critical requirement is **never reusing a nonce in a forbidden manner with the same key**. With AES-GCM, repeating a nonce under the same key can severely degrade both confidentiality and integrity. Protocols must design nonce or counter generation, distribution, and tracking consistently.

AEAD protects a message within the scope of its key and parameters. It does not decide whether a user is authorized to transfer money, does not manage account lifecycles, and does not automatically prevent a valid request from being replayed at the business level.

### 3.2. Key Management Is Foundational

System security depends heavily on how keys are generated, stored, distributed, used, rotated, and revoked. A strong algorithm cannot compensate for a leaked or misused key.

Key principles include:

- Generate keys using an appropriate cryptographic random number generator, never predictable values like birthdates or fixed strings.
- Restrict key access; only components that need a key should be allowed to retrieve or use it.
- Separate keys by purpose and context, avoiding using one key across unrelated functions.
- Maintain rotation and revocation procedures when keys expire, leak, or are no longer trusted.
- Never write secret keys into source code, logs, screenshots, or inappropriate repositories.
- Use vetted protocols and libraries rather than designing your own cryptographic algorithms.

**Key derivation** transforms an input secret into purpose-specific keys. For example, a protocol may use a key derivation function like HKDF to produce send keys, receive keys, and subkeys from a session secret. Separating keys by direction and purpose reduces the risk of misusing the same key across multiple roles.

## 4. Secure Channels: Combining Goals in Network Communication

A **secure channel** is a communication mechanism enabling two endpoints to exchange data with defined security properties. A typical channel must establish identity or trust, generate session keys, protect individual messages, and manage session state.

TLS (Transport Layer Security) is a widely used protocol for protecting connections between clients and servers—for instance, HTTPS uses TLS underneath HTTP. At a high level, a modern TLS session includes these steps:

1. **Parameter negotiation:** both sides agree on a supported version and cipher suite.
2. **Authentication and session secret establishment:** the server may send a certificate and prove possession of the private key; both sides perform key exchange to obtain a shared secret.
3. **Key derivation:** both sides derive session keys from the shared secret and handshake transcript.
4. **Application data protection:** records are encrypted and authenticated using an AEAD mechanism alongside session state.
5. **Session termination:** the protocol manages closure so parties do not misinterpret connection state.

The protection flow can be visualized as follows:

    Client                                      Server
      |                                           |
      |---- negotiation and key exchange -------->|
      |<--- certificate / required proof ---------|
      |                                           |
      |       verify identity,                    |
      |       derive session keys                 |
      |                                           |
      |==== stateful AEAD records ===============>|
      |<=== stateful AEAD records ================|
      |                                           |
      |          close session                    |

In a TLS connection, records are protected using session keys and connection state. The record sequence number is used in generating and verifying authentication data, helping detect duplicated, dropped, or reordered records within the session. This is an example of combining integrity, data authentication, and replay protection at the protocol layer.

TLS 1.3 includes a 0-RTT early data mode to reduce latency during session resumption. 0-RTT data can be replayed under certain deployment models, so servers and applications must restrict which operations are permitted in this mode or apply appropriate replay protections. This illustrates that even a protocol with multiple built-in protections still requires understanding the applicability conditions of each mode.

### 4.1. Which Segment Does a Secure Channel Protect?

TLS typically protects data between two TLS termination endpoints. If a connection passes through a proxy or load balancer that terminates TLS, data can be decrypted at that point and re-encrypted on the next hop. Thus, it is essential to identify who the actual endpoints of each channel are.

When TLS terminates at an application server, it does not automatically protect data after the application decrypts it, data in memory, screenshots, logs, or database copies. Additional defense layers such as authorization, encryption at rest, log controls, and endpoint security remain necessary.

Similarly, a channel that authenticates a server does not automatically authenticate end users. Applications usually need separate user authentication and per-resource authorization checks.

## 5. End-to-End Example: Protecting a Money Transfer Request Over an API

Suppose a banking app sends a request to transfer funds from account A to account B. A request might contain session identity, amount, destination account, and a transaction ID. The system must address all four goals:

| Goal | How It Applies in This Scenario |
|---|---|
| Confidentiality | Use a TLS channel so network observers cannot read the request and response contents. |
| Integrity | Use the channel's AEAD protection to detect in-transit data tampering; the server also validates business rules and field validity. |
| Authentication | The app verifies the right server; the server authenticates the user or app session before processing the transaction. |
| Replay protection | Use a unique transaction ID, processed state, or idempotency key so retried requests do not create a second transaction; the channel also checks record ordering. |

A workflow may proceed as follows:

1. The application establishes a TLS connection and verifies the server certificate.
2. The user logs in; the server verifies credentials and creates a session or issues request authentication credentials.
3. The application sends the transfer request over the protected channel with a unique transaction ID.
4. The server authenticates the session, checks permissions, validates input data, and checks whether the transaction ID has already been processed.
5. The server records the transaction using a consistency-preserving mechanism and returns the result bound to the transaction ID.
6. If the application loses connectivity and resends the same request, the server recognizes the already-processed ID and returns the appropriate result instead of creating a new transaction.

TLS protects the message over the transport hop, yet whether the transfer is valid still belongs to server business logic. A message with a valid signature or authentication tag does not prove that the balance is sufficient, that the user owns the account, or that the transaction complies with bank policy.

## 6. Common Misconceptions

**“If data is encrypted, it definitely cannot be modified.”** Plain encryption only targets confidentiality. A MAC, digital signature, or AEAD is required to detect tampering under the corresponding threat model.

**“Having a hash means having integrity and authentication.”** A hash uses no key. If an attacker can replace both data and hash, the check can still pass. Authenticating the origin requires a MAC, signature, or a trusted channel protecting the hash value.

**“Having a digital signature means the recipient knows the signer's identity for sure.”** A signature verifies possession of the corresponding private key. Identity is only confirmed when there is appropriate trust in how the public key is bound to that person or organization.

**“An authenticated message cannot be replayed.”** An old message can still carry a valid MAC or signature. The receiver needs to check nonces, sequence numbers, timestamps, or transaction state to detect resending.

**“An encryption nonce automatically prevents all replays.”** A nonce helps the algorithm operate securely per its requirements; the receiver still needs protocol state to reject an old message resent verbatim.

**“HTTPS protects all application data.”** HTTPS protects the transport hop between two TLS endpoints. Decrypted data, stored data, access permissions, and other network hops require separate protection.

**“Authentication means authorization.”** Authentication identifies the principal; authorization decides what that principal is allowed to do. A valid user may still lack permission to access a specific account or action.

## 7. Evaluating a Security Design

When reviewing a system, ask questions for each goal:

- **Confidentiality:** what data needs to stay secret, for how long, and from whom? How are keys stored and distributed?
- **Integrity:** which fields need protection? Do verification mechanisms cover headers, associated data, and session context?
- **Authentication:** do we need to authenticate servers, users, devices, or data sources? Is the binding between keys and identities trustworthy?
- **Replay protection:** which messages can cause side effects if delivered twice? What nonce, counter, timestamp, or transaction ID does the system use to detect duplicates?
- **Key management:** how are keys generated, authorized, rotated, and revoked? Are any keys shared too broadly or logged?
- **Protection boundary:** from which point to which point is data protected? Are there proxies, intermediaries, or backups outside that boundary?

Security goals can increase computational cost, latency, and operational complexity. Message encryption and authentication consume CPU; certificate verification and session setup incur handshake overhead; replay tracking requires storing state and synchronizing across servers. In distributed systems, multiple servers must agree on how to check transaction IDs and session state to prevent one request from being processed twice on two different nodes.

Good design clearly defines the threat model and required protection level, uses vetted protocols, enforces disciplined key management, and tests failure paths such as dropped connections, request retries, server failovers, or certificate revocation.

## 8. Connection to Computer Systems Foundations

The four security goals connect directly to other computer systems topics:

- **Binary representation and digital logic:** cryptographic data is ultimately represented as bits; algorithms operate on bit, block, and finite-field arithmetic operations.
- **CPU and memory:** encryption, hashing, and signature verification consume CPU cycles and memory, and sometimes leverage processor cryptographic acceleration instructions.
- **Operating systems and processes:** the OS controls access permissions to keys, process memory, files, devices, and network interfaces.
- **Computer networking:** secure channel protocols protect messages as they traverse untrusted networks.
- **Storage:** encrypting data at rest, verifying backup integrity, and managing recovery keys.
- **Virtualization and containers:** multiple workloads may share a kernel, host, and secret store; permission configurations, namespace isolation, and secret management affect key exposure scope.
- **Distributed systems:** service-to-service authentication, replay protection, duplicate request handling, and state synchronization are prerequisites for reliable transactions.

When analyzing an incident, identify whether data was leaked, altered, spoofed, or replayed; then determine which mechanism is responsible for protecting data at the appropriate layer. This analysis distinguishes algorithm bugs, protocol flaws, key management errors, and application logic defects.
