# Declaring Input Schemas, Output Schemas, and Action Descriptions

## Learning Objectives

After this lesson, you will be able to:

1. Explain the role of custom actions in Scaffolder and distinguish the action contract from Software Template form parameters.
2. Declare `schema.input` with Zod to describe data types, required fields, optional fields, and validation.
3. Declare `schema.output` to publish values returned by the action for subsequent steps.
4. Write `description` and `examples` that help template authors use the action correctly.
5. Implement `handler(ctx)`, read `ctx.input`, write logs, and emit outputs via `ctx.output`.
6. Register a custom action in a Scaffolder backend module and add the module to the backend.
7. Test schemas, handlers, outputs, dry runs, and necessary permission rules.

> **DEVOPS_BACKSTAGE Context:** The developer portal combines Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience, while integrating DevOps tooling, identity management, and safe deployments. Custom actions are the extension point enabling templates to execute organization-specific operations—such as generating service metadata, requesting deployment environments, registering in an internal system, or calling platform APIs. Clear schemas allow teams to reuse actions without guessing input/output structures.

## 1. Custom Actions as a Contract Between Templates and the Backend

A Software Template describes the steps of a workflow. Each entry in `spec.steps` calls an action by ID and passes data through `input`:

```yaml
steps:
  - id: writeCatalog
    name: Create Catalog descriptor
    action: devops:service:write-catalog
    input:
      componentName: payment-api
      ownerRef: group:default/payments
      lifecycle: production
```

The action is responsible for receiving data, validating it, and performing the work. It may create files in the workspace, call external APIs, provision resources, or return information for subsequent steps.

A custom action is created using `createTemplateAction`. The action configuration defines:

| Component | Role |
| --- | --- |
| `id` | Unique name used by templates in `action` |
| `description` | Short description of the action's purpose |
| `schema.input` | Input data contract |
| `schema.output` | Output data contract |
| `examples` | Sample templates demonstrating how to use the action |
| `handler` | Execution logic for the action |
| `supportsDryRun` | Indicates whether the action supports simulation |

`schema.input` and `schema.output` form the backend contract. They give the action explicit data types, validate inputs, and supply metadata to the Scaffolder system. Templates can consume a step's output using the expression `${{ steps.<stepId>.output.<field> }}`.

## 2. Distinguishing Template Parameters from Action Schemas

Two schema layers are frequently confused:

| Aspect | Template parameters | Custom action schema |
| --- | --- | --- |
| Where declared | Template `spec.parameters` | `schema.input` and `schema.output` in TypeScript |
| Purpose | Collect data from users through a form | Define data the action accepts and returns |
| Technology | JSON Schema and UI schema | Zod in the current API |
| Consumers | Scaffolder frontend and template workflow | Scaffolder backend, action handler, and action documentation |
| Examples | `componentName`, `owner`, `repoUrl` | `componentName`, `ownerRef`, `entityRef`, `catalogInfoPath` |

For example, a form can collect a service name and owner via `spec.parameters`. An action then receives those two values via `schema.input`, writes `catalog-info.yaml`, and returns `entityRef` in `schema.output`.

Template parameters do not replace action schemas. Conversely, action schemas do not automatically generate user input forms. Both layers must be defined and data must be mapped accurately between them.

### 2.1. Zod Schemas in the Current API

Current Backstage versions use Zod to declare `createTemplateAction` inputs and outputs. Example type import:

```ts
import { type z } from 'zod/v3';
```

Schemas are declared via callbacks receiving the Zod instance:

```ts
schema: {
  input: {
    componentName: z =>
      z.string({ description: 'Component name in the Catalog' }),
  },
}
```

Backstage converts Zod schemas into JSON Schema for internal use. This preserves TypeScript type safety while ensuring action metadata is published consistently.

Some older Backstage projects may still use direct JSON Schema definitions or legacy Zod APIs. Verify your project's `@backstage/plugin-scaffolder-node` version before copying examples. Current Zod APIs and legacy formats should not be mixed in the same action definition.

## 3. Declaring the Input Schema

