# Allocating Resources Across New Development, Operations, and Toil Reduction

> **Chapter:** Operating Model  
> **Module context:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — designing an Internal Developer Platform as an internal product that enables developers to self-create services, provision resources, and deploy through standard paths. The platform includes a service catalog, templates, self-service APIs, guardrails, shared infrastructure, operations, and developer experience measurement.  
> **Focus:** Building a model to allocate people, time, budget, and capacity across developing new capabilities, operating existing services, and reducing toil; turning demand into a prioritized portfolio with WIP limits, owners, outcomes, and review mechanisms.  
> **Convention:** Capacity ratios, hours, and numbers in this lesson are hypothetical examples. Do not treat them as universal benchmarks; each organization must measure its own demand, on-call load, skill mix, and operational obligations.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish new development, routine operations, toil reduction, reliability/security work, and technical debt.
2. Determine actual available capacity after subtracting leave, support, on-call, meetings, and interrupt work.
3. Forecast demand from the product roadmap, service lifecycle, incident history, and consumer feedback.
4. Choose a capacity allocation model: fixed allocation, capacity pools, quarterly bets, or dynamic allocation.
5. Prioritize work based on developer impact, risk, toil, reliability, strategic fit, and maintenance cost.
6. Define toil, measure repetitive effort, and identify automation opportunities.
7. Calculate automation benefit using time saved, error reduction, frequency, and lifecycle cost.
8. Balance feature delivery, operational health, and toil reduction without letting one workstream crowd out the rest.
9. Manage interrupt budgets, WIP limits, on-call rotations, and protected engineering time.
10. Build a capacity plan by team, capability, skill, and support tier.
11. Connect resource allocation with budgets, cloud costs, FinOps, and funding models.
12. Establish quarterly planning, mid-cycle reviews, and adjustment mechanisms when incidents or demand shift.
13. Measure effectiveness through delivery outcomes, service health, toil hours, automation adoption, and developer experience.
14. Apply the model to a case study of a platform team with a large backlog and high on-call load.
15. Build a checklist to turn resource allocation into a recurring operational practice.

## 1. Why Deliberate Resource Allocation Matters

A platform team often faces competing demands simultaneously:
- Adding a template for a new runtime.
- Fixing a broken provisioning workflow.
- Upgrading a Kubernetes/provider integration.
- Handling a production incident.
- Automating a permission grant still done manually.
- Updating documentation and migration guides.
- Reducing time spent on repetitive tickets.
- Patching vulnerabilities or satisfying audit requirements.
- Building dashboards to measure developer experience.

Without a capacity model, work is dictated by whoever messages loudest, the latest incident, or the nearest deadline. As a result, roadmaps thrash constantly, reliability work gets delayed, toil piles up, and engineers lack time to improve systems.

Resource allocation answers:
- How much real capacity does the team have?
- How much capacity must be reserved for operations and support?
- How much should be invested in new capabilities?
- Which toil should be eliminated first?
- Which work is mandatory due to security/reliability/compliance?
- Who decides trade-offs?
- When incidents spike, which work gets deferred?
- How do we know investments produced outcomes?

### 1.1. Three Core Workstreams

| Workstream | Purpose | Example |
| --- | --- | --- |
| Build / develop | Create or expand product value | New template, self-service API, catalog capability |
| Run / operate | Keep existing services healthy and supported | On-call, incidents, patching, provider upgrades |
| Improve / reduce toil | Cut repetitive manual work and boost self-service | Automate access requests, reconcile resources, docs-as-code |

These three workstreams are not strictly independent. A new capability can reduce toil; an incident can drive a reliability improvement; an automation tool requires ongoing operations and maintenance after release.

### 1.2. Do Not Allocate Solely by Ticket Count

Ticket volume fails to capture:
- Criticality.
- Effort per request.
- How often an action repeats.
- Context-switching overhead.
- Risk of inaction.
- Long-term value of automation.
- Unrecorded work such as manual coordination or on-call follow-up.

Combine demand data, service health, product strategy, and engineering judgment.

## 2. Classifying Demand Before Splitting Capacity

A sound backlog separates work types so fundamentally different activities are not compared apples-to-oranges.

### 2.1. Build: Developing New Capabilities

Examples:
- Service catalog search and ownership view.
- Templates for new service frameworks.
- Self-service database/queue provisioning.
- Deployment promotion workflows.
- Policy feedback in the portal.
- Developer onboarding journeys.
- Resource lifecycle APIs.

Build work usually targets a product outcome and breaks down into discovery, design, implementation, validation, and rollout.

### 2.2. Run: Operating Existing Services

Examples:
- On-call and incident response.
- Support tickets and developer assistance.
- Monitoring/alert tuning.
- Certificate rotation.
- Provider maintenance.
- Backup/restore drills.
- Capacity management.
- Access reviews.
- Routine upgrades and operational handoffs.

Run work is a continuous obligation of a service owner. It cannot be treated as whatever happens to be left over after the roadmap.

### 2.3. Toil Reduction: Eliminating Repetitive Work

Examples:
- Automated policy-compliant namespace creation.
- Automated catalog metadata reconciliation.
- Automated detection of orphaned resources.
- Automated lifecycle certificate rotation.
- Automated generation of support evidence bundles.
- Automated template compatibility checks.
- Automated request classification and routing.

Toil reduction invests today to cut future recurring effort. Measure both implementation effort and ongoing automation maintenance cost.

### 2.4. Reliability, Security, and Compliance

Some work does not directly ship features yet protects service delivery:
- SLO/error budget remediation.
- Disaster recovery.
- Security vulnerability remediation.
- IAM/secret hardening.
- Tenant isolation.
- Audit evidence.
- Dependency upgrades.
- Capacity/resilience improvements.

