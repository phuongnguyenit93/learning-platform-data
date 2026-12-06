# The Role of Software Templates in Self-Service Workflows

## Learning Objectives

After completing this lesson, you will be able to:

- Explain how Software Templates (Scaffolder) turn software initialization workflows into a self-service experience.
- Distinguish a Template entity in the Software Catalog from the Scaffolder frontend, backend, and actions.
- Describe the lifecycle from template discovery, parameter entry, review, and task execution to repository publishing and Component registration.
- Read the structure of `template.yaml`: `metadata`, `spec.parameters`, `spec.steps`, and `spec.output`.
- Design forms with JSON Schema, field pickers, validation, and conditional input steps.
- Combine built-in actions, SCM integrations, secrets, and custom actions.
- Control permissions, monitor tasks, handle errors, test, and govern templates in an enterprise environment.

## 1. Why Does a Developer Portal Need Software Templates?

When a development team creates a new service, they often have to repeat many tasks: creating a repository, setting up the source code structure, adding a pipeline, configuring tests, setting up containers, writing Catalog metadata, creating documentation, declaring an owner, and registering with deployment systems. If each team does this in their own way, quality and compliance levels will vary; if they have to ask the platform team to fulfill every request, wait times increase and the platform team becomes a bottleneck.

**Software Templates** bring standardized initialization workflows into Backstage so developers can execute them independently through a form and a trackable run. Instead of reading a long document and manually piecing together multiple steps, users choose an appropriate template, provide the required information, and receive outputs such as a repository, pull request, or entity already registered in the Catalog.

In the **DEVOPS_BACKSTAGE** module, Software Templates are a key part of the self-service experience alongside the Software Catalog, ownership metadata, and TechDocs. A good template enables the platform team to package proven practices into a reusable workflow, while development teams remain empowered to initialize software on demand.

Key benefits:

| Value | Significance in the Workflow |
| --- | --- |
| **Reduced initialization time** | Create repositories and project structures using a prebuilt workflow |
| **Standardization** | Every new service comes with baseline metadata, tests, pipelines, and documentation |
| **Self-service** | Developers can provision resources without manual requests for each step |
| **Reduced errors** | Forms validate input data and actions execute steps in sequence |
| **Governance by default** | Owner, lifecycle, repository policies, security defaults, and TechDocs can be embedded in the skeleton |
| **Traceability** | Every run is a task with status and logs |

Templates do not automatically make a workflow correct. The platform team still must design the skeleton, choose reliable actions, manage credentials, maintain the template, and verify the generated output.

## 2. What Components Make Up Software Templates?

Software Templates are commonly referred to as **Scaffolder**. Four components should be distinguished:

| Component | Role |
| --- | --- |
| **Template entity** | The workflow definition, stored in the Software Catalog with kind `Template` |
| **Scaffolder frontend** | Displays the template list, input forms, review page, execution status, and results |
| **Scaffolder backend** | Creates tasks, manages workspaces, executes actions, and stores status/logs |
| **Scaffolder action** | A named operation with an input/output schema, such as fetching source, publishing to Git, or registering a Catalog entity |

A template is not a standalone shell script. It is a declarative contract consisting of metadata, an input schema, and a sequence of actions. The backend runs the actions installed/registered in the application.

~~~mermaid
flowchart TD
    Dev[Developer] --> UI[Scaffolder UI /create]
    UI --> Cat[(Software Catalog)]
    Cat --> T[Template entity]
    UI -->|Parameters + secrets| API[Scaffolder Backend]
    API --> Task[Task / Workspace]
    Task --> A1[Fetch template files]
    A1 --> A2[Render variables]
    A2 --> A3[Publish to SCM]
    A3 --> A4[Register in Catalog]
    A4 --> Out[Task output / links]
    Out --> Repo[Git repository]
    Out --> Entity[Component in Catalog]
~~~

The Catalog stores and distributes template definitions. The Scaffolder backend executes those definitions. The appearance of a Template entity in the Catalog does not mean its task has run; and a successful task run does not automatically guarantee that all external resources are properly configured if an action only completes part of the work.

## 3. A Template Is an Entity in the Software Catalog

Templates are stored in the Catalog with kind **Template**. The descriptor file is usually named **template.yaml** and uses API version **scaffolder.backstage.io/v1beta3**.

