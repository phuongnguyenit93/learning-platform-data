# Account compromise

**Account compromise** occurs when an unauthorized party gains or uses access to someone else's account. In password-authenticated applications, this can begin with password guessing, credential stuffing, phishing, password hash database leaks, hijacked recovery emails, stolen session cookies, or abuse of reset workflows. Properly using **Argon2id, bcrypt, scrypt, or PBKDF2** makes offline password guessing expensive, yet password hashing protects only one piece of the account lifecycle.

The **“Account compromise”** lesson belongs to the **Account security** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. It covers identifying account takeover paths, distinguishing online and offline attacks, understanding the limits of salts and work factors, detecting anomalies, protecting MFA and sessions, handling incidents, recovering accounts, and preventing attackers from returning after a password change.

> **Principle:** When account compromise is suspected, address **all access paths and recovery mechanisms**: passwords, sessions, refresh tokens, MFA, passkeys, API keys, OAuth grants, and recovery email/phone. Changing a password hash or raising a work factor alone is insufficient if an attacker retains an active session or controls the recovery channel.

## 1. What is account compromise?

An account is compromised when an attacker can perform actions under the owner's identity or privileges without authorization. Takeover can involve:

- **Credential compromise:** attacker learns the password or possesses an equivalent credential.
- **Session compromise:** attacker steals cookies, bearer tokens, refresh tokens, or session keys.
- **Recovery-channel compromise:** attacker controls email, phone number, recovery codes, or help-desk workflows.
- **MFA compromise:** attacker tricks users into approving pushes, steals OTPs, or enrolls unauthorized authenticators.
- **Application/account-state compromise:** attacker exploits authorization bugs, account-linking flaws, or credential-change flows.
- **Database/secret compromise:** attacker obtains password hashes, peppers, signing keys, or auth-supporting data.

Not every failed login signals compromise. Nor does a successful login from a new location by itself prove compromise. Examine **combined signals, privilege level, post-login actions, and evidence**.

### 1.1. What an attacker can achieve

| Access level | Example | Impact |
| --- | --- | --- |
| Online password guessing | Sending repeated login attempts | Can guess or test leaked credentials |
| Has password | Signing in with the valid password | Accesses account privileges |
| Has session | Reusing active cookies/tokens | Bypasses password entry until the session is revoked |
| Has recovery channel | Resetting password or hijacking email | Retains control even after password changes |
| Has MFA factor | Using stolen OTP/push/passkey | Bypasses additional authentication layer |
| Has admin privileges | Adding users, API keys, OAuth grants, or changing policies | Escalates and persists access |
| Has password hash DB | Guessing offline | Recovers weak or common passwords |

### 1.2. Distinguishing credential incidents from session incidents

Changing a password usually does not automatically revoke all issued sessions. If an attacker holds a valid cookie, they can continue operating even after the database stores a new hash.

```text
Password compromise:
  attacker knows password
  -> reset/change password
  -> revoke sessions + tokens
  -> inspect recovery/MFA and persistence rights

Session compromise:
  attacker holds cookie/refresh token
  -> revoke session/token family
  -> inspect issuance source and device
  -> re-authenticate account owner
  -> change password if credential may also have leaked
```

Identify **what access the attacker holds**. Resetting a password without revoking sessions leaves incident response unfinished.

## 2. Common account takeover paths

### 2.1. Brute force

Attackers try many passwords against one account or a set of accounts. Variants include:

- Trying a common password list in order.
- Trying simple mutations of service names, seasons, years, or keyboard patterns.
- Targeting high-privilege accounts or accounts lacking MFA.

**Rate limiting, backoff, MFA, and behavioral detection** curb online attacks. Strong password KDFs defend against offline guessing when hashes leak. The two control sets address distinct attack surfaces.

### 2.2. Password spraying

Instead of trying thousands of passwords on one account, attackers try **a few common passwords across many accounts** to avoid per-user lockouts. If limiters count only per account, spraying can go undetected.

Monitor for:

- A source or cluster of sources testing the same password pattern across many accounts.
- Many accounts experiencing a small number of failures in the same time window.
- Rising mismatch rates by ASN/region/device reputation.
- Waves of successful logins immediately following a cluster of failures.

Never put attempted passwords into logs or metrics. Correlating by **counters, timestamps, categorized sources, and outcomes** suffices for most alerts.

### 2.3. Credential stuffing

Attackers use usernames/passwords leaked from other services to log into your service. This succeeds particularly well when users **reuse passwords**.

Strong password hashing does not stop credential stuffing: the attacker already knows the plaintext password from another breach and needs no cracking against your hashes. You need:

- Block leaked or common passwords when setting new passwords.
- Rate limits and automated-login detection.
- MFA/passkeys and risk-based step-up.
- Anomaly notifications that do not leak account existence.
- Assistance helping users replace reused passwords.

### 2.4. Phishing and adversary-in-the-middle

