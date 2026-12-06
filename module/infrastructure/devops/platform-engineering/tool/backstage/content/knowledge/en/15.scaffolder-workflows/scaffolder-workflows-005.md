# Returning Repository Links, Entity Links, and Results to Users

## 1. Lesson Objectives

A Software Template completes when its actions produce the expected artifacts and users know where to go next. After creating a service, developers typically need to open the new repository, inspect the Component in the Software Catalog, view documentation, or retrieve information about the provisioned environment. If a workflow only reports success without returning these links and details, users have to search for the repository manually, query the Catalog on their own, or ask the platform team.

Scaffolder lets each action expose data via step outputs. Templates can consume those outputs in subsequent steps and aggregate them in the `spec.output` block. The Scaffolder UI displays links and content once the task finishes. For example, the `publish:github` action returns repository URLs; the `catalog:register` action returns the entity reference of the registered Component. Templates combine both outputs to build a completion page with links to the repository and Catalog.

This lesson belongs to the **Scaffolder Workflows** chapter of the **DEVOPS_BACKSTAGE** module. The module brings together the Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience; therefore, the result view must guide users from service creation to the created resources. After this lesson, you will be able to:

- Distinguish action outputs, step outputs, and final template outputs.
- Pass outputs between steps using `steps` expressions.
- Return repository links using URLs provided by publish actions.
- Return links to Catalog entities using `entityRef`.
- Display additional information using `output.text`.
- Use conditions to show links only when the corresponding result exists.
- Produce outputs from custom actions and verify output contracts.
- Handle workflow failures, missing outputs, or incomplete Catalog registration.
- Design a completion page that is user-friendly and safe for sensitive data.

## 2. Three Layers of Output in Scaffolder

### 2.1. Action Output

A Scaffolder action performs a specific job and can emit data for the workflow:

- `fetch:template` downloads a skeleton, renders variables, and writes results to the workspace.
- `publish:github` publishes the workspace to GitHub and returns repository URLs.
- `catalog:register` registers the descriptor in the Software Catalog and returns an entity reference.
- Custom actions can return dashboard URLs, deployment IDs, or details of created resources.

In a custom action, the backend calls `ctx.output(name, value)` to emit data. The action provides structured results to the workflow; the template decides what to display to users.

### 2.2. Step Output

Each step has an `id`. An action's output in a step can be read in later steps via `steps`.

Example:

```yaml
steps:
  - id: publish
    name: Create repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: register
    name: Register in Catalog
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps['publish'].output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
```

The `register` step uses the `repoContentsUrl` output from the `publish` step. The expression `${{ steps['publish'].output.repoContentsUrl }}` has three parts:

- `steps`: the collection of executed steps.
- `['publish']`: the step ID being referenced.
- `output.repoContentsUrl`: the value emitted by the action.

Use bracket notation when a step ID contains hyphens or characters that make dot notation harder to read. Using short, stable, camelCase IDs also makes expressions easier to maintain.

### 2.3. Template Output

The `spec.output` block aggregates the results users need to see after the workflow finishes. Two common output types are:

- `links`: a list of URL links or Catalog entity links.
- `text`: Markdown content explaining results or showing additional information.

Template outputs reference step outputs, but do not need to display every piece of data returned by actions. Only expose results useful to end users.

### 2.4. Data Flow

```mermaid
flowchart TD
    P["parameters<br/>name, owner, repoUrl"]
    F["fetch:template"]
    W["Workspace<br/>source code + catalog-info.yaml"]
    U["publish:github"]
    R["remoteUrl<br/>repoContentsUrl"]
    C["catalog:register"]
    E["entityRef<br/>catalogInfoUrl"]
    O["spec.output<br/>links + text"]
    UI["Scaffolder Results Page"]

    P --> F --> W --> U --> R --> C --> E
    R --> O
    E --> O
    O --> UI
```

Each action emits data for the next step or for the template output. The results page is where users receive the links aggregated by the workflow.

## 3. Returning Repository Links

### 3.1. Output from Publish Actions

