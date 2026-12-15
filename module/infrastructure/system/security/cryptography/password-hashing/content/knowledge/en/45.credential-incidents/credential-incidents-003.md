# Forced password reset

When a credential incident occurs, operations teams must decide which accounts need to change their passwords, when to block logins with old passwords, and how to revoke previously issued sessions. **Forced password reset** is a response measure with direct user impact: the system flags accounts within the risk scope, requires setting a new password before continuing to use password-based authentication, and handles sessions and tokens that may have been compromised.

This lesson **"Forced password reset"** belongs to the **Credential incidents** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. It focuses on evidence-based decision making, accurately scoping affected account cohorts, implementing secure reset flows, assessing risk when password hashes are exposed, and coordinating the revocation of sessions, refresh tokens, API keys, or related credentials.

> **Principle:** Force a reset when there is evidence or credible grounds indicating that passwords in scope may have been exposed, guessed, or used without authorization. Resets must accompany containment and revocation of active access; merely changing passwords while leaving stolen sessions active does not fully resolve the incident.

## 1. What is a forced password reset?

A forced password reset is a security state applied to an account or group of accounts. While this state is active:

- Users cannot continue logging in with their current password.
- The system directs them through an identity recovery and new password setup flow.
- New passwords are stored using password hashing compliant with current policy.
- Associated sessions, refresh tokens, or related credentials are revoked per the incident scope.
- The system records the remediation state to support investigation, auditing, and reporting.

This measure typically follows password leaks, database hash exposures, phishing capable of capturing passwords, successful credential stuffing, malware/keyloggers, or application bugs that expose passwords.

### 1.1. Distinct actions that must be coordinated

| Action | Purpose | Replaces forced reset? |
| --- | --- | --- |
| Forced password reset | Prevents use of old password and requires setting a new one | Primary action when passwords are at risk of exposure |
| Revoke sessions | Terminates previously authenticated sessions | No; sessions may remain valid even after password change |
| Revoke refresh tokens | Prevents minting new access tokens from old refresh credentials | No; must be done in parallel when token exposure is possible |
| Revoke API keys | Terminates access using affected keys | No; API keys are not replaced by a password reset |
| Rotate service credentials | Replaces secrets for workloads/service identities | No; requires separate procedures for machines and services |
| Disable account | Blocks all access during investigation | May be needed in severe situations, but has broader impact |
| Rehash-on-login | Upgrades hash cost/format after verifying correct password | No; does not invalidate old passwords |

**A password reset does not automatically revoke all sessions.** An application must implement session versioning, token family revocation, or an equivalent revocation list so credentials issued before the incident cannot continue to be used.

### 1.2. Distinguishing forced resets from routine password changes

Routine password changes are user-initiated, typically starting from an active valid session and often requiring the current password or step-up authentication.

Forced resets are organization-initiated under an incident policy. Users may be required to verify via email, MFA, recovery codes, or identity support procedures. If the old password is considered exposed, that password should not be relied upon as the sole proof authorizing a reset.

## 2. When is a forced reset necessary?

Decisions must be based on the type of data exposed, the attacker's ability to use the credential, and the scope of related accounts. Not every login alert requires resetting all users.

### 2.1. Cases that typically require a forced reset

| Signal / incident | Scope to examine | Handling approach |
| --- | --- | --- |
| Plaintext passwords appear in logs, traces, crash dumps, or tickets | All accounts whose passwords appear in that data | Force reset immediately for exposed cohort; revoke related sessions |
| Database containing password hashes accessed without authorization | Accounts with records in the copied snapshot/dump | Assess KDF, parameters, pepper, and duration attacker held data; may force reset depending on severity |
| Passwords captured via phishing/keylogger | Affected users, device groups, or tenants | Force reset exposed passwords, revoke sessions/tokens, and remediate endpoints |
| Successful credential stuffing | Accounts showing login activity with reused credentials | Reset compromised or high-risk accounts; investigate password source |
| Passwords sent to wrong endpoint/recipient due to app bug | Affected accounts and time window | Contain faulty flow, identify cohort, and force reset |
| Secret backup containing decryptable or plaintext password data | Cohort present in exposed backup | Handle as corresponding credential exposure incident |
| Pepper or key protecting passwords exposed | Records dependent on that key | Assess offline verification capability; apply reset/rotation per threat model |

### 2.2. Cases requiring investigation before mass reset

- An IP generates many failed login attempts with no successful logins.
- A user logs in from a new device or location, but MFA and other signals appear normal.
- A threat intelligence alert has not confirmed that passwords for this specific service were leaked.
- A log file contains usernames but no passwords or tokens.
- An anomalous database query has not been proven to have extracted credential data.

In these cases, rate limiting, step-up authentication, revoking specific account sessions, or heightened monitoring may be warranted. Do not default to resetting all users based on a single isolated indicator.

### 2.3. Decision matrix

