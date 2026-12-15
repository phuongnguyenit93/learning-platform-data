# Binding Purpose, Context, and Time Windows by Protocol When Integrating EdDSA Signatures

> **Java 15 and modern JDKs:** JEP 339 introduced EdDSA digital signatures (Ed25519/Ed448) into Java. `java.security.Signature` verifies **a signed byte sequence** against a public key, but it does not automatically verify which business operation the message belongs to, who it is intended for, which tenant or resource applies, whether it is still valid, or whether it has been replayed. Those requirements must be **designed and enforced at the protocol layer**. This lesson focuses on secure signature acceptance criteria without relying on legacy or preview APIs.

## 1. Why Can a Mathematically Valid Signature Still Be Misused?

Suppose one system signs the string `approve=true` to approve an invoice. Another system uses the exact same string to grant user permissions. If both merely run Ed25519 `verify()` using the same accepted key, a signature legitimately created for **an invoice** can be **reused in a permission-granting context**.

The signature remains valid: the bytes were not modified, and the key is correct. Yet the business decision is wrong because **purpose is not bound**.

Similar scenarios include:

- A voucher from `tenant-A` applied to a `tenant-B` resource.
- An `APPROVE` command interpreted as `TRANSFER`.
- A request intended for `billing-service` submitted to `admin-service`.
- An old signature replayed after expiration or multiple times within the same validity window.
- A client-declared `keyId` used to select a key with different permissions.
- A properly signed request where the signer is not authorized to act on that resource.

Consequently, a request should be accepted only when:

~~~text
ACCEPT =
  signatureValid(signedBytes, trustedPublicKey)
  AND keyAndAlgorithmAllowed
  AND protocolAndPurposeMatch
  AND audienceTenantResourceActionMatch
  AND timeWindowValid
  AND replayNotPreviouslyConsumed
  AND businessAuthorizationAllowed
~~~

**Do not equate** `Signature.verify() == true` with "this action is authorized".

## 2. Three Layers to Distinguish: Signed Bytes, Signed Claims, and Verifier Policy

**Layer 1 — signed bytes:** the exact bytes passed to `Signature.update(...)`. Ed25519 protects those bytes, not context outside the input.

**Layer 2 — signed claims:** application values packaged inside the signed bytes: version, purpose, issuer, audience, tenant, action, resource, timestamps, nonce, and payload.

**Layer 3 — trusted policy:** the receiving service's expectations, derived from the endpoint, authenticated identity, key registry, execution permissions, clock, and anti-replay store. These expected values **must never be obtained by blindly trusting client-supplied claims**.

For example:

~~~java
// WRONG illustrative snippet: no independent purpose check.
String expectedPurpose = receivedPurpose;
boolean validPurpose = expectedPurpose.equals(receivedPurpose);
~~~

That condition is always true whenever the string is non-null. A meaningful check must compare against an independent policy:

~~~java
// Conceptually correct illustrative snippet, not a standalone program.
String endpointPurpose = "INVOICE_APPROVAL";
boolean validPurpose = endpointPurpose.equals(signedPurpose);
~~~

Even after signature verification succeeds, claims must still be **checked against policy**. A signature can prove that the signer **actually requested** a transfer, yet not prove the signer **is authorized** to transfer that amount.

## 3. Binding Purpose, Type, and Protocol Version

A protocol should distinguish the following concepts:

| Field | Role | Example |
| --- | --- | --- |
| `protocolVersion` | Specific format/semantics identifier | `billing.invoice.v1` |
| `purpose` | Reason the signature is used | `INVOICE_APPROVAL` |
| `messageType` | Message kind, schema | `InvoiceCommand` |
| `action` | Specific operation | `APPROVE` |
| `domain` | Stable context label for the signature | `com.example.billing/approve/v1` |

Not every project needs to split these into five separate fields; there must be enough separation that **two distinct functions can never accidentally accept the same signature as the same request type**.

