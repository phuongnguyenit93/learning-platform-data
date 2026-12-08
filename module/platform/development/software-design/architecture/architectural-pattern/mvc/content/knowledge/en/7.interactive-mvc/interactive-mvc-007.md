# The Event Loop and UI Thread Limitations

In **interactive MVC**, the UI receives user actions, coordinates behavior, and updates presentation when state changes. In the browser, most UI JavaScript runs on the main thread and is coordinated by the **event loop**. The event loop decides when callbacks from events, timers, Promises, or asynchronous operations execute, as well as when the browser has an opportunity to update the UI.

Understanding the event loop explains familiar phenomena: why a long computation loop freezes the page, why `setTimeout(..., 0)` does not run immediately, why Promise callbacks usually run before timers, why stale search results sometimes overwrite newer results, and why marking a function `async` does not automatically run CPU-heavy work on another thread.

This lesson presents the browser execution model, distinguishes tasks and microtasks, explains render timing, main thread limitations, how to handle asynchronous work, and principles for organizing MVC interactions so the UI stays consistently responsive.

## 1. The Main Thread and Event Loop

The browser has multiple execution components: the main thread handles UI JavaScript, the DOM, and many steps related to style/layout; other threads may handle networking, image decoding, compositing, or internal tasks. Do not assume the entire browser has only one thread. However, JavaScript running inside a window typically executes on the main thread following a run-to-completion model: a running callback continues until it yields control, unless it invokes a synchronous API with nested behavior or throws an exception.

The **call stack** tracks currently executing functions. When a function calls another, a frame is pushed onto the stack; when a function finishes, its frame is popped. When the stack is empty and the event loop picks an eligible unit of work, the next callback can execute.

The event loop is the mechanism that schedules ready work. It is not a `while` loop written by the application, nor simply a single queue holding every callback. The browser has task sources and rules for picking tasks; microtasks are processed at checkpoints; rendering updates happen when the browser has an appropriate opportunity.

```mermaid
flowchart TD
    A[Call stack empty] --> B[Event loop picks a ready task]
    B --> C[Run callback to completion]
    C --> D[Microtask checkpoint]
    D --> E{More microtasks?}
    E -- Yes --> F[Run next microtask]
    F --> D
    E -- No --> G{Opportunity to update UI?}
    G -- Yes --> H[Style, layout, and rendering steps]
    G -- No --> I[Continue loop]
    H --> I
    I --> A
```

The diagram is a simplified educational model. The web platform's event loop algorithm includes additional steps and prioritization rules. In particular, the browser is not required to repaint after every task; it can coalesce multiple changes before the next render.

## 2. Task Queue and Microtask Queue

### Task (macrotask)

A **task** is a unit of work selected by the event loop for execution. Common sources creating tasks in web applications include:

- User events such as `click`, `keydown`, `submit`, or `input`.
- Timer callbacks such as `setTimeout` and `setInterval` once their scheduled time arrives.
- Certain callbacks associated with network operations, messaging, or browser APIs.
- Work queued by web platform mechanisms.

The name “macrotask” is often used in learning materials to contrast with microtasks; standard web platform specifications normally call it a task. Tasks do not necessarily come from a single FIFO queue; the browser can choose among task sources according to event loop policies.

### Microtask

A **microtask** is small work processed at a microtask checkpoint, typically right after the current task finishes and before the browser proceeds to other steps such as updating rendering. Common sources:

- Callback functions passed to `Promise.prototype.then`, `catch`, and `finally`.
- The continuation after `await` once the corresponding Promise settles.
- `queueMicrotask(callback)`.
- Certain internal web platform mechanisms, such as `MutationObserver` notifications.

During a checkpoint, the browser continues draining microtasks until the queue is empty. New microtasks scheduled by a running microtask can also execute within the same checkpoint. Consequently, scheduling microtasks indefinitely can prevent the browser from reaching rendering opportunities or processing subsequent tasks.

### Execution order example

```javascript
console.log("A: start");

setTimeout(() => {
  console.log("D: timer");
}, 0);

Promise.resolve().then(() => {
  console.log("C: Promise callback");
});

queueMicrotask(() => {
  console.log("C2: queued later microtask");
});

console.log("B: end of current task");
```

In a typical browser environment, the log order is:

```text
A: start
B: end of current task
C: Promise callback
C2: queued later microtask
D: timer
```

