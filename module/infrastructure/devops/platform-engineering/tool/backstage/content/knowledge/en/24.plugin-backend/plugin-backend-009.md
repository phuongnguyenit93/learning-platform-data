# Managing Errors, Timeouts, Logs, and Response Data

## 1. Operational Goals of a Backend Plugin

A backend plugin sits at the boundary between the Backstage frontend, internal services, and external systems. A single request may traverse the HTTP router, permission checks, Catalog lookups, database queries, and external calls to a Git provider, Argo CD, or a CI service. Even a single slow dependency or malformed payload can cause the entire request to fail.

A reliable backend plugin must handle four concerns consistently:

- **Errors:** classify root causes, return appropriate HTTP statuses, and preserve context across layers.
- **Timeouts:** bound wait times at every layer so requests do not hold resources indefinitely.
- **Logs:** record enough detail for traceability without leaking tokens, secrets, or sensitive data.
- **Responses:** return stable, clear data structures without exposing internal implementation details.

In the **DEVOPS_BACKSTAGE** module, examples use a deployment backend plugin fetching Argo CD status for a Component. The same principles apply to API Catalog, TechDocs, CI/CD, Kubernetes, and internal plugins.

## 2. Request Flow and Potential Failure Points

A request passes through multiple layers; errors must be captured where they occur and propagated cleanly:

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Backstage HTTP Router]
    B --> C[Authentication]
    C --> D[Input validation]
    D --> E[Permission / ownership check]
    E --> F[Plugin service]
    F --> G[Database / cache]
    F --> H[External API]
    G --> I[Response DTO]
    H --> I
    I --> J[HTTP response]
    B -. errors .-> X[Error middleware]
    C -. errors .-> X
    D -. errors .-> X
    E -. errors .-> X
    F -. errors .-> X
    G -. errors .-> X
    H -. errors .-> X
~~~

| Layer | Example Error | Handling |
| --- | --- | --- |
| HTTP router | Route not found, payload too large | HTTP middleware and standard status codes |
| Authentication | Missing token, invalid token | Reject request before business logic |
| Validation | Malformed entity reference | InputError or corresponding request error |
| Authorization | User lacks permission to view deployment | NotAllowedError |
| Domain service | Application does not exist | NotFoundError |
| Database/cache | Connection timeout, constraint conflict | Bounded retry or dependency error |
| External API | 401, 429, 5xx, network timeout | Map upstream errors into safe plugin errors |
| Serialization | Response violates schema | Never send malformed payloads; log and return server error |

Avoid letting each route invent its own status codes and error body formats. Standardize error contracts at the plugin layer and let the HTTP layer translate errors into responses following Backstage conventions.

## 3. Classifying Errors by Nature

Accurate classification guides both how to respond and whether retrying is safe:

| Category | Examples | Retryable? |
| --- | --- | --- |
| Input/client error | Missing entityRef, malformed query | No; the client must fix the request |
| Authentication | Expired or missing token | No; requires re-authentication |
| Authorization | User lacks permission | No; requires permission change |
| Resource state | Missing resource or state conflict | Usually no; requires business handling |
| Dependency transient | Network reset, transient DNS failure, upstream 503 | Possibly; bounded retries |
| Rate limit | Upstream returns 429 | Possibly after waiting per Retry-After |
| Timeout | Upstream fails to respond before deadline | Possibly for idempotent requests |
| Programming/configuration | Mapping bug, missing config, schema mismatch | No; fix code or configuration |

Do not retry every exception blindly. Retrying input errors, permission denials, or non-idempotent writes amplifies load or creates duplicate records.

## 4. Using Standard Backstage Error Types

The @backstage/errors package provides shared error types across frontend and backend:

