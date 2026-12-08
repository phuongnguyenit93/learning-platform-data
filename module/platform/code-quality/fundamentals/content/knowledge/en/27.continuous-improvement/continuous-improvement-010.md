# Reviewing Criteria When Requirements, Teams, or Environments Change

## 1. Quality Criteria Must Keep Pace with Software Context

A quality criterion may fit cleanly when a system serves one customer segment, runs in a single data center, and is owned by one small team. Years later, the product expands to new markets, processes more sensitive data, runs on a new platform, and is built by multiple teams. At that point, some old criteria remain essential, some must tighten, some need new measurement methods, and others become obsolete.

Without periodic review, teams keep enforcing thresholds and processes built for a vanished context. Quality gates end up blocking safe changes over outdated rules—or letting risky changes pass because criteria miss new requirements.

In the `CODE_QUALITY_FUNDAMENTALS` module, the goal is **understanding the properties that determine whether source code is reliable, understandable, and easy to change**. Inside the **Continuous Improvement** chapter, this lesson covers **reviewing criteria when requirements, teams, or environments change**.

Quality criteria are conditions or expectations used to judge a product and its engineering process. They span correctness, security, reliability, performance, testability, maintainability, compatibility, documentation, review workflows, and release readiness.

Reviewing criteria is not simply raising every threshold, piling on checks, or swapping in a shiny tool. It is a structured process to determine:

1. What context shifted, and what evidence shows that shift matters?
2. Do current criteria still protect the right risks and goals?
3. Which criteria need adding, re-measuring, threshold tuning, or retiring?
4. Who owns the decision and who must be consulted?
5. When do updated criteria take effect, over which scope, and how will they be verified?

After this lesson, you can spot triggers for review, analyze impacts of shifting requirements, teams, and environments, separate enduring principles from context-bound thresholds, update quality gates under control, and monitor whether updated criteria improve real outcomes.

## 2. Why Do Criteria Become Outdated?

Criteria rest on underlying assumptions. For example:

- Users live mainly in one region and pay in one currency.
- Data stays inside an internal corporate network.
- One team owns the entire service.
- Daily load is a few thousand requests, not millions.
- Releases deploy inside scheduled maintenance windows.
- An API serves only one client updated in lockstep.
- Data regulations and legal obligations have not changed.

When assumptions break, criteria built on them lose validity. Checking average latency may catch regressions at low volume, yet once traffic grows across regions, regional p95/p99 and error rates reflect real user experience much better.

### 2.1. Wrong Criteria Cause Two Kinds of Harm

| Problem | Manifestation | Consequence |
| --- | --- | --- |
| **Missing criteria** | Fails to check new risks like multi-region data or new API consumers | Changes pass gates despite violating current needs |
| **Outdated or overly tight criteria** | Thresholds tied to old load, stale checks, or noisy false positives | Slow feedback, bypasses, wasted effort, eroding gate trust |
| **Vague criteria** | Unclear measurement, scope, denominator, or approver | Teams interpret differently; results cannot compare |
| **Unowned criteria** | Nobody updates rules when product or tech shifts | Stale waivers linger; quality debt grows |
| **Outcome-detached criteria** | Teams chase scores while ignoring real bugs | Metrics improve without actual quality gains |

### 2.2. Criteria Are Not Immutable Truths

Enduring principles—protecting data, avoiding corrupted transactions, honoring committed contracts—must stay stable. Yet how we measure them, thresholds, tooling, and workflows may need adjustment.

For instance, "never leak secrets" stays vital. Scanners, scan locations, false-positive triage, and remediation flows evolve as new artifact types appear.

### 2.3. Do Not Change Criteria Just Because a New Tool Arrived

A newer scanner may flag far more findings, yet that does not mean gates should suddenly block every new warning. Compare scope, severity mapping, precision, false positives, and operational burden before revising policies.

## 3. Three Change Drivers That Trigger Criteria Reviews

The three primary drivers are **requirements, teams, and environments**—which often interact. External regulations, partner contracts, and security policies also trigger reviews.

