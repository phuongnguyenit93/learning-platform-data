# Verifying Email and Password During Account Registration

## 1. Two Distinct Verifications That Must Not Be Conflated

When a user registers a new account, systems commonly require an **email address** and a **password**. These two components serve completely different purposes:

1. **Email verification**: checks whether the registrant can access the mailbox of the declared address at the time of verification.
2. **Password validation and password hashing**: confirms the new password meets security policy, then derives a **password verifier** to verify future logins **without storing the original password**.

Clicking a button in an email **does not prove the user knows the password**. Conversely, entering the right password **does not prove they control the email address**. Both signals may serve together as preconditions to activate an account, yet they never substitute for each other.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, this topic sits at the intersection of secure password storage, using salts and work factors with Argon2id/bcrypt/scrypt/PBKDF2, and protecting the registration–login flow.

> **Principle:** Email verification proves **mailbox access at a point in time**, not legal identity verification or a substitute for passwords/MFA. Passwords must be **hashed with a dedicated password KDF** before saving. An account receives login rights only under an **explicit activation policy**, never merely because an email was delivered.

## 2. Why Is Email Verification Needed?

An email address typically serves as:

- A communication and account notification channel.
- A login identifier, if the product uses email as the username.
- A channel for security alerts, change confirmations, and account recovery support.
- A signal helping reduce accounts registered with addresses outside the registrant's control.

Without **verification**, someone could enter an email belonging to another person. The system might send personal data or sensitive notifications to the wrong recipient, lock the true owner out of using their email, or open avenues to abuse password-reset workflows.

However, email verification has clear limits:

| What Email Verification Can Support | What Email Verification **Does Not** Prove |
| --- | --- |
| The actor could receive/read the message or code at that moment | That the person is the rightful owner of a real-world identity |
| The address could receive mail under current conditions | That the mailbox is permanently secure or will never be compromised later |
| The address is tied to a specific registration process | That the user passed password authentication, MFA, or separate identity checks |
| Reduces account activations using unverified email addresses | Stops all disposable emails, forwarded mailboxes, bots, and spam |

**Do not treat email as an authentication factor equivalent to phishing-resistant MFA.** Mailbox access can be stolen, shared, or forwarded. Sensitive actions may require additional checks.

## 3. End-to-End Secure Registration Flow

A common design creates the account in a **pending verification** state, then activates it upon presentation of a valid token.

~~~mermaid
flowchart TD
    A["User enters email and password over HTTPS"] --> B["Rate limit, input validation, and password policy"]
    B --> C["Argon2id + random salt + current cost"]
    C --> D["Store password hash; status PENDING_EMAIL"]
    D --> E["Generate random token, store digest + expiry"]
    E --> F["Send link/code to declared email"]
    F --> G["Recipient opens verification page"]
    G --> H["Intentional confirmation; verify token unexpired/unused"]
    H --> I{"Token valid and bound to right email/version?"}
    I -->|"No"| J["Appropriate notice; allow resend request"]
    I -->|"Yes"| K["Consume token atomically; set email_verified=true"]
    K --> L["Eligible for activation per policy"]
    L --> M["Subsequent logins still verify password and MFA if enabled"]
~~~

Account states can be organized as follows:

| State | Meaning | Granted Privileges |
| --- | --- | --- |
| `PENDING_EMAIL` | Registration data and password hash recorded; mailbox ownership unconfirmed | Do not grant full login sessions or sensitive features |
| `ACTIVE` | Email verified and all other activation conditions met | May log in **after** verifying password and required factors |
| `DISABLED` / `SUSPENDED` | Account disabled or suspended | Never grant sessions just because email is verified |
| `RESET_REQUIRED` | Credential must be reset due to policy or incident | Require a secure reset flow; never issue sessions using the old password |

State models are not rigid universal standards. What matters is **never letting `email_verified=true` alone bypass account locks, password checks, or MFA**.

### Three Critical Moments

1. **At registration:** validate the password, compute the password hash, and create the email challenge; never send the password over email.
2. **At email verification:** verify token, expiration, state, and target address/version; consume the token once.
3. **At login:** verify the account is permitted to operate, call the password KDF's `verify()` API, and proceed with MFA/session management. Prior email verification does not imply logged-in status.

## 4. Validating New Passwords Before Saving