Example minimal structure:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: node-service
  title: Node.js Service
  description: Create a Node.js service following organizational standards
  tags:
    - nodejs
    - service
spec:
  owner: group:default/platform-team
  type: service
  parameters: []
  steps: []
~~~

Important fields:

- **metadata.name:** identifier of the Template entity in the Catalog.
- **metadata.title:** human-readable name displayed to users.
- **metadata.description:** explains what the template creates and when to use it.
- **metadata.tags:** supports searching/categorizing templates.
- **spec.owner:** team responsible for maintaining the template.
- **spec.type:** template type, such as `service`, `website`, or a type standardized by the organization.
- **spec.parameters:** form steps and input data schemas.
- **spec.steps:** backend actions to be executed.
- **spec.output:** links and information displayed after the task completes.

**spec.owner** is critical in operations. When a template fails due to an outdated skeleton, a deprecated action, or changing publish rules, users need to know which team is responsible for updating it.

### 3.1. Adding Templates to the Catalog

Templates can be stored in a centralized repository and `template.yaml` registered via a Catalog location:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/platform-templates/blob/main/templates/node-service/template.yaml
      rules:
        - allow: [Template]
~~~

The **allow: [Template]** rule permits the Catalog to ingest `Template` entities from this location. If the organization's rules do not allow kind `Template`, the file may exist in Git but will not appear in the Scaffolder template list.

Ways to bring templates into the Catalog include:

- Static locations in `app-config.yaml`.
- Registering a location via Catalog Import.
- Discovery providers or dedicated integrations to find templates based on organizational conventions.

After adding or editing a template at a location, the Catalog must refresh the location to load the new version. If the UI still shows the old form, check the refresh and processing status of the location.

### 3.2. Separating the Template Definition and Skeleton

A common repository structure:

~~~text
platform-templates/
└── templates/
    └── node-service/
        ├── template.yaml
        └── skeleton/
            ├── catalog-info.yaml
            ├── package.json
            ├── src/
            │   └── index.ts
            ├── tests/
            ├── Dockerfile
            ├── .github/
            │   └── workflows/
            │       └── ci.yaml
            └── mkdocs.yml
~~~

**template.yaml** describes the form and actions; **skeleton/** contains the files that will be copied/rendered to create the project. Separating the two parts helps the platform team intentionally update forms and sample code while reviewing changes in Git.

## 4. The Self-Service Workflow from the User's Perspective

The basic experience at **/create** typically consists of these steps:

1. **Discover:** the user opens the template list, searches by name/tag/type, and reads descriptions.
2. **Choose:** selects the template matching the service type or use case.
3. **Fill in:** enters parameters in the wizard, such as service name, owner, description, repository, language, or environment.
4. **Review:** double-checks the information before running.
5. **Create:** the frontend sends a request to create a task to the Scaffolder backend.
6. **Execute:** the backend runs actions sequentially and displays progress/logs.
7. **Result:** the completion page provides links to the repository, Catalog entity, or created resources.
8. **Operate:** the development team continues working on the repository and configured DevOps tools.

~~~mermaid
flowchart LR
    A[Select template] --> B[Enter parameters]
    B --> C[Review]
    C --> D{Confirm?}
    D -->|Back| B
    D -->|Create| E[Create task]
    E --> F[Run actions]
    F --> G{Task status}
    G -->|Completed| H[Repository + Catalog links]
    G -->|Failed| I[Inspect logs / fix / rerun]
    G -->|Cancelled| J[Check completed side effects]
~~~

The Review page helps catch mistakes in repository names, owners, or configurations before any side effects occur. However, review does not replace backend validation: requests can be sent directly via API, so the backend must still validate inputs and permissions.

## 5. spec.parameters: Designing Validated Forms

**spec.parameters** defines the fields users fill in. Each element in the array is a wizard step and uses JSON Schema to define data types, required fields, enums, constraints, and nested structures.

Example:

~~~yaml
spec:
  parameters:
    - title: Service information
      description: Declare service identity and responsibility
      required:
        - name
        - owner
      properties:
        name:
          title: Service name
          type: string
          minLength: 3
          maxLength: 40
          pattern: '^[a-z0-9]+(-[a-z0-9]+)*$'
          description: Unique name using lowercase letters and hyphens
        description:
          title: Description
          type: string
          maxLength: 200
        owner:
          title: Owning team
          type: string
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              kind: Group
    - title: Technology and repository
      required:
        - language
        - repoUrl
      properties:
        language:
          title: Language
          type: string
          enum:
            - TypeScript
            - Java
            - Go
        repoUrl:
          title: Repository
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
~~~

Here, users do not need to manually type an entity reference for the owner or guess the repository URL format. **OwnerPicker** lets them pick a Group from the Catalog; **RepoUrlPicker** helps select supported SCM hosts and repository locations.

### 5.1. Single-Step Form or Multi-Step Form?

You can declare one large object in a single form or multiple items in `parameters` to split the wizard into steps.

Split the form when:

- There are distinct groups of information such as service metadata, repository, and deployment.
- Users need to understand the purpose of each section before entering data.
- Certain fields only need to appear when a specific option is selected.
- The form is too long and difficult to review.

Avoid breaking forms into too many tiny steps that force users to repeatedly click Next/Back. Each step should have a clear purpose.

### 5.2. Using ui:field and ui:options

JSON Schema describes the data; **ui:*** properties control how the form is rendered.

| Field extension | Purpose |
| --- | --- |
| **OwnerPicker** | Select a User or Group from the Catalog |
| **RepoUrlPicker** | Select host, owner/project, and repository |
| **RepoBranchPicker** | Select a branch from a repository |
| **EntityPicker** | Select an entity by kind/filter |
| **Secret** | Enter a sensitive value as a secret field |

Field extensions can be constrained using `ui:options`. For instance, `RepoUrlPicker` can use `allowedHosts`, `allowedOwners`, and `allowedRepos` to restrict publish targets. Allowed hosts must match the SCM integrations configured in the application.

### 5.3. Displaying Conditional Input Steps

When a user selects a cloud provider, the form can show configuration specific to that provider:

~~~yaml
spec:
  parameters:
    - title: Select platform
      required:
        - cloudProvider
      properties:
        cloudProvider:
          type: string
          enum: [AWS, GCP, Azure]

    - title: AWS Configuration
      when: ${{ parameters.cloudProvider === 'AWS' }}
      properties:
        awsRegion:
          type: string
          title: AWS Region

    - title: GCP Configuration
      when: ${{ parameters.cloudProvider === 'GCP' }}
      properties:
        gcpProjectId:
          type: string
          title: GCP Project ID

    - title: Azure Configuration
      when: ${{ parameters.cloudProvider === 'Azure' }}
      properties:
        azureSubscriptionId:
          type: string
          title: Azure Subscription ID
~~~

**when** controls the visibility and validation of parameter steps. It differs from **if** in `spec.steps`: `when` determines which form step the user sees; `if` determines whether the backend executes an action step.

Fields used in `when` should be validated in an earlier unconditional step. If the branching field is not validated, users might skip a configuration step that the backend needs.

### 5.4. Validation and Form Experience

JSON Schema supports constraints such as:

- **required:** mandatory input.
- **type:** `string`, `number`, `boolean`, `array`, or `object`.
- **enum:** list of allowed values.
- **minLength, maxLength, pattern:** string constraints.
- **minimum, maximum:** numeric constraints.
- **items:** schema for each array element.

Validation helps reduce user input errors, but actions still must check business conditions before calling external systems. For example, `pattern` can ensure a repository name has valid syntax, but it cannot prove the repository does not already exist or that the user has permission to create it.

## 6. spec.steps: Turning Input into an Executable Workflow

**spec.steps** is a list of actions run sequentially in the Scaffolder backend. Each step typically has:

- **id:** unique step identifier within the template.
- **name:** display name shown to the user.
- **action:** ID of an action registered in the backend.
- **input:** data passed into the action.
- **if:** condition to skip or execute the step.
- **each:** repeat a step over a list of items.

Example:

~~~yaml
spec:
  steps:
    - id: fetchBase
      name: Fetch skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          description: ${{ parameters.description }}
          owner: ${{ parameters.owner }}

    - id: publish
      name: Create repository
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

The first step renders the skeleton into the task workspace. The `publish` step takes the rendered files from the workspace to create the repository. The third step uses the `publish` step's output to register the Component. Chaining outputs lets a template describe an end-to-end data flow without requiring users to manually copy URLs across screens.

