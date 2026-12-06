# Creating Actions with Version-Appropriate Scaffolder APIs

## Lesson Objectives

After this lesson, you will be able to:

- Explain what a custom action is and how it participates in a Scaffolder task.
- Identify your Backstage version and backend system before choosing an action creation API.
- Use `createTemplateAction` with Zod input/output schemas to define an action.
- Write a handler that receives context, reads inputs, writes outputs, and handles errors.
- Register an action in Scaffolder using a backend module and extension point.
- Distinguish how actions are registered in the New Backend System versus legacy patterns removed in newer versions.
- Write `TemplateExample` definitions, test handlers, and use actions in Software Templates.
- Apply input validation, workspace protection, credential management, and safe retryable action design.

## 1. Custom Actions in Scaffolder

Scaffolder provides built-in actions to fetch skeletons, create repositories, register Components, interact with GitHub/GitLab, and perform other common steps. When internal workflows need to call proprietary systems, create resources adhering to company standards, or perform tasks without an existing suitable action, the platform team can write a **custom action**.

A custom action is a backend execution unit invoked by a step in a Software Template. It receives schema-validated inputs, performs a task, and can return outputs for subsequent steps.

For example, in DEVOPS_BACKSTAGE, Platform Engineering can create actions to:

- Validate Kubernetes namespace names against organizational naming conventions.
- Register services in an internal CMDB system.
- Request environment provisioning from a platform API.
- Generate standardized configuration files in the Scaffolder workspace.
- Attach ownership metadata or create onboarding records in an internal system.

Custom actions run inside the Scaffolder backend, not directly in the browser. Therefore, they can use backend core services and credentials; all inputs from templates must still be treated as data requiring validation.

```mermaid
flowchart TD
    A[Software Template] --> B[Step declares action ID]
    B --> C[Scaffolder looks up registered action]
    C --> D[Validate input against schema]
    D --> E[Handler receives context]
    E --> F[Execute logic / call API / write workspace]
    F --> G[ctx.output]
    G --> H[Next step or Template output]
    E --> I[Task logs and errors]
```

### 1.1. Distinguishing Action, Step, and Task

| Component | Role | Example |
| --- | --- | --- |
| Custom action | Defines reusable backend logic. | acme:namespace:validate |
| Step | A single invocation of an action in a template, with specific inputs. | Validate namespace before publishing. |
| Task | A single execution of an entire template. | Scaffold the `orders-api` service. |
| Action ID | Unique name used by templates to reference an action. | acme:file:create |
| Action context | Data and services provided to the handler at runtime. | ctx.input, ctx.logger, ctx.workspacePath |

One action can be used by multiple templates and multiple steps. A step specifies the concrete inputs for a single invocation; a task tracks the execution lifecycle of the template.

### 1.2. Custom Actions Are Not Separate HTTP Endpoints

When creating a custom action, you do not need to write a custom REST route for templates to call directly. Scaffolder manages looking up the action, validating inputs, invoking the handler, saving step states, and publishing outputs. A template only references the action ID in the `action` field.

Backstage has an endpoint and UI to list registered actions, but that is Scaffolder's administrative/documentation surface. Action handlers are still executed inside the backend task runner.

## 2. Identifying the Right API for Your Backstage Version

Backstage has significantly changed how custom actions are created and registered. Never copy an old example verbatim from a blog post or another repository without checking the packages in your application.

### 2.1. Checking Package Versions

Before writing code, open `packages/backend/package.json` and check the dependencies for:

- `@backstage/plugin-scaffolder-backend`
- `@backstage/plugin-scaffolder-node`
- `@backstage/backend-plugin-api`

Cross-reference these versions with the Backstage changelog you are running. Backstage packages are typically upgraded along a release line; never mix a newer Scaffolder package with older node/backend packages.

There are two questions to answer:

1. Does the application use the **New Backend System** or the legacy backend?
2. Is `scaffolderActionsExtensionPoint` exported from the main entry point or `/alpha` in your version of `plugin-scaffolder-node`?

### 2.2. Key API Milestones

