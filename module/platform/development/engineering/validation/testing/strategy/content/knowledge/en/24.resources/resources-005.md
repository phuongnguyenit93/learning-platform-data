# Distinguishing Execution Effort from Calendar Waiting Time

Within **VALIDATION_TESTING_STRATEGY**, test resource planning requires clearly distinguishing **execution effort** from **calendar waiting time**. These two quantities are often lumped into a single number called "testing time," producing inaccurate plans, making delays hard to explain, and leading to misallocation of people or environments.

**Execution effort** is the active labor or specialized capacity required to complete a task, usually measured in person-hours or person-days. **Calendar waiting time** is the duration during which work cannot progress because it is waiting for a milestone, resource, approver, environment, output from another system, or scheduled window. **Calendar / elapsed duration** is the actual time from start to finish; it can include effort, machine execution time, waiting time, and non-working hours.

For example, a tester needs 3 hours to prepare and run tests, yet waits 2 days for an environment to be provisioned and another half day for data approval. The tester's effort remains 3 hours, while calendar completion takes multiple days. Recording only "testing takes 3 hours" fails to reflect the actual delivery date. Recording "testing takes 3 person-days" inflates effort and can skew resource budgeting.

This lesson explains how to distinguish effort, execution time, waiting time, and elapsed time; how to measure and estimate each quantity; how to factor dependencies, work calendars, capacity, and resource limits into plans; how to track waiting time in the testing workflow; and how to report transparently for grounded resource decisions. The objective is to forecast both the amount of work required and when it can realistically finish.

## 1. Distinguishing Time Concepts

### 1.1. Execution Effort

Effort is the amount of active work people or teams must perform. In software testing, effort can include:

- Analyzing requirements and risks.
- Designing test cases, test data, and oracles.
- Preparing environments or configurations.
- Writing, reviewing, and maintaining automated scripts.
- Executing manual tests.
- Investigating defects and collecting evidence.
- Retesting fixes and running regressions.
- Analyzing results, reporting, and confirming completion.

Effort is commonly measured in:

- **Person-hour:** one person working for one hour.
- **Person-day:** standardized effort equivalent to one person's working day.
- **Person-week:** standardized effort equivalent to one person's working week.

Units like person-days or person-weeks must state their convention explicitly. For instance, an organization may define one person-day as 8 productive hours, whereas real workdays may yield fewer due to meetings, support, or other duties. Never assume every organization shares the same definition.

Effort is not calendar days. A 16-person-hour task can be finished in 2 days by one fully dedicated person, in 1 day by two people if divisible, or span a week if the assignee can spare only a few hours per day.

### 1.2. Execution Time

Execution time is the duration an activity is actively running. Distinguish two types:

- **Human-attended execution time:** time a tester actively operates, observes, or makes decisions.
- **Machine execution time:** time CI, test runners, browsers, simulators, or test systems are running.

For example, an automated suite runs for 45 minutes. A tester may spend only 10 minutes triggering it and reviewing results; most of the 45 minutes is machine execution time. Machine runtime should not be counted as 45 minutes of tester effort, even though runners, devices, or environments remain occupied during that span.

Execution time is part of elapsed duration. It can consume machine resources without consuming corresponding human person-hours.

### 1.3. Waiting Time

Waiting time is the period during which work cannot advance while awaiting a prerequisite or resource. In testing workflows, this includes waiting for:

- Environment or account provisioning.
- Test data generation or approval.
- Build or deployment completion.
- Free CI runners or test devices.
- Vendor or sandbox responses.
- Developers to fix defects.
- Authorized sign-off on business rules.
- Deployment windows or permitted testing slots.
- Background jobs, queue processing, or data synchronization.
- Security approvals, access grants, or configuration changes.

Waiting time does not mean valueless time. Some waits are necessary conditions for progress. However, track it separately to spot bottlenecks and avoid counting it as effort.

### 1.4. Elapsed Time / Calendar Duration

Elapsed time is the actual span from a start milestone to an end milestone. If a test request starts at 09:00 Monday and finishes at 15:00 Wednesday, elapsed time is 54 clock hours, regardless of whether the tester worked only 7 hours.

