# Using uiSchema, Field Extensions, and Entity or Repository Pickers

> **Module:** DEVOPS_BACKSTAGE  
> **Chapter:** Software Templates  
> **Objective:** Design user-friendly Software Template forms with reliable input data using JSON Schema, uiSchema, field extensions, and built-in pickers. This lesson applies to workflows for creating components, selecting owners/systems in the Software Catalog, and choosing target repositories on GitHub, GitLab, or Bitbucket.

## 1. The Role of Forms in Software Templates

A Software Template collects information before generating source code, configuring pipelines, publishing a repository, and registering an entity in the Software Catalog. Typical inputs include component name, owner, System, repository host, organization/project, branch, and deployment options.

If a form relies solely on plain text boxes, users can enter malformed entity references, pick nonexistent owners, mistype SCM hosts, or place repositories in unauthorized organizations. Such errors often surface only when backend actions execute.

Scaffolder uses JSON Schema to define input data and `ui:*` UI properties to control how fields are displayed. Backstage provides field extensions such as `EntityPicker`, `OwnerPicker`, and `RepoUrlPicker`. When built-in fields do not cover a business requirement, you can build custom field extensions using React and custom validation.

## 2. Distinguishing JSON Schema and uiSchema

In `spec.parameters`, each form step is described by JSON Schema combined with UI properties:

| Component | Responsibility | Examples |
| --- | --- | --- |
| JSON Schema | Defines structure, data types, and constraints | `type`, `properties`, `required`, `enum`, `pattern`, `minLength` |
| uiSchema | Controls how fields render and behave interactively | `ui:field`, `ui:widget`, `ui:options`, `ui:placeholder` |

Example JSON Schema for component name and environment:

~~~yaml
parameters:
  - title: Component information
    required:
      - name
      - environment
    properties:
      name:
        title: Component name
        type: string
        minLength: 3
        maxLength: 40
        pattern: '^[a-z0-9]+(-[a-z0-9]+)*$'
      environment:
        title: Environment
        type: string
        enum:
          - development
          - staging
          - production
~~~

JSON Schema constrains string length, naming format, and environment values. These rules apply to the data regardless of whether the user enters it via a text box or a picker.

### 2.1. Customizing Presentation with uiSchema

You can add `ui:*` properties directly to template properties:

~~~yaml
parameters:
  - title: Component information
    required:
      - name
      - description
    properties:
      name:
        title: Component name
        type: string
        pattern: '^[a-z0-9]+(-[a-z0-9]+)*$'
        ui:autofocus: true
        ui:placeholder: payments-api
        ui:help: Use lowercase letters, numbers, and hyphens
      description:
        title: Description
        type: string
        ui:widget: textarea
        ui:options:
          rows: 4
~~~

- `ui:autofocus` focuses the field when the form opens.
- `ui:placeholder` shows hint text inside an empty input.
- `ui:help` provides brief helper text.
- `ui:widget: textarea` selects the textarea widget.
- `ui:options.rows` sets the number of visible rows.

UI properties do not replace `required`, `pattern`, or validation. The backend must still validate data during execution.

### 2.2. Choosing the Right ui:widget and ui:field

| Property | Meaning | Examples |
| --- | --- | --- |
| `ui:widget` | Selects a standard display widget for the data type | `textarea`, `select`, `radio` |
| `ui:field` | Selects a complete field extension | `EntityPicker`, `OwnerPicker`, `RepoUrlPicker`, custom field |
| `ui:options` | Passes configuration to a widget or field extension | `rows`, `catalogFilter`, `allowedHosts` |

Example widget for selecting one value from an enum:

~~~yaml
environment:
  title: Environment
  type: string
  enum:
    - development
    - staging
    - production
  ui:widget: radio
~~~

Example using a field extension to select an entity:

~~~yaml
owner:
  title: Owner
  type: string
  ui:field: OwnerPicker
~~~

Standard widgets only change how values are entered. Field extensions can query the Catalog or SCM, manage state, and perform specialized validation.

## 3. Selecting Entities with EntityPicker and MultiEntityPicker

`EntityPicker` displays a list of entities fetched from the Software Catalog instead of requiring manual entry of entity references.

