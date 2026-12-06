# Organizing Template Steps, Actions, Inputs, and Outputs

## 1. Structure of a Software Template

A Backstage Software Template defines how to create a unit of software through a repeatable workflow. A template typically consists of metadata so users can find and understand its purpose, a form to collect information, a list of steps to execute tasks, and outputs to display results after completion.

In the **DEVOPS_BACKSTAGE** module, Software Templates enable developers to self-provision services, websites, libraries, or data jobs according to organizational standards. A template can generate source code, populate owner metadata, publish a repository to GitHub/GitLab/Azure DevOps, register the Component in the Software Catalog, and return links to both the repository and the entity page. The structure of `steps`, `action`, `input`, and `output` forms the core orchestration layer of that workflow.

A template descriptor is typically `template.yaml` with `apiVersion: scaffolder.backstage.io/v1beta3` and `kind: Template`:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: node-service
  title: Node.js Service
  description: Create a Node.js service following Platform Team standards
spec:
  owner: group:default/platform-team
  type: service
  parameters: []
  steps: []
  output: {}
```

Fields in the example:

| Field | Role |
| --- | --- |
| `metadata` | Name, title, description, tags, and info helping users find the template |
| `spec.owner` | User/Group responsible for maintaining the template |
| `spec.type` | Type of Component created by the template, e.g., `service`, `website`, `library` |
| `spec.parameters` | JSON Schema defining the input form for the template runner |
| `spec.steps` | List of actions executed sequentially by the Scaffolder backend |
| `spec.output` | Links and content shown after the task finishes |

A Template is also an entity in the Software Catalog with `kind: Template`. Therefore, templates must be registered in the Catalog via an appropriate location/provider before appearing on the `/create` page.

## 2. Distinguishing Parameters, Step Inputs, and Outputs

These three concepts are interconnected yet serve distinct responsibilities:

| Concept | Where Declared? | Where Does Data Come From? | Purpose |
| --- | --- | --- | --- |
| **Parameters** | `spec.parameters` | Form filled/selected by the user | Collects data to create the Component or configure the workflow |
| **Step input** | `spec.steps[].input` | Parameters, prior step outputs, user context, secrets, or static values | Passes arguments to a specific action |
| **Step output** | Produced by an action at runtime | Action results emitted via `ctx.output` or built-in actions | Supplies data to subsequent steps and template outputs |
| **Template output** | `spec.output` | Expressions referencing parameters/step outputs | Displays summary links and content to the user |

Example data flow:

```mermaid
flowchart TD
    A[spec.parameters<br/>User form] --> B[Template expressions]
    B --> C[spec.steps[].input]
    C --> D[Action handler]
    D --> E[Step output]
    E --> F[Next step]
    E --> G[spec.output.links / text]
    G --> H[Scaffolder results page]
