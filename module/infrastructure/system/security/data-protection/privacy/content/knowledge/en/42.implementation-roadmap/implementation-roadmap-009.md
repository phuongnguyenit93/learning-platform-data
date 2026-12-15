# Phased Improvement Plan

## 1. From a List of Gaps to an Executable Roadmap

An organization may recognize multiple privacy problems simultaneously: incomplete knowledge of data storage locations, unclear notices, choices not enforced at all destinations, manual rights-request handling, and overly long retention. Dumping everything into one "improve privacy" backlog easily stalls at documentation or quick trivial fixes.

**A phased improvement plan** breaks work into deliverables with concrete outcomes, dependencies, and verification criteria. The goal is reducing risk to data subjects while building durable control capabilities—from purpose specification, collection minimization, use, and sharing to retention, deletion, and exercising related rights.

A phase is not defined solely by calendar time. It must answer:

- What is the activity scope and who is affected?
- Which risk is reduced or which capability is built?
- Who holds responsibility, decision authority, and resources?
- Which dependencies must be resolved first?
- What evidence shows the outcome was achieved?
- How are unresolved items managed?

This lesson uses a learning platform as an example. Illustrative timelines are internal planning choices, not legal deadlines. Specific obligations, timelines, and processing conditions must be determined by actual activities and applicable scope.

## 2. Roadmap Structuring Principles

### 2.1. Use Processing Activities as the Unit of Execution

Instead of setting a generic goal "complete all privacy," choose a scope like:

> "Learning history is used to recommend lessons for individual accounts, covering app events, recommendation service, analytics warehouse, and related exports."

This unit connects purposes with data, owners, recipients, choices, and retention-termination mechanisms. From one pilot flow, you can expand to activities with similar characteristics.

### 2.2. Reduce Active Impact Before Perfecting Paperwork

If data is found flowing to a party outside defined scope, assess and restrict impact immediately as appropriate. Do not wait until an organization-wide inventory is finished before addressing that flow.

Similarly, a requirement with an active deadline must not be delayed simply because the internal roadmap has not reached the phase for building the corresponding process. The improvement plan must run alongside meeting current obligations.

### 2.3. Build Evidence Early

Do not wait until the end of the program to ask "how do we know it improved?". When creating tasks, define test scenarios, evidence scope, and acceptance sign-offs upfront.

"Published a retention policy" is an output. "Eligible data in defined stores is processed properly, with failures tracked" is a verifiable outcome. The roadmap needs both, without confusing one for the other.

### 2.4. Allow Different Flows to Progress at Different Speeds

An organization may already operate data access rights well while lacking controls over vendor sharing. There is no need to force the entire organization into one single "maturity level."

The phases below serve as a reference structure. Each activity can progress at its own pace, provided related risks are managed and decisions clearly explained.

## 3. Preparation: Establish Scope, Owners, and Success Criteria

Before dividing phases, prepare a concise program brief. You do not need massive documentation, just enough to coordinate.

| Element | Learning platform example |
|---|---|
| Initial scope | Account data, learning history, and recommendation feature |
| Affected groups | Individual learners; define admin roles separately if applicable |
| Objectives | Minimize unnecessary collection; enforce choices; clarify retention handling |
| Boundaries | State systems, channels, and recipients examined; note uncovered areas |
| Sponsor | Person with authority to prioritize resources and resolve cross-team conflicts |
| Coordinator | Tracks dependencies, evidence, and decisions; does not replace system owners |
| Execution team | Product, design, engineering, ops, support, and privacy leads |
| Success criteria | Observable outcomes per flow, not document completion counts |
| Re-review triggers | Adding purposes, data, recipients, incidents, or major product changes |

Record practical capabilities as well: engineering capacity, tooling, required access permissions, and outsourced operations. A plan requiring deletion at a vendor store without a contact mechanism or execution permissions is a plan missing dependencies.

## 4. Turn Findings into a Prioritizable Backlog

### 4.1. Every Task Must Tie to a Risk or Capability to Build

A well-structured work item looks like:

```yaml
id: PRIV-LEARNING-017
scope: Lesson recommendation flow
problem: Queued jobs do not check opt-out state at execution time
impact: May continue using learning history outside effective choice scope
owner: Recommendation service team
change: Add state checks and handling for queued jobs
acceptance:
  - Opting out before job runs is handled properly
  - Unreadable-state case has defined behavior
  - Evidence exists verifying in-scope destinations
```

