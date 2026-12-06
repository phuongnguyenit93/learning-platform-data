# CI/CD Components and Configuration Inputs When Supported by the Platform

When multiple repositories require the same checking, build, or release workflow, copying jobs into every `.gitlab-ci.yml` quickly causes configurations to drift. One project may have patched a security bug in a scan job while another still runs an older copy. GitLab offers configuration reuse mechanisms such as `include`, YAML anchors, `extends`, and CI/CD components. When the platform supports CI/CD components and inputs, teams can package shared jobs into versioned components while allowing calling projects to pass validated parameters.

This lesson belongs to the **Reusable Configurations** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides learners through designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also need to know how to manage artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely. This lesson focuses on CI/CD components, how to declare inputs, and limitations to check before using them in a project.

## Objectives

After this lesson, you can:

- Explain what configuration reuse problem CI/CD components solve.
- Distinguish components, `include`, `extends`, YAML anchors, CI/CD inputs, and CI/CD variables.
- Declare `spec:inputs` with data types, default values, and validation constraints.
- Invoke components using `include:component` and pass inputs.
- Package versioned components so multiple projects can share them in a controlled way.
- Avoid job name collisions, stage configuration issues, and errors when calling a component multiple times.
- Verify GitLab instance compatibility before adopting the feature.

## 1. Why is configuration reuse needed?

Suppose an organization has many repositories. Each repository needs linting, unit testing, dependency checking, and image packaging. If each project writes these jobs independently, teams must update them individually whenever changing the base image, updating scan rules, or fixing a bug in build commands. Over time, pipelines behave differently despite having the same purpose.

Configuration reuse helps:

- Standardize build/test/scan workflows across multiple projects.
- Fix a shared component once and release a new version for projects to upgrade.
- Allow projects to customize valid parameters such as stage, paths, runner tags, or check modes.
- Reduce YAML duplication and clarify responsibilities between platform teams and product teams.
- Manage changes through reviews, releases, and versioning.

However, configuration reuse also introduces dependencies. If a component changes behavior, multiple pipelines can be affected. Therefore, define a clear inputs interface, review component code, and pin the version in use.

## 2. Reuse mechanisms in GitLab CI/CD

GitLab provides multiple mechanisms serving different scopes:

| Mechanism | Scope of use | When appropriate |
| --- | --- | --- |
| YAML anchors and aliases | Within the same YAML file | Sharing a small configuration snippet inside one `.gitlab-ci.yml` |
| `extends` | Inheriting job configuration from a hidden job/template | Multiple jobs in the same configuration need shared `image`, `before_script`, `tags`, or default settings |
| `include:local` | Another file in the same repository | Splitting a large pipeline into modular files |
| `include:project` | Configuration file from another GitLab project | Using shared templates managed in an internal repository |
| `include:template` | Built-in template provided by GitLab | Starting from common pipeline templates |
| CI/CD component | Configuration unit with an inputs interface and versioning | Sharing jobs/workflows across projects in a governed manner |

A CI/CD component is a pipeline configuration unit that other projects can bring in via `include:component`. A component can contain one or more jobs, hidden jobs, and related configuration. Inputs allow consumers to customize values exposed by the component author.

A component is not a container image, library package, or program installed onto a runner. It is configuration merged into the pipeline by GitLab when the pipeline is created. Scripts inside a component still execute on runners using the executor, image, permissions, and environment defined by the job configuration.

## 3. Platform prerequisites and supportability

CI/CD components and CI/CD inputs depend on the GitLab version, instance settings, and whether administrators have enabled them. To publish a component and reference it via `include:component`, the project containing the component must be configured as a CI/CD Catalog project according to GitLab requirements. On GitLab Self-Managed, the feature or catalog may not be enabled yet; on GitLab.com, availability depends on the current service tier and policies.

Before adopting them, verify:

1. The GitLab instance runs a version supporting `include:component` and `spec:inputs`.
2. The project containing the component is configured as a CI/CD Catalog project if you want to publish and reference it via `include:component`.
3. Users have read access to the component project and the project is configured with appropriate access permissions.
4. The required component version has been created and is accessible from calling projects.
5. The instance's own CI Lint or Pipeline Editor accepts the syntax and schema being used.

If the instance does not yet support CI/CD components, use `include:project` or `include:local` to reuse YAML files. Do not assume every GitLab.com feature is available on every GitLab Self-Managed instance.

## 4. Declaring inputs with `spec:inputs`

Inputs define the parameters a reusable configuration allows callers to pass. The declaration typically begins with `spec:`, followed by `inputs:`. The YAML separator `---` ends the specification section and starts the actual pipeline configuration.

Example of a simple component file:

```yaml
spec:
  inputs:
    stage:
      description: "Stage to run dependency audit"
      default: test
    scan-path:
      description: "Path to scan"
      default: "."
    allow-failure:
      description: "Whether to allow the job to fail without failing the pipeline"
      type: boolean
      default: false
---

dependency_audit:
  stage: $[[ inputs.stage ]]
  allow_failure: $[[ inputs.allow-failure ]]
  script:
    - ./scripts/audit-dependencies.sh "$[[ inputs.scan-path ]]"
```

In the example:

- `stage` is a string with default value `test`.
- `scan-path` is a string with default value `.`.
- `allow-failure` is a boolean defaulting to `false`.
- `$[[ inputs.<name> ]]` is GitLab's input interpolation syntax.
- The content after `---` is the job configuration added to the pipeline.

If an input has no `default`, the caller must supply a value. GitLab validates inputs against their definitions when processing configuration; an input with the wrong type or failing constraints can prevent the pipeline from being created.

## 5. Common input attributes

Depending on the GitLab version, inputs support attributes such as `type`, `default`, `description`, `options`, and `regex`.

| Attribute | Purpose | Example |
| --- | --- | --- |
| `type` | Specifies the input's data type | `string`, `number`, `boolean`, `array` |
| `default` | Value used when the caller omits the input | `default: test` |
| `description` | Describes meaning and usage | `description: "Stage to run tests"` |
| `options` | Restricts string values to a list of choices | `options: [test, security]` |
| `regex` | Validates a string against a regular expression | `regex: '^v[0-9]+\.[0-9]+\.[0-9]+$'` |

### Restricting choices with `options`

If a component only allows specific stages, use `options` instead of accepting arbitrary strings:

```yaml
spec:
  inputs:
    stage:
      type: string
      options:
        - test
        - security
      default: test
---

dependency_audit:
  stage: $[[ inputs.stage ]]
  script:
    - ./scripts/audit-dependencies.sh
```

The passed value must belong to the allowed list. This catches configuration errors early, such as mistyping `securty` instead of `security`.

### Validating format with `regex`

For string inputs with a specific format, `regex` can be used:

```yaml
spec:
  inputs:
    release-tag:
      type: string
      regex: '^v[0-9]+\.[0-9]+\.[0-9]+$'
---

show_release:
  script:
    - echo "Release tag: $[[ inputs.release-tag ]]"
```

Inputs matching patterns like `v2.4.1` are valid; values like `latest` or `v2.4` are rejected. Regex suits syntax validation; if complex business rules must be checked, verify them further inside the job.

### Choosing explicit data types

Boolean and number example:

```yaml
spec:
  inputs:
    retries:
      type: number
      default: 2
    verbose:
      type: boolean
      default: false
---

run_checks:
  script:
    - ./scripts/check.sh --retries "$[[ inputs.retries ]]"
    - if [ "$[[ inputs.verbose ]]" = "true" ]; then echo "Verbose mode"; fi
```

Declaring the right type enables GitLab to validate input data before jobs run. When an input is interpolated into a shell command, still wrap it in appropriate quotes and avoid constructing commands from untrusted strings.

## 6. Calling a CI/CD component from a consumer project

A project uses a component via `include:component`. The component address has the form:

