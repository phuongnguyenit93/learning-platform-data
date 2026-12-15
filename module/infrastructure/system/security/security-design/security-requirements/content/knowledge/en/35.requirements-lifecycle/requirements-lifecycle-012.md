# Assessing Residual Risk in the Security Requirements Lifecycle

## 1. What Is Residual Risk?

**Residual risk** is the risk remaining after accounting for the effect of treatments and controls within a defined scope. A system with authentication, authorization, encryption, audit, and backups can still be abused, disrupted, or lose data due to control limitations, misconfigurations, missed access paths, or invalid assumptions.

Assessing residual risk must answer four questions:

1. Which harmful scenarios can still happen?
2. Which controls are actually operating, with what evidence and limitations?
3. Do remaining likelihood and impact fit acceptance criteria?
4. Who must decide, under what conditions, and when must it be re-assessed?

In security requirements design, assessment results are not just a "low," "medium," or "high" label. They must lead to refining requirements, adding tests, revising architecture, narrowing release scope, or recording an authorized decision on remaining risk.

For instance, a 60-second permission revocation requirement is not met merely because the app updated its permission database. If direct download URLs keep working for another 10 minutes, a post-revocation data exposure path remains. That fact informs both requirement fulfillment and business risk.

Numbers, identifiers, and scenarios in this lesson are illustrative assumptions. They are not compliance thresholds or universal acceptance criteria for every system.

## 2. Locking Reference Points to Avoid Mixing Risk Types

### 2.1. Inherent, Current Residual, and Target Residual Risk

Organizations may use differing terms for assessment points. Before comparing, clarify which controls each point assumes.

| Assessment Point | Interpretation Used Here | What to Disclose |
| --- | --- | --- |
| Initial or inherent risk | Scenario risk before the treatment set under review | Does it exclude all controls or only planned added controls? |
| Current residual risk | Risk remaining given existing controls, judged by current evidence | Which controls are verified vs. which still lack evidence? |
| Target residual risk | Expected risk level after incomplete changes finish | Which design assumptions, implementation conditions, and verifications must hold? |
| Accepted risk | Risk an authorized entity agrees to bear within defined scope and terms | Authority, expiration, monitoring conditions, and re-evaluation triggers |

Never apply one "residual risk" label to both current state and future design without noting the reference point. An unimplemented risk-reduction plan does not reduce current risk merely because the plan was approved.

If an organization defines inherent risk as having zero controls, apply that definition consistently. Never compare scores under that definition directly against a team excluding only selected application controls.

### 2.2. Residual Risk Differs from Requirement Gaps

A **requirement gap** means an active commitment is unmet or lacks sufficient compliance evidence. **Residual risk** describes remaining likelihood and harmful consequences in that context.

A requirement can be verified met yet still leave risk behind. For example, MFA complicates certain account-takeover paths, yet does not stop an authorized user from deliberately exporting data beyond permitted purpose.

Conversely, an unmet requirement may need urgent action even if likelihood feels relatively low, especially when it is a confirmed mandatory gate. Risk labels do not replace requirement fulfillment conclusions.

### 2.3. Accepting Risk Differs from Reducing Risk

Acceptance is an accountable decision to bear remaining risk. It does not lower likelihood, fix vulnerabilities, or turn failing evidence into passing.

A time-bound exception also does not mean the requirement is met. Track applicability status, fulfillment level, exception decisions, and residual risk separately so reports never hide gaps.

## 3. Defining Assessment Scope and Inputs

Assessments must bind to a specific system or flow, version, environment, dataset, subject group, and point in time. One mechanism might suit public data yet fail for sensitive multi-customer data.

### 3.1. Minimum Inputs

