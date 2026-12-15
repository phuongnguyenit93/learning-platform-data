# Events to Log: Sign-In, Enrollment, Revocation, Recovery, and Exceptions

## 1. Audit Logs as Part of MFA Assurance

When a user reports unauthorized sign-in, the response team must know when the authentication request occurred, which method was used, which policy applied, whether a session was granted, and whether any factor changed beforehand. If the system only logs "login failed" or "MFA completed" without subject, context, and correlation, it is impossible to distinguish credential stuffing, MFA fatigue, session hijacking, or recovery abuse.

This article designs a security event taxonomy for the full MFA lifecycle and how to verify logging. Audit logs must never become a store for OTPs, TOTP seeds, recovery codes, raw tokens, or private keys.

## 2. Separating Actor, Subject, Target, and Request

**Actor** is the person or service performing the action; **subject** is the account being authenticated; **target** is the account or factor being modified; **request/session** is the technical context; **policy** is the applied security decision. In self-enrollment flows, actor and target may be the same. For a help desk resetting a factor for a customer, actor and target differ, and approval/authorization must be recorded.

Identifiers should be opaque IDs within the correct tenant—do not use plaintext email/phone as audit keys. Include correlation IDs linking request -> challenge -> provider -> verification -> session/transaction; do not use OTP values or tokens as correlation IDs.

Timestamps should use trusted, synchronized server sources; both event time and ingest time may be needed to detect late-arriving callbacks. Sequence numbers/versions help distinguish duplicate or out-of-order events.

## 3. Lifecycle Event Taxonomy

| Stage | Recommended Events | Investigation Significance |
| --- | --- | --- |
| Sign-in | `login_attempt_created`, `password_verified`/`denied` | Identify login attempts and primary factor |
| Challenge | `mfa_challenge_created`, `delivered`/`failed`, `expired` | Track challenge lifecycle and provider errors |
| Verification | `mfa_verified`, `mfa_denied`, `replay_detected`, `rate_limited` | Whether evidence satisfied policy |
| Session outcome | `session_granted`, `step_up_completed`, `session_revoked` | Actual privileges granted/revoked |
| Enrollment | `factor_enrollment_started`/`verified`/`completed`/`abandoned` | Prove new factor verified ownership |
| Changes | `factor_added`, `suspended`, `revoked`, `replaced` | Detect account takeover via factor lifecycle |
| Recovery | `recovery_requested`, `challenged`, `approved`, `denied`, `completed` | Investigate recovery paths rather than just login |
| Exceptions | `exception_requested`, `approved`, `activated`, `expired`, `revoked` | Trace who granted time-bound bypasses |
| Support | `support_access_used`, `override_attempted`/`approved` | Distinguish help desk actions |
| Infrastructure | `provider_outage`, `signing_key_rotated`, `policy_changed` | Correlate security events with operational changes |

Event names are examples; organizations may use a different taxonomy, provided it has a consistent schema, owner, and semantic definitions. Do not log `MFA_SUCCESS` merely because a provider reports an SMS was sent.

## 4. Minimum Event Schema

~~~yaml
event_id: opaque-event-0007
event_type: factor_revoked
occurred_at: "2026-01-01T09:00:00Z"
ingested_at: "2026-01-01T09:00:01Z"
tenant_id: tenant-test
actor:
  type: user
  id: subject-test
target:
  account_id: subject-test
  factor_id: factor-opaque-02
context:
  request_id: correlation-xyz
  session_id: opaque-session
  policy_version: policy-12
  method: passkey
decision:
  outcome: allow
  reason_code: user_confirmed_revocation
  approval_id: null
~~~

The example contains no secrets. For OTP verification events, record only the opaque method/challenge ID, status, and reason code; do not include the 6-digit code in the event. For provider failures, do not copy raw provider requests if they contain phone numbers or codes.

## 5. Distinguishing Critical States

**Login started** does not mean authenticated. **MFA verified** does not mean a session was granted; session issuance may be blocked by another policy. **Factor enrollment started** does not mean the factor is active; an ownership proof step is required. **Recovery approved** does not mean recovery is completed; the completed stage and which factors/sessions changed must be recorded.

