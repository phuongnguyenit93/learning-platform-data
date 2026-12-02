# Limit permissions and avoid exposing secrets to untrusted code

A CI/CD pipeline can execute code submitted by contributors via pull requests, install dependencies, execute Maven/Gradle plugins, run tests, and build artifacts. All of these steps can execute arbitrary code inside the runner. If the pipeline simultaneously has repository write access, Maven Central tokens, or signing keys, an unreviewed change can turn a test job into an unauthorized release path or leak credentials.

For JVM libraries published to Maven Central, the critical boundary is **code under verification versus code permitted for release**. Pull requests, unprotected branches, and artifacts produced by them must be treated as untrusted data. They may run necessary checks in a permission-restricted environment. Only release jobs sourcing from a protected tag/commit, passing an approval gate, and receiving required secrets are allowed to sign or publish.

This lesson belongs to the **CI/CD Integration** chapter, focusing on how to restrict CI identity permissions, classify triggers by trust level, protect secrets and signing keys, configure release jobs for Maven Central, and safeguard runners, caches, and artifacts.

## 1. Understanding trust boundaries in a pipeline

Not every job within the same workflow has the same trust level. A pipeline may process multiple input sources:

- Pull requests from forks or unreviewed contributors.
- Pull requests from branches within the same repository.
- Pushes to development branches.
- Pushes to protected branches.
- Release tags created by authorized personnel.
- Manually triggered workflows.
- Workflows running after another workflow completes.
- Artifacts or caches created from a previous run.

Each source has varying ability to modify code, build scripts, POMs, Gradle settings, workflow YAML, or files executed in the pipeline. A change in `pom.xml`, `build.gradle.kts`, a Maven extension, or a Gradle plugin can execute code during the build. Therefore, a job merely running `mvn verify` or `gradle check` does not make it safe to receive secrets.

### 1.1. Dividing the pipeline into permission zones

| Zone | Input source | Recommended permissions | Secrets |
|---|---|---|---|
| Pull request verification | Code awaiting review, including forks | Read source, run tests, generate reports | No Central token or signing key |
| Main branch verification | Commits that passed the review process | Read repository, run tests and quality checks | Only strictly necessary secrets, narrowly scoped |
| Release preparation | Protected tag/commit | Read source, produce artifacts and provenance | May receive signing secret if needed |
| Publish | Release that passed gates | Permission to send deployment to Central | Central token and signing key, in this job only |
| Consumer verification | Published public artifact | Read Maven Central, run consumer tests | No write permissions or publish secrets needed |

A pipeline can use multiple workflows or multiple jobs. Whichever structure is chosen, ensure that jobs running untrusted code cannot obtain secrets from release jobs, shared runners, caches, or artifacts.

### 1.2. Build scripts are also executable code

Java/Kotlin files are not the only places that can contain dangerous code. The following locations can alter CI behavior:

- `pom.xml`, Maven extensions, and plugin configurations;
- `.mvn/extensions.xml`, `.mvn/maven.config`, wrapper scripts;
- `build.gradle`, `build.gradle.kts`, `settings.gradle(.kts)`;
- Gradle init scripts, convention plugins, and dependency resolution rules;
- workflow YAML, shell scripts, Makefile, and Dockerfile;
- test code, annotation processors, code generators, and integration tests.

Do not grant credentials to a job simply because its stated purpose is “test”. That job executes all code and plugins declared by the build.

## 2. Classifying triggers by trust level

Triggers determine when a workflow runs and in which repository context. Identify the actual source code checked out and the token permissions in each trigger.

| Trigger | Common usage | Safe handling |
|---|---|---|
| `pull_request` | Verify changes awaiting review | Run tests without secrets, read-only token |
| `push` to development branch | Verify pushed commits | Do not grant publish permissions |
| `push` to release tag | Initiate release workflow | Accept only protected tags and verify the exact commit |
| `workflow_dispatch` | Manual execution | Verify ref, runner permissions, and protected environment |
| `pull_request_target` | Process PR metadata in base repository context | Do not check out or execute PR code |
| `workflow_run` | Run workflow after another workflow completes | Do not trust artifacts or data from prior workflow without verification |

