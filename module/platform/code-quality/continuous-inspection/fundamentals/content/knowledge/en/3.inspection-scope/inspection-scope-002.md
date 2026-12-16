# Distinguishing Production Code, Test Code, and Configuration Resources

A software project usually contains many kinds of files: code running inside the application, test code, configuration files, build scripts, deployment manifests, and test data. If all of them are put into the same analysis scope without classification, continuous inspection results can become misleading. Coverage may be calculated over the wrong set of code, maintainability warnings may come from fixtures or generated code, and critical deployment configurations may be skipped because the team excluded too broadly.

For continuous code quality inspection to be meaningful, the team must determine **which files belong to production code, which belong to test code, and which are configuration resources**. This classification governs how the analysis tool applies rules, aggregates coverage, duplication, and complexity, and presents issues. It also helps the team track new code quality accurately against the changes in a pull request.

## 1. Why distinguish inspection scopes?

The three file groups serve different purposes:

- **Production code** implements the behavior used by users, other systems, or operational processes.
- **Test code** sets up and verifies scenarios to prove software behavior meets requirements.
- **Configuration resources** declare how the application, environment, infrastructure, or pipeline is configured and operated.

All of them can contain defects and all require quality management, but not every metric applies in the same way. For instance, test coverage normally measures execution over production code; test files themselves should not be added to the denominator of production code coverage. Conversely, test code still needs review for readability, reliability, stability, and test data management.

Similarly, configuration files do not necessarily carry the same meaning as ordinary source code files. A YAML file may declare application settings, a CI pipeline, infrastructure permissions, or fixture data. Relying solely on the `.yml` extension makes misclassification easy. You must examine the file's actual role and how it is used.

Accurate classification helps:

1. Apply the right rule set and analyzer to each content type.
2. Calculate coverage on code that needs testing, avoiding denominator distortion.
3. Interpret duplication and complexity in the proper context.
4. Route warnings to the right owners, such as application developers, test authors, or infrastructure maintainers.
5. Build meaningful quality gates for new changes and avoid blocking pull requests on inappropriate metrics.

## 2. Identifying the three content groups

| Group | Primary purpose | Common examples | Inspection focus |
| --- | --- | --- | --- |
| Production code | Executes behavior of the product or service. | Controllers, API handlers, services, domain models, runtime libraries, application UI, workers, and background jobs. | Potential bugs, security, maintainability, complexity, duplication, and coverage produced by tests. |
| Test code | Verifies behavior and detects regressions. | Unit tests, integration tests, end-to-end tests, test helpers, mocks, stubs, and test harnesses. | Assertion clarity, independence, stability, reproducibility, and test structural quality. |
| Configuration resources | Declares how software or environments are configured. | YAML/JSON/TOML, application properties, feature flags, Dockerfiles, deployment manifests, Helm charts, Terraform, and CI configurations. | Valid values, secure configuration, least privilege, environment settings, secrets, deployability, and format-specific rules. |

This classification is based on **role**, not a fixed list of extensions. The same language can appear across multiple groups. A TypeScript file may be production UI code or a test; a YAML file may be deployment configuration or test input data.

### 2.1. Production code

Production code is the code packaged, deployed, or executed to deliver system functionality. It can run on servers, browsers, devices, batch environments, or background services.

Examples:

- APIs receiving requests and returning responses to clients.
- Functions calculating prices, applying policies, or handling business rules.
- Components for authentication, authorization, and data access.
- User interfaces displaying information and handling user interaction.
- Workers consuming messages from queues and executing background tasks.
- Internal libraries packaged with the application and invoked at runtime.

When analyzing production code, teams typically care about:

- **Correctness:** can execution paths produce wrong results, miss edge cases, or handle exceptions unsafely?
- **Security:** is input data validated, are permissions checked, and is sensitive information protected?
- **Maintainability:** are component names, structure, and responsibilities easy to understand and change?
- **Complexity:** does a function or component have too many branches, deep nesting, or too many responsibilities?
- **Duplication:** is the same business rule implemented repeatedly across multiple places?
- **Coverage:** are critical paths executed and verified by tests?

