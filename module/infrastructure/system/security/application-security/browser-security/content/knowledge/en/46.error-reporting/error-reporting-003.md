# Unhandled exception: catching unhandled errors and reporting safely in the browser

> **Chapter:** Error and reporting  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyze security boundaries between the browser, origins, cookies, and web applications to understand Same-Origin Policy, CORS, and isolation mechanisms; practice defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real behavior.

An **unhandled exception** is an error thrown without a matching handler in the current execution flow. In browser JavaScript, uncaught synchronous errors typically trigger a global **error** event. A rejected Promise without a timely rejection handler can trigger an **unhandledrejection** event. These two events reflect two distinct error paths and must be observed separately.

Catching an error in global scope does not mean the application has recovered. A global handler is only a last-resort observation layer to record the error, add context, and send a report. Recovering the UI, rolling back operations, notifying users, or retrying must be designed where the application understands the business logic. Using a global handler to silently swallow errors can leave the application running in an inconsistent state.

This lesson walks from how exceptions propagate across the call stack, callbacks, and Promises to `error`, `unhandledrejection`, `rejectionhandled`, resource errors, and Worker errors. The final section builds a bounded reporting pipeline and a Node.js lab to observe each case.

## Learning objectives

After this lesson, learners can:

1. Distinguish synchronous exceptions, Promise rejections, and resource loading errors.
2. Explain why `try/catch` only catches errors within the execution flow it wraps.
3. Handle errors in `async/await`, Promise chains, event listeners, and timers.
4. Use the `window` `error` event to observe uncaught exceptions.
5. Use `unhandledrejection` and `rejectionhandled` to track Promise rejections.
6. Distinguish `ErrorEvent` from `Event` fired when a resource fails to load.
7. Understand limitations in observing errors from cross-origin scripts.
8. Collect errors from Web Workers via `error`, `messageerror`, and schema-validated messages.
9. Normalize `Error` objects and rejection reasons without assuming every reason is an `Error`.
10. Send reports with limits on size, frequency, and sensitive data.
11. Distinguish JavaScript errors from CSP violations and business errors.
12. Test error paths using DevTools and a localhost lab.

## 1. Exceptions and unhandled exceptions

### 1.1 What is an exception?

JavaScript creates an exception when an operation throws a value with `throw` or when the runtime encounters errors such as invalid property access, calling a nonexistent function, parse syntax errors, or API errors.

~~~js
function parseSettings(text) {
  const settings = JSON.parse(text);

  if (settings === null || typeof settings !== 'object') {
    throw new TypeError('Settings must be an object');
  }

  return settings;
}
~~~

Exceptions are a control-flow mechanism. When an exception is thrown, JavaScript stops the remainder of the current branch and searches for the nearest handler up the call stack. If a `catch` is found, execution transfers to `catch`. If no matching handler exists, the exception becomes an unhandled error in that execution context.

### 1.2 Unhandled does not mean the application stopped

An uncaught exception typically terminates only the current execution of the script or callback. It does not necessarily close the tab or stop the entire application. Other tasks, event listeners, and callbacks can continue running.

This creates a risk: the application may miss an update step while continuing to accept new interactions. For example, the UI disables a submit button, and an exception occurs before re-enabling it. The user sees a frozen interface even though the page is still running.

When reporting errors, record the relevant operation and component sufficiently for investigation. Recovery must be performed by business code where it is known which state changed.

### 1.3 Three common error categories

| Category | Example | Primary observation mechanism |
|---|---|---|
| Uncaught synchronous exception | `throw` in a function, event callback, or timer callback | Global `error` event |
| Unhandled Promise rejection | `Promise.reject()`, error inside an `async` function | `unhandledrejection` |
| Resource loading error | Script, image, stylesheet, or font fails to load | `error` event on element, usually requiring capture phase |

A `fetch` request returning HTTP 404 does not automatically trigger an uncaught exception. The `fetch` Promise resolves with a `Response`; code must inspect the status and explicitly throw if it constitutes a business error.

### 1.4 Always throw Error objects

JavaScript allows throwing any value:

~~~js
throw 'Unable to load data';
throw 42;
throw { code: 'FAILED' };
~~~

This makes handling and reporting inconsistent. Throw `Error` or a subclass of `Error`:

~~~js
throw new Error('Unable to load data');
~~~

`Error` objects provide `name`, `message`, and usually `stack`. Stack formatting is engine-dependent and not standardized for regex parsing. Do not use stack traces as stable identifiers across browsers.

## 2. Exception propagation through the call stack

### 2.1 try/catch catches errors in the wrapped synchronous flow

~~~js
function loadConfiguration() {
  throw new Error('Configuration file is invalid');
}

try {
  loadConfiguration();
  console.log('This line will not run');
} catch (error) {
  console.error('Failed to load configuration:', error.message);
}
~~~

When an exception occurs in a synchronous call inside `try`, it propagates up the stack frames until a matching `catch` is reached. After `catch` finishes, execution continues after the `try/catch` block.

### 2.2 try/catch does not catch errors occurring in another task

The following example fails to catch the timer error:

~~~js
try {
  setTimeout(() => {
    throw new Error('Error occurred later');
  }, 0);
} catch (error) {
  console.error('Cannot catch this timer error');
}
~~~

When `setTimeout` is called, the callback is only scheduled. The `try` block finishes before the callback runs. When the callback runs in a separate task, the original call stack no longer exists.

The correct approach is to place `try/catch` inside the callback:

~~~js
setTimeout(() => {
  try {
    runScheduledTask();
  } catch (error) {
    reportLocalFailure(error);
  }
}, 0);
~~~

If the callback is `async`, you must also handle rejection of the Promise returned by the `async` function.

### 2.3 Event listeners also create callback boundaries

~~~js
button.addEventListener('click', () => {
  throw new Error('Error in click handler');
});
~~~

A `try/catch` around listener registration does not wrap when the listener is invoked:

~~~js
try {
  button.addEventListener('click', () => {
    throw new Error('Not caught here');
  });
} catch (error) {
  // Does not catch exceptions thrown on future clicks.
}
~~~

Place `catch` inside the callback when local recovery is needed. If the error goes unhandled, the browser can fire a global `error` event for that synchronous exception.

### 2.4 No single try/catch wraps the entire page lifecycle

A web application has multiple execution boundaries: scripts, timers, event listeners, Promise microtasks, Workers, and Service Workers. Each boundary needs error handling in the right place.

Global handlers help observe errors that escape, but they cannot restore an already-terminated call stack to its pre-error state. Never design an application assuming a `catch` at the top of a file will catch all future errors.

