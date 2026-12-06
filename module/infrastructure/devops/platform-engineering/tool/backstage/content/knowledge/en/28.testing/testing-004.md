# Testing Plugin UI with Loading, Error, and Unauthorized States

## Learning Objectives

After completing this lesson, you will be able to:

- Distinguish data loading, permission loading, error, permission denied, and empty states.
- Design UI that provides clear feedback in each state.
- Use `renderInTestApp` and `renderTestApp` to test components inside a Backstage app.
- Mock Utility APIs and plugin-specific APIs using `mockApis`.
- Use React Testing Library to wait for asynchronous results and assert UI via roles, labels, and visible content.
- Test permissions using `usePermission` and `RequirePermission`.
- Test behavior when APIs are pending, rejected, retried, or returning data.
- Test Frontend System extensions using `createExtensionTester`.
- Design accessibility tests and avoid masking security failures in the UI.
- Distinguish component tests, extension tests, and end-to-end tests.

## 1. Why Must UI States Be Tested?

A plugin in **DEVOPS_BACKSTAGE** might display deployment status, service details, build history, or a workload restart button. Data is typically fetched asynchronously from the backend, while action permissions are determined by the Permission Framework.

A component tested only in its success state can still suffer from several issues in production:

- Users see a blank page while requests are in flight.
- Requests fail yet the UI fails to explain how to recover.
- A restart button appears before permissions are verified.
- Unauthorized users can still trigger an operation from the UI.
- A permission service outage is presented as if the user lacked permissions.
- The UI retains stale data from a previous entity before the new entity's data loads.

Therefore, you must test the entire lifecycle of a UI region: loading, loaded, empty, data fetch error, checking permissions, denied, and allowed to execute actions.

## 2. Distinguishing the States to Test

Do not lump every non-data state into a single fallback state.

| State | Meaning | What the UI Should Show |
| --- | --- | --- |
| Loading data | Request to fetch data is in flight | Progress indicator or skeleton with loading message |
| Loading permission | Permission Framework has not returned a decision yet | Disallow executing action; optionally indicate permission check in progress |
| Success | Data loaded successfully | Content and eligible actions |
| Empty | Request succeeded with no data | Empty state and guidance on next steps |
| Data error | Backend or network returned an error | Understandable message, retry button if appropriate |
| Permission denied | Policy returned DENY | Hide or disable action, explain missing permission |
| Permission error | Unable to obtain decision due to permission service failure | Report unable to verify permission; keep action disabled |
| Action error | User is permitted yet action execution failed | Preserve context, show error and retry instructions |

**DENY and error are two distinct outcomes.** DENY is a valid policy decision. A permission error may result from an unavailable permission backend, timeout, or connection error. Never display "You do not have permission" when no decision has been received.

### 2.1. Rules for Loading States

- Tell the user which data is currently loading.
- Use a meaningful progress indicator or skeleton; do not leave the content area blank.
- Keep layout stable to avoid content jumping.
- For permission-gated actions, disallow clicks while permissions are still loading.
- Do not use fixed timeouts in tests to simulate slow requests; control Promises inside mocks instead.

### 2.2. Rules for Error States

- Display errors in language users can understand.
- Preserve the context of the page or entity being viewed.
- Allow retrying when the operation is safe to repeat.
- Do not expose stack traces, access tokens, or internal details in displayed messages.
- Distinguish data-fetching errors from action-execution errors.

### 2.3. Rules for Permission States

An action should only be enabled after permissions are verified and the result is ALLOW.

For resource permissions, you must pass the exact entity reference or resource reference. `usePermission` returns `allowed: false` when `resourceRef` is missing; this does not mean the policy denied the user. The hook uses stale-while-revalidate to reduce flicker during permission re-checks.

To hide an entire UI region when a user is unauthorized, you can use `RequirePermission`:

~~~tsx
import { RequirePermission } from '@backstage/plugin-permission-react';

<RequirePermission
  permission={deploymentRestartPermission}
  resourceRef={entityRef}
  errorPage={<p>You cannot restart this deployment.</p>}
>
  <RestartDeploymentAction />
</RequirePermission>
~~~

Use `usePermission` when the component needs to present loading, error, and disabled states itself. Use `RequirePermission` when protecting an entire UI section and providing fallback content when disallowed.

## 3. Designing a Testable Component

