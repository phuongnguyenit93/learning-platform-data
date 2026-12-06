# Running Package-Scoped Tests and Essential Integration Tests

> **Module:** DEVOPS_BACKSTAGE  
> **Chapter:** CI/CD Integration  
> **Objective:** Design a testing workflow tailored to Backstage's Yarn workspaces structure. This lesson guides running tests per package and change scope, selecting appropriate unit/integration/E2E tests, testing databases and external services, and wiring these steps into CI to catch defects before merging and releasing the portal.

## 1. Why Is Package-Scoped Testing Needed?

Backstage is typically structured as a monorepo containing a frontend app, backend app, plugins, backend modules, shared libraries, and configuration packages. A small change in one plugin can affect other packages through dependencies, extension points, or service contracts.

Running the entire test suite after editing a single file slows down the feedback loop. Running only a single test file can miss regressions in dependent packages or integration boundaries. Test scope should be chosen based on risk:

- While developing a function or component, run the directly related tests.
- When changing a package, run all tests in that package.
- When changing a public API, extension point, or shared dependency, test affected consumer packages.
- Before merging, run a CI pipeline covering lint, type-check, tests, build, and configuration checks.
- Before a release or when changing database/auth/networking, run additional required integration and E2E tests.

Backstage CLI provides **repo test** to orchestrate tests across the monorepo and **package test** to run tests per a package's configuration. Using the right commands keeps Jest setup, test discovery, and watch/CI behavior consistent across packages.

## 2. Distinguishing Testing Layers

Not every test needs to boot the entire Backstage backend or call real external systems. Choose the test layer according to the contract being verified:

| Layer | Scope | Used to Verify | Cost |
| --- | --- | --- | --- |
| Unit test | A single function, class, or component | Logic, error branches, mapping, validation | Low |
| Package test | All tests within one package | Internal package behavior and local regressions | Low to medium |
| Integration test | Multiple components across real interfaces | Router + service, migration + database, plugin + core services | Medium |
| Contract test | Producer/consumer of an API or schema | Request/response, compatibility, OpenAPI | Medium |
| End-to-end test | Portal running as a real user | Sign-in, navigation, plugin interaction, cross-system workflows | High |
| Post-deploy smoke test | Deployed instance | Readiness, primary routes, dependency connectivity | Low, but requires an environment |

A test with "integration" in its name does not necessarily require booting a production-like environment. For instance, using `startTestBackend` with mock services is an integration test for a backend plugin because it runs through the backend harness, HTTP router, and real requests. Database tests against real PostgreSQL additionally verify dialect behavior, migrations, and transactions.

## 3. Identifying Packages and Dependencies Before Testing

In a Backstage monorepo, packages are typically named like:

~~~text
packages/
  app/
  backend/
plugins/
  catalog/
    package.json
  catalog-backend/
    package.json
  catalog-backend-module-example/
    package.json
  example-plugin/
    package.json
~~~

The actual workspace name is declared in the package's `package.json`. Do not infer the workspace name solely from the folder name; read the `name` field.

Example:

~~~json
{
  "name": "@internal/plugin-catalog-backend-module-metadata-rules",
  "scripts": {
    "test": "backstage-cli package test",
    "lint": "backstage-cli package lint",
    "build": "backstage-cli package build"
  }
}
~~~

A change in `plugin-catalog-backend-module-metadata-rules` can impact the backend package installing the module, node packages containing extension points, and packages sharing models. When modifying a public API, test consumers and compatibility rather than only testing the package producing that API.

## 4. Standardizing Package Test Scripts

Backstage CLI provides a default Jest configuration for packages. Test files are usually placed under `src` with the `.test.` infix, such as `ComponentMetadataProcessor.test.ts`.

Example package scripts:

~~~json
{
  "scripts": {
    "test": "backstage-cli package test",
    "test:watch": "backstage-cli package test --watch",
    "lint": "backstage-cli package lint",
    "build": "backstage-cli package build"
  }
}
~~~

In the root `package.json`, the `test` script normally points to `backstage-cli repo test`:

~~~json
{
  "scripts": {
    "test": "backstage-cli repo test"
  }
}
~~~

When every package follows this convention, the root CLI can group packages with test scripts into a grouped configuration to orchestrate execution. Avoid creating unnecessary custom Jest configs per package as this causes execution differences between local machines and CI.

