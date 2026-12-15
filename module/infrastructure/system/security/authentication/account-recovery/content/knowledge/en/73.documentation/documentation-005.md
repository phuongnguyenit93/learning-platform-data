# Recovery incident runbook — Account recovery incident response runbook

## 1. Purpose and how to use

A **Recovery incident runbook** is the operational playbook guiding on-call responders through an incident involving account recovery flows. Documentation must enable responders to know when to activate, what to verify, who holds decision authority, which actions are permitted, and what evidence proves actions achieved their objective.

Within the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, scope includes recovery for lost passwords, MFA, passkeys, or authentication devices. Incidents may involve risk scoring, single-use tokens, identity verification, anti-abuse, authenticator replacement, and session controls.

A runbook is not just a checklist saying `"reset password, revoke sessions."` An incident can leave behind attacker-added recovery addresses, unrevoked support grants, or refresh tokens still working after a password change.

This lesson provides an **annotated runbook template**. All IDs, schemas, roles, severities, and timestamps are examples. Before operational use, organizations must populate real tooling, on-call responders, execution privileges, and service policies.

NIST SP 800-61 Rev. 3 frames incident response within CSF 2.0 risk management, connecting preparation to detection, response, and recovery. The runbook below is one way to concretize that work for account recovery, not a mandatory copy-paste procedure for every organization. [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final)

### 1.1. Document header metadata

An operational runbook should carry metadata such as:

```yaml
runbook_id: RB-ACCOUNT-RECOVERY-INCIDENT
version: example-v1
service: SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY
owner_role: identity-security-owner
primary_responder_role: identity-oncall
incident_commander_role: incident-command
supported_flows:
  - password-recovery
  - mfa-recovery
  - passkey-recovery
  - lost-device-recovery
contact_directory: REQUIRED_BEFORE_OPERATIONAL_USE
approved_admin_tool: REQUIRED_BEFORE_OPERATIONAL_USE
evidence_repository: REQUIRED_BEFORE_OPERATIONAL_USE
last_exercised_at: REQUIRED_BEFORE_OPERATIONAL_USE
```

Do not place secrets, tokens, or unmanaged personal phone numbers inside a broadly distributed runbook. Link to maintained contact directories with proper access control.

### 1.2. Quick-action table

| Phase | Objective | Required record |
|---|---|---|
| Activation | Confirm signal warrants handling | Incident ID, owner, provisional severity |
| Triage | Separate attacks, service faults, and unsubstantiated reports | Known scope, hypotheses, remaining unknowns |
| Containment | Halt ongoing impact within appropriate scope | Actions, targets, approvals, outcomes |
| Eradication | Remove root cause or incident vector | Applied changes and residual risk |
| Recovery | Help legitimate account owners regain access via approved methods | Verification evidence, authenticator and session states |
| Verification | Prove attack path blocked and valid flows work | Specific test/check results |
| Handoff, closure | Leave no dangling work or temporary privileges | Owner, closure criteria, post-incident monitoring |

## 2. When to activate and classify severity

### 2.1. Typical triggers

- User reports a password change, MFA removal, or passkey registration they did not perform.
- A recovery token is reused yet still accepted by the system.
- Discovery of reset links, recovery codes, or bearer tokens entering logs, analytics tools, or tickets.
- Unusual spikes in recovery requests, SMS costs, or email volume.
- Support agent executes out-of-scope exceptions or an agent account shows signs of compromise.
- Old sessions remain accepted after a revocation task.
- Providers deliver notifications to wrong destinations, return conflicting results, or become unresponsive.
- Recovery errors spike or fail completely after a deployment.
- Discovery of binding errors across tenants, accounts, cases, or authenticators.

A trigger does not by itself prove account takeover occurred. Yet responders need not wait for a final conclusion before protecting users when active risk is ongoing.

### 2.2. Illustrative severity matrix

| Severity | Examples | Coordination direction |
|---|---|---|
| SEV-1 | Privileged account compromise, cross-tenant bug, ongoing campaign with multiple unauthorized recoveries | Engage incident command and relevant teams immediately per policy |
| SEV-2 | One or several accounts showing strong compromise signals, token exposure of unclear scope | Identity and security teams coordinate; designate containment scope decision-maker |
| SEV-3 | Suspicious signal or abuse already blocked, no evidence of unauthorized access | Investigate with monitoring and escalation criteria |
| Availability incident | Provider outage or release blocking recovery, no intrusion signs observed | Coordinate operations while continuing security impact checks |