## 3. Promise rejections and async/await

### 3.1 throw inside a Promise callback becomes a rejection

~~~js
Promise.resolve()
  .then(() => {
    throw new Error('Error in then callback');
  })
  .catch(error => {
    console.error('Handled rejection:', error.message);
  });
~~~

Promise chains convert exceptions in callbacks into rejections of the next Promise. `catch` can handle that rejection. The value returned by `catch` determines the state of the new Promise.

### 3.2 Forgetting catch creates an unhandled rejection

~~~js
function loadData() {
  return fetch('/api/data');
}

loadData().then(response => {
  if (!response.ok) {
    throw new Error('HTTP ' + response.status);
  }

  return response.json();
});
~~~

This snippet neither stores the final Promise nor attaches a rejection handler. If `fetch` rejects, `response.json()` rejects, or the callback throws, the final Promise can become an unhandled rejection.

Proper handling:

~~~js
loadData()
  .then(response => {
    if (!response.ok) {
      throw new Error('HTTP ' + response.status);
    }

    return response.json();
  })
  .catch(error => {
    showLoadFailure();
    reportLocalFailure(error);
  });
~~~

`catch` should be placed at the boundary where the application knows what state to display. Do not add an empty `catch` just to silence warnings.

### 3.3 async functions always return a Promise

~~~js
async function refreshProfile() {
  throw new Error('Unable to refresh profile');
}

const result = refreshProfile();
console.log(result instanceof Promise); // true
~~~

An exception inside an `async` function becomes a rejection of the returned Promise. Therefore, callers must `await` inside `try/catch` or attach `.catch()` to the Promise.

~~~js
try {
  await refreshProfile();
} catch (error) {
  showRefreshError(error);
}
~~~

### 3.4 await rethrows rejections at the await expression

~~~js
async function loadProfile() {
  try {
    const response = await fetch('/api/profile');

    if (!response.ok) {
      throw new Error('HTTP ' + response.status);
    }

    return await response.json();
  } catch (error) {
    console.error('loadProfile failed:', error);
    throw error;
  }
}
~~~

`await` pauses the `async` function until the Promise settles. If the Promise rejects, the rejection is rethrown as an exception at the `await` expression. A `try/catch` wrapping `await` can catch it.

If `catch` logs and does not rethrow, the caller receives a fulfilled result with the return value of `catch`, usually `undefined`. Only do this when that fallback is intentional.

### 3.5 async event listeners can create unhandled rejections

DOM `EventTarget` does not wait for Promises returned by `async` callbacks. For example:

~~~js
button.addEventListener('click', async () => {
  await saveSettings();
});
~~~

If `saveSettings()` rejects, the Promise returned by the callback is ignored by `EventTarget`. The rejection can become an `unhandledrejection`.

Proper handling:

~~~js
button.addEventListener('click', async () => {
  try {
    await saveSettings();
    showSaved();
  } catch (error) {
    showSaveFailure();
    reportLocalFailure(error);
  }
});
~~~

Or use a synchronous callback and handle the Promise explicitly:

~~~js
button.addEventListener('click', () => {
  void saveSettings().catch(error => {
    showSaveFailure();
    reportLocalFailure(error);
  });
});
~~~

`void` does not handle rejections. It only ignores the return value syntactically; `catch` is what handles the error.

### 3.6 catch can also create a new rejection

~~~js
const next = loadData().catch(error => {
  throw new Error('Unable to recover data', { cause: error });
});
~~~

`catch` returns a new Promise. If the `catch` callback throws or returns a rejected Promise, the new Promise also rejects. If `next` is not further handled, you can create a new unhandled rejection even though the original Promise had a `catch`.

When translating errors across layers, preserve `cause` when helpful and ensure the new Promise is handled by a caller.

### 3.7 Promise.all and Promise.allSettled

`Promise.all` rejects as soon as any input rejects. The remaining Promises continue executing; `Promise.all` does not automatically cancel them.

~~~js
try {
  const [profile, settings] = await Promise.all([
    loadProfile(),
    loadSettings()
  ]);
} catch (error) {
  showPageLoadFailure();
}
~~~

Use `Promise.all` when every result is required. Use `Promise.allSettled` when collecting the status of independent tasks:

~~~js
const results = await Promise.allSettled([
  loadProfile(),
  loadRecommendations(),
  loadNotifications()
]);

for (const result of results) {
  if (result.status === 'rejected') {
    reportLocalFailure(result.reason);
  }
}
~~~

`allSettled` does not automatically report errors. The application must inspect each rejected result and decide how to handle it.

## 4. finally and preserving original errors

### 4.1 Use finally for cleanup

`finally` runs after `try/catch` regardless of whether the operation succeeded or failed:

~~~js
setLoading(true);

try {
  await saveDocument();
} catch (error) {
  showSaveFailure();
  throw error;
} finally {
  setLoading(false);
}
~~~

This is the right place to release locks, hide spinners, remove temporary listeners, or return resources.

### 4.2 Do not return in finally when preserving results

~~~js
function riskyOperation() {
  try {
    throw new Error('Original error');
  } finally {
    return 'success';
  }
}
~~~

A `return` inside `finally` can override a previous exception or return value. Similarly, throwing a new error in `finally` can mask the original error. Generally, `finally` should only perform cleanup and not return or throw unless explicitly designed to do so.

### 4.3 Wrap errors while preserving cause

~~~js
async function loadInvoice(id) {
  try {
    return await fetchInvoice(id);
  } catch (cause) {
    throw new Error('Unable to load invoice', { cause });
  }
}
~~~

`cause` preserves the relationship between a business error and a lower-level error. Do not send the entire `cause` chain into telemetry if it may contain URLs, request data, or sensitive information. Normalize and scrub before sending.

## 5. Global error event on Window

### 5.1 Catching unhandled exceptions

`Window` fires an `error` event when certain errors in a script execution context go unhandled. You can listen with `addEventListener`:

~~~js
window.addEventListener('error', event => {
  console.error('Uncaught exception', {
    message: event.message,
    filename: event.filename,
    line: event.lineno,
    column: event.colno,
    error: event.error
  });
});
~~~

For `ErrorEvent`, useful fields include:

| Field | Meaning |
|---|---|
| `message` | Error message if the browser can provide it |
| `filename` | Source script URL |
| `lineno` | Source line |
| `colno` | Source column |
| `error` | `Error` value or error object if exposed |

Fields may be empty or lack details, especially for cross-origin errors. Stack traces and `Error` objects also depend on the browser.

### 5.2 window.onerror is a legacy API

