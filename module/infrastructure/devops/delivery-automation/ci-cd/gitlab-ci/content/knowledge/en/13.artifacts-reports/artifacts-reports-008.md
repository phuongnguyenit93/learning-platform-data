# Distinguishing regular artifacts from GitLab-interpreted reports

This lesson belongs to the **Artifacts and Reports** chapter of module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. The module teaches how to design GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, cache, secrets, merge requests, and release environments to automate software delivery safely.

In GitLab CI/CD, a job can produce output files to download or pass to another job. A job can also produce reports in formats GitLab understands, such as JUnit, coverage, code quality, or dotenv. These two purposes are related yet distinct: regular artifacts save files as an archive; reports are declared by data type so GitLab can read, display, or use them in pipeline and merge request features.

Understanding `artifacts:paths` and `artifacts:reports` properly helps teams keep raw files for downloading or reuse while providing structured data for the GitLab UI and subsequent automation steps.

## 1. Regular artifacts: saving files to download or pass to other jobs

`artifacts:paths` selects files and directories that GitLab packages after a job runs. These files are commonly used as build outputs, installer packages, logs, raw reports, or input data for jobs in later stages.

```yaml
build_app:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    name: "${CI_PROJECT_NAME}-${CI_COMMIT_SHORT_SHA}"
    paths:
      - dist/
      - build-info.txt
    expire_in: 7 days
```

In this example, GitLab packages the `dist/` directory and `build-info.txt`. Authorized users can download the archive via the UI or API; downstream jobs can also receive the files according to `needs` or `dependencies` configuration.

GitLab does not automatically interpret the business meaning of regular artifacts. If `dist/` contains HTML, JavaScript, or binary files, GitLab stores them at their declared paths. Interpreting those files depends on the tools or subsequent jobs that use them.

## 2. Reports: files in formats recognized by GitLab

`artifacts:reports` declares one or more report types supported by GitLab. Each report type has its own format and schema. GitLab collects reports, parses their contents, and surfaces results in the corresponding areas, for example:

- JUnit: displays test results, passed/failed counts, and error details in pipelines or merge requests.
- Coverage report: provides coverage data for GitLab to annotate merge request diffs.
- Code Quality: provides code quality findings for GitLab to display in merge requests.
- Dotenv: reads `KEY=value` pairs from a file to create environment variables for subsequent jobs.
- Security reports: types such as SAST, dependency scanning, container scanning, or secret detection processed by GitLab according to supported features and editions.

JUnit example:

```yaml
unit_tests:
  stage: test
  script:
    - mkdir -p reports
    - ./scripts/run-tests-with-junit.sh reports/junit.xml
  artifacts:
    reports:
      junit: reports/junit.xml
```

`junit` tells GitLab the file is a test report in JUnit XML format. If only `reports` is declared, GitLab can parse the results, but the report file does not necessarily appear in the regular downloadable archive. If the team also needs to download the raw XML file or use it in another job, add the path to `artifacts:paths`.

## 3. Differences between `paths` and `reports`

| Aspect | `artifacts:paths` | `artifacts:reports` |
| --- | --- | --- |
| Purpose | Save files or directories as regular artifacts | Declare report data for GitLab to parse |
| Configuration | List of paths | Supported report type and corresponding path |
| Content format | Can be any file that needs saving | Must match the format/schema of the report type |
| Display in GitLab | Can download archive or files per permissions | GitLab interprets and displays results in the corresponding feature |
| Use in later jobs | Can be downloaded via `needs`/`dependencies` | Stored as a report artifact; to fetch the raw file in an archive, also declare `paths` |
| When job fails | Regular artifacts upload on job success by default; `when: always` or `on_failure` can be used | Reports are uploaded regardless of job outcome if the job reaches the artifact upload step |

A job can use both `paths` and `reports` for the same file. `reports` instructs GitLab to parse the contents; `paths` keeps the raw file in the regular archive for users to download or other jobs to use.

## 4. Saving both interpreted reports and raw files

The following example feeds JUnit results into the GitLab UI while also saving the XML and logs for download when investigation is needed:

```yaml
unit_tests:
  stage: test
  script:
    - mkdir -p reports/logs
    - ./scripts/run-tests-with-junit.sh reports/junit.xml
    - ./scripts/collect-test-logs.sh reports/logs/
  artifacts:
    when: always
    name: "junit-${CI_COMMIT_SHORT_SHA}-${CI_PIPELINE_ID}"
    reports:
      junit: reports/junit.xml
    paths:
      - reports/junit.xml
      - reports/logs/
    expire_in: 1 week
```

GitLab processes `reports/junit.xml` as a JUnit report and saves the paths declared in `paths` as regular artifacts. `when: always` ensures regular XML and logs are also saved when tests fail, provided the Runner can reach the upload step. Reports declared in `reports` are already uploaded whether the job succeeds or fails; however, if the job is canceled abruptly or the Runner fails to reach the upload step, file delivery is not guaranteed.

