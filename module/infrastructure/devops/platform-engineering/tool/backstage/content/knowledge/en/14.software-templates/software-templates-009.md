# Using Template Expressions and Filters in Scaffolder Syntax

## 1. Lesson Objectives

In the **DEVOPS_BACKSTAGE** module, Backstage integrates the **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** to create a self-service developer experience. Software Templates allow users to submit information through a form, after which Scaffolder runs actions to fetch a skeleton, substitute variables, create a repository, provision resources, and register a Component in the Catalog.

To pass data across forms, action steps, and generated files, Scaffolder provides template expression syntax and filters. Expressions read values, chain outputs between steps, and control when steps run. Filters transform data, such as parsing repository URLs or entity references.

This lesson focuses on:

- `${{ ... }}` syntax and data contexts within templates.
- Passing `parameters` to actions and skeleton files.
- Reading prior step outputs and using `if` and `each`.
- Distinguishing form visibility conditions from action execution conditions.
- Using built-in filters: `parseRepoUrl`, `parseEntityRef`, `pick`, and `projectSlug`.
- Registering custom filters and global functions in the Scaffolder backend.
- Preserving data types, handling secrets, and testing expressions.

## 2. How Do Scaffolder Templates Operate?

A template typically consists of three main sections:

1. **`spec.parameters`:** defines the form and user input data.
2. **`spec.steps`:** sequential list of actions; each action receives inputs built from parameters, prior step outputs, or other contexts.
3. **`spec.output`:** links and summary content displayed after the task completes.

~~~mermaid
flowchart TD
  Form["spec.parameters<br/>Form inputs"]
  Context["Template context<br/>parameters / secrets / values"]
  Steps["spec.steps<br/>Action sequence"]
  Fetch["fetch:template<br/>Render skeleton files"]
  Publish["publish action<br/>Create repository"]
  Register["catalog:register<br/>Register entity"]
  Output["spec.output<br/>Links and summary"]
  Form --> Context --> Steps
  Steps --> Fetch --> Publish --> Register --> Output
~~~

Template expressions form the data-wiring layer across these parts. For example, a user enters a service name in the form; Scaffolder uses `${{ parameters.name }}` to pass it to `fetch:template`; the action renders `catalog-info.yaml` with `${{ values.name }}`; after publishing, the next step reads the repository URL from `${{ steps.publish.output.remoteUrl }}`.

## 3. Syntax Foundation: Nunjitsu and Scaffolder Expressions

Scaffolder uses **Nunjitsu**, a secure templating engine supporting a curated subset of Nunjucks syntax. You can consult Nunjucks documentation to understand expression style, though you should not assume every Nunjucks feature works in Backstage.

Two common syntax forms:

| Syntax | Purpose | Example |
| --- | --- | --- |
| `${{ expression }}` | Evaluates an expression and injects the result into config/action input | `${{ parameters.name }}` |
| `{% ... %}` | Controls rendering of template file contents | `{% if values.enableDatabase %} ... {% endif %}` |

### 3.1. `${{ ... }}` Expressions

Expressions are commonly used in template YAML:

~~~yaml
steps:
  - id: fetchBase
    name: Fetch service skeleton
    action: fetch:template
    input:
      url: ./skeleton
      values:
        name: ${{ parameters.name }}
        owner: ${{ parameters.owner }}
~~~

In this example:

- `parameters.name` reads the user-entered form value.
- `parameters.owner` reads the owning team's entity reference.
- Results are passed into the `values` object of `fetch:template`.

Expressions can access nested properties:

~~~yaml
input:
  serviceName: ${{ parameters.service.name }}
  teamName: ${{ parameters.team.name }}
~~~

Reference only paths that actually exist in the context. Referring to an undeclared or empty field can return `undefined` or cause errors in downstream processing.

### 3.2. Expressions Inside Skeleton Files

The `fetch:template` action renders files in the skeleton directory. Values supplied via `input.values` become available under the `values` context:

~~~yaml
# skeleton/catalog-info.yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.name }}
  title: ${{ values.title }}
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
~~~

If the template fails to pass `title` into `values`, the rendered file may miss that value or receive unexpected output. Keep variable names aligned between `input.values` and skeleton files.

