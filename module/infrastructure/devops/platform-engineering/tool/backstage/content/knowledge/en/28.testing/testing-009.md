# End-to-End Testing of Sign-In, Component Creation, and Reading TechDocs

## 1. Objectives of End-to-End Testing

A developer portal truly works only when a user can sign in, scaffold a software component through a self-service workflow, locate that component in the Software Catalog, and read its technical documentation. These steps traverse multiple plugins and services: Identity Provider, Backstage frontend/backend, Scaffolder, SCM, Catalog, TechDocs generator, and file storage.

End-to-end (E2E) testing verifies that flow from a user's perspective inside a real browser. Rather than testing an isolated function or single API, it confirms that configured systems work together to deliver the outcome developers need.

In the **DEVOPS_BACKSTAGE** module, the core flow to verify is:

1. The user signs in through the Identity Provider and is mapped to a Backstage identity.
2. The user opens Software Templates and selects a service creation template.
3. The user fills out inputs, reviews them, and executes the template.
4. Scaffolder creates a repository with required files, including a Catalog descriptor and TechDocs source.
5. The Catalog ingests the new Component and displays entity details.
6. TechDocs builds or fetches the published site and renders content matching the newly created Component.

The expected outcome is a Component searchable in the Catalog with readable TechDocs after the workflow completes.

## 2. How Do E2E Tests Differ from Unit and Integration Tests?

Three test layers answer three distinct questions:

| Layer | Scope | Example | Speed & Cost |
| --- | --- | --- | --- |
| Unit test | A single function, component, or processor | Validating form fields or Catalog processors | Fast, few dependencies |
| Integration test | Multiple components communicating together | Backend Scaffolder executing an action and returning task status | Moderate |
| E2E test | User journeys spanning frontend, backend, and integrated services | Sign in → Create Component → Catalog → TechDocs | Slower, requires near-real environment |

E2E tests do not replace unit or integration tests. Reserve E2E for critical journeys where multi-component integration failures directly affect developers. Per-field validation, relation mapping, and granular error handling still belong in lower layers.

## 3. Flow to Test and System Boundaries

| Step | Components | What to Verify |
| --- | --- | --- |
| Sign-in | Auth frontend, auth backend, IdP, sign-in resolver | User signs in and receives the expected Backstage identity |
| Select template | Scaffolder frontend, Catalog | Expected template appears and opens its form |
| Run task | Scaffolder backend, action modules | Task completes with no failed steps |
| Publish source | GitHub/GitLab or SCM | Repository is created in the test organization |
| Register entity | Catalog backend/provider | Component appears with the expected entity reference |
| Generate docs | TechDocs generator or CI | Site is built and published |
| Read docs | TechDocs frontend/backend/storage | Documentation page loads with expected content |

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant UI as Backstage UI
    participant IdP as Identity Provider
    participant SF as Scaffolder
    participant SCM as Git provider
    participant Cat as Software Catalog
    participant TD as TechDocs

    Dev->>UI: Open portal
    UI->>IdP: Sign in
    IdP-->>UI: Authenticated identity
    Dev->>UI: Choose service template
    UI->>SF: Create task
    SF->>SCM: Create repository and publish files
    SCM-->>SF: Repository URL
    SF->>Cat: Register catalog-info.yaml
    Cat-->>UI: Component becomes available
    TD->>SCM: Read docs source
    TD-->>UI: Serve generated documentation
    Dev->>UI: Open Component Docs
    UI-->>Dev: Render TechDocs content
~~~

Systems may operate asynchronously. Task completion does not necessarily mean the Catalog has finished processing the entity or TechDocs has finished publishing the site. Tests must wait for each state at its respective boundary.

## 4. Prerequisites for the E2E Environment

Prepare a dedicated E2E environment configured close to staging, with scoped data and credentials:

- Backstage frontend and backend running with E2E configuration.
- Auth provider and sign-in resolver working with a test identity.
- Software Catalog, Scaffolder, and TechDocs installed and registered.
- A dedicated template for the E2E flow that creates a Component with TechDocs.
- SCM integration authorized to create repositories in a test organization/project.
- Catalog configured to read newly created repositories.
- TechDocs generator and publisher/storage configured.
- A mechanism to clean up test repositories, entities, and resources after runs.