| Version / architecture | How actions are created and registered | Notes |
| --- | --- | --- |
| Legacy backend in older versions | Actions passed in an `actions` array when initializing the Scaffolder router via `createRouter`. | Signatures depend on older versions; do not use this pattern for Scaffolder 1.40+. |
| New backend, prior to Scaffolder 2.0 | Use `createTemplateAction` and register via a backend module/extension point. | In some releases, the extension point is imported from `@backstage/plugin-scaffolder-node/alpha`. |
| Backstage 1.40 / Scaffolder 2.0+ | Use native Zod input/output schemas and the New Backend System. | Legacy action formats, `createRouter`, and `createBuiltinActions` have been removed. |
| Backstage 1.44+ | Continue using a backend module, importing the extension point from `@backstage/plugin-scaffolder-node`. | `scaffolderActionsExtensionPoint` moved from the `/alpha` export to the main export. |

These milestones help you choose the right imports and registration pattern. For applications already on newer versions, follow the current API rather than reviving older patterns just because a legacy example looks shorter.

### 2.3. Do Not Mix Two API Generations

Scaffolder 2.0 removed legacy action schemas that declared JSON Schema directly inside `createTemplateAction`. The current API uses Zod to describe inputs and outputs.

Example of an outdated format no longer compatible with Scaffolder 2.0:

```ts
// Legacy example for recognition only; do not use for Scaffolder 2.0+
createTemplateAction({
  id: 'legacy:example',
  schema: {
    input: {
      type: 'object',
      required: ['repoUrl'],
      properties: {
        repoUrl: {
          type: 'string',
        },
      },
    },
  },
});
```

With the current API, schemas are defined using Zod:

```ts
import { type z } from 'zod/v3';
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';

createTemplateAction({
  id: 'acme:repo:inspect',
  schema: {
    input: {
      repoUrl: z => z.string(),
    },
  },
  async handler(ctx) {
    // ctx.input.repoUrl is already validated against the schema.
  },
});
```

If your application is still on a legacy backend prior to 1.40, consult the documentation for that exact release and plan a migration. Never mix `createRouter`, legacy JSON Schema actions, and new module extension points in the same example.

## 3. Creating a Scaffolder Backend Module

In the New Backend System, custom actions are packaged and registered through a **backend module** that extends the `scaffolder` plugin. The module uses Scaffolder's extension point to add actions to the registry.

### 3.1. Generating a Module with Backstage CLI

From the root of your Backstage repository, run:

```bash
yarn backstage-cli new
```

From the list of package types, choose:

```text
scaffolder-backend-module
```

Name the module following internal conventions, such as `acme-actions`. The CLI generates the package structure and starter files to implement the module. Keep the generated structure and place actions inside `src/actions`.

A typical package layout:

```text
plugins/
└── scaffolder-backend-module-acme-actions/
    ├── package.json
    ├── README.md
    └── src/
        ├── index.ts
        ├── module.ts
        └── actions/
            └── createFile.ts
```

Package names, import aliases, and generated files may vary depending on CLI choices. Always use the actual paths in your repository.

### 3.2. Adding the Module to the Backend

The new backend initializes with `createBackend` and registers plugins/modules via `backend.add`. For example:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(
  import('@internal/plugin-scaffolder-backend-module-acme-actions'),
);

backend.start();
```

The Scaffolder backend must be installed in the same backend deployment as the modules extending it. If the module is not added, the action code may compile, but Scaffolder will not recognize that action ID.

### 3.3. Importing the Extension Point by Version

For versions where the extension point is in the main export (Backstage 1.44+):

```ts
import {
  scaffolderActionsExtensionPoint,
} from '@backstage/plugin-scaffolder-node';
```

For versions prior to that export move, if your installed release exposes the extension point under alpha:

```ts
import {
  scaffolderActionsExtensionPoint,
} from '@backstage/plugin-scaffolder-node/alpha';
```

Do not guess import paths from the overall Backstage version if individual packages have been overridden. Open the TypeScript declarations or inspect the exports of the exact package version installed.

## 4. Writing a Custom Action with createTemplateAction

### 4.1. Action Structure

The current API uses `createTemplateAction` from `@backstage/plugin-scaffolder-node`:

```ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { type z } from 'zod/v3';

