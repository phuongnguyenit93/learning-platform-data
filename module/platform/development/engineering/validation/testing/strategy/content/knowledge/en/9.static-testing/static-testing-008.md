# Static Testing: Evaluating the Limits of Static Analysis vs. Runtime Verification

## 1. Why Must We Understand the Limits of Static Analysis?

Static analysis helps uncover issues in source code, bytecode, configurations, or data models without executing the program flow under inspection. It can detect type errors, dangerous data paths, suspicious branches, dependencies with known vulnerabilities, and many technical rule violations early. However, a static analysis report does not automatically prove the software will behave correctly in a real environment.

A program may have zero warnings from a static analyzer yet still fail at runtime due to real data, configurations, permissions, load, timing, external state, or how multiple components interact. Conversely, a tool may flag a risky code path even when trigger conditions cannot occur in production. To make trustworthy quality decisions, teams must understand both the strengths and limitations of each type of evidence.

Within **VALIDATION_TESTING_STRATEGY**, this topic helps teams:

- Evaluate what static analysis proves and what it does not prove.
- Distinguish exploitable alerts from false alarms or contextually irrelevant warnings.
- Recognize defects that appear only when executing with specific data, states, and environments.
- Select dynamic testing, runtime verification, or runtime monitoring to address gaps appropriately.
- Integrate static and dynamic results into traceability matrices, risk models, and quality gates.

A core principle is that each method provides evidence only within the scope of the model and conditions it observes. Quality conclusions must reflect those limits.

## 2. Distinguishing Static Analysis, Dynamic Testing, and Runtime Verification

These terms are related yet not completely synonymous.

### 2.1. Static Analysis

Static analysis examines a program representation without running the program along usage scenarios. Inputs can be source code, bytecode, binaries, dependency graphs, schemas, or configurations.

Common techniques:

- Syntax and program structure analysis (AST).
- Type, control-flow, and data-flow analysis.
- Taint analysis to track untrusted data reaching sensitive sinks.
- Dependency and library version analysis.
- Checking security rules, coding standards, and configurations.
- Symbolic execution or model checking within allowed model and resource bounds.

Static analysis can find issues without generating test execution data or standing up the full system. Result confidence depends on analysis type, assumptions, coverage, environment modeling, and how the tool interprets the program.

### 2.2. Dynamic Testing

Dynamic testing executes the program with defined inputs, initial states, and environment. Testers observe outcomes and compare them against a test oracle.

Examples:

- Sending payloads to an API to verify validation and error handling.
- Running concurrent requests to check data race conditions.
- Executing transactions across services to verify final states.
- Injecting network errors or stopping a worker to check retries and recovery.
- Measuring latency and throughput under a defined load profile.

Dynamic testing proves observed behavior during specific runs. It does not prove every input, state, or execution schedule is correct.

### 2.3. Runtime Verification

Runtime verification observes an execution run or a stream of runtime events and checks them against defined properties. A monitor can check invariants, event ordering, time limits, state transition rules, or safety conditions.

Runtime verification can be used in testing, staging, or production environments. For instance, a monitor tracks all transactions and alerts if a single payment ID produces two recorded charges, or if an order stays pending beyond a specified timeout.

Dynamic testing and runtime verification overlap, though their goals can differ: dynamic testing typically actively supplies inputs and conditions to verify scenarios; runtime verification can monitor naturally occurring events during a run or long-lived operational stream.

### 2.4. Comparison Table

| Aspect | Static analysis | Dynamic testing | Runtime verification |
| --- | --- | --- | --- |
| Subject | Code, binaries, configs, dependencies, or models | Running program with selected inputs | Events, states, and traces of a run |
| Requires executing program | No | Yes | Yes |
| Observed conditions | Code paths and models the tool can analyze | Executed scenarios and environments | Events and windows observed by the monitor |
| Best-suited detections | Type errors, dangerous code patterns, suspicious data flows, outdated dependencies | Output deviations, integration bugs, data bugs, behavior under specific conditions | Violations of invariants, event order, time bounds, or states during a run |
| Primary limitations | Approximate models, assumptions, and out-of-context alerts | Cannot run all input and state combinations | Sees only collected events; monitor may miss data or execution paths |
| Evidence | Code locations, rules, dataflow paths, scan reports | Test results, requests/responses, logs, traces, final states | Event traces, monitor results, violation records, metrics |