### 6.1. Common Expression Contexts

Scaffolder uses **${{ ... }}** expressions in templates:

| Context | Purpose | Example |
| --- | --- | --- |
| **parameters** | Values entered by the user | `${{ parameters.name }}` |
| **steps** | Output from an already executed action | `${{ steps.publish.output.remoteUrl }}` |
| **secrets** | Secrets passed to the task | `${{ secrets.apiToken }}` |
| **environment.parameters** | Default values provided by the environment | `${{ environment.parameters.region }}` |
| **environment.secrets** | Centrally configured secrets on the backend | `${{ environment.secrets.GITHUB_TOKEN }}` |
| **each** | Current value in a step using `each` | `${{ each.value }}` |

In the `fetch:template` action, data passed into `values` is used to render skeleton files. Not every context is available everywhere; use only the contexts supported by the action/template.

### 6.2. Conditional Execution and Repeating Steps

Example of running a deploy step only when the user enables deployment:

~~~yaml
steps:
  - id: deploy
    name: Deploy service
    if: ${{ parameters.enableDeployment }}
    action: acme:deployService
    input:
      componentName: ${{ parameters.name }}
      environment: ${{ parameters.environment }}
~~~

With `each`, the same action can run for multiple items:

~~~yaml
steps:
  - id: createDocs
    name: Create documentation for each module
    each: ${{ parameters.modules }}
    action: acme:createModuleDocs
    input:
      moduleName: ${{ each.value }}
~~~

Do not use `each` to trigger a large chain of side effects without controls. Consider limiting the item count, retry behavior, and how to handle failure of a single item.

### 6.3. Naming Steps and Actions for Easy Reference

A step's ID is used in output expressions. When naming a step or custom action referenced in expressions, use camelCase. A hyphen in a step ID may be interpreted by the parser as subtraction when using dot notation; if you need to keep hyphenated names, use bracket notation, such as **steps['my-step'].output.value**.

## 7. Built-in Actions and Custom Actions

The Scaffolder backend provides actions for common tasks:

| Group | Common Actions | Role |
| --- | --- | --- |
| Fetch | **fetch:template**, **fetch:plain** | Fetch skeletons, render variables, or copy files |
| Publish SCM | **publish:github**, **publish:gitlab**, and corresponding provider actions | Create repositories or publish content |
| Pull/Merge request | SCM module actions | Open pull requests/merge requests per provider |
| Catalog | **catalog:register** | Register a new entity into the Software Catalog |
| Debug/utility | **debug:log** and utility actions | Support testing or helper operations |
| Infrastructure/Cloud | Actions from integration modules or internal plugins | Provision resources, call cloud/CI/CD APIs |

Several SCM actions live in separate module packages such as:

- GitHub: **@backstage/plugin-scaffolder-backend-module-github**.
- GitLab: **@backstage/plugin-scaffolder-backend-module-gitlab**.
- Azure DevOps: **@backstage/plugin-scaffolder-backend-module-azure**.
- Bitbucket Cloud and Bitbucket Server: corresponding modules.

Action modules must be installed in the backend and registered at startup. Simply writing `action: publish:github` in YAML is not enough if the backend has not installed/registered that action.

Example registering the GitHub module in the New Backend System:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend-module-github'));

backend.start();
~~~

The GitHub module adds the corresponding SCM actions to the Scaffolder backend. Actions for other providers require installing and registering their respective modules according to package documentation.

### 7.1. When Is a Custom Action Needed?

Create a custom action when the workflow needs to:

- Call an internal API that has no existing action.
- Create configurations on a deployment platform or management system.
- Apply organization-specific standardization logic.
- Integrate a quality check or security gate step.
- Record data in another system after a repository is published.

Custom actions should declare input/output schemas, clearly describe side effects, and handle errors understandably. Avoid building a generic action that accepts arbitrary shell commands from templates; doing so turns templates into an uncontrolled code execution mechanism.

### 7.2. Actions Should Be Idempotent

Tasks may be retried or recovered after an incident. An action might have completed its side effect in an external system without being recorded as finished in the task. Upon rerun, the action can be invoked again.

Therefore, custom actions should:

- Use an idempotency key or stable resource identifier.
- Check whether the resource already exists before creating it.
- Distinguish between create, update, and reconcile.
- Avoid creating duplicate repositories, namespaces, or deployments on retry.
- Record sufficient results so subsequent steps can proceed safely.

## 8. End-to-End Example: Creating a Backend Service

Suppose the platform team provides a template for creating a Node.js service with the following requirements:

1. The user enters a name, description, and owner.
2. Selects a GitHub repository.
3. Backstage renders the skeleton.
4. Creates a private repository.
5. Registers `catalog-info.yaml` into the Catalog.
6. Returns links to the repository and Catalog entity.

### 8.1. Template Definition

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: node-backend-service
  title: Node.js Backend Service
  description: Create a backend service following platform standards
  tags:
    - nodejs
    - backend
    - golden-path
spec:
  owner: group:default/platform-team
  type: service

  parameters:
    - title: Service metadata
      required:
        - name
        - owner
      properties:
        name:
          title: Service name
          type: string
          minLength: 3
          maxLength: 40
          pattern: '^[a-z0-9]+(-[a-z0-9]+)*$'
        description:
          title: Description
          type: string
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
      name: Render service skeleton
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
        repoVisibility: private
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
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Open in Catalog
        entityRef: ${{ steps.register.output.entityRef }}
~~~

This example requires the backend to have registered `fetch:template`, `publish:github`, and `catalog:register`; the GitHub integration must also be configured with appropriate permissions. Action names, inputs, and outputs must match the installed module versions.

### 8.2. Skeleton File

The `skeleton/catalog-info.yaml` file:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.name }}
  description: ${{ values.description }}
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
~~~

This file is rendered when `fetch:template` runs. Parameter values must be passed into `input.values`; inside the skeleton, use the `values` context.

### 8.3. Results the User Receives

After the task finishes:

- The repository has been created on GitHub.
- Skeleton files have been rendered according to inputs.
- `catalog-info.yaml` contains the chosen name and owner.
- The Catalog register action returns the entity reference.
- The results page displays links to the repository and to open the Component in the Catalog.

From there, the user continues working in the new repository. Pipelines, TechDocs, or CI/CD plugins can operate based on the configurations prepackaged in the skeleton.

## 9. Secrets, Credentials, and Access Permissions

Templates may need tokens to call SCMs, registries, clouds, or internal systems. Secrets should not be placed in ordinary parameters or written into published files.

### 9.1. User-Provided Secrets

You can use the `Secret` field:

~~~yaml
parameters:
  - title: Registry credentials
    required:
      - registryToken
    properties:
      registryToken:
        title: Registry token
        type: string
        ui:field: Secret

steps:
  - id: publishImage
    action: acme:publishImage
    input:
      token: ${{ secrets.registryToken }}
~~~

Secrets are referenced via `secrets.*`, not `parameters.*`. A secret field prevents the value from being displayed as plaintext on the form; the backend action is where the credential is actually consumed.

### 9.2. Centrally Configured Secrets

For shared service credentials, you can configure `scaffolder.defaultEnvironment`:

~~~yaml
scaffolder:
  defaultEnvironment:
    parameters:
      organizationName: acme
      defaultRegistry: registry.acme.example
    secrets:
      GITHUB_TOKEN: ${GITHUB_TOKEN}
      REGISTRY_TOKEN: ${REGISTRY_TOKEN}
~~~

The template reads them as:

~~~yaml
steps:
  - id: publish
    action: acme:publishPackage
    input:
      registry: ${{ environment.parameters.defaultRegistry }}
      token: ${{ environment.secrets.REGISTRY_TOKEN }}
~~~

Default parameters are separated from user inputs to avoid naming collisions. Default secrets exist only during backend action execution; they do not appear in frontend forms. Backstage automatically masks secrets in logs via supported mechanisms, though actions must still avoid writing tokens into outputs, files, or error messages.

### 9.3. Distinguishing Service Credentials from User Credentials

A template can publish using the Backstage integration's credential or a credential provided by the logged-in user. This choice affects auditing and repository ownership.

| Approach | Characteristics | When Suitable |
| --- | --- | --- |
| **Integration/service credential** | Tasks run with the service's or App installation's permissions | The platform team manages repositories under centralized policies |
| **User-provided SCM credential** | Tasks run with the logged-in user's permissions | The organization wants repositories created under personal permissions and identity |

