# Password verification: verifying passwords correctly and securely

**Password verification** is the process of checking whether a password just provided by a user corresponds to the **account's stored password hash**. A proper system **does not decrypt the hash to recover the original password** and does not need to store plaintext passwords either. Instead, it uses a dedicated password hashing algorithm to check the candidate password against the **salt, work factor, and algorithm version of the stored record**, then returns a true/false result.

From a security perspective, password verification is only **one step** of account authentication: a matching hash does not mean a login session can be issued immediately. The system must also consider guessing attempt limits, account status, MFA, risk detection, session policies, and concurrent credential changes.

This lesson belongs to the **Password Verification** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The goal is to design a verification flow resilient against offline and online guessing, distinguish password hashing from general encryption, understand how salt/work factor participate in verification, properly use Argon2id, bcrypt, scrypt, and PBKDF2, and upgrade hashes without disrupting accounts.

## 1. Basic verification model

Suppose a user registers with password `P`. The application generates a random salt `S`, chooses a KDF policy `C`, and stores:

~~~text
storedHash = PasswordKDF.hash(password=P, salt=S, params=C)
~~~

In modern libraries, the stored value is usually **self-describing**, containing the algorithm name, version, cost parameters, salt, and derived output. Example format of Argon2id:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt_base64>$<digest_base64>
~~~

This is a structural template, **not a usable hash**. When signing in, the user provides `P_candidate`, and the application calls:

~~~text
valid = PasswordKDF.verify(storedHash, P_candidate)
~~~

The library detects or is given the appropriate algorithm, extracts the **stored** salt and cost, performs the required derivation, and matches the result using a secure mechanism. There is no `decrypt(storedHash)` step and **no new salt is generated during normal verification**.

### Differences between registration and verification

| Stage | Inputs | Salt and parameters used | Output |
|---|---|---|---|
| Initial password creation | New password | **New salt**, current KDF policy | Hash and metadata to store |
| Login verification | Candidate password and stored hash | **Salt/cost/version from the record** | True or false |
| Password change/reset | New password after confirming appropriate authorization | **New salt**, current policy | New hash replacing the old record |
| Hash upgrade after valid verification | Password just entered correctly | **New salt**, target parameters/algorithm | Stronger hash with conditional update |

**One correct password can produce many different hashes** when different salts are used. Therefore, you cannot call `hash(candidate)` with a new salt and compare the newly generated string against the stored string; the results will usually not match even if the user entered the right password.

## 2. Components involved in verification

A credential record needs to provide enough data to verify, without storing information that allows recovering the plaintext:

| Component | Example | Role during verification | Needs to be secret? |
|---|---|---|---|
| Algorithm identifier | Argon2id, bcrypt, scrypt, PBKDF2-HMAC | Select compatible verifier | No |
| Version/format | Argon2 v=19, bcrypt `$2b$` | Determine how to interpret the record | No |
| Salt | Per-hash random bytes | Exact old value must be used to verify | No |
| Work factor | Argon2id m/t/p, bcrypt cost, PBKDF2 iterations | Reproduce the exact original computation | No |
| Derived value | Digest/tag in the hash string | Compare against output from candidate password | Not plaintext; still sensitive data |
| Policy encoding/version | Rules for converting password to bytes | Ensure registration and login process identical bytes | No, but must be clearly defined |
| Pepper, if applied | Secret key managed by the service | Required for the designed pepper combination method | **Yes** |

A unique salt prevents direct reuse of computations across accounts; the **work factor** increases the cost of each offline guess; an optional **pepper** adds a dependency on a server-side secret. These components do not increase the inherent entropy of the password chosen by the user.

Some hash strings already embed the algorithm/salt/cost; custom structures (especially PBKDF2) require a sufficiently explicit schema and metadata encoding. Do not simply store a 32-byte digest and expect the application to infer the algorithm, salt, or iteration count years later.

## 3. Verification flow from HTTP to login session

A sound flow should clearly separate **password checking** from **completing authentication**:

