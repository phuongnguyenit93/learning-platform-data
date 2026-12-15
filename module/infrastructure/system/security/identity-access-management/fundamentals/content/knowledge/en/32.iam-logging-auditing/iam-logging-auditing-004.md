# Password change

## 1. Why does a password change need a dedicated audit event?

A password change alters a piece of evidence used to control an account. This event may be normal self-service activity, an approved support operation, or a step in an account takeover.

In IAM logging and auditing, the goal is not to record what the password was changed to. The goal is to answer:

- Who requested and who executed the change?
- Which account was affected, and from which identity source and scope?
- Did the change occur via self-service, recovery, or administration?
- Which re-authentication and authorization conditions were checked?
- Was the request denied, errored, or successfully persisted?
- How far along is the handling of related sessions, tokens, or follow-up jobs?

A "password changed" line missing subject, target account, and transaction outcome is usually insufficient for investigation. Conversely, logging the entire request for more detail can expose the very secret the system is protecting.

## 2. Distinguishing types of changes

Not every password-related operation should be treated as the same behavior.

| Flow | Person or system executing | Meaning to reflect in audit |
| --- | --- | --- |
| Self-service password change | Authenticated user changing their own password | Actor and target correspond to the same subject; re-authentication conditions recorded per actuals |
| Reset via recovery | Person completing valid recovery proof | Change based on recovery flow authority, not defaulted to a full login session |
| Reset by administrator | Administrator authorized for target account | Actor differs from target; needs permission scope and support ticket reference if any |
| Technical account rotation | Workload or credential management tool | Executing machine identity, rotated account, and target system update status |
| Initial password setup | Authorized provisioning or activation flow | Not replacing an old password; may introduce a new login capability |

In particular, setting a local password for an account that previously only used SSO can alter the login model. If the system supports this operation, the audit must accurately reflect setting or enabling the method, rather than obscuring it under a generic password-change label.

Event names in this article are internal schema examples. Organizations may use different names, but semantics across flows and outcomes must remain consistent.

## 3. Actor, target, and executing service

### 3.1. Which subject is the verified actor?

The actor is the subject the system has grounds to bind to the operation. It can be a user, an administrator, or a workload.

Do not take the executor's name from a client-supplied `changedBy` field and treat it as proof. The actor must be established from a verified authentication context or authorization mechanism.

For unauthenticated requests, an entered account name is only caller-declared information. If logged per policy, clearly distinguish that information from a verified identity; do not create a record asserting the victim performed the action merely because their name appeared in the request.

### 3.2. Target is the modified account

The target needs a stable identifier within its identity source and scope. Relying solely on display name or email can cause confusion when details change or when multiple tenants have accounts with the same name.

Example:

```text
actor: admin-1042, source corporate-identity
target: account-2050, tenant alpha, source application-directory
operation: administrative-password-reset
```

Actor and target being different is valuable investigative information, not an anomaly by default. Roles, permission scopes, and corresponding work requests must be considered.

### 3.3. The executing service may be another subject

A support portal may receive an administrator's request and then call an identity service to perform the change. In that case, preserve both the initiator and the executing workload if the model permits establishing this trusted linkage.

Do not record only the service's technical account on every event and lose track of the initiator. Nor trust a "requester" header if the forwarding path is uncontrolled.

## 4. Recording the right stage and outcome

An operation can pass through multiple states:

```text
Receive request
     |
     v
Check re-authentication, permissions, and conditions
     |
     +---- Not met --------> Denied
     |
     v
Validate new password and prepare write
     |
     +---- Error ----------> Failed or outcome undetermined
     |
     v
Write change to credential store
     |
     v
Confirm change committed
     |
     v
Execute follow-up tasks and track results
```

Outcomes to distinguish:

- **Requested/accepted:** system received or accepted for processing; does not prove the password changed.
- **Denied:** insufficient authentication, permissions, scope, or security rules.
- **Rejected:** input or new password fails defined policy, if the schema separates this category.
- **Failed:** processing encountered an error with grounds confirming it did not complete in the operational sense.
- **Succeeded:** change confirmed successful by the executing source within the recorded scope.
- **Pending/unknown:** insufficient evidence to conclude, e.g., lost response from target system after sending command.

Do not use an HTTP "accepted" response as proof that the password was changed. For operations calling other systems, a timeout also does not always prove the change did not happen. Reconcile or receive results by operation identifier before concluding.

A successful change at the source store does not mean it has synchronized to every system or revoked every session. These outcomes must be described and tracked separately.

## 5. Commonly useful data fields

