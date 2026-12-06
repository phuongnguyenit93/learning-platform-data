# Testing Components and Integrating Plugins into the Application

## 1. Objectives of Frontend Plugin Testing

In the **DEVOPS_BACKSTAGE** module, frontend plugins deliver the pages, tabs, cards, and actions that enable developers to use the Software Catalog alongside DevOps tools. A plugin is complete only when components render accurately, respond properly to user actions, handle data states, and integrate into the right locations inside the Backstage application.

Frontend plugin testing must answer three questions:

1. **Does the component work in isolation?** Does it render the right content, loading/empty/error states, keyboard controls, and user interactions as expected?
2. **Does the extension work in Backstage context?** Do entity cards/content read the right entity, consume Utility APIs, routes, permissions, and configurations properly?
3. **Is the plugin integrated into the app?** Is the package installed, is the feature discovered/registered, do routes or entity tabs appear, and does data flow through the backend?

Backstage uses Jest, React Testing Library, and dedicated test utilities. For components making HTTP calls, Mock Service Worker (MSW) intercepts real requests and returns controlled responses. For apps using the new frontend system, `@backstage/frontend-test-utils` provides `renderInTestApp`, `renderTestApp`, `mockApis`, `createExtensionTester`, and entity page helpers.

This lesson progresses from simple component tests to extension tests, verifies plugin integration in both legacy and new frontend systems, and builds an end-to-end verification workflow in DEVOPS_BACKSTAGE.

## 2. Layered Testing Strategy

You do not need a single test type to verify everything. Choose the smallest scope capable of proving the target behavior.

| Layer | Subject | Goal | Tools |
| --- | --- | --- | --- |
| Unit test | Formatters, mappers, validators, hook logic | Verify inputs/outputs and edge cases | Jest |
| Component test | React components | Verify rendered output and user interactions | React Testing Library |
| API interaction test | Components calling Backstage backend | Verify requests, responses, loading, and errors | MSW + React Testing Library |
| Utility API test | Components using Identity, Catalog, Permission, Config APIs | Verify behavior with fake APIs | `mockApis`, API mocks, `TestApiProvider` |
| Entity extension test | Entity cards/content | Verify entity context and kind filters | `createTestEntityPage`, `renderTestApp` |
| Extension test | Pages, nav items, or other extensions | Verify outputs, inputs, config, and composition | `createExtensionTester` |
| App integration test | Plugins loaded into the frontend app | Verify routes, tabs, feature discovery, and navigation | `renderTestApp`, app tests |
| Browser end-to-end | Running app in a real browser | Verify CSS, routing, and real API round-trips | Playwright |

Good tests focus on observable behavior. For example, when the API returns deployment status `Healthy`, the user should see a healthy status indicator. Tests should assert that visible outcome rather than internal state names or specific child components.

### 2.1. Test Pyramid

~~~mermaid
flowchart TD
    E2E["End-to-end<br/>Playwright: critical flows"] --> APP["App integration<br/>Plugins, routes, entity pages"]
    APP --> EXT["Extension tests<br/>Entity cards/content, pages"]
    EXT --> COMP["Component tests<br/>Render, interaction, states"]
    COMP --> UNIT["Unit tests<br/>Mappers, formatters, validation"]
~~~

Unit and component tests run fast and can execute on every change. App integration tests cover broader composition. E2E tests should focus on high-value journeys such as opening an entity, inspecting deployments, navigating to plugin pages, and handling data loading failures.

## 3. Test Structure and Tooling

Backstage uses Jest as the test runner and React Testing Library to render React components. The Backstage CLI supplies Jest configuration aligned with the monorepo's workspace and package layout.

Typical test file layout:

~~~text
plugins/deployment/
└── src/
    ├── components/
    │   └── DeploymentCard/
    │       ├── DeploymentCard.tsx
    │       └── DeploymentCard.test.tsx
    ├── api/
    │   ├── DeploymentApi.ts
    │   └── DeploymentApi.test.ts
    ├── alpha.tsx
    └── plugin.test.ts
~~~

Conventions:

- Use `.test.ts` for tests without JSX.
- Use `.test.tsx` for tests rendering React components.
- Colocate test files next to the code under test for discoverability and maintenance.
- Use `describe` to group behaviors and `it`/`test` to state expected outcomes.
- Leverage the Jest setup provided by the Backstage CLI; avoid replacing the entire Jest configuration without strong justification.

In scaffolded packages, test scripts are usually already present. In a new workspace, install test dependencies matching the package template and your Backstage version. Do not mix versions of `@backstage/frontend-test-utils`, React Testing Library, and other Backstage packages across different releases.

Starting from Backstage v1.57, the frontend system reached 1.0 and the public API of `@backstage/frontend-test-utils` follows the stable versioning policy. However, specific APIs/blueprints may still be exported from `/alpha` subpaths; check release notes and package export maps before use.

Running tests:

~~~bash
# Run tests via repo script
yarn test

# Run tests for a single package/plugin
yarn test plugins/deployment

# Run a specific test file
yarn test plugins/deployment/src/components/DeploymentCard/DeploymentCard.test.tsx
~~~

`backstage-cli repo test` normally runs changed tests in watch mode during development and runs all tests without watch when the `CI` environment variable is set. You can pass paths to target specific tests under investigation.

## 4. Principles for Writing React Component Tests

### 4.1. Query the UI Using Accessibility Semantics

Prefer querying by role, accessible name, label, or user-visible text:

