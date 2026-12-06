# Collecting Input, Reviewing Details, and Initializing a Task

## Lesson Objectives

After completing this lesson, you will be able to:

- Describe the user flow of running a Software Template from the Create page until the Scaffolder creates a task.
- Explain the role of parameters, JSON Schema, validation, and input steps in the wizard.
- Design multi-step forms, user guidance, and appropriate input fields.
- Distinguish regular data from secrets and pass secrets into actions properly.
- Explain the Review page, when task creation is confirmed, and what data is sent to the backend.
- Track a task, read logs, cancel, retry, or start over a run.
- Control permissions to create tasks, view tasks, cancel tasks, and execute actions for the **DEVOPS_BACKSTAGE** portal.

## 1. Where Does a Scaffolder Workflow Start?

A Software Template describes the inputs and sequence of actions to create a software artifact. Users do not need to invoke individual actions manually or know how backend plugins coordinate. They select a template on the **Create** page, enter information through the wizard, review the data, and confirm execution. The Scaffolder backend receives the request, creates a dedicated task, and executes the template steps.

Basic flow:

```mermaid
flowchart TD
    A[Create Page] --> B[Select Software Template]
    B --> C[Read spec.parameters]
    C --> D[Enter data step by step]
    D --> E[Validate schema and fields]
    E --> F{Data valid?}
    F -->|No| D
    F -->|Yes| G[Review Page]
    G --> H{User confirms Create?}
    H -->|Back| D
    H -->|Confirm| I[POST create Scaffolder task]
    I --> J[Task is queued]
    J --> K[Backend runs steps/actions]
    K --> L{Result}
    L -->|Success| M[Success and output links]
    L -->|Failure| N[Failure and step logs]
    L -->|Cancelled| O[Cancelled]
```

Each time a user confirms running a template, a **separate task** is created with a unique ID. A task is the execution record of a specific run; a template is the definition that can be run multiple times by many users.

### 1.1. Distinguishing Template, Form, and Task

| Component | Role | Example |
| --- | --- | --- |
| Template entity | Defines the workflow for creating software. | Spring Boot Service template. |
| Parameters form | Collects input data from the user. | Service name, owner, repository, Java version. |
| Review page | Lets the user inspect the data before running. | Displays the expected service name and repository. |
| Scaffolder task | A single backend execution of a template. | Task ID creating the `orders-api` repository. |
| Step/action | One unit of work within a task. | Fetch skeleton, publish GitHub, register Catalog. |
| Output | Results and links published by the template. | Repository URL and Component Catalog URL. |

Parameters do not create a task on their own. Completing the form does not publish a repository either. A task is only created when the user confirms execution, or when a client calls the task creation API with valid credentials and permissions.

## 2. Selecting a Template and Collecting Input

### 2.1. Selecting a Template in Create

Templates ingested by the Catalog appear on the Create page, typically at the `/create` route. The template card shows the name, description, owner, and classification details. When a user selects a card, the frontend reads the template's input schema to build the wizard.

Each template can have one or more parameter steps. A step has a `title`, `description`, `required` list, and `properties`. Properties are data fields described with JSON Schema, and can be enhanced with UI options via `uiSchema` properties such as `ui:field` and `ui:options`.

### 2.2. Parameters as an Input Contract

Example of a two-step declaration:

```yaml
spec:
  parameters:
    - title: Service Information
      description: Specify the name and the group responsible for the service.
      required:
        - name
        - owner
      properties:
        name:
          title: Service name
          type: string
          description: Use lowercase letters and hyphens, for example orders-api.
          minLength: 3
          maxLength: 40
          pattern: '^[a-z][a-z0-9-]+$'
        owner:
          title: Owning group
          type: string
          description: Select the Group responsible for operating the service.
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              kind: Group

    - title: Repository
      description: Choose where to create the source code.
      required:
        - repoUrl
      properties:
        repoUrl:
          title: GitHub repository
          type: string
          description: Select the organization and new repository name.
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
```

In this example:

- `name` is a required string, must be 3 to 40 characters long, and must match the pattern.
- `owner` uses `OwnerPicker` to select a Group from the Catalog, reducing errors from manually typing entity references.
- `repoUrl` uses `RepoUrlPicker`, restricting the selectable host to `github.com`.
- `title` and `description` provide labels and guidance directly on the form.

JSON Schema defines data types, required fields, and constraints. `ui:field` replaces the default input widget with a custom field extension. `ui:options` configures the behavior of that field.

### 2.3. Validation Occurs Before Task Creation

Common constraints:

| Property | Purpose | Example |
| --- | --- | --- |
| type | Data type | string, number, boolean, array, object |
| required | Required fields | required: [name, owner] |
| minLength / maxLength | String length limits | Service name up to 40 characters |
| pattern | Regular expression | Name containing only lowercase letters, numbers, and hyphens |
| enum | List of choices | Java 17 or Java 21 |
| minimum / maximum | Numeric limits | replicas from 1 to 10 |
| default | Initial value | environment: development |
| format | Data format | email, uri, date-time depending on schema |

The frontend displays errors so users can fix them directly at the relevant field. The backend also validates data when receiving a task; browser-side validation must never be treated as a security boundary. Clients can send requests directly via the API, so all critical data must be validated in the backend/action and the target system.

Do not set a `default` for high-impact values when the user needs to make an explicit decision. For example, defaulting to deploying to production or auto-selecting admin permissions can trigger unintended actions.

### 2.4. Splitting Forms into Multiple Steps

Forms should be divided in the order users need to make decisions:

1. Basic information and owner.
2. Repository and where source code is stored.
3. Runtime, environment, or deployment options.

Each step should ask for only one related group of information. The step's `description` explains the goal; the property's `description` explains the format and examples. Steps can be made conditional using the `when` field based on data from a previous step.

Example of choosing a cloud provider first, then displaying only the corresponding configuration:

```yaml
parameters:
  - title: Choose cloud
    required:
      - cloudProvider
    properties:
      cloudProvider:
        title: Cloud provider
        type: string
        enum:
          - AWS
          - GCP
          - Azure

  - title: AWS Configuration
    when: ${{ parameters.cloudProvider === 'AWS' }}
    required:
      - awsRegion
    properties:
      awsRegion:
        title: AWS region
        type: string

  - title: GCP Configuration
    when: ${{ parameters.cloudProvider === 'GCP' }}
    required:
      - gcpProjectId
    properties:
      gcpProjectId:
        title: GCP project ID
        type: string
```

Both the frontend wizard and backend validation evaluate the `when` condition. When a step is hidden, data from that step is omitted from the final `parameters` set. Ensure the conditioning field is validated in an earlier step so users cannot bypass checks by sending custom requests.

## 3. Dynamic Input and Custom Fields

### 3.1. Pickers Help Reduce Input Errors

Commonly used field extensions:

- OwnerPicker: select a User or Group in the Software Catalog.
- RepoUrlPicker: select an SCM host, organization/project, and repository.
- EntityPicker: select an existing entity in the Catalog.
- EntityNamePicker: assists in entering an entity name following conventions.
- Secret: enter sensitive data using the Scaffolder's secret mechanism.

Pickers help the form use data already managed in Backstage. However, backend actions must still validate the received values and the caller's permissions on the target system.

### 3.2. Logged-in User Values

Templates can use signed-in user information as input suggestions, such as display name or email. These values are useful for pre-filling the form, but should not be used as proof of access rights. The backend must derive identity from authenticated credentials rather than trusting a field sent by the browser.

If `owner` defaults to the signed-in user, verify that the resolver and Catalog identity are configured properly; also allow users to choose a Group if the Component needs team ownership.

### 3.3. Do Not Trust Input Data Just Because the Form Has Pickers

A client can call the API without using the Create UI. Therefore:

- Verify entity references and repository URLs in the backend/action.
- Only allow SCM hosts listed in the configured integrations.
- Check that the caller has permission to create the repository, project, cloud resource, or namespace.
- Do not use the service name as a filesystem path or shell command without validation/escaping.
- Do not allow parameters to control URLs or actions that could access arbitrary internal resources.

