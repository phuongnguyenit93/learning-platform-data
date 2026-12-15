# Distinguishing Data Hashing from Password Storage (Java 9+)

Both data verification and password authentication can involve operations loosely referred to as “hashing”, yet **different security goals lead to different algorithms, stored metadata, and verification steps**. For ordinary data, you typically need a fast cryptographic hash such as SHA-256 to compute a fingerprint. For user passwords, you need a **dedicated password-hashing system** with per-record salts and tunable computational cost to slow down password guessing if the database is leaked.

This lesson belongs to **Standard Cryptography**. Examples use current JDK APIs in `java.security` and `javax.crypto`; the hands-on program requires Java 17+ because it uses `HexFormat`, while the concepts and `MessageDigest`, `SecureRandom`, `SecretKeyFactory`, and `PBEKeySpec` APIs apply to Java 9 and modern Java. The content uses approaches still recommended for new systems.

## 1. Distinguish the Two Problems Before Choosing an Algorithm

**Problem A — data hashing:** An application downloads a file, syncs a payload, checks cache content, or compares before-and-after data. It needs to answer: “Do two inputs share the same cryptographic fingerprint?” Use `SHA-256(data)` to compute a **256-bit digest**, which is 32 bytes usually represented as 64 hexadecimal characters. Identical byte inputs produce identical digests; changing even a single byte typically changes the digest completely.

**Problem B — password storage:** An application needs to verify that a logging-in user knows the original secret **without storing the plaintext password**. Human-chosen passwords are far more predictable than random cryptographic keys. If a database is stolen, an attacker can test enormous candidate lists offline. SHA-256 is intentionally optimized for speed, so `SHA-256(password)` or `SHA-256(salt || password)` **remains unsuitable** for storing passwords.

| Criterion | Data Hashing | Password Storage |
| --- | --- | --- |
| Input | Bytes of a file, message, or record | User password and random salt |
| Goal | Detect data changes, compute a fingerprint | Authenticate without storing plaintext password; raise offline guessing cost |
| Computation | **Fast** to handle large volumes of data | **Intentionally CPU/memory expensive**, with a cost parameter |
| Common choices | `SHA-256` via `MessageDigest` | `Argon2id`; or `PBKDF2-HMAC-SHA256` when a standard built-in JDK option is needed |
| Stored value | Digest (plus context/algorithm when needed) | Algorithm, version, cost, salt, derived output |
| Verification | Hash new data and compare digests | Read stored salt/cost, re-derive from entered password, and compare |
| Reversible / “decryptable”? | No | No; only recomputed for verification |

Hashing is a one-way transformation, **not encryption**. There is no “SHA-256 decryption key”. However, being one-way does not make short or weak inputs safe: an attacker can guess inputs, hash them locally, and compare outputs.

## 2. Where Is SHA-256 Used Correctly?

Conceptual model:

```text
data bytes ── SHA-256 (fast) ──> 32-byte digest
new bytes  ── SHA-256 (fast) ──> 32-byte digest ── compare against original digest
```

Example of hashing the ASCII string `abc` with SHA-256:

```text
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
```

This is **64 hex digits = 256 bits**. That value is fixed for the byte sequence `abc`; differences in text encoding or line endings produce a different byte input. SHA-256 is designed for collision resistance and preimage resistance, but that does not substitute for defending against bulk password guessing.

In Java:

```java
byte[] digest = MessageDigest.getInstance("SHA-256").digest(dataBytes);
```

This code is **only an integration snippet**: `dataBytes` is a byte array supplied by the application, and requires `import java.security.MessageDigest;`. For large files, read in buffered chunks and call `MessageDigest.update(...)` followed by `digest()` so the entire file need not be loaded into RAM.

**Security boundary:** Plain SHA-256 does not prove who created the data. If an adversary can modify both the file and its accompanying digest, they can simply recompute a new digest. To verify *origin* or prevent forgery by anyone without a key, use **HMAC-SHA-256** with a secret key via `javax.crypto.Mac`, or **digital signatures** when public-key verification is required. That is message authentication, distinct from both checksum checking and password storage.

