# Prioritizing Requirements in the Security Requirements Lifecycle

## 1. Lesson Objectives

A list of security requirements only becomes an execution plan when the team knows which requirements must be done first, which must be met before enabling a feature, and which can be handled later within an agreed timeframe.

**Requirement prioritization** is the process of selecting the order and target milestones for fulfilling requirements based on risk, release scope, applicable obligations, technical dependencies, and delivery capacity. Results must include rationale, an accountable owner, and conditions for re-evaluation.

In the Security Requirements module, prioritization connects security objectives and threat models with concrete requirements for authentication, authorization, data, logging, and recovery. It is not merely sorting tasks labeled "security."

After completing this lesson, you can:

- Distinguish priority level, risk severity, release-gate criteria, and implementation status.
- Select requirements to address first based on threat scenarios and residual risk.
- Handle obligations, dependencies, and uncertainties before using scores for ordering.
- Build a plan that includes implementation, testing, and evidence for selected requirements.
- Record deferral decisions, exceptions, and events that trigger reprioritization.

Requirement IDs, priority labels, effort budgets, and numeric thresholds in this lesson are internal examples for learning decision-making. They are not universal mandatory levels for every organization.

## 2. What Questions Does Requirement Prioritization Answer?

A sound prioritization decision answers:

1. Which assets and business flows are at risk?
2. Which risk does this requirement reduce, and where in the architecture?
3. When must the requirement be met for the planned scope to be allowed to operate?
4. Are there dependencies that must be completed first?
5. How much effort is needed for both implementation and verification?
6. If not done yet, who owns the decision and when must it be reviewed again?

For example, "add MFA for admin accounts" lacks enough context to decide ordering. You need to know whether the admin interface is exposed externally, whether fallback login paths exist, what actions those accounts can take, and which existing controls have been verified.

An unlaunched feature may allow the team to exclude it from the release to reduce risk scope. For an admin path actively being exploited, the required action may be immediate isolation or locking access before completing long-term requirements.

### 2.1. Four Attributes to Keep Separate

| Attribute | Meaning | Example |
| --- | --- | --- |
| Risk severity | Consequence and likelihood in a defined scenario | Users can export another tenant's data via a public API. |
| Priority level | Order and timing to address within current context | Place tenant isolation requirement into immediate pre-API-launch group. |
| Release gate | Criteria required before a scope may deploy or enable | Do not enable data export while permission checks remain unverified. |
| Implementation status | Where the requirement sits in the workflow | Specified, in progress, awaiting test, or verified passing. |

A high-priority requirement may still be unimplemented. An implemented requirement may still fail test criteria. Do not use a single "High/Medium/Low" column to stand in for all four attributes.

Priority can change when scope or risk changes. That does not automatically weaken applicable protection obligations.

## 3. Minimum Inputs Before Prioritizing

### 3.1. Requirements Must Be Clear Enough to Compare

The two statements "improve logging" and "secure API" are not two units of work that can be reliably estimated or compared.

Phrase them as concrete behaviors:

> Profile APIs must check permissions by subject, action, tenant, and target resource. Denied cross-tenant requests must return no data or cause state changes.

Or:

> Audit events for data export operations must record subject, tenant, export scope, outcome, and correlation ID; do not record access tokens or full profile contents.

If a requirement is still too broad, split it into independently verifiable parts. Splitting must retain all components required to meet the protection objective.

### 3.2. Data Needed for Each Requirement

| Information Group | Content to Record |
| --- | --- |
| Scope | Related services, endpoints, background jobs, data types, and environments. |
| Basis | Security goal, threat scenario, baseline control, or confirmed obligation. |
| Risk | Affected assets, actor, attack path, preconditions, and consequences. |
| Current state | Existing controls, effectiveness evidence, and gaps. |
| Target milestone | Before release, before adding data, or before a confirmed deadline. |
| Dependencies | Related requirements, platform components, architecture decisions, and suppliers. |
| Estimates | Effort for implementation, integration, testing, evidence gathering, and wait times. |
| Uncertainty | Unknowns, confidence level, and activities needed to verify. |
| Accountability | Requirement owner, implementing team, and residual risk decision-maker. |