Do not view these three methods as interchangeable tiers. They observe different dimensions of the same risk.

## 3. Limitations of Static Analysis

### 3.1. Analysis relies on models and assumptions

Static analyzers do not directly observe all runtime conditions. Tools build a model of the program from source code or binaries, then apply rules and analyses. The model may omit or simplify factors:

- Configuration values available only at deployment.
- Data loaded from databases or external systems.
- Behavior of libraries, frameworks, or native code lacking full analyzer models.
- Reflection, dynamic dispatch, plugins, or runtime-loaded code.
- Behavior of containers, operating systems, networks, and cloud services.
- State determined by users, timing, or external events.

If tool assumptions do not match the real environment, results may miss warnings or generate irrelevant ones. Therefore, review rule documentation, analysis types, and tool support scope before interpreting reports.

### 3.2. Cannot prove all real behavior from a single standard analysis

A general-purpose static analyzer usually balances speed, scalability, and precision. It may judge a path as feasible even when real conditions cannot hold simultaneously; or skip paths the tool cannot model.

Certain formal methods can prove properties within explicitly defined models and assumptions. Still, those conclusions depend on the completeness of the model, specifications, environment, and components outside proof scope. Do not equate a lint or SAST report with a comprehensive formal proof.

### 3.3. Path and state explosion

As conditional branches, loops, function calls, and states grow, path counts explode rapidly. Even a small program can have huge combinations if dependent on many config flags or input values.

Tools typically limit depth, time, state counts, or use heuristics to finish analysis. When that happens:

- Some paths remain unexplored.
- Some loops are only approximated.
- Interactions across multiple threads or processes may not be fully modeled.
- Reports may note incomplete analysis or skipped modules.

Teams must inspect completion status and scan coverage. A report with zero findings does not guarantee all critical code was analyzed.

### 3.4. Difficulty modeling runtime data and configuration

Some defects surface only with real data or specific deployment settings. Examples:

- Null values or historical data violating schema assumptions.
- Feature flags enabled in production yet disabled in scan config.
- Service account permissions differing from development environments.
- Secrets or endpoints injected at deployment.
- Data ordering, collation, timezone, or locale altering outcomes.

Static analysis can spot risks in how configurations are read or APIs are called, yet cannot prove that final configurations and real data produce desired behavior.

### 3.5. Difficulty concluding on performance and real-time behavior

Static analysis can spot high-complexity algorithms, costly-looking queries, or suspicious synchronous calls. However, it usually cannot conclude on response times, throughput, or resource usage in real environments.

Performance depends on data volume, caching, hardware, concurrent load, networking, schedulers, database query plans, and dependency behavior. These factors must be measured at runtime under representative workloads.

### 3.6. Cannot prove exploitability and business impact alone

A data path that looks dangerous in code may not be exploitable in every context. Conversely, a security issue can arise from configurations, permissions, or multi-service interactions invisible to source scans.

Static analyzers pinpoint areas to investigate, yet teams usually need to confirm further:

- Can untrusted data actually reach the sensitive sink?
- Are validation, encoding, or authorization layers protecting that path?
- Do runtime accounts and permissions allow the operation?
- Are outcomes observable or capable of impacting data?
- Is the issue reproducible in a controlled environment?

Never run dangerous payloads against production systems just to confirm an alert. Use authorized test environments, synthetic data, and defined testing scopes.

## 4. False Positives and False Negatives

### 4.1. False positives

A false positive is an alert flagging a problem where contextual review shows the error path cannot occur or does not violate the protected property.

Example: an analyzer warns data may be null before a function call. However, the constructor contract and earlier checks ensure non-null values on all in-scope call paths. Warnings must be evaluated with evidence, not dismissed merely because the team assumes it won't happen.

A handling workflow should include:

1. Identify the rule, location, and data path reported by the tool.
2. Check trigger conditions and protective layers.
3. Confirm via tests, contracts, or additional analysis if needed.
4. Record classification rationale and decision maker.
5. Create a narrowly scoped suppression linked to the finding and review date if supported.

Never disable an entire rule or dismiss all findings just to turn the pipeline green.

### 4.2. False negatives

A false negative occurs when a defect exists yet the tool fails to report it. Causes can include:

- Rules do not cover that defect class.
- Code or framework falls outside analysis scope.
- Dependencies or runtime configs are not scanned.
- Data flows pass through reflection, plugins, native code, or external services.
- Analysis hit resource limits or stopped incomplete.
- Defects depend on data, timing, load, or state uninferable from static models.

Never conclude a system is safe solely because a static analyzer reported zero findings. Combine reviews, dynamic testing, runtime verification, and other controls based on risk.

### 4.3. Do not use alert rate as the sole metric

A tool generating many alerts does not necessarily detect better. A tool with few alerts is not necessarily more accurate. Track:

- Share of findings confirmed as real issues.
- Severity and exploitability of findings.
- Number of modules and asset types scanned.
- Analysis completion rate and skipped portions.
- Finding resolution time.
- Post-release escaped defects that the tool could have caught with suitable config or rules.

Interpret these metrics alongside scan scope, code changes, and the product risk model.

## 5. Defects Typically Requiring Runtime Verification

Some issue types depend directly on runtime state, data, or interactions. The table below suggests how to supplement evidence.

| Issue type | Why static analysis may fall short | Suitable runtime verification |
| --- | --- | --- |
| Real data and business rules | Database values and states are missing from scan models | Run with representative data; check outcomes and business invariants |
| Authorization | Effective permissions depend on tokens, roles, policies, and runtime configs | Negative testing across identities and roles on API/UI |
| Race conditions | Thread/process schedules and resource contention are hard to predict fully | Concurrency tests, stress tests, and final-state checks |
| Timeouts and retries | Network timing, provider states, and real retries vary | Fault injection, latency simulation, and idempotency checks |
| External system interaction | Provider behavior, callbacks, and quota limits lie outside source code | Contract tests, sandbox tests, and controlled integration tests |
| Performance | Load, hardware, cache, and database plans shape results | Load, stress, soak tests, and latency/throughput measurement |
| Failure recovery | Post-crash state across processes or dependencies cannot be inferred from code alone | Controlled chaos/fault tests, restarts, and post-recovery data checks |
| Environment compatibility | OS, browsers, devices, locales, and settings differ | Run across a representative environment matrix |
| Asynchronous state | Events can be delayed, duplicated, lost, or reordered | Test events, consumers, retries, dead-letter queues, and final state |

Runtime verification needs clear oracles. Simply observing that a program doesn't crash or an API returns HTTP 200 is usually insufficient to verify business correctness.

## 6. Example: Static Analysis and Verifying Authorization Defects

Suppose an API returns appointment details by `appointmentId`. A static analyzer may flag the data-reading endpoint and some paths lacking obvious authorization checks. Still, to accurately evaluate risk, the team must examine middleware, policies, tokens, configurations, and how the endpoint is invoked.

A confirmation workflow in a test environment might include:

1. **Static analysis:** identify API entry points, data access locations, and authorization layers invoked or potentially bypassed.
2. **Contract review:** clarify rules for when users may view their own, shared, or organization-wide appointments.
3. **Data preparation:** create two test accounts and two appointments with distinct ownership.
4. **Dynamic testing:** account A accesses A's appointment and B's appointment; repeat with admin or shared roles if supported by business logic.
5. **Runtime verification:** inspect responses, access statuses, and audit logs to confirm denied requests leak no appointment content.
6. **Reconciliation:** if tests detect unauthorized access, link results to the static finding, fix the defect, and add regression tests.

Example criterion:

~~~gherkin
Feature: Appointment viewing permissions

  Scenario: User lacks permission to view another user's appointment
    Given account A and account B own two different appointments
      And account A is logged in
    When account A requests to view the appointment belonging to account B
    Then the system denies access per the access contract
      And returns no content or sensitive data of appointment B
      And the denied access event can be verified in the audit log