Severities are not static labels. Upgrade or downgrade as new facts emerge, recording the rationale.

Provider outages must not serve as a reason to open bypasses for everyone. Conversely, an ongoing security investigation does not imply shutting down all sign-in and recovery when affected scope may be narrower.

## 3. Roles, decision authority, and action boundaries

| Role | Primary responsibility |
|---|---|
| Incident commander | Coordinates, sets priorities and scope within authority |
| Identity responder | Analyzes recovery, tokens, authenticators, and temporary grants |
| Session/platform responder | Verifies session stores, caches, token issuers, and consumers |
| Security investigator | Correlates events, identifies attack path, manages evidence |
| Support liaison | Receives reports, contacts users through appropriate channels |
| Communications owner | Standardizes internal and external updates |
| Privacy/legal contact | Assesses notification obligations or data issues when needed |
| Scribe | Logs timeline, decisions, actions, and open unknowns |

One person may wear multiple hats in smaller organizations, yet privileges and accountabilities must remain clear. High-risk actions should require independent checks or approvals per policy.

### 3.1. Preconditions before a state-mutating action

Before executing, specify:

```text
incidentId
environment
tenant scope
account/case/authenticator/token-family scope
action
reason
operator
authorization or preapproved playbook reference
expected precondition
verification plan
fallback if partial failure
```

These are operational task details, not a license to expose secrets to everyone in the incident channel.

Use approved admin tooling with RBAC, auditing, and outcome verification. Avoid direct database edits to bypass policy, especially while other services hold caches or separate state.

### 3.2. Things never to do by reflex

- Never ask users to send passwords, OTPs, recovery codes, or private keys.
- Never click a user's reset link `"to inspect it"` and accidentally consume the token.
- Never restore an old address or phone number solely because it appeared in history.
- Never disable all authenticators before understanding scope and legitimate owner recovery paths.
- Never rotate system-wide signing keys just because a single account's token leaked.
- Never delete logs, tickets, or old grants to make data `"clean."`
- Never treat an API `accepted` response as proof an action completed.

## 4. Initial triage: determine what is happening

Milestones like `"first 5 minutes"` or `"first 15 minutes"` should be set by the organization based on capacity and severity. They are coordination targets, not excuses to delay necessary action or universal legal commitments.

### 4.1. Open incident record and establish handling channels

Record signal receipt time, report source, incident ID, and accountable owner. Select protected coordination channels; if chat systems or on-call accounts are suspected compromised, switch to planned backup communications.

Avoid putting full emails, reset URLs, or ID scans in incident titles or broad channels. Use references pointing to access-controlled evidence vaults.

### 4.2. Establish initial boundaries

Answer these questions:

1. Which products, environments, tenants, and recovery flows are affected?
2. Have any authenticator, password, or recovery channel changes completed?
3. Who or which system approved and executed them?
4. Which sessions or tokens were issued post-change?
5. When did signals begin and are they ongoing?
6. Are any deployments, feature flags, policies, or provider changes correlated?
7. Are privileged accounts or sensitive data within scope?

Distinguish `"confirmed"`, `"suspected"`, and `"unknown."` Do not conclude all accounts sharing an IP are compromised; nor treat different IPs as proof of unrelated incidents.

### 4.3. Preserve minimum evidence alongside containment

Capture essential IDs, states, and events prior to mutating actions when feasible. When an account is actively being taken over or impact is ongoing, do not wait for every forensic step to finish before containing.

Record which states emergency actions altered and which facts were not yet captured. A good runbook coordinates both tracks rather than making `"collect all logs"` an absolute blocker.

### 4.4. Branching conditions

```mermaid
flowchart TD
    A[Recovery signal] --> B{Signs of unauthorized access?}
    B -->|Yes or strong risk| C[Takeover and authenticator-change branch]
    B -->|Unclear| D{Token or secret exposed?}
    D -->|Yes| E[Token or secret exposure branch]
    D -->|No| F{Traffic or provider anomaly?}
    F -->|Abuse| G[Abuse and harassment branch]
    F -->|Service fault| H[Availability and provider branch]
    F -->|Insufficient data| I[Investigate with review cadence and escalation criteria]
```

