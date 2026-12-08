# Authentication event

An authentication event is a record capturing a meaningful step in the authentication lifecycle of a user, device, or session. These events help operations teams understand whether a login was attempted, accepted, rejected, or interrupted; which authentication factor was used; how sessions are created, renewed, or revoked; and whether any anomalous indicators require investigation.

In web applications, authentication activities cross multiple boundaries: the UI running in the browser, the login endpoint, the identity service, the session or token store, the reverse proxy, and the monitoring system. Each layer sees a different slice of the process. To obtain reliable data, the system must clearly define which events are emitted where, what their outcomes mean, and what data is permitted to be logged.

Authentication events are operational and security data that can contain traces of accounts, devices, and access behavior. Poor design can leak credentials, generate false alerts, or prevent incident responders from reconstructing the timeline. This lesson explains how to design, collect, protect, and use authentication events in web applications.

## 1. Distinguishing authentication events from UI events

A browser-side event only describes what the browser observed. For example, a user clicked the login button, a form was submitted, the page transitioned to an MFA step, or a login popup was closed. These events are useful for analyzing UX and UI errors, but they do not prove an identity was authenticated.

Authentication outcomes must be recorded at the component authoritative for deciding the outcome, typically the authentication service or session-managing backend. The backend emits a login-succeeded event only after verifying credentials, applying policies, creating or rotating a session, and completing required authentication steps. If events were recorded solely from JavaScript, a user could invoke the logging function directly or tamper with payloads to fabricate fake success events.

| Source | Example | Trust value |
|---|---|---|
| Browser UI | `login_form_submitted`, `mfa_screen_opened`, `popup_closed` | UX signal; can be modified, spoofed, or lost when the tab closes |
| API gateway or reverse proxy | Request to login endpoint, status code, request ID | Shows the request traversed the network layer; does not prove authentication succeeded |
| Authentication service | Credential accepted/rejected, MFA verified, policy denied | Authoritative source for authentication outcomes |
| Session/token service | Session created, rotated, revoked; refresh token reuse detected | Authoritative source for session and token lifecycle |
| Monitoring system | Correlation, aggregation, alerts, risk scores | Analytical output derived from source events; does not replace raw records |

A request returning HTTP 200 is not necessarily a successful login. The endpoint might return an MFA prompt page, a generic message for both existing and non-existing accounts, or a page containing a business error. Conversely, a successful login may end in a redirect. Record outcomes from the actual authentication state rather than inferring from status codes or redirect URLs.

UI events and backend events can be linked via a server-issued request ID or correlation ID. When joining data, always preserve the emitter source and trust level of each event. Never promote a browser event to proof of authentication solely because its timestamp or event name matches a backend record.

## 2. Building an event taxonomy

A consistent taxonomy ensures dashboards, alerts, and investigations share the same semantics. Event names should be stable and describe a specific action or state transition, avoiding collapsing distinct outcomes into a generic name like `login_event`.

| Category | Suggested event name | When recorded |
|---|---|---|
| Login | `auth.login.attempted` | Backend receives login request and begins processing |
| Login | `auth.login.succeeded` | Backend successfully authenticates and completes session creation or corresponding authorization |
| Login | `auth.login.failed` | Backend rejects credentials or cannot complete the authentication step |
| Policy | `auth.login.denied` | Access policy denies the request, e.g., locked account or unmet device posture |
| MFA | `auth.mfa.challenge_issued` | System requires an additional factor |
| MFA | `auth.mfa.succeeded` / `auth.mfa.failed` | Backend verifies MFA result |
| MFA | `auth.mfa.factor_enrolled` / `auth.mfa.factor_removed` | Authentication factor is added or removed |
| Recovery | `auth.recovery.requested` / `auth.recovery.completed` | Account recovery flow starts or completes |
| Session | `auth.session.created` | New session is created |
| Session | `auth.session.rotated` | Session identifier is replaced, e.g., after login or privilege elevation |
| Session | `auth.session.refreshed` | Session or credential is successfully renewed |
| Session | `auth.session.revoked` / `auth.session.expired` | Session is revoked or expired |
| Token | `auth.token.issued` / `auth.token.rejected` | Token is issued or rejected during verification |
| Token | `auth.refresh.reuse_detected` | Refresh token was reused in violation of rotation policy |
| Logout | `auth.logout.completed` | Backend has revoked or terminated the session |
| Account | `auth.account.locked` / `auth.account.unlocked` | Lock state changes |
| Privilege | `auth.privilege.elevated` / `auth.privilege.changed` | Session privileges or assurance level changes |

