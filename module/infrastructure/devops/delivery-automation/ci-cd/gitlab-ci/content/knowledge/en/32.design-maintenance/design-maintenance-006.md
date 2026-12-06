# Replacing Deprecated Configuration Based on Your GitLab Version

## Objectives

After this lesson, you can audit an existing CI/CD configuration, identify which keywords or behaviors are deprecated, removed, or available only from a specific version, and replace them according to the capabilities of your running GitLab instance. You will know how to check GitLab and Runner versions, look up feature history, migrate common configurations to modern syntax, test behavior before rollout, and keep a rollback plan.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, and runners to building, testing, packaging, and deployment. CI/CD configurations persist across many GitLab upgrades. Syntax still accepted for backward compatibility may no longer be recommended; conversely, new syntax in current documentation may not exist in an older instance or may still depend on a feature flag, tier, or deployment offering.

## Distinguishing Configuration Statuses

Before editing, determine the exact status of a feature. These statuses are not synonymous:

| Status | Meaning | How to Handle |
| --- | --- | --- |
| Supported/current | Supported by documentation for your running version and still recommended. | Continue using; still verify conditions and behavior. |
| Deprecated | May still work for compatibility, but no longer recommended and may be removed in a future release. | Plan replacement before the removal milestone; do not assume it is already broken. |
| Removed | No longer supported by that version. | Must use a compatible replacement; old syntax can cause pipeline errors or fail to create jobs. |
| Feature-flagged | Works only when a feature flag is enabled or rolled out to the instance. | Check flag status and rollout scope; do not rely on the feature until guaranteed. |
| Tier/Offering-limited | Available only on certain tiers or GitLab.com, Self-Managed, or Dedicated. | Verify the exact subscription and deployment type. |
| Behavior changed | Keyword still exists, but its default, interpretation, or outcome has changed. | Compare before/after behavior; do not check syntax alone. |

GitLab describes deprecated keywords as keywords that still work to preserve backward compatibility but may be scheduled for removal in a major milestone. The deprecations page also notes that GitLab.com may roll out removals in the month preceding a release. Therefore, check both the effective date and the instance's deployment type. [Deprecated keywords](https://docs.gitlab.com/ci/yaml/deprecated_keywords/) · [Deprecations and removals by version](https://docs.gitlab.com/update/deprecations/)

## Identify GitLab and Runner Versions

Do not assume the latest documentation reflects your project's version. Before choosing new syntax, verify:

- Which GitLab version the instance runs, including minor and patch.
- Whether the instance is GitLab.com, Self-Managed, or Dedicated.
- Tier/subscription and relevant feature flags.
- The GitLab Runner version of every runner pool executing pipelines.
- Whether executors and images/toolchains have specific requirements.

