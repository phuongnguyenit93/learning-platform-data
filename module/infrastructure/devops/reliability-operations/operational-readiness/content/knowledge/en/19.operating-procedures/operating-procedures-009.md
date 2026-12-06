# Managing Versions, Owners, and Verification Dates for Operating Guides

A runbook can be written thoroughly yet still pose risk if it describes an outdated system version, points to a non-existent dashboard, or requires a permission the on-call team no longer holds. During an incident, operators follow instructions under time pressure. Without knowing which document is official, who is accountable, and when the procedure was last verified, the team may execute the wrong operation or lose time tracking down confirmation.

Within the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, operational readiness assessment covers ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response. Managing versions, owners, and verification dates ensures operating guides reflect the running system, have an active maintainer, and have been verified under suitable conditions. This is part of proving a service can be handed over and operated safely.

This lesson explains how to manage the operational documentation lifecycle, design metadata, distinguish owner/reviewer/approver roles, apply versioning and change histories, determine verification dates and review deadlines, trigger reviews on system changes, validate runbook content, handle outdated docs, and store evidence for Operational Readiness Review (ORR).

## 1. Why Operating Guides Must Be Managed as Assets

Operating guides are not mere reference material. A runbook may instruct restarting a service, shifting traffic, revoking permissions, restoring a database, replaying messages, or executing a production-impacting operation. A minor error in resource name, step order, or stop condition can cause outages or data loss.

Common risks when documentation is unmanaged:

- Responders open an old copy or draft by mistake.
- Documentation fails to state applicable service, environment, or version.
- The owner switched teams or is no longer accountable.
- Unclear who holds approval authority for high-risk actions.
- Guides point to changed dashboards, alerts, secret references, or endpoints.
- Commands in the runbook no longer match current CLI/API versions.
- An architecture change invalidates the recovery sequence.
- The "last updated" date looks recent while the steps remain unverified in practice.
- Multiple copies across wikis, repositories, and tickets contradict one another.
- Old documents still appear in search results and get used during incidents.

Document management must guarantee four things:

1. Users find the official document and know which system it applies to.
2. Every document has an owner accountable for accuracy and lifecycle.
3. Versions, change history, and approval status are traceable.
4. The verification date reflects the most recent time critical steps were actually tested.

Do not equate "recently edited" with "recently verified." Fixing a typo refreshes `updated_at`, yet it does not prove recovery commands still work.

## 2. Classifying Documents and Criticality

Before scheduling reviews, identify what kind of work a document guides and the consequences if its content is wrong.

### Operational Document Categories

- Service overview: purpose, scope, owner, dependencies, and architecture.
- Runbook: steps for handling a specific scenario or operation.
- Playbook: guide for coordinating a group of scenarios or incidents.
- Standard operating procedure (SOP): standardized workflow with sequencing and checkpoints.
- Recovery procedure: backup, restore, disaster recovery, and failback.
- Release procedure: deployment, canary, rollback, and verification.
- Security procedure: access provisioning, break-glass, secret rotation, and alert handling.
- Monitoring guide: dashboards, alerts, SLIs/SLOs, and investigation paths.
- Escalation/contact guide: roles, communication channels, and support tiers.
- Architecture/dependency reference: diagrams, data flows, and links to dependent systems.

### Classification by Impact

Use the following tiers as a reference framework:

| Tier | Characteristics | Example |
|---|---|---|
| Critical | Wrong instructions could cause data loss, widen an incident, or prolong severe outages | Database restore, failover, data rollback, break-glass |
| High | Major impact on recoverability or critical capabilities | Queue backlog handling, routing changes, certificate rotation |
| Standard | Routine operations with bounded impact | Health checks, worker restarts per procedure |
| Reference | Lookup background info with minimal direct actions | Diagrams, glossaries, architecture overviews |

Tiering must reflect blast radius, reversibility, approval requirements, and business impact. Not every long or complex doc is critical; a single short command can carry extreme risk.

### Binding Documentation to Services and Environments

Every document must clearly state:

- Applicable service or service group.
- Environment: development, staging, production, or multi-environment.
- Region/cluster/tenant if the procedure applies to a narrower scope.
- Relevant application, schema, platform, or tool versions.
- Prerequisites and applicability limits.
- Superseding or related documents.

A single runbook may cover multiple versions if compatibility is confirmed. If versions differ in commands or behavior, explicitly state version ranges or split content to prevent misapplication.

