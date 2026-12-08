# Abort Request

> **Chapter:** Fetch and XMLHttpRequest  
> **Topic:** Abort request  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzing security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms. Practicing defense against XSS, CSRF, and clickjacking with CSP, Trusted Types, security headers, and verifying real-world behavior.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why applications need to abort requests when users change their mind, leave a screen, or requests exceed wait times.
2. Use `AbortController` and `AbortSignal` to cancel one or multiple Fetch requests.
3. Distinguish aborting a request before receiving the response from aborting while reading the response body.
4. Combine manual cancellation, timeouts, and multiple abort conditions using `AbortSignal.timeout()` and `AbortSignal.any()`.
5. Use `XMLHttpRequest.abort()` and integrate XHR with `AbortSignal`.
6. Manage race conditions, stale requests, and cleanup when a component or page unmounts.
7. Understand the limitations of client-side cancellation regarding work already running on the server.
8. Test abort behavior using DevTools and a local Node.js lab.

## 1. What is aborting a request?

An asynchronous request can take time due to slow networks, busy servers, large responses, or a user leaving the loading feature. If the result is no longer needed, the application should stop waiting for and processing that response.

Common scenarios:

- A user enters a new search keyword while the previous search request is still running.
- A user navigates to another page or closes a dialog while data is loading.
- A screen issues multiple child requests; a single cancellation action should terminate the whole group.
- A request exceeds the wait time acceptable to the UI.
- An older request returns after a newer request and risks overwriting newer data.
- The application is reading a streaming response body, but the user no longer needs the remaining data.

Browsers provide `AbortController` and `AbortSignal` to pass cancellation signals to supporting APIs. `fetch()` accepts `signal` in its options. When the controller aborts, Fetch stops waiting for the response or reading the body, and the associated Promise rejects.

Request cancellation is part of task lifecycle management. It reduces unnecessary work on the client, frees resources, and avoids updating the UI with stale data.

## 2. `AbortController` and `AbortSignal`

`AbortController` is the object the application uses to emit a cancellation signal. `controller.signal` is the `AbortSignal` object passed to APIs that support cancellation.

```js
const controller = new AbortController();
const signal = controller.signal;

fetch('/api/products', { signal });

// When the request is no longer needed:
controller.abort();
```

Roles of each component:

| Component | Role |
|---|---|
| `AbortController` | Object on which the application calls `abort()` to trigger the signal |
| `AbortSignal` | Read-only signal received by the API; exposes `aborted`, `reason`, and the `abort` event |
| `controller.abort()` | Marks the signal as aborted and notifies consumers |
| `signal.aborted` | Indicates whether the signal has been aborted |
| `signal.reason` | Cancellation reason; default is typically a `DOMException` named `AbortError` |

### 2.1. Aborting a basic Fetch

```js
const controller = new AbortController();
const cancelButton = document.querySelector('#cancel');
const cancelRequest = () => controller.abort();

cancelButton.addEventListener('click', cancelRequest, { once: true });

try {
  const response = await fetch('/api/report', {
    signal: controller.signal,
  });

  if (!response.ok) {
    throw new Error('HTTP status: ' + response.status);
  }

  const report = await response.json();
  renderReport(report);
} catch (error) {
  if (controller.signal.aborted) {
    console.log('Request was aborted.');
  } else {
    console.error('Failed to load report:', error);
  }
} finally {
  cancelButton.removeEventListener('click', cancelRequest);
}

```

When the user clicks the Cancel button, the callback calls `abort()` and Fetch rejects. The same `cancelRequest` function can be invoked from cleanup when the user changes routes or a component unmounts from the UI.

### 2.2. A signal can only be used once

Once aborted, a signal retains `aborted === true`. It cannot be reset for reuse on the next request. When starting a new task, create a new controller:

```js
let activeController = null;

async function loadResults() {
  activeController?.abort();

  const controller = new AbortController();
  activeController = controller;

  try {
    const response = await fetch('/api/search', {
      signal: controller.signal,
    });
    if (!response.ok) throw new Error('HTTP ' + response.status);
    return await response.json();
  } finally {
    if (activeController === controller) {
      activeController = null;
    }
  }
}

function cancelResults() {
  activeController?.abort();
}
```

This pattern aborts the previous request when a new load starts. Compare controllers by identity in `finally` so an older request does not accidentally clear a newer request's controller.

### 2.3. Custom abort reasons

You can pass a `reason` to `abort()`:

```js
const controller = new AbortController();

controller.abort(new DOMException(
  'User left screen',
  'AbortError'
));

console.log(controller.signal.aborted);
console.log(controller.signal.reason);
```

If no `reason` is passed, the browser uses the default `AbortError`. If a custom object or `Error` is passed, the API consuming the signal can reject with that reason. Therefore, not every abort-induced error has `name === 'AbortError'`; check `signal` or `reason` in a way appropriate to your application.

You can check before doing further work:

```js
signal.throwIfAborted();
```

`throwIfAborted()` throws `signal.reason` if the signal is already aborted. This is a convenient way to halt an async processing chain before taking the next step.

## 3. Aborting across Fetch phases

Fetch has multiple phases: sending the request, waiting for response headers, receiving the response, and reading the body. Aborts can occur at different points.

### 3.1. Aborting before response headers arrive

If the request is aborted while the browser is still waiting on the server, the Promise returned by `fetch()` rejects. There is no response for the application to handle:

```js
const controller = new AbortController();
const request = fetch('/api/slow', {
  signal: controller.signal,
});

controller.abort();

try {
  await request;
} catch (error) {
  console.log('Fetch rejected:', error.name);
}
```

In practice, `abort()` may be called after a delay or from another interaction. The snippet above only illustrates immediate cancellation.

### 3.2. Aborting after receiving headers while reading the body

`fetch()` typically resolves once response headers are ready, even while the body is still streaming. If the signal aborts after that point, reading the body can still reject:

```js
const controller = new AbortController();

const response = await fetch('/api/large-export', {
  signal: controller.signal,
});

// Headers received; body may still be downloading.
const bodyPromise = response.text();

controller.abort();

try {
  await bodyPromise;
} catch (error) {
  console.log('Body read stopped:', error.name);
}
```

This matters for large or streaming responses. The fact that `fetch()` resolved does not mean all data has been downloaded.

### 3.3. Cancelling while reading a `ReadableStream`

With a streaming response body, the application can read chunk by chunk:

```js
const controller = new AbortController();
const response = await fetch('/api/events', {
  signal: controller.signal,
});

const reader = response.body.getReader();

try {
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    processChunk(value);
  }
} catch (error) {
  if (controller.signal.aborted) {
    console.log('Stream aborted:', controller.signal.reason);
  } else {
    throw error;
  }
} finally {
  reader.releaseLock();
}
```

When the signal aborts, reading the body is affected. If the application wants to stop the reader proactively without aborting the entire Fetch, it can call `reader.cancel(reason)`; understand the API and data flow well so locks are not held and chunks are not processed after the task ends.

## 4. Timeouts and combining multiple abort signals

Many requests need a wait-time limit. You can use `AbortSignal.timeout()`:

```js
try {
  const response = await fetch('/api/summary', {
    signal: AbortSignal.timeout(5000),
  });

  if (!response.ok) throw new Error('HTTP ' + response.status);
  const summary = await response.json();
  renderSummary(summary);
} catch (error) {
  if (error.name === 'TimeoutError') {
    showMessage('Request timed out.');
  } else if (error.name === 'AbortError') {
    showMessage('Request was cancelled.');
  } else {
    showMessage('Unable to load data.');
  }
}
```

`AbortSignal.timeout(ms)` creates a signal that automatically aborts after the specified duration. On modern browsers, the `reason` is typically `TimeoutError`. This API's timeout measures active time; it can pause when a document is in the back-forward cache or a worker is suspended, so it is not necessarily equivalent to a wall-clock deadline.

