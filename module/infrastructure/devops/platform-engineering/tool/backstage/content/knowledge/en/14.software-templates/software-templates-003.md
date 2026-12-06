# Structure of template.yaml by Supported API Version

## 1. Objectives and Context

Backstage Software Templates (Scaffolder) describe how to create a new piece of software following an organization's standard workflow. A template defines metadata for Catalog display, a form to collect inputs, a sequence of actions run on the backend, and output returned to the user. Actions typically fetch a skeleton, substitute variables, create a repository on an SCM, and register the new Component into the Software Catalog.

This lesson belongs to the **Software Templates** chapter of the `DEVOPS_BACKSTAGE` module. It focuses on the `template.yaml` descriptor structure and the API version supported by Scaffolder, so template authors know which fields are required, how input data is declared, and how execution steps connect together.

After this lesson, you will be able to:

1. Choose the correct `apiVersion` for Software Templates.
2. Distinguish a template descriptor from the generated Component's `catalog-info.yaml`.
3. Explain the roles of `metadata` and `spec`.
4. Declare `parameters` using JSON Schema and field extensions.
5. Describe `steps`, actions, inputs, conditions, and output data passed between steps.
6. Use the Scaffolder v1beta3 expression syntax properly.
7. Declare outputs, secrets, and access permissions for the appropriate steps.
8. Register, validate, and migrate legacy templates.

## 2. Choosing the Correct API Version

### 2.1. Supported API Version for Software Templates

For current Scaffolder, a Software Template descriptor uses:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
```

These two values identify the entity kind and schema version that Scaffolder uses to parse the rest of the file. Keep both the `scaffolder.backstage.io` prefix and the `v1beta3` version intact.

Do not confuse this with a Component's `apiVersion` in `catalog-info.yaml`. A standard Component uses `backstage.io/v1alpha1`; that is a different entity kind with a different schema and purpose.

### 2.2. Why Do Legacy Examples Use backstage.io/v1beta2?

Older templates used:

```yaml
apiVersion: backstage.io/v1beta2
kind: Template
```

This format appeared in earlier Catalog documentation, so it may still show up in old repositories or articles. Scaffolder has removed support for `backstage.io/v1beta2` templates; templates must be migrated to `scaffolder.backstage.io/v1beta3`. Changing the version string alone is not sufficient if the body still uses legacy syntax and structure.

| Aspect | Legacy Template | Current Scaffolder Template |
| --- | --- | --- |
| API version | `backstage.io/v1beta2` | `scaffolder.backstage.io/v1beta3` |
| Kind | `Template` | `Template` |
| Expressions in descriptor | Legacy Handlebars syntax such as `{{ parameters.name }}` | Expressions `${{ parameters.name }}` |
| Template files/skeleton | Dependent on legacy handling | `fetch:template` uses Nunjucks, e.g., `{{ values.name }}` in skeleton files |
| Status | Historical format, support removed in Scaffolder | Format used by current Scaffolder docs and schema |

Note: `{{ values.name }}` in skeleton files is Nunjucks syntax for rendering generated file contents. It differs from `${{ parameters.name }}` expressions used in the descriptor to pass data from the form to actions.

### 2.3. Do Not Choose Version Based Solely on Catalog Documentation

Some legacy Descriptor Format pages still describe `Template` with `backstage.io/v1beta2`. When authoring or upgrading Software Templates, rely on the Software Templates/Scaffolder documentation and the `Template.v1beta3` schema as your reference. The Catalog still stores a Template as an entity, but Scaffolder defines the API version and template structure it processes.

## 3. Overall Structure of template.yaml

A v1beta3 descriptor looks like this:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: nodejs-service
  title: Node.js Service
  description: Create a Node.js service following platform standards
  tags:
    - nodejs
    - service
spec:
  owner: group:platform
  type: service
  parameters:
    - title: Service information
      type: object
      required:
        - name
      properties:
        name:
          title: Service name
          type: string
  steps:
    - id: fetchBase
      name: Generate initial source code
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
  output:
    text:
      - title: Complete
        content: Service ${{ parameters.name }} has been created.
```

