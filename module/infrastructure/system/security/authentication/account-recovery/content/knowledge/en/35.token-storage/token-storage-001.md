# Hashed token storage

## 1. Why the database should not keep raw tokens

A recovery token is a secret that can grant permission to change a password or continue an MFA, passkey, or authentication device recovery flow. If the raw token is stored in the database, anyone who can read the table, a backup, or a diagnostic export can take an unexpired token and attempt to use it directly.

Hashed token storage is the practice of storing a one-way verification value of the token instead of the secret itself. When a user presents a token, the server recomputes the verification value and compares it against the stored data. The server does not need to recover the original token to perform this step.

OWASP requires recovery tokens to be generated using a cryptographic random source, sufficiently unpredictable, bound to the user, securely stored, and invalidated after use. This article details storage for high-entropy random opaque tokens; the choice of hash function below depends on that assumption. [Source: OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#general-security-practices).

## 2. Distinguishing tokens, hash values, and record identifiers

| Value | Purpose | Allowed to be used as a token? |
| --- | --- | --- |
| Raw token | Secret sent over an accepted recovery channel | Yes, within the issued scope and lifetime |
| Token hash or verifier | Verify the token presented by the user | Must not be accepted directly |
| Token ID | Record identifier for processing and tracing | No |
| Recovery transaction ID | Identify the recovery request | No |

One bug that defeats the benefit of hashing is allowing an endpoint to accept both the raw token and the token hash. If merely sending the value read from the `token_hash` column suffices to continue recovery, that column has become a new bearer credential.

Base64, Base64URL, and hex are byte encodings, not one-way protections. Storing `Base64(token)` still allows recovering the token. Keyed encryption protects under a different model: anyone with decryption access can retrieve the secret, whereas a hashed verifier is designed only for comparison.

For tokens that only need verification, do not add a “view token again” capability for support staff. When resending is needed, issue a new token under a defined replacement or parallel policy.

## 3. Choosing a hash function based on input entropy

The output length of SHA-256 does not prove that the input is unpredictable. A six-digit code has only one million possibilities, regardless of whether hashing it produces a 256-bit output.

| Secret type | Characteristics | Storage design direction |
| --- | --- | --- |
| Opaque token of 32 cryptographically random bytes | Very large secret space if generated from a proper source | SHA-256 can be used as the verifier under this article's model |
| Short OTP/PIN code | Few possibilities, easy to exhaustively search with a plain verifier | Needs a design tailored against offline guessing, secret keys where appropriate, and online attempt limits |
| User-chosen password | Uneven distribution, often guessable | Use an appropriate password storage mechanism with salt and a costly password hashing function |

A token generated from 32 random bytes has up to 256 bits of entropy, provided the random source and the entire generation pipeline preserve that quality. An unpadded 43-character Base64URL representation preserves the secret bytes; encoding does not add entropy on its own.

In this design, fast SHA-256 is acceptable because an attacker holding the verifier would still have to search through a vast random token space. This is not a reason to use SHA-256 directly for passwords. OWASP explicitly states that passwords require an appropriate slow hashing function and that fast SHA-256 is unsuitable for password storage. [Source: OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html#introduction).

If a token is generated from a timestamp, email, counter, or predictable source, hashing the output does not fix the secret generation design. Likewise, a short TTL and API rate limits do not prevent someone who has obtained a plain verifier from attempting offline guessing.

## 4. Salt, domain separation, and HMAC serve different roles

For a sufficiently strong and independent random token, a per-record salt is not mandatory to defend against dictionary attacks as it is for passwords. The token space already renders precomputed lookup tables impractical under this article's assumptions. If using a password-hashing library or a policy that requires a salt, you must still follow that mechanism's salt usage rules.

Domain separation adds a fixed context to the data being hashed to distinguish its usage. For example:

```text
verifier = SHA-256(
    ASCII("account-recovery:token:v1:") || secret_bytes
)
```

The prefix above is public data, not a pepper or secret key. It helps define the domain and algorithm version; it does not make a six-digit code harder to guess. Account, tenant, purpose, and transaction bindings still need to be checked from the authoritative data.

Another option is a keyed verifier:

```text
verifier = HMAC-SHA-256(K, domain || secret_bytes)
```

The key `K` must be kept separate from the token database and managed as a secret. In a model where only DB data leaks without the key leaking, an attacker cannot independently compute the HMAC verifier of guessed values. If the key also leaks or an uncontrolled service endpoint can compute HMACs, this benefit changes.

HMAC does not increase the token's entropy and does not replace attempt limits, TTL, or identity verification. Do not concatenate a key with data on your own and treat it as HMAC. If there are multiple variable-length context fields, use an unambiguous encoding format instead of ad-hoc string concatenation.

OWASP distinguishes a public salt from a secret pepper, requiring the pepper to be stored separately and protected in a secret vault or HSM. That secret-separation principle is also necessary when choosing an HMAC verifier for a token design. [Source: OWASP Password Storage — Peppering](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html#peppering).

## 5. Issuance and verification flow

```mermaid
sequenceDiagram
    participant S as Recovery Service
    participant D as Token store
    participant C as Recovery channel
    participant U as User
    S->>S: Generate secret with CSPRNG
    S->>S: Compute verifier from secret
    S->>D: Store verifier, binding, expiry, and state
    D-->>S: Commit succeeded
    S->>C: Send raw token over allowed channel
    C-->>U: Receive token
    U->>S: Present token with request context
    S->>S: Validate format, compute verifier
    S->>D: Find and lock matching record
    S->>S: Check binding, expiry, state, and proof
    S->>D: Consume token alongside authorized change
```

The raw token still has to exist temporarily where it is generated, on the delivery channel, and on the user side. The goal is to reduce persistent copies and access to the secret, not to claim the secret never appears in memory.

The token generation helper returns the secret to an internal delivery component. A public API accepting a “forgot password” request must not return the token to whoever just entered an account name; doing so would bypass the channel that proves control of the email or recovery method.

## 6. Java example for a 32-byte random token

The class below illustrates token generation and verification. It does not include database queries, recovery authorization checks, or single-use handling.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;

public final class RecoveryTokenCodec {
    private static final int SECRET_BYTES = 32;
    private static final int DIGEST_BYTES = 32;
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Base64.Encoder ENCODER =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder DECODER = Base64.getUrlDecoder();
    private static final byte[] DOMAIN =
            "account-recovery:token:v1:"
                    .getBytes(StandardCharsets.US_ASCII);

    private RecoveryTokenCodec() {
    }

    public static String generateRawToken() {
        byte[] secret = new byte[SECRET_BYTES];
        RANDOM.nextBytes(secret);
        try {
            return ENCODER.encodeToString(secret);
        } finally {
            Arrays.fill(secret, (byte) 0);
        }
    }

    public static byte[] verifierOf(String rawToken) {
        byte[] secret = decodeCanonical(rawToken);
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            digest.update(DOMAIN);
            return digest.digest(secret);
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("SHA-256 unavailable", exception);
        } finally {
            Arrays.fill(secret, (byte) 0);
        }
    }

    public static boolean matches(String candidate, byte[] storedVerifier) {
        if (storedVerifier == null || storedVerifier.length != DIGEST_BYTES) {
            return false;
        }
        try {
            byte[] calculated = verifierOf(candidate);
            return MessageDigest.isEqual(storedVerifier, calculated);
        } catch (IllegalArgumentException invalidFormat) {
            return false;
        }
    }

    private static byte[] decodeCanonical(String token) {
        if (token == null || token.length() != 43
                || !token.matches("[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException("Invalid token format");
        }
        byte[] secret = DECODER.decode(token);
        if (secret.length != SECRET_BYTES
                || !ENCODER.encodeToString(secret).equals(token)) {
            Arrays.fill(secret, (byte) 0);
            throw new IllegalArgumentException("Invalid token format");
        }
        return secret;
    }
}
```

`SecureRandom` provides a random source suitable for cryptographic purposes; do not replace it with `Random` or self-seed with the current time. Each verifier calculation creates its own `MessageDigest` instance to avoid sharing in-progress hash state across requests. [Source: Java SecureRandom](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/SecureRandom.html), [Java MessageDigest](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/MessageDigest.html).

Both sides hash the exact 32 secret bytes after decoding, not a full URL or a string that has been trimmed or lowercased. Canonical representation checks eliminate alternative encodings of the same input bytes. Base64URL is case-sensitive.

`MessageDigest.isEqual` is used to compare two fixed-length digests; do not write a loop that exits immediately at the first differing byte. That alone does not make the entire HTTP endpoint constant-time: DB queries, missing records, and processing branches can still differ. [Source: Java MessageDigest.isEqual](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/MessageDigest.html#isEqual(byte%5B%5D,byte%5B%5D)).

`Arrays.fill` only clears the byte arrays directly held by this code. `String` tokens, runtime copies, or delivery-channel copies may still exist; this example does not guarantee wiping every trace of the secret from Java memory. Avoid placing the token in objects with an automatic `toString()` or logging helper parameters.

## 7. Storage record design

A record may include:

| Field | Role |
| --- | --- |
| `id` | Internal identifier, used for auditing and updates |
| `tenant_id`, `account_id` | Subject and management scope |
| `recovery_transaction_id` | Binding to the exact recovery process |
| `purpose`, `allowed_step` | Restricts permitted actions |
| `verifier` | 32-byte binary digest in the SHA-256 example |
| `verifier_scheme` | For example `SHA256_RECOVERY_V1` |
| `key_version` | Needed only when the verifier scheme uses a versioned key |
| `created_at`, `expires_at` | Issuance and expiration timestamps |
| `status`, `consumed_at` | Single-use control and tracking |

The digest can be stored in binary or hex form with a clear format contract. SHA-256 produces 32 bytes; a full hex representation requires 64 characters. Do not truncate to a few characters to save column space or compare only a prefix of the digest.

Do not add a fallback `raw_token` column for “easy debugging.” The verifier value should not be exposed publicly either: it can assist offline guessing if the secret type is weak and allows correlating data across copies.

Algorithms and versions are managed by the server. Callers must not be able to send `scheme=none`, select an old version, or force the backend to try arbitrary algorithms.

## 8. Finding records by digest or by selector

There are two common models to choose explicitly:

| Model | Lookup approach | Key considerations |
| --- | --- | --- |
| Lookup by digest | Compute the verifier and query an appropriate index | Convenient for deterministic verifiers of high-entropy tokens |
| Selector and secret | Use the selector to find the row, hash the secret, and compare | Selector carries no authority; helps locate records with per-row salt or specific key versions |

With digest lookup, appropriate tenant, purpose, and transaction constraints must be added. Finding a row only proves a record matches the verifier; it does not prove remaining permission to use it.

With the `selector.secret` model, the selector can be a random identifier that carries no authority. Only store the verifier of the secret portion and the required metadata. Knowing the selector, token ID, or recovery transaction ID must not allow skipping secret verification.

If using a per-row salted hash function, you cannot precompute a single digest and look it up the way unsalted SHA-256 does. You must locate the exact record via a selector or other context before calling the library's verification function. Do not scan the entire table and run a CPU-intensive cryptographic check on every row.

## 9. A matching verifier still requires authorization and single-use checks

The token acceptance flow needs to combine these conditions:

```text
verifier matches
AND matching tenant, account, and transaction
AND matching purpose and step
AND token not yet used, revoked, or superseded
AND server time has not reached expires_at
AND recovery transaction is still active
AND additional evidence and policies are satisfied
```

Token consumption and the security change require an atomic decision on a shared source of state. Two concurrent requests with the valid token must not both change the password simply because each read `status = ISSUED` before writing.

One approach is to lock the token record and related transaction, recheck time and state after acquiring the lock, apply the authorized change, and mark the token consumed in the same transaction. If the operation spans multiple services, a durable execution protocol and proper idempotency are required; a digest comparison does not provide that atomicity.

A token valid for password reset does not automatically grant permission to remove MFA or register a new passkey. Good storage reduces secret exposure risk, but does not raise the assurance level of the identity verification method.

## 10. Do not create raw token copies in auxiliary systems

If the primary table holds only hashes while other places retain the plaintext secret, the exposure surface remains large. The entire path of the token must be reviewed:

- Request logs of reverse proxies, application servers, and APM.
- Email or SMS contents sitting in queues, outboxes, and dead-letter queues.
- Browser history, URL referrers, and analytics tools on the recovery page.
- Caches, traces, crash dumps, backups, and support exports.

When a token must be kept for asynchronous delivery, that delivery data is a separate secret store: only the delivery component may read it, retention must be short, contents must be protected, and keys must be properly managed if encrypted. Once delivery or retry needs end, clean it up per policy rather than keeping it indefinitely.

Do not log full URLs or bodies containing tokens. Masking values at the application layer is insufficient if a proxy or observability tool already recorded them upstream. Audits should use internal token IDs and controlled correlation IDs instead of tokens or digests.

Storing hashes does not protect a token already exposed in a mailbox or browser. Secure delivery channels, avoiding URL leakage, and session controls remain separate parts of the recovery flow.

## 11. Key rotation, algorithm changes, and data recovery

If only verifiers are stored, verifiers cannot be recomputed under a new algorithm or key from an original token the system no longer retains. Hashing an old digest with a new key must not be treated as equivalent to computing a new verifier over the original secret.

For short-lived tokens, one strategy is to issue new tokens under the current scheme, accept the old scheme only during a bounded transition window, and then revoke or let them expire. With HMAC, store `key_version` to select the exact allowed key; do not try an ever-growing list of keys on every request.

If a verification key is compromised, allowing all old tokens to keep working may be inappropriate. The incident response procedure must identify affected tokens, revoke the corresponding authority, and reissue when users qualify.

Backups containing verifiers may still hold `ISSUED` state for tokens already used after the backup timestamp. Restoring a snapshot therefore risks resurrecting consumed authority. The recovery plan must preserve consumption/revocation markers from a suitable durable source, or invalidate affected tokens via a mechanism actually checked by the endpoint.

Token lifetimes must be stored as the absolute timestamps originally issued. Do not recalculate them as “now plus TTL” when loading a backup, as that would extend old secrets.

## 12. Limits of the protection model

Hashed storage primarily reduces the likelihood of obtaining usable tokens from reading stored data. It does not fully protect when an attacker has arbitrary write access to the token table: they could try replacing the verifier, subject, purpose, or state to match a token they know. Write permissions, DB access control, and anomaly detection are required.

If the application itself is compromised, raw tokens can be captured at generation time or when users submit them. If secrets have low entropy, plain hashes can still be guessed. If an endpoint accepts a digest as a token, the protection mechanism is defeated right at the protocol design level.

In the 32-byte random example, the persistent data used for verification is the verifier together with bindings, expiry, and state. The secret is sent over the right channel, verified on the server, and consumed according to the granted authority; every part must keep its proper role.
