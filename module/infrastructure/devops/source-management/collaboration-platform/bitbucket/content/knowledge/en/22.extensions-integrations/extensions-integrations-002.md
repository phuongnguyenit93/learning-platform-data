# Integrating Code Analysis, Testing, and Vulnerability Scanning Tools

> **Module:** `COLLABORATION_BITBUCKET` — organizing collaborative development through workspaces, Git repositories, permissions, branches, pull requests, and code review; combining merge checks, Bitbucket Pipelines, webhooks, runners, and security to manage code changes and releases as a team.  
> **Chapter:** Extensions and Integrations  
> **Scope:** **Bitbucket Cloud**, Bitbucket Pipelines, Marketplace/partner integrations, and the Code Insights REST API. Do not apply **Bitbucket Data Center** configurations verbatim. All accounts, repo names, URLs, PRs, findings, and logs illustrated in this lesson are **fictitious data**.  
> **Update note:** product/partner documentation, Pipelines Tests support, Marketplace permissions, plan pricing, and security scanners may change. Before adopting in production, always verify APIs, versions, licenses, and permissions against official documentation.

## Learning Objectives

After this lesson, you can:

1. Distinguish **lint/format**, **SAST**, **SCA**, **secret scanning**, **IaC scanning**, **container scanning**, **DAST**, automated testing, and coverage/SBOM evaluation.
2. Choose an integration approach: running a CLI in **Pipelines**, using a vetted **Pipe**, installing a **Marketplace App**, using services like **SonarQube Cloud/Snyk**, or connecting an external CI system via **REST API/commit status**.
3. Create quality and security checks for **pull requests** and protected branches without letting scanners use production credentials.
4. Configure **JUnit XML** output so Bitbucket Pipelines Tests displays results; distinguish test reporting from **Code Insights**.
5. Understand Code Insights **reports, annotations, commit SHA, reportId**, severity levels, file/line paths, report limits, and uploading via the Reports API.
6. Design clear **quality gates** and security gates: scan failure fails the build, status attaches to the right commit, and merge checks and branch restrictions enforce protection.
7. Audit Marketplace App permissions, API tokens/secrets, outbound network access, runners, and data-sharing before enabling an integration.
8. Analyze true findings, false positives, baselines/triage, and exceptions with owners, expiration dates, and evidence.
9. Diagnose non-running scans, missing JUnit output, missing PR reports, permission/API errors, scans running on stale SHAs, false "green" results, or direct pushes bypassing workflow.
10. Execute a safe integration lab with a checklist, runbook, evaluation criteria, and references.

## 1. Why Integrate Quality Tools into the PR Workflow?

A PR may compile successfully yet still:

- Contain faulty logic that fails unit/integration tests.
- Introduce a dependency with known vulnerabilities.
- Hard-code tokens/API keys.
- Introduce overly permissive Terraform/Kubernetes configurations.
- Pull a container base image with vulnerabilities.
- Construct dangerous queries or handle data unsafely.
- Exceed agreed regression/coverage thresholds.
- Fail static analysis/quality gate standards.

By integrating scanners and test runners into Bitbucket, teams can catch issues **before merging**, surface evidence right inside the PR context, and block changes when policy requires.

```mermaid
flowchart TD
    A["Developer creates PR / pushes commit"] --> B["Bitbucket Pipelines / External CI"]
    B --> C["Build, lint, unit & integration tests"]
    B --> D["SAST, SCA, secrets, IaC, container scan"]
    C --> E["JUnit XML / coverage"]
    D --> F["Findings + scanner report"]
    E --> G["Tests UI / artifacts"]
    F --> H["Code Insights / app / PR decoration"]
    C --> I["CI exit status / commit status"]
    D --> I
    G --> J["Reviewer inspects evidence"]
    H --> J
    I --> K["Merge checks on latest commit"]
    J --> K
    K --> L{"Meets policy?"}
    L -- "No" --> M["Fix code, dependency, or triage"]
    M --> A
    L -- "Yes" --> N["Controlled merge"]
```

**Not every arrow is automatic.** For example, running a scanner that outputs a JSON file does not mean Bitbucket automatically parses and displays the findings. You must explicitly configure the corresponding **integration, API/report upload, or parser/test artifacts**.

## 2. Tool Categories and the Questions They Answer

| Category | What does it analyze? | Example tools/libraries | Limitations to understand |
| --- | --- | --- | --- |
| **Formatter / lint** | Coding conventions, syntax errors, patterns, maintainability | ESLint, Checkstyle, Ruff, SpotBugs | Does not prove correct behavior or absence of vulnerabilities |
| **SAST** | Data flows/code patterns with security risks | Semgrep, SonarQube, CodeQL where workflow-supported | Has false positives/negatives; scoped by language and rules |
| **SCA** | Dependencies, lockfiles, advisories, licenses | Snyk Open Source, `npm audit`, OWASP Dependency-Check | Does not fully inspect custom code; advisories have lag |
| **Secret scanning** | Credentials with hard-coded patterns | Gitleaks, TruffleHog as configured | May miss obfuscated secrets; detection alone is insufficient without revocation |
| **IaC scanning** | Terraform/Kubernetes/Helm/Dockerfile misconfigurations | Checkov, Trivy config, tfsec per lifecycle | Effective permissions also depend on cloud policies |
| **Container/image scanning** | OS packages, application libs, image vulnerabilities | Trivy, Snyk Container, Grype | Accurate only for the scanned image **digest** at that point in time |
| **DAST** | Behavior of a running application via HTTP/UI | OWASP ZAP and appropriate scanners | Requires lab/staging target; risks generating traffic/side effects |
| **Unit tests** | Individual functions/modules | JUnit, pytest, Jest, Go test | Does not replace integration/system tests |
| **Integration/E2E tests** | DB/API/browser/service interactions | Testcontainers, Playwright, Cypress, REST tests | Prone to environment dependencies and flakiness |
| **Coverage** | Portion of code executed by tests | JaCoCo, coverage.py, Istanbul/nyc | High coverage does not equal high-quality tests |
| **SBOM/provenance** | Components/versions/build origin | CycloneDX, Syft, and appropriate signing tools | An SBOM is informational; it does not certify an artifact as safe |

Tool names are **reference choices**, not a preinstalled Bitbucket plugin list or a guarantee of version compatibility across every project.

### 2.1. Choosing by Threat Model

- Java API handling payments: unit/integration tests, dependency scan, SAST, secrets, container scan, API security tests.
- npm library: lint/test, dependency scan, license/SBOM, package publishing gate.
- Terraform/IaC: static config scan, least-privilege policy, and review of infrastructure changes.
- Containerized microservice: besides source scanning, **scan the built image** on the exact digest to be deployed.
- Public web product: DAST against **authorized staging**, never scan production unapproved.
- Monorepo: scope each subproject explicitly; do not treat scanning one directory as scanning the entire repo.

**Principle:** each scanner answers only one layer of questions. Never treat the "strongest tool" as proof that all bug classes have been checked.

## 3. Five Ways to Integrate into Bitbucket Cloud

| Mechanism | Starting point | Output | When it fits |
| --- | --- | --- | --- |
| **CLI in Pipelines** | `bitbucket-pipelines.yml` runs scanner/test commands | Exit code, logs, artifacts | Need exact control over version, commands, and gate |
| **Pipes** | `pipe: vendor/tool:<version>` inside `script` | Output defined by the pipe; may send reports | Want to reuse an approved Docker-based integration |
| **Marketplace App** | Workspace/App Marketplace + OAuth/permission grant | Panels, PR decoration, sync, autofix, vendor portal | Want long-term SaaS monitoring and integrated UI |
| **External CI** | Webhook/event to Jenkins, Bamboo, TeamCity… | Commit status, Code Insights report via API | Organization already runs external CI outside Bitbucket |
| **Code Insights REST API** | `PUT` report, `PUT/POST` annotations on **commit SHA** | Reports, metrics, file/line findings in PR | Building custom adapters or integrating scanners without plugins |

A single scanner can use **multiple mechanisms**: for instance, SonarQube Cloud uses Pipelines to run analysis and posts results to both SonarQube and the PR page; Snyk offers a Marketplace App plus optional scanning inside Pipelines.

### 3.1. What Are Pipes?

Per Atlassian, a Pipe is a **Docker image running a script** declared in Pipelines. A Pipe is not a special "Bitbucket permission"; the image and script inside are an **execution dependency** of your build.

```yaml
# General form; "vendor/security-tool:1.2.3" is a placeholder,
# with NO guarantee a real pipe with this name/version exists.
script:
  - pipe: vendor/security-tool:1.2.3
    variables:
      SCAN_MODE: "dependencies"
```

In real usage:

1. Find pipes from the **Bitbucket Pipes integrations** page or vendor docs.
2. Check publisher, source, version/tag, changelog, permissions, and network endpoints.
3. **Pin an approved version**; do not rely on `latest` when reproducibility matters.
4. Verify Docker service requirements, memory, architecture, and supported runner types.
5. Pass only necessary credentials via secured variables; never put values in YAML.
6. Verify the pipe's **fail/pass** policy and where results appear; do not assume every pipe includes a Code Insights adapter.

A syntactically valid pipe name that does not exist on the registry will still fail the pipeline.

