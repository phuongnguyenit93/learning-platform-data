# Secret Key vs. Secret Algorithm

## 1. An Important Question Before Designing Security

Suppose a learning platform receives grading results from a partner via webhook. The development team proposes this protection scheme:

> "We will write our own data-scrambling algorithm, add a few transformations, and keep the source code private. Only the partner needs the formula. Outsiders don't know the algorithm, so they can't forge results."

This plan sounds secretive, yet it places trust in **the adversary not knowing how the system operates**. If the algorithm leaks through a client library, integration docs, logs, privileged staff, or application analysis, what condition does the platform have left to distinguish real messages from forged ones?

An alternative uses **HMAC with SHA-256**, a publicly specified and widely studied algorithm. The partner and server hold a **strong secret key**, never shared with unauthorized callers. The server verifies the authentication tag on every message. Even if an adversary knows the exact algorithm, they still cannot produce a valid tag for a new message simply from knowing how it is computed—provided the key, libraries, and usage are properly protected.

The difference is that the platform trusts a **secret key**, not a **secret algorithm**.

That is the heart of the **open design** principle: **a security design should remain secure even when how the mechanism works is known, except for explicitly defined secrets such as cryptographic keys**.

Within the **Open design** chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, this principle connects to **least privilege**, **secure defaults**, **defense in depth**, **fail-secure error handling**, defining **trust boundaries**, and evaluating architectural decisions before deployment.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish public algorithms, secret keys, public keys, nonces, salts, and peppers.
2. Explain why a system should not rely on hiding algorithms or URLs for security.
3. Choose standard mechanisms appropriate for encryption, message authentication, digital signatures, and password storage.
4. Design where keys are provisioned, used, stored, revoked, and rotated without leaking secrets across trust boundaries.
5. Evaluate a design under the assumption that "the adversary knows everything about how the mechanism works, except the key."
6. Build test cases demonstrating that protection rests on keys and proper verification rules rather than hidden implementation tricks.

## 2. Two Very Different Things: Algorithm vs. Key

### 2.1. An Algorithm Is a Processing Rule

A **cryptographic algorithm** specifies how data is transformed or verified. Examples:

- **AES-GCM:** an authenticated encryption mode that can protect confidentiality and detect tampering when used properly.
- **HMAC-SHA-256:** computes and verifies a message authentication code using a shared secret key.
- **Ed25519:** a digital signature scheme: sign with a private key and verify with a public key.
- **Argon2id:** a password-hashing function with configurable computational cost for safer password storage compared to fast general-purpose hashes.

Algorithm names, specifications, structure, and basic usage are not secrets you can rely on to protect a system. Publicly studied standard mechanisms help experts spot flaws, test assumptions, and improve implementations.

### 2.2. A Key Is Secret Data Used Inside the Mechanism

A **secret key** is the value a system must protect and supply as input to the appropriate cryptographic mechanism. For instance, many applications use symmetric keys for encryption or HMAC. Only the parties required to perform the operation should possess the corresponding secret value.

Two systems can both use AES-GCM while holding different keys. Knowing how AES-GCM works does **not** equate to knowing a specific system's key.

```text
Same public algorithm:
  Encrypt(plaintext, key_A, nonce_A) -> ciphertext_A, tag_A
  Encrypt(plaintext, key_B, nonce_B) -> ciphertext_B, tag_B

Different keys or nonces produce different outputs.
Protection depends on the algorithm, key, nonce, management, and proper usage.
```

This example is conceptual: with AES-GCM, nonces must follow strict rules; **never reuse the same nonce under the same key**. Even a strong key cannot save an improperly used encryption mode.

### 2.3. Values Often Confused with Secret Keys

