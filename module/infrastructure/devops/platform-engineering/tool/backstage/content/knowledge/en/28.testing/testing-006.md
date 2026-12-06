# Testing Custom Actions with Controlled Workspaces and External APIs

## Learning Objectives

After completing this lesson in the **Testing** chapter of **DEVOPS_BACKSTAGE**, you will be able to:

1. Distinguish handler unit tests, API client tests, Scaffolder backend integration tests, and template dry-run tests.
2. Create an isolated workspace using `createMockDirectory` and pass `workspacePath` to `createMockActionContext`.
3. Invoke a custom action handler with a context having controlled `input`, `logger`, `output`, `signal`, and workspace.
4. Verify files are created in the right location with the right content and nothing is written outside the workspace.
5. Mock external APIs via dependency injection to test success, HTTP errors, malformed responses, and cancellation without hitting real networks.
6. Test input schemas, outputs, business errors, dry runs, and API rejection behavior.
7. Separate action unit tests from HTTP adapter tests and backend module integration tests.
8. Verify that custom actions are registered in the Scaffolder backend and can be invoked by templates.
9. Protect credentials, endpoints, workspaces, and sensitive data in both tests and production.
10. Build a repeatable test suite for custom actions powering Software Templates in DEVOPS_BACKSTAGE.

## 1. Why Do Custom Actions Need Mocked Workspaces and APIs?

Software Templates help developers create repositories, configure services, and provision resources through standardized workflows. When actions are extended, a handler may simultaneously:

- Read template files from the workspace.
- Generate manifests, configs, or reports.
- Call internal APIs to check policies or create resources.
- Write results into the workspace.
- Return outputs for subsequent steps to consume.

A unit test that calls live APIs or writes files into a developer's working directory is hard to repeat and can cause side effects. For instance:

- A test accidentally creates a project in a live system.
- A test depends on an unexpired token.
- Staging API rate limits cause intermittent failures.
- Leftover workspace files make outcomes non-deterministic.
- One test overwrites files created by another test.
- API timeouts slow down the entire test suite.

Therefore, isolate two primary boundaries:

1. **Workspace:** use a test-managed temporary directory and assert file creation via its contents.
2. **External APIs:** inject a mockable client and control responses and errors per test.

In this lesson's example, DEVOPS_BACKSTAGE has a custom action named `acme:service:checkPolicy`. The action checks a service against an internal Policy API, then writes the approved result to the workspace. Unit tests will not connect to the live Policy API.

## 2. Testing Layers of a Custom Action

A custom action has multiple components to verify. Do not lump everything into a single test hitting a production backend.

~~~mermaid
flowchart TD
    INPUT["Template input"] --> SCHEMA["Input schema"]
    SCHEMA --> HANDLER["Custom action handler"]
    HANDLER --> WS["Workspace filesystem"]
    HANDLER --> CLIENT["Policy API client"]
    CLIENT --> HTTP["HTTP adapter"]
    HTTP --> EXT["External Policy API"]
    HANDLER --> OUTPUT["ctx.output"]
    MOD["Backend module registration"] --> REG["Scaffolder action registry"]
    REG --> HANDLER
~~~

| Layer | Goal | Suitable Tools |
| --- | --- | --- |
| Input/schema | Verify types, required fields, and constraints | Zod schema, schema tests, or task-level integration |
| Action handler | Verify business logic, files, outputs, and errors | `createMockActionContext` |
| Workspace | Verify files are created/deleted within bounds | `createMockDirectory` |
| API client | Verify requests, headers, responses, and HTTP errors | Jest mock for `fetch` |
| Backend module | Verify action registration and backend startup | `startTestBackend` or backend tests |
| Template | Verify wiring, expressions, and dry-run | Template Editor, Scaffolder dry-run |
| Production flow | Verify permissions, credentials, and real systems | Controlled staging integration tests |

### 2.1. Handler Unit Tests

Invoke `action.handler` directly with a mock context. These tests run fast and cover most business logic.

### 2.2. API Adapter Tests

Verify how the client constructs HTTP requests and parses responses without booting all of Scaffolder.

### 2.3. Backend Module Integration Tests

Confirm the module loads alongside the Scaffolder backend and registers the action. Handler unit tests do not prove the module is wired into the backend.

### 2.4. Dry-Run Tests

Verify the action can simulate results without creating real resources or calling APIs with side effects.

### 2.5. Staging Tests

Only execute side-effecting operations in a test environment with scoped credentials and test data. These are not part of default unit test runs.

## 3. Example Structure

Suppose the DEVOPS_BACKSTAGE custom action module has this layout:

~~~text
plugins/
  scaffolder-backend-module-acme-policy/
    src/
      actions/
        servicePolicy.ts
        servicePolicy.test.ts
      services/
        policyClient.ts
        policyClient.test.ts
      module.ts
      index.ts
~~~

Each file has a focused responsibility:

- `servicePolicy.ts` defines the action, validates input, calls the client, and writes files.
- `policyClient.ts` encapsulates HTTP requests to the Policy API.
- `servicePolicy.test.ts` tests the handler with a mock workspace and mock API client.
- `policyClient.test.ts` tests the HTTP adapter with a `fetch` mock.
- `module.ts` registers the action with the Scaffolder backend.
- `index.ts` exports the backend module.

You can scaffold the package using the Backstage CLI:

~~~bash
yarn backstage-cli new
~~~

Select `scaffolder-backend-module` and name the module. The CLI generates boilerplate to register a custom action. Keep the necessary scaffolded files and add the action/client following workspace conventions.

## 4. Designing Testable Custom Actions

A testable action receives dependencies via a constructor/factory instead of instantiating clients inside the handler.

Example:

~~~ts
export interface PolicyClient {
  checkService(input: {
    serviceName: string;
    environment: 'development' | 'staging' | 'production';
    signal?: AbortSignal;
  }): Promise<PolicyDecision>;
}

