# Auditing recovery activities

**Account recovery auditing** records critical security events while a user regains access so the system can answer: **what was requested, when, through which method, by which actor or component, what policy decision was made, and what changes were actually committed?** Auditing supports incident investigation, anomaly detection, oversight of manual support actions, and verification that specific steps followed procedure.

This lesson belongs to the **Account recovery** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module scope covers storing and verifying passwords securely against offline guessing, distinguishing **one-way password hashing** from decryptable encryption, selecting **Argon2id, bcrypt, scrypt, or PBKDF2**, applying unique salts, tuning costs, upgrading hashes, and securing login flows. In that context, auditing must cover **reset tokens, MFA/passkey recovery, contact-method changes, support actions, and related login sessions**, while strictly **never logging plaintext passwords or secrets usable for account takeover**.

> **Principle:** audits must provide **enough detail to investigate** without **creating a second secret store**. Record actions, outcomes, timestamps, principals, and policy evidence at the necessary level; never log passwords, raw reset tokens, OTPs, recovery codes, session tokens, peppers, or full password hashes.

## 1. Why does account recovery need dedicated auditing?

Password login relies on the server verifying a candidate against a stored password hash. In **account recovery**, the user may **not know or be able to use their current password/MFA**. The system must offer an alternate route, such as a link via verified email, recovery codes, another passkey, or controlled identity verification.

This is a sensitive path: if poorly designed, attackers can **bypass the protections normally enforced at login**. Audits should help answer at least:

1. Was a recovery request actually created? From which endpoint/channel, and when?
2. How many token reissuances or failed usages occurred? Are there signs of guessing, spam, or harassment?
3. Under **which policy** did recovery-channel verification pass? Were there any overrides?
4. Were password hash updates, MFA removals, passkey additions, or recovery email swaps **successfully committed**?
5. Was the reset token consumed once and were related tokens invalidated?
6. Were old login sessions/refresh tokens handled per policy? Were there anomalous logins immediately afterward?
7. Did support staff or administrators intervene? Which roles, rationales, and approvals accompanied the action?
8. Was the user notified of critical changes, and did notification delivery succeed?

Without proper audits, incident responders might see only **"password changed"** without knowing whether it was a valid self-reset, a flawed support action, or a stolen token. Conversely, logging too many secrets turns the audit system itself into an attack target.

## 2. How do audit trails, application logs, security alerts, and user notifications differ?

| Component | Goal | Example | Boundary |
| --- | --- | --- | --- |
| **Audit trail** | Store verifiable history of events and decisions | `ACCOUNT_RECOVERY_COMPLETED`, actor, policy version, timestamp | Contains zero secrets; requires integrity and retention rules |
| **Application/diagnostic log** | Troubleshoot system errors | DB timeout, SMTP retry, KDF resource error | Never logs request bodies, raw tokens, or sensitive data |
| **Security monitoring/alert** | Detect behavior warranting early investigation | Repeated failed resets, many accounts from one source | A signal, not automatic proof of attack |
| **User notification** | Alert the account owner to sensitive activity | "Your password has been reset" | Discloses no tokens, new passwords, or internal details |
| **Authentication state** | Governs whether access is granted/revoked | Reset token consumed, MFA incomplete | Never inferred merely from a log write succeeding |

**Auditing is not a substitute preventive control.** A `RECOVERY_TOKEN_ACCEPTED` log entry does not make a token safer; safety comes from entropy, TTL, purpose scoping, single-use, and proper verification. Auditing enables **observability, drift detection, and investigation** during or after execution.

**User notifications are not audits either.** Alert emails can be delayed or fail; a committed password change must still leave a durable internal trail. Do not roll back a successful password change simply because the notification email service is temporarily down, unless architecture policy explicitly mandates otherwise.

## 3. Threat model for recovery auditing

Auditing should be designed around how adversaries exploit recovery paths:

| Scenario | What needs investigation? | Minimal useful audit data |
| --- | --- | --- |
| **Bulk email/username probing** | Is the endpoint being used for account enumeration? | Request rates, sources, rate-limit results at internal level |
| **Reset email/SMS spam** | Who is targeted, issuance counts, and throttling triggers? | Request counts, delivery attempts, policy decisions |
| **Stolen reset token** | Where/when was the token presented, and was it consumed? | Verification/consumption events, request correlation, essential source attributes |
| **Two-request race on one token** | Did more than one reset succeed? | Non-secret token record reference, transaction outcome, credential version |
| **MFA bypass/reset via support** | Who approved and executed, what evidence was accepted? | Actor role, workflow ID, method, policy/approval reference |
| **Swapping recovery email then resetting password** | Did a rapid chain of sensitive changes occur? | Two events correlated by account and time |
| **Post-reset session hijack** | Were old sessions revoked; is anomalous activity occurring? | Revocation outcome, session family reference, post-reset auth events |
| **Insider deleting/altering trails** | Were unauthorized changes made to the audit system? | Audit admin access/changes, integrity checks, data-export events |

