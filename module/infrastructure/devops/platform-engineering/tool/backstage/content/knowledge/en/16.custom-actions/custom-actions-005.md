# Calling External APIs with Timeouts, Error Handling, and Least Privilege

## 1. Why Do Custom Actions Need to Call External APIs?

Backstage Software Templates typically orchestrate multiple tasks to provision a complete service: generating source code, publishing a repository, registering in the Catalog, creating a cloud project, provisioning namespaces, creating dashboards, or submitting requests to internal systems. Built-in actions cover many common scenarios, but an organization often has proprietary platform APIs for managing environments, quotas, service registries, deployment requests, or approval workflows.

When no built-in action fits, you can write a **custom Scaffolder action** with `createTemplateAction` and call external APIs from the backend. Actions execute inside Backstage's server environment, allowing them to use backend credentials and reach internal networks. Consequently, an action must be designed as a controlled backend integration: fixed endpoints, timeouts, cancellation, HTTP/network error handling, response validation, bounded retries, and least-privilege credentials.

In the **DEVOPS_BACKSTAGE** module, custom actions extend Software Templates to integrate with organizational DevOps systems. For example, a service-creation template can call a Platform API to request a staging environment, then publish a repository and register the Component in the Software Catalog. The action must return structured results for subsequent steps while ensuring tokens or sensitive data never appear in task logs, outputs, or repositories.

## 2. Lifecycle of a Custom Action

A custom action is created with `createTemplateAction`, declaring an ID, description, input/output schemas, and handler. The Scaffolder backend calls the handler when the corresponding step executes.

| Component | Responsibility |
| --- | --- |
| `id` | Unique action identifier, preferably namespaced like `acme:platform:provisionEnvironment` |
| `description` | Explains what the action does; displayed in `/create/actions` |
| `schema.input` | Validates data the action receives from the template |
| `schema.output` | Declares data the action emits via `ctx.output` |
| `handler(ctx)` | Executes business logic, calls external APIs, and handles results |
| `ctx.logger` | Logs operational details without secrets or sensitive payloads |
| `ctx.signal` | `AbortSignal` to stop work when the task is canceled or action timeout expires |
| `ctx.task.id`, `ctx.step` | Task/step info, useful for correlation and idempotency keys |
| `ctx.checkpoint` | Supports idempotent actions when Scaffolder task recovery is enabled |

Minimal structural example:

```ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';

export const createProvisionAction = () =>
  createTemplateAction({
    id: 'acme:platform:provisionEnvironment',
    description: 'Request the Platform API to create an environment',
    schema: {
      input: {
        serviceName: z => z.string().regex(/^[a-z0-9]+(-[a-z0-9]+)*$/),
        environment: z => z.enum(['development', 'staging']),
      },
      output: {
        requestId: z => z.string(),
      },
    },
    async handler(ctx) {
      // Call API, validate response, and emit output here.
    },
  });
```

Schemas use Zod factories per the current `createTemplateAction` API. `ctx.input` is validated against the schema before the handler runs. Outputs should only contain values needed by downstream steps, such as a request ID or non-sensitive status URL.

## 3. Selecting Fixed Endpoints and Preventing SSRF

Custom actions run on the backend, so URLs entered by templates/users could cause the server to call internal hosts, cloud metadata endpoints, or services inaccessible directly to users. This is a **Server-Side Request Forgery (SSRF)** risk.

Unsafe example:

```yaml
steps:
  - id: callApi
    action: acme:http:request
    input:
      url: ${{ parameters.url }}
```

If the action sends requests to arbitrary URLs without validation, users could probe `localhost`, private networks, metadata endpoints, or internal administrative services.

Safer design:

- Put `baseUrl` in administrator-managed backend configuration.
- Have templates pass only business data such as `serviceName`, `environment`, and `owner`; never arbitrary URLs.
- Build fixed paths inside the action via `new URL('/api/v1/environments', baseUrl)`.
- Require HTTPS in production.
- Use `redirect: 'error'` if the API does not require redirects; if redirects are required, validate every redirect target against an allowlist.
- Apply network egress policies so the backend can only reach necessary hosts.
- If dynamic URLs are genuinely unavoidable, parse the URL, validate scheme/hostname/port/path, resolve DNS, and block loopback, link-local, private IP ranges, and metadata endpoints—accounting for DNS rebinding and redirect chains.

