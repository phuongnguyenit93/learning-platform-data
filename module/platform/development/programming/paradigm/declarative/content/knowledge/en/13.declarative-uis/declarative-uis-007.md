# User Events and State Update Boundaries

## Objectives

After this lesson, you will be able to:

- Explain the role of user events in declarative UIs.
- Distinguish between events, actions, state transitions, and side effects.
- Describe unidirectional data flow from events to state and then to rendered UI.
- Identify where state is owned and where state updates are permitted.
- Design event handlers that translate user intent into meaningful actions.
- Use reducers or pure state transition functions to guarantee consistent transitions.
- Establish clear boundaries between state updates and side effects such as API calls, data persistence, or navigation.
- Handle asynchronous updates, out-of-order responses, repeated clicks, and error states.
- Test behavior from events through state to the rendered interface.

## 1. Declarative UIs Start from State

In declarative UIs, developers describe what the interface should display based on current state. The framework or UI runtime takes responsibility for updating the UI tree when state changes.

For example, a search screen may have these states:

- No keyword entered yet.
- Typing a keyword.
- Loading results.
- Results available.
- No results found.
- Error encountered.

Instead of imperatively showing, hiding, and updating individual elements step by step, we describe the UI for each state:

~~~tsx
function SearchPanel({ state }: { state: SearchState }) {
  if (state.status === "loading") {
    return <Spinner />;
  }

  if (state.status === "error") {
    return <ErrorMessage message={state.error} />;
  }

  if (state.status === "success" && state.results.length === 0) {
    return <EmptyState />;
  }

  return <ResultList items={state.results} />;
}
~~~

This code simply describes the content corresponding to `state`. When `state` changes, the framework computes the new UI and updates the required parts.

However, the UI does not automatically know what the user just did. Users type, click, select, drag, submit forms, or use the keyboard. Those interactions enter the application through **events**.

Therefore, a declarative UI still needs a clear boundary that receives events and translates them into controlled state changes.

## 2. User Events Are Inputs to the UI System

An event is information indicating that an interaction or condition has occurred.

Examples:

- The user clicks the Save button.
- The user changes an input field's value.
- The user submits a form.
- The user selects an item in a list.
- The user presses Escape to close a dialog.
- The browser fires an event when an element gains or loses focus.

Events typically carry contextual data: the originating element, new value, pressed key, cursor position, or mouse state.

Example in React:

~~~tsx
function NameField() {
  const [name, setName] = useState("");

  return (
    <input
      value={name}
      onChange={(event) => setName(event.currentTarget.value)}
    />
  );
}
~~~

The user types a character, the browser dispatches a change/input event according to platform mechanics, and the callback reads the new value and requests a state update. When state changes, the input re-renders with the updated value.

The callback is the point of contact between external events and the application's internal state model.

### 2.1. Events Are Not State

An event describes something that just happened. State describes the current situation the application needs to remember.

| Event | State that may change |
|---|---|
| User types name | `name` |
| User opens dialog | `dialogOpen` |
| User submits form | `status = submitting` |
| API returns success | `status = success`, `savedRecord` |
| User selects tab | `activeTab` |

Events exist for a single handling moment. State persists across renders and determines the UI.

Do not store raw event objects directly in state as a substitute for domain data. Extract the needed fields from the event, normalize them, and pass them into an action.

### 2.2. Events Are Not Commands

Events usually describe what already happened: `SubmitButtonClicked`, `TextChanged`, `DialogClosed`.

Commands describe requests for the application to do something: `SaveProfile`, `LoadOrders`, `DeleteItem`.

In some architectures, events and commands share similar data shapes or naming. Distinguishing their meaning prevents confusion:

- Event: input signal from the user or system.
- Action: internal message describing a change or intent to handle.
- Command: request to execute an operation.
- Effect: operation interacting with the outside world such as calling an API or writing data.

Not every application needs four separate layers. In small components, event handlers can update state directly. As workflows grow complex, separating these concepts makes testing and coordination easier.