export const createExampleAction = () =>
  createTemplateAction({
    id: 'acme:example:run',
    description: 'Perform a sample task for DEVOPS_BACKSTAGE.',
    schema: {
      input: {
        name: z => z.string({ description: 'Name of the resource to process' }),
      },
      output: {
        resourceName: z => z.string({ description: 'Processed resource name' }),
      },
    },
    async handler(ctx) {
      // Action execution logic.
      ctx.output('resourceName', ctx.input.name);
    },
  });
```

Main components:

- `id`: unique ID used in `steps[].action`.
- `description`: explains what the action does; appears in the action list.
- `schema.input`: defines and validates the fields passed in by the template.
- `schema.output`: describes the data the action publishes via `ctx.output`.
- `handler`: function that executes the task on the backend.

### 4.2. Namespacing Action IDs

IDs should be namespaced to avoid colliding with built-in actions or actions from other modules. A readable convention is:

```text
<organization>:<domain>:<verb>
```

Examples:

| Action ID | Purpose |
| --- | --- |
| acme:namespace:validate | Validate a Kubernetes namespace. |
| acme:service:register | Register a service in an internal system. |
| acme:file:create | Create a file in the workspace. |
| acme:environment:request | Submit an environment provisioning request. |

Prefer colons to separate namespaces and use camelCase for compound words inside action IDs. Also use camelCase for step IDs when templates need to reference outputs using dot notation. Step IDs with hyphens can be parsed as subtraction in expressions like `steps.my-step.output.value`; for legacy IDs, use bracket notation such as `steps['my-step'].output.value`.

### 4.3. Declaring Input Schemas with Zod

The input schema both documents the contract for template authors and validates data before the handler runs. Example:

```ts
schema: {
  input: {
    serviceName: z =>
      z.string({
        description: 'Service name following DNS label conventions',
      }).regex(
        /^[a-z][a-z0-9-]{1,38}[a-z0-9]$/,
        'Service name must use lowercase letters, digits, and hyphens',
      ),
    replicas: z =>
      z.number({
        description: 'Desired replica count',
      }).int().min(1).max(10).default(2),
    dryRun: z =>
      z.boolean({
        description: 'Validate only without creating real resources',
      }).optional(),
  },
},
```

Important checks:

- Use the right `string`/`number`/`boolean`/`object`/`array` types matching what the action needs.
- Use `min`/`max`, `regex`, `enum`, or other validations to constrain values.
- Only set `default` when the default value is safely meaningful.
- Mark fields `optional` only when the action genuinely supports omitting them.
- Write clear `description` fields so the action is easy to use from templates.

Do not rely on frontend form validation alone. Actions can also be invoked via the task API or a custom client request; the backend schema is a mandatory validation boundary.

### 4.4. Declaring Output Schemas

When an action returns data for subsequent steps to use, declare an output schema:

```ts
schema: {
  input: {
    serviceName: z => z.string(),
  },
  output: {
    resourceId: z => z.string({
      description: 'Provisioned resource ID',
    }),
    resourceUrl: z => z.string().url({
      description: 'URL to open the resource',
    }),
  },
},
```

Inside the handler, call `ctx.output` for each declared output:

```ts
ctx.output('resourceId', result.id);
ctx.output('resourceUrl', result.url);
```

Templates can reference outputs via the step ID:

```yaml
steps:
  - id: createEnvironment
    action: acme:environment:request
    input:
      serviceName: orders-api

  - id: report
    action: debug:log
    input:
      message: ${{ steps.createEnvironment.output.resourceUrl }}