This structure has four parts:

- `apiVersion` and `kind` identify the entity schema.
- `metadata` describes the template for display and search in the Catalog.
- `spec` declares the template type, form, actions, and outputs.
- `steps` is the sequence of jobs executed by the Scaffolder backend.

The v1beta3 schema requires `spec` on the entity; inside `spec`, the two required fields are `type` and `steps`. `metadata.name` is the entity identifier following general Catalog naming rules. `owner`, `parameters`, and `output` are optional per schema, though they are usually declared so the template has an accountable owner, an input form, and clear results.

## 4. Analyzing metadata and spec

### 4.1. apiVersion and kind

| Field | Value | Meaning |
| --- | --- | --- |
| `apiVersion` | `scaffolder.backstage.io/v1beta3` | Software Template schema |
| `kind` | `Template` | Marks the entity as a template used by Scaffolder |

Do not change `kind` to `Component`. A Template is the workflow definition for creating software; a Component is the software entity generated after the workflow succeeds and is registered in the Catalog.

### 4.2. metadata

`metadata` holds identification and display details:

| Field | Required | Purpose |
| --- | --- | --- |
| `name` | Yes, per entity metadata | Unique identifier within the namespace |
| `namespace` | No | Template namespace; defaults per Catalog rules |
| `title` | No, but recommended | Friendly name displayed on the Create page |
| `description` | No, but recommended | Explains what the template creates and when to use it |
| `tags` | No | Keywords for searching/filtering templates |
| `annotations` | No | Extra metadata per organizational conventions |

Example:

```yaml
metadata:
  name: java-spring-service
  title: Java Spring Boot Service
  description: Create a Spring Boot service with basic CI and TechDocs
  tags:
    - java
    - spring-boot
    - backend
```

`metadata.name` should remain stable, follow Catalog entity naming rules, and not depend on user input entered during template execution. `title` and `description` help developers pick the right golden path.

### 4.3. spec.type

`spec.type` is a required field describing the type of software the template produces, such as `service`, `website`, or `library`. This value should match the `spec.type` taxonomy of Components generated by the template so the Catalog and plugins can classify them consistently.

Example:

```yaml
spec:
  type: service
```

`spec.type` describes the output type of the template; it is not the `kind` of the Template entity.

### 4.4. spec.owner and spec.lifecycle

`spec.owner` is the entity reference of the User or Group responsible for developing and maintaining the template. The v1beta3 schema permits omitting it, but templates used in an organization should declare a real Catalog owner:

```yaml
spec:
  owner: group:platform-engineering
  lifecycle: production
```

`spec.lifecycle` describes the template's lifecycle stage, commonly using values such as `experimental`, `production`, or `deprecated`. This metadata helps users gauge golden path readiness; it does not replace file or Git repository versioning.

## 5. Declaring Forms with spec.parameters

### 5.1. parameters Uses JSON Schema

`spec.parameters` defines the data users enter in the Scaffolder UI. Each form step is a JSON Schema that can declare:

- `type` to specify the data type.
- `properties` to define fields.
- `required` to enforce mandatory fields.
- `default`, `enum`, `pattern`, `minLength`, and other JSON Schema constraints.
- `ui:*` keys to customize the UI.

A single-step form:

```yaml
parameters:
  - title: Service information
    description: Enter basic application details
    type: object
    required:
      - name
      - description
    properties:
      name:
        title: Service name
        type: string
        description: Unique name using kebab-case
        minLength: 3
        pattern: '^[a-z0-9]+(?:-[a-z0-9]+)*$'
        ui:autofocus: true
      description:
        title: Description
        type: string
        minLength: 10
```

The `parameters` array can hold multiple form steps. The UI renders steps sequentially, breaking long forms into sections such as service info, owner, repository, and deployment configuration.

