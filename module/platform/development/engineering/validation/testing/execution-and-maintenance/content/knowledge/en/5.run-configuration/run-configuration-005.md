# Matrix of Browsers, Operating Systems, JDKs, and Application Configurations

Software may work properly on one machine yet exhibit defects on another due to differences in browser, operating system, JDK, or application configuration. If a team tests on only a single environment combination, the results are not representative enough of the combinations actually used by users and deployment systems. Conversely, testing every combination can create excessive workload, invalid combinations, and slow feedback times.

An **environment matrix** helps the team systematically determine **which combinations to verify, why they were chosen, and how results are recorded**. The matrix must be grounded in product support scope, system architecture, real-world usage data, and change risk. It is also part of run configuration: every result must trace back to the browser version, operating system, JDK, and application configuration that produced it.

## 1. What Is an Environment Matrix For?

An environment matrix is a list of environment factors and specific values to verify. For this topic, factors typically include:

- **Browser:** name, version, engine, headless/headful mode, device, or viewport when testing web UIs.
- **Operating system:** OS family, version, CPU architecture, image, or distribution when relevant.
- **JDK:** JDK version used for compiling, JVM version used at runtime, and target bytecode level of Java applications.
- **Application configuration:** profile, feature flags, dependency endpoints, authentication mode, locale, timezone, cache settings, or behavior-altering parameters.

The matrix is not merely a table listing platform names. It is a testing decision: which values are supported, which combinations can occur, which combinations carry high risk, and what testing level is performed on each combination.

For example, a web application may support popular browsers on certain desktop operating systems. A backend service running on the JVM needs verification across supported JDKs. These two test groups may share one deployment, yet do not necessarily require taking a Cartesian product across every browser and every JDK. Combine factors into the same combination only when they actually interact in the architecture or in the testing goal.

The matrix helps the team:

1. Define compatibility scope against committed supported platforms.
2. Detect defects appearing only on a specific browser version, OS, JDK, or configuration.
3. Allocate time and resources by risk rather than testing indiscriminately.
4. Standardize configurations for local machines, staging environments, and CI/CD.
5. Reproduce results and compare across runs.
6. Surface testing gaps when a combination cannot run or lacks resources.

## 2. Identifying Matrix Dimensions

Before building a matrix, identify which factors can alter test behavior or outcomes. Do not add a dimension simply because a tool can configure it. Each dimension multiplies combinations and maintenance costs, so clear testing justification is required.

### 2.1. Browser

For web applications, browsers can affect HTML, CSS, JavaScript interpretation, security, cookies, local storage, fonts, media, and platform APIs. Record at least the browser name and the actual version executed.

Factors that may belong in the matrix:

- Browsers and versions within product support scope.
- Relevant engines, such as Chromium, Gecko, or WebKit.
- Headless or headful mode if pipelines and users may encounter differences.
- Desktop or mobile platforms if the application supports both.
- Viewport size, pixel density, or touch mode when the UI depends on these factors.
- Locale, timezone, or browser permissions if tests verify content, date/time, or access rights.

It is unnecessary to create a combination for every browser version ever released. Identify the minimum supported version, current popular versions, and newer versions needing evaluation before upgrade. If using an auto-updating channel, record the version resolved at runtime instead of merely logging the label `latest`.

### 2.2. Operating System

The operating system can influence system libraries, paths, case sensitivity, file permissions, processes, network stacks, fonts, timezones, and browser installations. Common dimensions include:

- OS family: Windows, macOS, Linux, or mobile platforms.
- Supported OS versions or those used in deployment.
- CPU architecture such as x64 or ARM64 when artifacts or dependencies differ.
- Distributions or container images for Linux-hosted services.
- Locale and timezone when handling date formatting, sorting, or multilingual content.

Prioritize operating systems covered by support commitments or significant usage share. For containerized backends, base image version and system libraries are usually more directly meaningful than the host machine name.

### 2.3. JDK and JVM

For Java applications, distinguish three pieces of information:

| Information | Question to Answer | Examples |
|---|---|---|
| Build JDK | Which toolchain compiled the source code? | JDK pinned in the build pipeline |
| Runtime JVM/JDK | Which runtime executes the artifact? | JVM in test or production environments |
| Target bytecode level | Which Java version was the artifact built to run on? | `--release` or corresponding target setting |

A project can compile with a newer JDK while producing bytecode compatible with an older runtime. Thus, simply stating "tested on Java 17" is insufficient without knowing whether it was the compile JDK or runtime JVM. Test the runtime versions the product commits to support, especially when changing libraries, compiler plugins, module systems, garbage collectors, or Java APIs.