This template illustrates how to record items. Team names, IDs, and specific criteria must reflect actual systems.

Items like "raise awareness" or "do privacy right" must be decomposed. For example, rewrite as "support team can locate and route deletion requests per procedure without sending data to unverified requesters."

### 4.2. Prioritize by Impact, Exposure, and Urgency

Consider at least these dimensions:

- Severity of impact on data subjects.
- Likelihood of occurrence and whether impact is already happening.
- Number of people, affected groups, and circumstances amplifying impact.
- Data types, linkability, and sharing breadth.
- Duration the issue persists if unfixed.
- Identified obligations, commitments, and applicable deadlines.
- Technical dependencies and ability to reduce impact temporarily.

Qualitative scales can keep discussions consistent. Never treat a simple point sum as an automatic tool to accept any risk. A high-impact issue does not become low priority simply because fewer people are affected or fixing it is costly.

Cost and difficulty help schedule execution once risk is understood. They are never the sole reason to dismiss a severe issue.

### 4.3. Distinguish Three Types of Work

| Work type | Example | Role in plan |
|---|---|---|
| Contain current impact | Stop sending an unnecessary field to analytics | Reduce exposure while investigating and fixing root causes |
| Fix root causes | Update SDK configs, data contracts, and change workflows | Prevent the same defect from recurring |
| Build foundations | Data map, choice state source, shared deletion mechanism | Enable governing other activities at reasonable cost |

All three are needed. Doing only foundational work can prolong ongoing harm; fixing only isolated bugs leaves the organization repeating the same errors.

## 5. Phase 0: Identify and Contain Urgent Issues

### Goal

Know which impacts require immediate action, assign a coordinator, and apply appropriate containment. This phase does not require perfect knowledge of every data item before acting.

### Key Tasks

1. Gather existing incidents, feedback, pending requests, and known findings.
2. Identify flows processing outside known purposes or scope, choice-enforcement bugs, and concerning disclosures.
3. Assess whether incident response and context-specific obligations must be triggered.
4. Apply targeted impact-reduction measures: restrict exports, drop unnecessary fields, tighten access, or pause specific features as appropriate.
5. Record unknowns, investigation owners, and next review dates.

### Minimal Outputs

- List of urgent issues with known scope.
- Handling decisions and accountable owners.
- Interim measures, their limitations, and conditions for replacement or removal.
- Transition path from containment to root-cause remediation.

### Verification Criteria

Do not declare "safe" just because a switch was flipped. Verify the actual flow changed across the expected scope. If a recipient or copy type remains unclear, track that portion separately.

For instance, after removing assignment content from analytics events, inspect success, error, and retry paths. If legacy data was transferred earlier, assess and handle it within appropriate scope; fixing future flows does not automatically resolve existing data.

## 6. Phase 1: Clarify Data, Purposes, and Accountability

### Goal

Achieve a reliable enough picture for decisions on the pilot scope while clearly documenting uncovered areas.

### Key Tasks

**Flow-based mapping.** Start from collection and trace through APIs, databases, processing services, queues, analytics warehouses, exports, and recipients. Include critical operational data like logs, support tickets, and test copies if they hold relevant personal data.

**Specify purposes and necessity.** For each data category, state why it is used. Flag fields collected by tool defaults or "might need later." Consider reducing granularity, frequency, retention, or not collecting.

**Clarify processing mechanisms and applicable requirements.** Do not assume every activity rests on one generic consent checkbox. Document items needing deeper evaluation and their resolution owners.

**Assign owners.** Every store, flow, and purpose needs an operationally accountable group. The program coordinator does not replace system owners.

### Minimal Outputs

- Map of processing activities in scope.
- Lists of purposes, data, recipients, storage locations, and owners.
- Prioritized gaps with remediation owners.
- Baseline metrics needed for subsequent phases.

### Verification Criteria

Sample real flows to cross-check against the map. If analytics receives a field absent from the catalog, the "flow understood" condition is not met for that part.

You may move to improving a well-understood flow while continuing discovery on another. State scope clearly; never use one flow's results to claim organization-wide coverage.

## 7. Phase 2: Build Foundational Operational Controls