### 5.2. Multiple Form Steps

```yaml
parameters:
  - title: Service information
    type: object
    required:
      - name
    properties:
      name:
        title: Service name
        type: string

  - title: Ownership
    type: object
    required:
      - owner
    properties:
      owner:
        title: Owning group
        type: string
        ui:field: OwnerPicker
        ui:options:
          catalogFilter:
            kind: Group

  - title: Repository
    type: object
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Target repository
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - github.com
```

Each array item is a JSON Schema for a form step. Entered fields are combined into the `parameters` object for actions to consume. The `when` field can be used on a form step for conditional display based on earlier answers; hidden fields are excluded from the final input data.

### 5.3. Common Field Extensions

| Field extension | Data type | Purpose |
| --- | --- | --- |
| `OwnerPicker` | string | Select a User or Group from the Catalog |
| `RepoUrlPicker` | string | Select host, owner/project, and repository |
| `RepoBranchPicker` | string | Select a branch from a repository; support depends on version and SCM provider |
| `EntityPicker` | string | Select an existing entity in the Catalog |
| `Secret` | string | Enter a secret value, masked in the UI |

Example owner selection:

```yaml
owner:
  title: Owner
  type: string
  ui:field: OwnerPicker
  ui:options:
    catalogFilter:
      kind: Group
```

Example repository selection:

```yaml
repoUrl:
  title: Repository
  type: string
  ui:field: RepoUrlPicker
  ui:options:
    allowedHosts:
      - github.com
      - gitlab.example.corp
```

Hosts in `allowedHosts` must correspond to SCM integrations configured in Backstage. A field extension only creates the input experience; it does not install credentials, grant repository write permissions, or configure backend integrations.

### 5.4. Protecting Sensitive Data in Forms

Do not ask users to enter a token and pass it as an ordinary parameter if proper secret handling can be used. The `Secret` field masks data on the review UI:

```yaml
parameters:
  - title: Credentials
    required:
      - username
      - password
    properties:
      username:
        title: Username
        type: string
      password:
        title: Password
        type: string
        ui:field: Secret
```

When using secrets in templates, reference `${{ secrets.password }}` in action inputs. Never write secret values into logs, outputs, skeleton files, or generated repositories.

## 6. Declaring the Execution Sequence with spec.steps

### 6.1. Each Step Invokes One Action

`spec.steps` is an array of actions executed sequentially by the Scaffolder backend. The v1beta3 schema requires each step to have an `action` field. Commonly used fields:

| Field | Role |
| --- | --- |
| `id` | Identifies the step so subsequent steps can reference its output |
| `name` | Display name shown during execution progress |
| `action` | ID of an action registered in the backend |
| `input` | Parameter object passed into the action |
| `if` | Condition to skip or run the step |
| `each` | Repeats the same action over an input array/object |
| `backstage:permissions` | Attaches permission tags to a step if used by Scaffolder policies |

Example:

```yaml
steps:
  - id: fetchBase
    name: Fetch skeleton
    action: fetch:template
    input:
      url: ./skeleton
      values:
        name: ${{ parameters.name }}

  - id: publish
    name: Create repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: ${{ parameters.description }}
```

`id` should be unique within the template and preferably written in camelCase for convenient dot-notation output references. If a step ID contains hyphens, use bracket notation, such as `steps['publish-repo'].output.remoteUrl`, to prevent the hyphen from being interpreted as subtraction in expressions.

### 6.2. Actions Must Exist in the Backend

`action` is the name of an action registered by the Scaffolder backend or an action module. Examples:

- `fetch:template`: fetches a skeleton and renders variables into files.
- `fetch:plain`: fetches file contents without rendering template variables.
- `publish:github`: publishes a repository to GitHub.
- `catalog:register`: registers a new entity into the Software Catalog.
- Custom action: action implemented and registered by the organization.

The action name in YAML must match the exact ID registered by the backend. A template can pass schema validation yet still fail at runtime if the action is not installed or registered.