- `getByRole('button', { name: 'Retry' })`
- `getByRole('heading', { name: 'Deployment status' })`
- `getByLabelText('Search services')`
- `findByText('Deployment is healthy')`

Avoid querying by CSS classes, deep DOM structures, or test IDs whenever roles/labels work. When visual styling changes or components are refactored, semantic queries remain resilient.

### 4.2. Pick the Right Query for Each State

| Query | When to use |
| --- | --- |
| `getBy...` | Element must exist immediately at query time |
| `queryBy...` | Asserting an element does not exist |
| `findBy...` | Element appears asynchronously after a request/state update |

Never call `getBy...` immediately after triggering an async request assuming the response has already arrived. Use `findBy...` to wait until the UI reaches the expected state.

### 4.3. Interact Like a User

Use `userEvent` to simulate clicks, typing, selecting options, and keyboard interactions:

~~~tsx
import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderInTestApp } from '@backstage/frontend-test-utils';
import { DeploymentFilters } from './DeploymentFilters';

describe('DeploymentFilters', () => {
  it('filters deployments by environment', async () => {
    const user = userEvent.setup();

    await renderInTestApp(<DeploymentFilters />);

    await user.selectOptions(
      screen.getByRole('combobox', { name: 'Environment' }),
      'production',
    );

    expect(
      screen.getByRole('option', { name: 'Production' }),
    ).toBeSelected();
  });
});
~~~

This example illustrates simulating interaction. When thoroughly testing filters, assert that the displayed result list changes with the selection rather than just verifying the option is selected.

### 4.4. Test States, Not Internal Implementation Details

A component calling an API typically has these states:

1. Loading: data is being fetched.
2. Success: data is displayed.
3. Empty: request succeeded with no records.
4. Error: request failed and UI shows a message or recovery action.
5. Retry: user can attempt to reload if supported.

Test each state using corresponding inputs or mock responses. Avoid asserting internal state variables, hook names, or how a component splits into subcomponents.

## 5. Testing Standalone Components with renderInTestApp

`renderInTestApp` from `@backstage/frontend-test-utils` renders a component inside a minimal Backstage test app. This helper provides default contexts and Utility APIs so components can use framework features.

Example component displaying deployment status:

~~~tsx
export type DeploymentStatus = 'healthy' | 'degraded' | 'unknown';

export const DeploymentSummary = ({
  status,
}: {
  status: DeploymentStatus;
}) => {
  const message = {
    healthy: 'Deployment is healthy',
    degraded: 'Deployment needs attention',
    unknown: 'Deployment status is unavailable',
  }[status];

  return (
    <section aria-labelledby="deployment-heading">
      <h2 id="deployment-heading">Deployment status</h2>
      <p role="status">{message}</p>
    </section>
  );
};
~~~

Test:

~~~tsx
import { screen } from '@testing-library/react';
import { renderInTestApp } from '@backstage/frontend-test-utils';
import { DeploymentSummary } from './DeploymentSummary';

describe('DeploymentSummary', () => {
  it('shows a healthy deployment status', async () => {
    await renderInTestApp(<DeploymentSummary status="healthy" />);

    expect(
      screen.getByRole('heading', { name: 'Deployment status' }),
    ).toBeInTheDocument();

    expect(screen.getByRole('status')).toHaveTextContent(
      'Deployment is healthy',
    );
  });

  it('explains when deployment status is unavailable', async () => {
    await renderInTestApp(<DeploymentSummary status="unknown" />);

    expect(screen.getByRole('status')).toHaveTextContent(
      'Deployment status is unavailable',
    );
  });
});
~~~

The component is tested via props without spinning up a backend, Catalog entity, or external service. This suits reusable UI components.

### 5.1. When to Use TestApiProvider?

If you only need Utility API context without the full test app, use `TestApiProvider`:

~~~tsx
import { render, screen } from '@testing-library/react';
import {
  mockApis,
  TestApiProvider,
} from '@backstage/frontend-test-utils';
import { UserGreeting } from './UserGreeting';

it('uses the current Backstage identity', () => {
  render(
    <TestApiProvider
      apis={[
        mockApis.identity({
          displayName: 'Platform Developer',
          userEntityRef: 'user:default/developer',
        }),
      ]}
    >
      <UserGreeting />
    </TestApiProvider>,
  );

  expect(
    screen.getByText('Hello, Platform Developer'),
  ).toBeInTheDocument();
});
~~~

For most component tests, prefer passing `apis` into `renderInTestApp` to get the full test app context. `TestApiProvider` is suited for isolated rendering needing only minimal API context.

## 6. Mocking Utility APIs

Frontend plugins commonly consume Utility APIs such as Identity, Catalog, Config, Discovery, Permission, Fetch, Storage, or Analytics. Tests should not call real implementations or rely on external data.

`mockApis` in `@backstage/frontend-test-utils` supplies fakes and Jest mocks for core Utility APIs:

- Call `mockApis.identity(...)` to create a fake identity with preset data.
- Call `mockApis.identity.mock(...)` to create an API whose methods are `jest.fn()`.
- Use `.mockResolvedValue(...)` to control async responses.
- Use `expect(mock.method).toHaveBeenCalledWith(...)` to assert the API was called with expected arguments.

Example mocking the Discovery API:

~~~tsx
import { screen } from '@testing-library/react';
import {
  mockApis,
  renderInTestApp,
} from '@backstage/frontend-test-utils';
import { DiscoveryLabel } from './DiscoveryLabel';

