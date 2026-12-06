# Recording Non-Applicable Criteria with Specific Rationales

In an Operational Readiness Review (ORR), a checklist may contain criteria covering database backups, multi-region failover, queue backlogs, vendor support, public endpoints, personal data, or production access permissions. Not every criterion fits every service. A service without a queue may not need consumer lag checks; a system storing no persistent data may not have its own database backups; an internal application without public endpoints may not apply certain controls meant for internet-facing services.

However, marking `N/A` without explanation leaves reviewers unable to tell whether the criterion is genuinely irrelevant, untested, lacking data, or simply skipped. **Recording non-applicable criteria (Not Applicable)** means determining that a criterion falls outside the service's actual scope or lacks its trigger condition, then documenting the scope, rationale, evidence, confirmer, and the conditions that would require re-evaluating that conclusion.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, documentation and evidence form the basis for deciding whether a service is ready for operation or still has gaps. The module focuses on ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response; therefore, the N/A status must help reviewers distinguish a genuinely non-applicable requirement from a missing operational control. A well-documented N/A conclusion clarifies why the criterion need not apply to the current architecture, data, workload, or responsibility boundaries, while specifying when to revisit it.

## 1. What Does N/A Mean in ORR?

N/A is a conclusion about **a criterion's applicability within a defined scope**. It is neither a test result nor a way to mark unfinished work.

For example, the criterion "consumer lag has a dashboard and alerts" applies only if the service has an asynchronous message-processing flow or an equivalent consumer. If the architecture has no queue, broker, stream consumer, or background message worker, the criterion can be marked N/A with architectural evidence. If the service has a queue but the dashboard is not built yet, the criterion still applies and the result is FAIL or NOT_TESTED depending on what was checked.

### 1.1. N/A Is Not Equivalent to Pass

| Status | Meaning | Example |
|---|---|---|
| `PASS` | Criterion applies and evidence shows it is met | Backup restore test meets RTO/RPO targets |
| `FAIL` | Criterion applies but is not met | Production database exists without backup/restore evidence |
| `PARTIAL` | Meets only part of the requirement or part of the scope | Backups exist, but restore in standby region has not been tested |
| `NOT_TESTED` | Criterion applies but verification has not been executed | Alert is configured, but notification has not been rehearsed |
| `UNKNOWN` | Insufficient information to decide applicability or status | Unclear whether the service persists data in any dependency |
| `BLOCKED` | Cannot assess because a precondition or dependency is blocked | No access to dashboards to verify alerts |
| `NOT_APPLICABLE` | Criterion does not apply in the defined scope, with rationale/evidence | No asynchronous consumer in the verified architecture |
| `WAIVED` / `RISK_ACCEPTED` | Criterion still applies, but an authorized exception is accepted | Backup restore test unmet, with temporary waiver and remediation plan |

Status names may vary by ORR tool, but semantics must remain consistent. Never fold `NOT_TESTED`, `UNKNOWN`, `BLOCKED`, or `WAIVED` into N/A.

### 1.2. N/A Is Not a Risk Exemption

If a criterion applies and the team has not met it, record a gap, remediation, or risk acceptance per process. N/A is appropriate only when the subject or applicability condition does not exist in the assessed scope.

Example: a service has a production database without a restore test. You cannot write "backup restore N/A because the database is managed by the cloud provider." Backup responsibilities may be shared or inherited, yet the service's ability to recover data still needs proof. When a provider performs part of a control, record it as an inherited/shared control and cite provider evidence alongside the service owner's remaining responsibilities.

## 2. Why Record a Specific Rationale?

An N/A status can directly affect the go/no-go decision. Without a clear rationale, reviewers cannot tell whether the criterion is genuinely out of scope or masking a weakness.

Recording a specific rationale helps:

- Prove the criterion was reviewed rather than overlooked.
- Help reviewers understand the architecture or workload characteristics that render it non-applicable.
- Distinguish N/A from missing evidence, missing owners, or unimplemented controls.
- Identify compensating or inherited controls if any.
- Bound the conclusion by service, environment, region, data class, and point in time.
- Establish a baseline for re-evaluation when architecture or requirements change.
- Preserve an audit trail for readiness decisions and subsequent reviews.

A strong rationale answers: "Which condition required for the criterion to apply is absent in this scope, what evidence confirms it, and what would cause this conclusion to change?"

## 3. Process for Deciding Whether a Criterion Is N/A

Never pick N/A simply because an implementer does not know how to verify something. Follow a consistent process.

### 3.1. Step 1 — Read the Requirement Accurately

Identify what the criterion requires, for which object, in which environment, and at what enforcement level. A phrase like "has backup" may span multiple parts: backup policy, retention, encryption, restore testing, RTO/RPO, and owner. Do not mark the entire criterion N/A just because one component does not apply.

Split broad criteria into independently assessable parts if needed. For example, a service that does not manage its own database backups still must verify provider backups, retention, restore responsibility, and access control.

### 3.2. Step 2 — Define the Assessment Scope

Explicitly specify:

- Service and evaluated version/architecture.
- Environment: production, staging, or other scope.
- Applicable regions/zones/tenants.
- Data classes and workload types.
- Dependencies and responsibility boundaries.
- Associated timestamp or release/cutover.

A criterion may be N/A in staging yet applicable in production. A service may lack a public endpoint at review time while an upcoming feature introduces public ingress. N/A must bind to a scope, not serve as a blanket label across all environments and versions.

### 3.3. Step 3 — Check Trigger Conditions

Ask whether the object or risk controlled by the criterion exists. For example:

- Are there persistent data stores, object storage, or durable volumes?
- Are there asynchronous tasks, queues, streams, schedulers, or event consumers?
- Are there public ingresses or endpoints receiving internet traffic?
- Are there external vendors/APIs or third-party identities?
- Are there multiple regions/zones or continuity requirements across failure domains?
- Is there personal data, restricted data, or data under specific regulatory jurisdictions?
- Are there production operations requiring human approval or privileged access?
- Are on-call rotations, alerts, scheduled jobs, or operator workflows involved?

Do not limit the check to a single code repository. An application might import no queue library yet still use a managed queue via configuration or an integration platform.

### 3.4. Step 4 — Collect Evidence

Pick the most direct evidence confirming the condition. Examples: owner-confirmed architecture diagrams, service catalog, dependency inventory, data-flow maps, deployment manifests, cloud resource inventory, API gateway config, or runtime inspection results.

"To the team's knowledge, no queue is used" is an assertion, not strong evidence if the system has many dependencies. Cite inspectable sources and note source limitations.

### 3.5. Step 5 — Assess Compensating or Inherited Controls

If the service does not directly implement a control, check whether the platform or vendor provides it. In that case, usually evaluate it as `PASS` for the inherited control—provided evidence and shared-control responsibilities are clear—rather than N/A.

If an alternative control addresses the same objective, document the control objective, alternative control, evidence, and acceptor. Do not unilaterally declare an alternative equivalent without evaluation by an authorized owner/reviewer.

### 3.6. Step 6 — Record the Conclusion and Reassessment Triggers

If justified, record `NOT_APPLICABLE` with rationale, evidence, scope, confirmer, review date, and reassessment conditions. If justification is insufficient, use `UNKNOWN`, `NOT_TESTED`, or `BLOCKED` accurately and create an action item.

## 4. Formula for Writing a Specific N/A Rationale

A strong rationale can follow this template:

> Criterion **[ID/name]** does not apply to **[service/scope/environment]** because **[condition required for applicability does not exist]**. This is confirmed by **[specific evidence, version/time/reference]**. **[Compensating/inherited controls or residual risks]** are handled as follows: **[description or state none]**. This conclusion must be re-evaluated when **[specific trigger]**. Confirmed by: **[role/owner]**, date **[date]**.

### 4.1. Five Core Elements

