# Static analysis

## 1. Objectives in secure development

Static analysis is the analysis of source code or program representations to infer properties without running the application in a specific business scenario. In security, static analysis helps detect dangerous patterns, untrusted data flows, and API usage that violates policy.

In the Secure development chapter, security requirements must go beyond "must run a SAST tool." One must specify:

- Which risks must be checked by static analysis.
- Which languages, modules, build variants, and code types are in scope.
- Which rules and data models are used.
- How to determine whether an analysis run completed with sufficient scope.
- Which findings must block changes or releases.
- Who triages findings, and how false positives and exceptions are handled.
- What evidence links results to the exact revision and relevant artifacts.

SAST is the common term for static application security testing. The level of assurance depends on techniques, models, coverage, and how results are used in the development workflow.

This lesson uses an order-processing service as an example. Requirement IDs, time thresholds, and policy decisions are design illustrations and must be tailored to the actual product's risk.

## 2. What does static analysis check?

| Technique group | Examples of what is checked | Limitations to understand |
| --- | --- | --- |
| Pattern matching | Strings or structures resembling dangerous API usage | May lack context and miss alternate ways of writing |
| Syntax and type analysis | Method calls, objects, AST structures | Requires accurate language and syntax-version understanding |
| Control-flow analysis | Branches and conditions that can reach a processing point | Depends on approximations of execution paths |
| Data-flow analysis | Values flowing through assignments, parameters, and return values | Can struggle to trace through frameworks or dynamic mechanisms |
| Taint analysis | Data from untrusted sources reaching sensitive sinks | Requires models of sources, propagation, sinks, and context-aware handling |
| Interprocedural analysis | Relationships across functions or modules | Carries cost and modeling limits |
| Code-related config analysis | Debug enabled, access controls, or sensitive configuration | Must determine effective configuration and applicable environment |

A tool may combine multiple techniques. Do not infer inter-module or data-flow analysis capabilities simply because a tool carries a "security" label.

A key concept is the **approximation model**. A tool does not always know every exact state and path of a program. Over-approximate models may report paths that cannot actually occur; under-approximate models may miss dangerous paths.

Therefore, requirements must state the assurance scope and how uncertainty is handled. "No findings" only reflects the outcome of the analysis within the executed scope; it does not prove the program is free of security defects.

## 3. Linking with threat models and security requirements

Start from assets, trust boundaries, and behaviors to prevent:

| Risk | Program behavior requirement | Static analysis direction |
| --- | --- | --- |
| User data alters SQL structure | Query values must be bound; dynamic structural parts must be controlled | Trace input flows to SQL execution APIs and statement construction sites |
| Secrets placed into logs | Do not log tokens, keys, or secret data outside policy | Trace data classified as sensitive to loggers |
| Input controls OS commands | Do not concatenate untrusted data into command strings outside contract | Inspect flows to process-creation APIs |
| Input controls files read or written | Access paths must stay within permitted bounds | Inspect path construction and usage alongside filesystem design |
| External URL drives internal connections | Network destinations must be identified and controlled per policy | Trace URL flows to HTTP clients and examine target-check models |
| Privileged branch lacks controls | Every privileged operation requires appropriate access checks | Use custom rules and business-context review |

Distinguish product security requirements from tool rules.

For example:

- **Product requirement:** user data must not alter SQL statement structure.
- **Analysis rule:** detect data from HTTP requests reaching a SQL sink via string concatenation.
- **Evidence criteria:** representative defective samples are detected; fixed code is analyzed; related tests confirm correct behavior.

A rule does not cover every way to violate a requirement. Conversely, a finding is not necessarily a real violation if the tool does not understand a valid constraint. Maintain traceability across risks, requirements, rules, and complementary verification.

## 4. Understanding sources, sinks, and context-appropriate handling

### 4.1. Sources and propagation

A source is a point where tracked data enters the program, such as:

- Fields of an HTTP request.
- Messages from a queue that may carry untrusted data.
- Contents of files or configurations controlled externally.
- Data from another system crossing a trust boundary.
- Sensitive data that must be tracked to prevent leaks.

Data can travel through DTOs, mappers, services, and repositories before reaching its point of use. If a tool inspects only individual files in isolation, it may lose track of this path.

