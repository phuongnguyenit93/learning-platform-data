# Random Token

## 1. What Is a Random Token?

A **random token** is a value generated from a sufficiently strong random source so that unauthorized parties **cannot feasibly predict or guess it**. In many systems, a token acts as a **bearer credential**: anyone holding a valid token can perform an action or access a resource within the scope granted to that token.

Common examples:

- **Session token:** represents an authenticated session; the browser sends it back to prove session access rights.
- **Password-reset token:** permits resetting a password within a short window, normally usable only once.
- **Email-verification token:** proves the user controls the email address that received the verification link.
- **Opaque API key:** grants an external application or integration access to an allowed set of APIs.
- **Opaque refresh token or authorization code:** participates in access re-issuance or exchange flows with protocol-specific constraints.
- **CSRF token, OAuth state, or nonce:** binds a request to an initiated session/flow, mitigating certain classes of forgery or replay.

**"Random" is not enough if a token is leaked, lacks an expiration, is not bound to the right purpose, or has overly broad permissions.** Protecting tokens requires combining cryptographic generation, secure delivery, controlled storage, scope/permission checks, rotation, revocation, and auditing.

This lesson belongs to the **Secure randomness** chapter of module `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS`. It connects **CSPRNGs**, symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, and the full key lifecycle from creation to destruction. A token can be an access secret, yet **not every token should be conflated with an AES key, DEK, KEK, or private signing key**.

After this lesson, you will be able to:

1. Distinguish **representation length** from **actual entropy** of a random token.
2. Use **`SecureRandom` in Java** to create strong tokens and encode them with Base64url.
3. Recognize secure vs. insecure tokens: `Random`, timestamps, UUIDs, guessable strings.
4. Design hashed token storage, verify purpose and expiration, and enforce **atomic one-time consumption**.
5. Distinguish opaque random tokens from **signed JWTs** and short OTP codes.
6. Plan **rotation, revocation, logging, and incident response**, including when KMS/HSM participates in secret protection.
7. Test a password reset or API key flow from issuance through revocation.

## 2. What Threats Do Random Tokens Mitigate?

Consider a password-reset URL:

```text
https://accounts.example/reset?token=...
```

If tokens are sequential strings like `100001`, `100002`, or built from email and current time, an attacker can predict unused values. If tokens are generated using a **cryptographically secure random source**, an attacker lacking the real token must search an astronomically large value space.

In terms of access control, this token is a **temporarily delegated capability**. Its security depends on two sets of conditions:

| Category | Question | Example |
| --- | --- | --- |
| **Unguessable** | Was the value independently generated via CSPRNG with sufficient entropy? | 32 random bytes for a reset token. |
| **Unabusable** | To whom was the token issued, for what purpose, when does it expire, and has it been revoked/consumed? | Resets only the exact target account's password, within 15 minutes, once. |

**A very long token is still insecure** if the issuer computes `SHA-256(email + timestamp)` and treats the 256-bit digest as 256 bits of entropy. A hash function cannot create entropy beyond a guessable input.

### 2.1. Online Guessing and Token Leakage Are Two Distinct Risks

- **Guessing tokens via API:** an adversary submits many candidate tokens to the system. Requires high entropy, rate limiting, anomaly detection, and authorization checks.
- **Direct token leakage:** the token appears in logs, URLs, browser history, email, config files, screenshots, or a compromised device. High entropy **does not stop someone who already saw the real token from using it**; requires short lifetimes, narrow scopes, anti-leakage controls, and revocation capabilities.

That is why **token size** and **token lifecycle** must be designed together.

## 3. CSPRNG, Entropy, and Token Length

A **CSPRNG (Cryptographically Secure Pseudorandom Number Generator)** is a pseudorandom generator designed so outputs are hard to predict for an adversary who does not know the internal secret state. A CSPRNG typically receives its seed from an operating system entropy source, then produces byte sequences suitable for cryptography.

In Java, the standard API is **`java.security.SecureRandom`**. Calls like `nextBytes(byte[])` draw bytes from the selected provider's random mechanism. With a modern JDK and proper platform configuration, `new SecureRandom()` is the standard way to request a CSPRNG.

Conversely, functions like `Math.random()` and `java.util.Random` are meant for simulations/ordinary tasks and **are unsuitable for creating bearer credentials needing unpredictability**.

### 3.1. Entropy Is Not Character Count

If a token consists of **\(n\) uniformly and unpredictably generated bits**, the ideal probability of guessing it in a single attempt is:

\[
P_{\text{success, one guess}} = \frac{1}{2^n}
\]

If an attacker makes \(q\) independent attempts within a large space, the approximate success probability is:

\[
P_{\text{success, q guesses}} \approx \frac{q}{2^n}
\]

For example, with a 128-bit token and \(10^9\) guesses, the ideal probability is roughly \(2.94\times10^{-30}\). These formulas **assume sufficiently strong actual entropy**, no token leakage, and no logic flaws allowing check bypasses.