You can use the property:

~~~js
window.onerror = function (message, source, line, column, error) {
  console.error('Uncaught:', message, source, line, column, error);
};
~~~

`window.onerror` has a special signature and different return-value behavior compared to standard event listeners. Returning `true` can prevent the browser from logging the default message to the Console. That neither fixes the error nor recovers the application.

Prefer `addEventListener('error', ...)` because the API is cleaner and allows registering multiple listeners. Do not install both mechanisms simultaneously without deduplication logic to avoid duplicate reports.

### 5.3 ErrorEvent differs from resource load errors

A script or image failing to load also fires an event named `error`, but that event is typically a plain `Event` on the element rather than an `ErrorEvent` containing a message/stack.

Resource error events do not bubble like ordinary events. To observe them centrally, use the capture phase:

~~~js
window.addEventListener('error', event => {
  if (event instanceof ErrorEvent) {
    console.error('Script exception:', event.message);
    return;
  }

  const target = event.target;

  if (target && target !== window) {
    console.warn('Resource load failed:', {
      tag: target.tagName,
      url: target.currentSrc || target.src || target.href
    });
  }
}, true);
~~~

A capture listener can see resource element errors as the event travels down the capture path. Classify by event and target; do not read `event.message` for an image load failure expecting detailed DNS or HTTP causes.

### 5.4 Resource errors do not provide full root causes

An `img` `error` event only indicates the resource failed to load or decode as expected by the browser. It does not necessarily provide HTTP status, response body, or network cause. Use the Network panel and server logs to investigate details.

If a script fails to load, inspect URL, MIME type, CSP, CORS, integrity, and response status. Do not automatically retry indefinitely, as doing so can cause repeated load or mask configuration issues.

## 6. Promise rejection events

### 6.1 unhandledrejection

`Window` fires `unhandledrejection` when a Promise is rejected without a rejection handler at the time the browser checks its state:

~~~js
window.addEventListener('unhandledrejection', event => {
  console.error('Unhandled Promise rejection:', event.reason);
});
~~~

`event` is a `PromiseRejectionEvent` with two important properties:

- `event.promise`: the rejected Promise.
- `event.reason`: the value passed to `reject()` or thrown in the Promise chain.

`reason` does not have to be an `Error`. It can be a string, number, object, `null`, or any JavaScript value.

### 6.2 Browsers check unhandled state per event loop timing

A Promise rejection can be handled within the same microtask turn before the browser dispatches `unhandledrejection`. Therefore, do not rely on a fixed delay like a specific number of milliseconds to determine which Promises are considered unhandled.

The key is attaching handlers directly to Promise chains or using `await` inside `try/catch`, rather than relying on global events.

### 6.3 rejectionhandled

An initially unhandled rejection may be handled later. When the browser has already fired `unhandledrejection` and a handler is later attached, `rejectionhandled` can fire:

~~~js
window.addEventListener('rejectionhandled', event => {
  console.info('Promise handled late:', event.promise);
});
~~~

Example:

~~~js
const pendingFailure = Promise.reject(new Error('Demo late handler'));

setTimeout(() => {
  pendingFailure.catch(() => {
    console.info('Late handler attached');
  });
}, 100);
~~~

The browser can fire `unhandledrejection` first, then `rejectionhandled` later. This is useful information for telemetry: initial errors can be marked as late-handled rather than still unhandled.

Do not intentionally create Promise rejections in production just to test telemetry. Use a separate lab or test.

### 6.4 preventDefault is not handling a rejection

The `unhandledrejection` event is cancelable. Calling `event.preventDefault()` can suppress default browser behavior such as logging a warning to the Console:

~~~js
window.addEventListener('unhandledrejection', event => {
  event.preventDefault();
});
~~~

Do not do this just to keep the Console cleaner. `preventDefault` does not fulfill the Promise, does not recover the application, and does not replace `catch`. Only cancel the event if your reporting system intends to do so and you still ensure the error is recorded appropriately.

### 6.5 Promises from cross-origin scripts have reporting limits

Browsers may refrain from firing `unhandledrejection` for rejections originating in cross-origin scripts because the event could leak cross-origin data. Do not assume global handlers observe every Promise rejection from all scripts.

For third-party scripts, configure CORS appropriately if stack/error details are needed, use the `crossorigin` attribute when appropriate, and coordinate with the provider. Do not weaken security boundaries just to obtain more error details.

## 7. Errors from cross-origin scripts

### 7.1 Why you only see "Script error."

When a classic script is loaded from another origin without CORS enabled, the browser may hide error details to prevent leaking data from cross-origin scripts. Global `error` events may provide only a generic message like `Script error.` without filename, line, column, or an `Error` object.

### 7.2 Enable CORS for scripts when stacks are needed

Page:

~~~html
<script
  src="https://cdn.example.net/app.js"
  crossorigin="anonymous"></script>
~~~

The CDN server must return CORS headers for the application's origin, for example:

~~~http
Access-Control-Allow-Origin: https://app.example.com
~~~

For public resources, a wildcard may be used under appropriate policy. If the script requires credentials, use the corresponding credentialed mode and configure a specific origin; never use a wildcard with credentialed CORS.

Module scripts always use CORS when loading the module graph. Cross-origin module scripts require the server to allow CORS in order to load.

### 7.3 Do not widen CORS just to improve logs

CORS grants permission to read responses from another origin. Only grant it to trusted origins and necessary resources. Opening `Access-Control-Allow-Origin` to all origins just to get stack traces can unnecessarily expand data access.

### 7.4 Source maps and production stack traces

Bundled/minified code makes stack traces hard to read. Source maps map positions in the bundle back to original source files. When releasing:

- Keep source maps private in the error monitoring system if you do not want them public.
- Protect access to source maps and build artifacts.
- Do not embed secrets, tokens, or environment data inside source maps.
- Store release/build identifiers to map against the exact version.
- Do not assume stack lines/columns are always identical across browsers.

## 8. Errors in Web Workers

### 8.1 Workers have their own global scope

Dedicated Workers do not run in `window`. Code inside a worker cannot access `window` or `document`. Errors thrown inside a worker must be observed from the `Worker` object on the page side:

~~~js
const worker = new Worker('/worker.js');

worker.addEventListener('error', event => {
  console.error('Worker error:', {
    message: event.message,
    filename: event.filename,
    line: event.lineno,
    column: event.colno
  });
});

worker.addEventListener('messageerror', event => {
  console.error('Failed to deserialize message from worker:', event);
});
~~~

`error` reflects execution errors inside the worker. `messageerror` reflects message deserialization failures. These two have different causes and handling approaches.

