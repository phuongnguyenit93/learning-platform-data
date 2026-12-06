# `include` from Local Files, Other Projects, and Supported Sources

When a GitLab CI/CD project has many jobs, multiple environments, or multiple teams maintaining pipelines, putting the entire configuration in a single `.gitlab-ci.yml` file becomes hard to read and hard to reuse. GitLab provides the `include` keyword to assemble multiple configuration files into a unified pipeline configuration. Those files can reside in the current repository, another project, an external URL, or configuration sources provided by GitLab.

`include` helps extract shared configurations, split pipelines by function, and standardize workflows across repositories. In this GitLab CI/CD hands-on module, the key skill is choosing the right include source, managing versions and access permissions, understanding how GitLab merges configurations, and verifying the final result before running the pipeline.

## 1. When does `include` take effect?

GitLab processes included files during pipeline creation. It fetches or reads the referenced configuration files, resolves nested includes, merges their contents with the root `.gitlab-ci.yml`, and only then builds the pipeline graph consisting of workflows, stages, and jobs.

This has an important consequence: `include` is a configuration composition mechanism before any job runs. It is not a file-download command inside `script`, does not create a new job, and does not pass artifacts from one job to another.

```mermaid
flowchart TD
    A["Root .gitlab-ci.yml"] --> B["Read include list"]
    B --> C["Read local / project / remote / template / component files"]
    C --> D["Process nested includes"]
    D --> E["Merge configuration"]
    E --> F["Evaluate workflow and rules"]
    F --> G["Build pipeline graph"]
    G --> H["Runner executes jobs"]
```

An included file does not need to be copied into the main repository. GitLab references configuration sources according to the include type and corresponding permissions. If a source does not exist, is inaccessible, or contains invalid YAML, the pipeline can fail right at pipeline creation before any job runs.

## 2. Supported include sources

GitLab supports several common types of configuration sources:

| Type | Source | Common fields | Suitable use case |
|---|---|---|---|
| `local` | File within the repository running the pipeline. | `local` | Splitting jobs by function while keeping configuration in the same project. |
| `project` | File in another GitLab project's repository. | `project`, `file`, `ref` | Using centrally managed internal templates. |
| `remote` | YAML file via an HTTP(S) URL accessible from GitLab. | `remote`, optionally with `integrity` if supported by the version | Using configuration stored in an external source. |
| `template` | CI/CD template provided by GitLab. | `template` | Adding standard workflows such as security scanning. |
| `component` | Versioned CI/CD component. | `component`, `inputs` | Reusing a pipeline unit with a well-defined input interface. |

Multiple sources can be combined in one `include` list. Choose sources based on ownership, reliability, version-pinning capability, and how the team intends to maintain the configuration.

## 3. Including local files with `include:local`

`include:local` reads a YAML file located in the same repository as the root `.gitlab-ci.yml` file:

```yaml
include:
  - local: '/ci/jobs/test.yml'
  - local: '/ci/jobs/build.yml'
  - local: '/ci/jobs/deploy.yml'
```

In this example, the repository has three separate configuration files for test, build, and deploy. The leading `/` represents a path from the root directory of the repository. Relative paths such as `ci/jobs/test.yml` can also be used; pick one consistent style so readers can locate files easily.

A local file can contain jobs, `stages`, `variables`, `default`, `workflow`, or other top-level configuration keywords according to GitLab CI/CD syntax. Example:

```yaml
# .gitlab-ci.yml
stages:
  - verify
  - build
  - deploy

include:
  - local: '/ci/common.yml'
  - local: '/ci/jobs.yml'
```

```yaml
# ci/common.yml
default:
  image: alpine:3.20
  before_script:
    - echo "Prepare job environment"
```

```yaml
# ci/jobs.yml
lint:
  stage: verify
  script:
    - ./ci/lint.sh

build_app:
  stage: build
  script:
    - ./ci/build.sh
```

### Local paths and nested includes

