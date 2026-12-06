# Policy-Driven Provisioning of Channels, Documents, and Update Templates

When an incident is declared, responders need a coordination space, a shared record, and a clear update cadence. Having to create channels, invite the right people, copy templates, build timelines, and write status updates manually during an ongoing outage makes it easy to miss roles, pick the wrong audience, or let information drift across tools. Automation can prepare these elements as soon as an incident is created, based on severity, service, environment, impact scope, and response phase.

This lesson belongs to the **Tools and Automation** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. It guides how to design automation that creates incident channels/bridges, sets up membership and permissions, generates incident documents from templates, prepares audience-specific update templates, maintains cadence, records timelines, and archives artifacts post-incident. The focus is on policy-driven provisioning, lifecycle, idempotency, access control, approval, privacy, auditing, retry/fallback, and testing.

> **Principle:** Channel and document provisioning must help the Incident Commander coordinate quickly, preserve a single authoritative source of truth, and protect the right audiences. Automation can create structures, populate verified facts, and prepare drafts; expanding audiences, publishing sensitive notices, changing severity, and declaring recovery must follow policy and delegated authority.

Tool names, channels, severities, durations, and policies in this lesson are training examples. Slack, Microsoft Teams, Google Chat, Zoom, incident platforms, and document systems have different APIs, permissions, and retention models. Do not apply sample configurations to production without verifying your organization's schemas, connectors, identities, approvals, and policies.

## 1. Three Outputs to Provision Automatically

An incident workflow can provision three types of resources:

| Output | Purpose | Core contents |
|---|---|---|
| **Incident channel/bridge** | Coordinate responders by role | Incident ID, severity, commander, service, bridge links, pinned instructions |
| **Incident document** | Store shared record and timeline | Impact, knowns/unknowns, decisions, actions, evidence, handoff, resolution |
| **Status update templates** | Maintain consistent communications by audience | Internal responders, leadership, support, customers/partners if permitted |

All three outputs must reference the same incident ID and policy version. A chat channel is not the sole official record; chat messages can be edited, retention may be short, and parallel threads often emerge. Likewise, a document does not replace live coordination, and a status update is not a copy of the entire timeline.

## 2. Severity- and Lifecycle-Based Triggers

### 2.1. Do Not Provision Everything for Every Alert

A warning may only require a ticket or dashboard. Provisioning a channel/bridge and incident document is usually tied to incident declaration conditions, severity, or coordination needs.

| Trigger | Channel | Document | Status templates |
|---|---|---|---|
| Informational alert | None | Alert record/ticket | None |
| SEV3, business hours handling | Per team policy | Lightweight incident record if declared | Internal team |
| SEV2 | Incident channel | Full incident document | Internal + leadership draft |
| SEV1 | Urgent channel/bridge | Priority incident document | Internal + leadership + support/customer draft per approval |
| Security/data incident | Restricted channel | Restricted evidence/document template | Audience per security/privacy policy |

Actual severity matrices are defined by your organization. Do not use the above examples as production defaults.

### 2.2. Lifecycle Triggers

- **Declared:** create channel, document, incident links, and role placeholders;
- **Commander assigned:** update pinned summary, owner, and contact;
- **Impact expanded:** add service/region context and reassess membership;
- **Mitigating:** open action log, decision log, and status cadence;
- **Monitoring:** switch templates to validation/recovery status;
- **Resolved:** create resolution section, handoff, and post-incident review task;
- **Reopened:** reactivate coordination per policy while preserving previous history;
- **Closed/archived:** lock or archive resources per retention/access policy.

Lifecycle events can arrive duplicated or out of order; workflows must inspect the current state before applying transitions.

## 3. Overall Provisioning Architecture