| Input | What to Know | Consequence if Missing |
| --- | --- | --- |
| Assets and impact | Data, services, permissions, affected subjects, and business loss | Cannot evaluate real consequences |
| Threat scenarios | Actors, preconditions, paths, and harmful outcomes | Assessment degrades into vague remarks |
| Applicable requirements | Mandatory behavior, parameters, scope, and decision sources | Unclear what is unmet or non-waivable |
| Architecture and data flows | APIs, workers, stores, caches, admin channels, and integrations | Easy to miss control-bypass paths |
| Existing controls | Enforcement points, configs, accountability, and dependencies | Unclear whether measures cover the scenario |
| Verification evidence | Tests, config reviews, drills, ops observations, and versions | Cannot separate expected design from real effectiveness |
| Risk criteria | Evaluation rules, tolerance, authority, and release gates | No basis to conclude or approve |
| Changes and gaps | Incomplete work, unconfirmed assumptions, active exceptions | Risk confusing target risk with current state |

Do not wait to gather every document in the system before starting. However, missing info affecting conclusions must be flagged explicitly with a verifier and completion milestone.

### 3.2. Separating Risk Appetite from Concrete Limits

Risk appetite states broad guidance on types and amounts of risk an organization accepts while pursuing goals. Concrete acceptance limits or tolerances convert that guidance into usable decision rules. Terminology should follow organizational processes.

For instance, guidance to "strictly limit data leaks across customer boundaries" cannot approve a release alone. You need to know which requirements are mandatory, which levels escalate approval, and whether exceptions are allowed in the case under review.

Assessors must not retroactively lower criteria after seeing bad results. Changing criteria requires rationale, impact assessment, and proper authority.

## 4. Assessment Workflow from Scenario to Decision

```mermaid
flowchart TD
    A[Lock scope, assets, and criteria] --> B[Describe harmful scenario]
    B --> C[Reconcile controls and evidence]
    C --> D[Identify remaining paths and uncertainties]
    D --> E[Assess likelihood and impact]
    E --> F[Compare against limits and mandatory gates]
    F --> G[Choose treat, restrict, or accept]
    G --> H[Log accountability, conditions, and review mark]
    H --> I[Monitor changes and control effectiveness]
    I --> C
```

### Step 1: Write an Analyzable Scenario

A helpful template:

> Within [scope], [actor and capability] can exploit [condition or path] to cause [outcome], impacting [assets and subjects], despite [existing controls or limits].

Example: someone who formerly held export permissions keeps an issued URL and downloads reports after revocation, because the file store does not re-check business permissions when serving content.

Never write just "data loss" or "auth risk." Know which path is evaluated to pick relevant evidence and measures.

### Step 2: Identify Controls Affecting the Path

List preventive, limiting, detective, responsive, and recovery measures. Specify which step each addresses and which it leaves untouched.

MFA at report creation does not automatically revoke issued URLs. Encryption at rest does not stop a valid URL from serving plaintext to anyone holding it. Audit can aid incident scoping, yet rarely recalls disclosed data.

### Step 3: Check Evidence Effectiveness

Compare design against configs and observed behavior. Evidence must tie to the version, environment, and scope under review. Design proposals alone support forecasted target risk, never proven current effectiveness.

### Step 4: Describe Remaining Risk

After each control, restate the remaining viable harm path: who can still do it, under what conditions, within what window, and up to what impact. Log assumptions that could flip conclusions, such as URL sharing or backup deletion rights.

### Step 5: Assess and Compare Against Criteria

Use agreed methods to judge likelihood, impact, and certainty. Separately check mandatory requirements and authority limits. An overall rating cannot bypass release gates.

### Step 6: Choose Action and Log Decision

Outputs need actions, owners, deadlines, verification conditions, and review milestones. If information is insufficient to decide, set status to needing verification with concrete tasks. Never flip unknowns to "low risk" for reporting convenience.

## 5. Evaluating Control Effectiveness with Evidence

### 5.1. Three Layers of Questions About a Control

A control can have sound intent yet weak implementation or operational decay. Separate three layers:

1. **Design suitability:** does the mechanism actually address the harm path under review?
2. **Implementation accuracy:** do components, configs, and permissions enforce the design?
3. **Operational persistence:** does the control hold up under dependency faults, load shifts, config edits, or recovery?