Spoofed pages can capture passwords, OTPs, or trick users into approving pushes. Some adversary-in-the-middle attacks also proxy the login session and steal session cookies after authentication completes.

Key defenses:

- Prefer **passkeys/WebAuthn** with origin binding and phishing resistance.
- Enforce phishing-resistant MFA on high-privilege accounts.
- Never ask users to send passwords/OTPs via email, chat, or support tickets.
- Clearly display domains and educate users to verify login origins.
- Revoke sessions if cookie theft is suspected.

TOTP or push approvals can still be phished or fatigued; having MFA does not mean every takeover path is closed.

### 2.5. Session theft and token replay

Attackers can steal session cookies via malware, malicious extensions, XSS, logs, proxies, or shared computers. While a bearer cookie remains valid, anyone holding it can use the session without a password.

Defenses:

- Cookies with `Secure`, `HttpOnly`, and suitable `SameSite`.
- TLS end-to-end; HSTS per architecture.
- XSS/CSRF defenses and never placing tokens in URLs.
- Session expiry, rotation, and anomalous-reuse detection.
- Revoking session/token families after incidents or credential resets.
- Checking session version/epoch when centralized revocation is needed.

### 2.6. Password reset and recovery abuse

Reset flows become takeover paths when tokens are guessable, long-lived, multi-use, unbound in purpose, or backed by weak help-desk verification.

Reset tokens should:

- Be generated via CSPRNG with high entropy.
- Have a specific scope/purpose and appropriately short TTL.
- Be single-use, consumed atomically.
- Store an appropriate verifier/digest instead of plaintext when architecture permits.
- Never appear in logs, analytics, URL referrers, or support tickets.
- Be invalidated when passwords reset or token families are revoked.

### 2.7. Database breaches and offline cracking

Once attackers obtain a password hash database, they can test password candidates offline. No application-layer rate limiter can slow that process.

| Storage mechanism | Impact when hash DB leaks |
| --- | --- |
| MD5/SHA-1/raw SHA-256 | Very easy to test candidates because general hashes are fast |
| PBKDF2-HMAC | Cost scales with stored iterations/PRF |
| bcrypt | Cost scales with work factor, has historical byte limit |
| scrypt | Memory-hard with `N/r/p` |
| Argon2id | Memory-hard with `m/t/p`, generally preferred for new hashes where suitable |

Salts give each password record a unique output and block simple precomputed tables; **salts are not secrets and do not stop guessing weak passwords**. Work factors make each attempt costlier, yet cannot rescue exposed or easily guessed passwords.

## 3. What does password hashing protect—and what does it not?

### 3.1. Goal of a password KDF

Password hashing is a costly one-way derivation designed to verify passwords without storing plaintext. For each new credential:

1. Receive password over a protected channel.
2. Encode input per a consistent profile.
3. Generate a unique salt via CSPRNG (or let the library generate it).
4. Run Argon2id/bcrypt/scrypt/PBKDF2 with benchmarked cost.
5. Store the encoded hash and required metadata.
6. On login, invoke the verifier with the candidate password and stored encoded hash.

Never roll `SHA256(password)`, never encrypt passwords to decrypt later, and never compare newly hashed strings to old ones when each hash generates a fresh salt.

### 3.2. Algorithm comparison table

| Algorithm | Key parameters | Characteristics | Notes |
| --- | --- | --- | --- |
| **Argon2id** | `m`, `t`, `p`, version | Memory-hard, combines Argon2i/Argon2d traits | Strong default for new hashes when libraries/infra support it |
| **bcrypt** | Cost, prefix/version | Long-established password hashing, tunable cost | Check long-input behavior and 72-byte limit in many implementations |
| **scrypt** | `N`, `r`, `p` | Memory-hard KDF | Must store metadata and bound resource parameters |
| **PBKDF2-HMAC** | PRF, iterations, salt, output length | PRF-iteration KDF | Useful where compatibility/compliance requires it; iterations must be evaluated |

### 3.3. You cannot “upgrade a hash” to replace a leaked password

Suppose an attacker already knows `SummerExample!`. The system rehashes it with a higher-cost Argon2id. The database is now better defended against offline cracking, yet the attacker **still knows the password** and can log in.

Therefore:

- **Rehashing** upgrades storage, not the user's secret.
- **Password change/reset** replaces the secret.
- **Session revocation** terminates already-issued access.
- **MFA/passkey recovery** addresses authentication factors and devices.

Incident response must choose the right action for each compromise type.

### 3.4. Peppers are an extra layer, not a cure-all

A pepper increases difficulty for an attacker holding only the database if the pepper secret is stored separately in KMS/HSM. Yet if both the database and pepper are taken, the benefit drops sharply. Peppers require key IDs/versions, rotation, and recovery plans.

Never log peppers or put them in plaintext backups. Never skip the pepper when the key service fails; fail closed or follow an approved recovery workflow.

## 4. Signs of account compromise