Never rely on frontend validation as a security boundary. The backend action must independently verify every input affecting hosts, paths, projects, resources, or operation permissions.

## 4. Configuring API Endpoints and Credentials on the Backend

For APIs owned by the Platform Team, use a dedicated service credential for the Backstage backend. Root configuration example:

```yaml
platformApi:
  baseUrl: https://platform-api.internal.example
  token: ${PLATFORM_API_TOKEN}
```

`PLATFORM_API_TOKEN` is injected via a secret manager or runtime environment variable. Never commit real tokens to the repository and never expose them in frontend configuration.

In the backend module, inject `coreServices.rootConfig` to read config and pass dependencies into the action factory:

```ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { scaffolderActionsExtensionPoint } from '@backstage/plugin-scaffolder-node/alpha';

export const platformScaffolderModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'acme-platform-actions',
  register(env) {
    env.registerInit({
      deps: {
        config: coreServices.rootConfig,
        scaffolder: scaffolderActionsExtensionPoint,
      },
      async init({ config, scaffolder }) {
        const baseUrl = config.getString('platformApi.baseUrl');
        const token = config.getString('platformApi.token');

        scaffolder.addActions(
          createProvisionEnvironmentAction({ baseUrl, token }),
        );
      },
    });
  },
});
```

Then register the module in the backend entrypoint:

```ts
backend.add(platformScaffolderModule);
```

This example uses the New Backend System. Legacy backend projects register custom actions differently. Always use the module API matching your pinned Backstage version.

### When Should User Credentials Be Used?

If the operation must obey the individual permissions of the user running the template on the target system, consider a delegated user token. If the action provisions portal-owned resources or runs on behalf of the Platform Team, use a dedicated service identity. Never use a shared admin token for all users simply to ease integration.

| Model | Identity at target API | When appropriate |
| --- | --- | --- |
| Backend service credential | Backstage workload/service account | Platform-owned background or provisioning tasks |
| Delegated user token | User running the template | Target API must enforce per-user permissions |
| User-provided secret | Identity tied to user-supplied token | System lacks auth integration but needs a one-off credential |

## 5. Setting Timeouts and Supporting Task Cancellation

API requests must never wait indefinitely. If upstream hangs or the network drops, a task can tie up workers, workspaces, and resources for extended periods. Every action needs an explicit timeout suited to its workload.

Backstage provides `ctx.signal` (`AbortSignal`) on the Action Context. Custom actions should forward this signal to `fetch` or the HTTP client so task cancellation aborts in-flight requests. You can combine the task signal with an action-level timeout.

Example helper using `AbortController`:

```ts
function createRequestSignal(taskSignal: AbortSignal | undefined, timeoutMs: number) {
  const controller = new AbortController();
  let timedOut = false;

  const timeout = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  const abortFromTask = () => controller.abort(taskSignal?.reason);

  if (taskSignal?.aborted) {
    abortFromTask();
  } else {
    taskSignal?.addEventListener('abort', abortFromTask, { once: true });
  }

  return {
    signal: controller.signal,
    timedOut: () => timedOut,
    dispose: () => {
      clearTimeout(timeout);
      taskSignal?.removeEventListener('abort', abortFromTask);
    },
  };
}
```

Usage inside the handler:

```ts
const request = createRequestSignal(ctx.signal, 8_000);

try {
  const response = await fetch(endpoint, {
    method: 'GET',
    headers: { authorization: `Bearer ${token}` },
    signal: request.signal,
    redirect: 'error',
  });
  // Read and validate response before ending the timeout window.
} catch (error) {
  if (ctx.signal?.aborted) {
    throw new Error('Task was canceled while waiting for Platform API');
  }
  if (request.timedOut()) {
    throw new Error('Platform API did not respond within 8 seconds');
  }
  throw new Error('Unable to connect to Platform API');
} finally {
  request.dispose();
}
```

Keep the timeout active until the response body has been fully read, not merely until response headers arrive. If the action calls `response.json()`, perform parsing inside the `try` block before calling `dispose()`.