```mermaid
flowchart TD
    A["Incident declared / lifecycle event"] --> B["Validate event + resolve policy"]
    B --> C["Enrich service, severity, audience, owners"]
    C --> D["Provision channel / bridge"]
    C --> E["Create incident document"]
    C --> F["Prepare status update templates"]
    D --> G["Apply membership, roles, pinned context"]
    E --> H["Write initial facts, timeline, evidence links"]
    F --> I["Populate audience-specific drafts"]
    G --> J["Write resource IDs back to incident"]
    H --> J
    I --> J
    J --> K["Audit, monitor, retry/fallback"]
    K --> L["Lifecycle updates, archive, review"]
```

Provisioning typically runs asynchronously after incident creation so it does not block paging. If the document service or chat API is unavailable, the incident must still be declared and paged on the critical path; provisioning status must show `pending`/`failed` with an owner and retry mechanism.

### 3.1. One Policy Engine, Multiple Adapters

The policy engine decides resource types, templates, audiences, roles, retention, and approvals. Dedicated adapters perform operations against chat, video bridges, document systems, incident platforms, and notification services. Avoid scattering business policy across individual webhooks.

### 3.2. End-to-End Correlation

Preserve incident ID, provisioning job ID, resource ID, policy version, template version, source event ID, and idempotency key. These IDs enable retries without creating duplicate channels or documents.

## 4. Designing Policies by Severity, Service, and Classification

### 4.1. Input Attributes

Policies can depend on: severity and incident type; service ID, service tier, and owner team; environment, region, and tenant scope; security/privacy/data classification; internal/external audience; incident lifecycle state; business hours and communication cadence; legal/customer notification requirements; and retention class and access policy.

Do not let the alert source unilaterally decide total membership or audience. Data from the service catalog, incident system, and policy registry must have clear authority.

### 4.2. Policy Precedence

An example precedence order:

1. Security/privacy restricted policy;
2. Legal/regulatory/customer notification requirements;
3. Severity-specific incident policy;
4. Service/domain-specific policy;
5. General defaults.

If two rules conflict, fail closed toward the more restrictive audience and require owner resolution. Never auto-expand permissions for convenience.

### 4.3. Versioning and Approval

Each policy needs a version, owner, approver, effective date, change reference, and test cases. The incident record saves the applied policy version so a postmortem can explain why a specific channel, template, or audience was chosen.

## 5. Creating the Incident Channel or Bridge

### 5.1. Naming Conventions

Channel names should be short, unique, easy to find, and free of sensitive data. Examples:

```text
inc-2026-042-checkout-sev2
inc-2026-043-data-recovery-sev1
```

Avoid placing customer names, emails, payment references, or sensitive security details in channel names.

### 5.2. Initial Content

The initial pinned summary/message should include: incident ID and record link; current severity and declaration timestamp; service/environment/region; Incident Commander or pending assignment status; primary technical lead and communications/scribe; known impact and unknowns; dashboard/runbook/evidence links; bridge/conference link if provisioned; update rules; and a reminder not to post secrets/PII in chat.

Never assign someone as IC simply because they triggered channel creation. If no commander exists yet, clearly show `pending_assignment` and trigger the assignment workflow.

### 5.3. Private Channels and Audiences

Incident channels often require restricted membership. Add only responders, owners, and stakeholders with a working need. Leadership, support, vendors, and customer communications may require separate channels or bulletins with tailored content.

Do not add the entire company to a SEV1 channel by default. Broad audiences increase data exposure risks and coordination noise.

## 6. Membership and Role Provisioning

### 6.1. Role-Based Membership

| Role | Permissions/needs |
|---|---|
| Incident Commander | Coordinates, pins decisions, and delegates |
| Technical/Operations Lead | Updates investigation and mitigation |
| Scribe | Maintains timeline, decision/action logs |
| Communications Lead | Prepares and publishes updates to permitted audiences |
| Service/Data/Security Owner | Views and contributes within domain scope |
| Leadership observer | Receives appropriate status summaries |
| Support liaison | Receives approved customer-handling guidance |
| External partner | Accesses only controlled shared portions |

Role names depend on the organization. Separate read, write, invite, export, and channel-admin permissions if the platform supports them.

### 6.2. Conditional Member Addition