| Token source | Theoretical entropy | Example representation | Notes |
| --- | ---: | --- | --- |
| **16-byte CSPRNG** | 128 bits | 22 unpadded Base64url chars | Often large enough for many properly scoped tokens. |
| **32-byte CSPRNG** | 256 bits | 43 unpadded Base64url chars | Good illustrative choice for many bearer tokens. |
| **32-byte CSPRNG** | 256 bits | 64 hex chars | Identical entropy to row above, just longer string. |
| **6-digit numeric code** | Under 20 bits | `004271` | Cannot rely on entropy against offline brute force; needs expiry/rate limits. |
| **Properly generated UUIDv4** | ~122 random bits | Hyphenated UUID | May fit certain cases; verify generation method and policy. |
| **Hashed email + timestamp** | Unspecified, often guessable | Very long hex digest | Hashing does not turn predictable data into a strong secret. |

A 43-character Base64url string implies 256 bits of entropy only when it **actually encodes 32 independent random bytes**; never count string length alone to declare safety.

### 3.2. Why Does Base64url Often Suit Tokens?

Base64url encoding uses `A-Z`, `a-z`, `0-9`, `-`, and `_`. Without padding, the output works more smoothly in URLs, HTTP headers, JSON, and cookies than standard Base64, which can include `+`, `/`, or `=`.

```text
32 random bytes = 256 bits
Base64url (unpadded) = 43 characters
Hex encoding         = 64 characters
Entropy              = unchanged when only changing encoding
```

**Encoding differs from encryption and hashing:** Base64url merely transforms byte representation without hiding information. Anyone seeing the Base64url string can decode the original bytes and use the token if the system accepts it.

### 3.3. Strong Randomness Does Not Guarantee Zero Collisions

If tokens are generated independently and uniformly over a \(2^n\) space, the probability of at least one collision after \(q\) issuances, when small, is approximately:

\[
P_{\text{collision}} \approx \frac{q(q-1)}{2^{n+1}}
\]

With 128 or 256 bits at typical issuance scales, collision probability is tiny; nevertheless, **applications should still enforce uniqueness constraints** in the database on identifiers or token digests and regenerate on conflict. Uniqueness is an invariant to enforce; strong randomness simply makes conflicts rare.

Never use an auto-incrementing key ID or database sequence as **the secret portion of a bearer token**. A public ID can be used to look up a record, yet authorization must rely on a separate random secret.

## 4. Insecure Ways to Create Tokens

| Practice | Issue | Alternative |
| --- | --- | --- |
| `new Random().nextLong()` | Ordinary PRNG not designed against prediction. | `SecureRandom.nextBytes`. |
| `Math.random()` then joining characters | No cryptographic security guarantee. | Generate bytes directly from a CSPRNG. |
| `System.currentTimeMillis()` + user ID | Input can be guessed or enumerated. | Independent tokens from a CSPRNG. |
| Hashing email + time + static string | Long digest yet low input entropy. | Generate genuine random secrets and encode. |
| Any UUID without checking version/source | UUID is not automatically a secret; variants may embed time or IDs. | CSPRNG with enough bytes; UUIDv4 only after vetting suitability. |
| Using user password or PIN as API token | Guessable, reused across sites, hard to revoke independently. | Generate independent scoped tokens with expiration. |
| Creating `SecureRandom` with a guessable constant seed | Can weaken random state depending on provider/implementation. | Let the API use OS entropy; never supply predictable seeds. |
| Generating secret on untrusted client then server blindly accepts | Does not prove token was issued by the system. | Server-issued or protocols with explicit issuance/verification. |

### 4.1. Should You Manually "Seed" SecureRandom from Time?

No. Applications should generally let the JDK/provider and OS handle entropy sources. Do not take timestamps, PIDs, MAC addresses, or user-supplied strings as primary seeds. If a system runs in a specialized environment (very early boot, embedded devices, FIPS mode, HSM), evaluate **the platform's actual entropy source** per applicable standards.

Calling `setSeed` can exhibit provider-dependent behavior; never assume supplying a weak seed yields good entropy. There is also no need to "reseed on every request" with an application-supplied timestamp.

### 4.2. Can UUIDs Be Used as Tokens?

**UUIDv4** generated with a secure random source has roughly **122 random bits** because several bits are reserved for version/variant; it may meet certain entropy needs. However, "UUID" in general is an **identifier format**, not a guarantee of random quality. Other UUID variants embed timestamps or other fields, and source quality depends on the library.

For standard bearer secrets, generating **16–32 bytes via CSPRNG** and Base64url-encoding makes entropy and formatting straightforward to control. If an application already uses UUIDv4, evaluate its generation source, usage context, lifetime, and attached permissions—avoid asserting all UUIDs are unsafe or all UUIDs are strong enough.

## 5. How Are Tokens Issued, Verified, and Revoked?

A random token typically has a **two-part model**:

1. **Secret value:** string known only to the authorized holder.
2. **Server-side grant/session record:** record specifying what the token may do, for which principal, during what timeframe, and whether it was revoked/consumed.

Example issuance/reset flow:

```mermaid
flowchart LR
    A["Valid request"] --> B["Verify permission and purpose"]
    B --> C["CSPRNG: 32 bytes"]
    C --> D["Base64url token sent to authorized principal"]
    C --> E["Hash token for server-side storage"]
    E --> F[("DB: hash + account + purpose + expiresAt")]
    D --> G["Client submits token on use"]
    G --> H["Hash received token"]
    H --> I["Find grant + check purpose, expiry, status"]
    I --> J{"Valid?"}
    J -- "No" --> K["Reject"]
    J -- "Yes" --> L["Perform action / consume once"]
```

