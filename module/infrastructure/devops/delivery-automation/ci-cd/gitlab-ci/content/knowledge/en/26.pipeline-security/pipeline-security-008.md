# Restricting Download Permissions for Artifacts, Caches, and Sensitive Reports

CI/CD pipelines frequently produce data beyond source code: build files, test logs, coverage reports, security scan results, configuration files generated during deployment, and dependency caches. This data can contain internal information, system paths, test data, or even credentials if a job accidentally writes environment variables to a file. Therefore, pipeline security must control who can download data, which jobs can share data, and how long data is retained.

This lesson belongs to the **Pipeline Security** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module teaches GitLab CI/CD pipeline design with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also need to manage artifacts, caches, secrets, merge requests, and release environments to automate software delivery securely. This lesson focuses on restricting artifact download permissions, segregating caches, and protecting reports containing sensitive data.

## Objectives

After this lesson, you can:

- Distinguish artifacts, caches, report artifacts, and data passed between jobs.
- Use `artifacts:access` to restrict who can download artifacts by role.
- Select which files to store using `artifacts:paths`, `exclude`, `when`, and `expire_in`.
- Understand that reports can appear in merge requests and must be sanitized before upload.
- Design cache keys and cache policies to reduce data exposure and cache poisoning risks.
- Separate caches between trusted code and pipelines from untrusted forks/branches.
- Avoid using artifacts, caches, or dotenv reports as secret stores.
- Control job token, CI/CD variable, runner, and log permissions.
- Test download permissions using different user roles.

## 1. Distinguishing Artifacts, Caches, and Reports

All three mechanisms store job data, yet serve different purposes:

| Mechanism | Primary purpose | Examples | Risk to control |
| --- | --- | --- | --- |
| Job artifact | Save job outputs for download or passing to other jobs | Binaries, archives, test files, packages | Unauthorized users downloading files; files persisting longer than needed |
| Cache | Reuse dependencies or regenerable data to speed up pipelines | npm cache, Maven repository, compiler cache | Untrusted pipelines overwriting cache or reading another group's cache data |
| Report artifact | Provide structured data for GitLab to display/evaluate | JUnit, coverage, Code Quality, SAST | Sensitive content appearing in widgets, diffs, or report downloads |

Artifacts are typically outputs that need to be retained or passed along. Caches are performance optimizations and must be regenerable. Report artifacts are a type of artifact parsed by GitLab according to a specific schema; reports can be rendered directly in merge requests or pipelines.

Never treat caches as storage for release products. Never treat artifacts as secret stores. Never put tokens, private keys, passwords, or production data into any of the data types in the table above.

## 2. Controlling Who Can Download Artifacts

GitLab supports `artifacts:access` to restrict job artifact download permissions by project role. Common values:

| Value | Who can access by role |
| --- | --- |
| `all` | Everyone with project access, including Guest if project/visibility permits |
| `developer` | Developer and higher roles |
| `maintainer` | Maintainer and Owner |
| `none` | Prevents users from downloading artifacts through interfaces governed by this setting |

Example restricting internal build files to Developer and above:

```yaml
build_internal:
  stage: build
  script:
    - ./ci/build-internal.sh
  artifacts:
    access: developer
    paths:
      - dist/internal/
    expire_in: 3 days
```

Example allowing only Maintainers to download security investigation reports:

```yaml
security_evidence:
  stage: security
  script:
    - ./ci/run-internal-security-review.sh
  artifacts:
    access: maintainer
    paths:
      - reports/internal-security/
    expire_in: 1 week
```

`artifacts:access` controls job artifact access according to your GitLab version and capabilities. Verify the scope applied across the job page, artifact browser, API, and report widgets on your organization's instance; do not assume a UI setting automatically covers every API or token access path. For genuinely sensitive data, combine with project visibility, membership permissions, token scopes, and testing with the lowest-privileged account.

### When to Use `none`?

If an artifact does not need direct user downloads, consider `access: none`:

```yaml
internal_transfer:
  stage: build
  script:
    - ./ci/create-intermediate-output.sh
  artifacts:
    access: none
    paths:
      - build-output/
    expire_in: 1 day
```

Before applying this, verify whether downstream jobs still receive artifacts via `needs:artifacts` or `dependencies` on your GitLab version. User artifact download permissions and internal artifact transfer between jobs are separate paths; test the pipeline after changing the access level.

