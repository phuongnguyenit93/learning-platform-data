# Managing Versions, Ownership, and Review Schedules for Documentation

A runbook may accurately describe a procedure when written yet become dangerous after a few changes to architecture, access permissions, dashboards, or deployment tooling. An on-call responder opens an old document, runs a command whose parameters have changed, or pages the wrong accountable team. A playbook may still sit in the document repository, yet no one knows who holds approval authority, when it was last drilled, or which content has been superseded. During an incident, these gaps slow decisions and increase the risk of misoperation.

**Managing versions, ownership, and review schedules for documentation** is the capability to keep runbooks/playbooks accurate, easy to locate, owned by accountable parties, and verified throughout their lifecycle. Every document needs a canonical source, traceable versions, an owner accountable for content, and a risk-appropriate review schedule. Significant changes must be reviewed and approved; documents must be verified by opening links, checking permissions, walking through safe steps, or drilling when appropriate. When a document is no longer accurate, it must be fixed, replaced, or retired in a controlled manner.

Managing documentation does not stop at stamping a “last reviewed” date. Opening a page and skimming it without checking commands, owners, dependencies, or executability does not prove readiness. A document with a new version that is never communicated to on-call responders can still cause confusion. The goal is for responders to find the right guidance, know which system it applies to, trust its status, and execute safely within authority boundaries.

This lesson belongs to the **Runbooks and playbooks** chapter of the DEVOPS_INCIDENT_MANAGEMENT module. The module builds service incident management capabilities from detection, impact tiering, and organizing Incident Command to investigation, mitigation, and recovery verification; while practicing emergency communications, blameless postmortems, runbook improvement, and response drills. This content focuses on governance and the lifecycle of response documentation.

## Learning objectives

After this lesson, learners can:

1. Distinguish runbooks, playbooks, policies, procedures, and reference documentation.
2. Select a canonical source and manage versions with change history.
3. Identify document owner, technical reviewer, approver, maintainer, and users.
4. Establish lifecycle states from draft through active, review, deprecated, and retired.
5. Build review schedules based on risk level, rate of change, and consequences of inaccurate guidance.
6. Identify triggers requiring out-of-cycle reviews.
7. Verify accuracy, access permissions, links, commands, dependencies, and executability.
8. Link versions, change records, incidents, and drill results.
9. Announce changes and prevent responders from mistakenly using outdated documents.
10. Measure freshness, coverage, review compliance, and documentation usability.

## 1. Runbooks and playbooks must be managed as operational controls

Runbooks/playbooks are part of the incident response system. When responders follow instructions, documentation can directly impact traffic, data, access permissions, infrastructure, and customers. Therefore, documents require owners, change processes, verification evidence, and retirement mechanisms.

### 1.1. Distinguishing document types

| Type | Purpose | Typical contents |
|---|---|---|
| Runbook | Guides handling a specific operational condition | Conditions, diagnostics, action steps, verification, rollback/escalation |
| Playbook | Coordinates a multi-workstream situation or incident category | Triggers, roles, decision points, communications, handoffs |
| Procedure/SOP | Repeatable standard workflow | Sequence, roles, approvals, and mandatory records |
| Policy | Authoritative rules and principles | Scope, obligations, authorities, exceptions |
| Reference | Lookup information | Architecture, dependencies, service maps, schemas, contacts |

A playbook can link multiple runbooks. For example, a “Regional service outage” playbook coordinates the IC, communications, and decision points; separate runbooks guide checking DNS, traffic shifting, database failover, or queue recovery.

### 1.2. Documentation is part of the control chain

An alert only translates into a good response if the recipient has appropriate, accessible guidance and authority to execute it. An outdated runbook can turn a good alert into a dangerous action. Consequently, documentation quality affects:

- Time from alert to first action.
- Consistency across on-call shifts.
- Handoff capability across teams/services.
- Risk of destructive or unauthorized actions.
- Recovery and verification capability.
- Onboarding and drill effectiveness.

### 1.3. Do not use documentation to substitute for authority

A runbook may describe steps to fail over, revoke credentials, or restore backups, yet that does not grant execution authority. Every impactful action must clearly state prerequisites, approval/authority, blast radius, stop conditions, and verification. If authority depends on another policy, link to the canonical source rather than reinterpreting it differently.

## 2. Selecting a canonical source and managing copies

Every document needs a defined canonical source. This may be a version-controlled repository, an internal knowledge base, or a documentation system with audit/version history. The exact tool depends on the organization; the principle is that users know which copy is authoritative.

### 2.1. A canonical source must guarantee

- A stable document identifier.
- Version/revision and change history.
- Owner and lifecycle status.
- Edit, review, and approval permissions.
- Links accessible from incident channels/on-call accounts.
- Ability to view prior versions and restore content when needed.
- Mechanisms to announce new versions or deprecated status.