The taxonomy can be adapted to your architecture, but must distinguish the following states:

- `attempted`: request received, no conclusion yet.
- `challenged`: system requires further proof, such as MFA.
- `succeeded`: described step completed successfully.
- `failed`: verification failed or process could not complete.
- `denied`: policy actively refused access.
- `abandoned`: reliable evidence exists that the flow was abandoned; do not infer solely from a missing completion event.
- `unknown`: insufficient data to conclude, e.g., timeout before backend determined state.

Do not record `auth.login.succeeded` when only an MFA challenge has been issued. For multi-step authentication, record each step separately and emit the login-completed event only after all requirements are met. Similarly, `auth.logout.completed` must reflect that the backend revoked or terminated the session; clearing UI state or closing a tab is insufficient.

An event may result from multiple retries. Retain `attempt_id` or a correlation ID to link steps of the same flow without losing history. When a request is retried, use a distinct event ID per record and an appropriate idempotency key for business operations.

## 3. Designing the event contract

An event contract is the shared data structure used by services to emit and consume events. A stable schema lets systems search and analyze without guessing field meanings.

A record may include the following fields:

| Field | Meaning | Rule |
|---|---|---|
| `event_id` | Unique ID of the record | Generated at the emitter; never reused when creating a new event |
| `event_name` | Name per taxonomy | Use a versioned catalog and validate |
| `schema_version` | Schema version | Increment on breaking changes |
| `occurred_at` | Time the event actually occurred | UTC, synchronized server clocks |
| `recorded_at` | Time the system durably persisted it | Helps detect pipeline latency |
| `outcome` | Result of the described step | Enumerated values, no free-form sentences |
| `reason_code` | Normalized reason code | Do not place error messages containing user data here |
| `actor_ref` | Reference to the acting user or principal | Use internal identifier or controlled pseudonymous value |
| `session_ref` | Session reference | Not the actual session ID or cookie |
| `attempt_id` | Links steps of a single authentication attempt | Must not contain username or token |
| `request_id` / `trace_id` | Links logs across services | Generated or validated at a trusted boundary |
| `auth_method` | Authentication method | E.g., password, passkey, SSO |
| `factor` | Verified factor | E.g., password, TOTP, WebAuthn |
| `assurance_level` | Assurance level concluded by the system | Per the application's policy model |
| `source` | Emitting service | Service name and environment |
| `client_context` | Minimized device/browser context | Keep only necessary fields with clear purpose |
| `policy_version` | Applied policy version | Aids explaining historical decisions |

Example JSON with sensitive data removed:

```json
{
  "event_id": "evt_01J9Z6M7R2",
  "event_name": "auth.login.failed",
  "schema_version": 1,
  "occurred_at": "2026-11-22T08:15:30.412Z",
  "recorded_at": "2026-11-22T08:15:30.419Z",
  "outcome": "failed",
  "reason_code": "INVALID_CREDENTIAL",
  "actor_ref": "usr_ref_7f2c",
  "session_ref": null,
  "attempt_id": "att_01J9Z6KQ",
  "request_id": "req_01J9Z6JX",
  "auth_method": "password",
  "factor": "password",
  "assurance_level": "none",
  "source": {
    "service": "identity-api",
    "environment": "production"
  },
  "client_context": {
    "browser_family": "Chromium",
    "platform_family": "Windows",
    "device_class": "desktop"
  },
  "policy_version": "login-policy-12"
}
```

This example uses UTC timestamps and a generic reason code. Do not include emails, passwords, OTPs, tokens, or cookies in events. If counting attempts against the same account is needed, use a backend-generated pseudonymous reference and restrict access to data capable of reverse mapping.

Not every event requires every field. For events occurring before the principal is known, `actor_ref` may be absent; for session-creation events, `session_ref` can be attached after the session exists. Define required fields per event type, validate data types, and reject or route schema-invalid records to a dead-letter queue. Avoid filling non-applicable fields with dummy values like empty strings, as this distorts statistics.

