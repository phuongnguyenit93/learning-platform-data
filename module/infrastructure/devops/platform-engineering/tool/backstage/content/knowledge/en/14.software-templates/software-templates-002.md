# Distinguishing Template Entities, Code Skeletons, and Created Tasks

## Learning Objectives

After completing this lesson in the **Software Templates** chapter of **DEVOPS_BACKSTAGE**, you will be able to:

1. Distinguish a Template entity in the Software Catalog, a source code skeleton, and an execution task created by Scaffolder.
2. Read the structure of a Template descriptor and understand the roles of `metadata`, `parameters`, `steps`, and `output`.
3. Trace data from user-entered form fields into actions and files generated from the skeleton.
4. Explain how a task executes actions to create a repository, register a Component, and return result links.
5. Identify the artifacts that exist before, during, and after a template run.
6. Investigate issues such as missing templates, unrendered files, missing actions, failed tasks, or Components not appearing in the Catalog.
7. Design reusable, testable templates that handle credentials safely and fit organizational self-service workflows.

## 1. Why Distinguish These Three Concepts?

In Backstage, Software Templates help the platform team package software initialization workflows into a self-service experience. A developer can select a Java service template, enter a name, owner, repository, and environment, and let Scaffolder generate the source code, publish it to Git, and register the Component in the Software Catalog.

When learning this feature, three concepts are often loosely grouped together as "the template":

- **Template entity:** the template definition registered in the Software Catalog. It describes the input form and the steps to run.
- **Code skeleton:** the directory containing sample files and placeholder content that Scaffolder copies and renders to generate the initial source code.
- **Scaffolder task:** a specific execution instance of a Template entity. The task runs steps/actions, records logs, and stores the status and results of that run.

After a task succeeds, the organization may have a new repository and a Component entity registered in the Catalog. These outputs are also separate objects—not the Template entity or the task itself.

Imagine a Template named **Java Spring Boot Service** registered once. Every time a developer creates a new service from that template, Scaffolder creates a new task. The task fetches the skeleton, replaces placeholders with user inputs, creates a repository, and registers a Component. One Template can be executed many times to create many services.

## 2. Distinguishing Objects in a Workflow

| Object | Nature | Where It Exists | Lifecycle |
| --- | --- | --- | --- |
| Template entity | Structured definition, kind `Template` | Software Catalog | Exists and updates according to its descriptor source |
| Template descriptor | YAML file describing the Template entity | Repository or location read by the Catalog | Changes via Git/review and Catalog refresh |
| Code skeleton | Sample files/folders with placeholders | Same template repository or referenced source | Read when a task runs |
| Step | A declared step in `spec.steps` | Template descriptor | Executed per task |
| Action | Handler performing a specific operation | Built-in action or installed backend module | Runs inside a task |
| Scaffolder task | One execution of a template | Scaffolder backend/task store | Has its own status, logs, ID, and results |
| Workspace | Temporary working directory for a task | Backend execution environment | Used while the task executes |
| Created repository | Source code after skeleton rendering and publishing | GitHub/GitLab/Azure DevOps... | Exists independently after the task finishes |
| Component entity | Software entity registered from the generated `catalog-info.yaml` | Software Catalog | Ingested and managed by the Catalog via its location |
| Task output | Links or summary content displayed after execution | Task result/UI | Tied to the specific run |

### 2.1. A Template Entity Is a Reusable Blueprint

A Template entity typically has an entity reference like:

~~~text
template:default/java-service
~~~

It specifies the template's name, who maintains it, what kind of Component it creates, what input data users must provide, and what steps the backend will execute. The Template entity is not a copy of the generated repository.

### 2.2. A Skeleton Is the Raw Material for Source Code

A skeleton is a directory tree containing files to be placed into the workspace. For example:

~~~text
template/
  catalog-info.yaml
  package.json
  README.md
  Dockerfile
  src/
    main/
      java/
        com/acme/Application.java
~~~

Files can contain placeholders such as service name, owner, package name, or runtime configuration. When the `fetch:template` action runs, Scaffolder retrieves the files, renders the values, and writes the results into the task workspace.

The skeleton is not an entity in the Catalog. The Catalog does not display each Java file or Dockerfile as a Template; it displays the Template entity described in `template.yaml`.

### 2.3. A Task Is a Single Run, Not the Definition

Every time a user submits the form and clicks Create, Scaffolder creates a task with its own ID. The task executes the Template entity's steps using the specific set of parameters for that run.

