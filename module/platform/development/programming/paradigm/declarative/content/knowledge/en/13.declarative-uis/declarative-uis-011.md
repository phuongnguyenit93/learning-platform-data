# Verifying UI Output and Consistency Between Data and Display

In declarative UIs, developers describe the interface to display from current state: which data is present, which permissions the user holds, whether a request is loading or finished, and which conditions enable a button or input field. The framework translates that description into the DOM or a UI tree. Consequently, UI testing must answer two related questions:

1. **What can the user see and interact with?** Are content, control states, ordering, accessibility, and feedback after interactions accurate?
2. **Does the UI accurately reflect business data and state?** Are quantities, totals, filters, pagination, success messages, and persisted data consistent with the source of truth?

A screen can appear visually intact while displaying stale data, miscounting items, or reporting success before saving actually finishes. Conversely, backend data may be accurate while the UI fails to update because state was retained, caches were not invalidated, or an older response overwrote a newer result. Thorough testing verifies both displayed output and the relationships linking UI, state, APIs, and persisted data.

## 1. Declarative UI as a Function Expressing State

### Views Are Derived from State

A declarative UI can be modeled through this relationship:

\[
View = render(State, Props, Environment)
\]

Where:

- **State:** data and interaction state managed by the component or application.
- **Props:** data and callbacks passed down by a parent component.
- **Environment:** language, theme, viewport, permissions, feature flags, or runtime configuration.
- **View:** the resulting UI that users can observe and interact with.

When state changes, the framework computes which UI regions need updating. The author describes the desired outcome; the framework decides how to update the DOM or native views.

Example of a cart with state:

~~~js
const cart = {
  items: [
    { id: "p1", name: "Keyboard", quantity: 2, unitPrice: 500000 },
    { id: "p2", name: "Mouse", quantity: 1, unitPrice: 300000 }
  ]
};

const itemCount = cart.items.reduce(
  (sum, item) => sum + item.quantity,
  0
);

const total = cart.items.reduce(
  (sum, item) => sum + item.quantity * item.unitPrice,
  0
);
~~~

The UI should show two products, a total quantity of 3, and a total price of 1,300,000 VND. Total quantity and total price are derived data from the line items. Storing them in independent state variables and updating them separately risks ending up with a modified item list alongside an unchanged total.

### Testing the Contract Between State and View

For any defined state, establish the corresponding display expectations:

| Data state | Expected UI outcome |
|---|---|
| Empty list | Empty-data message, no placeholder/fake rows shown |
| 2 products, total quantity 3 | Displays 2 products and total quantity of 3 |
| One product out of stock | Purchase button for that item is disabled or shows appropriate status |
| Loading | Displays loading state; does not present stale data as fresh results unless contract permits |
| API error | Displays error message and appropriate retry action |
| Save succeeded | Displays success state and reflects updated data |

Tests do not merely assert that a piece of text appears. They verify that the view accurately represents state and business rules.

## 2. Identifying Sources of Truth and Derived Data

### Single Source of Truth

Each value should have a clear source of truth. For instance, cart total derives from line items; order status comes from the server; active filters belong to screen state.

If the same data is stored independently in multiple places, copies can diverge:

- Item list in a parent component.
- Copied item list inside a child component.
- Total item count stored in separate state.
- Total price stored in another state.
- API cache holding an earlier version.

Not every copy is wrong. Caches and local state may be needed for performance or responsiveness. However, define clearly which copy is authoritative, which are derived copies, when synchronization occurs, and how discrepancies are resolved.

### Prefer Computing Derived Values

React example:

~~~jsx
function CartSummary({ items }) {
  const itemCount = items.reduce(
    (sum, item) => sum + item.quantity,
    0
  );

  const total = items.reduce(
    (sum, item) => sum + item.quantity * item.unitPrice,
    0
  );

  return (
    <section aria-label="Cart summary">
      <p data-testid="item-count">Quantity: {itemCount}</p>
      <p data-testid="total">Total: {total.toLocaleString("vi-VN")} đ</p>
    </section>
  );
}
~~~

