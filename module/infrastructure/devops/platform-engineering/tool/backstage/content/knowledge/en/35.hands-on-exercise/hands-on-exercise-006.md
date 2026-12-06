# Adding a Tested Custom Action with Side-Effect Controls

## 1. Exercise Objectives

Backstage Software Templates help developers self-serve tasks such as creating repositories, registering components, initializing pipelines, or requesting deployments. When an action has external side effects—such as creating a deployment request or provisioning a resource—the action must validate inputs, restrict permissions, handle retries safely, and leave an audit trail.

This hands-on exercise walks through adding a custom action to the Backstage Scaffolder to create deployment requests. Learners design the input/output contract, validate data, isolate external system calls behind a client interface, support dry-run, idempotency, and checkpoints, write unit tests with a mock client, and register the action in the Scaffolder backend.

After this lesson, learners will be able to:

- Distinguish a custom Scaffolder action from a frontend plugin or backend plugin route.
- Design input/output schemas with clear types, constraints, and descriptions.
- Separate business logic from external API calls for testability.
- Prevent unintended side effects using dry-run, allowlists, and approval gates.
- Design idempotency so retries do not create duplicate requests.
- Use checkpoints appropriately for the deployed Scaffolder version.
- Manage credentials on the backend without passing secrets through template inputs or logs.
- Test success, validation, dry-run, duplicate, timeout, and external system error cases.
- Register the action via a backend module and verify it appears in the Scaffolder.

## 2. Scenario: Action to Create a Deployment Request

A Platform Engineering team operates a Backstage portal using the Software Catalog to manage components and Software Templates for self-service. Developers want to request deploying a service version to `development`, `staging`, or `production`.

The new action has ID:

```text
deployment:create-request
```

The action accepts a component reference, version, environment, change ticket, idempotency key, and dry-run flag. It calls an internal Deployment Request API through a backend-configured client. The internal API is responsible for verifying permissions, change tickets, environment policies, and request state.

| Property | Lab Convention |
| --- | --- |
| Action ID | `deployment:create-request` |
| Main inputs | `componentRef`, `version`, `environment`, `changeTicket` |
| Default mode | `dryRun = true` |
| Environments | `development`, `staging`, `production` |
| Side effect | Creates one deployment request in the internal system |
| Deduplication | Stable `idempotencyKey` for the same intent |
| Credentials | Backend service identity / credential provider |
| Audit | Task ID, component, version, environment, change ticket, result |

In this exercise, the internal API is replaced by an interface and a fake client when running tests. No real deployments are executed.

## 3. Choosing the Right Backstage Extension Point

Backstage has several extension points with different roles:

- **Frontend plugin:** adds pages, cards, tabs, or UI experiences in the portal.
- **Backend plugin:** provides server-side APIs, services, or integrations.
- **Scaffolder custom action:** adds a step callable from a Software Template to execute a specific task.
- **Software Template:** composes actions into a self-service workflow with inputs, processing steps, and outputs.

This exercise builds a custom action for the Scaffolder. The action runs on the backend during task execution; it is not an arbitrary UI button calling directly from the browser.

General flow:

~~~mermaid
flowchart TD
    A[Developer selects Software Template] --> B[Scaffolder receives input]
    B --> C[Schema validation]
    C --> D[Permission and policy gate]
    D --> E[Custom action]
    E --> F{dryRun?}
    F -->|Yes| G[Return plan, do not call write API]
    F -->|No| H[Checkpoint and idempotency key]
    H --> I[Deployment Request API]
    I --> J[Audit and result]
    G --> J
    J --> K[Task output and link to request]
~~~

Schema validation is an input checking layer. It does not replace authorization. The fact that someone can see a template or enter a component reference does not prove they are authorized to deploy that component to production.

## 4. Designing the Contract Before Writing Code

A maintainable action requires defining inputs, outputs, side effects, and potential errors upfront.

### 4.1. Input Contract

| Field | Type | Rules |
| --- | --- | --- |
| componentRef | string | Valid entity reference, length-bounded |
| version | string | Immutable version or release identifier per org convention |
| environment | enum | Only `development`, `staging`, `production` |
| changeTicket | string | Change request code matching organization-accepted format |
| dryRun | boolean | Defaults to `true`; creates no side effect when enabled |
| idempotencyKey | UUID | Stable across retries of the same intent |