### 4.1. Combining user cancellation and timeout

A request can be aborted either because the user clicked Cancel or because the timeout expired. `AbortSignal.any()` creates a new signal that aborts when any input signal aborts:

```js
const userController = new AbortController();
const timeoutSignal = AbortSignal.timeout(8000);

const signal = AbortSignal.any([
  userController.signal,
  timeoutSignal,
]);

try {
  const response = await fetch('/api/report', { signal });
  if (!response.ok) throw new Error('HTTP ' + response.status);
  renderReport(await response.json());
} catch (error) {
  if (signal.aborted && signal.reason?.name === 'TimeoutError') {
    showMessage('Server took too long to respond.');
  } else if (signal.aborted) {
    showMessage('You cancelled the operation.');
  } else {
    showMessage('Error loading report.');
  }
}

function cancelByUser() {
  userController.abort();
}
```

The combined signal's `reason` reflects the reason from the first signal that aborted it. Checking `signal.aborted` together with `signal.reason` helps distinguish timeouts from deliberate cancellation.

`AbortSignal.any()` and `AbortSignal.timeout()` may not be available in older browsers. Check for support before using them if your product must support those browsers:

```js
const supportsTimeout = typeof AbortSignal.timeout === 'function';
const supportsAny = typeof AbortSignal.any === 'function';
```

If broad compatibility is needed, create a controller manually, use `setTimeout()` to call `abort()`, and wire `abort` event listeners from source signals. When the request finishes, clear the timer and remove registered listeners.

### 4.2. Manual timeout

```js
const controller = new AbortController();
const timer = setTimeout(() => {
  controller.abort(new DOMException('Request timeout', 'TimeoutError'));
}, 5000);

try {
  const response = await fetch('/api/summary', {
    signal: controller.signal,
  });
  if (!response.ok) throw new Error('HTTP ' + response.status);
  return await response.json();
} finally {
  clearTimeout(timer);
}
```

Do not forget `clearTimeout()` in `finally`; if the request finishes early while the timer remains active, the callback could abort an already completed task or retain unnecessary resources.

## 5. Aborting XMLHttpRequest

XMLHttpRequest has its own `abort()` method. Unlike Fetch, XHR does not accept an `AbortSignal` in `open()` or `send()`.

Example:

```js
const xhr = new XMLHttpRequest();
const cancelButton = document.querySelector('#cancel');
const cancelRequest = () => xhr.abort();

xhr.open('GET', '/api/slow');
xhr.onload = () => {
  console.log('HTTP status:', xhr.status);
  console.log('Response:', xhr.responseText);
};
xhr.onerror = () => {
  console.error('Network error');
};
xhr.onabort = () => {
  console.log('XHR request was aborted');
};
xhr.onloadend = () => {
  console.log('XHR finished or aborted');
  cancelButton.removeEventListener('click', cancelRequest);
};

cancelButton.addEventListener('click', cancelRequest, { once: true });
xhr.send();

```

When the user clicks the Cancel button, `xhr.abort()` stops the request and fires the `abort` event; `loadend` also fires when the process ends. The `load` handler is not where the abort branch is handled. Check `status` and appropriate events to distinguish completion, network error, timeout, and cancellation.

### 5.1. Bridging `AbortSignal` with XHR

You can build an adapter so code uses a unified cancellation style:

```js
function xhrRequest(url, { signal, timeout = 0 } = {}) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    let settled = false;

    const cleanup = () => {
      signal?.removeEventListener('abort', abortXhr);
    };

    const finish = (callback, value) => {
      if (settled) return;
      settled = true;
      cleanup();
      callback(value);
    };

    const abortXhr = () => xhr.abort();

    if (signal?.aborted) {
      finish(
        reject,
        signal.reason ?? new DOMException('Aborted', 'AbortError')
      );
      return;
    }

    signal?.addEventListener('abort', abortXhr, { once: true });

    xhr.open('GET', url);
    xhr.timeout = timeout;
    xhr.onload = () => finish(resolve, {
      status: xhr.status,
      body: xhr.responseText,
    });
    xhr.onerror = () => finish(reject, new TypeError('Network error'));
    xhr.onabort = () => finish(
      reject,
      signal?.reason ?? new DOMException('Aborted', 'AbortError')
    );
    xhr.ontimeout = () => finish(
      reject,
      new DOMException('XHR timeout', 'TimeoutError')
    );

    xhr.send();
  });
}

const controller = new AbortController();
xhrRequest('/api/slow', {
  signal: controller.signal,
  timeout: 10000,
}).then(renderResult).catch(handleRequestError);

// When cancellation is needed:
controller.abort();
```

The adapter checks `signal.aborted` before sending, listens for the `abort` event, and removes the listener when the Promise settles. This is a basic example; applications can extend it with method, headers, body, `responseType`, and status handling as needed.

`xhr.timeout` is XHR's built-in timeout. If using both XHR's timeout and a signal timeout, define clearly which layer owns the error message to avoid duplicate handling.

## 6. Lifecycle management and cleanup

A controller should belong to the specific task or task group. Avoid a single global controller for every request in the application; one cancellation action would then halt unrelated requests too.

### 6.1. Aborting when a component leaves the screen

In UI frameworks, create the controller when starting an effect/task and abort in cleanup:

```js
useEffect(() => {
  const controller = new AbortController();

  fetch('/api/profile', { signal: controller.signal })
    .then((response) => {
      if (!response.ok) throw new Error('HTTP ' + response.status);
      return response.json();
    })
    .then(setProfile)
    .catch((error) => {
      if (!controller.signal.aborted) {
        setError(error);
      }
    });

  return () => controller.abort();
}, []);
```

This is a React-style example. For other frameworks, use the corresponding lifecycle cleanup. If a signal can abort with a custom reason, do not check only `error.name`; check `controller.signal.aborted` to ignore abort-triggered errors.

### 6.2. Removing DOM listeners with a signal

`AbortSignal` can also manage event listeners:

```js
const controller = new AbortController();

window.addEventListener('resize', handleResize, {
  signal: controller.signal,
});

document.addEventListener('visibilitychange', handleVisibility, {
  signal: controller.signal,
});

// Remove both listeners at once:
controller.abort();
```

When the signal aborts, the browser automatically removes listeners registered with that signal. This is useful for listeners tied to a screen or a task with a clear lifecycle.

### 6.3. One controller for multiple related requests

One signal can be passed to multiple Fetch calls. When the controller aborts, all operations supporting that signal receive the cancellation signal:

```js
const controller = new AbortController();

const requests = [
  fetch('/api/profile', { signal: controller.signal }),
  fetch('/api/notifications', { signal: controller.signal }),
  fetch('/api/preferences', { signal: controller.signal }),
];

const resultsPromise = Promise.all(requests);

// Attach this function to the Cancel button or screen cleanup.
function cancelScreenRequests() {
  controller.abort();
}

try {
  const results = await resultsPromise;
  renderDashboard(results);
} catch (error) {
  if (!controller.signal.aborted) throw error;
}
```

In real applications, catch Promise errors and call `abort` from the appropriate callback. With `Promise.all()`, one request rejecting makes `Promise.all` reject, yet the remaining requests are not automatically aborted; a shared controller helps cancel them when the group is no longer needed.

## 7. Abort does not solve every race condition

Cancelling requests saves work, but it is not the only way to prevent stale data from overwriting newer data. A response may have completed right before `abort` was called, or processing code may already have started running.

For search features, you can combine abort and sequence numbers:

```js
let activeSearchController = null;
let searchSequence = 0;

async function search(query) {
  activeSearchController?.abort();

  const controller = new AbortController();
  activeSearchController = controller;
  const sequence = ++searchSequence;

  try {
    const response = await fetch(
      '/api/search?q=' + encodeURIComponent(query),
      { signal: controller.signal }
    );
    if (!response.ok) throw new Error('HTTP ' + response.status);

    const data = await response.json();

    if (sequence !== searchSequence || controller.signal.aborted) {
      return;
    }

    renderSearchResults(data);
  } catch (error) {
    if (!controller.signal.aborted) {
      showSearchError(error);
    }
  } finally {
    if (activeSearchController === controller) {
      activeSearchController = null;
    }
  }
}
```

The sequence number protects the UI against stale results, while abort stops the older request when possible. Using both handles cases where a response has just finished or post-processing is no longer directly controlled by Fetch.

### 7.1. Abort is not transaction rollback

When the browser aborts a `POST` request, the server may already have received and processed the data. Closing the connection does not guarantee the server reverts changes already made.

For example, a user clicks "Create order", then closes the dialog and the client aborts the request. The server may have created the order before the connection closed. If the user clicks again, there is a risk of creating a duplicate order.

For operations with side effects:

- Use an idempotency key or request identifier generated by the client and checked by the server.
- Have the server execute inside a transaction and verify permissions before committing.
- Provide a status-lookup API when the outcome may be uncertain after the client disconnects.
- Do not display "the operation was rolled back" merely because Fetch rejected due to abort.
- Design endpoints for safe retries or require the client to confirm state before resending.

Abort is a client-side control mechanism. To cancel work running on the server, the backend needs its own cancellation protocol and cooperative task termination.

## 8. Distinguishing abort, timeout, network error, and HTTP error

Fetch only rejects on errors such as network failure, CORS failure, or abort. HTTP statuses 404, 401, 429, or 500 still produce a `Response` and the `fetch` Promise resolves normally.

| Scenario | Typical behavior | Handling |
|---|---|---|
| User abort | Promise rejects due to signal abort | Check `signal.aborted`/`reason` and suppress generic network error messages |
| Timeout via `AbortSignal.timeout()` | Signal aborts with reason named `TimeoutError` | Display timeout message |
| Network failure | Fetch rejects, signal may not be aborted | Report connection error and decide on retry |
| CORS failure | Fetch rejects, details typically hidden by browser | Inspect CORS response/headers on server |
| HTTP 4xx/5xx | Fetch resolves with `response.ok === false` | Read status and handle per API contract |
| XHR abort | Fires `abort` event, then `loadend` | Handle in `onabort`, clean up listeners |
| XHR timeout | Fires `timeout` event, then `loadend` | Handle in `ontimeout` |

Fetch handling pattern:

```js
try {
  const response = await fetch('/api/data', { signal });

  if (!response.ok) {
    throw new Error('HTTP ' + response.status);
  }

  return await response.json();
} catch (error) {
  if (signal.aborted) {
    console.log('Canceled:', signal.reason);
  } else {
    throw error;
  }
}
```

Do not use `catch` to turn every error into empty data. Doing so hides server errors, network errors, or JSON parse failures and causes the UI to display incorrect state.

## 9. Diagnosis and testing with DevTools

When testing abort behavior:

1. Open DevTools → Network and enable Preserve log.
2. Send a request with sufficient latency.
3. Cancel the request from the UI or from Console via the active controller.
4. Observe the request marked as `canceled`/`aborted` depending on the browser.
5. Check the abort timing: before response headers, after headers, or while the body is downloading.
6. Compare request timing, transferred bytes, and server-side event logs.
7. For XHR, inspect Initiator and the `abort`, `timeout`, and `loadend` events.

The status label shown in Network varies across browsers. A request may already have been processed by the server even if DevTools reports `canceled`. The Network panel only describes what was observed from the browser side.

Common implementation mistakes:

| Symptom | Possible cause | Resolution |
|---|---|---|
| Abort has no effect | Fetch did not receive the right signal or controller was replaced | Verify the signal passed to the right request |
| New request aborts immediately | Reused an already-aborted controller | Create a fresh controller for each task |
| Abort error displays like a server error | `catch` does not distinguish aborted signal | Check `signal.aborted` and `signal.reason` |
| Stale request overwrites newer results | Only aborted without checking result ordering | Use sequence/request ID before updating UI |
| XHR does not trigger `onabort` | Handler attached after request ended or aborted wrong instance | Attach event handlers before `send()` and keep the right XHR reference |
| Timeout and user cancel conflated | Reasons not distinguished | Use distinct reasons or `AbortSignal.any()` |
| Server still executes the action | Client-side abort does not roll back the server | Use idempotency and server-side cancellation if needed |
| Listeners keep running after leaving screen | Event listeners not removed | Pass `signal` to `addEventListener` or clean up manually |

## 10. Practice: Abort request lab with Node.js

The lab creates two types of delayed endpoints:

- `/api/slow` returns JSON after 8 seconds to test aborting before the response.
- `/api/stream` sends multiple chunks to test aborting after headers arrive and while reading the body.

The lab page includes Fetch, Fetch stream, XMLHttpRequest, and timeout. The server logs when the client closes the connection before the response finishes. Data in the lab consists only of test strings, with no credentials or user data.

### Step 1 — Create `abort-request-lab.cjs`