`local` paths are resolved within the repository of the running pipeline, on the ref containing the root `.gitlab-ci.yml`. If a file included from another project declares `include:local`, that local path is still looked up in the project running the pipeline—it does not automatically switch to the project where the included file is stored.

This detail easily causes errors when building a shared configuration library. If a file in a template project needs to reference another file within that same template project, consider using `include:project` with an explicit path and ref rather than assuming `include:local` will fetch files from its own project.

GitLab also supports patterns to include multiple local files in appropriate cases. When using wildcards, keep the file layout clear and avoid accidentally including experimental files or files not meant for the current pipeline.

## 4. Including from another project with `include:project`

`include:project` is used when multiple repositories need to share configurations managed in a central project, such as `platform/ci-templates`.

```yaml
include:
  - project: 'platform/ci-templates'
    ref: 'v2.4.1'
    file: '/templates/nodejs.yml'
```

Fields:

- `project`: full path of the project containing the configuration file.
- `file`: file path within that repository. A list of files can be used when multiple files need to be included.
- `ref`: branch, tag, or commit SHA containing the configuration. If omitted, GitLab uses the default ref of the included project.

Example of a template project with multiple configurations:

```yaml
include:
  - project: 'platform/ci-templates'
    ref: 'v2.4.1'
    file:
      - '/templates/base.yml'
      - '/templates/security.yml'
```

### Source project access permissions

The project containing templates can be private. The user creating the pipeline must have read access to the source project as required by GitLab; otherwise, GitLab cannot fetch the configuration file. This permission check occurs during configuration processing, not via permissions a job could grant itself by running `git clone` in `script`.

When designing an internal template project:

- Grant read access to the appropriate consumer project groups.
- Keep the template project stable with designated maintainers.
- Never place secrets in shared YAML files.
- Pin `ref` to a release tag or verified commit SHA.
- Establish a version update workflow so consumer projects upgrade intentionally.

### Why pin `ref`?

If an include omits `ref`, configuration is fetched from the source project's default ref. Whenever that ref changes, consumer project pipelines may change alongside it without any commit in the consumer repository.

To improve reproducibility, use immutable version tags per team policy or a commit SHA:

```yaml
include:
  - project: 'platform/ci-templates'
    ref: '4f6d8b2a9c1e'
    file: '/templates/nodejs.yml'
```

Tags are readable and convenient for upgrades; commit SHAs pin exact contents. If an organization allows moving tags, a tag no longer guarantees immutability. For critical release pipelines, enforce tag protection and change review in the template project.

## 5. Including from a URL with `include:remote`

`include:remote` fetches a YAML file from an HTTP(S) URL:

```yaml
include:
  - remote: 'https://ci.example.com/templates/security.yml'
```

Remote sources fit when configuration is stored in a system outside GitLab. GitLab must be able to reach the URL when creating the pipeline. Remote configurations typically need to be publicly accessible; do not assume GitLab will use job credentials or tokens declared in `script` to authenticate against a remote server.

### Risks of mutable URL content

A fixed URL can return different contents over time. If the administrator of a remote source modifies the file, consumer pipelines may receive new configuration on the next run even though the consumer repository has not changed.

To control changes:

- Use versioned URLs or immutable paths if supported by the source.
- Prefer sources with clear review and release processes.
- Include only from trusted domains over HTTPS.
- Use `integrity` to verify remote contents if your deployed GitLab version supports this attribute.
- Monitor upstream changes and test pipelines after upgrading.

Example illustrating the integrity attribute:

```yaml
include:
  - remote: 'https://ci.example.com/releases/security-v3.yml'
    integrity: 'sha256-<BASE64_SHA256_DIGEST>'
```

`<BASE64_SHA256_DIGEST>` is a placeholder and must be replaced with the actual SHA-256 digest in the integrity format required by GitLab. Do not copy the literal placeholder into a pipeline. Confirm that your GitLab version supports `include:remote:integrity` before using it; if unsupported, pin the remote source by another means or move the configuration into a version-controlled project.

