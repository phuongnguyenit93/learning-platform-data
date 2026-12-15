# Replay incident response — Responding to replay incidents in account recovery

An alert saying "recovery token was reused" can appear when a user clicks twice, a browser resends a request after a network error, or an attacker tries to exploit a leaked token. These three situations can produce nearly identical logs yet require different responses.

**Replay incident response** is the process of determining whether replay created additional privileges or unauthorized effects, halting ongoing impact, preserving evidence, and returning the account to a controlled state. Counting rejected requests is only the starting point; what matters is which changes were actually committed and who can still exercise privileges afterward.

This lesson frames incidents in the context of password, MFA, passkey, or authentication device recovery. The priority tiers, event names, and runbooks below are illustrative designs and must be tailored to the organization's systems and risks.

## 1. A replay event does not automatically mean account takeover

Three questions must be separated:

1. Was a request or proof re-sent?
2. Did the system execute an additional effect beyond the granted authority?
3. Does an unauthorized party currently control credentials, sessions, or recovery channels?

The answer to an earlier question does not automatically decide the next.

| Observation | What can be concluded | What cannot yet be concluded |
| --- | --- | --- |
| Used token rejected | An attempt occurred with proof no longer valid | That another password change occurred |
| Two HTTP 200 responses | Two requests received success responses at the HTTP layer | That two credential-change transactions occurred |
| One grant linked to two committed credential changes | Evidence of a single-use property violation | Which party is the legitimate owner without other proof |
| New MFA added after a recovery the owner denies | Evidence of hijacking requiring urgent handling | That the entire account scope or system was affected |
| Different IPs or devices | Observed difference in access sources | That they are definitely two different people |

Two 200 responses could be idempotent results returning the same operation. Conversely, a 500 response can occur after a change committed but before the result was returned. Therefore, never use HTTP status codes as the sole source of truth for business impact.

An attacker using a token before the rightful owner may produce exactly one successful recovery. If the rightful owner tries afterward and is blocked for replay, the single-use mechanism still worked, yet the account may already be compromised. Whoever got the success response is not implicitly the authorized owner.

## 2. Goals of incident response

A sound runbook must simultaneously achieve these goals:

- Prevent further abuse of recovery proof or privileges.
- Identify changes that occurred and privileges that remain active.
- Preserve trails for root-cause and scope analysis.
- Restore control to a properly verified owner.
- Minimize disruption to legitimate users.
- Remediate the root cause that allowed replay to have an impact.

NIST SP 800-61 Rev. 3 places incident response within cybersecurity risk management under CSF 2.0, rather than treating it solely as reactive work after an alert fires. See [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final).

Within this lesson's scope, the handling flow can be visualized as:

```mermaid
flowchart TD
    A[Receive replay signal] --> B[Correlate impact and authoritative state]
    B --> C{Unauthorized impact or ongoing risk?}
    C -->|Yes| D[Contain and invalidate appropriate privileges]
    C -->|Unclear| E[Preserve evidence and review on a deadline]
    C -->|No evidence| F[Monitor and assist legitimate retry]
    D --> G[Verify account owner and recover safely]
    E --> B
    G --> H[Remediate root cause and monitor]
    F --> H
```

Evidence preservation and containment can happen in parallel. One need not wait for a perfect analysis before stopping an ongoing account takeover, but one must document which facts decisions relied upon and what remains unknown.

## 3. Initial triage by impact and confidence

An illustrative triage classification:

| Handling tier | Primary signal | Response direction |
| --- | --- | --- |
| Monitor | Repeated requests for the same operation, no new impact | Keep trail, assist user, tune alert noise if justified |
| Priority investigation | Multiple reuses from different sources or reported token leak | Identify still-active privileges, consider scoped revocation |
| Suspected compromise incident | Credential or MFA change denied by account owner | Restrict sensitive changes, handle sessions, verify independently |
| Confirmed technical defect | One grant produced multiple committed changes or revoked privilege accepted | Block vulnerable code path, expand scope investigation |
| Undetermined | Missing logs or conflicting state | Document gaps, set review deadline, pick proportional interim controls |

