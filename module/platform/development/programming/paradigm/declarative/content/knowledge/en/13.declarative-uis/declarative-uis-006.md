# Derived Properties and Avoiding Multiple Copies of the Same Truth

Declarative UIs describe what users should see in the current state. From source data, interaction state, and display rules, the application computes the needed properties and builds the corresponding interface. A property can be derived from other values rather than stored separately.

For example, a shopping cart has a list of items and quantities. The pre-discount subtotal is the sum of unit price multiplied by quantity. If the application stores the item list, quantities, unit prices, and a separate `subtotal` variable simultaneously, every update to any field must also update `subtotal`. If even one update path forgets to do so, the UI displays two conflicting numbers for the same cart.

The key principle is **storing independent data as the source of truth, while deriving computable values from that source**. This organization reduces duplicate state, clarifies data relationships, and keeps the UI aligned with current inputs.

However, not every computed value must be recalculated everywhere. Sometimes caching, snapshotting, or storing results is warranted for performance, history, auditing, or business requirements. In those cases, clearly define which data is authoritative, which is a read copy, and how consistency is maintained.

## 1. What Is a Derived Property?

A derived property is a value computed from other data or state according to a deterministic rule.

Examples:

- Total item count in a cart computed from individual line quantities.
- Order value computed from prices, quantities, taxes, and discounts.
- Save button enabled when the form has valid changes.
- Displayed list filtered from a source list and search keyword.
- Status label inferred from data fields and current workflow progress.
- Selected item count computed from a set of selected IDs.
- Continue button enabled when all requirements of the current step are met.

This can be expressed as a function:

\[
y = f(x_1, x_2, \ldots, x_n)
\]

Here the \(x\)'s are source data and \(y\) is the derived property. If the inputs have not changed and function \(f\) is deterministic, \(y\) can be recomputed whenever needed.

Example:

~~~ts
type CartLine = {
  productId: string;
  unitPrice: number;
  quantity: number;
};

function calculateSubtotal(lines: CartLine[]): number {
  return lines.reduce(
    (sum, line) => sum + line.unitPrice * line.quantity,
    0
  );
}
~~~

`subtotal` does not need to be a separate state variable if it is only used for displaying a value computed from current `lines`.

### 1.1. Source State vs. Derived State

Distinguish between these categories:

| Category | Meaning | Examples |
|---|---|---|
| Source state | Values created or changed independently | Cart lines, quantities, user selections |
| Derived property | Values computed from source state | Subtotal, total item count, checkout eligibility |
| Independent interaction state | User intent or progress not inferable from other data | Open menu, selected tab, unsaved draft |
| External sync state | Results or progress of another system | Loading request, server payment confirmation |

Do not confuse interaction state with derived properties. Whether a menu is open is usually an independent interaction event that cannot be computed from a product list. By contrast, the count of displayed rows can be computed from the filtered list.

### 1.2. A Value Can Be Derived Even When It Looks Like Data

For example, a screen has:

~~~text
items = [ ... ]
itemCount = 4
~~~

If `itemCount` always equals the length of `items`, then `itemCount` is duplicate data. When adding or removing an element, both must be updated together.

If `itemCount` represents total warehouse inventory supplied by another system, it may be independent source data. The same variable name can carry different meanings depending on the data contract.

The question to ask is not "is this value a number?", but "from which sources can this value be uniquely computed, and does it need an independent existence?"

## 2. Single Source of Truth: One Authoritative Place for Each Fact

Single source of truth is an organizational principle where every business fact has one clear authoritative source. Multiple components may read or hold copies of data, yet they must know which copy determines the true value during conflicts.

For example, an e-commerce application may define:

- The server is the authoritative source for catalog prices.
- The client cart is the authoritative source for unsubmitted user selections in the current session.
- The server is the authoritative source for final prices and payment status.
- The UI derives a provisional subtotal from the cart being edited.
- The order history screen uses the price snapshot taken when the order was confirmed.

Single source of truth does not mean an entire application may have only one object or one database. It means each fact has a clear owner and synchronization rule.

### 2.1. Problems When Two State Copies Are Both Treated as Sources

Suppose a component stores both `items` and `itemCount`:

~~~tsx
const [items, setItems] = useState<CartLine[]>([]);
const [itemCount, setItemCount] = useState(0);
~~~

When adding a product, code must update two states:

~~~tsx
function addItem(line: CartLine) {
  setItems(current => [...current, line]);
  setItemCount(current => current + line.quantity);
}
~~~

When removing items, changing quantities, reloading the cart, or restoring a draft, every update path must remember to adjust `itemCount`. One missed path produces inconsistent state.

If `itemCount` is simply total quantity:

~~~tsx
const itemCount = items.reduce(
  (sum, line) => sum + line.quantity,
  0
);
~~~

there is no second update path to synchronize. The UI always computes `itemCount` from current `items`.

### 2.2. Business Facts and Presentation Are Two Layers

One value can have multiple presentations without representing multiple facts.

For example, an internal order status is **SHIPPED**. The UI may show:

- English label: Shipping.
- Blue color.
- Delivery truck icon.
- Helper text: Order has left the warehouse.

Labels, colors, and icons can be derived from `status` using a lookup table. There is no need to store `statusText`, `statusColor`, and `statusIcon` separately if they depend solely on `status` and locale.

~~~ts
const statusPresentation = {
  PENDING: { label: "Pending", color: "gray" },
  PAID: { label: "Paid", color: "green" },
  SHIPPED: { label: "Shipping", color: "blue" },
  CANCELLED: { label: "Cancelled", color: "red" }
} as const;

const presentation = statusPresentation[order.status];
~~~

If users can customize colors by theme, color may also depend on the active theme. In that case, the derivation function accepts both `status` and `theme`.

## 3. Example: Shopping Cart with Minimal State

Consider a cart with line items. Each line stores product ID, unit price when added, and quantity.

~~~ts
type CartLine = {
  productId: string;
  name: string;
  unitPrice: number;
  quantity: number;
};

type CartState = {
  lines: CartLine[];
  couponCode: string;
};
~~~

From this state we can compute:

~~~ts
const itemCount = lines.reduce(
  (sum, line) => sum + line.quantity,
  0
);

const subtotal = lines.reduce(
  (sum, line) => sum + line.unitPrice * line.quantity,
  0
);

const hasItems = lines.length > 0;
const canCheckout = hasItems && lines.every(
  line => line.quantity > 0
);
~~~

If a discount is calculated from a coupon code, the discount amount can be derived once data and rules are available:

~~~ts
const discount = calculateDiscount(subtotal, coupon);
const total = Math.max(0, subtotal - discount);
~~~

The UI simply reads derived values:

~~~tsx
function CartSummary({ lines, coupon }: Props) {
  const subtotal = calculateSubtotal(lines);
  const discount = calculateDiscount(subtotal, coupon);
  const total = Math.max(0, subtotal - discount);

  return (
    <section>
      <p>Subtotal: {formatMoney(subtotal)}</p>
      <p>Discount: {formatMoney(discount)}</p>
      <strong>Total: {formatMoney(total)}</strong>
      <button disabled={lines.length === 0}>
        Checkout
      </button>
    </section>
  );
}
~~~

When quantity changes, the component re-renders with updated `lines` and recalculates `subtotal`. No effect is needed to sync `subtotal` after `lines` changes.

### 3.1. Do Not Store `total` If It Is Only a Computed Result

An error-prone pattern:

~~~tsx
const [lines, setLines] = useState<CartLine[]>([]);
const [subtotal, setSubtotal] = useState(0);

function changeQuantity(productId: string, quantity: number) {
  setLines(current =>
    current.map(line =>
      line.productId === productId
        ? { ...line, quantity }
        : line
    )
  );

  setSubtotal(/* computed from some version of lines */);
}
~~~

The problem is that `setLines` does not immediately update `lines` in the current closure. Computing `subtotal` from the stale variable leaves `subtotal` reflecting pre-update state. Even when using updater functions properly, calculation logic must be duplicated across every update path.

Simpler approach:

~~~tsx
const [lines, setLines] = useState<CartLine[]>([]);
const subtotal = calculateSubtotal(lines);
~~~

The displayed value is always computed from current state during render.

### 3.2. Displayed Price and Payable Price Can Differ

The client can compute a provisional subtotal for responsive feedback. However, the server must recalculate the final price based on authoritative prices, taxes, shipping fees, inventory, and promotion policies at confirmation time.

Accordingly, distinguish:

- Client subtotal: provisional estimate for display.
- Server quote: server-confirmed quote under current conditions.
- Order total: finalized total snapshot recorded when the order is created.

