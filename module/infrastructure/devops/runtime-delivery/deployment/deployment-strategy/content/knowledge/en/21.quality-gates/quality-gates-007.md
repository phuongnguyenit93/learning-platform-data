# Setting Up Approvers, Deadlines, and Approval Evidence

> **Chapter:** Quality Gates  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — comparing Recreate, Rolling Update, Blue-Green, and Canary deployment strategies by downtime requirements, resources, and risk level. Learners practice traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or cloud.

## Learning Objectives

After this lesson, learners can:

1. Design approval policies scaled to release risk level and impact scope.
2. Assign the right authorities, consulted roles, and required number of approvals.
3. Distinguish implementers, reviewers, approvers, and operational owners.
4. Set response deadlines, deployment windows, and evidence validity expirations.
5. Define the minimum evidence bundle to evaluate a release before expanding traffic.
6. Bind approval decisions to specific artifacts, configs, environments, and rollout stages.
7. Design pending, approved, rejected, expired, revoked, and superseded workflow states.
8. Handle timeouts, missing evidence, release changes, and audited emergencies.
9. Integrate automated gates and manual approvals in Kubernetes or cloud deployment pipelines.
10. Persist decisions and evidence for traceability, auditing, and policy improvement.

## 1. Why Specify Approvers, Deadlines, and Evidence?

A quality gate is meaningful only when it defines who holds decision authority, when they must decide, and on what information. If a pipeline merely displays an Approve button without scoping or storing evidence, that decision hardly guarantees the release was properly reviewed.

Suppose a release modifies APIs, runs database migrations, and ramps Canary traffic from 5% to 50%. Questions to answer:

- Who is authorized to confirm API contract compatibility?
- Who evaluates whether the migration can roll back or requires a forward fix?
- Who owns SLOs, capacity, and recoverability?
- Did the approver inspect the exact image digest and config about to deploy?
- Are test results still fresh when the release actually begins?
- If nobody responds before the deadline, how does the pipeline behave?
- If the image or config changes after approval, is the old decision still valid?

A workflow can record "approved" yet remain unsafe if the approver lacked authority, evidence belonged to another release, or the decision expired.

**A valid approval requires four elements: an authorized person, explicit scope, relevant evidence, and unexpired validity.**

## 2. Distinguishing Automated Quality Gates and Manual Approval Gates

### 2.1. Automated Quality Gates

Automated quality gates evaluate machine-verifiable conditions, for example:

- Unit, integration, and contract tests pass.
- Image is scanned and complies with security policy.
- Manifests are valid and the image digest exists.
- Deployment achieves readiness and availability.
- Error rates, latency, and saturation stay within guardrails.
- Backfills complete and reconciliation passes.
- Zero drift outside the release manifest.
- Rollback artifacts and configs remain ready.

Results must carry explicit statuses such as pass, fail, or inconclusive. Never treat missing data as pass.

### 2.2. Manual Approval Gates

Manual approval gates require an authorized person or group to decide based on evidence and context, for example:

- Service owner confirms the release fits business scope.
- SRE/on-call lead confirms capacity and operational plans.
- Database owner confirms migrations and recovery paths.
- Security approver evaluates permission changes or security boundaries.
- Business owner approves maintenance windows or user impact.

Manual approvals do not replace tests or automatable metrics. Approvers must inspect gate outcomes and residual risks to decide whether to proceed within the requested scope.

### 2.3. Combining Both Gate Types

A workflow typically follows this sequence:

1. Pipeline validates artifacts, tests, and policies.
2. Candidate deploys to a small scope or verification environment.
3. Systems collect health metrics and business metrics.
4. Automated gates evaluate guardrails.
5. Authorized humans review evidence and decide on promotion if policy requires.
6. Pipeline expands traffic or halts the release.

Clicking Approve must never turn failing tests or failed automated hard safety gates into pass. If an exception is needed, use a dedicated override workflow with separate permissions and audit records.

## 3. Assessing Risk Levels Before Selecting Approvers

The count and roles of approvers should reflect potential impact on users, data, security, and recoverability. Not every release needs the same approval group.

### 3.1. Risk Assessment Dimensions

