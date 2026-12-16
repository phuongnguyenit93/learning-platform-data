# Coding Standards and Formatting Check Results

In a continuous code quality evaluation process, results from coding standards and formatting checks are a source of evidence showing whether changed code follows agreed conventions. These checks typically run before commits, in pull requests (PRs), and in CI to catch inconsistencies early such as indentation, brackets, import ordering, naming, or code organization rules.

These results keep code readable, reduce repetitive debates during reviews, and give changes a consistent style. However, it is important to understand the scope of this evidence: a properly formatted file does not guarantee correct logic; a passing coding standards check does not prove a feature satisfies business requirements. Therefore, teams must combine them with static analysis, automated testing, and manual code review.

## 1. What Are Coding Standards and Code Formatting?

**Coding standards (or conventions)** are the set of agreements a team establishes so source code has consistent structure, naming, and expression. Coding standards can specify:

- Naming rules for variables, functions, classes, constants, packages, and modules.
- Rules for organizing files, directories, imports, and declaration order.
- Usage of brackets, semicolons, whitespace, line breaks, and indentation.
- Limits on line length, function size, or how code blocks are split.
- How to write comments, API documentation, and error messages.
- Language or library usage patterns that the team recommends or disallows.

**Code formatting** is the subset of conventions concerning how source code text is laid out, such as whitespace, indentation, brackets, line breaks, and comma placement. Formatting can usually be standardized automatically with a formatter.

The two concepts overlap but are not identical. A formatter primarily decides how code is presented. A linter or rule-checking tool can also evaluate naming, unused imports, undesirable syntax patterns, or API usage conventions. Some coding standard rules require understanding syntactic structure and therefore cannot be resolved merely by reformatting text.

For example, the two snippets below represent the same behavior with different presentation:

```javascript
function total(items){let sum=0;for(const item of items){sum+=item.price;}return sum;}
```

After formatting:

```javascript
function total(items) {
  let sum = 0;

  for (const item of items) {
    sum += item.price;
  }

  return sum;
}
```

A formatter makes layout readable and consistent. Yet if `items` can contain an element without `price`, formatting neither detects nor fixes that data bug. This is why formatting results must be treated as a distinct type of evidence in the quality system.

## 2. Types of Inspection Tools

Teams typically combine several types of tools:

| Tool | Role | Example output |
|---|---|---|
| Formatter | Standardizes code presentation per configuration | Lines with changed indentation, brackets, or line breaks |
| Linter | Checks syntax rules, style, and certain suspicious code patterns | Unused variables, unused imports, naming rule violations |
| Type checker | Detects improper or unsafe usage of data types per the type system | Incompatible type value, invalid property access |
| Project standard checker | Enforces organization- or codebase-specific conventions | Missing annotations, wrong package structure, internal API rule violations |
| IDE hooks and plugins | Run partial checks upon save or commit | Warnings at the line being edited, automatic file formatting |

Common tool examples by ecosystem include Prettier or Black for formatting, ESLint or Ruff for linting, Checkstyle for Java, gofmt for Go, and standard-checking plugins in IDEs. This list is illustrative; projects should choose tools matching their current language, framework, and conventions.

Do not assume a formatter completely replaces a linter, or that a linter checks every architectural standard. Before adding a tool into CI, clearly define the category of issues it is responsible for detecting and avoid configuring two tools to report overlapping issues in confusing ways.

## 3. Check Mode and Auto-Fix Mode

Many formatters and linters support two modes of operation:

- **Check mode:** reads code, compares against configuration, and reports which files fail. The tool typically exits with a non-zero exit code if violations exist.
- **Fix mode:** automatically updates issues that the tool can fix safely, such as whitespace, commas, or imports according to rules.

During development, developers can run fix mode to standardize code and then inspect the diff. In CI, check mode is generally more appropriate because CI needs to verify that commit contents already adhere to conventions. If CI auto-fixes files inside the workspace without putting those changes into the commit, outcomes can be misleading: the pipeline reports fixed while the repository still contains the old version.

A reference workflow:

1. Developer writes or edits code.
2. IDE or pre-commit hook runs formatter in auto-fix mode if the team permits.
3. Developer reviews the diff after the formatter alters files and runs the linter.
4. The commit includes both functional changes and accepted formatting updates.
5. CI re-runs the formatter in check mode along with mandatory lint rules.
6. If checks fail, the author fixes code or updates configuration through an approved process and pushes a new commit.

Do not let local hooks become the sole source of evidence. Hooks might not be installed, might be bypassed, or might run with a different version. CI needs to re-run mandatory checks on the actual revision so results are verifiable.

## 4. Coding Standard Configuration Must Be Managed as Code

Check results are only meaningful when the team knows which configuration the tool used. If every development machine has a different configuration, the same file may pass on one machine and fail on another.

Store configuration files and tool versions in the repository, for example:

- Formatter and linter config files in the root directory or a project-designated location.
- Configuration files for type checking, imports, and custom conventions.
- Dependency lockfiles or manifests pinning tool versions.
- Shared scripts to run check commands on developer machines and in CI.
- Short documentation explaining key rules, how to run checks, and how to request exceptions.

Conceptual configuration example:

```yaml
code_quality:
  formatter:
    enabled: true
    mode_in_ci: check
    config: .formatter-config
  linter:
    enabled: true
    config: .linter-config
    fail_on_error: true
  scope:
    source_paths:
      - src/
    exclude_paths:
      - generated/
      - vendor/
```

This is an illustrative structure describing configuration intent, not a universal schema for formatters or linters. Field names and exclusion mechanisms depend on the actual tool. Directories such as `generated/` or `vendor/` should only be excluded when project policy clearly specifies; overly broad exclusions can hide code directly maintained by the team.

When updating a tool version or configuration, the team should evaluate impact on a test branch, determine how many warnings change, and announce when it takes effect. Upgrading can produce many new results even without code changes, so code changes must be distinguished from tool or rule set changes.

## 5. Reading and Interpreting Check Results

A coding standards and formatting report may present a list of files, code lines, rules, messages, severities, and check statuses. Exact format depends on the tool, but the team should retain enough information to reproduce and verify.

Illustrative report example:

```text
src/order/OrderService.ts:42:7
  rule: no-unused-vars
  severity: error
  message: 'temporaryTotal' is assigned but never used

src/order/OrderService.ts
  formatter: failed
  message: File does not match the configured formatting rules
```

The first result is a lint violation pinpointed at a specific location. The second shows the entire file does not match expected formatting; to see differences, the author can run the formatter in diff or fix mode on a development machine and review the changes.

### Classifying findings

When receiving a report, classify by cause and handling:

- **Formatting violation:** whitespace, indentation, brackets, or line breaks not matching the formatter. Often auto-fixable and re-checkable.
- **Convention violation:** identifier names, import order, comments, or structure not following team standards. Requires fixing code or clarifying the convention if the rule is unreasonable.
- **Coding practice warning:** unused variables, redundant imports, confusing constructs, or risky code patterns. Needs evaluation of context and impact before fixing.
- **Configuration or environment error:** missing config, incompatible tool version, wrong paths, or unloaded plugins. This is a pipeline/configuration issue, not evidence that code violated standards.
- **Non-applicable finding:** auto-generated code, third-party code, or special cases exempted by policy. Requires clear exclusion scope and documented rationale.

Not every tool provides identical severity levels. Teams need to map tool severities consistently into internal classifications while preserving original rule IDs and messages for lookup when needed.

### What evidence does a good result need?

To be verifiable, a report should be tied to:

| Information | Why it is needed |
|---|---|
| Commit or revision | Identifies the exact code that was checked |
| Path and location | Finds the problematic code snippet |
| Tool name and version | Knows which engine produced the result |
| Configuration and rule set version | Reproduces the exact same inspection standard |
| Rule ID and message | Understands which condition was violated |
| Severity and status | Prioritizes handling and tracks finding lifecycle |
| Execution timestamp and job status | Distinguishes current results from stale reports or failed jobs |

If only a generic message like “format failed” is saved without revision, tool version, or report path, the team will struggle to determine why results differ between runs.

## 6. Integrating Standards Checks into Commits, PRs, and CI

Checks can be placed at multiple stages depending on speed and scope:

| Stage | Suitable checks | Goal |
|---|---|---|
| On save in IDE | Formatter and certain fast lint rules | Immediate feedback right where editing occurs |
| Pre-commit | Formatter check/fix, fast lint, whitespace checks | Reduce simple mistakes before creating a commit |
| On opening or updating PR | Full coding standards suite on changed scope or project | Provide evidence for author and reviewers |
| In main CI | Formatter, lint, and mandatory rules with pinned versions | Guarantee consistent results before merge |
| Scheduled | Scan entire codebase and review configuration | Find lingering violations and trends over time |

A reference pipeline:

```mermaid
flowchart TD
    A[Commit or update PR] --> B[Checkout exact revision]
    B --> C[Restore dependencies and config]
    C --> D[Formatter check]
    D --> E[Linter and coding standards checks]
    E --> F{Checks pass?}
    F -- No --> G[Attach report and mark CI failed]
    G --> H[Author fixes code or resolves config]
    H --> A
    F -- Yes --> I[Run static analysis and tests]
    I --> J[Aggregate evidence and evaluate quality gate]
    J --> K[Reviewer inspects PR]
    K --> L[Eligible to merge]
```

Actual order may vary. Formatters and linters usually run quickly, so they are placed early to give feedback before time-consuming jobs. Some teams run lint and tests in parallel. Regardless of organization, final status must reflect that mandatory checks ran on the same revision.