## 3. State Update Boundaries

A declarative UI flow typically looks like this:

~~~text
User interaction
      |
      v
Browser / platform event
      |
      v
Event handler
      |
      v
Action / state transition
      |
      v
New application state
      |
      v
Declarative render
      |
      v
Updated UI
~~~

When communicating with external systems, the flow adds effects:

~~~text
User event
    |
    v
Dispatch action
    |
    v
Update state to pending
    |
    v
Run effect (API / storage / navigation)
    |
    v
Dispatch success or failure action
    |
    v
Update state
    |
    v
Render result
~~~

The critical boundary is this: **events enter the application through handlers; state changes only through designated update mechanisms; and the UI is derived from that state**.

Thus, a user action never needs to hunt down and mutate multiple UI elements directly. It simply delivers data or intent so the state model transitions to its next state.

## 4. Unidirectional Data Flow

Unidirectional data flow is an organization in which data moves along a single, easy-to-follow direction:

1. State is passed down to components for rendering.
2. Components emit events when users interact.
3. Handlers translate events into actions.
4. Actions update state through a managed function or mechanism.
5. New state flows back down for re-rendering.

Example:

~~~tsx
type CounterProps = {
  count: number;
  onIncrement: () => void;
};

function Counter({ count, onIncrement }: CounterProps) {
  return (
    <section>
      <p>Current value: {count}</p>
      <button onClick={onIncrement}>Increment</button>
    </section>
  );
}

function CounterPage() {
  const [count, setCount] = useState(0);

  return (
    <Counter
      count={count}
      onIncrement={() => setCount(current => current + 1)}
    />
  );
}
~~~

`Counter` receives data and a callback from its parent component. It does not maintain its own copy of `count`. When the user clicks the button, the callback updates state in the owner. The new value flows down and the UI re-renders.

### 4.1. Why Unidirectional Flow Helps

- Easy to locate where state is owned.
- Easy to identify which event triggered a change.
- Easy to test each transition independently.
- Prevents multiple components from writing to the same data without conventions.
- Easy to observe and reproduce bugs from action logs.

Unidirectional flow does not mean all state must sit in one root component. State can belong to a component, feature, store, or client-side data cache. What matters is that each slice of state has a clear owner and update path.

## 5. Choosing Where State Lives

Not all data belongs in a global store. Keep state in the smallest scope sufficient for all consumers.

### 5.1. Component-Local State

Use for data relevant to only one UI piece:

- Whether a dialog is open or closed.
- Current text inside a search input.
- Which item is hovered.
- Active tab inside a widget.

Example:

~~~tsx
function HelpDialog() {
  const [open, setOpen] = useState(false);

  return (
    <>
      <button onClick={() => setOpen(true)}>Help</button>
      {open && <Dialog onClose={() => setOpen(false)} />}
    </>
  );
}
~~~

### 5.2. State Shared Across a UI Region

If multiple components need the same data, lift state to their common parent or use a feature-scoped context/store.

For example, filters on a list page may be shared by the filter bar, result count, and data table. If each component holds an independent copy, those regions can show conflicting values.

### 5.3. Server State

Data fetched from APIs has its own lifecycle:

- Can become stale.
- Can be cached.
- Can be refetched.
- Can fail or expire.
- Can be modified by other users.

Server state should usually be managed by an appropriate query/cache layer rather than arbitrarily copied into multiple local states. When temporary editing is needed, separate the draft, server copy, and synchronization timing clearly.

### 5.4. Derived State

Some values can be computed from existing state:

~~~tsx
const canSubmit =
  form.name.trim().length > 0 &&
  form.email.includes("@") &&
  status !== "submitting";
~~~

`canSubmit` is derived state. Unless there is a concrete reason to store it separately, compute it from source data. Storing `name`, `email`, and `canSubmit` together risks inconsistent states if an update misses one field.

## 6. Actions and State Transitions

