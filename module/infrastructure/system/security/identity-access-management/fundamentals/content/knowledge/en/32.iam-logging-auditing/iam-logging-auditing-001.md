# Login success

## 1. What does a login success event prove?

**Login success** is an event recording that a login flow has satisfied the authentication conditions that the emitting component is responsible for verifying.

In IAM logging and auditing, this event helps answer:

- Which identity was authenticated?
- Which component or provider authenticated that identity?
- Which login flow just completed?
- At what time and through which application?
- Which authentication method was used?
- Was an access session created for the application?

The meaning must be defined according to the event source. An IdP may record a successful authentication at the IdP, while the application using SSO has not yet completed response validation or created a local session.

Therefore, every "success" record across the entire system should not be read as the same milestone.

```text
Successful authentication at the IdP
  ≠ the application has accepted the SSO response
  ≠ the application has created a local session
  ≠ the user is authorized to access all resources.
```

A login success also does not conclusively prove that the legitimate account owner directly performed the action. Credentials or authentication sessions can be hijacked. The event records what the system verified according to its mechanism, not an absolute conclusion about the human sitting in front of the device.

## 2. Defining the right success boundary

### 2.1. Do not emit the event too early

Suppose an application requires a password and MFA:

```text
Enter password
  → password verification succeeds
  → require MFA
  → MFA verification succeeds
  → complete login policy
  → create session per design
  → login success at the application.
```

If login success is emitted right after the password verification step, reports may record success for flows that did not complete MFA or were blocked at the next step.

Separate intermediate events such as `authentication.factor_verified` can be logged, but they must be distinguished from the final outcome of the flow.

Some commonly confused milestones:

| Observed milestone | Is it a complete login success? |
| --- | --- |
| Password is correct, but MFA is still pending | Not yet, if MFA is a mandatory condition of the flow |
| IdP returns authentication info, but the application has not verified it | Not yet a successful login at the application |
| Application validates the response and completes login conditions | Can be the success milestone per the defined contract |
| Session was not created due to storage error | Must not be reported as session created successfully |
| Access token is refreshed from an existing grant | Usually a token refresh or issuance event, not a new login |
| User is allowed to read a document | An authorization or resource access event |
| Registering a new authentication method | A credential change, not a login by itself |
| Account recovery completed | Requires a separate event type; only also emit login success if a corresponding login flow actually occurred |

Event naming is an internal schema choice. What must be preserved is consistent and distinguishable meaning.

### 2.2. Successful authentication is different from resource authorization

An application may authenticate Lan, yet not allow Lan to open a tenant or resource.

For example:

```text
Lan logs in successfully to the application.
Lan requests to open tenant B.
Lan does not have membership in B.
The application denies access to tenant B.
```

Two events can both be true:

```text
authentication.login_succeeded
authorization.access_denied
```

If the product specifies that membership is a mandatory condition to complete login into a specific tenant, the success boundary of that flow will differ. The contract must state clearly whether it records application-wide login or login into an established tenant scope.

Do not change a successful authentication result to a failure solely because a subsequent resource read request was denied. Conversely, do not use a login success record as proof that the user has permissions on a resource.

### 2.3. Record the correct event-emitting component

In an SSO flow, the following may exist:

```text
IdP: authenticates the principal successfully.
Application: accepts the authentication response.
Application: creates the local session successfully.
API: allows a specific action.
```

Do not erase these distinctions when aggregating logs. Appropriate `source`, `event_type`, target application, and correlation must be preserved.

The application must verify the SSO response according to the protocol and trust configuration before taking the identity as the authenticated actor. Data received via an unverified callback is not a trusted source for logging "user X logged in successfully".

## 3. Audit fields to include

A useful record needs sufficient context without containing credentials.

| Field group | Examples | Purpose |
| --- | --- | --- |
| Event identification | `event_id`, `event_type`, `schema_version` | Identify, deduplicate, and interpret the schema accurately |
| Timestamps | `occurred_at`, `ingested_at` | Distinguish when it occurred from when the log was received |
| Source | Service, environment, instance, or producer | Know where verification and event emission happened |
| Identity | Internal principal ID, authentication source | Link the event to the right identity |
| Application | Validated client or application ID | Know what the user logged into |
| Scope | Established tenant or tenant-not-selected state | Avoid inferring or mixing data across tenants |
| Outcome | Outcome type and completion milestone | Know at which step success occurred |
| Authentication | Method, policy satisfaction level if any | Distinguish authentication flows |
| Session | Separate audit reference for the session | Link activity chains without exposing the session secret |
| Flow linkage | Correlation ID or authentication flow ID | Trace across multiple components |
| Access source context | Network address or device when substantiated | Support investigation with limits on provenance and trust |