The first two lines run synchronously in the current task. The Promise callback and `queueMicrotask` are placed in the microtask queue; they execute at the checkpoint after the task. The timer creates a task and only becomes eligible to run once the delay elapses along with other scheduling rules. Thus, a delay of `0` does not mean the callback runs immediately.

## 3. `setTimeout` Is Not a Precise Clock

`setTimeout(callback, delay)` asks the browser to invoke the callback after at least `delay` has elapsed and once the event loop can select that task. It does not guarantee the callback runs at that exact moment.

Example:

```javascript
setTimeout(() => {
  console.log("May run later than 100 ms");
}, 100);
```

Callbacks can run late if the main thread is busy, the tab is background-throttled, power-saving mode is active, or the browser enforces timer clamping. Nested timers and background tab timers may be clamped or throttled per browser policy.

Do not use timers to measure operation duration accurately or assume an animation will run at steady intervals. To measure elapsed duration, use `performance.now()` for monotonic measurement in the appropriate context. To synchronize with the render cycle, consider `requestAnimationFrame`. To schedule background work when the browser is idle, `requestIdleCallback` can help, though it lacks uniform support and timing guarantees; critical work should not depend on it.

## 4. Microtasks Can Starve the UI

Microtasks are drained until the checkpoint is empty. If every microtask schedules another microtask, the browser may never exit the checkpoint to handle user tasks or update the UI.

```javascript
function keepQueueBusy() {
  queueMicrotask(keepQueueBusy);
}

// Do not call in production applications:
// keepQueueBusy();
```

The code above creates microtasks continuously. Even though each callback is tiny, an unending chain of work makes the page unresponsive. Likewise, continuously chaining Promises via `.then()` can cause starvation.

Use microtasks for small logical continuations that must run right after the current task, such as batching synchronous state updates. Do not use them to split up a large computation if the goal is yielding so the browser can render. To yield the main thread, return control to the event loop—for example via a new task—or move the computation to a Web Worker.

## 5. Rendering and `requestAnimationFrame`

The browser needs an opportunity to update the UI so users can see changes. A render cycle can include computing styles, layout, paint, and compositing; details vary by browser and change depending on update type. JavaScript on the main thread can delay any steps required on that thread.

On a 60 Hz display, one frame has roughly 16.7 ms; at 120 Hz, roughly 8.3 ms. This is the approximate budget for the entire frame pipeline, not purely JavaScript execution time. If a callback consumes most of this budget, animations or scrolling can stutter.

`requestAnimationFrame(callback)` requests the callback be invoked before the browser's next planned repaint. It fits visual updates that should stay synchronized with frames:

```javascript
const box = document.querySelector("#box");
let position = 0;

function animate(timestamp) {
  position += 2;
  box.style.transform = `translateX(${position}px)`;

  if (position < 300) {
    requestAnimationFrame(animate);
  }
}

requestAnimationFrame(animate);
```

In real animations, compute progress from elapsed time using the `timestamp` parameter rather than adding a fixed increment per frame; otherwise, speed depends on refresh rate and dropped frames. Also stop animations when they are no longer needed.

### You cannot force the browser to render between two synchronous JavaScript lines

```javascript
status.textContent = "Processing…";
doHeavyCalculation();
status.textContent = "Done";
```

If `doHeavyCalculation()` runs long within the same task, the browser usually has no opportunity to paint “Processing…” before the calculation finishes. The DOM was updated in memory, yet the user will not necessarily see the intermediate change.

If the browser needs an opportunity to render before starting heavy work, defer the work into a later task:

```javascript
status.textContent = "Processing…";

setTimeout(() => {
  const result = doHeavyCalculation();
  status.textContent = `Done: ${result}`;
}, 0);
```

This merely illustrates yielding a turn to the event loop; `setTimeout` does not guarantee the browser definitely painted before the callback ran. For CPU-heavy computations, a better solution is intentionally chunking the work or offloading it to a Web Worker.

## 6. Asynchronous Does Not Mean Parallel

JavaScript can initiate an asynchronous operation and continue handling other work while waiting. For example, `fetch` lets you send a network request without blocking the main thread while waiting. However, the JavaScript handling the result still executes on the main thread unless moved to a worker.

