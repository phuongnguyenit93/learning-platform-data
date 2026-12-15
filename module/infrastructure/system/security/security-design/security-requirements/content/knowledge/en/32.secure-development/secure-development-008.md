# Interactive application testing

## 1. Placing IAST into security requirements specifications

In the **Secure development** chapter, interactive application testing is examined in the context of **Interactive Application Security Testing — IAST**: observing inside a running application while tests or testers interact with it, to collect evidence of behaviors that could introduce security risk.

IAST typically uses instrumentation, such as runtime-supported agents or hooks, to observe execution points and data flows. Functional tests, integration tests, or controlled interactions generate activity; the observation mechanism analyzes the supported activity. [OWASP DevSecOps Guideline: IAST](https://github.com/OWASP/DevSecOpsGuideline/blob/master/current-version/2-Process/2-4-Test/2-4-1-Interactive-Application-Security-Testing.md)

In the security requirements module, the goal goes beyond "install the agent and grab the report." One must specify:

**Application risk → scenarios to run → appropriate observation points → evidence → bounded conclusion → release conditions.**

For example, a report with zero SQL injection is only valid within the scope of executed paths, supported sources/sinks, and complete collection. If tests never hit the query, the agent was inactive, or the report belongs to another build, it cannot be used to conclude the requirement passed.

After this lesson, learners will be able to:

- Distinguish IAST from SAST, DAST, SCA, business testing, and runtime protection.
- Turn authentication, authorization, data, and logging requirements into observable test plans.
- Specify coverage, evidence quality, and insufficient-data statuses.
- Control agents, diagnostic data, and impact on the system under test.
- Design gates, finding triage, fix verification, and test-environment recovery.

Rules, statuses, requirement IDs, and thresholds below are illustrative design choices. Specific capabilities must be confirmed against the runtime, frameworks, libraries, and tools chosen by the project.

## 2. What does IAST observe and what does it not replace?

### 2.1. Comparing methods

| Method | Primary observation source | Value in security plan |
| --- | --- | --- |
| SAST | Source, bytecode, or program representation without running target app | Finds defect patterns and suspicious flows, even in runtime-untested paths |
| DAST | Interacting with running application from external interfaces | Checks response behavior and access surface within test scope |
| IAST | Instrumented execution points and internal app context | Correlates test activity with supported code locations, data, or sensitive ops |
| SCA | Components, versions, and dependency-related datasets | Identifies component risks within analysis scope |
| Business security tests | Expectations over permissions, state, and system side effects | Verifies what a subject may or may not do |
| RASP | Runtime protection per solution policy | Detects or intervenes during app operation, under its own operational contract |

A product may combine multiple capabilities. Never infer every feature of an agent is IAST or automatically permitted in every environment.

DAST can run with authenticated accounts and states; do not define it as testing only anonymous users. SAST also has its own limits; no tool fully analyzes every piece of code or framework.

In this lesson, baseline IAST runs in managed test environments. Any active request generation, active probing, or runtime blocking capability of a tool must be declared separately, never auto-enabled merely because it ships in the same agent package.

### 2.2. Runtime observation does not automatically prove exploitability

Observing a request reaching a sink provides helpful context for a finding. However, conclusion strength depends on rules, data tracking, recognized controls, and whether additional verification occurred.

Do not conflate these conclusions:

- A code path executed.
- External data reached a sensitive operation.
- A required control was not recognized by the tool.
- Evidence of a requirement violation exists.
- Impact was reproduced via a controlled test case.

Each finding must state which conclusion it supports. Never claim IAST findings have zero false positives or catch every security flaw.

### 2.3. Limitations must enter the plan

IAST can lack visibility when frameworks, libraries, native calls, async mechanisms, or data types are unsupported. Unexecuted paths likewise yield no runtime execution evidence.

Requirements like object authorization, approval sequences, business quotas, or recovery logic typically need application-contract assertions. A generic agent does not inherently know Tenant A must not read Tenant B's documents.

Thus, IAST adds context to tests and investigations. Replacing another verification check requires justification and matching evidence, not just the method's name.

## 3. Source, propagation, control, and sink model

### 3.1. An illustrative data flow

For rules tracking untrusted data, a model may be:

```text
Source
  -> Propagation through functions, objects, frameworks, or tasks
  -> Context-appropriate control, if present
  -> Sensitive sink
  -> Flow evidence and observation outcome
```

| Concept | Example in a document service |
| --- | --- |
| Source | Query parameters, JSON fields, headers, messages, or stored data read back |
| Propagation | DTO mapping, string concatenation, service calls, parameter passing, or queues |
| Control | Parameter binding for SQL values; contracted path checks; context-aware encoding |
| Sink | Executing queries, accessing files, making network calls, or passing data to special interpreters |
| Observation | Execution points, code locations, data types, and linkage to test scenarios |

Not every IAST rule uses taint tracking. Some checks observe configuration or API usage. Specifications must clarify which check groups are required.

### 3.2. Controls must fit the context

Trimming or length checks do not make a string safe for SQL. HTML encoding does not solve shell commands or path traversal.

If tools permit declaring custom sanitizers/rules, govern them as security-critical configuration. Marking a generic helper "safe for all sinks" can drop real findings.

Custom rules need owners, versions, scope, positive/negative cases, and change audits. When libraries or frameworks update, re-verify how the tool recognizes those controls.

### 3.3. Evidence must suffice without over-collecting

A finding may need:

- Source category and relevant fields.
- Meaningful paths or execution points.
- Sink and code location mapped to the build.
- Rule ID, rule pack, and agent version.
- Test/run ID alongside application behavior outcomes.
- Filtered data snippets or synthetic test markers, where needed.

There is no need to record raw tokens, cookies, secrets, or entire documents to prove a data flow. An IAST system itself can become a concentration of sensitive data if collection is unbounded.

## 4. Starting from application requirements and test scope

Consider a multi-tenant document API with search, content download, file upload, export generation, and asynchronous workers.

Illustrative business security requirements:

| Requirement ID | Behavior to verify | Appropriate role for IAST |
| --- | --- | --- |
| SEC-AUTH-01 | Requests lacking valid identity neither read nor edit documents | Observe handling path if supported; main assertions confirm rejection and zero side effects |
| SEC-AUTHZ-02 | Tenant A subject cannot access Tenant B documents | Requires object/permission assertions; IAST can assist locating relevant code |
| SEC-DATA-03 | Search input does not alter SQL query structure | Observe sources, query construction, binding, and supported sinks |
| SEC-FILE-04 | Filenames do not escape granted storage scope | Observe flow to file APIs alongside filesystem state checks |
| SEC-EGRESS-05 | Export requests do not connect to out-of-policy destinations | Observe supported network calls and check at egress control points |
| SEC-LOG-06 | Credentials do not appear in logs or evidence | Requires output checks, including IAST outputs themselves |
| SEC-RECOVERY-07 | Retries or worker errors do not create out-of-contract shares/documents | Business assertions and durable state; never rely solely on agent findings |

These IDs belong to the example, not external standards.

### 4.1. Scenario matrices must be multi-dimensional

A scenario is more than a URL. Specify:

- Operation: method, route, or message type.
- Role and authentication state.
- Tenant, ownership, and resource.
- Input data, content types, and required variants.
- Influencing feature flags and configs.
- Success, denied, dependency-error, or retry flows.
- Sync/async components traversed.
- Business assertions and expected observation points.

For instance, "GET document executed" does not prove missing session, wrong role, and wrong tenant were tested.

WSTG describes testing object references with differently privileged users/resources to evaluate access control. That requires control data and business expectations, not just HTTP success responses. [OWASP WSTG: Testing for IDOR](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/05-Authorization_Testing/04-Testing_for_Insecure_Direct_Object_References/)

### 4.2. Denied paths have different observation points than success paths

If an unauthorized request must be blocked before the database, do not require it to hit the SQL sink to pass. That scenario's criterion is the denial decision and zero unauthorized access/side effects.

The matrix must note which observation points apply and which are intentionally never reached. If no hook covers authorization decisions, business assertions can still run while declaring IAST observation limits.

Never mark a scenario verified by IAST simply because an arbitrary HTTP test returned the right status.

### 4.3. Risks of the testing process itself

| Risk ID | Scenario | Consequence |
| --- | --- | --- |
| R-IAST-01 | Agent inactive, missing hooks, or collector drops data | Empty results misread as passing |
| R-IAST-02 | Tests run only happy paths or full admin access | Misses denial requirements and tenant boundaries |
| R-IAST-03 | Report mismatches build, config, or run | Evidence does not apply to release candidate |
| R-IAST-04 | Misconfigured rules/sanitizers or overly broad suppressions | Real findings masked |
| R-IAST-05 | Agent or evidence leaks data | Tokens, secrets, or document contents enter auxiliary systems |
| R-IAST-06 | Instrumentation skews behavior/resources | Distorted tests or unstable test system |
| R-IAST-07 | Finding disappears because old path was skipped | Defect closed prematurely after fix |
| R-IAST-08 | Only API instrumented, skipping workers or linked services | Loses part of the execution chain needing verification |

## 5. Requirement set for using IAST

### 5.1. A complete requirement

**IAT-01 — Only sufficiently evidenced runs qualify for gate evaluation**

- **Risks:** R-IAST-01, R-IAST-03, and R-IAST-08.
- **Scope:** application releases where project policy mandates IAST evidence.
- **Condition:** before the system uses IAST results to advance a candidate.
- **Requirement:** verify matching subject, test run, config, agent/rule pack, instrumented components, and data finalization status.
- **Mandatory part:** all selected critical scenarios and corresponding observation points must have evidence per the versioned matrix.
- **When missing:** mark insufficient data and withhold release through this gate; never interpret as zero findings.
- **Evidence:** run manifest, workload identities, test/observation mapping, findings, and end-of-run reconciliation.
- **Acceptance criteria:** disabling the agent, omitting in-scope workers, or submitting another build's report must fail qualification as a valid run.

IAT-01 governs result trustworthiness. It does not by itself claim the app has zero vulnerabilities.

### 5.2. Supplementary requirements

| ID | Mandatory behavior in example | Primary acceptance evidence |
| --- | --- | --- |
| IAT-02 | Test plans link each security requirement to suitable scenarios, assertions, and observation points. | Includes allowed/denied cases, not just a route list |
| IAT-03 | Needed runtimes, frameworks, libraries, and rule groups have a support matrix and active-check verification. | Unsupported hooks declared; never reports full coverage |
| IAT-04 | Agents, rule packs, and instrumentation configs come from approved sources with version identity and integrity. | Altered agents or non-baseline configs cannot pass as approved evidence |
| IAT-05 | Each observation/finding binds to the right run, workload, and subject; parallel runs do not mix data. | Two branches sharing an app name still produce separate reports |
| IAT-06 | Dropped events, out-of-contract sampling, or unreconciled termination surface in data completeness. | Collector failure never produces "0 findings, PASS" |
| IAT-07 | Collection obeys field allowlists and bounds; forbidden credentials and payloads are filtered before export. | Canary values in cookies/bodies never enter logs, collectors, or disallowed exports |
| IAT-08 | Findings record evidence, triage state, owner, and links to requirements/risks. | Distinguishes suspected, reproduced, false positive, and accepted risk |
| IAT-09 | Suppressions and custom sanitizers have scope, authority, expiration/conditions, and history. | One suppression cannot apply across all builds, sinks, or out-of-scope products |
| IAT-10 | Fixes confirm only when re-running the relevant path with active observation points and passing security assertions. | Finding disappearing because test never reached sink does not count as fixed |
| IAT-11 | Instrumentation has resource budgets and compatibility checks; release candidates undergo appropriate uninstrumented checks. | Do not extrapolate all distribution behaviors from one instrumented run |
| IAT-12 | Agents, collectors, and evidence stores enforce authentication, authorization, and transport protection. | Out-of-scope workloads cannot submit authoritative evidence for another run |
| IAT-13 | When IAST infrastructure fails, gates report insufficient evidence clearly and test environments have cleanup/recovery procedures. | No fallback skipping mandatory checks; reruns never reuse stale data |
| IAT-14 | Exceptions require policy permission, risk owner, and clear scope/validity. | Gap exceptions never rewrite reports into complete data or failures into fixed |

IAT IDs are internal lesson identifiers. Projects may use different names while keeping risks, behaviors, and evidence aligned.

## 6. Designing a reconcilable run

### 6.1. Execution flow

```text
Lock artifact, config, and test plan
    -> Provision managed test environment/data
    -> Start workloads requiring instrumentation
    -> Verify agent, rules, and evidence export paths
    -> Execute matrix tests, preserving business assertions
    -> Wait for async tasks and reconcile end-of-run data
    -> Evaluate coverage, findings, and evidence integrity
    -> Gate exact candidate
    -> Clean or restore environment, retain evidence per policy
```

Each step needs its own outcome. "Agent connected" proves only an initial state; it does not prove correct hooks, all workloads, or all events were captured.

### 6.2. Subject identity and test configuration

A run manifest should include:

- Artifact digest and build/source revision for mapping code locations.
- Relevant runtime, dependencies, or images in scope.
- Agent/rule pack and instrumentation config.
- Feature flags, security settings, and applicable policy.
- Test suite revision, fixture data, and roles/tenants used.
- Mandatory workloads/instances, run ID, and time window.
- Accepted discrepancies relative to target environments.

Attaching an external agent may leave JAR bytes unchanged while still altering the execution environment. If tools modify bytecode or build separate instrumented artifacts, preserve transformation mappings and pinpoint which artifact was tested.

Do not use results from a "similar" build to certify a new candidate without evaluating diffs. Nor claim performance metrics under instrumentation hold verbatim without it.

### 6.3. Correlating across multiple services and workers

If a test creates a document export job, HTTP success may only mean enqueueing succeeded. Verify worker execution, final output, and side effects per contract.

Run IDs or trace context aid correlation, yet grant no authority to write evidence. Collectors must authenticate workloads and restrict writes to the matching run.

Never trust a caller-supplied header to bind data to an approved release. Shared environments need isolation between concurrent runs and handling for late-arriving events.

Sampling, lost queue context, or unsupported libraries must appear in gaps. Never stitch disconnected segments together and claim end-to-end tracing.

## 7. Java example: SQL observation does not replace authorization assertions

### 7.1. Problematic data path

The snippet illustrates a defect in the data access layer. `authorizedTenantId` is assumed obtained from a verified permission context; `title` is test-case input.

```java
String sql =
    "SELECT id FROM documents WHERE tenant_id = ? AND title = '"
    + title + "'";

try (PreparedStatement query = connection.prepareStatement(sql)) {
    query.setString(1, authorizedTenantId);
    try (ResultSet rows = query.executeQuery()) {
        // Read results per method contract.
    }
}
```

Despite using PreparedStatement, `title` is still concatenated into SQL structure before preparation. Binding a different parameter does not protect the concatenated segment.

A rule and hook supporting this flow can link source `title` to the SQL operation. Findings must state the observation, location, and limits; extra checks may be needed to confirm concrete impact.

### 7.2. Fix separating structure and data

```java
String sql =
    "SELECT id FROM documents WHERE tenant_id = ? AND title = ?";

try (PreparedStatement query = connection.prepareStatement(sql)) {
    query.setString(1, authorizedTenantId);
    query.setString(2, title);
    try (ResultSet rows = query.executeQuery()) {
        // Read results per method contract.
    }
}
```

Parameterized queries separate data values from query syntax. Structural elements like column names or sort directions need separate design rather than treating data placeholders as substitutes for all SQL parts. [OWASP: SQL Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html)

These snippets illustrate query construction only, not full implementations of authentication, authorization, and APIs.

### 7.3. Fix verification criteria

All of the following must hold simultaneously:

1. The fix is identified by explicit subject/build.
2. Test cases actually drive `title` through the relevant query path.
3. Applicable SQL agent and hook have active evidence.
4. Zero violations remain under selected rules on the executed flow.
5. Data assertions confirm input is handled as a value with contract-compliant output.
6. Wrong-tenant cases remain denied and return zero unauthorized documents.

Test data can include a valid title containing a single quote to catch improper value handling. No real data or destructive operations are needed to verify syntax/data separation.

If an old finding vanishes because a route changed, tests failed to log in, or queries hit a cache and skipped execution, there is insufficient basis to close the bug.

## 8. Measuring coverage and observation effectiveness

### 8.1. At least three coverage types

| Type | Question | Limitation |
| --- | --- | --- |
| Scenario coverage | Which operation/role/tenant/state combos ran with assertion outcomes? | Does not prove internal points were instrumented |
| Instrumentation coverage | Which required runtimes, frameworks, sources/sinks, or hook groups are supported and verified active? | Having a hook does not mean tests traversed it |
| Planned observation coverage | Did applicable observation points capture evidence for the exact scenarios? | Does not prove all unknown paths were checked |

Code coverage can expose gaps but cannot replace those three questions. A line executed once as admin does not prove right behavior for under-privileged accounts.

If total surface is not yet inventoried, percentages apply only to declared scope. Never present them as system-wide safety rates.

### 8.2. Example metrics with denominators

A test plan has 20 mandatory scenarios, 6 classified critical. 18/20 execute with full assertions, and 5/6 critical have required observation evidence.

The hook matrix has 8 mandatory groups; 7/8 are verified supported, while the worker library group is missing.

Results must stay separate:

- Scenario execution coverage: 18/20.
- Planned critical observation coverage: 5/6.
- Confirmed hook groups: 7/8.
- Two incomplete scenarios and one missing hook group have owners/reasons.

Never blend rates into a single score hiding unverified critical items. In the illustrative baseline, missing one mandatory critical scenario makes gate evidence insufficient.

### 8.3. Using calibration controls for observation paths

Isolated benchmark fixtures can verify that a key rule detects known defective patterns alongside safe counterparts.

Fixtures intentionally containing defects must:

- Stay separate from release product artifacts and serving paths.
- Operate only in managed test environments.
- Have bounded data and dependencies.
- Use separate runs/subjects without mixing findings into candidates.
- Be checked end-to-end from agent through collector and reports.

A fixture proves only the capabilities it tests. It does not prove every rule, framework, or the whole app is covered.

If tools lack sufficient signals to detect dropped events or missing hooks, document the limitation and choose matching supplementary evidence. Never infer complete status simply because the UI reported no errors.

## 9. Evidence contracts and release gates

### 9.1. Example of an insufficient run

The schema below is self-defined for illustration. Repeated digest characters are placeholders, not measured content.

```yaml
runId: "iast-documents-208"
subject:
  buildId: "build-208"
  artifactSha256: "1111111111111111111111111111111111111111111111111111111111111111"
testPlanRevision: "security-tests-042"

instrumentation:
  profileRevision: "iast-profile-17"
  agentArtifactRef: "approved-agent-digest-reference"
  rulePackRevision: "rules-09"
  requiredWorkloads: [documents-api, export-worker]
  observedWorkloads: [documents-api]

execution:
  functionalAssertions: PASSED
  criticalScenariosPlanned: 6
  criticalScenariosExecuted: 6
  criticalScenariosWithRequiredObservation: 5

collection:
  finalizationStatus: INCOMPLETE
  reasonCodes:
    - WORKER_INSTRUMENTATION_NOT_OBSERVED
  eventLossStatus: UNKNOWN

findings:
  reportedCount: 0
  triageSnapshotRef: "triage-208-r1"

gate:
  evidenceDecision: INSUFFICIENT
  releaseDecision: HOLD
```

In the example, functional tests may have confirmed worker completion via durable state, yet mandatory IAST worker observation is missing. Thus, 0 findings does not yield a pass.

Version and reference fields must resolve to controlled data. A string like `approved-agent` does not prove agent integrity on its own.

### 9.2. Separating evidence sufficiency from security outcomes

| Evidence | Policy assertions/findings | Illustrative gate result |
| --- | --- | --- |
| Sufficient for mandatory scope | Assertions pass; zero unaddressed blocking-tier findings | May proceed past this gate |
| Sufficient | Assertion violated or active blocking-tier finding | Block candidate per policy |
| Insufficient | Zero findings seen | Hold for missing evidence |
| Insufficient | Significant findings already observed | Retain findings for handling; keep insufficient-data state |

Do not wait for a run to finish before preserving discovered defect evidence. Yet never use a recorded finding to pretend the rest of the run was complete.

Gates must evaluate existing findings per policy, not just new ones. Putting old defects into a baseline does not automatically grant risk acceptance.

### 9.3. Allow use only for matching scope

Pseudocode:

```text
evaluateIastEvidence(candidate, run):
    requireAuthorizedEvidenceProducer(run)
    requireSubjectAndConfigurationMatch(candidate, run)
    requireExpectedPlanAndInstrumentationProfile(run)
    requireMandatoryWorkloadsAndObservations(run)
    requireCollectionFinalizedWithoutUnacceptedGaps(run)
    requireRequiredBehaviorAssertionsPassed(run)
    requireNoUnresolvedBlockingFindings(run, currentPolicy)
    requireApplicableExceptionsValid(run, currentPolicy)
    persistDecision(candidate.subject, run.id, currentPolicy.revision)
    return permitBoundTo(candidate.subject, run.id)
```

Do not trust a client-sent PASS field without verifying source and supporting data. Gate outcomes must bind to the exact subject and policy revision.

A valid exception may permit release under a separate decision, without editing the original report into "sufficiently tested" or "fixed."

## 10. Triage, data protection, and operational impact

### 10.1. Finding lifecycle

A finding may move through internal states such as newly received, confirming, reproduced, evidenced false positive, accepted risk, awaiting fix, and fix verified.

Records must retain:

- Rules, locations, and relevant sources/sinks or observations.
- Subject/run/config and filtered evidence.
- Suspected violated security requirements, impact, and preconditions.
- Conclusions, authorized decision maker, and rationale.
- Fixes, regression cases, and retest results.
- Suppressions/exceptions with scope and invalidation conditions.

"Not reproducible" does not mean false positive. Data gaps, differing configs, or unexecuted paths may be the cause.

Deduplication helps manage multiple observations of one issue, yet must not hide impacts per branch, service, or tenant. Closing a finding on a new build does not fix old artifacts still in service.

### 10.2. The agent itself is a privileged runtime component

Agents can observe code, requests, configurations, or sensitive operations. Govern artifact provenance, load privileges, updates, credentials, egress, and management endpoints.

Lesson baseline:

- Test environments use synthetic or policy-sanitized data.
- Never grant production secrets just to make tests easier to run.
- Never expose out-of-contract console/debug endpoints.
- Agent credentials have app/run scope needed, with zero permission to edit gate decisions.
- Evidence is filtered before transmission or storage, with read and export access control.
- Temp files, local queues, and report copies are also subject to retention/deletion policies.

UI token masking does not prove tokens never entered storage. Test actual outputs and fallback paths.

### 10.3. Budgets and representativeness

Projects can set overhead budgets against a reference workload: latency, CPU, memory, evidence volume, and test duration. Never treat marketing percentages as proven requirements.

If agents must sample or disable rules to meet budgets, those adjustments enter evidence scope. Never silently reduce observability while gates assume old coverage.

Evidence queues need bounds and full-queue statuses. Data loss or stalled observation must mark the run appropriately rather than overwriting with "0 issues."

Run appropriate checks on target artifacts without test agents attached to catch startup, functional, or integration differences. This adds evidence without turning a quick smoke test into a full equivalence guarantee.

### 10.4. Measurable targets and recovery

Example policy requirements:

- All critical test-plan scenarios must have applicable assertions and observations before the gate.
- Within at most 120 seconds after all run tasks conclude, the system confirms finalization or marks incomplete.
- Runs losing events beyond policy tolerances keep insufficient-evidence status.
- Raw evidence omits credentials; storable evidence has retention, owner, and access controls.
- Urgent-tier findings undergo initial triage within project-defined deadlines.

The 120-second bound is an illustrative wait limit, not a guarantee every backend meets it. Timing out without complete data must reflect true status rather than auto-completing.

When collectors or agents fail, restore environments to locked configurations, assign a fresh run ID if retrying, and link back to the failed run. Never stitch fragments from different subjects into one "complete" run.

Clean up fixtures, queues, exported files, and test accounts per created scope. Isolate retained evidence from temporary resources slated for deletion.

## 11. Verification plan for IAST deployment

These cases check both the application and collection system trustworthiness. They are not claims of running tools against a real system in this lesson.

| Case | Setup or fault injected | Acceptance outcome |
| --- | --- | --- |
| T01 | Valid run, matching subject, all workloads and mandatory scenarios | Sufficient evidence and gate evaluates real findings/assertions |
| T02 | Agent disabled while functional tests pass | IAST does not pass; status shows missing observation |
| T03 | Agent connected yet mandatory SQL hook inactive | Gap caught via calibration; group not counted covered |
| T04 | Worker uninstrumented in document export flow | Does not report complete end-to-end |
| T05 | Previous build report or wrong mandatory config submitted | Inapplicable to new candidate |
| T06 | Two parallel runs sharing an application name | Observations, findings, and decisions do not mix |
| T07 | Collector disconnects or evidence queue fills | Records lost/insufficient data; never converts to 0 findings pass |
| T08 | Tests use only admin while plan requires users and wrong tenants | Fails scenario coverage |
| T09 | Unauthorized request blocked before SQL | Denial assertion passes without requiring reaching disallowed sinks |
| T10 | String concatenation into SQL executed with supported hook | Rule-compliant evidence and proper triage; not HTTP status alone |
| T11 | Fixed via binding yet retest never hits query | Defect stays open due to missing fix-path evidence |
| T12 | Fix executes target path, hooks active, data handled safely | Fix verified within tested scope |
| T13 | Suppressions/custom sanitizers widened without authority | Effective rules unchanged; audit preserved |
| T14 | Canary credential passed through cookies, headers, body, and errors | Absent from forbidden outputs, including IAST evidence |
| T15 | Unauthorized source submits PASS field for another run | Grants no authoritative decision |
| T16 | Instrumentation exceeds budget or disables rules out of contract | Run reflects error/limit without retaining old coverage claims |
| T17 | Expired exception or mismatched subject/scope | Rejected by gate |
| T18 | Run ends while events arrive late or lack finalization | Not treated as finalized; handled per wait deadline and reconciliation contract |
| T19 | Agent supports blocking while baseline permits observation only | Never auto-enables intervention skewing test semantics |
| T20 | Rerun after recovery and environment cleanup | Never mixes stale events; preserves history and deletes scoped temps |

### 11.1. Given–When–Then example

```gherkin
Given the SQL fix is identified by a new build
And the old finding links to the document search flow
And the retest only hits the login page without running search
When the system receives a report with zero SQL findings
Then do not change defect status to verified fixed
And evidence shows the search scenario lacks mandatory observation
And the gate holds the candidate if that flow is mandatory
And finding and retest history remain preserved
```

Positive cases re-run the exact flow with active hooks, passing data assertions, and policy-compliant finding updates. Systems must support both confirming valid fixes and catching insufficient retests.

## 12. Exercise: fixing "run IAST with no critical bugs"

A team states its release condition:

> Run API tests with the agent attached. If the dashboard shows no critical bugs, release. If the agent fails, use the latest report.

The app has a multi-tenant API and file export workers. Current tests use only an admin account; the collector shares an app name across branches.

Rewrite the specification covering:

1. Subject, environment, test plan, agent/rule pack, and workloads requiring instrumentation.
2. Permission/tenant matrix for search, document read, and file export.
3. Which observations apply per path, including paths denied before sinks.
4. How to verify agent/hooks and data finalization.
5. Gate outcomes when 0 findings occur with missing workers or build-mismatched reports.
6. Redaction, evidence permissions, budgets, and failed-run recovery.
7. Triage, suppressions, exceptions, and post-fix closure criteria.

Sample traceability chain:

| Link | Content |
| --- | --- |
| Application risk | Search input alters SQL structure |
| Application requirement | SEC-DATA-03: data bound per contract |
| Evidence requirements | IAT-01, IAT-03, IAT-05, and IAT-10 |
| Architecture | Test harness, SQL agent/hook, collector, and gate |
| Testing | T03, T10, T11, and T12 |
| Evidence | Subject, run/config, filtered source/sink, and data assertions |

When findings arise, fix root causes and add regressions along actual flows. Integrating evidence into development and preventing recurrence aligns with SSDF's broader aims of reducing vulnerabilities, limiting impact, and addressing root causes. [NIST SP 800-218: SSDF 1.1](https://csrc.nist.gov/pubs/sp/800/218/final)

The target deliverable is an evidence contract: what scenarios ran, what was observed, what gaps remain, and why those results permit or block the candidate in the development lifecycle.