Timeouts should reflect API SLAs. Simple lookups may take a few seconds; asynchronous provisioning operations should use a short timeout to submit the job and return a request ID for another action or polling process to track status. Never hold a single HTTP request open for minutes waiting on a long deployment.

## 6. Bounding Response Size and Validating Responses

Never trust a response solely because its HTTP status is `200`. An API might return the wrong content type, malformed JSON, an oversized body, or unsafe output URLs.

Checks to include:

1. Verify `response.ok` and the status code.
2. Verify `Content-Type` if JSON is expected.
3. Check `Content-Length` if present and enforce a body size limit.
4. Parse JSON inside `try/catch`.
5. Validate the payload with a dedicated Zod response schema.
6. Emit only required output fields.
7. Never write raw response bodies or error bodies into logs or task outputs.

Example:

```ts
import { z } from 'zod';

const provisionResponseSchema = z.object({
  requestId: z.string().min(1),
  statusUrl: z.string().url(),
});

const contentType = response.headers.get('content-type') ?? '';
if (!contentType.toLowerCase().includes('application/json')) {
  throw new Error('Platform API returned an invalid content type');
}

const contentLength = Number(response.headers.get('content-length') ?? 0);
if (contentLength > 64 * 1024) {
  throw new Error('Platform API response exceeded the size limit');
}

const payload: unknown = await response.json();
const parsed = provisionResponseSchema.safeParse(payload);
if (!parsed.success) {
  throw new Error('Platform API response did not match schema');
}
```

Checking `Content-Length` alone is insufficient if upstream omits the header or sends an inaccurate value. For APIs that may return large or untrusted payloads, read the stream chunk-by-chunk and abort when exceeding the byte limit rather than buffering the entire body into memory first.

If the response contains URLs, return only URLs belonging to approved hosts. Never let an arbitrary API response turn into a clickable portal link without checking scheme and hostname.

## 7. Handling HTTP Statuses and Classifying Errors

Do not collapse all failures into a single "request failed" message. Status classification helps operators see whether to fix inputs, credentials, quotas, or the upstream service.

| Status / error type | Common meaning | Handling |
| --- | --- | --- |
| `400 Bad Request` | Invalid input or missing field | Check action schema and request payload; do not retry |
| `401 Unauthorized` | Missing, invalid, or expired token | Check secret source/rotation; do not retry with same token |
| `403 Forbidden` | Valid token but insufficient permissions | Check target API scopes/roles; do not broaden permissions blindly |
| `404 Not Found` | Endpoint or resource does not exist | Check base URL, API version, and resource ID |
| `409 Conflict` | Resource already exists or incompatible state | Look up current state or use an idempotency flow |
| `422 Unprocessable Entity` | Syntactically valid data failing business rules | Return a sanitized error so the user can fix input |
| `429 Too Many Requests` | Rate limit/quota hit | Honor `Retry-After`, bounded retry if safe |
| `500` | Upstream internal error | Bounded retry if operation is idempotent |
| `502`, `503`, `504` | Gateway/service unavailable/timeout | Retry with backoff if appropriate, or ask to try later |
| Network error | DNS, TLS, socket, or dropped connection | Check network/CA/proxy; bounded retry if safe |
| Timeout | Request exceeded action deadline | Abort request, log correlation ID, report clear timeout |
| Task cancellation | User or Scaffolder canceled task | Abort request and do not retry |

Never return raw response bodies that might expose stack traces, SQL, internal URLs, or sensitive data. Map status codes to concise user-facing messages and log scrubbed diagnostic details on the backend.

## 8. Retries, Backoff, and Idempotency

Retries help handle transient errors, but they can cause duplicate side effects. If an API created a resource and the response was lost in transit, resending a `POST` can create a second resource.

### When Should You Retry?

- Retry `GET` or idempotent operations on transient network errors, `429`, `502`, `503`, or `504` per API policy.
- Honor `Retry-After` when upstream provides that header, while capping the maximum wait time.
- Use exponential backoff with jitter—for example, 250 ms, 500 ms, 1 s plus random jitter.
- Cap the retry count—for example, 2–3 attempts—while keeping total time inside the action deadline.
- Do not retry `400`, `401`, `403`, `404`, or `422` without fixing the underlying cause.
- Do not retry write operations like `POST` unless the API supports an idempotency key or a state lookup before retrying.
- Do not retry when `ctx.signal` has already been aborted.