Do not judge trust solely by trigger name. For example, `push` can occur on an unprotected experimental branch; `workflow_dispatch` can let users pick an arbitrary ref if unrestricted; tags can also be created by unauthorized users if the repository lacks protection rules.

### 2.1. Pull requests from forks

Pull requests from forks require special caution because the submitter controls the entire source code and build configuration in their branch.

In GitHub Actions, `pull_request` workflows run in the pull request context. Standard repository secrets are not passed to fork workflows; `GITHUB_TOKEN` for fork pull requests defaults to read-only permissions. However, check repository/organization settings because token permission policies can be modified. Pull requests from branches in the same repository are still unreviewed code; do not assume they are safe to receive secrets simply because they did not come from a fork.

For all pull requests:

- Run only the steps needed to compile, test, and run quality checks.
- Do not place Central username/password, GPG private key, or passphrase into the environment.
- Do not use a release runner that has access to signing keys.
- Do not download artifacts from a PR and execute them in a privileged job.
- Do not allow PR workflows to write tags, create releases, or publish packages.
- Keep `GITHUB_TOKEN` at minimal read permissions.

### 2.2. Internal pull requests must also be restricted

A contributor with permission to create branches in the repository can still submit unreviewed changes. If a repository workflow references repository-level secrets in a `pull_request` job, modified code from the PR could attempt to read or exfiltrate those secrets.

Therefore, do not rely on distinguishing “fork” versus “same repository” as the sole security boundary. Place the Central token and signing key in a protected environment usable only by the release job; do not declare them at the workflow or repository level if verification jobs can access them.

## 3. Avoid misusing pull_request_target and workflow_run

Some triggers can run workflows with target repository permissions or in a context with secrets. Combining them with checking out and executing untrusted code can introduce severe vulnerabilities into the pipeline.

### 3.1. pull_request_target

`pull_request_target` runs the workflow in the context of the base repository. The workflow can receive secrets and `GITHUB_TOKEN` with permissions per repository configuration. This trigger is useful for metadata tasks like adding labels, commenting, or managing issues.

Risk arises when a workflow:

1. Uses `pull_request_target`.
2. Checks out a commit or branch controlled by the PR submitter.
3. Runs scripts, builds, tests, package managers, or plugins from that code.
4. Simultaneously has secrets or write-scoped tokens.

Do not run Maven, Gradle, shell scripts, tests, or any build step from the PR head in this privileged workflow. If PR metadata needs analysis, read only the required data fields and never pass untrusted content into shell commands.

### 3.2. workflow_run

`workflow_run` can launch a new workflow after another workflow finishes. The subsequent workflow may have secrets or higher privileges than the initial workflow. Therefore, artifacts and outputs of the prior workflow must be treated as untrusted data, especially when the prior workflow was triggered by a pull request.

Do not use a privileged workflow to download and run scripts or binaries from PR-generated artifacts. If artifacts must be retrieved for inspection:

- Verify the source workflow, event, repository, commit SHA, and run ID.
- Read only necessary files; do not execute their contents.
- Verify checksums and provenance via a defined mechanism.
- Do not pass PR artifacts into the release job.
- Ideally, have the release job build directly from a protected tag/commit.

### 3.3. Do not interpolate PR data directly into shells

Branch names, PR titles, issue bodies, commit messages, and tag names can all contain user-controlled strings. Avoid direct interpolation into scripts:

~~~yaml
- name: Print pull request title
  run: echo "${{ github.event.pull_request.title }}"
~~~

Values interpolated into a script before the shell runs can alter the command. If that data must be used, pass it through an environment variable and quote it safely:

~~~yaml
- name: Print pull request title
  env:
    PR_TITLE: ${{ github.event.pull_request.title }}
  run: printf '%s\n' "$PR_TITLE"
~~~

An environment variable does not by itself make data trustworthy; still quote it and never use it as part of an executable command, path, or shell expression.

## 4. Granting least privilege to the CI token

CI typically provides an automatic token to check out source, read the repository, or call APIs. This token is separate from the Maven Central publishing token and GPG signing key.

In GitHub Actions, `GITHUB_TOKEN` is generated per workflow run and its permissions can be restricted with `permissions`. Set no permissions by default, then grant only the required permissions per job:

~~~yaml
permissions: {}

jobs:
  verify:
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<FULL_REVIEWED_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Verify
        run: ./mvnw --batch-mode clean verify
~~~

Replace `<FULL_REVIEWED_COMMIT_SHA>` with the verified full commit SHA of the action. In production pipelines, pin actions by full commit SHA to prevent an action tag's contents from changing unexpectedly.

`contents: read` is sufficient for many checkout and build jobs. If a job needs to post comments, update checks, or create releases, grant the exact corresponding scope in that job alone after risk evaluation. Do not grant `write-all` or repository write permissions to the entire workflow just so one small step can call an API.

### 4.1. Limiting token write permissions

Several principles:

- Set `permissions: {}` at the workflow level if possible, then open exact permissions per job.
- Use `contents: read` for standard builds/tests.
- Do not grant `contents: write`, `packages: write`, or admin permissions if the job does not need them.
- Do not pass `GITHUB_TOKEN` to scripts or actions that do not need it.
- Use `persist-credentials: false` in checkout if subsequent steps do not need Git credentials.
- Check default repository and organization permissions, especially the token policy for fork pull requests.
- Do not confuse `GITHUB_TOKEN` permissions with Central secret permissions.

A job with `contents: read` can still execute malicious code on the runner and send readable data over the network. Minimal token permissions reduce blast radius, but they do not replace runner isolation and withholding secrets.

## 5. Protecting the Central token and signing key

A Maven Central release typically requires at least two independent credential groups:

1. **Central publishing token:** authenticates the publisher with Central Publishing Portal.
2. **Signing key:** private key and passphrase used to sign artifacts.

There are also CI tokens, internal repository credentials, or credentials to retrieve secrets from a secret manager. Do not use a single token for all purposes.

### 5.1. Placing secrets in the right secret store

For GitHub Actions, prefer environment secrets bound to a release environment, e.g. `maven-central-release`. Configure the environment to:

- Allow deployments only from defined protected branches/tags.
- Require reviewer approval before the job receives environment secrets.
- Restrict who can approve releases.
- Use wait timers or additional protection rules if the process requires them.
- Disallow standard PR workflows from referencing this environment.

For GitLab CI, use CI/CD variables marked protected and masked/hidden as supported by your GitLab version, available only on protected branches/tags. Configure protected environments to restrict who can deploy. Marking a variable as masked is not an absolute guarantee that the secret cannot be leaked; malicious code can still exfiltrate the value without printing it verbatim.

### 5.2. Supplying secrets only to jobs that genuinely need them

Do not declare Central tokens at the workflow/global environment level if all jobs can access them. Supply secrets only to the publish job or step that needs them, after environment protection has passed.

For Maven, `settings.xml` can reference environment variables:

~~~xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>${env.CENTRAL_USERNAME}</username>
            <password>${env.CENTRAL_PASSWORD}</password>
        </server>
    </servers>
</settings>
~~~

The `central` ID must match the `publishingServerId` of the Central Publishing Maven plugin if that plugin is used. Environment variables must be supplied from the protected environment when the publish job runs.

With Gradle, credentials can be read using the Provider API:

~~~kotlin
val centralUsername = providers.environmentVariable("CENTRAL_USERNAME")
val centralPassword = providers.environmentVariable("CENTRAL_PASSWORD")
~~~

Read and use the provider only in the required publishing configuration. Do not print values to build files, task outputs, exception messages, or logs.

### 5.3. Signing keys must be protected separately

The GPG private key can be stored in a secret store as an encrypted secret. When the release job needs to sign:

- Import the key only on the release runner/job.
- Keep the key file and keyring in a temporary directory with restricted access permissions.
- Never commit the key, passphrase, or keyring file.
- Never print secret contents, environment variables, or commands containing the passphrase.
- Never upload keyrings, Maven settings with credentials, or Gradle/Maven directories containing secrets as artifacts/caches.
- Delete temporary files when the job ends; prefer ephemeral runners.
- Maintain a revocation/key rotation procedure in case of exposure.