**Epistemic limit:** a `RECOVERY_SUCCEEDED` event only proves **the system permitted** the workflow under then-current state/policy. It **does not prove** the operator was the rightful owner. The victim's email could be compromised or support staff deceived by social engineering.

## 4. Milestones to audit across the recovery lifecycle

Do not log only `PASSWORD_CHANGED` at the end. A complete flow has multiple milestones:

```mermaid
flowchart TD
    A["Recovery request"] --> B["Check rate limits and eligibility"]
    B --> C{"Valid challenge issued?"}
    C -->|No| D["Audit: rejected/throttled"]
    C -->|Yes| E["Audit: challenge issued + delivery queued"]
    E --> F["Present token/recovery proof"]
    F --> G{"Verification valid?"}
    G -->|No| H["Audit: verification rejected"]
    G -->|Yes| I["Transaction: consume proof and update credential"]
    I --> J["Audit outbox: recovery committed"]
    J --> K["Revoke related tokens/sessions"]
    K --> L["Security notice and monitoring"]
```

Key milestones include:

1. **Request accepted/rejected:** request received, input valid or blocked by anti-abuse policy.
2. **Challenge issued:** token or recovery method granted per policy. Never log the **raw token**.
3. **Delivery queued/sent/failed:** dispatch to verified channel was queued, handed to provider, or failed. Distinguish **queued** from **delivered**; the system usually cannot prove the recipient read an email.
4. **Challenge presented:** an attempt to verify a token/recovery code was submitted; log outcome without logging the secret value.
5. **Challenge rejected:** wrong, expired, used, wrong purpose, or revoked; classify internal reason in a controlled way.
6. **Recovery approved:** required factors/rules met, tagged with policy version.
7. **Credential changed/committed:** new password hash, MFA, passkey, or recovery channel actually changed in the database.
8. **Challenges/sessions revoked:** tokens/sessions needing revocation were processed, with per-step outcomes.
9. **User notification queued/sent/failed:** post-action notice handled, with retry/idempotency.
10. **Support/admin override:** manual action, executor, rationale, approver, and privileges used.

**Never log "success" before transaction commit.** An HTTP handler may invoke an update function whose transaction later rolls back. Audits must clearly separate **attempted**, **approved**, and **committed**.

## 5. Designing a meaningful event taxonomy

Event names should be **stable, action-oriented, outcome-specific**, and schema-versioned so queries/alerts do not depend on arbitrary free-text strings.

| Illustrative event type | When emitted? | Reference severity |
| --- | --- | --- |
| `ACCOUNT_RECOVERY_REQUESTED` | User/client initiates recovery flow | Info |
| `ACCOUNT_RECOVERY_THROTTLED` | Request blocked by rate-limit/risk policy | Warning on anomalous patterns |
| `RECOVERY_CHALLENGE_ISSUED` | Challenge conditionally created | Info |
| `RECOVERY_DELIVERY_QUEUED` | Notice containing link/code queued | Info |
| `RECOVERY_DELIVERY_FAILED` | Dispatch failed after processing | Operational alert as needed |
| `RECOVERY_PROOF_REJECTED` | Invalid token/code or evidence | Security indicator on repetition or spikes |
| `RECOVERY_PROOF_ACCEPTED` | Evidence accepted; credential not yet necessarily changed | Sensitive info |
| `ACCOUNT_RECOVERY_COMPLETED` | Credential change committed | High-importance security event |
| `RECOVERY_CHALLENGE_CONSUMED` | Single-use token properly consumed | Security event |
| `RECOVERY_CHALLENGES_REVOKED` | Remaining challenges invalidated | Security event |
| `AUTH_SESSIONS_REVOKED` | Sessions/refresh tokens revoked per policy | Security event |
| `RECOVERY_MFA_CHANGE_REQUESTED` | Request to swap/remove MFA during recovery | Needs risk evaluation |
| `RECOVERY_MFA_FACTOR_CHANGED` | MFA/passkey factor successfully replaced | High |
| `RECOVERY_CONTACT_CHANGED` | Recovery email/phone changed | High |
| `RECOVERY_SUPPORT_OVERRIDE` | Staff used exception privileges | High; includes approval audit |
| `RECOVERY_SECURITY_NOTICE_QUEUED` | Post-commit user alert queued | Info |

**Severities in the table are design suggestions only:** organizations may use different classification schemes. Do not page on-call every time a user forgets a password; trigger alerts from behavioral patterns, event types, and account sensitivity.

### Distinguishing seemingly similar states