```js
const http = require('node:http');

const page = [
  '<!doctype html>',
  '<html lang="en"><head><meta charset="utf-8">',
  '<meta name="viewport" content="width=device-width, initial-scale=1">',
  '<title>Abort request lab</title></head><body>',
  '<h1>Abort request lab</h1>',
  '<p>Server runs on localhost and returns mock data only.</p>',
  '<button id="fetch-start" type="button">Start slow Fetch</button>',
  '<button id="fetch-abort" type="button">Abort Fetch</button>',
  '<button id="stream-start" type="button">Start stream</button>',
  '<button id="stream-abort" type="button">Abort stream</button>',
  '<button id="xhr-start" type="button">Start XHR</button>',
  '<button id="xhr-abort" type="button">Abort XHR</button>',
  '<button id="timeout-start" type="button">Fetch with 2s timeout</button>',
  '<pre id="output"></pre>',
  '<script>',
  "const output = document.querySelector('#output');",
  'let fetchController = null;',
  'let streamController = null;',
  'let xhr = null;',
  "function log(message) { output.textContent += message + '\\n'; }",
  'function describeError(error, signal) {',
  '  if (signal?.aborted) {',
  '    return "aborted: " + (signal.reason?.name || error.name);',
  '  }',
  '  return "error: " + error.name + " - " + error.message;',
  '}',
  "document.querySelector('#fetch-start').addEventListener('click', async () => {",
  '  fetchController?.abort();',
  '  const controller = new AbortController();',
  '  fetchController = controller;',
  '  log("Fetch started");',
  '  try {',
  '    const response = await fetch("/api/slow", { signal: controller.signal });',
  '    const body = await response.json();',
  '    log("Fetch complete: " + JSON.stringify(body));',
  '  } catch (error) {',
  '    log("Fetch " + describeError(error, controller.signal));',
  '  } finally {',
  '    if (fetchController === controller) fetchController = null;',
  '  }',
  '});',
  "document.querySelector('#fetch-abort').addEventListener('click', () => {",
  '  fetchController?.abort();',
  '  log("Abort Fetch requested");',
  '});',
  "document.querySelector('#stream-start').addEventListener('click', async () => {",
  '  streamController?.abort();',
  '  const controller = new AbortController();',
  '  streamController = controller;',
  '  log("Stream started");',
  '  try {',
  '    const response = await fetch("/api/stream", { signal: controller.signal });',
  '    log("Stream headers received: " + response.status);',
  '    const reader = response.body.getReader();',
  '    const decoder = new TextDecoder();',
  '    while (true) {',
  '      const result = await reader.read();',
  '      if (result.done) break;',
  '      log("Chunk: " + decoder.decode(result.value));',
  '    }',
  '    log("Stream complete");',
  '  } catch (error) {',
  '    log("Stream " + describeError(error, controller.signal));',
  '  } finally {',
  '    if (streamController === controller) streamController = null;',
  '  }',
  '});',
  "document.querySelector('#stream-abort').addEventListener('click', () => {",
  '  streamController?.abort();',
  '  log("Abort stream requested");',
  '});',
  "document.querySelector('#xhr-start').addEventListener('click', () => {",
  '  xhr?.abort();',
  '  const current = new XMLHttpRequest();',
  '  xhr = current;',
  '  current.open("GET", "/api/slow");',
  '  current.timeout = 12000;',
  '  current.onload = () => log("XHR load: status=" + current.status + " " + current.responseText);',
  '  current.onerror = () => log("XHR network error");',
  '  current.onabort = () => log("XHR abort event");',
  '  current.ontimeout = () => log("XHR timeout event");',
  '  current.onloadend = () => {',
  '    log("XHR loadend");',
  '    if (xhr === current) xhr = null;',
  '  };',
  '  current.send();',
  '  log("XHR started");',
  '});',
  "document.querySelector('#xhr-abort').addEventListener('click', () => {",
  '  xhr?.abort();',
  '  log("Abort XHR requested");',
  '});',
  "document.querySelector('#timeout-start').addEventListener('click', async () => {",
  '  if (typeof AbortSignal.timeout !== "function") {',
  '    log("AbortSignal.timeout is not supported by this browser");',
  '    return;',
  '  }',
  '  const signal = AbortSignal.timeout(2000);',
  '  log("Fetch with 2s timeout started");',
  '  try {',
  '    const response = await fetch("/api/slow", { signal });',
  '    log("Timeout test response: " + await response.text());',
  '  } catch (error) {',
  '    log("Timeout test " + describeError(error, signal));',
  '  }',
  '});',
  '</script>',
  '</body></html>',
].join('\n');

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost:3000');

  if (req.method === 'GET' && url.pathname === '/') {
    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    return res.end(page);
  }

  if (req.method === 'GET' && url.pathname === '/api/slow') {
    console.log('Slow request started');
    const timer = setTimeout(() => {
      if (res.destroyed) return;
      res.writeHead(200, {
        'Content-Type': 'application/json; charset=utf-8',
        'Cache-Control': 'no-store',
      });
      res.end(JSON.stringify({ ok: true, message: 'Slow response completed' }));
      console.log('Slow response completed');
    }, 8000);

    res.on('close', () => {
      if (!res.writableEnded) {
        clearTimeout(timer);
        console.log('Slow response connection closed before completion');
      }
    });
    return;
  }

  if (req.method === 'GET' && url.pathname === '/api/stream') {
    console.log('Stream request started');
    res.writeHead(200, {
      'Content-Type': 'text/plain; charset=utf-8',
      'Cache-Control': 'no-store',
      'Transfer-Encoding': 'chunked',
    });

    let count = 0;
    const timer = setInterval(() => {
      if (res.destroyed) {
        clearInterval(timer);
        return;
      }
      count += 1;
      res.write('chunk ' + count + '\n');
      if (count >= 10) {
        clearInterval(timer);
        res.end();
        console.log('Stream response completed');
      }
    }, 700);

    res.on('close', () => {
      if (!res.writableEnded) {
        clearInterval(timer);
        console.log('Stream connection closed before completion');
      }
    });
    return;
  }

  res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
  res.end('Not found');
});

server.listen(3000, 'localhost', () => {
  console.log('Open http://localhost:3000');
});
```

### Step 2 — Run the lab

```sh
node abort-request-lab.cjs
```

Open `http://localhost:3000` in your browser. If port 3000 is already in use, change the port in `server` and in the server URL construction.

### Step 3 — Abort Fetch before response

1. Click **Start slow Fetch**.
2. Within 8 seconds, click **Abort Fetch**.
3. The UI records that Fetch was aborted; the terminal logs that the connection closed before response completion.
4. Try again and wait the full 8 seconds to see the response complete normally.

### Step 4 — Abort while reading a stream