### 3.2. A Marketplace App Is Not a Pipe

- An **App** is installed at the **workspace** or scope permitted by Atlassian/vendor; typically requires an admin granting OAuth/permission access.
- A **Pipe** is invoked at a **step** in YAML; the pipe's Docker image runs in the CI context.
- An App may read repo/PR metadata and transmit data to the vendor's cloud, requiring a data privacy/security review.
- A Pipe can read the workspace working tree and access secrets supplied to the step, requiring a supply-chain review.
- Installing an App **does not automatically** create a build step or scanner CLI; check the specific integration's documentation.

### 3.3. Distinguishing the Security Panel from All Security Tools

According to the official Bitbucket Cloud **Security** page, **Snyk** is the security provider Atlassian describes for the built-in Security experience. **This does not mean Bitbucket forbids other security tools**: you can run other scanners via Pipelines, Pipes, APIs, Apps, or external CI.

Avoid the false conclusion: "Bitbucket supports Snyk, so we cannot use SonarQube, Semgrep, Trivy, or custom scanners." What matters is the **integration mechanism** and supported features, not just the name on the Security tab.

## 4. Prerequisites and Permissions

### 4.1. Before Adding Any Scanner

- Correct Bitbucket Cloud repository, workspace, branch, and release target.
- Pipelines enabled if using CI-based integration; valid `bitbucket-pipelines.yml`.
- Responsible owners have appropriate repository/workspace permissions to edit YAML, variables, Apps, and merge checks.
- Scanner provider has a **license/account** or self-hosted instance matching the use case; never assume paid features are free.
- Explicit decision on **whether data may leave to third-party SaaS** (source, lockfiles, PR metadata, security findings).
- Principle of **running only reviewed code on runners/steps holding sensitive secrets**.
- Clear target for results: Tests UI, Code Insights, vendor dashboard, artifacts, or build logs.
- Defined policy thresholds: fail on test errors, critical SAST/secrets, high/critical dependencies, or an approved baseline.
- Defined owner and expiration process for creating exceptions.

### 4.2. Permissions by Operation

| Operation | Role typically required | Warning |
| --- | --- | --- |
| Enable Pipelines/edit settings/variables | Repo admin or delegated permission | YAML editors differ from settings editors |
| Edit `bitbucket-pipelines.yml` | Contributor with branch write and PR permissions | Branch restrictions and code review protect `main` |
| Install Snyk Security App from Marketplace | **Workspace admin** per Atlassian docs | Must review and approve the app permission screen |
| Create/rotate scanner tokens | Vendor account owner/security admin | Token scoped strictly to the needed repo/project/scanner |
| Configure SonarQube Cloud integration | Permissions on Bitbucket workspace and SonarQube org/project | OAuth grants and repo bindings must be controlled |
| Upload Code Insights from outside Pipelines | Token with appropriate repository permission and API scopes | Never use a workspace-wide admin token just to post reports |
| Set branch restrictions/merge checks | Repo/project/workspace admin depending on setting level | Premium required to enforce certain checks |
| View PR, Tests, build/reports | Users with repo read access and related feature permissions | Results may contain sensitive details |

**Do not promote everyone to workspace admin** just to run `npm audit`. Separate permissions for **installing Apps**, **editing YAML**, **viewing results**, and **approving merges**.

### 4.3. Secured Variables

For external scanner integrations, tokens can be placed in **Repository settings → Pipelines → Repository variables**, marked **Secured**. If a token should only be available during deployment, consider a deployment-scoped variable rather than a repository-scoped one—note that scanners running in a **PR step** will not automatically receive deployment variables.

Do not attach production secrets to a PR pipeline solely to run code quality checks. Source scanning can run with a token granted only **scan/report** permissions, without cloud deployment or production deletion privileges.

### 4.4. Risks When Scanning Fork PRs

PR code and pipeline configuration files may be controlled by external contributors. A command inside a PR can read environment variables exposed to the step. Depending on Bitbucket policies and PR type, secret availability varies; **never assume fork PRs receive secrets**, nor attempt to bypass such restrictions to simplify scanning.

For untrusted code:

- Run checks **without high-privilege secrets**.
- Use scanner backends that sync PRs independently or restricted token mechanisms where appropriate.
- Separate pools of self-hosted runners connected to sensitive internal networks from untrusted PRs.
- Do not supply repository-write tokens if the scanner only needs to read and report findings.
- Review test scripts for potential network exfiltration, not just scanner configs.

## 5. Baseline Pipeline: Lint, Test, and Dependency Audit

Example for a **Node.js lab repository** using `package-lock.json`, with `lint` and `test` scripts in `package.json`. This is a skeleton; before running, install proper dependencies and configure the test framework to output **JUnit XML** to `test-results/junit.xml`.

### 5.1. Example bitbucket-pipelines.yml

```yaml
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: Lint and unit tests
          caches:
            - node
          script:
            - npm ci
            - npm run lint
            - npm test
          artifacts:
            upload:
              - name: junit-results
                type: test-reports
                paths:
                  - test-results/*.xml

      - step:
          name: Check dependencies
          caches:
            - node
          script:
            - npm ci
            - npm audit --audit-level=high

  branches:
    main:
      - step:
          name: Verify main
          script:
            - npm ci
            - npm run lint
            - npm test
            - npm audit --audit-level=high
```

**Technical explanation:**

- `pull-requests: "**"` runs on supported PR patterns; verify build triggers align with your workflow and merge queue if used.
- A lint failure fails the step; never wrap with `npm run lint || true`.
- `npm audit --audit-level=high` applies a sample high+ policy; the tool can also fail due to network/registry/token/lockfile errors. **Do not assume every non-zero exit code means a vulnerability exists.**
- `artifacts.upload.type: test-reports` explicitly specifies **XML test artifacts**; the file must actually be produced by the test framework. Running `npm test` does not automatically produce JUnit XML without a configured reporter.
- Separating steps makes it clear whether failures occurred in lint/tests or dependencies; caches and parallelism can be optimized once constraints are understood.
- On fork PRs, ensure no repository-write or production secrets are present in these steps.
- The `main` branch also runs post-merge checks to catch environment drift, but **pre-merge** gating must rely on results for the latest PR/source commit.

### 5.2. Why Not Use `npm install` Arbitrarily?

`npm ci` reads the lockfile and fits CI by ensuring dependencies resolve strictly according to the lockfile. If a project has no lockfile, you cannot copy this example and expect it to run. For Java/Python/.NET, substitute the appropriate tools (`mvn test`, `pytest`, `dotnet test`) and their own dependency pinning/reporting mechanisms.

### 5.3. Limitations of `npm audit`

- Checks advisories by package ecosystem; it **does not** replace SAST.
- Results depend on the registry/advisory database and current lockfile.
- "Zero findings" does not equal "zero vulnerabilities."
- Distinguish tool/network errors from policy failures; both may fail CI closed, yet **require different remediation**.
- Depending on the product, distinguish production dependencies from development dependencies per the threat model; do not ignore devDependencies just to improve metrics.

## 6. Displaying Test Results with Pipelines Tests

Bitbucket Cloud provides **test reporting** for Pipelines. Per Atlassian documentation (at the check point), Tests management features are in **open beta** for Pipelines Standard/Premium; confirm specific availability in your workspace.

### 6.1. Test Reporting Is Not Automatically Code Insights

| What you produce | What Bitbucket does | What does **not** happen automatically |
| --- | --- | --- |
| **JUnit/Surefire XML** file in a supported location | Pipelines can detect test failures and show Tests/test history | Does not automatically create a **Code Insights report on the commit** |
| Code Insights report uploaded via API | Shows Reports section in PR/Pipelines plus metrics/annotations | Does not automatically flip a scanner's exit code to fail |
| Build/Pipelines failure | Build status may become FAILED on the commit | Does not automatically add line-by-line annotations |
| Vendor PR decoration | Displays quality gates/metrics per integration | Does not guarantee Bitbucket Premium merge enforcement is enabled |

Atlassian provides a KB explaining that **JUnit in Pipelines does not automatically update PR Code Insights reports per commit**; to show results in both places, separate integration/upload is required.

### 6.2. Generating JUnit XML

Framework examples:

| Stack | How to output XML |
| --- | --- |
| Maven + Surefire | `mvn test` typically generates `target/surefire-reports/*.xml` |
| Pytest | `pytest --junit-xml=test-results/junit.xml` |
| Jest | Add a JUnit reporter such as `jest-junit` and configure the output path |
| Playwright | Enable the `junit` reporter, outputting `test-results/junit.xml` |
| .NET | Use a JUnit test logger package and `dotnet test --logger junit` where compatible |
| Go test | Go does not emit JUnit XML by default; use a vetted converter/reporter |

Do not try renaming a plain-text log file to `.xml`. The XML must conform to the **JUnit/Surefire schema recognized by Bitbucket**.

### 6.3. Discovery Locations and Limits

Per Atlassian documentation, Pipelines searches for JUnit/Surefire XML in default directories such as:

```text
./**/surefire-reports/**/*.xml
./**/failsafe-reports/**/*.xml
./**/test-results/**/*.xml
./**/test-reports/**/*.xml
./**/TestResults/**/*.xml
```

