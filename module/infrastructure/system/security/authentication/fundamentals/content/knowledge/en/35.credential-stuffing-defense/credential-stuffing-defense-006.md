# Offline guessing — Protecting password verifiers when authentication data is exposed

A service is breached and an attacker obtains a copy of the account database. The database contains no plaintext passwords; each account only has a password verifier generated from the password and a salt. That reduces damage, yet does not make passwords completely safe. The attacker can take the verifier copy outside the system and test password guesses on their own hardware without sending requests to the login page. Once guessing happens off-system, online rate limits, CAPTCHA, account lockouts, and login-flow MFA cannot directly limit attempt speed.

**Offline guessing** is the process in which an attacker uses obtained password verifiers to test password guesses locally. Each guess is passed through the same hash/password-based KDF and compared against the verifier. If passwords are weak, common, or reused across services, the attacker can recover passwords without leaving additional login traces on the original system.

This lesson belongs to the **Credential guessing defense** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. It connects offline guessing with passwords, credentials, MFA, passkeys, tokens, sessions, identity federation, and account recovery. Learners will understand how to model trust boundaries and prevent verifier exposure, credential replay, and post-incident abuse, while designing password storage, algorithm upgrades, and response procedures.

## 1. Learning Outcomes

After this lesson, learners can:

- Distinguish online password guessing, credential stuffing, and offline guessing.
- Explain why exposed password verifiers allow testing guesses without going through the login endpoint.
- Assess risks of weak, common, and reused passwords and breach data.
- Select suitable password hashing/KDF algorithms such as Argon2id, scrypt, bcrypt, or PBKDF2 based on requirements.
- Explain the roles of unique salts, peppers, memory hardness, and work factors.
- Design password verifier formats carrying algorithm, parameters, and version to support upgrades.
- Plan migration from legacy hashes to stronger KDFs without knowing users' plaintext passwords.
- Combine password hashing with MFA, passkeys, breached-password screening, and secure recovery.
- Build response procedures when the verifier database or pepper is exposed.
- Write test criteria for hash parameters, salt uniqueness, rehashing, resets, and secret protection.

## 2. How does offline guessing differ from online guessing and credential stuffing?

These three attack types are related but differ in where controls apply:

| Attack type | What does the attacker do? | Where can the system exert direct control? |
| --- | --- | --- |
| Online guessing | Sends many password guesses to the login endpoint | Rate limits, throttling, risk scoring, MFA, bot detection, and monitoring |
| Credential stuffing | Tries username/password pairs from another breach on the target service | Blocking leaked passwords, anomalous login detection, MFA/passkeys, and anti-automation |
| Offline guessing | Takes password verifiers and checks guesses on attacker infrastructure | Designing hard-to-compute verifiers, protecting databases/peppers, reducing weak password value, and incident response |

Rate limits protect the login endpoint but cannot limit attacker computations on a stolen database copy. CAPTCHA also does not make a weak verifier harder to guess. MFA can prevent an attacker from logging in solely with a guessed password, yet it does not erase the risk from password exposure and does not protect weak fallback flows.

### 2.1. Why is offline guessing dangerous?

In online guessing, every attempt must traverse the target system. Requests can be rate-limited, logged, stepped up, or blocked. In offline guessing, an attacker can:

- Test guesses without sending requests to the service.
- Run trials in parallel across many devices/compute systems.
- Pause, resume, and prioritize accounts by the value of stolen data.
- Focus on common passwords, predictable variants, or passwords leaked elsewhere.
- Avoid triggering login failure alerts on the source service.

Good password hashing raises the cost of every guess. It does not turn a weak password into a strong secret, but it reduces how many guesses an attacker can check within the same time and budget.

### 2.2. Hashing is not encryption

Password verifiers are deliberately created using one-way functions. The system does not decrypt a verifier to retrieve a password; at login, the system runs the KDF on the user-entered password with the stored salt/parameters and compares the output.

If an attacker obtains the verifier, they can perform that exact check themselves. Thus, protecting the database and choosing an appropriate KDF are the two direct lines of defense against offline guessing.

## 3. Threat model and what makes passwords guessable

Attackers rarely need to try every possible string. They prioritize likely guesses:

- Common passwords or passwords in leaked lists.
- Passwords with simple patterns such as common words plus year/digits/symbols.
- Variants of old passwords or public information about the user.
- Passwords reused from other services.
- Credentials for privileged accounts, primary emails, or accounts with recovery authority over multiple systems.

