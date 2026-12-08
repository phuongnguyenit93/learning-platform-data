# Reviewing Uncovered Areas and Rationale for Accepting Gaps

A test plan may contain many scenarios and still miss critical things. A journey may remain untested for a less common role; a change may affect legacy data while the regression suite uses only new data; a dependent service may remain untested when disconnected; or a requirement may lack evidence in the environment customers actually use. Therefore, coverage design does not end once the team writes enough test cases. Teams must regularly review uncovered areas, understand root causes, and explicitly decide which gaps must be filled and which can be accepted within risk boundaries.

Within **VALIDATION_TESTING_STRATEGY**, reviewing uncovered areas is the activity of comparing objectives, requirements, risks, journeys, and test conditions against available evidence. The aim is to uncover significant omissions before release decisions while avoiding wasted effort on duplicate or zero-value checks. Every accepted gap requires rationale, an owner, compensating controls, a review deadline, and an authorized decision-maker.

## 1. Understanding Coverage and Coverage Gaps

### Coverage Is the Degree to Which Evidence Satisfies Defined Scope

Test coverage describes how thoroughly requirements, risks, features, conditions, flows, or structures have been verified by one or more methods. This concept extends beyond the percentage of executed code lines.

Coverage perspectives typically include:

- **Requirement coverage:** are requirements and acceptance criteria linked to tests and results?
- **Risk coverage:** do prioritized risks have appropriate test scenarios and control evidence?
- **Feature coverage:** are features, business rules, and critical states tested?
- **Journey coverage:** can users complete core flows and error branches?
- **Condition coverage:** are data partitions, boundary values, permissions, states, and condition combinations examined?
- **Integration coverage:** are API, database, cache, queue, and provider boundaries verified?
- **Platform coverage:** are supported browsers, devices, OSes, configurations, and environments represented?
- **Non-functional coverage:** do performance, security, accessibility, reliability, fault tolerance, and recovery have evidence?
- **Operational coverage:** are deployment, monitoring, rollback, backup, restore, and incident handling verified?

Each perspective answers a different question. A suite with high line coverage may still lack permission checks, bad data handling, cross-service journeys, or incident recovery. Conversely, a passing E2E journey does not prove every logic branch or code structure was tested.

### A Coverage Gap Is an Area Lacking Sufficiently Reliable Evidence

A coverage gap exists when an objective, condition, or risk in validation scope lacks suitable evidence to draw a conclusion. Gaps arise when:

- No test scenario exists.
- Scenarios exist yet have not been executed.
- Scenarios ran yet failed to check the right expected outcomes.
- Environments or data do not represent real-world conditions.
- Results are unstable or untraceable.
- A dependency remains untested or is only mocked.
- Evidence is outdated relative to the current version.
- Scope was tested yet excluded an important variant.

Do not treat an item listed in a test plan as covered. Count evidence only when you can point to version, conditions, results, and links to the verified objective.

### Distinguishing Gaps, Defects, and Intentional Limits

The following statuses must be distinguished:

| Status | Meaning | How to handle |
|---|---|---|
| Not designed | No verification method or scenario exists | Assess risk and add design if needed |
| Not executed | Scenarios exist yet have not run on the relevant version or environment | Schedule execution or document why unrun |
| Run without oracle | Actions ran without defining what constitutes a right result | Build criteria and evidence sources |
| Blocked | Cannot test due to missing permissions, data, environment, or dependencies | Record cause, unblocker, and deadline |
| Failed | Evidence shows the product violates criteria | Log defect, assess impact, and remediate |
| Not applicable | Item unrelated to defined scope or configuration | Record exclusion rationale and confirmer |
| Conditionally accepted | Gap remains yet carries a risk-acceptance decision | Record approver, compensating controls, and expiration date |
| Covered | Current evidence meets agreed criteria | Save links and monitor validity on changes |

A blocked item does not automatically become not applicable. An untested item cannot be marked passed merely because no bug was logged. Clear classification keeps reporting accurate.

## 2. Defining Scope for Reviews

### Establishing a Coverage Baseline

Before hunting for gaps, determine the version and scope under evaluation:

- Product version, commit, or build.
- Environment and configuration.
- In-scope requirements, journeys, and user groups.
- Risks and quality criteria requiring verification.
- Supported platforms, devices, and integrations.
- Changes since the previous review.
- Intentionally excluded conditions or components.

If scope is unclear, coverage percentages lack a credible denominator. For instance, reporting "90% of requirements tested" means little if the team does not know what the remaining 10% are, how critical they are, and why they were omitted.

### Identifying Authoritative Reference Sources

Reviews should cross-check against agreed sources, such as:

- Approved requirements and acceptance criteria.
- Risk registers and risk-handling decisions.
- Journey maps and role models.
- Architecture, dependency diagrams, and integration contracts.
- Supported platform or configuration matrices.
- Non-functional criteria, SLIs/SLOs, and recovery requirements.
- Security, privacy policies, and relevant obligations.
- Change decisions and incident records.

If two sources conflict, clarify which holds authority and who resolves it. Never cherry-pick a convenient source to make coverage rates look better.

### Choosing Appropriate Measurement Units

Depending on perspective, coverage units may be requirements, risks, journeys, rules, states, conditions, APIs, platforms, or code branches. Clearly specify units and formulas.

Examples:

- Requirement coverage: requirements with valid evidence divided by total in-scope requirements.
- Risk coverage: prioritized risks with verified controls and evidence divided by total prioritized risks.
- Journey coverage: critical journeys with passing checks divided by total journeys to test.
- Platform coverage: supported configurations verified divided by total configurations in the matrix.
- Branch coverage: executed branches divided by total tool-recorded branches.

These rates cannot be summed or compared directly if units, scopes, and criteria differ.

## 3. Reviewing Coverage by Requirements and Business Objectives

### Tracing from Requirements to Evidence

A traceability matrix identifies which requirements have tests, results, and associated versions. Example:

| ID | Requirement or objective | Risk | Scenario | Results and evidence | Status |
|---|---|---|---|---|---|
| REQ-01 | Users can log in | Valid accounts rejected | TC-LOGIN-01 | Current build result and auth logs | Covered |
| REQ-02 | Members view only own tenant data | Cross-tenant data exposure | TC-AUTHZ-07 | Requests, responses, and permission checks | Covered |
| REQ-03 | Transactions are not double-recorded | Retries cause duplicate side effects | None yet | No evidence yet | Gap |
| REQ-04 | Reports finish within deadline | Workers process too slowly | TC-REPORT-04 | Run at low load, not yet at high load | Partially covered |

Matrices must link to inspectable evidence, not just test case IDs. For key objectives, retain run outcomes, versions, environments, data, logs, or traces as appropriate.

### Checking Acceptance Criteria and Exception Branches

One requirement can span many conditions. For example, "admin can invite members" must consider valid addresses, existing addresses, expired invites, recipients who are already members, admin losing permissions, and unavailable email services.

Reviews should ask:

- Does every acceptance criterion have a verification method?
- Are preconditions and postconditions clear?
- Have rejection and exception branches been considered?
- Are there boundary cases or important condition combinations?
- Are expected outcomes observable and distinguishable?
- Do criteria still fit the current version?

A requirement tested only along its happy path is usually under-covered if error branches carry significant consequences.

### Checking Whether Business Objectives Are Measured

Not every business goal turns into a functional test case. For instance, reducing task completion time may require user testing, task timing, or behavioral analytics. Increasing conversion rates may need empirical data or post-release product analytics.

Distinguish technical test evidence from value-validation evidence. If a goal cannot be verified pre-release, document post-release measurement methods, review thresholds, and monitors.

## 4. Reviewing Coverage by Risk

### Matching Risk Level to Evidence Depth

High risks require stronger evidence and often multiple perspectives. Reviews should examine:

- Is the risk described by cause, event, and consequence?
- Are likelihood and impact justified?
- Do controls and an owner exist?
- Do scenarios test the actual cause or consequence?
- Is evidence representative of relevant environments and data?
- Are recovery or side effects tested where needed?
- Has an authorized person reviewed residual risk?

Do not use test case counts as a proxy for risk coverage. One severe risk might need only a few well-crafted scenarios, provided they test the right conditions, oracles, and final states.