~~~mermaid
sequenceDiagram
    actor U as User
    participant API as Auth API
    participant DB as Credential Store
    participant KDF as Password Hash Library
    participant MFA as Additional Checks

    U->>API: POST credentials over TLS
    API->>API: Rate limit and validate input
    API->>DB: Look up record by normalized identifier
    DB-->>API: Stored hash and metadata or not found
    API->>API: Validate format, algorithm, and cost bounds
    API->>KDF: verify(candidate password, corresponding hash)
    KDF-->>API: True or false
    alt Invalid or invalid account
        API-->>U: Generic authentication error
    else Valid
        API->>MFA: Check MFA, status, and risk
        MFA-->>API: Additional verification result
        alt Authentication complete
            API->>API: Optionally upgrade hash in a controlled manner
            API->>API: Issue session with appropriate privileges
            API-->>U: Login successful
        else Incomplete
            API-->>U: Continue required authentication step
        end
    end
~~~

Key steps:

1. **Receive password over a secure connection:** use HTTPS/TLS; avoid placing passwords in URLs/query strings, request logs, or analytics tools.
2. **Validate input limits:** request byte count, data types, password length, identifier format; do not let malformed input processing consume unbounded resources.
3. **Apply anti-abuse controls:** rate limiting and concurrency throttling for KDF tasks before allowing too many requests to trigger expensive hashing.
4. **Look up credential:** use an identifier normalized per application rules. Do not guess the algorithm solely from digest length if the schema does not specify it.
5. **Validate hash metadata:** allow only approved algorithms/versions; bound cost and salt/digest sizes to prevent corrupted records from causing overload.
6. **Call a dedicated verify API:** use the exact salt, version, and cost of the stored record; return true/false without exposing internal structure.
7. **Complete authentication conditions:** MFA, account status, risk signals, security events, and secure session issuance.
8. **Upgrade hash if needed:** after valid verification and according to policy, create a new hash from the just-entered password with a fresh salt and a conditional update.

No step needs to send the password hash back to the client or store the plaintext password. If a "forgot password" feature is needed, perform a **new password reset via a verified recovery channel**, never send the old password.

## 4. A one-way hash is not decryptable encryption

This is a misconception that causes design flaws:

| Mechanism | Can it be reversed to plaintext with a decryption key? | Suitable for storing passwords? |
|---|---|---|
| Symmetric encryption, e.g., AES-GCM | Yes, with the appropriate key and data | Should not be used as primary mechanism; key compromise allows password recovery |
| Direct SHA-256 on password | No corresponding decryption operation | No: too fast to compute, vulnerable to offline guessing |
| Argon2id/bcrypt/scrypt/PBKDF2-HMAC with proper salt and cost | No decryption operation | **Yes**, when algorithm/parameters are chosen and libraries are used properly |

An adversary does not need to invert the function to guess a password: they can try `123456`, a common word, or variations based on personal information, and run the same verification mechanism. **One-wayness** is not a guarantee that every password is hard to guess. For low-entropy passwords, each guess must be made expensive by a password KDF, and the system must also limit online attempts.

## 5. Choosing a verifier: Argon2id, bcrypt, scrypt, PBKDF2

| Algorithm | Information needed to verify | Key operational notes |
|---|---|---|
| **Argon2id** | Version, salt, m (KiB), t, p, digest | Evaluate RAM, CPU, parallelism, and bound parameters before computing |
| **bcrypt** | Prefix/version, cost, embedded 128-bit salt, and output | CPU cost scales with cost; check the **72-byte** limit of many implementations |
| **scrypt** | Salt, N/r/p parameters, output length, and schema version | Monitor RAM/CPU; do not allow records to force abnormal parameters |
| **PBKDF2-HMAC** | PRF/HMAC, salt, iterations, dkLen, schema/encoding | Primarily CPU-bound without strong memory hardness; compare digests properly |

For new applications, Argon2id is typically preferred when supported by libraries and environment requirements. bcrypt, scrypt, and PBKDF2-HMAC can still be used in appropriate contexts. Do not change a system simply by changing an algorithm name string: the verification method and data format must genuinely be compatible.