| Element | Question | Example |
|---|---|---|
| Non-existent condition | Why does the requirement not apply? | The service has no consumer or message broker |
| Scope | Where does the conclusion apply? | Current production deployment in region A |
| Evidence | Who can verify this? | Architecture diagram revision 12 and runtime dependency inventory dated X |
| Alternatives/limits | Are there other controls or residual risks? | No queue controls; background tasks run synchronously in the request path |
| Reassessment trigger | When must it be revisited? | When adding an asynchronous workflow or managed queue |

### 4.2. Unacceptable Generic Rationales

Statements like these cannot support a decision:

- "Not needed."
- "Not used."
- "Out of scope."
- "Cloud handles it."
- "Managed by another team."
- "No plans yet."
- "Irrelevant to service."

Add specific conditions, responsibility boundaries, and evidence. For instance, replace "Cloud handles backup" with "Database is a managed service; provider runs automated backups under policy X, while the service owner remains accountable for retention settings and restore testing. Evidence is backup policy reference and restore exercise report dated Y." That case is typically an inherited/shared control, not N/A.

## 5. Distinguishing N/A, Inherited Controls, Compensating Controls, and Waivers

These are the concepts most frequently confused in ORRs.

| Concept | When to Use | How to Document |
|---|---|---|
| Not Applicable | The criterion's condition/object does not exist in scope | Rationale, scope, evidence, and reassessment triggers |
| Inherited control | Platform/vendor executes part or all of the control | Provider/control owner, shared responsibility, evidence, and remaining service owner duties |
| Compensating control | Another control mitigates the same risk when standard control is infeasible | Addressed risk, alternative control, effectiveness evidence, and approver |
| Waiver/Risk acceptance | Criterion applies but is unmet; authorized role accepts temporary risk | Gap, risk, mitigation, approver, expiry/deadline, and remediation plan |
| Out of scope | Part of the system excluded from this review | Boundary, exclusion rationale, other owner, and dependencies/handoffs |

### 5.1. Inherited Controls Are Not N/A

For example, the cloud provider patches hypervisors and physical hosts. The service team does not directly patch hosts, yet must verify provider responsibilities, appropriate assurance evidence, and how the service team patches guest OS/containers/images. You cannot mark "patching N/A" for the whole system while the service still owns images, dependencies, or runtimes.

### 5.2. Compensating Controls Must Prove Effectiveness

If a criterion requires public endpoints to sit behind a WAF, yet the architecture uses an API gateway with equivalent policies, do not mark N/A. Document the alternative control, how it satisfies the protection objective, test evidence, and approver.

### 5.3. Waivers Do Not Erase Criteria

If a production database lacks a restore test yet the release is permitted with conditions, the criterion remains applicable and unmet. Mark `WAIVED` or equivalent status, with a time-bound risk acceptance and action plan. Do not use N/A to make the checklist look complete.

## 6. Required Level of Evidence

Not every criterion demands the same type of evidence. Rigor must match the risk and consequences if an N/A conclusion is wrong.

### 6.1. Priority Order of Evidence Sources

Prioritize as follows:

1. **Runtime/configuration evidence:** resource inventory, deployed configs, network/API gateway rules, database/queue inventories.
2. **Architecture/dependency evidence:** diagrams, data flows, service catalog, and dependency registers with owners/versions.
3. **Policy/contract evidence:** responsibility matrices, vendor contracts, platform service descriptions, or security policies.
4. **Test/exercise evidence:** integration tests, synthetic checks, runtime scans, or exercise reports.
5. **Owner attestation:** confirmation from service/domain/platform owner when backed by appropriate sources.

An architecture diagram may be stale; an inventory command might miss manually provisioned resources. For high-risk criteria, cross-check multiple independent sources.

### 6.2. Evidence References Must Be Accessible

Record:

- Document or source system ID/name.
- Version/revision or timestamp.
- Specific location/query/reference.
- Confirming person or role.
- Scope covered by the evidence.
- Limitations, sampling, or unverified portions.