## 3. Saving Only Necessary Files

A job can create many temporary files: rendered configs, `.env` files, verbose logs, database dumps, credential files, home directories, or caches. Broad `artifacts:paths` entries such as `.` or `**/*` can accidentally upload all of these.

Example using an allowlist:

```yaml
package_app:
  stage: package
  script:
    - ./ci/package.sh
  artifacts:
    access: developer
    paths:
      - dist/app.tar.gz
      - dist/SHA256SUMS
    expire_in: 1 week
```

List only files required by users or downstream jobs. When specific files must be excluded, use `artifacts:exclude`:

```yaml
artifacts:
  paths:
    - dist/
  exclude:
    - dist/**/*.map
    - dist/**/.env
    - dist/**/debug-logs/**
  expire_in: 3 days
```

`exclude` must be tested against the actual directory layout; do not assume a pattern excludes all sensitive files. A safer approach is creating a dedicated staging directory containing only approved files, then declaring only those files in `paths`.

Never include in artifacts:

- `.env` or configuration files containing passwords or tokens.
- Private keys, kubeconfigs, cloud credentials, or Docker configs with auth.
- Database dumps or copies of real customer data.
- Logs containing Authorization headers, session cookies, or sensitive request bodies.
- Configuration files rendered from secret variables without sanitization.
- Home directories, `.ssh`, `.aws`, `.kube`, or user cache directories.

## 4. Using `expire_in` to Limit Retention

`expire_in` specifies how long job artifacts are stored before GitLab deletes them under storage policy. Example:

```yaml
artifacts:
  paths:
    - reports/test-summary.xml
  expire_in: 2 days
```

Choose retention according to purpose:

| Artifact type | Suggested retention to start design |
| --- | --- |
| Temporary debug logs | A few hours to a few days |
| Merge request JUnit/coverage | Long enough for review and investigation, e.g., 1 week |
| Intermediate artifacts between jobs | Only long enough for downstream jobs to finish |
| Official release packages | Store in Package Registry or release storage with appropriate retention |
| Audit reports | Per organizational retention and compliance policy |

Retention periods in the table are examples; choose according to operational needs and organizational policy. `expire_in` is a lifecycle control, not an access control. Artifacts can still be downloaded while they exist by authorized users. Some GitLab configurations also keep the latest pipeline's artifacts on a ref by default; check the keep-latest-artifacts setting before relying on `expire_in` to purge sensitive data.

If a file must not be stored, do not upload it and hope expiration removes it later. Not creating the artifact is the best safeguard.

## 5. Understanding `when: always` and Reports Uploaded on Job Failure

Regular job artifacts are uploaded by default when a job succeeds. `artifacts:when: always` tells GitLab to upload artifact paths even when the job fails, provided the runner completes the upload step.

Example saving logs to investigate test failures:

```yaml
integration_tests:
  stage: test
  script:
    - ./ci/run-integration-tests.sh --log test-output.log
  artifacts:
    when: always
    access: developer
    paths:
      - test-output.log
    expire_in: 3 days
```

This helps diagnostic logging, yet logs can contain sensitive data. Sanitize output before saving and restrict the access level. Do not use `when: always` for the entire workspace or raw logs without evaluating contents.

Report artifacts declared under `artifacts:reports` are collected by GitLab via a dedicated mechanism and are typically uploaded even when a job fails. This allows viewing test failures or security findings from failed jobs. Because reports can be displayed in the merge request UI, sanitize their contents before upload, even without `when: always`.

## 6. Protecting JUnit, Coverage, and Code Quality Reports

Test reports often contain test names, error messages, stack traces, file paths, input data, and sometimes actual fixture values. If tests use customer data or real tokens, reports can inadvertently expose them.

Example restricting reports to Developer and above:

```yaml
unit_tests:
  stage: test
  script:
    - mkdir -p reports
    - ./ci/run-tests.sh --junit reports/junit.xml
    - ./ci/sanitize-junit.sh reports/junit.xml
  artifacts:
    access: developer
    reports:
      junit: reports/junit.xml
    expire_in: 1 week
```

`sanitize-junit.sh` is a repository script. It must strip tokens, cookies, personal data, and sensitive content from failure messages before the file is uploaded. Better yet, use mock data or anonymized fixtures from the start.

Coverage reports can reveal internal paths, module names, or repository structure. Code Quality reports can reveal finding descriptions, paths, line numbers, and code context. Put only necessary information in reports; avoid attaching full source or config files.