Membership should be computed from verified ownership/on-call schedules. If a service owner or on-call schedule cannot be resolved, route to a fallback coordinator; do not auto-add people by guessing emails or names.

### 6.3. Revoking and Updating Permissions

When a responder leaves an incident, changes roles, or the incident closes, update membership per policy. Do not delete audit logs or past decisions when removing members. Break-glass access requires a reason, expiry, and auditing.

## 7. Generating Incident Documents from Templates

### 7.1. Why a Separate Document Is Needed

A document is a more durable record than chat and can hold: executive summary; impact, scope, and severity history; timeline; known facts and unknowns; hypotheses and evidence; decisions and approvals; actions, owners, and deadlines; communications log; recovery validation; residual risks and handoff; and resolution and postmortem references.

### 7.2. Templates by Incident Type

Dedicated templates can exist for: service availability/performance; data integrity/recovery; security/privacy; dependency/provider outage; deployment/configuration regression; and customer-impacting business incidents.

A general template provides core structure; specialized templates add required fields. Do not put every sensitive field into a shared generic template.

### 7.3. Initial Content Must Separate Facts from Unknowns

Auto-populate sourced data: incident ID, severity hint/confirmed severity, service, timestamps, alert references, owner, and runbook. Unverified fields must remain `unknown` or `pending`—never prefill guesses.

### 7.4. Templates Must Not Frame Conclusions Prematurely

Include sections for hypotheses, supporting/refuting evidence, and confidence. Avoid default boilerplate such as "root cause is the latest deployment" or "no customers were impacted" prior to investigation.

## 8. Sample Incident Document

```markdown
# Incident INC-2026-042 — Checkout API

## Status
- Severity: SEV2 (confirmed by IC)
- State: Investigating
- Commander: Pending assignment
- Last updated: 10:25 UTC

## Summary
- Symptom: Checkout 5xx elevated in production
- Known impact: Under assessment across regions and journeys
- Unknowns: Tenant count, payment outcome, causal change

## Scope
- Service/environment/region:
- Affected journeys:
- Start/end time:
- Data/security considerations:

## Timeline
| Time (UTC) | Type | Observation / Action / Decision | Actor | Evidence |
|---|---|---|---|---|

## Known facts and unknowns
- Confirmed:
- Unconfirmed:
- Rejected hypotheses:

## Decisions
| Time | Decision | Rationale | Approver | Result |
|---|---|---|---|---|

## Actions
| Action | Owner | Due | Status | Acceptance evidence |
|---|---|---|---|---|

## Communications
- Internal update:
- Leadership update:
- Support/customer update (approval required):

## Recovery validation
- Service checks:
- Data checks:
- Monitoring window:
- Residual risks:

## Resolution and handoff
- Resolution time:
- IC approval:
- Follow-up work items:
- Postmortem reference:
```

This is a training template. Systems may use document sections, custom fields, or forms; preserve the same semantics regardless of storage structure.

## 9. Generating Status Updates by Audience

### 9.1. One Source of Facts, Multiple Renderings

Internal responder updates require technical details, owners, and next actions. Leadership updates need impact, severity, business risk, mitigation, and decisions requiring support. Support updates need user-visible symptoms and approved guidance. Customer/partner updates need verified facts, impact, customer actions if any, and the next update time.

Never send the exact same raw timeline to every audience. Keep facts consistent while tailoring detail level and language to the recipient.

### 9.2. Internal Template

```text
[10:30 UTC] INC-2026-042 | SEV2 | INVESTIGATING

Impact:
- Checkout errors elevated in ap-southeast.
- Exact affected tenant count is still under investigation.

Current status:
- Mitigation candidate is being tested on a limited scope.
- Payment outcomes for timed-out requests are being reconciled.

Next actions:
- Service lead: validate canary.
- Payments owner: reconcile uncertain transactions.
- IC: review scope and next update at 10:45 UTC.

Known unknowns:
- Whether the latest deployment is causal.
- Final customer impact.
```

### 9.3. Leadership Template

