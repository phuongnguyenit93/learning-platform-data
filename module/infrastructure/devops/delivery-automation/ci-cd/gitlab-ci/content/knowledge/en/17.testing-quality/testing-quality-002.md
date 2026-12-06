# Exporting JUnit Results and Saving Evidence on Test Failure

A test job can finish with a failed status, yet simply seeing a red command line in the pipeline is rarely enough to pinpoint the root cause. Development teams need to know which test failed, what was expected, what actually occurred, and in which environment the error happened. For UI or integration tests, screenshots, browser logs, service logs, and environment details also help reproduce the incident.

GitLab CI/CD supports ingesting JUnit XML reports via `artifacts:reports:junit`. GitLab parses these reports to display test results in pipelines and merge requests. You can simultaneously preserve report files, logs, and other evidence using `artifacts:paths` so authorized users can download them after the job finishes. Designing retention lifecycles properly ensures evidence is kept even when tests fail.

This lesson belongs to the module on practical GitLab CI/CD pipeline design with `.gitlab-ci.yml`, covering jobs, stages, and runners through building, testing, packaging, and deploying. In the Testing and Quality chapter, learners will generate JUnit reports, configure artifacts, collect failure evidence, and protect data stored from pipelines.

## Learning Objectives

After this lesson, learners can:

- Explain the role of JUnit XML reports in GitLab CI/CD.
- Configure `artifacts:reports:junit` so GitLab parses test results.
- Save reports and evidence files for download using `artifacts:paths`.
- Use `artifacts:when: always` and `after_script` to retain evidence when tests fail.
- Distinguish structured test reports from raw logs and diagnostic files.
- Handle multiple reports from different suites or shards.
- Restrict retention duration, access permissions, and sensitive content in artifacts.

## What Is a JUnit XML Report?

JUnit XML is an XML format supported by many testing frameworks to describe test suites and individual test cases. Although the name originates from the JUnit ecosystem, this format is emitted by many other tools, such as pytest, Maven Surefire, Gradle, and JavaScript reporters.

A report typically describes:

- Test suite name and test counts.
- Each test case's name, execution duration, and containing class or module.
- Failed test cases with failure or error details.
- Skipped test cases.
- Output or diagnostic messages if supported by the framework.

Minimal example:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<testsuites tests="2" failures="1" errors="0" skipped="0">
  <testsuite name="cart-tests" tests="2" failures="1" errors="0" skipped="0">
    <testcase classname="tests.test_cart" name="test_add_item" time="0.02"/>
    <testcase classname="tests.test_cart" name="test_remove_item" time="0.03">
      <failure message="Expected cart count 0, got 1" type="AssertionError">
        Assertion failed in test_remove_item
      </failure>
    </testcase>
  </testsuite>
</testsuites>
~~~

In this example, the suite has two test cases: one passes and one fails. GitLab parses this structure to aggregate test counts and surface failed tests. In real projects, let the framework generate the XML rather than concatenating XML strings in shell scripts, because frameworks handle character escaping and failure formatting properly.

## How Does GitLab Ingest JUnit Reports?

In the job definition, declare the XML file path under `artifacts:reports:junit`:

~~~yaml
unit_test:
  stage: test
  script:
    - pytest --junitxml=reports/junit.xml
  artifacts:
    reports:
      junit: reports/junit.xml
~~~

When the job finishes, the Runner sends the report artifact to GitLab. GitLab parses the report and uses that data to show test results on the pipeline page, job page, and relevant summary areas such as merge requests. Reports let viewers move from an overall job status straight to the list of specific test cases.

Paths in the configuration are resolved relative to the project working directory on the Runner, typically `CI_PROJECT_DIR`. Ensure the framework writes the report to the exact location and that the file exists before the job ends. If the filename or location changes, update both the test command and the report declaration.

GitLab requires the report to follow a supported JUnit XML structure. An arbitrary XML file or a plain-text log renamed to `.xml` does not become a JUnit report. If a framework uses a custom format, enable a JUnit plugin/reporter or convert it using a compatible tool before uploading.

## Saving Reports for Download with `artifacts:paths`

`artifacts:reports` enables GitLab to parse and display report data. If you want users to download the XML file alongside logs or screenshots from the job page, also declare `artifacts:paths`:

~~~yaml
unit_test:
  stage: test
  script:
    - mkdir -p reports
    - pytest --junitxml=reports/junit.xml
  artifacts:
    reports:
      junit: reports/junit.xml
    paths:
      - reports/
    expire_in: 1 week
~~~

