# Analysis Rules Include Detection Conditions, Descriptions, and Remediation

In continuous inspection, a rule is the unit that describes a code pattern, behavior, or quality condition that a tool needs to check. Rules help turn an engineering expectation into criteria that can be applied repeatedly across commits, pull requests, and CI. When a scanner detects a piece of code matching a rule's condition, it creates a finding so developers can review it, understand the risk, and choose how to fix it.

A useful rule needs to clearly answer three questions: **What condition causes the tool to detect the issue? Why does that issue matter? What should the developer do to handle it?** If there is only a short message without stating the condition, context, and remediation guidance, recipients will struggle to verify the alert and can easily fix the wrong cause.

## 1. What is a rule and where does it operate?

An analysis rule describes a verifiable condition in code or configuration. The condition can be based on syntax, program structure, data flow, API usage, metrics, or project policy. The scanner applies the rules enabled in the quality profile that matches the language and analysis scope.

High-level flow:

~~~text
Source code and project configuration
          |
          v
Scanner identifies language, files, and structure
          |
          v
Quality profile selects enabled rules
          |
          v
Rule checks detection condition
          |
          v
Finding: location + description + evidence + severity
          |
          v
Developer verifies and remediates
          |
          v
Re-analyze on the new commit
~~~

A rule is usually tied to one or more languages, file types, or frameworks. A rule detecting exception handling in Java does not necessarily apply to JavaScript. A rule checking access permission configuration may need to understand the deployment platform's schema. The applicability scope must be clearly described to avoid assuming every rule checks every file.

A rule is not a conclusion that the program definitely has a bug in every case. It is a check based on a defined model and conditions. Developers need to examine the context, verify triggerability, and assess impact before deciding to fix, change status, or request further review.

## 2. Structure of a good rule

A rule should contain enough information for the tool to detect consistently and for readers to understand, verify, and remediate the finding.

| Component | Required content | Question answered |
| --- | --- | --- |
| Rule ID | Stable identifier, unique within the scope of the tool or rule set. | Which rule did the finding come from? |
| Rule name | Short title expressing the behavior or issue. | What issue is being discussed? |
| Purpose | Reason the rule exists and risk to reduce. | Why does the team need to check this? |
| Detection condition | Syntactic pattern, structure, data flow, or logical condition being checked. | When does the scanner create a finding? |
| Applicability scope | Supported languages, frameworks, file types, versions, or contexts. | Does the rule apply to this piece of code? |
| Description | Explanation of the issue, common causes, and possible consequences. | What can go wrong and why? |
| Evidence | Location, code snippet, code flow, parameters, or related data. | What did the scanner rely on to raise the alert? |
| Severity | Severity or priority classification according to the tool's conventions. | How serious is the potential consequence? |
| Remediation | Safe fix steps or patterns applicable in the appropriate context. | What should the developer do next? |
| References | Language documentation, API docs, standards, or internal guidelines. | Where can one learn more in depth? |
| Exceptions and limitations | Valid cases, analysis limitations, or how to handle false positives. | When is further review needed? |

Rule names and messages should be specific. For example, "Check code" does not tell the reader what to pay attention to. "Resource not closed on all exit paths" helps developers picture the problem and locate the right piece of code more easily.

A Rule ID should remain stable across versions if its meaning does not change. If the detection condition changes significantly or a rule is replaced by a different concept, the version or replacement relationship needs to be recorded so users understand the finding history.

## 3. Detection conditions: what does the scanner find?

The detection condition is the core technical part of a rule. It determines which patterns are considered worth alerting on and which scope is checked. A rule that is too broad can generate many unhelpful findings; a rule that is too narrow can miss important variants.

### 3.1. Syntax- and structure-based rules

This group of rules checks structures that can be recognized directly in code, such as:

- A specific statement or API is used.
- A variable is declared but unused.
- A conditional branch is always true or always false.
- A code block has too many nested branches.
- A resource is opened without a corresponding close operation in a recognized structure.

The advantage is fast execution and clear finding locations. The limitation is that identical syntax does not necessarily have the same meaning. A statement may be valid in one framework or context but dangerous in another.

### 3.2. Semantics- and type-based rules

Semantic rules use information about types, expressions, function calls, and program structure to understand how the code behaves. For example, a scanner can recognize a nullable value passed into a function requiring a non-null value, or detect an asynchronous result that is not awaited according to framework rules.