A task may be waiting, processing, completed, failed, or cancelled. The UI and Task API allow monitoring logs, inspecting details, cancelling, or retrying depending on the Scaffolder version's capabilities.

Running a task does not modify the template definition. Editing a Template entity does not alter tasks that already completed earlier.

## 3. Overall Architecture: From Template to New Component

~~~mermaid
flowchart TD
    SRC["Repository containing template.yaml and skeleton"] --> CAT["Software Catalog"]
    CAT --> TE["Template entity<br/>template:default/java-service"]
    TE --> UI["Scaffolder UI<br/>/create"]
    USER["Developer enters parameters"] --> UI
    UI --> TASK["Create Scaffolder task<br/>unique task ID"]
    TASK --> WS["Task workspace"]
    TE --> STEPS["spec.steps"]
    STEPS --> ACT["Actions"]
    ACT --> WS
    WS --> SK["fetch:template<br/>render skeleton"]
    SK --> PUB["publish:github / publish:gitlab"]
    PUB --> REPO["New repository"]
    REPO --> REG["catalog:register"]
    REG --> COMP["New Component entity"]
    COMP --> CAT
    TASK --> OUT["Task output<br/>repository link + Catalog link"]
~~~

The process consists of two connected flows:

1. **Template management flow:** the repository containing the template descriptor and skeleton is registered in the Catalog. The Catalog creates a Template entity for Scaffolder to display.
2. **Execution flow:** a user selects the Template entity, enters parameters, and Scaffolder creates a task, runs actions, publishes the code, and registers a new Component.

The second flow can run multiple times from the same Template entity. Each run has its own task ID and can create a different repository and Component.

## 4. Structure of a Template Repository

A template repository is commonly organized as follows:

~~~text
backstage-templates/
  templates/
    java-service/
      template.yaml
      template/
        catalog-info.yaml
        README.md
        pom.xml
        Dockerfile
        .github/
          workflows/
            ci.yaml
        src/
          main/
            java/
              com/acme/Application.java
    node-service/
      template.yaml
      template/
        catalog-info.yaml
        package.json
        src/
          index.ts
~~~

In this example:

- `templates/java-service/template.yaml` is the descriptor of the Java Service Template entity.
- `templates/java-service/template/` is the skeleton of the generated Java service.
- `templates/node-service/template.yaml` is another Template entity.
- `templates/node-service/template/` is the corresponding skeleton for the Node Service.

The directory name `template/` is merely an organizational convention. Another name can be used as long as the path in the `fetch:template` action points to the skeleton directory.

### 4.1. Do Not Confuse template.yaml with catalog-info.yaml

These two files have distinct roles:

| File | Description | Related Entity |
| --- | --- | --- |
| `template.yaml` | Declares the form, steps/actions, and output of the template | `Template` |
| `template/catalog-info.yaml` | Descriptor rendered to describe the newly created service | `Component` |

`template.yaml` typically has `apiVersion: scaffolder.backstage.io/v1beta3` and `kind: Template`. The generated `catalog-info.yaml` file typically has `apiVersion: backstage.io/v1alpha1` and `kind: Component`.

When the Catalog ingests `template.yaml`, it creates a `Template` entity for Scaffolder to display. When the task finishes and `catalog:register` registers the `catalog-info.yaml` published in the new repository, the Catalog creates a `Component` entity. These are two different entity references.

## 5. Template Entity: Reading Definitions and Metadata

A Template entity is an entity in the Software Catalog. Example:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: java-service
  title: Java Spring Boot Service
  description: Create a Spring Boot service following organizational standards
  tags:
    - java
    - spring-boot
    - backend
spec:
  owner: group:default/platform
  type: service
  parameters:
    - title: Service information
      required:
        - name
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
          title: Owning group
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
          title: Target repository
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
            allowedOwners:
              - acme
  steps:
    - id: fetchBase
      name: Fetch skeleton and render files
      action: fetch:template
      input:
        url: ./template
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
~~~

This is an illustrative example following the Template v1beta3 schema used by Scaffolder documentation. Verify the schema against your project's Backstage version before deploying to production.

### 5.1. metadata Describes the Template Entity

Commonly used metadata fields:

- `name`: stable identifier of the Template within its namespace.
- `title`: display name shown to developers.
- `description`: purpose and type of artifact generated.
- `tags`: labels aiding template search or grouping.
- `annotations`: additional metadata if required by plugins or internal conventions.

For example, the Template has entity reference `template:default/java-service`. If `metadata.name` is changed, the entity reference changes, which may impact references or automations relying on the old name.