### Application-layer domain separation

Instead of signing only the payload `approve=true`, place the domain label and purpose inside the **actual data being signed**:

~~~text
encode(
    domain = "com.example.billing/approve/v1",
    purpose = "INVOICE_APPROVAL",
    action = "APPROVE",
    payload = ...
)
      |
      v
Signature.update(encodedBytes)
~~~

A password-reset request must use a different domain/purpose and have **distinct validation rules**. This establishes contextual isolation even when the application uses Ed25519 everywhere.

**Note:** an application-layer domain string is simply part of the **signed message**, not the cryptographic context feature of the `Ed25519ctx` variant in RFC 8032. Do not alter the algorithm's math yourself; use standard `Signature.getInstance("Ed25519")`.

### Fields outside the signature are unprotected

If you sign only `body` and place `purpose` in an unsigned HTTP header, an attacker can alter the purpose while keeping the signature intact. This is not an Ed25519 bug; it is a **signed-bytes scope** bug.

## 4. Binding Issuer, Audience, Tenant, Resource, Action, and Key ID

A signed envelope can contain:

~~~text
issuer   = partner-A
audience = billing-service
tenant   = tenant-A
resource = invoice-42
action   = APPROVE
keyId    = partner-A-key-1
~~~

**Semantics and checks:**

- **Issuer:** the party/organization claiming to sign. The public key must be bound to the issuer via a trusted source.
- **Audience:** the intended receiving system. Reject messages addressed to another service.
- **Tenant:** data boundary and customer isolation. Must match the tenant authenticated from server context.
- **Resource:** the specific object targeted by the action. Must match the route, database record, and signer permissions.
- **Action:** must belong to the action set permitted for that key and identity.
- **Key ID:** a lookup label in the **trusted registry**, not proof of authority.

Example endpoint:

~~~text
POST /tenants/tenant-B/invoices/invoice-42/approve
~~~

If the signed claim specifies `tenant-A`, the request must be rejected when invoked in the context of `tenant-B`. A valid signature under tenant-A's key **does not** turn it into an action for tenant-B.

### Selecting the public key from a trusted registry

Conceptual configuration:

~~~text
trustedKeyRegistry[(issuer, keyId)] =>
  publicKey
  allowedAlgorithm = Ed25519
  allowedPurposes  = {INVOICE_APPROVAL}
  allowedAudiences = {billing-service}
  allowedTenants   = {tenant-A}
  keyState         = active
~~~

The verifier uses keys only from a trusted source. Never accept an arbitrary public key or `jku`/`x5u` URL supplied by the request to authenticate identity. Check algorithm allowlist, key usage, rotation/revocation state, and business-scope permissions.

Even when `keyId` is signed, the system must verify **that it maps to the expected public key, issuer, and permissions**. A client sending `keyId=admin` does not grant admin privileges.

## 5. Binding Time Windows: `issuedAt`, `notBefore`, `expiresAt`

These three fields have distinct meanings:

- `issuedAt`: issuance time declared by the signer.
- `notBefore`: earliest time the message may be accepted.
- `expiresAt`: time at which the message **becomes expired**.

Standardize on Unix epoch **seconds**, UTC. A typical policy:

~~~text
issuedAt <= now
notBefore <= now
now < expiresAt
issuedAt < expiresAt
notBefore < expiresAt
expiresAt - issuedAt <= maxTTL
~~~

With `expiresAt=1700000160`, at `now=1700000160` the message is already **expired** under the half-open interval `[notBefore, expiresAt)`.

### Always use the verifier's clock

~~~java
// Code snippet inside a method.
long now = java.time.Instant.now().getEpochSecond();
~~~

Never use a client-supplied timestamp as `now` to evaluate that same client's request. A timestamp inside a signed message does not carry its own trusted clock: the signature merely confirms the signer **signed that value**.

### Maximum TTL and clock skew