Depending on token type, the record may store:

| Field | Meaning | Notes |
| --- | --- | --- |
| `token_hash` or `secret_digest` | Used to look up or verify secret | Avoid storing raw bearer tokens when unnecessary. |
| `token_id` | Public ID for lookup/auditing | Must never substitute for authenticating the secret. |
| `subject_id` | Account, customer, or service the grant belongs to | Never blindly trust caller-supplied `subject_id` when changing privileges. |
| `purpose` | `password_reset`, `email_verify`, `api_access`, etc. | Prevent reset tokens from being used for other purposes. |
| `scope` / `audience` | Allowed resources and actions | Principle of least privilege. |
| `created_at`, `expires_at` | Usage time bounds | Use consistent clock sources and verification policies. |
| `consumed_at` | Usage timestamp for single-use tokens | Check and record **atomically**. |
| `revoked_at` | Manual or automatic revocation timestamp | Never accept revoked tokens. |
| `issuer`, `environment`, `key_version` | Issuance scope, version if signing/MAC is used | Avoid unnecessary fields if unused by the model. |

**Random tokens do not inherently carry trusted claims.** `purpose`, `scope`, `subject`, and `expires_at` must be verified against a server-controlled record or authoritative validation mechanism.

### 5.1. Lifecycle Policies by Token Type

| Token type | Usage traits | Required policies |
| --- | --- | --- |
| **Session ID** | Lives for an authenticated session | Rotate on login or privilege elevation; secure cookies, idle/absolute timeouts, logout/revocation. |
| **Password reset** | High-privilege, typically single-use | Short expiry, bound to account, avoid account enumeration, atomic consumption. |
| **Email verification** | Proves recipient controls email | Bind email/subject/request session, expiry, and consumption per policy. |
| **API key** | Machine-to-machine access, often long-lived | Narrow scope, owner, show-once, expiry, overlap rotation, revocation, and auditing. |
| **Opaque access/refresh token** | Participates in auth/authz protocols | Follow protocol, sender constraint/rotation, and replay protection where applicable. |
| **CSRF token / OAuth state / nonce** | Binds request to session/flow | Bind context, issue/deliver via proper channel, short expiry; does not replace authentication. |
| **6-digit OTP** | Easy user entry, low entropy | Attempt limits, very short expiry, anti-replay; never equate with 128/256-bit tokens. |

Exact lifetimes depend on risk and protocol. For instance, **15 minutes for a password-reset token** or **30 days for a trial API key** are illustrative choices, not mandatory constants for every organization.

## 6. Java 17 Example: Creating Random Tokens with SecureRandom

Java includes `SecureRandom` and `Base64` in its standard library. The example below creates **32 random bytes**, encodes them to unpadded Base64url, and computes a **SHA-256 digest** for the server-side record.

```java
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;

public final class RandomTokenDemo {
    private static final int TOKEN_BYTES = 32;
    private static final SecureRandom SECURE_RANDOM = new SecureRandom();

    record IssuedToken(String value, String digestHex) {}

    static IssuedToken issueToken() throws Exception {
        byte[] raw = new byte[TOKEN_BYTES];
        SECURE_RANDOM.nextBytes(raw);

        try {
            String token = Base64.getUrlEncoder()
                    .withoutPadding()
                    .encodeToString(raw);
            String digestHex = HexFormat.of().formatHex(
                    MessageDigest.getInstance("SHA-256").digest(raw)
            );
            return new IssuedToken(token, digestHex);
        } finally {
            Arrays.fill(raw, (byte) 0);
        }
    }

    static String digestSubmittedToken(String token) throws Exception {
        // 32 random bytes -> 43 Base64url chars (unpadded).
        if (token == null || token.length() != 43
                || !token.matches("[A-Za-z0-9_-]{43}")) {
            return null;
        }

        byte[] raw;
        try {
            raw = Base64.getUrlDecoder().decode(token);
        } catch (IllegalArgumentException invalid) {
            return null;
        }

        try {
            if (raw.length != TOKEN_BYTES) {
                return null;
            }
            // Canonical encoding: avoid accepting multiple strings for the same bytes.
            String canonical = Base64.getUrlEncoder()
                    .withoutPadding().encodeToString(raw);
            if (!canonical.equals(token)) {
                return null;
            }

            return HexFormat.of().formatHex(
                    MessageDigest.getInstance("SHA-256").digest(raw)
            );
        } finally {
            Arrays.fill(raw, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        IssuedToken issued = issueToken();
        String digestReceived = digestSubmittedToken(issued.value());

        // Print only non-secret info in the example.
        System.out.println("Length: " + issued.value().length()); // 43
        System.out.println("Digest matches: "
                + issued.digestHex().equals(digestReceived)); // true
        // Production: never log issued.value(), even a long prefix.
    }
}
```

**Explanation:**

1. `SecureRandom.nextBytes()` supplies bytes from the provider's cryptographic random mechanism, not `java.util.Random`.
2. **32 bytes** offer up to 256 bits of entropy if the source is securely deployed.
3. **Unpadded Base64url** produces a transport-friendly string. Encoding adds no entropy.
4. `digestSubmittedToken` checks format/length and decodes to bytes, matching how the digest was computed at issuance.
5. **SHA-256 digest** is used to store/look up a secret token that already possesses high entropy; this differs from **password hashing** for guessable user passwords.
6. Keep `IssuedToken.value()` only where needed to hand to the valid principal. A created JVM `String` **has no guarantee of immediate memory erasure**; `Arrays.fill` wipes only the application-controlled `raw` array.
7. `String.equals` on hex digests in `main` serves to **illustrate digest matching**, not a production verifier with timing controls or login protocols.