Do not accept arbitrary inputs such as endpoint URLs, shell commands, service account names, or access tokens. Those values increase the risk of SSRF, command injection, or privilege escalation.

### 4.2. Output Contract

| Field | Meaning |
| --- | --- |
| requestId | Deployment request ID returned by the internal system |
| status | `planned`, `created`, or `existing` |
| requestUrl | Link to the request if provided by the system |
| dryRun | Indicates whether the action simulated or sent a real request |

Outputs should contain identifiers and status sufficient for the user to continue their workflow. Never return access tokens, response bodies containing sensitive data, or unnecessary internal details.

### 4.3. Side-Effect Contract

Before coding, explicitly document:

1. Which action is permitted to mutate external systems?
2. Which preconditions must hold before mutation?
3. Who is responsible for verifying permissions?
4. Will re-running the same input create duplicate records?
5. What happens when a request times out after the server already wrote successfully?
6. Can the created impact be canceled or compensated?
7. What information must be written to the audit log?

For the deployment request creation action, the only side effect is creating the request. Actual approval and deployment belong to separate systems and processes.

## 5. Creating the Custom Action in TypeScript

The example below uses the `createTemplateAction` API from `@backstage/plugin-scaffolder-node`. Schema syntax may vary across Backstage generations; verify against the package version installed in your workspace before applying.

### 5.1. Defining the Interface for the External System

Isolate the API client from the action so tests do not need to call a real system:

~~~typescript
export type DeploymentEnvironment =
  | 'development'
  | 'staging'
  | 'production';

export type CreateRequestResult = {
  id: string;
  status: 'created' | 'existing';
  url?: string;
};

export type CreateDeploymentRequestInput = {
  componentRef: string;
  version: string;
  environment: DeploymentEnvironment;
  changeTicket: string;
  idempotencyKey: string;
};

export interface DeploymentRequestClient {
  create(
    input: CreateDeploymentRequestInput,
  ): Promise<CreateRequestResult>;
}
~~~

The interface describes only the contract. A real implementation can use an HTTP client, service discovery, or an internal SDK. Credentials are configured on the backend and granted under least privilege.

### 5.2. Writing the Action Factory

Create `src/actions/createDeploymentRequest.ts`:

~~~typescript
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import {
  DeploymentRequestClient,
  DeploymentEnvironment,
} from './types';

type Options = {
  client: DeploymentRequestClient;
};

const allowedEnvironments: DeploymentEnvironment[] = [
  'development',
  'staging',
  'production',
];

export const createDeploymentRequestAction = ({ client }: Options) =>
  createTemplateAction({
    id: 'deployment:create-request',
    description:
      'Creates a deployment request after validating inputs and environment policies.',
    schema: {
      input: {
        componentRef: z =>
          z.string().trim().min(1).max(255)
            .describe('Component entity reference in Software Catalog'),
        version: z =>
          z.string().trim().min(1).max(128)
            .regex(/^[A-Za-z0-9][A-Za-z0-9._+-]*$/)
            .describe('Immutable version or release identifier'),
        environment: z =>
          z.enum(['development', 'staging', 'production'])
            .describe('Target environment'),
        changeTicket: z =>
          z.string().trim().regex(/^CHG-[0-9]{4,}$/)
            .describe('Recorded change ticket code'),
        dryRun: z =>
          z.boolean().default(true)
            .describe('Simulate only, do not create a deployment request'),
        idempotencyKey: z =>
          z.string().uuid()
            .describe('Stable UUID for the same request intent'),
      },
      output: {
        requestId: z => z.string(),
        status: z => z.enum(['planned', 'created', 'existing']),
        requestUrl: z => z.string().url().optional(),
        dryRun: z => z.boolean(),
      },
    },
    async handler(ctx) {
      const input = ctx.input;

      // Business guard: do not rely on input to prove authorization.
      if (!allowedEnvironments.includes(input.environment)) {
        throw new Error('Unsupported environment.');
      }

      if (input.dryRun) {
        ctx.logger.info(
          'Dry-run deployment request',
          {
            componentRef: input.componentRef,
            version: input.version,
            environment: input.environment,
            changeTicket: input.changeTicket,
          },
        );
        ctx.output('requestId', 'DRY-RUN');
        ctx.output('status', 'planned');
        ctx.output('dryRun', true);
        return;
      }

      // Checkpoint reduces duplicate side effects during task recovery.
      // The target API must still enforce idempotency using idempotencyKey.
      const result = await ctx.checkpoint({
        key: `deployment-request-${input.idempotencyKey}`,
        fn: async () =>
          client.create({
            componentRef: input.componentRef,
            version: input.version,
            environment: input.environment,
            changeTicket: input.changeTicket,
            idempotencyKey: input.idempotencyKey,
          }),
      });

      ctx.output('requestId', result.id);
      ctx.output('status', result.status);
      ctx.output('dryRun', false);
      if (result.url) {
        ctx.output('requestUrl', result.url);
      }
    },
  });