export type PolicyDecision = {
  approved: boolean;
  policyId: string;
  reason?: string;
};

export const createServicePolicyAction = (options: {
  policyClient: PolicyClient;
}) => {
  // Return createTemplateAction(...)
};
~~~

The key point is that the action depends on the `PolicyClient` interface. In production, the module injects the real HTTP client. In tests, the test injects an object with Jest mock methods.

Never instantiate HTTP clients or call `fetch` directly inside a handler if doing so prevents tests from swapping the dependency.

### 4.1. Action ID and Schema

Backstage recommends namespaced action IDs formatted as `provider:entity:verb`. Prefer camelCase in action names to avoid issues when template expressions reference step outputs.

Example action ID:

~~~text
acme:service:checkPolicy
~~~

Action inputs:

| Field | Type | Rule |
| --- | --- | --- |
| `serviceName` | `string` | Lowercase letters, digits, and hyphens only; non-empty |
| `environment` | `enum` | `development`, `staging`, or `production` |

Outputs:

| Field | Type | Meaning |
| --- | --- | --- |
| `reportPath` | `string` | Relative path to the report in the workspace |
| `policyId` | `string` | Check result ID from the Policy API |

### 4.2. Keep Endpoints and Tokens Out of Template Inputs

Templates should supply only `serviceName` and `environment`. Never let users supply arbitrary API base URLs or bearer tokens.

If templates accept arbitrary endpoints, the action can become an SSRF proxy allowing the backend to reach localhost, metadata services, or internal hosts. Endpoints must come from operator-controlled backend configuration.

Tokens must likewise be read from backend secrets/environment config. Never place tokens into template parameters, outputs, logs, or workspace files.

## 5. Injectable Policy API Client

Separate the HTTP adapter from the action. Example `policyClient.ts`:

~~~ts
import { z } from 'zod/v3';

const policyDecisionSchema = z.object({
  approved: z.boolean(),
  policyId: z.string().min(1),
  reason: z.string().optional(),
});

export type PolicyDecision = z.infer<typeof policyDecisionSchema>;

export interface PolicyClient {
  checkService(input: {
    serviceName: string;
    environment: 'development' | 'staging' | 'production';
    signal?: AbortSignal;
  }): Promise<PolicyDecision>;
}

export function createPolicyClient(options: {
  baseUrl: string;
  token: string;
  fetchApi?: typeof fetch;
}): PolicyClient {
  const fetchApi = options.fetchApi ?? fetch;
  const endpoint = new URL('/v1/service-policy/check', options.baseUrl);

  return {
    async checkService({ serviceName, environment, signal }) {
      const response = await fetchApi(endpoint, {
        method: 'POST',
        headers: {
          'content-type': 'application/json',
          authorization: 'Bearer ' + options.token,
        },
        body: JSON.stringify({ serviceName, environment }),
        signal,
      });

      if (!response.ok) {
        throw new Error('Policy API returned HTTP ' + response.status);
      }

      const payload: unknown = await response.json();
      return policyDecisionSchema.parse(payload);
    },
  };
}
~~~

The client accepts `fetchApi` as an optional dependency. Production uses the default `fetch`; tests pass a mock `fetch` to control responses.

### 5.1. Why Validate Responses?

Never assume an API always returns the expected shape. Endpoints may change, proxies may return HTML error pages, or services may emit invalid JSON.

The Zod schema verifies:

- `approved` is a boolean.
- `policyId` is a non-empty string.
- `reason` is an optional string.

If the response violates the contract, the client throws an error and the action does not write a success report.

### 5.2. Forwarding `AbortSignal`

The action context provides `signal`. The client forwards that signal to `fetch` so requests can be cancelled if a Scaffolder task is cancelled or needs to stop.

Configure HTTP request timeouts according to client/organization policy. `AbortSignal` propagates cancellation; it does not replace timeouts and resource limits across other dependencies.

## 6. Writing the Custom Action

Example `servicePolicy.ts`:

~~~ts
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import fs from 'fs-extra';
import { type z } from 'zod/v3';
import type { PolicyClient } from '../services/policyClient';

const reportPath = 'reports/service-policy.json';
const serviceNamePattern = /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/;

export const isValidServiceName = (value: string): boolean =>
  serviceNamePattern.test(value);

export const createServicePolicyAction = (options: {
  policyClient: PolicyClient;
}) =>
  createTemplateAction({
    id: 'acme:service:checkPolicy',
    description: 'Checks a service against the internal policy API.',
    supportsDryRun: true,
    schema: {
      input: {
        serviceName: (z) =>
          z
            .string()
            .min(1)
            .max(63)
            .regex(serviceNamePattern, 'Use a lowercase service slug'),
        environment: (z) =>
          z.enum(['development', 'staging', 'production']),
      },
      output: {
        reportPath: (z) => z.string(),
        policyId: (z) => z.string(),
      },
    },
    async handler(ctx) {
      const { serviceName, environment } = ctx.input;

      // Defense in depth for direct handler calls and future refactors.
      if (!isValidServiceName(serviceName)) {
        throw new Error('Invalid service name');
      }

      if (ctx.isDryRun) {
        ctx.logger.info('Dry run: no API request or workspace write performed');
        ctx.output('reportPath', reportPath);
        ctx.output('policyId', 'dry-run');
        return;
      }

      const decision = await options.policyClient.checkService({
        serviceName,
        environment,
        signal: ctx.signal,
      });

      if (!decision.approved) {
        throw new Error(
          'Service policy rejected: ' + (decision.reason ?? 'No reason supplied'),
        );
      }

      const report = {
        serviceName,
        environment,
        approved: decision.approved,
        policyId: decision.policyId,
        checkedAt: new Date().toISOString(),
      };

      const targetPath = resolveSafeChildPath(ctx.workspacePath, reportPath);
      await fs.outputJson(targetPath, report, { spaces: 2 });

      ctx.output('reportPath', reportPath);
      ctx.output('policyId', decision.policyId);
    },
  });