### 6.1. Why Not Store Plaintext Tokens?

Suppose the password-reset database is breached. If the DB holds **active raw reset tokens**, an attacker can use them directly. If only SHA-256 digests of sufficiently strong random tokens are stored, recovering raw tokens from digests is generally infeasible.

```text
Issuance:
  token = Base64url(CSPRNG(32 bytes))
  digest = SHA-256(decoded token bytes)
  DB stores digest, account_id, purpose, expires_at, consumed_at

Usage:
  raw token from user -> validate format -> decode -> SHA-256
  look up digest -> check purpose/subject/expiry/revocation
  execute action inside atomic transaction
```

**Why is SHA-256 sufficient for strong tokens yet insufficient for passwords?**

- A **32-byte** random token has no small dictionary list to enumerate.
- User-chosen passwords usually have low entropy; SHA-256 computes too fast, aiding offline cracking.
- Thus, passwords should use **Argon2id/scrypt or an approved password KDF**, whereas high-entropy tokens can often be stored via **cryptographic digests** under an evaluated model.

Do not apply this rule to **6-digit OTPs**, PINs, or small-space tokens. Plain SHA-256 digests of short codes can be brute-forced very quickly if the DB leaks. Short codes require short expiry, attempt limits/lockouts, and consideration of **KMS-protected keyed HMAC/pepper** under an appropriate scheme.

### 6.2. Hashed Token Verification Pattern

A production flow typically uses the digest as an **indexed lookup key** in the database. After locating the record, verify state, subject, and scope, then execute the operation. When comparing a candidate digest against a known digest in memory, use:

```java
import java.security.MessageDigest;

boolean sameDigest(byte[] storedDigest, byte[] computedDigest) {
    return storedDigest != null
            && computedDigest != null
            && storedDigest.length == 32
            && computedDigest.length == 32
            && MessageDigest.isEqual(storedDigest, computedDigest);
}
```

`MessageDigest.isEqual()` is suited for fixed-length digest byte comparisons, yet **does not make the entire endpoint constant-time**. Parsing, DB queries, token status checks, network latency, and error responses can still vary. Enforce rate limiting, permission checks, and uniform error responses appropriate to the threat model.

### 6.3. Every Newly Created Token Must Be Fresh and Independent

Never reuse a token after logout/reset or reissue an older token for the same account. When issuing anew, draw fresh bytes from the CSPRNG; never derive the next token by incrementing a number, appending a timestamp, or tweaking a few characters of an old token.

Some systems use a **public token ID + random secret** for fast record lookup, such as:

```text
ak_live_<public-id>.<random-secret-base64url>
```

This is purely an illustrative format. `ak_live` and the public ID aid routing and **are not the secret portion**; authentication still relies on the random secret and grant scope. When storing, hash only the secret portion or the canonicalized full token, and bind the public ID strictly to the corresponding record/permissions.

## 7. Password-Reset Tokens: Strictly Single-Use

Password reset is high-risk: anyone holding a valid token can change the target account's password. The flow must verify **both the token secret and the grant state**.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Auth service
    participant D as Database
    participant E as Email provider
    U->>A: Request password reset
    A->>A: Generic response, limit account enumeration
    A->>A: Generate token with CSPRNG, compute digest
    A->>D: Store digest + account + purpose + expiry
    A->>E: Send link containing raw token via proper channel
    E-->>U: Password reset email
    U->>A: Submit token + new password
    A->>D: Consume still-valid grant (atomic)
    D-->>A: Valid Account ID or no grant
    A->>A: Hash new password with password KDF
    A->>D: Update password, handle old sessions per policy
    A-->>U: Operation result
```

### 7.1. Why Must "Atomic One-Time Use" Be Enforced?

If a system performs two separate steps:

```text
SELECT token WHERE consumed_at IS NULL
... another request arrives concurrently ...
UPDATE token SET consumed_at = now()
```

two requests can both observe the unconsumed state and both proceed to reset the password. That is a **race condition** leading to replay or duplicate operations.

An **atomic** conditional update/transaction is required, e.g., PostgreSQL-style SQL pseudocode:

```sql
BEGIN;

UPDATE password_reset_grants
SET consumed_at = CURRENT_TIMESTAMP
WHERE token_digest = :computed_digest
  AND purpose = 'password_reset'
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
RETURNING account_id;

-- Only if UPDATE returns exactly one valid account_id:
-- check policy, write new password hash, invalidate sessions if required
-- within a consistent transaction/flow by design.