Scaffolder publish actions typically provide the repository URL and the root URL of repository contents. For GitHub, workflows commonly use:

| Output | Purpose |
| --- | --- |
| `remoteUrl` | URL to open the repository in the Git provider UI |
| `repoContentsUrl` | URL to repository contents, suitable as input for the Catalog registration action |

Output names and structures depend on the installed action/provider. Check the action's schema and examples for your version, or open the `/create/actions` route of your Backstage instance to view registered actions.

Example:

```yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: ${{ parameters.description }}
      defaultBranch: main
```

Once the action succeeds, later steps can reference `steps['publish'].output.remoteUrl` and `steps['publish'].output.repoContentsUrl`.

### 3.2. Displaying Repository Links

In the template's `output` block:

```yaml
output:
  links:
    - title: Repository
      url: ${{ steps['publish'].output.remoteUrl }}
```

After the task succeeds, the results page displays a **Repository** link. Users can open the repository to view source code, branches, and commit history.

Use the URL returned by the action instead of manually assembling a URL from the organization and repository names. This avoids assumptions about hosts, URL formats, project paths, or providers in use.

### 3.3. Repository URL vs. Repository Contents URL

The two URLs serve two distinct purposes:

- `remoteUrl` is for users opening the repository page.
- `repoContentsUrl` is for actions needing to access repository contents, such as `catalog:register`.

Do not use `repoContentsUrl` as a user-facing repository link if that URL points to a contents/branch path. Similarly, do not pass `remoteUrl` to an input expecting a repository contents root URL if the action does not support that URL format.

### 3.4. Multiple SCM Providers

An organization might use GitHub, GitLab, Bitbucket, or Azure DevOps. Each publish action may return different outputs or URL representations. You should:

1. Pick the publish action matching the provider.
2. Verify the action is registered on the backend.
3. Inspect the input/output contract at `/create/actions` or in the action module documentation.
4. Use official outputs to construct links.
5. Verify actual URLs after a test run.

Do not assume every publish action returns the exact same output names. If a template supports multiple providers, use separate workflow branches or normalize outputs through a custom action.

## 4. Returning Entity Links in the Software Catalog

### 4.1. Registering the Descriptor After Publishing

A repository typically includes `catalog-info.yaml` describing the Component. After publishing the repository, the `catalog:register` action registers the descriptor's location with the Software Catalog.

Example:

```yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: register
    name: Register in Catalog
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps['publish'].output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
```

`repoContentsUrl` points to the repository root; `catalogInfoPath` specifies the relative path to the descriptor. If the file resides in a subdirectory, specify the appropriate path, such as `/service/catalog-info.yaml`.

`catalog:register` returns `entityRef` when it can identify the registered entity, along with `catalogInfoUrl`. An entity reference looks like:

```text
component:default/payments-api
```

This is a Catalog entity identifier, not an HTTP URL. The frontend uses the entity reference to build a link to the appropriate entity page.

### 4.2. Displaying the Open in Catalog Link

Use `entityRef` in the template output:

```yaml
output:
  links:
    - title: Open in Catalog
      icon: catalog
      entityRef: ${{ steps['register'].output.entityRef }}
```

When the task finishes, Scaffolder displays an **Open in Catalog** link. The `entityRef` property lets the frontend build the Catalog link based on current application routes and configuration.

Do not manually build Catalog URLs by concatenating entity names. Entities may live in different namespaces or the frontend may use custom route bindings; using `entityRef` keeps links anchored to the Catalog identifier.

### 4.3. Returning the Descriptor URL as Well

The Catalog registration action also provides `catalogInfoUrl`. You can expose a link to the descriptor so users can inspect the metadata file:

```yaml
output:
  links:
    - title: Repository
      url: ${{ steps['publish'].output.remoteUrl }}
    - title: Catalog descriptor
      url: ${{ steps['register'].output.catalogInfoUrl }}
    - title: Open in Catalog
      icon: catalog
      entityRef: ${{ steps['register'].output.entityRef }}
```

The descriptor URL is useful for platform engineers verifying `owner`, `System`, `lifecycle`, `tags`, or annotations in the source file. End users usually only need Repository and Open in Catalog; select the links suited to your actual workflow.

