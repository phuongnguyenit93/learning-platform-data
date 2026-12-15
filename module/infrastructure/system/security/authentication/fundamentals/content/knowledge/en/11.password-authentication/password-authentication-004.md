# Password verification: storing and verifying passwords securely

> **Chapter:** Password authentication  
> **Scope:** The **SECURITY_AUTHENTICATION_FUNDAMENTALS** module covers identity authentication from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. This lesson focuses on how systems store password proof, verify login attempts, defend against password guessing, and safely manage the credential lifecycle.

## 1. Learning objectives

After this lesson, learners can:

1. Explain why servers must not store plaintext passwords and distinguish password hashing from reversible encryption.
2. Describe the process of generating a password hash with a unique salt, dedicated algorithm, and cost parameters.
3. Compare Argon2id, scrypt, bcrypt, and PBKDF2 in the context of password storage.
4. Design password verification with consistent error messages, safe comparison, and login abuse controls.
5. Handle pepper, hash upgrades, password changes, account recovery, and leaked data.
6. Use appropriate Java/Spring libraries instead of designing custom password algorithms.
7. Test scenarios involving wrong passwords, nonexistent accounts, legacy hashes, compromised credentials, and concurrent logins.

## 2. What is password verification?

**Password verification** is the process of checking whether the password a user just supplied matches the registered password. The system does not need to recover the original password; it only needs to verify the input with a computation matching the stored hash.

When creating an account or changing a password:

1. Receive the password over a protected channel, typically HTTPS/TLS.
2. Check length policies, common/breached password lists, and related rules.
3. Generate a unique random salt for the credential.
4. Use a dedicated password hashing algorithm with chosen cost parameters to produce the hash.
5. Store the formatted encoded hash string along with the algorithm, salt, and required parameters.

When logging in:

1. Receive the username and password.
2. Locate the account's credential record using the normalized identifier.
3. Use the algorithm and parameters recorded in the stored hash to compute and compare the entered password.
4. If matched, proceed to account status checks, MFA/risk evaluation, and session establishment.
5. If the hash uses outdated parameters, upgrade it after successful verification.

Model:

~~~text
Registration / password change:
password + unique random salt + password-hash parameters
                   |
                   v
             Password KDF
                   |
                   v
       encoded password hash -> database

Login:
submitted password + stored encoded hash
                   |
                   v
     verify using stored algorithm/parameters
                   |
             match / no match
~~~

**Password hashing is not password encryption.** Encryption can normally be decrypted with a key; password hashing is designed for verification without recovering the original password. If the database is stolen, attackers can still attempt offline guessing, so the algorithm must make each attempt sufficiently expensive.

## 3. Why not store plaintext passwords?

If a database stores passwords directly, a single breach immediately exposes every user's login credentials. Users may also reuse passwords across multiple services, spreading the risk to other systems.

| Storage approach | If database is leaked | Assessment |
|---|---|---|
| Plaintext | Attacker reads passwords immediately | Unacceptable |
| Symmetric encryption with a shared key | Attacker can decrypt if the key is obtained; key may be leaked with the system | Not a default password verifier storage approach |
| Plain fast hashes like MD5, SHA-1, SHA-256 | Attacker tests huge numbers of guesses per second, especially for weak passwords | Unsuitable for storing passwords |
| Dedicated hash, unique salt, appropriate cost parameters | Each guess costs more resources; salt blocks shared lookup tables | Appropriate storage approach |

TLS protects passwords in transit over the network; password hashing protects verifiers at rest. The two layers address different risks. Strong hashing does not protect users from phishing pages, keyloggers, or malware reading the password before submission.

## 4. Salt: every password needs its own random value

**Salt** is a random value generated per password hash and stored alongside the encoded hash. Salt is not a secret. Its goal is to ensure the same password does not produce the same hash across different accounts and to render precomputed rainbow tables/hash sets ineffective.

Example:

~~~text
An:
  password = "correct horse ..."
  salt     = random-A
  hash     = KDF(password, random-A, parameters)

Binh:
  password = "correct horse ..."
  salt     = random-B
  hash     = KDF(password, random-B, parameters)

random-A != random-B
=> stored hashes differ
~~~

Rules:

- Generate salts using the platform's cryptographic random number generator (CSPRNG); never use timestamps, user IDs, or fixed strings.
- Every new credential/hash creation must have its own salt.
- Store the salt with the hash so the server can verify it later.
- Salt length and encoding must follow the library/standard in use; modern practice typically uses at least 16 random bytes.
- Never reuse a single system-wide salt for all users.

**Salt is not pepper.** Salt is public and per-hash; pepper is an additional secret managed by the system separately from the database. Do not use salt in place of pepper or vice versa.

## 5. Choosing a password hashing algorithm

A password storage algorithm must make every guessing attempt expensive in terms of memory and/or CPU. Do not use a fast general-purpose hash like single-pass SHA-256 to store passwords.

| Algorithm | Properties | When to consider |
|---|---|---|
| **Argon2id** | Memory-hard password hashing; combines resistance to memory-based attacks and Argon2 properties | Widely preferred choice for new systems when supported by libraries and environments |
| **scrypt** | Memory-hard KDF designed to raise specialized hardware cost | Suitable when a vetted implementation and calibrated parameters are available |
| **bcrypt** | Long-standing password hashing algorithm with tunable CPU cost; has input length limits to note | Common in legacy systems; manage byte limits and upgrade plans |
| **PBKDF2** | Iterated key derivation function based on a PRF, typically HMAC; broadly implemented with standardized profiles | Suitable where FIPS compliance or corresponding standard support is required; must choose a sufficiently strong iteration count |
| **Plain MD5/SHA-1/SHA-256** | Very fast general-purpose hash functions | Never use directly for storing passwords |

### 5.1. Why are Argon2id and scrypt useful?

Attackers can steal a copy of the database and guess passwords offline. A memory-hard KDF forces each guess to consume a defined amount of memory and time. This reduces the advantage of GPUs/ASICs trying billions of guesses, though it cannot turn a weak password into an unbreakable secret.

Argon2 has multiple variants. **Argon2id** is commonly preferred for password storage because it combines protections against memory-based and side-channel attacks by design. Use a maintained library, recommended profiles, and an encoded hash format that records parameters.

### 5.2. Cost must be calibrated

No single configuration fits every server. Parameters must balance:

- **Memory cost:** memory required per concurrent verification.
- **Time cost / iterations:** number of passes or work factor.
- **Parallelism:** degree of parallelism used by the algorithm.
- **Throughput:** number of legitimate logins the system must serve.
- **Abuse resistance:** resilience against offline guessing without letting online logins exhaust CPU/RAM.

Calibrate on production-like hardware, measure p95/p99 latency, and test concurrent load. Setting cost too low makes hashes easy to guess; setting cost too high allows abuse via login floods that exhaust resources. Combine a sufficiently strong KDF with rate limiting and load control.

### 5.3. Store a self-describing format

The encoded hash should carry the algorithm, version, salt, and parameters so the system verifies accurately and upgrades when needed. Illustrative Argon2id format:

~~~text
$argon2id$v=19$m=<memory>,t=<time>,p=<parallelism>$<salt>$<hash>
~~~

This is a format diagram; bracketed values are placeholders. Do not manually slice hash strings to infer parameters with ad-hoc logic; use the corresponding parser/library.

## 6. Pepper: an extra secret outside the database

**Pepper** is an additional secret that a system can combine with the password before or after the KDF under a supported design, stored **separately from the password database** — such as in a suitable secret manager or HSM.

| Characteristic | Salt | Pepper |
|---|---|---|
| Is it secret? | No | Yes |
| Scope | Unique per hash | Usually shared per version/system group |
| Where stored? | Alongside encoded hash | Secret manager/HSM, separate from database |
| Purpose | Prevents identical hashes, defeats shared lookup tables | Adds a defense layer if only the database is stolen |
| When changed | Every new hash gets a new salt | Needs versioning and a plan for rotation/loss |

Pepper does not replace salt, a KDF, or database protection. If both the application and secret manager are compromised, this defense layer may be lost. If the pepper is lost, the system may be unable to verify hashes that depend on it; therefore, backup/rotation plans and migration procedures are essential.

Never hardcode pepper in source code, container images, repositories, or public configuration variables. Read access to the secret must follow least privilege and be audited.

## 7. Secure password verification workflow

When a user submits a login form, the server should execute steps in a deliberate order:

1. Receive username/password over HTTPS and validate input sizes to avoid abnormal payloads.
2. Normalize the account identifier consistently (e.g., case-insensitive email if policy specifies); do not arbitrarily alter the submitted password.
3. Look up the credential record; if the account does not exist, still handle it in a way that avoids disclosing account existence.
4. Verify the password against the encoded hash via the KDF library.
5. Enforce account status: disabled, locked per policy, pending recovery, or password change required if credentials were revoked.
6. Check MFA/risk/step-up if required by policy.
7. If valid, rotate the session ID or create a new session; record a security event without passwords or tokens.
8. If the hash is outdated or uses a weak profile, upgrade it after successful verification by generating a new salt and new hash.

~~~mermaid
flowchart TD
    A["Receive username + password over TLS"] --> B["Validate size and format"]
    B --> C["Look up credential record"]
    C --> D["Verify with KDF and stored parameters"]
    D --> E{"Password matches?"}
    E -->|"No"| F["Record failure, apply rate limit"]
    F --> G["Return generic error"]
    E -->|"Yes"| H["Check account status"]
    H --> I{"Account active?"}
    I -->|"No"| G
    I -->|"Yes"| J["MFA / risk / step-up per policy"]
    J --> K{"Requirements met?"}
    K -->|"No"| G
    K -->|"Yes"| L["Upgrade hash if needed"]
    L --> M["Rotate session / create new session"]
    M --> N["Login succeeded"]
~~~

This diagram is simplified; actual implementations may check rate limits before running the KDF, handle nonexistent accounts with a dummy hash, and enforce policy-based lockouts. The objective is to avoid creating exploitable differences among nonexistent accounts, wrong passwords, and locked accounts.

## 8. Safe password comparison and timing

Never write custom hash comparison code using a loop that exits at the first differing character. Execution time can leak partial information about the comparison outcome.

Use a password encoder/KDF library with a dedicated verify function. This function must handle comparison safely as designed by the library. Do not implement Argon2, bcrypt, or hash comparisons yourself.

Beyond comparison timing, the entire login flow can leak information through:

- Different error messages for "no such account" vs. "wrong password."
- Different HTTP status codes, redirects, response sizes, or response payloads.
- Noticeable processing time differences between existing and nonexistent accounts.
- Rate limits applied to only one branch, enabling username probing.

### Preventing account enumeration

Public responses should be consistent, such as: **"Invalid username or password."** Do not confirm whether an email is registered or whether an account is locked on the normal login screen. Authenticated recovery or support channels can provide more tailored guidance.

To narrow timing differences, some systems use a valid dummy password hash when an account is not found and still run one verification of comparable cost. This mitigates the signal rather than guaranteeing strictly identical timing; real measurements are required and the endpoint must still be protected against DoS.

## 9. Rate limiting and login abuse prevention

Password hashing makes each attempt resource-intensive. Online login also requires limiting attempts to block brute force, password spraying, and credential stuffing.

| Abuse pattern | Indicators | Controls |
|---|---|---|
| Single-account brute force | Many different passwords against one account | Per-account limits, progressive delays, anomaly detection |
| Password spraying | A few common passwords tried across many accounts | Monitor by IP/ASN, account cohort, device, and time window |
| Credential stuffing | Trying username/password pairs leaked from other services | Multi-dimensional rate limits, automation detection, breached-password blocklists, MFA/passkeys |
| Distributed guessing | Many IPs or proxies targeting one account | Signals by account, device, network, and behavior; do not limit solely by IP |
| Enumeration | Probing account existence via responses | Generic messages, uniform responses/timing, rate limits |
| Login DoS | Intentionally triggering lockouts or expensive KDF work | Progressive controls, avoid easily abused hard lockouts, bound concurrency and load |

Rate limits should combine multiple dimensions: account identifier, IP/ASN, device/session, request source, and behavior. Limiting solely by IP causes problems with NAT/shared networks; hard-locking an account after a few failures lets attackers lock out victims.

CAPTCHA can serve as an additional signal when automation risk is elevated, but it does not replace rate limiting, credential protection, MFA, or monitoring.

## 10. Password input: length, Unicode, and blocklists

Password verification is only secure when input ingestion does not silently alter or truncate values.