`schema.input` describes the values the handler can read via `ctx.input`. Each field should have a stable name, data type, and short description.

Example:

```ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { type z } from 'zod/v3';

export const createValidateServiceAction = () =>
  createTemplateAction({
    id: 'devops:service:validate',
    description: 'Validate incoming metadata for a new service.',
    schema: {
      input: {
        componentName: z =>
          z
            .string({
              description: 'Component name following kebab-case conventions.',
            })
            .min(3)
            .max(40)
            .regex(/^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/),

        ownerRef: z =>
          z.string({
            description: 'Entity reference of the owning Group, e.g. group:default/payments.',
          }),

        lifecycle: z =>
          z.enum(['experimental', 'production', 'deprecated']),

        tags: z =>
          z
            .array(z.string())
            .optional(),
      },
      output: {
        componentName: z => z.string(),
        ownerRef: z => z.string(),
        lifecycle: z => z.enum(['experimental', 'production', 'deprecated']),
        tagCount: z => z.number().int(),
      },
    },
    async handler(ctx) {
      const { componentName, ownerRef, lifecycle, tags } = ctx.input;

      ctx.logger.info(
        'Validated service metadata for ' + componentName,
      );

      ctx.output('componentName', componentName);
      ctx.output('ownerRef', ownerRef);
      ctx.output('lifecycle', lifecycle);
      ctx.output('tagCount', tags?.length ?? 0);
    },
  });
```

In this example, the action accepts three required fields and one optional field. Zod defines the data types and enforces basic validation rules right at the action boundary.

### 3.1. Commonly Used Data Types

| Type | Zod | Use case |
| --- | --- | --- |
| String | `z.string()` | Names, URLs, entity references |
| Number | `z.number()` | Timeouts, quotas, counts |
| Integer | `z.number().int()` | Replicas, ports, retry counts |
| Boolean | `z.boolean()` | Feature toggles |
| Enum | `z.enum([...])` | Lifecycle, environment, status |
| Array | `z.array(z.string())` | Lists of tags or environments |
| Object | `z.object({...})` | Configuration with nested subfields |

Validators can be chained together:

```ts
schema: {
  input: {
    serviceName: z =>
      z.string().min(3).max(40).regex(/^[a-z0-9-]+$/),

    replicas: z =>
      z.number().int().min(1).max(10).default(2),

    environment: z =>
      z.enum(['development', 'staging', 'production']),

    description: z =>
      z.string().max(200).optional(),

    labels: z =>
      z.array(z.string()).max(20).optional(),
  },
}
```

### 3.2. Required, Optional, and Default

- Fields without `optional()` or `default()` are normally required in the input object.
- `optional()` allows the field to be omitted.
- `default(value)` provides a fallback value when the input is `undefined`.
- `nullable()` permits `null`; this differs from omitting the field.

Do not use `default` to mask a field that is mandatory from a business perspective. If an action cannot operate without an owner or environment, require that field in the schema and return an understandable error.

### 3.3. Structural Validation vs. Business Validation

Zod is well suited for static structural checks such as:

- Non-empty strings, lengths, and patterns.
- Integers within a range.
- Values belonging to an enum.
- Objects containing required fields.
- Arrays not exceeding an item count limit.

Conditions that require querying external systems must be checked inside the handler or a service called by the handler, such as:

- Does the owner Group actually exist in the Catalog?
- Is the service name already taken in that namespace?
- Is the user running the template authorized to create a production environment?
- Does the repository belong to an approved organization?

A valid schema only proves the data has the expected shape. It does not prove the user is authorized to perform the action or that external resources exist.

## 4. Declaring the Output Schema

`schema.output` describes the values an action emits via `ctx.output`. This serves as the contract for downstream steps to reference.

Example:

```ts
schema: {
  input: {
    componentName: z =>
      z.string({ description: 'Component name to register.' }),
  },
  output: {
    entityRef: z =>
      z.string({ description: 'Entity reference of the newly created Component.' }),

    catalogInfoPath: z =>
      z.string({ description: 'Path to the descriptor inside the workspace.' }),
  },
},
```

