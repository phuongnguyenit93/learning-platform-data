# Testing Backend Routers with Appropriately Mocked Services

## 1. Lesson Objectives

In the **DEVOPS_BACKSTAGE** module, Backstage combines the **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** to build a self-service developer portal. Backend plugins connect the portal to SCM, CI/CD, Kubernetes, release systems, and internal APIs. A plugin's router receives HTTP requests, validates inputs, calls business services, and returns responses to the frontend.

A useful router test must verify HTTP endpoint behavior while keeping external dependencies under control. If tests call live Git providers, production databases, or real cloud APIs, results will be slow, flaky, and risk unintended mutations. Conversely, mocking the router itself or all the code under test fails to prove the endpoint works.

This lesson uses two testing layers:

- **Router unit tests:** run the Express router directly with a fake service to verify inputs, responses, and error mapping.
- **Backend integration tests:** run the real plugin inside **startTestBackend**, replace services with appropriate mocks/factories, and call HTTP endpoints via **supertest**.

After completing this lesson, learners will be able to:

1. Choose between a fake, stub, mock, or real service based on test goals.
2. Separate the router factory from plugin registration and service implementations.
3. Inject custom services through a Backstage backend system service reference.
4. Use **createServiceMock** or service factories to swap dependencies in tests.
5. Use **mockServices** to mock core services.
6. Call endpoints via **startTestBackend** and **supertest**.
7. Mock upstream HTTP calls with MSW while still exercising the real HTTP client.
8. Test validation, authentication, authorization, and error responses.
9. Test database behavior using **TestDatabases** when logic depends on SQL.
10. Manage state and resources so tests stay isolated and repeatable.

## 2. Choosing the Right Type of Test Double

A test double is an object that replaces a real dependency during testing. Not every scenario calls for a heavily asserted mock.

| Type | Behavior | When to Use |
| --- | --- | --- |
| **Fake** | Has a lightweight working implementation, such as an in-memory array | Router needs sample data and you want to verify results in-process |
| **Stub** | Returns fixed values or pre-configured errors | Testing a specific branch such as upstream timeout or resource not found |
| **Mock** | Records calls and arguments, typically using `jest.fn()` | Need to verify the router/service invokes a dependency per contract |
| **Spy** | Observes calls to an existing implementation | Only need to verify a specific interaction while keeping real implementation |
| **Real service** | Uses the real implementation backed by test resources | Testing database queries, HTTP clients, or migrations on a real engine |

Choose the lowest level of substitution that achieves the goal:

- To test route logic, use a fake service.
- To verify which arguments are passed to a dependency, use a mock.
- To verify the HTTP client constructs proper URLs/headers and handles responses, use MSW to intercept network traffic while running the real client.
- To test SQL, transactions, and migrations, use a real test database.
- To test plugin wiring, use the backend harness and swap service implementations at the dependency injection boundary.

Never mock the router in an integration test of that router itself. Replacing the subject under test only verifies that a mock was called.

## 3. Designing Routers for Testability

A router should be a factory receiving its dependencies through parameters. The plugin factory injects services and mounts the router; the business service accesses databases or external systems.

Example package layout:

~~~text
plugins/release-history-backend/
└── src/
    ├── plugin.ts
    ├── index.ts
    ├── service/
    │   └── ReleaseService.ts
    └── router/
        ├── createRouter.ts
        └── createRouter.test.ts
~~~

### 3.1. Declaring the Service Interface

Example service returning a list of releases:

~~~ts
// src/service/ReleaseService.ts
export type Release = {
  id: string;
  component: string;
  version: string;
  environment: string;
};

export interface ReleaseService {
  listReleases(options: {
    component?: string;
  }): Promise<Release[]>;
}
~~~

The interface describes only the contract the router needs. The router does not need to know whether data originates from PostgreSQL, a Git provider, or a CI/CD API.

### 3.2. Creating the Router Factory

~~~ts
// src/router/createRouter.ts
import { Router } from 'express';
import type { LoggerService } from '@backstage/backend-plugin-api';
import type { ReleaseService } from '../service/ReleaseService';

export type RouterOptions = {
  releaseService: ReleaseService;
  logger: LoggerService;
};