Risk depends on both password quality and verifier configuration. A strong password stored with a fast hash, no salt, or a shared salt still carries major risk if the database is exposed. A strong KDF makes each guess costlier, yet cannot rescue a password already known to attackers from another breach.

### 3.1. Assets to protect

- Password verifiers and salts in the identity database.
- Peppers or keys used alongside verifiers.
- Database backups, snapshots, replicas, exports, and analytics copies.
- Secret managers/KMS/HSMs holding peppers or related keys.
- Password reset tokens, recovery codes, and post-login issued sessions/tokens.
- Logs, traces, crash dumps, and support tools that might inadvertently record secrets.

### 3.2. Trust boundaries

~~~mermaid
flowchart TD
    U[User enters password] --> A[Authentication service]
    A --> K[Password KDF]
    K --> V[(Password verifier store)]
    A --> P[Secret manager / HSM: pepper]
    A --> S[Session and token service]
    V -. database compromise .-> X[Attacker holds verifier copy]
    X --> O[Offline guessing environment]
    O -. checks guesses locally .-> X
~~~

The verifier database and secret manager must be two separate protection boundaries. If verifiers and peppers reside in the same database or are bundled in the same image, the pepper no longer adds meaningful protection when the database/image is stolen.

## 4. Password hashing and KDFs

Never use fast general-purpose hash functions like SHA-256, SHA-1, or MD5 directly to store password verifiers. Those functions are designed for speed, enabling attackers to test huge volumes of guesses. Password hashing/KDFs are designed to make every trial expensive in time and/or memory.

### 4.1. Common choices

| Algorithm | Characteristics | When to consider |
| --- | --- | --- |
| **Argon2id** | Memory-hard KDF; combines appropriate resistance to side-channel and GPU attacks | Widely preferred choice for new systems when platform support is strong |
| **scrypt** | Memory-hard KDF, increasing memory cost per guess | Systems needing a broadly deployed memory-hard option |
| **bcrypt** | Password hashing with work factor; suits legacy systems, though design/input limits must be understood | Maintaining or migrating older systems; configure cost via benchmark |
| **PBKDF2** | HMAC-iteration-based KDF; widely supported with profiles suited to compliance/FIPS environments | When compatibility or standards mandate it; use sufficient iterations and check baselines |

Algorithm choice should rely on maintained libraries, security profiles, operational feasibility, and benchmarks on production hardware. Never roll your own password hashing algorithm or combine hashes in unvetted ways.

### 4.2. Argon2id and memory hardness

Argon2id requires both computation time and memory per evaluation. Memory hardness raises the cost when attackers attempt massive parallel trials, especially on hardware optimized for parallel compute with bounded memory.

Key parameters:

- **Memory cost:** memory used per derivation.
- **Time cost/iterations:** number of processing passes.
- **Parallelism:** degree of parallelism within one derivation.
- **Salt:** unique random data per password verifier.
- **Output length:** length of the stored output.

No single parameter set fits all systems. Select baselines per current security guidance, benchmark on real hardware, and measure impact on login throughput, latency, and DoS resilience. Store parameters alongside the verifier to support future upgrades.

### 4.3. Work factor and DoS resilience

Raising KDF cost makes offline guessing more expensive, yet also makes legitimate logins consume more CPU/RAM. Attackers can send floods of login requests to force the server to execute KDFs and exhaust resources.

Balancing measures:

- Rate limiting and admission control before the KDF step as appropriate.
- Limiting concurrency and protecting authentication queues.
- Benchmarking p50/p95/p99 latency and memory per request.
- Monitoring login failure bursts, request rates, and KDF resource usage.
- Never lowering KDF parameters merely to absorb a traffic spike without review.
- Isolating authentication workers/pools if needed to bound resources.

## 5. Salt: unique per verifier

A salt is a random value stored with the password verifier and fed into the KDF. Salts do not need to be secret. Their purpose is to ensure the same password across two accounts yields different verifiers and to prevent attackers from reusing precomputed tables across all accounts.

### Requirements for salts

- Generated using a CSPRNG.
- Unique per password verifier, never shared system-wide.
- Sufficient length per library/implementation standard; 16 random bytes is common practice.
- Stored alongside the verifier and KDF parameters.
- Never derive salts from usernames, emails, user IDs, or timestamps.
- Generate a fresh salt whenever changing passwords or creating a new verifier.