Never treat browser-side calculations as authoritative for payment. Derived UI properties support user experience, while critical business rules must be validated server-side.

## 4. Example: Filtered and Sorted List

A management screen holds all tasks along with filters by status, keyword, and owner.

Independent source state:

~~~ts
type Task = {
  id: string;
  title: string;
  status: "OPEN" | "IN_PROGRESS" | "DONE";
  ownerId: string;
};

type TaskViewState = {
  tasks: Task[];
  query: string;
  statusFilter: string;
  sortBy: "title" | "status";
};
~~~

The displayed list is derived:

~~~ts
const visibleTasks = tasks
  .filter(task =>
    task.title.toLowerCase().includes(query.toLowerCase())
  )
  .filter(task =>
    statusFilter === "ALL" || task.status === statusFilter
  )
  .toSorted((a, b) =>
    a[sortBy].localeCompare(b[sortBy])
  );
~~~

Storing both `tasks` and `visibleTasks` in state requires syncing the displayed list whenever `tasks`, `query`, `statusFilter`, or `sortBy` changes. Missing one dependency leaves stale results on screen.

Deriving expresses the exact relationship:

\[
visibleTasks = sort(filter(tasks, query, statusFilter), sortBy)
\]

Changing any input produces a new displayed list under the same rule.

### 4.1. Selection Set and Selected Count

If the UI supports multi-row selection, independent state can be a set of IDs:

~~~ts
const [selectedIds, setSelectedIds] = useState<Set<string>>(
  () => new Set()
);
~~~

Derived properties:

~~~ts
const selectedCount = selectedIds.size;

const selectedTasks = tasks.filter(task =>
  selectedIds.has(task.id)
);

const allVisibleSelected =
  visibleTasks.length > 0 &&
  visibleTasks.every(task => selectedIds.has(task.id));
~~~

There is no need to store `selectedIds`, `selectedCount`, `selectedTasks`, and `allVisibleSelected` as four separate state variables. They are different views over one set of IDs and `tasks` data.

Note that `selectedIds` may contain IDs no longer in `tasks` after data reloads or deletions. Decide on a policy: keep selections to support pagination, or prune invalid IDs. That policy belongs to the interaction model, while `selectedTasks` should still be computed from existing sources.

## 5. Choose Minimal State Before Writing the UI

When designing a component, list the values that genuinely need to be remembered across renders. Values computable from current state or props usually do not need storage.

A classification table helps decide:

| Value | Should it be independent state? | Reason |
|---|---|---|
| List of records from server | Yes, or in server-state cache | Independent input data |
| Search keyword typed by user | Yes | User interaction intent |
| Filtered list from records and keyword | No | Recomputed from two inputs |
| Subtotal from line items | No, if display-only | Computable from line items |
| Currently selected tab | Yes | Chosen directly by user |
| Label of selected tab | No | Derived from tab ID and config |
| Open menu state | Yes | Interaction state |
| Whether a button is enabled | No | Derived from validity conditions |
| In-flight request status | Yes, or in request state | Comes from async lifecycle |
| Color by theme and status | No | Derived from theme and status |

### 5.1. Three Questions Before Creating New State

1. Can this value be computed uniquely from existing state/props?
2. Is there an independent event that changes this value without changing its inputs?
3. If stored separately, must it be updated along every path that modifies those inputs?

If the answer to the first question is yes—and there is no special historical or performance reason—prefer deriving it. If the value expresses new user intent or an external system outcome, it may need its own state.

### 5.2. State Should Represent Independent Events or Facts

Consider a registration form:

- `email`: value typed by user.
- `password`: value typed by user.
- `showPassword`: intent to reveal password.
- `isSubmitting`: request submission progress.
- `serverError`: error returned by the server.

Values that can be derived:

- `emailIsValid`.
- `passwordIsLongEnough`.
- `formIsValid`.
- `submitButtonDisabled`.
- `passwordStrengthLabel`.

Storing `formIsValid` in state requires updating `formIsValid` every time `email` or `password` changes, creating an extra synchronization invariant to maintain.

## 6. Derived State in Declarative Components

In declarative UIs, components describe the interface from state and props. When inputs change, the framework recomputes or re-renders the necessary UI portions.

A component can be viewed as a function:

\[
UI = render(props, state)
\]

Derived properties are intermediate expressions within the render function. They do not need to be stored as state if computable from current inputs.

React-style example:

~~~tsx
function PasswordForm() {
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);

  const isLongEnough = password.length >= 12;
  const canSubmit = isLongEnough;

  return (
    <form>
      <input
        type={showPassword ? "text" : "password"}
        value={password}
        onChange={event => setPassword(event.target.value)}
      />

      <p>
        {isLongEnough
          ? "Password meets length requirement"
          : "Password requires at least 12 characters"}
      </p>

      <button disabled={!canSubmit}>
        Continue
      </button>
    </form>
  );
}
~~~

`isLongEnough` and `canSubmit` are computed during render. When `password` changes, the component re-renders and evaluates the expressions with the new value.

### 6.1. Avoid Syncing Derived State via Effects

A pattern that causes an extra render cycle:

~~~tsx
const [password, setPassword] = useState("");
const [isLongEnough, setIsLongEnough] = useState(false);

useEffect(() => {
  setIsLongEnough(password.length >= 12);
}, [password]);
~~~

Here, after `password` changes, the initial render still uses the old `isLongEnough`. The effect runs afterward, updates state, and triggers another render. The UI can briefly show two inconsistent values.

If no independent snapshot is needed, simply write:

~~~tsx
const isLongEnough = password.length >= 12;
~~~

Effects belong where synchronizing with external systems—registering listeners, calling APIs, updating document title, or interacting with widgets outside framework control. They are unnecessary for copying a value computable from current state.

### 6.2. Changing Props Should Not Automatically Copy into State

A component receiving a `user` prop may need to display `user.name`. Creating local state `name` and updating it whenever the prop changes creates two places storing the same information.

~~~tsx
function UserCard({ user }: Props) {
  const [name, setName] = useState(user.name);

  return <h2>{name}</h2>;
}
~~~

Initial state only reads the prop on the first mount. If `user` changes, `name` retains the old value. Using an effect to sync creates a brief window of divergence and adds reset logic.

If only displaying the current name:

~~~tsx
function UserCard({ user }: Props) {
  return <h2>{user.name}</h2>;
}
~~~

If the component needs to allow editing the name, clearly separate the user-edited draft from the authoritative parent/server value. The draft is independent interaction state; when the user saves or cancels, the application applies rules to commit or discard it.

### 6.3. When Is Copying a Prop into State Reasonable?

There are cases where a component needs an independent snapshot:

- Opening an edit form seeded with current data and letting the user edit before saving.
- Creating a draft whose edits do not immediately alter source data.
- Capturing initial configuration to diff against later edits.
- Creating an editing session with an independent lifecycle.

In those cases, define when the snapshot reinitializes: each time the dialog opens, when the entity ID changes, or when the user clicks Reset. Do not blindly sync every prop update into the draft, as doing so can overwrite active user edits.

## 7. Normalizing Data and Avoiding Storing the Same Fact Multiple Times

In applications where many components share data, state structure affects consistency.

For example, an order list might embed duplicate customer objects inside each order:

~~~ts
const orders = [
  {
    id: "O1",
    customer: { id: "C1", name: "Lan" },
    total: 120000
  },
  {
    id: "O2",
    customer: { id: "C1", name: "Lan" },
    total: 85000
  }
];
~~~

If the customer's name changes, every embedded copy must update. If one order retains the old name, the UI displays two different names for the same customer.

A normalized model stores customers once and orders hold only `customerId`:

~~~ts
const customersById = {
  C1: { id: "C1", name: "Lan" }
};

const orders = [
  { id: "O1", customerId: "C1", total: 120000 },
  { id: "O2", customerId: "C1", total: 85000 }
];
~~~

When rendering:

~~~ts
const customer = customersById[order.customerId];
~~~

Customer details come from one authoritative source. This organization is especially valuable when multiple lists, orders, or components reference the same entity.

### 7.1. State Normalized by ID

A common structure:

~~~ts
type State = {
  customersById: Record<string, Customer>;
  ordersById: Record<string, Order>;
  orderIds: string[];
};
~~~

Selectors can derive view models:

~~~ts
function selectOrdersWithCustomer(state: State) {
  return state.orderIds.map(id => {
    const order = state.ordersById[id];
    return {
      ...order,
      customer: state.customersById[order.customerId]
    };
  });
}
~~~

`ordersById` and `customersById` are source data. The order list enriched with customer info is a view model built for the screen.

### 7.2. Not Every Duplicate Piece of Data Is a Bug

