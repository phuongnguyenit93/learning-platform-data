# Salts in bcrypt: Generating, Storing, and Verifying Properly

**A salt in bcrypt** is a random byte sequence generated uniquely for each password-hashing operation. bcrypt combines the salt with the password and a **cost factor** to produce a derived value with significant computational expense. Typically, bcrypt libraries encode the algorithm version, cost, salt, and hash output into **a single string**; the application simply stores that string verbatim.

Salts solve a very specific problem: two users with the same password **should not share the same password hash**, and an attacker should not be able to reuse precomputed values directly across all accounts. A salt **is not a secret**, does not turn a weak password into a strong one, and does not replace cost tuning for slowing down offline guessing.

This lesson belongs to the **bcrypt** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. Its goal is to explain how to store and verify passwords safely against offline guessing, distinguish password hashing from general encryption, and know when to use bcrypt or consider Argon2id, scrypt, or PBKDF2. The focus here is **salts in bcrypt**, how libraries generate and encode salts, pitfalls to avoid, and verification/upgrade behavior across the account lifecycle.

## 1. Why Do Password Hashes Need a Salt?

Suppose an application stores an unsalted hash:

~~~text
user_A: password = "MatKhauViDu!"  -> hash_A = H("MatKhauViDu!")
user_B: password = "MatKhauViDu!"  -> hash_B = H("MatKhauViDu!")

hash_A == hash_B
~~~

Seeing two equal digests tells an adversary that both accounts share the same processed input—or at least the same value fed into the hash function. They can also build a lookup table of hashes for common passwords and check that table against many accounts at once.

When using bcrypt with a unique random salt:

~~~text
user_A: salt_A = CSPRNG(16 bytes)
        hash_A = bcrypt(password, salt_A, cost)

user_B: salt_B = CSPRNG(16 bytes)
        hash_B = bcrypt(password, salt_B, cost)

salt_A != salt_B   (with overwhelming probability)
hash_A != hash_B   (normally)
~~~

The outputs differ even for identical passwords because the computation depends on the salt. An attacker holding a database copy generally has to test candidates **per salt**; precomputations for one salt cannot be reused directly for another.

**Limitation:** If an adversary obtains both the hash and the salt, they can still guess a candidate password, compute bcrypt with that salt, and compare the result. Salts do not keep inputs secret. Because bcrypt deliberately consumes CPU, each attempt is pricier; the password itself must still be unpredictable and unique.

### Same password, different salt: what is actually protected?

| Question | Without a unique salt | With a unique random salt |
|---|---|---|
| Do two accounts using the same password get identical hashes? | Typically yes | Typically no |
| Can a precomputed table of common passwords be looked up across all accounts? | Easy to reuse | Cannot be directly reused when salts differ |
| Does knowing one salt help crack another account with a fresh salt? | Not applicable | Provides no direct hash-reuse advantage |
| Do short/weak passwords become hard to guess? | No | **No** |
| Does it stop an adversary who has both hash and salt from testing candidates? | No | **No** |
| Does it prevent online password guessing through an API? | No | Not directly; requires rate limiting and login controls |

## 2. Size and Encoding of a bcrypt Salt

In standard bcrypt formats, the salt is **128 bits, or 16 random bytes**. Libraries encode this salt into **22 characters** using bcrypt's custom Base64 alphabet. This is not standard RFC 4648 Base64: the alphabet and encoding details differ, so standard Base64 libraries must not be used to construct or parse bcrypt strings manually.

A modern bcrypt hash is typically formatted as follows:

~~~text
$2b$12$<22_char_salt><31_char_hash>
│   │  │              │
│   │  │              └─ encoded bcrypt result
│   │  └─ salt encoded with bcrypt's custom alphabet
│   └─ cost factor, 12 in this example
└─ algorithm version/identifier, 2b in this example
~~~

This is a **structural diagram**, not a hash usable for login. In common variants such as **`$2b$`**, the full string is normally **60 characters** long:

| Component | Characters | Meaning |
|---|---:|---|
| `$2b$` | 4 | bcrypt version marker |
| `12$` | 3 | Two-digit cost followed by `$` |
| Salt | 22 | 16 salt bytes in bcrypt encoding |
| Output part | 31 | bcrypt digest in bcrypt encoding |
| **Total** | **60** | String stored for future verification |