Not every file under a `src` directory is guaranteed to be production code. A project might place fixture-generation scripts or dev tools under `src/tools`. Conversely, production code sometimes lives in `functions`, `services`, `web`, or `packages`. Teams must identify roles and configure scope according to the repository's real layout.

### 2.2. Test code

Test code describes how to set up execution conditions and verify behavior. It may directly call production functions, spin up dependent services, generate test data, mock external systems, or drive a browser.

Common forms:

- **Unit tests:** test a function or small unit with controlled dependencies.
- **Integration tests:** test interactions across components, such as the application with a database or message broker.
- **End-to-end tests:** test user flows across multiple layers of the system.
- **Contract tests:** test agreements between services or between clients and APIs.
- **Test helpers and fixtures:** assist in creating objects, data, and environments for test cases.

Test code is also code that must be maintained. A test can have weak assertions, execution-order dependencies, flaky wall-clock timing, shared mutable state across cases, or hide bugs with overly broad mocks. Those issues reduce the reliability of CI feedback.

Therefore, you should not exclude all tests from static analysis by default. Tools can apply appropriate rules to test code, such as detecting ineffective assertions, overly complex tests, or unnecessary dependencies. However, when aggregating coverage for the product, separate test code from the measured source set so test code itself does not inflate application coverage.

Some metrics may be computed separately for test code or ignored by the tool depending on configuration. Teams need to verify how their tool handles test files, test coverage, duplication, and issues before setting quality gate thresholds.

### 2.3. Configuration resources

Configuration resources supply values and rules for the application or environment to operate. Contents can be simple declarations or significantly alter system behavior and security posture.

Examples:

- `application.yml`, `application.properties`, or equivalents declaring application settings.
- JSON/TOML files defining endpoints, feature flags, or runtime parameters.
- Pipeline YAML describing build, test, scan, and deploy jobs.
- Dockerfiles, Kubernetes manifests, and Helm charts describing deployment environments.
- Terraform or Infrastructure as Code configurations describing infrastructure resources and access permissions.
- Linter, formatter, compiler, and test runner configuration files.

These files can directly affect production behavior. A misconfiguration can open overly broad permissions, enable the wrong feature, point to the wrong service, deploy to the wrong environment, or bypass security checks. Therefore, "not production code" does not mean "needs no inspection."

However, source code coverage and complexity are usually unsuitable measures for purely declarative files. Instead, use schema validation, syntax checking, policy-as-code, configuration security analysis, secret scanning, and config validation in the target environment. Some configuration files embed expression languages or control logic; in those cases, format-specific rules may be needed.

Do not commit real secrets into the repository or analysis reports. Store configuration templates with dummy values or clearly documented environment variables; deployment systems should fetch secrets from an appropriate secret store. Template files still need scanning to prevent accidentally committing tokens, passwords, or access keys into source control.

## 3. Classifying by role, not only by directory or extension

Directory names and file extensions are useful signals, but not sufficient on their own. Before configuring the scanner, ask three questions:

1. Is this file packaged or executed to deliver product functionality?
2. Is this file used solely to construct, run, or verify tests?
3. Does this file declare how the application, pipeline, or infrastructure is configured?

If a file serves multiple roles, determine its primary role in the pipeline and establish a clear classification convention. For example, a helper library used in the real application is production code even if tests also import it. A mock server that only runs during tests is test code. A migration script executed during the release workflow may be operational code that must be analyzed as executable code; it should not be lumped with fixtures just because it sits in a `scripts` directory.

### An illustrative repository structure