Elapsed time can include:

- Active working time.
- Machine execution time.
- Queue time.
- Dependency waiting time.
- Evenings, weekends, and holidays.
- Paused or blocked periods.

When reporting, clarify whether figures use **clock hours**, **calendar days**, or **working days**. These differ whenever weekends, holidays, or shift schedules intervene.

### 1.5. Lead Time and Cycle Time

These two terms are commonly used in workflow analysis:

- **Lead time:** time from when a request is logged or committed until results are delivered.
- **Cycle time:** time from when active work actually begins until completion.

A request may sit in a backlog for 5 days before being picked up, then take 3 days from start to finish. Under those milestones, lead time is 8 days; cycle time is 3 days. Effort inside those 3 days might be only 9 person-hours.

Define start and end milestones clearly within your team's workflow. Otherwise, lead time and cycle time metrics across teams cannot be compared.

### 1.6. Quick Comparison Table

| Metric | Question Answered | Common Units | Example |
|---|---|---|---|
| Effort | How much human labor is needed? | Person-hours, person-days | Tester works 4 hours |
| Human active time | How long is a person directly hands-on? | Hours, minutes | Investigates bug for 50 minutes |
| Machine execution time | How long does the machine run the task? | Seconds, minutes, hours | CI suite runs 35 minutes |
| Waiting time | How long does work sit waiting? | Hours, calendar days | Waits 1.5 days for environment |
| Elapsed duration | How long from start to finish? | Clock hours/calendar days | Completes after 3 days |
| Lead time | How long from request logged to delivery? | Calendar or working days | 8 days |
| Cycle time | How long from work started to completion? | Calendar or working days | 3 days |

Quantities may overlap on the calendar timeline and must not be summed or converted arbitrarily. For instance, a 30-minute suite run occurring while a tester analyzes results from another suite does not create 60 minutes of elapsed time.

## 2. Why Separate Effort from Waiting Time?

### 2.1. Accurate Resource Planning

If a task needs 6 person-hours yet waits 2 days for an environment, adding more testers will not necessarily pull in the finish date. The bottleneck is the environment. Conversely, if work needs 40 hours of effort yet only one person has 2 free hours per day, completion stretches even with zero external dependencies.

Separating the two answers the right questions:

- How many people and which skills are needed?
- When can work start?
- Which resources must be ready?
- What portions can run in parallel?
- Is the bottleneck execution capacity or waiting time?

### 2.2. Avoid Misestimating Completion Dates

Effort does not directly determine completion dates. Delivery dates also depend on:

- Start date.
- Work schedules and holidays.
- Percentage of time assignees can dedicate to the task.
- Number of people able to work in parallel.
- Dependencies between tasks.
- Shared resources.
- Machine runtime and execution windows.
- Risks, rework, and waiting times.

For example, 12 person-hours does not equal 1.5 calendar days. If the tester can dedicate only 3 hours per day to that task, effort alone requires at least 4 working days before even counting environment waits or bug fixes.

### 2.3. Identify the Real Bottleneck

Testing delays can stem from different root causes:

- Effort ran higher than expected due to scope or complexity.
- People with required skills were unavailable.
- Environments were unstable or waited on access grants.
- CI runners or devices were queued.
- Defects required developer fixes before retesting.
- Business owners had not confirmed expected results.
- Testing windows opened only during specific hours.

Without categorizing causes, teams often react by adding staff when the real bottleneck is approvals, environments, or dependencies.

### 2.4. Measure Improvement Impact

Separating effort from waiting time lets teams measure the effect of improvements:

- Automated data generation reduces preparation effort.
- Adding runners reduces queue time.
- Stable environments reduce blocked time.
- Faster approval workflows reduce waiting time.
- Regression automation reduces repetitive execution effort.
- Better requirement quality reduces clarification and rework effort.

Looking solely at total elapsed time obscures which improvement drove the change and where gains came from.

## 3. Breaking a Testing Task Into Effort and Waiting Time

### 3.1. Use a Work Breakdown Structure