### Finding Unbacked Risks

Build a prioritized risk list and link each item to scenarios and results. Unlinked items require dedicated inspection. Pay particular attention to:

- Risks around access control, tenant isolation, and sensitive data.
- Risks of lost, wrong, or duplicated transactions.
- Risks from external services and components owned by other teams.
- Risks around synchronization, retries, duplicate events, and async states.
- Risks around performance, load, resource exhaustion, and cascading failures.
- Risks around backups, restores, failover, and recovery.
- Risks around deployment, migrations, rollbacks, and configuration.

If a risk is not tested directly, check whether other controls provide strong enough evidence. For example, an authorization control may be verified via design review, API tests, and config checks; a UI test alone is rarely sufficient.

### Assessing Evidence Freshness and Validity

Old evidence may stop applying after code, schema, provider, configuration, or journey changes. For each piece of evidence, check:

- Which version produced it?
- Are conditions and environments equivalent to the current version?
- Have related parts changed since that run?
- Have new bugs or incidents invalidated old assumptions?
- Can results be reused, or must tests re-run?
- Has the owner confirmed fitness?

Do not mark an item covered just because a test case exists in the repository. Know when it ran and whether results still represent current behavior.

## 5. Reviewing Coverage by Journey and Role

### Checking Main Paths and Critical Branches

For each journey, cross-check:

- Starting points and preconditions.
- Business steps and state transitions.
- Integration points and dependencies.
- Success conditions.
- Error, timeout, retry, and cancellation branches.
- Synchronous and asynchronous side effects.
- Final state and resumability.

A journey can be tested end-to-end yet still omit permission revocation, lost connections, or late events. Choose branches by consequence and likelihood rather than creating every zero-value combination.

### Reviewing Role and Permission Matrices

A journey often behaves differently across identities, roles, and tenants. Cross-check:

- Unauthenticated users.
- Standard users.
- Administrators.
- Approvers or privileged roles.
- Locked, expired, or revoked accounts.
- Users from other tenants or organizations.

Check both allowed and denied actions. Gaps in tenant isolation, admin privileges, and sensitive data deserve priority because impact can be severe even when few users are affected.

### Checking Side Effects and Final States

For journeys with side effects, verify not just UI status but also:

- Were business records created or updated accurately?
- Were required events or messages emitted?
- Were emails, SMS, invoices, or transactions created for the right recipients and counts?
- Were caches, search indexes, or dependent systems updated?
- Did audit logs capture accurate actors, resources, and timestamps?
- Were unwanted side effects avoided when transactions were rejected?

A common gap is verifying primary outputs without checking side effects—for example, the UI shows an order created while inventory remained unreserved or two confirmation emails went out.

## 6. Reviewing Coverage by Data, Conditions, and Platforms

### Data Partitions and Boundary Values

For each critical field or rule, verify equivalence partitions and boundaries are represented:

- Normal valid values.
- Minimum and maximum values.
- Values immediately below or above thresholds.
- Missing, null, empty, or malformed fields.
- Duplicate or conflicting data.
- Long strings, special characters, Unicode, and untrusted inputs.
- Legacy states or data created by previous versions.

Testing every possible value is unnecessary. Prove the team chose cases based on rules and risk without omitting data domains that alter outcomes.

### Checking Condition Combinations

Many defects occur only when conditions combine—for instance, admin role + suspended tenant + old session; or payment timeout + late webhook + user retry.

Pairwise or combinatorial techniques can reduce case counts, yet examine conditions with special interactions. Pairwise does not guarantee catching defects requiring three or more conditions. For high risk, add targeted combinations grounded in architecture and incident history.

### Checking Supported Platforms and Configurations

Platform matrices may span browsers, OS versions, devices, resolutions, networks, geographies, or deployment configs. Review:

- Does every supported platform have corresponding evidence?
- Are any platform groups tested solely on emulators?
- Are older supported versions tested?
- Are there differences in cookies, storage, fonts, time zones, or device permissions?
- Do constrained devices or networks disrupt journeys?

When using sampling strategies, document selection rationales and unverified differences. Never claim support for a platform merely because the app opened on it.

