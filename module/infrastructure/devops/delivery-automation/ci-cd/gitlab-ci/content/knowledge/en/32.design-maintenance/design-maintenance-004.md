# Test Configuration on a Trial Branch Before Broad Rollout

A small change in `.gitlab-ci.yml` can affect every merge request, runner, artifact, or release in a project. If the configuration lives in a shared CI template, the change can also impact multiple repositories at once. Therefore, before editing configuration on the default branch or updating a shared template, test on a scoped trial branch, verify both the merged configuration and actual pipeline behavior, and then roll out in stages.

In GitLab CI/CD, verification must pass through multiple layers: YAML and include syntax, the generated pipeline graph, jobs actually running on the right runners, variables and artifacts being passed properly, and only then testing deployment into a trial environment. CI Lint reports whether the configuration is valid; running the pipeline on a trial branch proves whether jobs actually work with real runners, permissions, and services.

## 1. Why Do We Need a Trial Branch?

A trial branch is where you verify changes before applying them to the default branch or a template used by many projects. It limits blast radius and gives you a chance to compare results against the current configuration.

Changes that should be tested first include:

- Adding, removing, or renaming jobs/stages.
- Changing `workflow:rules`, job `rules`, `only/except`, `needs`, or `dependencies`.
- Changing `include`, CI components, shared templates, or template versions.
- Changing images, services, package managers, cache keys, or artifact paths.
- Changing runner tags, executors, timeouts, retries, interruptible settings, or concurrency.
- Changing CI/CD variables, protected/masked settings, or secret retrieval methods.
- Changing build, scan, publish, deploy, or rollback workflows.
- Changes that may impact multiple projects, groups, or runner pools.

A trial branch is not a production replica with full permissions. You should use scoped runners, variables, and trial environments. If you need to test a change affecting group/instance runners or group variables, a branch in a single project is not enough to prove that administrative-level configuration works properly; you need a pilot project or a test subgroup configured similarly.

## 2. Define Scope and Baseline Before Editing

Before creating a trial branch, record the current configuration and define what the change needs to prove.

| Item | What to Record |
|---|---|
| Source | Commit SHA, branch/tag, and current `.gitlab-ci.yml` version. |
| Includes | Project, file, ref, or component version currently in use. |
| Pipeline graph | Stages/jobs, `needs`, rules, and pipeline sources. |
| Runner | Tags, executor, protected status, concurrency, and queue wait time. |
| Variables/secrets | Variable names, project/group scope, protected/masked flags, and secret source; do not record secret values. |
| Artifact/cache | Paths, retention, cache keys, and consuming jobs. |
| Performance | Queue wait, total pipeline duration, per-job duration, and retry/failure rates. |
| Release behavior | Deployed environments, approvers, and rollback mechanism. |

A baseline helps distinguish failures caused by the new change from pre-existing issues. For example, if pipelines already wait 8 minutes for a runner, a 9-minute wait after the change is not necessarily caused by YAML; compare multiple equivalent runs and inspect the runner pool.

Define acceptance criteria before testing, such as: all required jobs are created properly, no secrets appear in untrusted jobs, tests pass, downstream jobs can download artifacts, queue wait does not exceed thresholds, and staging deployments can be rolled back.

## 3. Create a Trial Branch and Limit Impact

Create a dedicated branch from the latest commit on the default branch, such as `ci-config-trial`. The branch name should express its purpose and be easy to find in pipeline history.

Recommended workflow:

1. Sync the default branch and create `ci-config-trial`.
2. Make the configuration change in a small commit with a clear description of its purpose.
3. If modifying a shared template, create a corresponding trial branch in the template repository.
4. In the pilot project, point `include:project` to that trial branch.
5. Run CI Lint/Pipeline Editor to validate the resolved configuration.
6. Open a merge request from the trial branch to test the MR pipeline.
7. Run a branch pipeline on the trial branch and verify actual jobs.
8. Only deploy to a trial environment with dedicated credentials.
9. Record results, fix issues, and iterate before proposing a rollout.

