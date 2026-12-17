# Checksum, MAC, and Digital Signatures

## 1. The problem to solve: uncorrupted, untampered, or authentic origin?

In a learning platform, grades flow from the Grade Service to the Report Worker, records live in object storage, partner webhooks report course completion, and Certificate Issuer signs PDF certificates. When those payloads arrive, designers must answer **different** questions:

- Did the copy suffer random corruption during transmission or storage?
- Did an adversary deliberately alter the message and **recompute the check value**?
- Is there proof the data originated from a **trusted principal/key**?
- Was a once-valid message **replayed** after the job expired or permissions were revoked?
- Is the sender authorized to perform **this action on this resource/tenant**?

**Integrity design** protects information integrity, yet no single primitive solves everything. Distinguish:

- **Checksum/CRC:** checks for discrepancies, primarily detecting accidental errors. Uses no key; anyone altering the data can recompute the checksum.
- **Cryptographic hash:** SHA-256 or SHA-3 produces collision-resistant digests by design, yet is **keyless**, so it cannot prove origin if an adversary controls the reference digest too.
- **MAC (Message Authentication Code):** uses a shared secret key among authorized parties to verify content and authenticity within the key-holding group.
- **Digital signature:** uses a private signing key and public verification key, enabling independent third-party verification without granting signing capability.

This lesson belongs to the **Integrity design** chapter, module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, aiming to apply **secure defaults, least privilege, defense in depth, fail securely**, identify trust boundaries, reduce attack surfaces, and evaluate architecture before deployment.

### 1.1. Learning objectives

After this lesson, learners can:

1. Select the right checksum, hash, MAC, or digital signature per threat model.
2. Distinguish integrity, authenticity, confidentiality, freshness, and authorization.
3. Design signing inputs covering exact bytes and critical metadata: tenant, audience, resource, action, version, expiry.
4. Avoid canonicalization ambiguity, replay, algorithm/key confusion, signature wrapping, and signing oracles.
5. Protect secret keys, verify trust roots, and manage rotation and key compromise.
6. Write positive, negative, and race/replay tests and verify side effects in DB/KMS/queue/storage.

> **Core principle:** `hash_matches`, `mac_valid`, or `signature_verified` is only **one condition**. They do not replace authorization checks and do not ensure a business event was validly committed.

## 2. Quick comparison of the four mechanisms

| Mechanism | Secret/key? | Who can produce the value? | Resists deliberate tampering? | Authenticates origin? | Best fit |
| --- | --- | --- | --- | --- | --- |
| Checksum, CRC-32 | No | Anyone knowing the algorithm | **No**, if attacker can alter checksum too | No | Accidental transit/storage errors. |
| Keyless SHA-256 hash | No | Anyone | **Conditionally:** reference digest must be trusted | No, if digest is self-asserted | Content addressing, trusted manifests. |
| HMAC-SHA-256 | **Shared secret key** | Any principal knowing the secret | Yes, under appropriate security assumptions | Authenticates **key-holding group**, not individual holders | Webhooks, shared-secret integrations. |
| Ed25519, ECDSA, RSA-PSS signature | **Private key** to sign, public key to verify | Principal able to use private key | Yes, under algorithm and key assumptions | Binds to signing key; must verify key belongs to trusted issuer/purpose | Manifests, artifacts, multi-party distribution. |

Another mechanism is **AEAD**, such as AES-GCM or ChaCha20-Poly1305, which both encrypts and produces an authentication tag using a key and nonce. An AEAD tag **is not** a public signature; it does not prove a specific individual signed it.

### 2.1. Integrity differs from authenticity

A checksum literally verifies that recomputation matches a comparison value; if an adversary supplies that reference value, it says nothing about origin. MACs/signatures bind data to a key; **trust binding** then answers whether the key belongs to an authorized source.

### 2.2. Integrity differs from confidentiality

HMAC and digital signatures **do not hide content**. A validly signed event can still expose PII if brokers/logs grant broad read access. Use encryption/TLS and data minimization separately.

### 2.3. Authenticity differs from authorization

A partner issued an HMAC key to send `CourseCompleted` **is not automatically authorized** to send `GrantAdminRole`. A Certificate Issuer holding a valid private key **does not automatically hold approval** for every certificate. Permissions must be evaluated per action/resource/tenant/state.

## 3. Threat model: where do adversaries alter data?

| Scenario | Adversary capability / fault | Useful mechanism | Remaining risk |
| --- | --- | --- | --- |
| Bit flip when copying file | Random byte corruption | Checksum/CRC, hash | Does not verify who supplied the file. |
| Attacker replaces file and `.sha256` | Controls both file and digest | Trusted/signed manifest | Requires trusting issuing registry/key. |
| Attacker tampers webhook JSON | Lacks shared secret | HMAC over bytes and context | Replay can still occur. |
| Attacker replays old request | Copies intact message/tag | Authenticated timestamp, nonce, atomic dedupe | Needs expiry, idempotency, and business policy. |
| Low-privilege service steals shared key | Knows HMAC secret | Split keys/purpose, revoke, narrow rights | Can impersonate producers sharing that key. |
| Signing service compromised | Can invoke private key / KMS Sign | Narrow API, job approval, audit, key grants | Generated signatures may be crypto-valid yet business-invalid. |
| Proxy/broker edits unsigned metadata | Swaps tenant, audience, or action | Bind context into signing input | Must understand canonicalization/routes. |
| Key registry tampered | Inserts attacker public key | Protect trusted registry/control plane | Control-plane compromise remains dangerous. |

### 3.1. Defining security objectives

> **OBJ-INT-A:** consumed data must match a digest or MAC/signature against a **trusted reference source**, depending on the use case.

> **OBJ-INT-B:** an event signed for tenant A, action X, or audience Y **cannot** be interpreted as an event for tenant B, action Z, or another audience.

> **OBJ-INT-C:** replay, duplicates, stale approvals, or revoked keys **must not** produce unauthorized side effects.

> **OBJ-INT-D:** only authorized workloads may use private/signing keys for the exact approved job, key purpose, and resource.

> **OBJ-INT-E:** when verification, trust lookup, or policy fails, the system **must not** fall back to unsigned, checksum-only, or admin privileges.

## 4. Checksums and CRCs: error detection, not sender authentication

A **checksum** is a value computed from data to detect discrepancies when two sides compare. CRC-32 is widely used in error detection. A small checksum can effectively catch classes of transmission errors, yet it is not designed to resist an active adversary crafting replacement content.

```python
import zlib

payload = b"grade-batch:18:published:v7"
checksum = zlib.crc32(payload) & 0xffffffff

received = b"grade-batch:18:published:v7"
if (zlib.crc32(received) & 0xffffffff) != checksum:
    raise ValueError("Accidental corruption detected")
```

If an attacker can edit `payload` and `checksum`, they simply generate a new checksum:

```text
Honest:   data = "score=8", crc = CRC32(data)
Attacker: data = "score=10", crc = CRC32(data)
Receiver: CRC32(received_data) == received_crc
Result:   PASS, yet origin and authorization remain unproven.
```

