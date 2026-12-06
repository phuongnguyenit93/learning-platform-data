# Extending Scaffolder Actions or Search Collators via Modules

## 1. Purpose of Backend Modules

The Backstage Backend System provides plugins to package core capabilities and modules to augment an existing plugin. Modules are typically used when an organization wants to add specialized functionality without forking or modifying the original plugin's source code.

Two common use cases in a developer portal:

- **Scaffolder backend module:** registers custom actions so Software Templates can execute organization-specific operations, such as generating standard manifests, registering a service with an internal system, or initializing deployment configurations.
- **Search backend module:** registers a custom collator to gather data from a new source, transform it into search documents, and push them into the Backstage Search index—for example, runbooks, deployment records, or knowledge articles.

In the **DEVOPS_BACKSTAGE** module, these two extension points enable self-service workflows and search to expand alongside operational needs. This lesson walks through both paths, from package scaffolding and implementation to module registration, configuration, security, and testing.

## 2. Plugin, Module, and Extension Point

In the New Backend System, these three concepts each have a distinct role:

| Concept | Role | Example |
| --- | --- | --- |
| Backend plugin | Provides an independent capability and exposes extension points | Scaffolder, Search, Catalog |
| Backend module | Adds a capability to a single plugin via an extension point | Module registering an action for Scaffolder |
| Extension point | Contract exposed by a plugin so modules can add or configure components | `scaffolderActionsExtensionPoint` |

Modules can access core services such as config, logger, scheduler, and database via dependency injection. A module extends only one target plugin; it must be deployed alongside that plugin in the same backend instance and communicate with the plugin through its exposed extension points.

A module is not an independent backend plugin with its own router. It is an extension received by the host plugin during backend initialization. A module should also not directly import internal implementations of the target plugin; depend on the public package containing the extension point instead.

## 3. Choosing a Scaffolder Action or a Search Collator

These two extension points solve two different problems:

| Criterion | Scaffolder custom action | Search custom collator |
| --- | --- | --- |
| Purpose | Performs a step within a template task | Feeds source data into the Search index |
| Execution timing | When a user runs a Software Template | On an indexing schedule or when indexing is triggered |
| Input | Inputs declared in the action schema | Config, credentials, and source data |
| Output | Files, outputs, or task side effects | A stream of Search documents |
| Extension point | `scaffolderActionsExtensionPoint` | `searchIndexRegistryExtensionPoint` |
| Main interface | `createTemplateAction` | `DocumentCollatorFactory` |
| Example | Generating a deployment descriptor | Indexing runbooks from an operations system |

Choose a Scaffolder action when performing an intentional operation inside a workflow. Choose a Search collator when turning data from another system into searchable content. A single module may contain multiple related actions or one collator for a data source, while keeping each module's responsibility focused.

## 4. How Are Backend Modules Initialized?

When the backend starts, the plugin registers its extension point and modules register their extensions into that extension point. Modules extending a plugin initialize before the host plugin, allowing the plugin to collect registered extensions when its own init step runs.

~~~mermaid
flowchart TD
    B[createBackend] --> P[Load backend plugins]
    B --> M[Load backend modules]
    M --> EP[Resolve target extension point]
    EP --> REG[Register custom action or collator]
    P --> INIT[Initialize target plugin]
    REG --> INIT
    INIT --> RUN[Scaffolder task engine / Search index registry]
~~~

For Scaffolder, modules add actions to a registry; Scaffolder uses registered actions to execute steps. For Search, modules add collators along with schedules to the index registry; the Search backend invokes collators to build the index.

## 5. Creating a Scaffolder Backend Module with the CLI

From the Backstage app root directory, run:

~~~bash
yarn backstage-cli new
~~~

In the package type list, select `scaffolder-backend-module`, then enter a module name such as `acme-actions`. The CLI creates a package in the plugins workspace with a structure similar to:

~~~text
plugins/
  scaffolder-backend-module-acme-actions/
    package.json
    src/
      actions/
        createDeploymentDescriptor/
          createDeploymentDescriptor.ts
          createDeploymentDescriptor.test.ts
      module.ts
      index.ts
~~~

