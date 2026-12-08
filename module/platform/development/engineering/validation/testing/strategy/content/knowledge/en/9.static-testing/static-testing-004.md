# Distinguishing Convention Checks, Defect Indicators, and Architectural Issues

Within the `VALIDATION_TESTING_STRATEGY` module, static testing helps uncover issues by examining requirements, designs, source code, configurations, and development artifacts without executing the software. Static check results can vary widely: some merely reflect code not following team conventions; some serve as indicators of a potential defect; others point to weaknesses in system-wide structure or organization.

Distinguishing these three categories helps teams interpret findings accurately, assign the right owners, and avoid turning every tool warning into a product defect. **Convention checks** focus on consistency and readability. **Defect indicators** focus on execution paths, data, or conditions that could cause incorrect behavior. **Architectural issues** focus on structure, boundaries, dependencies, and broad-scope quality attributes.

Warnings can appear in the very same source file yet require different handling depending on their nature. For instance, an overly long class may be a maintainability concern; a variable that could be null before a method call is a defect indicator; a service depending directly on multiple internal layers of another service may reflect an architectural issue. This lesson explains how to classify, verify, prioritize, and handle such findings in static testing.

## 1. Static Testing and the Scope of Finding Types

### 1.1. What is static testing?

Static testing is the activity of evaluating software artifacts without executing the program under test. Artifacts can include:

- Requirements, acceptance criteria, and specifications.
- Business models, architecture diagrams, and designs.
- Source code, scripts, queries, and configurations.
- API definitions, schemas, and integration contracts.
- Deployment guides, operational runbooks, and user documentation.

Common methods include document reviews, walkthroughs, inspections, code reviews, automated static analysis, dependency rule checks, and architecture reviews.

Static testing can detect issues before running the program, when fix costs are usually lower and root-cause information is still easy to trace. However, it does not directly observe behavior in a runtime environment. An alert must be interpreted in context; a clean analysis result also does not prove software is defect-free.

### 1.2. Three finding categories

**Convention checks** verify that artifacts conform to agreed rules on writing, organization, or documentation. Examples: code formatting, naming conventions, import ordering, folder structure, documentation style, and lint rules.

**Defect indicators** are characteristics in an artifact suggesting the potential presence of functional defects, data errors, security flaws, resource-handling bugs, or unsafe behavior. Examples: missing null checks, unparameterized queries, unclosed resources, conditional branches missing critical cases, or swallowed exceptions.

**Architectural issues** are weaknesses in overall structure or relationships between components that can increase change risk, cascading failures, testing difficulty, scalability limits, or operational difficulty. Examples: circular dependencies between modules, UI layers directly accessing another module's database, services sharing global state, or unclear security boundaries.

### 1.3. Comparing by objective and evidence

| Aspect | Convention checks | Defect indicators | Architectural issues |
|---|---|---|---|
| Objective | Maintain consistency and readability | Detect incorrect behavior or defect-prone conditions | Evaluate structure and relationships among components |
| Common scope | Line of code, file, document, or team rule | Expression, data path, function, processing flow | Module, service, system, or multiple teams |
| Basis | Conventions, style guides, lint rules | Language semantics, control flow, data flow, requirements, and security | Architectural principles, domain boundaries, dependencies, and quality attributes |
| Typical results | Formatting, naming, or structural violations | Nullable dereference, invalid access, resource leak, authentication flaw | Circular dependencies, tight coupling, broken boundaries |
| Verification method | Cross-check against agreed rules | Analyze trigger conditions and consequences; add tests if needed | Review design, dependency graphs, data flows, and cross-component impact |
| Suitable owner | Code author, dev team, convention maintainer | Developer, QA, security, or relevant domain specialist | Tech lead, architect, module owner, and dependent teams |
| Remediation | Format, rename, standardize, or update rule | Fix logic, add checks, handle errors, and verify with tests | Adjust boundaries, dependencies, interfaces, or split responsibilities |

This classification is based on primary intent. A finding can span multiple categories. For instance, an architectural rule might be automated as a convention check; an architectural violation can also create a defect indicator. When reporting, state the primary category and related impacts.

## 2. Convention Checks: Ensuring Consistency

### 2.1. What are conventions?

Conventions are rules agreed upon by a team or organization so artifacts have a presentation and structure that are easy to understand, review, and maintain. Conventions can come from language standards, internal guidelines, project requirements, or automated tools.

