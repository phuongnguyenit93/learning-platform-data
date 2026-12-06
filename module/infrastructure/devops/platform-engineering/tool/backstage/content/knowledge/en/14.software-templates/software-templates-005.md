# Designing Parameter Forms with JSON Schema

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain the role of `spec.parameters` in a Software Template and how Scaffolder turns form data into template parameters.
2. Design forms with JSON Schema using `properties`, `required`, data types, default values, and validation rules.
3. Choose appropriate widgets using `ui:widget`, `ui:options`, and `ui:field`.
4. Split forms into multiple steps and use `when` conditions to show fields based on user selections.
5. Use field extensions such as `OwnerPicker`, `RepoUrlPicker`, and `Secret` appropriately.
6. Pass data from `parameters` and `secrets` to actions while protecting sensitive information.
7. Test forms with valid inputs, invalid inputs, and conditional branches.

> **DEVOPS_BACKSTAGE Context:** This module builds a developer portal combining Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience, while integrating DevOps tools, identity management, and secure deployment. The parameters form is the interface where developers declare new service details. A well-designed form collects accurate names, owners, service types, repositories, and deployment options while keeping metadata consistent across the Catalog and DevOps systems.

## 1. Parameters Are the Input Layer of a Software Template

A Software Template defines a resource creation workflow. Inside `template.yaml`, `spec.parameters` declares the data users must provide before Scaffolder runs the actions in `spec.steps`.

A parameters form can contain a single step or multiple wizard steps. Each step is a JSON Schema describing an input data object, combined with `ui:*` properties to control rendering.

```mermaid
flowchart TD
    T[Software Template] --> P[spec.parameters]
    P --> SCHEMA[JSON Schema]
    SCHEMA --> UI[Scaffolder form UI]
    UI --> USER[Developer enters data]
    USER --> VALID[Validate required / type / constraints]
    VALID --> REVIEW[Review inputs]
    REVIEW --> PARAMS[parameters object]
    PARAMS --> STEPS[spec.steps actions]
    STEPS --> OUTPUT[Repository / Catalog entity / resources]
```

Three layers can be distinguished:

| Layer | Where Declared | Responsibility |
| --- | --- | --- |
| Form data | `spec.parameters` | Collects and validates user input |
| UI schema | `ui:*` properties in JSON Schema | Selects widgets, hints, and presentation |
| Workflow | `spec.steps` | Uses entered data to execute actions |

For example, the form collects `componentName` and `owner`; `fetch:template` uses these values to generate configuration files; the publish action creates a repository; and the Catalog action registers the new entity.

**Parameters are not a list of actions.** They define input data. Operations such as creating files, calling Git, provisioning resources, or registering in the Catalog are declared separately in `spec.steps`.

## 2. Basic Structure of a JSON Schema Form

A template can declare a simple form as follows:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: create-service
  title: Create a service
  description: Create a new service following platform standards
spec:
  owner: group:default/platform-engineering
  type: service
  parameters:
    - title: Service information
      description: Declare basic service metadata
      type: object
      required:
        - componentName
        - owner
      properties:
        componentName:
          title: Service name
          type: string
          description: Unique name using kebab-case
        owner:
          title: Owning team
          type: string
```

Important properties:

- `title`: step title or field label.
- `description`: brief guidance for input.
- `type`: JSON Schema data type.
- `properties`: list of fields on the object.
- `required`: mandatory fields within the current object.
- `default`: initial value prefilled in the form.
- `enum`: set of selectable values.
- `ui:*`: UI configuration used by Backstage/RJSF.

`default` only prefills an initial value; it does not make a field mandatory. To require users to supply a value, list its key under `required` on the object containing that property.

### 2.1. Single Step or Multiple Steps

A simple form can use a single item in the `parameters` array. When a form grows long or covers distinct information groups, split it into separate steps:

```yaml
parameters:
  - title: Service information
    description: Name, description, and owner
    type: object
    required:
      - componentName
    properties:
      componentName:
        type: string
      description:
        type: string

  - title: Repository
    description: Choose where to store source code
    type: object
    required:
      - repoUrl
    properties:
      repoUrl:
        type: string

  - title: Deployment options
    type: object
    properties:
      enableDeployment:
        type: boolean
        default: false
