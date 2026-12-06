# Defining Startup or Shutdown Lifecycles and Testing Routers

## 1. Lesson Objectives

In the **DEVOPS_BACKSTAGE** module, Backstage combines the **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** into a self-service developer experience. Backend plugins connect the portal with SCM, CI/CD, Kubernetes, release systems, and internal APIs. A production plugin must manage resources across the backend's lifecycle, stop background tasks safely when the process shuts down, and provide an HTTP API that can be tested independently.

This lesson focuses on two core capabilities:

- **Lifecycle:** initializing plugins, registering startup hooks, and stopping workers, timers, consumers, and connections during backend shutdown.
- **Router testing:** testing real HTTP routes through the backend test harness, verifying status codes, responses, authentication, validation, and failures from dependent services.

After this lesson, learners will be able to:

1. Distinguish plugin initialization, startup hooks, shutdown hooks, and before-shutdown hooks.
2. Use `coreServices.lifecycle` to register cleanup work.
3. Understand when `coreServices.rootLifecycle` is needed.
4. Design background workers with safe stopping and draining mechanisms.
5. Distinguish readiness from liveness and configure graceful shutdown.
6. Build an Express router compatible with Backstage's HTTP Router service.
7. Test routes using `startTestBackend` and `supertest`.
8. Mock core services and external HTTP services using MSW.
9. Verify error paths, authentication, and shutdown behavior.

## 2. Two Lifecycles to Manage

A backend plugin participates in two related lifecycles:

1. **Feature lifecycle:** the backend resolves service dependencies, initializes modules and plugins, and only then considers the backend ready to serve.
2. **Process lifecycle:** the backend receives a stop signal, marks readiness unhealthy, lets load balancers stop sending traffic, executes cleanup hooks, and closes remaining resources.

Do not rely on a single callback for everything. `init` is for work required to initialize the plugin; startup hooks are for work that runs after the plugin or entire backend finishes initializing; and shutdown hooks are for cleanup.

~~~mermaid
flowchart TD
  A["Backend process starts"] --> B["Resolve feature graph<br/>services and dependencies"]
  B --> C["Initialize modules"]
  C --> D["Initialize plugins<br/>register routes and resources"]
  D --> E["Plugin/root startup hooks"]
  E --> F["Backend ready<br/>readiness = healthy"]
  F --> G["Receive SIGTERM / stop request"]
  G --> H["Readiness becomes unhealthy"]
  H --> I["Drain incoming traffic"]
  I --> J["Before-shutdown hooks<br/>root lifecycle"]
  J --> K["Plugin shutdown hooks"]
  K --> L["Root shutdown hooks"]
  L --> M["Process exits"]
~~~

This diagram illustrates the overall flow. The framework manages hook and service ordering; plugins simply register callbacks and must ensure those callbacks complete or surface observable errors.

## 3. Initialization Is Not a Startup Hook

A plugin is defined via `createBackendPlugin`. Inside `register`, the plugin calls `env.registerInit` to declare dependencies and its `init` function.

Example:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const releaseHistoryPlugin = createBackendPlugin({
  pluginId: 'release-history',
  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
      },
      async init({ logger }) {
        logger.info('Initializing Release History plugin');
        // Create services, routers, or required resources here.
      },
    });
  },
});
~~~

The backend instantiates service dependencies before passing them to `init`. The backend waits for feature initialization to finish before considering startup successful. If `init` rejects, the backend records a startup failure and may abort startup.

### 3.1. What Belongs in init?

Place work required for the plugin to become operational inside `init`:

- Creating service instances and clients.
- Registering HTTP routers.
- Validating required configuration.
- Preparing schemas or running plugin migrations.
- Registering module extension points and resources.
- Starting workers if the plugin requires active workers once running.

If initialization fails and the plugin cannot serve properly, let the error propagate to startup. Never swallow errors and let the backend report healthy while core capabilities remain broken.

### 3.2. What Belongs in a Startup Hook?