### 2.2. Avoid competing copies

Do not maintain one copy in the wiki, one in a repository, one PDF sent over chat, and one copy inside a ticket without synchronization rules. If exports or mirrors are needed:

- Explicitly state the canonical source.
- Mark copies as generated/read-only.
- Display version and export timestamp.
- Do not edit content in mirrors.
- Provide a way to recognize when a mirror is outdated.

### 2.3. Durable links

Alerts and incident templates should point to stable URLs/IDs of documents. Avoid linking to preview builds, temporary files, or a commit that no longer fits production. If pinning a version for a release or migration is needed, explicitly document applicability conditions and how to transition to the new version.

### 2.4. Discoverability

On-call responders must be able to find documentation by:

- Service and component name.
- Alert name or failure mode.
- User journey name.
- Common symptom keywords.
- Incident type or dependency.
- Links from service catalogs/incident tooling.

Documents titled only with internal codes or author names are hard to find during emergencies.

## 3. Identifiers and minimum metadata

A document needs enough metadata for users to determine whether it applies to the current situation.

### 3.1. Fields to include

| Field | Meaning |
|---|---|
| Document ID | Stable identifier that does not change with title |
| Title | Name describing symptom/service/task |
| Document type | Runbook, playbook, procedure, or reference |
| Service/component | Technical/business scope |
| Environment/region | Production, staging, region, or applicability scope |
| Owner | Person/role accountable for content |
| Reviewer/approver | Review and approval roles |
| Version/revision | Current edition |
| Status | Draft, active, review due, deprecated, retired |
| Created/updated | Creation and modification timestamps |
| Last reviewed | Most recent content review |
| Next review due | Next scheduled review deadline |
| Criticality | Risk level if content is inaccurate or stale |
| Dependencies | Related policies, dashboards, scripts, runbooks |
| Change history | Summary and rationale of changes |

### 3.2. Distinguishing updated and reviewed

`updated_at` is when content changed. `last_reviewed_at` is when the owner/reviewer verified the document remains accurate within its defined scope. These two fields are not necessarily identical.

A document may require no edits after a review. In that case, record the review result and reviewer; do not pretend the document changed just to bump a timestamp.

### 3.3. Applicability scope must be clear

For example, a failover runbook may apply only to clusters with synchronous replication and fencing enabled. Without stating this prerequisite, responders may misuse it on another cluster. Explicitly state:

- Supported versions/architecture.
- Regions/environments.
- Dependencies and replication modes.
- Required permissions.
- Non-applicable cases.

## 4. Version management

Versioning helps readers know which content is in effect, what changed, and allows reverting to prior versions if bugs are found.

### 4.1. Choosing a versioning strategy

You may use one of the following:

- **Revision number:** v1, v2, v3; simple for internal documents.
- **Semantic-style version:** MAJOR.MINOR.PATCH when distinguishing incompatible changes, additions, and minor fixes.
- **Repository commit/tag:** commit hash or release tag as traceability source; display a human-readable version for responders.

Organizations are not forced to use SemVer for docs. What matters is a clear rule applied consistently so everyone knows which version is active.

### 4.2. Illustrative Semantic-style convention

| Change | Illustrative version | Example |
|---|---|---|
| MAJOR | 1.x → 2.0 | Changed failover sequence or authority; old steps no longer safe |
| MINOR | 1.2 → 1.3 | Added branch for a new failure mode |
| PATCH | 1.2.1 → 1.2.2 | Fixed typo, link, label, or clarified wording without altering behavior |

This is an illustrative convention. If a “wording fix” alters command behavior or decisions, classify it by actual risk rather than calling it a minor patch.

### 4.3. Document version vs. system version

A runbook may apply to service version 4.x while the document itself is at revision 7. Record these two pieces of information separately:

- Document revision: version of the document.
- Applicability: service/cluster/config versions supported by the document.

Do not use a single version field for both.

### 4.4. Change log

Each significant change should record:

- Revision.
- Date.
- Author.
- Reviewer/approver.
- Reason.
- Change summary.
- Related failure mode or incident.
- Migration/deprecation notes.

Change logs should describe operational impact on responders, e.g., “Added replication fencing verification before promote”, rather than just “updated content”.

## 5. Documentation change workflow

Runbook/playbook changes should follow a lightweight yet traceable process.

### 5.1. Basic steps

1. Create a change request from an incident, postmortem, drill, service change, or scheduled review.
2. Identify affected documents, owners, and impact scope.
3. Edit content in the canonical source.
4. Peer review by someone who understands the service and someone who understands operational workflows.
5. Verify commands, links, permissions, dependencies, and prerequisites.
6. Approve per criticality/authority.
7. Publish new version and record change log.
8. Notify document users and update dependent links.
9. Re-verify in an appropriate environment or drill.