### 6.3. Conditionals and Loops

`if` allows skipping a step when the expression evaluates to a falsy value:

```yaml
- id: publishDocs
  name: Publish documentation
  action: publish:github
  if: ${{ parameters.publishDocs }}
  input:
    repoUrl: ${{ parameters.docsRepoUrl }}
```

`each` runs a step multiple times over elements of an array/object:

```yaml
- id: createConfig
  name: Create configuration per environment
  action: fetch:template
  each: ${{ parameters.environments }}
  input:
    url: ./environment
    targetPath: ./config/${{ each.value }}
    values:
      environment: ${{ each.value }}
```

The current loop value can be referenced via `each.value`. When `each` is used, the step output is returned as an array across iterations.

If an earlier step fails, subsequent steps are skipped by default. `${{ failure() }}` can be used for cleanup steps on failure, or `${{ always() }}` for steps that must run regardless of prior outcomes; cleanup actions must be designed to handle cases where resources do not yet exist.

### 6.4. Expressions and Variable Scopes

In API v1beta3, use Nunjucks expressions formatted as `${{ ... }}` in the descriptor:

| Variable | Scope | Example |
| --- | --- | --- |
| `parameters` | User input data from the form | `${{ parameters.name }}` |
| `secrets` | Secrets passed into the task | `${{ secrets.token }}` |
| `steps` | Output of an executed step | `${{ steps['publish'].output.remoteUrl }}` |
| `each` | Loop value in a step with `each` | `${{ each.value }}` |

Expressions in `template.yaml` are evaluated by Scaffolder. When `fetch:template` renders files inside the skeleton directory, pass data via `input.values` and use Nunjucks syntax `{{ values.name }}` inside generated files.

Descriptor example:

```yaml
- id: fetchBase
  action: fetch:template
  input:
    url: ./skeleton
    values:
      name: ${{ parameters.name }}
      owner: ${{ parameters.owner }}
```

Example `skeleton/catalog-info.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: {{ values.name }}
spec:
  type: service
  lifecycle: production
  owner: {{ values.owner }}
```

`parameters.name` is form data in the template descriptor; `values.name` is the variable received by `fetch:template` and passed to the skeleton. If you forget to map it in `input.values`, the skeleton file will lack that data.

## 7. Declaring Output for Users

`spec.output` describes information shown after the task completes. Output commonly links to the newly created repository, registered entity, or follow-up instructions.

### 7.1. links

A link can point to an external URL or a Catalog entity:

```yaml
output:
  links:
    - title: Repository
      url: ${{ steps['publish'].output.remoteUrl }}
    - title: Open in Catalog
      icon: catalog
      entityRef: ${{ steps['register'].output.entityRef }}
```

Commonly used properties:

- `title`: display label for the link.
- `url`: external URL, usually a repository or dashboard.
- `entityRef`: entity reference in the Catalog.
- `icon`: icon name for illustration.
- `if`: optional condition to display the link only when the expression is true.

### 7.2. text

`output.text` lets you display Markdown content after the task runs:

```yaml
output:
  text:
    - title: Deployment details
      content: |
        **Service:** ${{ parameters.name }}

        Repository has been created and registered in the Software Catalog.
```

Step outputs can be used in both `links` and `text`. Only reference step IDs that exist and output fields actually returned by the action.

## 8. Secrets, Presentation, and Permission Tags

### 8.1. spec.secrets.schema

`spec.secrets.schema` defines a JSON Schema to validate secrets passed when creating a task, especially useful when tasks are triggered via API or CI/CD rather than the form UI:

```yaml
spec:
  secrets:
    schema:
      type: object
      required:
        - NPM_TOKEN
      properties:
        NPM_TOKEN:
          type: string
          description: Token used to publish packages
```

Actions can consume the secret via `${{ secrets.NPM_TOKEN }}`. Additionally, Backstage can configure shared secrets via `scaffolder.defaultEnvironment.secrets`; when using that mechanism, reference them under `${{ environment.secrets.NPM_TOKEN }}`. Secrets should only be used inside backend actions, never written to output files, task outputs, or logs.

