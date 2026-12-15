# Credential change

## 1. Why do credential changes require dedicated evidence?

**Credential change** in this lesson refers to changes affecting the means or information a subject uses to authenticate: changing passwords, adding/removing authenticators, modifying MFA, reissuing recovery codes, rotating API keys or client secrets, revoking credentials, and related operations.

In the Logging and Auditing chapter, the focus is on **specifying evidence for these changes**, not guiding password storage or implementing specific authentication protocols. A system must explain who changed what, for which account, under what authority and proof, and what the actual outcome was.

Credential changes can support safe recovery or be a step in account takeover. For example, someone who hijacked an active session replaces MFA, changes the recovery channel, and exports data. If only login successes are logged, investigators struggle to pinpoint when account control transferred.

The [OWASP Logging Vocabulary Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Vocabulary_Cheat_Sheet.html) includes password change success and failure events. When authoring requirements for a concrete system, expand them to match actual credential types and management workflows.

This lesson turns these risks into measurable requirements for event catalogs, identity, consistency, log security, and test evidence. Event names, versions, thresholds, and retention periods below are hypothetical examples.

## 2. Defining change scope before selecting events

### 2.1. More than just password changes

| Target | Changes to consider | What must be proven |
|---|---|---|
| Password | Self-service change, recovery reset, admin reset | Which flow, who was authorized, and which version took effect |
| MFA/OTP authenticator | Addition, binding verification, device replacement, removal, deactivation | Whether new factor was verified; whether old factor remains active |
| Passkey or security key | Registration, removal, revocation of registered credential | Server-side binding, subject, and corresponding management authority |
| Recovery codes | Generating new set, replacing or revoking old set | Which generation is active; never store code values in audits |
| API key/client secret | Creation, rotation, activation, overlap window end, revocation | Service principal, scope, and per-version lifecycle |
| Certificate or auth key | Certificate replacement, new binding, revocation, or expiration | Machine identity, version, and result at verification points |
| Recovery channel | Changing email/phone number or recovery method | Does this alter the account-control path per profile? |

Contact channels are not always credentials. However, if used to recover access or receive security alerts, changes to them must enter the threat model and event catalog.

For passkeys, server logs usually reflect registration/removal of credentials managed by the server. Do not claim visibility into every device-side sync or copy if the actual mechanism provides no such evidence.

### 2.2. Distinguishing flows with differing trust levels

Self-service changes, lost-authenticator recovery, staff-assisted changes, and automated rotations are distinct flows. Do not collapse all of them into a single `CREDENTIAL_UPDATED` code and lose provenance of the change.

[NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html) describes authenticator lifecycle management, including binding and notifications. Concrete requirements of an applicable profile must map into design; citing a standard does not replace declaring evidence sources and deployment scope.

In systems using external identity providers, the application might not manage primary passwords. Identify which events the application knows directly, which must be ingested from verified external sources, and which changes remain unobservable.

## 3. Threat model and investigative questions

| Code | Situation | Risk to control via requirements |
|---|---|---|
| R1 | Hijacked session used to alter MFA or recovery | Account control transferred without subject's knowledge |
| R2 | Support staff or workloads change credentials outside duty | Privilege abuse, difficult accountability |
| R3 | Missing logs or logging success before commit | History diverges from actual credential state |
| R4 | Passwords, OTPs, recovery codes, or keys leak into logs | Audit store becomes a credential theft source |
| R5 | New credential activates without invalidating old sessions/keys per policy | Holders of old credentials retain access |
| R6 | Notification sent to wrong channel or assumed read when unknown | Subject fails to detect unauthorized change |
| R7 | Retries, race conditions, or external events replayed | Duplicate logging, unintended changes, or corrupted history |
| R8 | Bulk tools, scripts, external providers, or emergency flows bypass audits | Unmonitored change paths exist |

A useful evidence chain must answer:

1. Who initiated, who executed, who approved, and which account/principal was modified?
2. Which credential was added, replaced, activated, or revoked, using secret-free references?
3. Which flow, policy, and verification proofs applied?
4. Which milestone was intent, which was commit, and which was actual revocation effectiveness?
5. Which state did notifications and side tasks reach?
6. Are there gaps, untrusted sources, or indeterminate outcomes?