it('uses the configured catalog backend URL', async () => {
  const discovery = mockApis.discovery.mock({
    getBaseUrl: async pluginId => 'https://test.example/api/' + pluginId,
  });

  await renderInTestApp(<DiscoveryLabel />, {
    apis: [discovery],
  });

  expect(await screen.findByText('https://test.example/api/catalog'))
    .toBeInTheDocument();

  expect(discovery.getBaseUrl).toHaveBeenCalledWith('catalog');
});
~~~

For custom plugin APIs, provide a `[apiRef, implementation]` tuple in `apis`:

~~~tsx
import { renderInTestApp } from '@backstage/frontend-test-utils';
import { deploymentApiRef } from '../api';
import { DeploymentPage } from './DeploymentPage';

it('renders deployment data from the plugin API', async () => {
  const deploymentApi = {
    getStatus: jest.fn().mockResolvedValue({
      status: 'healthy',
      revision: 'a1b2c3d',
    }),
  };

  await renderInTestApp(<DeploymentPage />, {
    apis: [[deploymentApiRef, deploymentApi]],
  });

  expect(await screen.findByText('a1b2c3d')).toBeInTheDocument();
  expect(deploymentApi.getStatus).toHaveBeenCalled();
});
~~~

Tuple implementations only need to define the methods actually called by the component. This avoids implementing the full interface when only a small subset is exercised.

`renderInTestApp` and `renderTestApp` also include default fakes: toasts are collected in memory, storage is isolated per test app, and the error API can collect errors for assertion. If a test needs to verify notification display or real `localStorage`, inject the appropriate API implementation instead of relying on default fakes.

### 6.1. Mocking the Catalog API

When a component queries entities or relations via the Catalog API, use `catalogApiMock`:

~~~tsx
import { screen } from '@testing-library/react';
import {
  renderInTestApp,
  mockApis,
} from '@backstage/frontend-test-utils';
import { catalogApiMock } from '@backstage/plugin-catalog-react/testUtils';
import { MyEntitiesList } from './MyEntitiesList';

it('shows components owned by the current user', async () => {
  await renderInTestApp(<MyEntitiesList />, {
    apis: [
      mockApis.identity({
        userEntityRef: 'user:default/developer',
      }),
      catalogApiMock({
        entities: [
          {
            apiVersion: 'backstage.io/v1alpha1',
            kind: 'Component',
            metadata: { name: 'payment-service' },
            spec: {
              type: 'service',
              owner: 'user:default/developer',
            },
          },
        ],
      }),
    ],
  });

  expect(await screen.findByText('payment-service')).toBeInTheDocument();
});
~~~

This test verifies what the user sees when Identity and Catalog return known data without connecting to a real Catalog backend.

## 7. Testing HTTP with MSW

When components call Backstage backends over HTTP, MSW lets you test requests and responses at the network boundary. Rather than mocking internal functions of an API client, MSW intercepts real outgoing requests and returns controlled server responses.

Example component calling a deployment endpoint:

~~~tsx
import { useEffect, useState } from 'react';
import { coreApis, useApi } from '@backstage/frontend-plugin-api';

export const DeploymentPage = () => {
  const discoveryApi = useApi(coreApis.discovery);
  const fetchApi = useApi(coreApis.fetch);
  const [status, setStatus] = useState<string>();

  useEffect(() => {
    let active = true;

    const load = async () => {
      const baseUrl = await discoveryApi.getBaseUrl('deployment');
      const response = await fetchApi.fetch(baseUrl + '/status');

      if (!response.ok) {
        throw new Error('Deployment API returned ' + response.status);
      }

      const data = (await response.json()) as { status: string };
      if (active) {
        setStatus(data.status);
      }
    };

    load().catch(() => {
      if (active) {
        setStatus('unavailable');
      }
    });

    return () => {
      active = false;
    };
  }, [discoveryApi, fetchApi]);

  if (!status) {
    return <p role="status">Loading deployment status</p>;
  }

  return <p role="status">Deployment: {status}</p>;
};
~~~

This is a minimal example illustrating the HTTP flow; in real plugins, extract request logic into a dedicated API client and apply standard cancellation/error handling.

### 7.1. Configuring the MSW Server

~~~tsx
import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';
import {
  registerMswTestHooks,
  renderInTestApp,
} from '@backstage/frontend-test-utils';
import { screen } from '@testing-library/react';
import { DeploymentPage } from './DeploymentPage';

const server = setupServer();
registerMswTestHooks(server);

describe('DeploymentPage', () => {
  it('renders the deployment status returned by the backend', async () => {
    server.use(
      http.get('*/api/deployment/status', () =>
        HttpResponse.json({ status: 'healthy' }),
      ),
    );

    await renderInTestApp(<DeploymentPage />);

    expect(
      await screen.findByText('Deployment: healthy'),
    ).toBeInTheDocument();
  });
});
~~~

`registerMswTestHooks` sets up and tears down the MSW server around each test. Handlers reset between tests so previous responses do not leak into subsequent tests. The `*/api/deployment/status` pattern is independent of the host returned by the Discovery API.

### 7.2. Testing HTTP Errors

~~~tsx
it('shows an unavailable status when the backend fails', async () => {
  server.use(
    http.get('*/api/deployment/status', () =>
      new HttpResponse(null, { status: 503 }),
    ),
  );

  await renderInTestApp(<DeploymentPage />);

  expect(
    await screen.findByText('Deployment: unavailable'),
  ).toBeInTheDocument();
});
~~~

Include tests for:

- Successful responses with complete data.
- Empty responses or missing fields.
- HTTP 401/403 if the UI handles permissions.
- HTTP 404 when a resource is unregistered.
- HTTP 5xx or network errors.
- Retries or refreshes if the component provides those controls.

