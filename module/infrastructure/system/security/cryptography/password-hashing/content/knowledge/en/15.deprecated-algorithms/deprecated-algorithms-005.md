# Unsalted Hashing: Risks and How to Eliminate the Deprecated Design

**Unsalted password hashing** is a method of storing a value derived from a password **without combining a unique random salt for each hash creation**. For example, a legacy system might directly store `SHA256(password)` or `MD5(password)`. The same input password processed identically yields the exact same digest, regardless of which account owns that password.

This design is especially dangerous when an attacker obtains a copy of the database. They can use **one computation per candidate password** to match against many unsalted records, spot accounts sharing identical digests, leverage off-the-shelf wordlists, and even use precomputed lookup tables. If the algorithm is also a fast hash like direct MD5, SHA-1, or SHA-256, each guess is also very cheap.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the goal is not merely making passwords "unreadable" in the database, but **storing and verifying passwords against offline guessing**, distinguishing password hashing from standard encryption, knowing how to use salts, selecting computational costs, and upgrading hashes. This lesson belongs to the **Deprecated Algorithms** chapter and focuses on **unsalted hashing**, how to identify it, its impact upon exposure, and planning a transition to properly configured Argon2id, bcrypt, scrypt, or PBKDF2-HMAC.

## 1. How Does Unsalted Hashing Work?

Suppose a legacy system uses:

~~~text
stored_hash = SHA256(UTF8(password))
~~~

When two accounts have the same password, their outputs are identical:

~~~text
Alice: password = "MatKhauViDu!" --> H(password) = d1
Bob:   password = "MatKhauViDu!" --> H(password) = d1
Carol: password = "KhacMatKhau" --> H(password) = d2

Database:
  Alice -> d1
  Bob   -> d1
  Carol -> d2
~~~

The values `d1` and `d2` are illustrative symbols, not real hashes. In this scheme, seeing two equal digests strongly indicates that two users entered the same byte sequence, although mathematically hash functions can exhibit **collisions** between different inputs. One should not claim that a digest always uniquely identifies the original password.

The system has no `decrypt(hash)` step: cryptographic hashing is a one-way derivation, unlike encryption with a decryption key. Yet the absence of decryption **does not mean** the password is well protected. An adversary only needs to test a candidate:

~~~text
candidate = "MatKhauViDu!"
digest = SHA256(UTF8(candidate))

if digest matches one or more stored values:
    the candidate may be accepted by the verifier for those records
~~~

Breaking SHA-256 is unnecessary to perform this kind of guessing. Practical difficulty depends on the **user password distribution**, the cost of checking one candidate, and the number of records across which results can be reused.

## 2. What Is a Salt and How Does It Change the Output?

A **salt** is random data generated via a **CSPRNG** (*cryptographically secure pseudorandom number generator*) for **each password hash creation**. A salt is not an extra password and **does not need to be kept secret**. It is stored alongside the record so the system can verify user-entered passwords later.

A properly designed password KDF has the logical form:

~~~text
salt_A = secureRandomBytes(16)
hash_A = PasswordKDF(password_A, salt_A, approved_cost)

salt_B = secureRandomBytes(16)
hash_B = PasswordKDF(password_B, salt_B, approved_cost)
~~~

If `password_A` and `password_B` are identical while `salt_A` and `salt_B` differ, the two hashes normally differ. Crucially, the system no longer verifies all accounts with **one shared computation per candidate** when salts differ.

| Characteristic | Unsalted Hash | Hash with Unique Random Salt |
|---|---|---|
| Two accounts with the same password | Usually produce the same hash under the same algorithm/encoding | Usually produce different hashes |
| Precomputed hash lookup tables for common passwords | Easily reused across all compatible records | Cannot be directly applied to fresh salts |
| Result of computing a candidate for account A | Can be directly compared against B | Must be recomputed with B's salt to test against B |
| Can the salt be stored alongside the hash? | No salt present | **Yes; this is normal behavior** |
| Does a weak password become hard to guess? | No | **No** |
| Can an adversary with hash and salt test candidates offline? | Yes | **Yes**, but must pay the appropriate cost per salt/guess |

Salts prevent computational reuse and differentiate records. **A salt does not add entropy to the underlying password** and does not make an ultra-common password secure. Therefore, a salt must accompany a **dedicated password KDF with a work factor**, not substitute for a KDF.

### What Does a "Unique" Salt Mean?

A new salt should be generated for every hash creation event: **registration, password change, password reset, and rehash after valid login**. Never reuse a single static system-wide salt, an email-derived salt, or an immutable per-account salt across password changes.

