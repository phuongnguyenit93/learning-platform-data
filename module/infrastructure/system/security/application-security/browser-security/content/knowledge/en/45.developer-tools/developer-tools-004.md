# Console Log

Console logging is a way to record information while JavaScript runs in order to observe data, execution flow, and errors directly in the browser. When working with web applications, the DevTools Console helps answer specific questions: whether a function was called, which conditional branch executed, what status the server returned, or at which step a value changed.

In web application security, logs also help verify assumptions about data and processing flows. However, any information written to the Console can be seen by anyone inspecting the page. Therefore, you need to choose data intentionally and avoid putting secrets or personal data into logs.

## Objectives

After this lesson, you can:

- Open the DevTools Console, select the right execution context, and filter messages by level.
- Use `console` methods to record information, warnings, errors, data tables, log groups, and execution timing.
- Read log origin locations, stack traces, and understand the limitations when inspecting objects.
- Design logs for debugging without exposing tokens, cookies, credentials, or user data.
- Distinguish browser diagnostic logs from server-side security controls and audit logs.

## How Does Console Logging Work?

`console` is an object provided by the browser to JavaScript code. Methods such as `console.log()`, `console.warn()`, and `console.error()` send messages to the Console tool of the running environment. DevTools receives the message, displays its level, content, and typically includes a link to the method call site in the source code.

Simple example:

```js
const account = { id: 42, role: "viewer" };

console.log("Loaded account config:", account);
console.info("Application ready");
console.warn("Missing optional configuration");
```

These statements do not alter the application's execution flow. They record information for developers to observe. `console.error()` also does not handle exceptions or recover the application by itself; to handle errors, the program still needs `try...catch`, result checks, or other appropriate mechanisms.

The DevTools Console can also accept JavaScript commands entered directly by the user. These are two different activities: application code calls the Console API to log, whereas commands entered in the Console execute in the selected execution context. Only run commands whose origin and impact you clearly understand.

## Opening the Console and Identifying the Right Context

In common browsers, you can open DevTools via the developer tools menu or browser keyboard shortcut. Then select the **Console** tab. Menu names, shortcuts, and layouts may vary across Chrome, Edge, Firefox, and Safari.

Before reading logs, check:

1. **Selected page or frame:** a page may contain iframes with different origins. The Console may allow selecting the corresponding execution context. Logs from a child frame do not necessarily appear in the same context as the main frame.
2. **Running workers:** messages from a Web Worker or Service Worker may appear in a separate Console or corresponding DevTools area. Open the right worker when diagnosing.
3. **Message levels:** enable the appropriate `Verbose`, `Info`, `Warnings`, and `Errors` levels. A disabled filter can make you think the code is not logging.
4. **Text and source filters:** clear old filters and check URL or message-type filters if results are missing.
5. **Preserve log:** enable log preservation when you need to track navigation or page reloads. If disabled, the Console may clear when the page transitions state.

A log line usually has an icon or styling indicating its level, message content, and a link to the originating file and line. Click the source link to open the corresponding location in Sources. When a log occurs inside an asynchronous callback, read the stack trace and related call chain instead of relying solely on the function name.

## Commonly Used Console Methods

| Method | Purpose | Usage |
|---|---|---|
| `console.log()` | Log general information | Variable values, state, and intermediate results |
| `console.info()` | Log informational messages | Initialization milestones or a completed step |
| `console.debug()` | Log detailed debugging info | Internal values needed only during deep investigation; may be hidden by filters |
| `console.warn()` | Log warnings | Missing config or abnormal state that does not fail the flow yet |
| `console.error()` | Log errors | A failed operation or exception requiring investigation |
| `console.table()` | Display data as a table | Arrays of objects or record sets sharing the same structure |
| `console.dir()` | View object properties | Inspect an object or node as a property tree |
| `console.group()` | Open a log group | Group messages belonging to the same operation |
| `console.groupCollapsed()` | Open a group collapsed | Keep the Console tidy when there are many diagnostic steps |
| `console.groupEnd()` | Close the current group | End an opened group |
| `console.time()` | Start a timer by label | Measure a processing block |
| `console.timeLog()` | Log elapsed time without ending | Observe an intermediate checkpoint |
| `console.timeEnd()` | Log elapsed time and end timer | Finish a started measurement |
| `console.count()` | Increment and display counter by label | Count how many times a branch or callback is called |
| `console.countReset()` | Reset counter by label | Start a new counting pass |
| `console.assert()` | Log message when condition is false | Verify an assumption during development |
| `console.trace()` | Log stack trace at call site | Find the path leading to a function |
| `console.clear()` | Request clearing the Console | Clean up old messages when starting a test pass |