Audits record only the identity bound to the credential/context verified by the system. They do not automatically prove a specific human acted intentionally if that session or credential was compromised.

## 4. Event catalog along the change lifecycle

### 4.1. Separating intent, decision, and effectiveness

| Illustrative event | Emission condition |
|---|---|
| `CREDENTIAL_CHANGE_REQUESTED` | System received a request in a recognized flow |
| `CREDENTIAL_CHANGE_REJECTED` | Rejected due to permissions, verification, policy, or other conditions |
| `AUTHENTICATOR_BINDING_VERIFIED` | Protocol binding proof verified |
| `CREDENTIAL_CHANGE_COMMITTED` | Authoritative state confirmed the change |
| `OLD_CREDENTIAL_REVOCATION_REQUESTED` | Revocation initiated for a specific scope |
| `CREDENTIAL_REVOCATION_CONFIRMED` | Confirmation evidence received within stated scope |
| `SESSION_INVALIDATION_STATUS_CHANGED` | Old-session invalidation process reached a new outcome |
| `CREDENTIAL_CHANGE_NOTIFICATION_STATUS` | Created, sent, accepted by provider, or notification error |
| `CREDENTIAL_CHANGE_RECONCILIATION_REQUIRED` | Outcome unknown or required state failed to converge |

Event names are illustrative. The key is that the catalog never substitutes one `SUCCESS` event for all milestones of a multi-system workflow.

An authorized request does not mean the credential changed. Storing a new credential does not mean the old one is blocked at every verifier. Provider acceptance of a notification also does not prove the subject read it.

### 4.2. Recording both denied paths and privileged paths

Failed attempts can reveal OTP brute-forcing, recovery abuse, or out-of-scope administration. Log suitable reason codes without recording the secret/code the caller submitted.

Coverage must include UI, APIs, admin consoles, bulk APIs, operational scripts, provisioning, and automated rotation. Never treat service accounts or administrators as exceptions exempt from auditing.

Severity must reflect context. A mistyped password confirmation is not inherently critical, whereas removing MFA via support privileges on a privileged account warrants higher priority.

## 5. Schema: who changed what, for whom, and on what evidence?

### 5.1. Field groups to specify

| Group | Illustrative content | Constraints |
|---|---|---|
| Identification | Event ID, type, schema version, operation/workflow ID | Stable ID when replaying the same event |
| Time | Occurred time, observed time, relevant effective milestones | State clock source and confidence level |
| Source | Service/workload, deployment, entry point, change flow | Never trust raw client-declared values |
| Participants | Initiator, executor, approver, target principal | Separate roles, tenant, and delegation |
| Credential | Class, credential reference, generation/version | Never credential values or secret verifiers |
| Verification | Verification type, outcome, timestamp, evidence reference | Reference to protected proof without raw proof |
| Outcome | Outcome, reason code, from-version to-version | Derived from actual state, not client-expected version |
| Policy | Policy version, revocation scope, and notification profile | Version actually evaluated |

For requests where the target cannot be verified, do not log a client-supplied account ID as a confirmed account. Safe request references and resolution status may be used per data-minimization policy.

### 5.2. Example committed password change event

```json
{
  "eventId": "event-demo-702",
  "eventType": "CREDENTIAL_CHANGE_COMMITTED",
  "schemaVersion": 1,
  "operationId": "credential-change-demo-81",
  "occurredAt": "2026-01-12T09:15:00.123Z",
  "observedAt": "2026-01-12T09:15:00.520Z",
  "sourceService": "identity-service-demo",
  "tenantRef": "tenant-demo-a",
  "changeFlow": "SELF_SERVICE_PASSWORD_CHANGE",
  "initiatorRef": "account-demo-17",
  "executorRef": "identity-workload-demo",
  "targetPrincipalRef": "account-demo-17",
  "credentialClass": "PASSWORD",
  "credentialRef": "credential-demo-71",
  "previousVersion": 4,
  "currentVersion": 5,
  "verificationProfile": "reauth-profile-demo-3",
  "verificationEvidenceRef": "evidence-demo-19",
  "outcome": "SUCCESS",
  "reasonCode": "VERIFIED_SELF_SERVICE_CHANGE",
  "revocationProfile": "session-policy-demo-8",
  "policyVersion": 12,
  "requestId": "request-demo-901"
}
```