`expire_in` sets the artifact retention duration. Choose a duration long enough for reviewing failures and ensure downstream jobs run before artifacts expire. The keep-latest artifact option on a ref can also affect actual deletion timing.

## 5. Commonly used report types

### JUnit: test results

A JUnit report is typically XML containing test suites, test cases, durations, and failure/error details. GitLab uses this data to aggregate test results in pipelines and merge requests.

```yaml
test:
  script:
    - ./scripts/test.sh --junit reports/junit.xml
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    paths:
      - reports/junit.xml
```

The report path must point to a valid JUnit XML file. If the test tool only writes plain text or custom JSON results, configure a plugin/reporter to output JUnit XML before declaring `reports:junit`.

### Coverage report: code coverage data

Coverage has two mechanisms that are easily confused:

- The job-level `coverage` keyword uses a regular expression to extract coverage percentage from job logs.
- `artifacts:reports:coverage_report` provides a structured coverage file for GitLab to annotate covered lines on merge request diffs.

Example using Cobertura format:

```yaml
coverage_test:
  script:
    - ./scripts/test-with-coverage.sh
  coverage: '/TOTAL.*\s([0-9]{1,3}%)/'
  artifacts:
    reports:
      coverage_report:
        coverage_format: cobertura
        path: coverage/cobertura-coverage.xml
    paths:
      - coverage/cobertura-coverage.xml
```

`coverage_format` tells GitLab the file format; `path` indicates where the report is created. This example assumes the script produces `coverage/cobertura-coverage.xml`. The `coverage` regular expression must match the exact log line printed by the test tool; it does not replace the coverage report file.

### Code Quality: detecting code quality issues

Code Quality reports use JSON formatted according to the schema supported by GitLab. GitLab can display findings in merge requests, helping reviewers see new or changed issues compared to the target branch.

```yaml
code_quality:
  stage: test
  script:
    - ./scripts/run-code-quality.sh --output gl-code-quality-report.json
  artifacts:
    reports:
      codequality: gl-code-quality-report.json
    paths:
      - gl-code-quality-report.json
    expire_in: 1 week
```

You cannot rename an arbitrary JSON file as `codequality` and expect GitLab to understand it. The tool must output the exact report structure GitLab expects. If the JSON fails schema validation, the report may not be parsed or appear in the UI.

### Dotenv: passing dynamic variables to later jobs

Dotenv reports allow a job to create a file of `KEY=value` lines; GitLab reads the file and exposes those variables to subsequent jobs when artifacts are passed down the pipeline flow.

```yaml
stages:
  - deploy
  - verify

prepare_review:
  stage: deploy
  script:
    - echo "REVIEW_APP_URL=https://review-${CI_PIPELINE_ID}.example.test" > review.env
  artifacts:
    reports:
      dotenv: review.env
    paths:
      - review.env

smoke_test:
  stage: verify
  needs:
    - job: prepare_review
      artifacts: true
  script:
    - echo "Testing application at ${REVIEW_APP_URL}"
    - ./scripts/smoke-test.sh "$REVIEW_APP_URL"
```

The `prepare_review` job writes the dynamic URL into `review.env`. GitLab reads the dotenv report and supplies the variable to `smoke_test`, which receives artifacts via `needs`. `paths` is added so users can also download the raw file.

Dotenv reports are suited for non-sensitive metadata such as review URLs, image names, or versions generated during the pipeline. Do not use dotenv to pass passwords, tokens, or private keys: report contents are stored as artifacts and accessible per artifact permissions. Dotenv also has format and size limits; it does not support multi-line values like an arbitrary configuration file.

## 6. Reports are uploaded when a job fails

An important feature of `artifacts:reports` is that GitLab uploads reports whether the job succeeds or fails, provided the Runner completes the artifact upload step. This is useful for tests and analysis tools: even when tests fail, GitLab can still read the JUnit report to display failing test cases.

For regular artifacts declared via `paths`, the default behavior is uploading only on job success. If you need to save logs or diagnostic files when a job fails, declare:

```yaml
artifacts:
  when: always
  paths:
    - logs/
```

`when: always` applies to regular artifacts and requests upload regardless of job success or failure. `when: on_failure` can be used when you only want to save path files on job failure. This does not guarantee upload after a Runner is lost, a process is forcibly killed, or the job is canceled before reaching post-processing.

To get both GitLab-interpreted data and diagnostic files, you can declare both `reports` and `paths` in the same job:

```yaml
test:
  script:
    - |
      test_status=0
      ./scripts/test.sh --junit reports/junit.xml || test_status=$?
      ./scripts/collect-logs.sh reports/logs/ || true
      exit "$test_status"
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    paths:
      - reports/junit.xml
      - reports/logs/
```

This snippet illustrates preserving the test command's exit code while still collecting logs before the job ends. In real projects, handle errors intentionally to ensure status variables are initialized and all post-processing commands are safe when tests fail.

## 7. Passing reports and artifacts to downstream jobs

