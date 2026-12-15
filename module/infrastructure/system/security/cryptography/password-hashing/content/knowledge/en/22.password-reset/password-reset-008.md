# Avoiding Account Status Disclosure in Password Reset Flows

## 1. Why Can a "Forgot Password?" Page Leak Accounts?

When users forget their passwords, applications typically ask for an email or username to send reset instructions. A seemingly helpful design might return:

~~~text
Unregistered email: "Account not found."
Registered email:   "Password reset link sent."
~~~

Those two messages inadvertently let anyone **probe whether an address has an account**. This is *account enumeration*—inferring account existence or status from application responses.

Such leaks can harm privacy: an address appearing on a service can itself be sensitive information. A verified list of real accounts also helps attackers focus password guessing, *credential stuffing*, phishing, or harassment.

**Lesson goal:** Design the password reset request flow so an observer **cannot easily distinguish** existing, nonexistent, unverified, locked, or ineligible emails from the public endpoint alone, while still letting **legitimate account owners** complete setting a new password.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, this control complements storing passwords with **Argon2id, bcrypt, scrypt, or PBKDF2**, per-password salts, and appropriate work factors. Password hashing resists offline guessing if hash data leaks; **preventing account enumeration** protects information on the live authentication interface. Both layers serve distinct goals.

> **Key rule:** For reset requests that **have not proven control of the account**, public responses must neither confirm the account exists nor reveal its status. Being able to send an email is also **not proof** that the requester is authorized to reset the password.

## 2. Account States Not to Disclose to Strangers

An account management system may maintain several internal states:

| Internal state | Business behavior potentially needed | Information **not to leak** on the public reset form |
| --- | --- | --- |
| **No record** | Issue no token; optionally record aggregate request count | "This email does not exist" |
| **Active** | If eligible, issue reset challenge and send email | "Email has an account," "Email definitely sent" |
| **Pending email verification** | Per policy, route to a dedicated email verification flow | "This address is registered but unverified" |
| **Locked / suspended** | Keep restrictions; may require support or extra checks | "Account is currently locked" |
| **Forced reset** | Allow recovery via approved workflow | "This account was compromised" |
| **SSO login, no local password** | Can give general guidance about signing in with identity provider | "This email uses SSO" before verification |
| **Deleted / hidden account** | Enforce data retention and recovery policy | Disclosing historical existence |

This does not mean the application must **hide status from the legitimate owner once access is verified**. For instance, inside an authenticated, authorized session, the UI can inform the user that their email is unverified or needs support. The boundary lies **before the requester proves valid access**.

Internal messages may still distinguish reasons for operations and forensics, provided they have **restricted visibility, exclude secrets**, and are never copied straight into public responses.

## 3. Leaks Come from More Than Just Message Text

Two responses with identical wording **may still leak accounts**. Observers can inspect other differences:

| Observable channel | Example flaw | Why can it leak? |
| --- | --- | --- |
| **HTTP status** | Existing email: 200; missing email: 404 | Status codes enable direct classification |
| **Response body** | One branch returns `{"sent":true}`, the other `{"found":false}` | JSON reveals details despite identical UI copy |
| **Response length** | Locked-account error adds a long explanation | Distinguishable by payload size |
| **Headers / cookies** | One branch sets `Set-Cookie` or a custom header | Observable by clients or proxies |
| **Redirects** | Real accounts redirect to a different page | Routing exposes state |
| **Timing** | Missing account returns fast; existing account sends email synchronously first | Systematic delta in response latency |
| **Rate limits** | Only existing emails receive 429 after several attempts | Throttling becomes an enumeration oracle |
| **Resend endpoints** | Only real accounts show a button or behave differently | Secondary path leaks existence |
| **CAPTCHA / risk challenges** | Applied strictly based on account existence | Presence of a challenge discloses state |
| **Technical error messages** | "No user_id," "SSO-only account" | Internal state exposed |

You do not need to pad **every response to exact byte equality** unless your threat model demands it, yet you should standardize one **public response contract** for sensitive outcomes and test non-textual channels too.

### Example Appropriate Public Response

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{"message":"If the information matches, we will send password reset instructions."}
~~~

**202 Accepted** here means the application **accepted the request for policy-compliant processing**—it does **not** confirm the email exists, an email was sent, or delivery will succeed. Another consistent HTTP status can be used if your architecture requires it; what matters is independence from account existence or status.

For **malformed input** (such as broken JSON, overly long email, or missing required fields), returning a generic 400 is fine. That reflects request syntax controlled by the sender, not database existence. Avoid letting **database-backed validation** leak as "invalid" errors.

