# What Is bcrypt? Usage and Limits in Password Storage

## 1. The Problem bcrypt Was Created to Solve

When a user registers an account, the application needs to verify their password on subsequent logins without **needing to know or recover the original password**. If passwords are stored in plaintext, a single database breach immediately exposes every password. If passwords are replaced with `SHA256(password)`, an attacker who reads the hashes can still test a huge number of guessable passwords, because SHA-256 is designed to compute quickly.

**bcrypt** is a *password hashing* algorithm with an adjustable computational cost (*work factor* or *cost*). It is designed so that each password check takes significantly more work than a fast hash function; as computers get faster, the system can increase the cost parameter for new hashes.

This is the opening lesson of the **bcrypt** chapter in the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. It helps learners:

- Understand what bcrypt is and why it differs from general-purpose hash functions and reversible encryption.
- Explain the roles of a unique **salt** and the **cost** parameter in defending against offline guessing.
- Recognize the hash format, how password verification works, and how to upgrade the cost.
- Understand the **72-byte** limit and the risks around Unicode handling, long passwords, and legacy configurations.
- Know when to keep using bcrypt and when to choose **Argon2id, scrypt, or PBKDF2**.

**Core takeaway:** bcrypt remains a practical option for many existing systems when used properly, but for new applications where circumstances allow, **Argon2id is generally preferred** because of its memory-hard design.

## 2. How Does bcrypt Work Conceptually?

bcrypt is built on the **Blowfish** key schedule mechanism and the *EksBlowfish* (*expensive key schedule*) technique. The algorithm transforms a password, a salt, and a cost parameter into a verification value; the application stores this value instead of the original password.

```mermaid
flowchart TD
    A["User-entered password"] --> B["Encode into bytes using a consistent rule"]
    B --> C["bcrypt(password_bytes, salt, cost)"]
    D["Unique random salt per hash"] --> C
    E["System-configured cost"] --> C
    C --> F["Hash string containing version, cost, salt, and output"]
    F --> G[("Database: password_hash")]
    H["Login: candidate password"] --> I["bcrypt.verify against stored hash"]
    G --> I
    I --> J{"Match?"}
    J -->|Yes| K["Proceed to MFA/session step"]
    J -->|No| L["Reject with a generic message"]
```

Basic workflow:

1. **Hash creation:** the library generates a random salt, uses the selected cost, computes bcrypt, and returns a hash string containing everything needed for later verification.
2. **Hash storage:** the database stores the resulting string. There is no need to store an additional plaintext copy or reversible encrypted version of the password.
3. **Verification:** the library extracts the version, salt, and cost from the old hash string, runs the verification check on the password the user just entered, and returns true or false.
4. **Upgrading:** when the submitted password is valid and the current cost is higher than the old cost, the application can generate a new hash with a new salt and store it as a replacement.

There is no "decrypt bcrypt" operation to recover the original password. When a user forgets their password, the system needs a **password reset** workflow using verified recovery proof, rather than sending the old password.

### Salt and cost serve two separate purposes

| Component | Role | What it does not solve |
| --- | --- | --- |
| **Salt** | A distinct random string for each hash, reducing the chance that two accounts with the same password produce the same hash and thwarting precomputed tables | Does not make each password guess slow by design |
| **Cost** | Controls the number of work steps in bcrypt, making each password attempt take more processing time | Does not make common passwords hard to guess, nor stop an attacker from using multiple devices |
| **Hard-to-guess password** | Increases the number of candidates an attacker must test | Does not replace salt, cost, MFA, or data breach prevention |

The salt does not need to be secret. When a database is leaked, attackers typically obtain both the salt and the cost; security must rely on **password unpredictability and guessing cost**, not on "hiding the algorithm."

## 3. bcrypt Hash String Format

A bcrypt hash typically looks like:

```text
$2b$12$[22 encoded salt characters][31 encoded output characters]
```

This is a **structural illustration**, not a valid hash to pass into a verification API. A standard bcrypt string is **60 ASCII characters** long, consisting of:

| Part | Example | Meaning |
| --- | --- | --- |
| Version prefix | `$2b$` | Identifies the bcrypt variant/format supported by the library |
| Cost | `12$` | Parameter controlling computational expense |
| Salt | 22 characters in the bcrypt alphabet | Represents **16 salt bytes** |
| Verification part | 31 characters in the bcrypt alphabet | Stored result used to verify the password |

