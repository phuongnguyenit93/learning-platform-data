# What Is a Pepper in Password Hashing?

A **pepper** is a **system-managed secret** used in combination with a password and a password hashing algorithm to improve protection when an attacker only obtains the database containing password hashes. Unlike a **salt**, a pepper **must be kept secret** and **must not be stored in the same data store as the password hashes**.

Imagine an application that uses Argon2id to store passwords. If an adversary copies the accounts table, they typically obtain the hash, salt, and cost parameters. They can test many passwords on their own infrastructure to find a value accepted by the verifier. If the application also uses a pepper properly and the adversary **has not compromised the pepper secret**, testing candidate passwords offline becomes much harder because the adversary lacks the required input data.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the goal is to store and verify passwords securely against offline guessing, distinguish password hashing from decryptable encryption, choose Argon2id, bcrypt, scrypt, or PBKDF2, use salts and cost parameters properly, upgrade hashes, and protect login flows. **A pepper is an optional additional layer of defense depending on the threat model and operational capability**; it does not replace those core requirements.

## 1. How Does a Pepper Differ from a Salt?

| Criterion | Salt | Pepper |
|---|---|---|
| Nature | Random auxiliary data, typically unique **per hash creation** | Server-side secret, typically shared across many hashes under a **key version** |
| Must be kept secret? | **No** | **Yes** |
| Storage location | Typically inside the same password hash string | Secret store, KMS/HSM, or secret configuration managed separately from the database |
| Primary purpose | Prevents reuse of precomputed results; ensures identical passwords typically yield different hashes | Hinders offline guessing if only the hash table is leaked |
| Generation | Cryptographically secure pseudorandom number generator (CSPRNG) per hash | Sufficiently strong random key, provisioned and managed under the application's secret lifecycle |
| Can it be public? | Yes; security should not rely on the secrecy of the salt | No; losing confidentiality diminishes its protective benefit |
| Changes on password change | Generate a **new** salt | Does not necessarily change if key rotation is not yet required |
| Rotation | Happens naturally when creating a new hash | Requires a transition strategy and maintaining ability to verify old hashes |
| If lost | Stored alongside the hash, so verification usually remains possible | Without a valid pepper, related hashes may **become unverifiable** |

For example, Alice and Bob both choose the same weak password. Unique salts ensure their stored hashes usually differ. A shared pepper can act as an additional layer of protection if the database is stolen while the pepper management system remains secure. **Neither salt nor pepper increases the inherent entropy of the password chosen by the user.** A weak password remains easy to guess if an adversary has enough data to test candidates.

In particular, **a pepper is not a "hidden" salt**. A design that merely creates a fixed salt and renames it to pepper will lack a unique random salt per password hash, introducing the risk of computation reuse across multiple accounts.

## 2. What Threat Scenario Does a Pepper Address?

Suppose an application has a table:

~~~text
account_id | password_hash
-----------+------------------------------------------------
alice      | $argon2id$v=19$m=65536,t=3,p=1$...$...
bob        | $argon2id$v=19$m=65536,t=3,p=1$...$...
~~~

An Argon2id PHC string can describe the algorithm, version, cost, salt, and derived value. An adversary who only reads this table has enough information to try guessing passwords if the system does **not** use an additional secret. They do not need to hit the login API, so login rate limits and CAPTCHAs cannot stop **offline** attempts on a database copy.

If the application incorporates a secret pepper into password derivation, an adversary with only the hash and salt lacks the key needed to compute the corresponding candidate value. The benefit depends on the ability to **isolate data exposure scopes**:

| Scenario | How can a pepper help? | What is still required? |
|---|---|---|
| Only a database copy with hashes, salts, and metadata is leaked; pepper remains safe | Prevents or hinders the adversary from computing and matching candidates under the peppered scheme | Use a strong password KDF, unique salts, investigate the incident, and evaluate forcing password resets |
| Database **and** pepper are leaked | The protection added by the pepper is essentially nullified against an adversary who has all data | Rely on KDF cost, salts, and password unpredictability; incident response, secret rotation, and account remediation |
| Adversary compromises an application host authorized to use the pepper | Can obtain or abuse the pepper depending on actual permissions; database separation alone is insufficient | Harden the application, enforce least privilege, restrict secret access, and detect abuse |
| Only login API access, unable to read hashes | Pepper is typically **not** the primary defense; the server still verifies on behalf of the adversary | Rate limiting, MFA, monitoring, and consistent login responses |
| Database has weak direct SHA-256 hashes, with a secret pepper added | May partially mask offline testing while the pepper is uncompromised, but once the pepper leaks, guessing speed is still far too fast | Migrate to Argon2id/scrypt/bcrypt/PBKDF2 with approved parameters |
| Pepper is lost or KMS is unavailable | Logins may fail verification | Controlled secret backup/recovery, redundancy, and account recovery procedures |

