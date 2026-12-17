# Post-change review

## 1. What is post-change review?

**Post-change review** is a structured evaluation performed after a change has been deployed to determine whether the change met its objectives, satisfied approval conditions, maintained controls, and produced intended results. It examines technical outcomes, business impact, information security, operations, residual risk, and the quality of the change governance process.

In change governance, successful approval and deployment are insufficient to conclude that a change met requirements. A release may finish yet fail user acceptance; a configuration may look right at deployment time yet fail to forward logs afterward; an integration may work yet expose more data than intended; an emergency change may restore service yet leave temporary access rights unrevoked. Post-change review detects these discrepancies and defines necessary actions.

For example, an organization exposes a customer portal to the Internet after adding external login and partner APIs. Post-change review must check whether features operate as required, authentication and authorization are enforced properly, logs capture events completely, alerts reach the right on-call team, data is protected, and approval conditions are fulfilled. If a partner account remains unrevoked or an API fails to send logs, the organization must record the gap, assess risk, and assign remediation.

Within the **SECURITY_GOVERNANCE_RISK** module, post-change review links change decisions to real-world outcomes and risk governance records. It supports confirming control effectiveness, updating the risk register, closing or reopening treatment actions, managing exceptions, and producing evidence for leadership, customers, or audits.

## 2. Objectives of post-change review

Post-change review must answer these key questions:

- Was the change deployed within the approved scope and version?
- Were business objectives and acceptance criteria met?
- Were security, privacy, compliance, and operational conditions satisfied?
- Are new or modified controls implemented and operating properly?
- Did unintended impacts, defects, incidents, or service degradations occur?
- What new risks emerged, and does residual risk sit within appetite?
- Do rollback, support, and recovery plans work when needed?
- Have records, configurations, diagrams, runbooks, and asset inventories been updated?
- Are follow-up actions, owners, and deadlines clearly defined?
- Are there improvements needed in the change governance process?

Review outcomes are not merely "pass" or "fail." A change may achieve primary goals yet retain manageable gaps; require further observation due to insufficient runtime; or need reopening when severe risks surface.

## 3. Distinguishing post-change review from other activities

The following activities relate closely yet serve distinct purposes:

| Activity | Timing | Primary Purpose |
|---|---|---|
| Change approval | Pre-deployment | Review proposal, impact, risks, resources, and authority |
| Pre-implementation check | Immediately pre-deployment | Confirm release conditions, backups, rollback, approvals, and readiness |
| Deployment verification | During or right after deployment | Confirm change applied cleanly and basic system health holds |
| Post-change review | Post-deployment | Evaluate outcomes, impact, controls, risks, and lessons |
| Post-implementation review (PIR) | After project or deployment stabilizes | Holistically evaluate objectives, benefits, cost, schedule, operations, and lessons |
| Incident review | Post-incident | Analyze events, root causes, impact, response, and recurrence prevention |
| Control effectiveness assessment | Periodic or event-driven | Evaluate design, implementation, and operating effectiveness of controls |

In some organizations, post-change review sits inside PIR. For minor technical changes, a brief review may suffice. For major changes, emergency changes, critical systems, or changes affecting sensitive data, in-depth and potentially multi-stage reviews are needed.

## 4. When should post-change review be performed?

Not every change needs identical review depth. Set criteria by risk level and change type. Cases commonly requiring review include:

- Major changes to architecture, platforms, networks, identity, or data storage.
- Exposing services to the Internet or adding external user groups.
- Adding APIs, integrations, vendors, or sub-processors.
- Modifying authentication, authorization, encryption, logging, or monitoring mechanisms.
- Changes affecting personal, sensitive, or critical data.
- Changes to production systems, critical services, or recoverability.
- Changes carrying approval conditions, exceptions, or tracked residual risks.
- Emergency changes executed during incidents or for critical vulnerabilities.
- Changes involving rollbacks, defects, outages, or unintended impacts.
- Changes required by audit, customer, or regulatory mandates.

For minor changes, use post-deployment verification and log results in the change record. For critical changes, assign an appropriately independent reviewer, clear acceptance criteria, and predetermined check timings.

## 5. Defining review scope and timing

Review scope must align with the approved change. Identify:

1. Change request ID and deployed version.
2. Affected systems, services, environments, data, and user groups.
3. Deployed portions, deferred portions, and dropped portions.
4. Approval conditions and accepted risks.
5. New, modified, or retired controls.
6. Related vendors, integrations, and dependencies.
7. Observation period and evidence sources.
8. Teams responsible for confirming outcomes.

