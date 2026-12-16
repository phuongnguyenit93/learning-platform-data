# Non-Functional Testing: Quality Characteristics to Evaluate

A ticketing system may perform all its functions accurately: searching trips, selecting seats, paying, and issuing tickets. However, if the trip search page takes 20 seconds during peak hours, customers cannot complete actions via keyboard, ticket data leaks between two accounts, or the system takes hours to recover after an incident, the product still fails to achieve the quality users and the business need.

These issues relate to the product's **quality characteristics**. **Non-functional testing** evaluates how a system operates and how well it satisfies quality attributes such as performance, security, reliability, usability, compatibility, and recoverability. It helps answer questions such as: how fast is the system under defined load conditions, how is data protected, can users complete tasks easily, and how does the system respond when a service fails.

This lesson belongs to the **Test Types** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. Learners will understand how to distinguish functional and non-functional requirements, convert quality attributes into evaluable criteria, choose suitable test types, prepare representative environments and data, measure results, and prioritize by risk.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain non-functional testing and distinguish it from functional testing.
2. Identify common quality characteristics that need evaluation and understand their meaning in context of use.
3. Translate qualitative requirements like "fast", "secure", or "easy to use" into criteria with conditions, measurements, and approved thresholds.
4. Distinguish performance test types such as load, stress, spike, endurance, and scalability testing.
5. Define objectives and scopes for security, usability/accessibility, compatibility, reliability, and recovery testing.
6. Prepare environments, data, workloads, and observation tools suited to the test.
7. Analyze results by thresholds, distributions, risks, and environmental limitations.
8. Produce reports and quality characteristic coverage matrices to support release decisions.

## 2. What Is Non-Functional Testing?

**Non-functional testing** evaluates a system's quality attributes and operational constraints. Depending on requirements, it can measure or observe:

- How quickly and consistently the system responds.
- How many users or transactions the system serves over a given period.
- How the system protects data and prevents unauthorized access or behavior.
- Whether users can learn, understand, and complete tasks easily.
- Whether the system behaves consistently across supported devices, browsers, and environments.
- Whether the system continues or recovers when components fail.
- Whether the system can be installed, configured, maintained, and scaled as needed.

The term "non-functional" does not mean unimportant or untestable. These attributes often directly impact usability, operating costs, reputation, and product risk.

### 2.1. Distinguishing Functional and Non-Functional Testing

| Perspective | Functional Testing | Non-Functional Testing |
|---|---|---|
| Core question | Does the system do the right things? | How well does the system perform and operate? |
| Basis | Business rules, behavioral requirements, API contracts | Quality requirements, SLOs/SLAs, standards, usage context |
| Ticketing example | Customer selects a seat and completes payment | Trip search responds within threshold; ticket data is protected |
| Outcome | Pass/fail against expected behavior and state | Meets/misses quality thresholds or criteria under measurement/evaluation |
| Techniques | Test cases, decision tables, state transition, E2E | Performance, security, usability, compatibility, resilience |

The two groups often overlap. For instance, when testing payment retries, a team verifies functional idempotency while also assessing reliability during network interruptions. Classification depends on the **objective and attribute being evaluated**, not solely on the tool or screen used.

### 2.2. Example: One Feature with Multiple Quality Attributes

For a trip search feature:

- **Functional:** returns trips matching the entered origin, destination, and date.
- **Performance:** returns results within the required time at the specified load.
- **Usability:** filter labels, loading states, and errors are easy to understand.
- **Compatibility:** works on devices/browsers listed in the support matrix.
- **Security:** does not expose search data or personal info outside authorized scope.
- **Reliability:** does not return wrong data or leave unhandled broken connections when a dependent service fails.

A test suite that only verifies the trip list is accurate is not enough to conclude the feature meets all quality requirements.

## 3. Quality Characteristics and Turning Them into Test Criteria

A quality characteristic is a product attribute meaningful to users, owners, or operations. A useful quality requirement describes **context, conditions, measurements/observations, and acceptance levels**.

### 3.1. Formula for Writing a Testable Criterion

A simple template:

> Under **condition/context X**, when **actor or workload Y** performs **task Z**, the system must achieve **metric/observation M** with **threshold N**, measured by **method P**.

Example:

> In the finalized performance environment, when trip search load is sustained at 100 requests/second for 10 minutes with representative data, p95 response time does not exceed 2 seconds and error rate does not exceed the approved threshold.

This example is better than "The trip search API must be fast" because it specifies load, duration, metric, and threshold. However, numbers only have validity when **approved by product/architecture/operations owners**. Testers do not invent SLOs just to have a number to write a test.

### 3.2. Factors to Clarify

| Factor | Question |
|---|---|
| User / actor | Who is affected and which roles are considered? |
| Task | Which endpoint, journey, or operation is measured? |
| Context | Which device, region, network, peak hour, or environment? |
| Workload | How many concurrent users, requests/second, data volume, and duration? |
| Metric | Measure latency, throughput, error rate, completion rate, recovery time, or what? |
| Threshold | What passes, what warns, and what is unacceptable? |
| Method | Which tools, sample size, duration, and outlier exclusion rules apply? |
| Evidence | Which logs, metrics, traces, videos, observations, or expert evaluations are saved? |

### 3.3. Common Quality Attributes

| Characteristic | Meaning | Evaluation Examples |
|---|---|---|
| **Performance efficiency** | Response time, throughput, and resource consumption | p95 latency, throughput, CPU/memory at defined workload |
| **Security** | Protecting data, functions, and systems from unauthorized access/behavior | Permission checks, authentication, sessions, sensitive data handling |
| **Reliability** | Ability to perform accurately and sustain service over defined time/conditions | Error rate, uptime, consistency, and recovery |
| **Usability / interaction capability** | Ease of learning, understanding, operating, and suitability for users | Task completion rate, user errors, completion time, and feedback |
| **Compatibility** | Ability to work/coexist with other systems, devices, and software | Browser, device, API, and interoperability matrices |
| **Maintainability** | Ease of analyzing, modifying, testing, and evolving | Structure review, static analysis, testability, and change lead time |
| **Flexibility / portability** | Ability to adapt to different environments, configurations, or deployment needs | Installation on supported environments, configuration changes, scaling |

Quality models in standards may divide or name attributes slightly differently depending on the version. When a project claims compliance with a specific standard, use the exact version and definitions in the test basis; the table above is a general learning framework, not a substitute for standard specifications.

## 4. Performance Testing

Performance testing evaluates response time, throughput, load-handling capacity, and resource consumption. The objective is not just making one request fast, but understanding overall system behavior as load changes.

### 4.1. Basic Metrics

| Metric | Meaning | Example |
|---|---|---|
| **Response time / latency** | Time from sending a request to receiving the response per defined measurement points | Trip search API takes 1.4 seconds |
| **Throughput** | Requests/transactions completed per unit of time | 120 requests/second |
| **Concurrency** | Tasks/requests actively processed simultaneously | 500 active sessions |
| **Error rate** | Proportion of failed requests or transactions as defined | 0.2% failed requests |
| **Resource utilization** | Usage of CPU, RAM, I/O, network, connection pools | Average and peak CPU |
| **Percentile** | Percentile of the response time distribution | p95 = 1.8 seconds means 95% of samples do not exceed 1.8 seconds |

**Do not look only at averages.** A system with low average latency can still force a group of users to wait a very long time. p90, p95, or p99 exposes the tail of the distribution. Record sample size, measurement method, warm-up, load duration, and any excluded errors.

### 4.2. Types of Performance Testing

| Type | Objective | Question |
|---|---|---|
| **Load testing** | Evaluate under expected or target load | At normal/peak defined load, does the system meet thresholds? |
| **Stress testing** | Push load beyond expected levels to find limits and degradation behavior | When overloaded, does the system reject gracefully or crash and lose data? |
| **Spike testing** | Create sudden load surges/drops | How does the system react when traffic rises sharply? |
| **Endurance / soak testing** | Sustain load over a long period | Are there memory leaks, exhausted connections, or gradual degradation? |
| **Scalability testing** | Assess capacity growth when adding resources | Do added instances improve throughput and latency? |
| **Volume testing** | Evaluate with large data volumes | How do queries, reports, and storage behave as data grows? |

