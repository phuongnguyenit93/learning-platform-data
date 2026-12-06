# Coverage reports, code quality, and supported report types

CI/CD pipelines do not just produce build packages. Testing, code analysis, and security scanning jobs also generate reports that help teams evaluate software quality before merging or releasing. GitLab recognizes these reports via `artifacts:reports`, then displays the data in the pipeline UI, merge request, or corresponding feature area.

This lesson belongs to the **Artifacts and Reports** chapter of module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. The module teaches how to design GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also need to manage artifacts, cache, secrets, merge requests, and release environments to automate software delivery safely. This lesson focuses on coverage reports, code quality, and the report formats GitLab can process.

## Objectives

After this lesson, you can:

- Distinguish coverage percentages in logs from coverage reports used for line-by-line visualization.
- Export and declare JUnit, coverage, and Code Quality reports.
- Recognize the security report groups and structured data formats supported by GitLab.
- Choose the right format, path, and `artifacts:reports` key for each tool.
- Combine reports with regular artifacts to both display data and download raw files.
- Read results in pipelines/merge requests and troubleshoot cases where reports do not appear.

## 1. Why are structured reports needed?

Job logs typically contain free-form text. Humans can read logs, but it is difficult for GitLab to reliably extract test cases, coverage percentages, or quality findings from arbitrary text. Structured reports provide data in formats GitLab can recognize.

For example, a test job can produce three types of output:

| Output | Contents | Usage |
| --- | --- | --- |
| Job log | Commands run, messages, and errors | Detailed investigation of execution |
| JUnit report | Test suites, test cases, durations, and failures | Display test results in GitLab |
| Coverage report | Percentages and executed code line locations | Display coverage levels and line-by-line coverage changes when supported |

A job can declare both `artifacts:reports` so GitLab parses the data, and `artifacts:paths` to store report files in an archive for authorized users to download. These two purposes complement each other.

## 2. Two main ways to integrate coverage

In GitLab CI/CD, distinguish between:

- `coverage`: a regular expression extracting the coverage percentage from job log output. GitLab uses this value to display job/pipeline coverage and track trends across pipelines.
- `artifacts:reports:coverage_report`: declares a structured report file, allowing GitLab to parse file- and line-level coverage data to show annotations on diffs when the feature is supported.

These two approaches do not replace each other. `coverage` reads a single number from logs; `coverage_report` parses an XML file in a supported format.

### Exporting a Cobertura coverage report

Example with Python and `pytest-cov`:

```yaml
python_coverage:
  stage: test
  image: python:3.12
  script:
    - pip install pytest pytest-cov
    - pytest --cov=src --cov-report=term --cov-report=xml:coverage.xml
  coverage: '/TOTAL\s+\d+\s+\d+\s+(\d+(?:\.\d+)?%)/'
  artifacts:
    reports:
      coverage_report:
        coverage_format: cobertura
        path: coverage.xml
    paths:
      - coverage.xml
    expire_in: 1 week
```

In this example:

- `pytest --cov-report=term` prints the coverage table to the log so `coverage` can extract the total percentage.
- `pytest --cov-report=xml:coverage.xml` generates an XML file in Cobertura format supported by GitLab for coverage reports.
- `coverage_format: cobertura` declares the file format.
- `path` points to the file created inside the job's workspace.
- `paths` additionally saves the XML file in the artifact archive for downloading if needed.

The `coverage` regex must match the actual output of the tool version in use. Run the command in the corresponding environment and inspect the total coverage line before choosing a regex. If the log has no matching line, GitLab cannot extract the coverage value even if the XML file is still processed.

### JaCoCo coverage report

For Java projects using Maven and JaCoCo, a job can export an XML file and declare `jacoco`:

```yaml
java_coverage:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  script:
    - mvn test jacoco:report
  artifacts:
    reports:
      coverage_report:
        coverage_format: jacoco
        path: target/site/jacoco/jacoco.xml
    paths:
      - target/site/jacoco/jacoco.xml
    expire_in: 1 week
```