If a report is displayed in an MR widget or diff annotation, anyone permitted to view the MR can read parsed portions of the data. Restricting file downloads does not mean data already rendered in widgets is hidden. Design reports assuming MR viewers can see their contents.

## 7. Protecting Security Reports and SBOMs

SAST, dependency scanning, secret detection, container scanning, and DAST reports can contain:

- Package names, versions, and dependency paths.
- Vulnerable files, lines, and code context.
- Internal URLs, endpoints, or environment hostnames.
- Exploit evidence descriptions or sample requests/responses.
- Detected secrets or credential-like strings.
- System architecture details and component versions.

Example declaring a security report:

```yaml
sast_scan:
  stage: security
  script:
    - ./ci/run-sast.sh --output gl-sast-report.json
    - ./ci/validate-security-report.sh gl-sast-report.json
  artifacts:
    access: maintainer
    reports:
      sast: gl-sast-report.json
    paths:
      - gl-sast-report.json
    expire_in: 1 week
```

Report files must conform to the schema supported by GitLab. `artifacts:access` can restrict artifact download permissions per configuration; how reports are processed and rendered in widgets still needs to be evaluated against MR view permissions and GitLab version.

Do not assume scan reports are a safe place to store full exploit evidence. Sanitize tokens and user data, limit detailed technical disclosures, and store sensitive evidence in a dedicated security management system with proper audit/access controls.

SBOMs can also expose internal dependencies or unreleased components. If an SBOM is internal-only, set appropriate access and link it in Releases only for authorized readers.

## 8. Never Pass Secrets via Dotenv Reports

Dotenv reports let a job produce an environment variable file so GitLab injects those variables into downstream jobs. This mechanism is useful for passing preview URLs or deploy metadata, but should never be used to pass passwords, access tokens, or private keys.

Appropriate example:

```yaml
deploy_review:
  stage: deploy
  script:
    - ./ci/deploy-review.sh
    - printf 'REVIEW_APP_URL=%s\n' "$(./ci/get-review-url.sh)" > deploy.env
  artifacts:
    reports:
      dotenv: deploy.env
    expire_in: 1 day
```

Unsafe example:

```dotenv
DATABASE_PASSWORD=real-production-password
DEPLOY_TOKEN=secret-token-value
```

Dotenv variables are forwarded as environment variables to downstream jobs, and the dotenv file itself is a report artifact. They can appear via artifacts/reports or logs if downloaded or printed. Pass only non-secret metadata such as URLs, deployment IDs, or image names. Use CI/CD variables or a secret manager for credentials and grant them only to jobs that need them.

## 9. Caches Are Neither Secret Stores Nor Security Boundaries

Caches are designed to speed up pipelines. GitLab can store caches by key and restore them in other jobs with the same key. If two pipelines can write/read the same cache, cache contents can be shared across branches or jobs depending on configuration.

Never store in caches:

- `.env`, tokens, private keys, or credential files.
- `~/.docker/config.json`, `.npmrc` with tokens, `.pypirc`, or cloud configs.
- Files containing sessions, cookies, or production data.
- Build outputs requiring integrity verification such as final release packages.

Cache only dependencies that can be re-downloaded or regenerated. Example npm cache:

```yaml
node_tests:
  image: node:22
  cache:
    key:
      prefix: "npm-v1"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

A cache key with a lockfile ensures dependency changes produce a new key. `policy: pull-push` lets the job restore and update the cache. Data in caches must still be treated as potentially stale or tampered with; package managers must verify integrity using the ecosystem's lockfiles/checksums.

## 10. Separating Caches Between Trusted and Untrusted Pipelines

A major risk is cache poisoning: a job from an untrusted branch or fork writes malicious content into a cache that a trusted job later restores. For example, a script could modify an executable in the cache directory or drop a configuration file that alters build behavior.

Mitigations:

- Enable and maintain cache separation between protected and non-protected branches if your instance provides it.
- Use cache keys namespaced by pipeline type, project, platform, and lockfile where needed.
- Never allow fork jobs to write to caches shared with release jobs.
- For untrusted pipelines, consider `policy: pull` to read only caches produced by trusted jobs.
- Use separate runners for fork pipelines and release pipelines.
- Purge/rotate caches if untrusted writes are suspected.
- Verify packages via checksums/lockfiles and never execute cached files blindly.

Example job that only restores caches:

```yaml
untrusted_mr_tests:
  stage: test
  cache:
    key:
      prefix: "npm-untrusted"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