```text
Incident: INC-2026-042 | Severity: SEV2
Status: Investigating

Business impact:
Checkout is degraded for a subset of traffic in one region.
The exact customer count is not yet confirmed.

Response:
The response team is testing a bounded mitigation and validating payment outcomes.

Risk / decision needed:
No additional decision is requested at this time.
Next update: 10:45 UTC.
```

### 9.4. Support/Customer Template

```text
We are investigating an issue affecting checkout for some users in a limited region.

Our team is working to restore normal service. If a payment attempt timed out, please check the transaction status before trying again.

We will provide another update by the stated update time.
```

Only use customer-facing templates after authorization from communications/legal/business approvers. Never instruct customers to retry payments if transaction states have not been verified.

## 10. Required Fields in a Status Update

A good update requires: incident ID, severity, and state; timestamp/timezone and update sequence; audience/classification; confirmed impact and scope; ongoing mitigation; known unknowns; next action and owner; next update time; approval state and approver if required; and source facts/version or snapshot reference.

Do not auto-populate "no customer impact", "fully recovered", or "root cause confirmed" without corresponding evidence and approval.

## 11. Update Cadence and Triggers

### 11.1. Policy-Defined Cadence

Cadence can depend on severity, incident type, business impact, and audience. SEV1 typically requires a tighter cadence than SEV3; customer notices may follow a separate schedule. Intervals must be defined in internal policy rather than copying a single generic number.

### 11.2. Event-Driven Updates

In addition to periodic cadences, generate drafts when: severity/scope changes; mitigation starts or fails; data/security impact is confirmed; a customer journey recovers; residual risk emerges; leadership decisions/approvals are needed; the monitoring window completes; or the incident is resolved or reopened.

Do not send updates for every metric fluctuation. Apply materiality rules to prevent spam.

### 11.3. Missed Update Detection

Monitor the `next_update_due` field. If overdue, remind the communications lead/IC and log an overdue event. Do not auto-publish an old message or guess current status just to satisfy cadence.

## 12. Approval Workflows and Publishing Rights

### 12.1. Content Classification

| Content | Handling |
|---|---|
| Internal technical notes | Updated by authorized responders/roles |
| Leadership status | Reviewed by Communications Lead/IC per policy |
| Support guidance | Support owner and communications approval |
| Customer/public statement | Approved by authorized business/legal/comms roles |
| Security/privacy notification | Security/privacy/legal process |
| Regulatory notification | Legal and compliance process |

### 12.2. Draft Does Not Equal Published

Automation can create drafts, store versions, and request approvals. States must distinguish `DRAFT`, `PENDING_APPROVAL`, `APPROVED`, `PUBLISHED`, `REJECTED`, and `SUPERSEDED`.

Do not mark a message as approved merely because a document was created or a webhook succeeded. Store approver, timestamp, version, and approved content.

### 12.3. Preventing Wrong-Audience Publishing

Before publishing, verify audience, channel/list, classification, redaction, incident state, freshness, and approval reference. An internal update must never be automatically forwarded to a customer channel.

## 13. Idempotent Provisioning and Handling Race Conditions

### 13.1. Why Idempotency Is Essential

Lifecycle webhooks can be resent; APIs can time out after channel creation; two workers can process the same event; an incident can be declared and reopened nearly simultaneously. Without idempotency, workflows create multiple channels, documents, or status drafts.

Use a key combining `incident ID + resource type + lifecycle generation`—for example, one primary channel and one incident document per incident generation. For reopened incidents, policy decides whether to reuse resources or create a new generation; do not create a new channel on every state change.

### 13.2. Locks and Compare-and-Set

If multiple workers provision concurrently, use a distributed lock/lease or unique constraint on the idempotency key. Before creating a new resource, check the incident resource registry. When applying lifecycle updates, compare current version/state to avoid applying stale events.

### 13.3. Partial Success

A channel might succeed while the document fails. Track per-resource state: `channel ready`, `document pending`, `templates ready`. Retry only the failed portion; do not recreate resources that already exist.