| Driver | Example change | Criteria likely affected |
| --- | --- | --- |
| **Product/business requirements** | New markets, data types, user roles, API consumers, or SLAs | Correctness, privacy, security, compatibility, availability |
| **Teams and organization** | Splitting service across teams, ownership shifts, faster onboarding, new on-call model | Code ownership, reviews, testability, docs, CI feedback |
| **Technical/operational environment** | Cloud migration, DB swap, traffic growth, multi-region, JDK/vendor shift | Performance, resilience, observability, migrations, deploy, resource limits |
| **External constraints** | Regulatory changes, partner agreements, security standards | Audit, retention, access control, compliance evidence, release sign-off |

Not every minor tweak justifies a full-scale audit. Focus on criteria causally linked to the change and assumptions it invalidates.

## 4. When Requirements Shift, Review Value and Contract Criteria

New requirements redefine what counts as "correct." An API built for one local currency may need multi-currency support. A screen built for one role may need tenant-scoped permissions. An internal service may become a partner-facing integration.

### 4.1. Questions to Ask

- Which new users or systems will call this capability?
- Are new data types, units, formats, or states introduced?
- Do API, event, file, or database schemas change?
- Are there new latency, availability, or retention targets?
- Does it touch sensitive data, children's data, location data, or new jurisdictions?
- Which legacy behaviors must remain supported?
- Are audit trails, traceability, or decision explainability required?
- What happens if new requirements collide with current technical limits?

### 4.2. Example: Moving from Single Currency to Multi-Currency

Originally, orders priced solely in VND. Criteria might check:

- Totals stored in agreed minor units.
- Arithmetic cannot overflow.
- Fees and discounts follow defined rounding rules.
- Tests cover below, at, and above thresholds.

Adding USD, EUR, and VND renders old criteria insufficient. Expand review to verify:

- Currency codes store alongside monetary amounts.
- Different currencies are never added without conversion.
- Exchange rates carry defined sources, effective timestamps, and precision.
- Rounding rules adapt to currency and business rules.
- Serialization preserves currency fields end-to-end.
- Historical reports retain past semantics accurately.

The principle "accurate monetary math" persists, yet verification criteria expand across the richer domain.

### 4.3. Distinguish Scope Reduction from Lowering Standards

To launch faster, teams may phase rollouts or trim feature scope. Never use speed as an excuse to drop criteria protecting data integrity, access control, or financial correctness. Record any accepted risks explicitly alongside authorized sign-off.

## 5. When Teams Change, Criteria Must Reflect New Workflows

Teams are part of the software delivery system. As headcount grows, ownership fragments, or turnover rises, how changes are understood, reviewed, tested, and operated shifts too.

### 5.1. From One Team to Multiple Teams Sharing Components

One small team relies on implicit conventions and desk conversations. When multiple teams edit APIs or events, verbal assumptions fail.

Additional criteria may include:

- Explicit API and event contracts/versioning.
- Consumer owner sign-off on breaking changes.
- Multi-version backward-compatible schema migration plans.
- Published module ownership and on-call rotations.
- Runbooks and debugging docs usable by peer teams.
- Reproducible, consistent CI results.
- Recorded architectural decisions for cross-team impacts.

### 5.2. Rapid Growth or Many Newcomers

New hires cannot guess unwritten conventions. Onboarding criteria reviews often uncover needs for:

- Local build/test setup guides.
- Coding conventions and error-handling norms.
- Good test examples and review checklists.
- Architecture overviews clear enough to locate owners.
- Incident response and rollback playbooks.
- Docs explaining non-obvious design choices.

Keep docs focused: require documentation where newcomers need contracts, boundaries, or operational procedures—not mandatory boilerplate on every class.

### 5.3. Shifting Expertise or Operational Responsibility

If a team moves from writing code to owning production too, criteria must cover observability, alerts, SLOs, and runbooks. If handling sensitive data, security and privacy reviews need domain-qualified reviewers.

One PR approver cannot cover every specialty. Define which changes require domain owners, security reviewers, database owners, or operations sign-off.

### 5.4. Do Not Use Criteria to Blame Individuals

If tests flake due to unstable CI runners, telling developers to "be more careful" solves nothing. If reviews drag due to vague ownership, adding another approval gate makes things worse. Criteria reviews fix **systemic workflow bottlenecks**, not scapegoat individuals.

## 6. When Technical Environments Shift, Verify Operational Assumptions

Environments span runtimes, infrastructure, networks, databases, build tools, vendors, load profiles, data shapes, and deployment mechanisms. Moving environments alters failure modes and resource bounds even when business logic stays untouched.

### 6.1. Common Environment Shifts