### 8.2. spec.presentation and formDecorators

`spec.presentation` allows customizing certain button labels in the Scaffolder UI:

```yaml
spec:
  presentation:
    buttonLabels:
      backButtonText: Back
      reviewButtonText: Review
      createButtonText: Create service
```

`spec.formDecorators` lists registered decorators to run before form submission. Each decorator has an `id` and may include an `input` object. Only declare them when the application has installed and registered the corresponding decorator; schema acceptance of an ID does not mean the runtime knows how to execute it.

### 8.3. Permission Tags for Parameters and Steps

You can attach `backstage:permissions` to a parameter form step or an execution step:

```yaml
parameters:
  - title: Operations details
    properties:
      productionNamespace:
        title: Production namespace
        type: string
    backstage:permissions:
      tags:
        - production

steps:
  - id: deployProduction
    name: Deploy to production
    action: deploy:kubernetes
    backstage:permissions:
      tags:
        - production
    input:
      namespace: ${{ parameters.productionNamespace }}
```

Tags are metadata enabling Scaffolder Permission Policies to decide who may view parameters or execute steps. Adding tags alone does not enforce a security policy; the backend must enable the Permission Framework and define policies handling those permissions. Never use tags as a substitute for authorization checks inside custom actions or target systems.

## 9. Complete Example: Creating and Registering a Node.js Service

A real-world template typically accompanies a skeleton directory:

```text
nodejs-service/
├── template.yaml
└── skeleton/
    ├── package.json
    ├── src/
    │   └── index.ts
    └── catalog-info.yaml
```

Contents of `template.yaml`:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: nodejs-service
  title: Node.js Service
  description: Create a Node.js service following Platform Engineering standards
  tags:
    - nodejs
    - backend
    - recommended
spec:
  owner: group:platform-engineering
  type: service
  lifecycle: production

  parameters:
    - title: Service information
      description: Declare basic Component details
      type: object
      required:
        - name
        - description
        - owner
      properties:
        name:
          title: Service name
          type: string
          minLength: 3
          pattern: '^[a-z0-9]+(?:-[a-z0-9]+)*$'
        description:
          title: Description
          type: string
          minLength: 10
        owner:
          title: Owning group
          type: string
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              kind: Group

    - title: Repository
      type: object
      required:
        - repoUrl
      properties:
        repoUrl:
          title: Target repository
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com

  steps:
    - id: fetchBase
      name: Generate source code from skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          description: ${{ parameters.description }}
          owner: ${{ parameters.owner }}

    - id: publish
      name: Create GitHub repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
        description: ${{ parameters.description }}
        defaultBranch: main

    - id: register
      name: Register Component in Catalog
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps['publish'].output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml

  output:
    links:
      - title: Open repository
        url: ${{ steps['publish'].output.remoteUrl }}
      - title: Open Component in Catalog
        icon: catalog
        entityRef: ${{ steps['register'].output.entityRef }}
    text:
      - title: Complete
        content: |
          Created service **${{ parameters.name }}**.
          Owner: **${{ parameters.owner }}**
```

Example `skeleton/catalog-info.yaml` rendered by `fetch:template`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: {{ values.name }}
  description: {{ values.description }}
spec:
  type: service
  lifecycle: production
  owner: {{ values.owner }}
```

Execution flow of this example:

1. The user enters name, description, owner, and repository.
2. `fetch:template` fetches the `skeleton` directory, substitutes `values` variables, and populates the workspace.
3. `publish:github` creates the repository and returns outputs such as `remoteUrl` and `repoContentsUrl`.
4. `catalog:register` uses the repository contents URL to register `catalog-info.yaml`.
5. `spec.output` renders links to the repository and Component in the Catalog.