COMMIT;
```

The example shows the **transaction concept**, not SQL with full error handling for every database. If updating the password and marking the token live in **the same DB**, wrap them in one transaction so a token is never consumed without updating the password. Across multiple services, design a distributed saga or controlled consistency model.

Never read `account_id` from an unauthenticated request parameter to decide which account gets reset. Rely on **the account ID bound inside the valid grant record** as the authoritative source.

### 7.2. Protections for the Reset Flow

- **Short expiration:** e.g., 10–20 minutes per policy; servers use a consistent clock for validation.
- **Strictly once:** record `consumed_at` and handle concurrent conflicts properly.
- **Bind purpose and account:** a reset token cannot verify an email or modify another account.
- **Limit issuance:** rate-limit by address, account, and risk signals; never leak user existence via responses.
- **Event notifications:** send appropriate alerts when a reset is requested/completed without attaching tokens in logs.
- **Invalidate prior tokens when needed:** on new issuance, email change, logout, or security incidents per policy.
- **Do not replace MFA/other controls:** account reset and recovery flows must assess hijacking risks beyond token strength alone.

### 7.3. Where Can Tokens in URLs Leak?

Reset tokens commonly appear in email links. Notable leakage channels include:

- **Access logs** on web servers, reverse proxies, CDNs, or monitoring systems recording full URLs/queries.
- **Browser history**, bookmarks, screenshots, clipboards, and user-support tools.
- **`Referer` headers** when the reset page loads third-party assets or navigates without appropriate policies.
- **Analytics/tracking** and crash reports capturing URLs.
- Email link-checking services, security scanners, or preview engines that **fetch links before the user does**.

Design the reset page so **GET never executes sensitive changes**, requiring a confirmation/POST step once opened. Configure an appropriate **`Referrer-Policy`**, avoid third-party scripts/assets on sensitive pages, strip tokens from client-side URLs after safe handling where applicable, and redact logs from ingress through application layers.

Hashing tokens in the DB **does not stop raw token leakage in transit or in the browser**. Defenses are required at both protocol and operational layers.

## 8. Session Tokens and Secure Cookies

A session token is typically issued **after successful authentication**. The token acts as an unguessable ID while the server manages session metadata, owner, permissions, and lifetime.

Common requirements:

1. Generate a **fresh session ID** via CSPRNG on login.
2. Set cookies with appropriate attributes: **`Secure`**, **`HttpOnly`**, **`SameSite`**, minimal `Path`/`Domain` scope; consider the `__Host-` prefix where supported.
3. Enforce **idle timeouts**, absolute lifetimes, logout/revocation, and a way to terminate all sessions during incidents.
4. **Rotate session IDs** on login or privilege escalation to mitigate session fixation; never retain a client-supplied pre-auth ID.
5. Defend against session hijacking via TLS, XSS controls, CSRF protections, and endpoint hardening per environment.
6. Avoid recording session IDs in logs, URLs, and analytics events.

**`HttpOnly` does not make XSS harmless**: malicious scripts can still issue requests on the user's behalf in some cases without reading the cookie. **`SameSite` reduces certain CSRF risks yet does not replace full CSRF controls** when threat models and app flows require them.

### 8.1. Bearer Tokens vs. Sender-Constrained Tokens

A pure bearer token is accepted from **any party presenting the valid secret** per policy. In certain protocols, tokens can be **bound to a sender's key or channel** (e.g., a proof-of-possession mechanism) to reduce usability if the token alone leaks.

That is a distinct design requiring additional verification and protocol support. Never assume a CSPRNG-generated token is automatically bound to a device/IP/certificate. IP binding can break across mobile networks, NAT, or proxies and is not a universal cryptographic proof of possession.

## 9. Opaque Random Tokens vs. Signed JWTs

Two common patterns:

| Property | **Opaque random token** | **Signed JWT / JWS** |
| --- | --- | --- |
| Form | Random value carrying no readable claims | Structured `header.payload.signature` per protocol |
| Verification | Typically server-side grant/session lookup or introspection | Verify signature/MAC and claims against key, issuer, audience |
| Revocation | Immediate via server-side state | Design-dependent: denylist, introspection, short TTL, key revocation |
| Permissions/scope | Looked up from server-controlled record | Claims protected by signature, yet still must be validated |
| Primary risk | Bearer secret leakage, flawed lookup, forgetting status checks | Signing key compromise, algorithm confusion, bad claim/issuer validation |
| Relationship to CSPRNG | Token generally needs high entropy | JWT does not need the entire string to be random entropy; yet related nonces/`jti`/secrets must meet protocol specs |

**A signed JWT is not a "long random token string."** JWS protects claim integrity and issuer authenticity via digital signature or MAC; signed JWT payloads are normally **unencrypted**. If they hold sensitive data, assess information disclosure risks or use encryption/suitable protocol designs.

A cryptographically valid JWT signature can still fail `iss`, `aud`, `exp`, `nbf`, scope, tenant, or revocation checks. If the private signing key is compromised, an attacker can mint forged JWTs with mathematically valid signatures; rotation alone is insufficient while verifiers still trust the old key.

### 9.1. A Random `jti` Does Not Automatically Create Revocation

`jti` is a JWT identifier that can be randomly generated to aid replay or revocation tracking. However, **merely having a `jti` field in a token does not stop replay**. The system must store consumed/revoked token state or enforce equivalent protocol checks.

Similarly, OAuth `state`, OpenID Connect `nonce`, and PKCE `code_verifier` must follow **the constraints and length/entropy specified by each protocol**. Never assume a single 32-byte token string fits every protocol parameter without checking format, validation logic, and storage on both ends.

## 10. Short OTP Codes: Still Use CSPRNG, Yet Enforce Attempt Controls

Many UIs require easy-to-type 6-digit codes. The space `000000`–`999999` has only **1,000,000 possibilities**, roughly **19.93 bits** if uniform.

Java can generate uniform random digits using:

```java
import java.security.SecureRandom;
import java.util.Locale;