| Control | Usable Evidence | What Cannot Be Inferred Alone from That Evidence |
| --- | --- | --- |
| Strong auth | API tests rejecting missing, expired, or invalid evidence | Does not prove all logged-in actions are authorized |
| Org-based authorization | Cross-org resource tests and data-endpoint reviews | Does not prove out-of-scope admin paths or workers are safe |
| Permission revocation | Timing marks from permission source to all content points, plus cache configs | One good measurement does not prove all fault cases pass |
| Audit | Correlated events, content checks, access rights, and logging-channel faults | Having logs does not mean timely detection or intervention |
| Recovery | Real drills, checks on data, keys, identities, and permissions | Successful backups alone do not prove business recovery |

### 5.2. Coverage Matters More Than Control Count

Three controls all checking at the job-creation API can still leave direct downloads wide open. Do not add up control counts to claim risk reduction if they miss the protected path.

Controls can share dependencies too. If permission checks, audit, and alerts all rely on one compromisable identity, one incident can weaken multiple layers together. Assess combined layers for common-mode failures rather than assuming independence.

Detective measures only cut continuing damage if response is fast enough and has intervention power. Alerting after a whole file finishes downloading aids investigation, yet cannot stop the completed disclosure.

### 5.3. Lacking Evidence Does Not Mean Lacking Controls

Without sufficient evidence, control effectiveness remains inconclusive. Distinguish unverified states from confirmed failures. Both call for different next steps, yet neither lets you claim a requirement is met.

High uncertainty warrants caution, especially with severe impact. It does not automatically force the highest rating in every case; log rationale and how uncertainty is treated per chosen criteria.

## 6. Assessing Likelihood, Impact, and Uncertainty

### 6.1. Likelihood Must Bind to Conditions

Ask how actors reach the path, whether accounts or privileges are needed, whether actions can automate or repeat, where existing controls impede them, and what operational evidence relates.

A path needing only a regular user account differs from one requiring platform admin takeover. Still, hard preconditions do not erase the impact of one successful breach.

If zero incidents were logged, check detection capability before assuming low likelihood. Missing logs for an action may simply mean zero events were recorded or retained to find it.

### 6.2. Impact Must Weigh True Scale and Timing

Impact dimensions include data exposure, tampering, business outage, loss of accountability, and harm to affected parties. Pick scales fitting the organization, like customer count, data types, downtime, or recovery effort.

Distinguish quantity limits from consequence limits. Allowing only one file download is hardly minor if that file holds an entire organization's sensitive records. URL expiration limits also cannot stop copying and retaining data once downloaded.

Strong recovery can cut disruption or destructive data loss. It cannot undo unauthorized reading of exposed data. Never reuse the same impact-reduction argument across every security dimension.

### 6.3. Using Qualitative Scales Consistently

If using low, medium, high scales, define each level concretely for likelihood and impact. Combination matrices must be agreed upfront, with escalation and exception rules.

Do not multiply ordinal levels and treat results as probability or expected loss. Two scenarios sharing one composite label may require different decisions because one hits multiple customers' data or violates mandatory gates.

Assessments should record at least: likelihood level, impact level, criterion conclusion, rationale, certainty level, and details that could shift conclusions. Recording rationale usually matters more than a bare number.

### 6.4. Avoid Groundless Percentage Subtraction

Never compute "inherent risk 100 points, MFA cuts 40%, encryption cuts 30%, leaving 30 points" absent valid models, data, and causal grounding. Control effectiveness depends on attack path, scope, configuration, and common failures.

If quantifying, state units, timeframes, distributions or intervals, input data, and dependency assumptions. Never convert test pass rates into the probability of not being attacked.

In many security requirement decisions, clear qualitative analysis with transparent uncertainty beats false-precision numbers lacking supporting data.

## 7. Example: Risk of Downloading Reports After Losing Permissions

### 7.1. Scope and Active Requirement

Suppose a multi-tenant learning platform. Admins request report exports, a worker creates files, and the app issues direct download URLs from object storage. Reports hold student data classified as sensitive by the organization.