```text
$CI_SERVER_FQDN/group/project/component-name@version
```

Where:

- `$CI_SERVER_FQDN` is the hostname of the GitLab instance.
- `group/project` is the project hosting the component.
- `component-name` is the component name published in the project.
- `version` is the version or ref the project wants to use.

Example:

```yaml
include:
  - component: $CI_SERVER_FQDN/platform/ci-components/dependency-audit@1.2.0
    inputs:
      stage: security
      scan-path: "services/api"
      allow-failure: false

stages:
  - build
  - test
  - security
  - deploy
```

GitLab fetches the component from the referenced project, applies the inputs, and merges the component's configuration into the calling project's pipeline. The `security` stage must exist in the pipeline's stage list or be supplied by appropriate configuration; if a component requires an undeclared stage, the pipeline can become invalid.

Inputs must match the names and types published in `spec:inputs`. If a component does not define a `scan-path` input, passing it causes a configuration error rather than silently creating a new variable.

## 7. Organizing and publishing versioned components

Components should live in a dedicated project with proper reviews and release workflows. To publish components in the CI/CD Catalog, the hosting project must be enabled as a Catalog project and meet GitLab's release requirements. Component files are typically placed in the `templates/` directory, with each YAML file representing a component; the filename is used as the `component-name` portion of the reference address.

General workflow:

1. Create a project to host components and restrict write permissions.
2. Write the component YAML with clear `spec:inputs`, defaults, and validation.
3. Write documentation describing purpose, inputs, required permissions, outputs, and usage.
4. Validate configuration with CI Lint and test in a sample project.
5. Review changes, especially shell commands, images, tokens, and artifacts.
6. Create a release/tag for the tested version.
7. Configure the project as a CI/CD Catalog project, verify components in `templates/`, and publish according to catalog requirements.
8. Announce new versions and upgrade plans to consumer projects.

Do not publish a new component release by silently modifying the contents of a version tag already pinned by other projects. A published version should remain immutable so runs with the same configuration remain traceable and reproducible.

## 8. Managing component versions

Projects calling a component should pin a tested version, such as `@1.2.0`, rather than always pointing to a development branch such as `@main`.

| Reference style | Characteristics | Recommendation |
| --- | --- | --- |
| Fixed version, e.g. `@1.2.0` | Traceable results; updates only when the project intentionally changes versions | Suitable for critical and production pipelines |
| Development ref/branch, e.g. `@main` | Content can change with new commits | Use only for testing or component development |
| Newer version within the same major | May include features or compatible changes per versioning policy | Check release notes and test pipelines before upgrading |

A useful versioning convention:

- **PATCH:** bug fixes or updates that do not alter the published inputs interface.
- **MINOR:** adding optional inputs or backward-compatible features.
- **MAJOR:** changing or removing inputs, changing default behavior, or altering job generation in a way that could break consumer projects.

SemVer is a versioning convention; GitLab does not automatically enforce compatibility guarantees unless the publishing team conducts proper reviews.

## 9. Calling the same component multiple times without conflicts

A project may need the same component to scan multiple directories or run multiple variants. If a component always creates a fixed job name `dependency_audit`, calling it twice can cause the two identically named configurations to merge or partially overwrite each other, producing unexpected behavior.

Expose an input to create distinct job names:

```yaml
spec:
  inputs:
    job-prefix:
      type: string
      default: "audit-"
    scan-path:
      type: string
      default: "."
---

"$[[ inputs.job-prefix ]]dependency-audit":
  stage: security
  script:
    - ./scripts/audit-dependencies.sh "$[[ inputs.scan-path ]]"
```

A project can call it twice:

```yaml
include:
  - component: $CI_SERVER_FQDN/platform/ci-components/dependency-audit@1.2.0
    inputs:
      job-prefix: "api-"
      scan-path: "services/api"
  - component: $CI_SERVER_FQDN/platform/ci-components/dependency-audit@1.2.0
    inputs:
      job-prefix: "worker-"
      scan-path: "services/worker"
```