- `RECOVERY_PROOF_ACCEPTED` is not `ACCOUNT_RECOVERY_COMPLETED`.
- `RECOVERY_DELIVERY_QUEUED` does not mean the recipient read the email.
- `AUTH_SESSIONS_REVOKED` does not mean all self-contained access tokens expired immediately if revocation/state checks are absent.
- `PASSWORD_HASH_UPDATED` reflects stored data only; it does not replace recording the **approval method** behind the change.
- `RECOVERY_SUPPORT_OVERRIDE` must distinguish **requester**, **approver**, and **executor**, as they can be three different actors.

## 6. Structure of a secure audit record

Audit events should carry **server-generated or server-verified** fields rather than trusting client-asserted strings:

| Field | Purpose | Security notes |
| --- | --- | --- |
| `event_id` | Unique ID for deduplication and reconciliation | Server-generated ID; carries no token |
| `event_type`, `schema_version` | Event kind and structural version | Avoid silently altering semantics |
| `occurred_at_utc` | Actual time of the event | Synchronized clocks, UTC, preserves relative ordering |
| `recorded_at_utc` | Time audit was stored/received | May differ from `occurred_at` when queued |
| `recovery_flow_id` | Links steps of one workflow | Server-generated random ID, **never the reset token** |
| `request_id`, `trace_id` | Correlates related requests/transactions | Never insert secrets into tracing metadata |
| `subject_ref` | Affected account | Internal ID or controlled pseudonym |
| `actor_type`, `actor_ref` | User, support, service, or system | Never trust client-claimed actor identity by default |
| `channel`, `method` | Email, passkey, recovery code, help desk... | Never log token/code values |
| `decision`, `outcome` | Approved/rejected, committed or failed | Never confuse policy decision with DB outcome |
| `policy_version` | Policy applied at decision time | Essential when policies evolve |
| `approval_ref` | Links to controlled manual approval | Never embed raw sensitive identity documents |
| `network_context` | Partial source signal for investigation | IP/UA can be personal data and client-influenced |
| `credential_version_before/after` | Tracks state across password changes | Store no hash, salt, or secret |
| `transaction_ref` | Ties event to actual DB change | Never write passwords or tokens into the record |

Not every event populates every field. For example, a reset request with an **unconfirmed identifier** may not yet resolve a `subject_ref`. Writing an unverified input email into `subject_ref` as if it were a **verified account** can fabricate misleading audit evidence.

### Secret-free JSON example

```json
{
  "schema_version": 1,
  "event_id": "evt_7d8f27",
  "event_type": "ACCOUNT_RECOVERY_COMPLETED",
  "occurred_at_utc": "2026-11-29T10:00:00Z",
  "recorded_at_utc": "2026-11-29T10:00:01Z",
  "recovery_flow_id": "flow_b3e012",
  "request_id": "req_8a4d99",
  "subject_ref": "usr_internal_204",
  "actor_type": "self_service_recovery",
  "channel": "verified_email",
  "method": "opaque_reset_token",
  "decision": "approved",
  "outcome": "committed",
  "policy_version": "recovery-policy-v3",
  "credential_version_before": 12,
  "credential_version_after": 13
}
```

The IDs, timestamps, and policy version above are **illustrative mock data**, pointing to no real user. Never add `token`, `otp`, `new_password`, `password_hash`, `authorization`, `cookie`, or `reset_link` to the JSON "for easier debugging."

**Timestamps** help reconstruct sequences, yet seemingly logical log ordering does not prove causality across distributed machines/queues. Combine `recovery_flow_id`, `transaction_ref`, and commit status to interpret events accurately.

## 7. Data that must **never** be logged to audits

Audits typically have broader read access than the primary authentication store. If logs hold full secrets, proper password hashing and token storage are effectively defeated.

| Data | Why logging it is dangerous | Safe replacement |
| --- | --- | --- |
| **Old/new passwords, wrong password guesses** | Audit access becomes equivalent to stealing plaintext | Log only outcome/action type |
| **Raw reset tokens, full token-bearing URLs** | Directly usable to reset passwords while valid | `recovery_flow_id`, event ID, token state |
| **OTP/MFA codes, recovery codes, backup codes** | Can bypass authentication or recovery factors | Log method and outcome, never the value |
| **Passkey private keys, TOTP seeds** | Long-term authentication secrets | Log safe/internal credential ID and change type |
| **Session cookies, access/refresh tokens, API keys** | Enables session hijacking or API access | Non-privileged session family reference |
| **Peppers, KMS secrets, private keys** | Exposes infrastructure secrets | Log policy version or non-sensitive key alias if truly needed |
| **Full password hashes, salts, encoded PHC strings** | Provides a copy for offline cracking | Log algorithm and policy transition as needed |
| **Raw identity documents/selfies** | Extreme privacy risk, unnecessary in audit logs | Point to controlled verification record with separate retention |
| **Email/SMS bodies containing reset links** | Contains bearer credentials | Log delivery job ID/status, never the body |
| **Raw request/response bodies** | May contain all of the above | Structured logging of allowlisted fields |

**Do not save partial tokens or a few password characters** for support convenience. In systems able to correlate logs, even prefixes/suffixes raise risk and normalize bad handling habits.