| Evidence level | Example | Recommended action |
| --- | --- | --- |
| Confirmed plaintext password exposure | Secrets appear in public logs | Immediately force reset for the identified cohort |
| Confirmed hash store exfiltration | Copy of hash database outside control boundary | Incident commander assesses entire cohort and decides resets by severity; consider broad forced reset |
| Confirmed compromise of specific accounts | Anomalous sessions/tokens and unauthorized actions | Revoke sessions/tokens, reset affected accounts, investigate spread |
| Suspected credential reuse | Credential stuffing matches on some accounts | Reset confirmed/high-risk accounts; strengthen protection on remaining accounts |
| Weak signals only | Failed logins increase without matches | Investigate and protect online; insufficient basis for mass reset |

This is a decision framework, not a substitute for incident policy, legal requirements, or accountable owner judgment. If the organization has notification obligations or mandatory timelines, the incident commander must coordinate with legal/privacy and security leadership.

## 3. Determining the scope of affected accounts

Resetting the right cohort is as important as resetting quickly. Too narrow a scope leaves accounts exposed; too broad a scope causes disruption, spikes KDF load, strains support, and erodes user trust.

### 3.1. Based on evidence and timelines

Determine:

1. Which data was exposed: plaintext passwords, hashes, salts, peppers, reset tokens, session tokens, or API keys.
2. The time window during which the data was accessed.
3. Involved systems, tenants, regions, databases, backups, or log streams.
4. Accounts with records in that data source.
5. Whether accounts changed their passwords after the exposure point.
6. Whether credential reuse or suspicious session activity occurred after that point.

Do not use detection time alone as the start time. The attacker may have accessed data before the alert triggered; establish the earliest plausible compromise.

### 3.2. Building the cohort

A cohort should be defined using reproducible criteria, for example:

- Account IDs with credential records in the stolen snapshot.
- Accounts belonging to tenants running the buggy application version.
- Accounts that logged in through an exposed endpoint within a defined time window.
- Accounts with API keys or session families created during the compromise window.

Prefer internal IDs and audited queries. Avoid exporting email/password lists into uncontrolled files just to coordinate resets.

### 3.3. Justified exclusions

An account may not need a reset if there is clear evidence that:

- The password was changed after the compromise time and the new credential store was unaffected.
- The account has no password credential in the exposed system.
- Related data was encrypted or protected in a way that renders it unusable by the attacker, and security review confirms low risk.

Exclusions must document criteria and approvers. Do not exclude an account merely because the user has not logged in since the incident.

### 3.4. Separating users, admins, and service identities

Not all credentials should be treated identically:

- Interactive users: passwords, MFA, recovery channels, sessions.
- Admins/privileged users: prioritize containment, step-up, out-of-band verification, and session/token revocation.
- Service accounts: secrets/API keys/certificates, workload identities, rotation, and deployment.
- Vendor/partner identities: coordinate with owners and verified communication channels.
- Emergency/break-glass accounts: special procedures, verify fallback access and auditing.

Resetting user passwords does not rotate service account secrets. Each identity type must have its own credential inventory and owner.

## 4. Assessing password hash exposure incidents

Password hashing is designed to slow down offline password guessing. However, a stolen hash store is still a credential incident: attackers can test password candidates without being constrained by login endpoint rate limits.

### 4.1. Information to collect

- Algorithm: Argon2id, bcrypt, scrypt, PBKDF2, or legacy algorithms.
- Cost parameters per record.
- Whether salts are unique per password and sufficiently random.
- Whether password inputs were truncated/normalized differently across versions.
- Whether a pepper was used and whether the key was exposed alongside the database.
- Whether backups, replicas, exports, or logs contain the same data.
- Earliest point the attacker could have obtained the data and how long they held a copy.

### 4.2. Strong KDFs reduce risk but do not erase the incident

Argon2id with appropriate memory/time costs, unique random salts, and proper implementation raises offline guessing costs. bcrypt, scrypt, and PBKDF2 can also protect password stores if configured properly for the policy and environment.

However:

- Weak passwords can still be guessed.
- Legacy hashes with low costs are easily prioritized first.
- Password reuse means a password guessed on one service can unlock another.
- Salts are not secret and do not stop offline guessing; they prevent reusing precomputation/rainbow tables across identical salts.
- Peppers only help when attackers do not obtain the key and keys are managed properly.

You cannot conclude "hashes are safe so no reset is needed" solely from the algorithm name. You must evaluate parameters, password population, key exposure, and how long the attacker has had the data.

### 4.3. Assessment by cohort and profile

| Record | Risk factors | Questions to answer |
| --- | --- | --- |
| Current Argon2id profile | Memory/time cost, password strength | How many candidates can an attacker test within a plausible budget? |
| Legacy Argon2id | Lower cost than current policy | Should resets or post-verification rehashes be prioritized? |
| bcrypt | Cost and historical input length limits | Were long passwords truncated by the implementation? |
| scrypt | `N`/`r`/`p` and memory caps | Are there weak profiles or parsers allowing excessive cost? |
| PBKDF2 | PRF and iterations | Are iterations low compared to current policy? |
| Custom/fast hash | Lacks proper password KDF | Treat as critical risk; requires reset and migration plan |