Prefixes `$2a$`, `$2b$`, and `$2y$` may appear in existing systems; they reflect implementation history and compatibility handling. **Do not alter prefixes** via string edits, and do not assume every library supports all variants. Older variants or those with historical bugs must be verified using an evaluated compatible library and upgraded on a planned schedule. `$2x$` is a historical variant tied to implementation bugs that requires extreme care and must never be used as the default for new hashes.

**No separate salt column is needed** when storing the self-describing bcrypt string verbatim. For example, a `password_hash TEXT NOT NULL` field normally suffices to hold the version, cost, salt, and digest. If a system intentionally splits fields to satisfy another structure, it must store them losslessly and reconstruct/verify compatibly; keeping the library's native output format is simpler and less error-prone.

### Why 22 characters for a 16-byte salt?

A 16-byte salt equals 128 bits. Each character in a 64-symbol alphabet encodes 6 bits; \(\lceil128/6\rceil=22\) characters are required to represent 128 bits. This encoding **does not increase salt entropy** and does not make the salt secret. Trailing/padding bits in the representation follow library rules, so never construct a 22-character string by picking 22 random characters and treating it as a valid salt.

## 3. Generating Salts Properly

Design principles:

1. **Cryptographically secure randomness:** use the CSPRNG provided by the bcrypt library or operating system; never use `Math.random()`, current timestamps, or simulation pseudo-random generators.
2. **Unique salt per hash:** new registrations, password changes, password resets, and rehashes must each create a fresh salt. Never reuse a fixed salt per application, per account, or per environment.
3. **Let the library manage formatting:** with standard APIs, call `bcrypt.hash(password, cost)` or equivalent so the library generates the salt itself. If calling `genSalt` explicitly, pass the returned salt untouched.
4. **Store the full hash string:** exposing the salt as part of the hash is fine; what matters is never leaking the original password, pepper (if used), or login tokens.
5. **Never generate a new salt during verification:** verification must extract the **stored salt and cost from the hash**, then compute against the submitted password. Generating a new salt on login causes normal verification to fail.

You do not need to check whether each new salt collides with existing salts in the database when the library draws **proper 16-byte random values**. The chance of two salts colliding accidentally is negligible at practical scale; what you must verify is that the CSPRNG and library are used properly.

For \(n\) independent uniform draws from a 128-bit salt space, when the collision probability is very small it is approximated by:

\[
P(\text{at least one salt collision})\approx\frac{n(n-1)}{2^{129}}.
\]

For example, \(n=10^9\) (one billion generations) gives a probability around \(1.5\times10^{-21}\). This is a **mathematical estimate assuming a sound random source**, not a guarantee for implementations using a weak PRNG, repeated seeds, or static salts.

## 4. Salt vs. Work Factor, Pepper, and Strong Passwords

Four concepts are easily conflated:

| Component | Question it answers | Boundary |
|---|---|---|
| **Salt** | How does each record get a distinct hash computation, reducing the value of precomputed tables? | Typically public; **does not** make a single candidate check much slower on its own |
| **Cost factor** | How much work does each bcrypt candidate check take? | Increases time/CPU; does not give weak passwords higher entropy |
| **Pepper** (optional) | If only the database leaks, is the adversary missing a server-side secret needed to test guesses? | Must be managed separately; if leaked alongside the database, that layer is lost |
| **Password unpredictability** | How many high-probability candidates must an adversary test? | Depends on how users create passwords, length, uniqueness, and prior breaches |

A sound design can be **bcrypt + unique random salt + benchmarked cost + sufficiently strong password**, paired with login rate limiting and MFA. Standard bcrypt includes a salt by default, but that **does not mean minimum cost is safe enough**.

bcrypt cost is usually an integer, such as 12. The core work scales roughly as \(2^{cost}\), so bumping cost from 12 to 13 typically **doubles** computational effort in the same environment. There is no single optimal default for every infrastructure: benchmark latency and concurrency on production or equivalent hardware while weighing your organization's current requirements.

bcrypt mainly raises **computational cost** with a relatively small memory state; Argon2id and scrypt allow tuning much higher **memory cost**. In a new system, Argon2id is typically preferred when supported by libraries and platforms. PBKDF2-HMAC has a role in specific compliance or platform contexts. Algorithm choice does not change the rule: **a securely generated unique salt per hash**.

