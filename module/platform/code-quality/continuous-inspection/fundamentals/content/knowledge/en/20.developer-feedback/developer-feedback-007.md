# Linking to Rules, Examples, and Remediation Guidance

Continuous inspection only helps improve code quality when developers understand what a finding means and know what step to take next. A warning containing only a rule name, severity, and line number is usually insufficient for action. Recipients also need to understand why the rule exists, what risk is being controlled, which examples illustrate compliant/non-compliant code, and how to fix it in the context of the codebase.

Developer feedback should directly connect a finding to **the rule, rationale, examples, and actionable remediation guidance**. Links must open the exact relevant content, preserve the rule version that generated the finding, and direct the reader to explanations matching the language or framework in use. Good feedback helps developers resolve issues right in the IDE or PR while also helping reviewers understand why a change is requested.

## 1. What Questions Must a Useful Finding Answer?

When receiving a warning, developers usually need answers to the following questions:

1. **What was detected?** Finding name, rule ID, file/line location, and relevant code snippet.
2. **Why is this a problem?** Incorrect behavior, risk, maintenance cost, or design principle the rule protects.
3. **When does the rule apply?** Scope, conditions, valid exceptions, and detector limitations.
4. **What does compliant code look like?** Before/after examples or recommended implementation patterns.
5. **How to fix it in current code?** Concrete steps, notes on side effects, tests, and compatibility.
6. **Where to read more?** Links to rule documentation, full examples, framework guides, and the false-positive/exception workflow.

A good notification does not have to contain the entire documentation. It needs to summarize enough for the reader to understand the issue and provide a direct link to detailed content. Avoid forcing developers to search manually using a generic rule name or a long documentation page without anchors.

## 2. Distinguishing Rules, Findings, Examples, and Remediation Guidance

These components are related but serve different purposes:

| Component | Question Answered | Required Content |
|---|---|---|
| Rule | Which standard is being checked? | Stable rule ID, name, scope, detection conditions, rationale, and default severity |
| Finding | Where does the issue appear in this analysis run? | Rule ID, file, line, code snippet, status, commit, and detector evidence |
| Example | What do non-compliant and compliant code patterns look like? | Minimal example, outcome/explanation, and applicability context |
| Remediation guidance | How should the developer fix it? | Steps, options, side-effect warnings, tests to run, and verification criteria |
| Reference | Where to learn more deeply? | Official documentation, API/framework docs, ADRs, or relevant internal guides |

A rule describes a standard applicable in many places. A finding is a single application of a rule to a specific location. An example illustrates compliance or violation. Remediation guidance provides practical handling steps. Do not use a single description paragraph to replace all of these parts.

## 3. Information Fields That Should Be in Developer Feedback

A finding can be presented with the following structure:

| Field | Purpose | Example |
|---|---|---|
| Rule ID | Stable identifier for lookup | `JAVA-ERR-004` |
| Title | Summarizes the issue in actionable language | Do not ignore errors when reading payment data |
| Severity / type | Indicates severity and issue category | Major / Reliability |
| Location | Takes the reader to the exact position | `PaymentReader.java:84` |
| Evidence | Shows what the detector identified | Error result is caught but left unhandled |
| Rationale | Explains the risk | Transaction may continue with invalid data |
| Expected behavior | Describes behavior to guarantee | Error must be propagated or converted into a clear business result |
| Fix guidance | Fix steps | Handle error, preserve context, and add tests for failure branches |
| Rule link | Opens specific rule documentation | Rule page with exact version and anchor |
| Example link | Opens corresponding example | Java exception-handling example |
| Test guidance | Verification suggestions | Tests for success, timeout, and provider error |
| Status / owner | Tracks progress | Open, confirmed, fixed, accepted; finding owner if available |

Not every tool supports all fields. If a detector does not provide sufficiently precise evidence or location, the interface should state the limitation clearly rather than generating content as if it were a certain conclusion.

### Example Finding Data Structure