### 3.1. EntityPicker

Example selecting a System:

~~~yaml
system:
  title: System
  type: string
  description: The System that the new component will belong to
  ui:field: EntityPicker
  ui:options:
    catalogFilter:
      - kind: System
    defaultKind: System
    defaultNamespace: default
    allowArbitraryValues: false
~~~

Key options:

- `catalogFilter`: filters entities via the Catalog API using fields like `kind`, `metadata.namespace`, `spec.type`, or annotations.
- `defaultKind`: default kind when picking an entity.
- `defaultNamespace`: default namespace, usually `default`.
- `allowArbitraryValues`: whether to allow entering values not selected from the Catalog. Set to `false` when a valid existing entity is required.
- `autoSelect`: controls whether to automatically select the highlighted item when the field loses focus.

`allowedKinds` is deprecated in current documentation; use `catalogFilter` for new configurations.

### 3.2. Filtering the Catalog by Multiple Attributes

Example showing only Groups with `spec.type: team`:

~~~yaml
owner:
  title: Owner
  type: string
  ui:field: EntityPicker
  ui:options:
    catalogFilter:
      - kind: Group
        spec.type: team
    allowArbitraryValues: false
~~~

`catalogFilter` can accept multiple filters. The example below allows selecting a User in the `default` namespace or a Group with a team slug annotation:

~~~yaml
approver:
  title: Approver
  type: string
  ui:field: EntityPicker
  ui:options:
    catalogFilter:
      - kind: User
        metadata.namespace: default
      - kind: Group
        metadata.annotations.github.com/team-slug:
          exists: true
    allowArbitraryValues: false
~~~

If the Catalog has not synced Users/Groups or entities lack the filtered metadata, the picker list may appear empty.

### 3.3. MultiEntityPicker

When users need to select multiple entities, use `MultiEntityPicker` with an array schema:

~~~yaml
dependencies:
  title: Dependent components
  type: array
  items:
    type: string
  ui:field: MultiEntityPicker
  ui:options:
    catalogFilter:
      - kind: Component
        spec.type: service
    allowArbitraryValues: false
~~~

The returned value is a list of entity references. Templates can use this list to populate `spec.dependsOn` in `catalog-info.yaml` or pass it to subsequent actions. Do not declare `type: string` for a multi-select field; the schema must match the data type returned by the picker.

## 4. Selecting Owners with OwnerPicker

`OwnerPicker` is a specialized picker for ownership fields. It displays Users or Groups present in the Catalog and supports filtering.

Example selecting a Group as owner:

~~~yaml
owner:
  title: Owner
  type: string
  description: Team accountable for the component
  ui:field: OwnerPicker
  ui:options:
    catalogFilter:
      - kind: Group
        spec.type: team
    defaultNamespace: default
    allowArbitraryValues: false
~~~

If the organization allows individuals to own components, expand the filter:

~~~yaml
owner:
  title: Owner
  type: string
  ui:field: OwnerPicker
  ui:options:
    catalogFilter:
      - kind: Group
      - kind: User
    allowArbitraryValues: false
~~~

Points to remember:

- `OwnerPicker` returns an owner value for the template to use in descriptors, usually an entity reference.
- `catalogFilter` should restrict valid owner types.
- `defaultNamespace` defaults to `default`; specify explicitly if the organization uses another namespace.
- `allowArbitraryValues: false` is helpful when only owners already in the Catalog are accepted.
- Owner represents accountability; it does not grant permissions to users automatically.

If the owner picker does not show an expected team, check whether the Group entity has been ingested and whether its namespace and `spec.type` match the filter.

## 5. Selecting Repositories with RepoUrlPicker

`RepoUrlPicker` integrates with SCM providers configured in Backstage. It lets users select host, owner/organization/project, and repository instead of typing a free-form URL.

Example restricting publishing to GitHub:

~~~yaml
repoUrl:
  title: Repository Location
  type: string
  ui:field: RepoUrlPicker
  ui:options:
    allowedHosts:
      - github.com
~~~