SecureRandom random = new SecureRandom();
String code = String.format(
    Locale.ROOT, "%06d", random.nextInt(1_000_000)
);
```

CSPRNG's `nextInt(bound)` generates integers within the API's defined bounds, avoiding naive random-byte modulo 10 bias. Yet **even with `SecureRandom`, a 6-digit code is trivial to brute-force without attempt limits**.

Critical controls:

- Very short expiry and **strict total attempt limits** per code/account/flow, not merely per IP.
- Bind the code to **purpose, subject, request session, channel, and consumption state**.
- Never expose codes in logs, URLs, or error payloads.
- Do not store short codes using **unkeyed SHA-256** expecting DB-breach resistance; consider protected keyed HMAC/pepper and proper reset policies.
- Reject codes that are already spent or replayed out of context.
- For standard TOTP/HOTP, use protocol-compliant libraries, managing shared secrets, time steps/counters, and anti-replay per their own designs.

**A 6-digit OTP and a 256-bit reset token are two different credential classes.** Never apply 256-bit token retry policies to short OTPs.

## 11. KMS/HSM and Managing Secrets Related to Random Tokens

Distinguish **random tokens**, **cryptographic keys**, and **secrets used to protect tokens**:

| Object | Role | Recommended management |
| --- | --- | --- |
| **Opaque random token** | Bearer secret issued to users/services | Generate with CSPRNG; send via TLS; expiry/scope/revocation; hash when storing if appropriate. |
| **MAC/HMAC key** | Message authentication or keyed digests per design | Generate and store in approved KMS/HSM/secret manager; versioning, IAM, auditing. |
| **Private signing key** | Signs JWTs/JWS or digital artifacts | Restrict export, grant only `Sign`; rotate and revoke trust on compromise. |
| **DEK** | Encrypts data via AES-GCM or AEAD | Randomly generated; protect nonces; optionally use envelope encryption. |
| **KEK** | Wraps DEKs in envelope encryption | Managed in KMS/HSM; `Encrypt`/`Decrypt`/wrap/unwrap rights and lifecycle. |
| **Password / pepper** | User-supplied secret or auxiliary password-hashing secret | Appropriate password KDF; keep pepper outside DB with rotation/recovery. |

KMS/HSM can provide APIs for random bytes, HMAC, or non-exportable keys depending on product. However, **not every token needs a KMS call per generation**; Java `SecureRandom` with a trusted OS/entropy environment can fit opaque bearer tokens. The choice depends on threat model, compliance, latency, and operations.

### 11.1. When to Use Unkeyed Digests vs. HMAC?

For a **uniform 256-bit random token**, a `SHA-256(token)` digest is usually sufficient to avoid storing plaintext tokens. Even if the DB leaks, the token's brute-force search space remains huge.

In some designs, `HMAC(serverSecret, token)` adds a **server-managed secret boundary**, provided the secret is kept separate from the DB with key versioning and recovery. Yet adding HMAC also introduces secret protection, rotation, KMS availability, and legacy-record migration obligations. Do not treat HMAC as mandatory for every high-entropy random token.

For **short OTPs or guessable values**, unkeyed digests are **insufficient** against offline brute force if the database leaks. There, keyed verification, short expiration, and attempt limits matter far more.

### 11.2. Do Not Store Bearer Tokens with Reversible Encryption Arbitrarily

If the system only needs to **verify a presented token**, storing `hash(token)` typically reduces DB-breach impact compared to raw tokens or decryptable ciphertext. If business logic genuinely needs to **retrieve the secret** (e.g., an integration sending an API key to a third-party provider), govern it as a **decryptable secret** via KMS/envelope encryption with explicit IAM, auditing, and usage rules.

Do not mix the two needs: **verifiers that never retrieve tokens** normally belong as hashes, whereas **secrets needed to call external systems** need a controlled secret vault. Reversible encryption never substitutes for restricting access rights.

## 12. Token Rotation, Revocation, and Breach Response

Tokens have **their own lifecycle**, even though they are not key material for AES or digital signatures.

```mermaid
stateDiagram-v2
    [*] --> Issued: CSPRNG + authorized issuance
    Issued --> Active: Bind subject, scope, expiry
    Active --> Consumed: Single-use success
    Active --> Expired: Past expiration
    Active --> Revoked: Manual / incident revocation
    Active --> Rotated: New token issued
    Rotated --> Revoked: End support for old token
    Consumed --> [*]
    Expired --> [*]
    Revoked --> [*]