```

A common design mistake is treating `parameters` and `input` as the same structure. Parameters define what data users are allowed to provide; `input` is the input contract of an individual action. One parameter can be passed to multiple actions under different field names, while a single action can receive data from parameters, another step's output, or secrets.

## 3. `spec.parameters`: Defining the Input Form

`parameters` is a JSON Schema used by the Scaffolder frontend to generate forms and validate inputs before creating a task. It can be split into multiple form pages by declaring an array of objects, each having `title`, `required`, and `properties`.

Example:

```yaml
spec:
  parameters:
    - title: Service information
      required:
        - name
        - description
        - owner
      properties:
        name:
          title: Service name
          type: string
          pattern: '^[a-z0-9]+(-[a-z0-9]+)*$'
          description: Identifier used for the repository and Catalog
        description:
          title: Description
          type: string
          minLength: 10
        owner:
          title: Owning team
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
          title: Repository location
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
```

In this example, the frontend displays two form steps: service information and repository location. `OwnerPicker` selects a Group from the Catalog; `RepoUrlPicker` selects a host/owner/repository matching configured SCM integrations.

JSON Schema properties such as `type`, `required`, `default`, `enum`, `pattern`, `minLength`, and `maximum` validate data. `ui:field` and `ui:options` control custom field components and presentation. These UI settings do not replace backend validation or authorization.

### Splitting Forms by Information Group

Split parameters into pages that make sense to users, such as:

- Component details: name, description, owner, System, lifecycle.
- Runtime configuration: language, framework, database, deployment target.
- Repository: host, organization/project, repository name, and visibility.

Do not ask users for values the platform can safely infer, such as default domains or internal registries. Use defaults or place shared settings into `scaffolder.defaultEnvironment`.

## 4. `spec.steps`: List of Sequentially Executed Tasks

`steps` is an array of steps. The Scaffolder backend executes steps in declared order; each step invokes a registered action. Steps commonly have these fields:

| Field | Required? | Meaning |
| --- | --- | --- |
| `id` | Not required in every schema, but recommended | Stable identifier for referencing the step's output |
| `name` | Optional | Display label in the progress UI |
| `action` | Yes | ID of an action registered in the backend |
| `input` | Depends on action | Argument object passed to the action handler |
| `if` | Optional | Condition to run or skip the step |
| `each` | Optional | Repeat the same step per item in an array/object |

A common pipeline:

1. Fetch skeleton/template files into the workspace.
2. Substitute variables in file contents and file names.
3. Validate or generate required metadata.
4. Publish source code to the SCM.
5. Register `catalog-info.yaml` in the Catalog.
6. Return repository and entity links to the user.

Ordering is critical. For example, the Catalog registration step needs the repository URL produced by the publish step, so it must run after publish.

## 5. How Do `id`, `name`, and `action` Differ?

Example:

```yaml
steps:
  - id: fetchSkeleton
    name: Fetch service skeleton
    action: fetch:template
    input:
      url: ./skeleton
      values:
        name: ${{ parameters.name }}
```

- `id: fetchSkeleton` is the internal identifier of the step. Expressions in later steps use it to read outputs, e.g., `steps.fetchSkeleton.output.someValue`.
- `name: Fetch service skeleton` is the display label shown in the task runner UI to help users follow progress.
- `action: fetch:template` is the action ID registered in the backend. If the action does not exist, the task fails during execution.

A step `id` should be unique within the template and easy to read. For custom actions, use a namespaced ID following conventions such as `acme:repository:validateOwner` to avoid collisions with built-in actions.

**Naming note:** use `camelCase` for step `id` because output reference expressions typically use dot notation, e.g., `steps.publishRepo.output.remoteUrl`. If a step ID contains hyphens, use bracket notation like `steps['publish-repo'].output.remoteUrl`. For custom actions, use a clear namespace and verb following `provider:entity:verb`, such as `acme:repository:validateOwner`; prefer `camelCase` over `kebab-case` for the operation part. These two IDs differ: `id` identifies a step in the template, while `action` selects a handler registered in the backend.

## 6. `action`: Calling a Registered Operation

`action` specifies the execution logic of the step. Backstage Scaffolder provides built-in actions plus action modules for additional providers/extensions.

| Action | Typical Work |
| --- | --- |
| `fetch:template` | Downloads skeleton, substitutes variables, and writes contents to the workspace |
| `fetch:plain` | Downloads content without running templating |
| `catalog:register` | Registers an entity descriptor in the Software Catalog |
| `publish:github` | Publishes the workspace as a repository on GitHub |
| `publish:gitlab` | Publishes the workspace to GitLab |
| `publish:azure` | Publishes to Azure DevOps when the matching action module is installed |
| `publish:bitbucketCloud` / matching Bitbucket action | Publishes to Bitbucket per installed module and version |
| Custom action | Runs internal business logic such as validating owners, creating namespaces, or calling platform APIs |

Not every action is available in every backend. Provider-specific publish actions require installing and registering the corresponding action modules. You can inspect the actual list of actions available on your instance at `/create/actions`.

Example registering the GitHub action module in the new backend system:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend-module-github'));

backend.start();
```

The `publish:github` action works only if the backend has the module along with proper SCM integrations and credentials. Putting an action name in YAML does not automatically install or register it.

## 7. `input`: Passing Data into Actions