### 4.1. When CRC is appropriate

Use it to check transport corruption, chunk replication, or storage errors when **other authentication/authorization mechanisms are already in place**. Do not treat CRC as proof a webhook came from a partner, a reviewer approved something, or a software update came from a trusted organization.

### 4.2. Never name a CRC `signature`

A hex string in a field named `signature` does not turn a checksum into a digital signature. Reviews must examine **algorithm, secret/key, signing input, and trust model**.

## 5. Cryptographic hash: stronger checksum, still keyless

Cryptographic hash functions like SHA-256 produce fixed-length digests. With an appropriate algorithm, target properties include:

- **Preimage resistance:** infeasible to find an input given its digest.
- **Second-preimage resistance:** infeasible to find a second input matching the digest of a given message.
- **Collision resistance:** infeasible to find any two distinct messages sharing a digest.

MD5 and SHA-1 are unsuitable as collision-resistant foundations for **new signature/manifest designs**. SHA-256, SHA-3, and modern platform-approved hash functions are appropriate choices.

### 5.1. Streaming file hashing

```python
import hashlib

def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
```

**Note:** `SHA256(file)` only defends against an attacker when the digest is **anchored in a trusted source**. If an attacker controls both the PDF and the file holding its SHA-256, the forged pair still matches.

### 5.2. Trusted manifest example

```json
{
  "artifact": "certificate-72.pdf",
  "digest_alg": "SHA-256",
  "digest": "<digest-of-exact-bytes>",
  "tenant_scope": "school-A",
  "certificate_revision": 4
}
```

If this manifest is signed by a signing key verified for purpose and trust, the verifier can compare the hash against the file. **The digest is the protected part inside the manifest, not an independent claim from the file host.**

### 5.3. Hashing is not data masking

Hashes of emails, student IDs, or low-entropy values can be brute-forced/dictionary-attacked and correlated. Never call hashed PII "completely anonymous" when designing audits, events, or public manifests.

## 6. MAC: integrity and origin via shared secret

A **Message Authentication Code (MAC)** is a keyed function producing a tag dependent on the message and a secret key. A receiver knowing the key can verify the tag; an adversary lacking the key cannot forge a valid tag for arbitrary data with non-negligible probability when algorithm and key are used properly.

```mermaid
sequenceDiagram
    participant P as Partner webhook producer
    participant R as Receiver
    participant K as Trusted shared-key registry
    participant A as Business authorization

    P->>P: MAC(secret, bound message bytes)
    P->>R: Body + event metadata + tag
    R->>K: Resolve registered key for sender/purpose
    K-->>R: Approved secret reference
    R->>R: Verify MAC on exact bytes
    R->>R: Check timestamp / replay ID
    R->>A: Authorize event, tenant, resource
    A-->>R: ALLOW / DENY / ERROR
```

### 6.1. What does a MAC prove?

A valid MAC assures the receiver that the message was created by **a principal authorized to use the shared key**. If producer and receiver share the key, both can generate valid tags. If five producers share one key, the receiver cannot tell from the tag alone which producer created it.

### 6.2. Scoping keys

Provision separate keys per **partner, environment, protocol/purpose**, and tenant when the threat model demands. One `shared-platform-secret` across roles can break least privilege: a Notification Worker leaking the key could forge Issuer messages.

### 6.3. MAC does not keep content confidential

JSON containing names/emails/scores with an HMAC can still be read by every consumer receiving the payload. Apply appropriate encryption, audience scoping, and minimization.

## 7. HMAC-SHA-256 and constant-time verification

**HMAC** is a standard MAC constructed from a hash function in a keyed structure. Never invent `SHA256(secret + message)` or `SHA256(message + secret)`: homegrown MACs can suffer flaws such as length extension or improper composition.

```python
import hashlib
import hmac

def compute_tag(secret: bytes, message: bytes) -> bytes:
    return hmac.new(secret, message, hashlib.sha256).digest()

def verify_tag(secret: bytes, message: bytes, tag: bytes) -> bool:
    expected = compute_tag(secret, message)
    return hmac.compare_digest(expected, tag)
```

**Secrets must come from a trusted secret manager/provisioning system**, never hardcoded. Messages must be a **deterministic byte sequence** agreed upon by both sides. `hmac.compare_digest` reduces timing leaks compared to naive string comparison; it **does not replace** key protection, nonce/replay policies, or authorization checks.

### 7.1. Tag truncation

A protocol may permit truncating tags to a security-analyzed length. Never arbitrarily truncate to four bytes for "brevity"; shorter tags make brute-force forgery easier.

### 7.2. HMAC with legacy hashes

Do not pick HMAC-MD5 or unapproved constructions for new designs when HMAC-SHA-256 and modern baselines exist. While HMAC security does not depend identically on the underlying hash's collision resistance, that is **no reason** to choose legacy configs unnecessarily.

## 8. Digital signature: private key signs, public key verifies

A digital signature lets a private signing key holder produce a signature that verifiers holding the matching public key **can check without holding signing rights**.

```mermaid
sequenceDiagram
    participant I as Certificate Issuer
    participant K as KMS / protected signing key
    participant O as Artifact store
    participant V as Independent verifier
    participant T as Trusted key registry

    I->>I: Validate approved job and exact manifest
    I->>K: Sign context-bound manifest bytes
    K-->>I: Signature
    I->>O: PDF + manifest + signature
    O-->>V: Download artifact
    V->>T: Resolve approved public key & purpose
    T-->>V: Verified key / trust status
    V->>V: Verify signature, digest and context
```

Common families include **Ed25519**, **ECDSA** with approved curves (e.g., P-256), and **RSA-PSS**. Choose based on standards/platform/interoperability, protect keys, and use maintained cryptographic libraries. With ECDSA, nonce flaws can leak the private key; never implement custom signing/padding algorithms.

### 8.1. Python Ed25519 example

```python
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

# Test fixture only: production keys must follow key policy.
private_key = Ed25519PrivateKey.generate()
public_key = private_key.public_key()

message = b"edu-certificate:v1:tenant-A:certificate-72"
signature = private_key.sign(message)

try:
    public_key.verify(signature, message)
    ok = True
except InvalidSignature:
    ok = False

assert ok
```

This is an **API usage example**, not a production protocol. Real signing inputs must bind resource, tenant, purpose, revision, and content; public keys must have verified provenance/trust.

### 8.2. Proving "who signed" isn't just signature PASS

An attacker can generate their own private/public key pair and sign a forged document. If the verifier extracts the public key from that very document without checking a **trusted issuer registry/PKI**, signature PASS merely proves **the attacker knows their own private key**.

### 8.3. Conditional non-repudiation

Digital signatures provide stronger attribution evidence than shared-key MACs, yet legal "non-repudiation" claims also depend on identity proofing, signing processes, key custody, audit, trusted time, and law. An automated service signing does not prove a specific individual personally approved the content.

## 9. A valid signature does not grant business permission

Suppose Certificate Issuer has KMS Sign permission and receives a command:

```json
{
  "action": "issue_any_certificate",
  "tenant_id": "school-B",
  "student_id": "student-17",
  "approved": true,
  "key_id": "issuer-production-key"
}
```

If Issuer signs immediately because the caller holds mTLS, it becomes a **confused deputy**. The resulting signature can be cryptographically valid even though the action is unauthorized.

**Better design:** `issue_approved_certificate_job(job_id)`; Issuer verifies the approved job from an authoritative store, tenant/student/course, revision, expiry, state, and workload permissions; **the server selects key/payload** per job/policy. KMS grants Sign only on required keys, never key-admin or arbitrary Sign to Notification Worker.

### 9.1. Three distinct verification layers

| Layer | Question | Mechanism |
| --- | --- | --- |
| Cryptographic integrity | Exact bytes? Valid MAC/signature under selected key? | HMAC, signature, digest. |
| Key/identity trust | Is the key trusted for this issuer/purpose/audience? | Trusted registry, PKI, key policy. |
| Business authorization | Does actor/service/job have rights for current action/resource/tenant/state? | PEP/PDP, approval, revision guard, IAM/DB/KMS grants. |

**All three may be required**, never collapsed into a single `verified=true` boolean before execution.

## 10. Signing input: what is protected and what is omitted?

Before computing a MAC or signature, define the **exact bytes**. Every field affecting interpretation, authorization, destination, and time should be bound into the signing input or independently verified via a trusted source.

| Component | Example | If unbound |
| --- | --- | --- |
| Protocol purpose/version | `edu-webhook:v1` | Tag reused across protocols. |
| Audience/recipient | `completion-receiver` | Message redirected to another consumer. |
| Sender/issuer binding | `partner-A` / registered key | Wrong sender/authority. |
| Action/event type | `CourseCompleted` | Data reinterpreted as a different command. |
| Tenant/resource | `school-A`, `student-17` | Target/scope swapped outside signature. |
| Content/revision | Artifact SHA-256, `v7` | Approval applied to altered content. |
| Expiry/timestamp | issued time, expiry | Replay or use after expiration. |
| Event ID/nonce | `evt-001` | Cannot support dedupe/replay guard. |
| Algorithm/key purpose | Signature/HMAC profile | Algorithm/key confusion. |

**Not every event needs every field.** Choose per threat model and verify the rest from the proper authority.

### 10.1. Domain separation

A tag produced for `edu-grade-status:v1` must not serve as authority to execute `edu-certificate-issue:v1`. Add a **purpose-specific protocol prefix** and use appropriately scoped keys to separate domains of meaning.

### 10.2. Improper string concatenation creates ambiguity

`"A" + "BC"` and `"AB" + "C"` both yield `"ABC"`. Use **length prefixes, unambiguous framing, or canonical encoding** instead of naive concatenation.

```python
def frame(part: bytes) -> bytes:
    if len(part) >= 2**32:
        raise ValueError("Field exceeds protocol limit")
    return len(part).to_bytes(4, "big") + part

def signing_input(tenant: bytes, event_id: bytes, raw_body: bytes) -> bytes:
    return (frame(b"edu-webhook:v1")
            + frame(tenant)
            + frame(event_id)
            + frame(raw_body))
```

The contract must specify string encoding, number format, and validation. Never use `str(obj)` as a signing representation.

## 11. Canonicalization: semantically identical JSON can differ in bytes

The two bodies below represent the same object to many parsers:

```json
{"tenant":"school-A","score":8.5}
```

```json
{
  "score": 8.5,
  "tenant": "school-A"
}
```

Yet their raw bytes **differ**, so tags/signatures over raw bytes differ too.

### 11.1. Two valid strategies

1. **Raw-byte signing:** producer signs the exact body bytes transmitted; receiver verifies over **received raw bytes**, prior to parsing/transforming. Common for webhooks.
2. **Canonical encoding:** both sides serialize per standard rules for key order, UTF-8, numbers, timestamps, Unicode, and duplicate fields; consider **JSON Canonicalization Scheme** where appropriate.

Never assume `JSON.stringify` across two languages or libraries produces identical byte sequences.

### 11.2. Edge cases to test

- Object key ordering, whitespace, newlines.
- Unicode escapes/normalization and UTF-8.
- Numbers `1`/`1.0`/exponents, large integers, and precision.
- Duplicate JSON keys: parsers may pick first/last or reject.
- Null/missing fields, array order, and nested objects.
- Body compression/encoding, proxy rewrites, HTTP framing.
- Duplicate headers/metadata, casing, and canonicalization.

### 11.3. Do not sign only the body while trusting a self-asserted tenant header

If the signature covers only `{"completed":true}` while `X-Tenant-ID` is unprotected, a message can be shifted from A to B. Protect fields affecting **authorization and routing**, or obtain them from an authoritative context unreachable by attackers.

## 12. Replay: integrity does not equal freshness

A request with a valid HMAC yesterday can be resent verbatim today. Since bytes didn't change, **MAC verification still PASSES**. If each processing creates a certificate or transfers funds, this is a replay/idempotency flaw, not a tag computation failure.

### 12.1. Controls to consider

- **Timestamp/expiry inside authenticated input**, bounding allowed skew.
- **Event ID/nonce** also MACed/signed and appropriately scoped.
- **Atomic dedupe** in DB/job store so two workers cannot produce duplicate side effects.
- **State/version guard** near transaction commit.
- **Job authorization/revocation** at execution time when policy requires.
- **Retry contract:** duplicate events return the prior outcome without issuing new certificates.

```mermaid
flowchart TD
    M["Received message"]
    C{"Verify MAC/signature and key trust?"}
    F{"Freshness, audience, expiry valid?"}
    A{"Business action/resource allowed?"}
    D{"Atomic dedupe and state guard?"}
    E["Commit authorized effect"]
    X["Reject or return prior idempotent outcome"]

    M --> C
    C -->|"No"| X
    C -->|"Yes"| F
    F -->|"No"| X
    F -->|"Yes"| A
    A -->|"No"| X
    A -->|"Yes"| D
    D -->|"Duplicate / conflict"| X
    D -->|"New valid operation"| E
```

### 12.2. Self-asserted timestamps do not prove historical time

A `signed_at` supplied and signed by the signer itself only proves the signer **claimed** that timestamp. Independently proving a signature existed at a historical point may require **trusted timestamping, transparency logs, or audit evidence with a separate trust anchor**.

## 13. Webhook HMAC: a testable technical contract

A partner sends `CourseCompleted` to `Completion Receiver`. Both agree on **HMAC-SHA-256** over purpose, audience, event ID, timestamp, and **raw body**.

### 13.1. Sample metadata

```text
X-Event-Id: evt-00083
X-Event-Time: 1795861800
X-Key-Id: registered-partner-key-5
X-Signature-Version: v1
X-Signature: <base64 HMAC tag>

Signing bytes:
  frame("edu-webhook:v1")
  + frame("course-completion-receiver")
  + frame(event_id)
  + frame(timestamp-as-contract-bytes)
  + frame(raw_body)
```