If a repository uses a custom test runner or script, preserve repository conventions and verify the exact command from `package.json` before putting it into a pipeline.

## 5. Running a Single Test File During Development

When working on a specific test or behavior, pass the test file path to `repo test`:

~~~bash
yarn backstage-cli repo test plugins/catalog-backend-module-metadata-rules/src/ComponentMetadataProcessor.test.ts
~~~

Jest options can be passed after the command:

~~~bash
yarn backstage-cli repo test plugins/catalog-backend-module-metadata-rules/src/ComponentMetadataProcessor.test.ts --runInBand
~~~

`--runInBand` is useful for diagnosing order-dependent failures or resource constraints. Do not enable it by default for the entire suite if tests can safely run in parallel.

Notes:

- Run from the repository root so the CLI locates workspace configurations properly.
- Use root-relative paths so commands are portable in CI.
- Do not place tests inside build output directories.
- Test names should describe the behavior being verified.
- If a test depends on time, randomness, or global state, fix the root cause instead of re-running until it passes.

## 6. Running All Tests for One Package

Two common approaches exist depending on package scripts and Yarn version:

~~~bash
# From the repository root, invoke the workspace's test script
yarn workspace @internal/plugin-catalog-backend-module-metadata-rules test

# Or navigate into the package directory and run CLI package test
cd plugins/catalog-backend-module-metadata-rules
yarn backstage-cli package test
~~~

The `package test` command uses Backstage CLI's default Jest configuration and forwards unrecognized flags to Jest. `NODE_ENV` is set to `test` during execution.

Example running without watch mode:

~~~bash
yarn workspace @internal/plugin-catalog-backend-module-metadata-rules test --runInBand
~~~

If a package does not declare a test script, run `yarn backstage-cli package test` directly inside the workspace or add the script per project convention. The workspace name in the command must match the package's `name` field.

## 7. Running Affected Packages in the Monorepo

`repo test` supports `--since <ref>` to run tests only for packages changed since a Git ref:

~~~bash
yarn backstage-cli repo test --since origin/main
~~~

This command is useful in pull requests once CI has fetched the comparison ref. Ensure `origin/main` exists in the checkout and points to the PR's correct base branch. With shallow checkouts, pipelines may need to fetch additional history or the base ref.

A success cache can be used to skip unchanged packages that already passed in a previous run:

~~~bash
yarn backstage-cli repo test --since origin/main --success-cache
~~~

The CLI's default cache resides in `node_modules/.cache/backstage-cli`. A custom directory can be specified:

~~~bash
yarn backstage-cli repo test --success-cache --success-cache-dir .cache/backstage-tests
~~~

Do not rely on the success cache as proof tests ran if the cache key does not capture all relevant inputs. When changing Node versions, lockfiles, Jest configs, shared test setups, or environment variables, clear the cache or run the full suite.

## 8. Distinguishing Changed Packages and Impacted Packages

Packages with modified files are not necessarily the entire impacted scope. For example:

- Modifying private implementation inside a backend plugin typically affects only that package directly.
- Modifying types/interfaces in a `-node` package can affect multiple plugins and backend modules importing it.
- Modifying shared configs, test helpers, or entity models can have broader impact beyond the changed file list.
- Modifying the `app` package can affect frontend builds and portal E2E tests.

Use `--since` to narrow the initial scope, then add tests for relevant consumers or boundaries. For public API changes, test the producer and at least one real consumer.

| Change Type | Recommended Test Scope |
| --- | --- |
| Unexported private helper | Test file and owning package |
| Internal backend route | Backend plugin package + HTTP integration tests |
| Public service interface | Interface-providing package + consumer packages |
| Database migration | Service unit tests + database integration tests on production dialect |
| Config schema | Config validation + plugin initialization tests |
| Permission policy | Permission unit tests + 401/403/allow endpoint integration tests |
| Frontend route or page | Frontend package + build + core route E2E |
| Shared Backstage API package | Changed package + selected consumers + full type check |

## 9. What Should Unit Tests and Package Tests Verify?

Unit tests should focus on pure logic without spinning up unnecessary infrastructure. For example, a CI/CD status mapping function:

~~~typescript
type ExternalBuildStatus =
  | 'queued'
  | 'in_progress'
  | 'completed';