Not every test needs a JDK dimension. UI tests running in a browser may not depend on the JDK if the backend is deployed independently. JVM unit or integration tests need the runtime dimension. When a scenario genuinely tests client, service, and runtime together, specify relationships among components instead of multiplying every JDK version by every browser.

### 2.4. Application Configuration

Application configuration is an often-overlooked dimension because many values do not appear in environment names. A profile or feature flag can alter execution paths, permissions, integrations, and data. Factors that may need verification include:

- Profiles such as `development`, `staging`, or `production-like`.
- Feature flags toggled on/off for new features or alternative paths.
- Authentication and authorization modes.
- Locale, timezone, currency format, or deployment region.
- Database schema version and migration state.
- Cache enabled/disabled, cache level, or invalidation strategy.
- Real, sandbox, mock, or stub integration mode.
- Parameters affecting timeouts, retries, concurrency, or resource limits.

Do not put secrets such as passwords, access tokens, private keys, or connection strings with credentials into the matrix or logs. Record only configuration names, non-sensitive values, or safe references to the secret store.

## 3. Building the Baseline Matrix

The baseline matrix describes support scope and selected values for testing. First, gather inputs from product requirements, platform support documentation, usage data, deployment architecture, dependencies, and defect history.

Recommended process:

1. **Define test objectives.** Clarify whether testing UI compatibility, runtime compatibility, integration, or the entire system.
2. **List environment dimensions.** Select browsers, OSes, JDKs, and configurations affecting that objective.
3. **Record supported values.** Use product support policies and deployment info as baselines; note minimum, recommended, and under-evaluation versions.
4. **Identify constraints.** For instance, a browser version supports only certain OSes; a JDK is used only with a specific profile or runtime; a feature flag exists only from a certain app version onward.
5. **Choose coverage level.** Decide which combinations need full testing, which use pairwise or representative sampling, and which do not apply.
6. **Assign test types and priority.** Run smoke across all selected combinations, regression on key combinations, and deep testing on high-risk combinations.
7. **Assign version and owner.** Every matrix needs a version, review date, data source, and accountable updater.

### 3.1. Example Dimension Matrix

Suppose a product has a hypothetical support scope as follows. Values in the table illustrate recording format only, not version recommendations for any specific product.

| Dimension | Selected Values | Rationale |
|---|---|---|
| Browser | Chromium-based, Firefox, WebKit-based | Cover different engines within support scope |
| OS for browser | Windows, macOS, Linux | Verify desktop platform differences |
| Backend JDK runtime | JDK 17, JDK 21 | Two runtimes hypothetically supported by the product |
| Feature flag | `new_checkout=false`, `new_checkout=true` | Verify old and new processing paths |
| App profile | `staging`, `production-like` | Verify impactful deployment configurations |

Multiplying all values yields `3 × 3 × 2 × 2 × 2 = 72` combinations. However, 72 is not necessarily the number of combinations to run. Browser and OS may be tested at the UI layer; JDK and profile at the backend layer; feature flags enabled only in relevant flows. Separating by test layer avoids creating meaningless combinations.

### 3.2. Distinguishing Valid Combinations from Not Applicable Combinations

Not all dimension values can be combined. For example, a browser version no longer supports an old OS; an ARM64 architecture lacks a suitable runner image; or a feature flag does not exist in the running application version. The matrix must record constraints so those combinations are not mistaken for missed tests.

Classification should use clear statuses:

- **Required:** combination mandated for testing by support policy or risk.
- **Selected:** combination selected in the current campaign.
- **Not applicable:** the dimension is irrelevant to the test type or the combination is architecturally invalid.
- **Unsupported:** the product does not commit to supporting that combination; boundary checks may be needed if specified by product requirements.
- **Unavailable:** valid combination currently lacking runners, licenses, devices, or environments to execute.

Do not use `Not applicable` to hide resource shortages. `Unavailable` must be reported as an execution gap with impact and mitigation plans.

## 4. Choosing Coverage Without Creating Combinatorial Explosion

With many dimensions and values per dimension, combinations grow rapidly. With `n` dimensions having `v_1, v_2, ..., v_n` values respectively, total full combinations are:

\[
N = \prod_{i=1}^{n} v_i
\]

Full Cartesian testing is useful when dimensions are few, every combination matters, or multi-factor interaction risk is high. For large matrices, teams need a justified sampling strategy.

### 4.1. Full Coverage

Select all valid combinations when:

- The number of combinations is small and resources are sufficient.
- Every combination represents a supported deployment configuration.
- Multi-dimensional interaction bugs carry severe consequences.
- Changes deeply affect foundational layers or runtimes.

For example, when upgrading the JDK for a core service with only two supported runtimes and a few deployment profiles, running all backend combinations may be reasonable.

### 4.2. Pairwise Coverage

Pairwise testing selects a set of combinations such that every pair of values across any two dimensions appears at least once, within valid constraints. This is useful when many defects stem from two-factor interactions, such as browser and OS, JDK and profile, or feature flag and auth mode.

Pairwise reduces run count compared to full coverage, yet **does not guarantee detecting bugs dependent on three or more dimensions**. If a defect could surface only when a specific browser, OS, and feature flag coincide, explicitly add that risky combination or use higher coverage.

### 4.3. Risk-Based Combination Selection

Prioritize combinations based on:

- Actual user share or traffic volume.
- Support commitments and platform criticality.
- Scope of changes in the current release.
- Defect history by browser, OS, JDK, or configuration.
- Integration complexity and novelty.
- Impact if the combination fails in production.

A low-usage combination may still need high priority if tied to critical features, sensitive data, or platforms used by major customers.

### 4.4. Boundary Testing and Special Combinations

Beyond representative combinations, choose boundary cases: lowest supported OS version, lowest JDK runtime, newest browser under evaluation, distinct locales, timezones crossing day boundaries, toggled feature flags, and short or long timeout settings. These cases often expose compatibility bugs missed by common combinations.

## 5. Example Matrix Design by Test Layer

A useful matrix can be split by layer so each combination has clear meaning. The example below describes a system with a web frontend and a Java backend.

### 5.1. Web UI Test Matrix

| ID | Browser | OS | Viewport | App Configuration | Test Level |
|---|---|---|---|---|---|
| UI-01 | Chromium-based | Windows | Desktop | `new_checkout=false` | Smoke + core regression |
| UI-02 | Firefox | Windows | Desktop | `new_checkout=true` | Smoke + checkout flow |
| UI-03 | WebKit-based | macOS | Desktop | `new_checkout=true` | Smoke + checkout flow |
| UI-04 | Chromium-based | Linux | Desktop | `new_checkout=true` | Smoke |
| UI-05 | Supported mobile browser | Appropriate iOS or Android | Mobile | `new_checkout=true` | Responsive + checkout |

The list above is an illustrative risk-selected combination set. In real implementations, record exact browser and OS versions, devices or runners used, and why each combination was chosen.

### 5.2. Java Backend Test Matrix

| ID | Compile JDK | Runtime JVM | OS/Runtime Image | Profile | Feature Flag |
|---|---|---|---|---|---|
| BE-01 | Pinned build JDK | JDK 17 | Pinned Linux x64 image | `staging` | Off |
| BE-02 | Pinned build JDK | JDK 17 | Pinned Linux x64 image | `staging` | On |
| BE-03 | Pinned build JDK | JDK 21 | Pinned Linux x64 image | `staging` | Off |
| BE-04 | Pinned build JDK | JDK 21 | Pinned Linux ARM64 image | `production-like` | On |

This matrix clarifies which runtimes were tested and which configurations were applied. If the project compiles separately for each JDK, add a dimension or field recording the corresponding compile JDK. If an artifact is built once and executed on multiple JVMs, record the digest of the same artifact to compare runtime behavior.

### 5.3. Do Not Couple Unrelated Dimensions

Frontend tests typically verify browser/OS compatibility against a fixed deployed backend. Backend tests typically verify JDK/OS/profile without running across every browser. Create combined frontend-and-backend matrices only when the goal is end-to-end integration or when backend configuration actually alters display behavior that tests verify.

For example, if a UI run only needs a fixed staging backend, record the backend build ID and configuration in the run's metadata. There is no need to multiply every browser by every JDK if those backend runtimes are already verified in a separate integration test suite.

## 6. Storing the Matrix as Reproducible Configuration

The matrix should be stored in a format that can be version-controlled, reviewed, and consumed directly in pipelines. Configuration must distinguish selected values from exclusion constraints while retaining actual runtime version details.

Illustrative YAML structure example:

```yaml
matrix:
  id: "web-compatibility"
  revision: 3
  owner: "quality-engineering"
  reviewed_at: "2026-12-11"
  dimensions:
    browser:
      - "chromium-stable"
      - "firefox-supported"
      - "webkit-supported"
    os:
      - "windows-supported"
      - "macos-supported"
      - "linux-supported"
    app_profile:
      - "staging"
      - "production-like"
    feature_flags:
      new_checkout:
        - false
        - true
  strategy:
    coverage: "pairwise-plus-risk"
    required_cases:
      - "UI-01"
      - "UI-03"
  constraints:
    - "Only select browsers and OSes in the current support matrix"
    - "Do not run feature flag if application version does not declare the flag"
```

