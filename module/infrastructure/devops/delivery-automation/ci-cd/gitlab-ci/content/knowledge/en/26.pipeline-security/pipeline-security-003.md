# Protected Branches, Protected Tags, and Permissions to Trigger Sensitive Jobs

This lesson belongs to the **Pipeline Security** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides learners through hands-on GitLab CI/CD pipeline design with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery securely.

CI/CD pipelines can perform tasks far beyond checking source code: publishing packages, pushing container images, accessing cloud resources, running database migrations, or deploying to production. These jobs must execute from trusted refs and be triggered by users with appropriate permissions. GitLab provides protected branches, protected tags, protected environments, and token permission controls to establish those boundaries.

A key principle is separating three questions: who may modify code that runs in a pipeline; which refs are considered protected; and who is allowed to trigger or approve sensitive actions. Checking branch names alone or marking a job as manual is not enough to protect production resources.

After this lesson, learners can configure protected branches/tags, write `rules` for sensitive jobs, restrict who can deploy via protected environments, manage secrets and trigger tokens, and control which pipeline sources can start jobs.

## 1. Defining Trust Boundaries Before Configuring Pipelines

Consider a repository with the following pipeline sources:

| Pipeline source | Who can control code or inputs? | Default trust level to apply |
| --- | --- | --- |
| Push to a feature branch | Anyone with push permission to that branch | Not eligible to receive production secrets or permissions |
| Merge request from the same project | Contributors who can modify source code and `.gitlab-ci.yml` on the branch | Needs review; do not grant release permissions merely for being in the same project |
| Merge request from a fork | Fork owners can control source code and pipeline config | Treat as untrusted code until reviewed and merged |
| Push to a protected branch | Users allowed to update the branch under project policy | Can run checks and release steps according to policy |
| Push protected tag | Users allowed to create tags matching the protected pattern | Can serve as a release signal if the tag is verified |
| Pipeline run via API/trigger token | Users or systems possessing the token can start the pipeline | Must restrict the token, ref, input variables, and allowed jobs |
| Scheduled or manual/web pipeline | Schedule creator/maintainer or user with permission to run pipelines | Must verify source and ref before granting sensitive permissions |

Code in `.gitlab-ci.yml`, `include` files, build scripts, and deploy scripts can all execute commands. Therefore, permission to edit these files is also permission to influence the pipeline. A merge request can alter job scripts, rules, or includes in an attempt to read environment variables or use a high-privilege runner.

```mermaid
flowchart TD
    A[Source and CI config changes] --> B{Is ref protected?}
    B -- No --> C[Untrusted pipeline or requires review]
    B -- Yes --> D{Is pipeline source allowed by policy?}
    D -- No --> E[Do not create sensitive job]
    D -- Yes --> F{Does user have permission?}
    F -- No --> G[Wait for authorized user or deny]
    F -- Yes --> H{Is environment protected/approved?}
    H -- No --> I[Do not deploy]
    H -- Yes --> J[Execute sensitive job]
```

A protected ref is an important signal, but it must be combined with pipeline source, user permissions, environment settings, and credential types. These layers protect different parts of the workflow.

## 2. Protected Branches: Controlling Who Can Update Branches

A protected branch is a branch governed by special access rules. A project can specify who may merge, who may push directly, and whether force pushes are allowed. Typically, main branches like `main` or release branches are protected so changes must pass through review and quality gates.

In GitLab, branch protection settings are located under Repository/Protected branches or the corresponding section depending on the version. When creating a rule, specify:

- **Branch name or pattern:** e.g., `main`, `release/*`.
- **Allowed to merge:** roles/groups permitted to merge into the branch.
- **Allowed to push and merge:** roles/groups permitted to push directly or push and merge depending on options.
- **Allow force push:** whether branch history can be rewritten via force push; for release branches this should normally be disabled.
- **Code owner approval:** whether changes require approval from code owners per CODEOWNERS, if configured.

Example policy for the main branch:

| Setting | Suggested value | Purpose |
| --- | --- | --- |
| Branch | `main` | Protects the primary integration branch |
| Allowed to merge | Maintainers or designated reviewer group | Controls who completes merges |
| Allowed to push and merge | No one or a very restricted group | Forces changes through merge requests |
| Allow force push | Disabled | Keeps history stable and prevents overwriting reviewed commits |
| Required approvals | Per team/project policy | Ensures changes are reviewed |
| Pipeline must succeed | Enabled if required by workflow | Blocks merges when quality gates fail |