A variable name such as `validatedInput` or `trustedTenant` does not prove security properties. Models must rely on actual behavior and contracts.

### 4.2. Sinks

A sink is a point where data can cause a sensitive effect:

- Executing queries.
- Spawning processes.
- Reading or writing files.
- Sending network requests.
- Writing logs or exporting data.
- Interpreting templates or expressions.

Risk severity depends on how data is used. Data bound as a SQL value differs fundamentally from data concatenated into SQL structure.

### 4.3. Safe handling must match the property being protected

A check or transformation is only effective for the property it proves.

For example:

- SQL parameter binding protects bound value positions.
- Length validation does not automatically protect query structure.
- Encoding for one display context provides no general guarantee for SQL or OS commands.
- Checking that a URL starts with HTTPS does not prove the network destination is permitted.
- String-based path normalization does not cover all filesystem and symlink conditions.

Do not mark a utility function as a "universal sanitizer for all inputs" just to reduce finding counts. Wrong models can cause the tool to stop tracking flows that remain dangerous.

For custom frameworks, explicitly define sources, sinks, wrappers, and validator contracts. Every important model should have positive and negative examples to re-verify when the framework changes.

## 5. Java example: from SQL finding to testable requirement

### 5.1. Pattern that must be detected

Illustrative snippet:

```java
String sql =
        "SELECT order_id FROM orders WHERE customer_name = '"
        + customerName
        + "'";

statement.executeQuery(sql);
```

If `customerName` comes from a request, an untrusted data path participates in building SQL structure. The tool must detect this across source and sink, even if they sit in different layers.

A useful finding should identify:

1. The source introducing data.
2. Relevant propagation or transformation steps.
3. Statement construction location.
4. Executing sink.
5. Rule ID, severity, and analysis limitations.

Showing only a single line at the sink can make it hard for the fixer to pinpoint the root cause.

### 5.2. Parameterized pattern

