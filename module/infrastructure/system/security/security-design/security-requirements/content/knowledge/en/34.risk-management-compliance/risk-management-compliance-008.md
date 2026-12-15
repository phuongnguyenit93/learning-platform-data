# Monitor: monitoring security requirements and risks throughout the system life cycle

## 1. Objective of Monitor

A security requirement may pass pre-release testing yet lose effectiveness afterward: new accounts get over-privileged out-of-process, services change config, data flows route through a new provider, or logging systems stop sending events. Monitor is the activity of maintaining evidence of actual state, detecting changes, and using those results to adjust risk decisions.

In the Risk management and compliance chapter of the Security Requirements module, the central question is: **which requirements are still met, what evidence suffices to conclude, and what must happen when initial assumptions no longer hold?**

In the NIST Risk Management Framework, the Monitor step maintains ongoing awareness of security and privacy posture to support risk management decisions; outputs include ongoing control assessments, result analysis, responses, and reporting to management. This is one reference approach to organizing monitoring activities. [Source: NIST RMF — Monitor Step](https://csrc.nist.gov/projects/risk-management/about-rmf/monitor-step).

After this lesson, learners can:

- Translate a security requirement into a monitoring specification with metrics, evidence sources, thresholds, and owners.
- Design operational verification for authentication, authorization, data, logging, and recovery.
- Distinguish requirement violations from missing evidence or approved exceptions.
- Link findings to risk registers, architectural changes, tests, and treatment decisions.

Thresholds, deadlines, identifiers, and scenarios in this lesson are design examples for a hypothetical system. They must be tuned to real risks, contracts, and applicable obligations; they are neither NIST defaults nor legal compliance commitments.

## 2. What to monitor?

Suppose an invoice admin portal has the requirement: "Every admin user access to invoice export features must have multi-factor authentication and permission checks scoped to the data-owning organization."

A chart counting successful logins does not prove this requirement is met. You must know which access paths exist, which accounts are in scope, where authorization decisions occur, which policy is running, and whether end-to-end behavioral verification evidence exists.

| Monitored subject | Question to answer | Example evidence |
| --- | --- | --- |
| Security requirement | Does actual behavior still satisfy approved criteria? | Tests of allowed and disallowed access |
| Control effectiveness | Does the deployed mechanism operate properly in defined scope? | Policy inspection, deployed config, and behavioral check results |
| Risk assumptions | Have assets, actors, data flows, or exposure changed? | Architectural changes, new endpoints, provider events |
| Compliance evidence | Does evidence have enough scope, timing, and provenance to inspect? | Versioned reports, reproducible queries, approval records |
| Response process | Are findings assigned to owners and closed via verification? | Tickets, risk decisions, and retest results |

Operational monitoring, security testing, and audits complement each other. Operational data shows what is happening; active testing creates conditions to verify rare branches too; auditing examines evidence and execution within a defined scope. Never substitute one evidence type for every kind of conclusion.

### Continuous does not mean every check runs every second

A monitoring program can combine event-driven signals, periodic checks, and manual reviews. NIST SP 800-137 emphasizes visibility into assets, threats, vulnerabilities, and control effectiveness to support risk-based response. [Source: NIST SP 800-137](https://csrc.nist.gov/pubs/sp/800/137/final).

In the illustrative design, privileged permission changes may need immediate handling; account list reconciliation runs daily; recovery drills run monthly or upon storage architecture changes. Frequency must match consequences and the period the organization can tolerate going blind to drift.

## 3. Inputs and outputs of a Monitor plan

Before choosing tools, identify the inputs:

1. Asset inventory, owners, environments, and data flows in scope.
2. Requirement list with IDs and verification criteria.
3. Threat model, risk register, and assumptions used for risk acceptance.
4. Mapping from requirements to architectural components, controls, and test cases.
5. List of exceptions, compensating measures, approvers, and expiration dates.
6. Approved evidence sources, access rights, collection schedule, and retention period.

A useful output is not just a dashboard. You need per-requirement conclusions, supporting evidence, follow-up actions, changes to residual risk, and a decision on whether to continue operating under current conditions.

~~~mermaid
flowchart TD
    A["Risks and applicable obligations"] --> B["Requirements with verification criteria"]
    B --> C["Controls and architectural components"]
    C --> D["Collect evidence during operation"]
    D --> E{"Sufficient evidence and still met?"}
    E -->|"Sufficient, met"| F["Record result and keep monitoring"]
    E -->|"Missing or drifted"| G["Triage, assess impact, assign handling"]
    G --> H["Remediate or make authorized risk decision"]
    H --> I["Re-verify, update records"]
    I --> B
    F --> D
~~~

The feedback loop must return to requirement specifications. If a new access path falls outside old check scope, fixing alerts alone will not close the design gap.

## 4. Turning requirements into monitoring contracts

A monitoring contract states clearly when conclusions can be drawn, when to alert, and who owns handling. Use this template in requirement specs:

| Component | Content to specify |
| --- | --- |
| Requirement ID and version | Stable identifier and active requirement version |
| Related risk | Threat scenario, assets, and harm to reduce |
| Scope | Endpoints, accounts, organizations, data, environments, exclusions |
| Criteria to maintain | Required behavior or state |
| Verification method | Config reconciliation, event observation, active testing, or record review |
| Measurement definition | Numerator, denominator, unit, time window, deduplication rules |
| Evidence quality | Source, freshness, coverage, policy version, allowed latency |
| Thresholds and deadlines | Violation conditions, data loss, acknowledgment and response bounds |
| Handling authority | Alert responder, control owner, risk owner, escalation path |
| Closure conditions | Re-verification evidence, exact-scope results, related decisions |

### Example MON-AUTH-01: sustaining MFA on admin paths

**Risk:** an attacker uses a leaked password to export invoice data.

**Requirement SEC-AUTH-04 version 3:** every interactive user accessing in-scope admin features must pass the approved MFA policy. Machine identities are governed under separate requirements. Emergency accounts, if any, must sit under separate exception and monitoring mechanisms.

Illustrative monitoring contract:

- Reconcile active admin accounts against applied policy at least every 24 hours and after permission changes.
- After every access-config change, run synthetic-account tests: policy-compliant flows proceed; non-compliant flows block before returning data.
- Take policy decisions from a trusted auth source including proper MFA context, instead of trusting a browser-sent field alone.
- Alert when an admin access path bypasses policy or an account sits outside mandatory policy.
- If the latest config snapshot is older than 24 hours, evidence status is `UNKNOWN`; do not infer the policy still holds.
- IAM team owns the control; application team owns access-path tests; on-call responder acknowledges within 15 minutes per committed on-call schedule.
- Close findings only once actual config and end-to-end tests together prove the access path is protected.

"MFA enrolled" and "MFA properly enforced at resource access" are two distinct claims. Measuring enrollment rate alone lets a system report passing while stale sessions, alternate endpoints, or un-scoped policies leave gaps.

## 5. Designing measurements and conclusions

### 5.1. Coverage must rest on the asset inventory

Example definitions:

~~~text
Fresh evidence coverage
  = in-scope assets with valid, unexpired evidence
    / total in-scope assets

Proven compliance rate
  = in-scope assets with unexpired PASS results
    / total in-scope assets

Overdue remediation rate
  = open findings past due date
    / total open findings in measurement scope
~~~

If the denominator is 0, report `N/A` and explain scope; never show 100% automatically.

Suppose the inventory has 100 services. 80 send fresh evidence: 78 `PASS`, 2 `FAIL`; 20 lack valid evidence.

- Fresh evidence coverage: 80/100 = 80%.
- Proven compliance rate: 78/100 = 78%.
- `PASS` rate among evidenced items: 78/80 = 97.5%.

The 97.5% figure describes only the observed subset. Reports must show the 20 `UNKNOWN` and 2 `FAIL` services so decision-makers see the gaps.

The denominator inventory must reconcile against provisioning or deployment sources. If a service is omitted from both inventory and collector, internal dashboards look consistent while missing real scope.

### 5.2. Evidence status and exceptions are two separate dimensions

| Assessment status | Meaning |
| --- | --- |
| PASS | Unexpired evidence shows criteria met within tested scope |
| FAIL | Evidence shows at least one criterion unmet |
| UNKNOWN | Evidence missing, broken, untrusted, or expired |
| NOT_APPLICABLE | Reviewed rationale shows requirement does not apply to this target |

Approved exceptions should be an accompanying attribute, not overwrite assessment outcomes. A `FAIL` control with an active exception remains technically `FAIL`; the exception record explains operating conditions, risk acceptor, and remediation deadline.

A `PASS` also needs scope bounds. Testing one endpoint group at one instant does not prove other endpoints or the entire interval between tests pass.

### 5.3. Control metrics vs. risk metrics

Control metrics show how mechanisms are maintained, e.g., share of admin accounts inside mandatory policy. Risk metrics track exposure or potential harm, e.g., number of sensitive-data export paths unverified after changes.

Rising alerts may stem from increased attacks, new detectors, or wider coverage. Analyze root causes before concluding risk rose proportionally. Likewise, zero alerts may mean the collector broke.

## 6. Monitoring five security requirement groups

### 6.1. Authentication

Track policies actually enforced: MFA, account life cycle, session and credential revocation, emergency accounts, and service identities.

Example revocation requirement: "After an employee account is disabled, all admin access across listed paths must be denied within 5 minutes maximum." Measurement plans must specify the start marker at the identity system, in-scope session/token types, reference clock, and how to test without real employee accounts.

Monitoring disabled-account counts does not prove old sessions stopped working. Verify post-revocation access behavior against the architecture's actual mechanisms.

### 6.2. Authorization

Monitor privileged changes, policy drift, lingering permissions, and boundaries between organizations or customers.

Example SEC-AUTHZ-07: "Org A users cannot read or export Org B invoices via API, UI, background jobs, or file download paths." Evidence should combine denied-access tests with allowed-access tests using synthetic data for independent test organizations.

High HTTP 403 rates do not prove policy correctness: a broken service may reject valid requests too. Checks must verify allowed access, denied access, and absence of unauthorized data or side effects.

### 6.3. Data

Track storage and transit locations, access rights, encryption configs, key usage, retention, and deletion per approved requirements.

For example, when a new storage bucket appears in the invoice flow, monitoring must reconcile it against data classification and owners, rather than checking only previously manually registered stores.

For data deletion requirements, evidence must distinguish active serving data, search copies, caches, and backups. Conclusions must reflect mechanisms and timelines per copy type; deleting a row from the primary database does not prove all copies vanished.

### 6.4. Logging and investigability

Monitor presence of mandatory events, data fields, delivery latency, integrity, and log access permissions.

Example SEC-LOG-03: every admin permission change must generate a record with actor ID, target ID, action, outcome, event timestamp, correlation ID, and relevant policy version. Do not log passwords, access tokens, secret keys, or full invoice contents to serve this metric.

Tests must trigger synthetic operations with correlation IDs, then verify both the path to the evidence store and alert rules. A collector heartbeat proves only that the collector emits heartbeats, not that applications emit required events properly.

### 6.5. Recovery

Monitor backup results, usable copy freshness, key accessibility during recovery, permissions inside recovery environments, and drill outcomes.

Example hypothetical requirement: max RPO 15 minutes and max RTO 2 hours for the invoice service. Drill plans must define:

- RPO evaluated by newest consistently recovered data marker relative to simulated incident time.
- RTO measured from agreed start marker until business functions pass defined readiness criteria.
- Checks covering dependencies like identity, keys, network config, and reference data.
- Drill environments protecting data and limiting access per requirements.

A "backup succeeded" alert proves a job finished per tool criteria. Proving recovery meets requirements demands restore tests and checks of actual data, functions, and duration.

## 7. Evidence quality and monitoring the monitoring system itself

An evidence chain typically spans source application or platform, collector, transport, store, transformations, queries, and reports. Any link can drop, delay, or misinterpret data.

Specify at least these attributes:

- **Provenance:** originating system, collecting identity, environment, and inspected target.
- **Context:** requirement ID, policy version, deployment version, and scope.
- **Timing:** occurrence time, ingestion time, timezone, clock-skew bounds, allowed latency.
- **Completeness:** expected events, dropped events, non-reporting assets, data-gap windows.
- **Reproducibility:** query or tool version, parameters, and inputs needed to re-check.
- **Protection:** read/write/delete rights, retention, evidence backups, and evidence-access audit trails.

Hashes detect modification relative to a known reference; a hash sitting beside a file proves neither who created the file nor that source data is accurate. If risks include log tampering, protect sources, admin permissions, stores, and reconciliation mechanisms.

### Three tests for the monitoring pipeline

1. **End-to-end test:** emit a safe synthetic event; verify record and alert creation.
2. **Source-loss test:** deliberately stop a test source; verify status flips to `UNKNOWN` and a recipient is notified.
3. **Recovery test:** restore transport; check delayed or replayed data does not generate duplicate conclusions or tickets.

Keep tests scoped and owned. Never put real sensitive data into synthetic events just to test log shipping.

Evidence retention must follow purpose, investigation needs, contracts, and applicable obligations. Dashboards can show aggregate counts while tightly restricting access to detailed logs; avoid copying raw data into every report.

## 8. Tracking changes and re-assessment decisions

Config drift monitoring works only when baselines are versioned and approved. A legitimate change can still introduce new risks requiring assessment.

| Change event | What must be re-examined |
| --- | --- |
| Opening new admin endpoint or public API | Trust boundaries, authentication, authorization, logging, test scope |
| Switching identity providers | MFA policies, session revocation, access decision claims, failure modes |
| Adding sensitive data fields | Classification, processing purpose, access rights, retention, deletion |
| Adding a data-processing provider | Data flows, responsibilities, shared evidence, contractual obligations |
| Changing backup or key-management architecture | Recoverability, RPO/RTO, emergency access permissions |
| Discovering relevant new attack techniques | Threat assumptions, current control capability, extra testing needs |
| Decommissioning a component | Revoke permissions and secrets, handle remaining data, update inventory and evidence |

Upon changes, you may need to revisit threat models, revise requirements, add tests, or escalate continued-operation decisions to authorized officials. Never auto-update baselines to current state to silence alerts: that legitimizes misconfigurations.

If using an operational authorization model, specify which events force re-review. Operations supplies facts; authorized officials decide per established governance.

## 9. From findings to risk treatment

A treatment workflow can follow seven steps:

1. **Verify facts:** cross-check source, scope, timing, latency, and possible detector faults.
2. **Classify:** requirement breach, missing evidence, config drift, scope change, or incident indicator.
3. **Assess impact:** affected assets, exposure, harm, and still-active measures.
4. **Assign accountability:** name control owner, risk owner, deadline, and escalation path.
5. **Execute decision:** remediate, restrict features, apply compensating controls, or request authorized risk acceptance.
6. **Re-verify:** use original criteria plus regression tests for the discovered drift path.
7. **Update records:** store evidence, risk register, requirements, architecture, and close/continue-monitoring decisions.

If a finding indicates an active incident, route to incident response immediately; do not wait for periodic risk review meetings.

Alerts must tie to action. For instance, "admin account outside MFA policy" must define how to block access, revoke privileges, or restore policy, and who may execute it. Automated actions with business impact need clear triggers, scope, and recovery plans.

### Exceptions must expire

An exception record should note requirement ID, scope, reason, harm, compensating controls, risk owner, approver, expiration time, and exit criteria.

Exception monitoring must answer: is scope expanding, do compensating controls still work, is expiration approaching, and does risk stay within approved bounds? Expiration must trigger policy-defined handling; never auto-renew.

Technical risk acceptance also does not waive a mandatory obligation. When obligation interpretation or compliance exceptions are needed, appropriate accountable roles must examine what actually applies.

## 10. Tracing from evidence to requirements and obligations

A useful traceability chain is:

~~~text
Obligation or control objective
  -> risk
  -> versioned requirement
  -> implemented component
  -> test case / measurement
  -> time- and scope-bound evidence
  -> finding
  -> decision and re-verification result
~~~

Example for the hypothetical system:

| Link | Illustrative value |
| --- | --- |
| Objective | Restrict exporting another organization's invoices |
| Risk | R-17: user A accesses org B data |
| Requirement | SEC-AUTHZ-07 v2 |
| Components | Export API and file-export worker |
| Verification | T-AUTHZ-12: same-org allowed test and cross-org negative test |
| Evidence | Test results bound to release, policy, and run timestamp |
| Finding | F-204: worker fails to re-check permissions for background requests |
| Decision | Suspend affected feature, fix control, retest |
| Closure condition | Behavior meets requirement across API, worker, and result download path |

A standard-mapping table shows only suggested links. Supporting compliance conclusions requires confirming applicable obligations, scope, assessment period, and evidence quality. Never infer compliance with an entire standard just because one requirement reads `PASS`.

Shared-service evidence also needs clear boundaries. IAM teams can prove policy config; applications must still prove they invoke the right policy across every in-scope access path.

## 11. Scenario: admin privileges drifting outside policy

The invoice portal has 100 admin accounts in inventory. A fresh config snapshot shows 97 accounts under mandatory MFA policy; 3 accounts were just created via an uncovered legacy admin flow. The collector works normally.

**Initial conclusion:** config evidence coverage is 100/100, while compliant-config rate is 97/100. The three accounts are `FAIL`, not `UNKNOWN`. However, config data alone does not prove full login behavior for the remaining 97 accounts.

**Verification:** IAM cross-checks config and policy version; application team uses test accounts to check access via the legacy flow. Results confirm admin functions are reachable without MFA.

**Immediate containment:** authorized roles apply suitable restrictions to the affected path. If unauthorized access indicators appear, incident response investigates per dedicated procedures.

**Remediation:** fix the provisioning flow, reconcile all accounts, and test access paths. Add post-privilege-change tests, and require new accounts to enter mandatory policy before use.

**Risk update:** records log potential exposure window, data scope, evidence confidence, and unknowns. Do not write "no exploitation" merely because no records were found, especially if log completeness during that window is unproven.

**Finding closure:** requires re-verification results, evidence across affected accounts and access paths, control owner confirmation, and requirement doc updates. Merging the fix ticket alone does not close it.

## 12. Integrating Monitor into the development life cycle

| Phase | Requirement-linked work |
| --- | --- |
| Analysis | Define risks, in-scope targets, and acceptable evidence |
| Design | Place enforcement points, observation points, evidence access rights, and data-loss modes |
| Build | Implement controls, mandatory events, tests, and policy versioning |
| Release | Verify monitoring pipelines run, alert recipients assigned, and release-blocking criteria |
| Operation | Reconcile scope, evaluate evidence, handle drift and exceptions |
| Change | Assess impact, update threat model, requirements, and test cases |
| Decommissioning | Revoke access, handle remaining data, retain evidence per policy |

Critical controls should have operational readiness criteria: data sources connected, measurements defined, alert recipients assigned, source-loss scenarios tested, and evidence retrievable.

Do not apply one universal response to missing evidence. For a sensitive-data export path, the organization might restrict the feature when verification breaks; for another feature, short-term substitutes may apply. Design and approve responses based on real impact.

## 13. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Measuring whatever tools already emit | Many metrics, zero answers on which requirements hold | Start from requirements and decisions to support |
| Counting only reporting sources | Unmonitored assets vanish from denominator | Reconcile against independent inventory and provisioning sources |
| Treating missing data as zero violations | Creates false sense of safety | Define freshness and flip to `UNKNOWN` upon expiration |
| Checking configuration only | Misses access paths or actual runtime behavior | Combine end-to-end testing with architectural reconciliation |
| Testing denied access only | A service rejecting everything can still pass | Test both allowed access and absence of side effects |
| Auto-updating baselines to silence alerts | Masks unapproved drift | Version and approve baseline changes |
| Exceptions lacking expiration dates | Temporary risks persist indefinitely | Track expiration and compensating control effectiveness |
| Closing solely by ticket status | Unproven whether requirement was restored | Close via re-verification across real scope |
| Collecting excessive sensitive data | Amplifies impact if monitoring store leaks | Collect minimum needed for purpose and restrict rights |
| Reporting a single average rate | Hides a critical `FAIL` asset | Show criticality, scope, and status distribution |

## 14. Practice: building a Monitor plan

For the invoice export feature, build a minimal monitoring table covering five requirements: admin authentication, cross-organization isolation, export file protection, action logging, and service recovery.

For each requirement, specify:

1. Risks and architectural components to monitor.
2. Scope, `PASS`/`FAIL` criteria, and conclusion limits.
3. Evidence sources, freshness, numerator, and denominator.
4. Frequency and events forcing re-verification.
5. `UNKNOWN` rules and how to detect monitoring pipeline faults.
6. Owners, response deadlines, and decision authorities.
7. Evidence needed to close drift.
8. How risk registers, requirements, and test cases update.

Next, examine three scenarios: a new export worker absent from inventory; log source disconnected; an authorization exception expires. A goal-meeting plan must show how each scenario is detected, who receives the work, and what decision must be made.

Monitor has value when evidence drives action and improves requirements. The desired outcome is that the organization knows what remains assured, what has drifted, what cannot yet be concluded, and who is handling remaining risk.