Interfaces and presentation can differ across browsers. Some log levels may be hidden by filters. Therefore, when a message does not appear, check filters and the execution context before concluding the statement did not run.

### Logging Messages and Multiple Values

Log methods accept multiple arguments:

```js
const status = 200;
const durationMs = 86;

console.log("API response:", status, "duration:", durationMs, "ms");
console.warn("Request approaching timeout threshold", durationMs);
```

Putting an easy-to-find tag at the start of a message helps filter logs for a feature:

```js
console.info("[settings] Starting config load");
console.info("[settings] Response received");
```

Tags should be short, consistent, and descriptive of the feature. Avoid using sensitive data as tags or log content.

### Message Formatting

Console supports several format specifiers in the first string. Capabilities and rendering can vary slightly between browsers.

```js
const endpoint = "/api/settings";
const durationMs = 86;

console.log("Calling %s took %d ms", endpoint, durationMs);
console.log("Decimal value: %f", 12.5);
```

Common specifiers:

- `%s`: converts the argument to a string.
- `%d` or `%i`: displays an integer value.
- `%f`: displays a floating-point value.
- `%o` and `%O`: displays an object as supported by the browser.
- `%c`: applies CSS to the subsequent text in the message.

Example using `%c` to highlight a tag:

```js
console.log(
  "%cSECURITY%c Configuration check complete",
  "color: #b45309; font-weight: bold",
  "color: inherit"
);
```

Formatting only makes logs easier to read. Do not use colors or typography to replace `warn` or `error` levels, because readers may filter messages by level.

### Viewing Structured Data

`console.table()` is useful when comparing multiple records with the same fields:

```js
const checks = [
  { name: "content-type", passed: true },
  { name: "https-only", passed: true },
  { name: "session-cookie", passed: false }
];

console.table(checks);
```

A second argument can be used to limit which columns are displayed:

```js
console.table(checks, ["name", "passed"]);
```

Include only the necessary fields in the table. Do not log raw user records, authentication payloads, or full API responses just for observation convenience.

`console.dir()` presents an object's properties in a tree view, suitable when you need to inspect nested structures:

```js
const result = {
  ok: true,
  metadata: { source: "cache", ageSeconds: 12 }
};

console.dir(result);
```

When inspecting a DOM element, `console.log(element)` and `console.dir(element)` may render the element differently. Choose the display that fits what you need to inspect, while remembering that the element's text content or attributes may contain sensitive data.

### Grouping Logs and Timing

Log grouping collects information from the same operation:

```js
console.groupCollapsed("[settings] Load config");
console.info("Starting request");
console.log("HTTP status:", 200);
console.info("Parsed response");
console.groupEnd();
```

Always close a group with `console.groupEnd()` in the right place. If there are multiple branches or exceptions, use `try...finally` to avoid leaving groups open unintentionally.

The `time`, `timeLog`, and `timeEnd` methods share a label:

```js
console.time("settings-load");

// Perform the step to measure.
await loadSettings();

console.timeLog("settings-load", "Finished loading data");
console.timeEnd("settings-load");
```

In real code, place `timeEnd()` in `finally` so the measurement still ends when the operation fails:

```js
console.time("settings-load");
try {
  await loadSettings();
} catch (error) {
  console.error("Unable to load configuration", error);
  throw error;
} finally {
  console.timeEnd("settings-load");
}
```

Console timing is useful for quick diagnostics. Results depend on device, network state, cache, and other running tasks; this is not a controlled performance benchmark for comparing across environments.

### Counting Calls, Checking Assumptions, and Tracing