### Salt and parameters in self-describing hashes

Common bcrypt formats such as `$2b$12$...` contain the cost along with the encoded salt. PHC-style Argon2id strings typically contain m/t/p and the salt. During verification, the library takes the **stored** string to reproduce the computation itself. Do not split out the salt and reassemble it manually when a standard API already handles this.

If an application uses PBKDF2 with a custom schema, it must store at least the PRF, iterations, salt, output length, and digest. Never pick the current iteration count to verify a record created with an old iteration count: the results will not match.

### Notes on pepper

If a credential was created using a peppered mechanism, verification must perform the **exact same versioned pepper combination method**. For example, with a vetted design using HMAC preprocessing:

~~~text
input = HMAC(pepperKeyByVersion, encodePassword(rawPassword))
valid = Argon2id.verify(storedArgon2idHash, input)
~~~

This is a logical expression, not a mandatory default formula. The pepper must be stored in a separate secret store, not alongside the database; a missing pepper or secret-store error must **fail closed**, never dropping the pepper to "try another verification mode" or falling back to a default key.

## 6. Use the verify API instead of handling hash strings manually

A common mistake:

~~~text
# WRONG: create a new hash with a new salt and compare strings.
newHash = passwordHasher.hash(candidate, currentCost)
isValid = (newHash == storedHash)

# RIGHT: the library extracts salt and cost from storedHash.
isValid = passwordHasher.verify(storedHash, candidate)
~~~

The second example describes the **behavioral contract**. Parameter order for `verify` depends on the library: some libraries take `verify(hash, password)`, while others take `compare(password, hash)`. Do not rely on generic function names to skip reading the documentation for the actual library version.

Trusted libraries handle formatting, cost, salt, and sensitive comparison. Manually parsing hashes via substrings, computing digests yourself, and comparing with `==` can introduce compatibility bugs or timing leaks. With PBKDF2 using low-level derivation APIs, after validating the digest length, you must use a **constant-time byte comparison** provided by a cryptography library; do not use ordinary string comparison.

### Unicode and converting passwords to bytes

Password KDFs process **bytes**. Two visually similar strings may not share the same Unicode representation. If registration uses raw UTF-8 while login trims, changes case, or normalizes differently, the exact same typing action can produce different bytes, causing verification to fail.

Rules:

- Choose and document a consistent encoding per hash generation; usually UTF-8, without automatically modifying the user's password.
- Do not silently strip leading/trailing whitespace or alter entered characters.
- If Unicode normalization is applied, enforce a consistent policy and have a compatibility plan for legacy hashes; do not change rules on a single endpoint.
- With traditional bcrypt, some implementations only process the **first 72 bytes**. 72 bytes **does not mean 72 characters**; do not silently accept silent truncation.
- Set reasonable input size limits to prevent CPU/RAM abuse, while avoiding overly restrictive length limits that discourage users from choosing long passphrases.

An encoding policy changed years later is a security compatibility issue, not just a UI detail.

## 7. Timing attacks and account existence leakage

A login path can inadvertently provide clues even when the password is wrong. For example:

~~~text
Non-existent account:
  DB returns null -> reject immediately (very fast)

Existing account, wrong password:
  DB returns bcrypt/Argon2id hash -> run KDF -> reject (slower)
~~~

If the difference is stable enough to measure over multiple attempts, an attacker can infer **which email/username has an account** (*account enumeration*). This risk increases during migration when legacy SHA-256 records verify very quickly while Argon2id records verify slowly.

Controls to combine:

1. **Generic error messages:** do not return "account does not exist" for the unknown branch and "incorrect password" for the known branch in the same login context.
2. **Control HTTP status codes and response metadata:** do not accidentally leak state through error codes, redirects, headers, or debug info.
3. **Controlled dummy verification path:** when no account exists, you may run verify against a **valid dummy hash** using a cost close to current policy to reduce timing differences.
4. **Rate limiting and monitoring:** limit repeated measurements to prevent bulk timing probes.
5. **Measure in practice:** inspect p50/p95/p99 across known/unknown branches, old/new hashes, and account states; do not assume a dummy hash eliminates all differences.