These tiers are not a mandatory taxonomy from a standard. Organizations must also weigh account value, administrative privileges, data access, and blast radius.

Do not automatically lock an account just because an outsider repeatedly triggers forgot-password. If public signals suffice to trigger a lock, an attacker can weaponize the incident response mechanism to deny service to the victim.

Conversely, an administrative account with an unauthorized MFA change requires priority attention even from a single suspicious request. Low volume does not mean low impact.

## 4. Evidence to collect

The primary source of truth is state and change history the system can trust. Correlate:

| Data group | Questions to answer |
| --- | --- |
| Recovery request and grant records | Who was it issued for, for what purpose, when, and what is its current state? |
| Credential history | How many committed changes occurred, and to which operations do they link? |
| Recovery sessions | Did the source token create intermediate privileges, and are they still active? |
| Sessions and refresh tokens | Which privileges were created or used after the recovery event? |
| Recovery channels and authenticators | Were email, phone, MFA, or passkeys added, removed, or changed? |
| Configuration and deployments | Which instance handled it, under which logic version and operating mode? |
| Support tool audits | Did staff or manual workflows modify the account? |

An illustrative set of event attributes:

```json
{
  "eventType": "RECOVERY_GRANT_REJECTED",
  "eventId": "internal-event-id",
  "occurredAt": "2026-11-23T03:10:04.000Z",
  "ingestedAt": "2026-11-23T03:10:04.250Z",
  "accountRef": "restricted-account-reference",
  "recoveryRequestId": "internal-request-id",
  "grantId": "internal-grant-id",
  "operationId": "internal-operation-id",
  "interactionId": "server-generated-interaction-id",
  "purpose": "RECOVER_MFA",
  "decision": "REJECTED",
  "reason": "ALREADY_CONSUMED",
  "instance": "recovery-instance-b",
  "policyVersion": "recovery-policy-v4"
}
```

The IDs in the example serve internal correlation, not bearer credentials. If an actual ID also grants access, it must be treated as a secret and excluded from normal logs.