Break work into small enough activities to estimate and track. Example for a payment feature:

| Activity | Expected Effort | Waiting or Machine Time | Dependency Conditions |
|---|---:|---|---|
| Clarify rules | 1.5 hours | Waiting for business sign-off may take 1 day | Business owner |
| Prepare data | 2 hours | Waiting for test accounts 4 hours | Permissions and environment |
| Design tests | 3 hours | Negligible | Confirmed rules |
| Write automation | 5 hours | CI runs 20 minutes | API and environment ready |
| Integration testing | 2 hours | Waiting on sandbox 30 minutes | Third-party provider |
| Investigate and report | 2 hours | May wait for logs/traces export | Observability |

This table isolates active effort from waiting periods. Avoid summing all wait times across activities if they happen concurrently or overlap.

### 3.2. Track Time by Status

A practical method is categorizing task statuses:

- **Ready:** prerequisites met, eligible to start.
- **In progress:** actively being worked on.
- **Running:** machine or system is executing tests.
- **Waiting:** waiting on a dependency or resource.
- **Blocked:** unable to proceed due to an unresolved issue.
- **Review:** awaiting review or approval.
- **Done:** completed per criteria.

Record timestamps for entering and leaving each status. That reveals how much time work spends in each state rather than logging only start and completion dates.

### 3.3. Distinguish Waiting from Blocked

Definitions vary slightly across teams, so agree on conventions:

- **Waiting:** awaiting a known event or condition, such as waiting for CI completion or a scheduled testing window.
- **Blocked:** unable to progress due to an unresolved issue or decision, such as a broken environment, missing permissions, or conflicting requirements.

Waiting can be normal workflow behavior. Blocked usually requires an owner and unblocking action. Neither represents active effort, yet they carry different management implications.

### 3.4. Avoid Double-Counting Overlapping Time

Someone may wait on CI while working on another task. That interval is waiting time for the test run, not necessarily idle time for the person. An environment may run automated tests while a tester reviews other results.

When measuring, separate by subject:

- **Task elapsed:** wall-clock time elapsed for a single task.
- **Person effort:** human labor time spent by an individual.
- **Resource occupancy:** duration a resource like a runner, device, or environment is tied up.
- **Queue time:** time waiting for a resource before starting.
- **Execution duration:** time a job actively runs.

Do not sum overlapping spans into one total when calculating lead time or effort.

## 4. Estimating Effort and Calendar Time Separately

### 4.1. Estimate Effort by Activity

For each activity, estimate effort based on:

- Scope and case count.
- Business logic complexity.
- Current system understanding.
- Reusability of existing test assets.
- Assignee skills.
- Stability of product and environments.
- Effort for setup, investigation, and reporting.
- Likelihood of rework.

Split effort by role when helpful—e.g., tester, developer, DevOps, or domain expert. A 10-hour task may comprise 4 tester hours, 3 developer hours, and 3 platform engineer hours; it does not mean one person works 10 consecutive hours.

### 4.2. Estimate Schedule from Available Capacity

Available capacity is the time a person or resource can genuinely dedicate to the work in a calendar window.

For instance, a tester works 8 hours daily yet can dedicate only 50% to this project due to meetings, support, and other duties. Project capacity is roughly 4 hours/day. A 12-hour task needs about 3 working days assuming no dependencies and steady allocation.

Simple formula:

```
Expected working duration (days) =
    Effort (person-hours)
    / Dedicated task capacity (hours/day)
```

This formula estimates active processing duration from capacity alone. It excludes holidays, dependencies, queues, machine runtimes, and rework.

### 4.3. Account for Work Calendars and Leave

When translating effort to completion dates, determine:

- Daily working hours.
- Working days per week.
- Holidays and team leave.
- On-call shifts or time-zone schedules.
- Allowed environment usage windows.
- Maintenance windows or deployment freezes.
- Backups when primary owners are absent.

For example, 8 hours of effort starting at 15:00 Friday will not finish at 23:00 that day if the team stops at 17:00. The remainder carries into the next working day.

### 4.4. Use Range Estimates Under Uncertainty