### Idempotency Keys for Resource Creation

If the API supports `Idempotency-Key`, construct a stable key tied to the task and step:

```ts
const idempotencyKey = `${ctx.task.id}:${ctx.step?.id ?? 'provision'}`;

const response = await fetch(endpoint, {
  method: 'POST',
  headers: {
    authorization: `Bearer ${token}`,
    'content-type': 'application/json',
    'idempotency-key': idempotencyKey,
  },
  body: JSON.stringify(payload),
  signal: request.signal,
  redirect: 'error',
});
```

The target API must genuinely implement idempotency key semantics and store the corresponding result; merely sending a header that the server ignores provides no guarantee. Keys derived from task/step ensure retries within the same task reuse the key, though you must verify key retention windows and behavior if the workflow is restarted as a brand-new task.

### Coordinating with Scaffolder Task Recovery

When task recovery is enabled, completed steps can be skipped when a task resumes. For actions with side effects, `ctx.checkpoint` can store a successful outcome so recovery does not re-invoke the creation API:

```ts
const result = await ctx.checkpoint?.({
  key: 'provision-environment.v1',
  fn: async () => provisionEnvironment(),
});
```

Checkpoints require a unique key within the task scope and a stable result shape. When changing the result shape, version the key—such as `.v2`. Checkpoints do not replace idempotency on the target API; they simply let Scaffolder restore saved results when task recovery supports it.

## 9. Designing Least-Privilege Permissions for External APIs

Custom action credentials often carry capabilities to create projects, provision namespaces, or alter deployments. Never use a global admin token when an action only needs to create a single resource type.

Apply least privilege:

- Create a dedicated service account/app for the Backstage Platform API integration.
- Grant only needed endpoints/methods—for example, `POST /api/v1/environments` and `GET /api/v1/requests/{id}`.
- Scope permissions by project, organization, namespace, or environment.
- Do not grant delete, user-administration, secret-reading, or production-access permissions unless required by the action.
- Separate read-only and write credentials across actions with different responsibilities.
- Prefer short-lived tokens/workload identities where supported; if using long-lived API keys, manage TTLs, rotation, and revocation.
- Keep base URLs, tenant/project IDs, and sensitive policies in backend config so users cannot override them.
- Enforce permissions at the target API; Backstage permissions provide defense in depth and do not replace upstream authorization.

Credential separation example:

| Action | Credential | Permissions |
| --- | --- | --- |
| `acme:platform:lookupQuota` | `PLATFORM_READ_TOKEN` | Read quotas for configured projects |
| `acme:platform:provisionEnvironment` | `PLATFORM_PROVISION_TOKEN` | Create development/staging environments |
| `acme:platform:deleteEnvironment` | Dedicated approval-gated credential | Delete resources under a protected workflow |

You do not necessarily need a separate token for every single action if the API supports a service identity scoped tightly to a group of operations. However, avoid granting broad permissions purely for convenience.

## 10. Controlling Who Can Run Custom Actions

The Backstage Permission Framework provides `scaffolder.action.execute` (`actionExecutePermission`) to restrict action IDs and optionally inspect inputs via action conditions. Policies can allow the Platform group to run `acme:platform:provisionEnvironment` while limiting developers to quota-lookup actions.

Illustrative policy restricting the provision action to Platform Team members:

```ts
import { AuthorizeResult, isPermission } from '@backstage/plugin-permission-common';
import { actionExecutePermission } from '@backstage/plugin-scaffolder-common/alpha';
import {
  createScaffolderActionConditionalDecision,
  scaffolderActionConditions,
} from '@backstage/plugin-scaffolder-backend/alpha';

if (isPermission(request.permission, actionExecutePermission)) {
  const isPlatformMember =
    user?.info.ownershipEntityRefs.includes('group:default/platform-team') ?? false;

  if (!isPlatformMember) {
    return { result: AuthorizeResult.DENY };
  }

  return createScaffolderActionConditionalDecision(
    request.permission,
    scaffolderActionConditions.hasActionId({
      actionId: 'acme:platform:provisionEnvironment',
    }),
  );
}

return { result: AuthorizeResult.ALLOW };
```