| Component | Must It Be Secret? | Role |
| --- | --- | --- |
| **Algorithm name and specification** | Normally **no** | Defines rules for encrypting, signing, or verifying |
| **HMAC/AES symmetric key** | **Yes** | Secret value used to compute tags or encrypt/decrypt |
| **Private key** | **Yes** | Used to sign or perform protected asymmetric operations |
| **Public key** | **No** | Used to verify signatures or perform corresponding public operations |
| **Nonce/IV** | Usually does not need secrecy | Provides uniqueness for a single cryptographic invocation; requires uniqueness/randomness rules per algorithm |
| **Password salt** | **No** | Per-password value preventing identical outputs and resisting precomputed lookup tables |
| **Password pepper** | **Yes** | Optional extra secret, if used, must be managed separately from the hash store |
| **Bearer access token** | **Yes**, while valid | Anyone holding the token can exercise its granted permissions, subject to validation checks |
| **Source code, endpoint names** | Should not be treated as cryptographic secrets | May be internal information to govern, but never replace keys and authorization |

**Not every random-looking string is a cryptographic key.** UUIDs, unpredictable filenames, or session IDs can serve as identifiers or tokens in certain designs, yet their security value depends on purpose, entropy, permission scope, lifetime, and actual verification logic.

## 3. Open Design and Kerckhoffs's Principle

Often expressed in the spirit of **Kerckhoffs's principle**: a cryptosystem must remain secure even if an attacker knows how it works, so long as they lack the required secret key.

This is a **design principle and threat model**, not a guarantee that every public algorithm is safe. A public algorithm with known weaknesses must still be avoided. A standard library used incorrectly can still leak data.

### Designing to Withstand Adversaries Knowing How It Works

Assume an attacker can know:

- API routes and methods.
- How authentication tags are computed, algorithm choices, message formats, and encryption rules.
- How the system distinguishes `ALLOW`, `DENY`, and `UNAVAILABLE`.
- Storage models, webhook flows, and general business conditions.
- Client code or logic distributed to browsers/mobile apps.

The system must still preserve its invariants: attackers cannot forge valid messages without the key, cannot access out-of-scope data, cannot escalate privileges simply by knowing a URL, and cannot bypass checks by modifying client-sent fields.

**Open design does not force publishing every configuration, infrastructure detail, key, or operational datum.** Organizations can keep internal details private for operational security and privacy. The core requirement is that **hiding those details must never be the sole condition keeping the system secure**.

### What Is "Security Through Obscurity" Good For?

Not advertising admin hostnames publicly, minimizing server banners, or omitting internal details from error messages can make reconnaissance harder. These can serve as **supporting measures**.

However, if a resource is protected solely because "nobody knows the path," exposing that path leaves no real control behind it. You need proper **authentication, authorization, scope limits, and data protection**.

## 4. Comparing Two Webhook Protection Designs

Suppose an external grading service sends JSON containing `submissionId`, `result`, and `score` to the platform.

### Option A — Keeping a Custom Formula Secret

```text
Partner constructs payload
   ↓
Applies unpublished "special" formula
   ↓
Sends to /api/grading/result-secret
   ↓
Server reverses formula and trusts the payload is genuine
```

Dangerous assumptions:

1. Anyone who sees how payloads are built can replicate payload creation.
2. Hard-to-guess endpoint names do not authenticate the sender.
3. Base64 encoding, string reversal, XOR with a hardcoded constant, or format obfuscation are **not** reliable authentication mechanisms.
4. If the algorithm leaks, recovery may require rewriting logic on both sides.
5. Security is hard to prove because the scheme has never been broadly reviewed.

If a custom formula actually incorporates a true secret key yet relies on a homegrown algorithm, you still must prove the algorithm secure. **Having a key does not validate a weak algorithm.**

### Option B — Public Algorithm, Secret Key

```mermaid
sequenceDiagram
    participant P as Grading Partner
    participant A as Webhook API
    participant K as Secret Store / KMS
    participant D as DB and Business Logic
    P->>P: Compute HMAC per public spec with secret key
    P->>A: Timestamp + raw body + HMAC signature
    A->>K: Fetch or use authorized verification key
    K-->>A: Verification capability per policy
    A->>A: Verify signature and time window
    A->>A: Check duplicate events and business rules
    A->>D: Update only valid job/submission
    A-->>P: Return processing outcome
```

In this model, parties can openly document that messages are signed with **HMAC-SHA-256**. What must be protected are the **shared key**, identity of key holders, grade-update policies, and related sensitive data.

**What does HMAC prove?** When the key is held only by authorized parties, a valid tag provides evidence that the corresponding content was produced by a key holder and was not unintentionally altered. It does **not** identify which individual among multiple key holders created the message; nor does it prove by itself that `submissionId` is right, the job is still valid, or the score satisfies business rules.