An action describes what just happened or what the application needs to process.

Example:

~~~ts
type Action =
  | { type: "nameChanged"; value: string }
  | { type: "emailChanged"; value: string }
  | { type: "submitRequested" }
  | { type: "submitSucceeded"; profileId: string }
  | { type: "submitFailed"; message: string };
~~~

A state transition function (*reducer*) takes the current state and an action, then returns the new state:

~~~ts
type FormState = {
  name: string;
  email: string;
  status: "editing" | "submitting" | "success" | "error";
  error?: string;
  profileId?: string;
};

function reducer(state: FormState, action: Action): FormState {
  switch (action.type) {
    case "nameChanged":
      return { ...state, name: action.value, error: undefined };

    case "emailChanged":
      return { ...state, email: action.value, error: undefined };

    case "submitRequested":
      return { ...state, status: "submitting", error: undefined };

    case "submitSucceeded":
      return {
        ...state,
        status: "success",
        profileId: action.profileId
      };

    case "submitFailed":
      return {
        ...state,
        status: "error",
        error: action.message
      };
  }
}
~~~

Reducers should be pure functions:

- Same state and action produce the same new state.
- No API calls.
- No local storage writes.
- No reading current time or random numbers.
- No mutating old state directly.
- No DOM manipulation.

Because of this, reducers can be unit-tested in isolation without a browser or network.

### 6.1. State Invariants

A good state model defines which states are valid.

For example, a form can have these states:

~~~text
editing
   |
   v
submitting
   | \
   |  \----> error
   |
   +-------> success
~~~

Several invariants:

- When `status` is `submitting`, the submit button is disabled.
- When `status` is `success`, `profileId` must have a value.
- When `status` is `error`, an error message must be displayed.
- Two concurrent submissions are disallowed if business rules accept only one request at a time.

Representing state with multiple independent Booleans such as `isLoading`, `isSuccess`, and `hasError` allows nonsensical combinations where all three are true. A discriminated `status` union or state machine makes the valid state space explicit.

## 7. Event Handlers Should Translate Intent, Not Control the Whole UI

An event handler is the boundary receiving interactions. It should perform what is needed to convert event data into meaningful intent:

- Extract data from the event.
- Perform basic normalization or input validation.
- Dispatch an action or invoke a state-update function.
- Trigger an effect if external interaction is required.

Example:

~~~tsx
function SearchBox() {
  const [query, setQuery] = useState("");

  function handleChange(event: React.ChangeEvent<HTMLInputElement>) {
    setQuery(event.currentTarget.value);
  }

  return (
    <input
      value={query}
      onChange={handleChange}
      aria-label="Search keyword"
    />
  );
}
~~~

The handler does not manually edit another element's text or construct a spinner via DOM operations. A spinner should appear because state transitioned to `loading`.

### 7.1. Avoid Manual DOM Updates in Declarative UIs

Avoid doing this as a primary mechanism inside framework-managed components:

~~~ts
document.querySelector("#message")!.textContent = "Saved";
~~~

If the framework also renders that element, manual DOM edits can be overwritten on the next render or leave the DOM out of sync with the framework's virtual tree.

Update state instead:

~~~tsx
setStatus("saved");
~~~

and let rendering decide:

~~~tsx
{status === "saved" && <p>Saved</p>}
~~~

Direct DOM manipulation still has valid uses, such as integrating graphics libraries or browser APIs outside framework management. When used, maintain a strict boundary and explicit element lifecycle management.

## 8. Boundary Between State Updates and Side Effects

Render describes the UI from state. A render pass can be invoked multiple times, so operations with side effects must not run inside render.

Side effects include:

- Calling HTTP APIs.
- Writing to databases or local storage.
- Sending analytics.
- Navigating.
- Setting timers.
- Registering event listeners outside component lifecycle.
- Calling payment services or external systems.

Example to avoid:

~~~tsx
function Profile({ profileId }: Props) {
  const profile = fetch("/api/profiles/" + profileId);
  return <ProfileView profile={profile} />;
}
~~~

If `fetch` runs during render, every render can fire a new request. Rendering is no longer pure and can trigger duplicate requests.

A cleaner organization lets an effect layer handle data loading and update state with the outcome.

### 8.1. Separating Request, Effect, and Outcome

Form submission flow:

~~~text
Submit event
     |
     v
submitRequested action
     |
     v
State: submitting
     |
     v
Save effect calls API
     |
     +---- success ----> submitSucceeded
     |
     +---- failure ----> submitFailed
                              |
                              v
                         Render error
~~~

The handler captures submission intent. The reducer updates state. The effect calls the API. The API result returns as another action.

This separation makes pending and error states explicit in the UI while allowing state logic to be tested without real API calls.

### 8.2. Effects Are Not a Second State Store

Effects can read state or receive action payloads to execute external work. However, outcomes should return to state through an explicit update path.

Do not let a mutable variable outside components become a second source of UI data lacking synchronization.

### 8.3. When Do Effects Execute?

Depending on the framework and architecture:

- Event handlers can call services directly and update state.
- Middleware can listen for actions and run effects.
- Effect hooks can run when dependencies change.
- Frameworks may provide dedicated actions or server functions.

Whichever pattern you choose, define triggers clearly to avoid unintended re-executions. An effect depending on state it modifies must be guarded against infinite update loops.

## 9. Complete Example: Form Submission with Unidirectional Flow

The following example uses React/TypeScript syntax for illustration. It is not a mandatory API across all UI frameworks.

~~~tsx
type FormState = {
  name: string;
  status: "editing" | "submitting" | "success" | "error";
  error?: string;
};

type FormAction =
  | { type: "nameChanged"; value: string }
  | { type: "submitStarted" }
  | { type: "submitSucceeded" }
  | { type: "submitFailed"; message: string };

const initialState: FormState = {
  name: "",
  status: "editing"
};

function formReducer(
  state: FormState,
  action: FormAction
): FormState {
  switch (action.type) {
    case "nameChanged":
      return {
        ...state,
        name: action.value,
        status: "editing",
        error: undefined
      };

    case "submitStarted":
      return {
        ...state,
        status: "submitting",
        error: undefined
      };

    case "submitSucceeded":
      return { ...state, status: "success" };

    case "submitFailed":
      return {
        ...state,
        status: "error",
        error: action.message
      };
  }
}

function ProfileForm() {
  const [state, dispatch] = useReducer(formReducer, initialState);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();

    const name = state.name.trim();
    if (!name || state.status === "submitting") return;

    dispatch({ type: "submitStarted" });

    try {
      await saveProfile({ name });
      dispatch({ type: "submitSucceeded" });
    } catch {
      dispatch({
        type: "submitFailed",
        message: "Unable to save profile. Please try again."
      });
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <label>
        Name
        <input
          value={state.name}
          onChange={event =>
            dispatch({
              type: "nameChanged",
              value: event.currentTarget.value
            })
          }
        />
      </label>

      <button
        type="submit"
        disabled={!state.name.trim() || state.status === "submitting"}
      >
        {state.status === "submitting" ? "Saving..." : "Save"}
      </button>

      {state.status === "success" && <p>Profile saved.</p>}
      {state.status === "error" && <p role="alert">{state.error}</p>}
    </form>
  );
}
~~~

In this example:

1. The input displays `state.name` and dispatches an action when its value changes.
2. The form receives the submit event and prevents the browser's default form submission.
3. The handler checks input validity and submission status.
4. State transitions to `submitting`, disabling the button and updating its label.
5. The API is called.
6. Success or failure returns as another action.
7. Rendering displays the final state.

In production applications, API calls can be extracted into services or middleware. This example highlights the boundaries so events, state transitions, and side effects are easy to see.

## 10. Asynchronous State Updates and Stale Data