These types can be combined into one strategy. For instance, a team may run a load test first, then increase load to find the saturation point, and follow with a soak test to catch time-based degradation.

### 4.3. Designing Workload

Workload must represent how the system is actually used:

- Ratio of search, detail view, seat hold, and payment operations.
- Concurrent sessions and rate of new session creation.
- Data distribution: popular trips, peak hours, new/old accounts.
- Ramp-up, steady-state, and ramp-down durations.
- Think time between actions when simulating human users.
- Success rates, expected errors, and retry behavior.

A test hitting one endpoint continuously can help find that endpoint's limit, but it does not adequately represent user journeys if real workloads involve multiple operations and dependencies.

### 4.4. Example Performance Criteria for Trip Search

Suppose the owner approved this illustrative requirement:

- Target load: 100 search requests/second.
- Steady duration: 10 minutes after warm-up.
- p95 response time: no more than 2 seconds.
- Error rate: below the threshold defined in the test basis.
- Environment: documented performance environment configuration.

The test report needs to preserve:

1. Build, configuration, instance count, and resources.
2. Load generation tool, virtual user count, and arrival rate model.
3. Dataset, cache state, and dependency service status.
4. Warm-up duration, measurement duration, and request count.
5. p50/p95/p99, throughput, error rate, and resource usage.
6. Logs/traces to explain bottlenecks if any.

If p95 meets 1.7 seconds yet error rate exceeds the threshold, the overall criteria still fail. Never cherry-pick one good metric to ignore another mandatory metric.

### 4.5. Example Load Script Using k6

The illustration below simulates load against a trip search endpoint. The URL and data are placeholders; replace them with authorized test endpoints, tokens, and data in a test environment. Do not run this load against production without proper authorization and planning.

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    search_trips: {
      executor: 'constant-arrival-rate',
      rate: 100,
      timeUnit: '1s',
      duration: '10m',
      preAllocatedVUs: 50,
      maxVUs: 200,
    },
  },
  thresholds: {
    http_req_duration: ['p(95)<2000'],
    http_req_failed: ['rate<0.01'],
  },
};

export default function () {
  const payload = JSON.stringify({
    origin: 'HCM',
    destination: 'DN',
    departureDate: '2027-06-01',
  });

  const response = http.post(
    'https://test.example.invalid/api/trips/search',
    payload,
    { headers: { 'Content-Type': 'application/json' } }
  );

  check(response, {
    'status is successful': (r) => r.status === 200,
  });
}
~~~

In the example, the 1% threshold is an illustrative value demonstrating how thresholds are configured; replace it with approved criteria. The `constant-arrival-rate` scenario generates a target request rate, which is not equivalent to 100 human users interacting simultaneously. When simulating user sessions, choose an appropriate executor and think time.

### 4.6. Interpreting Results and Finding Bottlenecks

When performance falls short, do not just write "API is slow". Correlate:

- Latency at client, gateway, and each service.
- CPU, memory, garbage collection, I/O, and network.
- Connection pools, locks, queue depth, and database queries.
- Cache hit/miss ratios and external service latency.
- Error rates, timeouts, retries, and dropped requests.

Measurements show **what happened under test conditions**; traces and metrics help locate the root cause. Do not deduce causes from a p95 chart alone.

## 5. Security Testing

Security testing evaluates a system's ability to protect information, resources, and functions against unauthorized access or behavior. The goal is to verify required security controls and uncover weaknesses within authorized boundaries.

### 5.1. Aspects Commonly Tested

- **Authentication:** do users prove their identity according to policy?
- **Authorization:** can users access only their permitted resources and actions?
- **Session management:** are session expiry, logout, revocation, and permission changes handled properly?
- **Data protection:** is sensitive data protected in transit, at rest, and on display?
- **Input handling:** is untrusted data validated, queried, and rendered safely?
- **Audit/logging:** are critical events traceable without leaking secrets?
- **Configuration:** are debug modes, default permissions, secrets, and unnecessary services controlled?
- **Abuse resistance:** do rate limits and anti-abuse rules work as required?

