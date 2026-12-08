# Identifying Specialized Skills and Team Capacity

## Lesson Objectives

A test strategy can only succeed when the team holds the necessary skills, time, and access permissions. A plan may demand performance, security, data, integration, automation, and CI/CD operations testing, whereas the current team may possess only functional testing experience. Conversely, a team full of specialists yet short on time, environments, or coordination with system owners still cannot deliver the plan.

Within VALIDATION_TESTING_STRATEGY, both **capability** and **capacity** must be assessed together. Capability indicates whether the team has the knowledge, skills, and experience to perform a type of testing. Capacity indicates whether the team has enough time, people, tools, environments, and authority to finish the work within required deadlines. These two factors interact yet cannot substitute for one another.

After this lesson, learners can:

- Distinguish capability, proficiency, capacity, and readiness.
- Identify specialized skills required based on risks and testing scope.
- Build a skills matrix with observable proficiency criteria.
- Assess capability via concrete evidence rather than self-assessment alone.
- Forecast resource demand by volume, deadline, and priority.
- Detect skill gaps, single-person dependencies, and overload risks.
- Plan training, knowledge sharing, coordination, hiring, or specialist engagement.
- Track readiness and adapt the test strategy when resources shift.

## 1. Capability and Capacity Are Two Separate Questions

When planning testing, teams must answer two questions:

1. **Can we do this work?** This asks about capability: knowledge, skills, experience, and tool mastery.
2. **Can we finish this work under current constraints?** This asks about capacity: time, headcount, schedules, environments, budget, and competing commitments.

For instance, a team has a performance testing specialist capable of designing complex load scenarios. However, if that specialist has only one day available while the plan needs two weeks for preparation, test runs, and analysis, the team still lacks capacity to deliver on time.

Conversely, a team with plenty of free capacity yet zero security vulnerability assessment experience may have working hours available yet lack capability to conduct deep assessments independently. In that case, train staff, partner with specialists, or adjust check scope through authorized decisions.

### 1.1. Concepts to Distinguish

| Concept | Meaning | Question to Answer |
|---|---|---|
| Capability | Ability to execute a type of work at required quality. | Does the team hold the necessary knowledge and skills? |
| Proficiency | Level of independence, depth, and reliability when applying a skill. | How much guidance does the practitioner need? |
| Capacity | Allocatable work time remaining after subtracting other commitments and non-project activities. | How much real time does the team have? |
| Resource demand | Volume of work and skills needed during a timeframe. | How many people, hours, and specialties does the work require? |
| Readiness | Overall preparedness across people, skills, capacity, tools, data, and environments. | Can the team execute safely and on time? |
| Skill coverage | Extent to which critical skills can be performed by multiple people. | Does the team rely on a single individual? |

### 1.2. Capability Is Not Defined by Job Titles Alone

Titles like QA Engineer, Automation Engineer, SDET, or Performance Engineer do not fully describe what an individual can do. Two people with the same title can differ sharply in risk analysis, data design, API testing, concurrency debugging, or production issue investigation.

Assessments should rely on executed work, degree of independence, output quality, and ability to support others. Never assume someone covers every testing skill merely because they sit on the QA team.

## 2. Deriving Required Skills from Testing Goals and Risks

Do not build a skill list around trending technologies or team preferences. Start from the product, risks, and evidence required.

### 2.1. Moving from Risks to Skills

Example:

| Risk or Objective | Skills That May Be Needed |
|---|---|
| Wrong business rules and user flows | Requirement analysis, business discovery, test design, UAT. |
| Inter-service communication bugs | API testing, contract testing, message/event testing, integration debugging. |
| Broken authorization or data leaks | Security testing, identity/access control, tenant isolation, data privacy. |
| Performance degradation under high load | Performance engineering, workload modeling, profiling, capacity analysis. |
| Inconsistent data or broken migrations | Database testing, data validation, migration testing, reconciliation. |
| Unreliable pipelines | CI/CD, test automation, flaky test analysis, observability. |
| Failure to recover after incidents | Resilience testing, backup/restore, failover, incident operations. |
| Device differences or accessibility gaps | Cross-browser/device testing, accessibility testing, usability evaluation. |
| Bugs hard to reproduce in real environments | Log/trace analysis, debugging, production observability, exploratory testing. |

A project does not necessarily require expert-level mastery in every skill. Identify which skills must reside in-house, which can be partnered or outsourced, and which need only baseline awareness to spot risks.