UI runtimes usually do not mutate state immediately at the line calling a setter. Frameworks may batch multiple updates into one render (*batching*), and each render holds its own state snapshot.

Example:

~~~tsx
function Counter() {
  const [count, setCount] = useState(0);

  function handleClick() {
    setCount(count + 1);
    setCount(count + 1);
  }

  return <button onClick={handleClick}>{count}</button>;
}
~~~

Both expressions read the same `count` value from the current snapshot. The result may increment by only one.

To apply two increments sequentially based on the latest value:

~~~tsx
setCount(current => current + 1);
setCount(current => current + 1);
~~~

Each updater then receives the result of the previous updater according to framework rules.

This demonstrates viewing state as data managed across renders rather than an ordinary variable that can be re-read immediately after assignment.

### 10.1. Avoiding Stale Closures

An async callback can capture state from an older render:

~~~tsx
async function handleRefresh() {
  await waitForNetwork();
  setCount(count + 1);
}
~~~

If `count` changed while waiting, the callback uses the stale value. When an update depends solely on the current value, use a functional update:

~~~tsx
setCount(current => current + 1);
~~~

When multiple related fields must remain consistent, a reducer or action dispatch is often more suitable.

## 11. Out-of-Order Asynchronous Responses

A common scenario:

1. User searches for "cat".
2. Request A is sent.
3. User quickly changes input to "car".
4. Request B is sent.
5. B finishes before A.
6. A finishes later and overwrites the newer result.

If the application blindly updates `results` whenever any request finishes, the UI can display results that no longer match the current keyword.

### 11.1. Attaching Request Identity

Assign an ID to each request and accept results only for the active request:

~~~ts
type SearchState = {
  query: string;
  activeRequestId: number | null;
  results: Result[];
  status: "idle" | "loading" | "success" | "error";
  error?: string;
};

type SearchAction =
  | { type: "searchStarted"; requestId: number; query: string }
  | { type: "searchSucceeded"; requestId: number; results: Result[] }
  | { type: "searchFailed"; requestId: number; message: string };

function searchReducer(
  state: SearchState,
  action: SearchAction
): SearchState {
  switch (action.type) {
    case "searchStarted":
      return {
        ...state,
        query: action.query,
        activeRequestId: action.requestId,
        status: "loading",
        error: undefined
      };

    case "searchSucceeded":
      if (action.requestId !== state.activeRequestId) return state;
      return {
        ...state,
        results: action.results,
        status: "success",
        error: undefined
      };

    case "searchFailed":
      if (action.requestId !== state.activeRequestId) return state;
      return {
        ...state,
        status: "error",
        error: action.message
      };
  }
}
~~~

Results apply only if the request ID matches the currently active request. Stale results are ignored.

### 11.2. Canceling Requests

Many APIs support `AbortController` or cancellation mechanisms. When the user starts a new search, the application can abort the previous request to save resources.

Cancellation does not always stop server-side side effects. The server may have already received and processed the request before client abort took effect. Therefore, write operations still require idempotency and server-side consistency guarantees.

## 12. Repeated Clicks, Double Submissions, and Idempotency

Users may click a button multiple times due to:

- Slow networks.
- Lack of visual feedback.
- The button not being disabled.
- Hardware firing duplicate events.
- Application retries after timeouts.

For read operations, repeated calls mainly waste resources. For creating orders, processing payments, or sending emails, repeated calls can trigger duplicate side effects.

### 12.1. Preventing Duplicates in the UI

Transition state to `submitting` and disable the button:

~~~tsx
<button disabled={status === "submitting"}>
  Submit request
</button>
~~~

This improves UX and reduces duplicate triggers from the UI, though it is not a sufficient guarantee on its own.

### 12.2. Idempotency at the Business Layer

For critical commands, the server should support an idempotency key or request identifier to recognize retries of the same operation.

Example:

~~~text
POST /orders
Idempotency-Key: request-7f2...

Body:
  cartId: cart-123