This snippet belongs inside `PermissionPolicy.handle`; production policies must define decisions for remaining permissions and use imports/helpers matching your Backstage version. You can combine `hasProperty` to constrain inputs like `environment`, though user-supplied inputs should not be trusted unless verified by the backend.

Beyond action permissions, control `scaffolder.task.create`, task/log read permissions, template/parameter/step permissions, and plugin APIs. A user hidden from a frontend button can still call endpoints directly unless the backend enforces authorization.

## 11. Example Custom Action Calling Platform API with Timeout

The following example submits a request to provision a `development` or `staging` environment. The API base URL and service token are configured on the backend; the template only passes the service name and environment.

```ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { z } from 'zod';

type ProvisionActionOptions = {
  baseUrl: string;
  token: string;
};

const responseSchema = z.object({
  requestId: z.string().min(1),
  statusUrl: z.string().url(),
});

export const createProvisionEnvironmentAction = ({
  baseUrl,
  token,
}: ProvisionActionOptions) => {
  const apiBase = new URL(baseUrl);

  if (apiBase.protocol !== 'https:') {
    throw new Error('Platform API must use HTTPS');
  }

  const endpoint = new URL('/api/v1/environments', apiBase);

  return createTemplateAction({
    id: 'acme:platform:provisionEnvironment',
    description: 'Request the Platform API to create a development or staging environment',
    schema: {
      input: {
        serviceName: z => z.string().regex(/^[a-z0-9]+(-[a-z0-9]+)*$/),
        environment: z => z.enum(['development', 'staging']),
      },
      output: {
        requestId: z => z.string(),
        statusUrl: z => z.string().url(),
      },
    },
    async handler(ctx) {
      const request = createRequestSignal(ctx.signal, 8_000);
      const idempotencyKey = `${ctx.task.id}:${ctx.step?.id ?? 'provision'}`;

      try {
        const response = await fetch(endpoint, {
          method: 'POST',
          headers: {
            authorization: `Bearer ${token}`,
            'content-type': 'application/json',
            'idempotency-key': idempotencyKey,
          },
          body: JSON.stringify({
            serviceName: ctx.input.serviceName,
            environment: ctx.input.environment,
          }),
          signal: request.signal,
          redirect: 'error',
        });

        if (!response.ok) {
          await response.body?.cancel();
          if (response.status === 401 || response.status === 403) {
            throw new Error('Platform API rejected credentials or access permissions');
          }
          if (response.status === 409) {
            throw new Error('Provision request conflicts with current state');
          }
          if (response.status === 429) {
            throw new Error('Platform API is rate-limiting requests; please retry later');
          }
          if (response.status >= 500) {
            throw new Error('Platform API is experiencing a temporary error');
          }
          throw new Error(`Platform API rejected request (HTTP ${response.status})`);
        }

        const contentType = response.headers.get('content-type') ?? '';
        if (!contentType.toLowerCase().includes('application/json')) {
          throw new Error('Platform API returned an invalid content type');
        }

        const contentLength = Number(response.headers.get('content-length') ?? 0);
        if (contentLength > 64 * 1024) {
          await response.body?.cancel();
          throw new Error('Platform API response exceeded the size limit');
        }

        const payload: unknown = await response.json();
        const parsed = responseSchema.safeParse(payload);
        if (!parsed.success) {
          throw new Error('Platform API response did not match schema');
        }

        const statusUrl = new URL(parsed.data.statusUrl);
        if (statusUrl.origin !== apiBase.origin) {
          throw new Error('Platform API returned a status URL outside the allowed host');
        }

        ctx.output('requestId', parsed.data.requestId);
        ctx.output('statusUrl', statusUrl.toString());
        ctx.logger.info('Platform environment request accepted');
      } catch (error) {
        if (ctx.signal?.aborted) {
          throw new Error('Task was canceled while calling Platform API');
        }
        if (request.timedOut()) {
          throw new Error('Platform API did not respond within 8 seconds');
        }
        if (error instanceof Error && error.message.startsWith('Platform API')) {
          throw error;
        }
        throw new Error('Unable to complete request with Platform API');
      } finally {
        request.dispose();
      }
    },
  });
};
```

