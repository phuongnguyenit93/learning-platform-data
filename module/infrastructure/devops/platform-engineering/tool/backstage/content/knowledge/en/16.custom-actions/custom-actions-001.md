# Evaluating Custom Action Needs and Built-in Options

## 1. Lesson Objectives

In the **DEVOPS_BACKSTAGE** module, Backstage combines **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** to create a self-service developer experience. Scaffolder provides many built-in actions to fetch skeletons, render files, create repositories, publish source code, and register entities in the Catalog. Community actions and ecosystem backend modules can also extend these capabilities.

When a workflow needs an additional step, the first question should not be "how do we write a custom action?" but rather **"where does this capability already exist, and do we really need a custom action?"**. Writing duplicate actions increases maintenance costs, expands the security surface, and introduces another internal API that templates must depend on.

This lesson helps learners:

- Find and evaluate already-installed actions, built-in actions, and community actions.
- Distinguish between actions, template composition, templating filters, custom field extensions, and backend services/providers.
- Determine when a business requirement is specific enough to warrant a custom action.
- Design the input/output contract and responsibilities of an action.
- Register a custom action in a Scaffolder backend module.
- Test, secure, operate, and manage the lifecycle of an action.

## 2. Starting from Business Requirements

A requirement is often described in terms close to the user:

- "When creating a service, create a repository and register the Component."
- "After publishing source code, register the service in the CMDB."
- "Create a namespace and assign quotas according to Platform standards."
- "Send new service information to the cost management system."
- "Validate the service name before creating the repository."

Before choosing a technology, clarify:

1. **Desired outcome:** creating files, creating a repository, updating a system, or just transforming data?
2. **Trigger point:** user running a template, an SCM event, a scheduled job, or a plugin request?
3. **Side effects:** does it write data or create external resources?
4. **Reusability:** do multiple templates need the same business logic?
5. **Permissions:** what credentials does the action need, and which resources is it allowed to affect?
6. **Errors and retries:** if an earlier step succeeds but a later step fails, how should it be handled?

Do not turn every step in a workflow into a custom action. A template can compose multiple built-in actions; a custom action should only encapsulate the business logic that is genuinely missing.

## 3. Checking What Already Exists Before Writing New Code

### 3.1. Viewing the List of Installed Actions

Backstage provides a list of registered actions at:

~~~text
/create/actions
~~~

In a local environment, this can usually be opened at:

~~~text
http://localhost:3000/create/actions
~~~

This list reflects the actions registered by the current backend. It does not necessarily include every action installable from the ecosystem, so check the documentation and packages of relevant modules as well.

Information to review for each action:

- Action ID and description.
- Input schema, required fields, and data types.
- Output schema and values that can be passed to subsequent steps.
- Documentation/examples on the action page.
- Credentials and permissions required by the action.
- Package/module providing the action and compatible versions.

### 3.2. Reviewing Built-in Actions and Action Modules

Scaffolder includes built-in actions for common steps:

| Need | Action or action group to consider |
| --- | --- |
| Fetch and render skeleton | `fetch:template`, `fetch:plain` |
| Create or publish repository | `publish:github`, `publish:gitlab`, corresponding SCM publish actions |
| Create branch/pull request | Actions from the corresponding SCM module |
| Register entity | `catalog:register` |
| Unregister entity | `catalog:unregister` if provided in the version/module in use |
| Log or debug | `debug:log` |
| Generate content from a generator | Actions from the appropriate module such as Cookiecutter/Yeoman |

In addition to default actions, Backstage has action modules to integrate with Azure DevOps, Bitbucket Cloud/Server, Gerrit, Gitea, GitHub, GitLab, Rails, Sentry, and Cookiecutter. The list of modules varies by version; check the Builtin Actions page to choose the current package.

Action modules usually need to be added to the backend as a package dependency and registered in the backend entry point. Example of installing the GitHub action module:

~~~sh
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-github
~~~

