# XMLHttpRequest: Sending Asynchronous Requests and Controlling Security Boundaries

## Learning Objectives

After this lesson, learners can:

1. Explain the role of XMLHttpRequest (XHR) in sending HTTP requests from JavaScript.
2. Describe the request lifecycle via `readyState` and the events `load`, `error`, `timeout`, `abort`, and `progress`.
3. Use `open`, `setRequestHeader`, `responseType`, `timeout`, and `send` in the right order.
4. Distinguish HTTP errors from network/CORS errors and handle statuses accurately.
5. Configure `withCredentials` and understand cookies, Same-Origin Policy, CORS, and preflight.
6. Upload files using `FormData`, track progress, and handle request cancellation.
7. Prevent XSS, CSRF, data leaks, and unsafe response-handling bugs.
8. Test XHR with Chrome DevTools and compare XHR with the Fetch API.

> **Context:** The Browser Security module analyzes security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms, while practicing defense against XSS, CSRF, and clickjacking using CSP, Trusted Types, and security headers. This lesson focuses on XMLHttpRequest, how the browser executes requests, reads responses, and enforces security policies.

## 1. What is XMLHttpRequest?

XMLHttpRequest (XHR) is a browser API that allows JavaScript to send HTTP requests and receive responses without navigating the entire page. The API name includes "XML" for historical reasons, yet XHR can handle JSON, text, `Blob`, `ArrayBuffer`, documents, and many other response types.

XHR is commonly used to:

- Read JSON data from a backend.
- Submit form data.
- Upload files and track progress.
- Download binary files.
- Abort requests or set timeouts.
- Send cross-origin requests when permitted by the server via CORS.

`GET` JSON example:

    const xhr = new XMLHttpRequest();
    xhr.open("GET", "/api/products", true);
    xhr.responseType = "json";

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        console.log(xhr.response);
      } else {
        console.error("HTTP status:", xhr.status);
      }
    };

    xhr.onerror = () => {
      console.error("Network error or request blocked");
    };

    xhr.send();

The `true` parameter in `open()` requests an asynchronous request. This is the mode that should be used for web applications.

### XHR does not bypass browser security policies

XHR remains subject to:

- Same-Origin Policy.
- CORS for cross-origin requests.
- Cookie policy, `SameSite`, `Secure`, and credential restrictions.
- CSP `connect-src`.
- Mixed content rules.
- Secure context and browser networking conditions.

Using XHR instead of Fetch does not grant permission to read data from another origin. The server must still perform authentication and authorization for every endpoint.

## 2. Creating and sending requests: `open()`, `setRequestHeader()`, `send()`

A basic XHR request has three steps:

1. Create an `XMLHttpRequest` object.
2. Call `open()` to set the method and URL.
3. Configure headers, `responseType`, `timeout`, event listeners, and then call `send()`.

Example:

    const xhr = new XMLHttpRequest();

    xhr.open("POST", "/api/preferences", true);
    xhr.setRequestHeader("Content-Type", "application/json");
    xhr.setRequestHeader("Accept", "application/json");

    xhr.responseType = "json";
    xhr.timeout = 8000;

    xhr.send(JSON.stringify({
      theme: "dark"
    }));

### `open(method, url, async, username, password)`

- `method`: HTTP method such as `GET`, `POST`, `PUT`, `PATCH`, or `DELETE`.
- `url`: request URL; typically a same-origin relative URL for internal APIs.
- `async`: `true` for asynchronous; if omitted, defaults to `true`.
- `username`/`password`: legacy HTTP authentication parameters; avoid embedding credentials in code or URLs.

`open()` prepares the request and transitions `readyState` to `OPENED`. Calling `open()` again on an in-use XHR resets the previous request state.

Do not concatenate URLs from untrusted data without validation. For query parameters, use `URL` and `URLSearchParams`:

    const url = new URL("/api/search", location.origin);
    url.searchParams.set("q", userSearchText);

    const xhr = new XMLHttpRequest();
    xhr.open("GET", url, true);
    xhr.send();

Do not put passwords, bearer tokens, or session secrets in query strings; URLs can appear in history, logs, and telemetry.

### `setRequestHeader()`