Tests should verify that input items accurately determine summary output:

~~~jsx
render(
  <CartSummary
    items={[
      { id: "p1", quantity: 2, unitPrice: 500000 },
      { id: "p2", quantity: 1, unitPrice: 300000 }
    ]}
  />
);

expect(screen.getByText("Quantity: 3")).toBeInTheDocument();
expect(screen.getByText("Total: 1.300.000 đ")).toBeInTheDocument();
~~~

This test verifies what the user actually observes. If the component miscalculates the total, the test fails even when input items remain unchanged.

### When Must Derived State Still Be Stored?

Expensive calculations or point-in-time snapshots may be memoized or cached. In those cases, specify invalidation conditions:

- Which input data invalidates the old result?
- Which version is the result tied to?
- While caches refresh, does the UI show loading, stale data, or new data?
- Can stale results be displayed without misleading the user?

Tests should vary inputs and verify that derived values recompute or caches invalidate promptly.

## 3. Testing UI According to User Behavior

### Querying Elements by Semantics

Tests should locate elements by role, accessible name, label, or user-visible text. Example:

~~~jsx
const saveButton = screen.getByRole("button", {
  name: "Save changes"
});

expect(saveButton).toBeEnabled();
~~~

This verifies both the button's presence and its accessibility semantics. If a button lacks an accessible name, the test catches an accessibility defect.

Prefer queries in this priority order:

1. Role and accessible name.
2. Form control label.
3. Placeholder or visible text when appropriate.
4. Test IDs when no stable semantic query exists.

Avoid selecting elements by CSS classes or deep DOM structure unless that structure is part of the user-facing contract. Styling refactors or wrapper changes should not break behavioral tests.

### Testing Interactions, Not Just Initial Snapshots

A UI can render accurately on initial mount yet fail to update after interactions. Simulate realistic actions:

- Typing into fields.
- Toggling checkboxes, radio buttons, or select options.
- Clicking save buttons.
- Switching pages or changing filters.
- Opening/closing dialogs.
- Retrying after errors.

Example using React Testing Library and `user-event`:

~~~jsx
test("updates quantity and total when incrementing an item", async () => {
  const user = userEvent.setup();

  render(<Cart initialItems={[
    { id: "p1", name: "Keyboard", quantity: 1, unitPrice: 500000 }
  ]} />);

  expect(screen.getByText("Total: 500.000 đ")).toBeInTheDocument();

  await user.click(
    screen.getByRole("button", { name: "Increase quantity Keyboard" })
  );

  expect(screen.getByText("Quantity: 2")).toBeInTheDocument();
  expect(screen.getByText("Total: 1.000.000 đ")).toBeInTheDocument();
});
~~~

The test verifies a state transition: incrementing quantity updates state and the view reflects the new state.

### Avoid Testing Internal Implementation Details

In declarative UIs, frameworks may re-render components multiple times or change internal state representation across versions. Tests focused on DOM output, accessibility, and user behavior outlast tests asserting render counts, state variable names, or hook call ordering.

Unit tests work well for pure functions like calculating totals, while component tests are still required to verify those results render onto the interface properly.

## 4. Testing UI States

A data-driven component typically has more states than just "has data" and "no data".

### Loading, Success, Empty, and Error

List screen example:

~~~jsx
function OrdersPanel({ state }) {
  if (state.status === "loading") {
    return <p role="status">Loading orders...</p>;
  }

  if (state.status === "error") {
    return (
      <div role="alert">
        <p>Unable to load orders.</p>
        <button onClick={state.retry}>Retry</button>
      </div>
    );
  }

  if (state.orders.length === 0) {
    return <p>No orders yet.</p>;
  }

  return (
    <ul aria-label="Orders list">
      {state.orders.map(order => (
        <li key={order.id}>
          {order.code} — {order.status}
        </li>
      ))}
    </ul>
  );
}
~~~

Write dedicated tests for each state:

| Case | Verification |
|---|---|
| Loading | Has `status` role and loading message |
| Error | Has `alert`, understandable message, and retry button |
| Empty | Displays empty state, no data rows |
| Success with data | Accurate row count, order codes, and statuses |
| Success after retry | Data appears and error alert disappears |