| Error type | When to use |
| --- | --- |
| InputError | Input is invalid or cannot be processed |
| AuthenticationError | Missing or invalid authentication credentials |
| NotAllowedError | Caller is authenticated but unauthorized |
| NotFoundError | Requested resource does not exist |
| ConflictError | Action conflicts with current state |
| NotModifiedError | Resource has not changed since previous version |
| NotImplementedError | Feature is not yet supported |
| ServiceUnavailableError | Service is not ready or dependency cannot serve requests |
| ForwardedError | Adds context while preserving the original error type |
| ResponseError | Represents a failed HTTP response from another service |

Example:

~~~ts
import {
  InputError,
  NotFoundError,
} from '@backstage/errors';

function validateEntityRef(entityRef: string) {
  if (!entityRef.startsWith('component:')) {
    throw new InputError('entityRef must be a Component reference');
  }
}

async function getDeployment(entityRef: string) {
  const deployment = await deploymentStore.get(entityRef);
  if (!deployment) {
    throw new NotFoundError('Deployment not found for Component');
  }
  return deployment;
}
~~~

Choose error types according to domain semantics. Never use NotFoundError to hide database failures or InputError for every upstream error.

## 5. Preserving Root Causes When Adding Context

When services call across multiple layers, low-level messages often lack context. ForwardedError lets you attach context while keeping the original cause recognizable:

~~~ts
import {
  ForwardedError,
  NotFoundError,
} from '@backstage/errors';

async function loadDeployment(entityRef: string) {
  try {
    return await deploymentProvider.get(entityRef);
  } catch (error) {
    if (NotFoundError.is(error)) {
      throw new ForwardedError(
        'Failed to load deployment for ' + entityRef,
        error,
      );
    }
    throw error;
  }
}
~~~

Never wrap errors in a plain Error that discards the cause. If upper layers need to distinguish NotFoundError, NotAllowedError, or upstream failures, preserve the cause chain.

## 6. Identifying Typed Errors When Catching unknown

In TypeScript, caught values should be typed as unknown. Never assume every thrown value has a message or stack.

~~~ts
import {
  AuthenticationError,
  NotAllowedError,
  NotFoundError,
  isError,
  toError,
} from '@backstage/errors';

function classifyError(value: unknown): string {
  if (AuthenticationError.is(value)) return 'authentication';
  if (NotAllowedError.is(value)) return 'authorization';
  if (NotFoundError.is(value)) return 'not-found';
  if (isError(value)) return 'unexpected';
  return 'unknown';
}

function safeErrorMessage(value: unknown): string {
  const error = toError(value);
  return error.message;
}
~~~

Static guards like NotFoundError.is(value) inspect the error name and structure, so they continue working across serialization boundaries or multiple package copies. This is more reliable than instanceof checks across duplicate package instances.

## 7. Standardizing HTTP Status Codes and Error Responses

Error types describe application-level failures; the HTTP layer determines status codes and response formats. For plugin APIs, you can adopt this convention:

| HTTP Status | Meaning | Error Type / Situation |
| --- | --- | --- |
| 400 | Invalid request | InputError |
| 401 | Unauthenticated or invalid credentials | AuthenticationError / auth middleware |
| 403 | Forbidden | NotAllowedError / permission policy |
| 404 | Resource not found | NotFoundError |
| 409 | State conflict | ConflictError |
| 304 | Not modified | NotModifiedError in conditional request flows |
| 501 | Feature not supported | NotImplementedError |
| 503 | Plugin/dependency unavailable | ServiceUnavailableError |
| 500 | Unexpected internal plugin error | Unexpected exception |

This table serves as a contract design guide; verify actual status mappings in your Backstage version's HTTP router/error middleware and tests. For gateway timeouts, if your API contract specifies 504 Gateway Timeout, map it explicitly at the HTTP boundary or gateway layer; ServiceUnavailableError denotes service unavailability and should not be assumed to map to 504 by default.

Never return 200 OK with { success: false } for failed requests. Status codes must reflect outcomes so frontends, proxies, monitoring, and clients react properly.

## 8. Building Routes with Validation and Error Propagation

