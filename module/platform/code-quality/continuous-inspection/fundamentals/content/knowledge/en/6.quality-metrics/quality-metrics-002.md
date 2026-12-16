# Reliability, Maintainability, and Security

Continuous Inspection enables teams to evaluate code quality directly during development. For results to be meaningful, teams need to look at quality from multiple perspectives: whether the software performs its expected behavior and limits defects; whether the source code is easy to understand and change; and whether the system reduces the risk of exploitation or data exposure.

These three perspectives are commonly called **reliability**, **maintainability**, and **security**. They are related, yet none can replace the others. Maintainable code can still contain vulnerabilities; an application with many passing tests can still be hard to change; and the absence of security alerts from a single tool does not prove the system is completely secure.

This lesson focuses on how to read and use metrics, findings, and evidence associated with these three perspectives in a continuous inspection workflow.

## 1. Understanding the Three Quality Perspectives

### Reliability

Reliability reflects the software's ability to perform its promised behavior under expected operating conditions and maintain that behavior consistently. In source code analysis, inspection tools can detect error-prone patterns such as null dereferences, unreleased resources, unsafe exception handling, or suspicious logical conditions.

Reliability also requires evidence from testing and operations. Test reports indicate whether executed scenarios pass; coverage shows which parts of the code were executed; production data reveals whether defects actually occur in use. No single source fully captures reliability on its own.

### Maintainability

Maintainability reflects how easy it is to understand, test, modify, and extend source code. Code with clear responsibilities, readable structure, minimal tangled dependencies, and appropriate tests is generally easier to maintain.

Common indicators include code smells, duplication, complexity, function/class size, coupling, and accumulated technical debt. These metrics help identify areas needing review; they do not automatically determine whether a design is good or bad. A repeated code block may be duplication to eliminate, or it may represent two syntactically similar business rules that should remain separate.

### Security

Security reflects the system's ability to resist unauthorized access, modification, disclosure, or disruption. Code analysis can detect authentication flaws, access control issues, injection vulnerabilities, improper handling of sensitive data, insecure configurations, and hard-coded secrets.

Security evaluation also encompasses dependencies, deployment configuration, infrastructure, access permissions, and dynamic testing. A source code scanner can only check what its engine and rules are capable of identifying.

## 2. Evidence and Metrics for Reliability

Reliability should be examined across source code, testing, and operational results.

| Evidence / Metric | What It Shows | Caution in Interpretation |
|---|---|---|
| Bug findings | Code patterns likely to cause incorrect behavior or failures under certain conditions | Findings must be reviewed in context; not every warning is reproducible |
| Test pass/fail | Whether executed test cases satisfy their assertions | Passing tests only prove that the run scenarios met existing assertions |
| Coverage | Which parts of code or branches were executed during test runs | High coverage does not guarantee meaningful assertions or complete scenario coverage |
| Flaky test rate | How often tests produce inconsistent results under similar conditions | Must distinguish test bugs, environment issues, and product defects |
| Escaped defects | Bugs discovered after a change reached a user or runtime environment | Depends on how the team classifies and records incidents |
| Mean time to repair (MTTR) | Average time to recover or resolve an incident as defined by the organization | Operational metric; start time, end time, and scope must be clearly defined |

### Bug Findings and Warning Triage

Static analysis tools can commonly detect patterns such as:

- Using a potentially null value without checking.
- Unreachable branches or suspicious logical conditions.
- Resources such as files, sockets, or connections not being closed properly.
- Exceptions swallowed or mishandled, masking errors.
- Using APIs with unsafe behavior in a specific context.

When receiving a warning, inspect the code location, data path, trigger conditions, and impact if the error occurs. Severity helps prioritize remediation, but the final decision should rest on likelihood and real-world consequences.

### Coverage and Test Quality

Coverage can be measured by line, statement, branch, or other criteria supported by the tool. Teams need to know the exact coverage type in use before setting goals.

For example, a pricing function may achieve high line coverage when tests only check valid inputs. Edge cases such as negative values, zero quantity, over-limit discounts, or currency rounding may remain untested.