```text
project/
  src/
    main/                 # Production code
      api/
      domain/
      services/
    test/                 # Test code
      unit/
      integration/
      fixtures/
  config/                 # Configuration resources
    application.yml
    feature-flags.json
  deploy/                 # Deployment and infrastructure configuration
    Dockerfile
    kubernetes/
    terraform/
  ci/                     # CI pipelines and scripts
  scripts/                # Must classify each script by role
  generated/              # Generated code
  vendor/                 # Vendored external dependencies
  build/                  # Build outputs
```

This is only an organizational example. A project may co-locate tests beside production code, such as `user.ts` and `user.test.ts` in the same directory. Any layout works as long as the scanner accurately distinguishes sources and tests, the team has clear conventions, and analysis results remain consistent.

### Commonly confused cases

| File or directory | Suggested classification | How to decide |
| --- | --- | --- |
| `src/main/OrderService.java` | Production code | Packaged and executed in the application. |
| `src/test/OrderServiceTest.java` | Test code | Sets up scenarios and verifies `OrderService`. |
| `testdata/orders.json` | Test data | Used only as test input; neither test code nor production runtime configuration. |
| `config/application.yml` | Configuration resource | Controls application behavior per environment. |
| `.github/workflows/ci.yml` | CI configuration | Controls build, test, and quality check pipelines. |
| `deploy/terraform/main.tf` | Infrastructure as Code | Describes infrastructure resources and permissions; requires appropriate checkers. |
| `scripts/release.py` | Operational code | Executes the release process; evaluate using rules for the script's language and risk. |
| `generated/ApiClient.java` | Generated code | Identify generation source and output validation; avoid recurring issues in code not edited directly. |
| `vendor/library/` | External dependency code | Usually excluded from team-owned code quality metrics; manage risk via dependency and license scanning. |

Note that fixture data is not equivalent to configuration. `orders.json` may contain input data for tests, whereas `application.yml` may decide application endpoints or feature flags. Both are structured data, yet their purposes and checks differ.

## 4. How does analysis scope affect metrics?

When classifying sources and tests, the tool can apply rules, compute metrics, and aggregate results across different file sets. Misconfiguration renders numbers meaningless even when the pipeline succeeds.

### 4.1. Coverage

Coverage answers the question: which parts of production code were executed during the test run? Coverage reports generated by the test runner typically record lines, statements, or branches of tested code. The analysis tool matches the report against the corresponding sources to calculate metrics.

If test files are mistaken for sources, or report paths do not match source paths, coverage results may be wrong or missing. If production code is excluded from scope, the denominator shrinks and the percentage can appear artificially higher than reality. If test code enters the denominator, the percentage can drop abnormally even when the product is well tested.

Verify three things: the measured production code set, the test set generating the report, and the mapping of the report back to the right source revision. Coverage does not replace meaningful assertions; a test that executes lines without verifying outcomes can generate coverage without proving correct behavior.

### 4.2. Duplication

Duplication indicates similar or repeated segments according to the tool's detection method. Duplicated production code can force a business rule to be edited in multiple places. Duplicated test code also carries maintenance cost, though tolerance and handling differ: sometimes similarly structured tests are reasonable, while other times helpers should reduce repetition without obscuring each test case's intent.

Large fixtures, generated code, or vendor libraries can spike duplication metrics without reflecting issues in team-written code. Decide whether to include these groups in the metric, document the reason, and maintain a consistent policy. Do not exclude all tests or all configurations just to lower the duplication percentage.

### 4.3. Complexity

Complexity is most useful when applied to control-flow logic maintained by humans. A business function with many conditional branches is a candidate for review; a JSON file holding only declarative values usually does not have comparable complexity meaning.

Test code can also become complex. A test containing extensive setup, conditionals, and assertions can be hard to understand or diagnose when it fails. However, interpreting test complexity must account for framework structure and helpers. For configuration resources, apply specialized rules for schemas, expressions, permissions, and values rather than mechanically imposing production-code complexity thresholds.

### 4.4. Issues and quality gates