## 4. Collecting and Protecting Secrets

### 4.1. Use the Secret Field for Sensitive Data

If a template genuinely requires the user to provide a token or password, use the `Secret` field:

```yaml
parameters:
  - title: Authentication Credentials
    description: Enter the deployment token issued for the service.
    required:
      - deployToken
    properties:
      deployToken:
        title: Deployment token
        type: string
        ui:field: Secret
```

The `Secret` value is masked on the Review step and is not exposed as a regular parameter through REST endpoints. In the template, read the value using `secrets` instead of `parameters`:

```yaml
steps:
  - id: deploy
    name: Deploy service
    action: platform:deploy
    input:
      token: ${{ secrets.deployToken }}
```

Secrets must be passed directly to the action that needs them. Do not write tokens into outputs, Component metadata, skeleton files, URLs, or logs. Do not use `debug:log` to print an action's entire input.

Scaffolder automatically masks secrets in logs and provides secrets only to backend actions, never returning raw values to the frontend. Custom actions must still avoid writing secrets into outputs, exception messages, or logs they generate themselves.

### 4.2. Distinguishing Parameters and Secrets

| Data | How to Reference in Template | Example |
| --- | --- | --- |
| Regular form data | parameters | Service name, owner, environment |
| Sensitive data from Secret field | secrets | Access token, password |
| Output of a previous step | steps | Repository URL, entity reference |
| Data in each iteration | each | Value of the item currently being processed |

Secrets should not be passed through `parameters` because values may be returned in endpoints or displayed in Review in the same way as regular data.

### 4.3. Secrets Schema for API-Created Tasks

If a task is created via API or CI/CD, there is no `Secret` field UI to validate the input. You can declare a schema for `secrets` in the template to require mandatory secrets:

```yaml
spec:
  secrets:
    schema:
      required:
        - NPM_TOKEN
      properties:
        NPM_TOKEN:
          type: string
          description: Token granted permission to publish packages.
```

The action consumes the secret via the `secrets` context:

```yaml
steps:
  - id: publish
    action: npm:publish
    input:
      packageName: ${{ parameters.packageName }}
      token: ${{ secrets.NPM_TOKEN }}
```

When a task is created without a required secret, the backend returns a validation error instead of running steps without credentials. Configure appropriate secret injection in the client/server; do not put real values in source code or documentation.

## 5. Review Page — Confirmation Point Before Execution

### 5.1. What Does Review Display?

After parameter steps pass validation, the wizard proceeds to the Review page. This page summarizes the data entered by the user so they can inspect it before submitting the task creation request.

Users should check:

- Component name and description.
- Responsible Owner or Group.
- Repository host, organization, and repository name.
- Runtime, environment, and deployment options.
- High-impact choices such as public/private repository or production deployment.

If any information is incorrect, the user can navigate back to the corresponding step to edit it. Review is not the place to modify the template or execute actions; it is the final input confirmation step.

### 5.2. Secrets Are Masked in Review

Fields using the `Secret` field are automatically masked in Review. Users can confirm that credentials have been provided without displaying raw values.

Do not place secrets in descriptions, default values, or regular fields intending to hide them with CSS. Use Scaffolder's `Secret` mechanism and pass values exclusively via the `secrets` context.

### 5.3. Customizing Button Labels

A template can customize the Back, Review, and Create button labels using `spec.presentation.buttonLabels`. For example, if a workflow updates an existing configuration, Create can be changed to Update:

```yaml
spec:
  presentation:
    buttonLabels:
      backButtonText: Back
      reviewButtonText: Review
      createButtonText: Update
```

Changing labels only alters UI text. It does not change action logic, add an extra confirmation step, or turn a dangerous operation into a safe one. If a workflow creates a repository or deploys, the label must accurately describe the actual action.

## 6. Initializing a Scaffolder Task

### 6.1. User Confirms Create

When the user clicks Create on the Review page, the frontend sends the data to the Scaffolder backend. The backend validates the template, parameter values, secrets, credentials, and required permissions; if valid, it creates a task and returns the task identifier.

