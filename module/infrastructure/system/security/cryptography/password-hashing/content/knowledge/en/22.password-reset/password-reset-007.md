# Password Reset Notifications

## 1. Why Are Reset Notifications Part of Security?

**Password reset notifications** are the messages a system provides to users during the **forgot password / password reset** workflow: the acknowledgement when receiving a request, instructions delivered via a registered recovery channel, and alerts when credentials actually change. Each message must reflect the **exact true state**, reach the **right recipient**, avoid exposing identity or secrets, and never become a tool for spam or phishing.

Within the **Password Reset** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the overall goal is understanding how to store and verify passwords safely against offline guessing, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, using salts, tuning computational cost, upgrading hashes, and securing login flows. Reset notifications connect account recovery to those principles: once a reset succeeds, the system must **create a secure new password hash**, while the user needs clear information to recognize legitimate actions or signs of account takeover.

For example, a user enters an email into the "Forgot Password" page. If the API immediately replies "No account exists for this email," third parties can use the form to **enumerate accounts**. If a reset email contains a temporary password or hash, anyone with access to the mailbox or mail-sending logs can obtain the secret. If the system sends "Your password has been changed" the moment it *issues the link*, the notification is **factually false**, causes panic, and corrupts audit fidelity.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **request receipt confirmation**, **emails containing a reset link**, and **alerts after a successful password change**.
2. Write neutral messages that prevent **account enumeration**, without revealing whether an account exists.
3. Identify what data can and **must never** be placed in emails, SMS, push notifications, logs, or analytics.
4. Design reset links, delivery channels, and message content to resist phishing, abuse, and token leakage.
5. Synchronize reset state with notification queues, retries, audits, and password-hash update events.
6. Build tests for success, failure, expiration, token reuse, email change, and delivery outages.

> **Principle:** a reset request **does not mean the password has changed**. Emit "your password has been changed" notices only after the credential update commits; never send plaintext passwords, password hashes, or OTP/recovery keys inside notifications.

## 2. Three Moments That Must Be Clearly Distinguished

A reset workflow typically involves at least three message types with distinct semantics and access controls.

| Moment | Recipient | Claims permitted | Claims prohibited |
| --- | --- | --- | --- |
| **A. Request received** | Person using the web/app form | "If a matching account exists, instructions will be sent via the registered channel" | "This email has an account," "Successfully delivered to inbox" when unknown |
| **B. Reset instructions** | **Verified** recovery channel bound to the account | "A password reset was requested"; official action and expiration window | "Your password has changed," temporary passwords, exposing tokens to third parties |
| **C. Post-reset alert** | Security contact channel per policy | "Your account password was changed at..." | Re-sending the reset link or providing the new password |

Notice A can be shown publicly without knowing whether an account exists. B is a **task-carrying message**: it may carry a one-time link with a **high-privilege recovery token**. C is a **security event notification**: it **does not** need and **must never** contain a reset token or password.

For accounts using MFA, SSO, passkeys, or custom recovery policies, "forgot password" may not apply or may require additional verification. Even then, the rules of accurate messaging, zero account disclosure, and omitting unnecessary secrets still hold.

### 2.1. Reset Lifecycle Diagram and Notification Emission Points

```mermaid
flowchart TD
    A["User opens Forgot Password"] --> B["Submit identifier over HTTPS"]
    B --> C["Rate limit and policy check"]
    C --> D["Generic response to user"]
    C --> E{"Eligible account exists?"}
    E -- "No" --> F["Do not create token; controlled audit"]
    E -- "Yes" --> G["Generate CSPRNG token, store digest + TTL"]
    G --> H["Write email send job to outbox"]
    H --> I["Mail service sends reset instructions"]
    I --> J["User opens official page"]
    J --> K["Verify token and policy"]
    K --> L{"Token valid/unused/unexpired?"}
    L -- "No" --> M["Safe error message, allow new request"]
    L -- "Yes" --> N["User enters new password"]
    N --> O["Hash with current KDF + fresh salt"]
    O --> P["Commit new hash, mark token used, handle sessions"]
    P --> Q["Outbox: reset succeeded alert"]
    Q --> R["Send notification without secrets"]
```

The diagram illustrates the main flow and does not replace detailed rules for MFA, device verification, session revocation, or concurrent transactions. **The generic response at D does not depend on whether E is Yes or No**, avoiding account existence disclosure via content.

## 3. Notification A: Public Response Preventing Account Enumeration

The "Forgot Password" form typically lets an **unauthenticated** caller submit an email or username. Anyone can submit any identifier, so the public response must never become an account lookup API.

**Recommended template:**

```text
If the information you entered matches an eligible account,
we will send password reset instructions via your registered channel.

Please check your inbox and spam folder. If you do not receive it,
you can try again later or use our official support channel.
```

**Templates to avoid:**

```text
"This email does not exist."
"Email is registered. Sending link!"
"Account is locked due to too many failed logins."
"Email sent successfully to a***@example.com."
```

Those messages can reveal **account existence, account status, or contact channel details**, unless the user is already authenticated and authorized to see them. Partial masking of emails is not reliably safe: length, domain, or initial characters can help deduce identity.