For example, the Deployment plugin displays the status of a Catalog Component and allows restarting the workload.

Suppose the plugin's shared package exports:

- `deploymentApiRef`: API for reading status and sending restart commands.
- `deploymentRestartPermission`: ResourcePermission authorizing restarting a deployment.

Illustrative API contract:

~~~ts
export type DeploymentStatus = {
  state: 'healthy' | 'failed';
  version: string;
};

export interface DeploymentApi {
  getStatus(entityRef: string): Promise<DeploymentStatus | undefined>;
  restart(entityRef: string): Promise<void>;
}
~~~

### 3.1. Component Handling Loading, Errors, and Permissions

~~~tsx
import { useCallback, useEffect, useState } from 'react';
import { useApi } from '@backstage/frontend-plugin-api';
import { usePermission } from '@backstage/plugin-permission-react';
import {
  deploymentApiRef,
  deploymentRestartPermission,
} from '@internal/plugin-deployment-react';
import type {
  DeploymentApi,
  DeploymentStatus,
} from '@internal/plugin-deployment-react';

export function DeploymentPanel({ entityRef }: { entityRef: string }) {
  const api = useApi(deploymentApiRef);
  const {
    loading: permissionLoading,
    allowed: canRestart,
    error: permissionError,
  } = usePermission({
    permission: deploymentRestartPermission,
    resourceRef: entityRef,
  });

  const [status, setStatus] = useState<DeploymentStatus>();
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(false);
  const [restarting, setRestarting] = useState(false);
  const [actionError, setActionError] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError(false);

    try {
      setStatus(await api.getStatus(entityRef));
    } catch {
      setLoadError(true);
    } finally {
      setLoading(false);
    }
  }, [api, entityRef]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleRestart = async () => {
    setRestarting(true);
    setActionError(false);

    try {
      await api.restart(entityRef);
      await load();
    } catch {
      setActionError(true);
    } finally {
      setRestarting(false);
    }
  };

  if (loading) {
    return (
      <p role="status" aria-live="polite">
        Loading deployment status…
      </p>
    );
  }

  if (loadError) {
    return (
      <section>
        <p role="alert">Could not load deployment status.</p>
        <button type="button" onClick={() => void load()}>
          Retry
        </button>
      </section>
    );
  }

  if (!status) {
    return <p>No deployment status is available.</p>;
  }

  return (
    <section aria-label="Deployment">
      <p>Deployment status: {status.state}</p>
      <p>Version: {status.version}</p>

      {permissionLoading && (
        <p role="status" aria-live="polite">
          Checking restart permission…
        </p>
      )}

      {permissionError && (
        <p role="alert">
          Could not verify permission. Restart is unavailable.
        </p>
      )}

      {!permissionLoading && !permissionError && !canRestart && (
        <p>You do not have permission to restart this deployment.</p>
      )}

      <button
        type="button"
        disabled={
          permissionLoading ||
          Boolean(permissionError) ||
          !canRestart ||
          restarting
        }
        onClick={() => void handleRestart()}
      >
        {restarting ? 'Restarting…' : 'Restart deployment'}
      </button>

      {actionError && (
        <p role="alert">Restart failed. Check the deployment and retry.</p>
      )}
    </section>
  );
}
~~~

This component separates three flows:

1. `api.getStatus` fetches deployment data.
2. `usePermission` checks restart permission for the specific entity.
3. `api.restart` executes the action once the user is authorized.

Permission errors are displayed separately from permission denied. When permission cannot be verified, the restart button remains disabled. When the policy returns DENY, the UI explains the user lacks permission. Only when the policy returns ALLOW can the button become active.

In a production implementation, handle stale requests when `entityRef` changes—such as using an `AbortSignal` or request sequence guard so a response for a previous entity does not overwrite the current entity's data. Old data may be retained during a refresh if the UI clearly indicates it is pre-update data.

## 4. Backstage UI Testing Tools

The Frontend System provides the `@backstage/frontend-test-utils` package:

| Helper | Purpose |
| --- | --- |
| `renderInTestApp` | Render a React component inside a Backstage test app |
| `renderTestApp` | Render frontend extensions in a test app |
| `createExtensionTester` | Create a test harness for an extension |
| `mockApis` | Create fakes or Jest mocks for Utility APIs |
| `TestApiProvider` | Supply API mocks for standalone component rendering |