If the trial branch needs protected variables or protected runners to test a protected flow, enable permissions only on the pilot project and ensure the trial branch is protected according to policy. Do not enable protected resource access for fork MRs or untrusted sources just to make a trial pipeline pass.

## 4. Validate YAML with CI Lint and Pipeline Editor

Before running jobs, use GitLab's configuration validation tools:

- Open **Build > Pipeline editor** or **CI/CD > Editor** depending on the UI version.
- Select the branch/ref to check, especially the trial branch.
- Use **Validate** or CI Lint to check syntax and the resolved configuration.
- View the merged YAML to inspect contents coming from `include` and merge ordering.
- View the pipeline graph/simulation if supported by your GitLab version to confirm jobs are created according to rules.

CI Lint can catch invalid YAML, invalid keywords, missing includes, or certain pipeline structure errors. However, it does not replace running jobs: a runner might lack a tag, an image might fail to pull, a secret might be missing on the trial ref, or a script might fail at runtime.

### Items to Check in Merged YAML

- Does `include` point to the right project, file, and ref?
- Does the new template unexpectedly override `rules`, `variables`, `image`, `before_script`, or `stages`?
- Do jobs reference stages that exist in `stages`?
- Does `needs` reference existing jobs without creating invalid dependencies?
- Do `rules` create pipelines/jobs for the intended `CI_PIPELINE_SOURCE` and refs?
- Are variables expanded properly where needed?
- Are any jobs accidentally created on every branch/tag due to overly broad rules?
- Are release/deploy jobs exposed on trial branches or MRs?

If CI Lint only checks a single file, also verify the merged configuration with the actual includes and refs the pipeline will use. A lint pass on an isolated template file is not enough to prove that a consuming project generates the right graph.

## 5. Test Shared Templates via `include:project`

When a change lives in a shared CI template repository, you do not need to publish a new template immediately. Create a trial branch in the template repository and have a pilot project reference that branch directly.

Example in the pilot project's `.gitlab-ci.yml`:

```yaml
include:
  - project: platform/ci-templates
    ref: ci-template-trial
    file:
      - /templates/base.yml
      - /templates/security.yml

stages:
  - validate
  - test
  - package

validate_project:
  stage: validate
  script:
    - ./ci/validate-project-config.sh
```

`ref: ci-template-trial` instructs GitLab to fetch templates from the trial branch of `platform/ci-templates`. When the template branch changes, the pilot project can test the new content without affecting projects still referencing the current ref.

During testing, check the consuming project's read permissions on the template repository. The include can fail if the pilot project lacks access or if the filename/ref is wrong.

When publishing an official template release, use an immutable version tag or an approved commit SHA rather than relying long-term on a branch that may keep changing. Record the template version in release notes so consuming projects can upgrade intentionally.

## 6. Test Pipeline Sources and Job Rules

A configuration can be valid YAML yet fail to create pipelines or create extra jobs because `workflow:rules` and job `rules` do not align.

Example of a trial branch allowing only MR pipelines and push pipelines on the trial branch:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == "ci-config-trial"'
    - when: never

stages:
  - validate
  - test

validate_config:
  stage: validate
  rules:
    - if: '$CI_COMMIT_BRANCH == "ci-config-trial"'
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/validate-config.sh