In this example, GitLab reads `reports/junit.xml` to aggregate test results while also saving the `reports/` directory as a downloadable job artifact. `expire_in` sets the retention period to limit storage usage and file lifetime.

The two settings serve different purposes:

| Setting | Purpose |
|---|---|
| `artifacts:reports:junit` | Registers the report for GitLab to parse and display test results |
| `artifacts:paths` | Stores files for download or use as regular job artifacts |
| `artifacts:expire_in` | Sets the artifact retention period |
| `artifacts:when` | Controls when regular artifacts are uploaded |

Reports declared under `artifacts:reports` are uploaded by GitLab regardless of whether the job passes or fails, provided the Runner completes the upload step. For files in `artifacts:paths`, the default is to upload only when the job succeeds. Set `artifacts:when: always` to keep regular logs and evidence when a job fails.

## Why Is `when: always` Needed?

If you only declare `artifacts:paths` without setting `when`, a failed test job may not save the evidence files needed for investigation. Example:

~~~yaml
test:
  stage: test
  script:
    - ./scripts/run-tests.sh
  artifacts:
    paths:
      - reports/
      - evidence/
~~~

With the default configuration, regular artifacts are uploaded only on job success. If `run-tests.sh` exits with an error code, the files in `reports/` and `evidence/` may not be saved. Fixed configuration:

~~~yaml
test:
  stage: test
  script:
    - ./scripts/run-tests.sh
  artifacts:
    when: always
    paths:
      - reports/
      - evidence/
    expire_in: 1 week
~~~

`when: always` applies to uploading regular job artifacts even when the script fails. It cannot guarantee an upload if the Runner loses connectivity, the host stops abruptly, the job times out before completion, or the upload step cannot reach storage. Therefore, critical evidence should be written to files early during execution.

For JUnit reports, GitLab already uploads the report regardless of job outcome. However, if you want to download the XML file directly as a regular artifact file, you still need to add its path to `artifacts:paths`.

## Collecting Evidence After a Test Failure

JUnit reports indicate which test failed and the error message recorded by the framework. For deeper investigation, teams can store additional evidence:

- Full test command logs, including stdout and stderr.
- Screenshots taken at the moment a UI test fails.
- Browser traces, videos, or console logs if supported by the test tool.
- Logs of dependent services or containers.
- Sanitized configuration files (with secrets removed), runtime versions, and environment info.
- Exit code of the test command, start/end timestamps, and pipeline/job identifiers.

Organize directories with clear names, for example:

~~~text
reports/
├── junit.xml
├── pytest.log
└── test-status.txt
evidence/
├── screenshot/
├── browser-trace/
└── service-logs/
~~~

Not every job needs every kind of evidence. Collect only the diagnostic data relevant to the test type being run so artifacts do not become oversized and hard to navigate.

## Using `after_script` to Finalize Collection

GitLab Runner executes `after_script` after the job's `script` section and before the artifact upload step. This makes it an appropriate place to copy logs, gather screenshots, or generate a summary after tests finish, even if the test command returns an error.

Example:

~~~yaml
unit_test:
  stage: test
  image: python:3.12
  script:
    - mkdir -p reports
    - |
      set +e
      pytest --junitxml=reports/junit.xml > reports/pytest.log 2>&1
      test_status=$?
      printf 'pytest_exit_code=%s\n' "$test_status" > reports/test-status.txt
      exit "$test_status"
  after_script:
    - mkdir -p evidence
    - cp reports/pytest.log evidence/pytest.log || true
    - cp reports/test-status.txt evidence/test-status.txt || true
    - if [ -d screenshots ]; then cp -R screenshots evidence/screenshots; fi
  artifacts:
    when: always
    expire_in: 1 week
    reports:
      junit: reports/junit.xml
    paths:
      - reports/
      - evidence/
~~~

The `script` section disables fail-fast behavior with `set +e`, runs pytest, and captures the exit code in a variable. It then writes the exit code to a file and exits with that exact status. Thus, the job still fails when tests fail; saving logs does not turn a failing test into a passing one.

After the script completes, `after_script` copies the log and exit code into the evidence directory. Copy commands use `|| true` so a missing secondary file does not block the remaining collection steps. Finally, the Runner uploads the JUnit report and artifact paths.

Notes:

- `after_script` runs in a separate shell; shell variables declared in `script` do not automatically exist there. Use files or provided CI/CD variables to pass required data.
- Errors inside `after_script` do not change the job pass/fail status already determined by `script`.
- `after_script` normally runs when `script` fails, but cannot be relied upon if the Runner is terminated, the job times out before reaching it, or the environment is no longer functional.
- Files to be uploaded must reside inside the workspace collectible by the Runner. Relative paths are resolved from the project directory.
- If the test command can time out, configure a reasonable timeout and stream logs continuously to a file rather than keeping them only in memory.