Requirement `SR-REV-01` specifies: for new download requests, all content-serving paths must reflect permission revocation within at most 60 seconds from successful recording at the authoritative permission source. If active permission cannot be verified, deny new download requests.

This requirement excludes recalling already-downloaded data. Behavior for active download streams needs separate specification if business requires cutting open streams.

### 7.2. Current Controls and Evidence

| Component or Measure | Verified in Example | Limits Relative to Scenario |
| --- | --- | --- |
| MFA at report creation | API checks evidence per operation policy | Does not re-verify URL holder at later downloads |
| Authorization at job creation | Creates reports only for permitted orgs | Does not automatically invalidate issued download paths |
| Direct download URL | Expires in 10 min; no per-user revocation in current design | Freshly issued URL can keep serving past the 60-second limit |
| Encryption at rest | Config complies with policy for stored data | Storage still returns plaintext via valid URLs |
| Download audit | Download events exist, no auto-blocking on revocation | Supports investigation, cannot stop completed exposures |

These facts let you conclude the requirement fails on the direct download path. Do not wait for a live incident to log an observed gap.

### 7.3. Current Residual Scenario

**ID:** RR-EXPORT-01. **Actor:** former permission holder or someone holding a capability-bearing URL. **Precondition:** unexpired URL exists at revocation time. **Remaining viable action:** issue new download requests via object storage after losing permissions. **Consequence:** continues receiving sensitive data while URL stays valid, potentially keeping external copies.

Impact must weigh report content and scale, not merely the 10-minute window. Likelihood must weigh URL issuance rate, URL copyability, revocation frequency, and post-loss abuse potential. Where data is missing, log corresponding certainty.

Example decision conclusion: fails release gate `SR-REV-01`; must not mark passing just because API authorization and MFA passed tests. Composite risk level must follow organizational criteria, never inferred solely from URL TTL.

### 7.4. Treatment Option and Target Risk

The team proposes routing downloads through an authorization gateway, capping caches within the revocation budget, and eliminating uncontrolled direct download paths. Permission-source failures must deny new download requests per requirement.

Before implementation and verification, this forms the basis for **target residual risk**. Record conditions: no content path skips checks, all caches stay within budget, identities verify properly, and failure behavior holds.

Suppose after changes, tests across scoped paths show max latency of 45 seconds. That provides evidence for executed cases; it does not prove absolute bounds across all situations. Evaluate latency-bound design, live configs, edge cases, and related dependency faults too.

Even once the 60-second requirement verifies properly in scope, risks can remain: users downloading before revocation takes effect, legitimate users abusing permissions, or external copies made after data leaves the system. Those scenarios need separate requirements and decisions if inside protection scope.

### 7.5. Record Comparing Three Reference Points

| Reference Point | Permissible Conclusion | Impermissible Inference |
| --- | --- | --- |
| Current, 10-min direct URL | Path exists violating specified revocation limit | Cannot claim MFA or encryption satisfied revocation |
| Incomplete download gateway design | Plan reduces harm path alongside assumptions to prove | Cannot report current risk already dropped to future design |
| Post-implementation & verification | Update assessment with actual evidence and scope | Cannot claim zero data-disclosure risk remains |

## 8. Turning Assessment Findings into Security Requirements

Residual risk analysis pays off when remaining gaps convert into executable behaviors or accountable decisions. Avoid ending on vague wishes like "harden security" or "monitor more."

### 8.1. Authorization and Revocation

**SR-EXP-01 — Resource-level permission checks.** Before serving report content, the download point must verify caller identity and permission for the exact organization owning the resource. Ownership must derive from system-managed data, not solely caller-supplied fields.

**SR-EXP-02 — Revocation limits.** All new download requests must honor permission changes within locked limits, measured from permission source to content-serving point. Specifications must list download paths, latency budgets, and behavior when permission decisions cannot be retrieved.

Evidence includes cross-org resource tests, pre-revocation download paths, cache states, direct paths, and permission-source failures. Measuring database update timing alone is insufficient.