### 2.2. Grouping Skills

Skills can be categorized into four groups:

**Foundational Testing Skills**

- Analyzing requirements and acceptance criteria.
- Designing test cases, equivalence partitions, and boundary values.
- Risk analysis and coverage design.
- Manual and exploratory testing.
- Logging defects, reproducing, and root-cause investigation.
- Regression testing and change-impact assessment.

**Technical Skills**

- Programming and reading source code.
- API, contract, and integration testing.
- Automating UI, services, and data checks.
- Databases, SQL, migrations, and transactions.
- Message brokers, event-driven systems, and asynchronous processing.
- Containers, cloud, networking, and environment configuration.
- CI/CD, artifact management, and pipeline debugging.

**Specialized Skills**

- Performance, load, stress, and endurance testing.
- Security testing and access-control analysis.
- Resilience, failover, and disaster recovery testing.
- Data testing, data quality, and reconciliation.
- Accessibility and usability evaluation.
- Compatibility, localization, and cross-platform testing.
- AI/ML testing when products contain probabilistic models or behaviors.

**Coordination and Operational Skills**

- Business domain understanding.
- Test strategy and test governance management.
- Evidence analysis and risk communication.
- UAT facilitation and stakeholder collaboration.
- Incident management, release gates, and escalation.
- Coaching, mentoring, and knowledge sharing.

### 2.3. Selecting Required Depth

For each skill, determine the needed depth based on risk:

- **Awareness:** understands terms, limits, and signs requiring a specialist.
- **Guided execution:** can run prepared procedures or tools.
- **Independent execution:** can design, execute, and analyze routine tasks.
- **Advanced / Deep:** can solve complex situations, design methods, and coach others.
- **Lead / Architect:** sets strategy, establishes standards, weighs trade-offs, and owns technical direction.

Not every skill requires a full-time specialist. For example, a team may need several people able to run performance smoke tests, yet only one specialist to design workloads and diagnose bottlenecks during targeted phases.

## 3. Building a Team Skills Matrix

A skills matrix shows which skills the team holds, at what proficiency levels, and where people can be allocated. Make the matrix detailed enough to guide decisions without becoming a maintenance burden.

### 3.1. Example Skills Matrix

Illustrative rating scale:

- 0 — No practical experience.
- 1 — Conceptual awareness; needs close guidance.
- 2 — Executes basic tasks following defined procedures.
- 3 — Executes independently and handles normal situations.
- 4 — Advanced; designs approaches and coaches others.

| Skill | An | Binh | Chi | Dung | Project Target Level |
|---|---|---|---|---|---|
| Requirement analysis & test design | 4 | 3 | 3 | 2 | 3 |
| API/contract testing | 3 | 4 | 2 | 2 | 3 |
| UI automation | 2 | 3 | 4 | 1 | 3 |
| Database/data testing | 3 | 2 | 2 | 3 | 3 |
| Performance testing | 1 | 3 | 1 | 2 | 3 |
| Security testing | 1 | 2 | 1 | 1 | 3 |
| CI/CD & pipeline debugging | 2 | 3 | 3 | 4 | 3 |
| Domain/UAT facilitation | 3 | 2 | 4 | 2 | 3 |

This table only illustrates information layout, not real staff evaluations. Project target levels must be derived from agreed scope and risks.

### 3.2. Record Evidence and Scope

A single score can mislead. Proficiency should pair with evidence such as:

- Types of testing designed and implemented.
- Degree of independent problem-solving.
- Reviewed deliverables or artifacts.
- Complex scenarios successfully resolved.
- Ability to mentor or review others' work.
- Whether the skill is fresh or used recently.
- Technology or domain limitations.

For instance, someone rated 3 in REST/JSON API testing does not automatically hold the same level in gRPC, GraphQL, or message-based integration. Record technology scope when distinctions matter.

### 3.3. Assess Using Evidence, Not Just Self-Rating

Combine multiple methods:

- Self-assessment to capture confidence and growth goals.
- Reviewing actual work or internal portfolios.
- Observing execution of a representative task.
- Pairing or mentoring to observe problem-solving.
- Reviewing test plans, code, reports, or incident analyses.
- Gathering feedback from collaborators and technical owners.

Never turn a skills matrix into an individual ranking leaderboard or sole basis for performance appraisals. Its primary purpose is staffing allocation, reducing single-person bottlenecks, and planning capability growth.