A random **16-byte (128-bit)** value is a common choice when supported by the algorithm/library, though exact sizing must follow the KDF's specification. For example, standard bcrypt embeds a 128-bit salt inside the hash string; Argon2id, scrypt, and PBKDF2 also require salts per the chosen API and policy.

Storing the salt alongside the password hash is **correct** behavior; only a server-side secret like a **pepper** (if used) needs separate storage. Confusing salts with peppers commonly causes two mistakes: unnecessarily trying to "hide the salt" and using a **single shared secret** instead of unique salts.

## 3. What Advantages Does Having No Salt Give an Attacker?

### 3.1. Comparing Records with Identical Digests

With unsalted hashes and consistent input encoding, two accounts using the same password usually generate the same digest. If the table leaks, an adversary can group by digest to spot repeated values even before recovering any plaintext.

Matching digest groups **are not absolute proof that account holders shared a password**, as collisions and implementation differences remain possible. Nonetheless, duplicate groups indicate a major security flaw: an adversary can prioritize high-frequency digests in their cracking plan.

### 3.2. One Guess Can Test Many Accounts Simultaneously

Suppose there are **100,000** unsalted hashes sharing format and algorithm. An adversary picks **10,000** common passwords as a test list:

~~~text
Unsalted hashes:
  ~10,000 candidate hash computations
  look up results against the set of 100,000 stored digests

Hashes with 100,000 distinct salts:
  up to 100,000 * 10,000 = 1,000,000,000
  derivations across every (account, candidate) pair
  to test the full list against every account
~~~

This is a **derivation-count model**, not an exact prediction of runtime or hardware expense. An adversary might target only a subset of accounts, stop once a password is found, use breached wordlists, or apply other optimizations. A system might also share setup work or parallelize guesses.

Even so, the core difference holds: **unique salts eliminate the gain of hashing a candidate once and matching that single output across all accounts**.

### 3.3. Common Password Tables and Rainbow Tables

An adversary can precompute hashes of common passwords before any database is leaked. When a database is unsalted, those results can be reused across many systems sharing the same algorithm and byte-conversion rules. **Precomputed tables** and **rainbow tables** are time-memory trade-off techniques supporting fast lookups.

When each account has a random salt, a table precomputed for one salt **does not directly match** other salts. Covering many salts requires handling far more cases, typically making precomputation unattractive in storage and compute resources.

**Do not misunderstand:** Rainbow tables are not the only way to crack passwords. In many modern scenarios, adversaries simply run dictionary attacks with dedicated cracking tools. Salts stop work reuse across salts; a **password KDF's work factor** is what makes each individual test resource-intensive.

## 4. Distinguishing "Unsalted" from "Too Fast"

These two flaws often appear together, yet architecturally they are **distinct**:

1. **No unique salt:** exposes duplicate patterns and enables reusing derived values across accounts.
2. **Using a fast hash function for password storage:** makes each candidate check very cheap even when attacking **a single** record.

| Password Storage Method | Unique Salt? | Dedicated Guessing-Resistance Cost? | Assessment |
|---|---|---|---|
| `MD5(password)` | No | No | **Unsuitable** |
| `SHA1(password)` | No | No | **Unsuitable** |
| `SHA256(password)` | No | No | **Unsuitable** |
| `SHA256(salt || password)` | Yes, if salt is generated properly | No, because SHA-256 is still very fast | **Insufficient for password storage** |
| PBKDF2-HMAC with a **fixed salt** for all accounts | No unique salt | Has iteration cost | **Misconfigured**; needs a fresh salt per hash |
| bcrypt with vetted cost and library-generated salt | Yes | Yes | Can be suitable; mind input limits and performance |
| Argon2id with random salt, benchmarked m/t/p | Yes | Has both CPU and memory cost | Typically preferred for new systems |
| scrypt/PBKDF2-HMAC with unique salt and proper params | Yes | Yes, per each KDF's characteristics | Can be suitable under deployment constraints |

SHA-256 remains a **useful cryptographic hash function** in other tasks, such as processing messages or digesting **high-entropy random tokens** under an appropriate design. Do not conclude "SHA-256 is completely obsolete" just because it is **too fast to use directly on human passwords**.

MD5 and SHA-1 also suffer from known **collision resistance** weaknesses in relevant security contexts. However, the most immediate reason not to use MD5/SHA-1/SHA-256 directly as password hashes is **excessively low candidate-testing cost**, even without exploiting any collision flaw.

## 5. How Does a Public Salt Help When a Database Leaks?