Branches may apply simultaneously. A compromised provider can simultaneously cause availability failures, data leaks, and unauthorized recoveries.

## 5. Investigate and scope with structured data

### 5.1. Inventory to collect

| Data group | What to establish |
|---|---|
| Recovery case | Flow type, timestamps, decisions, policy version, and state |
| Challenge | ID, method, attempt count, issuance and consumption times |
| Token/grant | ID or family, scope, validity, revocation status |
| Authenticator | Internal reference, type, enrollment/removal times, and actors |
| Recovery channel | Changes before/after incident, who acted, which channels remain safe |
| Session | Issued sessions, issuer, token family, and revocation propagation |
| Support | Agent, approvals, exceptions, and admin privileges used |
| Provider | Transaction IDs, delivery states, webhooks, and config changes |
| Platform | Deployments, feature flags, secret/key versions, and related caches |

Keep conclusions grounded in provable data. `"Provider reported delivered"` does not prove the real user read the notice. `"Token accepted"` does not prove the actor is the account owner.

### 5.2. Illustrative per-case read query

Assume the system has a hypothetical ledger table. The query below illustrates investigation logic only, not an existing schema in the project.

Parameters must be bound by authorized tooling; never concatenate strings from chat or reporters.

```sql
SELECT
    event_id,
    recovery_case_id,
    account_ref,
    event_type,
    actor_kind,
    actor_ref,
    reason_code,
    policy_version,
    occurred_at,
    recorded_at
FROM recovery_event_ledger
WHERE tenant_ref = :authorized_tenant_ref
  AND recovery_case_id = :authorized_case_id
  AND occurred_at >= :start_at
  AND occurred_at < :end_at
ORDER BY occurred_at, event_id;
```

When suspecting clock skew or late-arriving records, also query by `recorded_at` with a wider window. Never assert no events occurred simply because a single-clock query returned empty.

If tooling paginates or caps row counts, preserve cursors and record scanned ranges. Do not use a first page of results as proof the entire incident was scanned.

### 5.3. Initial scope aggregation

```sql
SELECT
    event_type,
    COUNT(*) AS event_count,
    COUNT(DISTINCT recovery_case_id) AS distinct_cases
FROM recovery_event_ledger
WHERE tenant_ref = :authorized_tenant_ref
  AND occurred_at >= :start_at
  AND occurred_at < :end_at
  AND event_type IN (
      'RECOVERY_COMPLETED',
      'AUTHENTICATOR_BOUND',
      'AUTHENTICATOR_DISABLED',
      'RECOVERY_CHANNEL_CHANGED',
      'SESSION_REVOCATION_REQUESTED',
      'SESSION_REVOCATION_CONFIRMED'
  )
GROUP BY event_type
ORDER BY event_type;
```

This query assumes event delivery is deduplicated. Case counts per type may overlap; do not sum them as total affected accounts.

After aggregating, investigators must reconcile individual bindings and live states. A `SESSION_REVOCATION_REQUESTED` event lacking a confirmation event is unverified work.

## 6. Branch A — Suspected or confirmed takeover via recovery

### 6.1. Objective

Block unauthorized actors, maintain a controlled recovery path for the legitimate owner, and remove changes providing re-entry paths.

### 6.2. Ordered actions and checks

| Step | Execute within approved scope | Verify |
|---|---|---|
| A1 | Restrict sensitive actions or ongoing recovery when risk requires | State enforced across relevant services |
| A2 | Revoke suspicious active grants, challenges, or recovery requests | Unable to continue or replay those exact objects |
| A3 | Evaluate and revoke sessions/token families in incident scope | Protected resources and refresh endpoints reject old authority |
| A4 | Identify authenticators or channels added by unauthorized actors | Binding evidence exists; avoid arbitrarily deleting valid factors |
| A5 | Verify legitimate owner via approved eligible method | Do not rely solely on recently altered channels |
| A6 | Remove unauthorized changes and re-enroll when permitted | Owner's authenticators, channels, and privileges match verified outcome |
| A7 | Check new sessions, notifications, and postconditions | No identified re-entry paths remain |

A single report can be weaponized to lock someone else's account. Decisions to restrict pre-verification must rely on risk procedures and response authority, with scope and reviewability; never give arbitrary callers power to disable target accounts.