Call `setRequestHeader()` after `open()` and before `send()`:

    xhr.open("POST", "/api/orders", true);
    xhr.setRequestHeader("Content-Type", "application/json");
    xhr.setRequestHeader("X-CSRF-Token", csrfToken);
    xhr.send(JSON.stringify(order));

Calling `setRequestHeader()` before `open()` or after `send()` throws `InvalidStateError`.

Certain headers are forbidden from being set by JavaScript, such as `Host`, `Cookie`, `Origin`, `Content-Length`, `Connection`, and headers prefixed with `Sec-` or `Proxy-`. The browser manages these headers automatically to protect the protocol and security boundaries.

Do not try to set `Cookie` with `setRequestHeader()`. Cookies are sent according to the browser's cookie jar and credential policies.

### `send(body)`

`GET`/`HEAD` typically call `send()` without a body:

    xhr.open("GET", "/api/profile", true);
    xhr.send();

`POST`/`PUT`/`PATCH` can send a string, `FormData`, `Blob`, `ArrayBuffer`, `URLSearchParams`, or other supported body types.

When sending JSON, serialize it manually and set the appropriate `Content-Type`. When sending `FormData`, do not manually set a multipart `Content-Type`; the browser must generate the boundary:

    const form = new FormData();
    form.append("title", "Report");
    form.append("attachment", fileInput.files[0]);

    xhr.open("POST", "/api/upload", true);
    xhr.send(form);

## 3. Request lifecycle: `readyState`

XHR has a `readyState` property with five states:

| Value | Name | Meaning |
| --- | --- | --- |
| 0 | `UNSENT` | Object created, `open()` not yet called |
| 1 | `OPENED` | `open()` called; request can be configured and sent |
| 2 | `HEADERS_RECEIVED` | Response headers have been received |
| 3 | `LOADING` | Response body is being received |
| 4 | `DONE` | Request has completed or terminated due to error/abort/timeout |

Monitoring changes:

    xhr.onreadystatechange = () => {
      console.log("readyState:", xhr.readyState);

      if (xhr.readyState === XMLHttpRequest.DONE) {
        console.log("status:", xhr.status);
      }
    };

`readystatechange` can fire multiple times. Only process the final response when `readyState` is `DONE`, and always check `status`.

### `readyState` is not a success result

`DONE` only means the request has finished. It does not mean the HTTP response succeeded.

Examples:

- HTTP 200: request completed and server returned success.
- HTTP 404: request completed, but the resource does not exist.
- HTTP 500: request completed, but the server encountered an error.
- Network/CORS failure: request may finish with status `0` and an `error` event.
- `abort` or `timeout`: request ended without a complete response to process as success.

Do not use `readyState === 4` as the sole condition for rendering data.

## 4. XMLHttpRequest events

XHR provides events to track requests:

| Event | Meaning |
| --- | --- |
| `loadstart` | Transfer started |
| `progress` | Data transfer progress occurred |
| `readystatechange` | `readyState` changed |
| `load` | HTTP exchange completed at the request level, including 4xx/5xx statuses |
| `error` | Network error or request blocked by the browser, e.g., CORS |
| `timeout` | Exceeded timeout duration |
| `abort` | Request was cancelled |
| `loadend` | Finished after `load`, `error`, `timeout`, or `abort` |

Example:

    xhr.addEventListener("loadstart", () => {
      console.log("Request started");
    });

    xhr.addEventListener("load", () => {
      console.log("HTTP exchange completed:", xhr.status);
    });

    xhr.addEventListener("error", () => {
      console.log("Network/CORS failure");
    });

    xhr.addEventListener("timeout", () => {
      console.log("Request timed out");
    });

    xhr.addEventListener("abort", () => {
      console.log("Request aborted");
    });

    xhr.addEventListener("loadend", () => {
      console.log("Request finished");
    });

### `load` does not mean a 2xx status

XHR fires `load` when an HTTP response is received, even for 404 or 500 responses. Inside the `load` handler, always check `status`:

    xhr.addEventListener("load", () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        handleSuccess(xhr.response);
      } else {
        handleHttpError(xhr.status);
      }
    });

The `error` event is for network-layer or browser-policy failures. Because CORS intentionally hides disallowed cross-origin responses, JavaScript typically receives no server details to distinguish the exact cause.

## 5. Reading `status` and `response`

