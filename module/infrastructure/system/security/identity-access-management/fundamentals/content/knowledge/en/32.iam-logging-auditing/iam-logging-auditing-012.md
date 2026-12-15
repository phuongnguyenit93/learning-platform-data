# Federation failure

## 1. Federation failure is an error at the identity federation boundary

**Federation failure** is when a flow using an identity from an external source fails to complete a step that the logging component is responsible for processing. In applications using OIDC or SAML, failures can appear before, during, or after the identity provider authenticates the user.

For example:

- No matching IdP connection configuration found.
- User cancels login at the IdP.
- Authorization code exchange fails due to network or protocol error.
- Signature, issuer, audience, or time conditions are invalid.
- Unable to verify linkage between response and initiated login flow.
- Protocol-valid response cannot map identity to an account per policy.
- Application fails to create local session after accepting identity.

These situations do not share the same cause and should not be lumped into a single "SSO failed" line.

Audits must answer:

```text
Where did the failure occur?
Which component observed the failure?
Which federation connection was being used?
What evidence was verified?
Is the identity trustworthy enough to identify the actor?
How did the flow terminate?
```

A federation error does not by itself prove the user's password was wrong or the IdP was compromised. Similarly, the IdP reporting successful authentication does not prove the application accepted the response and created a session.

## 2. Defining flow milestones before classifying failures

### 2.1. Conceptual flow at an SSO-consuming application

```text
Select IdP connection
  → create request and flow context
  → redirect user to IdP
  → receive response
  → verify protocol and trust source
  → map identity, check account conditions
  → create local session.
```

OIDC and SAML have different messages, parameters, and verification methods. The model above only describes conceptual responsibilities and does not replace specific protocol verification procedures.

Each system must clearly define at which step "federation accepted" ends. Protocol-accepted events can be separated from provisioning errors or application session creation errors.

### 2.2. Failure categories to distinguish

| Category | Observed examples | Must not infer |
| --- | --- | --- |
| Connection selection | No config matching tenant or application | User entered wrong credentials |
| Infrastructure | Timeout, DNS error, TLS, or dependent service error | Identity response was valid |
| Outcome from IdP | User canceled or IdP returned flow error | An attack occurred solely because flow failed |
| Request-response linkage | Unable to verify context or correlation per protocol | All callback data is trustworthy |
| Message verification | Signature, issuer, audience, or time fails contract | Simply retrying can bypass checks |
| Identity attributes | Missing subject or configured required attribute | Can fabricate a default value |
| Account mapping | No permitted account link exists | Can auto-merge accounts sharing an email |
| Provisioning or account policy | Not allowed to create or use account | Signature verification failed |
| Session creation | Error saving session after accepting identity | Local session was created successfully |

Category names are internal schema choices. What must be preserved is the difference between identity verification errors, application condition failures, and operational errors.

### 2.3. Distinguishing from resource authorization failures

Suppose the application accepted the SSO response and created a session for Lan, yet Lan lacks permission to read a report. That is a failure or denial decision at the resource authorization layer, not to be labeled "invalid federation signature".

If tenant membership is mandatory to complete tenant login, the login flow can be logged as incomplete at the membership check step. The record still needs to show protocol verification succeeded earlier.

Accurate classification avoids fixing the wrong place: entitlement errors are not solved by loosening issuer checks, and network errors are not solved by auto-linking accounts.

## 3. Checkpoints in OIDC and SAML

### 3.1. OIDC

In an OIDC flow, the application must perform checks according to the flow and configuration in use. Failure points can include:

- Response cannot be bound to the created login context.
- Unable to exchange code per the flow's contract.
- Token did not come from a trusted issuer.
- Signature or algorithm not accepted.
- Audience not intended for the receiving application.
- Token fails time conditions.
- Invalid nonce or flow constraints when applicable.
- Missing required identifier or attributes.

Do not treat receiving an HTTP response from the token endpoint or decoding a payload as successful verification.

A code exchange failure may relate to an expired code, already-used code, client configuration, flow constraints, or other causes. Record only the observed and identified cause; do not assert a wrong password from an error code at the code exchange step.

### 3.2. SAML

In a SAML flow, failure points can include:

- No matching trusted partner configuration found.
- Response or assertion lacks signature proof matching configuration.
- Issuer does not match an accepted source.
- Audience, recipient, destination, or related conditions are unsuitable for the active profile.
- Invalid time conditions.
- Unable to bind response to request per the applied flow model.
- Response replayed outside permitted conditions.
- Missing or unmappable required identifier and attributes.

Specific checks depend on profile, binding, and whether the flow is SP-initiated or IdP-initiated. Do not take an OIDC parameter checklist and apply it verbatim to SAML.