### 5.2. spec.owner and spec.type

`spec.owner` identifies the Group or User responsible for maintaining the Template. This is the owner of the Template entity itself, not the owner of the Component to be generated.

`spec.type` describes the kind of Component the template produces, such as `service`, `website`, or `library`. This value helps the organization categorize templates; the taxonomy should align with the `spec.type` of generated Components.

The owner of the Template and the owner of the Component can differ:

- The Template owner may be Platform.
- The Component owner chosen by the user is Payments.
- Platform is responsible for maintaining the service creation workflow.
- Payments is responsible for developing and operating the created service.

### 5.3. spec.parameters: User-Entered Data

`parameters` is a JSON Schema used by Scaffolder to build the frontend form. It can be split into multiple input steps.

Examples:

- Service name and description.
- Owner Group.
- Repository host/organization/name.
- Runtime or language.
- Database, cache, and observability options.
- Deployment environment.

Properties such as `required`, `type`, `enum`, `pattern`, `minimum`, `maximum`, and `format` help validate inputs. `ui:field` and `ui:options` select specialized UI controls like `OwnerPicker` or `RepoUrlPicker`.

Form parameters are solely an interface for gathering inputs. The backend still needs to validate data and execution permissions within actions; never treat values submitted by the frontend as unconditionally trustworthy.

### 5.4. spec.steps: Sequence of Backend Actions

`steps` is the list of steps Scaffolder executes. Each step typically contains:

- `id`: unique name within the Template, used to reference step outputs.
- `name`: label displayed in the task UI.
- `action`: ID of an action registered in the backend.
- `input`: data passed to the action.
- `if`: condition to skip or run the step.
- `each`: run the same step multiple times over a dataset.

A Template can call built-in actions such as `fetch:template`, `fetch:plain`, `publish:github`, `publish:gitlab`, and `catalog:register`. Some actions require installing the corresponding backend module before the Template can use them.

### 5.5. spec.output: Results Displayed After the Task

`output` defines the links or content the UI shows after the task completes.

Examples:

- Link to the newly created repository.
- Link to the Component in the Catalog.
- Link to the CI pipeline.
- Summary of the service name and owner.

Output typically pulls values from `parameters` or step outputs. It is neither the skeleton nor the task record; it is the result section defined by the Template to display to the runner.

## 6. Code Skeleton: Sample Files Rendered into Source Code

The skeleton is the file tree used as input for the `fetch:template` action. This is where the platform team places standardized content every generated service needs.

Example:

~~~text
template/
  catalog-info.yaml
  README.md
  pom.xml
  Dockerfile
  .github/
    workflows/
      ci.yaml
  src/
    main/
      java/
        com/acme/Application.java
~~~

Skeleton files can contain static content such as folder structures, dependencies, pipelines, and logging conventions. Values that vary per service are represented using placeholders.

### 6.1. Example catalog-info.yaml in the Skeleton

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.name }}
  description: ${{ values.description }}
  annotations:
    github.com/project-slug: acme/${{ values.name }}
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
~~~

When the task runs, `fetch:template` receives values from `input.values` and renders the file. Suppose the user enters:

~~~yaml
name: payment-api
description: Payment processing API
owner: group:default/payments
~~~

The generated file will contain:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: Payment processing API
  annotations:
    github.com/project-slug: acme/payment-api
spec:
  type: service
  lifecycle: experimental
  owner: group:default/payments
~~~

This is the Component descriptor created in the target repository. It is no longer a Template descriptor.

### 6.2. Two Different Expression Contexts

Distinguish expressions in `template.yaml` from expressions in the skeleton:

| Location | Syntax | Meaning |
| --- | --- | --- |
| `template.yaml`, parameters/steps/output | `${{ parameters.name }}` | Reads user-entered form data |
| `template.yaml`, output of a previous step | `${{ steps.publish.output.remoteUrl }}` | Reads action result |
| `template.yaml`, secret parameter | `${{ secrets.token }}` | Reads a protected secret |
| Skeleton rendered by `fetch:template` | `${{ values.name }}` | Reads a value passed into `input.values` |

Example in `template.yaml`:

~~~yaml
steps:
  - id: fetchBase
    action: fetch:template
    input:
      url: ./template
      values:
        name: ${{ parameters.name }}
~~~

In `README.md` inside the skeleton:

~~~markdown
# ${{ values.name }}

${{ values.description }}

Owner: ${{ values.owner }}
~~~