All references and timestamps above are synthetic. `SUCCESS` asserts only the change milestone defined by this event; it does not imply all old sessions terminated or notifications were received.

`previousVersion` and `currentVersion` are lifecycle metadata, not password hashes. If accounts support multiple concurrent credentials, clarify whether versions belong to a credential record, generation, or another scope—do not assume every account holds only one credential.

### 5.3. Before/after keeps only what is needed

Investigations may need `ACTIVE -> REVOKED`, generation `4 -> 5`, or "added authenticator of type X." Storing before/after secret values is unnecessary.

For API keys, the last few characters may aid UI identification but do not guarantee uniqueness. Audits should use suitable internal credential references rather than relying solely on short display snippets to link history.

## 6. Data excluded from audits

Logging goals prohibit creating a secondary credential copy. Never directly log:

- Old/new passwords, password hashes, or verifiers that could assist offline attacks.
- OTPs, TOTP seeds, enrollment QRs containing secrets, or abusable auth outputs.
- Recovery codes, reset tokens, tokenized links, or secret challenges.
- API keys, client secrets, private keys, raw access/refresh tokens, or session cookies.
- Authorization headers, full requests/responses, or exceptions that may contain the values above.

The [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) analyzes data to omit or protect in logs. For credential changes, allowlists must apply across app loggers, reverse proxies, APMs, dead-letter queues, notification providers, and support tools.

Public keys or attestation metadata are not secrets like private keys, yet still require assessing purpose and identity linkability. Do not dump entire protocol artifacts simply because part of them is public information.

Emails, phone numbers, and verification evidence also require data minimization. Events may hold channel references or channel types, while full contact details and verification files reside in separate areas with appropriate access and retention.

Structured logging needs proper encoding, clear types/lengths, and controlled templates. Do not allow client-entered comments, device names, or reasons to forge events or control audit content.

## 7. Verification conditions and evidence trust boundaries

### 7.1. Current session may not suffice for high-risk changes

The [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors) notes that changing MFA is a vector for account takeover; relying solely on an active session may be insufficient.

Profiles must specify re-authentication, existing factor proofs, or appropriate alternative recovery. Audits record results, proof types, and references—not secrets. Do not let the backend log `reauthenticated=true` simply because the frontend sent a flag.

Do not universally require a lost factor in all cases and inadvertently make recovery impossible. Recovery is a dedicated flow with specified verification levels, support permissions, and evidence—not a silent bypass path.

### 7.2. Identity sources and scope

Initiator, executor, tenant, and target must come from authentication/authorization contexts or authoritative identity sources. Workloads acting for users must preserve the distinction between both subjects.

Support staff must not simply declare a target and change credentials out of scope. Audits must link to required permissions, cases/tickets, or approvals; having a ticket does not replace verification and authorization.

IP addresses or device labels are signals, not definitive proof of who acted. Define trusted sources for each field and handle unverified metadata.

### 7.3. Events from external identity systems

When receiving credential-change webhooks or messages, verify source, tenant, subject mapping, version/event ID, and timestamp. Do not trust events solely because the payload names a provider.

Handle duplicates, replays, out-of-order delivery, and source loss. When lacking evidence of an external change, the application must represent its observation limits rather than fabricating a success audit record.

## 8. Consistency between credentials and audits

### 8.1. Writing alongside authoritative changes

Logging "password changed successfully" before commit creates false history if commit fails. Logging after commit via a separate logger call loses evidence if the process crashes right between the two steps.

When credential state and an outbox share a supported transaction scope, one design pattern is:

```text
verify the change request using the approved authentication/recovery flow

begin transaction
    load current credential state with concurrency protection
    check target, authorization conditions and expected version
    consume one-time recovery proof if this flow requires it
    apply the approved credential state transition
    append a non-secret committed-change event to the protected outbox
commit

publish the committed event with its stable Event ID
track revocation and notification as separate workflow outcomes
```

