# Verifying Logs, Notifications, and Sensitive Data Are Not Leaked

## 1. The Dual Problem: Sufficient Observability Without Turning Logs into a Secret Store

MFA requires audit trails to detect account takeovers, investigate factor changes, and troubleshoot incidents. Yet logging, tracing, notifications, and support tickets themselves can accidentally expose OTPs, TOTP seeds, recovery codes, tokenized URLs, contact info, session cookies, or biometric data. This lesson designs tests proving both requirements hold simultaneously: **security events carry enough context to investigate** and **sensitive authentication data is never leaked**.

Scope includes the application/IdP, API gateway, SMS/push workers, SIEM, APM, error reporting, analytics, email/SMS notifications, help-desk tickets, and build/CI logs. Do not check logs in just a single container, as data can be copied across multiple pipelines.

## 2. Classifying Data Before Testing

**Strictly excluded from routine logs:** passwords, OTP codes, HOTP/TOTP seeds, QR codes containing secrets, recovery codes, FIDO/WebAuthn private keys, refresh tokens, raw access/ID tokens, session cookies, signed authentication responses, encryption keys, and biometric data. Values may surface in request/exception objects, URI query strings, debug dumps, or headers without a developer intending to log them.

**Data requiring restriction and masking:** email addresses, phone numbers, IP addresses, device identifiers, user agents, risk evaluation outputs, account details, and sensitive timestamps. Handling depends on regulatory requirements and organizational policy; never assume all IDs are public.

**Investigative metadata storable under controls:** event type, opaque internal actor ID, opaque target account, tenant, factor type (not secret), ALLOW/DENY decision, reason code, policy version, correlation ID, server timestamp, and execution source. Every field must have a clear owner and purpose.

## 3. Audit Events That Must Exist

| Event | Minimum content | Data that must not be attached |
| --- | --- | --- |
| `login_started` / `login_result` | opaque user/tenant, method, result, session attempt ID | Password, OTP, raw token |
| `mfa_challenge_created` | opaque challenge ID, purpose, expiry, factor type | Code value, seed, full phone number |
| `mfa_verified` / `denied` | reason code, method, assurance, policy, timestamp | Current TOTP, credential private key |
| `factor_enrollment_started`/`completed` | type, actor, target, state | QR secret, recovery code |
| `factor_revoked` / `replaced` | actor, opaque factor ID, reason, approval | Sensitive authenticator data |
| `recovery_requested`/`completed` | flow, verifier, decision, owner | Unnecessary raw identity proof |
| `support_override` / `exception` | approval, expiry, related policy | Support secret, one-time code |
| `provider_failed` | provider type, latency/status, correlation ID | Full message containing OTP or phone number |

Do not log raw sensitive fields merely because "log files will be encrypted." Encryption at rest and access controls remain necessary, yet data minimization at the source is the primary defense.

## 4. Designing Fixtures with Synthetic Canary Secrets

To catch leaks, construct synthetic test data with recognizable markers—such as lab-only prefixed strings simulating OTPs/seeds/recovery codes/tokens—and send them through MFA flows. Then scan **every sink** in scope: stdout/stderr, log aggregators, trace attributes, exception trackers, notification queues, dead-letter queues, mail/SMS sandboxes, analytics, and ticket systems.

Example manifest:

~~~yaml
test_identity: synthetic-user-21
canary_values:
  fake_otp: TEST-OTP-381492
  fake_recovery_code: TEST-RECOVERY-NEVER-REAL
  fake_token: TEST-TOKEN-NOT-A-VALID-JWT
  fake_phone: "+10000000000"
sinks:
  - application_logs
  - apm_traces
  - provider_mock_queue
  - error_reports
  - support_tickets
expected:
  no_secret_canary_in_sinks: true
  audit_events_present: true
~~~

Never take real tokens and prepend a prefix. Scanners can combine canary matchers and pattern rules for JWTs, `otpauth` URIs, API keys, and `set-cookie` headers; evaluate both false positives and false negatives. Restrict access to scan evidence.

## 5. Log and Error Handling Test Matrix