type PortalBuildStatus =
  | 'pending'
  | 'running'
  | 'succeeded'
  | 'failed';

export function mapBuildStatus(
  status: ExternalBuildStatus,
  conclusion?: 'success' | 'failure' | 'cancelled',
): PortalBuildStatus {
  if (status === 'queued') {
    return 'pending';
  }

  if (status === 'in_progress') {
    return 'running';
  }

  if (conclusion === 'success') {
    return 'succeeded';
  }

  return 'failed';
}
~~~

Test success and edge cases:

~~~typescript
describe('mapBuildStatus', () => {
  it('maps a queued build to pending', () => {
    expect(mapBuildStatus('queued')).toBe('pending');
  });

  it('maps an active build to running', () => {
    expect(mapBuildStatus('in_progress')).toBe('running');
  });

  it('maps a completed successful build to succeeded', () => {
    expect(mapBuildStatus('completed', 'success')).toBe('succeeded');
  });

  it('maps a failed or cancelled completion to failed', () => {
    expect(mapBuildStatus('completed', 'cancelled')).toBe('failed');
  });
});
~~~

In real applications, if `cancelled` must be distinguished from `failed`, add a separate domain status rather than collapsing both states. Tests must reflect the product contract.

Package tests should cover:

- Public export behavior.
- Valid and invalid inputs.
- Dependency errors.
- Default values and configurations.
- Idempotency/retry rules if the package processes events.
- Serialization and response mapping.
- Regressions for previously encountered bugs.

Do not write tests that merely mirror implementation line by line; verify outcomes meaningful to callers.

## 10. Integration Testing Backend Plugins with the Test Backend Harness

For New Backend System backend plugins, `@backstage/backend-test-utils` provides `startTestBackend`. It boots a backend harness with mock core services, accepts the plugins/modules under test, and returns an HTTP server for Supertest route requests.

~~~typescript
import {
  mockServices,
  startTestBackend,
} from '@backstage/backend-test-utils';
import request from 'supertest';

import { deploymentPlugin } from './plugin';

describe('deployment plugin integration', () => {
  it('serves the deployment health route', async () => {
    const { server } = await startTestBackend({
      features: [
        deploymentPlugin(),
        mockServices.logger.factory(),
      ],
    });

    const response = await request(server)
      .get('/api/deployment/health');

    expect(response.status).toBe(200);
    expect(response.body).toEqual({ status: 'ok' });
  });
});
~~~

This is an integration test because requests pass through the backend harness, plugin registration, HTTP router, and handler. Mock services keep dependencies controlled without running full external systems.

Use `mockServices.<service>.mock()` when needing to assert calls or supply fake implementations. Use `.factory()` when only a default mock service is needed. If a plugin has extension points or module registrations, include those modules in `features` to verify wiring.

## 11. Testing with Fake Services vs. Real Services

Choose mocks or real services based on the question being tested:

| Dependency | Use Mock/Fake When | Use Real Service When |
| --- | --- | --- |
| Logger | Verifying logged messages/context | Rarely needed in plugin tests |
| Config | Testing different config branches | Testing config schema and config merging |
| Database | Testing dialect-independent logic | Testing queries, migrations, transactions, and constraints |
| HTTP client/upstream | Testing error/response mapping | Testing integration in a sandbox environment |
| Permission service | Testing allow/deny branches | Testing wiring and policy integration |
| Scheduler | Testing task registration/callbacks | Testing multi-instance scheduler coordination |
| Catalog API | Testing services processing entities | Testing queries/permissions on the backend harness |

Mock services do not prove database migrations execute cleanly or HTTP contracts match upstream systems. Conversely, testing every input branch against a real database is slow and harder to diagnose.

A solid test suite spans multiple layers: unit tests with fakes, integration tests with appropriate services, and targeted contract/smoke tests against real dependencies in isolated environments.

## 12. Testing External HTTP Calls with MSW

Backstage plugins often call GitHub, GitLab, Kubernetes, Argo CD, or internal systems. Do not let tests call the Internet or real production APIs. Use Mock Service Worker (MSW) to intercept HTTP requests at the network boundary while exercising the plugin's real HTTP client.

~~~typescript
import { registerMswTestHooks } from '@backstage/backend-test-utils';
import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';

const worker = setupServer();

registerMswTestHooks(worker);