| Change | Assumptions likely broken | Criteria to review |
| --- | --- | --- |
| VMs to containers | Filesystem persistence, process lifetime, resource caps | Shutdown hooks, health checks, CPU/memory limits, graceful exit |
| Database migration | Transactions, isolation, query plans, type semantics | Integration tests, consistency, migrations, performance |
| Multi-region rollout | Network latency, replication lag, data residency | Availability, consistency, routing, privacy |
| Traffic surge | Queues, connection pools, caches, storage under pressure | Load tests, p95/p99, throughput, backpressure |
| JDK/runtime upgrade | Behavior quirks, dependency compatibility, security defaults | Build matrix, regression suites, static/security scans |
| Cloud/vendor switch | IAM, network policy, failure modes, observability | Access control, resilience, backup/restore, audit |
| Legacy mobile clients | Clients cannot update in sync with backend | API compatibility, schema evolution, deprecation |
| CI runner swap | Caching, toolchains, concurrency, filesystem layout | Reproducible builds, test isolation, artifact provenance |

### 6.2. Example: Single Instance to Multi-Instance

An older app stores login sessions in process memory. On one instance, manual tests pass fine. Behind a load balancer with multiple instances, subsequent requests hit another instance and lose session state.

Criteria to revisit:

- Which state is permitted in local memory?
- Must sessions move to shared stores or stateless tokens?
- Do retries or sticky sessions create limits?
- Do tests exercise multi-instance setups?
- Are rolling deployments session-compatible across versions?
- What happens when an instance restarts?

This shows how an infra shift exposes hidden code assumptions and outgrows old criteria.

### 6.3. Re-measure Baselines in the New Environment

Never transplant a latency threshold from an old environment onto a new one with different load, measurement points, or topology. Instead:

1. Lock representative workloads and scenarios.
2. Define metrics, measurement points, and watch windows.
3. Capture baseline in the new environment.
4. Calibrate against user expectations and SLOs.
5. Add sensible safety margins.
6. Re-verify as traffic and architecture evolve.

Re-baselining does not excuse worse user performance—benchmark against product commitments and real user impact.

## 7. Separate Enduring Principles from Context-Bound Thresholds

This distinction prevents reactive, emotional policy swings.

| Criterion type | Example | Handling when context changes |
| --- | --- | --- |
| **Principle / invariant** | Never leak secrets; never double-charge; enforce data access boundaries | Keep goal intact; update enforcement and evidence |
| **Committed contract** | API fields, event schemas, supported client behavior | Change only via versioning/migration workflows |
| **Measurement threshold** | p95 latency, error budgets, diff coverage | Re-measure and adjust with evidence |
| **Verification method** | Scanners, test frameworks, static analysis rules | Evaluate precision, coverage, and replacements |
| **Org workflow** | Approval counts, owners, release cadence | Update to match ownership and risk |
| **Improvement goals** | Cut flaky tests, shorten feedback loops | Track trends and update roadmaps |

For example, "no duplicate charges" is an invariant. Processing-time SLA thresholds may shift with business agreements, yet never justify dropping idempotency.

### 7.1. Do Not Confuse Criteria with Tools

"Run Tool X" is a method; "block releases carrying vulnerable dependencies above risk threshold" is the criterion. If Tool X goes stale, swap tools while keeping the risk goal intact and proving equivalent coverage.

### 7.2. State Scope Conditions Explicitly

Criteria meant only for public APIs, sensitive-data modules, or latency-critical paths must state exact boundaries. Otherwise teams either over-apply heavy rules everywhere or miss critical modules.

## 8. A Systematic Criteria-Review Process

Apply this workflow for substantial product, team, or environment changes.

### Step 1 — Log the Trigger and Context Shift

State what changed, since when, and confirming evidence—e.g., expanding to a new region, going multi-region, or adding three consumer teams to an API.

### Step 2 — Identify Affected Assumptions

List assumptions about users, data, load, callers, ownership, environment, and process. Mark which still hold, broke, or need checking.

### Step 3 — Map Related Criteria

Locate existing criteria touched by the shift and classify them:

- Still valid.
- Needs clearer scope/definitions.
- Needs updated measurement or thresholds.
- Needs new additions.
- Ready to retire (goal obsolete).
- Insufficient evidence to decide yet.

### Step 4 — Assess Risk and Consequences

Consider likelihood, impact, detectability, and recoverability. Avoid fabricating exact numbers when data is sparse; state assumptions and uncertainty explicitly.