If `parameters.name` is used directly in the skeleton, the file may not render as intended because the skeleton receives the `values` context. Conversely, `values.name` is not form data to reference directly in `template.yaml`.

### 6.3. Conditionals and Loops in the Skeleton

Nunjucks-compatible templating can generate conditional content:

~~~yaml
{% if values.enableDatabase %}
spring:
  datasource:
    url: ${DATABASE_URL}
{% endif %}
~~~

Loops can be used for lists of modules or dependencies if template conventions allow. Keep skeleton logic simple, readable, and easy to test. Complex business logic, external system access, or resource provisioning should live in appropriate actions.

### 6.4. Skeletons Do Not Have to Be Only a Local Directory

The `fetch:template` action can read from configured and permitted sources. In the common example, `url: ./template` references a skeleton directory relative to the Template descriptor's location. Other supported sources may be used if the backend `UrlReader` and read rules permit them.

When using remote sources, verify host integrations, read permissions, and `backend.reading.allow` rules. Do not arbitrarily widen the list of allowed read hosts.

## 7. Scaffolder Task: A Specific Execution Run

When a user selects a Template on the `/create` page, the frontend displays the form based on `spec.parameters`. After entering data and confirming on the Review page, the user clicks Create. The Scaffolder backend creates a new task.

A task can be thought of as an execution record containing:

- Task ID for tracing the run.
- Template used.
- Submitted parameters and secrets passed through Scaffolder's protection mechanism; never treat secrets as public log/output data.
- Steps and actions executed.
- Execution status.
- Progress logs/events.
- Results and outputs upon completion.

One Template entity can spawn many tasks:

~~~mermaid
flowchart TD
    T["Template entity<br/>java-service"]
    T --> A["Task #101<br/>payment-api"]
    T --> B["Task #102<br/>order-api"]
    T --> C["Task #103<br/>inventory-api"]
    A --> RA["Repository payment-api"]
    B --> RB["Repository order-api"]
    C --> RC["Repository inventory-api"]
    A --> CA["Component payment-api"]
    B --> CB["Component order-api"]
    C --> CC["Component inventory-api"]
~~~

The Template entity is the shared definition; tasks #101, #102, and #103 are three independent executions with separate parameters and results.

### 7.1. Task Workspace

Scaffolder executes actions inside the task's workspace. `fetch:template` typically creates files in the workspace; the publish action reads files from the workspace to create the repository.

The workspace is a working area in the backend—not the original skeleton directory and not the final repository. It exists so actions can exchange files during a single run.

### 7.2. How Are Step and Action Different?

- **Step** is an entry in `spec.steps`, specifying order, name, condition, and which action to call.
- **Action** is the execution logic registered by the backend with an ID, input/output schema, and handler.

Example:

~~~yaml
steps:
  - id: publish
    name: Publish to GitHub
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
~~~

`publish` is the step ID; `publish:github` is the action ID. This step invokes the action installed in the backend and passes `repoUrl` as input.

If a Template calls an action that the backend has not registered, the task will fail at that step with an error indicating the action does not exist or is unsupported.

### 7.3. Passing Step Outputs to Subsequent Steps

An action can emit data for later steps to use. For example, `publish:github` returns `repoContentsUrl`:

~~~yaml
steps:
  - id: publish
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
  - id: register
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
~~~

The `register` step uses the output of `publish` to register the descriptor in the newly created repository. Thus, the task coordinates the sequence of actions and passes results between them.

### 7.4. Task Logs, Cancel, and Retry

The Scaffolder UI lets users track progress, view logs of failed steps, and cancel running tasks. On cancel, Scaffolder sends an abort signal; the current step stops immediately only if the action supports cancellation. Subsequent steps will not proceed under cancellation.

The Task API supports operations such as listing tasks, retrieving details by ID, cancelling tasks, retrying, and reading task events/logs. The task list can be filtered by ownership or status.

Distinguish two common operations:

- **Retry:** restarts the task from the failure point according to the capabilities of the Task API/version in use.
- **Start Over:** from the task list UI, creates a new execution pre-populated with previously entered parameters; users can edit inputs before running again.

When an action already created a repository or external resource before the task failed, retrying may encounter an already-existing resource. Integrated actions should be idempotent or check resource state before re-creating.

## 8. After the Task: New Repository and Component

A service creation workflow typically yields at least three results:

1. A repository containing source code rendered from the skeleton.
2. A Component entity ingested by the Catalog from `catalog-info.yaml`.
3. Task output containing links for the user to open the repository and Component.

