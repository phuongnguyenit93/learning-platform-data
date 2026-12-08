# Interpreting Automated Warnings and Reasoning About Relevance

A CI pipeline reports 47 warnings after a team upgrades its code-analysis tool. Among them are a method-complexity warning, a dependency CVE, a potential null dereference, a naming rule violation, and a SQL injection alert. The team cannot fix everything in a single day. Looking solely at red badges or tool-assigned severities risks spending hours on low-impact findings while overlooking a path with genuine security exposure. Conversely, dismissing warnings wholesale because "the tool is noisy" lets critical defects reach production.

Automated warnings are **signals requiring investigation**, not final verdicts on quality or risk. Analysis tools operate on rules, models, and the code artifacts visible to them. They can spot a suspicious pattern without knowing business context, runtime configuration, user reachability, or compensating controls in other layers.

The lesson **"Interpreting Automated Warnings and Reasoning About Relevance"** belongs to the **Practice** chapter of `CODE_QUALITY_FUNDAMENTALS`. The module's goal is understanding what makes source code **reliable, understandable, and changeable**. Skillful triage turns raw tool signals into evidence-backed decisions: fix now, schedule work, accept risk with an expiration date, suppress with proof, or gather missing information.

After this lesson, you can:

- Distinguish a tool finding from a confirmed defect.
- Read rule definitions, locations, input data, and tool detection limits.
- Evaluate a finding by likelihood, reachability, impact, and operational context.
- Distinguish false positives, non-applicable findings, duplicates, accepted risks, and already-fixed issues.
- Present evidence-backed reasoning instead of saying "this warning is irrelevant."
- Prioritize by real risk rather than relying solely on default tool severity.
- Apply narrow suppressions or exceptions with an owner and review date.
- Record triage decisions so future reviewers and maintainers understand why.

## 1. What Is an Automated Warning Telling You?

A tool may flag:

- A variable possibly used before a null check.
- A string concatenated directly into a SQL statement.
- A dependency version listed in a security advisory.
- A method with too many branches or parameters.
- An unreachable branch according to static analysis.
- An API that might leak sensitive data into logs.
- Code violating a formatter or coding convention.
- A test suite missing coverage on a branch.

Each finding typically includes:

| Field | Meaning |
| --- | --- |
| Rule ID | Rule code to look up detection logic and limitations |
| Message | Description of what the tool suspects |
| Location | File, line, symbol, or dependency involved |
| Severity | Seriousness according to the tool's model |
| Confidence | Detector certainty level, if provided |
| Evidence / trace | Data flow, call path, or snippet supporting the alert |
| Remediation | Suggested fix or documentation link |
| Suppression state | Whether the finding is excluded or waived |

Not every tool populates all fields. When evidence or confidence is missing, the triager must inspect source, tests, configs, or runtime behavior directly.

### A Finding Does Not Automatically Mean a Bug Occurred

For example, a "possible null dereference" warning might mean:

1. The tool observed a control-flow path where a variable could be null.
2. Whether that path actually reaches the dereference needs verification.
3. Whether valid inputs can ever produce null depends on contracts and validation.
4. If triggered, consequences could range from an exception or failed request to broader corruption.

Only after checking these points does the team know if the finding is a reproducible defect, latent risk, non-applicable alert, or false positive.

## 2. Distinguishing Triage Dispositions

Do not collapse every decision into "fix" or "ignore." Distinct outcomes exist:

| Disposition | Meaning | Action |
| --- | --- | --- |
| **Confirmed issue** | Real defect or risk in the current context | Fix, mitigate, or schedule remediation |
| **True positive, low relevance** | Pattern exists as reported, yet low impact or off active paths | Document rationale and set priority |
| **False positive** | Condition assumed by the rule does not hold in real code | Document proof and suppress per process |
| **Not applicable** | Rule is valid generally, yet inapplicable to this file type, environment, or usage | Record scope and rationale |
| **Duplicate** | Same root cause already reported elsewhere | Link to primary finding, avoid double work |
| **Already fixed** | Current source is fixed; scan result or branch is stale | Re-scan the right commit and confirm |
| **Accepted risk** | Risk is real, yet the owner decides to accept it temporarily | Record approver, mitigations, and review date |
| **Needs investigation** | Current evidence is insufficient to conclude | Assign investigator and open questions |