### 8.2 Promise rejections in Workers

Workers have their own global event context. To observe unhandled rejections inside a worker, register a listener in the worker and forward a normalized report to the page via `postMessage`:

~~~js
self.addEventListener('unhandledrejection', event => {
  self.postMessage({
    type: 'worker-unhandled-rejection',
    reason: event.reason instanceof Error
      ? {
          name: event.reason.name,
          message: event.reason.message
        }
      : {
          kind: typeof event.reason
        }
  });
});
~~~

The page side must validate the schema and message source before using the data:

~~~js
worker.addEventListener('message', event => {
  const data = event.data;

  if (
    data === null ||
    typeof data !== 'object' ||
    data.type !== 'worker-unhandled-rejection'
  ) {
    return;
  }

  reportWorkerFailure(data);
});
~~~

Do not send entire error objects or arbitrary data from a worker to the UI. Only forward allowlisted fields within size limits.

### 8.3 Service Workers have separate tools and lifecycles

Service Workers have their own global scope and lifecycle. Their logs may appear in DevTools Application/Service Workers or equivalent tools. A worker can be stopped by the browser when idle; do not rely on global variables to maintain long-lived report queues.

If telemetry must be sent from a Service Worker, use appropriate durable temporary storage and bounded retries. Do not assume an in-flight report `fetch` is guaranteed to complete after the worker terminates.

## 9. Distinguishing JavaScript errors from other report types

### 9.1 CSP violations are not unhandled exceptions

Content Security Policy can fire a `securitypolicyviolation` event when the browser blocks an action violating the policy:

~~~js
document.addEventListener('securitypolicyviolation', event => {
  console.warn('CSP violation:', {
    directive: event.violatedDirective,
    blockedURI: event.blockedURI,
    sourceFile: event.sourceFile,
    lineNumber: event.lineNumber
  });
});
~~~

This is a separate security event, not a JavaScript exception. A CSP violation can occur without the application throwing a JavaScript error. Conversely, an exception does not necessarily relate to CSP.

CSP can send reports via the Reporting API or `report-uri` depending on the mechanism. Categorize telemetry separately so runtime errors are not mixed with policy violations.

### 9.2 Network errors, HTTP errors, and resource errors

- `fetch` reject: may be caused by network, CORS, abort, or request error.
- HTTP 404/500: `fetch` usually resolves a `Response`; code must inspect status.
- `img` error: indicates resource load/decode failed, does not automatically provide full HTTP details.
- `script` error: may be caused by load failure, MIME, CSP, integrity, or execution error; inspect event and Network.
- `unhandledrejection`: Promise rejected without a handler at the right time.
- `error` event: uncaught synchronous exception or resource load failure depending on target.

### 9.3 Business errors are not always exceptions

An API may return 200 with a payload indicating a validation failure. An operation may be canceled by the user. Such cases should be represented as typed business outcomes, without necessarily throwing exceptions.

Reserve exceptions for genuinely abnormal situations or when the current flow cannot proceed. Do not use global error reporting as a tracking system for normal business states.

## 10. Designing a secure error reporting pipeline

### 10.1 Handle close to the source first

Priority order:

1. Catch where state can be recovered and appropriate UX shown.
2. Attach safe context such as feature, operation, and release ID.
3. Send a normalized report if the error warrants investigation.
4. Use global handlers as a final observation layer for missed errors.

Global handlers do not know which operation to retry, whether to roll back data, or what step the user is on. Only business components have that information.

### 10.2 Normalizing Errors and rejection reasons

Never assume `event.reason` is always an `Error`. Also avoid using `JSON.stringify(error)` to serialize `Error` objects because important properties like `message` and `stack` are typically non-enumerable.

A minimal normalizer:

~~~js
function safeText(value, maxLength = 300) {
  if (typeof value === 'string') {
    return value.slice(0, maxLength);
  }

  if (
    typeof value === 'number' ||
    typeof value === 'boolean' ||
    typeof value === 'bigint'
  ) {
    return String(value).slice(0, maxLength);
  }

  if (value === null) return 'null';
  if (value === undefined) return 'undefined';

  return '[non-primitive value]';
}

function normalizeReason(reason) {
  try {
    if (reason instanceof Error) {
      return {
        name: safeText(reason.name, 80),
        message: safeText(reason.message, 500),
        stack: typeof reason.stack === 'string'
          ? reason.stack.split('\n').slice(0, 8).join('\n').slice(0, 2000)
          : null
      };
    }
  } catch {
    // Object may have a getter or proxy that throws when reading properties.
  }

  return {
    name: typeof reason,
    message: safeText(reason, 300),
    stack: null
  };
}
~~~

Normalizers should not recursively traverse arbitrary objects. Proxies, getters, circular references, and host objects can cause serialization to fail or trigger side effects.

### 10.3 Scrubbing sensitive data before sending

Do not send by default:

- Cookies, `Authorization` headers, access tokens, or refresh tokens.
- Passwords, OTPs, recovery codes, or form contents.
- Full request/response bodies.
- Query strings that may contain tokens or emails.
- Full `localStorage`, `sessionStorage`, or `IndexedDB` dumps.
- User HTML content or personal data not needed for diagnosis.

URLs can contain emails, order IDs, tokens, or identifiers. Strip query/hash and consider removing sensitive path segments as well. Messages and stack traces can also contain application-attached data; no generic regex guarantees complete redaction.

### 10.4 Limiting size and frequency

A recurring error in a loop or a multiply-registered event listener can generate thousands of reports. The pipeline should:

- Limit report count per session and per error type.
- Group identical errors by release, message, and location.
- Truncate messages/stacks and field counts.
- Rate-limit server-side by IP/session and endpoint.
- Cap request body size.
- Sample common errors.
- Avoid infinite retries when the reporting endpoint fails.

Telemetry must not cause additional application errors or generate more load than the original failure.

### 10.5 Sending reports with fetch keepalive

~~~js
function sendErrorReport(record) {
  const body = JSON.stringify(record);

  if (new TextEncoder().encode(body).byteLength > 12000) {
    return Promise.resolve(false);
  }

  return fetch('/report', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    },
    credentials: 'omit',
    keepalive: true,
    body
  }).then(() => true).catch(() => false);
}
~~~

`keepalive` allows requests to continue across certain page-lifecycle exits, but does not guarantee the server will always receive the report. Pending data caps and browser policies apply. Treat it as a best-effort transport, not a durable queue.

`navigator.sendBeacon()` is also suitable for small telemetry payloads when leaving a page. Beacons do not provide a response for the application to confirm server storage. The endpoint must accept the body format sent by the client and validate content like any untrusted input.