## 7. Reviewing Non-Functional and Operational Coverage

### Performance and Scalability

Compare load requirements against evidence:

- Normal, peak, and spike traffic.
- p50, p95, p99 latencies and timeout rates.
- Concurrent users and transaction rates.
- Queue processing times and message ages.
- CPU, memory, connection, and I/O resources.
- Behavior when a dependency slows down or rate-limits.
- Scaling capacity and time to provision capacity.

A small load test does not prove the system handles high-load targets. If production load cannot be simulated, state tested scope and plans for supplementary verification.

### Security and Privacy

Review gaps related to:

- Authentication, authorization, and tenant isolation.
- Secrets, tokens, and key management.
- Data encryption in transit and at rest.
- Untrusted input handling.
- Data exposure in logs, traces, caches, or queues.
- Access controls for backups and test environments.
- Data retention and deletion lifecycles.
- Dependency and third-party component checks.

Do not accept a severe gap just because overall coverage is high. Security, privacy, or legal obligations must escalate to qualified specialists and authorities per process.

### Fault Tolerance, Recovery, and Availability

Cross-check evidence for:

- Application, database, or broker failover.
- Backups and restores with data verification.
- Measured RTO/RPO during drills.
- Retries, idempotency, circuit breakers, and degraded modes.
- Worker, queue, and outbox recovery.
- State reconciliation after disruptions.
- Synthetic monitoring and user-meaningful journeys.
- Alerts, runbooks, and on-call responsibilities.

A written DR plan document is not proof the organization can execute it. Drills or suitable practical verification are needed.

### Accessibility, Compatibility, and Usability

For products with user interfaces, examine:

- Keyboard navigation and assistive technologies.
- Perceivable labels, error messages, and states.
- Contrast, zoom, and layout suitability.
- Behavior across supported browsers and devices.
- Language, date/time, and currency formatting.
- Target users' ability to complete tasks.

Automated checks catch some issues yet do not replace manual evaluation and testing with representative users where needed.

## 8. Classifying Root Causes of Gaps

### Design Gaps

The team has not identified objectives, risks, or conditions requiring verification. For instance, a test plan describes only happy paths and omits cancellation states.

How to handle: revisit requirements, journeys, and risks; add validation questions, criteria, and test methods.

### Execution Gaps

Scenarios exist yet did not run, ran on the wrong version, or were skipped due to time constraints. For example, integration tests were disabled due to environment instability.

How to handle: define rerun conditions, fix environments, schedule runs, and note risks while evidence is absent. Never treat skipped tests as passed.

### Environment or Dependency Gaps

The team lacks sandboxes, permissions, data, or representative components. For example, an external provider offers no test environment for a specific flow.

How to handle: options include contract tests, simulators, test doubles, vendor confirmations, controlled experiments, or post-release verification plans. State clearly which behaviors remain unverified.

### Observability Gaps

Journeys can run yet lack oracles or signals sufficient to confirm final state. For example, an API returns accepted without a way to tell whether the worker finished.

How to handle: add business states, correlation IDs, metrics, logs, traces, or approved inspection interfaces.

### Data or Combination Gaps

Data is unrepresentative, lacks boundary values, or cannot establish required states. For instance, lacking accounts with expired permissions or datasets large enough to test pagination.

How to handle: build synthetic fixtures, data-seeding tools, anonymized datasets, or risk-based combination strategies.

### Change and Staleness Gaps

Evidence no longer matches current versions, contracts, or configs. For example, an API changed while contract tests remained un-updated.

How to handle: run change impact analysis, update traceability, re-run affected tests, and store fresh results.

### Resource or Time Gaps

The team could not test all cases within the release window. This calls for transparency, yet does not by itself justify accepting a gap.

How to handle: prioritize by risk, consider compensating controls, shift release timing if needed, or obtain risk-acceptance decisions from proper authority.

## 9. Deciding Whether to Fill, Exclude, or Accept a Gap

### Filling Gaps

Additional testing or evidence is required when:

- Critical objectives lack verification.
- High risks lack verified controls.
- A branch could cause data loss, data exposure, or wrong side effects.
- Current evidence does not represent the version or environment.
- A recent incident shows prior assumptions were false.
- Mandatory criteria remain unverified.