Not every system needs this exact set of fields. Required fields should match actual investigative questions and architecture.

### 3.1. Authenticated principal differs from entered username

The login name sent by the client may be normalized, mapped, or not match the internal identifier. The actor of a login success should come from the accepted authentication result.

When federating multiple identity sources, the issuer must be stored or referenced to avoid confusing two identical subject strings from two different issuers.

Display email can change and should not be the sole key for linking history. A stable principal ID may be needed along with display information protected under data policies.

### 3.2. Tenant must reflect the established context

If a user selects a tenant only after logging in, the record should not automatically assign a tenant from an unverified parameter.

It can be expressed as:

```text
tenant_id=null
tenant_context=NOT_SELECTED
```

After selecting a tenant and being granted corresponding access, a separate event can be logged for that context change.

If the system establishes the tenant before completing the flow, it must log the tenant from the server-verified context. Tenant in audit logs is also data requiring access control when allowing customer administrators to view history.

### 3.3. Session reference must not be a session secret

Session cookies, access tokens, or refresh tokens can be used to access an account. Do not put these values into logs merely for easy searching.

Use a separate audit reference that carries no access capability, or a properly designed transformation mechanism. Do not assume hashing an arbitrary secret is always sufficient to allow storing it everywhere; guessability, linkability, and data access permissions must still be evaluated.

A Correlation ID is not proof of authentication either. If accepting an ID from outside, restrict its format and length per contract to avoid injecting arbitrary data into logs.

## 4. Example of a structured event

```json
{
  "schema_version": 1,
  "event_id": "evt_login_8b42",
  "event_type": "authentication.login_succeeded",
  "occurred_at": "2026-01-15T08:30:00Z",
  "source": {
    "service": "customer-auth",
    "environment": "production"
  },
  "principal": {
    "id": "user_47",
    "type": "HUMAN",
    "identity_source": "workforce-idp"
  },
  "application_id": "project-web",
  "tenant_id": "tenant_a",
  "authentication": {
    "flow": "INTERACTIVE",
    "methods": ["password", "totp"],
    "requirement": "interactive-policy-v3",
    "result": "SUCCESS"
  },
  "session": {
    "audit_ref": "session_audit_193",
    "creation_result": "SUCCESS"
  },
  "correlation_id": "auth_flow_6f12"
}
```

This is an illustrative schema, not a mandatory standard format. Methods and policy labels must be taken from system-verified results, not copied verbatim from the client.

Some meanings of the record:

- The `customer-auth` component emits the event after completing the login policy it is responsible for.
- Internal identity `user_47` has been mapped from the authentication source.
- Tenant A is the scope established according to the flow's contract.
- The local session was created successfully.
- There is no password, OTP, cookie, or token in the record.

If the source is an IdP and does not create an application session, it should not add `session.creation_result=SUCCESS` for the application's local session. Each source only logs what it actually knows.

If the authentication level provided by the IdP needs to be mapped to an internal policy, the basis for mapping must be preserved. Do not simply see two method names and conclude that all authentication requirements for sensitive actions have been met.

## 5. Where to log the event in the login flow?

### 5.1. Identify the milestone before adding logging to code

For a flow with a local session, the following model can be used:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Login Service
    participant S as Durable Session and Audit Store
    participant L as Centralized Log System

    C->>A: Start login flow
    A->>A: Complete authentication and mandatory conditions
    A->>S: Persist session and event consistently
    S-->>A: Confirm persistence succeeded
    A-->>C: Return login result
    S->>L: Forward audit event
    L-->>S: Acknowledge receipt per contract
```

The diagram illustrates an architectural option with durable persistence before forwarding to centralized logging. Not every system shares the same store for sessions and audits; consistency must be designed according to the technology in use.

Returning a successful response does not prove the client received the cookie or opened the next page. If the connection drops after the server finishes creating the session, the record can still be accurate regarding the server-side outcome.

If you need to know whether the client used the session, use a separate observation event such as the first authenticated request. Do not make one event assert both what the server knows and what the server has not yet observed.

### 5.2. Avoid gaps between session creation and audit logging

Two common mistakes:

```text
Log login success first
  → session persistence fails
  → audit claims a session was created even though none exists.