Review timing must be close enough to catch deviations yet long enough to observe live behavior. It can be split into:

- **Immediate verification:** immediately post-deployment to confirm basic configs, services, permissions, and logs.
- **Early-life review:** after initial stabilization to check defects, alerts, load, and user feedback.
- **Follow-up review:** after sufficient operating runtime to assess periodic controls, trends, and effectiveness.

Specific deadlines depend on change magnitude and risk emergence speed. Do not wait a full quarter to inspect if a change could cause severe consequences immediately post-release.

## 6. Inputs to prepare

Before reviewing, collect:

- Change request, change description, and pre/post scope baseline.
- Approval decision, conditions, exceptions, and approver.
- Deployment plan, test plan, rollback plan, and deployment outcomes.
- Business requirements, acceptance criteria, and user confirmation results.
- Pre-change risk assessment and current risk register.
- Control design, control mapping, and affected controls list.
- Configurations, logs, tickets, monitoring reports, and test results.
- Incidents, errors, alerts, support tickets, and user feedback.
- Updated architecture docs, data flows, asset inventories, and runbooks.
- Vendor records, contracts, sub-processors, and evidence for third-party changes.
- Open action plans, dependencies, and risk acceptance decisions.

Predefine evidence sources and providers. If an item of evidence is absent, note clearly what is missing, who supplies it, and when. Do not substitute verbal claims for evidence when conclusions concern critical controls.

## 7. Dimensions to evaluate

### 7.1. Scope completion

Compare the approved scope against what actually deployed. Verify:

- Are deliverables and features complete?
- Were any components dropped, substituted, or built differently from design?
- Were any unapproved changes introduced?
- Do production configs match the tested version?
- Were pre-release conditions confirmed?

If live scope differs from baseline, determine whether the variance was approved through proper workflow. Unapproved deviations must be logged and impact-assessed.

### 7.2. Business and product outcomes

Evaluate whether functionality solves the stated need, meets acceptance criteria, and avoids impeding business operations. Review:

- Transaction success and error rates.
- Processing latency, responsiveness, and adoption.
- User feedback, complaints, and support tickets.
- Achievement of expected benefits or outcomes.
- Which features are actively used versus unaccepted.

Business results must be viewed alongside security results. A widely adopted feature that permits over-privileged access cannot be deemed an unqualified success.

### 7.3. Information security and privacy

Inspect affected controls:

- Authentication, MFA, SSO, session management, and account recovery.
- Authorization, least privilege, service accounts, and privileged accounts.
- Encryption, key management, and data protection in transit and at rest.
- Management of secrets, tokens, API keys, and certificates.
- Logging, time synchronization, alerting, and monitoring.
- Vulnerability scanning, secure configuration, and security testing.
- Data classification, retention, export, sharing, and deletion.
- Incident response, isolation, access revocation, and notification procedures.

Evaluate whether controls properly cover new environments, accounts, data, and user groups. Examine both configuration and live operation during the observation period.

### 7.4. Availability and operations

Check latency, errors, load, capacity, monitoring, support, backups, and recovery. If the change affects critical services, verify RTO/RPO, failover options, and rollback capability.

### 7.5. Obligations and contracts

Assess whether the change triggers new legal, contractual, SLA, privacy, or notification requirements. If vendors or sub-processors are involved, verify terms, service scope, access rights, evidence, and shared responsibilities.

### 7.6. Resources and costs

Compare actual costs and resources against estimates. Identify change overruns, ongoing operating expenses, needed skillsets, and unresolved dependencies. If benefits or costs diverge materially from the business case, record causes and impact on next decisions.

## 8. Post-change control verification

A central piece of post-change review is checking whether designed or modified controls operate in the live environment.

### 8.1. Design and scope check

Cross-check control objectives against the actual change. Determine:

- Does the control address the right risk scenario?
- Does scope cover new assets, users, and data?
- Are roles, frequency, and trigger conditions clear?
- Are exceptions and failure modes designed?
- What evidence is generated and who reviews it?

### 8.2. Implementation check

Verify configurations or procedures were applied to the right systems and environments. Use config exports, coverage reports, deployment tickets, access inspections, and control owner confirmations.

Do not rely solely on design docs or test-environment screenshots to conclude production is configured properly.

