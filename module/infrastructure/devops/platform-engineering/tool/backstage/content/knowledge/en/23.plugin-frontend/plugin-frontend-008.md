# Handling Loading, Empty, Error, and Access-Denied States

## 1. Purpose and Context

Backstage frontend plugins commonly display data fetched from the Software Catalog, TechDocs, CI/CD, Kubernetes, Git providers, or internal organizational APIs. Data may still be loading, non-existent, legitimately empty, failing due to network issues, or denied because the user lacks permissions. Each case requires distinct presentation and next steps.

If a plugin only has two states—"has data" and "no data"—users cannot distinguish whether:

- The system is still loading.
- The service has no records yet.
- The current filter returned no matches.
- The request failed in the backend or upstream.
- The user is not signed in or is unauthorized to view the data.
- Stale data is still displayed while refreshing.

These states directly impact operability. For instance, an empty deployment view can be mistaken for zero deployments when the request actually returned 403. An infinite spinner can mask a 401 error. A retry button cannot resolve missing user permissions.

This lesson belongs to the **Frontend Plugins** chapter of the DEVOPS_BACKSTAGE module and focuses on designing UI states when plugins load and present data. After this lesson, you will be able to:

1. Model request states into `loading`, `success`, `empty`, `error`, and `denied` branches.
2. Separate data loading states from permission check states.
3. Render appropriate loading, empty, error, and access-denied states.
4. Handle retries, refreshes, timeouts, stale data, and aborted requests.
5. Use Backstage Utility APIs and permission hooks properly.
6. Test UI branches with API mocks and React Testing Library.

## 2. UI State Model

### 2.1. States to Distinguish

At a minimum, a data view needs the following states:

| State | Meaning | Appropriate UI |
| --- | --- | --- |
| `loading` | Initial request has not completed | Skeleton or progress indicator with context |
| `success` | Data is available to display | Table, list, card, or chart |
| `empty` | Request succeeded but the dataset is empty | Empty state explaining why and suggesting next steps |
| `error` | Request failed due to network, backend, upstream, or invalid data | Error message and appropriate retry action |
| `denied` | User is authenticated but lacks permission | Access-denied state guiding how to request access or contact owner |
| `notFound` | Requested resource does not exist or is unavailable | Not-found message with link back |

`denied` is typically detected via permission checks or HTTP 403; `notFound` usually corresponds to HTTP 404. However, a backend may intentionally return 404 instead of 403 to avoid leaking resource existence. The frontend must follow the backend contract rather than guessing.

### 2.2. Request State Machine

Typical flow:

```mermaid
stateDiagram-v2
    [*] --> loading
    loading --> success: Has data
    loading --> empty: Succeeded, no records
    loading --> denied: Unauthorized
    loading --> notFound: Resource not found
    loading --> error: Request failed
    success --> loading: Full refresh
    success --> refreshing: Background refresh
    refreshing --> success: Received new data
    refreshing --> error: Refresh failed, keep stale data
    empty --> loading: Filter changed or refresh
    error --> loading: Retry
    denied --> loading: Permissions changed or user retries
    notFound --> loading: Resource recreated or target changed
```

The state machine should distinguish initial loads from background refreshes. Once data exists, a refresh does not necessarily have to wipe the view and show a blank screen. You can retain existing data, show a subtle progress indicator, and display the last updated timestamp.

### 2.3. Distinguishing Empty from Error

Empty is a valid outcome of a successful request. Examples:

- Component has no deployment history yet.
- User has not created any template tasks.
- Filters match no records.
- Catalog query returns an empty list.

Error occurs when the plugin cannot obtain a trustworthy result. Examples:

- Network offline or request timeout.
- Backend returns 500 or upstream returns 503.
- Token expired.
- Response violates the expected schema.

Never turn every error into `[]`. If an API fails and the frontend treats it as an empty list, users receive the misleading impression that no resources exist.

### 2.4. Distinguishing Empty Datasets from Empty Filter Results

These two cases also warrant separate messages:

- **No data yet:** "This service has no deployments yet." May suggest creating a deployment if the user has permission.
- **No filter matches:** "No deployments match the current filters." May provide a button to clear filters.

Do not display a "Create" button if the user lacks permission to create resources. An empty state is no excuse to bypass authorization.

## 3. Separating Data Loading State from Permission State

### 3.1. Permission Loading Is Not Data Loading

A plugin may need to query the Permission Framework before fetching data or rendering actions. These two requests have separate lifecycles:

1. Permission check is in flight.
2. If permission is allowed, start loading data.
3. If permission is denied, render the access-denied state.
4. If the permission service fails, show an indeterminate or permission-check error state per app policy.

Do not share a single generic spinner for both permission and data if it prevents users from knowing which step is blocking. For sensitive operations, do not fetch data before confirming the user is allowed to view the resource.

### 3.2. Using usePermission

`usePermission` from `@backstage/plugin-permission-react` returns asynchronous state including `loading` and `allowed`. For resource permissions, pass `resourceRef` so policies can evaluate against the specific resource:

```tsx
import { usePermission } from '@backstage/plugin-permission-react';
import { deploymentReadPermission } from '../permissions';

export function DeploymentCard({ entityRef }: { entityRef: string }) {
  const {
    loading: permissionLoading,
    allowed,
    error: permissionError,
  } = usePermission({
    permission: deploymentReadPermission,
    resourceRef: entityRef,
  });

  if (permissionLoading) {
    return <DeploymentPermissionLoading />;
  }

  if (permissionError) {
    return <PermissionCheckFailed />;
  }

  if (!allowed) {
    return <DeploymentAccessDenied />;
  }

  return <DeploymentData entityRef={entityRef} />;
}
```

`deploymentReadPermission` is a resource permission declared by the plugin. `entityRef` must be a resolved entity identifier, such as `component:default/payment-api`. When `resourceRef` is missing, `allowed` is always false; wait until the resource reference is ready before concluding access is denied.

`usePermission` uses stale-while-revalidate to minimize UI flicker while permission decisions refresh. Even so, the backend must enforce permissions on every route protecting data or mutations. Frontend checks only help hide/disable UI elements and give early feedback.

### 3.3. Using RequirePermission for UI Regions

If a whole section is restricted to users with a permission, you can use `RequirePermission`:

```tsx
import { RequirePermission } from '@backstage/plugin-permission-react';
import { deploymentRestartPermission } from '../permissions';

export function DeploymentActions({ entityRef }: { entityRef: string }) {
  return (
    <RequirePermission
      permission={deploymentRestartPermission}
      resourceRef={entityRef}
      errorPage={<DeploymentActionAccessDenied />}
    >
      <RestartDeploymentButton entityRef={entityRef} />
    </RequirePermission>
  );
}
```

For critical operations, you can use `usePermission` to disable a button and explain why; use `RequirePermission` when an entire UI region should be hidden from unauthorized users. Both are strictly UX layers. Backend routes/actions must still enforce authorization.

### 3.4. When the Permission Service Fails

Never treat a Permission Framework error as `allowed: true`. While permissions cannot be verified, keep actions disallowed. The UI can:

- Display "Unable to verify permissions right now."
- Allow reloading permission state via the plugin's mechanism or refreshing the page.
- Keep actions disabled until a valid decision arrives.
- Report the error via the Error API if it is an unexpected fault requiring monitoring.

Do not merge "permission denied" and "unable to check permissions" into the same message when users need to know whether to request access or try again later.

## 4. Loading State

### 4.1. Using Skeletons for Initial Loads

Skeletons work well when users know the shape of incoming content, such as:

- Placeholder rows in a deployment table.
- Health card frames.
- Metric chart placeholders.

Progress indicators suit short, unstructured operations or content without fixed layouts. Using a full-page spinner for a small request destabilizes the UI and makes the app feel frozen.

### 4.2. Showing Loading Context

Loading messages should describe what is being fetched:

- "Loading deployment history..."
- "Checking log viewing permissions..."
- "Refreshing pipeline status..."

