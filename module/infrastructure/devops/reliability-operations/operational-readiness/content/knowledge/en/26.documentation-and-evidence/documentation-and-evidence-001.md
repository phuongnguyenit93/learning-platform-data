# Building Checklists Based on Service Characteristics and Criticality

A generic operational checklist applied to every service often misses specific risks. A stateless API may need checks for rate limiting, authentication, and load capacity; a stateful database needs proof of backup, restore, replication, and data consistency; an asynchronous worker needs monitoring for backlog, retries, and dead-letter queues. If the same list of questions is applied to all of them, a team might mark many items as "pass" while still failing to verify the exact conditions that could cause the service to fail.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, the goal is to assess a service's operational readiness before moving into production, from ownership, SLIs/SLOs, and system capacity to alerting, runbooks, and incident response. A readiness checklist should be built from the service's architecture, data, traffic, dependencies, criticality level, and operational model. A good checklist helps teams understand what is mandatory, what applies only under certain conditions, who verifies it, and what evidence proves the criterion is met.

This lesson guides you through building a service profile, classifying criticality, translating service characteristics into checklist items, defining applicability and evidence, structuring checklists by operational domain, tailoring them to service types, managing statuses and exceptions, and maintaining checklists over their lifecycle. The output serves as input for the Operational Readiness Review (ORR) to make deployment and handover decisions.

## 1. Checklists as a Tool to Prove Readiness

A checklist is a set of verifiable questions or criteria intended to ensure that critical conditions have been reviewed. It reduces reliance on memory, creates consistency across teams, and surfaces unresolved gaps.

A readiness checklist is valuable when:

- Each item ties to a specific requirement, risk, or control.
- The content matches the service's characteristics and criticality level.
- Readers understand the applicability conditions and what constitutes passing.
- Each item has an owner or verification role.
- Evidence is traceable and sufficiently fresh.
- Non-applicable items include a justification.
- Findings and exceptions are tracked until closure or properly approved acceptance.

### A Checklist Is Not a Formalistic To-Do List

A checked box does not by itself prove that a control works. For example:

- "Has backup" does not prove data can be restored.
- "Has dashboard" does not prove the on-call engineer can find the root cause.
- "Has runbook" does not prove the commands and permissions are still valid.
- "Has on-call" does not prove primary/secondary responders can handle an incident.
- "Has vendor SLA" does not prove the end-to-end SLO is met.

Each item should specify the evidence to inspect, the verification scope, and the acceptance criteria. If there is only a verbal confirmation without an appropriate record, record the status as unverified.

### When Is a Checklist Used?

- Before deploying a new service or capability to production.
- Before a major change in architecture, data, or dependencies.
- When expanding regions, tenants, traffic, or business criticality.
- During periodic operational and reliability reviews.
- After an incident or exercise reveals a control gap.
- When changing the owner, support model, or vendor.

A checklist can include a shared baseline section and conditional add-on sections. You do not need to create an entirely new checklist for every release if the service profile has not changed.

## 2. Creating a Service Profile Before Building the Checklist

A service profile describes the characteristics that determine operational risks and requirements. It is the input for selecting checklist items, not a lengthy architecture document replacing the checklist.

### Business Profile

Record:

- Which business capability or journey the service supports.
- User groups, customers, tenants, or dependent systems.
- Impact if the service goes down or returns incorrect results.
- Required operating hours: 24/7, business hours, or batch windows.
- Peak seasons, business deadlines, and downtime tolerance.
- Availability, latency, freshness, and completion targets.
- Applicable contractual obligations or control requirements.

### Architecture Profile

Identify:

- Stateless or stateful.
- Synchronous request/response or asynchronous event processing.
- Monolith, modular service, or distributed system.
- Single region or multi-region.
- Active-active, active-passive, or single failure domain.
- Databases, caches, brokers, object storage, and external APIs.
- Control plane and data plane dependencies.
- How it deploys, scales, rolls back, and migrates.

### Data Profile

Document:

- Data types and sensitivity levels.
- Whether the data is reproducible or not.
- Authoritative data source and replica locations.
- Transaction, consistency, and ordering requirements.
- Retention, deletion, and data residency.
- RPO/RTO and how recovery is verified.
- Idempotency, replay, and reconciliation requirements.

### Traffic and Capacity Profile

- Average, peak, and burst traffic.
- Request size, concurrency, and connection patterns.
- Batch windows and queue arrival/completion rates.
- Seasonal growth and forecasts.
- Quotas, rate limits, and dependency capacity.
- Headroom when losing a node, zone, or region.

### Operational Profile

- Service owner and dependency owners.
- On-call coverage, primary/secondary responders, and escalation.
- SLIs/SLOs, dashboards, and alerts.
- Runbooks, support channels, and incident workflows.
- Routine maintenance and lifecycle.
- Release frequency, change windows, and rollback.
- Required skills and level of reliance on specialists.

### Security and Compliance Profile

- Public internet, partner network, or internal-only exposure.
- Authentication, authorization, and privileged access.
- Secrets, keys, certificates, and encryption.
- Audit logging and change traceability.
- Threat model, security boundaries, and data classification.
- Relevant compliance controls or obligations.