### 3.3. Common Data Contexts

| Context | Contained Data | Example |
| --- | --- | --- |
| `parameters` | Values entered by the user across form steps | `parameters.name` |
| `secrets` | Values marked as secrets | `secrets.registryToken` |
| `steps` | Outputs from executed steps | `steps.publish.output.remoteUrl` |
| `each` | Iteration value inside a step using `each` | `each.value` |
| `values` | Values passed to a file-rendering template action | `values.name` inside skeleton |

`values` is the context for files rendered by compatible actions, not a replacement for `parameters` throughout the template. Likewise, `steps` only holds data after the referenced step executes and emits outputs.

## 4. Passing Form Data to Actions

`spec.parameters` uses JSON Schema to define form data and presentation. Example:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: create-service
  title: Create a service
  description: Create a new service following Platform Engineering standards
spec:
  owner: group:default/platform-engineering
  type: service
  parameters:
    - title: Service details
      required:
        - name
        - owner
      properties:
        name:
          title: Service name
          type: string
          pattern: '^[a-z][a-z0-9-]*$'
          description: Service name using lowercase letters and hyphens
        owner:
          title: Owner
          type: string
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              kind: Group
        enableDatabase:
          title: Include a database
          type: boolean
          default: false
    - title: Repository
      required:
        - repoUrl
      properties:
        repoUrl:
          title: Repository location
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
            allowedOwners:
              - acme-services
  steps:
    - id: fetchBase
      name: Fetch skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          owner: ${{ parameters.owner }}
          enableDatabase: ${{ parameters.enableDatabase }}
~~~

The form has two input steps. Scaffolder merges values into the `parameters` context for actions to consume.

### Notes on Names and Data Types

- Parameter field keys are distinct from `title` display labels.
- Boolean fields must be passed as booleans if the action expects a boolean.
- Array/object fields should preserve their types when passed to actions.
- Use `required`, `pattern`, `enum`, `minLength`, or other validation to constrain inputs.
- `ui:field` and `ui:options` customize picker UX; they do not substitute for backend validation or permission checks.

## 5. Conditional Expressions and Flow Control

Scaffolder has two conditional constructs to distinguish:

- `when` in `spec.parameters` determines whether a form step is shown to the user.
- `if` in `spec.steps` determines whether an action executes.

### 5.1. `when` Condition for Forms

For example, the user selects a deployment target, and the form reveals matching settings:

~~~yaml
parameters:
  - title: Choose deployment target
    required:
      - deploymentTarget
    properties:
      deploymentTarget:
        type: string
        enum:
          - kubernetes
          - serverless
  - title: Kubernetes settings
    when: ${{ parameters.deploymentTarget === 'kubernetes' }}
    required:
      - namespace
    properties:
      namespace:
        type: string
        default: development
  - title: Serverless settings
    when: ${{ parameters.deploymentTarget === 'serverless' }}
    required:
      - region
    properties:
      region:
        type: string
        enum:
          - ap-southeast-1
          - ap-southeast-2
~~~

Only the form step matching the prior choice is shown. Values from hidden steps are removed from data passed to actions, though earlier entries may be preserved in UI state if the user goes back and switches choices.

Condition forms documented by Scaffolder include:

- Equality/inequality: `parameters.field === 'value'`, `parameters.field !== 'value'`.
- Truthiness checks: `${{ parameters.enabled }}`.
- Combined conditions: `${{ parameters.enabled and parameters.count > 1 }}`.
- Filtered membership checks: `${{ parameters.provider | lower in ["aws", "gcp"] }}`.
- Direct booleans: `when: true` or `when: false`.

Do not use custom templating filters or custom globals inside parameter step `when` conditions; those extensions are unavailable in the form condition context. Fields referenced in `when` should be validated in an earlier unconditional step so users cannot hide a step containing invalid data.

### 5.2. `if` Condition for Steps

`if` inside `spec.steps` skips an action when the expression evaluates to false:

~~~yaml
steps:
  - id: fetchDatabase
    name: Fetch database files
    if: ${{ parameters.enableDatabase }}
    action: fetch:template
    input:
      url: ./skeleton/database
      targetPath: ./database
      values:
        serviceName: ${{ parameters.name }}