Even though `expiresAt` is signed, a signer could sign an expiration far beyond policy. The verifier should enforce `maxTTL` per purpose. If a distributed system requires clock skew tolerance, allow only **finite, deliberate skew**; sensitive actions should reject immediately at expiry with no grace period.

### Watch out for unit mismatches and overflow

`System.currentTimeMillis()` returns **milliseconds**, whereas `Instant.now().getEpochSecond()` returns **seconds**. Never compare the two directly. For timestamps parsed from untrusted input, validate bounds before subtracting or adding skew to avoid `long` overflow.

## 6. Nonce, Replay, and Idempotency

A valid signature can be re-submitted **verbatim**; verification will still pass because the message bytes and public key are unchanged.

To prevent replay:

1. Include a `nonce` or `requestId` **inside the signed data**.
2. Define the uniqueness scope, such as signer + tenant + purpose + nonce.
3. Only **mark the nonce as used after** signature, context, and time policies pass.
4. Use a state store with **atomic uniqueness**, preventing two concurrent requests from passing the check together.
5. Retain state at least for the replayable validity window; handle restarts, multi-node deployments, and clock skew.
6. Coordinate nonce consumption with business side effects using appropriate transactions/idempotency.

**Why is signing a nonce alone not enough?** An attacker can replay the exact same nonce + payload + signature. Only when the server **records that it has been processed** is the duplicate rejected or answered with the cached result per idempotency policy.

**Why not mark the nonce before verifying?** A forged request with a predictable nonce could poison the replay cache and block legitimate requests.

A local `HashSet` is suitable only for single-threaded/single-process demos; production requires a database unique constraint, transactional insert, or an appropriate atomic shared store.

## 7. Signed Envelope: Sign the Right Fields and Serialize Unambiguously

Example claims:

~~~json
{
  "protocol": "billing.invoice.v1",
  "purpose": "INVOICE_APPROVAL",
  "issuer": "partner-A",
  "audience": "billing-service",
  "tenant": "tenant-A",
  "resource": "invoice-42",
  "action": "APPROVE",
  "keyId": "partner-A-key-1",
  "issuedAt": 1700000100,
  "notBefore": 1700000100,
  "expiresAt": 1700000160,
  "nonce": "request-123",
  "body": {
    "amount": 100,
    "currency": "VND",
    "recipient": "account-7"
  }
}
~~~

This is an **illustrative structure**, not canonical JSON. Ed25519 signs **bytes**, not the abstract semantics of JSON: differences in key order, whitespace, escaping, Unicode NFC/NFD, newlines, or number formatting produce different signatures.

Two sound strategies:

- Sign **raw bytes** generated once, transmit `signedBytes` intact, and verify before parsing.
- Sign **canonical bytes** under a detailed mutually agreed standard/format with test vectors.

Never assume sorting keys + `toString()` yields standard canonical JSON.

### Why is framing required?

If field A and field B are simply concatenated:

~~~text
("ab","c")  -> "abc"
("a","bc")  -> "abc"
~~~

Two distinct pairs yield the exact same bytes. A simple binary format can write a UTF-8 byte `length-prefix` before each string, and timestamps as 64-bit integers. `String.length()` counts UTF-16 code units, **not** UTF-8 byte size. In Java, `DataOutputStream.writeInt`/`writeLong` are big-endian.

When taking a protocol to production, define versioning, maximum field lengths, nullability rules, canonicalization, safe parsing, and unknown-field handling.

## 8. Complete Java 17+ Example: Purpose, Audience, Tenant, Time Window, and Replay

File **`SignedProtocolDemo.java`**:

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.util.HashSet;
import java.util.Set;

public final class SignedProtocolDemo {
    private static final String PROTOCOL = "billing.invoice.v1";
    private static final long MAX_TTL = 300L;

    private static final class Message {
        final String purpose, issuer, audience, tenant;
        final String resource, action, keyId, nonce, body;
        final long issuedAt, notBefore, expiresAt;