A service profile must have an owner and an updated date. If the profile does not reflect the current architecture or workload, the checklist generated from it may also be wrong.

## 3. Classifying Service Criticality

Criticality reflects the consequences when a service or function fails to meet demand. It determines inspection depth, evidence requirements, review frequency, and risk acceptance authority.

### Assessment Factors

- Business impact: transactions, revenue, internal operations, or deadline obligations.
- Availability need: whether the service must operate continuously or can be delayed.
- Data impact: loss, corruption, exposure, or inconsistency of data.
- Security impact: permissions, identities, secrets, and attack surface.
- Blast radius: number of services, tenants, regions, or users affected.
- Dependency centrality: number of critical flows depending on the service.
- Recoverability: time and difficulty to recover.
- Substitutability: whether an alternative service or manual workaround exists.
- Regulatory/contractual exposure: obligations that must be met.
- Detectability: ability to detect failures before consequences spread.

### Reference Tiers

| Tier | Characteristics | Verification Expectations |
|---|---|---|
| Tier 0 - Mission critical | Loss of service or data can cause severe, widespread, or irreversible impact | Deep evidence, recovery/failover exercises, clear owner and backup, strict gates |
| Tier 1 - High | Supports critical business functions; downtime or degradation causes significant impact | Verified SLIs/SLOs, alerts, runbooks, capacity, and recovery |
| Tier 2 - Standard | Can tolerate limited disruption or has an adequate workaround | Baseline operational controls and defined recovery plan |
| Tier 3 - Supporting | Low impact; can be delayed or regenerated | Streamlined checklist, appropriate owner and monitoring |

Tier names and thresholds must follow organizational policy. Do not assume all modules use the same taxonomy or the same RTO targets.

### Do Not Rely on a Single Score Alone

A likelihood/impact matrix or score can be used for prioritization, but an average score should not hide severe data-loss or security risks. A low-traffic service can still be Tier 0 if it controls identities, keys, or financial transactions.

### Criticality by Function

A single service can contain capabilities with different criticality levels. For example:

- Transaction creation API: critical.
- Report export function: standard.
- Analytics enrichment: supporting.

In such cases, the checklist should classify by business journey or capability while retaining an overall service rating. This helps determine degraded modes and priority order when a dependency fails.

### Reviewing the Tier

Re-evaluate when:

- The service takes on additional critical customers or workloads.
- New data has a higher sensitivity level.
- The service becomes a dependency for many systems.
- RTO/RPO or SLOs change.
- Architecture shifts to multi-region or changes failure domains.
- Business processes or contractual obligations change.

Do not keep an outdated tier merely because the service was rated that way at initial launch.

## 4. Turning the Service Profile into Checklist Items

Each characteristic in the profile should lead to appropriate verification questions. This approach avoids generic checklists and prevents missing specific conditions.

### Mapping Characteristics to Questions

| Service Characteristic | Risks to Consider | Potential Checklist Items |
|---|---|---|
| Public-facing API | Abuse, auth bypass, traffic spikes | Rate limits, auth, WAF, SLOs, and alerts verified |
| Stateful database | Data loss or corruption | Backup restore, consistency, RPO/RTO, and access reviews |
| Async worker | Backlog, duplicates, retry storms | Oldest message age, DLQ, idempotency, and replay procedures |
| Multi-region | Common-mode failure, non-working failover | Failure-domain map, replication, failover/failback exercises |
| External vendor | Quotas, outages, slow support | SLA mapping, quota headroom, synthetic checks, and escalation |
| Sensitive data | Leakage or unauthorized access | Classification, encryption, retention, auditing, and deletion |
| High release frequency | Regressions and rollback gaps | Progressive delivery, automated gates, and rollback rehearsals |
| Batch workload | Missed deadlines and duplicate processing | Batch windows, restartability, checkpoints, and reconciliation |
| Internal shared service | Wide blast radius | Consumer inventory, capacity, change communication, and support |

### Using Applicability Conditions

Each item can be tagged:

- Always: applies to every service in scope.
- Conditional: applies only when the profile has the corresponding characteristic.
- Tier-based: requirements vary by criticality.
- Event-triggered: requires checking after a specific change or event.
- Not applicable: does not apply and must have a justification.

For example, multi-region failover checks apply only if the service is actually deployed across multiple regions or has a cross-region failover requirement. For a single-region service, verify an appropriate recovery plan instead of marking the multi-region item as pass.

### Avoiding Vague Conditions

Do not write "if needed" without specifying who decides and based on what data. Describe conditions explicitly:

- If the service stores non-reproducible data, require a restore test.
- If the service accepts requests from the internet, require checks for authentication, rate limiting, and abuse protection.
- If a dependency is on the critical path, require SLA/SLO mapping and failure handling.
- If the service is Tier 0 or Tier 1, require recovery evidence per policy.

## 5. Designing the Structure of a Checklist Item

A good checklist item can be verified independently and traced back to a risk or requirement.

### Recommended Fields