If an attacker has the hash store without the pepper, the risk differs from obtaining both. If the key/pepper was exposed, assessment must account for the attacker's ability to verify candidates offline without that secret layer.

### 4.4. Do not "upgrade" exposed hashes by re-hashing the hash string

You cannot turn an old hash into a new hash equivalent to the original password by wrapping the encoded hash in Argon2id. Doing so turns the encoded hash into a surrogate password and can produce new credentials with incorrect semantics.

Valid approaches:

- After the user proves the old password is correct and policy permits, hash the entered password using the new profile.
- Force the user to set a new password through a secure recovery flow.
- Invalidate old password credentials if they are no longer permitted for verification.

Never ask users to send passwords via email, chat, or support for "manual rehashing."

## 5. Account state model during forced resets

Reset state should be stored explicitly, versioned, and audited. Avoid relying solely on a UI prompt or temporary frontend flag.

### 5.1. Minimum states

Example logical states:

| State | Meaning | Password login |
| --- | --- | --- |
| `ACTIVE` | Account operating normally | Allowed after verification and other controls |
| `RESET_REQUIRED` | Must complete reset before using password | Application session issuance blocked |
| `RECOVERY_PENDING` | Undergoing identity verification/recovery | Only limited recovery flow allowed |
| `DISABLED` | Account disabled due to incident or administrative decision | Disallowed |
| `ACTIVE_AFTER_RESET` | Reset complete and new credential saved | Allowed per policy |

This is an example model; systems may use a different state machine. What matters is backend enforcement across all login, refresh, and token exchange paths.

### 5.2. Reset flags must tie to credential versions

A design may store:

- `password_version` or `credential_version`.
- `password_reset_required_at`.
- `password_reset_incident_id` or internal reference.
- `password_changed_at`.
- `session_epoch` or `tokens_valid_after`.

When forcing a reset, increment the appropriate version/epoch and mark password reset required. When the reset succeeds, update the password hash and version in a consistent transaction.

Do not expose sensitive incident IDs or detailed investigation data in user responses if doing so could reveal investigation scope.

### 5.3. Atomic updates

Resets must avoid half-completed states:

1. Verify the recovery proof is still valid and unused.
2. Compute the new password hash under current policy.
3. Within a transaction, check that version/state has not changed unexpectedly.
4. Store the new hash, clear reset-required, and increment credential/session version.
5. Atomically mark the recovery token as consumed.
6. Emit an audit event containing no passwords, hashes, or tokens.
7. After commit, revoke or invalidate old sessions/tokens per design.

If the transaction fails, do not mark the token consumed before knowing whether the credential update succeeded. If the DB cannot atomically update all records, design an explicit saga/state flow with idempotent retries.

## 6. Secure forced reset flow

A reference flow:

```mermaid
flowchart TD
    A[Incident confirmed] --> B[Identify cohort]
    B --> C[Flag RESET_REQUIRED]
    C --> D[Revoke sessions and refresh tokens]
    D --> E[Notify via verified channel]
    E --> F[User opens recovery flow]
    F --> G[Verify recovery proof]
    G --> H{Proof valid and unused?}
    H -- No --> I[Reject and log safe audit]
    H -- Yes --> J[Set new password]
    J --> K[Hash per current policy]
    K --> L[Atomic update credential and token]
    L --> M[Revoke remaining credentials / update epoch]
    M --> N[Account active per policy]
```

### 6.1. Flag accounts before sending notifications

Once the incident decision is made:

- Record the cohort list or reproducible query criteria.
- Set `RESET_REQUIRED` in the backend.
- Block password logins from issuing sessions.
- Revoke sessions/refresh tokens per approved scope.
- Only then send instructional notifications.

If emails are sent before flagging accounts, users can continue logging in with old passwords during that gap. In an active incident, this ordering leaves an exposure window open.

### 6.2. Do not lock out the recovery path

`RESET_REQUIRED` should not mean blocking every request. Users must still reach the recovery flow, verify their identity, and set a new password. Distinguish:

- Password login: blocked.
- Recovery endpoint: allowed with rate limiting and token proof.
- MFA/recovery methods: enforced per policy, not automatically bypassed.
- Admin/support override: controlled, audited, and step-up verified.

### 6.3. Do not issue full sessions before reset completion

If the recovery flow needs a temporary session for navigation, use a recovery context with least privilege, short TTL, and restricted scope. Do not issue full access tokens and rely only on the frontend to prompt for a reset.

## 7. Recovery tokens and reset links

Reset links are bearer credentials: anyone holding the token can complete recovery if no additional verification step exists. Therefore, tokens must be protected like login secrets.

### 7.1. Token generation

- Use the platform's CSPRNG.
- Provide sufficient entropy; random tokens of at least 128 bits, commonly 256 bits.
- Do not use timestamps, usernames, account IDs, or predictable UUIDs as the sole secret.
- Bind tokens to the account, purpose, incident/cohort, and expiration time.
- Make each token single-use.

Illustrative token format example:

```text
reset_token = BASE64URL(CSPRNG(32 bytes))
```