**A dummy hash is not a silver bullet.** It still consumes CPU/RAM and can be abused for DoS if requests are unbounded. Differences in database access, caches, old/new KDFs, account locks, or MFA delivery paths can still leak information. Do not run unbounded hashing just to force every request to take the exact same time.

### Timing-safe comparison does not solve every timing leak

Even if the final digest comparison runs in time relatively independent of secret data, **total request latency** still depends on database queries, account locks, legacy costs, pepper/KMS calls, retries, and MFA steps. Thus, "using constant-time compare" is necessary when comparing manually, but **insufficient** to prove that an authentication flow does not leak account state.

## 8. Preventing online guessing and protecting server resources

Password KDFs are intentionally expensive to slow down offline guessing after hash exposure. However, in the **online** flow, the server itself pays the KDF cost for every failed request. Without traffic controls, an attacker can use password attempts to exhaust CPU/RAM.

| Measure | Objective | Notes |
|---|---|---|
| Rate limiting by account and source signals | Limit password guessing via API | Avoid relying solely on IP, due to NAT/VPN and distributed attack sources |
| Risk-based progressive delays/challenges | Slow down bots without hard-locking all accounts | Do not create a lockout mechanism easily abused to disrupt victims |
| Limit concurrent KDF operations | Protect CPU/RAM of the auth cluster | Registration, login, and password change/reset may share resources |
| Bounded queues and admission control | Prevent queued requests from growing without bound | Do not write plaintext passwords into durable queues or logs |
| MFA, preferring phishing-resistant when suitable | Reduce takeover risk after password compromise | Only issue a session after all required factors complete |
| Secure monitoring/auth analytics | Detect attacks or performance issues | Do not log passwords, peppers, tokens, or full hashes in telemetry |

Do not lower Argon2id/bcrypt/PBKDF2 cost per request just because CPU usage is high. Attackers can deliberately generate load to force the server into creating weak hashes during registration or rehashing. Instead, shed/limit load and update policies through a verified change process.

**Offline attacks still require a strong password KDF, per-record salt, and hard-to-guess passwords.** Rate limits and MFA do not directly restrict guesses against a stolen copy of the hash table.

## 9. Pseudocode for a secure verification workflow

This is language-agnostic pseudocode, **not an API to copy verbatim into production**. The example assumes the application has a `passwordHasher` that enforces algorithm/version checks and an explicit credential management policy.

~~~text
function signIn(identifier, submittedPassword, requestContext):
    enforceTlsAndRequestSizeLimits(requestContext)
    normalizedIdentifier = normalizeAccountIdentifier(identifier)
    checkLoginRateLimits(normalizedIdentifier, requestContext)

    account = findAccount(normalizedIdentifier)

    # Select a valid hash for the verify path, even if the account does not exist.
    if account exists:
        credential = account.passwordCredential
        requireAllowedAlgorithmVersionAndCost(credential)
    else:
        credential = approvedDummyCredential()

    passwordBytes = encodePasswordWithVersionedPolicy(
        submittedPassword, credential.encodingVersion
    )

    withBoundedKdfPermit():
        try:
            valid = passwordVerifier.verify(
                credential,
                passwordBytes
            )
        catch KnownInvalidHashOrVerificationError:
            valid = false
            recordOperationalErrorWithoutSecrets()

    if not account exists or not valid:
        registerFailedAttemptAndRiskSignal()
        return genericAuthenticationFailure()

    # A valid hash only confirms the password step.
    if not account.isAllowedToSignIn():
        return safeAccountStatusResponse()

    result = performRequiredMfaAndRiskChecks(account, requestContext)
    if not result.completed:
        return continueOrRejectAuthenticationSafely()

    # Can be done after full auth to avoid rehashing on requests that fail MFA.
    if credentialNeedsUpgrade(credential, currentHashPolicy):
        withBoundedKdfPermit():
            replacement = passwordHasher.hash(
                encodePasswordWithCurrentPolicy(submittedPassword),
                currentHashPolicy
            )  # Fresh salt, current cost and format.
        replaceCredentialOnlyIfUnchanged(account.id, credential, replacement)

    recordSuccessfulAuthenticationWithoutSecrets()
    return issueLeastPrivilegeSessionAfterAllChecks(account)