describe('CI provider client', () => {
  it('reads a workflow run from the provider', async () => {
    worker.use(
      http.get(
        'https://ci.example.com/api/runs/42',
        ({ request }) => {
          expect(request.headers.get('authorization'))
            .toBe('Bearer test-token');

          return HttpResponse.json({
            id: 42,
            status: 'completed',
            conclusion: 'success',
          });
        },
      ),
    );

    const result = await ciProvider.getRun(42);

    expect(result.status).toBe('succeeded');
  });
});
~~~

`registerMswTestHooks` sets up and tears down MSW with the Jest lifecycle; Backstage configuration can reject unmatched requests. This prevents tests from accidentally hitting real APIs when a mock is missing.

Write handlers for:

- 200 with valid payloads.
- 401/403 when credentials are wrong or permissions are missing.
- 404 when resources do not exist.
- 429 with `Retry-After`.
- 5xx and timeouts.
- Malformed schemas or missing fields.
- Pagination, duplicate events, and delayed responses.

Do not mock internal methods of the HTTP client if the goal is to verify actual requests, headers, URLs, and response parsing.

## 13. Database Integration Tests with TestDatabases

`@backstage/backend-test-utils` provides `TestDatabases` to run tests against real database engines, typically via Testcontainers/Docker. The same test can run against SQLite, PostgreSQL, or MySQL if the plugin declares support for those dialects.

~~~typescript
import {
  TestDatabases,
  type TestDatabaseId,
} from '@backstage/backend-test-utils';

describe('DeploymentStore', () => {
  const databases = TestDatabases.create({
    ids: ['SQLITE_3', 'POSTGRES_18'],
  });

  async function createSubject(databaseId: TestDatabaseId) {
    const knex = await databases.init(databaseId);
    const store = new DeploymentStore({ database: knex });

    await store.runMigrations();

    return { knex, store };
  }

  it.each(databases.eachSupportedId())(
    'persists a request on %s',
    async databaseId => {
      const { store } = await createSubject(databaseId);

      await store.create({
        id: 'deployment-42',
        componentRef: 'component:default/payments-api',
        environment: 'staging',
      });

      await expect(store.get('deployment-42'))
        .resolves.toMatchObject({
          id: 'deployment-42',
          environment: 'staging',
        });
    },
  );
});
~~~

Database IDs in the example are illustrative; choose the exact IDs supported by your Backstage version and package. Create one `TestDatabases` instance per test file/describe scope per API guidance; do not spin up a separate physical container per test case when a database instance can be reused.

When running locally, database tests usually run only SQLite for fast feedback. When `CI` is set, `TestDatabases` can execute all declared engines. Testcontainers requires Docker or a compatible container runtime.

## 14. Running Integration Tests with CI-Provided Databases

If CI does not permit Docker/Testcontainers, `TestDatabases` supports connection strings from environment variables. Names documented by Backstage include:

~~~bash
BACKSTAGE_TEST_DATABASE_POSTGRES17_CONNECTION_STRING
BACKSTAGE_TEST_DATABASE_POSTGRES13_CONNECTION_STRING
BACKSTAGE_TEST_DATABASE_MYSQL8_CONNECTION_STRING
~~~

Engine names and versions must match the package version in use. A dedicated database service can be provisioned for the CI job, and its connection string passed via runner secrets/environment.

Only use dedicated, disposable test databases containing no real data. Never apply durability-reducing settings or disable `fsync` on shared or production databases. If CI uses a dedicated PostgreSQL service, durability optimizations should only follow Backstage guidance and apply exclusively to disposable test-only instances.

After each test, clean up records/schemas/containers using the test harness's management API. Never let tests depend on execution order or leftover data from previous runs.

## 15. Testing Modules and Service Factories

A backend module can register a service factory or extend a plugin via an extension point. Unit tests for individual functions do not verify whether a module registers dependencies and factories properly.

Use `startTestBackend` to boot a feature set with the plugin and module; use `ServiceFactoryTester` when only needing to test a service factory in an isolated context:

~~~typescript
import {
  mockServices,
  ServiceFactoryTester,
} from '@backstage/backend-test-utils';

import { deploymentSummaryServiceFactory } from './deploymentSummaryService';

