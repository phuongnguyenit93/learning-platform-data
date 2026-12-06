# Input Validation and Cross-Field Constraints

## 1. Lesson Objectives

Backstage Software Templates collect information from developers before running actions that create repositories, generate source code, register Components in the Software Catalog, or provision infrastructure. Input quality directly impacts outcomes: an invalid service name can break a repository name; a wrong owner prevents the Catalog from identifying the accountable team; picking a cloud provider without its corresponding settings can cause actions to fail.

Scaffolder describes forms using JSON Schema inside `spec.parameters`. The schema defines data types, required fields, allowed value domains, and cross-field conditions. UI properties such as `ui:field`, `ui:widget`, and `ui:options` choose suitable controls or add pickers capable of querying the Catalog. For more complex rules, you can use `dependencies`, `if/then/else`, `when` on individual form steps, or custom field extensions with validation functions.

This lesson belongs to the **Software Templates** chapter of the **DEVOPS_BACKSTAGE** module. Because the module unites the Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience, forms must capture consistent data right from the start. After completing this lesson, you will be able to:

- Explain the role of `spec.parameters` and how JSON Schema relates to form UI rendering.
- Validate fields using `type`, `required`, `enum`, `pattern`, and length, count, or value bounds.
- Design cross-field conditions using `dependencies` and `if/then/else`.
- Display input steps conditionally based on prior selections using `when`.
- Use `OwnerPicker` and `RepoUrlPicker` to select values from the Catalog or SCM.
- Write custom field extensions with synchronous or asynchronous validation when business checks are needed.
- Distinguish form validation, backend action checks, and permission enforcement.
- Test valid cases, invalid cases, and conditional branches before publishing a template.

## 2. Input Forms in Software Templates

### 2.1. `spec.parameters` Is the Form Data Contract

A template typically has this structure:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: create-service
  title: Create a new service
  description: Initialize a repository and register the service in the Catalog
spec:
  owner: group:default/platform
  type: service
  parameters:
    - title: Service information
      required:
        - name
      properties:
        name:
          title: Service name
          type: string
  steps:
    - id: log
      name: Verify information
      action: debug:log
      input:
        message: Creating service ${{ parameters.name }}
```

`spec.parameters` can be a single `FormStep` or an array of `FormStep` objects. Each step defines a schema for a group of fields and renders sequentially in the Scaffolder wizard. Scaffolder relies on JSON Schema to determine valid data; `ui:*` properties augment layout and controls.

Common properties include:

- `type` specifies the data type.
- `required` lists mandatory properties within the step's object.
- `properties` declares each field.
- `default` supplies an initial value.
- `description` explains input expectations.
- `ui:field` replaces the default input with a custom field extension.
- `ui:widget` chooses a widget such as `textarea`, `radio`, or `checkboxes`.

User-entered data is accessed inside templates via `${{ parameters.name }}`. A standalone expression preserves the resulting type: booleans stay booleans, arrays stay arrays. Combining an expression with surrounding text typically produces a string. Preserve the right data types when passing inputs to actions.

### 2.2. Splitting Steps by Information Group

Avoid placing every field into one long form if they belong to separate stages. A service creation template can be split into:

1. Service information: name, description, owner, and service type.
2. Runtime platform: cloud provider, region, and environment.
3. Repository: host, organization, repository name, and branch.
4. Optional capabilities: database, CI, monitoring, and documentation.

Splitting steps helps users understand what data is needed at each stage. Choices in earlier steps can control later steps via `when`; validity rules for the data must still be declared in the schema.

### 2.3. JSON Schema and UI Schema

JSON Schema defines **what data is valid**; UI Schema defines **how the user enters that data**.

| Property Group | Examples | Effect |
| --- | --- | --- |
| Schema | `type`, `required`, `enum` | Checks type, mandatory presence, and allowed values |
| Schema | `minLength`, `maxLength`, `pattern` | Constrains strings |
| Schema | `minimum`, `maximum`, `multipleOf` | Constrains numbers |
| Schema | `minItems`, `maxItems`, `uniqueItems` | Validates arrays |
| Schema | `dependencies`, `if`, `then`, `else` | Cross-field constraints |
| UI Schema | `ui:widget`, `ui:field` | Chooses controls or custom fields |
| UI Schema | `ui:options`, `ui:help`, `ui:placeholder` | Customizes behavior and hints |
| UI Schema | `ui:order`, `ui:autofocus` | Orders fields and improves input ergonomics |

UI properties do not replace schema rules. For instance, rendering radio buttons for a boolean field does not make it mandatory; you must declare `required` if the user must supply a value.

## 3. Validating Individual Fields with JSON Schema

### 3.1. Required Fields and Data Types

Example declaring service information:

```yaml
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
      description:
        title: Description
        type: string
      owner:
        title: Owning team
        type: string