## 4. Secure Reset Request Flow

The workflow usually has **two distinct stages**:

1. **Request instructions:** no proof yet that the requester controls the account; avoid disclosing information.
2. **Complete reset:** the user presents a valid, unexpired, unused **reset token** bound to the right target; only then may the server update credentials.

~~~mermaid
flowchart TD
    A["POST /forgot-password: email or identifier"] --> B["Check syntax, size, and rate limits"]
    B --> C["Canonicalize identifier per policy and look up safely"]
    C --> D{"Eligible account exists?"}
    D -->|"Yes"| E["Generate CSPRNG token + store digest/TTL + mail via controlled channel"]
    D -->|"No"| F["Issue no token, send no email to that address"]
    E --> G["Same neutral public response"]
    F --> G
    G --> H["Inbox owner receives reset link if eligible"]
    H --> I["GET preview page; POST confirms reset with token"]
    I --> J["Verify purpose/account/TTL/used/version"]
    J --> K["Hash new password with password KDF"]
    K --> L["Atomic update, consume token, and revoke sessions"]
~~~

**Timing note:** this diagram depicts business logic, not equal execution times across branches. In production, avoid **calling SMTP synchronously inside the request handler**, which makes the existing-account branch noticeably slower. Offloading work to a bounded queue helps, though you must still measure and never assume queues eliminate all timing leaks automatically.

### Contract for the "Forgot Password?" Page

UI copy example:

> If this address can be used for account recovery, you will receive an email with instructions. Please also check your spam folder. Not seeing it? You can try again later or contact support through our official channel.

Such copy deliberately **confirms neither** registration, account type, lock status, nor deliverability. Never expose internal request codes from which a user ID or email status could be inferred.

## 5. Distinguishing Password-Reset Tokens from Password Hashes

This is a common area of cryptographic confusion:

| Property | User password | Reset token |
| --- | --- | --- |
| Generation | Chosen by user / password manager | Generated server-side by **CSPRNG** |
| Entropy | Can be low, typically non-uniform | Should be high, practically unguessable |
| Purpose | Long-term login verification | Authorizes **one specific recovery action** |
| Storage | **Argon2id/bcrypt/scrypt/PBKDF2** with salt and cost | Typically stores **digest of random token** plus metadata |
| Lifetime | Until changed or revoked | Short lifetime, single-use |
| Log in with it? | Yes, in a valid password auth flow | **No**; a reset token is not a session |

A token like `secrets.token_urlsafe(32)` draws **32 random bytes = 256 bits of entropy**, typically yielding 43 URL-safe characters. Because there is no common password dictionary to try, **SHA-256(token)** works as a storage digest for high-entropy tokens. By contrast, **SHA256(password)** for human passwords is far too fast for storing password verifiers.

Never use an email, user ID, timestamp, or guessable 6-digit code as an **unprotected standalone reset token**. Short codes (OTPs) require strict attempt limits, challenge binding, TTLs, and extra safeguards; a single SHA-256 pass does not make a small code space unguessable.

**Never reuse tokens** interchangeably across email verification, login, invitations, MFA resets, and password resets. Each token needs an explicit **purpose**, recipient/scope, and consumption rules.

## 6. How Reset Tokens Must Be Bound and Protected

A recovery challenge record may include:

~~~text
challenge_id / selector
account_id
purpose = "password-reset"
token_digest
issued_at
expires_at
consumed_at
credential_version
delivery_address_version (if used)
~~~

Mandatory properties and design decisions to align on:

1. **Unguessable:** generate tokens via CSPRNG with high entropy; never use standard PRNGs.
2. **Single-purpose:** password reset tokens cannot simultaneously verify email or log in.
3. **Bound to exact account:** selector/challenge points to the target account; never trust a client-supplied user ID to switch accounts.
4. **Server-enforced expiration:** choose a short TTL balancing UX and risk; never trust client clocks.
5. **Single-use:** consume tokens atomically, rather than checking `used=false` and writing later.
6. **Revocable:** resends, email changes, account locks, successful resets, or suspected token compromise must have policies invalidating older tokens.
7. **Zero secret exposure in DB and logs:** store digests or protected verifiers, never log raw tokens, and keep tokens out of analytics.
8. **Bounded load:** limit active challenges, attempt counts, email volume, and retry loops.

### Why Use Separate Selector and Verifier Parts?

One design splits the token into two parts:

~~~text
<random-selector>.<random-verifier>
~~~

The server looks up by **selector** (granting no authority alone), then runs a timing-safe comparison against the digest of the **secret verifier**. Splitting avoids searching directly by a secret digest and cleanly checks purpose, TTL, and state after lookup.