### Step 5 — Propose Verifiable Updates

Each proposal needs goal, scope, measurement method, threshold, evidence source, owner, and effective date. Threshold changes must cite supporting data.

### Step 6 — Consult the Right Stakeholders

Include domain owners, developers, testers, security/privacy, platform/ops, or consumer teams based on risk. Not every role belongs in every review.

### Step 7 — Trial in Advisory Mode Where Appropriate

Before making a new check blocking, run it advisory to measure false positives, duration, and impact. Never delay mandatory protections for severe risks just to watch—put interim controls in place immediately.

### Step 8 — Approve and Document Decisions

Record what stays, changes, adds, or retires; rationale; risk sign-off; effective date; transition window; and review triggers.

### Step 9 — Update Tooling and Guidance

Sync quality gates, CI, checklists, runbooks, and docs. Ensure `pending` or `unknown` states never count as `pass`.

### Step 10 — Re-measure After Adoption

Watch false positives, feedback duration, escaped bugs, incidents, runtime cost, and developer experience. Tune policy if real results diverge from expectations.

```mermaid
flowchart TD
    A[Trigger: requirement, team, or env shift] --> B[Gather evidence and old assumptions]
    B --> C[Map related criteria]
    C --> D{Still fit for purpose?}
    D -->|Yes| E[Keep and confirm scope]
    D -->|Unclear| F[Clarify definitions and metrics]
    D -->|No| G[Propose additions, tuning, or retirement]
    E --> H[Consult appropriate owners]
    F --> H
    G --> H
    H --> I[Pilot and assess impact]
    I --> J[Approve, log decision, and set timeline]
    J --> K[Update gates, guides, and tools]
    K --> L[Measure outcomes and schedule next review]
```

## 9. Write Criteria Clear Enough for Consistent Application

"System must be fast" fails as a quality gate. "Order-creation endpoint p95 under 400 ms on workload X, measured at gateway over 15-minute windows excluding client render time" is far clearer, yet still needs environment, sample size, and load bounds.

A criterion record should capture:

| Field | Question answered |
| --- | --- |
| **ID / name** | Can teams reference it unambiguously? |
| **Goal** | Which risk or value does it protect? |
| **Scope** | Which modules, APIs, data, environments, or change types? |
| **Definition** | Exact meaning of terms and metrics? |
| **Measurement / evidence** | Which tool, test, query, log, or review supplies proof? |
| **Threshold / outcome** | Exact rules for pass, fail, warning, and unknown? |
| **Owner** | Who maintains the criterion? |
| **Exceptions** | Who approves, within what scope and expiry? |
| **Effective date / version** | Active from when and for which versions? |
| **Next review** | Which event or date triggers reassessment? |

### 9.1. Example of a Well-Written Criterion

**ID:** API-COMPAT-01  
**Goal:** Keep supported clients working across service upgrades.  
**Scope:** Checkout public REST APIs and event schemas.  
**Condition:** Changes must not remove or alter semantics of fields used by supported consumers without an approved versioning and migration plan.  
**Evidence:** Contract tests, schema diffs, and consumer inventory.  
**Decision:** Blocking on unapproved breaking changes; advisory on backward-compatible field additions needing doc updates.  
**Owner:** API owner jointly with consumer owners.  
**Exceptions:** Requires rationale, consumer list, migration deadline, and risk-owner sign-off.  
**Review trigger:** New consumer onboarded, version EOL reached, or protocol change.

This illustrates structure, not a universal default policy. Supported version windows must be set by the organization.

## 10. Versioning Criteria and Effective Dates

When criteria evolve, teams must know which rules apply to a given PR, release, or running system. Without effective milestones, two teams may judge the same change under conflicting rulebooks.

### 10.1. Separate Decision Date, Effective Date, and Transition Window

- **Decision date:** when owners approve the criteria update.
- **Effective date:** when the criterion becomes official policy.
- **Transition window:** period for updating tooling, tests, docs, or data.
- **Expiration date:** when legacy rules or waivers cease applying.

A critical data-protection rule may take effect immediately. Coverage threshold shifts or performance metric updates may need transition windows to update pipelines and baselines.

### 10.2. Keep Decision History

Never overwrite old rationale silently. History answers:

- Why was that threshold chosen?
- What context existed then?
- Which data triggered the change?
- Did old criteria cause bugs or false positives?
- Who accepted interim risks during transitions?

Store via decision records or repo commit history so reviewers can reconstruct which policy governed any historical release.

### 10.3. Avoid Conflicting Rulebooks

During transitions, specify which teams follow old vs. new policies and how aggregate reporting handles both. If CI blocks on a new rule while review checklists teach the old one, developers face contradictions.

## 11. Tune Thresholds with Data, Not Gut Feel

Thresholds are easiest to tweak arbitrarily—e.g., 80% coverage, p95 under 300 ms, zero high findings, build under 10 minutes. Numbers mean something only when linked to what they protect and how they measure it.

### 11.1. Data to Check Before Shifting Thresholds

- Historical baselines by module and time.
- Workload, traffic, environment, and sample counts.
- p50/p95/p99 distributions instead of averages alone.
- Verified false-positive / false-negative rates.
- Valid changes wrongly blocked by the gate.
- Post-merge/release escaped defects.
- Time, runner, and triage costs.
- Consequences of missing the threshold.

### 11.2. Do Not Relax Thresholds Merely to Cut Failures

Frequent gate failures can stem from:

- Outdated thresholds.
- Noisy measurement environments.
- Flaky tests.
- Tool false positives.
- Genuine code degradation.
- Shifted workloads.

Each root cause demands a different fix. Loosening caps blindly discards real warning signals.

### 11.3. Do Not Tighten Thresholds Just to Look Strict

Overly tight thresholds encourage weak tests, finding suppressions, or awkward PR splits. Tighten only when goals and evidence prove the tougher bar is feasible, accurately measured, and actually lowers risk.

### 11.4. Tier Thresholds When Risk Differs

A payment endpoint and a static-content page do not need identical latency targets or review requirements. Tailor criteria by criticality, data sensitivity, and workload type—keeping boundaries crisp so sensitive paths never slip into weaker tiers.

## 12. Pilot New Criteria Before Broad Enforcement

When unsure if a new criterion yields clean signals, run it in advisory mode or limited scope to measure precision and cost.

### 12.1. Advisory Mode

Over a defined window:

- Run the check without blocking merges.
- Log findings, false positives, and runtimes.
- Cross-check findings against actual reviews or incidents.
- Identify impacted module groups.
- Ask developers whether diagnostics are actionable.

Advisory mode works for safely testable criteria. Never use it to stall mandatory security, privacy, or legal obligations.

### 12.2. Module or Team Pilots

Pick an area with clear ownership and representative traits. Set pilot window, success criteria, and stop triggers. Expand in steps if effective; adjust rules or measurement if not.

### 12.3. Test Pass, Fail, and Unknown Paths

Verify every new check across at least three states:

- **Pass:** compliant change passes cleanly.
- **Fail:** violating change blocks with accurate diagnostics.
- **Unknown/unavailable:** tool or data unavailable—system must never report pass falsely.

If a scanner times out yet the pipeline stays green, the gate aggregation logic itself is flawed.

## 13. Anti-Patterns in Criteria Reviews

| Anti-pattern | Manifestation | Correction |
| --- | --- | --- |
| **Calendar-only reviews without real triggers** | Periodic meetings updating docs mechanically | Tie reviews to product shifts, incidents, and env changes |
| **Tightening everything at once** | Coverage, lint, perf, and approvals all raised ungrounded | Change one criterion at a time and measure impact |
| **Relaxing gates to keep CI green** | Deleting rules whenever failures spike | Triage causes and preserve critical risk guards |
| **Unowned checks** | Findings pile up with nobody acting | Assign owners, remediation SLAs, and escalation |
| **Consulting developers only** | Ignoring users, ops, security, or consumers | Include relevant stakeholders per scope |
| **Relying on one composite score** | High overall score masks severe security gaps | Keep non-negotiable guardrails independent |
| **Unversioned policies** | Unclear which criteria governed a release | Track versions and effective dates |
| **Permanent waivers** | Exceptions become standard workflow | Enforce expiry, owner, and periodic review |
| **Treating tools as criteria** | "Must run Tool X" with unclear risk objective | Define outcomes; tools stay interchangeable |
| **Blaming individuals** | Demanding developer caution while ignoring flaky CI | Fix workflow, environment, and feedback loops |
| **Ignoring legacy consumers** | Breaking APIs/schemas without checking active clients | Maintain consumer inventory and compatibility tests |
| **Never measuring post-change** | Policy updated and forgotten | Monitor outcomes and schedule follow-up review |