A salt is not a pepper. Salts are non-secret and stored next to verifiers; peppers are additional secrets stored separately.

### 5.1. What does a salt defend against?

If two accounts share the same password, unique salts produce different verifiers. An attacker cannot compute one result and match it directly across all accounts. Salts also prevent precomputed tables from being reused directly across different salts.

A salt does not make a weak password strong. Once an attacker has the verifier and salt, they can still test guesses; the KDF and password quality govern the cost and likelihood of success.

## 6. Pepper: an additional separately protected secret

A pepper is an extra secret combined into verifier creation and checking. Unlike a salt, a pepper is not stored in the same database as password verifiers. A pepper can be stored in a secret manager, KMS, or HSM with access restricted to the authentication service.

### Benefits

- If an attacker only obtains the verifier database without the pepper, checking guesses is harder due to the missing secret component.
- Can reduce the impact of certain database-only compromises.

### Limitations

- If the authentication service, runtime memory, secret manager, or pepper key is compromised, this protection layer can be lost.
- Pepper does not replace a salt or a memory-hard KDF.
- If a pepper is lost, the system may be unable to verify legacy verifiers.
- If a pepper is exposed, verifiers cannot simply be recomputed without plaintext passwords.

### Managing peppers

- Store separately from verifier databases and backups.
- Enforce least privilege; only the authentication service gets required access.
- Encrypt/manage using KMS/HSM or an appropriate secret manager.
- Audit access and rotate per policy.
- Plan versioning and migration; never hardcode peppers in source code/container images.
- Never log peppers or expose them in error messages/telemetry.

### Pepper rotation

Because the server lacks plaintext passwords, existing verifiers cannot be bulk-rehashed immediately with a new pepper. Strategies:

1. Attach a pepper version to verifier metadata.
2. When a user successfully logs in using an old pepper, derive a new verifier with the current pepper and update safely.
3. For accounts that do not log in within the migration window, require a password reset or handle per risk policy.
4. If a pepper is compromised, assess the incident and potentially mandate password resets across the affected scope.

Do not delete an old pepper before dependent verifiers have been migrated or a clear reset/retire plan is executed.

## 7. Storing password verifiers properly

A verifier needs enough metadata for the system to verify and upgrade it:

- Algorithm and version.
- KDF parameters.
- Salt.
- Derived output.
- Pepper/key version if applicable.

Conceptual representation:

~~~text
algorithm = argon2id
version = v
memory_cost = configured_value
time_cost = configured_value
parallelism = configured_value
salt = random_unique_value
hash = derived_output
pepper_version = key-v3
~~~

In practice, use the encoded format provided by a standard library if it safely stores algorithm, parameters, and salt. Do not invent an unvalidated parser/encoding. When reading a verifier, validate the format and bound parameters so tampered data cannot cause the server to allocate excessive memory or CPU time.

### 7.1. Never store plaintext or reversible encryption

- Never store plaintext passwords.
- Never encrypt passwords with a decryptable key "for login convenience."
- Never write passwords into logs, tracing, analytics, crash dumps, or support tickets.
- Never send passwords via email/SMS or store them in events.
- Never leave password verifiers in source repositories, public artifacts, or client applications.

Encryption protects data at rest, yet if the system can decrypt passwords in bulk, an attacker obtaining the key can recover every password. Password verifiers must be produced by a suitable one-way KDF.

### 7.2. Input limits

Clearly define encoding, Unicode normalization policy, and input size limits. Never silently truncate passwords; truncation can cause two distinct passwords to collapse into the same value. Reject inputs exceeding safe limits with clear feedback while avoiding low caps that hinder long passphrases.

## 8. Password quality and blocking already-exposed passwords

Password hashing slows down guesses but does not stop an attacker from trying an already-known password. Services must reduce the chance users pick common passwords or passwords from known breaches.

### 8.1. Blocklists of common/exposed passwords

When creating or changing passwords:

- Check whether the password appears in lists of common, guessable, or breached passwords from approved sources.
- Compare in a privacy-preserving manner, such as k-anonymity mechanisms or contractually/architecturally vetted services.
- Never send plaintext passwords to analytics or unapproved external services.
- Prompt users to pick a different passphrase; do not leak internal lists or ways to bypass checks.

There is no need to force users to change passwords periodically without signs of compromise or specific policy requirements. Forced periodic rotation can drive predictable mutations and unsafe password storage habits.