MSW keeps tests isolated from real services. Never let tests send requests to production or staging APIs.

## 8. Testing Components Dependent on Catalog Entities

Components on entity pages typically use `useEntity` or `EntityProvider` to retrieve the active entity. In isolated tests, components must be placed inside entity context.

In the new frontend system, the simplest way is `createTestEntityPage` from `@backstage/plugin-catalog-react/testUtils`. This helper creates a test page at `/`, provides `EntityProvider`, and accepts entity card/content extensions via input redirects.

Sample entity:

~~~ts
const paymentEntity = {
  apiVersion: 'backstage.io/v1alpha1',
  kind: 'Component',
  metadata: {
    name: 'payment-service',
    annotations: {
      'platform.acme.example/deployment-id': 'payments-prod',
    },
  },
  spec: {
    type: 'service',
    lifecycle: 'production',
    owner: 'group:default/team-payments',
  },
} as const;
~~~

Entity card test:

~~~tsx
import { screen } from '@testing-library/react';
import { renderTestApp } from '@backstage/frontend-test-utils';
import { createTestEntityPage } from '@backstage/plugin-catalog-react/testUtils';
import { deploymentCard } from './alpha';

describe('Deployment card', () => {
  it('renders for a Component entity', async () => {
    renderTestApp({
      extensions: [
        createTestEntityPage({ entity: paymentEntity }),
        deploymentCard,
      ],
    });

    expect(
      await screen.findByText('Deployment status'),
    ).toBeInTheDocument();
  });
});
~~~

Entity content extensions can be tested identically by swapping the card extension for the content extension.

### 8.1. Verifying Entity Filters

Entity cards/content usually apply only to certain kinds or types. Test both matching and non-matching cases:

| Entity | Expected result |
| --- | --- |
| `kind: Component`, `spec.type: service` | Renders deployment card |
| `kind: API` | Does not render Component-only card |
| `kind: Resource` | Does not render if filter accepts only Components |
| Component missing required annotation | Renders empty state or hides per design |

`createTestEntityPage` honors extension filters. Pass other entity kinds into tests to confirm cards/content do not appear outside their intended scope.

### 8.2. When to Use EntityProvider Directly

In legacy component tests or small unit tests, you can render the component inside `EntityProvider`:

~~~tsx
import { render, screen } from '@testing-library/react';
import { EntityProvider } from '@backstage/plugin-catalog-react';
import { DeploymentEntityCard } from './DeploymentEntityCard';

it('reads the deployment annotation from the entity', () => {
  render(
    <EntityProvider entity={paymentEntity}>
      <DeploymentEntityCard />
    </EntityProvider>,
  );

  expect(screen.getByText('payments-prod')).toBeInTheDocument();
});
~~~

`EntityProvider` supplies only entity context. If the component also consumes Utility APIs, routes, or Backstage themes, add the necessary providers or use `renderInTestApp`/`renderTestApp` for an environment closer to the real app.

## 9. Testing Extensions in the New Frontend System

The new frontend system models plugins via extensions and blueprints. Standalone component tests only prove the React UI works; extension tests verify the extension is built properly, accepts configuration, receives inputs, and produces expected outputs.

### 9.1. createExtensionTester

`createExtensionTester` from `@backstage/frontend-test-utils` builds a harness for testing an extension. You can then render its React output via `renderInTestApp`:

~~~tsx
import { screen } from '@testing-library/react';
import {
  createExtensionTester,
  renderInTestApp,
} from '@backstage/frontend-test-utils';
import { toolsPage } from './alpha';

it('renders the tools page extension', async () => {
  const tester = createExtensionTester(toolsPage);

  await renderInTestApp(tester.reactElement());

  expect(screen.getByText('Developer tools')).toBeInTheDocument();
});
~~~

If the extension output is not a React element, retrieve it via `.get(dataRef)` instead of `.reactElement()`. You can add dependent extensions via `.add(...)`, pass extension config, and mock APIs via the `apis` option.

### 9.2. Testing Extension Composition

An extension can accept inputs from other extensions. When testing composition:

1. Create a tester from the main extension.
2. Use `.add(...)` to add child extensions supplying inputs.
3. Render the React output if the extension produces React elements.
4. Use `.query(extension)` to inspect outputs of added extensions.
5. Verify both rendered UI and data exchanged between extensions.

Do not spin up the entire application extension tree just to test one extension. Small testers keep tests decoupled from unrelated plugins.

### 9.3. Testing Extension Config

If an extension accepts config, pass it when instantiating the tester:

~~~tsx
const tester = createExtensionTester(deploymentPage, {
  config: {
    title: 'Production deployments',
  },
});

await renderInTestApp(tester.reactElement(), {
  config: {
    app: {
      title: 'DEVOPS_BACKSTAGE test',
    },
  },
});

expect(
  await screen.findByText('Production deployments'),
).toBeInTheDocument();
~~~

Extension config and app-level config are separate layers. Test both if the extension relies on defaults or app overrides.

### 9.4. Testing Plugin-Provided Utility APIs

If a plugin exports its own Utility API, provide mock/fake helpers for consumer tests. Common patterns include:

- `attachMockApiFactory` to create realistic fake implementations.
- `createApiMock` to create Jest mocks whose methods are `jest.fn()`.
- Exporting helpers from a test entry point of the package.

This allows apps or consuming plugins to test components without standing up real services.

## 10. Integrating Plugins into Apps Using the New Frontend System