Do not wait for every detail before starting. However, surface unknowns visibly rather than assuming they do not affect priority.

## 4. Check Mandatory Conditions Before Scoring

A scorecard can aid comparison, but must not let gains in other criteria offset an unmet release gate.

Use a two-tier approach:

1. **Identify constraints and mandatory gates:** which requirements are compulsory for the target scope, timeline, and current risk decisions.
2. **Order discretionary items:** compare risk reduction, dependencies, effort, and execution opportunities among the remaining set.

### 4.1. Conditions That Can Force Early Execution

- Signs of active exploitation or a confirmed attack path on live assets.
- Risk exceeds the organization's accepted threshold for the upcoming release scope.
- The requirement is a prerequisite for a new feature holding sensitive data or privileges.
- An applicability deadline exists from an obligation source confirmed by the responsible person.
- One requirement is a prerequisite for another critical control to be effective.
- Delaying a decision locks the system into a hard-to-change design, such as a data model lacking tenant boundaries.

Do not conclude an obligation exists from a mere "compliance" label. Records must cite the source, scope, effective date, and who confirmed the interpretation.

### 4.2. If Capacity Is Insufficient

Change the plan explicitly:

- Reduce or exclude unprotected feature scope.
- Delay the release milestone or add capacity.
- Deploy temporary measures evaluated for effectiveness and limitations.
- Request a time-bound exception if policy and obligation sources allow.

Not every constraint can be waived internally. The risk acceptor must hold proper authority; labeling something low priority creates no right to bypass an applicable obligation.

## 5. Assessing Risk to Know Which Requirements Deliver Protection Value

### 5.1. Write Scenarios Instead of Just Naming Threats

"Data leakage" is too broad to compare. A better scenario:

> A valid user of tenant A changes the profile ID in the data-read API to access tenant B's profile, because the service checks login state without checking resource permissions.

From this, identify:

- **Asset:** private customer profiles.
- **Actor and reachability:** user holding an account and able to reach the API.
- **Weakness:** missing permission check at resource access.
- **Consequence:** cross-tenant data exposure.
- **Requirement to prioritize:** permission checks across all read, edit, delete, and export paths in scope.
- **Required evidence:** cross-tenant tests plus review of access paths and background jobs.

A requirement to "add failed-login alerts" might be helpful, but does not directly address this scenario since the actor authenticated legitimately.

### 5.2. Consider Residual Risk Based on Existing Controls

When comparing, distinguish:

- Risk without considering controls.
- Current risk given active controls backed by appropriate evidence.
- Expected risk after the requirement is implemented and verified.

Do not treat a plan to "turn on MFA" as an existing control. Do not treat having backups as proof of meeting recovery targets.

A requirement may be deferred if existing controls already reduce risk to an acceptable level within a defined scope and timeframe. This decision must rest on evidence, not merely technology names.

### 5.3. Dimensions to Consider Together

| Dimension | Practical Question |
| --- | --- |
| Impact | Who and how severely will loss of confidentiality, integrity, or availability affect? |
| Likelihood | Can the actor reach it, what preconditions apply, and how far is the exploit path proven? |
| Exposure | Is the flow public, controlled internal-only, or not yet enabled? |
| Blast radius | One resource, one tenant, or multiple services and customers? |
| Exposure window | What duration arises if deferred? |
| Risk reduction | Which scenario does the requirement prevent, detect, or help recover? |
| Confidence | Is the conclusion based on tests, operational observation, or an unchecked assumption? |

Do not multiply labels like "High = 3" and "Medium = 2" and treat the product as exact probability or loss. Qualitative levels align comparison; they still require scenarios and evidence to explain.

### 5.4. Handling High-Impact Uncertainty

Suppose it is unknown whether the export worker re-checks permissions. Lack of evidence does not mean low risk.

Prioritize a short spike/investigation: trace the job's path and test revoking permissions before the worker executes. Results clarify remediation scope and whether the feature may open.