Exact directory and file names may vary depending on the Backstage CLI template version in use. Keep the module ID stable and meaningful; the module ID must be unique within the `scaffolder` plugin.

## 6. Designing a Custom Action

A custom action is created with `createTemplateAction` from the `@backstage/plugin-scaffolder-node` package. Each action needs:

- A unique ID, preferably namespaced by organization and domain.
- A description so template authors understand its purpose.
- Input and output schemas using Zod.
- A handler containing the execution logic.
- Example templates if you want to document usage in `/create/actions`.

Backstage recommends naming actions in the `provider:entity:verb` format, such as `github:repo:create` or `acme:deployment:descriptor:create`. Use camelCase in step and output names so template expressions remain readable and hyphens are not misinterpreted as subtraction.

## 7. Example Custom Action Creating a Deployment Descriptor

The following example creates a JSON file describing a deployment in the Scaffolder task workspace. The action does not call production systems and does not deploy workloads itself; it only generates an artifact so the template can subsequently publish it to SCM.

~~~ts
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import fs from 'fs-extra';

export const createDeploymentDescriptorAction = () =>
  createTemplateAction({
    id: 'acme:deployment:descriptor:create',
    description: 'Create a deployment descriptor for a service',
    schema: {
      input: {
        name: z =>
          z.string().regex(/^[a-z0-9]([-a-z0-9]*[a-z0-9])?$/),
        namespace: z =>
          z.string().regex(/^[a-z0-9]([-a-z0-9]*[a-z0-9])?$/),
        image: z => z.string().min(1),
      },
      output: {
        filePath: z => z.string(),
      },
    },
    async handler(ctx) {
      const relativePath = 'deploy/deployment.json';
      const fullPath = resolveSafeChildPath(
        ctx.workspacePath,
        relativePath,
      );

      const descriptor = {
        apiVersion: 'platform.example.io/v1',
        kind: 'DeploymentDescriptor',
        metadata: {
          name: ctx.input.name,
          namespace: ctx.input.namespace,
        },
        spec: {
          image: ctx.input.image,
        },
      };

      await fs.outputFile(
        fullPath,
        JSON.stringify(descriptor, null, 2) + '\n',
      );

      ctx.output('filePath', relativePath);
    },
  });
~~~

In a real package, import Zod types/schema helpers matching the version used by the Backstage CLI template. The example above condenses declarations to focus on input/output and the handler. If an action accepts a file path from the user, always use `resolveSafeChildPath` to confine paths inside the workspace; never concatenate path strings directly.

`ctx.workspacePath` is the task's working directory. `ctx.input` contains data validated against the schema; `ctx.output` publishes values for subsequent steps to reference. `ctx.logger` can be used to log progress, but never log secrets or sensitive content.

## 8. Registering the Action via the Scaffolder Extension Point

Scaffolder exposes `scaffolderActionsExtensionPoint` from `@backstage/plugin-scaffolder-node`. The backend module depends on this extension point and adds one or more actions using `addActions`.

~~~ts
import {
  createBackendModule,
} from '@backstage/backend-plugin-api';
import {
  scaffolderActionsExtensionPoint,
} from '@backstage/plugin-scaffolder-node';
import { createDeploymentDescriptorAction } from './actions/createDeploymentDescriptor/createDeploymentDescriptor';

export const scaffolderAcmeActionsModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'acme-actions',
  register(env) {
    env.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
      },
      async init({ scaffolder }) {
        scaffolder.addActions(
          createDeploymentDescriptorAction(),
        );
      },
    });
  },
});
~~~

`pluginId: 'scaffolder'` identifies the extended plugin; `moduleId: 'acme-actions'` identifies the module within that plugin. The current extension point provides the `addActions(...actions)` method; check the pinned package's type definitions if the API changes across releases.

Export the module from `src/index.ts`:

~~~ts
export {
  scaffolderAcmeActionsModule as default,
} from './module';
~~~

## 9. Installing the Scaffolder Module in the Backend

Ensure the Scaffolder backend is already registered. In `packages/backend/src/index.ts`:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(
  import('@internal/plugin-scaffolder-backend-module-acme-actions'),
);

backend.start();
~~~