**Important limitation:** A pepper does not prevent phishing, session hijacking, malware reading passwords at entry, passwords reused from other services, or authorization bugs in the application. Nor does it turn a password hash into decryptable ciphertext. A pepper is most effective when an organization can genuinely protect application secrets **better than or separately from** the exposed database.

## 3. How Does a Pepper Participate in the Computation?

Systems must not invent their own "password encryption" by concatenating a password with a secret constant and calling SHA-256. There are analyzed patterns for combining a pepper with a password KDF; the specific choice must fit the library, storage capabilities, and key rotation plan.

### 3.1. Pattern A: Pre-processing with HMAC Before Passing into the Password KDF

One straightforward pattern is to use **HMAC** with the pepper key to transform the password into an intermediate value, then feed that value into a password KDF with a unique salt and high cost:

~~~text
password_bytes = encode_password_consistently(password)
peppered_input = HMAC-SHA256(
    key     = pepper_key,
    message = "password-hash-v1" || 0x00 || password_bytes
)

stored_hash = Argon2id(
    password = peppered_input,
    salt     = random_salt_for_this_hash,
    params   = approved_cost_params
)

store(stored_hash, pepper_key_version)
~~~

The string `"password-hash-v1"` illustrates **domain separation**, helping avoid reusing the same key arbitrarily for other tasks. When implementing, byte encoding rules must be fixed and reputable HMAC and KDF libraries must be used. A fresh salt is generated for **every hash creation**, regardless of whether the pepper changes.

In this pattern, **store only the KDF hash along with the salt/parameters and the pepper version identifier**; do not store `peppered_input` and do not store the pepper key. Because the pepper is not in the database, an adversary who only obtains the record cannot reconstruct the corresponding KDF input without the key.

This is an **illustrative architectural pattern**, not an instruction to bypass library-validated APIs. Ensure the library's Argon2id receives the exact HMAC bytes; do not accidentally convert bytes into a mis-encoded string, strip `0x00` bytes, trim, or transform passwords inconsistently across versions.

### 3.2. Pattern B: Secret Parameter Supported by the KDF

Some Argon2 APIs support a separate **secret** input in addition to the password and salt. When the library provides and properly supports this per the specification, the application can pass the pepper as the secret parameter instead of building a pre-processing HMAC layer itself.

~~~text
hash = argon2_with_secret(
    password = password_bytes,
    salt     = unique_random_salt,
    secret   = pepper_key,
    params   = approved_cost_params
)
~~~

Not every high-level Argon2id API supports the secret input, and self-describing hash strings typically **do not contain the pepper or key version**. Therefore, the application must manage the pepper version externally in an explicitly designed format. Do not assume a library has a secret parameter merely because it offers Argon2id.

### 3.3. Pattern C: HMAC After Running the KDF

Another approach is to derive a value using the password KDF and then use the pepper key to compute an HMAC over the result and unambiguously encoded metadata:

~~~text
derived = PasswordKDF(password, unique_salt, approved_params)
tag = HMAC-SHA256(
    pepper_key,
    encode_unambiguously("pwd-hash-tag-v1", algorithm, params, unique_salt, derived)
)

store(algorithm, params, unique_salt, pepper_version, tag)
~~~

During verification, the application re-runs the KDF on the submitted password, computes the HMAC, and compares the tag using a constant-time comparison. **Do not additionally store the unprotected `derived` value in the database**, because doing so allows an adversary to test guesses by comparing directly against `derived`, bypassing the HMAC and pepper. This pattern requires access to a low-level derivation API, exact data encoding, and careful error handling; you cannot arbitrarily substitute `argon2.verify` on an HMAC tag string.

Patterns A and C have different implementation and operational characteristics. **Choose one pattern that has been reviewed and compatibility-tested; do not mix them arbitrarily and lose the ability to verify or upgrade.**

## 4. Example Registration and Login Flow Using a Pepper