## 3. Why Can't SHA-256 Be Used Directly for Passwords?

Suppose a system stores:

```text
username = alice
hash     = SHA-256("MatKhauDeDoan!")
```

If the database leaks, an attacker can test password lists on GPUs/CPUs and compute SHA-256 comparisons very rapidly. Adding a unique salt prevents precomputed lookup tables or sharing an identical output across accounts, **but SHA-256 is still a fast hash**. Therefore, “salt + single-pass SHA-256” is insufficient for a password store.

The proper target flow is:

```text
Registration:
password + random salt + cost ── password hashing/KDF ──> verifier
Store in DB: algorithm + cost + salt + verifier
Do not store: plaintext password; keys/secrets not needed for verification

Login:
entered password + stored salt/cost ── same KDF ──> new verifier
compare new verifier with stored verifier ──> valid / invalid
```

In this model:

- **Salt** is a fresh random byte sequence generated for **each password record**, typically 16 bytes (128 bits) or more from `SecureRandom`. A salt **is not a secret** and is stored alongside the verifier. Two accounts using the same password must still have different salts.
- **Cost/work factor** increases the resources required **for each guess**. Argon2id also demands substantial memory, making large-scale parallel cracking much harder. PBKDF2 slows cracking through many iterations.
- **Verifier/derived hash** is the result saved in the database for later comparison; storing salt and cost does not reveal the original password.
- **Pepper** is an application-level secret managed separately from the hash store, which can add another layer of defense if the database is compromised. A pepper does not replace a salt or KDF, and requires proper key management, rotation, and recovery planning.
- **Strong passwords, login-attempt rate limiting, breached-password checks, MFA where appropriate, and TLS** remain essential. Slow hashing primarily slows **offline** attacks after a DB leak; login rate limiting curbs **online** guessing.

The same password, algorithm, and cost with **different salts** produce two different verifiers. During login, **never generate a new salt** to verify: you must reuse the salt stored in the existing record. A new salt is generated only when creating/changing a password or creating a new record.

## 4. Choosing Modern Mechanisms

| Need | Choice | Notes |
| --- | --- | --- |
| New system able to use a vetted cryptographic library | **Argon2id** | Prefer a memory-hard scheme; requires a trusted library/framework since the standard JDK does not expose `Argon2id` as a universal `SecretKeyFactory` algorithm |
| Need pure JDK APIs, or a solution allowed in relevant FIPS environments | **PBKDF2-HMAC-SHA256** | Available via `SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256")`; set iterations sufficiently high and benchmark on target infrastructure |
| Difficult to deploy Argon2id but suitable library available | **scrypt** | Alternative memory-hard option; CPU/memory parameters must be configured properly |
| Hash content to detect differences | **SHA-256** | Fast computation; never use directly for passwords |
| Verify message authenticity with a shared secret | **HMAC-SHA256** | Secret-keyed MAC; does not replace a password KDF |

According to the [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), recommended starting configurations at the time of writing include:

- Argon2id: `m=19456 KiB` (19 MiB), `t=2`, `p=1`, or an equivalent server-appropriate configuration.
- PBKDF2-HMAC-SHA256: **at least 600,000 iterations** in scenarios using PBKDF2, especially where FIPS-140 is required.
- Salt: generated randomly per record with sufficient byte length, e.g., 16 bytes.

**These are starting baselines, not immutable constants.** Benchmark login latency, concurrent request volume, and resource limits on real hardware; review and adjust cost parameters over time. With Argon2id, also account for total RAM consumption during concurrent authentication requests.

[NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html) (official 2025 edition) likewise requires passwords to be stored as salted hashes using an **appropriate password hashing scheme** with a cost chosen high enough to resist offline guessing. Do not confuse the “HMAC-SHA256” inside PBKDF2 with calling HMAC once and storing the result: **PBKDF2 uses many iterations and a dedicated salt**.

## 5. Java 17+ Example: Two Inputs, Two Hashing Approaches

The standalone example below demonstrates that **SHA-256 produces identical digests for identical data**, whereas **PBKDF2 with fresh salts produces two distinct records for the same password**. The program prints only boolean statuses and the digest of the public string `abc`; it never prints passwords, salts, verifiers, or sensitive data.

