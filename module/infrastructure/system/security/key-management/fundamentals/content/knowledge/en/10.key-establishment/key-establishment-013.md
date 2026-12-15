# Replay in Key Establishment: Preventing Replay Attacks When Establishing Session Keys

> **Chapter:** Key establishment  
> **Topic:** Replay in key establishment  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — managing the key lifecycle from generation, provisioning, storage, usage, rotation through revocation and destruction; connecting symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing.

## 1. Why can a valid handshake from yesterday be dangerous today?

Imagine **Billing Service** needs to establish a session key to exchange data with **Ledger Service**. Both sides exchange handshake data and create keys for encryption and authentication.

An attacker can eavesdrop on the network and save copies of packets. They need not know private keys, DEKs, or session keys. If the server only verifies an old signature over a fixed sentence "I am Billing Service," the attacker can replay that message to pretend to handshake again.

~~~text
Old session:
    Client -> Server: identity, valid signature over fixed message
    Server -> Client: authentication succeeded

New session triggered by attacker:
    Attacker -> Server: exact same old identity and signature
    Server            : may accept erroneously if freshness is unchecked
~~~

A **replay attack** is re-sending a previous message or message sequence so the receiver processes it as a fresh request. Notably, replayed messages can remain **intact with valid signatures/MACs**.

**Key establishment** spans key agreement, key transport, and KEM-based mechanisms; its goal is giving authorized parties keying material for a session or purpose. **Anti-replay** must be designed at the **protocol and session-state level**, not solely within core cryptographic primitives.

### Objectives

After this lesson, you should be able to:

1. Understand differences among **integrity, authentication, freshness, key confirmation**, and anti-replay.
2. Describe replay vectors in authenticated ECDH, key transport, KEM, and TLS 1.3.
3. Explain the roles of client/server nonces, challenges, ephemeral keys, transcript binding, identity binding, HKDF, and Finished MACs.
4. Distinguish **handshake replay** from **application ciphertext/HTTP request replay**.
5. Understand why TLS 1.3 **0-RTT early data** demands dedicated anti-replay consideration.
6. Read and test a Java 17 example using X25519, Ed25519, and HMAC/HKDF.
7. Connect anti-replay to key management, KMS/HSM, IAM, rotation, and auditing.

---

## 2. Distinguishing security guarantees in a handshake

| Property | Question answered | Common techniques | What is NOT yet guaranteed |
|---|---|---|---|
| **Integrity** | Will altered message bytes be detected? | Digital signatures, MACs, AEAD tags | Intact old messages can still be re-sent |
| **Entity authentication** | Is the peer verified to match expected identity? | Certificates, signatures, MACs, workload identity | Proof might not be fresh |
| **Freshness** | Was the proof truly generated for the current session? | Fresh challenge/nonce, session context | Business authorization not yet determined |
| **Liveness** | Is the peer actively participating right now? | Session-bound challenge–response | Does not mean authorized for all actions |
| **Key agreement** | Do both sides share identical derived keying material? | (EC)DH, KEM, and KDF | Might not know true peer identity |
| **Key confirmation** | Can the peer prove it holds the right session key? | Finished MAC / authenticated record | Does not replace business anti-replay |
| **Authorization** | Does the peer have permission to call the API or access data? | IAM, ABAC/RBAC, application policy | Does not automatically stop request replay |

A valid signature proves only that a message was signed by a party able to use the matching signing key, under algorithm assumptions and a trusted public key. **You cannot leap from `Signature.verify = true` to "this is a fresh session."**

### 2.1. Freshness, liveness, and anti-replay are not identical

- **Freshness**: evidence bound to an element generated for the current session, such as a nonce freshly issued by the verifier.
- **Liveness**: proof that the other side is participating now rather than presenting a stored recording.
- **Anti-replay**: the receiver enforces policies rejecting re-processing of already-received proofs/records or already-executed actions.

Depending on the protocol, good freshness usually helps block handshake replay, yet you must also examine **server state, session lifecycle, and application side effects**.

### 2.2. Never rely on signing a static phrase

Weak design:

~~~text
Sig = Sign(clientPrivateKey, "I am client-A")
Server: Verify(clientPublicKey, "I am client-A", Sig)
~~~

An attacker can replay the signature verbatim.

Saner design:

~~~text
Server generates fresh serverNonce.
Client signs:
    protocolVersion || roles || clientId || serverId ||
    clientNonce || serverNonce || ephemeralPublicKeys || suite
Server verifies signature and checks serverNonce matches pending session.
~~~

Merely adding a **nonce** field is not enough; nonces must actually be generated, validated, and consumed by strict rules.

---

## 3. At which steps does replay occur?

### 3.1. Replaying ClientHello

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Attacker
    participant S as Server
    C->>S: ClientHello (Nc, ephemeral public key)
    Note over A: Records ClientHello
    Note over S: Old session ends
    A->>S: Replays same ClientHello
    S-->>A: May respond or allocate temporary state
~~~

**Distinction needed:** replaying ClientHello does not mean completing authentication. In a handshake with a fresh server challenge/ephemeral key and proper Finished verification, an attacker normally cannot complete the client's proof from an old recording alone.

However, a replayed initial message can still cause **CPU load, memory allocation, certificate lookups, or HSM operations**, creating DoS/resource exhaustion risks. Servers may need load limits, timeouts, retry cookies, or protocol-supported mitigations.

### 3.2. Replaying an old client signature/MAC

If the server fails to bind proofs to the current challenge, an old signature/MAC may be accepted. A typical countermeasure requires the client to sign **both the fresh server nonce** and the session transcript.