## 4. Protecting secrets and personal data

Authentication logs are attractive targets because they are frequently centralized and retained long-term. The most important rule is to log only data required to understand and investigate the event, never logging reusable credentials or secrets.

Do not log the following values into logs, traces, metric labels, or event payloads:

- Passwords, temporary passwords, OTPs, recovery codes, and security answers.
- Access tokens, refresh tokens, authorization codes, API keys, private keys, or `Authorization` header contents.
- Session cookies, actual session IDs, CSRF token values, and URLs containing those credentials.
- Raw request/response bodies of login, MFA, password-change, or account-recovery endpoints.
- WebAuthn assertion/attestation payloads, private credential material, or raw challenge data unless an evaluated need exists.
- Query strings or fragments that may contain reset codes, OAuth codes, tokens, or personal data.

Do not automatically log entire request, principal, or exception objects. These objects may contain passwords, tokens, emails, phone numbers, cookies, or SSO provider payloads. Build an event DTO containing only permitted fields and serialize using an allowlist.

For account identifiers in failed events, avoid storing cleartext emails or usernames if the goal is solely to count and correlate attempts. You can apply HMAC with a system-private key over a normalized identifier to produce a pseudonymous `actor_ref`. HMAC enables correlating events without directly exposing input values, yet remains linkable to the same individual. Restrict access, key lifecycle, usage scope, and retention; do not call pseudonymous data anonymous.

IP addresses and user-agents can also be personal or identifying data. Collect them only for specific security purposes with defined retention policies and access controls. If grouping attack sources is needed, normalize to network ranges or use a keyed transformation with an appropriate expiration. Do not trust the `X-Forwarded-For` header from arbitrary clients; accept source addresses only as confirmed by trusted proxies per deployment configuration.

Restrict log read permissions by role. Support staff may not need network source data or mappable account references; incident responders may require higher privileges during investigations. Audit log searches, exports, and permission changes. Set retention based on purpose, compliance, and risk; purge or aggregate upon expiration according to defined procedures.

## 5. Recording events at the backend

Events should be emitted from where the business state is accurately known. For login, emit `attempted` when the backend begins processing and `succeeded` or `failed` once an outcome is reached. When MFA is triggered, log the challenge and MFA outcome separately. When creating a session, emit the session event after the session store confirms success.

The simplified Java example below illustrates creating a failure record with selected fields. This is illustrative pseudocode; `AuthEvent`, `EventPublisher`, and `RequestContext` are application components, not standard Java APIs.

```java
public void recordLoginFailure(
        String pseudonymousActorRef,
        String attemptId,
        String requestId,
        String reasonCode,
        RequestContext context) {

    AuthEvent event = new AuthEvent(
        UUID.randomUUID().toString(),
        "auth.login.failed",
        1,
        Instant.now(),
        "failed",
        reasonCode,
        pseudonymousActorRef,
        null,
        attemptId,
        requestId,
        context.authMethod(),
        context.clientContext(),
        "login-policy-12"
    );

    eventPublisher.publish(event);
}
```

The code accepts only `pseudonymousActorRef` and filtered context. Never pass passwords, raw usernames, cookies, or full HTTP requests into event-recording methods. `reasonCode` must come from a fixed catalog such as `INVALID_CREDENTIAL`, `ACCOUNT_LOCKED`, `MFA_REQUIRED`, or `RATE_LIMITED`, not arbitrary exception messages.

Emission timing depends on the state described. Emitting `auth.session.created` before the session store creates the session can cause logs to claim a session exists when the actual operation failed. If an event must reflect data changes in the same transaction, consider the transactional outbox pattern: write the outbox record within the same database transaction as the business change, then have a worker forward it to the message broker. This reduces the risk of committed state changes with lost events.

Not all events require the same delivery guarantees. UI analytics events may tolerate minor loss; audit events for login, session revocation, or MFA factor changes require higher durability and traceability. Classify requirements before choosing queues, retries, and retention.

## 6. Collecting signals from the browser