```yaml
finding:
  key: "PAYMENT-PR-184:JAVA-ERR-004:PaymentReader.java:84"
  rule:
    id: "JAVA-ERR-004"
    version: 3
    title: "Do not ignore errors when reading payment data"
    severity: major
  location:
    file: "src/main/java/com/example/PaymentReader.java"
    start_line: 84
    end_line: 87
  message: "Error result from provider is unhandled."
  rationale: "Caller flow may continue with an undetermined payment state."
  links:
    rule: "rules/java/JAVA-ERR-004#rationale"
    example: "rules/java/JAVA-ERR-004#examples"
    remediation: "rules/java/JAVA-ERR-004#remediation"
  evidence:
    commit: "<commit-sha>"
    analyzer: "<analyzer-version>"
```

This is an illustrative schema, not a standard scanner format. Links in the example are hypothetical relative documentation paths. In a real system, replace them with URLs or deep links managed by the project's documentation portal.

## 4. Writing Rule Descriptions in the Implementer's Language

Rule descriptions must be clear, concise, and tied to observable behavior. A useful description typically has four parts:

- **Requirement:** what should or should not be done.
- **Reason:** what risk or cost is reduced.
- **Applicability conditions:** what cases the rule detects and what limitations to know.
- **Next action:** what to fix, verify, or which example to consult.

Avoid descriptions that merely repeat the rule name, such as "Code smell detected" or "Complexity too high". Recipients need to know where complexity lies, why it is hard to maintain, and which responsibilities or branches to consider splitting.

### Examples of Weak and Better Descriptions

**Weak description:**

> Avoid empty catch blocks.

This description states what is prohibited without explaining consequences or how to handle it.

**Better description:**

> Do not leave a `catch` block ignoring exceptions. If an error is swallowed, the calling flow may proceed as if the operation succeeded, losing information needed for retries or investigation. Handle the error where a decision can be made, add context, and propagate the error if the caller should take responsibility. See the controlled error-handling example and failure-branch tests.

The better description helps developers understand why a fix is needed and avoids superficial fixes like adding a log statement and continuing with an invalid state.

## 5. Linking Directly to the Rule and Exact Version

A useful link must open the exact rule applied in that analysis run. This matters because rules can change across analyzer versions, quality profiles, or project configurations.

### Principles for Rule Links

- Use a stable rule ID as the primary identifier; display names can be edited later.
- Link to the detail page of the exact rule, not just the tool's homepage.
- If the rule has multiple sections, use anchors to rationale, examples, remediation, or parameters.
- Store the rule/analyzer version or documentation release corresponding to the finding.
- If URLs change, use redirects or canonical mapping so old links keep working.
- If documentation is internal-only, check access permissions and show how to request access when a reader cannot open it.
- Avoid linking to generic search results, since results can change and send readers to unrelated docs.

Example URL structure that can be used:

```text
https://quality-docs.example/rules/JAVA-ERR-004
https://quality-docs.example/rules/JAVA-ERR-004#examples
https://quality-docs.example/rules/JAVA-ERR-004#remediation
```

The `example` domain only illustrates structure. Use your organization's real documentation domain or the URL provided by the analyzer; do not fabricate URLs in real findings.

### When a Rule Changes

If a rule is modified in logic, severity, or detection conditions, documentation should state the version and effective date. Historical findings should be able to open the documentation matching the rule that ran, or at minimum note that the rule changed and link to the current version. Never let an old finding silently point to new guidance with different content without notice.

## 6. Providing Applicable Before/After Examples

Examples help developers translate descriptions into action. Examples should be short, contextual, explained, and free of excessive unrelated details.

A useful set of examples might include:

1. **Non-compliant example:** code violating the rule with comments pinpointing the problematic spot.
2. **Compliant example:** recommended fix.
3. **Why it matters:** explains the behavior or risk being changed.
4. **When not to apply:** valid exceptions or rule limitations.
5. **Test:** how to verify behavior after fixing.