~~~

Static analysis highlights where to look; dynamic testing verifies a concrete permission matrix; audit logs supply evidence of observed behavior. Conclusions apply only to the roles, configurations, endpoints, and data tested. Other roles or access paths must be scoped by risk.

## 7. Example: Race Conditions and Payment Callback Handling

An analyzer may detect multiple places writing to transaction state or warn of updates without clear locking. Yet whether two callbacks arrive close together, in what order transactions commit, and what final data looks like depend on runtime.

Verification scenario:

1. Create a transaction in pending state.
2. Prepare two valid callbacks with the same transaction ID.
3. Send both callbacks nearly concurrently in a test environment.
4. Repeat with a late callback arriving after a retry.
5. Verify only one business side effect occurred, final state is valid, and reconciliation data is not duplicated.
6. Collect traces, logs, transaction IDs, and data verification results.

The property to preserve can be expressed as:

\[
\text{Number of recorded payments for one transaction ID} \leq 1
\]

This is a business invariant that must be verified via final state and proper evidence. A test checking only each callback's HTTP response may miss both callbacks returning success while both create side effects.

## 8. Designing a Strategy Combining Static Analysis and Runtime Verification

### 8.1. Start from risks and properties to protect

Do not choose tools first and then hunt for things to scan. Start from risk:

- Which data must be protected?
- Which business invariants must never be violated?
- Which permissions or states require control?
- Which defects can arise from data, load, timing, configuration, or interactions?
- Where can those properties be observed?

From there, pick methods capable of generating suitable evidence. For instance, secret checks need secret scanning; schema drift may require static schema validation plus contract testing; duplicate transactions need code analysis plus runtime idempotency testing.

### 8.2. Method selection matrix

| Risk or property | Static analysis | Dynamic testing | Runtime verification / monitoring |
| --- | --- | --- | --- |
| Null dereference or type errors | Type analysis, nullability rules | Null and boundary data tests | Monitor exceptions in runtime environments |
| Injection | Taint analysis, SAST | Safe test payloads in authorized environments | Monitor unusual requests and security errors |
| Access permissions | Review policies and authorization call paths | Test by role and data owner | Audit events, alerts on unusual access |
| Duplicate transactions | Review transaction/idempotency logic | Send repeated requests/callbacks, check final state | Monitor duplicate transaction counts and reconciliation |
| Performance | Complexity analysis, suspicious queries | Load/stress/soak tests | Monitor latency, throughput, and saturation |
| Recovery | Review retries, timeouts, and state transitions | Fault injection, restarts, network failures | Monitor recovery times and prolonged errors |
| Vulnerable dependencies | SCA and version checks | Integration tests or patch verification in suitable environment | Monitor inventory, new vulnerability alerts, and deployed versions |

Not every row needs all three columns. Choose approaches by defect class, risk level, observability, and verification cost.

### 8.3. Placing static analysis in the pipeline

A reference pipeline:

~~~mermaid
flowchart TD
    SRC["Commit / pull request"] --> PRE["Format, lint, type check"]
    PRE --> SA["Static analysis, SAST, SCA, secret scan"]
    SA --> REVIEW["Review findings and exceptions"]
    REVIEW --> BUILD["Build artifact"]
    BUILD --> TEST["Unit and component tests"]
    TEST --> INT["Contract and integration tests"]
    INT --> SYS["Risk-based system, security, and performance tests"]
    SYS --> GATE{"Quality gate passed?"}
    GATE -->|"No"| FIX["Fix defect or add evidence"]
    FIX --> SRC
    GATE -->|"Yes"| DEPLOY["Controlled deployment"]
    DEPLOY --> MON["Runtime monitors and telemetry"]
    MON --> FEEDBACK["Incidents, alerts, and feedback"]
    FEEDBACK --> SRC
~~~

Pipelines must publish analysis status, scan timestamp, commit, rule version, and asset scope. If any portion was not analyzed, reports must state so clearly so readers do not confuse "zero findings" with "fully inspected."

### 8.4. Designing runtime monitors

A useful monitor needs:

- Clearly defined properties to check, e.g., an order cannot transition from canceled to paid.
- Input events with schemas and transaction identifiers.
- Specified ordering or time windows to observe.
- Defined actions on violation: log, alert, block action, or create incident.
- Handling for missing, delayed, duplicate, and out-of-order data.
- Bounded impact and cost of collecting telemetry.

Monitors can only confirm what they observe. If events are lost before reaching the monitor, "no violations seen" does not prove invariants always held. Evaluate event source completeness and reconciliation mechanisms.

## 9. Assessing Evidence Quality and Limitations

### 9.1. Reading static analysis reports properly

When receiving a report, verify:

1. Which commit or artifact was analyzed?
2. Which folders, languages, modules, and dependencies were in scope?
3. Which tool and rule set versions were used?
4. Did the scan complete or hit time/resource limits?
5. Were any files, generated code, binaries, or modules skipped?
6. Do findings have severity, confidence, and concrete data paths?
7. Are prior exceptions still valid and properly scoped?

Reports need enough metadata to reproduce. If code changes after scanning, identify what must be re-analyzed.

### 9.2. Evaluating dynamic testing and runtime verification

For dynamic testing, record:

- Software version, environment, configuration, and data.
- Scenarios, pre/post conditions, and test oracles.
- Range of inputs, load, roles, and dependencies used.
- Results, logs, traces, and failure reasons.
- Paths or conditions not yet tested.

For runtime verification, also record:

- Event sources and data completeness.
- Handling of late, lost, or duplicate events.
- Monitor version and checked properties.
- Observation windows and alert conditions.
- Performance impact and handling when the monitor is unavailable.

### 9.3. Avoiding overgeneralization

The following claims go too far without matching evidence:

- "Zero SAST alerts means the application is secure."
- "All tests passed so no bugs remain."
- "Zero alerts means the system never violates invariants."
- "We scanned the repository so all dependencies and deployment configs are verified."

Instead, reports should clearly state which methods were used, what scope was checked, which conditions were observed, which findings were resolved, and what gaps remain.

## 10. Practical Decisions Under Resource Constraints

Not every tool needs to run at the same depth on every change. Tier by risk:

- **Every pull request:** formatter, lint, type check, fast static analysis, secret scan, and related component tests.
- **Integration branch or scheduled:** deeper SAST/SCA, contract tests, integration tests, and comprehensive config checks.
- **Pre-release:** system, security, performance, and recovery tests, plus verifying critical findings.
- **Post-deployment:** runtime monitors, telemetry, canary checks, and reconciliation of key business properties.

Tiering must rely on feedback time and risk level. Never delay a mandatory check or critical risk merely to speed up the pipeline.

When a finding is deferred or exempted, record:

- Rationale and evidence supporting the decision.
- Affected code, service, or environment scope.
- Impact if the assessment is wrong.
- Interim mitigation measures.
- Approver and review deadline.

## 11. Checklist for Evaluating Limits and Selecting Runtime Verification

- [ ] Identified which asset types and languages the static analyzer checks.
- [ ] Checked whether the scan completed and which scope was skipped.
- [ ] Understood assumptions and limits of rules or analysis models.
- [ ] Triaged findings by evidence, not just severity.
- [ ] Maintained a workflow for false positives and tracking false negatives via real incidents.
- [ ] Provided appropriate runtime verification for risks tied to data, configuration, permissions, timing, and concurrency.
- [ ] Test oracles define right outcomes at business and technical levels.
- [ ] Recorded environment, data, and dependencies of execution runs.
- [ ] Runtime monitors define clear properties, event sources, observation windows, and actions.
- [ ] Evaluated risks of lost, delayed, or duplicate observed events.
- [ ] Linked static and dynamic results to the same requirements, risks, and versions.
- [ ] Reports state evidence limits and residual risks clearly.
- [ ] Exceptions have owners, mitigations, and review deadlines.

Static analysis catches many issues early in code and program models; runtime verification reveals actual behavior under observed conditions. When teams accurately understand the limits of each source and combine them by risk, they reach more accurate conclusions, reduce escaped defects, and clearly explain confidence in release decisions.