## 3. Designing Document Metadata

Metadata helps readers judge reliability before executing a procedure. Required fields vary by documentation platform, though a consistent schema should apply.

### Identification Fields

- Stable Document ID that does not change when titles change.
- Descriptive title matching the task.
- Document type: runbook, SOP, playbook, recovery guide, or reference.
- Applicable service and environment.
- Criticality or risk tier.
- Links to canonical source and related docs.

### Lifecycle and Accountability Fields

- Active version.
- Document status: `Draft`, `In Review`, `Approved`, `Published`, `Review Due`, `Superseded`, or `Retired`.
- Accountable owner/team.
- Maintainer or content editor.
- Technical reviewer and operational reviewer.
- Approver per risk tier.
- Creation date and content update date.
- Most recent verification date.
- Next verification due date.
- Review interval or policy governing cadence.
- Change history and superseded version if applicable.

### Distinguishing Timestamp Milestones

| Milestone | Meaning |
|---|---|
| `created_at` | Date the document was first created |
| `updated_at` | Date the content was most recently edited |
| `approved_at` | Date the version received approval |
| `published_at` | Date the version was published to users |
| `last_verified_at` | Date critical steps were tested in practice |
| `next_review_due` | Deadline for the next review or re-verification |

These timestamps do not substitute for one another. With only a `last_updated` field, readers cannot tell when the procedure was last trial-executed.

### Metadata Template

~~~yaml
document:
  id: "RUNBOOK-ORDER-RESTORE"
  title: "Restore order service database"
  type: "runbook"
  service: "order-service"
  environments:
    - "production"
  risk_tier: "critical"
  version: "2.3.0"
  status: "published"
ownership:
  accountable_team: "team-order-platform"
  owner_role: "service-owner"
  maintainer: "on-call-maintainer"
  technical_reviewer: "database-platform"
  operational_reviewer: "sre-on-call"
  approver_role: "service-change-authority"
verification:
  last_verified_at: "2026-11-15"
  verified_by_role: "database-platform"
  verification_method: "staging-restore-exercise"
  evidence_ref: "EXERCISE-2026-11-15"
  next_review_due: "2027-02-15"
  review_interval_days: 90
history:
  created_at: "2026-04-10"
  updated_at: "2026-11-15"
  approved_at: "2026-11-15"
  published_at: "2026-11-15"
  supersedes: "RUNBOOK-ORDER-RESTORE@2.2.0"
~~~

This is a structural example. Replace placeholders with your organization's actual owners, roles, references, and dates. Avoid hardcoding personal names in owner fields where roles or teams offer more durable identifiers; current on-call individuals should be resolved from the on-call system.

## 4. Distinguishing Owner, Maintainer, Reviewer, and Approver

Multiple people may contribute to a document, yet final accountability must be clear. If everyone is considered an owner, nobody takes action to fix broken docs.

### Accountable Owner

The owner holds ultimate accountability for:

- Ensuring the document exists and covers operational needs.
- Ensuring content matches the listed service and environment.
- Ensuring reviews and verifications occur on time.
- Assigning gaps to owners and tracking them to closure.
- Updating, superseding, or retiring outdated docs.

The owner is typically the Service Owner or procedure-owning team. While writing and testing may be delegated, accountability for document health remains clear.

### Maintainer

The maintainer handles day-to-day updates:

- Updating commands, links, screenshots, and parameters.
- Adjusting content to reflect code or infrastructure changes.
- Managing pull requests and change history.
- Checking formatting, links, and metadata.
- Preparing documents for reviewer sign-off.

Maintainers can be members of operations or engineering teams. This role does not automatically confer authority to approve high-risk actions.

### Reviewer

Reviewers inspect content by domain expertise:

- Technical reviewer verifies commands, architecture, dependencies, and technical behavior.
- Operational reviewer verifies sequencing, prerequisites, permissions, alerts, and executability by on-call staff.
- Security reviewer participates when procedures involve elevated privileges, secrets, sensitive data, or evidence.

Critical docs should receive review independent of the author or the engineer directly changing the system.

### Approver

The approver authorizes publishing the document version per policy. For low-risk reference docs, approval can be lightweight. For restores, failovers, data deletions, or break-glass, an approver with appropriate authority is required.

### Reference Responsibility Matrix