`npm-untrusted` is an illustrative namespace. In production systems, ensure trusted jobs do not restore caches written by untrusted pipelines. If sharing a cache to save time is required, share only verified package cache contents while keeping write permissions restricted to trusted pipelines.

## 11. Separating Cache Keys by Content and Platform

Overly generic cache keys can cause jobs to reuse dependencies or binaries built for a different runtime/OS version.

Example:

```yaml
cache:
  key:
    prefix: "node22-linux-x64"
    files:
      - package-lock.json
  paths:
    - .npm/
```

When the runtime or platform changes, a new prefix creates a separate cache bucket. When caching compiler outputs or native dependencies, include the toolchain/platform in the key. For pure content dependency caches, the lockfile is a key component.

Do not use raw branch names as keys if branch names can contain special characters or normalize to collisions. You can use `CI_COMMIT_REF_SLUG` as one component, keeping length and collision possibilities in mind. Cache keys should reflect the cached data, not just the name of whoever ran the job.

## 12. Using `policy: pull`, `push`, and `pull-push`

`cache:policy` controls how a job interacts with the cache:

| Policy | Behavior | When appropriate |
| --- | --- | --- |
| `pull` | Restores cache, does not upload new cache | Many consumer jobs; untrusted pipelines |
| `push` | Uploads cache after job, does not restore prior cache | A designated producer job refreshing the cache |
| `pull-push` | Restores and uploads cache | Trusted job that both uses and updates cache |

You can designate a trusted job to update the cache while other jobs only read:

```yaml
warm_dependency_cache:
  stage: prepare
  cache:
    key:
      prefix: "trusted-npm"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: push
  script:
    - npm ci --cache .npm --prefer-offline
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

tests_use_cache:
  stage: test
  cache:
    key:
      prefix: "trusted-npm"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

In this example, the producer job runs on the default branch and consumer jobs only read the same key. Add protected branch conditions and runner policies appropriate to your project. Never let fork MR pipelines write into the `trusted-npm` namespace.

## 13. Protecting Artifacts Passed Between Jobs

Downstream jobs typically receive artifacts from upstream jobs via `needs:artifacts` or `dependencies`. Pass only required files:

```yaml
build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    access: developer
    paths:
      - dist/app.tar.gz
    expire_in: 2 days

scan_package:
  stage: security
  needs:
    - job: build_app
      artifacts: true
  script:
    - ./ci/scan-package.sh dist/app.tar.gz
```

`needs:artifacts: true` requests downloading artifacts from the specified job. For jobs that only wait on another job without needing files, set `artifacts: false`. Avoid downloading all unnecessary artifacts because they may hold sensitive files or expand exposure surface.

When a release job receives artifacts from an MR pipeline, especially a fork MR, treat that content as untrusted input. Never use artifacts from untrusted pipelines to deploy to production or publish packages merely because the file uploaded cleanly.

## 14. Protecting Data in CI/CD Variables and Job Logs

Artifacts/caches are part of the data exposure surface. Another common source is job logs.

Principles:

- Store credentials in masked and protected CI/CD variables where appropriate, or an integrated secret manager.
- Set narrow environment scopes so tokens appear only in jobs deploying to the matching environment.
- Never use `echo`, `env`, `printenv`, or `set -x` on variables containing secrets.
- Never print HTTP request headers, tokens, cookies, or configuration file contents.
- Never write secrets into dotenv, JUnit, JSON reports, or uploaded files.
- Avoid `CI_DEBUG_TRACE` on jobs with secrets; verbose traces can expose transformed values.
- Masking is a risk-reduction layer, not a guarantee against encoding/substrings or transformed outputs.
- Revoke credentials immediately when exposure is suspected; deleting logs/artifacts does not invalidate old credentials.

Example using variables without printing values:

```yaml
deploy_staging:
  stage: deploy
  script:
    - ./ci/deploy.sh
  environment:
    name: staging
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

`deploy.sh` reads required variables from the process environment and must not write them to logs or artifact files. Grant exact token scopes and least privilege to the job.

## 15. Trust Boundaries of Merge Requests and Forks