Do not fabricate precision when dependencies are unknown. Estimate in ranges:

- Optimistic: favorable conditions and zero rework.
- Most likely: based on experience and normal conditions.
- Pessimistic: slow dependencies, bugs, or extra investigation.

For example, test design effort might be estimated at 3–5 hours, while waiting for business confirmation spans from a few hours to 2 calendar days. Track those two ranges separately because reducing their uncertainties requires different actions.

### 4.5. Do Not Convert Story Points Directly Into Person-Days

Story points or relative units express complexity, uncertainty, and relative size under a team's working model. Never treat 1 point as a fixed number of hours unless supported by calibrated data and explicit team agreements.

If using velocity for sprint forecasting, pair it with team calendars, capacity, dependencies, and completion history. Velocity is not a direct measure of individual effort and cannot automatically translate into calendar dates for individual tasks.

## 5. Accounting for Dependencies and the Critical Path

### 5.1. Testing Tasks Have Predecessor–Successor Relationships

Some activities start only once prior conditions finish:

- Test design needs clarified requirements or rules.
- Integration testing needs ready services and data.
- E2E needs completed deployments.
- Retesting needs deployed fixes.
- Regression needs stable builds.
- Performance testing needs provisioned infrastructure and datasets.

A small-effort task can still dictate the final completion date if it sits on a long dependency chain.

### 5.2. Illustrative Dependency Diagram

~~~mermaid
flowchart LR
    A[Clarify requirements<br/>2h effort] --> B[Design tests<br/>4h effort]
    C[Provision environment<br/>1 day wait] --> D[Prepare data<br/>2h effort]
    B --> E[Execute integration<br/>3h effort]
    D --> E
    E --> F[Analyze and report<br/>2h effort]
~~~

In this example, environment provisioning is a calendar wait. While waiting on the environment, the team can design tests in parallel yet cannot finish integration testing. Completion depends on whichever branch finishes latest.

### 5.3. Critical Path

The critical path is the chain of dependent activities that determines the earliest possible completion time of the whole plan. Delays on any critical-path task typically delay the final milestone unless sequence or resources change.

In testing, the critical path can pass through:

- Business rule sign-off.
- Environment provisioning.
- Build deployment.
- Integration test execution.
- Blocking defect fixes.
- Retesting and approval.

Adding testers will not shorten the critical path if the bottleneck is a shared environment or an external decision.

### 5.4. Conditional Parallelization

Tasks can run in parallel when:

- Work is independent in data and state.
- Enough people possess the needed skills.
- Environments and runners have sufficient capacity.
- No write conflicts occur on shared data.
- Results can be merged and evaluated cleanly.

Not every task splits cleanly in half. Two people writing tests for the same flow can raise coordination effort or cause collisions. Weigh splitting, communication, and integration costs.

## 6. Measuring Waiting Time in the Testing Workflow

### 6.1. Categorize Waiting Sources

Standardized reason codes can be used:

| Code | Waiting Source | Example | Improvement Direction |
|---|---|---|---|
| ENV | Environment | Waiting for environment provisioning or repair | Automate provisioning, improve stability |
| DATA | Data | Waiting for seeds, accounts, or data approval | Factories, self-service, and data workflows |
| BUILD | Build/deployment | Waiting for artifacts or rollouts | Optimize pipelines and safe caching |
| QUEUE | Resource queue | Waiting for runners or devices | Orchestration, add capacity, or prioritization |
| APPROVAL | Approval | Waiting on business, security, or release owner | Define SLAs and delegates |
| EXT | External dependency | Waiting on sandboxes or vendors | Controlled mocks, stable sandboxes, joint schedules |
| DEFECT | Bug fix | Waiting for fixes and redeployment | Triage, ownership, and feedback loops |
| WINDOW | Schedule window | Waiting for deployment or test slots | Book early, open suitable windows |
| ASYNC | Async processing | Waiting on queues, jobs, or sync | Track states and completion conditions |

Reason codes should be detailed enough for analysis without overwhelming users with too many choices. Start with a few core categories and refine from actual data.