Some copies are intentional:

- Snapshots of recipient name and shipping address at order placement time.
- Finalized sale price and tax locked onto an invoice.
- Product description captured when a report was issued.
- Read models maintained for fast queries.
- Cached data from external services.
- Historical records needing faithful reproduction of past state.

In these cases, the copy no longer represents present truth; it represents truth at a specific point in time or a projection maintained by contract. For example, a customer's current profile name may change, whereas the recipient name on an issued invoice must preserve the legal snapshot.

Name and document fields clearly: `currentCustomerName` differs from `customerNameAtOrderTime`. Both may be strings, yet they represent two distinct facts.

## 8. Selectors and Reusable Derived Computations

When multiple components need the same calculation, place the logic in a selector or pure function rather than duplicating formulas across files.

Example:

~~~ts
type AppState = {
  tasks: Task[];
  selectedTaskIds: string[];
};

function selectSelectedTasks(state: AppState): Task[] {
  const selected = new Set(state.selectedTaskIds);
  return state.tasks.filter(task => selected.has(task.id));
}

function selectSelectedCount(state: AppState): number {
  return state.selectedTaskIds.length;
}
~~~

Components can use selectors to show selected items and counts. When rules change, only one place needs updating.

### 8.1. Selectors Should Be Pure Functions When Possible

A pure selector:

- Takes state as input.
- Returns deterministic output from inputs.
- Does not mutate state.
- Does not call APIs or persist data.
- Does not depend on implicitly changing global variables.

Pure functions are easy to test, reuse, and reason about declaratively. If a selector needs current time or locale, pass them explicitly as inputs rather than reading implicitly from the environment.

### 8.2. Selectors Can Combine Multiple Sources

For example, overdue task count depends on the task list and today's date:

~~~ts
function selectOverdueTasks(
  tasks: Task[],
  today: Date
): Task[] {
  return tasks.filter(task =>
    task.status !== "DONE" &&
    task.dueDate < today
  );
}
~~~

Today's date is a necessary input. If the function calls `Date.now()` internally, results depend on execution time and become harder to test. Passing `today` makes the rule explicit and testable against a fixed date.

However, when midnight passes, the UI still needs an event or scheduled update to re-render. Derived values do not automatically trigger UI updates unless state or props change so the framework re-runs.

## 9. Memoization: Caching Results Without Creating New Sources of Truth

A derived computation can be expensive—such as filtering and sorting tens of thousands of records. In that case, memoization reuses results while inputs remain unchanged.

~~~tsx
const visibleTasks = useMemo(() => {
  return tasks
    .filter(task => matches(task, query))
    .toSorted(compareTasks);
}, [tasks, query]);
~~~

Memoization caches computed output to skip redundant work. It does not alter the definition of `visibleTasks`: the value remains determined solely by `tasks` and `query`.

### 9.1. Memoization vs. Business State

| Business state | Memoization |
|---|---|
| Represents an enduring fact or intent | Temporarily caches a computed result |
| Changes via actions or events | Refreshes when dependencies change |
| Input to business decisions | Performance optimization |
| Must not be lost arbitrarily if durability matters | Can be recomputed without changing semantics |

If a cache is cleared, the application must be able to recompute the exact result from source data. If clearing the cache loses unique information, you are treating a cache as a data source without a proper persistence contract.

### 9.2. Dependencies Must Be Complete

If a computation uses `tasks`, `query`, and `locale`, yet its dependency array lists only `tasks` and `query`, the result can retain a stale `locale`.

~~~tsx
const labels = useMemo(
  () => tasks.map(task => formatTask(task, locale)),
  [tasks, locale]
);
~~~

Every input affecting the result must be declared or tracked by the framework's reactivity system. Missing dependencies leave caches out of sync with current inputs.

### 9.3. Memoization Cannot Fix a Redundant State Model

If both `items` and `subtotal` are stored in state, wrapping `subtotal` calculations in memoization does not solve `subtotal` being a duplicate copy that can drift. Eliminate duplicate state first; optimize derived calculations only when performance evidence justifies it.

## 10. Derived Properties in Forms

Forms involve many interrelated rules: required fields, formatting, bounds, dirty status, submit eligibility, and errors.

Source state might be:

~~~ts
type FormState = {
  email: string;
  password: string;
  acceptedTerms: boolean;
};
~~~

Derived values:

~~~ts
const emailValid = isValidEmail(form.email);
const passwordValid = form.password.length >= 12;
const canSubmit =
  emailValid &&
  passwordValid &&
  form.acceptedTerms;
~~~

Storing `emailValid`, `passwordValid`, and `canSubmit` in state requires updating multiple fields on every edit. Derived expressions keep rules centralized and consistent.

### 10.1. Dirty State Can Be Derived from an Initial Snapshot

If a form has `initialValues` and current `values`:

~~~ts
const isDirty = !deepEqual(values, initialValues);
~~~

`isDirty` is a derived property. There is no need to scatter `setIsDirty` across every handler if comparison is inexpensive.

For large forms, you can track modified fields or use a form library with optimized tracking. Even then, keep the contract clear: what equality semantics define dirty—does it ignore whitespace or normalize casing?

### 10.2. Validation Can Separate Errors from Untouched State

A field can have:

- Current value.
- `touched` state from user interaction.
- Validation error derived from the value.
- Server error returned after submission.

Not all errors share the same origin. Format errors can be computed locally; duplicate-email errors may require server checks; server errors may persist until the user edits the field or resubmits.

Example:

~~~ts
const localError = validateEmail(email);
const visibleError = touched ? localError : null;
~~~

`visibleError` is derived from `localError` and `touched`. `serverError` can live as independent state since it arrives from an external request.

## 11. Asynchronous State Is Not Always a Synchronous Property

Some values look like derived results yet require calling an external service or waiting for data.

For instance, "is this username available?" cannot always be computed from local state. It requires querying the server. An appropriate state might be:

~~~ts
type AvailabilityState =
  | { status: "idle" }
  | { status: "checking" }
  | { status: "available" }
  | { status: "taken" }
  | { status: "error"; message: string };
~~~

From the current email or username, the UI can derive whether a check should start. However, the `available`/`taken` result is asynchronous server data, not a pure calculation.

### 11.1. Separate Request Trigger Conditions from Request Results

You can derive:

~~~ts
const shouldCheck =
  username.length >= 3 &&
  isValidUsername(username);
~~~

Yet the request and result must manage:

- Checking in progress.
- Result received.
- Network error.
- Which username the result belongs to.
- Whether an older request is still valid.

If a user types `alice`, request A starts; then typing `alice2` starts request B. If A resolves after B, A's result must not overwrite the state for the newer username. Cancel older requests or verify request IDs/input values before applying results.

### 11.2. Do Not Copy Server Data If a Cache Already Owns It

If a server-state or data-fetching library already manages query results, components should not copy that data into separate local state unless intentionally creating an editable draft.

Two independent caches for the same query can diverge in refresh timing, loading state, or errors. Define which cache is authoritative, stale lifetimes, and invalidation rules.

### 11.3. Derived UI from Request State

Some properties can still be derived from request state:

~~~ts
const isBusy =
  request.status === "loading" ||
  request.status === "saving";

const canContinue =
  formIsValid &&
  request.status !== "loading" &&
  request.status !== "saving";
~~~

There is no need to store `isBusy` and `canContinue` separately if they depend purely on `request.status` and `formIsValid`.

## 12. Derived Data Depending on Time and Environment

Some properties depend not only on state, but also on time, locale, theme, permissions, or viewport size.

Examples:

- "5 minutes remaining" depends on a deadline and current time.
- Formatted prices depend on locale and currency.
- Whether an edit button appears depends on permissions.
- Switching to a two-column layout depends on viewport width.
- Date labels depend on timezone.

These inputs should be treated as explicit dependencies.

### 12.1. Current Time Needs an Update Source

If you write:

~~~ts
const remaining = deadline - Date.now();
~~~

then `remaining` recalculates only when the component renders. One second passing on the system clock does not automatically trigger a render. If a countdown is needed, a timer or clock subscription must periodically update time state; `remaining` remains a derived property from `deadline` and clock state.

### 12.2. Locale and Theme Should Pass via Context or Explicit Inputs

Many frameworks provide context for theme, locale, or permissions. When these values change, dependent components must be notified to re-render.

If a derivation function directly reads an untracked global locale or theme, the UI can retain stale output. Explicit dependency tracking ensures the system reacts accurately to environmental changes.

### 12.3. UI Permissions Do Not Replace Server Authorization