unit_tests:
  stage: test
  rules:
    - if: '$CI_COMMIT_BRANCH == "ci-config-trial"'
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/unit-test.sh
```

This is an example of restricting pipelines for testing purposes. If the project requires schedules, API, triggers, or downstream pipelines, corresponding rules must be added intentionally. Do not copy this example directly into production without reviewing existing pipeline sources.

Check these scenarios:

| Source | Expected Result |
|---|---|
| Push to `ci-config-trial` | Creates a trial branch pipeline. |
| MR from `ci-config-trial` | Creates an MR pipeline with expected check jobs. |
| Push to another branch | Does not create a pipeline under this trial configuration. |
| Push tag | Does not create a pipeline unless tag rules were added. |
| Schedule/API/trigger | Only creates if appropriate rules were added. |

In actual pipelines, inspect `CI_PIPELINE_SOURCE`, ref, and the job graph rather than looking only at green/red status.

## 7. Run Jobs on Appropriate Runners

After CI Lint passes, run the trial pipeline to verify actual runners and executors.

Check:

- Which tags do jobs have, and do runners have all of those tags?
- Is the runner assigned to the pilot project and online?
- Do protected runners require a protected branch/tag?
- Can the executor pull images and start services?
- Do network/DNS/TLS allow reaching dependency registries or test services?
- Are CPU, memory, disk, and concurrency sufficient?
- Are timeouts appropriate for actual execution times?

If the change involves runner tags or executors, test on a dedicated pilot runner. Changing tags on a group/instance runner can impact multiple projects simultaneously; a pipeline on a trial branch cannot isolate that administrative change on its own. Maintain a pilot runner or test pool with the same version and near-equivalent configuration before updating shared pools.

Do not let trial jobs run on production runners just to verify configuration. Use pilot runners with restricted credentials and networking, especially if the branch contains unreviewed code.

## 8. Test Variables and Secrets

CI/CD variables can come from many scopes: instance, group, subgroup, project, pipeline, job, or dotenv/artifact. Values can be overridden according to precedence. Changing variables at the group/instance level can impact beyond the trial branch scope.

Before changing variables:

- List variable names, scopes, and purposes; do not output secret values into reports.
- Check whether variables are `protected`, `masked`, `hidden`, or environment-scoped.
- Verify whether the trial ref qualifies to receive protected variables.
- Use dedicated trial variables for staging; do not copy production credentials.
- Verify that scripts do not print `env`, `printenv`, tokens, or secrets to logs.
- Check whether pipeline inputs/variables can be unexpectedly overridden by callers.
- If using external secrets/OIDC, verify trust policies for the exact project, ref, and environment.

Example job verifying only the presence of trial variables without printing values:

```yaml
check_trial_variables:
  stage: validate
  script:
    - test -n "$STAGING_API_URL"
    - test -n "$STAGING_DEPLOY_TOKEN"
    - echo "Required staging variables are available"
```

This job only checks that variables are non-empty; it does not prove the token has the right permissions or that the endpoint works. You can add a read-only health check request to verify access. Do not use production tokens on a trial branch.

## 9. Check Artifacts, Cache, and Dependencies

Changing artifact or cache paths can cause downstream jobs to miss files, download the wrong outputs, or restore incompatible caches.

Verify:

- Artifacts are created at the right path and uploaded on job success/failure as configured.
- `needs` downloads artifacts from the expected source jobs.
- Artifacts can be downloaded in downstream jobs, and filenames do not collide across matrix jobs.
- `expire_in` fits debugging or audit retention needs.
- Cache keys change with lockfiles/runtimes/platforms when needed.
- Caches are not improperly shared between untrusted branches and release pipelines.
- Dependency mirrors and registries are reachable from trial runners.
- Builds use the expected image and toolchain versions/digests.

A passing pipeline with empty artifacts or the wrong version is still a failed outcome. Inspect artifact contents and metadata, not just whether the job turned green.

## 10. Test Deployment to a Trial Environment

If the change affects deployment, create a dedicated environment such as `ci-config-trial` or `staging-ci-trial`. Do not point trial jobs at the production environment.

Example manual deploy job to a trial environment:

```yaml
stages:
  - validate
  - test
  - deploy

deploy_ci_trial:
  stage: deploy
  environment:
    name: ci-config-trial
  resource_group: ci-config-trial
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == "ci-config-trial" && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
  script:
    - ./ci/deploy.sh ci-config-trial
    - ./ci/smoke-test.sh ci-config-trial