Exact role names and options may vary by GitLab version, project type, and available permissions. Check your active project's configuration, especially when multiple protected branch rules overlap.

### Branch Protection Alone Does Not Make Every Job Safe

Protected branches restrict who can update a branch. They do not by themselves restrict who can click a manual job, do not protect production environments, and do not guarantee pipeline scripts are bug-free. Sensitive jobs still need rules, deploy permissions, and separately scoped secrets.

### Protecting CI Configuration Files

The following files can dictate which commands run and which credentials are used:

- `.gitlab-ci.yml`.
- `.gitlab/ci/**`.
- Build/test/deploy scripts invoked by the pipeline.
- Dockerfiles and CI image entrypoint scripts.
- Shared include files or templates.

Require reviews from DevOps/platform/security teams for sensitive pipeline changes. You can use CODEOWNERS to assign reviewers to these paths, combined with protected branches and approval rules. Never let a merge request modify rules and self-approve those changes without independent review.

## 3. Protected Tags: Controlling Who Can Create Release Tags

Protected tags enforce tag creation permissions by name or pattern. For example, a project can protect `v*` so only maintainers or the release team can create version tags. Tags often act as the trigger for release pipelines, so tag creation permission can be equivalent to permission to ask the system to publish a new artifact.

Example policy:

| Pattern | Allowed to create | Purpose |
| --- | --- | --- |
| `v*` | Release Maintainers | Stable/prerelease tags per project convention |
| `release/*` | Maintainers | Internal release tags or refs if the project uses this convention |
| `test-*` | Developers or QA as needed | Test tags without production publish permissions |

Do not grant permission to create `v*` tags to every contributor if those tags trigger package publishing or deployment. If test tags are needed, use a distinct pattern and ensure job rules do not grant release permissions to test patterns.

### Released Tags Must Be Managed as Immutable Identifiers

A Git tag points to a commit. If a release tag is moved or deleted and recreated, the same version name can point to different content. Protected tags restrict who can create tags matching a pattern, but they do not replace immutability controls in package registries or audit processes.

For published releases:

- Do not move a tag to another commit to replace an already published binary.
- Do not delete and recreate a tag with the same name to hide a bad release.
- Create a new patch version if a product needs to be replaced.
- Record the tag, commit SHA, pipeline ID, package version, and checksum/digest.
- Verify tag deletion permissions and protected tag management permissions according to actual roles.

## 4. Identifying Protected Refs in `.gitlab-ci.yml`

GitLab provides the predefined variable `CI_COMMIT_REF_PROTECTED`. This variable holds the string `"true"` when the pipeline's ref is protected; otherwise it is typically `"false"`. A ref can be a branch or a tag.

Related variables:

| Variable | Meaning | Notes |
| --- | --- | --- |
| `CI_COMMIT_REF_PROTECTED` | Whether the current ref is protected | Does not indicate who ran the pipeline |
| `CI_COMMIT_BRANCH` | Branch name in a branch pipeline | Empty in tag pipelines |
| `CI_COMMIT_TAG` | Tag name in a tag pipeline | Used to identify release tags |
| `CI_COMMIT_REF_NAME` | Current ref name | Can be a branch or a tag |
| `CI_PIPELINE_SOURCE` | How the pipeline was triggered | E.g., `push`, `web`, `api`, `trigger`, `schedule`, `merge_request_event`, `parent_pipeline` |
| `CI_COMMIT_SHA` | Commit being checked by the pipeline | Record for artifact and release traceability |

A job checking protected ref status can print non-sensitive metadata:

```yaml
inspect-ref:
  script:
    - echo "Ref: $CI_COMMIT_REF_NAME"
    - echo "Protected: $CI_COMMIT_REF_PROTECTED"
    - echo "Pipeline source: $CI_PIPELINE_SOURCE"
    - echo "Commit: $CI_COMMIT_SHA"
```

Do not dump the entire environment using `env` or `printenv` because the job may receive CI/CD variables containing secrets.

### `CI_COMMIT_REF_PROTECTED` Is Not User Identity

This variable only answers whether the ref is protected. It does not prove the pipeline creator is a release manager, does not prove a manual job was approved, and does not verify that a tag points to a reviewed commit. Combine it with `CI_PIPELINE_SOURCE`, tag/branch conditions, protected environments, and executor permissions.