~~~

Explanation of key choices:

- **Dummy hash:** use a single valid record matching an approved algorithm and cost to reduce enumeration. When the system has multiple KDF versions, also evaluate timing discrepancies; do not accept arbitrary hashes from the client to execute.
- **Bounded error catching:** corrupted hashes, unknown versions, or KMS errors must never result in successful authentication. Infrastructure errors should be classified as operational errors where appropriate, rather than silently turned into "wrong password" across all monitoring logs.
- **Rehash after MFA:** the example illustrates the conservative choice of avoiding extra KDF work for a known password that has not completed the second factor. If a product rehashes immediately after the password step, it must assess risk/traffic and ensure consistency.
- **Do not keep plaintext longer than needed:** verification and rehashing need the password currently present in the request. Never put plaintext into durable job queues, logs, analytics, or databases for deferred processing.
- **Non-existent accounts and locked accounts:** client responses must be designed to prevent enumeration, while internal metrics remain sufficient for incident analysis.

### Note on account status

If an account is disabled or has an unconfirmed email, do not rely solely on error messages, processing time, or HTTP codes that make account existence easy to guess. However, you do not have to run unbounded KDFs for every locked account: the design must balance **status confidentiality** and **load resilience**.

## 10. Preventing concurrent overwrites during hash upgrades

A user might change their password on device A while a login request on device B verifies the old hash and attempts to upgrade its parameters. If B writes the new hash without checking the current record, B can **overwrite the password just changed** on A.

A common solution is **optimistic concurrency control / compare-and-swap**:

~~~text
oldCredential = credential used for successful verification
newCredential = hash(currentlySubmittedPassword, freshSalt, newPolicy)

UPDATE credential
SET password_hash = newCredential.hash,
    password_hash_version = newCredential.version
WHERE account_id = accountId
  AND credential_version = oldCredential.version;

if affectedRows == 0:
    # Hash changed: do not overwrite; evaluate whether processing must rerun.
    discard newCredential
~~~

This is SQL pseudocode: design transactions and the `credential_version` field so that every credential change consistently increments the version. Do not overload `password_hash_version` as both the algorithm version and the concurrency counter; **algorithm version** and **record version** are two different kinds of metadata.

When changing or resetting a password, the system can increment `credential_version`, revoke sessions per policy, and record an audit event. If a rehash update fails because the record changed, **do not continue authenticating based on the old password while ignoring a critical change**: the session policy must verify credential freshness and account status before issuing a session.

## 11. Migrating old hashes and adjusting work factors

A long-lived database may contain multiple record types:

~~~text
account_A -> bcrypt cost=10, per-record salt
account_B -> argon2id m=65536,t=3,p=1
account_C -> pbkdf2-hmac-sha256, iterations=...
account_D -> legacy unsalted SHA256(password)
~~~

Verification should rely on **trusted format/metadata** of each record, not guesswork based only on string length:

1. For current hashes: verify using the stored salt/cost.
2. For older hashes still permitted for support: verify using a constrained compatibility verifier, and if successful, create a new hash from the just-entered password.
3. For records with unknown algorithms or errors: do not brute-force arbitrary formulas; use a safe handling procedure or require a password reset.
4. For accounts that have not logged in for years: either maintain a time-bound legacy path or transition to reset based on risk level.

### Why can't all hashes be upgraded via a database script?

Password hashes are **one-way**. Running `Argon2id(oldBcryptHash)` is not equivalent to `Argon2id(password)`; it is a different protocol, carries compatibility risks, and does not remediate previously leaked copies of the weak hash. To generate a standard hash from the password, the system needs either **the password correctly provided by the user at verification time** or **a new password set through a recovery flow**.

### Increasing cost does not mean changing the salt during verification