### `status` and `statusText`

`status` is the HTTP code:

    if (xhr.status === 204) {
      // No Content
    }

    if (xhr.status >= 200 && xhr.status < 300) {
      // Success
    }

`statusText` is a text description provided by the browser; do not use it for branching logic because it may be empty or vary.

`status` can be `0` when the request has not received a valid HTTP response, was aborted, timed out, or was blocked by the browser. Do not treat status `0` as an HTTP code returned by the server.

### `responseType`

Set `responseType` before `send()`:

| Value | Data type |
| --- | --- |
| `""` or `"text"` | String |
| `"json"` | Object/array, or `null` if parsing fails |
| `"blob"` | `Blob` |
| `"arraybuffer"` | `ArrayBuffer` |
| `"document"` | `Document` in supported environments |

JSON example:

    xhr.responseType = "json";

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        const data = xhr.response;
      }
    };

With `responseType` set to `json`, the browser parses JSON for the application. If the body is empty or invalid JSON, `response` may be `null`. You must still validate the schema and data types before using it.

### `responseText`

`responseText` is only valid when `responseType` is `""` or `"text"`. Reading `responseText` when `responseType` is `json`, `blob`, or `arraybuffer` can throw `InvalidStateError`.

    xhr.responseType = "text";
    xhr.onload = () => {
      const text = xhr.responseText;
    };

### Reading response headers

XHR provides:

- `getResponseHeader(name)`: reads a single response header.
- `getAllResponseHeaders()`: reads the list of headers the browser allows JavaScript to see.

Example:

    const contentType = xhr.getResponseHeader("Content-Type");
    const etag = xhr.getResponseHeader("ETag");

For cross-origin responses, JavaScript can only read safelisted response headers and headers exposed by the server via `Access-Control-Expose-Headers`. `Set-Cookie` is a forbidden response-header name; it cannot be exposed to JavaScript using `Access-Control-Expose-Headers`.

## 6. Timeout, abort, and request management

### `timeout`

`timeout` is specified in milliseconds:

    xhr.timeout = 10000;

When the time expires, the browser terminates the request and fires `timeout`, followed by `loadend`. The default value `0` means no XHR-level timeout is set.

Set `timeout` before `send()`. For synchronous XHR on the main thread, properties like `timeout` and `responseType` have restrictions and can throw `InvalidAccessError`; this is another reason not to use synchronous XHR.

### `abort()`

Cancelling a request:

    const xhr = new XMLHttpRequest();
    xhr.open("GET", "/api/search?q=browser", true);
    xhr.send();

    cancelButton.addEventListener("click", () => {
      xhr.abort();
    });

`abort()` terminates the request and fires `abort`/`loadend`. Handlers must distinguish user-initiated aborts from server errors to avoid displaying misleading error messages.

### Preventing stale requests from overwriting newer results

When a user types search queries continuously, an earlier request may return after a newer request. Abort the older request:

    let activeRequest = null;

    function searchProducts(query) {
      if (activeRequest) {
        activeRequest.abort();
      }

      const url = new URL("/api/search", location.origin);
      url.searchParams.set("q", query);

      const xhr = new XMLHttpRequest();
      activeRequest = xhr;
      xhr.open("GET", url, true);
      xhr.responseType = "json";

      xhr.onload = () => {
        if (activeRequest !== xhr) return;
        if (xhr.status >= 200 && xhr.status < 300) {
          renderResults(xhr.response);
        }
      };

      xhr.send();
    }

Comparing `activeRequest` with `xhr` prevents an older request's handler from updating the UI if another request has replaced it.

## 7. Progress events and file uploads

XHR has two event targets related to progress:

- `xhr`: progress receiving the response.
- `xhr.upload`: progress sending the request body, useful for file uploads.

Example:

    const xhr = new XMLHttpRequest();

    xhr.upload.addEventListener("progress", (event) => {
      if (!event.lengthComputable) return;

      const percent = Math.round(
        (event.loaded / event.total) * 100
      );
      progressBar.value = percent;
    });

    xhr.addEventListener("load", () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        showUploadComplete();
      } else {
        showUploadError(xhr.status);
      }
    });

    xhr.open("POST", "/api/files", true);
    xhr.send(formData);

### `FormData` and multipart boundaries