Inside the handler:

```ts
ctx.output('entityRef', 'component:default/payment-api');
ctx.output('catalogInfoPath', 'catalog-info.yaml');
```

Field names passed to `ctx.output` must match keys declared in `schema.output`. Actual emitted values must match the declared types.

### 4.1. Consuming Outputs in Subsequent Steps

If a step has ID `writeCatalog`, the template can read its output using:

```yaml
steps:
  - id: writeCatalog
    action: devops:service:write-catalog
    input:
      componentName: payment-api
      ownerRef: group:default/payments
      lifecycle: production

  - id: logResult
    action: debug:log
    input:
      message: ${{ steps.writeCatalog.output.entityRef }}
```

Output schemas let template authors know what an action can return. Keep outputs stable and clearly named; templates should never depend on implicit values that the action does not declare.

If an action does not need to return data to subsequent steps, `schema.output` can be omitted and `ctx.output` does not need to be called. If outputs exist, declare every field that templates need to consume.

## 5. Action Descriptions and Usage Examples

### 5.1. Action-Level Description

The `description` property summarizes the overall purpose of the action:

```ts
createTemplateAction({
  id: 'devops:service:write-catalog',
  description:
    'Write a Component Catalog descriptor into the Scaffolder workspace.',
  // schema and handler
});
```

Action descriptions appear in the action directory at `/create/actions`. Write a concise sentence answering three questions:

- What does the action do?
- Which system or resource does it affect?
- When should a template author use this action?

Avoid vague descriptions such as "Run custom logic" or "Handle service." Descriptions should be specific enough for others to select the right action.

### 5.2. Field-Level Descriptions

Individual field descriptions help template authors understand inputs and outputs:

```ts
schema: {
  input: {
    ownerRef: z =>
      z.string({
        description:
          'Entity reference of the responsible Group, e.g. group:default/platform-engineering.',
      }),
  },
  output: {
    entityRef: z =>
      z.string({
        description:
          'Canonical entity reference of the Component created in the Catalog.',
      }),
  },
}
```

Document formats, units, or examples when a field follows a specific convention. For instance, `timeoutSeconds` is clearer than `timeout` because it communicates the unit.

### 5.3. Template Examples

The `examples` property provides sample template snippets demonstrating how to use the action. Examples are displayed on `/create/actions` for developers to reference.

```ts
import yaml from 'yaml';

const examples = [
  {
    description: 'Create a descriptor for a backend service.',
    example: yaml.stringify({
      steps: [
        {
          id: 'writeCatalog',
          name: 'Write Catalog descriptor',
          action: 'devops:service:write-catalog',
          input: {
            componentName: 'payment-api',
            ownerRef: 'group:default/payments',
            lifecycle: 'production',
          },
        },
      ],
    }),
  },
];
```

Then pass `examples` into `createTemplateAction`:

```ts
return createTemplateAction({
  id: 'devops:service:write-catalog',
  description: 'Write a Catalog descriptor for a Component.',
  examples,
  schema: {
    // input and output
  },
  async handler(ctx) {
    // action logic
  },
});
```

Provide examples representing common usages, optional fields, and valid input combinations. Examples must work against the registered action; never include hypothetical inputs or fields absent from the schema.

## 6. Writing the Handler and Emitting Outputs

The handler executes the action's logic. The current context provides several commonly used properties:

| Context | Purpose |
| --- | --- |
| `ctx.input` | Input validated against the schema |
| `ctx.output` | Emit output values matching the schema |
| `ctx.logger` | Write logs during execution |
| `ctx.workspacePath` | Path to the task workspace |
| `ctx.baseUrl` | Source location of the template |
| `ctx.metadata` | Template metadata, including template name |
| `ctx.checkpoint` | Supports skipping completed work during task recovery |
| `createTemporaryDirectory` | Create a temporary directory for intermediate data |

Example action writing a descriptor into the workspace:

```ts
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import fs from 'fs-extra';
import yaml from 'yaml';
import { type z } from 'zod/v3';

export const createServiceCatalogAction = () =>
  createTemplateAction({
    id: 'devops:service:write-catalog',
    description: 'Write a Component Catalog descriptor into the workspace.',
    schema: {
      input: {
        componentName: z =>
          z
            .string({ description: 'Component name in kebab-case.' })
            .min(3)
            .max(40)
            .regex(/^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/),

        ownerRef: z =>
          z.string({
            description: 'Entity reference of the owning Group.',
          }),

        lifecycle: z =>
          z.enum(['experimental', 'production', 'deprecated']),
      },
      output: {
        entityRef: z =>
          z.string({ description: 'Entity reference of the Component.' }),

        catalogInfoPath: z =>
          z.string({ description: 'Path of the descriptor written.' }),
      },
    },
    async handler(ctx) {
      const { componentName, ownerRef, lifecycle } = ctx.input;
      const catalogInfoPath = 'catalog-info.yaml';

      const descriptor = {
        apiVersion: 'backstage.io/v1alpha1',
        kind: 'Component',
        metadata: {
          name: componentName,
        },
        spec: {
          type: 'service',
          lifecycle,
          owner: ownerRef,
        },
      };

      const outputPath = resolveSafeChildPath(
        ctx.workspacePath,
        catalogInfoPath,
      );

      await fs.outputFile(outputPath, yaml.stringify(descriptor), 'utf8');

      const entityRef = 'component:default/' + componentName;

      ctx.output('entityRef', entityRef);
      ctx.output('catalogInfoPath', catalogInfoPath);

      ctx.logger.info('Wrote Catalog descriptor for ' + entityRef);
    },
  });
```

This example shows a complete handler:

1. Reads inputs already validated by the schema.
2. Constructs the entity descriptor.
3. Uses `resolveSafeChildPath` to keep the file inside the workspace.
4. Writes the descriptor to a file.
5. Emits outputs with the declared names and types.
6. Logs the outcome without sensitive data.

In a real system, if an action calls the Catalog or DevOps APIs, inject the needed service/client into the action factory. Do not instantiate clients ad hoc on every handler invocation when the client needs configuration, connection pooling, or credential management.

## 7. Registering Custom Actions in a Backend Module

In the New Backend System, the standard approach is creating a `scaffolder-backend-module` and registering actions through `scaffolderActionsExtensionPoint`.

You can scaffold the module using the Backstage CLI:

```bash
yarn backstage-cli new
```

Select `scaffolder-backend-module`, name the package following repository conventions, and place actions in `src/actions`.

Example module registering an action:

```ts
import { createBackendModule } from '@backstage/backend-plugin-api';
import { scaffolderActionsExtensionPoint } from '@backstage/plugin-scaffolder-node';
import { createServiceCatalogAction } from './actions/createServiceCatalogAction';

export const scaffolderModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'devops-service-actions',
  register(env) {
    env.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
      },
      async init({ scaffolder }) {
        scaffolder.addActions(createServiceCatalogAction());
      },
    });
  },
});
```

Add the created module to the backend entry point:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@internal/plugin-scaffolder-backend-module-devops'));

backend.start();
```

The package name in `import` must match the actual package created by the CLI. Ensure the backend includes the Scaffolder plugin and the module is initialized in the backend deployment.

**Version compatibility note:** In some older versions, `scaffolderActionsExtensionPoint` was imported from `@backstage/plugin-scaffolder-node/alpha`. In newer versions, the extension point moved to the main export. Verify the exports of your installed package; never copy an import path from another version without checking.

### 7.1. Injecting Core Services

If an action needs config, cache, or other services, receive those dependencies in the backend module and pass them into the factory:

```ts
import { coreServices } from '@backstage/backend-plugin-api';