Audit **reverse proxies, API gateways, CDNs, web servers, APMs, traces, crash reports, message brokers, email providers, and customer support systems**: a field redacted in application audits can still appear verbatim in access logs.

### Should reset token digests be audited?

Storing the **SHA-256 digest of a high-entropy CSPRNG token** in the **reset token table** can be appropriate for verification. Audits, however, normally **do not need** that digest: it creates a persistent link between logs and secret records, enlarging the sensitive dataset to protect. Use a **non-privileged record ID** or server-generated `recovery_flow_id` for correlation, with proper access controls.

## 8. Privacy: logging minimally while staying investigable

Recovery operations frequently touch **email, phone number, IP, User-Agent, device, location, and verification methods**. These can be personal data. Audits must respect purpose limits, access controls, retention periods, and applicable data-protection policies.

### Design choices

- **Internal identifiers:** log `subject_ref` only after server logic resolves the account. Avoid logging user-supplied identifiers verbatim on every failed request.
- **Pseudonymization:** use a reference value or **keyed HMAC with managed keys** to correlate events by identifier without storing raw emails. Stable HMACs can still count as personal/pseudonymous data; protect keys and weigh long-term linkability.
- **Network context:** log only the IP detail genuinely needed for monitoring, with suitable retention and access controls. Never treat IP or User-Agent alone as definitive identity proof.
- **Manual support data:** store an `approval_ref` pointing to a tightly restricted case file rather than copying full ID photos, security answers, or call recordings into audits.
- **Tiered access:** operations engineers reviewing error counts rarely need full account-owner details; restrict deep inspection to authorized investigators.
- **Retention:** define lifetimes by purpose, risk, and organizational/legal mandates; never keep logs forever just because "they might be handy."

**Pseudonymization is not absolute anonymity.** Anyone authorized to query lookup tables or HMAC keys can re-link events. Control access and audit access to the audit system itself.

## 9. Writing audits **alongside** credential changes to avoid gaps

A dangerous pattern:

```python
# ANTI-PATTERN: update password first, emit audit afterward in two disconnected steps.
database.set_new_password_hash(user_id, new_hash)
audit_service.emit("ACCOUNT_RECOVERY_COMPLETED", user_id)
```

If the DB commits yet the process crashes or the audit service fails, the password changed **with no audit record**. Conversely, emitting `COMPLETED` first and rolling back the password transaction yields a false success audit.

### Transactional outbox pattern

A common approach stores the **credential update** and an **outbox event** inside the same source-database transaction:

```text
Within a single DB transaction:
  1. Verify and consume eligible reset token (one-time)
  2. Update new password hash and credential_version
  3. Revoke related challenges handled in this DB
  4. INSERT outbox event ACCOUNT_RECOVERY_COMPLETED
  5. COMMIT all or ROLLBACK all

Post-commit:
  outbox worker -> controlled audit store
                -> anomaly detection / alerts
                -> notification / session-revocation workers
```

**Clarifications:**

1. `COMPLETED` occurs only once the credential-updating transaction **has committed**.
2. Outbox workers may redeliver events on retry; consumers need **idempotency** keyed by `event_id`. "At-least-once delivery" alone does not prevent duplicate records without deduplication.
3. Do not delete outbox rows before durable transfer/persistence confirmation. Monitor **backlog, retries, dead-letters**, and alert on delivery failures.
4. An external audit store is not automatically inside the source DB transaction. The outbox closes the gap between **changing the password** and **creating a durable event**, yet downstream pipelines still need error handling.
5. If policy mandates durable auditing for a high-risk action, design **fail-closed behavior or resilient fallback storage** rather than silently skipping event writes just to let the action "succeed."
6. Events should carry **state and references**, never stuffing passwords, tokens, or raw hashes into outbox payloads "for reconciliation."

### Python transaction pseudocode

```python
# PSEUDOCODE: db, policy, hasher, and outbox are hypothetical interfaces.
def complete_recovery(token_digest, proposed_password, context):
    if not policy.allow_new_password(proposed_password):
        return public_password_policy_error()

    # Run KDF before transaction to minimize DB lock duration.
    # Hash is computed with Argon2id (or current KDF) and a FRESH SALT.
    new_encoded_hash = hasher.hash(proposed_password)

    with db.transaction() as tx:
        token = tx.consume_token_if_eligible(
            digest=token_digest,
            purpose="password_reset",
            now_utc=tx.database_now(),
        )
        if token is None:
            tx.rollback()
            return public_invalid_or_expired_link()

        changed = tx.update_password_if_version_matches(
            user_id=token.user_id,
            expected_version=token.credential_version,
            new_password_hash=new_encoded_hash,
        )
        if not changed:
            tx.rollback()
            return public_invalid_or_expired_link()

        tx.revoke_related_recovery_tokens(token.user_id)

        event = {
            "event_id": tx.new_event_id(),
            "event_type": "ACCOUNT_RECOVERY_COMPLETED",
            "schema_version": 1,
            "recovery_flow_id": token.flow_id,
            "subject_ref": token.user_id,
            "actor_type": "self_service_recovery",
            "outcome": "committed",
            "policy_version": policy.version,
            "request_id": context.safe_request_id,
            # DO NOT log token, password, password hash, or raw session ID.
        }
        tx.insert_audit_outbox_event(event)
        tx.commit()

    # Post-commit: independent workers handle audit, session, and notifications.
    return public_password_reset_success()
```