When sending `FormData`, do not set `Content-Type` manually:

    const formData = new FormData();
    formData.append("description", descriptionInput.value);
    formData.append("file", fileInput.files[0]);

    xhr.open("POST", "/api/files", true);
    xhr.send(formData);

The browser automatically adds `multipart/form-data` with the appropriate boundary. Setting `Content-Type` manually without the proper boundary can prevent the server from parsing the body.

### Server-side file validation

Client-side validation improves UX, but it is not a security boundary. The server must:

- Authenticate the user and authorize access to the upload endpoint.
- Protect against CSRF if the request uses session cookies.
- Limit file size and file count.
- Inspect actual file contents, rather than trusting client-sent extensions or MIME types.
- Use an allowlist of file types if business requirements allow.
- Scan for malware or process files according to the threat model.
- Store files outside the webroot or in access-controlled object storage.
- Generate filenames server-side to prevent path traversal.
- Never render filenames or metadata as untrusted HTML.

### Cross-origin uploads

Cross-origin uploads can trigger a CORS preflight, especially when using custom headers or attaching listeners to `xhr.upload`. The server must allow the appropriate origin, method, and request headers. Do not open wildcard credentials just to make uploads work.

## 8. Same-Origin Policy and CORS with XHR

Same-origin XHR can read responses under the document's permissions. For other origins, the browser enforces CORS to decide whether JavaScript is permitted to read the response.

For example, a page at:

    https://app.example.test

calling an API at:

    https://api.example.test

is cross-origin because the hostnames differ, even though they share the root domain.

### Simple requests and preflight

Certain cross-origin requests satisfying CORS-safelisted conditions can be sent without preflight. Common examples are `GET` or `POST` with safelisted headers and `Content-Type`.

A request may require an `OPTIONS` preflight when:

- Using a method other than `GET`, `HEAD`, or `POST`.
- Including a non-safelisted request header, such as `X-CSRF-Token` or `X-Client-Version`.
- Using a non-safelisted `Content-Type` such as `application/json`.
- Meeting other conditions under the CORS protocol.

The browser sends `OPTIONS` to ask the server whether the origin, method, and request headers are allowed. Only when preflight succeeds does the browser proceed with the actual request.

A preflight request does not carry credentials such as cookies or HTTP authentication, even when XHR is configured with `withCredentials=true`. However, if the actual request is credentialed, the preflight response must still satisfy credentialed CORS rules, including a specific origin and `Access-Control-Allow-Credentials: true`. Only the actual request after preflight sends credentials if cookie policies and other conditions allow.

Additionally, certain other conditions cause a request to require preflight. For instance, attaching an event listener to `xhr.upload` for a cross-origin request can cause the browser to perform a preflight. When debugging, look for `OPTIONS` in Network instead of inferring solely from the `POST` method.

### Preflight example

The page calls:

    const xhr = new XMLHttpRequest();
    xhr.open("POST", "https://api.example.test/orders", true);
    xhr.setRequestHeader("Content-Type", "application/json");
    xhr.setRequestHeader("X-Request-ID", "demo-123");
    xhr.send(JSON.stringify({ productId: 42 }));

The browser may send `OPTIONS` first:

    OPTIONS /orders HTTP/1.1
    Origin: https://app.example.test
    Access-Control-Request-Method: POST
    Access-Control-Request-Headers: content-type,x-request-id

The server returns the preflight response:

    HTTP/1.1 204 No Content
    Access-Control-Allow-Origin: https://app.example.test
    Access-Control-Allow-Methods: POST
    Access-Control-Allow-Headers: Content-Type, X-Request-ID
    Access-Control-Max-Age: 600

Only then does the browser send the actual `POST`. The server must still authenticate and authorize the `POST`; a successful preflight does not prove the caller is allowed to create an order.

### CORS is not authorization

CORS controls whether the browser exposes a cross-origin response to JavaScript. It does not replace server-side authentication or permission checks.

Non-browser clients such as `curl` or backend services are not constrained by browser CORS in the same way. Therefore, endpoints must not rely on CORS to protect data or block unauthorized users.

## 9. Cookies and `withCredentials`

XHR has a `withCredentials` property to control credentials in cross-origin requests:

    xhr.withCredentials = true;