### 3.1. Identical Text Does Not Equal Identical Timing

The "identifier exists" and "does not exist" branches can still differ in timing if:

- One branch generates a token and **sends email synchronously**, while the other returns immediately.
- One branch queries multiple tables / checks account status, while the other skips them.
- One branch returns SMTP errors directly to the client, while the other never invokes SMTP.

Reduce enumeration risk with an **identical response contract**, offloading email delivery to an asynchronous queue, never exposing delivery status through the public API, and testing latency distributions under your threat model. Do not claim the entire endpoint is strictly *constant-time*; DBs, caches, networks, and system load always vary. Jitter or fixed `sleep` **is not a substitute** for a sound processing flow.

### 3.2. When Someone Requests Repeatedly

Adversaries can abuse the form to spam someone else's inbox. Implement:

- **Rate limiting** across network signals, keyed-HMAC pseudonymized identifiers where appropriate, session/challenges, and anomalous behavior.
- **Cooldown/debounce** for re-sending instructions; avoid emitting dozens of identical emails in a short span.
- Caps on active tokens per account and clear policies on whether a new token invalidates older ones.
- Risk-based CAPTCHA or friction without unfairly blocking legitimate users.
- Keep **public responses identical** during cooldowns, per-account throttling, or nonexistent accounts; policy may use a generic throttle response when protecting infrastructure, without turning it into an account-existence signal.

Never lock an account or invalidate valid login sessions **solely because someone requested a reset**. An attacker could intentionally flood requests to cause denial of service for a victim. Reset request handling must stay independent of account lockouts and session state.

## 4. Notification B: Email or Channel Carrying Reset Instructions

This is a **sensitive task-delegating message**. A reset link carrying a valid token usually lets whoever possesses it set a new password, so treat it as **a temporary credential**.

### 4.1. Structuring Clear, Phishing-Resistant Messages

A well-designed email should include:

| Component | Recommendation | Rationale |
| --- | --- | --- |
| Sender | Official sender address/domain managed by the organization | Recipients can recognize the source; still configure email authentication |
| Subject | `Password reset request` | Clear purpose without causing panic |
| Opening | "We received a request to reset your password..." | Does not claim a change has already happened |
| Primary action | HTTPS link pointing to the **exact trusted origin** | Prevents redirects to spoofed sites |
| Validity | "This link is single-use and expires in ..." | Sets accurate expectations matching server TTL |
| Not you? | "You may ignore this email; no reply needed" | Avoids pressuring victims into self-locking accounts |
| Support | Guide users to open the official app/site themselves for help | Avoids forcing users to call unverified numbers |
| Footer | Non-sensitive product metadata | Helps distinguish genuine system messages |

**Sample instruction email using a placeholder domain for the lesson:**

```text
Subject: Password reset request

We received a request to reset the password for your account.

To continue, open the password reset link on the official
service domain. This link is valid for one-time use only and expires
according to the window stated in this notice.

[Unique HTTPS link generated for your request]

If you did not request a password reset, you can ignore this email.
Your password has not changed simply because of this request.

For assistance, open our official application or website directly.
```

In real messages, the bracketed line is replaced with the **secure reset link**. Never send users literal `<token>` placeholders or present examples they might mistake for real codes. Emails may include `text/plain` and HTML parts; in HTML, ensure the visible link text and target destination belong to the **same official domain**, avoiding trusted-looking buttons leading elsewhere.

### 4.2. What Properties Must a Reset Token Have?

A secure reset flow must never reuse the current password, password hash, persistent OTP, or predictable account identifier as the reset token. The token should:

1. Be generated by a **CSPRNG** with high entropy; for example, **32 random bytes** is an illustrative option with a vast search space.
2. Carry a **short server-enforced expiration**; 15–30 minutes is an illustrative range to choose based on policy and mail delivery latency—no single TTL fits every app.
3. Be **single-use** and bound to the right account, `password_reset` purpose, state, and required policies.
4. Store only the **token digest/HMAC** on the server (with TTL, account ID, status); avoid storing raw tokens or writing them to audits/logs.
5. Be **consumed atomically** when reset succeeds, defending against concurrent requests using the same token.
6. Be invalidated per policy upon reset completion, new reset requests, elevated risk, or account status changes.

Because the token has high entropy, storing a SHA-256 digest of the random token is a common lookup pattern; HMAC with a server secret adds an extra barrier if needed, yet must not be confused with password hashing: **low-entropy user passwords require costed Argon2id/scrypt/bcrypt/PBKDF2; 256-bit random tokens do not need heavy password KDFs to stop guessing**.

Never Base64-encode a token and assume it is encrypted. **Base64URL is solely a URL-safe representation**; security comes from entropy, TTL, TLS, digest storage, one-time verification, and leak prevention.

### 4.3. HTTPS Links and Token Leakage Risks

When a reset link embeds the token in a URL, the token can accidentally surface in reverse proxy logs, browser history, analytics tools, referrers, screenshots, email trackers, or link scanners. Ensure you:

- Build URLs from a **configured server-side canonical origin**, never taking arbitrary hostnames from `Host`, `X-Forwarded-Host`, or requester-supplied `redirect` parameters; prevent *host header poisoning* and *open redirects*.
- Enforce HTTPS; never transmit tokens over HTTP or third-party endpoints.
- On the reset page: set a strict **`Referrer-Policy`** (normally `no-referrer`), strip non-essential analytics/third-party scripts/assets, and never include the token in telemetry.
- **Redact tokens from access logs**, application logs, error trackers, and traces; protect the mail pipeline, queues/DLQs, and backups as well.
- Ensure link previews / email security scanners hitting GET **do not consume the token**; password change must be an intentional valid POST submission verified server-side.
- Never put new passwords, OTPs, or sensitive account data in URLs, including query strings.

A design may use a GET landing page to render the form and mark the token used only after a successful POST. Still, **protecting GET alone is not enough**: verify TTL, purpose, contextual token/CSRF defenses, account state, concurrent transactions, and replay prevention.

### 4.4. Email Is Not Absolute Proof of Identity

Email is a common recovery channel yet can suffer unauthorized access, auto-forwarding, or exposure on shared devices. SPF, DKIM, and DMARC help reduce sender spoofing **when properly configured and enforced**, yet do not make every email fully trustworthy or prevent all phishing.

For sensitive accounts, consider adding **independent verification factors** or stronger recovery policies. Never assume reading a reset email suffices to bypass all protections when your threat model demands higher assurance.

## 5. Notification C: Password Has Actually Changed

The **post-reset security notification** should be created **after the password-change transaction commits**. This alerts the user to recognize unauthorized changes and reach support if they did not act.

### 5.1. Recommended Content

```text
Subject: Your account password has been changed

Your account password was successfully reset.
Time: [exact timestamp with timezone]

If you made this change, no further action is needed.

If you did not do this, open the official application or website
to secure your account, review active login sessions,
and contact the service's security support channel.

For your security, this notice does not contain your new password
or any password reset links with tokens.
```

Notifications may include device name / login region at a level **helpful without overreaching**; IP/geolocation data can be inaccurate due to VPNs, proxies, or mobile networks. Avoid exposing full IP addresses, precise locations, or secondary emails merely to "add detail."

### 5.2. Which Channel Should Receive It?

Prefer the **verified contact channel bound to the account prior to the reset** per policy. If the system allows changing email/phone alongside resets, enforce a separate secure workflow for contact changes; never allow whoever controls one reset link to automatically **redirect security alerts** without independent controls.

For accounts with multiple independent verified channels, consider alerting a **secondary channel** to reduce reliance on a potentially compromised mailbox. Weigh security, privacy, and reliability per channel; broadcasting broadly to unverified numbers/emails risks identity leaks or spam.

### 5.3. Relationship to Sessions and Tokens After Reset

Reset policy must specify whether **active sessions/refresh tokens are revoked** and re-login is forced across devices. For many apps, revoking active sessions is an important safeguard after account recovery. If revoked, the notice can say "You may need to sign in again on your devices."

Never claim "Signed out of all devices" unless revocation across all relevant session stores has genuinely occurred. Likewise, resetting a password does not necessarily invalidate all **passkeys, OAuth tokens, or trusted devices**; describe accurately according to each mechanism's policy and true state.

## 6. When Should Nothing Be Sent or Displayed?

Deciding **not to send a notification** must also be explicitly designed ahead of time.

| Situation | Displayed response | Internal event / delivery channel |
| --- | --- | --- |
| Identifier matches no account | Same neutral message | Do not create token for nonexistent identifier; controlled audit |
| Account exists, eligible | Same neutral message | Create token and send instructions to verified channel |
| Rate-limited by recent cooldown | Do not disclose account status | Suppress or coalesce notices per policy |
| Email provider temporarily failing | Do not promise the email arrived | Durable outbox and retry/alert; never log raw link |
| Reset token expired | "Link is invalid or has expired" | Allow new request; never leak account via URL |
| Token already used | Similar rejection response | Do not reissue token or change password again |
| Reset succeeded | Success page after DB commit | Send reset-completed alert, audit, and handle sessions |
| Reset failed before commit | Safe error / retry page | **Do not** send "password changed" alert |
| Signs of mailbox compromise | Enforce high-risk policy | May require independent recovery channel and verified support |

If email lags, the user may receive an already-expired link. The landing page should respond clearly and support requesting a new link, **never extending TTL** based on delivery arrival time since that makes security policy unpredictable.

An application only knows a message was **accepted for processing** by the mail provider, not that the user actually received or read it. Thus distinguish `queued`, `attempted`, `accepted_by_provider`, `delivery_failed`, and `delivered` (if provider-confirmed), noting `read` (unreliable and privacy-invasive).

## 7. Notification Payload Design: Allowlists and Access Control

Each notification type needs its **own schema**—never reuse one big JSON object holding all reset data and "hope the template doesn't print everything."