Backstage supports configuring **scaffolder.requireScmUserCredentials: true** so supported built-in SCM actions require a user-provided token. This option applies to supported actions; it does not automatically cover every custom action or every SCM reader.

### 9.4. Do Not Confuse Secrets with Permissions

Having a token does not mean a user is allowed to run every template. Permission policies determine who can create tasks, read templates/parameters/steps, or execute actions. The SCM/cloud provider continues to enforce credential permissions when actions call external APIs.

## 10. Protecting Templates and Actions with the Permission Framework

Scaffolder integrates with the Backstage Permission Framework. Access can be controlled at multiple levels:

| Permission scope | What to Control |
| --- | --- |
| Task creation | Who is allowed to launch a template |
| Task read/list | Who can view tasks, logs, and task events |
| Task cancel/retry | Who can cancel or retry tasks |
| Template parameter read | Who can view input fields |
| Template step read | Who can view execution steps |
| Action execute | Who can invoke specific actions |
| Template dry run | Who can submit inline templates for testing |

Tags can be attached to parameters or steps:

~~~yaml
parameters:
  - title: General information
    properties:
      name:
        type: string

  - title: Sensitive configuration
    backstage:permissions:
      tags:
        - restricted
    properties:
      productionAccount:
        type: string

steps:
  - id: deployProduction
    name: Deploy production
    action: acme:deployProduction
    backstage:permissions:
      tags:
        - restricted
    input:
      account: ${{ parameters.productionAccount }}
~~~

Policies can use `templateParameterReadPermission` and `templateStepReadPermission` to restrict content tagged with `restricted`, and use `actionExecutePermission` to restrict sensitive actions. Specific permissions and condition helpers may reside in `/alpha` APIs, so verify against the package version in use.

Do not only control whether users see the Create button. Restrict all of the following:

- Sources allowed to ingest Template entities into the Catalog.
- Who can view templates and sensitive parameters/steps.
- Who can create tasks, read logs, or cancel/retry tasks.
- Which actions can execute and which inputs can be passed to them.
- Which credentials actions use and which external resources they can modify.

A template is a workflow capable of producing side effects. Only load templates from reviewed sources owned by responsible teams.

## 11. Monitoring Tasks, Handling Errors, and Retries

Each template run creates a separate task with a unique ID. The frontend displays the status and logs of each step. Users can open the Task List to view previous runs.

A task typically transitions through these states:

- **open:** the task has been created and is waiting for a worker to process it.
- **processing:** a worker is executing the task.
- **completed:** all required steps have finished.
- **failed:** a step failed and the task stopped.
- **cancelled:** the task was cancelled.

Task events/logs help identify which actions succeeded and which caused errors. When cancelling a task, Scaffolder sends an abort signal; subsequent steps will not run. The current step stops immediately only if the action supports cancellation.

### 11.1. How to Investigate a Failed Task

1. Open task details and identify the last step that ran.
2. Read the failing action's input/output/logs while masking sensitive data.
3. Determine whether the error came from a template expression, input validation, backend action, or external system.
4. Check if side effects already occurred, e.g., the repository was created but Catalog registration failed.
5. Fix the source data or template/action and rerun following the process.

Avoid retrying blindly without knowing what resources earlier actions already created. If publishing the repository succeeded but registering the entity failed, rerunning may fail because the repository already exists.

### 11.2. Start Over and Retry

The Task List page can provide a Start Over action. It creates a new task prefilled with parameters from the previous run so users can review and adjust before running. This is not an automatic rollback of side effects from the old task.

With task recovery, Scaffolder can recover running tasks after a worker restart/crash if configured. When recovery is enabled, already completed steps can be skipped and the task resumes from incomplete steps. Because actions may execute again in certain scenarios, custom actions must be idempotent.

Example configuration:

~~~yaml
scaffolder:
  taskRecovery:
    enabled: true
    staleTimeout:
      seconds: 30
~~~

Task recovery and workspace serialization are related but distinct configurations. If a task needs to preserve its filesystem workspace across restarts, an appropriate workspace provider must be configured; enabling `taskRecovery.enabled` alone does not automatically persist the workspace.

## 12. Testing Templates Before Rollout

Templates are workflows capable of creating repositories, modifying configurations, and calling external systems. Forms and actions should be tested before broad release.