With the backend system:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(
  import('@backstage/plugin-scaffolder-backend-module-github'),
);

backend.start();
~~~

This is a simplified example; a real application needs to keep the other plugins/modules in use. Do not install a module just because the package name looks relevant: check its action IDs and input schemas first.

### 3.3. Finding Community Actions

If built-in actions do not meet the requirement, check:

- Backstage Plugin Directory, filtered by Scaffolder.
- Community Plugins repository.
- Internal packages already developed by the organization.
- Open-source modules maintained by SCM vendors or DevOps platforms.

Evaluate community actions based on maintenance quality, compatibility with your Backstage version, license, publisher, tests, required permissions, and recent activity. Do not install a package just because an action has the right name; backend actions run with server privileges, so you must review the source code and dependencies.

## 4. Decision Tree: Reuse, Compose, or Write an Action?

~~~mermaid
flowchart TD
  Need["New automation requirement"]
  Existing{"Does a suitable action/module<br/>already exist?"}
  Compose{"Can existing actions<br/>be composed?"}
  Transform{"Only need to transform data<br/>or compute a value?"}
  Trigger{"Does the task run outside Scaffolder<br/>on a schedule/event?"}
  Custom["Write a custom Scaffolder action"]
  Provider["Backend service / provider / event handler"]
  Filter["Custom templating filter/global"]
  ComposeSteps["Compose built-in actions in template"]
  Reuse["Install and configure existing action"]
  Need --> Existing
  Existing -->|Yes| Reuse
  Existing -->|No| Compose
  Compose -->|Yes| ComposeSteps
  Compose -->|No| Transform
  Transform -->|Yes| Filter
  Transform -->|No| Trigger
  Trigger -->|Yes| Provider
  Trigger -->|No| Custom
~~~

Guidance for choosing:

- **Existing action:** behavior is already supported by a module and meets the requirement.
- **Composing multiple actions:** each individual step already exists; you only need to connect data and conditions.
- **Custom filter/global:** only need to transform data or provide a value for use in template expressions.
- **Custom action:** need a business operation with side effects, internal integration, or specific logic invoked inside a Scaffolder task.
- **Backend service/provider/event handler:** work that must run periodically, synchronize continuously, or react to events independently of a user running a template.

If the requirement is merely renaming, string concatenation, parsing an entity reference, or normalizing a slug, a custom action is usually overkill. If the requirement is continuously syncing all repositories into the Catalog, a Scaffolder action is also not the right place.

## 5. Evaluation Matrix for Custom Action Needs

Score each criterion according to fit to make a decision:

| Criterion | Favors built-in/composition | Favors custom action |
| --- | --- | --- |
| Business logic | Standard behavior shared across many organizations | Organization-specific or internal platform workflow |
| Input/output | Existing schemas satisfy the need | Needs a custom business contract |
| Integration | SCM, Catalog, and generators already have modules | Internal system has no existing integration |
| Side effects | Current actions already handle everything needed | Needs to call an API or create resources not yet supported |
| Reusability | Actions can be composed per template | The same operation is needed across multiple templates |
| Maintenance | Module is actively maintained and compatible | Has an owning team, tests, and upgrade commitment |
| Security | Permissions of current actions are appropriate | Needs dedicated credentials, allowlists, or permissions |
| Operations | Current retry/log/output behavior is sufficient | Needs custom idempotency, checkpoints, or error handling |

### Examples

| Requirement | Reasonable choice | Reason |
| --- | --- | --- |
| Create GitHub repository and register Component | Combine `publish:github` + `catalog:register` | Standard operations already exist |
| Generate config files from skeleton | `fetch:template` | Variable and file rendering already exists |
| Normalize name into a slug | Built-in/custom filter | Purely a data transformation |
| Create service record in internal CMDB | Custom action if invoked from a template | Has custom business logic and internal API |
| Sync Groups/Users from HRIS nightly | Entity provider or integration service | Periodic sync, not a user-initiated task |
| Validate form has a valid owner field | Form schema/field validation or policy | No side effects required |
| Provision namespace and quota per template request | Existing action if module supports it; otherwise a narrow custom action | Controlled resource creation operation |
| Update dashboard every 5 minutes | Backend scheduler/service | Should not depend on a Scaffolder task |