React Testing Library provides query and interaction utilities:

| Tool | When to Use |
| --- | --- |
| `getByRole` | Element must exist immediately after render |
| `queryByRole` | Verify an element does not exist |
| `findByRole` | Wait for an element to appear asynchronously |
| `waitFor` | Wait for a condition or assertion to become true |
| `userEvent` | Simulate user interactions such as click, type, and tab |

In a Backstage monorepo, add `@backstage/frontend-test-utils` and required testing libraries to the proper workspace package. Keep package versions compatible with the application's Backstage release train.

## 5. Mocking Plugin APIs

The component calls `useApi(deploymentApiRef)`, so tests must supply a mock implementation of the Deployment API.

~~~ts
import type { DeploymentApi } from '@internal/plugin-deployment-react';

function createDeploymentApi() {
  return {
    getStatus: jest.fn().mockResolvedValue({
      state: 'healthy',
      version: '1.4.2',
    }),
    restart: jest.fn().mockResolvedValue(undefined),
  } satisfies jest.Mocked<DeploymentApi>;
}
~~~

Pass mocks through the `apis` option of `renderInTestApp`:

~~~tsx
import { renderInTestApp, mockApis } from '@backstage/frontend-test-utils';

const api = createDeploymentApi();

await renderInTestApp(
  <DeploymentPanel entityRef="component:default/orders-api" />,
  {
    apis: [
      [deploymentApiRef, api],
      mockApis.permission({ authorize: 'ALLOW' }),
    ],
  },
);
~~~

The `apis` array accepts fakes, Jest mocks, or `[apiRef, implementation]` tuples. Mock APIs are injected into the app context so components can call `useApi` just as in the real app.

### 5.1. When to Use a Fake vs. a Jest Mock?

- Fakes have simple behavior and are useful when tests need a working implementation.
- Jest mocks are suitable when you need to control Promises, simulate errors, or verify method calls.
- For plugin-specific APIs, create shared mock helpers so tests do not duplicate implementations.

Never call real APIs from unit tests. Tests must produce repeatable results independent of networks, CI/CD states, or external environment permission policies.

## 6. Testing Data Loading State

An unresolved Promise lets you inspect the UI while a request is still in flight.

~~~tsx
import { screen } from '@testing-library/react';
import { renderInTestApp, mockApis } from '@backstage/frontend-test-utils';

it('shows loading state while deployment data is pending', async () => {
  let resolveStatus!: (value: DeploymentStatus) => void;

  const pendingStatus = new Promise<DeploymentStatus>(resolve => {
    resolveStatus = resolve;
  });

  const api = createDeploymentApi();
  api.getStatus.mockReturnValue(pendingStatus);

  await renderInTestApp(
    <DeploymentPanel entityRef="component:default/orders-api" />,
    {
      apis: [
        [deploymentApiRef, api],
        mockApis.permission({ authorize: 'ALLOW' }),
      ],
    },
  );

  expect(screen.getByRole('status')).toHaveTextContent(
    'Loading deployment status',
  );

  resolveStatus({ state: 'healthy', version: '1.4.2' });

  expect(
    await screen.findByText('Deployment status: healthy'),
  ).toBeInTheDocument();
});
~~~

The test verifies both points in time:

1. Request is pending and the UI displays the loading message.
2. Promise resolves and the UI displays the data.

Do not check only that a spinner appears. Confirm the loading state disappears once the request finishes and the new data is displayed.

## 7. Testing Data Load Errors and Retry

Mock the API to reject once, then resolve with data:

~~~tsx
import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderInTestApp, mockApis } from '@backstage/frontend-test-utils';

it('shows an error and retries the failed request', async () => {
  const user = userEvent.setup();
  const api = createDeploymentApi();

  api.getStatus
    .mockRejectedValueOnce(new Error('Backend unavailable'))
    .mockResolvedValueOnce({
      state: 'healthy',
      version: '1.4.2',
    });

  await renderInTestApp(
    <DeploymentPanel entityRef="component:default/orders-api" />,
    {
      apis: [
        [deploymentApiRef, api],
        mockApis.permission({ authorize: 'ALLOW' }),
      ],
    },
  );

  expect(await screen.findByRole('alert')).toHaveTextContent(
    'Could not load deployment status',
  );

  await user.click(screen.getByRole('button', { name: 'Retry' }));

  expect(
    await screen.findByText('Deployment status: healthy'),
  ).toBeInTheDocument();

  expect(api.getStatus).toHaveBeenCalledTimes(2);
});
~~~