```

Each element in the array renders as a wizard step. Steps can define their own `title`, `description`, `required`, and `properties`. Property names must remain consistent across steps and when referenced in the workflow.

### 2.2. Naming Keys for Parameters

Key names are the variable names used in template expressions, such as `${{ parameters.componentName }}`. Therefore:

- Use camelCase consistently: `componentName`, `repositoryUrl`, `enableDeployment`.
- Avoid using display labels as keys if labels contain spaces or change by language.
- Choose names that convey data meaning rather than generic names like `value1` or `input2`.
- Do not reuse the same key for two different meanings across steps.

`spec.owner` in Template metadata is the team responsible for maintaining the template. `parameters.owner` is the owner chosen by the user for the new Component; these two fields serve different roles.

## 3. Choosing Data Types for Each Field

JSON Schema defines the data types produced by the form. Choosing the right types reduces errors when passing data to actions.

### 3.1. String

Use `type: string` for names, descriptions, URLs, or identifiers:

```yaml
componentName:
  title: Service name
  type: string
  description: Unique name of the service
```

Constraints can be added:

```yaml
componentName:
  title: Service name
  type: string
  minLength: 3
  maxLength: 40
  pattern: '^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$'
  ui:autofocus: true
  ui:help: Use lowercase letters, numbers, and hyphens only
```

In this example:

- `minLength` and `maxLength` bound string length.
- `pattern` requires the string to match a regular expression.
- `ui:autofocus` places cursor focus on the field when the form opens.
- `ui:help` displays helper text beneath the field.

For multi-line descriptions, use `ui:widget: textarea` and `ui:options.rows`.

### 3.2. Enum: Selecting from Predefined Values

Use `enum` when only a fixed set of values is accepted:

```yaml
serviceType:
  title: Service type
  type: string
  enum:
    - service
    - website
    - library
  enumNames:
    - Backend service
    - Website
    - Shared library
  default: service
```

`enum` holds the actual values saved into `parameters`; `enumNames` provides friendly labels displayed in the form. Both lists must match in order and length.

Actual values should be stable and align with Catalog metadata or downstream actions. Avoid using display labels in place of canonical values when actions expect fixed identifiers.

### 3.3. Number and Integer

Use `number` or `integer` for counts, ports, replicas, or timeouts:

```yaml
replicas:
  title: Replica count
  type: integer
  minimum: 1
  maximum: 10
  default: 2

requestTimeout:
  title: Request timeout (seconds)
  type: number
  minimum: 1
  maximum: 120
  default: 30
```

Numeric bounds prevent out-of-range inputs. Form limits should reflect real infrastructure and action constraints.

### 3.4. Boolean

Use `boolean` for on/off choices:

```yaml
enableDeployment:
  title: Generate deployment configuration?
  type: boolean
  default: false
```

By default, booleans render as checkboxes. For Yes/No radio options, use:

```yaml
enableMonitoring:
  title: Enable monitoring?
  type: boolean
  ui:widget: radio
```

Booleans return `true` or `false`. Use genuine boolean values in conditions and actions instead of converting to strings `"true"` or `"false"` unnecessarily.

### 3.5. Array

Use `array` when users can select multiple items:

```yaml
environments:
  title: Deployment environments
  type: array
  minItems: 1
  maxItems: 3
  uniqueItems: true
  items:
    type: string
    enum:
      - development
      - staging
      - production
  ui:widget: checkboxes
```

- `items` defines the schema for each element.
- `minItems` and `maxItems` limit the selection count.
- `uniqueItems` disallows duplicate entries.
- `ui:widget: checkboxes` renders options as checkboxes.

If item order is irrelevant, disable reordering with `ui:options.orderable: false`. If order matters, keep reordering enabled.

### 3.6. Nested Object

Use `object` when a group of fields describes a single configuration block:

```yaml
database:
  title: Database configuration
  type: object
  required:
    - engine
    - name
  properties:
    engine:
      title: Database engine
      type: string
      enum:
        - postgres
        - mysql
    name:
      title: Database name
      type: string
      minLength: 3
    createBackup:
      title: Enable automatic backup
      type: boolean
      default: true
```

`required` inside `database` enforces child fields of that object only. It does not replace `required` at the form step level.

### 3.7. Array of Objects

If users need to enter multiple structured configurations, use an array with `items.type: object`:

```yaml
ports:
  title: Service ports
  type: array
  minItems: 1
  ui:options:
    addable: true
    orderable: true
    removable: true
  items:
    type: object
    required:
      - name
      - port
    properties:
      name:
        title: Port name
        type: string
      port:
        title: Port
        type: integer
        minimum: 1
        maximum: 65535
      protocol:
        title: Protocol
        type: string
        enum:
          - TCP
          - UDP
        default: TCP