### 4.4. Catalog Registration Does Not Mean All Processing Is Complete

`catalog:register` adds the location/descriptor to the Catalog and can return an entity reference from processing results. The Catalog still needs to ingest and process metadata through its pipeline. If the entity does not appear immediately:

- Verify whether the register task step succeeded.
- Check `catalogInfoUrl` and the descriptor's contents.
- Check the returned entity reference.
- Inspect Catalog processing status and location/entity errors.
- Confirm that `owner`, `System`, and target references can resolve.

Do not display a message saying "Component is production-ready" merely because the location was registered. Only state the status actually verified by the workflow.

## 5. Displaying Additional Content with output.text

### 5.1. When Next-Step Guidance Is Needed

Not all results are URLs. Templates can return Markdown content to guide users on:

- The main branch created.
- Next steps to perform.
- Where to find pipelines or dashboards.
- Review/approval processes.
- Notes about generated configuration.

Example:

```yaml
output:
  text:
    - title: Next Steps
      content: |
        The service has been created.

        1. Open the repository to inspect the source code.
        2. Open the Component in the Catalog to confirm the owner.
        3. Create a pull request for your first change.
```

`content` supports Markdown. Use meaningful headings, lists, and links so users understand the outcome without reading task logs.

### 5.2. Combining Output Links and Text

A helpful completion page can provide both links and status explanations:

```yaml
output:
  links:
    - title: Repository
      url: ${{ steps['publish'].output.remoteUrl }}
    - title: Open in Catalog
      icon: catalog
      entityRef: ${{ steps['register'].output.entityRef }}
  text:
    - title: Service Created
      content: |
        Owner: ${{ parameters.owner }}

        Environment: ${{ parameters.environment }}

        Please inspect the repository and verify the Component metadata.
```

Display only non-sensitive information. Owner and environment can be helpful for confirmation; client secrets, tokens, credentials, private keys, and confidential configuration contents must not be included in `output.text`.

### 5.3. Conditionally Displaying Individual Outputs

Each item in `output.links` and `output.text` can use `if` to display only when a condition holds. For example, display a documentation link only if the user requested TechDocs creation:

```yaml
output:
  links:
    - title: Repository
      url: ${{ steps['publish'].output.remoteUrl }}

    - title: Open in Catalog
      icon: catalog
      entityRef: ${{ steps['register'].output.entityRef }}

    - title: Documentation
      url: ${{ steps['publishDocs'].output.docsUrl }}
      if: ${{ parameters.includeDocs }}
```

Conditions must match actual steps and the outputs actions produce. If a step is skipped, do not reference its output in an item that is always evaluated. Place `if` on the corresponding item to exclude it when the condition is unmet.

## 6. Sample Workflow: Creating a Repository and Registering a Component

### 6.1. Workflow Goal

The sample workflow performs three tasks:

1. Generate source code from a skeleton.
2. Publish source code to GitHub.
3. Register `catalog-info.yaml` in the Software Catalog.

Upon success, the user receives the repository link and a link to the Component.

### 6.2. Sample Template

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: create-service-with-results
  title: Create service and open results
  description: Create a repository, register the Component, and return links