This is a reference structure, not a standard schema for any specific tool. Labels like `chromium-stable` must be resolved into exact versions before or during execution and recorded in the report. Saving only dynamic labels can prevent the team from reproducing results after browsers auto-update.

An execution record should contain at least:

- Matrix ID and revision.
- Test Run ID, start/end timestamps, and result.
- Application version, Build ID, source revision, and artifact digest.
- Browser name/version/engine and execution mode.
- OS version, architecture, runner, or container image digest.
- JDK build/runtime versions and target bytecode level when relevant.
- Resolved profile, feature flags, and non-sensitive configuration.
- Test suite, shard/worker, test data, or fixture version.
- Logs, screenshots, videos, reports, and related defect links.

## 7. Organizing Matrix Execution in CI/CD

CI/CD can execute matrices via jobs, shards, or workers. Each job receives a specific combination and writes that combination's metadata into its results. Organization must avoid unrecorded dynamic configurations or letting jobs mutate one another's state.

### 7.1. Creating Jobs per Selected Combination

A pipeline can receive the list of selected combinations from the matrix file or a planning step. Each job must:

1. Provision a runner or container matching the OS/architecture.
2. Install or select the exact browser and JDK per the combination.
3. Deploy or connect to the identified application artifact.
4. Apply the profile and feature flags recorded in the matrix.
5. Run the assigned test group and collect evidence.
6. Output resolved metadata alongside job results.

Illustrative pipeline configuration example:

```yaml
jobs:
  ui_chromium_windows:
    matrix_case: "UI-01"
    runner: "windows-supported"
    browser: "chromium"
    browser_version: "pinned-by-runner-image"
    app_profile: "staging"
    new_checkout: false
    test_command: "run-ui-tests --suite smoke-regression"

  ui_webkit_macos:
    matrix_case: "UI-03"
    runner: "macos-supported"
    browser: "webkit"
    browser_version: "pinned-by-runner-image"
    app_profile: "staging"
    new_checkout: true
    test_command: "run-ui-tests --suite checkout"
```

These keys only illustrate the concept; actual syntax must follow the project's CI system and runner management setup. If runner images pin browser versions, record the image digest or installed browser version in artifact reports.

### 7.2. Managing Resources and Data Across Jobs

Each job should use its own data namespace or isolatable fixtures. Avoid letting two jobs update the same account, use the same order, or write to a fixed-name report file. If an environment does not support concurrent jobs, declare concurrency limits or time-bounded locks.

Jobs must detect when an environment is not ready. Health checks, application version checks, and feature flag verification should run before main tests. If a combination cannot execute due to missing runners or devices, record status `unavailable` and the reason; do not silently omit the combination from the report.

### 7.3. Separating Smoke, Regression, and Deep Testing

Full regression does not need to run on every combination on every commit. A common strategy is:

- Pull request: smoke and critical tests on a fast, representative set of combinations.
- Integration build: broader regression across prioritized browsers, OSes, and runtimes.
- Nightly or pre-release: pairwise or full matrix based on risk plus deep compatibility testing.
- When one dimension changes: expand combinations tied to that dimension and potentially affected interactions.

Coverage level must align with the project's quality policy. If a required combination did not run, quality gates must reflect that gap according to agreed rules.

## 8. Reading and Analyzing Results by Combination

Do not aggregate all jobs into a single pass rate while discarding environment dimensions. A defect appearing on only one browser or JDK can be masked when other combinations pass.

When failures occur, analyze in order:

1. Confirm the actual combination using job metadata; do not rely solely on the job name.
2. Confirm artifacts, configuration, runner images, and data match the baseline.
3. Determine whether the failure reproduces on the same combination and test.
4. Compare with another combination differing by only one dimension to isolate the relevant factor.
5. Inspect logs, screenshots, browser console, JVM logs, system logs, and resolved configuration.
6. Classify as product defect, environment error, configuration error, test defect, or blocker before counting results.
7. Create a defect or link the issue to the Matrix ID, Test Run ID, and specific combination.

If a test fails on one combination yet passes on another, do not immediately conclude the browser or JDK is the cause. The job may have used different data, different artifacts, different feature flags, or different runner images. Compare metadata before attributing cause.

### 8.1. Controlled Comparisons

