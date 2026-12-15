# Password reset: logging and auditing the password reset process

## 1. Why does password reset need a separate trail?

**Password reset** is the process of establishing a new password through an accepted recovery mechanism, typically because the user can no longer use their current password. It differs from changing a password when the user is already authenticated and actively updating their login credentials.

The password reset flow can become an account takeover path if recovery proofs or support permissions are abused. Therefore, an IAM system needs to record enough events to answer:

- Who or what source initiated the request?
- Which account was targeted, and when did the system identify that account?
- What recovery proof was verified?
- Was the password actually updated?
- How far along is the handling of related sessions and tokens?
- Did support staff or an administrative tool participate?

Running example: there is a password reset request for Lan's account. Receiving the request does not prove Lan sent it. Sending an email also does not prove the password changed. Auditing must preserve these distinctions instead of writing a generic line "Lan reset password successfully".

The goal is tracing decisions and outcomes, not collecting the password itself or the recovery token.

## 2. Distinguishing closely related actions

| Action | Common context | What must be clearly recorded |
| --- | --- | --- |
| Password change | User has an accepted authentication context | Authenticated subject, additional conditions, and update outcome |
| Self-service password reset | User goes through recovery mechanism | Initial requester may be unauthenticated; verification step must be recorded |
| Assisted password reset | Authorized staff or tool assists | Actual executor, target account, and authority basis |
| Forced password change | Policy or incident response requires update | Who applied the requirement, reason, and when user completed it |
| Session revocation after reset | Related protective step | Scope of revoked sessions or tokens and actual outcome |

Do not use a single "password updated" event to replace the entire chain above.

If an account signs in via a federated identity provider, the application might not manage that account's password. In that case, log the actual component performing the reset. The application receiving an event from the provider does not mean the application directly changed the password.

## 3. Designing the event sequence around meaningful milestones

A self-service flow can be described as follows:

```text
Reset request received
    -> apply controls and decide processing
    -> create recovery mechanism per policy
    -> pass notification to delivery service
    -> verify proof when recipient proceeds
    -> update password and end proof validity
    -> handle sessions or tokens per policy
    -> notify change and finish
```

Event names below are design examples, not a mandatory schema:

| Event | What the event confirms | What must not be inferred yet |
| --- | --- | --- |
| `PASSWORD_RESET_REQUESTED` | System received a request | Sender is the account owner |
| `PASSWORD_RESET_REQUEST_BLOCKED` | A control blocked processing the request | Confirmed attack or compromised account |
| `PASSWORD_RESET_CHALLENGE_CREATED` | Recovery mechanism created for an operation | User received or used it |
| `PASSWORD_RESET_NOTIFICATION_QUEUED` | Notification placed on delivery path | Email reached inbox |
| `PASSWORD_RESET_PROOF_REJECTED` | Proof was not accepted | Password was altered |
| `PASSWORD_RESET_PROOF_ACCEPTED` | Proof satisfied corresponding check step | Password update transaction succeeded |
| `PASSWORD_RESET_COMPLETED` | Password updated per authoritative state | All sessions across all apps revoked |
| `PASSWORD_RESET_SESSION_REVOCATION_RESULT` | Outcome of handling one session or token scope | Other scopes finished handling too |

Some systems combine milestones into fewer events. Whichever approach is chosen, event names and semantics must be precise, especially at the point deciding "completed".

## 4. Identifying the right actor, target account, and evidence level

### 4.1. Unauthenticated requests

At the initial step, the sender usually only enters an email or username. This is a declared identifier, not the verified identity of the operator.

An event can represent this as:

```text
actor.type = anonymous
actor.id = null
target.userId = internal identifier if validly determined
identityEvidence = requester unauthenticated
```

Do not set `actor.id = target.userId` merely because the request asked to reset that account. Doing so makes audits look as though the account owner proactively performed every request, including requests sent by others.

### 4.2. Recovery proof accepted

After a valid recovery proof is used, the system can record the evidence level corresponding to that mechanism.

This still does not prove with certainty that the user is Lan in the physical world. Someone else could control the mailbox, device, or recovery proof. Audits should describe what the system verified, such as "reset proof accepted", rather than over-asserting human identity.

