# Password Change Notifications: Designing Them Safely and Reliably

**Chapter:** Password Change  
**Topic:** Password Change Notifications  
**Module Scope:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — storing and verifying passwords safely against offline guessing; distinguishing password hashing from general-purpose encryption; using Argon2id, bcrypt, scrypt, PBKDF2, salts, and work factors; upgrading hashes and protecting the entire login flow.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **why a post-password-change notification is a security signal**, while distinguishing it from identity verification, multi-factor authentication (MFA), and request confirmation.
2. Determine **which events warrant notification**, when to send them, and how to accurately reflect committed, failed, or pending password-change states.
3. Author helpful notification content that omits **passwords, password hashes, reset tokens, OTP codes, peppers**, and unnecessary personal information.
4. Design a delivery workflow using a **transactional outbox**, queues, and retry/idempotency mechanisms to prevent false notices or lost events.
5. Handle edge cases such as **concurrent email changes, unintended password changes, lost contact channels, old login sessions, and email provider outages**.
6. Build test suites and operational metrics covering correctness, anti-spam, anti-phishing, and account-takeover detection.

## 1. What Is a Password Change Notification?

A **password change notification** is a security message sent to the account owner after the system **has completed** a password credential change. The message helps the user notice an important event, especially when **they did not initiate it**.

For example, a user changes their password in account settings; the application verifies required conditions, creates a new password verifier with Argon2id, and commits it successfully. The system emits a `password.changed` event and sends a notification to the user's registered email or security channel.

**What the notification confirms:** according to server state, a password-change operation completed at a specific time.

**What the notification does not confirm:** that the recipient was definitely the actor, that the account is uncompromised, that old login sessions were revoked, or that the email was successfully delivered or read.

A notification is not a preventive barrier by itself. It aids post-event detection and provides a remediation path when needed. To prevent unauthorized changes, enforce **reauthentication, MFA/step-up checks, CSRF protection, session controls, and authorization checks** before saving the new password.

### Distinguishing Message Types

| Message Type | Timing | Meaning | Substitutable for Another Type? |
| --- | --- | --- | --- |
| **Pre-change verification** | Before commit, if required by policy | Proves the requester holds proper authority | Must not be replaced by a post-change email |
| **Reset request confirmation** | On forgot-password request | Informs of a recovery request, sometimes with a separate reset link | Does not prove the password changed |
| **Change success notice** | **After** the new password commits successfully | Alerts the user that the credential changed | Does not replace MFA or old-password verification |
| **Suspicious attempt alert** | When a risky or blocked action is detected | Flags a suspicious change attempt | Must clearly separate "attempted" from "changed" |
| **System error notice** | When an operation did not finish | Informs the user that status had an issue | Must never claim "change succeeded" |

Never send a "Your password has changed" email as soon as the user **clicks the button**, while the DB transaction could still roll back or authorization has not completed.

## 2. Why Is This a Useful Defense Layer?

A strong password KDF like Argon2id makes every offline password guess expensive in CPU and memory. Unique random salts reduce precomputation and duplicate-password inference. However, **password hashing does not prevent every form of account takeover**.

An attacker may sign in with a password leaked from another service, hijack a session, trick a user into sharing an OTP, or exploit a password-change bug. When a password is changed without authorization, sending a notice over a **verified channel independent of the acting session** gives the rightful owner an early chance to detect it.

There are three goals:

1. **Awareness:** the user learns an important change occurred.
2. **Detection:** the user can recognize an event they did not trigger.
3. **Recovery path:** the notice points to where to start protecting/recovering the account safely.

Preventive and detective controls complement each other:

```mermaid
flowchart LR
    A["Password change request"] --> B["Reauth, MFA/step-up, CSRF, and rate limit"]
    B --> C["Hash new password with password KDF"]
    C --> D["Commit new credential and security event"]
    D --> E["Revoke/adjust sessions"]
    D --> F["Send notification via verified channel"]
    F --> G{"Did user recognize action?"}
    G -->|Yes| H["No further action needed"]
    G -->|No| I["Start official protection/recovery flow"]
```

**Note:** session and event steps must be designed as consistent changes. The diagram illustrates components and does not imply sending network notifications inside the DB transaction.

## 3. Which Events Should Trigger Notifications?

Systems often have several paths that alter passwords. Do not collapse all of them into a single "You changed your password" message when the underlying cause differs.

| Internal Event | Situation | Appropriate Notice |
| --- | --- | --- |
| `password.changed.by_user` | Signed-in user proactively changes password | "Your account password has been changed" |
| `password.reset.completed` | User completes password recovery flow | "Your password has been reset" |
| `password.changed.by_admin` | Authorized administrator performs credential change workflow | State change came from support/admin workflow; avoid unnecessary disclosure |
| `password.change.attempt.denied` | Rejected due to insufficient authority or auth failure | Consider controlled risk alert; **never say it succeeded** |
| `password.reset.requested` | Someone only requested a reset path | Message specifically about the **request**, not confirming password change |
| `credential.rehash.completed` | Legacy hash rehashed after valid login, same underlying password | **Normally do not** tell the user they changed their password |
| `password.policy.reviewed` | System only evaluated password policy | Not a password-change event |

### Special Rule: Rehashing Is Not a Password Change