### 10.6 The report endpoint is also untrusted input

The server receiving reports must:

- Accept only defined methods and content types.
- Limit body size before parsing.
- Validate schema and per-field length.
- Never render messages/stacks as HTML in dashboards.
- Rate-limit and prevent spam.
- Never log cookies or authentication headers.
- Handle origin/CSRF according to the endpoint's architecture.
- Apply appropriate retention and access controls.
- Never use report data in shell commands, SQL, or file paths.

A client can fabricate fake reports. Never use browser-side telemetry as sole proof of a security event or for authorization decisions.

## 11. Practice: catching errors and sending reports with Node.js

This lab runs a page at `localhost:3000`. The browser triggers intentional errors, global handlers classify them, and then send small JSON payloads to `/report`. The server caps body size, rate, and logged fields in the terminal.

Lab scenarios:

- Synchronous exception in an event handler.
- Exception in a timer callback.
- Unhandled Promise rejection.
- Rejection from an `async` event listener.
- Immediately handled Promise.
- Late-handled Promise.
- Image load error.
- Error in a Dedicated Worker.
- Unhandled rejection forwarded from a Worker to the page.

The lab uses only demo messages. Do not send cookies, tokens, or user data.

### 11.1 Directory structure

~~~text
unhandled-exception-lab/
  server.mjs
  public/
    index.html
    app.js
    worker.js
~~~

### 11.2 Create server.mjs

~~~js
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';

const appOrigin = 'http://localhost:3000';
const publicRoot = new URL('./public/', import.meta.url);
const maxBodyBytes = 16 * 1024;
const rateBuckets = new Map();

const files = new Map([
  ['/', ['index.html', 'text/html; charset=utf-8']],
  ['/app.js', ['app.js', 'text/javascript; charset=utf-8']],
  ['/worker.js', ['worker.js', 'text/javascript; charset=utf-8']]
]);

function isRateLimited(ip) {
  const now = Date.now();
  const current = rateBuckets.get(ip);

  if (!current || now - current.startedAt > 60000) {
    rateBuckets.set(ip, { startedAt: now, count: 1 });
    return false;
  }

  current.count += 1;
  return current.count > 30;
}

function sendJson(res, status, data) {
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
    'X-Content-Type-Options': 'nosniff'
  });
  res.end(JSON.stringify(data));
}