A true-positive finding can still have low priority. Conversely, a low-confidence alert may demand immediate investigation if potential impact is severe. **Detection accuracy, contextual relevance, and action priority are three separate questions.**

## 3. Read the Rule Before Concluding

When inspecting a finding, never stop at the summary message. Read the rule documentation and ask:

- What code pattern or condition does the rule look for?
- Does it use syntax matching, type analysis, control flow, taint tracking, or dependency metadata?
- Does it require special configuration to understand the framework?
- Does it have known limitations around reflection, generated code, or dynamic dispatch?
- Are there documented false positives or recommended exclusion patterns?
- Is severity fixed by the rule or adjusted by context?
- Which rule/tool version produced this finding?

For instance, a SQL-injection rule may flag string concatenation inside SQL wrappers. If the analyzer cannot trace an internal helper to see parameters are properly bound, it may warn even when runtime uses parameterized queries. Still, saying "we have a repository layer" proves nothing—trace values all the way to the final SQL execution.

### Rule ID Matters More Than Short Messages

Dashboard messages are often truncated. The Rule ID points to exact definitions, versions, and guidance. Record Rule ID alongside location and scanner version during triage so others can re-verify when rules evolve.

## 4. Evaluating Relevance in Context

Judge a finding within its execution paths, data flow, and system environment using these questions:

### Reachability

- Is this code invoked in production?
- Which entry points reach it?
- Does a feature flag or configuration disable the branch?
- Can users or external systems control the inputs?
- Do permissions or preconditions restrict callers?

### Likelihood

- Can the warning condition occur with valid inputs?
- Does validation actually enforce that constraint?
- Are race conditions or async states involved?
- Can the path execute under the current deployment config?

### Impact

- Can it cause crashes, data corruption, data loss, or duplicate transactions?
- Can it leak sensitive data, bypass authorization, or degrade availability?
- Does it affect a single request or cross tenants/services?
- How quickly can it be detected and recovered?

### Existing Controls

- Is there validation at a trusted boundary?
- Are parameterized queries, output encoding, or authorization enforced elsewhere?
- Do transactions, idempotency keys, or DB constraints protect invariants?
- Are rate limits, timeouts, monitoring, or rollbacks active?
- Are those controls verified by tests or merely assumed?

Not every finding requires a long essay. A formatting alert needs only project style rules. A SQL-injection or authorization alert requires tracing data and permissions thoroughly.

## 5. Tool Severity Is Not Team Priority

Tools assign severities such as Blocker, Critical, High, Medium, or Low. Severity provides an initial sort, not the whole risk picture for your system.

Examples:

- A High alert for a hard-coded secret in test code using dummy values does not carry the same impact as a live production credential.
- A Medium alert for missing authorization on an admin endpoint can expose sensitive data and require urgent action.
- A Low complexity alert in stable code rarely touched should rank below a data-correctness defect on the payment path.
- A Critical CVE in a dependency that is unloaded or off active paths still needs reachability and deployment checks; never dismiss it just because no direct import exists.

Prioritization should weigh at least:

1. **Technical severity:** consequence under the rule or advisory.
2. **Exposure:** how easily users, data, or execution paths reach it.
3. **Impact:** blast radius and damage if triggered.
4. **Likelihood:** how readily triggering conditions occur.
5. **Compensating controls:** verified risk-mitigation measures.
6. **Urgency:** timelines driven by active exploits, releases, audits, or upcoming changes.

A qualitative priority matrix:

| Priority | Signals | Typical Action |
| --- | --- | --- |
| **P0 — Urgent** | Active exploit path or severe defect, high impact, high exposure | Trigger incident/security workflow, mitigate immediately |
| **P1 — High** | Serious risk, reachable path, insufficient controls | Prioritize fixing ahead of lower-risk work |
| **P2 — Normal** | Real issue with bounded exposure/impact or verified workaround | Schedule within normal planning cycle |
| **P3 — Low** | Primarily maintainability impact or very narrow scope | Batch when touching related code |
| **Further triage** | Insufficient evidence, potentially high consequence | Set short investigation deadline and owner |