### Goal

Make critical privacy decisions enforceable in products and operations rather than existing only on paper.

### 7.1. Collection Minimization and Use Limitation

Remove fields without a clear need, fix overly broad defaults, and restrict unnecessary exports. For existing data, decide handling aligned with purpose, applicable requirements, and risk; do not default to keeping forever or deleting everything identically.

Create review gates when reusing data for new purposes. Technical access permissions do not automatically grant permission to use data for any purpose.

### 7.2. Transparency and Choices

Compare notices against real operations. Deliver key information at the right time, in suitable language, clarifying option consequences.

Where choices exist, define scope and enforcement points. Test state persistence, synchronization, queued tasks, and changing choices. "Off" in the UI must have clear meaning at related destinations.

### 7.3. Retention and Deletion

For each data category, define retention start triggers, termination conditions, actions required, and exceptions. Roll out by priority, covering critical copies and post-restore handling.

Do not merely create scheduled jobs; implement failure detection, overdue tracking, and handling for data created before the new mechanism launched.

### 7.4. Data Subject Rights

Build a process from intake to outcome: classify request, verify proportionately, locate data, assess handling, execute, verify, and respond. Determine rights, conditions, exceptions, and deadlines per applicable rules.

Not every step needs immediate automation. A well-scoped, protected, trackable manual workflow can serve as an interim step provided it meets real needs and obligations.

### 7.5. Sharing and Vendors

Match transmitted data scope with purposes and party relationships. Review live configurations, end-of-processing capabilities, rights support, and handling vendor changes.

### Outputs and Verification Criteria

| Capability | Output | Required evidence |
|---|---|---|
| Minimization | Reduced data contracts or configs | Actual payloads match across key paths |
| Choices | Scoped state, change paths, and enforcement rules | Change scenarios tested through to destinations |
| Retention | Retention schedules and processing mechanisms | Eligible cases processed; failures detected |
| Subject rights | Procedures, owners, and minimal tooling | End-to-end drill from request to verified outcome |
| Vendors | Reviewed scope and matching configs | Integration checks, support capability, and remaining limits |

Do not let a single overall completion rate hide a critical non-working piece. Each capability needs its own status, evidence, and exceptions.

## 8. Phase 3: Embed Privacy by Design into Product Creation and Change

### Goal

Prevent fixed bugs from returning and detect risks before changes become expensive.

### Key Tasks

**Screen from ideation.** When proposing features, ask about purpose, data, affected groups, recipients, and less intrusive options. Changes with significant risk require deeper assessment per applicable procedures and rules.

**Run impact assessments when appropriate.** Determining whether a specific assessment type is mandatory must rely on context. Assessment content should support decisions: potential impacts, necessity, alternatives, mitigations, and residual risk.

**Embed accountability into change workflows.** Adding fields, SDKs, recipients, new purposes, or changing retention needs proportionate review gates. Do not force minor tweaks through heavy bureaucracy, yet do not skip changes that materially expand processing scope.

**Build reusable implementation patterns.** Examples: data-minimized event templates, accessible choice components, lifecycle deletion mechanisms, or libraries checking state at processing points. Shared components still require configuration and testing per specific purpose.

**Role-based training.** Engineers must know how to keep personal data out of logs; support staff must know how to handle requests and deliver data safely; product teams must know how to define purposes and choices. One generic slide deck cannot replace job-specific scenarios.

### Minimal Outputs

- Review triggers and accountable roles.
- Privacy acceptance criteria in relevant changes.
- Reusable design patterns or shared tools for recurring issues.
- Governance for decisions, residual risk, and re-review conditions.

### Verification Criteria

Pick a real change and trace it from proposal to release. Check whether reviews actually altered design, configuration, or data scope. If forms are merely filled out after decisions are locked, Privacy by Design is not yet effectively integrated.

## 9. Phase 4: Measure Effectiveness, Drill, and Continuously Improve

### Goal

Know which controls work, what is degrading, and where the program should focus next.

### 9.1. Measure a Few Key Outcomes

You do not need a dashboard with dozens of metrics right away. Start with questions:

- Which flows have been reconciled against the live map?
- At which destinations are choices enforced, and which still lack evidence?
- Is data eligible for retention expiration being processed properly?
- Are requests stalling in a particular team or system?
- How long have high-risk findings remained open, and what interim measures exist?