Persist session first
  → process crashes before logging audit
  → session exists but event is missing.
```

If the session and outbox reside in a system supporting appropriate transactions, they can be persisted in the same transaction and the event forwarded afterward.

Java-style pseudocode:

```java
LoginResponse completeLogin(VerifiedLogin login) {
    loginPolicy.requireCompleted(login);

    SessionResult session = transactions.run(() -> {
        SessionResult created =
            sessions.createForVerifiedLogin(login);

        AuditEvent event = auditEvents.loginSucceeded(
            login.principal(),
            login.application(),
            login.authorizedTenantContext(),
            login.authenticationEvidence(),
            created.auditReference(),
            login.flowReference()
        );

        outbox.append(event);
        return created;
    });

    return loginResponses.forCreatedSession(session);
}
```

This is illustrative code. A transaction only protects operations that actually participate in the same transaction scope; do not assume it covers an external session store or an HTTP call.

The event must be constructed using verified data and contain no session secret. If the transaction fails, do not return as if the session was created successfully.

When components reside in different stores, an appropriate assurance mechanism is needed, such as separate durable storage, processing states, and reconciliation. Do not claim "logs cannot be lost" just because a logger function was called.

### 5.3. Centralized log system disruption

Assurance levels must be clearly defined:

- The application called the logger.
- The event entered an in-memory buffer.
- The event was persisted durably.
- The collector received the event.
- The audit store saved and indexed it for search.
- Alerting rules processed the event.

These milestones are not equivalent. Writing to memory and then having the process crash can lose events.

The application can continue operating when the collector is disrupted if events are durably persisted and policy permits. For sensitive operations where auditing is a mandatory prerequisite, explicitly design how to prevent completing the operation when that condition cannot be guaranteed.

Do not inadvertently succeed a login and then decide to return an error solely because an HTTP call to ship logs failed. Handling must align with the completion milestone and resilience of the flow.

Durable buffers also require capacity limits, volume monitoring, retries, and alerting. An outbox growing indefinitely does not meet timely incident detection goals.

## 6. Timestamps, duplicate events, and multi-source correlation

### 6.1. Occurred time differs from searchable time

An event occurring at 08:30 might be received by the collector at 08:32 due to network disruption.

Preserve:

```text
occurred_at: timestamp when the source recorded the login milestone.
ingested_at: timestamp when the log system ingested it.
```

Do not replace the occurrence timestamp with the log shipping retry timestamp. When reconstructing a timeline, consider clock sources and potential clock skew.

Sorting by timestamp across multiple services does not by itself prove causality. Correlation IDs and flow milestones help understand the relationship between IdP events, callbacks, and session creation.

### 6.2. Resending does not mean re-logging in

A pipeline may send an event multiple times when uncertain whether the collector received the prior copy. Keep the same identifier for the same event during retries.

Deduplication can be performed on the pair of emitter source and event ID. Do not deduplicate solely by principal and timestamp because a user can perform two valid logins close together.

Conversely, two genuinely distinct logins require two distinct event IDs, even for the same user, application, and network address.

In SSO, success at the IdP and success at the application are two events with different meanings. Do not drop one event simply because they share a correlation ID.

### 6.3. The client must not self-assert a success event

A browser telemetry endpoint sending "login success" can serve UI observability. It should not be the authoritative audit source for authentication outcomes.

Audit events must originate from the component that executed or verified the corresponding step. Channels receiving events from an IdP or other service must authenticate the source according to the designed mechanism.

Do not use an event received from an unverified source to grant a session or elevate account privileges.

## 7. Protecting log content and access

### 7.1. Do not log secrets

Do not include in login success:

- Passwords or password verification values.
- OTPs, recovery codes, or OTP generation secrets.
- Intact access tokens, refresh tokens, or ID tokens.
- Cookies or session IDs that can be used directly for access.
- Authorization codes and usable account recovery data.
- Full requests, responses, or assertions just to "have enough info".

Do not treat an expired token as inherently safe to store. It can still contain personal information or sensitive attributes.

If information from a token or IdP response is needed, select only the verified attributes necessary for audit goals.

### 7.2. Limitations of IP and User-Agent

IP can aid investigations but is not a definitive identifier of a user or device. Multiple people may share an IP; one person may change IPs due to network infrastructure.

If obtaining the source address via a reverse proxy, trust only metadata generated or sanitized by a trusted proxy. Do not accept a raw client-sent header and interpret it as a verified network address.

User-Agent is input data that can be spoofed. Log it in a structured way, enforce length limits, and handle it safely when rendering.

### 7.3. Avoid log injection and cross-tenant leakage

Prefer structured serializers and schemas over arbitrary string concatenation from usernames, User-Agents, or request parameters.

Newlines or special content sent by the client must not forge a fake audit record or inject active content into the log viewer UI.

Audit viewing permissions must also be partitioned. An administrator of tenant A must not read private login history of tenant B simply by changing a filter in the log search API.

Queries, exports, and log copies used for support must all preserve corresponding permission boundaries.

## 8. Using login success in monitoring and investigation

### 8.1. A successful login may still warrant investigation

Example event sequence:

```text
08:00  Account recovery completed.
08:02  New authentication method registered.
08:04  Login succeeded from an unusual context.
08:06  Sensitive data export requested.
```

This sequence may warrant review under policy, but individual events do not by themselves prove account takeover. The user may have legitimately switched devices.

Correlate additional authentication sources, sessions, account state, permission changes, and resource actions. Do not draw conclusions from a single IP address or a single successful login.

### 8.2. Login success does not replace authorization auditing

If investigating "who downloaded the report?", login success only helps identify the session or identity used. Events at the export or resource access step are required to prove the specific action.

Similarly, knowing who granted administrative privileges requires inspecting role or grant changes, not inferring from an administrator logging in around that time.

An audit chain might include:

```text
authentication.login_succeeded
  → tenant.context_selected
  → authorization.access_allowed
  → report.export_requested
  → report.export_completed.