| Field | Reset-link email | Post-password-change alert | Audit event |
| --- | --- | --- | --- |
| Internal account reference | Routing within system only | Routing only | Permitted per access policy |
| Destination email/phone | Yes, to pass to trusted provider | Yes, per policy | Avoid raw if unnecessary |
| Reset URL containing token | **Yes, strictly inside protected send payload** | **No** | **Never** |
| Token digest / DB ID | Unnecessary | No | Opaque reference only when truly needed |
| New or old password | **No** | **No** | **No** |
| Password hash (PHC/bcrypt) | **No** | **No** | **No** |
| Challenge expiry | Yes, if copy states deadline | Unnecessary | Safe metadata form if needed |
| Password change timestamp | Not yet changed | **Yes, post-commit** | Yes |
| Session revocation outcome | No | State only accurate status | May emit dedicated event |
| Correlation/event ID | Non-secret ID usable | Non-secret ID usable | **Yes** for tracing |

**Never share one logging template for both mail payloads and audit records.** Reset links must travel inside tightly controlled mail payloads without spilling into **logs, APMs, traces, broadly readable DLQs, analytics systems**, or customer support APIs.

### 7.1. Avoiding Requester-Controlled Content Injection

Never trust display names, company names, query parameters, `Host` headers, `redirect`, User-Agent, or "custom messages" supplied by the reset requester. Injecting such text directly into emails lets attackers turn official notices into carriers for phishing links, HTML injection, or log injection.

- Insert only **allowlisted** fields, enforce size bounds, and escape properly for HTML/text contexts.
- Use a **server-configured reset origin**; never build links from client input.
- Never add buttons or links outside the official domain supplied by callers.
- For HTML emails, provide a **plain-text alternative**, appropriate language, and avoid unnecessary tracking images.
- Template ID and version must be server-selected; never accept arbitrary HTML templates from public requests.

## 8. Python Example: Separating Reset Mail, Security Notice, and Audit Metadata

This example illustrates **data boundaries** and random token generation, not a complete reset system. It does not connect to a real mail provider or database, run a KDF, or manage sessions; those must use production libraries, transactions, and security policies.

```python
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from urllib.parse import urlencode

# Sample domain only. Production must use a trusted configured HTTPS origin.
RESET_ORIGIN = "https://accounts.example.invalid"
RESET_TTL = timedelta(minutes=20)  # Illustrative parameter; finalize by policy.


@dataclass(repr=False)
class ResetInstruction:
    """Sensitive payload: passes strictly through an authorized mail sender."""
    recipient: str = field(repr=False)
    subject: str = "Password reset request"
    reset_url: str = field(default="", repr=False)
    expires_at: datetime | None = None


@dataclass(frozen=True)
class ResetChallengeRecord:
    """Metadata stored in DB; MUST NOT contain raw token or email."""
    account_id: str
    token_digest: bytes
    expires_at: datetime
    purpose: str = "password_reset"


def issue_reset_challenge(account_id: str, recipient: str):
    # Must be called only after checking eligibility/cooldown and verified channel.
    raw_token = secrets.token_urlsafe(32)  # 32 random bytes, URL-safe format.
    token_digest = hashlib.sha256(raw_token.encode("ascii")).digest()
    expiry = datetime.now(timezone.utc) + RESET_TTL

    record = ResetChallengeRecord(account_id, token_digest, expiry)
    reset_url = RESET_ORIGIN + "/reset?" + urlencode({"token": raw_token})
    email = ResetInstruction(
        recipient=recipient,
        reset_url=reset_url,
        expires_at=expiry,
    )
    # raw_token/reset_url enter only the secret mail payload.
    # DB stores digest/TTL/metadata, NEVER raw_token.
    return record, email


def make_reset_completed_notice(occurred_at: datetime) -> dict:
    """Notice content after the new password hash has committed."""
    return {
        "template": "password-reset-completed-v1",
        "subject": "Your account password has been changed",
        "changed_at_utc": occurred_at.astimezone(timezone.utc).isoformat(),
        "has_reset_token": False,
    }


def make_audit_event(event_type: str, flow_id: str) -> dict:
    # Never accept URL/email data from outgoing mail payloads.
    allowed = {
        "auth.reset.instructions.queued",
        "auth.reset.password.changed",
        "auth.reset.notice.queued",
    }
    if event_type not in allowed:
        raise ValueError("Invalid event type")
    return {
        "event_type": event_type,
        "flow_id": flow_id,
        "occurred_at": datetime.now(timezone.utc).isoformat(),
    }
```

In production, persist the **record inside a transaction** bound to the account, schedule delivery through a secret-aware outbox, and **verify tokens** using digests/HMAC per policy. Never serialize `ResetInstruction` straight into broadly readable logs; `repr=False` only lowers accidental print risk and **is not a full security control**. When reset URLs sit in a queue, that queue becomes a temporary credential store requiring strict encryption, access controls, and bounded TTLs.

### 8.1. Verifying That Completion Emails Contain No Token

```python
from datetime import datetime, timezone

record, instruction = issue_reset_challenge(
    "demo-account-01",
    "demo@example.invalid",  # Placeholder address; sends no real email.
)

assert len(record.token_digest) == 32
assert record.purpose == "password_reset"
assert instruction.reset_url.startswith(RESET_ORIGIN + "/reset?")

completed = make_reset_completed_notice(datetime.now(timezone.utc))
assert completed["has_reset_token"] is False
assert "reset_url" not in completed
assert "token" not in completed

audit = make_audit_event("auth.reset.notice.queued", "demo-flow-id")
assert "reset_url" not in audit
assert "password" not in audit
```