Items with legal, security, or high-risk deadlines require hard gates and should not compete like ordinary features.

### 2.5. Technical Debt and Enablement

- Refactoring to reduce change failure rates.
- Upgrading frameworks/platform runtimes.
- Improving test infrastructure.
- Documentation and training.
- Building tooling for contributor teams.
- Standardizing interfaces and contracts.

Technical debt should be framed by its present impact: slower delivery, rising incidents, painful upgrades, or high operating costs.

### 2.6. Unified Taxonomy

| Category | Suggested code | Deferrable? | Evidence |
| --- | --- | --- | --- |
| Product development | `BUILD` | Per roadmap/impact | Product outcome |
| Operations/support | `RUN` | Only within service risk limits | Ticket/on-call demand |
| Toil reduction | `TOIL` | Can be prioritized, but track toil growth | Time/frequency/error data |
| Reliability | `RELIABILITY` | Per SLO/error budget/risk | SLI/incidents |
| Security/compliance | `SECURITY` | Per risk/deadline authority | Findings/control evidence |
| Technical debt | `TECH_DEBT` | Per impact and risk | Change/maintenance cost |
| Enablement/docs | `ENABLEMENT` | Per adoption/friction | Developer feedback |

Each work item should have one primary category and may link to multiple outcomes. Never tag one item across multiple categories to inflate capacity reports.

## 3. Calculating Real Capacity

### 3.1. Headcount Does Not Equal Engineering Capacity

For example, having 8 engineers does not mean 8 × 40 = 320 hours per week are available for roadmap work.

Subtract:
- Leave/holidays.
- On-call and incident response.
- Support intake.
- Meetings/planning/reviews.
- Training/onboarding.
- Cross-team coordination.
- Operational maintenance.
- Context switching and handoffs.

### 3.2. Capacity Formula

A simple model can be used:

\[
C_{\text{available}} =
C_{\text{gross}}
- C_{\text{leave}}
- C_{\text{support}}
- C_{\text{on-call}}
- C_{\text{meetings}}
- C_{\text{fixed operations}}
\]

Where:
- Gross capacity is theoretical working hours.
- Leave covers vacations/holidays.
- Support/on-call covers interrupt demand.
- Meetings cover necessary coordination time.
- Fixed operations cover known recurring duties.

The remainder is the capacity available to commit to roadmap, toil reduction, and improvements.

### 3.3. Weekly Capacity Calculation Example

Suppose a team has 6 engineers at 40 hours per person per week:

| Component | Hours/week |
| --- | ---: |
| Gross capacity | 240 |
| Leave/training buffer | 12 |
| Meetings/coordination | 30 |
| On-call and incident reserve | 36 |
| Routine operations/support | 42 |
| **Available for planned engineering** | **120** |

The team has 240 gross hours, yet only 120 hours for planned engineering in this example. Planning a roadmap around 240 hours creates unrealistic commitments.

### 3.4. Use Historical Data

Estimate support/on-call using:
- Incident hours by severity.
- Page volume and after-hours load.
- Ticket effort, not just ticket counts.
- Routine maintenance hours.
- Provider/change windows.
- Time spent on handoffs.
- Unplanned work per sprint/quarter.

Use rolling averages and inspect peak periods. Long-term averages can mask a quarter hit by major incidents.

### 3.5. Capacity by Skill

Not all hours are fungible:
- An engineer versed in provider adapters cannot instantly replace an IAM specialist.
- A Kubernetes operator may lack permissions for database recovery.
- Product discovery requires understanding developer journeys.
- Security reviews require reviewers with expertise and authority.

Plan capacity by skill/role to prevent plans that look sufficient in total hours while lacking people for critical tasks.

## 4. Choosing a Capacity Allocation Model

No single fixed ratio fits every platform team. The right model depends on maturity, incident load, product demand, and service tier.

### 4.1. Fixed Allocation

Pre-divide capacity across workstreams.

Illustrative example:
- 40% Build.
- 35% Run.
- 25% Toil/reliability improvements.

Advantages:
- Easy to plan.
- Protects improvement time.
- Prevents the roadmap from consuming all capacity.

Risks:
- Rigid when incidents spike.
- Percentages may diverge from real demand.
- Teams may optimize for quotas rather than outcomes.

### 4.2. Capacity Pools

Create pools:
- Product delivery pool.
- Operations/on-call pool.
- Reliability/security pool.
- Toil automation pool.
- Interrupt reserve.

Each pool has an owner and goal. Pools can adjust quarterly or when defined triggers fire.

### 4.3. Quarterly Bets

Instead of locking fixed percentages per feature:
1. Secure operational obligations.
2. Identify mandatory reliability/security must-dos.
3. Choose 2–4 product bets.
4. Choose toil reduction bets with clear ROI.
5. Hold a buffer for uncertainty.
6. Review mid-quarter.

Well suited when platform roadmaps require focus and involve many dependencies.

### 4.4. Dynamic Allocation

Adjust capacity based on signals:
- High error budget burn → increase reliability work.
- Rising incident volume → increase run capacity, lower build WIP.
- Toil hours above threshold → prioritize automation.
- Low adoption → invest in discovery/onboarding instead of adding features.
- Imminent provider deprecation → prioritize migration.

Dynamic allocation needs clear decision owners and triggers to avoid arbitrary shifts.

### 4.5. Hybrid Model

A practical approach:
- Run obligations are protected per support tier.
- Security/compliance work is reserved per risk/deadline.
- Build and toil work compete within planned capacity.
- An interrupt buffer absorbs unexpected demand.
- Quarterly reviews adjust ratios based on evidence.