The UI can derive `canEdit` from roles and resource policies to hide or disable buttons. Yet the server must still enforce authorization upon receiving commands. Client-side permission state can be stale, tampered with, or untrusted.

Derived properties help the UI reflect intended permissions; they are not a security boundary.

## 13. When Should a Computed Value Be Stored?

The principle of avoiding duplicate state does not forbid storing computed results absolutely. In several scenarios, storing them is the right design.

### 13.1. Historical Snapshots

When creating an order, the system can persist prices, tax rates, product names, and addresses at confirmation time. Those values might once have been derived from current catalog data, but once confirmed they become historical snapshots that must remain immutable.

Joining dynamically against the current product table to render an old invoice would alter historical amounts whenever catalog names or prices change.

### 13.2. Materialized Views or Read Models

An aggregate report spanning millions of records can be too costly to recompute on every screen open. The system can store a pre-aggregated materialized view or read model.

In that case, define:

- The authoritative source data.
- How the projection is updated.
- Acceptable staleness latency.
- How drift is detected and repaired.
- How the projection is rebuilt from source.
- Whether the UI displays when data was last updated.

An aggregated projection is a read copy, not an independent source of truth.

### 13.3. Performance Caches

Caches avoid repeated computation or service calls. However, caches require TTL, invalidation policies, keys, and stale-handling rules. If a value cannot be reconstructed from source data, examine whether the cache is accidentally holding unique authoritative data.

### 13.4. Decisions Tied to Point-in-Time Criteria

For example, a credit score used to approve a loan may need to be stored alongside the data snapshot and model version that produced it. When the model evolves, historical applications should not be silently recalculated to replace old decisions without a formal process.

When persisting derived values for snapshots, auditing, or reproducibility, store timestamps, sources, formula versions, and validity scopes alongside them.

### 13.5. Decision Table

| Scenario | Store result? | Management approach |
|---|---|---|
| Live cart subtotal for display | Usually no | Compute from lines |
| Filtered list inside a component | Usually no | Derive from source and filter |
| Selected item count | Usually no | Compute from ID set |
| API response list cache | Possibly | TTL, invalidation, query key |
| Massive revenue report total | Possibly | Materialized view/read model |
| Finalized prices on an invoice | Yes | Historical snapshot |
| Approval result per model version | Yes | Store evidence, timestamp, and version |
| Label color by status/theme | No | Derive from status and theme |

## 14. Common Mistakes When Designing Derived State

- **Storing both source and computed results:** `subtotal`, `itemCount`, or `canSubmit` can drift when an update path misses syncing.
- **Using effects to mirror state:** introduces an extra render cycle and a window of inconsistent data.
- **Copying props into state without a snapshot lifecycle:** components hold stale values when props change.
- **Storing both an object and its ID for the same selection:** `selectedObject` can become out of sync with `selectedId` after data reloads.
- **Computing the same rule across multiple components:** formulas diverge and produce inconsistent results.
- **Memoizing with missing dependencies:** caches retain results from stale inputs.
- **Treating caches as sources of truth:** no way to rebuild or reconcile when caches clear or go stale.
- **Confusing historical snapshots with live data:** old invoices mutate when product catalogs change.
- **Treating client calculations as authoritative:** prices, permissions, or inventory must be verified server-side.
- **Deriving from time without updating a clock:** countdowns freeze even as time passes.
- **Using derived UI as security:** hiding buttons does not stop unauthorized requests.
- **Lacking a policy for missing data:** derived properties misbehave when inputs are null or still loading.

## 15. Process for Designing State and Derived Properties

1. **List source data.** Identify inputs arriving from users, servers, routes, contexts, or external systems.
2. **Assign ownership.** For each fact, specify the authoritative source and how it updates.
3. **List properties to display.** Write formulas or conditions derived from sources.
4. **Separate independent interaction state.** Store selections, drafts, menus, tabs, or progress not derivable from other sources.
5. **Eliminate duplicate state.** Do not store recomputable results without a snapshot or performance justification.
6. **Create pure selectors/functions.** Centralize rules for reuse and testing.
7. **Add memoization when justified by evidence.** Keep dependencies complete and ensure caches can recompute.
8. **Manage asynchronous data.** Separate request trigger conditions from results, loading, errors, and stale responses.
9. **Define snapshots and caches.** Document timestamps, versions, sources, and invalidation policies.
10. **Test dependency relationships.** Vary each input and verify all derived properties update accurately.
11. **Enforce server-side checks.** Never rely on client calculations or UI permissions for critical business and security rules.