Each run has its own task ID. The task records:

- The template used.
- The creator and creation timestamp.
- Parameter values needed for the run.
- Overall status.
- List of steps and execution status.
- Outputs and related events/logs.

The task ID lets the frontend open the progress page, load logs, query status, and perform cancel/retry operations according to granted permissions.

### 6.2. Dry-Run Differs from Actual Task Execution

The Template Editor can run a dry-run to test the form, expressions, rendered files, and action logs. API v2 provides `POST /api/scaffolder/v2/dry-run`. The `templateDryRunPermission` controls submitting inline dry-runs; direct requests also require `taskCreatePermission`, and each executed action remains subject to `actionExecutePermission`. A dry-run is not equivalent to a user clicking Create to run a real task. Dry-run results are useful for catching errors before publishing a template, but you must verify that actions support dry-run mode and do not cause unintended real side effects.

### 6.3. Task API

The Scaffolder backend provides API v2. The default base path is typically `/api/scaffolder`:

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | /api/scaffolder/v2/tasks | Create a task from a template and parameter values. |
| GET | /api/scaffolder/v2/tasks | List tasks, optionally filtered by creator/status. |
| GET | /api/scaffolder/v2/tasks/:taskId | Read details of a single task. |
| GET | /api/scaffolder/v2/tasks/:taskId/eventstream | Stream events/logs. |
| GET | /api/scaffolder/v2/tasks/:taskId/events | Read an event/log snapshot. |
| POST | /api/scaffolder/v2/tasks/:taskId/cancel | Send a request to cancel a running task. |
| POST | /api/scaffolder/v2/tasks/:taskId/retry | Retry a task from the point of failure if supported. |

API endpoints require a valid bearer credential and the corresponding permission policy. The base path may change if the backend is deployed under a different URL; check `backend.baseUrl` and the API docs for your version.

Example of checking the task list:

```bash
curl -i \
  -H "Authorization: Bearer <BACKSTAGE_TOKEN>" \
  "http://localhost:7007/api/scaffolder/v2/tasks?limit=20&offset=0"
```

Task creation requests typically accept a template reference along with `values` and `secrets`. Integration clients should use the schema/API client matching their version instead of guessing the payload structure. When the API returns HTTP 201, save the task ID to continue tracking.

### 6.3. A Task Is Not a Long Synchronous Request

The task creation request usually finishes as soon as the backend accepts and creates the task. Actions execute in the background; the frontend uses the task ID to track progress. Therefore:

- HTTP 201 means the task was created, not that the repository has finished being created.
- A task may remain in the `open` state before a worker starts processing it.
- Users must wait until the task is `completed` and check outputs before considering the workflow successful.
- If the browser is closed, the task can still continue on the backend depending on configuration and worker health.

## 7. Tracking Progress and Reading Results

### 7.1. Task Status

Common statuses:

| Status | Meaning |
| --- | --- |
| open | The task has been created and is waiting to be processed. |
| processing | A worker is currently executing the task. |
| completed | The task finished successfully. |
| failed | A step or the execution failed. |
| cancelled | The task was cancelled. |
| skipped | Typically the status of a step that was skipped, e.g., because an `if` condition was not met. |

A task's status can change during execution. Do not rely on a single status read while a task is running; monitor the event stream or re-query the task.

### 7.2. Viewing Logs per Step

The progress page displays steps in the order defined in the template. When a step fails, users can open that step to inspect its logs and determine:

- Which action ran.
- Which input was invalid or missing.
- Which backend integration could not be reached.
- Whether credentials or permissions on SCM/cloud were denied.
- Whether a preceding step produced the output needed by a later step.

Logs are a diagnostic tool, not a place to store secrets. Custom actions must avoid printing tokens, passwords, private keys, or entire input objects containing secrets.

### 7.3. Success and Output Links

When a task completes, the frontend transitions to the success page. A template can publish output links in `spec.output`:

```yaml
output:
  links:
    - title: Open repository
      url: ${{ steps.publish.output.remoteUrl }}
    - title: Open Component in Catalog
      icon: catalog
      entityRef: ${{ steps.register.output.entityRef }}
```