~~~

The action runs only when `enableDatabase` is enabled. `if` conditions can also compare values:

~~~yaml
- id: deployProduction
  name: Prepare production deployment
  if: ${{ parameters.environment === 'production' }}
  action: debug:log
  input:
    message: Preparing production for ${{ parameters.name }}
~~~

Step conditions are not an authorization mechanism. If an action can create repositories, deploy, or alter infrastructure, the backend must still check permissions and validate inputs.

### 5.3. `each` for Repeating an Action

`each` runs the same step multiple times across an array or object:

~~~yaml
parameters:
  - title: Target environments
    required:
      - environments
    properties:
      environments:
        type: array
        uniqueItems: true
        items:
          type: string
          enum:
            - development
            - staging
            - production
steps:
  - id: prepareEnvironment
    name: Prepare environment
    action: debug:log
    each: ${{ parameters.environments }}
    input:
      message: Preparing ${{ each.value }} for ${{ parameters.name }}
~~~

On each iteration, `each.value` holds the current item. When items are objects, properties can be accessed directly:

~~~yaml
each:
  - name: development
    replicas: 1
  - name: production
    replicas: 3
input:
  environment: ${{ each.value.name }}
  replicas: ${{ each.value.replicas }}
~~~

When a step loops, its output is returned as an array containing the output of each execution. Ensure `each` input is genuinely an array/object and that the parameter schema constrains valid elements.

### 5.4. `always()` and `failure()`

Normally, when a step fails, subsequent steps are skipped. Two status functions allow running post-error steps:

| Function | Meaning |
| --- | --- |
| `always()` | Runs the step whether earlier steps succeeded or failed |
| `failure()` | Runs the step when a prior step failed |

Example logging an audit event after the task finishes:

~~~yaml
steps:
  - id: createRepository
    name: Create repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
  - id: auditResult
    name: Record task result
    action: debug:log
    if: ${{ always() }}
    input:
      message: Task finished for ${{ parameters.name }}
~~~

After an error, Scaffolder only attempts subsequent steps whose `if` uses status check functions such as `always()` or `failure()`. If using a cleanup action to delete partially created resources, identify strictly the resources owned by the current task and delete only when the operation is safely reversible.

## 6. Accessing Outputs from Previous Steps

Each action can emit outputs according to its own schema. Subsequent steps read outputs through the `steps` context:

~~~yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: Service ${{ parameters.name }}
  - id: register
    name: Register in Catalog
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
~~~

In this example:

- `publish` is the repository creation step.
- `steps.publish.output.repoContentsUrl` is the output returned by the publish action.
- The `register` step uses that URL to register the entity in the Catalog.

Outputs can be URLs, entity references, branches, commits, or other values. Always check the input/output schema of the action in use rather than guessing property names.

### Step and Action Names with Hyphens

Expressions may interpret hyphens inside dot-notation paths as subtraction. Therefore, name step IDs and custom action IDs in camelCase:

~~~yaml
- id: publishRepository
  action: publish:github
~~~

If a step ID contains hyphens, use bracket notation:

~~~yaml
remoteUrl: ${{ steps['publish-repository'].output.remoteUrl }}
~~~

Prefer stable, readable IDs without characters that complicate expression parsing.

## 7. Filters in Scaffolder

A filter accepts an input value and returns a transformed value. Syntax uses the pipe character:

~~~yaml
message: ${{ parameters.owner | parseEntityRef | pick('name') }}
~~~

Filters can be chained; the output of one filter becomes the input to the next.

### 7.1. `parseRepoUrl`

`parseRepoUrl` breaks a repository URL into parts such as host, owner, repo, and SCM-provider-specific fields.

Example:

~~~yaml
steps:
  - id: inspectRepository
    name: Inspect repository selection
    action: debug:log
    input:
      message: ${{ parameters.repoUrl | parseRepoUrl }}
~~~

Given an input like `github.com?repo=orders-api&owner=acme-services`, the filter returns a `RepoSpec` object for downstream steps. Detailed structure depends on the SCM integration and provider.

You can extract a property from the result using `pick`:

~~~yaml
input:
  repositoryOwner: ${{ parameters.repoUrl | parseRepoUrl | pick('owner') }}
  repositoryName: ${{ parameters.repoUrl | parseRepoUrl | pick('repo') }}
~~~

This filter fits cases where an action needs owner/repository separately or skeleton files need derived values. Input URLs should come from `RepoUrlPicker` or be validated against a host/owner allowlist.

### 7.2. `parseEntityRef`

`parseEntityRef` parses an entity reference into `kind`, `namespace`, and `name`.

~~~yaml
steps:
  - id: inspectOwner
    name: Inspect owner reference
    action: debug:log
    input:
      message: ${{ parameters.owner | parseEntityRef }}
~~~

If the user entered a shorthand reference missing kind or namespace, pass default context options:

~~~yaml
input:
  ownerName: ${{ parameters.owner | parseEntityRef({ defaultKind: 'group', defaultNamespace: 'default' }) | pick('name') }}
~~~

The result is an entity reference object. Use defaults consistent with your organization's Catalog conventions; do not assume every owner is a Group if the template permits Users.

### 7.3. `pick`

`pick` selects a specific property from an object:

~~~yaml
input:
  ownerName: ${{ parameters.owner | parseEntityRef | pick('name') }}
  ownerNamespace: ${{ parameters.owner | parseEntityRef | pick('namespace') }}
~~~

This filter is helpful when an action only needs a single property from an object or when injecting a single field into a skeleton file. If the object lacks the selected property, handle missing data rather than relying on implicit defaults.

### 7.4. `projectSlug`

`projectSlug` constructs a project slug from a repository URL, typically formatted as `owner/repo`:

~~~yaml
steps:
  - id: createProjectMetadata
    name: Create project metadata
    action: debug:log
    input:
      message: ${{ parameters.repoUrl | projectSlug }}
~~~

For example, `github.com?repo=orders-api&owner=acme-services` yields slug `acme-services/orders-api`. This slug can serve as metadata or pass into other integration actions.

### 7.5. Chaining Multiple Filters

Example extracting an owner's name from an entity reference:

~~~yaml
ownerName: ${{ parameters.owner | parseEntityRef({ defaultKind: 'group', defaultNamespace: 'default' }) | pick('name') }}
~~~

Example extracting a repository owner from a URL:

~~~yaml
repositoryOwner: ${{ parameters.repoUrl | parseRepoUrl | pick('owner') }}
~~~

Filters keep expressions concise and reusable. However, avoid cramming too many transformations onto one line where debugging becomes difficult. Consider splitting into step outputs or writing a clearly named custom filter.

## 8. Expression Data Types

The data type an action receives depends on how the expression is written:

- A standalone `${{ ... }}` expression preserves the resulting data type.
- Text combined with an expression typically produces a string.
- A `{% ... %}` block returns the type of its rendered output; when rendered as text, the result is a string.

Example:

~~~yaml
input:
  enabled: ${{ parameters.enableDatabase }}
  tags: ${{ parameters.tags }}
  versionLabel: v${{ parameters.version }}
~~~

If `enableDatabase` is a boolean, the action receives a boolean. `tags` can remain an array. `versionLabel` becomes a string due to the `v` prefix.

Do not mechanically wrap every expression in quotes. If an action expects a boolean, array, or object, pass a standalone expression to preserve its type. Conversely, when a string is required, make the conversion explicit.

### Number Formatting Issues

Render blocks can alter numeric formatting. For instance, a version `1.10` might get coerced into the number `1.1` if passed through a number-evaluating block. When values are version strings or codes with trailing zeros, keep them as strings and pass them via `${{ ... }}`.

## 9. Rendering Skeleton Files with `values` and Control Tags

The `fetch:template` action uses `input.values` to render files in the skeleton directory.

Template YAML:

~~~yaml
steps:
  - id: fetchBase
    name: Render service skeleton
    action: fetch:template
    input:
      url: ./skeleton
      values:
        name: ${{ parameters.name }}
        title: ${{ parameters.name }}
        owner: ${{ parameters.owner }}
        enableDatabase: ${{ parameters.enableDatabase }}
~~~