## 14. Evaluating Effectiveness After Updating Criteria

A review ends only when you know what the change produced—not merely when docs and pipelines were edited.

### 14.1. Signals to Monitor

| Signal | Question |
| --- | --- |
| Escaped defects | Do new criteria catch risks earlier before release? |
| False positives | Are valid changes blocked too often? |
| Feedback time | Do developers get results faster or slower? |
| Waivers/bypasses | Are any criteria unrealistic or unclear? |
| Finding resolution rate | Are owners and fix paths working? |
| Incidents and rollbacks | Did target risks decline after updates? |
| CI/operational cost | Are check costs proportionate to gains? |
| Consumer/team feedback | Are contracts and collaboration clearer? |

### 14.2. Do Not Blame Every Incident on Quality Gates

Incidents stem from design, config, operations, data, or external events. Ask whether a criterion could realistically detect or mitigate the issue instead of reflexively adding a gate after every outage.

### 14.3. Watch for Unintended Consequences

A strict new gate might slow releases, push developers into huge batched PRs, or delay urgent security patches. Track both gains and side effects to avoid one-dimensional optimization.

## 15. Comprehensive Example: Criteria Review for Checkout Service

### Initial Context

A checkout service serves one market, is owned by one team, and runs in one single-region cluster. Current criteria:

- Unit tests for pricing and shipping math.
- Build and static analysis on pull requests.
- Contract tests for one web app.
- p95 latency under 500 ms on defined workload.
- One owner review for business-logic edits.
- Deployment inside maintenance windows.

### New Context

Later, the product adds new markets, mobile clients, and external partners; platform moves the service multi-region; a second team takes ownership of APIs and event integrations.

### Review by Change Area

| Shift | Old criterion | Updates to consider |
| --- | --- | --- |
| Multi-currency | VND unit tests | Currency-aware tests, rounding, exchange-rate provenance |
| Mobile/partner clients | Single contract test | Consumer inventory, API versioning, multi-consumer contract tests |
| Multi-region | Single-region p95 | Regional latency, replication lag, failover, data residency |
| Multiple teams | Single owner review | Code ownership, consumer approval on breaking changes |
| Continuous deploy | Maintenance windows | Rolling compatibility, migrations, rollback/forward-fix |
| Multi-market data | Single retention rule | Data classification, retention, access by jurisdiction |

### Do Not Auto-Change Every Threshold

Do not automatically slash p95 from 500 ms to 300 ms just because the service went multi-region. Measure the new workload, check user commitments, and distinguish intra-region vs. cross-region latency. Different endpoints may need distinct targets.

### Pre-Enforcement Evidence

- Run regional baselines with representative workloads.
- Verify web, mobile, and partner consumer contracts.
- Test migrations with old and new versions running side by side.
- Test failover and measure replication lag.
- Review regional access controls and retention rules.
- Run advisory checks for safely testable additions before switching to blocking.
- Record owners, effective dates, and legacy client support deadlines.

This example shows review starting from **context shifts**, then updating relevant criteria backed by concrete evidence. Many old criteria retain their goal while expanding scope or verification methods.

## 16. Criteria Review Checklist

1. **Is the trigger clear?** Which requirement, team, environment, or external constraint shifted?
2. **What evidence confirms the shift?** Roadmaps, traffic, incidents, new consumers, migrations, or regulations?
3. **Which old assumptions broke?** Users, data, load, ownership, runtime, or process?
4. **Which criteria still fit?** Should goals and measurement stay unchanged?
5. **Which criteria are missing or stale?** Are new risks unguarded?
6. **Are principles separated from thresholds?** What stays invariant vs. baseline-dependent?
7. **Is scope explicit?** Modules, APIs, environments, data classes, and versions?
8. **Are metrics defined?** Denominators, windows, workloads, and sources?
9. **Are thresholds evidence-backed?** Baselines and consequences of breach?
10. **Were the right stakeholders consulted?** Domain, security, platform, ops, and consumer owners?
11. **Are exceptions bounded?** Rationale, approver, expiry, and mitigations?
12. **Do changes carry versions/effective dates?** Transition window defined?
13. **Do gates handle `unknown` properly?** Unrun checks never pass silently?
14. **Is an advisory/pilot plan appropriate?** Success criteria and stop triggers set?
15. **Are tools and docs synced?** CI, checklists, runbooks, and docs reflect one policy?
16. **How will post-update results be measured?** False positives, feedback time, incidents, cost, and waivers?
17. **Who owns the next review?** Clear trigger or review date set?