### 3.4. Keep the Matrix Updated Over Time

Skills grow, fade, or shift in scope. Someone may not have used a tool for months; new tech may make older skills insufficient. Revisit the matrix when:

- Product scope or architecture changes.
- A new skill becomes critical.
- Members join or leave the team.
- Someone completes training or a specialized project.
- An incident exposes insufficient current capability.
- A major planning cycle or release begins.

Record review dates and confirmers to avoid relying on stale matrices as current facts.

## 4. Evaluating Proficiency via Observable Behaviors

Proficiency levels must describe what practitioners can do under realistic conditions. Avoid vague labels like "knows well," "pretty good," or "expert" without observable criteria.

### 4.1. Suggested Proficiency Scale

| Level | Behavioral Description | Scope of Responsibility |
|---|---|---|
| 0 — None | No experience or unable to explain foundational concepts. | Not assigned independent tasks. |
| 1 — Awareness | Understands purpose, terminology, and when to seek help. | Observes or performs simple guided steps. |
| 2 — Basic | Follows defined workflows, uses tools, and reports routine results. | Works with regular reviews. |
| 3 — Independent | Chooses methods, designs and runs checks, analyzes results, handles common cases. | Owns a defined scope of work. |
| 4 — Advanced | Solves complex problems, designs methodologies, assesses risks, and mentors. | Serves as domain point-of-contact for a specialty. |
| 5 — Lead | Shapes standards, architecture, strategy, and capability across multiple teams. | Accountable for broader cross-team technical direction. |

The scale gains meaning only when anchored to concrete work examples. Do not expect every skill to require level 5 inside the same team.

### 4.2. Example Criteria for Performance Testing

- **Level 1:** understands throughput, latency, and concurrency, and reads a basic load report.
- **Level 2:** executes existing scripts, checks input data, and logs results.
- **Level 3:** builds representative workloads, establishes baselines, runs trials, and diagnoses common bottlenecks.
- **Level 4:** designs complex load tests, analyzes distributed systems, coordinates profiling, and proposes optimizations.
- **Level 5:** defines performance strategy, capacity models, measurement standards, and cross-team performance governance.

### 4.3. Example Criteria for Security Testing

- **Level 1:** understands basic risk categories and flags abnormal findings.
- **Level 2:** runs checklists or preconfigured scans and performs initial triage.
- **Level 3:** tests authentication, authorization, and unauthorized access scenarios within defined scope.
- **Level 4:** designs in-depth security checks, analyzes exploitability, and coordinates remediation.
- **Level 5:** builds security testing programs, threat models, and control standards across systems.

Being able to run a scanner does not mean someone is qualified to conclude a vulnerability carries zero risk. Deep evaluations need qualified specialists and proper approval workflows.

## 5. Calculating Capacity and Delivery Capability

Once team skills are mapped, calculate realistic available time. Contracted hours do not equal project testing capacity.

### 5.1. From Nominal Time to Available Capacity

A simple formula:

\[
C_{\text{available}} =
C_{\text{nominal}}
- C_{\text{leave}}
- C_{\text{meetings}}
- C_{\text{support}}
- C_{\text{operations}}
- C_{\text{other commitments}}
\]

For example, one person has 40 working hours per week. After subtracting 4 hours of meetings, 3 hours of operational support, 2 hours of training, and 4 hours on existing commitments, remaining project capacity is 27 hours. Even this figure needs adjustment for interruptions and task specifics.

### 5.2. Calculating Team Capacity

Suppose a team has four members with different available project capacities:

| Member | Available Capacity / Week |
|---|---:|
| An | 27 hours |
| Binh | 24 hours |
| Chi | 30 hours |
| Dung | 20 hours |
| **Total** | **101 hours** |

A total of 101 hours does not mean the team can handle every type of work. If only Binh can design performance tests, general team hours cannot substitute for Binh's specialized capacity. Plan by skill and role, not just raw total hours.

### 5.3. Forecasting Demand by Work Item

For each activity, estimate:

- Deliverable outputs.
- Required skills.
- People or roles needed.
- Execution and review hours.
- Start time and deadline.
- Dependencies on environments, data, or other teams.
- Uncertainty and contingency buffer.

Example:

| Work Item | Primary Skill | Estimated Demand | Timing |
|---|---|---:|---|
| Design API contract tests | API/contract | 24 hours | Week 1 |
| Automate core journeys | UI/API automation | 48 hours | Weeks 1–2 |
| Performance testing | Performance | 32 hours | Week 2 |
| Access permission review | Security/access control | 24 hours | Week 2 |
| CI integration and reporting | CI/CD, observability | 20 hours | Weeks 2–3 |

Estimates carry uncertainty. Never treat them as hard commitments before environments and dependencies are clear.

### 5.4. Capacity Does Not Equal 100% Utilization

Scheduling 100% of available hours leaves zero room for incidents, reviews, support, and shifting priorities. Reserve buffer matching work volatility.

One approach applies a focus factor—allocating only a realistic fraction of available capacity to planned work. Base that ratio on actual team history rather than picking a universal number across organizations.

## 6. Assessing Capacity by Skill

A team with enough total hours yet missing a critical skill can still fail to deliver. Compare demand against supply per skill.

### 6.1. Skill Supply–Demand Table

| Skill | Period Demand | Independent Practitioners | Risk |
|---|---:|---:|---|
| API/contract testing | 40 hours | 2 | Deliverable if scheduled cleanly. |
| UI automation | 48 hours | 1 | Single-person dependency; needs review and support. |
| Performance testing | 32 hours | 1 | Specialist bottleneck. |
| Security testing | 24 hours | 0 | Insufficient in-house capability to execute independently. |
| CI/CD | 20 hours | 2 | Basic redundancy available. |

This table shows total capacity alone cannot prove readiness. Security testing needs external specialists or security-team capacity; performance testing requires protecting the specialist's schedule.

### 6.2. Check Minimum Coverage

For each critical skill, verify:

- Is at least one person capable of independent execution?
- Is there a second person able to review or step in if needed?
- Does someone understand the architecture and domain context behind the skill?
- Are tools, data, and environments ready for execution?
- Does the skilled person have availability in the exact window needed?
- Are we relying on someone split across multiple projects?

A skill held by one specialist who lacks available time is still a readiness gap. A backup with basic proficiency reduces operational risk yet may not fully replace an expert in complex situations.

### 6.3. Distinguish Skill Gaps from Capacity Gaps

| Situation | Diagnosis | Appropriate Action |
|---|---|---|
| Skilled people exist, but lack time | Capacity gap. | Adjust priorities, schedule, scope, or add staffing. |
| Time exists, but nobody knows how to do it | Capability gap. | Train, mentor, hire specialists, or partner with another team. |
| Skills and time exist, but environments are missing | Prerequisite gap. | Prepare environments, sandboxes, data, or tools. |
| Experts exist, yet only one knows the system | Single-person dependency risk. | Pair, document, and train a backup. |
| Demand shifts continuously | Planning uncertainty. | Plan in phases, add buffers, and review frequently. |

## 7. Identifying Gaps and Single-Person Dependencies

A skill gap is the delta between existing capability and required capability. Gaps can appear in expertise depth, headcount, capacity, tools, or coordination.

### 7.1. Gap Analysis

For each skill, record:

- Required level per risk.
- Team's current level.
- Number of independent practitioners.
- Number of reviewers or backups.
- Actual capacity during the period.
- External dependency degree.
- Time needed to build capability.

A gap matrix can help:

| Skill | Required Level | Current Level | Independent Count | Gap | Priority |
|---|---:|---:|---:|---|---|
| API/contract | 3 | 3 | 2 | Small | Medium |
| Performance | 3 | 2 | 1 | Lacks depth | High |
| Security | 4 | 1 | 0 | Lacks specialist | Very high |
| Data testing | 3 | 2 | 1 | Lacks backup | High |

### 7.2. Bus Factor and Dependency Points

Bus factor is a common term for the minimum number of people who could leave before a team loses the ability to sustain critical work. Do not use it to judge individuals; use it to spot concentrated knowledge risks.

For example, if only one person can operate performance tests and goes on leave, testing halts. If only one person knows how to restore test data, an environment failure drags on.

Measures to reduce dependencies:

- Pairing and shadowing.
- Documenting workflows and decisions.
- Developing backups who can execute independently.
- Cross-reviewing test plans, scripts, and reports.
- Sharing access and operational runbooks securely.
- Running practice drills or handoff exercises.
- Rotating responsibilities where appropriate.

Do not aim for everyone to know everything. The goal is ensuring critical skills hold adequate coverage without unmitigated single points of failure.