This illustrates one way a team structures priority, not a universal severity standard. Each team must define P0–P3 within its own process.

## 6. Example 1: Possible Null Dereference Warning

Suppose the tool flags `customer.email().toLowerCase()`:

```java
String normalizeEmail(Customer customer) {
    return customer.email().toLowerCase();
}
```

Two values may be involved:

- `customer` could be null.
- `customer.email()` could return null.

Never reply "it cannot be null because the database has NOT NULL" if the method is also called from APIs, tests, file imports, or manually instantiated objects. A database constraint protects only rows persisted through that path; it does not protect every object inside the JVM.

### Evidence to Check

- All call sites of `normalizeEmail`.
- Constructors/factories building `Customer`.
- API or mapping-layer validation.
- Database constraints and historical rows.
- Tests for null customer and null email.
- Domain contract: is email mandatory in all states?

If the method only accepts `Customer` constructed via a factory enforcing non-null email and disallowing null in constructors, that is useful evidence. Still check that deserialization, reflection, or alternate constructors cannot bypass the invariant.

### Fixing If Confirmed

```java
String normalizeEmail(Customer customer) {
    Objects.requireNonNull(customer, "customer");
    String email = Objects.requireNonNull(
            customer.email(), "customer.email");
    return email.toLowerCase(Locale.ROOT);
}
```

This turns an accidental crash into an explicit boundary contract. If a missing email is a valid business case, represent and branch on it explicitly rather than throwing exceptions casually.

If the tool warns on null despite an invariant proven across every object construction path, the team may mark that location a false positive—documenting the invariant and call-site evidence rather than writing "validated elsewhere."

## 7. Example 2: SQL Injection Warning

Suspicious code:

```java
String sql = "SELECT id, email FROM customer WHERE email = '"
        + email + "'";
Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);
```

If `email` can contain user-controlled input, concatenating it into SQL can alter query syntax. This finding demands immediate investigation because data can become code.

Parameterized version:

```java
String sql = "SELECT id, email FROM customer WHERE email = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, email);
    try (ResultSet result = statement.executeQuery()) {
        // Process results.
    }
}
```

Using `PreparedStatement` separates values from SQL syntax. Even so, parameter binding does not replace authorization, business validation, or strict allowlisting for dynamic identifiers like column names and sort directions.

### Reasoning About Relevance

A solid triage note answers:

- Where does `email` originate and can users control it?
- Does the value reach the final SQL statement?
- Is there string concatenation inside underlying wrappers or query builders?
- Does the query run on production paths?
- Which tables can the DB account read or write?
- Is parameter binding enforced at the final layer?

If a tool flags a wrapper whose traced flow proves all values are bound as parameters, it may be a false positive. Present the concrete data flow and wrapper test/implementation—never conclude safety solely from a method name like `querySafe`.

## 8. Example 3: Dependency With a CVE

A scanner reports a CVE in `example-json-lib` version 2.1. Inspect:

- Direct or transitive dependency?
- Which version actually gets packaged in the production artifact?
- Which versions, modules, and configurations does the advisory affect?
- Does the application invoke the vulnerable component?
- Can input data trigger the vulnerable code path?
- Is there an official mitigation or patched version?
- Does upgrading risk compatibility or serialization changes?

Never dismiss an alert as "unused" just because there are no direct imports. Frameworks load dependencies via reflection, service loaders, or generated code. Check the dependency tree, packaged artifact, and framework wiring.

Conversely, a scanner may read stale manifests or lockfiles that no longer match shipped artifacts. Re-run against the exact commit/artifact and record the tool version.

**Reachability is strong evidence, not the sole criterion for handling a CVE.** Security policy, exploitability, exposure, and impact all matter.

## 9. Example 4: Complexity or Code Smell Warning

A tool reports high cognitive complexity on a method. This is usually a maintainability signal, not necessarily a functional defect.

Ask:

- Does the method mix unrelated responsibilities or express one cohesive algorithm?
- Does this path change frequently?
- Has this area suffered regressions or long debugging sessions?
- Do tests cover key branches and states?
- Would splitting clarify intent or merely scatter helpers?
- Are upcoming features about to touch this area?