For high-entropy tokens, looking up by digest via a DB index is also a valid design. What matters is never keeping plaintext tokens indefinitely and never writing naive byte-by-byte string comparisons that abort on the first mismatch.

## 7. Keeping Emails and Recovery Links from Leaking Information

In a reset flow, the requester **is not necessarily the inbox owner**. Someone can repeatedly submit another person's email. If an eligible account exists per policy, mail goes **to the account's verified inbox** without returning the reset token to the caller.

**Never** expose tokens or reset links in HTTP responses, logs, error messages, or UI shown to an unverified requester.

Emails should generally:

- Carry a neutral subject: "Password reset instructions" or "Password reset requested."
- Clarify the recipient should proceed only if they **initiated the request**, and ignore it otherwise.
- Contain a link to the **exact HTTPS domain** of the app; prevent open redirects to requester-supplied URLs.
- State the expiration window and official support channel.
- Exclude original passwords, password hashes, session tokens, or other secrets.
- Never claim "your account password was changed" when only a **link request** occurred.

### Why Should GET Not Change Passwords or Consume Tokens Immediately?

Some email services automatically **open links for security scanning**. If a simple HTTP GET consumes the token or mutates account state, users lose their link before acting.

A proper flow is:

1. **GET** link: opens the new-password page without changing credentials or consuming the token.
2. Intentional **POST**: submits token and new password over HTTPS for server verification and completion.

POST also needs CSRF protection matched to how the app uses cookies; while a reset token is a secret for this action, it does not eliminate the need to analyze cross-site requests, session fixation, or ambient credentials.

### Minimizing Token Leakage via URLs

When a link carries a token in its query string, it can show up in access logs, browser history, analytics, referrers, and trackers. Apply:

- `Referrer-Policy: no-referrer` and `Cache-Control: no-store` on the reset page.
- No third-party scripts, trackers, or assets on pages carrying tokens; enforce an appropriate CSP.
- Scrub/redact tokens from access logs, APMs, traces, and crash reports.
- Never redirect to external URLs that might receive the token in queries or referrers.
- Never embed tokens in error pages, support replies, or follow-up emails.
- You may use an intermediate page to move the token from the URL into protected short-lived state, provided the handoff itself neither leaks the token nor opens CSRF flaws.

## 8. Timing Side-Channels When the Reset Endpoint Looks Up Accounts

Identical text responses are **insufficient** if the two branches have noticeably different execution costs:

~~~text
Account does not exist:
    DB lookup -> return generic response

Account exists:
    DB lookup -> create token -> write DB -> send SMTP -> return generic response
~~~

The second branch can be dramatically slower. TLS does not hide **request-to-response latency** from the caller. Network noise complicates measurement, yet systematic deltas still belong in your threat model.

### Practical Ways to Reduce Exploitable Differences

- Avoid **synchronous SMTP calls** on the public request path.
- Align both branches on the same ingress checks, lookup structure, and response schema.
- When using queues, bound resources and evaluate timing deltas from job creation/insertion, DB indexes, caches, or mailer state.
- Measure **p50/p95/p99** across test cohorts using synthetic data, authorized tooling, and server instrumentation.
- Never log raw emails, tokens, or passwords into performance telemetry.
- If adding application-level timing equalization, design and evaluate carefully; never treat `sleep(random_delay)` as a sufficient fix.

**Do not run dummy Argon2id hashes** in the **reset request** endpoint. That endpoint **does not verify a password**, so running fake KDFs in bulk burns CPU/RAM and opens a DoS vector. Dummy password hashes help **login** endpoints equalize existing vs. missing accounts, yet are usually the wrong tool for **forgot-password**.

### Illustrative Measurements (Not a Real Benchmark)

| Hypothetical request group | p50 | p95 | Observation |
| --- | ---: | ---: | --- |
| Nonexistent identifier, returns immediately | 30 ms | 72 ms | Shorter execution path |
| Existing identifier, synchronous SMTP | 240 ms | 430 ms | Mail delivery creates a clear signal |
| Both return identical response via optimized flow | 42 ms | 95 ms | Still requires statistical and side-channel checks |

These numbers are **hypothetical learning examples**, not proof of a secure implementation. Consider information sensitivity, sampling budget, load, and noise sources.

## 9. Rate Limiting: Stopping Abuse Without Revealing Status

Reset endpoints are commonly targeted to:

- **Probe which emails have accounts.**
- **Send harassing mail** (*reset bombing*) to victims.
- **Exhaust resources** across DBs, queues, email infrastructure, or KDFs at password-set time.
- **Disrupt recovery** if every new request automatically cancels the owner's previous link.

An anti-abuse policy can combine:

| Signal / limit | Purpose | Pitfall to avoid |
| --- | --- | --- |
| IP, network, device, guest session | Curb bots and bursts | Can impact legitimate users behind shared NAT/VPN |
| Canonicalized identifier | Limit spam to one mailbox | Never turn threshold breaches into an "account exists" signal |
| System / email provider quotas | Protect mail quota, queues, and compute | Avoid accidentally bypassing limits across nodes |
| Resend cooldown | Reduce reset bombing and repeated token cancellation | Never lock accounts indefinitely just from attacker requests |
| Invalid token attempts | Block challenge/code brute-forcing | Never expose account state in error codes |
| CAPTCHA or risk challenge | Reduce certain automation | Does not replace rate limits and token security |

**Watch out for 429s:** if existing emails return 429 after three requests while nonexistent emails keep returning 202, attackers can deduce existence from **rate-limit behavior**. Design limits and responses around **inputs observable before checking account existence**, or ensure public behavior stays indistinguishable. Systems can still enforce internal per-identifier quotas silently.

A reset request **must never log out or lock out the user**, because anyone can submit a victim's email. Enforce credential changes and session revocation only after a **valid reset token is used to set a new password**.

## 10. Synchronizing Database and Email Queue

Large systems normally send emails via asynchronous workers. This eliminates SMTP latency during the HTTP request while introducing consistency concerns:

~~~mermaid
sequenceDiagram
    actor U as Requester
    participant A as Forgot-password API
    participant D as Database
    participant Q as Mail queue/worker
    U->>A: POST identifier
    A->>A: Check syntax and rate limits
    A->>D: Look up identifier and internal eligibility
    alt Eligible account
        A->>D: Store token digest + expiry + version
        A->>Q: Protected mail send job
    else Ineligible / nonexistent account
        A->>A: Create no reset token for this account
    end
    A-->>U: Same neutral public response
    Q-->>U: Email sent to real inbox if eligible
~~~

This depicts **business flow**, not a guarantee of equal latency across branches. When using queues, remember:

1. **Never write raw tokens into logs/traces** of the API, job queue, or mailer.
2. The raw token must exist briefly to build the email link. If stored in a job/outbox, **protect the payload, encrypt where needed, restrict access, and bound TTL**, keeping only the digest for verification in the database.
3. Bound retries; avoid re-sending the same token for too long or spawning excess active tokens inadvertently.
4. Use a **transactional outbox** or equivalent reliability pattern so the DB does not save a token whose send job was lost. Protect outboxes holding secrets like sensitive credentials.
5. For nonexistent accounts, **never send a reset email** merely to equalize branches; that causes spam, phishing risk, and unintended side effects.
6. Plan how to handle mail-provider failures: the generic public response cannot promise "email sent"; internal metrics and retries must track failures.

If considering dummy (*no-op*) jobs to balance timing, assess whether bots could flood the queue with useless work. Never sacrifice availability solely to mask an unmeasured timing gap.

## 11. Python Example: Forgot Password Without Account-Distinguishing Responses

The example below simulates a system using **in-memory SQLite**. The code:

- Uses `argon2-cffi` to store passwords via a dedicated password KDF.
- Generates reset tokens with a **public selector** and a **secret random verifier**.
- Stores only the **SHA-256 digest of the random verifier**, never storing raw tokens in credential tables.
- Returns the **same message** whether an address has an eligible account or none.
- Stores expiring tokens bound to purpose and `credential_version`.
- Uses a transaction to reset the password, consume the token once, and revoke sessions.

**Demo limitations:** omits HTTP, real SMTP, rate limiters, CSRF protections, full email canonicalization, transactional outboxes, MFA, cache/JWT handling, and advanced password policies. Even with identical responses, **demo code is not verified timing-safe across networks**.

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
    memory_cost=65536,  # 64 MiB; illustrative only, requires benchmarking.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)

db = sqlite3.connect(":memory:", isolation_level=None)
db.row_factory = sqlite3.Row
db.execute("PRAGMA foreign_keys = ON")
db.executescript("""
CREATE TABLE accounts (
    id INTEGER PRIMARY KEY,
    email_key TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    credential_version INTEGER NOT NULL DEFAULT 1,
    auth_version INTEGER NOT NULL DEFAULT 1,
    account_state TEXT NOT NULL DEFAULT 'ACTIVE'
);
CREATE TABLE reset_challenges (
    selector TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES accounts(id),
    purpose TEXT NOT NULL,
    verifier_digest BLOB NOT NULL,
    credential_version INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    consumed_at INTEGER
);
CREATE TABLE sessions (
    token_digest BLOB PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES accounts(id),
    auth_version INTEGER NOT NULL,
    revoked_at INTEGER
);
""")