## 8. Choosing How to Close Skill Gaps

Multiple options exist when capability or capacity falls short. Select based on urgency, required depth, ramp-up time, and long-term demand.

| Option | When Appropriate | Advantages | Limitations |
|---|---|---|---|
| Internal training | Skill can develop within project timelines. | Builds lasting capability and product knowledge. | Takes study time and hands-on practice. |
| Mentoring/pairing | Internal expert exists and learner has solid basics. | Transfers knowledge tied to real work. | Temporarily reduces the expert's capacity. |
| Task rotation | Need backups and broader exposure. | Cuts individual dependency. | Requires oversight to protect quality. |
| Partner with specialist teams | Expertise sits in security, data, SRE, or platform teams. | Leverages existing expertise. | Needs scheduling, priority alignment, and clear ownership. |
| Hire contractors or vendors | Need deep, scarce, or urgent expertise. | Closes gaps quickly. | Requires managing scope, cost, data, and handoff. |
| Hiring | Demand is long-term, continuous, and substantial. | Builds durable internal capability. | Long recruiting and onboarding timelines. |
| Reduce or phase scope | Cannot add resources in time. | Focuses on highest-priority risks. | Authorized decision-maker must accept untested risks. |

### 8.1. Choose by Timeline and Risk Level

- If risk is high and deadlines are tight, bring in qualified experts immediately; training novices will be too slow.
- If demand recurs long-term, investing in training or hiring beats repeated ad-hoc contracting.
- If work is one-off, partnering with specialists or contracting services fits better.
- If demand cannot be met, adjust scope, deadlines, or release plans via authorized decisions.

Never assign a critical security, performance, or resilience task to someone unqualified just to fill a cell in a matrix.

### 8.2. Capability Development Plan

A training plan should specify:

- Target skill and required proficiency level.
- Current gap.
- Mentor or learning resources.
- Practical exercises or supervised tasks.
- Time and capacity reserved for learning.
- Completion evidence.
- Reviewer and reassessment date.
- Scope of work assignable post-training.

Completing a course does not automatically prove practical capability. Hands-on execution and output review are essential.

## 9. Combining Skills Across Team Models

A testing strategy usually blends multiple specialties. Teams can organize under several models:

### 9.1. Cross-Functional Teams

Members with complementary skills work together inside one product team. This accelerates feedback and embeds shared quality ownership across the lifecycle.

Fits when testing needs tight coordination with engineering, product, and operations. Avoid expecting one person to play every role without deep expertise.

### 9.2. Specialized Central Teams (Center of Excellence or Enabling Team)

A small group specializing in performance, security, automation, or test platforms supports multiple product teams. They can:

- Build shared standards and tooling.
- Coach and review methodologies.
- Participate in high-risk evaluations.
- Train members inside product teams.
- Maintain specialized capabilities hard to staff full-time everywhere.

Establish clear prioritization and support SLAs; otherwise, central teams become bottlenecks for every request.

### 9.3. Hybrid Model

A common pattern keeps foundational testing capabilities inside each product team while sharing deep specialists on demand. For instance, product teams own unit, API, and regression tests; security specialists support threat-based testing; performance engineers join ahead of major traffic spikes.

This model must clearly define who is ultimately accountable for outcomes and who acts purely as an advisor.

## 10. Planning Resources by Lifecycle Phase

Skill demand shifts across the product lifecycle. Do not allocate the exact same people and capacity to every phase.

| Phase | Common Skill Demands | Resource Focus |
|---|---|---|
| Discovery and design | Business analysis, risk assessment, test strategy, architecture review. | Domain and architecture experts. |
| Early development | Unit/component tests, API tests, automation, data setup. | Developers, QA/SDET, and automation engineers. |
| Integration | Contract, integration, database, event, and environment debugging. | Service teams, integration testers, platform/data. |
| Pre-release | Regression, security, performance, UAT, release readiness. | Risk-aligned specialists and authorized approvers. |
| Post-deployment | Smoke checks, observability, incident response, production verification. | SRE/operations, component owners, and QA. |
| Maintenance | Flaky tests, test data, regression optimization, capability growth. | Test owners, platform, and product teams. |

### 10.1. Forecast by Milestones and Dependencies

Planning must consider *when* skills must be available. A specialist may have monthly capacity yet be unavailable during the crucial testing week. A test needs a provisioned environment first; if the environment arrives late, available staff sit idle.