```

Outputs should provide just enough data for subsequent steps. Never return secrets, access tokens, private keys, or unnecessary internal details via outputs.

## 5. Context in the Action Handler

Scaffolder passes a context object to the handler. Commonly used fields:

| Context | Meaning | Use case |
| --- | --- | --- |
| ctx.input | Input already validated against the schema. | Read service name, file contents, configuration. |
| ctx.workspacePath | Path to the task's workspace. | Read/write scaffolded files. |
| ctx.baseUrl | Base URL of the template location. | Resolve relative resources when needed. |
| ctx.logger | Action logger. | Log progress and diagnostic information. |
| ctx.output | Function to publish outputs. | Return a resource ID or URL. |
| ctx.checkpoint | Supports saving results so the action can recover safely. | Avoid recreating resources during task recovery. |
| ctx.createTemporaryDirectory | Creates a temporary directory for the action. | Store temporary files outside the main workspace. |
| ctx.metadata | Metadata about the template, including template name. | Attach template context to logs or audit trails. |

Do not construct a fake context manually in production. When writing unit tests, use Scaffolder's test helper to create an appropriate mock context.

## 6. Hands-on Example: Creating a File in the Workspace

This example creates the `acme:file:create` action, which accepts a filename and contents, validates the filename, and writes it into the task workspace. It demonstrates Zod usage, context, path safety, and outputs.

### 6.1. File src/actions/createFile.ts

```ts
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import fs from 'fs-extra';
import { type z } from 'zod/v3';

export const createFileAction = () =>
  createTemplateAction({
    id: 'acme:file:create',
    description: 'Create a Markdown file inside the Scaffolder task workspace.',
    schema: {
      input: {
        fileName: z =>
          z.string({
            description: 'Name of the Markdown file to create, e.g. service-notes.md',
          }).regex(
            /^[a-zA-Z0-9][a-zA-Z0-9._-]*\.md$/,
            'File name must end with .md and contain no path separators',
          ),
        contents: z =>
          z.string({
            description: 'Markdown contents to write to the file',
          }).max(100000),
      },
      output: {
        fileName: z =>
          z.string({
            description: 'Name of the file created in the workspace',
          }),
      },
    },
    async handler(ctx) {
      const filePath = resolveSafeChildPath(
        ctx.workspacePath,
        ctx.input.fileName,
      );

      await fs.outputFile(filePath, ctx.input.contents, 'utf8');

      ctx.output('fileName', ctx.input.fileName);
      ctx.logger.info('Created workspace file: ' + ctx.input.fileName);
    },
  });
```

Why does this example use two layers of path control?

1. The Zod regex only permits simple filenames ending in `.md` with no directory separators.
2. `resolveSafeChildPath` ensures the target path stays inside the workspace instead of letting inputs escape the task directory.

Never use plain `path.join` with user-controlled input and write arbitrary files. If an action needs to support subdirectories, validate each segment and continue resolving paths safely.

### 6.2. Registering the Action in the Module

With Backstage 1.44+, `src/module.ts` can register the action as follows:

```ts
import { createBackendModule } from '@backstage/backend-plugin-api';
import {
  scaffolderActionsExtensionPoint,
} from '@backstage/plugin-scaffolder-node';
import { createFileAction } from './actions/createFile';

export const acmeScaffolderActionsModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'acme-actions',
  register(env) {
    env.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
      },
      async init({ scaffolder }) {
        scaffolder.addActions(createFileAction());
      },
    });
  },
});
```

Ensure the package entry point exports the module as the default feature so the backend can load it via dynamic import:

```ts
export { acmeScaffolderActionsModule as default } from './module';
```

If your application is on a release where the extension point still lives in the alpha export, change the import to:

```ts
import {
  scaffolderActionsExtensionPoint,
} from '@backstage/plugin-scaffolder-node/alpha';
```

Only change the import path to match your release; the module structure still uses `createBackendModule` and `addActions`.

### 6.3. Adding the Module to the Backend

In `packages/backend/src/index.ts`:

```ts
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(
  import('@internal/plugin-scaffolder-backend-module-acme-actions'),
);
```

The new backend already manages Scaffolder's built-in actions. Custom modules only register additional actions; do not call `createBuiltinActions` manually or create a second router.

### 6.4. Using the Action in a Template

In `template.yaml`:

```yaml
steps:
  - id: createNotes
    name: Create service notes
    action: acme:file:create
    input:
      fileName: service-notes.md
      contents: |
        # Service notes

        Service: ${{ parameters.name }}
        Owner: ${{ parameters.owner }}