### 6.3. Not just a password change

OWASP notes that a password reset may fail to restore control while an attacker still holds sessions or altered recovery/MFA details. The runbook must therefore examine related security changes and access paths rather than confirming only `"password changed."` [OWASP Forgot Password — Account Recovery After Suspected Compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise)

For passkeys, responders manage service-side credential bindings. Deleting a binding does not prove private keys were erased from user devices or sync ecosystems; the security criterion is that the revoked credential is no longer accepted by the service within the protected scope.

A remaining valid MFA or passkey may aid verification, yet its status must be assessed independently. Never assume every pre-incident authenticator is guaranteed safe.

### 6.4. Stop gates and escalation

Pause re-granting access, maintain account protections, and escalate for review when:

- Account owner cannot be verified via an eligible method.
- Evidence conflicts across sources.
- Support accounts or providers are also found compromised.
- Required actions exceed approved authority or scope.
- Any service continues accepting revoked sessions or authenticators.

Stop gates do not mean abandoning the incident. Assign an owner, protective state, and next steps.

## 7. Branch B — Exposed reset token, recovery code, or secret

### 7.1. First determine what actually leaked

| Discovered data | Significance to evaluate |
|---|---|
| Unprivileged challenge ID | Not a bearer token by itself; may still be sensitive operational data |
| High-entropy token verifier hash | Does not imply immediate usability; evaluate design and read/write scope |
| Live reset URL or raw token | May permit continuing recovery under matching conditions |
| Unused recovery code | Recovery secret likely needing invalidation and controlled re-issuance |
| Token signing private key | May allow forging outside a single case's scope |
| Provider API secret | May affect notification sending, data access, or costs per actual privileges |

Never paste tokens into chat rooms asking `"is this a real token?"` Record evidence location and have authorized personnel inspect inside an appropriate environment.

### 7.2. Stop the leak source and manage exposed tokens

1. Identify source: request logs, traces, analytics tools, referrers, email, tickets, or internal accounts.
2. Restrict access to the leak location and stop ongoing secret logging.
3. Preserve evidence under access control before redacting/cleaning copies per procedure.
4. Determine affected tokens or families, validity windows, and actions already taken.
5. Invalidate required scope via service-enforced mechanisms.
6. Confirm old tokens are rejected without replaying user secrets in unsafe environments.
7. If unauthorized changes occurred, switch or expand to the takeover branch.

Never open reset links in personal browsers or external tools `"to check expiration."` Verify via server-side state and controlled checks.

### 7.3. Opaque tokens vs. self-contained tokens

For opaque tokens, revocation may rely on server-side records or scope generations. Check both caches and actual consumers.

For self-contained tokens, flipping a database flag has no effect if verifiers do not check that flag. Denylists, version/generation bumps, short lifetimes, or trust changes may be required by design. The runbook must state exactly which mechanism the system uses and its maximum propagation latency.

Rotating to a new signing key while still trusting the old key fails to stop forged tokens from a leaked old key. If an incident involves a compromised private key, coordinate issuers, verifiers, key caches, and all token types sharing that key. Scope may extend beyond account recovery.

Do not perform broad key rotation as a reflex for single leaked tokens. Distinguish compromise of one bearer token from compromise of the issuing system.

## 8. Branch C — Request abuse, account enumeration, and harassment

### 8.1. Assess before tightening blocks

Determine whether spikes occur at edge, intake, challenge issuance, or notification dispatch. Simultaneously check client retries, provider timeouts, and policy changes to avoid mistaking operational faults for attack campaigns.

Evidence may include time clustering, endpoint types, method groups, distinct case counts, and notification impact. Never treat an automated `"suspected"` rule label as sole confirmed proof.

### 8.2. Playbook countermeasures

- Rate limits and quotas across dimensions suited to the design.
- Resend deduplication, cost protection, and queue control.
- Step-up verification or routing a behavior cohort to review.
- Prevent response differences from disclosing accounts.
- Throttle a specific origin or pattern with matching evidence while watching side effects.
- Coordinate with providers on traffic, delivery, and abuse signals.

One IP may represent many users behind NAT, corporate networks, or mobile carriers. Broad IP blocks can turn defense into an availability incident.