Suppose an account holds an older bcrypt cost, the user signs in with their current password, and the system verifies it and creates a new Argon2id hash with a fresh salt. That is a **verifier upgrade**, not the user choosing a different password.

Sending "Your password was changed" on every rehash confuses users and creates false alarms. Rehash events belong in **internal audit/telemetry**. Only emit password-change notices when the **secret used to log in is actually changed or reset**.

### When an Account Has No Local Password

An account signing in exclusively via SSO, passkey, or federated identity may have **no local password verifier**. Do not emit `password.changed` for a routine SSO login. If credentials are managed by an identity provider, coordinate notifications with the provider according to contracts and responsibility boundaries.

## 4. Which Channel Should Receive the Notification?

Security notifications should go to a **channel registered and verified on the account**, never to a recipient address supplied by the password-change request itself.

| Channel | Advantage | Limitations and Controls |
| --- | --- | --- |
| Verified email | Widely accessible; visible outside the app | Email can be compromised, filtered/phished, delayed, or bounced |
| Push notification to registered device | Fast delivery, carries device context | Device could be lost/compromised; push is a signal, not MFA |
| In-app notification center | Shows change history inside official environment | Hard to see if user already lost access |
| SMS (if policy supports) | Fallback when email is unavailable | SIM-swap risk, forwarding, cost, and lock-screen exposure |
| Support / enterprise channel | Fits privileged accounts and enterprise setups | Requires viewing permissions and data policies |

**Never treat a notification as an additional authentication factor**: sending an email does not mean the recipient approved the change. If pre-change verification is required, build a dedicated authentication step with appropriate factors.

### Trusted Channels Before and After the Event

Suppose an attacker changes the contact email and then changes the password. If the notification goes only to the **newly supplied email**, the rightful owner may remain completely unaware.

Your design should:

- Use only **verified** addresses as security contact channels.
- When email and password change close together, consider notifying the **pre-change verified channel** per security and privacy policies.
- Never redirect notifications to an arbitrary address passed in the request.
- Capture a **safe reference or protected snapshot** of the trusted recipient at event time, preventing workers from later reading the newer email and notifying the wrong person.
- If an old address is no longer controlled by the owner, have a verified update/revocation process rather than assuming every historical address stays valid forever.

**Privacy trade-off:** sending to an old email can expose account info to whoever later owns a recycled address or shares that mailbox. Apply retention policies, ownership verification, and risk assessment rather than treating emailing all past addresses as unconditionally safe.

## 5. Notification Content: Helpful Without Leaking Secrets

A good notice answers **what happened, when it happened, and what to do if it wasn't you**, without putting secrets into email/SMS/push.

### Should Include

- Official service name and brief description: "Your account password has been changed."
- **Actual completion time** (with explicit timezone or UTC), not when the worker happened to send the email.
- Authenticated origin description, such as "from security settings" or "via password reset."
- Guidance if unrecognized: **open the official app or type the website address directly**, review login sessions, and follow account protection steps.
- Official support channels and a **non-secret event reference ID** if needed for customer support.
- Plain, accessible language that displays cleanly on mobile.

### Must Not Include

- Old or new passwords, **even masked** (e.g., "starting with Ab…").
- Argon2id/bcrypt/scrypt/PBKDF2 hashes, salts, peppers, API keys, OTPs, or reset tokens.
- A reset link containing a newly minted token **just to embed inside a completion notice**.
- Exact IP addresses, GPS locations, full user agents, or sensitive device info unless necessary and privacy-reviewed.
- Excessive identifiers such as government ID numbers, all alternate emails, phone numbers, or financial data.
- Prompts to "reply with your password/OTP to confirm" or fake urgency like "click this link immediately or your account will be locked."

### Example Email Notification

> **Subject:** Security alert: Your account password was changed
>
> Your password for your Service account was successfully changed at **14:35 on 29/11/2026 (GMT+7)**.
>
> If you made this change, no further action is needed.
>
> If you **did not** make this change, open the app or manually enter the official Service website URL, go to **Account Security** to review signed-in sessions, initiate account recovery, and contact support if needed.
>
> To protect you, we **never ask for your password or OTP codes via email**.
>
> Reference ID: `SEC-EVT-EXAMPLE-001` *(illustrative value)*.

The timestamp and reference ID above are **illustrative data**, not real events. In production, templates must pull the time from the committed event and format it in the user's locale/timezone or explicitly display UTC.

### Example Push Notification

```text
Title: Security update
Body: Your account password was changed.
      If this wasn't you, open the app to review.
```

Push payloads should avoid excessive detail because they can appear on lock screens. Never use push payloads to transport password hashes, reset tokens, or secrets.

## 6. Reducing Phishing Risk from Notifications Themselves

"Your password was changed" emails are prime targets for impersonation. Good design reduces the chance users click spoofed links.

Recommended practices:

1. **Consistent official sender name and domain**; configure email authentication such as SPF, DKIM, and DMARC matching your organization's mail infrastructure.
2. Never embed URL shorteners or unvalidated redirect URLs.
3. If including support links, use **HTTPS on controlled, allowlisted domains**, never user- or payload-supplied URLs.
4. Never ask for passwords, OTPs, or recovery secrets via email, chat, or phone.
5. Instruct users to **open the app directly or type the official URL** when in doubt.
6. Keep copy, typography, and branding consistent—while recognizing **a nice logo does not prove an email is authentic**.
7. If offering a "This wasn't me" button, never make it an unauthenticated **one-click password revert or change**.