~~~mermaid
flowchart TD
    A["Calculate gross team capacity"] --> B["Subtract leave, meetings and fixed duties"]
    B --> C["Reserve on-call, support and interrupt capacity"]
    C --> D["Identify mandatory risk and reliability work"]
    D --> E["Allocate remaining planned capacity"]
    E --> F["Build product bets"]
    E --> G["Toil reduction bets"]
    E --> H["Enablement and technical improvements"]
    F --> I["Review actual demand and outcomes"]
    G --> I
    H --> I
    I --> B
~~~

## 5. Designing a Capacity Allocation Policy

### 5.1. What the Policy Should Publish

- Capacity planning horizon.
- Work categories.
- How gross capacity is calculated.
- Support/on-call reserve.
- Interrupt budget.
- WIP limits.
- Prioritization criteria.
- Decision authority.
- Emergency reallocation rules.
- Review cadence.
- How deferred work is recorded.

### 5.2. Sample Allocation Policy

~~~yaml
apiVersion: platform.example.org/v1
kind: CapacityPolicy
metadata:
  team: platform-engineering
spec:
  planningHorizon: quarterly
  workstreams:
    - name: run
      intent: "Keep supported services healthy"
      reserveMode: historical-demand
    - name: build
      intent: "Deliver product roadmap outcomes"
      reserveMode: planned-capacity
    - name: toil
      intent: "Reduce repeated manual operational work"
      reserveMode: protected-investment
    - name: reliability-security
      intent: "Protect SLOs and reduce material risk"
      reserveMode: risk-based
  interruptBudget:
    reviewCadence: weekly
  wip:
    activeMajorBetsPerTeam: 3
  reallocation:
    authority: platform-engineering-manager
    reviewCadence: biweekly
~~~

This is an example policy structure, not a default configuration. Ratios, authorities, and triggers must be tailored to the organization.

### 5.3. Do Not Use Capacity Policy to Freeze All Change

Policy must permit emergency responses and evidence-backed adjustments. Still, every reallocation should record:
- Trigger/evidence.
- Affected work.
- Capacity moved from where to where.
- Decision owner.
- Expected duration.
- Review date.
- Roadmap impact.

## 6. Demand Forecasting and Intake

### 6.1. Sources of Demand

- Product roadmap and discovery.
- Service catalog gaps.
- Support tickets.
- Incident/postmortem actions.
- SLO/error budgets.
- Security findings.
- Provider deprecations.
- Capacity/cost forecasts.
- Developer interviews/surveys.
- Repeated manual operations.
- Technical debt reviews.

### 6.2. Distinguish Demand from Solution

Suppose a consumer asks to "add a restart database button." The real demand may be:
- Developers lack visibility into database health.
- No safe recovery workflow exists.
- Support response is slow.
- Runbooks are hard to find.

The solution could be a health view, guided diagnostics, or automated recovery. Intake must ask for the desired outcome before accepting a proposed solution.

### 6.3. Demand Intake Fields

- Requesting team/consumer.
- Affected service/capability.
- Problem and desired outcome.
- Number/frequency of affected users.
- Impact/severity.
- Evidence and workarounds.
- Risk/security/data impact.
- Reuse potential.
- Effort/skills/dependencies.
- Deadline/trigger.
- Proposed category.
- Owner and decision date.

### 6.4. Demand Classification Flow

~~~mermaid
flowchart TD
    A["New demand arrives"] --> B["Identify user problem and service scope"]
    B --> C{"Incident or security emergency?"}
    C -->|Yes| D["Incident/security process"]
    C -->|No| E["Classify BUILD / RUN / TOIL / RISK / DEBT"]
    E --> F["Estimate impact, frequency, effort and risk"]
    F --> G["Check owner, dependency and capacity"]
    G --> H{"Mandatory or high-risk work?"}
    H -->|Yes| I["Reserve capacity and schedule"]
    H -->|No| J["Prioritize against planned portfolio"]
    I --> K["Assign owner and review date"]
    J --> K
~~~

## 7. Prioritizing Across Build, Run, and Toil

### 7.1. Multi-Dimensional Prioritization

| Dimension | Question |
| --- | --- |
| User/developer impact | How many people are affected and to what extent? |
| Business criticality | Are production/revenue/operations impacted? |
| Risk reduction | Does it reduce security/reliability/compliance risk? |
| Frequency | How often does the issue repeat? |
| Toil saved | How many manual hours are eliminated? |
| Reuse | How many capabilities/teams share it? |
| Strategic fit | Does it serve product goals? |
| Effort | How much capacity and which skills are needed? |
| Maintenance | What is the post-release operating cost? |
| Time sensitivity | Is there a deadline/provider change? |

### 7.2. Hard Gates Before Scoring

Certain items must be handled by dedicated authority:
- Active security incidents.
- Critical vulnerabilities per risk policy.
- Data integrity threats.
- Imminent provider end-of-life.
- SLO breaches/error budget policies requiring remediation.
- Regulatory deadlines.
- Critical recovery gaps.

Hard gates do not mean skipping planning; record capacity and trade-offs.

### 7.3. Weighted Scoring Decision Aid

Example formula:

\[
Score =
\frac{
Impact \times 0.25 +
RiskReduction \times 0.25 +
Frequency \times 0.15 +
Reuse \times 0.15 +
StrategicFit \times 0.10 +
TimeSensitivity \times 0.10
}{
EffortFactor
}
\]

Scores must use consistent scales. Scoring only helps compare candidates of the same class; it does not replace hard gates, product judgment, or service ownership.

### 7.4. Comparing Features vs. Toil Reduction

A new feature can unlock a capability for many developers. Toil automation can free hundreds of hours per quarter and cut errors. Compare using:
- Value over time.
- Number of consumers.
- Risk.
- Implementation effort.
- Maintenance cost.
- Time to benefit.
- Opportunity cost.