| Risk Dimension | Assessment Question |
|---|---|
| Impact scope | Single service, single tenant, single region, or all of production? |
| Criticality | Affects payments, orders, authentication, or core data? |
| Reversibility | Can it roll back quickly and safely? |
| Data changes | Involves migrations, backfills, schema drops, or semantics changes? |
| Compatibility | Can old/new versions, clients, workers, and consumers coexist? |
| Security | Modifies IAM, secrets, network policies, or data permissions? |
| Downtime | Requires a maintenance window or approved interruption? |
| Blast radius | Can failures cascade to shared dependencies or many tenants? |
| Novelty | Routine rehearsed change or new architecture/technology? |
| Observability | Are metrics, alerts, and rollback signals clear enough? |

Scoring scales can assist classification, but never let an aggregate score mask a severe single risk. For example, an irreversible data-deleting migration may demand specialized approval even if scoped to one service.

### 3.2. Classification Examples

| Level | Example | Typical Approvals Needed |
|---|---|---|
| Low | Minor patch, no schema/API changes, fast rollback | Automated gates and service owner per policy |
| Medium | Service logic change, Rolling Update in production | Service owner or release owner; SRE if operational risk exists |
| High | Multi-tenant Canary, Blue-Green cutover, protocol or shared dependency change | Service owner and SRE; plus data/security owners by scope |
| Very High | Schema drop, hard-to-reverse data change, broad auth/IAM change, system-wide downtime | Relevant domain owners, release/change authority, and heightened controls |

These are policy examples. Organizations must define their own concrete criteria and authorities rather than copying risk labels alone.

### 3.3. Selecting Gates by Deployment Strategy

- **Recreate:** confirm approved downtime, post-startup readiness, and recoverability; operational approval fits when user impact is substantial.
- **Rolling Update:** require surge/unavailable gates, readiness, version compatibility, and per-batch health checks.
- **Blue-Green:** confirm Green is fit for traffic, Blue remains capable of recovery, data compatibility, and cutover conditions.
- **Canary:** require gates at each traffic ramp step with minimum samples, observation windows, and defined guardrails.

Approving the initial 5% Canary step does not automatically authorize jumping to 50% or 100%. Promotion gates at every step must be evaluated under published policy.

## 4. Assigning Approvers and Responsibilities

### 4.1. Common Roles

| Role | Primary Responsibility | What Can They Approve? |
|---|---|---|
| Service owner | Owns service, contracts, and business behavior | Release scope, compatibility, service readiness |
| Release manager | Coordinates schedules, dependencies, and release records | Process compliance, deployment windows, completeness |
| SRE/operations lead | SLOs, capacity, alerts, rollback, and incident readiness | Health gates, rollout plans, operational risks |
| Database owner | Schemas, migrations, backup/restore, and data integrity | Expand/contract, backfills, data recovery |
| Security approver | IAM, secrets, networking, threat models, security findings | Security exceptions and permission changes |
| Product/business owner | User impact, business workflows, release timing | Business acceptance, downtime, feature exposure |
| Change authority | Coordinates broad-impact changes per policy | High-risk releases/changes requiring special control |

In small teams, one person may wear multiple hats, but record which role they act under and where separation between author and approver is mandatory.

### 4.2. RACI

RACI clarifies who executes, who holds final accountability, who is consulted, and who is informed.

- **R — Responsible:** executes the work.
- **A — Accountable:** holds final accountability and makes decisions within scope.
- **C — Consulted:** provides domain expertise prior to decisions.
- **I — Informed:** notified of outcomes.

Example:

| Activity | Developer | Service Owner | SRE | DB Owner | Security |
|---|---|---|---|---|---|
| Prepare artifacts and tests | R | A | C | C | C |
| Evaluate rollout/health | C | A | R | I | I |
| Database migration | R | C | C | A | I |
| IAM/network changes | R | C | C | I | A |
| Production promotion | R | A | C/A per policy | C if data changes | C if security changes |
| Close rollback window | R | A | C | A if schema involved | I |

This table is illustrative. Avoid assigning A to one role for everything, or leaving an activity with no accountable owner.

### 4.3. Separation of Author and Approver

For high-risk releases, change authors should not self-approve exceptions for their own changes when policy mandates independent review.

Controls to apply:

- Release creator cannot be the sole approver.
- Approvers must hold permissions scoped to the exact service/environment.
- Security approvals must come from designated security roles.
- Production on-call may hold authority to halt releases, though not necessarily to approve every data change.
- An approval cannot be reused across different releases.

Separation does not mean every trivial operation needs two people. Controls should match risk and team size.

### 4.4. Quorum and Multiple Approvers

A gate may require:

- One approval from the service owner.
- One approval from SRE when availability is impacted.
- One approval from the database owner for destructive migrations.
- One approval from security for IAM or sensitive data changes.

