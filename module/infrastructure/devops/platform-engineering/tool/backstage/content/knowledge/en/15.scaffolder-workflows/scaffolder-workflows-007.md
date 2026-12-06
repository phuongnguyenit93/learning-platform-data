# Using Conditions, Loops, and Previous Step Outputs

## Learning Objectives

After completing this lesson, you will be able to:

- Describe how Scaffolder executes steps sequentially and links data between them.
- Use template expressions to pass parameters, secrets, and outputs.
- Use `if` to decide whether a step executes.
- Use `each` to iterate an action over a list and handle array outputs.
- Distinguish `when` on form parameters from `if` on workflow steps.
- Use `failure()` and `always()` for cleanup, auditing, and post-error handling.
- Conditionally publish results through `spec.output`.
- Design workflows with validation, idempotency, and recoverability.

## 1. A Scaffolder Workflow Is a Sequence of Data-Linked Steps

A Software Template typically performs multiple tasks to produce a complete outcome: fetching a skeleton, rendering files, creating a repository, configuring webhooks, registering an entity in the Catalog, and optionally deploying a test environment. These steps have dependencies. For instance, the Catalog registration step needs the repository URL returned by the publish step; the webhook creation step requires the repository to exist first.

Scaffolder defines this sequence of work in `spec.steps`. Each step invokes a backend-registered action, passes inputs to the action, and can produce outputs for subsequent steps.

| Mechanism | Question Answered | Example |
| --- | --- | --- |
| `if` | Should this step run? | Deploy only when the user enables the option |
| `each` | How many times should this action run? | Create multiple webhooks from a list |
| `steps.<id>.output` | What data did an earlier step produce? | Retrieve repository URL to register in Catalog |

These mechanisms combine using `${{ ... }}` expressions. They allow workflows to adapt to inputs, avoid duplicated configuration, and pass results across actions.

~~~mermaid
flowchart TD
    P[Parameters] --> F[Fetch skeleton]
    F --> R[Render files]
    R --> PUB[Publish repository]
    PUB --> REG[Register Catalog entity]
    PUB --> WH[Create webhooks with each]
    P --> COND{enableDeployment?}
    COND -->|Yes| DEP[Deploy service]
    COND -->|No| SKIP[Skip deployment]
    REG --> DONE[Template output]
    WH --> DONE
    DEP --> DONE
    SKIP --> DONE
~~~

Steps in `spec.steps` execute in their declared order. A step can only consume outputs from steps that ran before it. If a step fails, normal subsequent steps are skipped; the status-check functions covered later are an intentional exception.

## 2. Template Expressions and Contexts

Scaffolder uses `${{ ... }}` syntax to retrieve data and connect parts of a template. Expressions are evaluated during workflow execution; certain expressions in `spec.parameters` are evaluated when the frontend builds the form.

| Context | Content | Example |
| --- | --- | --- |
| `parameters` | Values entered by the user in the form | `${{ parameters.name }}` |
| `steps` | Outputs from previously executed steps | `${{ steps.publish.output.remoteUrl }}` |
| `secrets` | Secrets supplied to the task | `${{ secrets.registryToken }}` |
| `environment.parameters` | Default values of the Scaffolder environment | `${{ environment.parameters.region }}` |
| `environment.secrets` | Secrets configured centrally on the backend | `${{ environment.secrets.GITHUB_TOKEN }}` |
| `each` | Value of the current loop iteration | `${{ each.value }}` |

Example reading inputs and passing them into an action:

~~~yaml
steps:
  - id: renderService
    name: Render service skeleton
    action: fetch:template
    input:
      url: ./skeleton
      values:
        name: ${{ parameters.name }}
        owner: ${{ parameters.owner }}
        description: ${{ parameters.description }}
~~~

Form values are referenced via `parameters`. The action receives them in `input`; for `fetch:template`, the `values` object is fed into skeleton rendering.

### 2.1. Preserving Data Types

When an entire YAML value is a single `${{ ... }}` expression, Scaffolder preserves the result's data type. Booleans remain booleans, arrays remain arrays, and objects remain objects:

~~~yaml
input:
  enabled: ${{ parameters.enableMetrics }}
  replicas: ${{ parameters.replicas }}
  tags: ${{ parameters.tags }}
~~~

If an expression is concatenated with surrounding text, the result becomes a string:

~~~yaml
input:
  imageTag: 'service-v${{ parameters.version }}'
~~~

This matters for actions expecting booleans, numbers, arrays, or objects. If an action expects a boolean but the template passes the string `"true"`, validation may fail or internal action logic may behave incorrectly.

### 2.2. Action Output vs. Template Output

Two similarly named concepts exist:

- `steps.publish.output.remoteUrl` is internal data produced by the publish action for use in later steps.
- `spec.output.links` or `spec.output.text` is information shown on the results page once the task finishes.

Action outputs serve to wire the workflow together. Template outputs serve the user by presenting links to repositories, entities, or guidance.

## 3. Consuming Results from Previous Steps

Each step has a unique `id`. An action's output is referenced using the pattern:

`${{ steps.<stepId>.output.<property> }}`

For example, the publish action returns `remoteUrl` and `repoContentsUrl`; the register step uses `repoContentsUrl` to register the Catalog entity:

~~~yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: ${{ parameters.description }}

  - id: register
    name: Register in Catalog
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
~~~

Users do not need to copy URLs from one step to the next. The backend captures the publish action's output and passes it directly into the register action's input.

### 3.1. Choosing the Right Output Property

Output properties depend on the specific action. Not all actions return the same structure. When authoring a template:

1. Check the action's input/output schema.
2. Pick the exact step ID and property exposed by the action.
3. Check under what conditions an output value might be absent.
4. Reference an output only after the step producing it has run.

For example, an internal action might return:

~~~yaml
steps:
  - id: reserveNamespace
    action: acme:reserveNamespace
    input:
      name: ${{ parameters.name }}

  - id: createWorkload
    action: acme:createWorkload
    input:
      namespaceId: ${{ steps.reserveNamespace.output.namespaceId }}
      namespaceUrl: ${{ steps.reserveNamespace.output.url }}
~~~

Here, `createWorkload` depends on the result of `reserveNamespace`. If the reservation step fails, the workload creation step will not run in the default flow.

### 3.2. Naming Steps for Stable References

Use camelCase for step IDs and action IDs referenced in expressions. Names containing hyphens can be parsed as subtraction inside expressions:

~~~yaml
steps:
  - id: publishRepo
    action: publish:github
~~~

Standard reference:

~~~yaml
repoUrl: ${{ steps.publishRepo.output.remoteUrl }}
~~~

If you must use a step ID containing hyphens, use bracket notation:

~~~yaml
repoUrl: ${{ steps['publish-repo'].output.remoteUrl }}
~~~

### 3.3. Conditional Steps and Missing Outputs

If a step is skipped by `if`, its outputs are not produced as they would be when the action executes successfully. Subsequent steps must not assume the output always exists.

Unsafe example:

~~~yaml
steps:
  - id: deploy
    if: ${{ parameters.enableDeployment }}
    action: acme:deployService
    input:
      name: ${{ parameters.name }}

  - id: notifyDeployment
    action: acme:notifyDeployment
    input:
      url: ${{ steps.deploy.output.url }}
~~~

If `enableDeployment` is `false`, `deploy` is skipped while `notifyDeployment` is still scheduled by default. Apply the same condition to the dependent step:

~~~yaml
steps:
  - id: deploy
    if: ${{ parameters.enableDeployment }}
    action: acme:deployService
    input:
      name: ${{ parameters.name }}

  - id: notifyDeployment
    if: ${{ parameters.enableDeployment }}
    action: acme:notifyDeployment
    input:
      url: ${{ steps.deploy.output.url }}
~~~

The dependent step's condition should mirror the same logical branch. Do not substitute fake empty strings as valid outputs when an action requires a real URL or resource ID.

## 4. Using if to Control Step Execution