## 5. Allowing Sensitive Jobs Only on Protected Branches or Tags

Jobs with side effects such as publishing packages, pushing images, or deploying need explicit rules. Avoid checking only `CI_PIPELINE_SOURCE == "push"`, because both branch pushes and tag pushes can have source `push`.

### Job Running Only on Protected Default Branch

```yaml
publish-from-main:
  stage: publish
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish-snapshot.sh
```

This condition limits the job to push pipelines on a protected default branch. If the workflow permits running via web/API after approval, explicitly add the allowed sources and control who can trigger them.

### Job Running Only on Protected Release Tags

```yaml
publish-release:
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish-release.sh "$CI_COMMIT_TAG"
```

This condition requires the tag to match stable SemVer format such as `v2.4.1` and the ref to be protected. Adjust the regex to your actual tag convention, including prereleases if permitted. The regex validates the name format; it does not replace protected tag permissions or version checks in manifests.

### Avoid Overly Broad Rules Across All Pipeline Sources

```yaml
# Illustrates a condition not tight enough for production publishing.
publish:
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true"'
```

The rule above can allow the job to appear in multiple types of pipelines running on protected refs, depending on how the project creates pipelines. If a job should run only on release tags, check `CI_COMMIT_TAG`; if it should run only after pushes to main, check `CI_COMMIT_BRANCH`, the default branch, and the pipeline source. Choose exact conditions instead of assuming every protected ref means the same thing.

## 6. Combining `workflow:rules` and Job `rules`

`workflow:rules` determines whether a pipeline is created. Job `rules` determines whether a job is added to the created pipeline. Both must align with security policy.

Example allowing MR, branch push, and tag pipelines while preventing duplicate branch pipelines when a branch already has an open MR:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_TAG'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'

stages:
  - test
  - publish

unit-tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'
    - if: '$CI_COMMIT_TAG'
  script:
    - ./scripts/test-unit.sh

publish-release:
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish-release.sh "$CI_COMMIT_TAG"
```

Unit tests can run across multiple pipeline types. Publishing appears only on protected stable tags. If the project needs scheduled, API, or trigger pipelines for releases, add dedicated conditions after defining actor/token permissions and allowed refs.

**Important:** `rules` is job selection logic, not user authentication. Anyone able to modify `.gitlab-ci.yml` on an executable ref can alter rules. Protect CI config with branch protection, reviews, and CODEOWNERS; use protected environments and token permissions to control actual actions.

## 7. `when: manual` Does Not Replace Deploy Permissions

A manual job requires a user to click play to run the job. However, manual does not by itself restrict who may click it. If any member permitted to run pipelines can trigger the job, production operations could still be executed by someone outside the release team.

Example manual job:

```yaml
deploy-production:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
  allow_failure: false
  environment:
    name: production
  script:
    - ./scripts/deploy-production.sh "$CI_COMMIT_TAG"