### 5.2. Example Test Conditions

| Test Condition | Preconditions | Expected |
|---|---|---|
| Customer A accesses customer B's ticket | Two independent accounts, each with a test ticket | Request rejected per contract; no details of ticket B disclosed |
| Expired token | Valid expired test token | Request to protected data rejected |
| Regular user calls admin API | Account with user role | Admin operation is not executed |
| Reuse session after logout | Valid session before logout | Session invalidated per policy |
| Secrets in logs | Create test transaction with dummy sensitive data | Logs do not record raw secrets/credentials against policy |

Hiding a button in the UI does not prove backend authorization is correct. Tests should call APIs directly in authorized environments and check both responses and non-disclosure of data.

### 5.3. Scope and Safety in Security Testing

Security testing requires clearly defined assets, environments, permissions, timing, and methods. Penetration testing, fuzzing, or tests that generate load or write data must stay within approved scope. Never test systems or accounts outside authorized access.

Reports should describe reproduction conditions, affected assets, sanitized evidence with sensitive data masked, impact severity, and remediation recommendations. Never include real passwords, tokens, private keys, or personal data in reports.

## 6. Usability and Interaction Capability Testing

Usability testing evaluates whether target users can learn, understand, and complete tasks effectively, accurately, and with adequate satisfaction. Tests often combine user observation, brief interviews, timing/error measurement, and analysis of points of confusion.

### 6.1. Questions to Answer

- Do users understand the purpose of each step?
- Can they locate the needed features?
- Are labels, messages, and statuses clear?
- When making a mistake, do they know how to recover and continue?
- Can they complete tasks without assistance?
- Is the task effective for the defined user group and context?

### 6.2. Ticket Purchasing Journey Example

Give representative users a task: "Find a trip on the selected date, pick a seat, do a test checkout, and locate the purchased ticket."

You can observe:

- Task completion rate.
- Completion time.
- Number of wrong clicks or backtracks.
- Points where users pause long or ask for help.
- Understanding of pricing, departure time, and payment status.
- Feedback after completion.

Do not simply ask "Do you like the interface?". Observing actual behavior often exposes problems participants do not articulate themselves.

### 6.3. Distinguishing Usability Testing from UI Automation

UI automation can verify that a button works, a field appears, or a scripted flow runs. It cannot evaluate whether users understand labels, feel confident, or know how to recover from errors.

Usability testing typically requires representative participants, tasks, contexts, and structured observation methods. Automation can complement it by checking basic operability and UI regression.

## 7. Accessibility Testing

Accessibility testing evaluates whether users with diverse abilities and interaction methods can access, understand, and use the product. It relates to usability yet has specific criteria for assistive technologies and access barriers.

Aspects commonly reviewed:

- Keyboard navigation and focus order.
- Accessible names, roles, and states of UI components.
- Input field labels and error messages.
- Color contrast and content zoom capability.
- Alternative text for meaningful images.
- Captions/transcripts for audio/video content when applicable.
- Support for screen readers and assistive technologies.
- Not relying on color alone to convey status.

### 7.1. Example Test Conditions

| Condition | Check Method | Expected |
|---|---|---|
| Keyboard-only booking | Tab, Shift+Tab, Enter, Space through flow | Focus visible, logical order, and primary actions executable |
| Station input error | Leave empty or enter invalid value | Error linked to field with clear message |
| Seat selector component | Use screen reader | Seat name and available/selected/unavailable status announced |
| Departure time text | Zoom interface | Content not clipped and critical info not lost |

Accessibility should not be checked only at the end of a project. Reviewing designs and components early prevents building barriers that are costly to fix later.

## 8. Compatibility and Interoperability Testing

Compatibility testing evaluates whether the product works properly in supported environments without unintended conflicts. Interoperability focuses on the ability to exchange and coordinate data with other systems.

### 8.1. Compatibility Matrix

Dimensions may include:

- Operating system and version.
- Browser and version.
- Device, screen size, and resolution.
- Language, locale, date/time, and currency formats.
- Network configuration and connection type.
- API or client version.
- External systems and integration contracts.

