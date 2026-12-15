# Auditing the Reset Flow (Audit Reset Flow)

The password reset flow is a critical path for account recovery and takeover. If a system merely validates a token and updates the password without recording reliable evidence, operations teams will struggle to determine who initiated the request, how the request was handled, whether the token was reused, and whether the account was protected after the password change.

This lesson explains how to design an audit trail across the entire password reset lifecycle. The goal is to help development teams demonstrate that security controls are operating while keeping passwords, tokens, and authentication secrets out of logs.

## 1. Learning Outcomes

After this lesson, learners will be able to:

- Describe the key states from receiving a reset request to storing the new password.
- Identify which events must be logged, which data fields are needed, and which data must never be logged.
- Explain how to store reset tokens, consume tokens once, and update password hashes safely.
- Collect traceable audit evidence, verify integrity, and protect privacy.
- Design tests to detect expired tokens, token reuse, race conditions, data leakage, and audit logging failures.

## 2. Reset Flow and Audit Checkpoints

A typical flow includes the following steps:

1. **Request intake:** the user enters an account identifier on the forgot-password page. The external response should have equivalent content and timing whether or not the account exists, to limit account enumeration.
2. **Request evaluation:** the system applies rate limiting based on suitable signals such as account, network address, and device. Rate limiting must operate consistently across multiple servers.
3. **Token generation:** if the request qualifies, the system generates a random token using a cryptographically secure random number generator (CSPRNG). The token must have high entropy and must not be derived from email, account ID, timestamps, or predictable counters.
4. **Token storage and delivery:** the system stores a hash of the token alongside the account, creation time, expiration time, and usage status; it then sends the link via the registered channel.
5. **Token verification:** when the user opens the link and submits a new password, the system verifies the token is valid, unexpired, unused, and bound to the right purpose.
6. **Password change:** within a consistent transaction, the system consumes the token, generates a password hash under the active policy, and updates the credentials.
7. **Post-reset protection:** the system invalidates any remaining active reset tokens, revokes or requires re-authentication for sessions per policy, and sends a password change notification.

Each step must emit an event sufficient to answer three questions: what action occurred, what was the outcome, and which request did the event belong to. `request_id` and `correlation_id` can be used to link events across the web server, account service, email delivery queue, and centralized logging system.

## 3. Protecting Tokens and Passwords During Reset

A reset token is a secret carrying authority to change a password. Anyone holding a valid token can alter authentication credentials, so the token must be protected like a temporary credential.

A practical design typically uses a random token with at least 128 bits of entropy; a 256-bit token from a CSPRNG is a common choice. For storage, the system can store `SHA-256(token)` instead of the raw token. This is appropriate because the token has high entropy and does not originate from a human-chosen password. An attacker obtaining the database containing only digests cannot feasibly brute-force such a large token space the way they can guess weak passwords.

This differs from password hashing. User passwords have low entropy and are guessable, so they require a dedicated key derivation function such as Argon2id with a unique salt and appropriate computational cost. Reset tokens are randomly generated with high entropy, so a fast cryptographic hash function can be used for token lookup and verification. Never apply fast hashing to user passwords.

Token records should contain at least:

| Field | Purpose |
|---|---|
| `token_digest` | Look up hashed token; never store raw token |
| `account_id` | Bind token to target account |
| `purpose` | Restrict token solely to password reset |
| `created_at`, `expires_at` | Enforce expiration |
| `used_at` or `consumed_at` | Prevent second use of token |
| `revoked_at` | Record early token revocation |
| `request_id` | Link to the trace of the originating request |

Do not log the raw token, full reset URL, query string containing the token, or token digest into audit logs, application logs, tracing spans, analytics, or error reports. Email delivery systems and link-tracking services must also be configured not to retain tokenized URLs in readable form.

Upon successful verification, token consumption must be an atomic operation. The example below illustrates a conditional database update:

```sql
UPDATE password_reset_tokens
SET consumed_at = CURRENT_TIMESTAMP
WHERE token_digest = :digest
  AND purpose = 'password_reset'
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
RETURNING account_id;
```