Never lock an account solely because an outsider sends many reset requests targeting it. Protective actions must avoid creating denial-of-service vectors against target accounts.

### 8.3. Monitoring criteria

Track request volumes and cost, affected case rates, valid recoveries, complaints, backlog, and signs of unauthorized access. A block-rate metric alone does not conclude the incident is controlled.

## 9. Branch D — Provider or release breaks recovery

### 9.1. Distinguish availability faults from intrusion

Provider timeouts, slow webhooks, or buggy releases do not by themselves prove compromise. Investigate further if misrouted notices, invalid webhook signatures, impossible states, or unauthorized config edits appear.

Save provider transaction IDs and observed outcomes. Never forward full payloads containing user data into unapproved external support channels.

### 9.2. Mitigation options

| Situation | Assessment direction |
|---|---|
| Provider slow, unclear if sent | Retry with idempotency and bounds; avoid flooding |
| One method unavailable | Use approved alternative if conditions still hold |
| Release causes validation errors | Consider justified rollback to safe code/config |
| Queue accumulating requests | Manage backlog, expire stale requests, protect quotas |
| No safe recovery option left | Maintain limits, communicate status, coordinate support |

Switching from passkey recovery to a weaker channel merely because another provider is up alters risk. Never enable out-of-policy options without proper decision authority.

Upon recovery, never blindly replay all queued requests. Tokens may have expired, users may have started new cases, or target emails may have changed. Check current state before issuing or re-sending.

## 10. Execution contracts and partial failure handling

A runbook must describe verifiable state changes rather than merely naming an action.

### 10.1. Illustrative job manifest

```json
{
  "incidentId": "inc_demo_20261124_07",
  "actionId": "action_demo_34",
  "idempotencyKey": "incident-action-demo-34",
  "environment": "example-production-scope",
  "tenantRef": "tenant_demo",
  "accountRef": "acct_random_61",
  "recoveryCaseId": "rc_demo_509",
  "operation": "RESTRICT_AND_REVOKE_SCOPED_ACCESS",
  "expectedAccountRevision": 18,
  "authorizationRef": "approval_demo_72",
  "targets": {
    "recoveryGrantRefs": ["grant_demo_11"],
    "authenticatorRefs": ["auth_demo_suspected"],
    "sessionFamilyRefs": ["family_demo_26"]
  },
  "reasonCode": "SUSPECTED_UNAUTHORIZED_RECOVERY"
}
```

This is sample data for an admin tool, not a deployed endpoint or API. References contain no login-capable secrets.

Real tooling must verify the operator, tenant scope, per-operation permissions, and live state. Never trust `authorizationRef` merely because a client passes an approval-shaped string.

### 10.2. Conceptual execution sequence

```text
Receive authorized manifest
    -> verify scope and preconditions
    -> record execution with actionId and idempotency key
    -> commit restrictions within approved scope
    -> orchestrate revocation operations
    -> record per-target results
    -> verify at privilege-accepting points
    -> mark completed only when postconditions hold
```

If scope, revision, or permissions diverge from the plan, tooling must return structured errors for responder re-evaluation. Never expand from one account to an entire tenant when a target is missing.

### 10.3. Do not equate accepted with completed

| State | What may be concluded |
|---|---|
| `REQUEST_ACCEPTED` | Tool accepted the job |
| `STATE_UPDATED` | One state source updated |
| `PROPAGATING` | Dependent components not yet fully verified |
| `PARTIAL` | Some targets succeeded; others failed or unclear |
| `VERIFIED` | Postconditions verified within scope |
| `FAILED` | Error needing handling; must not be treated as success |

A revoke call may succeed at the session store while an API cache still accepts old authority. The runbook must record which services were checked, method, time, and remaining limits.

OWASP emphasizes server-side session invalidation and lifecycle management; clearing client cookies does not prove a session ended. In this runbook, verification evidence must come from actual privilege-accepting points. [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)

### 10.4. Retries, races, and rollback boundaries

If a responder re-invokes the same action after timeout, tooling should return or resume the existing execution via idempotency. Do not trigger a second authenticator mutation simply because no response arrived.

Consider in-flight operations: a refresh request or authenticator enrollment worker may have read state pre-revocation. Versioning, fencing, or transactions must stop them from committing new privileges contradicting active decisions.