### 6.2. Record Timestamps for Status Transitions

For each task or test run, log key milestones:

- Created / requested.
- Ready.
- Started.
- Submitted to queue.
- Execution started.
- Execution completed.
- Waiting for review.
- Unblocked.
- Retest started.
- Done.

From these milestones, calculate:

- Time from request to ready.
- Queue time.
- Execution time.
- Review wait time.
- Blocked duration.
- Time from first run to final confirmation.

Do not record every timestamp if it lacks management value. Pick milestones tied to decisions or bottlenecks targeted for improvement.

### 6.3. Measure Waiting Time by Root-Cause Group

For example, a test run may go through:

| Stage | Duration | Classification |
|---|---:|---|
| Waiting for environment | 1 working day | ENV |
| Manual prep and execution | 3 hours | Effort |
| Waiting for runner | 40 minutes | QUEUE |
| CI execution | 25 minutes | Machine execution |
| Result analysis | 45 minutes | Effort |
| Waiting for business confirmation | 4 hours | APPROVAL |
| Update report | 30 minutes | Effort |

Human effort is 4 hours 15 minutes. Waiting time totals 1 working day plus 40 minutes and 4 hours, assuming non-overlapping spans. Machine execution time is 25 minutes. Elapsed time is calculated from start timestamp to end timestamp on the calendar, accounting for working hours and real timing—not a naive sum of rows if spans overlap.

### 6.4. Track Aging of Waiting Work

A useful indicator is the age of items sitting in waiting or blocked states. Long-waiting items may need escalation even when remaining effort is tiny.

Track:

- Count of waiting tasks by reason.
- Median and p90 waiting time.
- Oldest waiting task.
- Count of tasks breaching internal SLAs.
- Percentage of tasks blocked past a threshold.
- How often a task bounces between in progress and waiting.

Never look solely at averages; a few long-waiting requests can severely derail a release.

## 7. Managing Capacity and Shared Resources

### 7.1. Distinguish Human Capacity from Technical Resources

Testing resources extend beyond tester headcount. They can include:

- Testers, developers, QA leads, and domain experts.
- CI runners, agents, containers, and virtual machines.
- Mobile devices, browsers, and licenses.
- Integration, staging, or sandbox environments.
- Test accounts, tenants, and test data.
- Hardware rigs, labs, or dedicated networks.
- Partner services and API quotas.

A test might take 1 hour of tester effort yet tie up a lab device for 4 hours. Record human effort and resource occupancy separately.

### 7.2. Calculate Available Capacity

Real capacity must subtract time spent on other activities:

- Meetings and syncs.
- Production support.
- Reviews and mentoring.
- Leave and holidays.
- Operational or on-call duties.
- Other higher-priority tasks.

For example, a team has 3 testers, each working 8 hours/day. If each averages 60% allocation to the test plan, expected capacity is:

```
3 people × 8 hours/day × 60% = 14.4 person-hours/day
```

This is estimated capacity, not a promise that all hours apply interchangeably to every task type. Account for skills, schedules, and actual allocations.

### 7.3. Shared Resources Create Queues

If multiple teams share an environment or runner pool, work queues up. Adding testers will not shrink queues unless runner or device counts rise too.

Identify:

- Which resources are constrained.
- Who holds booking or prioritization authority.
- Whether safe parallel execution is possible.
- Average usage duration.
- Failure rates or maintenance windows.
- Whether fallback options exist.
- How overruns beyond booked slots are handled.

### 7.4. Avoid Sustained 100% Resource Utilization

If every tester, runner, or environment runs at 100% allocation continuously, any urgent task or minor incident creates massive queues. Keeping reserve capacity absorbs variability and handles surprises.

Never judge efficiency solely by utilization rate. High utilization often brings rising lead times and long waits. Balance utilization, throughput, quality, and completion time.

## 8. Calendar-Based Test Scheduling

### 8.1. Schedule Using Both Effort and Dependencies

A plan should reflect:

- Effort by activity and role.
- Responsible person or resource.
- Earliest start date.
- Dependencies and readiness conditions.
- Machine execution time.
- Expected waiting windows.
- Expected completion date.
- Uncertainty buffers.
- Decision or approval milestones.