Never run repository-creating E2E tests using broad production credentials. Use a dedicated test organization, namespace, or project with least-privilege tokens.

## 5. Standardizing Test Data

Each run must generate a unique Component name so concurrent or repeated runs do not overwrite one another:

~~~ts
const runId = Date.now().toString();
const componentName = 'e2e-payments-' + runId;
const repositoryName = componentName;
~~~

Embed the run ID in metadata or a test-specific annotation if the template allows:

~~~yaml
metadata:
  name: e2e-payments-1730000000000
  annotations:
    devops-backstage.example.com/e2e-run: '1730000000000'
~~~

Data conventions:

- Use lowercase slugs, numbers, and hyphens.
- Use a test owner existing in the Catalog.
- Place repositories in a dedicated test organization/project.
- Never share entity references across parallel workers.
- Record the entity reference, task ID, and repository URL for cleanup.
- Never include tokens or login credentials in test titles, reports, or logs.

## 6. Choosing a Test Identity and Identity Provider

E2E login tests must exercise both the UI sign-in flow and backend identity mapping. Use a dedicated account in a test IdP tenant or a test provider configured specifically for E2E.

The test account should have:

- A matching Backstage User entity in the Catalog.
- Appropriate owner or Group membership to run templates.
- Permissions to run templates and read Components/TechDocs.
- No unnecessary admin or production privileges.
- Credentials supplied via CI secret variables.

With GitHub OAuth, tests may navigate through GitHub's login and consent screens. With OIDC, selectors and MFA steps depend on the IdP. Keep the test provider flow close to production configuration; never forge a Backstage token in the browser to bypass the sign-in resolver.

The Guest provider is suitable only for local development. Never use a guest identity as evidence that production sign-in and user mapping work.

## 7. Organizing Playwright E2E Tests

Backstage apps scaffolded with `create-app` may include Playwright config and an E2E script. Check `package.json` in your workspace; Backstage CI docs use:

~~~bash
yarn test:e2e
~~~

Suggested directory layout:

~~~text
e2e/
  auth.setup.ts
  create-component-and-read-docs.spec.ts
playwright/
  .auth/
playwright.config.ts
~~~

Add the browser state directory to `.gitignore`:

~~~gitignore
playwright/.auth/
playwright-report/
test-results/
~~~

Browser storage state can contain cookies, local storage, and headers sufficient to impersonate the test user. Never commit those files, even to private repositories.

## 8. Configuring Playwright

Example configuration for Chromium, base URL, and an auth setup project:

~~~ts
import { defineConfig, devices } from '@playwright/test';

const baseURL =
  process.env.E2E_BASE_URL || 'http://localhost:3000';
const authFile = 'playwright/.auth/user.json';

export default defineConfig({
  testDir: './e2e',
  timeout: 120_000,
  expect: {
    timeout: 15_000,
  },
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? 'list' : 'html',
  use: {
    baseURL,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },
  projects: [
    {
      name: 'setup',
      testMatch: /auth\.setup\.ts/,
    },
    {
      name: 'chromium',
      use: {
        ...devices['Desktop Chrome'],
        storageState: authFile,
      },
      dependencies: ['setup'],
    },
  ],
  webServer: process.env.E2E_START_LOCAL === 'true'
    ? {
        command: 'yarn start',
        url: baseURL,
        reuseExistingServer: !process.env.CI,
        timeout: 180_000,
      }
    : undefined,
});
~~~

When running against a deployed Backstage instance, set `E2E_BASE_URL` and leave `E2E_START_LOCAL` disabled. When running locally, `webServer` starts the app and waits for the URL. Tune timeouts to match real startup times of the backend and plugins.

Do not spin up excessive parallel workers for tests creating repositories or shared entities. When running in parallel, give each worker independent accounts, repository slugs, and test data.

## 9. Creating Authenticated Browser State