```

This pattern works well for lists of ports, environment variables, endpoints, or multiple dependencies. Limit the item count where possible so forms do not become unwieldy.

## 4. Separating JSON Schema and UI Schema

Backstage uses `react-jsonschema-form` (RJSF) to render forms. Each parameter step is a JSON Schema that can be combined with `ui:*` UI properties. Backstage merges these properties into the `uiSchema` when rendering the form.

You can distinguish:

| Group | Example | Effect |
| --- | --- | --- |
| JSON Schema | `type`, `required`, `enum`, `pattern` | Defines data structure and validation |
| UI Schema | `ui:widget`, `ui:field`, `ui:options` | Controls presentation and interaction |
| Template expression | `${{ parameters.name }}` | Passes form values into the workflow |

UI options do not replace validation. For example, rendering a dropdown with `ui:widget` does not automatically guarantee the backend understands or checks all values; `enum` remains where allowed values are declared.

### 4.1. Common UI Options

| Property | Purpose | Example |
| --- | --- | --- |
| `ui:autofocus` | Automatically focuses the field | `true` |
| `ui:help` | Displays helper text | `Enter service name` |
| `ui:placeholder` | Placeholder in empty input | `my-service` |
| `ui:widget` | Selects widget | `textarea`, `radio`, `checkboxes` |
| `ui:options.rows` | Number of rows for textarea | `5` |
| `ui:options.orderable` | Enables reordering array items | `false` |
| `ui:emptyValue` | Replacement value when input is empty | `''` |
| `ui:autocomplete` | Browser autocomplete hint | `given-name` |

Textarea example:

```yaml
description:
  title: Service description
  type: string
  ui:widget: textarea
  ui:options:
    rows: 5
  ui:placeholder: Brief description of the service's responsibilities
  ui:help: This content will appear in the Software Catalog
```

Keep forms readable by providing concise descriptions, example placeholders, and using specialized widgets only when they clarify the expected input.

## 5. Using Built-in Backstage Field Extensions

JSON Schema handles ordinary fields well. For data linked to the Catalog or SCM, use built-in field extensions instead of asking users to type raw strings.

### 5.1. OwnerPicker

`OwnerPicker` lets users pick a User or Group from the Catalog:

```yaml
owner:
  title: Owning team
  type: string
  description: Team responsible for operating the service
  ui:field: OwnerPicker
  ui:options:
    allowArbitraryValues: false
    catalogFilter:
      - kind: Group
    defaultNamespace: default
```

`catalogFilter` restricts selectable entities. In this example, the form displays only Groups in the `default` namespace; `allowArbitraryValues: false` requires selecting a valid result instead of typing arbitrary text. Filters can be expanded by `spec.type` or annotations if organizational models require it.

The returned value is the owner's entity reference. This ensures the generated Component's `spec.owner` has the right format and links to the Catalog entity.

### 5.2. RepoUrlPicker

`RepoUrlPicker` helps select host, owner/project, and repository name:

```yaml
repoUrl:
  title: Repository location
  type: string
  ui:field: RepoUrlPicker
  ui:options:
    allowedHosts:
      - github.com
    allowedOrganizations:
      - platform-engineering
```

- `allowedHosts` restricts selectable SCM hosts; hosts must have matching integrations in `app-config.yaml`.
- `allowedOrganizations` limits SCM organizations; `allowedProjects` limits projects on systems with a project concept.
- `allowedOwners` limits owners such as users or groups on the SCM.
- `allowedRepos` can restrict repository names to a fixed list; omit this option if users need to name a new repository themselves.

For GitHub Enterprise or GitLab, configure your organization's exact host and integration. Do not allow arbitrary hosts if templates are permitted to publish only to approved SCMs.

### 5.3. Secret Field

When a form must collect a user-supplied secret, use the `Secret` field extension:

```yaml
parameters:
  - title: Credentials
    type: object
    required:
      - registryToken
    properties:
      registryToken:
        title: Registry token
        type: string
        ui:field: Secret