### Shared script example

To reduce differences between developer machines and CI, a project can provide unified scripts:

```json
{
  "scripts": {
    "format:check": "prettier --check .",
    "format:fix": "prettier --write .",
    "lint": "eslint .",
    "quality:check": "npm run format:check && npm run lint"
  }
}
```

This is an example for a JavaScript project using npm and Prettier/ESLint. Other projects should substitute corresponding commands while keeping the same principles: the exact same check command is invoked on developer machines and CI; check mode does not modify files in the pipeline; tool versions are locked in the dependency lockfile.

## 7. Using Results as Quality Gate Conditions

Teams can use coding standards check results as a condition in a **quality gate**. For example:

- Zero mandatory lint errors on new code.
- Formatter check must pass on files within managed scope.
- Zero configuration errors causing mandatory checks to be skipped.
- Exceptions properly recorded per process.

Quality gates should prioritize rules with clear meaning and reasonable fix cost. If a legacy codebase has thousands of formatting violations, turning on full blocking immediately can block every PR due to old debt. A baseline can be established to gradually clean up the backlog while requiring new code to comply from the start.

The baseline must be clearly defined: comparing against the target branch, checking only changed files, or using an agreed milestone. If checking only the diff, ensure renaming or moving files does not drop inspection scope. If checking the entire project, plan how to handle old warnings to avoid slowing team responsiveness.

Do not use raw warning counts alone as a quality metric. A change might increase findings due to upgrading the linter or widening analysis scope. Compare under the same tool version, configuration, and scope, while distinguishing new warnings from pre-existing ones.

## 8. Handling Exceptions and Out-of-Scope Code

Certain cases may require controlled exemptions, such as auto-generated code, vendor code, or snippets compatible with external protocols. Exceptions must follow principles:

1. Identify exact files, directories, or rules being exempted.
2. Record technical rationale and responsible owner.
3. Keep scope minimal; avoid disabling an entire rule for a single special file.
4. If the exception is time-bound, record a review milestone and removal conditions.
5. Verify exclusion configurations to ensure team-maintained code is still scanned.

For instance, excluding a directory containing auto-generated code can be reasonable if the generation process is controlled and input code is checked. However, if business logic is mistakenly placed inside an excluded directory, coding standard violations there will not appear in reports. Code owners and rule maintainers should review exclusion scopes periodically.

For a violation that cannot be safely auto-fixed, the author should discuss it with reviewers and code owners. If a rule is unsuitable, present evidence to rule maintainers to consider adjusting configuration. Do not add suppressions or exemption annotations solely to pass CI without rationale and policy-compliant approval.

## 9. Common Biases When Reading Results

| Bias | Why it is inaccurate | Proper interpretation |
|---|---|---|
| Passing formatter means code is correct | Formatter only standardizes presentation | Also need tests, static analysis, and reviews |
| Zero lint warnings means zero bugs | Rule set only checks configured patterns | Check rule scope, language, and tool limits |
| CI finds no files means zero violations | Job might not have generated artifacts or path is wrong | Verify job status and input reports |
| Running auto-fix formatter in CI is enough | Workspace files can differ from commit contents | Run check mode and require author to commit changes |
| Disabling rules is a fast fix for warnings | Can remove detection capability across the whole project | Verify warning, fix code, or create narrow reasoned exception |
| Decreasing warnings always proves rising quality | Could result from version change, config change, or scan scope change | Compare under identical conditions and track new/existing findings separately |

A good system must show passing, failing, and missing-data states. If the formatter job was skipped or the linter failed to launch, the pipeline must not present results as if all code passed standards.

## 10. PR Checklist for Coding Standards and Formatting Checks

- [ ] Coding standards and formatting conventions are stored in the repository or versioned project docs.
- [ ] Formatter and linter versions are pinned with a consistent configuration.
- [ ] Author ran formatter fix/check and reviewed the diff after auto-fixing.
- [ ] CI runs formatter in check mode on the exact revision.
- [ ] Linter and mandatory rules ran across the defined scope.
- [ ] Reports clearly identify rule, file, location, severity, and finding message.
- [ ] Configuration errors, missing artifacts, and skipped jobs are distinguished from passing outcomes.
- [ ] Exceptions have proper scope, rationale, owner, and approval.
- [ ] Baseline and new code definition are agreed upon so new violations are not missed.
- [ ] Reviewers examine readability and convention issues that tools cannot evaluate.

## Conclusion

Coding standards and formatting check results provide evidence of whether code conforms to configured presentation conventions and style rules. Formatters standardize presentation; linters and standards checkers detect additional rule violations; CI verifies those checks on the actual revision; and reports record rules, locations, tool versions, and configurations for reproducibility. When managed consistently and combined with static analysis, testing, and reviews, this evidence source makes PRs easier to read, reduces repetitive convention errors, and improves new code quality over time.