OWASP recommends logging sufficient context regarding when, where, who, and what happened, while using an interaction identifier to link related events. Secrets such as access tokens, passwords, and raw session IDs must be excluded from logs. See [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Never ask users to send entire emails containing tokens or cookies for "quick verification." Non-privilege-granting reference codes and approximate timestamps can be collected via approved support channels.

### Timestamps and data sources can also mislead

When an event occurred differs from when a log was ingested. A late log does not prove the request happened late. Two skewed clocks are insufficient to assert commit ordering.

When ordering matters, prioritize operation links, credential versions, security versions, and relevant transaction data. Never treat an arbitrary incrementing ID or client-supplied timestamp as guaranteed commit order.

Client-supplied trace IDs can be forged or reused. Systems should have server-controlled identifiers and clearly define the trustworthiness of each field.

## 5. Preserving evidence without keeping dangerous privileges active

In the illustrative design, an incident record might store:

```text
IncidentRecord
  incidentId
  firstObservedAt
  affectedAccountRefs
  suspectedTimeWindow
  evidenceReferences
  confirmedEffects
  openQuestions
  containmentActions
  responsibleOwner
  nextReviewAt
```

Extracts must include scope, collection time, source, and collector. File hashes of evidence can be recorded to check post-collection integrity, though a hash does not prove the original data source was trustworthy.

Keep original data in write-restricted storage; manage analytical or redacted copies separately. Never delete grant rows or overwrite historical states merely to make database tables look "clean."

Preserving evidence does not mean leaving tokens active. Grant metadata, revocation status, and audit links can be kept while disabling the privilege itself.

If raw tokens are discovered in logs, that is also a secret-exposure vector. Restrict access, review potentially exposed privileges, and handle copies under the organization's evidence-retention process. Do not paste those raw logs into chat, tickets, or broad reports.

## 6. Reconstructing the chain of events

A useful timeline must connect privilege issuance to impact:

```text
Issue grant
    → send message or receive proof
    → exchange grant for intermediate privilege if applicable
    → consume privilege to change credential
    → commit operation
    → create or use session
    → subsequent changes in account
```

Example of two branches triggering the same replay alert:

### Branch A: properly blocked retry

```text
10:00:00  Grant G is consumed in operation O1.
10:00:01  Credential changes once; O1 commits.
10:00:02  Client loses response and resends.
10:00:03  Later request is rejected because G is already used.
```

Absent other signals, this may be a UX glitch or legitimate retry. Do not infer that two password resets occurred.

### Branch B: impactful replay

```text
10:00:00  Instance A reads G as PENDING.
10:00:00  Instance B also reads G as PENDING.
10:00:01  O1 changes credential and commits.
10:00:02  O2 changes credential again using the same G and commits.
10:00:03  Final grant table shows only one CONSUMED state.
```

The final state of the grant does not reflect the full number of effects. Credential and operation history are required to confirm the violation.

If logs only show "started processing O2" without proof of commit or external effect, do not prematurely conclude O2 succeeded. Conversely, if an effect occurred in an external authentication system, a local rollback does not undo it; verify with the provider as well.

## 7. Containment: disabling the exact privileges still at risk

Containment scope depends on the affected mechanism:

| Scenario | Illustrative containment scope |
| --- | --- |
| One grant leaked without signs of spread | Revoke the grant and intermediate privileges created from it |
| One account with unauthorized changes | Handle recovery grants, recovery sessions, and related sessions per policy |
| Single-use bug in one service version | Restrict the vulnerable completion path across all relevant instances |
| Revocation state store loses consistency | Halt issuing/accepting sensitive privileges while authoritative state cannot be verified |
| Signing key or issuance infrastructure suspected compromised | Assess tokens and services sharing that trust domain, coordinate key handling |

Do not rotate system-wide signing keys over a single retry request. If there are genuine signs of key compromise, revoking just one grant may be far too narrow.

Similarly, blocking an IP does not revoke a token. A token holder can switch networks; a shared IP can also represent many legitimate users.

### Containment actions must be consistent

If a `securityEpoch` marks the account's security version, an illustrative operation might be:

```text
In the account's consistent write mechanism:
    Receive incidentId and containment action ID.
    If that action already completed: return recorded safe result.
    Lock the account's security state.
    Increment security version per policy.
    Revoke recovery grants in scope.
    Terminate affected recovery sessions.
    Mark sessions or refresh grants requiring revocation.
    Write audit and notification events.
    Commit containment decision.
```

This is pseudocode for a model that coordinates related states. If credentials, sessions, and the IdP reside in different systems, track each action, confirm results, and handle unsynchronized states; never declare everything revoked solely because a local transaction succeeded.

An action ID prevents staff or tool retries from repeatedly incrementing the epoch and sending duplicate notifications. A new action following new evidence must be distinctly identified rather than reusing an old ID for a different scope.

Incrementing the epoch only works where the epoch is actually checked. APIs that only check JWT signatures and expirations may still accept old tokens.

### Incident response privileges must also be protected

Revocation or lock functions need proper authentication and operational authorization, recording who acted, on which account, and why. Never allow a public endpoint to accept an `accountId` and automatically trigger administrative actions.

Coordinate with in-flight requests. If containment finishes yet an old in-flight request can still commit changes afterward, privileges are not truly controlled. Completion paths must verify version or state in the same write mechanism used for containment.

## 8. Determining blast radius

Do not stop at the first account that triggered an alert. Also do not assume every account is compromised merely because it shares a service.

Investigation can expand along these axes:

- Token-handling logic version and the time window it was active.
- Instances, regions, or API paths that bypassed state checks.
- Affected grant types, purposes, or recovery sessions.
- Times when configuration fell back to fail-open on error.
- Accounts with actual impacts matching the same mechanism.
- Logs, queues, or support tools that may have exposed secrets.

Scope reports should distinguish:

| Group | Meaning |
| --- | --- |
| Confirmed affected | Evidence of unauthorized changes or access |
| Potentially affected | Met vulnerable conditions, insufficient data on exploitation |
| Checked within scope | Evidence supporting bounded conclusions for reviewed portion |
| Undetermined | Missing data sources or incomplete correlation |

"Not observed" does not equal "did not happen." If audit retention is shorter than the incident window, explicitly document what cannot be determined.

In multi-tenant systems, investigations must also respect access boundaries. Support tools for one tenant must not use replay-token searches as a pretext to read another tenant's data.

## 9. Restoring control to the legitimate owner

After halting ongoing impact, establish who has the right to reclaim the account using appropriate proof. An existing session or an email changed during the incident window is not inherently trustworthy proof.

OWASP notes that password reset alone may be insufficient when an account is compromised: sessions, recovery channels, and altered authenticators must be reviewed; do not rely solely on newly edited recovery details and do not automatically restore old replaced addresses. See [Account Recovery After Suspected Compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise).

An illustrative workflow for compromised accounts may include:

1. Verify the requester via independent, properly established, and still-trusted proof.
2. Review history of changes to credentials, MFA, passkeys, and delivery channels.
3. Disable authentication methods identified as compromised or added without authorization.
4. Allow the owner to establish fresh credentials through a controlled flow.
5. Terminate old recovery privileges and sessions per incident scope.
6. Notify via an assessed-safe channel and guide re-authentication.

If a user lost all devices, do not lower standards just because the process is difficult. The system needs a support path designed for lost-proof scenarios, with matching permissions and verification steps.

Do not automatically re-attach an old passkey or restore a historical phone number. That device or number may have been lost, transferred, or the very cause of the incident.

### Session revocation must take effect server-side

Deleting cookies in one browser does not revoke copies of the session held elsewhere. OWASP requires session invalidation to be enforced server-side. See [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

If the architecture has latency from caching or self-contained access tokens, define which actions remain allowed during that lag window. Steps like changing recovery channels or adding authenticators require state freshness checks proportional to risk.

The account owner successfully signing back in proves only part of recovery. Confirm that exposed privileges have lost effect and unauthorized changes no longer leave a backdoor.

## 10. User communication and internal coordination

Notifications should accurately state what is known, protective actions taken, and what the user should do next. Avoid claiming "your account is completely safe" while revocation actions remain pending.

Example for a confirmed suspicious change:

```text
We detected an authentication method change on your account
that requires verification.

Related recovery privileges have been restricted while we investigate.
Please open the official app or your bookmarked service address
to continue the security process.

Do not share passwords, OTPs, recovery codes, or recovery links
via email, phone, or chat.

Support reference: IR-EXAMPLE-204
```

The reference code is for correlation only and grants no authority. Actual wording must reflect containment already in effect; if part is still pending, state so clearly.

Notifications should not be sent solely to an address newly added during the suspicious window. Channel selection must rely on trust assessment and service notification policy.

Internal roles can be divided:

| Role | Illustrative responsibility |
| --- | --- |
| Incident commander | Prioritize decisions, track scope and unknowns |
| Auth/recovery team | Explain grants, epochs, sessions, and credential change paths |
| Platform team | Check consistency, storage, deployments, and infra issues |
| User support | Intake reports and guide users via approved procedures |
| Evidence custodian | Manage data sources, access controls, and extracts |

Do not broadcast full logs or identity verification details to every participant. Each role needs only the data required for its responsibilities.

## 11. Remediating according to the actual root cause

Incident response does not end at revoking tokens. The mechanism enabling the incident must be stopped from persisting.

| Confirmed root cause | Appropriate remediation |
| --- | --- |
| Non-atomic two-step check-then-write | Coordinate privilege consumption and credential change with transactions or suitable conditional writes |
| Marking used only in RAM | Move privilege decisions to state enforced across all instances |
| Older instances skipping purpose or epoch checks | Control deployment paths and retire non-compliant handlers |
| Cache or replica deciding privileges from stale data | Route sensitive decisions to a source with required consistency |
| Source token spawning multiple recovery sessions | Bound both the privilege exchange and the target privilege lifecycle |
| Retries of the same operation re-executing | Add idempotency semantics and coordinate operation records with effects |
| Tokens exposed in logs or support tools | Close exposure source, handle exposed privileges, change observability |
| Backup restore reactivating old grants | Handle grant validity and security generations in data recovery procedures |

Reducing TTL only narrows the time window. It does not fix two requests consuming a token within the same millisecond.

Switching from random tokens to signed JWTs also does not automatically solve reuse. The "already used" or "no longer authorized" property still must be enforced by the corresponding architecture.

Do not place blocks only in the UI. A button disabled after the first click does not stop another client from calling the API.

## 12. Criteria for returning the recovery flow to service

An illustrative design may require evidence for these points before lifting restrictions:

- Execution paths no longer accept consumed or revoked privileges.
- Rules are active across all in-scope instances and API paths.
- Affected intermediate privileges, sessions, and refresh grants are handled or remaining limits documented.
- No fallback configuration remains that skips state checks when the authoritative store fails.
- Confirmed compromised accounts have a trusted recovery path.
- Token exposure sources are addressed if relevant to the incident.
- An owner is assigned to monitor the reopening phase and criteria to re-restrict if needed.

Verifying the effectiveness of changes must occur in environments and procedures approved by the organization. Never replay real user tokens in production merely to prove a fix blocks replay.

Service can be reopened by service scope or account group if architecture allows and residual risk is assessed. Never reopen everything just because one instance was updated.

Also never close an incident merely because alerts went silent. Alerts may go silent because the log pipeline stopped, the endpoint is disabled, or users can no longer reach it.

## 13. End-to-end example: replay in MFA recovery

A service detects two events involving grant G within seconds. A user reports losing their phone and not recognizing a newly appearing passkey.

### Initial facts

```text
11:20:00  G is issued for an MFA recovery flow.
11:21:00  O1 creates recovery session S1.
11:21:01  O2 also creates recovery session S2 from G.
11:22:00  S1 completes recovery.
11:22:10  S2 enrolls an additional authentication method.
```

If these impacts are confirmed, the bug was not only at the final enrollment step. One source token created multiple intermediate privileges, and privilege S2 was not terminated after the first completion.

### Illustrative handling decisions

The response team restricts recovery operations for the account, revokes G along with S1/S2, and handles resulting sessions per policy. At the same time, the team preserves operation and authenticator change histories so no trail is lost.

Disabling the suspected unauthorized method relies on assessment and authorized response procedures, not merely an unfamiliar device name. The person requesting account recovery must be verified independently of the recently altered channel.

Expanded investigation searches for cases on the same service version that created more than one recovery session per grant. Results are divided into confirmed impacted accounts, potentially affected, and insufficient data; never lump everything into a single conclusion.

Remediation must cover both exchanging the token for a session and terminating sessions upon completion. Merely adding an "email token used" flag at the very end of the flow can still leave multiple sessions active in the preceding interval.

## 14. Post-incident report and operational lessons

A useful report must distinguish facts, inferences, and unknowns. Content template:

```text
Incident:
    Affected recovery privilege types and confirmed impact.

Scope:
    Time window, components, and related account groups.
    Confirmed, potentially affected, and undetermined portions.

Root cause:
    Mechanism allowing replay to create additional privileges or impacts.
    Factors that delayed detection or obscured scope.

Response:
    Containment actions, effective timestamps, and owners.
    How legitimate owners were recovered and remaining privileges handled.

Closure status:
    Basis for reopening the service.
    Remaining limitations or risks and who accepted them.

Improvements:
    Architecture, telemetry, support tooling, and process changes.
    Deadlines and owners for each item.
```

A metric like "time to detect" needs a clear baseline: from the first known unauthorized effect or from the first alert. "Time to contain" should reflect when controls took effect at the authorization point, not merely when staff clicked revoke.

Do not treat rising blocked-request counts as automatic proof that the system is safer. Also do not treat falling counts as proof the incident ended. Metrics must connect to privilege enforcement and legitimate usability.

The essence of replay incident response is answering with evidence: **which privileges were used, which effects occurred, which privileges remain active, and what prevents their continued abuse**.

## References

- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management](https://csrc.nist.gov/pubs/sp/800/61/r3/final): governance context and incident response coordination.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): event data, interaction correlation, and excluding secrets from logs.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): account recovery under suspected compromise.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): server-side session lifecycle management and invalidation.