These rules often require compiler metadata, symbol resolution, or library models. Results can be more accurate than plain text-based rules, but depend on language analysis capabilities, build configuration, and framework version.

### 3.3. Data-flow-based rules

Data-flow rules track data from a source to a point of use. Some security rules look for untrusted data reaching a sensitive operation without appropriate validation or sanitization.

Common concepts:

- **Source:** where data enters, such as an HTTP request, message, file, or environment variable.
- **Propagation:** the steps data passes through across variables, functions, and components.
- **Sanitizer/validator:** an operation that cleanses or validates data in a specific context.
- **Sink:** where data is used in a sensitive operation, such as a query, command, file access, or browser response.

A rule needs to know what kind of sanitizer is appropriate for the sink. Escaping for HTML does not automatically protect data when placed into SQL; format validation also does not replace parameterized queries. Therefore, the detection condition must consider the usage context, not merely look for a function named "sanitize".

### 3.4. Metric- and threshold-based rules

Some rules create findings when a metric exceeds a threshold, such as function complexity higher than a limit, too many parameters, or a structure exceeding the team's maintainability conventions.

Thresholds need to fit the language, framework, and project characteristics. A value exceeding a threshold is a signal to review, not automatic proof that the code must be split up. Developers need to consider business responsibility, readability, and testability before refactoring.

### 3.5. Configuration and infrastructure rules

Rules can inspect configuration resources such as deployment manifests, CI pipelines, Dockerfiles, Infrastructure as Code, or application configuration files. For example, a rule can detect overly broad access permissions, improper TLS configuration, hardcoded secrets, or a deployment job missing a mandatory verification step.

These rules often require a schema or model specific to the format. You should not apply source-code complexity thresholds to a purely declarative file; use rules about schema, policy, permissions, and configuration values instead.

## 4. Finding descriptions must explain the issue and consequences

The description should explain:

1. What behavior was detected.
2. Why that behavior can cause bugs or increase risk.
3. What conditions cause the issue to occur.
4. The scope and limitations of the conclusion.

Avoid generic descriptions like "this is bad practice." State specific possible consequences. For example: "If the execution flow exits before closing the stream, the resource may be held and exhaust the pool under high concurrent requests."

The description must distinguish a definite bug under the rule's condition from a context-dependent risk. If the scanner only detects a security hotspot requiring review, the message must clearly state that this is a location requiring security evaluation, rather than assuming a vulnerability has been confirmed.

### Example: using input data in a query

**Rule name:** Do not directly concatenate untrusted data into a query.

**Purpose:** Reduce the risk of input data altering the query structure.

**Illustrative detection condition:**

- Data from an untrusted source is passed to a query execution operation.
- Data is concatenated into the query string or statement structure.
- No parameterization mechanism recognized by the scanner exists along the path.

**Description:** If input data can control part of the query syntax, callers can alter the statement's meaning. Consequences depend on the privileges of the data-access account and the type of operation executed.

**Evidence:** The scanner marks the input variable, propagation steps through services, and the query execution point. Reviewers need to open the full code flow and verify controls at the relevant layers.

Illustrative code example:

~~~javascript
// Risky pattern: input data is concatenated into the query.
const sql = "SELECT * FROM users WHERE email = '" + email + "'";
database.execute(sql);

// Safer pattern: use parameters according to the library's API.
database.execute(
  "SELECT * FROM users WHERE email = ?",
  [email]
);
~~~

The example only illustrates the principle. Actual parameterization syntax depends on the database library. With a framework that provides a query builder, you need to use the proper API and verify how it passes parameters down to the driver.

## 5. Remediation must be actionable and verifiable

Remediation guidance should point to actions that eliminate the root cause or reduce risk. Good guidance does not merely say "fix the code" or "follow best practices."

It can be structured as:

- **Primary action:** what to change.
- **How to implement:** appropriate API, structure, or implementation pattern.
- **What to preserve:** business behavior or contract that must be kept intact.
- **How to verify:** which tests, builds, scanners, or manual checks prove the fix works.
- **Exceptions:** valid cases that need evaluation or documentation.

Examples by issue category:

| Issue | Remediation approach | How to verify |
| --- | --- | --- |
| Untrusted data concatenated into a query | Use parameterized queries or an equivalent safe API; verify all related call paths. | Unit/integration tests with special input and re-run data-flow analysis. |
| Resource not closed | Use lifecycle management mechanisms such as try/finally, context managers, or the language's equivalent construct. | Check all exit paths and run tests for both success and error cases. |
| Potentially null value unhandled | Validate before use, explicitly represent optional state, or provide an appropriate handling branch. | Test with both present and absent values; type-check and re-analyze. |
| High-complexity function | Split responsibilities by business meaning, clarify conditions, and reduce nesting where it helps readability. | Run regression tests and re-check complexity along with readability. |
| Dependency with affected version | Upgrade the package or apply a vendor-confirmed patch; update the lockfile. | Build, test, inspect the dependency graph, and re-run the dependency scan. |
| Overly broad permission configuration | Narrow permissions under the principle of least privilege and identify the exact principal needing access. | Validate the manifest/policy and verify permissions in the appropriate environment. |

Do not give a single fix if multiple options depend on context. State the safe principle, point out common choices, and warn about fixes that might change business behavior.

## 6. Severity, issue type, and confidence

Severity describes the potential seriousness according to the tool's scale or team policy. It is not synonymous with probability of occurrence, finding certainty, or ease of exploitation.

| Concept | Question | Example |
| --- | --- | --- |
| Issue type | What kind of problem is this? | Bug, vulnerability, code smell, security hotspot. |
| Severity | If the issue occurs, how serious is the consequence by definition? | Blocker, Critical, Major, or the tool's own scale. |
| Confidence | How certain is the scanner that the rule condition truly matches? | Finding based on a full code flow or only on a syntax pattern. |
| Exploitability/reachability | Under what context can the harmful path be triggered? | Is the endpoint public; is the package actually called? |
| Priority | What should the team handle first? | Combines severity, exposure, impact, fixability, and operational requirements. |

Do not assume a single standard severity across all tools. When transferring rules between platforms, map them according to agreed definitions and policies. A rule with high severity but low confidence still requires investigation; a finding with high confidence but minor impact still needs to be handled according to appropriate priority.

## 7. How are rules organized in a quality profile?

A rule describes an individual check. A quality profile is the set of rules enabled for a language or project scope, along with applied configurations and parameters. Therefore, a rule existing in a tool's library is not necessarily run on a project.

A profile can determine:

- Which rules are enabled or disabled.
- Severity or priority levels according to the platform's configuration capabilities.
- Rule parameters, such as complexity thresholds.
- Supported language or framework versions.
- Analysis conventions specific to a team or project.

Illustrative profile example:

~~~yaml
quality_profile:
  name: backend-service
  language: java
  rules:
    - id: resource-must-be-closed
      enabled: true
      severity: major
    - id: avoid-empty-catch
      enabled: true
      severity: critical
    - id: method-complexity-limit
      enabled: true
      parameters:
        max_complexity: 12
    - id: legacy-style-rule
      enabled: false
~~~

This is a conceptual structure, not the syntax of a specific product. Rule names, parameters, and severities must follow the scanner being used.

Profiles need to be managed as engineering configurations that affect CI results. Changing a profile can cause issue counts to rise or fall even when source code does not change. Teams should review changes, record versions, and announce effective dates so reviewers understand differences between analysis runs.

Do not enable every rule just because the tool provides them. Choose rules suited to the language, risks, architecture, and alert-handling capacity. A useful profile produces actionable feedback consistent with team standards.

## 8. Workflow for reading and handling a finding

When a finding appears in a pull request, you can follow this workflow:

### Step 1: Confirm the finding belongs to the right revision

Check the project, branch, commit SHA, analysis ID, and code location. Ensure the finding was generated from the commit under review, not an outdated result.

### Step 2: Read the rule and detection condition

Open the rule ID and inspect the supported languages/scope, trigger conditions, limitations, and examples. Determine whether the scanner is alerting based on syntax structure, semantics, or data flow.

### Step 3: Inspect context and evidence

Read the surrounding code, related function calls, source/sink if applicable, and validation steps. For metric rules, check how the calculation works and the scope of the function or file being measured.

### Step 4: Assess impact

Determine the conditions for the issue to occur, affected components, business consequences, and triggerability. Distinguish confirmed findings from hotspots or alerts needing review.

### Step 5: Choose a handling action

Fix the root cause, add tests, or escalate to a specialist. If you believe it is a false positive, record evidence explaining why the rule condition does not apply. If accepting the risk, record the approver, scope, and review expiration date.

### Step 6: Re-run checks