This snippet only illustrates ordering and transaction boundaries, not complete production code. Real systems also handle token expiry/unused checks, rate limits, concurrent transactions, recovery authorization, DB failures, and session rotation policies. For **auditing**, the crucial invariant is **no credential change commits without its mandatory outbox record committing**.

## 10. Integrity, tamper resistance, and audit access control

Audits have little value if the actor causing an incident can edit or erase trails undetected.

### Essential protective layers

- **Application-level append-only:** insert new events; never overwrite the meaning of past events. To amend data, emit a **correction event** rather than mutating history.
- **Privilege separation:** the recovery service holds insert permissions for needed events/outbox rows, not delete permissions on long-term audit stores. Operations teams hold role-scoped read access.
- **Durable storage and retention controls:** enforce authorization, backups, policy-governed deletion, and tamper protection. Some architectures use WORM/object lock where appropriate.
- **Integrity checks:** signatures/HMACs, hash chaining across records, batch reconciliation, and storing verification checkpoints in a separate system. Manage verification keys independently with a rotation plan.
- **Audit the audit:** reading, exporting, changing retention, altering collector configs, silencing alerts, and editing log permissions all need independent trails.
- **Transport security:** TLS, service-to-service authentication, topic/queue scoping, and defenses against forged event injection.

**Never claim "append-only = unmodifiable."** High-privilege DBAs, storage admins, or attackers holding keys can still alter systems lacking independent layers. Tamper-evident designs help **detect** modifications rather than making logs magically immutable.

### Ensuring event accuracy

Audit events must reflect **trusted sources**. Never accept `actor_role="admin"` from an HTTP body to claim an administrator acted; resolve roles from authorization systems and authenticated sessions. Never write `verified=true` just because the frontend sent that field.

For asynchronous tasks, record clear `occurred_at`, `recorded_at`, and per-step outcomes. Machine clocks can drift; synchronize clocks and use correlation IDs/transaction references to aid reconstruction.

## 11. Auditing MFA, passkey, and contact-channel recovery

Account recovery is not always just **setting a new password**. Users may lose OTP phones, security keys, passkeys, or email access. The actions below can **downgrade protection** if abused.

| Sensitive action | Audit details to capture | Accompanying controls |
| --- | --- | --- |
| **Drop/reset MFA** | Request, verification method, policy/approval, actor, outcome | Prove sufficiently strong authority; never let password reset silently remove MFA |
| **Add/remove passkey** | Credential type change, credential ref, actor, timestamp | Require reauthentication or commensurate recovery assurance |
| **Change recovery email/phone** | Appropriately scoped before/after refs, approval method | Notify old channel if still safe; apply waiting periods when needed |
| **Use recovery code** | Non-secret code slot or recovery item ID, outcome, usage | Enforce single-use, proper storage checks, never log code |
| **Support override** | Ticket/case ref, executing actor, approval, policy basis, actual change | Independent verification, separation of duties, heightened monitoring |
| **Privileged account recovery** | All credential and session changes, actor, policy, review | Elevated controls and out-of-band approval for risky channels |

**Note on trust levels:** an email reset token may be appropriate for changing a **password** under policy, yet **not inherently sufficient** to wipe all MFA factors or alter primary email. Define evidence requirements by **sensitivity of each action**, then audit both the decision and the outcome.

### Support staff actions

A support agent may help an owner recover in exceptional circumstances. Yet support flows carry **social engineering** and insider abuse risks, so audits must clarify:

1. Who **opened the case** and who executed the action?
2. Which verification method was used, and which policy authorized it? Never record raw security answers or secret documents in audits.
3. Was a second approver required? Which `approval_ref` confirms it?
4. Were granted privileges properly scoped and time-bound?
5. Which events **actually committed**: password change, MFA removal, email swap, session revocation?
6. Was the account owner notified through an independent channel?

Never let staff "read back the old password" to help users: proper password hashing **has no mechanism to decrypt** original passwords. Support must execute a controlled reset or recovery workflow.

## 12. Using audits to detect anomalous behavior

Auditing becomes truly effective when paired with **detection and response** on security signals rather than sitting idle for months.

Patterns worth monitoring:

- Many recovery requests from **the same source** targeting multiple identifiers in a short window.
- One account receiving **repeated consecutive reset links**, or many failed token/code attempts followed by a success.
- **Successful reset immediately after changing a contact method**, especially from an unfamiliar device/channel.
- **MFA removal or new passkey addition** during recovery followed by risky logins or actions.
- A support agent performing **unusually many overrides** or operating outside assigned scope/hours.
- Recovery actions touching privileged accounts, admin services, or high-risk organizations.
- Audit store **data loss, growing backlogs, disabled collectors**, or unusual log-access/retention changes.

### Example signals and responses table

| Signal | Suggested action | What to avoid |
| --- | --- | --- |
| Burst of reset requests from one source | Rate-limit, anti-bot verification, monitor | Assuming every burst is an attack; shared IPs can be legitimate |
| Repeated rejected codes/tokens | Cap attempts, heighten observation, guide user | Logging attempted tokens/codes "for comparison" |
| Recovery succeeds then email + MFA swap | Trigger elevated check, consider suspending risky sessions | Automatically banning permanently from a single signal |
| Off-hours/out-of-scope support override | Alert security, inspect ticket and approval | Exposing ID documents to everyone with dashboard access |
| Stalled audit outbox backlog | Alert operations, inspect retries/collectors | Dropping events or marking "delivered" before durable write |

**Count, time, and risk thresholds must be calibrated** to the product, scale, user base, and false-positive rates. No single rule like "5 times in 10 minutes" fits every system. Evaluate signal quality, detection latency, and response workflows without causing mass false lockouts.

### A notable sequence of events

```text
09:00 RECOVERY_CONTACT_CHANGED
09:03 ACCOUNT_RECOVERY_REQUESTED
09:04 RECOVERY_CHALLENGE_ISSUED
09:05 RECOVERY_PROOF_ACCEPTED
09:05 ACCOUNT_RECOVERY_COMPLETED
09:06 RECOVERY_MFA_FACTOR_CHANGED
09:07 AUTH_SESSION_CREATED  (new source)
```

These timestamps are **purely simulated examples**. The sequence merits review because several **protective factors changed in close succession**, yet it does not automatically prove takeover. Cross-check origin, approvals, before/after state, notification channels, and user response.

## 13. Testing audit completeness and correctness

A system has good auditing not merely because an `audit_events` table contains rows, but when **every critical path** emits accurate events, logs zero secrets, and stays consistent under failures/races.

| Test scenario | What to verify |
| --- | --- |
| Nonexistent identifier requests reset | Neutral public response; logs do not falsely imply account exists |
| Real identifier requests reset | Request/challenge/delivery events at exact milestones; zero raw tokens logged |
| Wrong/expired/used reset token | Failure audited per policy; detailed token state hidden from client |
| Valid token, new password hash commits | `COMPLETED` event and outbox commit alongside credential change |
| KDF failure or policy rejection | Password unchanged; no false success event emitted |
| Two requests redeem one token concurrently | Only one transaction commits; never two success events |
| Reset and in-session password change collide | Versioning/locking prevents silent overwrite; audits distinguish outcomes |
| SMTP/notification fails post-commit | Password state stays consistent; audit shows notification failure and retries |
| Audit collector disconnects | Outbox retains events; backlog/alerts fire without silently dropping data |
| Unapproved support override | Rejected, recording actor and policy decision; credentials unchanged |
| Valid support override | Logs case ref, approver, actor, credential change, and notification |
| MFA/passkey swapped via recovery | Dedicated event type, proper verification policy, other factors not silently wiped |
| Log export or retention modification | Audit store access/admin action audited; role permissions enforced |

### End-to-end redaction testing

Create clearly tagged mock secrets (e.g., `TEST_SECRET_NOT_FOR_LOGS`) and run workflows in an authorized test environment. Then inspect **every** readable log channel:

```text
Application audit -> DB/outbox -> queue -> collector -> SIEM
HTTP ingress/proxy -> access log
Email job -> provider log
APM/tracing -> error report
Support case -> ticket attachment
```

Zero logs should contain **passwords, reset tokens, recovery codes, TOTP seeds, JWTs/cookies, or full token-bearing URLs**. Inspecting only an `audit.emit()` helper in source code is not enough to guarantee other components never accidentally persist secrets.

### Tamper and idempotency testing

- Resend the same `event_id` multiple times: the receiving store should avoid counting one change as multiple distinct events while preserving needed retry metadata.
- Attempt modifying or deleting records with ordinary application privileges: unauthorized actions must be blocked and logged.
- Cut the network between DB commit and outbox delivery: upon recovery, events must redeliver cleanly.
- Shuffle event order via delayed queues: dashboards and investigations must rely on timestamps/correlations rather than treating arrival order as execution order.
- Simulate clock skew: investigations must never infer solely from a single timestamp that one step definitely preceded another.

## 14. Connection to password hashing and algorithm migration

Password recovery normally concludes by **creating a new password hash**. The new record must use a fresh random salt from a **CSPRNG**, a dedicated password KDF, and parameters benchmarked on production infrastructure:

| Algorithm | Characteristics to understand | What level to audit? |
| --- | --- | --- |
| **Argon2id** | Memory-hard KDF with `memory_cost`, `time_cost`, `parallelism` | Can log **policy version** identifier; never log PHC strings/passwords |
| **scrypt** | Memory-cost KDF configured by `N,r,p` | Log applied policy if needed; never log derived keys |
| **bcrypt** | Salt + cost; many implementations cap input at **72 bytes** | Log legacy KDF upgrade event; never log plaintext |
| **PBKDF2** | Iterated HMAC/PRF primarily increasing compute cost | Log policy/version sufficient for audit; never put salt/hash in audits |

Password hashing is **not decryptable encryption**. Never create logs holding old/new passwords to assist rehashing. When a user completes a reset, the library generates a **new hash from the new password**, unable to recover the original password from the old hash. For legacy accounts, audits should capture **migration type** and status without exporting raw hash records.

### Auditing hash-upgrade events

An application may rehash during login after verifying the right password, or generate a new hash during reset. Distinguish these cases:

- `PASSWORD_REHASHED_AFTER_LOGIN`: same verified password migrated to a new policy with a fresh salt.
- `PASSWORD_RESET_COMPLETED`: user set a **new password** through an authorized recovery flow.
- `PASSWORD_CHANGED_AUTHENTICATED`: password changed from a sufficiently privileged authenticated session under reauthentication policy.

All three can update `password_hash`, yet their **authorization and workflow semantics** differ. Categorization enables accurate investigation and avoids falsely concluding every hash update came from "user forgot password."

**Note:** a successful reset **does not retroactively invalidate** old hashes/passwords already stolen in an earlier dump. If data exposure is suspected, evaluate reset policies, changing reused passwords elsewhere, revoking sessions, alerting users, and investigating the source breach.

## 15. Practical scenario: support drops MFA before password reset

**Hypothetical context:** a customer reports losing their MFA device and losing access to their old email. A support agent verifies using easily collected public details, then temporarily disables MFA and changes the recovery email so the customer can request a password reset. Minutes later, a login occurs from an unseen device. A week later, the customer reports they never contacted support.

The security team finds only these logs:

```text
2026-11-29 10:02 password updated user=204
2026-11-29 10:05 login success user=204
```

These logs **lack context**: was the password changed via self-service or help desk? When was MFA altered? Who approved it? Which email was used? Was the old channel notified?

### Improved audit trail

```text
10:00 RECOVERY_SUPPORT_CASE_OPENED  case=C918 actor=support_17
10:01 RECOVERY_IDENTITY_CHECKED     case=C918 method=policy_v3
10:02 RECOVERY_OVERRIDE_REQUESTED   case=C918 action=mfa_reset
10:03 RECOVERY_OVERRIDE_APPROVED    case=C918 approver=reviewer_04
10:04 RECOVERY_MFA_FACTOR_CHANGED   case=C918 outcome=committed
10:05 RECOVERY_CONTACT_CHANGED      case=C918 outcome=committed
10:06 ACCOUNT_RECOVERY_COMPLETED    flow=F442 outcome=committed
10:06 AUTH_SESSIONS_REVOKED         subject=usr_internal_204
10:07 RECOVERY_SECURITY_NOTICE_QUEUED subject=usr_internal_204
10:09 AUTH_SESSION_CREATED          subject=usr_internal_204 risk=new_device
```

These IDs, times, and event names are illustrative. Such an audit trail allows querying **who executed/approved, verification method, policy, and sequence of changes**. Still, it **does not prove customer identity was verified properly**: `policy_v3` might be too weak, the approver might have been deceived, or the contact channel compromised.

### Investigative questions

1. Which policy allowed recovery when **both MFA and email were lost simultaneously**? Were elevated checks or waiting periods required?
2. Were the agent and approver genuinely two distinct people with valid permissions?
3. What evidence was used? Is it stored in a tightly restricted vault rather than widely readable audit logs?
4. Did MFA removal and email swap follow proper ordering/policy rules? Could steps be chained into a bypass?
5. Was notice sent to the old contact channel or another secure channel, and did the owner respond?
6. Did unrevoked old sessions or other recovery tokens remain valid after credentials changed?
7. Did similar activity occur across multiple accounts handled by the same support agent?

### Lesson from the scenario

Auditing **does not replace strong verification workflows**. If staff can self-approve MFA resets without controls, detailed logs only assist post-damage detection/forensics. Defense requires combining **separation of duties, independent verification, restricted support permissions, sensitive-change alerts, and anomaly monitoring**.

## 16. Common misconceptions

**"The more we log, the more secure we are."** False. Logging plaintext, reset tokens, MFA codes, or password hashes creates an extra attack surface. Audits must be **sufficient yet minimal**, favoring event metadata and non-privileged references.