- Stable Item ID.
- Domain or control group.
- Specific question/criterion.
- Related risk/requirement.
- Applicability rule.
- Applicable criticality/tier.
- Expected state or acceptance criteria.
- Evidence type and evidence reference.
- Accountable owner.
- Reviewer/approver if required.
- Verification method.
- Frequency or trigger.
- Status, finding, and due date.

### Example of a Complete Item

| Field | Illustrative Value |
|---|---|
| Item ID | REC-DB-01 |
| Domain | Backup and recovery |
| Question | Can production-equivalent data be restored within the approved RTO/RPO targets? |
| Applicability | Services with non-reproducible stateful data |
| Tier | Tier 0/Tier 1 |
| Acceptance | Restore exercise meets RTO/RPO and data validation passes |
| Evidence | Restore report, timestamps, and reconciliation result |
| Owner | Data/service owner |
| Reviewer | Recovery/platform reviewer |
| Trigger | Before production and after major database/backup changes |

### Writing Evidence-Answerable Questions

Instead of "Is backup ready?", ask:

- Do backups cover the right datasets and retention?
- Does the job alert on failure?
- Was restore executed in an appropriate environment?
- Was the restored data verified?
- Do actual RTO/RPO meet the approved targets?

A question can be split into multiple items if each part has a different owner, evidence, or criteria. Avoid bundling multiple controls into one checkbox where a failing part can be hidden.

## 6. Baseline Check Domains

Every production service needs a baseline set of controls, supplemented by items based on profile and criticality.

### Ownership and Service Boundary

- [ ] Service owner and accountable team are identified.
- [ ] Service scope, capabilities, and consumers are clearly documented.
- [ ] Critical dependencies have owners and contacts.
- [ ] Primary/secondary on-call and escalation paths are published.
- [ ] Production permissions and backup owners align with roles.
- [ ] Responsibility boundaries between service, platform, and vendors are clearly documented.

### SLI/SLO and Business Outcomes

- [ ] Critical business journeys have appropriate SLIs.
- [ ] SLOs have targets, measurement windows, and owners.
- [ ] Error budgets or actions when SLOs degrade are defined.
- [ ] Latency, errors, availability, and freshness are measured as needed.
- [ ] Objectives are traceable to dashboards or reports.

### Architecture and Dependencies

- [ ] Architecture/dependency map reflects current deployment.
- [ ] Critical paths and failure domains are identified.
- [ ] Timeouts, retries, circuit breakers, and fallbacks are appropriately designed.
- [ ] Contract/schema compatibility is controlled.
- [ ] Vendor SLAs, quotas, and support are reconciled when external dependencies exist.

### Capacity and Performance

- [ ] Average, peak, burst, and growth forecasts are recorded.
- [ ] Headroom and quotas match the workload.
- [ ] Performance tests cover critical journeys.
- [ ] Saturation, queues, and dependency bottlenecks have metrics.
- [ ] Load spike or partial capacity loss scenarios are considered.

### Observability and Alerting

- [ ] Dashboards have owners and metrics needed for triage.
- [ ] Alerts tie to specific impacts or actions.
- [ ] Routing reaches the right primary/secondary responders.
- [ ] Alerts include runbook links and severity.
- [ ] Logs/metrics/traces can be correlated via request or correlation ID.
- [ ] Health of the telemetry pipeline is monitored.

### Incident Response and Support

- [ ] Incident declaration, commander, and escalation are defined.
- [ ] Runbooks for major failure modes are available.
- [ ] On-call responders have completed appropriate walkthroughs or exercises.
- [ ] Handoff and communication templates are accessible.
- [ ] Vendor/support contacts are verified if applicable.
- [ ] PIR and corrective action workflows have owners.

### Security and Audit

- [ ] Authentication/authorization follows least privilege.
- [ ] Secrets/keys/certificates have owners, rotation, and expiry monitoring.
- [ ] Data classification, encryption, and retention are defined.
- [ ] Audit logs cover critical operations.
- [ ] Production access, break-glass, and permission reviews have evidence.
- [ ] Security incident paths and notifications are defined.

### Data Protection and Recovery

- [ ] Backup scope, frequency, and retention meet requirements.
- [ ] Restores can be executed and are verified.
- [ ] RTO/RPO are approved and measured through exercises.
- [ ] Replication, consistency, and reconciliation are reviewed.
- [ ] Rollback/failover/failback have defined conditions and owners.

### Release and Change

- [ ] Artifacts/configurations have versions and traceability.
- [ ] Change approvals and maintenance windows are appropriate.
- [ ] Migrations are compatible or have a recovery strategy.
- [ ] Progressive rollout/canary has guardrails when appropriate.
- [ ] Rollback triggers and decision-makers are clear.
- [ ] Post-deployment validation is defined.

### Documentation and Evidence

- [ ] Runbooks/SOPs have owners, versions, and verification dates.
- [ ] Service catalog and dependency references are up to date.
- [ ] Evidence has source, timestamp, scope, and access permissions.
- [ ] Findings and exceptions have owners, due dates, and review dates.
- [ ] Outdated documents are marked and point to the current version.

## 7. Adding Items by Service Type

The baseline checklist does not replace architecture-specific items. Below are questions to consider for each service type.

### Stateless API/Service

