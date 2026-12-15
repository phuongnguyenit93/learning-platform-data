# Outputs of a Proper Password Hashing Design

A good password storage system does not stop at the decision "use Argon2id." The required outcome is **a mechanism to store and verify passwords that can be deployed, operated, tested, and upgraded**, with technical decisions explicitly documented. A reviewer must be able to answer: if the account database is stolen, what does the attacker gain, how costly is offline password guessing, and how will the system respond when the current algorithm or parameters need to change?

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, password hashing is the process of generating a **salted, one-way derived value with controlled computational cost** to verify passwords later. It differs from general encryption: the application **never decrypts the hash to retrieve the original password**. The goal is to reduce the effectiveness of password guessing, especially when an adversary holds a database copy. No algorithm turns a weak password into a strong one or eliminates offline guessing risk completely.

## 1. Defining a "Proper Design" by Threat Model

Before choosing an algorithm, identify what an adversary can access and which controls actually take effect.

| Scenario | Core risk | Design output required |
|---|---|---|
| Account table with password hashes leaked | Adversary tests batches of passwords on their own machines, bypassing the login server | Dedicated password hashing algorithm; random, unique salt per hash generation; sufficiently high computational cost for the deployment environment |
| Online guessing via login API | Adversary submits repeated verification requests to the system | Rate limiting, anomaly detection, appropriate error responses, MFA where possible |
| Application source code or config leaked | Parameters and processing flow become known | Security never relies on hiding the algorithm, salt, or parameters |
| Both data and application-side secrets leaked | Password hashes and, if used, pepper may be exposed | Access control model, secrets management, incident response plan; never claim pepper protects against all scenarios |
| Flood of memory-intensive hash requests | Server runs out of CPU/RAM, impacting legitimate users | Concurrency bounds, input validation, load testing, and resource thresholds |

**Salt** prevents reusing computed work across accounts and ensures the same password normally produces different hashes. Salt **does not need to be secret**; it is stored with the hash. **Computational cost** makes each guess consume time, CPU, or memory. **Rate limiting** helps against online guessing, yet cannot restrain an attacker who has downloaded hashes to their own hardware. **MFA** mitigates the impact of guessed or exposed passwords, yet does not substitute for secure password storage.

## 2. Deliverable Artifacts

A design can be reviewed through the following concrete artifacts:

| Artifact | Mandatory content | Verification question |
|---|---|---|
| Threat model | Data to protect, breach vectors, offline/online attacks, and defense boundaries | Are database breach risks clearly separated from API guessing? |
| Hash policy | Algorithm, format, version, salt size, cost parameters, tuning criteria, and library selection rationale | Can someone reproduce the configuration and explain why it was chosen? |
| Storage contract | Data fields, encoded hash examples, version/parameter storage, rule forbidding original password storage | Given one record, is it clear how to verify it using the corresponding mechanism? |
| Business flows | Registration, login, password change, password reset, error handling, and session handling | Does every password entry point follow a consistent policy? |
| Upgrade plan | Legacy hash detection, compatibility verification, rehashing, handling inactive accounts, rollback, and recovery | Can algorithms or costs change without knowing original passwords? |
| Operations plan | Benchmarks, resource bounds, latency/error observability, secrets management, incident response | Can the system withstand high login load while staying secure? |
| Test evidence | Valid/invalid cases, salts, legacy hashes, malformed inputs, update races, info leaks, and load tests | Are security requirements proven through repeatable tests? |

These artifacts may live across a design document, application configuration, source code, and test suites. What matters is that **they exist, remain consistent, and have clear ownership**, rather than just a conceptual diagram.

## 3. Clear Algorithm and Parameter Policy

### 3.1. Choosing the right algorithm family

| Option | Suitable role | What to record in the design |
|---|---|---|
| **Argon2id** | Preferred for new systems when platform and libraries allow; combines memory and time cost | Memory parameter, iteration count, parallelism, salt/hash lengths; load capacity checks |
| **scrypt** | Memory-hard option when Argon2id is unavailable | Cost parameters and memory limits; library compatibility |
| **bcrypt** | Common in legacy systems; can be maintained/verified during migration | Cost factor, version, handling of the **72-byte** input limit in many implementations; strictly never truncate passwords silently |
| **PBKDF2-HMAC** | Suitable under certain platform constraints or defined compliance requirements | HMAC function, iteration count, output length, validation requirements, and parameter review plan |