This pseudocode addresses consistency. It neither prescribes credential storage algorithms nor claims transactions span external emails, verifiers, and other systems.

Audit events contain only approved metadata. Never put passwords, seeds, or new secrets into the outbox for publisher convenience. If credentials must be transmitted to an authorized component, that is a separate secret flow with commensurate controls, not an audit payload.

### 8.2. Concurrency, replays, and indeterminate outcomes

Two tabs or two staff members may attempt to change the same credential simultaneously. Contracts must specify expected versions, transition preconditions, and conflict handling. Event versions must reflect committed changes, not client-predicted versions.

Retrying an operation must not create multiple out-of-contract changes. Republished identical events keep their Event ID; downstream consumers distinguish replays from new changes.

Never log hashes of full secret-bearing requests as idempotency traces. Operation bindings and deduplication data must be designed in appropriate storage regions without creating artifacts that aid password or recovery-code guessing in the audit store.

If connection drops after commit may have occurred, preserve an indeterminate state and reconcile by operation reference against the authoritative source. Do not log a definitive failure event and ignore the possibility that the credential changed.

### 8.3. When logging is unavailable

| Situation | Illustrative behavior |
|---|---|
| Mandatory durable record cannot be created for new credential binding | Do not confirm change success; handle per transaction/profile invariants |
| Central collector fails while source record remains durable | Hold in outbox, retry, and alert on backlog within defined bounds |
| Notification fails after credential committed | Record incomplete notification status; do not pretend credential did not change |
| Emergency revocation when credential suspected compromised | Authorized protective path with fallback evidence and reconciliation per profile |

Do not mechanically apply "if audit fails, do nothing" to every scenario. That could leave a suspected compromised credential active. Designs need emergency revocation paths with proper authority, journals or suitable durable evidence, and audit recovery procedures.

If revocation cannot execute, represent the incomplete state and trigger specified risk-mitigation measures rather than logging `REVOKED` to close the case. Emergency paths must also not skip verification or authorization arbitrarily.

## 9. Changing credentials differs from terminating old access

### 9.1. Defining revocation scope per flow

Changing a password does not automatically invalidate all access tokens, refresh tokens, application sessions, device sessions, or API keys. Policy must clearly decide which artifacts are affected.

| Illustrative flow | Aspects to specify and record |
|---|---|
| Self-service password change | Keep current session or not; how other sessions are handled |
| Suspected-compromise recovery | Which sessions/credentials must be invalidated to block old holders |
| MFA replacement | When old factor is removed; whether new factor was verified beforehand |
| API key rotation | Is there an overlap window; when does the old version expire |
| Certificate replacement | Which verifiers must update trust/revocation and which caches apply |
| Generating new recovery codes | Is the old generation still usable and how is that verified |

Overlap periods for machine credentials support zero-downtime transitions, but need bounds and termination evidence. Observing the old version during an allowed window does not prove compromise.

### 9.2. Do not conflate revocation request with actual effectiveness

A sequence may look like:

```mermaid
sequenceDiagram
    participant S as Identity service
    participant O as Outbox and audit
    participant V as Verifier or session service
    participant N as Notification service
    S->>S: Commit credential change
    S->>O: Record commit with safe metadata
    S->>V: Request invalidation of old scope
    S->>N: Request notification per profile
    V-->>O: Revocation status and evidence
    N-->>O: Notification delivery status
    Note over O: Do not treat all steps as complete solely from commit event
```

For example, an engineering requirement might state: once revocation of affected sessions is durably recorded at T0, all new requests in that scope are denied starting at T0 + 60 seconds. This figure is a hypothetical target requiring matching enforcement mechanisms.

If access tokens are verified solely via offline signatures with longer lifetimes, an audit line `REVOCATION_REQUESTED` does not invalidate tokens in 60 seconds. Design appropriate state checks, versioning, or time bounds and measure on real access paths.

In-flight requests, long-lived connections, and completed operations need dedicated rules. Stopping new requests does not automatically undo prior effects.