## 6. Including GitLab-provided templates

GitLab maintains CI/CD templates for several common workflows. You can include a template by name:

```yaml
include:
  - template: 'Jobs/SAST.gitlab-ci.yml'
```

Templates can provide standardized jobs and configurations, such as security scanning or language/framework workflows. Template names and contents depend on the GitLab version and enabled features.

Before using a template:

1. Check whether the template name exists on your GitLab instance version.
2. Read the template documentation to learn what jobs, variables, stages, and dependencies it requires.
3. Check whether the template creates jobs with names that collide with existing jobs.
4. Determine whether stages must be added to `stages` or input variables configured.
5. Use CI Lint to inspect the merged configuration and test on an appropriate branch.

Do not treat GitLab templates as configurations that require no review. Templates still affect the pipeline graph, access permissions, runner resources, and execution time. Review them before adopting them in projects with custom release rules.

## 7. Including versioned CI/CD components

A CI/CD component is a reusable configuration unit with a declared input interface. Components are typically referenced by project address, component name, and version:

```yaml
include:
  - component: '$CI_SERVER_FQDN/platform/ci-components/build-image@1.2.0'
    inputs:
      stage: build
      image-name: app
```

The component address takes the form `<GitLab instance>/<project path>/<component name>@<version>`. Valid inputs depend on the `spec:inputs` declared by the component. You can use components from the CI/CD Catalog or component projects managed according to organizational policy.

Components are suitable when a team wants to share a pipeline unit with a clear contract: callers pass inputs, and the component creates corresponding jobs and behavior. Compared to including a free-form YAML file, components standardize naming, versioning, and the configuration interface.

When using components:

- Pin a specific version instead of relying on a continuously changing version.
- Read `spec:inputs` and check types, defaults, options, or regex constraints.
- Inspect what jobs the component creates and what stages/variables it expects.
- Avoid passing secrets through inputs; supply credentials using appropriate security mechanisms.
- Verify read permissions on the project hosting the component and catalog accessibility.

## 8. Combining multiple include sources

A pipeline can pull base configuration from an internal project, add local jobs, and use a GitLab template:

```yaml
stages:
  - verify
  - build
  - deploy

include:
  - project: 'platform/ci-templates'
    ref: 'v2.4.1'
    file: '/templates/security.yml'
  - local: '/ci/jobs/test.yml'
  - template: 'Jobs/SAST.gitlab-ci.yml'

variables:
  APP_ENV: "test"
```

When combining multiple sources, check:

- Whether job names collide across files.
- Whether files declare conflicting `stages`.
- Whether `default`, `variables`, `workflow`, or other top-level keywords merge unintentionally.
- Whether any job is overridden or altered by another included file.
- Whether a template requires specific variables, permissions, or runner tags.

A successful include only proves GitLab fetched and merged the configuration; it does not prove the jobs are properly designed for the project's workflow.

## 9. Configuration merge order and rules

GitLab processes included files in the order they appear in the list; nested includes are also processed. Afterward, the configuration in the root `.gitlab-ci.yml` is merged last and has higher precedence than included files. When the same key is declared multiple times, configuration merges according to GitLab's rules: hashes/maps are merged by key, whereas arrays are typically replaced as a whole value. Configuration in the root file can override corresponding values from included files.

Example shared file:

```yaml
# /ci/base.yml
build_app:
  image: node:22-alpine
  variables:
    LOG_LEVEL: info
    BUILD_MODE: release
  script:
    - npm run build
```

Root file:

```yaml
include:
  - local: '/ci/base.yml'

build_app:
  variables:
    LOG_LEVEL: debug
    APP_NAME: storefront
```

After merging, the `build_app` job keeps `image` and `script` from the shared file. The `variables` map is merged by key: `LOG_LEVEL` takes `debug` from the root file, `BUILD_MODE` keeps `release`, and `APP_NAME` is added.