## 6. When Is a Custom Action the Right Choice?

A custom action is worth considering when most of the following conditions hold:

1. **There is a clear business operation:** for example, registering a service with the CMDB, creating a project in an internal system, or provisioning a namespace according to policy.
2. **Invoked within a Scaffolder workflow:** the operation happens when a developer runs a template or automation task.
3. **No suitable existing action:** built-in actions, vendor modules, and community actions do not satisfy the required contract.
4. **Reusable:** multiple templates or teams need the same behavior.
5. **Clear responsibility boundary:** the action performs one clearly named job rather than becoming an "arbitrary API caller" action.
6. **Can be secured:** credentials, inputs, target destinations, and permissions can be restricted.
7. **Testable and operable:** has success/error paths, logging, timeouts, retries, and idempotency.

Do not write an action just to wrap a single shell command or a simple API call if a built-in action, official module, or existing backend service already handles it well. Also do not write a generic action that allows templates to pass arbitrary URLs, methods, and headers; that kind of action easily becomes an over-privileged API proxy.

## 7. Distinguishing Custom Actions from Other Extensions

| Mechanism | When to use | Example |
| --- | --- | --- |
| Custom Scaffolder action | Perform a backend operation with input/output and potential side effects | Register a service in the CMDB |
| Custom templating filter | Transform a value inside an expression | Normalize a service slug |
| Global function/value | Provide a shared value for expressions | Non-sensitive timestamp or organization slug |
| Custom field extension | Create a specialized input UI in the form | Select a cluster from a filtered list |
| Backend service | Provide logic used by multiple plugins/APIs | Authenticated CMDB client with retries |
| Entity provider | Sync entities from external sources into Catalog | Discover services from CMDB |
| Scheduler/event handler | Run tasks on a schedule or event | Sync deployment status hourly |

An action can take a backend service as a dependency. This is better than embedding the entire client, credentials, and communication logic inside the handler. The backend service can also be reused by other API plugins or providers.

## 8. Designing the Contract Before Writing Code

Before creating an action, define its contract:

### Action ID and Responsibility

Use a namespaced format such as:

~~~text
provider:entity:verb
~~~

Examples:

- `acme:service:register`
- `acme:platform:namespace:create`
- `acme:security:repository:scan`

The name should clearly indicate the system/entity/action and avoid colliding with built-in action IDs that may be added in the future. Prefer camelCase for step IDs in templates; action IDs should follow the namespaced convention with the verb at the end.

### Input Schema

The input needs:

- Clear field names.
- Data types and constraints.
- Required/optional fields.
- Syntax validation and business validation.
- Descriptions so template authors understand how to use it.
- No arbitrary credentials or URLs accepted unless necessary.

### Output Schema

Output should only return data needed by subsequent steps, such as:

- Created record or resource ID.
- Detail page URL.
- Entity reference.
- Status or result code.

Do not return access tokens, private keys, passwords, or raw responses that may contain sensitive data.

### Errors and Repeatability

Define upfront:

- Input errors: reject immediately without calling external systems.
- Authentication/authorization errors: clearly report which permission is missing without leaking secrets.
- Network/timeout errors: perform bounded retries if the operation is safe.
- Resource conflict errors: look up and return the existing resource or report a conflict per the contract.
- Re-run tasks: use an idempotency key or checkpoint to avoid creating duplicates.

## 9. Example: When You Need an Action to Register a Service in an Internal CMDB

Suppose an organization already has built-in actions to create a repository and register a Component in the Catalog, but the internal CMDB lacks a suitable action. The template needs to register service metadata after publishing the source code.

### 9.1. Proposed Contract