### 8.2. Passphrases and password managers

Encourage long, unique passwords per service and password managers. Avoid overly rigid composition rules that induce predictable patterns. Allow pasting and autofill unless a specific security rationale prevents it; blocking password managers degrades password quality.

Reused passwords are a major risk: when another service suffers a breach, attackers can test those credentials on the target system. Strong hashing at the target system cannot stop a password already leaked from another source.

## 9. MFA, passkeys, and additional defense layers

Offline guessing may reveal a password to an attacker, yet it need not suffice to take over the account if the system requires an independent factor:

- **Passkey/WebAuthn:** public/private key authentication with RP/origin binding and strong phishing resistance.
- **Security key:** physical authenticator providing phishing-resistant proof.
- **MFA:** adds another factor; account for phishing, relay, fatigue, and recovery risks.
- **Risk-based authentication:** requires step-up when anomalous signals appear.
- **Session/token controls:** lifetime limits, rotation, sender constraints, and revocation upon compromise.

MFA does not replace password hashing. If attackers obtain password verifiers, they can still crack passwords and reuse them on other services where users reused passwords. If MFA fallback is weak or recovery is easily hijacked, password compromise can still lead to account takeover.

### 9.1. Do not let fallbacks negate passkey benefits

An account with a strong passkey that still permits weak email resets or password-only paths can be taken over via fallback. Threat-model all entry points into an account: login, new devices, adding authenticators, recovery, support overrides, and account linking.

### 9.2. Re-authentication for sensitive actions

Changing passwords, deleting passkeys, adding recovery methods, exporting data, or updating payment details may require re-authentication via an appropriate method. Never treat an old login session as sufficient proof for high-impact operations.

## 10. Migrating from legacy password hashes

A system may currently store raw MD5/SHA-1/SHA-256, low-cost bcrypt, or outdated PBKDF2/Argon2id parameters. Migration must reduce risk without forcing all users to reset simultaneously unless necessary.

### 10.1. Rehash on successful login

When a user logs in:

1. Read the verifier and inspect its format/algorithm/parameters.
2. Verify the submitted password against the legacy verifier in a compatible way.
3. If verification succeeds and the verifier is weak/outdated, generate a fresh salt and derive a new verifier using the current configuration.
4. Update the verifier within a controlled transaction; avoid overwriting a concurrent password change.
5. Preserve session/authentication flows per policy and record migration metadata containing no secrets.

An old hash cannot be converted directly into Argon2id equivalent to hashing the original password without knowing the plaintext. Wrapping an old hash inside a new KDF can serve as a bounded transitional measure requiring careful evaluation; the ultimate goal remains rehashing from user-supplied passwords or resets.

### 10.2. Risk-based migration

- Prioritize privileged accounts, weak verifiers, and accounts with signs of compromise.
- Rehash on login for active accounts.
- Require resets for overly weak verifiers or verifiers that cannot be safely verified past a deadline.
- Track remaining legacy algorithm counts and set retirement deadlines.
- Do not keep legacy verification branches indefinitely, as doing so preserves attack surface.

### 10.3. Avoiding race conditions

If a user changes their password concurrently with a login rehash, updates should use compare-and-swap on the verifier version or transactions. A rehash from an old password must never overwrite a newer verifier. If an account is disabled/revoked during login, do not issue a new session merely because the password KDF verified successfully.

## 11. Responding when password verifiers are exposed

When unauthorized access to a database or backup containing verifiers is discovered, treat it as a security incident even before evidence of cracked passwords appears.

### Response steps

1. **Containment:** isolate the leak source, revoke unauthorized access, and secure remaining copies.
2. **Scope:** identify affected databases/tables/backups/replicas, account counts, and verifier types.
3. **Secret assessment:** determine whether peppers/keys were exposed alongside verifiers; audit KMS/HSM/secret manager access.
4. **Risk triage:** prioritize privileged accounts, weak passwords, password reuse risk, and legacy algorithms/parameters.
5. **Credential protection:** mandate resets or step-up per scope/risk; revoke sessions/tokens if takeover signs exist.
6. **Monitoring:** heighten monitoring of logins, password resets, MFA changes, token refreshes, and credential stuffing.
7. **User communication:** notify via verified channels, advise setting unique passwords and checking other accounts if reused.
8. **Remediation:** upgrade KDF/parameters, rotate peppers if appropriate, purge unnecessary copies, and patch the leak's root cause.
9. **Evidence:** preserve minimal audit/forensic evidence without making extra copies of plaintext or secrets.
10. **Closure:** verify affected credentials/sessions have been addressed and downstream systems updated.