Yes, it does. A sound password hashing design never relies on hiding the algorithm, salt, or work factor. When an adversary dumps the entire credential table, they can read:

~~~text
algorithm = argon2id
params    = m=65536,t=3,p=1
salt      = <public value from record>
hash      = <derived value>
~~~

These details let the adversary test candidates offline. A salt's benefit is not keeping the adversary **ignorant of how to compute**, but forcing an independent derivation per record and preventing work reuse across salts. Argon2id's approved memory/time cost makes those guesses resource-intensive.

Never say "a salt adds 128 bits of entropy to the password": the adversary normally **knows the salt**, and password entropy still comes from how the user chose the password. Nor does a 128-bit salt turn a 6-digit PIN into a secret with 128 bits of guessing resistance.

A pepper is a different concept: an **application-side secret** managed outside the hash table, which can increase protection when only the database leaks. A pepper does not replace a unique salt, and if an adversary compromises both the application and the pepper, the added protection can be lost.

## 6. Identifying Systems Storing Unsalted Hashes

During a legacy system inventory, determine:

- **Storage format:** a column containing 32, 40, or 64 hex characters may suggest MD5/SHA-1/SHA-256, but **length alone is inconclusive**; it could be a different derived value or encoding.
- **Verification contract:** how the code path actually builds the hash; are there salts, peppers, iterations, HMACs, or versioned structures?
- **Origin and deployment era:** which records use legacy algorithms, which use a modern KDF, and whether incompatible encoding variants exist.
- **Cross-record duplication:** duplicate digest rates can serve as a clue, not a substitute for verifying the actual design.
- **Metadata storage:** are there algorithm/version/iterations/salt columns, or does it rely solely on string length?
- **Exposure scope:** backups, read replicas, analytics tools, and access controls that may hold copies of legacy hashes.

Do not **guess the algorithm solely from length** and run batch conversions. When uncertain how a record was created, obtain evidence from historical deployment contracts, authorized test vectors, or a password reset plan rather than trying arbitrary formulas against user passwords.

### Example of a Versioned Format

~~~text
credential record A:
  algorithm = "legacy-sha256-unsalted"
  hash      = "<64 hex characters>"
  encoding  = "utf8-legacy"

credential record B:
  algorithm = "argon2id"
  hash      = "$argon2id$v=19$m=...$salt$derived"
~~~

This is illustrative data. Explicitly representing the algorithm helps scope legacy verification paths, identify records needing upgrades, and avoid guessing versions from unreliable strings.

## 7. Migrating from Unsalted Hashes to a Secure Password KDF

**Legacy hashes cannot be decrypted to recover original passwords.** Consequently, migration must rely on **valid user-supplied passwords** or a protected password reset flow.

A safe plan can proceed in phases:

### Phase A — Stop Creating New Unsalted Hashes

Select an organization-approved target algorithm, typically **Argon2id** if the ecosystem supports it. Where constraints exist, bcrypt, scrypt, or PBKDF2-HMAC can be used per policy. Benchmark KDF parameters on real infrastructure and generate unique salts via CSPRNG.

All **new registrations, password changes, and password resets** must hash under the new policy. Do not wait until all old accounts migrate before stopping weak hash creation.

### Phase B — Introduce Versioning to Credential Records

Every record must unambiguously specify how to verify it, including algorithm, salt, cost, and version where relevant. Argon2id/bcrypt hashes can use self-describing formats; legacy hashes need an explicit legacy marker. Accept only algorithms/versions on a controlled **allowlist**.

### Phase C — Verify Legacy and Rehash After Valid Login

Typical flow:

~~~mermaid
flowchart TD
    A["Login over TLS"] --> B["Rate limit, validate input"]
    B --> C["Read versioned record"]
    C --> D{"Hash type?"}
    D -->|Unsalted legacy| E["Verify with allowed historical algorithm"]
    D -->|Current KDF| F["Verify using stored hash, salt, and params"]
    E --> G{"Password correct?"}
    F --> G
    G -->|No| H["Reject with generic message"]
    G -->|Yes| I{"Hash upgrade needed?"}
    I -->|No| J["Check MFA, account status"]
    I -->|Yes| K["Create new hash from submitted password, fresh salt"]
    K --> L["Conditional update, prevent overwrites"]
    L --> J
    J --> M["Issue session after full authentication"]
~~~

Pseudocode illustrating the **processing contract**, not a specific library API:

~~~text
function verifyAndUpgrade(accountId, suppliedPassword):
    enforceLoginRateLimit(accountId)
    credential = loadCredential(accountId)
    passwordBytes = encodeAccordingToCredentialPolicy(
        suppliedPassword, credential.encodingVersion
    )

    if credential.scheme == "legacy-sha256-unsalted":
        computed = SHA256(passwordBytes)
        valid = constantTimeEqual(computed, decodeLegacyDigest(credential.hash))
        needsUpgrade = true
    else if isApprovedPasswordKdf(credential.scheme):
        validateStoredHashFormatAndCostBounds(credential)
        valid = passwordHasher.verify(credential.hash, passwordBytes)
        needsUpgrade = passwordHasher.needsRehash(
            credential.hash, currentPolicy
        )
    else:
        return genericAuthenticationFailure()

    if not valid:
        return genericAuthenticationFailure()

    if needsUpgrade:
        # Generate a fresh salt and current cost; never hash the old hash string.
        newHash = passwordHasher.hash(
            encodeAccordingToCurrentPasswordPolicy(suppliedPassword),
            currentPolicy
        )
        updateCredentialOnlyIfUnchanged(accountId, credential, newHash)

    requireAccountStatusChecksAndMFA(accountId)
    return authenticatedSessionAfterAllChecks()
~~~

**Use the unsalted SHA-256 branch only for confirmed legacy records**, and establish a retirement plan. Never expose an endpoint letting clients choose the algorithm or cost. `constantTimeEqual` is just one requirement for comparing properly sized digests; it does not replace controls against account enumeration via responses/timing or rate limiting.

For non-existent accounts, return a generic authentication failure and consider bounded dummy computation to reduce timing differences. During migration, a **fast legacy hash** and a **slow new KDF** may introduce timing discrepancies; assess the risk of distinguishing account types, without running unbounded KDF work solely to mask timing.

### Phase D — Handling Accounts That Never Log In

Accounts that do not return will **never supply the original password for rehashing**. Depending on risk and migration deadlines, an organization can:

1. Keep the legacy verification branch for a short, monitored, clearly bounded window.
2. Require password resets via a verified recovery channel using sufficiently random, expiring, single-use tokens.
3. After a legacy table leak or under high risk, enforce mandatory password resets, session revocation, and appropriate user notifications.
4. After the migration deadline, remove legacy creation/verification code once no needed records remain or a reset path covers them.

Do not "upgrade" by running Argon2id over the **old SHA-256 digest** and treating the result as `Argon2id(password)`. Chaining hashes creates a bespoke verification protocol with compatibility risks and does not salvage weak hash copies if an adversary obtained them earlier. The standard migration goal is **creating a new hash from the user-supplied password**, or from a new password upon reset.

## 8. Why Post-Incident Upgrades Do Not Fix Old Hash Copies

Suppose an adversary copied the unsalted `SHA256(password)` table at time T0. At T1, the application migrates all active accounts to Argon2id with unique salts.

**At T1**, data currently stored in the system has improved. However, the unsalted copy held by the adversary **does not turn into Argon2id**. The adversary can still use the T0 data to guess unchanged passwords, and if users reused those passwords elsewhere, the risk persists.

Thus, incident response goes beyond swapping algorithms:

- Determine the scope, timeframe, and likelihood of hash exfiltration.
- Assess password popularity and guessability under the prior policy.
- Decide which accounts require password resets; ensure users **change their passwords**, rather than merely rehashing the same potentially compromised password.
- Consider revoking sessions/refresh tokens, strengthening MFA, and checking compromise indicators.
- Notify, monitor, and handle backups/legacy hashes per legal and information security policies.

Moving to a strong KDF is essential for storage **from the migration onward**, but cannot make an adversary "forget" leaked data.

## 9. Practice Reviewing Storage Designs

### Case A — "Unsalted MD5 Is Still Hard to Decrypt"

An application has a `password_md5` column holding unsalted MD5 digests of user passwords.

**Assessment:** Unsuitable. MD5 has cryptographic security issues in many contexts, is a fast hash, and lacks a unique salt. Having no decryption API does not stop dictionary attacks. Stop creating new MD5 hashes, plan legacy verification and rehashing to a strong KDF, or reset accounts based on risk.

### Case B — "We Added a Salt, Still Using Direct SHA-256"

A team implements `SHA256(salt || password)` with a 16-byte random salt.

**Assessment:** The salt partially addresses work reuse across accounts. However, SHA-256 remains fast, so an adversary targeting a single hash can test vast numbers of candidates within a compute budget. A dedicated password KDF with a vetted work factor must be used, not just adding a salt to a fast hash.

### Case C — "Using the Same Salt String = Application Name"

All accounts are stored using PBKDF2-HMAC with `salt="my-app"` and a high iteration count.