### 4.3. Support staff operating

If support staff Minh performs an administrative step for Lan, distinguish:

```text
actor.id = support-minh
target.userId = user-lan
operation = administrative_password_reset
approvalReference = request or approval reference if any
```

Do not log all activity under Lan's account. If the support tool uses a workload identity to call an API, it may be necessary to record both the operator and the executing service.

Permission to view audits does not implicitly allow assisting resets. Permission to assist resets also does not necessarily allow reading the entire login history of all users.

## 5. Fields to include in an event

A structure might include:

| Field | Purpose |
| --- | --- |
| `eventId` | Distinguish and deduplicate an event |
| `eventType`, `schemaVersion` | Identify meaning and data structure |
| `occurredAt` | Timestamp when the event was recorded as occurring by the source |
| `recordedAt` | Timestamp when the collection system received or stored it |
| `service`, `environment` | Identify emitting source |
| `actor` | Actual executing subject and authentication state |
| `target` | Affected account or object |
| `operationId` | Link milestones of one reset attempt |
| `requestId` or `correlationId` | Link technical processing steps |
| `result`, `reasonCode` | Structured outcome and reason |
| `sourceContext` | Source context within necessary scope |
| `policyReference` | Deciding policy or configuration when needed |

`operationId` must be a separate tracking reference, not a secret token or a fragment usable in place of a token.

A client-sent correlation ID is not trustworthy data by itself. Limit its format, length, and propagation; do not use it to identify ownership of an operation or grant status-viewing permission.

In distributed systems, `occurredAt` and `recordedAt` help detect late-arriving events. Do not infer causal order solely from display order on a dashboard when clocks or latencies across sources differ.

## 6. Examples of structured events

### 6.1. Initial reset request

Illustrative example, IDs are dummy data:

```json
{
  "eventId": "evt-reset-101",
  "schemaVersion": 1,
  "eventType": "PASSWORD_RESET_REQUESTED",
  "service": "identity-service",
  "environment": "production",
  "operationId": "reset-op-251",
  "requestId": "req-901",
  "actor": {
    "type": "anonymous",
    "id": null,
    "authenticated": false
  },
  "target": {
    "type": "user",
    "userId": "user-lan"
  },
  "result": "RECEIVED",
  "sourceContext": {
    "sourceIp": "192.0.2.40",
    "clientCategory": "web"
  }
}
```

Having `target.userId` in the example assumes the emitter identified the account from authoritative data. For unmatched inputs or when no account is found, do not fabricate a user ID or assign an account based on unverified data.

The IP address is technical context, not a definitive identifier of the human actor. Many people may share an address; proxy metadata must also be handled along the system's trust path.

### 6.2. Completing the password update

```json
{
  "eventId": "evt-reset-108",
  "schemaVersion": 1,
  "eventType": "PASSWORD_RESET_COMPLETED",
  "service": "identity-service",
  "environment": "production",
  "operationId": "reset-op-251",
  "requestId": "req-908",
  "actor": {
    "type": "recovery-flow",
    "id": null,
    "evidence": "VALIDATED_RESET_PROOF"
  },
  "target": {
    "type": "user",
    "userId": "user-lan"
  },
  "result": "SUCCESS",
  "credentialUpdate": {
    "type": "password",
    "committed": true
  },
  "sessionRevocation": {
    "state": "PENDING",
    "scope": "configured-application-sessions"
  }
}
```

The example intentionally does not mark the entire protective process as finished. The password is updated, while session revocation awaits a separate result.

If the reset step does not automatically create a new login session, auditing must not implicitly treat this as a successful login event. If a new session is issued per design, log a separate session issuance event with appropriate authentication basis.

## 7. Strictly avoid putting secrets into logs

Data that should not be put into reset audits includes:

- New password or confirmation password.
- Password hashes and verification data unnecessary for auditing.
- Reset tokens, one-time codes, or recovery codes.
- Token verification values stored in the authentication store.
- Full URLs containing tokens in query, path, or fragment.
- Session cookies, access tokens, refresh tokens, or authorization headers.
- Entire recovery email bodies if containing secrets.
- Unfiltered request or response bodies.