## Examples with Testing Frameworks

Frameworks must be configured to emit JUnit XML. GitLab does not automatically convert arbitrary test logs into this format.

### Python and pytest

Pytest has a built-in option to generate JUnit XML:

~~~sh
pytest --junitxml=reports/junit.xml
~~~

Then declare:

~~~yaml
artifacts:
  reports:
    junit: reports/junit.xml
  paths:
    - reports/
  when: always
~~~

If tests fail, pytest can still generate a report containing the test cases and failures. However, if pytest fails to start, a plugin crashes, or the process is killed before writing the file, the JUnit report may not exist. In such cases, logs and secondary evidence remain valuable for debugging.

### Java and Maven Surefire

Maven Surefire normally writes XML reports to `target/surefire-reports/`. A glob can be declared to match multiple files:

~~~yaml
java_tests:
  stage: test
  script:
    - mvn test
  artifacts:
    when: always
    reports:
      junit: target/surefire-reports/TEST-*.xml
    paths:
      - target/surefire-reports/
    expire_in: 1 week
~~~

If the project uses integration tests, check the corresponding plugin and actual report path. Do not assume all Maven plugins write results to the same directory.

### JavaScript and Jest

Jest can use a JUnit reporter from a compatible package, such as `jest-junit`. Configure the reporter to write XML into the reports directory and declare that path:

~~~yaml
javascript_tests:
  stage: test
  script:
    - npm ci
    - npm test -- --ci
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    paths:
      - reports/
~~~

The output filename and location depend on the reporter configuration. Verify the package is installed in the project and confirm the file is actually created in a test run.

## Multiple Suites or Shards

Large pipelines may split tests into multiple suites or shards to run in parallel. Each job should write its report to a distinct path, avoiding multiple jobs writing to a shared workspace or filename.

Example:

~~~yaml
test_unit:
  stage: test
  script:
    - ./scripts/test-unit.sh --junit reports/unit.xml
  artifacts:
    when: always
    reports:
      junit: reports/unit.xml
    paths:
      - reports/

test_integration:
  stage: test
  script:
    - ./scripts/test-integration.sh --junit reports/integration.xml
  artifacts:
    when: always
    reports:
      junit: reports/integration.xml
    paths:
      - reports/
~~~

GitLab can aggregate JUnit reports from multiple jobs in the same pipeline. If a single job generates multiple XML files, use an appropriate pattern:

~~~yaml
artifacts:
  reports:
    junit:
      - reports/unit-*.xml
      - reports/integration.xml
~~~

Glob paths should accurately match the generated report files. Avoid overly broad patterns that might accidentally pick up non-JUnit XML files, such as configuration files or test fixtures. If one shard fails before writing its report, the remaining shards can still upload theirs; logs of the failing shard should be stored separately.

## Reading and Using Results in GitLab

Once a job successfully uploads its report, viewers can open the pipeline or job to inspect the test result summary and test case list. In merge requests, GitLab can display changes in test outcomes so reviewers spot newly failing tests or test count changes.

JUnit reports help answer:

- How many tests ran?
- How many tests passed, failed, errored, or were skipped?
- Which test cases failed?
- Which suite or class did the failing test belong to?
- How long did each test case take?

To inspect full logs, screenshots, or browser traces, viewers need to download regular artifacts if the job declared `paths`. The report UI and artifact files complement each other: reports support quick result scanning; evidence artifacts enable deep troubleshooting.

## Protecting and Managing Evidence

Artifacts can contain sensitive data. Browser logs may hold cookies, URLs with tokens, test user data, or authentication headers. Screenshots may display personal information or production data. Before uploading, determine what content is allowed to be stored and who has permission to view it.

Recommended practices:

- Never write access tokens, passwords, private keys, cookies, or authorization headers into logs.
- Mask or strip sensitive data from screenshots, traces, and service logs.
- Collect only required directories; avoid uploading the entire workspace.
- Set `expire_in` appropriately for investigation needs and storage policies.
- Restrict access to the project, job artifacts, and pipelines according to organizational policy.
- Do not store real customer data if tests can use synthetic data.
- Review artifact contents before broadening access permissions or sharing links.
- If a secret is discovered in uploaded artifacts, treat it as a secret exposure incident: revoke or rotate credentials and audit remaining copies.

Do not use artifacts for long-term file storage or as an official distribution source when a package registry or dedicated repository is more appropriate.

## Retention Limits and Storage Size