Actions include adding test cases, contract tests, user testing, static analysis, recovery drills, security checks, or improved observability.

### Justified Exclusion

An item can be marked not applicable when it falls outside supported scope or is irrelevant to the architecture and journeys under assessment. For instance, testing on an unsupported OS sits outside the release matrix.

Exclusion decisions must record:

- Excluded item or condition.
- Scope and supporting assumptions.
- Source confirming supported scope.
- Impact if assumptions change.
- Confirmer.

Never use the "not applicable" label to mask missing environments or lack of testing time.

### Conditional Gap Acceptance

Acceptance may be considered when the team understands residual risk, has suitable compensating controls, and an authorized owner agrees. For instance, an infrequently used browser variant may lack testing across every config while having evidence on representative configs, post-release monitoring, and rollback options.

Acceptance requires concrete conditions. Avoid saying "low risk" without stating rationale, scope, and owner.

### When Not to Accept

A gap must not be accepted merely to hold a release date. Specifically, when severe risks exist around safety, security, privacy, financial data, or mandatory obligations, escalate to domain specialists and policy authorities. Workers or test executors do not unilaterally waive requirements under another authority.

If consequences cannot be assessed or reliable evidence is missing, the accurate status is insufficient evidence. Clarify before deciding.

## 10. Recording Gap-Acceptance Decisions

### Minimum Content of a Record

A gap-acceptance record should contain:

| Field | Content to record |
|---|---|
| ID and description | Specific gap, objective, and untested condition |
| Scope | Related version, environment, users, journeys, and platforms |
| Reason | Why evidence is missing or why it cannot yet be filled |
| Residual risk | Cause, likelihood, impact, and uncertainty |
| Existing evidence | What has been tested and limits of results |
| Compensating controls | Monitoring, feature limits, fallbacks, manual review, or rollback |
| Owner | Person responsible for tracking and resolving |
| Approver | Person with acceptance authority per policy |
| Expiration | Expiration date or milestone requiring re-evaluation |
| Reopen triggers | Events forcing the decision to be reopened |
| Closure plan | Actions needed to fill the gap |

Never let an acceptance decision linger indefinitely without a review date. If conditions shift, re-evaluate the old decision.

### Distinguishing Risk Acceptance from Verified Coverage

Accepting a gap does not turn an untested area into a tested one. Reports must keep statuses clear, such as "untested – accepted until date … per decision …". This helps readers recognize the product still carries residual risk.

Do not count accepted gaps in the coverage numerator as passing tests. Report percentages of tested items and counts of accepted gaps separately.

### Sample Record

~~~yaml
gap_id: GAP-017
item: "Verify journey on legacy browser version"
scope: "Release 2.4, browser configurations listed in support matrix"
status: "ACCEPTED_WITH_CONDITIONS"
reason: "Automated environment for this version is unavailable in the release window"
residual_risk: "Some rendering or interaction defects may go undetected"
existing_evidence:
  - "Tested on current browser version"
  - "Reviewed API and CSS compatibility"
compensating_controls:
  - "Monitor UI errors post-release"
  - "Feature can be disabled via feature flag"
owner: "Experience owner"
approver: "Release authority"
review_by: "Agreed review milestone"
reopen_when:
  - "Error rate on this platform exceeds threshold"
  - "Major UI or library changes occur"
closure_plan: "Provision environment and re-run compatibility suite"
~~~

This is an illustrative structure. Use your organization's real fields, statuses, and approval workflows; never copy sample role names or dates as actual data.

## 11. Prioritizing Gaps to Address

### Using Risk Level and Uncertainty

Prioritize remediation based on:

- Impact if a failure occurs.
- Likelihood of occurrence or exposure frequency.
- Detectability before users are affected.
- Difficulty of recovery or cost of late fixes.
- Number of affected users, tenants, or journeys.
- Reliability of current evidence.
- Proximity of release milestones or related changes.

A very high-impact gap with scarce data still requires priority review. Never lower priority merely because likelihood remains unproven.

### Illustrative Priority Matrix