A long parser method may cleanly represent a state machine, while a short method orchestrating side effects may be harder to maintain. Read complexity alerts alongside cohesion, churn, defect history, and upcoming work.

You can conclude a finding is **measurably true positive** yet low immediate priority. That is not a false positive: the team acknowledges high complexity while deferring refactoring with a documented reason.

## 10. Example 5: Hard-Coded Secret Warning

The scanner flags a string resembling an API key:

```java
private static final String API_KEY = "sk_example_value";
```

Pattern appearance alone does not prove a live secret. Verify:

- Is the value an active credential?
- Was it committed or leaked into artifacts/logs?
- Could it grant access outside test environments?
- What permissions does the credential carry, and is it active?
- Does usage history or audit trail need inspection?

If it is a real secret, deleting it from the current file is not enough. **Revoke/rotate the credential**, audit exposure, and move to proper secret management. Git history still retains old commits.

If it is a dummy string in a test fixture, prove it is non-functional and created solely for testing. Configure a narrow file/path exclusion if policy permits; never disable the entire rule just to silence one alert.

## 11. Example 6: Low Coverage Warning

A tool reports 42% line coverage for a package. That percentage alone does not tell whether critical behavior lacks tests.

Inspect:

- Does the package hold generated code or thin adapters?
- Are high-risk branches tested?
- Do tests assert outcomes or merely invoke methods?
- Are exception paths, boundaries, and concurrency covered?
- Did coverage drop due to new code or changed measurement config?
- Are branch/method reports available instead of line coverage alone?

Low coverage signals potential blind spots to investigate. High coverage does not guarantee good tests either: calling `calculate()` with no assertions boosts line coverage without protecting any rule.

When arguing relevance, point to **specific untested behaviors** rather than treating percentages as the whole story.

## 12. Building an Argument: Claim, Evidence, Reasoning, Decision

A reviewable triage note works well with four parts:

1. **Claim:** working conclusion—relevant, not relevant, already fixed, or needs investigation.
2. **Evidence:** files/call sites, configs, tests, dependency trees, traces, or contracts.
3. **Reasoning:** how the evidence alters likelihood or impact.
4. **Decision:** fix now, file an issue, accept risk, suppress, or investigate further.

Example:

```text
Finding:
  Possible null dereference at CustomerNormalizer.java:42.

Claim:
  Finding is relevant and requires fixing.

Evidence:
  normalize() is invoked from the customer import API.
  The DTO allows null email; there is no validation before the call site.
  Import tests currently lack a missing-email case.

Reasoning:
  External input can supply null.
  Calling toLowerCase() can throw NullPointerException,
  failing the entire import batch.

Decision:
  Add validation at the boundary and a null test.
  Keep the rule enabled in CI.
```

An unsubstantiated response:

```text
Not relevant. Definitely never null here.
```

It fails to state who enforces the invariant, where, how, and across how many entry points. Six months later, no one can verify that decision.

## 13. Distinguishing False Positives From Accepted Risks

These two labels are often confused:

- **False positive:** the tool flagged a condition that does not actually exist under the rule's assumptions.
- **Accepted risk:** the finding identifies a genuine risk that an authorized owner deliberately accepts temporarily.

False positive example: a scanner claims a variable may be null, while type invariants and every verified constructor guarantee non-null across all relevant paths.

Accepted risk example: a dependency carries a real vulnerability, exposure is limited, and immediate upgrade breaks compatibility. The security owner grants short-term acceptance with mitigations, a deadline, and an upgrade plan.

Never label an accepted risk as a false positive merely to make dashboards green. Doing so erases visibility into real residual risk.

### "Irrelevant" Must Specify in What Sense

A finding might sit outside current production paths yet still get built and activated in another profile. A rule might be accurate yet low impact. Or an alert might duplicate an existing finding.

Use precise labels with explicit conditions: "Not packaged in the current profile's production artifact per dependency report on commit X" is far more valuable than "unused."

## 14. Using Suppressions Responsibly