If the application retains stale data during refresh, specify explicitly whether stale data stays visible with a refreshing indicator or is replaced by a skeleton. Tests must match that contract.

### Avoiding Impossible States

Using independent booleans like `isLoading`, `hasError`, and `isEmpty` allows components to accidentally enter `isLoading = true` and `hasError = true` simultaneously. A state machine or discriminated union describes valid states cleanly:

~~~ts
type OrdersState =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "success"; orders: Order[] };
~~~

With this type, each state carries only the data valid for that state. Tests cover each branch without needing to handle impossible boolean combinations.

## 5. Verifying Data and UI After Asynchronous Operations

### UI Reflects Server State

When a user submits a form, typical steps include:

1. User edits local draft data.
2. UI performs validation.
3. Application sends request.
4. Server checks authorization and business rules.
5. Server persists data and returns response.
6. Application updates cache/state.
7. UI displays the updated outcome.

A test checking only that a button was clicked does not prove data was saved. Verify that the response was processed and the view reflects returned data or freshly fetched authoritative data.

Example:

~~~jsx
test("displays updated name after server confirms update", async () => {
  const user = userEvent.setup();
  server.use(
    http.patch("/api/profile", async ({ request }) => {
      const body = await request.json();
      return HttpResponse.json({
        id: "u1",
        name: body.name,
        version: 2
      });
    })
  );

  render(<ProfileEditor profile={{ id: "u1", name: "An", version: 1 }} />);

  const nameInput = screen.getByRole("textbox", { name: "Full name" });
  await user.clear(nameInput);
  await user.type(nameInput, "An Nguyen");
  await user.click(screen.getByRole("button", { name: "Save" }));

  expect(await screen.findByText("Changes saved")).toBeInTheDocument();
  expect(screen.getByText("An Nguyen")).toBeInTheDocument();
});
~~~

This example uses MSW to mock APIs at the network boundary; the test avoids hitting a real server while still exercising request/response handling through the API client. Exact handler syntax varies by MSW version.

### Tests Should Not Falsely Claim Data Was Persisted

If a mocked API always returns success, the test proves only that the component reacts properly to a simulated response. It does not prove the real database wrote anything. Verifying persistence requires integration tests against a real backend/database or API tests in a test environment.

Distinguish:

- **Component tests:** state and view respond accurately to props, events, and mocked responses.
- **Integration tests:** frontend components, API clients, and backend cooperate accurately; persistence can be verified via API or test database.
- **End-to-end tests:** users complete flows from UI to backend in a near-production environment.

Each test layer answers a different question. Never mock every layer and claim end-to-end data consistency is proven.

### Optimistic UI

Some applications update the UI immediately before server confirmation for perceived responsiveness. For instance, checking off a task marks it done immediately while the request is in flight.

Optimistic updates require clear rules:

- When does the UI update provisionally?
- Once the server confirms, which returned data replaces provisional data?
- If the server rejects, does it roll back to prior state?
- If multiple rapid edits happen, does rolling back one wipe newer edits?
- Is a syncing indicator shown so the user understands what is happening?

Tests should cover both success and failure. For failures, inspect final state and messaging—not merely whether an error toast appeared.

## 6. Consistency Across Lists, Filters, Pagination, and Aggregations

### Lists and Counts

If a screen displays "25 results" while showing only 20 rows due to page size, distinguish total matching records from rows shown on the current page. Labels and API responses need unambiguous semantics.

Example API response:

~~~json
{
  "items": [
    { "id": "o1", "code": "DH-001" },
    { "id": "o2", "code": "DH-002" }
  ],
  "page": 0,
  "pageSize": 2,
  "totalItems": 5,
  "totalPages": 3
}
~~~

Page one UI should show two rows, five total results, and pagination controls for the next page. Never compute total results from the length of the current page's `items` array.

### Filters and Displayed Data

When a user selects status `PAID`, both the request and the filter badge must use the same value. If the UI label reads "Paid" while the query parameter still sends `PENDING`, returned data mismatches the selection.