To isolate the failing factor, choose two runs differing in only one dimension when possible. For instance, keep the same artifact, data, OS, and profile while switching the JVM from version A to B. If results consistently change, evidence supports a runtime-related hypothesis. With pairwise matrices, several other dimensions may change simultaneously; when investigating a specific defect, run controlled confirmation combinations.

### 8.2. Coverage Reporting

Reports should display:

- Counts of required, selected, executed, passed, failed, blocked, and unavailable combinations.
- Unexecuted combinations with reasons.
- Coverage by dimension: browser, OS, JDK, and configuration.
- Value pairs covered by pairwise if using that strategy.
- Fully tested high-risk combinations.
- Defects grouped by combination or environment dimension.
- Matrix revision and report generation timestamp.

For example, if 18 combinations were selected, 16 ran, 15 passed, and 1 failed, the report must explicitly state that the remaining two combinations were `unavailable` or `blocked`. Do not describe the campaign as "100% compatible" merely because 15 combinations passed.

## 9. Managing Matrix Changes

An environment matrix is not a write-once document. Browsers, OSes, JDKs, runner images, and application configurations all have lifecycles. When new platforms gain support or old ones reach end-of-support, the matrix must be updated in a controlled manner.

Review the matrix when:

- The product adds or drops a platform from its support policy.
- Browsers or OSes ship new releases affecting users.
- The project upgrades JDK, compiler, build tools, or foundational libraries.
- Container base images, CPU architectures, or deployment services change.
- New feature flags, profiles, auth modes, or integrations are added.
- Defects show that a previously untested combination carries significant risk.
- Runners, devices, licenses, or environment providers change.

Each edit should record the author, reason, effective date, and added/removed combinations. When removing a combination, verify that support policy changed or a risk-acceptance decision was made; do not delete it simply because that combination is hard to run.

When upgrading browser or JDK versions, test on a representative subset first, then expand by risk. Retain older versions during transition periods if the product still commits to supporting them. For runner images, update digests and re-verify installed tools to prevent unexpected changes.

## 10. Common Pitfalls and Prevention

| Pitfall | Consequence | Prevention |
|---|---|---|
| Recording only browser name, not version | Cannot reproduce defect after browser auto-updates | Save actual version and runner image/digest |
| Confusing compile JDK with runtime JVM | Misses runtime or bytecode compatibility defects | Record build JDK, runtime JDK, and target bytecode separately |
| Multiplying every dimension into Cartesian product | Huge job count, many meaningless combinations | Split by test layer, use pairwise, and prioritize by risk |
| Using `latest` label as fixed configuration | Results change over time without traceability | Resolve dynamic labels and store used versions |
| Omitting feature flags or profiles | Unknown which processing paths were verified | Save resolved configuration in run metadata |
| Treating missing-runner combinations as not applicable | Reports conceal execution gaps | Distinguish `Not applicable` from `Unavailable` |
| Aggregating only suite-wide pass rate | Defects specific to one combination are hidden | Report results per dimension and per combination |
| Sharing data across jobs | Unstable results during parallel execution | Isolate namespaces, fixtures, and resources |
| Updating the matrix without recording revision | Cannot compare two campaigns | Version the matrix and store change history |

## 11. Pre-Run Matrix Checklist

- [ ] Objectives and test layers to cover are defined.
- [ ] Browsers, OSes, JDKs, and configurations with real impact are selected.
- [ ] Compile JDK, runtime JVM, and bytecode level are recorded separately when relevant.
- [ ] Supported values and constraints across dimensions are defined.
- [ ] Required, Selected, Not applicable, Unsupported, and Unavailable are distinguished.
- [ ] Full, pairwise, or risk-based coverage strategy is selected.
- [ ] Boundary and high-risk combinations needing dedicated verification are identified.
- [ ] Browser, OS, runner image, and dependency versions are pinned or recorded.
- [ ] Profiles, feature flags, and resolved configuration are recorded without exposing secrets.
- [ ] Data and resources are isolated across jobs.
- [ ] Collection of reports, logs, and evidence per combination is configured.
- [ ] Handling rules for failed, blocked, or unavailable combinations are defined.
- [ ] Matrix ID/revision and Test Run ID are attached to results.
- [ ] Matrix owner and next review date are identified.

A matrix of browsers, operating systems, JDKs, and application configurations adds value when each combination reflects an environment that genuinely needs verification and results are reproducible. Splitting by test layer, selecting risk-based coverage, and storing resolved metadata help teams control test execution costs while still catching critical compatibility defects in CI/CD.