Only one concurrent request is allowed to receive `account_id`. If no row is returned, the token is invalid, expired, revoked, or already consumed. Token consumption, password hash update, and recording critical audit events should reside within the same transaction or be linked via a durable outbox mechanism. If updating the password fails, the transaction must roll back so a valid token is not lost inexplicably.

The new password must pass through the same password hashing component used in registration or password change flows. This component must generate a new salt and use the active policy's algorithm and parameters, preferring Argon2id where supported by the platform. Audit records should log only the algorithm name or policy version identifier when needed; never log the hash string, salt, or new password.

## 4. Designing Audit Events

Audit logs must answer who or which component initiated the action, which account was affected, what the outcome was, and in what context the action occurred. A minimal event set might include:

| Event | When Recorded | Information to Prove |
|---|---|---|
| `password_reset.request_received` | Upon receiving request | System received request and attached trace ID |
| `password_reset.request_limited` | When rate limit triggers | Request was throttled under which policy |
| `password_reset.token_created` | Upon creating token | Token created for right purpose with expiration |
| `password_reset.delivery_queued` | Upon queuing notification | System handed off notification delivery request |
| `password_reset.delivery_failed` | Upon delivery failure | Delivery failed with standardized error code |
| `password_reset.token_rejected` | Upon rejecting token | Token invalid, expired, used, or revoked |
| `password_reset.completed` | Upon successful password change | Account changed credential per policy |
| `password_reset.sessions_revoked` | Upon revoking sessions | Old sessions or refresh tokens were handled |
| `password_reset.admin_initiated` | When admin initiates reset | Admin identity, reason, and associated approval |

Not every system needs a separate event for every step. Lower-significance events can be consolidated provided traceability and investigation capabilities remain intact. For administrator-initiated actions, record the admin actor, role, reason, channel, and approval ID or ticket if required by procedure.

A structured audit record might look like this:

```json
{
  "schema_version": 1,
  "event_id": "evt_01JRESET8M2",
  "occurred_at": "2026-11-29T11:30:00Z",
  "action": "password_reset.completed",
  "actor": {
    "type": "user",
    "id": "usr_7f31"
  },
  "subject": {
    "account_ref": "acct_91a2"
  },
  "outcome": "success",
  "reason_code": "valid_single_use_token",
  "request_id": "req_4b82",
  "correlation_id": "corr_6d19",
  "channel": "web",
  "credential_policy_version": "pwd-policy-2026-03",
  "password_hash_scheme": "argon2id"
}
```

Identifiers in this example are synthetic data. In a real system, `account_ref` should be an internal identifier or appropriate pseudonym. It is unnecessary to include email addresses or usernames in every event if the account ID suffices for tracing within an access-controlled system.

Commonly useful fields include:

- `event_id`, `schema_version`, `occurred_at`: unique identifier, schema version, and normalized UTC timestamp.
- `action`, `outcome`, `reason_code`: action, result, and reason using a stable code catalog.
- `actor`, `subject`: initiating party and affected account. For requests where no account is yet identified, actor may be `anonymous_requester` and subject may be omitted.
- `request_id`, `correlation_id`: link steps within the same workflow.
- `channel`, `service`, `environment`: identify the source and system emitting the event.
- `credential_policy_version`, `password_hash_scheme`: indicate which credential policy was applied without revealing secret values.
- `source_context`: contains only network or device details strictly necessary for investigation and permitted by privacy policy.

`reason_code` must be standardized, such as `expired`, `already_consumed`, `invalid_token`, `rate_limited`, `delivery_provider_error`, and `policy_denied`. Never put raw provider error messages, stack traces, or user-supplied input into this field. Reason codes should remain stable so they can be aggregated over time and compared across service versions.

## 5. Separating User Responses from Internal Evidence

To prevent account enumeration, the forgot-password page should return a generic message, such as: "If the information matches an account, password reset instructions will be sent." The response must not confirm whether an email exists. Response timing should also be designed to minimize observable differences across processing branches.

Internally, the system may still need to record requests ignored because the account does not exist, is ineligible, or is rate-limited. If detailed reasons are stored, those events must have restricted access and retain only necessary data. Never expose internal reasons in HTTP responses, email contents, or messages displayed to the requester.

