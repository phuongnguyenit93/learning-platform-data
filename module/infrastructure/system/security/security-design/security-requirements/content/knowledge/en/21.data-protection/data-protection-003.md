# Purpose limitation

## 1. Learning objectives and scope

Within the **Data protection** chapter, purpose limitation answers the question: **to achieve what outcome is data processed, and how does the system prevent use outside that purpose?** An organization might protect its database with encryption, strong authentication, and role-based access control yet still misuse data. For instance, a service granted read access to email addresses to send security alerts transfers that list to an advertising system.

Within module `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS`, this lesson focuses on turning data protection goals and threat models into concrete, measurable, verifiable security requirements. After this lesson, learners can:

- Specify processing purposes clearly enough to define permitted data, operations, principals, and recipients.
- Distinguish technical access permissions from authorization to use data for a specific purpose.
- Link abuse scenarios to requirements, architectural enforcement points, and test evidence.
- Cover APIs, background jobs, exports, derived data, logging, and recovery.
- Define how to revoke processing permissions, govern purpose changes, and measure control coverage.

Requirement IDs, configurations, and time thresholds in this lesson are **illustrative designs for a hypothetical system**, not mandatory deadlines or settings for every organization.

## 2. Understanding purpose limitation properly

### 2.1. A purpose must state the outcome to achieve

A purpose is the business reason for processing data. Descriptions such as “use data,” “analytics,” or “improve the system” are usually too broad for engineers to identify which operations must be blocked.

| Unclear description | Description convertible to requirements | Boundary to express |
| --- | --- | --- |
| Send email | Notify the account owner about a suspicious login | Recipient is the account owner; content is the security event |
| Support users | Resolve open support tickets of learners in an assigned tenant | Requires valid ticket ID and assignment relationship |
| Learning analytics | Compute completion rates by course and week for internal reports | Does not need emails or private conversation content |
| AI training | Train a topic classification model on a separately approved question set | Does not default to using all support tickets |