### 8.3. Operational effectiveness check

Sample or inspect data across a suitable period to confirm the control operates correctly. Examples:

- Check whether access grants carry approvals and timely revocations.
- Check login logs and privileged activity.
- Check whether alerts route to on-call staff and get handled within target times.
- Check backup jobs and restore test outcomes.
- Check access reviews or data owner confirmations.

Sampling methods and sizes must fit frequency, criticality, and risk. If runtime has been too brief to test periodic execution, state that the review confirms initial implementation only and schedule a follow-up.

### 8.4. Exception and dependency check

Review exempted accounts, systems, data, or processes. Confirm exceptions have an approver, expiration, compensating measures, and revocation conditions. Verify vendor, shared-service, or identity dependencies operate as assumed.

## 9. Evaluating incidents and unintended impacts

Post-change, review events occurring during deployment and stabilization:

- Service disruption, performance degradation, or data loss.
- Authentication errors, mis-assigned permissions, or out-of-scope access.
- Anomalous security alerts or missing logs.
- Integration failures, data corruption, or duplicate transactions.
- Unrevoked temporary accounts or lingering emergency configs.
- Incidents from vendors, sub-processors, or dependent services.
- User reports of unexpected feature behavior.

If an incident occurred, link post-change review to incident review. Do not supersede active incident response processes. When a severe incident is ongoing, prioritize protecting people, data, and services per response procedures; post-change review resumes once conditions permit.

### 9.1. Distinguishing change-caused incidents from coincidental events

Do not blame a change merely because an incident followed release. Examine timelines, logs, config changes, processing flows, related components, and alternate hypotheses. Note confidence levels clearly. If evidence is insufficient, mark status as under investigation rather than asserting causation.

### 9.2. Unintended impacts

A change can create effects outside the change request—such as higher load on identity systems, sensitive data leaking into logs, altered user file-sharing habits, or increased support volume. Record, assess, and feed significant unintended impacts into remediation plans.

## 10. Assessing residual risk

Post-change residual risk may differ from expectations because:

- Some controls failed to deploy or achieved only partial coverage.
- Actual effectiveness falls below risk assessment assumptions.
- New access paths, data, or dependencies emerged.
- Business impact proved greater than anticipated.
- Exceptions dragged on or temporary measures proved inadequate.
- Incidents or environment shifts occurred post-deployment.

The risk owner must reassess likelihood and impact using the organization's approved methodology, grounded in live controls and evidence. Never lower risk ratings simply because a change request closed or an action moved to Implemented.

If residual risk exceeds appetite, add treatments, narrow features, restrict access, apply compensating controls, or escalate for decision. Risk acceptance must be executed by proper authority with an expiration date and review conditions when needed.

## 11. Defining success criteria

Review criteria should be established prior to or at change approval. Categorize as:

| Category | Example Criteria |
|---|---|
| Scope | Features, systems, and environments in baseline deployed; variances approved |
| Business | Processes achieve outcomes, transactions succeed, and users accept per thresholds |
| Security | Authentication, authorization, encryption, and configs meet approved specs |
| Monitoring | Logs collected, alerts tested, and handlers assigned |
| Operations | SLAs, capacity, support, backups, and recovery meet targets |
| Compliance | Requirements and contractual clauses verified within applicable scope |
| Risk | Residual risk assessed and within appetite or backed by valid decision |
| Records | Diagrams, runbooks, asset inventories, and control records updated |

Criteria should specify target values, measurement methods, data sources, periods, owners, and verifiers. For example, "complete activity logging" must specify which log sources, capture rate, timeframe, missing-log detection method, and accountable owner.

## 12. Post-change review workflow

### Step 1. Identify trigger and owner

The change manager or governance lead determines which changes require review, timing, scope, and lead. For critical changes, assign an assessor who did not directly execute the entire change.

### Step 2. Confirm baseline and deployed version

Gather the approved change request, scope, conditions, version, and deployment records. Identify actual changes deployed and deviations from approval.

### Step 3. Define criteria and evidence

Select criteria aligned to objectives, risks, and approval conditions. List required evidence, sources, observation window, and providers.

### Step 4. Inspect outcomes and scope

Cross-check deliverables, features, configurations, and live scope. Log met, unmet, deferred, and out-of-scope items.

### Step 5. Inspect controls and operations