**Important:** key ID is a selector in the **trusted key registry**, not a permission; algorithm/version are restricted per profile. Timestamp must be taken from the exact signed byte string rather than parsed and arbitrarily re-serialized if equivalent representations exist.

### 13.2. Verification pseudocode (helpers must be implemented separately)

```python
import hashlib
import hmac
import time

def frame(part: bytes) -> bytes:
    return len(part).to_bytes(4, "big") + part

def to_sign(event_id: bytes, ts: bytes, raw: bytes) -> bytes:
    return b"".join(frame(p) for p in (
        b"edu-webhook:v1",
        b"course-completion-receiver",
        event_id, ts, raw
    ))

def verify_webhook(request, policy, key_registry):
    if len(request.raw_body) > policy.max_body_bytes:
        raise ValueError("Too large")

    event_id = read_single_valid_id(request.headers, "X-Event-Id")
    timestamp_raw = read_single_timestamp_bytes(request.headers)
    key_id = read_single_registered_key(request.headers)
    received_tag = read_single_decoded_tag(request.headers)

    partner, secret = key_registry.resolve_for_endpoint(key_id)
    expected = hmac.new(
        secret,
        to_sign(event_id, timestamp_raw, request.raw_body),
        hashlib.sha256
    ).digest()
    if not hmac.compare_digest(expected, received_tag):
        raise PermissionError("Invalid MAC")

    issued_at = parse_protocol_timestamp(timestamp_raw)
    if abs(int(time.time()) - issued_at) > policy.max_skew_seconds:
        raise PermissionError("Expired or future event")

    event = strict_parse_event(request.raw_body)
    authorize_partner_action(partner, event)
    # Atomic event-id dedupe + guarded side effect at transactional layer.
    return event_id, event
```

`read_single_valid_id`, `key_registry.resolve_for_endpoint`, `strict_parse_event`, and `authorize_partner_action` are **contracts to implement**, not built-in Python APIs. The example omits network service edge cases, rotation, retries, clock skew, timeouts, and audit.

### 13.3. Safe ordering

1. Limit headers/body and reject duplicate/conflicting sensitive headers.
2. Resolve the right registered partner/key/audience/version.
3. Verify HMAC over exact bytes.
4. Validate freshness and anti-replay.
5. Parse against a strict schema and check **business authorization**.
6. Commit idempotently; log event ID and outcome **without logging secrets**.

## 14. Digital signatures for files and signed manifests

When multiple parties must verify a certificate PDF, firmware, or policy bundle **without holding a shared secret**, a digital signature over a **contextual manifest** is typically appropriate.

```json
{
  "manifest_type": "edu-certificate-artifact",
  "schema_version": 1,
  "issuer": "certificate-issuer-prod",
  "tenant_scope": "school-A",
  "certificate_ref": "certificate-72",
  "certificate_revision": 4,
  "artifact": {
    "name": "certificate-72.pdf",
    "hash_algorithm": "SHA-256",
    "digest": "<digest-of-exact-pdf-bytes>",
    "length_bytes": 128050
  },
  "issued_at": "2026-11-28T10:30:00Z"
}
```

### 14.1. Verification must include all steps

1. Determine expected protocol/signing purpose and load trusted public key/PKI from authority.
2. Canonicalize manifest per contract, verify signature over **exact bytes**.
3. Compute SHA-256 and size on the **actual received file**, matching against the verified manifest.
4. Check tenant, certificate ID, version, issuer, expiry/revocation/business rules per permissions.
5. Only then allow the authorized recipient to use/download the data.

### 14.2. Never trust a public key shipped by the file itself

If an attacker sends a PDF, a fake manifest, their own public key, and a matching signature, `verify` can pass mathematically. Only **trusted key binding** establishes that an authorized issuer signed it.

### 14.3. Large files, chunk hashes, and Merkle trees

Large files can use streaming hashes or chunk/Merkle trees. **The Merkle root must be trusted or signed**; a proof that a chunk belongs to a self-asserted tree does not prove provenance. Before full verification completes, do not execute sensitive actions on the content.

## 15. TLS, mTLS, and AEAD do not replace message-level integrity

TLS protects data over the **connection between two TLS endpoints**; mTLS adds mutual client certificate/workload peer authentication. Once a proxy terminates TLS and forwards the message or stores it in a broker/DLQ/storage, prior hop protection **does not automatically persist**.

```mermaid
flowchart LR
    P["Grade Producer"]
    G["Gateway / TLS terminator"]
    B[("Broker + retained events")]
    C["Consumer"]
    S[("Object storage")]

    P -->|"TLS hop"| G
    G -->|"mTLS hop"| B
    B -->|"TLS hop"| C
    C --> S
```

If a broker/connector could alter payloads and the consumer needs proof of the producer's original content, consider **message-level MAC/signature**. If mTLS, broker ACLs, and authorization satisfy the threat model, adding HMAC to every request merely to expand key distribution is unnecessary.

### 15.1. What is AEAD?

**Authenticated Encryption with Associated Data (AEAD)**, such as AES-GCM or ChaCha20-Poly1305, provides confidentiality and integrity for ciphertext/associated data under an appropriate key. **Nonce/IV** must follow algorithm rules; nonce reuse can severely break security.

- **Ciphertext** is encrypted; the authentication tag detects tampering under security assumptions.
- **Associated data (AAD)** is authenticated yet unencrypted metadata, such as context/tenant where appropriate.
- **An AEAD tag is not a digital signature**: any principal holding the key can produce ciphertext/tag.
- Encryption does not decide who may read grades, alter policies, or issue certificates.

### 15.2. Stored copies need separate policies

TLS does not protect decrypted data stored in outboxes, brokers, DLQs, archives, analytics, caches, or backups. Select encryption, IAM, data minimization, signatures, and retention **per trust boundary**.

## 16. Algorithm confusion, `kid`, and trusted key lookup

Some formats carry `alg`, `kid`, public keys, or key-lookup URLs. If a verifier lets input dictate how verification runs, a seemingly valid signature may not prove a trusted issuer.

### 16.1. Safety rules

1. **Allowlist algorithms** per key/purpose/protocol; never accept `alg=none` or weak caller-chosen algorithms.
2. Never switch from asymmetric verification to **HMAC** driven by attacker-controlled headers.
3. `kid` is only a lookup hint and must resolve inside a **trusted registry** for the expected issuer, audience, environment, and purpose.
4. Never fetch keys from caller-supplied `jku`, `x5u`, or `public_key` without a trust policy; prevents SSRF and key injection.
5. Verify key type, permitted algorithms, active/retired/revoked status, and scope.
6. Reject conflicting/duplicate metadata and rate-limit lookups to prevent DoS.

### 16.2. Self-signed keys are not trusted issuers

```text
Attacker:
  create key pair
  sign fake CertificateIssued
  attach its public key to message

Unsafe verifier:
  signature mathematically valid under attached key => trusted issuer

Safe verifier:
  expected issuer/purpose => approved public key registry
  verify with approved key => then check business authorization
```