Events from queues may arrive late or duplicated. The audit pipeline must use `event_id`/idempotency and must not misorder causal relationships. For critical investigations, the authoritative server state remains the privilege authority, not an asynchronous audit copy.

## 6. Testing Event Chain Completeness

Scenario 1 - valid sign-in: `login_attempt` -> `challenge_created` -> `verified` -> `session_granted`. Verify matching subject/tenant/session attempt, policy, method, time, and no logged secrets.

Scenario 2 - wrong OTP and rate-limited: `mfa_denied` with reason, controlled counters/limits, and no `session_granted`. Do not use distinct error messages that disclose whether an account exists.

Scenario 3 - adding a passkey: `factor_enrollment_started` -> `factor_verified` -> `factor_added`; if the user cancels, record `abandoned`/`expired`, without `factor_added`.

Scenario 4 - lost device: `factor_revoked`; `session_revoked` per policy; `recovery_requested` -> `verified` -> `completed`; new factor enrolled. Must prove the old factor can no longer sign in.

Scenario 5 - exception: `exception_requested` -> `approved` -> `activated` -> `expired`/`revoked`, clearly recording the approving actor and duration. After expiration, policy must resume blocking.

## 7. Audit Testing Matrix

| ID | Action | Evidence |
| --- | --- | --- |
| E01 | Successful TOTP verify | `verified` + session grant linked to challenge |
| E02 | Failed verify / replay | `denied`/replay signal, no grant |
| E03 | Late push callback | Expired/rejected, does not generate false success |
| E04 | Abandoned enrollment | No `factor_active` |
| E05 | Support factor reset | Support actor differs from target, has approval |
| E06 | Policy edited | Before/after version, editor, scope |
| E07 | Exception expired | Expiry event present, policy enforcement resumes |
| E08 | Account deleted | Lifecycle event present, retention handled properly |
| E09 | Provider 503 error | Failure/timing logged without leaking OTP |
| E10 | Revoke across multiple replicas | Audit and state consistent, no duplicate grants |

Use dummy accounts/tenants; inspect application, API, IdP, SIEM, and pipeline logs. If one log layer loses data while another retains it, know which source is the authoritative audit record.

## 8. Protecting Logs and Access Control

Audit logs require integrity: restrict modification/deletion, manage permissions, record who viewed/exported logs, maintain backups, enforce retention, and detect ingestion failures. Do not assume merely shipping logs to a centralized system suffices; the receiving pipeline can lose events due to queue errors, quotas, or filter misconfigurations.

Minimize PII, encrypt as needed, and enforce RBAC by tenant and role. A support agent does not need to view full IPs/devices across the entire organization; users must not search other accounts' logs. Logs must not contain passwords, OTPs, QR seeds, raw assertions/tokens, or secret encryption keys.

For legal/investigative records, determine retention by applicable policy and regulation rather than picking one generic number for every organization.

## 9. Detecting Anomalies from Events

Useful correlations:
- Multiple `mfa_challenge_created` and multiple `mfa_denied` before a sudden approval: indicator of MFA fatigue.
- Login from an unusual context -> immediate `factor_added` -> `factor_revoked`: suspected account takeover.
- Multiple `recovery_requested` from the same source or support agent: social engineering risk.
- Multiple `exception_activated` without approval or past expiration: bypass risk.
- Provider delivery failures rising without a corresponding drop in `session_granted`: possible outage or bypass path.

Use rates, correlation, and context rather than treating an unfamiliar IP as authentication proof; IP is a risk signal, not a factor.

## 10. Exercises

1. Design schemas for MFA login, phone number change, and recovery, distinguishing actor/target when help desk performs actions.
2. Draw a timeline when a provider callback arrives after a session has been terminated; which events must exist?
3. Write a detection rule for multiple denied push requests preceding an approval event.
4. Build a test suite checking that OTPs/seeds do not appear in audits/logs/traces.
5. Construct evidence proving an expired exception is actually blocked at the API, not merely logged as expired.

**PASS Gate:** complete event chain from request to privilege decision, states are not misinterpreted, sensitive data is not logged, audit logs have appropriate access and retention lifecycles, and events can support investigations or prove enforcement.
