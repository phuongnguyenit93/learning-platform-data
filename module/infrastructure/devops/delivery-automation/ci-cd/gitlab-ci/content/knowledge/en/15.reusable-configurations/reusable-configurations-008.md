# Pinning Versions or Commits of Shared Configurations

## Objectives

After this lesson, you will be able to use shared GitLab CI/CD configurations while keeping control over the exact version loaded into your pipeline. You will learn how to pin configurations from another project by commit SHA, select specific versions of CI/CD components, verify remote configuration contents, and update shared dependencies through a review workflow.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing pipelines using `.gitlab-ci.yml`. When multiple repositories share jobs, stages, rules, or deployment workflows, duplicating configuration increases maintenance overhead and easily causes divergence. GitLab supports configuration reuse via `include`, components, and extension mechanisms such as `extends`. However, shared configuration is also a pipeline dependency: if its content changes, build and deployment behavior can change with it.

## Why pin shared configurations?

Suppose multiple projects all load a `node.yml` file from a CI templates repository. If those projects reference the `main` branch, a change on that branch can alter the pipelines of every project on the next pipeline creation, even when the application repositories have no new commits.

Version pinning establishes a clear baseline for what configuration the pipeline uses:

- Pipelines load only the selected commit or version.
- Reviewers can see exactly which shared configuration change is introduced via a merge request.
- Older pipelines can be reproduced or investigated by referencing the pinned ref.
- Upgrading becomes an intentional change that can be tested and rolled back.

Branches such as `main`, `develop`, or `stable` are movable refs. Version tags are more readable but can still be moved if repository permissions allow. A commit SHA identifies an exact revision of a repository and is suitable when exact content pinning is needed.

## Pinning configurations from another project by commit SHA

With `include:project`, you specify the repository containing the configuration, the ref, and the file path. If `ref` is omitted, GitLab uses the included project's default ref; this behavior can cause pipelines to pick up new configurations whenever the default branch changes.

For example, an application repository loads a Node.js template from a shared project:

```yaml
include:
  - project: 'platform/ci-templates'
    ref: '0123456789abcdef0123456789abcdef01234567'
    file: '/templates/node-test.yml'

stages:
  - test

unit_tests:
  extends: .node-test
  variables:
    NODE_ENV: test
```

The SHA string in the example is an illustrative placeholder; replace it with a full commit SHA that has been reviewed in the `platform/ci-templates` repository. The `file` path is relative to the root of the included project.

Inside the shared template, jobs can be declared as hidden jobs starting with a dot so application jobs inherit them via `extends`:

```yaml
.node-test:
  image: node:22-alpine
  script:
    - npm ci
    - npm test
```

The `unit_tests` job inherits configuration from `.node-test`. Attributes declared directly in the application job can override or merge with inherited configuration according to GitLab's rules. Therefore, when reviewing template changes, inspect both inherited values and overrides in the calling repository.

**Use a commit SHA when exact content pinning is needed.** If you want to use version tags, protect release tags in the template repository and restrict who can create, modify, or delete tags. A tag named `v2.3.0` is only reliable as a stable milestone if repository policy prevents moving tags after release.

## Using version tags when a repository has a release workflow

Version tags help users understand which release line a configuration belongs to. Example:

```yaml
include:
  - project: 'platform/ci-templates'
    ref: 'v2.3.0'
    file: '/templates/node-test.yml'
```

This is readable and convenient for upgrading from `v2.3.0` to `v2.4.0`. However, Git tags are not inherently immutable. To reduce risk:

1. Release tags only after the configuration has been reviewed and tested.
2. Enable release tag protection to restrict who can create or modify tags.
3. Never reuse tag names for different contents.
4. Record the commit SHA the tag points to at release time.
5. For the highest level of assurance, use a commit SHA in `ref` instead of relying solely on tags.

Tags are manageable version names; SHAs are exact revision identifiers. You can use tags in your release workflow while recording the corresponding SHA in release notes or change logs for traceability.

## Pinning CI/CD components by version

A GitLab CI/CD component packages a reusable piece of configuration and is referenced by component address and version. Example:

```yaml
include:
  - component: '$CI_SERVER_FQDN/platform/ci-components/node-test@1.4.2'
    inputs:
      stage: test
      node_version: '22'
```

