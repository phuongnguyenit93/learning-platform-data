# Distinguishing Intentional Debt from Unrecognized Defects

Technical debt is the future cost incurred when a team chooses or leaves behind an implementation that makes understanding, modifying, testing, or operating software more effortful than necessary. Some debt is recognized and accepted intentionally by the team to meet an immediate goal. Other debt accumulates unexpectedly due to lack of knowledge, missing feedback, or the system evolving over time. These two types require different management approaches.

An important distinction is that technical debt is not synonymous with every software defect. A bug causing the system to return wrong results is a functional defect that must be evaluated by impact and handled as a defect. Technical debt usually refers to future maintenance costs or risks caused by structure, design, testing, or process. An unrecognized issue might be unknown technical debt, or it might be a latent bug; actual behavior must be checked before classifying it.

In a continuous code quality inspection process, rules, quality profiles, quality gates, and metrics such as coverage, duplication, and complexity provide evidence to uncover issues. They do not automatically reveal whether the team deliberately accepted the debt. Classification requires combining decision history, business context, impact, and pull request (PR) discussions.

## 1. Understanding Technical Debt and Its Costs

The “debt” metaphor helps express a technical choice with deferred costs. A team may choose a simple, fast, or temporary solution to achieve a current goal. If that solution makes subsequent changes harder, the team will pay extra effort to understand, modify, test, or replace it.

Two components can be distinguished:

- **Principal:** the work required to improve or replace the current design, such as eliminating duplicated logic, splitting a tightly coupled module, or adding testability.
- **Interest:** the cost incurred each time the team continues working in the indebted area, such as editing multiple places, spending extra review time, longer testing, or higher regression risk.

For example, two APIs both copy shipping-fee calculation rules. The principal might be moving the shared rule into a policy with clear boundaries. Interest appears every time the policy changes: the team must locate both APIs, update them, and test each place; if one place is missed, results can become inconsistent.

Not every imperfect solution is debt that must be paid immediately. A simple decision can be completely appropriate for current scale and requirements. Debt is only worth managing when it carries significant cost or risk compared to the benefit of leaving it as is.

## 2. Intentional Technical Debt

Intentional technical debt occurs when a team recognizes a solution has limitations, understands its main consequences, and still chooses it for short-term benefit or a specific constraint. For example, the team implements a new flow with a temporary adapter to integrate with a partner on time while the final API contract is not yet stable.

An intentional debt item needs evidence that the decision was recognized and approved. At minimum, record:

- **Issue and choice:** what is being done temporarily, what the current solution is, and what a more sustainable option looks like.
- **Acceptance rationale:** release deadline, resource constraints, external dependencies, or hypothesis validation needs.
- **Affected scope:** modules, APIs, data, user groups, and business flows that may be impacted.
- **Expected risks and interest:** potential cost increases in future changes, regression likelihood, or operational limitations.
- **Owner:** the person or team responsible for tracking the debt.
- **Review conditions:** review date, trigger event, or criteria to pay down the debt.
- **Verification method:** tests, metrics, logs, acceptance criteria, or deployment steps required upon completion.

A note like “will refactor later” is insufficient to manage debt. Without scope, an owner, and a review trigger, debt easily becomes forgotten work. Decisions can be recorded in ADRs, technical tickets, or PR descriptions per project convention.

### Example: Temporary Partner Adapter

A partner has not finalized its standard API, yet the project needs to pilot the integration flow. The team chooses a temporary adapter to map the current format to the internal model. This decision can be acceptable if:

- The PR clearly states the adapter serves only the pilot phase.
- Usage scope is bounded to one integration and does not leak into core business logic.
- Tests cover data mapping and error cases.
- The partner or integration team owns replacing the adapter.
- A transition condition exists, such as when the official API is published and test environments are ready.

This is recognized and managed debt. When the transition condition occurs, the team must re-evaluate and plan paydown; one should not assume the temporary adapter will disappear on its own.

## 3. Unintentional Debt and Unrecognized Issues

Unintentional technical debt forms when the team fails to recognize a choice's long-term cost, or when debt emerges gradually as context shifts. For example:

- An initially simple method accumulates branches over successive iterations until it becomes hard to understand and test.
- A business rule is copied because teams did not know a shared component already existed.
- One module depends on internal details of multiple other modules because initial design lacked clear boundaries.
- Tests miss edge cases because the team did not fully understand the behaviors needing protection.
- An older library or framework becomes unsuitable after security or platform requirements change.

