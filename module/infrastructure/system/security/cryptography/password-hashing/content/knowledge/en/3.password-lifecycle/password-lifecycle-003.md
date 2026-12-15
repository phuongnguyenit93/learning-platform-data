# Login Verification: Checking Passwords Securely

## 1. Role in the password lifecycle

When a user logs in, the system must determine that the supplied password **matches the stored verification data**, while protecting the endpoint from password guessing, account enumeration, and session hijacking. This is the **login verification** stage of the password lifecycle, directly linked to hash creation during registration/password change and hash upgrading when algorithms or parameters become outdated.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the goal is to store and verify passwords safely against offline guessing, distinguish password hashing from general encryption, understand Argon2id, bcrypt, scrypt, and PBKDF2, use salts, tune costs, and harden login flows. This lesson focuses on **how to verify a login request accurately and securely** in a real-world application environment.

After this lesson, you will be able to:

- Describe the sequence of account lookup, password hash verification, account-state checks, MFA, and session creation.
- Use a password hashing library's `verify` API instead of manual hashing or unsafe string comparisons.
- Handle non-existent accounts, wrong passwords, and malformed hashes without leaking sensitive info via messages or response timing.
- Integrate rate limiting, security logging, session protection, and hash upgrades upon successful verification.

## 2. Distinguishing password verification from password decryption

Upon registration or password reset, the application receives the user-chosen password, runs a password key derivation function (*password KDF*) with a random salt and cost parameters, and stores a **formatted encoded hash**. The system neither needs nor should store the original password, nor hold a key to "decrypt" passwords.

Example user record:

```text
user_id:             42
login_identifier:    user@example.org
password_hash:       $argon2id$v=19$m=65536,t=3,p=1$...$...
password_changed_at: 2026-01-15T10:00:00Z
account_state:       active
```

An Argon2id PHC-formatted hash string normally embeds version, parameters, salt, and derived output. The `...` segments are placeholders only, not valid hash data. The salt **does not need to be secret**, though it must be sufficiently random and unique per hash creation. Reputable password hashing libraries generate the salt and manage this format on the application's behalf.

During verification, call `verify(stored_hash, submitted_password)`. The library reads the algorithm and parameters from `stored_hash`, recomputes the derived value from the submitted password with the stored salt, and checks the result. Do not:

- Store plaintext or decryptable encrypted passwords just for login.
- Compare `SHA256(password)` against a fast SHA-256 value used as a password hash.
- Manually concatenate salts, extract hashes and compare with ordinary string operations, or implement Argon2id/bcrypt from scratch.
- Hash the password again with a **new salt** and compare the two hash strings; different salts produce different outputs even for the same password.

**Password hashing slows down offline guessing if the database is breached.** It does not replace online controls: attackers can still send many login requests, reuse leaked passwords, or target account recovery.

## 3. End-to-end login verification flow

Typical flow of a service with passwords and MFA:

```mermaid
flowchart TD
    A["Receive identifier and password over TLS"] --> B["Validate format, input limits, and rate limits"]
    B --> C["Look up account by normalized identifier"]
    C --> D{"Account exists?"}
    D -- "No" --> E["Perform dummy verify with a fixed hash"]
    E --> F["Record failure and return generic login error"]
    D -- "Yes" --> G["verify password against stored hash"]
    G --> H{"Password valid?"}
    H -- "No or invalid hash" --> F
    H -- "Yes" --> I["Check account policy and status"]
    I --> J{"Allowed to proceed?"}
    J -- "No" --> F
    J -- "Yes" --> K["If needed, rehash and conditionally update"]
    K --> L{"MFA / risk check required?"}
    L -- "Yes" --> M["Verify additional factor"]
    M --> N{"Passed?"}
    N -- "No" --> F
    N -- "Yes" --> O["Create authenticated session and log event"]
    L -- "No" --> O
```

This is a general model; a service may include intermediate states such as MFA challenges, login approvals, or forced password change steps. What remains invariant is that **a correct password is not sufficient to issue a session if policy requires additional authentication factors**. Refreshing the hash can occur right after the password is verified and before MFA completes, because the application still holds the submitted password within the request scope; never treat a successful rehash as a completed login.