Issues should be tied to file type and ownership scope. A bug in production logic may need to block merging; a bug in a test making it unreliable may also need addressing; a dangerous access permission configuration may require very high priority. Conversely, a style warning in a fixture may not carry the same impact as a warning in the payment flow.

Quality gates should check conditions aligned with project policy. For example, a new-code gate may require zero new critical issues in production code, coverage meeting a threshold on new production code, and mandatory configuration security checks passing. Conditions for test code and configuration resources can be evaluated via corresponding jobs or rule sets.

Do not assume every tool supports separate gates per file type. If the tool provides only a single combined outcome, design pipelines and reports so reviewers can still see the origin of any failing condition.

## 5. How to set up inspection scope

A practical workflow can be rolled out in the following steps:

### Step 1: Map the repository

List major directories and file groups. Mark which are production source, tests, configuration, operational scripts, fixture data, generated code, external dependencies, and build outputs. Consult component owners when directory names do not clearly show intent.

### Step 2: Define ownership and inspection goals

For each group, note the owning team, risks to detect, and suitable check types. Production code needs behavioral, security, and maintainability checks; test code needs test reliability checks; configuration needs schema, policy, and sensitive-value checks.

### Step 3: Declare sources and tests explicitly

In the scanner, declare the exact production code set and test code set using the mechanisms the tool supports. If tests sit beside sources, use patterns or metadata to recognize test files. Do not rely on a blanket rule like "all files in `src` are source" when the repository holds mixed content types.

### Step 4: Select analyzers for configuration resources

Identify which formats are supported by the primary analyzer and which need supplemental scanners. You can use schema validation for YAML/JSON, policy-as-code for infrastructure, secret scanning for sensitive data, and workflow checks for pipelines. Store outputs so CI can display them and block on severe policy violations.

### Step 5: Handle generated code, vendor, build outputs, and fixtures

Generated code, external libraries, and build outputs usually should not pollute quality metrics for code the team directly maintains. Decide how to exclude or analyze them separately based on editability and ownership. For generated code, inspect templates or generators and verify outputs are produced correctly. For dependencies, apply vulnerability, version, and license checks.

Fixtures need inspection by content: pure data fixtures may not require code-style analysis, but fixtures containing security configs or executable expressions need appropriate rules. Do not exclude an entire test data directory if it holds files with configuration risks.

### Step 6: Run a trial and reconcile results

Run analysis on a representative branch. Check counts of detected sources and tests, the list of excluded files, coverage, duplication, and issues. Pick a few known files to confirm they appear in the right group. If results differ from expectations, fix patterns or conventions before enforcing a mandatory quality gate.

### Step 7: Document conventions and maintain them

Document the classification scheme, owners, patterns, and exclusion rationales. When repository structure changes or new resource types are added, update configuration and re-verify. Conventions should be reviewed as part of build and CI changes because they directly affect quality gate outcomes.

## 6. Conceptual scope configuration example

The YAML snippet below illustrates how to describe file groups and inspection goals. This is an illustrative configuration, not the syntax of a specific scanner:

```yaml
inspection:
  product_code:
    paths:
      - src/main
      - web/src
    checks:
      - static_analysis
      - security_rules
      - coverage_from_tests

  test_code:
    paths:
      - src/test
      - web/**/*.test.ts
    checks:
      - test_code_quality
      - test_execution
    coverage_target: product_code

  configuration:
    paths:
      - config
      - deploy
      - .github/workflows
    checks:
      - syntax_and_schema
      - configuration_security
      - secret_detection

  separate_or_exclude_from_product_metrics:
    - generated
    - vendor
    - build
```

When translating this idea to a real tool, use the exact properties, patterns, and constraints of the deployed scanner version. For example, some tools have distinct properties for sources, tests, source exclusions, test inclusions, and coverage exclusions. These properties have different effects; excluding a file from coverage does not necessarily exclude it from issue analysis. Inspect scanner output to verify the actual effect of each setting.

## 7. Practical example: classifying a pull request change