```

`required` sits at the step object level and lists mandatory property names. If a field is omitted from this list, users can leave it empty unless another rule requires it.

Data types should match what receiving actions expect:

| JSON Schema Type | Example Value | Usage |
| --- | --- | --- |
| `string` | `payments-api` | Names, descriptions, URLs, entity references |
| `number` | `3.5` | CPU, capacity, or ratios |
| `integer` | `3` | Replica count, worker count |
| `boolean` | `true` | Feature toggles |
| `array` | `[staging, production]` | Lists of environments or features |
| `object` | `{region: ap-southeast-1}` | Structured configuration groups |

Do not declare everything as `string` merely to make form entry easier. If an action expects a boolean or number and receives a string, conditional comparisons or input processing may fail.

### 3.2. Length Limits and String Patterns

Common constraints:

- `minLength`: minimum character count.
- `maxLength`: maximum character count.
- `pattern`: regular expression the string must match.
- `format`: standard formats such as `uri` or `email` when supported by the validator and configuration.

Example service name using only lowercase letters, numbers, and hyphens, starting with a letter:

```yaml
name:
  title: Service name
  type: string
  minLength: 3
  maxLength: 40
  pattern: '^[a-z][a-z0-9]*(-[a-z0-9]+)*$'
  description: Lowercase letters, numbers, and hyphens; start with a letter
```

| Value | Result | Reason |
| --- | --- | --- |
| `payments-api` | Valid | Lowercase letters and properly placed hyphen |
| `orders2` | Valid | Ends with a digit |
| `Payments-API` | Invalid | Contains uppercase letters |
| `-payments` | Invalid | Starts with a hyphen |
| `payments_api` | Invalid | Contains an underscore |
| `ab` | Invalid | Shorter than `minLength` |

Test regular expressions against real organizational names. If repository names, package names, or Kubernetes resource names follow different rules, use separate fields with appropriate patterns rather than one regex for everything.

### 3.3. Enums and Numeric Bounds

`enum` restricts choices to a fixed list. For numbers, use `minimum`, `maximum`, and `multipleOf`.

```yaml
environment:
  title: Environment
  type: string
  enum:
    - development
    - staging
    - production
  default: development

replicas:
  title: Replica count
  type: integer
  minimum: 1
  maximum: 12
  default: 2
```

An `enum` list prevents users from typing arbitrary environment names. A `default` gives the form an initial selection, though it does not replace specifying whether the field is required.

### 3.4. Validating Arrays and Objects

When users select multiple environments or enter multiple endpoints, bound the item count and validate individual items.

```yaml
environments:
  title: Environments to create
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

ports:
  title: Application ports
  type: array
  minItems: 1
  uniqueItems: true
  items:
    type: integer
    minimum: 1
    maximum: 65535
```

`uniqueItems` prevents duplicate selections. For an array of objects, declare `items.type: object` and `items.properties` to validate each record, such as a list of databases with name, engine, and version.

### 3.5. Displaying Clear Error Messages

When validation fails, users need to know which field is wrong and how to fix it. Use `description`, `ui:help`, and custom error messages supported by AJV errors.

```yaml
name:
  title: Service name
  type: string
  maxLength: 30
  pattern: '^[a-z][a-z0-9-]*$'
  ui:help: Valid example: orders-api
errorMessage:
  properties:
    name: Service name must be at most 30 characters using lowercase letters, numbers, and hyphens
