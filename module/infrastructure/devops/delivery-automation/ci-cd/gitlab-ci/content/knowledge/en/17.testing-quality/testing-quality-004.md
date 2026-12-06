# Format Checking, Static Analysis, and Source Code Quality

This lesson belongs to the **Testing and Quality** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module teaches how to design GitLab CI/CD pipelines using `.gitlab-ci.yml`, covering jobs, stages, rules, and runners through building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

Before running the application or merging changes into the main branch, development teams need to check whether source code follows formatting conventions, obeys coding rules, and exhibits signs of bugs or risks detectable by automated analysis. GitLab CI/CD can run these tools on every merge request or commit push, return results directly to the pipeline, and help the team apply consistent standards across all changes.

Three commonly combined check layers are **format check**, **lint**, and **static analysis**. They complement each other while inspecting different aspects. Format checking verifies layout and presentation; linting catches violations of source code rules; static analysis examines program structure and control/data flow to uncover potential bugs, quality issues, or security risks without executing the application against test scenarios.

## 1. Distinguishing Format Check, Lint, and Static Analysis

| Check Layer | Core Question | Example Findings | Common Tools |
| --- | --- | --- | --- |
| Format check | Is the code formatted consistently according to project conventions? | Wrong indentation, quotes, line breaks, formatting order | Prettier, Black, gofmt, google-java-format |
| Lint | Does the code violate syntax, style, or API usage rules? | Unused variables, redundant imports, suspicious expressions, style violations | ESLint, Ruff, Pylint, Checkstyle |
| Static analysis | Are there potential bugs or risky patterns when analyzing without running the app? | Null dereference, resource leaks, injection patterns, data-flow flaws | Semgrep, SpotBugs, SonarQube, CodeQL |

Some tools serve multiple roles. ESLint checks style rules while also catching error-prone patterns; SonarQube combines several analysis types and quality reporting. Therefore, distinguish these checks by the goal and outcome the team wants to enforce rather than by tool name alone.

These layers do not replace unit tests or integration tests. A program can be cleanly formatted, lint-free, and free of static analysis warnings while still computing incorrect business logic. Conversely, tests can pass even when source code is hard to read or contains maintainability issues. Effective quality pipelines pair source code checks with automated testing.

## 2. Checking Source Code Formatting

A formatter automatically reorganizes code according to a defined rule set, such as indentation, whitespace, trailing commas, quotes, and line wrapping. In CI, the goal is usually to verify that code was already formatted before merging.

Crucially, CI jobs should run in **check** or **dry-run** mode. If a formatter edits files inside the pipeline, the Runner's workspace diverges from the commit reviewers inspected. Auto-fixing inside CI also fails to update the contributor's commit; the pipeline might appear green while the repository still holds unformatted code.

Example with Prettier:

```bash
# Check without modifying files
npx prettier --check "src/**/*.{js,ts,json,css,md,yml}"

# Run on a developer machine to auto-fix formatting
npx prettier --write "src/**/*.{js,ts,json,css,md,yml}"
```

`--check` exits with a non-zero code if any file is improperly formatted, causing GitLab to mark the job as failed. `--write` is used in development environments to apply changes and commit them.

Formatter rules should be stored in the repository, such as `.prettierrc`, `.editorconfig`, or the language's equivalent configuration. When every contributor and CI uses the same configuration, merge request diffs stay focused on logic changes rather than formatting noise.

### Conventions to Align On

- Encoding, typically UTF-8.
- Line endings, such as LF.
- Indentation and maximum line width.
- Quotes, trailing commas, and semicolons if supported by the language.
- Ignored files or directories via `.prettierignore`, `.gitignore`, or tool configuration.
- Formatter version and config file to prevent mismatched results between local machines and Runners.

Avoid reformatting the entire repository in the same merge request as a major logic change unless necessary. Broad formatting changes make diffs difficult to review and obscure regression root causes. Perform a dedicated commit to standardize formatting before introducing functional changes.

## 3. Linting: Enforcing Consistent Code Rules