## 14. Automated Channel and Document Updates

### 14.1. Content Safe for Auto-Sync

Severity/state snapshots; commander/role assignments; confirmed service/region/impact; dashboard/runbook/evidence links; timeline events; `next_update_due`; work item/action references; and resolution/handoff status.

### 14.2. Content Protected from Overwrite

Never overwrite manual IC decisions, recorded hypotheses, approved resolution summaries, published communications, or owner-updated notes. Use append-only timelines, field ownership, and version history.

### 14.3. Preventing Channel Noise

Pin summaries and key links; batch minor updates; do not post individual metric samples. Tag the automation source and event ID so responders can distinguish bot updates from human decisions.

## 15. Retention, Archival, and Post-Incident Lifecycle

### 15.1. When the Incident Is Resolved

Update the channel topic/pinned summary, record resolution time and monitoring results, create postmortem/work items, remind owners of residual tasks, and schedule archival per policy.

Do not archive immediately if the monitoring window has not ended or actions/handoffs are incomplete.

### 15.2. Classification-Based Retention

Security, privacy, customer-data, and regulatory incidents may have different retention/legal holds than routine operational incidents. Channel deletion, document archival, and evidence retention must follow policy; never auto-delete just to tidy up the workspace.

### 15.3. Reopened Incidents

Preserve the prior timeline and record reopen reason, generation, state transition, and owner. If reusing the channel/document, create a new section for the next response; if provisioning new resources, link back to the original incident.

## 16. Security, Privacy, and Access Control

### 16.1. Least Privilege

Use separate integration identities for channel provisioning, document creation, and notifications. Grant only the permissions needed to create resources, invite the right groups, write template sections, and append timelines. Do not grant workspace admin rights just to create channels.

### 16.2. Sensitive Incidents

Security/privacy/data incidents may require restricted channels, document classification, membership approval, export restrictions, and break-glass access. Never copy raw evidence or customer payloads into standard channels.

### 16.3. Secrets and Personal Data

Never put tokens, passwords, cookies, payment data, or PII in channel names, document titles, pinned summaries, or status updates. Use access-controlled evidence references; redact before publishing.

### 16.4. Auditing

Log actor/system identity, resource ID, policy/template version, membership changes, approvals, publications, archives/deletions, and API results. Audit logs must show who added whom, sent what, when, and under which authority.

## 17. Failure Handling and Manual Fallbacks

| Failure | Consequence | Handling |
|---|---|---|
| Chat API unavailable | Cannot create channel | Durable retry, approved fallback bridge, log pending |
| Document API unavailable | Missing shared record | Use incident record fallback, retry document creation |
| Membership lookup fails | Risk of adding wrong people | Fail closed, route to owner/coordinator |
| Template version missing | Malformed document | Quarantine provisioning, use approved fallback template |
| Status generator lacks facts | Unreliable draft | Mark `unknown`, require human review |
| Approval service unavailable | Cannot publish notice | Hold draft as pending, use manual approval path |
| Duplicate lifecycle event | Duplicate resources created | Idempotency key/resource registry |
| Partial provisioning | Some resources missing | Retry only failed parts, show per-resource state |
| Permission revoked | Bot cannot update | Credential alert, owner, and controlled rotation |
| Audit sink unavailable | Untraceable actions | Durable spool; restrict sensitive mutations |

Manual fallbacks require pre-approved templates and storage locations. Record resource ID, actor, timestamp, and sync status to reconcile once automation recovers.

## 18. Provisioning Operations Runbook

1. Confirm incident ID, severity, lifecycle generation, and policy version.
2. Check the provisioning job/resource registry to prevent duplicate creation.
3. Resolve service owner, on-call, audience, and classification.
4. Create channel/bridge per naming, privacy, and membership policies.
5. Create incident document from the appropriate template.
6. Attach incident ID, dashboard/runbook/evidence, and timeline seed.
7. Generate status drafts per audience and cadence.
8. Mark `draft`/`pending_approval`; do not publish without approval.
9. Record resource IDs, results, errors, and `next_update_due` in the incident record.
10. Verify permissions, links, and membership; notify IC/communications lead.
11. As lifecycle evolves, update only permitted fields and preserve version/history.
12. Upon resolution/closure, hand off residual work and archive per policy.