output:
  text:
    - title: Created file
      content: ${{ steps.createNotes.output.fileName }}
```

The name in `action` must match `id` in code exactly. Output expressions use the step ID `createNotes`, not the action ID.

## 7. Registering Core Services for Actions

Some actions need to read configuration, use a cache, or call shared services. Do not instantiate clients, read environment variables, or hardcode URLs/credentials in multiple places. Inject core services through module dependencies and pass them into the action factory.

Example of an action needing Config and Cache:

```ts
import {
  type CacheService,
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { type Config } from '@backstage/config';
import {
  scaffolderActionsExtensionPoint,
} from '@backstage/plugin-scaffolder-node';
import { createServiceLookupAction } from './actions/serviceLookup';

export const acmeScaffolderActionsModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'acme-actions',
  register(env) {
    env.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
        config: coreServices.rootConfig,
        cache: coreServices.cache,
      },
      async init({ scaffolder, config, cache }) {
        scaffolder.addActions(
          createServiceLookupAction({ config, cache }),
        );
      },
    });
  },
});
```

The action factory accepts dependencies and closes over them:

```ts
import { type CacheService } from '@backstage/backend-plugin-api';
import { type Config } from '@backstage/config';
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { type z } from 'zod/v3';

type ServiceLookupDeps = {
  config: Config;
  cache: CacheService;
};

export const createServiceLookupAction = ({
  config,
  cache,
}: ServiceLookupDeps) =>
  createTemplateAction({
    id: 'acme:service:lookup',
    schema: {
      input: {
        serviceName: z => z.string(),
      },
    },
    async handler(ctx) {
      const registryUrl = config.getString('acme.registry.url');
      // Use registryUrl and cache to look up the service.
      ctx.logger.info('Looking up ' + ctx.input.serviceName);
    },
  });
```

This snippet only illustrates passing dependencies; real lookup logic requires an HTTP client, timeouts, response checks, and proper error handling. Import `Config` and `CacheService` types from their respective packages in the repository.

Never place API keys in template YAML or source code. Use the backend's secret/config store and grant least-privilege permissions to the service account used by the action.

## 8. TemplateExample and Action Documentation

A custom action should provide usage examples so template authors understand how to declare inputs. Backstage lets you attach `TemplateExample` entries to an action; these examples appear in Scaffolder's action documentation page, typically at `/create/actions`.

Example:

```ts
import { type TemplateExample } from '@backstage/plugin-scaffolder-node';
import yaml from 'yaml';