This example focuses on timeouts, cancellation, validation, and error handling. In production code, `createRequestSignal` is the helper from section 5; `fetch` can be injected for testing; and stream-bounded response reading should be added if the API is untrusted. The endpoint is built from fixed config, redirects are refused, and `statusUrl` is accepted only if it shares the same origin.

This snippet does not automatically retry. For resource-creating `POST` calls, add retries only after confirming the target API enforces idempotency keys and testing lost-response behavior. Never blindly retry write operations.

## 12. Calling Asynchronous APIs: Submit Request Then Track Status

Operations like creating clusters, provisioning databases, or deploying services can take several minutes. A custom action should not hold an HTTP request open for that entire duration.

A better pattern:

1. `POST /environments` submits the request and returns `requestId` and `statusUrl`.
2. The custom action validates the response, writes `requestId`/`statusUrl` to output, and finishes quickly.
3. A subsequent step or separate workflow polls the status API on a bounded schedule.
4. Once status reaches `ready`, the workflow continues; if `failed`, return a sanitized error with the correlation ID.

If polling inside an action, set an overall deadline, backoff interval, maximum call count, and honor `ctx.signal`. Never use unbounded loops or uninterruptible long sleeps. For long-running jobs, consider having the external system emit a webhook/event for another workflow to handle.

## 13. Safe Error Handling and Logging

Logs should help operators correlate tasks and requests without recording credentials or sensitive data.

Log:

- `ctx.task.id`, step ID, and action ID.
- API operation invoked, e.g., `provision-environment`.
- Normalized HTTP status or error code.
- Upstream correlation/request ID if non-sensitive.
- Execution duration, retry count, and final outcome.

Do not log:

- Bearer tokens, API keys, cookies, or `Authorization` headers.
- The entire `ctx.input` if it may contain sensitive fields.
- Unfiltered response bodies, which may contain secrets or internal info.
- URLs with credentials in query strings.
- Verbatim upstream stack traces shown to end users.

Error messages should point to the failing step without leaking internal details. For example, `Platform API rejected credentials or access permissions` is far safer and more useful than surfacing a raw response body. Internal logs can include a correlation ID for operators to trace upstream.

## 14. Protecting Input Data and API Access

Input schemas only validate structure and format; they do not prove the user is permitted to create that resource. For instance, `environment: production` is schema-valid yet may be disallowed by policy for regular developers.

Control layers must work together:

- **Schema validation:** service names, environments, projects, and enums are properly formatted.
- **Business validation:** service exists, owner is valid, quota suffices, environment is allowed.
- **Backstage authorization:** whether the user is allowed to run the template/action.
- **Upstream authorization:** service credential or user token has minimal scope; target API performs final authorization.
- **Network control:** backend only reaches approved endpoints.

Never trust `owner`, `team`, `projectId`, or `environment` submitted by a form if they govern permissions. Cross-check against the Catalog, identity directory, or server-side configuration. If an action can create production resources, require dedicated permissions, approvals, or change tickets.

## 15. Unit Testing and Integration Testing Custom Actions

Backstage provides `createMockActionContext` from `@backstage/plugin-scaffolder-node-test-utils` to test handlers. Inject `fetch` or the API client so unit tests do not call live services.

Cases to test:

| Test case | Expected result |
| --- | --- |
| Valid input, API returns `200/201` with valid JSON schema | Outputs emitted accurately |
| Input fails pattern/enum | Schema rejects before handler calls API |
| API returns `400/422` | Validation error, no retry |
| API returns `401/403` | Reports credential/permission error, no token logged |
| API returns `409` | Reports conflict, does not create duplicate resource |
| API returns `429` | Handles rate limit per policy/`Retry-After` |
| API returns `503` | Bounded retry if operation is idempotent |
| Request exceeds timeout | Aborts request and throws timeout error |
| `ctx.signal` aborted | Stops request, does not retry |
| Response invalid schema/content type | Rejects payload, emits no bad outputs |
| Oversized response | Cancels body read and throws size-limit error |
| Redirect to another host | Rejected or redirect target validated |
| API succeeds but task recovery replays | Idempotency/checkpoint avoids duplicate resource creation |

Unit test skeleton example:

```ts
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';

describe('acme:platform:provisionEnvironment', () => {
  it('returns a validated request ID and status URL', async () => {
    const action = createProvisionEnvironmentAction({
      baseUrl: 'https://platform-api.test',
      token: 'test-token',
    });
    const ctx = createMockActionContext({
      input: {
        serviceName: 'payments-api',
        environment: 'staging',
      },
    });

    // Mock fetch to return a valid JSON response.
    // Call handler and verify ctx.output is invoked properly.
    await action.handler(ctx);

    expect(ctx.output).toHaveBeenCalledWith('requestId', 'req-123');
  });
});
```

This test is an illustrative skeleton; mock `fetch`/API clients and match the helper signatures of your installed package version. Never use real tokens or hit production APIs in unit tests.

Integration tests should run against an upstream sandbox, verifying token scopes, real timeouts, rate limits, and idempotency. Test permission policies for both authorized and denied users.

## 16. Registering and Observing Actions in Backstage

After registering the custom action through a Scaffolder backend module, verify it at:

```text
/create/actions
```

This endpoint displays backend-registered actions along with their descriptions and schemas per your version. You can test the action using a sample template:

```yaml
steps:
  - id: provision
    name: Request environment creation
    action: acme:platform:provisionEnvironment
    input:
      serviceName: ${{ parameters.name }}
      environment: ${{ parameters.environment }}

output:
  text:
    - title: Request accepted
      content: |
        Request ID: `${{ steps.provision.output.requestId }}`
    links:
      - title: Track status
        url: ${{ steps.provision.output.statusUrl }}
```

The template must define matching `name` and `environment` parameters. If an action outputs a URL, permit only verified hosts before rendering it as a link.

Monitor task logs using task IDs and correlation IDs; logs should reflect timeouts, HTTP statuses, and retry counts without printing tokens or sensitive payloads. `/create/actions` confirms action registration, while the task page monitors the progress of an individual run.

## 17. Production Checklist

Before letting templates call external APIs in production, confirm:

- [ ] Action ID is namespaced, clearly described, and has complete input/output schemas.
- [ ] Base URL is managed in backend config, not supplied by users.
- [ ] Production enforces HTTPS and endpoints/hosts are on an allowlist.
- [ ] Redirects are refused or every redirect target is validated.
- [ ] Network egress blocks localhost, private subnets, and unnecessary metadata endpoints.
- [ ] Every request has a timeout and passes `ctx.signal` to support task cancellation.
- [ ] Timeout covers reading the response body.
- [ ] Responses undergo content-type/schema/size validation and outputs emit only needed data.
- [ ] HTTP statuses are classified; errors do not leak response bodies or stack traces.
- [ ] Retries are bounded, use backoff/jitter, honor `Retry-After`, and apply only to safe operations.
- [ ] Resource-creating `POST` calls use idempotency keys where supported; checkpoints are configured when task recovery is used.
- [ ] Credentials use service identities or delegated user tokens matching business requirements.
- [ ] Tokens have least-privilege scopes, TTL/rotation/revocation, and never appear in logs/outputs/workspaces.
- [ ] Backstage permissions restrict who can run the action and the upstream API still enforces authorization.
- [ ] Correlation IDs, safe metrics/logging, and alerts for timeouts/rate limits/upstream failures are in place.
- [ ] Unit/integration tests cover success, failure, timeout, cancellation, permissions, and idempotency.
- [ ] Action has been audited and tested in sandbox before granting production credentials.

Learners complete **Custom actions — Calling External APIs with Timeouts, Error Handling, and Least Privilege** when they can write actions using `createTemplateAction`, configure endpoints/credentials on the backend, pass `AbortSignal`, validate responses, classify HTTP errors, design retries/idempotency, and enforce authorization in both Backstage and target APIs. This forms the foundation for **DEVOPS_BACKSTAGE** to extend Software Templates to internal systems while keeping tasks reliable, operable, and compliant with least privilege.

## References

- [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage — Writing Tests for Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/)
- [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/)
- [Backstage — Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/)
- [Backstage — Threat Model](https://backstage.io/docs/overview/threat-model/)
- [Backstage — ActionContext API](https://backstage.io/api/next/types/_backstage_plugin-scaffolder-node.index.ActionContext.html)
- [MDN — AbortSignal](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal)
- [Node.js — Fetch and AbortSignal](https://nodejs.org/api/globals.html#class-abortcontroller)