No single signal proves compromise on its own. Combine **authentication signals, state changes, device info, post-login actions, and user reports**.

### 4.1. Login signals

- Repeated password mismatches followed by an unusual success.
- Login succeeding after a wave of automated credential stuffing.
- Many accounts exhibiting matching failure patterns.
- Login from a new device/browser immediately followed by sensitive actions.
- An account showing unusually many concurrent sessions.
- Login from an unusual location/ASN paired with recovery or MFA edits.

IP addresses and geolocations shift due to VPNs, mobile carriers, corporate proxies, or travel. **Impossible travel** is a signal to review, not standalone proof to auto-lock an account.

### 4.2. Credential and recovery change signals

- Password reset not requested by the account owner.
- Recovery email/phone changed.
- New MFA factor enrolled or old factor removed.
- Recovery codes regenerated or used unexpectedly.
- New passkey/security key added.
- New OAuth app/grant with sensitive scopes.
- Password changed while old sessions remain active.

### 4.3. Post-login behavioral signals

- Data exports/downloads exceeding normal patterns.
- New API keys or service credentials created.
- Permission edits, added admins, or secondary accounts created.
- Email forwarding, mailbox rules, or billing details altered.
- Audit events deleted, security settings altered, or alerts disabled.
- Mass invitations or messages sent from the account.

### 4.4. Direct user reports

Users reporting they did not perform a login, did not request a reset email yet lost access, or see strange devices/sessions. These are strong signals requiring a safe support verification path without asking users to send passwords or OTPs.

## 5. Detection: building actionable signals

### 5.1. Tracking authentication outcomes

A useful metric/audit schema might include:

```text
auth.login.success
auth.login.mismatch
auth.login.rate_limited
auth.login.kdf_error
auth.password.reset_requested
auth.password.reset_completed
auth.session.revoked
auth.mfa.factor_added
auth.recovery_channel.changed
```

Standardize event names. Metric labels must stay low-cardinality; never put emails, usernames, passwords, hashes, tokens, or raw device fingerprints in labels.

### 5.2. Password spraying detection example

The pseudocode below illustrates detecting **many accounts failing across a source cluster in a short window**. It is not a complete production rule:

```text
window = last 10 minutes
group by source_cluster:
    failed_accounts = count_distinct(account_key)
    failures = count(login_mismatch)
    successes_after_failures = count(success after mismatch)

if failed_accounts > threshold
   and failures > threshold
   and source_cluster risk is elevated:
       raise PASSWORD_SPRAYING_SUSPECTED
       apply step-up / temporary rate controls
```

Here `account_key` is a protected internal identifier in the detection system, not a public metric label. Thresholds must be calibrated against baselines; never mass-lock accounts merely because an office NAT IP serves many users.

### 5.3. Correlating multiple signals

A risk score might weigh:

| Signal | Concern level |
| --- | --- |
| Sudden spike in password mismatches | Possible brute force/spraying |
| Login success from new device | Needs context |
| Repeatedly rejected MFA pushes | Possible MFA fatigue |
| Recently changed recovery channel | Strong signal if lacking valid step-up |
| New session exports data | Notable post-login behavior |
| New API key created | Possible persistence |
| User reports unauthorized login | Direct signal requiring verification |

Never let an automated score replace incident analysts. Blocking/step-up decisions need policy, audits, and appeals to avoid locking out legitimate users.

### 5.4. Public responses vs. internal logs

Public responses must prevent account enumeration; internal logs can distinguish mismatch, account not found, KDF error, or DB outage under controlled access. Still, **never log request bodies**, passwords, encoded hashes, reset tokens, or OTPs.

## 6. Rate limiting and defending online logins

### 6.1. Do not limit by username alone

Combine relevant dimensions:

- Protected account/credential identifier.
- IP/network prefix or source reputation.
- Device/session signals.
- Tenant/application.
- Endpoint/operation.
- Time-window behavior.

Every dimension can be abused: IP-only limits lock entire offices; account-only limits let attackers DoS victims; device limits can be evaded by automation.

### 6.2. Backoff must not enable easy denial-of-service

Avoid permanently locking accounts solely due to repeated mismatches. Attackers can intentionally submit wrong passwords to lock out the legitimate owner.

Instead, consider:

- Bounded progressive backoff.
- Combined account/source/device rate limits.
- Step-up MFA or additional verification requests.
- Notifying users on anomalous activity.
- Restoring access through verified recovery.

Backoff must be stored and applied consistently across instances so attackers cannot bypass limits by hitting different nodes.

### 6.3. KDFs are also a DoS-able resource

Argon2id and scrypt can consume substantial RAM per verify. Floods of login requests can exhaust memory if concurrency is uncapped.

For example, suppose Argon2id uses `memory_cost=65536 KiB`, roughly 64 MiB. Twenty concurrent KDFs require about:

\[
20 \times 64\ \text{MiB}=1280\ \text{MiB}\approx1.25\ \text{GiB}.
\]

This excludes runtime, workers, DB connections, and buffers. Therefore enforce:

- Admission control / semaphores and bounded queues.
- Rate limiting before the KDF.
- Request/password size bounds before expensive computation.
- Monitoring queue wait times, in-flight KDFs, RAM, and error rates.
- Never falling back to raw MD5/SHA-256 when overloaded.

## 7. MFA, passkeys, and protecting authentication factors

### 7.1. MFA lowers risk but does not erase all compromise paths

MFA adds a second factor yet remains vulnerable to phishing, push fatigue, SIM swaps, malware, or recovery abuse. Pick methods matching your risk profile:

- Phishing-resistant passkeys/WebAuthn or security keys for sensitive accounts.
- TOTP as an additional layer where suitable, without treating it as phishing-resistant.
- Push approvals with number matching/context and rate limiting.
- Single-use recovery codes stored safely and never logged.

### 7.2. Step-up for sensitive actions

Even when the current session is valid, require re-authentication or step-up before:

- Changing passwords or recovery email/phone.
- Adding/removing MFA factors or passkeys.
- Creating API keys/OAuth grants.
- Modifying permissions, billing info, or running large exports.
- Revoking critical protections.

Step-up should verify authentication factors and verification recency—not merely re-asking a password that could just have been phished.

### 7.3. Managing authentication devices

When enrolling a new MFA factor/passkey, notify previously registered channels where appropriate. Write audit events with minimized internal device/factor IDs; never log private keys, OTPs, recovery codes, or credential material.

When compromise is suspected, inventory all enrolled factors, enrollment times, sources, and sessions created afterward.

## 8. Sessions and tokens: revoking issued access

### 8.1. Why changing passwords is not enough

A bearer session token can remain valid after the password hash changes. Thus compromise response must include **session revocation**.

| Component | Action on compromise |
| --- | --- |
| Server-side session | Delete/revoke sessions by account or session family |
| Refresh token | Revoke token family, not just the current access token |
| Access JWT | Enforce revocation/epoch or architecture-appropriate short TTL |
| API key | Rotate/revoke keys attackers may have created or stolen |
| OAuth grant | Revoke unauthorized grants/app authorizations |
| Remember-me token | Rotate/revoke persistent login tokens |
| Recovery token | Invalidate active reset/invitation/recovery tokens |

### 8.2. Credential version or session epoch

Designs can increment `credential_version` on every password change/reset and embed the version/epoch in sessions. On incoming requests, the system checks that the session's version matches the current version.

Pseudocode:

```text
session.credential_version = 12
account.credential_version = 13

if session.credential_version != account.credential_version:
    reject_session_and_require_reauthentication()
```

With stateless JWTs, epoch checks may require querying a cache/store or using an appropriate revocation mechanism. You cannot claim “all JWTs revoked” merely by updating a DB password if resource servers perform no revocation check whatsoever.

### 8.3. Races and consistency

In multi-region systems, nodes may read stale credential/session state from replicas or caches. On reset/compromise:

- Write revocation state to the authoritative source.
- Invalidate caches consistently.
- Check credential version/epoch on sensitive steps.
- Do not accept stale sessions during revocation propagation if policy mandates immediate revocation.
- Reconcile after outages/restores so revoked sessions are never resurrected.

## 9. Secure password reset and recovery

### 9.1. Reset does not mean “email a new password”

Secure flows use random, scoped, TTL-bound, single-use recovery tokens. Users choose a new password over TLS after verifying the token.

Steps:

1. Accept reset requests with public responses that do not disclose account existence.
2. Send links/codes via verified recovery channels.
3. Generate CSPRNG tokens bound to account/purpose/generation.
4. Store an appropriate verifier/digest; never log raw tokens.
5. On redemption, verify expiry, purpose, revocation state, and non-consumption.
6. Validate the new password and breached-password policy.
7. Hash with Argon2id or current KDF policy using a fresh salt.
8. Consume the token and update the credential in the same transaction.
9. Increment credential version and revoke sessions/refresh tokens per policy.
10. Send security notifications via verified channels.

### 9.2. Atomic one-time consumption

Two requests might redeem the same token concurrently. Consume tokens via transactions/conditional updates so only one succeeds.

```sql
-- Pseudocode; table/column names depend on actual schema.
UPDATE password_reset_tokens
SET consumed_at = CURRENT_TIMESTAMP
WHERE token_id = :token_id
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
RETURNING account_id, credential_generation;
```

In the same transaction, check the current generation and update the password hash. If zero rows return, the token is invalid. Never update the password first and check token consumption afterward.

### 9.3. Recovery channels also need protection

If the primary email is hijacked, sending reset links there helps attackers keep control. When changing recovery email/phone:

- Require strong re-authentication or step-up.
- Notify via the old channel where feasible and safe.
- Apply waiting periods/risk reviews for high-risk edits.
- Revoke old recovery tokens and review sessions.
- Maintain help-desk identity verification resistant to social engineering.