export const examples: TemplateExample[] = [
  {
    description: 'Create a Markdown file containing service notes.',
    example: yaml.stringify({
      steps: [
        {
          id: 'createNotes',
          name: 'Create service notes',
          action: 'acme:file:create',
          input: {
            fileName: 'service-notes.md',
            contents: '# Service notes',
          },
        },
      ],
    }),
  },
];
```

Pass `examples` into the action:

```ts
return createTemplateAction({
  id: 'acme:file:create',
  description: 'Create a Markdown file inside the task workspace.',
  examples,
  schema: {
    input: {
      fileName: z => z.string(),
      contents: z => z.string(),
    },
  },
  async handler(ctx) {
    // Perform the task.
  },
});
```

Examples should match the actual schema and be copyable into templates. If an action has multiple usage modes, provide multiple `TemplateExample` entries with short descriptions explaining each call's purpose.

## 9. Designing Safe and Reliable Handlers

Custom actions execute on the backend and may have permission to call external systems. Therefore, action quality is not just about the code running; it must control inputs, side effects, credentials, and recoverability.

### 9.1. Multi-layer Validation

- The Zod schema checks data types and input constraints.
- The handler checks business rules that depend on real external state.
- The target API must still verify credentials and authorization for the operation.
- When accepting URLs or hosts, only allow trusted destinations to prevent SSRF.
- When accepting filenames or resource names, normalize and restrict characters before use.

Schemas cannot verify all external conditions. For example, a namespace name matching a regex might already exist or belong to a cluster the user is not allowed to use.

### 9.2. Contextual Error Handling

When an action fails, Scaffolder records the error on the current step and the task can transition to failed. Error messages should indicate which step failed and what operators should check, without containing credentials.

Example:

```ts
if (!response.ok) {
  ctx.logger.error(
    'Registry request failed with HTTP ' + response.status,
  );
  throw new Error(
    'Unable to register service. Check registry permissions and try again.',
  );
}
```

Do not include untrusted response bodies, tokens, or sensitive headers in exception messages. If the error is recoverable, state the cause specifically enough for operators to know whether to check credentials, permissions, configuration, or resource state.

### 9.3. Never Write Secrets to Logs or Outputs

Never log:

- Access tokens, refresh tokens, passwords, or private keys.
- The entire input object if it might contain secrets.
- `Authorization` headers or cookies.
- Response bodies containing personal data or credentials.

Only log resource IDs, statuses, durations, and scrubbed diagnostic info. Action outputs should only contain values templates genuinely need, such as resource IDs or non-sensitive URLs.

### 9.4. Idempotency and Task Recovery

A task can be recovered after a worker/backend restart or retried per configuration. If an action creates a repository, namespace, or cloud resource, re-running the same operation can create duplicate resources or overwrite data.

Design actions so the same input does not create unintended repeated side effects:

- Check whether the resource already exists before creating it.
- Use an idempotency key if the target API supports it.
- Save successful results using `ctx.checkpoint` where appropriate.
- If the operation cannot be safely repeated, detect the completed state and return the corresponding result.

Checkpoint example:

```ts
const createResource = async () => {
  return externalApi.createResource({
    name: ctx.input.resourceName,
  });
};

const result = ctx.checkpoint
  ? await ctx.checkpoint({
      key: 'acme.createResource.v1',
      fn: createResource,
    })
  : await createResource();

ctx.output('resourceId', result.id);
```

Checkpoints have a unique key within the task scope. If you change the structure of the data returned by a checkpoint, change the key or increment its version so task recovery does not read old data with an incompatible shape.

### 9.5. Timeouts, Retries, and Resource Limits

When an action calls external APIs:

- Set finite timeouts on requests.
- Only retry transient errors such as 429 or certain 5xx statuses.
- Respect `Retry-After` if provided by upstream.
- Use exponential backoff and cap retry attempts.
- Do not retry authentication or validation errors as if they were network errors.
- Limit read/write data sizes and processing time.

An action without a timeout can block a worker indefinitely, stalling the task queue and degrading Scaffolder availability.

### 9.6. Caution When Running Commands or Handling Files

If an action needs to invoke an external program:

- Never concatenate input strings into a shell command.
- Use process APIs with separated arguments instead of building dynamic shell commands.
- Validate the executable, arguments, and working directory.
- Restrict process privileges and execution environment.
- Never pass secrets via command-line arguments if the tool can read them from a secure environment or stdin.

For file operations, always constrain paths within the workspace or an action-managed temporary directory. Never let templates write to configuration directories or arbitrary paths on the backend host filesystem.

## 10. Testing Custom Actions

Actions must be tested independently before being added to a shared backend. Testing focuses on schema, handler, output, errors, and side effects.

### 10.1. Mock Context

Backstage provides `createMockActionContext` in `@backstage/plugin-scaffolder-node-test-utils`. Example:

```ts
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';
import fs from 'fs-extra';
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import { createFileAction } from './createFile';