Tests should verify:

- Selected filter displays accurately.
- Requests include the right parameters.
- Displayed list contains only items satisfying the filter.
- Total counts and pagination match.
- Clearing filters restores the default dataset.

### Sorting and Display Order

If a user chooses to sort by newest date, tests must verify actual row order against real data. When multiple rows share timestamps, the backend should apply a stable tie-breaker such as ID so pagination never jumps across pages.

Do not assert merely that the dropdown displays "Newest"; assert the list is actually ordered per contract.

### Aggregations and Formatting

On dashboards, metrics such as total revenue, order count, and conversion rate must share the same date range, filters, and timezone. One widget refreshing while another holds stale cache creates a self-contradictory dashboard.

Tests should verify:

- Related widgets share the same filters/version.
- Totals equal the sum of subgroups where defined that way.
- Rounding and currency/percentage formatting are consistent.
- Missing data displays as 0, empty, or N/A per specification.
- Timestamps convert to the expected timezone.

## 7. Race Conditions and Stale Responses Overwriting Newer Data

### Real-Time Search

Suppose a user types quickly:

1. Sends search request for "ca".
2. Sends search request for "cat".
3. Response for "cat" arrives first.
4. Response for "ca" arrives later.

If the app applies every response in arrival order, the stale "ca" response overwrites the newer "cat" results. The displayed list no longer matches the active input.

### Using Request Identity or Canceling Stale Requests

One approach assigns sequence numbers:

~~~js
let latestRequestId = 0;

async function search(query) {
  const requestId = ++latestRequestId;
  setState({ status: "loading", query });

  const result = await searchApi(query);

  if (requestId !== latestRequestId) {
    return;
  }

  setState({ status: "success", query, result });
}
~~~

Another approach uses `AbortController` to cancel the prior request before issuing a new one. Regardless of strategy, still guard state against stale responses because not every transport or server halts work instantly upon client cancellation.

Tests can control response completion order:

~~~js
const first = deferred();
const second = deferred();
searchApi
  .mockReturnValueOnce(first.promise)
  .mockReturnValueOnce(second.promise);

fireEvent.change(searchInput, { target: { value: "ca" } });
fireEvent.change(searchInput, { target: { value: "cat" } });
await waitFor(() => expect(searchApi).toHaveBeenCalledTimes(2));

await act(async () => {
  second.resolve([{ id: "2", name: "Cat" }]);
  await second.promise;
});
expect(await screen.findByText("Cat")).toBeInTheDocument();

await act(async () => {
  first.resolve([{ id: "1", name: "Car" }]);
  await first.promise;
});
expect(screen.queryByText("Car")).not.toBeInTheDocument();
expect(screen.getByText("Cat")).toBeInTheDocument();
~~~

This test verifies that stale responses do not overwrite newer state. `deferred` is a helper creating a Promise that tests can resolve manually.

### Caching and Invalidation

Query/cache libraries key responses by query key. Omitting a filter, tenant, or version from the key can cause one screen to show data belonging to another query. If a mutation succeeds without invalidating caches, the UI keeps displaying stale data.

Tests should verify:

- Query keys include every parameter affecting results.
- Mutations update or invalidate affected caches properly.
- Switching accounts/tenants never displays data from the prior scope.
- Refetches do not clobber newer changes.

## 8. Testing Forms and User Input

### Input Values Must Reflect State

In controlled inputs, displayed values are driven by state. Typing updates state via events; the subsequent render reflects the updated value.

Example:

~~~jsx
function QuantityInput({ value, onChange }) {
  return (
    <label>
      Quantity
      <input
        type="number"
        min="1"
        value={value}
        onChange={event => onChange(Number(event.target.value))}
      />
    </label>
  );
}
~~~

Tests should check both input and display directions:

- Entering a new number updates the input's value.
- Surrounding state/summaries update accordingly.
- Out-of-bounds values are blocked or flagged per contract.
- Resetting the form returns both inputs and summaries to the same baseline state.

### Client-Side and Server-Side Validation