The package name `@internal/plugin-scaffolder-backend-module-acme-actions` is an example following workspace conventions; use the exact name from the generated module's `package.json`. If the CLI already added the module to the backend entrypoint, check to avoid duplicate registration.

The module must reside in the same backend deployment as the Scaffolder backend. If the organization splits Scaffolder into a dedicated backend, the module must be installed in that deployment as well.

## 10. Using the Custom Action in a Software Template

Once the action is registered, templates invoke it by ID:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: payments-service
  title: Payments service
spec:
  owner: group:default/platform-team
  type: service
  parameters:
    - title: Deployment settings
      required:
        - name
        - namespace
        - image
      properties:
        name:
          type: string
          title: Service name
        namespace:
          type: string
          title: Kubernetes namespace
        image:
          type: string
          title: Container image
  steps:
    - id: createDescriptor
      name: Create deployment descriptor
      action: acme:deployment:descriptor:create
      input:
        name: ${{ parameters.name }}
        namespace: ${{ parameters.namespace }}
        image: ${{ parameters.image }}
    - id: reportDescriptor
      name: Report generated file
      action: debug:log
      input:
        message: Generated ${{ steps.createDescriptor.output.filePath }}
~~~

The template must be registered in the Software Catalog to appear on the `/create` page. After the backend starts, inspect `/create/actions` to confirm Scaffolder recognizes the custom action and renders its schema properly.

## 11. Passing Core Services and Secrets to a Custom Action

If an action needs config, cache, logger, or another service, inject the service into the backend module and pass the dependency into the action factory. Do not read arbitrary environment variables directly inside the handler when Backstage config/secret management is the standard configuration source.

~~~ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import {
  scaffolderActionsExtensionPoint,
} from '@backstage/plugin-scaffolder-node';
import { createRegistryAction } from './actions/createRegistryAction';

export const registryActionsModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'registry-actions',
  register(env) {
    env.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
        config: coreServices.rootConfig,
        logger: coreServices.logger,
      },
      async init({ scaffolder, config, logger }) {
        scaffolder.addActions(
          createRegistryAction({ config, logger }),
        );
      },
    });
  },
});
~~~

Credentials should be supplied via a secret manager or environment variables referenced in backend config. Do not include secrets in the action input schema unless the template user must enter them; never write secrets to the workspace, outputs, logs, or task summary. Scaffolder supports `defaultEnvironment.secrets` to pass secrets to actions during execution without exposing them in frontend forms.

## 12. Idempotency and Task Recovery in Custom Actions

An action with side effects—such as creating a project, repository, or cloud resource—must account for task restarts and retries. If a task resumes after a backend restart, the handler may be invoked again. Use the context's checkpoint API when operations can safely rely on task recovery:

~~~ts
const result = await ctx.checkpoint?.({
  key: 'create.deployment.project.v1',
  fn: async () => {
    return await deploymentProvider.createProject({
      name: ctx.input.name,
    });
  },
});

if (result) {
  ctx.output('projectId', result.projectId);
}
~~~

A checkpoint persists a successful result scoped to the task; when the task resumes, a completed callback can be skipped and return the saved result. Keys must be unique within the task and should be versioned if the return shape changes. Checkpoints do not replace upstream idempotency: if the upstream creates a resource but the request times out before the result is saved, you still need an idempotency key or lookup/reconcile logic.

## 13. Authorizing Scaffolder Actions

Having an action appear in `/create/actions` does not mean every user should be allowed to run it. Backstage Scaffolder integrates with the Permission Framework, where `actionExecutePermission` can restrict action IDs and specific input values.

Guidelines:

- Allow only authorized teams to execute actions with side effects or broad credentials.
- Restrict which projects, namespaces, repositories, cloud accounts, and environments an action can affect.
- Enforce permission policies on action execution; hiding templates or steps in the UI does not replace backend authorization checks.
- Separate permissions for creating tasks, reading tasks, viewing logs, and canceling tasks.
- Control template sources and template editing permissions; template YAML can invoke any action registered in the backend.

Scaffolder Permission APIs may reside under `/alpha` depending on the version. Verify the authorization docs and package versions in use before enforcing production policies.

## 14. Testing Custom Actions