Audit logs must also be separated from debug logs. Debug logs serve troubleshooting and typically have shorter lifecycles; audit logs serve traceability of critical actions and must have clear access controls, retention policies, integrity protections, and evidence export procedures. Do not rely on a verbose debug log as the sole compliance evidence source.

## 6. Ensuring Integrity and Traceability

A record with complete fields is insufficient if privileged users can silently edit or delete it. The audit system should enforce the following controls:

1. **Append-only writes:** the application has permission only to create records; modification or deletion is restricted to controlled administrative processes.
2. **Centralization:** forward records to a centralized log store over an authenticated and encrypted channel. The log-writing service account must be separate from application operational accounts.
3. **Tamper resistance:** use immutable storage or tamper-detection mechanisms. If using hash chains or signatures, store anchors in an independent system so rewriting the entire chain is hard to conceal.
4. **Time synchronization:** synchronize server clocks and record timestamps in UTC; carefully distinguish when the event occurred from when the logging system received it.
5. **Access control:** only personnel tasked with investigation or compliance may read sensitive data. Reading, exporting, or altering audit configurations must also be logged.
6. **Bounded retention:** define retention and deletion periods per internal policy, contracts, and applicable legal requirements. Do not set a single arbitrary period for all environments.
7. **Latency and loss monitoring:** alert when audit queues grow, forwarders fail, events go missing, or data arrives unusually late at the central store.

For password change operations, a transactional outbox can be used: the transaction updating credentials simultaneously inserts an event record into an outbox table. A separate worker forwards this record to the audit store and marks it delivered. This avoids scenarios where a password change commits but the event is lost due to a network failure during log emission. The forwarder must support retries and idempotency so redelivery does not create duplicate business outcomes.

If the system cannot durably record mandatory events, fallback behavior must be predefined. For password reset completion events, the credential update and outbox insert should commit or roll back together. Failures forwarding from the outbox to the central store must retry and alert; never silently drop events.

## 7. Collecting Compliance Evidence

Evidence must enable assessors to verify both design and live operation. An evidence package for the reset flow may include:

| Evidence Category | Examples | Question to Answer |
|---|---|---|
| Design | Flow diagrams, token state machine, permission descriptions | Does the workflow include necessary control steps? |
| Configuration | Token lifetime, rate limits, password hashing policy, session revocation settings | Does deployed configuration match approved policy? |
| Deployment | Service version, commit or release tag, change approvals | Which version is enforcing the running control? |
| Testing | Test results for expired tokens, reuse, race conditions, log redaction | Have critical edge cases been verified? |
| Operations | De-identified audit samples, dashboards, alerts, queue reports | Does the system reliably generate and deliver events? |
| Governance | Log read permissions, access history, retention policy | Who can view or alter evidence? |
| Incident response | Investigation tickets, timelines, remediation outcomes | When anomalies occur, can the team reconstruct events? |

Each artifact should include the system name and environment, timeframe, owner, collection timestamp, generating source, relevant policy version, and file integrity hash if required by procedure. Sample data must be synthetic or de-identified. When exporting audit logs for assessment, record who exported them, query scope, export timestamp, and storage location.

A single dashboard screenshot does not prove the entire flow. Combine configuration, test results, relevant event records, and access control evidence. Assessors should be able to correlate artifacts using `request_id`, `correlation_id`, deployment versions, or ticket IDs without encountering real tokens or passwords.

## 8. Testing the Audit Reset Flow

Testing must verify both business outcomes and the generated audit trail. The table below represents a minimal test suite adaptable to actual architectures:

| Test Case | Expected Business Outcome | Required Evidence |
|---|---|---|
| Request for existing account | Request handled per policy | Intake event and token creation/delivery events if eligible |
| Request for non-existing account | External response matches valid branch | Internal event not leaked via API or email |
| Exceeding rate limit | Request throttled | `request_limited` event with reason code and request ID |
| Valid token | Allows setting new password once | Completion event, hashing policy applied |
| Expired token | Rejects password change | `token_rejected` event with reason `expired` |
| Used or revoked token | Rejects subsequent use | `token_rejected` event with appropriate reason |
| Two concurrent requests using same token | Only one request succeeds | One token consumption succeeds; the other is rejected |
| Email delivery failure | No token leaked in logs; retried per policy | Delivery failure event and retry status |
| Password hash update failure | Transaction does not leave token consumed inconsistently with credential | Rollback result and standardized error event |
| Audit event delivery failure | Event remains in outbox or durable queue | Retry metrics, alerts, and redelivery evidence |
| Post-reset success | Old sessions handled per policy | Session revocation event and user notification |
| Log inspection | No passwords, hashes, salts, tokens, or reset URLs appear | Sanitized log scan results |