        Message(String purpose, String issuer, String audience,
                String tenant, String resource, String action,
                String keyId, String nonce, String body,
                long issuedAt, long notBefore, long expiresAt) {
            this.purpose = purpose;
            this.issuer = issuer;
            this.audience = audience;
            this.tenant = tenant;
            this.resource = resource;
            this.action = action;
            this.keyId = keyId;
            this.nonce = nonce;
            this.body = body;
            this.issuedAt = issuedAt;
            this.notBefore = notBefore;
            this.expiresAt = expiresAt;
        }

        Message withBody(String changedBody) {
            return new Message(purpose, issuer, audience, tenant,
                    resource, action, keyId, nonce, changedBody,
                    issuedAt, notBefore, expiresAt);
        }
    }

    private static void writeString(DataOutputStream out, String value)
            throws IOException {
        byte[] data = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(data.length);
        out.write(data);
    }

    private static byte[] encode(Message m) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            writeString(out, PROTOCOL);
            writeString(out, m.purpose);
            writeString(out, m.issuer);
            writeString(out, m.audience);
            writeString(out, m.tenant);
            writeString(out, m.resource);
            writeString(out, m.action);
            writeString(out, m.keyId);
            out.writeLong(m.issuedAt);
            out.writeLong(m.notBefore);
            out.writeLong(m.expiresAt);
            writeString(out, m.nonce);
            writeString(out, m.body);
        }
        return bytes.toByteArray();
    }

    private static byte[] sign(PrivateKey key, Message m)
            throws GeneralSecurityException, IOException {
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(key);
        signer.update(encode(m));
        return signer.sign();
    }

    private static boolean accept(
            Message m, byte[] signature, PublicKey trustedKey,
            String expectedPurpose, String expectedAudience,
            String expectedTenant, String expectedResource,
            long now, Set<String> usedNonces)
            throws GeneralSecurityException, IOException {

        // Policy expectations are independent of request data.
        if (!expectedPurpose.equals(m.purpose)
                || !expectedAudience.equals(m.audience)
                || !expectedTenant.equals(m.tenant)
                || !expectedResource.equals(m.resource)
                || !"APPROVE".equals(m.action)
                || !"partner-A".equals(m.issuer)
                || !"partner-A-key-1".equals(m.keyId)) {
            return false;
        }

        // Demo timestamps are small-range epoch seconds.
        if (m.issuedAt < 0
                || m.notBefore < m.issuedAt
                || m.expiresAt <= m.notBefore
                || m.expiresAt <= m.issuedAt
                || m.issuedAt > now
                || now < m.notBefore
                || now >= m.expiresAt
                || m.expiresAt - m.issuedAt > MAX_TTL
                || m.nonce.isEmpty()) {
            return false;
        }

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(trustedKey);
        verifier.update(encode(m));
        if (!verifier.verify(signature)) {
            return false;
        }

        // DEMO: single-process, single-threaded.
        // Production requires an atomic/durable replay store.
        return usedNonces.add(m.nonce);
    }

    public static void main(String[] args) throws Exception {
        KeyPair pair = KeyPairGenerator.getInstance("Ed25519")
                .generateKeyPair();
        long now = 1_700_000_100L;

        Message message = new Message(
                "INVOICE_APPROVAL", "partner-A",
                "billing-service", "tenant-A",
                "invoice-42", "APPROVE",
                "partner-A-key-1", "request-123",
                "amount=100;currency=VND;recipient=account-7",
                now - 5, now - 5, now + 60);

        byte[] signed = sign(pair.getPrivate(), message);
        Set<String> consumed = new HashSet<>();

        System.out.println("first accepted: " + accept(
                message, signed, pair.getPublic(),
                "INVOICE_APPROVAL", "billing-service",
                "tenant-A", "invoice-42", now, consumed));
        System.out.println("replay rejected: " + !accept(
                message, signed, pair.getPublic(),
                "INVOICE_APPROVAL", "billing-service",
                "tenant-A", "invoice-42", now, consumed));

        System.out.println("purpose rejected: " + !accept(
                message, signed, pair.getPublic(),
                "PASSWORD_RESET", "billing-service",
                "tenant-A", "invoice-42", now, new HashSet<>()));
        System.out.println("audience rejected: " + !accept(
                message, signed, pair.getPublic(),
                "INVOICE_APPROVAL", "other-service",
                "tenant-A", "invoice-42", now, new HashSet<>()));
        System.out.println("tenant rejected: " + !accept(
                message, signed, pair.getPublic(),
                "INVOICE_APPROVAL", "billing-service",
                "tenant-B", "invoice-42", now, new HashSet<>()));
        System.out.println("resource rejected: " + !accept(
                message, signed, pair.getPublic(),
                "INVOICE_APPROVAL", "billing-service",
                "tenant-A", "invoice-99", now, new HashSet<>()));

        System.out.println("payload rejected: " + !accept(
                message.withBody(
                        "amount=900;currency=VND;recipient=account-7"),
                signed, pair.getPublic(),
                "INVOICE_APPROVAL", "billing-service",
                "tenant-A", "invoice-42", now, new HashSet<>()));

        System.out.println("expired rejected: " + !accept(
                message, signed, pair.getPublic(),
                "INVOICE_APPROVAL", "billing-service",
                "tenant-A", "invoice-42", now + 61, new HashSet<>()));
        System.out.println("not-before rejected: " + !accept(
                message, signed, pair.getPublic(),
                "INVOICE_APPROVAL", "billing-service",
                "tenant-A", "invoice-42", now - 10, new HashSet<>()));

        KeyPair stranger = KeyPairGenerator
                .getInstance("Ed25519").generateKeyPair();
        System.out.println("wrong key rejected: " + !accept(
                message, signed, stranger.getPublic(),
                "INVOICE_APPROVAL", "billing-service",
                "tenant-A", "invoice-42", now, new HashSet<>()));
    }
}
~~~