### 8.2. Authentication and Technical Identities

**SR-EXP-03 — Separating service identity from business permissions.** Workers must use scoped technical identities to read data; before processing, verify the job and requester meet specified business conditions. Never treat broad worker permissions as proof the requester may export all data.

User authentication levels must match sensitive operations and chosen policies. MFA never replaces resource authorization checks.

### 8.3. Data Protection and Limiting Impact

**SR-EXP-04 — Covering copies.** Output files, temp files, and related copies in scope must follow approved access, encryption, key management, and data lifecycle policies. Specs must name which identities read plaintext and deletion or expiry rules.

If report data needs minimizing, specify permitted fields per purpose and verification method. Data minimization cuts impact yet never replaces right-actor, right-org checks.

### 8.4. Audit, Detection, and Response

**SR-EXP-05 — Attributable trails.** Report creation, processing, allowed downloads, and denied downloads must emit events linking acting subject, requester if different, target org, resource, outcome, and timestamp. Never log tokens, secret URLs, or report contents.

**SR-EXP-06 — Measurable response conditions.** When using detection to bound risk, specify detection conditions, measurement start marks, signal deadlines, recipients, intervention power, and observability-outage behavior separately. Never call alert dispatch time incident-prevention time.

### 8.5. Recovery and Permission State

**SR-EXP-07 — Safe recovery.** Before reopening content-serving features post-recovery, reconcile permission validity and download paths against the current authoritative decision source. Unconfirmed resources must be denied or invalidated per locked design.

RTO and RPO must tie to business functions, loss scope, and measurement marks. Drills must include needed data, keys, identities, and configs, not merely restoring database tables.

## 9. Selecting Options to Handle Remaining Risk

Options can combine, yet each must state which risk slice it handles.

| Option | Example | What to Keep Clear |
| --- | --- | --- |
| Avoid or drop risk-bearing activity | Keep direct download disabled in this release | Check no side path creates the same consequence |
| Reduce risk | Add permission checks at download point and cap caches | Effectiveness must be verified before logging results |
| Limit scope | Allow exporting only minimized datasets under approved conditions | Never assume remaining data is non-sensitive |
| Share or transfer partially | Use a service with agreed protection duties | Contracts and suppliers never erase integration duties or all impacts |
| Accept | Agree to bear described risk under authority | Does not turn unmet requirements into passing; needs terms and review date |

Evaluating options should weigh expected reduction, delivery time, operating cost, dependencies, and new risks. For instance, an auth-checking download gateway closes old URL paths yet introduces availability and permission-outage behavior design needs.

Never call every extra measure an equivalent compensating control. If the core goal is stopping data leaks, lengthening log retention rarely meets that goal. Specify what is compensated, what stays uncompensated, and terms permitting the substitute.

When an applicable obligation forbids dropping or replacing a requirement, internal risk approval creates no exemption right. Obligation owners must confirm applicability and allowed options.

## 10. Risk Acceptance Records and Time-Bound Exceptions

### 10.1. Required Content for Reviewable Decisions

| Record Field | Content to Record |
| --- | --- |
| ID and version | Risk record, assessment round, and change history |
| Scope | Feature, data, organization, environment, build, and config |
| Remaining scenario | Actor, preconditions, behavior, and post-control consequence |
| Related requirements | Which commitments pass, fail, or lack evidence |
| Controls and evidence | Design, enforcement, results, assessment date, and limits |
| Ratings | Likelihood, impact, composite level per criteria, rationale, and uncertainty |
| Options reviewed | Reduce, avoid, limit, or share directions; why picked or skipped |
| Current and target risk | Separate present state from post-change expectations |
| Owner and approver | Roles, authority, and tracking duties |
| Effective conditions | Temporary measures, usage limits, and evidence to maintain |
| Expiration and review triggers | Expiry date, incidents, data or architecture shifts |
| Remediation plan | Tasks, assignees, completion milestones, and closure criteria |
| Behavior if terms lapse | Halt feature, narrow scope, or escalate per approved decision |