Every metric must specify scope, denominator, timeframe, and unobserved portions. For example, high accuracy in a tested sample does not mean untested flows are accurate.

### 9.2. Drill Scenarios That Expose Weaknesses

Useful scenarios include:

1. User changes a choice while a processing job is queued.
2. Preference state service becomes temporarily unavailable.
3. Data-related request spanning multiple systems.
4. Vendor is slow to respond or changes configurations.
5. Restoring from a backup containing data marked for deletion.
6. Rolling back software after changing the choice model.

The goal is not generating failures for volume's sake. Every drill needs a specific question, bounded blast radius, observation, and remediation actions.

### 9.3. Automate Once Processes Are Understood

Automation helps repetitive work like checking event schemas, detecting out-of-scope fields, or monitoring expiration jobs. Yet automating an unclear process only scales mistakes faster.

Before scaling, know triggers, data sources, actions, exceptions, and how to halt or fix errors. Keep human owners and appropriate spot checks; an automated job does not hold accountability for outcomes.

## 10. Phase Gate Criteria and Exception Management

Phases are not rewards for checking off enough tasks. Gate criteria should rest on outcomes within defined scope.

| Transition | Decision question |
|---|---|
| Containment to foundation | How well is ongoing impact controlled, and what still needs immediate action? |
| Understanding flows to deploying controls | Do we know enough about purposes, data, destinations, and owners to design properly? |
| Pilot to scale | Does evidence show mechanisms work in normal cases and key failure scenarios? |
| Remediation to routine operations | Are owners, monitoring, error handling, and re-review triggers in place? |

You do not have to wait for every issue across the organization to be solved before scaling a well-evidenced piece. However, never treat unknown or untested areas as passing by default.

If an exception exists, its record must state:

- Scope and reason it cannot be met yet.
- Remaining impact and interim mitigations.
- Authorized decision-maker within the organization.
- Remediation owner and review date.
- Conditions expiring the exception or requiring escalation.

Internal risk-acceptance decisions do not extinguish applicable obligations. Never use exceptions to defer mandatory work indefinitely.

## 11. Example ~90-Day Plan for a Pilot Scope

Suppose the platform wants to improve the lesson recommendation flow and related event sharing. The team has a product lead, an engineering team, and support from ops, design, and privacy leads.

The table below illustrates scheduling only. Organizations must adapt to risk, scale, applicable requirements, and resources. Urgent issues never wait for the week listed in a table before being addressed.

| Target timeframe | Focus | Expected outcomes | Key evidence |
|---|---|---|---|
| Week 1 | Scope, accountability, urgent issues | Decision-makers assigned; discovered unexpected flows restricted | Flow change checks and unknowns log |
| Weeks 2–3 | Data map and purposes | Paths, stores, recipients, and owners known for pilot flow | Live flows cross-checked against catalog |
| Weeks 3–6 | Minimize collection, fix choices & enforcement | Unnecessary data reduced; choice changes take effect at defined destinations | Payloads, job tests, and integration checks |
| Weeks 5–8 | Retention, subject rights, and recipients | Ways to handle legacy data, requests, and dependencies | Drills, job outcomes, and scope confirmations |
| Weeks 7–10 | Integrate into change workflows | New features do not reintroduce dropped fields or flows | Trace one real change through workflow |
| Weeks 10–13 | Verify, hand over, scale | Controls have owners; next scope selected | Outcome report, exceptions, and scale decision |

Rows may overlap. While engineering fixes choice flows, the ops lead can prepare request workflows and vendor reviews. Conversely, you cannot verify full-scope deletion before knowing where data was copied; that is a dependency to manage.

### Example Concrete Objective

> "Within the defined recommendation service and analytics warehouse scope, turning off recommendations is saved, propagated, and enforced per design; evidence exists for queued jobs, sync failure scenarios, and post-restore state."

This objective is better than "achieve 100% consent" because it states concrete outcomes, scope, and test cases. Specific response times, if any, must come from requirements and operational capacity, then enter acceptance criteria.

## 12. Track Progress Without Gaming Metrics

### 12.1. Distinguish Task Status from Risk Reduction

An item may be deployed yet unverified. An interim measure may lower impact before the final fix ships. Use clear statuses such as:

```text
Logged
  → assessed and assigned
  → in progress
  → deployed, awaiting verification
  → verified in scope
  → handed over to operations
```

"Verified" requires evidence and scope. If new info invalidates prior evidence, reopen the issue or create a linked follow-up task.

### 12.2. Avoid Metrics That Distort Goals

| Single metric easily misread | Useful companion |
|---|---|
| Documents completed | Cross-check sample content against real behavior |
| Rising opt-in rate | Check comprehension, voluntariness, and alignment with intent |
| Closed requests | Check execution outcomes, scope, and response quality |
| Successful deletion jobs | Check eligible data, relevant stores, and failed tasks |
| Trained staff count | Test role-based tasks or scenarios |
| Percentage of tasks done | Track high-impact findings and aging separately |

Do not split one problem into many tiny tasks and equate high completion percentage with equivalent risk reduction. Reporting must highlight how data subjects are better protected and which issues persist.

### 12.3. Keep Measurement Privacy-Aligned

Do not collect extra granular profiles just for a prettier dashboard. Prefer test evidence, aggregated metrics, and minimal telemetry tied to clear questions. Limit access, retention, and linkability of research data.

Measuring choices must also be assessed for purpose and processing basis. Never attach an optional tracker to the act of opting out of that very tracker.

## 13. Hand Over So Plans Do Not Die When Projects Close

Before marking a phase or flow handed over, confirm:

1. Who operates the control day-to-day?
2. What alerts or signals show control degradation?
3. Who acts when jobs fail, out-of-scope data appears, or vendors change?
4. Which docs and configs must update alongside product changes?
5. When must purposes, notices, choices, retention, and risks be reassessed?
6. Which exceptions remain open and who tracks them?

A brief handover pack can include flow maps, design decisions, runbooks, latest test evidence, exception lists, and role-based contacts. Avoid keeping knowledge solely in one person's head or buried in hard-to-find threads.

When scaling to the next flow, reuse proven mechanisms while re-checking assumptions. For example, a rights tool for individual accounts may need adjustments for school-managed accounts; internal warehouse deletion procedures do not automatically apply verbatim to vendors.

## 14. Common Mistakes in Roadmapping

### Picking End Dates Before Knowing Scope

Plans easily become baseless promises. Record assumptions about systems, data, and capacity, then update after discovery. Updates should be explained by new findings and impact rather than silently slipping dates.

### Spending the Entire First Phase on Documentation

Documentation matters, yet must not delay reducing active harm. Pair discovery with targeted, testable safeguards.

### Automating Before Clarifying Decisions

A deletion job cannot decide suitable retention schedules; a status flag cannot resolve purpose scope. Clarify conditions, exceptions, and owners before scaling automation.

### Dumping All Accountability on One Person

A coordinator cannot fix every system alone or decide product purposes for product teams. Each piece needs an execution owner and someone authorized to clear blockers.

### Using Future Phases to Defer Current Obligations

An improvement roadmap does not suspend applicable requirements. If something has an active deadline or urgent impact, handle it during transition.

### Scaling Based Only on Happy-Path Evidence

Also test critical edge cases like queued jobs, sync errors, multi-system requests, and restores. Untested scope must be disclosed in scaling decisions.

### Accepting Exceptions Without Review Points

Long-lived exceptions easily become the de facto design. Tie every exception to an owner, interim mitigation, change conditions, and reassessment date.

## 15. Exercise: Build a Plan for One Data Flow

Choose a real or hypothetical processing activity, such as using learning history to suggest lessons or sharing event registration info with a partner. Draft a brief plan following these steps:

1. Define purpose, affected groups, and system boundaries.
2. List unknowns needing clarification before designing solutions.
3. Pick two priority risks and justify using impact, exposure, and urgency.
4. Propose one temporary impact-reduction measure and one root-cause fix.
5. Divide the plan into phases with outputs, owners, dependencies, and verification criteria.
6. Define three effectiveness proofs; do not rely solely on doc counts or job runs.
7. State one plausible exception and how to govern it while unresolved.
8. Describe handover and criteria to expand to other flows.

A plan has value when every phase reduces a risk or builds a verified capability. Schedules aid coordination, while phase-gate decisions must rest on impact, evidence, and operational accountability within a concrete scope.