~~~

In the code above, the schema is the first validation layer. `allowedEnvironments` is an additional guard to clarify the action's intent; this list is not an authorization policy. The target API must still verify the requester, component ownership, change ticket, and environment deployment permissions.

If the installed `@backstage/plugin-scaffolder-node` version does not yet support `ctx.checkpoint`, do not simply skip deduplication. Use durable idempotency on the target API and implement resume/retry according to your version's capabilities. Do not copy the checkpoint example into a version lacking that API.

### 5.3. Why Use a Factory and Dependency Injection?

The action factory receives `DeploymentRequestClient` externally instead of initializing a global HTTP client internally. This enables:

- Unit tests passing a fake client to verify requests.
- The backend module configuring base URLs and credentials per environment.
- Swapping implementations without changing the action contract.
- Confining where credentials and connection configs are held.
- Avoiding network calls at module import or test initialization time.

## 6. Controlling Side Effects

A custom action can create resources or mutate external state. Multiple layers of control are required rather than relying solely on a confirmation prompt in a template.

### 6.1. Dry-Run Must Truly Avoid Writes

Dry-run should:

- Validate schemas and business rules.
- Display the planned component, version, environment, and change ticket.
- Check read permissions or preconditions if the API supports a read-only mode.
- Return an output with status `planned`.
- Never call creation endpoints, create branches, issue credentials, or send misleading notifications.

In the example, the dry-run branch returns before calling `client.create`. This condition is testable by asserting that the fake client was never invoked.

### 6.2. Authorization Does Not Live in Input

Do not add fields like `isAdmin`, `approved`, `owner`, or `allowProduction` and trust user-supplied values. Those fields can be modified in the template or task input.

Separation of responsibilities:

- Backstage permission policy controls who can create tasks/templates or run actions within the appropriate scope.
- The target API verifies the service identity or delegated identity, component permissions, and environment permissions.
- The change management system verifies the ticket, approvals, and deployment window.
- Catalog ownership is metadata supporting policies; `spec.owner` by itself does not replace ACLs.

If the target API only sees the backend service account, it must apply policy to that service account and verify trusted approval evidence passed through an authenticated channel. Never accept a self-declared user identity from a template.

### 6.3. Allowlists and Scope Limits

- Environment is an enum; do not accept arbitrary URLs or cluster names.
- Component reference must be looked up and verified to exist.
- Only allow component kinds or systems within the action's scope.
- Version must match the organization's format and release rules.
- Change ticket must be verified with the change management system.
- Timeouts, payload sizes, and retry counts must be bounded.

### 6.4. Secrets and Credentials

- Do not place tokens in Software Template YAML or form inputs.
- Do not write Authorization headers, secrets, or credentials to logs.
- Store credentials using an appropriate backend configuration/secret provider.
- Use least-privilege service identities with rotation and auditing.
- Separate credentials across `development`, `staging`, and `production` where needed.
- Do not return raw error bodies from external systems if they may contain secrets or internal details.

### 6.5. Side Effects Must Be Audited

A minimal audit record should contain:

| Field | Purpose |
| --- | --- |
| taskId | Trace the Scaffolder task |
| actionId | Identify the executed action |
| componentRef | Target component |
| version | Requested release |
| environment | Target environment |
| changeTicket | Approval reference |
| idempotencyKey | Cross-check retries/duplicates |
| requestId | ID in the target system |
| result | `planned`, `created`, `existing`, or `failed` |
| timestamp | Timestamp in UTC |

Log only necessary metadata. Avoid logging sensitive request contents or full API responses.

## 7. Idempotency, Retries, and Checkpoints

Retries are normal in distributed systems. A client may time out after the server creates a request but before the response reaches Backstage. If the action reruns and creates a new request, one user intent produces two side effects.

### 7.1. Idempotency Key

The target API should accept an idempotency key and store the result keyed by it:

~~~http
POST /deployment-requests
Idempotency-Key: 8d3e5c6a-0d55-4f6a-9e6a-3e4a1d5c7b90
Content-Type: application/json
~~~

Desired contract:

1. First time the key is received: create the request and persist the result tied to the key.
2. Same key and same payload: return the already created request without creating a new record.
3. Same key but different payload: return a conflict error.
4. The key has a retention period long enough for retries and task recovery.
5. The idempotency store is updated atomically with the side effect or has a reconciliation mechanism.

Do not generate a new UUID on every retry. The key must represent a specific business intent and remain stable throughout execution/recovery.

### 7.2. Checkpoints Do Not Guarantee Exactly-Once

Scaffolder checkpoints can help avoid re-running an already completed handler block during task recovery, depending on version and implementation. However, a failure window still exists: the target system committed the side effect, but the backend stopped before persisting the checkpoint. Therefore:

- Checkpoints help coordinate task recovery.
- Idempotency keys at the target API protect side effects.
- Reconciliation helps locate an already created request when a response is lost.

Do not claim exactly-once semantics merely because a checkpoint is used.

### 7.3. Bounded Retries

Retries are only suitable for transient errors such as network resets, 429, or 503 per API policy. Do not retry indefinitely on 400, 401, 403, or conflict errors. Use exponential backoff with jitter, respect `Retry-After`, and honor the task deadline.

## 8. Testing the Custom Action

Tests must verify both expected outcomes and that the action **does not** execute side effects when conditions are not met.

### 8.1. Preparing a Fake Client

Example using Jest and mock action context from test utilities compatible with the Backstage version in your workspace:

~~~typescript
import { createMockActionContext } from
  '@backstage/plugin-scaffolder-node-test-utils';
import { createDeploymentRequestAction } from './createDeploymentRequest';
import { DeploymentRequestClient } from './types';

const validInput = {
  componentRef: 'component:default/payments-api',
  version: '2.4.1',
  environment: 'staging' as const,
  changeTicket: 'CHG-10452',
  dryRun: false,
  idempotencyKey: '8d3e5c6a-0d55-4f6a-9e6a-3e4a1d5c7b90',
};

describe('deployment:create-request', () => {
  let client: jest.Mocked<DeploymentRequestClient>;

  beforeEach(() => {
    client = {
      create: jest.fn().mockResolvedValue({
        id: 'DEP-2048',
        status: 'created',
        url: 'https://deploy.example.test/requests/DEP-2048',
      }),
    };
  });

  it('creates a request and emits a safe output', async () => {
    const action = createDeploymentRequestAction({ client });
    const ctx = createMockActionContext({ input: validInput });

    await action.handler(ctx);

    expect(client.create).toHaveBeenCalledTimes(1);
    expect(client.create).toHaveBeenCalledWith({
      componentRef: validInput.componentRef,
      version: validInput.version,
      environment: 'staging',
      changeTicket: validInput.changeTicket,
      idempotencyKey: validInput.idempotencyKey,
    });
    expect(ctx.output).toHaveBeenCalledWith('requestId', 'DEP-2048');
    expect(ctx.output).toHaveBeenCalledWith('status', 'created');
    expect(ctx.output).toHaveBeenCalledWith('dryRun', false);
  });

  it('does not call the external client in dry-run mode', async () => {
    const action = createDeploymentRequestAction({ client });
    const ctx = createMockActionContext({
      input: { ...validInput, dryRun: true },
    });

    await action.handler(ctx);

    expect(client.create).not.toHaveBeenCalled();
    expect(ctx.output).toHaveBeenCalledWith('requestId', 'DRY-RUN');
    expect(ctx.output).toHaveBeenCalledWith('status', 'planned');
    expect(ctx.output).toHaveBeenCalledWith('dryRun', true);
  });

  it('does not expose a raw credential in output', async () => {
    const action = createDeploymentRequestAction({ client });
    const ctx = createMockActionContext({ input: validInput });

    await action.handler(ctx);

    const outputValues = (ctx.output as jest.Mock).mock.calls;
    expect(JSON.stringify(outputValues)).not.toContain('Bearer ');
  });
});
~~~