A step's `if` property accepts an expression. If the expression is not truthy, the step is skipped.

Example deploying only when the user enables the option:

~~~yaml
spec:
  parameters:
    - title: Deployment
      properties:
        enableDeployment:
          title: Deploy to staging after creating repository
          type: boolean
          default: false

  steps:
    - id: deployStaging
      name: Deploy to staging
      if: ${{ parameters.enableDeployment }}
      action: acme:deployService
      input:
        componentName: ${{ parameters.name }}
        environment: staging
~~~

If `enableDeployment` is `false`, `deployStaging` is marked `skipped` and the workflow continues to subsequent steps. If `true`, the backend invokes the action.

### 4.1. Conditions Based on Multiple Values

Boolean expressions can combine multiple criteria:

~~~yaml
steps:
  - id: deployProduction
    name: Deploy production
    if: ${{ parameters.environment === 'production' && parameters.approved }}
    action: acme:deployService
    input:
      componentName: ${{ parameters.name }}
      environment: ${{ parameters.environment }}
~~~

This example only illustrates conditional logic. A user-entered `approved` value cannot replace a trustworthy approval workflow. For production, approval status must come from an authoritative system or policy, and the action itself must verify actual permissions before creating side effects.

### 4.2. if Does Not Replace Validation and Authorization

`if` decides whether a step runs in the workflow. It does not validate that:

- The user has permission to invoke the action.
- The target resource belongs to the right organization.
- The repository does not already exist or the user has write access.
- The production environment has been approved.

Security conditions must be enforced in backend actions, the Permission Framework, and target systems. Do not place all production controls inside a template expression that could be altered by a template editor.

## 5. Distinguishing when and if

Both properties use expressions, yet control two different stages:

| Property | Location | Effect |
| --- | --- | --- |
| `when` | An entry in `spec.parameters` | Shows/hides an entire form step based on previous answers |
| `if` | An entry in `spec.steps` | Runs or skips an action step on the backend |

For example, the user selects a cloud provider first, and the form subsequently shows only the corresponding configuration:

~~~yaml
spec:
  parameters:
    - title: Cloud provider
      required:
        - provider
      properties:
        provider:
          type: string
          enum: [aws, gcp]

    - title: AWS settings
      when: ${{ parameters.provider === 'aws' }}
      properties:
        awsRegion:
          type: string
          title: AWS Region

    - title: GCP settings
      when: ${{ parameters.provider === 'gcp' }}
      properties:
        gcpProject:
          type: string
          title: GCP Project

  steps:
    - id: createCloudResource
      name: Create cloud resource
      if: ${{ parameters.provider === 'aws' }}
      action: acme:createAwsResource
      input:
        region: ${{ parameters.awsRegion }}
~~~

`when` does not invoke actions. It controls the wizard and parameter step validation. `if` does not hide form fields; it controls backend step execution.

Fields referenced in `when` should be validated in an earlier unconditional parameter step. Otherwise, users could skip a step containing a field that the condition depends on. When `when` is `false`, the hidden step's values are excluded from the final `parameters` sent to `spec.steps`; if the user changes their earlier selection to reveal the step again, previously entered values may be restored in the form.

## 6. Using each to Iterate an Action over a List

When the same action must run for multiple items, `each` avoids duplicating steps. The `each` value must resolve to an array or object; the current element is accessed via `each.value`.

Example where a user selects multiple notification channels:

~~~yaml
spec:
  parameters:
    - title: Notification channels
      required:
        - channels
      properties:
        channels:
          title: Channels to configure
          type: array
          minItems: 1
          items:
            type: string
            enum: [slack, email, teams]

  steps:
    - id: configureNotifications
      name: Configure notification channel
      each: ${{ parameters.channels }}
      action: acme:configureNotification
      input:
        componentName: ${{ parameters.name }}
        channel: ${{ each.value }}
~~~

If the user picks `slack`, `email`, and `teams`, the same `acme:configureNotification` action is called for each item.

### 6.1. Iterating Over a List of Objects