In the New Backend System, plugins register routes via coreServices.httpRouter. Routes require Backstage authentication by default; open unauthenticated access only for genuinely public endpoints containing no sensitive data.

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { InputError } from '@backstage/errors';
import { Router } from 'express';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        http: coreServices.httpRouter,
        logger: coreServices.logger,
      },
      async init({ http, logger }) {
        const router = Router();

        router.get('/status', async (req, res, next) => {
          try {
            const entityRef = req.query.entityRef;
            if (typeof entityRef !== 'string' || entityRef.length === 0) {
              throw new InputError('Missing entityRef query parameter');
            }

            const result = await deploymentService.getStatus(entityRef);
            res.status(200).json({ data: result });
          } catch (error) {
            logger.warn('Deployment status request failed');
            next(error);
          }
        });

        http.use(router);
      },
    });
  },
});
~~~

This is an illustrative skeleton; deploymentService should be injected as a dependency or constructed via a factory rather than referenced as a global variable. next(error) forwards the error to the HTTP stack's error middleware. Never send raw error.message directly to clients inside catch blocks.

If your framework/router version supports promise-aware route handlers, async errors may forward automatically. Using try/catch with next(error) as above makes Express error forwarding explicit so rejected promises are never dropped.

## 9. Handling Upstream HTTP Errors

When a backend plugin calls an external service, never forward raw upstream responses to the frontend. Use ResponseError.fromResponse to capture response details and preserve the cause on the backend:

~~~ts
import {
  NotFoundError,
  ResponseError,
  ServiceUnavailableError,
} from '@backstage/errors';

async function fetchApplicationStatus(url: string, token: string) {
  let response: Response;

  try {
    response = await fetch(url, {
      headers: {
        Authorization: 'Bearer ' + token,
        Accept: 'application/json',
      },
    });
  } catch (cause) {
    throw new ServiceUnavailableError(
      'Unable to connect to deployment provider',
      cause,
    );
  }

  if (!response.ok) {
    const upstreamError = await ResponseError.fromResponse(response);

    if (upstreamError.statusCode === 404) {
      throw new NotFoundError(
        'Requested Application was not found',
        upstreamError,
      );
    }

    throw new ServiceUnavailableError(
      'Deployment provider could not process the request',
      upstreamError,
    );
  }

  return (await response.json()) as unknown;
}
~~~

Map upstream 404 to NotFoundError only when 404 genuinely means the Application does not exist in the plugin's domain. If upstream 404 is caused by a wrong route or misconfiguration, that is an integration bug and must be treated as a server error. Upstream 401/403 often indicates misconfigured backend credentials; do not turn it into a 401/403 for an already authenticated Backstage user.

ResponseError.fromResponse reads and consumes the response body. If you also need to inspect the body separately, clone the response first or rely on ResponseError as the error detail source.

## 10. Preventing Internal Error Leakage in Responses

The following must never appear in responses sent to the browser:

- Stack traces and filesystem paths.
- SQL queries, connection strings, or internal hostnames.
- Authorization headers, cookies, API keys, or access tokens.
- Raw upstream response bodies that may contain sensitive details.
- Configuration internals, secret names, or environment variables.
- Request payloads containing personal data or unnecessary business data.

Clients need an actionable message—such as "Deployment provider is temporarily unavailable"—along with a request ID for investigation. Internal logs may retain causes and stack traces under appropriate log access policies.

By default, Backstage's serializeError(error) omits stack traces from serialized output; if includeStack: true is enabled, restrict it strictly to controlled debug channels. Omitting stack traces does not automatically scrub secrets from error messages or other fields, so always inspect error content before returning it to clients.

## 11. Designing Stable Response DTOs

Responses should present normalized business data rather than raw SDK or internal upstream objects.

Example deployment response:

~~~json
{
  "data": {
    "entityRef": "component:default/payments-api",
    "application": "payments-api-production",
    "syncStatus": "Synced",
    "healthStatus": "Healthy",
    "revision": "abc123"
  },
  "meta": {
    "requestId": "8e2d8b12-72d9-4b62-9d25-9d0e4e8d9b21",
    "source": "argocd"
  }
}
~~~

Conventions:

- data holds business payload.
- meta holds client-facing metadata such as request ID, source, or pagination.
- Fields keep stable types; never switch a string to an object or null to missing without versioning.
- Return only the fields the frontend needs; never dump entire upstream objects.
- Use ISO 8601 for timestamps with clear UTC conventions.
- For lists, include cursor/page metadata and enforce page size limits.

Not every plugin must use this exact envelope, yet endpoints within the same plugin should share a consistent response schema.

## 12. Standardizing Error Responses

Errors should provide enough context for clients to react without revealing internals. You can standardize these fields:

| Field | Meaning |
| --- | --- |
| error | Stable client error code, e.g. DEPLOYMENT_PROVIDER_UNAVAILABLE |
| message | Safe, user-friendly message |
| requestId | ID used to locate matching logs |
| details | Non-sensitive validation details, if needed |

Example custom plugin API error body:

~~~json
{
  "error": "DEPLOYMENT_PROVIDER_UNAVAILABLE",
  "message": "Unable to load deployment status right now.",
  "requestId": "8e2d8b12-72d9-4b62-9d25-9d0e4e8d9b21"
}
~~~

If relying on Backstage's default error response convention, adhere to the schema produced by the HTTP middleware instead of inventing a competing format. The example above illustrates a self-managed API contract; keep it aligned with the frontend client and OpenAPI definition.

## 13. Setting Timeouts for Outbound HTTP Requests

Timeouts for upstream calls should be enforced in the client calling the upstream. On Node runtimes supporting AbortSignal.timeout, bound wait times cleanly:

~~~ts
import { ServiceUnavailableError } from '@backstage/errors';

async function readDeploymentProvider(url: string) {
  try {
    const response = await fetch(url, {
      signal: AbortSignal.timeout(5_000),
    });

    if (!response.ok) {
      throw new ServiceUnavailableError(
        'Deployment provider returned HTTP error ' + response.status,
      );
    }

    return await response.json();
  } catch (error) {
    if (
      error instanceof Error &&
      (error.name === 'TimeoutError' || error.name === 'AbortError')
    ) {
      throw new ServiceUnavailableError(
        'Deployment provider timed out',
        error,
      );
    }
    throw error;
  }
}
~~~

Verify which Node.js runtime your Backstage app targets before using AbortSignal.timeout. For compatibility with older runtimes, create an AbortController, schedule a timer, and always clear the timer in finally.

Timeouts must reflect upstream SLAs and overall request budgets. Do not set 60 seconds on every call if the frontend waits only 5 seconds; equally, do not set timeouts so low that normal requests are continually aborted.

## 14. Distinguishing Types of Timeouts

Backstage has multiple timeout layers serving distinct purposes:

| Timeout | Scope | Purpose |
| --- | --- | --- |
| Client timeout | Browser or caller | Limits how long the user waits |
| Upstream timeout | Plugin fetch/HTTP client | Stops waiting on a single dependency |
| Database query timeout | Specific driver/query | Bounds DB query execution |
| Application deadline | Business operation | Bounds total plugin processing time |
| Node HTTP server timeout | Root HTTP server | Manages socket/header/request lifecycles |
| Startup pause timeout | Backend lifecycle | Waits for plugins to become ready after startup |
| Shutdown delay | Backend lifecycle | Lets load balancers drain traffic on shutdown |

Node HTTP server's requestTimeout bounds receiving the entire client request; it does not replace timeouts for Argo CD or database queries. headersTimeout, keepAliveTimeout, and socket timeouts each have their own semantics. Enforce deadlines at the appropriate layer.

## 15. Configuring Root HTTP Server Timeouts

The Root HTTP Router service lets you configure Node server-level timeouts:

~~~yaml
backend:
  server:
    headersTimeout: 60000
    requestTimeout: '30s'
    keepAliveTimeout: { seconds: 5 }
    timeout: 'PT30S'
  lifecycle:
    startupRequestPauseTimeout: { seconds: 10 }
    serverShutdownDelay: { seconds: 20 }
~~~

These values are format examples only. Choose values matching your reverse proxy, load balancer, request body sizes, and system startup/shutdown times. Avoid setting backend timeouts longer than the ingress/proxy/client timeout chain, or clients may close connections while the backend keeps working.

## 16. Building an End-to-End Request Timeout Budget

A request calling multiple dependencies needs an overall time budget. Example 8-second internal deadline:

| Stage | Example Budget |
| --- | ---: |
| Validation and permissions | 300 ms |
| Catalog lookup | 1.5 s |
| Argo CD API | 4 s |
| Mapping/serialization | 500 ms |
| Buffer | 1.7 s |

Dependency timeouts must fit inside the overall deadline. If Catalog takes 1.5 seconds and Argo CD takes 4 seconds, the plugin still needs time to handle errors, write logs, and return the response.

When making parallel upstream calls, use Promise.all only for independent calls; bound concurrency and abort remaining calls once results are no longer needed. Avoid spawning hundreds of concurrent requests merely because Promises make it easy.

## 17. Retries, Backoff, and Idempotency

Retries help only when failures are likely transient and the operation is safe to repeat.

| Request Type | Recommended Policy |
| --- | --- |
| Status GET | Safe to retry 1–2 times on network/5xx errors with backoff |
| Rate-limited GET | Respect Retry-After and cap total elapsed time |
| Resource-creating POST | Retry only with an idempotency key or upstream idempotency guarantee |
| State-updating PUT | Check semantics and version before retrying |
| DELETE | Never retry blindly; confirm outcome and resource state |
| User-triggered deploy/retry | Return operation status and enforce idempotency/concurrency controls |

Backoff with jitter prevents synchronized retry storms across instances. Never retry 400, 401, 403, or validation errors. Never stack retries across multiple layers, which multiplies request counts exponentially.

## 18. Handling Rate Limits and Protecting the Backend

The HTTP Router service supports rate limiting. Example enabling a global limit and a plugin-specific override:

~~~yaml
backend:
  rateLimit:
    global: true
    window: 6s
    incomingRequestLimit: 100
    plugin:
      deployment:
        window: 3s
        incomingRequestLimit: 30
~~~

This is an illustrative configuration; verify the schema for your Backstage version before applying. By default, rate limits are stored in memory per backend instance. When running multiple replicas that need shared limits, configure a Redis or suitable shared store.

If the backend sits behind a reverse proxy, enable backend.trustProxy only when the proxy is trusted and properly configured. Trusting forwarded headers from untrusted clients lets callers spoof IP addresses used for rate limiting.

Backstage rate limiting protects your plugin from bursts; upstream systems often enforce their own quotas too. Align both layers so the plugin does not exhaust Git, Argo CD, or CI service quotas.

## 19. Logging with the Logger Service

Backstage provides coreServices.logger. Loggers are bound to the plugin ID so entries carry their source context:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
      },
      async init({ logger }) {
        logger.info('Deployment plugin initialized');
        logger.warn('Deployment provider is using fallback mode');
      },
    });
  },
});
~~~

Common log levels:

| Level | Used For |
| --- | --- |
| debug | Troubleshooting details; do not leave broadly enabled in production |
| info | Normal operational events such as startup or job completion |
| warn | Abnormal conditions where the plugin continues serving |
| error | Failed operations requiring investigation or impacting users |

Do not log an error line at every layer for the same exception. The layer creating the error adds context; the request boundary logs one consolidated summary with the request ID and outcome.

## 20. Structured Logging and Correlation IDs

Structured logs make it easy to search by plugin, entity, request ID, upstream, and status. You can create a child logger to attach metadata across all logs in an operation:

~~~ts
import { randomUUID } from 'node:crypto';
import { LoggerService } from '@backstage/backend-plugin-api';

async function handleDeploymentRequest(
  entityRef: string,
  logger: LoggerService,
) {
  const requestId = randomUUID();
  const log = logger.child({
    requestId,
    entityRef,
    operation: 'getDeploymentStatus',
  });

  log.info('Starting deployment lookup');
  try {
    const result = await deploymentService.getStatus(entityRef);
    log.info('Deployment lookup completed');
    return { result, requestId };
  } catch (error) {
    log.error('Deployment lookup failed');
    throw error;
  }
}
~~~

In HTTP routes, you can return the request ID via the X-Request-Id response header so users can include it in bug reports. If accepting a request ID from an incoming header, validate its length and characters before use; never write arbitrary client strings into logs unvalidated. You can generate a fresh backend ID and keep trace IDs managed separately by your tracing system.

Useful fields include requestId, pluginId, route, entityRef, operation, upstream, durationMs, statusCode, and errorType. Include user identity only when genuinely necessary and permitted by organizational data protection policies.

## 21. Safe Logging and Configuring Log Levels

Never log:

- Authorization headers, cookies, access tokens, refresh tokens, or API keys.
- Secret/config values and database connection strings.
- Full request bodies containing personal data or sensitive business payloads.
- Unfiltered upstream responses.
- Query strings containing tokens or sensitive parameters.

You can configure log levels on the root logger:

~~~yaml
backend:
  logger:
    level: info
    meta:
      service: devops-backstage
      environment: sandbox
~~~

The LOG_LEVEL environment variable overrides the config level per Root Logger documentation. Use debug temporarily during investigations; never leave debug logging enabled indefinitely in production due to cost and exposure risks.

## 22. Response Time, Health, and Observability

Logs tell you an event happened; metrics show rates and trends; traces show which dependencies a request traversed. Track at least:

| Signal | Recommended Metrics |
| --- | --- |
| Availability | Success rate, 5xx rate |
| Latency | p50, p95, p99 per route |
| Dependencies | Duration and errors per upstream |
| Timeouts | Aborted requests per dependency |
| Rate limits | Count of 429 responses |
| Database | Query latency, pool usage, connection errors |
| Resources | CPU, memory, event-loop lag |
| Queues/background jobs | Queue depth, task duration, retry counts |

Alert on SLOs and trends rather than single log lines. For plugins with background jobs, separate job metrics from HTTP request metrics to distinguish user-facing latency from scheduled syncs.

Backstage includes an alpha Metrics Service in some versions; if used, verify API stability and compatible exporters. You can use OpenTelemetry or your organization's existing observability platform to collect metrics and traces. Never use high-cardinality fields like entityRef as metric labels when thousands of entities exist.

## 23. Handling Errors in Background Tasks and Scheduled Jobs

Failures in scheduled tasks have no HTTP caller to receive a status code. Tasks must log errors, mark failed runs, apply bounded retries, and continue subsequent cycles per policy.

Example:

~~~ts
const task = scheduler.createScheduledTaskRunner({
  frequency: { minutes: 10 },
  timeout: { minutes: 5 },
});

await task.run({
  id: 'refresh-deployment-index',
  fn: async () => {
    try {
      await deploymentIndexer.refresh();
      logger.info('Deployment index refresh completed');
    } catch (error) {
      logger.error('Deployment index refresh failed');
      throw error;
    }
  },
});
~~~

This is an illustrative skeleton; register tasks following your plugin's lifecycle and Scheduler API. Scheduled task timeout limits how long the task runner waits for execution; it does not automatically abort every upstream request. Each outbound call still needs its own deadline.

Tasks should be idempotent, checkpoint when processing large batches, and avoid overwriting newer results with stale runs. Record the last successful run and last error so operators can detect stale data.