Completing the investigation only means unknowns were reduced. If missing controls are found, the protection requirement remains unmet.

## 6. Dependencies and Architecture Affect Ordering

A requirement yielding major risk reduction may depend on less-visible foundational work.

Example:

```text
Tenant ID from verified context
                  |
                  v
Permission policy for subject - action - resource
                  |
           +------+------+
           |             |
           v             v
      Direct API   Background worker
           |             |
           +------+------+
                  |
                  v
   Cross-tenant and permission-change tests
```

If the team prioritizes easy-to-fix endpoints before agreeing on a trusted tenant source, components may interpret it differently and leave bypass paths.

Separate two types of decisions:

- **Importance of protection outcome:** why the requirement must be met.
- **Execution order:** what must be built first so that outcome is achievable.

Foundational work done early due to dependencies does not necessarily carry the same risk level as every downstream requirement. Records should track dependency links rather than inflating priority labels across the entire backlog.

### 6.1. Splitting Work into Independently Verifiable Slices

A broad requirement can be split by flow or asset, provided what goes live is fully protected.

For example, launch profile reading first with verified permission checks, while keeping data export disabled. That is controlled scope reduction.

Conversely, checking permissions only in the UI while leaving an unprotected API open does not form an independently complete slice. Callers can bypass the UI.

### 6.2. Prioritizing Hard-to-Change Decisions

Some decisions should be settled early even before features are complete:

- Tenant boundaries in the data model.
- Identity sources and mapping to business permissions.
- Trust boundaries across services.
- Policy enforcement points.
- Key and backup protection mechanisms.
- Event logging structure to investigate operations spanning multiple components.

Left until the end, the team may have to rework many components at once. Still, "architectural impact" must be proven with concrete dependencies and impacts, not used as a blanket excuse to mark everything urgent.

## 7. Prioritization Methods and Limits of Use

### 7.1. MoSCoW for a Specific Milestone or Scope

MoSCoW helps discuss commitments for a single release:

| Group | Interpretation in Security Examples |
| --- | --- |
| Must have | The planned release scope cannot be approved without this requirement. |
| Should have | High value, but can be addressed later if residual risk is explicitly decided. |
| Could have | Useful when capacity remains without delaying required items. |
| Won't have this time | Deliberately excluded from current milestone; record scope, rationale, and review date. |

"Must" only has meaning alongside scope and milestone. "Every security requirement is Must" fails to aid planning; "only easy items are Must" ignores risk.

A requirement may sit outside the current release because its related feature was cut from scope. That does not mean the requirement is permanently deleted or can be skipped when the feature reopens.

### 7.2. Decision Matrix with Clear Criteria

For requirements not bound to immediate completion, compare criteria such as:

- Risk reduction for the stated scenario.
- Sensitivity to timing or scope changes.
- Ability to unblock other requirements.
- Cost and effort to reach a verified outcome.
- Certainty of the assessment.

If using weights or total scores, agree upfront on level meanings, record scoring reasons, and check whether changing assumptions flips the order.

A high total score cannot carry a requirement past an unmet release gate. Scores are also not an objective measure of a system's "percent security."

### 7.3. Prioritizing Risk Reduction per Unit of Effort

Benefit-to-effort ratios help choose among options that equally meet constraints. For instance, an existing configuration might close a dangerous path faster than building a new mechanism.

However, this comparison can bias toward small, easy wins and starve foundational changes. Do not use ratios to let a string of minor improvements jump ahead of a high-effort mandatory control.

Effort must include design, implementation, integration, negative testing, error handling, and evidence. "One line of config" does not mean "no verification needed."

## 8. Prioritization Process in a Planning Cycle

### Step 1: Lock Scope and Decision Milestone

State clearly which release, user groups, and data types are being prioritized. Distinguish deploying code from enabling features: code deployed to an environment with a feature disabled still needs verified access-blocking mechanisms.

### Step 2: Standardize Requirements and Acceptance Criteria

Each requirement needs an ID, target behavior, scope, and verification method. If too broad or stating only a vague solution, clarify before estimating.