Never assume features always beat automation just because features demo better.

## 8. Defining and Measuring Toil

### 8.1. What Is Toil?

Toil is operational work that is:
- Manual.
- Repetitive.
- Automatable.
- Delivering little enduring value per execution.
- Scaling linearly with service/consumer growth if unaddressed.

Examples:
- Copying/pasting resource metadata.
- Granting repetitive permissions.
- Restarting jobs via runbooks every week.
- Manually aggregating logs for support.
- Checking certificate expiry manually.
- Cleaning up orphaned resources via spreadsheets.
- Compiling release notes from multiple sources.
- Running the same manual validation on every request.

Not all operational work is toil. Complex incident response, architecture reviews, or threat modeling require human judgment and should not be fully automated.

### 8.2. Toil Signals

- A task repeats on a schedule.
- Multiple tickets share the same root cause.
- Engineers copy/paste data.
- A step always needs manual approval despite clear policy.
- Failed operations require human reconciliation.
- Support queues hold questions already answerable in the portal.
- Only one person knows how to run an action.
- Waiting/handoff time exceeds actual technical work.

### 8.3. Toil Inventory

| Field | Example |
| --- | --- |
| Task | Grant read access to database |
| Frequency | 45 requests/month |
| Average effort | 18 minutes/request |
| People involved | Platform + data team |
| Error/rework rate | 8% |
| Current workflow | Ticket, manual validation, SQL grant |
| Risk | Over-privilege and audit gap |
| Automation candidate | Policy-based access workflow |
| Owner | Database access capability owner |
| Baseline date | 2026-12-01 |

### 8.4. Toil Hours Formula

\[
H_{\text{toil}} =
N_{\text{runs}} \times
T_{\text{average}} \times
N_{\text{people}}
\]

If an action takes 18 minutes, runs 45 times/month, and involves an average of 1.3 people:

\[
45 \times 0.3 \times 1.3 = 17.55
\]

The organization spends roughly 17.55 person-hours per month on one task type.

Measure waiting time and rework separately; do not add passive wait time to labor hours unless a person is genuinely blocked.

## 9. Selecting What to Automate

### 9.1. Automation Candidate Assessment

Work is suitable for automation when:
- Patterns are stable.
- Inputs are validatable.
- Decision rules are clear.
- Failure modes can be handled safely.
- Volume is high enough or risk reduction is substantial.
- An owner exists to operate the automation.
- Telemetry and rollback/reconciliation exist.

### 9.2. Do Not Automate an Unclear Process

Before automating:
1. Observe the actual task.
2. Remove unnecessary steps.
3. Standardize inputs and policies.
4. Identify exceptions.
5. Define rollback.
6. Pilot with a small group.
7. Measure error rates and time saved.
8. Expand once evidence passes.

~~~mermaid
flowchart LR
    A["Observe repeated manual task"] --> B["Measure frequency, effort and errors"]
    B --> C["Simplify and standardize process"]
    C --> D["Design safe automation and ownership"]
    D --> E["Pilot with limited consumers"]
    E --> F{"Benefit and reliability proven?"}
    F -->|No| C
    F -->|Yes| G["Roll out and measure adoption"]
    G --> H["Track maintenance cost and toil saved"]
~~~

Automating a broken process only produces toil faster.

### 9.3. Automation ROI

Estimate:

\[
NetBenefit =
HoursSaved \times CostPerHour
+ RiskReductionValue
- BuildCost
- AnnualMaintenanceCost
\]

Not every benefit needs monetization. Developer time, incident reduction, or audit quality can serve as outcomes. State assumptions explicitly.

### 9.4. Break-Even Example

Suppose:
- Build automation: 80 engineering hours.
- Maintenance: 12 hours/year.
- Manual task: 20 hours/month.
- Automation eliminates 80% of this effort.

Annual saved hours:

\[
20 \times 12 \times 0.8 = 192
\]

First-year net time benefit:

\[
192 - 80 - 12 = 100 \text{ hours}
\]

This is a simple estimate; factor in adoption ramp, failures/rework, and actual operating costs.

## 10. Building a Toil Reduction Backlog

### 10.1. Backlog Fields

- Toil task.
- Frequency/volume.
- Manual effort.
- Waiting/rework.
- Error rate.
- Risk.
- Affected teams.
- Automation idea.
- Required capability/integration.
- Build effort.
- Maintenance estimate.
- Expected benefit.
- Owner.
- Baseline and target.
- Review date.

### 10.2. Prioritizing Toil

Priority is typically high when:
- Volume is high and repetitive.
- Error rate is high.
- Security risk is clear.
- Multiple teams are affected.
- Manual steps block the developer journey.
- Automation can be shared.
- Owner and maintenance capacity are ready.

### 10.3. Backlog Example

| Toil | Frequency | Manual effort/month | Candidate |
| --- | ---: | ---: | --- |
| Database access grants | 45 | 17.6 h | Policy-based self-service |
| Orphaned resource review | 30 | 12 h | Automated owner/TTL reconciliation |
| Certificate expiry checks | 80 | 10 h | Expiry discovery and rotation workflow |
| Support evidence bundle | 25 | 8 h | One-click sanitized diagnostics |
| Template compatibility checks | 12 | 6 h | Automated compatibility matrix |

Numbers are illustrative. Verify via time sampling or workflow telemetry before building a business case.

## 11. Balancing Build, Run, and Toil

### 11.1. Do Not Let Run Work Eat All Planned Capacity

If every engineer gets interrupted, the roadmap stalls and toil stays high. Establish:
- On-call rotations.
- Dedicated support triage.
- Interrupt budgets.
- Protected focus blocks.
- WIP limits.
- Automation for repeated requests.
- Post-incident improvement time.