This test verifies the UI displays an error message, the retry button works, and the component re-invokes the API. Do not assert against internal error details like stack traces; assert against the content users actually see.

If an API returns 403, review the endpoint's permission design. The backend may return an authorization error for an unauthorized request; the frontend should display a message aligned with the plugin's policy.

### 7.1. Testing Empty State

The API may succeed yet return no deployment for the entity:

~~~tsx
it('shows an empty state when no deployment exists', async () => {
  const api = createDeploymentApi();
  api.getStatus.mockResolvedValueOnce(undefined);

  await renderInTestApp(
    <DeploymentPanel entityRef="component:default/orders-api" />,
    {
      apis: [
        [deploymentApiRef, api],
        mockApis.permission({ authorize: 'ALLOW' }),
      ],
    },
  );

  expect(
    await screen.findByText('No deployment status is available.'),
  ).toBeInTheDocument();
});
~~~

## 8. Testing Permission Denied

`mockApis.permission` can return ALLOW or DENY decisions. By default, this helper returns ALLOW; unauthorized tests must explicitly configure DENY.

~~~tsx
import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderInTestApp, mockApis } from '@backstage/frontend-test-utils';

it('disables restart when permission is denied', async () => {
  const user = userEvent.setup();
  const api = createDeploymentApi();

  await renderInTestApp(
    <DeploymentPanel entityRef="component:default/orders-api" />,
    {
      apis: [
        [deploymentApiRef, api],
        mockApis.permission({ authorize: 'DENY' }),
      ],
    },
  );

  expect(
    await screen.findByText(
      'You do not have permission to restart this deployment.',
    ),
  ).toBeInTheDocument();

  const restartButton = screen.getByRole('button', {
    name: 'Restart deployment',
  });

  expect(restartButton).toBeDisabled();

  await user.click(restartButton);

  expect(api.restart).not.toHaveBeenCalled();
});
~~~

The test confirms:

- The UI explains that the user lacks permission.
- The restart button is disabled.
- No restart request is sent when the user clicks the disabled button.

If the plugin's design hides the action instead of disabling it, use `queryByRole` to verify the button does not appear. Either pattern is valid when appropriate for UX; what matters is that the action cannot be triggered when denied.

## 9. Testing Permission Loading

Permission checks are also asynchronous operations. Verify the button is not enabled before the policy returns ALLOW.

~~~tsx
import { screen, waitFor } from '@testing-library/react';
import { renderInTestApp, mockApis } from '@backstage/frontend-test-utils';
import { AuthorizeResult } from '@backstage/plugin-permission-common';
import type { PolicyDecision } from '@backstage/plugin-permission-common';

it('keeps restart disabled until permission is resolved', async () => {
  let resolvePermission!: (decision: PolicyDecision) => void;

  const pendingPermission = new Promise<PolicyDecision>(resolve => {
    resolvePermission = resolve;
  });

  const permissionApi = mockApis.permission.mock({
    authorize: jest.fn(() => pendingPermission),
  });

  const api = createDeploymentApi();

  await renderInTestApp(
    <DeploymentPanel entityRef="component:default/orders-api" />,
    {
      apis: [
        [deploymentApiRef, api],
        permissionApi,
      ],
    },
  );

  expect(
    await screen.findByText('Checking restart permission…'),
  ).toBeInTheDocument();

  const restartButton = screen.getByRole('button', {
    name: 'Restart deployment',
  });

  expect(restartButton).toBeDisabled();

  resolvePermission({ result: AuthorizeResult.ALLOW });

  await waitFor(() => {
    expect(restartButton).toBeEnabled();
  });
});
~~~

Here, `mockApis.permission.mock` creates a Jest mock for the Permission API. The test holds the Promise pending, verifies the button is disabled, and only then resolves the permission to ALLOW.

Do not test only DENY. If a component displays an action while permission is loading, users could see and click a button the policy has not yet authorized.

## 10. Testing Permission Service Errors

The permission service may fail or become unresponsive. This situation is not a DENY decision.

The `usePermission` hook returns `loading`, `allowed`, and `error` properties. When the request errors, the component must keep the action disabled and show a message stating permissions could not be verified.