W3C Privacy Principles states the principle of specifying purposes when accessing personal data or requesting permissions, and limiting use to the stated purposes. This lesson turns that principle into technical constraints for the example. [W3C Privacy Principles, section 2.10](https://www.w3.org/TR/2025/STMT-privacy-principles-20250515/#purpose-limitation).

A clear purpose still needs an owner, approval, and usage conditions suited to the context. Naming a purpose `SECURITY` does not automatically make every operation necessary or permitted.

### 2.2. Related concepts that do not replace one another

| Concept | Core question | Example |
| --- | --- | --- |
| Purpose limitation | What is the data used for? | Email for security alerts is not automatically usable for ads |
| Data minimization | Which data is needed, at what granularity? | Course completion reports do not need email addresses |
| Storage limitation | How long is data kept, under what conditions? | Temporary report files are deleted on an approved schedule |
| Access control | Who may perform which operation on which resource? | Only the alert worker may call the security-notice delivery interface |
| Authorization basis for processing | Why is the processing activity permitted in the applicable context? | Approval records capture the corresponding basis and conditions |
| Consent where applicable | Which user choice permits which activity? | Learner subscribes to an optional newsletter |

Not every purpose relies on consent as its condition. The system must represent the appropriate condition for each activity; a newsletter opt-in must not be treated as permission to use all account data.

Separating “why process,” “which data,” “which operation,” and “which basis” is also reflected in DPV's conceptual model. The DPV Primer is a Community Group report, not a W3C Standard; this lesson references that conceptual separation without requiring DPV implementation. [DPV Primer, section 3.1](https://www.w3.org/community/reports/dpvcg/CG-FINAL-primer-20240801/#structure-of-dpv).

### 2.3. Having read access can still lead to misuse

A support account can read emails and course info to answer assigned tickets. Using that same permission to export a learner list for a sales campaign is a different activity.

RBAC can confirm a user has role `SUPPORT_AGENT`, but it does not prove there is a related ticket, that the fetched data is necessary, or that the recipient is permitted. Access decisions require additional business conditions.

Nor can a policy engine read human intent inside someone's head. It checks trustworthy signals and constrains observable behavior: workflow, job ID, field set, recipients, and outputs. Designs must combine purpose-built interfaces, narrow permissions, and monitoring.

## 3. Running scenario: a learning platform

A learning platform serves multiple organizations; each organization is a `tenant`.

| Data group | Typical content | Initial purpose in the example |
| --- | --- | --- |
| Account profile | `user_id`, `tenant_id`, contact email | Account management and related notices |
| Security events | Login timestamp, event type, device signals | Detect and notify suspicious events |
| Learning progress | Course, lesson, completion status | Display progress and approved reports |
| Support tickets | Ticket ID, request content, assignee | Resolve specific support requests |

Product wants to add a course-promotion newsletter and model training from support tickets. These two proposals must be evaluated as separate processing activities. Data already inside the system does not mean every new purpose is permitted.

The example uses three approved purposes:

| Purpose code | Business outcome | Permitted scope | Out of scope |
| --- | --- | --- | --- |
| `ACCOUNT_SECURITY_ALERT` | Warn account owner of suspicious logins | Send approved alert template to account with valid event | Inserting ads, exporting email lists, sending to other tenants |
| `SUPPORT_CASE_RESOLUTION` | Resolve open support tickets | Assignee reads data portion needed for assigned ticket | Bulk lookup, reading unrelated accounts, training use |
| `COURSE_COMPLETION_REPORT` | Report completion rates by course and week | Process progress within tenant to produce approved aggregate output | Exporting emails, joining ad data, publishing unapproved details |

`NEWSLETTER_DELIVERY` is a proposed purpose not yet activated. Data does not become eligible simply because an administrator adds that string to a request.

## 4. From threat model to requirements

### 4.1. Assets and trust boundaries

Assets include source data, derived data, usage grants, approval records, and decision evidence. CSV files, queue messages, and logs can also hold data or create bypass paths.

Boundaries to examine:

- From browser or client app to API.
- From API to processing services and data stores.
- From message publisher through queue to worker.
- From business services to reporting stores, support platforms, or email providers.
- From backups into restored systems.

Do not treat a communication path as trusted solely because it is on an internal network.

### 4.2. Abuse scenarios

| Risk | Scenario | Consequence | Requirement direction |
| --- | --- | --- | --- |
| R-01 | Client self-declares security purpose to call an email-export API | Leakage and out-of-scope reuse | Bind purpose to identity, workflow, and operation |
| R-02 | Queued job still runs after processing permission is revoked | Continued data use without valid conditions | Check current state at execution time |
| R-03 | ETL copies data while stripping usage restrictions | Analytics store opens access for new purposes | Preserve lineage and enforce policy at the destination |
| R-04 | Support agent uses valid permission for bulk export | Insider privilege abuse | Ticket-scoped permissions, field and operation limits |
| R-05 | Logs capture ticket contents and are used for model training | Uncontrolled shadow data store forms | Constrain log contents and govern log purpose |
| R-06 | Old backup resurrects revoked permissions | Changes made after backup time lose effect | Reconcile current state before enabling processing |
| R-07 | Email provider reuses data for its own products | Loss of control after sharing | Limit recipient, config, payload, and evidence |

The threat model includes both intentional abuse and mistakes: shared service accounts, misconfigured buckets, ad-hoc pipeline sources, or alert templates containing advertisements.

## 5. Purpose catalog and data-use contracts

### 5.1. Profile of a purpose

The purpose catalog is a versioned source of definitions. Each profile should describe:

| Element | Content to specify |
| --- | --- |
| Identifier, version | Stable ID; version increments when scope or conditions change |
| Business outcome | Why processing is needed, who benefits, expected result |
| Owner, approval | Who is accountable; which record authorizes activation |
| Data, sources | Datasets, permitted fields, origin, and granularity |
| Principal, context | Services, roles, tenant, workflow, ticket, or related event |
| Operations | Collect, read, transform, send, export, delete within defined scope |
| Recipients, outputs | Target destination, result form, sub-processors, re-sharing conditions |
| Current conditions | Validity, approval status, user choices where applicable |
| Lifecycle | Usage duration, retention, handling when purpose ends |
| Evidence | Authorization decisions, lineage, policy version, tests |

The catalog does not replace dynamic states such as a ticket just closing or an account withdrawing a preference. Those states must be checked separately from authoritative sources.

### 5.2. Illustrative configuration

The following YAML expresses the design in this lesson, not a standard format or runnable project config:

```yaml
purpose_id: ACCOUNT_SECURITY_ALERT
version: 3
state: ACTIVE
owner: identity-security-team
approval_ref: APR-SEC-042
outcome: Notify account owner of suspicious login event
trusted_workflow: suspicious-login-alert
allowed_principals:
  - security-alert-worker
allowed_sources:
  - account-contact
  - verified-security-event
allowed_fields:
  - user_id
  - tenant_id
  - contact_email
  - security_event_type
  - event_occurred_at
allowed_operations:
  - send_approved_security_notice
recipient_rule: affected_account_owner
output_template: security-alert-v2
export_contact_list: false
marketing_content: false
preconditions:
  - authenticated_workload_identity
  - matching_tenant
  - verified_event_belongs_to_account
  - processing_authority_is_current
  - purpose_and_resource_grants_are_current
```

Every precondition must have concrete verification logic. For example, `matching_tenant` must compare the authenticated identity against the resource, not merely compare two client-supplied values. A configuration line does not prove the enforcement mechanism exists.

One resource may serve multiple valid purposes. Each relationship and condition must be represented separately; a single `can_process = true` flag cannot distinguish different activities.

## 6. Writing specific, measurable, and verifiable requirements

### 6.1. Requirement structure

A template can be used:

> For **[principal and context]**, when **[triggering operation]**, the system **must allow or deny specified behavior**, within **[data and output scope]**, based on **[trusted conditions]**, with **[thresholds and verification evidence]**.

Specifications must state enforcement points, behavior when decision info is missing, and revocation behavior. A sentence like “the system must comply with purpose limitation” is not sufficient for implementation or acceptance.

| Vague statement | Clearer phrasing |
| --- | --- |
| Use email only for its purpose | Alert worker may only request sending the approved template to the verified event's account owner; no email-list export API exists for the worker |
| Quickly revoke usage rights | After revocation commits, new authorization decisions must use current state; stale decisions must not release new outputs |
| Log thoroughly | Release-gate decisions record principal, purpose, version, outcome, and reason; do not log email or ticket content |

### 6.2. Illustrative requirement set

The word **must** expresses mandatory behavior of the hypothetical system. The 5-minute, 15-minute, and 24-hour thresholds below are assumptions for example acceptance.

| Code | Requirement | Key acceptance criteria |
| --- | --- | --- |
| PL-01 | Every in-scope workflow reading, exporting, or transferring data must reference an active purpose and version in the approved catalog | No registered workflow may deploy with an ad-hoc purpose or inactive profile |
| PL-02 | Enforcement points must bind purpose to authenticated identity, server workflow, and permitted operation; client parameters cannot broaden access | Changing headers, body, or metadata to another purpose does not turn a denied request into an allowed one |
| PL-03 | Prior to access and release, tenant, resource scope, field set, workflow conditions, and recipients must be verified | Cross-tenant access, extra fields, altered recipients, or closed tickets are blocked |
| PL-04 | When current permission status, policy version, or context sources cannot be verified, protected operations must be blocked prior to corresponding access or release | Decision-service outages create no default-allow path; return appropriate error code |
| PL-05 | Jobs must check current permissions before each read batch and each release; on revocation, stop, cancel unreleased outputs, and do not retry with stale permissions | Queued, multi-batch, and retried jobs after revocation stop releasing under old state |
| PL-06 | Derived data, events, and exports must maintain lineage to source, purpose, policy version, and corresponding constraints | Missing lineage or lack of output-purpose approval causes the release gate to deny |
| PL-07 | Allow and deny decisions at the release gate must be traceable; outputs release only after durable decision persistence | No output releases without `decision_id`; audit write failures block release; logs contain no raw business data |
| PL-08 | Adding a purpose, field, recipient, or expanding output requires impact assessment, approval, versioning, and testing before activation | Unapproved or ungated changes cannot be used at runtime |
| PL-09 | Email-sending integration transfers only minimal per-send data; data reuse for the provider's own purposes outside approved scope must be disabled | Payload tests, config checks, and processing records verified; unmet conditions block activation |
| PL-10 | After recovery, schedulers and release gates remain locked until purposes, revocations, and current preferences reconcile with authoritative sources | Restoring an old backup does not rerun jobs for purposes revoked after backup time |
| PL-11 | When a purpose ends, execution permissions are disabled; each data copy is deleted or retained per separate approved schedule and exceptions | Data kept for other purposes cannot be accessed via the ended purpose; temporary copies follow schedule |
| PL-12 | Denials for wrong purpose or unlisted destinations alert within 5 minutes and assign an owner within 15 minutes; registered flows undergo config reconciliation every 24 hours | Synthetic events trigger alerts and assignments on time; config drift is caught during scheduled reconciliation |

PL-07 prioritizes traceability and trades off availability. If a durable local audit buffer is chosen, capacity, access control, forwarding, and full-buffer behavior must be specified. Writing to memory is not durable persistence. When a denial record cannot be written to the audit store, the system must still block and report the failure via independent telemetry.

PL-11 separates revoking usage rights from physical deletion. Data may still serve another purpose or carry separate retention requirements. Retained copies require justification and corresponding access boundaries.

## 7. Placing enforcement points in the architecture

### 7.1. Decision and enforcement

Responsibilities can be split into two roles:

- **Policy Decision Point (PDP):** evaluates trusted context and returns a decision with scope, version, conditions, and validity window.
- **Policy Enforcement Point (PEP):** blocks or allows where data is accessed or crosses a control boundary.

This is an illustrative organization and does not mandate purchasing a dedicated policy engine. Requirements demand that every in-scope processing path have corresponding controls.

```mermaid
flowchart TD
    A[Request or job] --> B[Verify identity and workflow]
    B --> C[Pre-access PEP]
    R[Approved purpose catalog] --> D[PDP]
    S[Current permissions and conditions] --> D
    C --> D
    D --> E{Allow?}
    E -->|No| F[Deny and record evidence]
    E -->|Yes| G[Read permitted data and fields]
    G --> H[Process inside control zone]
    H --> I[Pre-release PEP]
    I --> J[Re-check permissions and persist decision durably]
    J --> K{Conditions met?}
    K -->|Yes| L[Send to permitted recipient]
    K -->|No| M[Block and cancel unreleased output]
```

A PEP only at the API Gateway is insufficient when ETL reads the database directly or workers send data outbound on their own. Database permissions, service identities, network configs, and release gates must prevent bypass paths.

### 7.2. Context must come from trusted sources

```text
principal_id       <- user or workload authentication mechanism
workflow_id        <- approved server routing and configuration
purpose_id/version <- workflow binding to catalog
resource_tenant    <- identified resource
case_or_event_ref  <- verified relationship to account and workflow
requested_fields   <- matched against allowed field list
recipient          <- verified business relationship
current_conditions <- authoritative permissions and preference sources
```

Requests may propose a purpose, but the server must verify alignment with identity and workflow. A message signature proves the sender, not that the sender is authorized for the purpose or to fabricate arbitrary context.

### 7.3. Access decision pseudocode

The following snippet expresses check ordering, not complete code or a project library:

```text
authorize(identity, server_workflow, resource, action, fields, recipient):
    require identity is authenticated

    binding = approved_workflow_binding(identity, server_workflow)
    deny if binding is missing

    purpose = load_current_approved_purpose(binding.purpose_id)
    deny if purpose is missing or not ACTIVE
    deny if binding.version is not accepted by current policy

    state = load_authoritative_current_conditions(resource, purpose)
    deny if state cannot be verified

    require identity is permitted by purpose
    require identity.tenant is permitted for resource.tenant
    require action is allowed for this workflow and purpose
    require fields are a subset of approved_fields(resource, purpose)
    require recipient satisfies the approved recipient rule
    require verified case or event belongs to resource, when required
    require resource grants allow this purpose and action
    require all purpose-specific conditions are satisfied
    require current user choice is satisfied, if required by this purpose

    return scoped_decision(
        identity, resource_scope, action, fields, recipient,
        purpose_id, policy_version, condition_revision,
        decision_id, expires_at
    )
```

Decisions must bind to a specific resource, tenant, action, field set, and recipient. Do not reuse them for another scope. Caches must key on all these dimensions and support invalidation; a key of `role + purpose` alone fails PL-03.

Having `expires_at` alone does not satisfy revocation. Before a protected operation, the enforcer must check whether the decision still rests on the current revision. If the architecture accepts synchronization lag, document that lag and its impact as a separate requirement instead of promising immediate effect.

## 8. Background jobs, revocation, and timing races

### 8.1. Runtime checks

Queue messages should carry resource reference, tenant, workflow, purpose, version, and job ID. Raw emails or ticket contents need not be copied if the worker can read through a controlled gate at runtime.

Checkpoints needed:

1. At job creation: verify requester is authorized to initiate the workflow.
2. When worker starts: verify message origin and current permissions.
3. Before each read batch: check permissions and data scope.
4. Before each release: re-check output conditions and recipient.
5. On retry or dead-letter replay: apply current state as a fresh run.

Valid permission when a job is created does not guarantee validity hours later.

### 8.2. Revocation mid-processing

A reporting job that has read two batches yet loses permissions before release must stop and cancel temporary outputs per the defined mechanism. Finishing computation is not authorization to send the file.

Designs must define the **effective decision point**. For system-controlled release gates, revision checks and command acceptance need to coordinate with revocation for deterministic ordering. Testing must interleave these two activities.

If revocation commits before command acceptance, the command must be rejected. If the gate validly accepts before revocation, that command has entered execution per design; track delivery, cancellation, and completion states separately.

Commands already accepted by an external provider may not be revocable. Requirements must state that boundary, cancellation methods if available, pending-message handling, and transfer-time evidence. Do not promise recalling every sent message if the architecture cannot do so.

### 8.3. Do not conflate processing conditions

If a newsletter relies on optional opt-in, withdrawing opt-in must affect waitlists, caches, jobs, and retries. For security alerts with an independent authorization profile, withdrawing newsletter opt-in does not automatically disable security alerts.

Changes must update the exact relationship between data subject, purpose, scope, and conditions. A global `consent = false` flag can accidentally disable essential functions or lack the granularity to block the right activity.

## 9. Derived data and new purposes

### 9.1. Copying does not erase usage restrictions

Restrictions must be tracked as data moves through CDC, ETL, reporting stores, caches, export files, embeddings, or training datasets. Changing format or column names creates no new usage rights.

Lineage should record source, dataset version, transformation, output purpose, conditions, and owner. When source or conditions cannot be verified, block output usage until assessment finishes.

When joining multiple sources, do not take the **union of purposes** and treat all of them as valid for the result. An output purpose is a candidate only when all involved sources permit the required operation and combined constraints are compatible. Workflows and outputs still require separate approval per PL-08.

### 9.2. Transformation does not automatically grant reuse rights

Replacing emails with hashes or user IDs may still allow record linking, tracking, or re-identification. Do not treat this as proof that data is anonymous.

Aggregation reduces detail, yet small groups, repeated queries, report differencing, and external linkage sources still require analysis. Do not open arbitrary SQL just because queries use `COUNT`. Output release rules must be approved.

If an output with reduced identifiability is approved for a new purpose, records must document the method, assumptions, risk assessment, and permitted scope. An “anonymous” label is not a bypass around controls.

### 9.3. Purpose-change workflow

When wanting to use support tickets for model training, owners must:

1. State the model outcome, required data, and why lower-data alternatives are inadequate.
2. Identify sources, applicable conditions, and permitted scope for each source.
3. Assess new risks: sensitive content, memorization, recipients, and model serving mode.
4. Determine applicable basis, user choices, and safeguards per context; do not assume legacy data qualifies.
5. Approve purpose, workflow, outputs, retention duration, and test criteria.
6. Select only qualifying data; govern training sets, checkpoints, models, and related copies.

This is a data protection requirement change in the development lifecycle, not merely an ETL query edit.

## 10. Logging, recipients, and recovery

### 10.1. Logging for verification

Example audit event:

```json
{
  "decision_id": "dec-example-018",
  "request_id": "req-example-032",
  "principal_id": "security-alert-worker",
  "tenant_ref": "tenant-example",
  "resource_ref": "account-ref-example",
  "purpose_id": "ACCOUNT_SECURITY_ALERT",
  "policy_version": 3,
  "condition_revision": 28,
  "operation": "send_approved_security_notice",
  "recipient_type": "affected_account_owner",
  "decision": "DENY",
  "reason_code": "RESOURCE_PURPOSE_GRANT_REVOKED",
  "occurred_at": "2026-01-01T00:00:00Z"
}
```

Do not log access tokens, emails, ticket contents, or full payloads just to prove a decision. Reference IDs and audit metadata can still relate to individuals; apply separate permissions, purpose, and retention.

Distinguish decisions from execution outcomes. `ALLOW` does not prove an email was delivered. Delivery events must reference `decision_id`, record status, and reconcile with the release gate or provider. Restricting modification/deletion and detecting tampering strengthen evidence reliability.

When the audit store fails, independent operational telemetry is needed to detect the outage and blocked flows. One cannot rely solely on records inside the failing store itself.

### 10.2. Limit sharing with recipients

Email providers should receive only the destination address, minimal template data, and a correlation ID. Do not send full learning profiles for an alert.

Specify recipients, configurations, retention scope, reuse rights, sub-processors, and service termination procedures. Processing agreements and config checks are part of the evidence; they do not replace payload controls.

After sharing, visibility is limited. Risk registers must record remaining provider dependencies. A successful HTTP response does not prove the recipient used data solely for the intended purpose.

### 10.3. Recovery must not restore stale permissions

Backups may hold old catalogs and permissions. Before enabling jobs and integrations:

- Keep schedulers and release gates locked.
- Fetch current revocations, purposes, and user choices from an authoritative source protected outside the old restore scope, or reconstruct from trusted history.
- Reconcile policies, permissions, queued jobs, caches, and ineligible data copies.
- Run verification checks blocking ended or revoked purposes.
- Open only after successful reconciliation evidence.

If current-state sources are also lost or unverifiable, PL-04 and PL-10 require keeping the corresponding operations locked. Restoring data files alone is not enough to restore processing authority.

## 11. Traceability from risks to tests

### 11.1. Traceability matrix

| Requirement | Risks | Enforcement point or mechanism | Acceptance evidence |
| --- | --- | --- | --- |
| PL-01 | R-01, R-03 | Catalog, workflow deployment gate | Workflow list, approvals, reference-check results |
| PL-02 | R-01, R-04 | API, workload auth, workflow mapping | Purpose-spoofing and wrong-identity tests |
| PL-03 | R-01, R-04 | Business services, data permissions | Cross-tenant, wrong-ticket, extra-field, recipient-swap tests |
| PL-04 | R-01, R-02 | Pre-read and pre-release PEPs | PDP failure, missing current state, invalid policy tests |
| PL-05 | R-02 | Workers, release gate, retry handling | Revocation at multiple points and job reruns |
| PL-06 | R-03 | Pipelines, catalog, export gate | Lineage; missing-label and incompatible-source tests |
| PL-07 | R-04, R-05 | Durable audit, release-gate reconciliation | Link output to decision; audit failure test, log inspection |
| PL-08 | R-01, R-03, R-07 | Change process, activation controls | Impact assessment, approvals, and pre-deploy test records |
| PL-09 | R-07 | Adapters and provider governance | Payload inspection, config checks, and processing records |
| PL-10 | R-06 | Runbooks, scheduler and export-gate locks | Old-backup drill with post-backup permission changes |
| PL-11 | R-02, R-03, R-06 | Purpose deactivation, retention schedules | Tests for ended purpose, temporary copies, and valid holds |
| PL-12 | R-01 to R-07 | Alerting, triage assignment, flow reconciliation | Alert timestamps, assignment records, and reconciliation outputs |

The matrix helps uncover risks lacking requirements, requirements lacking enforcement points, or criteria lacking evidence. Writing “uses ABAC” in architecture docs does not prove every flow is protected.

### 11.2. Key acceptance cases

| Case ID | Condition and action | Expected outcome |
| --- | --- | --- |
| AT-01 | Valid worker, matching account event, current permissions | Sends only alert template to account owner; decision links to outcome |
| AT-02 | Client attaches security purpose to a contact-export API | Denied; no list or outbound send outside workflow |
| AT-03 | Support agent in same tenant but not assigned to ticket | Cannot read ticket data; returns denial reason |
| AT-04 | Correct role, but resource belongs to another tenant | Blocked before data is read or returned |
| AT-05 | Job created before revocation, runs or retries after revocation | Does not execute using permission snapshot from creation time |
| AT-06 | Revoked after one read batch, before gate accepts output | Blocks next batch; cancels unreleased output |
| AT-07 | Revocation and command acceptance run concurrently | Outcome follows decision point; no new command accepted with revoked revision |
| AT-08 | PDP or current-condition source unreachable | Blocks operation; does not default-allow or use unverifiable cache |
| AT-09 | ETL loses lineage or joins source disallowing output purpose | Blocks release; does not broaden permissions via label union |
| AT-10 | Alert template swapped for one containing ads | Configuration or send attempt is rejected |
| AT-11 | Unable to persist release decision durably | Blocks output; independent telemetry reflects outage |
| AT-12 | Restore old backup after purpose was disabled | Scheduler stays locked until reconciled; old jobs do not release |
| AT-13 | Reporting purpose ends while data still serves another valid purpose | Locks reporting path; only qualifying activities continue |
| AT-14 | Newsletter opt-in withdrawn while account retains separate alert condition | Blocks newsletter; alerts continue only when separate conditions hold |
| AT-15 | Provider enables out-of-scope reuse | Integration remains inactive until conditions are satisfied |

Denial cases must prove **no data or side effects escape**, not merely check API error codes. Use synthetic data and test recipients to inspect output stores, queues, adapters, logs, and send commands.

## 12. Measuring compliance

| Metric | Measurement method | Interpretation |
| --- | --- | --- |
| Purpose coverage | Workflows with valid purpose, owner, approval / total workflows in flow catalog | Example target is 100%; still need to detect unregistered flows |
| Enforcement coverage | Read or export paths with verified PEP / total identified corresponding paths | One missed direct database path can invalidate conclusions |
| Traceability coverage | Outputs reconciled to durable decisions / total outputs observed independently at gate | Do not count `ALLOW` logs alone |
| Revocation effectiveness | New commands accepted under revoked state, evaluated at decision point | Must be 0 after specified revocation point |
| Alert latency | Alert time minus PL-12 event time | Compare against 5 minutes; use synchronized clocks and time standards |
| Triage assignment latency | Assignee assignment time minus event time | Compare against 15 minutes; assignment does not equal resolution |
| Reconciliation freshness | Interval between two successful reconciliations | Must not exceed 24 hours per PL-12; reconciliation failures tracked |

Zero denials could mean normal operation, missing PEPs, or lost telemetry. Cross-check with active testing and independent observation sources.

## 13. Common design mistakes

| Mistake | Why it fails | How to fix the requirement |
| --- | --- | --- |
| Putting purposes only in text policies | Does not constrain APIs, jobs, or exports | Specify enforcement points, conditions, and per-flow tests |
| Trusting client-sent `X-Purpose` | Callers choose reasons with broader permissions | Bind to authenticated identity and server workflow |
| Using purpose `BUSINESS` for all activities | Cannot separate legitimate use from arbitrary use | Split business outcomes and state out-of-scope uses |
| Granting whole-table access and filtering in UI | Exports, jobs, and direct paths still read it | Restrict fields, records, and permissions at service or data layer |
| Checking only at job creation | Permissions change before run or send | Re-check current state at specified checkpoints |
| Using TTL instead of revocation rules | Old state stays permitted during TTL | Specify revisions, invalidation, and decision points |
| Labeling without controlling outbound paths | Labels do not prevent file copies or forwarding | Place PEPs and technical controls at read and release points |
| Treating hashes or embeddings as free-use | Outputs may retain relationships or sensitive info | Evaluate outputs, lineage, and approval scope |
| Deleting all data when a purpose ends | May delete data needed for other valid activities | Separate purpose revocation from per-copy retention schedules |
| Restoring old state and unlocking scheduler | Old permissions and jobs resume running | Lock processing and reconcile before unlocking |

## 14. Applied exercise

The platform wants to recommend courses based on progress and support ticket contents. Product argues they only need the `analytics-reader` account because it already has read access to both sources.

Build:

1. Purpose descriptions with business outcome, owner, sources, operations, recipients, and out-of-scope boundaries.
2. Three abuse scenarios with assets, actors, trust boundaries, and consequences.
3. Five numbered requirements covering access, trusted context, background jobs, logging, and purpose changes.
4. A flow diagram showing blocking checkpoints before source access and before recommendation release.
5. Acceptance cases for valid flow, spoofing, mid-run revocation, missing lineage, and old-backup restore.

Self-check hint: `analytics-reader`'s permissions only prove existing access capability. The proposal must explain why each source is permitted for recommendations, what data is needed, and what conditions must be met before activation. Until conditions for using support tickets are established, do not include that source in the pipeline by default.

A requirement set meeting this lesson's objectives tells implementers where to block, tells testers what to observe, and tells operators how to handle permission changes or system recovery.