These items are often discovered during an incident, an unusually slow change, rising quality warnings, or when new developers struggle to onboard onto the code.

### Distinguishing Unrecognized Debt from Unrecognized Bugs

Both situations can coexist, yet they require separate classification:

| Situation | Nature | Example | Initial Handling Approach |
|---|---|---|---|
| Unrecognized technical debt | Current behavior may be correct, but structure makes future changes costlier or riskier | Valid rule copied across multiple APIs | Assess cost, scope, and improvement plan |
| Unrecognized latent bug | System may behave incorrectly under an untested or unencountered condition | Fee calculation fails when an order hits the exact threshold | Verify behavior, impact level, and prioritize bug fix |
| Intentional debt | Team recognized the limitation and accepted it within controlled scope | Temporary adapter with an owner and replacement condition | Track decision and execute paydown plan |
| Appropriate design, not debt | Simple choice meeting requirements without significant cost | A small function kept separate to preserve domain boundaries | Keep as is and continue monitoring as context evolves |

A high-complexity warning does not automatically prove a functional defect. Similarly, low coverage does not automatically prove the system returns wrong results. Add tests or inspect data to determine whether there is a behavioral defect or only maintenance risk.

## 4. Comparing Intentional and Unintentional Debt

| Criterion | Intentional Debt | Unintentional or Unrecognized Debt |
|---|---|---|
| Awareness at creation time | Team knows the solution has limitations | Team did not recognize or underestimated consequences |
| Decision | Has documented acceptance rationale | No explicit acceptance decision |
| Scope and risk | Can be partially described upfront | Usually becomes clear only after investigation |
| Owner | Should be assigned immediately upon acceptance | Must be assigned after discovery and classification |
| Timing of action | Has a review milestone or trigger condition | Needs prioritization based on new evidence |
| Prevention | Document decisions, bound scope, set exit criteria | Increase quality feedback, knowledge sharing, and trend monitoring |

The key difference lies in awareness and decision-making at the time of choice. Initially intentional debt can turn into neglected debt if the review milestone passes with nobody accountable. Conversely, unintentional debt, once discovered, can be intentionally accepted by the team within a new scope—provided the decision and risks are clearly documented.

## 5. Identifying Debt Using Evidence

No single metric measures all technical debt. Teams should combine code analysis metrics with evidence from changes, testing, operations, and reviews.

### Code Analysis Metrics

- **Duplication:** multiple copies of the same rule can increase update costs and divergence risk.
- **Complexity:** many branches or deep nesting can increase effort to understand and test.
- **Coverage:** lack of adequate testing reduces the ability to catch regressions during code changes.
- **Rule violations:** warnings about potential bugs, reliability, or maintainability highlight areas needing inspection.
- **Dependencies and change size:** changes spanning many modules or repeatedly hitting the same area may indicate weak design boundaries.

Metrics are signals. High duplication may be a necessary declarative pattern; high complexity may come from a parser or converter with many valid cases; low coverage may be concentrated in non-critical paths. Read the code and verify context before labeling an issue as debt.

### Evidence from Development and Operational History

- A small change routinely requires editing multiple files or modules.
- PRs in an area experience unusually long review and fix times.
- Regression bugs recur after modifying the same rule.
- A module has many cross-dependencies or requires multiple teams to coordinate a change.
- Build, test, or deployment times increase due to legacy structure and processes.
- Developers routinely rely on undocumented tribal knowledge to make changes safely.

Record concrete examples such as PRs, incidents, tickets, or turnaround times to back decisions. A vague remark like “this module is hard to maintain” is difficult to convert into evaluable work.

### Combining Multiple Signals

| Combined Signal | Hypothesis to Check | Additional Evidence |
|---|---|---|
| Rising duplication and inconsistent policy bugs | Same rule is being copied and unevenly updated | Compare behavior across copies, test business scenarios |
| High complexity and many regression bugs | Control flow is hard to follow or tests are insufficient | Bug history, branch coverage, and method structure |
| Low coverage and frequent changes | Area may be hard to modify safely | Business importance, existing tests, and recent changes |
| Many cross-dependencies and PRs touching multiple modules | Module boundaries may be unclear | Dependency graph, change reasons, and ownership |
| Poor metrics in a rarely changed, low-impact area | Debt paydown may not be urgent yet | Change frequency, failure impact, and fix cost |

