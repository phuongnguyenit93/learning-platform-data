# Testing Plugins in an Isolated Environment Before Production Use

## 1. Why Test Plugins in an Isolated Environment?

Plugins extend Backstage by adding pages, entity cards, APIs, backend routes, integrations, or workflows. A new plugin may run fine in a sample app yet still break when combined with your organization's Backstage version, configuration, identity provider, database, permission policies, and existing portal plugins.

Testing in an isolated environment catches issues before they affect developers using the portal. This environment should mirror critical production components while using test data, credentials, URLs, and test accounts. You can test a plugin in isolation using test harnesses, then verify the full flow in a Backstage sandbox or staging instance.

In the **DEVOPS_BACKSTAGE** module, the plugin ecosystem may include Catalog, TechDocs, Scaffolder, Search, API Docs, Argo CD, Kubernetes, CI/CD, and internal integrations. Each plugin must be evaluated for compatibility, user experience, backend behavior, access permissions, and operability before joining the shared developer portal.

## 2. Distinguishing Unit Tests, Integration Tests, and Sandbox Validation

These testing layers answer different questions:

| Layer | Scope | Primary question | Example |
| --- | --- | --- | --- |
| Unit/component test | A single function, component, or service | Is logic correct for expected inputs and outputs? | Testing filters, parsers, status badges |
| Plugin integration test | Plugin with Backstage test harness and mock services | Does the plugin register APIs, routes, and dependencies properly? | Backend route returns JSON; frontend calls API cleanly |
| Sandbox/staging validation | Production-like Backstage instance wired to test services | Does the plugin work in realistic config and environments? | Login, Catalog entity page, Argo CD status, TechDocs |
| End-to-end test | User interacting via browser with backend and integrated sources | Does the complete flow work as users expect? | Opening a Component, viewing deployments, accessing runbooks |

You do not need to run every test type for every small change. Logic changes belong in unit tests; API/backend changes need integration tests; route, extension, identity, or integration config changes require sandbox and E2E validation proportional to their impact.

## 3. Architecture of a Plugin Sandbox Environment

A useful sandbox matches production's Backstage version and plugin layout while keeping resources separated:

~~~mermaid
flowchart TD
    DEV[Developer / Reviewer] --> APP[Backstage Sandbox]
    APP --> FE[Frontend plugins]
    APP --> BE[Backend plugins]
    BE --> DB[(Sandbox database)]
    BE --> IDP[Test identity provider]
    BE --> MOCK[Mock services / Test APIs]
    BE --> STAGE[Dedicated staging integrations]
    FE --> UI[Test Catalog entities and pages]
    DATA[Seeded Catalog / Test Docs] --> DB
    PIPE[CI test pipeline] --> APP
    PIPE --> REPORT[Test reports and artifacts]
~~~

| Component | Isolation approach |
| --- | --- |
| Backstage frontend/backend | Separate instance or deployment sharing production's release baseline |
| Database | Dedicated database with synthetic data and resettable migrations |
| Identity provider | Test tenant/client/application and test accounts |
| Catalog | Entities, Users, Groups, APIs, and Resources dedicated to the sandbox |
| SCM | Test repositories, branches, and dedicated webhooks |
| CI/CD or GitOps | Test projects, pipelines, Argo CD instances, or namespaces |
| Secrets | Dedicated secret manager paths and sandbox credentials |
| Network | Allow access only to approved test endpoints |
| Logs/metrics | Sandbox environment labels so telemetry stays separate from production |

Never connect an experimental plugin to the production database, production Argo CD, production Kubernetes clusters, or real user tokens. If a service lacks a staging environment, use a mock server or a least-privilege test account approved by the service owner.

## 4. Selecting Plugins and Checking Provenance Before Installing

Before adding a plugin to the sandbox, record:

- Package name, version, and source repository.
- Authors/maintainers, release history, and issue health.
- License and critical dependencies.
- Peer dependencies, Backstage version, Node.js, and package manager requirements.
- Whether the plugin supports the New Frontend System, Classic Frontend System, or both.
- Whether the plugin has backend packages/modules, database migrations, scheduled tasks, or external services.
- Configuration, permissions, annotations, and secrets required by the plugin.

Read the README and release notes for the exact version being installed. Inspect `peerDependencies` in the package manifest and compare them against the Backstage packages in your app. Do not rely solely on a package installing without errors; a plugin can build cleanly while using changed alpha APIs or requiring core packages from a different release.

If a plugin depends on `alpha`/`next` APIs, explicitly record the risk of breaking changes and inspect source/type definitions for that exact version. For community plugins, assess maintenance capacity and vulnerability handling before permitting production use.

## 5. Building a Compatibility Matrix

Before testing, create a version matrix so reviewers know the exact combination validated:

| Component | Value to record | What to verify |
| --- | --- | --- |
| Backstage release | Running app version | Plugin supports this release |
| Frontend system | New or Classic | Matching route/extension registration method |
| Backend system | New or Legacy | Backend plugin has compatible entry points/modules |
| Node.js | Runtime version | Within supported range of Backstage and the plugin |
| Package manager | Yarn/corepack and version | Lockfile is reproducible |
| Database | PostgreSQL or supported engine | Migrations, queries, and connections are compatible |
| Plugin package | Exact version | Peer dependencies and changelog |
| Plugin dependencies | Related packages | Does not introduce incompatible duplicate core versions |
| External API | Service API version | Schema, authentication, and rate limits |

Record the lockfile and commit SHA in the test report. Whenever upgrading the plugin, upgrading Backstage, or changing frontend/backend systems, re-run relevant checks instead of carrying old results over to a new combination.

## 6. Preparing the Backstage Sandbox

You can use a dedicated Backstage app or a sandbox deployment built from the same source/config baseline as production. The latter helps surface discrepancies caused by runtime configuration, ingress, identity providers, and databases.

Example configuration profiles:

~~~text
app-config.yaml
app-config.development.yaml
app-config.sandbox.yaml
app-config.production.yaml
~~~

The sandbox profile should declare dedicated URLs, databases, identity providers, and integration endpoints. Example:

~~~yaml
app:
  packages: all

examplePlugin:
  baseUrl: https://plugin-api.sandbox.example.test
  token: ${PLUGIN_SANDBOX_TOKEN}
~~~

Domain names and environment variables in the example are placeholders. Real secrets must be injected via a secret manager or runtime environment, never stored in the repository or committed config files.

Provision the sandbox with a dedicated database and reproducible Catalog seed data. Use a test admin account for configuration; use a regular developer account to verify UI and permissions. If the app uses feature discovery, verify the frontend package is discovered properly; if installed manually, verify the feature is passed into the app. Backend plugins must be registered in the backend entry point or loaded via the active backend mechanism.

## 7. Installing the Plugin into the Sandbox in the Right Place

Frontend plugins are typically dependencies of the app package:

~~~bash
yarn --cwd packages/app add @backstage-community/plugin-example
~~~

Backend plugins are typically dependencies of the backend package:

~~~bash
yarn --cwd packages/backend add @backstage-community/plugin-example-backend
~~~

Package names in these examples are placeholders; substitute real packages per plugin documentation. In the New Frontend System, feature discovery typically uses:

~~~yaml
app:
  packages: all
~~~

If feature discovery is disabled or ordering control is needed, install the plugin manually via the app feature list per plugin instructions. In the New Backend System, plugins are typically registered with `backend.add` and the matching package import. For Classic Frontend or Legacy Backend, follow the plugin's dedicated integration guide; never mix APIs across the two systems.

After installation, verify the lockfile, package manifests, startup logs, route/extension registry, and backend plugin graph. If the plugin includes a backend module extending another plugin, install both the main backend package and the required module.

## 8. Preparing Test Data and Test Integrations

Test data should be sufficient to exercise realistic cases without containing production data:

| Data | Example |
| --- | --- |
| Catalog Component | `payments-api`, `checkout-service` |
| Group/User | `payments-team`, `test-developer` |
| API entity | `payments-http` with a mock OpenAPI definition |
| TechDocs | Getting started, deployment guide, troubleshooting |
| Argo CD Application | `payments-api-sandbox` with test sync/health states |
| Kubernetes resource | Deployment and Pod in a sandbox namespace |
| CI pipeline | Passing build, failing build, and running build |
| Identity | Test admin, read-only developer, and unauthorized user |

For external APIs, prefer a dedicated test endpoint. If none exists, mock HTTP responses in unit/integration tests. Never point tests at production APIs simply because mocks aren't ready; tests could accidentally mutate data, trigger webhooks, or consume real quotas.

## 9. Designing the Test Plan and Acceptance Criteria

Before executing tests, write a test plan tying each requirement to evidence:

| Test category | Scenario | Expected result |
| --- | --- | --- |
| Installation | Install packages and start app | No dependency conflicts or startup errors |
| Configuration | Missing/invalid required config | Clear error message without leaking secrets |
| Frontend | Open page/card/extension | Renders properly with loading/error/empty states |
| Backend | Call valid/invalid APIs | Correct HTTP status and response schema |
| Integration | External API returns 200/401/403/429/5xx | Plugin handles responses per contract |
| Permissions | Authorized and denied users | Only authorized groups see/perform actions |
| Data | Missing, large, or malformed data | Does not crash; proper validation/fallbacks |
| Security | Malicious input or disallowed URLs | Does not execute content or call unauthorized hosts |
| Performance | Large datasets or slow APIs | Pagination, timeouts, and load within acceptable thresholds |
| Upgrade/rollback | Upgrade or remove plugin | Migrations and rollback remain controllable |

Each test case should record preconditions, steps, expected result, actual result, logs/test reports, and verifier. Define acceptance criteria upfront rather than judging a plugin solely by whether a page renders.

## 10. Testing Frontend Components

Backstage provides `@backstage/frontend-test-utils`. `renderInTestApp` mounts a component inside a Backstage test app so it receives the required router, theme, and API context.

Example:

~~~tsx
import { screen } from '@testing-library/react';
import { renderInTestApp } from '@backstage/frontend-test-utils';
import { DeploymentCard } from './DeploymentCard';

describe('DeploymentCard', () => {
  it('shows the application and health status', async () => {
    await renderInTestApp(
      <DeploymentCard
        applicationName="payments-api-sandbox"
        healthStatus="Healthy"
      />,
    );

    expect(
      await screen.findByText('payments-api-sandbox'),
    ).toBeInTheDocument();
    expect(screen.getByText('Healthy')).toBeInTheDocument();
  });
});
~~~

Test components independently of extensions if they may be reused across multiple pages. Mock any Utility APIs the component uses via the `apis` option and appropriate mocks, such as the Catalog API or Identity API. Never call a real backend in unit tests.

Beyond the happy path, test loading, empty states, API errors, missing data, long names, access permissions, and keyboard usability. If a component includes action buttons, verify disabled/loading states and feedback when operations fail.

## 11. Testing Frontend Extensions

In the New Frontend System, extensions can be tested individually with `createExtensionTester` from `@backstage/frontend-test-utils`. This verifies the extension produces the expected elements/data without running the entire portal.

~~~tsx
import { screen } from '@testing-library/react';
import {
  createExtensionTester,
  renderInTestApp,
} from '@backstage/frontend-test-utils';
import { deploymentCardExtension } from './plugin';

describe('deployment card extension', () => {
  it('renders the extension content', async () => {
    const tester = createExtensionTester(deploymentCardExtension);
    await renderInTestApp(tester.reactElement());

    expect(
      await screen.findByText('Deployment status'),
    ).toBeInTheDocument();
  });
});
~~~