~~~text
T_old contains serverNonce = Ns_old.
T_new contains serverNonce = Ns_new.

Sig_old = Sign(SK_client, T_old)
Verify(PK_client, T_new, Sig_old) = false (if T_new differs and algorithm is sound)
~~~

The verifier must never read a nonce out of the client's message and treat it as the challenge it issued. It must compare against the **pending nonce stored in trusted state**.

### 3.3. Replaying an entire old handshake

If a VM/pod restores a snapshot and accidentally reuses a **server nonce, ephemeral private key, or session state**, replay can become far more severe. Preserving state and recovering safely are part of anti-replay.

### 3.4. Key transport: replaying an encrypted DEK

~~~text
Sender:
    DEK = CSPRNG()
    wrappedDEK = RSA-OAEP(recipientPublicKey, DEK)

Attacker:
    records wrappedDEK
    re-sends wrappedDEK to recipient
~~~

RSA-OAEP protects DEK confidentiality in transit. It **keeps no "already received" state**. The recipient can unwrap the same DEK as long as it holds the corresponding private key.

Severity depends on protocol: it could cause duplicate file processing, or worse, accepting an old DEK as a fresh session key. Bind sender/recipient, operation ID, nonce, version, and permissions; track processed state where required by business logic.

### 3.5. KEM: replaying an encapsulation ciphertext

A KEM has the conceptual interface:

~~~text
(encapsulationCiphertext, sharedSecret) = Encapsulate(pkRecipient)
sharedSecret2 = Decapsulate(skRecipient, encapsulationCiphertext)
~~~

Given the same encapsulation ciphertext and matching recipient key, the **KEM primitive itself cannot tell which decapsulate call is the first**. Protocol-level key establishment must add freshness, authentication, KDF context, key confirmation, and replay policies.

### 3.6. Replaying post-handshake ciphertexts

An AEAD tag on a valid record can still verify validly when an attacker re-sends that exact record. Replay **requires no fresh encryption**.

Therefore:

- **Never repeating an AES-GCM nonce under the same DEK when encrypting** protects encryption safety.
- **Never accepting an already-processed record again** is a rule of the decrypt/protocol/application state.

Both rules matter, yet they are **different**.

---

## 4. Replay and related protocol flaws

| Flaw type | Characteristic | Why related |
|---|---|---|
| **Replay** | Re-sending old messages/transcripts | Proof can be intact yet not fresh |
| **Reflection** | Reflecting challenges/responses backward | Protocol lacks role/direction separation |
| **MITM** | Interposing, swapping key shares or context | ECDH alone does not authenticate peer |
| **Unknown key-share** | Two sides disagree on peer identity despite sharing a secret | Missing identity binding |
| **Downgrade** | Forcing negotiation to weak version/suite | Missing authenticated suite negotiation |
| **Rollback** | Restoring old version, counter, or state | Can re-accept consumed proofs |
| **Relay** | Forwarding fresh messages in real time | Freshness does not stop all relaying |
| **Key compromise** | Authentication or session secret exposed | Cannot be solved solely with nonces |

Never lump all of these under one "replay" label. Different root causes require **different preventions**.

---

## 5. Principles for preventing replay in key establishment

### 5.1. Nonces from both sides

A mutual handshake pattern includes:

- **Nc:** fresh random client nonce.
- **Ns:** fresh server nonce; client must prove it observed Ns.
- **ec / es:** client/server ephemeral public keys.
- **clientId/serverId:** identifiers mapped to trust registries/certificates.
- **suite:** negotiated algorithms and version.

A client nonce alone **is insufficient across all models**, especially if a stateless server forgets seen nonces. A server challenge generated upon receiving ClientHello strengthens proof that the client participates in a genuinely fresh session.

### 5.2. Unambiguous transcript encoding

A conceptual transcript:

~~~text
protocolId
protocolVersion
clientRole, clientIdentity
serverRole, serverIdentity
algorithmSuite
clientNonce, serverNonce
clientEphemeralPublicKey, serverEphemeralPublicKey
keyPurpose, audience
~~~

Bytes must be encoded exactly per standard or **length-prefixed** format. Never concatenate raw strings, because distinct pairs of fields can yield identical combined bytes.

**Signatures/MACs authenticate the transcript**, not just a few optional fields. If the transcript omits server identity or suite, attackers can exploit misbinding/downgrade in certain protocols.

### 5.3. Separating roles and directions

When computing HMAC/Finished or deriving traffic keys, use distinct labels:

~~~text
client-auth/v1
server-auth/v1
client-finished/v1
server-finished/v1
traffic/client-to-server
traffic/server-to-client
~~~

If both sides use identical proof formats and keys for both roles, weak protocols can suffer **reflection**. Domain separation stops valid messages from being misused in another role.

### 5.4. Binding the transcript into the KDF

X25519 or KEM produces a shared secret. Working keys must be derived through an explicit key schedule:

~~~text
sharedSecret = X25519(...) or KEM shared secret
transcriptHash = SHA-256(canonicalTranscript)
PRK = HKDF-Extract(salt/context, sharedSecret)
clientFinishedKey = HKDF-Expand(PRK, "client-finished" || transcriptHash)
serverFinishedKey = HKDF-Expand(PRK, "server-finished" || transcriptHash)
~~~

**HKDF does not authenticate identity on its own**. The transcript must be bound into authentication proofs; a properly labeled KDF separates sessions and purposes.

### 5.5. Key confirmation

Both sides can confirm holding matching session keys:

~~~text
FinishedC = HMAC(clientFinishedKey, transcriptHash)
FinishedS = HMAC(serverFinishedKey, transcriptHash)
~~~