Do not confuse the public key used to verify signatures with the private key used to sign. The public key can be published per the verification workflow; the private key and passphrase must always remain secret.

### 5.4. Do not use command lines to pass secrets

Avoid passing tokens or passphrases directly as command-line arguments, as they can appear in process lists, debug logs, or runner traces. Use the secret store and environment variable/credential provider as documented by the action or plugin.

Do not enable `set -x`, Maven debug `-X`, Gradle `--debug`, or dump the entire environment in jobs with credentials unless a verified secret-filtering mechanism is in place. CI masking is no substitute for avoiding generating logs that contain secrets.

## 6. Protecting release tags and protected environments

Release jobs are often triggered by tags like `v2.1.0`. A tag is a name pointing to a commit; if an unauthorized person can create or move tags, they can attempt to launch the release job from unapproved source.

Therefore, protect both layers:

- **Tag/ref:** only release managers or authorized automation may create matching tags; restrict tag deletion/movement.
- **Environment:** only the release job is permitted to deploy, and secrets are available only after the approval gate completes.

### 6.1. Verifying tags before publishing

The release workflow should verify:

- The ref is a tag, not a branch.
- The tag follows the project's version convention.
- The tag points to a commit reviewed/merged into a protected release branch.
- The version in the tag matches the Maven/Gradle and POM version.
- The checked-out commit is the exact commit that passed verification.
- No changes occurred to source or build scripts between verification and publish.

Do not use the tag name as the version without validation. Tag strings can contain unexpected characters or violate the project's versioning convention.

### 6.2. Environment approval is a gate, not a source check

A protected environment controls who can deploy and when secrets are supplied. Reviewers still need to inspect the source commit, tag, release manifest, bundle, and test results. A protected tag pointing to the wrong commit can still produce an incorrect release if the gate only checks that the tag exists.

## 7. Separating verify and publish into independent jobs

The verify job processes code that may be untrusted, so it receives neither the Central token nor the signing key. The publish job runs on a protected tag, receives secrets via a protected environment, and builds from the exact source revision.

An illustrative GitHub Actions workflow:

~~~yaml
name: Verify and publish

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]
    tags: ['v*']

permissions: {}

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    strategy:
      matrix:
        java: ['17', '21']
    steps:
      - uses: actions/checkout@<FULL_REVIEWED_COMMIT_SHA>
        with:
          persist-credentials: false
      - uses: actions/setup-java@<FULL_REVIEWED_COMMIT_SHA>
        with:
          distribution: temurin
          java-version: ${{ matrix.java }}
      - name: Verify without publishing credentials
        run: ./mvnw --batch-mode clean verify

  publish:
    if: github.ref_type == 'tag'
    needs: verify
    runs-on: ubuntu-latest
    environment:
      name: maven-central-release
    permissions:
      contents: read
    concurrency:
      group: central-release-${{ github.ref }}
      cancel-in-progress: false
    steps:
      - uses: actions/checkout@<FULL_REVIEWED_COMMIT_SHA>
        with:
          ref: ${{ github.ref }}
          persist-credentials: false
      - uses: actions/setup-java@<FULL_REVIEWED_COMMIT_SHA>
        with:
          distribution: temurin
          java-version: '21'
          server-id: central
          server-username: CENTRAL_USERNAME
          server-password: CENTRAL_PASSWORD
      - name: Publish release
        env:
          CENTRAL_USERNAME: ${{ secrets.CENTRAL_USERNAME }}
          CENTRAL_PASSWORD: ${{ secrets.CENTRAL_PASSWORD }}
        run: ./mvnw --batch-mode -Prelease deploy
~~~

The `<FULL_REVIEWED_COMMIT_SHA>` strings are placeholders; replace them with verified full commit SHAs of each action. GitHub Actions expression placeholders in the example must be filled in properly before use. The example only illustrates the structure and needs adaptation to the project's Central plugin and signing configuration.

Points to maintain:

- `verify` runs for pull requests, branches, and tags but receives no publishing secrets.
- `publish` runs only when the ref is a tag and `verify` succeeds.
- `maven-central-release` must be configured with required reviewers and deployment ref/tag restrictions.
- Central username/password are environment secrets, supplied only in the publish job.
- `setup-java` uses environment variable names for `server-username` and `server-password`; actual values are injected from the secret store.
- The release job checks out the tag explicitly and builds from that tag.
- Never download artifacts created by a pull request and pass them directly into the publish job.