### 18.1. Stop Conditions

Pause provisioning or publishing when: incident identity is unauthenticated; service/audience classification conflicts; membership fails to resolve; template/policy is expired; document contains secrets/PII; approval is missing; duplicate resource mutations rise; audit cannot be written; or lifecycle event is older than current state.

## 19. Example Configuration Policy

Illustrative YAML:

```yaml
policy_version: incident-comms-provisioning-v1

defaults:
  create_channel: false
  create_document: true
  status_updates: draft_only
  unknown_audience: restricted_internal
  require_audit: true

rules:
  - match:
      severity: SEV1
      environment: production
    resources:
      channel:
        enabled: true
        visibility: private
        template: sev1-response-channel
      document:
        enabled: true
        template: major-incident-record
      updates:
        - audience: responders
          template: internal-technical
          mode: draft
        - audience: leadership
          template: executive-summary
          mode: pending_approval
        - audience: customers
          template: customer-status
          mode: approval_required

  - match:
      severity: SEV2
      environment: production
    resources:
      channel:
        enabled: true
        visibility: private
        template: sev2-response-channel
      document:
        enabled: true
        template: standard-incident-record
      updates:
        - audience: responders
          template: internal-technical
          mode: draft
        - audience: leadership
          template: executive-summary
          mode: pending_approval

controls:
  idempotency_required: true
  membership_fail_closed: true
  publish_requires_approval: true
  preserve_history: true
  archive_by_retention_policy: true
```

Real policies require schema validation, precedence, owners/approvers, version pinning, effective dates, environment separation, and test cases. Examples do not prescribe specific production cadences or permissions.

## 20. Sample Structured Status Update

Illustrative JSON of a draft:

```json
{
  "incident_id": "INC-2026-042",
  "update_id": "UPD-004",
  "sequence": 4,
  "audience": "leadership",
  "classification": "internal",
  "severity": "SEV2",
  "state": "INVESTIGATING",
  "as_of": "2026-12-01T10:30:00Z",
  "confirmed_impact": [
    "Checkout errors elevated in one region"
  ],
  "unknowns": [
    "Exact affected tenant count",
    "Payment outcome for timed-out attempts"
  ],
  "mitigation": [
    "Testing a bounded traffic mitigation"
  ],
  "next_actions": [
    {
      "owner_role": "service-lead",
      "action": "Validate canary",
      "due_at": "2026-12-01T10:45:00Z"
    }
  ],
  "next_update_due": "2026-12-01T10:45:00Z",
  "approval": {
    "state": "PENDING_APPROVAL",
    "approver_role": "communications-lead"
  }
}
```

Real status updates must pull facts from authoritative sources, specify the `as_of` timestamp, and never publish while approval remains pending.

## 21. Provisioning Pseudocode

```text
event = receive_incident_lifecycle_event()
validate_signature_schema_and_source(event)

incident = load_authoritative_incident(event.incident_id)
if event.version <= incident.last_processed_version:
    record_duplicate_or_stale_event()
    stop

policy = resolve_policy(
    severity=incident.severity,
    service=incident.service,
    classification=incident.data_classification,
    lifecycle=incident.state
)

job = acquire_idempotent_provisioning_lease(incident.id, event.generation)

channel = ensure_channel_exists(policy.channel, incident, job)
document = ensure_document_exists(policy.document, incident, job)

apply_membership_fail_closed(channel, policy.membership)
populate_document_with_confirmed_facts(document, incident)
append_timeline_and_evidence(document, incident)

drafts = render_audience_specific_updates(policy.updates, incident)
store_drafts_and_approval_requirements(drafts)

record_resource_ids_and_partial_status(incident, channel, document, drafts)
audit_every_mutation_and_notify_incident_commander()
```