Each pipeline run can generate numerous reports, logs, screenshots, and traces. Without limits, artifact storage grows rapidly and slows down uploads and downloads.

Ways to control storage:

- Set a short `expire_in` for logs and screenshots used for routine debugging.
- Keep evidence longer only for release pipelines or incidents requiring audit.
- Cap screenshot counts, video duration, and log sizes.
- Compress large traces or logs if tools support it and investigators can still use them.
- Avoid storing the same file under multiple artifact paths.
- Use project/group retention policies if the organization manages expiration at a higher level.

Artifact expiration can be affected by GitLab settings at the instance, group, or project level. Check actual policies if files persist longer or expire sooner than expected.

## Common Errors and Troubleshooting

### GitLab Does Not Display Test Results

Check that `artifacts:reports:junit` has valid syntax and the right path. Confirm the framework generates the XML file, that the file is non-empty, and that it follows valid JUnit structure. If the report is inside a subdirectory, specify the accurate relative path from the project directory.

### Report Exists but Cannot Be Downloaded from the Job

`artifacts:reports` is used for GitLab parsing. To download the XML file directly, add the same path to `artifacts:paths`. Check retention expiration and artifact access permissions.

### Logs or Screenshots Are Lost When Tests Fail

Set `artifacts:when: always` for regular artifacts. Confirm files are created before the job ends and their paths are included in `artifacts:paths`. If files must be collected after a failure, use `after_script`.

### Job Fails Before Generating JUnit XML

The test command may have failed to start, dependencies may be missing, or the Runner may have stopped before the framework wrote the report. Tee or redirect stdout/stderr to a file from the start, inspect the setup step, and retain logs as evidence even when no JUnit report exists.

### `after_script` Does Not See Shell Variables from `script`

`after_script` runs in a separate shell. Local shell variables are not shared automatically. Write needed information to a file in the workspace or use appropriately scoped CI/CD variables.

### Artifacts Are Too Large or Contain Sensitive Data

Narrow `paths`, limit file counts and trace durations, set `expire_in`, and strip secrets and user data. Never upload the entire home directory, caches, or workspace merely for convenience.

### Multiple Jobs Write to the Same Filename

Each job has its own workspace, but if multiple jobs produce artifacts with identical names or directory structures, downloading and extracting them can cause confusion. Prefix filenames and directories by suite or shard, such as `reports/unit-1.xml` and `reports/integration-2.xml`.

### Tests Pass but Report Contains No Test Cases

Verify that the reporter is enabled in the test configuration, that the glob matches the file, and that the framework emits the report for the exact command invoked. Ensure the report is created after tests finish and is not deleted by a cleanup step before upload.

## Workflow for Designing Reports and Evidence

When adding reporting to a test job, follow this sequence:

1. Identify the framework and enable a supported JUnit XML reporter.
2. Choose a stable report path relative to the project directory.
3. Declare `artifacts:reports:junit` for GitLab parsing.
4. Add the report to `artifacts:paths` if direct file download is needed.
5. Place necessary logs, screenshots, or traces in dedicated evidence directories.
6. Use `after_script` to gather collectible data after script failure.
7. Set `artifacts:when: always` for evidence files that must be kept on job failure.
8. Configure `expire_in`, enforce size limits, and verify access permissions.
9. Test both passing and failing cases; verify the report UI, downloadable files, and evidence content.
10. Test timeout or Runner interruption scenarios to understand collection boundaries.

## Key Takeaways

- JUnit XML describes suites and test cases so GitLab can aggregate test results.
- `artifacts:reports:junit` registers reports for GitLab parsing; `artifacts:paths` saves files for download.
- Reports are uploaded regardless of job success or failure as long as the Runner completes the upload step.
- `artifacts:when: always` preserves regular artifacts like logs and screenshots when a job fails.
- `after_script` runs after `script` and before artifact upload; it can collect evidence but cannot recover from an abrupt Runner termination.
- Multiple suites or shards should write reports to distinct files and use controlled globs.
- Evidence must be bounded, scrubbed of secrets, assigned retention periods, and access-controlled.
- Test both passing and failing runs to verify that JUnit reports and evidence are stored properly.

## Self-Check Questions

1. How do `artifacts:reports:junit` and `artifacts:paths` differ in purpose?
2. Why can a JUnit report be uploaded when a job fails while logs listed under `paths` may not be saved by default?
3. How does `after_script` help collect failure evidence, and what are its limitations?
4. A pipeline splits tests into four shards. How would you name the reports and configure the glob so GitLab receives all results?
5. Why must screenshots and browser traces be inspected before being saved as artifacts?