- Allow long passwords and support passphrases; maximum limits must be large enough to prevent DoS without silently truncating user input.
- Do not impose rigid mechanical composition rules like requiring an uppercase letter, digit, and special character without a valid requirement; focus on length, common/breached passwords, and MFA.
- Allow password managers, pasting, and autofill; these help users generate and use unique passwords.
- Do not force periodic password changes without signs of compromise or specific policy reasons.
- Use lists of common, breached, or easily guessed passwords to block them during creation/change; messages should help users pick another password without exposing sensitive data.
- If supporting Unicode, define a normalization rule (such as NFC) and apply it consistently at both creation and verification. Do not arbitrarily trim spaces, change casing, or normalize differently between the two flows.
- Check length limits in the bytes/encoding the library actually uses; pay particular attention to bcrypt's input limit and never allow two distinct passwords to be truncated into the same string.

NIST and modern guidance emphasize sufficiently long passwords, blocklist checking, and password manager support; exact rules should be checked against the edition of standards/policies applicable at implementation time.

## 11. Java/Spring: use PasswordEncoder instead of writing a custom KDF

Spring Security provides the `PasswordEncoder` interface to encode and verify encoded passwords. The following example selects an Argon2id profile provided by the library; appropriate dependencies/providers are required and the profile must be tuned to real load.

~~~java
@Configuration
class PasswordConfiguration {

    @Bean
    PasswordEncoder passwordEncoder() {
        // Use the Argon2id profile provided by the library.
        // Verify dependencies/providers and calibrate cost for the environment.
        return Argon2PasswordEncoder.defaultsForSpringSecurity_v5_8();
    }
}
~~~

Registration and login:

~~~java
@Service
class PasswordService {
    private final PasswordEncoder encoder;
    private final UserRepository users;

    PasswordService(PasswordEncoder encoder, UserRepository users) {
        this.encoder = encoder;
        this.users = users;
    }

    void setInitialPassword(UUID userId, String rawPassword) {
        validatePasswordPolicy(rawPassword);
        String encoded = encoder.encode(rawPassword);
        users.updatePasswordHash(userId, encoded);
    }

    boolean verify(UUID userId, String rawPassword) {
        User user = users.findById(userId)
            .orElseThrow(InvalidCredentialsException::new);

        boolean matches = encoder.matches(
            rawPassword, user.passwordHash()
        );
        if (!matches) {
            return false;
        }

        if (encoder.upgradeEncoding(user.passwordHash())) {
            String upgraded = encoder.encode(rawPassword);
            users.replacePasswordHashIfUnchanged(
                userId, user.passwordHash(), upgraded
            );
        }
        return true;
    }

    private void validatePasswordPolicy(String password) {
        if (password == null || password.isEmpty()) {
            throw new InvalidPasswordException();
        }
        // Add checks for length, blocklist, and Unicode policy.
        // Never log the password or include raw passwords in exceptions.
    }
}
~~~

This is a skeleton example; repositories, exceptions, validation, and DB transactions are defined by the application. `upgradeEncoding` checks whether the current hash needs an upgrade. `replacePasswordHashIfUnchanged` represents a conditional update to prevent overwriting a password just changed by another request. This `verify` snippet assumes `userId` was already resolved in an earlier layer; do not expose this distinct `orElseThrow` branch directly as a public login endpoint response. Real login flows must handle nonexistent accounts with generic responses and may use a dummy hash to narrow timing differences while applying rate limits before/alongside KDF computation.

**Never keep `rawPassword` after verification**, never return password hashes to clients, and never write passwords/tokens to logs. If using `DelegatingPasswordEncoder`, preserve the algorithm prefix so the system picks the right encoder during verification and plan to retire old profiles.

## 12. Hash upgrades and data migration

Algorithms and parameters can weaken over time or no longer suit current hardware. Encoded hashes must therefore indicate which profile produced them.

Common upgrade flow:

1. When the user logs in, verify using the exact algorithm/parameters recorded in the old hash.
2. If successful and current policy requires higher cost or a newer algorithm, generate a new salt and rehash from the newly supplied password.
3. Update the record safely so it does not overwrite a password changed concurrently in another request.
4. If a user has not logged in for a long time, require a password change or recovery per policy instead of trying to recover the original password.

You cannot upgrade an old hash to a new hash from the old hash alone because password hashing is irreversible. Computing a new hash requires the original password provided by the user at login or after a reset.

### Switching algorithms with legacy hashes