Helper names and mock types may change across package versions. Keep Backstage dependencies on the same release line and verify test utility APIs in your actual project.

### 8.2. Adding Tests for Error Scenarios

| Case | How to Simulate | Expected Outcome |
| --- | --- | --- |
| Missing `componentRef` | Omit required field | Schema rejects before handler |
| Invalid version format | Send disallowed characters | Validation fails, client not called |
| Environment not in enum | Send another value | Validation fails |
| Invalid change ticket | Send code not matching pattern | Validation fails |
| Dry-run | `dryRun = true` | Write API not called |
| API returns 403 | Fake client rejects Forbidden | Task fails with safe message, no retry |
| API returns 429 | Fake client returns rate limit | Bounded retry respecting `Retry-After` |
| API times out after commit | Fake client times out, next run uses same key | API returns same request, no duplicate created |
| Same key different payload | Reuse key with different version | API returns conflict |
| API returns 500 | Fake client returns transient error | Retry with backoff or fail per policy |
| Invalid output URL | Fake response violates schema | Unsafe URL not emitted to output |

### 8.3. Permission Tests at the Integration Layer

Unit tests of the action are not enough to prove the permission policy works. Integration tests are needed to verify:

- Unauthorized users cannot launch production templates/actions.
- The service API rejects components the caller/service identity is not permitted to manage.
- Unapproved tickets cannot create production requests.
- Template inputs cannot escalate privileges via `owner` or `approved` fields.
- Denied requests leave no side effects.
- Audit records store a trustworthy actor/identity per the system's authentication mechanism.

## 9. Registering the Action in the Scaffolder Backend

With the new Backstage backend system, custom actions are typically added via a backend module and the Scaffolder extension point. Illustrative example:

~~~typescript
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import {
  scaffolderActionsExtensionPoint,
} from '@backstage/plugin-scaffolder-node/alpha';
import { createDeploymentRequestAction } from './actions/createDeploymentRequest';
import { createDeploymentRequestClient } from './services/deploymentRequestClient';

export const scaffolderDeploymentModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'deployment-request',
  register(env) {
    env.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
        config: coreServices.rootConfig,
      },
      async init({ scaffolder, config }) {
        const client = createDeploymentRequestClient({
          baseUrl: config.getString('deploymentApi.baseUrl'),
          // Credentials come from backend credential provider/secret store.
          // Do not read tokens from template input.
        });

        scaffolder.addActions(
          createDeploymentRequestAction({ client }),
        );
      },
    });
  },
});
~~~

Register the module in the backend entry point:

~~~typescript
backend.add(import('./modules/scaffolder/deployment'));
~~~

Import paths and extension points may vary across Backstage versions. If the project uses the legacy backend system, action registration may live in the Scaffolder backend router setup. Do not mix the two registration models in the same module.

After registering, start the backend and check startup logs. If an action ID collides with another action or the module is not loaded, templates will fail to resolve the action.

## 10. Calling the Action from a Software Template

Example template excerpt:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: request-deployment
  title: Request service deployment
  description: Create a deployment request via the Platform API
