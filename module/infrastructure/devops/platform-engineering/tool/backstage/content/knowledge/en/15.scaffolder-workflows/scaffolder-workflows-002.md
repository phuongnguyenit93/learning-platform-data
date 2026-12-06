# Fetching a Skeleton with fetch:template and Substituting Parameters

## Learning Objectives

After completing this lesson in the **Scaffolder Workflows** chapter, you will be able to:

1. Explain the role of the `fetch:template` action in a Software Template.
2. Organize the skeleton directory and place the template source in the proper location.
3. Declare parameters using JSON Schema in `spec.parameters`.
4. Pass data from the form into `fetch:template` via `values`.
5. Substitute variables in file contents, file names, and directory names using Nunjitsu.
6. Preserve files that share syntax with Scaffolder expressions, such as GitHub Actions.
7. Test rendered output, troubleshoot common errors, and protect inputs when generating source code.

In the **DEVOPS_BACKSTAGE** module, Software Templates enable developers to create services following shared conventions. Instead of copying an old repository and editing individual places, the Platform team maintains a skeleton and lets users supply the values that need to change. The `fetch:template` action retrieves the skeleton, substitutes parameters into contents and paths, and places the result into the Scaffolder workspace so subsequent actions can publish the repository and register the Component in the Catalog.

## 1. Where Does fetch:template Fit in a Scaffolder Workflow?

A Software Template is a `kind: Template` entity in the Software Catalog. It describes the input form, list of actions, and results displayed after execution. When a user selects a template on the `/create` page, Scaffolder renders the fields in `spec.parameters`. After the user confirms, the backend executes the steps in `spec.steps` sequentially.

`fetch:template` is typically the first step that creates the source code base:

```mermaid
sequenceDiagram
  actor Dev as Developer
  participant UI as Scaffolder UI
  participant Backend as Scaffolder Backend
  participant Fetch as fetch:template
  participant Workspace as Task Workspace
  participant Publish as Publish Action
  participant Catalog as Catalog

  Dev->>UI: Select Software Template
  UI->>UI: Render parameters form
  Dev->>UI: Enter name, description, owner, repo
  UI->>Backend: Create task with parameters
  Backend->>Fetch: Call action and pass values
  Fetch->>Fetch: Fetch skeleton and render
  Fetch->>Workspace: Write rendered files/directories
  Backend->>Publish: Publish workspace to SCM
  Publish-->>Backend: Repository URL and repo contents
  Backend->>Catalog: Register catalog-info.yaml
  Catalog-->>UI: Entity created and openable in Catalog
  UI-->>Dev: Display results and links
```

`fetch:template` performs three tasks:

- Reads the skeleton from a relative path or an absolute URL.
- Substitutes variables in file names, directory names, and file contents.
- Writes the output into the task workspace, or into a subdirectory specified by `targetPath`.

This action does not create a Git repository, push source code, or register an entity by itself. Those tasks are typically performed afterward by dedicated actions such as `publish:github`, `publish:gitlab`, and `catalog:register`.

## 2. Distinguishing template.yaml and the Skeleton Directory

A template typically has the following structure:

```text
node-service/
├── template.yaml
└── template/
    ├── catalog-info.yaml
    ├── package.json
    ├── README.md
    ├── tsconfig.json
    ├── src/
    │   └── index.ts
    └── .github/
        └── workflows/
            └── ci.yml
```

The two parts have different responsibilities:

| Part | Role |
| --- | --- |
| `template.yaml` | Declares Template metadata, `parameters` form, `steps` list, and `output` |
| `template/` | Contains files and directories to be copied and rendered to create a new project |

In `template.yaml`, the fetch step usually references the skeleton directory via a relative path:

```yaml
steps:
  - id: fetchBase
    name: Fetch skeleton
    action: fetch:template
    input:
      url: ./template
```

The path `./template` is resolved relative to the Software Template's source location. If the Template is read from a Git repository, the skeleton usually sits alongside `template.yaml` in the same repository. The action also supports absolute URLs pointing to source directories readable by Backstage's `UrlReader` and SCM integrations.