Evaluate design, implementation, operation, evidence, exceptions, and dependencies of affected controls.

### Step 6. Review incidents and unintended impacts

Examine incidents, errors, alerts, outages, user feedback, and impacts on connected systems. Link incident reviews when needed.

### Step 7. Assess risk and residual risk

Update risk scenarios, likelihood, impact, control gaps, and residual risk levels. Determine if extra treatment or acceptance decisions are needed.

### Step 8. Define actions and conclusion

Log action, owner, due date, resources, closure criteria, and priority. Conclude review status: successful, successful with actions, partially successful, or unsuccessful.

### Step 9. Approve and update records

Risk owner, control owner, product/project owner, and appropriate authority review per scope. Update the change record, risk register, control library, vendor register, and operational docs.

### Step 10. Track and close review

Track actions until criteria are met and verified. If conditions remain open, record status and re-review date. Close the review only under the approved mechanism.

~~~mermaid
flowchart TD
    A[Select change for review] --> B[Confirm baseline and version]
    B --> C[Set criteria and collect evidence]
    C --> D[Check scope and outcomes]
    D --> E[Assess controls and operations]
    E --> F[Review incidents and side effects]
    F --> G[Assess residual risk]
    G --> H[Create actions and conclusion]
    H --> I[Approve, update records]
    I --> J[Track and close review]
~~~

## 13. Review conclusions and follow-up handling

Use these conclusions:

| Conclusion | Meaning | Next Action |
|---|---|---|
| Successful | Objectives, conditions, and critical criteria met; no open gaps in review scope | Finalize records and monitor per normal cycle |
| Successful with actions | Primary goals met, but minor actions or monitoring conditions remain | Assign owner, deadline, and track through verification |
| Partially successful | Portion of scope or criteria unmet; residual risk requires handling | Add treatment, narrow scope, or escalate |
| Unsuccessful | Change missed objectives or created unacceptable risk | Roll back, suspend, remediate, or choose another option |
| Inconclusive | Insufficient runtime or evidence to conclude | Gather more evidence and schedule next review |

Labels must be defined in internal procedures. "Successful with actions" does not mean actions can be ignored; each action still needs an owner and closure criteria. "Inconclusive" must specify missing evidence and expected decision date.

## 14. Rollback, remediation, and continuation decisions

When review uncovers issues, decide how to respond:

- **Rollback:** revert the system to its pre-change state when feasible and appropriate.
- **Remediation:** fix defects or add controls without reversing the entire change.
- **Containment:** restrict features, privileges, data, or connections to limit impact while fixing.
- **Phased release:** keep part of the scope, defer unmet parts, and roll out incrementally.
- **Accept with conditions:** continue operating subject to measures, boundaries, owner, and valid risk approval.
- **Suspend or reject:** pause or halt the change when risk is unmanageable.

Rollback is not always safe or possible. Converted data, live transactions, or schema shifts can make reverting riskier. Rollback plans must be designed and tested upfront; when infeasible, maintain approved containment and recovery options.

Continuation decisions must rest on risk level, obligations, controllability, and authority—not sunk costs or announced launch dates.

## 15. Practical example: post-change review of a partner API exposure

### 15.1. Change context

An enterprise adds an API allowing partners to update order statuses. Previously, only internal employees accessed the system over a private network. The new scope adds machine-to-machine identities, API tokens, Internet-facing endpoints, and partner data-update rights.

Prior to release, the change authority required:

- Separate credentials per partner.
- API authorization restricted solely to orders belonging to that partner.
- Rate limiting and input validation.
- API logs forwarded to monitoring.
- Token revocation and incident handling workflows.
- Passing API authorization and security tests.

### 15.2. Post-deployment check results

After stabilization, the review team collects:

- Change request and approval decision.
- API gateway configs and token inventory.
- Authentication and authorization test outcomes.
- API logs, alerts, and handling records.
- Support tickets and integration errors.
- Partner roster and designated contacts.

Illustrative outcomes:

| Criterion | Result | Assessment |
|---|---|---|
| Per-partner unique tokens | Met | Token inventory and owners exist |
| Per-partner authorization | Partially met | One lookup endpoint missed order-ownership check in one code branch |
| Rate limiting | Met | Configured and threshold-tested |
| API logging | Partially met | Success logs complete; some auth errors not forwarded |
| Alerting | Unmet | Repeated rejected-token alerts failed to route to the right on-call team |
| Token revocation | Met | Workflow tested with one partner |
| Security testing | Conditionally met | Re-test endpoint after fixing authorization |