A "Wasn't me" link can open an official security guidance page. Any automated recovery flow must have **independent ownership verification and anti-abuse controls**, avoiding a new takeover vector.

## 7. Delivery Timing: Events Must Reflect Committed Data

This is the single most important implementation rule:

**Only emit a "password changed successfully" event after the new credential state has committed**, or write the event inside the same transaction as the credential update.

If the application sends the email first and the DB transaction rolls back, the user gets a false alarm. If the DB commits and the process crashes before emailing, the notice is lost. The standard solution is a **transactional outbox**.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Auth service
    participant D as Database
    participant W as Outbox worker
    participant M as Mail provider

    U->>A: Password change request
    A->>A: Reauth / MFA / validate / create new hash
    A->>D: Transaction: update credential + security event/outbox
    D-->>A: Commit succeeded
    A-->>U: Password change succeeded
    W->>D: Read committed outbox events
    W->>M: Send notification with idempotency key (if supported)
    M-->>W: Accepted/send outcome
    W->>D: Update delivery status / retry if needed
```

**DB transactions do not include sending emails over the Internet.** Never hold DB transactions/locks open while calling an email provider API. Asynchronous dispatch reduces password-change latency and enables independent retries.

### Security Changes to Synchronize

Alongside updating the password verifier, systems typically need to:

- Increment **credential version** or update `password_changed_at`.
- Establish the session revocation/retention policy.
- Durably record the **audit/security event** and **notification outbox**.
- Maintain transactional guards against races between concurrent change/reset requests.

If session revocation relies on a separate database or service, implement an explicit consistency/sync strategy. Simply sending an email never substitutes for revoking sessions when policy requires it.

## 8. Transactional Outbox: Preventing Lost or False Notices

### 8.1. Illustrative Data Design

```text
accounts:
  account_id
  password_verifier
  credential_version
  password_changed_at
  session_version

security_events:
  event_id
  account_id
  event_type
  occurred_at
  actor_type
  correlation_id

notification_outbox:
  event_id
  template_id
  recipient_ref_or_protected_snapshot
  delivery_channel
  status                    # pending / processing / sent / failed
  attempt_count
  next_attempt_at
  created_at
```

This is a **conceptual schema**, not a literal table for every RDBMS. Multi-tenant systems need appropriate tenant/account constraints. Never store plaintext passwords, reset tokens, or hashes in event payloads. Recipient references must come from a **verified channel**, never arbitrary request fields.

An **immutable event ID** enables deduplication across outbox, queue, and provider. Separate:

- **Security event:** attests the password change committed, used for auditing.
- **Delivery state:** whether the message was created/sent/accepted/delivered or failed; this tracks notification system state, not password state.

Never treat `status=sent` as proof the user **received and read** the notice. An email provider may accept the send request while the message still hits spam filters, delays, or bounces.

### 8.2. Atomic Update Pseudocode

```text
change_password(account, old_password, new_password, auth_context):
    require_current_authenticated_session(auth_context)
    require_recent_reauthentication_or_approved_step_up(auth_context)
    require_csrf_protection_for_browser_flows()
    enforce_rate_limit_and_password_input_policy()

    current = load_credential_with_version(account)
    require(verify_password(current.verifier, old_password))
    require(new_password_satisfies_policy(new_password))
    require(new_password_is_not_same_as_current_if_policy_requires())

    new_verifier = argon2id_hash(new_password, fresh_salt, approved_m_t_p)
    trusted_recipient = snapshot_verified_security_channel(account)
    event_id = create_unique_event_id()

    BEGIN TRANSACTION
        # Confirm credential is still the verified version.
        changed = update_credential_if_version_matches(
            account, current.version, new_verifier,
            increment_credential_version=True,
            update_session_revocation_state=True
        )
        if not changed:
            ROLLBACK
            raise CredentialChangedConcurrently

        insert_security_event(
            event_id, account, type="password.changed.by_user",
            occurred_at=database_timestamp(), actor=auth_context.actor
        )
        insert_notification_outbox(
            event_id, template="password-change-success",
            recipient=trusted_recipient,
            status="pending"
        )
    COMMIT

    return "password_change_committed"