### 5.2. Emergency changes

During an incident, fixing an inaccurate step or adding a hazard warning quickly may be necessary. When an emergency documentation process is permitted:

- Clearly mark it as an emergency change.
- Designate an authorized approver.
- Attach timestamp and applicability scope.
- Specify which old steps must no longer be used.
- Notify active incident responders directly.
- Set a post-review deadline to complete checks and change logs.

Do not let temporary edits become permanent guidance without review.

### 5.3. Reviewing changed content

Reviewers must inspect:

- Technical accuracy.
- Safety and authority.
- Clarity for an on-call responder who is not the author.
- Preconditions and stop conditions.
- Impact on dependent runbooks/playbooks.
- Rollback/restore capability and verification.
- Consistency with current policies.

A reviewer checking only grammar is insufficient for a runbook containing production commands.

## 6. Defining ownership and roles

Without clear ownership, documents easily go stale when teams rename, writers move on, or service ownership shifts.

### 6.1. Key roles

| Role | Responsibility |
|---|---|
| Document Owner | Ultimately accountable for accuracy, scope, review schedule, and status |
| Technical Maintainer/Author | Updates technical steps, commands, telemetry, and dependencies |
| Operational Reviewer | Verifies usability under on-call/incident conditions |
| Approver | Approves changes per policy and criticality |
| Service Owner | Confirms architecture, service boundaries, and ownership |
| Security/Data/DB Owner | Reviews steps affecting access, data, databases, or evidence |
| On-call User | Uses documentation, reports bugs, proposes updates |
| Documentation Steward | Supports taxonomy, metadata, discoverability, and lifecycle |

One person may hold multiple roles on small teams. Even then, owner accountability and authority must remain explicit.

### 6.2. Illustrative RACI

| Activity | Owner | Technical maintainer | Reviewer | Approver | On-call user |
|---|---|---|---|---|---|
| Create/edit content | A | R | C | I | C |
| Technical check | A | R | R/C | I | C |
| Approve critical runbook | R | C | C | A | I |
| Schedule reviews | A/R | C | I | I | I |
| Report doc defects | A | R | C | I | R |
| Retire document | R | C | C | A | I |

RACI is illustrative only; organizations must assign a single accountable owner per activity so people do not assume someone else is responsible.

### 6.3. Ownership belongs to a role, not just an individual name

Metadata should record:

- Accountable team/role.
- Primary contact or group.
- Backup owner.
- Handoff process when an owner leaves the team.

Individual names can help as contacts, but ownership must survive personnel changes.

### 6.4. Domain-based ownership

A playbook may span multiple services. Pick a coordinating owner for the overall playbook and record technical owners for each branch. Do not assume the owner of service A holds authority to approve operations on service B.

## 7. Classifying criticality to set governance requirements

Not every document needs the same cadence or approval rigor. Controls should match the consequences if guidance is wrong.

### 7.1. Example classification

| Criticality | Example | Suggested governance requirements |
|---|---|---|
| Critical | Data restore, payment integrity, security containment, regional failover | Clear owner, domain peer review, approval, tests/drills, and frequent reviews |
| High | Service degradation, queue recovery, deployment rollback | Owner and reviewer, post-change/incident checks, shorter review cycle |
| Medium | Capacity investigation, routine dependency troubleshooting | Owner, version history, periodic and post-change reviews |
| Low | Reference/FAQ with minimal direct impact on operations | Owner, link checks, and change-driven reviews |

This is a reference model; use internal classifications and policies where established.

### 7.2. Risk factors when determining criticality

Evaluate based on:

- Impact severity if guidance is wrong.
- Potential for data loss or irreversible side effects.
- Security/privacy/safety/regulatory implications.
- Blast radius scope.
- Urgency and frequency of use.
- Ability to self-detect errors in the document.
- Reliance on humans or manual operations.

A rarely used document guiding financial ledger restoration still carries high criticality.

## 8. Establishing risk-based review schedules

Review schedules must match criticality, rate of change, and consequences of stale content. Never enforce a single cycle across all documentation.

### 8.1. Reference cadence examples

| Criticality | Reference cadence | Additional conditions |
|---|---|---|
| Critical | Every 3 months | Immediate review after incident, drill, architecture/permission change |
| High | Every 6 months | Review after changes affecting steps or dependencies |
| Medium | Every 12 months | Review when services/APIs/tooling change |
| Low | Every 12–24 months | Check links/owners and review upon changes |

These intervals are design examples for policies. Owners and governance leads must calibrate to risk, compliance requirements, and operational capacity. A critical document may need more frequent reviews; a stable reference may need fewer.

### 8.2. Event-triggered reviews

Do not wait for the scheduled due date when:

- An incident/postmortem reveals inaccurate, missing, or hard-to-use guidance.
- A drill fails or responders cannot complete steps.
- Service architecture, dependencies, or data flows change.
- APIs, CLIs, dashboards, alerts, or scripts change.
- Permission models, IAM roles, or on-call ownership change.
- Backup, replication, failover, or recovery strategies change.
- Security/Privacy/Compliance policies change.
- Service moves regions, tenant models, or deployment platforms.
- Vendors/providers change behavior or contracts.
- Links break, scripts are deleted, or tools become unsupported.

### 8.3. Scheduled reviews vs. post-change reviews

Periodic reviews check whether documentation remains accurate. Post-change reviews check whether content was impacted by a specific change. The two mechanisms complement each other.

For example, a six-month review cycle does not permit waiting six months after a database changes replication modes and renders the failover runbook unsafe.

## 9. Evidence-backed review process

Reviews must verify both content and executability, not merely opening a page and confirming “read”.

### 9.1. Content review checklist

- Are title, objective, and scope still accurate?
- Are service/component and version applicability accurate?
- Are triggers/entry criteria clear?
- Are preconditions, permissions, and approvals accurate?
- Do commands, APIs, parameters, and scripts still exist?
- Do dashboards, alerts, and log queries work?
- Are dependencies/contacts/owners still accurate?
- Are steps properly ordered with clear expected outputs?
- Are stop conditions, rollbacks, and escalations appropriate?
- Does recovery verification measure business outcomes?
- Are data, security, and privacy risks warned against?
- Are links and related documents still valid?

### 9.2. Execution checks

Depending on criticality:

- Read-through walkthrough with a non-author responder.
- Run read-only commands in an appropriate environment.
- Test links and permissions using an on-call account.
- Run scripts in staging/test environments.
- Tabletop exercises covering decision points.
- Controlled game day/failure injection.
- Restore/failover drills per approved procedures.

Never run destructive production actions just to “test a runbook”. Tests require defined environments, authority, scope, stop conditions, and recovery plans.

### 9.3. Recording review results

A review record should include:

- Reviewed Document ID and version.
- Reviewer and date.
- Checked scope/sections.
- Verification method (desk review, command test, drill).
- Result: pass, pass with actions, fail, blocked.
- Findings and action owners.
- Due dates and next review date.

If a review cannot verify a dependency, record `blocked`/`unknown` and create an action item. Do not mark pass merely due to lack of time.

## 10. Document lifecycle states

Use explicit lifecycle states so users know whether they can trust and use a document.

| State | Meaning | Usage |
|---|---|---|
| Draft | Being authored, unapproved | Do not use as production guidance |
| In review | Under review | Reviewer/author workspace only |
| Approved | Approved, awaiting publish or rollout | Not yet active until published |
| Active | Current canonical edition | Usable within stated scope |
| Review due | Reached review deadline | Owner must review; usable per policy and risk |
| Overdue | Past review deadline | Display warning and handle per criticality |
| Deprecated | Superseded or discouraged | Display replacement link and retirement date |
| Retired | No longer in effect | Do not use for response; retain history per policy |
| Archived | Stored for traceability | Read-only, excluded from active guidance |

Do not treat “review due” as synonymous with “invalid”. Policies must specify how overdue critical documents are handled, e.g., requiring owner confirmation before use.

### 10.1. State transitions

Each transition should have criteria:

- Draft → In review: has author, owner, and scope.
- In review → Approved: review passes and critical findings resolved.
- Approved → Active: version published, links and audiences notified.
- Active → Review due/Overdue: deadline reached per policy.
- Active → Deprecated: replacement exists or decision made to discontinue.
- Deprecated → Retired: users transitioned, old links have redirects/notices.
- Retired → Archived: history saved per retention.

### 10.2. Prominently display status

Deprecated/retired documents need a clear banner or metadata at the top of the page. Do not just change status in a registry table while leaving responders opening the old page unaware.

## 11. Managing interdependent documents

Runbooks frequently reference:

- Alert rules and dashboards.
- Scripts/CLIs/APIs.
- Service catalogs and architecture diagrams.
- Access policies/IAM roles.
- Change procedures.
- Backup/restore policies.
- Incident communications templates.
- Dependency or downstream team runbooks.

### 11.1. Dependency map

Record which documents or components depend on each runbook. When an API/CLI/alert changes, you can identify which documents need review.

Examples:

| Changed component | Documents needing review |
|---|---|
| Alert name/label | Alert runbook, dashboard index, incident templates |
| Database topology | Failover, backup, connection troubleshooting |
| IAM role | Access recovery, break-glass, security response |
| Queue consumer group | Backlog, replay, DLQ handling |
| Deployment pipeline | Rollback, canary, release incident playbook |
| Payment provider API | Payment reconciliation, timeout/unknown outcome |

### 11.2. Broken-link and reference checks

Automatable checks include:

- Internal links.
- File/script existence.
- Alert name existence.
- Dashboard UID validity.
- Service owner/contact existence.
- Non-empty mandatory metadata.

Automated link checks do not prove target content is right or that responders have access. Check with real accounts/roles.

## 12. Managing commands and scripts in runbooks

Executable instructions require stricter control than general explanatory text.

### 12.1. Every command needs context

- Purpose.
- Environment/region.
- Preconditions.
- Required role/permissions.
- Read-only vs. mutation.
- Expected output.
- Verification method.
- Risks/side effects.
- Stop conditions.
- Rollback/recovery path.

### 12.2. Separating inspection and mutation commands

Label clearly:

- Read-only inspection.
- Reversible change.
- Potentially disruptive action.
- Destructive/irreversible action.

Never mix read-only queries with delete, promote, revoke, or restore commands in the same block without separation and approvals.

### 12.3. Do not store secrets in documents

Runbooks should reference secret managers or access workflows, never contain:

- Passwords/tokens.
- Private keys.
- API secrets.
- Recovery codes.
- Raw payment credentials.

Define audited access and break-glass per policy.

### 12.4. Version compatibility

Record required CLI/API/schema versions. If a script depends on a service version or flag, explain how to verify compatibility before running. Do not keep old commands simply because they still appear on an archived page.

## 13. Coordinating with change management and releases

A production change can make a runbook obsolete the moment a release completes.

### 13.1. Documentation impact in change requests

Change requests should ask:

- Which runbooks/playbooks are impacted?
- Did alert/dashboard/metric names change?
- Did CLI/API/parameters change?
- Did IAM/permissions change?
- Did rollback/restore procedures change?
- Did service owners/on-call change?
- Which documents must be updated before release?

### 13.2. Documentation as part of Definition of Done

For operationally impactful changes, completion criteria may require:

- Runbooks updated and reviewed.
- Alert metadata/links checked.
- Dashboards and service catalogs updated.
- On-call notified.
- Recovery/rollback paths tested where appropriate.

Not every code change requires editing a runbook. However, the change owner must evaluate impact and record the outcome.

### 13.3. Synchronizing versions and rollouts

If new documentation only applies after a new service version deploys, explicitly state the compatibility window. During mixed rollouts, the runbook must guide how to identify runtime versions and pick matching steps.

## 14. Notifying and training document users

A new version helps little if responders keep using the old copy.

### 14.1. Change notifications

Notifications should state:

- Document ID/title.
- Old and new versions.
- Effective date.
- Changes affecting responders.
- Old steps to discontinue.
- Canonical link.
- Owner/contact for questions.

For critical changes, require acknowledgement or a briefing per policy.

### 14.2. Discoverability in the incident workflow

Link documents from:

- Alert annotations.
- Service catalogs.
- Incident types/templates.
- On-call handoffs.
- Deployment/change records.
- Internal search taxonomy.

Do not require responders to memorize filenames or folder paths.

### 14.3. Training proportional to risk

When a playbook alters roles, decision authority, or operation order, hold a briefing/tabletop. A “documentation updated” email may not suffice for responders to grasp a new workflow.

## 15. Deprecation, replacement, and retirement

Old documents must be handled so they no longer appear as valid choices.

### 15.1. When to deprecate

- Service/component decommissioned.
- Procedure replaced by a new workflow.
- Command/API no longer supported.
- Major architecture or dependency change.
- A new runbook consolidates multiple old ones.
- Document is no longer safe or verifiable.

### 15.2. Retirement workflow

1. Identify replacement or reason no longer needed.
2. Identify users and dependent links.
3. Notify owners/on-call/stakeholders.
4. Add deprecated banner and retirement date.
5. Redirect links where possible.
6. Remove from alerts/service catalogs/active search results.
7. Retain old version read-only per retention.
8. Record decision and approver.

### 15.3. Do not arbitrarily delete history

Old documents may be needed to understand past incidents, changes, or decisions. Retire from operational use while preserving history per retention/access policy. If content is dangerous, place warnings and block execution.

## 16. Review backlogs and handling overdue documents

Review due/overdue documents must be managed as a prioritized backlog, not just a statistical report.

### 16.1. Backlog prioritization

High priority when:

- Criticality is high.
- Document has mutating/destructive commands.
- Service recently changed architecture/ownership.
- Recent incident showed the document was inaccurate.
- Document is referenced by paging alerts.
- Owner no longer exists.
- Policy/compliance deadline applies.

### 16.2. Handling unresponsive owners

- Escalate to service owner/manager per policy.
- Assign a qualified interim owner.
- Flag document as review overdue.
- Add warnings or restrict usage if risk is high.
- Create a time-bound replacement/update plan.

Never auto-extend review dates merely to hit 100% dashboard compliance.

### 16.3. Unused documents