spec:
  owner: group:default/platform-engineering
  type: service
  parameters:
    - title: Release details
      required:
        - componentRef
        - version
        - environment
        - changeTicket
        - idempotencyKey
      properties:
        componentRef:
          title: Component
          type: string
        version:
          title: Version
          type: string
        environment:
          title: Environment
          type: string
          enum:
            - development
            - staging
            - production
        changeTicket:
          title: Change ticket
          type: string
        idempotencyKey:
          title: Idempotency key
          type: string
          format: uuid
          description: New UUID for a new request; keep unchanged when retrying the same request
        dryRun:
          title: Dry run
          type: boolean
          default: true
  steps:
    - id: create-request
      name: Create deployment request
      action: deployment:create-request
      input:
        componentRef: ${{ parameters.componentRef }}
        version: ${{ parameters.version }}
        environment: ${{ parameters.environment }}
        changeTicket: ${{ parameters.changeTicket }}
        dryRun: ${{ parameters.dryRun }}
        idempotencyKey: ${{ parameters.idempotencyKey }}
  output:
    text:
      - title: Deployment request
        content: 'Request: ${{ steps["create-request"].output.requestId }}'
~~~

The template above requires one UUID per new deployment intent. The initiator generates the key once; if the task requires retry or recovery, keep the same key and payload. Never generate a new key merely because the previous request timed out, otherwise the target API cannot recognize it as the same intent.

For production, separate workflows with explicit approval gates or policy enforcement. Hiding the production option from the form is not a security mechanism.

## 11. Error Handling and Operational Observability

The action should categorize errors so users know whether to fix input, request permissions, or retry later:

| Error | Handling |
| --- | --- |
| Validation error | Return field-specific message, do not call API |
| 401/403 | Stop, report permission or credential issue; do not blindly retry |
| 404 component | Verify entity reference and Catalog |
| 409 idempotency conflict | Stop and request investigation of key/payload |
| 429 rate limit | Bounded retry respecting `Retry-After` |
| 5xx/network timeout | Retry with backoff if the operation is idempotent |
| Approval pending | Return pending status; do not pretend request deployed |
| Output parsing error | Do not publish unverified links or IDs |

Structured logs should include task ID, action ID, component reference, environment, idempotency key (or permitted fingerprint), request ID, and duration. Avoid logging secrets, tokens, sensitive request bodies, or unnecessary user data.

Operational metrics to track:

- Action execution count by outcome.
- Ratio of dry-run vs. real requests.
- Validation/authorization failure rate.
- Retry, timeout, 429, and 5xx rates.
- Internal API call latency.
- Duplicate count detected by the API.
- Requests awaiting approval and wait duration.

## 12. Hands-on Workflow in a Local Environment

### Step 1 — Check Versions and Project Structure

In the provided Backstage workspace:

1. Confirm the Backstage and Scaffolder package versions.
2. Identify whether it uses the new or legacy backend system.
3. Check how the project registers actions/modules.
4. Check the test runner and compatible test utilities package.
5. Create a branch or test workspace per team workflow.

Do not upgrade all of Backstage just to follow an example. Adapt the code to the APIs of the version in use.

### Step 2 — Build the Contract and Client Interface

1. Finalize the input/output schema.
2. Finalize the environment allowlist and change ticket format.
3. Define `DeploymentRequestClient`.
4. Define idempotency behavior and conflict errors on the target API.
5. Finalize audit metadata and permitted outputs.

### Step 3 — Write the Action

1. Use `createTemplateAction` with a unique ID.
2. Validate inputs via schema.
3. Implement business guards.
4. Return early on dry-run.
5. For real side effects, use checkpoints if supported by the version and send the idempotency key to the API.
6. Log minimal metadata.
7. Output only verified request ID, status, and links.

### Step 4 — Write Tests

1. Test valid/invalid schemas.
2. Test dry-run does not call the client.
3. Test successful request creation.
4. Test 403/404/409/429/5xx/timeouts.
5. Test retries with the same idempotency key do not create duplicates.
6. Test outputs contain no secrets.
7. Test permission policies at the integration layer.

### Step 5 — Register and Test in Scaffolder

1. Register the action in the backend module.
2. Start the backend in local development.
3. Create a lab template calling the action.
4. Run the task with dry-run first.
5. Inspect logs, outputs, and confirm no request was created at the target API.
6. Use a fake API or sandbox API to test request-creation mode.