### 12.1. Template Editor

Scaffolder includes a Template Editor at the default path **/create/edit**. This tool supports:

- Loading a local template directory to edit and preview.
- Testing forms using sample data or templates in the Catalog.
- Viewing installed custom field extensions.
- Running a dry-run and inspecting resulting files alongside action logs.

Changes made in the form editor are not automatically saved back to the template in the Catalog; source files must be updated after testing.

### 12.2. Layered Verification

| Layer | Checks |
| --- | --- |
| Metadata | Valid Template entity with owner and clear description |
| Parameters | `required`, `type`, `enum`, `pattern`, conditional steps, and field pickers |
| Rendering | Skeleton files render properly with no unintended placeholders remaining |
| Actions | Action IDs are registered and inputs/outputs match schemas |
| SCM | Host, owner, repository visibility, and credentials are valid |
| Catalog | `catalog-info.yaml` is valid and the register action returns an entity ref |
| Permissions | Authorized users can run; unauthorized users are denied |
| Failure path | Mid-run failures produce clear logs and do not create duplicates on retry |
| Secrets | Never appear in frontend, output, repository, or logs |

### 12.3. Testing Custom Actions

Custom actions should have tests for:

- Valid inputs and invalid inputs.
- Missing/expired credentials or insufficient permissions.
- External API errors, timeouts, or rate limits.
- Side effects succeeding while result-saving fails.
- Retries and repeated action invocations.
- Task cancellation while the action is running, if the action supports abort signals.
- Outputs conforming to schema and containing no secrets.

## 13. Governing Software Templates in the Enterprise

As the number of templates grows, the platform team needs to manage them like internal products:

### 13.1. Categorizing Templates

- **Golden path:** recommended workflow for most new services.
- **Specialized path:** templates for specific workloads such as workers, frontends, data pipelines, or event consumers.
- **Migration/update template:** updates configurations or shared standards for existing repositories.
- **Operational template:** performs a controlled operational task.

`spec.type` and `tags` should accurately reflect the purpose so users can find the right template.

### 13.2. Ownership and Lifecycle

Every template needs a clear owner, source repository, issue reporting channel, and maintainers responsible for upgrades. When new standards emerge, the owning team decides which templates get updated, which remain for compatibility, and which are retired.

Do not let unmaintained templates continue scaffolding services with outdated standards. Document support status and guide users to replacement templates.

### 13.3. Tracking Effectiveness

You can track:

- Execution counts per template.
- Completed/failed/cancelled task rates.
- Steps that frequently fail.
- Time from task creation to completion.
- Number of repositories/Components created.
- Proportion of new services with complete owner, TechDocs, CI, and metadata.
- Frequency of manual support needed after running a template.

Scaffolder audit events help record actions such as fetching templates, listing actions, creating/listing/getting/cancelling/retrying tasks, streaming logs, and executing tasks. Audit data aids investigations and usage measurement; follow organizational data retention and privacy policies.

## 14. Common Errors and Troubleshooting

| Symptom | Common Cause | What to Check |
| --- | --- | --- |
| Template does not appear at `/create` | Location not registered/refreshed or Catalog rule disallows `Template` | Check location, rules, and processing status |
| Template shows outdated version | Location not refreshed after editing file | Refresh location and verify new entity |
| Form does not display fields | Invalid JSON Schema, `properties`, `required`, or unregistered custom field | Check template schema and field extensions |
| Repo picker has no hosts | SCM integration not configured or wrong `allowedHosts` | Match `integrations.*` with `ui:options` |
| Step does not run | `if` evaluates to false, action ID unregistered, or previous step failed | Check task events and action registry |
| Cannot read parameter | Wrong context or field hidden by `when` | Check `parameters`, `secrets`, `environment`, and conditions |
| Publish failed | Token lacks permissions, wrong host, or repository already exists | Check SCM integration/credentials and repository state |
| Catalog register failed | Wrong content URL or `catalogInfoPath` | Check publish output and metadata file |
| Rerun creates duplicate resources | Action is not idempotent | Check existing resources and design retry logic |
| Secret appears in logs/files | Action writes sensitive value to output or workspace | Fix action, reduce logging, and rotate exposed secret |
| User cannot view task | `task read/list` permission restricted by owner | Check policies and task ownership |