`each` can also iterate over an array of objects. In that case, `each.value` is the current object:

~~~yaml
spec:
  parameters:
    - title: Webhook targets
      properties:
        webhooks:
          type: array
          items:
            type: object
            required: [name, url]
            properties:
              name:
                type: string
              url:
                type: string

  steps:
    - id: createWebhooks
      name: Create webhook
      each: ${{ parameters.webhooks }}
      action: acme:createWebhook
      input:
        name: ${{ each.value.name }}
        url: ${{ each.value.url }}
~~~

Each iteration reads `name` and `url` from the current object. JSON Schema should validate each item's structure before the task executes.

### 6.2. Iterating Over an Object

`each` can accept an object; the current value is still provided via `each.value`. If a workflow needs key names to identify targets, convert the data into an array structure with explicit `name` and `value` fields before iterating, or use a custom action that accepts the entire object and handles it per a defined contract.

Do not rely on object key ordering to determine deployment order. If order matters, use an array and sort/validate the data beforehand.

### 6.3. Output of an Iterated Step

When using `each`, the iterated step's output is returned as an array containing the output of each iteration. This allows subsequent steps to aggregate or consume the results:

~~~yaml
steps:
  - id: createEnvironments
    name: Create environment
    each: ${{ parameters.environments }}
    action: acme:createEnvironment
    input:
      name: ${{ each.value }}

  - id: summarize
    name: Summarize created environments
    action: acme:summarizeEnvironments
    input:
      results: ${{ steps.createEnvironments.output }}
~~~

`results` is an array of iteration outputs. Each item's structure depends on the output schema of `acme:createEnvironment`. Keep outputs concise and well-typed so aggregation actions can inspect them easily.

### 6.4. Loop Bounds and Side Effects

Each iteration may call external APIs, provision resources, or consume quota. Before permitting large lists:

- Enforce `maxItems` in JSON Schema.
- Validate every item before execution.
- Define how a single iteration failure is handled.
- Design idempotent actions so retries do not create duplicates.
- Avoid putting tokens or sensitive data into logged items.

Do not treat `each` as a parallel execution mechanism. Design around step ordering and contracts rather than assuming iterations run concurrently.

## 7. Combining if, each, and Previous Step Outputs

A real-world workflow might:

1. Render the skeleton once.
2. Publish the repository.
3. Register the Catalog entity using the URL returned by publish.
4. Create multiple webhooks from a user-supplied list.
5. Deploy only if the user selects staging.
6. Surface result links on the output page.

Example:

~~~yaml
spec:
  parameters:
    - title: Service
      required: [name, repoUrl, owner]
      properties:
        name:
          type: string
        owner:
          type: string
        repoUrl:
          type: string
        enableStaging:
          type: boolean
          default: false
        webhookTargets:
          type: array
          maxItems: 5
          items:
            type: object
            required: [name, url]
            properties:
              name:
                type: string
              url:
                type: string

  steps:
    - id: fetchBase
      name: Render skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          owner: ${{ parameters.owner }}

    - id: publish
      name: Publish repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}

    - id: register
      name: Register Component
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml

    - id: createWebhooks
      name: Create webhook targets
      each: ${{ parameters.webhookTargets }}
      action: acme:createWebhook
      input:
        repositoryUrl: ${{ steps.publish.output.remoteUrl }}
        name: ${{ each.value.name }}
        url: ${{ each.value.url }}

    - id: deployStaging
      name: Deploy to staging
      if: ${{ parameters.enableStaging }}
      action: acme:deployService
      input:
        repositoryUrl: ${{ steps.publish.output.remoteUrl }}
        environment: staging

  output:
    links:
      - title: Repository
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Open in Catalog
        entityRef: ${{ steps.register.output.entityRef }}
      - if: ${{ parameters.enableStaging }}
        title: Staging deployment
        url: ${{ steps.deployStaging.output.url }}
~~~

This example requires `acme:createWebhook` and `acme:deployService` actions to be registered in the backend. If `webhookTargets` is an empty array, the iterated step creates no webhooks. If staging is disabled, the deploy step is skipped and the staging link is omitted from the output.