### Example: Exception Handling in Java

Problematic code:

```java
public Payment loadPayment(String id) {
    try {
        return repository.findById(id);
    } catch (RepositoryException ignored) {
        return null;
    }
}
```

The issue is that a data-access error is turned into `null`, making it hard for callers to distinguish payment-not-found from repository failure. Callers might continue processing an undefined state.

One possible fix:

```java
public Payment loadPayment(String id) {
    try {
        return repository.findById(id);
    } catch (RepositoryException ex) {
        throw new PaymentLookupException(
            "Unable to load payment " + id,
            ex
        );
    }
}
```

This example preserves the root cause and provides a contextual exception. In a specific application, options could be returning a result type, bounded retries, or translating the error into an appropriate response. The key is clearly distinguishing "not found" from "unreadable due to error". Not every exception should be thrown up to the same layer; handle it where sufficient context and responsibility exist.

### Pairing Examples with Tests

After fixing, tests should confirm:

- When the repository returns a valid payment, the method returns the exact payment.
- When the payment is not found, behavior per contract remains clear.
- When the repository encounters an error, the error is not silently turned into a "no data" result.
- The root cause remains traceable if the exception is wrapped.

Example links should open directly to the corresponding code and test sections, without forcing readers to scroll through a long tutorial to find them.

## 7. Remediation Guidance Must Provide Concrete Steps

A remediation guide should not merely say "refactor this method" or "increase coverage". It needs to show how to start, how to choose a solution, and how to verify the result.

A good structure:

1. **Confirm finding:** inspect location, rule, code snippet, and detection condition.
2. **Understand context:** inspect callers, contracts, side effects, and related tests.
3. **Choose fix approach:** offer one or more valid options and explain trade-offs.
4. **Implement change:** describe small steps, avoiding broad out-of-scope edits.
5. **Add tests:** specify branches, boundary cases, or behaviors to protect.
6. **Verify:** run tests, lint/scanner, and verify whether the finding is confirmed fixed.
7. **Read more:** link to relevant framework docs, APIs, or architecture decisions.

### Guidance Must Fit the Finding Type

| Finding Type | Content Guidance Should Include | Post-Fix Evidence |
|---|---|---|
| Bug / reliability | Reproduction condition, root cause, correct behavior, regression test | Test failing before fix and passing after fix; finding confirmed fixed |
| Security | Data flow, trust boundaries, appropriate validation/encoding/authorization | Negative/positive tests, security scan, or specialist review |
| Coverage | Untested branches, behaviors to assert, and suitable tests | Coverage report on exact commit with meaningful assertions |
| Duplication | Duplicate blocks, checking shared meaning vs. syntactic similarity, abstraction options | Meaningful duplication reduced without unnecessary coupling |
| Complexity | Confusing branches/responsibilities, meaningful decomposition, contract preservation | Behavioral tests, per-function complexity, and readability review |
| Architecture | Dependency rules, module boundaries, and allowed dependency directions | Architecture tests or post-fix dependency graph |
| Dependency | Affected versions, compatibility, migration, and release notes | Fresh scan, compatibility tests, and exact artifact version |

Do not give the same generic "fix the issue and rerun scan" sentence for every finding type. Readers need to understand concrete fix steps and what evidence confirms completion.

## 8. Example Metric-Based Guidance

### Low Coverage

Feedback should point to the file/function and unexecuted branches, distinguish line coverage from branch coverage, and suggest behavior-driven tests. Do not encourage adding meaningless assertions just to execute lines of code.

Example notification:

> The `providerTimeout` handling branch is untested. Add a test for provider timeout to confirm the transaction state is not marked successful. See [timeout test example] and [provider error testing guide]. After fixing, inspect the JaCoCo report generated from the exact commit.

### Duplication

Feedback needs to link to duplicate locations and guide semantic evaluation before creating an abstraction. Two syntactically similar snippets may belong to two different policies. Guidance should remind readers to check ownership, reason for change, and contracts.