The component address takes the form `<GitLab host>/<project path>/<component name>@<version>`. The example uses the exact version `1.4.2`, rather than referencing a dynamic label such as `~latest` or an auto-updating version range.

Components can expose inputs for calling projects to pass parameters. Data types and input names must match the published component. Version pinning keeps component changes under control; when upgrading, change the version in a merge request and test the pipeline just like a dependency update.

Do not assume every component is available on every GitLab instance. Components must be published to the GitLab CI/CD Catalog or provided via a mechanism supported by the instance. Verify the path, access permissions, and component version in the source project.

## Verifying contents of remote includes

`include:remote` loads a YAML file from a URL. URLs can point to contents that change over time, especially if the URL uses a branch or an unversioned path. On GitLab versions supporting the `integrity` attribute, you can enforce SHA-256 verification of the downloaded content:

```yaml
include:
  - remote: 'https://ci.example.com/templates/security.yml'
    integrity: 'sha256-<base64-sha256-of-file-content>'
```

The `integrity` value must be the string `sha256-` followed by the Base64-encoded SHA-256 digest of the exact file content. The bracketed portion is a placeholder, not a valid value to put into a pipeline. Compute the digest from the downloaded content and verify it over a trusted channel; if the file changes, the digest no longer matches and GitLab rejects the include.

`integrity` ensures the received content matches the declared digest. It does not by itself prove the URL publisher is trustworthy, nor guarantee the file contains no dangerous commands. Review the source, verify contents, and update URLs and digests through merge requests.

This attribute depends on a GitLab version supporting `include:remote:integrity`. If your instance does not support it yet, use a controlled GitLab repository pinned via `include:project` with a commit SHA, or upgrade the instance according to operational procedures.

## `include:local` and GitLab-bundled templates

`include:local` loads a file from the same repository as the main `.gitlab-ci.yml`:

```yaml
include:
  - local: '/.gitlab/ci/common-jobs.yml'
```

Because local files belong to the same repository revision, the pipeline uses the file content from the commit creating the pipeline. When an application commit updates both `.gitlab-ci.yml` and an included file, both parts are version-controlled together. This is suitable when splitting configuration within one repository without creating cross-project dependencies.

GitLab also provides `include:template` to use configuration templates bundled with the product. Templates are supplied according to the running GitLab instance version; when the instance is upgraded, template contents may change with the release. If strict content control across GitLab upgrades is required, place the needed configuration into an organization-managed shared repository and pin a specific ref.

## Include types and version control levels

| Mechanism | How content is selected | How changes are controlled |
| --- | --- | --- |
| `include:local` | File in the same repository revision. | Pinned to the commit of the repository calling include. |
| `include:project` | File in another project, selected via `ref`. | Use commit SHA, or protected release tags. |
| `include:component` | Published component, selected via version. | Use specific versions and upgrade through reviews. |
| `include:remote` | File via URL. | Use fixed versioned URLs and `integrity` if supported by GitLab. |
| `include:template` | Template bundled with the GitLab instance. | Track GitLab versions; copy into a managed project if independent pinning is needed. |

Not every include type shares the same `ref` syntax. Pick the mechanism matching your configuration source and apply the pinning method supported by that mechanism.

## Includes are merged with the calling project's configuration

GitLab loads included files and merges them with the root configuration according to CI/CD configuration merge rules. Include order and declarations in the root file can affect the final configuration. Jobs or variables in the calling project can supplement or override parts of shared configuration.

For example, a shared template declares a hidden job:

```yaml
.deploy-base:
  image: alpine:3.20
  before_script:
    - ./ci/login-registry.sh
  script:
    - ./ci/deploy.sh
```

The calling project can extend it and add an environment:

```yaml
deploy_staging:
  extends: .deploy-base
  environment:
    name: staging
  variables:
    DEPLOY_TARGET: staging
```

When upgrading a template, do not inspect only the changed source file. Check the merged configuration, especially `script`, `before_script`, `after_script`, `rules`, `variables`, `image`, `services`, `tags`, `environment`, and `artifacts`. A change in shared configuration can affect every project calling it.

## Workflow for upgrading configuration dependencies