If the workflow requires GPG signing, add the private key and passphrase only to the publish job in the manner supported by the action/plugin. Do not grant them to `verify`.

### 7.1. Rebuild from tag or transfer artifacts between jobs?

Rebuilding in the publish job from a protected tag reduces the risk of accidentally using PR-generated artifacts. In return, ensure the same commit, Maven/Gradle Wrapper, plugin versions, JDK, and configuration are used in verify and publish.

If you want to promote the exact tested artifact rather than rebuilding, use only artifacts created from a protected commit/tag by a trusted workflow. Verify the run ID, commit SHA, checksums, and provenance before signing/publishing. Do not take artifacts from a PR workflow merely because file names and versions match.

### 7.2. Avoiding two release jobs running concurrently

Use a concurrency group or equivalent lock mechanism to prevent two workflows from publishing the same version simultaneously. Configure it not to auto-cancel an in-progress publish job if the publisher does not support safe cancellation. When a job is interrupted, check the deployment status on Central before retrying to avoid creating duplicate deployments or misinterpreting results.

## 8. GitLab CI example with protected tags and variables

GitLab CI can separate verify and publish using the same principles. Condensed example:

~~~yaml
stages:
  - verify
  - publish

verify:
  stage: verify
  image: maven:3.9-eclipse-temurin-21
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'
  script:
    - ./mvnw --batch-mode clean verify

publish:
  stage: publish
  image: maven:3.9-eclipse-temurin-21
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
    - when: never
  environment:
    name: maven-central-release
  script:
    - ./mvnw --batch-mode -Prelease deploy
~~~

This is a skeleton example. In GitLab, you must configure:

- Release tag patterns as protected tags creatable only by release managers.
- Central username/password, signing key, and passphrase as protected CI/CD variables.
- Environment `maven-central-release` as a protected environment restricting who can deploy.
- Verify job receives no protected variables and does not use runners with release keyrings/credentials.
- Publish runner is isolated and has required repository access.
- `CI_JOB_TOKEN` is restricted to necessary permissions and allowlists; do not open access to other projects if the job does not need it.

`masked` or `hidden` helps limit displaying values in the UI/logs, while `protected` restricts which refs can receive variables. Check merge request pipeline and fork settings for your GitLab version; do not assume all MR types share the same variable and token policies.

## 9. Protecting runners, caches, and artifacts

Secrets do not leak only through command lines. Runners, caches, and artifacts can become data transfer channels between untrusted jobs and release jobs.

### 9.1. Runners

Prefer ephemeral runners or runners freshly provisioned for each release job. If using self-hosted runners:

- Separate release runners from runners accepting pull requests.
- Never allow untrusted jobs to run on runners holding GPG keys, Maven settings, or internal network access.
- Use low-privilege OS accounts and isolated workspaces.
- Never reuse a home directory containing credentials across jobs.
- Delete workspaces and temporary files after jobs; check for lingering background processes and services.
- Restrict network egress to required services if infrastructure permits.

An untrusted job can leave behind processes, config files, binaries, or runner environment modifications. Simply deleting the workspace directory is not enough on persistent, shared runners.

### 9.2. Caches

Caches can hold dependencies, build outputs, or configuration files. Never cache:

- `settings.xml` containing credentials;
- GPG keyrings or private keys;
- `.env` files;
- tokens or files containing secrets;
- a release runner's home directory containing credentials;
- unverified artifacts from untrusted workflows.

Never share a cache writable by untrusted pull requests and restored in release jobs. Separate cache keys by OS, toolchain, lockfile, and trust boundary; release jobs can skip caching or use read-only caches created by trusted workflows.

### 9.3. Artifacts

Artifacts created by PRs can contain malicious executables, scripts, JARs, or config files. Never download PR artifacts and execute them in a job with secrets. If PR artifacts need inspection, extract and analyze them in a sandboxed environment with no credentials.

For release artifacts:

- Bind to commit SHA, tag, workflow run ID, and version.
- Generate checksums and store them with the release record.
- Verify provenance before promoting.
- Never allow artifact files to overwrite scripts or workflows in the publish job.
- Never include secrets, settings, or keyrings in uploaded artifacts.

### 9.4. Pinning pipeline actions and dependencies

Third-party actions can run code on the runner and access tokens/secrets granted to the job. You should:

- Pin actions by reviewed full commit SHA.
- Use only necessary actions from trusted publishers.
- Monitor security advisories and upgrade SHAs deliberately.
- Avoid actions requesting overly broad permissions.
- Pin Maven/Gradle plugins and dependencies per project policy.
- Use dependency verification/lockfiles where appropriate.

Pinning a SHA fixes action contents at a commit; it does not by itself prove an action is safe. You still need to review source code, publisher, and requested permissions.

## 10. Protecting workflow input data and logs

PR, branch, tag, and commit data can be used as script inputs. Avoid direct interpolation into shells, SQL, file paths, or system commands.

Do not print the entire environment for debugging in jobs with secrets. Also do not use `set -x`, Maven debug `-X`, Gradle `--debug`, or dump the full environment in jobs with credentials unless a verified secret-filtering mechanism is in place.

Check for common leak paths:

- Exceptions or stack traces containing URLs with tokens.
- Maven/Gradle logs printing repository URLs or credentials.
- Test failures dumping system properties and environment variables.
- Cache/artifact uploads containing `settings.xml`, `.gradle/gradle.properties`, or keyrings.
- Build scans or telemetry sending sensitive data to external services.
- Shell scripts writing secrets to temporary files without deleting them.
- Secrets being encoded/transformed so masking fails to detect them.

Masking is a display aid, not a mechanism preventing malicious code from reading secrets. The primary defense remains withholding secrets from untrusted jobs.

## 11. When to use OIDC and short-lived credentials?

If CI needs to access a cloud secret manager or federation-supporting service, prefer OIDC/workload identity to exchange workflow identity for short-lived credentials instead of storing long-lived cloud keys in CI.

However, do not assume Maven Central Publishing Portal natively supports OIDC for all configurations. For Central, use the publishing token type supported by the Portal and publishing plugins; protect that token with environment/variable scopes, approvals, and rotation. OIDC can help a job retrieve secrets from a secret manager, but it does not turn a Central token into an OIDC token if the Portal/plugin does not support that mechanism.

Clearly separate:

- CI identity used to check out or call repository APIs.
- Identity used to access the secret manager.
- Central publishing token used to submit deployments.
- GPG private key used to sign artifacts.

Each identity has its own permissions, lifecycle, and revocation procedure.

## 12. Incident handling when secret exposure is suspected

If a token or signing key is discovered in logs, artifacts, caches, or runners:

1. Stop pending or unstarted release workflows if they might continue using the exposed secret.
2. Revoke/rotate the Central token in Portal or the secret store per organizational procedure.
3. If the private signing key was exposed, assess impact, transition to a new key, and update verification/fingerprint publication processes.
4. Delete or restrict access to logs, artifacts, and caches containing sensitive data.
5. Inspect Central deployment history, GAVs, and publish timestamps to detect unintended releases.
6. Inspect persistent runners, service accounts, workflow modifications, and audit logs.
7. Restore the pipeline from a reviewed configuration, run consumer/release verification, and document the incident.

Do not merely delete a log line and consider the incident closed. If a secret was ever exposed to a job capable of executing untrusted code, assume that code may have read and exfiltrated the secret.

## 13. Checklist before enabling publish permissions

Before enabling Central publishing in CI, verify:

**Sources and triggers**

- [ ] Pull requests/forks run only jobs without Central tokens or signing keys.
- [ ] PR heads are never executed in `pull_request_target`.
- [ ] Artifacts from `workflow_run` or PR workflows are never trusted without provenance verification.
- [ ] Releases run only from protected tags/reviewed commits.
- [ ] `workflow_dispatch` validates the ref and initiating user.

**Permissions and secrets**