Code or config rollbacks must never downgrade security generations, lift active revocations, or restore old grants from backups. If a containment measure causes side effects, design a targeted remediation within approved scope instead of rolling back all security state.

## 11. Restoring access to legitimate owners

### 11.1. Choose a trustworthy basis

NIST SP 800-63B-4 describes account recovery and conditions for recovery methods, including documenting risk-based alternative methods and recovery notifications. When applying this guidance, responders must follow the full service profile rather than inventing a new method mid-incident. [NIST SP 800-63B-4 — Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery)

The runbook must point to organizationally approved options and state their conditions. Without enough evidence linking the requester to the account, maintain protections and escalate; never re-grant access merely because an incident dragged on.

An address changed during the suspicious recovery itself should not be the sole verification basis. An old address is not automatically safe either: it may have been lost or changed legitimately.

### 11.2. Inventory before reopening

After verification, inspect with the legitimate owner or via an authorized workflow:

- Current authenticators and changes inside the incident window.
- Associated emails, phone numbers, and recovery contacts.
- Recovery codes, pending challenges, and open cases.
- Sessions, refresh token families, and trusted devices.
- Linked API tokens or app grants if relevant to the incident.
- Sensitive business actions executed using incident-derived access.

Do not assume every API token or linked app was compromised. Evaluate grant paths and impact scope, then record the decision.

### 11.3. Recovery sessions vs. full sessions

During restoration, grant only step-necessary privileges as designed. A recovery session for re-enrolling an authenticator must not implicitly read all data or alter billing.

Upon completion, use approved sign-in and authentication mechanisms to grant ongoing access. Avoid binding new sessions to suspected contexts or inappropriately reusing pre-authentication session IDs.

Outcomes must clearly show which conditions completed, which remain pending, and which limits stay active.

## 12. Preserve evidence and timeline

### 12.1. Record timelines by event and certainty level

An illustrative entry:

```json
{
  "incidentId": "inc_demo_20261124_07",
  "entryId": "timeline_demo_18",
  "observedAt": "2026-11-24T02:12:00Z",
  "occurredAt": "2026-11-24T02:08:00Z",
  "classification": "CONFIRMED_FACT",
  "summaryCode": "UNRECOGNIZED_AUTHENTICATOR_BOUND",
  "evidenceRefs": ["ev_demo_91"],
  "operatorRef": "responder_demo_05"
}
```

Use UTC or explicit timezones. Keep event occurrence time, system record time, and responder observation time distinct. When source clocks skew, document it rather than forcing a falsely exact timeline.

Classifying entries as `fact`, `hypothesis`, `action`, or `decision` prevents readers from mistaking initial theories for final conclusions.

### 12.2. Evidence to retain under control

- Event metadata and pre/post-change states.
- Relevant policy, config, and release versions.
- Decisions, approvals, grants, and execution IDs.
- Provider outcomes and consumer-side verification results.
- Handoff records and approved notifications.
- Export manifests, checksums, and authorized recipients.

Checksums help detect content alteration, yet do not prove provenance if both file and checksum can be modified. Protect repositories and access audit trails accordingly.

Never copy full identity documents, reset links, or session tokens into timelines. If a sensitive artifact must be kept for investigation, use an appropriate restricted repository with defined retention and disposal per policy.

## 13. Communication during and after the incident

### 13.1. Internal updates

A short template:

```text
Incident: <incident-id>
Severity/status: <current level and phase>
Known impact: <confirmed scope>
Unknowns: <undetermined areas>
Containment: <completed, pending, unverified>
User impact: <effects and support path>
Next action/owner: <tasks, accountable owners>
Next update: <timestamp or trigger condition>
Evidence: <access-controlled references>
```

Avoid claiming `"fully contained"` while unverified services remain. If scope is shifting, label numbers provisional.

### 13.2. User notifications

Notifications must come from official channels, clearly stating recommended user actions and contact paths. Never ask users to send secrets or install unfamiliar tools for `"urgent verification."`

Illustrative copy:

> We are handling a security change related to your account. Certain features may be restricted during verification. Please open our official app or support page as you normally do. We will never ask you to share your password, OTP, or recovery codes via phone calls or messages.

Not every incident uses identical copy. Tailor content to confirmed facts, safe channels, and organizational communication procedures.

