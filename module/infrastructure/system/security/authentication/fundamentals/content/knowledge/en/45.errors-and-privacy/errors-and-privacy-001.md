# Authentication error

> **Chapter:** Error and privacy  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** Designing authentication errors and security notifications so users know the next step, while the system avoids exposing account existence, credentials, personal data, or internal details that could assist an attacker.

## 1. What is an authentication error?

An **authentication error** is the outcome or failure that occurs when the system cannot verify a credential, cannot complete an authentication step, or cannot trust the identity state of a request. Errors may arise from a user entering an incorrect password, an expired token, MFA failure, a revoked session, clock skew, an unavailable identity provider, or a failure in a verification component.

For example, suppose a user enters an incorrect password. The application needs to report that sign-in was unsuccessful and guide them to retry or recover their account. The application should not disclose whether that email address exists, should not return the password hash, and should not display a stack trace from the authentication service.

Authentication errors can also signal an attack: repeated password attempts, anomalous MFA push requests, token replay, credential stuffing, or unauthorized recovery method changes. Therefore, error handling must simultaneously serve user experience, security, operations, and privacy.

### Learning outcomes

After this lesson, you will be able to:

- Classify authentication errors and distinguish them from authorization errors.
- Design public error messages that do not expose account state or credentials.
- Choose appropriate HTTP statuses and error codes for web/API endpoints.
- Safely handle errors from IdPs, MFA, sessions, tokens, and time services.
- Write structured logs without storing passwords, tokens, or secrets.
- Apply data minimization, retention, and access control to authentication data.
- Test for account enumeration, timing leaks, logging leaks, and failure modes.

## 2. Authentication, authorization, and operational errors

You should not collapse every failure into a single technical message. The underlying nature of the error must be distinguished so the system handles it properly, even if the message returned to the user is normalized.

| Error category | Meaning | Examples |
|---|---|---|
| Authentication failure | Unable to verify the credential or principal | Incorrect password, invalid token signature |
| Authentication challenge | An additional step is required to complete authentication | MFA required, step-up required |
| Credential state | The credential is no longer accepted | Expired, revoked, disabled |
| Session state | The session is invalid or has expired | Session timeout, session revoked |
| Authorization denial | The principal is authenticated but lacks sufficient permissions | User lacks permission on the resource |
| Abuse/rate limit | The request is throttled due to rate or risk | Too many password attempts |
| Dependency failure | A dependent service cannot process the request | IdP, directory, or key service unavailable |
| Internal error | An unexpected error in the application | Database exception, parser bug |

Successful authentication does not mean a request is permitted. For example, a valid access token that lacks permission to read a profile must result in an authorization denial. Conversely, a connection failure to the IdP does not prove the password was wrong; the system should not tell users they entered an invalid credential when it could not verify it.

### Classification rules

- Identify which layer the error occurred at: browser, gateway, authentication service, IdP, MFA provider, session store, or resource server.
- Separate internal causes from public messages.
- Use stable error codes for clients and more detailed reason codes for internal logs.
- Do not turn dependency errors into credential errors.
- Do not fail-open and turn an authentication error into default access.

## 3. Two layers of error information: public and internal

A sound design typically separates two forms of information:

1. **User/client message:** concise, safe, actionable, and free of sensitive data.
2. **Internal diagnostic/audit event:** sufficiently detailed for investigation, operations, and attack detection; protected by access control and retention limits.

Examples:

| Internal situation | Public message | Internal reason code |
|---|---|---|
| No account matches the entered identifier | Invalid sign-in credentials | AUTH_CREDENTIAL_REJECTED |
| Password hash mismatch | Invalid sign-in credentials | PASSWORD_VERIFY_FAILED |
| Account is restricted | Unable to sign in right now; see support guidance | ACCOUNT_ACCESS_RESTRICTED |
| Incorrect MFA code | Unable to verify code; try again or use a supported method | MFA_CODE_INVALID |
| Token expired | Your authentication session has expired; sign in again | TOKEN_EXPIRED |
| IdP timeout | Sign-in service is temporarily unavailable | IDP_TIMEOUT |
| Session store failure | Unable to complete request; try again later | SESSION_STORE_UNAVAILABLE |
| Authenticated user lacks permission | You do not have permission to perform this action | AUTHZ_PERMISSION_DENIED |