Do not place all application files inside `template.yaml`. Keeping the workflow definition in this file and placing source code in the skeleton directory makes it easier for teams to review, test, and reuse.

## 3. Declaring Parameters for the Form

`spec.parameters` is built on JSON Schema. Each parameter group can appear as a step in the wizard. Properties such as `required`, `type`, `default`, `enum`, `pattern`, `minLength`, and `maxLength` help validate data before running actions.

Example of declaring a service name:

```yaml
parameters:
  - title: Service Information
    required:
      - componentName
      - description
      - owner
    properties:
      componentName:
        title: Component name
        type: string
        description: Unique name used in the Catalog and repository
        minLength: 3
        maxLength: 40
        pattern: '^[a-z][a-z0-9-]*$'
      description:
        title: Description
        type: string
        minLength: 10
        maxLength: 160
      owner:
        title: Owning group
        type: string
        ui:field: OwnerPicker
        ui:options:
          catalogFilter:
            kind: Group
```

In this example:

- `componentName` is a required string with length limits, accepting only lowercase letters, digits, and hyphens; the first character must be a letter.
- `description` has length limits to reduce the risk of generating invalid metadata.
- `owner` uses the `OwnerPicker` field extension to select a Group from the Catalog instead of requiring users to manually type an entity reference.

The form can be split into multiple pages so users enter service information, select a repository, and configure options. Example of selecting a repository using `RepoUrlPicker`:

```yaml
  - title: Repository Location
    required:
      - repoUrl
    properties:
      repoUrl:
        title: GitHub repository
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - github.com
```

`allowedHosts` restricts the hosts allowed by the picker. You can use `allowedOwners` and `allowedRepos` to restrict specific namespaces or repositories. These constraints make the form easier to use and reduce the chance of publishing to the wrong destination.

### Common Data Types

| Type | Example Usage | How Passed to Skeleton |
| --- | --- | --- |
| `string` | Service name, description, owner | `values.componentName` |
| `boolean` | Enable Dockerfile, enable health endpoint | `values.enableHealth` |
| `number` | Replica count, port, timeout | `values.port` |
| `array` | Tag list, deployment environments | `values.environments` |
| `object` | Configuration with multiple related properties | `values.database` |

`default` values give users an initial selection; `enum` creates a list of choices; `uniqueItems` prevents duplicate items in an array. Use JSON Schema to validate inputs before the template runs rather than relying solely on placeholders in files.

## 4. Passing Parameters into fetch:template via values

This is the most important point when substituting parameters:

- In `template.yaml`, user-entered data is read via `parameters`.
- In skeleton files, data is read via `values`.
- `fetch:template` does not automatically pass all `parameters` into the skeleton. They must be mapped explicitly through the `values` input.

Example:

```yaml
steps:
  - id: fetchBase
    name: Fetch skeleton
    action: fetch:template
    input:
      url: ./template
      values:
        componentName: ${{ parameters.componentName }}
        description: ${{ parameters.description }}
        owner: ${{ parameters.owner }}
```

After the action receives the data, files in the skeleton can use `values.componentName`, `values.description`, and `values.owner`.

Do not use `parameters.componentName` in skeleton source files. The `parameters` variable belongs to the Template YAML evaluation context; `values` is the data received by the rendering action.

### Preserving Data Types

A standalone expression like `${{ parameters.enableHealth }}` preserves its original data type. If the user selects `false`, the action receives boolean `false`. If the expression is concatenated with other text, the result becomes a string.

```yaml
values:
  enableHealth: ${{ parameters.enableHealth }}
  environments: ${{ parameters.environments }}
  versionLabel: v${{ parameters.version }}
```

In this example:

- `enableHealth` preserves its boolean type.
- `environments` preserves its array type.
- `versionLabel` is a string because it is prefixed with `v`.

Do not put quotes around boolean or array expressions if the action needs to receive the exact type. For version numbers that must preserve formatting like `1.10`, pass them as strings from the schema; if processed via template blocks, numeric values may lose trailing zeros.

## 5. Substituting Variables in File Contents