```

**Non-runnable pseudocode.** Old-password verification and new-hash computation belong **outside long DB-locking transactions**, while the write must enforce **compare-and-swap** on credential version to stop stale writes from overwriting newer passwords. For recipients, if the snapshot was read pre-transaction, verify version/channel inside the transaction or use suitable guards so concurrent email changes do not misroute notices.

`database_timestamp()` represents consistent event time recording; store UTC or standard offset timestamps and localize only when rendering notifications.

### 8.3. Why Outbox Beats "Commit Then Call send()"

Compare three designs:

| Design | Failure | Consequence |
| --- | --- | --- |
| Send email **before commit** | DB rollback | False notification claiming password changed |
| Commit DB then call send directly | Service crashes between steps | Password changed but notification may be lost |
| Commit credential and outbox **in same transaction** | Service crashes after commit | Outbox retains the event for a worker to send later |

An outbox does not guarantee "exactly-once delivery" across the network. A worker can send successfully and crash before marking `sent`, causing a **resend**. Design for **at-least-once delivery**, durable IDs, bounded retries, and deduplication.

## 9. Retries, Idempotency, and Notification Ordering

### Safe Retries

A worker should:

1. Claim a batch of committed `pending` events using appropriate leases/locks.
2. Validate channel/template and confirm the event ID is genuine.
3. Render content from **trusted event data**, never raw passwords or request bodies.
4. Call the provider with a **stable idempotency key** if supported.
5. Record provider response, next retry schedule, or failure.
6. Use exponential backoff with jitter, max retry limits, a dead-letter queue, and threshold alerts.

Never assume `HTTP 200` from a provider proves the user read the email; typically it means only that the send request was accepted.

### Layered Idempotency

- **Password change:** retrying a password-change request must never trigger redundant changes or bypass verification; protect change commands with dedicated idempotency/state rules.
- **Security event:** each actual credential change gets one unique `event_id`.
- **Delivery attempt:** use `event_id + channel + recipient_ref + template_version` as the logical notification identity where appropriate.
- **Provider:** if idempotency keys are supported, pass a consistent key. If unsupported, accept potential duplicate sends and monitor them.

Duplicate notifications can annoy users, yet **must never** trigger extra password changes, auth tokens, or automatic resets.

### Ordering

Two password changes can happen back-to-back. The later event's email can arrive **before** the earlier event's email due to retries or network routing. Always state the **original event timestamp** clearly and avoid wording like "this is your current password" or "your current sessions are definitely revoked" without supporting proof.

Example:

```text
Event E1: password changed at 09:10 (email delayed)
Event E2: password changed at 09:15 (email delivered quickly)