### 11.2. Do Not Let Build Work Crowd Out Reliability

If only feature delivery is measured:
- Alert noise grows.
- Incident action backlogs accumulate.
- Upgrades get deferred.
- On-call fatigue rises.
- Consumer trust drops.
- Toil keeps growing.

Run/reliability must appear in planning and product scorecards.

### 11.3. Do Not Let Toil Reduction Become an Endless Project

Automation requires:
- Baseline.
- Target.
- Owner.
- Scope.
- Release criteria.
- Adoption plan.
- Maintenance budget.
- Review date.

Stop or narrow automation if cost/complexity exceeds benefit.

### 11.4. Allocation Model Example

With 120 planned engineering hours/week from the earlier capacity example:
- 55 hours build.
- 25 hours toil reduction.
- 25 hours reliability/security/technical debt.
- 15 hours planned enablement/documentation.

Run/on-call/support are already reserved before calculating the 120 planned hours. If support demand exceeds the reserve, the team invokes the interrupt policy and replans rather than quietly draining hours from every workstream.

## 12. Interrupt Budgets and WIP Management

### 12.1. Interrupt Budget

An interrupt budget is capacity set aside for work that cannot be forecasted accurately:
- Incidents.
- Provider issues.
- Emergency security fixes.
- Urgent support.
- Unexpected migrations.

Repeatedly exceeding the budget signals that staffing, service quality, or automation must change.

### 12.2. Triggers When Exceeding Budget

Examples:
- Two consecutive weeks over reserve.
- Sudden spike in P1/P2 hours.
- Planned work continuously carried over.
- On-call engineers getting zero focus time.
- Queue age exceeding support targets.

When a trigger fires:
1. Triage incoming work.
2. Identify the cause of the spike.
3. Reassign or defer planned work.
4. Add capacity or cut scope.
5. Prioritize toil/root-cause fixes.
6. Revisit reserves at the planning cycle.

### 12.3. WIP Limits

Limit concurrent major bets to reduce context switching.

Examples:
- Maximum 2–3 major initiatives per squad.
- One primary focus per engineer.
- Review work blocked beyond a threshold.
- Do not start new features while critical reliability work lacks an owner.

WIP limits must fit team size; example counts are not rigid standards.

### 12.4. Flow Efficiency

Track:
- Active work time.
- Queue/waiting time.
- Review delay.
- Cross-team dependency waits.
- Rework.
- Blocked time.

If long cycle times are driven mostly by review or approval waits, adding engineers to implementation will not clear the bottleneck.

## 13. On-Call and Operations as Part of the Capacity Plan

### 13.1. On-Call Capacity

Account for:
- Primary/secondary rotations.
- Pages by severity.
- Time to acknowledge.
- Investigation and mitigation hours.
- Handoffs/follow-ups.
- Recovery drills.
- Alert tuning.
- Rest/recovery time per policy.

### 13.2. Reducing Operational Load

- Eliminate unactionable alerts.
- Increase runbook automation.
- Fix recurring failures.
- Improve dashboards and correlation IDs.
- Improve self-service diagnostics.
- Automate routine remediation with guardrails.
- Turn support questions into docs/portal guidance.
- Design the product to reduce the need for tickets.

### 13.3. Do Not Measure On-Call by Page Count Alone

One P1 page can take more hours than 20 noisy alerts. Analyze severity, actionability, effort, after-hours disruption, and recovery burden.

### 13.4. Service Ownership and Team Capacity

If a capability carries a 24x7 support tier without primary/secondary rotations or provider escalation, the capacity plan is deficient. Never publish support commitments exceeding operational capacity.

## 14. Staffing and Skill Allocation

### 14.1. Skill Matrix

| Capability area | Required skills | Backup coverage |
| --- | --- | --- |
| Portal/catalog | Frontend/API, metadata, search | At least one backup |
| Provisioning | Workflow/orchestration, IaC, provider APIs | Primary + secondary |
| Runtime | Kubernetes, networking, Linux | On-call rotation |
| Identity/secrets | IAM, OIDC, KMS, secret lifecycle | Restricted specialist |
| Reliability | SLOs, observability, incident response | Shared SRE capability |
| Product discovery | Developer research, prioritization | Product owner/PM |
| Automation | Scripting, APIs, workflow design | Maintainer + reviewer |

### 14.2. Bus Factor and Single Points of Knowledge

Never assign all work on a capability to a single specialist. Ensure:
- Pairing/knowledge sharing.
- Runbooks.
- Code reviews.
- Backup maintainers.
- Rotations or cross-training.
- Role-based access management.
- Succession/handover.

### 14.3. Capacity Is Not Just Headcount

Options may include:
- Adjusting skill mix.
- Narrowing service scope.
- Increasing automation.
- Leveraging contracted vendor/provider support.
- Investing in training.
- Splitting product/capability teams.
- Moving a capability to a managed service.

Adding headcount is not the only answer to a capacity shortage.

## 15. Budgets and FinOps in Resource Allocation

### 15.1. Cost Categories

- Engineering labor.
- Cloud/provider consumption.
- Tooling/licenses.
- On-call/support.
- Security/compliance.
- Training.
- Migration/deprecation.
- Observability/log retention.
- Backup/DR.
- Automation maintenance.

### 15.2. Funding Models

Options include:
- Product funding for core IDP.
- Shared platform funding for common capabilities.
- Domain funding for specialized capabilities.
- Consumer chargeback/showback for usage.
- Project funding for migrations/one-offs.

Avoid leaving shared capabilities without a budget owner merely because many teams use them.

### 15.3. FinOps Signals

- Cost per active developer/team.
- Cost per provisioned resource.
- Cost per successful workflow.
- Idle/orphaned resource spend.
- Shared service utilization.
- Observability cost.
- Cost of support/toil.
- Automation maintenance cost.
- Savings post-decommission/optimization.