If the system permits IdP-initiated flows, dedicated contracts and policies are needed for that flow. Do not use lack of request correlation as an excuse to accept arbitrary out-of-design responses.

### 3.3. Trust configuration errors and key rotation

An IdP-side certificate or key rotation can cause a group of flows to fail if the application has not updated its trust source per procedure.

It must be observable which connection, which configuration version, and which stage failed. Do not solve this by turning off signature verification or accepting arbitrary keys from unverified messages.

Metadata or key update mechanisms must also pull from trusted configured sources. A URL placed inside a callback does not become an authoritative key source by itself.

## 4. Key principle: unverified means no trusted actor yet

A callback can self-declare subject, email, issuer, or tenant. If failure occurs before verification, those values are not yet considered an authenticated identity.

Unsuitable example:

```text
actor=user_admin
event=federation_failed
reason=INVALID_SIGNATURE
```

If `user_admin` came only from an assertion with a bad signature, the record misleads readers into thinking the real admin account performed the action.

It can be expressed as:

```text
principal_id=null
identity_verification=NOT_COMPLETED
connection_ref=connection_17
failure_stage=MESSAGE_VALIDATION
reason_code=SIGNATURE_REJECTED
```

If a message-declared identifier must be logged for investigation, there must be a field clearly marking it as unverified data, with bounded content and viewing permissions. Do not use that data as the primary key for actor or for granting access.

Conversely, when protocol verification completed yet account or session creation failed, the system may know the verified external identity. The record must distinguish that external identity from an internal principal that may not yet be created or linked.

Tenant in audits must also come from server-established context. Do not assign a tenant from a failed callback and let logs appear in an unrelated customer's audit view.

## 5. Contents of a federation failure event

### 5.1. Fields to include

| Group | Examples | Purpose |
| --- | --- | --- |
| Event | ID, type, schema version | Identify and interpret record accurately |
| Observing source | Service, environment, instance | Know where failure was detected |
| Protocol and connection | OIDC or SAML, connection reference | Scope integration |
| Stage | Callback, code exchange, message validation, account mapping | Know where flow stopped |
| Category and reason code | Network timeout, issuer rejected, mapping denied | Stable search and statistics |
| Verification state | Not completed, protocol accepted | Avoid misattributing identity trust |
| Identity | Internal principal or null | Use only substantiated values |
| Scope | Established tenant or undetermined | Preserve data boundaries |
| Flow linkage | Flow, request, correlation reference | Trace across multiple steps |
| Configuration | Connection or trust configuration version | Cross-reference operational changes |
| Timestamps | Occurred, received, ingested | Reconstruct observation order |
| Local outcome | No session created, verified but session failed | Describe actual impact |

Internal error code names should be stable, defined, and independent of verbatim library messages. A partner's error code can be kept in a separate field if handled safely and its source is understood.

Do not use arbitrary exception strings as primary conclusions. Exceptions can change across library versions or contain sensitive data.

### 5.2. Message validation failure example

```json
{
  "schema_version": 1,
  "event_id": "evt_federation_48d",
  "event_type": "iam.federation.flow_failed",
  "occurred_at": "2026-01-15T08:30:00Z",
  "source": {
    "service": "customer-sso",
    "environment": "production"
  },
  "protocol": "SAML",
  "connection_ref": "connection_17",
  "connection_config_version": 8,
  "tenant_id": "tenant_a",
  "tenant_context_source": "SERVER_LOGIN_CONTEXT",
  "flow_ref": "flow_92c",
  "request_ref": "req_193",
  "principal_id": null,
  "identity_verification": "NOT_COMPLETED",
  "failure": {
    "stage": "MESSAGE_VALIDATION",
    "category": "TRUST_VALIDATION",
    "reason_code": "SIGNATURE_REJECTED"
  },
  "local_session_creation": "NOT_ATTEMPTED",
  "outcome": "FAILED"
}
```

This is an illustrative schema, not a mandatory logging standard.

In the example, tenant and connection were determined from server-side login context before receiving the response. Without that basis, do not populate them from callback contents.

The record does not assert a specific principal failed to log in, because identity did not pass verification. Nor does it conclude this is definitely an attack; causes may require further investigation.

If a valid flow cannot be found, `flow_ref` may have no value. The system can still generate a separate request reference for investigation instead of fabricating a nonexistent link.

### 5.3. Example failure after accepting identity

```text
event_type=iam.federation.flow_failed
stage=ACCOUNT_MAPPING
category=LOCAL_ACCOUNT_POLICY
reason_code=LINK_NOT_ALLOWED
identity_verification=PROTOCOL_ACCEPTED
external_identity_ref=verified_identity_82
principal_id=null
local_session_creation=NOT_ATTEMPTED
```