The example below uses Java 17+ and the standard library JDBC API:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public final class OrdersRepository {
    public record OrderView(long orderId, String status) {
    }

    public List<OrderView> findByCustomerName(
            Connection connection,
            String verifiedTenantId,
            String customerName) throws SQLException {

        String sql = """
                SELECT order_id, status
                FROM orders
                WHERE tenant_id = ? AND customer_name = ?
                """;

        try (PreparedStatement query = connection.prepareStatement(sql)) {
            query.setString(1, verifiedTenantId);
            query.setString(2, customerName);
            query.setMaxRows(100);

            try (ResultSet rows = query.executeQuery()) {
                List<OrderView> result = new ArrayList<>();
                while (rows.next()) {
                    result.add(new OrderView(
                            rows.getLong("order_id"),
                            rows.getString("status")));
                }
                return List.copyOf(result);
            }
        }
    }
}
```

Here, SQL structure is fixed and values are bound. The 100-row limit is an illustrative choice; pagination and performance requirements need their own contracts.

The name `verifiedTenantId` expresses a contract callers must satisfy: tenant must be derived from verified authentication context and membership checks. The variable name does not substitute for performing that check.

The example also does not depict full per-user order-viewing permissions. Business authorization must be enforced in the appropriate design and tested separately.

### 5.3. Distinctions rules must make

- Calling `prepareStatement` with input-concatenated SQL can still violate the requirement.
- Value binding does not allow arbitrarily binding table names, column names, or keywords.
- When dynamic structure is needed, map valid choices to approved fixed structures.
- Rules must recognize actual JDBC wrappers or query libraries in scope.
- Fixes must be verified on the relevant execution paths rather than merely changing an API name so the finding disappears.

This is a SQL injection example. The same analysis method does not prove users are authorized to view the exact resource, as authorization rules may depend on business context unknown to the tool.

## 6. Specifying scope and coverage

### 6.1. What must be inventoried

An analysis record should identify:

- Repository, revision, and candidate under inspection.
- Modules and languages.
- Production, test, or build-tool sources.
- Build variants and compilation conditions.
- Generated code, templates, and related configurations.
- Dependencies or bytecode needed for type and interprocedural analysis.
- Excluded areas along with rationale and authority.

Do not assume a scan at the root directory covers all modules. A module may be skipped due to configuration, build errors, unsupported languages, or mismatched paths.

Vendored or generated code can ship into the product. Control decisions must be based on risk and origin rather than blanket-excluding all of it just to reduce noise.

### 6.2. Completed analysis requires evidence

Identify signals such as:

- Count and set of expected in-scope sources.
- Set of sources actually analyzed.
- Relevant parse, modeling, or compilation errors.
- Unsupported languages or features.
- Rule bundles and mandatory rules enabled.
- Loaded source/sink/framework models.
- Analysis steps downgraded or skipped.

A process exiting with success does not prove all these conditions hold. Evaluation mechanisms must understand the output semantics of the chosen tool.

If an engine requires bytecode or a classpath that is unavailable, state clearly the level of analysis achieved. Do not describe a regex text match as full data-flow analysis.

### 6.3. Unsupported scope

For unsupported languages or mechanisms:

1. Record the gap.
2. Assess the risk.
3. Choose complementary controls such as specialized review or appropriate testing.
4. Assign an owner and deadline.
5. Apply an exception if required by policy.

An exception may allow release within approved scope. Reports must still reflect unanalyzed parts rather than changing actual coverage to complete.

## 7. Selecting and managing rules by risk

### 7.1. Mandatory rules must be traceable

Each major rule group should document:

- Related risks or requirements.
- Supported languages and APIs.
- Sources, sinks, and safe-handling conditions.
- Tool-suggested severity and how policy uses it.
- Known limitations.
- Example suite for verifying expected behavior.

API-usage rules may fit a specific prohibition. Data-flow rules fit when risk depends on data origin. Not every requirement needs the same technique.

### 7.2. Rules and models also have a lifecycle

When adding rules, changing engines, or updating frameworks, examine:

- Do new findings reflect risk or a modeling change?
- Do rules still recognize application wrappers?
- Are any safe patterns being misinterpreted?
- Are any new dangerous patterns being missed?
- Which old results or suppressions need re-evaluation?

Engine, rule, and model versions must appear in reports to explain differences across runs.

Do not automatically disable a rule just because it emits many findings. Determine the root cause: genuine technical debt, missing models, overly broad rules, or misconfigured scope.

### 7.3. Verifying rules with controlled examples

An example suite for a rule may include:

- Direct dangerous data flow.
- Flow across multiple functions or wrappers.
- Contract-compliant safe flow.
- Branch lacking sufficient data to conclude.
- Syntax or frameworks used by the product.

Detection rate on an example suite measures capability only on that set. Never use it to claim 100% vulnerability detection in real programs.

Fixtures intentionally containing defective patterns must be managed separately so they do not pollute product gates. Fixture exclusions must be narrowly scoped; never create a path where production code can be placed in an ignored area.

## 8. Triaging findings and remediation ownership

### 8.1. Minimum finding metadata

A finding needs:

- Rule ID, version, and risk group.
- Repository, revision, and analysis scope.
- Relevant locations and data flows if available.
- Severity, confidence, or corresponding supporting data.
- Remediation owner.
- Conclusion, rationale, and evidence.
- Links to fix changes and re-verification results.

Findings need stable identifiers to track across line-number shifts. However, an identical fingerprint does not prove logic is unchanged; edits to sources, sinks, callers, or models may require re-evaluation.

### 8.2. Separating status dimensions

An illustrative model:

```text
analysisStatus:
  COMPLETE | PARTIAL | FAILED

assessment:
  UNREVIEWED | NEEDS_CONTEXT | CONFIRMED | FALSE_POSITIVE

remediation:
  OPEN | IN_PROGRESS | FIXED_IN_CANDIDATE | VERIFIED_IN_TARGET

riskDisposition:
  NO_EXCEPTION | ACCEPTED_UNTIL_EXPIRY

gateDecision:
  PASS | BLOCK | INCOMPLETE | PASS_WITH_EXCEPTION