| Activity | Owner | Maintainer | Reviewer | Approver |
|---|---|---|---|---|
| Create/update content | Accountable | Executes | Advises/checks | Per risk tier |
| Technical check | Coordinates | Prepares | Verifies | Receives outcome |
| Runbook rehearsal | Accountable | Supports | Observes/evaluates | Approves if needed |
| Confirm verification date | Accountable | Updates metadata | Verifies evidence | Per policy |
| Handle overdue docs | Tracks to closure | Updates | Reviews | Accepts exceptions if any |
| Retire doc | Proposes | Executes | Confirms replacement | Approves per policy |

If an owner changes teams or leaves their role, perform a confirmed ownership transfer. Never leave a critical document owned by a disabled account or someone no longer accountable.

## 5. Document Versioning

Versioning indicates which content is active and what changed. Each version should link to its approval status and effective date.

### Version Numbering

A `MAJOR.MINOR.PATCH` scheme works well:

- `MAJOR`: significant changes to workflow, scope, permissions, or step order requiring readers to re-read and potentially re-train/rehearse.
- `MINOR`: adding steps, conditions, or handling branches while remaining compatible with existing usage.
- `PATCH`: fixing typos, links, or phrasing without changing operational behavior.

This is a documentation governance convention, not a universal rule across all systems. What matters is defining meanings clearly and applying them consistently.

### When Must You Bump the Version?

Bump the version whenever published content changes and needs distinction from the prior version. Examples:

- Changing commands, APIs, endpoints, or resource names.
- Changing step order or stop conditions.
- Adding or removing required permissions.
- Changing alert thresholds, SLIs/SLOs, or escalation criteria.
- Changing rollback, restore, or failover procedures.
- Changing owners or applicability scope in ways affecting users.
- Adding a new handling branch for an encountered error.

Unpublished draft edits do not necessarily need version bumps, though edit history and commits must still live in version control.

### Document Version vs. System Version

Do not confuse document version with application version. Runbook version `2.3.0` may apply across multiple app releases, provided the verified version range is documented.

Record:

- Relevant application/service or schema versions.
- CLI/API/tool versions used in steps.
- Platform/cluster versions when behavior depends on the platform.
- Date and environment verified.

When systems upgrade, the owner must assess whether documentation remains compatible. Never assume a guide stays valid merely because its text was untouched.

### Change History

Every published version needs a concise changelog:

- Version and release date.
- Summary of changes.
- Rationale or change/incident reference.
- Author and reviewer/approver per policy.
- User impact or operations requiring special attention.
- Superseded prior version.

Changelogs must tell responders what differs from before—never write just "updated document."

## 6. Status Management and Single Source of Truth

A document needs an explicit status so users know whether they may follow it.

### Lifecycle Statuses

| Status | Meaning | Usage |
|---|---|---|
| `Draft` | Being authored | Do not use as production guidance |
| `In Review` | Awaiting review | Not yet an approved version |
| `Approved` | Approved | Waiting to publish or reach effective date |
| `Published` | Current official version | Safe to use within documented scope |
| `Review Due` | Reached review deadline | Needs verification before continued reliance |
| `Superseded` | Replaced by newer version | Historical reference only |
| `Retired` | No longer applicable | Do not use to execute operations |

`Review Due` does not automatically mean the procedure is wrong; it means timely re-verification evidence is missing. For critical docs, define interim rules until verification finishes.

### Single Source of Truth

Designate one place as the source of truth for each document:

- Version-controlled repository.
- Knowledge base with approval workflows.
- Centralized operational documentation platform.

If rendered portals or quick-read PDFs exist, link them back to the source of truth and display version/status. Avoid editing separate copies independently, which causes content drift.

### Search and Status Visibility

Catalog pages should display at minimum:

- Document ID and title.
- Service/environment.
- Owner/team.
- Version and status.
- `last_verified_at` and `next_review_due`.
- Risk tier.
- Link to the active version.

Search results should prioritize `Published` docs and prominently warn on `Superseded`/`Retired` entries. Do not delete historical records if compliance requires evidence retention; mark statuses and link to replacements.

## 7. Setting Verification Dates and Review Cycles

The verification date is when a qualified expert confirmed critical content still works in the documented environment and scope. It serves as stronger evidence than the edit date.

### Verification Depth Levels