Therefore, beyond cryptographic checks, the server must verify object ownership, tenant, processing state, replay protection, and update permissions. **Knowing the key must not automatically grant authority to perform every business operation.**

## 5. Distinguishing Security Objectives and Matching Mechanisms

A common design mistake is expecting "one secret thing" to solve every problem. In practice, match each objective carefully:

| Objective | Conceptually Appropriate Mechanism | Must Stay Secret | Additional Checks Needed |
| --- | --- | --- | --- |
| **Data confidentiality at rest/in transit within design scope** | Authenticated encryption like AES-GCM; TLS in transit | Corresponding symmetric/private key | Nonce rules, tag handling, key management, endpoint scope, channel auth |
| **Message integrity and authentication between parties sharing a key** | HMAC-SHA-256 | HMAC key | Replay protection, signed format, trusted source check, business rules |
| **Prove message was signed by private-key holder** | Digital signature like Ed25519 | Private key | Authentic public key distribution, key state, message validation |
| **Store and verify user passwords** | Dedicated password KDF like Argon2id with unique random salt | **User's password**; pepper if used | Cost parameters, auth policy, protection of credential store |
| **Identify caller and authorize resource access** | Authentication + authorization per actor/action/resource/context | Associated keys or credentials | Tenant, object rights, lifetime, revocation, checks on every access path |

### 5.1. Encryption Does Not Equal Authorization

A properly encrypted gradebook file can still leak if an API serves plaintext to any logged-in user. Encryption protects data within a scope, whereas authorization answers **who is allowed to ask the server to use the key and return the data**.

### 5.2. Signatures and HMAC Are Not the Same

With **HMAC**, both sides require the same secret; any party holding the key can compute a valid tag. With **asymmetric digital signatures**, the signer holds the private key while verifiers use the public key. This helps when many verifiers need to validate signatures without gaining the ability to create them.

However, blindly accepting a public key sent inside a request and verifying against it establishes no trust. The server must resolve that public key to **the right authorized partner/identity** from a trusted source.

### 5.3. Password Hashing Is Not Password Encryption

Do not store passwords using reversible encryption merely to compare them later. Typically, store **a value derived by a dedicated password-hashing function with a unique salt** and verify using the same mechanism. Human passwords often have low entropy, so a fast hash like plain SHA-256—even if the algorithm is public—is not a sound password-storage design.

The salt stored alongside the hash record **does not need to be secret**. If a pepper is used, the pepper is an additional secret that must be stored and operated separately from the hash database per policy.

## 6. What Must Stay Hidden vs. What Should Not Be Treated as Secret

### Data Set Requiring Protection

- Encryption keys and MAC/HMAC keys.
- Private signing keys.
- Client or workload secrets when authentication depends on them.
- Active bearer tokens, session cookies, recovery codes, and other authentication credentials.
- Recovery keys, root keys, and recovery material containing access secrets.

### Information That Must Not Serve as the Sole Security Barrier

- Endpoint names, admin paths, or database table names.
- Algorithm names, order of validation steps, or client-side code.
- Base64 strings, ad-hoc hashes over predictable inputs, or obfuscated payload formats.
- Resource UUIDs or job IDs when the API is still capable of checking user permissions.
- Self-asserted headers like `X-Internal: true` when clients can supply them and the server does not verify the origin.

**Important note:** Never publish keys or sensitive configs when explaining open design. "The design does not rely on hiding the algorithm" is completely different from "keys can go into docs, frontends, or logs."

## 7. Threat Model: Assuming the Adversary Knows How the System Runs

Review a security design with this thought experiment:

> If architecture diagrams, client code, data formats, algorithm names, and validation rules are all known to the adversary, which protective conditions must they still overcome to perform an unauthorized action?

For a webhook grade-update API, analyze:

1. **Assets:** grades, submission status, personal data, partner identity.
2. **Trust boundary:** external partner → public API → update logic → tenant-scoped DB.
3. **Attacker capability:** craft HTTP requests, alter JSON, replay old messages, inspect client code or public docs; but does not hold the shared key.
4. **Security invariant:** never update grades before verifying source, job, tenant, and processing state.
5. **Controls:** HMAC with dedicated secret key; timestamp validation, deduplication, job/tenant checks; narrow DB permissions for the webhook handler.
6. **Failure behavior:** missing signature, invalid signature, missing key, invalid payload, or policy failure must never update grades.
7. **Residual risk:** partner compromise, key leak, valid key holder sending erroneous business data, or parser bugs.

This combines **open design** with **least privilege**, **secure defaults**, **fail secure**, and **defense in depth**. A public algorithm never replaces the remaining layers.

## 8. Lifecycle Rules for Managing Secret Keys

Sound design must secure the full chain: **generation → provisioning → usage → storage → monitoring → rotation → revocation/destruction**. Keys are not automatically safe just because a standard algorithm is used.

| Stage | Design Rule | How to Verify |
| --- | --- | --- |
| **Generation** | Use an appropriate cryptographic random source; key length per algorithm requirements | Inspect key generation process; ensure no predictable values |
| **Provisioning** | Issue only to identities that genuinely need it; use protected distribution channels | Verify principals and permission scope |
| **Storage** | Use secret manager/KMS/HSM as appropriate; avoid hardcoding and committing to repos | Check configs, read permissions, and exposed secrets |
| **Usage** | Constrain operations, resources, environments, and purpose per key | Verify unrelated workloads cannot use the key |
| **Observability** | Monitor key access and verification failures without logging key values | Inspect filtered logs and observability access |
| **Rotation** | Clear key versioning, transition window, and old-key expiration | Test signing with new / verifying old during approved window |
| **Revocation** | Disable suspected compromised keys and assess affected messages/data | Run key-compromise drill; confirm old key is rejected |
| **Destruction** | Destroy per data policy and recovery needs | Audit copies, backups, and downstream dependencies |

### 8.1. Entropy Matters More Than Naming Something "Secret"

Setting `API_SECRET=company2026` does not turn a predictable string into a strong key. For symmetric cryptographic keys, use a library or key-generation service backed by a cryptographically secure random number generator and choose an appropriate key size for the algorithm.

For HMAC-SHA-256, a sufficiently strong random key is critical; do not use birthdates, company names, counters, or the hash of a weak password as a key just because the resulting hash looks long.

### 8.2. Never Reuse One Key for Every Purpose

Using a single key for webhook signing, file encryption, token signing, and multiple tenants creates a massive **blast radius** upon compromise. Separate keys by purpose, application, environment, and trust domain where appropriate.

For example:

```text
DO NOT:
  ONE_MASTER_SECRET -> webhook + session + encryption + all tenants

DESIGN INSTEAD:
  K_webhook_partner_A    -> verify partner A webhooks
  K_webhook_partner_B    -> verify partner B webhooks
  K_data_encryption      -> encrypt data via managed mechanism
  K_session_signing      -> sign sessions/tokens under separate contract
```

On some platforms, a root key may derive subkeys using an approved KDF instead of storing every key independently. Even then, **purpose separation and reviewed derivation rules** are required—never arbitrarily concatenate strings to form keys.

### 8.3. Never Put Secret Keys in the Frontend

JavaScript running in browsers, mobile app packages, and client-side code can all be read or inspected by device owners. A shared HMAC key embedded in a frontend **is no longer secret to that user**.

If a client needs to authenticate to an API, design appropriate sessions or tokens with scope and expiration; never embed server keys in client code to "hide" how requests are signed. If the app needs to verify signatures, distribute a trusted **public key** per design.

### 8.4. Key Storage vs. Permission to Invoke Key Operations

A KMS or HSM can prevent raw key extraction, yet if a compromised identity holds unrestricted permission to call sign/decrypt APIs, an attacker can still abuse **the key's usage capability**. Restrict IAM, purpose, resources, rate, and monitoring on sensitive operations.

**Keeping a key secret is not enough; permission to use the key must also follow least privilege.**

## 9. Practical Example: Verifying HMAC-SHA-256 for Webhooks

This section illustrates using a **public algorithm** with a **secret key**; it does not replace a full protocol specification. Suppose both parties agree to sign:

```text
signed_bytes = UTF8(timestamp_seconds + ".") || raw_request_body
signature   = HMAC_SHA256(secret_key, signed_bytes)
```

Upon receiving a request, the server does not trust the submitted signature. It recomputes the HMAC over the **exact received bytes** using the secret key configured for that partner, then compares safely.

```ts
import { createHmac, timingSafeEqual } from "node:crypto";

type SignedWebhook = {
  rawBody: Buffer;          // Raw HTTP bytes; do not re-stringify JSON.
  timestampSeconds: string; // Decimal epoch seconds string per protocol.
  signatureHex: string;     // Hex-encoded HMAC-SHA-256.
};

const MAX_SKEW_SECONDS = 300; // Policy example, not a universal constant.

function verifyWebhook(
  msg: SignedWebhook,
  secretKey: Buffer,
  nowSeconds: number
): boolean {
  // Check format and freshness. Timestamp alone does not fully prevent replay.
  if (!/^[0-9]+$/.test(msg.timestampSeconds)) return false;
  const ts = Number(msg.timestampSeconds);
  if (!Number.isSafeInteger(ts) || ts <= 0) return false;
  if (Math.abs(nowSeconds - ts) > MAX_SKEW_SECONDS) return false;

  // SHA-256 produces a 32-byte digest = 64 hex characters.
  if (!/^[0-9a-fA-F]{64}$/.test(msg.signatureHex)) return false;

  const signedBytes = Buffer.concat([
    Buffer.from(msg.timestampSeconds + ".", "utf8"),
    msg.rawBody
  ]);

  const expected = createHmac("sha256", secretKey)
    .update(signedBytes)
    .digest();
  const actual = Buffer.from(msg.signatureHex, "hex");

  return (
    actual.length === expected.length &&
    timingSafeEqual(actual, expected)
  );
}
```

**What this example gets right:** the `sha256` algorithm is dictated by server policy rather than client request; the key is not hardcoded in the function; the message is checked over raw bytes; timestamp and format are validated; and `timingSafeEqual` reduces timing-leak risk during comparison.

**What a production implementation still requires:**

1. Keys must be loaded from a protected source and mapped to the **right partner identity**; never trust a self-declared `partnerId` to pick an uncontrolled key.
2. Enforce HTTPS and body-size limits before verification to prevent excessive resource consumption.
3. Use raw body bytes consistently per both sides' spec; parsing and re-serializing JSON can alter key order, whitespace, or encoding.
4. Deduplicate events using an event ID or idempotency store with an appropriate retention window. Timestamps only **bound the window**; they do not block replays within that window.
5. Check job state, `submissionId`, tenant, result, and business permissions before updating grades.
6. When keys are missing, signatures fail, or the permission service errors, never treat the result as valid.
7. Never write raw requests containing sensitive data, secrets, or signatures into logs uncontrollably.

If you must prevent one partner from forging another's messages without sharing one key, use **per-partner keys** or an asymmetric signature design verified against trusted public keys.

## 10. Testing: Proving No Dependence on Algorithm Secrecy

An open-design-aligned test gives the tester the **public specification** of the mechanism, then verifies whether they can bypass protective conditions without keys or authorization.

| Test Case | Modification | Expected Outcome |
| --- | --- | --- |
| **H-01** | Valid partner signs exact body with in-window timestamp | HMAC valid; **must not** automatically update if job is invalid |
| **H-02** | Flip one byte of score after signing | Invalid signature; grade unchanged |
| **H-03** | Sign same body with a different key | Invalid signature |
| **H-04** | Omit signature, truncate, or send invalid hex | Fail-secure rejection, no privilege bypass |
| **H-05** | Send timestamp outside allowed window | Rejected per policy |
| **H-06** | Replay a valid message within the time window | Idempotency/replay control handles properly |
| **H-07** | Use partner A's signature under partner B's identity | Not accepted as a valid message from B |
| **H-08** | Valid HMAC, but `submissionId` belongs to another tenant | Business logic rejects; grade unchanged |
| **H-09** | Verification key missing or disabled | Does not default to accepting the message |
| **H-10** | Key rotated | New key works; old key valid only during approved transition window |