1. Click **Start stream**.
2. Wait for the `Stream headers received` log.
3. Wait for a few chunks, then click **Abort stream**.
4. Observe chunks stopping, Fetch/reader throwing due to the aborted signal, and the terminal logging early connection closure.

This demonstrates the case where response headers have arrived, yet the body has not finished downloading.

### Step 5 — Abort XMLHttpRequest

1. Click **Start XHR**.
2. Click **Abort XHR** before the server returns a response.
3. Observe the `abort` and `loadend` events.
4. Run again without aborting to observe `load`.

### Step 6 — Test timeout

Click **Fetch with 2s timeout**. The endpoint responds after 8 seconds, so the request times out before completion on browsers supporting `AbortSignal.timeout()`. If the browser does not support it, the lab reports so explicitly rather than assuming the timeout ran.

## 11. Abort request implementation checklist

- [ ] Each task or task group has its own controller.
- [ ] Create a new controller for each request; do not reuse an aborted signal.
- [ ] Pass the right signal to Fetch or bridge the signal to XHR.
- [ ] Cancel requests when the user leaves the screen, changes query, or cancels the operation.
- [ ] Use timeouts suited to the UX and API type.
- [ ] Distinguish `AbortError`, `TimeoutError`, network failures, and HTTP statuses.
- [ ] Handle both aborting before headers and aborting while reading the body.
- [ ] Remove event listeners, timers, and references when tasks complete.
- [ ] Verify request ID/sequence before updating the UI to avoid stale responses.
- [ ] Do not treat client-side abort as rollback of server-side operations.
- [ ] Use idempotency keys for side-effect operations that may be retried.
- [ ] Do not log tokens, cookies, or sensitive data during debugging.
- [ ] Test behavior across browsers and network types supported by the product.

## 12. Self-check questions

**1.** How do `AbortController` and `AbortSignal` differ?  
**Answer:** The controller emits a signal via `abort()`; the signal is the object passed to the API so the API knows when to stop.

**2.** Can a signal be reused after aborting?  
**Answer:** No. An aborted signal keeps that state; create a new controller for the next task.

**3.** What happens if Fetch is aborted before response headers arrive?  
**Answer:** The Promise from Fetch rejects with the signal's reason and there is no response to handle.

**4.** Can a Fetch that has already resolved still be affected by abort?  
**Answer:** Yes. If the body is still downloading or being read, consuming the body can reject when the signal aborts.

**5.** Which reason does `AbortSignal.timeout()` typically use?  
**Answer:** `TimeoutError`; check browser support and distinguish it from user-initiated aborts.

**6.** What is `AbortSignal.any()` used for?  
**Answer:** Combining multiple signals; the resulting signal aborts when any input signal aborts and preserves the corresponding reason.

**7.** Which API cancels an XMLHttpRequest?  
**Answer:** Call `xhr.abort()` and handle the `abort`/`loadend` events.

**8.** Why is a sequence number still needed even after aborting the old request?  
**Answer:** The old response may have already completed or started processing; a sequence number prevents stale results from overwriting newer data.

**9.** Does aborting a `POST` guarantee server rollback?  
**Answer:** No. The server may already have committed changes; idempotency or a server-side cancellation protocol is needed.

**10.** Does HTTP 404 cause Fetch to reject like abort?  
**Answer:** No. Fetch resolves with a `Response` having status 404; the application must check `response.ok` or `response.status`.

## Summary

Aborting requests lets applications stop network tasks that are no longer needed. With Fetch, create an `AbortController`, pass `signal`, and call `abort` from interactions or cleanup; use timeouts and combined signals when multiple cancellation conditions exist. With XMLHttpRequest, call `xhr.abort()` or bridge a signal's `abort` event to XHR. Handle both header-waiting and body-reading phases, distinguish cancellation from network/HTTP errors, scope controllers to task lifecycles, and protect the UI from stale responses. Client-side aborts do not guarantee the server stops or rolls back received work; operations with side effects still require idempotency and backend controls.