| Field group | Example contents | Purpose |
| --- | --- | --- |
| Event identification | `eventId`, `schemaVersion`, `eventType` | Distinguish events, interpret schema, and handle duplicates |
| Timestamps | Occurrence time, recording time, and log store ingestion time | Reconstruct sequence, evaluate latency |
| Source | Service, environment, identity source | Know which component confirmed what |
| Actor | Stable ID, subject type, authentication source | Trace executing human or workload |
| Target | Account ID, tenant/scope, account management source | Identify exact modified object |
| Operation type | Self-service, recovery, admin reset, rotation | Understand applied conditions and flow |
| Outcome | Status, controlled reason code | Distinguish denials, errors, and successes |
| References | Operation ID, correlation ID, support request | Connect stages of the same operation |
| Policy evidence | Policy ID/version, verified re-authentication status | Explain decision rationale |
| Follow-up impact | Session revocation or sync task reference | Avoid confusing password change with completing all cleanup |

Occurrence time and collection time can differ. Use consistent formatting, explicitly represent timezones, and manage component clocks. When clock skew or late events exist, do not infer causal order from timestamps alone.

If session linkage is needed, use an appropriate audit reference. Do not log session cookies or bearer token values as correlation keys. A tracing identifier should not be able to directly grant access.

Network context, device, or authentication level should only be recorded per verified sources and investigative need. IP or user-agent does not by itself prove who the human executor is; client-declared data must be interpreted with corresponding limits.

## 6. Example of a successful change event

```json
{
  "schemaVersion": 1,
  "eventId": "audit-event-5001",
  "eventType": "credential.password.changed",
  "occurredAt": "2030-01-01T09:00:00Z",
  "source": {
    "service": "identity-service",
    "environment": "production",
    "identityStore": "application-directory"
  },
  "actor": {
    "type": "user",
    "principalId": "principal-1042",
    "identitySource": "corporate-identity"
  },
  "target": {
    "accountId": "account-2050",
    "tenantId": "alpha"
  },
  "operation": {
    "id": "operation-7001",
    "mode": "SELF_SERVICE_CHANGE"
  },
  "authentication": {
    "reauthenticationVerified": true,
    "auditSessionRef": "audit-session-3001"
  },
  "decision": {
    "policyId": "self-service-password-change",
    "policyVersion": 6,
    "outcome": "SUCCEEDED",
    "reasonCode": "CREDENTIAL_UPDATE_COMMITTED"
  },
  "followUp": {
    "sessionHandlingOperationId": "session-operation-8001",
    "status": "PENDING"
  },
  "correlationId": "request-9001"
}
```

Names, IDs, and timestamps above are illustrative. In the example, `principal-1042` is validly linked by the system to `account-2050`; the two ID strings do not need to be identical, but there must be grounds determining the same subject for the self-service flow.

The event clearly states the password was written at the source store. `followUp.status=PENDING` indicates the session handling job is not yet confirmed complete. This event must not be interpreted as "all old sessions have been invalidated".

If performed by an administrator for someone else, change `mode` accurately, keep the admin actor and target account, and record the authorization basis or appropriate workflow reference. Do not overwrite the actor with the account owner to make every record look like self-service.

For denied requests, use an event type or outcome expressing failure per schema, such as `credential.password.change.denied` with reason codes like `REAUTHENTICATION_REQUIRED` or `TARGET_OUTSIDE_ADMIN_SCOPE`. Do not use an event meaning "changed" to also record unexecuted attempts.

## 7. Never turn audits into a secret store

Do not log the following into regular audit events:

- Old password, new password, or temporary password.
- Password hashes or copies of credential storage columns from the database.
- Password reset tokens, OTPs, recovery codes, or generation secrets.
- Authorization headers, session cookies, or refresh tokens.
- Full requests/responses that may contain the above values.

Password hashes are also sensitive data. Putting them in `before`/`after` fields is unnecessary to prove a change occurred and increases the number of places needing protection. Instead, record credential type, operation identifier, and non-secret state version if used by the design.

Error messages must also use controlled reason codes without interpolating password or token content into error strings. Avoid logging raw exception objects if libraries or callers may put sensitive requests into messages.

Automated logging layers must be reviewed together: application, proxy, request trackers, tracing, and debugging features. A filtered audit event is insufficient if another layer still logs full bodies.

Untrusted data like user-agent or user-entered strings must be bounded, properly encoded, and handled safely so they cannot forge fake records via control characters or break log structure.

## 8. Ensuring events match real transactions

If logging "success" before updating the password, a transaction rollback can leave false evidence. If updating first and logging with an independent command, a process crash between the two steps can lose the success event.

One design approach is writing the audit event or a durable outbox record in the same transaction as the change at the local store:

```text
changePassword(command, trustedContext):
    actor = trustedContext.requireVerifiedActor()
    target = accounts.resolveWithinAllowedScope(command.target)
    decision = policy.evaluatePasswordChange(actor, target, command.mode)

    if decision != ALLOW:
        audit.recordDeniedAttempt(
            safeMetadata(actor, target, decision)
        )
        return DENIED

    validatePasswordAccordingToPolicy(command.newPassword)
    newHash = passwordHasher.hash(command.newPassword)

    transaction:
        accounts.replaceCredentialWithRequiredConcurrencyChecks(
            target.id,
            newHash
        )
        auditOutbox.append(
            committedChangeMetadata(actor, target, command.mode)
        )

    return CHANGE_COMMITTED
```

The pseudocode only illustrates the link between change and audit evidence. It does not fully describe re-authentication, current password checking, concurrent modification handling, or recovery variants.

When the outbox ships to the log store, events may be redelivered. Keep event identifiers stable and deduplicate so one change is not counted multiple times just because of retries.

A written outbox does not mean the central log store has received it. Monitor backlogs, shipping errors, and collection latency. For external target systems, also separate command dispatch from target confirmation of the change; do not assume one local transaction spans both systems.

Behavior when mandatory evidence cannot be recorded must be designed based on sensitivity and operational requirements. Do not silently drop audits while reporting everything succeeded; nor let an easily triggerable error become an unintended denial-of-service vector. Durable mechanisms, observability, and clear handling rules are needed.

## 9. Linking with sessions, recovery, and access rights

An investigative chain might include:

```text
Login or re-authentication event
                 |
                 v
Password change request
                 |
                 v
Authorization decision
                 |
                 v
Credential change committed
                 |
                 v
Session / token / notification handling request
                 |
                 v
Execution outcome at each component
```

Use operation IDs and related references to connect the chain, instead of joining solely on matching email and close timestamps. One request may generate multiple events; a resent event must still be recognized as that same event.

If a password change is a step in a recovery workflow, reference the verified recovery request without logging the recovery token. If it is incident response for a compromised account, it can be linked to the incident ID and corresponding revocation tasks.

Do not assume logging in with the new password means all old tokens are revoked. Blocking at resource servers requires separate evidence or verification checks according to the system's mechanism.

For SSO, a password change at an identity source may not affect SSO sessions, local application sessions, and issued tokens identically. Audits should accurately describe the executed scope so investigators do not over-conclude from a single event.

## 10. Detecting behavior needing review

Not every password change is an incident. Signals should be evaluated alongside roles, work schedules, and related events.

Examples of patterns that may warrant review:

- An administrative actor resets passwords for many accounts in a short period outside known tasks.
- Resetting a privileged account's password, followed by adding an MFA method or changing recovery channels.
- Multiple denials due to missing re-authentication, followed by a change through another path.
- Password changed after a session showing signs of compromise, yet old sessions remain active past designed handling times.
- A workload rotates credentials for accounts outside its assigned scope.
- The log store stops receiving events from a source still having password change activity.

Thresholds and response actions must fit the environment. A legitimate rotation campaign can generate many events; the same count on personal admin accounts means something different. Avoid turning a statistical pattern into a definitive conclusion about the human executor without corroborating evidence.

## 11. Protecting the audit store and verifying quality

Password change logs can reveal identity structures, privileged accounts, and support operations. Write, read, export, and delete permissions for logs must be restricted by role and tenant scope.

Separate the permission to perform password changes from the ability to arbitrarily modify or delete related trails. Depending on requirements, use append-only storage, tamper-detection mechanisms, and independently managed copies. Do not treat merely having a checksum field alongside the record under the same administrative privilege as sufficient proof against tampering.

Retention periods and permissible data collection must be determined by investigative, governance, and applicable system requirements. Do not store secrets or unrelated personal data just to increase log volume.

Important verification scenarios:

| Scenario | Expected evidence |
| --- | --- |
| User self-changes password successfully | Accurate actor, target, mode, and commit result |
| Admin resets for someone else | Preserves actual executor and affected account |
| Missing permissions or missing re-authentication | Denial event exists, no false success |
| Transaction rollback | No committed change recorded |
| Timeout from external identity store | Do not conclude definite success or no-change without evidence |
| Retry shipping same event | Not counted as multiple password changes |
| Central log store disrupted | Durability mechanism, backlog visibility, and recovery exist |
| Request contains password or token | Secrets do not appear in audit, tracing, or related auto-logs |
| Actor and target share same name across two tenants | Accurately traces identity source and scope |
| Password change done, session handling not done | Two states represented separately, does not falsely report revocation complete |

A useful password change event must prove accurately what happened without disclosing secrets: right subject, right account, right flow, right stage, and right outcome scope. That quality makes audits capable of supporting investigations and verifying IAM controls, rather than merely confirming the application wrote another log line.