Backstage provides `createMockActionContext` from `@backstage/plugin-scaffolder-node-test-utils`. You can invoke the handler directly and assert files/outputs without running the entire Backstage app.

~~~ts
import fs from 'fs-extra';
import path from 'node:path';
import { createMockDirectory } from '@backstage/backend-test-utils';
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';
import { createDeploymentDescriptorAction } from './createDeploymentDescriptor';

describe('createDeploymentDescriptorAction', () => {
  it('writes a descriptor and returns its path', async () => {
    const workspace = createMockDirectory();
    const workspacePath = workspace.resolve('workspace');
    await fs.ensureDir(workspacePath);

    const action = createDeploymentDescriptorAction();
    const ctx = createMockActionContext({
      workspacePath,
      input: {
        name: 'payments-api',
        namespace: 'payments',
        image: 'registry.example.test/payments-api:1.0.0',
      },
    });

    await action.handler(ctx);

    const filePath = path.join(
      workspacePath,
      'deploy',
      'deployment.json',
    );
    const descriptor = await fs.readJson(filePath);

    expect(descriptor.metadata.name).toBe('payments-api');
    expect(descriptor.spec.image).toBe(
      'registry.example.test/payments-api:1.0.0',
    );
    expect(ctx.output).toHaveBeenCalledWith(
      'filePath',
      'deploy/deployment.json',
    );
  });
});
~~~

Also test invalid inputs, malformed namespace names, path traversal if the action accepts paths, filesystem errors, upstream 401/403/429/5xx responses, and checkpoint behavior during task resume. For actions writing to external systems, mock the API client and verify no request is sent when validation or authorization fails.

## 15. Creating a Search Collator Module with the CLI

If the goal is to feed a new data source into Backstage Search, scaffold the module with:

~~~bash
yarn new --select search-collator-module
~~~

Enter a module ID, for example `runbooks`. The CLI creates the `search-backend-module-runbooks` package and typically adds it as a dependency to the backend package. The generated structure includes:

~~~text
plugins/
  search-backend-module-runbooks/
    config.d.ts
    package.json
    src/
      collator/
        RunbooksCollatorFactory.ts
        RunbooksCollatorFactory.test.ts
      module.ts
      index.ts
~~~

This module extends the `search` plugin, so it requires the Search backend plugin and the Search index registry extension point. `@backstage/plugin-search-common` provides document interfaces; `@backstage/plugin-search-backend-node` provides Search backend extension points and the test pipeline.

If the CLI template has not already added these packages to the module, install them in the module's workspace:

~~~bash
yarn workspace @internal/plugin-search-backend-module-runbooks add @backstage/plugin-search-common @backstage/plugin-search-backend-node
~~~

Also verify the module package is listed as a dependency of `packages/backend`. Use the exact workspace name declared in `package.json`; `@internal/...` here is illustrative.

## 16. Search Document Model

Each item from the data source is transformed into a Search document. At minimum, three fields are required:

| Field | Meaning | Example |
| --- | --- | --- |
| `title` | Result title | Runbook: Restart payments API |
| `text` | Indexed content for searching | Guide to inspect Pods and restart deployment |
| `location` | Path opened when a user selects the result | `/docs/runbooks/restart-payments-api` |

`DocumentCollatorFactory.type` identifies the collator's result type, such as `runbooks`. You can add metadata such as owner, tags, lifecycle, or environment if your Search document contract and renderer require them. Never index secrets, tokens, personal data, or content that users are not authorized to view.

`location` must be a valid Backstage route or controlled URL. Never construct links from untrusted data without validation; never let a collator return URLs that redirect users to arbitrary hosts.

## 17. Configuring the Data Source for a Search Collator

Declare endpoints and credentials in backend config:

~~~yaml
runbooks:
  baseUrl: https://ops-api.sandbox.example.test
  token: ${RUNBOOKS_API_TOKEN}

search:
  collators:
    runbooks:
      schedule:
        initialDelay: { seconds: 90 }
        frequency: { minutes: 15 }
        timeout: { minutes: 5 }
~~~