Merge request pipelines can run contributor-supplied code. That code can modify CI scripts, build tools, tests, dependency hooks, or commands executed in jobs. Therefore, marking a variable masked does not make it safe to pass into a job executing untrusted code.

Specifically for fork MRs:

- Never grant production secrets, deploy tokens, or cloud credentials to fork pipelines.
- Never allow forks to write to caches reused by protected branch/release pipelines.
- Never run privileged jobs on runners with host or sensitive internal network access.
- Use ephemeral runners or isolated environments for unreviewed code.
- Check settings allowing fork pipelines to run in the target project; users authorized to run pipelines in the target project context can shift privilege boundaries.
- Promote artifacts only after verifying source commits, checksums, and trusted build workflows.

Protected variables and protected runners help restrict access, but you must know the exact conditions under which GitLab exposes them in MR pipelines on your instance version. Never rely on a default setting as sole proof that forks cannot reach credentials.

## 16. Protecting Runners and Workspaces

Runners execute repository scripts. If a runner uses persistent workspaces or caches across jobs, leftover files can be read by subsequent jobs.

Good practices:

- Separate runners for untrusted pipelines, standard CI, and releases/deployments.
- Use ephemeral executors or wipe workspaces after jobs when possible.
- Never mount the Docker socket or host filesystem for untrusted jobs.
- Disable privileged mode unless an evaluated need exists.
- Restrict network egress to required services.
- Never run concurrent jobs with different trust levels on the same persistent host.
- Manage runner tags and runner usage permissions; tags are not an independent authentication mechanism.
- Keep runners/executors patched and restrict service account permissions.

If a runner is suspected of compromise, inspect caches, workspaces, artifacts, and credentials the runner ever accessed. Purge caches and revoke related tokens before resuming releases.

## 17. Comprehensive Example: Pipeline with Restricted Artifacts and Caches

The following example illustrates separating dependency caches, restricting artifacts, and sanitizing reports prior to upload. Sanitizer and test scripts are repository scripts.

```yaml
stages:
  - prepare
  - test
  - security
  - package

warm_cache:
  stage: prepare
  image: node:22
  cache:
    key:
      prefix: "trusted-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: push
  script:
    - npm ci --cache .npm --prefer-offline
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'

unit_tests:
  stage: test
  image: node:22
  cache:
    key:
      prefix: "mr-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
    - mkdir -p reports
    - ./ci/run-tests.sh --junit reports/junit.xml
    - ./ci/sanitize-junit.sh reports/junit.xml
  artifacts:
    access: developer
    reports:
      junit: reports/junit.xml
    expire_in: 1 week
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

security_scan:
  stage: security
  script:
    - ./ci/run-sast.sh --output gl-sast-report.json
    - ./ci/sanitize-security-report.sh gl-sast-report.json
  artifacts:
    access: maintainer
    reports:
      sast: gl-sast-report.json
    expire_in: 1 week
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

package_app:
  stage: package
  script:
    - ./ci/package.sh
  artifacts:
    access: developer
    paths:
      - dist/app.tar.gz
      - dist/SHA256SUMS
    exclude:
      - dist/**/*.env
      - dist/**/debug-logs/**
    expire_in: 3 days
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
```

This is a skeleton example; `run-tests.sh` and the sanitizer scripts are repository scripts. The `warm_cache` job builds a dedicated cache for protected default branch pipelines. If adding a default-branch test job, that job can restore `trusted-node22` using `policy: pull`. MR tests use a separate `mr-node22` namespace and can update that cache without writing to the trusted cache. If protected/non-protected cache separation is enabled, keep namespaces and cache expectations consistent with the suffixes/separation GitLab applies on your instance.

`artifacts:access` restricts downloads by role within GitLab's supported scope; report widgets, APIs, and internal artifact transfer permissions must be tested separately on your instance version. Never put sensitive data in reports assuming access levels will hide every rendered field.

## 18. Testing Access Permissions and Leak Risks

Do not merely read YAML and conclude artifacts/caches are protected. Verify using representative accounts and pipeline types.

| Test scenario | Expected result |
| --- | --- |
| Guest opens artifact set with `access: developer` | Cannot download file through restricted access paths |
| Developer opens `access: maintainer` artifact | Cannot download if permission requires Maintainer or higher |
| Maintainer opens internal artifact | Can download per policy |
| Downstream job uses `needs:artifacts` | Receives required files after access policy is applied |
| Fork MR runs tests | Receives no production secrets and does not write to trusted cache |
| Failed job report | Required report still uploads but is sanitized |
| MR viewer opens test/security widget | Sees only content approved for display to that audience |
| Artifact expires | File is deleted per retention policy; official release package remains in registry |
| Job log has debug enabled | No tokens or credentials appear in trace |