A linter parses source code and checks it against a set of rules. Depending on the tool, rules can catch obvious bugs, unsafe API usage, unused variables or imports, hard-to-maintain constructs, and team conventions.

Example with ESLint:

```bash
# Check JavaScript/TypeScript code against project configuration
npx eslint "src/**/*.{js,ts}"

# Optionally fail the job on warnings as well
npx eslint --max-warnings=0 "src/**/*.{js,ts}"
```

ESLint reads configuration from the repository, such as `eslint.config.js` or another project-supported format. `--max-warnings=0` makes the pipeline stricter: even a single warning produces a failure status. Enable this once the team agrees on rules and resolves existing warnings.

For other languages, select appropriate tools:

| Language | Example Linter/Formatter | Sample Check Commands |
| --- | --- | --- |
| JavaScript/TypeScript | ESLint, Prettier | `npx eslint src/` and `npx prettier --check src/` |
| Python | Ruff, Black | `ruff check .` and `black --check .` |
| Java | Checkstyle, PMD | Run the corresponding Maven plugin goal or configured Gradle task |
| Go | gofmt, golangci-lint | `gofmt -l .` and `golangci-lint run` |
| Shell | ShellCheck | `shellcheck scripts/*.sh` |
| YAML | yamllint | `yamllint .gitlab-ci.yml` |

The commands above assume tools and configurations are already installed in the environment. For polyglot projects, split jobs by tool or appropriate image so failures in one ecosystem do not complicate diagnosing the rest.

## 4. Static Analysis: Finding Potential Bugs Without Running the App

Static analysis inspects source code, bytecode, or data structures to detect issues that standard tests might not cover. Tools can analyze data paths, conditions, control flow, resource management, and patterns commonly linked to security flaws.

Examples of finding categories:

- **Bug:** unreachable conditional branches, unhandled null values, faulty comparisons, or suspicious operations.
- **Code smell:** overly long functions, high complexity, duplicated code, or tight coupling.
- **Security hotspot/vulnerability pattern:** unsanitized user input flowing into database queries or system commands.
- **Resource handling:** files, sockets, database connections, or locks not properly released.
- **Dependency/configuration issue:** API calls or configurations that can lead to unsafe behavior.

Example running Semgrep on a repository:

```bash
semgrep scan --config auto --error .
```

`--config auto` instructs Semgrep to choose rule packs matching the repository and may require registry connectivity depending on configuration. `--error` causes scan findings matching policy to return a failing exit code so CI can block the pipeline. For environments requiring reproducible results, pin the tool version and lock the rule pack or store reviewed rules in the repository.

For Java, SpotBugs analyzes bytecode for certain bug patterns; PMD and Checkstyle enforce source code rules; SonarQube/SonarScanner aggregates bugs, vulnerabilities, code smells, and quality gates. Each tool has its own scope, so select based on project risk and language rather than enabling many tools with overlapping rules.

## 5. Quality Gate: Conditions for Accepting Changes

A quality gate is the set of conditions a project requires before allowing changes to proceed to merge or release. A gate may include:

- Format checks show zero non-conforming files.
- Linting reports zero errors; warnings may be capped at a threshold.
- Static analysis reports zero severe findings exceeding policy.
- No increase in new bugs or vulnerabilities compared to the baseline.
- Coverage or quality metrics meet project-defined thresholds.
- All required test jobs pass.

Not every project needs the same thresholds. A system handling sensitive data may require tighter security controls than an internal prototype. Thresholds should be agreed upon by the team, clearly explained, and kept stable so developers know what criteria must be met.

In GitLab, a failed job normally fails the pipeline and can be configured as a required status check before merge. Do not set `allow_failure: true` on mandatory quality jobs unless the project intentionally allows the pipeline to proceed during a transition period. If a job is advisory, clearly indicate this so reviewers do not mistake a green pipeline for passing a full quality gate.

## 6. Managing Baselines and False Positive Warnings

When introducing static analysis into a long-standing repository, tools may report hundreds or thousands of legacy findings. Blocking every merge request immediately can prevent the team from distinguishing new issues from pre-existing technical debt.