~~~

### 6.1. Why Use `resolveSafeChildPath`?

The workspace is the working directory for a single template execution. When an action creates files, target paths must remain inside that workspace.

`resolveSafeChildPath` prevents path traversal when paths might contain segments like `../`. In this example, `reportPath` is an action-controlled constant. If the action is later extended to accept a template-supplied filename, always resolve from the workspace using this safe helper and add path-traversal tests.

Never use `path.join(workspacePath, input.filename)` and assume the output stays inside the workspace.

### 6.2. Why Does Dry-Run Skip the API Call?

Although this example uses a read-only Policy API, dry-run is designed to be fully deterministic: no network calls and no file writes. This lets users preview workflows independently of external system state.

If an action needs to fetch external data to build a preview, ensure the API is genuinely read-only, bounded, and produces no side effects. For resource-creating actions, dry-run must never create real resources.

## 7. Creating a Mock Workspace with `createMockDirectory`

Backstage provides `createMockDirectory` from `@backstage/backend-test-utils`. Mock directories are automatically cleaned up after the test suite.

~~~ts
import { createMockDirectory } from '@backstage/backend-test-utils';

describe('custom action', () => {
  const mockDir = createMockDirectory();
  const workspacePath = mockDir.resolve('workspace');

  beforeEach(() => {
    mockDir.setContent({
      [workspacePath]: {},
    });
  });
});
~~~

Useful APIs:

| API | Purpose |
| --- | --- |
| `createMockDirectory()` | Create a temporary directory auto-cleaned after the test suite |
| `resolve(...paths)` | Resolve a path inside the mock directory |
| `setContent(content)` | Reset the entire directory contents |
| `addContent(content)` | Add or overwrite a subset of contents |
| `content({ path })` | Read contents of the whole mock directory or a subdirectory |
| `clear()` | Delete contents while keeping the root directory |
| `remove()` | Delete the mock directory |

### 7.1. Never Share Workspaces Across Tests

Each test must start from a clean slate. If test A creates `reports/service-policy.json` and test B does not clear it, test B could falsely pass using leftover data.

Use `setContent` in `beforeEach`, or `clear` and re-initialize the workspace. Never use the live repository directory as a test workspace.

### 7.2. Reading Files After Running the Action

`MockDirectory.content` returns file contents mapped by directory structure:

~~~ts
const files = mockDir.content({ path: workspacePath });

expect(files).toMatchObject({
  reports: {
    'service-policy.json': expect.any(String),
  },
});
~~~

Then parse the JSON to assert its contents:

~~~ts
const workspace = mockDir.content({
  path: workspacePath,
}) as {
  reports: {
    'service-policy.json': string;
  };
};

const report = JSON.parse(workspace.reports['service-policy.json']);

expect(report).toMatchObject({
  serviceName: 'payments-api',
  environment: 'staging',
  approved: true,
  policyId: 'POL-42',
});
~~~

## 8. Creating a Mock Action Context

Action handlers receive a context provided by Scaffolder. Do not manually construct the entire object by hand because it contains many fields that can change across versions.

Use `createMockActionContext` from `@backstage/plugin-scaffolder-node-test-utils`:

~~~ts
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';

const context = createMockActionContext({
  input: {
    serviceName: 'payments-api',
    environment: 'staging',
  },
  workspacePath,
});
~~~

The mock context provides essential fields including:

- `input`.
- `workspacePath`.
- `logger`.
- Mock `output`.
- `signal` and supporting test context fields.

When constructing a context inside each test, pass `workspacePath` explicitly if using a test-specific directory.

### 8.1. Calling the Handler Directly

~~~ts
const action = createServicePolicyAction({ policyClient });

await action.handler(context);
~~~

This tests handler logic directly. It does not run the full Scaffolder task engine, verify permission policies, or confirm module registration. Those aspects require separate tests.

## 9. Unit Testing the Action Handler

Example `servicePolicy.test.ts`:

~~~ts
import { createMockDirectory } from '@backstage/backend-test-utils';
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';
import type { PolicyClient, PolicyDecision } from '../services/policyClient';
import { createServicePolicyAction } from './servicePolicy';

describe('acme:service:checkPolicy', () => {
  const mockDir = createMockDirectory();
  const workspacePath = mockDir.resolve('workspace');

  const checkService = jest.fn(
    async (
      _input: Parameters<PolicyClient['checkService']>[0],
    ): Promise<PolicyDecision> => ({
      approved: true,
      policyId: 'POL-42',
    }),
  );

  const policyClient: PolicyClient = { checkService };

  beforeEach(() => {
    mockDir.setContent({
      [workspacePath]: {},
    });

    checkService.mockReset();
    checkService.mockResolvedValue({
      approved: true,
      policyId: 'POL-42',
    });
  });

  it('calls the policy API and writes a report to the workspace', async () => {
    const action = createServicePolicyAction({ policyClient });
    const context = createMockActionContext({
      input: {
        serviceName: 'payments-api',
        environment: 'staging',
      },
      workspacePath,
    });

    await action.handler(context);

    expect(checkService).toHaveBeenCalledWith({
      serviceName: 'payments-api',
      environment: 'staging',
      signal: context.signal,
    });

    const files = mockDir.content({ path: workspacePath }) as {
      reports: {
        'service-policy.json': string;
      };
    };

    const report = JSON.parse(files.reports['service-policy.json']);

    expect(report).toMatchObject({
      serviceName: 'payments-api',
      environment: 'staging',
      approved: true,
      policyId: 'POL-42',
    });

    expect(context.output).toHaveBeenCalledWith(
      'reportPath',
      'reports/service-policy.json',
    );
    expect(context.output).toHaveBeenCalledWith('policyId', 'POL-42');
  });
});
~~~

This test verifies both boundaries:

- `PolicyClient` receives the exact `serviceName`, `environment`, and `signal`.
- The action creates the file inside the test-controlled workspace.
- Report contents match the API result.
- Outputs are emitted for subsequent steps.

