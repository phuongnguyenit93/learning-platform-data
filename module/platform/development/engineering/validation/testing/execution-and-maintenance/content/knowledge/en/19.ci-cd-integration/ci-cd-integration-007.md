# Collecting Artifacts Even When Tests Fail or Jobs Are Cancelled

A test pipeline that merely returns a red status is rarely enough to diagnose root causes. When tests fail, the team needs logs, reports, traces, screenshots, and environment data to reproduce the bug. When a job is cancelled or times out, collection is even harder because the test process may still be mid-flight and never reach final report generation. Therefore, CI/CD workflows must prepare artifacts up front, write evidence continuously during execution, and include an artifact-saving step that executes even on failure or cancellation if the runner is still alive.

Artifacts are files retained after a run to support inspection, diagnostics, auditing, or reproduction. Valuable artifacts include JUnit results, HTML reports, logs, browser traces, screenshots, videos, HAR files, run configuration, and termination status. Collection must be designed into the pipeline; if artifacts are created only at the end of a passing run, the team loses the very evidence needed most during incidents.

## 1. Identifying Artifacts to Retain

Before configuring CI, define the question each artifact answers. You do not need to save every file from every run. Focus on evidence useful for identifying which test failed, where the failure occurred, which environment was affected, and how to reproduce it.

| Artifact | Contents | Investigative Value |
|---|---|---|
| Machine-readable results | JUnit XML, JSON reports, per-test statuses | Aggregating failures, triaging, and comparing across runs |
| Human-readable reports | HTML reports, summaries, test lists | Helps reviewers quickly locate failing tests and steps |
| Logs | stdout/stderr, application logs, runner logs | Event sequence, exceptions, warnings, and failure timestamps |
| Browser traces | Actions, DOM snapshots, requests, responses, timings | Replaying interaction flows and page state |
| Screenshots and videos | Captures at failure time, action recordings | Directly observing layout and step sequence |
| Network captures | HAR files or sanitized request/response details | Distinguishing UI, API, network, and auth errors |
| Run metadata | Commit, build, browser, OS, seed, worker, locale, timezone | Recreating exact configuration and comparing runs |
| Termination info | Exit code, fail/cancel/timeout status, stop signal | Knowing how the job ended and what remained unfinished |

A simple directory layout lets tools and upload steps share one convention:

```text
artifacts/
  metadata/
    run.json
    environment.txt
    termination.txt
  logs/
    test-runner.log
    application.log
  reports/
    junit.xml
    summary.json
    html/
  browser/
    traces/
    screenshots/
    videos/
    network/
```

Not every test runner generates all of these folders. Create the root directory before execution, configure each reporter to write to the right path, and let the upload step tolerate missing directories. When running a multi-browser matrix or sharded jobs, give each job its own folder or artifact name to avoid overwrites and keep results mapped to their source.

## 2. Writing Artifacts During Execution

Critical evidence must be written incrementally rather than waiting for the suite to end. If the process is killed mid-run, aggregate reports may remain unclosed or unflushed; per-test logs and traces written incrementally still have a chance of surviving.

Recommended practices:

- Create artifact directories at the start of the job and write baseline metadata before launching tests.
- Write logs line-by-line or event-by-event with timestamps and test identifiers.
- Configure reporters to emit per-test results and save machine-readable reports.
- Save traces, screenshots, or videos under appropriate failure/retry policies.
- Record build, commit, browser, runtime version, worker, shard, seed, and non-sensitive config variables.
- Flush logs after key steps if processes or loggers buffer output.
- Use unique filenames keyed by run ID, test ID, or worker to prevent overwrites.

Example Playwright Test configuration:

```ts
import { defineConfig } from '@playwright/test';

export default defineConfig({
  outputDir: 'artifacts/browser/test-results',
  reporter: [
    ['list'],
    ['junit', { outputFile: 'artifacts/reports/junit.xml' }],
    ['html', { outputFolder: 'artifacts/reports/html', open: 'never' }],
  ],
  use: {
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },
});
```

JUnit and HTML reporters produce structured results and human-readable reports. Traces, screenshots, and videos provide test-level evidence. With retries, consider keeping traces from either the retry or the first failure depending on investigative needs; never retain only the final attempt's artifacts if the original failure vanishes on retry.

Options like `retain-on-failure` and `only-on-failure` assume the runner has time to process test outcomes. If the process is terminated abruptly, buffered test artifacts may be incomplete. Therefore, keep streaming progress logs and metadata continuously, treating test-level artifacts as supplementary evidence rather than the sole record.

## 3. Separating Artifact Collection from Test Execution

If a test command fails, the shell or CI platform normally marks the job failed and skips subsequent default steps. The upload step must have a condition allowing execution after failure. Exact syntax varies by CI platform, yet the general principles hold:

1. Run tests and let the exit code reflect the true result.
2. Always run the artifact collection or upload step while the runner can still orchestrate follow-up steps.
3. Tolerate certain missing files if tests stopped before creating them, while logging a clear warning.
4. Preserve the job's failed or cancelled status; a successful upload step must never turn a failing test run green.
5. Clean up temporary directories only after artifacts are persisted or confirmed by retention policy.

Do not mask test errors with exit code `0` just to reach the upload step. Use pipeline conditions so the upload step runs independently of test status. If a wrapper script must trap the exit code, save the original code and return it after recording required diagnostics.

## 4. GitHub Actions Configuration

In GitHub Actions, apply `if: always()` to the artifact upload step so it is evaluated even when tests fail. Example:

```yaml
name: Browser tests

on:
  pull_request:
  push:

jobs:
  e2e:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    strategy:
      fail-fast: false
      matrix:
        browser: [chromium, firefox, webkit]

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: npm

      - run: npm ci
      - run: npx playwright install --with-deps ${{ matrix.browser }}

      - name: Prepare artifact folders
        run: mkdir -p artifacts

      - name: Run tests
        run: npx playwright test --project=${{ matrix.browser }}

      - name: Upload test evidence
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: test-evidence-${{ matrix.browser }}
          path: |
            artifacts/
            test-results/
            playwright-report/
          if-no-files-found: warn
          retention-days: 14
```

`always()` ensures the upload step is considered even if the preceding test step failed or the job was cancelled under normal orchestration. However, completion is not guaranteed if the runner is lost, forcibly killed, powered off, or out of remaining time. Treat this configuration as best-effort rather than an absolute guarantee against data loss across all failure modes.

`fail-fast: false` lets remaining matrix jobs continue when one fails, allowing evidence collection from the other browsers. That increases runtime and resource usage; choose based on defect-detection needs. Including the browser in artifact names prevents matrix jobs from overwriting one another. When sharding, include the shard index in the name as well.

When pipelines are intentionally cancelled, check how the platform handles `always()` and job termination grace periods on your runner type. If a cleanup step is slow or risks hanging, never place it in an unbounded `always()` step; post-processing steps must be time-bounded so they do not block job termination.

## 5. GitLab CI Configuration

GitLab CI supports saving artifacts on job failure via `artifacts: when: always`. You can also declare JUnit reports to display test results in the pipeline UI:

```yaml
e2e-tests:
  image: node:22
  stage: test
  timeout: 30m
  script:
    - npm ci
    - mkdir -p artifacts/reports
    - npm run test:e2e
  artifacts:
    when: always
    expire_in: 14 days
    paths:
      - artifacts/
      - test-results/
    reports:
      junit: artifacts/reports/junit.xml
```

`when: always` tells GitLab to retain artifacts regardless of normal job success or failure. If the job times out or the runner stops before the upload phase begins, artifacts may still not be uploaded. Do not treat `when: always` as protection against data loss when a runner disconnects or is killed.

Declaring `reports:junit` lets GitLab parse structured test results. The JUnit file must exist and be valid; if tests are cancelled early, the file may be missing or incomplete. Therefore, also include raw logs and incrementally written evidence in `paths` to aid investigation when the report is unfinished.

## 6. Jenkins Pipeline Configuration

In a Jenkins Declarative Pipeline, the `post { always { ... } }` block is the right place to archive artifacts after stages finish:

```groovy
pipeline {
  agent any

  stages {
    stage('Test') {
      steps {
        sh 'mkdir -p artifacts'
        sh 'npm ci'
        sh 'npm run test:e2e'
      }
    }
  }

  post {
    always {
      archiveArtifacts artifacts: 'artifacts/**, test-results/**',
                       allowEmptyArchive: true
      junit testResults: 'artifacts/reports/junit.xml',
            allowEmptyResults: true
    }
  }
}
```

The `always` block runs when the pipeline reaches normal post-processing in its lifecycle, even if the test stage failed or the build was aborted. `allowEmptyArchive` and `allowEmptyResults` prevent missing reports from hiding the original failure, though they can also allow a job producing zero artifacts to pass the archive step silently. Log a warning when mandatory files are missing and monitor empty-artifact rates separately.

If a Jenkins agent is lost or a process is hard-killed, `post` cannot guarantee artifact archiving. Important files should be written and synced regularly to the workspace or an appropriate storage system; if higher durability is needed, stream logs to a centralized collector during execution.

## 7. Handling Cancelled Jobs or Stop Signals

Jobs can be cancelled by users, timeouts, concurrency policies, runner shutdowns, or resource loss. Platforms typically send stop signals such as `SIGINT` or `SIGTERM` before forcibly terminating processes. That grace period is the window to close browsers, flush logs, and record termination metadata, though you should never assume sufficient time is always available.

Design test harnesses for orderly shutdown:

1. Upon receiving a stop signal, stop starting new tests or tasks.
2. Request running tests to stop via the runner's cancellation mechanism.
3. Close browsers, connections, test servers, and job-created resources.
4. Write `cancelled`, `timeout`, or the termination signal to metadata.
5. Flush logs and close reporters if the runner has remaining time.
6. Let the CI post-processing step upload whatever files exist.

Do not swallow cancellation signals and keep running indefinitely. Conversely, do not call `process.exit()` immediately on signal receipt while loggers or reporters still have buffered data. Use framework-supported shutdown hooks with a teardown deadline so the process exits once its budget expires.

In wrapper scripts, you can write a stop marker to a separate file upon receiving a signal, but test actual behavior on your project's shell and runner. Signals may go to child processes rather than the parent shell; traps are not guaranteed to execute when machines power off or processes are force-killed. Never put full final report generation inside a signal handler, as the handler may lack the time or state required.

## 8. Preparing Artifacts for Mid-Run Termination

When a job is killed before the test runner finishes, only partial artifacts may remain. Make those partial files useful:

- Create output folders and write initial metadata before running tests.
- Write logs in real time or flush frequently.
- Save files per test or per worker instead of writing a single monolithic report only at suite completion.
- Record lists of started, completed, and in-progress tests if supported by the runner.
- Create `termination.txt` upon receiving a stop signal, recording the timestamp and signal type.
- Set `if-no-files-found: warn` or equivalent so uploads do not mask the original failure when some files were never created.
- Set the suite timeout lower than the job timeout so time remains for artifact upload.

Example initial metadata:

```json
{
  "runId": "ci-4821",
  "commit": "<commit-sha>",
  "job": "e2e-chromium",
  "browser": "chromium",
  "status": "running",
  "startedAt": "2026-12-11T03:00:00Z",
  "worker": 1,
  "shard": "1/2"
}
```

When tests finish normally, update status and completion time. When a job is cancelled, write the final status if possible. If the metadata file still reads `running`, that itself is a useful signal that the process may have been killed before shutdown completed. Values in the example are dummy placeholders; real metadata must come from CI variables and the live environment.

## 9. Security, Size, and Artifact Retention

Test artifacts may contain sensitive data: cookies, bearer tokens, auth headers, emails, personal info, test account data, internal URLs, or real system payloads. Before uploading, define what data is permitted for storage and who has access.

Safe practices:

- Use synthetic data and dedicated test accounts.
- Scrub tokens, cookies, passwords, secret headers, and personal data from HAR files, logs, screenshots, and metadata.
- Never archive `.env` files, private keys, credentials, or full database dumps.
- Restrict artifact read permissions to match repository/project access and organizational policy.
- Set retention periods aligned with investigation cycles and audit requirements.
- Cap video, trace, and log sizes; avoid uploading entire cache or dependency directories.
- Name artifacts with run ID, job, browser, and shard for traceability, without embedding secrets in filenames.

Choose retention based on pipeline type. Pull request artifacts may need only short retention; release or incident evidence may require longer retention per policy. Do not extend retention indefinitely for all artifacts, as storage grows rapidly and sensitive data persists longer than needed.

## 10. Monitoring Artifact Collection Quality

An upload step succeeding does not prove the pipeline collected the required evidence. Track these metrics:

- Percentage of failed jobs with valid JUnit/reports.
- Percentage of cancelled or timed-out jobs with at least logs and metadata.
- Rate of empty artifacts or missing mandatory files.
- Time from test completion to artifact availability.
- Mean and high-percentile artifact sizes.
- Rate of unopenable artifacts, unparseable reports, or incomplete traces.
- Count of secrets or sensitive data detected inside artifacts.

Periodically run a controlled test with an intentional test failure and a controlled job cancellation in a test environment. Verify artifacts are present, readable, linked to the right run, and free of secrets. Never test hard kills on live production release pipelines; use a dedicated test job to verify cancellation behavior.

## 11. Pre-Completion Pipeline Checklist

- [ ] Artifact directories are created before tests start.
- [ ] Run, commit, browser, worker, and configuration metadata are written upfront.
- [ ] Logs and per-test results are recorded during execution.
- [ ] Both machine-readable and human-readable reports are configured.
- [ ] Traces, screenshots, or videos are configured per investigative needs.
- [ ] Upload steps run after test failures and follow a policy for cancelled jobs.
- [ ] Missing files emit warnings without masking the original test failure.
- [ ] Suite timeouts leave buffer time for upload and cleanup.
- [ ] Artifact names are unique per browser, shard, or worker.
- [ ] Artifacts are scrubbed of secrets, access-restricted, and assigned retention periods.
- [ ] Test failure, job cancellation, and timeout scenarios have been verified in a test pipeline.
- [ ] Upload outcomes never alter the true pass/fail status of tests.

Collecting artifacts even when tests fail or jobs are cancelled ensures teams capture evidence right when incidents happen. When data is written incrementally, upload steps are properly conditioned, and metadata links every run, teams can trace failures, reproduce conditions, and improve CI/CD testing reliability.