User may receive E2 before E1.
Body should state: "A change occurred at 09:10/09:15",
never using inbox arrival order to infer latest credential state.
```

## 10. Password Changes Must Pair with Session Protection

A notification only informs the user of a change. The system must also decide **which sessions remain valid** afterward.

Depending on policy, apply:

- Revoking **other sessions and refresh tokens** after a user-initiated password change.
- Keeping the stepped-up current session or forcing re-login, per risk and designed UX.
- For **password resets** or suspected compromise, consider broader revocation and forced reauthentication.
- Incrementing `session_version`/`credential_version` and checking it at token issuance and protected requests; self-contained tokens without state checks can stay valid until expiration.
- Remembering mobile apps, long-idle browsers, refresh tokens, and auto-login mechanisms.

If an email states "We signed out all your devices" when the system **has not actually revoked them**, that is a false claim creating false assurance. State only protections that are enforced and verifiable.

### Change Flow vs. Reset Flow

| Attribute | Password Change While Logged In | Forgot-Password Reset |
| --- | --- | --- |
| Starting point | Active authenticated session | Recovery request |
| Auth basis | Typically current password and/or reauth/step-up | High-entropy, expiring, single-use reset token per policy |
| New hash | Current password KDF, fresh salt | Current password KDF, fresh salt |
| Notification | "Password changed" | "Password reset" |
| Session defense | Revoke/retain per change policy | Evaluate stricter session revocation |
| If not the user | Account may be compromised | Recovery channel may be compromised; respond fast |

An attacker must never be able to turn a notification email into a **new reset token**. A success notice carries no automatic rollback capability.

## 11. Content and Strategy When the Recipient Says "Not Me"

A helpful notice must lead into a **secure recovery flow**, not push the user into another weak authentication shortcut.

### Recommended User Actions

1. Open the app directly or type the official website URL; never enter passwords on pages from suspicious links.
2. Inspect security activity and active sessions if access remains.
3. Use the **official account recovery flow** if locked out; never ask support for the original password.
4. Revoke suspicious sessions, change the password via a trusted channel, and audit MFA/recovery methods and contact info.
5. Contact support via known official channels; share a **non-sensitive event reference code** if helpful.

### What the System Must Never Allow

- Knowing only the `event_id` in the email to undo the password change.
- A "restore old password" link lacking authentication and protected tokens.
- Using email alone to bypass all MFA policies without an evaluated recovery model.
- Sending new passwords, recovery codes, or tokens in email replies.
- Permanently locking an account automatically just because someone clicked or reported "not me" without verification, creating a harassment/DoS vector.

**Never promise instant recovery** if the workflow includes extra verification, waiting periods, or protections for privileged accounts.

## 12. Notifications and User Privacy

Security is not just choosing a KDF. A notification itself can disclose that someone holds an account or performed a sensitive action.

### Data Minimization

| Data | Should It Be Sent? | Reason |
| --- | --- | --- |
| "Password changed" event | Yes, to authorized channel | Primary purpose of the notice |
| Timestamp with clear timezone | Usually yes | Helps user correlate activity |
| Service name and settings area | Optional | Provides context |
| Exact IP and guessed geolocation | Use caution | Can be inaccurate, leak privacy, and create false trust |
| Broad device/browser category | Only if reliable, useful, and approved | User agents can be spoofed |
| Old/new password or password hints | **No** | Leaks secrets |
| Password hash, salt, pepper | **No** | Unnecessary for recipient; hashes are sensitive data |
| Reset token/OTP | **No** inside completion notice | Creates takeover risk |
| Non-secret event ID | Optional | Aids role-authorized internal lookup |

For shared emails, phones showing lock-screen previews, or shared family/business channels, keep messages **brief and minimal**. Maintain PII protection, retention, and access-control policies for notification history.

### Careful Handling When Email Changes

When the security email just changed, whether to notify the old or new address must follow a **defined rule**; never let a worker blindly read "latest email" at dispatch time. If retaining a snapshot of the old email for security notices, protect that snapshot (encryption/access control/TTL) because it is personal data.

## 13. Anti-Spam and Avoiding New Attack Surfaces

Notifications are sometimes abused to harass users, flood inboxes, or enumerate accounts.

### Risks

- An attacker submits bursts of **wrong old-password** requests hoping each sends a "password changed" email.
- Client supplies `notify_email` to redirect emails to an unrelated victim.
- Unthrottled reset endpoints allow abuse or mail bombing.
- A stuck retry queue blasts duplicate notices for the same event.
- Email body reflects unescaped usernames/display names, causing HTML/template injection.
- Notification embeds user-supplied URLs directing recipients to phishing sites.
- Unauthenticated events emit outside the commit path and trigger spoofed alerts.

### Controls

1. Emit **success notifications** solely from **trusted credential commit events**, never failed requests.
2. Rate-limit change/reset paths and notification dispatch; never let notification rate limits silently drop the **underlying security event**.
3. Sanitize/escape dynamic values in HTML emails; use versioned templates and URL allowlists.
4. Never let clients pick arbitrary success-notification targets; pull from verified account records.
5. Cap retries, deduplicate, and alert on backlogs/provider failures.
6. Separate **suspicious attempt alerts** from success notices to avoid confusion and easy spam tools.
7. Assess enumeration resistance across HTTP responses, timing, email frequency, and side effects.

If a user changes their password multiple times in a row, UX may call for **coalescing or ordering notices**, yet never erase audit records for each committed change. Coalescing can obscure timestamps, so define clear policies and preserve independent event logs.

## 14. Handling Notification Delivery Failures

One rule product teams must agree on: **once a password change commits, an email failure does not mean the password did not change**.

| Failure | Credential State | Notification Handling |
| --- | --- | --- |
| DB transaction rolls back | Unchanged | **Do not emit** success event |
| DB commit + outbox succeed, mail provider temporarily fails | Changed | Retry/backoff, monitor backlog; do not roll back password |
| Worker crashes before sending | Changed | Event stays pending for another worker |
| Worker sends then crashes before marking sent | Changed | Possible duplicate send; idempotency/dedup where supported |
| Email address bounces | Changed | Mark delivery failed, apply permitted fallback channels |
| User misses email or it lands in spam | Changed | Never assume "user was notified"; optionally show in-app security history |
| Contact address changes while queued | Changed | Send to verified recipient snapshot/ref per policy |
| Provider accepts request, delivery status unknown | Changed | Do not claim "delivered"; track delivery receipts if available |

In the UI, display "Password updated. We will send a notice to your registered security channel." **Only state "email sent" when the system actually has provider acceptance data**, and even then acceptance does not equal inbox delivery.

If the notification service suffers a prolonged outage, alert operations; consider risk controls or support assistance for suspicious changes, without ever recovering old passwords by decrypting hashes or keeping plaintext backups.

## 15. Relationship to Password Hashing and Cost Parameters

Notifications and password hashing play different roles:

- **Password KDF** protects stored verifiers in the DB against offline guessing via salt and work factor.
- **Notifications** help detect credential changes; they do not make a weak password harder to guess.
- **Session controls/MFA** guard the login path and reduce the blast radius of leaked passwords or hijacked sessions.
- **Audit events** establish internal evidence of changes; they do not replace notifying the account owner.

On a valid password change, generate a **new password verifier** using an approved algorithm and fresh salt:

| Algorithm | When Creating New Password | Notes |
| --- | --- | --- |
| **Argon2id** | Usually preferred when libraries and environment support it | Benchmark `m/t/p`, cap concurrent KDF RAM |
| **scrypt** | Memory-hard alternative when needed | Benchmark `N/r/p`, bound RAM |
| **bcrypt** | Compatible with existing systems or technical constraints | Appropriate cost, watch 72-**byte** limit and Unicode |
| **PBKDF2-HMAC** | When specific compatibility/compliance dictates | PRF, iterations, and salt; not memory-hard |
| **Direct SHA-256** | **Never use** as a password verifier | Far too fast against offline guessing |

**Notifications must never contain KDF outputs.** Salts can be public in the DB record, yet there is no business reason to put password verifiers into emails. Peppers stay outside the DB and completely out of notifications.

### Work Factors Are Not for Delaying Emails

Raising `m/t/p` or PBKDF2 rounds affects only **hash/verify** cost. Notification workers do not run KDFs to send emails. Never insert `sleep` or dummy Argon2id calls to delay notifications for "anti-spam"; use proper throttling and queues.

## 16. Layered Example: Command, Event, and Notification

The Python-like architecture example below **is pseudocode only**, illustrating separation of concerns. Components `credential_store`, `event_store`, `outbox`, `security_policy`, and `mail_provider` require concrete implementations.

```python
def change_password_command(account_id, old_password, new_password, session):
    security_policy.require_active_session(session, account_id)
    security_policy.require_recent_step_up(session)
    security_policy.require_request_integrity(session)
    security_policy.check_rate_limit(account_id, session)
    security_policy.check_new_password_policy(new_password)

    snapshot = credential_store.load(account_id)
    if not password_verifier.verify(snapshot.verifier, old_password):
        raise AuthenticationRejected()

    # Never log old_password or new_password.
    new_hash = password_verifier.create_argon2id(
        new_password,
        fresh_random_salt=True,
        policy="current",
    )

    # Requires a verified notification channel and version binding.
    recipient = notification_directory.trusted_channel_snapshot(account_id)
    event_id = event_ids.new()

    with database.transaction() as tx:
        updated = credential_store.compare_and_swap(
            tx=tx,
            account_id=account_id,
            expected_version=snapshot.credential_version,
            new_verifier=new_hash,
            increment_credential_version=True,
            update_session_revocation_state=True,
        )
        if not updated:
            raise ConcurrentCredentialChange()

        event_store.append(
            tx=tx, event_id=event_id, account_id=account_id,
            event_type="password.changed.by_user",
            occurred_at=tx.database_time(),
        )
        outbox.enqueue(
            tx=tx, event_id=event_id,
            template_id="password-change-success-v1",
            trusted_recipient=recipient,
        )

    return {"status": "changed", "event_id": event_id}