For each milestone, record:

- Mandatory skills.
- Supplying person or team.
- Needed start and end dates.
- Environment/data/tool dependencies.
- Time for review and remediation.
- Buffer for defects and changes.
- Contingency plan if resources become unavailable.

### 10.2. Avoid Overallocating One Specialist Across Projects

A single specialist often gets pulled by multiple teams. Without centralized scheduling, every project assumes that person is free, causing overload and missed deadlines.

Use a prioritization mechanism based on risk, deadlines, and impact. Explicitly record committed percentages or hours, target phases, and backup coverage during absences.

## 11. Stress-Testing Team Readiness Through Scenarios

Instead of relying solely on matrices, challenge readiness with scenario questions:

- If the security specialist is out for two weeks before release, who steps in and what gets deferred?
- If performance tests reveal a bottleneck, does the team have people to profile and debug alongside developers?
- If CI runners go down, who restores them and who rules on blocked gates?
- If test data breaks, who understands data relationships and holds permission to reset environments?
- If an automation owner leaves, who can maintain the pipeline?
- If two projects need the same specialist simultaneously, who decides priority and by what criteria?
- If requirements change close to deadline, can the team assess impact and re-estimate quickly?

Scenarios expose gaps in backups, access permissions, documentation, and decision authority—not just knowledge gaps.

### 11.1. Activity-Level Readiness Check

An activity is ready when:

- Qualified practitioners and reviewers are available.
- Capacity exists during the required timeframe.
- Objectives, scope, and criteria are clear.
- Tools, data, and environments are ready.
- Necessary access permissions and approvals are granted.
- Fallbacks exist if key people or dependencies fail.
- Result logging and finding remediation workflows are established.

If a critical prerequisite is missing, document it and decide whether to fix it before starting or adjust the plan.

## 12. Knowledge Management and Substitutability

Individual skills become sustainable team capabilities only when knowledge is shared and reusable.

Knowledge assets may include:

- Guides for running specialized tests.
- Test strategies and risk models.
- Workload templates, test data builders, and fixtures.
- Runbooks for pipelines, environments, and incidents.
- Guides for analyzing logs, traces, and profiling data.
- Security rules and approval procedures.
- Lessons learned from past incidents and defects.
- Examples of good tests, strong reports, and result interpretation.

Documents need owners, versions, and review dates. Outdated documentation can be worse than none if practitioners trust wrong instructions.

### 12.1. Verifying Knowledge Transfer

Shadowing and reverse shadowing work well:

1. The experienced practitioner executes the task and explains decisions.
2. The learner observes and executes part of the work.
3. The learner executes the task under supervision.
4. The learner executes independently while the mentor only reviews.
5. The learner handles an emergent issue and explains their choices.
6. The team updates docs and confirms the backup is ready.

Completing these steps provides stronger evidence than merely typing a name into a matrix.

## 13. Measuring Capability and Capacity

Metrics should guide risk and planning decisions, never serve as individual scorecards.

| Metric | Meaning | How to Use |
|---|---|---|
| Skill coverage | Share of critical skills with at least one person at target proficiency. | Spot areas lacking minimum capability. |
| Backup coverage | Share of critical skills with a qualified second person. | Assess single-person dependency risk. |
| Capacity coverage | Available capacity vs. demand per phase. | Spot overload or time shortages. |
| Demand/capacity ratio | Demanded hours or effort divided by available capacity. | Guide prioritization and scope adjustments. |
| Time to proficiency | Time for learners to reach independent execution. | Plan training and succession. |
| External dependency | Degree of work relying on outside experts or vendors. | Evaluate sustainability and cost. |
| Planned vs. actual effort | Variance between estimates and realized time. | Improve forecasts and spot disruption sources. |
| Work in progress | Open tasks per person or team. | Detect fragmentation and overload. |
| Critical skill concentration | Concentration of key skills in a few individuals. | Plan knowledge sharing and backups. |

Do not interpret a demand/capacity ratio above 1 as automatic failure; consider scheduling, parallelism, scope flexibility, and uncertainty. Still, demand exceeding capacity across consecutive phases is a clear signal for early intervention.

## 14. Practical Example: Testing Team for a Service Platform

A five-person team prepares a service platform release covering APIs, a web UI, event processing, and payments. Priority risks are transaction correctness, access control, performance, and pipeline reliability.

### 14.1. Initial Assessment