## 17. Case-Study Exercises

### Case 1 — Entering New Markets

An app serving one country expands to three more countries. List assumptions around currency, timezone, privacy, retention, APIs, and operations likely to break. Pick criteria to keep, add, or adjust, and define required pre-release evidence.

### Case 2 — One Team Splitting into Three

A service previously owned by one team splits across checkout, payment, and fulfillment teams. Review criteria for ownership, API/event contracts, reviews, tests, on-call, and runbooks. Separate technical criteria from coordination workflows.

### Case 3 — Single-Region to Multi-Region

A service moves multi-region for higher availability. Identify assumptions on latency, consistency, failover, data residency, and observability needing re-measurement. Propose a pilot and rollout criteria.

### Case 4 — Unsuited Coverage Threshold

A repository carries a low baseline coverage due to legacy modules. The team wants to jump the gate from 60% to 85% immediately. Analyze risks, design diff-based criteria on changed code, mark critical areas needing strict protection, and outline a baseline reduction path.

### Case 5 — New Scanner Spiking Findings

A new scanner reports triple the findings of the old tool. Define how to compare scope, severity, false positives, and exploitability. Propose an advisory period, blocking thresholds, and historical tracking.

### Case 6 — SLA Upgrade

Customers sign a tighter availability and latency SLA. Translate commitments into SLIs/SLOs, specifying windows, percentiles, error budgets, and release guardrails. Name metrics that cannot substitute for one another.

### Case 7 — New Team Lacking Operational Knowledge

A team inherits service ownership without knowing rollback, migrations, or incident handling. Review criteria for onboarding, docs, deploy readiness, and on-call. Specify practical drills proving readiness.

### Case 8 — New Criteria Slowing Releases

After adding three blocking checks, PR times jump from 15 to 70 minutes and developers start batching huge PRs. Analyze false positives, execution ordering, checks movable to other tiers, and risks of loosening gates.

### Case 9 — API with Legacy Consumers

A partner cannot upgrade clients for six months. The team wants to change schemas to simplify code. Define compatibility criteria, migration windows, consumer-version telemetry, and end-of-support triggers.

### Case 10 — Post-Incident Review

An incident leaked data due to overly broad service-account permissions. Build a post-incident process updating criteria for access reviews, least privilege, secret rotation, auditing, and testing. Separate fixing the root cause from adding checks detecting future violations.

For each case, present: **context shift → affected assumptions → keep/modify/add/retire criteria → evidence & thresholds → owner & effective date → outcome measurement**.

## 18. Key Takeaways

- **Quality criteria must evolve with context.** Shifting requirements, teams, environments, and external constraints invalidate old assumptions.
- **Reviews start from triggers and evidence**, not a desire for more checks or prettier dashboards.
- **Separate principles from thresholds and tools.** Invariants like data protection stay fixed; metrics, tools, and thresholds adapt under control.
- **New requirements alter contracts and risks.** Multi-currency, new consumers, and sensitive data require matching verification criteria.
- **Team shifts reshape ownership and knowledge-sharing needs.** Reviews, API contracts, runbooks, and on-call must fit new collaboration boundaries.
- **New environments bring new baselines and failure modes.** Multi-region, containers, databases, and runtimes expose hidden assumptions.
- **Every criterion needs crisp scope, measurement, thresholds, evidence, and ownership.** Otherwise teams apply rules inconsistently.
- **Version criteria with effective dates.** Keep history, transition windows, and time-boxed exceptions.
- **Pilot before broad rollout when safe.** Advisory runs and pilots catch false positives, without delaying urgent mandatory guards against severe risks.
- **Measure results post-update.** Watch escaped defects, false positives, feedback time, waivers, incidents, and ops cost.
- **Never use criteria to blame or game metrics.** Improve the entire delivery system, tooling, and ownership.

Reviewing criteria is part of continuous improvement: **when context shifts, re-examine assumptions, update acceptance conditions with evidence, and measure whether updated rules protect the right goals**. That keeps source code and engineering workflows reliable, understandable, and easy to change in evolving reality.