Public messages do not need to expose the exact internal cause. However, they also should not mislead the user. If the IdP is experiencing an outage, users need to know the service is temporarily unavailable rather than repeatedly resetting their password.

## 4. Preventing account enumeration

**Account enumeration** occurs when an attacker determines which accounts exist, are active, are locked, or have a specific authentication method enrolled. This information can assist phishing, credential stuffing, social engineering, and recovery attacks.

### Common leakage channels

- Different messages for "email does not exist" vs. "wrong password."
- Different HTTP statuses or response bodies for different account states.
- Measurable differences in response times.
- A recovery page confirming whether an email address is registered.
- An OTP-sending API returning account-specific details.
- A registration page revealing that an email is already in use.
- MFA enrollment indicating whether the user has TOTP or a passkey enabled.

### How to reduce enumeration

- Use consistent public messages for invalid credential cases.
- Keep response shape and status stable where consistent with the API contract.
- Avoid code paths with large timing disparities; run an equivalent password verification path when an account does not exist if appropriate.
- Rate limit login, recovery, OTP sending, and account lookup.
- Do not return the list of enrolled MFA or recovery methods before the user proves control of the account.
- Do not confirm account existence in password reset forms; send notifications to the registered channel.
- Monitor enumeration patterns by IP, device, network, and account identifier.

Every response does not need to be identical in every context. Once the user has authenticated or completed appropriate proof-of-control, the system can provide more specific guidance. The goal is to prevent unauthenticated callers from using public endpoints to compile a list of accounts.

## 5. Password and recovery error messages

Login messages should tell the user what to do next without revealing whether a password is partially correct, whether an account exists, or internal state.

### Appropriate message examples

- "Invalid sign-in credentials. Please check and try again."
- "You cannot sign in right now. Please try again later or use official support channels."
- "Your session has expired. Please sign in again."
- "Unable to complete additional verification. Try another registered method."
- "If an account exists for this address, recovery instructions will be sent to the registered channel."

### Messages to avoid

- "This email does not exist."
- "Your account is an administrator, but it has been locked."
- "The password is wrong at the sixth character."
- "Your OTP is close."
- "The account has SMS MFA enabled but no passkey."
- "User ID 48392 is not in the database."

### Helping restricted users

If an account is temporarily locked or needs assistance, you can include a link to the official help page and an incident reference code. The reference code must not contain an account ID, token, or sensitive reason code. Do not ask users to send passwords, OTPs, or recovery codes to the helpdesk.

## 6. HTTP status and API error contracts

APIs need semantically accurate status codes so clients can handle errors consistently. Status codes should not reveal more internal state than necessary.

| HTTP status | Common meaning | Example |
|---|---|---|
| 400 Bad Request | Malformed request or missing required fields | Invalid request body |
| 401 Unauthorized | Missing or invalid credentials | Invalid bearer token |
| 403 Forbidden | Authenticated but not permitted | Missing permission |
| 404 Not Found | Resource does not exist or is hidden by policy | Resource hidden to prevent enumeration |
| 409 Conflict | Conflicting business state | Challenge already used |
| 429 Too Many Requests | Rate limited | Too many OTP attempts |
| 500 Internal Server Error | Unexpected internal error | Processing bug |
| 502/503/504 | Gateway or dependency cannot serve request | IdP unavailable, upstream timeout |

### 401 and WWW-Authenticate

For HTTP authentication, 401 typically includes a `WWW-Authenticate` challenge matching the supported scheme. For bearer tokens, the API can return an appropriate challenge and standardized error code. Do not include tokens, sensitive claims, or signature verification details in the response.

### 403 is not a password error

If a token is valid but the user lacks permission, return an authorization denial per the API contract. Do not repeatedly prompt the user to re-enter their password to resolve missing permissions. For actions that support step-up authentication, the response can direct the client into a designed additional verification flow.

### 429 and Retry-After

When rate limiting, you may provide `Retry-After` or safe retry guidance. Do not return the remaining number of attempts if that helps an attacker optimize brute-force attacks. Clients should apply backoff rather than aggressively auto-retrying.

## 7. Structured error responses

Structured responses help clients handle errors consistently and avoid parsing free-form error strings.

Example:

~~~json
{
  "type": "https://api.example.test/problems/authentication-failed",
  "title": "Authentication failed",
  "status": 401,
  "detail": "Invalid or expired credentials.",
  "instance": "/requests/req-7f31",
  "code": "AUTH_CREDENTIAL_REJECTED"
}
~~~

This is an illustrative example following the Problem Details style. Public fields must be chosen carefully:

- `type`: URI identifying the error type, not a path to a stack trace.
- `title`: short title containing no secrets.
- `status`: corresponding HTTP status.
- `detail`: safe message containing no sensitive root causes.
- `instance`: request reference ID that does not disclose personal identifiers.
- `code`: stable code for client handling that does not encode sensitive account state.

Never return raw exception messages, SQL errors, table names, file paths, internal hostnames, secret key IDs, or stack traces. Clients should not depend on `detail` text for control flow; use documented `status` and `code` values.

## 8. MFA, passkey, and step-up errors

MFA involves multiple states: challenge not started, challenge expired, incorrect code, rejected push, unavailable authenticator, or revoked factor. Messages must help the user proceed without revealing the registered methods of an unverified account.

### TOTP

- Do not indicate which digit of the code was wrong.
- Do not expose seeds or secrets in responses or logs.
- Limit attempt counts and challenge resend rates.
- If clock skew may be the cause, guide the user to check automatic time settings after they have proven account ownership.
- Do not widen the TOTP acceptance window indefinitely just to reduce support tickets.

### Push MFA

- Do not reveal whether another account has push MFA enabled.
- Prompts not initiated by the user must be rejectable and reportable.
- When rate limited, responses must not encourage the user to approve an old prompt.
- Record prompt counts, outcomes, and necessary context; do not store secrets.

### Passkey/WebAuthn

- Do not return credential IDs or passkey lists for an unverified account.
- Distinguish challenge, origin/RP ID, user verification, and credential state errors in internal logs.
- Public responses should guide the user to retry or use a registered recovery method.
- Do not treat every WebAuthn error as a password failure.

### Step-up

If an action requires step-up authentication, the response should state that additional verification must be completed through the official flow. The challenge must be bound to the session, action, resource, and expiration; never accept stale challenges or challenges issued for a different action.

## 9. Token, session, and federation errors

Credential errors may include:

- Malformed token or invalid signature.
- Untrusted issuer.
- Audience mismatch with the resource server.
- Token used before `nbf` or after `exp`.
- Revoked token or failed introspection verification.
- Session idle or absolute timeout expired.
- Session rotated or revoked following recovery or a risk event.
- OIDC `state`/`nonce` mismatch.
- Authorization code already consumed or expired.
- Federation metadata/JWKS unavailable or key rotation in progress.

### Public response vs. internal reason

For end-user requests, an invalid token can usually be answered by prompting the user to sign in again. For service-to-service calls, logs need reason codes to distinguish audience mismatch, issuer mismatch, signature failure, or dependency outage. You do not need to send full verification reasons to untrusted callers.

### Dependency failure

If the introspection endpoint, JWKS endpoint, or IdP times out, the system must decide according to a clear policy:

- Do not assume a token is valid when it cannot be verified.
- Verified cached keys may be used within safe limits if permitted by protocol and policy.
- Alert when the key cache becomes stale or cannot refresh.
- Return 503/504 or an appropriate temporary error instead of reporting an invalid password.
- Do not let clients retry infinitely; apply backoff and `Retry-After` where appropriate.

## 10. Errors and privacy in logs

Authentication logs are valuable for detecting brute force, credential stuffing, MFA fatigue, and account takeover. However, logs can also become a central store of sensitive data.

### Never log directly

- Passwords or password confirmations.
- OTPs, TOTP seeds, recovery codes, and backup codes.
- Access tokens, refresh tokens, ID tokens, or authorization codes.
- Session cookies, raw session IDs, and bearer credentials.
- Private keys, API secrets, client secrets, or signing secrets.
- Full login/recovery request bodies if they contain credentials.
- URL query strings containing tokens or recovery information.

### May be logged with purpose and controls

- Event type and result.
- UTC timestamp and service/node ID.
- Random request/correlation ID.
- Pseudonymized principal reference or protected internal ID.
- Authentication method at the necessary level of detail.
- Secret-free reason code.
- Minimal risk signals needed for abuse detection.
- Source network information when justified, time-bounded, and properly controlled.