- Editorial review: checks language, structure, links, and metadata.
- Technical review: checks commands, APIs, parameters, resources, and technical behavior.
- Operational walkthrough: operator walks through steps, preconditions, and escalation.
- Rehearsal/exercise: executes the procedure in test/staging or an approved production scope.
- Evidence review: inspects recent real-world execution results and confirms applicability conditions remain unchanged.

Not every document needs a full production run on every review. However, document the verification method used and its limits. A tabletop walkthrough does not prove a database restore actually succeeds.

### Risk-Based Review Cycles

Cadence should depend on:

- Criticality and blast radius.
- Rate of change in service/tooling/platform.
- Difficulty and consequences of mistakes.
- Ability to detect stale instructions before impact.
- Exercise results and incident history.
- Internal policies or regulatory requirements.

Illustrative example: a critical restore runbook might require quarterly verification; a low-risk standard operating guide might require review every 6 or 12 months. Organizations must set formal periods per risk tier rather than copying examples blindly.

### Computing `next_review_due`

`next_review_due` should be calculated from `last_verified_at` and applicable policy. If a procedure was never actually verified, do not push out the due date merely by editing metadata.

Record:

- `last_verified_at`.
- Verified by role/team.
- Verification method.
- Environment and system version.
- Evidence reference.
- `next_review_due`.
- Exceptions/limitations if full verification was not possible.

### Verification Dates Must Not Reset on Cosmetic Edits

Fixing a typo updates `updated_at`, while `last_verified_at` stays unchanged. Modifying commands or step sequences requires re-verifying the affected parts before updating the verification date.

## 8. Event-Driven Reviews, Not Only Scheduled Reviews

A document can go stale immediately after a major change even if its next scheduled review sits months away. Establish trigger-based reviews.

### Review Triggers

- Service releases or behavior changes.
- Schema/database migrations.
- Architecture, dependency, or data flow changes.
- Cloud provider, region, cluster, or platform version changes.
- CLI/API, automation, or deployment pipeline changes.
- IAM, secret manager, certificate, or network policy changes.
- SLI/SLO, alert threshold, or escalation path changes.
- Incidents, postmortems, or near misses.
- Backup/restore, failover, or rollback exercises.
- Owner, team boundary, or on-call model changes.
- Vendor deprecations, endpoint retirements, or contract changes.

### Integrating Docs into Change Workflows

In change requests or pull requests, ask:

- Does this change invalidate any runbook or SOP?
- Did any commands, dashboards, alerts, owners, or dependencies change?
- Must versions, scope, or prerequisites be updated?
- Must the procedure be re-tested before release?
- Who updates and who reviews?

For critical changes, doc updates should be part of the Definition of Done. Never wait for periodic review cycles to discover a runbook broke.

### Using Incidents and Exercises as Update Inputs

After incidents or drills, review:

- Which steps were missing or wrong?
- Whom did responders have to ask, or where did they hunt for info?
- Which commands failed or differed from reality?
- Were stop/escalation conditions clear?
- Did actual timing meet RTO?
- Which dashboards, links, or contacts failed?

Each finding needs an owner, action, and due date. Updating docs without fixing underlying system issues can invite repeat errors.

## 9. Documentation Update and Release Workflow

Operating docs should follow a workflow akin to code changes: propose, edit, review, verify, approve, and publish.

### Reference Workflow

1. Open a change request or issue stating reason and scope of doc edits.
2. Identify owner, maintainer, reviewer, and approver per risk tier.
3. Check current system versions and authoritative info sources.
4. Update content along with metadata/changelog.
5. Complete technical and operational reviews; security review if applicable.
6. Execute walkthroughs or rehearsals for affected steps.
7. Log evidence, results, and verification limits.
8. Approve and publish the new version.
9. Mark the prior version `Superseded`, linking to the new one.
10. Notify user groups and update catalogs.

### Docs as Code

When docs live in a repository, pull requests and CI pipelines can:

- Lint Markdown, YAML, and metadata.
- Check internal links and resource links.
- Flag missing owners, versions, or review dates.
- Enforce unique IDs and valid statuses.
- Test commands/examples in an appropriate test environment.
- Enforce `CODEOWNERS` or path-based reviewers.
- Preserve commit and approval history.

Automation catches broken links or missing metadata, yet cannot prove a restore or failover is safe. High-impact steps require expert verification and execution evidence.

### Emergency Updates

During incidents, temporary updates may be needed before completing standard workflows. In those cases:

- Record the incident ID and urgency reason.
- State applicability scope and expiration.
- Flag content as temporary or pending review.
- Obtain approval per incident procedures.
- Complete post-incident technical/operational review.
- Merge changes into the source of truth and changelog.

Never let temporary instructions pasted in chat become permanent procedures without formal review and publication.

## 10. Verifying Runbook Content in Practice

Verification must target steps that mutate system state or affect recovery timelines.

### Pre-Execution Checks

- Document matches service, environment, and version.
- Prerequisites and access permissions remain valid.
- Tool/CLI/API versions match.
- Resource IDs, endpoints, and dashboards still exist.
- Start and stop conditions are clear.
- Executor, verifier, and escalation contacts are assigned.
- Recovery plan exists if intermediate steps fail.

### During-Execution Checks

- Execute in exact sequence.
- Log commands/workflows and required outputs.
- Measure step durations and total duration.
- Check outputs, health checks, and side effects.
- Confirm approval steps executed properly.
- Record any discrepancies between docs and the environment.

### Post-Execution Checks

- Expected outcomes achieved?
- Did SLIs/SLOs and business functions recover?
- Any missing, duplicate, or corrupted data?
- Any temporary resources, permissions, or flags requiring cleanup?
- Is evidence stored in a controlled location?
- Does the runbook need updates and re-testing?

### Never Test Dangerous Commands Directly in Production Just to Validate Docs

Use staging, sandbox, or equivalent test environments whenever possible. If production verification is essential, require change/incident approvals, bounded blast radius, stop conditions, and recovery plans. Never delete data, reset offsets, or revoke privileges merely to "check if the doc works."

## 11. Tracking Overdue Docs and Handling Obsolete Guides

Overdue documents must remain visible in catalogs with clear remediation decisions. Never quietly bump review dates just to clear overdue alerts.

### Overdue Statuses

- `Due soon`: approaching deadline.
- `Review due`: reached deadline and needs review.
- `Overdue`: past policy deadline.
- `Verification blocked`: cannot verify due to missing environment, access, or dependencies.
- `Superseded`: replaced by a newer version.
- `Retired`: no longer applicable.

For overdue critical docs, the owner must decide whether they remain usable, need urgent verification, or require warning responders about limits. An overdue doc is not automatically wrong, yet confidence drops without timely evidence.

### Handling Invalid Owners

1. Identify the team currently owning the service or procedure.
2. Assign a new role-based owner.
3. Transfer edit and review permissions.
4. Inspect history and open gaps.
5. Record handover date and confirming person/team.
6. Update metadata and catalogs.

Never just swap names in metadata while skipping knowledge and responsibility handover.

### Superseding or Retiring

When a document no longer applies:

- Mark `Superseded` if replaced.
- Mark `Retired` if the procedure or service no longer exists.
- Record rationale, effective date, and approver.
- Display a prominent banner on the old doc linking to the replacement if any.
- Retain history per retention policy.
- Exclude old docs from default search results or clearly flag their status.

Do not delete old documents if historical audit evidence is required, while preventing responders from mistaking them for current guidance.

## 12. Linking Docs to the Service Catalog and Operational Readiness Review

The service catalog is where operators locate owners, dependencies, and official documentation. Every service should link to its essential guides.

### Minimum Service Document Set

- Service overview and architecture/dependency map.
- On-call contacts and escalation paths.
- Dashboards, alert catalog, and SLIs/SLOs.
- Routine operations SOPs.
- Incident response playbooks.
- Release/rollback procedures.
- Backup/restore and disaster recovery.
- Security/privileged access procedures.
- Runbooks for critical dependencies.

Not every service requires the same number of documents. Owners must determine required docs based on risk, complexity, and business needs.

### What Must ORR Inspect?

| Evidence | Question to Answer |
|---|---|
| Document inventory | Are guides available for critical operations? |
| Ownership matrix | Does every document have an accountable owner/team? |
| Version/status | Can responders find the active `Published` version? |
| Verification record | When, by whom, and how were critical steps verified? |
| Review schedule | Is `next_review_due` set by risk and triggers? |
| Change history | Are doc edits linked to changes/incidents? |
| Exercise evidence | Have runbooks been executed or rehearsed appropriately? |
| Retirement record | Are old versions marked and linked to replacements? |

### ORR Questions