```

The environment should be configured as protected if credentials or resources require restricting who can deploy. This job needs dedicated trial runners and secrets. `rules` in YAML are not the sole security layer; protected environments, protected variables, and runner scopes are also required.

After deployment, verify smoke tests, health endpoints, logs, error rates, and rollback capability. If the job only checks pipeline structure, do not run a real deployment; only deploy when the change needs to verify interaction with the target environment.

## 11. Evaluate Test Results Against Concrete Criteria

Do not conclude success just because a pipeline passed once. Run multiple representative cases covering relevant pipeline sources and branches.

| Check Group | Required Evidence |
|---|---|
| Configuration | CI Lint passes, merged YAML is accurate, no unexpected jobs. |
| Rules/workflow | MR, branch, tag, and schedule create the right pipelines per policy. |
| Runner | Jobs land on the right runner pool; queue wait and executor are stable. |
| Variables | Only properly scoped variables are provided; no secrets in logs. |
| Build/test | Exit codes and reports are accurate; test coverage does not drop below thresholds. |
| Artifact/cache | Files are at the right paths, downstream jobs download them, caches do not corrupt results. |
| Deploy | Only the trial environment is modified; smoke tests and rollback work. |
| Performance | Pipeline duration, runner utilization, and retry rates are within thresholds. |
| Security | Protected resources are not exposed to untrusted sources; no unintended production permissions. |

Record the pipeline URL, commit SHA, runner description, timestamp, per-job outcomes, and differences from baseline. When failures occur, classify whether the error stems from YAML, rules, runner, network, secrets, scripts, or external services.

## 12. Use a Pilot Project Before Multi-Project Rollout

When modifying shared templates or group-level configurations, a trial branch in a single project is not representative of all consumers. Choose a pilot project with a reasonably complete pipeline that is not the highest-risk service.

A rollout can be divided into phases:

1. **Lab**: test on an experimental project managed by the CI team.
2. **Pilot**: apply to one or a few representative projects.
3. **Early adopters**: expand to projects whose owners are ready to provide feedback.
4. **Broad rollout**: update remaining projects in waves.
5. **Default adoption**: update the default template version or shared policy after earlier waves stabilize.

In each wave, monitor pipeline pass/fail rates, runner queues, build duration, retry counts, include errors, and feedback from project owners. If metrics exceed thresholds or broad failures emerge, halt the next wave and revert to the verified version.

## 13. Safely Roll Out Shared Template Changes

If templates are consumed via `include:project`, the workflow can be:

1. Create a change branch in the template repository.
2. Run CI Lint and test pipelines directly in the template repository.
3. Have the pilot project reference the trial branch via `ref`.
4. Inspect merged YAML and run the full pipeline in the pilot project.
5. Fix issues, review, and merge changes into the template release branch.
6. Create a version tag or record an approved commit SHA.
7. Upgrade the pilot project to the immutable version and re-verify.
8. Expand to consumer groups while monitoring metrics.
9. Update the default version only after critical consumers have been verified.

Prefer immutable refs for template releases. If consumers reference the `main` branch, a new commit on the branch can affect consumer pipelines on the next run without any commit in the consumer repository. Version pinning lets project owners upgrade intentionally and roll back to a prior version.

## 14. Roll Out Runner or Group Settings Changes

Some settings do not live in `.gitlab-ci.yml`, such as runner tags, runner protected flags, group variables, concurrency, or executor configuration. These require their own testing workflow:

- Create a pilot runner or test group/subgroup.
- Use the same runner and executor versions as the target pool.
- Apply changes on a small scope first.
- Run representative jobs: build, test, cache, artifact, and trial deploy.
- Monitor manager online status, pending jobs, system failures, resource usage, and network.
- Test protected resource access using a protected trial ref, not a fork MR.
- Prepare previous configuration values for rollback.

Do not change shared runner tags or group variables broadly just because a single trial pipeline in a personal project passed. Other projects may rely on tags, scopes, or variable values differently.

## 15. Rollback Plan

Before rolling out, define how to return to the previous state. Rollback methods depend on the type of change:

| Change | Rollback Method |
|---|---|
| `.gitlab-ci.yml` in a project | Revert the commit or merge request that introduced the change. |
| Shared template | Change `include:project.ref` back to the previously verified version tag/commit. |
| CI component | Pin back to the previous component version. |
| Runner tags/protected settings | Restore recorded tags/flags and verify runners pick up jobs properly. |
| Runner config/concurrency | Restore previous `config.toml`/deployment config and restart the manager in a controlled manner. |
| Group/project variables | Restore scope/value from the secret manager or secure configuration record; do not write secrets into rollback docs. |
| Artifact/cache layout | Restore previous paths/keys and keep compatibility during transition if needed. |

Rollback is not just reverting YAML. If a change already published artifacts or deployed to environments, inspect side effects in registries/target systems and verify the running version. Do not delete old caches/artifacts until you are sure the rolled-back pipeline can use them.

## 16. Common Errors When Testing Configuration

| Symptom | Common Cause | Resolution |
|---|---|---|
| CI Lint passes, but no pipeline is created | `workflow:rules` excludes the pipeline source or ref does not match. | Check source, branch/tag, and rule order. |
| Job does not appear | Job-level `rules`, `needs`, or `only/except` does not match. | Inspect merged YAML and each job's conditions. |
| Include fails to load | Wrong project/file/ref or pilot project lacks read permissions for the template. | Verify path and read permissions; test the right template ref. |
| Job pending | Runner offline, tag mismatch, protected setting, or no free slots. | Check runner assignment, tags, protected flag, and concurrency. |
| Job runs on an unintended runner | Overly broad tags or inappropriate runner scope. | Restrict runner scope and use a dedicated pilot runner. |
| Variable missing on trial branch | Protected variable or environment scope mismatch. | Check scope/ref; use a dedicated staging variable rather than exposing production secrets. |
| Downstream missing artifacts | Wrong path, `needs`, `dependencies`, or retention. | Check artifact upload and downloading jobs. |
| Pipeline slower than baseline | Added jobs, cache misses, overloaded runners, or slow image pulls. | Compare per-job and runner metrics before rollout. |
| Trial deploy modifies production | Misconfigured environment/rules/credentials. | Halt rollout, inspect protected environment, and revoke credentials if needed. |
| Pilot template passes, but other consumers fail | Other projects have different variables, stages, rules, or runners. | Expand representative pilots and test each consumer group. |

## 17. Pre-Rollout Checklist

- Recorded baseline for pipeline graph, duration, runners, and failure rate.
- Dedicated trial branch and small, easily revertible commits.
- Ran CI Lint/Pipeline Editor on the configuration and merged YAML on the exact ref.
- Tested required MR/branch/tag/schedule/API sources.
- Tested jobs on appropriate pilot runners.
- Verified variables/secrets have the right scope and do not leak in logs.
- Checked artifacts, cache, `needs`, and downstream reports.
- Deployed to a trial environment if the change requires runtime verification.
- Compared metrics against baseline and met acceptance criteria.
- Tested with a representative pilot project if changing shared templates/group settings.
- Prepared rollback plan and verified prior versions/configs.
- Assigned an owner to monitor each rollout wave and stop criteria.
- Only expand when the previous wave is stable with no unresolved errors.

## 18. Key Takeaways

Testing configuration on a dedicated branch limits blast radius before broadly changing `.gitlab-ci.yml`, shared templates, runners, or group settings. Record a baseline, run CI Lint/Pipeline Editor on the merged YAML, verify workflow/rules, and then run real jobs on pilot runners with trial variables and environments. For shared templates, have a pilot project reference a trial branch before releasing an immutable version and expanding in waves. For runners/group settings, use a pilot pool or subgroup because these settings are not isolated by a branch alone. Each wave needs acceptance criteria, monitored metrics, an owner, and a prepared rollback plan. Proceed with rollout only when test evidence confirms the change works properly within a representative scope.

## References

- [GitLab CI/CD Pipeline Editor](https://docs.gitlab.com/ci/pipeline_editor/)
- [GitLab CI Lint API](https://docs.gitlab.com/api/lint/)
- [GitLab CI/CD YAML syntax: `include`](https://docs.gitlab.com/ci/yaml/#include)
- [GitLab CI/CD variables](https://docs.gitlab.com/ci/variables/)