Suppose the skeleton contains `catalog-info.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.componentName }}
  description: ${{ values.description | dump }}
  tags:
    - nodejs
    - scaffolder
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
```

When the user enters:

| Parameter | Value |
| --- | --- |
| `componentName` | `invoice-api` |
| `description` | `Internal invoice management API` |
| `owner` | `group:default/team-billing` |

The rendered file becomes:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: invoice-api
  description: "Internal invoice management API"
  tags:
    - nodejs
    - scaffolder
spec:
  type: service
  lifecycle: experimental
  owner: group:default/team-billing
```

The `dump` filter converts values into a safe representation for structured data like YAML/JSON. This is useful when values contain colons, quotes, or special characters. Do not interpolate arbitrary strings into YAML/JSON without checking escaping.

### Substituting in Source Code

A file `src/index.ts` can use variables similarly:

```ts
export const serviceMetadata = {
  name: '${{ values.componentName }}',
  owner: '${{ values.owner }}',
};

export function health() {
  return 'ok';
}
```

This example is safe because `componentName` is constrained by a pattern and `owner` is selected via `OwnerPicker`. If interpolating free-form strings into source code, serialize/escape appropriately for the target language and test with quotes, newlines, slashes, and Unicode.

### Substituting in README

```markdown
# ${{ values.componentName }}

${{ values.description }}

Owner: ${{ values.owner }}

## Development

Run the service locally with the documented development command.
```

Any file processed as a template can use Nunjitsu variables and blocks. Keep input variables minimal, name them consistently, and avoid repeating the same string literal in multiple places.

## 6. Substituting File Names and Directory Names

`fetch:template` also renders file/directory paths. Therefore, the skeleton can use the component name as part of the structure:

```text
template/
└── src/
    └── ${{ values.componentName }}/
        └── index.ts
```

With `componentName = invoice-api`, the resulting directory is named `invoice-api`. This technique is useful when a skeleton contains multiple packages or modules that need different names based on user choices.

Only put validated values into paths. Do not allow users to pass arbitrary paths such as `../../other-folder`. Use strict patterns, length limits, and fixed choices whenever possible. `targetPath` should also be declared statically in the Template rather than accepted verbatim from the form.

## 7. Using Conditions and Filters During Rendering

Nunjitsu supports syntax partially compatible with Nunjucks. In the skeleton, `if` blocks can be used to generate different content:

```text
{% if values.enableHealth %}
export function health() {
  return { status: 'ok' };
}
{% endif %}
```

Loops can be used to generate configuration from a list:

```yaml
environments:
{% for environment in values.environments %}
  - name: ${{ environment }}
{% endfor %}
```

Common expressions:

| Syntax | Purpose |
| --- | --- |
| `${{ values.name }}` | Retrieve a value |
| `{% if values.enabled %} ... {% endif %}` | Conditionally render content |
| `{% for item in values.items %} ... {% endfor %}` | Iterate over a list |
| `${{ values.name | lower }}` | Convert string to lowercase |
| `${{ values.owner | parseEntityRef | pick('name') }}` | Parse entity reference and extract name |
| `${{ values.repoUrl | projectSlug }}` | Extract project slug from repository URL |
| `${{ values.description | dump }}` | Serialize value in a safe format |

Nunjitsu only supports a subset of Nunjucks syntax and is designed for safe rendering. Do not assume all Nunjucks filters, loaders, `include`, `import`, or template inheritance features are available. When custom filters are needed, the Platform team can register templating extensions in the Scaffolder backend; templates must be tested against that exact environment.

### Step Conditions and File Conditions Are Two Different Places

In Template YAML, a step's `if` property can skip an entire action:

```yaml
steps:
  - id: fetchDocker
    name: Fetch optional Docker config
    if: ${{ parameters.includeDocker }}
    action: fetch:template
    input:
      url: ./docker-template
      targetPath: .
      values:
        componentName: ${{ parameters.componentName }}