Compile and run on JDK 17+ with an Ed25519 provider:

~~~bash
javac SignedProtocolDemo.java
java SignedProtocolDemo
~~~

**Expected stdout:** (the two key pairs are generated independently using secure randomness; collision probability is negligible)

~~~text
first accepted: true
replay rejected: true
purpose rejected: true
audience rejected: true
tenant rejected: true
resource rejected: true
payload rejected: true
expired rejected: true
not-before rejected: true
wrong key rejected: true
~~~

Explanation:

1. **First attempt:** signed bytes and key match, context matches, `now` is inside the window, and the nonce is unused, so it is accepted.
2. **Second attempt:** the signature is still valid, but `consumed.add("request-123")` returns `false`, demonstrating the replay check.
3. **Wrong purpose/audience/tenant/resource:** the signature may be mathematically valid, but expected policy differs from the message, so it is rejected.
4. **Body modified from 100 to 900:** bytes no longer match the signed version, so signature verification fails.
5. **Expired:** `now+61` exceeds `expiresAt=now+60`; request is rejected.
6. **Not yet valid:** `now-10 < notBefore`, so it is rejected.
7. **Wrong key:** a different public key cannot verify the original private key's signature.

### Scope and demo limitations

- A fresh `KeyPair` is generated for testing. The verifier's public key is **assumed trusted**; production must retrieve it from an authenticated registry binding signer/keyId/permissions.
- `HashSet` is only a sequential single-process example. Production requires atomic durable state and idempotency coordinated with side effects.
- Fixed `now` makes stdout deterministic. Production obtains time from a trusted `Instant`/`Clock` and applies skew policy.
- `encode`'s binary format has ordering and length-prefixing, but lacks a parser, input bounds, max byte limits, null checks, Unicode normalization, version negotiation, and complete test vectors.
- `issuer`/`action`/`keyId` in `accept` are hardcoded to illustrate independent policy, not a scalable key management strategy.
- If the application performs long-running writes/transactions, recheck permissions, validity window, and resource state at commit time.