Playwright recommends authenticating once in a setup project and reusing storage state across authenticated tests. For popup-based providers, register the popup listener before clicking so the popup is not missed.

Illustrative example for GitHub OAuth:

~~~ts
import { test as setup, expect } from '@playwright/test';
import fs from 'node:fs/promises';

const authFile = 'playwright/.auth/user.json';

setup('sign in with the E2E identity', async ({ page }) => {
  await fs.mkdir('playwright/.auth', { recursive: true });
  await page.goto('/');

  const popupPromise = page.waitForEvent('popup');
  await page.getByRole('button', { name: /github/i }).click();
  const authPage = await popupPromise;

  await authPage.getByLabel('Username or email address')
    .fill(process.env.E2E_IDP_USERNAME!);
  await authPage.getByLabel('Password')
    .fill(process.env.E2E_IDP_PASSWORD!);
  await authPage.getByRole('button', { name: /sign in/i }).click();

  // Additional consent/MFA steps may be required per test IdP policy.
  await authPage.waitForEvent('close');

  await page.goto('/settings');
  await expect(page.getByText(process.env.E2E_EXPECTED_USER!))
    .toBeVisible();

  await page.context().storageState({ path: authFile });
});
~~~

IdP selectors depend on the provider and UI locale. For redirect flows, execute steps on the same page and wait for the URL to return to Backstage instead of waiting for a popup to close. If the IdP requires MFA, use a test tenant or automated flow supported by the IdP; never disable MFA for production users to simplify tests.

## 10. Verifying Login and Backstage Identity

Seeing the home page alone does not prove the user signed in properly. Verify:

- The sign-in page is gone.
- Profile or Settings shows the expected account.
- The user entity reference maps correctly via the sign-in resolver.
- The user can access Catalog and Create according to granted permissions.
- Page refreshes preserve the session.
- Navigating directly to an authenticated route retains session state.

Verify the profile via UI:

~~~ts
test('authenticated user can open settings', async ({ page }) => {
  await page.goto('/settings');
  await expect(page.getByText(process.env.E2E_EXPECTED_USER!))
    .toBeVisible();
});
~~~

Do not assert on access tokens or cookie values. Verify identity via UI and permitted behaviors; tokens are sensitive and their formats can change across versions.

## 11. Preparing a Dedicated E2E Software Template

For stable tests, maintain a dedicated template such as `e2e-service-with-docs`. This template needs:

- Parameters with clear labels so Playwright can locate them by accessible name.
- Owner selectable from an existing test User/Group.
- Component and repository names customizable per run ID.
- Steps to scaffold the skeleton, publish to SCM, and register the Catalog entity.
- Skeleton always containing a Catalog descriptor and TechDocs files.
- Outputs providing repository URL and entity reference or Catalog link.

Avoid relying on demo templates or another team's template whose copy and labels may change without updating tests. Keep the E2E template as a contract maintained alongside the portal.

## 12. Files the Template Should Create

The Component's repository needs at least:

~~~text
payments-api/
  catalog-info.yaml
  mkdocs.yml
  docs/
    index.md
    operations.md
~~~

Example Catalog descriptor:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.componentName }}
  description: E2E component created by DEVOPS_BACKSTAGE
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
~~~

Example MkDocs config:

~~~yaml
site_name: ${{ values.componentName }}
site_description: Documentation generated by the E2E template
nav:
  - Home: index.md
  - Operations: operations.md
plugins:
  - techdocs-core
~~~

Example documentation content:

~~~markdown
# ${{ values.componentName }}

Welcome to the DEVOPS_BACKSTAGE E2E documentation.

E2E_DOC_MARKER: ${{ values.componentName }}

## Getting started

This page was generated by the service template.
~~~

The unique marker lets tests confirm the documentation belongs to the newly created Component, preventing stale TechDocs pages or cached content from passing silently.

## 13. Opening Create and Choosing a Template

Software Templates live under `/create`. Playwright should use roles and labels rather than DOM-coupled CSS selectors.

Example:

~~~ts
await page.goto('/create');

await expect(
  page.getByRole('heading', { name: /service with techdocs/i }),
).toBeVisible();

await page.getByRole('button', { name: /choose/i }).click();
~~~

If the template card does not use headings/buttons as shown, use the template's real accessible name or add stable `data-testid` attributes in organization-managed UI. Avoid selectors like `.MuiCard-root:nth-child(2)`, which break on layout updates even when functionality is intact.

## 14. Filling Parameters and Reviewing

Suppose the template defines Component name, Owner, and Repository fields:

~~~ts
await page.getByLabel('Component name').fill(componentName);
await page.getByLabel('Repository name').fill(repositoryName);
await page.getByLabel('Owner').fill('group:default/platform-team');

await page.getByRole('button', { name: /next/i }).click();

await expect(
  page.getByRole('heading', { name: /review/i }),
).toBeVisible();

await expect(page.getByText(componentName)).toBeVisible();
await page.getByRole('button', { name: /create/i }).click();
~~~

The Owner picker may be an autocomplete rather than a plain text input; in that case, open the dropdown and select the matching option. Verify data on the Review page before submitting so tests do not accidentally create repositories in the wrong organization or with wrong names.

## 15. Waiting for the Scaffolder Task to Complete

After submission, Scaffolder creates a task and the frontend displays progress. Steps may include fetching the skeleton, rendering the template, publishing the repository, registering the entity, and generating TechDocs metadata.

~~~ts
await expect(
  page.getByText(/task completed|completed successfully/i),
).toBeVisible({ timeout: 120_000 });

await expect(
  page.getByRole('link', { name: /repository/i }),
).toBeVisible();

await expect(
  page.getByRole('link', { name: /open in catalog/i }),
).toBeVisible();
~~~

If the task fails, capture the task ID, open step logs, and identify the failing action. Do not check only that Create was clicked. The task status must reach completion and critical outputs must be populated.

Timeouts depend on SCM APIs, task queues, and step count. Use a reasonable deadline; never raise timeouts indefinitely to hide integration failures.

## 16. Verifying Repository Output

After Scaffolder completes, verify the repository URL and published files:

- Repository belongs to the test organization/project.
- Repository name matches the run ID.
- `catalog-info.yaml` exists with kind `Component` and expected `metadata.name`.
- `backstage.io/techdocs-ref` is present.
- `mkdocs.yml` is present.
- `docs/index.md` and the unique marker are present.

You can verify repository contents via the link on the task page or via SCM APIs using dedicated test credentials. You do not need to clone the whole repository if the E2E goal is validating the user path; check the critical files.

If the repository was created successfully yet docs files are missing, the bug is in the template skeleton/render/publish steps. If the files exist in the repository yet TechDocs does not render, inspect Catalog annotations, generator, and publisher.

## 17. Waiting for the Component to Appear in the Catalog

Scaffolder may register a location before the Catalog finishes reading descriptors and processing entities. Catalog ingestion is asynchronous; do not assume the entity is available the moment the task finishes.

Open the entity via the `Open in Catalog` link if provided by task outputs. If navigating directly, entity detail routes typically look like:

~~~text
/catalog/{namespace}/{kind}/{name}
~~~

Example:

~~~ts
const entityPath =
  '/catalog/default/component/' + componentName;

await expect.poll(
  async () => {
    await page.goto(entityPath);
    return page.getByRole('heading', { name: componentName })
      .isVisible()
      .catch(() => false);
  },
  {
    timeout: 120_000,
    intervals: [500, 1_000, 2_000],
  },
).toBe(true);
~~~

Paths may differ if your app customizes routes or namespaces. Use your app's actual Catalog route refs. Polling waits cleanly for Catalog eventual consistency; never use a fixed sleep assuming the entity is already stitched.

## 18. Verifying Entity Details

Once the Component appears, inspect key fields:

- Component name matches the run ID.
- Kind is `Component`.
- Owner matches the expected test Group/User.
- Lifecycle and type match the template.
- Repository link points to the newly created repository.
- TechDocs annotation is recognized and the Docs tab appears.