If an extension depends on extension inputs or APIs, add the required extensions to the tester and provide API overrides. Verify whether the extension is discovered, has the right plugin ID, extension ID, and config schema in the sandbox app. For Classic plugins converted via compatibility utilities, add tests confirming routes/cards still mount properly.

## 12. Testing Backend Plugins with the Test Harness

`@backstage/backend-test-utils` provides `startTestBackend` to boot a backend test harness with mocked core services. Use `supertest` to exercise the plugin's HTTP surface.

~~~ts
import { startTestBackend, mockServices } from '@backstage/backend-test-utils';
import request from 'supertest';
import { examplePlugin } from './plugin';

describe('examplePlugin', () => {
  it('serves the expected response', async () => {
    const { server } = await startTestBackend({
      features: [
        examplePlugin(),
        mockServices.rootConfig.factory({
          data: {
            examplePlugin: {
              greeting: 'sandbox',
            },
          },
        }),
      ],
    });

    const response = await request(server).get('/api/example/greeting');

    expect(response.status).toBe(200);
    expect(response.body).toEqual({ greeting: 'sandbox' });
  });
});
~~~

Replace the route in the example with your plugin's actual route. The test harness can override root config, logger, database, URL reader, permissions, and other core services. This verifies the plugin initializes properly and returns expected responses without deploying a full Backstage app.

Test status codes, response schemas, validation, authorization, and error mapping. Do not test only success routes; test 400 for bad input, 401/403 for unauthorized calls, 404 for nonexistent resources, and 5xx when dependencies fail per the plugin's API contract.

## 13. Mocking External HTTP with MSW

Backend plugins often call GitHub, Argo CD, Kubernetes proxies, or internal APIs. Use MSW to intercept real client HTTP requests and return mocked responses. `@backstage/backend-test-utils` provides `registerMswTestHooks` to set up/tear down the server and block unhandled requests, preventing tests from accidentally hitting production.

~~~ts
import { registerMswTestHooks } from '@backstage/backend-test-utils';
import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';

const worker = setupServer();
registerMswTestHooks(worker);

describe('deployment client', () => {
  it('sends the expected authorization header', async () => {
    worker.use(
      http.get(
        'https://argocd.sandbox.example.test/api/v1/applications/payments-api',
        ({ request }) => {
          expect(request.headers.get('authorization')).toBe('Bearer fake-token');
          return HttpResponse.json({
            metadata: { name: 'payments-api' },
            status: { sync: { status: 'Synced' } },
          });
        },
      ),
    );

    // Call the plugin's real service/client under test.
  });
});
~~~

Write handlers for 200, 400, 401, 403, 404, 429, timeouts, and 5xx scenarios. Verify the plugin retries within bounded limits, respects `Retry-After` if supported, never logs tokens, and never turns upstream errors into false success responses. Any unmocked outbound request should fail the test to catch uncontrolled hosts.

## 14. Testing Databases and Migrations

If a plugin persists data, use dedicated test databases. `@backstage/backend-test-utils` provides `TestDatabases` to run tests against real databases via Testcontainers where supported.

~~~ts
import {
  TestDatabases,
  type TestDatabaseId,
} from '@backstage/backend-test-utils';

describe('plugin database', () => {
  const databases = TestDatabases.create({
    ids: ['SQLITE_3', 'POSTGRES_17'],
  });

  async function createSubject(databaseId: TestDatabaseId) {
    const knex = await databases.init(databaseId);
    const subject = new PluginStore({ database: knex });
    await subject.runMigrations();
    return { knex, subject };
  }

  it.each(databases.eachSupportedId())(
    'stores and reads records on %s',
    async databaseId => {
      const { subject } = await createSubject(databaseId);
      await subject.save({ id: 'test-1', value: 'sandbox' });
      await expect(subject.get('test-1')).resolves.toEqual({
        id: 'test-1',
        value: 'sandbox',
      });
    },
  );
});
~~~