Because the standard JDK includes PBKDF2 out of the box but not Argon2id by default, the example uses `PBKDF2WithHmacSHA256` so it runs **without external libraries**. New production systems can adopt a trusted Argon2id library per system policy.

Save as `DataHashVsPasswordDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

public class DataHashVsPasswordDemo {
    private static final int ITERATIONS = 600_000;
    private static final int SALT_BYTES = 16;
    private static final int HASH_BITS = 256;
    private static final SecureRandom RANDOM = new SecureRandom();

    private static byte[] sha256(String data) throws GeneralSecurityException {
        return MessageDigest.getInstance("SHA-256")
                .digest(data.getBytes(StandardCharsets.UTF_8));
    }

    private static byte[] derive(char[] password, byte[] salt, int iterations)
            throws GeneralSecurityException {
        PBEKeySpec spec = new PBEKeySpec(password, salt, iterations, HASH_BITS);
        try {
            return SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256")
                    .generateSecret(spec).getEncoded();
        } finally {
            spec.clearPassword();
        }
    }

    private static String storePassword(char[] password)
            throws GeneralSecurityException {
        byte[] salt = new byte[SALT_BYTES];
        RANDOM.nextBytes(salt);
        byte[] verifier = derive(password, salt, ITERATIONS);
        return "pbkdf2-sha256$" + ITERATIONS + "$"
                + Base64.getEncoder().encodeToString(salt) + "$"
                + Base64.getEncoder().encodeToString(verifier);
    }

    private static boolean verifyPassword(char[] attempt, String stored)
            throws GeneralSecurityException {
        String[] fields = stored.split("\\$", -1);
        if (fields.length != 4 || !fields[0].equals("pbkdf2-sha256")) {
            return false;
        }
        try {
            int iterations = Integer.parseInt(fields[1]);
            if (iterations < 600_000 || iterations > 2_000_000) {
                return false;
            }
            byte[] salt = Base64.getDecoder().decode(fields[2]);
            byte[] expected = Base64.getDecoder().decode(fields[3]);
            if (salt.length != SALT_BYTES || expected.length != HASH_BITS / 8) {
                return false;
            }
            byte[] actual = derive(attempt, salt, iterations);
            return MessageDigest.isEqual(expected, actual);
        } catch (IllegalArgumentException badRecord) {
            return false;
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println("sha256(abc)=" + HexFormat.of().formatHex(sha256("abc")));
        System.out.println("sameData=" + MessageDigest.isEqual(
                sha256("invoice=42"), sha256("invoice=42")));
        System.out.println("modifiedData=" + MessageDigest.isEqual(
                sha256("invoice=42"), sha256("invoice=43")));

        char[] password = "correct horse battery staple!".toCharArray();
        char[] incorrect = "incorrect password".toCharArray();
        try {
            String stored1 = storePassword(password);
            String stored2 = storePassword(password);
            System.out.println("passwordCorrect=" + verifyPassword(password, stored1));
            System.out.println("passwordWrong=" + verifyPassword(incorrect, stored1));
            System.out.println("samePasswordNewSalt=" + !stored1.equals(stored2));
        } finally {
            Arrays.fill(password, '\0');
            Arrays.fill(incorrect, '\0');
        }
    }
}
```

Compile and run in the file's directory:

```bash
javac -encoding UTF-8 DataHashVsPasswordDemo.java
java DataHashVsPasswordDemo
```

**Exact stdout** (tested on JDK 24; output is identical on JDK 17+ despite the random salt):

```text
sha256(abc)=ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
sameData=true
modifiedData=false
passwordCorrect=true
passwordWrong=false
samePasswordNewSalt=true
```

Explanation of each result:

1. `sha256(abc)` is fixed; the same byte sequence always produces the same digest.
2. `sameData=true` because both messages are identical. `modifiedData=false` because changing the content from `invoice=42` to `invoice=43` changed the digest.
3. `passwordCorrect=true` because verification used the **salt and iterations read from the record**, deriving the same output.
4. `passwordWrong=false` because an incorrect password derives a different result.
5. `samePasswordNewSalt=true` because each save calls `SecureRandom` to create a fresh salt; **never store the same fixed verifier across accounts sharing a password**.