If a request may take a while, display meaningful waiting states rather than an endless, uninformative animation. Provide a cancel button if the operation supports cancellation.

### 4.3. Background Refresh and Stale Data

Once data is present, background refreshes should retain current content:

```tsx
type DataView<T> =
  | { status: 'loading' }
  | { status: 'empty'; updatedAt: number }
  | { status: 'success'; data: T; updatedAt: number }
  | { status: 'error'; error: Error; previousData?: T };

// During refresh, keep previousData and show a subtle progress indicator.
// Only replace content once a valid new response arrives.
```

If a refresh fails while `previousData` exists, keep showing the stale data alongside a label like "Could not refresh; last updated at ...". Never apply green/healthy styling to expired data. For production decision screens, clearly indicate data freshness.

## 5. Empty State

### 5.1. Empty States Must Explain the Reason

A good empty state answers:

1. What is currently missing? No deployments, tasks, alerts, or docs?
2. Why is the list empty? Not created yet, not ingested, or filtered out?
3. What can the user do next?

Example:

```text
No deployments yet
This service has no recorded deployments in staging.
Once the first release runs, deployment history will appear here.
```

### 5.2. Actionable Empty States

When a follow-up action exists:

- "Create documentation" button when the user has permission to create docs.
- "Clear filters" button when filters return zero results.
- Link to onboarding docs when a service lacks metadata.
- Link to the owner when another team must supply the data.

If the user lacks permission, do not present a CTA as if they can execute it. Replace it with guidance to contact the owner or request access.

### 5.3. Empty Responses vs. Configuration Errors

An API returning an empty list may be valid, yet if the plugin expects at least one required setup, it may indicate misconfiguration. For instance, if the API returns 200 with `items: []` because the service has not registered a pipeline, the UI should say "Pipeline not connected yet" if the contract models that state, rather than merely "No data".

Distinguish between:

- Empty domain data.
- Unconfigured integration.
- Entity not found.
- User unauthorized to view.
- Backend response violating contract.

## 6. Error States and Error Classification

### 6.1. Common Error Categories

| Error | Meaning | UI handling |
| --- | --- | --- |
| 400 / `InputError` | Invalid input | Highlight the field/parameter to correct |
| 401 / `AuthenticationError` | Not signed in or expired credentials | Prompt user to sign in again or reconnect provider |
| 403 / `NotAllowedError` | Unauthorized | Access denied; do not retry pointlessly |
| 404 / `NotFoundError` | Resource missing or hidden | Show not-found message, navigate back to Catalog |
| 409 / `ConflictError` | Conflicting resource state | Refresh data and ask user to review |
| 429 | Rate limited | Honor `Retry-After`, retry with backoff |
| 5xx / `ServiceUnavailableError` | Temporary backend/upstream failure | Bounded retry, show service status |
| Network/timeout | No response received | Check connection, allow retry |
| Parse/schema error | Response violates expected format | Report data loading error, log technical fault |

Never surface raw stack traces, upstream HTML error pages, or credentials in the UI. User messages should be concise, while technical logs should record error type, request/correlation ID, and plugin context.

### 6.2. Using ResponseError to Identify HTTP Failures

The `@backstage/errors` package provides `ResponseError.fromResponse` to convert failed HTTP responses into errors carrying `statusCode`, `statusText`, `body`, and `cause`:

```tsx
import { ResponseError } from '@backstage/errors';

async function loadDeployments(url: string): Promise<Deployment[]> {
  const response = await fetch(url);

  if (!response.ok) {
    throw await ResponseError.fromResponse(response);
  }

  return (await response.json()) as Deployment[];
}
```

This helper consumes the response body to parse the error. Always check `response.ok` before calling it. If the backend returns errors in Backstage's `ErrorResponse` format, `cause` can be identified using guards like `NotAllowedError.is(error.cause)` or `NotFoundError.is(error.cause)`.

### 6.3. Do Not Treat Every 403 as a System Error

403 typically signals a permission denial and needs a dedicated message. Never display "The server is having trouble" or a generic retry button. When users need access:

- Mention the restricted resource if policy permits revealing the resource name.
- Identify the owner group or access request path.
- Never leak blocked data in messages, URLs, or frontend logs.

If a 403 occurs after `usePermission` returned allowed, permissions may have been revoked between requests or backend policy differs from frontend policy. Treat the backend as the final authority and transition the UI to denied.

### 6.4. Distinguishing 401 and 403

- 401: caller is not validly authenticated; may need to sign in or refresh credentials.
- 403: caller is authenticated but not permitted to perform the operation.

If the system deliberately returns 404 to conceal a resource, the frontend must follow that contract rather than inferring the resource truly does not exist.

### 6.5. Errors During Background Loads

When a background task fails while primary content remains visible, you can:

- Retain existing content.
- Show an inline message or brief toast.
- Report the error via the Error API if observability is needed.
- Allow retrying just the background task.

The Backstage Error API is intended for reporting async errors that the app should handle/collect. If an error can be explained directly inside a form or panel, prefer inline feedback; you can still post to the Error API in `hidden` mode for telemetry if needed.

## 7. Loading Data via Backstage Utility APIs

### 7.1. Using API Refs Instead of Scattering Endpoint Config

Backstage Utility APIs provide shared capabilities such as:

- Discovery: resolve backend plugin base URLs.
- Fetch: dispatch requests with Backstage authentication behavior.
- Identity: read the signed-in user's identity.
- Error: report async errors to the app and error collectors.
- Permission: check permissions through the Permission Framework.

In the new frontend system, core APIs are grouped in `coreApis` from `@backstage/frontend-plugin-api`. `useApi` retrieves registered implementations by API ref:

```tsx
import { coreApis, useApi } from '@backstage/frontend-plugin-api';

export function PluginHeader() {
  const configApi = useApi(coreApis.config);
  const title = configApi.getString('app.title');

  return <h2>{title}</h2>;
}
```

`useApi` retrieves a Utility API; it does not manage request lifecycle state for your plugin. Requests still need explicit state/hooks or a data-fetching library. If an API ref is unregistered, `useApi` may throw; treat that as a wiring/configuration fault via an Error Boundary.

### 7.2. Using Discovery API and Fetch API

Example component fetching a deployment list from a backend plugin with ID `deployments`:

```tsx
import { useEffect, useState } from 'react';
import { coreApis, useApi } from '@backstage/frontend-plugin-api';
import { ResponseError, toError } from '@backstage/errors';

type Deployment = {
  id: string;
  service: string;
  environment: string;
  status: string;
};

type ViewState =
  | { kind: 'loading' }
  | { kind: 'empty' }
  | { kind: 'success'; items: Deployment[] }
  | { kind: 'denied' }
  | { kind: 'notFound' }
  | { kind: 'error'; error: Error };

export function DeploymentList({ entityRef }: { entityRef: string }) {
  const discoveryApi = useApi(coreApis.discovery);
  const fetchApi = useApi(coreApis.fetch);
  const errorApi = useApi(coreApis.error);
  const [reloadKey, setReloadKey] = useState(0);
  const [state, setState] = useState<ViewState>({ kind: 'loading' });

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    async function load() {
      setState({ kind: 'loading' });

      try {
        const baseUrl = await discoveryApi.getBaseUrl('deployments');
        const response = await fetchApi.fetch(
          baseUrl + '/entities/' + encodeURIComponent(entityRef) + '/deployments',
          { signal: controller.signal },
        );

        if (!response.ok) {
          throw await ResponseError.fromResponse(response);
        }

        const items = (await response.json()) as Deployment[];
        if (!active) return;

        setState(
          items.length === 0
            ? { kind: 'empty' }
            : { kind: 'success', items },
        );
      } catch (cause) {
        if (!active || controller.signal.aborted) return;

        const error = toError(cause);
        if (ResponseError.is(cause) && cause.statusCode === 403) {
          setState({ kind: 'denied' });
          return;
        }
        if (ResponseError.is(cause) && cause.statusCode === 404) {
          setState({ kind: 'notFound' });
          return;
        }

        errorApi.post(error, { hidden: true });
        setState({ kind: 'error', error });
      }
    }

    void load();
    return () => {
      active = false;
      controller.abort();
    };
  }, [discoveryApi, fetchApi, errorApi, entityRef, reloadKey]);

  switch (state.kind) {
    case 'loading':
      return <DeploymentLoading />;
    case 'empty':
      return <DeploymentEmpty />;
    case 'denied':
      return <DeploymentAccessDenied />;
    case 'notFound':
      return <DeploymentNotFound />;
    case 'error':
      return (
        <DeploymentLoadError
          onRetry={() => setReloadKey(value => value + 1)}
        />
      );
    case 'success':
      return <DeploymentTable items={state.items} />;
  }
}
```