Never put secrets, tokens, private keys, personal data, or sensitive payloads into an N/A rationale. Use RBAC-protected links or redacted references.

### 6.3. Negative Evidence Must Be Designed Carefully

Proving "X does not exist" is harder than proving "X exists." For example, finding no queue library in a repo does not prove the system uses no managed queue. To support concluding there is no queue, inspect dependency inventory, runtime resources, configurations, and appropriate data flows.

Document search boundaries. If inventory covers only production region A, do not use it to conclude no region has a queue.

## 7. Scoping N/A by Boundary and Time

N/A is not a permanent property of a service. It depends on architecture, features, data flows, deployment models, contracts, and review boundaries at a point in time.

### 7.1. Minimum Scope

Each conclusion must state:

- Service/module or component.
- Release/architecture revision.
- Environment and region/zone.
- Tenant/data class/workload if relevant.
- Criterion and sub-part evaluated.
- Time period or confirmation date.

### 7.2. N/A May Apply Only Partially

For example, a service has no public ingress yet maintains outbound connections to a vendor. Criteria for internet-facing inbound WAF may be N/A; criteria for outbound egress controls and TLS verification still apply. Do not lump all network security into a single N/A.

Similarly, a service may use no queue for synchronous requests while running a scheduler that spawns background jobs. Asynchronous processing criteria may still apply to the job queue or scheduler execution.

### 7.3. Attach Expiries or Review Triggers

N/A conclusions should be revisited upon:

- Architecture or dependency changes.
- Adding endpoints, regions, tenants, or data classes.
- Adding queues, schedulers, event streams, or background workers.
- Changing vendors/platforms or responsibility boundaries.
- Enabling new features or changing traffic patterns.
- Changes to contracts, regulations, or policies.
- Incidents revealing conditions uncovered by the prior N/A.
- Major releases/versions altering scope.

For criteria tied to rapidly changing states, set an expiration/review date. For stable architectural criteria, trigger-based reviews can work, though major-change ORRs should still re-verify.

## 8. Practical Examples: When Is N/A Appropriate?

### 8.1. Queue Backlog Criterion

**Criterion:** Dashboards and alerts exist for queue depth, consumer lag, and oldest message age.

**N/A may fit when:** the service processes requests synchronously, neither publishes nor consumes messages, and has no managed queues, streams, or background message workers in production scope.

**Appropriate evidence:** confirmed architecture/dependency diagrams, deployed resource inventory, configuration, and runtime dependency scans.

**Reassessment trigger:** adding event-driven integrations, async jobs, or brokers.

**Do not mark N/A when:** the service uses a message broker managed by the platform team. The service still has a dependency and must verify platform dashboards/alerts, owners, and how the service team receives alerts.

### 8.2. Multi-Region Failover Criterion

**Criterion:** A failover plan exists to a second region.

**N/A may fit when:** the service is designed and approved to run in a single region with no multi-region commitment or requirement; continuity strategy is defined via an alternative suited to business impact, such as restore/rebuild within an agreed RTO.

**Appropriate evidence:** deployment topology, service criticality/continuity decision, and RTO/RPO approval.

**Reassessment trigger:** changes to tier/criticality, SLAs/SLOs, business requirements, or region expansion.

**Note:** N/A for active-active or cross-region failover does not mean N/A for backups, restores, zone resilience, or continuity plans. Those criteria must be evaluated separately.

### 8.3. Public Endpoint/WAF Criterion

**Criterion:** Public ingress must pass through a WAF with rule verification.

**N/A may fit when:** the service has no inbound endpoints from the internet, receiving traffic solely from a clearly defined private network/service mesh.

**Appropriate evidence:** ingress/gateway configuration, network policies, endpoint inventory, and external exposure scans.

**Reassessment trigger:** exposing a public API, custom domain, partner ingress, or changing network boundaries.

**Do not mark N/A when:** the service lacks public endpoints yet calls outbound vendor APIs. Egress security, TLS, credentials, and vendor dependencies still apply.