Do not verify only the heading. A Component can appear in the Catalog while missing its TechDocs annotation or owner due to a malformed template descriptor.

## 19. Understanding Two TechDocs Generation Modes

E2E tests must know which TechDocs mode the target environment runs:

| Mode | How Sites Are Built | What the Test Must Wait For |
| --- | --- | --- |
| Basic/local builder | TechDocs backend prepares source and builds sites inside Backstage runtime | Opening docs may trigger generation; wait for site render |
| Recommended/external builder | CI/CD builds sites and publishes to external storage; Backstage reads published sites | Wait for publishing pipeline to finish and artifacts to be ready |

In Recommended deployments, the TechDocs backend is typically read-only (`techdocs.builder: external`). E2E tests must not expect opening the Docs page to run the generator automatically. A CI publish step or pre-built fixture site must run beforehand.

## 20. Checking the TechDocs Source Contract

TechDocs needs a documentation source linked to the Catalog entity. Key details:

- `backstage.io/techdocs-ref` specifies the source location; `dir:.` is common when `catalog-info.yaml`, `mkdocs.yml`, and `docs/` sit at the repository root.
- `mkdocs.yml` defines site name, navigation, and plugins.
- `docs/index.md` is the minimum entry point.
- Navigation entries must point to existing files.
- MkDocs build must succeed before the site becomes readable.

If the annotation uses `url:` or `dir:./sub-folder`, the source must point to the directory containing `mkdocs.yml` and `docs/`. Tests should verify both the annotation and the actual repository layout.

## 21. Waiting for TechDocs Generation/Publishing

In Basic mode, opening the docs page may trigger prepare/generate/publish. Set a dedicated timeout for TechDocs because builds can take longer than Catalog ingestion.

In Recommended mode, the CI workflow should:

1. Check out the newly created repository.
2. Run TechDocs CLI/container to build the site.
3. Publish the site to configured storage.
4. Record the build result and Component entity reference.
5. Mark the test fixture ready only after publishing succeeds.

In E2E tests, wait for the pipeline completion signal or check artifact metadata/objects via a test harness. Never wait with a fixed sleep.

## 22. Opening the TechDocs Page and Verifying Content

TechDocs pages typically follow this route pattern:

~~~text
/docs/{namespace}/{kind}/{name}
~~~

From the Component entity page, prefer clicking the Docs/TechDocs tab rendered by Backstage. This confirms users can discover and open documentation from the Component context.

~~~ts
await page.getByRole('tab', { name: /docs|techdocs/i }).click();

await expect(
  page.getByRole('heading', { name: componentName }),
).toBeVisible({ timeout: 60_000 });

await expect(
  page.getByText('E2E_DOC_MARKER: ' + componentName),
).toBeVisible({ timeout: 60_000 });

await expect(
  page.getByRole('link', { name: /operations/i }),
).toBeVisible();
~~~

Tab labels and headings depend on the TechDocs frontend version and app customizations. Match actual accessible names; the unique marker is a critical assertion proving newly generated content is served.

## 23. Verifying the Documentation Page Loads Completely

Do not verify only that text is present. Also check:

- Reader page renders no TechDocs error or Not Found page.
- Heading and unique marker match the Component.
- Navigation links open sub-pages properly.
- Images, CSS, and critical assets do not return 404.
- No critical JavaScript console errors occur.
- No TechDocs backend/storage requests return 401/403/5xx.

Avoid relying solely on `networkidle` since apps may run polling or background requests. Wait for concrete content elements and verify critical responses.

## 24. Complete End-to-End Test

Example combining the steps. Template names, labels, and routes must match your configured app:

~~~ts
import { test, expect } from '@playwright/test';