Not every field needs to be logged for every event. Use field allowlisting and purpose limitation rather than logging entire requests and trying to scrub secrets afterward.

## 11. Pseudonymization and identifying data

IP addresses, emails, phone numbers, device identifiers, user agents, geolocation, and authentication history can constitute personal data or contextually sensitive data.

### Reducing identifiability

- Use an internal principal ID instead of email in routine logs.
- Use HMAC with a protected key to create a stable identifier for correlation when needed.
- Avoid plain email hashes because attackers can guess and reverse them via dictionaries.
- Truncate or omit IP addresses when full precision is unnecessary.
- Do not collect browser fingerprints without a clear purpose, legal/policy basis, and risk assessment.
- Do not link authentication data with advertising analytics or third-party tracking.

Pseudonymization is not anonymization. If the organization can still link an identifier back to a person using a key or mapping table, the data must still be protected as identifiable data.

## 12. Data minimization and purpose limitation

Collect and process only the data necessary for defined authentication, account protection, audit, or operational purposes.

Before adding a field to logs or telemetry, answer:

1. What specific purpose does this field serve?
2. Is there a less intrusive way to achieve that purpose?
3. Who needs access and for how long?
4. Can it be pseudonymized, aggregated, or reduced in granularity?
5. If the data is exposed, what is the impact on the user?
6. Can the data be deleted once its purpose expires?

For example, to count failed login attempts, the system can maintain a counter keyed by a protected account reference and time window rather than storing passwords, full request bodies, and every browser header.

## 13. Retention and log access control

There is no single log retention period suitable for every organization. Retention must be based on security purpose, legal obligations, investigative needs, and data minimization principles.

### Designing retention

- Classify authentication events, security audits, application diagnostics, and analytics.
- Define retention per category instead of keeping everything indefinitely.
- Delete or aggregate data once its purpose ends.
- Maintain legal holds only when justified and with an assigned owner.
- Control copies in backups, data lakes, SIEMs, and ticketing systems.
- Audit data lifecycles when switching logging providers.

### Access control

- Only required teams and roles should view detailed authentication logs.
- Enforce RBAC/ABAC, MFA, and auditing for log access.
- Separate log system administration privileges from privileges to modify log-emitting applications.
- Detect bulk queries or anomalous access patterns.
- Mask personal data in default dashboards.
- Require an approval workflow when unmasked details must be accessed for an investigation.

Logs can contain evidence of user behavior and internal operations. Never treat logs as harmless simply because they are machine-generated.

## 14. Audit logs vs. diagnostic logs

These two log types serve different purposes:

| Type | Purpose | Examples |
|---|---|---|
| Security audit | Record significant events, source, and outcome | Login success, MFA factor added, recovery completed |
| Diagnostic log | Support troubleshooting and operations | IdP timeout, session store latency |
| Metrics | Count/aggregate states | Login failure rate, MFA rejection count |
| Trace | Correlate requests across services | Gateway to authentication service |

Audits require integrity, traceability, and strict access control. Diagnostic logs require data limits and must avoid recording sensitive payloads. Metrics should use labels with bounded cardinality and never place emails or tokens into labels. Traces must never carry bearer credentials in baggage or span attributes.

### Safe audit event example

~~~json
{
  "event_type": "authentication.login",
  "event_id": "evt-91a2",
  "timestamp": "2026-11-22T08:30:00Z",
  "service": "web-auth",
  "principal_ref": "pseudonymous-7f31",
  "method": "passkey",
  "result": "success",
  "reason_code": "AUTH_SUCCESS",
  "request_id": "req-7f31"
}
~~~

This example contains no passwords, tokens, session cookies, private keys, or raw authenticator responses. If deep investigation is required, the system can use an approved workflow to resolve the principal reference in a controlled datastore.

## 15. Error handling must not create side channels

An attacker can observe more than just message content:

- HTTP status.
- Response length.
- Timing.
- Redirect destination.
- Whether a cookie is set.
- Number of emails/OTPs sent.
- Differences in retry behavior.
- Response size and structure.

These differences can disclose account existence, MFA methods, lock state, or credential type.

### Reducing side channels