Beyond functional testing, run load tests confirming rate limits and audit queues still operate under high concurrency. Recovery tests should verify outbox events continue delivering after the forwarder restarts. Use only synthetic accounts, emails, and tokens in authorized test environments.

## 9. Operational Monitoring and Anomaly Investigation

Useful metrics include reset requests per interval, rate-limit trigger rate, rejected token counts by reason code, notification delivery failure rate, time from request to completion, outbox lag, and undelivered events to the central store. Set thresholds based on normal system traffic and re-evaluate after major changes.

Indicators requiring investigation:

- A single account receives numerous reset requests in a short window.
- A single network source or device attempts resets across many accounts.
- Sudden spikes in expired, invalid, or already-used token rates.
- Unusual spikes in successful resets or resets immediately following suspicious logins.
- Audit queues continuously growing, delayed events, or time gaps with missing data.
- A privileged account initiates a reset lacking a procedural ticket or approval.

Do not conclude an attack occurred based on a single signal alone. Correlate related events, check deployment changes, verify email provider status, and reconcile timestamps across systems. Investigation procedures must restrict access to personal data and log all data exports.

## 10. Common Design Pitfalls

- **Logging tokens for easy debugging:** tokens can be harvested from logging systems to take over accounts. Redact at the application layer, reverse proxy, tracing, and email service.
- **Logging only success events:** investigators cannot tell whether requests were rate-limited, tokens rejected, or notification providers failed. Log significant outcomes using stable reason codes.
- **Logging full emails and IPs everywhere:** spreads personal data and increases exposure if logs are accessed improperly. Collect only needed fields, pseudonymize where suitable, and enforce access controls and retention limits.
- **Consuming tokens and changing passwords in separate transactions:** errors or concurrent requests can create inconsistent states. Use atomic transactions or controlled idempotent designs.
- **Allowing long-lived or multi-use tokens:** widens the attack window. Enforce short risk-based lifetimes, single-use limits, and revoke old tokens on completion.
- **Buffering logs only in application memory:** process crashes lose evidence. Use a durable outbox or queue and monitor delivery.
- **Equating audit logs with metrics:** aggregate metrics cannot replace detailed events needed for investigation; conversely, audit logs should not be used as the sole tool for measuring service health.
- **Failing to check sessions post-reset:** an attacker holding an old session can maintain access even after password change. Define and test policies for revoking sessions, refresh tokens, and sending security notifications.

## 11. Pre-Production Readiness Checklist

- [ ] Forgot-password response does not disclose whether an account exists.
- [ ] Tokens are CSPRNG-generated with high entropy, single purpose, short lifetime, and single use.
- [ ] Database stores only token digests; raw tokens never appear in logs or traces.
- [ ] Token consumption and password hash update are atomic.
- [ ] New passwords are hashed under current policy with unique salts; hashes and salts are never logged in audit trails.
- [ ] Events include UTC timestamps, event IDs, request/correlation IDs, outcomes, and stable reason codes.
- [ ] Critical events are durably delivered to a central store with retries, idempotency, and loss alerts.
- [ ] Audit store has access control, tamper detection, and an approved retention policy.
- [ ] Old sessions are handled per policy after reset and users receive appropriate notifications.
- [ ] Test suite covers expired tokens, token reuse, concurrent requests, audit logging failures, and secret leakage checks.
- [ ] Evidence package includes provenance, timestamps, owners, policy versions, and de-identified data.

A reset flow can be considered auditable when authorized personnel can reconstruct the event chain and verify each control using clearly sourced evidence, while authentication secrets remain strictly outside the logging system.