Low usage may mean a document is unnecessary or that users cannot find it. Before retiring, check alert references, rare but critical failure modes, compliance requirements, and drill schedules.

## 17. Measuring documentation system health

Metrics help owners spot documents needing attention and verify whether governance works.

### 17.1. Coverage

- Ratio of critical services with runbooks for primary paging alerts.
- Ratio of incident types with playbooks.
- Ratio of critical runbooks with owner and backup owner.
- Ratio of documents linked canonically from alerts/service catalogs.
- Ratio of commands/actions with prerequisites and verification.

### 17.2. Freshness and review compliance

- On-time review rate by criticality.
- Count of overdue documents by risk.
- Median age of last review.
- Ratio of reviews with evidence/tests.
- Count of broken links and stale references.
- Count of invalid owners/contacts.

### 17.3. Usability

- Time to locate the right runbook in drills.
- Ratio of responders completing tasks per documentation.
- Steps requiring author clarification.
- Instances of wrong version usage.
- Tabletop/game-day findings.
- Post-incident on-call feedback.

### 17.4. Do not optimize vanity numbers

A document reviewed on time without testing does not equal usable. A rarely opened document may still be vital for rare incidents. Evaluate alongside criticality, evidence, and outcomes—not just page views or review percentages.

## 18. Example: managing a database failover runbook

**Hypothetical context:** A database failover runbook is used during production incidents. The database migrates from asynchronous to semi-synchronous replication; IAM roles and dashboards also change.

### 18.1. Risks

- Old promote commands might pick a replica lacking sufficient data.
- Responders lack permissions to view new replication status.
- Dashboard links point to the old cluster.
- Document owner has moved teams.
- No tests exist for fencing and split-brain prevention.

### 18.2. Change management

1. Database Service Owner logs documentation impact in the change request.
2. Document Owner identifies affected runbooks and playbooks.
3. Database maintainer updates preconditions, replication checks, fencing, and promote sequence.
4. Security/IAM reviewer verifies new roles and break-glass.
5. On-call reviewer conducts a walkthrough with an on-call account.
6. DBA/Platform runs a failover drill in a controlled environment.
7. Approver verifies evidence and publishes the new version.
8. Alert annotations/service catalog update canonical links.
9. Old version transitions to deprecated with replacement link and retirement date.

### 18.3. Acceptance criteria

- Responders identify cluster/replication mode before acting.
- Runbook blocks promote steps if prerequisites/fencing fail.
- Dashboards and queries open under on-call permissions.
- Drill proves no replica missing data per policy is promoted.
- Owner, backup owner, review date, and change history exist.

## 19. Example: payment reconciliation playbook

**Hypothetical context:** A payment timeout playbook is updated after an incident revealed unknown commit outcomes and duplicate retries.

### 19.1. Changes to manage

- Add pending/unknown states.
- Require lookups by logical operation ID and idempotency reference.
- Change escalation to Payment Owner.
- Add warnings against blind retries.
- Link new reconciliation dashboards.
- Add approval before compensation/refund.

### 19.2. Review and publish

- Payment Owner confirms provider/ledger semantics.
- Service Owner checks caller retry behavior.
- Security/Data reviewer checks evidence handling and privacy.
- Support Lead checks customer guidance wording.
- Incident Commander/approver confirms decision authority.
- Tabletop simulates timeout after provider capture.

### 19.3. Early review triggers

- Provider changes API/idempotency behavior.
- Retention of provider references changes.
- Ledger schema or state machine changes.
- Support workflow changes.
- A new incident reveals duplicate side effects.

## 20. Metadata template for runbooks/playbooks

The YAML below is an example of metadata. Adapt schema and values to your organization's document registry.

```yaml
document:
  id: "RB-DB-FAILOVER"
  title: "Database failover - production"
  type: "runbook"
  service: "database-platform"
  scope:
    environments: ["production"]
    regions: ["region-a", "region-b"]
    applicability: "Replication topology v3"

  lifecycle:
    status: "active"
    version: "2.1.0"
    created_at: "2026-04-10"
    updated_at: "2026-11-20"
    published_at: "2026-11-21"
    last_reviewed_at: "2026-11-20"
    next_review_due: "2027-02-20"

  governance:
    criticality: "critical"
    owner_team: "database-platform"
    owner_role: "Database Service Owner"
    backup_owner: "SRE Platform On-call"
    technical_maintainer: "Database Reliability"
    reviewers:
      - "Database Operations"
      - "SRE"
      - "Security/IAM"
    approver_role: "Database Operations Lead"

  dependencies:
    - "DB replication dashboard"
    - "Break-glass access procedure"
    - "Regional failover playbook"
    - "Backup and restore policy"

  verification:
    last_walkthrough: "2026-11-20"
    last_drill: "2026-10-15"
    drill_result: "passed_with_follow_up"
    open_findings:
      - "Clarify replica lag threshold source"

  change_history:
    - version: "2.1.0"
      date: "2026-11-21"
      summary: "Added replication fencing verification"
      change_ref: "CHG-EXAMPLE-104"
      approved_by: "Database Operations Lead"
```