### 9.1. Testing Policy Rejection by the API

~~~ts
it('fails when the policy API rejects the service', async () => {
  checkService.mockResolvedValueOnce({
    approved: false,
    policyId: 'POL-43',
    reason: 'Service has no owner',
  });

  const action = createServicePolicyAction({ policyClient });
  const context = createMockActionContext({
    input: {
      serviceName: 'payments-api',
      environment: 'production',
    },
    workspacePath,
  });

  await expect(action.handler(context)).rejects.toThrow(
    'Service policy rejected: Service has no owner',
  );

  expect(mockDir.content({ path: workspacePath })).toEqual({});
  expect(context.output).not.toHaveBeenCalled();
});
~~~

When the policy rejects, the action must neither generate an approved report nor emit success outputs.

### 9.2. Testing API Failures

~~~ts
it('does not write a report when the API fails', async () => {
  checkService.mockRejectedValueOnce(
    new Error('Policy API returned HTTP 503'),
  );

  const action = createServicePolicyAction({ policyClient });
  const context = createMockActionContext({
    input: {
      serviceName: 'payments-api',
      environment: 'staging',
    },
    workspacePath,
  });

  await expect(action.handler(context)).rejects.toThrow(
    'Policy API returned HTTP 503',
  );

  expect(mockDir.content({ path: workspacePath })).toEqual({});
});
~~~

Never default an API error into an approved outcome. If the external dependency fails to respond, the action must fail cleanly so the task is marked failed and operators can investigate.

### 9.3. Testing Dry-Run

~~~ts
it('does not call the API or write files during dry run', async () => {
  const action = createServicePolicyAction({ policyClient });
  const context = {
    ...createMockActionContext({
      input: {
        serviceName: 'payments-api',
        environment: 'staging',
      },
      workspacePath,
    }),
    isDryRun: true,
  };

  await action.handler(context);

  expect(checkService).not.toHaveBeenCalled();
  expect(mockDir.content({ path: workspacePath })).toEqual({});
  expect(context.output).toHaveBeenCalledWith('policyId', 'dry-run');
});
~~~

The action sets `supportsDryRun: true` and checks `ctx.isDryRun` before calling the API. Tests must confirm neither network dependencies nor the workspace are mutated.

### 9.4. Testing Invalid Input

The action schema is used by the Scaffolder task engine to validate inputs when executing a template. Calling the handler directly in unit tests bypasses full task-engine schema validation.

Therefore, verify validation in two ways:

1. Test pure validation rules such as `serviceNamePattern` in dedicated unit tests.
2. Run the template/action through Scaffolder integration or dry-run to confirm the input schema is enforced.

Example rule test:

~~~ts
import { isValidServiceName } from './servicePolicy';

describe('service name validation', () => {
  it.each([
    '',
    'Payments API',
    '../payments',
    'payments_api',
    'PAYMENTS',
  ])('rejects invalid service name: %s', serviceName => {
    expect(isValidServiceName(serviceName)).toBe(false);
  });

  it('accepts a lowercase slug', () => {
    expect(isValidServiceName('payments-api')).toBe(true);
  });
});
~~~

If a pattern is a private constant inside a module, export a pure validator or place validation in a separate file for testing. Avoid exporting internal implementation details solely for testing if behavior can be verified through public APIs.

## 10. Testing the HTTP Adapter with a `fetch` Mock

Handler unit tests only prove the action invokes `PolicyClient`. They do not verify `PolicyClient` constructs the right URL, method, headers, and body.

Write dedicated tests for `createPolicyClient`.

~~~ts
import { createPolicyClient } from './policyClient';

describe('createPolicyClient', () => {
  it('sends the expected request and parses the response', async () => {
    const fetchApi = jest.fn(
      async (
        _input: Parameters<typeof fetch>[0],
        _init?: Parameters<typeof fetch>[1],
      ) =>
        new Response(
          JSON.stringify({
            approved: true,
            policyId: 'POL-42',
          }),
          {
            status: 200,
            headers: { 'content-type': 'application/json' },
          },
        ),
    );

    const client = createPolicyClient({
      baseUrl: 'https://policy.example.internal',
      token: 'test-token',
      fetchApi,
    });

    const controller = new AbortController();

    const result = await client.checkService({
      serviceName: 'payments-api',
      environment: 'staging',
      signal: controller.signal,
    });

    expect(result).toEqual({
      approved: true,
      policyId: 'POL-42',
    });

    expect(fetchApi).toHaveBeenCalledWith(
      new URL(
        '/v1/service-policy/check',
        'https://policy.example.internal',
      ),
      expect.objectContaining({
        method: 'POST',
        headers: expect.objectContaining({
          authorization: 'Bearer test-token',
        }),
        body: JSON.stringify({
          serviceName: 'payments-api',
          environment: 'staging',
        }),
        signal: controller.signal,
      }),
    );
  });
});
~~~

No real HTTP requests are sent. The mock `fetch` returns a deterministic `Response` and lets us inspect request options.

### 10.1. Testing HTTP Errors

~~~ts
it('throws when the policy API returns 503', async () => {
  const fetchApi = jest.fn(
    async (
      _input: Parameters<typeof fetch>[0],
      _init?: Parameters<typeof fetch>[1],
    ) => new Response('unavailable', { status: 503 }),
  );

  const client = createPolicyClient({
    baseUrl: 'https://policy.example.internal',
    token: 'test-token',
    fetchApi,
  });

  await expect(
    client.checkService({
      serviceName: 'payments-api',
      environment: 'staging',
    }),
  ).rejects.toThrow('Policy API returned HTTP 503');
});
~~~

### 10.2. Testing Malformed Responses