export function createRouter(options: RouterOptions) {
  const { releaseService, logger } = options;
  const router = Router();

  router.get('/releases', async (req, res) => {
    const component = req.query.component;

    if (component !== undefined && typeof component !== 'string') {
      res.status(400).json({ error: 'invalid_component' });
      return;
    }

    try {
      const items = await releaseService.listReleases({
        component,
      });

      res.status(200).json({ items });
    } catch (error) {
      logger.error(
        'Failed to list releases',
        error instanceof Error ? error : new Error(String(error)),
      );
      res.status(503).json({
        error: 'release_service_unavailable',
      });
    }
  });

  return router;
}
~~~

The router has three clear responsibilities:

1. Validate input shapes at the HTTP boundary.
2. Call the service via the defined interface.
3. Translate results and errors into the HTTP response contract.

Internal error details are logged on the server; responses return only stable error codes. Never return stack traces, database errors, or upstream credentials to the frontend.

### 3.3. Injecting Services into the Backend Plugin

In the new backend system, custom services can be exposed via a **ServiceRef**. This serves as a dependency injection contract, allowing the plugin to receive a real implementation in production and fake/mock implementations in tests.

~~~ts
// src/service/releaseServiceRef.ts
import { createServiceRef } from '@backstage/backend-plugin-api';
import type { ReleaseService } from './ReleaseService';

export const releaseServiceRef = createServiceRef<ReleaseService>({
  id: 'release-history.releaseService',
  scope: 'plugin',
});
~~~

The plugin consumes the service reference and registers the router:

~~~ts
// src/plugin.ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { createRouter } from './router/createRouter';
import { releaseServiceRef } from './service/releaseServiceRef';

export const releaseHistoryPlugin = createBackendPlugin({
  pluginId: 'release-history',
  register(env) {
    env.registerInit({
      deps: {
        releaseService: releaseServiceRef,
        httpRouter: coreServices.httpRouter,
        logger: coreServices.logger,
      },
      async init({ releaseService, httpRouter, logger }) {
        httpRouter.use(
          createRouter({ releaseService, logger }),
        );
      },
    });
  },
});
~~~

The service reference above requires a real service factory installed in the production backend. This lesson focuses on injecting implementations; production factories are typically exported from a service/node package or backend package depending on plugin architecture.

With plugin ID **release-history**, the HTTP Router service mounts the router under the prefix:

~~~text
/api/release-history
~~~

The full endpoint is:

~~~text
GET /api/release-history/releases
~~~

### 3.4. Preparing Test Dependencies

Place test utilities and HTTP testing libraries in the backend plugin's `devDependencies`:

~~~sh
yarn workspace @internal/plugin-release-history-backend add --dev @backstage/backend-test-utils supertest msw
~~~

The workspace name must match the actual package name. A Backstage workspace may already have shared packages installed; check existing dependencies before adding duplicates.

## 4. Unit Testing the Router with a Fake Service

Unit tests create a lightweight Express app, mount the router, and invoke routes with **supertest**. There is no need to start a backend instance since the goal here is verifying handlers and responses.

~~~ts
// src/router/createRouter.test.ts
import express from 'express';
import request from 'supertest';
import { mockServices } from '@backstage/backend-test-utils';
import { createRouter } from './createRouter';

describe('createRouter', () => {
  it('returns releases for the requested component', async () => {
    const releaseService = {
      async listReleases({ component }: { component?: string }) {
        return [
          {
            id: 'rel-001',
            component: component ?? 'payments-api',
            version: '1.8.0',
            environment: 'production',
          },
        ];
      },
    };

    const logger = mockServices.logger.mock();
    const app = express();
    app.use(createRouter({ releaseService, logger }));

    const response = await request(app)
      .get('/releases')
      .query({ component: 'payments-api' });

    expect(response.status).toBe(200);
    expect(response.body).toEqual({
      items: [
        {
          id: 'rel-001',
          component: 'payments-api',
          version: '1.8.0',
          environment: 'production',
        },
      ],
    });
  });
});
~~~

**releaseService** in this example is a fake: it has a simple implementation returning in-memory data. The test verifies the HTTP response without depending on databases or external APIs.

### 4.1. Testing Validation

The router must reject mistyped or invalid query parameters before calling the service.