The browser remains useful for understanding authentication UX. Signals may include form submission, user starting or canceling MFA, SSO popup closure, client-side WebAuthn API errors, or UI network errors. They help distinguish user abandonment from backend errors and pinpoint UI areas with high failure rates.

However, browser payloads must be treated as untrusted data. Users can modify JavaScript, replay requests, fabricate events, or alter timestamps. Never use client events to unlock accounts, mark login as succeeded, revoke sessions, or make authorization decisions.

A minimal UI event might look like:

```javascript
const uiEvent = {
  event_name: "auth.ui.mfa_cancelled",
  schema_version: 1,
  occurred_at: new Date().toISOString(),
  attempt_id: serverIssuedAttemptId,
  page_id: pageTelemetryId
};

telemetry.track(uiEvent);
```

This example merely illustrates sending signals to a telemetry SDK. `serverIssuedAttemptId` should be backend-issued, short-lived, and contain no account identifiers or credentials. `pageTelemetryId` links activity only within the needed scope. Never append emails, phone numbers, input field values, tokens, or full URLs to the payload.

If sending events directly to a collection endpoint, the endpoint must enforce size limits, a schema allowlist, rate limits, and source checks. Use HTTPS, restrict CORS to strictly required origins, and configure CSP `connect-src` for the telemetry endpoint. Never enable wildcard CORS with credentials. The telemetry endpoint must have zero permissions to mutate authentication state. If the endpoint uses session cookies, evaluate CSRF and appropriate same-site policies; if cookies are unnecessary, design it to be independent of authenticated sessions.

Browser data can be lost when tabs close, networks drop, or browsers block background requests. Therefore, the backend must independently log critical security outcomes. When joining UI and backend events, display the emitter source, trust level, and join status so investigators are not misled.

## 7. Handling ordering, duplicates, and time

Events can arrive at the monitoring system out of order. A message queue may retry, a consumer may reprocess, and a service may flush delayed events after connectivity recovers. The pipeline must distinguish occurrence time from receipt time.

- `occurred_at` represents when the emitter recorded the event.
- `recorded_at` represents when the record was durably stored at the source.
- `received_at` represents when the collection system received the event.

Use UTC clocks and synchronize server time. Monitor clock skew; never rely solely on browser timestamps to order security events. For steps within a single authentication attempt, `attempt_id`, `request_id`, and server-issued sequence numbers are more reliable than comparing timestamps alone.

Consumers should be idempotent. Use `event_id` as a deduplication key and store processed state for an appropriate window. Do not delete duplicate records from the audit trail if policy mandates full trace retention; instead, flag duplicates or deduplicate at the analysis layer. When an event fails schema validation or cannot be processed after retries, route it to a controlled dead-letter queue and alert the owner.

Do not merge events solely because they share the same name and account. One user may log in across multiple devices or multiple times within a short span. Use scoped correlation keys such as `attempt_id`, `session_ref`, or `request_id`; avoid coarse keys that collapse independent sessions into one.

## 8. Detecting anomalous behavior

A single event rarely suffices to conclude an attack. Value lies in correlating multiple events across time, accounts, network sources, devices, authentication methods, and session states. Each rule must specify input data, thresholds, severity, false-positive mitigation, and response actions.

| Signal | Event correlation | Interpretation |
|---|---|---|
| Brute force | Multiple consecutive `auth.login.failed` for the same account ref or source within a window | Possible password guessing; could also be a user mistyping repeatedly |
| Password spraying | One source trying one password or similar pattern across many account refs | Possible distributed account attack; avoid mass lockouts caused by shared NAT |
| Credential stuffing | Multiple accounts experiencing failures and some successes from automated-looking sources or devices | Correlate with velocity, ASN, source reputation, and login history |
| MFA fatigue | Multiple `auth.mfa.challenge_issued` or `auth.mfa.failed` without valid completion | User may be pressured to approve; notify user and throttle challenges |
| Anomalous login | Success from new device, new network region, or following a failure burst | Risk evaluation signal, not definitive proof |
| Session/token abuse | `auth.refresh.reuse_detected`, abnormal session rotation, or repeated token rejections | Could indicate cloned tokens or concurrent clients using refresh tokens |
| Account takeover | New login followed by changes to MFA factors, recovery email, or access rights | Correlate event chains by account and session |