- [ ] Request validation and error mapping are tested.
- [ ] Authentication, authorization, and rate limits match exposure.
- [ ] Timeouts/cancellation and retries do not exceed end-to-end deadlines.
- [ ] Autoscaling has metrics, limits, and defined behavior during slow scale-up.
- [ ] Readiness/liveness probes reflect actual state accurately.
- [ ] Deployments have canary/rollback or a recovery plan.
- [ ] API compatibility and deprecation are managed.

### Stateful Service/Database

- [ ] Data ownership and source of truth are defined.
- [ ] Backups cover data, metadata, and configuration needed for recovery.
- [ ] Restore tests include data integrity checks.
- [ ] Replication lag and failover behavior are observed.
- [ ] Migrations have compatibility/rollback or roll-forward plans.
- [ ] Encryption, key ownership, and access reviews are checked.
- [ ] Actual RPO/RTO are compared against targets.

### Asynchronous Worker/Message Consumer

- [ ] Arrival rate, completion rate, backlog, and oldest age are measured.
- [ ] Consumer lag and partition/concurrency capacity are monitored.
- [ ] Retries have backoff, jitter, limits, and poison-message handling.
- [ ] Idempotency and duplicate handling are verified.
- [ ] DLQs have owners, alerts, and replay procedures.
- [ ] Backpressure and behavior when dependencies are slow are tested.
- [ ] Message ordering, retention, and replay windows are understood.

### Batch/Data Processing

- [ ] Batch windows and business deadlines are clearly documented.
- [ ] Checkpoints, restarts, and partial completion have defined behavior.
- [ ] Re-runs do not create duplicates or corrupt data.
- [ ] Input completeness and output reconciliation are checked.
- [ ] Data volume growth and processing capacity are forecasted.
- [ ] Partial failures can be safely retried or resumed.
- [ ] Accountable person confirms business outputs.

### Multi-Region/Distributed Service

- [ ] Regions/failure domains and shared dependencies are mapped.
- [ ] Replication consistency and lag are measured.
- [ ] Failover/failback have been rehearsed.
- [ ] Remaining region capacity is sufficient for projected workload.
- [ ] DNS/traffic routing and health decisions are verified.
- [ ] Split-brain, duplicate processing, and data conflicts are considered.
- [ ] Recovery when losing the control plane or identity path has a plan.

### Public-Facing Service

- [ ] Threat model and attack surface are reviewed.
- [ ] WAF, DDoS/rate limiting, and abuse controls are appropriate.
- [ ] TLS/certificates and security headers are checked.
- [ ] Authentication, session, and access logging are verified.
- [ ] Privacy/data handling and incident communication are prepared.
- [ ] Synthetic checks represent user journeys.

### SaaS/Vendor Integration

- [ ] SLAs are reconciled against end-to-end SLOs.
- [ ] Quotas, rate limits, bursts, and support entitlements are confirmed.
- [ ] Vendor status and synthetic monitoring have owners.
- [ ] Credential/certificate rotation is tested.
- [ ] Vendor outages, timeouts, and throttling have degraded modes.
- [ ] Data export, reconciliation, and exit/migration paths are considered.

Include only relevant items in the checklist instance. Items for other service types can live in a shared library but must be marked not applicable with rationale, rather than leaving implementers to guess.

## 8. Adjusting Depth by Criticality

Tier determines evidence depth, reviewer independence, frequency, and the types of exercises required.

| Control Domain | Tier 0 | Tier 1 | Tier 2 | Tier 3 |
|---|---|---|---|---|
| Ownership/on-call | Primary, secondary, escalation, and backup rehearsed | Clear owner/on-call, suitable backup | Owner and support path | Owner or support contact |
| SLI/SLO | SLIs per critical journey, error budget, and reviews | SLIs/SLOs for critical functions | Basic health metrics | Metrics fitting needs |
| Recovery | Restore/DR/failover exercises per policy | Restore and recovery tests | Verified backup/recovery plan | Suitable rebuild/recovery plan |
| Resilience | Failure scenarios and blast radius tests | Dependency failure tests | Basic timeouts/fallbacks | Key risks identified |
| Security | Deep review, audit, and access evidence | Access/security controls tested | Baseline security | Baseline by exposure |
| Change/release | Gates, progressive rollout, and rollback exercises | Change/rollback evidence | Change procedures | Risk-appropriate process |
| Evidence review | Independent reviewer and detailed evidence | Domain-based review | Owner/reviewer confirmation | Basic traceable evidence |

This table is a reference framework, not a substitute for policy. Security, privacy, or data-protection requirements may be mandatory across all tiers depending on exposure and data type.

### Must-Have and Conditional

- **Must-have:** must always pass for the designated service or tier.
- **Conditional:** applies only when the profile condition is true.
- **Recommended:** improves readiness but is not a default gate.
- **Exception-controlled:** may remain unmet only when risk acceptance is approved.

Label clearly to avoid confusing a recommended item with a mandatory gate or vice versa.

## 9. Assessing Applicability and Handling Not Applicable

Not Applicable (N/A) is a justified conclusion that a checklist item is outside the service's scope. It is not a way to skip difficult items or items lacking evidence.

### Conditions to Mark N/A