Some systems also have **`$2a$` or `$2y$`** prefixes. These variants reflect different compatibility histories and implementation bug fixes. You should not strip or edit the prefix via string manipulation and expect every library to verify it. Always check which formats are supported, especially when migrating hashes across languages or switching libraries.

The characters in the salt/hash portions use **bcrypt's own Base64 variant**; do not substitute a standard Base64 function if you handle the format yourself. The safe approach is to use the hash/verify API of a maintained library.

### What does cost mean?

The bcrypt cost is typically expressed as an integer `c`; the key-setup workload grows exponentially, qualitatively proportional to **`2^c`**. For example, increasing the cost from `12` to `13` roughly doubles the core work steps, though actual wall-clock time also depends on hardware, library, and load.

```text
cost = 10  -> baseline work level
cost = 11  -> approximately 2x level 10
cost = 12  -> approximately 4x level 10
cost = 13  -> approximately 8x level 10
```

This is a **relative** comparison, not a claim that "bcrypt cost 12 takes N milliseconds." The appropriate parameter must be chosen based on current security recommendations and **benchmarked on actual deployment infrastructure**.

## 4. Which Attacks Does bcrypt Protect Against?

### 4.1. Offline password guessing attacks

Suppose an attacker obtains the `users` table containing emails and bcrypt hashes. They pick a target hash and systematically test password candidates from common wordlists or breached datasets. Every attempt must use the salt and cost stored with that hash.

```text
leaked database
    ↓
target hash: version + cost + salt + verifier
    ↓
try "123456", "Password123!", variants...
    ↓
bcrypt checks candidate using the target hash's cost
    ↓
a match finds an accepted password
```

Increasing cost makes each attempt harder to perform at scale compared to direct SHA-256. A unique salt prevents an attacker from reusing the same precomputed results across all accounts. However:

- **Extremely common passwords can still be found early** in candidate lists.
- Attackers can **parallelize independent candidates** on their own hardware.
- bcrypt has an adjustable computational cost, but it is **not memory-hard like Argon2id or scrypt**; therefore, it does not impose the same memory capacity or bandwidth pressure on specialized hardware.

### 4.2. Online attacks

When an attacker submits password guesses through a login API, bcrypt forces the server to spend CPU per verification, yet it **does not automatically limit the number of attempts**. The service still needs rate limiting, anomalous access monitoring, account enumeration defenses, and appropriate MFA. Password hashing concurrency must also be bounded to avoid resource exhaustion under high request volumes.

### 4.3. Phishing, email compromise, and session theft

bcrypt only protects **stored passwords**. If an attacker steals a password via a phishing page, hijacks a session cookie, or abuses account recovery features, a strong hash will not automatically stop the incident. You also need phishing-resistant MFA where appropriate, session management, token protection, and single-use, time-limited password reset flows.

## 5. The Most Important Limit: bcrypt Typically Processes Only 72 Bytes

Many traditional bcrypt implementations only use up to the **first 72 bytes** of a password. This is **72 bytes**, not 72 characters or 72 letters. With UTF-8, a Vietnamese accented character or an emoji can occupy multiple bytes.

Some older libraries/versions may **silently ignore anything beyond 72 bytes**; some newer versions may **raise an error** when input exceeds the limit. Therefore, you must not assume consistent behavior across all libraries. This is also why long passwords and bcrypt hash migrations can cause login failures if not planned carefully.

### 5.1. Security consequences of truncation

In an implementation that only reads the first 72 bytes:

```text
password A = [same 72-byte prefix] + "X"
password B = [same 72-byte prefix] + "Y"
```

If the differing part lies **after** byte 72, both strings may be treated as identical input to bcrypt. This leads users to believe their passwords differ, when in fact the system does not distinguish them. Truncating in the middle of a UTF-8 sequence can also cause encoding issues.

**Do not blindly run `password[:72]`** in Python or slice 72 bytes in the UI before sending it to the server. Character slicing is not byte slicing; silent truncation is a security decision that is hard to explain and hard to change later.

### 5.2. How to handle products still using bcrypt