You do not necessarily test every combination. Select the matrix based on user segments, usage data, official support commitments, and risk. Document tested and untested combinations.

### 8.2. Interoperability Testing

For example, the ticketing system sends requests to a payment gateway:

- Data types, currency units, and reference codes match the contract.
- Success/failure responses map properly.
- Timeouts and callbacks follow rules.
- Contract versions are compatible.
- Duplicate or late messages do not corrupt state.

A system can run well standalone yet fail to interoperate with a partner's API version. Therefore, contract tests and integration tests provide vital interoperability evidence.

## 9. Reliability, Resilience, and Recovery Testing

Reliability testing evaluates a system's ability to perform required functions over a defined duration and set of conditions. Resilience testing focuses on how the system withstands and recovers from faults or disruptions. Recovery testing evaluates the ability to restore the system/data to an appropriate operational state.

### 9.1. Related Concepts

| Concept | Meaning | Test Question |
|---|---|---|
| Reliability | Ability to operate accurately and steadily over time | Do error rates or behavior degrade? |
| Availability | Readiness of service when needed | Can users use the service within required windows? |
| Fault tolerance | Ability to keep delivering service when faults occur | Does a single instance or dependency failure stop the whole system? |
| Resilience | Ability to withstand, degrade gracefully, and recover | How does the system react under cascading faults or load surges? |
| Recoverability | Ability to restore services and data | How long to recover and how much data is lost? |

### 9.2. Sample Checks

- Notification service stops: booking is still persisted accurately and notifications are retried per policy.
- Payment timeout: order status is not marked PAID without authoritative confirmation.
- Duplicate message delivered: two tickets are not issued for one booking.
- Instance restarted: confirmed transactions are not lost.
- Backup restored: restored data meets integrity criteria and recovery point target.
- Database connection interrupted: system fails cleanly without writing inconsistent partial states outside rules.

Fault-injection tests must occur in authorized environments and scopes with recovery plans. Never disrupt production outside approved plans.

### 9.3. RTO and RPO

- **RTO (Recovery Time Objective):** the maximum target time to restore service after disruption as defined by the organization.
- **RPO (Recovery Point Objective):** the maximum acceptable data loss, usually expressed as a time interval of data.

Illustrative example: service must recover within 30 minutes (RTO) and tolerate at most 5 minutes of data loss (RPO). These are hypothetical thresholds; business and operations owners must determine real ones based on impact and requirements.

Recovery testing does not just verify that a backup command completes. You must restore into a test environment and verify data, consistency, login ability, and completion of essential tasks.

## 10. Maintainability, Flexibility, and Portability Testing

These attributes typically require combining reviews, static analysis, configuration checks, and deployment tests.

### 10.1. Maintainability

Evaluates how easily a product can be analyzed, modified, tested, and extended:

- Are module structure and dependencies clear?
- Does changing one rule cause unintended side effects?
- Do logs and documentation support investigation?
- Can the test suite rerun and pinpoint defects?
- Does code complexity or duplication exceed internal criteria?

Reviews and static analysis usually supply primary evidence. Dynamic tests confirm changes do not break behavior, but do not by themselves assess overall maintainability.

### 10.2. Flexibility / Scalability

Evaluates adaptability when load, configuration, or scale changes. Examples:

- Does increasing instances improve capacity as expected?
- Can load limits or configurations be changed without editing code?
- Does the system work properly when adding regions/providers supported by the architecture?

Scalability testing can use workloads and performance measurements to evaluate horizontal/vertical scaling. Do not infer scalability merely because an application can run across multiple nodes.

### 10.3. Portability / Installability

Check:

- Installation, upgrade, and uninstallation according to instructions.
- Provisioning of new environment configuration and secrets.
- Data migration and rollback.
- Compatibility with supported platforms.
- Controlled configuration differences between staging and production.

A deployment test verifies that a release package deploys, yet post-deploy functional/smoke checks are still needed to confirm the system actually operates.

## 11. Selecting Non-Functional Test Types by Risk

Not every project requires every test type at the same depth. Select based on impact if an attribute fails, likelihood, user groups, contractual obligations, and exposure level.