~~~ts
it('rejects repeated component query parameters', async () => {
  const listReleases = jest.fn().mockResolvedValue([]);
  const releaseService = { listReleases };
  const logger = mockServices.logger.mock();
  const app = express();
  app.use(createRouter({ releaseService, logger }));

  const response = await request(app)
    .get('/releases?component=payments-api&component=orders-api');

  expect(response.status).toBe(400);
  expect(response.body).toEqual({ error: 'invalid_component' });
  expect(listReleases).not.toHaveBeenCalled();
});
~~~

The **not.toHaveBeenCalled()** assertion proves the router halts at the boundary and does not pass invalid input to the dependency.

### 4.2. Testing Service Errors

Stub the service to reject so you can verify the router maps errors into safe responses:

~~~ts
it('maps service failure to 503', async () => {
  const releaseService = {
    listReleases: jest.fn().mockRejectedValue(
      new Error('database connection details must stay private'),
    ),
  };
  const logger = mockServices.logger.mock();
  const app = express();
  app.use(createRouter({ releaseService, logger }));

  const response = await request(app).get('/releases');

  expect(response.status).toBe(503);
  expect(response.body).toEqual({
    error: 'release_service_unavailable',
  });
  expect(JSON.stringify(response.body)).not.toContain(
    'database connection details',
  );
  expect(logger.error).toHaveBeenCalled();
});
~~~

Do not assert on exact stack trace strings since they vary by runtime. Verify the response contract, status code, and that the logger was invoked.

## 5. Using Mocks When Interaction Verification Is Needed

Fakes are suitable for verifying outputs. Mocks are suitable when verifying the router passes the right arguments or invokes the service the expected number of times.

Example:

~~~ts
const listReleases = jest.fn().mockResolvedValue([]);
const releaseService = { listReleases };

// Mount the router on an Express app and call GET /releases?component=payments-api

expect(listReleases).toHaveBeenCalledTimes(1);
expect(listReleases).toHaveBeenCalledWith({
  component: 'payments-api',
});
~~~

Do not over-assert on internal method call order. Tests should assert observable behavior from the router's contract; if internal implementation changes without altering HTTP behavior, tests should not fail unnecessarily.

## 6. Testing the Real Plugin with `startTestBackend`

Unit tests do not prove the plugin is properly registered in the backend. A router can pass inside an Express app while the production plugin forgets to declare dependencies, mounts under the wrong prefix, or omits a service factory registration.

**@backstage/backend-test-utils** provides **startTestBackend** to run a backend test harness. The harness includes mocked core services, accepts plugins/modules in **features**, and returns an HTTP server. Use **supertest** to hit the API via the real HTTP router.

### 6.1. Mocking a Custom Service with `createServiceMock`

Backstage provides **createServiceMock** to create a mock factory for a custom **ServiceRef**:

~~~ts
// src/service/releaseServiceMock.ts
import { createServiceMock } from '@backstage/backend-test-utils';
import { releaseServiceRef } from './releaseServiceRef';

export const releaseServiceMock = createServiceMock(
  releaseServiceRef,
  () => ({
    listReleases: jest.fn(),
  }),
);
~~~

In an integration test:

~~~ts
import {
  releaseServiceMock,
} from '../service/releaseServiceMock';
import { startTestBackend } from '@backstage/backend-test-utils';
import request from 'supertest';
import { releaseHistoryPlugin } from '../plugin';

describe('releaseHistoryPlugin', () => {
  it('serves releases through the registered backend router', async () => {
    const service = releaseServiceMock({
      listReleases: jest.fn().mockResolvedValue([
        {
          id: 'rel-001',
          component: 'payments-api',
          version: '1.8.0',
          environment: 'production',
        },
      ]),
    });

    const { server } = await startTestBackend({
      features: [
        releaseHistoryPlugin(),
        service.factory,
      ],
    });

    const response = await request(server)
      .get('/api/release-history/releases')
      .query({ component: 'payments-api' });

    expect(response.status).toBe(200);
    expect(response.body.items).toHaveLength(1);
    expect(service.listReleases).toHaveBeenCalledWith({
      component: 'payments-api',
    });
  });
});
~~~

The mock factory supplies an alternate implementation for the service reference. The plugin and HTTP router still run for real; only the business service is swapped for a mock. This tests wiring and HTTP contracts simultaneously.