### 8.4. Personal Data Criterion

**Criterion:** Procedures exist to handle personal data access/deletion requests.

**N/A may fit when:** owner-confirmed data flows and data classifications show the service does not collect, process, store, or forward data within the relevant regulatory scope.

**Appropriate evidence:** data inventory, schema/data-flow reviews, log/payload classification, and versioned privacy assessment.

**Reassessment trigger:** adding fields, telemetry, analytics, user identities, exports, or vendor data sharing.

**Note:** Do not infer "stores no data" merely because the database sits outside the service. A service can log, cache, or forward personal data.

### 8.5. Database Backup/Restore Criterion

**Criterion:** The service has backups and restore tests for production data.

**N/A may fit when:** the service holds no persistent state/data and owns no resources requiring backup; all state can be regenerated from defined sources of truth.

**Appropriate evidence:** architecture, storage inventory, volume/object store inventory, data flows, and service owner confirmation.

**Reassessment trigger:** adding persistent volumes, object storage, local state, databases, file uploads, or non-reproducible configuration data.

**Do not mark N/A when:** using managed databases or managed object storage. The provider may run backups, yet the service must still verify retention, restore responsibility, and data recovery.

### 8.6. Vendor Support Escalation Criterion

**Criterion:** Support contracts and escalation paths exist for critical vendor dependencies.

**N/A may fit when:** dependency inventory proves the service uses no third-party/vendor services in runtime or operational recovery scope.

**Appropriate evidence:** dependency register, egress inventory, integration catalog, and owner attestation.

**Reassessment trigger:** adding a SaaS/API provider, managed external service, support vendor, or outsourced operations.

**Note:** Cloud providers can be vendors even when the service calls no direct third-party APIs. Assess responsibility boundaries and support dependencies of the underlying platform.

### 8.7. On-Call/Paging Criterion

**Criterion:** On-call schedules and paging exist for production incidents.

**N/A may fit when:** the subject is genuinely outside production scope with no production operational responsibilities; however, the system- or environment-level service owner/responsible team must still be documented.

**Appropriate evidence:** service tier, deployment scope, support model, and ownership matrix.

**Reassessment trigger:** promoting the service to production, expanding user base, or raising criticality.

**Do not mark N/A simply because:** the team lacks an on-call schedule. Missing responders is a readiness gap to resolve, not a reason to drop the criterion.

## 9. Cases Where N/A Must Not Be Used

Some excuses sound reasonable yet actually indicate missing controls.

| Stated Reason | Better Status | Why |
|---|---|---|
| No dashboard/alert yet | `FAIL` or `NOT_TESTED` | Applicability condition exists; control is unproven |
| Unsure if service has a queue | `UNKNOWN` | Dependencies have not been identified |
| Cloud provider manages database | `PASS` for inherited control with evidence; or `PARTIAL` | Backup/restore duties are usually shared |
| Another team is responsible | `OUT_OF_SCOPE` for execution with owner/handoff; overall criterion still needs a result | Accountability does not vanish by shifting teams |
| No time to test | `NOT_TESTED` | Lack of time does not make a criterion non-applicable |
| No approver available | `BLOCKED` or `FAIL` per policy | Missing governance/authority |
| Control is too hard or costly | `WAIVED`/`RISK_ACCEPTED` if approved | Cost does not eliminate the risk |
| No evidence available | `UNKNOWN` or `NOT_TESTED` | Condition cannot be verified |
| Feature not yet implemented | Depends on scope: N/A for current release or `NOT_READY` for upcoming enablement | Must state exact timing and feature flag state |
| No prior incidents | Not a reason for N/A | Absence of past incidents does not prove a control is unnecessary |

## 10. N/A in Checklists with Conditional Criteria

Checklists should state applicability conditions explicitly rather than leaving reviewers to guess.

Examples:

| Criterion | Applicability Condition | If Condition Does Not Exist |
|---|---|---|
| Queue lag alerts | Service has consumers or async message workflows | N/A if evidence proves no consumer/queue in scope |
| Database restore test | Service owns or relies on persistent data stores | If managed store, assess inherited/shared control; N/A only when no persistent state requires recovery |
| Public WAF | Service has public inbound endpoints | N/A if no public ingress, confirmed by network exposure evidence |
| Cross-region failover | Service tier/business continuity requires multi-region | N/A only when continuity decision approves another strategy; other recovery controls still apply |
| Vendor support escalation | Critical vendor dependencies exist | N/A if dependency inventory proves no vendors in scope |
| Personal data deletion | Service handles data in regulatory scope | N/A if data flows/classification confirm no such data is handled |

When designing checklists, add an `applicability_condition` field and require reviewers to log evidence for that condition. If the condition is unassessed, status must be `UNKNOWN` rather than N/A.

## 11. Approving N/A Conclusions

Not everyone has authority to exclude a criterion from ORR. Confirmers must understand both the criterion and the relevant architecture/scope.

### 11.1. Roles

- **Criterion owner:** defines the criterion's objective and applicability conditions.
- **Service owner:** confirms architecture, workload, and service scope.
- **Domain owner:** confirms data or business semantics where relevant.
- **Platform/dependency owner:** confirms inherited controls and responsibility boundaries.
- **Reviewer/ORR facilitator:** verifies rationale, evidence, and consistency.
- **Risk/security approver:** reviews when exclusions impact security, data, or major risk controls.

A service owner can confirm the service does not use a queue, while criteria involving a platform-shared queue may need platform owner confirmation. Personal data conclusions require data/privacy owner sign-off if organizational policy demands it.

### 11.2. Risk-Based Approval

Criteria directly affecting data loss, security, continuity, or customer impact require appropriately authorized reviewers. Do not force heavy multi-level approvals for low-risk items if policy does not require them, yet never let an author self-approve N/A on a high-impact control needing independent review.

### 11.3. What Should Reviewers Check?

1. Are the criterion and control objective interpreted accurately?
2. Is scope—service/release/environment/region/tenant—clear?
3. Does the rationale describe a genuinely absent condition rather than inconvenience?
4. Is evidence direct, fresh, and covering the full scope?
5. Are any shared/inherited responsibilities overlooked?
6. Are compensating controls or risk waivers misclassified as N/A?
7. Does any part of the criterion still apply and need separate assessment?
8. Are residual risks and limitations clearly stated?
9. Who confirmed it, and who provides independent review when needed?
10. Are triggers/dates/owners defined for re-evaluation?
11. Is the conclusion consistent with dependent criteria?
12. Are evidence references accessible under appropriate permissions?

If a critical question remains unanswered, reviewers should request more evidence or change status to UNKNOWN/BLOCKED instead of accepting N/A.

## 12. Change Management and Re-Evaluating N/A

A valid N/A today can become mandatory after a small change.

### 12.1. Reassessment Triggers

Bind N/A conclusions to concrete events:

- Architecture/dependency changes.
- New endpoints, regions, tenants, or workloads.
- New data stores, queues, schedulers, or vendor integrations.
- Data classification/privacy assessment changes.
- Service tier, SLO, RTO/RPO, or business criticality changes.
- Owner/platform responsibility changes.
- Contract, regulation, or security policy updates.
- Incidents/postmortems uncovering uncovered conditions.
- Major releases or feature flags enabling new capabilities.

### 12.2. Automatically Queuing N/A for Review

If the service catalog or change management emits events, link events to N/A criteria to generate review tasks. For instance, adding a managed queue to the dependency inventory reopens previously N/A queue monitoring, backlog alerting, and replay runbook criteria.

Never automatically flip N/A to PASS upon change. Change status only after evaluating the criterion with new evidence.

### 12.3. Preserve History; Never Overwrite Old Rationales

Retain who made the conclusion, which evidence was used, and when conclusions changed. If N/A transitions to PASS/FAIL, preserve both the previous state and the reason for re-evaluation. This helps reviewers understand why the earlier conclusion was valid in the prior scope.