While a **registry/trust bundle** holds non-secret public keys, **permission to modify the registry is highly privileged**. If an attacker can insert their key into the trusted registry, cryptography no longer guarantees the right signer.

## 17. Key lifecycle and the principle of least privilege

Strong algorithms cannot save a leaked HMAC secret or a service permitted to call `sign-any` for arbitrary keys/payloads.

```mermaid
flowchart LR
    DEF["Define purpose/scope"]
    GEN["Generate/provision key"]
    REG["Bind identity in trusted registry"]
    USE["Authorized MAC/Sign operation"]
    ROT["Rotate and overlap"]
    RET["Retire or revoke"]
    INC["Compromise response"]

    DEF --> GEN --> REG --> USE --> ROT --> RET
    USE -.-> INC
```

### 17.1. MAC keys vs signing keys

| Aspect | HMAC/shared secret | Private signing key |
|---|---|---|
| Who holds secret | Authorized producer and receiver for MAC/verify | Signer/Signing Service; verifiers only need public key. |
| Compromised verifier | Can leak secret and forge tags | Exposing public key grants no signing rights. |
| Management | Secret manager/provisioning, scoped per partner/purpose | KMS/HSM/protected runtime where supported, narrow grants. |
| Attribution | Does not distinguish parties sharing the key | Tracks by signing key and trust binding, audited. |
| Rotation | Coordinate secret across producer/receiver | Rotate private key, trusted public key registry, and verification policy. |

### 17.2. Separate keys by purpose and environment

Never share one key across webhook A, event B, admin JWTs, signed artifacts, and dev/prod. One leak should not enable forgery across all protocols. If deriving keys from a root secret, use an appropriate standard KDF and **domain separation**; never invent cryptographic key derivation via arbitrary string concatenation.

### 17.3. Protecting secrets/private keys

Do not store them in source code, container images, CI logs, debug dumps, queue metadata, or uncontrolled backups. Consider secret managers, runtime identities, protected key stores/HSM/KMS, and rotation. Never claim "KMS solved everything" while callers still hold arbitrary `Sign` permissions on self-chosen payloads.

### 17.4. Signing permissions must bind to jobs

Certificate Issuer needs `KMS Sign` only for its **assigned key** and exact action; it does not need `DeleteKey` or policy-admin. Notification Worker / Preview Worker hold no signing grant. Issuer verifies **approved job, content revision, tenant/resource, state, and expiry** before invoking KMS.

## 18. Key rotation, revocation, and historical signatures

Distinguish:

- **Active:** key authorized to sign/tag newly issued items for its defined purpose.
- **Retired for signing:** no new signatures; may continue verifying historical messages per policy.
- **Revoked/compromised:** trust affected; must inspect unauthorized signing window, scope, and timeline.
- **Unknown/untrusted:** rejected as an authoritative issuer.

### 18.1. HMAC key rollover

Two **registered keys** may be accepted during a short transition window scoped by partner/endpoint/audience/purpose. Do not iterate over every key in a store indefinitely. If an old key leaks, run incident response rather than keeping overlap for convenience.

### 18.2. Digital-signature rotation

Old public keys may need retention to **verify historical artifacts** validly issued earlier. However, a suspected compromised private key is not equivalent to a "safely retired" key. Determine the impact window via audit/trusted timestamps/transparency evidence where available, rather than trusting self-asserted `signed_at`.

### 18.3. Incident response

1. Block/restrict the compromised key from new signing/tagging.
2. Rotate/revoke and update trusted key registries/consumers.
3. Assess artifacts/events potentially forged during the exposure window.
4. Re-verify approved jobs, trust records, and key grants.
5. Notify partners/verifiers, addressing offline caches and backups as needed.
6. Audit root cause of key compromise and harden the control plane to prevent recurrence.

**Fail securely:** never skip signature verification or accept any public key when the key registry is unavailable.

## 19. Message brokers, outboxes, and async jobs

Event-driven systems involve producers, brokers, consumers, retries, DLQs, archives, and replays. Broker mTLS/SASL/ACLs authenticate **broker connect/publish/subscribe rights**, not the **business validity** of individual events.

### 19.1. Illustrative event

```json
{
  "event_id": "evt-0083",
  "event_type": "GradeBatchPublished",
  "schema_version": 1,
  "producer": "grade-service",
  "audience": "dashboard-projection",
  "tenant_scope": "school-A",
  "batch_ref": "batch-18",
  "batch_version": 7,
  "occurred_at": "2026-11-28T10:30:00Z"
}
```

When signing/MACing messages, the contract must specify how **payload bytes and security-relevant headers/metadata** are bound. Never sign only the body while trusting mutable `x-tenant-id` or `x-action` headers.

### 19.2. Do not trust `approved=true`

A worker receiving a validly signed event must still verify job/approval against authoritative sources: action, resource, tenant, revision, state, expiry, cancel/revocation, and workload identity. A signature protects **the message once emitted**, not whether the job **is still authorized to run**.

### 19.3. Transactional outbox and true facts

An outbox ensures business state and event records persist in the same DB transaction. Yet a signature on `PublishRequested` does not turn that request into `Published` state. Relays can deliver duplicates; consumers need idempotency and event ID/version checks.

### 19.4. Replays and consumer authorization

A signed event replayed from a DLQ yesterday can still pass signature verification; workers must check **freshness, approved job policy, and state**. If using an approved-snapshot model without runtime re-authorization, bound scope/TTL explicitly rather than granting eternal authority to old messages.

## 20. Integrity on files, backups, and Merkle roots

Protection layers typically combine:

1. CRC/checksums in transport/storage to catch accidental corruption.
2. SHA-256 digests comparing bytes against a reference.
3. **Signed manifests** binding digest to tenant/resource/revision/issuer/purpose.
4. Object IAM, versioning, immutable references, backup policies.
5. Authorization when downloading or processing files.
6. Audit/reconciliation on anomalous changes.

### 20.1. Consistent backups differ from valid checksums

Backup chunks with valid hashes can still come from **inconsistent points in time**. Recovery requires snapshot ID/cutoff/schema version, consistent transaction points, and restore verification—not merely per-chunk digests.

### 20.2. Merkle trees

A Merkle proof shows a chunk belongs to a tree with a given root. **The root must be trusted or signed**; if an attacker controls both chunks and root, proofs for a forged tree remain mathematically valid.

### 20.3. TOCTOU when verifying files

A process hashing a file path and then **reopening the same path** after an attacker swaps its contents may process unverified data. Consider immutable object versions, fixed file descriptors/snapshots, content addressing, or guards ensuring consumption of **exact verified bytes**.

## 21. Cryptographic integrity differs from business correctness

A message with a valid HMAC/signature can still carry invalid business data or an unauthorized action.