If your workspace version does not yet include **createServiceMock**, create a test service factory via **createServiceFactory** with the same **serviceRef**, **deps: {}**, and an implementation returning sample data.

### 6.2. When Do You Need `mockServices`?

**mockServices** provides factories and mocks for core services. Common usages:

| Call | Purpose |
| --- | --- |
| **mockServices.logger.factory()** | Provide a mock/fake logger in the backend harness |
| **mockServices.logger.mock()** | Obtain an object to assert logger methods were called |
| **mockServices.rootConfig.factory({ data })** | Provide test configuration |
| **mockServices.urlReader.mock()** | Verify plugin calls to the URL reader |
| **mockServices.permissions.factory({ result: 'ALLOW' })** | Simulate permission outcomes |
| **mockServices.scheduler()** | Use a controllable mock scheduler in tests |

Example with config and logger:

~~~ts
const mockLogger = mockServices.logger.mock();
const config = mockServices.rootConfig.factory({
  data: {
    releaseHistory: {
      pageSize: 20,
    },
  },
});

const { server } = await startTestBackend({
  features: [
    releaseHistoryPlugin(),
    config,
    mockLogger.factory,
  ],
});
~~~

**startTestBackend** already includes default mocks for several core services. Add overrides only when a test requires non-default values or behavior; registering multiple factories for the same service can cause conflicts or unexpected implementation swaps.

### 6.3. Core Service Mocks vs. Custom Service Mocks

**mockServices** is for Backstage-provided core services. Custom business services such as **ReleaseService** require their own service reference/factory and mocks conforming to that interface.

Do not use a mock logger to replace **ReleaseService**, or swap a database mock to fake business logic. Each mock must sit at the exact boundary the plugin declares in **deps**.

## 7. Testing HTTP Clients and Upstreams with MSW

If the real service calls GitHub, GitLab, or CI/CD APIs, you can keep the real HTTP client and use **Mock Service Worker (MSW)** to intercept network requests.

This is better than mocking internal HTTP client methods because the test still exercises:

- How the client constructs URLs and query strings.
- Authentication headers.
- Serialization and deserialization.
- Status code handling.
- Client-configured timeouts and retry logic.

Example:

~~~ts
import { registerMswTestHooks } from '@backstage/backend-test-utils';
import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';

describe('ReleaseService HTTP client', () => {
  const worker = setupServer();
  registerMswTestHooks(worker);

  it('sends authorization and maps the upstream response', async () => {
    worker.use(
      http.get(
        'https://releases.example.test/api/releases',
        ({ request }) => {
          expect(request.headers.get('authorization')).toBe(
            'Bearer test-token',
          );

          return HttpResponse.json({
            items: [
              {
                id: 'rel-001',
                component: 'payments-api',
                version: '1.8.0',
                environment: 'production',
              },
            ],
          });
        },
      ),
    );

    // Initialize ReleaseService with the real HTTP client and test config.
    // Call listReleases() and assert the mapped output.
  });
});
~~~

**registerMswTestHooks** manages starting/stopping the server and resetting handlers along Jest's lifecycle. Backstage configures MSW to reject requests that do not match a mock rule, preventing tests from accidentally calling production systems.

Write dedicated handlers for:

- HTTP 200 with a valid response.
- HTTP 401/403 from upstream.
- HTTP 404 when the resource does not exist.
- HTTP 429 on rate limiting.
- HTTP 500/503.
- Network errors or timeouts.
- Malformed JSON responses violating the schema.

MSW mocks at the network boundary. Do not also mock **ReleaseService** when the goal is to test that service's HTTP client.

## 8. Authentication and Authorization in Router Tests

Backstage backend routers are typically mounted via the HTTP Router service, where authentication middleware applies according to policy. Testing an Express router directly skips this middleware; integration tests through **startTestBackend** exercise HTTP wiring.

Distinguish:

- **Authentication:** who or which service does the request represent?
- **Authorization:** what actions is that identity allowed to perform?

Tests should cover:

| Case | What to Verify |
| --- | --- |
| Missing credentials | Request rejected if route requires authentication |
| Valid user credentials | Route receives the proper user identity |
| Valid service credentials | Route accepts or rejects per policy |
| Unauthorized user | HTTP 403 or response per permission contract |
| Authorized user | Request is processed |
| Invalid credentials | HTTP 401 |