The two calls create two differently named jobs. Choose recognizable prefixes and ensure job names do not collide with existing jobs in the project or other components.

## 10. Merging configurations and avoiding unintended overrides

GitLab merges included files with the root configuration. When multiple sources declare the same job name, configuration keys can merge under GitLab's configuration rules; settings in the root `.gitlab-ci.yml` can override corresponding entries from includes. This is useful for customization, but can also accidentally alter component behavior.

Example where a project redeclares `dependency_audit`:

```yaml
dependency_audit:
  tags:
    - linux
```

If the component also defines a job with the same name, GitLab may merge the attributes instead of creating a second independent job. Readers must inspect the merged configuration to know the final `script`, `rules`, `tags`, `variables`, `needs`, and other attributes.

Principles:

- Use job names with a prefix specific to the component.
- Expose only inputs genuinely needed by consumer projects.
- Avoid defining global keywords like `variables`, `default`, or `stages` inside a component if they could affect the entire pipeline.
- If a component requires a dedicated stage, document clearly that projects must declare that stage or use a stage input with a valid options list.
- Inspect merged YAML to catch duplicate job names, overridden rules, or broken `needs`.

## 11. How do inputs differ from CI/CD variables?

Both inputs and variables can alter pipeline behavior, but they operate at different times and scopes.

| Criterion | CI/CD inputs | CI/CD variables |
| --- | --- | --- |
| Timing | Validated and interpolated when GitLab processes configuration/creates the pipeline | Injected into the job environment or used during pipeline processing depending on source |
| Data types | Can declare string, number, boolean, array | Values are typically represented as strings |
| Validation | Can declare default, options, regex, and type | Usually requires checks in scripts or separate configuration |
| Mutability during job run | Input values are interpolated into configuration and are not runtime variables for jobs to update | Jobs can read values from the environment; shells can reassign variables in their own process |
| Appropriate purpose | Pipeline/component configuration parameters with an explicit interface | Runtime configuration, credentials, and environment values |

Inputs do not automatically become environment variables. To use an input value inside a script, the component must interpolate it into configuration, as shown in `$[[ inputs.scan-path ]]`.

### Passing inputs to regular included files

Inputs are also useful when reusing configuration files via `include:project`, even when a project does not yet use the CI/CD Catalog:

```yaml
include:
  - project: platform/ci-templates
    ref: v2.3.0
    file: /templates/security-scan.yml
    inputs:
      stage: security
      scan-path: "services/api"
```

The `/templates/security-scan.yml` file in the included project must declare the corresponding inputs with `spec:inputs` and the `---` separator. This reuses parameterized configuration files; it does not turn that file into a CI/CD Catalog component. Pin the template project's `ref` to avoid unexpected changes.

Do not pass secrets through inputs. Input values are interpolated into pipeline configuration and can appear in merged configuration or other display contexts. Secrets should be supplied via protected CI/CD variables or external secrets providers following least privilege.

## 12. Securing components and inputs

A component can add scripts into the calling project's pipeline. Therefore, using a component is also a code-execution trust decision.

Before using a component from another project:

- Verify the namespace/project owning the component.
- Review component code, invoked shell scripts, images, and dependencies.
- Pin a tested version; avoid using continuously changing branches in release pipelines.
- Check what runner tags, network access, artifacts, or CI/CD variables the component requires.
- Do not grant broader secrets than the job needs.
- Check permissions on the component project and the owner's review/release process.

For caller-supplied inputs:

- Use `options` or `regex` to restrict acceptable values.
- Do not interpolate unvalidated inputs into shell commands, filenames, or sensitive expressions.
- Wrap values in proper shell quotes when used as arguments.
- Validate paths to prevent accessing files outside the intended scope.
- Do not use inputs as a caller authentication mechanism or to grant secret access.

For example, the `scan-path` input should be constrained to the repository structure or checked inside the script. If a user passes `../../` or strings with special characters, the script must not inadvertently read files outside the target directory.