Never rely on easily guessed or publicly searchable security questions as sole proof.

## 10. Incident response workflow for suspected account compromise

A playbook should separate **containment**, **eradication**, **recovery**, and **follow-up**. Do not start by wiping logs or resetting every password without scoping; equally, do not delay containment while attackers remain active.

### 10.1. Response diagram

```mermaid
flowchart TD
    A[Alert or user report] --> B[Triage and verify signals]
    B --> C{Active threat present?}
    C -->|Yes| D[Contain: lock/step-up/revoke sessions]
    C -->|Unclear| E[Preserve evidence and increase monitoring]
    E --> D
    D --> F[Identify affected credentials, sessions, MFA, recovery, and privileges]
    F --> G[Reset passwords / revoke tokens / rotate relevant secrets]
    G --> H[Hunt for persistence and post-login actions]
    H --> I[Recover account via verified channels]
    I --> J[Monitor, notify, and post-mortem]
```

### 10.2. Step 1 — Verify and triage

Gather the minimum necessary evidence:

- Affected account/tenant and its privileges.
- Timestamps of logins, resets, MFA enrollments, and recovery edits.
- Categorized session/device/region/source data.
- Sensitive post-login actions.
- Credential types potentially exposed: passwords, hash DB, tokens, cookies, MFA factors, API keys.

Never ask users to send passwords, OTPs, recovery codes, or cookies to verify an incident.

### 10.3. Step 2 — Containment

Depending on risk severity:

- Revoke sessions and refresh token families.
- Temporarily disable the account or enforce step-up.
- Revoke anomalous API keys/OAuth grants/remember-me tokens.
- Invalidate active reset/invitation tokens if at risk.
- Halt ongoing sensitive actions or exports.
- Lock down recovery channels and MFA factors.

Containment must be audited, owned, and preserve needed evidence. Privileged accounts may require emergency/dual-control flows.

### 10.4. Step 3 — Rotate credentials and handle hashes

Choose the exact action for the situation:

| Situation | Action |
| --- | --- |
| Attacker knows password | Force new password choice via secure recovery; revoke sessions |
| Only hash DB exposed | Assess KDF/cost/password reuse; reset high-risk cohorts, monitor cracking/stuffing |
| Weak legacy hashes exposed | Prioritize resets/migration by risk; never merely rehash the same password |
| Pepper exposed | Key incident response, evaluate dependent records, rotate per design and force changes as needed |
| Session cookies stolen | Revoke sessions/tokens; reset password if credential exposure is also indicated |
| Recovery email hijacked | Recover channel first or use alternate verification; revoke reset tokens |
| MFA factor compromised | Remove unauthorized factor post-verification, re-enroll safe factor, revoke sessions |

If you only change cost by rehashing the **same password**, an attacker who knows the password can still sign in. If the attacker already holds a session, changing the password alone may not revoke that session.

### 10.5. Step 4 — Hunt for persistence

After changing passwords/revoking sessions, check for:

- Newly added MFA factors/passkeys.
- Altered recovery email/phone or forwarding rules.
- New API keys, OAuth grants, app passwords, or service accounts.
- Role/group/permission edits.
- New trusted devices/remember-me tokens.
- Other active sessions across regions/devices.
- Outbox/automations or scheduled tasks.

Fixing the initial credential while missing persistence lets attackers walk right back in through another door.

### 10.6. Step 5 — Recover and confirm with account owner

Verify the account owner over a secure channel, guide them to set a new password, configure MFA/passkeys, and review devices. Notifications must omit details that reveal exact internal defenses to attackers.

### 10.7. Step 6 — Post-recovery monitoring

Monitor over a risk-appropriate window:

- Login successes/failures and new session creations.
- Recovery channel/MFA changes.
- Repeated or anomalous password reset requests.
- New API keys/OAuth grants.
- Data exports or privilege modifications.
- Alerts from IdP, email providers, and devices if integrated.

## 11. Database hash breach: dedicated response

If the incident originates in the credential database, distinguish **database reads**, **backup leaks**, **pepper/key theft**, and **app compromise able to read passwords in memory**.

### 11.1. Assessment questions

1. Did attackers get an encrypted backup or a plaintext dump?
2. Which encoded password hashes and scheme/cost metadata were included?
3. Did every record have a unique salt, or were shared/legacy salts used?
4. Were peppers or KMS keys inside the same compromise boundary?
5. Did any logs/request bodies contain plaintext passwords?
6. Which hashes used MD5/SHA-1/raw SHA-256 or overly low costs?
7. Do users reuse passwords across other services?
8. Is there evidence attackers already cracked hashes and logged in?

### 11.2. Impact assessment