This example is illustrative; replace `PluginStore`, schema, and database list with your plugin's implementation and supported engines. `TestDatabases` can run SQLite locally for fast feedback and run declared engines in CI. Test databases are created per test and cleaned up when the test file finishes.

If the plugin includes migrations, test both from an empty database and from a prior schema version. Verify existing data is preserved, indexes/constraints are intact, and failed migrations do not leave the database half-applied. Never test experimental migrations against a production database.

## 15. Testing API Contracts and Frontend/Backend Integration

Frontend and backend must agree on endpoints, request schemas, response schemas, authentication, and error semantics. A contract test should verify:

- The frontend calls the exact path, method, and content type.
- The backend validates query/body/path parameters.
- Responses contain the fields and data types expected by the frontend.
- Pagination, sorting, and filtering share consistent semantics.
- Authentication headers or Backstage identity are forwarded as designed.
- Upstream errors map into plugin errors the frontend can handle.
- Stack traces, tokens, or internal credentials are never returned to the browser.

If an API is defined with OpenAPI, use the schema as the contract to validate requests/responses or generate client types. When modifying an API, check existing consumers and backward compatibility before releasing.

For plugins calling external services, mock in unit/integration tests; in the end-to-end sandbox, use a real test endpoint where possible. Both checks complement each other: mocks reliably reproduce edge-case errors, while staging endpoints verify real config, networking, TLS, and auth.

## 16. Running the Plugin in a Full Backstage Sandbox

Once unit and plugin integration tests pass, install the plugin into a sandbox instance with its own database and identity provider. Smoke test sequence:

1. Start frontend and backend; inspect startup logs.
2. Sign in with a test account.
3. Open the plugin page or a Catalog entity page containing the plugin's extension.
4. Verify routes, navigation, entity annotations, and config.
5. Perform read-only operations first, then test write actions in a test project.
6. Confirm the backend calls the test endpoint and never touches production.
7. Check logs, metrics, request IDs, and dependency errors.
8. Restart backend/frontend to verify the plugin does not rely solely on in-memory state.
9. Reset the database/test data and re-run to confirm reproducibility.

For plugins requiring Kubernetes, Argo CD, SCM, or CI/CD, use dedicated namespaces/projects/repositories. If no staging instance exists for an external system, use MSW or a mock server for integration tests and explicitly document what remains unverified against the live system.

## 17. End-to-End Testing with Playwright

Playwright is well-suited for verifying user flows through a browser against a running Backstage instance. E2E tests catch route, extension registration, CSS, authentication, API round-trip, and permission bugs invisible to unit tests.

Example:

~~~ts
import { test, expect } from '@playwright/test';

test('developer can open the deployment page', async ({ page }) => {
  await page.goto('/catalog/default/component/payments-api');

  await expect(
    page.getByRole('heading', { name: 'payments-api' }),
  ).toBeVisible();

  await expect(
    page.getByText('Deployment status'),
  ).toBeVisible();
});
~~~

Tests should point their base URL at the sandbox and use test accounts and resettable data fixtures. Never hardcode real usernames/passwords in test source. For authentication, use a test identity provider or storage state protected in the CI secret store; never commit browser state containing cookies/tokens.

Prioritize E2E tests for critical paths: login, opening entities, viewing plugin cards, filtering/searching, performing safe actions, and error handling. Do not turn every small component into an E2E test, as runtime and maintenance costs exceed unit tests.

## 18. Testing Identity, Permissions, and Tenant Isolation

Plugins may expose sensitive data or provide write actions. Test at least these personas:

| Persona | Expected access |
| --- | --- |
| Test platform admin | Configures plugin and views data within admin scope |
| Service owner | Views data for owned services and performs permitted actions |
| Read-only developer | Views status but cannot execute write actions |
| Unauthorized user | Cannot view restricted data or invoke forbidden actions |
| Anonymous/unauthenticated | Accesses only explicitly public endpoints |