1. **Verify the exact library and version** in both hashing and verification environments; understand its behavior for inputs over 72 bytes, NUL bytes, Unicode, and version prefixes.
2. For **new accounts** using bcrypt directly, explicitly reject inputs over 72 bytes instead of silently truncating; also evaluate the impact on long-password/passphrase policies.
3. For **legacy hashes**, verify using the **historical input rules** compatible with how the hash was originally created, then migrate after the password is verified. Suddenly enforcing new behavior can lock some accounts out.
4. If the product needs to support long passphrases, rich Unicode, and policies allowing at least 64 characters, consider **migrating to Argon2id** instead of continuing to constrain users to 72 bytes.
5. If password pre-processing before bcrypt is unavoidable, use a **reviewed design** with explicit output encoding and proper secret management when using a pepper; never arbitrarily chain SHA-256 with bcrypt.

**Typical scenario:** a 40-character ASCII string usually takes 40 UTF-8 bytes, whereas 40 Vietnamese accented characters can exceed 72 bytes depending on their Unicode representation. A password that "looks short" on screen can still exceed the byte limit.

### 5.3. Unicode normalization

Sometimes two strings look identical but are represented by different Unicode code points. An application must decide whether to apply **Unicode normalization** (for example, NFC) and apply it consistently during both hashing and verification.

Never silently `trim()`, `lower()`, strip accents, or change normalization on only one of the two paths. If you change the encoding policy for legacy passwords, you need a compatibility verification path before upgrading the hash.

## 6. Python Example: Creating and Verifying a bcrypt Hash

This example uses the Python `bcrypt` library. The library automatically generates a salt when calling `gensalt()`; the application stores the full hash string and uses `checkpw()` to verify. The 72-byte check below **applies only to new systems with a direct bcrypt policy**; legacy accounts need a separate compatibility path.

```python
import bcrypt

CURRENT_COST = 12  # Illustrative value; choose after benchmarking
BCRYPT_MAX_BYTES = 72


def encode_new_password(password: str) -> bytes:
    password_bytes = password.encode("utf-8")
    if len(password_bytes) > BCRYPT_MAX_BYTES:
        raise ValueError(
            "Password exceeds the 72-byte limit of the current bcrypt policy."
        )
    return password_bytes


def create_password_hash(password: str) -> str:
    # Password policy checks (length, blocklist, etc.) must be done separately.
    raw = encode_new_password(password)
    stored = bcrypt.hashpw(raw, bcrypt.gensalt(rounds=CURRENT_COST))
    return stored.decode("ascii")  # Store this string in the database


def verify_password(stored_hash: str, candidate: str) -> bool:
    try:
        raw = encode_new_password(candidate)
        return bcrypt.checkpw(raw, stored_hash.encode("ascii"))
    except (ValueError, TypeError, UnicodeError):
        # Return a generic login failure response; log the event safely.
        return False
```

Demonstration:

```python
first = create_password_hash("ViDuMatKhauDuDai!2026")
second = create_password_hash("ViDuMatKhauDuDai!2026")

assert first != second  # Salt differs on each hash
assert verify_password(first, "ViDuMatKhauDuDai!2026")
assert verify_password(second, "ViDuMatKhauDuDai!2026")
assert not verify_password(first, "khong-dung-mat-khau")
```

**Limitations of the example:** it does not include minimum password policies, breached-password checks, rate limiting, MFA, database storage, session management, CSRF protection, temporary lockouts, or load testing. Never put test passwords or real hashes into production logs. Hash outputs in the example will vary across calls due to the random salt.

For older accounts created by a library that **silently truncated data past 72 bytes**, `encode_new_password()` will not be fully compatible: it immediately rejects long inputs that the old version previously accepted. During migration, maintain a separate legacy verification path, limit how long it stays active, and transition to the new configuration right after successful verification.

## 7. Upgrading Cost and Migrating from bcrypt to Argon2id

One advantage of bcrypt is that **the cost is recorded inside the hash string**. An application can verify an old hash using its stored cost, then generate a new hash with a higher cost when the user successfully logs in.

```text
old hash: $2b$10$...  -> verify with cost 10
new hash: $2b$12$... -> re-hash the verified password with a new salt
```

You cannot take a cost-10 hash and "add more rounds" to produce an equivalent cost-12 hash without knowing the original password. The new hash must be computed **from the verified password just supplied by the user** or during a valid password reset.

### 7.1. Cost upgrade example