| Exposed data | Assessment |
| --- | --- |
| Argon2id hashes with proper cost and unique salts | Still guessable offline; higher cost, yet non-zero risk |
| Legacy bcrypt/scrypt/PBKDF2 | Evaluate exact costs, formats, and bounds |
| Fast unsalted or shared-salt hashes | Higher risk; prioritize remediation |
| Hashes + pepper | Protection depends on whether pepper remained isolated and secret |
| Plaintext request logs | Treat passwords as exposed; do not rely on KDFs to mitigate |
| Session/refresh tokens | Revoke tokens; password resets do not substitute |

### 11.3. Rehash-on-login after a breach

Rehash-on-login can upgrade legacy records **when users enter valid passwords**, yet should not be the sole response to a breach:

- If passwords are known exposed, require **password changes**.
- If weak hashes leaked and cracked passwords are unknown, assess resets by scope and risk.
- If attackers hold sessions, revoke sessions/tokens.
- If peppers leaked, manage the key lifecycle and dependent records.
- If request-body logs leaked passwords, change passwords rather than merely raising KDF costs.

Never batch-rehash by hashing old hashes. Never queue plaintext passwords for background migration.

## 12. Protecting high-privilege accounts

Admin, billing, security operator, and service owner accounts cause outsized damage if compromised.

### 12.1. Separate identities and privileges

- Use dedicated admin accounts for admin tasks.
- Enforce least privilege and time-bound elevated access.
- Require phishing-resistant MFA for sensitive operations.
- Enforce approval/dual control for key rotations, bulk exports, account recovery, and policy changes.
- Never share credentials across people or services.

### 12.2. Step-up and auditing

Each sensitive action should record:

- Acting person/identity and permission scope.
- Timestamp and categorized source/device.
- Proof that step-up succeeded (never log OTPs/private keys).
- Outcome and modified resource.
- Correlation/operation ID.

Audit events must never contain passwords, hashes, tokens, or private keys. Logs should be tamper-resistant per threat model.

### 12.3. Service accounts and machine credentials

Service accounts may lack interactive passwords yet hold secrets/API keys/certificates. On compromise:

- Identify the service, workload, and credential permissions.
- Rotate/revoke keys/certificates via rollouts avoiding unintended outages.
- Hunt for secrets in CI logs, environment dumps, and artifacts.
- Revoke tokens derived from the old credential.
- Audit lateral movement and data access.

Never put machine secrets into the password hash database just to share the users table.

## 13. Logging and telemetry during compromise investigations

Investigations need data, yet bad logging creates new incidents.

### 13.1. Never record secrets

Strictly avoid:

- Current/new passwords, temporary passwords, and confirmations.
- OTPs, recovery codes, reset/invitation tokens.
- Session cookies, bearer/refresh tokens, `Authorization` headers.
- Encoded Argon2id/bcrypt/scrypt/PBKDF2 hashes, salts, raw digests.
- Peppers, plaintext KMS keys, or private keys.
- Entire request bodies for login/reset/change endpoints.

Never compute `SHA256(password)` as a forensic fingerprint; fast digests can be guessed offline and correlate users.

### 13.2. Safe event schema

Synthetic example:

```json
{
  "event": "account.security.signal",
  "signal": "new_recovery_channel",
  "outcome": "step_up_required",
  "risk_band": "elevated",
  "region": "example-region",
  "correlation_id": "example-event-9d1"
}
```

Use only bounded enums and labels. Account identifiers needed for audits belong in access- and retention-controlled stores, never public metric labels.

### 13.3. Protecting the audit trail

- Separate read rights from edit/delete rights.
- Synchronize clocks and correlation IDs.
- Use append-only or suitable tamper-evident mechanisms.
- Set retention per purpose and regulation.
- Alert if the audit pipeline drops data or is modified.
- Never allow an operator suspected of compromise to wipe all evidence.

## 14. Preventing compromise in daily operations

### 14.1. Password policy

- Accept long passphrases and password managers.
- Block common/breached passwords via an evaluated mechanism.
- Avoid mechanical periodic forced password rotations without cause; require changes on compromise signals or risk policy.
- Avoid overly complex composition rules that push users into predictable patterns.
- Never truncate passwords; define technical bounds and Unicode profiles clearly.

### 14.2. Password storage

- Use Argon2id for new hashes where suitable, or environment-approved KDFs.
- Unique random salt per hash.
- Benchmark work factors against infrastructure, measuring RAM/CPU and concurrency.
- Store full encoded hashes with metadata.
- Verify via dedicated APIs; never rehash with a fresh salt to compare strings.
- Support `needs-rehash` and CAS-protected migrations after MATCH.
- Never create new hashes with plain MD5/SHA-1/SHA-256.

### 14.3. Account recovery

- Unguessable reset tokens, TTL, purpose binding, and one-time atomic consumption.
- Do not disclose account existence in responses.
- Step-up before changing recovery channels/MFA.
- Notifications to verified channels.
- Help desks trained and procedurally hardened against social engineering.