## 16. Testing Derived Properties

A derivation function can typically be tested independently of components:

~~~ts
describe("calculateSubtotal", () => {
  it("sums price multiplied by quantity", () => {
    const lines = [
      { productId: "A", unitPrice: 100, quantity: 2 },
      { productId: "B", unitPrice: 50, quantity: 3 }
    ];

    expect(calculateSubtotal(lines)).toBe(350);
  });

  it("returns zero for an empty cart", () => {
    expect(calculateSubtotal([])).toBe(0);
  });
});
~~~

Beyond concrete examples, test general properties:

- Adding a line with quantity 0 does not increase `subtotal`.
- Increasing a line's quantity by 1 increases `subtotal` by exactly `unitPrice`.
- Reordering `lines` does not alter `subtotal` when summation is order-independent.
- Filtering does not mutate the source list.
- Removing an ID from `selectedIds` decreases `selectedCount` by one if that ID was present.
- Changing locale alters formatting only, not underlying monetary values.
- Changing theme does not alter business `status`.

### 16.1. Testing Components Against Inputs

For declarative components, test that given props/state inputs produce the expected UI output. Do not assert only internal variables; assert what users observe:

- `subtotal` displays accurately.
- The button is disabled when the cart is empty.
- Error messages appear only after the field is touched or submitted per policy.
- Filtered lists update when `query` changes.
- Loading states and results are not overwritten by stale requests.
- Theme or locale changes update presentation accordingly.

### 16.2. Testing Consistency Invariants

Assertions can be written in tests or development checks:

~~~ts
expect(itemCount).toBe(
  lines.reduce((sum, line) => sum + line.quantity, 0)
);
~~~

If an application still stores `itemCount` as a cache or projection, this assertion detects drift. If storage is unnecessary, computing `itemCount` directly eliminates the chance of mismatch altogether.

## 17. Connections to SQL, Java Streams, and Other Declarative Models

The derivation principle extends well beyond user interfaces.

### 17.1. SQL: Computing Derived Columns in Queries

~~~sql
SELECT
    order_id,
    quantity,
    unit_price,
    quantity * unit_price AS line_total
FROM order_lines;
~~~

`line_total` is computed from `quantity` and `unit_price`. For query consumption alone, storing a redundant `line_total` column is unnecessary. The database can compute it at query time or use a generated column where appropriate.

If storing finalized invoice totals, that represents an intentional historical snapshot preserved by policy.

### 17.2. Java Streams: Pipelines Producing Views from Sources

~~~java
List<String> activeNames = users.stream()
    .filter(User::isActive)
    .map(User::name)
    .sorted()
    .toList();
~~~

`activeNames` is derived from `users`. If `users` changes, the pipeline must be re-evaluated for fresh results. Storing `activeNames` elsewhere without an invalidation mechanism creates a stale copy.

### 17.3. Logic and Constraints: Conclusions Inferred from Facts

A relation can be inferred from facts and rules. Storing both input facts and inferable conclusions without dependency management leaves stale conclusions behind when facts change.

A logic engine can recompute or maintain materialized relations; in either case, sources and invalidation rules must be explicit.

### 17.4. Desired State: Observed Status vs. Derived Readiness

A controller can store observed conditions reported by external components. The UI can derive an overall readiness flag:

~~~ts
const isReady =
  conditions.some(c => c.type === "Ready" && c.status === "True");
~~~

If `isReady` simply aggregates current conditions, compute it during render. If the system must record a transition or the exact timestamp when `Ready` was first reached for auditing, that is intentional historical data requiring dedicated management.

## 18. Key Takeaways

A derived property is the output of a function over source data. In declarative UIs, keeping minimal state and computing values like subtotals, counts, filtered lists, button states, or presentation labels from current state/props prevents multiple copies of the same truth.

Every fact needs a clear authoritative source. Selectors and pure functions centralize rules; memoization only optimizes computation; snapshots, caches, and read models require explicit contracts for source, timing, and invalidation. Asynchronous data, time, and external environment state must be managed as explicit dependencies or state, never assumed to update automatically.

**Store what must be remembered; compute what can be derived.** Whenever a computed result is persisted for history, auditing, or performance, state clearly whether it is a snapshot or a derived copy, who owns it, and how drift from its source is detected.