**Also verify side effects:** rejected webhooks must not record scores, enqueue grading tasks, emit data-bearing events, or trigger erroneous notifications. An HTTP `401`/`403` is insufficient if the action already ran before returning the error.

### Additional Checks When Using Encryption

For encrypted data, test modified ciphertext/tags, invalid nonces, wrong keys, out-of-context records, and missing-key states. Integrity must be verified through properly used authenticated encryption—never "if decryption fails, return raw data" or skip tag verification.

For AES-GCM, design and testing must enforce **never reusing a nonce with the same key**, since violation can severely compromise security. This illustrates clearly that **even a well-vetted algorithm requires correct usage**.

## 11. Key Rotation and Availability: Rotate Keys Without Changing Formulas

A security system built on a hidden algorithm often forces rewriting both the formula and code across systems whenever the formula leaks. With key-based mechanisms, you can **rotate keys** through a planned process while keeping the algorithm and protocol compatible.

For webhooks, for example:

1. Distribute the new key over a protected channel to the partner.
2. Specify the cutover time for signing with the new key; attach a key version identifier (`keyId`) if the protocol requires one.
3. Allow a short transition window accepting both old and new keys **per policy**.
4. Monitor usage ratios and detect callers that have not migrated.
5. Revoke the old key and stop accepting it after the cutoff.
6. Test in-flight tokens/jobs/messages and incident behavior for key exposure.

`keyId` usually **does not need secrecy**, yet you must never trust a caller merely claiming a `keyId` as authentication. It is only a hint selecting from keys **already bound by the server to an identity and policy**.

**If a key shows signs of compromise**, assess impact back to the earliest possible exposure time, not only from the present moment forward. For data-encryption keys, evaluate re-encryption or protecting existing data; for signing/HMAC keys, audit potentially forged messages and permissions.

### Algorithm Agility Also Needs Constraints

Systems need the ability to migrate algorithms as standards, libraries, or threat models evolve. However, **never let clients pick arbitrary algorithms via headers** and expect the server to comply blindly. Accept only a pre-configured allowlist of safe algorithms bound to each key/protocol to avoid confusion or security downgrades.

Protocols that accept `alg=none` or mix symmetric and asymmetric keys with mismatched semantics are examples of **integration bugs**, not evidence that public algorithms are insecure.

## 12. Combining Open Design with Secure Design Principles

| Principle | How It Reinforces Secret Keys Over Secret Algorithms |
| --- | --- |
| **Least privilege** | Grant key-usage permissions only to services, actions, and environments that strictly need them |
| **Secure defaults** | Missing or invalid keys/algorithms fail closed by default; never fall back to demo keys |
| **Fail securely** | KMS outages, signature failures, or missing keys must never turn into `ALLOW` |
| **Defense in depth** | Cryptographic checks + resource permissions + tenant scoping + replay protection + monitoring |
| **Minimize attack surface** | Keep secrets out of frontends; minimize key-admin APIs and public debug ports |
| **Economy of mechanism** | Prefer standard protocols and libraries with clear contracts over bespoke variants |
| **Complete mediation** | Every path to sensitive actions enforces matching checks, not only the primary webhook route |

For example, if a valid webhook HMAC grants permission to update grades across **all** tenants, compromising one partner key impacts the entire platform. Sound design scopes keys per partner, job, tenant, and operation; the webhook-processing identity should also lack database admin privileges.

## 13. Case Study: From Secret Algorithm to Verifiable Mechanism

### 13.1. Initial Design

A team builds a mobile app for instructors. The app computes an "auth code" via a custom sequence of transforms over `courseId`, `timestamp`, and hardcoded constants. The server uses the same formula to decide whether to export grade sheets. The team believes app obfuscation prevents discovery.

**Key risks:**

- The algorithm and constants reside in user-distributed apps and can be extracted.
- Once the formula is known, actors can forge codes for other resources.
- The scheme does not prove the caller holds permission for a specific class.
- Changing it requires updating both clients and servers, making old versions hard to revoke.
- The algorithm name or obfuscation layer acts as a "key," with no secret lifecycle management.

### 13.2. Proposed Design