Client validation provides quick feedback yet never replaces server validation. The server may still reject requests due to changed data, insufficient permissions, or business rules.

Tests should cover:

- Required fields and formats.
- Boundary values, negative numbers, and max lengths.
- Server errors mapped to specific fields or shown as form-level messages.
- Editing invalid data allows resubmission.
- Submit buttons never stay permanently locked after errors.

Do not assert solely on red input borders; ensure errors have accessible text linked to their inputs via `aria-describedby` or an equivalent mechanism.

### Data Normalization and Display Formatting

Dates, currencies, decimals, and text may be normalized during input or submission. For example, entering `1.000,50` in a Vietnamese locale requires parsing separators correctly instead of turning it into `1` or `100050`.

Tests should distinguish:

- Raw text typed by the user.
- Normalized value stored in state.
- Payload value sent to the API.
- Value persisted by the server.
- Formatted string displayed in the UI.

Avoid comparing formatted display strings directly against raw numeric data without explicit conversion steps.

## 9. Testing Accessibility and Displayed Content

Consistency is not just numbers. Users must understand content and control states:

- Buttons have accessible names matching their actions.
- Loading states announce via `status`/live regions where appropriate.
- Critical errors announce via `alert` or link cleanly to affected fields.
- Tables have proper headers and column alignment.
- Dialogs have accessible names, manage focus, and close as designed.
- `disabled` and `read-only` are used with accurate semantics.
- Displayed text is not clipped so as to hide essential info across supported viewports.

DOM tests can assert roles, labels, and disabled states. Automated accessibility checks like axe catch structural violations; manual testing remains necessary for keyboard navigation, focus order, screen readers, and message clarity.

## 10. Layers of UI Testing

No single test type catches every defect. Split tests by scope and feedback speed.

| Test type | Scope | What to verify |
|---|---|---|
| Unit test | Pure calculations, selectors, reducers, formatters | Data rules and derived values |
| Component test | Single component with props/state/events | DOM output, states, interactions, and accessibility |
| Integration test | Multiple components, router, store, query cache, API client | Data flows across boundaries |
| End-to-end test | Real browser and test backend | Full user journeys and real persistence |
| Visual regression | Screenshots at fixed viewports/themes | Layout, spacing, typography, responsiveness |
| Contract test | Frontend/backend schema contract | Schemas, types, statuses, and response semantics |

### Unit Tests for Derived Logic

Isolate calculations such as totals, counts, display permissions, or button states into pure functions whenever possible. Function tests execute fast and cover edge cases easily.

~~~js
function canSubmit(form) {
  return form.name.trim().length > 0
    && form.quantity >= 1
    && !form.saving;
}

test("disallows submit when name is blank", () => {
  expect(canSubmit({
    name: "   ",
    quantity: 1,
    saving: false
  })).toBe(false);
});
~~~

Unit tests alone do not prove the UI button is actually disabled. Component tests must still confirm logical outputs map properly to the `disabled` attribute.

### Component Tests with Realistic DOMs

React Testing Library encourages querying and interacting through the DOM just as users do. Vue Testing Library, Angular Testing Library, and peers share the same goal.

Run tests in simulated DOM environments like jsdom or happy-dom where suitable. Behaviors relying on actual layout, dimensions, CSS, or full browser APIs must run in a real browser.

### End-to-End Tests

Playwright or Cypress can open the application in a real browser, interact via roles/text, and observe network calls. Use isolated test data, dedicated test accounts, and database resets between runs to avoid order dependencies.

Focus E2E tests on high-value flows: authentication, CRUD operations, filtering/pagination, simulated checkout, authorization, and critical error handling. Avoid duplicating every small permutation already covered by component tests.

## 11. Visual Regression and Snapshots

### What Does Visual Regression Catch?

Visual regression compares screenshots against baselines at identical viewports, browsers, fonts, themes, and data. It excels at catching:

- Overflowing or clipped text.
- Layout shifts after CSS edits.
- Unintended colors or typography changes.
- Disappearing or overlapping components.
- Broken responsive breakpoints.