### 15.4. Cost Savings Do Not Automatically Free Capacity

If automation saves 100 hours per quarter, the team genuinely gains capacity only if:
- The old work disappears.
- The new workflow does not create an equal support burden.
- Engineer time is deliberately reallocated.
- Adoption is high enough.
- Maintenance costs are counted.

Explicitly state which outcome the freed capacity will fund next.

## 16. Quarterly Planning and Mid-Cycle Reviews

### 16.1. Quarterly Planning Inputs

- Product strategy/outcomes.
- Current SLOs and error budgets.
- Incident/postmortem actions.
- Support/on-call demand.
- Toil inventory.
- Security/compliance deadlines.
- Provider lifecycles.
- Consumer roadmaps and feedback.
- Capacity by skill.
- Budget/cost forecasts.
- Carry-over and WIP.

### 16.2. Planning Sequence

1. Calculate available capacity.
2. Reserve run/support obligations.
3. Identify mandatory risk/security work.
4. Review toil backlog and select automation bets.
5. Select product development bets.
6. Check dependencies/skills/capacity.
7. Set WIP limits.
8. Record deferred work and risk acceptances.
9. Publish commitments.
10. Schedule mid-cycle review.

### 16.3. Mid-Cycle Review

Review:
- Actual vs. planned capacity.
- Incident/interrupt hours.
- Realized toil reduction.
- Delivery outcomes.
- Blocked dependencies.
- SLOs/error budgets.
- Budget/cost variance.
- New provider/security deadlines.
- WIP and carry-over.

Adjust based on evidence and record a decision record.

### 16.4. Reallocation Rules

A reallocation must record:
- Trigger.
- Capacity change.
- Deferred/cancelled work.
- Decision owner.
- Consumer impact.
- Duration.
- Review date.
- New expected outcome.

Never quietly cut quality or drop security work to protect the feature roadmap.

## 17. Governance and Decision Rights

### 17.1. Who Decides?

| Decision | Accountable owner | Input |
| --- | --- | --- |
| Product portfolio priorities | Platform product owner | Consumers, capability owners |
| Capacity allocation | Engineering manager/platform lead | Product, SRE, infrastructure |
| On-call reserve | Service/operations owner | Incident history, support tier |
| Mandatory security work | Security authority/risk owner | Platform/infrastructure/app owners |
| Toil automation investment | Capability owner | Consumers, operations data |
| Cloud budget/quotas | Infrastructure/FinOps owner | Platform and consumers |
| Scope reduction | Product owner | Engineering lead, service owners |
| Emergency reallocation | Incident commander/engineering authority | Relevant team leads |

### 17.2. Governance Cadence

- Weekly: support demand, interrupts, WIP, blockers.
- Biweekly: roadmap/capacity checkpoint.
- Monthly: toil inventory, SLOs, cost, and staffing.
- Quarterly: product portfolio and capacity allocation.
- Semiannual: skill coverage, operating model, and service tier review.

Keep the cadence lightweight so it does not create meeting toil.

### 17.3. Escalation

When capacity falls short:
1. Identify non-deferrable obligations.
2. Quantify demand and risk.
3. Propose scope/sequence trade-offs.
4. State deferred work and consequences.
5. Escalate to the decision owner.
6. Record decision/risk acceptance.
7. Notify affected consumers.

Never ask engineers to quietly work overtime to mask a capacity gap.

## 18. Operating Models Across Team Structures

### 18.1. Centralized Platform Team

One central team manages the portal, templates, provisioning, and support. Reserve capacity for:
- Product roadmap.
- Platform on-call.
- Integration maintenance.
- Consumer enablement.
- Toil reduction.

Risk is every request piling onto one team; mitigate with published boundaries and federated contributions.

### 18.2. Federated Platform

Core team owns product contracts; domain teams own data/runtime/network capabilities. Capacity planning requires:
- Shared roadmap dependencies.
- Cross-team capacity commitments.
- OLAs.
- Joint incident drills.
- Funding models.
- Dependency-aware sequencing.

### 18.3. Embedded Platform Engineers

Engineers work close to product teams. Protect time for:
- Local developer friction.
- Reusable upstream improvements.
- Core platform alignment.
- Knowledge sharing.
- Cross-team support.

Prevent automations from living solely inside one team without upstreaming.

### 18.4. Hybrid

Core team protects the shared platform; domain teams supply capabilities; app teams contribute and use paved roads. Capacity plans must separate:
- Core product work.
- Domain capability work.
- Shared operational work.
- Consumer contributions/maintenance.

## 19. Quarterly Capacity Plan Example

**Hypothetical context:** A Platform team has 7 engineers. After subtracting leave, meetings, on-call, support, and routine operations, the team has 420 planned engineering hours per month for a quarter.

### 19.1. Illustrative Allocation

| Workstream | Capacity/month | Share |
| --- | ---: | ---: |
| Build product capabilities | 189 h | 45% |
| Toil reduction/automation | 84 h | 20% |
| Reliability/security/tech debt | 105 h | 25% |
| Docs/enablement/experiments | 42 h | 10% |
| **Total planned capacity** | **420 h** | **100%** |

Run/on-call/support have already been accounted for and reserved prior to the 420 planned hours.

### 19.2. The Bets

**Build**
- Service catalog ownership view.
- Template upgrade workflow.
- Self-service queue provisioning.

**Toil**
- Automated resource owner/TTL reconciliation.
- Support evidence bundle.
- Certificate expiry checks.

**Reliability/security**
- Workflow idempotency.
- Policy evaluation observability.
- Portal state recovery drill.

**Enablement**
- Migration guide.
- Contributor office hours.
- Developer journey research.