These are **sample structural checks**, not complete security tests. Add tests verifying reset links never appear in HTTP access logs, error trackers, analytics, outbox debug dumps, retry/DLQ stores, or unauthorized email previews.

### 8.2. Tokens Are Verified Inside a Transaction, Not Just a Single `if` Statement

A verification/transaction workflow in pseudocode:

```text
POST /reset/complete
  candidate_token = input token
  new_password = input password

  validate input size and policy
  digest = SHA256(candidate_token)
  begin transaction
    find challenge by digest and purpose=password_reset
    lock challenge row / use atomic conditional update
    if not found, expired, used, revoked, or account ineligible:
        rollback; return generic invalid/expired response

    password_hash = Argon2id(new_password, fresh_salt, approved_cost)
    update account password_hash
    mark challenge consumed and revoke conflicting reset tokens
    record session revocation intent according to policy
    append audit and "reset completed" notification intent to outbox
  commit

  show success only after commit
  deliver security notice asynchronously without reset token
```

**Never compute the new hash using direct SHA-256 of the password.** For user-chosen passwords, use an approved password KDF such as Argon2id (or bcrypt, scrypt, PBKDF2 per constraints), a fresh per-password salt, and benchmarked cost. Updating the password, consuming the token, and recording the alert intent must be coordinated **atomically or with failure recovery** to avoid "changed password yet reusable token" states.

Never treat `notification sent` time as proof the token was consumed; actual security state lives in the **database and the credential-change transaction**.

## 9. Reliable Notification Delivery Pipeline

With email/SMS/push, calling `send()` does not prove the user received the content. Delivery systems can timeout, deliver duplicates, lag, or accept messages without reaching the inbox.

### 9.1. Outbox, Retries, and Idempotency

```mermaid
flowchart LR
    A["Reset service"] --> B["DB transaction/outbox"]
    B --> C["Notification worker"]
    C --> D["Email/SMS provider"]
    C --> E["Retry, backoff, deadline"]
    E --> C
    C --> F["Audit sanitized send status"]
    D --> G["Recipient inbox/device"]
```

Principles:

1. **Outbox/queue** durably records *intent to send* under approved guarantees; reset completion alerts should be created alongside or synchronously with the credential-change transaction.
2. Each notification carries a unique **ID / idempotency key**; on provider timeouts or lost ACKs, retries can duplicate delivery—never assume exactly-once.
3. Retries use **backoff**, max attempts, deadlines, and controlled dead-letter handling; never retry indefinitely inside web request handlers.
4. Message B holds sensitive reset links, so outbox/queue/DLQ stores must enforce least-privilege access, encryption, and **TTLs no longer than necessary**. Avoid copying full payloads to logs.
5. If a link **expires before the mail is sent**, the worker should check status and either drop sending or regenerate under approved workflows; **never automatically extend the old token's TTL**.
6. Post-reset alert C holds no token; duplicate delivery is safer than leaking reset links, yet still annoys users and triggers support tickets—deduplicate it.

### 9.2. Provider Accepted Differs from Delivered

| Status | Correct interpretation |
| --- | --- |
| `queued` | Send job persisted to queue/outbox |
| `attempted` | Worker invoked the provider |
| `accepted_by_provider` | Provider accepted the request; **does not guarantee inbox delivery** |
| `delivery_failed` | Provider reported an error or retries exhausted |
| `delivered` (when provider supplies proof) | Signal indicating delivery to destination per provider capability; **does not prove user read it** |

Never represent `accepted_by_provider` as "email definitely arrived" in the UI. Open-tracking pixels and read receipts are unreliable and introduce privacy concerns; reset notices do not need open tracking unless justified and evaluated.

### 9.3. Alerting on Pipeline Anomalies

Track queueing failures, latency from request to provider, email bounces, retry counts, backlogs, message age, tokens expiring prior to delivery, and `reset completed` events lacking matching notice intents. Restrict dashboards: aggregate metrics suffice for operations; recipient details and tokens must not appear on shared dashboards.

## 10. Notifications, Auditing, and Abuse Prevention

Security audits must reflect **exactly what happened** without duplicating reset links.

| Suggested audit event | Meaning | Stored fields |
| --- | --- | --- |
| `auth.reset.request.accepted` | API accepted form submission; **does not mean account exists** | Flow ID, timestamp, policy decision |
| `auth.reset.instructions.queued` | Intent to send instructions for an eligible account | Opaque account ref, notification ID, no URL |
| `auth.reset.instructions.provider_accepted` | Provider accepted the send request | Controlled provider message ref, status |
| `auth.reset.token.rejected` | Invalid/expired/reused token | Internal enum reason, no raw token |
| `auth.reset.password.changed` | New password hash committed | Account ref, flow ID, policy/algorithm version |
| `auth.reset.sessions.revoked` | Sessions revoked per policy | Outcome and count/index, no session tokens |
| `auth.reset.notice.queued` | Intent to send post-reset alert | Notification ID, channel, template version |
| `auth.reset.delivery_failed` | Send failed after retries or per policy | Notification type, error category, no secret payload |