The path assumes standard Maven/JaCoCo configuration. If the project changes its `build directory`, module names, or report location, update `path` accordingly. For multi-module projects, identify which XML report contains the data to display and verify the path on the runner.

### Choosing appropriate coverage metrics

Coverage can be measured by line, statement, branch, or function. A high total percentage does not guarantee critical flows are tested. For example, 90% line coverage can still miss payment error-handling branches or authorization conditions.

Agree on metrics within the team, consider branch coverage for branch-heavy logic, and review coverage changes on diffs. Do not set coverage targets merely to inflate numbers; evaluate assertion quality and test edge cases.

## 3. JUnit test reports

JUnit is a common XML format representing test suites and test cases. Many frameworks can export JUnit XML directly or via plugins. GitLab reads this file when `artifacts:reports:junit` is declared.

Example:

```yaml
unit_tests:
  stage: test
  image: python:3.12
  script:
    - pip install pytest
    - mkdir -p reports
    - pytest --junitxml=reports/junit.xml
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    paths:
      - reports/junit.xml
    expire_in: 1 week
```

`reports:junit` lets GitLab display passed, failed, and skipped test counts along with error details in supported views. `when: always` in the example controls regular artifacts in `paths`; GitLab handles report artifacts separately and attempts to collect reports even when a job fails, provided the file was created and the runner finishes the upload step.

A minimal JUnit report might look like this:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<testsuites>
  <testsuite name="unit" tests="2" failures="1" errors="0" skipped="0">
    <testcase classname="calculator" name="adds_numbers" time="0.01" />
    <testcase classname="calculator" name="rejects_invalid_input" time="0.02">
      <failure message="Expected TypeError">Unexpected value was accepted</failure>
    </testcase>
  </testsuite>
</testsuites>
```

The JUnit format has several variants across frameworks. Use a reporter supported by GitLab and ensure valid XML and an existing report path. If the test runner stops before generating XML, GitLab cannot display test cases even if `reports:junit` is declared.

## 4. Code Quality reports

A Code Quality report contains code quality findings, such as complexity, code smells, duplicated code, or lint violations. GitLab accepts reports in a Code Climate-compatible JSON format when `artifacts:reports:codequality` is declared.

Configuration example:

```yaml
code_quality:
  stage: test
  image: alpine:3.21
  script:
    - ./scripts/run-code-quality.sh --format codeclimate --output gl-code-quality-report.json
    - test -s gl-code-quality-report.json
  artifacts:
    reports:
      codequality: gl-code-quality-report.json
    paths:
      - gl-code-quality-report.json
    expire_in: 1 week