This example indicates external proof was accepted, yet no permitted internal account link existed. It should not be displayed or counted as a signature error.

External identity references must also have appropriate storage mechanisms and access permissions. There is no need to copy the entire assertion or token into the event to prove verification.

## 6. Safe event logging and flow handling

### 6.1. Log where failure is known, keep clear end milestones

A conceptual flow:

```mermaid
flowchart TD
    A[Receive federation request or callback] --> B[Restore context when substantiated]
    B --> C[Process and verify per protocol]
    C --> D{Current step succeeds?}
    D -->|Yes| E[Proceed to next step]
    D -->|No| F[Classify failure and identity state]
    F --> G[Write safe audit via durable mechanism]
    G --> H[End flow and return reference code]
```

An internal retry may generate an operational event, yet should not be counted as multiple failed login flows if the same flow eventually completes.

If the client abandons and no callback arrives, the system may only know the flow timed out. Do not automatically conclude the user mistyped a password or the IdP denied it. Outcome types like `EXPIRED` or `ABANDONED` can be used per what the system actually observed.

### 6.2. Do not create a new session from a failed verification flow

Java-style pseudocode:

```java
LoginResult handleFederationCallback(CallbackRequest request) {
    RequestReference requestRef = requests.newReference();

    try {
        ServerLoginContext context =
            loginContexts.requireValidFor(request);

        VerifiedExternalIdentity identity =
            federation.verifyAccordingToConnection(request, context);

        LocalPrincipal principal =
            accountLinking.requireAllowedMapping(identity, context);

        return sessions.completeVerifiedLogin(
            principal, identity, context
        );
    } catch (KnownFederationFailure failure) {
        SafeFailureEvent event = failureEvents.fromVerifiedContext(
            requestRef,
            failure.safeContext(),
            failure.stage(),
            failure.reasonCode(),
            failure.identityVerificationState()
        );

        audit.recordAccordingToPolicy(event);

        return LoginResult.failedWithReference(requestRef.value());
    }
}
```

The example is illustrative code, not a complete program. Methods must be implemented according to actual protocols and trust models.

Key points to maintain:

- Only create a session after all mandatory conditions pass.
- Safe context must not be pulled raw from a failed callback.
- Categorized exceptions only supply filtered metadata.
- Audits contain no intact tokens, codes, or assertions.
- Logging errors must not cause the application to skip verification and allow login.

If a user already had a valid session before starting a new flow, the new flow failing does not automatically decide whether the old session must be deleted or kept. That requires a separate policy. The record should only describe the outcome of the active flow.

### 6.3. Separate user messages from internal diagnostics

A message might provide:

```text
Unable to complete sign-in through the identity provider.
Please use reference code req_193 when contacting support.
```

Internally, more specific stages and reason codes can be known. Do not return full stack traces, claims, key configurations, or account details to the browser merely to aid debugging.

Errors users can resolve themselves, such as canceling login or missing interactive steps, should have appropriate guidance. However, do not let uncontrolled partner error content become HTML or scripts rendered directly by the application.

### 6.4. Retries must suit the stage

Infrastructure timeouts may permit bounded retries per contract. A response failing trust checks must not become valid simply because it was retried multiple times.

Exchanging or consuming one-time messages can have separate state. Do not assume replaying an authorization code, assertion, or callback is an idempotent operation.

When needed, initiate a new login flow via supported mechanisms. Avoid continuous redirect loops between the application and IdP without logging reasons or having a stopping point.

Do not automatically fall back to a local account with equivalent permissions to "rescue login" when federation verification fails. Alternative access mechanisms, if any, must be separately designed and authorized flows.

## 7. Protecting evidence and sensitive data

Do not log the following raw data in regular logs:

- Authorization codes, access tokens, refresh tokens, or ID tokens.
- Full SAML assertions or responses.
- Session cookies, state, nonce, or secrets used for the flow.
- Verifier values of flow protection mechanisms.
- Private keys or client credentials.
- Full requests, responses, or exception objects that may contain original messages.

A failure record needs sufficient diagnostic metadata without copying credentials. If detailed evidence genuinely must be collected for incident handling, a separately controlled mechanism with appropriate scope, duration, and access rights is required.

Issuer, email, groups, roles, and attributes in responses can also be sensitive data. Select necessary attributes and indicate whether they are verified or not.

Partner- or client-sent data must be length-bounded, serialized, and rendered safely. Avoid log injection via control characters or active content in log viewing UIs.