## 15. Workflow for Building a Golden Path

The platform team can follow this sequence when building a new template:

1. **Choose the use case:** identify the type of service or resource the template will create.
2. **Define standards:** agree on naming, owner, lifecycle, repository layout, CI, security, and TechDocs.
3. **Prepare the skeleton:** create reusable sample files and configurations.
4. **Design parameters:** ask users only for decisions they actually need to make; provide organizational defaults automatically.
5. **Design steps:** break actions into observable, retryable, and verifiable steps.
6. **Choose credentials:** decide whether tasks use an integration/service identity or user-provided credentials.
7. **Set permissions:** restrict who can use templates, view sensitive inputs, and run actions with side effects.
8. **Dry-run and test:** test the form, rendered files, publish/register, failures, and retries.
9. **Register in Catalog:** add the location and verify owner and description.
10. **Monitor post-release:** measure task success/failure, gather feedback, and update the template according to platform standards.

A golden path is not a template with lots of steps. It is the shortest workflow that still produces a safe, operable result aligned with shared standards.

## 16. Practical Exercises

### Exercise A — Analyzing the Self-Service Lifecycle

An engineer needs to create `orders-api`. The portal has a Node.js service template.

Requirements:

1. Describe the steps the user goes through from `/create` to the results page.
2. Distinguish the responsibilities of the Catalog, Scaffolder frontend, and Scaffolder backend.
3. Identify when the repository is created and when the Component appears in the Catalog.
4. If publish succeeds but register fails, where should you investigate?

### Exercise B — Designing Parameters and Steps

Design a template to create a backend service with the following inputs:

- Service name and description.
- Owner as a Group.
- Language: Java or TypeScript.
- Repository URL.
- Whether to deploy to staging.

Requirements:

1. Write `spec.parameters` using JSON Schema.
2. Use `OwnerPicker` and `RepoUrlPicker`.
3. Use `when` to show additional configuration only when Java is selected.
4. Use `if` to skip the deploy step when the user does not choose staging.
5. Write `spec.steps` including fetch, publish, and register.

### Exercise C — Managing Secrets and Credentials

A template needs to create a repository and push an image to an internal registry.

Requirements:

1. Distinguish GitHub integration credentials from registry secrets.
2. Decide which secret should be user-entered and which should be centrally configured.
3. Explain how to reference `secrets.*` and `environment.secrets.*`.
4. List places where secrets must never be written.
5. Propose permissions so only the Platform group can run the production publish step.

### Exercise D — Handling Failed Tasks

A task created a repository but failed at the Catalog register step. The user selected Start Over and the new task reported that the repository already exists.

Requirements:

1. Explain why Start Over creates a new task without rolling back the old repository.
2. Identify which output from the publish step can be used to continue from that point.
3. Propose ways to make publish/register actions idempotent.
4. Describe how to use task logs to determine which side effects occurred.

### Exercise E — Template Governance

The platform team has 20 templates, of which 5 no longer have an owner and 3 frequently fail during publish.

Requirements:

1. Propose required metadata and ownership for each template.
2. Identify metrics that should be tracked.
3. Propose a process to deprecate or replace templates.
4. Explain the role of audit events in incident investigation and usage evaluation.

## 17. Key Takeaways

Software Templates turn software creation into a repeatable self-service offering. The **Template entity** defines the workflow in the Catalog; **parameters** generate validated forms; **steps/actions** perform the backend work; the **task** records progress and results; and **output** directs users to the newly created repository and resources.

A template's value lies in standardization and long-term operability. Design golden paths with minimal inputs, testable and safely retryable actions, properly scoped credentials, clear permissions, accountable owners, and auditable task logs. When well maintained, Software Templates make the developer portal the true starting point for software development.

## Official References

- [Software Templates Overview](https://backstage.io/docs/features/software-templates/)
- [Adding your own Templates](https://backstage.io/docs/features/software-templates/adding-templates/)
- [Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/)
- [Built-in Scaffolder Actions](https://backstage.io/docs/features/software-templates/builtin-actions/)
- [Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/)
- [Scaffolder Audit Events](https://backstage.io/docs/features/software-templates/audit-events/)
- [Scaffolder API](https://backstage.io/docs/features/software-templates/api/scaffolder/)