Example notification:

> Two transaction-limit checks share similar structure. Verify they follow the same policy and have the same owner before consolidating. If business rules differ, keep them separate and document why. See [duplication rule] and [choosing abstraction example].

### High Complexity

Feedback should point to the function and branches increasing complexity, explaining why it is hard to test or review. Suggest splitting the function by business responsibility, avoiding merely moving branches into helpers without reducing overall complexity.

Example notification:

> `calculateSettlement` handles validation, payment-method selection, and state updates in a single function. Consider splitting by responsibility while preserving side-effect order. Add tests for pre/post-settlement states. See [refactoring by responsibility example].

## 9. Displaying Feedback Where Developers Work

Useful content must appear in the context where recipients can act. Common surfaces include the IDE, pull requests, CI reports, dashboards, and work-tracking systems.

### In the IDE or Local Analysis

- Display rule ID, short message, and severity directly at the code location.
- Allow opening rule details, rationale, and examples in a single action.
- Show quick fixes if the analyzer can generate safe edits.
- Indicate what the quick fix will change and when manual review is needed.
- Provide links to project-specific guidelines when a rule requires internal architectural decisions.

IDE feedback should be fast and brief enough not to disrupt coding flow. Detailed content can open in a side panel or browser.

### In Pull Requests

- Place comments on the relevant line or range if location mapping is accurate enough.
- Summarize the rule, rationale, and recommended action.
- Link directly to the rule, examples, and remediation section.
- Indicate whether the finding belongs to new code or legacy code.
- Display check status and scan results tied to the current commit.
- Avoid reposting identical comments on every run if the finding has not changed.

PR comments should explain why reviewers should care rather than merely repeating the scanner name. If a finding is confirmed fixed or its location shifts, update the thread or link status rather than creating duplicate comments.

### In CI Reports and Dashboards

- Allow filtering by rule, severity, module, owner, and status.
- Drill down from aggregate metrics to specific findings.
- Preserve links to commit, baseline, inspection run, and rule version.
- Distinguish new findings, legacy findings, false positives, and exceptions.
- Include troubleshooting instructions when reports are missing or the scanner fails.

Dashboards should help teams spot trends; they should not force developers to open multiple pages just to locate a single fix guide.

## 10. Deep Links and Contextual Links

Links are valuable when they preserve context from the finding to documentation. A deep link should open the exact rule/version/section and, if needed, carry language or framework context.

Example structures:

```text
/rules/JAVA-ERR-004?version=3#remediation
/rules/JAVA-ERR-004?version=3#examples
/guides/java/exception-handling#preserve-cause
/projects/payments/quality/findings/<finding-key>
```

The paths above are only samples, not real endpoints. When designing the system:

- Use canonical rule IDs and versions rather than easily changed titles.
- Use stable anchors for each section.
- Avoid URLs containing tokens or sensitive data.
- Never put private source code in query strings.
- Check access permissions before opening internal documentation.
- Provide redirects when documentation moves.
- Measure broken link or 404 rates.
- If detailed documentation is missing, show a fallback explanation and appropriate contact/owner.

### External Links and Internal Links

External links should point to official documentation matching the dependency version in use. Internal links should point to coding standards, ADRs, reviewed examples, or organizational operational guides. Do not use random blogs as the primary source for mandatory rules when official language or framework docs exist.

## 11. Quick Fixes and Guidance That Cannot Be Automated

Some rules can provide safe quick fixes, such as removing unused imports or replacing deprecated syntax with an equivalent API in a clear context. Other rules require understanding business logic, access control, transactions, or module boundaries; do not auto-modify just to make the finding vanish.

Before providing a quick fix, determine:

- Does the edit preserve semantics across all supported contexts?
- Could it alter evaluation order, exceptions, or side effects?
- Does it require updating imports, dependencies, or configurations?
- Are there enough tests to verify it?
- Can the user preview the diff and undo it?