`Discovery API` resolves the base URL by plugin ID; `Fetch API` sends the request to the backend and attaches authentication according to Backstage config. Using a dedicated route per entity reference allows 404 responses to mean the entity does not exist; exact routes are defined by the backend plugin. Never put tokens in URLs or query strings.

`AbortController` cancels requests when the component unmounts or dependencies change. The `active` flag prevents stale responses from updating state after a newer request starts. These two safeguards are essential when users rapidly switch entities or filters.

### 7.3. Legacy Frontend System Compatibility

Many Backstage apps still use the old frontend system. In legacy plugins, API refs are usually imported individually from `@backstage/core-plugin-api`:

```tsx
import {
  discoveryApiRef,
  errorApiRef,
  fetchApiRef,
  useApi,
} from '@backstage/core-plugin-api';

export function LegacyDeploymentPanel() {
  const discoveryApi = useApi(discoveryApiRef);
  const fetchApi = useApi(fetchApiRef);
  const errorApi = useApi(errorApiRef);

  // Use these APIs in the component's data-fetching hook.
  return <DeploymentPanelContent />;
}
```

Do not mix API refs and wiring from both frontend systems arbitrarily. Match imports to the active app/plugin system and Backstage version. The new frontend system reached 1.0 stability across the corresponding framework packages; current documentation recommends migrating gradually to the new system.

### 7.4. When to Use Suspense and Error Boundaries?

In the new frontend system:

- Page/extension boundaries provide Suspense fallbacks for loading extensions or promise-valued APIs.
- Error Boundaries isolate render errors or unhandled initialization errors inside components.
- `useApi` on a promise-valued API ref may suspend while pending and throw if initialization fails.

These boundaries do not replace domain request state handling such as empty deployment lists, HTTP 403, or 503. Expected API outcomes must be caught and modeled as UI states inside components. Use Error Boundaries for unexpected errors or render crashes; use inline states for request failures that users can understand and act upon.

## 8. Rendering Clear and Accessible States

### 8.1. Every State Needs Distinct Copy and Actions

Example presentation guide:

| State | Copy | Action |
| --- | --- | --- |
| Loading | "Loading deployments..." | No action needed; avoid unexplained disabled buttons |
| Empty | "No deployments for this service yet." | Create release or view guide if permitted |
| Error | "Could not load deployments right now." | Retry, display request ID if available |
| Denied | "You do not have permission to view deployments." | Contact owner or request access |
| Not found | "Service or deployment not found." | Return to Catalog or verify URL |
| Success | Display data and last updated time | Refresh, filter, open details |

Never reuse a single generic "Something went wrong" component for denied, empty, and not found. Each state should tell users what happened and what meaningful action comes next.

### 8.2. Keep Messages Concise and Contextual

Good messages:

- "Unable to load deployment history. Please try again later."
- "You do not have permission to view logs for this Component."
- "No results match the current filters."
- "Data last updated at 14:32; the latest refresh failed."

Poor messages:

- "Error."
- "Failed."
- "403 Forbidden: AuthorizationError at line 42..."
- "No data" when the request actually errored.

Never show raw upstream error messages if they could expose internal hostnames, queries, tokens, or sensitive details.

### 8.3. Accessibility

States must be perceivable by screen readers:

- Loading indicators can use `role="status"` and `aria-live="polite"`.
- Errors needing immediate attention can use `role="alert"` or an appropriate alert component.
- Retry buttons must have clear labels, e.g., "Retry loading deployments".
- Never rely on color alone to distinguish denied, error, and success states.
- When transitioning to access-denied or error states, manage focus sensibly; never steal focus during background refreshes.
- Skeletons should not replace semantic content for prolonged periods.

### 8.4. Retries and Refreshes

Retries suit transient errors such as network timeouts or 503s. Never retry infinitely automatically:

- 400: fix input.
- 401: re-authenticate.
- 403: request access or check policy.
- 404: verify resource reference.
- 409: reload state and resolve conflict.
- 429: honor `Retry-After` and back off.
- 5xx/network: bounded retry with increasing backoff and jitter.

For background refreshes, retain stale data when safe, record `updatedAt`, and flag stale data. For sensitive data or production-impacting views, you may require a successful refresh before enabling further actions.

### 8.5. Canceling Requests and Preventing Race Conditions

When a user changes entities, filters, or routes:

1. Abort the old request if the API supports `AbortSignal`.
2. Mark the previous request inactive.
3. Only allow responses from the current request to update state.
4. Do not surface "request aborted" as a system error.

If multiple requests run concurrently, use a request ID or sequence counter to identify the latest response. Never let an earlier entity's response overwrite the current entity's view.

## 9. Testing UI States

### 9.1. Testing Against a State Matrix

Every data view should have tests covering at least these cases:

| Scenario | Key assertion |
| --- | --- |
| Request pending | Loading indicator is visible |
| Response 200 with data | Data content is rendered |
| Response 200 empty list | Empty state appears with no error alert |
| Response 401 | Authentication message or appropriate sign-in flow |
| Response 403 | Access-denied state; no data displayed |
| Response 404 | Not-found state |
| Response 500/503 | Error state and retry action |
| Network rejection | Error state, spinner does not hang |
| Retry succeeds | Error transitions to success/empty |
| Unmount while pending | Request aborted or response ignored |
| Two sequential requests | Stale response does not overwrite newer response |
| Permission loading/denied/allowed | UI actions reflect each decision |

### 9.2. Using mockApis and renderInTestApp

Frontend test utilities provide `mockApis` to stub Utility APIs. You can mock discovery/fetch and pass them into `renderInTestApp`:

```tsx
import { screen } from '@testing-library/react';
import { mockApis, renderInTestApp } from '@backstage/frontend-test-utils';

it('shows the empty state when the backend returns no deployments', async () => {
  const discovery = mockApis.discovery.mock({
    getBaseUrl: async () => 'http://example.com/api/deployments/',
  });
  const fetch = mockApis.fetch.mock({
    fetch: async () =>
      new Response(JSON.stringify([]), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
  });

  await renderInTestApp(
    <DeploymentList entityRef="component:default/payment-api" />,
    {
      apis: [discovery, fetch, mockApis.error({ collect: true })],
    },
  );

  expect(
    await screen.findByText(/no deployments/i),
  ).toBeInTheDocument();
});
```

This is an illustrative test skeleton. Adjust component names, messages, and backend routes to match your plugin. `mockApis.fetch.mock` lets you control responses or simulate errors; `mockApis.error({ collect: true })` captures posted errors so tests do not trigger app-wide alerts.

### 9.3. Mocking Permissions

`mockApis.permission` can take static authorization outcomes or custom handlers. Use it to test both allow and deny:

- When permission returns ALLOW, the data component mounts and data fetching starts.
- When permission returns DENY, the access-denied state renders and the data-fetching component does not mount.
- While permission is pending, the UI shows permission loading.
- When the backend returns 403 after frontend received ALLOW, the UI transitions to denied.

Tests must verify both rendered content and side effects. For example, on DENY, verify the fetch API is never invoked if the design requires permission verification before fetching.

### 9.4. Testing Error Boundaries Separately