describe('deploymentSummaryServiceFactory', () => {
  it('reads the configured refresh interval', async () => {
    const tester = ServiceFactoryTester.from(
      deploymentSummaryServiceFactory,
      {
        dependencies: [
          mockServices.rootConfig.factory({
            data: {
              deployment: {
                refreshIntervalMinutes: 15,
              },
            },
          }),
        ],
      },
    );

    const service = await tester.get('deployment');

    expect(service.getRefreshIntervalMinutes()).toBe(15);
  });
});
~~~

Use the test backend harness when verifying plugin/module registration, extension points, HTTP routers, or lifecycle. Use `ServiceFactoryTester` for small factories to test dependency injection and initialization without spinning up an HTTP server.

## 16. Frontend Integration and End-to-End Tests

Frontend packages can test components/pages with React Testing Library, mock APIs at the network boundary, or test routers inside an app test harness. These tests should verify user behavior:

- Components render loading/error/empty states accurately.
- Actions are disabled when users lack permissions.
- Clicking links navigates to the right routes.
- API responses render according to contract.
- Form validation blocks invalid inputs.

E2E tests use Playwright to run the application in a real browser and verify cross-frontend/backend flows. In template-generated Backstage apps, the Playwright configuration may provide a `test:e2e` script:

~~~bash
yarn test:e2e
~~~

E2E tests should focus on high-value flows like sign-in, Catalog navigation, template creation, viewing TechDocs, or submitting deployment requests. Do not turn every validation branch into an E2E test as it makes the suite slow and brittle.

Use test accounts, seed data, and mock/sandbox integrations. Never use personal accounts or production credentials in browser automation.

## 17. Running Lint, Type Check, and Build Alongside Tests

Passing tests do not guarantee packages build or the backend starts. Backstage CI typically validates multiple layers:

~~~bash
# Lint the entire repository
yarn backstage-cli repo lint

# Full type check, without relying on incremental cache
yarn tsc:full

# Test all packages
yarn backstage-cli repo test

# Detect deprecated APIs
yarn backstage-cli repo list-deprecations

# Build all packages and backend bundle
yarn build:all

# Validate default and production configs
yarn backstage-cli config:check --lax --strict --config app-config.yaml --config app-config.production.yaml
~~~

`tsc:full` performs stricter type checking than normal incremental commands. `build:all` catches packaging/import issues that type checking may miss.

Config check uses `--lax` to permit unresolved environment variables in CI when production secrets are absent; `--strict` still validates structure against the config schema. Pass all config files used in production.

Docker build can run after `build:all`:

~~~bash
yarn build-image
~~~

This step is costlier; many teams run it on the main branch or release workflows rather than every pull request.

## 18. Organizing CI Pipelines by Check Layer

A pull request pipeline can be divided into stages:

~~~mermaid
flowchart TD
  PR["Pull request"]
  Install["Install immutable dependencies"]
  Fast["Lint + type check + config check"]
  Unit["Package / changed-package tests"]
  Integration["Backend + DB + remote-service integration"]
  Build["Build all packages"]
  E2E["Selected Playwright E2E"]
  Gate{"All required checks pass?"}
  Merge["Allow merge"]
  Block["Block merge and report failures"]

  PR --> Install --> Fast --> Unit --> Integration --> Build --> E2E --> Gate
  Gate -->|Yes| Merge
  Gate -->|No| Block
~~~

Not every heavy test must run on every PR. You can design:

- **PR fast lane:** lint, type-check, changed package tests, config check.
- **PR integration lane:** integration tests for packages with changes to DB/auth/API/permissions.
- **Main branch:** full repo tests, build all, image build.
- **Nightly/release:** full database matrix, E2E suite, smoke tests, and vulnerability scans.

Branch protection must require the right status checks. A job skipped due to path filters must never be mistakenly treated as verified if the change still impacts consumers.

## 19. GitHub Actions Example for Backstage

The sample workflow below installs dependencies once and runs required checks on pull requests and the main branch. Adjust Node/Yarn according to your repository's `package.json`, `.yarnrc.yml`, and Backstage version.

~~~yaml
name: Backstage CI