Set it before `send()`. It defaults to `false` for cross-origin requests.

### Same-origin

For same-origin requests, the browser sends matching cookies according to the cookie jar and browser policies. `withCredentials` does not need to be enabled to send same-origin cookies.

### Cross-origin

For cross-origin requests:

- By default `withCredentials` is `false`; cross-origin credentials are not sent under this mode.
- If cookies/credentials are needed, set `withCredentials = true` before `send()`.
- The server must return `Access-Control-Allow-Credentials: true`.
- `Access-Control-Allow-Origin` must be a specific origin and cannot be `*` when credentials are allowed.
- Cookies remain subject to `Secure`, `SameSite`, domain/path, third-party cookie restrictions, and browser privacy policies.

Example response:

    Access-Control-Allow-Origin: https://app.example.test
    Access-Control-Allow-Credentials: true
    Vary: Origin

Do not use the combination:

    Access-Control-Allow-Origin: *
    Access-Control-Allow-Credentials: true

for credentialed CORS requests; browsers will reject this wildcard combination.

### `withCredentials` does not mean every cookie is sent

Cookies are only sent if domain, path, `Secure`, `SameSite`, and browser policies allow. Enabling `withCredentials` does not bypass third-party cookie blocking or `SameSite` restrictions.

### `Set-Cookie` cannot be read from JavaScript

`Set-Cookie` is a forbidden response header. Even if the server sends `Set-Cookie`, XHR cannot read it via `getResponseHeader()` or `Access-Control-Expose-Headers`. The browser handles cookies according to policy.

## 10. CORS does not automatically protect against CSRF

This is an important point when using XHR with cookie sessions.

A malicious website can send certain simple cross-origin requests via forms or other browser mechanisms. CORS generally prevents JavaScript from reading the response, but does not necessarily prevent the request from being sent or processed by the server.

Therefore, state-changing endpoints such as money transfers, email changes, order creation, or password updates must have CSRF defenses:

- Session cookies using appropriate `SameSite`.
- Session-bound CSRF tokens verified by the server.
- `Origin` and/or `Referer` checks per appropriate policy.
- Accepting only methods and content types aligned with the design.
- Never performing state changes via `GET`.
- For same-origin APIs, optionally requiring a custom header and rejecting requests lacking it; CORS and other access paths must still be checked.

### XHR and custom CSRF headers

Example:

    xhr.open("POST", "/api/profile/email", true);
    xhr.setRequestHeader("Content-Type", "application/json");
    xhr.setRequestHeader("X-CSRF-Token", csrfToken);
    xhr.send(JSON.stringify({ email: newEmail }));

The server must verify the token, session, and permission to change the email. Sending the header from the frontend without backend verification provides no protection.

For cross-origin requests, custom headers typically trigger preflight. Preflight can help the browser prevent requests not allowed by CORS, but it does not replace CSRF tokens and server checks.

## 11. XSS and safe response handling

XHR does not automatically sanitize response content. If the server returns user-controlled data, the application must handle it properly for the rendering context.

Unsafe example:

    xhr.onload = () => {
      resultContainer.innerHTML = xhr.responseText;
    };

If the response contains malicious HTML or unencoded reflected data, assigning `innerHTML` can create DOM XSS.

Prefer `textContent` when only displaying plain text:

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resultContainer.textContent = xhr.responseText;
      }
    };

If the response is JSON:

    xhr.responseType = "json";
    xhr.onload = () => {
      if (xhr.status < 200 || xhr.status >= 300) return;

      const data = xhr.response;
      if (!data || typeof data.message !== "string") return;

      resultContainer.textContent = data.message;
    };

Do not pass response data to `eval`, `Function`, `setTimeout` with strings, dangerous URLs, or HTML sinks without controls. Successful JSON parsing does not mean the data is safe to render.

### XHR and CSP `connect-src`

The Content Security Policy `connect-src` directive controls the connection targets accessible to XHR, Fetch, WebSocket, and certain network APIs.

Example:

    Content-Security-Policy: default-src 'self'; connect-src 'self' https://api.example.test

If XHR is blocked by CSP, the Console may display a `connect-src` violation. This is a browser policy error, distinct from an HTTP 403 or CORS response.

## 12. Uploads, downloads, and binary responses

### Downloading a `Blob`