However, arrays are not automatically concatenated. If the root file declares `script`, `rules`, `tags`, `needs`, or another list under the same key as an included file, the corresponding list may be completely replaced by the merge rules. Do not assume two `script` or `rules` lists will be appended together.

### Duplicate job names

If multiple files define the same job name, GitLab merges that job's attributes. This can be a way to customize a shared job, but it can also produce confusing results if it is unclear which file overrides which attribute.

Recommended practices:

- Namespace or prefix job names by team/function when jobs are not intended to be overridden.
- Use hidden jobs and `extends` for explicit inheritance relationships.
- Override jobs with the same name only when an extension point has been intentionally designed.
- Inspect the merged YAML configuration with CI Lint.

## 10. Conditional includes

You can include a configuration only when conditions match by using `rules` inside an include entry:

```yaml
include:
  - local: '/ci/deploy.yml'
    rules:
      - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

This example only includes the deploy configuration when the pipeline runs on the default branch. Supported conditions such as `if`, `exists`, or `changes` can be used depending on the include type and GitLab version. Check the documentation for your deployed version, as capabilities and evaluation contexts for include conditions can vary.

`include:rules` are evaluated while GitLab processes the configuration, before any job runs. Therefore, do not use variables generated in `script` or variables that only exist at job runtime to decide includes. Use variables available at pipeline creation time or appropriate configuration inputs.

Example of conditional include by changed files:

```yaml
include:
  - local: '/ci/frontend.yml'
    rules:
      - changes:
          - frontend/**/*
          - package.json
```

This condition reduces unnecessary configuration in pipelines that do not touch the frontend. Test with push, merge request, schedule, and other pipeline sources because diff calculation depends on the event context.

## 11. Variables in `include`

Not all variables can be used in `include`. GitLab resolves includes before jobs run and before ordinary YAML variables become the job environment. Variables created by jobs or `script` cannot be used to construct include paths.

When parameterizing configuration, prefer `spec:inputs` and pass `inputs` into components or input-enabled configuration files. For include fields that support variables, only use variables available at GitLab configuration processing time according to the current version's documentation.

Example of avoiding reliance on job variables:

```yaml
variables:
  TEMPLATE_FILE: '/ci/deploy.yml'

include:
  - local: '$TEMPLATE_FILE'
```

The YAML variable `TEMPLATE_FILE` is not a reliable source for include resolution at this stage. Declare the path directly or use GitLab-supported input/conditional include mechanisms.

## 12. Distinguishing configuration `include` from child pipelines using artifacts

Top-level `include` assembles existing configurations when GitLab creates the pipeline. Another scenario is creating a child pipeline from a YAML file generated by a job. This is a dynamic child pipeline and uses `trigger:include:artifact`, not top-level `include:artifact`.

Illustrative example:

```yaml
stages:
  - prepare
  - trigger

generate_child_config:
  stage: prepare
  script:
    - ./ci/generate-child-config.sh > generated-child.yml
  artifacts:
    paths:
      - generated-child.yml

run_child_pipeline:
  stage: trigger
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate_child_config
```

In this case, the first job generates YAML and saves it as an artifact. The trigger job then asks GitLab to create a child pipeline from that artifact. This is a dynamic flow after the parent pipeline has started, unlike `include:local` or `include:project` which are resolved during initial pipeline configuration creation.

## 13. Example configuration layout for a project

A repository can keep the root file concise and split sections by responsibility:

```text
repository/
├── .gitlab-ci.yml
└── ci/
    ├── defaults.yml
    ├── jobs/
    │   ├── lint.yml
    │   ├── test.yml
    │   ├── build.yml
    │   └── deploy.yml
    └── rules/
        └── pipeline.yml
```

`.gitlab-ci.yml`:

```yaml
stages:
  - verify
  - build
  - deploy

include:
  - local: '/ci/defaults.yml'
  - local: '/ci/rules/pipeline.yml'
  - local: '/ci/jobs/lint.yml'
  - local: '/ci/jobs/test.yml'
  - local: '/ci/jobs/build.yml'
  - local: '/ci/jobs/deploy.yml'
