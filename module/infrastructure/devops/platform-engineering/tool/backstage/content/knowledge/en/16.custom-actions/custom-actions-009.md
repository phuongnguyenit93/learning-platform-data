# Registering Actions via Backend Modules and Isolated Testing

## 1. Why Do We Need Custom Actions?

In the **DEVOPS_BACKSTAGE** module, Software Templates provide golden paths for developers to create services, APIs, websites, or libraries following organizational standards. Scaffolder already includes built-in actions to fetch skeletons, publish repositories, and register entities in the Software Catalog. When internal workflows require specialized operations, the Platform team can extend Scaffolder with a **custom action**.

Examples of enterprise-specific actions:

- Validate that a service name adheres to naming conventions and is not already taken.
- Create a project or namespace in an internal system.
- Allocate an application code from an asset management system.
- Register a service in a CMDB or cost-management platform.
- Generate deployment configuration conforming to Platform Engineering policies.
- Submit an approval request or record a change in an audit system.

A custom action is an execution unit with an ID, description, input/output schemas, and a handler. Templates invoke the action by ID and pass inputs; the handler executes the work and can return outputs for downstream steps.

This lesson focuses on:

- Designing actions with `createTemplateAction`.
- Declaring input/output schemas and handler context.
- Registering actions via a Scaffolder backend module.
- Loading the module into the backend and verifying the action is available.
- Testing handlers in isolation with `createMockActionContext`.
- Mocking workspaces, config, cache, and external APIs.
- Testing dry-run, errors, retries, idempotency, and security.

## 2. Where Do Custom Actions Fit in the Scaffolder Architecture?

A Template declares steps. Each step references an action registered in the Scaffolder backend.

~~~mermaid
flowchart TD
    T["Software Template<br/>spec.steps"] --> S["Scaffolder Task"]
    S --> W["Task Worker"]
    W --> R["Action Registry"]
    R --> A["Custom Action Handler"]
    A --> C["Input / Output Schema"]
    A --> X["Workspace / Config / Cache"]
    A --> E["Git / CMDB / Cloud / Internal API"]
    A --> L["Task logs and outputs"]
    L --> N["Next step"]
~~~

Components:

| Component | Responsibility |
| --- | --- |
| Template | Declares forms, parameters, step order, and action IDs |
| Scaffolder Backend | Validates templates, creates tasks, and dispatches workers |
| Action Registry | Stores registered actions and looks them up by ID |
| Custom Action | Defines schema and handler to perform one task |
| Backend Module | Packages actions and registers them with Scaffolder |
| Action Context | Provides inputs, workspace, logger, outputs, and checkpoints |
| External Service | External system the action interacts with |

A backend module extends the Scaffolder plugin through an extension point. The module does not create its own separate Scaffolder instance; it registers actions into the Scaffolder backend installed in the same backend instance.

## 3. When Should You Write a Custom Action?

Before writing an action, check built-in actions and community/official action modules. Backstage provides modules for GitHub, GitLab, Azure DevOps, Bitbucket, Gerrit, Gitea, Sentry, and other integrations. If an existing action meets the need, reuse it to reduce code and maintenance overhead.

| Need | Recommended choice |
| --- | --- |
| Fetch skeleton and render template variables | Built-in action such as `fetch:template` |
| Publish repository to GitHub | Action from the GitHub Scaffolder module |
| Register entity in Catalog | `catalog:register` |
| Call an internal API with business rules | Custom action |
| Validate data or perform pure calculation | Small custom action without side effects |
| Create a project on an internal platform | Custom action with an injected API client |
| Run a long, stateful workflow chain | Consider a separate service/workflow instead of stuffing all logic into one action |

An action should have a narrow scope, a name reflecting a single task, and a clean input/output contract. Never create a generic action that takes an arbitrary shell script and executes it with backend privileges.

## 4. Creating a Scaffolder Backend Module

The Backstage CLI can scaffold the module layout and test boilerplate:

~~~bash
yarn backstage-cli new
~~~

From the list of package types, select **scaffolder-backend-module**. Then name the package following internal conventions, for example:

~~~text
plugin-scaffolder-backend-module-acme
~~~

The CLI generates the package structure for actions, module registration, and test files. Depending on the CLI version, filenames may vary; a typical layout looks like:

~~~text
plugins/
  scaffolder-backend-module-acme/
    src/
      actions/
        writeMetadata/
          index.ts
          writeMetadata.ts
          writeMetadata.test.ts
      module.ts
      index.ts
    package.json
~~~

If your workspace already has a dedicated module package, you can place new actions inside that package. What matters is that the package is installed by the backend and the module is loaded alongside the Scaffolder plugin.

## 5. Defining an Action with createTemplateAction

Actions are created with `createTemplateAction` from `@backstage/plugin-scaffolder-node`. A typical definition includes:

| Property | Purpose |
| --- | --- |
| `id` | Unique ID used by Templates to invoke the action |
| `description` | Short description displayed in the action directory |
| `schema.input` | Schema validating incoming data |
| `schema.output` | Schema describing outputs emitted via `ctx.output` |
| `examples` | Sample Template steps using the action |
| `supportsDryRun` | Indicates whether the action can run in dry-run mode |
| `handler(ctx)` | Action execution logic |

### 5.1. ID Naming Conventions

Namespace actions by organization or domain using a structure close to:

~~~text
provider:entity:verb
acme:repository:validate
acme:catalog:checkOwner
acme:project:create
~~~

IDs must be unique within the Scaffolder backend. Avoid generic names like `create` or `validate` that easily collide with built-in actions or other packages. Use camelCase for step names and output names in templates so access expressions remain clean and readable.

### 5.2. Input Schema and Output Schema

Schemas tell Scaffolder which fields the action requires, their data types, and which outputs downstream steps can consume. Backstage currently supports declaring schemas with Zod; the example below uses type helpers from `zod/v3`:

~~~ts
import { type z } from 'zod/v3';

schema: {
  input: {
    filename: z => z.string().min(1),
    contents: z => z.string(),
  },
  output: {
    filePath: z => z.string(),
  },
}
~~~

Inputs should enforce business-appropriate validation: non-empty strings, enums, length bounds, defaults, URL formats, or object shapes. Keep output contracts stable because other templates may reference them via `steps.<stepId>.output.<name>`.

Schemas do not replace target-system validation. For instance, an input containing a syntactically valid repository URL still needs host/organization allowlist checks before publishing.

## 6. Example Action: Writing a Metadata File in the Workspace

The sample action `acme:file:writeMetadata` creates a file inside the task workspace and returns its relative path. It is a practical example for learning inputs/outputs, logging, and path safety.

~~~ts
// src/actions/writeMetadata/writeMetadata.ts
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { mkdir, writeFile } from 'node:fs/promises';
import { dirname, relative } from 'node:path';
import { type z } from 'zod/v3';

export const createWriteMetadataAction = () =>
  createTemplateAction({
    id: 'acme:file:writeMetadata',
    description: 'Write a metadata file into the task workspace',
    schema: {
      input: {
        filename: z =>
          z.string().min(1).describe('Relative path of the file'),
        contents: z =>
          z.string().describe('UTF-8 content to write'),
      },
      output: {
        filePath: z =>
          z.string().describe('Path written inside the workspace'),
      },
    },
    supportsDryRun: true,
    async handler(ctx) {
      const targetPath = resolveSafeChildPath(
        ctx.workspacePath,
        ctx.input.filename,
      );

      await mkdir(dirname(targetPath), { recursive: true });
      await writeFile(targetPath, ctx.input.contents, 'utf8');

      const filePath = relative(ctx.workspacePath, targetPath);
      ctx.output('filePath', filePath);
      ctx.logger.info('Metadata file written: ' + filePath);
    },
  });
~~~

Explanation:

1. `id` is the unique identifier; Templates reference this exact string in `action`.
2. `schema.input` requires `filename` and `contents`.
3. `schema.output` declares `filePath` so downstream steps can use it.
4. `ctx.workspacePath` is the task's isolated working directory.
5. `resolveSafeChildPath` keeps the target path inside the workspace, preventing inputs like `../../outside.txt` from escaping the assigned directory.
6. `ctx.output` publishes the result to the Template.
7. `ctx.logger` logs progress to the task log.

Because this action only writes inside the temporary task workspace, it can support dry-run. For actions calling Git, cloud, or external APIs, simulate or skip side effects when `ctx.isDryRun` is true.

### 6.1. Using the Action in a Template

A Template invokes the action by ID and can consume its output in the next step:

~~~yaml
steps:
  - id: writeMetadata
    name: Write service metadata
    action: acme:file:writeMetadata
    input:
      filename: catalog-info.yaml
      contents: |
        apiVersion: backstage.io/v1alpha1
        kind: Component
        metadata:
          name: payment-service
        spec:
          type: service
          lifecycle: production
          owner: group:default/team-payments

  - id: report
    name: Report generated path
    action: debug:log
    input:
      message: 'Created file: ${{ steps.writeMetadata.output.filePath }}'
~~~

The step ID `writeMetadata` must match the name used in the output expression. If you rename the step, update all dependent expressions.

## 7. Registering Actions via a Backend Module

Defining an action does not automatically make it appear in Scaffolder. A backend module must register the action through `scaffolderActionsExtensionPoint`.

Example module for the New Backend System:

~~~ts
// src/module.ts
import { createBackendModule } from '@backstage/backend-plugin-api';
import { scaffolderActionsExtensionPoint } from
  '@backstage/plugin-scaffolder-node/alpha';
import { createWriteMetadataAction } from './actions/writeMetadata/writeMetadata';

export const scaffolderModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'acme-actions',
  register({ registerInit }) {
    registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
      },
      async init({ scaffolder }) {
        scaffolder.addActions(createWriteMetadataAction());
      },
    });
  },
});
~~~

Key fields:

- `pluginId: 'scaffolder'` specifies which plugin the module extends.
- `moduleId: 'acme-actions'` is the module's unique ID within that plugin.
- `scaffolderActionsExtensionPoint` is the extension point exposed by Scaffolder.
- `scaffolder.addActions(...)` registers one or more actions.

In current backend APIs/docs, the extension point may be exported from `@backstage/plugin-scaffolder-node/alpha` (or the main entry point in newer releases). Because `/alpha` entry points can move, verify your Backstage package versions and update imports accordingly. Never import the extension point from a frontend package or the main backend plugin package.

### 7.1. Exporting the Module from the Package

~~~ts
// src/index.ts
export { scaffolderModule } from './module';
~~~

Export names and package names must match the generated package. A module can extend the Scaffolder plugin only if that plugin is installed in the same backend instance.

### 7.2. Loading the Module into the Backend

In `packages/backend/src/index.ts`:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(
  import('@internal/plugin-scaffolder-backend-module-acme'),
);

backend.start();
~~~

`@internal/plugin-scaffolder-backend-module-acme` is an illustrative package name; replace it with the real name from `package.json` and your workspace. Without the `backend.add(...)` call, the module is not loaded and the action is never registered.

### 7.3. Distinguishing Backend Modules from Backend Plugins

| Component | When to use |
| --- | --- |
| Backend plugin | Build a standalone backend capability/API with its own routes, services, and lifecycle |
| Backend module | Extend an existing plugin via an extension point—e.g., adding Scaffolder actions |
| Custom action | A specific operation invoked in a Template step |

For actions dedicated to Scaffolder, a backend module is the right integration mechanism. There is no need to create a custom HTTP route just so a Template can invoke internal logic.

## 8. Injecting Core Services into Actions

If an action needs Config, Cache, Logger, or other services, inject dependencies through the module and factory function. Avoid reading `process.env` directly or instantiating ad-hoc singletons inside the handler.

Example action requiring a configured service URL:

~~~ts
// src/actions/checkService/checkService.ts
import type { Config } from '@backstage/config';
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { type z } from 'zod/v3';

export const createCheckServiceAction = ({
  config,
}: {
  config: Config;
}) =>
  createTemplateAction({
    id: 'acme:service:check',
    description: 'Check service metadata against the platform API',
    schema: {
      input: {
        serviceName: z => z.string().min(1),
      },
      output: {
        accepted: z => z.boolean(),
      },
    },
    async handler(ctx) {
      const apiBaseUrl = config.getString('acme.platform.baseUrl');
      ctx.logger.info('Checking service: ' + ctx.input.serviceName);

      const result = await checkServiceName({
        apiBaseUrl,
        serviceName: ctx.input.serviceName,
      });

      ctx.output('accepted', result.accepted);
    },
  });
~~~

`checkServiceName` represents a business client that should be implemented and tested separately. In practice, inject the API client/service itself instead of having the action handle all HTTP calls, retries, auth, and response mapping inline.

The module receives the Config core service and passes it to the factory:

~~~ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { scaffolderActionsExtensionPoint } from
  '@backstage/plugin-scaffolder-node/alpha';