test('developer creates a service and reads its TechDocs', async ({ page }) => {
  const componentName = 'e2e-payments-' + Date.now();
  const repositoryName = componentName;

  await page.goto('/create');
  await expect(page.getByRole('heading', {
    name: /service with techdocs/i,
  })).toBeVisible();
  await page.getByRole('button', { name: /choose/i }).click();

  await page.getByLabel('Component name').fill(componentName);
  await page.getByLabel('Repository name').fill(repositoryName);
  await page.getByLabel('Owner').fill('group:default/platform-team');

  await page.getByRole('button', { name: /next/i }).click();
  await expect(page.getByRole('heading', { name: /review/i }))
    .toBeVisible();
  await expect(page.getByText(componentName)).toBeVisible();

  await page.getByRole('button', { name: /^create$/i }).click();
  await expect(page.getByText(/task completed|completed successfully/i))
    .toBeVisible({ timeout: 120_000 });

  const entityPath =
    '/catalog/default/component/' + componentName;

  await expect.poll(
    async () => {
      await page.goto(entityPath);
      return page.getByRole('heading', { name: componentName })
        .isVisible()
        .catch(() => false);
    },
    { timeout: 120_000, intervals: [500, 1_000, 2_000] },
  ).toBe(true);

  await expect(page.getByRole('tab', { name: /docs|techdocs/i }))
    .toBeVisible();
  await page.getByRole('tab', { name: /docs|techdocs/i }).click();

  await expect(
    page.getByText('E2E_DOC_MARKER: ' + componentName),
  ).toBeVisible({ timeout: 120_000 });
});
~~~

This is an illustrative skeleton. If the template creates repositories via SCM, ensure the test organization, token, and TechDocs publishing pipeline are ready. If entity routes or Docs tabs are customized, align with your app's routes and accessibility contract.

## 25. Handling Parallel Execution and Cleanup

Tests creating Components and repositories produce side effects. If parallel tests reuse repository names or accounts, they can overwrite or read each other's data.

Mitigations:

- Generate unique slugs per test/worker.
- Cap worker concurrency if SCM or IdP rate limits are tight.
- Never share entity references across tests.
- Record repository URL, task ID, and entity reference.
- Run a cleanup job to delete test repositories and unregister test locations/entities if permitted by policy.
- Clean up only resources carrying E2E annotations or prefixes.
- If cleanup fails, report it for triage; never delete resources not belonging to the test run.

You may retain test data briefly for debugging, then purge by TTL. Never use production repositories as deletable fixtures.

## 26. Required Negative Scenarios

Alongside the happy path, add key failure flows:

| Scenario | Expected Result |
| --- | --- |
| Unauthenticated user opens protected route | Redirected to sign-in or denied per app config |
| Authenticated user lacks template permission | Task is not created |
| Invalid template input | Validation displays errors, no repository created |
| Expired SCM token | Task fails at publish step, logs do not leak token |
| Catalog cannot read repository | Component does not appear and shows diagnosable processing error |
| Missing TechDocs annotation | Docs tab hidden or page explains docs are unconfigured |
| MkDocs build error | TechDocs does not serve stale docs as if the new build succeeded |
| Storage returns 403/404 | Reader shows clear error, trace identifies source |
| User lacks permission to read docs | Request rejected per data policy |

Negative tests should be independent of happy paths so one case's failure does not taint other test runs.

## 27. Testing Authorization in E2E

E2E tests must confirm the real user identity drives permission enforcement:

- Test accounts permitted to use templates can execute tasks.
- Unauthorized test accounts cannot run sensitive actions.
- Users can read only Components/TechDocs within policy bounds.
- Frontend button hiding must not be treated as the sole control; attempt direct route/API calls via browser when testing permissions.
- Scaffolder/TechDocs service credentials must not inadvertently elevate every user to admin privileges.

Never use a single admin account for all E2E tests. Admin accounts mask permission and ownership errors that normal developers encounter.

## 28. Diagnosing Failures by Stage