```

In a larger setup, `defaults.yml` can be moved to a shared template project; security templates can be included from GitLab; a build job can be packaged as a versioned component. Each reuse mechanism should have clear boundaries so the team knows which configurations belong to the project and which are managed by the platform or another team.

## 14. Security and reliability of include sources

CI/CD files can alter shell commands, images, runner tags, deployment permissions, and secret handling. Therefore, include sources are part of the software supply chain and must be trusted like executable code.

Important practices:

- Prefer including from organization-controlled repositories with review processes.
- Pin project includes to verified tags or commits.
- For remote includes, use HTTPS, versioned sources, and `integrity` when supported.
- Never include files from URLs or projects with unknown owners.
- Restrict edit permissions on template projects and permissions to publish template tags.
- Review changes in templates before bumping versions in consumer projects.
- Do not store secrets in shared configuration files; use dedicated credential management mechanisms.
- Use protected refs, protected environments, and appropriate runners for publish/deploy jobs.
- Keep a trace of template/component versions used so pipelines can be reproduced during investigations.

A change in a template project can impact many consumer projects. Maintain versioning, changelogs, and backward-compatibility processes so upgrades do not break other teams' pipelines.

## 15. Verifying configuration after including

When a pipeline fails to create or a job disappears, inspect the merged configuration rather than reading only the root `.gitlab-ci.yml`.

Verification workflow:

1. Confirm every local path exists in the correct repository and ref.
2. Confirm included projects exist, `ref` and `file` are accurate, and the pipeline creator has read permissions.
3. Verify remote URLs are reachable from GitLab and contain valid YAML.
4. Confirm templates/components exist on the instance and at the specified version.
5. Check nested includes and `include:rules` conditions.
6. Open CI Lint to validate the configuration and view merged YAML if supported by your UI/version.
7. Check for duplicate job names, replaced arrays, missing stages, and overridden variables.
8. Test on a non-release branch or pipeline before applying to production.

CI Lint catches syntax errors and displays the configuration after includes are processed. However, it does not replace verifying real access permissions, remote source trustworthiness, or running test jobs on the appropriate runners.

## 16. Common misconceptions

- **Assuming include runs inside a job**: include is processed when GitLab creates the pipeline, before the Runner executes scripts.
- **Assuming `include:local` fetches files from the included file's project**: local paths resolve in the project running the pipeline; watch out for nested includes from other projects.
- **Omitting `ref` in `include:project`**: configuration can change whenever the source project's default ref changes.
- **Assuming GitLab uses CI_JOB_TOKEN to download remote URLs**: remote includes are fetched by GitLab during configuration processing; do not rely on job runtime credentials.
- **Assuming arrays in the root file concatenate with included arrays**: arrays under the same key are usually replaced during merge; verify `script`, `rules`, `tags`, `needs`, and `stages`.
- **Missing duplicate job names**: definitions can merge and alter job behavior.
- **Using script-generated variables to choose includes**: runtime variables do not exist yet when GitLab processes includes.
- **Confusing CI/CD components with ordinary include files**: components have dedicated input interfaces and versions; use the published address and inputs.
- **Confusing dynamic child pipelines with top-level includes**: YAML generated by a job is referenced via `trigger:include:artifact`.
- **Believing CI Lint guarantees safety**: CI Lint checks configuration validity; the team must still assess permissions, sources, and the impact of included code.

## 17. Key takeaways

`include` assembles configuration from multiple sources before GitLab constructs the pipeline graph. Use `local` to split files within a repository, `project` to share internal templates with an explicit ref, `remote` for trusted HTTPS sources, `template` for GitLab-maintained configurations, and `component` for versioned pipeline units with inputs. Understand source read permissions, merge order, array replacement, and variable limitations at include time. Pin versions, inspect merged YAML with CI Lint, and review all changes from shared sources so pipelines remain reusable while staying reproducible, maintainable, and secure.