Metadata must not contain secrets or sensitive data. Owner role, status, and review dates must come from the canonical governance source.

## 21. Change log and review record templates

### 21.1. Change log

```yaml
change:
  document_id: "RB-DB-FAILOVER"
  from_version: "2.0.0"
  to_version: "2.1.0"
  changed_at: "2026-11-21T10:00:00Z"
  author_role: "Database Reliability Engineer"
  reviewer_roles:
    - "Database Operations"
    - "SRE"
  approver_role: "Database Operations Lead"
  reason: "Replication topology and fencing procedure changed"
  incident_or_change_refs:
    - "CHG-EXAMPLE-104"
  operational_impact:
    - "New precondition before replica promotion"
    - "Updated dashboard and IAM references"
  migration_note: "Do not use v2.0.0 for topology v3"
```

### 21.2. Review record

```yaml
review:
  document_id: "RB-DB-FAILOVER"
  reviewed_version: "2.1.0"
  reviewed_at: "2026-11-20T15:00:00Z"
  reviewer_role: "Database Operations"
  method:
    - "Content review"
    - "On-call permission check"
    - "Staging walkthrough"
  result: "PASS_WITH_ACTIONS"
  findings:
    - id: "F-01"
      description: "Replica lag threshold needs authoritative source link"
      severity: "medium"
      owner: "Database Service Owner"
      due_date: "2026-12-05"
  next_review_due: "2027-02-20"
```

Review results must accurately reflect what was checked. If critical findings remain unresolved, do not publish/keep active in a way that misleads responders into thinking the document is safe.

## 22. Review and publish workflow

```mermaid
flowchart TD
    A["Incident, change or scheduled review triggers request"] --> B["Document Owner defines scope and criticality"]
    B --> C["Author/Maintainer updates canonical source"]
    C --> D["Technical + Operational review"]
    D --> E{"Critical findings resolved?"}
    E -->|Not yet| F["Keep draft/in review; assign action owner"]
    F --> C
    E -->|Yes| G["Approval per policy"]
    G --> H["Publish version and change log"]
    H --> I["Notify users and update dependency links"]
    I --> J["Walkthrough/drill or post-publish verification"]
    J --> K["Set next review date and track lifecycle"]
```

For emergency changes, a separate emergency approval path may exist, but must maintain an audit trail and post-review.

## 23. Handling an inaccurate runbook during an incident

If a responder discovers inaccurate guidance during an incident:

1. Stop at the risky step; do not continue on unverified commands.
2. Notify the IC and document/service owner.
3. Record version, step, output, and actual conditions.
4. Find the canonical source or confirmed replacement guidance.
5. Execute workarounds only with authority and domain owner approval.
6. After the incident, open an urgent documentation change and review evidence.
7. Mark the broken version as defective/deprecated to prevent others from using it.

Do not silently edit a document actively being used in an incident without notifying participants. Changes can cause responders following the prior version to misread system state.

## 24. Common mistakes in document governance

| Mistake | Consequence | Better practice |
|---|---|---|
| No canonical source | Multiple diverging copies | Designate canonical source and read-only mirrors |
| Owner is an individual who left the team | No one maintains it | Role/team owner and backup |
| Updating only modified date | Unclear if content was reviewed | Separate updated and reviewed |
| Skimming reviews | Commands/links/permissions stay broken | Evidence-backed reviews and walkthroughs |
| One cadence for all documents | Critical runbooks go stale for long periods | Risk-based cadence and event triggers |
| Auto-extending review dates | Creates false sense of safety | Record real test results and evidence |
| Versions lacking change logs | Unclear what changed | Record impact and migration notes |
| Old copies never retired | Responders open the wrong one | Banners, redirects, and remove from active search |
| Alert links point to temporary pages | Unfindable during incidents | Canonical stable URLs |
| Commands missing prerequisites/authority | Causes misoperation or exceeding authority | State scope, role, approval, stop conditions |
| Not testing with on-call accounts | Links/permissions return 403 | Verify using real on-call roles |
| Changes skip doc review | Architecture shifts while runbook lags | Documentation impact in change process |
| No dependency map | Related docs missed | Track dependent links and components |
| Using page views as quality metric | Critical rare docs mistakenly retired | Measure usability, criticality, and drill outcomes |
| New versions unannounced | Responders keep using old copies | Change summary and acknowledgement when needed |
| No post-review for emergency edits | Temporary text becomes unverified standard | Set deadline and owner for post-review |

## 25. Practice scenarios

**Scenario A — Owner moved teams.** Production runbook still lists the former owner's name.