An illustrative query to detect repeated failures per account reference within a time window:

```sql
SELECT
    actor_ref,
    COUNT(*) AS failed_attempts,
    MIN(occurred_at) AS first_seen,
    MAX(occurred_at) AS last_seen
FROM auth_events
WHERE event_name = 'auth.login.failed'
  AND occurred_at >= CURRENT_TIMESTAMP - INTERVAL '10 minutes'
GROUP BY actor_ref
HAVING COUNT(*) >= 8;
```

Time syntax and aggregate functions may vary across SQL/SIEM platforms. The threshold in the example is illustrative only, not a universal rule. A company with many users behind shared NAT, automated testing services, or kiosk devices may generate legitimate bursts of failures. Tune according to baselines, application tiers, and risk levels.

Combine multi-dimensional signals to avoid relying on a single indicator. For example, many failures from one IP might be an office behind NAT; multiple accounts targeted from one source with identical user-agents and high velocity warrants deeper investigation. User-agents can be spoofed and IP geolocation is approximate; never rely on these values alone to establish identity or lock accounts.

Detecting refresh token reuse requires understanding rotation design. If multiple legitimate tabs refresh nearly simultaneously, the system may record false reuse. Implement client-side synchronization, a grace window if architecture permits, and clear revocation policies. When genuine reuse is detected, link the event to the token family using a pseudonymous reference, never logging the raw token.

## 9. Alerting and response workflows

A useful alert must tell the on-call responder what happened, the blast radius, confidence level, and next verification steps. Alerts must not contain passwords, OTPs, tokens, cookies, or full URLs with sensitive queries.

An alert rule can define:

1. **Condition:** failure counts or targeted account counts exceed baseline within a time window.
2. **Scope:** affected application, environment, emitter, and account ref groups.
3. **Severity:** based on account count, whether success followed failures, MFA impact, and privilege level.
4. **Evidence:** event IDs, request IDs, time range, reason codes, and related event counts.
5. **Action:** verify source, inspect login/MFA/session sequence, apply rate limits or temporary locks per approved policy.
6. **Closure:** record findings, actions taken, and closure reason.

During investigation, start from an event ID or request ID and pivot across `attempt_id`, `actor_ref`, and `session_ref`. Reconstruct the timeline across backend, session service, gateway, and browser signals. Check whether success actually followed a challenge, whether the session rotated, and whether authentication factors were added or removed immediately after login.

Do not automatically mass-lock accounts based solely on failure counts from a single IP address. That can turn logging into a denial-of-service vector. Prefer multi-dimensional rate limiting, risk-based step-up authentication, and controlled recovery workflows. For privileged accounts or suspected token compromise, session revocation, forced re-authentication, and escalation to the incident response team may be required.

## 10. Protecting audit trail integrity

If someone with application admin privileges can alter or delete authentication logs without leaving traces, the data loses investigative value. Systems must separate duties across event emitters, collection pipelines, platform administrators, and log readers.

Operational controls may include:

- Shipping logs off application servers to a centralized store with restricted write permissions.
- Using authenticated, encrypted transport; authenticating event-emitting services.
- Storing audit trails in append-only mode or tamper-evident storage per requirements.
- Auditing log access, exports, deletions, and retention policy modifications.
- Monitoring sequence gaps, latency, queue backlogs, dead-letter queues, and logging failures.
- Separating application logs, security logs, and operational metrics with appropriate access rights and retention.

Hash chains or digital signatures can help detect unauthorized tampering, but are only effective when signing keys are independently protected, verification procedures are operated, and modification privileges are controlled. Do not consider adding a checksum field to JSON sufficient to guarantee immutability.

When the pipeline goes down, clear policies are required: whether critical security events are buffered at the source, written to an outbox, or bounded locally; and whether login continues if the audit sink temporarily fails. Fail-open vs. fail-closed decisions must reflect risk and availability requirements. Never silently drop events. Compare emitted event counts against received event counts to detect loss.

## 11. Testing events across the authentication lifecycle

Testing must verify both business semantics and how data traverses the pipeline. Checking merely that a log line appears is insufficient; verify that it emits at the right time, with the right outcome, without secrets, and links cleanly to related steps.