Do not simply sum effort and divide by headcount. Check whether activities can run in parallel and whether resources support it.

### 8.2. Example Scheduling a Regression Cycle

Suppose a regression cycle involves:

- Data preparation: 3 person-hours.
- Scope review: 2 person-hours.
- Automated suite run: 1 machine hour.
- Manual testing: 6 person-hours.
- Analysis and reporting: 2 person-hours.
- Environment wait: expected 1 working day.
- Blocking bug fix wait: uncertain, may arise.

Total human effort is 13 person-hours. Machine runtime is 1 hour. Environment wait is 1 working day. If two testers handle review and data preparation in parallel while waiting on the environment, part of that work sits off the critical path. Completion dates must follow actual calendars and dependencies—not mechanically taking 13 hours divided by 8 plus 1 day.

### 8.3. Define Buffers

A buffer is contingency reserved for uncertainty, such as:

- Environments failing to be ready on schedule.
- Defects emerging that require retesting.
- Slow vendor responses.
- Data needing cleanup or regeneration.
- A specialist being absent.

Specify which risk each buffer covers and trigger conditions for using it. Never bury hidden buffers in every task and destroy variance visibility.

### 8.4. Update Forecasts from Actual Data

As data arrives from test cycles:

- Compare planned vs. actual effort.
- Compare planned vs. actual waiting time.
- Classify causes of variance.
- Spot recurring dependencies.
- Update estimates and assumptions.
- Alert early when milestones risk slipping.

Never use variance for individual blame. The goal is improving forecasts and workflows.

## 9. Measurement and Reporting

### 9.1. Metrics to Track

| Metric | Interpretation | Management Question |
|---|---|---|
| Estimated effort | Planned effort | Did we budget the right workload? |
| Actual effort | Realized effort | How much labor did the work consume? |
| Waiting time | Time spent waiting | Where are the bottlenecks? |
| Execution duration | Runtime of machines or activities | How long do suites or jobs run? |
| Cycle time | Start of active handling to completion | How fast does work flow? |
| Lead time | Request logged to delivery | How long do requesters wait? |
| Queue time | Waiting for resources | Are runners, devices, or environments lacking? |
| Rework effort | Effort spent redoing work | What causes repeated work? |
| Blocked age | Age of blocked items | Which issues need immediate unblocking? |
| Resource utilization | Degree of resource usage | How is capacity being used? |

Never use a single metric alone to judge individual productivity. Low actual effort might reflect heavy waiting rather than high efficiency.

### 9.2. Report Both Effort and Calendar Progress

A concise report should cover:

- Planned vs. actual total effort.
- Effort by role or activity group.
- Machine execution time.
- Waiting time by root cause.
- Elapsed duration, lead time, or cycle time against milestones.
- Currently waiting tasks and their wait age.
- Variances, risks, and actions.
- Updated completion forecast.

Example:

> The test cycle took 18 actual person-hours vs. 16 planned. Automated suites ran 55 minutes. Elapsed time from request intake to delivery was 4 working days; 1.5 days were spent waiting for environments and 0.5 days waiting for business confirmation. The 2-hour effort overrun came from added error cases. The current schedule bottleneck is environment provisioning time, not tester capacity.

Reporting this way directs improvements to the real constraint.

### 9.3. Analyze Trends Rather Than Single Runs

Single runs get skewed by anomalies. Track across cycles to identify:

- Common waiting reason categories.
- Typical environment delays.
- Which defect types inflate retest effort.
- Runner queue peaks by day or hour.
- Lead-time shifts after automation.
- Blocked task ratios.
- Forecast vs. actual gaps.

Keep definitions and calculations consistent across periods to avoid skewed comparisons.

## 10. Comprehensive Example: A Blocking Defect in Integration Testing

Suppose a team must verify a payment flow after receiving a bug fix.

### 10.1. Work Breakdown