Suppose a pull request adds invoice generation and updates service deployment. The changes include:

- `src/main/BillingService.ts`: calculates totals and taxes — production code.
- `src/test/BillingService.test.ts`: tests valid invoices, discounts, and boundary data — test code.
- `config/application.yml`: adds a feature toggle parameter — application configuration resource.
- `deploy/kubernetes/billing.yaml`: declares environment variables and service account permissions — deployment resource.
- `testdata/billing-cases.json`: input dataset — test fixture.

Inspection results should be read per group:

1. For `BillingService.ts`, review issues regarding billing logic, security, complexity, and test-generated coverage.
2. For `BillingService.test.ts`, check whether tests verify outcomes accurately, have order dependencies, and are sufficiently stable. Application coverage is recorded on `BillingService.ts`.
3. For `application.yml`, verify schema, default values, and whether environment toggles comply with policy.
4. For `billing.yaml`, check service account permissions, environment variables, and deployment settings with configuration rules or an appropriate IaC tool.
5. For `billing-cases.json`, verify the data matches the schema and contains no real sensitive data. Do not add this data into production code coverage.

Suppose tests pass but new-code coverage is only 68%, while the configuration scanner detects that the service account is granted broader permissions than needed. Both findings must be addressed along two tracks: add tests with assertions for missing business branches, and narrow deployment permissions. Only when all mandatory project conditions pass is the pull request ready to merge.

## 8. Common classification and configuration mistakes

**Putting test code into production sources:** coverage and quality metrics for production code become inaccurate. Declare a separate test scope and inspect the file list recognized by the scanner.

**Excluding all tests from analysis:** issues in test helpers or weak assertions go undetected. Keep tests in appropriate analysis while separating them from the production coverage denominator.

**Excluding all YAML/JSON:** pipelines, application configs, and deployment manifests may contain critical errors yet go unchecked. Classify by purpose and use format-capable scanners.

**Treating every script as production code:** scripts used only for development, testing, or releases have different purposes and owners. Determine where each script executes and evaluate according to actual risk.

**Overly broad exclusion patterns:** a pattern like `**/*.yml` can accidentally skip CI workflows or security configs. Review the excluded file list after every configuration change.

**Letting generated or vendor code clutter dashboards:** recurring issues in code not directly maintained by the team make prioritization harder. Separate or exclude them from appropriate metrics while inspecting generators and dependencies separately.

**Confusing coverage exclusions with analysis exclusions:** omitting a file from coverage does not necessarily omit it from static analysis. Before changing settings, identify which metric is targeted and verify reports after running.

**Not documenting exclusion reasons:** others will not know whether a directory was skipped because it is generated, holds dependencies, or is just data. Document scope, owner, and compensating risk controls.

## 9. Checklist to confirm inspection scope

Before enforcing scope configuration in required CI, confirm:

- [ ] Production code is properly detected, even when outside a familiar `src` directory.
- [ ] Test code is separated from production sources so coverage reflects production code accurately.
- [ ] Test code is still checked for issues affecting reliability and maintainability.
- [ ] Critical configuration resources are checked with format-appropriate rules or tools.
- [ ] Fixtures are distinguished from application configuration and contain no real sensitive data.
- [ ] Generated, vendor, and build outputs are handled under policies with clear rationales.
- [ ] Inclusion/exclusion patterns do not accidentally skip pipelines, security configs, or operational scripts.
- [ ] Coverage reports are generated from the exact commit and mapped to the right sources.
- [ ] Issues and metrics have been checked on a representative pull request before enforcing the quality gate.
- [ ] Classification conventions have an owner and are updated when the repository changes.

When the three content groups are accurately identified, continuous inspection provides feedback tailored to each file's role: production code is evaluated for behavior and maintainability, test code is evaluated for evidence reliability, and configuration resources are checked for validity and operational risk. Consequently, coverage, duplication, complexity, and issues become actionable data for deciding the quality of every change.