The pseudocode illustrates logic, not production code. Each connector needs timeouts, retries, idempotency, permission checks, auditing, rate limits, and fallbacks.

## 22. Pre-Production Testing

### 22.1. Policy/Template Tests

Verify: severity and incident type pick the right template; security/privacy classification restricts audiences; unknown services/teams do not add random members; deprecated template versions are rejected or migrated safely; status generators do not auto-fill unverified facts; and approvals are mandatory for the respective audiences.

### 22.2. Integration Tests

Use a sandbox/test workspace to verify: one incident creates exactly one channel/document per generation; duplicate webhooks do not create duplicate resources; membership matches roles and permissions; channel/document links are written back to the incident; lifecycle updates modify only permitted fields and preserve history; status drafts match audience, sequence, and `as_of` time; pending approvals are never published; API timeouts after partial success are reconciled; archival does not occur before monitoring/handoff gates; and audits log actor, policy/template version, and result.

### 22.3. Failure Injection

Test chat API 429/500, document API timeout after creation, empty membership lookup, unavailable approval service, audit sink outage, deleted template, out-of-order events, reopen generations, and rate limits. Ensure paging/incident declaration is never blocked by provisioning.

## 23. Automation Evaluation Metrics

| Metric | Meaning | Usage |
|---|---|---|
| **Provisioning latency** | From incident declared to resource ready | Track channel/document/drafts separately |
| **Provisioning success rate** | Percentage of resources created properly | Do not count HTTP success alone |
| **Duplicate resource rate** | Duplicate channels/documents | Measure per incident generation |
| **Membership accuracy** | Members match roles/audiences | By security classification |
| **Template completeness** | Required fields populated accurately | Unknowns must be clearly shown |
| **Draft freshness** | Age of status draft relative to facts | Do not publish stale drafts |
| **Approval latency** | Time awaiting approval | Segment by audience/severity |
| **Update cadence adherence** | Percentage of updates on time | Measure overdue items, not spam volume |
| **Access violations** | Wrong person added or data leaked | Track security events |
| **Archive/retention compliance** | Resources stored/deleted per policy | Account for legal hold handling |

Do not optimize update volume. The goal is right people, right information, right time, and full traceability.

## 24. Eight Practice Scenarios

### Scenario A — SEV1 Declared but Channel API Times Out

**Observation:** Incident is created and primary on-call is paged; chat API does not respond.

**Handling:** Do not retry blindly; check resource registry/idempotency, use approved fallback bridge, mark provisioning `pending`, and continue response.

### Scenario B — Non-Scope Users Added to Security Incident

**Observation:** Service catalog returns a broad team, while classification requires restricted access.

**Handling:** Fail closed, restrict membership, alert security owner, audit access, and assess exposure per policy.

### Scenario C — Template Populates Unverified Impact

**Observation:** Generator uses alert count as the number of affected customers.

**Handling:** Convert to `unknown`/labeled estimate; use confirmed impact only after owner verification.

### Scenario D — Customer Update Generated but Unapproved

**Observation:** Draft reads reasonably, but the communications approver has not responded.

**Handling:** Keep in `PENDING_APPROVAL`, do not publish; remind approver per cadence/escalation policy.

### Scenario E — Duplicate Lifecycle Event Creates Two Documents

**Observation:** Webhook retry after timeout creates a second document.

**Handling:** Look up by idempotency key, identify canonical document, keep audit logs, update registry, and handle duplicate per permissions.

### Scenario F — Incident Reopened After Archival

**Observation:** Service fails again after the channel was archived.

**Handling:** Create a new generation/reopen section per policy, preserve prior links and history, and restore proper membership.

### Scenario G — Status Update Overdue with Stale Facts

**Observation:** Scheduler detects `next_update_due` has passed, but the service lead has not updated facts.

**Handling:** Remind IC/communications lead and mark update overdue; do not auto-publish stale content.

### Scenario H — Document Service Unavailable

**Observation:** Channel is ready, but document API experiences prolonged errors.