```

This value is referenced via `${{ secrets.registryToken }}` in actions, not `${{ parameters.registryToken }}`. Backstage masks the value on the Review screen and does not expose the secret as an ordinary parameter via REST endpoints.

Only collect secrets when the workflow genuinely needs them. Do not place tokens or passwords into standard string fields, and never put secrets in `default`, placeholders, descriptions, or logs. Whenever possible, prefer credentials managed by backend/secret managers over asking developers to paste personal tokens.

### 5.4. Custom Field Extensions

If built-in fields do not meet your needs, you can create a custom field extension with a React component and validation function and register it in the Scaffolder frontend.

Example use cases:

- Picking a service from an internal system lacking a Catalog provider.
- Validating a project code against an internal API.
- Selecting clusters based on user permissions.
- Validating an entity reference and confirming its existence in the Catalog.

In templates, custom fields are invoked via `ui:field` and configured via `ui:options`. Field extensions should declare appropriate schemas/validations and be registered in the frontend app. Extension creation APIs differ between old and new frontend systems; current documentation uses `FormFieldBlueprint` in `@backstage/plugin-scaffolder-react/alpha` for the new frontend system. [Writing Custom Field Extensions](https://backstage.io/docs/features/software-templates/writing-custom-field-extensions/).

## 6. Splitting Forms into Multiple Steps and Conditions

A service creation template often spans multiple groups of information. Splitting into a wizard lets users focus on one set of fields per step.

Example:

1. Component details.
2. Repository and publish location.
3. Deployment configuration.
4. Additional information.

Each step is a separate JSON Schema in the `spec.parameters` array.

### 6.1. Conditional Step Visibility with when

`when` can display a step only if answers from earlier steps satisfy a condition:

```yaml
parameters:
  - title: Deployment options
    type: object
    properties:
      enableDeployment:
        title: Create deployment configuration?
        type: boolean
        default: false
      cloudProvider:
        title: Cloud provider
        type: string
        enum:
          - aws
          - gcp

  - title: AWS configuration
    when: ${{ parameters.enableDeployment and parameters.cloudProvider === 'aws' }}
    type: object
    required:
      - awsRegion
    properties:
      awsRegion:
        title: AWS region
        type: string
        enum:
          - ap-southeast-1
          - ap-southeast-2

  - title: GCP configuration
    when: ${{ parameters.enableDeployment and parameters.cloudProvider === 'gcp' }}
    type: object
    required:
      - gcpProjectId
    properties:
      gcpProjectId:
        title: GCP project ID
        type: string
        minLength: 3
```

In this example:

- Turning off deployment means no cloud details are needed.
- Choosing AWS displays only the AWS step.
- Choosing GCP displays only the GCP step.

`when` is evaluated both in the frontend wizard and during backend validation. Conditions can compare values, check truthiness, negate, or combine supported expressions. Fields used in `when` should be validated in an earlier unconditional step; avoid letting users bypass a critical step by leaving the controlling field invalid or unvalidated.

When a step is hidden, previously entered data is retained in wizard state but omitted from the final parameters sent to execution steps. If the user changes an answer causing the step to reappear, the old values can be restored.

### 6.2. Distinguishing when and if

These two properties have distinct roles:

| Property | Where Declared | Effect |
| --- | --- | --- |
| `when` | An entry in `spec.parameters` | Shows/hides a form step |
| `if` | An action in `spec.steps` | Determines whether the action runs |

Example:

```yaml
steps:
  - id: deploy
    name: Deploy service
    if: ${{ parameters.enableDeployment }}
    action: company:deploy-service
    input:
      componentName: ${{ parameters.componentName }}
```

Hiding a form step does not automatically skip an action. If an action should only run when deployment is enabled, add a corresponding `if` condition in `spec.steps`.

## 7. Connecting Parameters to Actions

After the user completes the form and confirms on the Review screen, values are typically accessed via template expressions:

```text
${{ parameters.componentName }}
${{ parameters.owner }}
${{ parameters.repoUrl }}
```

Example using parameters to generate files from a skeleton:

```yaml
steps:
  - id: fetchBase
    name: Generate service files
    action: fetch:template
    input:
      url: ./skeleton
      values:
        componentName: ${{ parameters.componentName }}
        description: ${{ parameters.description }}
        owner: ${{ parameters.owner }}
        serviceType: ${{ parameters.serviceType }}
        lifecycle: ${{ parameters.lifecycle }}
```

Skeleton files can use these values to generate `catalog-info.yaml`, README, CI configs, and other manifests.

Example generated Component metadata inside the skeleton:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.componentName }}
  description: ${{ values.description }}
spec:
  type: ${{ values.serviceType }}
  lifecycle: ${{ values.lifecycle }}
  owner: ${{ values.owner }}
```