For a production template, actions creating webhooks and deploying must verify permissions, validate destination URLs, and apply proper credentials. Just because a value came from a form or earlier step does not make it trustworthy.

## 8. Handling Errors with failure() and always()

By default, when a step fails, normal subsequent steps are skipped and the task ends in the `failed` state. This can leave behind external resources created by earlier steps.

Scaffolder provides two status-check functions for the `if` field:

| Function | Meaning |
| --- | --- |
| `failure()` | Runs the step only if an earlier step has failed |
| `always()` | Runs the step regardless of whether earlier steps succeeded or failed |

They must be called inside an expression, such as `if: ${{ failure() }}`.

### 8.1. Cleanup When a Workflow Fails

For example, a workflow creates a preview environment. If subsequent testing or deployment fails, the temporary preview environment must be deleted:

~~~yaml
steps:
  - id: createPreview
    name: Create preview environment
    action: acme:createPreview
    input:
      component: ${{ parameters.name }}

  - id: runSmokeTests
    name: Run smoke tests
    action: acme:runSmokeTests
    input:
      previewUrl: ${{ steps.createPreview.output.url }}

  - id: cleanupPreview
    name: Clean up preview after failure
    action: acme:deletePreview
    if: ${{ failure() }}
    input:
      previewId: ${{ steps.createPreview.output.previewId }}
~~~

If `runSmokeTests` fails, `cleanupPreview` runs. If the workflow succeeds, the cleanup step is skipped and the preview environment remains available for use.

Cleanup actions must be safe when the resource has already been deleted or was never fully created. Prefer using the resource ID returned by the creation step; if the creation step can fail before returning an output, the cleanup action must handle a missing ID gracefully.

### 8.2. Recording Audits or Notifications for Any Outcome

`always()` can be used to record outcomes regardless of whether the workflow succeeded or failed:

~~~yaml
steps:
  - id: writeAudit
    name: Record scaffolder outcome
    action: acme:writeAuditEvent
    if: ${{ always() }}
    input:
      templateName: ${{ parameters.name }}
      repositoryUrl: ${{ steps.publish.output.remoteUrl }}
~~~

In practice, an audit action must handle potentially absent outputs, because `publish` may not have run or may have failed. A safe approach is passing stable input identifiers and letting the audit action obtain task status via supported APIs/context rather than assuming every step output exists.

### 8.3. After an Error, Which Steps Still Run?

Once a step fails, Scaffolder only attempts to run subsequent steps whose `if` expression uses `always()` or `failure()`. A regular truthy expression like `if: ${{ true }}` is not sufficient to run after an earlier error.

This allows workflows to declare cleanup and auditing deliberately while preventing new resource-creation steps from continuing after the flow is broken.

### 8.4. Cleanup Is Not Transactional Rollback

Scaffolder actions call diverse systems; there is no single distributed transaction spanning the Git provider, cloud provider, and Catalog. Cleanup is a **compensating action** designed by the template author:

- Delete only temporary resources or resources created within the current workflow.
- Never delete repositories or resources that may already be in use by others.
- Verify ownership/identifiers before deleting.
- Make cleanup idempotent.
- Log cleanup results so operators know if any resources require manual attention.

If repository publishing succeeds but Catalog registration fails, deleting the repository may not be the right choice. You can keep the repository and retry the register step via a separate process. Choose a strategy based on resource value and recoverability.

## 9. Using spec.output to Publish Results

When a task completes, `spec.output` can display links or text on the results page. It is not internal output for later steps.

Example:

~~~yaml
output:
  links:
    - title: Repository
      url: ${{ steps.publish.output.remoteUrl }}
    - title: Open in Catalog
      entityRef: ${{ steps.register.output.entityRef }}
  text:
    - title: Next steps
      content: |
        The service has been created. Open the repository to finalize the README
        and inspect the initial pipeline.
~~~

You can add `if` to individual output items:

~~~yaml
output:
  links:
    - title: Repository
      url: ${{ steps.publish.output.remoteUrl }}
    - if: ${{ parameters.enableStaging }}
      title: Staging deployment
      url: ${{ steps.deployStaging.output.url }}
  text:
    - title: Summary
      content: |
        Component: ${{ parameters.name }}
    - if: ${{ parameters.enableStaging }}
      title: Deployment
      content: Staging environment is ready.
~~~

When `enableStaging` is `false`, conditional items are excluded from the output. This ensures the results page only shows links to resources that were actually created.

Never put secrets, access tokens, or URLs containing credentials into outputs. Outputs are displayed to users and may be stored with task metadata.

## 10. Rules for Designing Recoverable Workflows

Conditions, loops, and outputs make workflows flexible; however, the more side effects each branch creates, the more important recovery design becomes.

### 10.1. Separate Validation Steps from Resource-Creation Steps

A workflow should validate inputs and permissions before creating repositories, namespaces, or deployments. Whenever possible, run validation/read-only checks before side effects:

1. Validate names and formats.
2. Check SCM/cloud targets and credential permissions.
3. Confirm the resource does not already exist or follows reconciliation rules.
4. Create the resource.
5. Record outputs and proceed.

Do not rely on `if` to check a condition that can be tampered with from a client without re-validating it in the backend/action.

### 10.2. Design for Idempotency

Tasks can be retried or recovered after a worker restart. An action may have created a resource before being recorded as `completed`. Therefore, actions with side effects should:

- Use stable IDs or idempotency keys.
- Check whether the resource already exists and belongs to the right workflow/user.
- Handle create/update operations so they can run multiple times safely.
- Return the same output identifiers if the resource already exists.
- Avoid creating duplicates when the task resumes.

### 10.3. Task Recovery and Step Outputs

When task recovery is enabled, Scaffolder can recover `processing` tasks after a worker restart/crash. Completed steps are skipped, the task resumes from the incomplete step, and previous outputs are restored for later steps.

Configuration example:

~~~yaml
scaffolder:
  taskRecovery:
    enabled: true
    staleTimeout:
      seconds: 30
~~~

If workspace files must be serialized to remain usable after a restart, an appropriate workspace provider must also be configured. `taskRecovery.enabled` and workspace serialization are related but distinct capabilities.

### 10.4. High Iteration Counts and Resource Limits

For steps using `each`, constrain input size and total side effects. For instance, a template creating webhooks for 100 URLs should not run simply because the form allows an unbounded array.

Set `maxItems`, validate URLs against an allowlist, enforce timeouts, and handle rate limits. If one iteration fails, the task may halt; decide whether the action can safely re-run completed items or needs reconciliation before retrying.

## 11. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Previous step output is undefined | Wrong step ID/property or step was skipped | Check action output schema and step conditions |
| Output expression evaluates to `NaN` | Step ID/action ID contains hyphens with dot notation | Use camelCase or bracket notation |
| Deploy step is always skipped | `if` receives `false`/empty value or wrong data type | Check parameters and boolean types |
| Form hides cloud configuration | `when` references wrong field or evaluates to `false` | Check earlier parameter step and expression |
| Hidden field still appears in action input | Invalid schema/condition or field kept by another visible step | Check `when`, schema, and final parameters |
| Iterated step does not run | `each` does not resolve to an array/object | Inspect data and JSON Schema |
| Subsequent step fails to read loop output | Expects a single object whereas output is an array | Handle array or use an aggregation action |
| Cleanup does not run after error | `if` is only a regular truthy expression | Use `failure()` or `always()` |
| Audit step errors when publish never ran | References potentially absent outputs | Make audit action resilient to missing data |
| Retry creates duplicate resources | Action is not idempotent | Check existing resources and use stable IDs |
| Output displays link to nonexistent resource | Link lacks condition matching creation step | Add `if` to the output item |
| Task completes but workspace files lost after restart | Recovery enabled without workspace provider | Configure a provider supporting workspace serialization |

## 12. Process for Building a Workflow