### 11.1. Risk – Characteristic – Evidence Matrix

| Risk | Quality Characteristic | Test Type / Evidence |
|---|---|---|
| Customers wait too long searching trips | Performance efficiency | Load/stress/soak, p95/p99, throughput, and error rate |
| Users view other users' tickets | Security | Authorization tests, role matrix, response data inspection |
| Customers misunderstand payment status | Usability / interaction | Usability sessions, completion rates, errors, and observation |
| App breaks on supported browsers | Compatibility | Browser/device matrix and core flow tests |
| Payment timeout leaves order in wrong state | Reliability / resilience | Controlled fault injection, retry, and final state checks |
| Backup restore loses transaction data | Recoverability | Backup/restore tests, data reconciliation, RTO/RPO |
| Upgrade breaks configuration | Installability / portability | Install/upgrade/rollback tests |

### 11.2. Prioritizing Tests

Impact and likelihood scales can rank items relatively. However:

- Mandatory legal, contractual, or policy requirements cannot be skipped just because of a low risk score.
- Rare risks with catastrophic consequences may warrant dedicated evidence.
- One attribute may require multiple techniques and test levels.
- Unrepresentative environments weaken conclusions, even if tests pass.

### 11.3. Example: Scoping a Release

Suppose a release only changes how departure time is displayed:

- Prioritize compatibility/localization tests across supported time zones and locales.
- Run regression on tickets, emails, and trip detail pages since they share time data.
- Evaluate usability if the display change affects customer comprehension.
- Do not necessarily run a full stress test if the change does not affect load or performance, though this decision must rest on impact analysis.

Conversely, changes to the trip search API or database queries may require broader performance testing. Test scope must follow changes and risk, not just a fixed schedule.

## 12. Preparing Environments, Data, and Tools

### 12.1. Representative Environments

Record:

1. Build, commit, version, and feature flags.
2. Application configuration, instance count, CPU, memory, and database.
3. Network, inter-service latency, and resource limits.
4. Device, browser, OS, locale, and time zone.
5. Dependency versions and connection modes (mock, sandbox, or real).
6. Logging, metrics, tracing, and clock synchronization mechanisms.
7. Data protection policies and access permissions.

Performance environments require strict control. If the load generator infrastructure becomes a bottleneck, metrics may reflect tool limits rather than the target system.

### 12.2. Data Suited to the Objective

- Performance: representative record counts and distributions, not just a few rows.
- Security: distinct accounts/roles, dummy sensitive data, and segregated resources.
- Usability: participants matching target user profiles and realistic tasks.
- Compatibility: representative content and configurations for locales, devices, and browsers.
- Recovery: backups and datasets whose integrity can be verified after restoration.

Do not use real data containing personal or payment information without proper basis and controls. Prefer synthetic/anonymized data.

### 12.3. Tools and Observation

Depending on test type, tools may include:

- Load generators and performance dashboards.
- Logs, metrics, distributed tracing, and profilers.
- Security scanners/analyzers within authorized scope.
- Browser/device farms and accessibility checkers.
- Usability session recording and observation synthesis tools.
- Backup/restore and integrity verification tools.

Tools do not define quality criteria on their own. Before running, know **what is being measured, whether the measurement is reliable, and which thresholds are approved**.

## 13. Evaluating Results and Reporting

### 13.1. Never Report a Single Number Alone

A non-functional result needs context:

- Test basis and applicable criteria.
- Build, environment, configuration, and data.
- Workload or participant group.
- Method, tool, and measurement duration.
- Metrics, distribution, thresholds, and outcomes.
- Errors/exceptions and measurement limitations.
- Residual risks and recommended actions.

For instance, reporting "p95 = 1.8 seconds" is insufficient without endpoint, load, sample size, configuration, and error rate.

### 13.2. Pass and Fail Outcomes

- **PASS:** criteria met under documented test conditions.
- **FAIL:** measurements/observations fail thresholds or required behaviors.
- **BLOCKED:** unable to execute or conclude due to environment, permissions, data, or dependencies.
- **NOT RUN:** not yet executed.
- **INCONCLUSIVE:** data insufficiently reliable to conclude, e.g., overloaded load generator or too few samples.