For example, replace "add better logs" with "log events for permission changes, including actor, resource, outcome, and correlation ID; exclude auth secrets."

### Step 3: Identify Risks and Mandatory Gates

Link each requirement to threat scenarios, baseline controls, or confirmed obligations. Mark which requirements gate the planned scope without letting total scores obscure those constraints.

### Step 4: Review Dependencies and Handling Options

Identify shared components, suppliers, data changes, and prerequisites. For high-effort requirements, consider scope reduction or an alternative design that meets the same protection goal.

### Step 5: Estimate Both Delivery and Verification

Clarify effort per team and wait times. One person-day does not equal one calendar day: waiting on environments, approvals, or another service's changes may add time.

Record estimate confidence. If major uncertainty remains, run a time-boxed spike instead of committing to false precision.

### Step 6: Order Work and Check Feasibility

Place urgent actions and mandatory gates into the plan first. Order remaining items per agreed criteria. Check total capacity and dependency paths to see if the planned milestone is realistic.

### Step 7: Record Decisions and Deferred Items

For each deferred item, record reason, residual risk, existing controls, review milestone, and decision-maker. If an exception is needed, use the proper exception process rather than leaving a comment in the backlog.

### Step 8: Track via Verification Results

Once implemented, verify against acceptance criteria. If tests fail or new access paths appear, update the plan and release decision. Do not treat "merged" status as proof a requirement is met.

## 9. Example: 10-Person-Day Budget for a Release

### 9.1. Context and Assumptions

A multi-tenant service is preparing to open to customers. Planned scope covers profile APIs, an admin tool, and a worker-based data export feature.

Assumptions confirmed by the team in this illustrative scenario:

- Basic authentication exists, but tenant permission checks do not yet cover all access paths.
- Data export is a new feature, not yet exposed to users.
- Backup infrastructure exists, but service recovery drill evidence is lacking.
- Periodic access reviews are currently performed manually via a verified process; automation is an enhancement.
- Internal release policy marks REQ-01 through REQ-05 as mandatory gates for their respective scopes.
- The team has 10 available person-days in the cycle; do not assume person-days equal calendar days.

### 9.2. Backlog and Initial Decisions

| ID | Security Requirement | Main Basis | Illustrative Effort | Decision for Planned Scope |
| --- | --- | --- | --- | --- |
| REQ-01 | Profile APIs check permissions by subject, action, tenant, and resource | Prevent cross-tenant access | 3 person-days | Must pass before opening API. |
| REQ-02 | Export worker and download path check current permission policy | Prevent unauthorized export or download | 3 person-days | Must pass before enabling export; depends on REQ-01's permission mechanism. |
| REQ-03 | Do not log tokens or auth secrets across defined logging paths | Avoid credential leakage via logs | 1 person-day | Must pass before opening service. |
| REQ-04 | Admin paths require MFA, including fallback paths in scope | Limit admin privilege takeover | 2 person-days | Must pass before allowing admin access. |
| REQ-05 | Service recovers within agreed RPO, RTO with evidence | Limit data loss and outage | 2 person-days | Must pass before accepting customer data. |
| REQ-06 | Detect and alert on failed login patterns per approved rules | Improve auth attack detection | 2 person-days | Schedule after meeting current gates; review if threat level shifts. |
| REQ-07 | Partially automate periodic permission reviews | Reduce manual delay and errors | 3 person-days | Can defer while manual process meets needs with evidence. |
| REQ-08 | Add audit event summary screen | Speed up investigation lookups | 2 person-days | Can defer while evidence remains queryable per current requirements. |

Each estimate includes implementation and its own testing. These items exclude overall release integration verification.

The sum of REQ-01 through REQ-05 is:

```text
3 + 3 + 1 + 2 + 2 = 11 person-days
```

The team cannot commit to the full scope with only 10 person-days, even before counting joint verification. Picking the four cheapest items fails to solve the problem if APIs and features lacking controls still open.

### 9.3. Scope Reduction Option to Consider

The team decides not to release the data export feature this cycle:

- Keep REQ-01, REQ-03, REQ-04, and REQ-05: 8 person-days total.
- Reserve the remaining 2 person-days for joint integration verification, verifying export feature exclusion, and addressing issues within capacity.
- Keep REQ-02 in the backlog, gated as mandatory before export is enabled.
- Schedule review of REQ-06 through REQ-08 based on risk and next cycle's capacity.

Excluding export must be enforced server-side and across related runtime paths. Verify that jobs cannot be created via direct API calls, no worker schedule generates files, and no download path remains open contrary to chosen scope.

Hiding the UI button alone is insufficient. Without proving the feature is excluded from active scope, REQ-02 remains an unmet gate for that release.

REQ-02 is neither "done" nor deleted. Its applicability milestone ties to enabling the feature; any scope change must trigger re-evaluation before granting user access.

### 9.4. Sequencing Earlier and Later Work

A possible order:

1. Tackle REQ-01 early because it establishes the permission mechanism affecting many paths.
2. Execute REQ-03 and REQ-04 in parallel if staffing, components, and environments permit.
3. Prepare and run the REQ-05 drill; if it fails, replan remediation.
4. Perform integration verification, verify scope boundaries, and review evidence before the release decision.

This sequence rests on stated assumptions, not a universal template for every project. If an admin account is actively being exploited, containment actions take immediate precedence over the order above.

If the recovery drill fails and fix estimates exceed budget, the team must update scope or release dates. Do not keep old commitments by downgrading REQ-05 to a lower priority.

## 10. Turning Prioritized Requirements into Acceptable Work

Prioritization only pays off if selected items reach protective outcomes. A record for REQ-01 could read:

```yaml
requirement_id: REQ-01
title: Tenant isolation for profile access permissions
release_scope: Customer profile APIs
risk_refs:
  - RISK-TENANT-01
priority: P1
blocks_release: true
priority_reason: Prevent users from reading or modifying another tenant's profiles
owner: Profile service team
dependencies:
  - Verified identity and tenant source
acceptance_criteria:
  - Allow operations only when subject holds permission for action and resource
  - Deny when insufficient facts exist to decide permission
  - Return no data or cause unauthorized changes when denied
verification:
  - Test user in right tenant with permission
  - Cross-tenant test
  - Same-tenant test lacking action permission
  - Review all API access paths in scope
estimate:
  effort: 3 person-days
  includes: Implementation and requirement-specific tests
  confidence: Medium
review_trigger:
  - Adding endpoints or changing permission model
  - Discovering an uncovered access path
```

Here, P1 is the team's internal label for a requirement that must pass before the relevant release milestone. Organizations may use different label schemes, but must define them clearly so the same label never carries conflicting meanings across teams.

### 10.1. Acceptance Criteria Must Cover Adverse Cases

For common requirement domains:

| Requirement Domain | Typical Acceptance Evidence |
| --- | --- |
| Authentication | Valid identities handled properly; tampered, expired, or mis-targeted tokens denied per design. |
| Authorization | Authorized subjects perform action; cross-tenant, under-privileged, or alternate-path access blocked. |
| Data protection | In-scope transit hops and storage locations configured properly; unauthorized access attempts cannot read protected data. |
| Logging | Required events emitted and queryable; free of secrets; log read, modify, and delete rights controlled. |
| Recovery | Recovery drill achieves business state and agreed targets; evidence reflects real data and timings. |

These examples must be made concrete per architecture. Do not take one passing test case as proof all access paths are protected.

### 10.2. Requirement Completion Conditions

Teams must agree on at least:

- Specification and acceptance criteria are clear enough.
- Implementation covers committed scope.
- Relevant tests and reviews pass.
- Evidence ties to the proper version and environment.
- Remaining gaps or limits have explicit handling decisions.

If work only finished an investigation or built a test config, record that exact outcome. Do not close a protection requirement simply because one sub-task finished.

## 11. Recording Deferrals and Risk Acceptance

Prioritization cannot eliminate trade-offs. It must make trade-offs transparent and accountable.

### 11.1. Distinguishing Three Handling Approaches