When designing a template with conditions, loops, and linked outputs, proceed in order:

1. **Define outcomes:** which repository, Component, deployment, or resources must be created.
2. **Inventory inputs:** separate required, optional, secret, and system-supplied data.
3. **Map dependencies:** identify which steps require outputs from which earlier steps.
4. **Name step IDs:** choose stable, readable, easily referenced names.
5. **Add conditions:** use `if` for action steps and `when` for parameter wizard steps.
6. **Add loops:** use `each` when the same action processes multiple items sharing a schema.
7. **Design failure paths:** identify steps needed for cleanup, auditing, or notifications.
8. **Publish outputs:** display links/content only when the corresponding resource exists.
9. **Verify idempotency:** test retries and task recovery to avoid duplicate side effects.
10. **Test branches:** run with conditions toggled on/off, empty/multi-item lists, and simulated errors at different steps.

## 13. Practice Exercises

### Exercise A — Passing Outputs Between Steps

A template creates a GitHub repository and registers a Component in the Catalog.

Requirements:

1. Write a `publishRepo` step using `publish:github`.
2. Write a `registerComponent` step using the `repoContentsUrl` output.
3. Return the repository link and entity reference in `spec.output`.
4. Explain the difference between `steps.publishRepo.output` and `spec.output.links`.

### Exercise B — Conditional Deployment

A template has a boolean parameter `enableStaging`. When `true`, the workflow deploys to staging; when `false`, deployment is skipped.

Requirements:

1. Write the parameter with default `false`.
2. Write the deploy step using `if`.
3. Write a notification step that runs only when staging is enabled.
4. Display the staging link in output only when deployment was actually requested.
5. Explain why the action must still enforce authorization in the backend.

### Exercise C — Iterating Over a Webhook List

Users enter up to 5 webhooks consisting of `name` and `url`.

Requirements:

1. Write the JSON Schema for the array of objects.
2. Use `each` to invoke the webhook creation action.
3. Explain the output structure of the iterated step.
4. Propose how to validate URLs and avoid creating duplicate webhooks on retry.

### Exercise D — Cleanup on Failure

A workflow creates a preview environment, runs smoke tests, and then publishes results. If smoke tests fail, delete the preview; whether it succeeds or fails, record an audit event.

Requirements:

1. Write the cleanup step using `failure()`.
2. Write the audit step using `always()`.
3. Handle the case where the preview creation step's output does not exist.
4. Explain why cleanup is a compensating action rather than a transaction rollback.

### Exercise E — Debugging a Branched Workflow

A template has two parameter steps using `when`, three action steps using `if`, and one iterated action using `each`. The task errors during the third iteration.

Requirements:

1. Identify which subsequent steps will be skipped by default.
2. Explain how to run cleanup and audit steps after the failure.
3. Explain how the iterated step's output can be handled when only some iterations succeeded.
4. Propose how to design the action so retrying does not re-create already completed side effects.

## 14. Key Takeaways

`if` controls whether the backend executes an action step; `each` applies the same action across multiple items; `steps.<id>.output` wires data between steps; `when` controls wizard input steps. `failure()` and `always()` handle post-error tasks, while `spec.output` publishes results to users.

A well-designed workflow makes dependencies explicit, validates input data, bounds side effects, and defines error-handling paths. Use action outputs as contracts between steps, enforce conditions in the backend, design safe cleanup, and ensure actions can be re-run without duplicating resources. That is the foundation for reliable Scaffolder workflows in a developer portal.

## Official Documentation References

- [Writing Templates — Steps, Expressions, Conditions and Outputs](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Writing Templates — Next Documentation](https://backstage.io/docs/next/features/software-templates/writing-templates/)
- [Software Templates Overview](https://backstage.io/docs/features/software-templates/)
- [Software Template Configuration — Task Recovery](https://backstage.io/docs/features/software-templates/configuration/)
- [TaskSpecV1beta3 API](https://backstage.io/api/next/interfaces/_backstage_plugin-scaffolder-common.index.TaskSpecV1beta3.html)