`input` is the object passed to the action handler. Valid fields depend on the schema declared by that action. For example, `fetch:template` accepts `url` and `values`; `publish:github` accepts `repoUrl`, description, or publish settings; `catalog:register` accepts the repository contents URL and descriptor path.

Example:

```yaml
steps:
  - id: fetchSkeleton
    name: Generate source code from skeleton
    action: fetch:template
    input:
      url: ./skeleton
      values:
        name: ${{ parameters.name }}
        description: ${{ parameters.description }}
        owner: ${{ parameters.owner }}

  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: ${{ parameters.description }}
      defaultBranch: main
```

`parameters.name` comes from the form. `values` is a specific input of `fetch:template` used to replace placeholders in the skeleton. `repoUrl` is an input of the publish action obtained from `RepoUrlPicker`.

Never assume different actions share identical input schemas. Passing an unsupported field or omitting a required field can cause the task to fail input validation. Consult action documentation or `/create/actions` on your instance before authoring templates.

## 8. `${{ }}` Expressions and Referenceable Contexts

Templates use `${{ ... }}` expressions to wire data across sections. Common contexts:

| Context | Example | Source |
| --- | --- | --- |
| `parameters` | `${{ parameters.name }}` | Form data entered by the user |
| `steps` | `${{ steps.publish.output.remoteUrl }}` | Output from an already executed step |
| `user` | `${{ user.entity.metadata.name }}` | Identity of the task runner, if a sign-in resolver and User entity are configured |
| `secrets` | `${{ secrets.USER_OAUTH_TOKEN }}` | Secret passed into the task via Scaffolder's secret mechanism |
| `each` | `${{ each.value }}` | Iteration value in a step using `each` |

Example reading the task creator to set the Git author:

```yaml
steps:
  - id: publish
    name: Publish source
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      gitAuthorName: ${{ user.entity.metadata.name }}
      gitAuthorEmail: ${{ user.entity.spec.profile.email }}
```

The `user.entity` context contains data only when Backstage sign-in and a resolver map the user to a User entity in the Catalog. If the app lacks this mapping, do not assume the expression will resolve to a value.

Template expressions are evaluated by Backstage's Nunjucks-compatible engine (Nunjitsu), so not every Nunjucks syntax construct is supported. Stick to documented expressions and check types/values in templates rather than writing complex logic inside YAML.

## 9. Passing Output from Earlier Steps to Later Steps

Actions can emit outputs for subsequent steps to consume. For instance, `publish:github` returns `remoteUrl` and `repoContentsUrl`; `catalog:register` takes `repoContentsUrl` to register the descriptor.

```yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: ${{ parameters.description }}

  - id: register
    name: Register Component
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
```

`steps.publish.output.repoContentsUrl` is output emitted by the step with ID `publish`. It is neither a field on `parameters` nor a URL manually constructed from `repoUrl`; it is supplied by the publish action once completed.

To reference outputs safely:

- The producer step must precede the consumer step.
- The ID must be accurate and unique.
- Output field names must match the action's actual schema/output.
- If the producer can be skipped via `if`, the consumer step needs a matching condition or must handle missing outputs.

If a step ID contains hyphens, use bracket notation such as `${{ steps['publish-repo'].output.remoteUrl }}`. Prefer camelCase IDs for readable expressions.

## 10. `spec.output`: Final Results Shown to Users

`spec.output` defines what users see after the task completes. Two common sections are `links` and `text`:

- `links`: list of links to repositories, Catalog entities, dashboards, or created resources.
- `text`: Markdown blocks guiding next steps or summarizing results.

Example:

```yaml
spec:
  output:
    links:
      - title: Repository
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Open in Catalog
        icon: catalog
        entityRef: ${{ steps.register.output.entityRef }}
    text:
      - title: Next steps
        content: |
          Service has been created.

          - Review the repository and default branch.
          - Complete the CI pipeline.
          - Read operational guidelines in TechDocs.
```

`links` can use `url` for external URLs or `entityRef` to navigate to Catalog entities. `title` is the label shown to users; `icon` can specify an appropriate icon. `text.content` supports Markdown.

You can attach `if` to individual output items to render a link or text block conditionally:

```yaml
output:
  links:
    - title: Repository
      url: ${{ steps.publish.output.remoteUrl }}
    - if: ${{ parameters.enableDashboard }}
      title: Service dashboard
      url: ${{ steps.createDashboard.output.dashboardUrl }}
```

Ensure the dashboard-creation step actually runs when `enableDashboard` is true and emits the output. If the step is skipped, the output link should likewise be omitted or have a valid fallback.

## 11. Complete Example: Create Service, Publish, and Register in Catalog

The example below combines parameters, steps, action inputs, step outputs, and template outputs. It illustrates a standard workflow for creating a Node.js service in a developer portal.

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: node-service
  title: Node.js Service
  description: Create a Node.js service and register it in the Backstage Catalog
  tags:
    - recommended
    - nodejs
spec:
  owner: group:default/platform-team
  type: service

  parameters:
    - title: Service information
      required:
        - name
        - description
        - owner
      properties:
        name:
          title: Service name
          type: string
          pattern: '^[a-z0-9]+(-[a-z0-9]+)*$'
        description:
          title: Description
          type: string
        owner:
          title: Owning team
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
          title: Repository location
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com

  steps:
    - id: fetchSkeleton
      name: Fetch Node.js skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          description: ${{ parameters.description }}
          owner: ${{ parameters.owner }}

    - id: publish
      name: Publish repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
        description: ${{ parameters.description }}
        defaultBranch: main

    - id: register
      name: Register Component
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml

  output:
    links:
      - title: Repository
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Open in Catalog
        icon: catalog
        entityRef: ${{ steps.register.output.entityRef }}
    text:
      - title: Complete
        content: |
          Service `${{ parameters.name }}` has been created and registered in the Catalog.

          Owner: `${{ parameters.owner }}`
```

For this template to work, the backend must have the Scaffolder plugin, GitHub publish action module, GitHub integration/credentials, and corresponding actions. The `./skeleton` folder must exist relative to the template source and include a `catalog-info.yaml` rendered with the passed values. `catalog:register` registers the entity from the newly published repository; it may take a moment for the Catalog to ingest and display the entity.

This example uses GitHub. If your organization uses GitLab, Bitbucket, or Azure DevOps, update the publish action, module, and picker host according to the configured provider.

## 12. `if` and `each`: Conditional and Repeated Steps

### `if` Condition

`if` runs a step when its expression evaluates to true. Without `if`, the step runs normally. For example, create a database only when the user enables the option:

```yaml
steps:
  - id: createDatabase
    name: Create database
    action: acme:database:create
    if: ${{ parameters.enableDatabase }}
    input:
      serviceName: ${{ parameters.name }}
```

Conditions are evaluated for truthiness/falsiness. Values like `false`, `undefined`, `null`, empty string, `0`, or an empty array evaluate to false. Use boolean parameters when the goal is toggling a step on or off.

### Repeating with `each`

`each` executes the same step once per element in an array or object. The current item can be accessed via `each.value`.

```yaml
parameters:
  - title: Environments
    required:
      - environments
    properties:
      environments:
        title: Environments
        type: array
        items:
          type: string
          enum:
            - development
            - staging

steps:
  - id: configureEnvironment
    name: Configure each environment
    each: ${{ parameters.environments }}
    action: acme:environment:configure
    input:
      serviceName: ${{ parameters.name }}
      environment: ${{ each.value }}
```

If `each` receives a list of objects, fields of the current item can be accessed directly:

```yaml
each:
  - name: development
    region: ap-southeast-1
  - name: staging
    region: ap-southeast-2
```

```yaml
input:
  environment: ${{ each.value.name }}
  region: ${{ each.value.region }}
```

Outputs from a repeated step are returned as an array of outputs per iteration. Output consumers must be designed to handle that array structure.

## 13. Custom Actions: Defining Organizational Inputs and Outputs

When built-in actions fall short of platform requirements, you can create custom Scaffolder actions. Actions are registered in the backend and declare schemas so Scaffolder knows valid inputs and outputs.

Example custom action validating a service code and returning a normalized name:

```ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';