const server = createServer(async (req, res) => {
  const url = new URL(req.url || '/', appOrigin);

  if (url.pathname === '/report') {
    if (req.method !== 'POST') {
      res.writeHead(405, { 'Allow': 'POST' });
      return res.end();
    }

    if (req.headers.origin && req.headers.origin !== appOrigin) {
      return sendJson(res, 403, { error: 'Origin not allowed' });
    }

    if (!String(req.headers['content-type'] || '')
      .toLowerCase()
      .startsWith('application/json')) {
      return sendJson(res, 415, { error: 'JSON required' });
    }

    const ip = req.socket.remoteAddress || 'unknown';

    if (isRateLimited(ip)) {
      return sendJson(res, 429, { error: 'Rate limited' });
    }

    const chunks = [];
    let size = 0;
    let tooLarge = false;

    req.on('data', chunk => {
      size += chunk.length;

      if (size > maxBodyBytes) {
        tooLarge = true;
        return;
      }

      if (!tooLarge) chunks.push(chunk);
    });

    req.on('end', () => {
      if (tooLarge) {
        return sendJson(res, 413, { error: 'Report too large' });
      }

      let parsed;

      try {
        parsed = JSON.parse(Buffer.concat(chunks).toString('utf8'));
      } catch {
        return sendJson(res, 400, { error: 'Invalid JSON' });
      }

      if (
        parsed === null ||
        typeof parsed !== 'object' ||
        Array.isArray(parsed)
      ) {
        return sendJson(res, 400, { error: 'Invalid report shape' });
      }

      const allowedKinds = new Set([
        'uncaught-exception',
        'unhandled-rejection',
        'rejection-handled-late',
        'resource-load-error',
        'worker-error',
        'worker-unhandled-rejection'
      ]);

      if (
        typeof parsed.kind !== 'string' ||
        !allowedKinds.has(parsed.kind)
      ) {
        return sendJson(res, 400, { error: 'Invalid report kind' });
      }

      const safeRecord = {
        kind: parsed.kind,
        at: typeof parsed.at === 'string'
          ? parsed.at.slice(0, 40)
          : null,
        message: typeof parsed.message === 'string'
          ? parsed.message.slice(0, 500)
          : null,
        name: typeof parsed.name === 'string'
          ? parsed.name.slice(0, 80)
          : null,
        source: typeof parsed.source === 'string'
          ? parsed.source.slice(0, 300)
          : null,
        line: Number.isInteger(parsed.line)
          ? parsed.line
          : null,
        column: Number.isInteger(parsed.column)
          ? parsed.column
          : null,
        promiseId: typeof parsed.promiseId === 'string'
          ? parsed.promiseId.slice(0, 40)
          : null
      };

      console.log('[error-report]', JSON.stringify(safeRecord));
      return sendJson(res, 202, { accepted: true });
    });

    return;
  }

  if (req.method !== 'GET' && req.method !== 'HEAD') {
    res.writeHead(405, { 'Allow': 'GET, HEAD' });
    return res.end();
  }

  if (url.pathname === '/missing-image.png') {
    res.writeHead(404, {
      'Content-Type': 'text/plain; charset=utf-8',
      'Cache-Control': 'no-store',
      'X-Content-Type-Options': 'nosniff'
    });
    return res.end('Image not found');
  }

  const entry = files.get(url.pathname);

  if (!entry) {
    return sendJson(res, 404, { error: 'Not found' });
  }

  try {
    const body = await readFile(new URL(entry[0], publicRoot));

    res.writeHead(200, {
      'Content-Type': entry[1],
      'Cache-Control': 'no-store',
      'X-Content-Type-Options': 'nosniff',
      'Content-Security-Policy':
        "default-src 'self'; script-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    });

    if (req.method === 'HEAD') return res.end();
    return res.end(body);
  } catch {
    return sendJson(res, 500, { error: 'Cannot read lab file' });
  }
});

server.listen(3000, 'localhost', () => {
  console.log('Unhandled exception lab: http://localhost:3000');
});
~~~

### 11.3 Create public/index.html

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Unhandled exception lab</title>
  <script src="/app.js" defer></script>
</head>
<body>
  <main>
    <h1>Unhandled exception lab</h1>
    <p id="status" role="status">Initializing...</p>

    <section>
      <h2>Synchronous exceptions and callbacks</h2>
      <button id="sync-error" type="button">Throw in click handler</button>
      <button id="timer-error" type="button">Throw in setTimeout</button>
      <button id="resource-error" type="button">Load nonexistent image</button>
    </section>

    <section>
      <h2>Promise rejections</h2>
      <button id="unhandled" type="button">Promise reject without catch</button>
      <button id="async-handler" type="button">Async event handler reject</button>
      <button id="handled" type="button">Promise reject with catch</button>
      <button id="late-handler" type="button">Attach catch late</button>
    </section>

    <section>
      <h2>Dedicated Worker</h2>
      <button id="worker-error" type="button">Throw in Worker</button>
      <button id="worker-rejection" type="button">Unhandled rejection in Worker</button>
    </section>

    <section>
      <h2>Recent reports</h2>
      <pre id="reports">No reports yet.</pre>
    </section>
  </main>
</body>
</html>
~~~

### 11.4 Create public/app.js

~~~js
const statusElement = document.querySelector('#status');
const reportsElement = document.querySelector('#reports');
const recentReports = [];
const promiseIds = new WeakMap();
let nextPromiseId = 1;

function safeText(value, maxLength = 300) {
  if (typeof value === 'string') {
    return value.slice(0, maxLength);
  }

  if (
    typeof value === 'number' ||
    typeof value === 'boolean' ||
    typeof value === 'bigint'
  ) {
    return String(value).slice(0, maxLength);
  }

  if (value === null) return 'null';
  if (value === undefined) return 'undefined';

  return '[non-primitive value]';
}

function safeUrl(raw) {
  if (typeof raw !== 'string' || raw.length === 0) return null;

  try {
    const url = new URL(raw, location.href);
    return url.origin + url.pathname;
  } catch {
    return null;
  }
}

function normalizeReason(reason) {
  try {
    if (reason instanceof Error) {
      return {
        name: safeText(reason.name, 80),
        message: safeText(reason.message, 500),
        stack: typeof reason.stack === 'string'
          ? reason.stack.split('\n').slice(0, 6).join('\n').slice(0, 1200)
          : null
      };
    }
  } catch {
    // Ignore Error objects with unusual getters or proxies.
  }

  return {
    name: typeof reason,
    message: safeText(reason, 300),
    stack: null
  };
}

function getPromiseId(promise) {
  let id = promiseIds.get(promise);

  if (!id) {
    id = 'p' + nextPromiseId++;
    promiseIds.set(promise, id);
  }

  return id;
}

function showReport(record) {
  recentReports.unshift(record);

  if (recentReports.length > 12) {
    recentReports.length = 12;
  }

  reportsElement.textContent = JSON.stringify(recentReports, null, 2);
}

function sendReport(input) {
  const record = {
    at: new Date().toISOString(),
    ...input
  };

  showReport(record);

  const body = JSON.stringify(record);

  if (body.length > 6000) return;

  void fetch('/report', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'omit',
    keepalive: true,
    body
  }).then(response => {
    if (!response.ok) {
      console.warn('Report endpoint rejected:', response.status);
    }
  }).catch(() => {
    console.warn('Unable to send error report.');
  });
}

window.addEventListener('error', event => {
  if (event instanceof ErrorEvent) {
    const normalized = normalizeReason(event.error);

    sendReport({
      kind: 'uncaught-exception',
      name: normalized.name,
      message: safeText(event.message || normalized.message, 500),
      source: safeUrl(event.filename),
      line: Number.isInteger(event.lineno) ? event.lineno : null,
      column: Number.isInteger(event.colno) ? event.colno : null
    });

    return;
  }

  const target = event.target;

  if (target && target !== window) {
    sendReport({
      kind: 'resource-load-error',
      name: safeText(target.tagName, 40),
      message: 'Resource failed to load',
      source: safeUrl(
        target.currentSrc || target.src || target.href || ''
      )
    });
  }
}, true);

window.addEventListener('unhandledrejection', event => {
  const normalized = normalizeReason(event.reason);

  sendReport({
    kind: 'unhandled-rejection',
    promiseId: getPromiseId(event.promise),
    name: normalized.name,
    message: normalized.message
  });
});

window.addEventListener('rejectionhandled', event => {
  const normalized = normalizeReason(event.reason);

  sendReport({
    kind: 'rejection-handled-late',
    promiseId: getPromiseId(event.promise),
    name: normalized.name,
    message: normalized.message
  });
});

document.querySelector('#sync-error').addEventListener('click', () => {
  throw new Error('Demo: synchronous click handler failed');
});

document.querySelector('#timer-error').addEventListener('click', () => {
  setTimeout(() => {
    throw new Error('Demo: timer callback failed');
  }, 0);
});

document.querySelector('#resource-error').addEventListener('click', () => {
  const image = document.createElement('img');
  image.alt = 'Missing image demo';
  image.src = '/missing-image.png';
  document.body.append(image);
});

document.querySelector('#unhandled').addEventListener('click', () => {
  Promise.reject(new Error('Demo: unhandled Promise rejection'));
});

document.querySelector('#async-handler').addEventListener('click', async () => {
  await Promise.reject(new Error('Demo: async event listener rejection'));
});

document.querySelector('#handled').addEventListener('click', () => {
  Promise.reject(new Error('Demo: handled rejection')).catch(error => {
    statusElement.textContent =
      'Handled locally: ' + safeText(error.message, 200);
  });
});

document.querySelector('#late-handler').addEventListener('click', () => {
  const failure = Promise.reject(new Error('Demo: late handler'));

  setTimeout(() => {
    failure.catch(() => {
      statusElement.textContent = 'Attached catch after rejection occurred.';
    });
  }, 150);
});

const worker = new Worker('/worker.js');

worker.addEventListener('error', event => {
  sendReport({
    kind: 'worker-error',
    message: safeText(event.message || 'Worker execution failed', 500),
    source: safeUrl(event.filename),
    line: Number.isInteger(event.lineno) ? event.lineno : null,
    column: Number.isInteger(event.colno) ? event.colno : null
  });
});

worker.addEventListener('messageerror', () => {
  statusElement.textContent = 'Unable to deserialize message from Worker.';
});

worker.addEventListener('message', event => {
  const data = event.data;

  if (
    data === null ||
    typeof data !== 'object' ||
    Array.isArray(data) ||
    data.type !== 'worker-unhandled-rejection'
  ) {
    return;
  }

  sendReport({
    kind: 'worker-unhandled-rejection',
    name: safeText(data.name, 80),
    message: safeText(data.message, 300)
  });
});

document.querySelector('#worker-error').addEventListener('click', () => {
  worker.postMessage({ type: 'throw' });
});

document.querySelector('#worker-rejection').addEventListener('click', () => {
  worker.postMessage({ type: 'reject' });
});

statusElement.textContent = 'Global error listeners are ready.';
~~~

### 11.5 Create public/worker.js

~~~js
self.addEventListener('unhandledrejection', event => {
  const reason = event.reason;
  let name = typeof reason;
  let message = '[non-Error rejection]';

  try {
    if (reason instanceof Error) {
      name = reason.name;
      message = reason.message;
    }
  } catch {
    message = '[unreadable rejection reason]';
  }

  self.postMessage({
    type: 'worker-unhandled-rejection',
    name: String(name).slice(0, 80),
    message: String(message).slice(0, 300)
  });
});

self.addEventListener('message', event => {
  const data = event.data;

  if (!data || typeof data !== 'object') return;

  if (data.type === 'throw') {
    setTimeout(() => {
      throw new Error('Demo: uncaught exception in Dedicated Worker');
    }, 0);
  }

  if (data.type === 'reject') {
    Promise.reject(new Error('Demo: unhandled rejection in Dedicated Worker'));
  }
});
~~~

### 11.6 Run the lab

From the `unhandled-exception-lab` directory:

~~~bash
node server.mjs
~~~

Open:

~~~text
http://localhost:3000
~~~

No external packages are required. Use `localhost` to obtain a secure context for browser APIs that require one. Open DevTools → Console and Network to observe events alongside POSTs to `/report`.

### 11.7 Test synchronous exceptions and timers

Click "Throw in click handler". The browser fires a global `error` event; the page adds a report with `kind` set to `uncaught-exception`.

Click "Throw in setTimeout". No `try/catch` around timer registration exists in the lab, so the error occurs when the callback runs and is observed by the global handler.

Open Console to see that the exception is still reported by the browser. A global handler does not make an exception handled by business logic.

### 11.8 Test Promise rejections

Click "Promise reject without catch". The browser fires `unhandledrejection` and the report contains a `promiseId`.

Click "Async event handler reject". DOM `EventTarget` does not wait for the Promise from an `async` callback, so the rejection can become unhandled.

Click "Promise reject with catch". No `unhandledrejection` fires because the Promise is handled in the chain. The page displays a local-handled message.

Click "Attach catch late". The browser can fire `unhandledrejection` first and `rejectionhandled` afterward. Correlate the two reports using the same `promiseId`.

### 11.9 Test resource loading errors

Click "Load nonexistent image". The image request returns 404 and triggers a resource `error` event. The handler uses the capture phase to observe events from elements.

Open Network to view the HTTP 404. This demonstrates that an `error` event on an element does not necessarily expose status or response body to the handler.

### 11.10 Test Worker errors

Click "Throw in Worker". The page receives an `error` event from the `Worker` object and sends a `worker-error` report.

Click "Unhandled rejection in Worker". The Worker listens for `unhandledrejection` itself and calls `postMessage` with normalized data to the page. The page validates the schema before sending the report.

A Worker has its own global scope; listeners on `window` do not directly catch internal Promise rejections inside the worker.

### 11.11 Verify the report endpoint

In the terminal running Node, observe the `[error-report]` lines. The server logs only allowlisted and truncated fields.

Try sending malformed JSON, methods other than POST, or an oversized body using a separate test tool. The endpoint returns 400, 405, or 413 depending on the case. Do not send secret data into the lab.

### 11.12 Stop the lab

Stop the server with Ctrl+C. Reloading the page after stopping the server will fail to send reports; this does not affect error-catching behavior in the current tab.

## 12. Diagnosing unhandled exception issues

| Symptom | Possible cause | Resolution |
|---|---|---|
| `try/catch` does not catch timer error | Callback runs after `try` finishes | Place `try/catch` inside the callback |
| `try/catch` does not catch rejection | Promise not awaited or missing `catch` | `await` inside `try/catch` or attach `catch` |
| `async` click handler creates `unhandledrejection` | `EventTarget` ignores returned Promise | Catch inside the handler |
| `catch` exists but still unhandled | New Promise from `catch/then` rejects | Track the entire chain and handle the final Promise |
| Global `error` misses Promise rejections | Listening to the wrong event | Register `unhandledrejection` |
| `unhandledrejection` has no stack | `reason` is not an `Error` or browser hides info | Normalize by type, check CORS for external scripts |
| Only `Script error.` appears | Cross-origin classic script lacks CORS | Use `crossorigin` and proper CORS headers if needed |
| Image error has no status | Resource error event does not expose HTTP details | Inspect Network/server logs |
| Worker fails but `window` misses it | Worker has separate global scope | Listen for `error`/`messageerror` on `Worker` and forward schema-validated reports |
| Reports sent multiple times | Multiple listeners, repeated errors, or same error in local/global handlers | Deduplicate by release/message/stack and correlation ID |
| Report endpoint receives no requests | CSP `connect-src`, network, unload, or endpoint failure | Inspect Network, CSP, and server |
| Server logs too many reports | Missing rate limit or recurring error | Sampling, grouping, rate limiting, and payload caps |
| Report contains token or email | Message/stack/URL contains sensitive data | Scrub before sending, allowlist fields, and strip queries |
| Global handler silences Console | `preventDefault` or `onerror` returning `true` | Suppress default behavior only when intentional |

## 13. Test matrix

| ID | Scenario | Result to verify |
|---|---|---|
| E01 | `throw` in function with `try/catch` | Local `catch` receives `Error` |
| E02 | `throw` in uncaught event callback | Global `error` event |
| E03 | `throw` in `setTimeout` callback | Global `error` event in callback task |
| E04 | `throw` in `Promise.then` | Next Promise rejects |
| E05 | Rejected Promise with immediate `catch` | Does not fire `unhandledrejection` |
| E06 | Rejected Promise without `catch` | Can fire `unhandledrejection` |
| E07 | Attach `catch` later | Can fire `rejectionhandled` |
| E08 | `async` event listener rejects | Rejection handled locally or becomes unhandled |
| E09 | `catch` callback throws | New Promise rejects |
| E10 | `finally` returns | Confirm it can override result/error; avoid in normal cleanup |
| E11 | Image 404 | Resource error event in capture phase |
| E12 | Cross-origin script without CORS | Error details may be masked |
| E13 | Cross-origin script with `crossorigin` and ACAO | Additional error details may be received |
| E14 | Worker throws | `Worker` object fires `error` |
| E15 | Worker Promise rejects | Worker listener forwards report via `postMessage` |
| E16 | Worker message fails schema | Page ignores message |
| E17 | `fetch` returns HTTP 404 | Promise resolves `Response`; code checks status |
| E18 | `fetch` rejected by CORS/network | Promise rejects |
| E19 | Report body too large | Server returns 413 |
| E20 | Report kind outside allowlist | Server returns 400 |
| E21 | Reports sent too frequently | Server returns 429 |
| E22 | Report URL contains sensitive query | Client strips query before sending |
| E23 | CSP blocks report connection | Network/Console shows `connect-src` violation |
| E24 | Multiple reports for same error | Grouping/sampling reduces duplicate records |

## 14. Self-check questions

**Q1.** What is an unhandled exception?

**Answer:** An exception that finds no matching handler in the current execution flow. The browser may report it via a global `error` event, but that does not automatically recover the application.

**Q2.** Why does a `try/catch` outside `setTimeout` fail to catch errors inside the callback?

**Answer:** The callback runs in a different task after the original `try/catch` block has finished. Place `catch` inside the callback or handle the Promise returned by the callback.

**Q3.** How does an `async` function represent errors?

**Answer:** An `async` function always returns a Promise. Exceptions inside the function become rejections of that Promise; callers must `await` inside `try/catch` or attach `catch`.

**Q4.** Why can an `async` event listener produce an `unhandledrejection`?

**Answer:** DOM `EventTarget` does not await the Promise returned by an `async` listener. Any unhandled rejection escapes to the global scope.

**Q5.** How do `error` and `unhandledrejection` differ?

**Answer:** `error` generally observes uncaught exceptions and certain resource errors; `unhandledrejection` observes Promise rejections lacking a handler at the appropriate time.

**Q6.** What does `rejectionhandled` mean?

**Answer:** A Promise previously reported as unhandled later had a rejection handler attached. The event helps telemetry identify late-handled errors.

**Q7.** Why is `event.reason` not always an `Error`?

**Answer:** A Promise can reject with any JavaScript value. Normalizers must safely handle primitives and untrusted objects.

**Q8.** Why should a global error handler not replace business `catch` blocks?

**Answer:** A global handler does not know how to recover state or appropriate UX. It is only a final observation layer and cannot undo operations that already occurred.

**Q9.** Why can a cross-origin script report only `Script error.`?

**Answer:** The browser masks error details to prevent cross-origin data leaks when a script is not loaded with appropriate CORS headers.

**Q10.** Why must error reports be rate-limited and scrubbed?

**Answer:** Messages, stacks, and URLs can contain secrets or personal data; recurring errors can generate high request volume. Allowlists, redaction, size limits, and rate limits are required.

## 15. Implementation checklist

### Handling errors at the source

- [ ] Use `Error` objects instead of throwing strings or arbitrary objects.
- [ ] Catch exceptions where state can be recovered.
- [ ] `await` Promises inside `try/catch` or attach `catch` to the final Promise.
- [ ] Handle rejections inside `async` event listeners.
- [ ] Do not use empty `catch` blocks to hide errors.
- [ ] Do not arbitrarily return/throw inside `finally`.
- [ ] Distinguish technical errors from business outcomes.

### Global events and execution contexts

- [ ] Register `window` `error` with `addEventListener`.
- [ ] Use capture phase when observing resource load errors.
- [ ] Register `unhandledrejection` and `rejectionhandled`.
- [ ] Do not assume global handlers observe all cross-origin scripts.
- [ ] Listen for `error` and `messageerror` on Workers.
- [ ] Forward worker rejections via schema-defined messages.
- [ ] Inspect the right frame/worker in DevTools.

### Reporting and privacy

- [ ] Normalize `Error` and non-`Error` rejection reasons.
- [ ] Do not blindly `JSON.stringify` `Error` or arbitrary objects.
- [ ] Strip tokens, cookies, passwords, OTPs, and form data.
- [ ] Redact query strings and sensitive identifiers in URLs/stacks.
- [ ] Cap message, stack, and payload sizes.
- [ ] Deduplicate, sample, and rate-limit.
- [ ] Treat `keepalive`/`sendBeacon` as best-effort, not guaranteed.
- [ ] Validate reports server-side and never render them as HTML.
- [ ] Do not use browser reports as a basis for authorization.
- [ ] Classify CSP violations, network errors, and business errors separately.

### Testing and operations

- [ ] Test synchronous throws, timers, Promise rejections, and `async` listeners.
- [ ] Test late handlers and `rejectionhandled`.
- [ ] Test resource errors and cross-origin scripts.
- [ ] Test Worker errors/rejections.
- [ ] Verify CSP `connect-src` for the report endpoint.
- [ ] Verify server body limits and rate limits.
- [ ] Maintain matching release IDs/source maps for production investigation.
- [ ] Monitor error rates and endpoint health without logging secrets.

**Key takeaway:** Global `error` events and `unhandledrejection` help detect errors that escape local handling. They are observation mechanisms, not recovery mechanisms. Handle Promises at the appropriate caller, keep Worker execution contexts distinct, classify resource and CSP errors separately, and send normalized, scrubbed, resource-bounded telemetry.

## References

- [WHATWG — HTML Standard: Runtime script errors](https://html.spec.whatwg.org/multipage/webappapis.html#runtime-script-errors)
- [WHATWG — HTML Standard: Unhandled promise rejections](https://html.spec.whatwg.org/multipage/webappapis.html#unhandled-promise-rejections)
- [MDN — Window: error event](https://developer.mozilla.org/en-US/docs/Web/API/Window/error_event)
- [MDN — Window: unhandledrejection event](https://developer.mozilla.org/en-US/docs/Web/API/Window/unhandledrejection_event)
- [MDN — Window: rejectionhandled event](https://developer.mozilla.org/en-US/docs/Web/API/Window/rejectionhandled_event)
- [MDN — PromiseRejectionEvent](https://developer.mozilla.org/en-US/docs/Web/API/PromiseRejectionEvent)
- [MDN — Error](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Error)
- [MDN — Promise](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise)
- [MDN — Worker: error event](https://developer.mozilla.org/en-US/docs/Web/API/Worker/error_event)
- [MDN — WorkerGlobalScope: unhandledrejection event](https://developer.mozilla.org/en-US/docs/Web/API/WorkerGlobalScope/unhandledrejection_event)
- [MDN — Window: securitypolicyviolation event](https://developer.mozilla.org/en-US/docs/Web/API/Document/securitypolicyviolation_event)