The default scanner has a directory depth limit; if reports live elsewhere, declare `type: test-reports` under `artifacts.upload` with `paths`.

**Do not ignore depth limits:** if a report directory sits deeper than the default parser searches, Tests may not appear even though the file exists.

### 6.4. Reading Results

1. Go to repository → **Pipelines**, open the build run and relevant step.
2. View **Tests** or the failed-results section integrated into the log panel.
3. Cross-check test name, suite, stack trace, timestamp, and commit SHA.
4. If the Tests tab does not appear, verify there are **test failures** and the workspace/feature is eligible; UI varies by rollout.
5. Per Atlassian documentation, the failed-tests screen has a limit showing **only the first 100 failed results**; this is a display limit, **not** a cap of 100 executed tests.
6. If reviewers need reports directly inside the PR diff, use **Code Insights/separate integration** instead of relying solely on the Tests UI.

**Safety:** Test XML can contain stdout, stack traces, file paths, or sensitive data. Never place passwords, real user records, or request tokens into test reports/artifacts.

## 7. Integrating SonarQube Cloud for PR Quality Control

**SonarQube Cloud** is SonarSource's code quality/security analysis service with officially documented Bitbucket Cloud integration. Features/analysis types depend on the vendor's edition/plan/project setup.

### 7.1. Integration Flow

1. An authorized admin connects the **Bitbucket Cloud workspace** to the SonarQube Cloud organization via OAuth/integration.
2. Import the repository into SonarQube Cloud, or bind an existing project to the exact repository.
3. Choose a supported analysis mode: **automatic analysis** (if eligible), or **CI-based analysis** with the scanner in Pipelines.
4. Configure the **quality profile**, **quality gate**, and new-code criteria per policy.
5. If running via Pipelines, use **SonarScanner** per vendor documentation, a scan token with minimum scope, and the proper build context.
6. If PR decoration is desired, verify project binding and ensure PR analysis runs on the **latest commit/source branch**.
7. Open the Bitbucket PR to view the **quality gate / Code Insights report / SonarQube link** per configuration.
8. If policy requires blocking merges, ensure the scanner/build/commit status reflects **quality gate failure** and Bitbucket merge checks are **enforced**, rather than just looking at a red widget.

### 7.2. Quality Gate Policy Model

Sample team policy (not SonarQube defaults):

| Condition | Sample target | Action |
| --- | --- | --- |
| No blocker vulnerabilities on new code | 0 **verified** Critical findings | Fail policy |
| Unreviewed security hotspots | All hotspots have an owner/triage | Reviewer decides per policy |
| New code coverage | At least 80%, exceptions by risk/metadata | Warn or fail as agreed |
| Duplication on new code | Repo-defined threshold | Review |
| Quality Gate | PASS | Allowed to merge if other checks pass |

Do not treat "80% coverage" as universal truth for every repository; it is only an **illustrative policy**. A Critical finding may be a false positive, but approving an exception requires evidence and an accountable owner.

### 7.3. Key Limitations to Remember

- **SonarQube Cloud ≠ SonarQube Server**; OAuth setup, editions, and UI may differ.
- Scanning the main project without scanning PRs produces no findings report for new changes.
- PR decoration may display the quality gate while the build stays green if you do not wait for/enforce the gate result.
- SonarSource documentation notes limitations on **blocking merges via quality gates for monorepos**; check docs/versions when a repo holds multiple projects.
- If the vendor dashboard reports quality gate FAILED yet merging is still allowed, inspect **Bitbucket merge checks, branch restrictions, and commit statuses**, rather than merely rerunning the scanner.