## 5. bcrypt Library Usage Example

The JavaScript example below uses the common API of the `bcrypt` library in Node.js. Exact usage depends on the verified library version; this snippet focuses on salt generation and verification and does not implement a full registration/login API.

~~~javascript
import bcrypt from "bcrypt";

// Illustrative value for benchmarking, not a universal default.
const BCRYPT_COST = 12;
const MAX_BCRYPT_PASSWORD_BYTES = 72;

function validateBcryptInput(password) {
  if (typeof password !== "string") {
    throw new TypeError("Password must be a string.");
  }

  // Compatibility policy for traditional bcrypt,
  // avoiding silent processing of only the first 72 bytes.
  if (Buffer.byteLength(password, "utf8") > MAX_BCRYPT_PASSWORD_BYTES) {
    throw new Error("Password exceeds supported byte limit.");
  }
}

export async function createPasswordHash(password) {
  validateBcryptInput(password);
  // hash(password, cost) lets the library generate a CSPRNG salt.
  return bcrypt.hash(password, BCRYPT_COST);
}

export async function verifyPassword(password, storedHash) {
  validateBcryptInput(password);
  // compare() extracts salt and cost from storedHash.
  return bcrypt.compare(password, storedHash);
}

async function example() {
  const password = "ViDuMatKhau@2026";
  const first = await createPasswordHash(password);
  const second = await createPasswordHash(password);

  console.assert(first !== second); // Different salts, overwhelming probability.
  console.assert(await verifyPassword(password, first));
  console.assert(await verifyPassword(password, second));
  console.assert(!(await verifyPassword("sai-mat-khau", first)));
}
~~~

Strings in the example are solely for demonstration/testing. Never use them as real passwords. In an application:

- Never `console.log` passwords, hashes, salts, or peppers; the example only asserts boolean outcomes.
- While `first !== second` holds with overwhelming probability, it is not standalone proof of a sound CSPRNG; rely on a vetted library.
- The 72-byte check is a **deliberate policy choice when using traditional bcrypt**, not a general recommendation to cap passwords across all algorithms. If the product must support very long passwords, choose a suitable algorithm like Argon2id or an expert-reviewed pre-processing design ensuring compatibility.
- On input errors, non-existent accounts, or malformed hashes, handle responses uniformly and safely while rate-limiting verification requests.

### If you want to see the salt generation step explicitly

Many libraries provide a similar API:

~~~javascript
const salt = await bcrypt.genSalt(BCRYPT_COST);
const encodedHash = await bcrypt.hash(password, salt);
const matches = await bcrypt.compare(password, encodedHash);
~~~

`genSalt` typically returns a string containing the prefix, cost, and 22-character salt, while `hash` returns the full bcrypt string. **There is no need to call `genSalt` separately** if `hash(password, cost)` already does it automatically. Never generate a salt string once and reuse it across all passwords.

## 6. Verification: Why Never Generate a New Salt or Compare Two Hashes Manually?

During login, the application has the candidate password and the stored bcrypt string. It must let the library:

1. Parse the hash format to extract the bcrypt version, cost, and salt from the stored string.
2. Recompute the derivation from the **candidate password using that exact salt and cost**.
3. Compare the resulting values appropriately and return true or false.

~~~mermaid
sequenceDiagram
    actor U as User
    participant API as Login API
    participant DB as Account store
    participant B as bcrypt library

    U->>API: Submit identifier and password over TLS
    API->>API: Check rate limits and input
    API->>DB: Fetch stored bcrypt string
    DB-->>API: Prefix + cost + salt + output
    API->>B: compare(submitted password, stored string)
    B->>B: Parse salt, cost; compute and match
    B-->>API: true or false
    alt Invalid result
        API-->>U: Generic authentication error
    else Valid result
        API->>API: Check rehash need, MFA, and account status
        API-->>U: Issue session after full auth
    end
~~~

**Common mistake:**

~~~text
# WRONG: each hash call creates a new salt.
storedHash  = bcrypt.hash(password_at_registration, cost)
newHash     = bcrypt.hash(password_at_login, cost)
isValid     = (storedHash == newHash)    # Usually false even if password is right.