To detect abuse, combine:

- Reset request counts by **keyed-HMAC pseudonymized identifier** when appropriate, trusted-proxy network source, and device/flow.
- Ratio of requests to completed resets; note that **many requests do not prove account compromise**.
- Bounce rates, expired links, rejected tokens, and resend counts.
- Disproportionate requests from one source across many identifiers: signs of *spraying* or targeted spam.
- Potential DB/email-provider leaks and anomalous access to mail/queue/outbox infrastructure.

**Never log:** old/new passwords, Argon2id PHCs, bcrypt/PBKDF2 verifiers, reset tokens/digests unless necessary, OTPs, cookies, `Authorization` headers, full request/response bodies, or raw email payloads. Events holding account/recipient references remain linkable personal data requiring proper access controls and retention.

### 10.1. Two Attack Types to Distinguish

**Online abuse:** bots hitting the reset form to spam, enumerate accounts, or probe tokens via API. Rate limits, anti-bot checks, TTL/token entropy, neutral messaging, and auditing defend against this.

**Offline guessing:** if the password-hash DB is copied, an attacker guesses passwords on their own hardware **without generating a single reset request**. Therefore reset notifications **never replace** Argon2id/bcrypt/scrypt/PBKDF2 with proper costs, unique salts, and DB/backup protection.

## 11. Comparing Email, SMS, Push, and In-App Notifications

| Channel | Strengths | Limitations / risks | Appropriate use |
| --- | --- | --- | --- |
| Verified email | Ubiquitous, carries links cleanly | Mailbox compromise, forwarding, phishing, link scanners, latency | Reset instructions and change alerts per policy |
| SMS | Reaches verified phone number easily | SIM swap, number porting, interception, reliability/cost | Use only where policy allows; minimize sensitive data |
| Push to trusted device | Can alert outside the mailbox | Lost/compromised device, push payload visible on lock screen | Short alert; open official app to view details |
| In-app post-auth | Displays safe status and reasonable details | Useless while the user is locked out | Security history, prompts to review sessions |
| Manual support | Handles lost recovery channels | Social engineering, difficult identity verification | Dedicated workflow with strict risk controls and audit |

**SMS is not inherently a strong recovery factor**: SIM swapping, number recycling, and shared devices must be weighed. For high-assurance systems, channel selection depends on applicable standards and threat models.

### 11.1. Push Notifications on Lock Screens

Push alerts can be read while a device is locked or captured in OS notification mirrors. Limit copy to "Security activity on your account" or "Your password was changed," avoiding full emails, exact locations, OTPs, or tokens. Tapping opens the official screen inside the app and requires extra authentication if needed to view details.

## 12. Edge Cases Often Overlooked

### 12.1. Rapid Repeated Reset Requests

If a user clicks "Resend" three times, they may receive three emails and not know which link works. Policy should define cleanly:

- Either a single active reset token at a time, **or** a few concurrent tokens consumed/invalidated consistently.
- Cooldowns/resend limits with clear explanatory text.
- Emails can arrive out of order; when opening an old link, the UI should show an **expired/no-longer-valid error** and offer a fresh request.
- Consumed tokens **must never revive** when emails retry or workers redeliver messages.

### 12.2. Email Arriving After Password Already Changed

A reset-link email can be delayed by providers. Once a reset succeeds or the token is revoked, that link must **carry no remaining authority**. Delayed delivery must not extend server-side expiration. If a user receives both an old instruction email and a change alert, wording must be clear enough that they do not mistake it for "password changed a second time."

### 12.3. Contact Email Recently Changed

If an attacker hijacks a session and changes the email before triggering a reset, sending alerts only to the new address hides the takeover from the owner. Enforce a **separate contact-change workflow**, verify the new channel, consider alerting the prior still-trusted channel, and apply delays or extra verification in high-risk cases.

**Do not** keep emailing an outdated address no longer belonging to the user if records are stale; base choices on verification status, privacy rules, and retention policy.

### 12.4. SSO / Passwordless Accounts

Accounts authenticating strictly via an identity provider or passkeys may have **no local password to reset**. Recovery forms must avoid disclosing authentication methods to unauthenticated callers. Verified users can be directed to their IdP/method recovery path; never silently create a local password merely because a public reset request arrived.

### 12.5. Support Tickets and Forwarded Emails

A reset link forwarded to support chat, issue trackers, or mailing lists becomes a credential readable by many people. Support staff must never ask customers to **forward reset URLs, OTPs, passwords, or session tokens** to troubleshoot issues. Support must verify identity via dedicated workflows rather than logging in as users with recovery tokens.

## 13. End-to-End Testing and Safety Criteria