Newer Backstage apps use the new frontend system. Plugins are installed as dependencies of `packages/app`, then discovered via feature discovery or added manually to `createApp`.

### 10.1. Installing the Frontend Package

~~~bash
yarn --cwd packages/app add @backstage/plugin-example
~~~

Replace `@backstage/plugin-example` with the actual plugin package name. Frontend plugins go into the `packages/app` workspace; backend packages, if any, go into `packages/backend`.

### 10.2. Feature Discovery

New apps usually enable feature discovery in `app-config.yaml`:

~~~yaml
app:
  packages: all
~~~

When feature discovery is active and the app is built with the Backstage CLI, plugin packages added to app dependencies are automatically discovered and installed.

You can narrow discovery:

~~~yaml
app:
  packages:
    include:
      - '@backstage/plugin-catalog'
      - '@backstage/plugin-scaffolder'
      - '@backstage/plugin-example'
~~~

Or exclude packages you do not want auto-discovered using `exclude`. Before editing, check whether the app currently uses `all`, `include`, or `exclude`; avoid creating conflicting configurations.

### 10.3. Manual Installation via createApp

When feature discovery is off or explicit feature ordering is needed, import the plugin and pass it to `features`:

~~~tsx
import { createApp } from '@backstage/frontend-defaults';
import examplePlugin from '@backstage/plugin-example/alpha';

const app = createApp({
  features: [examplePlugin],
});

export default app.createRoot();
~~~

Some plugins export default from the main entry point, while newer ones use `/alpha` or another subpath. Use the exact export documented in the package README. Do not blindly append `/alpha` if the package does not provide that export.

Plugins that are both auto-discovered and manually imported can be deduplicated by the app. Still, adopt a consistent management approach so maintainers know where plugins are installed.

### 10.4. Verifying Pages and Navigation

Plugins providing page extensions can automatically register navigation items in the new frontend system. App owners can configure extensions under `app.extensions`:

~~~yaml
app:
  extensions:
    - page:example:
        config:
          path: /example
~~~

Extension IDs and config schemas must come from the plugin's documentation. Do not assume every plugin uses `page:example` or exposes an identical `path` field.

## 11. Integrating Plugins into the Software Catalog in the New Frontend System

The Catalog plugin provides two widely used blueprints:

- `EntityCardBlueprint`: creates cards displayed in entity overview.
- `EntityContentBlueprint`: creates tabs/content on the entity page.

Both blueprints are exported from `@backstage/plugin-catalog-react/alpha` in supporting current versions. Check exports and API status against the release your app uses.

### 11.1. Entity Card

Example creating a deployment card scoped to Components:

~~~tsx
import { compatWrapper } from '@backstage/core-compat-api';
import { EntityCardBlueprint } from '@backstage/plugin-catalog-react/alpha';

export const deploymentCard = EntityCardBlueprint.make({
  name: 'deployment',
  params: {
    filter: 'kind:component',
    loader: async () =>
      import('./components/DeploymentCard').then(m =>
        compatWrapper(<m.DeploymentCard />),
      ),
  },
});
~~~

`filter` determines which entities can display the card. `loader` lazy-loads the component when needed. `compatWrapper` helps when a component uses legacy APIs/contexts during migration to the new frontend system; if the component is purely new-system, use the native rendering style for your package/version rather than adding unnecessary wrappers.

### 11.2. Entity Content

Example creating a Kubernetes/deployment tab:

~~~tsx
import { compatWrapper } from '@backstage/core-compat-api';
import { EntityContentBlueprint } from '@backstage/plugin-catalog-react/alpha';

export const deploymentContent = EntityContentBlueprint.make({
  name: 'deployment',
  params: {
    defaultPath: '/deployment',
    defaultTitle: 'Deployment',
    defaultGroup: 'deployment',
    filter: 'kind:component',
    loader: async () =>
      import('./components/DeploymentContent').then(m =>
        compatWrapper(<m.DeploymentContent />),
      ),
  },
});
~~~

Entity content is part of the entity page, not a standalone page. It must not declare its own page router adapter; the entity page's adapter manages route context.

### 11.3. Packaging Extensions into a Plugin

After creating extensions, export them through a plugin instance:

~~~tsx
import { createFrontendPlugin } from '@backstage/frontend-plugin-api';
import { deploymentCard, deploymentContent } from './entityExtensions';

export default createFrontendPlugin({
  pluginId: 'deployment',
  title: 'Deployment',
  info: {
    packageJson: () => import('../package.json'),
  },
  extensions: [
    deploymentCard,
    deploymentContent,
  ],
});
~~~

The plugin instance is the package's default export. `pluginId` must be unique within the app; extensions are namespaced under the plugin ID unless given an explicit namespace. The app then installs this package via feature discovery or imports the plugin instance into `createApp({ features: [...] })`.

### 11.4. Tab Groups and Icons

`defaultGroup` organizes tabs by purpose such as `overview`, `quality`, `deployment`, or `documentation`. Apps can override groups via `app.extensions[...].config.group`.

If extensions declare icons, the entity page must enable icon display and icons must exist in the Icons API/bundle:

~~~yaml
app:
  extensions:
    - page:catalog/entity:
        config:
          showNavItemIcons: true
          groups:
            - overview:
                title: Overview
            - deployment:
                title: Deployment
~~~

Group names and config must follow the schema of the installed Catalog plugin version. Test entity extensions with `createTestEntityPage` to verify cards/tabs appear for the right entity kinds.

## 12. Integrating Plugins into the Legacy Frontend System