Suppose an old bcrypt hash uses cost=10, and the new policy requires cost=12. The first login must still verify with **cost=10 and the old salt encoded in the record**. Upon successful verification, create a **new** hash with cost=12 and a fresh salt. Trying to verify the old record with cost=12 right away will cause the correct password to fail.

Similarly, PBKDF2 HMAC and iterations must come from the record being verified, and Argon2id uses its corresponding m/t/p. Do not accept exorbitant costs or disallowed algorithms simply because they appear in a stored record.

## 12. Easily overlooked design mistakes

| Mistake | Consequence | Correct approach |
|---|---|---|
| Re-hashing password with a new salt and comparing strings | Valid passwords are usually rejected | Call the library `verify` with the stored hash |
| Using SHA-256 directly assuming "non-decryptable means secure" | Very fast offline guessing | Use a dedicated KDF with salt and work factor |
| Using current parameters to verify legacy records | Hash mismatches even for the right password | Verify using old metadata; rehash after valid verification |
| Returning "account not found" vs "wrong password" differently | Facilitates account enumeration | Neutral responses, timing evaluation, and rate limits |
| Comparing custom PBKDF2 digests with `==` | May create a timing leak channel | Use verify API or proper constant-time comparison |
| Not bounding cost/memory from stored hashes | Tampered records can exhaust CPU/RAM | Allowlist algorithms, parameters, and concurrency controls |
| Ignoring bcrypt's 72-byte limit | Passwords differing past byte 72 may both be accepted | Clear input/encoding policy, test library behavior |
| Dropping pepper when the secret store fails | Weak verification path or broken mechanism | Fail closed; maintain a key recovery procedure |
| Issuing a session immediately on password match, skipping MFA | Bypasses required authentication factors | Issue session only after full authentication |
| Rehashing without concurrency checks | Overwrites a newer password | CAS/transaction with credential version |
| Rehashing via plaintext passwords in a job queue | Increases plaintext exposure risk and lifecycle bugs | Rehash within protected verification context, never persist plaintext |
| Lowering cost whenever CPU is high | Attackers can trigger weak hash creation | Shed/limit load and change policy via approved process |

## 13. Practical scenarios

### Scenario A — Salt changes during login

An application calls `bcrypt.hash(inputPassword, cost=12)` and compares the string to the stored bcrypt hash instead of calling `bcrypt.compare(inputPassword, storedHash)`.

**Analysis:** Each `hash` call generates a new salt, producing a different hash even when the password is correct. Use the compare/verify API taking the **entire stored hash**, which already includes the salt and cost from creation.

### Scenario B — Non-existent account rejected too quickly

The system returns an error within a few milliseconds when an email is not found, but takes noticeable time running Argon2id for a valid email with an incorrect password.

**Analysis:** This is a signal that can lead to enumeration. Return a generic response, protect with rate limits, and consider a valid dummy hash record for the non-existent account branch. Then benchmark realistic branches. Do not use dummy hashes as an excuse to skip DoS protections.

### Scenario C — Legacy hash has low cost

A user logs in with bcrypt cost=9, while current policy mandates a stronger configuration.

**Analysis:** Verify first with cost=9 and the old record's salt. After valid authentication, use the just-entered password to create a new hash under the benchmarked policy with a fresh salt and conditional update. Do not edit the cost number directly in the hash string and do not try to decrypt the old password.

### Scenario D — Password succeeded but MFA incomplete

An account uses MFA. Once the password matches, the backend immediately issues a full-privilege access token without waiting for OTP/passkey.

**Analysis:** Password verification succeeded algorithmically, but the **account authentication workflow failed**. Post-password state should only allow proceeding to the required step, never issuing an authenticated session. If a temporary challenge/session is used for MFA, restrict its scope, lifetime, and binding to the specific flow.

### Scenario E — Concurrent password change and rehash

Device A changes to a new password while device B just verified the old hash and is about to rehash with a higher cost.

**Analysis:** If B overwrites unconditionally, the system could restore the old password's hash. Use CAS based on credential version and re-evaluate session validity before granting access when credentials have changed.