~~~

If the client resends the same key, the server can return the recorded outcome instead of creating a duplicate order, per the API contract.

Never assume an event handler executes only once. Design side effects to tolerate retries and duplicate submissions.

## 13. Event Propagation and Component Boundaries

In the DOM, many events propagate upward from child elements to parent elements through bubbling.

Example:

~~~tsx
<div onClick={() => openRow()}>
  <button onClick={() => deleteRow()}>
    Delete
  </button>
</div>
~~~

When clicking the Delete button, the event may bubble up to the `div` and also invoke `openRow`. If both behaviors must not trigger together, handle propagation deliberately:

~~~tsx
<button
  onClick={(event) => {
    event.stopPropagation();
    deleteRow();
  }}
>
  Delete
</button>
~~~

Distinguish these concepts:

- `target`: the element that originated the event.
- `currentTarget`: the element currently running the handler.
- `stopPropagation()`: prevents the event from continuing to propagate.
- `preventDefault()`: prevents the browser's default action when appropriate.

Avoid calling `stopPropagation` indiscriminately, as it can break parent components or assistive utilities. Design clear interactive regions so users and assistive technologies understand expected behavior.

## 14. Forms and Keyboard Events

HTML forms have default submit behavior—typically sending data and navigating or reloading the page per form attributes. In SPAs, handlers usually call `preventDefault` so the application controls submission.

~~~tsx
<form onSubmit={handleSubmit}>
  <input name="email" type="email" required />
  <button type="submit">Sign up</button>
</form>
~~~

Use the form's `submit` event rather than handling only clicks on the button. This supports users pressing Enter and other browser submission triggers.

### 14.1. Accessibility Is Part of the Event Model

Every interaction needs keyboard operability and proper information for assistive technologies:

- Use real `<button>` elements for actions instead of turning `div`s into buttons unnecessarily.
- Associate `<label>` elements with inputs.
- Manage focus properly when opening or closing dialogs.
- Provide error messages readable by screen readers.
- Do not rely on color alone to convey status.
- Ensure Enter, Space, Escape, and navigation keys behave predictably.

A good declarative UI describes both visual state and element interactivity.

## 15. State Transitions and State Machines

For simple flows, a few states and actions suffice. For multi-step workflows, a state machine constrains transitions to valid paths.

Checkout workflow example:

~~~text
cart
  |
  v
checking
  | \
  |  \----> rejected
  |
  v
paymentPending
  | \
  |  \----> paymentFailed
  |
  v
confirmed
~~~

States and transitions can be tabulated:

| Current state | Event / action | Next state |
|---|---|---|
| `cart` | `checkoutRequested` | `checking` |
| `checking` | `validationPassed` | `paymentPending` |
| `checking` | `validationFailed` | `rejected` |
| `paymentPending` | `paymentSucceeded` | `confirmed` |
| `paymentPending` | `paymentFailed` | `paymentFailed` |

A reducer can reject invalid actions:

~~~ts
case "paymentSucceeded":
  if (state.status !== "paymentPending") return state;
  return { ...state, status: "confirmed" };
~~~

This prevents a late callback or out-of-order event from unexpectedly moving state from `rejected` to `confirmed`.

State machines are useful when:

- There are many states and transitions.
- Certain events are valid only in specific states.
- There are asynchronous waiting steps.
- Transition history needs auditing.
- Every valid path needs thorough testing.

Do not force a complex state machine onto a simple Boolean. Match the model to actual business complexity.

## 16. Testing from Events to UI

A declarative UI test should verify the full behavioral chain:

~~~text
Given initial state
When user triggers an event
Then expected action / transition occurs
And rendered UI reflects the new state
~~~

### 16.1. Unit Tests for Reducers

Test state transitions in isolation:

~~~ts
const next = formReducer(initialState, {
  type: "nameChanged",
  value: "Lan"
});

expect(next.name).toBe("Lan");
expect(next.status).toBe("editing");
~~~