A signature or "business accepted" label lacking scope and terms fails to explain what approvers agreed to bear. Never assume someone authorized to approve release dates can accept every risk type.

### 10.2. Long-Term Acceptance vs. Temporary Exceptions

Some residual risk may be accepted as an ongoing operational trait within organizational limits and review cycles. Gaps with active remediation plans typically need temporary exceptions if permitted. Never let exceptions auto-renew endlessly without re-assessment.

For instance, if permitted only for test runs with synthetic data and named internal users, records must state that limit. Switching to live data or adding customers automatically invalidates the old decision.

### 10.3. Who Does What?

- Engineering leads explain design, current state, remediation feasibility, and dependencies.
- Verifiers assess evidence and conclusion bounds.
- Security or risk teams analyze scenarios, criteria, and residual risk.
- Data or business owners clarify impacts and take accountability within delegated bounds.
- Authorized individuals approve decisions under organizational processes and limits.

Roles can be structured differently, yet implementers must not treat technical outputs as risk acceptance decisions on behalf of accountable owners.

## 11. Tying Assessments to Release Decisions and Traceability

### 11.1. Keeping the Chain from Risk to Evidence

```text
RR-EXPORT-01: post-revocation download
  -> SR-REV-01: revocation limit across all content paths
  -> Design of download gateway, permission source, and cache
  -> Criteria for old links, direct paths, and dependency faults
  -> Results per build, config, and environment
  -> Updated residual assessment
  -> Release decision or gap handling
```

From evidence, trace back to supported requirements and risks. From design changes, locate conclusions needing re-review. Never substitute a link to "latest results" for references to specific assessment runs when explaining past release decisions.

### 11.2. Decision Conditions to Check Separately

Before release, distinguish cases:

| State | Handling Direction to Consider |
| --- | --- |
| Mandatory requirement unmet, no valid exception | Fix, remove violating path, or narrow release scope |
| Missing evidence affecting major conclusions | Verify further or keep decision inconclusive |
| Risk within limits yet requirement gap remains | Handle gap per process, never auto-mark requirement passing |
| Valid, active exception | Verify scope, terms, temporary controls, and authority |
| Requirement met yet residual risk exceeds limits | Strengthen measures, alter activity, or escalate decision |

Never infer percentage of risk eliminated from test pass percentages. One failing authorization requirement can dictate the whole release gate despite many other completed items.

### 11.3. Aggregate Risk and Shared Dependencies

Multiple scenarios may depend on one permission source, key, admin identity, or audit service. Reviewing risks in isolation can overlook simultaneous impacts of one shared failure.

Never add or average ordinal risk labels to form a combined conclusion. Examine dependencies, meaningful combined incidents, and shared business limits. Absent data to quantify, clearly describe composite scenarios needing treatment.

## 12. Monitoring Residual Risk Post-Decision

An assessment accurate at approval time can drift when data, load, actors, or architecture change. Monitoring must focus on assumptions and control effectiveness used in the decision.

### 12.1. Useful Monitoring Signals

| What to Maintain | Observable Signals | Interpretation Limits |
| --- | --- | --- |
| Revocation effectiveness | Latency across content paths, sync errors, and cache states | Do not watch only averages if requirement sets max bounds |
| Correct permission scope | Cross-org denials, policy edits, new access paths | Few denials do not prove little abuse |
| Audit completeness | Event gaps, write-channel errors, query latency | Log presence does not mean timely response |
| Copy protection | Uninventoried stores or files, permission and key edits | Primary store config proves nothing about all copies |
| Recoverability | Drill outcomes, readable copies, required keys and identities | Successful backups fail to prove safe recovery |
| Exception terms | Expirations, user/data scope, and remediation tasks | Never auto-extend when conditions or owners change |

Monitoring needs recipients, actions, and escalation rules. A metric dashboard nobody reviews or acts upon gives no basis for claiming risk reduction.

### 12.2. Events Triggering Re-Assessment