- The item's trigger condition does not exist in the service profile.
- The corresponding dependency or capability does not exist.
- Responsibility boundaries confirm it does not belong to the service.
- There is a verifiable technical/business rationale.
- Confirmed by the owner or reviewer per policy.

### Examples

- Multi-region failover: N/A if the service is deployed in only one region and the recovery strategy is evaluated for that model; N/A must not be used to skip a recovery plan.
- DLQ: N/A if the service does not process message queues; if a queue exists without a DLQ, evaluate how failed messages are handled instead.
- Public WAF: N/A if the service is not public-facing and has no equivalent ingress exposure; internal access boundaries must still be checked.
- Data restore: not N/A simply because data is stored in a managed database; restore responsibilities and consistency still need to be understood.

### N/A Record

Document:

- Item ID.
- Reason for non-applicability.
- Service profile field serving as the basis.
- Confirming person.
- Confirmation date.
- Condition that would make the item applicable in the future.

If architecture changes introduce the condition, the item must be activated in the next review.

## 10. Defining Statuses and Pass/Fail Rules

Statuses must distinguish work performed, verification results, and risk acceptance decisions.

| Status | Meaning |
|---|---|
| Not Started | Not yet executed |
| In Progress | Collecting or verifying |
| Pass | Criteria met with appropriate evidence |
| Fail | Criteria not met |
| Blocked | Cannot verify due to prerequisite/dependency |
| Inconclusive | Evidence or result is not clear enough |
| N/A | Not applicable, with rationale and confirmer |
| Accepted Risk | Not met, but accepted under proper authority with mitigation and expiry |

### Pass Rules

Use Pass only when:

- Exact service, environment, and version match.
- Test or review conditions are clearly documented.
- Results meet acceptance criteria.
- Evidence is traceable and sufficiently fresh.
- Required owner/reviewer has confirmed.

### Blocked Is Not Pass

If a vendor sandbox is unavailable or permissions are missing to test recovery, that item is Blocked. Record the risk, alternative plan, owner, and target resolution date. Do not switch it to Pass simply because no errors were observed.

### Accepted Risk Is Not Pass

Keep verification results separate from business decisions. A Fail item accepted conditionally must still display residual risk, approver, mitigation, and expiration date.

### Checklist Gates

Some items are release gates:

- Critical business journeys do not work.
- Data integrity or recovery gates fail.
- Mandatory security controls are missing.
- No owner/on-call for a critical service.
- Alerts or incident response cannot detect/handle major failures.
- Capacity or dependencies cannot support target workload.

Gates must be defined before the review. Do not invent new gates or alter criteria after seeing results just to make a decision more convenient.

## 11. Defining Evidence for Each Item

Evidence must prove exactly what is being asked. Choose sources appropriate to the control type and criticality level.

### Evidence Types

- Configuration/IaC: configuration state, policies, roles, and resources.
- Test report: functional, integration, load, resilience, and security tests.
- Exercise record: restore, failover, rollback, on-call, and runbook walkthroughs.
- Telemetry: SLIs/SLOs, dashboards, alerts, logs, traces, and capacity trends.
- Operational record: on-call schedules, ownership, changes, maintenance, and incidents.
- Contract/vendor evidence: SLAs, quotas, support plans, and maintenance terms.
- Approval/attestation: sign-offs, risk acceptances, and exceptions.
- Inventory/document: architecture, dependencies, runbooks, service catalog, and data classification.

### Evidence Metadata

Each evidence reference should record:

- Evidence ID or stable link.
- Supported item/criterion.
- Generating source and timestamp.
- Service, environment, region, and version.
- Creator and reviewer.
- Scope, method, and result.
- Classification, access permissions, and retention.
- Expiration or next verification date.

### Assessing Reliability

Ask:

- Does the evidence come from an authoritative source?
- Does it match the service/version being assessed?
- Does it have a timestamp and scope?
- Can it be repeated or independently checked?
- Could it have been altered outside control?
- Is it still valid after recent changes?

A dashboard screenshot without a time range, filter, or service identity may be insufficient. Prefer reports and records with metadata, retaining links to the original source.

### Sensitive Evidence

Do not put secrets, tokens, personal data, or raw production payloads into shared checklists. Use references to an access-controlled evidence repository, redact sensitive data, and adhere to retention rules. Reviewers need sufficient viewing access to verify.

## 12. Assigning Owners and Reviewers for the Checklist

A checklist without an owner easily becomes an unmaintained document. Each domain needs an accountable person and an escalation path when items are unmet.

### Roles

- Checklist coordinator: manages structure, versions, and progress.
- Service owner: confirms profile, scope, and overall readiness.
- Domain owner: responsible for items in database, security, platform, network, or data.
- Executor: collects evidence or runs checks.
- Reviewer: verifies results and evidence suitability.
- Approver: accepts exceptions or residual risk within authority.
- ORR chair/go-no-go authority: uses results to make decisions.

### One Accountable Owner per Item

There can be multiple contributors, but each item needs one accountable owner. For example:

| Domain | Accountable Owner | Evidence Contributor | Reviewer |
|---|---|---|---|
| SLI/SLO | Service owner | SRE/observability | Reliability reviewer |
| Database recovery | Data owner | DBA/recovery operator | Recovery reviewer |
| IAM/security | System/security owner | IAM administrator | Security reviewer |
| Vendor dependency | Dependency owner | Procurement/vendor manager | Service owner |
| On-call/runbook | Operations owner | Primary/secondary | SRE lead |

### Ownership Handover

When teams or roles change:

- Identify the new owner.
- Transfer links, context, and open findings.
- Verify access permissions to evidence.
- Update the service profile and checklist.
- Record the handover date.

Do not merely swap a name in a table while skipping the handover of responsibilities and knowledge.

## 13. Organizing Checklists by Phase and Trigger

Checklists can be split into smaller subsets for practitioners to use at the right time while still aggregating overall service readiness status.

### Pre-Production Checklist

Checks ownership, architecture, SLIs/SLOs, capacity, dependencies, security, recovery, alerts, runbooks, on-call, and release gates before the first deployment.

### Release/Change Checklist

Triggered when changes affect:

- Schema/data migrations.
- Authentication/authorization.
- Network, DNS, or certificates.
- Runtime/platform versions.
- Dependencies/vendor APIs.
- Capacity, scaling, or topology.
- Rollback/recovery behavior.

You do not need to re-run every item for every release. Use a change impact assessment to identify items requiring re-verification, while still running policy-mandated regressions/gates.

### Periodic Operations Checklist

On an appropriate schedule:

- Backup/restore verification.
- Access reviews.
- Certificate/secret expiry.
- Capacity/quota reviews.
- Alert/runbook verification.
- Dependency/vendor reviews.
- Maintenance and lifecycle.
- On-call skill/coverage reviews.

### Incident Follow-Up Checklist

After an incident or exercise:

- Update the risk profile if new risks are discovered.
- Check whether runbooks and alerts need fixes.
- Identify missing evidence or telemetry.
- Create corrective actions with owners and deadlines.
- Track actions until verification is complete.

### Trigger-Based Review

Do not wait for a periodic cycle if:

- The service's criticality is upgraded.
- Data classification changes.
- A dependency is added on the critical path.
- Traffic, regions, or tenants expand.
- A major incident or near miss occurs.
- A vendor changes SLAs, quotas, or support models.
- The owner or on-call model changes.

## 14. Managing Findings, Exceptions, and Residual Risk

A checklist must be a gap-management tool, not just a completion-rate report.

### Finding Record

A finding should contain:

- Finding ID and related checklist item.
- Description of actual state vs. expected state.
- Evidence and confidence level.
- Impact/risk and scope.
- Current mitigation.
- Owner, priority, and due date.
- Acceptance criteria for remediation.
- Reviewer and closure evidence.

### Classifying Findings

- Critical: can block go-live or requires immediate mitigation.
- High: must be resolved before production expansion or within a short deadline.
- Medium: has a workaround and remediation plan.
- Low: improvement that can go into the backlog.

Classification must follow risk policy. A gap in audit logging or data recovery can be severe even if it does not impact availability immediately.

### Exceptions and Risk Acceptance

If an item cannot be met:

1. Record the reason and current conditions.
2. Assess likelihood, impact, and residual risk.
3. Define mitigations or guardrails.
4. Designate an appropriately authorized risk acceptor.
5. Set an expiry/review date.
6. Document conditions required to close the exception.

Do not leave exceptions permanent just because they were accepted in a prior ORR. Upon expiration or profile changes, re-review is required.

## 15. Managing Checklist Versions and Lifecycle

A checklist is an operational asset that must be maintained alongside the architecture and service profile.

### Checklist Metadata

Should include:

- Checklist ID and title.
- Service/profile or applicable template.
- Version and status.
- Criticality tier.
- Owner/coordinator.
- Reviewer/approver.
- Created/updated dates.
- Last verified date and next review due.
- Source policy/standard.
- Changelog.

### When to Update?

- Service profile or criticality changes.
- Incidents or exercises reveal missing items.
- Controls/policies or SLOs change.
- Dependencies or data flows are added/removed.
- Vendor contracts, quotas, or support change.
- Runbooks or architecture are updated.
- Recurring ORR findings show the checklist lacks clarity.

### Managing Templates and Instances

Distinguish between:

- **Template:** standard question set with applicability rules and tiers.
- **Service instance:** checklist tailored to a specific service/version.
- **Review instance:** a single execution of the checklist at a point in time.

Do not record service-specific results directly into a shared template. Each review should store a separate instance and evidence to preserve history.

### Do Not Refresh Verification Dates via Cosmetic Edits

The updated date may change when rewording text; the last verified date only changes when the content and related conditions have actually been verified. If acceptance criteria or applicability are modified, review the impact on open instances.

## 16. Automating Checklist Generation and Maintenance

Automation can reduce duplication and catch missing items, while keeping decision authority and accountability with the owner.

### Usable Data Sources

- Service catalog and ownership registry.
- Architecture/dependency inventory.
- Data classification and security profile.
- Deployment platform and runtime inventory.
- SLI/SLO catalog.
- CMDB or resource inventory.
- Vendor/contract register.
- Risk register and incident history.