Do not sum metrics into a single “debt score” without reliable definitions and calibrated data. A simplistic ranking can create an illusion of precision while ignoring business impact, change frequency, and actual fix cost.

## 6. Recording and Managing Debt Items

When technical debt is identified, turn observations into actionable records. An entry in a debt register or ticket should include:

| Field | What to Record |
|---|---|
| Identifier | Ticket ID or link to related PR/ADR |
| Description | Specific issue, location, and current behavior |
| Classification | Intentional, unintentional, known-but-unaddressed debt, or functional defect to separate |
| Root cause | Initial decision, knowledge gap, changing context, or platform constraint |
| Impact | Maintenance cost, defect risk, security, operations, or user experience |
| Evidence | Warnings, metrics, PRs, tests, logs, incidents, or example changes |
| Owner | Responsible team or coordinating individual |
| Priority | Based on impact, likelihood, change frequency, and fix cost |
| Plan | Paydown scope, implementation steps, and completion criteria |
| Review timing | Specific date or trigger event |

For intentional debt, link the record to the original acceptance decision. For unintentional debt, record discovery evidence and who confirmed the classification. For functional defects, create or link a separate bug ticket so the urgency of restoring correct behavior is not blurred.

### Example Intentional Debt Record

```yaml
id: TECH-DEBT-042
title: Temporary adapter for partner API
classification: intentional
reason: Official partner API is not ready for the pilot phase
scope:
  - partner-integration/legacy-adapter
owner: integration-team
accepted_risks:
  - Must maintain separate data mapping during pilot phase
  - Adapter may require updates once official API contract is published
review_trigger: When official API sandbox is ready
completion_criteria:
  - Contract tests run against official API
  - Legacy adapter is removed
  - Integration flow and error handling are verified
```

This is an illustrative content example, not a mandatory format. Teams must use their project's work-tracking system and metadata conventions. Avoid storing credentials or sensitive data in debt records.

## 7. Deciding to Pay Down, Accept, or Monitor

Not every debt item needs immediate paydown. Decisions should weigh interest cost, incident impact, likelihood of change in that area, and execution cost.

Four directions can be considered:

1. **Pay down early:** when debt causes recurring bugs, blocks critical changes, creates security risks, or significantly drives up operational costs.
2. **Schedule paydown:** when the issue is real but can be addressed in an upcoming release milestone or alongside related business changes.
3. **Time-bounded acceptance:** when short-term benefits still outweigh expected costs, scope is bounded, and an owner is accountable for review.
4. **Monitor further:** when evidence is insufficient or fix cost likely exceeds current impact; define what conditions will trigger re-evaluation.

A qualitative prioritization approach considers:

- Severity if the area fails.
- Likelihood of failure or difficulty when making changes.
- Frequency of changes to the area.
- Number of affected teams or modules.
- Paydown cost and risks introduced by refactoring itself.
- Certainty level of evidence.

If debt involves security, critical data, or broken behavior affecting users, evaluate it under corresponding risk and incident workflows. Labeling something “intentional debt” does not automatically make the risk acceptable.

### Classification Decision Flowchart

```mermaid
flowchart TD
    A[Issue detected in code or process] --> B{Is current behavior wrong?}
    B -->|Yes or suspected| C[Verify and handle as a latent defect]
    B -->|No wrong behavior observed| D{Future maintenance cost or risk?}
    D -->|No| E[Do not classify as debt; continue monitoring]
    D -->|Yes| F{Did the team recognize and accept it at creation?}
    F -->|Yes| G[Intentional debt]
    F -->|No| H[Unintentional debt]
    G --> I[Evaluate owner, deadline, and paydown conditions]
    H --> J[Evaluate impact, root cause, and priority]
    I --> K[Pay down, accept with time bound, or monitor]
    J --> K
```

If evidence is insufficient to tell whether behavior is wrong, keep it under investigation and add tests or business checks. Do not rush to slap a technical debt label on a bug with active impact just to defer it.

## 8. Integrating Debt Management into Commits, PRs, and CI

Continuous inspection helps catch new debt and clarify debt-acceptance decisions right inside the change that creates it.

### At Commit Time

Developers run fast checks such as formatters, linters, unit tests, or local static analysis. When adding duplication, complexity, or bypassing a warning, understand why and leave a note if it is an intentional temporary decision.

### In Pull Requests

PRs are the right place to discuss evidence and decisions:

- Which issues are functional defects that must be fixed before merging?
- Which warnings reflect newly introduced or newly discovered technical debt?
- If accepting debt, are rationale and scope clearly documented?
- Who owns tracking it, and what is the review condition or trigger?
- Which tests and rollback plans are needed to bound risk?

A PR introducing intentional debt should link to a ticket or ADR and state exit conditions. Reviewers must confirm an authorized owner accepted the risk per team process.

### In CI and Quality Gates

CI can check rules, coverage, duplication, complexity, and quality gate status on new code. These conditions prevent quality degradation and produce consistent evidence. However, CI cannot infer team intent if decisions go undocumented.

Teams can establish operational rules such as:

- Reject new critical issues beyond agreed thresholds.
- Keep new-code coverage aligned with risk and code type.
- Cap newly introduced duplication and complexity.
- Require ticket/ADR links when exceptions or accepted warnings exist.
- Store commit SHA, analysis config, and CI run for evidence traceability.

Do not create a blanket gate-bypass mechanism for all warnings. Exceptions need narrow scope, rationale, approver, owner, and review expiration. If an exception expires unaddressed, the process must specify how the issue returns for re-evaluation.

## 9. Example: Classifying a Duplicated Rule

Suppose two shipping-fee APIs have nearly identical free-shipping threshold conditions. A previous PR chose to duplicate the logic to launch on time. That PR recorded the decision, stated it applied only during a pilot phase, and created a ticket to unify the policy once the partner finalized the contract.

In the current review, the team discovers the two APIs still use different thresholds. Two questions must be separated:

1. **Was the intentional debt managed properly?** Check the ticket, owner, exit criteria, and review date. If the milestone passed without resolving the ticket, this is now known-but-neglected debt.
2. **Is there a current functional defect?** Compare fee results against current business rules and test below-threshold, exact-threshold, and above-threshold cases. If one API returns the wrong fee, create or link a bug to fix per impact severity.

If history shows no acceptance decision and the team only noticed the duplication when the policy changed, the copy is unintentional debt. Conversely, if the two APIs intentionally apply different policies, token similarity alone is not enough to conclude they must be merged.

One resolution path is identifying the policy owner, writing tests capturing current behavior, and then extracting a shared policy if both APIs genuinely share the same meaning. Post-refactor, run regression tests, check coverage, duplication, and complexity, and save CI results linked to the new commit. If exceptions remain, document which policy they belong to and why.

## 10. Tracking Debt Paydown by Outcomes

Debt is only considered paid down when completion criteria are verified. Closing a ticket simply because time was spent refactoring or metrics dropped is insufficient if behavior, testability, and design boundaries were not checked.

Depending on debt type, completion evidence may include:

- Copies of the same rule are removed or have documented reasons to remain separate.
- Methods have clear responsibilities, traceable control flow, and reduced complexity per tool definition.
- Tests verify legacy behavior, edge cases, and critical errors.
- Coverage of the changed area meets established criteria.
- New warnings are resolved; remaining exceptions have owners and expiration dates.
- Change lead time or regression defect counts decline in subsequent tracking periods.
- Related configuration, documentation, or contracts are updated alongside code.

Track trends by module and annotate milestones when rules, quality profiles, quality gates, or new-code scopes change. If measurement methods change, record it to avoid misinterpreting a drop in debt as code improvement when only tooling or scope shifted.

## 11. Checklist for Distinguishing and Managing Technical Debt

- [ ] Verify whether the issue breaks current behavior or only increases future change costs.
- [ ] Check PR, ADR, or ticket history to see if the team already recognized and accepted the issue.
- [ ] Distinguish intentional debt, unintentional debt, and functional defects.
- [ ] Document specific scope, root cause, impact, and evidence.
- [ ] Evaluate coverage, duplication, complexity, and warnings in the context of new code.
- [ ] Record owner, priority, plan, and review or paydown conditions.
- [ ] If accepting debt, ensure clear rationale, approver, and expiration or trigger event.
- [ ] Quality gate exceptions have narrow scope and link to related decisions.
- [ ] Tests and rollback plans match the level of impact.
- [ ] Verify completion criteria with test results, analysis, and operational evidence as needed.

Intentional debt is a recognized, bounded, and tracked technical decision; unrecognized defects or unintentional debt must be surfaced, verified, and classified before choosing a response. When teams record rationale, evidence, owners, and paydown conditions, continuous code quality inspection becomes the foundation for clear decisions and sustained maintainability improvements over time.