| Layer | Question | Tools |
| --- | --- | --- |
| Cryptographic integrity | Were bytes and context unaltered? | Trusted hash, MAC, digital signature, AEAD. |
| Issuer/key trust | Does the key belong to a trusted principal for this purpose? | Key registry, CA/PKI, key status. |
| Freshness | Is the event still valid, or replayed? | Timestamp, expiry, nonce, dedupe. |
| Authentication | Who is the current caller? | Session, token, mTLS/workload identity. |
| Authorization | Is subject allowed action on resource/tenant? | PEP/PDP, roles/relations/tenants, job grants. |
| Business invariant | Do approval, state, and revision match? | Domain validation, state machine, conditional writes. |
| Confidentiality | Who may view payload contents? | Encryption, IAM, minimization, and retention. |

### 21.1. Crypto PASS, policy DENY is the right result

A signed certificate that is **REVOKED** still passes signature verification, yet verifiers must not treat it as valid when active status is required. An approved digest for revision 4 must not be used to release revision 5 PDFs.

### 21.2. Signing oracle

If Issuer exposes `SignAny(key_id, payload)` to any mTLS internal caller, a low-privilege workload can obtain **genuine signatures on malicious payloads**. Fix via **narrow job-based APIs**, Issuer constructing content/key from authoritative sources, narrow IAM Sign grants, and audit.

### 21.3. Never sign before checking permissions

An API returning `403` after creating an outbox job or calling KMS Sign prior to denial still violates the invariant. Tests must inspect **DB, queues, KMS, object storage, and delayed effects**.

## 22. Case study: multi-tenant certificate issuance

### 22.1. Components

Includes Student Portal, Course API, Completion Authority, Approval Service, Certificate Job Store, Broker, Certificate Issuer, KMS, private object storage, Notification Worker, and external verifiers.

```mermaid
flowchart TB
    U["Student / Portal"]
    API["Course API / user AuthN+AuthZ"]
    C["Completion Authority"]
    A["Approval workflow"]
    J[("Scoped approved job")]
    Q[("Outbox / broker")]
    I["Certificate Issuer / workload identity"]
    K["KMS Sign / restricted key"]
    F[("PDF + signed manifest")]
    V["External verifier"]
    T["Trusted public-key registry"]
    AUD[("Audit")]

    U --> API --> C --> A --> J --> Q --> I
    I -->|"Job/revision/tenant check"| K
    I --> F --> V
    T --> V
    I -.-> AUD
```

### 22.2. Flaws in the initial design

- `completed=true`, `approved=true` came from self-asserted JSON body or queue headers.
- Notification Worker shared KMS Sign grants with Issuer.
- Issuer accepted `sign-any` with caller-supplied `key_id` and payload.
- Webhook HMAC didn't bind tenant/audience/time; one secret shared across all partners.
- CRC used to authenticate PDFs; `.sha256` co-modifiable alongside the file.
- Signed manifests omitted certificate revision binding.
- Verifier trusted public keys embedded inside the PDF.
- Worker lacked replay/idempotency; old jobs re-signed repeatedly.
- Revoked keys accepted unconditionally.
- KMS timeouts caused worker to report issued despite unknown outcome.

### 22.3. Security objectives

> **OBJ-CERT-INT-A:** Signed manifests are accepted only under trusted issuer keys of the right purpose, with digest/length matching exact PDF bytes and valid tenant/certificate revision.

> **OBJ-CERT-INT-B:** Only the Issuer workload may invoke the purpose-scoped Sign key after verifying approved job, resource, tenant, state, expiry, and revision.

> **OBJ-CERT-INT-C:** Replays, duplicate events, canceled jobs, or expired jobs produce no additional unauthorized issued certificates.

> **OBJ-CERT-INT-D:** Secrets/private keys/trust registries have owners, rotation, revocation, audit, and narrow permissions.

> **OBJ-CERT-INT-E:** Verification or KMS/PDP failures never produce insecure fallbacks or false committed outcomes.

### 22.4. Redesigned issuance flow

1. Authenticate user; verify course completion, permissions, and tenant from authoritative sources.
2. Approval binds subject, course, immutable content revision, and reviewer/SoD where required.
3. Job Store creates an approved job with scope, expiry, key purpose, and idempotency ID.
4. Queue sends a **job reference**, never user-supplied `approved=true` as authority.
5. Issuer authenticates workload, loads job, and checks state, revision, cancellation, and expiry.
6. Generate PDF and manifest containing digest/size, tenant, cert ID/version, and purpose.
7. KMS Sign using the proper key under restricted grants; timeouts reconcile per protocol.
8. Save file/manifest with object versioning; verifier retrieves trusted public key, checks signature/digest and certificate status.
9. Audit actor, Issuer, job, key reference, decision, Sign result, and output.

### 22.5. Decision table

| Scenario | Crypto | Business/trust | Outcome |
| --- | --- | --- | --- |
| Valid manifest, trusted issuer, approved job at right revision | PASS | ALLOW | Accepted within scope. |
| PDF altered after signing | Digest FAIL | Disallowed | REJECT. |
| Signature with attacker-attached key | Math PASS | Trust FAIL | REJECT. |
| Valid HMAC yet event ID already processed | PASS | DUPLICATE | No new effect. |
| Valid signature yet certificate revoked | PASS | DENY | Certificate invalid. |
| Notification Worker calls KMS Sign | Workload TLS may PASS | IAM/job DENY | No Sign. |
| KMS timeout after request | Outcome unknown | Reconcile | No false issued report or unbounded re-signing. |

## 23. Matrix of 40 test scenarios