### Generation Rules

- Generate baseline items for every service.
- Add items based on architecture patterns.
- Add or elevate verification depth based on criticality.
- Add security/data controls based on exposure and classification.
- Add dependency/vendor controls based on critical paths.
- Add event-triggered items on changes/incidents.
- Mark items conditional and store rationale when not applicable.

### Automation Controls

- Record the source and timestamp of profile data.
- Have the owner confirm input data.
- Do not infer criticality solely from the service name.
- Do not automatically mark Pass just because metadata exists.
- Do not automatically close findings when a ticket changes status.
- Record the template version and checklist generation rules.
- Retain history when rules or profiles change.

Automation can suggest items or create tasks; the owner must still confirm applicability, evidence, and risk decisions.

## 17. Example: Building a Checklist for Order Service

Suppose Order Service receives requests from the internet, creates orders, calls a payment provider, writes to a database, and publishes events to inventory/notification workers. The service runs 24/7 in production, transaction data requires reconciliation, and payment is a critical dependency.

### Condensed Service Profile

| Attribute | Characteristics |
|---|---|
| Business criticality | High; directly impacts order creation and payment |
| Exposure | Public API |
| Architecture | Stateless API combined with stateful database and async workers |
| Data | Transactions requiring consistency and reconciliation |
| Dependencies | Payment vendor, database, broker, inventory service |
| Traffic | Campaign-driven peaks with bursts |
| Recovery | Requires data restore and safe event replay |
| Operations | 24/7 on-call, primary/secondary |

### Generated Checklist

| Item | Why It Applies | Evidence |
|---|---|---|
| Public API authentication/rate limit | Public-facing API | Security tests and gateway config |
| Payment SLI/timeout budget | Payment on critical path | SLI dashboard and dependency tests |
| Database backup/restore | Stateful transactions | Restore exercise and reconciliation |
| Queue oldest age/DLQ | Asynchronous processing | Dashboards, alert simulation, and DLQ runbook |
| Idempotency/replay | Retries and event replay exist | Duplicate/replay tests |
| Peak/burst capacity | Campaign-driven traffic | Load tests and quota reports |
| Vendor support/escalation | Critical payment dependency | Contract/support records and contact tests |
| Primary/secondary on-call | 24/7 service | Schedules and handoff exercises |
| Rollback/migration compatibility | Releases may alter schemas | Migration/rollback rehearsals |
| Audit change traceability | Production changes affect transactions | Audit events and change references |

### Non-Applicable Items

If Order Service is deployed in only one region, the multi-region failover item may be N/A for the current instance, but the checklist still needs backup/restore items and a recovery plan within the existing failure domain. If a second region is opened later, the service profile changes and the checklist must activate replication, failover, failback, and common-mode failure items.

### ORR Outcome

Suppose functional journeys pass, but the restore exercise has not yet proven RPO. The checklist must keep the recovery item in Fail or Inconclusive per the evidence, create a finding, and determine the go/no-go decision. Do not let a high overall completion percentage mask a critical data gate.

## 18. Sample Checklist Template and Review Instance

The YAML example below illustrates how to store a template separately from the results of a review:

~~~yaml
checklist_template:
  id: "ORR-SERVICE-BASELINE"
  title: "Operational readiness baseline"
  version: "1.2.0"
  owner: "reliability-governance"
  domains:
    - id: "OWN"
      items:
        - id: "OWN-01"
          question: "Have the service owner and dependency owners been identified?"
          applicability: "always"
          tiers: ["tier-0", "tier-1", "tier-2", "tier-3"]
          evidence_type: "service-catalog"
          acceptance: "Current owners and contacts are traceable"
    - id: "REC"
      items:
        - id: "REC-01"
          question: "Does restore meet the approved RTO/RPO?"
          applicability: "stateful-data"
          tiers: ["tier-0", "tier-1"]
          evidence_type: "restore-exercise"
          acceptance: "Restore and data validation meet targets"

review_instance:
  id: "ORR-ORDER-2026-12"
  service: "order-service"
  profile_version: "3.1"
  checklist_version: "1.2.0"
  criticality: "tier-1"
  reviewer: "operations-reviewer"
  reviewed_at: "2026-12-01"
  items:
    - item_id: "OWN-01"
      status: "pass"
      evidence_ref: "SERVICE-CATALOG-ORDER"
      owner: "order-service-owner"
    - item_id: "REC-01"
      status: "inconclusive"
      evidence_ref: "RESTORE-EXERCISE-ORDER-07"
      finding_id: "F-ORR-014"
~~~

The IDs, role names, and dates are examples. In a real system, evidence references must point to traceable records; do not use illustrative strings as proof that evidence exists.

## 19. Reading Checklist Results and Making an ORR Decision

An ORR is not just counting Pass items. Reviewers must examine gates, criticality levels, residual risk, evidence quality, and practical operability.

### How to Summarize

- Total applicable items.
- Counts of Pass, Fail, Blocked, Inconclusive, and N/A.
- Number of findings by risk tier.
- Unmet mandatory gates.
- Overdue or inaccessible evidence.
- Active Exceptions/Accepted Risks.
- Owners and due dates of open actions.
- Profile changes since the last review.