When multiple approvers are needed, explicitly define quorum: all mandatory roles, one delegate from an authorized group, or a minimum headcount. Avoid vague rules like "requires team approval" without listing roles and conditions.

## 5. Building an Approval Matrix by Change Type

An approval matrix helps pipelines select the right approvers without pinging everyone for every release.

| Change Type | Service Owner | SRE | DB Owner | Security | Business/Change |
|---|---|---|---|---|---|
| Patch without contract change | Per policy | Per policy | — | — | — |
| Resource/replica change | Required if service-impacting | Required if capacity-impacting | — | If network/IAM affected | By scope |
| Canary/traffic split | Required | Required | If data changes | If sensitive exposure | Per policy |
| Blue-Green cutover | Required | Required | If shared schema changes | If security scope | If user-impacting |
| Schema expand/backfill | Required | Consulted | Required | If sensitive data | By impact |
| Drop column/table | Required | Required per policy | Required | If retention/data policy | Change authority |
| IAM/auth/network policy | Required | Consulted | — | Required | By scope |
| Planned downtime | Required | Required | If database involved | Per policy | Required |

A "—" indicates the role is not required by default, though still engaged if actual scope touches their domain.

### 5.1. Stage-Based Approvals

Instead of one blanket approval covering the whole release, separate stages:

1. **Build approval:** typically automated, checking artifacts and provenance.
2. **Deploy to test/staging:** automated or service owner.
3. **Start production rollout:** risk-tiered approval.
4. **Promote Canary/Blue-Green:** approval or automated gate post-observation.
5. **Contract/destructive change:** dedicated approval after the rollback window closes.
6. **Close release:** verify evidence and audit records.

Separating stages clarifies exactly what action approvers are authorizing. Avoid a single vague "Approve release" button covering deployment, traffic opening, and schema deletion all at once.

## 6. Required Contents of an Approval Request

An approval request must show reviewers what will happen and what scope they are approving.

### 6.1. Release Information

- Release ID and service.
- Environment/cluster/region/tenant scope.
- Image digest or immutable artifact ID.
- Source commit and build provenance.
- Config revision and feature flag revision.
- Database/schema migration version.
- API/event/protocol contract version.
- Rollout strategy and traffic steps.
- Scheduled time and timezone.

### 6.2. Impact Description

- Key changes and rationale.
- Affected users/workloads.
- Expected downtime or degradation.
- Involved dependencies/shared resources.
- Allowed version skew.
- Known risks and mitigations.
- What lies outside the approval scope.

### 6.3. Operational Plan

- Pre-deploy checks.
- Readiness/health checks.
- Canary/rollout schedule.
- Metrics and guardrails.
- Pause/rollback conditions.
- On-call responder and accountable owner.
- Rollback artifacts, configs, and data compatibility.
- Runbook or link to recovery instructions.
- Stop condition if deadlines expire.

### 6.4. Inspectable Evidence

Approval requests must not display just a single line reading "CI passed." Link directly to concrete results:

- Test reports tied to commit/artifact.
- Contract/integration tests.
- Security scans and policy results.
- Image digest/provenance.
- Deployment plan or manifest diff.
- SLO/health dashboards.
- Canary analysis and sample counts.
- Migration/backfill/reconciliation reports.
- Backup/restore rehearsal if modifying data.
- Rollback rehearsal or compatibility evidence.
- Incident/exception records if applicable.

Evidence must tie to the exact release candidate. Links pointing to unfiltered aggregate dashboards make it hard for approvers to verify which candidate produced the metrics.

## 7. Good Evidence Needs Provenance and Timestamps

### 7.1. Provenance

Every piece of evidence should carry minimal metadata:

- Evidence ID or stable URL.
- Evidence type.
- Generating source: pipeline, scanner, test system, observability platform.
- Associated Release ID/image digest/commit.
- Environment and scope.
- Creation timestamp.
- Result and policy thresholds.
- Generating user or service.
- Signature/attestation if supported.

Avoid storing only dashboard screenshots when queries, reports, or machine-readable results can be saved. Screenshots illustrate state nicely, yet are hard to filter, verify, and trace for provenance.

### 7.2. Evidence Freshness

Evidence loses validity over time:

- Tests ran before the artifact was rebuilt.
- Security scan ran on an old digest.
- Backup verification is too old or backup policies changed.
- Capacity dashboard reflects off-peak hours while the release targets peak hours.
- Canary metrics belong to a different candidate/config.
- Migration report was generated before a re-run backfill.

Set freshness policies by evidence type. Not every report needs the same expiration time.