`RUNBOOKS_API_TOKEN` is injected from a secret manager/runtime environment. Never commit real tokens to the repository. `baseUrl` must be an administrator-configured trusted endpoint; never read hostnames from Search queries or user-submitted data.

If no custom schedule is configured, the default collator template usually runs every 10 minutes with a 3-second initial delay and a 15-minute timeout. Choose a frequency matching your freshness SLA, data volume, and search engine capacity.

## 18. Implementing DocumentCollatorFactory

A collator factory implements `DocumentCollatorFactory`, declares `type`, and provides `getCollator()` returning a Node Readable stream. An async generator yields documents incrementally, avoiding loading the entire data source into memory.

~~~ts
import {
  LoggerService,
} from '@backstage/backend-plugin-api';
import { Config } from '@backstage/config';
import {
  DocumentCollatorFactory,
  IndexableDocument,
} from '@backstage/plugin-search-common';
import { Readable } from 'node:stream';

type Runbook = {
  id: string;
  title: string;
  body: string;
  owner?: string;
};

type RunbookPage = {
  items: Runbook[];
  nextCursor?: string;
};

export class RunbooksCollatorFactory
  implements DocumentCollatorFactory
{
  public readonly type = 'runbooks';

  private constructor(
    private readonly baseUrl: string,
    private readonly token: string | undefined,
    private readonly logger: LoggerService,
  ) {}

  static fromConfig(config: Config, logger: LoggerService) {
    const baseUrl = config
      .getString('runbooks.baseUrl')
      .replace(/\/+$/, '');
    const token = config.getOptionalString('runbooks.token');

    return new RunbooksCollatorFactory(baseUrl, token, logger);
  }

  async getCollator(): Promise<Readable> {
    return Readable.from(this.execute());
  }

  private async *execute(): AsyncGenerator<IndexableDocument> {
    this.logger.info('Starting runbooks collation');
    let cursor: string | undefined;

    do {
      const url = new URL(this.baseUrl + '/runbooks');
      if (cursor) {
        url.searchParams.set('cursor', cursor);
      }

      const headers: Record<string, string> = {
        Accept: 'application/json',
      };
      if (this.token) {
        headers.Authorization = 'Bearer ' + this.token;
      }

      const response = await fetch(url, {
        headers,
        signal: AbortSignal.timeout(10_000),
      });

      if (!response.ok) {
        throw new Error(
          'Runbooks API failed with HTTP ' + response.status,
        );
      }

      const page = (await response.json()) as RunbookPage;
      for (const runbook of page.items) {
        yield {
          title: runbook.title,
          text: runbook.body,
          location:
            '/docs/runbooks/' + encodeURIComponent(runbook.id),
        };
      }

      cursor = page.nextCursor;
    } while (cursor);

    this.logger.info('Completed runbooks collation');
  }
}
~~~

This example assumes the API returns `items` and `nextCursor`; replace it with your actual response schema. In production, validate JSON at runtime, handle timeouts/network errors, perform bounded retries, and log status/request IDs without logging Authorization headers. Verify your Node runtime supports `AbortSignal.timeout`; if not, use `AbortController` with a cleaned-up timer.

For large datasets, always use cursor/page pagination and yield each record individually. Never collect all records into an array before creating the Readable stream. If the API supports incremental sync or updated-since cursors, consider it to reduce indexing cost, while keeping a strategy for removing documents deleted at the source.

## 19. Registering the Collator via the Search Extension Point

The Search backend exposes `searchIndexRegistryExtensionPoint` from `@backstage/plugin-search-backend-node/alpha`. The module uses the Scheduler Service to run the collator on a schedule:

~~~ts
import {
  coreServices,
  createBackendModule,
  readSchedulerServiceTaskScheduleDefinitionFromConfig,
} from '@backstage/backend-plugin-api';
import {
  searchIndexRegistryExtensionPoint,
} from '@backstage/plugin-search-backend-node/alpha';
import { RunbooksCollatorFactory } from './collator/RunbooksCollatorFactory';

const defaultSchedule = {
  initialDelay: { seconds: 3 },
  frequency: { minutes: 10 },
  timeout: { minutes: 15 },
};