Inside a `fetch:template` skeleton, variables passed through `values` are referenced via `${{ values.* }}`. Distinguish the `parameters` context in the template workflow from the `values` context inside skeleton files.

## 8. Complete Example: Service Creation Form for DEVOPS_BACKSTAGE

The following example illustrates a service creation template. It collects metadata, owner, service type, repository, and deployment options, then passes data into actions.

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: create-platform-service
  title: Create Platform Service
  description: Create a repository and metadata for a new service
  tags:
    - recommended
    - platform
spec:
  owner: group:default/platform-engineering
  type: service

  parameters:
    - title: Service information
      description: Declare details displayed in the Software Catalog
      type: object
      required:
        - componentName
        - owner
        - serviceType
      properties:
        componentName:
          title: Service name
          type: string
          minLength: 3
          maxLength: 40
          pattern: '^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$'
          ui:autofocus: true
          ui:help: Use lowercase letters, numbers, and hyphens
        description:
          title: Description
          type: string
          minLength: 10
          maxLength: 200
          ui:widget: textarea
          ui:options:
            rows: 3
        owner:
          title: Owning team
          type: string
          ui:field: OwnerPicker
          ui:options:
            allowArbitraryValues: false
            catalogFilter:
              - kind: Group
            defaultNamespace: default
        serviceType:
          title: Service type
          type: string
          enum:
            - service
            - website
            - library
          enumNames:
            - Backend service
            - Website
            - Shared library
          default: service
        lifecycle:
          title: Lifecycle
          type: string
          enum:
            - experimental
            - production
          default: experimental

    - title: Repository
      description: Choose where to store source code
      type: object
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
            allowedOrganizations:
              - platform-engineering

    - title: Deployment options
      type: object
      properties:
        enableDeployment:
          title: Generate deployment configuration?
          type: boolean
          default: false
        cloudProvider:
          title: Cloud provider
          type: string
          enum:
            - aws
            - gcp
          default: aws

    - title: AWS configuration
      when: ${{ parameters.enableDeployment and parameters.cloudProvider === 'aws' }}
      type: object
      required:
        - awsRegion
      properties:
        awsRegion:
          title: AWS region
          type: string
          enum:
            - ap-southeast-1
            - ap-southeast-2

    - title: GCP configuration
      when: ${{ parameters.enableDeployment and parameters.cloudProvider === 'gcp' }}
      type: object
      required:
        - gcpProjectId
      properties:
        gcpProjectId:
          title: GCP project ID
          type: string
          minLength: 3

  steps:
    - id: fetchBase
      name: Generate service files
      action: fetch:template
      input:
        url: ./skeleton
        values:
          componentName: ${{ parameters.componentName }}
          description: ${{ parameters.description }}
          owner: ${{ parameters.owner }}
          serviceType: ${{ parameters.serviceType }}
          lifecycle: ${{ parameters.lifecycle }}
          enableDeployment: ${{ parameters.enableDeployment }}

    - id: publish
      name: Publish repository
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
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Open in Catalog
        entityRef: ${{ steps.register.output.entityRef }}
```

This is a structural example for learning form design; actual actions and inputs must match actions installed in your backend. The repository host must be configured in SCM integrations, and the template must be authorized to publish/register under your organization's permission policy.

## 9. Managing Secrets in Parameters

Some templates need tokens to publish packages, access registries, or call internal services. If users must provide a secret, use the `Secret` field extension:

```yaml
parameters:
  - title: Registry credentials
    type: object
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
    action: company:publish-package
    input:
      token: ${{ secrets.registryToken }}