| Scenario | Expected UI / email | Security invariant to verify |
| --- | --- | --- |
| Existing, eligible identifier | Generic UI, instruction email | Token sent strictly to verified channel |
| Nonexistent identifier | **Same generic UI** | No token created; API does not disclose account list |
| Request hit by cooldown | UI hides account status | No spam and no unbounded token creation |
| Invalid/expired token | Reports link invalid, offers new request | Hash unchanged and no "password changed" alert |
| Link fetched via GET by scanner | Safe display/check | Token not consumed and password unchanged |
| Reused token post-reset | Reports invalid | Password hash changed only on first valid request |
| Two concurrent POSTs with same token | One transaction completes per policy | Blocks double-use via atomic single consume |
| New password fails policy | Prompts re-entry | Token not consumed if policy/transaction fails |
| Reset succeeded | Success UI, post-commit alert | New KDF+salt hash, token used/revoked, session policy applied |
| DB transaction failed | Safe generic error | **No** false `reset completed` emitted |
| Email provider failed | UI does not promise delivery | Retry/alert/outbox works, sensitive links not logged |
| Mail arrives late or out of order | UI matches current state on open | Token TTL never auto-extended |
| HTML email contains third-party link | Blocked in templates | Reset URL uses trusted origin only |
| Adversary-supplied `Host` header | Does not affect reset link | No host header poisoning |
| Unexpected read on queue/DLQ/traces | Zero secrets in audit/trace | Outbox storing URLs has dedicated access controls |
| User changes email + resets close together | Alerts follow verified-channel policy | Event not silently hidden from trusted security channel |

### 13.1. Testing Zero Auxiliary Token Leakage

In a test environment using synthetic data, trace the full chain: web gateway → reset service → DB → outbox → worker → provider sandbox → audit/trace/error tracker. Check whether **raw tokens, reset URLs, passwords, or PHC hashes** ever appear in access logs, metric tags, analytics events, or exception messages. Exercise error and retry branches too, since many leaks occur only on provider timeouts or debug logging.

Avoid testing against real user mailboxes or sending bulk disruptive mail. For load/abuse testing, use authorized sandboxes/recipients and safe rate limits.

### 13.2. Post-Transaction Semantic Assertions

After a successful reset request, assert:

```text
password_hash_updated             == true
reset_token_can_be_reused          == false
reset_completion_intent_persisted  == true
plaintext_password_in_audit        == false
reset_token_in_completion_notice   == false
```

In asynchronous notification pipelines, `reset_completion_intent_persisted` differs from "email received." Tests should use **timeouts and retry assertions** rather than failing if mail is not instantaneous.

## 14. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Requesting a reset means the password already changed." | A request only starts the flow; reset succeeds only after commit. |
| "Telling users whether an email exists improves UX." | On public forms, it creates an account enumeration vulnerability. |
| "Only existing emails should return a success response." | Public UIs need a neutral response contract and timing controls. |
| "Reset links in email are harmless since they hold no password." | Links with valid tokens are typically high-privilege recovery credentials. |
| "Base64URL encrypts the secret." | Base64URL is just encoding; security needs entropy/TTL/one-time/TLS. |
| "Tokens belong inside the password hash column." | Reset tokens are separate temporary credentials stored as digests with TTL metadata. |
| "Clicking the link consumes the token." | Email scanners trigger GET; token consumption requires intentional POST with atomic checks. |
| "Using HTTPS keeps tokens out of logs." | Query URLs still appear in access logs/traces/analytics unless redacted. |
| "Provider returning HTTP 200 means the user read it." | Provider acceptance guarantees neither inbox delivery nor reading. |
| "Sending the alert before DB commit is fine." | False alerts fire if transactions roll back; bind alerts to commit/outbox. |
| "Post-reset alerts should include the reset link again." | Change alerts need no token and must not reopen takeover paths. |
| "Lock the account if someone requests resets repeatedly." | Enables DoS abuse; rate-limit requests/sends instead of locking users arbitrarily. |
| "Email alone proves recovery identity at every risk tier." | Mailboxes can be compromised; sensitive systems may require higher assurance. |
| "Audits should store full email payloads for forensics." | Restrict tokens, recipients, and secrets; separate audit metadata from delivery payloads. |
| "Password reset automatically revokes all passkeys/tokens." | Mechanisms differ; report only revocation states that actually happened. |

## 15. Practice Exercises and Solutions

### Exercise 1 — Public Messaging

**Prompt:** A forgot-password form receives two emails: one registered, one not. The API returns `"Account not found"` in the second case. What must change?

**Solution:** Return the **same neutral message** in both cases without disclosing account existence. Move sending to an appropriate worker, enforce rate limits/cooldowns, and evaluate timing differences between branches.

### Exercise 2 — Distinguishing Two Email Types

**Prompt:** Right after generating a reset token, the system emails "Your password has been changed successfully!" What is the main harm?

**Solution:** The notification **misstates reality**; only a request and token exist, and the password hash has not updated. This email must state "A password reset was requested" with instructions; send "Changed" only after transaction commit.

### Exercise 3 — Where May Tokens Appear?

**Prompt:** A notification worker logs the full `reset_url` to application logs for "quick debugging." Is this safe?

**Solution:** No. Reset URLs normally hold high-privilege tokens; logs have wide read access and outlive token TTLs. Pass tokens/links strictly inside protected mail payloads, excluding audits/APM/traces; log only sanitized notification IDs and statuses.

### Exercise 4 — Email Scanner Fetches Link