GENERIC_REQUEST_RESPONSE = (
    "If the information matches, we will send "
    "password reset instructions."
)
MIN_PASSWORD_BYTES = 12  # Demo condition only, not a standard policy.

# Simulated internal mailer: NEVER return outbox or raw token via API.
_demo_mail_outbox = []


def start_password_reset(email_key: str, now: int) -> str:
    # Production: rate limit + validate/canonicalize email BEFORE lookup.
    # Assumes email_key is already a validated canonical identifier.
    account = db.execute(
        """SELECT id, credential_version
           FROM accounts
           WHERE email_key = ? AND account_state = 'ACTIVE'""",
        (email_key,),
    ).fetchone()

    if account is not None:
        selector = secrets.token_urlsafe(12)
        secret_part = secrets.token_urlsafe(32)
        secret_digest = hashlib.sha256(
            secret_part.encode("ascii")
        ).digest()

        db.execute("BEGIN IMMEDIATE")
        try:
            db.execute(
                """INSERT INTO reset_challenges(
                    selector, user_id, purpose, verifier_digest,
                    credential_version, expires_at, consumed_at)
                   VALUES (?, ?, ?, ?, ?, ?, NULL)""",
                (
                    selector, account["id"], "password-reset",
                    secret_digest, account["credential_version"],
                    now + 20 * 60,
                ),
            )
            db.commit()
        except Exception:
            db.rollback()
            raise

        # Only internal mailer receives token; demo sends no real mail.
        _demo_mail_outbox.append(
            (email_key, selector + "." + secret_part)
        )

    # IDENTICAL response on both branches. Never return token or "account_exists".
    return GENERIC_REQUEST_RESPONSE


def parse_reset_token(token: str):
    if not isinstance(token, str) or not token.isascii():
        return None
    selector, separator, secret_part = token.partition(".")
    if (
        separator != "."
        or len(selector) != 16  # token_urlsafe(12)
        or len(secret_part) != 43  # token_urlsafe(32)
    ):
        return None
    return selector, hashlib.sha256(
        secret_part.encode("ascii")
    ).digest()


def complete_password_reset(
    raw_token: str, new_password: str, now: int
) -> bool:
    # Production: rate limit token attempts, check password against policy,
    # blocklist, and input size BEFORE running KDF.
    parsed = parse_reset_token(raw_token)
    if parsed is None or len(new_password.encode("utf-8")) < MIN_PASSWORD_BYTES:
        return False
    selector, submitted_digest = parsed

    challenge = db.execute(
        """SELECT r.user_id, r.purpose, r.verifier_digest,
                  r.credential_version, r.expires_at, r.consumed_at,
                  a.credential_version AS account_credential_version,
                  a.account_state
           FROM reset_challenges AS r
           JOIN accounts AS a ON a.id = r.user_id
           WHERE r.selector = ?""",
        (selector,),
    ).fetchone()
    valid = (
        challenge is not None
        and challenge["purpose"] == "password-reset"
        and challenge["consumed_at"] is None
        and challenge["expires_at"] > now
        and challenge["account_state"] == "ACTIVE"
        and challenge["credential_version"]
            == challenge["account_credential_version"]
        and hmac.compare_digest(
            challenge["verifier_digest"], submitted_digest
        )
    )
    if not valid:
        return False

    # Run CPU/RAM-heavy KDF outside transaction to avoid holding locks long.
    new_hash = hasher.hash(new_password)

    db.execute("BEGIN IMMEDIATE")
    try:
        # Re-check ALL security conditions after Argon2id finishes.
        latest = db.execute(
            """SELECT r.user_id, r.purpose, r.verifier_digest,
                      r.credential_version, r.expires_at, r.consumed_at,
                      a.credential_version AS account_credential_version,
                      a.account_state
               FROM reset_challenges AS r
               JOIN accounts AS a ON a.id = r.user_id
               WHERE r.selector = ?""",
            (selector,),
        ).fetchone()

        still_valid = (
            latest is not None
            and latest["purpose"] == "password-reset"
            and latest["consumed_at"] is None
            and latest["expires_at"] > now
            and latest["account_state"] == "ACTIVE"
            and latest["credential_version"]
                == latest["account_credential_version"]
            and hmac.compare_digest(
                latest["verifier_digest"], submitted_digest
            )
        )
        if not still_valid:
            db.rollback()
            return False

        changed = db.execute(
            """UPDATE accounts
               SET password_hash = ?,
                   credential_version = credential_version + 1,
                   auth_version = auth_version + 1
               WHERE id = ?
                 AND credential_version = ?
                 AND account_state = 'ACTIVE'""",
            (new_hash, latest["user_id"], latest["credential_version"]),
        )
        if changed.rowcount != 1:
            db.rollback()
            return False

        consumed = db.execute(
            """UPDATE reset_challenges SET consumed_at = ?
               WHERE selector = ? AND consumed_at IS NULL
                 AND expires_at > ?""",
            (now, selector, now),
        )
        if consumed.rowcount != 1:
            db.rollback()
            return False

        # Invalidate other challenges for the same account.
        db.execute(
            """UPDATE reset_challenges SET consumed_at = ?
               WHERE user_id = ? AND consumed_at IS NULL""",
            (now, latest["user_id"]),
        )
        db.execute(
            """UPDATE sessions SET revoked_at = ?
               WHERE user_id = ? AND revoked_at IS NULL""",
            (now, latest["user_id"]),
        )
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise


# Simulate valid test-harness data.
now = int(time.time())
old_password = "old-passphrase-demo-only"
new_password = "new-passphrase-demo-only"
db.execute(
    """INSERT INTO accounts(id, email_key, password_hash)
       VALUES (1, ?, ?)""",
    ("learner@example.test", hasher.hash(old_password)),
)

result_existing = start_password_reset("learner@example.test", now)
result_missing = start_password_reset("unknown@example.test", now)
assert result_existing == result_missing == GENERIC_REQUEST_RESPONSE
assert len(_demo_mail_outbox) == 1  # Only internal mailer sees details.

email_for_demo, raw_token = _demo_mail_outbox.pop()
assert email_for_demo == "learner@example.test"
assert complete_password_reset(raw_token, new_password, now + 60)
assert not complete_password_reset(raw_token, new_password, now + 61)

stored_hash = db.execute(
    "SELECT password_hash FROM accounts WHERE id = 1"
).fetchone()["password_hash"]
assert hasher.verify(stored_hash, new_password)
try:
    assert not hasher.verify(stored_hash, old_password)
except VerificationError:
    pass  # Old password no longer matches.

db.close()
~~~

### Why Isn't This Example Automatically "Timing-Safe" Despite Identical Messages?

The existing-account branch creates a token, writes to the DB, and queues a mail job; the missing-account branch does not. A production HTTP endpoint must **evaluate execution timing, rate limits, and queue behavior** to reduce distinguishability. This example demonstrates only the **response contract** and token consumption mechanics; it does not prove side-channel safety over the public Internet.

In production, use a **protected transactional outbox**, mailer, and controlled retries rather than keeping raw reset tokens in a global list like the demo. Protect mail job payloads because they temporarily carry a secret holding reset authority.

### Distinguishing Token Validation Failures from Infrastructure Errors

`complete_password_reset()` returns `False` for invalid, expired, used tokens or ineligible account records. The UI can display **one generic message for unusable tokens** with a path to request a new link, without leaking user state.

Infrastructure/DB or KDF failures must be **monitored separately**, never collapsed into "wrong password" and hiding operational outages. Never log raw tokens, passwords, or table digests as debugging data.

## 12. Why Must a Successful Reset Revoke Old Sessions?

If a user resets their password because they forgot it or suspect compromise, an attacker may already hold a valid **session cookie, access token, or refresh token**. Computing a new Argon2id hash **does not automatically invalidate** previously issued tokens.

Therefore, after a user completes a reset with a valid token:

1. Validate the new password against policy and hash with the current KDF and a **fresh salt**.
2. Replace the password hash and increment `credential_version`/`auth_version` consistently.
3. Consume the reset token; invalidate older recovery tokens for the account.
4. Revoke server-side sessions and refresh tokens / token families within policy scope.
5. For self-contained JWTs, enforce version checks/introspection/denylists or clearly disclose remaining validity until `exp`; merely changing `password_hash` does not invalidate signed JWTs.
6. Send a **security notification** stating the password was reset, without password/token; if the user did not initiate it, direct them to incident response.

**Do not revoke sessions solely upon receiving a reset request** when the requester has not proven control. Strangers could repeatedly enter a victim's email to force logouts, causing **denial of service**.

The example in section 11 bumps `auth_version` and marks sessions revoked inside the transaction. Across multi-node/cache/JWT deployments, verify every API enforces versions/revocation properly; the sample code does not implement that full distributed layer.