```javascript
async function loadProfile() {
  const response = await fetch("/api/profile");

  if (!response.ok) {
    throw new Error("Unable to load profile");
  }

  return response.json();
}

loadProfile()
  .then((profile) => renderProfile(profile))
  .catch((error) => showError(error.message));
```

`await` suspends the remainder of the `async` function until the Promise settles; it does not block the entire event loop. Once the Promise settles, the continuation is queued to run as a microtask. Parsing huge JSON payloads, filtering massive arrays, or building thousands of DOM nodes can still consume significant CPU on the main thread.

Distinguish the concepts:

| Concept | Meaning | Example |
|---|---|---|
| Synchronous | Function executes immediately on the current call stack | Summing a small array |
| Asynchronous | Result is handled after operation completes or callback is scheduled | `fetch`, timers, Promises |
| Concurrent | Multiple activities make interleaved progress over a period of time | Multiple requests pending and completing in varying orders |
| Parallel | Multiple tasks genuinely execute simultaneously on different cores/threads | Two Web Workers computing on two threads |

An application can have many concurrent activities without running multiple pieces of UI JavaScript in parallel on the main thread.

## 7. Main Thread Limitations

The main thread serves many critical duties: handling events, running UI JavaScript, updating the DOM, styles, layout, and internal browser tasks. When a callback occupies the main thread too long, new interactions must wait.

Common consequences:

- Clicks or keystrokes do not respond immediately.
- Scrolling and animations stutter.
- The browser shows an unresponsive page warning.
- Users type text and characters appear delayed.
- Loading or error indicators are delayed.
- Responsiveness metrics and perceived performance degrade.

A **long task** is commonly defined as a main-thread task exceeding 50 ms in browser measurement APIs. That threshold is a diagnostic signal, not a guarantee that every task under 50 ms is fine; a 40 ms callback can still cause jank on high-refresh-rate displays or when the browser has other work to do.

Common bottlenecks include:

- Synchronous computation over very large arrays or data trees.
- Parsing or serializing large JSON payloads.
- Creating, removing, or modifying thousands of DOM nodes at once.
- Interleaved layout reads and writes causing forced synchronous layout.
- Heavy image processing, encryption, or decoding on the main thread.
- An unbounded microtask chain.
- Event handlers doing too much work before returning control.

## 8. Chunking Work and Yielding the Main Thread

If work can be split into independent pieces, process it in chunks and yield to the event loop between chunks. Example:

```javascript
function processInChunks(items, chunkSize = 200) {
  let index = 0;

  return new Promise((resolve, reject) => {
    function processNextChunk() {
      try {
        const end = Math.min(index + chunkSize, items.length);

        for (; index < end; index += 1) {
          processItem(items[index]);
        }

        if (index < items.length) {
          setTimeout(processNextChunk, 0);
        } else {
          resolve();
        }
      } catch (error) {
        reject(error);
      }
    }

    processNextChunk();
  });
}
```

This example caps how many items run per batch and gives the event loop an opportunity to process other work between batches. Batch size should be measured and tuned according to the actual cost of `processItem`; 200 is not a universal optimum. If a single item already takes a long time, chunking does not solve the problem.

Other options:

- Use `requestAnimationFrame` for updates that need frame synchronization.
- Use `requestIdleCallback` for non-urgent background work when fallbacks exist and strict timing is unnecessary.
- Use `scheduler.postTask` where supported by the platform and the app has an appropriate fallback strategy.
- Reduce DOM creation; use pagination or virtualization for large lists.
- Debounce or throttle high-frequency events such as `input`, `scroll`, and `resize`.

Chunking only improves yielding. It does not reduce total CPU consumption; optimize algorithms and data if total work is excessive.

## 9. Web Workers: Moving CPU Work Off the Main Thread

When heavy computation does not need DOM access, a Web Worker can run JavaScript on a dedicated thread, leaving the main thread free to respond to interactions.

The main thread creates the worker and sends data:

```javascript
const worker = new Worker("/workers/report-worker.js", {
  type: "module"
});

worker.addEventListener("message", (event) => {
  renderReport(event.data);
});

worker.addEventListener("error", () => {
  showError("Unable to generate report.");
});

worker.postMessage({
  type: "BUILD_REPORT",
  rows: reportRows
});
```

Inside `report-worker.js`:

```javascript
self.addEventListener("message", (event) => {
  const message = event.data;

  if (message.type === "BUILD_REPORT") {
    const report = buildReport(message.rows);
    self.postMessage({
      type: "REPORT_READY",
      report
    });
  }
});
```

A worker cannot directly manipulate the page's DOM. It communicates with the main thread via messages. Data sent via `postMessage` is typically structured-cloned; certain types support transferables to transfer buffer ownership without copying everything. Not every object is cloneable, and transferring massive payloads also carries overhead.

Web Workers suit heavy computation, large data parsing, or DOM-independent processing. They are not a silver bullet for every slow callback: worker startup, serialization, and message passing overhead can outweigh benefits for small tasks. Handle errors, terminate workers when no longer needed, and avoid spawning unbounded numbers of workers.

## 10. UI Events and Callback Lifecycle

Event handlers normally run synchronously inside the task created by the event. When a user clicks a button, the browser dispatches the event through capture, target, and bubble phases. Listeners run in the order and rules of DOM events.

```javascript
const form = document.querySelector("#profile-form");

form.addEventListener("submit", (event) => {
  event.preventDefault();
  submitProfileForm(form);
});
```

`preventDefault()` cancels default behavior if the event is cancelable, such as form submission or link navigation. `stopPropagation()` stops the event from bubbling through parent nodes, without canceling default behavior on its own. `stopImmediatePropagation()` also prevents remaining listeners on the same target from firing. Use these APIs only with clear justification; blocking events indiscriminately can break other components' interactions.

### Event delegation

For dynamic lists, attach one listener on the parent element and identify the interacted child element:

```javascript
const list = document.querySelector("#work-items");

list.addEventListener("click", (event) => {
  const button = event.target.closest("[data-action='edit']");

  if (!button || !list.contains(button)) {
    return;
  }

  openEditForm(button.dataset.id);
});
```

Event delegation reduces the number of listeners registered for lists with frequently added/removed items. Verify that the target element belongs to the managed container to avoid handling clicks from another region or invalid `data-*` values.

### Async handlers are not automatically awaited by the browser

```javascript
button.addEventListener("click", async () => {
  await saveChanges();
});
```

The DOM event system does not await Promises returned from listeners. If a Promise rejects unhandled, it can become an unhandled rejection. Handle errors directly inside the handler:

```javascript
button.addEventListener("click", async () => {
  button.disabled = true;

  try {
    await saveChanges();
    showSuccess("Changes saved.");
  } catch (error) {
    showError("Unable to save changes.");
  } finally {
    button.disabled = false;
  }
});
```

For form submissions, call `preventDefault()` synchronously inside the listener if default submission must be prevented. Do not wait for an `await` before calling `preventDefault()`, because by then the browser may already have proceeded with default submission.

## 11. Race Conditions and Out-of-Order Async Results

Single-threaded main-thread JavaScript avoids two callbacks mutating an object at the exact same instant, yet it does not eliminate race conditions. Asynchronous operations can finish in a different order than they were initiated. While awaiting a Promise, state may have changed due to another event or another request.

For instance, a user types search keywords rapidly:

1. Request A searching `ja` is sent first.
2. User types `java`, and request B is sent afterward.
3. Request B completes first and displays newer results.
4. Request A completes later and overwrites newer results with stale data.

You can use a request sequence number to accept only the latest result:

```javascript
let latestRequestId = 0;

async function search(query) {
  const requestId = ++latestRequestId;
  const response = await fetch(`/api/search?q=${encodeURIComponent(query)}`);

  if (!response.ok) {
    throw new Error("Search failed");
  }

  const results = await response.json();

  if (requestId !== latestRequestId) {
    return; // Stale request result, ignore.
  }

  renderSearchResults(results);
}
```

Another approach is aborting the older request with `AbortController`:

```javascript
let activeController;

async function search(query) {
  activeController?.abort();
  activeController = new AbortController();

  try {
    const response = await fetch(
      `/api/search?q=${encodeURIComponent(query)}`,
      { signal: activeController.signal }
    );

    if (!response.ok) {
      throw new Error("Search failed");
    }

    renderSearchResults(await response.json());
  } catch (error) {
    if (error.name !== "AbortError") {
      showError("Unable to search.");
    }
  }
}
```

Aborting `fetch` stops the client from waiting for or reading that response, yet does not guarantee the server has not already processed the request or produced side effects. For state-mutating commands, idempotency, version checks, and server-side rules remain necessary.