- Two members can execute API and contract tests independently.
- One member has deep UI automation experience.
- One member can operate CI/CD and investigate runners.
- One member has basic performance testing experience.
- Nobody can perform in-depth security evaluations independently.
- Only one member understands the full transaction test data and fixtures.

Nominal team capacity is 200 hours/week, yet after meetings, operational support, and existing commitments, project capacity drops to 132 hours. The UI automation specialist has only 18 hours in week one due to supporting another project.

### 14.2. Identifying Gaps

| Need | Current State | Gap |
|---|---|---|
| API/contract | Two independent practitioners | Deliverable. |
| UI automation | One person, limited capacity | Schedule risk and single dependency. |
| Performance | One person at basic level | Lacks depth for workload modeling and bottleneck analysis. |
| Security | No specialist | Must partner with security team or hire contractor. |
| Test data | One person knows core fixtures | Bus factor risk and recovery vulnerability. |
| CI/CD | One advanced, one basic | Needs backup development. |

### 14.3. Response Plan

1. Prioritize the UI automation specialist's hours on core payment journeys; shift lower-risk checks to suitable API tests.
2. Book a performance specialist to design workloads and review results; internal staff execute guided runs.
3. Request an in-depth security review from the security team pre-release while QA prepares verification data and flows.
4. Pair a second person to build and restore test data.
5. Document CI/CD runbooks and have the backup practice runner recovery in a test environment.
6. Phase work and hold contingency time for severe findings.

### 14.4. Readiness Decision

The team can independently deliver API, contract, UI, and CI work within defined scope. Deep security assessment depends on the security team; performance testing requires specialist review. If those two resources are unavailable before the release milestone, the release owner must adjust dates or accept the risk per governance authority. Never mark the entire strategy "ready" simply because total hours look sufficient.

## 15. Common Mistakes

- **Equating headcount with capability:** more people does not guarantee the right expertise.
- **Equating work hours with project capacity:** ignoring meetings, support, operations, and other commitments.
- **Relying solely on self-ratings:** lacking evidence of independent execution.
- **Using job titles as skill proxies:** overlooking technology and depth differences.
- **Expecting everyone to know everything:** creating unrealistic matrices and blocking deep specialization.
- **Keeping only one expert for critical skills:** creating single points of failure during absences.
- **Omitting review and coordination time:** underestimating true effort.
- **Ignoring *when* skills are needed:** experts might be free overall yet booked during the target phase.
- **Assigning specialized work to unqualified staff:** introducing quality and accountability risks.
- **Training without practice:** failing to prove skills translated into real capability.
- **Outsourcing without knowledge transfer:** leaving operational capability trapped with vendors.
- **Failing to update the matrix:** making decisions on stale capability data.
- **Targeting 100% utilization:** leaving zero room for findings, incidents, and shifting priorities.

## 16. Checklist for Identifying Skills and Team Capacity

- [ ] Testing objectives, risks, and scope are defined.
- [ ] Required foundational and specialized skills are listed.
- [ ] Target proficiency levels are set by risk.
- [ ] Criteria per proficiency level describe observable behaviors.
- [ ] The skills matrix includes evidence and review dates.
- [ ] Capability, capacity, and readiness are distinguished.
- [ ] Capacity subtracts leave, meetings, support, and competing commitments.
- [ ] Demand is forecasted by skill and needed timeframe.
- [ ] Minimum coverage and backups exist for critical skills.
- [ ] Gaps are classified into capability, capacity, or prerequisite gaps.
- [ ] Plans exist for training, mentoring, partnering, contracting, or scope adjustments.
- [ ] Shared specialists have schedules and clear prioritization rules.
- [ ] Knowledge assets and runbooks have owners, versions, and backups.
- [ ] Readiness is assessed per activity rather than by total hours alone.
- [ ] Unmet risks are escalated to authorized decision-makers.
- [ ] Metrics are tracked and matrices updated as the team or product evolves.

## Conclusion

Identifying specialized skills and team capacity requires assessing capability, proficiency, capacity, and execution prerequisites together. Derive skills from testing goals and risks, define proficiency through observable behaviors, and match supply against demand by skill and timing. Close gaps via training, mentoring, specialist collaboration, hiring, contracting, or authorized scope adjustments. A skills matrix and resource plan work only when backed by evidence, backed up for critical domains, and grounded in the time the team can genuinely dedicate.