Do not assume every account must reset simultaneously if the incident impacts only a defined scope; nor delay protecting privileged accounts or credentials with evidence of compromise. Decisions must rely on scope, verifier type, pepper exposure, and legal requirements.

### 11.1. If only the verifier database was exposed

If the pepper was independently protected and shows no signs of exposure, the pepper layer can impede guess checking. However, attackers still hold salts/verifiers and can attempt guesses within the system's design if they acquire enough information. Assess compromise paths to the authentication service, memory dumps, backups, and secret manager; never assume a pepper is safe merely because it was absent from the database.

### 11.2. If the pepper was exposed

If the pepper was exposed, treat all verifiers depending on that pepper as elevated risk. Identify versions/account groups, rotate keys, and mandate password resets or rehash on login based on risk severity. New verifiers cannot be computed with a new pepper without plaintext passwords; design a realistic migration rather than merely swapping key configuration.

## 12. Connection to tokens, sessions, federation, and account recovery

Password verifiers are only one part of an identity system:

- **Session:** once an attacker guesses a password, they can create a session unless independent factors or policies block them. Upon compromise, revoke issued sessions.
- **Refresh token:** attackers holding sessions can maintain access after a password change if refresh tokens are not revoked per policy.
- **Federation:** an IdP password may protect many apps; IdP compromise has broad impact. RPs must validate issuer/subject and respond to IdP events.
- **Account linking:** never auto-link accounts merely on matching emails; require verified issuer/subject and proof of ownership.
- **Recovery:** never let reset flows be weaker than login; recovery codes, email, or support overrides require protection and auditing.
- **Credential cleanup:** after reset/compromise, revoke old verifiers, reset tokens, sessions, refresh tokens, and untrusted authenticators per scope.

## 13. Pseudocode: creating and verifying password verifiers

Conceptual example. In production, use a maintained password hashing library with parameter-encoded formats and constant-time verification.

~~~ts
async function createPasswordVerifier(password) {
  const salt = secureRandomBytes(16);
  const params = currentPasswordKdfPolicy();
  const pepper = await secretManager.getCurrentPepper(params.pepperVersion);

  const derived = await argon2id({
    password: encodePasswordAccordingToPolicy(password),
    salt,
    pepper,
    memoryCost: params.memoryCost,
    timeCost: params.timeCost,
    parallelism: params.parallelism,
    outputLength: params.outputLength
  });

  return encodeVerifier({
    algorithm: "argon2id",
    params,
    salt,
    derived
  });
}

async function verifyPassword(password, storedVerifier) {
  const parsed = parseAndValidateVerifier(storedVerifier, {
    allowedAlgorithms: configuredAlgorithms(),
    maximumMemoryCost: safeMaximumMemory(),
    maximumTimeCost: safeMaximumTime()
  });
  if (!parsed.valid) return { valid: false, needsReset: true };

  const pepper = await secretManager.getPepper(parsed.pepperVersion);
  const candidate = await deriveWithStoredParameters(password, parsed, pepper);
  const valid = constantTimeEqual(candidate, parsed.derived);

  return {
    valid,
    needsRehash: valid && needsUpgrade(parsed, currentPasswordKdfPolicy())
  };
}
~~~

This pseudocode does not define a specific Argon2 API. Ensure consistent encoding/normalization, cap parameters parsed from the database to prevent resource exhaustion, use constant-time comparison, and handle secret manager failures. Never log passwords, peppers, or derived verifiers. When `needsRehash` is true, update only after successful verification and ensure a concurrent password change is never overwritten.

## 14. Storage architecture and controls

~~~mermaid
flowchart TD
    A[Password input over TLS] --> B[Authentication service]
    B --> C[Input validation and rate control]
    C --> D[Password KDF]
    D --> E[(Verifier store: hash + salt + params)]
    B --> F[Secret manager / HSM: pepper]
    B --> G[Credential policy and MFA/passkey]
    G --> H[Session/token service]
    E -. database copy stolen .-> X[Attacker]
    X --> Y[Offline guessing]
    F -. separately protected .-> Z[Additional secret boundary]
~~~

### Controls at each layer