New password inputs require a **policy grounded in actual resistance to guessing**, not merely demanding arbitrary special characters.

Principles to consider:

- Allow **long passwords/passphrases**, password managers, and pasting; avoid overly low maximum length limits unless technically justified.
- Enforce a minimum length threshold aligned with the application's policy and risk level; consult current standards if subject to formal compliance.
- Block **common, compromised, or easily guessed** passwords using an appropriate screening list; never arbitrarily transmit plaintext passwords to unvetted external services.
- Never automatically truncate passwords, especially when multi-byte Unicode is present.
- Enforce input byte-size bounds so oversized requests do not strain RAM/CPU; ensure limits accommodate passphrases comfortably.
- If applying Unicode normalization, lock down the exact rule from creation through verification; future changes require a compatibility plan.
- Never replace password hash storage with weak security questions, hints, or reversible encryption.

### Is Re-Typing the Password “Password Verification”?

A `confirm_password` input merely helps catch **typos** when a user types a password twice; it neither proves password strength nor guarantees safe storage. Neither field should be persisted to the DB or logs. Password managers autofill both fields, so double-entry never substitutes for security policies.

### When Password and Email Are Entered Together

Applications should never write plaintext passwords to a `pending_registrations` table to “wait for email verification and hash later.” Hash immediately on the registration path with a dedicated library, storing only the **hashed verifier**. If registration is abandoned, pending records can be purged per retention policy without ever touching original passwords.

## 5. Why Use Argon2id Instead of SHA-256(password)?

If an attacker obtains a database copy, they can attempt **offline** guessing against password hashes. A single SHA-256 computation is far too fast to resist massive guessing volumes.

**Argon2id** is generally the preferred choice for new systems when a trusted library is available; it allows tuning:

| Parameter | Meaning |
| --- | --- |
| `m` / memory cost | Amount of memory required per attempt |
| `t` / time cost | Number of passes over memory |
| `p` / parallelism | Parallelism / lane count of the algorithm |
| Salt | Unique random value per password hash, **not a secret** |

Other options:

| Algorithm | When It May Fit | Things to Watch |
| --- | --- | --- |
| **Argon2id** | New systems with library support and memory budget | Benchmark RAM and concurrent verifications |
| **scrypt** | Platforms with strong scrypt support or legacy compatibility | `N/r/p` parameters and memory pressure |
| **bcrypt** | Systems already using bcrypt properly | Cost grows by powers of 2; many implementations cap passwords around **72 bytes** |
| **PBKDF2** | Compatibility or specific compliance standards | Iteration count and PRF must track current guidance; less memory-hard than Argon2id |

**Do not directly compare** `bcrypt cost=12` with `Argon2id t=3`. The numbers measure different units. When selecting settings, benchmark registration latency, valid/invalid login latency, CPU/RAM, and concurrent load.

~~~text
User password (only inside active request)
          + fresh random salt
          + Argon2id settings m/t/p
                         |
                         v
                PasswordHasher.hash()
                         |
                         v
            PHC string: algorithm + cost
                      + salt + verifier
                         |
                         v
                      Database
~~~

**Salts are not email tokens.** Salts can be stored directly inside the password hash string; email verification tokens are **temporary secrets** proving mailbox access.

## 6. What Properties Must an Email Verification Token Have?

A verification link typically carries a **bearer token**: anyone holding a valid token can request completion of that action. Therefore, token generation, storage, transport, and consumption must be tightly designed.

| Property | Purpose | Example Mechanism |
| --- | --- | --- |
| **Unpredictable** | Prevents guessing tokens via repeated trials | Generate via CSPRNG, e.g., `secrets.token_urlsafe(32)` in Python |
| **Time-limited** | Bounds window in which leaked tokens can be abused | Store server-checked `expires_at`; TTL chosen per policy |
| **Single-use** | Prevents replay after verification | `consumed_at` column and atomic update |
| **Context-bound** | Prevents cross-account or cross-email token misuse | Bind `account_id`, email/version, and purpose type |
| **Stored safely** | Prevents DB leaks from exposing live verification links | Store a **digest of the random token**, not the raw token |
| **Revocable** | Allows resends or email changes without honoring stale links | Delete/replace token or increment email/challenge version |
| **Excluded from telemetry** | Cuts risk of token theft via logs, analytics, or history | Configure URL/log/referrer handling; restrict third-party scripts |
| **Rate-limited send & verify** | Mitigates email spam, code guessing, and overload | Multi-signal rate limits and resend caps |