The following example chooses **Pattern A: pre-processing HMAC + Argon2id**. This is pseudocode explaining behavior; function names and record structures must be mapped to an actual library. `pepper_key_version` is only a key ID and can be stored publicly; **it is not the pepper value**.

~~~text
policy = {
    kdf: "argon2id",
    params: benchmarked_current_params,
    currentPepperVersion: "v2",
    passwordEncoding: "documented UTF-8 policy"
}

function createPasswordHash(rawPassword):
    bytes = encodePassword(rawPassword, policy.passwordEncoding)
    key = secretStore.getActivePepper(policy.currentPepperVersion)
    hmacInput = hmacSha256(key, "password-hash-v1" || 0x00 || bytes)
    encodedHash = argon2id.hashWithFreshRandomSalt(hmacInput, policy.params)
    return {
        hash: encodedHash,                 # Contains salt and KDF parameters
        pepperVersion: policy.currentPepperVersion
    }

function verifyPassword(rawPassword, credentialRecord):
    checkAllowedHashFormatAndCost(credentialRecord.hash)
    checkAllowedPepperVersion(credentialRecord.pepperVersion)
    key = secretStore.getPepper(credentialRecord.pepperVersion)
    bytes = encodePassword(rawPassword, policy.passwordEncoding)
    hmacInput = hmacSha256(key, "password-hash-v1" || 0x00 || bytes)
    return argon2id.verify(credentialRecord.hash, hmacInput)

function login(account, submittedPassword):
    enforceRateLimitsAndAccountPolicy(account)
    if not verifyPassword(submittedPassword, account.credential):
        return genericAuthenticationFailure()

    if account.credential.pepperVersion != policy.currentPepperVersion
       or argon2id.needsRehash(account.credential.hash, policy.params):
        replacement = createPasswordHash(submittedPassword)
        replaceCredentialIfUnchanged(account.id, account.credential, replacement)

    requireAnyAdditionalMFAAndChecks(account)
    return issueSessionAfterFullAuthentication()
~~~

When an account is not found, the application needs a way to mitigate information disclosure from processing time and error messages (for example, a dummy verification path with an appropriate cost), while never logging passwords, intermediate HMAC values, peppers, or full hashes. Secret store connectivity failures must **fail closed**: never silently skip the pepper step, fall back to a hardcoded default key, or verify via a weaker path to "keep the service running."

~~~mermaid
sequenceDiagram
    actor U as User
    participant API as Login Service
    participant DB as Account Store
    participant Secrets as Secret Store/KMS
    participant H as HMAC + Argon2id

    U->>API: Send identifier and password over TLS
    API->>API: Enforce rate limits and account state
    API->>DB: Read hash, salt, parameters, and pepper ID
    DB-->>API: Credential record
    API->>Secrets: Request permission to use pepper by version
    Secrets-->>API: Key or permitted operation result
    API->>H: HMAC password then verify hash
    H-->>API: Match/mismatch result
    alt Verification succeeds
        API->>API: Rehash if upgrade needed
        API->>API: Check MFA and account permissions
        API-->>U: Issue session after full authentication
    else Verification fails
        API-->>U: Generic error message
    end
~~~

The diagram only illustrates the logical flow. With a KMS/HSM, depending on service and library capabilities, the application may **request the HMAC inside the key management device** rather than exporting the raw key into the process. If the KMS supports HMAC but has low throughput limits or higher latency, benchmark the entire login path. Never assume that every HSM/KMS or every Argon2id library supports this combined protocol.

## 5. What Should Be Stored?

The system needs to store enough information to verify and upgrade without exposing the pepper secret:

~~~text
account_credential
  account_id          = UUID
  password_hash       = "$argon2id$v=19$m=...$salt$hash"
  pepper_version      = "v2"
  password_changed_at = timestamp
  credential_version  = integer

secret manager (separate from database)
  secret/password-pepper/v1 = (secret key value v1)
  secret/password-pepper/v2 = (secret key value v2)
~~~

The strings in the example are schematic representations, not real hashes or keys.

Storage rules to enforce:

1. **The database holds only metadata:** the hash, salt/parameters in the appropriate format, pepper version, and update timestamps. There must be no plaintext pepper in columns, triggers, database backups, event queues, or configuration notes.
2. **The secret store has independent permissions:** the application account is only permitted to use the exact pepper needed for verification; operations teams have separate access controls, secret access audit logs, and recovery procedures. If both the database and secret store share the same broad access scope, the separation benefit is low.
3. **Versioned format:** store the pepper ID, HMAC/Argon2id format, cost, and password encoding policy clearly enough to run a compatible verification algorithm. Avoid guessing the version from environment names or creation timestamps.
4. **Untrusted data must be validated:** reject unknown algorithms/versions, abnormal cost parameters, and malformed records before executing the KDF. Even though the database is normally an internal store, records can be corrupted or tampered with.
5. **Do not store sensitive material in telemetry:** do not log peppers, passwords, intermediate HMACs, raw derived values, or full password hashes in logs, request traces, or crash reports. Aggregate metrics on versions, errors, and latency remain useful.

A pepper key should be generated from a CSPRNG at a length suitable for the HMAC algorithm or KDF secret usage—for example, a **32-byte** random key when using HMAC-SHA-256. Specific key length selection and key operations must follow the library and approved secret management policy, rather than deriving from guessable strings such as product names, admin passwords, or default source-code environment variables.

## 6. Can a Pepper Be Rotated as Easily as Changing a Salt?

**No.** A salt is not secret and can be freshly generated when creating a hash from a newly submitted password. A pepper is a secret that affects **how large batches of existing hashes are verified**: if you change the key, a hash created with pepper v1 usually cannot be verified directly with v2.

### 6.1. Planned Rotation

A practical plan typically includes:

1. Create **pepper v2** in the secret store and mark v2 as the key for new hashes; retain v1 to verify existing records during the transition period.
2. Attach `pepper_version` to each record. At login, select the allowed version and verify the current hash.
3. **Only after successful verification**, create a new hash from the just-submitted password using v2 and a **new salt**; if needed, simultaneously upgrade Argon2id parameters. Use conditional updates to avoid overwriting a concurrent password change.
4. Track the proportion of records still using v1 as aggregate metrics. Accounts that never log in will not automatically migrate to v2; a transition policy and potentially forced password resets are required.
5. Once v1 is no longer needed, revoke use of v1 according to an approved plan. Keeping old secrets indefinitely maintains an unnecessary risk surface.

~~~mermaid
flowchart TD
    A["User enters password"] --> B["Read hash and pepper_version"]
    B --> C["Select allowed pepper key"]
    C --> D["Verify using old version key"]
    D --> E{"Password valid?"}
    E -->|No| F["Reject login safely"]
    E -->|Yes| G{"Need pepper or cost upgrade?"}
    G -->|No| H["Proceed to MFA and issue session"]
    G -->|Yes| I["Create new hash, new salt, active pepper"]
    I --> J["Conditional update"]
    J --> H
~~~

In the **pre-processing HMAC** pattern, you cannot re-pepper all hashes using the database alone: you do not have the original passwords to recompute the HMAC with v2. In the **post-processing HMAC** pattern, if only the protected HMAC tag is stored without the raw `derived` value, you likewise cannot regenerate the tag with a new pepper from the database alone. This is an intentional consequence of designing against database-only exposure, while also creating operational cost during key rotation.

### 6.2. If the Pepper Is Compromised

Distinguish **proactive key rotation** from **compromised-key incident response**. If an attacker has already obtained both the hashes and the pepper, creating v2 for subsequent logins **does not retroactively protect the old data copy the adversary already holds**. Incident response must examine which data stores were taken, the timeline and secret access scope, password weakness, KDF parameters, session revocation, and forcing password resets where necessary.

If there is evidence that pepper v1 leaked alongside the hash table, keeping v1 "so existing users can keep logging in" should not be treated as automatically safe. Assess the risk level, potentially force password resets for accounts still on v1, and disable v1 per the incident plan.

### 6.3. If the Pepper Is Lost or Temporarily Unavailable

A record containing only a hash created with pepper v1 generally **cannot be verified** against a submitted password without v1. There is no operation to "recover the pepper from the hash." Organizations therefore need access-controlled key backup/recovery, KMS/HSM redundancy, tested recovery drills, and a policy to force password resets if a key is irrecoverably lost.

Failures to read the pepper or KMS outages must produce explicit error handling at the system layer; never intentionally return success, accept passwords without the pepper, or fall back to a hardcoded key.

## 7. How Does a Pepper Affect Performance and Scalability?

A pepper is not designed to replace password KDF cost. For instance, Argon2id consumes memory to limit an adversary's acceleration advantage, whereas pre-processing HMAC only adds a fast computation step. If you drop Argon2id and store only `HMAC(pepper, password)`, the system may resist offline guessing while the pepper is uncompromised, **but if the pepper leaks, testing candidates becomes very fast**. Therefore, you must use both a dedicated password KDF and a salt.