`console.count()` helps detect a callback being invoked multiple times:

```js
function onSearchInput() {
  console.count("search-input");
  // Process search input.
}
```

Reset the counter when you need to start a new observation pass:

```js
console.countReset("search-input");
```

`console.assert()` logs a message when a condition is false:

```js
console.assert(items.length <= 100, "Item count exceeded expected threshold");
```

`console.assert()` does not throw an exception and does not stop program execution. It only helps detect violated assumptions during observation. Any required input validation, authorization, or resource limits must still be enforced by application logic and the server side.

`console.trace()` displays a stack trace at the call site:

```js
function updateView() {
  console.trace("Call path to updateView");
}
```

Stack traces help trace back the functions leading to a location. For asynchronous tasks, the stack may not show all prior history; combine labeled logs, breakpoints, and information in the Network or Sources tabs.

## Reading Objects and Log Timing

When logging an object, some DevTools keep a reference to the object and only read its properties when the user expands the log line. If the object continues to mutate after the `console.log()` statement, the content seen when expanding may reflect a state newer than the moment the log was written.

```js
const state = { phase: "pending" };
console.log("state:", state);

state.phase = "complete";
```

Depending on the browser and display behavior, when you expand the object, you might see `phase` as `complete`. That does not prove the value was `complete` at the time `console.log()` was called.

If you need to capture a simple snapshot of the state, you can create a new object:

```js
console.log("state snapshot:", { ...state });
```

This is a shallow copy: nested objects inside may still share references. For data that can be copied via structured clone, `structuredClone()` creates a deep copy:

```js
console.log("state snapshot:", structuredClone(state));
```

`structuredClone()` does not work for all values, such as certain functions or DOM nodes. Do not serialize an entire object to JSON just to create a log if the object contains circular references, `BigInt`, special data types, or sensitive data. Select a small, safe set of fields to log.

## Console Debugging Workflow

A targeted workflow helps reduce log volume and shorten time to root cause:

1. **Describe the symptom:** clearly note the action causing the error, expected state, and actual state.
2. **Reproduce the error:** open the right page, frame, or worker; enable Preserve log if the error occurs during navigation.
3. **Place logs at processing boundaries:** log a checkpoint when receiving an event, before sending a request, after receiving a response, and when updating state.
4. **Log minimal values:** prefer status, counts, data types, HTTP codes, or booleans indicating whether a condition holds.
5. **Read source and stack trace:** click the source location, trace calling functions, and verify which run the log belongs to.
6. **Cross-check with other tools:** use Network to inspect requests/responses, Sources to set breakpoints, and Application to inspect storage or cookies when authorized and needed.
7. **Remove temporary logs:** after finding the root cause, remove unneeded statements or switch to a managed logging mechanism appropriate for the environment.

The following example records configuration loading without printing the configuration content to the Console:

```js
async function loadSettings() {
  console.groupCollapsed("[settings] load");
  console.time("settings-load");

  try {
    const response = await fetch("/api/settings");
    console.info("HTTP status:", response.status);

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    const settings = await response.json();
    console.table([
      { field: "theme", present: typeof settings.theme === "string" },
      { field: "language", present: typeof settings.language === "string" }
    ]);
  } catch (error) {
    console.error("Unable to load configuration", error);
    throw error;
  } finally {
    console.timeEnd("settings-load");
    console.groupEnd();
  }
}
```

In a real application, log only properties determined to be safe. Even field names, URLs, error messages, or stack traces can leak system information if they contain internal paths, identifiers, or user-supplied data.

## Console Logging and Application Security

The Console is a browser-side diagnostic tool. Log content can be seen by anyone using DevTools, someone viewing a shared session, or a log collection system if the application actively forwards information externally. Treat logs as a potential data-exposure surface.

### Do Not Log Secrets or Personal Data

Do not write the following values to the Console:

- Passwords, one-time verification codes, access tokens, refresh tokens, and API keys.
- Session cookie values, `Authorization` headers, credentials, or data used for session recovery.
- Full personal information, form contents, payment data, or API responses containing private data.
- Full URLs if the query string or fragment contains access tokens, identifiers, or sensitive data.