### 7.3. Evidence Completeness

Missing evidence must have explicit states:

- `PASS`: evidence exists, matches scope, and passes policy.
- `FAIL`: evidence shows conditions failed.
- `MISSING`: evidence not yet available.
- `STALE`: evidence expired or no longer matches the release.
- `INCONCLUSIVE`: data insufficient or untrustworthy.

Never convert `MISSING`, `STALE`, or `INCONCLUSIVE` to `PASS` simply because an approval deadline is approaching.

### 7.4. Never Put Secrets in Evidence

Evidence can contain logs, manifests, environment variables, or URLs. Before attaching:

- Redact secrets, tokens, private keys, and credentials.
- Limit personal data and production payloads.
- Enforce least-privilege access.
- Never embed credentials in URLs.
- Maintain access audit logs on evidence if needed.
- Use expiring links or proper authorization controls.

## 8. Setting Deadlines and Validity Windows

The word "deadline" often gets overloaded for different milestones. Separate them clearly so pipelines do not misbehave.

### 8.1. Four Deadline Types

| Deadline Type | Meaning | Example |
|---|---|---|
| Response deadline | Cutoff for approvers to respond | Before 16:00 on release day |
| Deployment window | Permitted execution time window | 20:00–22:00 UTC+7 |
| Evidence freshness/expiry | How long evidence remains valid | Canary report max age 30 minutes |
| Approval validity | How long an approved decision stays usable | 4 hours from approval timestamp |

A release might be approved on time, yet miss its deployment window. In that case, confirm a new schedule and verify evidence freshness before deploying.

### 8.2. Setting Response Deadlines

Calculate deadlines backward from deployment time:

1. Identify the deployment window.
2. Estimate turnaround if approvers request changes.
3. Reserve buffer for escalation.
4. Set response deadline ahead of start time.
5. Specify timezone and recipients.

Avoid overly tight deadlines that pressure reviewers into blind clicks without reading evidence. Also avoid overly long deadlines that leave releases dangling without accountability.

### 8.3. Approval Validity

Approvals should carry a TTL or expiration timestamp. For instance, a production approval remains valid for 4 hours from signature, provided the release digest and config revision stay unchanged.

Upon expiration:

- Approval transitions to `Expired`.
- Pipeline requires re-evaluating freshness-sensitive evidence.
- Old approvals must not automatically carry over to another deployment window.
- Unexpired evidence may be reused if policy permits and release scope remains identical.

### 8.4. What Happens When Deadlines Expire?

For production promotions, the safe default is never auto-promoting without mandatory approvals.

Options:

- Keep pipeline blocked/expired.
- Send reminders and escalate to backup approvers.
- Cancel the missed deployment window.
- Require coordinators to pick a new schedule.
- Re-run expired evidence.
- Close the request if the release is no longer needed.

Never adopt "silence means approval" for production gates or destructive changes unless the organization holds an explicit, tightly scoped, approved policy. A timeout is not evidence of safety.

### 8.5. Evidence Has Independent Deadlines

Examples:

- Digest-pinned unit tests stay valid longer than capacity dashboards.
- Canary results apply only to the exact candidate, traffic split, and measured window.
- Backup restore tests can run periodically, yet require re-validation if backup policies or database topologies change.
- Security scans may require re-running if image digests or dependencies change.

Set freshness TTLs based on each evidence type's nature and the risk it mitigates.

## 9. Approval States and Decision Lifecycle

### 9.1. Recommended States

- **Draft:** request under preparation.
- **Pending:** sent to approvers, awaiting action.
- **Approved:** mandatory approval conditions satisfied.
- **Rejected:** approver declined with documented reason.
- **Expired:** response deadline or approval validity elapsed.
- **Revoked:** approval withdrawn due to new risks or changed conditions.
- **Superseded:** a newer release/request replaces the old one.
- **Cancelled:** release canceled by an authorized actor.

Do not merge `Rejected`, `Expired`, and `Cancelled` into one generic status because they carry different operational meanings.

### 9.2. State Machine

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Pending: submit request
    Pending --> Approved: quorum approved
    Pending --> Rejected: declined
    Pending --> Expired: response deadline missed
    Pending --> Cancelled: release cancelled
    Approved --> Revoked: evidence/risk changed
    Approved --> Expired: approval validity elapsed
    Approved --> Superseded: replaced by new release
    Approved --> Deployed: gates and window valid
    Rejected --> Draft: fix and resubmit
    Expired --> Draft: renew/create new request
    Revoked --> Draft: remediate and re-evaluate
    Superseded --> [*]
    Cancelled --> [*]
    Deployed --> [*]