Screenshots are meaningful only in controlled environments. Unloaded fonts, animations, timestamps, random data, or dynamic ads create noisy false diffs.

### DOM Snapshots Do Not Replace Semantic Assertions

Large DOM snapshots break on wrapper, class, or attribute-order changes, creating noisy reviews. Updating a snapshot merely because a test failed does not prove the change is right.

Prefer meaningful assertions:

- Are names and values accurate?
- Is the button disabled under the right conditions?
- Does the table have the right row count?
- Do error messages appear at the right time?
- Can users operate controls via keyboard?

Snapshots and visual diffs supplement assertions for properties hard to express programmatically.

## 12. Testing SSR, Hydration, and Client Rendering

Applications can render HTML on the server and hydrate on the client. Verify:

- Initial HTML contains expected content for server-supplied data.
- Client hydration produces no mismatch between server markup and client render.
- Browser-dependent values (local storage, viewport, timezone) do not cause unexpected initial differences.
- Post-hydration loading states do not flicker or wipe content.
- Event handlers attach and function properly after hydration.

Never read `window`, `localStorage`, or viewport dimensions during server rendering without a compatible abstraction. When content must depend on client environment, define update timing and test that transition.

## 13. Mock Data, Fixtures, and Test Isolation

### Fixtures Must Represent Realistic Scenarios

Good fixtures include data sufficient to exercise rules: multiple states, edge values, duplicates, varied timestamps, and differing permissions. Overly trivial fixtures hide pagination, sorting, and aggregation bugs.

Use factories providing sensible defaults with per-test field overrides. Each test should allocate isolated data or reset state/caches so tests never leak into subsequent runs.

### Avoid Uncontrolled Time and Randomness

If the UI displays "today", "2 days left", or timezone-adjusted dates, tests should freeze the clock and timezone. For random IDs, seed or mock generators for deterministic repeatability.

### Testing Tenants and Authorization

In multi-tenant apps, verify that switching tenants updates query keys, displayed data, and permissions. Do not check only that menus hide; backends must enforce authorization too. Integration tests should confirm users cannot read another tenant's data via API.

## 14. Property-Based and Invariant Testing

Beyond fixed examples, assert invariants that must hold across all valid inputs.

Examples:

- Total quantity equals the sum of quantities across visible rows.
- Total price equals the sum of quantity times unit price after discount rules.
- Row count on a page never exceeds page size.
- Rows excluded by active filters never appear.
- Every item ID in a view is unique.
- Deleting an item never increases total quantity.
- Changing sort order preserves the item set when filters stay unchanged.

Property-based testing generates varied structured inputs and verifies invariants. For UIs, this suits selectors, formatters, or focused component scopes without needing full-browser fuzzing.

### Cart Invariant Example

~~~js
function totalQuantity(items) {
  return items.reduce((sum, item) => sum + item.quantity, 0);
}

function totalPrice(items) {
  return items.reduce(
    (sum, item) => sum + item.quantity * item.unitPrice,
    0
  );
}

test("total price is non-negative when all prices and quantities are valid", () => {
  const items = [
    { quantity: 2, unitPrice: 100 },
    { quantity: 1, unitPrice: 50 }
  ];

  expect(totalQuantity(items)).toBe(3);
  expect(totalPrice(items)).toBe(250);
  expect(totalPrice(items)).toBeGreaterThanOrEqual(0);
});
~~~

This is a small example; full property-based tests generate many lists and verify invariants across cases including empty lists and boundary values.

## 15. Test Matrix by Data and Display State

To avoid blind spots, build a matrix combining key axes:

| Axis | Cases to cover |
|---|---|
| Data volume | 0, 1, exact page size, beyond page size, very large |
| Data quality | Complete, missing optional fields, boundary values, duplicate IDs |
| Request state | Idle, loading, success, empty, error, retry |
| Consistency | Fresh data, stale cache, out-of-order response, pending update |
| Permissions | Authorized, read-only, unauthorized, tenant switch |
| Viewport | Mobile, tablet, desktop |
| Locale | Language, timezone, number/currency formatting |
| Interactions | Type, select, submit, cancel, refresh, back/forward |