Therefore, when coverage is low, ask which critical logic lacks tests. When coverage is high, review assertions, test data, and the tests' ability to catch faults. Avoid writing tests merely to execute lines without verifying behavior.

### Combining with Operational Evidence

Metrics such as production defect count, incident frequency, recovery time, and change failure rate reflect operational outcomes. They complement Continuous Inspection, though not all of them can be derived from a single code analysis run.

When linking operational data with inspection results, teams must agree on how incidents map to services, releases, commits, and deployed changes. Without reliable linkage, do not attribute a specific incident to a code warning merely because they occurred close in time.

## 3. Evidence and Metrics for Maintainability

Maintainability is usually reflected through multiple indicators. No single metric should serve as a proxy for overall design quality.

| Metric / Indicator | Meaning | Common Improvement Direction |
|---|---|---|
| Code smells | Code patterns that increase the cost of understanding, modifying, or extending | Clarify naming, responsibilities, control flow, and error handling |
| Duplication | Code segments with similar structure as measured by the tool | Extract shared logic when they truly share meaning and change together |
| Complexity | Control-flow or structural complexity as defined by the tool | Split functions, reduce nesting, clarify conditions and responsibilities |
| Technical debt | Estimated effort required to resolve identified maintainability issues | Prioritize debt by risk and benefit; track trends |
| Coupling | Degree to which one component depends on others | Reduce unnecessary dependencies; define clear module boundaries |
| Cohesion | Degree to which elements inside a module serve a single responsibility | Group related behavior and separate unrelated responsibilities |

### Complexity Must Be Read in Context

A function with many conditional branches can be hard to test and prone to missed cases. However, high complexity does not automatically mean the code is wrong. Analyzers may measure cyclomatic complexity, cognitive complexity, or proprietary metrics; these figures cannot be compared directly across differing definitions.

During review, determine:

- Does the function hold multiple independent responsibilities?
- Can branches be expressed more clearly with guard clauses or smaller helper functions?
- Is there critical business logic lacking dedicated unit tests?
- Does splitting the function make the main flow easier to read, or merely move complexity elsewhere?

### Duplication Is Not Just Matching Characters

Tools usually detect similar code blocks using structural or rule-based matching. Two blocks may look syntactically identical while representing two distinct business policies. Merging them into a single abstraction can cause a change in one policy to unintentionally affect the other.

Conversely, if the same rule is copied across multiple places, each change risks updating only some copies. Consider business meaning, change frequency, and reusability before deciding to eliminate duplication.

### Technical Debt and Trends

Technical debt estimates the effort required to fix known quality issues. Calculation depends on the tool, rules, and estimation model. Some platforms compute a debt ratio relative to development effort; others display effort in minutes or hours. Do not directly compare numbers from two tools with different formulas.

Tracking trends on the same project with a consistent configuration is more informative than inspecting a single point-in-time figure. If debt grows across consecutive analyses, identify which issue types are accumulating and which areas should be prioritized for refactoring.

## 4. Evidence and Metrics for Security

Security assessment typically combines multiple detection sources:

| Source | Potential Findings | Next Action |
|---|---|---|
| Static Application Security Testing (SAST) | Unsafe data flows, injection, broken access control, dangerous APIs | Inspect source/sink, data path, exploit conditions, and fix root cause |
| Dependency scanning | Libraries with disclosed vulnerabilities | Check affected versions, reachability, and safe upgrades |
| Secret scanning | Tokens, keys, or credentials potentially committed to the repository | Revoke or rotate the secret, clean history per procedure, and investigate exposure |
| Configuration scanning | Potentially insecure permissions, encryption, or service settings | Fix configuration and verify in the target deployment environment |
| Dynamic testing | Vulnerabilities manifested while the application runs in a test environment | Reproduce safely, analyze requests/responses, and remediate |

### Vulnerability vs. Security Hotspot

A **vulnerability** is a finding evaluated by the tool as a likely security flaw requiring investigation and remediation according to risk level.

A **security hotspot** is a sensitive piece of code that requires review by someone with domain/security expertise to determine whether its usage is safe in context. A hotspot is not synonymous with a confirmed vulnerability. For example, an API call capable of executing a query requires examining parameterization, input validation, and access control before drawing a conclusion.