- **Client/transport:** TLS, never send passwords in URLs, never store in local storage or analytics.
- **Authentication service:** rate limits before/around the KDF, input validation, constant-time comparison, and error handling that does not leak account existence.
- **Verifier store:** least privilege, encryption at rest, backup access controls, auditing, and environment isolation.
- **Pepper store:** separated from database, KMS/HSM, access policies, rotation, and monitoring.
- **Session/token:** lifetime limits, refresh rotation, revocation on compromise, and authorization checks.
- **Operations:** patching, secret scanning, backup lifecycle, incident response, and periodic testing.

## 15. Acceptance criteria and testing

| Scenario | Expected outcome |
| --- | --- |
| Two accounts use the same password | Unique salts produce different verifiers |
| New password stored | Only KDF verifier saved; no plaintext or reversible encryption |
| Verifier uses raw SHA-256 | Flagged as legacy with a migration plan; disallowed for new accounts |
| Verifier has out-of-bounds parameters | Parser rejects safely without allocating unbounded resources |
| Pepper stored in same database as verifiers | Architecture check fails; pepper must be separated from verifier store |
| Pepper version unavailable | Does not silently omit pepper; routes to reset/recovery or incident flow per policy |
| Password verified against legacy verifier | Rehashed using current KDF and fresh salt if policy requires |
| Password changed concurrently with login rehash | Old rehash does not overwrite the new verifier |
| Verifier database exposed | Incident workflow determines scope, pepper exposure, priority accounts, and protective actions |
| Common/breached password submitted at registration | Blocklist/policy rejects and guides user to choose another password |
| User denies GPS or device signal missing | Does not fail password verification merely due to missing optional signals |
| MFA incomplete | Does not create a success session or report login success |
| Password reset after compromise | Old reset tokens invalidated; sessions/refresh tokens handled per policy |
| Refresh token reused after password reset | Detected and associated token family/sessions revoked per policy |
| KDF cost increased | Latency/memory benchmarked and login DoS tested before rollout |
| KDF service/pepper store transient failure | Does not fall back to weak hash or skip pepper |
| Long/Unicode password | Consistent encoding/normalization; no silent truncation |
| Audit/telemetry | Contains no raw passwords, OTPs, peppers, tokens, or secrets |
| Old backups contain verifiers | Backup access restricted; retention/purge enforced per policy |
| Account disabled during login | No new session issued once disabled status takes effect |

### Operational metrics

Track verifier algorithm and parameter distribution, rehash success rates, remaining legacy hash account counts, KDF latency/memory, login failures/rate limits, post-incident password resets, password blocklist hit rates, pepper service errors, and compromise response times. Never place full passwords or verifiers into metric labels/logs.

## 16. Self-check exercise

A service has 2 million accounts. The legacy system stores `SHA-256(password + salt)` with random salts; pepper is not yet deployed. A backup was accessed without authorization. The system supports password login and TOTP MFA; the engineering team wants to migrate to Argon2id and add passkeys.

Tasks:

1. Explain what an attacker can do with the backup verifiers without sending login requests.
2. Contrast the risks of direct SHA-256 against Argon2id/scrypt/bcrypt/PBKDF2.
3. Propose how to select memory/time/parallelism based on benchmarks and threat models.
4. Design salts, peppers, and pepper storage separated from the verifier database.
5. Plan rehash-on-login, resets for inactive accounts, and retiring SHA-256.
6. Determine when to revoke sessions/refresh tokens and when to require password resets.
7. Explain which risks MFA/passkeys mitigate and how fallbacks must still be protected.
8. Write test cases for pepper outage, concurrent password change, verifier tampering, database-only compromise, and backup retention.

**Assessment guide:** a strong answer must recognize that offline guessing is not governed by login-endpoint rate limits; use a password KDF with unique salts and appropriate parameters; keep peppers separated; maintain migration and incident response plans; and address sessions/tokens/recovery. Never claim hashing makes passwords unguessable.

---

**Takeaway:** offline guessing occurs when attackers hold password verifiers and test guesses outside the service. Use a dedicated password KDF such as **Argon2id** (or a suitable requirement-matched option), a unique random salt per verifier, benchmarked parameters, and a separately protected pepper if applicable. Combine breached-password blocklists, MFA/passkeys, session/token revocation, and versioned migration. Hashing raises the cost per guess; it cannot rescue weak passwords or passwords already leaked on other services.