`coreServices.lifecycle.addStartupHook` registers a callback that runs once the plugin has initialized. Use this hook for tasks that must wait until after init—such as warming caches, starting work that depends on initialized state, or emitting internal readiness notifications.

Plugin-scoped startup hooks wait for that specific plugin to finish initializing. Root-scoped startup hooks wait for all plugins to finish initializing. Never rely on the order of `backend.add` calls to assume plugin A always finishes before plugin B; plugins may initialize concurrently.

Example:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const releaseHistoryPlugin = createBackendPlugin({
  pluginId: 'release-history',
  register(env) {
    env.registerInit({
      deps: {
        lifecycle: coreServices.lifecycle,
        logger: coreServices.logger,
      },
      async init({ lifecycle, logger }) {
        lifecycle.addStartupHook(async () => {
          logger.info('Release History plugin initialization is complete');
          // Run tasks that require the plugin to be initialized.
        });
      },
    });
  },
});
~~~

Startup hooks may return a Promise. The backend awaits the hook before marking that startup phase complete. Do not run infinite loops inside a startup hook; start workers and return, then manage those workers via shutdown hooks.

## 4. Using the Lifecycle Service to Clean Up Resources

`coreServices.lifecycle` is a plugin-scoped service. It lets plugins register callbacks executed during plugin/backend shutdown. Use it to clean up:

- `setInterval` or recurring `setTimeout` timers.
- Background workers or queue consumers.
- Message broker subscriptions.
- Open WebSockets or streams.
- Clients managing dedicated connection pools.
- File watchers and event listeners.
- Periodic tasks managed directly by the plugin.

Example of a stoppable worker:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

type Worker = {
  stop(): Promise<void>;
};

async function startReleaseWorker(): Promise<Worker> {
  // Initialize the real consumer/worker here.
  return {
    async stop() {
      // Stop accepting new work and wait for in-flight work to finish.
    },
  };
}

export const releaseHistoryPlugin = createBackendPlugin({
  pluginId: 'release-history',
  register(env) {
    env.registerInit({
      deps: {
        lifecycle: coreServices.lifecycle,
        logger: coreServices.logger,
      },
      async init({ lifecycle, logger }) {
        const worker = await startReleaseWorker();
        logger.info('Release worker started');

        lifecycle.addShutdownHook(async () => {
          logger.info('Stopping release worker');
          await worker.stop();
          logger.info('Release worker stopped');
        });
      },
    });
  },
});
~~~

Register the shutdown hook right after the resource is successfully created. If creating the worker fails before obtaining a handle, do not register a dummy callback. If `init` creates multiple resources sequentially, clean up already-created resources if a later step fails.

### 4.1. Stopping Timers and Preventing Callbacks After Shutdown

Timer example:

~~~ts
const timer = setInterval(() => {
  void refreshReleaseCache().catch(error => {
    logger.error('Release cache refresh failed', error as Error);
  });
}, 60_000);

lifecycle.addShutdownHook(() => {
  clearInterval(timer);
});
~~~

`clearInterval` prevents future ticks. If a callback is currently running, also implement draining or cancellation so database/HTTP clients are not closed while the callback is still using them.

Never create timers or background promises without error tracking. Unhandled rejected promises produce unhandled rejections and make operations difficult to diagnose.

### 4.2. Shutdown Hooks Must Be Idempotent

Cleanup callbacks should be safe if invoked more than once:

~~~ts
let stopped = false;

async function stopWorker() {
  if (stopped) {
    return;
  }

  stopped = true;
  await worker.stop();
}

lifecycle.addShutdownHook(stopWorker);
~~~

Never assume the process terminates through only one path. Containers may receive SIGTERM, operators or tests may explicitly stop the backend, or a supervisor may invoke cleanup repeatedly. Idempotent cleanup prevents double-closing resources and reduces shutdown errors.

### 4.3. Timeouts and Long-Running Shutdown Work

Shutdown hooks must complete within the time limit granted to the process. When stopping a worker:

1. Stop accepting new messages or jobs.
2. Mark the consumer as no longer accepting work.
3. Wait for in-flight work for a bounded period.
4. Abort remaining requests or close connections if the timeout expires.
5. Log counts of completed, canceled, and remaining items.

Never wait indefinitely on an external API or queue consumer. Enforce timeouts on network requests and drain operations; the timeout must be shorter than the orchestrator's grace period for the container.

## 5. Plugin Lifecycle and Root Lifecycle

Backstage provides two services with distinct purposes:

| Service | Scope | Purpose |
| --- | --- | --- |
| `coreServices.lifecycle` | Plugin | Plugin-level startup and shutdown hooks |
| `coreServices.rootLifecycle` | Root | Backend-instance startup, before-shutdown, and shutdown hooks |

Regular plugins should use `coreServices.lifecycle`. Never inject `rootLifecycle` into a plugin solely to register a process stop callback; doing so mixes plugin responsibilities with backend-wide orchestration.

### 5.1. Root Lifecycle

Root services can use `coreServices.rootLifecycle` to register hooks at the backend-instance level:

- `addStartupHook`: runs after all plugins have initialized.
- `addBeforeShutdownHook`: runs as soon as the backend begins shutting down.
- `addShutdownHook`: runs during root shutdown after plugin shutdown hooks.

`addBeforeShutdownHook` is useful for actions that must happen immediately on receiving a stop signal, such as marking the system unable to accept new work. It does not replace individual plugins' final cleanup.

Only root-scoped services should inject `coreServices.rootLifecycle`. Most plugins do not need to override the root lifecycle service; rely on the default implementation and register cleanup through plugin lifecycle.

### 5.2. Do Not Use Startup Hooks to Model Inter-Plugin Dependencies

Plugins initialize independently and may run in parallel. If plugin A needs plugin B's API:

- Use an HTTP client and discovery service to call B's API.
- Ensure B readiness is handled via appropriate retries/backoff.
- Never rely on the declaration order of `backend.add`.
- Never import private service implementations from B's backend package.

If a capability must be shared within the same plugin, design an extension point and module. If coordination is needed across the whole backend, use a root service with clearly scoped responsibilities.

## 6. Readiness, Liveness, and Graceful Shutdown

The Backstage backend system provides the Root Health Service. By default, the root HTTP router exposes:

| Endpoint | Meaning |
| --- | --- |
| `/.backstage/health/v1/liveness` | Backend process is alive |
| `/.backstage/health/v1/readiness` | Backend is ready to receive traffic |

Readiness and liveness answer different questions:

- **Liveness:** is the process still functioning? If liveness fails persistently, the orchestrator may restart the container.
- **Readiness:** can this instance accept new requests? If readiness fails, the load balancer should stop routing traffic to the instance.

Do not tie liveness to every external dependency. If an auxiliary API fails temporarily, repeatedly restarting Backstage can amplify an outage. Readiness can reflect inability to serve traffic in a manner aligned with your architecture and health service.

### 6.1. Readiness During Shutdown

Starting in Backstage 1.34, readiness defaults to HTTP 503 as soon as the process is asked to shut down. This lets load balancers stop sending new traffic before the backend tears down resources.

You can configure a delay so in-flight traffic drains:

~~~yaml
backend:
  lifecycle:
    serverShutdownDelay: { seconds: 20 }
~~~

During this delay, health checks already report unhealthy so orchestrators/load balancers remove the instance from rotation. Afterward, the backend proceeds through shutdown hooks.

### 6.2. Requests Arriving During Startup

The backend can pause incoming requests until startup completes. The default wait is 5 seconds and can be tuned:

~~~yaml
backend:
  lifecycle:
    startupRequestPauseTimeout: { seconds: 10 }
~~~

If startup exceeds the timeout, requests are rejected instead of hanging forever. Adjusting the timeout does not replace optimizing `init`; keep `init` short and avoid loading huge datasets or making unbounded API calls during startup.

### 6.3. Deployment Configuration