### Step 6 — Test Recovery and Clean Up the Lab

1. Simulate a backend restart while a task is running.
2. Re-run with the same idempotency key.
3. Verify the API only has one request.
4. Verify checkpoint/task recovery according to the version in use.
5. Revoke sandbox credentials if provisioned separately.
6. Remove test templates and lab data per process.

## 13. Scenario Exercises

### Scenario A — Timeout After the API Created the Request

The internal API created request `DEP-2048`, but the response was lost due to a network timeout. The Scaffolder task retries.

**Question:** How do you avoid creating `DEP-2049` for the same intent? What information must the system store and check?

**Hint:** Resend the same idempotency key; the API returns `DEP-2048` if the payload matches. Same key with a different payload must conflict. Checkpoints assist task recovery, but do not replace API-level idempotency.

### Scenario B — User Edits Input to Production

The template originally targeted `staging`. A user changes the request to `production` and injects an `approved: true` field.

**Question:** Which layers must reject or require approval? Why can the `approved` field not be trusted?

**Hint:** Permission policy, API authorization, and change management must verify trustworthy permissions/approvals. User-controlled input is not proof of approval.

### Scenario C — Dry-Run Still Produces Side Effects

The action writes an audit record and sends a notification even when `dryRun` is enabled.

**Question:** Which effects are acceptable during dry-run? How do you test to ensure no write API is called?

**Hint:** Internal diagnostic logging per policy is acceptable, but do not create deployment requests or notifications interpreted as real requests. Verify with the fake client that `create` was never called.

### Scenario D — Two Tasks Share One Idempotency Key

Two tasks with identical payloads run concurrently using the same key.

**Question:** How must the API handle the race condition? What if the payloads differ?

**Hint:** The API needs a unique constraint or atomic operation on the key. Identical payloads return the same result; differing payloads return a conflict. Never rely solely on the in-memory cache of a single backend process.

## 14. Completion Criteria

The hands-on exercise passes when learners demonstrate:

- The action has a clear ID, description, input/output schema, and contract.
- Validation rejects bad data before calling external systems.
- Dry-run creates no side effects.
- Credentials never appear in template inputs, outputs, or logs.
- Permissions are verified at the permission layer and the target API.
- Retries create no duplicates thanks to a durable idempotency key.
- Checkpoints are used according to Backstage version capabilities and not confused with exactly-once guarantees.
- Unit tests cover success, dry-run, and failure modes; integration tests cover permissions.
- The action is registered in the right backend module and templates can invoke it.
- Outputs provide useful request ID/status without leaking sensitive data.

## 15. Checklist Before Promoting the Custom Action to Use

### Contract and Code

- [ ] Action ID is unique, namespaced, and clearly described.
- [ ] Input/output schema has types, constraints, and descriptions.
- [ ] Component reference and environment are validated.
- [ ] Business logic is decoupled from the HTTP client.
- [ ] No arbitrary shell execution or URLs from inputs.

### Side Effects and Security

- [ ] Dry-run is enabled by default and does not call write APIs.
- [ ] Authorization does not rely on user-declared fields.
- [ ] Target API checks permissions, ownership, and approvals.
- [ ] Credentials reside in the backend secret provider with least privilege.
- [ ] Idempotency key, conflict handling, and bounded retries are implemented.
- [ ] Checkpoints are used only when supported by the version; no exactly-once assumptions.
- [ ] Audit logs record task ID, action ID, component, environment, and request ID.

### Testing and Operations

- [ ] Unit tests cover success, dry-run, validation, and error cases.
- [ ] Retry/timeout and duplicate cases are tested.
- [ ] Integration tests cover permissions/approvals.
- [ ] Metrics track duration, errors, retries, and duplicates.
- [ ] Backend module registers the action successfully.
- [ ] Lab template invokes the action with correct outputs.
- [ ] A runbook exists to halt, retry, reconcile, and handle created requests.

A good custom action does more than automate a single step. It must have a clear contract, enforce who can do what, handle retries safely, and prove which side effects occurred. When these properties are designed in from the start, Software Templates can scale self-service while preserving Platform Engineering's control and auditability.