Example new repository:

~~~text
payment-api/
  catalog-info.yaml
  README.md
  pom.xml
  Dockerfile
  .github/
    workflows/
      ci.yaml
  src/
    main/
      java/
        com/acme/Application.java
~~~

The `catalog-info.yaml` file in the repository is the Component's descriptor. When `catalog:register` runs, the Catalog takes that file's location and creates or updates the corresponding Component entity.

The new entity may have reference:

~~~text
component:default/payment-api
~~~

While the original Template entity remains:

~~~text
template:default/java-service
~~~

The task has its own ID, such as a UUID assigned by Scaffolder. These three identifiers answer three different questions:

- Template ref: which workflow did the user select?
- Task ID: which specific run produced the result?
- Component ref: which software entity was registered in the Catalog?

### 8.1. A Component Is Not Automatically Created Just Because a Repository Is Published

If a Template only includes `publish:github`, Scaffolder can create the repository, but the Catalog will not automatically have a Component entity. To register the Component, there must be a valid descriptor in the repository and a registration step such as `catalog:register` or another discovery mechanism.

Conversely, if `catalog:register` runs before files are published or if the path is wrong, the Catalog may fail to read the descriptor. Check step ordering and the output URL from the publish action.

### 8.2. A Successful Task Does Not Guarantee the Runtime Service Is Running

A task can successfully generate source code, publish a repository, and register a Component. That only proves the scaffolding workflow completed. It does not mean:

- The CI build has run and passed.
- The container image has been built.
- The deployment has landed on Kubernetes.
- The service's health check is passing.
- Monitoring and alerts are fully configured.

If the Template includes deploy or provisioning actions, the task may create additional resources, yet runtime health still must be verified via the target systems and corresponding plugins.

## 9. Adding a Template Entity to the Software Catalog

A Template descriptor must be ingested by the Catalog before appearing on the Create page. It can be registered using a static location:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/backstage-templates/blob/main/templates/java-service/template.yaml
      rules:
        - allow:
            - Template
~~~

Or registered using a file location in development environments:

~~~yaml
catalog:
  locations:
    - type: file
      target: ../../templates/java-service/template.yaml
      rules:
        - allow:
            - Template
~~~

Catalog Import or an appropriate discovery/integration can also bring Templates into the Catalog. Location rules must allow kind `Template`; otherwise, the file may be found but the entity rejected under Catalog rules.

### 9.1. Required Backend Modules

A modern backend setup typically requires:

- Scaffolder backend to accept and execute tasks.
- Catalog backend to store `Template`/`Component` entities.
- Catalog Scaffolder entity model module to support the `Template` kind in the Catalog.
- Action modules matching the SCM used by templates, such as GitHub or GitLab.
- Additional modules if templates invoke actions from other systems.

Example installing the GitHub action module:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-github
~~~

Example backend registration:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(
  import('@backstage/plugin-catalog-backend-module-scaffolder-entity-model'),
);
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend-module-github'));

backend.start();
~~~

This is a minimal configuration illustrating the Catalog and Scaffolder pieces. A real application also requires other plugins/modules and SCM integration configuration in `app-config.yaml`.

### 9.2. Template Changed but the Create Page Still Shows the Old Version

When changing `template.yaml` or the skeleton in a repository, the Catalog may not read the new version immediately. If the Template entity is managed by a static or URL location, refresh the corresponding location and check the new processing cycle.

After refreshing, verify:

- The Template entity has updated.
- Form parameters display correctly.
- Any new steps/actions are supported by the backend.
- The skeleton URL still points to the right location.
- A test task renders the new content.

Do not confuse changing a file in Git with the Catalog having updated the Template entity.

## 10. SCM Integrations and Action Modules

Templates can use actions to create repositories or push changes to source control management systems. Common action modules:

| SCM | Common Action/Module | Result |
| --- | --- | --- |
| GitHub | `publish:github` | Creates repository or publishes source to GitHub |
| GitLab | `publish:gitlab` | Creates project/repository or publishes source to GitLab |
| Azure DevOps | Azure DevOps action module | Publishes repository per module capabilities |
| Bitbucket | Bitbucket Cloud/Server action module | Publishes source into the corresponding workspace/project |

Actions are not necessarily installed by default in the backend. Modules must be installed and matching integration hosts/tokens configured. `RepoUrlPicker` should only permit hosts that the organization has configured and intends to support.

In addition to publish actions, Templates often invoke:

- `fetch:template` to render skeletons.
- `fetch:plain` to fetch content without rendering.
- `catalog:register` to register descriptors.
- `debug:log` to assist with testing.
- Custom actions to call internal APIs or run custom workflows.

Registered actions can be viewed at `/create/actions`. If an action does not appear, check whether its backend module is installed and loaded.

## 11. Securing Parameters, Secrets, and Task Execution

A Software Template can create repositories, provision cloud resources, configure CI/CD, or call internal APIs. Therefore, treat templates as privileged backend workflows.

### 11.1. Parameters Are Not for Long-Lived Secrets

Parameters typically hold user inputs such as service name, owner, repository, and runtime. Do not put tokens, passwords, or private keys into regular fields when proper secret handling is available.

For secret parameters, use the `Secret` field and reference `secrets` instead of `parameters`:

~~~yaml
parameters:
  - title: Credentials
    required:
      - deployToken
    properties:
      deployToken:
        type: string
        ui:field: Secret

steps:
  - id: deploy
    action: acme:deploy
    input:
      token: ${{ secrets.deployToken }}
~~~

Secrets are protected from being displayed like regular parameters. However, actions must still handle secrets safely and never write tokens into logs, skeleton files, or outputs.

### 11.2. Default Environment Secrets

Scaffolder can provide default parameters and secrets via backend configuration:

~~~yaml
scaffolder:
  defaultEnvironment:
    parameters:
      region: ap-southeast-1
      organizationName: acme
    secrets:
      GITHUB_TOKEN: ${GITHUB_TOKEN}
      DOCKER_REGISTRY_TOKEN: ${DOCKER_REGISTRY_TOKEN}
~~~

Inside a template, you can use:

~~~yaml
steps:
  - id: publish
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      token: ${{ environment.secrets.GITHUB_TOKEN }}
~~~

Default secrets are only for backend action execution and should not be exposed in frontend forms. Use a secret manager or environment variables to supply credentials.

### 11.3. Restricting Publish Destinations

With `RepoUrlPicker`, use `allowedHosts` to restrict SCM hosts. You can also add `allowedOwners` and `allowedRepos` to limit publishing to specific organizations/repositories.

Do not allow users to enter arbitrary internal hosts or sensitive endpoints if an action could send credentials to that host. Backend integrations and actions must validate destinations against trusted configurations.

### 11.4. Permissions and Action Authorization

Someone who can view a Template is not necessarily permitted to run every Template or every action. Scaffolder integrates with the Permission Framework so organizations can control tasks, parameters, steps, and actions via policies.

Consider:

- Who can run a Template that creates public repositories?
- Who can run actions that provision infrastructure?
- Who can supply secrets or production deployment parameters?
- Who can view task logs and outputs?
- Who can retry or cancel someone else's task?

Do not rely on hiding a Template in the frontend as the sole safeguard. Backend permissions and permissions in SCM/cloud/CI/CD must still be enforced.

## 12. Testing Templates Before Rollout

Templates are workflows capable of creating real resources. Test end-to-end from the form to the resulting repository and Catalog entity.

### Step 1 — Verify the Template Entity

Locate the Template in the Catalog or on the `/create` page. Check its name, description, owner, tags, and entity reference.

If it does not appear, check registered locations, the `allow: [Template]` rule, and Catalog processing status.

### Step 2 — Verify Form Parameters

- Are `required` fields accurate?
- Do `pattern`/`enum`/`type` rules validate properly?
- Does `OwnerPicker` filter to appropriate Groups?
- Does `RepoUrlPicker` restrict to expected hosts/owners?
- Do parameters have clear descriptions so developers know what to enter?

### Step 3 — Verify Skeleton Rendering

Use the Template Editor or a test environment to load the template directory and inspect dry-run results. Check:

- Are all required files fetched?
- Are `values` placeholders replaced accurately?
- Do Nunjucks conditionals work as expected?
- Do files avoid containing secrets or leftover placeholders?
- Does `catalog-info.yaml` have a valid entity name and owner?

### Step 4 — Verify Action Modules

Confirm all action IDs in `spec.steps` are registered in the backend. Verify action input/output schemas and SCM integration credentials.

You can check the action list at `/create/actions` to see which actions are installed.

### Step 5 — Run a Test Task

Use a test repository and limited publish permissions. Observe each step and its logs:

1. `fetch:template` completes.
2. Files are rendered in the workspace.
3. The publish action creates the repository with the right visibility.
4. `catalog:register` receives the correct URL and path.
5. Task output contains links to the repository and Component.