```mermaid
flowchart LR
    APP["Client app"] -->|"Scoped session/token"| API["Grade Export API"]
    API -->|"Authenticate identity"| AUTH["Standard auth mechanism"]
    API -->|"actor + action + course + tenant"| POL["Policy: resource permissions"]
    API -->|"Valid job"| Q[("Queue")]
    Q --> W["Least-privilege worker"]
    W --> DB[("Tenant-scoped gradebook")]
    W --> ST[("Private report store")]
    API -->|"Download after authz check"| ST
    KEY["Server-side key management"] -.->|"Only services requiring use"| API
```

In the new design:

1. **The client holds no server keys.** Users authenticate through an appropriate mechanism; tokens or sessions are verified at the API.
2. **The API decides by user–action–course–tenant**, not by an ability to compute a code from `courseId`.
3. **Standard cryptography** is used wherever signing, authentication, or encryption is needed; keys are protected server-side.
4. Workers run under dedicated narrow identities; report storage is private and downloads pass through authorization checks.
5. When key or permission verification fails, the API does not allow data export.

### 13.3. Risk → Principle → Control → Evidence Matrix

| Risk | Principle | Design Control | Evidence |
| --- | --- | --- | --- |
| App formula leaks, users forge codes | Open design | Never use custom formulas as proof of authority; authenticate and authorize server-side | Reading client code still cannot call out-of-scope APIs |
| Hardcoded constants extracted | Secret management, least privilege | Never embed server keys in clients; use managed secret source | Bundle/app inspection and key-access permissions |
| Instructor exports another class | Complete mediation | Enforce resource and tenant permissions at API | Same-tenant other class and cross-tenant tests denied |
| Compromised worker reads/edits all grades | Least privilege, defense in depth | Dedicated workload identity, restricted DB rights | Attempts to edit grades or read out-of-scope data fail |
| KMS or policy service failure causes API to allow | Fail securely | Proceed only with valid authn/authz evidence | Fault injection: no job created, no data returned |
| Reports stored at public URLs | Secure defaults | Private storage, authorized and time-bound download paths | Bucket checks and unauthenticated direct downloads denied |

**Trade-off:** requires managing identities, keys, resource permissions, and rotation processes. However, these responsibilities are explicit, testable, and independently maintainable rather than buried in a private formula understood by only a few people.

## 14. When Must Internal Information Still Stay Private?

Do not confuse open design with publishing every engineering detail. Some information warrants restricted access:

- Keys, tokens, and authentication material.
- Connection configs, admin accounts, and recovery details.
- Personal data, sensitive logs, and system specifics that raise risk if disclosed.
- Details of unpatched vulnerabilities under a coordinated disclosure process.

However, controls **must stay effective if non-mandatory secrets become known**. For instance, an admin API must allow actions only with valid identity and permissions; hiding the URL is an extra layer, never the deciding layer.

Public error messages should likewise omit secrets, stack traces, environment variables, or keys. Suppressing error internals is data-leakage minimization and **does not conflict with publishing security principles and algorithms**.

## 15. Architecture Review Process Under Open Design

### Step 1 — State Protection Objectives Clearly

Do you require confidentiality, integrity, origin authentication, replay resistance, or resource authorization? Never write vaguely "encrypt for safety."

### Step 2 — Inventory Values Treated as Secrets

Separate genuine secrets from algorithms, paths, request formats, frontend code, and predictable parameters. Every secret needs an owner and a protection process.

### Step 3 — Assume All Non-Secret Components Are Known

If an adversary knows the signature format and client code, does the mechanism still block forgery? If they know a valid `jobId`, do they still need permission over the job?

### Step 4 — Select Standard Mechanisms Fit for Purpose

Prefer maintained, properly evaluated algorithms and libraries; define modes, parameters, nonce rules, keys, and error handling. Never build a custom cipher merely to avoid dependencies.

### Step 5 — Design the Secret Lifecycle

Key generation source, storage location, allowed principals, environment isolation, rotation, revocation, backup, and recovery plans must be explicit.

### Step 6 — Add Business Constraints

A valid authentication tag never replaces tenant, class, and job-state authorization. Only authorized operations reach sensitive data.

### Step 7 — Test Normal and Failure States

Test invalid signatures, tampered bodies, wrong keys, replays, expired keys, revoked permissions, KMS failures, and cross-tenant data. Check **side effects**, not just HTTP status codes.

