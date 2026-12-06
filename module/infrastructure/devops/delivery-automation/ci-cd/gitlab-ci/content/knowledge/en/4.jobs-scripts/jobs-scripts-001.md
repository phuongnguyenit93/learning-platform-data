# before_script, script, and after_script in the Job Lifecycle

This lesson belongs to the **Jobs and Scripts** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides you through designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying; it also helps learners manage artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

In GitLab CI/CD, each job describes a unit of work executed by GitLab Runner. The three sections `before_script`, `script`, and `after_script` allow you to organize preparation commands, main commands, and post-processing commands within a job's lifecycle. Understanding the exact execution order and shell environment of each section helps keep pipelines maintainable, easy to troubleshoot, and able to preserve necessary reports.

## 1. Role of Each Section

### `before_script`: Preparing Before Running the Main Work

`before_script` contains commands that need to run before `script`, such as checking tool versions, creating working directories, configuring the environment, or authenticating with required services. These commands are often used to standardize preparation steps across multiple jobs.

Examples:

```yaml
before_script:
  - echo "Job: $CI_JOB_NAME"
  - test -n "$CI_COMMIT_SHA"
  - mkdir -p reports
```

`before_script` can be declared under `default` to be shared across jobs. When a job declares its own `before_script`, the job's list replaces the default list; GitLab does not automatically concatenate the two lists.

### `script`: Commands Executing the Job's Task

`script` is the main part of the job and is typically where linters, tests, builds, packaging, or deployments run. This is the core keyword for a job to perform its work. `script` can be a single command string or a list of commands executed sequentially.

```yaml
unit_tests:
  script:
    - npm ci
    - npm run lint
    - npm test
```

If a command in the main section fails and returns a non-zero exit code, the job is typically marked as failed and GitLab does not continue running the remaining `script` commands in standard sequential execution. Intentional shell constructs can be used to handle errors, but test or build failures must not be masked because doing so prevents the pipeline status from accurately reflecting the result.

### `after_script`: Post-Processing After the Main Commands

`after_script` contains commands that run after the `script` section, typically used to collect diagnostic information, generate cleanup reports, or remove temporary files. This section is useful when certain post-job actions must run even if the main commands exit with an error.

```yaml
after_script:
  - echo "Finished job: $CI_JOB_NAME"
  - mkdir -p reports
  - printf 'after_script ran\n' > reports/cleanup.txt
```

`after_script` runs in a separate shell context. Therefore, it does not reuse exported shell variables, functions, aliases, or the current working directory changed in `before_script`/`script`. Changes made to files on the workspace persist and can still be used in subsequent artifact or cache upload steps.

Errors in `after_script` do not change the exit code of the `script` section and do not automatically turn a job into a failure if the main section succeeded. Therefore, do not place mandatory tests or deployment steps that determine release outcomes in `after_script`; place them in `script` so that the job status accurately reflects the outcome.

## 2. Execution Order in the Job Lifecycle

At a high level, a job is executed by the Runner in the following sequence:

```mermaid
flowchart TD
    A[Runner prepares environment] --> B[Fetch source code]
    B --> C[Restore cache]
    C --> D[Download artifacts from dependent jobs]
    D --> E[before_script]
    E --> F[script]
    F --> G[after_script]
    G --> H[Upload artifacts and cache]
    H --> I[Clean up job environment]
```

`before_script` runs immediately before `script`; these two sections are concatenated into the same shell context. `after_script` runs after the main section in a separate shell context. Only after that does the Runner upload artifacts and cache. This order explains why a file created in `after_script` can still be saved in the job's artifacts.

| Section | Timing | Common Purpose | Impact on Job Status |
| --- | --- | --- | --- |
| `before_script` | Before `script` | Prepare tools, directories, and environment | A failed setup command can fail the job and prevent the main section from running |
| `script` | Main execution section | Verification, build, packaging, deployment | The main section's exit code determines the normal success/failure status of the job |
| `after_script` | After the main section, before uploading artifacts/cache | Collect reports, clean up temporary files | Errors here do not alter the success/failure result of `script` |

The sequence above describes a job that has been started normally by a Runner. If a job is not executed by a Runner—for example, it remains pending or the Runner cannot start the job—these hooks cannot be treated as guaranteed to run.

## 3. Configuration Scope: Sharing and Per-Job Overrides

To avoid repeating preparation and post-processing commands, both sections can be declared under `default`:

```yaml
default:
  image: alpine:3.20
  before_script:
    - echo "Preparing $CI_JOB_NAME"
  after_script:
    - echo "Post-processing $CI_JOB_NAME"

stages:
  - test

unit_tests:
  stage: test
  script:
    - echo "Running tests"
```

In this example, `unit_tests` inherits `before_script` and `after_script` from `default`. If a job declares its own override for either keyword, the job-specific configuration replaces the corresponding configuration in `default`:

```yaml
lint:
  stage: test
  before_script:
    - apk add --no-cache shellcheck
  script:
    - shellcheck scripts/*.sh
```

The `lint` job runs the `shellcheck` installation command in its own `before_script`. It does not automatically run `echo "Preparing $CI_JOB_NAME"` from `default.before_script`. Because `lint` does not declare `after_script`, `default.after_script` still applies. This replacement rule lets each job clearly control its required steps, but it also means that when overriding, you must explicitly include any shared commands that the job still needs.