## 12. The Event Loop in MVC Interactions

In browser-side interactive MVC, you can picture it as:

- **Model** holds client-side state needed for UX and exposes operations to change state. Authoritative business data still lives on the server when the backend is the source of truth.
- **View** displays current state and emits user events.
- **Controller** receives events, performs UI-level input validation, invokes appropriate APIs or use cases, and coordinates updates.

The event loop is the underlying mechanism executing View and Controller callbacks. It does not replace MVC responsibility boundaries. A callback should not absorb all business logic merely because it runs on click.

```mermaid
sequenceDiagram
    actor User as User
    participant View as View/DOM
    participant Loop as Browser Event Loop
    participant Controller as UI Controller
    participant API as Backend MVC
    participant Model as Client View Model

    User->>View: Type keyword and click search
    View->>Loop: Dispatch input/submit event
    Loop->>Controller: Execute event handler
    Controller->>Controller: Validate and build request
    Controller->>API: fetch /api/search
    Note over Loop,API: Main thread can handle other interactions while awaiting network
    API-->>Controller: Async response
    Controller->>Loop: Promise continuation queued as microtask
    Loop->>Controller: Resume handling response
    Controller->>Model: Update latest results
    Model-->>View: State change / render
    View-->>User: Display results
```

While a request is pending, the event loop can continue handling other interactions. Therefore, the Controller must verify whether the response is still relevant to current state before updating the Model. If the user already navigated away, changed filters, or canceled the action, a stale response must not revert the UI to an earlier state.

## 13. Managing State and Avoiding Ad-Hoc DOM Updates

A common bug in interactive apps is multiple callbacks mutating the DOM and state by separate rules. For example, one callback updates button text, another updates the list, and a third updates a badge; if a request fails, parts can fall out of sync.

Establish one client-side state source with clear ownership and update rules:

```javascript
const state = {
  status: "idle",
  query: "",
  results: [],
  error: null
};

function setState(nextState) {
  Object.assign(state, nextState);
  render(state);
}

function render(current) {
  const status = document.querySelector("#status");
  const results = document.querySelector("#results");

  status.textContent = current.status === "loading"
    ? "Loading…"
    : current.error ?? "";

  results.replaceChildren(
    ...current.results.map((item) => {
      const li = document.createElement("li");
      li.textContent = item.title;
      return li;
    })
  );
}
```

This example uses a simple state object for illustration. Production applications must consider immutable updates, side-effect control, content escaping, and render optimization. Using `textContent` rather than concatenating untrusted data into `innerHTML` avoids certain XSS risks.

Interactions can be modeled using a state machine:

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Loading: submit
    Loading --> Success: response OK
    Loading --> ValidationError: invalid input
    Loading --> Failure: network/server error
    ValidationError --> Idle: user edits input
    Failure --> Loading: retry
    Success --> Idle: start new operation
```

A state machine clarifies valid states and allowed transitions. For example, `Success` should not be displayed merely because the user clicked; wait for backend confirmation if the operation must be persisted durably.

## 14. Debounce, Throttle, and Work Cancellation

`input`, `scroll`, and `resize` events can fire very frequently. If every event triggers an API call or heavy computation, the UI wastes resources.

**Debounce** waits for a quiet period before running, fitting search after the user pauses typing:

```javascript
function debounce(callback, delay = 300) {
  let timerId;

  return (...args) => {
    clearTimeout(timerId);
    timerId = setTimeout(() => callback(...args), delay);
  };
}