- [ ] CI token has least-privilege permissions per job.
- [ ] Central token resides in a protected environment/variable scope.
- [ ] Signing key and passphrase are granted only to the step that needs to sign.
- [ ] Secrets are never passed via command-line arguments or printed to logs.
- [ ] Repository secrets are not referenced in verify jobs.
- [ ] Releases have review/approval per workflow policy.

**Runners, caches, and artifacts**

- [ ] Untrusted runners are separated from release runners.
- [ ] Release jobs use clean or ephemeral runners.
- [ ] PR caches are never restored into release jobs.
- [ ] `settings.xml`, keyrings, `.env`, or home directories with secrets are never uploaded.
- [ ] Release artifacts are bound to tag/commit and checksums.
- [ ] Third-party actions are pinned by full commit SHA and reviewed.

**Publish and post-verification**

- [ ] Release job builds from the exact protected tag/commit.
- [ ] POM, GAV, JAR, sources/Javadoc, and signatures are verified.
- [ ] Central deployment is monitored until its final state.
- [ ] Consumer verification runs independently without needing write secrets.
- [ ] Procedures exist to rotate/revoke tokens and handle key compromises.

## 14. Practice exercise

A repository has a GitHub Actions workflow configured as follows:

- `pull_request` runs `mvn verify`.
- The verify job receives `CENTRAL_USERNAME`, `CENTRAL_PASSWORD`, and the GPG passphrase at the workflow level.
- The workflow has a `pull_request_target` trigger.
- When a PR is opened, the workflow checks out the PR's commit and runs Maven.
- The publish job uses the same self-hosted runner as the verify job.
- A `workflow_run` workflow downloads artifacts from the PR and runs a release packaging script.
- `GITHUB_TOKEN` has `contents: write` for the entire workflow.
- Release tags have no protection rulesets.

Identify:

1. Which paths could leak the Central token or signing key?
2. Why is combining `pull_request_target` with checking out the PR head dangerous?
3. Why must PR artifacts not be executed in a privileged `workflow_run`?
4. How should `GITHUB_TOKEN` be restricted?
5. How should runners and caches be separated?
6. What conditions must the release job satisfy before receiving secrets?
7. If a token has already appeared in logs, what steps must be taken?

**Hints:** Remove secrets from the workflow/verify job; use `pull_request` for secretless checks; do not check out/execute the PR head in `pull_request_target`; do not execute untrusted artifacts in privileged workflows; set minimal token permissions; separate release runners; use protected tags and protected environments with reviewers; rotate tokens and evaluate the signing key if exposure is suspected.

A secure release pipeline does not rely on contributors having good intentions. **Any unreviewed code can execute commands inside the runner; therefore restrict default permissions, keep secrets out of verification jobs, protect tags/environments, and grant the Central token and signing key only to controlled release jobs.**

## Official references

- [GitHub Actions — Security hardening](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions) — token permissions, actions, runners, and trust boundaries.
- [GitHub Actions — Using secrets](https://docs.github.com/en/actions/security-for-github-actions/security-guides/using-secrets-in-github-actions) — secret scopes and usage.
- [GitHub Actions — Events that trigger workflows](https://docs.github.com/en/actions/using-workflows/events-that-trigger-workflows) — differences among pull_request, pull_request_target, push, and workflow_run.
- [GitHub Actions — Managing environments for deployment](https://docs.github.com/en/actions/managing-workflow-runs-and-deployments/managing-deployments/managing-environments-for-deployment) — required reviewers and deployment branch/tag rules.
- [GitHub Actions — Workflow permissions](https://docs.github.com/en/actions/security-for-github-actions/security-guides/automatic-token-authentication) — restricting GITHUB_TOKEN permissions.
- [GitLab CI/CD — Pipeline security](https://docs.gitlab.com/ci/pipeline_security/) — securing pipelines and input data.
- [GitLab CI/CD — Protected variables](https://docs.gitlab.com/ci/variables/#protect-a-cicd-variable) — restricting secret variables to protected refs.
- [GitLab CI/CD — Protected environments](https://docs.gitlab.com/ci/environments/protected_environments/) — restricting who can deploy.
- [GitLab CI/CD — CI job token](https://docs.gitlab.com/ci/jobs/ci_job_token/) — permissions and allowlists for CI_JOB_TOKEN.