This is a structural example; use your runtime's CSPRNG API and safe encoding. Never implement your own random number generator.

### 7.2. Storing tokens securely

Plaintext tokens do not need to be stored in the database. Store a digest/HMAC of the token so when a user submits it, the system recomputes and compares:

- Token digest/HMAC.
- Internal Account ID.
- Purpose = `password-reset`.
- Incident/cohort reference.
- `expires_at`.
- `consumed_at` or consumed status.
- Credential version at the time the token was issued.

If using an HMAC key, manage the key in a secret manager/KMS with a rotation process. Never log tokens or URLs containing tokens.

### 7.3. TTL and one-time use

Set a short TTL aligned with the threat model and recovery experience; no single value fits every system. When a token expires, users request a new one through the same rate-limited flow.

Tokens must be consumed atomically. Two concurrent requests must not both use one token to reset twice. Use transactions, conditional updates, or compare-and-swap so only one request wins.

### 7.4. Preventing token leaks via URLs

Reset URLs can appear in:

- Reverse proxy / access logs.
- Browser history.
- `Referer` headers when pages load third-party resources.
- Analytics, session replay, or crash reporting.
- Email security scanners and link previews.
- Screenshots or support tickets.

Mitigate risk by:

- Using HTTPS.
- Loading no third-party scripts/analytics on sensitive reset pages.
- Setting `Referrer-Policy: no-referrer`.
- Redacting query/path tokens from proxy, APM, and application logs.
- After verifying the token, exchanging it for a restricted recovery session and stripping the token from the URL via a safe redirect.
- Never placing tokens in fragments/queries that clients forward to third-party services.

### 7.5. Preventing CSRF and replay

Recovery flows require CSRF protection suited to the application model. A reset token proves possession of the link, but does not automatically protect subsequent requests. Use appropriate CSRF tokens/origin checks, `Secure`, `HttpOnly`, `SameSite` cookies, and method/content-type validation.

Never allow `GET` requests to execute password changes. Email scanners may automatically open links; `GET` should only display a confirmation page or initiate a step that does not consume the token. The final reset action must be an explicit `POST` confirmation.

## 8. User verification and preventing account enumeration

### 8.1. Reset request responses must be generic

When a user requests a reset, the response should not reveal whether an account exists or whether it belongs to the incident cohort.

Example:

```text
If the account is eligible, instructions will be sent through
the registered contact channel. Otherwise, check your details
or contact support.
```

This text is an example. Keep response codes, bodies, and behavior sufficiently uniform between existing and non-existing accounts where feasible, while preventing unbounded notification flooding.

### 8.2. Verifying recovery channels

Email/phone channels must be evaluated against the threat model:

- If the email account may have been compromised, email reset alone is insufficient assurance.
- If MFA was phished or the device is malware-controlled, do not assume existing MFA remains safe.
- Recovery codes should be single-use and revocable.
- For privileged accounts, out-of-band verification or two-person approval may be necessary.

### 8.3. Do not rely on old passwords when they are exposed

In routine password change flows, entering the current password is a useful re-auth measure. In forced reset incidents where passwords may be exposed, the old password should not be the sole proof. Use independent recovery proofs and appropriate step-up checks.

### 8.4. Accounts lacking a recovery channel

Do not create shared temporary passwords for groups of users and do not send new passwords via email/chat. Route to an identity support process featuring:

- Evidence checks appropriate to the account type.
- Verification via a contact channel known prior to the incident.
- Auditing of the handler and override reason.
- Time/permission limits on the recovery context.
- Escalation procedures for admin/privileged identities.

Do not over-collect identity documents or sensitive data unnecessarily for verification goals.

## 9. How should new passwords be stored?

Once the recovery proof is valid, the new password is processed under current password storage policy.

### 9.1. Hash using a password KDF

- Prefer Argon2id where environments and libraries provide proper support.
- Use a unique random salt for each password.
- Select memory/time/parallelism based on benchmarks and security policy.
- Store encoded hashes containing algorithm/version/parameters to enable verification and upgrades.
- Never use reversible encryption so passwords can be sent back to users.
- Never log passwords, salts, hash outputs, or tokens.

If bcrypt, scrypt, or PBKDF2 must be used for compatibility/compliance, use a security-reviewed configuration with an upgrade path.

### 9.2. Checking for weak or breached passwords

During the reset flow, check new passwords against common/breached password lists using privacy-preserving methods. Do not send plaintext passwords to external services without a data and legal review.

Encourage long passphrases and allow password managers and pasting. Avoid rigid composition rules that push users toward predictable passwords. Do not mandate arbitrary periodic rotations after an incident is resolved unless policy or risk requires it.

### 9.3. Unicode and length

Maintain consistent semantics across registration, login, and reset:

- Do not silently truncate input.
- Enforce reasonable byte/code-point limits for DoS defense while still permitting long passphrases.
- If normalizing Unicode, apply identical rules across all flows and verify with compatibility tests.
- Do not trim or transform passwords in unexpected ways.
- For bcrypt, explicitly handle implementation input limits and avoid divergent behavior between reset and login.