# RIGHT:
isValid = bcrypt.verify(password_at_login, storedHash)
~~~

Do not slice the 22 salt characters out of a hash and invoke bcrypt manually when the library already provides `verify`/`compare`. Manual string slicing, custom digest comparisons, or prefix edits can introduce version bugs, Unicode mismatches, and timing leaks.

For **non-existent accounts**, a dummy verification path of comparable cost can reduce timing differences relative to accounts with wrong passwords; you must still audit account enumeration risks via HTTP status codes, response bodies, and access limits. Exact equal timing across every request cannot be guaranteed.

## 7. The 72-Byte Issue and Its Impact on What Salt Protects

Many traditional bcrypt implementations process at most the **first 72 bytes** of the password, and some older implementations also differ around `NUL` bytes or encoding. **This limit is measured in bytes, not Unicode characters.**

Examples:

~~~text
"a"    -> typically 1 byte in UTF-8
"é"    -> typically 2 bytes in UTF-8
"🔐"   -> typically 4 bytes in UTF-8
~~~

If two passwords differ only **after byte 72**, some bcrypt libraries may treat them as the same password due to truncation. A fresh salt does not fix this bug: hashing with the same salt and identical processed prefix can produce the same output.

The system needs clear policies:

- Specify how Unicode strings are converted to bytes before hashing, typically consistent UTF-8. Do not arbitrarily `trim`, change case, or normalize Unicode in one flow and not another.
- Verify exact **library version** behavior regarding the 72-byte limit, NUL bytes, and bcrypt prefixes.
- Never silently truncate passwords to 72 bytes while telling users the entire password is protected.
- If using a pre-hash step for long inputs, employ an **evaluated construction** addressing output encoding, domain separation, compatibility, and legacy NUL-byte handling. Never improvise `bcrypt(SHA256(password))` as an ad-hoc patch.
- For new systems requiring long passwords and rich Unicode, consider **Argon2id** or another suitable password KDF.

The example in section 5 chose to **reject inputs over 72 bytes** to prevent silent truncation. That is a product constraint that must be communicated and evaluated for UX—not a reason to mechanically restrict password lengths across every algorithm.

## 8. Where Does the Salt Live in Storage?

Minimal data contract example:

~~~sql
CREATE TABLE account_credential (
    account_id          UUID PRIMARY KEY,
    password_hash       TEXT NOT NULL,
    password_changed_at TIMESTAMP NOT NULL
);
~~~

The `password_hash` field stores the **entire bcrypt string**, not just the 31-character output portion. Because the bcrypt string already embeds the salt and cost, there is no need for separate `salt` and `hash` columns unless a specialized compatibility requirement demands it.

Although standard bcrypt strings are 60 characters long, **never lock your schema permanently to `VARCHAR(60)`**: migrating to Argon2id, scrypt, or a newer format can yield longer strings. Using `TEXT` or a wide column makes upgrades much easier.

Never store plaintext passwords, "encrypted passwords for recovery," password copies in sessions/queues, or full hashes in logs. **Public salts** do not mean **all credential data can be public**: hash tables still require strict access control, backup protection, and minimized exposure.

### Can a salt be exposed in a breach?

Yes. In many credential-table breaches, adversaries capture the entire bcrypt string, including salt and cost. That is the **threat model bcrypt is built for**: security does not rely on hiding the salt or algorithm. Because adversaries can still guess offline, proper cost and hard-to-guess passwords remain vital.

If an organization uses a **pepper** as an application-level secret layer, the pepper must be managed independently in a secret store/KMS/HSM with key-rotation and recovery plans. A pepper **is different from a salt**; using a pepper never justifies omitting unique salts or using an inadequate cost.

## 9. Salts During Password Changes, Resets, and Rehashing

A salt is not a "permanent account attribute" generated once and kept forever. Always generate a **fresh salt every time a password hash is created**, including:

| Event | Salt behavior | Password/hash behavior |
|---|---|---|
| Registration | Generate new salt | Hash password under current policy and store full string |
| Password change | Generate new salt | Verify authorization and new password policy; write new hash |
| Password reset | Generate new salt | Validate single-use recovery token; hash new password |
| Rehash after valid login | Generate new salt | Verify old hash first, then hash submitted password under new policy |
| Normal login | **Do not** generate a salt for verification | Use stored salt/cost to verify; leave hash unchanged if no upgrade needed |