## 24. Testing Errors, Timeouts, and Responses

Use startTestBackend to launch the backend test harness, supertest to invoke HTTP routes, and mock core services. Use MSW to intercept outbound HTTP calls; registerMswTestHooks resets handlers and rejects unmatched requests.

Example testing upstream errors:

~~~ts
import { registerMswTestHooks } from '@backstage/backend-test-utils';
import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';

describe('deployment provider errors', () => {
  const worker = setupServer();
  registerMswTestHooks(worker);

  it('maps upstream unavailable to a safe plugin error', async () => {
    worker.use(
      http.get(
        'https://argocd.sandbox.example.test/api/applications/payments',
        () => HttpResponse.json(
          { message: 'upstream internal detail' },
          { status: 503 },
        ),
      ),
    );

    // Invoke the real service/plugin and verify the error type/status contract.
  });
});
~~~

Recommended test matrix:

- Missing/malformed input → 400, no upstream call made.
- Unauthenticated user → 401; unauthorized user → 403.
- Missing resource → 404.
- State conflict → 409.
- Upstream 401/403/404/429/5xx → mapped cleanly to domain errors.
- Upstream timeout/network failure → traceable error, request does not hang.
- Malformed JSON response → never returns invalid payload.
- Logs include request ID and error type without tokens.
- Rate limits trigger at configured thresholds.

For timeout tests, use fake timers or MSW handlers with controlled delays. Avoid flaky long sleeps. Confirm requests abort cleanly and no timers or sockets remain open after tests complete.

## 25. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Every error returns 500 | Domain errors wrapped in plain Error or unrecognized by middleware | Use standard error types, preserve cause, test actual status codes |
| Client receives raw stack trace | Error response or custom middleware exposes stack | Return safe responses; check serializeError and production config |
| Requests hang when upstream is down | Missing outbound timeout or cancellation | Use AbortSignal/HTTP client timeouts |
| Retries overload upstream | Unbounded retries or multi-layer retry stacking | Cap attempts, add backoff+jitter, and enforce total deadline |
| Ingress times out before backend | Misaligned timeout chain | Compare client, ingress, root server, and upstream budgets |
| Logs cannot correlate frontend and backend | Missing request ID or each layer generates a new ID | Propagate validated correlation IDs |
| Logs contain tokens or payloads | Logging raw headers/bodies/error objects | Redact and log an allowlist of fields |
| Unclear which dependency failed | Logs omit upstream/operation fields | Add structured metadata |
| 401 from upstream despite logged-in Backstage user | Plugin's service credentials are wrong or expired | Inspect secrets and upstream service account |
| 403 wrongly returned to user | Plugin forwards raw upstream status | Separate backend credential errors from user permissions |
| Rate limit inconsistent across replicas | Default store is in-memory per instance | Use a shared store and configure trust proxy carefully |
| Background job runs too long | Task timeout does not cancel HTTP/DB calls | Enforce cancellation/deadlines on every dependency |
| Response schema changes unexpectedly | Returning raw upstream objects | Use DTOs, runtime validation, and contract tests |

Recommended investigation order: **HTTP status/response → request ID → plugin logs → dependency logs → timeout budget → auth/permissions → upstream response → database/queries**. Record timestamp, route, request ID, and environment to reproduce.

## 26. Hands-on Exercise

Build and operate the deployment backend plugin for DEVOPS_BACKSTAGE:

1. Create GET /api/deployment/status and validate entityRef.
2. Use InputError, NotFoundError, NotAllowedError, and ServiceUnavailableError with accurate semantics.
3. Call an Argo CD test endpoint with a 5-second outbound timeout.
4. Use ResponseError.fromResponse to inspect upstream errors and map them to domain errors.
5. Standardize the response DTO with data and meta.requestId.
6. Generate a request ID, attach it to a child logger, and return it in a response header.
7. Test upstream 404, 401, 429, 503, and timeout cases.
8. Configure a plugin-specific rate limit for deployment.
9. Verify logs contain no tokens or Authorization headers.
10. Write backend tests with startTestBackend/supertest and mock upstreams using MSW.
11. Verify status codes, response schemas, cancellation, and error propagation.
12. Measure p95 latency against mock datasets and identify slow dependencies.
13. Restart the backend while requests are in flight and verify shutdown/drain behavior per config.
14. Document an error-handling runbook and alert criteria.