### 9.4. Do not reuse old credentials

After reset, the new hash must represent the new password. Do not reuse old encoded hashes, old salts, or shared temporary passwords. If password history is enforced, store only appropriate verifiers per policy; never store plaintext history.

## 10. Revoking sessions, refresh tokens, and other credentials

Changing a password does not automatically invalidate already-issued access tokens. All related access paths must be addressed.

### 10.1. Session cookies

When forcing a reset:

- Revoke server-side sessions or increment `session_epoch`.
- Delete or flag session store records by account/cohort.
- Check session validity on every sensitive request.
- Expire client cookies where possible, but do not rely solely on cookie deletion.
- Prevent stale backups or caches from restoring old sessions.

If sessions are stateless JWTs, a version/epoch strategy, denylist, or short TTL combined with refresh revocation is needed. Signed JWTs do not disappear just because the password hash changed.

### 10.2. Refresh token families

Revoke affected refresh token families. When token rotation is used, detect reuse of old tokens and revoke the entire family per policy. Ensure the refresh endpoint checks credential/session epoch or revocation state.

### 10.3. Access tokens

If access tokens are long-lived and resource servers do not perform centralized state checks, they can continue working until expiration. Assess:

- Current TTL.
- Whether introspection or revocation checks exist.
- Whether `credential_version`/`session_epoch` claims exist and are enforced by resource servers.
- Whether immediate revocation across all regions is possible.

Do not claim "everything is revoked" if only refresh tokens were deleted while access tokens remain valid for hours.

### 10.4. API keys, personal access tokens, and OAuth grants

Credential stuffing or database incidents can affect standalone tokens. Determine which tokens are stored where, their scopes, owners, and access windows. Revoke/rotate potentially exposed tokens; require integrations to generate new tokens through secure admin flows.

Do not display new secrets repeatedly. Display once upon issuance and instruct updating secrets in consuming systems.

### 10.5. Service accounts and workload identities

Service identities generally cannot reset passwords via email. Execute a coordinated rotation:

1. Identify service owners and dependencies.
2. Issue new secrets/keys/certificates in the secret manager or workload identity provider.
3. Update consumers and roll out changes.
4. Verify traffic uses the new credentials.
5. Revoke old credentials.
6. Monitor for errors and maintain a controlled rollback plan.

Do not reset a service account with a shared temporary password; do not leave old and new credentials active indefinitely.

## 11. Notifying users during an incident

Notifications must clearly state actions, deadlines, and support channels, while not disclosing investigation details beyond what is necessary.

### 11.1. Content to include

- Why users need to act, at a publishable level of detail.
- Required steps: open the official site, verify identity, and set a new password.
- That sessions or devices may have been signed out.
- Guidance to review MFA/recovery methods.
- Official support channels and how to recognize phishing.
- Actions the organization has taken: blocking old passwords, revoking sessions/tokens within scope.
- Deadlines if an actual cutoff applies.

### 11.2. Notification channels

Prefer verified channels, plus a secondary channel for high-risk groups. Do not rely solely on email if email itself may be compromised. Combine post-login banners within a recovery context, in-app notifications, published hotlines, or tenant administrator outreach.

### 11.3. Avoiding creating phishing opportunities

- Never ask users to reply to emails with passwords.
- Never ask for MFA codes, recovery codes, or session cookies.
- Do not use shortened links or lookalike domains.
- State the official domain so users can type it themselves if they distrust links.
- Remind users that support never needs passwords or one-time codes.

### 11.4. Notification example

```text
Subject: Password reset required to protect your account

We are addressing a credential-related security incident
and require you to set a new password before your next use.

Please open our app directly or navigate to our known official domain,
then follow the account recovery instructions. You may need to
sign in again on your devices after completing the reset.

Never share your password, MFA codes, or recovery codes over email or chat.
If you need assistance, use the support channels published inside the app.
```

Tailor the wording to confirmed facts. Do not state that plaintext passwords were exposed if evidence only shows the hash store was accessed.

## 12. Forced reset response runbook

A runbook helps teams execute steps in the right order and avoid missing sessions/tokens.

### 12.1. Preparation

1. Open an incident record and designate an incident commander.
2. Confirm the type of credentials/data affected.
3. Record the earliest plausible compromise timestamp.
4. Define the cohort and evidence sources.
5. Assess severity, blast radius, and notification obligations.
6. Finalize actions: which cohorts to reset, what to revoke, which accounts to disable.
7. Confirm capacity for reset traffic and KDF workloads.
8. Prepare support playbooks and notifications.

### 12.2. Containment

- Patch or disable the endpoint/feature leaking credentials.
- Revoke attacker access and contain source systems.
- Close access paths to exposed logs/backups/databases.
- Flag the cohort as `RESET_REQUIRED`.
- Block logins with old passwords for the cohort.
- Revoke sessions, refresh tokens, and other credentials within scope.
- Preserve evidence needed for investigation; avoid destroying logs or forensic copies.

### 12.3. Recovery