When running in Kubernetes, the Pod's grace period must cover readiness flipping unhealthy, load balancer/Ingress endpoint updates, `serverShutdownDelay`, plugin shutdown hooks, and worker draining—so the process exits cleanly before `terminationGracePeriodSeconds`.

Illustrative example:

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: backstage-backend
      lifecycle:
        preStop:
          exec:
            command: ['/bin/sh', '-c', 'sleep 5']
~~~

This is an illustrative example, not a mandatory configuration for all clusters. Size delays to match your ingress/service mesh propagation and actual cleanup time. Never configure `serverShutdownDelay` plus cleanup longer than the grace period, or the orchestrator may kill the process before hooks finish.

## 7. Designing a Testable Router

The router should live in a separate module receiving its dependencies via options. Decoupling routes from plugin registration makes it easy to test handlers without booting the entire backend, swap services for mocks, verify request validation and response schemas, keep business logic in the service layer, and share the exact same router across development and production.

Example layout:

~~~text
plugins/release-history-backend/src/
├── plugin.ts
├── index.ts
├── router/
│   ├── createRouter.ts
│   └── createRouter.test.ts
└── service/
    ├── ReleaseService.ts
    └── ReleaseService.test.ts
~~~

### 7.1. Creating a Router Factory

~~~ts
// src/router/createRouter.ts
import { Router } from 'express';
import type { LoggerService } from '@backstage/backend-plugin-api';

export type Release = {
  id: string;
  component: string;
  version: string;
  environment: string;
};

export type ReleaseService = {
  listReleases(): Promise<Release[]>;
  stop?(): Promise<void>;
};

export type RouterOptions = {
  logger: LoggerService;
  releaseService: ReleaseService;
};

export async function createRouter(
  options: RouterOptions,
): Promise<Router> {
  const { logger, releaseService } = options;
  const router = Router();

  router.get('/health', (_req, res) => {
    res.status(200).json({ status: 'ok' });
  });

  router.get('/releases', async (_req, res, next) => {
    try {
      const items = await releaseService.listReleases();
      res.status(200).json({ items });
    } catch (error) {
      logger.error('Failed to list releases', error as Error);
      next(error);
    }
  });

  return router;
}
~~~

The router factory does not open ports or register process listeners. It simply returns an Express Router for the plugin to mount via the HTTP Router service.

### 7.2. Mounting the Router in the Backend Plugin

~~~ts
// src/plugin.ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { createRouter, type ReleaseService } from './router/createRouter';
import { ReleaseServiceImpl } from './service/ReleaseService';

export const releaseHistoryPlugin = createBackendPlugin({
  pluginId: 'release-history',
  register(env) {
    env.registerInit({
      deps: {
        httpRouter: coreServices.httpRouter,
        logger: coreServices.logger,
        lifecycle: coreServices.lifecycle,
      },
      async init({ httpRouter, logger, lifecycle }) {
        const releaseService: ReleaseService = new ReleaseServiceImpl();
        const router = await createRouter({ logger, releaseService });

        httpRouter.use(router);

        lifecycle.addStartupHook(async () => {
          logger.info('Release History plugin initialization is complete');
        });

        lifecycle.addShutdownHook(async () => {
          await releaseService.stop?.();
        });
      },
    });
  },
});
~~~

In this example, `stop` is an optional method illustrating cleanup if the service holds background resources. If the service handles only stateless requests, do not add a dummy shutdown hook.

With plugin ID `release-history`, the router is mounted under the prefix:

~~~text
/api/release-history
~~~

The URLs are:

~~~text
GET /api/release-history/health
GET /api/release-history/releases
~~~

Do not repeat the `/api/release-history` prefix inside the router. Use `coreServices.httpRouter` to retain Backstage's standard authentication, middleware, and route registration.

## 8. Authentication and Router Testing

The HTTP Router service secures endpoints with authentication by default. The backend test harness supplies mock services so routes can be called in test environments. In production, requests must still carry valid Backstage credentials.

