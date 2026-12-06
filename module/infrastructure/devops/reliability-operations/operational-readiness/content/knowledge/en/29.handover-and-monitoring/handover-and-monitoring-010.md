# Updating Documentation from Discrepancies Found in Initial Operations

Once a service enters production, how the system behaves in reality frequently exposes details absent from design, rehearsals, or staging. Traffic may concentrate on an unexpected endpoint; a dependency may show different latency than test benchmarks; operators may need a manual step missing from the runbook; alerts may fire louder than expected; a vendor contact may be stale; or assumptions around access, data, and capacity may no longer hold. These discrepancies must be captured and converted into controlled documentation updates.

Updating documentation from initial operations creates a feedback loop between production and operational records. The aim is ensuring records reflect verified state, helping on-call engineers and owners make sound decisions, reducing reliance on personal memory, and keeping future changes grounded in current reality. Updating is more than wordsmithing: it may mean adjusting architecture views, dependency maps, the service catalog, runbooks, alerts, SLIs/SLOs, capacity assumptions, support contacts, recovery procedures, known issues, or the risk register.

Within `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, this activity sustains post-go-live readiness. The service owner must connect findings from monitoring, incidents, support, on-call, vendors, and users with evidence, owners, change decisions, and validation outcomes. A record is considered updated only after the change is reviewed, saved in the right place, communicated to its users, and verified to match production behavior.

## 1. Objectives and Scope of Documentation Updates

Documentation updates aim to:

- Reflect how the service actually runs in production.
- Correct inaccurate or outdated assumptions after observing real traffic and dependencies.
- Add operational, recovery, or escalation steps operators genuinely need.
- Tune monitoring, alerts, and dashboards from live signals.
- Update ownership, contacts, access permissions, and support boundaries.
- Record known issues, workarounds, residual risks, and verified limits.
- Keep architecture, data flows, configuration, and inventories consistent.
- Supply evidence for reviews, audits, changes, and subsequent readiness decisions.
- Communicate updates to on-call, support, engineering, and relevant stakeholders.

Scope spans service profiles, operational records, architecture, security, data, dependencies, support, recovery, and governance decisions. Not every discrepancy warrants an immediate doc edit. An isolated signal could be noise or lack sufficient data; verify before changing canonical records.

### Typically Impacted Document Groups

| Record group | Content potentially needing updates |
|---|---|
| Service profile/catalog | Purpose, owners, tier, user journeys, environments, support hours |
| Architecture | Components, trust boundaries, network paths, failure domains, data flows |
| Dependency inventory | Providers, products, endpoints, regions, quotas, owners, support contacts |
| Configuration | Config keys, sources of truth, defaults, overrides, rollout behavior |
| Runbooks | Diagnosis, mitigation, recovery, validation, escalation, stop conditions |
| Monitoring/alerting | Metrics, thresholds, routing, dashboards, suppression, actions |
| SLIs/SLOs | Indicators, measurement windows, targets, exclusions, error budgets |
| Capacity/performance | Traffic profiles, headroom, limits, scaling, saturation |
| Security/access | Roles, principals, access paths, secret references, audits, and revocation |
| Backup/recovery | Backup scope, restore order, RTO/RPO, validation, dependencies |
| Incident/support | Severities, contact trees, handoffs, communications, and vendor cases |
| Known issues/risks | Symptoms, impact, workarounds, owners, expiry, acceptance |
| Release/cutover | Deployment sequences, rollback boundaries, compatibility, guardrails |
| Handover | Responsibility matrices, tool access, open actions, and training |

Explicitly identify which document is the source of truth. Details like an owner may appear in the service catalog, runbooks, and dashboards; if each is edited independently, they quickly drift out of sync.

## 2. Distinguishing Operational Discrepancies from Documentation Defects

Not every observed variance means the documentation is wrong. The system may be deviating from design, the document may be wrong, or initial requirements may not fit reality.

| Finding type | Meaning | Handling direction |
|---|---|---|
| Documentation defect | Record misstates verified state | Fix content and bump version |
| Operational drift | Runtime/config drifted from approved state | Investigate change, restore, or approve change |
| Design assumption gap | Design assumptions do not fit production | Assess design and risk; update architecture if approved |
| Procedure gap | Operator needs steps missing from runbooks | Verify steps, add guidance, and test |
| Observability gap | Missing signals to detect/localize issues | Add metrics/logs/traces/alerts and test |
| Ownership gap | Accountable person or team unclear | Update responsibility matrix and service catalog |
| External change | Vendor, API, contract, or dependency changed | Verify source and update inventory/plans |
| Unknown behavior | Insufficient evidence to conclude | Open investigation; log uncertainty and bounds |

Example: a runbook lists database endpoint `db-a` while runtime connects to `db-b`. Either documentation went stale post-migration, or config drift sent the app to the wrong endpoint. Updating the runbook to `db-b` before investigating risks legitimizing an unapproved change.

### Triage Questions

- Is the observed behavior approved?
- Does a change record or release explain the variance?
- From which source and timestamp was runtime state observed?
- Was current documentation accurate at launch time?
- Does the variance create impact, security exposure, or data integrity concerns?
- Should the system change, the documentation change, or both?
- Which tests or telemetry can verify it?

If runtime deviates wrongly from design, prioritize risk control and change handling. Documentation must reflect the approved post-decision state, never disguise drift.

## 3. Discovery Sources in Initial Operations

Discrepancies surface from both technical telemetry and human feedback.

### Automated Sources

- Metrics, logs, traces, and alert events.
- SLI/SLO reports and error budget consumption.
- Deployment, configuration, and audit events.
- Health/readiness transitions, restarts, and crash history.
- Queue lag, retries, dead-letter queues, and reconciliation.
- Database queries, connection pools, and failover logs.
- Capacity, autoscaling, quota, and cost telemetry.
- Security findings, IAM audits, and certificate/secret inventories.
- Vendor status, API responses, rate limits, and support cases.
- Backup jobs, restore results, and recovery timelines.

### Human Sources

- On-call notes and shift handovers.
- Incident reviews and postmortems.
- Support tickets and customer feedback.
- Operator walkthroughs and runbook feedback.
- Business operations and reconciliation reports.
- Vendor engineers or partner feedback.
- Security, privacy, compliance, and audit reviews.
- Hypercare checkpoints and release retrospectives.
- Training, shadowing, and reverse-shadowing observations.

### Recording Traceable Sources

Every finding needs origin references: alert ID, incident ID, deployment ID, test run, support case, dashboard time range, or interview note. Record timestamp, timezone, service version, environment, region, and scope. Avoid vague notes like "on-call says timeouts happen often" whenever representative logs/traces or tickets can be linked.

Interview observations still hold value, provided you log the source person, role, date, and verification method. Where telemetry is lacking, that finding can spawn an action to add observability.

## 4. Collecting and Describing Discrepancies

A finding should state both expected and observed conditions. Simple structure:

- **Expected:** what current records or criteria state.
- **Observed:** what production exhibits.
- **Evidence:** supporting data, source, and timestamps.
- **Impact:** effect on operations, users, or risk.
- **Scope:** service, component, environment, region, tenant, or workflow.
- **Decision needed:** whether to fix records, systems, policies, or investigate further.
- **Owner:** person accountable for triage.

Example:

"Current runbook states database failover completes in roughly 2 minutes. During two production failovers in region-a, the app took 7–9 minutes for connection pools to recover and synthetic order transactions succeeded only after 8 minutes. Evidence includes DB events, application logs, connection pool metrics, and synthetic results in incidents INC-1042 and INC-1088. Need to check timeout/reconnect policies, update recovery expectations, and assess RTO impact."

Avoid vague notes like "database is slow" or "runbook is wrong." Specific scope, timing, and evidence make findings far easier to triage.

### Separating Facts from Hypotheses

Record separately:
- Fact: directly observed metric or event.
- Hypothesis: plausible explanation not yet verified.
- Assumption: premise used for planning.
- Unknown: area lacking data to conclude.

Never write hypotheses into official records as established facts. If an interim warning is needed, clearly mark investigation status and review date.

## 5. Evaluating Evidence Quality

Strong evidence must be reliable enough for another reviewer to verify independently.

Assess across dimensions:

- **Authenticity:** comes from an identifiable system or person.
- **Relevance:** ties directly to the finding and scope.
- **Freshness:** recent enough to reflect current version/runtime.
- **Completeness:** includes needed timestamps, regions, versions, and context.
- **Representativeness:** reflects actual workloads and scenarios under review.
- **Integrity:** preserves original content or carries checksums/versions where needed.
- **Independence:** verified beyond the action executor alone.
- **Accessibility:** reviewers and operators hold appropriate read permissions.

### Examples of Evidence

- Metric snapshots across a high-traffic window.
- Traces linking request IDs to dependency calls.
- Audit logs showing principals and actual actions.
- Deployment records showing config/image versions.
- Incident timelines and support cases.
- Synthetic tests after runbook updates.
- Restore drill reports and reconciliation results.
- Contact verification records from vendor portals.

Dashboard screenshots can illustrate points yet cannot replace raw data queries or logs when establishing trends. One successful test does not guarantee stable behavior; examine sample size, variance, and test conditions.

### Protecting Evidence

- Redact secrets, tokens, private keys, and unnecessary personal payloads.
- Never copy customer data into widely shared documents.
- Retain raw evidence per retention policy.
- Use permissioned links rather than uncontrolled attached copies.
- Note clearly if evidence was redacted or aggregated.
- Preserve timestamps/timezones and originating sources.
- Apply legal hold/incident retention where relevant.

## 6. Triaging and Prioritizing Discrepancies

Do not update findings strictly in arrival order. Triage decides what requires immediate action, what needs investigation, and which records must change.

### Assessment Dimensions

- Impact on availability, integrity, confidentiality, and recovery.
- Impact on critical service paths or multiple tenants/regions.
- Risk of operators taking wrong actions if following current docs.
- Security risks or compliance/obligation breaches.
- Risk of distorting go/no-go or risk acceptance decisions.
- Occurrence frequency and exposure duration.
- Availability of verified workarounds.
- Confidence level of evidence.
- Whether runtime changes require change approval.
- Dependencies on vendors, procurement, or other teams.

### Reference Priority Tiers

| Level | Characteristics | Action |
|---|---|---|
| P0 / Critical | Wrong records could cause data loss, destructive steps, compromise, or major outage | Alert immediately, block unsafe guidance, trigger incident/risk process |
| P1 / High | Affects key capabilities or slows response/recovery | Assign owner and tight deadline; review on short cadence |
| P2 / Medium | Workaround exists, limited scope, or reduces operational efficiency | Add to backlog with owner and plan |
| P3 / Low | Formatting issues or polish not affecting critical actions | Fix on documentation cycle |

Use official organizational taxonomies where available. Never downgrade priority because a document is hard to edit or its owner is busy.

### Separating System Remediation from Documentation Updates

One finding may require two actions:
1. Fix runtime/config or controls to bring the service to a safe state.
2. Update documentation once the target state is approved and verified.

Never close a finding solely by editing docs when the underlying cause is a production bug. Conversely, after fixing systems, still update runbooks/architecture if old content no longer matches.

## 7. Controlled Documentation Update Process

Recommended lifecycle:

~~~mermaid
flowchart TD
    A[Operational discrepancy detected] --> B[Gather evidence and scope]
    B --> C[Triage: defect, drift, design gap, or unknown]
    C --> D[Assess impact, priority, and risk]
    D --> E{Runtime/control change needed?}
    E -->|Yes| F[Change plan and approval]
    E -->|No| G[Draft document change]
    F --> H[Execute and verify runtime]
    H --> G
    G --> I[Review content and source of truth]
    I --> J[Publish version and notify owners]
    J --> K[Walkthrough / test / confirm usability]
    K --> L[Close finding and update risk register]
    L --> M[Monitor recurrence and stale content]
~~~

Steps:

1. Log finding and origin references.
2. Verify variance and runtime state.
3. Classify as documentation defect, drift, design gap, or unknown.
4. Assess impact and priority.
5. Identify affected documents/sources of truth.
6. Check if runtime changes, approvals, or security reviews are required.
7. Draft updates and link evidence.
8. Conduct technical and operator reviews.
9. Execute separate change records if runtime changes are involved.
10. Publish to the canonical repository/catalog and bump version.
11. Notify impacted teams and run knowledge transfer if needed.
12. Verify new content via walkthroughs or tests.
13. Close the finding once acceptance criteria pass.
14. Update risks, known issues, and review dates.
15. Monitor whether the variance recurs.

### Never Update Docs Before Verifying Target State

If runtime drifted, decide first whether to revert runtime to design or approve a new target state. Once decided and verified, update documentation to reflect the approved state. This prevents documentation from codifying unmanaged configurations.

## 8. Identifying Affected Documents and Sources of Truth

A single discrepancy can touch multiple artifacts. Before editing, list affected artifacts and identify where canonical data lives.

For instance, owner details may appear in:
- Service catalog.
- On-call schedule.
- Incident runbooks.
- Escalation matrices.
- Handover packages.
- Dashboard annotations.

If the service catalog is the source of truth for owners, other documents should reference it or sync via automation. Never maintain separate hard-coded owner lists inside every runbook.

### Source of Truth Matrix

| Information | Common canonical source | Referencing documents |
|---|---|---|
| Service owner/tier | Service catalog | Runbooks, ORR, dashboards |
| Architecture/components | Architecture repository | Dependency maps, recovery plans |
| Runtime configuration | Config repository/platform | Runbooks, deployment guides |
| Secret references | Secret manager | Integration records, runbooks |
| Certificate status | PKI/certificate manager | Service inventory |
| Vendor entitlements | Contract/vendor management | Support runbooks |
| On-call routing | Paging platform/schedules | Incident runbooks |
| SLIs/SLOs | SLO repository/service catalog | Dashboards, ORR |
| Capacity limits | Platform/cloud quota sources | Capacity plans |
| Backup/restore policies | Backup platform/policy repository | Recovery runbooks |
| Risk acceptances | Risk register/GRC system | ORR decision records |

Tool names vary across organizations. What matters is knowing the canonical source, owner, update permissions, and how to detect stale copies.

## 9. Updating Service Profiles and the Service Catalog

Service profiles explain what a service does, who owns it, who uses it, and how to get support.

After initial operations, check:

- Service name, purpose, and business capability.
- Service tier/criticality.
- Business owner, service owner, technical owner, and backups.
- User/tenant scope and supported regions.
- Production endpoints and support hours.
- On-call groups, escalation paths, and service desk queues.
- Upstream/downstream dependencies.
- Data classification and trust boundaries.
- SLIs/SLOs and service status dashboards.
- Known issues, maintenance windows, and lifecycle states.

If live traffic reveals more consumers, tenants, or workflows than designed, update scope and dependencies. If owners changed, sync the source of truth and referencing links.

Never store sensitive details like secrets, internal admin credentials, or customer data in widely accessible service catalogs.

## 10. Updating Architecture and Dependency Maps

Production may reveal network paths, failure domains, or integrations differing from design diagrams.

Details to review:
- Actual components and versions.
- Request/event flows.
- Network paths, ingress/egress, proxies, and private endpoints.
- DNS, certificates, mTLS, and trust boundaries.
- Databases, caches, queues, object storage, and regions.
- External providers, subprocessors, and service tiers.
- Failover paths, shared dependencies, and single points of failure.
- Data flows and retention boundaries.
- Control plane/runtime dependencies.
- Recovery dependencies and sequence.

### When to Update Diagrams

- A new service appears in traces or network flows.
- Live traffic traverses a different gateway/proxy.
- A provider changed endpoints or regions.
- A component moved to a managed service.
- Failover uses a different path than primary.
- A dependency carries a larger blast radius than predicted.
- Data flows or trust boundaries shifted.
- A workaround became a recurring operational procedure.

Architecture diagrams must state scope, environment, version/as-of date, and owner. If a diagram reflects only one region, never present it as global topology.

### Verifying Diagrams

Cross-check deployment manifests, cloud inventories, network policies, traces, DNS, and owner confirmations. Never rely on one trace as complete topology; distinguish paths by request class, region, and failure mode.

## 11. Updating Runbooks from Live Execution

Runbooks are where operational discrepancies hit hardest. Wrong steps can prolong outages or lose data.

Update sources:
- Diagnostic steps fail to isolate causes.
- Commands no longer match runtime versions.
- Required permissions differ from documentation.
- Operations need additional preconditions.
- Recovery takes longer than documented.
- Incident workarounds proved effective.
- New alerts need procedures.
- Vendor support requests specific diagnostics.
- Steps carry undocumented side effects or rollback limits.

### Runbook Update Structure

Each update should state:
- Triggers and symptoms.
- Scope/impact.
- Preconditions and access.
- Diagnosis steps.
- Expected output and interpretation.
- Verified actions/commands.
- Timeouts/retries and limits.
- Stop conditions.
- Rollback/recovery.
- Post-checks and business validation.
- Escalation and communication.
- Evidence/sources and applicable versions.

### Testing Runbooks

After editing:
1. Author or SME verifies technical accuracy.
2. Another operator walks through the content.
3. Execute in a suitable environment if actions exist.
4. Compare expected vs. actual outcomes.
5. Verify link and tool access permissions.
6. Log remaining gaps.
7. Publish and announce.

Never test destructive or uncertain commands on production. Use staging, dry-runs, or isolated copies where appropriate.

## 12. Updating Monitoring, Alerts, and Dashboards

Initial operations reveal which signals help, which generate noise, and where detection blind spots exist.

### Common Discrepancies

- Alert thresholds too sensitive, causing constant paging.
- Thresholds too high, so users spot failures before on-call.
- Metrics lack region, tenant, version, or dependency breakdowns.
- Dashboards omit queue age, saturation, or business outcomes.
- Alerts lack owners or route to wrong teams.
- Alerts lack runbooks/actions.
- Telemetry drops while the service is degraded.
- Metric cardinality spikes from uncontrolled labels.
- Synthetic checks stay green while real transactions fail.
- Alert suppression masks a separate failure mode.

### Update Workflow

1. Identify symptoms or blind spots via incidents/metrics.
2. Define required signals and their purpose.
3. Pick metrics/logs/traces or synthetic checks.
4. Define scope, units, aggregations, windows, and thresholds.
5. Set owners, routes, severities, and runbooks.
6. Test alerts using synthetic events or fault scenarios.
7. Monitor false positives/false negatives across an observation window.
8. Update dashboards, alert catalog, and documentation.
9. Notify on-call and review after one operational cycle.

### Alerts Must Be Actionable

Alerts must identify service/component, environment, region, severity, symptom, owner, and runbook. If an alert simply says "latency high," operators need ways to distinguish app, network, or dependency causes. Never put secrets or raw personal data in labels.

## 13. Updating SLIs/SLOs and Error Budgets

Production data may show SLIs fail to measure true user journeys or SLOs miss service goals.

Check:
- Do SLIs measure user-relevant outcomes?
- Do denominators capture the right requests/transactions?
- Are failed or synthetic requests handled consistently?
- Are measurement windows and aggregations suitable?
- Are internal failures separated from dependency/provider failures?
- Do SLO targets balance business needs with real capability?
- Do error budget alerts route to the right owners?
- Does burn rate suffer noise during low traffic or batch windows?
- Do dashboards annotate deploys/incidents?

### Never Alter SLOs Just to Make Reports Look Better

If production misses SLOs, investigate root causes and business impact. Changing targets requires governance approval and rationale. SLIs may be fixed if measurement was flawed, yet historical interpretation must be preserved with change timestamps so trend comparisons stay honest.

For instance, an availability SLI previously counted gateway HTTP 2xx while ignoring downstream transaction failures. If users still failed to check out, that metric misrepresented journey success. Redefine business transaction success, backfill if feasible, and document pre/post comparison limits.

## 14. Updating Capacity and Performance Assumptions

Live production traffic typically differs from load tests. Update assumptions from representative observations.

Data to review:
- Peak and average request/transaction rates.
- Traffic mix by endpoint, tenant, region, and hour.
- Payload sizes, concurrency, and connection churn.
- CPU, memory, disk, network, and database saturation.
- Queue arrival/processing rates and oldest message age.
- Cache hit/miss ratios and cold-start effects.
- Retry amplification and reconnect bursts.
- Vendor quotas, rate limits, and costs.
- Autoscaling delays, warm-up times, and minimum replicas.
- Headroom during rolling restarts/failovers.

### When Updating Capacity Plans

Record observation windows, release versions, workload mixes, sample sizes, and conditions. Separate anomalous spikes from a new baseline. When capacity thresholds shift, verify autoscalers, alerts, quotas, and cost guardrails. Never raise limits without evaluating downstream dependency impact.

## 15. Updating Configuration and Runtime Behavior

Production may carry overrides, environment variables, or platform defaults absent in staging. Document effective configs and sources of truth.

Update when finding:
- Unused config keys.
- Defaults differing from runtime.
- Missing environment overrides.
- Feature flags differing from plans.
- Timeouts/retries/circuit breakers misrepresenting actual behavior.
- Unreloaded secret/certificate versions.
- Config drift across replicas/regions.
- Unaudited or non-rollbackable config changes.

### What to Document

- Config name and purpose.
- Source of truth and owner.
- Defaults/allowed ranges.
- Environment/region overrides.
- Effective runtime value or how to inspect it.
- Change workflow and approval.
- Secret references (never secret values).
- Validation and rollback.
- Impact if misconfigured.

If runtime differs from docs, check change/audit logs first. Never put sensitive production values into broadly readable docs.

## 16. Updating Security, Access, and Data Handling

Operational experience may uncover overly broad roles, unaudited remote access, data more sensitive than assumed, or credential rotations breaking consumers.

Update:
- Principals, roles, resource scopes, and owners.
- JIT/break-glass procedures.
- Approvals and audit evidence.
- Vendor access/session controls.
- Secret/certificate references and rotation dependencies.
- Data classification, flows, retention, and residency.
- Logging/redaction requirements.
- Security incident contacts and notification paths.
- Revocation/decommissioning workflows.
- Access review cadence.

Never put credentials or sensitive investigation details into general documentation. If compromise is suspected, trigger the security incident process before editing docs. Afterwards, record publishable outcomes, controls, and links to restricted evidence.

## 17. Updating Dependencies, Vendors, and Contacts

Vendors, APIs, or partners may alter behavior, support tiers, endpoints, quotas, or contacts post-go-live.

Check:
- Active product/service/edition.
- Accounts, tenants, regions, and endpoints.
- API/SDK versions and deprecation notices.
- Quotas, rate limits, and support entitlements.
- Primary/backup contacts and emergency channels.
- Status pages and maintenance notifications.
- Data processing/subprocessors.
- Vendor case IDs and response behavior.
- Fallbacks and escalation paths.

If contacts fail to respond or entitlements differ from contracts, log a finding and assign the vendor relationship owner to verify. Never swap in unverified contacts found online without confirming support authority.

## 18. Updating Backup, Restore, and Recovery Procedures

After restore drills or incidents, real recovery timing and sequence may diverge from documentation.

Update:
- Backup scope, frequency, and retention.
- Restore points and sources of truth.
- Recovery sequencing across databases, keys, identity, network, and apps.
- Required access/approvals.
- RTO/RPO targets and actual measured results.
- Provisioning times, data retrieval, and replay.
- Integrity checks and business reconciliation.
- Failover/failback conditions.
- Vendor dependencies and support escalation.
- Recovery limitations and known issues.

Never revise RTO/RPO targets in documentation merely because one drill missed them. Record actual results, find causes, and open corrective actions. Targets change only through authorized decisions and business impact assessments.

## 19. Updating Incident, Support, and Known Issues

Initial incidents commonly expose symptoms, queries, or workarounds missing from runbooks. After post-incident reviews, update records accordingly.

A known issue record needs:
- ID, title, and service/version.
- Symptoms and detection cues.
- Scope/impact.
- Triggers or occurrence conditions.
- Verified workaround.
- Risks and limits of the workaround.
- Owner and escalation.
- Fix status/target version if known.
- Review/expiry date.
- Evidence and incident references.

Never document unverified workarounds as standard steps. Mark them clearly as temporary, bounded, and approved. When fixes ship, verify versions, run regression checks, and retire known issues per process.

### Support Feedback

Analyze tickets by category, handle time, team transfers, and recurring questions. If support constantly asks how to reset tokens or identify tenants, add runbook steps or service catalog fields. Never copy customer personal data into shared docs.

## 20. Updating Ownership and the Responsibility Matrix

Initial operations may show tasks falling between teams, two teams assuming the other owns a task, or on-call lacking execution permissions.

Update:
- Service owner and accountable roles.
- Technical component owners.
- Operational/on-call owners.
- Data/security/vendor owners.
- Primary/secondary/backup contacts.
- Decision authority and escalation.
- Support hours and coverage.
- Handover boundaries between delivery and operations.

Ownership findings need formal assignment decisions, not merely renaming someone in a doc. Verify receiving persons/teams consent and hold required permissions, skills, and coverage.

## 21. Managing Documentation as Lifecycle Artifacts

Every record needs an owner, status, version, review date, and link to its canonical source.

Recommended metadata:
- Document ID/title.
- Service/component and scope.
- Owner/maintainer.
- Reviewer/approver if required.
- Version and change reference.
- Created/updated/reviewed dates.
- Status: draft, reviewed, published, superseded, retired.
- Source of truth and related artifacts.
- Classification/access level.
- Review cadence/triggers.
- Evidence references.

Do not duplicate metadata manually if your repository tracks it automatically. What matters is that readers know where current docs live and who maintains them.

### Versions and History

- Every change links to a commit/change record or revision history.
- Brief summary of change content and rationale.
- Links to related findings/incidents/tests.
- Retain old versions per retention policy.
- Mark replaced documents superseded.
- Never silently edit content affecting production operations.

## 22. Reviewing and Approving Documentation Changes

Review rigor scales with content and impact. Typo fixes may need only owner review; changes to restore commands, access roles, or security workflows need domain experts and formal approval.

### Reference Review Matrix

| Change type | Reviewers typically needed |
|---|---|
| Service profile/owners | Service owner, support/operations |
| Architecture/dependencies | Technical/architecture owner, platform |
| Production operation runbooks | Operator/SME, service owner |
| Backup/restore | Database/data owner, recovery owner |
| Security/access/data flows | Security/IAM/privacy owner |
| SLIs/SLOs/alerts | SRE/service owner/on-call |
| Capacity/quotas | Platform/performance/finance when needed |
| Vendor/support | Vendor relationship/procurement |
| Customer communications | Business/support/communications |
| Risks/exceptions | Risk owner and authorized approver |

### Review Checklist

- Does content reflect an approved state?
- Are evidence and sources accessible?
- Are scope/version/environment clear?
- Do operational steps have preconditions and stop conditions?
- Does it introduce new risks or contradict other docs?
- Do links, commands, contacts, and owners work?
- Are secrets and sensitive data absent?
- Can another operator use it without asking the author?
- Is training or notification needed?

## 23. Verifying Documentation After Updates

Content review is necessary yet insufficient. Test practical usability under realistic conditions.

### Verification Methods

- **Desk review:** SMEs verify logic and sources.
- **Walkthrough:** operators step through instructions and flag gaps.
- **Tabletop:** scenario-test decisions and escalation.
- **Technical test:** run commands/queries/health checks in safe environments.
- **Synthetic validation:** test alerts, routes, and business flows.
- **Rehearsal:** full workflow exercise with actual roles.
- **Link/access test:** confirm target users can open docs and tools.

### Completion Criteria

- Content matches target version and scope.
- All critical links and references open.
- Commands or queries tested in suitable environments.
- Owners/backups and escalation paths confirmed.
- Expected results and failure branches clear.
- Operators need zero tacit knowledge from authors.
- Evidence saved and linked findings updated.
- Target audience notified or trained if needed.

If a step cannot be tested due to missing environments, mark it unverified rather than verified.

## 24. Publishing and Communicating Changes

Updated docs work only when users know they changed and can access the right version.

### Publishing

- Commit content to the canonical repository/catalog.
- Verify version, title, scope, and owner.
- Update links from the service catalog/runbook index.
- Mark old copies superseded or retired.
- Verify permissions and discoverability.
- Record change/evidence references.

### Notifying

Notify:
- Active on-call and support shifts.
- Service/component owners.
- Relevant SRE/platform/security/data teams.
- Vendor coordinators on contact updates.
- Business operations if user processes changed.
- Other dependent teams.

Announcements should state what changed, why, effective time, who is impacted, required actions, and where the current version lives. For urgent updates, use incident/change channels per policy and follow up with formal revisions.

## 25. Managing Stale and Obsolete Documentation

Stale documentation can be riskier than missing docs because operators trust it as verified.

Indicators:
- Owners left the team.
- Links or portals fail to open.
- Endpoints, commands, or API versions changed.
- Contacts/entitlements expired.
- Runbooks reference nonexistent steps.
- Architecture diverges from runtime.
- SLIs/SLOs or alerts were retired.
- Docs unreviewed after major incidents/changes.

### Handling Workflow

1. Flag `needs-review` or `stale` per workflow.
2. Assess risk if people keep using it.
3. Warn operators if steps could trigger errors.
4. Assign an owner and review deadline.
5. Update, supersede, or retire.
6. Verify referencing links and users.
7. Log history and close the finding.

Do not delete old records needed for audit trails; update status and point to replacements.

## 26. Tracking Production-Originated Actions and Residual Risks

Not every discrepancy gets fixed immediately. Some need remediation, others need workarounds or risk acceptance.

Every action requires:
- Finding/risk ID.
- Expected/observed/evidence.
- Severity/impact and uncertainty.
- One accountable owner.
- Due date and milestones.
- Dependencies/blockers.
- Acceptance criteria.
- Verification owner.
- Risk approver if needed.
- Review/expiry date.
- Status and audit trail.

### Reference Statuses

- New: newly logged.
- Triaging: under verification and classification.
- Planned: has owner and plan.
- In progress: actively worked.
- Blocked: awaiting specific conditions.
- Ready for verification: change finished.
- Verified: criteria met with evidence.
- Accepted risk: valid decision with expiry.
- Reopened: verification failed or issue returned.
- Closed: finished per process, retaining history.

Never close an action just because docs were edited. If content describes a new procedure, run a walkthrough or test proving operators can execute it.

## 27. Scheduled and Event-Triggered Updates

Some records review on cadence; others need immediate updates on triggers.

### Periodic Reviews

Often monthly/quarterly or on organizational cadence:
- Service profiles and owners.
- Architecture/dependency maps.
- Vendor contacts/entitlements.
- Runbooks and links.
- Alert inventory and routing.
- Capacity assumptions.
- Recovery/RTO/RPO.
- Access and secret lifecycles.
- Known issues and residual risks.

### Immediate Review Triggers

- Incidents or near misses.
- Releases, migrations, or architecture changes.
- SLI/SLO or traffic pattern shifts.
- Vendor/API/contract/region changes.
- Security findings or access anomalies.
- Restore/failover exercises.
- On-call/ownership changes.
- Customer journey or product feature changes.
- Audit findings or regulatory updates.
- Runbook walkthroughs exposing wrong/missing steps.

Review cadences never replace trigger-based updates. A runbook with flawed steps must be fixed immediately, not left until the quarterly review.

## 28. Measuring Documentation Update Quality

Metrics show whether the feedback loop functions and records remain current.

Reference metrics:
- Share of findings with evidence, scope, and owners.
- Time from discovery to triage.
- Time from verification to publication.
- Share of actions closed post-verification.
- Share of critical runbooks walked through in period.
- Share of verified owners/contacts.
- Share of accessible links/documents.
- Stale record counts by criticality.
- Incidents linked to documentation defects.
- Recurrence rate of identical findings.
- Share of changes with synchronized documentation.
- Share of on-call/support notified of updates.
- Overdue known-issue reviews.
- Share of alerts with runbooks and owners.

Do not optimize doc update volume or publication speed by skipping reviews. Measure quality and effectiveness: can operators find info, resolve faster, and avoid repeat mistakes?

## 29. Example: Database Failover Runbook Differs from Reality

Post-go-live, database failovers occur more often than expected. The runbook claims apps recover automatically in 2 minutes; telemetry reveals stale connection pools take 7 minutes to time out while workers keep retrying during primary node switching.

### Finding

- Expected: API and workers recover in 2 minutes.
- Observed: synthetic order transactions recover after 8 minutes.
- Evidence: DB failover events, pool metrics, retry logs, worker lag, and synthetic traces.
- Impact: user request timeouts and queue age climb; recovery breaches internal targets.
- Hypothesis: pool validation and reconnect backoff do not match failover behavior.

### Resolution

1. Open a finding linking related incidents.
2. DBA confirms failover timeline and endpoint behavior.
3. Application owner reviews pool validation, connect timeouts, and retry budgets.
4. SRE sets recovery SLIs and alerts on recovery duration.
5. Test adjustments in staging via failover simulation.
6. Verify zero duplicate requests/jobs and zero connection storms.
7. Pass change approval and controlled rollout.
8. Update runbook with symptoms, queries, actions, stop conditions, and expected recovery.
9. Update recovery expectations based on evidence and authorized SLO/RTO decisions.
10. Another operator walks through and confirms usability.

Do not merely swap "2 minutes" to "8 minutes." Address root causes where feasible and separate targets from actual recovery times.

## 30. Example: Real-World Traffic Alters Capacity and Alerts

During hypercare, traffic concentrates on one large tenant. Average request rate runs below forecast, yet burst concurrency and payload sizes exceed load tests. CPU alerts stay silent while connection pool waits and queue age climb.

### Discrepancies Found

- Workload mix in load tests was unrepresentative.
- Dashboards lacked a tenant/cohort dimension.
- Alerts watched CPU, yet the bottleneck was connection acquisition.
- Capacity plans omitted bursts and retry amplification.
- Runbooks lacked steps to spot pressure-driving tenants.

### Documentation Updates

- Record per-tenant traffic profiles using aggregated, access-controlled data.
- Add connection pool wait, queue age, and saturation signals.
- Update dashboards and alert owners/routes.
- Update capacity models, burst assumptions, and headroom.
- Add runbook steps for tenant triage, throttling, and escalation.
- Test alerts against representative workloads.
- Evaluate fairness and business impact before throttling tenants.

Threshold or throttle policy changes require change approval and proper communication. Never add sensitive customer identifiers into metric labels where cardinality or privacy risks arise.

## 31. Example: Support Uncovers Stale Contacts and Escalations

During the first incident, support opens a vendor ticket via an old contact; emails bounce and the portal demands a different account reference. The internal owner also switched teams.

### Resolution

1. Log incident reference and escalation delay.
2. Vendor relationship owner verifies portal, account, and entitlements.
3. Procurement checks current contracts and support tiers.
4. Service owner designates internal primary/backup owners.
5. Update the vendor inventory source of truth and support runbook references.
6. Test opening cases using the organizational account safely.
7. Test emergency channels and escalation paths.
8. Notify on-call/support and retire stale links.
9. Add contact verification to review cadences and renewal triggers.
10. Close finding once contacts are verified and operator walkthrough passes.

Never store personal emails or sensitive data beyond necessity. Use role mailboxes/portals with appropriate access controls.

## 32. Discrepancy and Documentation Change Record Template

Equivalent data structures or tickets can be used:

~~~yaml
discrepancy:
  id: OPS-DOC-2026-018
  service: order-service
  source:
    type: incident
    reference: INC-1088
    environment: production
    observed_at: "2026-11-29T10:14:00+07:00"
  document:
    id: RUNBOOK-DB-FAILOVER
    version: "2.3"
    section: "Connection recovery"
  expected: "Connection pool recovers within 2 minutes"
  observed: "Synthetic transactions recover after 8 minutes"
  evidence:
    - "evidence://incident/INC-1088/timeline"
    - "evidence://metrics/order-db-pool"
  impact: "API timeouts and queue age increase during failover"
  classification: operational-gap
  priority: high
  owner: order-service-owner
  action:
    - "Inspect pool validation and reconnect policy"
    - "Rehearse failover in staging"
    - "Update runbook once behavior is verified"
  acceptance_criteria:
    - "Failover test meets approved recovery target"
    - "No duplicate side effects"
    - "Operator walkthrough passes"
  verification_owner: sre-reviewer
  status: in_progress

documentation_change:
  id: DOC-CHANGE-2026-041
  artifact: RUNBOOK-DB-FAILOVER
  source_of_truth: "operations-repository"
  reason: "Updated per evidence from INC-1088"
  reviewers:
    - database-owner
    - application-owner
    - oncall-representative
  approval: change-record://CHG-2041
  version_from: "2.3"
  version_to: "2.4"
  published_at: null
  validation:
    method: operator-walkthrough
    status: pending
~~~

Illustrative example. Evidence links, IDs, owners, approvals, and versions must point to real systems. Never include secrets, raw customer payloads, or restricted content in shared records.

## 33. Common Mistakes

- **Editing docs from a single observation:** turns noise into official procedure.
- **Updating docs to legitimize runtime drift:** hides unapproved changes.
- **Fixing only the runbook without fixing system causes:** problems keep recurring.
- **Fixing only runtime without updating docs:** operators still use stale instructions.
- **Not defining sources of truth:** owners, endpoints, and contacts diverge across docs.
- **Omitting versions/scope:** single-region docs get mistaken for global truth.
- **Discarding evidence:** cannot explain why docs changed.
- **Writing hypotheses as facts:** misdirects troubleshooting.
- **Skipping tests on updated runbooks:** commands or permissions may fail.
- **Not announcing updates:** on-call continues following outdated copies.
- **Leaving stale docs unflagged:** operators trust dangerous guidance.
- **Altering SLOs to beautify reports:** masks missed service goals.
- **Putting secrets or customer data in docs:** opens leakage surfaces.
- **Closing findings on publish:** fails to confirm operators can actually apply them.
- **Skipping post-incident reviews:** identical discrepancies hit next time.
- **Updating strictly on schedules:** misses urgent changes needing immediate updates.

## 34. Evidence Required in the Operational Readiness Review

ORR and post-go-live reviews must confirm the production-to-documentation feedback loop works.

| Evidence group | Content to inspect | Review question |
|---|---|---|
| Operational findings | Expected/observed, source, time, scope, and impact | Are discrepancies specifically documented? |
| Evidence provenance | Incident/alert/test/change references and access | Can claims trace back to verifiable sources? |
| Triage/risk | Classification, priority, uncertainty, and decisions | Is drift distinguished from doc defects? |
| Source of truth | Artifact owners, canonical repositories, and cross-references | Does everyone know where the canonical copy lives? |
| Change control | Reviews, approvals, versions, and change records | Are changes governed proportionally to impact? |
| Runbook validation | Walkthroughs, technical tests, and operator feedback | Can another on-call engineer follow it? |
| Monitoring updates | Metrics, thresholds, routes, dashboards, and test results | Do new alerts catch the right symptoms? |
| Architecture/dependencies | Diagrams, data flows, endpoints, owners, and failure domains | Do docs reflect verified production topology? |
| Security/access | Roles, data flows, secret references, and audits | Are access and data described safely and accurately? |
| Capacity/recovery | Workload profiles, headroom, RTO/RPO, and drill results | Do assumptions rest on real operational data? |
| Ownership/vendors | Owners, backups, contacts, entitlements, and escalation | Does on-call know who owns what and whom to call? |
| Publication/communication | Versions, links, audiences, and notifications | Do target users know and reach the updated version? |
| Staleness/metrics | Review dates, stale flags, recurrence, and update lead times | Are docs maintained and staleness controlled? |
| Residual actions | Findings, owners, due dates, verification, and risk acceptances | Are remaining gaps tracked? |

Evidence may include incident reviews, alert/test records, architecture diffs, service catalog revisions, runbook walkthroughs, change approvals, dashboard validations, access reviews, vendor contact verifications, and action registers. Enforce classification-based access and omit unnecessary sensitive data from ORR packs.

### Post-Go-Live Review Questions

- Is there a process to collect discrepancies from on-call, support, monitoring, and business?
- Do findings include expected, observed, evidence, scope, and impact?
- Is runtime drift separated from documentation defects and design gaps?
- Which documents serve as sources of truth for owners, endpoints, SLOs, contacts, and config?
- Does every finding have an owner, priority, due date, and decision?
- Do runtime changes carry separate change approvals and verification?
- Are architecture, runbooks, monitoring, capacity, security, and vendor inventories synced when needed?
- Have updated runbooks been walked through/tested by another operator?
- Have alert/dashboard updates been checked for routing and false positives/negatives?
- Is new content published to the right repository and communicated to on-call/support?
- Are old documents superseded or retired under control?
- Do known issues, residual risks, and workarounds carry owners and review/expiry dates?
- Are metrics tracking stale documentation and recurrence?
- Are post-go-live incidents/actions tracked through verified closure?

## 35. Checklist for Updating Documentation from Initial Operations

1. Do discrepancies specify sources, timestamps, service versions, environments, and scope?
2. Are expected and observed states grounded in facts and evidence?
3. Are hypotheses, assumptions, and unknowns labeled separately?
4. Have items been classified as doc defects, operational drift, design gaps, or unknowns?
5. Have impact, priority, uncertainty, and risk been assessed?
6. Was runtime state verified before editing documentation?
7. Have sources of truth and all affected artifacts been identified?
8. Are suitable owners and reviewers assigned per change type?
9. Do runtime/config/security changes carry separate approvals and change records?
10. Do service profiles, architecture, and dependency maps reflect approved states?
11. Do runbooks include triggers, preconditions, steps, expected results, stop conditions, and recovery?
12. Do monitoring/alerts/SLOs have metrics, thresholds, owners, routes, and test evidence?
13. Are capacity, quotas, workload profiles, and recovery assumptions updated from representative data?
14. Have security, access, data flows, and vendor contacts been checked for permissions and currency?
15. Do known issues/workarounds/risks specify scope, owners, limits, and expiry/review dates?
16. Does content carry versions, change references, sources, and review dates?
17. Has another operator walked through or tested critical steps?
18. Are documents published to the right source of truth with stale links handled?
19. Have on-call, support, and needed stakeholders been notified/trained?
20. Are findings closed only after acceptance criteria and effectiveness evidence pass?
21. Are stale content, recurrence, and overdue actions monitored?

Updating documentation from discrepancies found in initial operations turns production experience into reusable knowledge. When each discrepancy is verified with evidence, runtime drift passes through change control, sources of truth are maintained, runbooks and monitoring are validated, operators are notified, and actions close on real outcomes, documentation stays true to the running service and supports safe operational decisions post-go-live.