For instance, `secrets.token_urlsafe(32)` draws from **32 random bytes**, equal to 256 bits of entropy before encoding; the encoded string is typically **43 URL-safe characters** long. Display string length is not bit entropy; the generation algorithm determines unpredictability.

### Why Does SHA-256 on Random Tokens Differ from SHA-256 on Passwords?

Human-chosen passwords typically have low entropy, so `SHA256(password)` can be checked rapidly against common candidate lists. A **256-bit random CSPRNG token** lacks dictionary structure and is infeasible to guess independently. Storing `SHA256(token)` in the DB is viable for high-entropy tokens of this kind.

Do not apply that reasoning to **6-digit OTP codes**: there are only about one million values, so a fast hash alone does not deter guessing. Short codes must be bound to a challenge, strictly attempt-limited, time-bound, revocable, and otherwise protected.

**Never use a user's password as an email token** or embed a password hash in a verification link. A password hash is a credential verifier, not a single-use bearer token.

## 7. Sending Emails, Verification Links, and Exposure Risks

Mailers should craft clear messages containing:

- Recognizable sender address and product name; links pointing strictly to the application's controlled HTTPS domain.
- Clear purpose: “Verify your email address to complete registration.”
- Link expiration time and instructions to ignore if the recipient did not register.
- Support contact or manual access instructions without sending passwords over email.
- Zero passwords, password hashes, login cookies, or other secrets.

**Illustrative** link format, not real data:

~~~text
https://accounts.example.test/verify-email?account=123&token=<random-token>
~~~

Tokens in URLs can leak via **access logs, browser history, screenshots, telemetry, analytics tools, or `Referer` headers** if unmanaged. Some systems land users on a page that extracts the token and submits an **intentional POST verification**; others use manually entered codes. Choices should weigh UX, email deliverability, and threat models.

Practical safeguards:

1. Enforce **HTTPS** and restrict domains controlled by the application; never permit open redirects to user-supplied URLs.
2. Never log raw tokens in access logs, error logs, analytics, or APM; configure sensitive query scrubbing.
3. On verification pages, consider `Referrer-Policy: no-referrer` and `Cache-Control: no-store`; restrict third-party scripts/resources that could inspect the URL.
4. Tokens must **expire**, be **single-use**, and be revocable on email change or resend.
5. Never treat a verification link as proof to automatically **reset a password** or issue a full session if policy still demands password/MFA.

### Email Link Scanners

Some security email gateways **pre-fetch URLs** to scan for safety. If the server activates accounts **immediately on HTTP GET**, tokens can be consumed **before the user intentionally confirms**.

A safer design is **GET renders only a confirmation page**, while the state-changing operation runs on an **explicit POST** triggered by user action. GET must still avoid logging tokens; POST must enforce anti-abuse/CSRF appropriate to the flow's authentication context. If using manual codes, bind them to challenges and cap attempts.

## 8. Python Practice: Storing Password Hashes and Verification Tokens Separately

The following example uses **argon2-cffi** for passwords, `secrets` for email tokens, `hashlib.sha256` for **random tokens**, and in-memory SQLite to demonstrate atomicity. No real SMTP is called; the application's integration layer delivers tokens strictly to the declared mailbox.

**This is an instructional example**, omitting full common/compromised password screening, email canonicalization, rate limits, MFA enforcement, load caps, mail workers, multi-node transaction management, and production error handling. Argon2id settings are illustrative and require benchmarking.

~~~python
# Install: python -m pip install argon2-cffi
import hashlib
import hmac
import secrets
import sqlite3
import time

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MiB; benchmark on real infrastructure.
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

db = sqlite3.connect(":memory:", isolation_level=None)
db.row_factory = sqlite3.Row
db.execute("PRAGMA foreign_keys = ON")
db.executescript("""
CREATE TABLE accounts (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    email_verified INTEGER NOT NULL DEFAULT 0,
    email_version INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE verification_tokens (
    account_id INTEGER PRIMARY KEY REFERENCES accounts(id),
    token_digest BLOB NOT NULL,
    email_version INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    consumed_at INTEGER
);
""")