| Level | Characteristics | Action |
|---|---|---|
| Very high | Can cause severe consequences; lacks evidence or suitable controls | Add evidence or remediate before release decision; escalate when needed |
| High | Impacts critical journeys or carries high uncertainty | Assign owner, deadline, and verify before defined milestone |
| Medium | Limited impact, workarounds and observable controls exist | Plan remediation or conditionally accept |
| Low | Minor consequences, narrow scope, easy detection/recovery | Monitor, sample, or address cyclically |

Levels should be calibrated to product risk appetite and obligations. Override rules still apply to safety, security, and compliance domains.

### Considering Cost and Value of Additional Evidence

Not every gap demands a new E2E test. Pick reliable evidence-generation methods at sensible cost:

- Requirement reviews resolve ambiguity before writing tests.
- Contract tests verify compatibility between two services.
- Unit tests cover many boundary values with low runtime.
- Integration tests verify real databases or brokers.
- E2E tests confirm core journeys.
- User testing assesses clarity and task completion.
- Post-release monitoring supplies evidence under real usage conditions.

If a method only adds more of the same evidence already on hand, consider investing in the missing perspective.

## 12. Tracking Gaps Throughout the Lifecycle

### Reviewing Upon Change

Every change can invalidate part of existing coverage. When requirements, code, schemas, permissions, dependencies, or configurations change, determine:

- Which objectives and risks are affected?
- Which scenarios need editing or re-running?
- Which old evidence remains valid?
- Are there new branches, platforms, or side effects?
- Did new gaps emerge?
- Do prior acceptance decisions still hold?

Change impact reviews avoid needlessly re-running entire suites while preventing missed affected areas.

### Reviewing After Incidents

Operational incidents provide key insight into gaps. After an incident, ask:

- Why did pre-release testing miss it?
- Were scenarios missing or simply unrun?
- Did oracles check the wrong source or state?
- Did environments differ from production in critical ways?
- Did missing alerts or logs prolong the incident?
- Was an assumption about providers or users wrong?
- What new evidence is needed and who maintains it?

Not every incident is predictable via test cases. The aim is updating strategy from actionable lessons rather than turning every incident into piles of duplicate tests.

### Managing Lifespan of Accepted Gaps

Accepted gaps need review against deadlines and triggers. A decision may expire when:

- Acceptance date passes.
- A new version releases.
- User scope or load changes.
- Related incidents or complaints arise.
- Test environments or tools become ready.
- Compensating controls cease functioning.

Upon expiration, close the gap with fresh evidence or obtain a new decision. Never auto-renew simply because no one addressed it.

## 13. Example: Reviewing Gaps in a Subscription Payment Journey

Suppose a SaaS product lets admins choose a plan, pay via a provider, activate a subscription, and invite members. The team has unit tests for pricing formulas, API tests for transaction creation, and one E2E test for successful payment.

### Missing Areas Uncovered

| Area | Current evidence | Gap |
|---|---|---|
| Pricing and tax | Unit tests for standard cases | Currency and boundary values untested |
| Payment permissions | E2E uses admin account | Standard members being denied is untested |
| Callbacks | API test for success response | Bad signatures and duplicate callbacks untested |
| Timeouts | None | Unknown behavior if provider processed yet response lost |
| Subscription activation | E2E checks UI | Subscription and transaction state not reconciled against authoritative source |
| Confirmation email | Logs show job created | Recipient and send count unverified |
| Recovery | Operational runbook exists | Handling transactions with uncertain outcomes unpracticed |

### Remediation Decisions

- Add boundary tests for prices, taxes, and currencies.
- Add authorization tests at API and E2E for roles lacking payment permission.
- Add contract/integration tests for callback signatures, duplicates, and late events.
- Create timeout scenarios post-provider processing to verify idempotency and reconciliation.
- Reconcile transactions, subscriptions, invoices, and audit logs after the journey.
- Use an email sink or sandbox to verify exact recipients and send counts.
- Drill workflows for handling transactions with indeterminate outcomes.

If a provider environment does not yet support a specific error type, the team can use test doubles to verify consumer logic while documenting that real provider behavior remains unverified. That gap can only be accepted by authorized decision, paired with controls and a supplementary verification plan.

## 14. Reporting Coverage Status