MD5, SHA-1, or SHA-256 computed directly on passwords—even with a simple appended salt—are **not** suitable password storage approaches: they are built to run fast. Keyed reversible encryption does not replace password hashing either. Never combine multiple cryptographic primitives via a custom formula when vetted password hashing libraries already solve the problem.

There is no single optimal parameter set for every server. Policy must document **deployed values**, **minimum acceptable levels**, **review schedule**, and **latency/resource budgets** measured on real hardware. Illustrative Argon2id config example:

~~~text
algorithm       = argon2id
memory_cost     = 65536 KiB   # 64 MiB per computation
time_cost       = 3           # iteration passes
parallelism     = 1
salt_length     = 16 bytes
hash_length     = 32 bytes
~~~

**This is an illustrative config, not a mandate to copy verbatim.** Costs must be checked against current organizational security guidance, the library used, benchmarks, and concurrent request levels. Verify registration, login, password change/reset, and rehash paths alike.

### 3.2. Self-describing record format

PHC-style (Password Hashing Competition) string example for Argon2id:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt_base64>$<hash_base64>
~~~

In this example, bracketed items are descriptive placeholders, **not a real hash**. The string specifies algorithm, version, parameters, salt, and derived value. The library's secure random generator creates a distinct salt **every time a hash is produced**, even if the user changes to a password identical to their previous one. Two accounts with the same password therefore still normally produce different hash strings.

Minimal data contract example:

~~~sql
CREATE TABLE account_credential (
    account_id          UUID PRIMARY KEY,
    password_hash       TEXT NOT NULL,
    password_changed_at TIMESTAMP NOT NULL
);
~~~

- The **password_hash** field stores the entire string emitted by the library; column type must accommodate current **and future versions**. No need to split out the salt if the format already embeds it.
- No plaintext password fields, "recoverable" passwords, or password copies in logs, queues, analytics, crash reports, or business backups.
- Never store **pepper** in the same table. Pepper is an application-side shared secret (if policy elects to use one); it must be managed in an access-controlled secrets store with separate rotation and recovery plans. Pepper is only an extra defense layer and does not replace salt or a dedicated algorithm.
- If the system must support multiple legacy formats, version identification must be unambiguous with an allowlist of permitted algorithms. Data read from the database must still undergo structural and parameter-bound validation before entering the verifier so corrupted records or tampered parameters cannot trigger excessive resource consumption.

Password string handling policy must also stay consistent: define Unicode encoding (usually UTF-8), whether Unicode normalization is performed, reasonable input size caps to prevent resource abuse, and user guidance. **Never automatically trim, lowercase, or truncate passwords** in one flow while preserving them unchanged in another. Changing normalization rules later can break verification of existing passwords.

## 4. Deployable Registration and Verification Flows

### 4.1. Registration or setting a new password

1. Receive the password over a secure connection and enforce password policy, including breached-password checks if the service has suitable lookup capabilities.
2. Encode the password into bytes per the defined encoding rule; never alter content implicitly.
3. Call the **library's password hashing API**, letting it generate a secure random salt and compute the hash with approved parameters.
4. Persist only the hash string and required metadata; never write plaintext to records, logs, or event messages.
5. Changing a password should invalidate older sessions/authentication paths per account policy and trigger appropriate security notifications.

### 4.2. Login and verification

~~~mermaid
sequenceDiagram
    actor U as User
    participant API as Login API
    participant DB as Account Store
    participant H as Hash Library
    participant MFA as Additional Auth Step

    U->>API: Submit identifier and password over TLS
    API->>API: Enforce rate limits and request state
    API->>DB: Look up credential record
    DB-->>API: Stored hash or no account
    API->>H: Verify password against matching hash
    H-->>API: Valid/invalid result
    alt Invalid credentials
        API-->>U: Generic error response
    else Valid credentials
        API->>API: Check rehash need, conditional update
        API->>MFA: Perform MFA if required by policy
        MFA-->>API: Outcome
        API-->>U: Valid session once checks complete
    end
~~~

The following pseudocode illustrates the **behavioral contract**, not specific library API names:

~~~text
function register(account, rawPassword):
    enforcePasswordPolicy(rawPassword)
    passwordBytes = encodeAccordingToPolicy(rawPassword)
    encodedHash = passwordHasher.hash(passwordBytes, currentPolicy)
        # Library automatically generates a random salt for each hash.
    store(account.id, encodedHash)