If an endpoint is used only by unauthenticated health probes without tokens, open only that exact health route via auth policy:

~~~ts
httpRouter.addAuthPolicy({
  path: '/health',
  allow: 'unauthenticated',
});
~~~

Never open `/releases` or routes exposing internal data as unauthenticated. Authentication verifies the request's identity; authorization checks remain necessary when users may view only releases belonging to their team or owned components.

## 9. Testing Routers with startTestBackend and supertest

The `@backstage/backend-test-utils` package provides `startTestBackend`. It starts a backend test harness with mocked core services and returns an HTTP server. Pair that server with `supertest` to test real routes over HTTP.

Example testing a plugin endpoint whose default service implementation makes no external calls:

~~~ts
import {
  mockServices,
  startTestBackend,
} from '@backstage/backend-test-utils';
import request from 'supertest';
import { releaseHistoryPlugin } from '../plugin';

describe('releaseHistoryPlugin router', () => {
  it('serves the releases endpoint', async () => {
    const mockLogger = mockServices.logger.mock();
    const { server } = await startTestBackend({
      features: [
        releaseHistoryPlugin(),
        mockLogger.factory,
      ],
    });

    const response = await request(server)
      .get('/api/release-history/releases');

    expect(response.status).toBe(200);
    expect(response.body).toHaveProperty('items');
  });
});
~~~

The example assumes the plugin is configured to return an empty list when no data exists. If the plugin requires dependent services, inject fake implementations via service factories or extension points. Never allow tests to hit production APIs accidentally.

### 9.1. Mocking Service Dependencies

`mockServices` provides mock factories for core services. Example:

~~~ts
const mockLogger = mockServices.logger.mock();
const mockConfig = mockServices.rootConfig.factory({
  data: {
    releaseHistory: {
      pageSize: 20,
    },
  },
});

const { server } = await startTestBackend({
  features: [
    releaseHistoryPlugin(),
    mockLogger.factory,
    mockConfig,
  ],
});
~~~

You can override specific methods on mock services to verify the plugin calls services with expected arguments. For custom domain dependencies defined by the plugin, create a service reference/factory or extension point so tests can swap implementations.

### 9.2. Testing the Router Directly

When you want fast handler tests without booting the whole backend:

~~~ts
import express from 'express';
import { mockServices } from '@backstage/backend-test-utils';
import request from 'supertest';
import { createRouter } from './createRouter';

describe('createRouter', () => {
  it('returns releases from the service', async () => {
    const logger = mockServices.logger.mock();
    const router = await createRouter({
      logger,
      releaseService: {
        async listReleases() {
          return [
            {
              id: 'rel-001',
              component: 'payments-api',
              version: '1.8.0',
              environment: 'production',
            },
          ];
        },
      },
    });

    const app = express();
    app.use(router);

    const response = await request(app).get('/releases');

    expect(response.status).toBe(200);
    expect(response.body.items).toHaveLength(1);
    expect(response.body.items[0].component).toBe('payments-api');
  });
});
~~~

In real test code, construct `mockLogger` using your project's logger mock or a simple test logger implementing the methods used by the router. Direct router tests validate handlers and responses quickly; `startTestBackend` integration tests are still required to verify route prefixes, auth middleware, service injection, and plugin registration.

## 10. Testing Lifecycle Hooks

Lifecycle behavior should be tested at two levels:

1. Unit tests verifying the plugin registers cleanup callbacks and those callbacks execute expected actions.
2. Integration/smoke tests running the backend process, sending SIGTERM, and confirming logs/resources clean up before exit.

Example unit test capturing a callback:

~~~ts
import {
  mockServices,
  startTestBackend,
} from '@backstage/backend-test-utils';
import { releaseHistoryPlugin } from './plugin';

describe('releaseHistoryPlugin lifecycle', () => {
  it('registers a shutdown hook', async () => {
    const hooks: Array<() => void | Promise<void>> = [];
    const lifecycle = mockServices.lifecycle.mock({
      addShutdownHook: hook => {
        hooks.push(hook);
      },
    });

    await startTestBackend({
      features: [
        releaseHistoryPlugin(),
        lifecycle,
      ],
    });

    expect(hooks).toHaveLength(1);
  });
});
~~~