- Open the tested recovery flow.
- Rate limit requests and cap KDF concurrency.
- Send notifications by cohort and priority.
- Verify recovery proofs and MFA/recovery channels.
- Hash new passwords per policy.
- Consume reset tokens atomically.
- Update credential/session versions.
- Revoke old tokens and confirm no refresh path remains.
- Monitor completion rates, errors, and unintended lockouts.

### 12.4. Post-recovery

- Confirm every account in the cohort has reset or has an approved disposition.
- Investigate incomplete accounts and support channels.
- Audit remaining active sessions/tokens.
- Monitor for credential stuffing, phishing, and login anomalies post-incident.
- Confirm backups/replicas/exports no longer retain attacker access paths.
- Finalize timeline, root cause, impact, and corrective actions.

## 13. Capacity and operations during a broad reset wave

Mass forced resets can generate bursts in logins, emails, recovery tokens, DB writes, and password hashing. An unprepared reset wave can trigger a self-inflicted outage.

### 13.1. Load forecasting

Estimate:

- Number of accounts in the cohort.
- Completion rate in the first hour / first day.
- Reset token issuance/verification rate.
- New hashes per second.
- Retry, token expiration, and support-assisted recovery rates.
- Load on MFA, email/SMS providers, DB, Redis, and session stores.

Do not assume all users reset simultaneously. Nevertheless, test for bursts when notifications go out in bulk or when users return at the start of the workday.

### 13.2. KDF limits

New password hashes must adhere to the approved policy. Place semaphores/bounded queues around hash operations and rate limit the recovery endpoint. Separate quotas for normal logins, resets, and admin-assisted recovery if needed, while keeping total budget within instance RAM/CPU limits.

Do not reduce work factors for a reset wave just to boost throughput. If capacity is insufficient, batch notifications, scale infrastructure, queue **email notifications**, and throttle recovery pace. Never put plaintext passwords into queues.

### 13.3. Idempotency and retries

Users may click links multiple times, refresh pages, or resend requests over flaky networks. Use idempotency and state machines to:

- Prevent consuming a token twice.
- Prevent competing password updates.
- Prevent sending unbounded emails/SMS.
- Allow requesting a new token when the previous one expires.
- Return generic responses that do not disclose account state.

### 13.4. Batching and prioritization

Roll out by cohort, tenant, or region, while maintaining one consistent security policy. Prioritize admin/privileged accounts or accounts showing signs of compromise per the incident commander. Never let high-risk accounts keep using old passwords just to reduce support load.

## 14. Auditing, logging, and telemetry

Auditing must suffice to reconstruct events without creating another secret store.

### 14.1. Events to log

- Incident/cohort reference.
- Internal Account ID or controlled pseudonymous ID.
- Timestamp when `RESET_REQUIRED` was set.
- Session/refresh token revocation outcomes.
- Reset token issued/expired/consumed (without logging the token).
- Recovery proof type and result without leaking secrets.
- Password hash update success/failure.
- Credential/session version changes.
- Support/admin overrides and approvers.

### 14.2. Never log

- Old or new passwords.
- Encoded password hashes, salts, or peppers.
- Full reset URLs or reset tokens.
- MFA codes / recovery codes.
- Session cookies, access tokens, or refresh tokens.
- Full request bodies containing credentials.

### 14.3. Aggregate metrics

| Metric | Purpose |
| --- | --- |
| `credential_reset_required_total` | Number of accounts flagged per cohort |
| `credential_reset_completed_total` | Number of completed resets |
| `credential_reset_failed_total` | Recovery/reset failures |
| `credential_reset_token_issued_total` | Number of tokens issued |
| `credential_reset_token_rejected_total` | Invalid/expired/consumed tokens |
| `credential_session_revoked_total` | Session revocation outcomes |
| `credential_refresh_revoked_total` | Refresh token family revocation outcomes |
| `credential_reset_kdf_duration_seconds` | Duration to hash new passwords |
| `credential_reset_queue_wait_seconds` | Wait time for KDF admission |

Labels should only be bounded values such as cohort type, operation, outcome, region, or profile ID. Never attach emails, usernames, account IDs, tokens, or hashes as metric labels.

## 15. Access control and approvals

Forcing resets is a high-impact action. Triggering permissions must be restricted and audited.

### 15.1. Separation of duties

- Incident commander decides scope and timing per policy.
- Security engineer executes containment and configuration.
- Identity/platform owner verifies state, token, and session semantics.
- Support handles difficult recoveries without viewing passwords.
- Legal/privacy/comms engage when notifications or legal obligations apply.

### 15.2. Two-person approval

For tenant-wide resets, privileged identities, or broad actions, consider two-person approval. Approvals should verify:

- Cohort query/version.
- Expected account count.
- Login/session/API impact.
- Recovery channel readiness.
- Capacity and support readiness.
- Rollback/exception plan.

Do not allow a single support account to unilaterally clear `RESET_REQUIRED` for itself or a group of admins without auditing.

### 15.3. Break-glass