Test both frontend visibility and backend enforcement. Hiding UI buttons is insufficient to protect APIs; direct requests to backend endpoints from unauthorized users must still be denied. If a plugin accesses external sources with a shared service token, verify how data is filtered by user/ownership so users cannot view resources outside their scope.

In multi-tenant or multi-environment setups, verify tenant A cannot access tenant B's data by tampering with entity references, query parameters, URLs, or IDs. Test read and write permissions separately.

## 19. Testing Security and Input Handling

Before admitting a plugin to the portal, verify:

- Secrets exist only in the backend/secret manager, never in frontend bundles or Catalog metadata.
- User-supplied URLs are validated; the backend does not fetch arbitrary internal URLs or metadata endpoints.
- HTML/Markdown/JSON content is escaped or sanitized before rendering.
- File uploads/downloads enforce file type, size, and access restrictions if supported.
- APIs enforce authentication, authorization, input validation, and appropriate rate limiting.
- Logs do not contain access tokens, cookies, passwords, private keys, or sensitive payloads.
- External links and redirects do not create open redirect vulnerabilities.
- Dependencies are scanned for vulnerabilities and licenses per organizational policy.
- CORS, CSP, and TLS are not weakened to make tests pass.
- Write actions never run against production projects/clusters/repositories in the sandbox.

Test missing inputs, wrong types, oversized inputs, special characters, nonexistent IDs, and large payloads. Confirm error responses do not disclose stack traces or infrastructure details.

## 20. Testing Failures, Resilience, and Performance

Plugins must degrade gracefully when dependent systems are slow or unavailable:

| Scenario | Expected outcome |
| --- | --- |
| External API timeout | Request terminates within bounded timeout; UI shows a clear error |
| HTTP 429 | Honors rate limits/backoff by design |
| HTTP 5xx | Bounded retries for safe reads; never blindly retry non-idempotent writes |
| Database unavailable | Startup/health checks or requests report clear errors |
| Invalid configuration | Plugin fails fast identifying missing keys without printing secrets |
| Large result set | Pagination/streaming; never loads unbounded data into memory |
| Duplicate webhook/event | Idempotent processing or deduplication |
| Backend restart | No loss of persistent state |
| Single dependency down | Other independent plugins continue working within architectural bounds |

Measure p50/p95 latency, error rates, outbound request counts, memory usage, and startup time under realistic data volumes. Set thresholds based on portal requirements; do not apply one generic threshold to every plugin. If a plugin adds scheduled jobs or polling, test frequency, timeouts, and load placed on upstream APIs.

## 21. CI Pipeline for Plugin Testing

CI should run fast checks first, followed by checks requiring databases/containers or a full Backstage instance.

High-level example steps:

~~~yaml
name: Plugin validation

on:
  pull_request:

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Install dependencies
        run: yarn install --immutable

      - name: Type check
        run: yarn tsc

      - name: Lint
        run: yarn lint

      - name: Unit and integration tests
        run: yarn test plugins/example

      - name: Build packages
        run: yarn build:all
~~~

This is an illustrative workflow. Adjust script names and package paths to match your repository, Backstage CLI version, and actual package scripts. For plugins in separate workspaces, run tests inside the package or use the corresponding monorepo command.

Add dedicated jobs for Testcontainers database tests, Playwright E2E, dependency/security scans, and sandbox deployments if the plugin includes a backend/database/integrations. Never grant test jobs access to production secrets. CI must fail if unmocked outbound requests occur or test reports show failing assertions.

## 22. Promotion from Sandbox to Staging and Production

Promote only with evidence from tests, reviewers, and owners:

1. Pin tested package versions and lockfile.
2. Archive test reports, E2E results, security scans, and the compatibility matrix.
3. Confirm production config contains no hardcoded secrets.
4. Confirm permission policies, service accounts, and external scopes follow least privilege.
5. Run migrations in staging against a snapshot/backup and verify rollback.
6. Deploy staging using the exact artifact/container image intended for promotion.
7. Smoke test staging with appropriate data and identities.
8. Obtain sign-off from the plugin owner and integration operators.
9. Promote via canary or a small user cohort if your architecture supports it.
10. Monitor logs, metrics, error rates, and user feedback after release.