**Assessment:** Even with iterations, a static salt is **not independent per hash creation**. Two users with identical passwords/configs produce identical outputs; an adversary can reuse computations across accounts sharing the salt. Generate a fresh random salt for each hash and store it alongside the result.

### Case D — "Many Digests Are Equal, So It Must Be Unsalted SHA-256"

A team inspects only the database and notices many identical digests.

**Assessment:** This is a clue warranting investigation, not sufficient to identify the algorithm. It could be duplicate records, synthetic test data, a static salt, or another construction. Review the actual creation/verification contract from authoritative implementation sources before deciding on migration. Never attempt migration by guessing a formula from hash length.

### Case E — "Rehashing Every Digest with Argon2id Is Good Enough"

A team takes `legacyDigest` and stores `Argon2id(legacyDigest, newSalt)`, still verifying by computing the legacy digest first.

**Assessment:** This is a **two-layer protocol dependent on the legacy algorithm**, not a clean replacement with `Argon2id(password)`. It can cause compatibility traps, and if `legacyDigest` leaked earlier, an adversary can still crack against the old copy. The recommended approach is upgrading with a valid password or a secure reset, not wrapping hashes as an automatic substitute for password rotation.

## 10. Acceptance Testing for Eliminating Unsalted Hashing

| Test Case | Expected Behavior |
|---|---|
| Create two new password hashes for the same password | Fresh salt each time; hash strings normally differ and both verify |
| Same password across multiple new accounts | Cannot match raw hashes to infer identical passwords |
| Register / change / reset after policy update | Creates hashes exclusively with the current KDF and fresh salts |
| Login on verified legacy record, right password | Verifies via permitted historical algorithm, then rehashes from the submitted password |
| Login on legacy record, wrong password | Rejects; never creates a new hash or marks the account upgraded |
| Account on new KDF | Verifies using stored salt/cost; does not generate a new salt during normal verification |
| Malformed legacy or modern hash | Fails closed; never guesses algorithm, crashes, or runs unbounded cost |
| Concurrent password change and rehash | Does not overwrite newer credential; conditional update applies |
| Timing delta between legacy/new and non-existent accounts | Responses do not easily leak account state; KDF load is bounded |
| Accounts that never log in again | Reset policy or legacy sunset plan exists; not left indefinitely |
| Simulated legacy DB leak | Evaluates exposed legacy copy separately; does not treat migration as retroactive remediation |
| Inspect logs, backups, queues, telemetry | No plaintext passwords, peppers, or unnecessary sensitive details |
| Unicode, encoding, and length tests | Legacy path preserves historical rules; new hashes enforce clear byte/Unicode policy |

## 11. Checklist for Removing Unsalted Hash Designs

- [ ] Accurately identified unsalted hashes from creation/verification contracts, **not just digest length**.
- [ ] Stopped creating new hashes with direct MD5/SHA-1/SHA-256 or KDFs using static/shared salts.
- [ ] Selected a dedicated password KDF (Argon2id, bcrypt, scrypt, or PBKDF2-HMAC) per approved policy.
- [ ] Generating a fresh random salt per hash via CSPRNG, storing full algorithm/salt/cost/version metadata.
- [ ] Not adding salt entropy to password entropy; recognizing salts **do not prevent all offline guessing**.
- [ ] Benchmarked work factors and enforced resource limits for registration, login, and password changes/resets.
- [ ] Scoped legacy verification path with a retirement plan; rehashing only after valid password verification.
- [ ] Not rehashing legacy digests and calling them plaintext hashes; inactive accounts covered by a reset policy.
- [ ] Protections against account enumeration, rate limits, MFA, and policy-compliant session handling in place.
- [ ] Migration uses conditional updates to avoid overwriting concurrent credential changes.
- [ ] If legacy tables were ever leaked, a separate incident response plan exists; not assuming an algorithm change invalidates leaked copies.
- [ ] Tested Unicode/encoding compatibility, malformed hashes, legacy data, and verified plaintext is never logged.

**Conclusion:** Unsalted hashing is a deprecated password storage design because identical passwords produce identical digests across accounts, exposing duplicates and letting adversaries reuse computations or lookup tables. When paired with fast hashes like direct MD5, SHA-1, or SHA-256, offline guessing risk becomes severe. The sustainable solution is a **password KDF with unique random salts and an appropriate work factor**, combined with a plan to **verify legacy hashes and rehash from valid passwords** or **securely reset passwords** for accounts that cannot migrate. Salts, KDF cost, and login protections are complementary layers—not substitutes for one another.