- Adding data types, customers, roles, or usage purposes.
- Adding APIs, direct download paths, admin channels, or external integrations.
- Changing permission sources, caches, auth mechanisms, or access lifetimes.
- Changing key management permissions, backup stores, or recovery procedures.
- Incidents, test results, or observations invalidating old assumptions.
- Temporary measures degrading, exceptions expiring, or remediation slipping.
- Confirmed business criteria or applicable obligations changing.

Periodic review cycles can complement these triggers. Cadences should match risk level and pace of change; never wait for scheduled reviews once significant evidence invalidates old conclusions.

## 13. Common Residual Risk Assessment Mistakes

| Symptom | Why Wrong or Insufficient | Fix |
| --- | --- | --- |
| Has MFA, encryption, and logs so risk is low | Fails to show which harm paths measures address | Trace scenario steps and effectiveness evidence |
| Approved plan so target level reported as current | Measures may not operate or be verified yet | Separate current state, target, and milestone terms |
| Zero incidents so likelihood is low | May lack detection or observational data | Assess reachability and detection capability |
| URL lives only minutes so impact is minor | One download can expose bulk data kept indefinitely | Assess content, scale, and post-download impact |
| Alerting substituted for blocking access | May detect only after irreversible harm | Assess detection/intervention times and preventable share |
| One passing run guarantees all cases | Misses other paths, faults, and edge cases | Combine design, config, and scoped testing |
| Low score allows dropping mandatory requirement | Mixes risk scoring with requirement authority | Check applicability and exception mechanics separately |
| Implementer self-accepts remaining risk | May lack authority to bear business risk | Identify right owners and approvers |
| Accepted once and never revisited | Changed conditions can escalate risk | Record expirations, triggers, and monitors |
| Using test pass rate as risk reduction rate | Passing test count shows neither probability nor impact | Track evidence and assess scenarios per criteria |

## 14. Practice and Assessment Handover Conditions

### 14.1. Analysis Exercise

A system grants temporary support permissions for 30 minutes. Grants require approval, staff must use MFA, and activity is audited. However, tokens in one support tool stay valid for 8 hours with no instant revocation mechanism. Configuration backups run daily, and the team has not drilled whether recovery reintroduces revoked permissions.

Perform the following:

1. Select concrete scope, assets, actors, and harmful scenarios.
2. Separate verified controls, merely described controls, and unchecked assumptions.
3. Write current residual risk, explaining limits of MFA and audit against still-valid tokens.
4. Identify info needed to judge likelihood, impact, and certainty.
5. Write measurable requirements for expiry or revocation on the support tool; state start mark, end mark, and failure behavior.
6. Propose risk-reduction options and clarify target risk alongside verification conditions.
7. Design permission-recovery checks and distinguish recovery-time goals from safe-reopening conditions.
8. Draft a decision record naming authorized approvers, expiration, and actions if temporary conditions lapse.

Low risk cannot be concluded solely from the 30-minute grant duration. Inspect every permission enforcement path, including tokens, sessions, auxiliary tools, and state restored from old backups.

### 14.2. Pre-Handover Checkpoints

- Scope, versions, data, and assessment timestamp are clear.
- Scenarios specify actors, preconditions, paths, and consequences.
- Initial, current, and target risk points are defined consistently.
- Controls are evaluated on design, implementation, operations, and shared dependencies.
- Evidence matches versions and is not extrapolated past scope.
- Likelihood, impact, rationale, and uncertainty are recorded clearly enough to review.
- Requirement gaps are distinguished from risk levels and acceptance decisions.
- Treatment options have owners, deadlines, and verification conditions.
- Authority, exception terms, and obligation boundaries are checked.
- Links to requirements, design, tests, and release decisions are preserved.
- Monitoring signals, expirations, and re-assessment triggers exist.

A residual risk assessment is usable when decision-makers understand what can still happen, what evidence backs conclusions, and exactly which scope they take accountability for. Results must stay alive alongside requirements and architecture rather than remaining a static risk label across every change.