on:
  pull_request:
  push:
    branches:
      - main

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    env:
      CI: 'true'
      NODE_OPTIONS: '--max-old-space-size=8192'

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Node
        uses: actions/setup-node@v4
        with:
          node-version: 24
          cache: yarn

      - name: Enable Corepack
        run: corepack enable

      - name: Install dependencies
        run: yarn install --immutable

      - name: Lint
        run: yarn backstage-cli repo lint

      - name: Type check
        run: yarn tsc:full

      - name: Check deprecated APIs
        run: yarn backstage-cli repo list-deprecations

      - name: Test
        run: yarn backstage-cli repo test

      - name: Build
        run: yarn build:all

      - name: Validate configuration
        run: yarn backstage-cli config:check --lax --strict --config app-config.yaml --config app-config.production.yaml
~~~

Key points to note:

- `CI=true` runs tests without watch mode and selects deterministic CI behavior.
- `NODE_OPTIONS` increases heap memory for TypeScript and bundling in large monorepos.
- `yarn install --immutable` ensures the lockfile is not silently mutated in CI.
- Production configuration should exist in the repository as a secret-free structure; secret values are still resolved from the environment.
- Add Docker build after `build:all` if image verification is desired on PRs.
- Add `test:e2e` in a separate job if the workflow has browser dependencies and a suitable test environment.

## 20. Example of Running PR-Scoped Tests

For large repositories, a fast job can test changed packages:

~~~yaml
- name: Test changed packages
  run: yarn backstage-cli repo test --since origin/main
~~~

Before this step, fetch the base branch so the ref is available:

~~~yaml
- name: Checkout full history
  uses: actions/checkout@v4
  with:
    fetch-depth: 0
~~~

If using `success-cache`, the cache key must incorporate inputs affecting test outcomes such as lockfile, Node version, test configs, and sources. Never cache test results across a dependency or test environment change without invalidation.

For public API changes, add a consumer test job or run the full suite. Changed-package selection optimizes time, but does not replace dependency graph analysis and compatibility risk assessment.

## 21. Caching Dependencies and Artifacts Properly

CI caches can reduce Yarn installation and build times, but caches must never alter test outcomes.

| Data | Cache? | Key Should Be Based On |
| --- | --- | --- |
| Yarn download cache | Yes | OS + Node/Yarn + lockfile |
| node_modules | Possible, depending on CI and install strategy | OS + Node + lockfile |
| Backstage CLI success cache | Yes | Source/ref + lockfile + test config |
| Build output | Only when pipeline controls dependencies | Source + lockfile + build config |
| Docker layer cache | Yes | Dockerfile + build context/dependencies |
| Test database data | Do not reuse across independent jobs | Create fresh or reset explicitly |
| Test reports/coverage | Store as artifacts for inspection | Run ID/commit SHA |

Do not cache database volumes across PR test runs if tests do not guarantee isolation. Never download build artifacts from another branch without verifying commit SHA and dependency lockfile.

## 22. Coverage, Test Reports, and Quality Gates

Coverage helps locate under-tested code areas, but a high percentage alone does not prove test quality. A test calling a function without asserting outcomes still increases coverage.

Set coverage targets by package or risk area:

- Business logic and state transitions.
- Authorization/permission decisions.
- Error mapping and retry logic.
- Migrations, transactions, and idempotency.
- Parsers/normalizers for external payloads.
- Timeout, rate-limit, and fallback branches.

Example enabling coverage for a package:

~~~bash
yarn workspace @internal/plugin-deployment-backend test --coverage
~~~

Jest supports exporting coverage reports per package configuration. Save reports as artifacts or send them to a coverage platform if used by the organization. When setting thresholds, start from a maintainable baseline and raise them gradually; never automatically lower thresholds when a PR fails.

Quality gates should prioritize critical behaviors and meaningful regression tests over a single coverage number.

## 23. Keeping Tests Reliable in CI

Tests that pass locally but fail intermittently in CI erode confidence in the pipeline.

Common causes:

- Execution order dependencies or shared state across tests.
- Failing to clean up servers, databases, timers, event listeners, or temporary files.
- Using `sleep` to wait for async tasks instead of waiting on conditions.
- Calling real APIs or using real credentials.
- Depending on timezone, locale, or current clock time.
- Using unseeded random IDs or unstable snapshots.
- Parallel tests writing to shared files/databases.
- Timeouts too low for testcontainers or CI runners.

Remediation:

- Create isolated fixtures and clean up in `afterEach`/`afterAll`.
- Use fake clocks when testing time-dependent logic.
- Use MSW and reject HTTP requests without handlers.
- Create separate databases or schemas per test suite.
- Use unique keys and idempotent setup.
- Await events/promises or conditions with explicit timeouts.
- Re-run flaky tests to investigate root causes rather than masking failures with retries.