export const searchRunbooksModule = createBackendModule({
  pluginId: 'search',
  moduleId: 'runbooks-collator',
  register({ registerInit }) {
    registerInit({
      deps: {
        config: coreServices.rootConfig,
        logger: coreServices.logger,
        scheduler: coreServices.scheduler,
        indexRegistry: searchIndexRegistryExtensionPoint,
      },
      async init({ config, logger, scheduler, indexRegistry }) {
        const scheduleConfig = config
          .getOptionalConfig('search.collators.runbooks')
          ?.getOptionalConfig('schedule');

        const schedule = scheduleConfig
          ? readSchedulerServiceTaskScheduleDefinitionFromConfig(
              scheduleConfig,
            )
          : defaultSchedule;

        indexRegistry.addCollator({
          schedule: scheduler.createScheduledTaskRunner(schedule),
          factory: RunbooksCollatorFactory.fromConfig(config, logger),
        });
      },
    });
  },
});
~~~

`pluginId: 'search'` identifies the target plugin; `moduleId` identifies the collator module. `searchIndexRegistryExtensionPoint` is currently imported from `/alpha`, so pin compatible Backstage packages and verify the API when upgrading. Do not substitute a custom extension point or import from a package that does not publish that API.

Export the module:

~~~ts
export { searchRunbooksModule as default } from './module';
~~~

## 20. Installing the Search Collator Module in the Backend

Both the Search backend and the custom module must be installed in the same backend instance:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(
  import('@internal/plugin-search-backend-module-runbooks'),
);

backend.start();
~~~

If the Search backend is not installed, the module cannot resolve the extension point. If the CLI already added the module package to `packages/backend/src/index.ts`, verify the configuration instead of adding a duplicate import line.

## 21. Testing the Search Collator with TestPipeline

Search provides `TestPipeline` from `@backstage/plugin-search-backend-node` to run the collator as a test pipeline and inspect generated documents.

~~~ts
import { mockServices } from '@backstage/backend-test-utils';
import { TestPipeline } from '@backstage/plugin-search-backend-node';
import { RunbooksCollatorFactory } from './RunbooksCollatorFactory';

describe('RunbooksCollatorFactory', () => {
  it('creates searchable documents from runbooks', async () => {
    const factory = RunbooksCollatorFactory.fromConfig(
      mockServices.rootConfig({
        data: {
          runbooks: {
            baseUrl: 'https://ops-api.sandbox.example.test',
            token: 'test-token',
          },
        },
      }),
      mockServices.logger.mock(),
    );

    const collator = await factory.getCollator();
    const { error, documents } = await TestPipeline
      .fromCollator(collator)
      .execute();

    expect(error).toBeUndefined();
    expect(documents).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          title: 'Restart payments API',
          text: 'Check deployment and restart the workload',
          location: '/docs/runbooks/payments-restart',
        }),
      ]),
    );
  });
});
~~~

Tests should mock upstream HTTP calls rather than hitting real APIs. Verify the factory's type, document count, title/text/location, pagination, duplicate IDs, missing fields, HTTP errors, timeouts, and behavior when a page fails. Ensure tests restore mocked fetch/handlers after each case.

## 22. Monitoring Indexing Schedules and Search Quality

The collator runs via the Scheduler Service. In operations, monitor:

- Last run timestamp and execution duration.
- Number of documents emitted and number of failed documents.
- Upstream API response time.
- Number of pages/cursors and retry counts.
- Authentication errors, rate limits, timeouts, and schema mismatches.
- Timestamp of the most recent Search index update.

Running too frequently increases load on the data source and index engine; running too infrequently leaves Search results stale. Pick a frequency suited to freshness SLAs, data volume, and Search engine capacity. Scheduled task timeouts do not automatically abort every HTTP request inside a collator; each outbound request still needs its own deadline/cancellation.

If a collator fails mid-run, inspect scheduler status and backend logs. Do not assume a failed indexing run automatically preserves the latest full set of results; verify the indexer/search engine behavior for your deployed version.

## 23. Security for Scaffolder Actions and Search Collators

A Scaffolder action can write files, create repositories, provision cloud resources, or call administrative APIs. A Search collator can replicate content from source systems into a centralized index. Both must be evaluated for permissions and data exposure.

**For Scaffolder actions:**