Do not rebuild a different artifact after staging passes without re-running the corresponding checks. Promotion should advance the exact tested version/package/image, changing only environment-specific config and secrets.

## 23. Safe Rollback and Plugin Removal

Before releasing, establish how to return to the previous version:

- Retain prior package versions, lockfiles, and artifacts/container images before upgrading.
- Document whether migrations are reversible and what backups are required.
- Know how to disable extensions/pages or modules if the plugin causes failures.
- Roll back frontend and backend together to avoid API contract mismatches.
- Revoke tokens and webhooks if a plugin is removed or an incident occurs.
- Clean up test data and sandbox resources when finished.

Never drop database tables or delete secrets simply because a frontend package was removed. A backend plugin may still own migrations, scheduled tasks, event subscriptions, or external resources. Follow the plugin's uninstall instructions and clean up resources in a safe order.

If schema rollback is not feasible, prepare a forward-fix or backup restore plan rehearsed in staging. Explicitly name who authorizes rollback, trigger conditions, and how portal stability is verified.

## 24. Troubleshooting Plugin Tests

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Package installs but app has no page | Feature discovery disabled or plugin unregistered | Check `app.packages`, `features`, and routes/extensions |
| Backend fails to mount plugin | Missing `backend.add`/module or wrong package | Check backend entry point and startup logs |
| Peer dependency warning | Plugin incompatible with Backstage release | Check `peerDependencies` and compatibility matrix |
| Component test missing API | API override/mock not supplied | Use `renderInTestApp` with `apis` or `TestApiProvider` |
| Backend test fails to start | Missing service dependency/config | Use `startTestBackend` and appropriate `mockServices` |
| Test hits real external service | Outbound HTTP not intercepted | Use MSW and reject unhandled requests |
| Database test passes locally but fails in CI | Engine/version mismatch or migration issue | Run `TestDatabases` against production-supported engines |
| Sandbox login fails | Wrong identity provider/client/redirect URI | Check test tenant, callback URL, and auth config |
| Unauthorized user can call API | Only UI hidden; backend lacks permission enforcement | Check permission policies in backend routes/services |
| Plugin works in sandbox but fails in staging | Different config, secrets, DNS, TLS, or integration version | Compare effective config and runtime logs |
| E2E flakes | Fixed sleeps or unstable fixture data | Wait on locators/states, reset fixtures, and isolate tests |
| Slow startup or rising memory | Polling, scheduled tasks, or oversized payloads | Profile, bound concurrency/page sizes, and cache |
| Rollback fails to restore | Non-reversible migration or external side effect | Rehearse migrations/restores and plan forward recovery |

Follow the investigation order: **package/version → app/backend registration → effective config → identity/permissions → mock/test service → database/migration → browser/network → runtime observability**. Record the commit, package versions, and test environment so failures can be reproduced.

## 25. Lab Exercise

Evaluate a deployment integration plugin in the DEVOPS_BACKSTAGE sandbox:

1. Select a plugin with frontend and backend packages; record package versions, peer dependencies, and supported frontend/backend systems.
2. Provision a dedicated Backstage sandbox with a test database and test identity provider.
3. Create Catalog Component `payments-api-sandbox` and Group `payments-team-sandbox`.
4. Install frontend/backend packages into the right workspaces and register them per your active app/backend system.
5. Configure mock endpoints and test secrets; confirm zero production credentials are used.
6. Write a frontend component test using `renderInTestApp` and API mocks.
7. Write a backend test using `startTestBackend` and `supertest`.
8. Use MSW to simulate upstream success, unauthorized, forbidden, rate limit, and server error responses.
9. If the plugin persists data, test migrations and queries against a test database.
10. Run a sandbox smoke test: login, open the Component, view the deployment card, and check empty/error states.
11. Run Playwright for the developer flow of opening the Component and viewing deployments.
12. Test read-only user, unauthorized user, and backend service token scenarios.
13. Simulate an external API timeout and verify the plugin responds within a bounded timeout.
14. Collect test reports, logs, compatibility matrix, and reviewer sign-off.
15. Rehearse rolling back the package/config and confirm the portal returns to a stable state.