~~~ts
it('rejects a response that does not match the policy schema', async () => {
  const fetchApi = jest.fn(
    async (
      _input: Parameters<typeof fetch>[0],
      _init?: Parameters<typeof fetch>[1],
    ) =>
      new Response(
        JSON.stringify({
          approved: 'yes',
          policyId: 42,
        }),
        {
          status: 200,
          headers: { 'content-type': 'application/json' },
        },
      ),
  );

  const client = createPolicyClient({
    baseUrl: 'https://policy.example.internal',
    token: 'test-token',
    fetchApi,
  });

  await expect(
    client.checkService({
      serviceName: 'payments-api',
      environment: 'staging',
    }),
  ).rejects.toThrow();
});
~~~

### 10.3. Testing Cancellation

API client tests must verify `AbortSignal` is forwarded to `fetch`. If a request is aborted, the action must not proceed to write a success report.

~~~ts
it('forwards an aborted signal to fetch', async () => {
  const controller = new AbortController();
  controller.abort();

  const fetchApi = jest.fn(
    async (
      _input: Parameters<typeof fetch>[0],
      init?: Parameters<typeof fetch>[1],
    ) => {
      if (init?.signal?.aborted) {
        throw new DOMException('The operation was aborted', 'AbortError');
      }

      return new Response(
        JSON.stringify({ approved: true, policyId: 'POL-42' }),
        { status: 200 },
      );
    },
  );

  const client = createPolicyClient({
    baseUrl: 'https://policy.example.internal',
    token: 'test-token',
    fetchApi,
  });

  await expect(
    client.checkService({
      serviceName: 'payments-api',
      environment: 'staging',
      signal: controller.signal,
    }),
  ).rejects.toMatchObject({ name: 'AbortError' });
});
~~~

In some runtimes or test environments, `DOMException` may be provided by Node Web APIs. If unavailable in your test environment, use an `Error` with `name = 'AbortError'` to simulate cancellation.

## 11. Mocking APIs via Dependency Injection vs. HTTP Interception

There are two distinct levels of testing:

| Approach | What It Tests | When to Use |
| --- | --- | --- |
| Inject `PolicyClient` mock | Action business logic, inputs, and outputs | Handler unit tests; fast with minimal dependencies |
| Inject `fetch` mock | URL, method, headers, body, response parser | HTTP adapter unit tests |
| MSW or HTTP interception | Request passes through the HTTP stack and is caught at the network boundary | Client integration tests with real in-process requests |
| Real staging API | Integration contracts and permissions on a live environment | Scoped staging tests, run intentionally |

You do not need MSW or Nock for every unit test. When an action already accepts `PolicyClient` via options, mocking the client suffices for action logic.

To verify URLs, headers, and serialization, inject a `fetch` mock into the HTTP adapter. To test behavior across the HTTP layer, use MSW or a local test server rather than calling production endpoints.

### 11.1. Rules When Using MSW

- Define handlers for exact hosts/paths and methods.
- Do not use overly broad wildcards that accidentally intercept unrelated requests.
- Configure the server to fail on unhandled requests.
- Reset handlers between tests.
- Never allow tests to fall back to the real network.
- Use fixtures without production data or secrets.

## 12. Verifying Workspace Safety

Workspaces may contain template sources and action-generated files. Tests should verify:

- Files are written to exact relative paths.
- Contents match the expected schema.
- No files are written into the repository or OS temp dirs unexpectedly.
- Files not owned by the action are not overwritten.
- Path traversal is blocked if filenames come from input.
- Temporary files are cleaned up or excluded from outputs when unnecessary.

### 12.1. Testing Path Traversal

If an action accepts an input filename, test values such as:

~~~text
../../outside.txt
../secrets/token.txt
/absolute/path.txt
nested/../../outside.txt
~~~

Expect the action to reject paths resolving outside the workspace. Use `resolveSafeChildPath` from `@backstage/backend-plugin-api` to resolve paths safely.

In the Policy action example, `reportPath` is an internal constant so template users cannot control the path. If extending the action to accept filenames, add validation and dedicated traversal tests before permitting it.

### 12.2. Never Use a Shared Temp Directory

Do not use a single fixed directory outside the test suite across all tests. Parallel tests can overwrite each other's files.

`createMockDirectory` creates an isolated directory and cleans it up after the suite. If tests need a temporary directory via the action context API, use `createTemporaryDirectory` supplied by the context.

## 13. Testing Actions with Side Effects and Task Recovery

The Policy API example is read-only and creates no external resources. However, many custom actions create:

- Cloud projects.
- Repositories.
- Webhooks.
- Databases.
- Deployments.
- Service accounts.

When a Scaffolder task recovers or retries, side effects can repeat. Actions require idempotency.

### 13.1. Using Checkpoints

The Scaffolder action context supports checkpoints to skip callbacks that already succeeded in an earlier run:

~~~ts
const result = await ctx.checkpoint?.({
  key: 'create.project.v1',
  fn: async () => {
    return await externalApi.createProject({
      name: ctx.input.projectName,
    });
  },
});
~~~

Checkpoint keys must be unique within the scope of a task. When changing the return structure or types, bump the key version.

Checkpoints help task recovery avoid re-invoking already-completed callbacks. They do not replace external API idempotency in every case—especially if a remote service processed the request yet the backend lost connectivity before persisting the checkpoint.

### 13.2. Using Idempotency Keys

If the external API supports it, send an idempotency key tied to the task/step. For example:

~~~ts
const idempotencyKey = ctx.task.id + ':' + ctx.step?.id;
~~~

The upstream API can use that key to recognize duplicate requests and return the original result rather than creating a second resource.

### 13.3. Testing Retries and Recovery

- If a callback succeeds on the first try, recovery does not create the resource a second time.
- If the API errors before creating the resource, retries can run again.
- If the API creates the resource yet the response is lost, the idempotency key prevents duplicates.
- Checkpoint keys remain stable across compatible versions.
- When changing checkpoint return shapes, version keys are updated.

Do not write tests that only check a callback was called once in a single process. Test behavior across task re-runs and recovery scenarios.

## 14. Testing Actions That Support Dry-Run

Dry-run lets the template editor simulate results without performing side effects. Custom actions must declare:

~~~ts
supportsDryRun: true,
~~~

Inside the handler:

~~~ts
if (ctx.isDryRun) {
  ctx.logger.info('Dry run complete');
  ctx.output('reportPath', 'reports/service-policy.json');
  return;
}
~~~

### 14.1. What Must Dry-Run Tests Verify?

- No side-effecting APIs are called.
- No repositories/projects/webhooks are created.
- No files are written outside permitted dry-run bounds.
- No secrets or credentials are emitted.
- Simulated outputs are sufficient for downstream steps to be validated.
- Logs clearly indicate a dry-run execution.

### 14.2. Dry-Run Does Not Replace Unit Tests

Dry-run executes a template through part of the Scaffolder task pipeline and is useful for checking wiring/expressions. It does not replace dedicated tests for API clients, HTTP errors, workspace paths, and business logic.

## 15. Testing Templates Using Custom Actions

Once the handler has unit tests, test a template invoking the action:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: service-policy-check
  title: Check service policy
  description: Validate a service before generating its report
spec:
  owner: group:default/platform-engineering
  type: service
  parameters:
    - title: Service information
      required:
        - serviceName
        - environment
      properties:
        serviceName:
          title: Service name
          type: string
          pattern: '^[a-z0-9][a-z0-9-]{0,61}[a-z0-9]$'
        environment:
          title: Environment
          type: string
          enum:
            - development
            - staging
            - production
  steps:
    - id: policyCheck
      name: Check service policy
      action: acme:service:checkPolicy
      input:
        serviceName: ${{ parameters.serviceName }}
        environment: ${{ parameters.environment }}
  output:
    text:
      - title: Policy report
        content: Report written to ${{ steps.policyCheck.output.reportPath }}
~~~

Templates have two validation layers:

- Form schemas guide frontend users to enter valid inputs.
- Action schemas validate inputs on the backend when tasks execute.

Do not rely solely on form validation because requests can be sent directly to backend APIs. Backend actions must define their own schemas and enforce critical constraints.

### 15.1. Testing Expressions and Outputs

Verify:

- Action ID matches the registered ID exactly.
- Step IDs are unique.
- Template expressions read the right parameters.
- Output field names match the schema.
- Downstream steps can read the action's outputs.
- Action names use camelCase in the verb segment, avoiding hyphens that break expressions.
- Template has a valid owner and metadata.

## 16. Registering Custom Actions in a Backend Module

Action unit tests can pass even when the module has never been installed in the backend. You must test extension point registration.

Example `module.ts`:

~~~ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { scaffolderActionsExtensionPoint } from '@backstage/plugin-scaffolder-node/alpha';
import { createServicePolicyAction } from './actions/servicePolicy';
import { createPolicyClient } from './services/policyClient';

export const scaffolderModuleAcmePolicy = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'acme-policy',
  register(env) {
    env.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
        config: coreServices.rootConfig,
      },
      async init({ scaffolder, config }) {
        const policyClient = createPolicyClient({
          baseUrl: config.getString('acme.policy.baseUrl'),
          token: config.getString('acme.policy.token'),
        });

        scaffolder.addActions(
          createServicePolicyAction({ policyClient }),
        );
      },
    });
  },
});
~~~

Example backend config:

~~~yaml
acme:
  policy:
    baseUrl: https://policy.example.internal
    token: ${ACME_POLICY_TOKEN}
~~~

In production, tokens must be injected via a secret manager or environment variables. Never commit secret values into repositories.

### 16.1. Installing the Module with the Scaffolder Backend

In `packages/backend/src/index.ts`:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(
  import('./plugins/scaffolder-backend-module-acme-policy'),
);

backend.start();
~~~

The module extends the `scaffolder` plugin and must be installed in the same backend instance as that plugin. Installing the package without adding the module to the backend will leave the action unregistered.

### 16.2. Verifying Registered Actions

After the backend starts:

1. Open `/create/actions`.
2. Locate the `acme:service:checkPolicy` action.
3. Verify the description and input/output schemas render accurately.
4. Run a test template in staging or dry-run.
5. Inspect startup logs if the action does not appear.

Never expose tokens or sensitive internal endpoints in action descriptions or `TemplateExample`.

## 17. Backend Module Integration Tests

Handler unit tests do not verify extension points. Integration tests should verify:

- The Scaffolder backend starts alongside the custom module.
- The module registers the action via `scaffolderActionsExtensionPoint`.
- Action IDs do not collide.
- Configuration is read from root config.
- `PolicyClient` is constructed with test base URL/token.
- The backend does not call the live Policy API when simply verifying registration.

Use `startTestBackend` from `@backstage/backend-test-utils` to spin up a test backend with the required plugin and module. Supply test configs and appropriate mock dependencies.

To verify the action list endpoint or execute an end-to-end template, use a test backend with the plugin/module registered and call the endpoints matching your installed Scaffolder version. Do not hardcode legacy routes if the backend exposes a newer API.

### 17.1. What Should Integration Tests Avoid?

- Do not connect to production SCMs.
- Do not create real repositories or cloud resources.
- Do not use production service tokens.
- Do not point at the production Catalog.
- Do not call internal endpoints outside allowlists.
- Do not use a developer's shared database.

Use a mock server or isolated test containers when integration tests require a real database or HTTP server.

## 18. Testing Errors and Edge Cases

| Case | Expected Result |
| --- | --- |
| Valid input | Action calls client and generates report |
| Empty service name | Schema/validator rejects |
| Service name contains path or disallowed characters | Rejected |
| Environment outside enum | Rejected |
| API returns `approved=false` | Action fails, no report generated |
| API returns 401/403 | Action fails, token not leaked |
| API returns 404 | Action handles per contract, never treats as approved |
| API returns 429 | Error recognized; bounded retry if designed |
| API returns 5xx | Action fails and writes no report |
| API returns invalid JSON schema | Client rejects response |
| API timeout | Task fails per timeout policy |
| Task cancelled | Signal forwarded and request aborted |
| Unwritable workspace | Action fails clearly |
| Invalid workspace path | Nothing written outside workspace |
| Dry run | No API side effects and no files written |
| API rejects policy | No success outputs emitted |
| Action invoked twice | No duplicate side effects for side-effecting actions |
| Backend module unregistered | Integration test detects missing action in registry |