Partially masking a secret does not necessarily make data safe. Audits typically only need operation ID, credential ID, or a version identifier carrying no credential usability.

Every logging layer must be considered, not just application code:

- Gateways and reverse proxies.
- Server access logs.
- Tracing and error-tracking tools.
- Integrating client logs.
- Email delivery systems.
- Support tools or screenshots.
- Diagnostic dumps on exceptions.

If the application strips tokens from audits yet the gateway still logs the full reset URL, the secret is still collected.

A good implementation direction is selecting permitted fields per schema, rather than logging the entire request object and trying to delete a few known sensitive fields.

## 8. Preserving privacy and avoiding account existence leakage

### 8.1. Public responses and internal audits have different purposes

Reset flows generally need to avoid becoming account enumeration tools. Response content, processing paths, and observable signals must be reviewed against product policy.

A generic response to the client does not mean all internal details must also be stripped from audits. Authorized teams may need to distinguish processed requests, rate-limited requests, or unmatched accounts.

However, that distinguishing info must be protected, not exposed via public status endpoints, inappropriate notifications, or dashboards viewable by everyone.

### 8.2. Minimize unnecessary personal identifiers

If an internal user ID already exists, audits may not need to record raw email addresses or phone numbers in every event.

For requests where an account has not been identified, whether to store the entered identifier must be evaluated against abuse detection goals and privacy policies.

If using a pseudonymous matching value, understand that simply hashing an email does not guarantee anonymity: the value domain can be guessed. A keyed matching mechanism under key management may be more suitable in some designs, yet remains controlled data with a lifecycle.

Do not collect arbitrary input content "just in case". Reset data can become a source of sensitive personal information if stored too broadly or too long.

### 8.3. Preventing log injection

Account names or user agents are untrusted input. They may contain control characters, long strings, or payloads attempting to forge a fake log line.

Use structured logging, length limits, and normalization or encoding suitable for the display channel. Do not concatenate input directly into a message formatted like an official administrative event.

## 9. Recording "completed" at the right time

### 9.1. Do not log success before durable update

An erroneous flow:

```text
log audit PASSWORD_RESET_COMPLETED
update password
update transaction fails
```

Audits then assert a change that did not actually happen.

The completion result must rest on the authoritative state of the update operation. Token validation succeeding or passing a UI step is not enough.

### 9.2. Coordinating update, proof consumption, and audit

If related data resides in the same database with appropriate transactions, coordinate along the lines of:

```text
begin transaction
    confirm reset proof is still valid for target account
    update password verification value
    end proof usability per policy
    write completion event to durable storage for audit
commit

after commit
    forward audit event to collection system
    handle session revocation per design
    schedule change notification
```

This is an illustrative model. If components span multiple systems, a process with durable state and reconciliation is needed—do not assume one transaction spans all services.

Durable event storage alongside the transaction helps avoid situations where the password changed yet the process crashed before the event was sent. Collectors must tolerate receiving the same event again.

### 9.3. Do not equate auditing with notification

Sending an email reporting the password changed is a separate task. If email delivery fails, the password may still have updated successfully.

Conversely, a queued email or a provider reporting "delivered" does not prove the user read it or controls the recipient address.

Record accurate milestones: queued, handed off to provider, delivery outcome, or send failed. Do not call all of them "user verified".

## 10. Sessions and tokens after a reset

Changing a password does not automatically invalidate all sessions and tokens immediately. Behavior depends on the design of session stores, tokens, applications, and identity providers.

Audits must reflect the actual processing scope, for example:

```text
operationId = reset-op-251
revocationScope = application-sessions
requestedCount = number of sessions identified in scope
result = COMPLETED or PARTIAL or FAILED
```

If the system sends a revocation request to another application, distinguish "request sent" from "revocation confirmed".

Self-contained tokens or applications with separate sessions may have lag or different revocation mechanisms. Do not log `all_access_revoked=true` when only deleting a single session at the identity service.

During investigation, link:

- Reset completion event.
- Related session or refresh token revocation events.
- New logins after reset.
- Ongoing privileged activities or sensitive access.

These links help detect cases where credentials changed yet a hijacked session remains active.

## 11. Event correlation and anomaly detection

Patterns worth reviewing may include:

| Observed pattern | Investigative question |
| --- | --- |
| Multiple requests targeting one account | Is there notification abuse, flow probing, or a user having difficulty? |
| One source sending requests for many accounts | Is there unusual automated activity? |
| Multiple rejected proofs | Expired tokens, wrong retries, client bugs, or unauthorized usage attempts? |
| Invalidated proof reused | Explainable legitimate retry or sign of copying? |
| Reset completed then login from unusual context | Needs check for account takeover? |
| Privileged account reset via support tool | Who operated, with proper authority and process? |
| Session revocation fails after reset | Which access paths remain to handle? |
| Password change without corresponding audit event | Lost events, update path bypassing audit, or another source? |

A pattern does not prove an attack by itself. For instance, many people behind a proxy may share an IP address; repeating a request may result from a retry after a lost response.

Alerts should include context, cross-reference capability, and confidence levels. Do not automatically lock accounts en masse just because an email delivery system or verification service failed.

When recording internal denial reasons, distinguish `EXPIRED`, `ALREADY_USED`, `INVALID_PROOF`, or `DEPENDENCY_UNAVAILABLE` according to actual verifiability. Do not guess error types from a generic exception and record the wrong cause.

## 12. Protecting the audit system itself

Reset audits can reveal accounts, recovery history, and support operations. Protect them as a sensitive data source.

Controls to consider:

- Separate event emission permissions from permission to modify or delete audit data.
- Restrict query permissions by responsibility, tenant, and purpose.
- Log sensitive audit queries or exports when needed.
- Protect integrity and tamper-detection capability per design.
- Define retention periods matching purpose and applicable policies.
- Control read access to pseudonymous data and matching keys.
- Maintain processes for investigative holds and authorized disposal.

Do not set a single retention period for all organizations without specific requirements. Investigative, contractual, privacy, and operational needs may vary.

A support account needing only to view notification delivery status may not need to read full source IPs or reset history across all tenants.

## 13. Testing reset trail quality

| Scenario | Evidence to verify |
| --- | --- |
| Unauthenticated user sends request | Actor is not recorded as the authenticated account owner |
| Request does not match an account | No fake user ID generated or info leaked via public interface |
| Expired, wrong, or already-used token | Reason recorded at verifiable level; password unchanged |
| Valid proof but update transaction fails | No false completion outcome appears |
| Update succeeds then process crashes | Ability to recover audit emission from durable state |
| Single event redelivered | Not interpreted as two independent password changes |
| Two concurrent requests using same proof | Trail reflects actual processing outcome with no out-of-policy success |
| Notification delivery fails | Does not distort password update outcome |
| Session revocation only partially completes | Does not assert all sessions were terminated |
| Support staff resets for user | Actual actor and target account kept distinct |
| Input contains control characters or long strings | No forged log lines or broken event format |
| Inspect gateway, tracing, and application errors | No passwords, tokens, or secret-bearing URLs |
| One tenant queries another tenant's audit | Receives no out-of-scope data |
| Events arrive late or out of receive order | Sufficient IDs and timestamps exist for reconciliation |

Testing must cover both happy paths and failure paths. A complete audit sequence under normal conditions does not prove the system still logs accurately when transactions roll back, mail systems fail, or processes are interrupted.

## 14. Revisiting Lan's scenario

A reset request for Lan arrives from an unauthenticated source. The system logs the request with an unverified actor and links it via a server-managed `operationId`.

When the recovery proof is used, the system records the check result but only emits the completion event once the password update is durably confirmed. Events contain no passwords or tokens.

Session revocation and notification steps are logged with separate outcomes. If revoking one application fails, audits still show the password changed and which access scopes still need attention.

During investigation, authorized personnel can trace the chain from the initial request to subsequent logins while distinguishing what the system verified from what was merely declared. That is the value of password reset auditing: accurate enough to explain events without turning logs into an account recovery secret store.