```

A finding with an accepted risk may remain CONFIRMED and OPEN. It does not become a false positive.

A COMPLETE analysis can still contain findings that must BLOCK. A PARTIAL run does not become clean merely because zero findings were reported.

### 8.3. Contextual triage

Triage owners must verify:

1. Does data truly come from a tracked source?
2. Can the flow exist under in-scope configurations?
3. Does the sink cause the impact described by the rule?
4. Does any control satisfy the exact property needing protection?
5. What are the consequences and exposure?
6. Do modeling limitations leave the conclusion uncertain?

With reflection, dependency injection, plugins, and code generation, exercise caution before concluding no execution path exists.

Not seeing a path in a test trace does not prove the path cannot exist. A false-positive conclusion must rest on verifiable technical conditions.

## 9. Baselines, suppressions, and exceptions

### 9.1. Baselines manage backlog

Baselines separate known findings from new ones. They do not turn legacy defects into accepted risks.

Protect:

- Timestamp and revision creating the baseline.
- Permissions to add findings to the baseline.
- Owner and deadline for legacy findings.
- Rules for pre-existing critical/severe defects.
- Baseline change history.

Do not regenerate the baseline from new results on every build, as that can silently fold new defects into the known group without a decision.

### 9.2. Do not inspect only changed lines

A small edit can create a data path to a sink in an untouched file. For example, a new controller passes input to an older repository that previously only received internal values.

Incremental analysis needs sufficient context and path-change detection. Gates may prioritize new findings caused by the change, but should not filter solely by line numbers inside the diff.

Periodic full analyses per policy are required to catch drift, rule updates, or impacts missed by incremental analysis.

### 9.3. Suppressions require justification

A suppression must bind to:

- Rule and specific finding or flow pattern.
- Technical rationale.
- Artifact or revision, code scope, and relevant assumptions.
- Authorized reviewer.
- Expiration or re-evaluation triggers.

Do not disable an entire rule group or directory because of a local false positive.

If a suppression relies on a validator, changes to the validator, callers, or models must trigger re-evaluation. Line-number shifts do not necessarily invalidate a suppression, whereas semantic changes can invalidate its original basis.

### 9.4. Exceptions are risk decisions

Exceptions for real findings require residual risk, compensating controls, remediation owner, risk acceptor, and expiration.

A source-code comment does not grant authority to bypass a gate. Systems must verify authority, scope, and validity of the decision.

If a finding reaches its acceptance expiration unfixed, policy must specify blocking or escalation behavior; do not auto-renew just so builds pass.

## 10. Security requirements and acceptance criteria

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| SEC-SAST-01 | Every release candidate must be analyzed across mandatory scope | Captures revision, modules, languages, and expected sources; gaps clearly reflected |
| SEC-SAST-02 | Mandatory rules must tie to risks and be verified | Representative defective samples detected; safe samples interpreted per contract |
| SEC-SAST-03 | Results must record engine, rules, models, and configuration | Basis of analysis can be reconstructed and cross-run differences explained |
| SEC-SAST-04 | Parse errors, missing data, or skipped scope must yield insufficient-evidence status | No default PASS solely because finding count equals 0 |
| SEC-SAST-05 | Findings must include sufficient context and owners for resolution | Includes source/sink or equivalent evidence, revision, rule, and triage conclusion |
| SEC-SAST-06 | Policy-violating risks must block release absent valid exceptions | Confirmed blocking-tier findings produce BLOCK |
| SEC-SAST-07 | Unclassified severe findings must remain pending resolution | Never auto-marked false positive or ignored due to missing context |
| SEC-SAST-08 | Suppressions, baselines, and exceptions must be governed | No unapproved entry of new bugs into baseline; out-of-scope or expired exceptions do not pass gate |
| SEC-SAST-09 | Fixes must be verified with corresponding coverage | Finding disappears because fixed code was analyzed, not because rules or paths were dropped |
| SEC-SAST-10 | Results must link to the exact candidate and artifact build process | Old revision results cannot approve a modified candidate |
| SEC-SAST-11 | Analyzing untrusted code must not leak secrets or grant release authority | Runners and supporting build steps hold privileges commensurate with input trust |
| SEC-SAST-12 | Results and evidence must be protected | Enforces read/write access control and avoids exposing sensitive data out of scope |

### Illustrative gate policy

- Confirmed high or critical finding: BLOCK, unless covered by an active valid exception.
- High or critical finding lacking sufficient triage: INCOMPLETE, awaiting a grounded decision.
- Analysis missing mandatory scope or mandatory rules unrun: INCOMPLETE.
- Triaged lower-severity findings: handled per policy deadlines and conditions.
- Baseline findings remain subject to corresponding risk and exception rules.
- Valid exception: PASS_WITH_EXCEPTION within approved scope, never displayed as defect-free.

### Illustrative deadlines

A service might commit to:

- Completing initial triage for critical within 4 hours and high within 24 hours.
- Setting remediation deadlines of 72 hours for critical and 7 days for high.
- Re-evaluating suppressions when code or models underlying the conclusion change.
- Reviewing rule updates received from approved sources within 7 days.

Finding handling clocks start upon receiving reliable results for an in-scope candidate, and are not reset by recreating tickets or re-running tools.

These milestones are illustrative choices. Active exploitation signs or special risks require dedicated incident response rather than passively waiting out standard timers.

## 11. Pipeline integration and candidate binding

Reference flow:

```mermaid
flowchart LR
    A[Candidate revision] --> B[Inventory scope and analysis inputs]
    B --> C[Run selected engine, rules, and models]
    C --> D[Evaluate completeness]
    D --> E[Triage findings and exceptions]
    E --> F[Gate decision]
    F --> G[Traceable build and release]
    G --> H[Verify fixes and monitor]