Publish actions require an SCM integration and appropriate backend credentials. `RepoUrlPicker.allowedHosts` must match supported hosts. If action names or inputs differ from the installed action/module, adjust them to match that action's schema.

## 10. Adding the Template to the Software Catalog

Creating `template.yaml` alone is not enough for the template to appear on the Create page. The Catalog must ingest that file as a `Template` entity.

### 10.1. Registering via catalog.locations

Example registering a template in a Git repository:

```yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/platform-templates/blob/main/nodejs-service/template.yaml
      rules:
        - allow: [Template]
```

Or registering a local file located inside the backend package:

```yaml
catalog:
  locations:
    - type: file
      target: template.yaml
      rules:
        - allow: [Template]
```

With `type: file`, paths are resolved relative to the running backend environment. When templates live in a separate repository, the URL location must be reachable from the backend and use a URL format supported by the integration.

### 10.2. Refreshing the Location After Changes

When adding or editing a template, the Catalog may still display the previously ingested version. Open the Catalog page, navigate to Locations, find the location containing the template file, and trigger a refresh. Once processing completes, open the Create page to confirm the new template or updated version appears.

Catalog Import or Discovery providers can manage template sources according to organizational workflows. Regardless of method, the Catalog must be able to read a Template entity with the right API version and the location rule must allow kind `Template`.

## 11. Migrating Legacy Templates to v1beta3

### 11.1. Updating API Version and Separating Forms from Actions

When upgrading legacy `backstage.io/v1beta2` templates:

1. Change `apiVersion` to `scaffolder.backstage.io/v1beta3`.
2. Keep `kind: Template` and verify `metadata.name`.
3. Move form schemas into `spec.parameters`.
4. Move executable actions into separate items in `spec.steps`.
5. Ensure each step has an `action` and inputs matching the corresponding action.
6. Update template expressions to v1beta3 syntax.
7. Verify the Catalog backend configures `ScaffolderEntitiesProcessor` if your Backstage version requires that processor to recognize v1beta3 Template entities.

In the new structure, `parameters` strictly defines the input form; `steps` holds backend actions. Do not leave action objects mixed inside the form parameters array as in legacy patterns.

### 11.2. Updating Expression Syntax

Expressions in v1beta3 descriptors use `${{ ... }}`:

| Purpose | Common Legacy Syntax | v1beta3 Syntax |
| --- | --- | --- |
| Read form value | `{{ parameters.name }}` | `${{ parameters.name }}` |
| Read step output | Legacy Handlebars syntax | `${{ steps['publish'].output.remoteUrl }}` |
| Use values in skeleton | Legacy Handlebars helpers | Pass via `input.values`, then use Nunjucks `{{ values.name }}` |

Scaffolder v1beta3 switched to Nunjucks for template expressions; legacy Handlebars helpers are not guaranteed to work. If an old template relies on custom helpers, replace them with supported Nunjucks filters/globals or implement appropriate templating extensions.

### 11.3. Keeping Output Entity API Version Separate

After upgrading the descriptor, `skeleton/catalog-info.yaml` still describes the generated Component. Example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: my-service
spec:
  type: service
  lifecycle: production
  owner: group:platform-engineering