Unit tests suit verifying invariants, invalid actions, failed transitions, and boundary states.

### 16.2. Component Interaction Tests

Simulate typing and submitting:

- The input shows the updated value.
- The button disables while submitting.
- A loading indicator appears.
- Success results display accurately.
- Errors show clear messages.
- No second request fires on repeated triggers while pending if disallowed by policy.

Prefer interacting via roles, labels, and user behavior instead of reaching into component implementation details.

### 16.3. Testing Effects Separately

Mock services or use an API test server to verify:

- The right payload is sent.
- Success triggers the success action.
- Failure triggers the failure action.
- Stale requests do not overwrite newer results.
- Cancellation is handled properly.
- Retries do not cause duplicate side effects per contract.

### 16.4. Testing Invariants and Invalid States

Inject out-of-order actions:

- Success arriving when no request is active.
- Response from an older request arriving after a newer request.
- User closing a dialog while a request is pending.
- Submit invoked twice.
- Component unmounting before a response returns.

Define explicitly whether the application should ignore, cancel, cache results, or show a specific state. Never let async callbacks mutate state for an ended workflow without an explicit policy.

## 17. Common Misconceptions

**"Declarative UIs don't need event handlers."** False. Event handlers are the boundary bringing external interactions into the state model.

**"Events are state."** False. An event describes what just happened; state describes the current situation to remember.

**"Just calling a setter handles all side effects."** False. Updating state and calling APIs, writing storage, or navigating are two distinct kinds of work.

**"Render runs only once."** False. Frameworks can re-render repeatedly; render must avoid side effects and be safe to re-run.

**"You can mutate state objects directly."** Avoid this. Mutating state can prevent frameworks from detecting changes or unexpectedly alter older references.

**"Hiding or disabling a button prevents duplicate submissions."** Insufficient. The server still needs idempotency and business validation to protect critical operations.

**"The last response to arrive is always the newest result."** False. Completion order can differ from dispatch order; request identity or cancellation is needed.

**"All state should live in a global store."** False. State belongs in the smallest scope sufficient for sharing needs.

**"Stopping bubbling solves all event conflicts."** False. Design clear interactive areas and component behaviors.

**"Testing reducers is enough."** Insufficient. You must also verify real events, effects, async responses, and rendered UI output.

## 18. Process for Designing Event and State Boundaries

When building a UI interaction, follow these steps:

1. **Identify events:** what can the user or platform trigger?
2. **Identify data to extract:** new values, selected IDs, keys, or context.
3. **Name actions meaningfully:** describe what occurred or the business request.
4. **Assign state ownership:** component, feature store, or server-state cache.
5. **Define valid transitions:** which state can move to which state?
6. **Compute derived state:** avoid storing multiple copies that can conflict.
7. **Isolate side effects:** APIs, storage, navigation, and analytics need clear boundaries.
8. **Handle asynchrony:** pending, success, failure, cancellation, and stale responses.
9. **Protect repeated actions:** disable appropriately in UI and enforce idempotency server-side where needed.
10. **Render from state:** let the framework update the UI declaratively.
11. **Test behaviorally:** events, transitions, effects, and rendered output.
12. **Observe and log errors:** record appropriate actions or correlation IDs for reproducing issues.

## Conclusion

In declarative UIs, user events serve as inputs enabling the application to transition from its current state to the next state. Event handlers capture interactions, normalize data, and feed intent into state-update mechanisms. The UI renders from the new state, allowing displayed regions to stay consistent without manual DOM edits.

Separating state updates from side effects makes workflows predictable. State transitions follow explicit rules; APIs, storage, and external operations are managed separately; and asynchronous results are checked before applying so stale responses or duplicate triggers do not corrupt state.

When designing any interaction, clarify who owns state, which events are accepted, which transitions are valid, and which effects must run. Testing reducers, user interactions, and rendered output preserves the benefits of declarative UIs while responding accurately to real user actions.