Push the fix commit and re-run tests, the scanner, or specialized checks. Confirm the finding is resolved and the fix did not introduce regressions or new issues.

## 9. Example rule on unreleased resources

**Purpose:** detect execution paths that may hold onto a resource after completing an operation.

**Illustrative detection condition:**

- Code calls an operation to open a file, stream, or connection.
- The resource is used within an execution region.
- There is an exit path where the scanner finds no close operation or equivalent lifecycle management mechanism.

**Description:** If a resource is not released when an operation finishes or fails, the process may hold onto a file handle or connection longer than expected. When many requests occur, the system may exhaust resources or fail to accept further work.

**Risky code example:**

~~~java
InputStream input = openFile(path);
process(input);
input.close();
~~~

If `process` throws an exception, the close statement may not execute.

**Illustrative remediation pattern:**

~~~java
try (InputStream input = openFile(path)) {
    process(input);
}
~~~

With the language's resource management construct, closing is performed upon exiting the block according to runtime rules. Developers still need to check dependent resources and the behavior of the actual open/close functions.

**How to verify:** run tests for both cases where `process` succeeds and throws an exception; verify the resource is released on both branches; re-run the rule and confirm the finding disappears.

## 10. Quality of the rule set itself

Rules also need evaluation and improvement. A good rule must balance detection capability, accuracy, analysis speed, and explainability.

Teams can evaluate rules by these criteria:

- **Precision:** among generated findings, what proportion are truly issues under the defined condition.
- **Recall:** among issues within the rule's scope, what proportion are detected. Measuring recall is often hard because it requires a set of known bug samples.
- **Actionability:** do developers have enough information to verify and fix.
- **Stability:** do the same code and configuration produce consistent results.
- **Performance:** does the rule significantly increase analysis time.
- **Maintainability:** is the rule updated when APIs, languages, or frameworks change.

When a rule produces too many false positives, identify the cause before disabling the rule project-wide. You can tune parameters, narrow the scope, add framework models, or improve the detection condition. If a rule has significant security impact, weigh the consequences of disabling or ignoring it before making changes.

When a rule misses a known issue, create a minimal reproduction sample and check whether the scanner has enough information to understand the execution flow. A rule's test suite should include cases that must be detected and valid cases that should not alert. This helps avoid fixing a rule to catch one more case while creating many other false alerts.

## 11. Common mistakes when using rules

**Reading only the message without reading the rule condition:** developers may fix the symptom while missing the root cause. Review the rule's description, scope, evidence, and examples.

**Treating every finding as a confirmed bug:** some findings require context review or are security hotspots. Distinguish issue type and confidence level.

**Fixing according to an example without checking context:** a remediation pattern may not fit the framework or business contract. Choose a fix compatible with the actual API and architecture.

**Equating severity with priority:** severity does not fully reflect exposure, reachability, and system impact. Evaluate risk in context.

**Disabling rules to clean up the dashboard:** this can hide issues in subsequent commits. Re-examine detection conditions, parameters, or controlled exceptions.

**Failing to record reasons for false positives or accepted risks:** the team cannot understand old decisions when a finding reappears. Store evidence, the confirmer, and an expiration date if applicable.

**Not versioning profiles:** analysis results between two runs may differ while no one knows which rule changed. Keep profile history and announce changes.

**Giving fix instructions without verification instructions:** developers do not know which tests or scanners to run to confirm. Add specific verification steps.

## 12. Checklist for evaluating a rule

- [ ] The rule has a stable ID and a name accurately describing the issue.
- [ ] The purpose and risk to reduce are clearly explained.
- [ ] The detection condition is understandable and verifiable.
- [ ] Supported languages, frameworks, file types, and limitations are clearly stated.
- [ ] Findings include sufficient location and evidence for investigation.
- [ ] The description distinguishes confirmed issues from alerts requiring review.
- [ ] Severity and the concepts of confidence/priority are distinguished.
- [ ] Remediation has concrete actions and preserves necessary behavior.
- [ ] Verification instructions after fixing are included.
- [ ] Valid cases and limitations are documented to reduce false positives.
- [ ] The rule is enabled in an appropriate quality profile and the profile has version history.
- [ ] Rule/profile changes are reviewed and communicated to the team.

A rule is valuable when it helps detect a meaningful condition, explains the evidence, and guides developers toward a verifiable resolution. When rules are organized into appropriate quality profiles and maintained consistently, continuous inspection can provide clear feedback in every commit, pull request, and CI run.