describe('acme:file:create', () => {
  it('creates a Markdown file in the task workspace', async () => {
    const action = createFileAction();
    const ctx = createMockActionContext({
      input: {
        fileName: 'service-notes.md',
        contents: '# Orders API',
      },
    });

    await action.handler(ctx);

    const filePath = resolveSafeChildPath(
      ctx.workspacePath,
      'service-notes.md',
    );

    await expect(fs.readFile(filePath, 'utf8')).resolves.toBe(
      '# Orders API',
    );
    expect(ctx.output).toHaveBeenCalledWith(
      'fileName',
      'service-notes.md',
    );
  });
});
```

The helper creates a mock context and test workspace so the handler runs in conditions close to Scaffolder. If a dedicated workspace is needed, pass a test-created `workspacePath` to the helper.

### 10.2. Testing Error Cases

Include tests for:

- Invalid filenames rejected by the schema.
- Content exceeding size limits rejected.
- Failure to write to workspace.
- External API returning 401/403, 404, 409, 429, or 5xx.
- Timeouts or network errors.
- Correct outputs emitted on success.
- Secrets absent from logger, outputs, or exceptions.

Do not test only the happy path. Action failures typically fail the entire task and can leave behind partial resources.

### 10.3. Testing TemplateExample

If the action publishes `examples`, verify each example:

- Uses the exact action ID.
- Includes all required inputs.
- Sample values satisfy the schema.
- Has a description matching its purpose.
- Contains no tokens or real organizational data.

## 11. Registering and Verifying the Action

Once the module is added to the backend and the backend starts:

1. Open the action documentation page at `/create/actions`.
2. Locate the newly registered action ID.
3. Verify the description, input/output schemas, and examples.
4. Use a test template to invoke the action.
5. Run a task in a development or sandbox environment.
6. Inspect logs, outputs, and workspace results.

If the action does not appear:

- Check whether the module was imported in the backend entry point.
- Check whether the module's `pluginId` is `scaffolder`.
- Check whether the module registered `scaffolderActionsExtensionPoint`.
- Check whether the action ID conflicts with another action.
- Check backend startup logs and module initialization errors.
- Check whether the extension point import path matches your version.

## 12. Common Mistakes

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Template reports action does not exist | Module not added or action not registered. | Check backend entry point, module ID, plugin ID, and extension point. |
| TypeScript cannot find extension point in main export | Package belongs to a release before it moved out of alpha. | Check version and import from `/alpha` if that release requires it. |
| TypeScript cannot find `/alpha` export | Version has already moved the extension point to the main export. | Import from `@backstage/plugin-scaffolder-node`. |
| Action code uses JSON Schema and fails to compile | Running Scaffolder 2.0+ which removed legacy action schemas. | Migrate `schema.input` and `schema.output` to Zod. |
| Cannot find `createRouter` or `createBuiltinActions` | Using legacy examples on Scaffolder 1.40+. | Migrate to the New Backend System and register via a backend module. |
| Action appears but template reports invalid input | Field names or types do not match schema. | Compare template step inputs with the Zod schema. |
| Subsequent step cannot read output | Output schema not declared or `ctx.output` not called. | Declare outputs and emit values in the handler. |
| Output expression returns undefined | Wrong step ID, action ID, or output name. | Use `steps.<stepId>.output.<field>` and inspect task logs. |
| Action writes files outside workspace | Using unsafe input paths or only `path.join`. | Validate filenames and use `resolveSafeChildPath`. |
| Retry creates duplicate resources | Action is not idempotent or lacks checkpoint. | Check resource state and add an idempotency key/checkpoint. |
| Task hangs at custom action step | Upstream request lacks timeout or action waits indefinitely. | Set timeouts, cap retries, and log call durations. |
| Secrets appear in logs | Handler logs entire input or response objects. | Strip secrets from logs and emit only scrubbed metadata. |
| Examples missing from action documentation | Forgot to pass `examples` into `createTemplateAction`. | Define `TemplateExample` entries and attach them to the action. |

## 13. Hands-on Exercise: Building a Platform-Standard File Creation Action

### Problem Statement

DEVOPS_BACKSTAGE wants to provide an `acme:file:create` action so templates can create operational notes files inside the workspace. The action must accept a filename and contents, reject invalid filenames, write the file safely, and return the created filename.

### Step 1. Check Versions

- Read the versions of the Scaffolder backend and scaffolder-node packages.
- Confirm the backend uses the New Backend System.
- Determine whether the extension point is imported from the main export or the alpha export.
- Confirm the project uses Zod action schemas.

### Step 2. Write the Action

- Use `createTemplateAction`.
- Set the ID to `acme:file:create`.
- Declare `fileName` and `contents` in the input schema.
- Restrict filenames to Markdown files only, disallowing arbitrary paths.
- Use `resolveSafeChildPath` to build the path inside the workspace.
- Declare `fileName` in output and call `ctx.output`.

### Step 3. Register the Module

- Create a backend module extending the `scaffolder` plugin.
- Inject `scaffolderActionsExtensionPoint`.
- Call `scaffolder.addActions(createFileAction())`.
- Add the module to the backend entry point.

### Step 4. Invoke the Action from a Template

Write a test template with a step calling `acme:file:create` using a sample filename and content. Use the action's output in `output.text` or a subsequent step to verify the handler returns the expected data.

### Step 5. Test and Verify

- Unit test creating a file inside the workspace.
- Unit test invalid filenames.
- Assert `output` is called with the exact filename.
- Start the development backend and check `/create/actions`.
- Run the test template and verify the task completes.
- Verify the file is inside the workspace and nothing is written outside.

### Completion Criteria

- [ ] Correct API chosen for the installed Backstage version.
- [ ] Action uses appropriate Zod input/output schemas.
- [ ] Action ID is namespaced and avoids hyphens that break expressions.
- [ ] Handler reads inputs from context and writes outputs matching the schema.
- [ ] File is written inside the workspace using safe path resolution.
- [ ] Action is registered via the version-appropriate backend module/extension point.
- [ ] Template invokes the exact action ID and receives the outputs.
- [ ] Unit tests exist for both happy paths and invalid inputs.
- [ ] No secrets or sensitive data are written to logs or outputs.

### Self-Check Questions

**1. Do custom actions run on the frontend or backend?**

Custom actions run inside the Scaffolder backend task runner. The frontend only collects inputs and displays status and results.

**2. Why is it necessary to check the version before importing the extension point?**

Because `scaffolderActionsExtensionPoint` was moved from the alpha export to the main export in newer releases. Importing the wrong path causes compilation failures.

**3. Starting from Scaffolder 2.0, what format do action schemas use?**

They use Zod input/output schemas. Legacy JSON Schema actions and older backend APIs have been removed.

**4. Why do action IDs need a namespace?**

To avoid naming collisions with built-in actions or actions from other packages, while helping template authors identify the action's provider.

**5. When is `ctx.output` used?**

When an action needs to return data to the template—for example, a resource ID, URL, or created filename. Output fields must be declared in `schema.output`.

**6. What problem does `resolveSafeChildPath` solve?**

It guarantees that the target path stays inside the specified base directory, helping prevent input paths from escaping the workspace. Filenames must still be validated against business rules.

**7. Why do resource-creating actions need idempotency?**

Tasks can be retried or recovered. If an action does not check existing state or use checkpoints, re-running it can create duplicate resources or cause unintended side effects.

## References

- [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/): Scaffolder CLI module, `createTemplateAction`, Zod schemas, context, examples, core services, and checkpoints.
- [Backstage — New Backend System](https://backstage.io/docs/plugins/new-backend-system/): backend plugins, modules, dependency injection, and extension points.
- [Backstage — Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/): how modules use plugin extension points.
- [Backstage — Writing Tests for Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/): `createMockActionContext` and testing custom actions.
- [Backstage — Software Templates](https://backstage.io/docs/features/software-templates/): how templates invoke actions, step inputs, and outputs.
- [Backstage — Release 1.40.0](https://backstage.io/docs/releases/v1.40.0/): Scaffolder 2.0 changes, removal of legacy action formats and `createRouter` API.
- [Backstage — Release 1.44.0](https://backstage.io/docs/releases/v1.44.0/): moving `scaffolderActionsExtensionPoint` from alpha export to main export.

## Conclusion

Custom actions extend Scaffolder with backend logic that can be reused across many templates. The current implementation uses `createTemplateAction` with Zod schemas, handler context, and output schemas; the New Backend System registers actions through a backend module and Scaffolder extension point. Because APIs have evolved across releases, DEVOPS_BACKSTAGE must check package versions before choosing imports, and design actions with validation, path safety, credential handling, idempotency, and unit tests so self-service workflows operate reliably.