### 3.1. Receiving input

Accept credentials only over TLS; never place passwords in query strings, URLs, access logs, analytics events, or error messages. Bound request size and enforce a **generous password input length cap** to prevent resource abuse without arbitrarily truncating user passwords. In particular, applying `trim`, lowercasing, or Unicode normalization to **passwords** only at login can cause valid passwords to fail or treat two different strings as identical. Choose and maintain a consistent password-handling policy starting from hash creation.

Login identifiers (such as email) may have their own stable normalization rules applied identically at registration and lookup. Identifier normalization **must not be blindly applied to passwords**.

### 3.2. Account lookup

The application looks up the record holding the hash by identifier. Avoid returning `404 - account does not exist` while returning `401 - wrong password`, as that behavior enables *user enumeration* (harvesting valid account lists). Use a generic message such as **"Invalid login credentials"** for both cases; do not leak details via public error codes, response headers, or secondary APIs.

If an account does not exist, skipping the KDF altogether tends to respond faster than handling a wrong password for a real account. One mitigation to reduce timing differences is calling `verify` against a **valid pre-generated dummy hash** of the same current cost class, then always returning failure. This measure only reduces timing signals and **does not guarantee identical timing** under all conditions. Rate limits are mandatory so attackers cannot turn dummy KDF execution into a CPU/RAM exhaustion vector.

### 3.3. Hash verification

Pass the intact stored hash string and the newly submitted password to the library's verification API. The API executes the KDF with the right parameters and performs the corresponding check. A standalone constant-time comparison function is only needed if you must handle low-level binary authentication values directly; with Argon2id, bcrypt, scrypt, or PBKDF2, use the **dedicated verify API** and safe comparisons provided by the library.

Failure paths must distinguish internally among: password mismatch, invalid stored hash, and library or resource errors. All of them **fail closed** (grant no access), yet internal observability must distinguish data/infrastructure incidents from wrong passwords for proper remediation. Never log passwords or full hashes.

### 3.4. Account state, MFA, and session issuance

Even after a password matches, check account state (disabled, non-compliant with policy, suspected compromise, etc.), authentication attempt limits, and MFA requirements. If TOTP, WebAuthn, or a second factor must be verified, create only a **temporary, time-bounded authentication transaction with restricted scope**, not a full login session.

Once all conditions are satisfied, generate an unpredictable session identifier using a cryptographic random source, set appropriate `Secure`, `HttpOnly`, and `SameSite` cookie attributes and reasonable session lifetimes, and rotate the session identifier upon authentication to mitigate *session fixation*. Depending on architecture, add CSRF defenses, session revocation, and reauthentication for sensitive actions like changing passwords or modifying MFA devices.

## 4. Python example: Argon2id verification and hash upgrade

The following example uses `argon2-cffi`, focusing on the **verification function for an existing record**. Cost settings are illustrative only and must be benchmarked against real infrastructure and login traffic before deployment. Account lookup, rate limiting, MFA, and session management are handled by the calling application layer.

```python
from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

password_hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=64 * 1024,  # 64 MiB (in KiB)
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def verify_existing_hash(
    submitted_password: str,
    stored_hash: str,
) -> tuple[bool, str | None]:
    """Return (password_ok, upgraded_hash_or_none)."""
    try:
        password_hasher.verify(stored_hash, submitted_password)
    except exceptions.VerifyMismatchError:
        return False, None
    except (exceptions.InvalidHashError, exceptions.VerificationError):
        # Production systems should record internal metrics/errors without secrets.
        # Do not expose detailed causes in the login response.
        return False, None

    if password_hasher.check_needs_rehash(stored_hash):
        return True, password_hasher.hash(submitted_password)

    return True, None
```

The `verify` function checks the stored hash string directly: there is no need to extract the salt and re-hash manually. `check_needs_rehash` compares the old algorithm/parameters against the current configuration. Because the new hash uses a fresh salt, the resulting hash string will differ even though the password has not changed; that is expected.

At the application layer, the usage flow can be expressed in pseudocode:

```text
handle_login(identifier, password):
    apply_rate_limit_and_resource_caps(identifier, request_source)
    user = find_account(identifier)

    if user does_not_exist:
        run_verify_with_precomputed_dummy_hash(password)
        record_failure_without_secrets()
        return generic_login_error()

    password_ok, upgraded_hash = verify_existing_hash(
        password, user.password_hash
    )
    if not password_ok:
        record_failure_without_secrets()
        return generic_login_error()

    if not allowed_to_proceed(user):
        return policy_compliant_non_leaking_error()

    if upgraded_hash is not None:
        conditionally_update_hash(user.id, user.password_hash, upgraded_hash)

    if requires_mfa(user):
        start_time_bounded_second_factor_challenge()
        # Do not create a full login session yet.
    else:
        create_new_login_session()
```

In production deployments, `dummy_hash` is a valid hash **generated once outside the request path**—for example, the hash of a random string not used as an account password—and loaded from configuration. Do not call `password_hasher.hash(...)` to generate a new dummy hash on **every** failed login; doing so increases server cost without improving security. If hashes span multiple generations with varying costs, timing-equalization strategies should be evaluated against your real environment.

### Updating safely on rehash

When a user logs in successfully with the right password but an outdated hash, you can generate a new hash under the current config without asking them to re-enter their password. Avoid blind updates because the user may have concurrently changed their password on another device:

```sql
UPDATE user_accounts
SET password_hash = :new_hash
WHERE user_id = :user_id
  AND password_hash = :old_hash;
```

This is a conditional update (*compare-and-swap*): if the hash already changed, the query updates 0 rows and the application must not overwrite the new password. Depending on policy, the system may also use a record version column. Rehashing should not become the sole blocker to granting access if an update fails merely due to a concurrency conflict; clearly define infrastructure error handling, transaction control, and fail-closed rules.

The example above supports Argon2 hashes in formats recognized by `argon2-cffi`. When migrating from bcrypt, scrypt, or PBKDF2, the application must select **the verifier matching the legacy hash format**, verify successfully, and only then compute the new Argon2id hash. An old hash cannot be directly converted into a new password hash without the original password. If a legacy record cannot be verified safely, use a password reset flow.

## 5. Attacks to defend against directly on the login path

| Threat | Manifestation | Mitigation in the verification flow |
| --- | --- | --- |
| **Online guessing** | Trying many passwords sequentially against one account. | Rate limits by account and auxiliary signals, risk-based step-up controls, MFA, alerts. |
| **Credential stuffing** | Trying email–password pairs leaked from other services. | Anomaly detection, MFA, breached-password detection; do not rely solely on IP rate limits. |
| **User enumeration** | Probing whether accounts exist via messages or response timing. | Generic auth errors, equivalent path for non-existent accounts, check recovery APIs too. |
| **Offline guessing** | DB containing hashes is stolen and adversaries test candidates locally. | Argon2id/scrypt/bcrypt/PBKDF2 with per-record salt and proper cost; strong passwords, restricted DB access. Login rate limits do not stop local guessing. |
| **Denial of service** | Floods of login requests triggering CPU/RAM-heavy KDFs. | Rate limits and concurrent KDF caps, sensible input length limits, load monitoring, queue control. |
| **Session fixation / hijacking** | Reusing pre-login sessions or exploiting insecure cookies. | Rotate session IDs on authentication, secure cookies, TLS, lifetime and revocation management. |
| **Secret leakage via logs** | Request bodies, passwords, or password hashes appearing in logs. | Scrub sensitive fields from logs, traces, analytics, and error messages; restrict log access. |

### Rate limiting needs multiple layers

Limiting strictly by IP address is easily bypassed if an adversary distributes traffic; permanently locking an account after a few bad attempts lets attackers lock out legitimate users. Combine thresholds by account, IP/ASN, device, risk signals, and request rate; apply progressive delays or appropriate challenges instead of a single rigid rule. When defenses trigger, keep public messaging consistent and provide a safe account recovery mechanism.

Never send session tokens, privileged JWTs, or passwords through logs and URLs. Session issuance, device remembering, and account recovery must have policies independent of hash verification.

## 6. Algorithm and parameter consistency