### 19.3. Mid-Quarter Adjustment

After month one:
- Incident hours exceeded reserve by 30%.
- A provider API deprecation was announced.
- Certificate automation reduced manual checks.
- Catalog adoption grew, while template migration remained blocked.

Decisions:
1. Draw on interrupt reserve for incidents.
2. Shift part of planned build to provider migration.
3. Hold security/reliability commitments.
4. Defer a low-consumer feature.
5. Increase support diagnostics automation.
6. Re-review capacity in two weeks.

### 19.4. Outcome Assessment

Do not report only feature count shipped. Evaluate:
- Provisioning success and lead time.
- Actual toil hours reduced.
- Incident/interrupt hours.
- Error budgets/SLOs.
- Template adoption.
- Provider migration completion.
- Developer satisfaction.
- Maintenance burden of new automation.

## 20. Metrics for Resource Allocation

### 20.1. Capacity Metrics

- Planned vs. actual hours by workstream.
- Interrupt percentage.
- On-call/incident effort.
- WIP and carry-over.
- Forecast accuracy.
- Capacity by skill.
- Unplanned work ratio.
- Blocked/waiting time.

### 20.2. Build Metrics

- Outcome attainment.
- Lead time.
- Adoption.
- Deployment success.
- Time to first service.
- Consumer reach.
- Change failure rate.

### 20.3. Run Metrics

- Service SLOs.
- Incident count/severity.
- MTTA/MTTR.
- Support backlog age.
- On-call pages/actionability.
- Maintenance completion.
- Recovery test success.

### 20.4. Toil Metrics

- Manual hours per month.
- Repeated task frequency.
- Rework/error rate.
- Automation adoption.
- Realized hours saved.
- Automation failure/maintenance hours.
- Toil per active service/team.
- Time returned to engineering.

### 20.5. Financial Metrics

- Engineering cost by workstream.
- Cloud cost and unit cost.
- Cost per successful provisioning.
- Shared capability cost allocation.
- Automation payback.
- Residual/idle resource cost.

### 20.6. Do Not Optimize for 100% Utilization

If every engineer is booked 100% on planned work:
- No buffer remains for incidents.
- Queues and wait times surge.
- Context switching rises.
- Review delays grow.
- Work carries over.
- On-call fatigue increases.

Deliberate slack lets the system absorb variance and maintain steady flow.

## 21. Anti-Patterns in Resource Allocation

| Anti-pattern | Consequence | Remedy |
| --- | --- | --- |
| Treating headcount as planned capacity | Overcommitted roadmap | Subtract run, leave, meetings, and interrupts |
| 100% capacity to features | Reliability/toil accumulate | Reserve operational and improvement work |
| Treating run work as leftovers | On-call overload | Forecast support demand |
| Unmeasured toil | Automation deprioritized | Inventory frequency/effort/risk |
| Automating unstable processes | Creates new toil | Simplify/standardize first |
| Rigid capacity ratios every quarter | Fails to adapt to demand | Review based on signals |
| Every request marked urgent | Fragmented roadmap | Severity/priority taxonomy |
| No interrupt budget | Focus work disrupted | Reserve and reallocation rules |
| No WIP limits | High context switching | Cap active bets |
| Counting only build cost | Automation goes unmaintained | Lifecycle cost |
| No skill matrix | Sufficient hours on paper, missing skills | Skill-based planning |
| One person holds all knowledge | Single point of failure | Backups/rotations/docs |
| Adding headcount to cure toil | Higher cost while root cause remains | Root-cause automation |
| Measuring ticket count over effort | Misestimated demand | Effort/frequency/severity |
| Deferred work unrecorded | Hidden risk | Decision/risk register |
| Realized savings unmeasured | Unverified business cases | Baseline and post-release measurement |
| Automation without an owner | Orphaned workflows | Named maintainer |
| Using overtime as buffer | Burnout and lower quality | Staffing/scope adjustments |
| Capacity plan disconnected from budget | Unfunded execution | FinOps/funding alignment |
| No mid-cycle review | Prolonged forecast drift | Mid-cycle checkpoints |

## 22. Case Study: Platform Team Overwhelmed by Support and Toil

**Hypothetical context:** Dai Duong Company has 32 application teams using an IDP. The platform team has 8 engineers. Over the past two quarters:
- 45% of effort went to support/on-call.
- 35% went to the feature roadmap.
- 20% went to maintenance.
- Almost zero capacity went to toil reduction.
- Many database access requests and orphaned resource cleanups stayed manual.
- Engineers were frequently interrupted during feature work.
- Roadmap carry-over climbed.
- Several alerts fired repeatedly.

### 22.1. Baseline

In one month, the team measured:
- 70 database access requests × 15 minutes = 17.5 hours.
- 40 orphaned resource reviews × 20 minutes = 13.3 hours.
- 25 support evidence bundles × 12 minutes = 5 hours.
- 60 certificate checks × 5 minutes = 5 hours.
- Total roughly 40.8 person-hours/month, excluding coordination/rework.

### 22.2. Analysis

- High support demand stemmed partly from weak self-service diagnostics.
- Stale resource ownership metadata forced manual lookups during cleanup.
- Certificate checks followed a stable pattern suitable for automation.
- Alert noise consumed on-call effort.
- The roadmap omitted actual support reserves.

### 22.3. Plan

1. Reserve run/on-call capacity based on historical demand.
2. Dedicate part of planned capacity to three automation bets.
3. Standardize database access policies and inputs.
4. Build owner/TTL reconciliation for the resource catalog.
5. Automate certificate expiry checks and rotation reminders.
6. Build a sanitized support evidence bundle.
7. Tune alerts and write runbooks.
8. Cap feature roadmap WIP at two major bets.
9. Review actual capacity biweekly.