## 4. Complete Example: Testing and Saving Post-Job Reports

The example below uses an Alpine image to demonstrate a simple shell job. `before_script` creates an environment variable used in `script`; `after_script` creates an additional report file; `artifacts` saves both files after the hooks finish.

```yaml
default:
  image: alpine:3.20
  before_script:
    - export BUILD_LABEL="ci-${CI_COMMIT_SHORT_SHA}"
    - echo "Preparing job ${CI_JOB_NAME}"
  after_script:
    - mkdir -p reports
    - printf 'Post-processing for job %s ran\n' "$CI_JOB_NAME" > reports/after-script.txt

stages:
  - test

unit_tests:
  stage: test
  script:
    - echo "Testing version ${BUILD_LABEL}"
    - mkdir -p reports
    - printf 'Test result: PASS\n' > reports/test-result.txt
  artifacts:
    when: always
    paths:
      - reports/
    expire_in: 7 days
```

Job execution flow:

1. The Runner prepares the image, fetches source code, and processes input cache/artifacts if configured.
2. `before_script` sets `BUILD_LABEL` and prints the job name. Because `before_script` and `script` share the same shell context, `script` can read `BUILD_LABEL`.
3. `script` creates `reports/test-result.txt`. If the test commands return a non-zero exit code, the job is marked failed based on the main section's result.
4. `after_script` runs in a new shell context. It can still read CI variables such as `CI_JOB_NAME`, but cannot rely on the shell variable `BUILD_LABEL` exported in the previous step. It creates `reports/after-script.txt` in the same workspace.
5. The Runner uploads the `reports/` directory as an artifact. Because `after_script` runs before the upload step, both the test report and the post-processing report can be included in the artifact.

`artifacts: when: always` instructs GitLab to save artifacts even when the job fails, within supported artifact upload conditions. This approach is useful for retrieving test reports when a pipeline fails. Artifacts still have a retention period governed by `expire_in`; choose a retention duration suited to the project's investigation and storage needs.

## 5. Considerations When Designing Hooks

**Keep `before_script` short and repeatable.** Only include setup steps that the job genuinely requires. Heavy tool installations repeated across many jobs can slow down pipelines; consider using a pre-built image with the tools included or appropriate dependency caching.

**Place outcome-determining logic in `script`.** Unit tests, security checks, builds, and deployments must return accurate status to GitLab. Do not move critical commands to `after_script` because errors there do not determine job outcomes the way `script` does.

**Do not assume `after_script` shares shell state.** If data is needed across the two sections, write it to a file in the workspace and read it back in `after_script`, or use preconfigured CI/CD variables. Do not expect shell variables, aliases, functions, or `cd` directory changes to persist across the shell context boundary.

**Leverage the order before artifact upload.** `after_script` can generate reports, aggregate logs, or prepare files to save. Paths to save must be declared in `artifacts:paths`; merely creating a file without declaring its path will not make GitLab save it as an artifact automatically.

**Clean up safely.** Only delete temporary files or directories owned by the job. Do not put secrets into logs or artifacts. `after_script` is a useful post-processing step, not a guaranteed mechanism to roll back external changes or release remote resources in every scenario; for critical resources, establish expiration policies, independent reclamation mechanisms, or separate recovery procedures.

**Verify configuration with a real pipeline.** Use CI Lint to catch syntax errors and inspect the job in an actual pipeline run to confirm hook order, environment variables, artifacts, and failure behavior. Do not rely solely on valid YAML syntax to conclude that runtime behavior is correct.

## 6. Self-Check Scenarios

**Scenario 1:** `before_script` runs `export MODE=ci`, and `script` prints `$MODE`. Is the value `ci` preserved?

**Answer:** Yes. `before_script` and `script` run in the same shell context of the job, so a variable exported in the preparation section can be used in the main section.

**Scenario 2:** `script` creates `reports/test.xml`, and then `after_script` creates `reports/summary.txt`. Can both files be stored in the same artifact?

**Answer:** Yes, provided `artifacts:paths` declares the `reports/` directory and the artifact upload step completes normally. `after_script` runs before the upload step, so files it creates can still be included in the artifact.

**Scenario 3:** `script` succeeds, but a command in `after_script` fails. Does the job automatically transition to `failed`?

**Answer:** Not solely because of that error. An error in `after_script` does not alter the exit code of `script`; if a mandatory condition must determine whether the job succeeds or fails, place that condition in `script`.

**Scenario 4:** `default.before_script` installs a tool. A job declares its own `before_script` solely to print a message. Does the job still run the tool installation command from `default`?

**Answer:** No. A job's own `before_script` replaces the corresponding default list. Re-include the tool installation command if the job still needs it, or place the shared logic into an appropriate reusable configuration.

## Conclusion

`before_script` prepares the environment, `script` performs the task and determines the main outcome of the job, and `after_script` handles post-processing before the Runner uploads artifacts and cache. The first two sections share a shell context; `after_script` uses a separate shell context while still operating on the job's workspace. When properly combined with `default`, per-job overrides, and `artifacts`, teams can build readable pipelines, collect reports on failure, and maintain clear ownership of each step.