## 13. Handling Account State Without Accidentally Unlocking Accounts

Another risk: the reset flow inadvertently flips a **SUSPENDED** account back to **ACTIVE** merely because a token was valid.

**Required rules:**

- Check `account_state` and eligibility before issuing tokens and **re-check upon consumption**.
- Never clear account locks, legal holds, MFA requirements, or fraud checks simply because the password changed.
- If supporting locked accounts, provide a **separate recovery flow** with proper verification steps rather than exposing that status on public forgot-password.
- For **SSO-only** accounts, never create a local password via reset without an explicit identity-transition policy.
- If an email changes, bind tokens to an **email version or challenge version**; tokens sent to an old inbox must not work after the address changes.
- If an account is deleted or restored per data policy, prevent leftover challenges from "resurrecting" unauthorized accounts.

**Proving inbox control** is not sufficient proof to lift every account restriction. Distinguish **setting a new password**, **recovering access**, and **business-level unlocking**.

## 14. Testing Against Account Status Disclosure

An effective test suite compares multiple account categories **controlled by the test team**, never using real third-party emails. Inspect HTTP and server-side side effects, not just the UI.

| Test case | Expected outcome |
| --- | --- |
| Existing, eligible email | Generic public response; link sent solely to authorized mailbox |
| Nonexistent email | **Same response/status/schema**; no reset token issued |
| Email pending verification | Status not exposed on public endpoint |
| Locked / disabled account | Reason not exposed; never auto-unlocked via reset |
| SSO-only account | SSO-only status hidden prior to access verification |
| Email changed | Old token revoked or rejected for email-version mismatch |
| Multiple resends | Spam throttled without signaling "this email has an account" |
| Only existing emails get 429 | **Enumeration bug detected**; fix response/limit policy |
| Systematic timing delta between cohorts | Investigate systematically; use server metrics to locate cause |
| Same text, differing status/headers | **Bug detected**; standardize response per policy |
| Fake or wrong-purpose token | Password not reset, account status hidden |
| Expired token | Rejected; path to request a new link provided |
| Token used twice | At most one credential change executed |
| Two concurrent reset requests | Same token cannot commit two valid credential updates |
| New reset requested while old link exists | Follows cooldown/revocation policy; prevents attacker-induced perpetual lockout |
| SMTP / mail queue outage | Does not promise email arrived; internal retries and alerts work |
| Email scanner fetches link | GET neither consumes token nor alters password |
| Link appears in referrer/logs | **Bug detected**; fix redaction and reset page headers |
| Reset succeeds, try old password | Login with old credential rejected |
| Reset succeeds, use old session/refresh token | Rejected per revocation policy |
| Account locked while KDF is running | Does not commit unauthorized changes or inadvertently unlock |

### How to Measure Timing?

Collect **many samples** per test group under representative load, interleaving request order to avoid skew from caches, CPU frequency, or time-of-day; evaluate p50/p95/p99 given enough samples. Server-side, collect metrics for lookups, queue wait, mail job enqueueing, and total response time. Network jitter can be large; never conclude safety from ten similar timings.

Not every millisecond difference is exploitable, yet large, repeatable deltas correlated with account existence warrant investigation. **Never run bulk account-probing tests against external services without authorization.**

## 15. Common Misconceptions

**"Using one generic UI sentence stops account enumeration."** Not necessarily. HTTP status, JSON fields, headers, redirects, timing, rate limits, and secondary endpoints can still leak.

**"Return 404 for missing accounts to follow REST."** On public forgot-password, returning 404 by existence turns the endpoint into an account lookup oracle. Design a security contract rather than following naive CRUD conventions.

**"Sending SMTP synchronously then returning the same sentence is safe."** Not necessarily. One branch pays mail-sending latency while the other does not, creating a timing gap.

**"Running a dummy Argon2id hash for nonexistent emails makes it constant-time."** Wrong. Forgot-password does not verify passwords; dummy KDFs add DoS risk without eliminating all other differences.

**"Adding a random delay stops status probing."** Wrong. Jitter does not remove systematic deltas once enough samples are collected.

**"Only existing accounts need rate limiting."** Dangerous: throttling differences expose accounts; design both abuse controls and indistinguishability.

**"Every reset request should wipe all sessions to be safe."** Wrong. Strangers could force-log out victims endlessly. Revoke sessions per policy **after a valid reset token is consumed**.