**Prompt:** An email security provider visits URLs via GET before the user opens the message. The app marks the token used on GET. What happens and how do you fix it?

**Solution:** The scanner consumes the token, blocking the user from resetting. GET should safely render the page/form without mutating credentials. User-submitted POST checks TTL, authority, and atomically consumes when updating the password.

### Exercise 5 — Concurrent Resets

**Prompt:** Two near-simultaneous POST requests share a token, and both observe `used=false` before writing the hash. How do you enforce single use?

**Solution:** Use an **atomic** transaction/lock or conditional update tying token consumption to updating the password hash. Never rely on separate `SELECT` then `UPDATE` statements without concurrency control.

### Exercise 6 — Provider Returns Accepted

**Prompt:** The email API receives HTTP 202 from the provider. The UI displays "Email arrived in your inbox." Correct?

**Solution:** No. HTTP 202/accepted generally only means the provider queued the job. Public UI should stay neutral; internally distinguish queued, accepted, and delivered (when confirmed) without claiming the user read it.

### Exercise 7 — Post-Change Alert Action

**Prompt:** Someone receives a password-changed alert they never triggered. How should the email guide them?

**Solution:** Instruct them to open the official app/site **via direct navigation**, review active sessions and authentication factors, use official account-protection/recovery workflows, and contact verified security support. Never ask them to reply with passwords/OTPs, and never put a new reset link inside the alert.

### Exercise 8 — Reset Spam Attack

**Prompt:** An attacker calls the form every second for a valid address. Product wants to lock the account after 5 reset emails. Critique?

**Solution:** Attackers can deliberately lock out victims. Use rate limits/cooldowns, token and sending controls, risk-based friction, and auditing—never lock users merely from unauthenticated reset requests.

### Exercise 9 — Link Built from Client-Supplied Domain

**Prompt:** The app constructs reset URLs from the `Host` header or `return_to` query parameter. What can a malicious request do?

**Solution:** It can produce official emails containing links to spoofed domains (*host header poisoning / open redirect*), leaking tokens or sending users to phishing pages. Use only a **statically configured HTTPS server origin** and allowlist targets if redirects are approved.

### Exercise 10 — Offline Breach Audit vs. Reset Alerts

**Prompt:** A database of bcrypt hashes was copied, yet zero reset requests or failed logins occurred. Can we conclude nobody is cracking passwords?

**Solution:** No. Adversaries can guess **offline** against stolen hashes without touching your API. Secure and audit databases/backups, enforce strong KDFs/costs/salts, enable MFA, and maintain incident response; reset notifications cannot detect offline attacks.

## 16. Implementation Checklist and Completion Criteria

- [ ] Clearly separated **request-received response**, **token instructions**, and **post-commit alert**.
- [ ] Public UI returns messages revealing neither accounts, lockouts, partially masked emails, nor per-request send outcomes.
- [ ] Analyzed timing/account enumeration; asynchronous email sending and attempt/reset limits curb abuse.
- [ ] Reset tokens use high CSPRNG entropy, short reasonable TTL, digest storage, single-use, and account/purpose binding.
- [ ] Reset links target only the trusted HTTPS origin, never client-supplied hosts or arbitrary redirects.
- [ ] Reset page restricts referrer/analytics/third-party assets; GET/link scanners never consume tokens.
- [ ] Raw tokens, reset URLs, passwords, password hashes, OTPs, cookies, and `Authorization` headers are never logged.
- [ ] Instruction emails state the reset request and expiration without claiming the password already changed.
- [ ] Post-reset alerts contain no token/password and emit only after the new password hash commits.
- [ ] New passwords are hashed with an approved KDF (Argon2id/bcrypt/scrypt/PBKDF2 per policy), fresh salt, and appropriate parameters.
- [ ] Tokens are consumed atomically and other tokens handled per policy, preventing double-use and transaction conflicts.
- [ ] Session/refresh-token revocation and contact-channel change policies are enforced and accurately described.
- [ ] Notification queue/outbox enforces idempotency, retries, backoff, TTL, access controls, and delivery-failure metrics.
- [ ] Audits separate metadata from mail payloads; links containing credentials never enter events or dashboards.
- [ ] Tested existing/nonexistent accounts, cooldowns, invalid/expired/reused tokens, GET scanners, rollbacks, concurrent POSTs, provider outages, and delayed mail.
- [ ] Anti-phishing copy, official support channels, PII minimization, retention, and least-privilege access are in place.

**Completion criteria:** You can design **accurate, private, and resilient password reset notifications**: neutral public responses for unauthenticated callers, one-time instructions sent to verified channels, alerts sent only after password changes **truly commit**, proper token and transaction controls, zero secret leakage through URLs/logs/queues, and strong mitigation of account enumeration, spam, phishing, and DoS.

### References

- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): consistent responses, random tokens, expiration, user notifications, and sessions.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reducing user enumeration, authentication, login controls, and account protection.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): KDFs, salts, costs, rehashing, and protecting password verifiers.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): avoiding logging tokens/passwords/PII, auditing, and log governance.
- [OWASP Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html): preventing reset links from redirecting to untrusted domains.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): requirements for authentication and credential lifecycle workflows.