`allowedHosts` must match a host configured in Backstage's SCM integrations, such as `integrations.github`, `integrations.gitlab`, or `integrations.bitbucketCloud`. The picker cannot provide valid options if the host is not configured.

### 5.1. Restricting Target Organizations and Repositories

You can restrict hosts, owners, and repositories:

~~~yaml
repoUrl:
  title: Repository Location
  type: string
  ui:field: RepoUrlPicker
  ui:options:
    allowedHosts:
      - github.com
    allowedOwners:
      - platform-engineering
      - product-teams
    allowedRepos:
      - service-template
      - payments-api
~~~

Commonly used options:

| Option | Effect |
| --- | --- |
| `allowedHosts` | Permits only selected SCM hosts |
| `allowedOrganizations` | Restricts organizations |
| `allowedProjects` | Restricts projects on providers that support them |
| `allowedOwners` | Restricts users/groups/namespaces owning the repository |
| `allowedRepos` | Restricts repository names |
| `ownerLabel`, `ownerDescription` | Customizes label and help text for owner/namespace |
| `repoLabel`, `repoDescription` | Customizes label and help text for repository |
| `disableRepoAutocomplete` | Disables repository autocomplete and shows a text input |

Declare only options relevant to the SCM providers supported by the template. The meaning of owner/project may differ across GitHub, GitLab, and Bitbucket.

### 5.2. Using User Credentials for SCM

When a repository must be published on behalf of the logged-in user, request user OAuth credentials via `requestUserCredentials`:

~~~yaml
repoUrl:
  title: Repository Location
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
~~~

`secretsKey` sets the key name in the template `secrets` context. `additionalScopes` requests extra provider-specific scopes when operations need additional permissions. Request only the scopes genuinely required.

The publish action can consume the credential:

~~~yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      token: ${{ secrets.USER_OAUTH_TOKEN }}
~~~

The token is accessed via `secrets`, not `parameters`. Do not expose tokens in the review screen, logs, or task outputs.

For this flow to work, the application must configure the corresponding authentication provider and `ScmAuthApi`.

### 5.3. RepoOwnerPicker and RepoBranchPicker

Two additional pickers are available when forms need owner or branch autocomplete:

~~~yaml
repoOwner:
  title: Repository Owner
  type: string
  ui:field: RepoOwnerPicker
  ui:options:
    host: github.com
    excludedOwners:
      - backstage
    requestUserCredentials:
      secretsKey: USER_OAUTH_TOKEN

repoBranch:
  title: Repository Branch
  type: string
  ui:field: RepoBranchPicker
  ui:options:
    requestUserCredentials:
      secretsKey: USER_OAUTH_TOKEN
~~~

`RepoOwnerPicker` needs `host` and `requestUserCredentials` for autocomplete. `RepoBranchPicker` also requires user credentials to fetch branch lists. The same `secretsKey` can be shared with `RepoUrlPicker` to reuse credentials within the template `secrets` context.

## 6. Creating Custom Field Extensions When Built-in Pickers Are Insufficient

Built-in pickers address many common cases. Custom field extensions fit when you need:

- A service tier or cloud region picker following internal rules.
- An input field with autocomplete suggestions from an internal API.
- Complex validation such as verifying a name is not yet taken.
- A field displaying aggregated info while storing one normalized value.
- A multi-value selector with a custom UX.

A field extension combines three pieces:

1. **Field name:** the identifier called by templates via `ui:field`.
2. **React component:** renders the input and updates `formData` via `onChange`.
3. **Validation function:** validates data and reports errors via `FieldValidation`.

Custom field extensions run in the frontend to assist input. Backend actions must still validate inputs before causing side effects.

### 6.1. Creating the Component and Validation

Example field enforcing kebab-case component names:

~~~typescript
import { FieldExtensionComponentProps } from '@backstage/plugin-scaffolder-react';
import type { FieldValidation } from '@rjsf/utils';
import TextField from '@material-ui/core/TextField';

export const KebabCaseField = ({
  onChange,
  rawErrors,
  required,
  formData,
}: FieldExtensionComponentProps<string>) => (
  <TextField
    label="Component name"
    value={formData ?? ''}
    required={required}
    error={Boolean(rawErrors?.length)}
    helperText={rawErrors?.[0] ?? 'Example: payments-api'}
    onChange={event => onChange(event.target.value)}
  />
);