**"SHA-256 works for passwords since it works for tokens."** Wrong. High-entropy CSPRNG tokens and human-chosen passwords have different guessing models. Passwords require Argon2id/bcrypt/scrypt/PBKDF2.

**"Accept expired tokens if the email is legitimate."** Wrong. The server must enforce TTL, purpose, single-use status, and account eligibility.

**"Only one user is resetting, so checking `used=false` then updating later is fine."** Wrong under concurrency; tokens must be consumed atomically to prevent replays and races.

**"Anyone opening a reset link is automatically logged in with full access."** Not by default. Resetting a password and issuing sessions/MFA are separate security decisions.

**"Password reset should automatically unlock suspended accounts."** No. Password reset does not override business account state unless a separate verified recovery workflow allows it.

## 16. Implementation Checklist Against Status Disclosure

- [ ] Identify all account states **not to disclose** on the public reset form.
- [ ] Use the exact same status/body/headers/redirect contract for requests with and without eligible accounts.
- [ ] Never return DB-derived fields like `account_exists`, `email_sent`, `is_locked`, or `sso_only`.
- [ ] Evaluate timing and side-channels across lookup, email sending, caches, CAPTCHAs, and rate limits.
- [ ] Avoid synchronous SMTP in public requests if it introduces sensitive latency deltas; use controlled queues where suitable.
- [ ] Apply IP/network/identifier rate limits without turning 429s into account enumeration signals.
- [ ] Enforce resend cooldowns, mail quotas, and reset-bombing defenses without locking out users indefinitely.
- [ ] Generate high-entropy reset tokens via CSPRNG; store digest/selector and metadata, never plaintext tokens in DB.
- [ ] Bind tokens to account, purpose, expiry, credential version, and email version if applicable.
- [ ] Deliver tokens only to valid recovery addresses; never return raw tokens in HTTP responses or logs.
- [ ] Prevent token leaks via URL logs, referrers, third-party trackers, analytics, and redirects.
- [ ] GET only renders the page; intentional POST updates the password and consumes the token.
- [ ] Verify TTL, consumed status, and account eligibility when using tokens; re-check inside the transaction before commit.
- [ ] Hash new passwords with Argon2id or an approved KDF with a fresh salt and benchmarked cost.
- [ ] Consume tokens atomically, increment credential/auth version, and revoke old sessions/refresh tokens per policy.
- [ ] Never let password reset accidentally unlock suspended accounts or create passwords for SSO-only accounts.
- [ ] Monitor SMTP/outbox, secure job payloads, bound retries, and clean up expired challenges.
- [ ] Automate tests for real/fake/special-state accounts, timing, replay, concurrency, and stale tokens.

## 17. Self-Check Questions

1. **Why should forgot-password not return "Email not registered"?** Because outsiders could use the endpoint to build a list of real accounts.
2. **Is identical message text enough to prevent enumeration?** No; status codes, body schemas, headers, redirects, timing, throttling, and secondary paths also matter.
3. **Does `202 Accepted` mean an email was definitely sent?** No; in this design it only states the request was accepted for policy-compliant processing.
4. **Can reset tokens be stored as SHA-256 digests even though passwords should not?** Yes, when the token is randomly generated with high CSPRNG entropy; human passwords require dedicated password KDFs.
5. **Why shouldn't forgot-password run a dummy Argon2id hash for every nonexistent email?** Because reset requests do not verify passwords; dummy KDFs add CPU/RAM DoS exposure without solving all timing leaks.
6. **What is wrong if only existing emails receive 429 after five requests?** It becomes an oracle distinguishing whether an account exists.
7. **Should an unauthenticated reset request log out all sessions on the account?** No; that creates a DoS vector. Revoke sessions after an authorized reset completes per policy.
8. **Why separate the reset page GET from the confirming POST?** So email link scanners do not automatically consume tokens or mutate credentials.
9. **What must happen after a password reset succeeds?** Hash the new password with a salted, costed KDF, consume the token, invalidate old challenges, revoke sessions/refresh tokens, and send an appropriate security notice.
10. **If an account is suspended, should a reset token reactivate it automatically?** No, unless a separate authorized and fully verified recovery workflow dictates it.
11. **Why must token state and credential version be re-checked inside the transaction?** To prevent races with another reset or state change occurring while computing the password KDF.

**Key takeaway:** In a **password reset** flow, **avoiding account status disclosure** requires neutral public responses **plus** control over side channels such as timing, 429s, headers, redirects, and emails. Only someone holding a **random, valid, unused, properly scoped reset token** may change credentials. New passwords must be stored using a **password KDF with an appropriate salt and work factor**, while reset tokens and old sessions must be revoked per policy.