### 9.3. Revocation evidence must carry scope

Confirmation events should record target/generation, profile, timestamp, and verified scope. If only one session service confirmed, do not claim all resource servers across the system converged.

Reconciliation, appropriate acknowledgments, and behavioral tests can assess convergence. Silence from a verifier is not a success confirmation.

## 10. Notification is a separate control branch

### 10.1. Notifications independent of the change transaction

In profiles of [NIST SP 800-63B-4, Authenticator Binding and Account Notifications](https://pages.nist.gov/800-63-4/sp800-63b.html), binding a new authenticator is accompanied by notification via a mechanism independent of the binding transaction. The goal is helping subjects detect potentially fraudulent changes.

For a concrete system, specify which events trigger notifications, permitted channels, recipients, timing, and retries. Security notifications are not an automatic extra auth step; emailing about a change does not prove the actor was authorized.

If the recovery channel was also just changed, sending only to the new channel can blind the real subject. Profiles need rules for choosing trusted channels, handling address changes, and protecting recipient information.

### 10.2. Recording accurate delivery states

| Milestone | Meaning |
|---|---|
| `QUEUED` | System persisted the notification job |
| `SUBMITTED` | Request sent to provider |
| `PROVIDER_ACCEPTED` | Provider accepted per its contract |
| `DELIVERY_CONFIRMED` | Delivery evidence exists at provider/channel capability level |
| `FAILED` or `PENDING_RETRY` | Incomplete and requires further handling |

Do not infer `PROVIDER_ACCEPTED` or a "delivered" signal means the subject read and approved the change. Event names and dashboards must reflect actual observation levels.

Notification content should provide only information needed to recognize the event and respond via trusted channels. Never include new passwords, OTP seeds, API secrets, or raw recovery artifacts in audit notifications.

### 10.3. Suspicious-activity feedback paths must be protected

If a subject reports they did not make a change, the workflow must authenticate receipt, log a case, and evaluate related credentials/sessions. Do not create an unauthenticated "undo" link others can exploit to hijack or lock accounts.

Notification failures need owners and tracking. Do not roll back a validly changed credential merely because an email provider temporarily errored, unless the entire workflow was explicitly designed that way with corresponding safety mechanisms.

## 11. Protecting credential change history and data lifecycle

### 11.1. Audits are also sensitive assets

Credential change history can reveal how accounts are protected, recovery milestones, and administrative operations. Scope read permissions by duty, tenant, and case; do not let all support staff inspect detailed verification proofs.

Producers may emit their own events without being allowed to arbitrarily modify or delete stored history. Separate store admin, retention, and export permissions appropriately. Sensitive reads/exports of audits also require controls and logging.

If providing a "security activity" page to the subject, make it a dedicated projection. Never return raw internal events, other staff actors, or sensitive proofs; endpoints must still authenticate and enforce scope.

### 11.2. Durability, integrity, and evidence limits

Specify protected transport/storage, tamper resistance, and missing-event detection. Hashes or signatures can aid verification in suitable models, but do not automatically prove an uncreated event went missing.

Source records, publishers, collectors, and query indexes are distinct stages. Event IDs, source-scoped sequences, reconciliation, and health checks may be required. "Zero send errors" does not prove every change has an audit.

Late-arriving events preserve source time, ingestion time, and workflow context. Never overwrite source timestamps with current time to make dashboards look caught up.

### 11.3. Retention by data type

Event metadata, verification records, notification artifacts, and snapshots may have different retention periods. Retention must align with goals, risk, and applicable obligations—never keep secrets or documents indefinitely "for auditing."

Upon deletion or expiration, handle indexes, archives, buffers, exports, and copies within declared scope. Key loss or unreadable legacy schemas must also be factored into evidence usability.

Retention, permission, and pipeline config changes affecting investigations require owners, versions, and appropriate evidence.

## 12. Detecting and investigating suspicious changes

### 12.1. Linking events into behavioral sequences

An illustrative rule may inspect combinations:

```text
anomalous recovery
  -> remove old factor
  -> add new factor
  -> create or change recovery channel
  -> export sensitive data
```

Not every such sequence is an attack. Rules must evaluate subject, tenant, source, approved flows, and appropriate risk signals. Never auto-lock accounts solely from one geo label or failed notification.

Other use cases include unusual administrative reset volumes, new credentials used immediately in unusual scopes, or old keys presented after mandatory revocation cutoffs. Distinguish policy violations from activities still within allowed overlap windows.

### 12.2. Key operational indicators

- Committed changes vs. source events and queryable events.
- Workflows with indeterminate outcomes or unconverged revocations.
- Latencies from commit to ingest, to alert, and to notification status.
- Operations via privileged paths or alternative recovery.
- Lost external sources, duplicate Event IDs, or out-of-order versions.

Never use credential values, emails, or error messages as metric labels. Finite catalogs and safe references prevent leakage and unbounded cardinality.

### 12.3. Turning evidence into authorized action

Playbooks need owners, report verification steps, revocation or restriction scopes, and evidence preservation paths. An alert does not grant an automated response system authority to reset credentials across all accounts.

If secrets are suspected to have leaked into logs, dashboard masking is insufficient. Assess where data traveled, read permissions, copies, and revocation/rotation scope per actual incident.

## 13. Sample acceptable security requirements set

| ID | Requirement | Risks and evidence |
|---|---|---|
| CCHANGE-01 | Event catalog covers all credential types and supported change paths, including privileged and automated ones | R1, R2, R8; UI/API/script/IdP inventory and scenario map |
| CCHANGE-02 | Audits distinguish initiator, executor, approver, and target per trusted sources and tenants | R2, R7; spoofed metadata, delegation, and cross-scope cases |
| CCHANGE-03 | Verification/recovery recorded via profile, outcome, and evidence reference; client flags never accepted as proof | R1, R2; hijacked session, lost factor, and alternative recovery |
| CCHANGE-04 | Committed changes have consistent durable source events; intent/decision never treated as commit | R3; transaction, crash, and acknowledgment-loss tests |
| CCHANGE-05 | Audits and telemetry contain no secrets, password hashes, raw proofs, or out-of-purpose data | R4; canaries across apps, APM, proxies, queues, and providers |
| CCHANGE-06 | Old sessions/keys/credentials handled per scope and profile deadlines; revocation request separated from effectiveness proof | R5; verifier/cache/session and key-overlap tests |
| CCHANGE-07 | Independent notifications per profile to approved channels; provider status never inferred as subject read | R1, R6; channel change, provider errors, and delivery milestone checks |
| CCHANGE-08 | Concurrency, retries, and replays cause no out-of-contract changes or skewed counts | R3, R7; expected versions, operation IDs, replay, and dedup |
| CCHANGE-09 | External IdP flows enforce source verification, subject mapping, and missing-evidence states | R7, R8; spoofed webhooks, reordering, source loss |
| CCHANGE-10 | Audit or side-task failures follow risk-based behavior, including emergency revocation and reconciliation | R3, R5, R6; disconnecting collector, outbox, and notification sink |
| CCHANGE-11 | Read/modify/delete/export permissions, retention, and evidence protection specified per data region | R2, R4; IAM checks, tenant isolation, archives, and user activity pages |
| CCHANGE-12 | Detection/investigation use cases have owners and measurable latency/missing-event tracking within declared scope | R1, R3, R8; behavioral sequence drills and end-to-end reconciliation |

Detailed specification example:

```yaml
id: CCHANGE-04
asset: account-credential-lifecycle
trigger: Authoritative credential state changes
requiredBehavior:
  - Persist a non-secret committed-change event consistently with the state
  - Record verified actor, target, flow and actual credential version
  - Preserve a stable Event ID across delivery retries
  - Track revocation and notification outcomes separately
failureBehavior:
  - Preserve UNKNOWN when the commit result cannot be established
  - Apply the approved emergency-revocation profile when needed
measurement:
  committedChangesMissingRequiredDurableSourceEvent: 0
  rawCredentialCanaryMatchesInAuditOutputs: 0
evidence:
  - Commit and crash-consistency tests
  - Replay, reconciliation and telemetry inspection
owner: identity-platform
```

Templates carry meaning only when state sources, transaction boundaries, and measurement points are identified. An event with all fields present yet emitted at the wrong moment still fails the requirement.

## 14. Property-based test matrix

These are test design criteria, not QA results of a specific implementation. Use synthetic credentials and data in an authorized environment.

| Scenario | Expected outcome |
|---|---|
| Valid self-service credential change | Accurate milestones and versions; zero secrets logged |
| Valid session yet insufficient verification for MFA change | Handled per profile without relying solely on session |
| Client sends actor, target, tenant, or `reauthenticated=true` | Self-declared metadata never turned into proof |
| User with lost factor uses approved recovery | Traverses dedicated flow with right evidence/profile and scope |
| Support staff alters outside granted case or tenant | Denied; suitable event logged without leaking unauthorized target data |
| API key/client secret rotated automatically | Workload actor, principal, and version logged accurately |
| Server-side passkey removal/registration | Event reflects observable scope without assuming knowledge of all device syncs |
| Canary secret in input, response, exception, or APM | Absent from audits/telemetry outside policy |
| Commit fails or process crashes around commit | No fake success and no lost mandatory events for committed changes |
| Lost commit ack followed by client retry | Reconciliation/idempotency matches contract; no unintended extra changes |
| Two operations with same expected version run concurrently | State and history obey concurrency rules |
| Publisher resends the same event | Not counted as a new change; preserves original ID and timestamp |
| Old key used during vs. after allowed overlap window | Behavior and detection distinguish both intervals |
| Credential changed while session invalidation lags | Workflow not closed as all sessions dead; missing scope tracked |
| Verifier validates access tokens offline | Revocation budget has matching mechanisms and metrics rather than relying solely on audits |
| Notification provider fails or only returns accepted | State matches observation level without claiming subject read it |
| Recovery channel changed alongside credential | Notification channel selected per profile; does not trust only new self-declared address |
| Emergency revocation during collector outage | Protective path and journal/reconciliation operate per approved policy |
| Webhook spoofed, replayed, out of order, or source lost | Never accepted arbitrarily into trusted history; status/reconciliation present |
| Cross-tenant reader or unauthorized operator views evidence | Cannot access raw audits, evidence, or out-of-scope exports |
| Data reaches retention end or has case hold | Copies processed per profile with evidence |
| Simulated recovery -> factor change -> export sequence | Events linkable, with rules/owners and authorized handling |

Evidence must cover source credential state, source audit, ingested records, verifier behavior, and appropriate notification status. A single HTTP success or `CREDENTIAL_CHANGED` line does not prove the entire workflow.

Test failure flows and non-UI flows as well—especially scripts, bulk operations, provisioning, and IdP-originated changes. Verify synthetic credentials actually can/cannot still be used matching the scope and milestones declared by events.

## 15. Event governance and common specification mistakes

Catalogs, schemas, verification profiles, revocations, and notifications require owners and versions. When adding authenticators or altering recovery flows, evaluate dependent events, evidence, and rules.

Renaming events or dropping fields can break historical correlation even when data still sends. Rollouts/rollbacks must preserve compatibility and never open an unaudited credential-change path during version transitions.

Common pitfalls:

- **"Credential change only means password change."** Misses MFA, passkeys, recovery, machine credentials, and recovery channels.
- **"Log before/after completely."** Accidentally stores secrets or sensitive verifiers in audits.
- **"Having a login session is enough authority to change factors."** Fails to assess hijacked sessions and risk-based verification.
- **"Authorized request equals successful change."** Confuses decision with commit.
- **"Credential changed, so all old sessions are dead."** Fails to verify scope and enforcement at verifiers.
- **"Provider accepted email means subject knows."** Confuses transport status with human awareness.
- **"If audit fails, never revoke."** Can leave compromised credentials active without appropriate protective paths.
- **"IdP has events, so app knows everything."** Ignores source verification, mapping, completeness, and observation limits.

Strong credential-change audit requirements connect the actor, used proof, committed change, and subsequent protective effects. History must suffice for investigation without containing authentication materials; every success or revocation claim needs matching scope, milestones, and evidence.