```

These names illustrate separating meaning. The system must determine the emitting source and actual outcome of each milestone.

### 8.3. Count the right event types

Do not count every API request carrying a valid token as a login. Also do not lump token refreshes, re-authentication for sensitive actions, and new logins into a single number without classification.

When measuring login success rate, define the denominator: flows started, authentications completed, or sessions created. A single flow with multiple factors and multiple HTTP requests should not be interpreted as multiple independent logins unless the product defines it that way.

When aggregating across multiple sources, avoid counting once at the IdP and once at the application as two users logging into the application.

### 8.4. Clear purpose for viewing permissions and retention

Audits must be retained long enough to serve defined operational and investigative goals while avoiding keeping unnecessary data indefinitely.

Policies should cover:

- Types of data retained and level of detail.
- Who is allowed to view, search, and export.
- Integrity protection and restricting unauthorized modification or deletion.
- Tracking access to the audit store itself.
- Searchability of archived records.
- Behavior when the pipeline shows signs of data loss.

Do not assume immutable logs mean accurate log content. If the emitter logs the wrong milestone or wrong principal, tamper resistance only protects a record that was wrong from the start.

## 9. Required test scenarios

| Scenario | Expected outcome |
| --- | --- |
| Password correct but mandatory MFA not yet completed | Do not emit end-of-flow login success |
| MFA completed and all login conditions satisfied | Emit the proper event at the defined milestone |
| SSO response fails application validation | Do not record that the application accepted the identity |
| IdP login succeeds but application session creation fails | Do not report that the application session was created successfully |
| Valid login but tenant or resource access is forbidden | Distinguish authentication outcome from authorization outcome |
| Client claims a principal name different from the authenticated identity | Actor is taken from the server's verification result |
| User has not yet selected a tenant | Do not automatically assign an unestablished tenant |
| Refresh token used successfully | Log the appropriate event type, do not default to a new login |
| Collector temporarily disrupted | Events are assured and handled per the committed durability level |
| Retry shipping the same event | Not counted as multiple new logins |
| Two genuinely distinct login flows by the same user | Not erroneously deduplicated |
| Durable audit is mandatory but cannot be written | Flow executes the designed completion and recovery policy |
| Network drops after server created the session | Record accurately describes the server-side result without assuming client receipt |
| User-Agent or entered name contains special characters | No forged logs or unsafe content when rendered |
| Logging on error, debug, or trace branches | No leakage of tokens, cookies, passwords, or verification codes |
| Admin A queries tenant B logs | Blocked by audit viewing permissions |
| Pipeline receives logs with delay | Keep occurrence time and ingestion time separate |

A login success has audit value when emitted from the right verification point, bound to the right principal, and describing the right scope of success. Its quality depends simultaneously on event semantics, durability of the logging path, and protection of sensitive data throughout collection, storage, and use.