Do not close a hotspot simply because the application passes a single test. Record the context, verification steps, and rationale for marking it safe or needing a fix.

### Assessing Risk Level

Severity is one input for prioritization, but it should be combined with:

- Exploitability within the actual architecture.
- Exposure of the component (public endpoint, internal service, batch job).
- Privileges required to exploit.
- Types of data and assets affected.
- Detection capability, blast radius limits, and mitigating controls.
- Availability of a verified patch or remediation.

If the tool provides CVE, CWE, CVSS, or advisory details, preserve the references and source version for reviewers. CVSS is a severity scoring system; the score does not replace analyzing exploitability and impact within your organization's environment.

### Exposed Secrets Must Be Handled as Incidents

If a token or credential has been committed, simply deleting the line in a subsequent commit is insufficient. The secret may still persist in Git history, logs, artifacts, or repository clones. The team must revoke or rotate the credential, assess access scope, inspect usage logs, and handle history according to incident response procedures. Rewriting history does not replace revoking the secret.

## 5. Comparing the Three Perspectives and Metric Limitations

| Perspective | Primary Question | Common Evidence | Limitations to Remember |
|---|---|---|---|
| Reliability | Is behavior correct and stable? | Bug findings, test reports, coverage, production defects | Passing tests and coverage do not prove zero defects |
| Maintainability | Is code easy to understand, change, and extend? | Code smells, duplication, complexity, technical debt, reviews | Metrics do not fully capture business meaning or design |
| Security | Do code and system reduce exploitation risk? | SAST, dependency scan, secret scan, hotspot reviews, dynamic testing | Scanners can miss flaws or report false positives; manual review and extra checks are required |

A single finding can impact multiple perspectives. For example, improper exception handling can hurt reliability; a function with too many branches harms maintainability; if one branch bypasses an access-control check, it also creates a security risk.

Teams should avoid counting the same finding multiple times as independent issues when they share a single root cause. Categorizing by perspective helps route reviews and fixes, while issue tracking should preserve links between related findings.

## 6. Using Quality Profiles and Quality Gates to Turn Metrics into Policy

Quality Profiles and Quality Gates serve different roles:

- **Quality Profile** defines which rules apply to a language or group of projects, along with each rule's parameters and severity.
- **Quality Gate** defines which conditions must be met for an analysis result to be accepted.

For example, a team might select a profile covering bug, maintainability, and security rules. A gate might require zero new critical security findings, zero new high-priority bugs, and new-code coverage meeting the project target.

Specific thresholds must be chosen based on risk, application type, and testing capability. There is no single coverage percentage, complexity score, or duplication threshold suitable for every system.

### Focusing on New Code

A legacy system may have significant accumulated issues. Requiring all legacy code to meet new standards immediately can halt feature delivery while technical debt takes time to resolve.

A practical rollout approach is:

1. Analyze the full codebase to understand the current baseline and inventory technical debt.
2. Apply the Quality Gate to new or modified code.
3. Enforce blocking conditions on new high-risk findings.
4. Schedule legacy debt reduction by area and impact.
5. Revisit rules and gates when evidence shows policies are too loose, too strict, or generating noisy alerts.

Define "new code," the reference branch, and the baseline timestamp consistently. Uncontrolled baseline changes make results difficult to compare across runs.

## 7. Example: Reviewing a Pull Request Adding an Order Lookup API

Suppose a pull request adds an endpoint to look up orders by order ID.

- **Reliability:** Unit tests verify existing orders, missing orders, and canceled states. Static analysis flags a path that could dereference a null value. The author must check the returned data and add a test for the not-found case.
- **Maintainability:** The scanner reports high complexity on the handler function because it performs authorization, database querying, response mapping, and logging in a single method. The reviewer suggests separating responsibilities so the main flow is easy to read and parts can be tested independently.
- **Security:** Static analysis flags input data reaching a query. The team checks query parameterization and verifies authorization against the order owner. If the finding is a hotspot, the reviewer documents evidence showing how data is handled safely.
- **Quality Gate:** The gate evaluates conditions on new code. If a blocking new bug or vulnerability remains, the pull request must be addressed before merging per team policy.
- **Verification:** After fixes, CI re-runs tests, generates a new coverage report, and re-analyzes the updated commit. The reviewer inspects the report and confirms all conditions pass.