const searchLater = debounce((query) => search(query), 300);
searchInput.addEventListener("input", (event) => {
  searchLater(event.target.value);
});
```

**Throttle** caps execution frequency over a time interval, fitting certain scroll or window-resize listeners:

```javascript
function throttle(callback, interval = 100) {
  let lastRun = 0;
  let timerId;

  return (...args) => {
    const now = performance.now();
    const remaining = interval - (now - lastRun);

    if (remaining <= 0) {
      clearTimeout(timerId);
      timerId = undefined;
      lastRun = now;
      callback(...args);
    } else if (!timerId) {
      timerId = setTimeout(() => {
        lastRun = performance.now();
        timerId = undefined;
        callback(...args);
      }, remaining);
    }
  };
}
```

Debounce and throttle do not replace stale-result guards, authorization, or idempotency. They regulate how often work is initiated on the client. For operations needing immediate results or where every event matters, choose another appropriate strategy.

## 15. UI Thread Limitations

The UI thread has several constraints that must be accounted for in design:

1. **Heavy CPU JavaScript cannot run while remaining concurrently responsive on the same main thread.** `async` only structures waiting; it does not create a thread by itself.
2. **The DOM is tied to the window environment.** Web Workers cannot access the page DOM directly; message passing is required.
3. **Async completion order is not guaranteed.** Responses can arrive out of order; Controllers must check which request remains valid.
4. **Timers are not strictly exact.** Background tabs, throttling, and busy main threads can delay callbacks.
5. **Rendering is frame-budgeted.** Continuous DOM updates or heavy layouts can make animations and interactions stutter.
6. **Microtasks can cause starvation.** An endless microtask chain delays tasks and rendering.
7. **Client cancellation does not undo server side effects.** The backend must still guard mutating commands with transactions, idempotency, and authorization checks.
8. **Client state can be stale or tampered with.** Never use browser state as the authority for access control, pricing, or business state.

Not every MVC app needs Web Workers, state machines, or a state management library. Choose tools based on complexity, computational cost, and UX requirements. For a simple form, an HTML form and server rendering may be completely sufficient.

## 16. Testing and Observing the Event Loop

Event loop issues often depend on timing and real load, so combine functional tests with performance measurements.

| Test/Observation Level | What to Verify | Tools or Approaches |
|---|---|---|
| Unit test | Debounce/throttle logic, reducers, or state machines | Fake timers, state-transition assertions |
| Component test | Handlers update loading/success/error states properly | DOM testing and mocked `fetch` |
| Integration test | Stale requests do not overwrite newer results | Controlling Promise resolution order in tests |
| End-to-end test | UI stays responsive in realistic flows | Browser automation with realistic data volumes |
| Performance profiling | Long tasks, layout, paint, and scripting | Chrome DevTools Performance or equivalent tools |
| Runtime monitoring | Long task frequency and Promise errors | `PerformanceObserver`, logging, and telemetry |

You can observe long tasks with the supported API:

```javascript
if (
  typeof PerformanceObserver !== "undefined" &&
  PerformanceObserver.supportedEntryTypes?.includes("longtask")
) {
  const observer = new PerformanceObserver((list) => {
    for (const entry of list.getEntries()) {
      console.warn("Long task:", entry.duration, "ms");
    }
  });

  observer.observe({ type: "longtask", buffered: true });
}
```

API support and detail level can vary across browsers. Measurements in development should be cross-checked against realistic devices, networks, and data. Avoid excessive logging or collecting sensitive data during telemetry.

## 17. Process for Designing an Asynchronous Interaction

When adding an interaction to browser-side MVC, determine:

1. **Triggering event:** click, submit, input, message, or another state change?
2. **Synchronous work:** what must run immediately, and what can await I/O or be chunked?
3. **State ownership:** which state lives on the client for presentation, and which state can only be authoritatively confirmed by the backend?
4. **Interaction states:** how are `idle`, `loading`, `success`, `validation error`, `failure`, or `cancelled` represented?
5. **Response validity:** if the user already changed selections or navigated away, must stale responses be ignored?
6. **Main thread limits:** could any computation, parsing, or DOM update become a long task?
7. **Throttling strategy:** is debounce, throttle, chunking, or a Web Worker needed?
8. **Cancellation and retries:** is cancellation safe, and could resent requests create duplicate side effects?
9. **User feedback:** are loading and error states accessible via keyboard and assistive technologies?
10. **Testing:** verify Promise ordering, out-of-order responses, network failures, stale states, and performance on target devices.

## Conclusion

The event loop coordinates tasks, microtasks, and UI rendering opportunities in the browser. A single main thread keeps JavaScript's interaction model simple, yet a long synchronous callback, an endless microtask chain, or overly heavy DOM work can freeze the UI. Asynchronous execution lets the application wait on I/O without locking the entire UI, yet is not synonymous with parallel execution.

In interactive MVC, the View emits events and presents state; the Controller coordinates callbacks, requests, and outcomes; the client-side Model holds state needed for UX while the backend protects authoritative business data. Chunking work, using Web Workers where appropriate, guarding against stale responses, and designing explicit states keep the interface responsive while preserving application consistency.