Instead of logging raw values, log the minimal indicator needed for diagnostics:

```js
// Do not log tokens or profile content.
console.info("[auth] token present:", Boolean(accessToken));
console.info("[profile] response received:", response.ok);
```

A boolean can still reveal partial authentication state. Only log this information when truly necessary and consistent with the application's data policy.

### Do Not Use Logs as a Security Mechanism

Logs in the browser are not reliable audit evidence. Users can modify client-side code, disable or clear logs, alter data in memory, and call APIs directly. Therefore:

- Authorization and authentication must be checked on the server side for every protected operation.
- Do not rely on `console.assert()`, `console.error()`, or a log message to block unauthorized behavior.
- Do not treat the absence of errors in the Console as proof that a request is safe or that the server handled it properly.
- Important audit events must be recorded in server-side systems with appropriate access controls, integrity, and retention periods.

### Managing Logs in Production

Temporary logs are helpful during development, but can add overhead, leak data, and create noise upon release. Before deploying:

- Remove diagnostic logs that are no longer needed; do not assume every build tool automatically strips `console.log()`.
- If client-side error logging is needed, use a designed telemetry mechanism with an allowlist of fields, sensitive data filtering, and clear access permissions.
- Do not send entire error objects or application state to external services without checking fields that may contain user data.
- Check source maps, URLs, and error messages to avoid exposing unnecessary internal information.

The Console can display strings provided by users or servers. Treat such content as untrusted data during analysis. Do not copy a command snippet from logs or from strangers and paste it into the Console to run without fully understanding what the code will do.

## Common Pitfalls When Reading the Console

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Log not visible | Wrong execution context, log level filtered out, or code did not run | Select the right frame/worker, enable appropriate levels, and set a breakpoint |
| Logs disappear after navigation | Preserve log is off | Enable Preserve log and reproduce the action |
| Confusing log order | Asynchronous callbacks or interleaved tasks | Add tags and non-sensitive correlation IDs; cross-check Network and stack traces |
| Object shows newer value | DevTools may read the object when expanded | Record a selective snapshot at the observation point |
| Repeated warnings | Callback or effect running multiple times, or log inside a loop | Use `console.count()` and check invocation conditions |
| Error message does not show cause | Log lacks context or error was caught elsewhere | Log operation name, safe status code, and appropriate stack trace |

Do not add logs to every line of code. Start at boundaries between processing steps, then narrow the scope based on the evidence gathered.

## Practice

Create a test page or open a sample application you are authorized to test. Run the following snippet in test code:

```js
const requests = [
  { name: "settings", status: 200, durationMs: 48 },
  { name: "profile", status: 403, durationMs: 31 },
  { name: "preferences", status: 200, durationMs: 72 }
];

console.group("[diagnostics] requests");
console.table(requests);

for (const request of requests) {
  console.count(`status-${request.status}`);

  if (request.status >= 400) {
    console.warn("Request needs inspection:", request.name, request.status);
  }
}

console.groupEnd();
```

Observe the output and answer:

1. How does `console.table()` help compare the three requests?
2. Which counter increments when a request has status `200`, and which counter increments when the status is `403`?
3. Why should a `403` status be investigated in Network and on the server side rather than relying only on the warning line?
4. If `request.name` were replaced with a user's email or token, what risk would arise?

Next, try adding `console.time()` and `console.timeEnd()` around an asynchronous operation. Place the measurement in `try...finally`, then trigger a controlled error to confirm the measurement still ends. Do not use real accounts or sensitive data for practice.

## Takeaways

- Use `log`, `info`, `debug`, `warn`, and `error` to convey the intended purpose of each message.
- Use `table`, `group`, `time`, `count`, `assert`, and `trace` when they make debugging questions clearer.
- Check frame, worker, log level, filters, and Preserve log before concluding a message is missing.
- Objects in the Console may reflect state at expansion time; capture selective snapshots when needed.
- Do not log tokens, cookies, passwords, personal data, or full payloads.
- The Console supports client-side diagnostics; authentication, authorization, and auditing must still be enforced on the server side.