If uncertain, provide guidance and examples for the developer to decide. Quick fixes must be reviewed like any other code change; finding status only transitions to fixed after re-analysis confirms it.

## 12. Handling Cases Where Examples or Guidance Do Not Match the Codebase

General documentation cannot cover every architecture and framework version. Guidance may be sound in principle yet not match the project's API version, coding conventions, or internal wrappers.

When encountering that case:

1. Confirm whether the rule truly applies in the current context.
2. Check versions of the language, framework, analyzer, and rule.
3. Read relevant coding standards or ADRs.
4. Discuss with the code owner if the fix could affect contracts or architecture.
5. If documentation is wrong or outdated, propose an update with a reproducible example.
6. If the finding does not apply, use the properly scoped false-positive/exception workflow and save evidence.

Do not ignore a rule simply because the example differs from the codebase. Nor should you force-apply a generic code pattern if it violates architectural boundaries or project business policies.

## 13. Feedback for False Positives and Exceptions

Developer feedback should allow recipients to report on finding accuracy. Statuses to distinguish:

- **Confirmed:** finding reflects an actual issue.
- **Fixed:** fixed and a fresh analysis confirms no remaining violation.
- **False positive:** detector fired but rule conditions do not apply; record rationale and evidence.
- **Accepted risk / exception:** real issue authorized for acceptance within a specific scope/timeframe.
- **Won't fix:** decision not to fix per reviewed policy or trade-off; requires owner and reason.

Do not use `False positive` to mean "hard to fix", "no time", or "disagree with severity". If the issue is real but must be deferred, use a backlog/accepted-risk status per workflow. If severity is unsuitable, propose a classification review with evidence.

When a finding is marked false positive, store rule ID, location, context, reason, and verifier. If suppression is needed, restrict it to the finding or smallest possible scope with a review date when appropriate. Never disable a rule globally to handle one case.

## 14. Managing the Quality of Feedback Documentation Itself

Rule and remediation documentation must also be maintained like a product. If examples are outdated, links are broken, or guidance is incompatible, developers lose trust and find ways to bypass feedback.

Checks to have in place:

- Every enabled rule has a rule ID and explanation page.
- Rule pages include rationale, applicability conditions, examples, and fix guidance.
- Code examples are compiled or tested against stated versions when possible.
- External links point to the right official documentation version.
- Deep links/anchors do not break when page layouts change.
- Guidance explicitly states valid exceptions and limitations.
- Sensitive content is reviewed by appropriate owners, such as security owners for security rules.
- Documentation is updated when rules/analyzers change.

### Metrics for Evaluating Feedback

Do not measure clicks alone. Track a combination:

| Signal | Meaning | Cautious Interpretation |
|---|---|---|
| Link open rate | Whether users open documentation | Low clicks may mean inline content suffices or links are hard to notice |
| Time to resolution | Time from finding to resolution | Must separate wait time, complexity, and priority |
| Reopen/recurrence rate | Whether similar findings return or reopen | May be due to missing tests, rule changes, or different fingerprints |
| False-positive feedback | Degree to which detector misfits context | Requires sample and evidence review, not just counting reports |
| Fix acceptance | Whether guidance is applied and accepted in review | Should not become a personal KPI |
| Documentation freshness | Whether rules/versions/links remain compatible | Links and version metadata can be checked automatically |

Use data at the team or rule level to improve detectors and documentation. Avoid ranking developers by click counts, closed findings, or resolution speed because those numbers do not fully capture task difficulty and change quality.

## 15. Templates for Presenting Developer Feedback

A short PR comment can follow this template:

```text
[JAVA-ERR-004] Do not ignore errors when reading payment data

Problem:
Exception from repository is converted to null. Caller cannot distinguish
missing data from a data-access failure.

Why fix:
Payment flow may continue with an undetermined state and lose the
root cause needed for investigation.

Remediation:
Preserve the cause, translate the error into a meaningful result/exception, and
verify how callers handle the failure branch.

Testing:
Add tests for valid result, not found, and repository failure.

Docs:
- Rule: <rule-link>#rationale
- Examples: <rule-link>#examples
- Remediation: <rule-link>#remediation
```