### 15.3. Risk assessment

An endpoint failing to enforce order-ownership checks could let partners read or alter out-of-scope data—a critical gap affecting data confidentiality and integrity. Missing auth-error logs and misrouted alerts weaken detection of token-guessing attempts.

The risk owner must reassess likelihood and impact, inspect affected endpoints and data volume, and determine whether unauthorized access occurred. If evidence is lacking, investigate per appropriate workflows.

### 15.4. Actions and decision

1. Temporarily disable the flawed endpoint or limit affected features until fixed.
2. Fix order-ownership checks and test both positive and negative access cases.
3. Add auth-error logging and verify completeness forwarded to monitoring.
4. Fix alerting, assign the on-call team, and test escalation.
5. Audit tokens, revoke unneeded ones, and confirm per-partner owners.
6. Reopen the endpoint only after test evidence and authorized approval.

The review may conclude "Partially successful" until critical gaps are verified closed. The change record remains under monitoring; the risk register updates; actions hold owners and due dates. This illustrates how post-deployment checks catch variances missed in initial testing.

## 16. Measuring outcomes and tracking metrics

Metrics should reflect both change objectives and control quality. Depending on the change, track:

### 16.1. Progress and scope metrics

- Percentage of deliverables meeting criteria.
- Count of unapproved deviations from baseline.
- Count of open release conditions.
- Count of critical post-deployment defects.
- Count of overdue review actions.

### 16.2. Security and control metrics

- Share of new accounts or assets covered by controls.
- Percentage of logs collected from designated sources.
- Count and duration of access exceptions.
- Alerts unhandled within target response times.
- Open critical vulnerabilities.
- Percentage of controls verified by evidence.

### 16.3. Operational and business metrics

- Availability, response time, and error rate.
- Failed or misprocessed transactions.
- Support requests and complaints.
- Recovery duration and backup/DR test results.
- Feature adoption and realized benefits.

Do not define excessive metrics nobody uses. Each metric needs a definition, data source, frequency, threshold, owner, and breach action. Avoid metrics easily gamed, such as suppressing alert counts by raising thresholds until real events go unseen.

## 17. Lessons learned and process improvement

Post-change review should yield actionable lessons for future changes. Examine:

- Were initial requirements and scope clear and complete?
- Did impact assessment spot the right dependencies and risks?
- Did qualified specialists join at the right time?
- Were approval conditions concrete and verifiable?
- Did testing cover failure modes and unintended access paths?
- Were rollback and operational support ready?
- Were resources, skills, or accountabilities lacking?
- Which warnings or findings surfaced earlier yet went unaddressed?
- Which changes can be standardized into reusable models or controls?

Convert lessons into improvement actions rather than burying them in minutes. For example, if multiple changes overlook service accounts, update change assessment templates and architecture checklists; if alerts go unowned, fix on-call matrices and test escalation.

Do not turn reviews into individual blame exercises. Focusing on process design, conditions, information, dependencies, and decision quality reduces recurrence.

## 18. Managing post-review actions

Each action must record:

| Field | Content |
|---|---|
| Action ID | Unique identifier |
| Finding | Issue or improvement opportunity |
| Related risk/control | Linked risk and control |
| Action description | Required work and expected outcome |
| Owner | Accountable person |
| Priority | Risk-based priority |
| Due date | Target deadline |
| Dependencies | Prerequisites and conditions |
| Acceptance criteria | Verifiable closure criteria |
| Evidence | Required evidence to retain |
| Status | Planned, In progress, Blocked, Implemented, Verified, or Closed |
| Escalation | Trigger conditions and escalation tier |

Mark Verified only once an appropriate reviewer inspects evidence. Implemented means work was deployed, not necessarily proven effective. If an action goes overdue, assess interim risk, apply temporary measures, and obtain authorized extension approval.

## 19. Evidence and records to retain

Post-change review records typically include:

- Change request and approved baseline.
- Approval minutes, conditions, and exceptions.
- Deployment plan, deployment results, and actual deployed version.
- Functional, security, integration, and operational test results.
- Configurations, logs, alerts, and monitoring reports.
- Incident records, defects, and user feedback.
- Control evaluation, risk assessment, and residual risk.
- Gaps, actions, owners, deadlines, and closure evidence.
- Updated architecture, data flows, runbooks, and asset inventories.
- Review conclusion, approver, and lessons learned.