### Step 6 — Independently Verify Results

Open the newly created repository, read `catalog-info.yaml`, and check build files and pipelines. Then look up the Component in the Catalog by entity reference. Inspect task status, output, and logs if anything is missing.

Task success is only a signal. You must verify that the repository and Component actually exist in the target systems.

## 13. Troubleshooting: Is the Error in the Template, Skeleton, or Task?

| Symptom | Layer to Inspect | Common Cause |
| --- | --- | --- |
| Template does not appear in `/create` | Template entity | Location not registered, Catalog rules disallow `Template`, or processing error |
| Create page shows old content | Template entity/source | Location not refreshed or Catalog has not ingested new version |
| Form is missing fields | `spec.parameters` | Invalid JSON Schema, undeclared field, or `ui:field` extension not installed |
| Task reports action not found | Step/action/backend | Missing backend action module or misspelled action ID |
| Skeleton files missing | Skeleton/`fetch:template` | Wrong URL, wrong path, unreadable source, or incorrect `targetPath` |
| Files have unrendered placeholders | Skeleton | Used `parameters` context instead of `values`, or missing `input.values` |
| Task fails at publish step | Action/SCM | Credential lacks permissions, wrong host, repository exists, or invalid visibility |
| Repository exists but Component is missing | Register step/Catalog | Missing `catalog-info.yaml`, wrong `catalogInfoPath`, bad output URL, or Catalog rejected entity |
| Task hangs or runs slowly | Task/action/runtime | Action waiting on external API, timeout, network issue, or overloaded worker/backend |
| Retry throws resource already exists | Task/action | Action not idempotent or earlier run created resource before recording output |
| Output missing links | `spec.output`/step output | Wrong step ID, action returned no output, or wrong reference expression |
| Template has owner but Component has wrong owner | Skeleton mapping | Template owner confused with Component owner parameter |

### 13.1. Template Does Not Appear

Check the Template descriptor's location:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/backstage-templates/blob/main/templates/java-service/template.yaml
      rules:
        - allow: [Template]
~~~

Ensure kind `Template` is allowed. Then verify the entity in the Catalog and refresh the location if the source changed.

### 13.2. Skeleton Does Not Render

Cross-check:

- Does the URL in `fetch:template` point to the right skeleton folder?
- Can the Template descriptor read that relative folder?
- Does `input.values` contain every key the skeleton needs?
- Do files use `values.name` or `parameters.name`?
- Is the template syntax compatible with the Nunjucks subset Backstage supports?

Correct example:

~~~yaml
input:
  url: ./template
  values:
    name: ${{ parameters.name }}
~~~

In the skeleton file:

~~~text
Service name: ${{ values.name }}
~~~

### 13.3. Task Fails After Publish

If the repository was already created but the task failed at the register step, do not immediately rerun without checking repository state. The task may have completed partial external side effects.

Verify that the repository exists, `catalog-info.yaml` was committed, the URL is readable, and `catalog:register` received the right `repoContentsUrl`. When designing custom actions, make operations idempotent or detect existing resources.

## 14. Designing Sustainable Templates for DEVOPS_BACKSTAGE

For a portal serving multiple teams, Template entities and skeletons should be managed as internal products of Platform Engineering.

### 14.1. Clear Role Separation

| Role | Responsibility |
| --- | --- |
| Template owner | Maintains the descriptor, form, steps, and template standards |
| Skeleton maintainer | Updates source files, dependencies, pipelines, and project layout |
| Developer using template | Provides accurate parameters and takes ownership of the new service |
| Platform team | Provides action modules, integrations, and runtime capabilities |
| Security team | Defines policies for secrets, permissions, and sensitive resources |

A Template entity can be owned by Platform while generated Components are owned by whichever team the developer selects from the Catalog.

### 14.2. Versioning and Compatibility

Template sources should be managed in Git with pull requests and reviews. Tags/versions can be attached or distinct Template entities maintained when supporting multiple technology generations.

When changing a skeleton:

- Determine whether the change affects newly created source code.
- Update test fixtures and examples.
- Check that generated files do not leave behind old placeholders.
- Test with valid and invalid parameters.
- Refresh the Template entity so the Catalog reads the new version.
- Document changes in the template description or documentation.

Do not assume completed tasks automatically update to match a new skeleton. Created repositories are independent products; upgrading them requires a dedicated migration/update workflow.

### 14.3. Do Not Cram Every Workflow into One Template