export const createNormalizeServiceNameAction = () =>
  createTemplateAction({
    id: 'acme:service:normalizeName',
    description: 'Normalize a service name according to organizational conventions',
    schema: {
      input: {
        name: z => z.string({ min: 1 }),
      },
      output: {
        normalizedName: z => z.string(),
      },
    },
    async handler(ctx) {
      const normalizedName = ctx.input.name
        .trim()
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, '-')
        .replace(/^-|-$/g, '');

      if (!normalizedName) {
        throw new Error('Service name does not produce a valid value');
      }

      ctx.output('normalizedName', normalizedName);
    },
  });
```

This snippet illustrates Zod schemas under the current `createTemplateAction` API; in real files, import the exact types/helpers matching your pinned Backstage packages and version. `ctx.input` contains schema-validated data; `ctx.output(name, value)` emits output for subsequent steps to reference.

Template consuming that action:

```yaml
steps:
  - id: normalizeName
    name: Normalize name
    action: acme:service:normalizeName
    input:
      name: ${{ parameters.name }}

  - id: fetchSkeleton
    name: Fetch skeleton
    action: fetch:template
    input:
      url: ./skeleton
      values:
        name: ${{ steps.normalizeName.output.normalizedName }}
```

Custom actions should have unique IDs, clear descriptions, input/output schemas, understandable errors, and unit tests. Never allow an action to accept arbitrary paths and write files outside `ctx.workspacePath`; use helpers like `resolveSafeChildPath` during filesystem operations to prevent path traversal.

## 14. Error Handling, Cleanup, and Failure Conditions

By default, if a step fails, subsequent steps are skipped and the task is marked `failed`. That works well for standard pipelines, yet it can leave dangling resources if the template already created a repository, cloud resource, or namespace before a later step failed.

Backstage supports status-check functions in step conditions, such as `failure()` and `always()`:

```yaml
steps:
  - id: publish
    name: Create repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: deploy
    name: Deploy service
    action: acme:deploy:service
    input:
      serviceName: ${{ parameters.name }}

  - id: cleanup
    name: Clean up resources on task failure
    action: acme:environment:cleanup
    if: ${{ failure() }}
    input:
      serviceName: ${{ parameters.name }}

  - id: audit
    name: Record audit event
    action: acme:audit:record
    if: ${{ always() }}
    input:
      templateName: node-service
```

Cleanup actions must be idempotent and delete only resources created by the current task. Never use `always()` to execute dangerous write/delete actions without safeguards. If cleanup needs output from a failed or skipped step, handle missing values gracefully.

When a user cancels a task, Scaffolder sends an abort signal; the current step stops immediately only if the action supports cancellation. Custom actions calling long-running APIs should honor cancellation signals per your Backstage version's API to avoid creating resources after task cancellation.

## 15. Securing Inputs, Secrets, and Action Permissions

Templates can accept user inputs and perform privileged operations. Distinguish regular data from secrets:

- `parameters` are for user information safe to review in forms/tasks, such as service name, description, owner, or repository.
- `secrets` are for credentials supplied via Scaffolder's secret mechanism, hidden from ordinary parameter views.
- Backend integration credentials for background tasks should live in a secret manager with least privilege.

Example requesting an OAuth token from the user via `RepoUrlPicker`:

```yaml
parameters:
  - title: Repository
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Repository
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - github.com
          requestUserCredentials:
            secretsKey: USER_OAUTH_TOKEN
            additionalScopes:
              github:
                - workflow

steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      token: ${{ secrets.USER_OAUTH_TOKEN }}
```

This flow requires configuring an auth provider and `ScmAuthApi` to request user credentials. Enabling `scaffolder.requireScmUserCredentials` can require supported SCM mutation actions to use user-supplied tokens rather than relying solely on backend integration credentials. Check your deployed version's configuration and supported actions.

Beyond secret handling, enforce permissions across templates, parameters, steps, and actions. Backstage provides permission resources for Scaffolder; policies can restrict who may view templates, read parameters, or execute actions. Never rely solely on hiding templates in the frontend: enforce permissions on the backend.

Never log tokens or include them in `metadata`, template outputs, or links. Never pass secrets into `fetch:template` to be rendered into committed files. Credentials should only be used inside the actions that require them and never appear in generated repositories.

## 16. Organizing Templates for Readability and Maintainability

A good template reads like a clear workflow. Key principles:

1. **One step, one responsibility:** avoid cramming fetch, validate, publish, and register into one giant opaque custom action.
2. **Meaningful IDs:** `fetchSkeleton`, `publish`, `registerCatalog` are clearer than `step1`, `step2`.
3. **Action-oriented display names:** `Generate source code`, `Publish repository`, `Register Component` help users follow progress.
4. **Minimal inputs:** pass only fields an action needs; avoid repeating unnecessary data.
5. **Contracted outputs:** custom actions declare output schemas and document fields so templates can rely on them.
6. **Separate provider-specific steps:** if supporting multiple SCMs, use separate templates or clear conditional structures instead of one step with incompatible provider inputs.
7. **Avoid hardcoding sensitive environments:** manage default regions, registries, and namespaces through appropriate config/environments; never hardcode secrets in templates.
8. **Useful outputs:** return the repository, Catalog entity, and next-step guidance rather than dumping entire context/task objects.
9. **Clean up provisioned resources:** design scoped, idempotent rollback actions.
10. **Document actions:** provide descriptions, schemas, and examples so template authors understand inputs/outputs.

For large templates, `parameters.yaml` or `action.yaml` can be split into separate files and reused via `$yaml` placeholders from supported remote URLs. This feature has constraints around remote sources and `/create/edit` testing; use it only when shared definitions genuinely improve maintainability.

## 17. Testing and Debugging Templates

When a template misbehaves, inspect layer by layer:

| Layer | What to Verify | Error Indicators |
| --- | --- | --- |
| Template registration | Has the Template entity been ingested and refreshed by the Catalog? | Template missing from `/create` |
| Parameters | Are JSON Schema, `required`, pickers, and defaults valid? | Form fails to render or submit |
| Action registration | Is the action ID registered in the backend? | `Action not found` or action missing in `/create/actions` |
| Action input | Does input match the action schema? | Task fails during input validation |
| Expressions | Do `parameters`, `steps`, `secrets`, and `user` exist with exact names? | `undefined` values or expression error |
| Step order | Does consumer step run after producer step? | Output does not exist |
| Step output | Did action call `ctx.output` or return expected output? | `steps.id.output.field` is empty |
| Template output | Do links/text reference valid outputs? | Results page missing links or broken links |
| Credentials/permissions | Are tokens and SCM/cloud permissions sufficient? | `401`, `403`, or action denied |

Useful diagnostic tools:

- `/create/actions`: inspect backend-registered actions, schemas, and examples.
- `/create`: execute templates and monitor progress per step.
- Task details: inspect logs of failing steps and visible inputs/outputs.
- Catalog Locations: refresh the location containing the Template after descriptor edits.
- Config check and backend logs: verify action modules, integrations, and credentials are loaded.

Never log secrets or entire environments while debugging. You can safely log task IDs, step names, statuses, sanitized error codes, and non-sensitive context.

## 18. Testing Actions and Workflows

Custom actions should have unit tests covering valid inputs, invalid inputs, external API failures, outputs, and cancellation if supported. Complete templates should be exercised in a sandbox to validate the end-to-end step chain.

Illustrative unit test for name normalization logic:

```ts
function normalizeServiceName(value: string): string {
  const normalizedName = value
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');

  if (!normalizedName) {
    throw new Error('Service name does not produce a valid value');
  }

  return normalizedName;
}