Measure the end-to-end latency of login:

~~~text
T_total ≈ T_rate_limit_and_lookup
        + T_secret_access_or_HMAC
        + T_password_KDF
        + T_account_checks_and_MFA
~~~

Do not treat this sum as an exact performance formula for every architecture: I/O, queuing, CPU/RAM contention, caching, and KMS design can cause actual timings to differ significantly. Benchmark under concurrent logins and slow/failing KMS scenarios.

Operational decisions typically include:

- **Using a KMS/HSM or secret manager:** determine key usage permissions, ability to execute HMAC internally, rate limits, latency, cost, and resilience.
- **Deployment process:** production, staging, and development environments need **different** peppers; key configuration updates across multiple instances must be consistent and support old versions during transitions.
- **In-memory secret caching:** can reduce latency but increases how long the key resides in process memory; weigh permission boundaries, cache lifetime, and memory exposure risks.
- **Load shedding and concurrency limits:** Argon2id/scrypt can consume significant RAM; cap concurrent hashing tasks, input lengths, and per-instance resources.
- **Non-secret observability:** monitor key read errors, pepper version distribution, verification latency, rehash counts, and resource usage, without logging data that allows reconstructing the secret computation.
- **Rollback safety:** rolling back deployments must not overwrite newer records with old algorithms/keys; multi-version application instances must agree on verification compatibility during transitions.

If an organization cannot reliably manage separate secrets, rotate, or recover peppers, adding a pepper may increase the risk of **login outages** without delivering commensurate benefit. First priority remains a proper password KDF, unique random salts, benchmarked parameters, and login flow protection.

## 8. Common Design Mistakes

| Design or Statement | Why Is It Problematic? | Remediation |
|---|---|---|
| "Pepper = a string `my-app-secret` hardcoded in source" | Easily leaked via repositories, build images, or shared configs | Generate a sufficiently strong random key; manage in an access-controlled secret store |
| "Store the pepper in a `global_settings` column in the same database" | Compromising the database immediately exposes the pepper, nullifying separation benefits | Separate the secret store and access permissions from hash data |
| "Use one shared pepper instead of salts, no per-hash salt needed" | Records with the same password can produce identical results; enables computation reuse | Use a unique random salt per hash **and** a pepper if needed |
| "HMAC-SHA-256 with a pepper is enough to replace Argon2id" | If the pepper leaks, an adversary can guess candidates at very low cost | HMAC is only an additional layer; keep a resource-intensive password KDF |
| "Store both the raw Argon2id output and the HMAC of the output" | An adversary can test passwords against the raw output, bypassing the pepper | For post-KDF HMAC, store only the protected tag and appropriate metadata |
| "Change the pepper and verify all old hashes with the new key" | Old hashes are bound to the old key and will not match | Store the version, support transition verification, and rehash after verifying a valid password |
| "If the key is forgotten, skip the pepper step so users can log in" | Previous hashes do not share the same verification algorithm; weak fallback creates a vulnerability | Fail closed, recover the key, or run a password reset workflow |
| "With a pepper, rate limiting is unnecessary" | The server remains an online oracle where adversaries can submit password guesses | Keep rate limits, MFA, monitoring, and generic error handling |
| "With a pepper, we can store plaintext passwords" | A pepper does not justify storing readable secrets | Store only policy-compliant password hashes |
| "A pepper adds 256 bits of entropy to a weak password" | The pepper is a system secret and does not alter the distribution of user password choices | State benefits accurately for database-only leak scenarios and limits when the key leaks |

## 9. Testing a Peppered Design

| Test Case | Expected Result |
|---|---|
| Hash the same password twice with the same pepper | Different salts; the two hashes typically differ; both verify correctly |
| Verify the correct password with the correct pepper version | Succeeds; issues a session only after required account/MFA checks |
| Wrong password or wrong pepper | Verification fails; no secret details leak via the response |
| Record with an unknown/corrupted pepper version | Safely rejected; does not fall back to skipping the pepper |
| Migrate v1 to v2 upon login with correct password | New hash and salt created with v2; record updated conditionally, subsequent logins succeed |
| Wrong-password login against a v1 hash | Hash is not upgraded; pepper version does not change |
| Two concurrent logins or password changes | Does not overwrite a newer credential; conflicts handled cleanly |
| Accounts that have not logged in after the transition deadline | Policy enforces password reset or supports the old key for a defined period |
| KMS failure, unusable key, missing config | Does not skip the pepper step; reports system error safely and triggers operational alerts |
| Database copy obtained without pepper store compromise | Stored records contain neither the pepper nor intermediate inputs usable for direct testing |
| Inspect logs, telemetry, caches, and backups | No plaintext passwords, peppers, or intermediate HMACs; access permissions and secret operation history controlled |
| High concurrency, pepper rotation, library updates | Latency/KDF/KMS within budget; versioned record reading remains accurate |