Write tests for render errors or thrown Utility API initializations to verify Error Boundaries display fallback UI while the rest of the portal remains functional. Do not substitute Error Boundary tests for HTTP error tests; 403/404/503 are request outcomes components must handle directly.

## 10. Common Design Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Mapping all errors to an empty list | Users think no data exists | Separate empty from error |
| Spinners without timeouts or context | UI appears frozen | Add deadlines, error states, and retry |
| Hiding buttons only in the frontend | Backend remains directly callable | Enforce permissions on the backend |
| Rendering 403 as a server error | Users retry pointlessly | Render access denied |
| Rendering 401 as 403 | Users do not realize re-login is needed | Separate authentication from authorization |
| Infinite retries | Amplifies upstream load and causes loops | Back off, bound retries, honor 429 |
| Refresh clears all existing data | Flickering and loss of context | Retain stale data when appropriate |
| Stale response overwrites newer one | Displays wrong entity/filter data | Abort or track request IDs |
| Surfacing raw errors in UI | Leaks technical/sensitive details | Map to user-friendly messages |
| Error Boundary catching domain errors | Loses inline recovery options | Catch HTTP errors in the data layer |

## 11. Sample Operational Flow for DEVOPS_BACKSTAGE

Suppose a frontend plugin displays deployment history for `payment-api`:

1. The page receives entity reference `component:default/payment-api`.
2. The plugin calls `usePermission` with the resource permission and entity reference.
3. While permission is loading, show a permission-checking indicator.
4. If DENIED, display the access-denied state and skip loading deployment history.
5. If ALLOWED, resolve the base URL via Discovery API and call the backend via Fetch API.
6. On initial load, render a skeleton; a 200 response with records renders the table.
7. An empty 200 response displays the empty state; 403 switches to denied; 404 displays not found; 5xx/network shows error and retry.
8. When the user refreshes, keep stale data if policy permits and show the updated timestamp.
9. If an older request is canceled due to switching Components, discard the stale response.
10. Unexpected errors report via Error API; immediately actionable errors render inline.

This workflow helps users distinguish empty data, stale data, upstream failures, and access denials while maintaining consistent behavior across plugin pages.

## 12. Practice Exercise

A frontend plugin named `deployment-dashboard` displays rollout status, deployment history, and a view-logs button per Component. Some Components belong to the Payments group, others to SRE; users may only view data allowed by permission policy.

Implement the following:

1. Design a state union for `loading`, `success`, `empty`, `error`, `denied`, and `notFound`.
2. Write a component checking `deploymentReadPermission` with `usePermission`.
3. Fetch deployment data only after permission returns ALLOW.
4. Use the Discovery API and Fetch API to call the backend.
5. Classify 401, 403, 404, 409, 429, 5xx, and network timeouts.
6. Design distinct empty states for "no deployments yet" and "no matching filter results".
7. Add bounded retries, background refresh, and request cancellation handling.
8. Write tests for permission deny, empty response, backend error, and retry success.
9. Test the UI with keyboard and screen reader for loading/error/denied states.

**Completion Criteria:** Users always know whether the plugin is loading, empty, failing, or denied; empty is never confused with error; sensitive data is never fetched without permission; the backend still enforces authorization; retries and refreshes avoid race conditions; all states are covered by tests.

## Official References

- [Backstage – Building Frontend Plugins](https://backstage.io/docs/frontend-system/building-plugins/)
- [Backstage – Consuming Utility APIs](https://backstage.io/docs/frontend-system/utility-apis/consuming/)
- [Backstage – Frontend Components with Authorization](https://backstage.io/docs/permissions/plugin-authors/05-frontend-authorization/)
- [Backstage – usePermission API](https://backstage.io/api/stable/functions/_backstage_plugin-permission-react.usePermission.html)
- [Backstage – Frontend Extensions: Suspense and Error Boundaries](https://backstage.io/docs/frontend-system/architecture/extensions/)
- [Backstage – Error Handling](https://backstage.io/docs/common-libraries/errors/)
- [Backstage – Testing with Utility APIs](https://backstage.io/docs/frontend-system/utility-apis/testing/)