| Symptom | Where to Inspect |
| --- | --- |
| Sign-in popup fails to open | `SignInPage` provider config, browser popup policy, redirect URL |
| IdP succeeds yet Backstage bounces back to sign-in | Auth backend callback, resolver, User entity mapping, cookies/state |
| User enters portal yet Create is missing | Scaffolder frontend route, template Catalog registration, permissions |
| Template does not appear | Template entity, Catalog rules, ownership/visibility |
| Task fails | Task step logs, action registration, SCM integration, token scopes |
| Task succeeds yet Catalog lacks entity | `catalog-info.yaml`, `catalog:register`, Catalog location rules, and processing status |
| Entity exists yet Docs tab is missing | `backstage.io/techdocs-ref`, TechDocs frontend/backend plugins |
| Docs tab present yet blank page | Generator, storage publisher, source URL, MkDocs nav |
| Stale docs still displayed | Build/publish incomplete, artifact version, or cache |
| Flaky tests | Fixed sleeps, brittle selectors, shared test data, or upstream rate limits |

Investigate using request/task IDs and run IDs. Separate sign-in, Scaffolder, Catalog, and TechDocs errors so upstream faults are not misattributed to downstream steps.

## 29. Protecting E2E Credentials and Data

E2E suites often require IdP credentials, SCM tokens, and sometimes storage credentials. Protect them like production secrets:

- Scope permissions strictly to test tenants/organizations/buckets.
- Supply secrets through CI secret stores or environment variables.
- Never log secrets, browser storage state, or `Authorization` headers.
- Never embed secrets into template parameters or repository outputs.
- Purge storage state after jobs finish when runners are reused.
- Rotate tokens and revoke accounts once no longer needed.
- Apply short retention and restricted access to test artifacts.

Never publish screenshots or videos containing personal or sensitive data to public locations. If reports are retained long-term, enforce access controls and retention policies.

## 30. Integrating E2E into CI

Backstage CI templates can run Playwright via an E2E script. A general pipeline:

~~~yaml
steps:
  - name: Install dependencies
    run: yarn install --immutable

  - name: Run unit and integration tests
    run: yarn backstage-cli repo test

  - name: Build Backstage
    run: yarn build:all

  - name: Run end-to-end tests
    run: yarn test:e2e
    env:
      E2E_BASE_URL: http://localhost:3000
      E2E_IDP_USERNAME: ${{ secrets.E2E_IDP_USERNAME }}
      E2E_IDP_PASSWORD: ${{ secrets.E2E_IDP_PASSWORD }}
      E2E_EXPECTED_USER: ${{ vars.E2E_EXPECTED_USER }}
~~~

This is an illustrative pipeline; CI runners must start Backstage and dependencies before the E2E step. When targeting an already deployed environment, point `E2E_BASE_URL` to that environment. Adapt secret syntax for GitHub Actions, GitLab CI, Azure DevOps, or your actual CI system.

Recommended cadence:

- Unit/integration tests on every pull request.
- E2E smoke flow on changes touching Auth, Scaffolder, Catalog, TechDocs, or app routing.
- Full E2E suite on staging on a schedule or prior to release.
- Cross-browser tests when specific browser support is required.

## 31. Collecting Artifacts and Reports

When tests fail, capture enough evidence to reproduce:

- Playwright trace.
- Screenshots and videos on failure.
- Browser console errors.
- Failed network requests and HTTP statuses.
- Backstage task ID and failed step.
- Component entity reference.
- Repository URL.
- TechDocs build/publish run ID.
- E2E run ID and timestamp.

Traces may capture DOM snapshots, request payloads, or session info. Restrict access and retention. Before attaching reports to public tickets, inspect and scrub sensitive data.

## 32. Hands-On Exercise

Build an E2E flow for DEVOPS_BACKSTAGE:

1. Prepare an IdP test account and matching Backstage User entity.
2. Configure the sign-in resolver and verify profile in Settings.
3. Create template `e2e-service-with-docs` with stable parameters.
4. Have the template generate a Component descriptor, MkDocs config, and `docs/index.md`.
5. Configure an SCM test organization and least-privilege credentials.
6. Configure TechDocs Basic or Recommended mode for the test environment.
7. Build a Playwright setup project to sign in and persist storage state.
8. Write a test opening Create, selecting the template, entering parameters, and reviewing.
9. Run the task and confirm Scaffolder completes.
10. Verify the repository contains the Catalog descriptor and TechDocs source.
11. Wait for the Catalog entity to appear in the UI.
12. Open the Component's Docs tab and check the unique marker.
13. Run a negative test with a user unauthorized to run the template.
14. Save traces/reports on failure.
15. Clean up repositories and test data by run ID.
16. Add `yarn test:e2e` to CI targeting staging or the E2E environment.