**"Seeing `RECOVERY_SUCCESS` means the rightful owner performed it."** No. It only confirms the workflow **accepted** the request. If email was compromised or support deceived, the event can still read "success."

**"Writing the event right before UPDATE proves the password changed."** No. The transaction may roll back. `COMPLETED` audits must tie to **commit** or clearly distinguish attempted/approved/committed states.

**"Audit logs in the same DB are automatically immutable."** No. Admin privileges and misconfigurations can allow edits/deletions. Enforce role separation, independent storage where appropriate, reconciliation, storage protection, and tamper detection.

**"SHA-256 hashes of reset tokens can be freely put in audits."** Not advisable. Token digests belong in the token table for verification, whereas audits normally need only a record ref/flow ID and state; avoid duplicating authentication material.

**"Masking email in logs makes everything anonymous."** No. Stable IDs, IPs, device IDs, correlation IDs, and email HMACs can still link back to real individuals; evaluate personal data and access controls.

**"Turning on a SIEM means we don't need to audit support actions."** No. A SIEM analyzes only signals sent to it; if support workflows emit no events for actors, approvals, and credential changes, accountability is hard to reconstruct.

**"An event pushed to a queue is guaranteed to be saved."** No. Manage retries/acks, outbox backlogs, and deduplication; queues/collectors can fail or redeliver duplicates.

**"Strong password hashing like Argon2id is enough to protect recovery."** No. Argon2id protects **stored passwords**, not reset-token entropy/TTL, recovery-channel verification, MFA recovery policies, or audits.

## 17. Design checklist and self-check questions

### Account recovery auditing checklist

- [ ] Enumerated critical events from **request → challenge → verification → credential change → revocation → notification**?
- [ ] Distinguished **attempted, rejected, approved, committed, delivered/failed** instead of logging an ambiguous `success` flag?
- [ ] Every event has `event_id`, UTC timestamp, `recovery_flow_id`, appropriate actor/subject, action type, outcome, and policy version where needed?
- [ ] Zero passwords, full hashes, reset tokens/digests, OTPs, recovery codes, session cookies, peppers, or token-bearing URLs written to audits?
- [ ] Verified redaction across **proxies, traces/APM, email/queues, support tickets, SIEM**, not just the app logger?
- [ ] Applied appropriate **pseudonymization, access controls, retention periods, and data deletion** policies?
- [ ] Tied success events to **transaction commit**, using an outbox or equivalent consistency pattern?
- [ ] Collectors support idempotency, retries, backlog monitoring, and alerts when durable persistence fails?
- [ ] Audit store enforces least privilege, tamper resistance, export/retention-change auditing, and integrity checks?
- [ ] Dedicated audits exist for **swapping/removing MFA, passkeys, recovery emails, recovery codes, and support overrides**?
- [ ] High-risk support actions capture `case_ref`, actor, policy, and controlled approvals?
- [ ] Anomaly alerts exist with tuned thresholds and false-positive handling?
- [ ] Tested **two-request races, DB failures, missing audit collectors, queue redelivery, clock skew, wrong/expired tokens, and account enumeration**?
- [ ] All resets still use CSPRNG random tokens, TTL, single-use, and a password KDF with a **fresh salt**, while handling sessions/MFA safely?

### Self-check questions

1. Which questions can an audit trail answer that a single `password updated` line cannot?
2. Why should **raw reset tokens** and **full password hashes** stay out of audits even though password hashes are not plaintext?
3. How do `RECOVERY_PROOF_ACCEPTED` and `ACCOUNT_RECOVERY_COMPLETED` differ? When may `COMPLETED` be durably recorded?
4. Why can application logs and audit trails have different purposes and lifecycles?
5. If a DB password change commits while the audit service loses connectivity, how does a **transactional outbox** narrow the gap?
6. Why can queued events arrive multiple times, and how does `event_id` support idempotency?
7. When a support agent removes MFA, what actor, approval, and policy details should be audited without logging verification secrets?
8. How do you distinguish **suspicious signals** from definitive proof that a user account was taken over?
9. Why does pseudonymizing emails with HMAC not automatically make log data completely anonymous?
10. Which channels outside application audits can inadvertently log reset tokens via URLs or request bodies?
11. In a rapid sequence of recovery email swap → password reset → passkey addition, how does auditing aid investigation and monitoring?
12. Why must auditing be combined with **rate limiting, strong recovery policies, MFA/passkeys, unique salts, and password KDFs** rather than treating logs as the sole defense?

**Key takeaway:** account recovery auditing must **reliably trace actions and outcomes end-to-end**, from the initial request through committing credential changes and handling sessions. Emit structured events with appropriate actor, subject, correlation, policy, and outcome fields; keep audits **durable, access-controlled, tamper-resistant, and secret-free**. Auditing supports detection and investigation, yet it never replaces secure reset tokens, salted KDF password hashing, MFA/recovery controls, or account-takeover defenses.