The same Ed25519 API has been available since Java 15 and does not require `--enable-preview`. On a JDK that supports target 15, you can verify:

~~~bash
javac --release 15 SignedProtocolDemo.java
~~~

## 9. Proper Order to Receive and Verify a Request

~~~text
1. Receive envelope, enforce size limits, and validate structure.
2. Determine endpoint and expected purpose/audience/tenant/resource.
3. Look up trusted public key from issuer/keyId allowlist.
4. Verify algorithm, key usage, and key status.
5. Verify exact signedBytes using Ed25519 Signature.
6. Compare signed claims against independent server-side context/policy.
7. Check issuedAt/notBefore/expiresAt/maxTTL against the verifier's clock.
8. Check authorization and business state.
9. Atomically consume nonce alongside the business operation.
10. Commit/return once (or satisfy idempotency policy).
~~~

Some **preliminary** checks such as length, schema, or an obvious audience mismatch can run before cryptographic verification to save resources, provided they cause no side effects and never trust unverified content. The **final accept** decision must always satisfy every condition.

Never mark a nonce as used before the signature is verified, as forged requests could poison the replay store.

## 10. Connecting Relevant Standards

### JWT/JWS: cross-token confusion

**RFC 8725 — JSON Web Token Best Current Practices** warns against tokens intended for one business purpose being accepted for another. Mitigations include:

- Verifying only allowed algorithms, binding each algorithm to key policy.
- Checking issuer `iss` and audience `aud` per endpoint.
- Using explicit token types such as `typ` or distinct profiles when needed.
- Designing **mutually exclusive validation rules** across token types.
- Never trusting `kid`, `jku`, or `x5u` from a request to fetch keys or access URLs arbitrarily (key confusion/SSRF risk).
- Checking timestamps, permissions, and revocation status per policy.

JWT/JWS is a separate standard format. Do not treat the binary encoder in this demo as JWT/JWS.

### HTTP Message Signatures

**RFC 9421 — HTTP Message Signatures** specifies a signature base over selected HTTP components along with metadata such as `created`, `expires`, and `nonce`. The verifier must ensure **all critical components are covered by the signature**, the key/algorithm are permitted, the time window is valid, and replay is controlled according to the threat model.

When implementing HTTP signatures, use RFC 9421's exact canonicalization/serialization and a tested library rather than inventing a custom variant with a similar name.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling only `Signature.verify()` and allowing the action | Valid signature, wrong business operation | Check context/time/authorization |
| Not signing `purpose` | Cross-function reuse | Signed purpose + independent expected purpose |
| Not signing `audience` | Request replayed to another service | Bind audience and match against endpoint |
| Not signing `tenant/resource/action` | Acts on wrong target | Signed fields and real permissions |
| Leaving `expiresAt` outside the signature | Expiration extended | Protect timestamps in signed bytes |
| Using client's `issuedAt` as current time | Client decides validity itself | Verifier clock |
| Not capping maximum TTL | Request stays valid too long | MaxTTL per purpose |
| Comparing epoch millis to epoch seconds | Broken time check | Consistent format/units |
| Not guarding clock skew or overflow | Window improperly widened | Bound inputs + finite skew |
| Signing nonce without persisting state | Replay is not blocked | Atomic nonce store |
| Marking nonce before verification | Replay store gets poisoned | Consume only after valid verification |
| Per-replica `HashSet` | Replay succeeds on another instance | Shared durable store / idempotency |
| Using attacker-supplied public key | Self-signed forgery verifies | Trusted key registry |
| Treating `keyId` as permission | Selector abused | Key policy and authorization |
| Missing schema/framing | Ambiguous field concatenation | Length-prefix / canonical encoding |
| Receiver serializes JSON differently from signer | Verification fails despite "same content" | Exact signed bytes |
| Trusting arbitrary token-declared algorithm | Algorithm confusion/downgrade | Explicit allowlist |
| Not separating JWT token types | Cross-token confusion | Distinct types and validation rules |
| Performing side effects before verify | Forged requests cause impact | Fail closed and commit after checks |