This tests callback registration. To verify cleanup logic, invoke the captured callback in a dedicated unit test or use a fake worker/service to confirm `stop` is called. Process-level tests should launch the backend in a separate child process, send SIGTERM, and observe exit behavior; never send SIGTERM inside the Jest process itself, as that can terminate the test runner.

### 10.1. Testing Startup Hooks

If a plugin registers a startup hook like the router example above, you can use a mock logger to verify the hook ran after init:

~~~ts
const mockLogger = mockServices.logger.mock();

await startTestBackend({
  features: [
    releaseHistoryPlugin(),
    mockLogger.factory,
  ],
});

expect(mockLogger.info).toHaveBeenCalledWith(
  'Release History plugin initialization is complete',
);
~~~

Messages and call counts must match the real implementation. Never assert initialization order between independent plugins unless an explicit dependency contract exists.

## 11. Testing HTTP Errors and Validation

A production router must test both success and error responses:

| Case | Outcome to Verify |
| --- | --- |
| Valid request | HTTP 200 and accurate schema |
| Missing/invalid query param | HTTP 400 with safe error message |
| Release not found | HTTP 404 when business logic defines resource not found |
| Unauthenticated user | HTTP 401 |
| Unauthorized user | HTTP 403 |
| Upstream timeout | HTTP 502/503 per plugin contract |
| Unexpected upstream failure | HTTP 500 without leaking stack traces/secrets |
| Unsupported HTTP method | HTTP 404/405 per router contract |

Never return raw internal exceptions or upstream responses containing tokens to the frontend. Log complete details server-side under redaction policies; responses should contain only error codes and actionable details for users.

### 11.1. Testing Upstream Errors with MSW

If `ReleaseService` calls external APIs, use MSW to intercept HTTP requests:

~~~ts
import { registerMswTestHooks } from '@backstage/backend-test-utils';
import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';

const worker = setupServer();
registerMswTestHooks(worker);

it('handles upstream service failure', async () => {
  worker.use(
    http.get('https://releases.example.test/api/releases', () =>
      HttpResponse.json(
        { message: 'upstream unavailable' },
        { status: 503 },
      ),
    ),
  );

  // Call the router/backend like a normal test.
  // Verify status code and plugin response contract.
});
~~~

Backstage's MSW hooks initialize and tear down the mock server alongside Jest's lifecycle. Rejecting requests that do not match a mock rule prevents tests from accidentally calling the Internet or production environments.

### 11.2. Testing Request Validation

If a route accepts `environment`:

~~~ts
router.get('/releases', async (req, res, next) => {
  const environment = req.query.environment;

  if (
    typeof environment !== 'string' ||
    !['development', 'staging', 'production'].includes(environment)
  ) {
    res.status(400).json({
      error: 'Invalid environment',
    });
    return;
  }

  try {
    const items = await releaseService.listReleases({ environment });
    res.status(200).json({ items });
  } catch (error) {
    next(error);
  }
});
~~~

Test:

~~~ts
const response = await request(app)
  .get('/releases')
  .query({ environment: 'unknown' });

expect(response.status).toBe(400);
expect(response.body).toEqual({ error: 'Invalid environment' });
~~~

Validate input at the router boundary before invoking the service. If multiple routes share a schema, extract validation into a helper or validator to avoid inconsistent rules.

## 12. Managing Test Servers and Resources

`startTestBackend` creates a backend harness and HTTP server for tests. Use the harness for plugin integration tests; router unit tests can build a lightweight Express app for speed.

When tests spawn workers, intervals, or external connections:

- Use mock services so real connections are not opened.
- If a test must run a real worker, ensure the worker stops during test cleanup.
- Never leave timers or listeners alive past the test suite.
- Avoid fixed ports unless required; test servers can bind dynamically.
- Never share a single backend test server across tests that mutate state.
- Reset MSW handlers and mock state between tests.