Recording table:

| Item | Result to confirm | Notes |
| --- | --- | --- |
| Plugin provenance | Clear repository, license, maintainer, and version | ... |
| Compatibility | Compatible Backstage/Node/frontend/backend versions | ... |
| Sandbox isolation | Separate database, IdP, secrets, and external endpoints | ... |
| Frontend tests | Component and extension tests pass | ... |
| Backend tests | Routes, config, permissions, and responses pass | ... |
| External HTTP | MSW mocks status/errors; zero leaked requests | ... |
| Database | Migrations/queries pass on supported engines | ... |
| E2E | Browser flows and routes work | ... |
| Security | No secret leaks; permissions enforced on backend | ... |
| Resilience | Timeouts, rate limits, and upstream failures handled | ... |
| Rollback | Can restore prior version per plan | ... |

## 26. Pre-Adoption Checklist

- [ ] Verified plugin provenance, license, maintainer, and maintenance health.
- [ ] Checked peer dependencies, Backstage release, Node.js, and package manager.
- [ ] Identified supported New/Classic Frontend System and New/Legacy Backend System.
- [ ] Installed plugin in an isolated sandbox without altering production.
- [ ] Isolated database, identity provider, Catalog seed data, and external integrations.
- [ ] Zero production secrets, production user data, or production write endpoints used.
- [ ] Frontend component/extension tests include API mocks and error-state checks.
- [ ] Backend tests use `startTestBackend`/`mockServices` and `supertest` for routes.
- [ ] External HTTP calls are mocked via MSW; unhandled requests are blocked.
- [ ] Database tests verify migrations and engines committed to by the plugin.
- [ ] Contract/API tests verify requests, responses, pagination, and error semantics.
- [ ] E2E tests cover critical flows on Backstage sandbox/staging.
- [ ] Permissions are enforced on the backend; tested allowed and denied personas.
- [ ] Security review covers secret handling, input validation, URL access, and logging.
- [ ] Performance/resilience evaluated under timeouts, rate limits, and large datasets.
- [ ] CI archives test reports, lockfile, commit SHA, and compatibility matrix.
- [ ] Staging runs the exact artifact/package versions slated for promotion.
- [ ] Plans exist for migrations, rollback, token revocation, and uninstallation.
- [ ] An accountable owner is assigned to operate the plugin post-release.

Learners complete **Plugin Ecosystem — Testing Plugins in an Isolated Environment Before Production Use** when they can stand up an isolated sandbox, verify compatibility, test frontend/backend/integrations, validate permissions and security, run E2E tests on staging, and promote or roll back plugins based on evidence. This process enables **DEVOPS_BACKSTAGE** to grow its plugin ecosystem while keeping quality, risk, and portal operability under control.

## References

- [Backstage — Testing Frontend Plugins](https://backstage.io/docs/next/frontend-system/building-plugins/testing/)
- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/)
- [Backstage — Testing with Jest](https://backstage.io/docs/plugins/testing/)
- [Backstage — Installing Plugins](https://backstage.io/docs/frontend-system/building-apps/installing-plugins/)
- [Backstage — Configuring App with Plugins](https://backstage.io/docs/getting-started/configure-app-with-plugins/)
- [Backstage — Backend Plugin Architecture](https://backstage.io/docs/backend-system/architecture/plugins/)
- [Backstage — New Backend System](https://backstage.io/docs/plugins/new-backend-system/)
- [Playwright — Writing Tests](https://playwright.dev/docs/writing-tests)
- [MSW — Mock Service Worker](https://mswjs.io/docs/)