```

Three key points to remember:

1. Secret fields are masked on the Review step and cannot be accessed like ordinary parameters.
2. Actions must read secrets via the `secrets` namespace, e.g., `${{ secrets.registryToken }}`.
3. Never write secrets into logs, outputs, generated files, or Catalog metadata.

If templates are invoked via API/CI instead of UI, declare `spec.secrets.schema` to define required secrets and validate the payload when creating a task. Secrets must still only be used in backend actions. Do not use `ui:field: Secret` as a substitute for a secret manager for shared or long-lived credentials.

## 10. Validation and Data Quality

JSON Schema catches invalid data directly in the form. Choose validations based on business rules:

| Rule | JSON Schema | Example |
| --- | --- | --- |
| Required | `required` | `componentName` cannot be blank |
| Length | `minLength`, `maxLength` | Service name between 3 and 40 characters |
| String pattern | `pattern` | Service name in kebab-case |
| Allowed list | `enum` | Select only `service`/`website`/`library` |
| Numeric range | `minimum`, `maximum` | Replicas from 1 to 10 |
| Item count | `minItems`, `maxItems` | At least one environment |
| Unique items | `uniqueItems` | No duplicate environment selection |

Custom validation messages can be defined using `errorMessage` as supported by AJV/ajv-errors in your Scaffolder version.

### 10.1. Form Validation Does Not Replace Backend Checks

Forms improve the input experience, yet incoming data must still be treated as untrusted. Users or clients can call the task creation API directly without going through the UI.

Therefore:

- Backend actions must validate critical values before provisioning resources.
- The Permission framework must verify that the user has permission to create repositories or deploy.
- Do not treat `OwnerPicker` as an authorization mechanism; it only helps select an entity.
- Do not treat `allowedHosts` in a picker as the sole security boundary; backend actions must still verify hosts and permissions.
- Never allow user-controlled input to become an unvalidated shell command, fetched URL, or file path.

### 10.2. When Is Custom Validation Needed?

Use JSON Schema for static rules such as length or regex. Use custom field validation when validating data against an API, for example:

- Does the entity reference exist in the Catalog?
- Is the repository name already taken?
- Is the chosen cluster currently active?
- Is the service code in an approved catalog?

Custom field extensions can provide synchronous or asynchronous validation. Handle timeouts, API errors, and clear error messages properly; never treat a transient connection failure as a valid result.

## 11. Testing Parameter Forms

Before adding a template to the Catalog, test it with the Template Editor and dry-run if supported by your environment. Backstage provides `/create/edit` to test editing forms and the Custom Field Explorer to test custom field extensions.

Testing checklist:

- [ ] Every step has a clear `title` and `description`.
- [ ] Parameter keys have stable, consistent names.
- [ ] Required fields are declared on the right object level.
- [ ] Default values have matching data types.
- [ ] Regex and min/max bounds accept valid inputs and reject invalid ones.
- [ ] Enums show user-friendly labels while storing canonical values.
- [ ] `OwnerPicker` displays only appropriate entity types.
- [ ] `RepoUrlPicker` allows only organization-approved hosts/owners.
- [ ] Conditional steps appear for matching selections and hide cleanly otherwise.
- [ ] Secret fields are masked and actions reference them via `secrets.*`.
- [ ] Actions receive the exact expected data types, especially `boolean`, `number`, and `array`.
- [ ] The backend rejects requests missing required data or lacking permissions.
- [ ] Outputs return accurate repository links and Catalog entities.

Test at least three datasets:

1. **Happy path:** all valid inputs, creating the repository and registering in the Catalog.
2. **Invalid input:** missing required fields, bad regex, invalid enum, out-of-range numbers, or invalid owner.
3. **Conditional path:** toggling deployment on/off, selecting each cloud provider, and confirming only relevant fields reach actions.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting `required` at the wrong object level | Field can still be left empty | Place `required` in the schema of the object containing the property |
| Omitting `type` on a property | Widget/validation behaves unexpectedly | Declare explicit JSON Schema types |
| Using labels as parameter keys | Template expressions become hard to maintain | Use stable camelCase keys |
| Mismatched `enumNames` and `enum` length | Displayed labels do not match stored values | Keep both lists in identical order and length |
| Using `ui:widget` instead of validation | Pretty UI, yet bad data slips through | Declare JSON Schema constraints |
| Using `string` for booleans | Action receives a string instead of a boolean | Use `type: boolean` |
| Free-text input for owner | Wrong or nonexistent entity reference | Use `OwnerPicker` and check on backend |
| Allowing all SCM hosts | Could publish to unapproved hosts | Restrict `allowedHosts` and verify on backend |
| Treating a Secret as a normal string | Secret may leak in Review/API/logs | Use `ui:field: Secret`, `secrets.*`, and backend protection |
| Using `when` instead of action `if` | Action step can still run | Place `if` in `spec.steps` to skip actions |
| Relying solely on frontend validation | API clients can submit invalid payloads | Re-validate in backend actions and permission policies |

## 13. Practical Exercise: Designing a Platform-Standard Service Form

**Context:** The Platform Engineering team wants a Software Template so developers can self-initialize services. The form must collect name, description, owner, service type, repository, and AWS or GCP deployment options.

**Tasks:**

1. Create Template `create-platform-service` with the appropriate API version.
2. Design the first step with `componentName`, `description`, `owner`, `serviceType`, and `lifecycle`.
3. Use JSON Schema to require name and owner, enforce kebab-case naming, and set reasonable description length bounds.
4. Use `OwnerPicker` filtering to Groups in the appropriate namespace.
5. Use `RepoUrlPicker` restricted to allowed Git hosts and organizations.
6. Create a step selecting `enableDeployment` and `cloudProvider`.
7. Use `when` to display either AWS region or GCP project ID based on selection.
8. Pass data from `parameters.*` into `fetch:template`, `publish:github`, and `catalog:register`.
9. Add a `Secret` field for a registry token and consume `secrets.*` in a test action.
10. Test missing owner, invalid name, disallowed repository host, and hidden deployment branches.
11. Verify the registered entity has the exact `metadata.name`, `spec.owner`, `spec.type`, and `spec.lifecycle`.

Notes template:

```markdown
# Software Template parameters design