Recording table:

| Item | Result to Verify | Recorded Result |
| --- | --- | --- |
| Login | IdP authenticates and resolver maps the right user | ... |
| Session | Route refresh preserves session | ... |
| Template | E2E template appears and opens form | ... |
| Task | Scaffolder completes all steps | ... |
| Repository | SCM creates repository in test org | ... |
| Catalog | Component has expected entity reference/owner | ... |
| TechDocs source | Annotation, `mkdocs.yml`, and `docs/index.md` exist | ... |
| TechDocs publish | Build and storage artifacts are ready | ... |
| TechDocs reader | Marker content displays for the right Component | ... |
| Authorization | Unauthorized user cannot create task | ... |
| Cleanup | Only resources belonging to the E2E run are deleted | ... |

## 33. Checklist Before Merging or Releasing

- [ ] E2E environment includes Backstage, IdP, SCM, Catalog, Scaffolder, and TechDocs.
- [ ] Sign-in resolver maps the test identity accurately.
- [ ] Guest provider is not used as proof of production login.
- [ ] Playwright setup project persists storage state securely.
- [ ] `playwright/.auth/` and sensitive test artifacts are in `.gitignore`.
- [ ] E2E template uses stable labels and accessible names.
- [ ] Each run creates a unique Component/repository name.
- [ ] Scaffolder task reaches completed status.
- [ ] Repository contains `catalog-info.yaml` with accurate entity metadata.
- [ ] `backstage.io/techdocs-ref` points to the right source.
- [ ] `mkdocs.yml` and `docs/index.md` exist.
- [ ] Catalog entity is awaited using polling with a deadline.
- [ ] Tests verify entity details, owner, and repository link.
- [ ] TechDocs Basic/Recommended mode is handled properly.
- [ ] Recommended mode waits for CI artifact publishing before reading.
- [ ] TechDocs reader displays the Component's unique marker.
- [ ] Negative tests cover login, permissions, task, and docs failures.
- [ ] E2E credentials have minimal scopes and are never logged.
- [ ] Parallel tests do not share entity or repository names.
- [ ] Cleanup deletes only resources carrying the test run ID/prefix.
- [ ] CI stores traces/reports with access controls.

Learners complete the **Testing — End-to-End Testing of Sign-In, Component Creation, and Reading TechDocs** topic when they can configure a test identity, automate sign-in, execute a Software Template, verify the Component registers in the Catalog, and read matching TechDocs content in a real browser. This provides critical integration evidence for **DEVOPS_BACKSTAGE**: developers can go from an authenticated identity to a newly created service with Catalog metadata and accessible technical documentation.

## References

- [Backstage — Setting up CI](https://backstage.io/docs/getting-started/ci/)
- [Backstage — Logging into Backstage](https://backstage.io/docs/getting-started/logging-in/)
- [Backstage — Authentication in Backstage](https://backstage.io/docs/auth/)
- [Backstage — Create a Component](https://backstage.io/docs/getting-started/create-a-component/)
- [Backstage — Software Templates](https://backstage.io/docs/features/software-templates/)
- [Backstage — Creating and Publishing TechDocs](https://backstage.io/docs/features/techdocs/creating-and-publishing/)
- [Backstage — TechDocs How-To Guides](https://backstage.io/docs/features/techdocs/how-to-guides/)
- [Backstage — TechDocs Configuration](https://backstage.io/docs/features/techdocs/configuration/)
- [Backstage — Frontend Plugin Testing](https://backstage.io/docs/next/golden-path/plugins/frontend/testing/)
- [Playwright — Authentication](https://playwright.dev/docs/auth)
- [Playwright — Test Configuration](https://playwright.dev/docs/test-configuration)