export const validateKebabCase = (
  value: string,
  validation: FieldValidation,
) => {
  const pattern = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

  if (value && !pattern.test(value)) {
    validation.addError(
      'Use only lowercase letters, numbers, and hyphens between words.',
    );
  }
};
~~~

The component receives the current value via `formData`, calls `onChange` as the user types, and displays errors via `rawErrors`. The validation function checks the format and calls `validation.addError` when invalid.

In templates, reference the field extension by its registered name:

~~~yaml
name:
  title: Component name
  type: string
  ui:field: KebabCase
  ui:placeholder: payments-api
~~~

If you also use JSON Schema `pattern` for the same rule, keep both rules aligned.

### 6.2. Asynchronous Validation with the Catalog API

Validation may require a lookup, such as verifying an entity reference exists. A field extension can use APIs through `ApiHolder` in the validation context:

~~~typescript
import type { FieldValidation } from '@rjsf/utils';
import type { ApiHolder } from '@backstage/core-plugin-api';
import { catalogApiRef } from '@backstage/plugin-catalog-react';

export const validateCatalogEntity = async (
  value: string,
  validation: FieldValidation,
  context: { apiHolder: ApiHolder },
) => {
  if (!value) {
    return;
  }

  const catalogApi = context.apiHolder.get(catalogApiRef);
  const entity = await catalogApi?.getEntityByRef(value);

  if (!entity) {
    validation.addError('Entity does not exist in the Software Catalog.');
  }
};
~~~

Asynchronous validation suits checks depending on the Catalog or internal APIs. Handle unavailable APIs, network errors, and access errors gracefully. Never rely on frontend validation as the sole guarantee because data can change after form validation; backend actions must recheck during execution.

## 7. Registering Custom Field Extensions in Backstage

Registration depends on which frontend system your application uses. Backstage provides separate instructions for the new frontend system and the old frontend system.

### 7.1. New Frontend System

In the new frontend system, current documentation uses `FormFieldBlueprint` and `createFormField` from the alpha entry point of the Scaffolder React package:

~~~typescript
import {
  FormFieldBlueprint,
  createFormField,
} from '@backstage/plugin-scaffolder-react/alpha';

import {
  KebabCaseField,
  validateKebabCase,
} from './KebabCaseField';

export const KebabCaseFieldExtension = FormFieldBlueprint.make({
  name: 'kebab-case-field',
  params: {
    field: async () =>
      createFormField({
        name: 'KebabCase',
        component: KebabCaseField,
        validation: validateKebabCase,
      }),
  },
});
~~~

Create a frontend module for the Scaffolder plugin:

~~~typescript
import { createFrontendModule } from '@backstage/frontend-plugin-api';
import { KebabCaseFieldExtension } from './KebabCaseFieldExtension';

export const scaffolderCustomizations = createFrontendModule({
  pluginId: 'scaffolder',
  extensions: [KebabCaseFieldExtension],
});
~~~

Add the module to `createApp`:

~~~typescript
import { createApp } from '@backstage/frontend-defaults';
import { scaffolderCustomizations } from './scaffolder/scaffolderModule';

const app = createApp({
  features: [scaffolderCustomizations],
});

export default app.createRoot();
~~~

Once the module is loaded, templates can use `ui:field: KebabCase`.

### 7.2. Old Frontend System

Older applications typically register field extensions via the Scaffolder plugin:

~~~typescript
const customFieldExtension = scaffolderPlugin.provide(
  createScaffolderFieldExtension({
    name: 'KebabCase',
    component: KebabCaseField,
    validation: validateKebabCase,
  }),
);
~~~

This applies to the old frontend system. Import paths and APIs may have moved or been deprecated in newer versions. Do not mix registration patterns between the two frontend systems; identify your app's architecture and follow the matching documentation.

## 8. Using ui:options for Custom Fields

Custom fields can receive custom configuration through `ui:options`. For example, a field allowing organizations to configure a service name prefix:

~~~yaml
serviceName:
  title: Service name
  type: string
  ui:field: ServiceNamePicker
  ui:options:
    prefix: team-
    maxLength: 40
~~~

Inside the component, read options from `uiSchema['ui:options']`. Define an options schema to validate types and produce clear documentation for template authors.

In the new frontend system, `createFormField` supports declaring the extension's schema. Current Backstage docs demonstrate `makeFieldSchemaFromZod` to derive both schema and TypeScript types from a single Zod definition:

~~~typescript
import { z } from 'zod/v3';
import { makeFieldSchemaFromZod } from '@backstage/plugin-scaffolder';

const serviceNameSchema = makeFieldSchemaFromZod(
  z.string(),
  z.object({
    prefix: z.string().optional(),
    maxLength: z.number().int().positive().optional(),
  }),
);

export const ServiceNamePickerSchema = serviceNameSchema.schema;
export type ServiceNamePickerProps = typeof serviceNameSchema.type;
~~~

Options should have sensible defaults and validation. Never place credentials or sensitive data in `ui:options`; it is form configuration readable directly from the template definition.

## 9. Combining Pickers in a Complete Software Template

The following example creates a new component, requires a valid owner and system, picks a GitHub repository in an allowed organization, and registers the entity after publishing.

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: create-service
  title: Create a new service
  description: Create a repository and register the component in the Catalog
spec:
  owner: group:default/platform
  type: service
  parameters:
    - title: Component information
      required:
        - name
        - owner
        - system
      properties:
        name:
          title: Component name
          type: string
          pattern: '^[a-z0-9]+(-[a-z0-9]+)*$'
          ui:field: KebabCase
          ui:placeholder: payments-api
        owner:
          title: Owner
          type: string
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              - kind: Group
                spec.type: team
            allowArbitraryValues: false
        system:
          title: System
          type: string
          ui:field: EntityPicker
          ui:options:
            catalogFilter:
              - kind: System
            defaultKind: System
            allowArbitraryValues: false

    - title: Repository
      required:
        - repoUrl
      properties:
        repoUrl:
          title: Repository Location
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
            allowedOrganizations:
              - platform-engineering
            requestUserCredentials:
              secretsKey: USER_OAUTH_TOKEN

  steps:
    - id: fetch
      name: Generate content from skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          owner: ${{ parameters.owner }}
          system: ${{ parameters.system }}

    - id: publish
      name: Publish repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
        token: ${{ secrets.USER_OAUTH_TOKEN }}
        description: Service ${{ parameters.name }}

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

This example assumes the app has registered the corresponding actions, GitHub integration, and required OAuth provider. `KebabCase` is a custom field registered in the frontend. The skeleton must use `name`, `owner`, and `system` to generate a descriptor compliant with the Catalog schema.

## 10. Using the Secret Field Properly

Some forms must collect passwords, tokens, or credentials. Never use a standard text box assuming `ui:widget: password` is sufficient protection.

Scaffolder provides the built-in `Secret` field to route values into the template `secrets` context:

~~~yaml
parameters:
  - title: Credentials
    properties:
      deployToken:
        title: Deployment token
        type: string
        ui:field: Secret
~~~

In actions, access it via:

~~~yaml
steps:
  - id: deploy
    name: Deploy
    action: company:deploy
    input:
      token: ${{ secrets.deployToken }}
~~~

Secret values are handled separately and masked in the review step; do not access them via `parameters.deployToken`. Avoid writing secrets to task outputs, logs, or generated repositories. Backend actions must still safeguard tokens and avoid logging them.

## 11. Inter-Field Dependencies and Multi-Step Forms

A template can split `spec.parameters` into multiple steps so users complete them sequentially:

1. Component details.
2. Owner and System.
3. Repository.
4. Deployment options.

Each step has its own JSON Schema. Custom fields can read other fields via form context, though doing so introduces coupling across the form and should be minimized where possible.

If you need to control step visibility based on previous answers, use the form step `when` condition according to your version's documentation. Distinguish frontend form visibility conditions from backend step execution conditions; they serve different purposes.

Design principles:

- Group fields sharing the same context into one step.
- Place required fields and validations on the appropriate step.
- Use `catalogFilter` to filter entities rather than fetching everything and filtering manually in the component.
- Avoid custom fields that depend on many other fields if inputs can be normalized into a self-contained field.
- Never use conditional field hiding as an authorization mechanism.
- The backend must recheck parameters that govern provisioned resources or executed actions.

## 12. Verification, Preview, and Troubleshooting

### 12.1. Previewing Templates

Before adding a template to the Catalog, verify:

- Template YAML is valid and `apiVersion` is correct.
- Each property has a type matching its field extension.
- Names in `ui:field` match registered extensions.
- `ui:options` conforms to the picker/extension schema.
- Required fields and JSON Schema validation behave properly.
- Form values flow accurately to `fetch:template`, publish action, and Catalog register.

Use the Scaffolder UI and version-appropriate preview/dry-run features to inspect the form, verify values, and simulate actions.

### 12.2. Custom Field Explorer

Backstage provides the Custom Field Explorer at the default route `/create/edit` in documented configurations. This tool lets you browse field extensions, test inputs, and verify validation before embedding them in full templates.

To make a custom field discoverable along with its options, declare schemas for both the return value and `ui:options`. For the new frontend system, follow the `FormFieldBlueprint` and schema guidelines.

### 12.3. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Field renders as a plain text box | Misspelled `ui:field` or unregistered extension | Check extension registration and field name |
| Picker shows no options | Empty Catalog, wrong filter, or missing read permissions | Check Catalog entities, namespace, kind, and filter |
| Owner does not appear | Group/User does not exist or `spec.type` mismatch | Check provider and `catalogFilter` |
| `EntityPicker` accepts invalid values | `allowArbitraryValues` is enabled | Set to `false` if only existing entities are allowed |
| `RepoUrlPicker` has no hosts | Host missing in `integrations` or wrong `allowedHosts` | Check SCM integration and host config |
| `RepoOwnerPicker` lacks autocomplete | Missing `host` or user credentials | Configure `host`, `requestUserCredentials`, and `ScmAuthApi` |
| `RepoBranchPicker` shows no branches | Missing credentials or repository not properly selected | Verify user OAuth, host, and repository |
| Publish action returns 401/403 | Expired token or missing permissions | Verify OAuth scopes, SCM permissions, and credential mode |
| Template reports invalid field | JSON Schema type mismatches picker output | Fix `type`, `items`, `required` |
| Custom validation never runs | Extension unregistered or wrong validator signature | Check module, component, and validator |
| Catalog API validation always errors | `apiHolder` lacks `catalogApiRef` or API failure | Verify API registration, permissions, and network |
| Secret appears in output | Read from `parameters` or logged | Use `ui:field: Secret`, `secrets` context, and redaction |

## 13. Practical Exercise: Building a Form to Select Owner, System, and Repository

### Objective

Create a template `create-service` allowing users to enter a compliant component name, pick a Group owner from the Catalog, pick a System, select a GitHub organization and target repository, then publish the skeleton and register the new entity.

### Steps

1. Declare `spec.parameters` with JSON Schema for `name`, `owner`, `system`, and `repoUrl`.
2. Use `pattern` to validate the component name.
3. Use `OwnerPicker` with `catalogFilter` showing only Groups having `spec.type: team`.
4. Use `EntityPicker` filtered to `kind: System`.
5. Use `RepoUrlPicker` restricting `allowedHosts` to `github.com` and the lab organization.
6. Configure `requestUserCredentials` if the publish action uses a user token.
7. Register the custom field `KebabCase` if inline form validation is desired.
8. Add steps for `fetch:template`, `publish:github`, and `catalog:register`.
9. Run preview, verify the form, and test valid/invalid inputs.
10. Execute the template against a lab repository and verify the entity appears in the Catalog.

### Test Matrix

| Test Case | Expected Result |
| --- | --- |
| Name `payments-api` | Valid |
| Name `Payments API` | Rejected by validation |
| Owner is an existing Group | Selectable |
| Typed owner not in Catalog | Rejected when `allowArbitraryValues: false` |
| Existing System | Selectable |
| Repository on disallowed host | Unavailable or rejected |
| User denies SCM OAuth credential | Publish requiring auth fails clearly |
| Token lacks repo creation permission | Publish action errors; no bogus entity registered |
| Template succeeds | Repository created and entity registered |