| Work Item | Human Effort | Waiting / Machine Time | Dependency |
|---|---:|---|---|
| Review defect and criteria | 1 hour | Wait 3h for PO confirmation | Business owner |
| Prepare data | 1.5 hours | Wait 2h for sandbox account | Test data owner |
| Implement fix | 2 hours developer | CI/build runs 20 minutes | Source review |
| Deploy integration | 0.5 hours | Wait 1h for environment | Platform |
| Retest and related checks | 2 hours tester | Test runner executes 15 minutes | Deployment |
| Analyze and close defect | 1 hour | Wait 2h for review | QA owner |

Total human effort is 8 hours across different roles. Machine runtime is 35 minutes. Waiting intervals may run sequentially or overlap depending on scheduling; compute elapsed duration from actual timestamps.

### 10.2. Scheduling Approach

While awaiting PO confirmation, the tester prepares data independent of unclear rules. While the developer implements the fix, QA reviews test cases. Once the environment is ready, deployment and retesting begin.

If the sandbox account is a blocking prerequisite granted by only one person, adding testers will not reduce wait time. If retesting needs 2 effort hours yet the tester has only 1 free hour daily, the completion date must reflect that real capacity.

### 10.3. Reporting Approach

- Effort by role and activity.
- Machine execution time.
- Waiting time across PO, sandbox, and environment.
- Duration from defect intake to closure.
- Causes of schedule variance against plan.
- Actions to cut wait time in the next cycle.

The team can conclude that effort matched estimates yet lead time stretched due to sandbox provisioning and approvals. That insight informs targeted fixes to permission workflows and test data prep.

## 11. Common Mistakes

1. **Combining effort and elapsed time:** skews staffing forecasts or delivery dates.
2. **Counting CI runtime as tester effort:** conflates machine execution with human labor.
3. **Ignoring waiting time:** hides bottlenecks from environments, data, or approvals.
4. **Summing all wait times:** double-counts parallel waiting intervals.
5. **Assuming 1 person-day always equals 8 productive hours:** ignores meetings, support, and real schedules.
6. **Dividing effort mechanically by headcount:** assumes perfect divisibility and zero coordination overhead.
7. **Omitting waiting/blocked reasons:** reveals delays without revealing causes.
8. **Equating waiting with blocked:** blurs normal process waits with issues needing intervention.
9. **Ignoring shared resources:** adds people while runners, devices, or environments remain bottlenecks.
10. **Maximizing utilization:** creates queues and destroys agility for surprises.
11. **Treating story points as fixed person-hours:** invents false precision and breaks comparisons.
12. **Failing to update forecasts:** leaves stale completion dates standing after dependencies or capacity shift.
13. **Judging individuals with one metric:** ignores complexity and uncontrollable wait times.
14. **Leaving lead/cycle time milestones undefined:** makes cross-team metrics incomparable.

## 12. Checklist for Separating Execution Effort from Calendar Waiting Time

- [ ] Effort is estimated separately by activity and role.
- [ ] Person-hour / person-day conventions are explicitly defined.
- [ ] Machine execution time is separated from human effort.
- [ ] Waiting time is categorized by source and root cause.
- [ ] Waiting and blocked have consistent definitions.
- [ ] Start/end milestones for elapsed time, lead time, and cycle time are defined.
- [ ] Overlapping spans are not double-counted.
- [ ] Working calendars, holidays, shifts, and time zones are accounted for.
- [ ] Available capacity reflects competing duties and required skills.
- [ ] Dependencies and the critical path are shown in the plan.
- [ ] Shared resources like runners, environments, devices, and sandboxes are managed.
- [ ] Buffers tie to explicit risks and assumptions.
- [ ] State-transition timestamps capture enough detail to analyze wait times.
- [ ] Actual effort and waiting time are compared against estimates.
- [ ] Reports clearly state delay causes and unblocking actions.
- [ ] Metrics drive process improvement rather than unfounded individual blame.

Separating execution effort from calendar waiting time keeps test plans grounded in both workload volume and real delivery constraints. When effort, machine runtime, waiting time, and elapsed duration are tracked separately, teams allocate resources more accurately, spot bottlenecks, forecast realistic dates, and pick improvements with clear impact.