## 24. Protecting Secrets and Data in CI

CI may need tokens to download private packages, call sandbox APIs, or push images. Tests should never receive more privileges than required.

- Use read-only tokens for installs and least-privilege tokens for publishing.
- Separate secrets for fork pull requests from secrets for trusted branches.
- Do not print environments, request headers, or full configs to logs.
- Do not use production databases or production APIs for integration tests.
- Use sanitized fixtures, never copies of real user data.
- Revoke short-lived tokens after job completion if supported.
- Scope GitHub Actions permissions per job.
- Never run scripts from untrusted pull requests with write-scoped secrets.

For external services, prefer MSW or sandbox accounts. If a real service must be used, provision a dedicated test environment and restrict data, permissions, quotas, and credential lifetimes.

## 25. Troubleshooting Test and Pipeline Failures

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| repo test only runs partially locally | CLI runs changed tests/watch by default | Set CI=true or specify test scope explicitly |
| CI cannot find base ref | Shallow checkout or base branch not fetched | Fetch base branch and verify ref before --since |
| No tests discovered for package | Missing test script or wrong filename | Add backstage-cli package test, use .test. in filenames |
| Workspace command reports package not found | Wrong workspace name used | Read name field in package's package.json |
| Jest cannot find module | Dependency declared in wrong workspace or bad import path | Check dependencies and package exports |
| Test passes locally but fails in CI | Relies on watch mode, local state, timezone, or environment | Run with CI=true, pin fixtures, and enforce cleanup |
| Integration test hits the Internet | Missing MSW handler | Enable unmatched request rejection and register handlers |
| Database tests only run SQLite | CI not enabled or engines not declared | Set CI=true, declare TestDatabases IDs, and provide Docker/connection strings |
| Testcontainers fails to start | Docker/runtime unavailable | Provision suitable service for CI runner |
| Migration passes SQLite but fails PostgreSQL | SQL/dialect or constraint differences | Run TestDatabases on production dialect |
| Test suite times out during DB cleanup | Too many database instances or slow drops | Reuse TestDatabases per file and adjust concurrency |
| tsc:full runs out of memory | Large monorepo, low default heap | Increase NODE_OPTIONS based on runner memory |
| build:all passes but Docker build fails | Dockerfile needs bundle or missing files | Build before image step, inspect build context |
| Config check reports missing env | CI lacks production secrets | Use --lax --strict and provide structurally valid config |
| Low coverage despite many tests | Tests omit branches or have weak assertions | Add assertions and key error cases |
| Tests flaky when run in parallel | Shared state or race conditions | Isolate fixtures/resources and review concurrency |
| PR is green but release fails | Missing config/build/image/E2E gates | Add gates proportional to release risk |

## 26. Hands-On Exercise: Setting Up CI Testing for a Deployment Plugin

### Scenario

DEVOPS_BACKSTAGE has a package `@internal/plugin-deployment-backend`. The plugin exposes an API to create deployments, persists requests in PostgreSQL, reads status from a CI provider, and uses permissions to protect production deployments.

### Step 1 — Divide Tests by Layer

| Package/Boundary | Required Tests |
| --- | --- |
| plugin-deployment-backend | Unit tests for status mapping, validation, and state transitions |
| Router + service | Integration tests via startTestBackend and Supertest |
| Database store | Migration, unique constraint, and transaction tests on SQLite and PostgreSQL |
| CI provider client | MSW tests for 200/401/403/404/429/5xx/timeout |
| Permission | Allow/deny tests and 403 endpoint responses when unauthorized |
| Frontend deployment page | Component tests for loading/error/success |
| Full portal | Playwright E2E for submitting requests and viewing status |

### Step 2 — Run Fast During Development

~~~bash
# Single test file
yarn backstage-cli repo test plugins/deployment-backend/src/service/DeploymentStore.test.ts

# Entire package
yarn workspace @internal/plugin-deployment-backend test

# Packages changed since main
yarn backstage-cli repo test --since origin/main
~~~

After changing a service interface or extension point, also run affected consumer packages.

### Step 3 — Run Integration Tests