Suppression instructs a tool to ignore a finding or scope. It is appropriate for verified false positives or approved accepted risks, yet it can also mask future defects.

A sound suppression should:

- Target only the specific rule and location needed.
- Include a concrete rationale, never just "false positive."
- Point to supporting evidence or an explanatory issue.
- Name an owner if it represents accepted risk.
- Carry an expiration or review date for temporary waivers.
- Never silently suppress new findings for the same rule in other files.
- Be reviewed like any config change affecting quality gates.

Illustrative comment example:

```java
@SuppressWarnings("ExampleRule")
void mapTrustedValue(TrustedValue value) {
    // Suppression valid only while invariant is enforced in constructor
    // and all object-creation paths remain verified.
}
```

The rule name here is illustrative. Suppression syntax and support vary by tool. Comments alone do not prove safety; real proof must live in code, tests, or linked records.

### When Not to Suppress

- You do not yet understand what the rule detects.
- You only want the pipeline green before a deadline.
- Fixing the finding is inexpensive.
- Suppression would have to cover an entire package/module just to silence one spot.
- No owner or review date exists for risk acceptance.
- A security finding may require incident response or credential rotation.

When evidence is lacking, choose **Needs investigation** with a short deadline instead of suppressing.

## 15. Repeatable Triage Workflow

A practical sequence:

### Step 1 — Verify Scan Commit and Scope

Check commit, branch, artifact, scanner version, ruleset, and config. Avoid triaging stale reports or findings from a different branch.

### Step 2 — Read Rule and Location

Look up Rule ID, inspect surrounding code, check call sites, and examine tool-supplied traces.

### Step 3 — Trace Paths and Data

Identify entry points, inputs, trigger conditions, runtime config, and consumers. For dependencies, inspect dependency trees and packaged artifacts.

### Step 4 — Assess Exposure and Impact

Who can trigger it? What breaks if true? Is blast radius a single request, tenant, service, or whole system?

### Step 5 — Check Mitigating Controls

Look for validation, parameter binding, authorization, transactions, constraints, timeouts, monitoring, or mitigations. Verify with tests and code rather than assumptions.

### Step 6 — Select Disposition

Confirmed issue, false positive, not applicable, duplicate, already fixed, accepted risk, or needs investigation.

### Step 7 — Assign Priority and Owner

Weigh severity, exposure, impact, likelihood, and urgency. Assign an owner and review milestone.

### Step 8 — Record Decision and Evidence

Document claim, evidence, reasoning, and decision. Link issues, tests, or rule docs where helpful.

### Step 9 — Re-Verify After Fix or Suppression

Re-run the scanner on the new commit. Confirm the finding disappeared because it was fixed, not because a rule was disabled or scan scope shrank unintentionally.

## 16. New Findings, Legacy Findings, and Baselines

A project may already carry hundreds of findings before adding a scanner to CI. Blocking every PR immediately over legacy debt pushes teams to disable the scanner. Ignoring the baseline entirely lets new code pile on fresh debt.

A workable strategy:

- Capture a baseline at a specific commit and tool version.
- Block new findings exceeding defined risk thresholds.
- Prevent growth in finding count or severity across controlled scopes.
- Track legacy findings in a risk-prioritized backlog.
- Periodically ratchet down the baseline as debt is retired.
- Review ruleset deltas and new alerts whenever upgrading scanners.

A baseline does not mean old findings are harmless. It simply separates **pre-existing debt** from **regressions introduced by new changes**. Critical legacy findings still need handling under normal security/incident processes.

### Never Use "New Code" Rules to Hide Activated Legacy Risk

A small PR can open a new execution path into legacy code holding a severe flaw. Even if that finding sits in the baseline, increased exposure demands re-evaluation. "New scope" covers not only edited lines, but newly exposed paths.

## 17. Different Tools Have Different Blind Spots

Common tool categories:

| Tool Type | What It Detects | Limits to Remember |
| --- | --- | --- |
| Compiler and type checker | Syntax, type errors, some static inconsistencies | Does not prove business logic is right |
| Formatter / linter | Style, conventions, simple patterns | Does not evaluate architecture or design |
| Static analysis | Nullability, control flow, bug patterns, complexity | May miss runtime wiring/reflection |
| SAST / taint analysis | Data flow from sources to sensitive sinks | Depends on framework models and config |
| Dependency scanner | Versions listed in advisories/CVEs | Must check artifacts, modules, and reachability |
| Secret scanner | Credential-like strings | Must verify live validity and exposure |
| Test coverage | Executed lines/branches | Does not prove assertions are meaningful |
| Dynamic analysis | Behavior observed during specific runs | Covers only executed inputs and paths |
| Performance profiler | Hot paths, allocations, latency under measured loads | Depends heavily on workload and environment |

Never ask a tool to answer questions beyond its design. Coverage cannot prove absence of SQL injection; SAST cannot verify refund formulas; formatters cannot confirm maintainability.

## 18. Triage Record Template

A finding log can follow this template:

```markdown
# Triage Finding

## Identification
- Tool:
- Tool version:
- Rule ID:
- Commit / artifact:
- File and location:

## Description
- Tool message:
- Evidence / trace:
- Tool-reported severity and confidence:

## Context
- Entry point / execution path:
- Input data:
- Runtime / configuration:
- Related consumers or dependencies:

## Assessment
- Reachable?
- Trigger conditions:
- Impact if triggered:
- Verified safeguards:
- Limits of evidence:

## Conclusion
- Disposition:
- Priority:
- Rationale:
- Linked evidence:

## Action
- Owner:
- Remediation plan:
- Due / review date:
- Suppression / exception if any:
```

You do not need to fill every field in detail for every alert. A style warning needs only a brief note. Security or data-integrity findings deserve thorough evidence and clear ownership.

### Example Short Record for a Complexity Alert

```text
Rule:
  MethodCognitiveComplexity

Finding:
  OrderReconciliationService.reconcile()

Disposition:
  True positive, low immediate priority.

Evidence:
  Method has many state branches, yet all branches execute
  a single cohesive reconciliation flow.
  Existing tests cover all valid transitions.
  Module has low churn in recent releases.

Reasoning:
  High complexity is a genuine maintainability signal.
  No evidence yet that splitting now reduces risk more than
  the cost of introducing new abstractions.

Decision:
  Create conditional backlog refactor item when expanding states
  or if related bugs appear.
  Do not suppress the rule module-wide.
```

This is an example of assigning low immediate priority, not a claim that the code will never need refactoring.

## 19. Common Mistakes When Interpreting Warnings

**Trusting tool severity blindly.** Severity is one input; add exposure, impact, likelihood, and context.

**Ignoring alerts because the tool had false positives before.** Past noise does not prove the current finding is wrong.

**Reading only the flagged line.** Data flow and call paths span multiple files.

**Skipping artifact or commit verification.** Reports may be stale, from another branch, or misaligned with shipped dependencies.

**Calling unexploited findings false positives.** A risk can be real even without an observed exploit yet.

**Claiming "unreachable" without checking wiring.** Reflection, frameworks, configs, or scheduled jobs can invoke code.

**Confusing true positive with high priority.** A real code smell may carry low urgency; a low-confidence alert may warrant urgent review due to high impact.

**Overly broad suppressions.** Silencing a rule across a package hides unrelated future defects.

**Omitting owners or expiration dates.** Accepted risks easily become forgotten risks.

**Patching only the flagged line.** Root causes often sit at input boundaries, API contracts, dependencies, or configurations.

**Re-running scanners without verifying scan scope.** A vanished finding means nothing if files were excluded or rules disabled.

**Using raw finding counts as a simple quality KPI.** Tool upgrades can add warnings without code changes; track trends, severity, age, and evidence-backed resolution.

## 20. Practicing Relevance Reasoning

For each finding, draft four sentences:

1. **What do I conclude?** State provisional disposition.
2. **What evidence supports it?** Point to call sites, inputs, tests, configs, or artifacts.
3. **What does that evidence imply?** Explain likelihood and impact.
4. **What decision do I propose?** Fix, open an issue, narrow suppression, accept risk, or investigate further.

Example:

```text
Conclusion:
  The SQL injection finding is a confirmed issue.

Evidence:
  Query is built via string concatenation.
  Parameter originates from an HTTP request.
  No parameter binding exists at the final JDBC layer.

Reasoning:
  Callers can supply input altering SQL syntax.
  This path executes in production and queries the customer table.

Decision:
  Switch to PreparedStatement, add tests with special SQL characters,
  and keep the CI rule enabled.
```

Where evidence is missing, state "not yet verified" and list the open questions. Honesty about certainty beats confident guessing without proof.

## 21. Case Study Exercises

### Scenario A — Null Warning in a Domain Object

A scanner flags possible null at `order.customer().email().toLowerCase()`. Entities loaded from the database have a NOT NULL constraint, yet the same method is also called from CSV imports and test fixtures.

Identify every object-creation path, check null contracts on each path, and decide whether the finding is a confirmed issue, false positive, or needs further investigation. State which test will provide evidence.

### Scenario B — SQL Injection in a Query Wrapper

SAST flags an internal query builder. Call sites pass bound parameters, yet the wrapper also exposes an overload taking a raw SQL string.

Trace data flow to the JDBC sink, determine which overload runs in production, and present supporting evidence. If only one overload is safe, where should any suppression be placed and why?

### Scenario C — CVE in a Transitive Dependency

A scanner reports a Critical CVE in a transitive library. The dependency tree shows the module sits inside the artifact, yet it is unclear whether the vulnerable feature is used.

Distinguish presence, reachability, exploitability, and impact. What additional evidence is needed to prioritize? Why must it not be dismissed automatically simply for lacking a direct import?

### Scenario D — High Complexity in Stable Code

A method has high cognitive complexity, yet implements a stable state machine with tests covering every valid transition.

Explain why the finding can be a true positive with low priority. What changes or evidence would make you raise its priority?

### Scenario E — Secret Scanner on Test Fixtures

A scanner flags a token-like string in a fixture. The team says it is dummy data.

Identify the evidence needed to prove the value is invalid, check commit history, and decide whether secret rotation is required. What suppression scope is narrow enough?

### Scenario F — Coverage Drop After Tool Upgrade

Coverage falls from 78% to 64% without source changes. The new tool version changed how generated code and branch coverage are calculated.

Inspect reports, include/exclude settings, and baselines. Should you immediately create tasks to add tests? How do you distinguish measurement changes from real quality changes?

### Scenario G — Overly Broad Suppression

A team suppresses a null warning package-wide to silence alerts in generated files. A month later, the scanner fails to report a new null bug in hand-written service code.

Explain why broad suppressions are dangerous, how to narrow the scope, and how to re-verify new findings after re-enabling the rule.

### Scenario H — Forgotten Accepted Risk

A dependency risk was accepted because upgrading before release was infeasible. No owner or review date was recorded, and the dependency later got used in a new endpoint.

Reassess exposure, identify who has authority to accept, define mitigations, and set expiration terms. Does adding a new usage path invalidate the prior acceptance?

For each scenario, follow the chain: **rule & finding → path/context → evidence → likelihood & impact → disposition → priority → owner/action → re-verification**.

## 22. Key Takeaways

Interpreting automated warnings is **evaluating signals with evidence and context**, not counting red lines or turning dashboards green.

- Look up Rule IDs and understand tool limitations before concluding.
- Distinguish findings from confirmed defects; true positive, false positive, not applicable, and accepted risk carry distinct meanings.
- Evaluate exposure, likelihood, impact, and verified safeguards.
- Never equate tool severity with team priority.
- Trace inputs, call paths, runtime wiring, artifacts, and data before declaring a finding irrelevant.
- Structure arguments using claim, evidence, reasoning, and decision.
- Keep suppressions narrow, justified, owned, and time-bound when granting exceptions.
- Re-scan the exact commit/artifact and confirm findings vanished because root causes were addressed.
- Use baselines to manage legacy debt without ignoring old risks activated by new paths.
- Prioritize by real risk and impact; explicitly record unknowns and next steps.

A solid triage decision lets anyone reading it later understand **what the tool detected, what the system actually does, which evidence backs the conclusion, and why the team chose that action**. That turns automated alerts into responsible quality improvements.