- Template name: ...
- Template owner: ...
- Form steps: ...

| Parameter | JSON type | Required | Validation | UI field/widget |
| --- | --- | --- | --- | --- |
| componentName | string | yes | pattern / minLength / maxLength | text |
| description | string | no | minLength / maxLength | textarea |
| owner | string | yes | Catalog entity reference | OwnerPicker |
| serviceType | string | yes | enum | select |
| repoUrl | string | yes | SCM host/owner restrictions | RepoUrlPicker |
| enableDeployment | boolean | no | default false | checkbox |

Conditional steps:
- AWS condition: ...
- GCP condition: ...

Action mapping:
- parameters.componentName -> ...
- parameters.owner -> ...
- parameters.repoUrl -> ...
- secrets.registryToken -> ...

Validation results:
- Valid input: ...
- Invalid input: ...
- Permission check: ...
- Catalog entity result: ...
```

### Self-Evaluation Criteria

- Clearly distinguish JSON Schema from UI Schema.
- Declare `type`, `properties`, and `required` accurately.
- Choose proper types for `string`, `number`, `boolean`, `array`, and `object`.
- Apply validation matching metadata conventions.
- Use appropriate field extensions for Owner, repository, and secrets.
- `when` controls form display only; `if` controls action execution.
- Reference `parameters` and `secrets` accurately in the workflow.
- Enforce permissions and validation on the backend.

## 14. Connecting with DEVOPS_BACKSTAGE Capabilities

A well-designed parameters form serves as the entry point for the portal's entire golden path:

- **Software Catalog:** collects `metadata.name`, `spec.type`, `spec.owner`, `spec.lifecycle`, and relation metadata.
- **Ownership metadata:** `OwnerPicker` ensures standardized Group/User references, reducing ownership drift.
- **Repositories and CI/CD:** `RepoUrlPicker` constrains repository creation targets; parameters can drive scaffolded pipelines.
- **TechDocs:** forms can collect documentation options or scaffold docs layouts inside the skeleton.
- **DevOps Plugins:** environment, cluster, and cloud provider choices can pass directly to corresponding actions or plugins.
- **Security:** `Secret` fields, permission policies, and backend validation protect credentials and resource-creating actions.

Design forms around the principle of asking only for data developers actually know and need to decide. Values that can be safely inferred from the Catalog, template metadata, or platform configuration should be populated automatically. When forms are concise, clearly validated, and backed by proper field pickers, developers can create compliant services without having to understand every detail of the underlying pipeline.

## References

Official Backstage documentation:

- [Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/): template structure, `spec.parameters`, form steps, uiSchema, and referencing parameters.
- [Input Examples](https://backstage.io/docs/features/software-templates/input-examples/): examples of strings, arrays, enums, booleans, objects, and UI widgets.
- [ui:options Examples](https://backstage.io/docs/features/software-templates/ui-options-examples/): options for built-in field extensions.
- [Writing Custom Field Extensions](https://backstage.io/docs/features/software-templates/writing-custom-field-extensions/): building React field extensions and custom validation.
- [Adding your own Templates](https://backstage.io/docs/features/software-templates/adding-templates/): storing and registering templates in the Catalog.
- [Authorizing Scaffolder tasks, parameters, steps, and actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/): authorization for tasks, parameters, steps, and actions.