```

Error messages should state the specific rule. Avoid generic messages like "Invalid data" that leave users guessing what to change.

## 4. Cross-Field Constraints Using dependencies

### 4.1. When One Choice Triggers Additional Fields

For example, a user chooses whether to provision a database. If enabled, the form needs database name and database engine fields; if disabled, those fields are not required.

JSON Schema can use `dependencies` combined with `if/then`:

```yaml
parameters:
  - title: Database configuration
    properties:
      enableDatabase:
        title: Create database?
        type: boolean
        default: false
    dependencies:
      enableDatabase:
        allOf:
          - if:
              properties:
                enableDatabase:
                  const: true
            then:
              properties:
                databaseName:
                  title: Database name
                  type: string
                  pattern: '^[a-z][a-z0-9_]*$'
                databaseEngine:
                  title: Database engine
                  type: string
                  enum:
                    - PostgreSQL
                    - MySQL
              required:
                - databaseName
                - databaseEngine
```

When `enableDatabase` is true, the schema adds both fields and makes them required. When false, the dependent fields are not required under this conditional branch.

### 4.2. Combining Multiple Conditions

A form may have multiple independent toggles, such as enabling a database and enabling a cache. Each condition can add its own fields:

```yaml
parameters:
  - title: Infrastructure options
    ui:order:
      - enableDatabase
      - databaseName
      - enableCache
      - cacheSize
    properties:
      enableDatabase:
        type: boolean
        title: Create database?
        default: false
      enableCache:
        type: boolean
        title: Create cache?
        default: false
    dependencies:
      enableDatabase:
        allOf:
          - if:
              properties:
                enableDatabase:
                  const: true
            then:
              properties:
                databaseName:
                  type: string
                  title: Database name
              required:
                - databaseName
      enableCache:
        allOf:
          - if:
              properties:
                enableCache:
                  const: true
            then:
              properties:
                cacheSize:
                  type: integer
                  title: Cache size (MB)
                  minimum: 64
                  maximum: 8192
              required:
                - cacheSize
```

`ui:order` controls field display order. It does not alter validation conditions or submitted data.

### 4.3. Using if, then, else to Constrain Values

If dependent fields are already declared in the schema and only need conditional requirements or bounds, `if/then/else` can express the rule directly.

For example, production requires at least 2 replicas while other environments allow 1:

```yaml
parameters:
  - title: Deployment configuration
    required:
      - environment
      - replicas
    properties:
      environment:
        type: string
        enum:
          - development
          - staging
          - production
      replicas:
        type: integer
        minimum: 1
        maximum: 12
    allOf:
      - if:
          properties:
            environment:
              const: production
        then:
          properties:
            replicas:
              minimum: 2
```

This rule enforces the relationship between environment and replica count. Choosing `production` and entering `1` fails validation; entering `2` or more satisfies the constraint.

### 4.4. Distinguishing Data Constraints from UI Visibility

`dependencies` and `if/then/else` are JSON Schema rules. They determine which fields belong to the schema and what data is valid. `ui:*` properties primarily govern presentation.

Never treat hiding a field as proof that its data has been validated. If an action requires a field when a feature is enabled, the schema must require that field under the matching condition.

## 5. Displaying Steps Conditionally with when

### 5.1. When a Multi-Step Wizard Is Needed

If `spec.parameters` is an array of multiple `FormStep` objects, `when` can show a step based on values from earlier steps. For instance, the user selects a cloud provider and then enters settings only for that provider.

```yaml
parameters:
  - title: Choose cloud provider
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

  - title: AWS configuration
    when: ${{ parameters.cloudProvider === 'AWS' }}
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
    when: ${{ parameters.cloudProvider === 'GCP' }}
    required:
      - gcpProjectId
    properties:
      gcpProjectId:
        title: GCP project ID
        type: string
        minLength: 6

  - title: Azure configuration
    when: ${{ parameters.cloudProvider === 'Azure' }}
    required:
      - azureSubscriptionId
    properties:
      azureSubscriptionId:
        title: Azure subscription ID
        type: string