If tests create databases, use `TestDatabases` from backend test utils or isolated test fixtures. Clean up databases afterward and never run destructive tests against production or shared databases.

## 13. Observing Lifecycle and Routers in Production

Write structured logs at key points:

- Plugin init started and init completed.
- Worker started and active worker count.
- Startup hook completed.
- Shutdown signal received.
- Readiness transitioned to unhealthy.
- Worker stopped accepting new jobs.
- Count of draining jobs and drain duration.
- Shutdown hook success/failure.
- Router status codes, latency, and upstream failures.

Never log authorization headers, access tokens, secrets, or full request bodies with sensitive data.

Operational signals to monitor:

| Metric | Meaning |
| --- | --- |
| Startup duration | Plugin and backend init duration |
| Startup failure count | Number of plugin initialization failures |
| Shutdown hook duration | Cleanup duration |
| Shutdown hook failure count | Number of failed cleanup callbacks |
| Active workers/jobs | Work still running during shutdown |
| Router request count | Traffic per route/status |
| Router latency | Response latency |
| Upstream errors/timeouts | Stability of dependent services |
| Readiness/liveness status | Instance health in the orchestrator |

## 14. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Backend never becomes ready | Plugin init hangs or dependency fails to resolve | Inspect startup logs, timeouts, and dependency graph |
| Plugin startup hook does not run | Hook not registered in init or init failed | Check `registerInit` and startup result |
| Worker keeps running after shutdown | Missing shutdown hook or callback fails to stop worker | Register hook right after creating worker and test cleanup |
| Shutdown takes too long | Drain has no timeout or external API hangs | Add timeouts, cancellation, and bounded drain periods |
| Readiness does not flip to 503 on stop | Health service, Backstage version, or config differs from expectation | Check Backstage version and Root Health Service |
| Container killed before cleanup finishes | `terminationGracePeriodSeconds` is too short | Increase grace period or shorten shutdown delay |
| Router returns 404 | Wrong plugin ID prefix or router not mounted | Check `httpRouter.use` and `/api/<pluginId>` URL |
| Router returns 401 | Request lacks Backstage credentials | Check HTTP auth and test auth fixtures |
| Router returns 403 | Authorization denies the user | Check permission policy and ownership context |
| Router returns 500 | Handler throws or upstream response unhandled | Inspect server logs, error mapping, and response contract |
| Tests hang after finishing | Uncleaned timers, listeners, or servers | Inspect lifecycle cleanup and test hooks |
| Tests hit real APIs | Missing MSW handler or unmatched requests not blocked | Use `registerMswTestHooks` and reject unmatched requests |
| Tests differ between local and CI | Different database engines or concurrency | Run `TestDatabases` across supported engines |
| Router tests pass yet production fails | Only router tested in isolation without backend wiring | Add `startTestBackend` integration tests |

### Diagnostic Procedure

1. Inspect the backend startup result and logs.
2. Confirm whether plugin init completed.
3. Verify startup/shutdown hooks are registered in the proper scope.
4. Check readiness and liveness health endpoints.
5. Confirm router URLs carry the exact plugin ID prefix.
6. Test routes with `supertest` in router unit tests.
7. Re-test through `startTestBackend` to verify wiring and middleware.
8. Mock external APIs with MSW and verify error mapping.
9. Run process-level shutdown tests to verify draining and cleanup.

## 15. Hands-on Exercise

**Scenario:** DEVOPS_BACKSTAGE has a `release-history` plugin providing an API to read release lists and a worker syncing status from CI/CD every minute. During rolling deploys, Pods receive SIGTERM, yet the worker occasionally writes records after shutdown begins. The router also lacks tests for upstream timeouts.

**Requirements:**