```

State changes and transitions must be recorded via events/audit records. Never overwrite decision history to make it look as though an approval was never revoked.

### 9.3. Rejection and Requesting Changes

Approvers should have clear options:

- Approve.
- Reject with mandatory reason.
- Request changes or request additional evidence.
- Abstain if outside domain expertise or conflict of interest exists.

Requesting changes can move the request back to Draft or a needs-info state, while preserving response history and setting new deadlines.

## 10. Approvals Must Bind to an Immutable Release Scope

### 10.1. Approval Scope

An approval should bind at minimum to:

- Release ID.
- Artifact/image digest.
- Source commit.
- Config revision.
- Feature flag revision if affecting behavior.
- Database migration/schema target.
- Environment/cluster/region.
- Traffic stage or promotion step.
- Rollout strategy.
- Evidence set/version.
- Policy version.

For example, approving image digest A in staging must never automatically authorize digest B in production.

### 10.2. What Changes Invalidate an Approval?

Depending on policy, the following changes typically require re-evaluation or re-approval:

- Image digest changes.
- Manifests or Helm values change beyond allowed tolerances.
- Resource limits, replica counts, or rollout strategy change significantly.
- Traffic percentage or cohort scope exceeds approved bounds.
- Migration or schema target changes.
- Feature flag enables a new code path.
- New security findings emerge.
- Evidence is revoked or expires.
- Deployment window shifts outside approved range.
- Risk classification increases.

Minor changes may be permitted by policy without re-approval, provided they are predefined upfront. Never assume "it's just a config tweak" is negligible.

### 10.3. Promotion Approvals Are Not Blanket Approvals

Examples:

- Approve 5% Canary for 30 minutes.
- After health gates pass, pipeline requires a separate approval or automated gate to move to 25%.
- At 50%, additional business metrics/capacity checks are required.
- 100% traffic requires a final promotion decision per policy.

Approval scope must specify stage, percentage, audience, and duration. If the candidate changes mid-experiment, related evidence and approvals must be redone.

## 11. Evidence Across Deployment Stages

### 11.1. Pre-Deploy

Typical evidence includes:

- Build provenance and image digest.
- Unit/integration/contract tests.
- Security scans.
- Manifest/config diffs.
- Dependencies and compatibility matrix.
- Migration plan and backfill estimates.
- Backup/restore readiness.
- Rollback plan and previous artifacts.
- SLO/capacity baselines.
- Change record and approver assignments.

### 11.2. After Candidate Enters Small Scope

Additional evidence:

- Pod/instance readiness and restarts.
- Smoke tests.
- Per-version errors/latency.
- Dependency saturation.
- Canary sample size and observation duration.
- Business operation success.
- Session/connection behavior if applicable.
- Data correctness and reconciliation.
- Logs/traces tagged with release ID.

### 11.3. Before Promotion

Verify:

- All hard guardrails pass.
- Metric windows are long enough and samples suffice.
- Zero data loss or security regressions.
- Candidate causes no severe spillover onto stable.
- Running versions/configs match the approved release.
- Evidence is not stale.
- Rollback remains feasible within the rollback window.
- Approval for the promotion stage remains valid.

### 11.4. Before Contract or Destructive Operations

This is a separate gate, not a routine deployment approval:

- No old readers/writers/workers remain.
- Backfill and reconciliation complete.
- Rollback window closed with approval.
- Backup/PITR verified per policy.
- DDL lock impact/duration evaluated.
- Data owner and service owner approve.
- Forward recovery or restore plan exists.
- Change window and on-call responder assigned.

## 12. Integrating Approvals in Kubernetes or Cloud Pipelines

### 12.1. Approval Is Not an Atomic Kubernetes Transaction

Kubernetes Deployment controllers reconcile desired state automatically; they do not provide a cross-Deployment or cross-ring approval transaction.

Approvals are typically orchestrated by:

- CI/CD pipelines.
- GitOps workflows with policy/approval integration.
- Release orchestration platforms.
- Cloud deployment services with stage approvals.
- Policy engines or custom controllers built by the organization.

Regardless of tooling, keep release manifests, approval records, and deployment state reconcilable.

### 12.2. Approval Manifest Example (Illustrative)

The structure below illustrates data for an internal release system, not a standard Kubernetes API:

```yaml
release:
  id: checkout-api-r42
  artifact:
    image: registry.example.com/checkout-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
    source_commit: 8f3a1c2
  target:
    environment: production
    region: ap-southeast-1
    stage: canary-10-percent
  rollout:
    strategy: canary
    traffic_percent: 10
    observation_minutes: 30
  risk:
    level: high
    reasons:
      - payment-path-change
      - shared-database-query-change
  approval:
    required_roles:
      - service-owner
      - sre-lead
    response_deadline: "2026-12-01T09:00:00+07:00"
    valid_until: "2026-12-01T13:00:00+07:00"
    quorum: all_required_roles
  evidence:
    test_report: "evidence://checkout-api-r42/tests"
    security_report: "evidence://checkout-api-r42/security"
    compatibility_report: "evidence://checkout-api-r42/contracts"
    rollback_plan: "evidence://checkout-api-r42/rollback"