```

In the skeleton, `{% if values.includeDocker %}` only controls the rendered content inside a file. Use step-level conditions when skipping an entire action or an optional skeleton source; use in-file blocks when only part of the content needs to change.

## 8. Handling Syntax Collisions with GitHub Actions

Some skeleton files have their own syntax that overlaps with Scaffolder syntax. For example, GitHub Actions uses `${{ github.sha }}`, `${{ secrets.GITHUB_TOKEN }}`, or `${{ matrix.node }}`. If `fetch:template` tries to render the workflow file as a template, these expressions can be misinterpreted as Scaffolder variables.

### Preserving Content with copyWithoutTemplating

```yaml
steps:
  - id: fetchBase
    action: fetch:template
    input:
      url: ./template
      values:
        componentName: ${{ parameters.componentName }}
      copyWithoutTemplating:
        - .github/workflows/*.yml
        - .github/workflows/*.yaml
```

Files matching the glob are copied without rendering their content, while their paths are still rendered. This is the right option when preserving GitHub Actions expressions.

### Rendering Only Files with a Selected Extension

The `templateFileExtension` input can restrict content rendering to a specific extension; setting it to `true` uses the default `.njk` extension. This approach is useful when you want to explicitly mark which files are templates. Verify output file names in a dry run to ensure the post-render structure matches expectations.

`copyWithoutTemplating` and `templateFileExtension` solve two different needs. Choose a consistent convention in the skeleton so maintainers know which files are rendered.

Do not use `copyWithoutRender` in new templates. This legacy option was replaced by `copyWithoutTemplating` and removed in Backstage 1.40.

## 9. Important Options of fetch:template

| Input | Purpose | When to Use |
| --- | --- | --- |
| `url` | Relative path or absolute URL to the skeleton directory | Required |
| `values` | Data passed to the template engine | When the skeleton needs parameter substitution |
| `targetPath` | Destination directory in workspace; defaults to workspace root | When placing skeleton into a subdirectory |
| `copyWithoutTemplating` | Glob of files/directories whose content should be preserved as-is | Files containing native syntax such as GitHub Actions |
| `templateFileExtension` | Restrict rendered files by extension | When the skeleton follows a dedicated template file convention |
| `replace` | Allow replacing existing files at target path instead of skipping duplicates | When multiple steps write to the same workspace and deliberate overwrite is needed |
| `trimBlocks` | Remove the first newline after a template block | When whitespace control is needed |
| `lstripBlocks` | Strip leading whitespace before a block | When conditional/loop blocks skew indentation |
| `cookiecutterCompat` | Enable compatibility with some legacy Cookiecutter templates | When migrating legacy templates |
| `token` | Optional token used to authenticate when reading source | When source requires credentials per configuration |

### targetPath and Workspace

By default, files are written to the task workspace root. If `targetPath: ./service` is set, results are placed in the `service` directory inside the workspace. Subsequent steps can share this workspace.

```yaml
steps:
  - id: fetchBase
    action: fetch:template
    input:
      url: ./template
      targetPath: ./generated
      values:
        componentName: ${{ parameters.componentName }}
```

When publishing, confirm that the publish action picks up the generated directory properly. Do not set `targetPath` arbitrarily if the publish step assumes files are at the root.

### replace and Multiple Fetch Steps

If two steps write to the same path, check for file conflicts. By default, existing files may be preserved rather than overwritten. Only enable `replace: true` when the intent is to replace the target file:

```yaml
- id: fetchOverrides
  action: fetch:template
  input:
    url: ./overrides
    targetPath: .
    replace: true
    values:
      componentName: ${{ parameters.componentName }}
```

Overwriting can erase content generated by an earlier step. Check step order, target paths, and duplicate files in a dry run.

## 10. End-to-End Example for a Node.js Service

The following example combines the form, skeleton fetch, GitHub publish, and Catalog registration. This is an illustrative Template; publish actions require the corresponding SCM module and integration credentials configured in Backstage.

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: node-service
  title: Node.js Service
  description: Create a Node.js service following Platform Engineering standards
  tags:
    - nodejs
    - service
spec:
  owner: group:default/platform-engineering
  type: service
  parameters:
    - title: Service Information
      required:
        - componentName
        - description
        - owner
      properties:
        componentName:
          title: Component name
          type: string
          minLength: 3
          maxLength: 40
          pattern: '^[a-z][a-z0-9-]*$'
        description:
          title: Description
          type: string
          minLength: 10
          maxLength: 160
        owner:
          title: Owner
          type: string
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              kind: Group
    - title: Repository
      required:
        - repoUrl
      properties:
        repoUrl:
          title: GitHub repository
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
  steps:
    - id: fetchBase
      name: Fetch Base
      action: fetch:template
      input:
        url: ./template
        values:
          componentName: ${{ parameters.componentName }}
          description: ${{ parameters.description }}
          owner: ${{ parameters.owner }}
        copyWithoutTemplating:
          - .github/workflows/*.yml
    - id: publish
      name: Publish to GitHub
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
        description: ${{ parameters.description }}
        defaultBranch: main
    - id: register
      name: Register in Catalog
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml
  output:
    links:
      - title: Repository
        url: ${{ steps['publish'].output.remoteUrl }}
      - title: Open in Catalog
        icon: catalog
        entityRef: ${{ steps['register'].output.entityRef }}
```

Inside `template/`, files needing substitution can use the mapped variables:

```text
template/
├── catalog-info.yaml
├── package.json
├── README.md
├── src/
│   └── index.ts
└── .github/
    └── workflows/
        └── ci.yml
```

Example `catalog-info.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.componentName }}
  description: ${{ values.description | dump }}
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
```

In a real-world application, repository annotations should be derived from parsed repository values or the output of the publish step. Do not infer a GitHub project slug from the component name if your organization's repository conventions allow owner or repository names to differ.

Example `package.json`:

```json
{
  "name": "${{ values.componentName }}",
  "version": "0.1.0",
  "private": true,
  "scripts": {
    "start": "node src/index.js",
    "test": "node --test"
  }
}
```

Example `.github/workflows/ci.yml` containing a GitHub Actions expression:

```yaml
name: CI
on:
  push:
    branches: [main]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Show commit
        run: echo "Commit ${{ github.sha }}"
```

Because the workflow file is matched by `copyWithoutTemplating`, the `${{ github.sha }}` expression is preserved for GitHub Actions. After fetching, the publish step creates the repository, and the register step uses the repository output to register `catalog-info.yaml` in the Catalog.

## 11. Protecting Input Data and Secrets

Form values can be controlled by users. When they are written into source code or configuration, treat them as untrusted data.

1. **Validate names and paths:** use `pattern`, `minLength`, `maxLength`, `enum`, or pickers; do not accept arbitrary paths for `url` and `targetPath`.
2. **Escape for the target format:** use proper serialization for YAML/JSON; do not concatenate arbitrary strings into structures containing quotes or control characters.
3. **Do not put secrets into values:** any value in `values` can be rendered into files and subsequently published to SCM.
4. **Use the secret context for credentials:** secret fields are declared via the Secret mechanism or secrets schema and passed to actions via `secrets.*`; do not put secrets into source files.
5. **Restrict skeleton sources:** fetch skeletons only from trusted, reviewed repositories/paths.
6. **Control SCM permissions:** grant least-privilege credentials for reading skeletons and publishing; when user-provided credentials are required, verify the corresponding Scaffolder configuration.
7. **Inspect output before publishing:** ensure no tokens, passwords, private keys, or internal data are rendered into files.

Example of a secret not passed through `values`:

```yaml
parameters:
  - title: Credential
    required:
      - apiToken
    properties:
      apiToken:
        title: API token
        type: string
        ui:field: Secret
steps:
  - id: callService
    action: example:configure
    input:
      token: ${{ secrets.apiToken }}
```

`example:configure` is an illustrative action registered by the organization; replace it with an actual backend action that is installed and tested.

Secrets should only be passed to the backend action that needs them. Do not place secrets into `catalog-info.yaml`, README, package manifests, or any file that will be published.

## 12. Testing Rendered Output

Templates must be tested before being offered to developers. Backstage includes a Template Editor to load a template directory, preview the form, run a dry run, and inspect the resulting files along with per-action logs. The default route is usually `/create/edit`.

Testing procedure:

1. Open the Template Editor and load the directory containing `template.yaml` and the skeleton.
2. Inspect the form pages, required fields, defaults, patterns, and pickers.
3. Run with a valid set of parameters.
4. Open the dry-run result and verify the file tree and rendered contents.
5. Verify file/directory names contain the expected values.
6. Verify workflow files preserve GitHub Actions expressions.
7. Run with boundary values: max-length name, description containing colons, quotes, Unicode, and boolean `false`.
8. Run with invalid data to confirm the schema blocks submission before creating a task.
9. Verify no unreplaced Scaffolder placeholders remain, except intentionally preserved syntax.
10. Only after rendering is verified should you test publishing and Catalog registration.

### Suggested Test Matrix

| ID | Input / Scenario | Expected Result |
| --- | --- | --- |
| FT-01 | Valid service name `invoice-api` | Name is substituted into files and paths |
| FT-02 | Name starting with a digit or containing spaces | Form validation rejects it |
| FT-03 | Description containing colons and quotes | Output YAML still parses cleanly |
| FT-04 | Owner selects an existing Group | `catalog-info.yaml` has the correct owner reference |
| FT-05 | Boolean is `false` | Conditional block does not render the enabled feature section |
| FT-06 | Array with multiple environments | Loop generates all items |
| FT-07 | GitHub workflow containing `${{ github.sha }}` | Expression is preserved intact |
| FT-08 | Two steps write to the same file | Result follows the chosen replace/skip rule |
| FT-09 | Skeleton has an empty or missing file | Dry run shows error or missing file to fix |
| FT-10 | Input contains path-traversal-like string | Schema rejects it or it cannot write outside workspace |
| FT-11 | Secret is entered | Secret does not appear in generated files or logs |
| FT-12 | Skeleton source is unreachable | Task reports fetch error and does not publish partial output |

## 13. Common Errors and How to Handle Them

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| File still contains `${{ values.name }}` | Corresponding key was not passed into `values` or variable name typo | Cross-check mapping between Template YAML and skeleton |
| Used `parameters.name` in skeleton and it was not replaced | Wrong context | Use `values.name` in fetched files |
| Rendered YAML file is invalid | String with quotes, colons, or newlines was not serialized | Use an appropriate filter such as `dump` and check YAML output |
| GitHub workflow has expression errors | `fetch:template` processed GitHub Actions syntax | Use `copyWithoutTemplating` or an extension convention |
| File/directory name not replaced | Path expression syntax wrong or path not in skeleton | Check actual path and dry-run output |
| Old file was not overwritten | File already exists at `targetPath` and `replace` is not enabled | Adjust step order or enable `replace` intentionally |
| Cannot read remote skeleton | Incorrect SCM integration, token, host, or read permission | Check `UrlReader` and SCM credentials |
| Form rejects value | JSON Schema `required`/`pattern`/`enum` mismatch | Check schema and actual data |
| Action reports missing `values` | Template did not map required parameters | Add the missing keys in `input.values` |
| Legacy Cookiecutter template renders incorrectly | Template uses Cookiecutter-compatible syntax or variables | Enable `cookiecutterCompat` only during migration and retest |

When debugging, inspect the form, action inputs, skeleton source, rendered content, and workspace in order. Do not start by patching already-published files if the error originates from the mapping or source skeleton.

## 14. Process for Developing and Maintaining Skeletons

An effective maintenance workflow can include:

1. Define the golden path: service type, language, repository structure, and mandatory tooling.
2. Separate customizable values from standard parts: name, owner, description, runtime options.
3. Declare schema and validation for all values users can enter.
4. Write the skeleton with consistent variables and a clear convention for rendered/preserved files.
5. Use the Template Editor to dry run with representative and boundary datasets.
6. Review generated files just like regular source code.
7. Publish to the template management repository and register the Template entity in the Catalog.
8. Monitor task failures, runtimes, quality of generated repositories, and developer feedback.
9. Version changes that affect newly generated repositories.
10. Update templates using the same Platform Engineering review, testing, and release workflow.

A skeleton is a code-generation contract between the Platform team and development teams. If renaming variables or restructuring files, assess the impact on all Template YAMLs using that skeleton.

## 15. Hands-On Exercise

**Context:** The Platform Engineering team wants to provide a Template to create a Node.js service. Developers enter the service name, description, owner, and target repository. Scaffolder must generate the source code, Catalog descriptor, and README from the inputs.

**Requirements:**

1. Create a Template directory with `template.yaml` and a `template/` directory containing `catalog-info.yaml`, `package.json`, `README.md`, source code, and a CI workflow.
2. Declare JSON Schema for `componentName`, `description`, `owner`, and `repoUrl`.
3. Add validation for the service name using a `pattern` and length limits.
4. Use `OwnerPicker` and `RepoUrlPicker` for the appropriate fields.
5. Write a `fetch:template` step with `url: ./template` and map all needed data via `values`.
6. Substitute parameters inside `catalog-info.yaml`, `package.json`, and `README.md`.
7. Add at least one example of rendering a directory name using `values.componentName`.
8. Protect the GitHub Actions workflow using `copyWithoutTemplating`.
9. Run a Template Editor dry run and verify the file tree, contents, YAML/JSON validity, and placeholders.
10. Add publish and catalog register steps; verify repository and entity output links.

**Completion Criteria:** The form validates input; the skeleton is fetched properly; parameter values are passed via `values`; file and directory names are rendered; GitHub Actions syntax is preserved; no secrets are written into source files; output can be published and registered in the Catalog.

## 16. Self-Check Questions

1. What tasks does `fetch:template` perform and what does it not perform?
2. Why does Template YAML use `parameters.*` while skeleton files use `values.*`?
3. Which input passes parameters from the form into the skeleton?
4. Does a standalone expression preserve boolean or array types?
5. How does `targetPath` affect file placement in the workspace?
6. When should `copyWithoutTemplating` be used?
7. Why can GitHub Actions expressions be mistakenly processed by Scaffolder?
8. Why must secrets not be placed into `values`?
9. How does `replace` affect multiple steps writing to the same workspace?
10. What does the Template Editor dry run help verify before publishing?

**Hints:** The fetch action retrieves the skeleton, renders paths/contents, and writes to the workspace; it does not publish or register; `parameters` belongs to Template YAML while `values` belongs to the skeleton; `values` is the bridge; standalone expressions preserve type; `targetPath` is the destination directory; `copyWithoutTemplating` preserves content; GitHub Actions uses the same delimiter; `values` can be written out to the repository; `replace` allows overwriting target files; dry run displays the file tree and action logs.

## References

- [Backstage – Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/) — parameters, steps, values, output, and templating syntax.
- [Backstage – Adding your own Templates](https://backstage.io/docs/next/features/software-templates/adding-templates/) — Template entity structure, `template.yaml`, and skeleton directory.
- [Backstage – Built-in Actions](https://backstage.io/docs/features/software-templates/builtin-actions/) — fetch, publish, and register actions.
- [Backstage – fetch:template API](https://backstage.io/api/next/functions/_backstage_plugin-scaffolder-backend.index.createFetchTemplateAction.html) — `url`, `values`, `targetPath`, `copyWithoutTemplating`, `replace`, and render options.
- [Backstage – Templating Extensions](https://backstage.io/docs/features/software-templates/templating-extensions/) — built-in filters and globals, extending Nunjitsu.
- [Nunjitsu Compatibility](https://github.com/Rugvip/nunjitsu/blob/main/docs/compatibility.md) — supported syntax and Nunjucks compatibility limits.
- [Backstage – Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/) — SCM integrations, secrets, and Scaffolder configuration.
- [Backstage v1.40 Release Notes](https://backstage.io/docs/releases/v1.40.0/) — removal of `copyWithoutRender` option in favor of `copyWithoutTemplating`.

The examples in this lesson use current Template `v1beta3` syntax and the `fetch:template` action. Packages, actions, field extensions, and APIs may change across Backstage releases; check the documentation for your exact version before putting skeletons into production.