```

### 11.1. Candidates must have immutable identifiers

Results must bind to the full revision or equivalent identifier of the inspected source. If the pipeline checks a branch and deploys a newer state of that branch, the evidence no longer matches.

For candidates created by integrating multiple changes, inspect the exact integrated state per policy. Do not rely solely on individual branch results when configurations or paths can change after merging.

If analysis depends on bytecode, dependency graphs, or build configurations, record identifiers of those inputs as well.

### 11.2. Source analysis and artifact assurance

SAST on source provides evidence about the inspected source and models. To use it in artifact release decisions, maintain traceability across source, build configuration, and final artifact.

Do not assume a source scan proves every byte inside an artifact was analyzed. Generated code, packaging steps, embedded libraries, or other build inputs require relevant controls.

### 11.3. Securing the analysis environment

Static analysis itself does not execute business logic, yet pipelines may invoke compilers, generators, or plugins to prepare inputs.

For untrusted input code:

- Isolate privileges and environments appropriately.
- Do not mount production secrets or release-signing privileges.
- Restrict network and resource access to the task.
- Control caches and inputs from other runs.
- Protect rule configs and gate logic from candidate self-relaxation.

A source change must not disable mandatory rules and then use the resulting report as proof of policy compliance.

## 12. Testing static analysis requirements

| Scenario | Expected result | Related requirements |
| --- | --- | --- |
| HTTP input concatenated into SQL sink | Finding with accurate source, sink, and data flow | SEC-SAST-02, SEC-SAST-05 |
| Dangerous flow across wrappers or multiple modules | Detected within committed model scope | SEC-SAST-01, SEC-SAST-02 |
| Fixed-structure SQL with bound values | Not misjudged due to missing model, or has verified triage | SEC-SAST-02 |
| Prepare API called with concatenated SQL | API name not treated as sufficient safety | SEC-SAST-02 |
| Validator checking only length | Does not clear taint for SQL protection property | SEC-SAST-02 |
| Module missing from scan configuration | Gap detected; no default PASS | SEC-SAST-01, SEC-SAST-04 |
| Parser syntax unsupported or missing classpath | PARTIAL or FAILED depending on impact scope | SEC-SAST-04 |
| Mandatory rule disabled by candidate | Gate rejects configuration or reports insufficient evidence | SEC-SAST-02, SEC-SAST-11 |
| Tool process succeeds without analyzing expected source | No PASS based solely on exit code | SEC-SAST-04 |
| Confirmed high finding without exception | BLOCK | SEC-SAST-06 |
| High finding lacking sufficient context | INCOMPLETE, not auto-marked false positive | SEC-SAST-07 |
| New finding added to baseline without decision | Baseline cannot bypass policy | SEC-SAST-08 |
| New caller sends input to sink on untouched line | Analysis or complementary control detects impact | SEC-SAST-01, SEC-SAST-08 |
| Suppression matches rule but wrong context | Does not auto-suppress new finding | SEC-SAST-08 |
| Expired exception | Stops passing the gate | SEC-SAST-08 |
| Finding disappears because module dropped from scan | Not marked fixed | SEC-SAST-04, SEC-SAST-09 |
| Finding disappears after fix with sufficient coverage | Recorded FIXED_IN_CANDIDATE with evidence | SEC-SAST-09 |
| Candidate changes after scan | Old results cannot approve new state | SEC-SAST-10 |
| Analysis-prep pipeline tries accessing out-of-scope secrets | Denied with appropriate evidence | SEC-SAST-11 |
| Report contains sensitive source snippets | Exported only via authorized channels and permissions | SEC-SAST-12 |

### Given/When/Then example for completeness

```text
Given:
  The service has two in-scope SAST production modules.
  Policy requires analyzing both modules.
  One module is skipped due to a modeling error.