A good template has a clear purpose: Java service, Node API, frontend website, library, or infrastructure module. Avoid creating a single template with excessive conditional branches that make forms and steps hard to understand.

Templates can be split by:

- Artifact type.
- Runtime/framework.
- Compliance tier or environment.
- Deployment model.
- Template owning team.

Use `tags` and `description` so developers choose the right template.

### 14.4. Tasks Can Create Side Effects

A task does not just create files. Actions can create repositories, branches, pull requests, cloud resources, namespaces, or deployments. If a later step fails, earlier side effects may still persist.

Workflow design should:

- Order steps to avoid provisioning resources prematurely.
- Validate permissions and inputs before creating resources.
- Use idempotent actions whenever possible.
- Include cleanup steps when appropriate.
- Log enough information to investigate without exposing secrets.
- Verify target system state before retrying.

## 15. Practical Exercise

The Platform team wants to offer a Java Spring Boot Service Template for the Payments and Identity teams. When a developer uses it, the system needs to create a GitHub repository, generate `catalog-info.yaml` with the user-selected owner, and register the Component in the Catalog.

Design:

1. A directory tree containing `template.yaml` and the skeleton.
2. A Template entity with metadata, owner, type, parameters, steps, and output.
3. A skeleton with `pom.xml`, `README.md`, `Dockerfile`, and `catalog-info.yaml`.
4. Mapping from `parameters.name`/`owner` to `values.name`/`owner`.
5. The action sequence `fetch:template` → `publish:github` → `catalog:register`.
6. Required backend modules and GitHub integration.
7. How to distinguish the Template entity, task ID, and Component entity after execution.
8. How to handle a task where publish succeeds but `catalog:register` fails.
9. How to protect credentials and restrict repository hosts/owners.
10. How to run dry-run tests and verify the repository/Component after the task.

**Reference hints:**

- The Template entity has reference `template:default/java-service`.
- `template.yaml` describes the form and steps; the `template/` folder holds the code skeleton.
- `fetch:template` receives parameters via `input.values` and renders files using `values.*`.
- `publish:github` creates the repository and returns `remoteUrl`/`repoContentsUrl` outputs.
- `catalog:register` uses `repoContentsUrl` and `catalogInfoPath` to register `catalog-info.yaml`.
- Each run has its own task ID; the new Component has reference `component:default/<service-name>`.
- If publish already created the repository, inspect the repository and descriptor before retrying.
- Secrets belong in backend environment/secret stores and must not appear in the skeleton or task output.

## 16. Key Takeaways

- **Template entity** is a definition with kind `Template` in the Software Catalog.
- **Template descriptor** is usually `template.yaml`, containing metadata, parameters, steps, and output.
- **Code skeleton** is the sample file tree that `fetch:template` fetches and renders into source code.
- **Step** declares a stage in the workflow; **Action** is the backend logic executing that step.
- **Scaffolder task** is a single execution of a Template entity, with its own task ID, status, logs, and results.
- One Template entity can spawn many tasks; each task can create a separate repository and Component.
- `parameters` are referenced via `parameters.*` in `template.yaml`; skeletons use `values.*` after `fetch:template` receives `input.values`.
- `catalog:register` registers the generated Component descriptor; publishing a repository alone is not enough to ensure the Component appears.
- Task success does not prove the service builds, deploys, or is healthy at runtime.
- Manage Templates, skeletons, action modules, permissions, and secrets as a controlled self-service workflow.

## References

1. [Backstage — Software Templates Overview](https://backstage.io/docs/features/software-templates/) — experience of picking a template, filling forms, running tasks, viewing results, and task lists.
2. [Backstage — Adding your own Templates](https://backstage.io/docs/features/software-templates/adding-templates/) — registering Template entities in the Catalog and refreshing locations.
3. [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/) — Template descriptors, parameters, steps, output, templating syntax, and Template Editor.
4. [Backstage — Template Entity Descriptor](https://backstage.io/docs/features/software-catalog/descriptor-format/) — kind `Template` and `spec` fields.
5. [Backstage — Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/) — SCM integrations, publish defaults, default environment, and secrets.
6. [Backstage — Built-in Actions](https://backstage.io/docs/features/software-templates/builtin-actions/) — action modules for fetch, Catalog, and SCM providers.
7. [Backstage — Scaffolder Tasks API](https://backstage.io/docs/features/software-templates/api/tasks/) — creating, listing, inspecting, cancelling, retrying, and reading task events.
8. [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/) — extending Scaffolder with custom backend actions.