- Validate inputs with schemas and check business rules in the handler.
- Confine paths inside the workspace using `resolveSafeChildPath`.
- Keep credentials in the backend/secret manager; never return secrets via `ctx.output`.
- Apply action permissions and restrict projects, namespaces, repositories, and cloud accounts.
- Use checkpoints/idempotency for side effects that could repeat during task recovery.
- Do not allow untrusted templates to invoke actions holding production privileges.

**For Search collators:**

- Index only content that portal users are permitted to search.
- Never index tokens, secrets, private keys, or unnecessary personal information.
- If the source enforces user/group ACLs, design corresponding authorization for Search; UI filtering is not a security boundary.
- Validate source IDs and locations; never construct links to arbitrary hosts.
- Use read-only credentials and scope them to the required endpoints/projects.
- Never write tokens or sensitive responses into logs.

## 24. Comparing the Two Modules and Operational Choices

| Criterion | Scaffolder module | Search module |
| --- | --- | --- |
| Target plugin | `scaffolder` | `search` |
| Extension point | `scaffolderActionsExtensionPoint` | `searchIndexRegistryExtensionPoint` |
| API package | `@backstage/plugin-scaffolder-node` | `@backstage/plugin-search-backend-node/alpha` |
| Implementation | `createTemplateAction` | `DocumentCollatorFactory` |
| Trigger | User runs a template | Scheduler/indexing |
| Contract | Zod input/output and action context | `type`, `IndexableDocument` stream |
| Primary testing | `createMockActionContext` | `TestPipeline.fromCollator` |
| Key risks | Side effects, write permissions, task retries | Sensitive data, freshness, indexing load |

Modules are appropriate when you want to deploy an extension that can be toggled independently, versioned separately, and reused across multiple Backstage apps. If you only need minor logic and the plugin already provides an equivalent action/collator, prefer reusing the existing extension over creating a duplicate module.

## 25. Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Action does not appear in `/create/actions` | Module not installed or not registered with Scaffolder | Check backend entrypoint, module ID, and plugin ID |
| Backend reports extension point not found | Missing target Scaffolder/Search plugin or wrong package export | Install target plugin in same backend and check import path |
| Duplicate action ID | Two modules register the same ID | Namespace action IDs and audit modules |
| Template reports action does not exist | Wrong action ID or module not loaded | Match `action:` with `createTemplateAction.id` |
| Input validation fails | Template input does not match Zod schema | Check required fields, types, and regex |
| File written outside workspace | Unsafe path joining used | Use `resolveSafeChildPath` and test path traversal |
| Task recovery creates duplicate resource | Handler is not idempotent | Use checkpoints and upstream idempotency keys |
| Action does not receive config/cache | Module did not inject core services | Add service to `deps` and pass into factory |
| Search returns no runbook results | Collator not registered or index job failed | Check module, schedule, and scheduler logs |
| Search results have wrong type | Inconsistent `factory.type` | Use a stable type aligned with renderers/filters |
| Collator does not run on schedule | Wrong config path or schedule schema | Check `search.collators.<id>.schedule` |
| Collator consumes excessive memory | Loading all records before yielding | Use an async generator and cursor pagination |
| Collator hits 401/403 | Invalid token or missing read permissions | Check secrets and source-system RBAC |
| Search index serves stale data | Schedule too infrequent or indexing failing | Check last run, frequency, and upstream errors |
| Module build fails after Backstage upgrade | Extension point/API version changed | Compare package versions and type definitions |

The investigation order should be **module package → backend registration → plugin ID/module ID → extension point import → configuration/dependencies → handler/factory → task/scheduler logs → output/index**.

## 26. Hands-on Practice: Scaffolder Action

Create the `acme:deployment:descriptor:create` action for a service scaffolding template:

1. Use the CLI to create a `scaffolder-backend-module`.
2. Write the action with an input schema for service name, namespace, and container image.
3. Create the deployment descriptor file in the workspace using `resolveSafeChildPath`.
4. Declare output `filePath` for the template to use in subsequent steps.
5. Create a backend module with `pluginId: 'scaffolder'` and a unique module ID.
6. Inject the action via `scaffolderActionsExtensionPoint.addActions`.
7. Export the module and install it in the backend alongside the Scaffolder backend.
8. Create a Software Template invoking the action and verify the output.
9. Write unit tests using `createMockActionContext`.
10. Test invalid inputs, path traversal, and permission policies.