### Decisions

- **Go:** gates pass, evidence is sufficient, and residual risk is within accepted thresholds.
- **No-go:** critical gate fails, essential evidence is missing, or no risk control plan exists.
- **Conditional go:** only when policy permits, rollout scope is bounded, guardrails/rollbacks are clear, and authorized approvers accept.

Conditional go must not be used to bypass mandatory security, data, or contractual obligations. Every condition needs an owner, a deadline, and stop/expand triggers.

### Accountable Parties

Record:

- Service owner.
- Domain reviewers.
- ORR chair/go-no-go authority.
- Risk approvers for exceptions.
- Date and checklist version used.
- Decision along with conditions and referenced evidence.

## 20. Evidence Required in an Operational Readiness Review

The ORR must verify that the checklist was built from the service profile and criticality, has clear applicability, is verified with evidence, and has a gap-management mechanism.

| Evidence | What to Confirm |
|---|---|
| Service profile | Business, architecture, data, traffic, dependencies, and operations |
| Criticality assessment | Tier, rationale, impact, and owner approval |
| Checklist template | Item IDs, domains, applicability, tiers, and acceptance criteria |
| Service checklist instance | Selected items, statuses, and owners |
| Evidence register | Source, timestamp, version, scope, and access permissions |
| N/A/exception records | Rationale, approver, mitigation, and expiry |
| Finding/action register | Risk, owner, priority, due date, and verification |
| Checklist version history | Template/rule changes and verification dates |
| Review sign-off | Reviewer, ORR authority, and decision |
| Trigger/review policy | When the checklist must be re-executed |

### ORR Questions

- Does the service profile reflect current architecture, data, traffic, and dependencies?
- Does the criticality tier have a rationale and owner confirmation?
- Does the checklist include baseline items and service-pattern-specific items?
- Does each item have applicability, acceptance criteria, and evidence type?
- Do higher tiers have appropriate verification depth and reviewers?
- Do N/A items have justification and confirmation?
- Do Blocked/Fail/Inconclusive items have findings and actions?
- Is evidence scoped to the right service/version, sufficiently fresh, and traceable?
- Do exceptions have approvers, mitigations, and expiries?
- Is the checklist updated when profile, releases, or incidents change?
- Does the go/no-go decision evaluate critical gates rather than just Pass percentage?

## 21. Checklist for Building and Maintaining Readiness Checklists

When creating or updating a checklist for a service:

- [ ] Gather business, architecture, data, traffic, dependency, and operational profiles.
- [ ] Identify exposure, security boundaries, and relevant obligations.
- [ ] Assess criticality based on impact, recovery, data, and blast radius.
- [ ] Assign an owner for the service profile and checklist.
- [ ] Select baseline items applicable to all services.
- [ ] Add items based on architecture patterns and dependencies.
- [ ] Adjust depth based on criticality tier.
- [ ] Tie each item to a risk/requirement and acceptance criteria.
- [ ] Define applicability rules and N/A conditions.
- [ ] Specify evidence type, source, timestamp, and owner.
- [ ] Distinguish Pass, Fail, Blocked, Inconclusive, N/A, and Accepted Risk.
- [ ] Define gates and go/no-go authority.
- [ ] Establish a finding/action workflow for unmet items.
- [ ] Review the checklist with service/domain owners.
- [ ] Record version, last verified date, and next review date.
- [ ] Define update triggers after releases, incidents, or profile changes.
- [ ] Validate the actual instance before submitting the checklist to ORR.

## 22. Common Mistakes

### Using the Same Checklist for Every Service

The consequence is missing controls for databases, queues, public APIs, or multi-region setups. Use a baseline plus modules tailored by profile and tier.

### Assessing Criticality Based Solely on User Count

An internal system with few users may still control identities, keys, or critical data. Assess based on business impact, data, dependencies, and recoverability.

### Checklist Has Questions Without Pass Criteria

Practitioners may interpret them differently. Write clear expected states, thresholds, and evidence types.

### Marking N/A to Reduce Incomplete Items

N/A requires an applicability rationale and reviewer confirmation. Hard-to-verify items should be Blocked or Inconclusive.

### Counting Checkboxes Instead of Reviewing Risk

A critical gate failure cannot be offset by many low-risk passes. Summarize by risk and gates.

### Checking Only That Documents Exist

Runbooks, backup policies, and dashboards must be verified within the appropriate scope. The existence of a file does not prove the procedure works.

### Unmaintained Checklists

Releases, incidents, vendor deprecations, and criticality shifts can make a checklist obsolete. Use trigger-based reviews and version control.

## Conclusion

A high-quality readiness checklist starts with a service profile and criticality assessment. Business, architectural, data, traffic, dependency, exposure, and operational characteristics determine which items must be included, which conditions trigger them, and what evidence suffices for confirmation.

Combining a shared baseline with service-pattern and criticality-driven items keeps checklists both consistent and reflective of real risks. When every item has applicability, acceptance criteria, an owner, and evidence; N/A items and exceptions are explained; findings are tracked; and templates are updated with changes, the ORR can use the checklist to make evidence-based deployment and handover decisions.