### 14.4. Session hygiene

- Proper cookie flags, TLS, and CSRF/XSS controls.
- Appropriate session lifetimes and refresh rotation.
- Revoke session/token families after resets/incidents.
- Check credential version/epoch.
- Re-authenticate for sensitive actions.

## 15. Sample playbooks by compromise type

### 15.1. Credential stuffing suspected

1. Confirm multi-account/source patterns against baselines.
2. Enable/tighten rate limits, bot controls, and risk-based step-up.
3. Do not mass-lock accounts solely by one shared IP.
4. Identify successful logins following mismatch waves.
5. Require password changes for accounts with exposure or unauthorized login evidence.
6. Notify users and monitor session/recovery edits.

### 15.2. Password/hash database exposed

1. Block source access and preserve evidence.
2. Identify hash schemes, costs, salts, backup copies, and pepper/key exposure.
3. Assess password reuse, known-breached passwords, and high-privilege accounts.
4. Force resets by risk scope; verify-then-rehash legacy records is only part of migration.
5. Revoke sessions/tokens if attackers may already have logged in.
6. Inspect backup/log replicas and fulfill notification obligations.

### 15.3. Session cookie stolen

1. Revoke the session ID and refresh token family.
2. Revoke other sessions if risk is high or sessions cannot be distinguished.
3. Audit actions taken from the compromised session and hunt for persistence.
4. Re-authenticate the account owner over a trusted channel.
5. Change the password if password+session theft is indicated.
6. Investigate XSS, malware, proxies/browser extensions, and cookie handling.

### 15.4. MFA/recovery takeover

1. Temporarily block factor/recovery edits and sensitive actions.
2. Verify the account owner via an independent flow, not the suspected compromised factor.
3. Remove unauthorized factors, re-enroll passkey/security key or MFA.
4. Revoke sessions and recovery tokens.
5. Check email forwarding, phone porting, or help-desk actions.
6. Monitor logins post-recovery.

## 16. Case exercises

### Scenario A: database uses Argon2id yet attacker still logs in

An account has a strong Argon2id password hash. An attacker successfully logs in from an unfamiliar device.

**Analysis:** The attacker likely got the password via phishing/credential reuse, or stole a session/token. Strong KDFs only make cracking hashes costly; they cannot stop an attacker who already knows the password. Check sessions, MFA, recovery, and post-login actions.

### Scenario B: rehashing without resetting an exposed password

A user's password appears in a breach corpus. The system only rehashes from bcrypt to Argon2id after login.

**Analysis:** The attacker still knows the plaintext password. Require choosing a new password, revoke sessions, and check reuse; rehashing upgrades storage only.

### Scenario C: password changed yet attacker's session stays valid

A user completes a password reset, yet the attacker keeps accessing the account via an old refresh token.

**Analysis:** Resets do not automatically revoke tokens. Revoke session/token families, check credential epochs, and ensure resource servers enforce revocation.

### Scenario D: MFA push spam

A user receives repeated unexpected pushes and finally taps Approve to stop the prompts.

**Analysis:** This looks like MFA fatigue. Rate-limit pushes, require number matching/context, alert, enforce phishing-resistant step-up, and provide deny/report flows. Once approved, revoke sessions and audit post-login actions.

### Scenario E: account recovery email altered

An unfamiliar email is added as a recovery channel, followed by a password reset request.

**Analysis:** Changing recovery channels is sensitive and requires step-up plus old-channel notifications. Pause the reset, verify the owner, revoke tokens, and investigate the session that made the change.

### Scenario F: password spraying across many IPs

IP limiters miss the attack because a botnet uses thousands of addresses; per-account limiters also stay below thresholds by testing one password per account.

**Analysis:** Correlate across account sets, source clusters, device signals, and time. Combine multi-dimensional rate limiting and risk-based step-up; avoid mass-locking accounts on a single heuristic.

### Scenario G: old hash backup leaks post-migration

Production has upgraded all accounts to Argon2id, yet an old snapshot containing low-iteration PBKDF2 hashes is exfiltrated.

**Analysis:** The snapshot still holds legacy hashes. Assess cracking risk, identify affected accounts/password reuse, and reset as needed. Production rehashing does not revoke leaked copies.

### Scenario H: reset token replayed after restore

The database is restored from a snapshot taken before a token was consumed; the token appears unused again.

**Analysis:** Reconcile security event ledgers/generations, invalidate uncertain tokens, and do not open traffic before the recovery gate. Token consumption must be atomic and one-time.

### Scenario I: attacker creates an API key for persistence

After compromising an admin account, an attacker mints a new API key. The team only resets the password and revokes web sessions.

**Analysis:** Persistence via the API key survives. Inventory keys/grants/service credentials, revoke unauthorized keys, and audit permission edits.

### Scenario J: help desk socially engineered

An attacker impersonates a user and asks support to reset MFA due to a “lost phone.”