```

URLs, digests, and timestamps are examples. Pipelines must generate metadata from real releases, use explicit timezones, and verify evidence references are accessible.

### 12.3. Pipeline Pseudocode Example

```text
release = resolve_immutable_release()

assert automated_checks_pass(release)
assert evidence_is_complete_and_fresh(release)

risk = classify_risk(release)
approvers = policy.required_approvers(risk, release.scope)

request = create_approval_request(
    release_id = release.id,
    artifact_digest = release.digest,
    scope = release.target,
    evidence = release.evidence,
    approvers = approvers,
    response_deadline = policy.deadline(risk),
    approval_ttl = policy.approval_ttl(risk)
)

decision = wait_for_decision(request)

if decision == "approved":
    assert approval_matches_release_and_stage(request, release)
    assert evidence_is_still_fresh(release)
    deploy_or_promote(release)
else:
    block_promotion_and_record_reason(decision)
```

This pseudocode describes policy logic, not syntax of a specific CI/CD vendor. Implementations must persist state durably, handle webhooks/retries idempotently, and enforce approver authorization server-side.

### 12.4. Do Not Trust Client-Supplied Approval Data

Pipelines must verify approvals server-side:

- Authenticated identity.
- Role and scope currently valid.
- Approver belongs to the designated list.
- Approval is neither expired nor revoked.
- Artifact digest and release scope match.
- Quorum is satisfied.
- Evidence has not been altered or revoked.

Never accept a user-supplied environment variable like `APPROVED=true` as proof of approval.

## 13. Escalation, Timeouts, and Emergency Approvals

### 13.1. Escalating When Approvers Do Not Respond

A workflow can:

1. Send the request to primary approvers.
2. Send reminders before the response deadline.
3. Near expiration, notify backup approvers or the release manager.
4. On timeout, transition the request to `Expired`.
5. Keep deployment blocked and require a new schedule/approval.

Escalation does not automatically grant approval rights to whoever receives the alert. Backups must hold pre-authorized permissions in the approval policy.

### 13.2. Absent Approvers

Prepare in advance:

- Primary approver.
- Backup approver.
- Authorized delegate role group.
- Delegation conditions.
- Expected response SLA.
- How the actual decision maker is recorded.

Never share one generic account across multiple approvers, as the audit trail would fail to identify who decided.

### 13.3. Emergency / Break-Glass Approvals

Emergency releases may be required to mitigate incidents. Emergency workflows must stay narrow and controlled:

- Tied to an incident ID and clear recovery goal.
- Restricted to the minimal change scope needed.
- Executed by designated break-glass authorized individuals.
- Potentially require two-person control for destructive or high-risk changes.
- Carry short expiration TTLs and expire automatically.
- Record rationale, minimum evidence, decision makers, and actions.
- Conduct post-incident review once systems stabilize.
- Backfill missing evidence and log policy exceptions.

Break-glass is never a shortcut to skip routine reviews. Never leave elevated emergency permissions active after an incident.

## 14. Audit Trails and Traceability

### 14.1. What Should an Approval Record Store?

| Field | Content |
|---|---|
| Approval ID | Unique ID of the decision |
| Release ID | Release under review |
| Artifact digest | Immutable image/artifact |
| Scope | Environment, cluster, region, stage |
| Approver identity | Person making the decision |
| Approver role | Role and permissions at decision time |
| Decision | Approve/reject/request changes/revoke |
| Reason | Rationale or attached conditions |
| Evidence refs | IDs/links to reviewed evidence |
| Timestamp | Creation and decision times |
| Deadline/expiry | Response deadline and validity |
| Policy version | Ruleset applied |
| Change/incident ID | Linked change or incident |
| Correlation ID | Links to pipeline/deployment events |

### 14.2. Append-Only History

Every state change should emit a new event:

- Request created.
- Approver assigned.
- Evidence attached/updated.
- Approval granted/rejected.
- Approval expired/revoked.
- Release superseded.
- Deployment started/completed/rolled back.

Never overwrite old decisions to erase history. If an error occurs, record a compensating or revocation event with its rationale.

### 14.3. Permissions and Retention

- Only designated approvers can submit decisions.
- Developers can view status without editing audit events.
- Evidence access follows least privilege.
- Retain records per audit and data governance policies.
- Protect logs against unauthorized tampering/deletion.
- Synchronize system clocks so timestamps align reliably.
- Avoid storing unnecessary secrets or sensitive payloads.

## 15. Practical Walkthrough: Canary Approval for Checkout API

### 15.1. Context

Checkout API v2 modifies an inventory query and adds a shipping-fee validation step. The release plans Canary at 5%, then 20%, 50%, and 100%. Both stable and candidate share a database.

### 15.2. Assigning Approvers

- Service owner: validates API contract and business flows.
- SRE lead: validates capacity, alerts, draining, and rollback.
- Database owner: included because queries/schemas changed.
- Security: included if permissions or sensitive data change.

Not all roles must approve if policy confirms changes do not touch their scope. Here, the database owner is a mandatory approver for the migration.

### 15.3. Deadlines and Evidence

- Response deadline: 2 hours before the deployment window.
- Deployment window: 20:00–22:00 Vietnam time (UTC+7).
- Approval validity: 4 hours after all approvers finish signing.
- Canary evidence freshness: metrics must belong to the exact digest and active observation window.
- If the deployment window is missed, approval expires or requires re-confirmation per policy.

Evidence bundle:

- Test/contract reports.
- Image digest and manifest diff.
- Migration compatibility matrix.
- Database query/load tests.
- SLO baseline and dashboards.
- Rollback plan and rehearsal.
- Guardrails for checkout success, payment failure, inventory mismatch, and latency.

### 15.4. Stage-by-Stage Gates

| Stage | Automated Conditions | Decision |
|---|---|---|
| Start 5% | Smoke tests, readiness, hard guardrails | Production approval granted |
| Promote 20% | Sufficient samples, errors/latency and business metrics pass | Auto gate or SRE/service owner per policy |
| Promote 50% | Capacity, DB saturation, mismatches, and checkout success pass | Stage approval if risk policy requires |
| Promote 100% | No regressions, evidence still fresh | Final promotion approval |
| Contract old schema | No old readers/writers, rollback window closed, reconciliation passes | Separate DB owner and service owner approvals |

### 15.5. Missed Deadline Scenario

If required approvals are incomplete by 20:00:

- Pipeline does not start the Canary.
- Request transitions to `Expired` at deadline.
- Release manager schedules a new deployment window.
- Evidence with expired TTLs is re-executed.
- Reviewers re-evaluate the exact release digest and config revision.

Never auto-promote simply because the scheduled hour arrived or nobody responded.

### 15.6. Candidate Changes After Approval

If the image digest changes from A to B:

- Approval for A does not apply to B.
- Tests/security/provenance must re-bind to B.
- Approvers re-review affected parts.
- Pipeline creates a new approval request or revision linked to the previous request.

## 16. Common Mistakes

1. **Not assigning approvers by role.** Requests go to unauthorized people; use an approval matrix.
2. **One person approves all risk types.** Ignores database/security/operations expertise; add domain approvers by scope.
3. **Release creators self-approve their own exceptions.** Lacks independent review; enforce separation of duties where needed.
4. **Approvals not bound to image digests.** Risks deploying a different artifact than reviewed; pin digest and release ID.
5. **One approval used across all stages.** 5% Canary approval reused to jump to 100%; restrict stage and traffic scope.
6. **No response deadline.** Pipelines hang indefinitely; set deadlines and escalations.
7. **Timeout defaults to approve.** Zero evidence of consent; production gates must block on missing approvals.
8. **Approvals never expire.** Environment conditions change while stale decisions linger; enforce approval validity.
9. **Evidence lacks timestamps/provenance.** Unclear which release produced the report; record source, digest, timestamp, and scope.
10. **Aggregate dashboards used instead of versioned evidence.** Stable and candidate mix together; filter by release/cohort.
11. **Screenshots only.** Hard to re-verify; store reports/queries/machine-readable results when possible.
12. **Not revoking approvals when configs change.** Approved release no longer matches reality; invalidate by scope.
13. **Not distinguishing missing from fail/pass.** Missing data gets treated as passing; use inconclusive/missing states.
14. **Undefined quorum.** Unclear whether one or all approvers are needed; specify roles and quorum rules.
15. **Break-glass without post-review.** Emergencies become routine bypasses; require incident IDs, TTLs, and post-reviews.
16. **Mutable audit logs.** Loses traceability; store append-only events with access controls.
17. **Deploy approval reused for destructive migrations.** Schema drops need dedicated checks and evidence; use a separate contract gate.
18. **Not re-validating evidence when windows shift.** Capacity or system health changed; check freshness before deploying.

## 17. Approval Gate Setup Checklist

| Item | Verification Question | Evidence |
|---|---|---|
| Risk policy | Are risk classification criteria defined? | Risk matrix |
| Approver roles | Are mandatory roles defined by change type? | Approval matrix |
| Authority | Do approvers hold valid service/environment rights? | Role/permission records |
| Separation | Is independent approval required? | Policy |
| Quorum | All roles or minimum count? | Quorum rule |
| Scope | Bound to digest, config, env, and stage? | Release manifest |
| Evidence | Are tests, security, compatibility, health, and rollback complete? | Evidence set |
| Provenance | Does evidence include source, timestamp, and release ID? | Attestation/report |
| Freshness | Do TTLs exist per evidence type? | Evidence policy |
| Response deadline | Are response cutoffs and timezones set? | Approval request |
| Deployment window | Are permitted rollout windows scheduled? | Change calendar |
| Approval validity | Does an expiration timestamp exist? | Approval record |
| Timeout | Does expiration block/escalate? | Workflow rule |
| Invalidation | Do artifact/config edits trigger re-approval? | Policy test |
| Emergency | Does break-glass have narrow scope, TTL, and post-review? | Incident runbook |
| Audit | Are decisions append-only and traceable? | Audit events |
| Promotion | Does each traffic stage have fitting gates? | Rollout policy |
| Contract | Do destructive migrations have dedicated approvals? | Migration gate |

## 18. Self-Check Questions

**Question 1.** How does an automated quality gate differ from a manual approval gate?

*Suggested answer:* Automated gates verify measurable conditions like tests, scans, health, and metrics. Manual approval is a human decision by an authorized person grounded in evidence, scope, and risk. Approvals cannot turn a failed hard gate into pass.

**Question 2.** Why must approvals bind to image digests and config revisions?

*Suggested answer:* To guarantee the actual deployed artifact and configuration match what the approver reviewed. Changing digest/config invalidates prior approvals.

**Question 3.** How does a response deadline differ from approval validity?

*Suggested answer:* Response deadline is the cutoff for approvers to reply. Approval validity is how long a granted approval remains usable. Both differ from the deployment window.

**Question 4.** If an approver misses the deadline, what should the pipeline do?

*Suggested answer:* Block/expire the request, escalate, and require a new schedule or approval. Never treat silence as consent.

**Question 5.** When is database owner approval needed?

*Suggested answer:* When modifying schemas, backfills, constraints, indexes, data migrations, or operations affecting data integrity/recoverability.

**Question 6.** Does a 5% Canary approval automatically authorize ramping to 100%?

*Suggested answer:* Not by default. Approvals must constrain stage/traffic scope; each promotion step requires fitting gates and evidence, and potentially fresh approvals.

**Question 7.** When is evidence considered stale?

*Suggested answer:* When artifacts/configs change, reports pass their TTL, Canary metrics come from a different candidate, or environments/dependencies shift enough that evidence is no longer representative.

**Question 8.** What controls does break-glass require?

*Suggested answer:* Bound incident ID, narrow scope, dedicated break-glass authority, short TTL, complete audits, and post-incident review.

## Conclusion

A trustworthy approval gate connects the right **authorized people, release scope, deadlines, and evidence**. Classify risk first, build a domain-based approval matrix, define quorum, and separate authors from approvers when needed. Every decision must bind to image digest, config revision, environment, rollout stage, and provenance-backed evidence.

Separate response deadlines, deployment windows, evidence freshness, and approval validity into distinct milestones. On timeouts or missing evidence, hold gates in blocked/expired states and escalate per policy. When artifacts or scopes change, re-evaluate approvals. For Canary, Blue-Green, and destructive migrations, enforce gates per promotion/destructive stage. Store decisions as append-only history and govern break-glass via incidents, TTLs, and post-reviews so releases remain traceable and auditable.