*Hint:* Assign role/team owner, backup owner, and escalation; review service ownership and update contacts.

**Scenario B — CLI parameter changed.** Runbook contains the old command, which still runs with different behavior.

*Hint:* Open an urgent change, define version applicability, review command output, and notify responders; retire old instructions.

**Scenario C — Both wiki and repository copies exist.**

*Hint:* Pick canonical source, mark mirror read-only, add version and redirect.

**Scenario D — Critical runbook overdue for review.**

*Hint:* Assess risk, have owner confirm applicability, prioritize walkthrough; handle per policy if unverifiable.

**Scenario E — Playbook used in incident lacked approval authority.**

*Hint:* Add role/decision matrix without self-granting rights in the doc; review with IC and service owners.

**Scenario F — Dashboard link returns 403 for on-call.**

*Hint:* Check permissions with an on-call account, update link/role, and test post-publish.

**Scenario G — Architecture changed while review is four months away.**

*Hint:* Immediate event-triggered review; periodic cadence does not replace change triggers.

**Scenario H — Review marked pass without evidence.**

*Hint:* Switch review result to blocked/needs evidence, run appropriate walkthrough or test.

**Scenario I — Old runbook still surfaces in alerts.**

*Hint:* Update alert annotation/canonical link, deprecate old version, and test from real alerts.

**Scenario J — Emergency edit during incident.**

*Hint:* Log emergency change, authority, scope, notify immediately, and set post-review deadline.

**Scenario K — Rarely used doc guiding data restoration.**

*Hint:* Keep high criticality based on consequences, review and drill per risk; never retire based on page views alone.

**Scenario L — Playbook spans multiple service owners.**

*Hint:* Pick coordinating owner, assign branch owners, and clarify authority per operation.

**Scenario M — Runbook contains a secret in a command example.**

*Hint:* Handle as exposure per policy, remove secret from document, rotate if needed, and switch to secret manager references.

**Scenario N — Review finds destructive command lacking stop conditions.**

*Hint:* Keep document unapproved/flagged with warning, design prerequisites, approval, scope, and recovery verification before publishing.

**Scenario O — New service version running alongside old version.**

*Hint:* Document applicability, compatibility matrix, and how to identify runtime version; do not publish one vague guide for both.

**Scenario P — Owner unresponsive to overdue review.**

*Hint:* Escalate, assign interim owner, evaluate restricting usage, and log time-bound action; never auto-extend.

## 26. Checklist for managing versions, ownership, and review schedules

**Identification and canonical source**

- [ ] Stable document ID, clear title and type.
- [ ] Canonical source designated.
- [ ] Mirrors/exports marked read-only and versioned.
- [ ] Service/environment/region/applicability scope clear.
- [ ] Links from alerts/service catalogs/incident templates work.

**Versioning and changes**

- [ ] Revision/version and change history present.
- [ ] Changes have appropriate author, reviewer, and approver.
- [ ] Breaking/behavioral changes have migration/deprecation notes.
- [ ] Document version separated from service/tool version.
- [ ] Emergency changes have audit trails and post-reviews.

**Ownership and lifecycle**

- [ ] Document owner by role/team and backup owner present.
- [ ] Technical maintainer, operational reviewer, and approver defined.
- [ ] Lifecycle status prominently displayed.
- [ ] Deprecated/retired docs have replacement links or rationale.
- [ ] Old copies do not surface as active guidance.

**Reviews**

- [ ] Criticality/risk classified.
- [ ] Cadence has rationale and aligns with policy.
- [ ] Event-triggered reviews activate after incidents/changes/drills.
- [ ] Reviews inspect content, commands, links, permissions, and dependencies.
- [ ] Evidence, results, findings, owners, and next review dates recorded.
- [ ] Overdue items handled per risk, never auto-extended.

**Usability and safety**

- [ ] Responders can locate documents within the incident workflow.
- [ ] Commands include prerequisites, authority, expected output, and stop conditions.
- [ ] No secrets/PII in documents.
- [ ] Runbooks walked through/tested using real roles.
- [ ] Critical playbooks tabletopped/game-dayed where appropriate.
- [ ] Feedback from incidents and drills feeds back into improvement backlog.

## Takeaway

**A runbook/playbook is only trustworthy when it has a canonical source, traceable versions, an accountable owner, and evidence-backed reviews.** Classify criticality to choose cadence; review immediately whenever incidents, drills, architecture, permissions, tooling, or ownership change; verify both content and executability; announce new versions; retire old copies so responders do not misuse them.

Do not treat a fresh timestamp as proof a document was verified. Record who reviewed it, which parts were reviewed, how it was tested, the results, and any open findings. When documentation is managed as an operational control with a lifecycle, response teams can locate the right guidance, understand bounds, and act consistently even when the original author is no longer on-call.