A practical rollout approach is establishing a baseline:

1. Run the tool on the main branch to capture current findings.
2. Triage issues by severity and exploitability or impact.
3. Enforce a policy blocking new critical/severe bugs in merge requests.
4. Create a backlog to remediate legacy findings by priority and deadline.
5. Gradually tighten the quality gate as baseline quality improves.

A false positive is a tool finding that does not reflect an actual bug in its specific context. Do not disable an entire rule because of a single false alarm. Verify the finding against source code and data flow, then use the tool's supported suppression/ignore mechanism with a clear reason, narrow scope, and designated owner.

Each exception should record:

- The exempted rule or finding.
- Target file/line or scope.
- Rationale for marking it a false positive or accepting the risk.
- Reviewer and expiration/review date if the exception is temporary.

Do not use suppressions to silence warnings without investigation. Existing exceptions should be revisited when code changes, dependencies are upgraded, or tool rules are updated.

## 7. Organizing a Quality Stage in GitLab CI/CD

A pipeline can dedicate a `quality` stage to run formatters, linters, and static analyzers before or in parallel with test jobs. Splitting jobs keeps logs clear and enables parallel execution across Runners.

Example for a Node.js project with Prettier and ESLint declared in `devDependencies`:

```yaml
stages:
  - quality
  - test
  - build

default:
  image: node:22-alpine
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/

format_check:
  stage: quality
  script:
    - npm ci --cache .npm --prefer-offline
    - npx prettier --check "src/**/*.{js,ts,json,css,md,yml}"

lint:
  stage: quality
  script:
    - npm ci --cache .npm --prefer-offline
    - npx eslint "src/**/*.{js,ts}"

unit_tests:
  stage: test
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test

build_app:
  stage: build
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 7 days
```

This flow has several key characteristics:

1. `format_check` only verifies formatting and does not modify files in the CI workspace.
2. `lint` validates source rules against the project's ESLint configuration.
3. Both jobs belong to the `quality` stage, so GitLab can run them in parallel when enough Runners are available.
4. The `test` stage begins only after the `quality` stage succeeds under default stage ordering.
5. `build_app` runs after tests and saves `dist/` as an artifact.

The example uses `default` to share the image and cache. Each job still runs `npm ci` in its own workspace. Caching can reduce dependency download time, but it does not replace installing exact dependencies or passing build artifacts. In large projects, you can prebuild CI images containing these tools to cut installation time, provided images are maintained and pinned to appropriate versions.

## 8. Adding Static Analysis to the Quality Stage

For static analysis tools, separate them into dedicated jobs to control versions, rule sets, and failure conditions. Example running Semgrep in a job using a team-approved image:

```yaml
static_analysis:
  stage: quality
  image:
    name: semgrep/semgrep:1.99.0
    entrypoint: [""]
  script:
    - semgrep scan --config auto --error .
```

The image version in the example is illustrative; projects must choose a supported version, verify compatibility, and pin an approved version. If rule packs are fetched from a registry, account for network availability, rule set stability, and pinning configuration so results remain comparable across runs.

If the tool supports exporting reports, store result files via `artifacts:paths` or declare a GitLab-supported report type. Not every tool output format is automatically parsed by GitLab; verify the report schema before using `artifacts:reports`.

## 9. Deciding When to Run Quality Checks

Not every check must run at the exact same cadence. You can split checks by speed and resource cost:

| Trigger | Suitable Checks | Goal |
| --- | --- | --- |
| Every commit/merge request | Format check, lint, fast unit tests | Early feedback for developers |
| Before merging to main branch | Static analysis with mandatory rules, quality gate | Prevent new bugs or severe risks from entering main |
| Scheduled or nightly | Deep scans, full-repository analysis, comprehensive dependency checks | Detect issues that do not need to block every commit |
| Before release | Full quality gate, security checks, and artifact verification | Increase confidence in the release |

When using `rules`, ensure mandatory jobs still appear in merge request pipelines and on the default branch. Avoid conditions that omit quality jobs on pipelines requiring control. For scheduled scan jobs, use `CI_PIPELINE_SOURCE == "schedule"` to distinguish the pipeline trigger.