Each piece of evidence requires source, timestamp, scope, version, and verifier. Documents holding sensitive information must be stored and shared per data classification rules. Avoid putting passwords, secret keys, or unnecessary personal data into minutes.

## 20. Roles and responsibilities

- **Change manager:** coordinates reviews, ensures records and change statuses stay updated.
- **Project manager:** provides baseline, schedule, cost, dependencies, and delivery outcomes.
- **Product owner/business owner:** confirms objectives, features, acceptance, and business outcomes.
- **Risk owner:** evaluates risk scenarios, residual risk, and treatment decisions within authority.
- **Control owner:** confirms control design, deployment, operation, and evidence.
- **Security reviewer:** evaluates configurations, threats, testing, and info security controls.
- **Operations owner:** confirms monitoring, support, capacity, backups, and recovery.
- **Data owner:** confirms classification, access rights, data flows, and retention.
- **Vendor manager:** verifies vendor responsibilities and evidence.
- **Legal/Compliance:** reviews relevant obligations and contractual terms.
- **Change authority:** decides continuation, rollback, remediation, or risk acceptance per authority.
- **Internal audit or independent assurance:** may independently evaluate processes and evidence within assigned scope.

Implementers may supply evidence, yet critical changes require appropriately independent review. Avoid allowing one person to deploy, self-verify all criteria, and self-accept risks beyond authority.

## 21. Post-change review template

The YAML below illustrates a review record for a partner API change. IDs, dates, and values are for learning purposes only.

~~~yaml
post_change_review_id: PCR-EXAMPLE-01
change_id: CHG-PARTNER-API-01
title: Post-deployment review of partner API
review_date: 2026-12-03
review_owner: Change manager
change_owner: Product owner
scope:
  systems:
    - API gateway
    - Order service
  environments:
    - Production
  users:
    - Approved partners
baseline_reference: Approved change request
deployed_version: release-2026.12
review_period:
  start: 2026-11-20
  end: 2026-12-03

approval_conditions:
  - Dedicated token per partner
  - Authorization scoped to partner orders
  - API logs forwarded to monitoring
  - Token revocation procedure active

assessment:
  scope_delivery: Achieved
  business_outcome: Achieved
  security_controls: Partially achieved
  operations: Achieved with actions
  compliance: Reviewed
  evidence_quality: Sufficient with limitations

findings:
  - finding_id: PCR-F-01
    description: One endpoint misses order-ownership authorization check
    severity: High
    related_risk: RSK-PARTNER-API-01
    related_control: CTL-API-AUTHZ-02
    status: Open
  - finding_id: PCR-F-02
    description: Some authentication errors are not forwarded to monitoring
    severity: Medium
    related_risk: RSK-API-MONITORING-01
    related_control: CTL-LOG-API-01
    status: Open

actions:
  - action_id: PCR-A-01
    description: Fix order-ownership authorization check and retest
    owner: API engineering team
    due_date: 2026-12-08
    status: In progress
    acceptance_criteria:
      - Out-of-scope access is denied
      - Positive and negative tests pass
    evidence:
      - API test results
      - Fix release approval
  - action_id: PCR-A-02
    description: Add auth-error logging and test alerting
    owner: Platform team and SOC
    due_date: 2026-12-10
    status: Planned
    acceptance_criteria:
      - Error events forwarded completely
      - Alerts reach the designated on-call team
    evidence:
      - Sample logs
      - Alert test results

risk_assessment:
  current_rating: Pending reassessment
  residual_risk: Pending risk owner review
  acceptance_status: Not approved
  risk_owner: Order service owner

review_conclusion: Partially successful
decision:
  status: Continue with restrictions
  conditions:
    - Affected endpoint restricted until fix verification
    - Risk owner reviews residual risk prior to full reopening
  approver: Change authority per delegation matrix

lessons_learned:
  - Add object-ownership authorization tests for all endpoints
  - Test error-log completeness prior to release

next_review_date: 2026-12-12
closure_criteria:
  - Critical findings verified closed
  - Residual risk evaluated and dispositioned per authority
  - Operational records and evidence updated
~~~

In real records, use verified change IDs, versions, evidence, and conclusions. Illustrative values must never be treated as actual approvals or outcomes.

## 22. Common mistakes in post-change review