Outputs let users navigate to the newly created repository or the Component's Catalog page. A `completed` task only indicates that the action sequence finished successfully according to the actions' results; the application team still needs to verify the repository, CI pipeline, catalog registration, and runtime configuration according to project requirements.

## 8. Cancel, Retry, and Start Over

### 8.1. Cancel — Stopping a Running Task

Users can click Cancel in the UI while a task is running. Scaffolder sends an abort signal to the task; subsequent steps will not be executed. The current step stops immediately only if that action supports cancellation.

This means an action calling an external API or running a command that does not support abort may take time to finish. Cancelling a task does not guarantee automatic rollback of changes made earlier, such as an already created repository or provisioned cloud resource.

If a workflow requires rollback, design dedicated compensating actions or an explicit cleanup procedure; do not assume Cancel deletes every created resource.

### 8.2. Retry — Resuming from the Point of Failure

Retry is used to re-run a failed task from the point where execution stopped, depending on task backend capabilities. It is useful once the root cause has been resolved, such as an expired SCM credential being updated or an external service becoming available again after a temporary outage.

Before retrying:

1. Open the logs of the failed step.
2. Identify the cause and fix the necessary configuration/credentials.
3. Check whether preceding actions created partial resources.
4. Confirm that actions can be re-run without creating duplicate data or unintended overwrites.
5. Retry and monitor the new task/resumed progress according to the backend version's behavior.

Task recovery/retry may cause an action to be invoked again in certain state-persistence failure scenarios. Therefore, custom actions should be idempotent or check resource state before re-creating.

### 8.3. Start Over — Creating a New Run

Start Over in the Task List creates a new execution from the previous template and pre-fills the previous parameter values. Users can edit values before running again.

Start Over is useful when:

- You want to change the repository name or owner.
- You want to change the runtime or environment.
- You want to create another service from the same template.
- The previous task completed, and you need to run a new workflow.

### 8.4. Comparing the Three Operations

| Operation | Goal | Input Data | Result |
| --- | --- | --- | --- |
| Cancel | Stop a running task | Current Task ID | Task receives a cancel signal; current action may need abort support. |
| Retry | Resume processing a failed task | Failed Task ID | Re-runs from the point of failure according to backend capabilities. |
| Start Over | Create a new run | Template and old parameter values as pre-filled defaults | New task with a new ID; user can edit the form. |

Do not use Retry as a way to change parameters from a previous run. If you need to change inputs, use Start Over to reopen the form and create a new task.

## 9. Task and Action Access Permissions

Scaffolder integrates with the Backstage Permission Framework. Organizations can separate permissions for creating tasks, reading tasks, cancelling tasks, and executing actions.

| Permission | Controls |
| --- | --- |
| taskCreatePermission | Who can create tasks/run templates. |
| taskReadPermission | Who can view tasks and logs. |
| taskCancelPermission | Who can cancel tasks. |
| actionExecutePermission | Who can execute a specific action. |
| templateParameterReadPermission | Who can view policy-protected parameters. |
| templateStepReadPermission | Who can view policy-protected steps. |

A task owner condition can be used to restrict users to viewing and cancelling only tasks they created; operations teams can be granted permission to view more tasks. Read permission and cancel permission are two separate decisions.

Templates can also attach permission tags to parameters or steps using `backstage:permissions`. A permission policy can use those tags to hide sensitive inputs or steps from certain users. Attaching a tag does not automatically grant or deny access; the backend permission policy must enforce the corresponding permissions.

Do not allow all users to view all tasks if logs might contain internal information. Inspect logs, outputs, secret handling, and audit events under the same access policy.

## 10. Example Workflow: Scaffolding a Spring Boot Service

The example below illustrates the input, review, task, and result flow. Metadata is abbreviated to focus on the execution workflow.

### 10.1. Template YAML

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: spring-boot-service
  title: Spring Boot Service
  description: Create a backend service following DEVOPS_BACKSTAGE platform standards.