Break-glass accounts must have dedicated recovery paths, be stored securely, monitored closely, and tested periodically. When an incident impacts the identity provider or recovery channel itself, ensure an independent approved administrative path remains available.

## 16. Rollback and exception handling

Once old passwords are potentially exposed, do not roll back by allowing old passwords to log in again just to reduce support load.

### 16.1. Technical rollback

If a new recovery flow fails:

- Disable the new rollout or revert to a compatible code version.
- Keep the `RESET_REQUIRED` state for the cohort.
- Restore the tested recovery flow.
- Do not clear reset markers or re-enable old passwords.
- Check issued tokens and consumption states to prevent replay.

### 16.2. Accounts flagged in error

If a cohort query error is discovered:

1. Stop expanding the cohort.
2. Precisely identify mistakenly affected accounts.
3. Verify whether their passwords/sessions are genuinely safe.
4. Obtain approval before clearing reset-required.
5. Communicate transparently and assist users who were signed out.
6. Document root cause and preventive measures.

Never bulk-clear flags with an unconditioned or unaudited command.

### 16.3. Users who do not complete reset

Under incident policy, accounts may remain blocked from password login until reset completion. Reminders can be sent via verified channels, but do not extend old tokens indefinitely. Important accounts require escalation to owners/support.

## 17. Common mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Changing passwords without revoking sessions | Attackers retain old sessions | Increment epoch / revoke sessions and refresh tokens |
| Resetting all accounts on a weak alert | Widespread disruption and loss of trust | Base decisions on evidence and cohorts |
| Resetting only the account that reported the incident | Misses other accounts in the blast radius | Query cohorts by data source and time window |
| Using old password as proof for reset | Attackers who know the password can also reset | Use independent recovery proofs |
| Sending temporary passwords via email | Compromised email leads to account takeover | One-time links/tokens; users set their own passwords |
| Reset tokens valid too long | Expands replay window | Policy-defined TTL and atomic one-time consumption |
| Logging full reset URLs | Tokens become exposed secrets in logs | Redact query/path and referrer |
| `GET` link immediately changes password | Email scanners can consume tokens | `GET` only displays; `POST` confirms |
| Deleting browser cookies only | Server-side sessions remain valid | Server-side / epoch revocation |
| Revoking refresh tokens only | Old access tokens may stay valid | Address access token TTL / introspection / epoch |
| Re-hashing old encoded hashes | Produces credentials with wrong semantics | Hash new password after valid proof |
| Reducing KDF cost during mass resets | Weakens password storage | Capacity planning, admission control, and batching |
| Sharing one unbounded pool | Reset traffic starves logins | Bounded pools and per-workload quotas |
| Notifying before blocking old passwords | Leaves a window for continued logins | Flag/block and revoke before notifying |
| Emailing only a potentially compromised mailbox | Attacker controls recovery | Appropriate step-up / out-of-band checks |
| Ignoring service accounts | Workload credentials remain exposed | Rotate per owner/dependency |

## 18. Scenario examples

### Scenario A: Database hashes exfiltrated

Investigation confirms an attacker downloaded a copy of the credentials table. The table contains Argon2id and some legacy bcrypt/PBKDF2 hashes.

**Handling:**

1. Identify the snapshot, timestamp, and account cohort.
2. Classify hashes by scheme/profile and check pepper exposure.
3. Assess password strength/reuse and cracking feasibility.
4. Incident commander decides forced reset scope; prioritize weak records or privileged accounts per policy.
5. Block password login for the selected cohort and revoke sessions/tokens per risk.
6. Open recovery flow, hashing new passwords per current policy.
7. Monitor completion, login anomalies, and credential stuffing.

Do not conclude all hashes were cracked; nor conclude Argon2id makes the incident harmless.

### Scenario B: Plaintext passwords appear in logs

A debug bug wrote passwords to a log stream with broad access. Logs were replicated to an analytics system.

**Handling:** Disable the buggy logging, restrict access, and preserve evidence; identify the cohort via request/account references in logs without exporting passwords again; force reset affected accounts; revoke sessions/tokens; purge or handle log copies per retention/legal hold policy.

### Scenario C: Credential stuffing with successful logins

A group of accounts logged in successfully from automated sources, exhibiting API token creation and recovery email changes.

**Handling:** Revoke sessions and tokens, lock sensitive actions, restore recovery channels after verification, force reset compromised accounts, and investigate created tokens/API keys. Do not merely send an email asking users to change passwords.

### Scenario D: Phishing steals passwords and sessions

Users entered passwords into a fake site and may have had cookies/sessions captured.

**Handling:** Revoke sessions immediately, force password resets, check MFA/recovery methods, and revoke refresh tokens and integration tokens showing signs of access. Advise device checks and phishing alerts.

### Scenario E: Reset campaign causes overload

Notifications went out to hundreds of thousands of users simultaneously. Email providers, Redis, and Argon2id worker pools all backlogged.

**Handling:** Bounded queues for notifications, rate limit reset requests, admission control for KDF, batch by cohort, and scale infrastructure per benchmarks. Keep old passwords blocked for flagged cohorts; do not lower costs to clear the backlog.