```

The `run-code-quality.sh` script is illustrative; replace it with an actual tool capable of outputting JSON in the format supported by GitLab. Simply naming a file `gl-code-quality-report.json` does not make its contents a valid report.

A simple finding in Code Climate format looks like:

```json
[
  {
    "description": "Avoid duplicated validation logic",
    "check_name": "duplication",
    "fingerprint": "a8f4f2d3-example-stable-fingerprint",
    "severity": "minor",
    "location": {
      "path": "src/checkout.py",
      "lines": {
        "begin": 42
      }
    }
  }
]
```

Fields such as `description`, `check_name`, `fingerprint`, `severity`, and `location` help GitLab identify the finding and its location in the repository. `fingerprint` must remain stable for the same issue across runs so the system can correlate findings across pipelines. Use severities from the supported value set, typically `info`, `minor`, `major`, `critical`, and `blocker`.

Code Quality reports can be used to compare new versus existing findings in merge requests. Ensure `location.path` is relative to the repository root directory and points to a file present in the inspected commit.

## 5. Other report groups GitLab can ingest

In addition to JUnit, coverage, and Code Quality, `artifacts:reports` supports other structured data groups. Exact key names and formats must match the schemas specified by GitLab.

| Report group | Common keys | Purpose |
| --- | --- | --- |
| Security scanning | `sast`, `secret_detection`, `dependency_scanning`, `container_scanning`, `dast`, `api_fuzzing`, `coverage_fuzzing` | Display security findings from code, secrets, dependency, container, or dynamic scanners |
| Performance | `browser_performance`, `load_performance` | Store browser or load performance measurement results |
| Metrics | `metrics` | Feed custom metrics into the pipeline for tracking |
| Terraform | `terraform` | Report Terraform plan changes in a GitLab-supported format |
| Requirements | `requirements` | Link execution results to requirements managed in GitLab |
| Annotations | `annotations` | Attach annotations and extra links to a job |
| Dotenv | `dotenv` | Pass non-sensitive variables from the report-producing job to artifact-receiving jobs |

Display capabilities, usage conditions, and license tiers may vary by GitLab version, plan, and instance configuration. Before integrating a specific report, verify the `artifacts:reports` keys and input formats supported by your organization's GitLab version.

### Example declaring multiple report types

A single job can produce multiple reports if corresponding tools and formats are available:

```yaml
quality_and_security:
  stage: test
  script:
    - ./scripts/run-quality.sh --output gl-code-quality-report.json
    - ./scripts/run-secret-scan.sh --output gl-secret-detection-report.json
  artifacts:
    reports:
      codequality: gl-code-quality-report.json
      secret_detection: gl-secret-detection-report.json
    paths:
      - gl-code-quality-report.json
      - gl-secret-detection-report.json
    expire_in: 1 week
```

This example assumes both scripts output the exact schemas required by GitLab. In real environments, prefer GitLab-supported templates or analyzers where available; do not fabricate dummy files to make pipelines appear green.

## 6. Distinguishing `reports` from `paths`

These two declarations play different roles:

| Key | Role | Example |
| --- | --- | --- |
| `artifacts:reports` | Tells GitLab which report type the file is to parse and display | `junit: reports/junit.xml` |
| `artifacts:paths` | Saves files or directories in the artifact archive for downloading or handoff | `reports/` |

Combined example:

```yaml
test:
  script:
    - ./scripts/test.sh --junit reports/junit.xml
  artifacts:
    reports:
      junit: reports/junit.xml
    paths:
      - reports/