env.registerInit({
  deps: {
    scaffolder: scaffolderActionsExtensionPoint,
    config: coreServices.rootConfig,
    cache: coreServices.cache,
  },
  async init({ scaffolder, config, cache }) {
    scaffolder.addActions(
      createServiceAction({ config, cache }),
    );
  },
});
```

This separates action logic from dependency instantiation. In tests, you can pass a `ConfigReader` or mock cache directly into the factory without booting the entire backend.

## 8. Dry Run, Idempotency, and Execution Errors

### 8.1. Supporting Dry Run

If an action can simulate its execution without creating real side effects, declare:

```ts
supportsDryRun: true,
```

Inside the handler, check `ctx.isDryRun` before performing writes or calling resource-creation APIs:

```ts
async handler(ctx) {
  if (ctx.isDryRun) {
    ctx.logger.info('Dry run: would create the deployment request');
    return;
  }

  // Perform the real operation after dry-run has been handled.
}
```

Only enable `supportsDryRun` when the handler genuinely prevents side effects in simulation mode. Setting the flag while still creating repositories, deploying, or calling write APIs will cause dry runs to produce unexpected real-world effects.

### 8.2. Idempotency and Task Recovery

An action calling an external API may time out after the target system has already created the resource. When Scaffolder retries, recreating the same resource can cause duplicate records.

Assuming `deploymentClient` has been injected into the action factory, `ctx.checkpoint` can save the result of a completed unit of work so task recovery does not re-execute it:

```ts
const createDeployment = () =>
  deploymentClient.create({
    componentName: ctx.input.componentName,
    environment: ctx.input.environment,
  });

const result = ctx.checkpoint
  ? await ctx.checkpoint({
      key: 'devops.create-deployment.v1',
      fn: createDeployment,
    })
  : await createDeployment();

ctx.output('deploymentId', result.deploymentId);
```

Checkpoint keys must be stable within the task scope. When changing the structure or data types of the checkpoint return value, change the key/version to avoid restoring incompatible old data. This is a recovery aid; the action should still use an idempotency key or duplicate-prevention mechanism on the target system.

### 8.3. Error Handling

When a handler cannot complete its work, throw an error with enough information for operators to understand which step failed:

```ts
if (!deploymentId) {
  throw new Error('Deployment service did not return a deployment ID');
}
```

Error messages should:

- Identify the failed resource or operation.
- Explain what condition needs fixing if possible.
- Never contain access tokens, secrets, passwords, or sensitive data.
- Preserve technical causes needed for internal logs.
- Never catch an error and continue as though the action succeeded.

Never emit success outputs before critical operations complete. If an action fails after partially creating resources, have an appropriate cleanup or recovery strategy.

## 9. Security and Permissions for Custom Actions

Custom actions often have permissions to call external systems, create repositories, or deploy infrastructure. Therefore, good schemas must be paired with authorization and business validation.

### 9.1. Input Is Untrusted Data

Even when the template UI validates inputs, clients can still call the Scaffolder API directly. The handler must re-verify critical conditions:

- Is the entity reference well-formed and does it exist?
- Does the user have permission on the target Group, Component, or environment?
- Is the SCM host, repository, or cloud project within permitted boundaries?
- Could any values cause path traversal, command injection, or SSRF?
- Does the resource already exist or is it managed by another workflow?

Schemas validate data shape. The handler and injected services are responsible for enforcing business rules and permissions.

### 9.2. Permission Framework

Scaffolder integrates with the Backstage permission framework. You can use `actionExecutePermission` and the `scaffolderActionConditions.hasActionId` condition to restrict who can run a specific action.

For example, an organization may restrict a production deployment action to the Platform Engineering team. Enforce this decision in a backend permission policy; hiding the action on the frontend or omitting it from a template is not an authorization mechanism.

In addition to action execution permissions, control task creation, task viewing, parameter/step reading, and target system permissions. Permission to run an action in Backstage does not automatically grant permissions in Git, CI/CD, or the cloud.

### 9.3. Managing Credentials and Outputs

- Use backend-managed credentials/services or a secret manager.
- Never require developers to pass long-lived tokens through regular inputs.
- Never log secrets to `ctx.logger`.
- Never emit secrets through `ctx.output`.
- Never write secrets into workspace files, Catalog metadata, or output URLs.
- Only pass IDs, non-sensitive URLs, or statuses needed by subsequent steps.

If an action needs per-user permissions, use a credentials/auth mechanism designed for the Backstage backend and target system. Never trust an input field like `requestedBy` to identify the caller.

## 10. Testing Custom Actions

Backstage provides the `@backstage/plugin-scaffolder-node-test-utils` package with the `createMockActionContext` helper for testing handlers.

Example:

```ts
import { createMockDirectory } from '@backstage/backend-test-utils';
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';
import { createServiceCatalogAction } from './createServiceCatalogAction';
import { join } from 'path';
import fs from 'fs-extra';