### Scenario F: Reset email compromised

An attacker controls a user's mailbox and can intercept reset links.

**Handling:** Do not treat email as sufficient proof in all situations. Use independent step-up/recovery methods, check recent mailbox changes, revoke sessions, and escalate to identity support if signs of mailbox compromise exist.

### Scenario G: Reset token opened by email scanner

An email security gateway fetches URLs automatically before the user clicks them.

**Handling:** `GET` does not consume the token and does not change the password. Only a `POST` after explicit user confirmation executes the reset; tokens remain one-time and atomic.

### Scenario H: Access JWTs continue working

Operations deleted refresh tokens, but access JWTs have long TTLs and resource servers do not introspect.

**Handling:** Evaluate revocation via epoch/version or denylist, shorten TTLs for the future, and determine when old tokens expire. The incident report must explicitly state revocation limits if immediate invalidation is not possible.

### Scenario I: Admin flagged for reset without recovery channel

An admin account is in the affected cohort and corporate mailboxes are also part of the incident.

**Handling:** Use out-of-band verification, two-person approval, trusted admin devices, or pre-prepared break-glass accounts. Keep the account blocked until proof is sufficiently strong.

### Scenario J: Service accounts share a secret

Multiple workloads share one password/API key exposed in a backup.

**Handling:** Map dependencies, identify owners, issue distinct new credentials per workload, roll out consumers, observe traffic, and revoke the old secret. Post-incident, eliminate shared secrets and migrate to workload identity where appropriate.

## 19. Recovery testing matrix

| Test | Objective | Expected result |
| --- | --- | --- |
| `RESET_REQUIRED` account password login | Block old password | No application session issued |
| Account outside cohort | No out-of-scope impact | Normal flow per policy |
| Valid reset token | Complete recovery | New hash saved successfully |
| Expired token | Block replay | Require new token |
| Consumed token | Block reuse | No second reset occurs |
| Two concurrent consume requests | Atomicity | Only one request succeeds |
| Wrong account/purpose token | Prevent substitution | Rejected |
| Token with old credential version | Prevent stale proof | Rejected or new proof required |
| Email scanner `GET` | Does not execute reset | Token remains unconsumed |
| Invalid CSRF/origin | Protect recovery action | Request rejected |
| Non-existent account | Anti-enumeration | Generic response |
| Reset rate limit | Anti-abuse | Bounded traffic and audit |
| KDF overload | Admission control | Bounded reject/queue, no weak fallback |
| Weak/breached new password | Enforce policy | Require different password |
| Hash update error | Transaction correctness | Do not clear reset-required |
| Old session | Revoke access | Session no longer grants access |
| Old refresh token | Block refresh | Token family revoked |
| Old access JWT | Verify revocation limits | Epoch/introspection/TTL enforced |
| Affected API key | Credential rotation | Old key no longer valid |
| Service identity | Workload rotation | Consumers switch to new credentials |
| Audit/telemetry | Protect secrets | No passwords/hashes/tokens/URLs logged |
| Rollback recovery service | Maintain containment | Old passwords remain blocked |

## 20. Operational checklist

- [ ] Incident has clear owner/incident commander and severity.
- [ ] Type of exposed credential data and earliest compromise time identified.
- [ ] Cohort defined using reproducible, auditable criteria.
- [ ] Reset decision justified and approved per policy.
- [ ] `RESET_REQUIRED` flagged in backend before sending notifications.
- [ ] Password login blocked while recovery flow remains accessible.
- [ ] Sessions and refresh tokens revoked per blast radius.
- [ ] Access tokens, API keys, OAuth grants, and service credentials evaluated separately.
- [ ] Recovery tokens random, finite-TTL, one-time, and atomically consumed.
- [ ] Tokens not exposed via logs, analytics, referrer, or email tooling.
- [ ] `GET` does not execute resets; `POST` has CSRF/origin protection.
- [ ] Recovery proof independent of old password when passwords may be exposed.
- [ ] Anti-enumeration and rate limiting verified.
- [ ] New passwords hashed per current KDF policy.
- [ ] No temporary passwords or plaintext passwords in queues or logs.
- [ ] KDF capacity, bounded queues, and reset campaign tested.
- [ ] Admin/service identities have separate procedures.
- [ ] Support has verification and escalation guides; never asks for secrets.
- [ ] Metrics/audits sufficient to track completion without containing secrets.
- [ ] Rollback does not reopen old passwords or revoked sessions.
- [ ] Accounts not completing reset have clear disposition.
- [ ] Incident report records impact, timeline, root cause, and corrective actions.

**Conclusion:** A **forced password reset** is a response decision grounded in evidence and impact scope. An effective process accurately defines the cohort, blocks old passwords, verifies recovery securely, stores new passwords with an appropriate KDF, and revokes issued sessions/tokens. For hash exposure incidents, evaluate algorithms, parameters, salts, peppers, and password reuse rather than looking solely at the KDF name. Combining runbooks, rate limits, capacity planning, safe auditing, and clear communication restores accounts without creating new takeover paths during incident handling.