### 13.3. Notification obligations

Contact designated roles to determine applicable obligations, recipients, content, and deadlines. Never infer a universal legal deadline merely from language or severity labels.

The runbook should define escalation paths and decision owners rather than forcing technical responders to guess external obligations.

## 14. Verification before reopening or closing

### 14.1. Negative and positive checks

The runbook needs both:

- **Negative checks:** old or unauthorized access paths are rejected.
- **Positive checks:** legitimate owners or authorized test accounts can complete valid flows.

Seeing login errors alone does not prove old access was blocked; the entire service could be down.

| Condition | Appropriate verification |
|---|---|
| Recovery grant revoked | Status tool and controlled check show continuation fails |
| Consumed token non-reusable | Approved test case confirms replay rejected |
| Old session cannot access resources | Real enforcement points reject old access, beyond UI logout |
| Old refresh token mints no new access | Refresh endpoint and token family show matching state |
| Unauthorized authenticator void | No longer accepted by account per binding and policy |
| Recovery channel changes addressed | Live state matches post-verification decision |
| Valid recovery works | Traverses required steps and receives scoped rights |
| Tenant boundaries preserved | Other tenants' cases and privileges unaffected |
| Required notifications dispatched | Observable status exists; do not infer read without basis |
| Audit still operating | New events appear accurately without secrets |
| Queues and providers stable | Not re-dispatching stale requests outside current conditions |

Never use real user tokens inside unapproved tools or environments for negative checks. Rely on trusted state and pre-designed safe testing mechanisms. If full verification is unavailable, document the limitation rather than marking `PASS`.

Timeouts, DNS errors, or HTTP 500s are not proof access was rejected due to revocation. Separate infrastructure failures from genuine authorization decisions.

### 14.2. Scoped reopening criteria

Cohorts or features may reopen after:

1. Identified attack paths are blocked or governed by approved controls.
2. Security states and postconditions have matching evidence.
3. Valid and unauthorized checks pass.
4. Monitoring and evidence pipelines are working.
5. Watchers and stop conditions are active if signals recur.

It is not always necessary to finish every long-term improvement before restoring service. However, residual risks need clear decisions, owners, and limits.

### 14.3. Incident closure criteria

A closure checklist may include:

- Confirmed scope, impact, and investigation limits documented.
- `PARTIAL` or uncertain tasks completed or formally handed off with assessed risk.
- No unreviewed temporary grants or admin privileges remain.
- Account owner holds safe access per approved decision.
- Related notifications and obligations processed per procedure.
- Evidence resides in proper storage with ownership and retention schedule.
- Post-recovery monitoring window and reopening triggers defined.
- Post-incident review and root-cause fixes assigned owners.

`"No alerts for 10 minutes"` does not prove safety if telemetry is broken or investigative signals lag by days.

## 15. End-to-end scenario: MFA changed after suspicious recovery

Timestamps below are examples in UTC.

| Timestamp | Observation or action | What to avoid |
|---|---|---|
| 02:00 | User reports unrecognized MFA removal | Treating report as final proof or dismissing outright |
| 02:03 | Responder opens incident, identifies tenant/account and source | Pasting reset links into broad channels |
| 02:07 | Ledger shows recent completed recovery, new authenticator, new session | Concluding all old authenticators are compromised |
| 02:10 | Select narrow scope; revoke related grants and sessions per playbook | Turning into out-of-scope tenant-wide action |
| 02:13 | One API still accepts old authority due to cache | Marking containment complete |
| 02:18 | Platform team clears propagation and re-verifies at API | Relying solely on database state |
| 02:25 | Account owner verified via eligible method | Using only the recently changed email |
| 02:35 | Unauthorized changes removed; legitimate owner re-enrolls per flow | Blindly restoring old addresses or devices |
| 02:45 | Negative/positive checks pass and notifications reach expected state | Treating provider `accepted` as user read |
| Afterward | Monitor, investigate root cause, close per checklist | Leaving temporary grants or unowned tasks behind |

In this example, containment is incomplete at 02:13 even though some admin APIs reported success. Evidence at the privilege-accepting point reveals cache belongs in scope.

Root causes might be weak support policy, exposed tokens, or insufficient verification. A runbook should never pre-pick one cause and force every fact to fit it.

### 15.1. If the reporter also appears spoofed