Testing procedure:

1. Create a test artifact with non-sensitive files and declare the intended access level.
2. Use Guest, Developer, and Maintainer accounts to attempt downloads via the UI.
3. If the API is used in your organization, test the exact API endpoints using tokens for each role.
4. Inspect report rendering in MR and pipeline widgets.
5. Test downstream artifact transfer after changing `artifacts:access`.
6. Create a test MR from a fork or untrusted branch and confirm secrets/caches are isolated.
7. Inspect cache keys, policies, and protected/non-protected cache separation settings.
8. Inspect logs, artifact archives, and reports for unintended tokens, personal data, or config files.
9. Verify `expire_in` and latest-artifact retention policies on the instance.

Never use real credentials or production data for leak testing. Create low-privilege test tokens and mock data, then revoke tokens once done.

## 19. Responding When Artifact or Cache Exposure Is Suspected

If credentials or sensitive data are found in artifacts, caches, reports, or logs:

1. Stop pipelines/jobs that may continue disseminating data.
2. Revoke or rotate credentials at the issuing system.
3. Identify the project, pipeline, job, artifacts, and users who may have downloaded the data.
4. Delete artifacts/caches per GitLab administration and retention procedures; ask administrators to purge stored data if needed.
5. Inspect report widgets, job logs, package registries, and downstream copies.
6. Identify root cause: overly broad paths, unsanitized logs, shared cache keys, or persistent runners.
7. Fix the pipeline and add checks to prevent recurrence.
8. Document the incident and notify per internal procedures.

Deleting artifacts does not replace revoking credentials. If a file was downloaded or a token appeared in logs, assume the data may have been copied.

## 20. Common Issues

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Guest can download build files | `artifacts:access` left at default `all` or broad project visibility | Set appropriate access level and retest with a Guest account |
| Sensitive report still visible in MR | Report rendered in widget or diff | Sanitize report before upload and control MR view permissions |
| Artifact contains `.env` | `paths` too broad or exclude did not match | Use a staging directory allowlist and inspect the archive |
| Artifact persists longer than expected | `expire_in` unset or latest artifact retention keeps it | Check expiration and project keep-latest-artifacts setting |
| MR pipeline overwrites default branch cache | Shared cache key and untrusted job has push policy | Separate keys, enable protected cache separation, use `pull` for untrusted consumers |
| Builds differ across jobs | Cache key omits lockfile/runtime/platform | Add `cache:key:files` and appropriate prefixes |
| Secret appears in dotenv | Used dotenv to pass credentials | Remove secret variables from dotenv, rotate credentials, and use secret manager/CI variables |
| Downstream job misses artifact | Wrong `needs`/`dependencies` or access policy affects transfer | Check dependencies and test internal transfer on your GitLab version |
| API downloads despite UI block | Difference in API/token permissions or endpoint/version | Check API scopes and actual access settings; do not rely solely on UI |
| Token appears in trace | `set -x`, debug trace, or script printing variables | Disable tracing, sanitize logs, and rotate token |

## Completion Checklist

- [ ] Distinguish artifacts, caches, and report artifacts.
- [ ] Choose `artifacts:access` according to the roles needing downloads.
- [ ] Upload only required files via `artifacts:paths` and exclude disallowed files.
- [ ] Set `expire_in` as needed and check latest-artifact retention.
- [ ] Sanitize JUnit, Code Quality, security, and coverage reports before upload.
- [ ] Never use dotenv reports to pass secrets.
- [ ] Cache only regenerable dependencies; never cache credentials.
- [ ] Separate caches between protected and untrusted pipelines; use appropriate `policy`.
- [ ] Pass minimal artifacts via `needs:artifacts` or `dependencies`.
- [ ] Restrict CI/CD variables, job tokens, runners, and job logs.
- [ ] Test UI, API, report widgets, and downstream transfers by role.
- [ ] Have procedures to revoke credentials and handle data exposure.

By restricting who can download, storing only necessary files, separating caches across trust boundaries, and sanitizing reports before upload, pipelines can supply sufficient evidence for builds/reviews while reducing internal data leak risks.