Set `responseType` to `blob`:

    const xhr = new XMLHttpRequest();
    xhr.open("GET", "/api/reports/monthly", true);
    xhr.responseType = "blob";

    xhr.onload = () => {
      if (xhr.status < 200 || xhr.status >= 300) return;

      const objectUrl = URL.createObjectURL(xhr.response);
      const link = document.createElement("a");
      link.href = objectUrl;
      link.download = "monthly-report.pdf";
      link.click();
      setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
    };

    xhr.send();

In real applications, verify `Content-Type`, size, status, and download permissions. Do not trust filenames from responses without validation.

### Downloading an `ArrayBuffer`

    xhr.responseType = "arraybuffer";

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        const bytes = new Uint8Array(xhr.response);
        processBinaryData(bytes);
      }
    };

Do not allocate unbounded buffers from large responses. Enforce limits on the server and control data sizes.

## 13. Synchronous XHR and why not to use it

XHR can be opened in synchronous mode using:

    xhr.open("GET", "/api/data", false);

On the document main thread, a synchronous request blocks JavaScript until the request completes. The UI can freeze, animations stop, and the browser cannot process normal interactions.

Synchronous XHR on the main thread is deprecated and restricted in many situations. Some properties such as `timeout` and `responseType` cannot be used normally with synchronous XHR on `Window`.

In Workers, some cases of synchronous XHR remain supported, though latency and cancellation must still be evaluated. For web interfaces, prefer async XHR or Fetch.

Do not use synchronous XHR in `beforeunload`/`unload` to try sending end-of-session data. If you need to send telemetry upon page exit, consider `navigator.sendBeacon()` or `fetch` with `keepalive` within data limits and requirements.

## 14. Building an XHR helper with error handling

`GET` JSON helper example:

    function getJson(url, options = {}) {
      return new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open("GET", url, true);
        xhr.responseType = "json";
        xhr.timeout = options.timeout ?? 10000;

        xhr.setRequestHeader("Accept", "application/json");

        xhr.addEventListener("load", () => {
          if (xhr.status >= 200 && xhr.status < 300) {
            resolve(xhr.response);
            return;
          }

          reject(new Error("HTTP " + xhr.status));
        });

        xhr.addEventListener("error", () => {
          reject(new Error("Network or browser policy error"));
        });

        xhr.addEventListener("timeout", () => {
          reject(new Error("Request timed out"));
        });

        xhr.addEventListener("abort", () => {
          reject(new DOMException("Request aborted", "AbortError"));
        });

        xhr.send();
      });
    }

Usage:

    try {
      const products = await getJson("/api/products");
      renderProducts(products);
    } catch (error) {
      showSafeErrorMessage(error.message);
    }

In a production helper:

- Validate URLs to call only intended endpoints.
- Handle status 204 or `null` responses if the API may return an empty body.
- Validate the JSON schema.
- Do not display raw server errors containing stack traces or sensitive data.
- If UI cancellation is needed, return or retain an XHR reference to call `abort()`.
- Avoid automatic retries on state-changing requests without an idempotency key.

### Retries and idempotency

Do not retry an order-creation or payment `POST` merely because the client did not receive a response. The server may already have processed the request before the connection dropped.

For operations requiring retries:

- Design idempotency keys on the server.
- Define methods and semantics clearly.
- Bound retry counts and use backoff.
- Do not blindly retry 4xx errors such as validation/authorization failures.
- On timeouts, verify business state before resending the operation.

## 15. Comparing XMLHttpRequest and the Fetch API

| Aspect | XMLHttpRequest | Fetch |
| --- | --- | --- |
| API | Events/callbacks and `readyState` | Promise |
| Reading response | `response`, `responseText` | `Response.json()`, `text()`, `blob()` |
| Upload progress | Has `xhr.upload` progress event | Standard Fetch lacks a widely available equivalent upload progress event |
| Download progress | Has `progress` event | Can read stream body |
| Cancelling request | `xhr.abort()` | `AbortController` |
| Timeout | `timeout` property | Typically uses `AbortController`/`AbortSignal.timeout` |
| CORS/credentials | `withCredentials` | `credentials` |
| HTTP 404/500 | Fires `load`; must check `status` | Promise still resolves; must check `response.ok`/`status` |
| Synchronous mode | Legacy API exists, should not be used on main thread | No synchronous Fetch |
| Response headers | `getResponseHeader()` | `Headers` API |