The server accepts **FinishedC** computed over the current transcript under the client-direction key. The client verifies **FinishedS** for the server direction. This proves the peer can use the matching session secret under sound protocol assumptions.

### 5.6. Consumed state and replay caches

Upon completing or accepting a proof:

- Lock the identity/session/nonce pair or transcript hash into a **used-proof registry** if required by design.
- Use **atomic insert**, never separate check-exists and insert.
- Set a TTL/window tied to the proof's acceptance lifetime.
- Across multiple pods, share consistent state as needed.
- Protect state across restarts, restores, and failovers.

An in-process RAM replay cache **is insufficient** for a multi-pod cluster. Stale caches rolled back can also re-accept old proofs.

---

## 6. Conceptual anti-replay handshake diagram

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    Note over C: Generate Nc, X25519 ephemeral C
    C->>S: ClientHello(Nc, epkC, clientId, suite)
    Note over S: Generate Ns, X25519 ephemeral S
    Note over S: T = context + IDs + roles + suite + Nc + Ns + epkC + epkS
    Note over S: SignS = Sign(skS, T)
    S->>C: ServerHello(Ns, epkS, SignS)
    Note over C: Verify SignS via S's trusted public key
    Note over C: X25519 -> sharedSecret, HKDF -> finished keys
    Note over C: SignC = Sign(skC, T)
    C->>S: SignC, FinishedC
    Note over S: Verify SignC, derive secret, Verify FinishedC
    Note over S: Check session nonce/state and permissions
    S->>C: FinishedS
    Note over C: Verify FinishedS; mark session ready
~~~

In this diagram, signatures bind an identity's private signing key to the transcript, while **Finished** binds the peer to the derived shared secret for the **exact session**.

**Warning:** this is a teaching diagram, not a custom protocol recommended for deployment. Real protocols need standardized message formats, state machines, invalid-public-key handling, timeouts, certificate validation, downgrade protection, key erasure, and security proofs. Prefer TLS 1.3/mTLS or vetted standardized key establishment protocols.

---

## 7. Java 17: X25519, Ed25519, HKDF, and rejecting an old Finished

The snippet below is an **in-JVM single-process demo**. It demonstrates the principles:

1. Client and server have externally trusted Ed25519 signing identities (generated locally in demo).
2. Each session generates fresh **Nc/Ns and two ephemeral X25519 pairs**.
3. Both sides verify Ed25519 signatures over a transcript containing identities/roles.
4. Both compute the X25519 secret and run HKDF-Extract/Expand to derive direction-separated Finished keys.
5. An old Finished tag is compared against the new session's expected proof and rejected.
6. A single-process registry marks processed session IDs.

In reality, components run on separate machines holding only their own private keys. This snippet has **no transport, PKI, authorization, persistence, or production key lifecycle**.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.Signature;
import java.util.Arrays;
import java.util.Base64;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