### Step 8 — Record Residual Risk and Operational Decisions

If a partner key is compromised, how will the system detect and revoke it? If tokens remain valid until expiry, what revocation window exists? Is there an isolation or key-switch plan?

## 16. Practice Exercise: Which Secret Needs Protecting?

A platform uses the following designs:

1. Admin endpoint sits at `/x73j9/admin`; anyone knowing the URL can call it without authentication.
2. Grade records are encrypted with AES-GCM using a key stored in frontend source code.
3. Webhooks are signed with HMAC-SHA-256, using randomly generated keys stored in a secret manager; however, there is no replay protection.
4. User passwords are hashed with SHA-256 and a single fixed shared salt.
5. Partners use Ed25519 and keep their private keys; the server checks signatures with an authenticated public key bound to the partner.

**Task:** For each design, distinguish the algorithm, the secret, weaknesses, consequences, and missing controls. Explain which case follows open design yet lacks another security requirement.

### Comparison Hints

| Design | Assessment | What to Fix or Verify |
| --- | --- | --- |
| Secret admin URL | Relies on obscurity, lacks access control | Enforce authentication, authorization, and path restrictions; never treat URLs as proof of permission |
| AES-GCM + key in frontend | Algorithm fits some objectives, yet **the key is no longer secret** | Keep keys on an authoritative server; design key permissions, nonces, tag handling, and protection scope |
| HMAC + well-managed key | Aligns with open design, yet lacks replay protection | Add event ID/idempotency, timestamp, job/tenant checks, and state checks |
| SHA-256 + shared salt | Fast hash and shared salt are inadequate for password storage | Use a dedicated password KDF like Argon2id with unique salts and proper cost parameters |
| Ed25519 + trusted public key | Fits asymmetric signature model | Verify exact signed contents, partner key binding, expiration, and business rules |

### Extension Question

If a webhook-signing service is compromised while its key cannot be extracted from the KMS, is the system completely secure?

**Hint:** No. Depending on workload permissions, an attacker may still ask the KMS to **perform signing operations**. You must constrain invocation rights, volume/time windows, and operation scope; monitor anomalies; and protect business conditions. Preventing key extraction reduces only some risk paths.

## 17. Pre-Deployment Checklist

- [ ] Are objectives precisely defined: confidentiality, integrity, origin authentication, replay resistance, or authorization?
- [ ] Does the design remain secure if adversaries know algorithms, client code, and message formats?
- [ ] Does any mechanism rely solely on URL names, obfuscation, or custom formulas to grant permissions?
- [ ] Are algorithms, modes, and libraries suitable for the objective and properly evaluated/maintained?
- [ ] Are secret keys, public keys, nonces, salts, peppers, and bearer tokens distinguished in their proper roles?
- [ ] Are keys generated from an appropriate random source with valid sizes and settings?
- [ ] Are secrets absent from source code, frontends, logs, and out-of-scope shared documentation?
- [ ] Are keys separated by purpose, environment, and partner/tenant where needed?
- [ ] Are key-usage and KMS permissions scoped under least privilege?
- [ ] Are rotation, revocation, monitoring, and key-compromise response processes in place?
- [ ] Are tags/signatures bound to the exact object, raw message, source identity, and context?
- [ ] Do sensitive operations enforce replay protection and idempotency?
- [ ] Do cryptographically valid messages still undergo business/tenant authorization?
- [ ] Do missing keys, bad signatures, or dependency failures default to denial rather than opening access?
- [ ] Are tampering, wrong keys, expiration, revoked permissions, and side effects on rejection tested?
- [ ] Are residual risks documented with clear owners?

## 18. Key Takeaways

**Secret key vs. secret algorithm**: the algorithm is **the processing rule that can be published and verified**; the key is **the concrete secret that must be properly generated, protected, authorized, rotated, and revoked**. An open-design architecture does not hide formulas, routes, or source code in place of real security controls. Instead, it uses vetted mechanisms, protects keys and key-usage rights, validates data and business policies at proper trust boundaries, and fails safely when dependencies break. As a result, the system can be reviewed, tested, and maintained without treating **the attacker's ignorance** as its primary defense.