Examples:

- Class names use PascalCase; variables and methods follow agreed naming rules.
- Code is formatted using a shared formatter.
- Unused imports are removed.
- Constants, configurations, and documents follow defined structures.
- Public methods have required documentation or annotations.
- Passwords or secret keys are never committed into the repository.
- Each module places code in its designated directory layout.

Conventions reduce style debates during code review and let readers focus on logic. However, a convention violation does not automatically equal a functional defect.

### 2.2. Commonly checked convention types

| Category | Examples | Tool or check method |
|---|---|---|
| Formatting | Indentation, braces, line breaks, whitespace | Formatter |
| Naming | Class, variable, constant, package names | Linter or custom rules |
| Code structure | File size, member ordering, imports | Linter, structure checks |
| Documentation | README, API docs, mandatory comments | Review or automated checks |
| Language rules | Deprecated syntax, APIs marked deprecated | Compiler and static analyzer |
| Repository rules | Required files, config locations, metadata | Check scripts or CI |
| Team rules | Logging conventions, TODO handling, review conventions | Checklists and code review |

Some rules carry deeper quality significance. For example, banning hard-coded secrets is both a security convention and a preventive control against severe defects. Therefore, do not look only at the rule name; understand its purpose and the consequences of violating it.

### 2.3. Examples of convention violations

Suppose a team requires variable names in Java to use lowerCamelCase:

```java
int TotalAmount = 0;
int totalAmount = 0;
```

If the naming rule is solely for consistency, the first line is a convention violation. The variable name itself does not prove the calculation is wrong. A formatter or linter can detect it and suggest an automated fix.

Another example is an unused import:

```java
import java.util.List;
import java.util.Map;

class OrderSummary {
    private List<String> itemNames;
}
```

The unused `Map` import is a code-cleanliness issue. It is usually low severity and can be removed by tooling. However, if an import rule reflects module boundaries or prevents invalid layer dependencies, violating it may require classification as an architectural issue.

### 2.4. When should a convention violation be escalated?

An apparently stylistic rule may protect a vital attribute. For example:

- A rule banning logging access tokens protects authentication data.
- A rule mandating parameterized queries prevents SQL injection.
- A rule against catching and ignoring exceptions prevents hiding failures.
- A rule against calling another module's internals directly protects architectural boundaries.

Examine the purpose of the rule, its scope of impact, and consequences if broken. If a violation could create an exploit path, cause data loss, or break contracts, handle it according to the corresponding risk level rather than treating it as a routine formatting error.

## 3. Defect Indicators: Identifying Potential Misbehavior

### 3.1. A defect indicator is not always a confirmed defect

A defect indicator is initial evidence that a piece of code or configuration might lead to unwanted behavior. Static analysis tools typically detect suspicious patterns using rules, data flows, or semantic models. Reviewers must verify:

- Can the code path be executed under real conditions?
- Can data hold values that trigger the error?
- Are there checks or safeguards elsewhere?
- Does the behavior violate requirements, business rules, or security properties?
- What is the consequence, and how can it be observed?

An alert can be a false positive if the trigger condition cannot occur or the tool misses external safeguards. Conversely, the absence of warnings does not mean no defects exist; static analysis can miss issues tied to environment, configuration, timing, or business logic.

### 3.2. Common indicators

| Indicator | Risk | Verification questions |
|---|---|---|
| Potential null dereference | NullPointerException or aborted flow | Can the value be null across all call paths? Is there a prior check? |
| Catching and ignoring exceptions | Hidden failures, inconsistent state | Does the caller know the operation failed? Is there logging or recovery? |
| Unclosed resources | File handle, connection, or memory leak | Is the resource closed along error branches as well? |
| String-concatenated queries from input | SQL injection or broken queries | Is input parameterized and validated? |
| Semantically wrong string or number comparison | Wrong logic branch executed | Are data types, locale, and comparison rules appropriate? |
| Unreachable conditions or unhandled branches | Missing logic or dead code | Are any valid states left uncovered? |
| Using data after state mutation | Race condition or stale data | Are concurrency, callbacks, or transactions involved? |
| Logging sensitive data | Information leakage | Do logs contain unnecessary tokens, passwords, or personal data? |
| Authorization check in UI but missing in API | Unauthorized access | Can users call the endpoint directly? |
| Unsafe default values | Misconfiguration or unintended access | Is behavior when configuration is missing safe and policy-compliant? |