## 13. Sample Record for an N/A Criterion

A complete record can use the following structure:

```yaml
criterion_assessment:
  criterion_id: ORR-ASYNC-OBS-001
  title: "Queue depth, consumer lag and oldest message age are monitored"
  status: NOT_APPLICABLE
  applicability:
    scope:
      service: "[service name]"
      release: "[release or architecture revision]"
      environment: production
      regions: ["[region list] "]
    condition: "A production asynchronous message consumer exists"
    condition_result: false
  rationale:
    statement: >-
      The assessed production service has no queue, stream consumer,
      message broker integration or background message worker.
      Requests are processed synchronously in the request path.
    evidence:
      - reference: "[architecture/dependency inventory reference]"
        revision: "[revision]"
        verified_at: "[UTC timestamp]"
      - reference: "[deployed resource/config inventory]"
        scope: "[environment and region coverage]"
        verified_at: "[UTC timestamp]"
    limitations:
      - "[coverage limitation, or none]"
  controls:
    inherited: false
    compensating: "[none or approved control reference]"
    residual_risk: "[none identified or describe]"
  reassessment:
    triggers:
      - "Add a queue, event stream or asynchronous worker"
      - "Introduce a vendor integration that processes messages asynchronously"
    owner: "[service owner/team]"
    review_by: "[date or next ORR/change event]"
  decision:
    assessed_by: "[role/identity]"
    reviewed_by: "[independent reviewer role]"
    approved_by: "[approver if required]"
    decided_at: "[UTC timestamp]"
    decision_reference: "[ORR record/reference]"
```

This is a metadata template, not a mandatory schema for a specific tool. Use statuses, fields, and formats supported by your ORR system while preserving the semantics of N/A, evidence, scope, and reassessment triggers.

## 14. Reusable N/A Rationale Templates

### 14.1. No Queue/Consumer

> Queue backlog monitoring criteria do not apply to service `X` in production release `Y` because the service neither publishes nor consumes messages and has no background message workers within the assessed scope. Confirmed by dependency inventory revision `Z`, deployed resource inventory for regions `A/B`, and service owner confirmation dated `D`. Re-evaluate when adding a broker, stream, or asynchronous worker.

### 14.2. No Public Inbound Endpoint

> Public inbound WAF criteria do not apply to component `X` because the component exposes no internet-facing endpoints; inbound traffic originates solely from the internal gateway under network policy `P`. Evidence includes ingress inventory, gateway configuration, and external exposure scan dated `D`. Outbound egress and TLS controls remain evaluated separately. Re-evaluate when exposing a public API or partner ingress.

### 14.3. No Persistent State Held

> Service-owned data backup criteria do not apply to stateless component `X` because the component stores no persistent data in databases, object stores, or durable volumes; required state is fetched from source of truth `Y` and can be regenerated via procedure `Z`. Supported by storage/resource inventory and data-flow review revision `R`. Re-evaluate when adding persistent storage or non-reproducible local state.

### 14.4. Specific Data Class Not Handled

> Handling criteria for data class `C` do not apply to service `X` in scope `S` because data inventory and data-flow assessment revision `R` confirm the service does not collect, store, process, or forward this data class. Log/telemetry fields were checked under reference `L`. Re-evaluate when adding fields, integrations, or new data flows.

Replace template placeholders with real evidence confirmed by appropriate owners. Never copy sample sentences if actual conditions differ.

## 15. Common Mistakes When Recording N/A