All tests run in an isolated environment using **synthetic keys and data**, never production credentials. For DENY/ERROR, verify KMS/DB/outbox/object-storage side effects even after retries.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| `INT-01` | CRC matches original bytes | PASS. |
| `INT-02` | One bit flipped, old CRC kept | Corruption detected in test vector. |
| `INT-03` | Attacker alters payload and recomputes CRC | CRC may PASS, **origin unauthenticated**. |
| `INT-04` | File SHA-256 matches trusted manifest digest | PASS content match. |
| `INT-05` | File and untrusted `.sha256` both altered | Not treated as trusted origin. |
| `INT-06` | PDF differs from signed digest | REJECT artifact. |
| `INT-07` | HMAC with valid key/raw bytes/context | Crypto PASS, proceed to AuthZ. |
| `INT-08` | Body modified with old tag | MAC FAIL. |
| `INT-09` | Timestamp/event ID altered outside tag | MAC FAIL if contract binds fully. |
| `INT-10` | Signature/MAC for audience A replayed to B | REJECT cross-audience reuse. |
| `INT-11` | `tenant_id=A` changed to B | MAC FAIL or policy DENY per contract. |
| `INT-12` | Wrong secret with valid tag format | REJECT. |
| `INT-13` | Duplicate/ambiguous signature headers | REJECT. |
| `INT-14` | Raw JSON reformatted after signing | Raw-byte verification FAIL. |
| `INT-15` | Canonical JSON reorders keys | PASS if canonicalization contract valid. |
| `INT-16` | Duplicate JSON keys or number ambiguity | Strict parse/canonicalization handles safely. |
| `INT-17` | `kid` outside trusted registry | Never auto-trust attacker key. |
| `INT-18` | `alg=none` or algorithm outside allowlist | REJECT. |
| `INT-19` | Ed25519 signature with trusted key/purpose | PASS crypto. |
| `INT-20` | One byte altered in signature | REJECT. |
| `INT-21` | Self-asserted and self-signed public key | REJECT issuer trust. |
| `INT-22` | Cryptographically valid key for wrong signing purpose | REJECT. |
| `INT-23` | Manifest validly signed, file digest wrong | REJECT. |
| `INT-24` | Valid signature yet certificate revoked | Policy DENY. |
| `INT-25` | Valid HMAC, timestamp outside allowed window | REJECT stale event. |
| `INT-26` | Two workers process same event ID concurrently | Atomic dedupe prevents out-of-contract effects. |
| `INT-27` | One event ID, two different payloads | Conflict/duplicate mismatch detected. |
| `INT-28` | Retired HMAC key used past overlap | REJECT per policy. |
| `INT-29` | Signing key revoked/compromised | Trust lifecycle policy enforced, no auto-accept. |
| `INT-30` | Dev signing key used in production | REJECT environment mismatch. |
| `INT-31` | Notification Worker attempts KMS Sign | IAM DENY, no signature. |
| `INT-32` | Issuer receives payload without approved job | DENY signing oracle. |
| `INT-33` | Approval v4, artifact revision v5 | CONFLICT/DENY, no Sign. |
| `INT-34` | Job canceled/expired after enqueue | No out-of-policy issuance. |
| `INT-35` | KMS timeout/partial failure | No false success; reconcile/idempotent recovery. |
| `INT-36` | Key registry unavailable | No fallback to self-asserted keys. |
| `INT-37` | Broker mTLS PASS, job lacks authority | Worker DENY. |
| `INT-38` | Logging on verification failure | No secrets/private keys/tokens/excess PII logged. |
| `INT-39` | File chunk altered, root/digest trusted | Mismatch detected. |
| `INT-40` | Valid job end-to-end | Artifact, signature, permissions, audit, idempotency succeed. |

### 23.1. Assertions after DENY

Do not check only `verify()==false` or HTTP `403`; inspect DB state, object versions, events/outboxes, KMS Sign calls, signed URLs, and **delayed effects** from queues. KMS timeouts yield ambiguous outcomes: retries must obey **idempotency/reconciliation contracts**, never assuming timeout guarantees no signature happened.

### 23.2. Positive cases

Valid HMACs are processed, trusted signatures verify, valid artifacts remain accessible to authorized users, and rotation overlaps avoid full service disruption. Always-deny fails requirements.

### 23.3. Independent oracle

Test expected outcomes come from the reviewed protocol/security specification, standard test vectors, or an independent reference implementation; never let the production `sign()` function determine expected values across all cases.

## 24. Metrics and operations

| Metric | Purpose | Notes |
| --- | --- | --- |
| CRC/checksum mismatch | Detect corruption | Does not prove attack. |
| Trusted manifest digest mismatch | Detect wrong artifact copy | Verify manifest origin. |
| HMAC verify failures | Wrong key/body, attack, or drift | Separate rollout/canonicalization bugs. |
| Signature verify/trust denials | Wrong signature, issuer/purpose | Crypto FAIL differs from business DENY. |
| Unknown `kid` attempts | Key probing/config bug | Avoid logging unbounded raw attacker values. |
| Replay/duplicate denials | Retried/duplicate events | Measure actual effects, not just request counts. |
| Old key acceptance window | Monitor rotation | Prevent old secrets from living forever. |
| KMS Sign anomalies | Unexpected key/purpose/volume | Valid signatures can still come from compromised signers. |
| Cross-tenant/audience denials | Context/authorization boundaries | Review signed-field coverage. |
| p95/p99 verify latency | CPU/key lookup cost | Never optimize by skipping verification. |
| Unauthorized effects after reject | DB/KMS/queue/file integrity | Most critical metric for sensitive actions. |

Audit should record event/job ID, verified issuer, key reference, signature purpose, permitted action/resource/tenant, policy decision, and outcome. **Never log HMAC secrets, private keys, access tokens, or raw PII.** Verification failures can stem from network issues, serialization mismatches, or attackers; never draw conclusions without evidence.

## 25. 12-step design process

1. **Classify assets:** files, events, webhooks, certificate signatures, or backups; choose integrity goals and adversaries.
2. **Map trust boundaries:** producers, proxies, brokers, storage, workers, verifiers, key registries, KMS.
3. **Select primitives:** checksum/CRC, trusted hash, HMAC, digital signature, or AEAD per threat model.
4. **Select standard algorithms:** maintained libraries, key/algorithm allowlists; never invent crypto.
5. **Define signing bytes:** raw body or canonical format; bind purpose, audience, action, tenant, resource, revision, expiry.
6. **Establish trust anchors:** secret/public key registries with owners, issuers, scopes, statuses, and key policies.
7. **Protect keys:** secret managers/KMS/HSM where appropriate, least-privilege signing APIs, separate dev/prod.
8. **Prevent replay:** authenticated timestamps/event IDs, atomic dedupe, and job expiry.
9. **Check business permissions:** actor, workload, resource/tenant, state, approval/revision before side effects.
10. **Define fail-secure behavior:** wrong key/tag/digest, registry/KMS/PDP outages yield no insecure fallbacks.
11. **Test end-to-end:** positive/negative/concurrency/replay/rotation and assertions on KMS/DB/queue/files.
12. **Maintain lifecycle:** metrics, audit, key rotation, incident response, and reviews on schema/partner/tenant changes.

No single pattern fits every protocol; decisions must document **rationale, owners, trade-offs, and testing**.

## 26. Exercise: securing a certificate-issuance webhook

A partner sends `CourseCompleted` to Completion Receiver; receiver creates an approved job for Certificate Issuer. Legacy version:

- `X-Signature` actually contains CRC32.
- `tenant_id` and `approved=true` come from the client.
- HMAC computes only over `completed`, omitting body, action, audience, and timestamp.
- One HMAC secret shared across dev/prod and all partners.
- Key lookup can fetch a URL controlled by caller's `kid`.
- JSON is parsed and re-serialized differently from the producer.
- No replay guard or job TTL.
- Notification Worker shares KMS Sign grants with Issuer.
- Issuer exposes `sign-any(key_id,payload)`.
- PDF and `.sha256` live in the same modifiable bucket.
- External verifier trusts the public key attached to the PDF.
- KMS timeout can trigger false reported SUCCESS.

### 26.1. Tasks

1. Write at least four security objectives covering origin, integrity, tenant, replay, and signing rights.
2. Select proper CRC/hash/HMAC/signature mechanisms at each hop; explain why CRC does not authenticate.
3. Design HMAC signing input with protocol prefix, audience, event ID, timestamp, exact body; define duplicate-header policy.
4. Separate keys per partner/environment/purpose and define rotation/revocation.
5. Replace `sign-any` with an approved-job interface and restrict KMS Sign permissions.
6. Design a signed PDF manifest with digest, length, tenant, certificate ID/revision, and trusted key.
7. Write ten negative tests, three positive tests, two replay/concurrency tests, and one KMS failure test.
8. Verify DB/KMS/object storage/outbox after DENY; list at least five metrics.