### Multi-Perspective Reporting

A helpful report separates groups rather than giving a single percentage:

| Perspective | Total items in scope | Passing evidence | Insufficient evidence | Failed | Conditionally accepted |
|---|---:|---:|---:|---:|---:|
| Requirements | Per baseline | Per results | Per results | Per results | Per decisions |
| Prioritized risks | Per register | Per results | Per results | Per results | Per decisions |
| Journeys | Per map | Per results | Per results | Per results | Per decisions |
| Platforms | Per support matrix | Per results | Per results | Per results | Per decisions |
| Non-functional | Per criteria | Per results | Per results | Per results | Per decisions |

Do not fill in numbers without data. Reports must state timestamp, version, environment, calculation methods, and limitations.

### Do Not Use Total Rates to Mask Critical Risks

A product can reach 98% coverage while the remaining 2% covers tenant isolation or payment recovery. A high total rate does not make those risks acceptable.

Highlight:

- Gaps with severe impact.
- Mandatory items lacking evidence.
- Critical skipped or flaky tests.
- Evidence gathered only in simulated environments.
- Acceptance decisions nearing expiration.
- Gaps without owners or closure plans.

### Explicitly State What Is Unknown

Reports should distinguish verified data from assumptions. For instance, "tested single-instance failover in staging" does not equal "proved regional-outage recovery." Clarifying test scope helps decision-makers grasp real assurance levels.

## 15. Common Mistakes

- **Looking only at code coverage percentages:** ignoring requirements, risks, journeys, and operations.
- **Counting test case existence as covered:** failing to prove tests ran or had right oracles.
- **Marking skipped tests as passed:** hiding real gaps.
- **Merging not applicable with untested:** skewing denominators and conclusions.
- **Using aggregate rates to hide high risks:** critical gaps still require separate decisions.
- **Accepting due to time pressure:** lacking risk analysis, compensating controls, or approvers.
- **Omitting acceptance expiration dates:** allowing gaps to persist indefinitely.
- **Failing to re-check old evidence:** applying results from old versions to new versions.
- **Testing only happy paths:** missing permissions, timeouts, boundary data, and side effects.
- **Ignoring authoritative data sources:** UI may look temporarily right while business state is wrong.
- **Omitting owners:** logging gaps without anyone resolving them.
- **Adding duplicate tests:** raising costs without improving missing perspectives.
- **Concluding beyond evidence:** presenting simulations or bounded tests as comprehensive verification.

## 16. Outputs Required Before Closing a Coverage Review

An adequate review should produce:

1. **Scope baseline:** version, environment, requirements, journeys, risks, and platforms evaluated.
2. **Traceability matrix:** linking objectives to scenarios, results, and evidence.
3. **Gap list:** description, type, root cause, risk level, and impact scope.
4. **Status classification:** not designed, not run, blocked, failed, not applicable, or accepted.
5. **Priority assessment:** impact, likelihood, uncertainty, and remediation cost.
6. **Remediation plan:** scenarios or evidence to add, owners, and deadlines.
7. **Acceptance records:** rationale, residual risk, compensating controls, approver, and expiration date.
8. **Coverage report:** outcomes per perspective and calculation methods.
9. **Re-review plan:** release milestones, changes, incidents, and trigger conditions.
10. **Conclusion limits:** what was tested, what was simulated, and what remains unproven.

Before closing, verify:

- Are coverage scope and denominators clear?
- Does each critical item have current, traceable evidence?
- Are prioritized risks tested for actual causes and consequences?
- Do journeys, roles, data, platforms, and side effects have significant gaps?
- Are skipped, flaky, or blocked tests properly classified?
- Do not-applicable items have justification and confirmers?
- Does every accepted gap have an owner, compensating controls, expiration, and approver?
- Are severe risks escalated to the right authority?
- Does the report disclose limits and unproven areas?
- Is there a plan to update upon changes or new incidents?

Reviewing uncovered areas exposes evidence limits before decisions are made. Gaps must be filled when risk demands it; if accepted, decisions must be transparent, time-bound, and owned. Maintain this discipline across every change, release, and incident so validation strategy continues reflecting the product being built and used.