Maintain risk-driven protections already decided, yet do not transfer account control to the reporter. Resolve conflicts through verification and escalation workflows.

Support teams must distinguish `"protecting the account due to risk signals"` from `"verified you as the account owner."` These are two separate decisions.

## 16. Handoff and post-recovery monitoring

A handoff needs:

```text
Incident and current severity
Recipient and ownership acceptance time
Confirmed, suspected, and unknown scope
Actions taken with execution IDs
Targets still PARTIAL or unverified
Active temporary privileges, flags, or restrictions
Required evidence and tool access
Next actions, owners, and review checkpoints
Escalation, reopening, or rollout-halt triggers
Next update timestamp
```

Do not just drop a ticket link and assume the next shift understands full state. Recipients must confirm ownership per organizational operations.

Post-recovery, watch both for recurring unauthorized access and legitimate users remaining stuck. If tighter session protections break recovery entirely, user-impact incidents may not yet be over.

Measured durations need clear definitions: detection time, ownership acceptance, verified containment, service restoration, and owner verification. Never collapse all of them into one `"time to resolve"` number.

## 17. Maintain and drill the runbook

### 17.1. Documentation must keep pace with the system

Review whenever changes occur to:

- Recovery flows or verification methods.
- Token, session, key, and cache architectures.
- Providers, webhooks, or queues.
- Admin tools, RBAC, and approval flows.
- Tenant models and service scope.
- Evidence, communication, or regulatory policies.

Every tool-referencing step needs a maintainer. An outdated command slows response or pushes responders toward uncontrolled manual fixes.

### 17.2. Drill with appropriate data and permissions

Scenarios should cover:

| Scenario | Capability to test |
|---|---|
| Raw reset token appears in logs | Data classification, stopping leak source, scoping revocation |
| Unauthorized MFA removal via support | Correlating approvals, grants, actors, and authenticators |
| Session revoke returns accepted yet cache keeps access | Detecting partial failure and verifying consumers |
| Two responders act concurrently | Idempotency, ownership, and conflict prevention |
| Provider recovers after large backlog | Not re-dispatching expired or superseded requests |
| Identical case IDs in two tenants | Preventing cross-tenant data mixing or impact |
| Release rolled back mid-incident | Preserving security revocations and restrictions |
| Insufficient identity evidence | Escalation path without arbitrary re-granting |
| Telemetry stops mid-incident | Not inferring safety from alert silence |
| Primary on-call unavailable | Locating authorized responders and executing handoff |

Drills improve docs and tooling; do not merely test whether people read the doc.

### 17.3. Post-incident review

Reviews should separate:

- What happened and confirmed impact.
- Why preventive or detective controls fell short.
- Which actions helped and which caused side effects.
- Which runbook parts were missing, wrong, or hard to follow.
- Fixes across code, policy, training, permissions, and monitoring.
- Owners, acceptance criteria, and follow-up windows.

Never use runbook edits to substitute for fixing a code bug. A system accepting consumed tokens needs an engineering fix, not just a line saying `"be careful of replay."`

## 18. Runbook construction exercise

Assume a platform has password, MFA, and passkey recovery; sessions span multiple services and notifications traverse an external provider.

Build a runbook version for a scenario where a reset link was logged into traces and one suspicious recovery case completed. Specify:

1. Trigger, provisional severity, and accountable roles.
2. Data to gather before and during containment.
3. Token, case, account, and tenant scope to assess.
4. How to distinguish one leaked token from a compromised signing key.
5. Admin actions and per-target verification evidence.
6. How to restore the legitimate owner if the recovery channel changed.
7. How to check old sessions and in-flight requests.
8. Handoff details if one consumer remains unverified.
9. Reopening and incident closure conditions.
10. One code or architectural improvement needed post-incident.

A strong submission shows the next responder what to do, which permissions they need, and what evidence proves a step completed.

## 19. References

- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management](https://csrc.nist.gov/pubs/sp/800/61/r3/final): foundation for organizing response within risk management.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): reference for Account Recovery and authenticator lifecycle.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): reference for recovery after suspected compromise.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): reference for session lifecycle and invalidation.

Tables, queries, states, and manifests in this lesson are illustrative operational documentation examples. They must be bound to real tooling, policies, and permissions before governing an incident.