def notification_worker(outbox_item):
    # Only committed events and trusted recipients may be used.
    event = event_store.load_committed(outbox_item.event_id)
    message = templates.render_password_changed(
        event_time=event.occurred_at,
        locale=notification_preferences.locale(event.account_id),
        reference_id=event.public_reference_id,
    )
    mail_provider.send(
        recipient=outbox_item.protected_recipient,
        message=message,
        idempotency_key=outbox_item.event_id,
    )
    outbox.mark_delivery_attempt(outbox_item, outcome="provider_accepted")
```

### Mandatory Considerations for Production Code

- The pseudocode does not solve every race when email changes concurrently. Add **version binding on the trusted channel** and/or capture it inside the transaction.
- If a legacy bcrypt account's `old_password` was ever 72-byte truncated, verify under a controlled **legacy policy**; never accept unverified suffixes when creating new passwords.
- Never send emails inside `database.transaction()`.
- Workers need leases/locks, retries, deduplication, provider error handling, backoff, DLQs, and duplicate-send tolerance; the snippet omits full worker mechanics.
- Avoid exposing internal `event_id` values if they reveal system structure or can be misused as capabilities. Map them to a **non-secret public reference ID**.
- Session/MFA ordering must follow policy; the snippet omits full HTTP/authentication flow.
- Sessions may be hijacked, so **genuine recent reauth/step-up** matters far more than trusting `is_logged_in`.

## 17. Edge Cases in Real-World Operations

### 17.1. User Changes Password Then Closes the Browser

Once the credential and outbox commit, the notification worker **must still deliver** regardless of whether the HTTP session remains open. Never tie the event solely to in-memory request state.

### 17.2. Password Change Succeeds but HTTP Response Times Out

The client may miss the response even though the DB committed. On retry, handle conflicts/idempotency per policy; **never emit a new success notification** unless a new credential change actually committed.

### 17.3. Password Change and Email Change Nearly Simultaneous

If a worker fetches the email at send time, it could notify an **unverified new email** or miss the security channel active at change time. Use snapshots/references, version checks, and explicit old/new channel policies.

### 17.4. Account Locked or Suspended

Whether a password change is permitted belongs to **authorization policy**, not the notification service. If a change commits through a legitimate support/admin flow, templates should state the change type accurately rather than claiming "you performed this."

### 17.5. No Delivery Channel Remaining

If the user lost email access and has no backup channel, never send notices to an unverified address suggested by the request. Persist the security event durably, notify any remaining trusted channels, and use separate contact recovery/update flows.

### 17.6. User Changes Password Across Multiple Devices

Two requests can read the same credential snapshot. **Compare-and-swap** stops one request from overwriting another's new password. Each committed change yields its own event; requests failing on version conflict must not trigger success notices.

### 17.7. Notification Delivered Hours Late

Emails must display the **change timestamp** (event timestamp), not merely the send time. This helps users identify which event triggered the alert and cuts confusion across multiple changes.

### 17.8. Support-Assisted Password Change

Never rely solely on a support agent being logged into an admin portal to skip approvals. Depending on role, require dual control, auditing, forced reset on next login, and dedicated notification templates. **Never send original or new passwords in support emails.**

## 18. Functional and Security Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Valid password change, DB commits | Emits one security event and corresponding outbox item |
| Wrong old password or missing step-up | Verifier unchanged, **no** "changed" notification sent |
| New password fails policy | Does not commit, emits no success notification |
| Transaction error before commit | No success event exists |
| DB commits but mail provider errors | New password stays active, outbox queues retry |
| Service crashes right after commit | Worker still discovers outbox event |
| Worker sends then crashes before ACK | Retry creates no extra password change; duplicate sends handled |
| Two competing password-change requests | CAS prevents overwriting new password and emitting false notice |
| HTTP timeout triggers client retry | Does not synthesize another event without a new credential commit |
| Legacy hash rehashed to Argon2id, password unchanged | Does not send "you changed your password" email |
| Password reset completes | Sends **password reset** notice, distinct from reset-request notice |
| Reset requested, token unused | Does not claim password was changed |
| Contact email recently changed | Recipient chosen by verified channel and snapshot/version policy |
| Client sends `notify_email=attacker@example` | Ignored; arbitrary target disallowed |
| Verified email bounces | Delivery failure recorded, alerts/approved fallback channels applied |
| Notice to old address with recycling risk | Retention/ownership policies protect privacy |
| Email and push payloads | Contain no plaintext password, hash, salt, pepper, token, or OTP |
| Display name contains HTML | Escaped on render; no script execution or foreign URLs |
| Support domains/links in template | Only official HTTPS URLs from allowlisted config |
| Event has UTC timestamp | Displays correct timezone and separates event time vs. delivery time |
| Provider accepts email, not yet delivered | Not treated as "received/read"; telemetry accurately reflects status |
| User selects "not me" | Routes to authenticated protection/recovery flow, no auto-undo |
| Old sessions/refresh tokens | Revoked/bounded per policy; never claimed revoked before enforced |
| Burst of wrong-password attempts | No spam of success emails; rate limits and telemetry applied |
| Nonexistent user | No enumeration leak via HTTP responses or third-party emails |
| SSO account with no local password | No bogus password-change event emitted |
| Logs/tracing/analytics | Contain no secrets, disallowed email snapshots, or raw password verifiers |
| Growing worker backlog, continuous errors | Alerts, retry/backoff, and DLQ trigger per thresholds |
| Multi-tenant accounts | Events/recipients/templates strictly isolated to tenant and permissions |

### Additional Security Tests

- **Race tests:** concurrent password change, reset, email change, session revocation, and notification worker execution.
- **Async tests:** crashes/restarts between commit and publish, and between provider ACK and mark-sent.
- **Template tests:** HTML injection, unusual Unicode, spoofed URLs, unsupported locales, and missing fields.
- **Authorization tests:** user A cannot change user B's password or trigger notices for B; support staff restricted to authorized flows.
- **Privacy tests:** shared-inbox emails, lock-screen push notices, recipient-snapshot retention, and audit data.
- **Load tests:** high event volumes neither stall DB transactions nor starve KDF resources; workers apply backpressure.
- **Incident response tests:** simulate unauthorized password change, user receives alert, and enters official protection flow.

Never use real user emails or passwords as test fixtures. Test environments should use controlled synthetic mailboxes and accounts.

## 19. Observability Metrics and Alerting

Notifications are valuable when operations know **which committed events have not yet been sent successfully**.

| Metric | Meaning |
| --- | --- |
| `password_change_committed_total` | Count of credential changes actually committed |
| `password_change_outbox_pending` | Security notices currently queued for sending |
| `notification_dispatch_delay_seconds` | Lag from event commit to provider acceptance |
| `notification_delivery_failure_total` | Send failures by provider/channel or error class |
| `notification_retry_total` | Retry rate, spotting prolonged outages or weak idempotency |
| `notification_dead_letter_total` | Events unprocessable after retry limits |
| `password_change_unrecognized_reports` | User "not me" reports requiring investigation |
| `credential_version_conflict_total` | Conflicts encountered during credential updates |
| `session_revocation_failure_total` | Failures revoking or syncing session state |
| `password_change_alert_latency` | Time from change until notice sent/accepted |

Tag metrics with **non-sensitive correlation/event IDs**, never passwords, hashes, or tokens as metric labels. Avoid full email addresses as labels to prevent PII leaks and cardinality explosions.

**Do not invent a universal SLA threshold.** Alert thresholds must match service criticality and channel expectations: for example, steadily growing outbox backlog, security mail lagging far behind organizational targets, or abnormal provider error spikes.

When using multiple channels (email + push), track delivery state per channel rather than a single generic "sent" flag.

## 20. Common Mistakes

| Mistake | Problem | Fix |
| --- | --- | --- |
| Sending notice when request starts | DB may roll back; user receives false notice | Emit events from commit/outbox |
| Sending email inside DB transaction | Holds locks long, couples to provider, raises errors | Separate outbox and worker |
| Rolling back committed password change on email failure | User and system states diverge | Commit credential independently, retry notification |
| No event recovery on service crash | Security notices lost | Transactional outbox |
| Re-hashing password on each delivery retry | Triggers multiple unrequested changes | Retry **delivery**, never replay change command |
| Calling bcrypt -> Argon2id rehash a password change | Triggers false alarms | Classify rehash as separate internal event |
| Sending to request-supplied email | Can spam third parties or aid phishing | Use server-verified channel |
| Sending to unverified new email | Attacker hides change from rightful owner | Recipient snapshot policy and trusted channels |
| Always emailing all historical emails | Leaks data if an address was recycled | Time bounds, ownership verification, privacy policy |
| Putting password hashes/OTPs in notices | Expands credential exposure surface | Minimal event details |
| Unauthenticated "click to undo" | Opens new takeover path | Controlled recovery workflow |
| Treating provider ACK as user read confirmation | False assumption of owner awareness | Separate accepted, delivered, opened (if privacy-approved) |
| Email claims devices signed out before server revokes | Creates false security | State only enforced state |
| No anti-spam on change/reset paths | Enables mail bombing and enumeration | Rate limits, separate alert signals, deduplication |
| No monitoring/alerts on outbox backlog | Silent failure to send alerts | Track lag, retries, DLQ |
| Treating notifications as MFA | Does not prove recipient authorized the change | Reauth/step-up before commit |

## 21. Case Study Exercises

An account management app uses Argon2id with unique random salts and benchmarked parameters. A user has active sessions on a laptop and a phone. On the laptop, the password-change flow verifies the old password and MFA, then writes the new hash.

The app encounters three issues:

- Right after DB commit, the email provider returns transient errors.
- The user changed their contact email close to the password change.
- A staff member proposes adding an "undo password change" link in the email that restores the old password with one click.

### Question 1. Should the old password be restored because the email failed to send?

**Hint:** No. Once the DB commit succeeds, the new password is active. Persist the event reliably and retry sending the notice; never decrypt or retain the old password.

### Question 2. How do we ensure the notification is not lost if the auth service crashes post-commit?

**Hint:** Write the new credential and the outbox event in the same DB transaction. A worker processes committed events asynchronously; after a crash, pending events remain.

### Question 3. If the email changes while the worker waits to send, which address should be used?

**Hint:** Follow policy on verified channels at event time with version/snapshot bindings. Never arbitrarily read "latest email" or request inputs; mind privacy on old emails.

### Question 4. Why is an unauthenticated "undo" link dangerous?

**Hint:** Anyone who reads or forwards the email can alter the credential, creating a takeover path. Recovery requires separate authentication and policy, and password hashes can never be decrypted back to old passwords.

### Question 5. If the user logs in after changing the password while the old phone session still works, can the email say "all sessions have been revoked"?

**Hint:** No. Notifications must accurately reflect enforced policy and actual state; verify session/refresh-token revocation and credential versions.

### Question 6. If the system silently upgrades an old bcrypt hash to Argon2id on a valid login, should it send "Your password just changed"?

**Hint:** No. That is a rehash of the same password, not the user choosing a new secret.

### Question 7. An attacker repeatedly enters wrong old passwords. Should a success notification go out on each attempt?

**Hint:** No. Only committed changes generate success events. Suspicious attempts may emit separate alerts alongside rate limits and anti-spam controls.

## 22. Self-Check Questions

**1. When should a password-change notification be emitted?**  
After the credential change has genuinely committed, or recorded atomically in the same transaction—never immediately when the user clicks submit.

**2. Can a notification replace requiring the current password or MFA on password change?**  
No. It is a post-event detection/response layer, not proof of authorization.

**3. Why is a transactional outbox better than calling the email provider before commit?**  
Because the event and credential share a transaction; rollbacks produce no false notices, and workers can retry after crashes.

**4. If the mail provider fails post-commit, what should the password state be?**  
The committed new password stays active; notification failures are retried/monitored independently.

**5. Should salts and password hashes appear in notification emails?**  
No. Salts may be cryptographically public, yet emails need neither salts nor password verifiers; do not expand exposure surfaces.

**6. Which email receives the notice if the user recently changed their email?**  
Follow the verified security-channel policy with consistent snapshots or versioning and privacy review; never blindly use a request field.

**7. When rehashing from bcrypt to Argon2id with the same password, should a password-change notice be sent?**  
Normally no. It is an internal verifier upgrade.

**8. Does a "Password changed" email prove the recipient read it?**  
No. Provider acceptance does not guarantee delivery or reading.

**9. Is clicking "I didn't do this" in an email enough to recover an account?**  
No. Recovery must enforce separate authentication rather than relying on an event ID or unprotected click.

**10. Why pair notifications with session revocation?**  
Changing a password does not automatically void all sessions/refresh tokens. Revocation policy and consistent enforcement are required.

## Core Takeaways

**A password-change notification is a security signal after a completed credential change, not an authentication step or password hashing.** Emit it from **committed** events, prefer a transactional outbox, deliver asynchronously to a **verified** channel, protect event IDs/recipient snapshots, and design for retries/idempotency. Keep content clear, phishing-resistant, and **free of passwords, hashes, OTPs, or tokens**, while offering a safe path when the user does not recognize the activity. Notifications are only effective alongside **reauthentication, MFA, Argon2id or an appropriate password KDF, session revocation, rate limiting, DB access controls, and trustworthy account recovery**.

## References

- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — reauthentication for sensitive operations, auth defenses, notifications, and reducing user enumeration.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — reset flow design, tokens, notifications, and account-recovery defenses.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — session management, revocation, and limits after security events.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — password hashing with Argon2id/scrypt/bcrypt/PBKDF2, salts, peppers, work factors, and verifier upgrades.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — authenticator lifecycle and credential change guidelines.
- [OWASP Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site-Request-Forgery_Prevention_Cheat_Sheet.html) — protecting state-changing requests in web applications.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — technical foundation of Argon2id used when creating new password verifiers.