On GitLab Self-Managed or Dedicated, signed-in users can open **Help > Help** at the bottom of the sidebar; the version appears at the top of the page. On GitLab.com, view `https://gitlab.com/help`. [Find the GitLab version](https://docs.gitlab.com/user/version/)

Runners are versioned separately. GitLab recommends keeping GitLab Runner's major.minor aligned with the GitLab instance's major.minor and staying current on patch releases. Older runners may still work, but newer features may be unavailable or unstable across version skew; some minor features require a Runner on the same minor version. [GitLab Runner versions](https://docs.gitlab.com/runner/)

For example, the GitLab server accepting a new keyword does not prove every runner pool can execute it properly. When changing configuration, verify both GitLab server parsing and Runner runtime capabilities.

## Lookup Order for Reference Sources

For each keyword or feature to replace, check sources in this order:

1. **Deprecated keywords:** verify whether the keyword is still recommended or deprecated.
2. **Deprecations and removals by version:** find the deprecation version, planned/completed removal version, and replacement path.
3. **Release notes and upgrade notes:** identify changes in each version along your instance's upgrade path.
4. **CI/CD YAML syntax reference:** check current syntax, the History section, version introduced, changes, and feature flags.
5. **Feature support and tiers:** confirm availability on the exact offering/tier and maturity stage.
6. **Archived documentation:** if a keyword was already removed, consult archived docs to understand old behavior before replacing it.

Release notes are grouped by major/minor; the deprecations page links to upgrade notes and breaking-change RSS feeds. Do not read only the current keyword description: the History section often records the version introduced or notable changes. [GitLab release notes](https://docs.gitlab.com/releases/) · [CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) · [Feature development stages](https://docs.gitlab.com/policy/development_stages_support/)

## Build a Compatibility Table Before Editing

For each legacy configuration, record:

| Field | Question to Answer |
| --- | --- |
| Location | Which main file, included file, component, or template declares it? |
| Legacy syntax | What is the exact keyword and value currently used? |
| Version | In which version was it introduced, deprecated, or removed? |
| Scope | Does it apply to GitLab.com, Self-Managed, Dedicated, and which tier? |
| New syntax | What is the replacement keyword or mechanism? |
| Behavior differences | Do rule ordering, defaults, pipeline sources, artifacts, or permissions change? |
| Testing | Which pipeline sources, branches, tags, environments, and runners must be tested? |
| Plan | Who reviews, when to roll out, and how to roll back? |

Do not replace every occurrence of a word with a global find/replace. The same word can be a variable name, job name, or script value rather than a CI/CD keyword. Only edit the exact YAML structure and inspect the merged configuration after `include`/`extends`.

## Replace `only` and `except` with `rules`

`only` and `except`, including forms like `only:refs`, `only:variables`, `only:changes`, `only:kubernetes`, and corresponding `except` forms, are deprecated. GitLab recommends using `rules`. However, migration must preserve the exact set of pipelines allowed to run.

### Example: Branch Pipelines Excluding the Default Branch

Legacy configuration:

```yaml
test_feature_branch:
  stage: test
  script:
    - ./ci/test.sh
  only:
    - branches
  except:
    - main
```

Can be migrated to:

```yaml
test_feature_branch:
  stage: test
  script:
    - ./ci/test.sh
  rules:
    - if: '$CI_COMMIT_BRANCH && $CI_COMMIT_BRANCH != $CI_DEFAULT_BRANCH'
    - when: never
```

This condition selects pipelines running on a branch other than the default branch. Note: scheduled pipelines run on a specific branch, so legacy `only: branches` could also include schedules. The expression above also matches schedules if `CI_COMMIT_BRANCH` is set. If the true intent is to run only on pushes, add the source condition:

```yaml
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_COMMIT_BRANCH != $CI_DEFAULT_BRANCH'
    - when: never
```

This is an intentional behavior change if schedules were previously allowed to run. Confirm project requirements before choosing either pattern.

### Example: Run Only in Merge Request Pipelines

Legacy configuration:

```yaml
mr_checks:
  script:
    - ./ci/check.sh
  only:
    - merge_requests
```

New configuration:

```yaml
mr_checks:
  script:
    - ./ci/check.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - when: never
```

`CI_PIPELINE_SOURCE` distinguishes merge request pipelines from branch pipelines. Do not substitute a branch-name condition when the goal is to identify the pipeline source accurately.

### Important Rules When Migrating to `rules`

- Entries in the `rules` array are evaluated in order; the first matching rule determines whether the job is added along with attributes like `when`, `allow_failure`, `variables`, or `needs`.
- Multiple conditions within a single rule, such as `if`, `changes`, and `exists`, must all evaluate to true.
- Separate rules usually express alternative cases; write ordering clearly and add a `when: never` fallback when needed.
- If a job has neither `only`, `except`, nor `rules`, GitLab defaults to running on branches and tags; do not let deleting keywords unexpectedly alter the pipeline set.
- `workflow:rules` decides whether a pipeline is created at all; `job rules` decides whether a job is included in an already created pipeline.

### Migrating `only:changes` to `rules:changes`

Legacy configuration:

```yaml
build_docs:
  script:
    - ./ci/build-docs.sh
  only:
    refs:
      - branches
    changes:
      - docs/**/*
      - mkdocs.yml
```

New configuration for branch pipelines:

```yaml
build_docs:
  script:
    - ./ci/build-docs.sh
  rules:
    - if: '$CI_COMMIT_BRANCH'
      changes:
        paths:
          - docs/**/*
          - mkdocs.yml
    - when: never
```

`rules:changes` has different comparison behavior depending on pipeline source and commit base. For pipelines without a matching push/MR diff, the `changes` condition can evaluate to true if `compare_to` is not specified. If the project runs schedules, web, triggers, or API pipelines, add a source condition and choose an appropriate `compare_to` when needed. Test both when matching files change and when they do not.

### Migrating `only:kubernetes` to Predefined Variables

Legacy configuration:

```yaml
deploy:
  script:
    - ./ci/deploy.sh
  only:
    kubernetes: active
```

New configuration:

```yaml
deploy:
  script:
    - ./ci/deploy.sh
  rules:
    - if: '$CI_KUBERNETES_ACTIVE == "true"'
    - when: never
```

The `CI_KUBERNETES_ACTIVE` variable reflects Kubernetes integration status per GitLab documentation. Verify the variable is populated in your target project/instance before rolling out.

## Move Global Keywords to `default`

Declaring `image`, `services`, `cache`, `before_script`, and `after_script` globally is deprecated. Use `default` to set default configuration for jobs.

Legacy configuration:

```yaml
image: node:22-alpine
services:
  - name: postgres:16
before_script:
  - npm ci
cache:
  paths:
    - .npm/
after_script:
  - rm -rf .tmp/

test:
  script:
    - npm test
```

New configuration:

```yaml
default:
  image: node:22-alpine
  services:
    - name: postgres:16
  before_script:
    - npm ci
  cache:
    paths:
      - .npm/
  after_script:
    - rm -rf .tmp/

test:
  script:
    - npm test
```

Key check: `default` settings are copied into a job only if the job has not declared that keyword. It does not deep-merge with the same keyword on a job. If a job defines its own `image`, `services`, `cache`, `before_script`, or `after_script`, the job's value replaces the corresponding default. Thus, a job with its own `before_script` may no longer run `npm ci` from `default`.

Example keeping both common and custom commands:

```yaml
default:
  before_script:
    - ./ci/setup-common.sh

test:
  before_script:
    - ./ci/setup-test-data.sh
  script:
    - npm test
```

In this configuration, `test` does not automatically receive `setup-common.sh`. If both are required, declare both commands in the job or use YAML anchors/templates in a readable, verifiable way.

## Migrate GitLab Pages to `pages.publish`

The job-level `publish` keyword and the `pages` job name are deprecated for GitLab Pages. Use the `pages` keyword and `pages.publish` attribute.

Legacy configuration:

```yaml
pages:
  stage: deploy
  script:
    - npm run build
  publish: dist
```

New configuration:

```yaml
deploy_pages:
  stage: deploy
  script:
    - npm run build
  pages:
    publish: dist
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

The job name is changed to `deploy_pages` to avoid using the deprecated `pages` deployment job name. `pages.publish` specifies the content directory; in GitLab 17.10 and later, this path is automatically added to `artifacts:paths`. On older instances, check that version's artifact path requirements and declare them explicitly when needed. `pages.publish` was moved inside `pages` starting in GitLab 17.9.

## Migrate Kubernetes Dashboard Fields

GitLab marks `environment:kubernetes:namespace` and `environment:kubernetes:flux_resource_path` as deprecated when placed directly under `kubernetes`. Move them under `dashboard`:

Legacy configuration:

```yaml
deploy:
  environment:
    name: production
    kubernetes:
      agent: platform/cluster:prod
      namespace: app
      flux_resource_path: helm.toolkit.fluxcd.io/v2/namespaces/flux-system/helmreleases/orders
```

New configuration:

```yaml
deploy:
  environment:
    name: production
    kubernetes:
      agent: platform/cluster:prod
      dashboard:
        namespace: app
        flux_resource_path: helm.toolkit.fluxcd.io/v2/namespaces/flux-system/helmreleases/orders
```

This is a relocation of dashboard settings. Verify your GitLab version and agent integration before applying; do not confuse the Kubernetes workload namespace inside scripts/Helm charts with the dashboard namespace field in the GitLab CI environment.

## Check Version-Based Default Behavior Changes

Not every change shows up as a deprecated keyword. An upgrade can alter default images, templates, or behaviors while the pipeline remains valid YAML.

For instance, the GitLab 19.0 breaking changes guide notes that Auto DevOps updated the Cloud Native Buildpacks builder from `heroku/builder:22` to `heroku/builder:24`. Pipelines using the Auto Build stage can be affected even when `.gitlab-ci.yml` does not change. If you need to retain the older builder during transition, GitLab documents the `AUTO_DEVOPS_BUILD_IMAGE_CNB_BUILDER=heroku/builder:22` variable; check the support window and transition plan before keeping an override.

This highlights the need to audit all of:

- YAML keywords and schema.
- Included CI/CD templates and components.
- Default images or images chosen by Auto DevOps.
- Predefined variables and API fields.
- Runner/helper images, executors, and toolchains.
- Feature flags and default behavior changes.

Do not merely search for keyword strings in `.gitlab-ci.yml`; inspect included files and templates that can alter pipeline behavior.

## Verify New Features Are Actually Available

Before adopting new syntax, check the History section in the YAML syntax reference and maturity status. A feature may be:

- Introduced in a specific minor version.
- Gated behind a feature flag that is off by default.
- Available only on GitLab.com or specific tiers.
- In experiment or beta status.
- Enabled on GitLab.com before Self-Managed/Dedicated.

For example, YAML documentation may note a keyword was introduced in a release while still gated by a feature flag. Reading only the syntax description and skipping History can yield a configuration valid on one instance that fails on another.

Do not use experimental features in critical release pipelines without assessing the risk. For beta features, check support terms and breaking-change likelihood. If a replacement requires a feature flag, coordinate with administrators on when to enable it and its rollout scope.

## Test Configuration After Replacement

CI Lint validates syntax and logic in configurations, including `include` files. Pipeline Editor can simulate pipeline creation; the default simulation is a push event on the default branch. Therefore, a single passing lint/simulation does not prove all pipeline sources behave the same way.

Testing workflow:

1. Create a dedicated migration branch and keep the pre-change configuration for comparison.
2. Run CI Lint on the configuration after merging includes.
3. Use Pipeline Editor to simulate the default branch pipeline.
4. Trigger test pipelines for merge request, branch push, tag, schedule, web/API, or trigger if the project uses those sources.
5. Compare job lists, ordering, `when`, `allow_failure`, `needs`, artifacts, and environments against the prior pipeline.
6. Test matching and non-matching `changes`; default branch and feature branches; tags; scheduled pipelines.
7. Verify the runner versions and runner tags selected by the updated jobs.
8. Verify secrets, protected refs, deployment approvals, and job token permissions have not expanded.
9. Test on a staging environment or representative project before broad rollout.
10. Save CI Lint results, pipeline URLs, and any approved differences.

GitLab documents CI Lint under **Build > Pipeline editor > Validate**; the tool validates syntax and simulates pipelines to catch `needs` and `rules` issues. Simulation runs as a push on the default branch, so remaining pipeline sources must be tested separately. [Validate GitLab CI/CD configuration](https://docs.gitlab.com/ci/yaml/lint/)

## Rollout and Rollback Plan

Do not change all projects at once if configuration is widely shared. Roll out in waves:

1. Select a representative project with a simple pipeline.
2. Replace one logically grouped set of keywords and test behavior.
3. Promote the new configuration to shared templates after results stabilize.
4. Apply to a small batch of projects while monitoring skipped/added jobs, duration, and failure rates.
5. Expand after confirming all pipeline sources and runner pools behave properly.

Keep the pre-migration commit for fast revert. If a keyword was already removed in the target version, rolling back to old syntax is not a recovery option; keep a replacement compatible with the target version or follow a supported GitLab downgrade plan if applicable.

For feature flag or default behavior changes, document before/after values and the owner authorized to toggle them. For Pages, deployment, or `rules` changes, confirm no production jobs were inadvertently added.

## Pre-Merge Review Checklist

- [ ] Identified the instance's GitLab version and offering/tier.
- [ ] Identified GitLab Runner versions for relevant pools.
- [ ] Checked deprecations/removals and the History section in version-matched docs.
- [ ] Distinguished between deprecated, removed, feature-flagged, and behavior changed.
- [ ] Audited included files, templates, components, and job `extends`.
- [ ] Preserved expected pipeline sources and job creation conditions.
- [ ] Verified differences among `rules`, `workflow:rules`, and `rules:changes`.
- [ ] Verified default/job-level overrides and non-merging keywords.
- [ ] Ran CI Lint and tested key pipeline sources.
- [ ] Confirmed runners, artifacts, secrets, and deployment permissions.
- [ ] Assigned an owner, rollout plan, and rollback method.

## Troubleshooting Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `jobs config should contain...` or unknown keyword | New syntax not yet supported by GitLab version or keyword placed at wrong level. | Check version, syntax reference, and keyword placement. |
| Job disappears after migrating to `rules` | `if` expression, rule ordering, or fallback does not match. | Compare each pipeline source and add explicit rules. |
| Schedule runs unexpectedly | Branch condition also matches schedules; legacy `only: branches` could include schedules. | Check `CI_PIPELINE_SOURCE` and add push condition if intended. |
| Job runs even when relevant files did not change | `rules:changes` evaluates to true on sources lacking an appropriate diff base. | Add source condition or `compare_to` and test schedule/API/web. |
| Common command stops running in one job | Job-level `before_script` replaces `default` instead of merging. | Redeclare both common and specific commands or use clear templates/anchors. |
| Pages job fails to publish expected directory | `publish` remains at job level or path is outside build root. | Move path to `pages.publish`, verify output directory and `index.html`. |
| CI Lint passes, but MR pipeline lacks jobs | Simulation only tests a push on the default branch. | Trigger a trial MR pipeline and check `CI_PIPELINE_SOURCE`. |
| Keyword supported in latest docs errors on instance | Older instance, disabled feature flag, or unsupported offering/tier. | Check version/flag/tier; choose a compatible replacement. |
| Valid pipeline fails at job runtime after upgrade | Runner/helper image or toolchain version skew. | Check Runner major.minor, executor, images, and release notes. |

## Practice Exercise

1. Identify your GitLab version from Help > Help and record runner pool versions.
2. Locate a trial pipeline using global `image`/`before_script` and `only`/`except`.
3. Migrate global keywords to `default`; create a job with its own `before_script` and verify override behavior.
4. Migrate an `only: branches`/`except: main` job to `rules`; test feature branch, default branch, and schedule.
5. Migrate `only:changes` to `rules:changes`; test a pipeline with doc changes and one without doc changes.
6. If the project uses Pages, move top-level `publish` to `pages.publish` and rename the deployment job.
7. Look up the deprecations page and release notes for your target version; note one deprecated item and one default behavior change.
8. Run CI Lint, simulate the default branch, and create trial MR/tag/schedule pipelines as needed by the project.
9. Compare job graph, artifacts, environments, and access permissions before and after.
10. Prepare a revert commit and rollout runbook; merge only when checks pass.

Once complete, you can replace outdated configuration to match your real GitLab version while preserving pipeline intent. A workflow grounded in version checks, deprecation history, multi-source testing, and controlled rollout prevents errors from adopting overly new syntax or retaining keywords slated for removal.

## References

- [Deprecated CI/CD keywords](https://docs.gitlab.com/ci/yaml/deprecated_keywords/)
- [Deprecations and removals by version](https://docs.gitlab.com/update/deprecations/)
- [GitLab release notes](https://docs.gitlab.com/releases/)
- [CI/CD YAML syntax reference and keyword history](https://docs.gitlab.com/ci/yaml/)
- [Find the GitLab version](https://docs.gitlab.com/user/version/)
- [Validate GitLab CI/CD configuration](https://docs.gitlab.com/ci/yaml/lint/)
- [GitLab Runner versions](https://docs.gitlab.com/runner/)
- [A guide to the breaking changes in GitLab 19.0](https://about.gitlab.com/blog/a-guide-to-the-breaking-changes-in-gitlab-19-0/)