### Upgrading bcrypt cost

Suppose a system previously used bcrypt cost 10 and benchmarked policy now calls for cost 12:

~~~text
Old record:    $2b$10$<old_salt><old_hash>
After upgrade: $2b$12$<new_salt><new_hash>
~~~

When the user logs in successfully with the valid password, the application can compute a new hash at cost 12 with a **new salt**, then perform a conditional update. You cannot "edit `10` to `12`" in the old bcrypt string: when cost changes, the entire result must be recomputed from the supplied password.

The system should continue reading legacy hashes during the transition window, restrict acceptable verification costs, handle concurrent updates to avoid overwriting a recent password change, and define a policy for long-inactive accounts.

### Migrating from bcrypt to Argon2id

A common migration path:

~~~mermaid
flowchart TD
    A["Login with submitted password"] --> B["Read current hash string"]
    B --> C{"Stored algorithm?"}
    C -->|legacy bcrypt| D["Verify via bcrypt with old salt/cost"]
    C -->|new Argon2id| E["Verify via Argon2id"]
    D --> F{"Password valid?"}
    E --> F
    F -->|No| G["Reject safely"]
    F -->|Yes| H{"Upgrade needed?"}
    H -->|No| I["Proceed to account checks and MFA"]
    H -->|Yes| J["New hash with Argon2id + fresh salt"]
    J --> K["Conditional update"]
    K --> I
~~~

You cannot derive original passwords from bcrypt hashes to migrate an entire database via a batch script. Safe rehashing requires the **valid password entered by the user**, or a password reset through a secure recovery flow. Never re-hash the old bcrypt string itself and treat that as an Argon2id hash of the original password.

## 10. Protecting the Login Flow and bcrypt Budget

bcrypt does not require large RAM buffers like many Argon2id/scrypt configurations, yet it remains deliberately CPU-intensive. A login or registration endpoint flooded with requests can exhaust CPUs/workers.

Recommended controls:

- **Rate limiting and anti-abuse** by account, source, and risk signals. Avoid lockout policies that attackers can easily exploit to cause denial of service.
- **Concurrency limits:** ensure unauthenticated requests cannot trigger unbounded concurrent bcrypt computations. Account for registration, login, and password-reset endpoints.
- **Benchmarking:** measure p50, p95, p99 hash/verify times and throughput under realistic load. Stepping up cost by one nearly doubles work; never assume a fixed millisecond figure across all CPUs.
- **Reject malformed hashes or abnormal costs:** if stored data is corrupted, prevent absurdly high costs from stalling resources; verify via the library and allowlist supported versions/costs.
- **Minimize account enumeration:** return generic error messages and measure timing differences on "non-existent account" paths; dummy hashes also consume CPU budget.
- **Issue sessions only after full authentication:** a matching hash only completes the password factor; MFA, account status, and additional checks must still pass.
- **Keep secrets out of logs:** never log raw passwords, login tokens, or peppers; avoid exposing full bcrypt strings in telemetry.

Rate limiting and MFA mainly mitigate **online** guessing, whereas bcrypt salts and costs reduce effectiveness when an adversary already holds hashes and guesses **offline**. The two layers complement each other.

## 11. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using one static salt across the whole application | Identical passwords/costs produce identical hashes; computations become reusable across accounts | Generate a unique CSPRNG salt per hash |
| Using email/username as the salt | Salts can repeat/collide and break on renames; fails unique random salt design | Let the library generate random salts independent of identifiers |
| Logging salts because "they aren't secret" | Unnecessarily increases credential data exposure | Log only non-sensitive metrics and metadata |
| Concatenating salt to plaintext and hashing with SHA-256 | Hash remains far too fast; not a proper password KDF | Use bcrypt hash/verify APIs or another dedicated algorithm |
| Calling hash with a new salt and comparing strings on login | Valid passwords fail because the salt is new | Use `bcrypt.compare` against the full stored hash |
| Storing only the 31-character output without prefix/salt/cost | Missing information needed to verify or migrate | Store the entire bcrypt string |
| Generating salts with `Math.random()` or timestamps | Salts may lack randomness or repeat | Use the cryptographic library's CSPRNG |
| Confusing bcrypt's 22-char Base64 with standard Base64 | Wrong encoding, incompatible hash/verify | Do not manually encode/decode unnecessarily; use the library |
| Assuming bcrypt handles Unicode passwords of any length | Can silently truncate past 72 bytes or vary across libraries | Define a byte/Unicode policy and test it |
| Raising cost by editing characters in the hash string | String no longer matches actual computation | Rehash from a verified password with a fresh salt |
| Assuming salt protects against cracked leaked hashes | Adversaries can test candidates using the public salt | Use proper cost, strong passwords, and breach response policies |