Sources: [SonarQube Cloud — Bitbucket Cloud integration](https://docs.sonarsource.com/sonarqube-cloud/discovering-sonarcloud/integration-with-devops-platforms/bitbucket-cloud), [Setting up Bitbucket Cloud integration](https://docs.sonarsource.com/sonarqube-cloud/managing-your-projects/administering-your-projects/devops-platform-integration/bitbucket-cloud).

## 8. Integrating Snyk: Security App and CI Scanning

Atlassian currently describes **Snyk Security for Bitbucket Cloud** as the security provider integrated into the Security interface. Snyk can detect issues in open-source dependencies, application code, containers, and Infrastructure as Code depending on licensed features/plan.

### 8.1. Installing the Security App per Atlassian Docs

A user with **workspace admin** permissions performs:

1. Log in to Bitbucket Cloud and select the **correct workspace**.
2. Open **Workspace settings**.
3. Under **Apps and Features**, select **Marketplace** (labels may vary by UI).
4. Search for **Snyk Security for Bitbucket Cloud**.
5. Review the publisher, permission scopes, repository read access, PR metadata access, and data terms.
6. Select **Add** and inspect the **Review permissions** screen.
7. Select **Grant access** only after approval from the security/vendor owner.
8. Link to the Snyk organization per instructions and confirm monitored repositories.
9. Open the **Snyk/Security** section provided by the integration and verify the repository/project is analyzed.
10. Record the timestamp, approver, webhook/sync setup, and subscription limits/costs.

Per Atlassian docs, Snyk may have **trials** and separate plan policies; **do not** assume a Marketplace App labeled "Free to install" means all vendor scans/features are free.

### 8.2. Snyk in Pipelines

Some workflows support using the **Snyk Pipe or CLI** inside Pipelines to evaluate code and dependencies/images at build time. Before deploying:

- Check current vendor documentation and the **specific pipe/CLI version**.
- Match the right project/org to the repository; avoid logging findings from repo A into project B.
- Store the minimum-scope scanner token as a **Secured variable**, never in YAML.
- Define clear severity/license policies and a false-positive handling workflow.
- Check CLI exit codes for vulnerability detection versus **service connectivity loss**.
- If results must show on PRs, verify whether the App provides PR decoration/Code Insights in the current mode; do not assume a scan step creates annotations automatically.

### 8.3. A Scan Result Is Not Proof of Exploitability

An SCA finding may report a package version containing a CVE, yet real-world risk depends on exploitability, execution path, dependency usage, exposure, patch availability, and deployment context. Conversely, zero findings **does not prove the application is secure**. Triage processes and layered testing are required.

## 9. Integrating Other Scanners via CLI, Pipe, or External CI

Not every tool has a direct Marketplace App; scanners can run as standard commands in a pipeline.

### 9.1. Common Flows

| Scanner workflow | Input | Typical output | Bitbucket integration |
| --- | --- | --- | --- |
| ESLint/Checkstyle | Source code | CLI failures, JSON/XML | Pipelines exit code, formatter adapter |
| Semgrep/SonarScanner | Source + rule set | Findings, quality metrics | CI exit code, vendor portal, Code Insights if mapped |
| Gitleaks/secret scanner | Repository/commit changes | Candidate secrets | CI fail, restricted-access findings report |
| Trivy/Grype | Image **digest** or filesystem | CVEs, package list, JSON/SARIF report | CI fail, Code Insights adapter |
| Checkov/Trivy config | Terraform/K8s manifests | Misconfigurations | CI fail, file/path annotations |
| OWASP Dependency-Check | Dependency graph | CVE/license metadata, HTML/XML/JSON | CI fail and redacted artifact |
| OWASP ZAP | Staging URL + scope | DAST vulnerabilities/alerts | Controlled staging pipeline, restricted output |

**Do not claim** Bitbucket natively ingests formats like SARIF, CycloneDX, or scanner JSON and turns them into Code Insights. When a tool lacks an adapter, you must **transform/push to the REST API** using the schema Bitbucket supports.

### 9.2. Version Pinning and Update Rules

- Pin scanner versions or container digests vetted by your organization.
- Allow controlled vulnerability database updates; **pinning binaries** and **updating definitions/advisories** are two separate concerns.
- Inspect tool image/pipe contents, publishers, signatures, and changelogs.
- Never run arbitrary `curl https://example.org/install.sh | sh` in production CI.
- Record scanner version, rule version, and timestamp in reports for reproducibility.
- Scope false-positive suppressions by **file/rule/owner/expiry**; avoid disabling entire categories.

### 9.3. DAST Must Strictly Scope Targets

DAST can send large volumes of HTTP requests and even trigger state-changing actions. To scan safely:

1. Scan only **staging/lab endpoints** with explicit testing authorization.
2. Use test accounts with synthetic data, never real customer data.
3. Enforce allowed hosts, paths, rate limits, and timeouts.
4. Never scan production or out-of-scope domains just because a URL is public.
5. Separate DAST tokens from production tokens and prohibit arbitrary egress in scripts.
6. Maintain a plan to halt scans, roll back test data, and collect redacted logs.

## 10. Code Insights: Reports, Annotations, and Commit SHA

**Code Insights** is Bitbucket Cloud's mechanism for displaying **reports**, **annotations**, and metrics from third-party services or Pipelines. A report is **attached to a specific commit**, not a global field on a PR.

### 10.1. Distinguishing Three Data Layers

| Mechanism | Key attributes | Best for | Does not guarantee by itself |
| --- | --- | --- | --- |
| **Report** | `reportId`, title, report_type, result, details, metrics | Scan overview | Does not automatically fail the build |
| **Annotation** | `annotationId`/`external_id`, annotation_type, severity, path/line, summary | Issues at specific files/lines | Does not automatically block merge |
| **Commit build status** | key, state, URL, commit, refname | Build-based merge checks | Does not show detailed findings |
| **JUnit test report** | XML suite/case/failures | Tests UI | Does not automatically upload Code Insights |

### 10.2. Primary REST Endpoints

```text
PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit_sha}/reports/{reportId}
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit_sha}/reports
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit_sha}/reports/{reportId}

PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit_sha}/reports/{reportId}/annotations/{annotationId}
POST /2.0/repositories/{workspace}/{repo_slug}/commit/{commit_sha}/reports/{reportId}/annotations
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit_sha}/reports/{reportId}/annotations
```

Within an integration, keep `reportId` **stable**—such as `security-npm-audit` or `sonar-quality-gate`—for the **same report type**, avoiding generating a new timestamp-based `reportId` every run that clutters a commit with duplicate reports.

### 10.3. Illustrative Report Schema

```json
{
  "title": "Dependency security policy",
  "details": "Dependency scan completed for this commit; see CI logs for audit details.",
  "report_type": "SECURITY",
  "reporter": "Commerce CI",
  "result": "FAILED",
  "data": [
    {
      "title": "Policy passed?",
      "type": "BOOLEAN",
      "value": false
    },
    {
      "title": "High severity findings",
      "type": "NUMBER",
      "value": 2
    }
  ]
}
```

This payload is **illustrative only**. Values must come from real scanners; never fabricate finding counts in real reports. In the Code Insights REST API, `report_type` can be `SECURITY`, `COVERAGE`, `TEST`, or `BUG`; `result` can be `PASSED`, `FAILED`, or `PENDING` per the API reference.

**Limit note:** `data` holds summary fields shown in the report, capped at **a maximum of 10 elements** per Atlassian docs. Do not stuff thousands of findings into `data`; use annotations and link to a detailed reporting portal.

### 10.4. Illustrative Annotation

```json
{
  "annotation_type": "VULNERABILITY",
  "summary": "Potential hard-coded credential; verify with the security team.",
  "details": "Remove the credential from code and rotate if it was real.",
  "severity": "HIGH",
  "path": "src/config/example.js",
  "line": 42,
  "external_id": "scan-rule-123-src-config-line-42"
}
```

- `path` is the **relative file path in the repository at the scanned commit**.
- `line` must reflect a valid line; annotations appear in the diff when path and context match.
- `annotation_type` can be `VULNERABILITY`, `CODE_SMELL`, or `BUG`.
- Severity values documented in the API are `LOW`, `MEDIUM`, `HIGH`, and `CRITICAL`.
- `external_id` should be stable and collision-free so retries update the right finding.
- Never include secret values, customer data, or sensitive code snippets in `summary`/`details`.

**Atlassian limits:** a single report holds at most **1,000 annotations**; bulk POST can create/update up to **100 annotations per request**. If a scanner yields tens of thousands of findings, filter, prioritize, aggregate, and link to a portal; never silently truncate while pretending the results are complete.

### 10.5. Which Commit SHA Should Receive the Report?

**Use the commit actually scanned**, such as `BITBUCKET_COMMIT` inside a Pipelines build. For PR #42:

```text
Source branch commit A: aaaaaaaa
  -> scan FAILED; report attached to A

Developer pushes new commit B: bbbbbbbb
  -> must re-run scan and post report for B

If the PR now points to B:
  -> results on A do not prove B passed the quality/security gate
```

Do not arbitrarily grab **destination branch HEAD** when a PR build is scanning the **source commit**, and never update A's report and claim B is clean. For external CI, verify the real SHA from the checkout/worktree and webhook payload rather than relying on branch names, as branches move.

### 10.6. Viewing Reports in Bitbucket

1. Open the PR on the exact analyzed repository/commit.
2. Select **Reports** in the PR navigation bar or the Code Insights section on the right.
3. Open the report to inspect the result, metrics, and provider link.
4. In the diff, inspect file/line annotations if present; check annotation visibility toggles.
5. In **Pipelines**, open the build and select the reports count link when available.
6. If Reports is missing, verify whether the tool **actually uploaded**, the `commit SHA`, API permissions, and `reportId`.

Not every scanner finding appears **inline**: only annotations mapped accurately to files/diff lines per Code Insights rules appear in place.

## 11. Pushing Code Insights Reports from Bitbucket Pipelines

Atlassian documents that Pipelines provides an **internal proxy** at `http://localhost:29418` to call the Reports API without supplying an arbitrary API token in scripts. The proxy automatically injects authentication headers for supported requests.

### 11.1. Minimal PUT Example for a Lab Report

**Run this snippet only inside a Bitbucket Pipelines step on an authorized lab repository.** Do not run it from a laptop because the built-in proxy is absent.

```bash
#!/usr/bin/env bash
set -euo pipefail

# Variables provided automatically in a Bitbucket Pipelines step.
: "${BITBUCKET_WORKSPACE:?}"
: "${BITBUCKET_REPO_SLUG:?}"
: "${BITBUCKET_COMMIT:?}"

cat > /tmp/code-insights-lab.json <<'JSON'
{
  "title": "Security scan (training only)",
  "details": "Demonstration report for a test commit; no real security verdict.",
  "report_type": "SECURITY",
  "reporter": "Training CI",
  "result": "PENDING",
  "data": [
    {"title":"Training report","type":"BOOLEAN","value":true}
  ]
}
JSON

curl --fail --silent --show-error \
  --proxy "http://localhost:29418" \
  --request PUT \
  --header "Content-Type: application/json" \
  --data-binary @/tmp/code-insights-lab.json \
  "http://api.bitbucket.org/2.0/repositories/${BITBUCKET_WORKSPACE}/${BITBUCKET_REPO_SLUG}/commit/${BITBUCKET_COMMIT}/reports/training-security-demo"
```

**Security explanation:**

- `http://localhost:29418` is the **proxy provided by Bitbucket Pipelines**. The `http://api.bitbucket.org` URL in the example is the format Atlassian instructs to send **through the authenticated internal proxy**, **not** advice to disable TLS or use plain HTTP over the Internet. Outside Pipelines, use HTTPS and official authentication.
- If running inside a **custom Pipe container**, Atlassian documents the proxy endpoint as `host.docker.internal:29418`; verify runner/network support.
- The script **never passes tokens in URLs**, avoids `curl -v`, and does not log Authorization headers.
- The `PENDING` result is set intentionally because this is a **lab report**, not proof a scanner passed. Never use a fake report as a production quality gate.
- A failing pipeline where PUT never executes can leave the PR **without a report**. Design upload logic to run on both success and failure rather than assuming a later step always runs.

### 11.2. Code Insights Is Visibility Only

**Crucial:** generating a report with `"result":"FAILED"` **does not automatically make Bitbucket Cloud block merging**. There are three distinct responsibilities:

1. **Scanner** runs and determines policy pass/fail.
2. **Code Insights adapter** sends reports/annotations to the commit for reviewer visibility.
3. **CI build status** must be FAILED when policy fails; **merge checks** must be configured and enforced to block the PR when needed.

If you implement only step (2), a PR with a red report whose build remains **SUCCESSFUL** can still be merged under default policies. Do not confuse **Bitbucket Data Center** "Code Insights merge checks" settings with Cloud features your workspace may not have.

## 12. Advanced Example: `npm audit` → Code Insights → CI Gate

Below is a **lab repo** pattern combining all three layers: scanner, report, and build exit code. This is a **sample script for learners to add to a repository in a separate lab**; the author only creates Markdown documentation, not script files. Do not run in production without approval.

### 12.1. `bitbucket-pipelines.yml` Invoking the Script

```yaml
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: Dependency audit and Code Insights
          script:
            - npm ci
            - bash scripts/audit-and-report.sh
```

Prerequisites:

- Repo contains `package-lock.json` and `npm ci` succeeds.
- `scripts/audit-and-report.sh` exists and has been reviewed.
- Step runs in **Bitbucket Pipelines**, where the Code Insights proxy is supported.
- The PR branch has permissions and policies allowing the step to run; the script needs no production tokens.
- Connectivity to the npm registry is healthy and supply-chain policy is confirmed.

### 12.2. `scripts/audit-and-report.sh` (Sample)

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${BITBUCKET_WORKSPACE:?}"
: "${BITBUCKET_REPO_SLUG:?}"
: "${BITBUCKET_COMMIT:?}"

audit_result="FAILED"
policy_passed=false

# Do not enable set -x and do not send raw scanner output into Code Insights.
# Use an if block so the report still uploads even when npm audit exits non-zero.
if npm audit --audit-level=high > /tmp/npm-audit-run.log 2>&1; then
  audit_result="PASSED"
  policy_passed=true
else
  echo "Dependency audit did not pass or scanner could not complete." >&2
fi

cat > /tmp/audit-code-insights.json <<JSON
{
  "title": "Dependency security audit",
  "details": "npm audit policy high+; inspect the scan step for redacted diagnostics.",
  "report_type": "SECURITY",
  "reporter": "Commerce CI",
  "result": "${audit_result}",
  "data": [
    {
      "title": "Policy passed?",
      "type": "BOOLEAN",
      "value": ${policy_passed}
    }
  ]
}
JSON

# If the API upload fails, CI must also fail; never swallow errors.
curl --fail --silent --show-error \
  --proxy "http://localhost:29418" \
  --request PUT \
  --header "Content-Type: application/json" \
  --data-binary @/tmp/audit-code-insights.json \
  "http://api.bitbucket.org/2.0/repositories/${BITBUCKET_WORKSPACE}/${BITBUCKET_REPO_SLUG}/commit/${BITBUCKET_COMMIT}/reports/commerce-npm-audit"

# Important: a FAILED report must be paired with a failing exit code.
if [ "$audit_result" != "PASSED" ]; then
  echo "Dependency quality/security gate failed." >&2
  exit 1
fi

echo "Dependency gate passed."
```

### 12.3. Limitations of the Sample Script

- `npm audit` can exit non-zero due to **vulnerabilities** or **tool/network/registry errors**. This sample chooses **fail closed** with a neutral description; distinguishing causes requires parsing output/exit codes per npm's contract and team policy.
- The sample **does not auto-create annotations** because scanner output needs an adapter mapping findings to valid paths/lines. Fabricating annotations on non-existent files spreads false data.
- Do not publish `/tmp/npm-audit-run.log` containing dependency metadata as a public artifact. If logs are kept, redact and restrict access.
- Because the JSON uses only script-controlled enum values (`PASSED`/`FAILED`), this sample never interpolates untrusted scanner text directly into JSON. In real adapters, use a proper JSON serializer rather than string concatenation.
- With the same `reportId` on the same commit, **PUT updates** rather than creating duplicates; never use timestamps as IDs.
- When a new commit is pushed, `BITBUCKET_COMMIT` changes and the report attaches to the new commit.
- Even when the pipeline exits non-zero properly, verify **merge check enforcement** and branch restrictions to guarantee PR merging is blocked.
- If report upload fails, a non-zero exit code is essential to prevent a false "green build." If you want to log scan failures separately, separate failure categories clearly.

### 12.4. Adapter Script Test Matrix

Test these scenarios in the **lab repo**:

| Scenario | Expected report | Expected build |
| --- | --- | --- |
| `npm audit` PASS, REST PUT succeeds | PASSED | SUCCESSFUL |
| `npm audit` finds high+ policy error | FAILED | FAILED |
| npm registry unreachable | FAILED or dedicated scanner error | FAILED; do not treat as scan PASS |
| REST upload returns 401/403 | Report not updated | FAILED; check API proxy/scopes |
| REST upload returns 5xx | Report unconfirmed | FAILED/bounded retry if implemented |
| PR gets commit B after commit A | New report for B | Do not use A's old PASS build |
| Re-run same commit | Same `reportId` updated | Reflects current run result |

## 13. External CI and the Commit Status API

If scanners run outside Bitbucket Pipelines (Jenkins, Bamboo, an approved SaaS CI), send build statuses back to Bitbucket Cloud so reviewers see results on the commit.

### 13.1. Commit Status Endpoints

```text
POST /2.0/repositories/{workspace}/{repo_slug}/commit/{commit_sha}/statuses/build
PUT  /2.0/repositories/{workspace}/{repo_slug}/commit/{commit_sha}/statuses/build/{key}
GET  /2.0/repositories/{workspace}/{repo_slug}/commit/{commit_sha}/statuses
```

Sample payload (fictitious data):

```json
{
  "key": "SECURITY-SCAN",
  "state": "FAILED",
  "name": "Dependency security check",
  "description": "High severity dependency policy not met",
  "url": "https://ci.example.org/builds/lab-142",
  "refname": "feature/lab-security"
}
```

`refname` should be the source branch when displaying statuses on a pull request; Atlassian's API reference notes this. **Never use a fake build URL as real evidence**; publish statuses only after the job actually runs and produces a result.

### 13.2. Attaching the Right Commit SHA and Status Key

- Create/update statuses only for the SHA **actually scanned**.
- Keep `key` stable per scanner so `INPROGRESS → SUCCESSFUL/FAILED` updates track a single logical check rather than generating dozens of duplicate timestamped statuses.
- Supply the appropriate `refname` when external CI needs PR association.
- Update permissions have restrictions: Atlassian states only the **status creator** (or an authorized admin) can overwrite an existing status; use one consistent service identity.
- Never assume a green build on an old commit proves the latest PR commit is clean.
- Use exact scopes/tokens per the **Commit statuses REST API**; do not assume a Git SSH key works for HTTP APIs.

### 13.3. Reports and Statuses Can Coexist

```text
External CI:
  - runs scan on commit B
  - POST/PUT commit status FAILED for B
  - PUT Code Insights report FAILED for B
  - POST/PUT annotations for B
  - link to scan portal (access-controlled)

Bitbucket PR:
  - build status for merge checks
  - report/annotations for reviewers
  - commit B matches source HEAD
```

When only a Code Insights report exists without a commit status, reviewers have information, but **build-based gates will not see the scan outcome**.

## 14. Merge Gates: From Detection to Real Merge Blocking

### 14.1. Bitbucket Cloud Must Be Configured, Not Just the Scanner

Per [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/), Bitbucket Cloud can check:

- **Minimum number of successful builds for the last commit with no failed builds**.
- PR approvals per rule.
- Unresolved PR tasks.
- Other merge conditions per plan/branch settings.

On **Standard/Free**, some checks are **advisory/warnings**, meaning users can still merge. To **enforce blocking a merge when checks are unmet**, use the **Premium** feature `Prevent a merge with unresolved merge checks` and configure target branches properly.

### 14.2. Example `main` PR Policy

| Condition | Illustrative policy | Evidence |
| --- | --- | --- |
| Unit tests | PASS on **latest commit** | Pipeline/commit status |
| Lint | PASS | Pipeline/commit status |
| SAST/SCA/secrets | Within blocking thresholds | Scanner CI exit/status |
| Code Insights | Reports and annotations visible | Code review, not a gate by itself |
| Reviewer approval | Required approval count met | PR review state |
| PR tasks | Zero unresolved tasks | PR tasks |
| Branch restrictions | Block direct push/merge bypass | Repository branch permissions |
| Premium enforcement | Enabled when hard merge blocking is required | Merge settings per plan |

**Note:** "minimum number of successful builds" checks build count and state, **not a specific scanner name by default**. If multiple pipelines exist, design statuses/gates so a **security scan cannot be skipped** while another build satisfies the pass count. Consider consolidating required checks into a "gate pipeline" or using supported custom merge checks with an eligible license.

### 14.3. Direct Push Can Bypass PR Merge Checks

PR merge checks apply when **merging through a PR**. If someone can merge Git **locally** and push directly to the destination branch, Bitbucket may detect the PR as "MERGED" even though PR checks never passed. Atlassian has a KB covering this scenario. Therefore:

- Enable **branch restrictions** to block direct writes/merges to protected branches for most accounts.
- Limit service accounts/bots permitted to push.
- Run CI protecting the target branch and audit out-of-band pushes.
- Do not rely on "Prevent a merge..." alone if branch permissions permit bypass.
- With automation/merge queues, verify which commit and checks apply to the target.

### 14.4. Custom Merge Checks via Forge

Bitbucket Cloud also offers **custom merge checks** provided by Forge Apps, subject to separate license/permission requirements. These are **not** the same setting as **Bitbucket Data Center Code Insights merge checks**.

If an organization needs a gate checking an **exact report name**, high/critical annotation count, or complex policy:

1. Verify the current Forge App/Custom Merge Checks API supports the rule type.
2. Obtain workspace/project or repository admin approval to install/enable the check.
3. If required enforcement is needed, verify **Premium** and availability at the relevant level.
4. Design missing/pending/stale states to **fail closed**.
5. Test behavior when a PR gets a new commit, a scan fails, or the provider has an outage.

**Do not write guides claiming "Repository settings → Code Insights → Required report key" from Bitbucket Data Center exists on every Cloud repo.** That confuses the platforms.

### 14.5. Avoiding False Green Results

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `npm audit ... || true` | Build passes despite policy failure | Handle exit codes explicitly |
| Scan times out yet job returns 0 | Merge allowed without check | Fail closed/bounded retry |
| Code Insights FAILED, CI SUCCESSFUL | Reviewers see red yet build gate passes | Set build status per policy |
| Scanned commit A, PR is on commit B | B goes unchecked | Re-run on B, verify SHA |
| New `reportId` every run | Duplicate reports/hard to track | Stable `reportId` per scanner |
| JUnit XML exists but no Code Insights | Tests appear, PR Reports empty | Integrate separate report adapter |
| PR merge checks set to "suggest" only | Still mergeable | Premium enforcement and branch policy |
| Direct push to `main` allowed | Bypasses PR merge gate | Branch restrictions |
| No security scan yet 1 passing build exists | Build count doesn't prove full gate | Design composite gate/required logic |

## 15. Choosing Severity Thresholds, Baselines, and Exception Management

A scanner reporting hundreds of untriaged findings does not mean hundreds of exploitable vulnerabilities exist. Conversely, forcing every result to "warn only" just to keep pipelines green defeats the protection.

### 15.1. Recommended Tiered Policy

| Finding type | Illustrative handling | Owner |
| --- | --- | --- |
| **Real hard-coded secret** | Block merge; **revoke/rotate** immediately if exposed | Security + credential owner |
| **Critical exploitable dependency** | Block merge; fix/mitigate or approved exception | App owner + security |
| **High dependency finding** | Block or short SLA based on exposure and exploitability | Product security owner |
| **SAST High/Medium** | Review reachability, data flow, and false positives | Developer + reviewer |
| **IaC public exposure** | Block if opening production/public access against policy | Platform/security |
| **Container CVE on base image** | Check digest, patch availability, and exploitability | DevOps + app owner |
| **Failing tests** | Block merge; do not downgrade failed tests to warnings | Feature owner |
| **Flaky tests** | Triage, fix/time-boxed quarantine per policy | Test owner |
| **Coverage drop** | Compare new code + critical paths; avoid "chasing %" | Tech lead |
| **Info/Low** | Track in backlog with owner/expiry | Team owner |

This is an **illustrative policy**. It does not replace internal risk standards, security SLAs, or accountable human review.

### 15.2. Baselines and "New Code" Policy

In long-lived repositories, thousands of legacy findings can stall delivery. A workable strategy:

1. Record a **baseline at a specific commit** and timestamp.
2. Enforce a policy of "**no newly introduced** critical/high vulnerabilities in new code."
3. Create a backlog with owners/SLAs for existing findings and report trends.
4. Reject new exceptions lacking rationale and expiration dates.
5. Never mark an existing finding "fixed" simply by suppressing it or moving directories.
6. Check whether dependency updates turn an old finding into a **more exploitable** one.
7. Periodically tighten repository-wide thresholds as the backlog shrinks.

### 15.3. How to Manage Exceptions

A valid exception should capture:

| Field | Fictitious example |
| --- | --- |
| Scanner / rule / finding ID | `SCA-CVE-example` |
| Package/file/version | `example-lib 1.2.3` |
| Evidence | Access-controlled report link |
| Severity + reachability | High; vulnerable path is not called in current runtime |
| Why not fixed yet | Vendor patch not yet available |
| Mitigations | Network ACL, feature disabled |
| Owner | App security owner |
| Approver | Delegated security reviewer |
| Expiration | 30 days after approval date |
| Ticket | `SEC-LAB-42` |
| Closure criteria | Upgrade dependency or replace component |

**Do not** paste secrets or live exploit payloads into exception tickets. Reject `--ignore` across all rules merely because a scanner is slow or noisy.

### 15.4. "Fail Open" vs. "Fail Closed"

- **Fail closed:** scanner error/outage → build fails; appropriate for mandatory high-risk gates.
- **Fail open:** scanner error → warning, build continues; use only with **explicit policy approval** and compensating controls.
- **Warn-only:** records reports without blocking builds; suited for baseline measurement, does not protect releases.
- **Risk-based gate:** severity, package reachability, code diff, environment, and exceptions determine the action.

Never silently "fail open" using `|| true`, `continue-on-error`, or catching all exceptions to emit SUCCESSFUL. If degrading during a scanner outage is permitted, clearly surface **UNAVAILABLE/UNKNOWN** in dashboards and runbooks.

## 16. Supply Chain, Data, and Secrets Security When Installing Integrations

### 16.1. Every Scanner Is a Component with Access

A tool embedded in Pipelines can:

- Read checked-out source and dependency manifests.
- Read environment variables supplied to the step.
- Call HTTP endpoints allowed by network egress policy.
- Write files/artifacts and commit statuses.
- On self-hosted runners, reach private LAN/VPN networks inaccessible to cloud runners.

Consequently, a compromised security scanner can become an **exfiltration point**. Vetting tool sources, publishers, update policies, and permissions is a core part of DevSecOps.

### 16.2. Marketplace App and Pipe Due-Diligence Checklist

| Check | Question |
| --- | --- |
| Vendor identity | Is the publisher an authentic, trusted vendor? |
| Permissions | Does the App ask for read/write on all repos or only needed scopes? |
| Data flow | Where are source code, findings, and artifacts sent? Are residency/retention defined? |
| License | Are there scanner, seat, or usage fees beyond the Bitbucket plan? |
| Supply chain | Is the pipe/image version pinned? Are source, signatures, SBOM, or audits available? |
| Secret access | Does the CLI/pipe receive a read-scan-only token or production credentials? |
| Network | Which outbound domains are required? Does it transmit outside approved domains? |
| Lifecycle | When the App is removed, are vendor data/tokens revoked/deleted per contract? |
| Incident | Who responds to provider outages, data leaks, or compromised pipes? |
| Least privilege | Can access be scoped to a repo/branch/project instead of the whole workspace? |

**Do not assume an Atlassian-listed Marketplace App equals your organization approving its data permissions.** Admins must review consent screens, company policy, and data-processing terms.

### 16.3. Secured Variables Are Necessary but Insufficient

- Store scanner tokens in **secured variables**, never committed in YAML.
- Avoid `set -x`, `env`, `printenv`, and dumping process arguments.
- Never pass secrets in URL queries or npm CLI args likely to appear in logs.
- Never cache or upload artifacts containing `~/.npmrc`, `.aws/credentials`, cloud kubeconfigs, or scanner auth tokens.
- For fork PRs/untrusted code, isolate secrets and internal-network runners.
- Use expiring tokens and rotate/revoke on suspected exposure; never share production tokens across unrelated workspace admins.
- For external CI, never embed tokens in webhook payloads; use a separate secure auth channel.
- If a vendor supports OIDC/workload identity per policy, it can reduce static tokens, provided trust claims/environments are verified.

Secured-variable masking cannot stop a malicious script from reading and encoding a secret before exfiltrating it over the network.

### 16.4. Runner and Registry Integrations

| Runner type | Additional risks | Controls |
| --- | --- | --- |
| Atlassian-hosted | Vendor egress, secrets in CI | Minimal variables, domain/trust controls |
| Linux Docker self-hosted | Docker socket, image pulls, proxy, private LAN | Isolated runner pools, network ACLs, pinned images |
| Linux Shell self-hosted | Scripts execute directly on host | Narrow OS user permissions, workspace cleanup |
| Windows/macOS runners | Service identity, trust stores, host keys | Endpoint protection, access controls |
| External CI | API tokens, commit mapping | Stable service identity, repo scopes, auditing |

Never point scanners at production databases/endpoints simply because a self-hosted runner has a network route. In particular, DAST and integration tests must use **approved staging environments**.

## 17. Performance, Pipeline Organization, and Reproducibility

### 17.1. Preventing Runaway Build Times

A PR might run lint, unit tests, SAST, SCA, image scans, and DAST. Running everything sequentially can make feedback too slow. Split them into:

- **Fast PR checks:** lint, unit tests, secret scan, incremental SAST/SCA on changes.
- **PR full gate:** integration tests and required pre-merge scanners.
- **Main branch:** full post-merge scan, dependency graph/SBOM, baseline.
- **Scheduled:** rescans as CVE databases update, full staging DAST, container rescans.
- **Release candidate:** scan the built/signed image digest and verify policy before deploy.

**Do not** substitute a weekly scan for a mandatory PR check when the risk must be blocked at merge time.

### 17.2. Organizing Independent Steps

```mermaid
flowchart TD
    PR["PR source commit"] --> FAST["Lint + unit tests"]
    PR --> SAST["SAST + secrets"]
    PR --> SCA["Dependency audit / SCA"]
    PR --> CONFIG["IaC checks if applicable"]
    FAST --> GATE["Aggregate gate"]
    SAST --> GATE
    SCA --> GATE
    CONFIG --> GATE
    GATE --> RESULT{"Required checks passed?"}
    RESULT -- "No" --> FIX["Return feedback + findings to author"]
    RESULT -- "Yes" --> REVIEW["Reviewer + merge checks"]
```

Use parallel steps/stages where helpful, keeping in mind that **outputs from a parallel step are not available to concurrently running siblings**; if aggregation is needed, use artifacts/metadata after all steps finish and configure steps appropriately.

### 17.3. Cached Dependencies and Inconsistent Reports

- Caches speed up runs but never replace lockfiles and checksum validation.
- Scanner images/versions and rule databases should be recorded for reproducibility.
- SCA scanners need fresh advisory feeds; avoid stale database caches without verification.
- Monorepo path filters must identify which changes have global impact (shared libs, CI, Dockerfiles).
- For test artifacts, use distinct paths/filenames per step when overwrite risks exist.
- Full DAST scans require rate limits and isolated environments.
- Avoid `fail fast` dropping vital reports when policy requires collecting all findings; structure each scanner to upload results **even on failure**, followed by a clear final gate failure.

### 17.4. Useful Metrics—Not for Individual Performance Scoring

| Metric | What it reflects | Caveat |
| --- | --- | --- |
| PR scan coverage | % of PRs/source commits with required checks | Measure **missed scans** |
| Critical/high new findings | New findings on changes | Must be triaged; avoid double-counting |
| Time to detect | Time from push to feedback | Depends on queues/network |
| Time to remediate | Time to fix verified findings | Used for risk management, not individual blame |
| False-positive ratio | Quality of rules/triage | Do not use as an excuse to disable all rules |
| Test failure/flakiness | Test suite reliability | Separate flakiness from regressions |
| Report delivery failures | API report errors, missing/stale metadata | Catches "scan ran but PR shows nothing" |
| Merge bypass incidents | Direct pushes or missing required gates | Audits branch governance |

An increase in finding counts may indicate **better scanner detection or updated rule DBs**, not necessarily worse code. Maintain context when evaluating effectiveness.

## 18. Integration Troubleshooting Table

| Symptom | Common cause | Fix / verification |
| --- | --- | --- |
| App missing from menu | Not installed, missing workspace permissions, different plan/rollout | Workspace settings → Marketplace, admin check |
| Snyk installation denied | Not workspace admin or permissions unapproved | Review permissions, admin action |
| Snyk App installed but repo unscanned | Snyk org/project not linked or repo unselected | Check connector sync and vendor dashboard |
| SonarQube lacks PR decoration | Repo unbound, PR analysis not run, or misconfigured integration | SonarQube project binding, scan logs |
| Scanner has findings yet build stays green | Exit code swallowed/scan set to warn-only | Configure gate and exit policy |
| Scanner fails on network, report says "vulnerable" | Transport error conflated with findings | Separate scanner unavailable vs. policy failure |
| PR Reports empty | Code Insights not uploaded, wrong SHA, or missing permissions | PUT/GET reports on exact commit, `reportId` |
| Report appears on old commit | Used SHA from earlier build or destination branch | Latest `BITBUCKET_COMMIT`/source HEAD |
| Duplicate report lines | `reportId` changes by timestamp | Stable `reportId`, PUT updates |
| Annotations not inline | Path/line outside diff or annotation UI hidden | Check relative path, diff, settings |
| Annotation upload 400 | Invalid enum, schema, or >100 per bulk call | Check API reference and batch size |
| Report has 1,000+ annotations | Exceeds per-report limit | Summarize/prioritize findings, vendor link |
| Test results not shown | No XML, wrong path, or nested deeper than default | Configure reporter/`test-reports` artifacts |
| JUnit outputs plain text disguised as XML | Test reporter misconfigured | Emit valid JUnit/Surefire XML |
| Tests UI shows only 100 failed tests | UI display limit | Inspect full XML/logs with proper access |
| Tests show data but Code Insights empty | Two independent mechanisms | Use separate Reports API/adapter |
| Pipe `not found` | Name/version does not exist | Check pipes list and vendor docs |
| Pipe fails on Shell runner | Pipe requires Docker service, unsupported platform | Check runner compatibility |
| Scanner uses too much RAM | Large image/heap/layers, under-resourced runner | Tune limits, sizes, caching |
| Scanner cannot read source | Wrong clone depth/worktree/branch | Check checkout and scanner config |
| SCA fails due to missing lockfile | Project lacks generated/pinned lockfile | Choose supported package manager and lockfile |
| Scanner unusually reports 0 findings | Wrong paths/exclusions/disabled rules or silent failure | Check target paths, exit codes, rule versions |
| `npm audit` 401/429 | Registry credential/quota/network issue | Check npm registry, TLS, rate limits |
| Reports API from Pipelines 401/403 | Proxy misused, unsupported context, or permissions | Check local proxy and API contract |
| Reports API outside Pipelines 401 | Wrong credential or scopes | Token type, repo access, scopes |
| Reports API 400 | Bad JSON/schema/enum/path | Validate payload against API reference |
| Commit status missing in PR | Wrong SHA/`refname`/status key | Attach to source commit and PR source branch |
| Commit status cannot be overwritten | Different creator identity or key ownership | Use a consistent service identity |
| PR merges despite FAILED report | Build still SUCCESSFUL or gate unenforced | Emit FAILED status + Premium checks |
| PR merges before required checks pass | Direct push or wrong branch policy | Check branch restrictions and audit |
| Scans skipped on new PRs | Triggered only on `main`, no PR pipeline | Configure PR events, test fresh push |
| Scanner license expired | Vendor quota/trial ended | Renew/replace; apply fail policy |
| Critical finding ignored permanently | Exception lacks expiry/owner | Review suppressions, timeouts, and tickets |
| DAST breaks staging | Unbounded target/rate limit or unisolated test data | Stop scan, reduce scope, investigate |
| Vendor dashboard differs from Bitbucket | Sync lag, wrong SHA/branch, or partial API failure | Compare timelines, IDs, logs on both sides |
| `SCANNER_TOKEN` missing in PR | Fork restriction, wrong scope | Never expose prod secrets to PRs; adjust design safely |
| Scanner on internal runner times out | DNS/proxy/TLS or firewall | Test from the actual build container/runner |
| XML or scan output leaks data | Unredacted logs/artifacts | Revoke secrets, restrict/delete per policy |

### 18.1. Ordered Debugging Workflow

1. **Event:** did the PR/push genuinely trigger the pipeline or external CI?
2. **Checkout:** are the source commit SHA and branch inside the job accurate?
3. **Scanner:** did the tool run with the right paths, version, rules, and exit status?
4. **Result:** is this a real finding or a service/network/license failure?
5. **Artifact/report:** were JUnit XML or Code Insights JSON generated with valid schemas?
6. **Delivery:** did the API upload return HTTP 2xx for the right repository, SHA, and `reportId`?
7. **PR view:** do reports/annotations appear on the current commit and matching diff?
8. **Gate:** is the build status accurately FAILED/PASSED on the latest commit?
9. **Enforcement:** do merge checks/branch restrictions actually block the action?
10. **Security:** were any secrets, source data, or customer data sent to the wrong place?

**Do not** change rule thresholds, auth tokens, network egress, and merge settings all at once; change one layer with evidence and retest on a lab branch.

## 19. Case Study: `checkout-api` PR with a Dependency Vulnerability

### 19.1. Fictitious Context

```text
Workspace: acme-engineering
Repository: checkout-api-training
PR: #42 (feature/audit-lab -> main)
Initial source commit: aaaaaaaa
Stack: Node.js, npm + Jest/JUnit reporter
Checks: lint, unit tests, npm audit high+, SonarQube Cloud
Display tools: Pipelines Tests + Code Insights
Goal: Do not merge if required checks fail
```

### 19.2. Progression

| Stage | Evidence | Action |
| --- | --- | --- |
| PR #42 created | Pipeline scans commit `aaaaaaaa` | Create reports/commit status |
| Tests PASS | JUnit XML at `test-results/junit.xml` | Pipelines Tests displays |
| SCA detects High | `npm audit` exits non-zero | Adapter posts Code Insights FAILED |
| Bitbucket build FAILED | Build status on `aaaaaaaa` | Merge check warns/blocks per plan |
| Reviewer inspects report | Finding and scan portal link | Assign PR task to owner |
| Author updates dependency | New source commit `bbbbbbbb` | Re-test/re-scan on **B** |
| SCA + tests both PASS | Reports/commit statuses on `bbbbbbbb` | Reviewer verifies diff and policy |
| PR checks satisfied | Approvals/tasks/CI match commit | Controlled merge |
| Main branch build | Re-runs checks post-merge | Detects environment drift |
| Release candidate | Verify artifact digest/scan/version | Deploy staging, then production with approval |

**Never** carry `aaaaaaaa`'s report over to `bbbbbbbb` by renaming a branch or copying JSON. Commit B must be scanned itself, since the dependency tree/source code may have changed.

### 19.3. Common Failure Mode in the Case Study

**Scenario:** Code Insights shows FAILED on commit A, but after the author pushes B, the Pipelines trigger fails to fire and the PR still displays a SUCCESSFUL build from another branch.

Remediation:

1. Verify the PR's actual source HEAD is commit **B**.
2. Inspect Pipelines/commit statuses for B, ignoring A's results.
3. Confirm the **PR pipeline** triggered and the scanner ran without being skipped by a `condition`.
4. Reject merging when B's required security scan is **missing/pending** if policy requires it.
5. Verify Premium merge checks are **enforced** and branch restrictions prevent direct pushes.
6. Approve only after builds, reports, code review, and branch policy all align on B.

### 19.4. Lessons Learned

- **A nice dashboard is no substitute for policy.**
- **A green build does not prove every scanner ran.**
- **A red report does not create a gate by itself.**
- **A single CVE does not replace a full risk review.**
- **A clean scanner does not replace code review and behavioral testing.**

## 20. Integration Lab and Rubric

**Required environment:** an authorized Bitbucket Cloud lab repository; never use production tokens, customer code, or applications not approved for SaaS scanners. If licenses/App installation permissions are unavailable, complete the simulation/design parts and clearly mark untested steps.

### 20.1. Task A — Tool Selection

1. List lint, unit tests, SAST, SCA, secret scanning, IaC, container, and DAST.
2. For a Node.js API, select at least three necessary layers and explain what each detects.
3. Decide which layers run pre-merge, which run on a schedule, and which run pre-deploy.
4. Identify which tools require vendor licenses/accounts and data-sharing approval.
5. Do not treat SonarQube/Snyk, Code Insights, and Pipelines Tests as the same product.

### 20.2. Task B — Create a Lab Pipeline

1. Enable Pipelines on the lab repository (if authorized).
2. Create `bitbucket-pipelines.yml` on a lab branch with `npm ci`, lint, and tests.
3. Configure the test framework to emit **JUnit XML** to `test-results/junit.xml`.
4. Use `artifacts.upload.type: test-reports` when defining custom paths.
5. Add `npm audit --audit-level=high` in a security scan step.
6. Open a lab PR; confirm the build triggers on the right commit.
7. Intentionally introduce a **harmless test failure** to verify CI failure and the Tests UI.
8. Restore the test; verify the build turns PASS on the **latest commit**.
9. Never use `|| true` to prettify results.

### 20.3. Task C — Code Insights Lab

1. Review the structure of `PUT .../commit/{sha}/reports/{reportId}` and valid enum values.
2. Post a demo `PENDING` report on a lab commit; **never post a fake PASS**.
3. Verify upload via `GET` for the same commit/`reportId`.
4. Update the report using the same `reportId`; observe no duplicate entries are created.
5. If real, approved scanner findings exist, map one **non-sensitive** finding to a real path/line; never invent fake annotations.
6. Inspect Reports in the PR and the Pipelines reports section if available.
7. Use the sample `audit-and-report.sh` script when lab conditions permit, observing that the build fails when the scan fails.
8. Compare Code Insights reports, build statuses, and the JUnit Tests UI; explain the differences.

### 20.4. Task D — Merge Policy and Security Review

1. Configure branch protections for `main` in the lab repo within granted permissions.
2. Check the requirement for **successful builds on latest commit**.
3. If Premium is available, verify `Prevent a merge with unresolved merge checks` is enabled; otherwise mark **advisory only**.
4. Test a PR with a failing scan and record Merge button behavior: warning or blocked.
5. Push a new commit and verify the gate does not accept the old commit's result.
6. Verify direct push permissions; never attempt bypasses on production repositories.
7. Draft a sample exception with owner, expiry, risk rationale, and ticket.
8. Review App/pipe data access and where the scanner stores findings.

### 20.5. Lab Results Template

```text
Repository:
PR:
Source commit SHA:
Pipeline run:
Lint / test outcome:
JUnit XML location:
SAST/SCA/secret scan tool + version:
Scanner exit code:
Failure category (finding/network/config/license):
Code Insights reportId:
Code Insights result:
Annotations count:
Commit build status and key:
Bitbucket branch restriction:
Merge check advisory/enforced:
Credentials used (names only, no values):
Data-sharing approval:
Remediation / exception owner:
Final decision and verification timestamp:
```

### 20.6. Completion Criteria

| Criterion | Evidence |
| --- | --- |
| Right check types | Threat model and SAST/SCA/test classification documented |
| Valid pipeline | Correct YAML syntax, PR trigger working |
| Tests | Real JUnit XML present, Tests UI/logs verified |
| Scanner | Version/rules/targets explicit, no silent skips |
| Code Insights | Report attached to exact SHA, stable `reportId` |
| Annotations | Valid path/line/enums if present |
| Build gate | Scanner failure fails build per policy |
| Merge governance | Understands advisory vs. enforced and direct pushes |
| Secrets | No hardcoded/printed tokens, least-privilege scopes |
| Marketplace | App permissions and data flows reviewed |
| Triage | Distinguishes findings, false positives, and tool outages |
| Reproducibility | Tool versions, commits, timestamps recorded |
| Release readiness | Traceable chain: commit → build → report → artifact |

## 21. Self-Check Questions

1. Why do unit tests not replace SAST or SCA?
2. Does secret scanning detecting a credential guarantee the token has been revoked?
3. How does SAST differ from DAST in how evidence is gathered?
4. Should container scanning inspect the source branch or the **actual image digest to be deployed**?
5. Does a SARIF file automatically turn into Code Insights annotations?
6. How does a Pipe differ from a Marketplace App?
7. Why must a pipe's version/publisher be vetted?
8. Does "Snyk is the security provider in the Bitbucket Security UI" mean other scanners cannot be used?
9. Who typically has permission to install the Snyk App for a Bitbucket workspace?
10. Why might a SaaS scanner require data residency/privacy approval?
11. What besides vulnerabilities can cause `npm audit --audit-level=high` to return non-zero?
12. Why doesn't `npm test` emit JUnit XML by default?
13. Does Bitbucket Pipelines Tests automatically create per-commit Code Insights reports?
14. When test XML sits in a non-standard path, how should artifacts be declared?
15. Does Pipelines Tests showing only the first 100 failed tests mean CI only ran 100 tests?
16. Does a Code Insights report belong to a **PR ID** or a **commit SHA**?
17. Should a report's `reportId` stay fixed or change on every retry?
18. When a PR gets a new commit B after commit A, can A's PASS report be reused?
19. What is the maximum number of annotations per Code Insights report? What is the bulk limit per request?
20. Why should secret values never be placed in annotation summary/details?
21. In what context is the `localhost:29418` proxy used?
22. Does Code Insights `result: FAILED` automatically fail a Pipelines job?
23. How can a failing scanner with a green build let a PR merge?
24. What role does the Commit Status API play when using CI external to Bitbucket?
25. How does `refname` help when posting build statuses for a PR's source branch?
26. Why shouldn't two different identities overwrite the same status key?
27. How do advisory merge checks differ from Premium enforced checks?
28. Why are branch restrictions still needed even with Premium merge checks enabled?
29. Where should you investigate a RED Code Insights report paired with a GREEN build status?
30. What fields does a vulnerability exception need for auditability?
31. When a scanner loses network access, by what criteria do you choose fail open vs. fail closed?
32. Should an untrusted fork PR be given production cloud secrets for scanning?
33. Why should a dedicated staging/deployment target be selected for DAST?
34. When scanner output mismatches the commit, which metadata should be checked?
35. When running on a self-hosted runner, how do you test vendor connectivity without exposing credentials?

## 22. References

### Atlassian Bitbucket Cloud

- [Code insights](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/): Reports/annotations, PR/Pipelines views, internal proxy `localhost:29418`, and limits.
- [Bitbucket Cloud REST API — Reports](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/): PUT/GET reports, POST/PUT annotations, schemas/enums, and API scopes.
- [Bitbucket Cloud REST API — Commit statuses](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/): creating/updating statuses, SHA, `key`, and `refname`.
- [Get started with tests in Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/test-reporting-in-pipelines/): JUnit/Surefire XML, default paths, Test Results UI, and limits.
- [Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/): `artifacts.upload`, `type: test-reports`, shared/scoped artifacts.
- [Convert test reports into PR Code Insights](https://support.atlassian.com/bitbucket-cloud/kb/convert-bitbucket-pipeline-test-reports-into-pull-requests-code-insight-reports/): explains why JUnit Tests **do not automatically** create PR Code Insights.
- [Security providers](https://support.atlassian.com/bitbucket-cloud/docs/security/): Security integration featuring Snyk per official guidance.
- [Add and configure security with Snyk](https://support.atlassian.com/bitbucket-cloud/docs/add-and-configure-security-with-snyk/): workspace admin permissions, Marketplace, and permission grants.
- [What are pipes?](https://support.atlassian.com/bitbucket-cloud/docs/what-are-pipes/): Docker-based pipes, versioning, and YAML configuration.
- [Use pipes in Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/use-pipes-in-bitbucket-pipelines/): third-party CI/CD integration.
- [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): secured variables, scope, and data masking.
- [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): successful builds, reviews/tasks, warnings, and Premium enforcement.
- [Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): restricting direct pushes and branch privileges.
- [Set up and use custom merge checks](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/): Forge custom checks by license.
- [Why a PR is merged despite failing checks](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/): how direct merges/pushes can bypass PR checks.
- [Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): YAML syntax, PR/branch steps, and services.

### Analysis and Testing Tools

- [SonarQube Cloud — Bitbucket Cloud](https://docs.sonarsource.com/sonarqube-cloud/discovering-sonarcloud/integration-with-devops-platforms/bitbucket-cloud): OAuth/binding, PR analysis, quality gates, and decoration.
- [SonarQube Cloud — Bitbucket Pipelines](https://docs.sonarsource.com/sonarqube-cloud/analyzing-source-code/ci-based-analysis/bitbucket-pipelines-for-sonarcloud): integrating the CI scanner per version.
- [SonarQube Cloud — Quality gates](https://docs.sonarsource.com/sonarqube-cloud/standards/quality-gates): meaning of quality gates and evaluation conditions.
- [Snyk Security for Bitbucket Cloud (Marketplace)](https://marketplace.atlassian.com/apps/1229069/snyk-security-for-bitbucket-cloud): App capabilities and vendor details.
- [npm audit — CLI](https://docs.npmjs.com/cli/commands/npm-audit): severity thresholds/exit codes, security advisory output.
- [Pytest JUnit XML](https://docs.pytest.org/en/stable/how-to/output.html#creating-junitxml-format-files): emitting pytest reports in Python.
- [OWASP ZAP](https://www.zaproxy.org/docs/): DAST and controlled automated scanning principles.
- [CycloneDX](https://cyclonedx.org/): SBOM format; not a Code Insights payload directly.

> **Remember:** A scanner is integrated effectively when it **runs on the right commit and scope**, **never leaks secrets**, **propagates failures accurately to the CI gate**, **uploads verifiable reports/annotations**, and **merge checks/branch restrictions genuinely enforce policy**. JUnit Tests, Code Insights, and commit statuses are distinct layers. Never treat "the scanner reported nothing" as proof of absolute safety, nor treat a FAILED report as enough to block merging if Bitbucket lacks enforcement configured.