import { createCheckServiceAction } from './actions/checkService/checkService';

export const checkServiceModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'check-service',
  register({ registerInit }) {
    registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
        config: coreServices.rootConfig,
      },
      async init({ scaffolder, config }) {
        scaffolder.addActions(
          createCheckServiceAction({ config }),
        );
      },
    });
  },
});
~~~

## 9. TemplateExample and Action Documentation

Custom actions can supply `examples` so users can view usage instructions at `/create/actions`. Examples save template authors from guessing the input schema.

~~~ts
import type { TemplateExample } from '@backstage/plugin-scaffolder-node';
import yaml from 'yaml';

export const examples: TemplateExample[] = [
  {
    description: 'Write a catalog descriptor into the workspace',
    example: yaml.stringify({
      steps: [
        {
          id: 'writeMetadata',
          name: 'Write service metadata',
          action: 'acme:file:writeMetadata',
          input: {
            filename: 'catalog-info.yaml',
            contents: 'kind: Component',
          },
        },
      ],
    }),
  },
];
~~~

Attach them to the action:

~~~ts
return createTemplateAction({
  id: 'acme:file:writeMetadata',
  description: 'Write a metadata file into the task workspace',
  examples,
  schema: {
    // input/output schemas
  },
  async handler(ctx) {
    // action implementation
  },
});
~~~

Examples must accurately reflect the schema and real behavior. Whenever you rename inputs or outputs, update both examples and tests so documentation on `/create/actions` never goes stale.

## 10. Testing Actions in Isolation

You do not need to boot the entire Backstage backend to test handler logic. `@backstage/plugin-scaffolder-node-test-utils` provides `createMockActionContext` to build a mock context with inputs, workspace, logger, and output spies.

### 10.1. Success Test

~~~ts
import { createMockDirectory } from '@backstage/backend-test-utils';
import { createMockActionContext } from
  '@backstage/plugin-scaffolder-node-test-utils';