You can simulate an error using a Jest mock:

~~~tsx
const permissionApi = mockApis.permission.mock({
  authorize: jest.fn().mockRejectedValue(
    new Error('Permission backend unavailable'),
  ),
});
~~~

When SWR is used inside the permission hook, error tests may need to configure retry behavior for deterministic results. For example, set `shouldRetryOnError: false` in an `SWRConfig` wrapping the component in the test. Then verify:

- The UI displays a message saying permissions could not be verified.
- The action button stays disabled.
- The UI does not display a "You do not have permission" message as though the policy returned DENY.

If the product supports retrying permission checks, test both the retry and recovery when the permission service comes back up.

## 11. Testing Action Success and Action Error

When permission is ALLOW, tests must verify the action calls the right API with the right resource reference.

~~~tsx
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderInTestApp, mockApis } from '@backstage/frontend-test-utils';

it('restarts the selected deployment when allowed', async () => {
  const user = userEvent.setup();
  const api = createDeploymentApi();
  const entityRef = 'component:default/orders-api';

  await renderInTestApp(
    <DeploymentPanel entityRef={entityRef} />,
    {
      apis: [
        [deploymentApiRef, api],
        mockApis.permission({ authorize: 'ALLOW' }),
      ],
    },
  );

  const restartButton = await screen.findByRole('button', {
    name: 'Restart deployment',
  });

  await user.click(restartButton);

  await waitFor(() => {
    expect(api.restart).toHaveBeenCalledWith(entityRef);
  });
});
~~~

For action errors, use `api.restart.mockRejectedValueOnce` to simulate a failure. Verify the UI displays an error alert and lets the user retry if the operation is safe.

For actions that might be submitted repeatedly, ensure the backend implements idempotency or checks state before re-executing. UI retries do not replace backend safety checks.

## 12. Testing Extensions Instead of Just Components

Component tests verify the logic and states of a React component. Extension tests verify the component is properly registered in the Frontend System and works inside the app harness.

For a page extension:

~~~tsx
import { screen } from '@testing-library/react';
import {
  createExtensionTester,
  renderInTestApp,
  mockApis,
} from '@backstage/frontend-test-utils';
import { deploymentOverviewPage } from './plugin';

it('renders the deployment page extension', async () => {
  const tester = createExtensionTester(deploymentOverviewPage);

  await renderInTestApp(tester.reactElement(), {
    apis: [mockApis.permission({ authorize: 'ALLOW' })],
  });

  expect(
    await screen.findByRole('heading', { name: 'Deployments' }),
  ).toBeInTheDocument();
});
~~~

To test multiple extensions together, use `createExtensionTester(extension).add(otherExtension)`. This is helpful when a page receives header, action, or content extensions from other plugins.

For entity cards or entity content, use `renderTestApp` with a test entity page and the extensions under test. Verify that entity filters, routes, and API contexts all function correctly.

## 13. Testing Accessibility and Displayed Content

UI tests should query the way users and assistive technologies perceive the component:

- Loading indicators use role `status` with screen-reader-friendly messages.
- Error messages use role `alert` when immediate announcement is needed.
- Buttons have clear accessible names.
- Disabled actions use real HTML `disabled` state, not just visual styling changes.
- Focus is preserved across retries or data reloads.
- Status states do not rely solely on color.

Example:

~~~tsx
expect(screen.getByRole('status')).toHaveTextContent(
  'Loading deployment status',
);

expect(screen.getByRole('alert')).toHaveTextContent(
  'Could not load deployment status',
);

expect(
  screen.getByRole('button', { name: 'Restart deployment' }),
).toBeDisabled();
~~~

Prefer `getByRole`, `getByLabelText`, and `getByText` for user-visible content. Avoid querying by CSS classes or internal DOM structure, as those make tests brittle when layouts change.

## 14. Avoiding Common Pitfalls in Async UI Tests