### Completion Criteria

- Form renders the expected widgets/pickers.
- Owner and System return valid entity references.
- Repository URL obeys the allowlist.
- Custom field is registered and validation works.
- Form data passes accurately to actions.
- Credentials travel via the `secrets` context, never `parameters` or logs.
- Backend actions check permissions and inputs before creating repositories.

## 14. Pitfalls to Avoid

- **Confusing JSON Schema with uiSchema:** a polished UI does not substitute for data validation.
- **Using `ui:widget` instead of `ui:field`:** standard widgets do not provide Catalog/SCM querying like field extensions.
- **Using `allowedKinds`:** deprecated option; use `catalogFilter`.
- **Permitting arbitrary values unnecessarily:** entity references might point to nonexistent entities.
- **Forgetting SCM integration:** `RepoUrlPicker` requires the host to be configured under integrations.
- **Missing user OAuth flow:** user-scoped autocomplete/publishing needs an authentication provider and `ScmAuthApi`.
- **Confusing parameter tokens with secrets:** secrets must come from the `secrets` context.
- **Validating only on the frontend:** APIs and backend actions still must verify inputs.
- **Registering field extensions for the wrong frontend system:** old and new frontend systems wire extensions differently.
- **Overly coupled custom fields:** forms become brittle and hard to maintain.
- **Treating pickers as authorization:** UI filters do not replace backend authorization.

## 15. Pre-Release Software Template Checklist

- [ ] JSON Schema declares `type`, `required`, and constraints for every field.
- [ ] `uiSchema` handles only presentation and widgets.
- [ ] `ui:widget` and `ui:field` are used for their intended purposes.
- [ ] `ui:options` matches the target field extension.
- [ ] `EntityPicker`/`MultiEntityPicker` uses proper `catalogFilter`.
- [ ] `OwnerPicker` shows only valid owners.
- [ ] `allowArbitraryValues` is disabled when real entities are required.
- [ ] `RepoUrlPicker` allows only approved hosts, organizations, and owners.
- [ ] SCM integrations and auth providers are configured.
- [ ] `requestUserCredentials` requests only necessary scopes.
- [ ] Tokens pass via the `secrets` context, not `parameters`.
- [ ] Custom fields include component, validation, and options schemas where needed.
- [ ] Field extensions are registered for the right frontend system.
- [ ] Asynchronous validation handles API errors and timeouts.
- [ ] Backend actions recheck data and permissions before side effects.
- [ ] Forms are previewed and tested with both valid and invalid inputs.
- [ ] Task logs and outputs do not leak credentials.

## References

- [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/): JSON Schema, uiSchema, form steps, RepoUrlPicker, OwnerPicker, and user OAuth tokens.
- [Backstage — ui:options Examples](https://backstage.io/docs/features/software-templates/ui-options-examples/): configuring EntityPicker, MultiEntityPicker, OwnerPicker, and repository pickers.
- [Backstage — Writing Custom Field Extensions](https://backstage.io/docs/features/software-templates/writing-custom-field-extensions/): component, validation, async validation, and registering field extensions in the new frontend system.
- [Backstage — Writing Custom Field Extensions (Old Frontend System)](https://backstage.io/docs/features/software-templates/writing-custom-field-extensions--old/): registration in apps using the old frontend system.
- [Backstage — Software Templates](https://backstage.io/docs/features/software-templates/): Scaffolder overview and component creation lifecycle.
- [React JSON Schema Form](https://rjsf-team.github.io/react-jsonschema-form/): JSON Schema, uiSchema, and widgets used in forms.

> **Version note:** Software Templates use `scaffolder.backstage.io/v1beta3` in these examples. Field extension APIs and registration depend on the frontend system; current new frontend system docs use `FormFieldBlueprint`/`createFormField`, whereas the old frontend system uses `scaffolderPlugin.provide`. Verify the exact packages and versions pinned by your Backstage application before applying.