| Mistake | Consequence | Fix |
|---|---|---|
| Writing only `N/A` | Reviewers do not know why | Document absent condition, scope, and evidence |
| Using N/A for unfinished work | Hides readiness gaps | Use FAIL/NOT_TESTED/BLOCKED accurately |
| Using N/A due to missing owner | Operational accountability left blank | Assign an owner; escalate if absent |
| Using N/A because platform manages it | Overlooks shared responsibility | Document inherited controls and provider/platform evidence |
| Failing to bound scope | Conclusion applied too broadly | State release, environment, region, tenant, and data class |
| Evidence is only verbal confirmation | Hard to verify independently | Cite inventory, config, architecture, or test evidence |
| Omitting evidence limitations | Conclusion appears surer than data warrants | State coverage, sampling, and unchecked sources |
| No reassessment trigger | N/A persists after architecture changes | Attach triggers, owner, and review date |
| Bundling multiple controls into one N/A | Applicable sub-part gets skipped | Split criteria by control objective |
| Treating waivers as N/A | Unresolved risk gets masked | Record waiver/risk acceptance with expiry and remediation |
| Not preserving history | Cannot tell why status changed | Version assessments and decision records |

## 16. Reviewer Checklist for an N/A Conclusion

Reviewers can use these questions:

1. Are the criterion and control objective interpreted accurately?
2. Are applicability conditions clearly defined?
3. Is service/release/environment/region/tenant scope complete?
4. Does the rationale describe a genuinely non-existent condition rather than inconvenience?
5. Does evidence clearly state source, revision, timestamp, and coverage?
6. Was runtime/configuration reconciled with architecture/dependency inventory?
7. Are there shared responsibilities or inherited controls requiring evaluation?
8. Is a compensating control or waiver being mislabeled as N/A?
9. Does any portion of the criterion still apply and need separate assessment?
10. Are residual risks and limitations explicitly recorded?
11. Who confirmed it, and who conducts independent review when needed?
12. Are there triggers/dates/owners for reassessment?
13. Is the conclusion consistent with dependent criteria?
14. Are evidence references accessible under appropriate permissions?

If any key question cannot be answered, reviewers should require supplemental evidence or change status to UNKNOWN/BLOCKED rather than accepting N/A.

## 17. ORR Checklist for N/A Governance

Reviewers should verify:

1. The criterion set defines applicability conditions and consistent outcome statuses.
2. N/A is separated from PASS, FAIL, PARTIAL, NOT_TESTED, UNKNOWN, BLOCKED, and WAIVED.
3. Every N/A has a specific rationale, not merely a label or vague statement.
4. Scope covers relevant service/release/environment/region/tenant/data classes.
5. Evidence includes source, revision/time, reference, and coverage.
6. Negative evidence is backed by appropriate inventory/config/runtime reviews.
7. Inherited/shared controls are identified and not erroneously excluded.
8. Compensating controls and risk waivers have separate approvals/evidence.
9. Confirmers and reviewers hold authority commensurate with risk.
10. Reassessment triggers, owners, and review dates are documented.
11. Architecture/dependency changes can reopen N/A criteria.
12. Decision history and evidence are retained per retention policy.
13. Critical N/As are reviewed in ORR sign-off without breaking control objective coverage.

ORR-blocking deficiencies include: using N/A to hide an unimplemented control; lacking evidence for claims of absent dependencies/data paths; wrongly excluding platform/vendor responsibilities; or waiving high-impact criteria without authorized reviewers. If evidence is insufficient, status must reflect uncertainty with an owner and resolution deadline.

## 18. Completion Criteria

An N/A conclusion is clear enough for the ORR record when an independent reviewer can answer:

- Which criterion was evaluated and what is its control objective?
- For what exact scope was it concluded N/A?
- Which condition makes the criterion inapplicable in that scope?
- Which evidence confirms that condition, how far does it reach, and what are its limits?
- Are there inherited/shared responsibilities or alternative controls?
- Are there residual risks to record separately?
- Who confirmed it, who reviewed it, and where is the decision stored?
- What changes will require re-evaluating this conclusion?

High-quality N/A documentation keeps checklists faithful to the service's architecture and scope while preserving decision transparency. When specific rationales are paired with evidence, owners, scopes, and reassessment triggers, reviewers can tell genuinely non-applicable criteria apart from operational gaps needing remediation—enabling evidence-based readiness decisions.