## 12. Testing Salt Behavior in bcrypt

A meaningful test suite must verify real behavior on the exact **deployed library version**:

| Test | Expected result |
|---|---|
| Call hash twice with the same password and cost | Typically produces two distinct strings due to differing salts; both pass `compare` |
| Two accounts register with the same password | Different salts and usually different hashes; stored strings do not reveal shared passwords |
| Verify correct password against stored hash | Succeeds without generating a new salt |
| Verify wrong password | Fails; no valid session issued |
| Generate new salt and compare hash strings manually | Demonstrates why this pattern is wrong and must not be used in production |
| Inspect prefix, cost, and salt fields of test records | Matches library-supported bcrypt format; no manual editing before verify |
| Hash and verify with Unicode and multi-byte characters | Consistent under defined encoding rules and byte limits |
| Two inputs differing only after byte 72 | Must not silently accept two distinct passwords as one if policy forbids truncation |
| Truncated bcrypt record or invalid cost/version | Fails safely without crashing or running KDF over budget |
| Increase cost or switch algorithm after valid verification | New hash uses a new salt; old records continue under compatibility policy |
| Rehash racing with password change | Does not overwrite newer credentials |
| High concurrent load on registration and login | CPU, latency, and queues stay within bounds; cost is not silently lowered |
| Audit logs, backups, and metrics | No plaintext passwords/peppers; credential data protected by access control |

### Mini-exercise: analyze three statements

**Statement A: "Salts are secret, so they must be stored in KMS."** False. A bcrypt salt is normally public inside the hash string and must be stored to verify logins. KMS is useful for a **pepper**, which is a different secret.

**Statement B: "Two accounts with the same password should share the same bcrypt hash for fast comparison."** False. Unique random salts intentionally yield different hashes as a security benefit. Verify each account individually via `compare` against its own hash.

**Statement C: "Upgrading cost from 10 to 12 only takes editing three characters in the database."** False. Cost is an input parameter to the derivation; raising cost requires generating a **new hash from a known password at valid verification time**, using a new salt.

## 13. Pre-Production Checklist for bcrypt

- [ ] 16-byte salt generated from a CSPRNG by a vetted bcrypt library, unique for **every hash**.
- [ ] Full bcrypt string stored containing version, cost, 22-character salt, and digest; schema wide enough for future upgrades.
- [ ] Not trying to hide the salt, yet avoiding unnecessary exposure of full credential strings in logs and telemetry.
- [ ] Verification uses the `verify`/`compare` API against the stored hash, never generating a new salt on login or comparing two newly generated hashes.
- [ ] Cost is benchmarked and tuned for hardware, load, latency budget, and offline guessing threats.
- [ ] Explicit 72-byte, UTF-8/Unicode, and bcrypt-version compatibility policies, with no silent truncation.
- [ ] Rate limiting, CPU/concurrency caps, and MFA/account-status checks enforced on the login flow.
- [ ] Tested malformed records, abnormal costs, non-existent accounts, and message/timing leaks.
- [ ] Password changes, resets, and rehashes always generate fresh salts; conditional updates prevent concurrent overwrites.
- [ ] Strategy in place to upgrade cost or migrate to Argon2id while safely verifying older hashes.

**Conclusion:** A bcrypt salt is **128 random bits unique to each hash creation**, typically encoded as 22 characters within the full bcrypt string. Salts can be stored alongside the hash and need not be secret; they isolate records and thwart cross-account precomputation. Protecting passwords against offline guessing still requires an **appropriate cost factor**, hard-to-guess passwords, and an upgrade process. During verification, the library must read the **stored salt and cost**, never generate a fresh salt or decrypt the original password.