Some Backstage apps still use the legacy frontend system with `EntityPage.tsx`, `EntityLayout`, `EntitySwitch`, and `EntityLayout.Route`. Older plugins or third-party plugins lacking new frontend system support may require this approach.

### 12.1. Adding a Plugin to EntityPage

Example:

~~~tsx
import {
  EntityLayout,
  EntitySwitch,
  isKind,
} from '@backstage/plugin-catalog';
import { DeploymentContent } from '@internal/plugin-deployment';

const componentPage = (
  <EntityLayout>
    <EntityLayout.Route path="/" title="Overview">
      <ComponentOverview />
    </EntityLayout.Route>

    <EntityLayout.Route path="/deployment" title="Deployment">
      <DeploymentContent />
    </EntityLayout.Route>
  </EntityLayout>
);

export const entityPage = (
  <EntitySwitch>
    <EntitySwitch.Case
      if={isKind('component')}
      children={componentPage}
    />
    <EntitySwitch.Case>
      {defaultEntityPage}
    </EntitySwitch.Case>
  </EntitySwitch>
);
~~~

This is an illustrative layout. `ComponentOverview` and `defaultEntityPage` represent existing app content. In real apps, add the route into the existing `componentPage` instead of replacing the entire entity page.

### 12.2. Targeting the Right Entity Kind

`EntitySwitch` displays different pages per `Component`, `API`, `Group`, `User`, `System`, or `Domain`. If a plugin applies only to Components, do not attach it to every entity page.

If the plugin calls `useEntity`, the component must render inside the entity page to receive entity context. When rendering directly in tests, supply `EntityProvider` or use a test entity page.

### 12.3. Testing Legacy Integration

For legacy apps, test components and entity context individually first, then verify `EntityPage` wiring in the app. You can use test wrappers from `@backstage/test-utils` and `EntityProvider` depending on package version. If the app defines a local `wrapInTestApp` helper, use it to supply themes, routing, and core app providers.

Never assume a standalone component test proves the route was wired into `EntityPage.tsx`. Write dedicated page integration tests or smoke tests.

## 13. Testing Routes and Navigation

Components calling `useRouteRef` or route refs require corresponding routes mounted in tests. `renderInTestApp` and `renderTestApp` support the `mountedRoutes` option.

Example:

~~~tsx
import { screen } from '@testing-library/react';
import { renderInTestApp } from '@backstage/frontend-test-utils';
import { detailsRouteRef } from './routes';
import { DeploymentLink } from './DeploymentLink';

it('links to the deployment details page', async () => {
  await renderInTestApp(<DeploymentLink />, {
    mountedRoutes: {
      '/deployment/details': detailsRouteRef,
    },
  });

  expect(
    await screen.findByRole('link', { name: 'View deployment' }),
  ).toHaveAttribute('href', '/deployment/details');
});
~~~

Navigation tests in the new frontend system can use the in-memory `AppHistoryApi` from the render result. This verifies navigation without creating separate browser histories or running a server.

~~~tsx
import { act, screen } from '@testing-library/react';
import { coreApis } from '@backstage/frontend-plugin-api';
import { renderTestApp } from '@backstage/frontend-test-utils';
import { toolsPage } from './alpha';

it('navigates to the tool details view', async () => {
  const { apis } = renderTestApp({
    extensions: [toolsPage],
    initialRouteEntries: ['/tools'],
  });

  const appHistory = apis.get(coreApis.appHistory)!;

  expect(await screen.findByText('All tools')).toBeInTheDocument();

  await act(async () => {
    appHistory.navigate('/tools/details');
  });

  expect(await screen.findByText('Tool details')).toBeInTheDocument();
});
~~~

Do not wrap components in a separate `MemoryRouter` if the test app already provides routing/history. Two independent histories can desynchronize route refs and URLs.

### 13.1. Page Router Context in Tests

Since frontend system 1.0, the app owns shared browser history via `AppHistoryApi`. Each page can choose its own router adapter. `renderInTestApp` does not automatically install a page's router adapter; if a component requires React Router context, wrap it in the exact adapter used in production and set `mountPath` to the route pattern:

~~~tsx
import { renderInTestApp } from '@backstage/frontend-test-utils';
import { ReactRouterV6PageRouter } from '@backstage/frontend-adapter-react-router-v6';
import { EntityHeader } from './EntityHeader';

await renderInTestApp(
  <ReactRouterV6PageRouter>
    <EntityHeader />
  </ReactRouterV6PageRouter>,
  {
    mountPath: '/catalog/:namespace/:kind/:name',
    initialRouteEntries: ['/catalog/default/component/payment-service'],
  },
);
~~~

If the page uses TanStack Router or another router, use the corresponding adapter. Standalone component tests may not require a router at all; only add an adapter when the component actually uses router-specific hooks or relative links.

## 14. Testing Permissions and Feature Visibility

Plugins may hide tabs or buttons when users lack permissions. Test both outcomes:

| Principal | Permission | Expected result |
| --- | --- | --- |
| Platform admin | Allow | Sees tab and allowed actions |
| Service owner | Allow read | Views service data |
| Non-owner developer | Deny write | Cannot see or invoke mutation buttons |
| Anonymous/guest | Deny | Cannot see authenticated content |

Mocking the Permission API:

~~~tsx
import { renderInTestApp, mockApis } from '@backstage/frontend-test-utils';
import { AuthorizeResult } from '@backstage/plugin-permission-common';
import { screen } from '@testing-library/react';
import { DeploymentActions } from './DeploymentActions';