### 22.4. Hypothetical Results After Two Quarters

- Manual access effort dropped 70%.
- Orphaned resource review effort dropped 60%.
- Certificate checking effort dropped 80%.
- Support evidence collection dropped 50%.
- Toil hours shifted into template migrations and reliability improvements.
- Incident page noise dropped.
- Roadmap predictability rose.

These are illustrative results. Measure baselines and realized savings in practice, including automation maintenance costs.

## 23. Practical Exercise: Building an IDP Capacity Plan

**Hypothetical context:** A Platform team has 6 engineers, each working 40 hours/week. A quarter is 13 weeks. Estimates:
- Leave/holidays: 6% of gross capacity.
- Meetings/coordination: 12%.
- On-call/incident reserve: 15%.
- Routine support/operations: 17%.
- Remaining time is planned engineering capacity.

Demand this quarter:
- Build: service catalog ownership view and template upgrade.
- Run: provider upgrades, incident response, routine maintenance.
- Toil: access requests, certificate checks, orphaned resources.
- Reliability/security: workflow idempotency and IAM review.
- Enablement: docs and consumer training.

### 23.1. Tasks

1. Calculate gross and available planned capacity.
2. Classify demand into `BUILD`/`RUN`/`TOIL`/`RELIABILITY`/`SECURITY`/`ENABLEMENT`.
3. Create capacity pools and propose percentages.
4. Estimate toil hours using `frequency × average effort × people`.
5. Select three automation bets by value/effort/risk.
6. Identify mandatory work and hard deadlines.
7. Set WIP limits and an interrupt budget.
8. Assign skill owners/backups per capability.
9. Include cloud costs and automation maintenance in the budget.
10. Write quarterly commitments and deferred work.
11. Define reallocation triggers when incidents exceed reserve.
12. Design the mid-cycle review.
13. Choose 10 metrics and baselines.
14. Write a 90-day implementation plan.

### 23.2. Suggested Solution Direction

Gross capacity:

\[
6 \times 40 \times 13 = 3{,}120 \text{ hours}
\]

Total deductions under assumptions:

\[
6\% + 12\% + 15\% + 17\% = 50\%
\]

Planned engineering capacity:

\[
3{,}120 \times 50\% = 1{,}560 \text{ hours}
\]

One option is to allocate planned capacity to:
- Build 45%.
- Toil 20%.
- Reliability/security/tech debt 25%.
- Enablement 10%.

Ratios must adjust to incident history, skill availability, deadlines, and product priorities. Never substitute sample ratios for evidence.

## 24. Resource Allocation Checklist

| Question | Required evidence |
| --- | --- |
| Is the work taxonomy consistent? | `BUILD`/`RUN`/`TOIL`/`RISK`/`DEBT` |
| Are gross and available capacity separated? | Capacity calculation |
| Are leave/meetings/support/on-call subtracted? | Historical effort |
| Is capacity evaluated by skill? | Skill matrix/backups |
| Does demand have sources and evidence? | Intake/backlog |
| Are incident/security hard gates clear? | Severity/risk policy |
| Is the support reserve justified? | Incident/ticket history |
| Is toil inventoried? | Frequency/effort/error data |
| Does automation have an owner? | Maintainer/support route |
| Does automation ROI include lifecycle cost? | Build + maintenance estimate |
| Are shared value/reuse considered? | Consumer evidence |
| Is prioritization transparent? | Scoring/decision record |
| Does the interrupt budget have triggers? | Reallocation policy |
| Are WIP limits enforced? | Active bets |
| Does on-call have backups and runbooks? | Rotation/readiness |
| Are funding/FinOps linked? | Budget/cost forecast |
| Does deferred work have owners/review dates? | Backlog metadata |
| Does the quarterly plan state outcomes? | Product scorecard |
| Do mid-cycle reviews have a cadence? | Planning calendar |
| Do reallocations have a decision owner? | Decision record |
| Are deferred work and risks published? | Consumer communication |
| Are realized toil savings measured? | Before/after baseline |
| Are maintenance costs tracked? | Automation operating hours |
| Is developer experience measured? | Journey/satisfaction metrics |
| Is the capacity plan reviewed post-incident? | Post-incident actions |

## 25. Key Takeaways

- **Resource allocation must start from actual capacity**, after subtracting leave, meetings, support, on-call, and operational duties.
- Separate build, run, toil reduction, reliability/security, technical debt, and enablement to see true demand.
- Run work is a continuous obligation of service owners; never let the roadmap consume all capacity.
- Toil is repetitive, manual, automatable work delivering little enduring value. Measure frequency, effort, rework, and risk before investing.
- Automation must account for build cost, adoption, failure handling, and maintenance cost; standardize processes before automating.
- Choose fixed allocation, capacity pools, quarterly bets, or dynamic allocation based on maturity and demand; sample ratios are not universal benchmarks.
- Protect interrupt budgets, WIP limits, and focus time to curb context switching and on-call fatigue.
- Plan capacity by skill, backup coverage, and service support tier—not raw engineer hours alone.
- Connect product planning with security/reliability obligations, cloud costs, FinOps, and funding.
- When reallocating, record the trigger, deferred work, decision owner, consumer impact, and review date.
- Measure build outcomes, service health, toil hours saved, automation maintenance, forecast accuracy, and developer experience.
- The goal is sustainable capacity for innovation via stable operations and toil elimination—not maximizing individual engineer utilization.

**Self-check question:** A platform team devotes nearly all capacity to its feature roadmap while on-call and support constantly interrupt engineers, access/resource cleanup stays manual, and incidents repeat. How would you recalculate capacity, classify demand, pick which toil automation to build first, and define reallocation triggers?