import javax.crypto.KeyAgreement;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ReplayHandshakeDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final String CLIENT_ID = "billing-service";
    private static final String SERVER_ID = "ledger-service";

    private record SessionProof(byte[] finished, byte[] transcriptHash) {
        private SessionProof {
            finished = finished.clone();
            transcriptHash = transcriptHash.clone();
        }
        @Override public byte[] finished() { return finished.clone(); }
        @Override public byte[] transcriptHash() {
            return transcriptHash.clone();
        }
    }

    private static final class ReplayRegistry {
        // Demo: single-process only; no TTL or clustering.
        private final Set<String> accepted = ConcurrentHashMap.newKeySet();

        boolean accept(byte[] sessionId) {
            String id = Base64.getUrlEncoder()
                    .withoutPadding().encodeToString(sessionId);
            return accepted.add(id);
        }
    }

    private ReplayHandshakeDemo() {}

    static KeyPair newKeys(String algorithm)
            throws GeneralSecurityException {
        return KeyPairGenerator.getInstance(algorithm).generateKeyPair();
    }

    static byte[] newNonce() {
        byte[] b = new byte[16];
        RNG.nextBytes(b);
        return b;
    }

    static void put(DataOutputStream out, byte[] field)
            throws IOException {
        out.writeInt(field.length);
        out.write(field);
    }

    static void put(DataOutputStream out, String field)
            throws IOException {
        put(out, field.getBytes(StandardCharsets.UTF_8));
    }

    static byte[] transcript(
            byte[] nc, byte[] ns,
            PublicKey clientEphemeral, PublicKey serverEphemeral)
            throws IOException {
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(b);
        put(out, "key-establishment/X25519-Ed25519/v1");
        put(out, "role/client");
        put(out, CLIENT_ID);
        put(out, "role/server");
        put(out, SERVER_ID);
        put(out, "suite/X25519+Ed25519+HKDF-SHA256");
        put(out, nc);
        put(out, ns);
        put(out, clientEphemeral.getEncoded());
        put(out, serverEphemeral.getEncoded());
        out.flush();
        return b.toByteArray();
    }

    static byte[] sign(PrivateKey key, byte[] message)
            throws GeneralSecurityException {
        Signature s = Signature.getInstance("Ed25519");
        s.initSign(key);
        s.update(message);
        return s.sign();
    }

    static boolean verify(
            PublicKey trustedKey, byte[] message, byte[] sig)
            throws GeneralSecurityException {
        Signature s = Signature.getInstance("Ed25519");
        s.initVerify(trustedKey);
        s.update(message);
        return s.verify(sig);
    }

    static byte[] x25519(PrivateKey own, PublicKey peer)
            throws GeneralSecurityException {
        KeyAgreement ka = KeyAgreement.getInstance("X25519");
        ka.init(own);
        ka.doPhase(peer, true);
        return ka.generateSecret();
    }

    static byte[] sha256(byte[] data)
            throws GeneralSecurityException {
        return MessageDigest.getInstance("SHA-256").digest(data);
    }

    static byte[] hmac(byte[] key, byte[] data)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        return mac.doFinal(data);
    }

    // Single HKDF-Expand block: 32-byte output, HMAC-SHA-256.
    static byte[] deriveFinishedKey(
            byte[] shared, byte[] tHash, String role)
            throws GeneralSecurityException, IOException {
        byte[] prk = hmac(tHash, shared); // HKDF-Extract
        try {
            ByteArrayOutputStream b = new ByteArrayOutputStream();
            DataOutputStream out = new DataOutputStream(b);
            put(out, "finished-key/v1");
            put(out, role);
            put(out, tHash);
            out.flush();

            byte[] info = b.toByteArray();
            byte[] expandInput = Arrays.copyOf(info, info.length + 1);
            expandInput[expandInput.length - 1] = (byte) 1;
            return hmac(prk, expandInput); // HKDF-Expand, L=32
        } finally {
            Arrays.fill(prk, (byte) 0);
        }
    }

    static byte[] makeFinished(
            byte[] key, byte[] tHash, String role)
            throws GeneralSecurityException, IOException {
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(b);
        put(out, "finished-proof/v1");
        put(out, role);
        put(out, tHash);
        out.flush();
        return hmac(key, b.toByteArray());
    }

    static SessionProof handshake(
            KeyPair clientIdentity,
            KeyPair serverIdentity,
            byte[] oldFinishedToReplay)
            throws GeneralSecurityException, IOException {

        byte[] nc = newNonce();
        byte[] ns = newNonce();
        KeyPair ce = newKeys("X25519");
        KeyPair se = newKeys("X25519");

        byte[] t = transcript(nc, ns, ce.getPublic(), se.getPublic());

        // Public keys verified from simulated trusted registry.
        byte[] sSig = sign(serverIdentity.getPrivate(), t);
        if (!verify(serverIdentity.getPublic(), t, sSig)) {
            throw new GeneralSecurityException("Invalid server signature");
        }

        byte[] cSig = sign(clientIdentity.getPrivate(), t);
        if (!verify(clientIdentity.getPublic(), t, cSig)) {
            throw new GeneralSecurityException("Invalid client signature");
        }

        byte[] secretC = x25519(ce.getPrivate(), se.getPublic());
        byte[] secretS = x25519(se.getPrivate(), ce.getPublic());

        byte[] keyC = null;
        byte[] keySForC = null;
        byte[] keyS = null;
        byte[] keyCForS = null;

        try {
            byte[] tHash = sha256(t);
            keyC = deriveFinishedKey(secretC, tHash, "client");
            keySForC = deriveFinishedKey(secretS, tHash, "client");
            keyS = deriveFinishedKey(secretS, tHash, "server");
            keyCForS = deriveFinishedKey(secretC, tHash, "server");

            byte[] finishedC = makeFinished(keyC, tHash, "client");
            byte[] expectedC =
                    makeFinished(keySForC, tHash, "client");

            if (!MessageDigest.isEqual(finishedC, expectedC)) {
                throw new GeneralSecurityException(
                        "Client key confirmation failed");
            }

            if (oldFinishedToReplay != null) {
                System.out.println("Old Finished accepted in new session: "
                        + MessageDigest.isEqual(
                                oldFinishedToReplay, expectedC));
            }

            byte[] finishedS = makeFinished(keyS, tHash, "server");
            byte[] expectedS =
                    makeFinished(keyCForS, tHash, "server");
            if (!MessageDigest.isEqual(finishedS, expectedS)) {
                throw new GeneralSecurityException(
                        "Server key confirmation failed");
            }

            System.out.println(
                    "Signatures and mutual Finished verified");
            return new SessionProof(finishedC, tHash);
        } finally {
            Arrays.fill(secretC, (byte) 0);
            Arrays.fill(secretS, (byte) 0);
            if (keyC != null) Arrays.fill(keyC, (byte) 0);
            if (keySForC != null) Arrays.fill(keySForC, (byte) 0);
            if (keyS != null) Arrays.fill(keyS, (byte) 0);
            if (keyCForS != null) Arrays.fill(keyCForS, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        KeyPair client = newKeys("Ed25519");
        KeyPair server = newKeys("Ed25519");

        SessionProof oldSession = handshake(client, server, null);
        SessionProof newSession =
                handshake(client, server, oldSession.finished());

        ReplayRegistry registry = new ReplayRegistry();
        System.out.println("First accepted: "
                + registry.accept(oldSession.transcriptHash()));
        System.out.println("Same session replay accepted: "
                + registry.accept(oldSession.transcriptHash()));
        System.out.println("New session accepted: "
                + registry.accept(newSession.transcriptHash()));
    }
}
~~~

### 7.1. Expected output

~~~text
Signatures and mutual Finished verified
Old Finished accepted in new session: false
Signatures and mutual Finished verified
First accepted: true
Same session replay accepted: false
New session accepted: true
~~~

This is **expected output**, not a claim the code was compiled/run on every JVM. Test against your target JDK/provider.

**Explanation:**

- Each session creates fresh nonces and ephemeral X25519 keys, so transcript hashes and derived Finished keys differ.
- Client/server sign the session's transcript, not a static phrase.
- The Finished tag from the prior session mismatches the new session's confirmation key.
- `ReplayRegistry` demonstrates an **atomic single-claim** check on transcript hash in one process.

### 7.2. Limitations and production requirements

- The demo holds both sides' private keys inside one JVM; real protocols separate processes and run certificate/trust validation.
- It omits full invalid-public-key handling, all-zero X25519 secret edge cases, certificate revocation, downgrades, PSK, or KEM.
- It lacks a network protocol/state machine/timeouts, so **never use this example to invent a handshake**.
- It lacks a cross-pod shared replay store, TTL, persistence, crash recovery, or anti-rollback.
- It lacks traffic encryption and authorization; Finished keys **must never be used directly as AES-GCM DEKs**.
- It lacks KMS/HSM permission management, auditing, or resource exhaustion protection.
- Clearing arrays via `Arrays.fill` is best effort; providers may keep copies elsewhere.
- `CLIENT_ID`/`SERVER_ID` are constants for demo; real systems must verify public keys bind to the right principal/tenant.

In real products, prefer **TLS 1.3/mTLS or a standardized authenticated key establishment protocol** with vetted libraries rather than copying demo code into a production protocol.

---

## 8. TLS 1.3: Handshake anti-replay and 0-RTT limits

### 8.1. Standard TLS 1.3 handshake

TLS 1.3 binds its key schedule and Finished messages to the handshake transcript. Key shares, version, algorithms, and authentication messages are protected per protocol design; a Finished from another session cannot be reused arbitrarily for a new session.

Yet do not conclude from that:

- **Every old ClientHello** is dropped at byte one (an attacker can still send them to generate load).
- **Every application operation** over TLS is automatically idempotent.
- Any valid client certificate may call every API.
- Using TLS stops a legitimate client from sending a duplicate payment command.

TLS handles **channel security and handshake properties**; applications must still check principal/permissions/actions and business state.

### 8.2. Why is TLS 1.3 0-RTT a notable exception?

When using session resumption, TLS 1.3 can allow **early data (0-RTT)** before completing the handshake normally. Early data carries **replay risk**, and TLS's anti-replay mechanisms do not give the same absolute guarantee as an application recording an already-processed operation.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Attacker
    participant S as Server
    Note over C: Holds valid resumption PSK/ticket
    C->>S: ClientHello and 0-RTT POST /capture
    Note over A: Records early data
    Note over S: May process early per policy
    A->>S: Replays ClientHello and early data
    Note over S: Without app anti-replay, may execute twice
~~~

**Application recommendations:**

- Never permit 0-RTT for fund transfers, charges, transaction creation, or cancellations with side effects unless full replay defenses exist.
- Prefer permitting early data only for read-only/side-effect-free requests per policy; even reads need quota, logging, and cache-impact consideration.
- Use the TLS stack's official anti-replay mechanism and analyze multi-node limits.
- For side-effecting actions, enforce **idempotency keys** and **server-side** transaction state checks.

Completed TLS 1.3 does not make an HTTP POST execute-once, since legitimate clients may retry or systems may retry on lost responses.

---

## 9. KEM, HPKE, ECDH, and key transport: replay differences

| Mechanism | Where can replay happen? | Additional controls |
|---|---|---|
| **Unauthenticated ECDH** | Attacker reuses public keys or MITM; no identity trust | Authenticated transcript, identity/role binding, key confirmation |
| **Authenticated ephemeral ECDH** | Old ClientHello, stale proof if state/nonces fail, application data replay | Fresh challenge, transcript signature, Finished, sequence |
| **RSA-OAEP key transport** | Old encrypted DEK can be re-sent | Sender auth, recipient binding, operation ID, processed policy |
| **KEM-based exchange** | Old encapsulation ciphertext can be decapsulated again | Fresh context/KDF, peer auth, replay state |
| **HPKE** | Valid ciphertext/message can be reused per application protocol | Proper mode, operation/state, and replay defense outside primitive |
| **TLS 1.3 0-RTT** | Early data in resumption carries replay risk | TLS anti-replay measures plus idempotency checks |

### 9.1. Forward secrecy does not mean anti-replay

**Forward secrecy** in authenticated ephemeral protocols protects historical session key confidentiality under a specific long-term key compromise model. It **does not automatically reject every old packet**.

A forward-secret protocol can still suffer request replay if sequence/operation state is missing. Conversely, a key-transport system with a strong replay cache does not gain forward secrecy for historical ciphertexts.

### 9.2. Nonces serve different layers

- **Handshake nonce:** provides freshness/session binding.
- **AES-GCM IV/nonce:** must never repeat under the same key when encrypting.
- **Request nonce:** tracks processed requests alongside TTL/replay caches.
- **Business operation ID:** preserves business semantics across retries or duplicate deliveries.

Never substitute one mechanism for another simply because both are called "nonce" or "ID."

---

## 10. Timestamps, sequence numbers, replay caches, and idempotency

| Measure | Core role | Common pitfall |
|---|---|---|
| Server challenge | Proves response belongs to fresh session | Server forgets pending challenge |
| Random nonce | Distinguishes events, avoids accidental collisions | Sender-chosen only and replayed infinitely |
| Timestamp | Bounds acceptance window | Replay still succeeds within window |
| Sequence number | Checks record order/receipt | Counter resets on restart/rollback |
| Replay cache | Marks processed proof/session/request | Per-pod cache or non-atomic check-then-insert |
| Idempotency ledger | Prevents duplicate side effects | Stores ID without binding principal and payload |
| Key version | Selects right key across lifecycle | Assuming changing key ID proves proof freshness |

### 10.1. A replay window for datagrams

~~~text
Session S, Client -> Server direction
Highest received sequence = 105
Allowed window [42..105]

seq=105: already received -> reject duplicate
seq=104: not yet received -> may accept late-arriving packet
seq=20 : too old -> reject
seq=106: new -> update highest and bitmap
~~~

In protocols supporting out-of-order packets, a replay window may need a bitmap/sliding window isolated by session, direction, and key. Protect state across failovers. Never blindly apply a datagram model onto TLS/TCP record layers, as standards already define their own mechanisms.

### 10.2. Replay caches must be atomic

Flawed design:

~~~text
if (!store.exists(sessionId)) {
    processHandshake();
    store.put(sessionId);
}
~~~

Two concurrent pods can both see "not present" and both execute.

Sounder design:

~~~text
accepted = atomicPutIfAbsent(principal + sessionId, TTL)
if (!accepted) rejectReplay()
else continueAccordingToStateMachine()
~~~

Timing of **claiming** also matters. Never let an attacker pre-claim valid nonces/challenges using unauthenticated messages; verify required proofs and apply DoS controls before marking state.

### 10.3. Idempotency is an application responsibility

A validly signed payment request inside a valid TLS session can still arrive twice from network retries. Applications must maintain:

~~~text
(principal, operationId) -> payloadDigest, status, result
~~~

If the same operation ID and matching payload arrive again, return the stored result. If the same ID arrives with a different payload, treat as a conflict. Synchronize side effects and claim IDs via suitable transactions/state machines so crashes never hang or duplicate processing.

---

## 11. Role of KMS/HSM and the key lifecycle

KMS/HSM protect **private signing keys, KEKs** and can generate DEKs; however, they **do not know which handshake is fresh** or which application requests were already processed.

~~~mermaid
flowchart TD
    App["Application handshake"] --> Auth["Identity/role validation"]
    Auth --> KMS["KMS/HSM Sign or Decrypt per policy"]
    KMS --> Proof["Authorized signature or keying material"]
    Proof --> T["Transcript and key confirmation"]
    T --> State["Session/replay state"]
    State --> Gate["Business authorization"]
    Gate --> Data["AEAD/DEK and transaction"]
    KMS --> Audit["Audit key operations"]
~~~

### 11.1. Controls across the lifecycle

| Stage | Replay risk | Requirement |
|---|---|---|
| **Key generation** | Weak RNG repeats nonces/ephemeral keys | Trusted CSPRNG/HSM; never clone state |
| **Provisioning** | Wrong key-to-identity mapping | PKI/trust registry, IAM, and purpose-scoped permissions |
| **Session setup** | Accepting old proofs | Fresh challenge, transcript, Finished, state |
| **Usage** | Replaying ciphertexts/requests post-handshake | Sequences, nonce tracking, idempotency |
| **Rotation** | Old key version still accepts old proofs | Validity policy, proof expiry, key versioning |
| **Revocation** | Old sessions/traffic keys remain alive | Session invalidation, cache TTLs, revocation policy |
| **Destruction** | Snapshots/backups restore consumed state | Anti-rollback and recovery planning |

### 11.2. Is disabling a KMS key enough to stop replay?

No. Disabling a long-term signing key can leave **already-established sessions** holding traffic keys and transmitting until closed per policy. If raw private keys leaked, an attacker can keep signing outside KMS.

Incident response must cover **credential/key rotation, session revocation, replay caches, application tokens, IAM, and auditing**.

### 11.3. DEKs/KEKs and envelope encryption belong to a different layer

In envelope encryption:

~~~text
KMS KEK -> wrap/unwrap DEK
DEK     -> AES-GCM encrypts data
Handshake traffic key -> protects data on session channel
~~~

These keys have **distinct purposes and lifecycles**. Never use a storage DEK as a traffic key or Finished key; never conclude rewrapping a DEK prevents TLS or HTTP session replay.

If an attacker restores an old wrapped DEK/ciphertext snapshot, the **AEAD tag can still validate**. Record rollback protection requires trusted versions or checkpoints outside the replaceable storage zone.

---

## 12. Common implementation pitfalls

| Mistake | Consequence | Prevention |
|---|---|---|
| Signing a static message without challenge | Old signature can be replayed | Sign transcript containing session nonces |
| Including only client nonce in proof | Stateless server may accept old proofs | Server challenge or used-nonce state |
| Omitting identities and roles | UKS/reflection/peer confusion | Authenticate full transcript |
| Omitting algorithms/version | Enables downgrade opportunities | Signed negotiation and allowlist |
| Omitting ephemeral key shares | Key substitution/MITM | Include key shares in transcript |
| Not separating bidirectional Finished keys | Reflection/cross-protocol confusion | HKDF domain separation |
| Verifying only signature, skipping required key confirmation | Fails to prove peer knows right shared secret | Per-session Finished MAC |
| Using timestamps alone | Replay succeeds within acceptance window | Nonce replay cache/idempotency |
| Relying on AES-GCM IV against replay | Old records still decrypt validly | Sequence/used-ID ledger |
| Per-pod in-memory replay cache | Replay succeeds via a different pod | Shared atomic store or equivalent design |
| Clearing cache on restart without epoch/version | Old messages can be re-accepted | Persistence and anti-rollback |
| Reusing ephemeral private keys after VM snapshot | Risk of repeating shared secrets/nonces | Reseed, fresh state, per standards |
| Fetching public key from untrusted packet | Attacker self-signs and self-verifies | PKI/trust registry |
| Overly broad HSM signing permissions | Attacker compromises workload to mint fresh valid proofs | IAM, approvals, and auditing |
| Enabling 0-RTT for payment POST | Early data requests can be replayed | Disable 0-RTT or application anti-replay |
| Neglecting concurrent idempotency | Two parallel requests both execute business logic | Transactions/conditional claims |
| Rotating signing key while accepting non-expiring proofs | Replay window remains open | Expiry, nonce state, versioning, revocation |

---

## 13. Case study: Payment Service calling Ledger Service

### 13.1. Context

An enterprise runs multiple Java 17 pods. **Payment Service** initiates **Capture** and **Refund** operations; **Ledger Service** posts ledger entries. Both use TLS 1.3/mTLS and KMS/HSM to protect signing keys, KEKs, and data DEKs.

Requirements:

- Only workloads with authorized certificates/identities complete handshakes.
- Old transcripts/Finished tags must never establish new sessions.
- A **Capture** command produces side effects at most once even if the client retries.
- Anti-replay must survive pod restarts, load balancing, and failovers.
- Auditing exists without exposing session secrets or DEKs.

### 13.2. Layered design

**Connection layer:** standard TLS 1.3/mTLS; verify chain/service name/workload identity; apply strict 0-RTT policy.

**Application layer:** map mTLS identity to principal and per-tenant/merchant/operation permissions.

**Idempotency layer:** maintain **`(principal, operationId, payloadDigest, status, result)`** via transactions or conditional writes. Return conflict for identical ID with differing payload.

**Data layer:** AES-GCM with properly managed DEKs; KMS-protected wrapped DEKs; separated data read permissions and audits.

**Operations layer:** metrics for handshake/Finished failures, replay attempts, stale proofs, duplicate operations; monitor KMS and rotate/revoke events.

~~~mermaid
sequenceDiagram
    participant P as Payment
    participant L as Ledger
    participant DB as Operation Store
    participant K as KMS
    P->>L: mTLS/TLS 1.3 + Capture(opId, data)
    Note over L: Verify principal, tenant, and authorization
    L->>DB: Atomic claim principal + opId + payload hash
    alt Already processed same payload
        DB-->>L: Stored result
        L-->>P: Return idempotent result
    else Same ID, different payload
        DB-->>L: Conflict
        L-->>P: Reject
    else Fresh operation
        DB-->>L: Claimed
        L->>K: Use data key per IAM if needed
        L->>DB: Commit transaction + result
        L-->>P: Transaction result
    end
~~~

Claiming and committing side effects require proper **retry, recovery, intermediate state, and transaction handling** so crashing after claiming never wedges transactions forever or causes silent re-execution.

### 13.3. Mandatory tests

| Scenario | What must be observed |
|---|---|
| Replay old ClientHello | Fails to authenticate with old proofs |
| Replay prior session's signature/Finished | Invalid under new transcript/keys |
| Two pods receive identical Capture concurrently | At most one side effect via transaction |
| Same operationId, different payload | Rejected as conflict |
| Replay old AEAD ciphertext | Sequence/operation state rejects if protocol requires |
| VM/pod restore | Never repeats RNG state or restores acceptance of old proofs |
| TLS 0-RTT on state-changing POST | Never processes early without idempotency/anti-replay |
| KMS outage | Never falls back to default keys or bypasses auth |
| Signing key revoked | New sessions handled per policy; old sessions reviewed |
| Clock skew | Proof validity bounded without widening windows excessively |

### 13.4. What should audits store?

~~~text
time, principal, peerService, protocolVersion, cipherSuite,
sessionIdHash, keyVersion, handshakeDecision, replayDecision,
operationId, payloadDigest, idempotencyResult, traceId
~~~

Never log raw secrets, X25519 private/shared secrets, traffic keys, HMAC keys, DEKs, bearer tokens, or sensitive financial data. Session IDs/hashes must obey logging and privacy policies.

---

## 14. Runbook upon detecting replay or freshness failures

### 14.1. Detection and triage

Signals:

- Repeated transcript hashes or session IDs from unexpected sources.
- Spikes in Finished verification failures by service/region.
- Replay cache hitting continuous duplicates or resetting during scale-outs.
- Duplicate operation-ID rates exceeding expectations.
- Unusual TLS 0-RTT traffic on side-effecting endpoints.
- VM restores or DR events coinciding with old sessions/nonces reappearing.
- Unusual KMS/HSM Sign/Decrypt calls.

Distinguish **attempts**, **successful authentications**, and **business impact**. Do not treat every legitimate handshake retry as an attack.

### 14.2. Remediation actions

1. Identify affected protocol, endpoint, key IDs, versions, environment, and time window.
2. Preserve logs/traces/evidence without recording raw keys.
3. Inspect challenge/session state and cache TTLs, atomic operations, and replication.
4. Temporarily restrict endpoints or disable 0-RTT on sensitive actions as needed.
5. Audit the operation ledger for duplicate side effects.
6. If private key leak or weak entropy is indicated, rotate keys/credentials, close sessions, and assess exposed data.
7. Fix nonce/ephemeral lifecycles, rollback defenses, and multi-region consistency.
8. Add tests for concurrent replay, restart/restore, clock skew, and KMS outages.

**Never wipe the replay cache mid-incident without another strategy:** clearing used-nonce state can make old unexpired proofs valid again. You may need to advance epochs/keys and invalidate old proofs.

---

## 15. Production checklist

### Cryptographic protocol

- [ ] Use TLS 1.3/mTLS or a standard key establishment protocol with trusted libraries.
- [ ] Never treat standalone ECDH, RSA-OAEP, or KEM as a full authentication/anti-replay protocol.
- [ ] Include appropriate client/server freshness and server verification of active challenges.
- [ ] Bind identities, roles, suite, protocol version, ephemeral key shares, and key purpose into the transcript.
- [ ] Verify signatures/MACs against trusted key-to-principal mappings.
- [ ] Use HKDF/key schedules with directional and purpose-separated labels.
- [ ] Enforce appropriate key confirmation/Finished checks.
- [ ] Prevent repeating ephemeral secrets or nonces across clones/snapshots/restarts.

### Replay state and application

- [ ] Challenge/session state has expiration and proper consumption/claim rules.
- [ ] Replay caches use atomic writes and share across required scope.
- [ ] TTL and capacity are bounded; protected against DoS and failovers.
- [ ] Anti-rollback protects state across restores.
- [ ] Sequences/windows are managed per direction and session if required by record protocol.
- [ ] Distinguish handshake replay from application-data replay.
- [ ] Enforce idempotency for side-effecting operations and transactional retry handling.
- [ ] Disable TLS 0-RTT or enforce strict replay controls on sensitive APIs.
- [ ] Enforce principal/tenant/operation authorization after authentication.

### Key management and operations

- [ ] KMS/HSM/IAM scope Sign, Decrypt, GenerateDataKey permissions by workload.
- [ ] Never share storage DEKs with traffic/Finished keys.
- [ ] Rotation/revocation handles live sessions and old proofs.
- [ ] Audit auth failures, replay rejections, cache resets, and IAM changes.
- [ ] Test multi-pod concurrency, restarts, snapshots, network retries, and clock skew.
- [ ] Maintain runbooks for key/nonce exposure, HSM outages, and duplicate side effects.
- [ ] Never log private keys, traffic secrets, raw KMS keys, or sensitive plaintext.

---

## 16. Self-check questions

**Question 1.** Why can a valid digital signature still be replayed?

**Hint:** a signature certifies only the bytes it signed. If it lacks a fresh session challenge, an attacker can re-send the old bytes and signature.

**Question 2.** Does a replayed old ClientHello mean the attacker authenticated successfully?

**Hint:** not necessarily. The server can issue a fresh challenge requiring current-session proofs/Finished; however, DoS resource cost still exists.

**Question 3.** Which handshake nonce helps the server prove the client is responding to the fresh session?

**Hint:** the server nonce/challenge just generated by the server and bound into the client's authentication proof.

**Question 4.** What goes wrong if only the two X25519 public keys are signed while omitting identities/roles/suite?

**Hint:** identity or role confusion and UKS/reflection/downgrade risks depending on protocol. The transcript needs complete authenticated context.

**Question 5.** What is key confirmation used for?

**Hint:** proving the peer can use the matching session secret/key, typically via a Finished MAC over the transcript.

**Question 6.** Does the KEM primitive automatically detect replaying a KEM encapsulation ciphertext?

**Hint:** not automatically. Protocol- and application-layer freshness/replay state is required.

**Question 7.** Does using non-repeating AES-GCM nonces during encryption stop an attacker from replaying an old ciphertext intact?

**Hint:** no. Old ciphertexts still decrypt validly; sequence/used-ID state is needed.

**Question 8.** Why is TLS 1.3 0-RTT unsuitable by default for money-transfer POSTs?

**Hint:** early data can be replayed, causing duplicate side effects if the application lacks idempotency.

**Question 9.** Is an in-RAM replay cache per pod sufficient when a load balancer routes two copies to different pods?

**Hint:** no. Properly analyzed shared atomic state or an equivalent mechanism is required.

**Question 10.** Does forward secrecy equal anti-replay?

**Hint:** no. It protects historical session secrecy under certain key-compromise models, which differs from message acceptance rules.

**Question 11.** Does rotating a KMS private signing key eliminate replay risk for old business requests?

**Hint:** not automatically. Old sessions/credentials, proof windows, and idempotency state must still be managed.

**Question 12.** When two requests with the same operation ID execute twice, which layers must be inspected?

**Hint:** credentials/authentication, handshake/0-RTT, request signing, atomic idempotency ledger, transactions, and failovers.

---

## 17. Conclusion

**Replay in key establishment** happens when messages or proofs from an earlier key-establishment run are processed as proof of a new session. Even a **cryptographically valid** signature or MAC is insufficient if the protocol skips **freshness and session binding**.

Secure designs combine **fresh challenges/nonces, authenticated transcripts, identity/role binding, purpose-separated KDFs, key confirmation, replay state**, and proper key lifecycles. **TLS 1.3/mTLS** is a practical choice for many services, yet does not replace application **idempotency and authorization**; extra care is needed with **0-RTT early data**.

KMS/HSM protect private keys, KEKs/DEKs, and cryptographic audits, yet cannot track every used handshake or executed business action on their own. Anti-replay is complete only when uniting **cryptography, state, access control, key lifecycles, and operations**.

### References

- **RFC 8446** — *The Transport Layer Security (TLS) Protocol Version 1.3*: transcript, Finished, key schedule, 0-RTT, and replay limitations.
- **RFC 8470** — *Using Early Data in HTTP*: guidelines and limits for handling early data.
- **RFC 9180** — *Hybrid Public Key Encryption (HPKE)*: KEM, KDF, AEAD, and modes.
- **RFC 5869** — *HMAC-based Extract-and-Expand Key Derivation Function (HKDF)*.
- **NIST SP 800-56A Rev. 3** — *Pair-Wise Key-Establishment Schemes Using Discrete Logarithm Cryptography*.
- **NIST SP 800-56B Rev. 2** — *Pair-Wise Key-Establishment Schemes Using Integer Factorization Cryptography*.
- **NIST SP 800-57 Part 1** — *Recommendation for Key Management*: key lifecycle and policies.
- **OWASP Transport Layer Security Cheat Sheet**, **OWASP Key Management Cheat Sheet**.