```

GitLab parses `junit.xml` as a JUnit report while also saving the `reports/` directory in the archive. If only `reports` is declared, GitLab still processes the report via its dedicated mechanism; add `paths` when users need to download raw files or downstream jobs need files through the artifact flow.

## 7. Reading coverage and Code Quality in merge requests

When a merge request pipeline produces valid reports, GitLab can present relevant details in the merge request UI:

- Coverage reports can show covered or uncovered lines in the diff.
- Code Quality reports can show new and pre-existing findings so reviewers can assess the impact of changes.
- JUnit reports help inspect failed test cases and causes before merging.
- Security reports can surface vulnerabilities or findings depending on the analyzer type and enabled GitLab features.

Reports are only useful when generated from the exact commit and scope of changes. Ensure jobs run on the evaluated merge request commit, report files are created after checks complete, and paths inside reports match the repository structure.

Do not treat the absence of findings as absolute proof that code is safe. A report can be empty because there are no issues, or empty because the analyzer did not run, was misconfigured, or produced an invalid format. Check tool logs and report upload status before drawing conclusions.

## 8. Rules for protecting data in reports

Reports may contain internal filenames, code snippets, dependencies, URLs, environment details, or error messages. Before uploading, review the generated data:

- Do not include tokens, passwords, private keys, or sensitive environment variables in reports.
- Do not write user payloads, production data, or unnecessary personal information into test output.
- Save only necessary files in `artifacts:paths`.
- Set `expire_in` according to investigation and retention needs.
- Check permissions for viewing/downloading artifacts and reports per project policy.
- For jobs running untrusted code, do not supply secrets just so scanning tools can access sensitive resources.

Reports may be exposed more broadly than expected via merge requests or pipelines. Apply the data-minimization principle right at the report-generating tool.

## 9. Troubleshooting when reports do not appear

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| No coverage percentage | `coverage` regex does not match tool output | Check actual logs and adjust regex to match the total line |
| No line-by-line coverage | Missing `coverage_report`, wrong `coverage_format`, missing file, or invalid XML | Check Cobertura/JaCoCo file, path, and upload logs |
| JUnit report does not appear | Test runner did not generate XML or XML is malformed | Enable JUnit reporter and verify the file before the job ends |
| Code Quality shows no findings | JSON does not match schema, unstable fingerprint, or wrong path | Check Code Climate format and file location in repository |
| Report only in logs, not in UI | Only printing text output without declaring a report artifact | Output file in supported format and add `artifacts:reports` |
| Job passes yet report is empty | Tool did not run on the right scope or produced no findings/tests | Check command, analyzer config, input files, and exit code |
| Artifact archive lacks report file | Declared only `reports` or wrong `paths` | Add `paths` if raw file download is needed and verify paths |

An effective diagnostic workflow:

1. Confirm the tool actually ran and completed.
2. Verify the report file was created at the exact path inside `$CI_PROJECT_DIR`.
3. Validate XML/JSON syntax and schema with an appropriate tool.
4. Confirm the `artifacts:reports` key and format match the report type.
5. Read the runner's artifact upload logs.
6. Check the job, pipeline, and merge request pages after the pipeline finishes.

## 10. Comprehensive example: testing, coverage, and code quality

The example below runs Python tests and outputs JUnit, Cobertura coverage, and a Code Quality report:

```yaml
stages:
  - quality
  - test

code_quality:
  stage: quality
  image: python:3.12
  script:
    - ./scripts/run-code-quality.sh --format codeclimate --output gl-code-quality-report.json
    - test -s gl-code-quality-report.json
  artifacts:
    reports:
      codequality: gl-code-quality-report.json
    paths:
      - gl-code-quality-report.json
    expire_in: 1 week

python_tests:
  stage: test
  image: python:3.12
  script:
    - pip install pytest pytest-cov
    - mkdir -p reports
    - pytest --junitxml=reports/junit.xml --cov=src --cov-report=term --cov-report=xml:reports/coverage.xml
  coverage: '/TOTAL\s+\d+\s+\d+\s+(\d+(?:\.\d+)?%)/'
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
      coverage_report:
        coverage_format: cobertura
        path: reports/coverage.xml
    paths:
      - reports/junit.xml
      - reports/coverage.xml
    expire_in: 1 week
```

The scripts and `src/` directory are assumed to exist in the repository. If another Code Quality tool is used, adjust the command to output valid Code Climate JSON. The coverage regex must be verified against actual output of the installed `pytest-cov` version. When the test job fails after generating reports, GitLab can still ingest already-created reports during the final upload step; if the job is canceled or the files do not exist yet, the corresponding reports will be missing.

## Completion checklist

- [ ] Distinguish `coverage` extracting percentages from logs from `coverage_report` parsing detailed files.
- [ ] Know how to export Cobertura or JaCoCo coverage reports.
- [ ] Know how to generate and declare JUnit XML.
- [ ] Understand that Code Quality reports use Code Climate-compatible JSON format.
- [ ] Recognize security, performance, metrics, Terraform, requirements, and dotenv report groups.
- [ ] Distinguish `artifacts:reports` from `artifacts:paths`.
- [ ] Know how to verify files, schemas, paths, and upload logs when reports do not appear.
- [ ] Do not include secrets or sensitive data in reports.

When generated in the right format and declared clearly, GitLab can turn test results, coverage, and quality analysis into actionable data in pipelines and merge requests, helping teams make informed decisions before merging or releasing.