The test backend harness provides mocks for **auth**, **httpAuth**, **userInfo**, and **permissions**. Override these mocks when controlling credentials or permission outcomes. For permission tests, **mockServices.permissions.factory({ result: 'DENY' })** and **ALLOW** verify both policy branches; ensure the plugin actually calls the permission service along the tested path.

Important note: **mockServices.httpAuth** defaults to treating requests without a credential header as coming from a mock user principal. Thus, a headerless request in the test harness neither proves a route is public nor proves middleware rejected an anonymous caller. To test missing-identity scenarios, override **defaultCredentials** with the none-principal fixture for your Backstage version or provide an **httpAuth** mock returning a no-credentials case. The resulting status depends on the route's auth policy.

To test user/service callers, use token fixtures generated by **mockCredentials.user.token(...)** or **mockCredentials.service.token(...)** and pass them in the `Authorization` header:

~~~ts
import { mockCredentials } from '@backstage/backend-test-utils';

const token = mockCredentials.user.token('user:default/guest');
const response = await request(server)
  .get('/api/release-history/releases')
  .set('Authorization', 'Bearer ' + token);
~~~

If an endpoint is intentionally public, tests must verify that only that endpoint allows anonymous access.

Never disable authentication in production merely to make tests easier to run. If a route has a public auth policy, tests must verify the policy exposes only the intended path and leaks no internal data.

## 9. Testing Database Dependencies

If the router calls a service executing SQL queries, a fake service verifies only HTTP behavior and result mapping. It does not check SQL queries, transactions, migrations, or differences across database engines.

Backstage provides **TestDatabases** in **@backstage/backend-test-utils** to provision temporary databases, including real engines via Testcontainers:

~~~ts
import {
  TestDatabases,
  type TestDatabaseId,
} from '@backstage/backend-test-utils';

describe('ReleaseHistoryStore', () => {
  const databases = TestDatabases.create({
    ids: ['POSTGRES_18', 'SQLITE_3'],
  });

  it.each(databases.eachSupportedId())(
    'works with %s',
    async (databaseId: TestDatabaseId) => {
      const knex = await databases.init(databaseId);
      const store = new ReleaseHistoryStore(knex);

      await store.runMigrations();
      await store.insert({
        id: 'rel-001',
        component: 'payments-api',
        version: '1.8.0',
        environment: 'production',
      });

      await expect(
        store.listReleases({ component: 'payments-api' }),
      ).resolves.toHaveLength(1);
    },
  );
});
~~~

The example assumes the store implements the corresponding methods and migrations. Adjust the database ID list to engines your plugin actually supports. **TestDatabases.create** should be called once inside the test file's **describe** block; each test obtains an isolated logical database via **init**, avoiding unnecessary physical containers.

When testing a router alongside a real database, configure the backend test harness with a database service factory backed by a test database. Keep dedicated store tests for detailed SQL checks and router integration tests for HTTP contracts; do not force every router test to spin up database containers.

## 10. Testing Schedulers and Background Tasks Triggered by Routers

Some routers do not execute work synchronously; instead, they enqueue jobs or schedule tasks. In such cases, verify both the HTTP response and that the task is registered properly.

**mockServices.scheduler** can trigger tasks in tests:

~~~ts
const scheduler = mockServices.scheduler();

const { server } = await startTestBackend({
  features: [
    releaseHistoryPlugin(),
    scheduler.factory(),
  ],
});

// Call endpoint that creates the task via supertest.
// Then trigger the task by its registered task ID:
await scheduler.triggerTask('release-history-sync');

// Verify updated state or data.
~~~

The default mock scheduler may run tasks upon backend startup unless configured as manual or given an initial delay. When tests need precise execution timing, configure tasks and use a specialized mock scheduler so tests do not depend on timing.

Do not use long **setTimeout** delays to wait on workers in tests. Use promises, mock schedulers, deferred signals, or short-timeout polling with explicit conditions.

## 11. Verifying Response Contracts

A stable endpoint requires a clear contract covering status codes, content types, JSON shapes, and error codes.

Example contract:

| Scenario | HTTP Status | Body |
| --- | --- | --- |
| Success | 200 | `{ items: [...] }` |
| Invalid query | 400 | `{ error: 'invalid_component' }` |
| Unauthenticated | 401 | Error response per Backstage middleware |
| Insufficient permissions | 403 | Error response per permission policy |
| Not found | 404 | `{ error: 'release_not_found' }` |
| Upstream unavailable | 503 | `{ error: 'release_service_unavailable' }` |

Do not assert only status `200`. Check body contents, required fields, data types, required headers, and that the service received the expected inputs.

If the plugin publishes an OpenAPI schema, add contract validation to catch responses drifting from the schema. Contract tests should target public APIs; avoid coupling tests to internal service object layouts.

## 12. Test Suite Organization and Cleanup

A well-structured test suite must be isolated, runnable individually, and independent of execution order:

- Create fresh fake data in each test.
- Do not share mutable mocks across tests without resetting.
- Use **jest.clearAllMocks()** or create new mocks per test as appropriate.
- Reset MSW handlers via **registerMswTestHooks**.
- Do not bind to fixed ports when **supertest** can accept the server directly.
- Never call live APIs or production databases.
- Clean up timers, listeners, workers, and connections created by tests.
- Do not let tests depend on plugin registration order or task execution timing.
- Use domain-descriptive fixture names instead of hard-to-read random values.

**startTestBackend** manages the test backend harness; tests that allocate custom resources such as database containers or workers must still clean them up. Never ignore cleanup failures, as they can affect subsequent tests.

## 13. Recommended Testing Matrix

| Layer | Real Components | Mocked Components | Tools |
| --- | --- | --- | --- |
| Router unit | Express router | `ReleaseService` fake/mock, logger mock | Jest, Express, supertest |
| Plugin integration | Plugin, HTTP Router, routes | Custom service mock, core mock services | `startTestBackend`, supertest |
| HTTP client | Client and serialization | Remote server responses | MSW |
| Service/database | Store, SQL, migrations | Ephemeral database | `TestDatabases`, Testcontainers |
| Authorization | HTTP middleware and permission flow | User/service credentials, permission decisions | Backend test harness, mock services |
| Scheduler | Plugin task registration | Scheduler clock/trigger | `mockServices.scheduler` |

You do not need to run the entire matrix in every single test. Pick the layer that catches errors at the lowest cost; add integration tests at key boundaries.

## 14. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Router unit test passes but real endpoint returns 404 | Plugin did not mount router or URL lacks prefix | Test with `startTestBackend`, verify plugin ID and `httpRouter.use` |
| Backend test fails to start | Missing service factory for custom `ServiceRef` | Register mock factory or production default factory |
| Mock service never called | Plugin injects a different reference or test uses wrong factory | Check `deps`, service ID, and factories in `features` |
| `startTestBackend` reports duplicate service | Multiple factories registered for the same `ServiceRef` | Provide only one factory override for that service |
| Test returns 401 | HTTP auth middleware requires credentials | Configure mock auth properly and check auth policy |
| Test returns 403 | Permission mock denies or user lacks permissions | Inspect permission request and test both allow/deny |
| MSW reports unhandled request | URL/method does not match handler | Verify base URL, path, query, and method |
| Test accidentally hits real network | `registerMswTestHooks` missing or wrong URL mocked | Register hooks and fail on unmatched requests |
| Flaky test responses | Shared mutable mock state or async task timing | Reset mocks and control scheduler/promises explicitly |
| Database test fails in CI | Docker/Testcontainers unavailable or unsupported dialect | Verify Docker availability and test only supported engines |
| Test hangs after completion | Unclosed server, timer, worker, or connection | Add cleanup and inspect open handles |
| Service call assertion fails | Router passes different object or query parsed unexpectedly | Assert boundary inputs and inspect request fixtures |

### Diagnostic Workflow

1. Run router unit tests in isolation to verify handlers.
2. Run integration tests with `startTestBackend` to verify wiring.
3. Verify the `features` list includes the plugin and correct service factories.
4. Confirm the request URL includes **/api/<pluginId>**.
5. Inspect mock call history to verify the router called its dependencies.
6. Check MSW handlers if the service performs outbound HTTP requests.
7. Check auth and permission mocks if receiving 401/403.
8. Run database tests separately if the issue lies in SQL/migrations.
9. Check for open handles when the test runner exits.