def create_pending_account(
    email: str, password: str, now: int
) -> tuple[int, str]:
    # Production: validate email syntax, password length,
    # weak-password lists, rate limits, and Unicode rules.
    password_hash = hasher.hash(password)
    raw_token = secrets.token_urlsafe(32)
    digest = hashlib.sha256(raw_token.encode("ascii")).digest()

    db.execute("BEGIN IMMEDIATE")
    try:
        cursor = db.execute(
            "INSERT INTO accounts(email, password_hash) VALUES (?, ?)",
            (email, password_hash),
        )
        account_id = cursor.lastrowid
        db.execute(
            """INSERT INTO verification_tokens(
                 account_id, token_digest, email_version, expires_at)
               VALUES (?, ?, ?, ?)""",
            (account_id, digest, 1, now + 20 * 60),
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    # Return token ONLY to the server-side EMAIL DISPATCH layer.
    # Never return raw_token in API responses or logs.
    return account_id, raw_token


def confirm_email(account_id: int, token: str, now: int) -> bool:
    if not isinstance(token, str) or not (1 <= len(token) <= 128):
        return False
    if not token.isascii():
        return False
    digest = hashlib.sha256(token.encode("ascii")).digest()

    db.execute("BEGIN IMMEDIATE")
    try:
        row = db.execute(
            """SELECT t.token_digest, t.expires_at, t.consumed_at,
                      t.email_version AS token_version,
                      a.email_version AS account_version,
                      a.email_verified
               FROM verification_tokens t
               JOIN accounts a ON a.id = t.account_id
               WHERE t.account_id = ?""",
            (account_id,),
        ).fetchone()

        valid = (
            row is not None
            and row["consumed_at"] is None
            and row["expires_at"] > now
            and row["email_verified"] == 0
            and row["token_version"] == row["account_version"]
            and hmac.compare_digest(row["token_digest"], digest)
        )
        if not valid:
            db.rollback()
            return False

        used = db.execute(
            """UPDATE verification_tokens SET consumed_at = ?
               WHERE account_id = ? AND consumed_at IS NULL
                 AND expires_at > ? AND token_digest = ?
                 AND email_version = ?""",
            (now, account_id, now, digest, row["account_version"]),
        )
        activated = db.execute(
            """UPDATE accounts SET email_verified = 1
               WHERE id = ? AND email_verified = 0
                 AND email_version = ?""",
            (account_id, row["account_version"]),
        )
        if used.rowcount != 1 or activated.rowcount != 1:
            db.rollback()
            return False

        db.commit()
        return True
    except Exception:
        db.rollback()
        raise


now = int(time.time())
account_id, email_token = create_pending_account(
    "learner@example.test",
    "passphrase-demo-khong-dung-lam-mat-khau-that",
    now,
)

# In example only: simulate user receiving the token via email.
assert confirm_email(account_id, email_token, now + 60)
assert not confirm_email(account_id, email_token, now + 61)  # Replay.

stored = db.execute(
    "SELECT password_hash FROM accounts WHERE id = ?",
    (account_id,),
).fetchone()["password_hash"]
assert hasher.verify(
    stored, "passphrase-demo-khong-dung-lam-mat-khau-that"
)
db.close()
~~~

### Why Are Passwords and Tokens Processed Differently?

- **Password:** `hasher.hash(password)` creates a salted, costed Argon2id verifier; login calls `hasher.verify()`, never direct SHA-256.
- **Email token:** generated from a CSPRNG with high entropy, storing only `SHA256(token)` because tokens lack human-password predictability.
- **Different lifecycles:** password hashes persist until changed/reset; verification tokens are short-lived, bound to account/email version, and consumed once.
- **No role swapping:** never use email tokens as passwords or password hashes inside verification links.

In this example, `account_id` and `token` travel together, and records bind to an `email_version`. In production, **increment the version and revoke old tokens** whenever the email address changes. On resends, issue a new token and invalidate or supersede old challenges per policy.

## 9. Guaranteeing Single-Use Tokens

If two verification requests arrive almost simultaneously, a non-transactional “read unused token, then update later” pattern can allow both to accept.

~~~text
Request A                          Request B
---------                          ---------
Read token: unused                 Read token: unused
Accept                             Accept
Mark as used                       Mark as used
~~~

Therefore, the server needs a conditional **atomic operation** such as:

~~~sql
UPDATE verification_tokens
SET consumed_at = :now
WHERE account_id = :account_id
  AND token_digest = :expected_digest
  AND consumed_at IS NULL
  AND expires_at > :now
  AND email_version = :expected_email_version;
~~~

The application considers verification successful only if **exactly one row** was updated and the corresponding account record remains in a valid state/version. Combine **token consumption** and **email state update** within the same transaction so a token cannot become consumed while the account stays unactivated, or vice versa.

With SQLite, the example above uses `BEGIN IMMEDIATE` to serialize write transactions across the demo connection; production systems must use transaction/locking primitives appropriate to their real database. Never rely on in-process locks across multi-instance services.

### What If the User Clicks the Link Again?

Display a friendly message such as “This link has already been used or expired; please log in or request a new link if needed.” **Do not re-accept the token** in the name of “idempotency.” Distinguish **consistent UI messaging** from actually granting a token's sensitive authority a second time.

## 10. Resending Emails, Changing Emails, and Anti-Enumeration

Registration includes several edge cases:

| Situation | Suggested Handling |
| --- | --- |
| Email already registered and active | Respond without revealing account status to outsiders; never overwrite password or create a new signup |
| Email pending verification | Apply resend policy; dispatch through controlled channel without leaking raw token in API |
| User changes email before verification | Increment `email_version`, revoke old token, create challenge bound to new email |
| Token expired | Do not activate; offer a rate-limited resend path |
| Mailbox compromised or token leaked | Revoke challenge, assess incident, and require extra verification as needed |
| Concurrent resend requests | Create/replace token transactionally; enforce limits to prevent email floods |
| Abandoned registration | Clean up PENDING records and tokens per policy; do not retain unnecessary data indefinitely |
| Registrant tries someone else's email | Never activate without a valid token; prevent pending records from blocking the true owner permanently |

### Account Enumeration via Messages and Timing

If an API returns “Email never registered” versus “Email already registered,” outsiders can enumerate accounts. Craft thoughtful messaging such as:

> If this address can be used for this flow, we will send an email with instructions.

However, **generic wording alone does not eliminate timing enumeration**: lookups, password KDF calls, email dispatches, cache states, and execution branches can take visibly different durations. Evaluate HTTP status codes, response bodies, cookies, redirects, and timing. Techniques like appropriate dummy hashing, pre-KDF rate limiting, and email queues mitigate some differences, though DoS costs must be factored in.

Never return granular account existence details in public flows unless the product has explicitly evaluated its threat model and access controls.

## 11. Never Let Email Verification Accidentally Become a Login

An email link may prove “whoever opened the link controls the inbox,” yet it **does not automatically constitute a password-authenticated login session**.

Once email is verified, the server should:

1. Confirm the token matches purpose `verify-email`, the right account, and the email version.
2. Consume the token and update email status inside a transaction.
3. Never bypass passwords, MFA, account state checks, or fraud policies when issuing sessions.
4. If a product chooses **auto-login right after completing registration**, explicitly define **which factors were verified**, the assurance level, registration-session binding, and session-fixation protections. Never unconditionally treat opening an email as equivalent to password login.

In systems requiring email verification before service use, the standard login path is:

~~~mermaid
sequenceDiagram
    actor U as User
    participant A as Application
    participant D as Database
    participant K as Password KDF
    U->>A: Register email + password over TLS
    A->>K: Hash password with Argon2id and fresh salt
    K-->>A: Verifier with cost/metadata
    A->>D: Save PENDING_EMAIL + verifier + challenge
    A-->>U: Prompt to check email
    U->>A: Confirm email link/code
    A->>D: Validate, consume token; mark verified
    D-->>A: Email verification succeeded
    U->>A: Log in with password
    A->>D: Fetch status + verifier
    A->>K: verify(password, stored verifier)
    K-->>A: Match / mismatch
    A->>A: MFA and session-issuance policy
    A-->>U: Session if eligible
~~~

**Especially regarding password reset**, never reuse email-verification tokens as reset tokens or vice versa. Each token requires its own **purpose, TTL, scope, and consumption rules**.

## 12. Resource Costs and Abuse Risks in the Registration Flow

Storing passwords with a KDF is **intentionally CPU/RAM-expensive**. Bots can flood registration requests with fake emails to force Argon2id hashing and email sends, causing overload.

| Defense Layer | Why Is It Needed? |
| --- | --- |
| **Pre-KDF rate limits** | Avoid paying password hashing costs for unbounded requests |
| **Size and format checks** | Reject malformed/oversized requests before running expensive KDFs |
| **KDF concurrency caps** | Protect per-instance RAM/CPU; especially vital for Argon2id and scrypt |
| **Email token creation/send quotas** | Prevent spam, mailbox bombing, and mail-infrastructure abuse |
| **Bounded email queue** | Send asynchronously while controlling retries, idempotency, and undeliverables |
| **TTLs and cleanup** | Purge stale pending accounts and unused challenges; curb data accumulation |
| **Appropriate bot defenses** | May add risk signals or CAPTCHAs when needed without relying on them solely |
| **MFA and session management** | Protect future logins; do not replace password KDFs |

### Memory Budget Example

If an Argon2id configuration uses **64 MiB per computation** and **25 hash requests run concurrently**, nominal KDF memory is roughly:

\[
25 \times 64\ \text{MiB} = 1600\ \text{MiB}.
\]

This excludes runtime, workers, queues, DB drivers, and overhead. Across multiple instances/containers, control aggregate load; never choose a work factor based solely on one laptop request benchmark.

Likewise, if emails are dispatched via queues, **never put plaintext passwords into jobs** to “hash later.” Hash passwords inside the controlled registration flow, dispatching only account/challenge IDs and mailer metadata; store email-verification secrets under appropriate protection. Never log raw tokens in job logs.

## 13. Testing Edge Cases

Test using developer-controlled test accounts and mailboxes; never use real people's inboxes or real passwords in automation.

| Test Case | Expected Outcome |
| --- | --- |
| Valid password registration | Only salted/costed KDF password verifier stored; pending-email state |
| Weak/compromised password registration | Rejected per policy; no active account created |
| Two accounts happen to use the same password | Distinct salts make hashes differ |
| Unverified email attempts login | No full session granted if policy requires verified email |
| Valid, unexpired verification token | Consumed once; exact email marked verified |
| Replaying an already-used token | Does not re-activate or grant extra privileges |
| Expired or tampered token | Does not activate; appropriate error and resend path |
| Account A's token used on Account B | Rejected because token/challenge binds account and email version |
| Changing email after token issuance | Token for old email revoked or fails version match |
| Link opened by email security scanner | GET does not auto-consume token when using POST confirmation |
| Two concurrent verification requests | At most one request successfully consumes the token |
| Email duplicates an ACTIVE account | Existing password hash not overwritten; avoids account enumeration |
| Bot submits high signup volume | Pre-KDF rate limits, concurrency caps, and mail quotas hold |
| Mail system temporarily fails | Challenge remains manageable; controlled retries/token rotation |
| Link security | No token leaks via access logs, analytics, referrers, or redirects |
| Login attempt after verification | Still requires matching password, valid account state, and MFA if configured |

### Testing Hash Upgrades

When changing Argon2id settings or migrating from bcrypt/scrypt/PBKDF2, verify stored records under their **stored algorithm and cost**, and compute the new hash **only after the user enters the right password**. New signups always use current policy. Never hash the old hash string and pretend it is a verifier for the same password.

If a password was compromised, merely rehashing that same password **does not invalidate the exposed secret**; require changing/resetting the password, assess endangered sessions, and monitor the incident.

## 14. Common Implementation Mistakes

**“Sending the verification email means the address is verified.”** False. Successful dispatch only means mail infrastructure accepted the job; it does not prove the registrant opened and verified the mailbox.

**“Anyone clicking the email link doesn't need a password anymore.”** Incorrect if the application still requires password authentication; inbox access is a separate signal and does not replace session-issuance policy.

**“For faster signups, store plaintext passwords and hash upon email verification.”** Dangerous. If pending storage leaks, original passwords are stolen. Hash before saving.

**“SHA-256 of a password is fine because SHA-256 is 256 bits.”** False. SHA-256 is far too fast for human-chosen passwords. Use a dedicated password KDF with salt and cost.

**“SHA-256 of an email token must be just as wrong as SHA-256 of a password.”** Not quite. For high-entropy CSPRNG tokens, storing a SHA-256 digest is viable; short OTPs are different and require strict attempt caps.

**“Expired tokens should still work if clicked from a real email.”** False. TTL and single-use rules must be server-enforced regardless of whether the email looks legitimate.

**“State-changing HTTP GET is always most convenient.”** Risky. Link scanners can pre-fetch URLs, consuming tokens before users act; prefer intentional confirmation via POST.

**“With random tokens, rate limiting isn't needed.”** False. Even when tokens are unpredictable, email resend and password hashing endpoints remain targets for spam/DoS; short codes also require brute-force defenses.

**“One token type can be shared for verify email, change email, and reset password.”** Bad practice. Each action needs distinct context, scope, and preconditions to prevent unintended privilege escalation.

**“Updating the account and consuming the token are independent operations.”** Dangerous if one succeeds and the other fails. Use transactions and state preconditions.

**“Once email is verified, account state and MFA checks aren't needed.”** False. Email status is only one condition among those governing account use.

**“Every email address can be normalized by blindly lowercasing all of it.”** Be careful. Domains are case-insensitive, yet local-part rules vary across providers. Establish an explicit, consistent canonicalization policy and test duplicates; never apply one provider's dot/plus rules globally to every domain.

## 15. Registration Implementation Checklist

- [ ] Clearly separate proving email access from password verification.
- [ ] Enforce HTTPS; validate domains, canonicalization, and unique email constraints per designed policy.
- [ ] Validate new passwords for length, weak/compromised lists, and resource bounds.
- [ ] Hash passwords at registration using Argon2id or an approved KDF, unique salts, and benchmarked costs.
- [ ] Never store plaintext/password confirmation, and never send passwords or password hashes via email.
- [ ] Generate email challenges via CSPRNG, bound to account, email/version, purpose, TTL, and single-use status.
- [ ] For high-entropy tokens, store token digests instead of raw tokens; never reuse them for password resets.
- [ ] Provide revocation on email change, resend, or risk detection; prevent uncontrolled proliferation of valid tokens.
- [ ] Prevent HTTP GET from accidentally activating accounts before intentional user confirmation.
- [ ] Prevent token leaks through URL logs, referrers, analytics, third-party browser/resources, and redirects.
- [ ] Perform token consumption + status update atomically, enforcing single-use and preventing races.
- [ ] Never grant unverified emails privileges beyond policy; after verification, still require password/MFA to log in.
- [ ] Protect registration, resend, verification, and login against abuse via rate limits, concurrency caps, monitoring, and bot controls.
- [ ] Test expiration, replay, email changes, mail failures, duplicate accounts, DB faults, and concurrent requests.
- [ ] Maintain pending-account cleanup, credential incident response, and future password hash upgrade procedures.

## 16. Self-Check Questions

1. **What two different things do email verification and password verification prove?** Email verification proves mailbox access at that moment; password verification confirms the entered secret matches the stored verifier.
2. **Should plaintext passwords be stored until the user verifies their email?** No. Hash the password with a password KDF immediately before saving.
3. **Why is SHA-256 unsuitable for hashing passwords yet usable for storing digests of random email tokens?** Human passwords are often guessable, whereas multi-bit random CSPRNG tokens are infeasible to guess independently.
4. **What should an email verification token be bound to?** At minimum account/challenge, email or address version, purpose, and TTL; and it must be single-use.
5. **Why avoid activating an account immediately upon receiving an HTTP GET on the email link?** Link scanners can automatically fetch URLs; use an intentional confirmation step.
6. **What happens if two requests submit the same token nearly simultaneously?** At most one request may consume it successfully; use conditional updates inside a transaction.
7. **Once email is verified, can the password automatically be assumed valid?** No. Login still requires password verification per policy and MFA if applicable.
8. **Why rate-limit before computing Argon2id hashes during registration?** So bots cannot force the server to burn unbounded RAM/CPU and send floods of emails.
9. **If the user changes their email before verifying, should the old token remain valid?** No; revoke it or invalidate it against the new version/challenge.
10. **If a system holds legacy bcrypt hashes, does switching config to Argon2id automatically convert all records?** No. Verify legacy hashes first, then compute new hashes from the correct user-entered password, or perform a secure reset.

**Key takeaway:** **Email verification** and **password verification** are independent yet complementary mechanisms during account registration. Store passwords using a **password KDF with appropriate salts and costs**, use **random, context-bound, time-limited, single-use email tokens**, handle updates atomically, minimize leaks and abuse, and grant privileges only once all authentication and activation conditions are satisfied.