### Scenario F — PBKDF2 with 64-byte DK

An application assumes that because `dkLen=64`, the password has 512 bits of entropy and needs no rate limit.

**Analysis:** KDF output length does not give human-chosen input higher entropy. PBKDF2 raises guessing cost, yet attackers can still guess common passwords. Online flows still need rate limits, MFA, and session management.

## 14. Password verification acceptance test suite

| Test case | Expected result |
|---|---|
| Correct password, current hash | Verifies true; issues session only after full status/MFA checks |
| Wrong password | Verifies false, no privileges granted, no technical details leaked |
| Two hashes for same password with different salts | Both verify true for the same password despite differing hash strings |
| Non-existent account | Response does not easily enumerate accounts; rate limited with appropriate timing handling |
| Legacy hash with lower parameters | Verifies with exact old parameters, rehashes to new policy after valid authentication |
| Truncated, corrupted, or unknown-version hash | Fails closed, no unhandled crash or client-chosen algorithm |
| KDF cost tampered to huge value | Blocked by resource policy before allocating excessive CPU/RAM |
| Account locked, disabled, pending, or requiring MFA | Never issues full-privilege session solely on password match |
| Unicode passwords, whitespace, bytes exceeding bcrypt limit | Compatible with versioned encoding policy; no silent truncation |
| Missing pepper/KMS if used | Does not fall back to dropping pepper; handles failure safely |
| High rate limits and concurrent KDF load | Bounded queues, CPU/RAM within budget, no automatic cost reduction |
| Concurrent rehash and password change requests | Does not overwrite new credential; CAS updates properly |
| Input fuzzing with long data, wrong types, malformed payloads | No uncontrolled memory/CPU errors, no data leakage |
| Log, telemetry, backup, and audit inspection | No plaintext passwords or peppers; only necessary safe metadata logged |
| Migration across Argon2id/bcrypt/scrypt/PBKDF2 or legacy | Verifies accurately per version with a legacy deprecation path |

Run both **unit tests** for the verify API and **integration/load tests** against the real endpoint. Tests checking only `true/false` are insufficient to catch account enumeration, pre-MFA session issuance bugs, resource abuse, or rehash race conditions.

## 15. Pre-production checklist for verification flows

- [ ] Password hashing uses Argon2id/bcrypt/scrypt/PBKDF2-HMAC with per-record salt and benchmarked cost, never raw SHA-256.
- [ ] Records store sufficient algorithm, version, salt, work factor, and input format info; never store plaintext or decryptable ciphertext.
- [ ] Verification uses a dedicated API with the **stored hash**, never generating a new salt at check time or comparing two newly hashed strings.
- [ ] Byte/Unicode rules, input size limits, and bcrypt 72-byte compatibility (if used) are defined.
- [ ] Algorithm allowlists, work factor bounds, and record format checks run before executing KDFs.
- [ ] Rate limits, concurrent KDF limits, and signup/login abuse controls are in place.
- [ ] Error responses avoid easy account enumeration; timing differences checked, including non-existent account and legacy branches.
- [ ] Sessions are issued only after all required authentication factors, account status checks, and risk checks complete.
- [ ] A rehash plan exists using verified passwords, fresh salts, CAS updates, and handling for unsupported legacy accounts.
- [ ] Costs are never silently lowered under overload; KDF latency, CPU/RAM, and policy-classified error rates are monitored.
- [ ] Plaintext passwords, peppers, tokens, and sensitive credential data are never logged or placed in durable queues.
- [ ] KMS failure, corrupted hashes, Unicode, account status, race conditions, migration, and MFA scenarios have been tested.

**Conclusion:** True password verification means **checking a candidate password against a stored password hash using the exact salt, algorithm, and work factor of the record**, not decrypting the hash or generating a new hash with a random salt for string comparison. A secure system must also defend against online guessing, bound CPU/RAM costs, minimize account identity leakage, enforce MFA and account status, and upgrade hashes from verified passwords with fresh salts. **Strong KDFs protect leaked data; sound authentication workflows protect active logins** — both are essential.