Never turn BLOCKED or INCONCLUSIVE into PASS. When a test is invalid, fix the conditions and rerun it.

### 13.3. Performance Report Template

| Field | Illustrative Example |
|---|---|
| Requirement | PERF-SEARCH-01 |
| Build | 2.8.0-rc1 |
| Environment | Performance staging, 4 application instances |
| Workload | 100 requests/second for 10 minutes after warm-up |
| Dataset | Versioned test trip dataset |
| Expected | p95 ≤ 2 seconds, error rate below approved threshold |
| Actual | p95 = 2.4 seconds; error rate = 0.3% |
| Result | FAIL if any mandatory threshold is exceeded |
| Evidence | Dashboards, raw results, traces, and workload config |
| Limitation | Excludes traffic from external production partners |

The actual figures in the table are illustrative examples. In real reports, attach data sources and avoid inferring root causes from isolated measurements.

## 14. Quality Characteristic Coverage and Release Decisions

### 14.1. Traceability Matrix

| Requirement ID | Characteristic | Test ID / Activity | Example Status |
|---|---|---|---|
| PERF-SEARCH-01 | Performance | PERF-01: trip search load | Not Run |
| SEC-TICKET-01 | Security | SEC-01: customer A accesses ticket B | Not Run |
| USE-CHECKOUT-01 | Usability | USE-01: new customer completes ticket purchase | Not Executed |
| COMP-WEB-01 | Compatibility | COMP-01: browser/device matrix | Not Run |
| REL-PAY-01 | Reliability | REL-01: payment timeout/retry | Not Run |
| RECOVERY-01 | Recoverability | REC-01: backup restore | Not Run |

Statuses are planning examples, not executed outcomes. Every test must link to build, environment, evidence, and reviewer.

### 14.2. Assessing Coverage

You can report:

- How many quality requirements have test conditions.
- How many tests ran and passed/failed/blocked.
- Which user groups, devices, and environments were represented.
- Which workloads and load ranges were measured.
- Which critical security/recovery scenarios were tested.
- Which attributes or risks lack evidence.

Never use a single aggregate pass rate to conclude all quality characteristics succeeded. Passing 90% of tests means little if the remaining 10% are critical security or recovery checks.

### 14.3. Release Decisions

Decisions should weigh:

- Are mandatory thresholds and obligations met?
- Are there unresolved severe defects in security, data, money, or availability?
- Are measurements trustworthy and environments sufficiently representative?
- Are there blocked/not-run tests or inconclusive results?
- Has an authorized person accepted residual risks?
- Are monitoring, alerts, rollback, and post-release support ready?

Non-functional testing supplies evidence for the decision; it does not accept risks on behalf of product/business owners.

## 15. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Treating "fast", "secure", "easy to use" as clear enough | Unclear which tests and thresholds to apply | Clarify context, metrics, method, and thresholds |
| Measuring average latency only | Hides very slow tail requests | Inspect percentiles, distributions, throughput, and error rate |
| Hitting one endpoint and concluding for the whole system | Workload fails to represent journeys | Design workloads around real tasks and dependencies |
| Extrapolating directly from small staging to production | Conclusions exceed evidence | Document config/load limits and add operational checks |
| Only hiding UI buttons to conclude security | Backend may still allow unauthorized requests | Test authorization at the API and response-data level |
| Using click scripts to conclude usability | Does not assess user comprehension or struggles | Test tasks with target users and observe |
| Testing all compatibility combinations mechanically | High cost without risk focus | Pick representative matrices and high-risk combinations |
| Fault injection without a recovery plan | May cause outages or data loss | Restrict environment, permissions, duration, and rollback |
| Reporting numbers without methodology | Cannot reproduce or interpret | Save workload, dataset, config, and tools |
| Treating BLOCKED as PASS | Hides unverified risks | Report accurate status and decision maker |

## 16. Practice Exercises

### Exercise 1 – Distinguish Functional and Non-Functional

Classify these requirements:

1. Customers can cancel tickets before departure according to policy.
2. 95% of trip search requests respond within 2 seconds at defined load.
3. Customer A cannot view customer B's ticket.
4. The checkout page can be operated by keyboard.
5. On payment timeout, the system does not mark the transaction successful without confirmation.

**Hints:** (1) functional/business; (2) performance; (3) security; (4) accessibility/usability; (5) functional and reliability/recovery. One requirement can involve multiple perspectives.

### Exercise 2 – Write Performance Criteria

Requirement: "The trip search API must be fast during peak hours." List at least six details to finalize before writing tests.

**Hints:** endpoint/task, requests/second or concurrent users, steady duration, ramp-up, dataset, p95/p99, error rate, environment, configuration, and owner-approved thresholds.

### Exercise 3 – Choose Performance Test Types

Match objectives to test types:

- Sudden load spike after ticket sales open.
- Load higher than expected capacity to find saturation point.
- Sustain load for 6 hours to spot memory leaks.
- Evaluate at normal daily expected load.

**Answers:** spike, stress, endurance/soak, and load testing respectively.

### Exercise 4 – Design a Security Test

Two accounts A and B both own tickets. Write a test condition verifying A cannot read B's ticket.

**Hints:** log in as A, send a request fetching the ticket using B's ID; expected is rejection per contract, no sensitive info disclosed, and no data changes. Repeat with other roles if defined by the permission matrix.

### Exercise 5 – Distinguish Usability and Automation

An automated script completes 8 checkout steps without error. Can we conclude new users find checkout easy to use?

**Answer:** No. The script verifies the scripted operational flow under programmed conditions; usability requires target users performing tasks while observing completion, errors, time, confusion points, and feedback.

### Exercise 6 – Evaluate Recovery Results

A team runs backups successfully but has never restored one. Is there enough evidence of recoverability?

**Answer:** Not yet. Restore into a test environment, verify data and consistency, check service usability, and measure recovery time and data loss against approved RTO/RPO.

### Exercise 7 – Read Performance Reports

A report only states "p95 = 1.8 seconds, PASS". Name at least five missing pieces of information.

**Hints:** build, environment/configuration, endpoint, workload/load rate, measurement duration/sample size, dataset, error rate, tool and method, approved thresholds, limitations, and raw evidence.

## 17. Non-Functional Testing Checklist

- [ ] Identified quality characteristics and related needs/risks.
- [ ] Converted qualitative requirements into criteria with context, metrics/observations, and thresholds.
- [ ] Thresholds confirmed by authorized owners.
- [ ] Scope, test basis, environment, and dependencies clearly documented.
- [ ] Workloads/data represent the test objective.
- [ ] Performance tests include appropriate latency percentiles, throughput, error rates, and resource metrics.
- [ ] Security tests cover authentication, authorization, sessions, and data protection per scope.
- [ ] Usability/accessibility tests include suitable user groups, tasks, and observation methods.
- [ ] Compatibility/interoperability tests have defined environment matrices and contracts.
- [ ] Reliability/resilience/recovery tests include fault states, recovery plans, and RTO/RPO criteria where applicable.
- [ ] Tools and load generators do not become unrecognized bottlenecks.
- [ ] Results include build, configuration, data, method, and evidence.
- [ ] PASS/FAIL/BLOCKED/NOT RUN/INCONCLUSIVE are clearly distinguished.
- [ ] Coverage is assessed by requirements and risks, not just test count.
- [ ] Residual risks, limitations, and release decisions are recorded.

## 18. Takeaways

**Non-functional testing evaluates a product's operational quality and experience**, including performance, security, reliability, usability, accessibility, compatibility, recoverability, maintainability, and portability. These characteristics must be anchored to clear users, tasks, environments, workloads, measurements, and thresholds.

No single non-functional test type fits every system. Select performance, security, usability/accessibility, compatibility, reliability/resilience, or recovery testing according to requirements and risk. Prepare representative data and environments, document methodology and evidence, and distinguish verified passes from inconclusive results.

A good report answers: **which characteristic was evaluated, under what context, with what method and threshold, what were the results, what are the limitations, and what residual risks remain**. That is the foundation for teams to improve quality and make responsible release decisions.