- Boot the plugin with `startTestBackend`.
- Inject mock permission/config/logger services.
- Use Supertest to call real endpoints.
- Use MSW to intercept HTTP calls to the CI provider.
- Use `TestDatabases` to run migrations and queries on SQLite/PostgreSQL.
- Verify tests make no outbound Internet requests when handlers are missing.

### Step 4 — Configure the PR Pipeline

- Install dependencies with `yarn install --immutable`.
- Run lint and full type-check.
- Run changed package tests for fast feedback.
- Run integration tests for the deployment plugin.
- Run config check.
- Run `build:all` before Docker image build.
- Run E2E on a test environment if the PR alters user flows.

### Step 5 — Establish Release Gates

Before deploying:

- Run the full test suite with `CI=true`.
- Run database tests on the production dialect.
- Verify production config contains no hardcoded secrets.
- Build the image from the exact tested commit.
- Store the image digest and test reports as release evidence.
- Post-deploy, run health/API smoke tests and check logs/metrics.

### Completion Criteria

- Package test scripts follow conventions.
- Commands exist to run a single test file, one package, and changed packages.
- Unit, backend integration, database integration, and remote HTTP tests are present.
- E2E tests cover critical flows.
- CI runs lint, type-check, tests, config check, and build.
- Database tests do not access production data.
- CI calls no external APIs outside declared mocks/sandboxes.
- Test reports and commit SHAs are linked to pipeline results.

## 27. Checklist Before Enabling Required CI Checks

- [ ] Every package has a test script matching Backstage CLI conventions.
- [ ] Test files use `.test.` naming and reside in source test roots.
- [ ] A single test file can be run from repository root.
- [ ] All tests for a single workspace can be run.
- [ ] Changed packages can be run via `repo test --since`.
- [ ] Base ref is fully fetched in pull requests.
- [ ] Full CI sets `CI=true` to disable watch mode and run suites deterministically.
- [ ] Unit tests focus on business logic and error branches.
- [ ] Backend integration tests use `startTestBackend` and Supertest as needed.
- [ ] External HTTP tests use MSW and block unmatched requests.
- [ ] Database integration tests use `TestDatabases` for supported dialects.
- [ ] Testcontainers has a compatible Docker/container runtime.
- [ ] Migrations run in tests with explicit cleanup.
- [ ] Permission tests cover allow/deny and resource access.
- [ ] E2E tests focus only on critical user flows.
- [ ] Lint and `tsc:full` run in CI.
- [ ] `repo list-deprecations` is used where appropriate.
- [ ] Config check includes production configuration.
- [ ] `build:all` runs before Docker image builds.
- [ ] CI cache keys are based on appropriate dependencies/configs.
- [ ] Test data is never cached between jobs unless isolation is guaranteed.
- [ ] Production secrets/APIs/databases are never used for tests.
- [ ] Tests clean up servers, timers, databases, and temporary resources.
- [ ] Flaky tests are investigated rather than hidden behind infinite retries.
- [ ] Branch protection requires necessary status checks.
- [ ] Artifacts, test reports, and commit SHAs are saved as release evidence.

## References

- [Backstage — Setting up CI](https://backstage.io/docs/getting-started/ci/): CI pipeline, lint, type-check, test, config validation, build, and Docker image.
- [Backstage — Test Module](https://backstage.io/docs/tooling/cli/module-test/): repo test, package test, --since, success cache, and Jest options.
- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/): startTestBackend, mock services, MSW, TestDatabases, and ServiceFactoryTester.
- [Backstage — New Backend System](https://backstage.io/docs/plugins/new-backend-system/): backend plugin/module architecture and test harness.
- [Backstage — Build System](https://backstage.io/docs/tooling/cli/build-system/): package build configuration, Jest, and TypeScript.
- [Backstage — Contributing](https://backstage.io/docs/contribute/): development workflow and monorepo verification commands.
- [MSW — Mock Service Worker](https://mswjs.io/docs/): network-boundary request interception and HTTP response simulation.
- [Playwright — Test Runner](https://playwright.dev/docs/test-intro): browser automation and E2E testing.

> **Version Note:** Examples focus on Yarn workspaces, Backstage CLI, and the New Backend System. Workspace package names, Node/Yarn versions, database IDs, and test scripts must match your actual repository. Verify `package.json`, lockfiles, and documentation for your specific Backstage release before placing commands into CI.