Skeleton file `catalog-info.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.name }}
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
{% if values.enableDatabase %}
  dependsOn:
    - resource:default/${{ values.name }}-db
{% endif %}
~~~

When `enableDatabase` is true, the `if` block renders the dependency section. When false, the block is omitted from the output file.

Other control blocks can be used if supported by Nunjitsu's subset. Before using loops or macros from Nunjucks documentation, check the Nunjitsu compatibility guide. For repeating actions, prefer Scaffolder's `each` since it makes iteration counts explicit in tasks.

### Distinguishing Scaffolder `if` from `{% if %}` in Skeletons

| Syntax | Where Used | Effect |
| --- | --- | --- |
| `if: ${{ parameters.enableDatabase }}` | `spec.steps[]` | Skips or runs an action |
| `{% if values.enableDatabase %}` | Rendered skeleton file | Includes or omits part of file content |
| `when: ${{ parameters.target === 'kubernetes' }}` | `spec.parameters[]` | Shows or hides a form step |

These three mechanisms operate at different stages. Never misuse `when` to decide action execution or step `if` to hide form fields.

## 10. Secrets in Expressions

Some templates need secrets such as registry tokens or system credentials. Backstage supports the `ui:field: Secret` field and the `secrets` context.

~~~yaml
parameters:
  - title: Registry authentication
    required:
      - registryToken
    properties:
      registryToken:
        title: Registry token
        type: string
        ui:field: Secret
steps:
  - id: publishPackage
    name: Publish package
    action: npm:publish
    input:
      token: ${{ secrets.registryToken }}
~~~

Secret values are not read via `parameters.registryToken`; you must use `secrets.registryToken`. Secret fields are masked on the review screen and are not exposed through REST parameters like normal inputs.

If tasks are created via API/CI instead of UI, declare `spec.secrets.schema` to validate required secrets:

~~~yaml
spec:
  secrets:
    schema:
      required:
        - NPM_TOKEN
      properties:
        NPM_TOKEN:
          type: string
  parameters:
    - title: Package details
      properties:
        packageName:
          type: string
  steps:
    - id: publish
      action: npm:publish
      input:
        packageName: ${{ parameters.packageName }}
        token: ${{ secrets.NPM_TOKEN }}
~~~

Secrets must still be handled carefully inside actions:

- Never log secrets or include them in outputs.
- Never inject secrets into files committed to a repository.
- Never pass secrets to steps that do not need them.
- Prefer credentials managed by backend/SCM integrations when users do not need to supply personal tokens.
- Use secret managers and rotation per organizational policy.

## 11. Creating Custom Filters and Global Functions

When built-in filters do not cover organizational conventions, you can extend Scaffolder's templating environment using a backend module.

Example custom filter normalizing a service name into a slug:

~~~ts
import { createBackendModule } from '@backstage/backend-plugin-api';
import { scaffolderTemplatingExtensionPoint } from '@backstage/plugin-scaffolder-node/alpha';

export const scaffolderTemplatingModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'company-templating',
  register(reg) {
    reg.registerInit({
      deps: {
        templating: scaffolderTemplatingExtensionPoint,
      },
      async init({ templating }) {
        templating.addTemplateFilters({
          toServiceSlug: (value: string) =>
            value
              .trim()
              .toLowerCase()
              .replace(/[^a-z0-9]+/g, '-')
              .replace(/^-|-$/g, ''),
        });
      },
    });
  },
});
~~~

Once the module is added to the backend, templates can use:

~~~yaml
steps:
  - id: logSlug
    name: Normalize service name
    action: debug:log
    input:
      message: ${{ parameters.displayName | toServiceSlug }}
~~~

Given `displayName` of `Payments API v2`, the filter returns `payments-api-v2`.

The example above illustrates Scaffolder's backend extension point API; imports from `@backstage/plugin-scaffolder-node/alpha` are alpha APIs and subject to change. Check your pinned packages and versions before deploying.

### Registering Filters with Descriptions and Schemas

To make filters self-describing and better documented, the alpha API provides `createTemplateFilter`:

~~~ts
import { createTemplateFilter } from '@backstage/plugin-scaffolder-node/alpha';

templating.addTemplateFilters([
  createTemplateFilter({
    id: 'toServiceSlug',
    description: 'Normalize a display name into a service slug',
    filter: (value: string) =>
      value
        .trim()
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, '-')
        .replace(/^-|-$/g, ''),
  }),
]);
~~~

Depending on the version, you can declare schemas and examples documenting input types, output types, and usage. Custom filters should be pure, deterministic, and side-effect-free; never use filters to call external APIs or replace a Scaffolder action.

### Global Functions and Global Values

If you need to compute a value that does not fit the filter model, you can register global functions or global values:

~~~ts
templating.addTemplateGlobals({
  currentTimestamp: () => new Date().toISOString(),
  organizationSlug: 'acme-services',
});
~~~

Template usage:

~~~yaml
input:
  createdAt: ${{ currentTimestamp() }}
  organization: ${{ organizationSlug }}
~~~

Global functions suit shared, simple values that do not depend on filter input. Never place secrets, personal data, or sensitive configuration in global values because templates can access and render those values.

### When Should You Write a Custom Filter?

- When standardizing slugs across an internal convention shared by many templates.
- When transforming entity references or SCM metadata under a consistent rule.
- When encapsulating a pure transformation to keep templates readable.

Do not write a custom filter if a built-in filter already solves the requirement. Do not use filters instead of actions when creating repositories, calling APIs, writing data, or performing side effects.

## 12. Common Errors

| Error | Cause | Resolution |
| --- | --- | --- |
| `parameters.name` has no value | Undeclared field, typo, or field inside a hidden form step | Check schema and `parameters` context |
| Skeleton files do not substitute variables | `input.values` omitted or action does not render those files | Check `fetch:template` and skeleton path |
| Boolean converted to string | Text concatenated with expression or rendered via unsuitable block | Pass a standalone expression to preserve type |
| `steps.publish.output.remoteUrl` is undefined | Publish step did not run, failed, or action lacks that output | Check step status and output schema |
| Hyphenated step ID breaks expression | Hyphen parsed as subtraction | Use camelCase or bracket notation |
| `parseRepoUrl` fails | URL does not match `RepoUrlPicker`/SCM integration format | Check host, owner, repo, and integration config |
| `parseEntityRef` returns unexpected result | Entity reference lacks kind/namespace or wrong default context | Pass appropriate `defaultKind`/`defaultNamespace` |
| Filter not recognized | Extension module not registered or wrong package/version import | Check backend module and extension point |
| `when` does not hide form step | Condition references unavailable field or invalid syntax | Check prior step data and expression |
| Step skipped after prior error | Step lacks status check function | Use `failure()` or `always()` when post-error execution is needed |
| Missing secret | Read via `parameters` instead of `secrets` or secret schema undeclared | Use right context and declare schema if needed |
| Output missing link | Earlier step did not emit property or output condition is false | Check action output and `spec.output` |

## 13. Testing and Debugging Expressions

Templates should be tested in a real Backstage instance or a test environment with the matching Scaffolder setup.

### 13.1. Using the Template Editor

The Template Editor in Scaffolder UI supports loading a template directory, previewing forms, testing edits, and running dry-runs with supporting actions. Use it to verify:

- Does the form display the right fields and validations?
- Does `when` show/hide form steps properly?
- Do `parameters` pass the right values to actions?
- Do filters return expected outputs?
- Do action outputs use exact property names?
- Are rendered skeleton files valid?

### 13.2. Using the Debug Action

In development environments, `debug:log` helps inspect evaluated values:

~~~yaml
steps:
  - id: inspectTemplateData
    name: Inspect template data
    action: debug:log
    input:
      message: ${{ parameters.repoUrl | parseRepoUrl }}
~~~

Never log `secrets` or sensitive data. If you need to verify a secret, check only for its presence or status without printing its value.

### 13.3. Inspecting Rendered Files

After `fetch:template` runs, verify generated file contents:

- Have all expressions been replaced with actual values?
- Do booleans/arrays/objects retain their expected types or formatting?
- Did conditional blocks leave YAML with missing keys or broken indentation?
- Are any unrendered expressions like `${{ values.xxx }}` left behind?
- Were any secrets or sensitive values written into files?

### 13.4. Positive and Negative Tests

| Scenario | Expected Result |
| --- | --- |
| Valid service name | Slug is passed into skeleton |
| Service name with invalid characters | Rejected by form validation |
| Database enabled | Database files/config are rendered |
| Database disabled | Database section is omitted |
| Valid GitHub repository selected | `parseRepoUrl` returns accurate host/owner/repo |
| Owner is a valid Group | `parseEntityRef` returns accurate reference |
| Publish step succeeds | Register step receives repository contents URL |
| Publish step fails | Later steps skip unless guarded by a status check |
| Missing required secret | Task rejected before action uses secret |
| Repo URL outside allowlist | Rejected by picker or backend validation |

The Template Editor enables fast iteration, yet CI or integration tests are still required for custom actions, custom filters, and operations with side effects.

## 14. Practical Exercise

**Scenario:** The Platform team wants to build a template for creating a new service with these options:

- Service name, owner Group, and repository URL.
- Database toggle (on/off).
- Selection among `development`, `staging`, and `production` environments.
- Repository creation, source publishing, and Component registration in the Catalog.
- TechDocs skeleton and Catalog descriptor generation.

**Requirements:**

1. Define `spec.parameters` with an appropriate JSON Schema.
2. Use `${{ parameters.name }}`, `${{ parameters.owner }}`, and `${{ parameters.repoUrl }}` to pass data.
3. Use `parseRepoUrl` to extract host, owner, and repo.
4. Use `parseEntityRef` and `pick` to extract the owner Group's name.
5. Use `projectSlug` to generate a project slug.
6. Use `if` to fetch the database skeleton only when the user enables a database.
7. Use `each` to run a preparation step for each environment.
8. Consume the publish step's output in the `catalog:register` step.
9. Use `spec.output.links` to display the repository and Catalog entity after task completion.
10. Create a custom filter normalizing service names and test it in the Template Editor.

**Completion criteria:** the Template creates the repository and Component; variables pass using proper contexts; filters return expected values; conditions and loops execute correctly; skeleton files are valid; no secrets leak; and invalid inputs are caught before actions cause side effects.

## 15. Pre-Release Template Checklist

- [ ] `parameters` has proper schema, required fields, and validation.
- [ ] Variable names are consistent across form, step inputs, and skeleton values.
- [ ] `${{ ... }}` expressions reference valid contexts.
- [ ] Booleans, arrays, and objects retain their types when passed to actions.
- [ ] `when` is used only for form step visibility.
- [ ] `if` is used only for action execution conditions.
- [ ] `each` receives an array/object and uses `each.value` properly.
- [ ] Step outputs are read according to the action schema.
- [ ] Step IDs/custom action IDs use camelCase or proper bracket notation.
- [ ] Filters are used for appropriate transformations with valid inputs.
- [ ] Custom filters/globals are registered in the backend module matching your version.
- [ ] Secrets use the `secrets` context and are never logged or rendered into source.
- [ ] Rendered skeleton files have no unreplaced expressions left behind.
- [ ] Positive, negative, and dry-run tests exist.
- [ ] Actions with side effects are protected by permissions and backend validation.

## 16. Key Takeaways

Scaffolder uses **`${{ ... }}`** syntax to wire data across forms, actions, outputs, and skeletons. Core contexts include `parameters`, `secrets`, `steps`, `each`, and `values`. Use `when` to control forms, `if` to control steps, and `each` to repeat actions. Filters such as `parseRepoUrl`, `parseEntityRef`, `pick`, and `projectSlug` handle common data transformations; for custom conventions, register custom filters or globals in the Scaffolder backend. Always verify data types, output schemas, action permissions, and secret handling before putting templates into production.

## References

- [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Backstage — Templating Extensions](https://backstage.io/docs/features/software-templates/templating-extensions/)
- [Backstage — Input Examples](https://backstage.io/docs/features/software-templates/input-examples/)
- [Backstage — Built-in Actions](https://backstage.io/docs/features/software-templates/builtin-actions/)
- [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Nunjitsu — Compatibility guide](https://github.com/Rugvip/nunjitsu/blob/main/docs/compatibility.md)
- [Nunjucks — Templating Documentation](https://mozilla.github.io/nunjucks/templating.html)