## 19. Security When Testing Custom Actions

Custom actions run inside the Scaffolder backend and may use backend-configured credentials. Tests must ensure trust boundaries stay intact.

### 19.1. Never Use Production Secrets

- Use dummy tokens like `test-token`.
- Do not pull production secrets from shell environments to run unit tests.
- Do not snapshot logs containing `Authorization` headers.
- Do not write tokens into fixtures, workspaces, or outputs.
- Delete/rotate test credentials if accidentally committed.

### 19.2. Restrict External Endpoints

- Load base URLs from backend config.
- Never accept arbitrary URLs from template input.
- Permit only operator-configured hosts.
- Require HTTPS in production.
- Configure request timeouts and response size limits.
- Validate JSON responses.
- Do not follow redirects to hosts outside the allowlist unless explicitly permitted by policy.
- Do not log full responses if they may contain sensitive data.

### 19.3. Workspaces Are Untrusted Input

A workspace may contain user-supplied files from template sources. Never execute files inside a workspace merely because an action read them.

- Use `resolveSafeChildPath` for write paths.
- Never run shell commands built from unvalidated input.
- Never read secret files outside the workspace.
- Never write credentials into reports.
- Enforce file size and input size limits.
- Prevent path traversal and symlink escapes.

### 19.4. Permissions of Template Runners

Actions may perform operations using backend service credentials. If an action creates resources or modifies external systems, control which users are authorized to invoke it.

Use the Scaffolder permission framework to govern tasks/actions where appropriate. Do not rely solely on hiding templates in the frontend or validating roles in forms; the backend must enforce authorization.

## 20. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Cannot import `createMockActionContext` | Missing test utility package in workspace tests | Add `@backstage/plugin-scaffolder-node-test-utils` to the right workspace |
| `createMockActionContext` uses wrong directory | Omitted `workspacePath` when creating custom context | Pass `workspacePath` from `createMockDirectory` |
| File missing from `mockDir.content` | Action did not call `outputFile` or path differs | Check `resolveSafeChildPath` and `reportPath` |
| Test reads stale files | Workspace not reset between tests | Use `setContent` or `clear` in `beforeEach` |
| Action handler receives wrong input | Test passes invalid input or bypasses schema | Check context input and test schema separately |
| Test misses schema errors | Calling handler directly skips task-engine validation | Add schema unit tests or Scaffolder integration/dry-run |
| API mock never called | Handler hits dry-run or fails earlier at validation | Inspect `isDryRun` and input validation |
| Test hits real network | Action calls global `fetch` instead of injected client | Inject `PolicyClient` or `fetchApi` and block external network |
| Mock response fails to parse | Missing `content-type` or wrong JSON shape | Use a `Response` fixture matching the schema |
| 503 test does not fail | Client does not check `response.ok` | Check HTTP status before calling `response.json` |
| Cancellation test hangs | `fetch` mock ignores `AbortSignal` | Have mock inspect `signal` and reject with `AbortError` |
| File written outside workspace | Using `path.join` with unsafe input paths | Use `resolveSafeChildPath` and test traversal |
| Output missing in template | Mismatched output schema or field name | Align `schema.output` and `ctx.output` |
| Action missing on `/create/actions` | Module unregistered or plugin not installed | Check backend index and extension point |
| Duplicate action ID | Another module registered the same ID | Use unique namespaces and IDs |
| Token leaked in logs | Logging request options or configs | Redact headers and never log secrets |
| Dry-run still creates resources | Handler fails to check `ctx.isDryRun` | Add `supportsDryRun` and a dry-run branch |
| Retry creates duplicate resources | Action is not idempotent | Use checkpoints and idempotency keys |
| Tests pass yet production fails | Missing tests for backend registration, config, or permissions | Add appropriate integration/staging tests |

## 21. Recommended Testing Workflow for DEVOPS_BACKSTAGE

When developing a new custom action:

1. Define inputs, outputs, and side effects.
2. Extract the API client into an injectable dependency.
3. Define which workspace files the action may read or write.
4. Use `resolveSafeChildPath` for all input-derived write paths.
5. Write unit tests for validators and mappers.
6. Create a mock workspace with `createMockDirectory`.
7. Create a context with `createMockActionContext`.
8. Mock `PolicyClient` for success, rejection, and network errors.
9. Assert file outputs, contents, and `ctx.output`.
10. Test dry-run and `AbortSignal`.
11. Test the HTTP adapter with a `fetch` mock.
12. Test malformed responses, HTTP statuses, and timeouts.
13. Test path traversal if filenames come from input.
14. Test checkpoints/idempotency if the action creates resources.
15. Register the module in the Scaffolder backend.
16. Run integration tests with `startTestBackend`.
17. Verify the action appears on `/create/actions`.
18. Run a template dry-run and verify step expressions.
19. Run staging tests with dedicated staging endpoints and credentials.
20. Add monitoring/auditing for side-effecting actions prior to production.

## 22. Production Checklist

### Actions and Workspace

- [ ] Action ID is namespaced and unique.
- [ ] Input schema has clear types, required fields, constraints, and descriptions.
- [ ] Output schema matches `ctx.output` values.
- [ ] Handler has tests for success, rejection, and errors.
- [ ] Workspaces are mocked per test.
- [ ] Tests verify file paths and file contents.
- [ ] All input paths are safely resolved.
- [ ] Nothing is written outside the workspace.
- [ ] Tests do not use the developer's repository directory.

### External APIs