describe('devops:service:write-catalog', () => {
  const action = createServiceCatalogAction();

  it('writes a descriptor and emits its outputs', async () => {
    const workspacePath = createMockDirectory().resolve('workspace');
    const ctx = createMockActionContext({
      input: {
        componentName: 'payment-api',
        ownerRef: 'group:default/payments',
        lifecycle: 'production',
      },
      workspacePath,
    });

    await action.handler(ctx);

    const descriptor = await fs.readFile(
      join(workspacePath, 'catalog-info.yaml'),
      'utf8',
    );
    expect(descriptor).toContain('name: payment-api');

    expect(ctx.output).toHaveBeenCalledWith(
      'entityRef',
      'component:default/payment-api',
    );

    expect(ctx.output).toHaveBeenCalledWith(
      'catalogInfoPath',
      'catalog-info.yaml',
    );
  });
});
```

If an action writes files into the workspace, pass a dedicated `workspacePath` to the mock context or use `createMockDirectory` from `@backstage/backend-test-utils` to create a temporary workspace.

### 10.1. Test Matrix

| Group | Case | Expected outcome |
| --- | --- | --- |
| Valid input | All fields present and valid types | Handler executes successfully |
| Required input | Missing required field | Schema rejects before processing |
| Type validation | Passing a string instead of a number | Schema rejects |
| Boundary | Value below min or above max | Schema rejects |
| Business validation | Owner or project does not exist | Handler throws a clear error |
| Output | Handler emits output | Keys and values match `schema.output` |
| Failure | External API errors | Task fails with an appropriate message |
| Dry run | `ctx.isDryRun` is true | No real side effects occur |
| Recovery | Task is retried | No duplicate resources are created |
| Permission | User lacks permission to run action | Backend permission policy denies |

Test both handler unit tests and a Scaffolder integration flow to verify the action is registered, the schema appears properly in `/create/actions`, and templates can read its outputs.

## 11. Common Mistakes When Declaring Actions

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Unnamespaced action ID | Easy collision with other or built-in actions | Use `provider:entity:verb` format |
| Overly generic description | Template authors do not understand what the action does | Describe purpose, target resource, and use case |
| Missing input schema | Inputs are undocumented and hard to validate | Declare every field with type and description |
| Confusing template parameters with action input | Template sends wrong keys or types | Align `spec.parameters` with `schema.input` |
| Handler reads undeclared fields | Inconsistent TypeScript/schema contract | Add the field to the input schema |
| Calling `ctx.output` with a key absent from output schema | Incomplete output contract | Declare the key in `schema.output` |
| Output schema does not match handler | Downstream steps receive missing or wrong-typed data | Keep schema and all `ctx.output` calls in sync |
| Validating input only on the frontend | Direct API calls can submit invalid data | Re-validate on the backend |
| Enabling `supportsDryRun` while still writing data | Dry run creates real side effects | Handle `ctx.isDryRun` before write operations |
| Action retry creates duplicate resources | Duplicate resources/repositories created | Use an idempotency key or checkpoint |
| Logging tokens or secrets | Credential leaks via task logs | Redact and never log sensitive data |
| Forgetting to register backend module | Template reports action does not exist | Add module to backend entry point |

## 12. Lab Exercise: Building a Catalog Descriptor Writer Action

**Context:** DEVOPS_BACKSTAGE needs a shared action for Software Templates to write Component descriptors conforming to organizational metadata standards. The action takes a Component name, owner, and lifecycle; writes `catalog-info.yaml`; and returns the entity reference and file path.

**Tasks:**

1. Create a package using Backstage CLI of type `scaffolder-backend-module`.
2. Set the action ID to `devops:service:write-catalog`.
3. Write an action-level description clearly stating what the action does.
4. Declare input schemas for `componentName`, `ownerRef`, `lifecycle`, and `tags`.
5. Add validation for kebab-case Component names, enum lifecycle values, and array tags.
6. Declare output schemas for `entityRef` and `catalogInfoPath`.
7. Write a handler that constructs the descriptor and writes it to the workspace using a safe child path.
8. Call `ctx.output` for all declared outputs.
9. Add a `TemplateExample` with valid inputs and attach it to the action.
10. Create a backend module that registers the action via `scaffolderActionsExtensionPoint`.
11. Write unit tests with `createMockActionContext` checking the generated file and outputs.
12. Test missing fields, invalid name patterns, invalid lifecycles, file write errors, and denied permissions.
13. Add dry-run support if the action should support simulation and prove no side effects occur.
14. Use the action in a Software Template and reference `steps.writeCatalog.output.entityRef`.

Notes template:

```markdown
# Custom action contract