function login(identifier, rawPassword, requestContext):
    enforceRateLimits(identifier, requestContext)
    account = findAccount(identifier)
    storedHash = account.passwordHash if account exists else fixedDummyHash
    passwordBytes = encodeAccordingToPolicy(rawPassword)

    valid = verifySafely(storedHash, passwordBytes)
        # verifySafely catches formatting/crypto errors per policy,
        # never write custom digest comparison logic.
    if account does not exist or valid is false:
        recordFailedAttemptWithoutPassword()
        return genericAuthenticationFailure()

    if passwordHasher.needsRehash(account.passwordHash, currentPolicy):
        newHash = passwordHasher.hash(passwordBytes, currentPolicy)
        updateHashIfUnchanged(account.id, account.passwordHash, newHash)

    enforceAccountStateAndRequiredMFA(account)
    return createAuthorizedSession()
~~~

Key implementation details:

- **Verify using a standard library:** the library parses salt/parameters from the stored string, recomputes the result, and performs safe comparison. Never write custom string comparisons or attempt to "decrypt the hash."
- **Generic error responses:** never directly reveal whether an account exists or the password was wrong. For nonexistent accounts, a fixed dummy hash of comparable cost can narrow timing differences; still audit leaks across HTTP status codes, messages, retry counts, and other branches. Identical response timing cannot be strictly guaranteed.
- **Guess throttling:** combine limits per account, request source, and risk signals; include safeguards against mass account lockouts intentionally triggered by attackers.
- **MFA and session issuance:** issue a full-privilege session **only after** every required authentication step succeeds. "Correct password" does not automatically mean "login complete."
- **Format and system errors:** never treat a malformed hash as a valid account, never log hashes or passwords, and never leak details via verbose user-facing error messages.
- **Concurrent update paths:** when rehashing during login, apply a conditional update keyed on the old hash or record version so you do not overwrite a password changed concurrently by another request.

Password change flows must verify current identity per policy, validate the new password, and generate a **new hash with a new salt**. Password reset flows must use short-lived, random, usage-limited recovery tokens handled securely; recovery tokens are **not** password copies and should not be stored in plaintext. Both flows should consider session revocation and user notification.

## 5. Algorithm and Cost Evolution Plan

A proper design does not lock the application into one configuration forever. The outcome must support **verifying legacy hashes during a transition period** and producing **new hashes** under current policy.

1. Define the new policy: algorithm, version, cost, and operational conditions. Benchmark and roll out incrementally when load shifts significantly.
2. At login, verify the existing hash using the branch matching its allowed format; **only when the password is valid**, evaluate whether the hash requires an upgrade.
3. If needed, compute a new hash from the password the user just entered, with a fresh salt and the new configuration; apply a conditional update to avoid overwriting concurrent changes.
4. Track the remaining legacy hash ratio **as aggregate metrics**. Accounts that never log in will not rehash automatically: establish transition policies, require password resets where appropriate, or set retirement deadlines for legacy verification paths.
5. After safe migration, restrict or remove legacy hash branches. Never automatically downgrade a new hash to a weaker algorithm simply to work around compatibility errors.

For instance, a table may hold both legacy bcrypt hashes and new Argon2id hashes side by side. The verifier parses the stored format, selects the matching algorithm from an allowlist, and generates a new Argon2id hash after a successful bcrypt login. You cannot convert a bcrypt string into an Argon2id string by "re-hashing the old hash": you need a validly entered original password or a password reset flow.

If a pepper is used, **rotating a pepper is harder than changing salts** because original passwords are usually unavailable to regenerate hashes across all accounts. The design must specify how pepper versions are handled, retention windows for old secrets, and when users are forced to reset passwords. When a database breach is suspected, assess impact scope and execute incident response; raising hash costs afterward does not recall stolen hash copies.

## 6. Operational Conditions and Measurement

An intentionally resource-heavy hash function can also exhaust service capacity without a load budget. In an Argon2id example using 64 MiB per calculation, **20 concurrent hash operations can require around 1.25 GiB of memory solely for the configured cost**, excluding application, runtime, connection, and other task memory. Measure actual numbers on target systems.

Operational design should define:

- **End-to-end path benchmarks:** median and tail latency for registration/login, peak CPU/RAM, concurrent hash count, typical load, and peak load.
- **Resource bounds:** maximum concurrent hash operations per instance, bounded queues, sensible timeouts, and overload protection. Validate anomalous inputs and hash parameters loaded from storage.
- **Tuning policy:** as hardware improves, consider raising costs to resist offline guessing; re-benchmark whenever scaling instances or changing deployment regions.
- **Safe observability:** failed verification counts, triggered rate limits, hash library errors, latency, resource utilization, and percentage of hashes needing upgrades. Metrics and logs must not include passwords, tokens, peppers, salts, or full password hash strings.
- **Access management:** restrict who can read hash tables and backups; enforce application permissions, protect secrets, and establish appropriate retention and deletion policies.

Per-server parameters do not need to be advertised publicly to end users, yet **never rely on secrecy of the algorithm or parameters for security**. Operations teams must know exact production settings for auditing, incident response, and upgrades.

## 7. Acceptance Evidence: What to Test and What Counts as Passing?

| Test case | Expected outcome |
|---|---|
| Two accounts with the same password; or hashing one account twice | Two distinct hash strings due to fresh salts, and both verify cleanly against the matching password |
| Valid and invalid password attempts | Valid password verifies through the library; wrong password is rejected with no valid login session issued |
| Record with malformed parameters, version, or salt | Fails safely, emits appropriate telemetry, never crashes uncontrollably or falsely authenticates |
| Nonexistent account vs. wrong password | External responses are not easily distinguishable by message, error code, endpoint status, or processing time |
| Login with valid legacy hash | Verifies successfully and upgrades to a hash matching current policy; subsequent logins continue working |
| Concurrent password update alongside rehash | Newer hash is not overwritten; conditional update detects the conflict |
| Password change / password reset | New hash and salt are created, older session privileges are handled properly, recovery token cannot be reused |
| High-volume guessing and high concurrent hash load | Rate limits and resource bounds hold; latency, resource use, and error rates stay within published thresholds |
| Inspection of logs, telemetry, queues, and backups | No plaintext passwords or peppers present; access to hashes and backups is restricted |
| Account subject to MFA | Full session is never issued solely because password verification succeeded |

Beyond behavioral tests, audit cryptographic library dependencies: release provenance, security patches, salt/randomness handling, verification APIs, version support, and upgrade paths. Testing does not prove passwords are unguessable; it proves controls are correctly implemented per the accepted risk model.

## 8. Example Evaluation of a Real Design

Suppose a pre-launch application proposes: "Store SHA-256 of the password with one fixed salt; compare the two strings at login; add a CAPTCHA after three wrong tries." This proposal **fails review** because SHA-256 remains too fast against offline guessing, a fixed salt fails to isolate hashes, custom string comparison is hard to keep safe, and CAPTCHA does not protect stolen hashes.

A revised design must specify: selection of Argon2id (or another justified choice), library-generated unique salts, self-describing hash format, standard verification API, online attempt throttling, upgrade flow, and benchmark results. A proposal listing only an algorithm name while omitting parameters, legacy hash handling, and acceptance criteria **is still not ready for production**.

### Checklist to conclude a design review

- [ ] Threat model explicitly separates offline guessing after database breach from online API guessing.
- [ ] Dedicated algorithm, cost configuration, library, benchmark criteria, and re-evaluation schedule are documented.
- [ ] Unique random salt per hash; storage format holds enough data for verification and upgrades.
- [ ] Plaintext passwords are never stored or logged; if a pepper is used, secret management and rotation mechanisms exist.
- [ ] Creation, verification, change, and reset flows are consistent; no silent truncation or inconsistent password normalization.
- [ ] Verification error handling, account enumeration defenses, guess throttling, MFA, and session issuance rules are in place.
- [ ] Support for reading legacy hashes, rehashing after valid verification, handling inactive accounts, and preventing concurrent overwrites is defined.
- [ ] Load testing, resource bounds, safe observability, functional testing, and incident testing are complete.

**Conclusion:** The output of a proper password hashing design is **a verifiable security contract** spanning stored data, application code, authentication flows, and operations. Argon2id, bcrypt, scrypt, or PBKDF2 is only one part of that contract. Only when the implementation team can demonstrate how hashes are generated and verified, how costs were chosen and measured, what a data leak implies, how guessing is handled, and how future upgrades work is the design concrete enough to audit and own.