| Stored hash | Action |
|---|---|
| Argon2id with current profile | Verify and keep as-is if still compliant with policy |
| Argon2id/scrypt with old parameters | Verify, then rehash on successful login |
| bcrypt with low cost | Verify, then rehash with the new profile on success |
| PBKDF2 with old parameters | Verify with old settings, then upgrade per policy |
| Plain MD5/SHA-1/SHA-256 or legacy plaintext | Plan controlled migration; consider forcing resets rather than treating legacy hashes as strong protection |

When handling legacy data, never overwrite a hash automatically if verification fails. Record algorithm versions, track the share of unmigrated accounts, and set an end-of-support deadline for weak profiles.

## 13. Password change and account recovery

**Changing a password while logged in** and **recovering access when locked out** are two distinct flows.

### Password change

- Require recent reauthentication close to the operation, especially for long-lived sessions or high-risk accounts.
- Check the new password against blocklists and policy.
- Compute a new hash with a new salt and the current profile.
- Revoke or re-evaluate other sessions/refresh tokens per policy; send a change notification via a verified contact channel.
- Never transmit old/new passwords in logs, emails, or notifications.

### Password recovery

- Use a random, unpredictable, short-lived, single-use recovery token; store only a verifier/hash of the token when design permits.
- Bind the token to the specific account and recovery purpose; never use a regular access token as a reset token.
- Return a generic message to avoid enumeration; send instructions via a verified channel.
- After setting the new password, invalidate the recovery token and consider revoking old sessions, notifying on the event, and requiring MFA.
- Never use security questions with answers easily found online as the sole recovery proof.

If an attacker can compromise the recovery email or phone number, the reset flow can defeat every password protection. Recovery must therefore have assurance commensurate with the account, full auditing, and support paths when a user loses an authenticator.

## 14. When password hashing is not enough

Password hashing primarily reduces the impact of a **stolen verifier database**. It does not prevent:

- Phishing that tricks users into entering passwords on fake pages.
- Malware/keyloggers reading passwords before submission.
- Credential stuffing using passwords leaked at other services.
- Session cookies/access tokens stolen after login.
- Attackers exploiting flawed reset or account-linking logic to take over accounts.
- Users choosing weak passwords or reusing them across sites.

Additional layers:

| Risk | Control layer |
|---|---|
| Password phishing | Phishing-resistant passkeys/WebAuthn, domain checks, appropriate MFA |
| Credential stuffing | Blocklists, rate limits, automation detection, MFA/passkeys |
| Database leak | Appropriate Argon2id/scrypt/PBKDF2 profiles, unique salts, optional pepper per threat model |
| Session hijacking | Secure cookies, TLS, session rotation, timeouts, revocation, and device protection |
| Reset takeover | Single-use recovery tokens, verified channels, and strong recovery policies |
| Login endpoint abuse | Rate limiting, KDF concurrency caps, monitoring, and uniform responses |

Passwords can still serve as a credential in an MFA system, but for sensitive operations, consider step-up authentication or passkeys rather than merely increasing hash iteration counts.

## 15. Logging, monitoring, and data protection

Login logs must suffice for investigations without becoming a second secret store.

Log:

- Protected or internal account identifiers as appropriate.
- Server timestamp, success/failure outcome, and internal categorized reason codes.
- Client/application, request correlation ID, and necessary risk signals.
- Hash upgrade, password change, recovery, and session revocation events.
- Minimal IP/device metadata needed for purpose, privacy, and retention policies.

Do not log:

- Raw passwords, password confirmations, reset tokens, or OTPs.
- Access/refresh tokens, session cookies, client secrets, or pepper.
- Full password hashes unless operationally necessary; hashes are sensitive data and do not belong in general logs.

Restrict read access to credential tables; use disk/database encryption, secure backups, access auditing, and an incident response procedure if a data copy is stolen.

## 16. Password verification test matrix