## 10. Optimizing Speed and Reproducibility

Quality checks can slow pipelines down if dependencies or rule sets are fetched in every job. Optimization practices include:

- Use lockfiles with `npm ci`, `pip install` using lock/constraints files, or equivalent mechanisms to install exact dependency versions.
- Cache reproducible dependencies, but do not cache check outputs in ways that risk reusing stale results.
- Pin images and formatter/linter/analyzer versions so results do not change unexpectedly.
- Analyze only relevant changed files when tools reliably support it, while keeping a full scan on schedule or before release.
- Run independent jobs in parallel within the same stage.
- Reuse artifacts/reports to avoid re-running tools solely to pass results to downstream steps.
- Measure per-job duration and optimize based on metrics instead of skipping critical checks.

Quality check results are reliably comparable only when inputs, tool versions, and rule sets are controlled. If a tool pulls fresh rules on every run, warning counts may fluctuate even when code has not changed. For mandatory gates, pin versions or store reviewed rule configurations.

## 11. Common Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Format check fails on CI but passes locally | Different formatter version, config, or included files | Pin tool version, commit config, and run the same check command |
| CI auto-fixes files but merge request stays unchanged | Pipeline uses write mode instead of check mode | Use `--check`/`--dry-run`; fix locally and commit |
| Linter reports excessive legacy warnings | New rules enabled across the entire repository | Establish a baseline, triage by severity, and block new issues first |
| Static analysis produces false positives | Rule lacks context or complete data-flow information | Verify finding and add narrowly scoped suppression with rationale |
| Pipeline stays green despite quality job error | Job has `allow_failure: true` or was omitted from the pipeline | Check `allow_failure`, `rules`, `workflow: rules`, and required status checks |
| Scan results change despite unchanged code | Tool version or rule pack changed | Pin approved image, CLI, and rule set |
| Quality jobs are too slow | Repeated dependency installs or deep scans on every commit | Use cache/CI images, split fast vs. deep scans, run in parallel |
| Reports do not appear in GitLab | Wrong path or output does not match schema | Verify generated file and supported GitLab report type |

## 12. Self-Check Scenarios

**Scenario 1:** A job runs `prettier --write` in CI and succeeds, yet the merge request still contains unformatted files. Why?

**Answer:** The formatter modified the Runner's temporary workspace without committing changes back to the repository. Run `prettier --check` in CI to fail on formatting issues; developers run `--write` locally and commit the result.

**Scenario 2:** Format check and lint both pass. Can we conclude the application has no logic bugs?

**Answer:** No. Format checking only verifies presentation, and linting checks source code rules. Unit tests, integration tests, and appropriate business verification are still required to validate application behavior.

**Scenario 3:** A legacy repository has hundreds of static analysis findings. The team wants to enforce a quality gate immediately without blocking all changes. What should they do?

**Answer:** Establish a baseline, triage existing findings, and set the gate to block newly introduced severe bugs. Address legacy technical debt via backlog items, then tighten thresholds over time.

**Scenario 4:** Job `static_analysis` is configured with `allow_failure: true`. The pipeline passes even when the tool reports errors. Is the quality gate blocking merges?

**Answer:** No. `allow_failure: true` allows the pipeline to proceed even when the job fails. If this is a mandatory check, remove that setting or configure policies so job failure fails the pipeline.

**Scenario 5:** A team runs Semgrep with auto-updating rules from a registry. Finding counts fluctuate even on identical commits. How can reproducibility be improved?

**Answer:** Pin the tool version and lock a reviewed rule pack/configuration. This separates code changes from changes in the analysis rule set.

## Conclusion

Format checking ensures consistent presentation, linting enforces source code rules, and static analysis uncovers potential bugs or risky patterns without running the application. Placing these checks in a `quality` stage gives GitLab fast feedback and enforces quality gates before merge or release. Use check-only modes in CI, pin tool versions, manage baselines and false positives responsibly, and pair static checks with automated tests to evaluate both code quality and application behavior.