| Test Mistake | Why It Is Unreliable | How to Fix |
| --- | --- | --- |
| Using `getByText` right after an async request | Content has not appeared yet | Use `findByText` or `findByRole` |
| Using fixed sleeps | Slow and flaky tests | Control Promises and use `waitFor` |
| Not mocking APIs | Tests depend on real networks | Supply mocks via `apis` |
| Mocking permission ALLOW for every test | Leaves DENY branch untested | Create per-case permission mocks |
| Skipping permission loading checks | May expose action before decision arrives | Use pending Promises in mocks |
| Treating permission error as DENY | Users receive misleading messages | Display permission verification error separately |
| Checking only that a button is hidden | Action might still be callable via API | Verify backend protection and that action is not called |
| Sharing mock state across tests | Tests leak side effects into each other | Create fresh mocks in each test |
| Asserting on classes or giant snapshots | Tests coupled to presentation details | Assert roles, accessible names, and key content |
| Not testing retry | Users may get stuck after an error | Mock reject then resolve and verify subsequent call |

### 14.1. Using `findBy` and `waitFor` Properly

- Use `findByRole` when waiting for an element to appear.
- Use `queryByRole` when asserting an element does not exist.
- Use `waitFor` when waiting on another condition such as a mock API call or a button becoming enabled.
- Use `userEvent` to simulate user actions.

Do not wrap every assertion inside `waitFor`. Synchronous assertions should use `getByRole` or `getByText` directly.

### 14.2. Avoid Passing Tests Only Because the UI Failed to Render

A test can pass falsely if a component crashes or skips rendering due to a missing API provider. Confirm the test app emits no errors, primary headings render, and mock APIs are invoked as expected.

## 15. Testing with the Frontend System and Backstage Versions

Backstage v1.57.0 brought the Frontend System to 1.0. Public APIs of `@backstage/frontend-plugin-api`, `@backstage/frontend-app-api`, and `@backstage/frontend-test-utils` are now stable under the package versioning policy.

That release also tightened frontend tests:

- `renderInTestApp`, `renderTestApp`, and `createExtensionTester` throw when the test app or extension tree reports an error.
- Unexpected errors fail tests even in cases where the runtime app previously only logged a warning.
- `isExpectedError` can be used for known errors deliberately expected in a test.
- API overrides must be passed via the `apis` option; do not create conflicting factories through `extensions`.
- Storage, toast, and error APIs have default fakes isolated per test app; tests checking notifications must use the appropriate API instance.