| Test | Expected outcome |
|---|---|
| Login with correct password | Verification succeeds; account status/MFA/policy still checked afterward |
| Password off by one character | Rejected with generic message |
| Nonexistent username | Does not disclose account; appropriate timing/rate limiting applied |
| Two accounts using the same password | Different hashes due to unique random salts |
| Hash using legacy algorithm/parameters | Verified per old metadata; rehashed after success if policy requires |
| Altered/truncated/malformed hash | Safely rejected, internal error logged without leaking data |
| Leaked database dump | No plaintext; slow/memory-hard hashes and unique salts |
| Pepper inaccessible | Verification is not bypassed; secret incident and recovery handled per plan |
| Many guesses on one account | Rate limits/progressive controls engage |
| Many accounts probed from many IPs | Password spraying/distributed guessing detected |
| Lockout abused to lock out victims | Policy avoids trivial DoS; recovery mechanism exists |
| Long or Unicode passwords | Not silently truncated/transformed; creation and verification are consistent |
| Password change concurrent with another login | Newer hash is not overwritten by an older hash upgrade |
| Reused or expired reset token | Rejected; used tokens are invalidated |
| Successful verification against legacy hash | Session created safely; hash conditionally upgraded |

When testing timing and enumeration, measure across many runs in a production-equivalent environment and evaluate timing/response distributions. Do not conclude safety from a single measurement or status code.

## 17. Analysis scenarios

### Scenario A: identical hash for two people

A legacy system stores `SHA-256(password)` without a salt. Two users pick the same password and end up with identical hashes. Attackers steal the database and use precomputed hash tables to crack common passwords.

**Analysis:** Fast hashing and missing salts make offline attacks effective. Migrate to a dedicated password KDF with unique random salts, manage profiles, and upgrade upon successful verification or force resets for high-risk cohorts.

### Scenario B: nonexistent accounts respond faster

The login endpoint returns immediately when a username is not found, yet runs Argon2id when the username exists and the password is wrong. Attackers measure response times to build an account list.

**Analysis:** Timing differences can assist enumeration. Use generic responses and consider a dummy hash for the nonexistent-account branch; measure timing, rate-limit, and protect KDF load.

### Scenario C: legacy hash never gets upgraded

An account has a low-cost bcrypt hash. The user logs in successfully, yet the application never checks `upgradeEncoding`.

**Analysis:** The system misses its migration opportunity. After successful verification, compute a new hash with the current profile and conditionally update it; rehashing is impossible without the original password.

### Scenario D: pepper is lost

Operations rotates secrets but deletes the old pepper before all credentials are migrated. A subset of users can no longer log in.

**Analysis:** Pepper has a lifecycle and availability requirements. Implement versioning, a dual-read/rehash or recovery plan, policy-compliant secret backups, and rotation drills before deleting older versions.

## 18. Design and operations checklist

Before releasing password authentication, answer:

1. Which algorithm/password encoder is used and why is it appropriate?
2. Are salts generated with a CSPRNG and unique per hash?
3. How are KDF parameters calibrated against hardware, concurrent load, and offline guessing resistance?
4. Does the encoded hash store the algorithm/version/parameters needed for verification and upgrades?
5. Is pepper needed; how is the secret stored, rotated, backed up, and revoked?
6. Can error messages and timing leak account existence?
7. Does rate limiting cover brute force, spraying, stuffing, and distributed IPs?
8. Are long passwords, password managers, pasting, and Unicode handled consistently?
9. Are password changes, recovery, logout, and session revocation secure?
10. Do logs capture enough for investigation without storing raw passwords, hashes, or tokens unnecessarily?
11. When algorithms/parameters change, does the system have an upgrade and legacy hash retirement plan?
12. Is MFA/passkey enforced for operations requiring higher assurance?

## 19. Key takeaways

- **Never store plaintext or plain fast hashes.** Use dedicated password hashing with unique random salts and appropriate cost parameters.
- **Argon2id is often the preferred choice for new systems** when libraries are maintained and environments support it; scrypt, bcrypt, and PBKDF2 have their places under specific profiles and constraints.
- **Salts are public; pepper is secret.** Salts live alongside the hash; pepper must be managed separately from the database with a rotation/recovery plan.
- **Verify with a dedicated library**, uniform responses, timing/enumeration defenses, and multi-dimensional rate limiting.
- **Upgrade hashes after successful verification** using the password just supplied by the user; an old hash cannot be converted to a new hash from the old hash alone.
- **Protect the credential lifecycle:** password changes, recovery, sessions, logs, secrets, and revocation must be designed together.
- **Password hashing does not prevent phishing or session theft.** Combine with MFA/passkeys, session management, and abuse detection to protect the entire authentication flow.

Secure password verification is more than picking a hash function. It is an operable, upgradable process: storing offline-resistant verifiers, verifying without leaking information, controlling online logins, and managing credentials across the full account lifecycle.