This example shows that a single change may require multiple forms of evidence. Passing tests do not substitute for a security review; lowering complexity does not automatically verify proper access control.

## 8. Building an Evidence-Driven Improvement Loop

For metrics to drive real improvement, teams should follow a repeatable workflow:

1. **Collect:** Run tests, scanners, and agreed checks on the commit or pull request.
2. **Correlate:** Attach reports to the commit SHA, pipeline run, profile/gate configuration, and environment.
3. **Triage:** Classify findings under reliability, maintainability, or security; evaluate severity, confidence, and impact scope.
4. **Assign:** Designate code owners, reviewers, and rule/gate maintainers as needed.
5. **Remediate:** Fix bugs, refactor, add tests, update dependencies, or handle secrets per procedure.
6. **Verify:** Re-run checks and preserve evidence showing the issue is resolved.
7. **Track trends:** Monitor metrics and new findings over time to identify the next areas for improvement.

The diagram below illustrates how results from all three perspectives feed into a review decision:

```mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["CI: build and tests"]
    A --> C["Inspection: rules and metrics"]
    B --> D["Reliability evidence"]
    C --> E["Maintainability evidence"]
    C --> F["Security evidence"]
    D --> G["Triage and risk assessment"]
    E --> G
    F --> G
    G --> H{"Quality Gate conditions met?"}
    H -->|No| I["Fix code / tests / configuration"]
    I --> A
    H -->|Yes| J["Review and merge decision"]
    J --> K["Track quality trends"]
```

This diagram shows a general workflow. Some steps can run in parallel; additional checks may be required depending on project risk and policy.

## 9. Avoiding Metric Gaming

Metrics can be polished without improving actual quality. Common anti-patterns include:

- Raising coverage with tests that invoke functions without asserting outcomes.
- Reducing duplication by creating overly generic, hard-to-read abstractions or coupling distinct business policies.
- Lowering complexity by pushing branches into helper functions without clarifying control flow.
- Dismissing security warnings as false positives without evidence.
- Excluding files or directories from analysis just to pass the Quality Gate.
- Retrying flaky tests until they pass and ignoring the initial failure.

To prevent these behaviors, teams should evaluate metrics alongside code review, test assertions, business context, and change history. Exceptions require documented rationale, scope, an approver, and an expiration or review date.

Do not use a single composite score to rank individuals. Metrics are better suited for spotting risk areas, identifying bottlenecks, and measuring team-level improvement.

## 10. Checklist for Evaluating the Three Quality Perspectives

- [ ] Reliability rules are selected to fit the language and system risks.
- [ ] Test reports and coverage reports are generated from the same commit as the analysis run.
- [ ] Tests cover key business branches and edge cases; assertions verify actual outcomes.
- [ ] Code smells, duplication, and complexity are reviewed within design context.
- [ ] Technical debt is tracked as a trend with assigned ownership.
- [ ] Security findings are triaged; vulnerabilities are investigated and hotspots are reviewed with documented evidence.
- [ ] Dependencies, secrets, and deployment configurations are checked across the appropriate scope.
- [ ] Quality Profiles and Quality Gates are managed consistently, with documented rationale for thresholds and exceptions.
- [ ] New-code conditions are clearly defined; legacy technical debt has a dedicated remediation plan.
- [ ] After fixes, CI re-runs and results are linked to the new commit.
- [ ] Metrics are used to improve processes, not as targets replacing real quality.

## Conclusion

Reliability, maintainability, and security are three complementary perspectives in continuous code quality inspection. Bug findings, test reports, and coverage provide evidence for reliability; code smells, duplication, complexity, and technical debt support maintainability assessment; SAST, dependency scanning, secret scanning, and hotspot reviews provide security signals.

Metrics only have value when interpreted in context, linked to the exact commit, and followed by accountable action. Combining Quality Profiles, Quality Gates, testing, and reviews helps teams surface risks early, protect new code quality, and improve systems based on evidence.