| Component | Design |
| --- | --- |
| Action ID | `acme:service:register` |
| Purpose | Create or update a service record in the CMDB |
| Input | `serviceName`, `ownerRef`, `repositoryUrl` |
| Output | `serviceId`, `serviceUrl` |
| Credential | Backend-managed service identity |
| Validation | Service name matches pattern; repository host is on allowlist |
| Idempotency | CMDB supports upsert or action uses an idempotency key |
| Audit | Log task ID, actor, service ID, and outcome; never log tokens |

### 9.2. Creating an Action with a Zod Schema

Example using the current `createTemplateAction` API:

~~~ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';

type CmdbClient = {
  registerService(input: {
    serviceName: string;
    ownerRef: string;
    repositoryUrl: string;
  }): Promise<{
    id: string;
    url: string;
  }>;
};

export const createRegisterCmdbServiceAction = (options: {
  cmdbClient: CmdbClient;
}) =>
  createTemplateAction({
    id: 'acme:service:register',
    description: 'Register service metadata in the company CMDB',
    schema: {
      input: {
        serviceName: (z) =>
          z.string().regex(/^[a-z][a-z0-9-]{0,49}$/),
        ownerRef: (z) => z.string().min(1),
        repositoryUrl: (z) => z.string().url(),
      },
      output: {
        serviceId: (z) => z.string(),
        serviceUrl: (z) => z.string().url(),
      },
    },
    async handler(ctx) {
      const repository = new URL(ctx.input.repositoryUrl);
      if (
        repository.protocol !== 'https:' ||
        repository.hostname !== 'github.com'
      ) {
        throw new Error('Repository host is not allowed');
      }

      const result = await options.cmdbClient.registerService({
        serviceName: ctx.input.serviceName,
        ownerRef: ctx.input.ownerRef,
        repositoryUrl: ctx.input.repositoryUrl,
      });

      ctx.output('serviceId', result.id);
      ctx.output('serviceUrl', result.url);
      ctx.logger.info('Registered service in CMDB');
    },
  });
~~~

The regex restricts the service name to 1–50 characters, starting with a lowercase letter and containing only lowercase letters, digits, or hyphens. The hostname check illustrates a minimal allowlist; a production system should configure the allowed host list from backend config. `CmdbClient` is injected from the backend module and handles authentication, timeouts, retries, and error handling itself. The action does not accept tokens from the form and does not let templates specify arbitrary hosts.

### 9.3. Registering the Action in a Scaffolder Backend Module

The Backstage CLI can scaffold the module structure:

~~~sh
yarn backstage-cli new
~~~

Select `scaffolder-backend-module`, then name the module. Inside the module, use the Scaffolder extension point to register the action:

~~~ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { scaffolderActionsExtensionPoint } from '@backstage/plugin-scaffolder-node/alpha';
import { createCmdbClient } from './services/cmdbClient';

export const scaffolderCmdbModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'cmdb',
  register(reg) {
    reg.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
        config: coreServices.rootConfig,
      },
      async init({ scaffolder, config }) {
        const cmdbClient = createCmdbClient({
          baseUrl: config.getString('cmdb.baseUrl'),
          token: config.getString('cmdb.token'),
        });
        scaffolder.addActions(
          createRegisterCmdbServiceAction({ cmdbClient }),
        );
      },
    });
  },
});
~~~

`createCmdbClient` is the organization's custom client that reads the base URL from config and receives a runtime-provided token via a secret manager (for example, an environment variable). Never write tokens directly into committed config files. The extension point API belongs to the Scaffolder Node package; verify your workspace's Backstage version before using the alpha import.

Register the module in the backend entry point:

~~~ts
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(
  import('@internal/plugin-scaffolder-backend-module-cmdb'),
);
~~~

Do not register the same action ID twice. After the backend starts, verify that the action appears at `/create/actions`.

### 9.4. Combining Custom Actions with Built-in Actions

A template can chain actions in sequence:

~~~yaml
steps:
  - id: fetchBase
    name: Render service skeleton
    action: fetch:template
    input:
      url: ./skeleton
      values:
        name: ${{ parameters.name }}
        owner: ${{ parameters.owner }}

  - id: publishRepository
    name: Publish source repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: registerCatalog
    name: Register in Software Catalog
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publishRepository.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml

  - id: registerCmdb
    name: Register service in CMDB
      action: acme:service:register
    input:
      serviceName: ${{ parameters.name }}
      ownerRef: ${{ parameters.owner }}
      repositoryUrl: ${{ steps.publishRepository.output.remoteUrl }}
~~~

The template uses built-in actions for rendering, publishing, and Catalog registration; the custom action only handles the CMDB part that lacks a suitable module. The output structure of the publish action must be verified against the installed provider/version.

## 10. Separating Business Logic from the Scaffolder Action

An action should not contain all system integration logic. A maintainable design typically consists of:

~~~mermaid
flowchart TD
  Template["Software Template"]
  Action["Scaffolder action<br/>input validation / output"]
  Service["Backend service<br/>business rules"]
  Client["CMDB API client<br/>auth / timeout / retry"]
  CMDB["Internal CMDB"]
  Template --> Action --> Service --> Client --> CMDB
~~~

Division of responsibilities:

- **Action:** defines input/output, orchestrates a single operation, and reports results back to the task.
- **Backend service:** executes business rules that can be shared across multiple plugins.
- **API client:** handles HTTP, authentication, timeouts, retries, response parsing, and error mapping.
- **CMDB:** authoritative source of truth for service records.

If the same logic is needed from an API plugin, an event handler, and Scaffolder, place that logic in a service instead of duplicating it in each action.

## 11. Securing Custom Actions

Custom actions run on the backend and can access the filesystem, network, credentials, or internal services under the process permissions. Therefore, all inputs from templates must be treated as untrusted data.

### Inputs and Endpoints

- Validate both schema and business values on the backend.
- Use allowlists for SCM hosts, CMDB endpoints, namespaces, and resource types.
- Do not let templates pass arbitrary URLs for the backend to fetch; prevent SSRF.
- Do not interpolate inputs into shell commands or unparameterized SQL.
- For file paths, use a safe path resolution helper such as `resolveSafeChildPath` to prevent path traversal.

### Credentials

- Use backend-managed service identities/credentials.
- Do not accept administrative tokens through forms unless strictly necessary.
- Do not write secrets into loggers, task outputs, rendered files, or repositories.
- Scope credentials to the required APIs/operations and target resources.
- Separate read and write permissions if the action covers distinct use cases.

### Side Effects and Permissions

- Verify that the user is authorized to run the template/action via the Permission Framework.
- Verify owners, repositories, and namespaces on the backend; do not rely on frontend input pickers as a security boundary.
- Design operations to be safely retried without creating duplicate resources.
- Enforce timeouts, concurrency limits, and rate limits for external systems.
- Log audit events with actor/task/resource/result, never credentials.

Do not write a generic `http:request` action that lets templates specify arbitrary methods, URLs, and headers unless a strict control model is in place. Narrow, domain-specific actions are easier to review and restrict.

## 12. Idempotency, Checkpoints, and Error Handling

A task can re-run after a backend restart or user retry. If an action has already created a CMDB record but the task failed to persist its output in time, a subsequent run could create a duplicate record.

Approaches to handle this:

1. **Idempotent API:** use upsert or an idempotency key supported by the target system.
2. **Lookup before create:** search for a record by a stable service key and create only if it does not yet exist.
3. **Checkpoint:** use `ctx.checkpoint` to persist the result of a successful operation during Scaffolder task recovery.
4. **Compensation:** if a workflow has multiple side effects, define compensating actions or a state requiring manual intervention.

Checkpoint example:

~~~ts
const result = await ctx.checkpoint?.({
  key: 'cmdb.register-service.v1',
  fn: async () =>
    options.cmdbClient.registerService({
      serviceName: ctx.input.serviceName,
      ownerRef: ctx.input.ownerRef,
      repositoryUrl: ctx.input.repositoryUrl,
    }),
});
~~~

The checkpoint key must be unique within the task scope and stable across retries. If you change the structure of the stored result, version the key—for example, `cmdb.register-service.v2`—to avoid reusing an incompatible cached result. If an action can appear multiple times in a single task, the key must distinguish each invocation.

Error classification:

| Error type | Recommended behavior |
| --- | --- |
| Invalid input | Stop before calling the API |
| 401/403 | Report credential/permission error; do not retry indefinitely |
| 404 referenced resource | Clearly report missing ID/reference |
| 409 conflict | Inspect existing record or return a business error |
| 429 rate limit | Perform bounded retries honoring Retry-After/backoff |
| Timeout/5xx | Perform bounded retries if the operation is idempotent |
| Unknown error | Log correlation ID and return an actionable message |

Do not automatically retry resource-creation operations without idempotency or duplicate checking.

## 13. Testing Actions Before Release

A custom action needs tests covering both its contract and its handler:

| Test group | Coverage |
| --- | --- |
| Schema | Required fields, data types, bounds, and invalid URLs |
| Happy path | API client is called with expected input and outputs are emitted |
| Error path | 401, 403, 404, conflict, timeout, 429, and 5xx |
| Security | Off-allowlist URLs, path traversal, input injection, no secrets logged |
| Idempotency | Retries do not create duplicate records/resources |
| Checkpoint | Task recovery returns saved result and keys are properly versioned |
| Integration | Action works inside Scaffolder backend and real templates |
| Compatibility | Packages/APIs are compatible with the Backstage version in use |

Backstage provides dedicated documentation on writing tests for Template Actions. Test the handler with a mock client and mock context first, then add an integration test with the backend module. For external APIs, use a sandbox or mock server; never create production resources in unit tests.

Simplified unit test example:

~~~ts
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';
import { createRegisterCmdbServiceAction } from './registerCmdbService';

it('registers a service and exposes the CMDB reference', async () => {
  const cmdbClient = {
    registerService: jest.fn().mockResolvedValue({
      id: 'svc-123',
      url: 'https://cmdb.example.com/services/svc-123',
    }),
  };
  const action = createRegisterCmdbServiceAction({ cmdbClient });
  const ctx = createMockActionContext({
    input: {
      serviceName: 'payments-api',
      ownerRef: 'group:default/payments-team',
      repositoryUrl: 'https://github.com/acme/payments-api',
    },
  });

  await action.handler(ctx);

  expect(cmdbClient.registerService).toHaveBeenCalledWith({
    serviceName: 'payments-api',
    ownerRef: 'group:default/payments-team',
    repositoryUrl: 'https://github.com/acme/payments-api',
  });
  expect(ctx.output).toHaveBeenCalledWith('serviceId', 'svc-123');
});
~~~

This is a simplified Jest example; in real tests, add assertions for `serviceUrl`, off-allowlist hostnames, CMDB errors, and retry/checkpoint behavior.

### TemplateExample

Custom actions can declare examples to document usage. Examples are displayed on `/create/actions`, helping template authors understand inputs/outputs without reading source code.

When creating an action, attach a `TemplateExample` array to the `examples` property of `createTemplateAction`. Each example should illustrate a valid usage with mock input.

A minimal example:

~~~yaml
steps:
  - id: registerCmdb
    name: Register service in CMDB
    action: acme:service:register
    input:
      serviceName: payments-api
      ownerRef: group:default/payments-team
      repositoryUrl: https://github.com/acme/payments-api
~~~

Examples must use mock data, never tokens or sensitive internal URLs. Keep examples synchronized with the schema so users can copy and adapt them.

## 14. Operating and Managing the Action Lifecycle

Once an action is used by multiple templates, it becomes an internal API that requires governance:

- **Owner:** the team responsible for bug fixes, dependency updates, and answering questions.
- **Version:** input/output changes can break existing templates; plan migrations or versioning.
- **Documentation:** descriptions, schemas, TemplateExamples, and error guides.
- **Observability:** log task ID, action ID, operation, and correlation ID; never log secrets.
- **Metrics:** run counts, success rates, latency, error breakdown by type, and retry counts.
- **Credentials:** monitor expiration, rotation, and least-privilege scope.
- **Deprecation:** announce ahead of removing an action; provide a replacement action and template migration plan.
- **Compatibility:** verify alpha APIs, Scaffolder packages, and Backstage releases before upgrading.

Name actions following `provider:entity:verb`, namespace with the organization name when appropriate, and prefer camelCase for action/step IDs. Avoid renaming IDs arbitrarily because templates reference them directly.

## 15. Hands-on Exercise

**Scenario:** Platform Engineering has a service-creation template. Rendering the skeleton, creating the GitHub repository, and registering the Component in the Catalog are already handled by existing actions. The organization wants to add a step to register the service in the internal CMDB, but no matching action exists yet.

**Requirements:**

1. Check `/create/actions` and the built-in actions documentation to confirm what already exists.
2. Search for action modules or community actions that can integrate with the CMDB before writing a new one.
3. Explain why the CMDB operation should be a custom action while skeleton rendering, publishing, and Catalog registration should continue using built-in actions.
4. Define the action ID, input schema, output schema, and required permissions.
5. Create the `acme:service:register` action using an injected backend client.
6. Register the action in a Scaffolder backend module.
7. Integrate the custom action into the template after the publish repository step.
8. Design idempotency/checkpoints and conflict handling when a record already exists.
9. Write unit tests covering the happy path, invalid input, API errors, and retries.
10. Add a TemplateExample, owner, logging, and operational documentation.

**Completion criteria:** No action duplicates existing built-in functionality; the custom action only handles the CMDB; inputs/outputs are validated; credentials are managed by the backend; retries do not create duplicate records; the template can read the action output to build a link to the CMDB.

## 16. Decision and Review Checklist

- [ ] Business outcome and trigger have been identified.
- [ ] Checked the list of installed actions at `/create/actions`.
- [ ] Reviewed built-in action modules and community actions.
- [ ] Considered composing multiple existing actions.
- [ ] Verified whether this is a data transformation better suited for a filter.
- [ ] Verified whether this is a periodic/event-driven task better suited for a provider/service.
- [ ] Custom action performs a single, well-defined business operation.
- [ ] Action ID is namespaced and does not collide with other actions.
- [ ] Input/output schemas include descriptions, validation, and stable data types.
- [ ] Credentials and permissions are injected from the backend, not accepted arbitrarily from forms.
- [ ] Appropriate timeouts, error mapping, retries, and idempotency are implemented.
- [ ] Unit/integration tests and security checks are in place.
- [ ] TemplateExamples and documentation are included.
- [ ] Ownership, versioning, metrics, and a deprecation plan are defined.

## 17. Key Takeaways

Before writing a custom action, check **installed actions, built-in action modules, and community actions**. If one already exists, install and configure it; if the individual steps already exist, compose them in the template. Use custom filters for data transformations, providers/services for background synchronization, and custom actions when there is a specific business operation invoked inside Scaffolder. A good action has a small contract, clear schema, least-privilege permissions, stable outputs, retry/idempotency handling, and thorough tests. For DEVOPS_BACKSTAGE, this approach keeps Software Templates maintainable while still extending them to necessary internal integrations.

## References

- [Backstage — Builtin Actions](https://backstage.io/docs/features/software-templates/builtin-actions/)
- [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage — Writing Tests for Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/)
- [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/)
- [Backstage — Scaffolder Configuration](https://backstage.io/docs/features/software-templates/configuration/)
- [Backstage — Plugin Directory](https://backstage.io/plugins/)
- [Backstage — Community Plugins](https://github.com/backstage/community-plugins)