Fetch is the right choice for most new requests because the Promise API pairs cleanly with `async`/`await`. XHR remains useful when upload progress is needed or when integrating with legacy codebases.

Both APIs are subject to the Same-Origin Policy, CORS, CSP `connect-src`, cookie policy, and server controls. Switching from XHR to Fetch does not automatically fix authorization, CSRF, or XSS vulnerabilities.

## 16. Testing XHR with Chrome DevTools

Perform testing on local/staging using mock accounts and test data.

### Step 1 — Observe requests

1. Open DevTools → Network.
2. Select the Fetch/XHR filter.
3. Perform actions in the application.
4. Select a request and inspect URL, method, status, request headers, and response.
5. Check Initiator to locate the code creating the XHR.

### Step 2 — Distinguish HTTP errors from network/CORS errors

Create two test cases in the test environment:

- Endpoint returns HTTP 404: XHR still fires `load` and `status` is 404.
- Cross-origin endpoint without valid CORS: the browser blocks JavaScript from reading the response and XHR may fire `error` with status `0`.

Inspect Console and Network. Do not conclude the server did not receive the request solely because JavaScript reports CORS; a simple request may have reached the server.

### Step 3 — Inspect preflight

Send a cross-origin request with `Content-Type: application/json` or a custom header. Observe `OPTIONS` in Network:

- `Origin`.
- `Access-Control-Request-Method`.
- `Access-Control-Request-Headers`.
- `Access-Control-Allow-Origin`.
- `Access-Control-Allow-Methods`.
- `Access-Control-Allow-Headers`.

If preflight fails, the browser does not send the actual request in that flow.

### Step 4 — Inspect credentials

In staging:

1. Call a cross-origin API with `withCredentials=false`.
2. Try with `withCredentials=true`.
3. Verify ACAO is a specific origin and ACAC=`true`.
4. Check whether cookies are sent according to `SameSite`/`Secure` and third-party cookie policies.
5. Do not use production cookies or real accounts for lab exercises.

### Step 5 — Inspect uploads

1. Upload a small test file using `FormData`.
2. Observe `xhr.upload` progress.
3. Abort the request mid-flight.
4. Check `abort`/`loadend` events.
5. Test an oversized file and confirm the server rejects it.

### Step 6 — Inspect CSP

In staging, temporarily remove the API host from `connect-src`. Confirm XHR is blocked by the browser and Console identifies the violated directive. Restore the policy after testing.

### Test matrix

| Test case | Condition | Expected result |
| --- | --- | --- |
| Same-origin GET | Endpoint returns JSON 200 | `load`, status 200, JSON response |
| HTTP 404 | Server returns 404 | `load` still runs; application handles status |
| HTTP 500 | Server returns 500 | `load` runs; not treated as success |
| Blocked by CORS | Cross-origin missing valid ACAO | `error`/status 0, response unreadable |
| Preflight succeeds | `OPTIONS` allows method/headers | Browser sends actual request |
| Preflight fails | Server rejects method/headers | Actual request blocked by browser |
| Credentialed CORS | `withCredentials` true, specific ACAO, ACAC true | Cookies sent only if cookie policy permits |
| Wildcard with credentials | ACAO `*` and ACAC `true` | Browser rejects response |
| Timeout | Server slower than `xhr.timeout` | `timeout` then `loadend` |
| Abort | Call `xhr.abort()` | `abort` then `loadend` |
| Upload progress | `FormData` file large enough | `xhr.upload` fires `progress` when possible |
| CSP `connect-src` | API host excluded from policy | Browser blocks request per CSP |
| Response XSS | Response contains test HTML string | `textContent` displays literally, does not execute |
| Retry POST | Network drops response after server processed | Do not resend blindly; use idempotency/status check |