1. Separate the router factory, service, and plugin registration.
2. Inject `coreServices.lifecycle`, logger, and HTTP router.
3. Register `/health` and `/releases` routes.
4. Start the worker in init and register a shutdown hook.
5. On shutdown, stop accepting new jobs, drain in-flight jobs, and close clients.
6. Ensure shutdown callbacks are idempotent and bounded by a timeout.
7. Distinguish plugin lifecycle from root lifecycle.
8. Check the backend's readiness and liveness endpoints.
9. Configure `serverShutdownDelay` and an appropriate Kubernetes termination grace period.
10. Write router tests using Express + supertest.
11. Write integration tests using `startTestBackend`.
12. Mock HTTP upstreams with MSW and test 200, 400, 401, 403, and 503 responses.
13. Capture the shutdown hook in a unit test and verify worker stop is called.
14. Run a process-level smoke test sending SIGTERM and inspect drain logs.

**Completion criteria:** The router adheres to the response contract; tests never call real systems; workers stop accepting new work on shutdown; in-flight work drains within bounds; readiness flips unhealthy before the instance stops; and the backend completes cleanup inside the grace period.

## 16. Production Checklist

- [ ] Plugin init includes only work required before serving.
- [ ] Startup hooks are used only for work that runs after init.
- [ ] Plugins use `coreServices.lifecycle` for their own cleanup.
- [ ] Root services use `coreServices.rootLifecycle` when backend-wide coordination is needed.
- [ ] Workers, timers, and consumers have shutdown hooks.
- [ ] Shutdown callbacks are idempotent, bounded by timeouts, and logged.
- [ ] Workers stop accepting new jobs before draining.
- [ ] Readiness and liveness are configured for their distinct purposes.
- [ ] `serverShutdownDelay` aligns with ingress/load balancer behavior.
- [ ] Orchestrator grace periods accommodate traffic draining and cleanup.
- [ ] Routers are mounted via `coreServices.httpRouter`.
- [ ] Routes do not duplicate the `/api/<pluginId>` prefix.
- [ ] Default authentication is kept; public health opens only the exact route if needed.
- [ ] Routers perform input validation and error mapping.
- [ ] Router unit tests use supertest.
- [ ] Backend integration tests use `startTestBackend`.
- [ ] External HTTP calls are mocked with MSW and unmatched requests are rejected.
- [ ] Test cleanup leaves no active servers, timers, or listeners.
- [ ] Process-level smoke tests verify SIGTERM/shutdown handling.
- [ ] Logs and metrics are sufficient to troubleshoot startup, routing, and shutdown.

## 17. Key Takeaways

`init` initializes the plugin and registers required resources; `addStartupHook` runs after plugin or backend initialization completes; `addShutdownHook` cleans up plugin resources; and `addBeforeShutdownHook` belongs to root lifecycle for actions needed as soon as the backend begins stopping. Plugins normally use `coreServices.lifecycle`, while root services use `coreServices.rootLifecycle`. The Root Health Service exposes readiness and liveness probes so orchestrators manage traffic cleanly. Routers should be extracted into factories, mounted via the HTTP Router service, and tested at both levels: unit tests with Express/supertest and integration tests with `startTestBackend`. For DEVOPS_BACKSTAGE, stoppable workers, graceful shutdown, and thorough error-path testing keep backend integrations reliable across every deployment.

## References

- [Backstage — Lifecycle Service](https://backstage.io/docs/backend-system/core-services/lifecycle/)
- [Backstage — Root Lifecycle Service](https://backstage.io/docs/backend-system/core-services/root-lifecycle/)
- [Backstage — Root Health Service](https://backstage.io/docs/backend-system/core-services/root-health/)
- [Backstage — Root HTTP Router Service](https://backstage.io/docs/backend-system/core-services/root-http-router/)
- [Backstage — HTTP Router Service](https://backstage.io/docs/backend-system/core-services/http-router/)
- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/)
- [Backstage — Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/)
- [Backstage — Plugin Modules](https://backstage.io/docs/backend-system/architecture/modules/)
- [Backstage — Monitoring your deployment](https://backstage.io/docs/golden-path/deployment/monitoring/)