The library must understand the **exact version and parameters used when the hash was created**, since different users may hold hashes from different generations.

| KDF | Critical information at verification | Key caveats |
| --- | --- | --- |
| **Argon2id** | Version, memory cost, time cost, parallelism, salt, and hash. | Prefer for new systems where supported; use the library's verify API and upgrade parameters as needed. |
| **scrypt** | `N`, `r`, `p`, salt, output length, and record format. | Memory-intensive; server resources must be capped to prevent DoS. |
| **bcrypt** | Prefix version, cost, and embedded salt. | Many implementations only process the **first 72 bytes**; UTF-8 Unicode characters can span multiple bytes. Do not silently truncate or change preprocessing during migrations. |
| **PBKDF2-HMAC** | PRF (e.g., HMAC-SHA-256), iteration count, salt, output length. | Never mismatch the PRF or iteration count between storage and verification; store complete metadata per hash. |

Higher verification costs slow offline guessing but also consume resources for legitimate users. Benchmark against concurrent logins and observe latency under high load. Never extrapolate production-safe parameters solely from timings on a personal laptop. Review current guidance and deployment needs periodically rather than keeping one parameter set forever.

Some systems use a **pepper**—an additional secret stored separately from the database, typically via a key management service—to improve resilience if only the hash table leaks. When a pepper is used, every hash creation and verification path must follow **the same vetted cryptographic design**. Missing peppers or key rotation must have explicit procedures; never store the pepper alongside hashes and never ad-hoc concatenate strings into KDF APIs.

## 7. Case studies and design checks

**Case A:** User `alice@example.org` enters the right password, but the system holds an Argon2id hash with a lower memory cost than the new configuration.

- The verify function reads the old parameters from the hash and verifies the password.
- If the account is eligible to proceed, generate a new hash with a fresh salt and current parameters, and update conditionally.
- If MFA is required, issue a session only after passing MFA; upgrading the hash does not waive this requirement.

**Case B:** A login attempt uses an email that has never been registered. The endpoint responds in a few milliseconds, whereas a wrong password for a real account responds after hundreds of milliseconds.

- Attackers can enumerate accounts using the timing discrepancy.
- Use a generic message, consider dummy verification with a valid hash, and inspect the entire processing chain for anything revealing account existence.
- Rate-limit and cap concurrent KDF calls so dummy verification cannot be abused for DoS.

**Case C:** An application successfully verifies an old bcrypt hash for an account and immediately issues a session even though the account requires MFA.

- Password checking is **one step** in authentication, not a conclusion that login is complete.
- Issue the MFA challenge before granting an authorized session; the hash can be upgraded right after verification while the password is still available.

### Pre-production verification checklist

- [ ] The verification path uses a dedicated KDF library with accurate salt and metadata; no manual hash comparison.
- [ ] Passwords are handled consistently between hash creation and verification; no automatic truncation, trimming, case folding, or password logging.
- [ ] Authentication failures do not reveal whether an account exists via messages, responses, secondary endpoints, or exploitable timing differences.
- [ ] The endpoint has multi-signal rate limiting, input size bounds, and concurrent KDF execution caps.
- [ ] Legacy hashes are verified with the matching legacy algorithm and upgraded only after the password matches; hash updates are conditional to avoid races.
- [ ] Restricted accounts and MFA steps are checked before issuing sessions; new sessions are protected and revocable.
- [ ] Logs/metrics distinguish bad logins, malformed hashes, and infrastructure failures without leaking secrets.
- [ ] An incident response plan exists for suspected hash exposure or credential-stuffing spikes.

## 8. Takeaways

Secure login verification starts with **KDF verification matching the stored hash format**, yet finishes only after the application validates account status, additional authentication factors, and session policies. Salts and KDFs slow offline guessing; rate limits and monitoring defend against online guessing; MFA and secure sessions limit the fallout of a leaked password. Every successful password verification is also an opportunity to upgrade legacy hashes safely, improving protection without knowing or storing plaintext passwords.

### References

- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): error messages, login flow protection, and authentication controls.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): KDFs, salts, peppers, and hash upgrades.
- OWASP, [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): post-login session protection.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html): authentication and password management practices.