When upgrading to v1.57, audit tests that rely on ancestor loading UI, legacy API mocks, or default notifications. Do not use `isExpectedError` to suppress unresolved setup bugs. [Backstage v1.57.0 Release Notes](https://backstage.io/docs/releases/v1.57.0/)

### 15.1. New Frontend System

For plugins using the new Frontend System, prefer:

- `renderInTestApp` for components.
- `createExtensionTester` for individual extensions.
- `renderTestApp` when rendering multiple extensions together in one app harness.
- `mockApis` for core Utility APIs and the permission API.

### 15.2. Legacy Frontend System Plugins

Older plugins may still use `@backstage/test-utils` and APIs from `@backstage/core-plugin-api`. Use the test helpers matching the frontend system running in your app. Do not mix providers from both systems just to make a test pass.

When migrating, check API refs, permission providers, router contexts, and updated test helpers. Keep a suite of component-level tests to protect behavior independently of the migration.

## 16. End-to-End Testing with Real Permissions

Mock APIs are great for testing components and UI branches. They do not prove the real permission policy, backend authorization, or app configuration are wired correctly.

For critical flows like restarting a deployment, maintain an E2E test running against a real Backstage app and permission backend:

1. Sign in as a user permitted to restart.
2. Open the service's entity page.
3. Verify the restart action is visible and enabled.
4. Perform the action and verify the backend receives the right resource.
5. Sign in as an unauthorized user.
6. Verify the action is hidden or disabled.
7. Send a direct request to the backend to verify the backend rejects the action.
8. Verify permission service or backend unavailable errors display clearly.

Do not rely only on the frontend hiding buttons. Backend routes must independently enforce permissions before executing side effects. Users can send HTTP requests directly without going through the UI.

## 17. Test Matrix for UI Plugins

For a deployment panel, the following matrix can serve as completion criteria:

| Data API | Permission API | Action | Expected Verification |
| --- | --- | --- | --- |
| Pending | Pending | Restart | Shows loading; button disabled |
| Success | ALLOW | Restart | Shows data; button enabled; calls restart |
| Success | DENY | Restart | Shows missing permission; button disabled; restart not called |
| Success | Permission error | Restart | Shows verification error; button disabled |
| Reject | ALLOW | None | Shows data error and retry |
| Success | ALLOW | Restart reject | Shows action error |
| Empty | ALLOW | None | Shows empty state |
| Success | ALLOW | Restart success | Reloads status and displays updated result |

A good test suite does not have to repeat every combination on every component. Test each state in the component that owns that logic, then cover critical journeys with integration/E2E tests.

## 18. Process for Writing UI Plugin Tests

1. **List states:** data loading, permission loading, success, empty, data error, permission error, denied, and action error.
2. **Identify API boundaries:** which APIs need mocking and which is the permission API.
3. **Write component tests:** render components in the test app and assert content by role.
4. **Control async flows:** use pending, resolved, or rejected Promises to trigger each state.
5. **Mock permissions:** test ALLOW, DENY, pending, and error.
6. **Test actions:** use `userEvent` and confirm APIs are called only when permitted.
7. **Test accessibility:** roles, accessible names, `alert`, `status`, `disabled`, and focus.
8. **Test extensions:** render extensions in the test app with required routes and APIs.
9. **Run E2E:** verify real policies and backend authorization for critical actions.
10. **Review on upgrades:** check for changes to test helpers and API mocks along the release train.

## 19. Hands-On Exercises

### Exercise A — Testing Loading State

The deployment panel fetches status from an asynchronous API.

Requirements:

1. Create an API mock returning a pending Promise.
2. Render the component with `renderInTestApp`.
3. Verify the loading indicator has role `status`.
4. Resolve the Promise and confirm data appears.
5. Confirm the loading indicator disappears.

### Exercise B — Testing Error and Retry

The deployment API errors on the first call and succeeds on the second.

Requirements:

1. Use `mockRejectedValueOnce` and `mockResolvedValueOnce`.
2. Verify the error message has role `alert`.
3. Use `userEvent` to click Retry.
4. Verify data appears and the API was called twice.

### Exercise C — Testing Missing Permission

The current user lacks permission to restart the workload.

Requirements:

1. Configure `mockApis.permission({ authorize: 'DENY' })`.
2. Verify the UI explains missing permission.
3. Verify the restart button is disabled or not rendered.
4. Verify the restart API is never called.

### Exercise D — Testing Permission Loading and Errors

The Permission API has not returned a decision yet or encounters an error.

Requirements:

1. Mock `authorize` with a pending Promise.
2. Verify the restart button is disabled while checking permission.
3. Resolve to ALLOW and verify the button becomes enabled.
4. Write another test where the Permission API rejects.
5. Verify permission errors are distinguished from DENY.

### Exercise E — Testing Extensions and Backend Authorization

The deployment page is registered as a frontend extension. The backend restart route also enforces a permission check.

Requirements:

1. Use `createExtensionTester` to test the page extension.
2. Use `renderInTestApp` or `renderTestApp` to supply API mocks.
3. Test both allowed and denied users.
4. Run an E2E test against a real permission backend.
5. Send a direct request to the backend as an unauthorized user and confirm the server rejects it.

## 20. Key Takeaways

Plugin UI testing must confirm users see accurate states while data or permissions are still loading, when requests fail, and when policies deny an action. Separate data errors, permission errors, and permission denied to avoid misleading messages or accidentally enabling actions.

`renderInTestApp`, `renderTestApp`, `createExtensionTester`, and `mockApis` provide a test harness tailored to the Frontend System. Use pending/rejected Promises to exercise async states, React Testing Library to assert by role, and `userEvent` to simulate interactions. For sensitive operations, always verify backend authorization with E2E tests; UI permission checks only improve UX and never replace server-side protection.

## Official Reference Documentation

- [Testing Frontend Plugins](https://backstage.io/docs/next/frontend-system/building-plugins/testing/)
- [Testing with Utility APIs](https://backstage.io/docs/frontend-system/utility-apis/testing/)
- [Frontend Components with Authorization](https://backstage.io/docs/permissions/plugin-authors/05-frontend-authorization/)
- [usePermission API](https://backstage.io/api/stable/functions/_backstage_plugin-permission-react.usePermission.html)
- [Backstage v1.57.0 Release Notes](https://backstage.io/docs/releases/v1.57.0/)
- [Testing with Jest](https://backstage.io/docs/plugins/testing/)
- [React 18 Migration — Testing](https://backstage.io/docs/tutorials/react18-migration/)