- Normalize public responses where anti-enumeration is required.
- Use consistent redirect and cookie behavior.
- Apply rate limiting and abuse detection across multiple layers.
- Do not expose public account/method lookup endpoints.
- Reduce measurable timing disparities.
- Do not send emails/OTPs unboundedly on every request; enforce cooldowns.
- Do not expose account state in URLs or referrers.

The system does not need to be completely indistinguishable in timing in every single case. Prioritize eliminating clear, repeatable, and exploitable disparities, and benchmark in realistic environments.

## 16. Dependency failures and fail-safe design

Authentication typically depends on IdPs, databases, directories, MFA providers, HSM/KMS, session stores, NTP, and notification services.

### When a dependency fails

- **IdP unavailable:** do not verify new identities; display a temporary error.
- **JWKS refresh failure:** use verified cached keys within policy limits; do not trust unverified new keys.
- **Session store unavailable:** do not create default sessions or bypass session checks.
- **MFA provider unavailable:** do not silently skip MFA; provide an approved fallback option.
- **Directory unavailable:** do not infer memberships or roles from missing data.
- **KMS/HSM unavailable:** do not fall back to unmanaged backup secrets.
- **Time service unhealthy:** do not arbitrarily widen leeway or disable expiry checks.
- **Notification provider unavailable:** log and retry within limits; do not leak recovery tokens in logs.

### Retries and circuit breakers

Retries must use exponential backoff, jitter, deadlines, and attempt limits. Aggressive retries can further overload an IdP or MFA provider. Circuit breakers and bulkheads help contain cascading failures, but must never turn a failed dependency state into successful authentication.

If a break-glass mechanism exists, it must be a dedicated procedure tied to an individual identity, narrow scope, approval, time limit, audit trail, and post-use review. Never create unmanaged shared accounts to replace an IdP.

## 17. Detecting abuse through authentication errors

Authentication errors can serve as signals for:

- Credential stuffing: testing leaked credentials across many accounts.
- Password spraying: testing a few common passwords across many accounts.
- Brute force: trying many passwords against a single account.
- MFA fatigue: flooding push requests to pressure a user into approving.
- OTP brute force: guessing many short codes within a window.
- Token replay: reusing stolen tokens or signed requests.
- Account recovery abuse: sending repeated reset requests or hijacking recovery channels.
- Enumeration: probing accounts, emails, MFA methods, or lock states.

### Signals to monitor

- Failure rate by account reference, IP/network, and device/risk signal.
- Number of accounts targeted from the same source.
- Number of sources targeting one account within a short window.
- MFA prompts sent and denied.
- OTP resends and verification failures.
- Unusual login success following a burst of failures.
- Recovery method or passkey changes immediately after a risky login.
- Token validation failures broken down by issuer/audience/time reason.

Do not rely on a single signal to permanently auto-lock accounts. Combine risk scoring, rate limiting, step-up verification, notifications, and review workflows to avoid false positives and attacker-induced denial of service.

## 18. Login error handling example

**Context:** A user submits a POST login request. Either the password is wrong or the account does not exist. Internally, the system can distinguish the two cases, but the public response must mitigate account enumeration.

### Processing flow

1. Validate request format, CSRF, and rate limits.
2. Normalize the identifier according to policy.
3. Look up the account; if missing, execute an appropriate equivalent path to reduce timing differences.
4. If the account exists, verify the password using the password hashing library.
5. If credentials are invalid, increment counters/risk signals and return a generic message.
6. Log the internal reason code along with the request ID, without logging the password or body.
7. If thresholds are exceeded, apply delay/challenge or temporary restriction per policy.
8. If the user requests recovery, return a generic response and send instructions to the registered channel if applicable.

### Example response

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store
~~~

~~~json
{
  "type": "https://api.example.test/problems/authentication-failed",
  "title": "Authentication failed",
  "status": 401,
  "detail": "Invalid sign-in credentials. Please try again or use the official recovery process.",
  "instance": "/requests/req-7f31",
  "code": "AUTH_CREDENTIAL_REJECTED"
}
~~~

### Example internal event

~~~json
{
  "event_type": "authentication.failure",
  "request_id": "req-7f31",
  "principal_ref": "pseudonymous-7f31",
  "reason_code": "PASSWORD_VERIFY_FAILED",
  "result": "failure",
  "source_service": "web-auth"
}
~~~