The `<rule-link>` placeholder must be replaced with the real deep link provided by the system. Comments should bind to the exact finding key and line position; if the location becomes invalid after a diff update, the UI should update or move it to the summary instead of attaching to the wrong line.

### Short Notification Template in the IDE

```text
JAVA-ERR-004 · Major
Do not ignore exceptions from repository.
Errors are currently converted to null, preventing callers from distinguishing
access failures from missing-data cases.

[Rule details] [Examples] [How to fix]
```

The IDE can use buttons or menus to open each link; essential content must still appear directly so users do not need to leave the editor to understand the finding.

## 16. Common Mistakes When Designing Developer Feedback

1. **Showing only rule IDs:** recipients must search manually and may open wrong documentation.
2. **Messages repeating rule names:** fails to explain risk or action.
3. **No compliant/non-compliant examples:** developers struggle to translate principles into code.
4. **Overly generic guidance:** "refactor", "fix issue", or "increase tests" lacks concrete steps.
5. **Links to homepages or search results:** fails to open the exact rule and section.
6. **Unversioned documentation:** old findings may point to guidance differing from the rule that ran.
7. **Framework-incompatible examples:** readers copy code only to hit deprecated APIs or wrong semantics.
8. **Unsafe quick fixes:** alters code without preserving behavior.
9. **Duplicate PR comments:** every CI re-run creates multiple comments for the same finding.
10. **Not explaining false positives/exceptions:** users turn off rules or ignore warnings uncontrollably.
11. **Measuring effectiveness by clicks or individual speed:** creates perverse incentives without improving documentation quality.

## 17. Checklist for Rule Documentation and Developer Feedback

- [ ] Every finding has a stable rule ID, title, and accurate location.
- [ ] Messages describe what was detected in understandable language.
- [ ] Rationale explains the risk or cost controlled by the rule.
- [ ] Applicability conditions and detector limitations are clearly stated.
- [ ] Non-compliant and compliant examples match the language/framework.
- [ ] Concrete remediation steps and required tests/validations are included.
- [ ] Links open the exact rule, version, and section; not generic search pages.
- [ ] Internal/external links have proper access permissions and are checked periodically.
- [ ] Quick fixes appear only when semantics are preserved and diffs can be previewed.
- [ ] Feedback distinguishes new, legacy, fixed, false-positive, and exception findings.
- [ ] IDE/PR comments do not duplicate and tie to exact commit/finding.
- [ ] Documentation is reviewed when rule, analyzer, or framework versions change.
- [ ] A feedback mechanism exists when guidance is outdated or mismatches the codebase.

## 18. Practical Principles

- Tie every finding to a rule ID, rationale, location, evidence, and suitable guidance.
- Separate rule explanations, examples, and remediation so readers open the exact section needed.
- Write messages focused on behavior and risk rather than repeating rule names.
- Provide explained before/after examples, limitations, and corresponding tests.
- Use stable deep links with versions and anchors; verify redirects and access controls.
- Place feedback in IDEs, PRs, and CI where developers can act.
- Provide quick fixes only when behavior is preserved; always allow diff review.
- Distinguish false positives from accepted risks and won't-fix decisions.
- Maintain documentation alongside the rule/analyzer lifecycle and check links periodically.
- Evaluate feedback by comprehension, accurate fixes, and reduced recurrence; never use clicks or closed finding counts as personal KPIs.

Developer feedback is the bridge between analysis results and code-improvement actions. When findings link to the exact rule, explain the rationale, illustrate with fitting examples, and give verifiable remediation steps, developers can handle issues right in their workflow. Maintaining stable links, documentation versions, and feedback mechanisms turns continuous inspection into a helpful guide rather than just an alerting tool.