If storing network addresses, distinguish addresses observed from connections and metadata supplied by trusted proxies from client self-declared headers. IP is not definitive proof of user identity.

## 8. Analyzing failures without concluding beyond evidence

### 8.1. Using multiple observation dimensions

Some patterns can assist scoping:

| Observed pattern | Investigation direction | Insufficient to conclude |
| --- | --- | --- |
| Errors rise after a connection config change | Compare trust versions, metadata, keys, and apps | IdP is definitely under attack |
| Simultaneous timeouts across many tenants | Check shared infrastructure and network dependencies | Every user's credentials are wrong |
| Only one connection has issuer or audience errors | Cross-reference two-sided configurations | Mismatch checks can be skipped |
| Time errors rise on a group of instances | Check clocks and time conditions | Tolerances should be loosened indefinitely |
| Many flows canceled at IdP | Check UX and classify outcomes | All are unauthorized logins |
| Protocol accepted but mapping blocked | Check account linking and provisioning policies | Signature checks should be disabled |
| Spike in callbacks lacking valid flows | Check expired flows, duplicate callbacks, and request sources | Every callback belongs to an identified user |

Investigation directions are hypotheses to cross-check, not root-cause conclusions.

Coordinate logs at the IdP, application, and relevant dependencies when appropriate access rights exist. Correlation or dedicated reference codes help, yet never use credentials as join keys.

### 8.2. Timestamps and event sources

Preserve when the source observed the failure and when the log system ingested it. A failure occurring at 08:30 but received at 08:35 should not be rewritten as occurring at 08:35.

Timestamps from multiple sources can drift. When building timelines, consider flow references, request references, and processing milestones of each component.

Retries shipping the same event should keep the event ID. Do not count pipeline duplicates as multiple independent failed flows.

Two services may log two different observations of the same flow. Sharing a correlation ID does not mean they are duplicate records to drop.

### 8.3. Metrics and alerts

Track:

- Flow failure rate by stage and connection.
- Distribution of stable error codes.
- Dependency latency and timeouts.
- Errors linked to a configuration version.
- Expired or abandoned flows.
- Audit shipping delay and unlogged events.

When computing rates, clearly define the denominator and flow type. Do not mix technical retries, user cancellations, and critical verification failures into one signal without keeping classifications.

One misconfiguration can generate many identical records. Alerts should correlate incident scope to reduce noise while retaining required evidence per policy.

Systems receiving callbacks must also be protected from overloading log pipelines. Rate-limiting, buffering, or aggregation mechanisms must be designed so mandatory audits are not silently dropped.

### 8.4. Log access permissions

An administrator of tenant A may need to see A's SSO connection errors, yet is not implicitly allowed to view B's identity attributes or trust configurations.

Search, detail view, and export permissions must be enforced per tenant and allowed role. Global operational data requires a separate permission with appropriate auditing.

Do not let an unverified tenant field in a callback dictate who gets to view the event. When a tenant is undetermined, handle the record under the operational scope designed for that state.

## 9. Required test scenarios

| Scenario | Expected outcome |
| --- | --- |
| User cancels at IdP | Classified appropriately; do not infer bad credentials or attack |
| Network error calling dependency | Logs accurate stage and observed cause |
| Response cannot bind to a valid flow | No new session issued from unverified context |
| Token or assertion has invalid signature | Rejected per protocol; do not trust self-declared subject as actor |
| Mismatched issuer or audience | Not accepted merely because message is readable |
| Message fails time conditions | Check applied per contract; do not auto-extend validity |
| IdP key rotated while trust un-updated | Pinpoints affected connection and config version |
| Valid response but account link disallowed | Distinguishes mapping error from protocol verification error |
| Local session creation fails after accepting identity | Does not log application session created successfully |
| New flow fails while old session exists | Behavior for old session follows policy, not inferred from new flow outcome |
| Callback contains fake email, tenant, or issuer | Unverified values not used as trusted context |
| Callback retry or replay | Handled per flow contract and replay protection |
| Same event re-emitted | Not counted as extra fake failed flows |
| Late-arriving events or skewed source clocks | Preserves separate timestamps and sources for investigation |
| Exception or debug log contains original message | No leakage of codes, tokens, assertions, or secrets |
| Partner error content has control chars or HTML | No forged logs or active content when rendered |
| Admin A queries B's SSO logs | Blocked by audit viewing permissions |
| Log collector temporarily errors | Handled per defined durability mechanism without loosening federation checks |

Federation failure has audit value when it accurately describes where the flow stopped, what was verified, and what remains unknown. Good classification helps operators fix the right configuration or infrastructure errors while keeping trust checks intact and preventing unverified callback data from becoming identities or access rights.