it('hides the deploy button when permission is denied', async () => {
  const permissionApi = mockApis.permission.mock({
    authorize: async () => ({ result: AuthorizeResult.DENY }),
  });

  await renderInTestApp(<DeploymentActions />, {
    apis: [permissionApi],
  });

  expect(
    screen.queryByRole('button', { name: 'Deploy' }),
  ).not.toBeInTheDocument();
});
~~~

Mock APIs only verify how the frontend reacts to permission results. The backend must still enforce authorization on APIs/actions; hiding UI buttons is not a security measure.

## 15. App Integration Testing

After testing components and extensions individually, verify the plugin is discovered and rendered properly in the app.

### 15.1. Checking Dependencies and Feature Registration

- Frontend package is listed in `packages/app/package.json`.
- Backend package (if any) is listed in `packages/backend/package.json`.
- Feature discovery includes the package or the plugin is added to `features`.
- Export path matches the package/version.
- Plugin IDs and extension IDs have no collisions.
- Extension filters match target entity kinds/types.
- Backend routes/services called by the frontend are registered.

### 15.2. Testing Plugin Pages or Extensions in Test App

`renderTestApp` can spin up a test app from a list of extensions:

~~~tsx
import { screen } from '@testing-library/react';
import { renderTestApp } from '@backstage/frontend-test-utils';
import { examplePage } from './alpha';

it('installs the example page extension', async () => {
  renderTestApp({
    extensions: [examplePage],
    initialRouteEntries: ['/example'],
  });

  expect(
    await screen.findByRole('heading', { name: 'Example plugin' }),
  ).toBeInTheDocument();
});
~~~

This test verifies the extension participates in the test app and its route renders. It does not replace running the real app to verify bundling, reverse proxies, environment config, or backend deployment.

Starting in Backstage v1.57, `renderInTestApp`, `renderTestApp`, and `createExtensionTester` fail tests when the app/extension tree encounters initialization errors, including cases that previously only logged warnings such as `EXTENSION_IGNORED`. Fix the underlying cause in test setup; only use `isExpectedError` when an error is genuinely intentional and specifically identified.

### 15.3. Local Smoke Testing

Once automated tests pass:

1. Start the backend and frontend using workspace scripts.
2. Open the plugin page or Catalog entity page.
3. Verify navigation and routes.
4. Open an entity with matching kind/type and verify tabs/cards.
5. Inspect API requests in browser DevTools network tab and backend logs.
6. Open a non-matching entity to verify filtering.
7. Test empty responses and error responses to confirm UI handling.

If the plugin integrates with a backend, smoke tests should target sandbox endpoints and test data, never production tokens.

## 16. End-to-End Testing with Playwright

Playwright is suitable for testing critical flows in a real browser, for example:

- Developer opens Software Catalog.
- Searches for `payment-service`.
- Opens the entity page.
- Switches to the Deployment tab.
- Checks release status.
- Clicks a link to pipeline or deployment details.

Example:

~~~ts
import { test, expect } from '@playwright/test';

test('developer can open the deployment tab', async ({ page }) => {
  await page.goto('/catalog/default/component/payment-service');

  await expect(
    page.getByRole('heading', { name: 'Payment Service' }),
  ).toBeVisible();

  await page.getByRole('link', { name: 'Deployment' }).click();

  await expect(
    page.getByRole('heading', { name: 'Deployment status' }),
  ).toBeVisible();
});
~~~

URLs and role selectors must match your actual app configuration. E2E tests require a running app, registered test entities, and mocked or sandboxed API dependencies. Keep E2E tests focused on high-value user journeys; do not duplicate every edge case already covered by component tests.

## 17. Test Quality and Common Errors

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `useApi` reports missing provider | Component rendered with raw RTL | Use `renderInTestApp`, `TestApiProvider`, or proper API context |
| `useEntity` reports missing entity context | Component outside Catalog entity page | Use `createTestEntityPage` or `EntityProvider` |
| Test cannot find text right after render | Async request/state update | Use `findBy...` instead of `getBy...` |
| Test hangs when calling API | Request unmocked or promise never resolves | Add MSW handler or mock API method |
| Test hits real network | Missing MSW handler for endpoint | Use `registerMswTestHooks`; add handlers for every request |
| MSW handler leaks across tests | Handlers not reset between tests | Use lifecycle hooks and define handlers per test |
| Entity card missing | Filter mismatches kind/type or extension unattached | Check entity fixture and extension registration |
| Entity content loses tab route | Content extension declares improper router adapter | Use entity page's adapter; avoid mis-scoped nested routers |
| Route link empty/unresolved | Route ref not mounted in test | Pass `mountedRoutes` |
| App integration test reports duplicate extension ID | Two extensions share ID/name in namespace | Rename extension and check plugin namespace |
| Component tests pass but app misses plugin | Package undiscovered or not manually imported | Check `app.packages`, dependencies, and `features` |
| Permission test always allows | Test relies on default fake API | Inject mock Permission API with explicit result |
| Test relies on CSS classes | Assertion coupled to implementation | Query by role, accessible name, and visible text |
| Flaky tests | Fixed timeouts or uncontrolled requests | Use `findBy...`, mock responses, and reset handlers |
| Snapshots break constantly | Snapshots cover excessive markup | Write assertions for key behaviors |

### 17.1. Anti-Patterns to Avoid

- Do not use `setTimeout` to wait for components to render.
- Do not call real APIs from unit/component tests.
- Do not assert internal state or hook names.
- Do not query the DOM with long CSS selectors when roles/labels exist.
- Do not mock every child component, stripping integration value from tests.
- Do not share a single mutable mock instance across tests if state can leak.
- Do not ignore console errors or extension/context warnings; they usually indicate missing test setup.
- Do not treat component tests as proof that app routes or feature discovery are wired properly.