| Mistake | Consequence | Improvement |
|---|---|---|
| Checking only whether the service boots | Misses business, security, and operational defects | Apply predefined multi-dimensional criteria |
| Reviewing too early and declaring effectiveness | Insufficient operational runtime data | Separate immediate verification from follow-up review |
| Relying solely on implementer claims | Lacks independent evidence | Inspect configs, logs, tickets, and operational samples |
| Not comparing against baseline | Out-of-scope variances go undetected | Reconcile deployed version and scope with approval |
| Ignoring approval conditions | Critical conditions may stay incomplete | Track conditions and assigned verifiers |
| Treating Implemented as Verified | Closes actions without proof of effectiveness | Separate implementation from verification status |
| Skipping residual risk assessment | New risks or remaining gaps go unmanaged | Risk owner reassesses using evidence |
| Ignoring incidents and alerts | Misses unintended side effects | Review incidents, logs, and user feedback |
| Closing review with critical actions open | Loses tracking and escalation visibility | Keep status open or conditional |
| Not updating docs and risk register | Governance records drift from reality | Update all linked data repositories |
| Not capturing lessons | Same issues recur in subsequent changes | Convert lessons into process improvements |
| Letting implementers self-approve all results | Lacks independent checks and creates conflict of interest | Assign reviewers and approvers by risk level |

## 23. Practical exercise

An organization migrates its internal document management system to a new cloud platform. The change was approved with conditions: MFA for admin accounts, data encryption, access logs sent to SIEM, daily backups, and restore testing before project closure.

After three weeks of operation, the review team finds:

- Users access the system and most functions work normally.
- MFA is enabled for internal admins, yet vendor support accounts are not covered by the policy.
- Configuration reports show encryption enabled on the primary datastore; no evidence covers temporary exports.
- Login logs reach SIEM, yet document-download logs are incomplete.
- Daily backups ran; no restore test report exists.
- Some users report sharing-link permissions are broader than expected.

Complete these tasks:

1. Define review scope and criteria based on approval conditions.
2. Distinguish initial deployment status from proven operating effectiveness.
3. Evaluate each finding across security, data, and operations.
4. Identify risk scenarios, control gaps, and residual risk.
5. Propose interim measures for vendor accounts, download logs, and sharing permissions.
6. Draft actions with owners, deadlines, closure criteria, and evidence.
7. State a review conclusion and decide whether to continue, restrict, or roll back.
8. Set a follow-up schedule and review closure conditions.

**Analysis hints:** A working system does not mean every condition was satisfied. MFA misses vendor accounts; primary encryption does not prove temporary exports are protected; incomplete download logs weaken detection; backups lack restore testing; overly broad sharing links pose data exposure risks. Restrict or revoke unneeded vendor accounts, tighten link sharing, enable download logging, and run restore testing. Control owners must supply configs, logs, and reports; the risk owner evaluates residual risk and escalates per authority. The review may conclude partially successful or inconclusive, with follow-up once critical conditions are verified.

## 24. Checklist before closing post-change review

- [ ] Change request, baseline, and deployed version confirmed.
- [ ] Actual scope compared against approved scope.
- [ ] Business objectives and acceptance criteria evaluated.
- [ ] Approval conditions and exceptions inspected.
- [ ] Control design, deployment, and operation distinguished.
- [ ] Evidence carries source, timestamp, scope, and verifier.
- [ ] Incidents, errors, alerts, and unintended impacts reviewed.
- [ ] Assets, data, access permissions, and dependencies updated.
- [ ] Residual risk assessed and properly accepted if required.
- [ ] Rollback, remediation, or containment decided where needed.
- [ ] Every action has owner, deadline, priority, and closure criteria.
- [ ] Critical actions close only after verification evidence.
- [ ] Risk register, control library, vendor records, and runbooks updated.
- [ ] Lessons converted into improvement actions.
- [ ] Conclusion, approver, and follow-up schedule recorded.

## 25. Conclusion

Post-change review determines what outcomes a change actually produced, whether approval conditions were satisfied, whether controls operate, and whether residual risk is managed. Reviews must compare against baseline, verify business, security, operational, and obligation results, inspect incidents, evidence, and unintended impacts, and assign actions with owners, deadlines, and verification criteria. When outcomes link back to change records, risk registers, and control evidence, the organization can decide to continue, remediate, restrict, or roll back on solid footing while improving change governance quality across future deployments.