```python
def verify_and_maybe_upgrade(
    stored_hash: str, candidate: str
) -> tuple[bool, str | None]:
    try:
        raw = encode_new_password(candidate)
        encoded_hash = stored_hash.encode("ascii")
        if not bcrypt.checkpw(raw, encoded_hash):
            return False, None

        old_cost = int(stored_hash.split("$")[2])
        if old_cost >= CURRENT_COST:
            return True, None

        # Only re-hash AFTER verifying the password is correct.
        upgraded = bcrypt.hashpw(
            raw, bcrypt.gensalt(rounds=CURRENT_COST)
        ).decode("ascii")
        return True, upgraded
    except (ValueError, TypeError, IndexError, UnicodeError):
        return False, None
```

If `upgraded` is returned, update the database conditioned on `password_hash` still matching the old hash just verified. This avoids overwriting a concurrent password change; make sure to use proper database transactions/concurrency control.

### 7.2. Migrating to Argon2id in a system with old bcrypt hashes

For new systems or applications needing higher memory cost, **Argon2id is usually the preferred choice**. Migration can happen incrementally on login:

```mermaid
flowchart TD
    A["User enters password"] --> B{"Identify stored hash format"}
    B -->|legacy bcrypt| C["Verify with bcrypt and historical rules"]
    B -->|Argon2id| D["Verify with Argon2id"]
    C --> E{"Valid?"}
    D --> E
    E -->|No| F["Login failed, apply attempt limits"]
    E -->|Yes| G{"Does hash need upgrade?"}
    G -->|Yes| H["Argon2id with new salt, current cost"]
    H --> I["Atomic update if old hash unchanged"]
    G -->|No| J["Leave hash unchanged"]
    I --> K["Proceed to MFA and create session"]
    J --> K
```

The application must **identify the algorithm from trusted formats/metadata**, not guess arbitrarily based on string length. Remember that any verification path involving Unicode or passwords over 72 bytes must be compatible with how the system previously created hashes; do not lock out a valid account merely because a library was updated.

Accounts that do not log in for a long time will remain un-upgraded. If you must retire the old algorithm by a deadline, the system can require a **verified password reset**; there is no way to upgrade every hash offline without knowing the original passwords.

## 8. Comparing bcrypt with Argon2id, scrypt, and PBKDF2

| Algorithm | Characteristics | Key advantages | Points to watch |
| --- | --- | --- | --- |
| **bcrypt** | CPU cost adjustable via `cost`, with unique salt | Widely supported and easy to upgrade cost for existing systems | Not modern memory-hard; input limit is typically 72 bytes; requires format compatibility |
| **Argon2id** | Memory-hard, adjustable `m`, `t`, `p` | Makes each guess consume CPU and memory resources; generally preferred for new designs | Must benchmark RAM usage under high concurrent verifications |
| **scrypt** | Memory-hard, adjustable `N`, `r`, `p` | Good alternative when Argon2id is unavailable | Must configure and measure memory/CPU carefully |
| **PBKDF2-HMAC** | Increases work via HMAC iteration count | High compatibility; fits certain standard/FIPS requirements | Not memory-hard like Argon2id/scrypt; must set adequate iterations |
| **Direct SHA-256/MD5** | Fast general-purpose hash | Useful for other problems | **Never use directly for password storage**; even a unique salt does not make it slow enough |

There is no universal cost equivalence across algorithms. `bcrypt cost=12` cannot be directly compared to `Argon2id t=3` or `PBKDF2 600000 iterations` by numeric value alone. You must evaluate actual computational expense and offline guessing risk on the corresponding infrastructure.

**bcrypt and memory hardness:** bcrypt has a relatively small working memory footprint compared to Argon2id/scrypt configured with substantial RAM. Attackers can parallelize many password candidates on specialized hardware. This does not render bcrypt useless, but it is why memory-hard algorithms should be considered when building new systems or upgrading.

## 9. Protecting the Entire Login Flow, Not Just the Algorithm

A system using bcrypt properly can still suffer account takeovers if other parts of the password lifecycle are neglected:

| Stage | Required protections |
| --- | --- |
| Registration | Unpredictable, sufficiently long password; block common/breached passwords; unique salt; benchmarked cost |
| Login | `checkpw` against stored hash, generic errors to prevent enumeration, rate limiting, and behavioral monitoring |
| Additional authentication | MFA, preferring phishing-resistant methods where appropriate; session and refresh token protection |
| Password change | Re-authentication for sensitive actions, new hash with new salt, consider session revocation |
| Forgot password | Random, short-lived, single-use reset token sent to a verified channel; never bypass MFA automatically |
| Algorithm/cost upgrade | Verify old hash using historical parameters; rehash once valid password is known |
| Database breach incident | Assess algorithm/cost, password quality, and related tokens; notify and trigger resets when warranted |

### Benchmarking cost in real deployments

When selecting a cost, developers should measure both **hashing and verification** times rather than relying blindly on online defaults:

1. Use hardware close to the production environment, with the exact library and version to be deployed.
2. Measure multiple iterations at candidate cost levels; inspect median and high-percentile latencies.
3. Also measure **concurrent verifications**, peak load, CPU usage, and queues.
4. Test spikes in failed logins to detect resource-exhaustion risks.
5. Establish a policy for gradual cost increases and monitor the ratio of legacy hashes remaining.

The goal is to raise the cost for password guessers while ensuring legitimate users can still log in smoothly. Setting cost too low makes offline guessing easier; setting it too high without load control can cause a denial of service.

## 10. Real-World Scenario and Exercises

A learning platform has 80,000 accounts. Existing hashes use bcrypt cost 10. Users can enter Unicode passwords and long passwords; the engineering team plans to raise the cost to 13 while upgrading the bcrypt library to a new version.

**Design analysis questions:**

1. If the old library silently truncated past 72 bytes and the new library rejects long inputs, what could happen to users who could previously log in?
2. Why does simply editing `$2b$10$` to `$2b$13$` fail to upgrade a hash?
3. If the cost is raised without measuring CPU and concurrent load, what risks might the system face?
4. What advantage does Argon2id have against specialized-hardware guessing compared to bcrypt?
5. For users who have not logged in for years, how can the retirement roadmap for legacy hashes be completed?

**Hints:** legacy hash verification must preserve the exact behavior used at creation time, and only after successful verification should the password be rehashed with the current configuration or migrated to Argon2id. The new library must be evaluated separately for Unicode and inputs over 72 bytes. Inactive accounts may require an ownership-verified password reset flow.

### bcrypt implementation checklist

- [ ] Use a trusted, up-to-date bcrypt library; verify supported hash prefixes.
- [ ] Generate a unique CSPRNG salt per hash; store the full version/cost/salt/hash string.
- [ ] Choose cost according to security guidelines and benchmarks on real infrastructure.
- [ ] Enforce a clear byte/Unicode input policy; never silently truncate passwords.
- [ ] Verify passwords with the `checkpw()` API; never assemble hashing and comparison manually.
- [ ] Handle legacy hashes compatibly before upgrading or migrating algorithms.
- [ ] Implement rate limiting, MFA, session protection, secure resets, and monitoring.
- [ ] Never log passwords, peppers, reset tokens, or sensitive credential data.

### Quick self-check questions

- Why does bcrypt differ from calling `SHA256(password)` even though both produce outputs that are hard to reverse?
- What roles do salt and cost play in offline password guessing attacks?
- When using Unicode, why can the **72-byte** limit be exceeded before reaching 72 characters?
- How does bcrypt's computational cost scale when the cost parameter increases by one?
- If you already use bcrypt and want to support very long passphrases, why is Argon2id worth considering?
- Why does a bcrypt hash record need to store version, salt, and cost alongside the output?

**Remember:** bcrypt is a password storage algorithm with a **salt and adjustable computational cost**, useful for existing systems and fundamentally different from fast general-purpose hashes. Major caveats to manage are the **72-byte** limit, parallelizable guessing, and differences across libraries/versions. A sound design pairs bcrypt or Argon2id appropriately with password policies, hash upgrades, MFA, login throttling, and secure account recovery.

### References

- Niels Provos and David Mazières, [A Future-Adaptable Password Scheme (USENIX 1999)](https://www.usenix.org/legacy/events/usenix99/provos/provos.pdf) — foundational design of bcrypt.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — algorithm selection, salts, work factors, bcrypt caveats, and upgrades.
- Python bcrypt, [pyca/bcrypt documentation](https://github.com/pyca/bcrypt) — `hashpw`, `gensalt`, `checkpw` APIs and library behavior.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — password, verification, and storage recommendations.