```

`when` uses `${{ }}` template expressions. In this example, only the step matching the selected cloud provider appears in the wizard; fields from hidden steps are excluded from the parameter data sent to execution steps.

### 5.2. Supported Expressions

`when` supports common comparison and logical expressions:

| Expression | Meaning |
| --- | --- |
| `${{ parameters.provider === 'AWS' }}` | Equals AWS |
| `${{ parameters.provider !== 'AWS' }}` | Not equal to AWS |
| `${{ parameters.enableDatabase }}` | Checks truthy value |
| `${{ not parameters.enableDatabase }}` | Boolean negation |
| `${{ parameters.enabled and parameters.count > 1 }}` | Combines multiple conditions |
| `${{ parameters.provider \| lower in ["aws", "gcp"] }}` | Membership check after lowercasing |

`when` conditions use Nunjitsu syntax, which is partially compatible with Nunjucks. Custom filters and custom globals are not available in this step-condition context. When an expression is invalid, the step remains visible and its validation still applies.

### 5.3. Notes When Hiding a Step

When a user changes a selection causing a step to become hidden:

- Values already entered in that step are preserved in wizard state.
- Values from hidden steps are stripped from the final parameters passed to `spec.steps`.
- If the user navigates back and re-selects the previous provider, earlier values can be restored.
- Fields shared with visible steps are retained according to Scaffolder's filtering rules.

An important point: **the field referenced in `when` should be validated in an earlier unconditional step**. Because `when` also affects which steps the backend validates, if the controlling field is not validated unconditionally, a user could alter input to bypass a required step.

### 5.4. when Differs from if on Action Steps

| Property | Location | Purpose |
| --- | --- | --- |
| `when` | `spec.parameters[]` | Shows/hides an entire input step |
| `if` | `spec.steps[]` | Determines whether an action step executes |
| `if/then/else` | JSON Schema of a parameter step | Conditionally validates data |

Example `if` on an action step:

```yaml
steps:
  - id: deployProduction
    name: Deploy to production
    if: ${{ parameters.environment === 'production' }}
    action: deploy:service
    input:
      serviceName: ${{ parameters.name }}
```

Action conditions do not replace validation. If the production environment requires an owner, approval, or specific settings, declare them in the schema and enforce them in the backend/action per policy.

## 6. Using Pickers to Validate Referenced Data

### 6.1. OwnerPicker for Ownership Metadata

An owner is an entity reference pointing to a User or Group in the Software Catalog. Letting users type arbitrary strings easily produces broken references. `OwnerPicker` renders a searchable list from the Catalog.

```yaml
owner:
  title: Owning team
  type: string
  description: Team responsible for the service
  ui:field: OwnerPicker
  ui:options:
    catalogFilter:
      kind:
        - Group
```

You can filter further by namespace or entity annotations. For example, allowing only Groups in the `default` namespace:

```yaml
ui:options:
  catalogFilter:
    - kind:
        - Group
      metadata.namespace: default
```

Pickers help users select entities present in the Catalog. Still, actions should recheck the reference at execution time if business logic depends on the entity's existence or current state.

### 6.2. RepoUrlPicker for Repository Locations

`RepoUrlPicker` lets users select host, owner, and repository rather than typing a free-form URL. You can restrict where templates are permitted to publish:

```yaml
repoUrl:
  title: Repository location
  type: string
  ui:field: RepoUrlPicker
  ui:options:
    allowedHosts:
      - github.com
    allowedOwners:
      - acme
      - platform-team
    allowedRepos:
      - service-template
```

`allowedHosts` must correspond to hosts configured in SCM integrations. `allowedOwners` and `allowedRepos` narrow selectable repository targets. This reduces input typos and constrains UI options; actual credentials and write permissions are still enforced by the integration and target Git provider.

### 6.3. Pickers Do Not Replace Business State Verification

An entity might exist when the user opens the form yet be renamed or deleted before the task runs. A repository might exist while the user lacks write permissions. Therefore, pickers are a convenient selection and validation aid; actions must verify critical conditions immediately before causing side effects.

## 7. Custom Fields and Business Validation

### 7.1. When JSON Schema Is Not Enough

JSON Schema fits static rules such as types, lengths, enums, and cross-field constraints. Some business requirements need custom logic:

- Checking whether a service name is already used in the Catalog.
- Verifying an owner reference points to a valid entity.
- Checking whether a repository exists and the user has access.
- Cross-checking configuration against an external system.
- Rendering a picker with dynamic data or specialized UX.

In those cases, write a custom field extension consisting of a React component and a validation function.

### 7.2. Validation for Kebab-Case Service Names

Example string validation function:

```ts
import type { FieldValidation } from '@rjsf/utils';