| ID | Scenario | Expected |
| --- | --- | --- |
| L01 | TOTP verifies successfully | Audit success present, no OTP code logged |
| L02 | Wrong code, app throws exception | Exception does not dump request body containing code |
| L03 | Enrollment QR fails mid-way | `otpauth` URI/secret not logged |
| L04 | Wrong recovery code entered | Code not placed in metrics labels/logs |
| L05 | Expired token | Raw `Authorization`/`Cookie` headers not logged |
| L06 | SMS provider 503 returns verbose error | Full request with PII/OTP not copied into logs |
| L07 | Automatic HTTP tracing | Sensitive headers stripped/masked across all spans |
| L08 | User creates support ticket | Alert UI never sends OTP; ticket stores no secret |
| L09 | Worker retry/dead-letter | DLQ payload protected, not publicly exposed |
| L10 | Account deletion/retention expiry | Expired data deleted/anonymized per policy |
| L11 | Request contains newlines/Unicode | Logs escape against injection; no forged events |
| L12 | Cross-service correlation | Traces link without using raw secrets as keys |

Tests must compare expected audit schemas against actual sink outputs rather than merely grepping stdout on one machine.

## 6. Safe and Tamper-Resistant Notifications

Alerts for unfamiliar logins, added factors, recoveries, or contact changes must be specific enough for users to recognize suspicious activity without leaking OTPs or excessive personal details. A "passkey added" notification email can include timestamp, change type, and guidance to navigate via the app itself; avoid single-click URLs with overly broad permissions or pre-authenticated session links.

Where SMS/Email OTP remains permitted by policy, codes transit inherently riskier channels; operational records and support copies must never store that message content as routine logs. If callbacks include message body payloads, configure masking at the integration layer.

Test that notifications never go to the wrong tenant/account, never expose someone else's email/phone, avoid revealing excessive detail on lock-screen previews, and ensure "I did not do this" leads to an account-protection workflow rather than a credential-harvesting prompt.

## 7. Testing Access Controls and Retention Periods

Create roles: developer, support agent, SOC analyst, IAM admin, auditor, and standard user. Verify who can view, export, search, edit, delete, or download backups of events. A support agent should not need raw tokens to diagnose a failed login. Tamper-resistant logs need access-control enforcement and separate auditing rather than merely a read-only flag in the UI.

Verify retention policies by data category and source; ensure backups/exports/replicas do not undermine retention limits. Conduct periodic access reviews and test revoked permissions. During incident response, elevated debug collection must have an owner, scope, expiration, and sensitive-data filtering.

## 8. Observability and Inferable Information

Do not look solely for literal secret strings. A dashboard might inadvertently reveal login counts of notable individuals, locations, working hours, or account states to unauthorized viewers. Metrics labels must avoid full email/phone values to prevent high cardinality and exposure through shared dashboards.

Use purpose-built rate-limit keys (such as server-salted hashes/HMACs where appropriate) rather than exposing API tokens as visible keys. Test error messages against account enumeration: responses can offer helpful instructions without confirming to unauthenticated callers whether an email exists.

## 9. Automated Verification Practice

Run canary tests in CI/integration environments, collect synthetic sink outputs, and run matchers. For audit schemas, check an allowlist of permitted fields; for secret leaks, add denylist patterns and manual checks for edge cases. Both checks complement one another.

~~~text
run synthetic MFA scenarios
collect logs/traces/mock-notifications/tickets
assert required_audit_events == present
assert canary_secret_matches == 0
assert unauthorized_role_can_read_sensitive_event == false
assert notification_target == expected_subject
record evidence hashes and redacted examples
~~~

Never include raw logs containing secrets in bug reports; instead document event location, field name, secret type, impact severity, and redacted evidence.

## 10. Exercises and PASS Gate

1. Design an audit schema for MFA login, passkey registration, and recovery; list required fields and prohibited fields.
2. Create a synthetic TOTP seed canary and simulate an exception; trace everywhere it might be copied into traces or DLQs.
3. Configure support/SOC/developer permissions and test the log aggregator's query/search APIs.
4. Design a notification for when a user clicks "I did not make this request" without leaking secrets or creating phishable links.
5. Write a retention and backup review plan for sensitive audit data.

**PASS gate:** security events are traceable by correlation ID and policy, secrets never appear in out-of-scope sinks, notifications reach the right person for the right event, log access follows least privilege, and retention lifecycles are controlled.