When:
  The pipeline receives a report with zero findings from the remaining module.

Then:
  The overall result is not PASS.
  The report clearly identifies the missing module and cause.
  The gate returns INCOMPLETE absent a valid exception.
  Zero findings are not interpreted as proof of sufficient scope.
```

Tests must prove both detection paths and incomplete-tool paths. Merely detecting vulnerable samples is insufficient to verify gates and evidence governance.

## 13. Fix verification and effectiveness measurement

### 13.1. Fix verification conditions

When a finding no longer appears, check:

1. The exact revision containing the change was analyzed.
2. Relevant modules, rules, and models still ran.
3. No unapproved new suppression hid the finding.
4. The data path or defect condition was appropriately altered.
5. Complementary tests confirm the security property at the needed boundary.

If the requirement is resolution in a deployed environment, add evidence that the fixed artifact was rolled out to that environment. "Fixed in candidate" and "replaced in running instances" are two distinct conclusion scopes.

### 13.2. Useful metrics

Track:

- Coverage of sources and mandatory rules.
- Rate of PARTIAL or FAILED analyses.
- Triage and remediation times by risk tier.
- Reopened findings due to incomplete fixes.
- Overdue exceptions, suppressions, and legacy findings.
- Out-of-process gate bypass count.
- Detection capability against known verification suites.

The rate of confirmed findings among triaged items can reflect rule utility in that set. Record sampling methodology, as reviewed items may not represent all findings.

One cannot infer actual miss rates solely from bugs tools found. Evaluating blind spots requires combining reviews, dynamic testing, incidents, and benchmark sets with expected outcomes.

A drop in finding counts may stem from fixing bugs, or from losing coverage or disabling rules. Reports must link metrics to scope and configuration changes.

## 14. Traceability across the development lifecycle

| Risk | Requirement | Enforcement point | Evidence |
| --- | --- | --- | --- |
| R-SAST-01: untrusted data reaches dangerous sinks | SEC-SAST-02, SEC-SAST-05 | Data-flow rules and models | Defect samples, flow reports, and triage conclusions |
| R-SAST-02: module skipped then clean result published | SEC-SAST-01, SEC-SAST-04 | Scope inventory and gate | Missing-module tests, parse errors, and analyzed source counts |
| R-SAST-03: real findings hidden via configuration | SEC-SAST-08, SEC-SAST-11 | Baseline, suppression, and policy-edit privileges | Change audits and gate-bypass privilege tests |
| R-SAST-04: using reports from stale code | SEC-SAST-10 | Candidate binding and build chain | Revision, configuration, and artifact linkage |
| R-SAST-05: marking fixed when rules no longer run | SEC-SAST-09 | Coverage and fix re-verification | Comparison reports and behavioral tests |
| R-SAST-06: exposing source or secrets via pipeline | SEC-SAST-11, SEC-SAST-12 | Runner privileges and evidence store | Access tests, logs, and report export paths |

During design, identify security requirements and boundaries that SAST can help check. During implementation, select rules, models, and scope matching the architecture. Before release, verify completeness, handle findings, and bind results to the exact candidate. Afterward, maintain rules, review exceptions, and learn from defects static analysis missed.

Manual review, dynamic testing, dependency analysis, and secret checks contribute distinct perspectives. Specifications must explicitly assign which evidence satisfies which requirement.

Clear static analysis requirements tell implementers what to analyze, testers when results are insufficient, and risk owners why a candidate is permitted to release. Security value comes from the chain of risk, rules, coverage, decisions, and verifiable evidence.