describe('normalize service name', () => {
  it('converts the input to a lowercase kebab-case name', () => {
    const result = normalizeServiceName('Payments API');
    expect(result).toBe('payments-api');
  });

  it('rejects a value that normalizes to an empty name', () => {
    expect(() => normalizeServiceName('---')).toThrow();
  });
});
```

For templates, test at least these scenarios:

- User supplies complete parameters and the workflow finishes.
- Invalid parameters are rejected by form/schema validation.
- A step fails and subsequent steps are skipped by default.
- Conditional steps run when matched and are skipped otherwise.
- Output from publish passes accurately into register.
- Template output displays accurate repository and entity links.
- Permission policies reject unauthorized users.
- Expired tokens or missing scopes fail clearly without leaking secrets.

If actions create real resources, use a sandbox organization/project and clean up before rerunning tests.

## 19. Practical Exercise

Create a Software Template named `node-service` for the developer portal:

1. Declare metadata, owner, and `spec.type: service`.
2. Build a `parameters` form with `name`, `description`, `owner`, and `repoUrl`.
3. Use `OwnerPicker` to select a Group and `RepoUrlPicker` to pick the GitHub host/repository.
4. Create a `fetchSkeleton` step using `fetch:template` to render source code and `catalog-info.yaml`.
5. Create a `publish` step using `publish:github` to create the repository.
6. Create a `register` step using `catalog:register`, passing `repoContentsUrl` from `publish` output.
7. Declare `spec.output.links` for the repository and Catalog entity.
8. Add `spec.output.text` guiding the user on next steps.
9. If optional dashboard or namespace steps exist, make them conditional with `if`.
10. Build an experimental custom action with an input/output schema and consume its output in a later step.
11. Run the template in a sandbox and verify the repository, descriptor, and Catalog entity.
12. Intentionally break an input or action ID to observe the error, then fix and rerun.

Results tracking table:

| Item | Result to Verify | Notes |
| --- | --- | --- |
| Parameters | Form renders accurately; `required`/validation work | ... |
| Steps | Steps execute in the proper order | ... |
| Actions | All action IDs are registered | ... |
| Input mapping | Parameters pass properly into actions | ... |
| Step outputs | Publish output is consumed by register | ... |
| Template output | Repository and Catalog entity links work | ... |
| Error handling | Failure/conditional/cleanup behavior works | ... |
| Security | Secrets never appear in source/logs/outputs | ... |

## 20. Checklist and Completion Criteria

Before releasing a template to the developer portal, verify:

- [ ] Template has `apiVersion: scaffolder.backstage.io/v1beta3`, `kind: Template`, and clear metadata.
- [ ] `spec.owner` is the User/Group accountable for maintaining the template.
- [ ] `spec.parameters` gathers only data users need to provide, with proper schema/`required`/defaults.
- [ ] Form parameters are clearly distinguished from individual action inputs.
- [ ] `spec.steps` is split by responsibility and ordered according to dependencies.
- [ ] Each step has a unique ID, readable `name`, and backend-registered `action` ID.
- [ ] Inputs match action schemas with no extra or mistyped fields.
- [ ] Step outputs are emitted and referenced using exact step IDs and field names.
- [ ] Custom actions declare input/output schemas and call `ctx.output` for shared results.
- [ ] Custom step/action IDs prefer camelCase to avoid expression parsing issues.
- [ ] `if`/`each` are used carefully; consumers handle skipped steps.
- [ ] `spec.output.links` and `text` return useful results containing no secrets.
- [ ] SCM action modules, integration credentials, and permissions are properly configured.
- [ ] Failure/cleanup handling exists for steps creating external resources.
- [ ] Permission policies exist for templates, parameters, sensitive steps/actions, and backend enforcement.
- [ ] Template has been tested in a sandbox across happy path, failure path, and negative permission tests.
- [ ] Checked `/create/actions`, task logs, and Catalog entity after publish/register.

Learners complete the **Software Templates — Organizing Template Steps, Actions, Inputs, and Outputs** topic when they can read and author a v1beta3 `template.yaml`, design parameter forms, structure workflows into clear steps/actions, map inputs, consume prior step outputs, and render final results via `spec.output`. This is a core capability enabling **DEVOPS_BACKSTAGE** to deliver repeatable, observable, secure self-service workflows aligned with the Software Catalog.

## References

- [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Backstage — Adding Templates](https://backstage.io/docs/features/software-templates/adding-templates/)
- [Backstage — Built-in Actions](https://backstage.io/docs/features/software-templates/builtin-actions/)
- [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage — Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/)
- [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-tasks-parameters-steps-and-actions/)