- Does documentation specify applicable service, environment, and version?
- Is the current owner the team actually owning the procedure?
- Do reviewers possess proper expertise and independence?
- Is `last_verified_at` backed by evidence?
- Do review intervals fit risk tiers and rate of change?
- Do service/release/incident changes trigger doc reviews?
- Can on-call staff locate the source of truth during production incidents?
- Are overdue or superseded docs clearly flagged?
- Have critical commands been tested in a safe environment?

If a critical runbook lacks an owner, lacks clear versioning, or has never been verified after major changes, ORR must log the gap and require resolution prior to handover.

## 13. Example: Managing a Database Recovery Runbook

Suppose Order Service's database recovery runbook was published at version `2.2.0`. Following a database platform upgrade, restore parameter names and temporary access provisioning changed. Responders caught this during a staging drill.

Team actions:

1. Maintainer opens a change record linked to the drill findings.
2. Owner determines blast radius: restore commands, break-glass permissions, and post-restore checks.
3. Maintainer updates the runbook to version `2.3.0`, specifying verified database engine and tool versions.
4. Database platform reviewer validates commands, parameters, and permissions.
5. Operations reviewer walks through full sequencing, stop conditions, and escalation.
6. Team re-runs the staging restore exercise, measuring timing and checking data.
7. Approver confirms evidence and publishes version `2.3.0`.
8. Version `2.2.0` is marked `Superseded` and linked to the new version.
9. Owner updates `last_verified_at`, evidence reference, and `next_review_due` per policy.
10. Service catalog and on-call teams receive updated canonical links.

If only commands were edited without re-rehearsing, `updated_at` may advance while `last_verified_at` must remain unchanged or explicitly note the unverified scope. This prevents responders from assuming the entire procedure was validated.

## 14. Document Verification Record Template

Every review or exercise should generate a traceable record:

~~~yaml
document_verification:
  document_id: "<stable-document-id>"
  document_version: "<version>"
  service: "<service-name>"
  environment: "<environment>"
  applicable_release: "<service-or-platform-version>"
  verified_at: "<timestamp>"
  verification_type: "<technical-review|walkthrough|exercise>"
  verified_by:
    team: "<team>"
    role: "<role>"
  reviewer:
    team: "<review-team>"
    role: "<reviewer-role>"
  result: "<pass|pass-with-gaps|fail>"
  evidence:
    - "<exercise-or-change-reference>"
  findings:
    - description: "<observed-gap>"
      owner: "<team-or-role>"
      due_date: "<date>"
  next_review_due: "<date>"
~~~

Never put secrets, tokens, or production payloads in records. Reference an appropriately access-controlled evidence repository. If the result is `pass-with-gaps`, clearly describe limitations and the authorized risk acceptor per policy.

## 15. Checklist for Managing Versions, Owners, and Verification Dates

Before adding a document to the official operations catalog:

- [ ] Document has a stable ID, title, type, and applicability scope.
- [ ] Service, environment, versions, and dependencies are clearly stated.
- [ ] Risk tier reflects consequences of wrong instructions.
- [ ] Active accountable owner/team and maintainer exist.
- [ ] Technical/operational reviewers and approver are defined per risk tier.
- [ ] Version, status, and changelog are managed.
- [ ] Source of truth is designated; copies link back to the canonical source.
- [ ] `updated_at` and `last_verified_at` are separated.
- [ ] `last_verified_at` includes executor, method, environment, and evidence reference.
- [ ] `next_review_due` is driven by policy and valid verification dates.
- [ ] Changes/releases/incidents/exercises trigger doc reviews.
- [ ] Critical content undergoes appropriate walkthroughs or rehearsals.
- [ ] Links, commands, permissions, dashboards, and contacts are verified.
- [ ] Overdue, superseded, and retired docs are prominently indicated.
- [ ] Ownership transfers are confirmed when teams or roles shift.
- [ ] ORR holds inventory, ownership, verification, and review evidence.

## Conclusion

Operating guides are trustworthy only when users know which version they are reading, which system it covers, who owns it, and when critical steps were last verified. Versions and changelogs show how content evolved; owners ensure continuous maintenance; reviewers/approvers validate quality; `last_verified_at` and `next_review_due` demonstrate evidence freshness.

Document governance must combine scheduled reviews with triggers from releases, migrations, incidents, and exercises. When guides connect to a single source of truth, the service catalog, change history, and execution evidence, operations teams can locate accurate instructions, spot stale content, and establish clear accountability in Operational Readiness Review.