## 15. Hands-On Exercise

**Scenario:** The **release-history** backend plugin of DEVOPS_BACKSTAGE provides **GET /releases**. The router accepts a **component** query parameter, calls a service to fetch release data, and returns **{ items: [...] }**. The service can query PostgreSQL and call a CI/CD API to enrich deployment status.

**Requirements:**

1. Define the `ReleaseService` interface and service reference.
2. Separate `createRouter` from the plugin factory.
3. Write a fake service to test success responses.
4. Write a mock service to verify the router passes the right `component`.
5. Verify repeated or mistyped queries return HTTP 400 without calling the service.
6. Verify service rejections return HTTP 503 with a stable error code and no leaked exceptions.
7. Use `createServiceMock` to swap the custom service inside `startTestBackend`.
8. Call `/api/release-history/releases` using `supertest`.
9. Mock core logger/config using `mockServices` where needed.
10. Use MSW to intercept the CI/CD API and test `Authorization` headers along with 200, 401, 429, and 503 responses.
11. Test the store using `TestDatabases` across supported database engines.
12. If the router registers a scheduled task, use the mock scheduler to trigger it and verify results.
13. Test auth/permission allow and deny branches.
14. Ensure tests send no real network requests, touch no production databases, and leave no open resources.

**Completion criteria:** Router unit tests and backend integration tests pass; mocks are bound to the right service reference; HTTP contracts are stable; upstreams are mocked at the network boundary; database tests run on supported engines; tests run standalone and remain order-independent.

## 16. Pre-Merge Checklist

- [ ] Router is extracted into a factory receiving dependencies via options.
- [ ] Service interface accurately captures the business contract.
- [ ] Unit tests use fakes/mocks aligned with test goals.
- [ ] Tests never mock the router under test.
- [ ] Validation executes before calling services.
- [ ] Success responses return the proper status and JSON schema.
- [ ] Error responses do not leak exceptions or secrets.
- [ ] Service call assertions exist when part of the contract.
- [ ] At least one integration test uses `startTestBackend`.
- [ ] Custom service mocks are registered against the exact `ServiceRef`.
- [ ] Core services are overridden via `mockServices` as needed.
- [ ] Real HTTP clients are tested via MSW.
- [ ] Unmatched network requests are blocked.
- [ ] Authentication and authorization have allow/deny tests.
- [ ] SQL/migrations are tested with ephemeral databases on supported engines.
- [ ] Schedulers are controlled directly without relying on long sleeps.
- [ ] Tests creating resources clean them up.
- [ ] No tokens, secrets, or production data exist in fixtures.
- [ ] Tests run independently and in any order.

## 17. Key Takeaways

Testing backend routers requires selecting test doubles at the right boundaries. Fake services verify responses and routing logic; mocks verify calls and arguments; MSW keeps the real HTTP client while replacing remote servers; `TestDatabases` verifies SQL on real engines. With the Backstage backend system, `startTestBackend` runs the plugin in a harness with mocked core services, while custom services are swapped via `ServiceRef` and factories or `createServiceMock`. Combining router unit tests with `supertest` integration tests verifies both handlers and plugin wiring without relying on production systems. This ensures integration APIs in DEVOPS_BACKSTAGE maintain stable contracts, handle errors safely, and run repeatably.

## References

- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/)
- [Backstage — Backend Services](https://backstage.io/docs/backend-system/architecture/services/)
- [Backstage — HTTP Router Service](https://backstage.io/docs/backend-system/core-services/http-router/)
- [Backstage — mockServices API](https://backstage.io/api/stable/variables/_backstage_backend-test-utils.index.mockServices.html)
- [Backstage — createServiceMock API](https://backstage.io/api/stable/functions/_backstage_backend-test-utils.index.createServiceMock.html)
- [Backstage — TestDatabases API](https://backstage.io/api/stable/classes/_backstage_backend-test-utils.index.TestDatabases.html)
- [MSW — Mock Service Worker](https://mswjs.io/docs/)
- [Jest — Mock Functions](https://jestjs.io/docs/mock-functions)
- [Supertest](https://github.com/ladjs/supertest)