```

Do not change `catalog-info.yaml` to `scaffolder.backstage.io/v1beta3`. The Template's API version and the Component's API version are two separate contracts.

## 12. Validation and Troubleshooting

### 12.1. Pre-Registration Checklist

- [ ] `apiVersion` is `scaffolder.backstage.io/v1beta3`.
- [ ] `kind` is `Template`.
- [ ] `metadata.name` is valid and unique within its namespace.
- [ ] `spec.type` has a value.
- [ ] `spec.steps` exists and every step has an `action`.
- [ ] All action IDs are registered in the backend.
- [ ] Each `input` matches the action's schema.
- [ ] Fields listed in `required` are declared in `properties`.
- [ ] Expressions reference valid `parameters`, `secrets`, and step outputs.
- [ ] `fetch:template` passes all needed variables via `input.values` to the skeleton.
- [ ] Hosts in `RepoUrlPicker` have matching SCM integrations.
- [ ] Outputs only reference real step IDs and output fields.
- [ ] Secrets are never written to logs, outputs, or published files.
- [ ] Catalog location allows `Template`.

### 12.2. Schema Validation and Test Runs

The official Scaffolder v1beta3 schema defines `apiVersion`, `kind`, `spec` fields, and `steps` structure. You can use this JSON Schema in YAML-aware editors to catch structural issues early:

- [Backstage Template.v1beta3.schema.json](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-common/src/Template.v1beta3.schema.json)

Once the schema is valid:

1. Register the template in the Catalog.
2. Refresh the Location and confirm the Template entity was ingested.
3. Open `/create` and select the template.
4. Fill out the form with valid data and inspect the review screen.
5. Run the task, monitor logs per step, and inspect outputs.
6. Verify the repository, `catalog-info.yaml`, and final Component entity.

Schema validation does not prove actions are installed, credentials have permissions, or SCM hosts are reachable. Test in an environment with matching backend configurations.

### 12.3. Common Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Template does not appear on Create page | Catalog has not ingested or refreshed the location | Check Location and trigger refresh |
| Catalog reports unsupported API version | Descriptor still uses `backstage.io/v1beta2` or wrong prefix | Migrate to `scaffolder.backstage.io/v1beta3` |
| Template entity exists but task fails to run | Missing `spec.steps` or unregistered action ID | Check action and Scaffolder backend config |
| Form does not show fields | Invalid JSON Schema structure or missing `properties` | Validate `parameters` against JSON Schema |
| Cannot pick owner | `OwnerPicker` finds no matching Users/Groups | Check Catalog entities and `catalogFilter` |
| `RepoUrlPicker` has no hosts | Host missing from `allowedHosts` or SCM integration | Align field config and backend integration |
| Action does not receive form value | Wrong field name or wrong context reference | Use `${{ parameters.fieldName }}` and check `input` |
| Skeleton files retain placeholders | Not using `fetch:template` or missing `input.values` mapping | Pass variables and use `{{ values.name }}` in skeleton |
| Cannot read step output | Wrong step ID or action does not emit that field | Check step ID and actual action output |
| Repository publish rejected | Missing token, scope, or SCM permissions | Check integration and credential permissions |
| Component not registered | Wrong `repoContentsUrl` or `catalogInfoPath` | Check publish action output and descriptor path |

## 13. Practical Exercise

Build a template that creates a backend service for the organization:

1. Declare API version v1beta3 and template metadata.
2. Design two form steps: service information and repository.
3. Use `OwnerPicker` to select an owning Group.
4. Use `RepoUrlPicker` to restrict SCM hosts.
5. Create a skeleton containing `package.json`, source code, and `catalog-info.yaml`.
6. Use `fetch:template` to render the skeleton.
7. Use a publish action to create the repository.
8. Use `catalog:register` to register the Component.
9. Add output links pointing to the repository and Catalog entity.
10. Register the template via a Catalog location and test it on the Create page.

**Completion criteria:** the descriptor properly uses `scaffolder.backstage.io/v1beta3`, the schema is valid, the form produces input data, steps execute in sequence, outputs link to the created resources, and the new Component appears in the Catalog.

## Official References

- [Backstage – Adding your own Templates](https://backstage.io/docs/features/software-templates/adding-templates/)
- [Backstage – Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Backstage – ui:options Examples](https://backstage.io/docs/features/software-templates/ui-options-examples/)
- [Backstage – Template v1beta3 JSON Schema](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-common/src/Template.v1beta3.schema.json)
- [Backstage – Migrating to v1beta3 templates](https://backstage.io/docs/features/software-templates/migrating-from-v1beta2-to-v1beta3/)
- [Backstage – Authorizing scaffolder tasks, parameters, steps, and actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/)
- [Backstage – Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/)
- [Backstage – Software Catalog Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