import { mkdir, readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { createWriteMetadataAction } from './writeMetadata';

describe('acme:file:writeMetadata', () => {
  const action = createWriteMetadataAction();

  it('writes a file and reports its relative path', async () => {
    const directory = createMockDirectory();
    const workspacePath = directory.resolve('workspace');
    await mkdir(workspacePath, { recursive: true });
    const ctx = createMockActionContext({
      input: {
        filename: 'metadata/catalog-info.yaml',
        contents: 'kind: Component\n',
      },
      workspacePath,
    });

    await action.handler(ctx);

    const contents = await readFile(
      join(workspacePath, 'metadata/catalog-info.yaml'),
      'utf8',
    );
    expect(contents).toBe('kind: Component\n');
    expect(ctx.output).toHaveBeenCalledWith(
      'filePath',
      join('metadata', 'catalog-info.yaml'),
    );
  });
});
~~~

The test verifies the file was created with the exact contents and that the action emitted the expected output. Pass `workspacePath` explicitly to `createMockActionContext` in every test so tests do not rely on a shared default workspace.

### 10.2. Path Traversal Test

~~~ts
it('rejects a path outside the workspace', async () => {
  const directory = createMockDirectory();
  const workspacePath = directory.resolve('workspace');
  await mkdir(workspacePath, { recursive: true });
  const ctx = createMockActionContext({
    input: {
      filename: '../outside.yaml',
      contents: 'kind: Component\n',
    },
    workspacePath,
  });

  await expect(action.handler(ctx)).rejects.toThrow();
});
~~~

The backend action must still guard the workspace because Template YAML can be registered by others or invoked directly via API.

### 10.3. Handler Tests vs. Schema Validation Tests

Calling `action.handler(ctx)` directly tests handler logic against a constructed context. It does not exercise Scaffolder's full validation pipeline. Schemas are enforced by Scaffolder during task execution.

To test schemas end-to-end, register the action in the backend, create a Template step using it, submit schema-valid input, and then submit wrong-typed or incomplete inputs to confirm Scaffolder rejects them before the handler runs.

## 11. Mocking External APIs and Core Services

Actions often call external APIs. Decouple the client from the handler so you can test logic without network access or live credentials.

~~~ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { type z } from 'zod/v3';

type ServiceRegistryClient = {
  registerService(input: {
    name: string;
    owner: string;
  }): Promise<{ id: string; url: string }>;
};

export const createRegisterServiceAction = ({
  client,
}: {
  client: ServiceRegistryClient;
}) =>
  createTemplateAction({
    id: 'acme:service:register',
    description: 'Register a service in the internal registry',
    schema: {
      input: {
        name: z => z.string().min(1),
        owner: z => z.string().min(1),
      },
      output: {
        serviceId: z => z.string(),
        serviceUrl: z => z.string().url(),
      },
    },
    async handler(ctx) {
      const result = await client.registerService({
        name: ctx.input.name,
        owner: ctx.input.owner,
      });
      ctx.output('serviceId', result.id);
      ctx.output('serviceUrl', result.url);
    },
  });
~~~

In tests, pass a mock client:

~~~ts
const client = {
  registerService: jest.fn().mockResolvedValue({
    id: 'svc-123',
    url: 'https://registry.acme.example/services/svc-123',
  }),
};
const action = createRegisterServiceAction({ client });
const ctx = createMockActionContext({
  input: {
    name: 'payment-service',
    owner: 'group:default/team-payments',
  },
});

await action.handler(ctx);
expect(client.registerService).toHaveBeenCalledWith({
  name: 'payment-service',
  owner: 'group:default/team-payments',
});
expect(ctx.output).toHaveBeenCalledWith('serviceId', 'svc-123');
~~~

This test hits no real registry. You can configure mock clients to test validation errors, timeouts, missing permissions, pre-existing resources, or responses missing fields. If the action uses the Config core service, construct a `ConfigReader` in tests and pass it to the factory. If it uses Cache, mock `get`, `set`, and `delete`.

## 12. Dry-Run and Side-Effect-Free Testing

Scaffolder supports dry-run to simulate Templates/actions without mutating external systems. Actions must declare:

~~~ts
supportsDryRun: true,
~~~

and check context:

~~~ts
async handler(ctx) {
  if (ctx.isDryRun) {
    ctx.logger.info('Dry-run: external project creation was skipped');
    ctx.output('projectId', 'dry-run-project');
    return;
  }
  const project = await externalApi.createProject(ctx.input.name);
  ctx.output('projectId', project.id);
}
~~~

During dry-run, an action may validate inputs and return mock outputs, but it must never create repositories, projects, webhooks, namespaces, send production emails, or call mutating APIs. For actions that only write files inside the temporary task workspace, allowing the handler to run enables previewing artifacts.

Dry-run test:

~~~ts
it('does not create an external project during dry run', async () => {
  const client = { createProject: jest.fn() };
  const action = createProjectAction({ client });
  const ctx = createMockActionContext({
    input: { name: 'payment-service' },
  });

  await action.handler({ ...ctx, isDryRun: true });
  expect(client.createProject).not.toHaveBeenCalled();
  expect(ctx.output).toHaveBeenCalledWith(
    'projectId',
    'dry-run-project',
  );
});
~~~

This test illustrates dry-run verification; adjust context types and mocks to match your installed Scaffolder version.

## 13. Idempotency, Retries, and Checkpoints

Tasks can be retried or recovered after a worker stops. If an action creates an external project and the worker crashes before persisting outputs, a retry could create a duplicate project.

Actions with side effects should check whether resources already exist, send idempotency keys if supported by external APIs, record external operation IDs, and never delete resources whose ownership cannot be proved.

~~~ts
const result = await ctx.checkpoint?.({
  key: 'registerService.v1',
  fn: async () => {
    return client.registerService({
      name: ctx.input.name,
      owner: ctx.input.owner,
    });
  },
});

if (!result) {
  throw new Error('Service registration did not return a result');
}
ctx.output('serviceId', result.id);
~~~

Checkpoints are stored within the task scope. If a key has already completed, the callback can be skipped and the saved result returned. When changing the structure or data types of the returned value, change the key—for example, `registerService.v2`. If a worker crashes after the external system creates the resource but before the checkpoint persists the result, the action still needs to locate the existing resource via an idempotency key or external correlation ID.

## 14. Error Handling, Logging, and Cancellation

### 14.1. Propagating Errors Back to Scaffolder

If a handler catches an error and does not rethrow it, Scaffolder may treat the action as succeeded:

~~~ts
try {
  await client.registerService(input);
} catch (error) {
  ctx.logger.error('Service registration failed');
  throw new Error('Unable to register service in the platform registry');
}
~~~

Task log messages should clearly tell users what failed. Backend logs may retain appropriate technical details, but never log tokens, passwords, or raw secrets.

### 14.2. Structured and Useful Logs

Log the action, non-sensitive resource ID/slug, outcome, and non-sensitive external request ID. Never log access tokens, refresh tokens, API keys, passwords, full HTTP headers, request bodies that may carry secrets, private key contents, or URLs containing query-string tokens.

### 14.3. Supporting Cancellation

For long-running actions or abort-aware API calls, use the cancellation signal provided on the action context per your installed version's API. If an external library does not support cancellation, enforce a timeout and reconcile resource state once the request completes. Canceling a task does not automatically roll back completed side effects; implement separate cleanup/compensation if business rules require it.

## 15. Securing Custom Actions

Custom actions run on the backend and may be granted access to external systems. A flawed action can create repositories in the wrong organization, grant excessive permissions, or leak secrets.

1. **Restrict privileges:** use minimally scoped credentials; separate read and write credentials where possible.
2. **Validate inputs on the backend:** never trust data sent by Templates or users.
3. **Protect the workspace:** use `resolveSafeChildPath` for input-controlled paths.
4. **Prevent command injection:** never interpolate inputs into shell commands; if spawning processes is unavoidable, pass separated arguments and validate strictly.
5. **Prevent SSRF:** verify schemes/hosts against an allowlist before fetching user-supplied URLs.
6. **Never log secrets:** masking does not replace safe logging practices.
7. **Keep credentials server-side:** never emit tokens into outputs or generated repositories.
8. **Authorization:** restrict who can execute Templates/actions using the Scaffolder Permission Framework and enforce authorization at target systems.
9. **Idempotency:** design retries so they never create duplicate resources or delete the wrong resources.
10. **Auditing:** log actor, task ID, action ID, and external resource ID at appropriate detail levels.

Never allow actions to accept arbitrary command names, arbitrary scripts, or unvalidated URLs and run them under backend privileges. If a fixed command must be executed, allowlist the command, validate arguments, and restrict the execution environment.

## 16. Verifying Registered Actions

After adding the module to the backend:

1. Start the backend and check initialization logs.
2. Confirm there are no module import errors, duplicate action IDs, or extension point mismatches.
3. Open `/create/actions` to inspect the registered action list.
4. Locate the exact action ID, description, and examples.
5. Create a test Template that invokes the action.
6. Run it with valid inputs and verify outputs.
7. Run it with invalid inputs to verify validation.
8. Run a dry-run and verify zero external side effects.

If the action does not appear, verify that the backend module was added via `backend.add(...)`, the module package was installed/built properly, `pluginId` is `'scaffolder'`, `moduleId` is unique, the extension point matches the package version, and the action ID does not collide.

## 17. Layered Testing Strategy

| Testing layer | Goal | Approach |
| --- | --- | --- |
| Action unit tests | Verify handler, inputs/outputs, logs, and errors | `createMockActionContext`, mock clients |
| Filesystem tests | Verify workspace isolation and path safety | `createMockDirectory`, inspect real written files |
| Schema tests | Verify input contracts | Run task/dry-run through Scaffolder |
| Dry-run tests | Ensure no external side effects | `supportsDryRun` and `ctx.isDryRun` |
| Module smoke tests | Verify extension point registers the action | Boot backend and inspect action list |
| Template integration tests | Verify expressions and step outputs | Execute a test Template |
| External API contract tests | Verify request/response mapping and error handling | Mock server or sandbox |
| Recovery tests | Verify retries, checkpoints, and idempotency | Simulate worker restarts and retries |
| Security tests | Path traversal, SSRF, permissions, and secret leakage | Malicious inputs, varied principals, log assertions |

Fast, deterministic unit tests should run frequently. Integration tests against Git providers or clouds require dedicated sandboxes and credentials; never use production credentials in CI.

## 18. Troubleshooting

| Symptom | Common cause | Fix |
| --- | --- | --- |
| Action missing from `/create/actions` | Module not loaded or wrong extension point | Check `backend.add`, `pluginId`, and `moduleId` |
| Duplicate action ID error | Two modules register the same ID | Change namespace/ID and inspect action registry |
| Template reports action does not exist | ID in Template differs from registered ID | Compare `action` and `id` strings character-for-character |
| Input is undefined | Schema/template inputs mismatch | Check parameters, action schema, and mappings |
| Downstream step lacks output | Handler did not call `ctx.output` or used wrong name | Verify output schema and expressions |
| Test fails to create workspace | Missing `workspacePath` or directory not created yet | Create workspace using `createMockDirectory` and `mkdir` |
| Handler tests pass yet task fails | Schema, registration, or template expression error | Run integration/dry-run tests against backend |
| File written outside workspace | Missing safe path resolver | Use `resolveSafeChildPath` and test path traversal |
| Dry-run still creates real resources | Forgot to check `ctx.isDryRun` | Return before API calls with side effects |
| Retries create duplicate resources | Action not idempotent | Use idempotency keys/checkpoints and look up existing resources |
| Config missing in tests | Factory did not receive mock Config | Use `ConfigReader` and inject into action |
| External API times out | Missing timeout/retry/backoff | Set timeouts, handle transient errors, and cap retries |
| Logs accidentally expose secrets | Logging raw inputs/headers/errors | Scrub logs and never serialize credentials |
| Module fails importing alpha API | Package version mismatch | Cross-reference versions and extension point exports |

## 19. Pre-Release Action Checklist

### Design

- [ ] Action has one clear responsibility.
- [ ] ID is namespaced and unique.
- [ ] Description and examples accurately reflect behavior.
- [ ] Input/output schemas are declared.
- [ ] Output contract is stable for Template consumers.
- [ ] Core services and API clients are injected via factory.

### Registration

- [ ] Action is added via `scaffolderActionsExtensionPoint`.
- [ ] Module specifies `pluginId: 'scaffolder'` and a unique `moduleId`.
- [ ] Package exports the module properly.
- [ ] Backend loads the module.
- [ ] Action appears at `/create/actions`.

### Testing

- [ ] Happy-path unit tests pass.
- [ ] Boundary input and business-error tests pass.
- [ ] Path traversal / URL validation tests pass where applicable.
- [ ] Output and logger assertions pass.
- [ ] Dry-run tests verify zero side effects.
- [ ] Retry/idempotency tests cover resource-creating actions.
- [ ] Module registration smoke test passes.
- [ ] Template integration test passes in staging.

### Security and Operations

- [ ] Credentials have least-privilege scopes.
- [ ] Secrets never appear in logs or outputs.
- [ ] Inputs are validated on the backend.
- [ ] External APIs have timeouts and error handling.
- [ ] Side effects have appropriate verification/rollback mechanisms.
- [ ] Permissions and auditing are configured.
- [ ] An owner team is assigned to maintain the action.

## 20. Guided Hands-on Exercise

Build the `acme:service:register` action for DEVOPS_BACKSTAGE to register new services in an internal Service Registry.

1. Generate a Scaffolder backend module package with the Backstage CLI.
2. Define the action via `createTemplateAction` with inputs `name`, `owner` and outputs `serviceId`, `serviceUrl`.
3. Extract the Service Registry client into a separate dependency and inject it into the action factory.
4. Validate service names, owner `EntityRef` values, and endpoint URLs.
5. Write the handler to call the API, log progress, and emit outputs.
6. Handle pre-existing services idempotently.
7. Register the action via `scaffolderActionsExtensionPoint` in the backend module.
8. Load the module in the backend and confirm the action appears at `/create/actions`.
9. Write unit tests using `createMockActionContext` and a mock client.
10. Test success, validation failures, API timeouts, and pre-existing services.
11. Enable dry-run and verify the service-creation API is never invoked.
12. Add a `TemplateExample` and a Template step using the action.
13. Run the Template in staging, inspecting task logs and outputs.
14. Verify permissions, credential scopes, auditing, and absence of secret leaks.

**Expected outcome:** learners can define custom actions with clear schemas, register actions via backend modules, verify their presence in Scaffolder, test handlers in isolation, and prove the action runs safely inside DEVOPS_BACKSTAGE workflows.

## References

- [Backstage – Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage – Writing Tests for Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/)
- [Backstage – Dry Run Testing](https://backstage.io/docs/features/software-templates/dry-run-testing/)
- [Backstage – Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/)
- [Backstage – Migrating to the New Backend System](https://backstage.io/docs/backend-system/building-backends/migrating/)
- [Backstage – Built-in Scaffolder Actions](https://backstage.io/docs/features/software-templates/builtin-actions/)
- [Backstage – Software Templates](https://backstage.io/docs/features/software-templates/)