Do not log raw identifiers if unnecessary; if operations must look up an account, use a separate mapping store with access control and auditing. Never log passwords, password hashes, OTPs, cookies, or tokens.

## 19. Testing authentication errors and privacy

Test in an authorized environment with synthetic accounts, tokens, and secrets:

| Test case | Expected result |
|---|---|
| Existing account, wrong password | Public response does not reveal account state |
| Non-existent account | Equivalent response in content and shape |
| Both login cases above | No clear, repeatable timing difference |
| Locked account | Status not disclosed to unauthenticated callers |
| Correct password, MFA incomplete | Only limited challenge returned; no full session issued |
| Wrong MFA code | Does not reveal wrong position or secret |
| Expired token | Client prompted to re-authenticate per contract |
| Wrong audience/signature on token | Rejected; detailed reason kept in internal logs only |
| Valid token, insufficient permission | Authorization denial; does not report wrong password |
| IdP timeout | Temporary error; not converted to invalid credential |
| Session store failure | Does not fail-open or create unverified session |
| Rate limit triggered | 429/Retry-After per policy; does not leak account threshold |
| Recovery for non-existent account | Public response does not confirm account |
| Repeated OTP send | Cooldown/rate limit enforced; no unbounded sending |
| Error response with stack trace | No internal details exposed |
| Response with SQL/database details | Schema or backend data not exposed |
| Authorization header in logs | Redaction strips value |
| Password/OTP/recovery code in logs | Secret scanning/tests confirm none stored |
| Token/session ID in traces | Absent from baggage/spans |
| Email/IP/device identifier in metric labels | No raw personal data present |
| Unauthorized log viewer | Access denied and audited |
| Retention expired | Data deleted/aggregated per policy |
| Break-glass used | Actor, approval, expiry, and review recorded |
| Authentication dependency outage | Fail-safe behavior and alerts triggered |

### Operational metrics

- Login failure rate by aggregated reason code.
- Account enumeration / rate-limit signal rate.
- MFA failure, denial, and push fatigue signals.
- Dependency timeout rate and authentication availability.
- Mean time to detect and respond to credential abuse.
- Count of secrets detected in logs/traces/analytics.
- Count of unauthorized role log accesses.
- Percentage of data deleted per retention policy.
- Count of authentication events missing a request ID or audit context.

## 20. Authentication error and privacy checklist

- [ ] Distinguish authentication failure, authorization denial, challenge, and dependency failure.
- [ ] Public responses do not disclose account existence, lock state, or MFA enrollment.
- [ ] Content, status, and timing are reviewed to minimize enumeration.
- [ ] Error codes are stable and encode no sensitive state.
- [ ] Never return stack traces, SQL errors, paths, or internal hostnames.
- [ ] 401, 403, 429, and 5xx are used with accurate HTTP semantics.
- [ ] Retries have backoff, deadlines, and attempt limits.
- [ ] Dependency failures never turn into successful authentication or wrong-password messages.
- [ ] Never log passwords, OTPs, recovery codes, tokens, cookies, or private keys.
- [ ] Logs use field allowlists and safe reason codes.
- [ ] Pseudonymization uses protected keys; do not confuse with anonymization.
- [ ] Data collection has a defined purpose, owner, and retention period.
- [ ] Log access is restricted, audited, and monitored.
- [ ] Metrics and traces contain no secrets or raw personal identifiers.
- [ ] Detection covers credential stuffing, spraying, MFA fatigue, and recovery abuse.
- [ ] Investigation and support workflows exist for restricted accounts.
- [ ] Break-glass access has narrow scope, approval, expiry, and audit.
- [ ] Test for enumeration, timing, response leakage, log leakage, and dependency outages.

## Key takeaways

An authentication error is both an authentication outcome and an operational and security signal. Separate public messages from internal diagnostics, distinguish credential errors from dependency and authorization errors, and use consistent responses to reduce account enumeration.

Privacy must be built in from the moment logs are emitted: never store passwords, OTPs, recovery codes, tokens, cookies, or private keys; collect data strictly for defined purposes; pseudonymize where appropriate; and enforce viewer access controls and retention limits. Errors should give users enough guidance to take the next step and give operations teams enough context to investigate, without handing attackers data to compromise accounts.