```

These states are a conceptual model; real systems may define different statuses. What matters is that **token acceptance rules** are enforced server-side, not merely documented.

### 12.1. Rotation by Token Type

- **Session tokens:** issue fresh IDs after login, privilege elevation, or policy checkpoints; invalidate old IDs to prevent session fixation.
- **Password-reset tokens:** each valid request generates a new token; expires and consumes once, optionally invalidating prior tokens per policy.
- **API keys:** allow issuing a new key before revoking the old key for controlled partner cutover; monitor usage by separate **key ID**.
- **Refresh tokens:** follow protocol rules; rotation and reuse detection can be crucial to mitigate replay.
- **CSRF/OAuth state:** tokens bound to session or flow, ending when the flow completes or expires.

**Rotation does not revoke a leaked raw token if the server continues accepting the old token.** During an incident, check copies, overlap windows, revocation criteria, and business actions already taken.

### 12.2. Token Compromise Response Workflow

1. Identify **token type, principal, permission scope, expiry, suspected compromise time, and leakage channel**.
2. Revoke affected tokens or sessions; for API keys, coordinate with partners where needed to avoid unintended outages.
3. Inspect metadata-level usage logs: key ID/subject, timestamps, source, routes, outcomes, and correlation IDs.
4. Audit actions already executed using the token: data reads, permission changes, transactions, or issuance of further tokens.
5. Issue replacement tokens from CSPRNG and deliver over protected channels.
6. Remediate the leak source: URL/query logging, analytics, CI secrets, browser storage, proxy leaks, or admin access.
7. Document evidence, notification steps, and verify **the old token is rejected** across all receiving services.

If a JWT system's **private signing key** is compromised, response scope exceeds a single opaque token: address **key trust**, potentially forged JWTs, JWKS caches, and already-issued tokens.

## 13. Access Control and Auditing

Even when a token is a random secret, the privileges it carries still require **least privilege**.

| Role | Appropriate permissions | Evidence / controls |
| --- | --- | --- |
| **Token issuer** | Issue only approved token types/scopes | Issuance audit, owner, policy, rate limits. |
| **Token verifier** | Check digest/state/purpose and business authorization | Cannot arbitrarily mint new tokens or widen scopes. |
| **Key/secret admin** | Manage HMAC/signing/KEKs if used by system | Not automatically allowed to view or issue user bearer tokens. |
| **Incident responder** | Emergency revocation or invalidation per procedure | Time-bound emergency access, alerts, and post-incident review. |
| **Auditor** | View event metadata and change history | Never receives raw tokens, passwords, or private keys. |

Logs should include **event type, public token ID or safe fingerprint, subject, purpose, scope, status, timestamp, request ID, and outcome**, without raw secrets. Even a fingerprint used for log correlation must be assessed for inferability or unauthorized user tracking.

Useful metrics:

- Token issuance and verification rates by type, purpose, and environment.
- Expired tokens still receiving requests; attempts with nonexistent tokens.
- Password resets requested/succeeded/failed by safe metadata.
- API keys past expiration or lacking active owners yet still active.
- Revoked token counts after incidents and revocation propagation latency across verifiers.
- State-store latency and conflict rates when two requests race to consume one token.

### 13.1. Audit Logs Must Never Leak Tokens

A system logging `Authorization: Bearer ...`, full query strings with reset tokens, or bodies holding OTPs builds a secondary credential store readable by many staff. Apply **multi-layer redaction**: API gateways, reverse proxies, load balancers, app logs, tracing, analytics, customer support tools, and crash reports.

For emailed tokens, review email retention policies, support ticketing tools, link scanners, and URL exposure points. A strong CSPRNG cannot compensate for tokens copied into uncontrolled logs.

## 14. Case Study: API Keys for Partner Integrations

Suppose `billing-prod` issues an API key to `partner-A` to read invoice status and create payment requests within a single tenant.

A secure design could look like:

```text
Displayed once:
  ak_live_<public-key-id>.<secret-32-random-bytes-in-Base64url>

Database:
  public_key_id
  secret_digest        = SHA-256(secret bytes)
  owner                = partner-A
  tenant_id            = tenant-A
  environment          = production
  scopes               = invoices:read, payments:create
  created_at, expires_at, revoked_at, last_used_at

Request:
  Extract public_key_id from API key
  Verify secret digest in exact canonical format
  Verify status, tenant, scope, rate limit
  Write audit metadata and process per policy