export const validateServiceName = (
  value: string,
  validation: FieldValidation,
) => {
  const valid = /^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/.test(value);

  if (!valid) {
    validation.addError(
      'Service name must use lowercase letters, numbers, and hyphens',
    );
  }
};
```

This function can be registered alongside the field extension so Scaffolder invokes it during validation. Custom field extensions also provide a React component receiving `formData`, `onChange`, `rawErrors`, `required`, and other UI props.

### 7.3. Asynchronous Validation via the Catalog API

If you need to confirm an entity reference exists, the validator can query the Catalog API:

```ts
import type { FieldValidation } from '@rjsf/utils';
import type { ApiHolder } from '@backstage/core-plugin-api';
import { catalogApiRef } from '@backstage/plugin-catalog-react';

export const validateOwnerExists = async (
  value: string,
  validation: FieldValidation,
  context: { apiHolder: ApiHolder },
) => {
  const catalogApi = context.apiHolder.get(catalogApiRef);
  const entity = await catalogApi?.getEntityByRef(value);

  if (!entity) {
    validation.addError('Owner not found in the Software Catalog');
  }
};
```

Asynchronous validation is useful for lookup-based checks. Handle network errors and Catalog API unavailability explicitly; never turn a connection failure into a conclusion that the entity definitely does not exist.

### 7.4. Registering Custom Field Extensions

In the new frontend system, custom field extensions can be created using `FormFieldBlueprint` and `createFormField` from `@backstage/plugin-scaffolder-react/alpha`. General example:

```ts
import {
  FormFieldBlueprint,
  createFormField,
} from '@backstage/plugin-scaffolder-react/alpha';

import {
  ValidateServiceName,
  validateServiceName,
} from './ValidateServiceName';

export const ValidateServiceNameField = FormFieldBlueprint.make({
  name: 'validate-service-name',
  params: {
    field: async () =>
      createFormField({
        name: 'ValidateServiceName',
        component: ValidateServiceName,
        validation: validateServiceName,
      }),
  },
});
```

After registering the extension in a Scaffolder frontend module, templates use the field by extension name:

```yaml
serviceName:
  title: Service name
  type: string
  ui:field: ValidateServiceName
```

Extension APIs may differ across versions and frontend systems. For apps still on the old frontend system, extension registration differs; check the exact package versions in your project.

### 7.5. Avoid Excessive Coupling to Other Fields

Custom fields can read other fields via form context, yet this increases coupling across fields. Prefer JSON Schema `dependencies` or multiple `FormStep` entries with `when` whenever rules can be expressed in the schema. Only have custom fields read form context when the UX or validation genuinely requires cross-field logic that the schema cannot express cleanly.

## 8. Validating Secrets and API-Submitted Payloads

### 8.1. Using the Secret Field for Credentials

Do not enter tokens or passwords into ordinary string fields. Scaffolder provides the `Secret` field to mark sensitive values:

```yaml
parameters:
  - title: Credential
    required:
      - registryToken
    properties:
      registryToken:
        title: Registry token
        type: string
        ui:field: Secret
```

Secret values are not accessed via `${{ parameters.registryToken }}`; templates use `${{ secrets.registryToken }}`. Values are masked in the review step. Never place secrets into logs, outputs, Catalog metadata, or generated files.

### 8.2. Declaring a Schema for Secrets

You can declare a separate schema under `spec.secrets.schema` to validate secrets when tasks are created via API, such as from CI/CD rather than the UI:

```yaml
spec:
  secrets:
    schema:
      required:
        - REGISTRY_TOKEN
      properties:
        REGISTRY_TOKEN:
          type: string
          description: Token for publishing packages
```

If a task is created without a required secret, the API returns a 400 error describing the missing field. This schema ensures secret inputs meet a minimum structure before the task starts.

### 8.3. Form Data Still Needs Action-Level Validation

Form validation improves UX and eliminates many errors before execution. Yet actions must still validate the data they consume:

- Validate the action's input schema.
- Verify values belong to the organization's allowlists.
- Check access rights for repositories, projects, clusters, or cloud accounts.
- Inspect the current state of resources before creating/updating.
- Handle external API errors cleanly and avoid leaving partial resources behind.
- Never trust user-submitted data solely because it came from the form.

JSON Schema cannot replace IAM, permission policies, business validation, or target system authorization.

## 9. Passing Validated Values to Actions

### 9.1. Using the Right Template Expression Namespace

Form values live in `parameters`. Secrets live in `secrets`. Values passed into `fetch:template`'s skeleton sit under `values` and are then accessed via `values` inside skeleton files.

```yaml
steps:
  - id: fetchBase
    name: Generate source code
    action: fetch:template
    input:
      url: ./skeleton
      values:
        name: ${{ parameters.name }}
        owner: ${{ parameters.owner }}
        enableDatabase: ${{ parameters.enableDatabase }}
        databaseName: ${{ parameters.databaseName }}

  - id: publish
    name: Create repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: ${{ parameters.description }}