In `storePassword`, the record has the structure:

```text
pbkdf2-sha256$600000$<base64-salt>$<base64-verifier>
          │       │              │
      algorithm  cost       derived data
```

In production, prefer a standard record format/encoder supported by your framework or library rather than inventing an ad-hoc format. **Base64 is only an encoding**, not encryption or secret protection. Salt and verifier can be stored in text columns or corresponding byte/binary DB fields. Store full algorithm/version identifiers and parameters so algorithms and costs can be upgraded in a controlled manner.

### Explaining the APIs in the Example

- `MessageDigest.getInstance("SHA-256")`: computes a **fast data digest**, not designed for password storage.
- `SecureRandom.nextBytes(salt)`: generates an unpredictable salt that differs on each save. Never use `Random` or current time to generate salts.
- `PBEKeySpec(char[], salt, iterations, 256)`: packages password, salt, cost, and 256-bit output length for derivation.
- `SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256")`: JDK-provided PBKDF2-HMAC-SHA256 implementation. When used as a password verifier, store the derived value; **do not casually reuse this value as a data-encryption key**.
- `PBEKeySpec.clearPassword()`: clears the password copy managed by the spec after derivation. `Arrays.fill(password, '\0')` clears the application-owned array after use; it does not guarantee erasing every copy created by the runtime or other libraries.
- `Base64`: encodes bytes into storage-safe text; decode back to bytes during verification.
- `MessageDigest.isEqual(expected, actual)`: compares derived arrays in a way designed to avoid early-exit byte-loop timing differences; with controlled verifier lengths, this is suitable for the comparison step. It does not by itself eliminate timing leaks across the entire login flow.

**Note on test data:** creating passwords from string literals in `main` is strictly for runnable demos and tests. In real applications, receive passwords over secure input channels; never hardcode, log, or retain passwords as immutable `String` objects in memory longer than necessary.

## 6. Implementing Registration and Login Flows

Separate **two distinct phases**:

**During registration or password change:**

1. Receive the password over a protected connection; enforce current password policy and check against breached passwords when possible.
2. Select an approved algorithm. For Argon2id, use a vetted implementation; for JDK-only PBKDF2, apply a benchmarked cost.
3. Generate a fresh random salt **every time a password is set**. Derive the verifier from the password, salt, and cost.
4. Store `algorithm/version + cost + salt + verifier` for the account; never store plaintext passwords or use an application-wide salt.
5. Clear or limit the lifetime of sensitive buffers after processing; never return hash records in API responses.

**During login:**

1. Fetch the account's hash record over a protected DB access channel.
2. Parse and **bound the cost values and input sizes** from the record to prevent excessive resource consumption caused by malformed or tampered records.
3. Use the stored salt and cost to derive from the submitted password. **Never generate a new salt** during verification.
4. Compare both verifiers with an API having appropriate timing behavior, and audit both nonexistent-account and wrong-password paths to reduce side channels; combine with rate limiting and account-enumeration protections.
5. If verification succeeds but the record uses parameters below current policy, regenerate the record with a new salt and updated cost/algorithm under a **dedicated migration plan**. The demo code above only accepts new PBKDF2 records with at least 600,000 iterations and does not implement legacy record migration.

Cost bounds per derivation must balance two risks: too low lets attackers guess offline faster; too high can overload the system during concurrent logins. To prevent DoS, enforce concurrency limits, timeouts, and size/cost bounds during verification according to system requirements.

## 7. Common Mistakes and How to Spot Them