You do not need the Cartesian product of every combination. Prioritize high-risk scenarios and pairwise coverage to keep suite sizes manageable while catching critical interactions.

## 16. Investigation Workflow When UI Mismatches Data

When a screen shows wrong data, trace from data source to view:

1. Confirm the API response carries expected data and version.
2. Check whether data was parsed/normalized into the right types.
3. Check whether the query cache or store received the new response.
4. Check whether selectors/computed values read from the right state source.
5. Check whether the component received updated props and rendered the right branch.
6. Inspect the final DOM, formatting, timezone, and accessibility labels.
7. If multiple instances or services are involved, check whether caches or replicas serve differing versions.

Record request IDs, entity IDs, data versions, and UI state when investigating. Avoid logging sensitive data or personal information beyond what diagnostics require.

### Distinguishing Source Bugs from Display Bugs

If the API returned correct data yet the UI is wrong, focus on mapping, state updates, stale responses, selectors, and rendering. If the API returned wrong data, inspect the backend, caches, filters, permissions, and consistency model. If the API reflects eventual consistency rather than the latest write yet, the UI should show sync status or last-updated time.

## 17. Pre-Release Checklist for Data-Driven UIs

- Source of truth for every value is clear.
- Derived values are not stored redundantly unless justified.
- Loading, empty, success, and error states are fully described.
- Lists, totals, filters, sorting, and pagination share consistent criteria.
- Successful mutations update or invalidate relevant caches.
- Stale responses cannot overwrite newer data.
- Optimistic updates roll back cleanly when rejected by the server.
- Forms display accurate values, validation, and server errors.
- Key actions have accessible names and keyboard behavior.
- Component tests cover user interactions and state transitions.
- Integration/E2E tests verify critical persistence workflows.
- Visual regression covers sensitive layouts in controlled environments.
- Test data is isolated; clock, timezone, and randomness are controlled.
- Telemetry links requests, data versions, and UI states during investigations.

## 18. Common Misconceptions

**"If a component renders cleanly once, the UI is correct."** False. Interfaces must also handle state transitions, async responses, and user interactions accurately.

**"If text appears on screen, data was saved."** False. Text can come from optimistic state or mocked responses. Verify persistence in integration/E2E tests when required.

**"Snapshot tests prove the UI is right."** False. Snapshots capture one structural representation at a point in time; they do not validate data semantics, accessibility, or behavior.

**"Testing render counts is the best way to test React."** False. Render counts are volatile implementation details; testing DOM output and behavior is far more resilient.

**"When an API returns fresh data, all components update automatically."** Not necessarily. Cache keys, copied state, memoization, or stale closures can prevent views from updating.

**"Optimistic updates don't need error tests."** False. When the server rejects, the UI must roll back or convey unsynced state per contract.

**"Hiding a button is enough to secure data."** False. Authorization must be enforced server-side; UI controls reflect permissions and aid UX only.

**"Visual tests replace component tests."** False. Screenshots catch layout regressions yet miss filter logic, saved data, focus management, and interactive state transitions.

## 19. Self-Check Questions

1. Why should a view be regarded as a function of state, props, and environment?
2. When should a value be derived rather than stored in separate state?
3. How do component tests proving UI response to mocked payloads differ from integration tests proving data persistence?
4. Why must loading, empty, error, and success states each be tested explicitly?
5. How do you prevent stale search responses from overwriting newer results?
6. When a paginated API returns two rows alongside `totalItems: 5`, what should the UI display?
7. How must optimistic updates behave when the server rejects a request?
8. Why should tests query buttons by role and accessible name?
9. How do visual regression tests and DOM assertions complement each other?
10. Which invariants help verify consistency between data and display?

Testing declarative UIs goes beyond checking that the DOM contains a few expected elements. Verify that every state renders the right view, every interaction produces valid state transitions, derived values match authoritative sources, and asynchronous responses never regress the UI to stale versions. Combine component tests, integration tests, E2E tests, and visual regression according to the question each layer answers so you gather solid evidence of both user behavior and data consistency.