```

**Do not use the `ak_live` prefix to decide all permissions.** It is only a format/environment hint; real permissions must come from the server-side grant bound to the verified ID.

### 14.1. Zero-Downtime Rotation

1. Partner requests or system schedules key rotation.
2. Service issues **new key B** with scope not exceeding approved bounds, displaying the new secret to the partner exactly once.
3. Integrator deploys key B, verifies operation, and monitors key A usage.
4. During an approved overlap window, both keys work yet are logged under **distinct key IDs**.
5. At deadline or once key B stabilizes, **revoke key A**.
6. Verify requests carrying key A are rejected across all gateways/instances, including caches.
7. Review permissions, lifetimes, owners, and unused keys after rotation.

If key A is compromised, do not blindly preserve the routine rotation overlap window; consider **immediate revocation** based on impact.

### 14.2. When the API Key Database Leaks

If the DB holds only digests of **256-bit random secrets**, attackers generally cannot brute-force the digests back to raw secrets. However, the DB may still contain owners, tenants, scopes, usage history, and other sensitive data; security teams must still assess the full breach and **key provisioning pathways**.

If logs or notification systems stored **raw secrets**, adversaries can use them immediately regardless of DB digest protection. Incident response must examine databases, logs, IAM, delivery channels, and active token scopes together.

## 15. Common Mistakes

| Mistake | Risk | Fix |
| --- | --- | --- |
| Using `Math.random()` or `Random` for bearer tokens | Values can be predicted under attack models. | Use `SecureRandom.nextBytes`. |
| Creating tokens via `SHA-256(email + timestamp)` | 256-bit digest yet low input entropy. | Generate independent random secrets. |
| Thinking Base64 or hex is secret encryption | Token representation is trivially decoded. | Protect bearer secrets like access passwords. |
| Assuming all UUIDs are strong secrets | Version and generation source may fall short. | Use CSPRNG; validate UUIDv4 if chosen. |
| Storing raw reset tokens in DB/logs | DB or log breach enables password-reset hijack. | Hash tokens in DB; redact logs. |
| Checking only the secret without verifying `purpose` | Single-purpose tokens misused for other actions. | Bind purpose/subject/scope and verify server-side. |
| Non-atomic reset token consumption | Two concurrent requests both spend one-time token. | Transaction or atomic conditional update. |
| High-entropy tokens that live forever | A single leak causes prolonged exposure. | Expiry, rotation, revocation, auditing. |
| Storing 6-digit OTPs with unkeyed SHA-256 | Entire OTP space brute-forced quickly if DB leaks. | Expiry/rate limits; separately protected keyed verifier where appropriate. |
| Passing tokens in URLs and logging query strings | Token leaked despite strong CSPRNG. | Referrer policy, log redaction, POST confirmation. |
| Treating `kid` or token ID as authentication | Public IDs can be guessed/looked up. | Authorization relies on secret/crypto validation and grants. |
| Thinking signed JWT hides its payload | JWS payloads are normally readable. | Omit confidential data from JWT unless protected appropriately. |
| Rotating to a new key while still accepting compromised key | Old tokens still work. | Block/revoke per incident and flush caches. |
| Printing full tokens to "debug" | Logs become an easily exposed credential store. | Log metadata, request IDs, and evaluated fingerprints. |

## 16. Random Token Test Matrix

| Test | Expected outcome |
| --- | --- |
| Generate many tokens from CSPRNG | Valid length/format; no collisions in ordinary test samples; unique constraint on storage. |
| New 32-byte token | Unpadded Base64url string is **43 characters** long. |
| Flip one character in token | Rejected; maps to no valid grant. |
| Submit token with wrong type/purpose | Rejected even if string exists under another purpose. |
| Submit token with wrong subject/tenant/scope | Rejected by server-side authorization. |
| Expired token | Rejected per server clock/policy. |
| Revoked token | Rejected across all relevant gateways/instances/caches. |
| Two concurrent password-reset requests with same token | At most one request consumes successfully; no password-write race. |
| Reset link opened by email link scanner | GET neither changes password nor prematurely consumes grant. |
| Wrong OTP beyond attempt threshold | Blocked per account/flow; brute force prevented. |
| API key after rotation | New key works; old key loses rights on schedule. |
| Token in URL/header/body vs. logs | No raw secret in proxy/access/tracing/analytics logs. |
| Validly signed JWT with wrong `aud`/`exp` | Rejected per JWT policy. |
| Unauthorized read of DB holding only token digests | Zero raw bearer secrets in tables or backups. |
| Malformed Base64url input | Cleanly rejected, input bounded, no internal error leaking secrets. |
| Backup/session store restore | Revoked, consumed, and expiry states remain consistent. |

## 17. Production Random Token Design Checklist

Answer these questions before deployment:

1. **Purpose:** Is the token a session ID, reset link, API key, CSRF/OAuth state, JWT claim, or OTP? Does each have tailored permissions and threat modeling?
2. **Random source:** Are values generated via a trusted CSPRNG without predictable seeds, `Random`, `Math.random`, or timestamps?
3. **Entropy:** Is byte count large enough for guessing bounds and expected lifetime? Do you distinguish entropy from Base64/hex string length?
4. **Format:** Transmitted as Base64url/hex or per protocol? Are length limits, validation, and canonical encoding enforced?
5. **Storage:** If only verification is needed, are digests stored instead of raw tokens? If recoverable secrets are required, are secret managers/KMS/envelope encryption used with proper permissions?
6. **Bindings:** Is the token bound to `purpose`, subject, tenant, scope, audience, or transaction per policy?
7. **Expiry and one-time use:** Are expiration, consumed/revoked states, and atomic consumption under concurrency enforced?
8. **Delivery:** Are TLS, secure cookies, minimizing tokens in URLs/logs, and link-scanner/referrer/tracking defenses applied?
9. **Least privilege:** Does the token grant minimum privileges and resist expansion via client-chosen metadata?
10. **Rotation:** Are new tokens generated independently with controlled cutover, old token revocation, and verification across all verifiers/caches?
11. **Incidents:** If the DB, token, service account, or signing key leaks, are impact scopes distinguished with matching remediation runbooks?
12. **Auditing:** Can issuance/usage/revocation be traced via metadata without logging raw secrets?
13. **Testing:** Have invalid tokens, expired tokens, wrong scopes, replay, races, CSRF, cross-tenant attempts, data breaches, caches, and rate limits been tested?

**Takeaway:** A **secure random token** starts with **genuine CSPRNG entropy**, yet is only complete when **issued for the right purpose, protected in transit and storage, thoroughly verified for permissions and status, time-bounded, revocable, and auditable**. Within key management systems, distinguish bearer tokens from DEKs/KEKs, MAC secrets, and private signing keys; each has its own lifecycle, protections, and incident response procedures.