```

The job appears only on protected tags and requires manual action. `allow_failure: false` makes this manual job a required step for the pipeline to succeed as designed. However, who is allowed to perform the deploy must still be controlled by protected environments or appropriate project permissions.

When `when: manual` is declared inside `rules`, the default `allow_failure` behavior can differ from declaring a manual job outside rules. Explicitly set `allow_failure` so pipeline status does not depend on defaults that reviewers might overlook.

## 8. Protected Environments: Controlling Who Can Deploy

Protected environments restrict which roles or user groups are allowed to deploy to an environment. This is the direct protection layer for staging/production deployments.

Example policy:

| Environment | Allowed to deploy | Additional controls |
| --- | --- | --- |
| `review/*` | Developers/QA as needed | Review-only credentials, auto-expiring resources |
| `staging` | Designated Developers or QA | Smoke tests and resource group |
| `production` | Designated Release Managers/Maintainers | Protected tag, manual gate, approval, and audit |

For a protected environment to take effect, the job must declare the exact `environment:name`. If a job deploys to `production` but protection is configured for another name, the policy may not protect the job as intended.

Example production deploy job:

```yaml
deploy-production:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
  allow_failure: false
  resource_group: production
  environment:
    name: production
    url: https://app.example.com
    deployment_tier: production
  script:
    - ./scripts/verify-release.sh "$CI_COMMIT_TAG"
    - ./scripts/deploy-production.sh "$CI_COMMIT_TAG"
```

In addition to job YAML, configure `production` as a protected environment in GitLab and specify the groups/roles allowed to deploy. If the project supports deployment approvals, you can require approval before the job executes. Approval policies and protected environments are project settings; they are not created solely by `when: manual`.

### Protected Environments and Protected Branches Differ

- Protected branches control who can update code on a branch.
- Protected tags control who can create tags matching a pattern.
- Protected environments control who can deploy to an environment.

Someone with permission to push to a branch does not necessarily have permission to deploy to production. Separating these permissions allows reviewers and contributors to work on code without granting themselves release permissions.

## 9. Protected Variables and Secrets

Protected CI/CD variables are designed to be supplied only to pipelines running on protected refs per GitLab policy. For example:

| Variable | Type | Purpose |
| --- | --- | --- |
| `STAGING_DEPLOY_TOKEN` | Protected, masked/hidden if appropriate | Staging deployment |
| `PRODUCTION_DEPLOY_TOKEN` | Protected, masked/hidden if appropriate | Production deployment |
| `REGISTRY_PUBLISH_TOKEN` | Protected, minimal scope | Publish packages/images |
| `CLOUD_ROLE_ARN` | Not a secret, but permission-sensitive | Identifies the role to assume |

Do not place credentials in YAML, Dockerfiles, artifacts, caches, or repositories. Use CI/CD variables, a secret manager, or an organization-configured OIDC/ID token mechanism if available. Prefer short-lived, least-privilege tokens over long-lived, broad credentials.

### Protected Variables in Merge Request Pipelines

Do not assume protected variables are always unavailable in all MR pipelines. Availability depends on GitLab version, project configuration, and trust conditions of the source/target branches, source project, and triggering user. MRs from forks or unprotected source branches should generally never receive production secrets.

When MR testing is needed, use dedicated low-privilege credentials and test data. Grant protected secrets only under conditions permitted by GitLab and when the organization has verified that the source code, ref, and triggering user are sufficiently trusted. Check the documentation for the exact GitLab version you operate before enabling options that allow protected variables/runners in MR pipelines.

### Environment-Scoped Variables

Variables can be scoped by environment, such as `production` or `staging`. A job must declare the matching environment to receive variables in that scope. Environment scoping narrows where variables are used, but does not replace protected variables, protected environments, or permissions to edit pipeline configuration.

### Never Log Secrets

- Never use `set -x` around commands containing tokens/passwords.
- Never `echo` secret values or dump the full environment.
- Never store credential files in artifacts/caches.
- Never pass secrets via dotenv reports or job outputs.
- Delete temporary files after use; prefer file-type secrets or a secret manager where appropriate.
- Rotate credentials if there is any chance they were exposed in logs or artifacts.

## 10. Permissions of Trigger Tokens, APIs, and CI_JOB_TOKEN

Pipelines can be started by users, schedules, APIs, trigger tokens, or other jobs. These credentials are the keys to creating pipelines and can cause sensitive jobs to run if rules allow.

| Mechanism | Purpose | Required controls |
| --- | --- | --- |
| User running pipeline in UI | Manual pipeline execution | Role, project permissions, ref, and environment deploy permissions |
| Pipeline schedule | Run pipeline on a schedule | Schedule owner, selected ref, and token permissions when schedule runs |
| Pipeline trigger token | Allow external systems to create pipelines | Store as secret, restrict project/ref, rotate, and keep out of logs |
| Pipeline API token | Create/manage pipelines via API | Minimal token scope, owner's role, and allowed refs/variables |
| `CI_JOB_TOKEN` | Current job accesses permitted APIs/registries/projects | Job-token permissions, allowlist/cross-project access, and project permissions |

### A Trigger Token Is Not Proof of Release Approval

A trigger token can start a pipeline, but the token's existence does not mean a release has been approved. If a pipeline receives `CI_PIPELINE_SOURCE=trigger`, sensitive jobs need dedicated rules and must verify protected refs/tags along with appropriate approval controls.

Do not pass trigger tokens in logged URLs or widely visible command-line arguments. Store tokens in a secret store, restrict who can access them, and rotate them when owners change or exposure is suspected.

For example, if an organization intentionally allows an external release system to trigger a publish job:

```yaml
publish-from-release-trigger:
  stage: publish
  rules:
    - if: '$CI_PIPELINE_SOURCE == "trigger" && $CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/verify-release-request.sh "$CI_COMMIT_TAG"
    - ./scripts/publish-release.sh "$CI_COMMIT_TAG"
```

This rule allows the job to appear only when the pipeline is created via a trigger token on a protected tag matching stable SemVer. `verify-release-request.sh` must still validate the release request against a trusted data source. If external systems do not need to trigger publishing directly, omit the `trigger` source from the rule and let release pipelines run on controlled tag pushes.

For pipelines created via the API, the source is typically identified by `CI_PIPELINE_SOURCE == "api"`; for pipelines run from the UI, `web`; for schedules, `schedule`. Allow only the sources genuinely required. `CI_PIPELINE_SOURCE` identifies the launch mechanism, and does not replace verifying the permissions of the token or user behind it.

### `CI_JOB_TOKEN` and Cross-Project Access

`CI_JOB_TOKEN` is issued specifically for a running job and lasts for the job's lifecycle. The token can access only the APIs/resources GitLab allows for job tokens, the project, and the associated user's permissions. When a job needs to read packages or artifacts in another project, inspect job-token permissions/allowlists and source/target project permissions. Do not treat `CI_JOB_TOKEN` as a token with access to all projects.

If a job uses a token to trigger another pipeline, check supported endpoints and permissions on your GitLab version. Restrict target projects/refs and avoid forwarding unnecessary pipeline variables. When possible, use clearly scoped trigger/downstream mechanisms instead of a broad personal access token.

### Restricting Pipeline Variables

Pipeline variables can override configured variables and affect scripts if jobs use variables unsafely. Allow only necessary roles to pass pipeline variables; use typed and validated inputs/parameters if supported by your GitLab version; validate values before passing them into shells or URLs.

Do not let users arbitrarily pass `DEPLOY_ENV=production`, `SKIP_TESTS=true`, or unverified package versions and allow the job to execute a release. Input values must be checked against allowlists and project policy.

## 11. Protecting CI Config and Included Files

Pipeline config is part of the software supply chain. If a contributor can modify `.gitlab-ci.yml` without proper review, they can add commands that read variables, exfiltrate data, or change runner/job rules.

Measures to apply:

1. Protect the default branch and release branches.
2. Use CODEOWNERS or approval rules for `.gitlab-ci.yml`, `.gitlab/ci/**`, CI Dockerfiles, and deploy scripts.
3. Review every `include` change, especially includes from external projects/URLs.
4. Pin included templates to trusted refs/versions instead of mutable branches when policy requires reproducibility.
5. Do not run pipeline configs from forks with production secrets or privileged runners.
6. Separate untrusted runners from release/deploy runners.
7. Inspect CI images, scripts, and dependencies that can execute inside jobs.
8. Keep logs, artifacts, and caches free of credentials.

Illustrative CODEOWNERS example:

```text
/.gitlab-ci.yml          @platform-team
/.gitlab/ci/             @platform-team
/scripts/deploy/         @release-managers
/Dockerfile.ci           @platform-team
```

Replace group names with actual teams or users in the project. CODEOWNERS only creates review requirements per configuration; ensure the project has matching approval rules and protected branches do not allow unintended bypasses.

## 12. Separating Sensitive Jobs into Distinct Steps

Do not let a single job run tests on unreviewed code, receive production secrets, and deploy. Partition pipelines into privilege zones:

```mermaid
flowchart LR
    A[MR pipeline] --> B[Lint and unit tests]
    B --> C[Build artifacts without production secrets]
    C --> D[Merge into protected branch]
    D --> E[Protected release tag]
    E --> F[Release build/test]
    F --> G[Manual approval and protected environment]
    G --> H[Deploy production]
```

MR pipelines only need permission to read dependencies and run tests. Only after code is merged into a protected branch and a release tag is created per process should a release pipeline publish or deploy. Production secrets should be granted only to the corresponding deploy job.

### Example: Separating Testing and Deployment

```yaml
stages:
  - test
  - publish
  - deploy

unit-tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'
    - if: '$CI_COMMIT_TAG'
  script:
    - ./scripts/test.sh

publish-release:
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish.sh "$CI_COMMIT_TAG"

deploy-production:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
  allow_failure: false
  environment:
    name: production
  resource_group: production
  script:
    - ./scripts/deploy.sh "$CI_COMMIT_TAG"
```

The deploy job needs additional protection via protected environments, protected variables, and approval policies. YAML describes only job appearance conditions; executor permissions are configured in GitLab project/environment settings.

## 13. Manual Job Permissions and Approvals

A manual job can be clicked by users with appropriate project and environment permissions. For jobs not tied to a protected environment, permission to run a manual job typically follows pipeline/project access permissions; therefore, do not treat the Play button as a production authorization gate.

To protect sensitive operations:

- Tie the job to the exact environment, e.g., `production`.
- Set the environment as protected and specify the groups allowed to deploy.
- Use deployment approvals if supported by your project/version and required by process.
- Restrict who can create protected tags.
- Use manual jobs as an operational step after permissions have already been configured.
- Record the deployer, tag, commit, and package digest.

If multiple approvals are used, clearly define who can approve and who can deploy. Do not let the same person modify code, create a tag, approve, and deploy to production if separation-of-duties policy requires multiple people.

## 14. Diagnosing Misplaced or Missing Sensitive Jobs

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Publish job appears on feature branch | Rule checks only `CI_COMMIT_REF_PROTECTED` or branch pattern is too broad | Check `CI_COMMIT_TAG`, `CI_COMMIT_BRANCH`, and `CI_PIPELINE_SOURCE` |
| Release tag has no publish job | Tag is not protected, regex does not match, or `workflow:rules` blocks tag pipelines | Check protected tag patterns and the pipeline graph |
| Protected variable missing in job | Ref is unprotected, MR is ineligible, or environment scope does not match | Check ref, source/target project, user, project settings, and scope |
| Manual deploy run by unintended user | Environment is not protected or allowed roles are too broad | Check protected environment and deployment permissions |
| Trigger token creates unwanted pipeline | Token leaked or rules allow overly broad refs/sources | Rotate token, check audit logs, and tighten job rules |
| Job runs from API when it should not publish | Not distinguishing `CI_PIPELINE_SOURCE` or not validating ref | Add allowed source/ref conditions and control tokens |
| MR pipeline can read secrets | Protected variables enabled in untrusted MR context or secret is marked unprotected | Audit project settings, variable flags, runners, and fork sources |
| CI config change bypassed approval | CODEOWNERS/approval rules not enforced or protected branch allows bypass | Check ownership rules, approvals, and direct push permissions |
| Two deployments run concurrently | Missing resource group or inconsistent resource group names | Use a shared `resource_group` per environment |

Investigation steps:

1. Determine the pipeline source, ref name, protected status, and commit SHA.
2. Check whether `workflow:rules` creates the intended pipeline types.
3. Check whether job `rules` restrict branches/tags/sources according to policy.
4. Verify that the branch/tag is actually protected in project settings.
5. Check permissions of the triggering user, trigger token, or API token.
6. Check that the environment is protected and the job declares the exact name.
7. Verify secrets are protected, properly scoped, and not leaked via logs/artifacts.
8. Inspect audit/release metadata to determine what side effects occurred.

## 15. Checklist for Protecting Sensitive Jobs

- Main and release branches are protected with clear push/merge permissions.
- Force push is disabled on branches that require stable history.
- Release tags have protected patterns and only the release team can create them.
- `.gitlab-ci.yml`, includes, and deploy scripts are reviewed by appropriate owners.
- `CI_COMMIT_REF_PROTECTED` is combined with specific tag/branch and `CI_PIPELINE_SOURCE` checks.
- `when: manual` is not used as the sole authorization mechanism.
- Production environments are protected and deployers are restricted.
- Approval gates are configured at the project/environment level if required by workflow.
- Protected variables/secrets have narrow scopes and are not granted to untrusted MRs/forks.
- Trigger/API tokens are stored securely, restricted in permissions, and rotated periodically or when exposure is suspected.
- `CI_JOB_TOKEN` is restricted via job-token permissions and required allowlists.
- Pipeline variables are role-restricted and validated before use.
- Test jobs do not receive production secrets; dedicated deploy jobs receive only required credentials.
- `resource_group` prevents concurrent deployments to the same environment.
- Release metadata records tag, commit, pipeline, package version, and digest.

Protected branches protect source code; protected tags control release signals; protected environments restrict who can deploy. When combining these three layers with pipeline-source rules, narrowly scoped secrets, and managed token permissions, sensitive jobs can run only within contexts authorized by the project.