## 17. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking `readyState === DONE` means HTTP success | May render 404/500 responses | Check `status` and schema |
| Thinking `load` only fires for 2xx | Misses HTTP error handling | Separate `load` from `status` |
| Assuming CORS error means server never received request | Simple requests may have been sent | Check server logs and Network |
| Setting headers after `send()` | `InvalidStateError` or headers not applied | Set after `open` and before `send` |
| Manually setting `Cookie`/`Origin` | Browser forbids certain header names | Let the browser manage cookies and `Origin` |
| Sending `FormData` while setting multipart `Content-Type` | Wrong boundary, server fails to parse | Let the browser set `Content-Type` |
| Using `withCredentials` to bypass `SameSite` | Cookies can still be blocked by browser | Check cookie attributes and third-party policies |
| Thinking CORS prevents CSRF | Simple requests can still be sent | CSRF tokens, `SameSite`, and `Origin` validation |
| Assigning `responseText` to `innerHTML` | DOM XSS | Use `textContent` or a proper sanitizer |
| Using synchronous XHR | Freezes UI and deprecated behavior | Use async XHR or Fetch |
| Retrying `POST` after timeout | Creates duplicate transactions | Idempotency keys and state verification |
| Ignoring `abort`/`timeout` events | UI stuck in loading state | Handle `loadend` and request state |
| Reading `Set-Cookie` via `getResponseHeader` | Cannot access forbidden response header | Let browser handle cookies; inspect cookies via DevTools |

## 18. Review questions

**Question 1.** Can XHR read a cross-origin response simply because the server returns HTTP 200?

**Answer:** No. The browser still requires valid CORS for JavaScript to read cross-origin responses.

**Question 2.** Does `readyState === DONE` mean the request succeeded?

**Answer:** No. The request could end with HTTP 404/500, a network error, timeout, or abort. Check events and `status`.

**Question 3.** What is the default of `withCredentials` for cross-origin XHR?

**Answer:** Defaults to `false`. If cross-origin credentials are needed, set `true` before `send` and the server must configure a specific ACAO and ACAC `true`; cookies remain subject to `SameSite` and browser privacy policies.

**Question 4.** Does CORS prevent CSRF?

**Answer:** No. CORS primarily controls JavaScript reading responses. Simple requests can still be sent; state-changing endpoints require CSRF defense.

**Question 5.** Why should you not set `Content-Type` manually when sending `FormData`?

**Answer:** The browser needs to generate a multipart boundary and attach it to `Content-Type`. Setting the header manually usually omits the proper boundary.

**Question 6.** Where is XHR upload progress listened for?

**Answer:** Via `xhr.upload`, while `progress` on `xhr` tracks receiving the response.

**Question 7.** Should synchronous XHR be used on the main thread?

**Answer:** No. It blocks the UI, is deprecated, and is restricted in many cases. Use async XHR or Fetch.

**Question 8.** Why should `responseText` not be passed into `innerHTML`?

**Answer:** Responses can contain HTML or untrusted input; `innerHTML` can create DOM XSS. Use `textContent` or a vetted sanitizer.

## 19. Summary

XMLHttpRequest is an API for sending HTTP requests from JavaScript with an asynchronous lifecycle, `readyState` states, and events to track loading, errors, timeouts, aborts, and progress. Configure requests in order: `open`, set headers/`responseType`/`timeout`, then `send`; when handling results, distinguish HTTP status from network or CORS errors.

XHR still adheres to the Same-Origin Policy, CORS, cookie policies, and CSP `connect-src`. `withCredentials` only permits the browser to participate in sending/receiving cross-origin credentials when server and cookie policies allow; it does not bypass `SameSite` or third-party cookie restrictions. CORS is not authorization and does not replace CSRF defense.

For responses, validate data and schemas before use; use `textContent` instead of `innerHTML` for untrusted text. File uploads must be validated on the server. Avoid synchronous XHR, blind `POST` retries, and storing credentials in URLs. Use DevTools to verify preflights, request headers, cookie behavior, CSP, progress, and actual errors.

## References

1. [WHATWG — XMLHttpRequest Standard](https://xhr.spec.whatwg.org/): XHR specification, lifecycle, events, requests, and responses.
2. [MDN — XMLHttpRequest](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest): API guide and usage examples.
3. [MDN — Using XMLHttpRequest](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest_API/Using_XMLHttpRequest): requests, responses, uploads, and progress.
4. [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): preflight, credentials, and response headers.
5. [MDN — CSP connect-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/connect-src): controlling XHR, Fetch, and script-initiated connections.
6. [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF tokens, cookies, and request validation.