Regular artifacts can be downloaded by downstream jobs through `needs:artifacts` or `dependencies`. Reports are also stored in GitLab's artifact mechanism; if a later job needs to read the raw file, ensure the file is passed to that job and the path is clearly declared.

```yaml
stages:
  - test
  - analyze

unit_tests:
  stage: test
  script:
    - ./scripts/test.sh --junit reports/junit.xml
  artifacts:
    reports:
      junit: reports/junit.xml
    paths:
      - reports/junit.xml

analyze_results:
  stage: analyze
  needs:
    - job: unit_tests
      artifacts: true
  script:
    - ./scripts/summarize-junit.sh reports/junit.xml
```

Here, `unit_tests` creates a report for GitLab to interpret and saves the XML file in the archive. `analyze_results` downloads the artifact via `needs` and reads the raw file. If later jobs only need GitLab to display the report, do not create an extra job just to re-parse the same data.

Do not confuse reports with cache. Cache primarily reuses dependencies or regenerable data to speed up pipelines; artifacts/reports store outputs and execution evidence. Choosing the right mechanism avoids relying on stale data or losing test results.

## 8. Protecting data inside reports

Reports often appear in the GitLab UI or merge requests, where many reviewers can view them. Therefore, review contents before upload:

- JUnit may contain test names, paths, error messages, and sometimes input data. Do not put tokens or customer data into test messages.
- Code Quality and coverage reports may contain source paths, filenames, and issue details. While development data, they must still comply with project permissions.
- Dotenv reports store generated variables. Pass only non-sensitive metadata and limit which jobs receive artifacts.
- Security reports may contain paths, dependency versions, and vulnerability descriptions. Restrict access according to project policies and your GitLab tier.
- `artifacts:access` can restrict UI/API downloads by supported roles, but it is not file encryption and does not replace controlling downstream jobs.

Do not store secrets in reports or artifacts expecting GitLab to automatically mask them. Log masking does not automatically sanitize XML, JSON, dotenv, or archive files.

## 9. Common errors and troubleshooting

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Report does not appear in UI | Wrong path, file not generated, or invalid format/schema | Check actual file, tool logs, and format required by GitLab |
| JUnit XML is in archive but no test summary | Only `paths` was declared without `reports:junit`, or XML is invalid | Add `reports:junit` and validate XML |
| GitLab displays report but raw file cannot be downloaded | Only `reports` was declared without `paths` | Add the same file to `artifacts:paths` if archive download is needed |
| Report missing after test failure | Job was canceled abruptly or Runner did not finish upload; report file may not have been created | Check job status, Runner logs, and report exporter configuration |
| Coverage percentage not displayed | `coverage` regex does not match log or coverage report has wrong format | Check log regex and `coverage_report` separately |
| Dotenv variable missing in later job | Later job did not receive artifact or file syntax is invalid | Check `needs`/`dependencies`, `KEY=value` file, and upload logs |
| Report contains sensitive data | Tool puts inputs or credentials into output | Sanitize data before upload, restrict access, and never pass secrets via reports |

## 10. Self-check scenarios

**Scenario 1:** A job generates `reports/junit.xml`. The team wants GitLab to display the test summary while still allowing the raw XML to be downloaded. What should be declared?

**Answer:** Declare `artifacts:reports:junit: reports/junit.xml` for GitLab to interpret, and add `reports/junit.xml` to `artifacts:paths` to save the raw file in the archive.

**Scenario 2:** A test job fails, yet the JUnit XML file has already been created. Can GitLab receive the report?

**Answer:** Yes. Reports are uploaded regardless of job outcome if the Runner reaches the upload step. For logs or regular files in `paths`, use `artifacts:when: always` if they must be kept on failure.

**Scenario 3:** A job has `artifacts:reports:coverage_report` but no coverage percentage extracted from logs. Is this necessarily an error?

**Answer:** No. `coverage_report` provides data for GitLab to annotate coverage on diffs. To extract a coverage percentage from logs, configure the `coverage` keyword with an appropriate regex.

**Scenario 4:** A team wants to pass a dynamically generated review URL from a deploy job to a smoke test job. Which report type can be used?

**Answer:** Use `artifacts:reports:dotenv` with a file containing `REVIEW_APP_URL=value`, then ensure the smoke test job receives the artifact via `needs` or an appropriate dependency mechanism. Do not pass credentials via dotenv.

**Scenario 5:** An arbitrary JSON file is declared as `artifacts:reports:codequality`, yet GitLab displays no findings. What should be checked?

**Answer:** Check whether the JSON matches the Code Quality schema supported by GitLab, whether the file was created at the exact path, and whether logs show report parsing errors. Simply renaming or declaring a report type does not make arbitrary JSON a valid report.

## Conclusion

`artifacts:paths` saves files for download or passing to other jobs; `artifacts:reports` declares data types for GitLab to parse and display in corresponding features. A single file can be declared in both places when both interpreted reports and raw file downloads are needed. Choose the right report type, generate contents matching the required schema, use `when: always` for regular files needed on job failure, and carefully inspect data before upload.