Verification log table:

| Item | Criteria to Verify | Notes |
| --- | --- | --- |
| Error taxonomy | Input/authz/not-found/dependency errors classified cleanly | ... |
| HTTP mapping | Status codes match error contract | ... |
| Upstream handling | Error responses never leak raw payloads | ... |
| Timeout | Outbound requests abort at deadline | ... |
| Retry | Only safe requests retried with bounds | ... |
| Logging | Includes request ID, plugin ID, operation, and duration | ... |
| Redaction | No credentials or sensitive data logged | ... |
| Rate limiting | Plugin thresholds enforce properly | ... |
| Response DTO | Schema is stable and validated | ... |
| Tests | Unit, integration, MSW, and timeout tests pass | ... |

## 27. Production Checklist

- [ ] Routes validate path/query/body before hitting databases or upstreams.
- [ ] Authentication and authorization are enforced on the backend.
- [ ] Domain errors use standard @backstage/errors types.
- [ ] Unexpected errors preserve causes and propagate to error middleware.
- [ ] HTTP statuses accurately reflect failures; never return 200 for domain errors.
- [ ] Error responses omit stack traces, secrets, SQL, and raw upstream bodies.
- [ ] Outbound HTTP calls enforce timeouts and support cancellation.
- [ ] Database queries and background tasks enforce appropriate deadlines.
- [ ] Total timeout budget fits within client/ingress budgets.
- [ ] Retries are bounded, use backoff+jitter, and apply only to safe operations.
- [ ] Rate limits are tuned to load; multi-instance setups use shared stores when needed.
- [ ] backend.trustProxy is enabled only behind trusted proxies.
- [ ] Logger Service is used with proper levels and structured metadata.
- [ ] Request/correlation IDs connect frontend, backend, and upstream logs.
- [ ] Logs exclude tokens, cookies, Authorization headers, and sensitive payloads.
- [ ] Metrics track latency, error rates, timeouts, dependencies, and rate limits.
- [ ] Response DTOs use stable schemas, pagination, and clear timestamps.
- [ ] Scheduled tasks support retries, checkpoints, timeouts, and run status tracking.
- [ ] Tests cover error mapping, timeouts, cancellation, rate limits, and response contracts.
- [ ] Runbooks, alert owners, and dependency outage procedures are documented.

Learners complete the **Plugin backend — Managing errors, timeouts, logs, and response data** topic when they can classify errors by domain, translate failures into safe HTTP responses, enforce layered timeouts, control retries and rate limits, write structured logs, and design stable response DTOs. This establishes the foundation for **DEVOPS_BACKSTAGE** to operate backend plugins that are diagnosable, resilient against cascading failures, and protective of sensitive data when integrating Catalog, Argo CD, CI/CD, and internal systems.

## References

- [Backstage — Error Handling](https://backstage.io/docs/common-libraries/errors/)
- [Backstage — HTTP Router Service](https://backstage.io/docs/backend-system/core-services/http-router/)
- [Backstage — Root HTTP Router Service](https://backstage.io/docs/backend-system/core-services/root-http-router/)
- [Backstage — Logger Service](https://backstage.io/docs/backend-system/core-services/logger/)
- [Backstage — Root Logger Service](https://backstage.io/docs/backend-system/core-services/root-logger/)
- [Backstage — HTTP Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/)
- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/)
- [Backstage — New Backend System](https://backstage.io/docs/plugins/new-backend-system/)
- [Node.js — HTTP Server API](https://nodejs.org/api/http.html)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