Do not update shared refs directly on an application's default branch without review. A safe upgrade workflow can include:

1. **Identify the current version:** record the project, file, ref/tag/commit SHA, or component version currently in use.
2. **Read upstream changes:** check merge requests, release notes, or diffs from the current revision to the target revision.
3. **Assess impact:** identify affected jobs, variables, rules, runner tags, permissions, artifacts, and deployment environments.
4. **Create an upgrade merge request:** change `ref` or component version in an isolated change, noting the reason and target revision.
5. **Run test pipelines:** test pipelines on a test branch and across critical trigger sources such as push, merge request, or schedule.
6. **Review final configuration:** verify actual included files, generated jobs, rule conditions, and runnable commands.
7. **Merge and monitor:** after merging, watch the initial pipelines and retain the old revision info for rollback.

Example upgrading a project template from an old commit SHA to a new commit SHA:

```diff
 include:
   - project: 'platform/ci-templates'
-    ref: '0123456789abcdef0123456789abcdef01234567'
+    ref: '89abcdef0123456789abcdef0123456789abcdef'
     file: '/templates/node-test.yml'
```

These are two illustrative SHA placeholders. In actual changes, copy the SHA from the template repository after reviewing the commit rather than inventing or guessing a value.

## Security risks of shared configurations

CI configuration is executable code. An include can alter script commands, images, services, runner tags, environment variables, artifacts, and deployment conditions. If a configuration source is compromised or a ref is moved, calling projects may execute unexpected behavior on the next pipeline creation.

Apply these principles:

- Include only from projects, registries, or URLs belonging to trusted sources with clear ownership.
- Restrict write permissions to template repositories and component publishing permissions.
- Protect release branches/tags; prevent unauthorized users from modifying pinned refs.
- Review any change that can execute commands, access secrets, select runners, or deploy to environments.
- Use protected variables and protected environments; never expose production secrets to jobs from untrusted refs.
- Do not grant shared configurations broader permissions than required; separate general build templates from production deploy templates.
- Track change history and maintain the ability to revert to a known-good revision.

Pinning a commit SHA freezes content, but does not replace reviewing that content. A malicious commit remains malicious even if its SHA never changes.

## Diagnosing when shared configurations do not load as expected

| Symptom | Possible cause | How to check and resolve |
| --- | --- | --- |
| Pipeline receives new configuration without project changes | Include points to a branch or mutable ref. | Inspect `include` and pin a commit SHA or protected release tag. |
| Included file not found | Wrong project path, file path, or non-existent ref. | Check read permissions on source project, filename, and revision. |
| Component not found | Wrong component address/version or component not published for the instance. | Check the Catalog, project path, component name, and published versions. |
| Remote include rejected | `integrity` digest mismatches downloaded content or URL changed. | Fetch content from a trusted source, re-verify digest, and update alongside URL via review. |
| Job inherits unexpected behavior | Included configuration merged with root file or job overrides. | Inspect merged configuration, `extends`, include order, and calling project declarations. |
| Template upgrade prevents job from running | Changes to `rules`, `workflow`, `needs`, `tags`, or variables. | Compare diffs, inspect the pipeline graph, and verify actual pipeline source. |

GitLab provides a view of the expanded/merged YAML pipeline configuration inside the CI/CD Editor or Pipeline Editor depending on version. Use the merged configuration to investigate the final outcome rather than reading a single included file alone.

## Hands-on exercise

1. Create or select a CI templates repository containing a hidden `.node-test` job.
2. In an application project, use `include:project` with a full commit SHA and `extends` to create a test job.
3. Create a protected release tag for the template; compare calling by tag versus calling by commit SHA.
4. If your GitLab instance supports CI/CD components, publish a test component and call it using a specific version.
5. Try changing the ref to a mutable branch in a test environment; observe that new pipelines can receive new content when the branch advances.
6. Create a merge request upgrading the SHA or component version; review the diff, merged configuration, pipeline graph, and test results before merging.
7. Record the previous revision and practice rolling back by restoring the earlier pinned ref.

Upon completion, you can reuse configurations across multiple repositories while still controlling the executed version. Pinning commit SHAs or component versions, reviewing changes, and protecting configuration sources keep pipelines stable, traceable, and less exposed to risk when shared templates are updated.