spec:
  owner: group:default/platform
  type: service
  parameters:
    - title: Service Information
      required:
        - name
        - owner
        - repoUrl
      properties:
        name:
          title: Service name
          type: string
          pattern: '^[a-z][a-z0-9-]*$'
        owner:
          title: Owning group
          type: string
          ui:field: OwnerPicker
          ui:options:
            allowedKinds:
              - Group
        repoUrl:
          title: Repository
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
        description:
          title: Description
          type: string
          default: Service created from Backstage

  steps:
    - id: fetchBase
      name: Generate source code
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          owner: ${{ parameters.owner }}
          description: ${{ parameters.description }}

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
        repoContentsUrl: ${{ steps['publish'].output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml

  output:
    links:
      - title: Repository
        url: ${{ steps['publish'].output.remoteUrl }}
      - title: Open in Catalog
        icon: catalog
        entityRef: ${{ steps['register'].output.entityRef }}
    text:
      - title: Results
        content: |
          Created service: ${{ parameters.name }}

          Owner: ${{ parameters.owner }}

          Open the Component in the Catalog to verify metadata and relationships.
```

The template above assumes the skeleton has a `catalog-info.yaml` file rendered with corresponding `metadata.name` and `spec.owner`. It also assumes the backend has installed the GitHub action module, configured SCM integration, and holds permission to publish repositories.

### 6.3. Data in the Skeleton

Example `skeleton/catalog-info.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.name }}
  description: ${{ values.description }}
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
```

`fetch:template` renders values passed in `input.values` into skeleton files. Therefore, data used in the descriptor must come from collected and properly validated parameters. If the template creates a differently named file or places the descriptor in another directory, align `catalogInfoPath` in the register action accordingly.

### 6.4. Displayed Results

The results page after a successful workflow should provide:

| Result | What Can the User Do? |
| --- | --- |
| Repository | Open source code and view commits |
| Open in Catalog | Open the registered Component |
| Results | Confirm service name, owner, and next steps |

If the `publish` or `register` action fails, the task transitions to the error state and the user must check the step logs. Do not treat links in the template output as a substitute for task execution status.

## 7. Producing Outputs from Custom Actions

### 7.1. Actions Returning Structured Results

When an organization has an internal deployment action, the action can return a dashboard URL or deployment ID. Example:

```ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { z } from 'zod';

export const createDeploymentAction = () =>
  createTemplateAction({
    id: 'platform:deployService',
    description: 'Deploy a service and return deployment details',
    schema: {
      input: z => z.object({
        serviceName: z.string(),
        environment: z.enum(['staging', 'production']),
      }),
    },
    async handler(ctx) {
      const result = await deployService({
        name: ctx.input.serviceName,
        environment: ctx.input.environment,
      });

      ctx.output('deploymentId', result.id);
      ctx.output('dashboardUrl', result.dashboardUrl);
      ctx.output('status', result.status);
    },
  });
```

This is a simplified structural example; a real action must import the actual deployment function, verify credentials, handle errors, and enforce permission policies. Only call `ctx.output` after obtaining the required results.

### 7.2. Using Custom Action Outputs in a Template

After the action runs, subsequent steps or the template output can read the fields:

```yaml
steps:
  - id: deployService
    name: Deploy service
    action: platform:deployService
    input:
      serviceName: ${{ parameters.name }}
      environment: ${{ parameters.environment }}

output:
  links:
    - title: Deployment dashboard
      url: ${{ steps['deployService'].output.dashboardUrl }}
  text:
    - title: Deployment status
      content: |
        Deployment ID: ${{ steps['deployService'].output.deploymentId }}

        Status: ${{ steps['deployService'].output.status }}
```

Field names must match the exact names passed to `ctx.output`. If an action changes its output contract, templates referencing that action must also be updated.

### 7.3. Designing a Stable Output Contract

A custom action should have a concise, clear output contract with stable data types. Example:

| Output | Type | Meaning |
| --- | --- | --- |
| `deploymentId` | string | Deployment identifier |
| `dashboardUrl` | string | Dashboard URL |
| `status` | string | Confirmed status |
| `environment` | string | Target environment |

Avoid returning large objects or internal data that templates do not need. Outputs may be persisted with the task and shown to users; expose only publishable information.

## 8. Conditions, Optional Outputs, and Multi-Branch Workflows

### 8.1. Display a Link Only When the Step Ran

Some templates have optional steps:

```yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: publishDocs
    name: Publish documentation
    if: ${{ parameters.includeDocs }}
    action: publish:documentation
    input:
      sourcePath: ./docs
```

Template output can condition the documentation link on the same parameter:

```yaml
output:
  links:
    - title: Repository
      url: ${{ steps['publish'].output.remoteUrl }}

    - title: Documentation
      url: ${{ steps['publishDocs'].output.docsUrl }}
      if: ${{ parameters.includeDocs }}