## 18. Frontend Plugin Development Workflow for DEVOPS_BACKSTAGE

~~~mermaid
flowchart TD
    A["Build component/API contract"] --> B["Unit test logic and mappers"]
    B --> C["Component tests with renderInTestApp"]
    C --> D["Mock Utility APIs and HTTP with MSW"]
    D --> E["Test entity card/content or extension"]
    E --> F["Register plugin in frontend app"]
    F --> G["Verify feature discovery and routes"]
    G --> H["Smoke test app locally"]
    H --> I["E2E tests for critical flows"]
    I --> J["CI runs tests and build"]
~~~

Execution sequence:

1. Create components with clear props/API contracts.
2. Test formatters, mappers, and validators independently.
3. Test components across loading/success/empty/error states.
4. Mock Utility APIs and external HTTP calls.
5. Test entity context, filters, and permissions.
6. Create entity card/content or page extensions.
7. Install and register the plugin in the app matching the active frontend system.
8. Test routes, navigation, and configuration.
9. Run the app locally to check CSS, network requests, and backend round-trips.
10. Write Playwright tests for critical user journeys.

## 19. Pre-Merge Checklist

### Components and APIs

- [ ] Components render accurate content and semantics.
- [ ] Loading, success, empty, and error states are tested.
- [ ] Interactions are tested via user events.
- [ ] API success/error paths are mocked with MSW or appropriate API fakes.
- [ ] No real requests hit external environments.
- [ ] Accessibility roles, labels, and keyboard interactions are valid.

### Backstage Context and Extensions

- [ ] Utility APIs are properly mocked.
- [ ] Entity context supplies the right entities.
- [ ] Entity cards/content filter accurately by kind/type.
- [ ] Permission allow/deny states are verified.
- [ ] Route refs are mounted and navigate accurately.
- [ ] Extension configuration and composition are tested if used.

### App Integration

- [ ] Plugin package is installed in the right workspace.
- [ ] Feature discovery or manual registration works.
- [ ] Legacy `EntityPage` / new frontend blueprints are properly integrated.
- [ ] Backend plugin/API routes are registered if required.
- [ ] Navigation and entity tabs/cards appear properly.
- [ ] Local app runs with zero extension/config errors.

### CI and Operations

- [ ] Tests execute through Backstage CLI.
- [ ] Tests are order-independent and isolated from cross-suite state.
- [ ] MSW handlers reset between tests.
- [ ] App/package build succeeds.
- [ ] E2E tests cover critical flows.
- [ ] No secrets or production endpoints exist in fixtures/test configs.

## 20. Guided Practice Lab

Develop a `deployment` frontend plugin for DEVOPS_BACKSTAGE to display deployment status for Components.

1. Create the plugin package and `DeploymentCard` component.
2. Define a deployment API client with a `getStatus(entityRef)` method.
3. Write unit tests for mapping responses to display statuses.
4. Write component tests for healthy, degraded, loading, and unavailable states.
5. Use `renderInTestApp` and mock required Utility APIs.
6. Use MSW to mock the backend deployment endpoint.
7. Create a `payment-service` entity fixture with a deployment ID annotation.
8. Create an entity card or entity content extension filtered to Components.
9. Use `createTestEntityPage` and `renderTestApp` to test the extension.
10. Verify non-Component entities do not display the card.
11. Add the plugin to the app via feature discovery or `createApp({ features })`.
12. If the app uses the legacy frontend, add the tab to `EntityPage.tsx` via `EntityLayout.Route`.
13. Test deployment details routes and permissions.
14. Start the local app, verify the tab, API calls, and backend error handling.
15. Write a Playwright test opening `payment-service` and viewing the Deployment tab.

**Expected Outcome:** Learners can test React components in isolation, mock Utility APIs and HTTP calls, test entity cards/content, integrate plugins into the right frontend system, and verify behavior inside the DEVOPS_BACKSTAGE application.

## References

- [Backstage – Testing Frontend Plugins](https://backstage.io/docs/frontend-system/building-plugins/testing/)
- [Backstage – Testing with Utility APIs](https://backstage.io/docs/frontend-system/utility-apis/testing/)
- [Backstage – Frontend Plugins](https://backstage.io/docs/frontend-system/architecture/plugins/)
- [Backstage – Common Extension Blueprints](https://backstage.io/docs/frontend-system/building-plugins/common-extension-blueprints/)
- [Backstage – Installing Plugins](https://backstage.io/docs/frontend-system/building-apps/installing-plugins/)
- [Backstage – Integrate into the Software Catalog (Legacy)](https://backstage.io/docs/plugins/integrating-plugin-into-software-catalog/)
- [Backstage – Test Module](https://backstage.io/docs/tooling/cli/module-test/)
- [Backstage – Release v1.57.0](https://backstage.io/docs/releases/v1.57.0-changelog/)
- [Backstage – Golden Path: Frontend Plugin Testing](https://backstage.io/docs/golden-path/plugins/frontend/testing/)
- [Backstage – Frontend System Migration Guide](https://backstage.io/docs/frontend-system/building-apps/migrating/)
- [React Testing Library](https://testing-library.com/docs/react-testing-library/intro/)
- [MSW – Mock Service Worker](https://mswjs.io/docs/)
- [Playwright – Writing Tests](https://playwright.dev/docs/writing-tests)