### 3.3. Example: accessing a potentially null object

```java
public String getCustomerName(Order order) {
    return order.getCustomer().getName();
}
```

If `order` or `order.getCustomer()` can be null, the call may fail at runtime. Static analysis can flag this unprotected access path.

Check the method contract: is `order` always valid? Can an order exist without an attached customer? Can legacy data or guest orders produce this state? If null is a valid state, the code must handle it explicitly. If null is forbidden by an invariant, identify where that invariant is enforced and the evidence for it.

### 3.4. Example: catching an exception but ignoring it

```java
try {
    paymentService.capture(order);
} catch (PaymentException ignored) {
    // no action
}
markOrderAsPaid(order);
```

This is a far more serious defect indicator than a formatting violation. If capturing payment fails yet the order is still marked paid, business state becomes inconsistent. Check `capture`'s contract, exception types, whether the transaction might already be processed externally, and reconciliation rules.

Do not fix this mechanically by merely adding logging. Determine the right behavior when payment outcome is unclear: keep a pending state, re-query the transaction, retry safely, or route to manual reconciliation.

### 3.5. Example: unparameterized input data

```java
String sql = "SELECT * FROM account WHERE email = '" + email + "'";
```

If `email` is influenced by user input, direct string concatenation can create an SQL injection vulnerability. This is a security indicator that must be verified along the data flow from input source to query execution point.

A common remediation is using a prepared statement:

```java
String sql = "SELECT * FROM account WHERE email = ?";
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, email);
```

Parameterized code reduces injection risk for this value. Full confirmation still requires checking how queries are built elsewhere, database privileges, and appropriate security testing.

### 3.6. Verifying an indicator before concluding

A sound verification workflow:

1. Read the warning, rule ID, location, and tool confidence level.
2. Inspect surrounding code context and related callers.
3. Trace the data source, conditions, and path to the risky sink.
4. Check safeguards or verified invariants.
5. Identify consequences and violated requirements.
6. If needed, design dynamic or security tests to confirm behavior.
7. Record the conclusion: confirmed defect, valid alert requiring other controls, justified false positive, or insufficient info.

Do not dismiss an alert simply because it was not reproduced in a single run. A rare or data-dependent failure path may be hard to reproduce yet remain a real risk.

## 4. Architectural Issues: Identifying Structural Risks

### 4.1. What is software architecture?

Architecture describes the system's primary structure, component responsibilities, interactions, data boundaries, and decisions with long-term quality impact. Architectural issues rarely reside on a single line of code; instead, they appear across multiple components or in how the system evolves over time.

An architectural issue may not break the program today. However, it can make future changes dangerous, testing harder, outages wider, or prevent the system from meeting performance, security, and scalability requirements.

### 4.2. Common forms of architectural issues

| Issue pattern | Manifestation | Long-term risk |
|---|---|---|
| Circular dependencies | Module A calls B, and B depends back on A | Hard to deploy, test, and modify independently |
| Tight coupling | One module knows too many internal details of another | Small changes ripple across many components |
| Blurred responsibility boundaries | Multiple services enforce the same rule or share data ownership | Inconsistent results, unclear ownership |
| Layering violations | UI accesses database or internal logic of another module directly | Hard to replace, govern, and maintain |
| Cross-cutting infrastructure coupling | Business logic tightly bound to framework or vendor | Hard to migrate, test, and isolate |
| Uncontrolled shared state | Multiple components write to the same state | Race conditions, data divergence |
| Weak security boundaries | Services trust data or permissions sent by others without verification | Privilege escalation and unauthorized access |
| Cascading error handling | One failing service stalls or exhausts resources across others | Widespread outages, hard recovery |
| Lack of observability | Missing correlation IDs, logs, or appropriate metrics | Hard to detect and diagnose incidents |
| Improper scaling | Components hold local state or depend on single-point resources | Hard to scale under load and reduced availability |

### 4.3. Example: violating module boundaries

Suppose the `Order` module needs pricing information from the `Pricing` module. One design calls Pricing's public interface. Another directly accesses Pricing's database tables or internal classes.

```text
Design with clear boundaries:

Order Service
     |
     v
Pricing API
     |
     v
Pricing data


Internal dependency approach:

Order Service
     |
     v
Pricing internal repository
     |
     v
Pricing database
```