```

Do not wrap parameter expressions inside YAML strings when an action expects a boolean or number. A standalone expression `${{ parameters.enableDatabase }}` preserves its boolean type, whereas concatenated text such as `enabled-${{ parameters.enableDatabase }}` becomes a string.

### 9.2. Ensuring Schema Conditions Match Action Conditions

If the form lets users toggle a database on, the database-creation action must use the matching condition:

```yaml
steps:
  - id: createDatabase
    name: Create database
    if: ${{ parameters.enableDatabase }}
    action: database:create
    input:
      name: ${{ parameters.databaseName }}
      engine: ${{ parameters.databaseEngine }}
```

When `enableDatabase` is false, the step does not run. When true, the schema must require `databaseName` and `databaseEngine`. If schema conditions and action conditions diverge, the form might accept inputs that leave the action without required fields, or an action might run on an unintended branch.

### 9.3. Separating Execution Conditions from Permissions

`if` on an action step only controls whether the action executes based on an expression. It is not an authorization mechanism. If a production deployment action must be restricted to specific users, use the Permission Framework and enforce permissions in the backend/action per policy.

## 10. Workflow for Designing and Testing Validation

### 10.1. Design Workflow

1. List the data that the template and each action genuinely need.
2. Classify data types: `string`, `number`, `integer`, `boolean`, `array`, or `object`.
3. Identify mandatory versus optional fields.
4. Set length bounds, `pattern`, `enum`, `min`/`max`, and `uniqueItems`.
5. Identify cross-field relationships: feature toggles, provider choices, environment-specific settings.
6. Use `dependencies`/`if-then-else` for constraints within a single schema.
7. Use `when` when distinct `FormStep` views are needed.
8. Use pickers or custom fields when dynamic lookups are required.
9. Account for secrets and payloads that may be sent directly via API.
10. Ensure actions re-validate inputs before causing side effects.

### 10.2. Test Matrix

Example for a service creation template:

| Test Case | Input | Expected Result |
| --- | --- | --- |
| Missing service name | `name` left blank | Form reports required error |
| Name has uppercase letters | `Payments-API` | Invalid pattern |
| Name too long | Over 40 characters | Violates `maxLength` |
| Owner absent from Catalog | Bad entity reference | Picker cannot select it; custom validator errors if configured |
| Database enabled without name | `enableDatabase=true`, missing `databaseName` | Schema requires `databaseName` |
| Database disabled | `enableDatabase=false` | Database config not required |
| AWS selected | `cloudProvider=AWS` | Displays only AWS configuration step |
| GCP selected | `cloudProvider=GCP` | Displays only GCP configuration step |
| Invalid production settings | `environment=production`, `replicas=1` | Violates conditional `minimum` |
| Valid production settings | `environment=production`, `replicas=2` | Passes validation |
| Duplicate array items | `environments` contains `staging` twice | Violates `uniqueItems` |
| API task missing secret | `REGISTRY_TOKEN` omitted | API returns validation error |
| Direct action call with bad input | Bypass UI, submit invalid input | Action/backend rejects before side effects |

### 10.3. Using the Template Editor

Backstage includes a Template Editor at the default route `/create/edit`. You can use the editor to:

- Load a template and validate YAML.
- Preview the form rendered from the schema.
- Try valid and invalid values.
- Inspect custom field extensions via the Custom Field Explorer.
- Run a dry-run to observe action outputs in a test environment.

Dry-run is useful for verifying template flow, but it does not replace testing actions against external API failures, access rights, and real resources. Use test environments and mock data when exercising steps that cause side effects.

### 10.4. Testing Hidden/Shown Branches and Stale Values

With `when` and `dependencies`, test both enabling and disabling options:

- Enable database, enter a database name, then disable database.
- Select AWS, enter a region, then switch to GCP.
- Switch back to the prior choice and check how previously entered values are restored.
- Confirm fields from hidden branches are excluded from final parameters.
- Verify the field controlling `when` is validated in an unconditional step.
- Submit payloads bypassing the UI to test backend/action enforcement.

Do not test only the happy path. Many cross-field bugs surface only when users change selections after entering data.

## 11. Practical Exercise: Creating a Service Form with Optional Configurations

### Context

The platform team provides a service creation template for DEVOPS_BACKSTAGE. Users must enter service name, description, owner, and repository. They can choose a cloud provider, create a database, or enable a cache.

### Implementation Steps

1. Create template `create-platform-service` with `apiVersion: scaffolder.backstage.io/v1beta3`.
2. Declare the first step with `name`, `description`, and `owner`; use `pattern` and length bounds to validate the name.
3. Use `OwnerPicker` to choose a Group from the Catalog, filtering to the right namespace.
4. Use `RepoUrlPicker` to restrict allowed hosts and repository owners.
5. Declare `cloudProvider` using an `enum` of AWS, GCP, or Azure.
6. Add dedicated `FormStep` sections for each cloud provider controlled via `when`.
7. Add boolean `enableDatabase`; use `dependencies` or `if/then` to require database name and engine when enabled.
8. Add `enableCache`; when enabled, require cache size within an allowed range.
9. Use `Secret` for needed credentials and declare `spec.secrets.schema` if tasks may be triggered via API.
10. Pass parameters with their exact types to `fetch:template` and resource/repository actions.
11. Add action step conditions so database/cache creation steps run only when enabled by the user.
12. Re-validate inputs inside custom actions before calling cloud providers.
13. Open Template Editor, test AWS/GCP/Azure branches, toggle database/cache, and enter invalid inputs.
14. Record validation errors, expected results, and actual results; refine the schema before adding the template to the Catalog.

### Completion Criteria

- Mandatory fields and data types are declared accurately.
- Service names failing the pattern or length limits are rejected.
- Owner and repository are selected from pickers within permitted scopes.
- Cloud provider steps appear only for the matching selection.
- Database/cache settings are required only when those features are enabled.
- Actions run only under matching conditions and re-validate inputs on the backend.
- Secrets are protected and passed via the `secrets` namespace.
- The template passes the valid/invalid and conditional-branch test matrix.

### Self-Check Questions

1. What two kinds of constraints do `required` and `minLength` enforce?
2. Why does `ui:widget` not replace JSON Schema validation?
3. What can `dependencies` combined with `if/then` be used for?
4. How does `when` differ from `if` in `spec.steps`?
5. Why should the field controlling `when` be validated in an unconditional step?
6. What kinds of errors does `OwnerPicker` help reduce?
7. When should you write a custom field extension with asynchronous validation?
8. Why do actions still need to validate inputs even after form validation passes?
9. Is a `Secret` field referenced via `parameters` or `secrets`?
10. Why does a dry-run not replace testing actions in an appropriate environment?

## 12. Principles for Validating Input Data

- Treat `spec.parameters` as a data contract between user and template.
- Declare exact `type`, `required`, `enum`, `pattern`, and bounds for each field.
- Use `dependencies`/`if-then-else` to express cross-field rules within the same schema.
- Use `when` to control input steps based on earlier selections.
- Validate the field controlling `when` in an unconditional step.
- Use `OwnerPicker`/`RepoUrlPicker` to pick entities and repositories within permitted scopes.
- Use custom field extensions for business validation or asynchronous lookups.
- Separate secrets from ordinary parameters and declare `secrets` schemas when needed.
- Validate inputs at the backend/action layer before creating or modifying resources.
- Test valid inputs, invalid inputs, and branch toggling before releasing templates.

## References

- [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/): `spec.parameters` structure, JSON Schema, UI Schema, `OwnerPicker`, and Template Editor.
- [Backstage — Input Examples](https://backstage.io/docs/features/software-templates/input-examples/): patterns, arrays, enums, dependencies, and conditional fields.
- [Backstage — Writing Custom Field Extensions](https://backstage.io/docs/features/software-templates/writing-custom-field-extensions/): custom validation and async validation.
- [Backstage — Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/): configuring the Software Templates feature.
- [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/): authorizing parts of a template.