| Approach | Meaning | Conditions to Record |
| --- | --- | --- |
| Schedule for later milestone | Requirement not yet needed at current milestone per assessed scope and risk | Current risk, existing controls, review milestone, and re-evaluation triggers. |
| Exclude feature from scope | Risk-bearing flow is not yet permitted to operate | Scope-restriction evidence and conditions required before reopening. |
| Time-bound exception | Operates while an applicable requirement is not yet fully met | Basis for exception, residual risk, compensating measures, authority, and expiration date. |

These three are not interchangeable. In particular, an applicable but unmet requirement cannot be switched to "not applicable" merely due to lack of implementation capacity.

### 11.2. Decision Log Template

```text
Decision: DEC-PRIO-07
Scope: Initial release of profile service
Requirement: REQ-02
Action: Keep data export feature disabled
Reason: Current capacity insufficient to meet and verify full scope
Avoided risk: Worker or file download path bypassing permission checks
Condition: Job-creation API, worker, and download path not exposed
Evidence: Scope-restriction check results on the release build
Requirement owner: Profile service team
Scope approver: Authorized role per internal process
Review at: Next planning cycle and before any feature enablement
```

An exception additionally needs a concrete expiration date, handling plan upon expiration, temporary risk-mitigation measures, and a risk acceptor. Never auto-renew simply because work isn't finished.

If neither authority nor grounds exist to grant an exception, the team must choose another path such as halting affected flows, cutting scope, or delaying release.

## 12. Roles and Resolving Disagreements

Prioritizing security requirements is a shared decision with clear accountability:

| Role | Primary Contribution |
| --- | --- |
| Product owner or business rep | Clarifies value, scope, business impact, and timeline flexibility. |
| Security team | Analyzes threat scenarios, control effectiveness, and residual risk. |
| Architecture and development | Identifies enforcement points, dependencies, design options, and effort. |
| Testing | Clarifies verifiability, test coverage, and needed evidence. |
| Operations | Supplies current state, monitoring, recovery capability, and practical limits. |
| Risk decision authority | Approves or rejects residual risk within delegated bounds. |

Security should not unilaterally dictate all business trade-offs. Product also cannot waive protection gates simply via a new backlog order.

When disagreements arise, return to the same record:

1. Are both sides looking at the same scope and timeframe?
2. What evidence backs the risk scenario, and which assumptions remain unverified?
3. What do existing controls actually cover?
4. Is there a scope-reduction or redesign option that satisfies the goal?
5. Who holds decision authority if unmitigated risk remains?

If disagreement stems from missing facts, prioritize gathering those facts. If disagreement is about acceptable risk level, escalate to the proper authority rather than tweaking scores to mask differences.

## 13. When Must Priority Be Re-Evaluated?

Priority lists should be reviewed on planning cadences and upon significant events:

- Evidence of exploitation or a related incident emerges.
- An internal API is exposed externally.
- A feature begins processing more sensitive data or more tenants.
- Accounts or components receive new privileges.
- Shared controls change or no longer cover committed scope.
- Testing shows a protection mechanism is ineffective.
- Dependencies finish early, slip, or change design.
- Obligation sources, deadlines, or interpretations are updated by the owner.
- Exceptions near expiration or temporary measures lose effectiveness.

Each priority change should log rationale and new assumptions. Long logs are not needed for minor tweaks, but shifting a major requirement's milestone must be explainable.

For instance, REQ-06 on failed-login alerts may move up if the system starts facing automated attacks and lacks suitable detection. Re-evaluate the whole affected plan rather than slapping on an "urgent" tag while keeping all old commitments untouched.

## 14. Tracking Prioritization Effectiveness

Do not judge prioritization quality solely by count of closed requirements. Ten minor closed requirements may fail to address one cross-tenant access path.

Useful indicators include:

- Unmet high-risk requirements and how long they have been open.
- Release gates lacking suitable verification evidence.
- How often plans had to be reworked due to missed dependencies.
- Implemented requirements waiting on verification.
- Exceptions nearing expiration, expired, or repeatedly renewed.
- Requirements deferred across multiple cycles without re-assessment.
- New access paths or components not yet linked to protection requirements.