**Analysis:** Recovery is part of authentication. Enforce multi-factor independent verification, approvals for sensitive accounts, audits, old-channel notices, and anti-social-engineering training.

## 17. Account security test matrix

| Scenario | Expected outcome |
| --- | --- |
| Multiple mismatches on one account | Capped rate limit/backoff, no indefinite lockout |
| Spraying across many accounts | Detection correlates, alerts, and applies controlled step-up |
| Credential stuffing from automation | Bot/risk controls and breached-password response |
| Login succeeds from new device | Risk evaluation, notification/step-up per policy |
| MFA push spam | Limits, number matching/context, audit |
| Expired/consumed reset token | Rejected, credential unchanged |
| Two requests redeem same token | Only one transaction succeeds |
| Successful password reset | New hash, credential version incremented, sessions/tokens revoked per policy |
| Revoked session cookie | Subsequent requests rejected at resource server |
| Old refresh token replayed | Token family revoked or reuse detected |
| Recovery email changed | Step-up, old-channel notification, audit |
| New MFA factor added | Step-up and event/notification |
| Hash DB exposed | Incident workflow assesses KDF/cost/pepper and reset scope |
| KDF OOM | Fail closed, no fallback to fast hash |
| Malformed/unknown hash scheme | No arbitrary fallback, recovery path |
| Rehash-on-login | Only after MATCH, fresh salt, CAS |
| Known password yet rehashed | Still requires password change; rehashing is not treated as containment |
| Account disabled | Old sessions lose access |
| Backup restore rollback | Password/token/session revocations reconciled |
| Logs/APM | Zero passwords/hashes/OTPs/tokens/cookies |
| Admin actions | Step-up/dual control and audit |

### 17.1. Testing the no-secret-logging rule

Use fake canaries:

```text
TEST_ONLY_PASSWORD_DO_NOT_LOG_5e91
TEST_ONLY_RESET_TOKEN_DO_NOT_LOG_4c22
TEST_ONLY_SESSION_DO_NOT_LOG_8a70
```

Send them through login/reset/session tests and confirm none appear in application logs, proxy logs, APM, traces, error trackers, or collectors. Never use production secrets as canaries.

## 18. Account compromise defense and response checklist

- [ ] Categorize credential, session, recovery, MFA, database, and application compromises.
- [ ] Use dedicated password KDFs; Argon2id for new hashes where suitable, unique salts, and benchmarked costs.
- [ ] Never use MD5/SHA-1/raw SHA-256 for passwords; never encrypt passwords reversibly.
- [ ] Verify against stored encoded hashes; never rehash with a new salt and compare strings.
- [ ] Implement `needs-rehash`/migrations with allowlists and CAS; never treat rehashing as password reset.
- [ ] Multi-dimensional rate limiting, capped backoff, and KDF concurrency controls.
- [ ] Detect brute force, password spraying, and credential stuffing via correlated signals.
- [ ] Deploy MFA/passkeys; prefer phishing-resistant methods for sensitive accounts.
- [ ] Enforce step-up before changing passwords, recovery channels, MFA factors, API keys, or permissions.
- [ ] Protect reset/invitation tokens with CSPRNG, TTL, purpose binding, and atomic one-time consumption.
- [ ] Revoke sessions, refresh token families, remember-me tokens, and OAuth/API credentials on compromise.
- [ ] Use credential version/session epoch where centralized revocation is needed; check multi-region consistency.
- [ ] Inspect recovery channels and persistence after recovering an account.
- [ ] Never log passwords, hashes, salts, peppers, OTPs, reset tokens, cookies, or request bodies.
- [ ] Maintain tamper-resistant audit trails with least-privilege access.
- [ ] Maintain incident playbooks for credential stuffing, hash breaches, session theft, and MFA/recovery takeover.
- [ ] When plaintext passwords leak, require password changes; rehashing the same password is not enough.
- [ ] When hash DBs/backups leak, assess scheme/cost, pepper/key exposure, password reuse, and backup copies.
- [ ] Database restores must reconcile password changes, account disablements, token consumptions, and session revocations.
- [ ] Test one-time tokens, races, CAS, session revocation, KDF resource errors, and zero-secret logging.
- [ ] Monitor post-incident and hunt for persistence such as API keys, OAuth grants, MFA factors, and recovery edits.

**Conclusion:** **Account compromise** goes far beyond a guessed password. Attackers can hijack sessions, MFA, recovery channels, API keys, or exploit leaked backups and databases. Password hashing with **Argon2id, bcrypt, scrypt, or PBKDF2**, unique salts, and appropriate work factors mitigates offline guessing, yet cannot block phishing, credential stuffing with known passwords, or token replay. Protecting accounts requires combining **behavioral detection, rate limiting, MFA/passkeys, session revocation, secure recovery, secret-free logging, and tested incident response**. When responding to compromise, replace the exposed secrets, revoke all issued access, and eradicate persistence so the attacker cannot return.