| Scenario | Expected events | What to verify |
|---|---|---|
| Successful password login | `auth.login.attempted`, `auth.login.succeeded`, session creation event | Success appears only after session creation |
| Incorrect password | `auth.login.failed` | Generic reason code; does not reveal whether account exists |
| Locked account | `auth.login.denied` | Policy decision clearly recorded; no secret data logged |
| MFA required | `auth.mfa.challenge_issued` then outcome event | Challenge is not mistaken for login success |
| Incorrect or expired MFA | `auth.mfa.failed` | Reason codes distinguish wrong code, expiry, and attempt limits |
| Logout | `auth.logout.completed`, `auth.session.revoked` if applicable | Session is actually revoked on backend |
| Session rotation | `auth.session.rotated` | Old/new references do not contain actual session IDs |
| Refresh token reuse | `auth.refresh.reuse_detected` | Token not logged; distinguishes valid retries from suspicious reuse |
| Enrolling or removing MFA | Factor enrolled/removed event | Actor, timestamp, session, and re-auth requirement are linked |
| Browser sends fake event | UI event may appear; no fake backend success | No authentication state change from client telemetry |
| Queue redelivery | Consumer may receive duplicate event | Idempotency prevents duplicate alerts or double-counted metrics |
| Log sink outage | Buffer/outbox and pipeline alert | No silent trace loss; fail-open/closed behavior matches policy |

Data security tests can scan sample logs for sensitive patterns such as `Bearer`, `Set-Cookie`, `password`, `otp`, `access_token`, `refresh_token`, and query parameters containing codes. Test assertions must be designed not to accidentally print secret values into test reports. Test exception paths, debug modes, traces, and dead-letter queues, as sensitive data frequently leaks through these secondary paths.

## 12. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Frontend directly emits `login.succeeded` | Users can spoof authentication state | Backend emits outcomes from actual state |
| Using HTTP 200 as proof of login | Confuses challenges or business errors with success | Emit events at the authentication decision point |
| Logging intact request or principal objects | Leaks passwords, tokens, cookies, or PII | Use an allowlisted event DTO |
| Merging login attempt, MFA, and session into one event | Cannot reconstruct timeline or distinguish step completion | Use separate events and correlation IDs |
| Relying on client timestamps | Easily skewed or tampered with | Use backend UTC time and record latency |
| Non-idempotent consumers | Retries create duplicate counts and alerts | Use event IDs and deduplication |
| Trusting `X-Forwarded-For` from clients | Attackers spoof source addresses | Trust only configured proxies |
| Using IP or user-agent as identity | False positives and misattributed users | Combine multiple signals and principal references |
| Not monitoring the log pipeline itself | Silent event loss | Monitor backlog, drops, delay, and dead-letter queues |
| Retaining logs indefinitely | Increases leak risk and violates collection purpose | Establish retention and access controls |

## 13. Implementation checklist

- [ ] Taxonomy and outcomes defined for login, MFA, recovery, session, token, and logout.
- [ ] Authoritative emitter identified for each event.
- [ ] Backend records events only after the corresponding state transition actually completes.
- [ ] Event schema includes version, event ID, UTC timestamps, and correlation IDs.
- [ ] Event payload contains only allowlisted fields; no passwords, OTPs, tokens, cookies, or raw request bodies.
- [ ] Identifiers and client context are minimized, pseudonymized, and access-restricted.
- [ ] UI events are marked as untrusted signals and never control authentication state.
- [ ] Pipeline implements emitter authentication, encryption, retries, idempotency, and dead-letter handling.
- [ ] Latency, queue backlog, event drops, and audit trail queryability are monitored.
- [ ] Detection rules have baselines, false-positive handling, and response workflows.
- [ ] Retention, access control, access auditing, and data deletion are defined.
- [ ] Tested for login success/failure, MFA, session rotation, logout, token reuse, and pipeline outages.

Authentication events are valuable when every record accurately reflects a single step in the authentication lifecycle, originates from a trusted emitter, leaks no secrets, and links cleanly to related events. When taxonomy, schema, pipeline, and response workflows are designed cohesively, operations teams can detect anomalous behavior and reconstruct authentication timelines while preserving the trust boundary between browser and backend.