```

If `includeDocs` is `false`, the documentation step does not run and the corresponding link is excluded from the output. When using multiple branches, verify that output conditions match step conditions.

### 8.2. Multiple SCM Providers

If a template supports multiple SCM providers, each branch can call the corresponding publish action. Final links can be normalized via a custom action or selected based on parameters. In complex workflows, using a custom action to normalize results is often easier to maintain than writing multi-branch expressions in `output`.

### 8.3. Do Not Assume Outputs Exist When a Step Fails

If the `publish` step fails, later steps cannot consume the publish result as if it existed. Similarly, if `register` does not return an entity reference, the template should not construct a speculative Catalog link. Design workflows with explicit dependencies and use conditions for genuinely optional outcomes.

## 9. Results, Task Logs, and Execution Errors

### 9.1. Success and Failure Are Distinct States

When all required steps finish, Scaffolder shows the success page and declared outputs. When a step errors, users can open task details, inspect the failed step, and read logs to find the root cause.

| Status | Information Users Need |
| --- | --- |
| Task succeeded | Repository, Catalog entity, documentation, and deployment result |
| Task running | Current step, progress, and cancel capability |
| Task failed | Failed step, logs, message, and remediation guidance |
| Task cancelled | Running step stopped if action supports abort; subsequent steps do not proceed |

Do not attempt to use `output.text` to mask an action failure. Let the task reflect the `failed` status and provide guidance based on sanitized logs.

### 9.2. Output Does Not Replace Task Details

Output is a user-facing summary. Task details provide operational data such as statuses, steps, events, and logs. Keep both:

- Outputs help users navigate to created resources.
- Task details help platform engineers investigate errors.
- The Task ID supports tracing a specific execution.

Do not dump entire logs into `output.text`. Logs can be large, hard to read, and contain data that should not be exposed.

### 9.3. Task Cancellation and Side Effects

When a user cancels a task, Scaffolder sends an abort signal. The current step stops only if the action supports cancellation; subsequent steps will not run. Actions creating repositories or cloud resources must handle abort signals and plan cleanup if an operation is left incomplete.

Do not assume cancelling a task automatically deletes repositories, databases, or cloud resources created in earlier steps. If rollback is needed, design dedicated cleanup actions or compensating procedures and display accurate statuses.

### 9.4. Helpful Error Messages

Actions should return errors clearly stating:

- Which stage failed.
- Which resource or provider was involved.
- An actionable cause.
- The next check to perform.

Never include access tokens, client secrets, private keys, or responses containing sensitive data in error messages or task logs.

## 10. Testing Outputs and Links

### 10.1. Verify the Action Contract First

Before writing template outputs:

1. Open `/create/actions` in your Backstage instance.
2. Locate the publish, register, or custom action you need.
3. Check the input schema, output fields, and examples.
4. Confirm the action module is installed and registered in the backend.
5. Test in a development environment.

Do not guess output field names from action names. Providers and versions may differ.

### 10.2. Output Test Matrix

| Case | What to Verify |
| --- | --- |
| Repository publish succeeded | `remoteUrl` opens the correct repository |
| Publish returned contents URL | `repoContentsUrl` works for register |
| Register succeeded | `entityRef` points to the right entity |
| Catalog descriptor in subdirectory | `catalogInfoPath` specifies the correct path |
| Entity in a custom namespace | Catalog link opens the correct namespace |
| Documentation not enabled | Documentation link does not appear |
| Custom action succeeded | All contract outputs have the expected types and values |
| Publish step failed | Task displays error; no fake repository link |
| Register step failed | Task log indicates error; no invalid entity link displayed |
| Task cancelled mid-workflow | Subsequent steps do not run; created side effects handled per design |
| Output text has config info | Contains no secrets or sensitive data |

### 10.3. Verifying Paths and Access Permissions

Open each link in an appropriate user session:

- Repository URLs may require access permissions on the Git provider.
- Catalog entities must be ingested by the Catalog and the user must have read permission.
- Deployment dashboards may require SSO or separate cloud permissions.
- TechDocs may not be ready yet if documentation build/publish runs asynchronously.

Backstage returning a link does not automatically grant the user access to the target system. Verify both the URL and authorization on the destination system.

## 11. Hands-On Exercise: Returning Service Results After Creation

### Context

The platform team provides a template to create `payments-api`. The workflow generates source code, publishes the repository, registers the Component in the Catalog, and deploys to staging. Upon completion, the user needs links to the repository, Component, and deployment dashboard.

### Execution Steps

1. Create the template `create-payments-service` with parameters `name`, `owner`, `repoUrl`, and `environment`.
2. Add a `fetchBase` step using `fetch:template` to render the skeleton and `catalog-info.yaml`.
3. Add a `publish` step using `publish:github`; check outputs `remoteUrl` and `repoContentsUrl`.
4. Add a `register` step using `catalog:register`, passing `repoContentsUrl` and `catalogInfoPath`.
5. Verify outputs `entityRef` and `catalogInfoUrl` from the register step.
6. Add a staging deployment action; the action returns `deploymentId`, `dashboardUrl`, and `status`.
7. Declare `spec.output.links` for Repository, Open in Catalog, and Deployment dashboard.
8. Declare `spec.output.text` to display the service name, owner, and next steps.
9. Add conditions if a link is optional; ensure output conditions match step conditions.
10. Run the template in a development environment and open each link.
11. Test failing `register` with an invalid descriptor; confirm task details contain logs and no broken Catalog link is shown.
12. Test cancelling the task while the deployment action is running; verify abort handling and side-effect handling per design.
13. Verify `output.text` and logs contain no secrets.
14. Document each action's output contract so the template remains maintainable when action modules change.

### Completion Criteria

- Publish action outputs are read accurately via `steps`.
- Repository link opens the correct Git provider page.
- Register action returns the entity reference for the right Component.
- Catalog link uses `entityRef`, not a manually concatenated URL.
- Deployment action returns a meaningful dashboard URL and status.
- `output.text` summarizes the outcome and next-step guidance.
- Optional outputs appear only when the corresponding step ran successfully.
- Task failure/cancellation is accurately reflected in task details.
- No secrets or internal logs are exposed on the results page.

### Self-Check Questions

1. How do action output, step output, and template output differ?
2. What are `remoteUrl` and `repoContentsUrl` typically used for?
3. Why should `repoContentsUrl` be passed into `catalog:register`?
4. How does `entityRef` differ from a Catalog URL?
5. What types of information is `output.text` suitable for?
6. How do you hide the documentation link when the doc-publishing step did not run?
7. Why should you check output contracts at `/create/actions`?
8. Does cancelling a task automatically roll back repositories or cloud resources?
9. Why should task logs and template outputs be designed separately?
10. Why does a valid link not imply the user has access permissions on the target system?

## 12. Principles for Returning Results to Users

- Use action outputs as the data source for subsequent steps and template outputs.
- Use `remoteUrl` for repository links and `repoContentsUrl` for Catalog registration when actions provide those fields.
- Use `entityRef` to construct links that open entities in the Catalog.
- Use `output.text` for concise guidance and summaries.
- Use `if` on output items for optional results.
- Verify output contracts on registered actions for your specific version.
- Display only results confirmed by actions.
- Use task details and logs to investigate errors; do not turn outputs into a log dump.
- Design actions to support cancellation and handle created side effects.
- Never expose secrets or assume a link grants authorization on the target system.

## References

- [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/): step outputs, `spec.output.links`, `spec.output.text`, and output conditions.
- [Backstage — Software Templates](https://backstage.io/docs/features/software-templates/): template execution flow, success/failure pages, task list, and Start Over.
- [Backstage — Built-in Actions](https://backstage.io/docs/features/software-templates/builtin-actions/): fetch, publish, and register actions and action modules.
- [Backstage — Catalog Register Action](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-backend/src/scaffolder/actions/builtin/catalog/register.ts): inputs and outputs of `catalog:register`.
- [Backstage — Adding Templates](https://backstage.io/docs/features/software-templates/adding-templates/): adding templates to the Catalog and refreshing locations.