## 13. Comprehensive example: dependency audit component

Component file `dependency-audit.yml`:

```yaml
spec:
  inputs:
    stage:
      type: string
      options: [test, security]
      default: security
    job-prefix:
      type: string
      default: ""
    scan-path:
      type: string
      default: "."
    severity-threshold:
      type: string
      options: [low, medium, high, critical]
      default: high
---

"$[[ inputs.job-prefix ]]dependency-audit":
  stage: $[[ inputs.stage ]]
  image: alpine:3.21
  script:
    - ./scripts/audit-dependencies.sh --path "$[[ inputs.scan-path ]]" --threshold "$[[ inputs.severity-threshold ]]"
  artifacts:
    when: always
    paths:
      - reports/dependency-audit.json
    expire_in: 1 week
```

Project using the component:

```yaml
stages:
  - build
  - test
  - security
  - deploy

include:
  - component: $CI_SERVER_FQDN/platform/ci-components/dependency-audit@1.2.0
    inputs:
      stage: security
      job-prefix: "api-"
      scan-path: "services/api"
      severity-threshold: high
```

This example assumes the component project provides `scripts/audit-dependencies.sh` and the scanning tool is packaged in the selected image. In a real environment, ensure the script generates `reports/dependency-audit.json`; if the file does not exist, the artifact path cannot be collected. If you want GitLab to parse the report as a specific security report type, output the required schema and declare the corresponding `artifacts:reports` key; merely saving JSON via `paths` does not make GitLab recognize the report type.

## 14. Testing and debugging components

When a pipeline fails to create or a component behaves unexpectedly, check:

1. **Component address:** are hostname, group/project, component name, and version accurate?
2. **Access permissions:** can the calling project read the component project?
3. **Inputs:** do input names exist, are data types valid, and do values satisfy options/regex?
4. **Stage:** is the passed stage listed in the pipeline's stages?
5. **Job names:** do multiple calls to the component produce distinct job names?
6. **Merged configuration:** was the job merged or overridden by an included file or root project file?
7. **Runner:** do tags, image, executor, and network permissions satisfy the job?
8. **Version:** does the component version exist and contain what the project expects?

CI Lint and Pipeline Editor can verify syntax and merged configuration. Afterward, run a test pipeline in a sandbox project with non-sensitive data to verify scripts, artifacts, rules, and runner behavior.

| Symptom | Possible cause | Troubleshooting |
| --- | --- | --- |
| Pipeline fails to create after including component | Wrong address/version or inaccessible project | Check component reference and project read permissions |
| Invalid input error reported | Wrong input name, missing required input, or type/options/regex mismatch | Cross-check `spec:inputs` against supplied values |
| Job does not appear | `rules` inside the component excluded the job or job name merged unexpectedly | Inspect merged configuration and rule conditions |
| Job uses wrong stage | Stage input is not in the project's `stages` | Declare the stage or pass a valid stage |
| Calling component twice yields only one job | Both calls generate the same job name | Use a prefix input or distinct job names |
| Project does not receive component updates | Project pins an older version | Bump version after reviewing the new release |
| Component runs but artifact/report is missing | Script did not create the file or wrong path/schema configured | Check script, workspace, and artifact configuration |

## Completion checklist

- [ ] Can explain the purpose of CI/CD components.
- [ ] Can distinguish components from `include`, `extends`, YAML anchors, and variables.
- [ ] Know how to check GitLab version and catalog/inputs support.
- [ ] Declare `spec:inputs` with appropriate defaults, types, options, or regex.
- [ ] Call components via `include:component` and pass accurately named inputs.
- [ ] Pin tested component versions.
- [ ] Avoid job name collisions when using a component multiple times.
- [ ] Verify stages, merged configuration, runners, and access permissions.
- [ ] Do not pass secrets via inputs and review component scripts.

When a component has a clear inputs interface, managed versions, and controlled execution permissions, multiple projects can share CI/CD workflows while retaining control over parameters suited to their own repositories.