Completion criteria: the action appears in `/create/actions`, the template generates the expected file, the output can be referenced in later steps, and requests cannot write outside the workspace.

## 27. Hands-on Practice: Search Collator

Create a `runbooks` collator to ingest runbooks from an operations API into Search:

1. Use the CLI to create a `search-collator-module`.
2. Install `@backstage/plugin-search-common` and `@backstage/plugin-search-backend-node` per the template.
3. Declare `runbooks.baseUrl` and a read-only token via secret manager.
4. Implement `RunbooksCollatorFactory` with `type = 'runbooks'`.
5. Read the API with cursor pagination and yield `title`, `text`, and `location`.
6. Create a module with `pluginId: 'search'` and module ID `runbooks-collator`.
7. Inject root config, logger, scheduler, and `searchIndexRegistryExtensionPoint`.
8. Register the collator with a 15-minute schedule.
9. Install the Search backend and module into the same backend instance.
10. Test using `TestPipeline.fromCollator`.
11. Search for a runbook in the Search UI and confirm the location opens the right page.
12. Verify ACLs, token scopes, timeouts, rate limits, and stale-data handling.

Completion criteria: the collator produces valid documents, the Search index receives the `runbooks` type, the schedule executes properly, and no content beyond portal read permissions is indexed.

## 28. Checklist and Completion Criteria

- [ ] Target plugin and appropriate extension point have been identified.
- [ ] Module has the right `pluginId` and a unique `moduleId`.
- [ ] Module depends only on the target plugin's public extension point.
- [ ] Module is installed alongside the target plugin in the same backend instance.
- [ ] Scaffolder action has a namespaced ID, input/output schemas, and clear description.
- [ ] Action validates inputs, confines file paths, and controls side effects.
- [ ] Action uses `ctx.output`, `ctx.logger`, and checkpoints appropriately.
- [ ] Action permissions are enforced on sensitive operations.
- [ ] Search collator implements `DocumentCollatorFactory` with a stable type.
- [ ] Every Search document has valid `title`, `text`, and `location`.
- [ ] Collator uses an async generator and pagination for large datasets.
- [ ] Config, secrets, and endpoints are managed on the backend.
- [ ] Schedule has appropriate initial delay, frequency, and timeout.
- [ ] Alpha API for the Search extension point is pinned and checked for compatibility.
- [ ] Action tests use `createMockActionContext`.
- [ ] Collator tests use `TestPipeline.fromCollator`.
- [ ] Upstream errors, timeouts, rate limits, and malformed schemas have been tested.
- [ ] No secrets or unauthorized content are indexed.
- [ ] Logs, metrics, and runbooks exist for task/scheduler/index failures.
- [ ] Module registration verified in a backend sandbox before production.

Learners complete the topic **Backend Extensions — Extending Scaffolder Actions or Search Collators via Modules** when they can create a backend module, register a custom action or collator through an extension point, integrate the module into the backend, test the contract, and design appropriate permissions and credentials. This skill enables **DEVOPS_BACKSTAGE** to extend self-service workflows and bring additional operational knowledge into Search while keeping plugin structure maintainable.

## References

- [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage — Writing Tests for Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/)
- [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/)
- [Backstage — Writing Custom Collators](https://backstage.io/docs/features/search/custom-collators/)
- [Backstage — Integrating Search into a Plugin](https://backstage.io/docs/plugins/integrating-search-into-plugins/)
- [Backstage — New Backend System and Modules](https://backstage.io/docs/plugins/new-backend-system/)
- [Backstage — Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/)
- [Backstage — Scheduler Service](https://backstage.io/docs/backend-system/core-services/scheduler/)
- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/)
- [Backstage — Scaffolder Actions API](https://backstage.io/api/stable/modules/_backstage_plugin-scaffolder-node.index.html)
- [Backstage — Search Backend API](https://backstage.io/api/stable/modules/_backstage_plugin-search-backend-node.html)