Read indicators alongside scope, versions, and risk levels. Do not deduce a percentage of security from the fraction of completed requirements.

Also review estimation accuracy: does the team routinely omit testing, integration, or wait times? The aim is making future decisions more realistic, not incentivizing tiny requirements just to boost closure counts.

## 15. Common Mistakes and Corrections

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Every requirement has top priority | Fails to distinguish order and mandatory gates | Lock scope, milestone, scenarios, and prioritization criteria. |
| Using scores as the sole decision | Crucial constraints get offset by other criteria | Check mandatory conditions before scoring discretionary items. |
| Picking only easy tasks | Foundational changes or major risks keep slipping | Track dependencies, gap age, and real risk reduction. |
| Relying purely on technical severity | Ignores exposure, data, existing controls, and timing | Write contextual scenarios for the system. |
| Estimating coding only | Plans lack time for verification | Include integration, adverse testing, and evidence. |
| Deferring without an owner | Gaps become indefinite backlog | Record decisions, owners, and review milestones. |
| Downgrading priority to hit release date | Unreduced risk gets hidden in reports | Change scope, capacity, milestone, or process proper exceptions. |
| Closing requirements on merge | Unclear if mechanism works in target environment | Confirm pass only with proper evidence. |
| Keeping priority static after major changes | Decisions rest on expired assumptions | Use trigger events for re-evaluation. |

## 16. Practice Exercise

You have 6 person-days for a development cycle. The live system has multi-tenant APIs, an admin UI, and automated backups.

The backlog contains:

| Item | Available Information | Rough Effort Estimate |
| --- | --- | --- |
| A | Reproducible report of reading another tenant's profile via an endpoint | 3 person-days |
| B | Want an audit summary screen; required events are currently queryable | 2 person-days |
| C | Unknown whether backups restore all data and configuration | 1 person-day spike and drill; fix effort unknown |
| D | Want to automate access reviews; current manual process has passing evidence | 3 person-days |
| E | Newly discovered fallback admin path bypasses required MFA mechanism | 2 person-days |

Perform the following:

1. Write risk scenarios for A, C, and E; identify what is certain vs. assumed.
2. State containment or access-restriction actions to consider rather than waiting for full fixes.
3. Distinguish remediation priority from execution order and dependencies needing verification.
4. Plan within the 6 person-days, specifying which estimates include testing and where buffer is lacking.
5. Record decisions for unselected items, with milestones and re-evaluation conditions.
6. Suppose the drill in C fails: update the plan and identify who must join the decision.

### Self-Assessment Hints

- A has evidence of unauthorized access on a live system, requiring containment and handling under appropriate incident procedures rather than just routine scheduling.
- E needs checks on scope, exposure, and whether the fallback path can be temporarily locked. Having MFA on the main admin path does not prove the fallback path is protected.
- C is a key uncertainty regarding recoverability. A one-day spike does not count as meeting the recovery requirement; findings may generate mandatory work.
- B and D may be considered for later under current assumptions, while retaining evidence of existing compliance and triggers for re-evaluation.
- The sum 3 + 1 + 2 = 6 only covers rough effort for A, C's spike, and E. It does not guarantee time for integration, emergent fixes, or meeting every requirement.
- If capacity cannot meet actual risk, reduce operational scope, add resources, or escalate decisions to the right authority.

## 17. Self-Check Questions

1. Why is high risk severity alone insufficient information to decide exact implementation order?
2. How does priority level differ from fulfillment status and release gates?
3. When should scoring be used, and when must constraints be checked first?
4. Why cannot planned roadmap controls be used to lower current risk ratings?
5. Under what conditions may a feature be excluded from scope instead of completing a requirement immediately?
6. When should an investigation spike run early, and why does it not replace a protection requirement?
7. Does a prerequisite requirement built early necessarily carry the same risk level as downstream requirements?
8. How should a deferral record differ from an exception record?
9. Which changes must trigger priority re-evaluation?
10. What evidence is required before concluding a prioritized requirement is met?