**Handling:** Use approved incident record/fallback document, save minimal timeline, retry document creation separately, and reconcile later.

## 25. Drills and Postmortems

### 25.1. Six Tabletop Exercises

**Exercise A — SEV1 provisioning.** The team checks channel, document, roles, pinned context, and status drafts against policy target times.

**Exercise B — Restricted security incident.** The team determines audience, access approval, evidence classification, and auditing.

**Exercise C — Leadership/customer updates.** The team creates two distinct versions from the same facts, defining approvals and next update times.

**Exercise D — Partial provisioning.** Channel succeeds while document fails; the team retries only the failed part while preserving idempotency.

**Exercise E — Incident reopened.** The team manages generations, channel/document history, membership, and cadence.

**Exercise F — Uncertain status facts.** The team separates confirmed/unknown, prevents stale updates, and refrains from auto-declaring recovery.

### 25.2. Postmortem Questions

- Did the policy select the right resources/templates/audiences for severity and classification?
- Did channel membership reflect true owners and least privilege?
- Did the incident document separate facts, hypotheses, and unknowns?
- Did status updates have audience, `as_of` time, next update, and approval?
- Did automation create duplicate resources on webhook retries or incident reopens?
- Were partial successes logged and retried individually?
- Did provisioning delay paging/incident declaration?
- Were fallbacks available for chat/document/approval/audit outages?
- Did retention/archival respect legal/security holds?
- Did responders know who the IC, technical lead, scribe, and communications lead were?
- Were metrics tracking provisioning, membership, draft freshness, and cadence?
- Did templates/policies have owners, versions, and test coverage?

Improvement actions require owners, deadlines, and acceptance criteria: policy registry, service catalog, role mapping, template governance, idempotency/resource registry, approval workflows, auditing, retention, manual fallbacks, and periodic tabletops. Focus on system improvements, not blaming individuals.

## 26. Implementation Checklist

- [ ] Triggers for channels/documents/status drafts are defined by severity, incident type, and lifecycle.
- [ ] Policies have owners, approvers, versions, precedence, and effective dates.
- [ ] Security/privacy classification takes precedence and fails closed.
- [ ] Channel naming avoids PII/secrets; resources are created idempotently.
- [ ] Membership relies on verified service ownership/on-call schedules and roles.
- [ ] Commander, technical lead, scribe, and communications roles are clearly represented.
- [ ] Incident document contains impact, timeline, facts, unknowns, decisions, actions, evidence, and handoff.
- [ ] Templates do not infer impact, cause, or recovery.
- [ ] Status updates include audience, sequence, `as_of` time, known/unknown, next action, and next update.
- [ ] Internal, leadership, support, and customer templates are separated.
- [ ] Draft, pending approval, approved, and published are distinct states.
- [ ] Customer/security/regulatory messages follow proper approval workflows.
- [ ] Cadence and event-driven triggers have materiality rules and missed-update alerts.
- [ ] Duplicate/out-of-order lifecycle events do not create duplicate resources or overwrite state.
- [ ] Partial provisioning tracks per-resource status and retries individually.
- [ ] Channel/document updates preserve history and audits.
- [ ] Membership/access is updated and revoked per policy.
- [ ] Retention, archival, reopen, and legal holds are defined.
- [ ] Automation enforces least privilege, secret handling, privacy/redaction, and auditing.
- [ ] Failures have durable retries, fallbacks, and owners; paging is never blocked.
- [ ] Metrics measure provisioning, membership, freshness, approvals, and cadence.
- [ ] Policy tests, integration tests, failure injection, and tabletops exist.
- [ ] Postmortem actions have owners, deadlines, and acceptance criteria.

**Remember:** Automated provisioning of channels, documents, and status updates allows incident response to start in an organized way the moment an incident is declared. Select the right resources by policy, assign the right people and permissions, populate sourced facts, separate drafts from published updates, and maintain cadence and audits. When provisioning or approvals fail, status must remain clearly visible with fallbacks so the team can continue responding safely.