A very useful additional test is **simulating an attacker who only holds a database copy**: testers should verify there are no columns with unprotected KDF outputs, no pepper configs copied into backups, and no secrets accessible under database-equivalent permissions. This checks data-isolation architecture, rather than providing a mathematical proof that the pepper can never leak.

## 10. Practical Scenarios

### Scenario 1: Database Is Exposed While Secret Store Remains Separate

A system stores Argon2id hashes with unique salts and uses pre-processing HMAC with a pepper in KMS. An attacker downloads the database but has no permission to use KMS.

**Assessment:** Without the pepper, the adversary cannot construct the correct HMAC input to run Argon2id and test guesses in the usual way. This is precisely the scenario a pepper is meant to mitigate. However, logs, configurations, and other access paths must still be checked, because if the pepper leaked elsewhere, the benefit is diminished.

### Scenario 2: Pepper and Hash Table Are in the Same Backup

The development team stores `PASSWORD_PEPPER` in a configuration table and backs up that table alongside the accounts table.

**Assessment:** An adversary with the backup gets both hashes and the pepper. The primary benefit of the pepper largely disappears. Move the secret to a separate system, audit previously distributed backups, and evaluate key rotation, hash upgrades, or password resets based on risk.

### Scenario 3: Need to Rotate Pepper When Users Rarely Log In

The system transitions from key v1 to v2, but many accounts stay inactive for months.

**Assessment:** Those accounts have not resubmitted their passwords to generate hashes under v2. You cannot recompute the pre-processing HMAC using the database alone. Establish a policy to retain v1 for a controlled window, then require password resets for remaining v1 accounts. When v1 is actually compromised, the transition window must be determined by incident assessment.

### Scenario 4: Developers Switch SHA-256 to HMAC but Drop the Password KDF

A team designs `stored = HMAC-SHA256(pepper, password)` and considers it secure enough.

**Assessment:** While the pepper is uncompromised, this may hinder an adversary who only has the database; however, if the key leaks, fast HMAC allows testing vast numbers of passwords. The design must retain Argon2id, scrypt, bcrypt, or PBKDF2 with proper salts and costs, alongside a pepper management and recovery plan. A pepper is a threat-model add-on, not a replacement for password hashing.

## 11. Pre-Adoption Checklist for Using a Pepper

- [ ] Distinguished **public, per-hash salts** from a **secret, server-managed pepper**.
- [ ] Established a threat model covering both database-only exposure and combined database + pepper key exposure.
- [ ] Still using standard Argon2id, scrypt, bcrypt, or PBKDF2 with fresh salts and benchmarked cost parameters.
- [ ] Selected a validated pepper combination pattern rather than ad-hoc string concatenation with fast hashing or storing intermediate values that nullify the pepper.
- [ ] Pepper is randomly generated, stored separately in a KMS/HSM/secret manager with access control, auditing, and a recovery plan.
- [ ] Records include the pepper version and sufficient hash metadata to verify and upgrade; neither keys nor plaintext passwords are stored.
- [ ] Established a plan for key rotation, bounded legacy-hash support, rehashing upon valid verification, and handling inactive accounts.
- [ ] Established an incident plan for key loss, key compromise, or KMS outages; no fallback to a pepperless mode.
- [ ] Login flow maintains rate limiting, error protection, and policy-driven MFA; KDF/KMS latency is measured under realistic load.
- [ ] Built a test suite covering password verification, invalid versions, concurrent updates, key rotation, log protection, and account states.

**Conclusion:** A pepper is an **additional server secret** incorporated into password verification to reduce offline guessing when only the database is exposed. Salts isolate individual password hashes; the password KDF imposes a cost per guess; the pepper adds dependency on a separately managed secret. A pepper's value is only sustainable when the system properly protects, authorizes, backs up, rotates, and recovers the key—while maintaining standard password hashing and secure login controls.