The second approach may work short-term yet couples Order to Pricing's implementation details. When Pricing changes its schema or calculation logic, Order can break even though the business contract did not change.

This is an architectural issue because it involves ownership and module boundaries. It can simultaneously create a defect indicator if direct access bypasses pricing, tax, or permission checks.

### 4.4. Distinguishing architectural issues from local code issues

A long method is not necessarily an architectural issue. It may be a readability issue or an indicator of complex logic needing review. Conversely, a single import line can violate module boundaries and reflect an architectural issue.

To distinguish them, ask:

- Does the finding affect responsibilities or boundaries between components?
- Does it create dependencies that are hard to change or test independently?
- Does it affect multiple flows or multiple teams?
- Does it degrade system-level quality attributes?
- Can it be fixed locally without changing the design?

If the issue lies in how one component is organized internally and can be fixed within that scope, it may be a local code issue. If it stems from relationships between components or long-term structural decisions, it must be examined at the architectural level.

## 5. Detection and Verification Methods

No single tool detects all conventions, defect indicators, and architectural issues completely. Automated tools must be combined with human review.

### 5.1. Convention checks

Suitable tools:

- Formatters to standardize presentation.
- Linters to catch code rule violations.
- Compilers or type checkers to catch invalid syntax and types.
- Repository structure checks to confirm required paths and files.
- Hooks or CI pipelines to prevent repeat violations.

Rules should be agreed upon, documented, and applied consistently. For rules that can be safely auto-fixed, use formatters or quick fixes. Avoid creating too many arbitrary rules that make the team focus on form over real quality.

### 5.2. Defect indicator analysis

Static analysis tools can check:

- Control flows and data paths.
- Potentially null or uninitialized values.
- Unreleased resources.
- Dead code and unreachable branches.
- Dangerous or deprecated APIs.
- Security vulnerabilities matching known patterns.
- Complexity and error-prone structures.

Some tools analyze data flow from untrusted sources to sensitive sinks, such as user input reaching SQL queries or system commands. Results require triage because accuracy depends on models, configuration, and the tool's understanding of frameworks.

### 5.3. Architecture checks

Common approaches:

- Reviewing component diagrams, data flows, and deployment boundaries.
- Analyzing dependency graphs across packages, modules, or services.
- Checking layering rules and dependency directions.
- Detecting cycles in module graphs.
- Reviewing API contracts and data ownership.
- Evaluating Architecture Decision Records (ADRs).
- Using architecture fitness functions to check structural rules repeatedly in CI.

For example, a rule may require that UI modules never depend directly on data-module repositories. An automated architecture check can flag violating imports. However, tools cannot decide whether that boundary aligns with the business model; design review and architecture owners are required.

### 5.4. Role of manual review

Manual review is especially important when evaluating:

- Whether requirements and acceptance criteria contradict each other.
- Whether component names and responsibilities accurately reflect the business domain.
- Whether an alert is valid in a specific context.
- Whether the design properly handles errors, recovery, and rare cases.
- Whether module boundaries match data and change ownership.
- Whether architectural trade-offs are documented and accepted.

Automated tools excel at applying repeatable rules and scanning large numbers of artifacts. Humans excel at understanding goals, context, and trade-offs. Both approaches must complement each other.

## 6. Classifying and Prioritizing Findings

A long list of alerts does not equal a clear understanding of risk. Each finding must be triaged by nature, confidence, consequence, and scope.

### 6.1. Minimum information to record

Each finding should include:

- ID or alert code.
- Primary type: convention, defect indicator, or architecture.
- Source: tool, review, document, or rule.
- Location and impacted scope.
- Description of the violated condition or rule.
- Confidence level of the finding.
- Consequence if left unresolved.
- Proposed verification or remediation.
- Owner and handling status.

Do not write only "lint fail" or "architecture warning." State the rule, rationale, and what could go wrong if left unaddressed.

### 6.2. Evaluating severity and confidence

Two dimensions must be kept separate:

- **Severity:** the consequence if the finding is true.
- **Confidence:** certainty that the finding reflects a real issue in the current context.

For instance, an alert may carry severe consequences yet low confidence because the tool did not recognize a safeguard. Prioritize rapid verification rather than automatically treating it as a confirmed defect. A formatting violation with high confidence yet low consequence can be auto-fixed in the pipeline.

A qualitative matrix can be used:

| Confidence | Low consequence | High consequence |
|---|---|---|
| High | Fix via normal workflow or automatically | Prioritize remediation and verify evidence |
| Medium | Address during code cleanup or review | Verify early, evaluate controls |
| Low | Log, tune rule, or close with rationale | Escalate to specialist for verification; do not ignore solely due to uncertainty |

### 6.3. Distinguishing false positive, accepted risk, and defect

- **False positive:** the alert does not reflect an issue in the specific context; record rationale to close or tune the rule.
- **Confirmed defect:** there is evidence that behavior or structure violates requirements, rules, or quality attributes.
- **Accepted risk:** an issue or risk is identified, yet authorized personnel accept it temporarily or within a defined scope, with rationale and review conditions.
- **Needs investigation:** insufficient evidence to conclude; assign an owner and verification milestone.

Do not use false positive status to avoid fixing a hard-to-resolve alert. If a finding is real yet accepted, record it as an accepted risk with an approver.

### 6.4. Example of triaging a set of results

| Finding | Primary classification | Initial assessment | Action |
|---|---|---|---|
| Variable violates lowerCamelCase rule | Convention | High confidence, low impact if purely stylistic | Fix or auto-format |
| Potential method call on null value | Defect indicator | Need to check data path and conditions | Verify nullability, add handling and tests |
| Query directly concatenates user input | Security defect indicator | Potentially severe; need to confirm data source and sink | Prioritize security review and testing |
| Module A imports internal repository of Module B | Architecture | Violates agreed boundary | Review contract and dependency direction |
| A method has many conditional branches | Indicator needing review | May simply be complex logic; insufficient to conclude defect | Review requirements, branches, and testability |
| A package lacks a README per convention | Convention | Impact depends on documentation requirements | Add documentation or update rule if unnecessary |

## 7. Connecting Static Findings with Dynamic Testing

Static testing and dynamic testing provide different types of evidence. Static findings can point out risky code paths not yet exercised by current tests. Dynamic testing can confirm behavior under specific runtime conditions yet cannot cover all paths.

### 7.1. When is additional dynamic testing needed?

Add tests when needing to confirm:

- Whether trigger conditions for an alert can occur with valid data.
- Whether incorrect behavior is reproducible at runtime.
- Whether a fix properly handles the error case without causing regressions.
- Whether a security risk is exploitable under real configurations.
- Whether an architectural issue causes measurable impacts on performance, availability, or recovery.

Not every convention violation needs dynamic testing. Renaming variables or standardizing formatting usually only needs diff confirmation and basic checks. Changes to exception handling, permissions, or dependencies require appropriate tests.

### 7.2. Example combining static and dynamic testing

Suppose static analysis flags a payment-handling branch that catches `PaymentException` without updating order status.

- Static analysis points out the code path that can skip handling when payment fails.
- Requirements review clarifies the order must be pending or failed depending on reconciliation results.
- Integration tests simulate errors from the payment gateway.
- E2E tests confirm customers do not receive false payment-success notifications.
- Data checks confirm no paid orders exist when the transaction has not succeeded.

Evidence from these activities confirms the defect, verifies the fix, and assesses impact on the journey.

### 7.3. Do not replace architectural review with dynamic testing

A system can pass all current functional tests yet still suffer from circular dependencies, unclear data ownership, or very high change costs. These issues must be evaluated structurally, combining automated dependency checks with architectural review.

Conversely, a sound architectural design does not prove every method's logic is bug-free. Maintain both types of evidence.

## 8. Integrating Static Checks into the Development Workflow

### 8.1. Checking early and often

Run fast checks on developer machines or pre-commit when appropriate, then run fuller suites in CI. This gives authors feedback close to when defects are introduced.

Example overview pipeline:

```mermaid
flowchart TD
    A[Code and document changes] --> B[Formatter and convention checks]
    B --> C[Compiler and static analysis]
    C --> D[Architecture dependency rule checks]
    D --> E[Code review and triage]
    E --> F{Does finding carry risk?}
    F -- Yes --> G[Verify, fix, or log risk acceptance]
    G --> H[Appropriate dynamic testing]
    F -- No --> H
    H --> I[Evaluate evidence and complete]
```

Actual order can vary by runtime and tools. Cheap, fast checks should run early; deep analysis and reviews follow. Critical findings need clear handling rules before merge or release.

### 8.2. Managing baselines