- Action ID: ...
- Description: ...
- Backend module: ...

Input schema:
| Field | Type | Required | Validation | Description |
| --- | --- | --- | --- | --- |
| componentName | string | yes | kebab-case / length | ... |
| ownerRef | string | yes | entity reference | ... |
| lifecycle | enum | yes | allowed values | ... |
| tags | string[] | no | max items | ... |

Output schema:
| Field | Type | Meaning |
| --- | --- | --- |
| entityRef | string | ... |
| catalogInfoPath | string | ... |

Handler:
- Side effect: ...
- Output calls: ...
- Error behavior: ...
- Dry-run behavior: ...

Security and operations:
- Permission rule: ...
- Credentials: ...
- Idempotency: ...
- Logs: ...

Tests:
- Valid input: ...
- Invalid input: ...
- Output contract: ...
- Failure and recovery: ...
```

### Self-Evaluation Criteria

- Action ID is unique and follows the namespacing convention.
- Description accurately states purpose and usage.
- Input schema specifies all types, required/optional flags, and validations.
- Output schema matches `ctx.output` calls.
- Handler does not trust inputs blindly and does not leak secrets.
- Action is registered in the proper backend module.
- Includes examples and unit tests.
- Permissions, dry run, and idempotency match actual side effects.

## 13. Connecting to DEVOPS_BACKSTAGE Capabilities

Custom actions connect Software Templates with internal operational workflows:

- **Software Catalog:** write descriptors, normalize metadata, and register entities.
- **Ownership:** validate owner references and enforce organizational rules.
- **Repositories and CI/CD:** create repositories, configure pipelines, or request releases.
- **Infrastructure:** create environments, provision resources, or submit deployment requests.
- **TechDocs:** prepare metadata and documentation files inside skeletons.
- **Security:** enforce permissions, credential management, dry runs, and auditing for operations with side effects.

The input/output schema is the public contract between an action and the templates that use it. When contracts are clearly named, thoroughly described, strongly typed, and backed by runnable examples, Platform Engineering can build a reusable set of actions across many golden paths while keeping them maintainable and well-governed.

## References

Official Backstage documentation:

- [Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/): `createTemplateAction`, Zod input/output schemas, descriptions, examples, handler context, core services, and checkpoints.
- [Writing Tests For Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/): `createMockActionContext`, workspace, and mock core services.
- [Authorizing Scaffolder tasks, parameters, steps, and actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/): permissions for actions, parameters, steps, and tasks.
- [Dry Run Testing](https://backstage.io/docs/features/software-templates/dry-run-testing/): `supportsDryRun`, `ctx.isDryRun`, and dry-run testing.
- [New Backend System](https://backstage.io/docs/plugins/new-backend-system/): backend modules and extension points.
- [Backstage v1.37 release notes](https://backstage.io/docs/releases/v1.37.0/): native Zod schemas for `createTemplateAction`.