| Wrong Practice | Problem | Correct Practice |
| --- | --- | --- |
| Storing `SHA-256(password)` | Hash is too fast to resist offline password guessing | Use Argon2id or PBKDF2-HMAC-SHA256 with proper salt/cost |
| Adding a salt to single-pass SHA-256 | Salted, yet each guess remains very cheap | Use a dedicated password hashing/KDF algorithm |
| Using the same salt for all users | Two users with the same password leave identical fingerprints | Generate a distinct random salt per record |
| Generating a new salt on every login | Never matches the stored verifier, so verification always fails | Read the salt from the stored record |
| Hashing a password in a hand-rolled SHA-256 loop | Lacks standardized properties and formal definition of a password KDF | Use a standard library/algorithm, never roll your own |
| Storing `Base64(password)` | Immediately reversible back to the original password | Store only a derived password verifier |
| Storing passwords with two-way encryption | Requires keeping a decryption key; adds risk of plaintext exposure | Store a one-way verifier |
| Believing a file's SHA-256 proves a trusted sender | Anyone replacing the file can compute a new digest | Use keyed HMAC or digital signatures |
| Comparing hashes with a hand-written early-exit loop | Can leak timing signals | Use a proper comparison API and audit the entire auth flow |
| Picking a demo cost and leaving it unchanged forever | Hardware speeds improve and production load differs from dev | Benchmark, monitor, and raise costs periodically |
| Implementing Argon2id, PBKDF2, or hash combinations manually | Hard to verify correctness and prone to subtle security bugs | Use a JDK provider or vetted library |

**Do not conflate salt and pepper:** a salt is non-secret and must be unique per record; a pepper is an application secret and, if used, must live outside the hash database. Never substitute a pepper for a salt. When an application hashes passwords on the server, protecting passwords in transit via TLS and securing servers, logs, and backups remain essential defense layers.

### What If the Data Contains Passwords and You Need to Hash a File?

For example, suppose a program manages a **user-created password configuration file**. If you only need to detect whether the file changed relative to a previous version, SHA-256 can compute a digest of the entire **file**; however, if the file is exposed, the passwords inside can still be read. Hashing a file's content **does not encrypt the file**. To protect file confidentiality, apply proper access control and encryption; to store credentials for user authentication, you still must use password hashing.

## 8. Self-Check Questions

**Question 1.** Should two accounts with the same password store the same `SHA-256(password)` string? **Answer:** No. Every password record must have its own random salt and be derived using a costed password-hashing scheme.

**Question 2.** Is `SHA-256(salt || password)` secure enough? **Answer:** No. A salt defeats precomputed tables, but SHA-256 still runs too fast to resist offline guessing.

**Question 3.** Do you generate a new salt during login? **Answer:** No. Reuse the salt and cost from the stored record, recompute the verifier, and compare. Fresh salts are generated only when creating a new record.

**Question 4.** For a new system wanting stronger resistance to GPU cracking, what should you pick? **Answer:** Prefer Argon2id via a reputable library, configuring memory/cost per OWASP guidelines and real benchmarks.

**Question 5.** Why does the Java example use PBKDF2 even though Argon2id is generally preferred? **Answer:** `PBKDF2WithHmacSHA256` is built into the JDK for a standalone demo; Argon2id requires a trusted external library. Both are costed password-hashing/KDF schemes, distinct from SHA-256 data hashing.

**Question 6.** A vendor sends a file and a SHA-256 string together. Does checking SHA-256 alone guarantee the file came from the vendor? **Answer:** No, if an adversary can alter both the file and the digest. You need a trusted digest distribution channel, HMAC, or a digital signature depending on the trust model.

## Current References

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): selecting Argon2id/scrypt/PBKDF2, salts, peppers, cost parameters, and upgrades.
- [NIST SP 800-63B-4 — Digital Identity Guidelines: Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): storing passwords against offline attacks, salt + cost, authentication practices.
- [Java SE 21 — `MessageDigest`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/MessageDigest.html): digests and `isEqual`.
- [Java SE 21 — `SecretKeyFactory`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/SecretKeyFactory.html): provider-based key-derivation API.
- [Java SE 21 — `PBEKeySpec`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/spec/PBEKeySpec.html): password/salt/iterations/key length.
- [Java SE 21 — `SecureRandom`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/SecureRandom.html): cryptographic random salt source.

Rule of thumb for choosing correctly: **SHA-256 answers “does the data have the same fingerprint?”; password hashing answers “does the user know the right password?” while making every offline guess expensive.** Pick the tool for the goal, manage salts and costs properly, and always review the security of the entire flow.