spec:
  owner: group:default/platform-engineering
  type: service

  parameters:
    - title: Service Information
      description: Enter the service name and select the owning group.
      required:
        - name
        - owner
      properties:
        name:
          title: Service name
          type: string
          description: Example orders-api.
          minLength: 3
          maxLength: 40
          pattern: '^[a-z][a-z0-9-]+$'
        owner:
          title: Owning group
          type: string
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              kind: Group

    - title: Repository
      description: Choose where to create the source code.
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
      name: Generate source code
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
        description: Spring Boot service ${{ parameters.name }}
        defaultBranch: main

    - id: register
      name: Register Component
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml

  output:
    links:
      - title: Open repository
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Open Component in Catalog
        icon: catalog
        entityRef: ${{ steps.register.output.entityRef }}
```

### 10.2. What Steps Does the User Go Through?

1. Open Create and select Spring Boot Service.
2. Enter the service name and choose the Group owner.
3. Choose the GitHub organization and repository name.
4. Check validation for the name and required fields.
5. Proceed to Review and confirm the name, owner, and repository.
6. Click Create to send the request to the Scaffolder backend.
7. Receive the task ID and track the `fetchBase`, `publish`, and `register` steps.
8. When the task is `completed`, open the repository and Component from the output links.

### 10.3. What Happens on the Backend?

- Scaffolder receives the template reference and parameter values.
- A new task is created with a unique ID.
- `fetch:template` generates files from the skeleton and renders values.
- `publish:github` creates the repository using configured credentials.
- `catalog:register` registers the Component descriptor in the Software Catalog.
- Output links are saved with the task result for frontend display.

If `publish:github` fails, `register` will not run because the preceding step did not complete. Operators must inspect the `publish` logs, check SCM permissions, and decide whether to Retry or Start Over based on resource state.

## 11. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Template fails to open wizard | Template not yet ingested by Catalog or invalid `parameters` schema. | Check the Template entity, backend logs, and JSON Schema. |
| Form blocks proceeding | Missing required field or value fails `type`/`pattern`/`enum`. | Read the error under the field, enter a valid value, and check the schema. |
| Picker returns no results | Catalog has no matching entities or SCM integration is not configured. | Check Catalog entities, `catalogFilter`, `allowedHosts`, and integrations. |
| Review displays incorrect data | Form schema or field extension does not return expected values. | Check parameter names, custom fields, and submitted values. |
| Secret missing in action | Action references `parameters` instead of `secrets`, or client did not send secret. | Use the `Secret` field, reference `secrets.<name>`, and check the secrets schema. |
| Clicking Create does not create task | `taskCreate` permission denied, backend validation failed, or request missing data. | Check API response, permission policy, and backend logs. |
| Task stays `open` too long | Worker has not claimed task, queue/backend scheduler issue. | Check Scaffolder backend worker, task broker, and heartbeat. |
| Task `processing` with no new logs | Action waiting on external system or not emitting events for a long period. | Check backend/action logs, timeouts, and upstream connectivity. |
| Task `failed` at publish step | Insufficient SCM credentials/permissions, duplicate repo name, or provider error. | Read step logs, check SCM integration and repository state before retrying. |
| Task cancelled but resource still exists | Action created resource before receiving abort or does not support cancellation. | Inspect the target system and perform cleanup/rollback per procedure. |
| Retry creates duplicate repository | Action is not idempotent or previous run created resource before recording output. | Check existing repository and design actions to be safely repeatable. |
| User cannot view colleague's task | `taskRead` policy restricted by task owner. | Verify identity and adjust permission policy for operations roles if needed. |
| User can view task but cannot cancel | `taskCancelPermission` is separate from read permission. | Grant appropriate cancel permission or restrict cancellation to owner. |
| Output link is missing | Step output was not produced or expression references wrong step ID. | Check step output schema, ID name, and output mapping. |

## 12. Hands-On Exercise: Initializing a Task and Tracking Progress

### Scenario

DEVOPS_BACKSTAGE provides a template to create a service. Users need to enter a name, owner, and repository; after confirmation, Scaffolder creates the repository, registers the Component, and returns result links.

Simulate a run and handle three scenarios: success, failure at the publish step, and user cancellation while the task is running.

### Step 1. Complete Parameters

- Declare a step for service name and owner.
- Declare a step for repository.
- Use `required`, `pattern`, and pickers to control input.
- Write descriptions for each step and property.

### Step 2. Verify Review

- Choose a valid service name.
- Select a Group that exists in the Catalog.
- Select a GitHub host and repository name.
- Confirm Review displays the correct values.
- Verify no secrets are exposed in regular data.

### Step 3. Create and Track Task

- Click Create.
- Note the returned task ID.
- Observe the task transitioning from `open` to `processing` and then `completed`.
- Open the logs for each step.
- Confirm outputs include the repository URL and entity reference.

### Step 4. Simulate Publish Failure

- Use sandbox credentials without repository creation permission or an already existing repository name.
- Create the task and verify the publish step fails.
- Read the logs, identify the error, and check whether the repository was partially created.
- After resolving the cause, choose Retry if appropriate; if input needs to change, use Start Over.

### Step 5. Simulate Cancel

- Run a task with a long-running action in a test environment.
- Click Cancel while the task is `processing`.
- Observe the `cancelled` status and verify subsequent steps do not run.
- Check the target system to determine whether the current action created resources before stopping.

### Completion Criteria

- [ ] Describe the Create flow from selecting a template to Review and task execution.
- [ ] Declare appropriate parameters and validation.
- [ ] Distinguish parameters and secrets.
- [ ] Explain the task ID and main task statuses.
- [ ] Read step-by-step logs and identify failure causes.
- [ ] Distinguish Cancel, Retry, and Start Over.
- [ ] Verify output links after task completion.
- [ ] Explain `taskCreate`, `taskRead`, `taskCancel`, and `actionExecute` permissions.

### Self-Check Questions

**1. Has the task started running once the user finishes filling out the form?**

No. The user must view Review and confirm Create; only then does the frontend send the request to create the task.

**2. What is the Review page used for?**

For users to verify parameter values before execution. They can go back to edit data if something is wrong.

**3. Is a Secret field referenced like a regular parameter?**

No. Secret values are referenced via the `secrets` context, are masked in Review, and must not be written into logs or outputs.

**4. Does HTTP 201 on task creation mean the workflow has succeeded?**

No. HTTP 201 confirms that the task was created. Steps are still running or waiting for a worker to process them.

**5. Does Cancel roll back an already created repository?**

Not automatically. Cancel sends an abort signal; the current action stops only if it supports cancellation. Already created resources may require separate cleanup.

**6. When should you use Retry versus Start Over?**

Retry is suitable when you want to resume a failed task from where it stopped after fixing the root cause. Start Over creates a new task, reusing old parameter values so the user can edit them.

**7. Why is it necessary to separate taskRead and taskCancel?**

Permission to view logs does not imply permission to stop work. Organizations can allow users to view their own tasks while restricting task cancellation to specific operations roles.

## References

- [Backstage — Software Templates](https://backstage.io/docs/features/software-templates/): selecting templates, entering data, Review, Create, Success, Failure, Task List, Cancel, and Start Over.
- [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/): parameters, JSON Schema, multi-step forms, secrets, steps, output, and presentation.
- [Backstage — Scaffolder Tasks API](https://backstage.io/docs/features/software-templates/api/tasks/): creating, listing, reading, cancelling, retrying, and fetching task events/logs.
- [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/): task, parameter, step, and action permissions.
- [Backstage — Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/): Scaffolder configuration, task recovery, and workspace.
- [Backstage — Audit Events](https://backstage.io/docs/features/software-templates/audit-events/): audit events for templates, actions, and tasks.

## Conclusion

A Scaffolder workflow collects data through a parameters form, validates the schema, lets users verify details in Review, and only then creates a task for the backend to execute steps. Each task has its own ID and lifecycle, providing logs, statuses, outputs, and cancel, retry, and start over operations. For DEVOPS_BACKSTAGE, clear form design, secret protection, task/action access control, and step-by-step tracking make self-service workflows auditable, recoverable, and safe to operate.