In legacy systems, many alerts may exist before adopting tools. Turning on a new rule and demanding everything be fixed immediately can overwhelm the team.

A baseline is a set of known results at a point in time allowing the team to distinguish old alerts from new ones. You should:

- Record tool version and rule configuration.
- Store traceable baseline state.
- Prioritize preventing new critical violations.
- Gradually address old alerts based on risk and planning.
- Re-review the baseline when rules or architecture change.

A baseline is not a permanent exemption list. Every exception needs a rationale, owner, and review deadline if risk remains significant.

### 8.3. Configuring appropriate rules

An overly broad rule set generates noisy warnings; a weak rule set misses issues. You should:

- Choose rules relevant to the language, framework, and product risks.
- Distinguish mandatory rules from recommended rules.
- Align on severity levels.
- Check false positives and exclusion conditions.
- Review rules when technology changes or new incidents occur.
- Document reasons for exceptions and avoid disabling rules broadly for a single special case.

### 8.4. Measuring effectiveness instead of just counting alerts

Useful metrics can include:

- New findings by category and severity.
- Rate of alerts confirmed as defects.
- Time from detection to verification and remediation.
- Number of critical defects escaping static checks.
- Number of exceptions or disabled rules.
- Percentage of modules complying with architectural rules.
- Trends in circular dependencies or boundary violations.
- Reduction in recurring defects after adding rules.

Do not make a low alert count the sole goal. A team could lower alert counts by disabling rules, weakening detection capability. Metrics must reflect quality and risk control.

## 9. Process for Handling a Static Finding

A consistent process ensures findings are handled through to completion:

1. **Intake:** record rule, location, description, tool, and version.
2. **Classification:** identify convention, defect indicator, or architectural issue.
3. **Triage:** assess confidence, consequence, scope, and priority.
4. **Verification:** read context, check requirements, dependencies, and safeguards.
5. **Decision:** fix, tune rule, record justified false positive, accept risk, or escalate.
6. **Remediation:** update code, configuration, docs, or design per decision.
7. **Re-check:** re-run relevant rules and dynamic tests if needed.
8. **Closure:** store evidence, verifier, and final status.

An architectural finding may require a design decision and long-term improvement plan rather than an immediate fix in the same pull request. In that case, document the current risk, interim mitigations, and follow-up work with an owner.

## 10. Common Mistakes

1. **Treating every alert as a defect:** failing to distinguish style violations from misbehavior risks.
2. **Treating tool alerts as final conclusions:** failing to verify context and trigger conditions.
3. **Ignoring alerts because not yet reproduced:** forgetting some error paths depend on rare data or timing.
4. **Focusing only on lines of code:** overlooking dependencies, boundaries, and system-level consequences.
5. **Confusing complexity with architectural error:** one long method is insufficient to prove system-wide structural flaws.
6. **Disabling rules to reduce noise:** losing detection capability without solving root causes.
7. **Lacking baselines and exception management:** failing to separate new issues from legacy technical debt.
8. **Running checks only before release:** late detection raises fix costs and obscures origins.
9. **Not combining static and dynamic evidence:** drawing conclusions beyond what each method can prove.
10. **Counting alerts instead of managing risk:** creating incentives to close alerts quickly rather than verify accurately.

## 11. Static Testing Finding Classification Checklist

- [ ] Identified artifact, version, and finding source.
- [ ] Classified primary intent as convention, defect indicator, or architectural issue.
- [ ] Considered whether the rule protects critical quality or security attributes.
- [ ] For defect indicators, checked trigger conditions, data flow, and safeguards.
- [ ] For architectural issues, evaluated boundaries, dependencies, and cross-component impact.
- [ ] Separated severity from confidence.
- [ ] Identified false positive, confirmed defect, accepted risk, or item needing investigation.
- [ ] Selected an owner matching the scope of the finding.
- [ ] Determined whether additional dynamic testing or specialized review is needed.
- [ ] Saved evidence, handling rationale, and exception decisions.
- [ ] Re-checked after remediation and updated the baseline if needed.
- [ ] Tracked trends to prevent similar issues from recurring.

Convention checks keep artifacts consistent and easy to work with; defect indicators help spot paths that can lead to misbehavior; architectural analysis helps uncover risks in structure and component relationships. When teams clearly distinguish these three groups and verify evidence within the right scope, static testing supports more accurate quality decisions and reduces future defect-fixing costs.