### 26.2. Solution guidance

| Flaw | Control | Representative test |
| --- | --- | --- |
| CRC faking authentication | HMAC with registered partner key | Recomputed CRC never executes. |
| HMAC missing context | Exact raw bytes + purpose/audience/tenant | Swapping tenant fails tag. |
| Shared secret | Separate keys by role/env/partner | Partner A cannot impersonate B. |
| Caller-specified key URL | Trusted registry | Self-signed key rejected. |
| JSON ambiguity | Raw-body verification/canonical format | Duplicate keys blocked. |
| Missing replay guard | Timestamp + atomic dedupe + job state | Retry does not re-issue. |
| Queue `approved=true` | Load authoritative job | Forged message triggers no KMS Sign. |
| Sign-any and shared grants | Narrow signing API + narrow role | Notification cannot sign. |
| Untrusted `.sha256` | Trusted signed manifest | Forged file fails verification. |
| KMS outage | Fail securely and reconcile | No false SUCCESS. |

A test row can have **expected_crypto=PASS** yet **expected_business_authz=DENY** when a partner signs a message validly yet lacks authority to issue a certificate; this is the most critical distinction.

## 27. Anti-patterns to avoid

**1. "CRC is a signature."** CRC uses no secret, so attackers can recompute it.

**2. "SHA-256 proves origin by itself."** Both data and digest modified together still match; requires a trusted reference source.

**3. "HMAC is a public signature too."** MAC uses a shared secret; a verifier knowing the secret can forge tags.

**4. "Valid signature means approved."** KMS Sign can sign unauthorized payloads if the API is overly broad.

**5. "Signatures automatically stop replay."** Freshness/idempotency/state must be checked separately.

**6. "Tenant outside signed bytes is still safe."** Unsigned context lets attackers swap targets/actions.

**7. "Any JSON serialization works."** Parser/canonicalization ambiguity can break bindings.

**8. "SHA256(secret+body) equals HMAC."** Never invent keyed hashes; use standard HMAC.

**9. "Key bundled in the message is self-trusting."** Attackers can self-sign; trusted key binding is required.

**10. "Any `alg`/`kid` is fine."** Restrict algorithm/key/purpose per protocol.

**11. "One key for every service is simpler."** Blast radius grows and origin attribution blurs.

**12. "Signatures guarantee non-repudiation."** Identity, time, signing process, custody, and legal rules still matter.

**13. "TLS protects the broker/archive too."** TLS is per transport hop, not automatic protection for stored copies.

**14. "Encryption replaces authorization."** AEAD grants no permission to view or write resources.

**15. "KMS restricts everything."** Signing APIs still need approved jobs and server-selected keys/content.

**16. "Key rotation means deleting all old keys."** Retired keys may still verify history; compromised keys require separate handling.

**17. "Self-asserted `signed_at` is trusted time."** Independent trusted timestamping/audit is needed for historical proof.

**18. "Returning 403 means no signature happened."** Side effects may happen before the response or via delayed workers.

**19. "One byte-flip test is enough."** Key/purpose/audience/replay/canonicalization/TOCTOU/outages all need testing.

**20. "Crypto PASS means business content is valid."** Valid bytes/keys do not prove valid scores, approvals, or tenants.

## 28. Review checklist for "Checksum, MAC, and Digital Signatures"

- [ ] Distinguished corruption, adversarial tampering, origin trust, confidentiality, freshness, AuthZ, and business invariants.
- [ ] Every flow has a threat model and objective selecting CRC/hash/MAC/signature/AEAD.
- [ ] CRC/checksums are never used as proof of origin or approval.
- [ ] Unkeyed hashes rely on trusted digest references or signed manifests when defending against attackers.
- [ ] Modern baseline cryptographic algorithms used; no MD5/SHA-1 for new collision-resistant designs.
- [ ] HMAC uses managed shared secrets, standard implementations, and constant-time tag comparisons.
- [ ] No arbitrary truncation of MAC tags or homegrown hash+key concatenation MACs.
- [ ] Distinguished shared MAC keys from asymmetric private/public signing keys and their attribution limits.
- [ ] Exact signing bytes defined via raw body or reviewed canonical format.
- [ ] Duplicate JSON/header keys, Unicode, numbers, timestamps, and serialization ambiguity tested.
- [ ] Purpose/version, sender, audience, action, tenant, resource, revision, expiry, and digest bound when security-relevant.
- [ ] Domain separation prevents confusing an approval event with another command.
- [ ] Algorithm allowlist, key type, `kid` lookup, and public-key trust policy cannot be dictated by callers.
- [ ] Trusted registry/CA/key control plane protected; dev/test keys never trusted in prod.
- [ ] HMAC secrets/private keys excluded from source/images/logs/queues with owners/provisioning/rotation.
- [ ] Key separation by partner/purpose/env/tenant fits blast-radius requirements.
- [ ] Signing APIs execute only approved jobs; KMS Sign grants scoped narrowly per workload and key.
- [ ] Authenticated timestamps, event IDs/nonces, expiry, and atomic idempotency prevent replay.
- [ ] Signatures/MACs do not replace business authorization, state, approval, and content revision guards.
- [ ] TLS/mTLS only protects hops; stored events/files/backups enforce integrity, access, and retention policies.
- [ ] AEAD nonce/key/AAD follow protocol; AEAD tags never confused with publicly verifiable signatures.
- [ ] Signed artifact manifests bind exact file digest/length, issuer, tenant, resource ID, and revision.
- [ ] Verifier checks trusted key/purpose/status, signature, digest, and business validity.
- [ ] Active/retired/compromised key lifecycles, historical verification, and incident response defined.
- [ ] Fail securely when key lookup, KMS, PDP, or MAC/signature/digest verification fails; no insecure fallbacks.
- [ ] Workers, outboxes, brokers, DLQ/replays, and storage produce no unauthorized side effects after DENY.
- [ ] Positive/negative/replay/concurrency/rotation/canonicalization tests use fixtures and independent oracles.
- [ ] Assertions cover KMS Sign, DB, events, files, caches, and audit, including delayed effects.
- [ ] Logs/metrics omit secrets/private keys/tokens/excess PII while capturing trust/verification outcomes.
- [ ] Schema, partner, key/purpose, or algorithm changes trigger protocol/security review and regression tests.

**Conclusion:** **Checksums, MACs, and digital signatures serve distinct protection scopes.** Checksums detect accidental corruption without resisting deliberate tampering; cryptographic hashes require trusted reference digests; MACs authenticate messages via shared secrets; digital signatures enable independent verification using trusted public keys. Real-world security requires **signing exact bytes and context, protecting keys, preventing replay, managing key lifecycles, and checking business authorization prior to side effects**. Ultimate proof is not merely `verify() == true`, but a system protecting **the right data, right origin, right purpose, right time, and right permissions** across every processing path.