- [ ] API client is injected as a dependency.
- [ ] Unit tests make no live network calls.
- [ ] HTTP adapter has tests for request method, URL, headers, and body.
- [ ] Tests cover 401/403/404/429/5xx appropriately.
- [ ] Responses are validated against a schema.
- [ ] Timeouts and `AbortSignal` are handled.
- [ ] Bounded retries/backoff are implemented where needed.
- [ ] Tokens come from backend secrets/config.
- [ ] Endpoints cannot be arbitrarily overridden by template users.
- [ ] Logs contain no credentials or sensitive payloads.

### Scaffolder and Backend

- [ ] Action is registered via `scaffolderActionsExtensionPoint`.
- [ ] Module is installed with the Scaffolder backend.
- [ ] Action appears on `/create/actions`.
- [ ] Templates invoke the exact action ID.
- [ ] Template expressions and outputs are tested.
- [ ] Dry-run creates no side effects.
- [ ] Permissions are enforced on the backend.
- [ ] Task recovery uses checkpoints/idempotency where needed.
- [ ] Integration tests use no production credentials.

## 23. Hands-On Exercise for DEVOPS_BACKSTAGE

Platform Engineering needs a custom action to check a service against the Policy API before creating a repository or deploying. The action must write a JSON report into the workspace for downstream steps.

Implement and test this inside a dedicated `scaffolder-backend-module` package:

1. Define the `PolicyClient` interface with method `checkService`.
2. Implement `createPolicyClient` accepting `baseUrl`, `token`, and optional `fetchApi`.
3. Validate responses with Zod.
4. Implement `createServicePolicyAction` accepting `PolicyClient` via options.
5. Use action ID `acme:service:checkPolicy`.
6. Constrain `serviceName` and `environment` in the input schema.
7. Use `resolveSafeChildPath` to write `reports/service-policy.json`.
8. Emit `reportPath` and `policyId` via `ctx.output`.
9. Support dry-run and skip API calls in the dry-run branch.
10. Create a mock workspace using `createMockDirectory`.
11. Create a context using `createMockActionContext` with `workspacePath`.
12. Mock `PolicyClient` returning `approved=true` and verify the output file.
13. Mock `approved=false` and verify no file is created.
14. Mock HTTP 503 and malformed JSON.
15. Test that `AbortSignal` is forwarded to `fetch`.
16. Test path traversal if extending the action to accept a filename.
17. Register the action via `scaffolderActionsExtensionPoint`.
18. Install the module alongside the Scaffolder backend.
19. Verify the action appears on `/create/actions`.
20. Run a template dry-run and verify output expressions.
21. Create a staging test with a mocked Policy API or staging endpoint containing test data.
22. Document error handling and action execution permissions.

**Reference hints:**

- `createMockActionContext` supplies a mock context for `action.handler`.
- `createMockDirectory` creates a test workspace supporting `setContent` and `content`.
- When creating contexts inside each test, pass `workspacePath` explicitly.
- Client injection lets action tests run without network access.
- `fetchApi` injection lets HTTP adapter tests run without calling live APIs.
- `resolveSafeChildPath` enforces workspace boundaries.
- `ctx.signal` enables cancellation.
- `supportsDryRun` and `ctx.isDryRun` prevent side effects during previews.
- Checkpoints support task recovery and idempotent actions.
- Handler unit tests do not replace backend module and task engine integration tests.

## 24. Key Takeaways

- Custom actions typically have two boundaries to isolate: the workspace and external systems.
- Use `createMockDirectory` to provision isolated workspaces with automatic cleanup.
- Use `createMockActionContext` to invoke handlers with a valid context.
- Pass `workspacePath` when constructing contexts inside individual tests.
- Decouple API clients from handlers to mock via dependency injection.
- Test HTTP adapters separately with a `fetch` mock or MSW.
- Cover success, rejection, HTTP errors, malformed responses, and cancellation.
- Use `resolveSafeChildPath` to prevent writing outside the workspace.
- Direct handler tests bypass full input validation and the Scaffolder task lifecycle.
- `supportsDryRun` must be paired with side-effect-free logic inside `ctx.isDryRun`.
- Use checkpoints/idempotency when actions create external resources.
- Integration tests must verify module and action registration.
- Never use production credentials or production endpoints in unit tests.

## References

1. [Backstage — Writing Tests For Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/) — `createMockActionContext`, `workspacePath`, `ConfigReader`, and mocking core services.
2. [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/) — `createTemplateAction`, schemas, handler context, core services, and checkpoints.
3. [Backstage — Dry Run Testing](https://backstage.io/docs/features/software-templates/dry-run-testing/) — `supportsDryRun`, `ctx.isDryRun`, and side-effect-free testing.
4. [Backstage — Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/) — task recovery, workspace serialization, and idempotent action requirements.
5. [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/) — permission framework for tasks, parameters, steps, and actions.
6. [Backstage — Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/) — modules and extension points for registering custom actions.
7. [Backstage — Backend Modules](https://backstage.io/docs/backend-system/architecture/modules/) — how modules extend plugins and initialization order.
8. [Backstage — createMockDirectory API](https://backstage.io/api/stable/functions/_backstage_backend-test-utils.index.createMockDirectory.html) — creating temporary test directories.
9. [Backstage — MockDirectory API](https://backstage.io/api/stable/interfaces/_backstage_backend-test-utils.index.MockDirectory.html) — `setContent`, `content`, `resolve`, `clear`, and `remove`.
10. [Backstage — createMockActionContext API](https://backstage.io/api/stable/functions/_backstage_plugin-scaffolder-node-test-utils.index.createMockActionContext.html) — creating context for Scaffolder action unit tests.
11. [Backstage — ActionContext API](https://backstage.io/api/next/types/_backstage_plugin-scaffolder-node.index.ActionContext.html) — `workspacePath`, `signal`, `isDryRun`, `checkpoint`, and task context.
12. [Backstage — Scaffolder Built-in Actions](https://backstage.io/docs/features/software-templates/builtin-actions/) — installing action modules and registering them in the backend.