## 12. Testing Checklist and Exercises

Essential tests: happy path; payload modification; wrong purpose/audience/tenant/resource/action; wrong signer/key; revoked key; `now < notBefore`; `now == expiresAt`; excessive TTL; wrong timestamp unit/range; single replay and concurrent replay; unknown protocol version; malformed input; omitted signed field; differing UTF-8/Unicode/newline serialization; every verify/key/parser failure fails closed.

**Exercise 1.** Does a valid Ed25519 signature over `approve=true` prove by itself that it is an invoice approval command?

**Answer:** No. You must sign purpose/protocol/action and compare them against endpoint policy.

**Exercise 2.** `expiresAt` sits in an unsigned HTTP header. Can an attacker extend the expiration while keeping the signature valid?

**Answer:** Yes. The signature only protects bytes in the signature base; expiry must be included in the signed portion.

**Exercise 3.** A token has `audience=billing-service` but is sent to `inventory-service`. Is a valid signature check sufficient to accept it?

**Answer:** No. Audience mismatches; the `inventory-service` endpoint must reject it.

**Exercise 4.** A signature is valid, and the nonce was already processed earlier. May the business action execute again?

**Answer:** No. Replay/idempotency checks must prevent duplicate side effects.

**Exercise 5.** Why must you not set `expectedPurpose` to `receivedPurpose`?

**Answer:** That compares a field against itself without validating the expected context. The expected value must come from trusted policy.

**Exercise 6.** Can two tuples `("ab","c")` and `("a","bc")` be signed into identical bytes if simply concatenated?

**Answer:** Yes. Use canonical framing, such as length-prefixed UTF-8 for each field.

**Exercise 7.** Why is `keyId` in a request insufficient to decide whether the signer is authorized?

**Answer:** `keyId` is merely a key lookup hint. The key and issuer must be verified in a trusted registry, and signing permissions must be checked independently.

**Exercise 8.** Can a `HashSet` on each replica prevent replay system-wide?

**Answer:** No. You need shared atomic/durable uniqueness and concurrency handling.

**Exercise 9.** If a timestamp is signed, can the maximum TTL check be omitted?

**Answer:** No. A signer could sign an overly long expiration; the verifier needs a `maxTTL` policy and an independent clock.

**Exercise 10.** Should a JWT intended as an access token be accepted as a password reset token if its signature is valid?

**Answer:** No. Use distinct token types, audiences, issuers, and mutually exclusive validation rules per RFC 8725.

## 13. Standards and API References

- **JEP 339 — EdDSA in Java 15:** https://openjdk.org/jeps/339
- **RFC 8032 — EdDSA (Ed25519/Ed448):** https://www.rfc-editor.org/rfc/rfc8032
- **Oracle Java SE 17 — `Signature`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/Signature.html
- **Oracle Java SE 17 — `Clock`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html
- **RFC 8725 — JWT Best Current Practices:** https://www.rfc-editor.org/rfc/rfc8725.html
- **RFC 9421 — HTTP Message Signatures:** https://www.rfc-editor.org/rfc/rfc9421.html
- **RFC 7515 — JSON Web Signature (JWS):** https://www.rfc-editor.org/rfc/rfc7515

**Conclusion:** `Signature.verify()` only checks a signature over bytes against a public key. A secure protocol must include **protocol version, purpose, issuer/keyId, audience, tenant, resource/action, issuedAt/notBefore/expiresAt, nonce, and payload** in the signed bytes, and the verifier must compare them against **trusted policy and state**. Finally, verify time windows, signing permissions, and replay atomically before triggering side effects. That is the line between **"a valid signature"** and **"an authorized request"**.
