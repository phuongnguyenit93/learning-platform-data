# Fetch API: Sending Requests and Handling Responses Safely

## 1. What is the Fetch API?

The **Fetch API** is the modern JavaScript interface for sending HTTP requests and receiving responses from network resources. It is used to call backends, load JSON, submit forms, download files, read streams, and communicate with other endpoints. Fetch operates asynchronously and returns a Promise.

Simple example:

~~~js
const response = await fetch("/api/profile");
const profile = await response.json();

console.log(profile);
~~~

When running in an HTTPS page, a relative URL is resolved against the document's URL. If the page is at `https://app.example.test`, the request above typically calls `https://app.example.test/api/profile`.

The Fetch API provides these primary objects:

- `Request`: describes a request including URL, method, headers, body, and options.
- `Response`: represents the received response, including status, headers, body, and metadata.
- `Headers`: manages request/response headers.
- `AbortController` and `AbortSignal`: cancels a request or a group of asynchronous tasks.
- `ReadableStream`: reads or processes data incrementally when supported by the browser and response.

Fetch is a client-side API. It is subject to browser policies such as Same-Origin Policy, CORS, CSP, mixed content, cookie policy, and service worker interception. A successful `fetch` call does not prove the user is authorized to access the data; the backend must still authenticate and authorize requests.

This lesson belongs to the **Fetch and XMLHttpRequest** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. The module analyzes security boundaries between the browser, origin, cookies, and web applications, and studies the Same-Origin Policy, CORS, XSS, CSRF, clickjacking, CSP, Trusted Types, and security headers. This lesson focuses on the Fetch API: creating requests, handling responses, managing bodies/headers, credentials, CORS, caching, redirects, cancelling requests, network errors, and secure practices.

### Learning Objectives

After this lesson, learners can:

1. Create requests using `fetch()`, `Request`, and `RequestInit` options.
2. Distinguish network errors from HTTP error statuses.
3. Inspect `Response.ok`, `status`, `headers`, and content type.
4. Read JSON, text, `Blob`, `ArrayBuffer`, `FormData`, and streams.
5. Send JSON, `URLSearchParams`, `FormData`, and files.
6. Understand that a body can only be read once and how to use `clone()`.
7. Configure method, headers, credentials, mode, and redirect.
8. Distinguish CORS, preflight, SOP, CSP, and mixed content.
9. Use `AbortController` to cancel requests and manage timeouts.
10. Design bounded retries that respect idempotency and `Retry-After`.
11. Handle caching, referrer policy, and sensitive data.
12. Debug requests with DevTools and build a controlled API client.

## 2. Fetch operates on the Promise model

Calling `fetch()` returns a `Promise<Response>`. The Promise typically resolves when the browser receives the response headers, even if the server returns an HTTP status such as 400, 401, 404, or 500.

Example:

~~~js
const response = await fetch("/api/not-found");

console.log(response.status); // 404
console.log(response.ok);     // false
~~~

The code does not automatically enter `catch` merely because the server returned 404. This is an important difference compared to some HTTP client libraries.

### 2.1. When does Fetch reject?

Fetch typically rejects when the request cannot complete at the Fetch/network layer, for example:

- DNS, connection, or TLS errors.
- The request is blocked by the browser due to CORS.
- Mixed content or CSP blocks the request.
- An invalid URL or request configuration error.
- The request is cancelled via an `AbortSignal`.
- Certain underlying errors that prevent the browser from producing a response.

Browsers typically do not expose sensitive details of CORS errors to JavaScript. The application may only receive a `TypeError` or a generic fetch error. Use Console and Network to find the policy that actually caused the error.

### 2.2. HTTP status is not a network error

Common handling pattern:

~~~js
const response = await fetch("/api/orders");

if (!response.ok) {
  throw new Error("HTTP error: " + response.status);
}

const orders = await response.json();
~~~

`Response.ok` is `true` for statuses in the 200–299 range. `304 Not Modified` is a status used in conditional requests; the browser's HTTP cache usually combines the stored response with the revalidation result, so scripts typically receive a usable representation rather than having to manually handle a raw 304 response.

Do not ignore the status and call `response.json()` as if every response were successful JSON. An API may return `204 No Content`, an HTML error page from a proxy, or a JSON error payload with a 4xx/5xx status.

## 3. Creating requests with `fetch()`

Basic syntax:

~~~js
fetch(input, init);
~~~

- `input` is a URL string or a `Request` object.
- `init` is an options object to configure `method`, `headers`, `body`, `mode`, `credentials`, `cache`, `redirect`, `signal`, and other properties.

Example:

~~~js
const response = await fetch("/api/orders?limit=20", {
  method: "GET",
  headers: {
    Accept: "application/json"
  },
  credentials: "same-origin"
});
~~~

If `init` omits a property, Fetch can use the property from the input `Request` or the default value. When explicit behavior is needed, declare important options explicitly.

### 3.1. Using `URL` and `URLSearchParams`

Do not build query strings by manual string concatenation if values may contain spaces, `&`, `=`, or Unicode characters.

~~~js
const url = new URL("/api/search", window.location.origin);
url.search = new URLSearchParams({
  q: "browser security",
  page: "2",
  sort: "recent"
}).toString();

const response = await fetch(url);
~~~

`URLSearchParams` encodes query values according to URL rules. If the URL or origin comes from untrusted input, validate the protocol and allowlist the origin before sending the request.

### 3.2. The `Request` object

You can construct a `Request` first and pass it into `fetch`:

~~~js
const request = new Request("/api/profile", {
  method: "GET",
  headers: {
    Accept: "application/json"
  }
});

const response = await fetch(request);
~~~

`Request` is useful when reusing configuration or passing a request between functions. A `Request`'s body may be a stream and is typically consumable only once; do not assume the same `Request` can be fetched repeatedly after its body has been used.

### 3.3. Configuration precedence

When passing a `Request` together with `init`, properties in `init` can override the corresponding configuration on the `Request` according to constructor/fetch rules. Construct requests in one clear place and avoid ad-hoc option merging that unexpectedly alters `method`, `credentials`, or `headers`.

## 4. Methods and HTTP semantics

Common methods:

| Method | Common purpose | Notes |
| --- | --- | --- |
| `GET` | Read a resource | Does not send a request body. |
| `HEAD` | Read headers/metadata | Response has no body. |
| `POST` | Create or perform an action | Usually not idempotent; retries must be controlled. |
| `PUT` | Create/replace state at a URI | Per HTTP semantics, idempotent if implemented properly by the server. |
| `PATCH` | Partial update | Idempotency depends on operation design. |
| `DELETE` | Delete a resource | The method is defined as idempotent, though implementation responses/side effects still need checking. |

`GET` example:

~~~js
const response = await fetch("/api/products", {
  method: "GET"
});
~~~

`DELETE` example:

~~~js
const response = await fetch("/api/products/42", {
  method: "DELETE"
});
~~~

Do not attach a body to `GET` or `HEAD` out of habit. Browser Fetch does not support request bodies for these methods. For state-changing operations, the backend must authenticate, authorize, validate data, and protect against CSRF when using cookie-based authentication.

## 5. Request headers

Headers carry request metadata such as desired data format, content type, authorization, and cache conditions.

~~~js
const response = await fetch("/api/profile", {
  headers: {
    Accept: "application/json",
    "X-Request-ID": "req-demo-001"
  }
});
~~~

Header names are case-insensitive per HTTP. Certain headers are browser-controlled or forbidden from being set by script, such as `Host`, `Cookie`, `Content-Length`, and certain connection headers. The browser automatically manages headers such as `Origin` and `Cookie` according to request context.

### 5.1. Using the `Headers` object

~~~js
const headers = new Headers();

headers.set("Accept", "application/json");
headers.set("X-Request-ID", "req-demo-001");

const response = await fetch("/api/profile", { headers });
~~~

The `Headers` API normalizes and guards headers according to their corresponding guard. Some headers cannot be set from page JavaScript; do not attempt to bypass this restriction by renaming headers.

### 5.2. The `Authorization` header

If the API uses bearer tokens, the request may include:

~~~js
const response = await fetch("/api/private", {
  headers: {
    Authorization: "Bearer " + accessToken
  }
});
~~~

Only send tokens to trusted API origins over HTTPS. Do not put tokens in URLs, do not log tokens, and do not allow arbitrary user input to choose the API origin. Consider an `HttpOnly`/`Secure`/`SameSite` session cookie architecture when appropriate; JavaScript-accessible bearer tokens can be stolen if XSS executes in the origin.

### 5.3. Do not set the `Cookie` header manually

Browser JavaScript cannot arbitrarily set the `Cookie` request header. The browser automatically decides which cookies are sent based on the cookie store, domain, path, `Secure`, `SameSite`, credentials mode, and privacy policies.

If cookie authentication is needed, configure server `Set-Cookie` attributes properly and set the appropriate `fetch` credentials mode. Do not attempt to send cookies via a custom header.

## 6. Sending JSON

JSON is commonly sent by serializing an object:

~~~js
const payload = {
  displayName: "An",
  notificationsEnabled: true
};

const response = await fetch("/api/profile", {
  method: "PATCH",
  headers: {
    "Content-Type": "application/json",
    Accept: "application/json"
  },
  body: JSON.stringify(payload)
});
~~~

`JSON.stringify()` produces a string. `Content-Type` tells the server the format of the request body.

### 6.1. Checking response status and body

~~~js
if (!response.ok) {
  const message = await response.text();
  throw new Error("API error " + response.status + ": " + message);
}

const result = await response.json();
~~~

In production, do not expose the entire error response to the UI or logs if it may contain stack traces, PII, or internal data. Translate errors into safe messages and appropriate correlation IDs.

### 6.2. JSON parsing can fail

`response.json()` reads the body and then parses JSON. It rejects if the body is invalid or cannot be read.

Common cases:
- The server returns an HTML error page.
- The response is empty while the code still calls `json()`.
- A proxy returns a login page instead of API JSON.
- The JSON is truncated or malformed.
- The response body has already been consumed earlier.

Check status, content type, and API conventions. For `204 No Content`, do not call `json()`.

## 7. Sending `FormData` and file uploads

`FormData` is suitable for sending form fields and files as `multipart/form-data`:

~~~js
const formData = new FormData();

formData.append("title", "Avatar");
formData.append("avatar", fileInput.files[0]);

const response = await fetch("/api/avatar", {
  method: "POST",
  body: formData
});
~~~

The browser automatically generates the multipart boundary and corresponding `Content-Type`. **Do not manually set `Content-Type: multipart/form-data`** on this request because the header must include the browser-generated boundary. Overriding it manually can prevent the server from parsing the body.

### 7.1. `FormData` from an HTML form

~~~js
const form = document.querySelector("#profile-form");
const formData = new FormData(form);

const response = await fetch(form.action, {
  method: form.method || "POST",
  body: formData
});
~~~

`FormData` collects named, submittable controls according to form rules. Validate data on the client to improve UX, but the server must verify file type, size, content, access permissions, and filename.

### 7.2. File uploads and limitations

The client can check size/type to report errors early, but MIME metadata from the client is untrusted. The server must verify file contents, enforce size limits, store files safely, and prevent uploaded file execution.

The Fetch API does not have a widespread browser upload progress event equivalent to `XMLHttpRequest.upload.onprogress`. If the UI requires detailed upload progress with broad compatibility, `XMLHttpRequest` remains a practical option for the upload part.

## 8. `URLSearchParams` and `form-urlencoded`

To send `application/x-www-form-urlencoded` data:

~~~js
const body = new URLSearchParams({
  username: "an",
  remember: "true"
});

const response = await fetch("/login/preferences", {
  method: "POST",
  headers: {
    "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"
  },
  body
});
~~~

`URLSearchParams` automatically encodes keys/values in form URL-encoded format. Do not concatenate strings manually if data contains special characters.

This format is commonly used with legacy form endpoints. Authentication and CSRF defenses must still be handled according to server design.

## 9. Reading a `Response`

Fetch returns a `Response` object. Commonly used properties:

| Property | Meaning |
| --- | --- |
| `status` | HTTP status code. |
| `statusText` | Status text provided by the browser; may be empty or unhelpful. |
| `ok` | `true` if `status` is in 200–299. |
| `headers` | Response headers that scripts are allowed to read. |
| `url` | Final URL of the response after redirects in typical cases. |
| `redirected` | Indicates whether the request was redirected. |
| `type` | Response type such as `basic`, `cors`, `opaque`, or `opaqueredirect`. |
| `body` | `ReadableStream` of the response body if present. |
| `bodyUsed` | Indicates whether the body has been consumed. |

Example:

~~~js
console.log({
  status: response.status,
  ok: response.ok,
  url: response.url,
  redirected: response.redirected,
  type: response.type
});
~~~

Cross-origin response headers are restricted by CORS. The server may need `Access-Control-Expose-Headers` for JavaScript to read headers outside the safelisted response headers.

## 10. Reading JSON, text, `Blob`, and `ArrayBuffer`

The response body has common consumption methods:

| Method | Result |
| --- | --- |
| `json()` | Parses the body into a JavaScript value. |
| `text()` | Reads the body as a string. |
| `blob()` | Reads as a `Blob`. |
| `arrayBuffer()` | Reads as an `ArrayBuffer`. |
| `formData()` | Parses form data when the response is suitable. |
| `bytes()` | Returns a `Uint8Array` in browsers supporting this newer API. |

Text example:

~~~js
const response = await fetch("/health");
const text = await response.text();
~~~

Image download example:

~~~js
const response = await fetch("/images/banner.png");

if (!response.ok) {
  throw new Error("Failed to load image");
}

const imageBlob = await response.blob();
const objectUrl = URL.createObjectURL(imageBlob);

imageElement.src = objectUrl;
~~~

When the object URL is no longer needed, call `URL.revokeObjectURL()` to release resources. Do not create object URLs repeatedly without cleanup.

### 10.1. A response body can only be read once

The body is a stream. After calling `json()`, `text()`, `blob()`, or `reader.read()`, the body is typically marked as used. Calling a second consumption method on the same `Response` will fail.

~~~js
const response = await fetch("/api/profile");

const data = await response.json();
// Do not call response.text() afterward.
~~~

If you need to read the same response in two branches, clone it before consuming:

~~~js
const response = await fetch("/api/profile");
const copy = response.clone();

const data = await response.json();
const raw = await copy.text();
~~~

`clone()` creates a duplicate response/stream via the tee mechanism. With large bodies, reading both branches can increase memory and buffering; clone only when truly needed.

## 11. Streaming responses

`Response.body` can be a `ReadableStream`. Instead of waiting to download the entire body before processing, the application can read chunk by chunk.

~~~js
const response = await fetch("/api/export");

if (!response.ok || !response.body) {
  throw new Error("Response cannot be streamed");
}

const reader = response.body.getReader();

while (true) {
  const { done, value } = await reader.read();

  if (done) break;

  processChunk(value);
}
~~~

`value` is typically a `Uint8Array`. The application can decode text using `TextDecoder` or pass the data to an appropriate parser.

### 11.1. Backpressure and cancel

`ReadableStream` lets the consumer control the reading pace. If the remaining data is no longer needed, you can cancel the reader:

~~~js
await reader.cancel("No longer need to download");
~~~

Handle stream read errors and release the reader when done. Do not keep all chunks in an array if the goal is processing large data within bounded memory.

### 11.2. Decoding text chunk by chunk

A chunk does not necessarily end on a UTF-8 character boundary. Use `TextDecoder` with the streaming option to retain incomplete bytes between chunks:

~~~js
const decoder = new TextDecoder();
let output = "";

while (true) {
  const { done, value } = await reader.read();

  if (done) {
    output += decoder.decode();
    break;
  }

  output += decoder.decode(value, { stream: true });
}
~~~

For very large data, process segments incrementally rather than concatenating everything into one huge string.

## 12. Body as a lifecycle-bound resource

A request body can be a string, `Blob`, `FormData`, `URLSearchParams`, `ArrayBuffer`, `TypedArray`, `DataView`, or `ReadableStream` depending on type and browser support.

Some bodies are streams and can only be consumed once. When retrying a request that has a body, recreate the body or construct a new `Request` from the source data; do not assume an old stream body can be replayed.

### 12.1. Streaming upload

Some browsers support sending a `ReadableStream` as a request body. For streaming requests, the Fetch implementation requires the `duplex: "half"` option:

~~~js
const stream = createUploadStream();

const response = await fetch("/api/upload-stream", {
  method: "POST",
  body: stream,
  duplex: "half"
});
~~~

Streaming uploads also have compatibility limits and restrictions around request mode/redirect. Check target browsers before using; for normal uploads, `Blob`, `File`, or `FormData` is usually simpler. Do not assume a stream body can be replayed after an error.

Especially for large file uploads, consider chunked/resumable uploads at the application layer. Fetch does not automatically provide a mechanism to resume an interrupted upload.

## 13. Credentials and cookies

Fetch has a `credentials` option to control sending credentials and handling `Set-Cookie`:

| Value | General behavior |
| --- | --- |
| `same-origin` | Sends credentials for same-origin requests; this is the default. |
| `include` | Allows sending credentials even cross-origin, subject to cookie/browser policy. |
| `omit` | Does not send credentials and does not process credentials in the normal mode. |

Same-origin example:

~~~js
const response = await fetch("/api/account", {
  credentials: "same-origin"
});
~~~

Cross-origin example requiring cookies:

~~~js
const response = await fetch("https://api.example.test/account", {
  credentials: "include"
});
~~~

`credentials: "include"` does not guarantee cookies will definitely be sent. Cookies also depend on `Domain`, `Path`, `Secure`, `SameSite`, partitioning, and the browser's third-party cookie policy.

### 13.1. `Set-Cookie` cannot be read from JavaScript

`Set-Cookie` is a forbidden response header name. JavaScript cannot read the `Set-Cookie` value via `response.headers.get("Set-Cookie")`. The browser handles cookies per cookie policy.

To create a secure session cookie, the server typically uses:

~~~http
Set-Cookie: session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

`HttpOnly` prevents page JavaScript from reading the cookie via `document.cookie`. It does not stop the browser from automatically sending the cookie in eligible requests and does not replace CSRF defense.

### 13.2. Credentials and CORS

When a cross-origin request uses `credentials: "include"`, the server needs to return:
- `Access-Control-Allow-Origin` with a specific origin, not wildcard `*`.
- `Access-Control-Allow-Credentials: true`.
- `Vary: Origin` if the response varies by `Origin`.

Do not arbitrarily reflect `Origin` without checking an allowlist. CORS is not authorization; the server must still verify the user and access permissions.

## 14. CORS and preflight

The Same-Origin Policy restricts scripts from reading responses from another origin. CORS is the mechanism where servers use response headers to allow browsers to share cross-origin responses with scripts.

Example:
- App: `https://app.example.test`
- API: `https://api.example.test`

This is cross-origin because the hosts differ. Fetch defaults to `cors` mode for normal script-initiated requests.

### 14.1. Simple requests and preflight

Some CORS requests can be sent directly if they meet safelisted method, header, and content-type conditions. Requests that do not satisfy these conditions may require an `OPTIONS` preflight before the main request.

For example, JSON with a custom header typically triggers a preflight:

~~~js
fetch("https://api.example.test/orders", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "X-Request-ID": "req-123"
  },
  body: JSON.stringify({ productId: 42 })
});
~~~

The browser may send `OPTIONS` and check headers such as:
- `Access-Control-Request-Method`.
- `Access-Control-Request-Headers`.
- `Origin`.

The server responds with appropriate `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, and `Access-Control-Allow-Headers`.

### 14.2. Preflight is not a CSRF defense

Some cross-origin requests can be sent without preflight. CORS primarily controls whether scripts can read the response, and does not replace CSRF protection mechanisms.

If the application uses automatically sent cookies, state-changing endpoints need appropriate CSRF protection such as tokens, `Origin`/Fetch Metadata validation, `SameSite` cookies, and proper method design. Do not rely on JSON requests typically triggering preflight to assume an API is safe from CSRF.

### 14.3. Exposing response headers

Some response headers are not readable by cross-origin scripts by default. The server can declare:

~~~http
Access-Control-Expose-Headers: X-Request-ID, Content-Disposition
~~~

Do not expose all headers unnecessarily. In particular, never put credentials or internal metadata in headers just for the frontend to read.

## 15. `mode`: `cors`, `same-origin`, and `no-cors`

Fetch Request `mode` controls how a request handles cross-origin boundaries:

| Mode | Behavior |
| --- | --- |
| `cors` | Allows cross-origin requests per CORS; this is the common mode for page fetches. |
| `same-origin` | If the URL is cross-origin, the request is rejected. |
| `no-cors` | Restricts the request and typically returns an opaque response for cross-origin requests. |

Same-origin-only example:

~~~js
const response = await fetch("/api/private", {
  mode: "same-origin"
});
~~~

### 15.1. `no-cors` does not bypass CORS or mixed content

`no-cors` is not a way to read cross-origin responses. An opaque response typically has type `opaque`, status `0`, hidden headers, and a body unreadable from JavaScript.

`no-cors` requests are also restricted in methods and headers. It does not turn an HTTP endpoint into HTTPS and does not bypass mixed content blocking.

Use `no-cors` only for specific cases that need to send a request without reading the response and fit the opaque response model, such as certain cache/resource use cases. Do not use it to fix CORS errors on JSON APIs.

## 16. CSP `connect-src` and mixed content

The CSP directive `connect-src` restricts the destinations a document can connect to using `fetch`, `XMLHttpRequest`, `WebSocket`, `EventSource`, and `Beacon`.

Example:

~~~http
Content-Security-Policy: default-src 'self'; connect-src 'self' https://api.example.test wss://realtime.example.test
~~~

If the API host is not in the allowlist, the browser may block it under CSP even if the endpoint uses HTTPS and has valid CORS.

An HTTPS page calling an HTTP API is mixed content, and modern browsers block insecure Fetch/XHR requests. CORS headers do not make HTTP a secure connection. Use HTTPS for APIs and ensure redirect chains do not downgrade to HTTP.

CSP `connect-src`, CORS, and mixed content are different layers; a request may pass one layer and be blocked by another.

## 17. Redirect behavior

Fetch defaults to `redirect: "follow"`, meaning the browser automatically follows redirects within Fetch/CORS/security rules.

Options:

| Value | Behavior |
| --- | --- |
| `follow` | Automatically follows redirects; default. |
| `error` | Rejects if the response is a redirect. |
| `manual` | Returns the redirect response in manual mode; in browsers this may be `opaqueredirect` and prevents scripts from reading cross-origin `Location`. |

Reject-redirect example:

~~~js
const response = await fetch("/api/data", {
  redirect: "error"
});
~~~

`redirect: "manual"` is not a way to read every `Location` header or evade CORS. Browsers enforce limits so cross-origin redirect information is not leaked. If an API needs to return a business outcome, design an explicit JSON response rather than unexpected redirects.

### 17.1. Redirects can change the method

Redirect statuses 301, 302, 303, 307, and 308 have different semantics regarding keeping or changing the method/body. The browser processes them per Fetch/HTTP rules. For state-changing APIs, avoid unnecessary redirects; inspect the Network redirect chain and ensure requests are not redirected to unexpected origins.

### 17.2. Do not trust arbitrary redirect URLs

If the server accepts a `returnTo`/`next` URL from the user, allowlist the destination. Open redirects can send users to spoofed sites and leak data in some flows. Clients should also validate URLs to which the application explicitly navigates.

## 18. Cache mode and HTTP caching

Fetch has a `cache` option controlling how a request interacts with the browser's HTTP cache:

| Value | General meaning |
| --- | --- |
| `default` | The browser applies normal HTTP caching rules. |
| `no-store` | Bypasses the cache and does not store the response in the HTTP cache under this Fetch mode. |
| `reload` | Bypasses the cache when fetching the response, though it can update the cache. |
| `no-cache` | May use the cache but requires revalidation when appropriate; not synonymous with not storing. |
| `force-cache` | Prefers a cached response if available, even a stale one per cache conditions. |
| `only-if-cached` | Retrieves only from the cache; Fetch requires `mode` to be `same-origin`. |

Example:

~~~js
const response = await fetch("/api/catalog", {
  cache: "no-cache"
});
~~~

### 18.1. `no-cache` differs from `no-store`

- `no-cache`: the response may be stored, but must be revalidated before reuse per HTTP rules.
- `no-store`: instructs not to store the response in the HTTP cache under the corresponding mode.

The names are easily confused. For sensitive data, the server must set an appropriate `Cache-Control`; do not rely solely on client fetch options. Other caches such as Cache Storage and service workers have their own logic.

### 18.2. Personal data and caching

Responses containing account or transaction information need an explicit cache policy, such as `Cache-Control: no-store` when you do not want the browser HTTP cache to store them. Do not cache sensitive responses in Cache Storage without an offline reason, and control user namespaces and cleanup.

Logout must handle the server session, cookies, and client stores that may still retain personal data.

## 19. `referrer` and `referrerPolicy`

Fetch can control referrer behavior using `referrer` and `referrerPolicy` within browser limits.

Example:

~~~js
const response = await fetch("https://api.example.test/data", {
  referrerPolicy: "strict-origin-when-cross-origin"
});
~~~

Common policies:

- `no-referrer`: does not send `Referer`.
- `origin`: sends only the origin.
- `strict-origin`: sends the origin when not downgrading.
- `strict-origin-when-cross-origin`: typically sends the full referrer same-origin and only the origin cross-origin when safe.
- `same-origin`: sends the referrer only for same-origin requests.
- `no-referrer-when-downgrade`: legacy policy; should not be chosen by default for new applications.

Referrers can contain sensitive paths/queries if URLs are poorly designed. Do not put tokens or secrets in URLs; apply referrer policy at the document/server level and on requests when specifically needed.

## 20. `AbortController`: cancelling requests

Fetch has no default timeout. Use `AbortController` to cancel requests when the user leaves the screen, changes a query, or the request takes too long.

~~~js
const controller = new AbortController();

try {
  const responsePromise = fetch("/api/search?q=browser", {
    signal: controller.signal
  });

  // Simulate cancellation from a UI Cancel button.
  controller.abort();
  await responsePromise;
} catch (error) {
  if (error.name === "AbortError") {
    console.log("User cancelled the request");
  } else {
    throw error;
  }
}
~~~

When the signal is aborted, the `fetch` Promise normally rejects with `AbortError`. If response headers have already been received while the body is still being read, aborting can also cancel the body read.

### 20.1. Timeouts with `AbortSignal.timeout`

Browsers supporting `AbortSignal.timeout()` can use:

~~~js
const response = await fetch("/api/report", {
  signal: AbortSignal.timeout(5000)
});
~~~

This API may not exist in some browsers/versions. Use feature detection or an `AbortController` combined with an application-managed timer if compatibility is needed.

### 20.2. Combining multiple abort signals

Where supported, `AbortSignal.any()` can combine a user-cancellation signal and a timeout signal:

~~~js
const controller = new AbortController();
const timeoutSignal = AbortSignal.timeout(8000);

const signal = AbortSignal.any([
  controller.signal,
  timeoutSignal
]);

const response = await fetch("/api/search", { signal });
~~~

Check support before using in target browsers. Do not swallow every abort error as a server error; the UI should distinguish intentional user cancellation from timeouts.

### 20.3. Cancelling does not mean the server definitely has not processed the request

The browser cancelling waiting/reading of a request or response does not guarantee the server has not received the request or executed side effects. For a payment or order-creation `POST`, the server may already have processed it before the client aborted.

Use idempotency keys and a status endpoint to determine transaction outcomes. Do not automatically resend a non-idempotent operation merely because the client received an `AbortError`.

## 21. Structured error handling

An API client should distinguish:
- Network/CORS/CSP/TLS failure: `fetch` rejects with no readable `Response`.
- Abort: the request was cancelled or timed out.
- HTTP error: a `Response` exists, but the status is unsuccessful.
- Parse error: the response body does not match the expected format.
- Application error: valid JSON, but business logic returns an error result.

Helper example:

~~~js
async function fetchJson(url, options = {}) {
  let response;

  try {
    response = await fetch(url, {
      ...options,
      headers: {
        Accept: "application/json",
        ...options.headers
      }
    });
  } catch (error) {
    if (error.name === "AbortError" || error.name === "TimeoutError") {
      throw error;
    }

    throw new Error("Unable to connect to API");
  }

  const contentType = response.headers.get("content-type") || "";

  if (!response.ok) {
    const requestId = response.headers.get("x-request-id");
    throw new Error(
      "API returned HTTP " + response.status +
      (requestId ? " (request " + requestId + ")" : "")
    );
  }

  if (response.status === 204) {
    return null;
  }

  if (!contentType.includes("application/json")) {
    throw new TypeError("API did not return expected JSON");
  }

  return response.json();
}
~~~

This helper is a minimal example. A real application must manage header merging, bodies, credentials, timeouts, and error schemas per API contract. Do not include raw response bodies in user-facing messages or telemetry if they might contain sensitive data.

### 21.1. Reading JSON errors selectively

An API may return a JSON error body. If reading it is necessary, restrict allowed fields and do not serialize the entire response:

~~~json
{
  "code": "INVALID_INPUT",
  "message": "Invalid data",
  "requestId": "req-demo-001"
}
~~~

The UI should display only appropriate messages. Stack traces, SQL errors, internal hosts, and credentials should not be sent to the client.

## 22. Retries, backoff, and idempotency

Fetch does not automatically retry requests on network failure. Applications can perform bounded retries for transient errors, but must consider the HTTP method and business state.

Principles:
- Retrying `GET`/`HEAD` is generally safer if endpoints follow HTTP semantics.
- `PUT`/`DELETE` have idempotent semantics, though implementations still need verification.
- Do not automatically retry transaction-creating `POST` requests without an idempotency key or duplicate-prevention mechanism.
- Do not blindly retry `400`/`401`/`403` errors.
- Respect `Retry-After` when the server returns `429` or `503`.
- Use exponential backoff and jitter to avoid thundering herds of retrying clients.
- Do not retry an `AbortError` caused by explicit user cancellation.

Illustrative backoff example:

~~~js
function delay(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function retryDelay(response, fallbackMs) {
  const value = response.headers.get("Retry-After");
  if (!value) return fallbackMs;

  const seconds = Number(value);
  if (Number.isFinite(seconds)) {
    return Math.min(30000, Math.max(0, seconds * 1000));
  }

  const date = Date.parse(value);
  return Number.isNaN(date)
    ? fallbackMs
    : Math.min(30000, Math.max(0, date - Date.now()));
}

async function fetchGetWithRetry(makeRequest, maxAttempts = 3) {
  const retryableStatuses = new Set([429, 500, 502, 503, 504]);

  if (!Number.isInteger(maxAttempts) || maxAttempts < 1) {
    throw new TypeError("maxAttempts must be a positive integer");
  }

  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    // makeRequest creates a fresh Request for each attempt.
    const request = makeRequest();
    if (!(request instanceof Request) || !["GET", "HEAD"].includes(request.method)) {
      throw new TypeError("This example only retries GET or HEAD Requests");
    }

    const response = await fetch(request);

    if (!retryableStatuses.has(response.status) || attempt === maxAttempts - 1) {
      return response;
    }

    const fallback = 500 * Math.pow(2, attempt);
    const waitMs = retryDelay(response, fallback);
    await response.body?.cancel();
    await delay(Math.random() * waitMs);
  }
}

const response = await fetchGetWithRetry(
  () => new Request("/api/catalog", { method: "GET" })
);
~~~

This example only retries a `GET` that can be recreated from a request factory; it does not automatically retry every network or policy failure. For other requests, retry only when the endpoint is genuinely idempotent and the body can be recreated. Production code needs to combine cancellation signals, overall time limits, jitter, and `Retry-After` handling. Do not retry non-idempotent `POST` requests if the server does not yet support idempotency keys.

### 22.1. Idempotency keys

For transaction-creating operations that may need retries, the client sends a unique idempotency key per operation; the server stores results by key and ensures the same key does not produce duplicate side effects.

~~~js
const response = await fetch("/api/payments", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Idempotency-Key": "payment-attempt-demo-001"
  },
  body: JSON.stringify({ orderId: "order-42" })
});
~~~

Keys must be generated and managed per transaction rather than reusing one constant across all requests. The server must enforce idempotency semantics; merely sending the header from the client provides no guarantee on its own.

## 23. Fetch and CSRF

If the application authenticates with cookies, the browser can automatically send matching cookies with Fetch requests. A state-changing request may be triggered from another site depending on method, content type, credentials, and cookie policy.

CORS is not a CSRF countermeasure. Even if an attacking script cannot read the response, the request can still reach the server in eligible cases.

Coordinated defenses:
- Appropriate `SameSite` cookies.
- CSRF tokens for state-changing requests when required by the architecture.
- Server-side validation of `Origin` or Fetch Metadata.
- Never use `GET` for state-changing operations.
- Backend authentication and authorization.
- Validation of content type, schema, and resource permissions.

Fetch Metadata headers such as `Sec-Fetch-Site` can help the server identify cross-site requests, though a single header should not replace an entire CSRF defense.

## 24. Fetch and user-controlled URLs

Do not allow untrusted input to arbitrarily determine the API origin:

~~~js
const apiUrl = new URL(userProvidedUrl);
fetch(apiUrl, {
  headers: {
    Authorization: "Bearer " + accessToken
  }
});
~~~

If a user chooses an external host, the application could send tokens or sensitive data to that origin. Configure the API origin from a trusted environment and allowlist scheme/host/port.

Validation example:

~~~js
function buildApiUrl(path) {
  const base = new URL("https://api.example.test");
  const url = new URL(path, base);

  if (url.origin !== base.origin || url.protocol !== "https:") {
    throw new TypeError("Invalid API destination");
  }

  return url;
}
~~~

Do not concatenate URLs arbitrarily from query data, `localStorage`, or `postMessage`. If business logic needs to call multiple hosts, use an explicit allowlist and define which credentials are sent to each host.

## 25. Fetch, HTTPS, and mixed content

An HTTPS page calling an HTTP API is mixed content. Modern browsers block insecure Fetch/XHR requests; do not use `mode: "no-cors"` or CORS headers to bypass this.

~~~js
// Unsafe from an HTTPS page:
fetch("http://api.example.test/data");

// Use HTTPS:
fetch("https://api.example.test/data");

// Or same-origin via reverse proxy:
fetch("/api/data");
~~~

Check redirect chains: an HTTPS endpoint redirecting to HTTP can still be blocked. CSP `connect-src` restricts allowed connection hosts, while TLS authenticates the endpoint and encrypts requests/responses.

Do not automatically fall back from HTTPS to HTTP when certificates or endpoints fail. Fix TLS, DNS, proxy, or API configuration.

## 26. Service Workers can intercept Fetch

When a page falls within the scope of an active Service Worker, Fetch requests can fire `fetch` events and be handled by the worker. The worker can:
- Return a response from Cache Storage.
- Forward the request to the network.
- Combine cache and network.
- Return an offline fallback.
- Apply caching strategies by resource type.

Therefore, a response received from `fetch()` did not necessarily just come directly from the server. When debugging, check Application → Service Workers, Cache Storage, and Network to determine the response source.

A Service Worker cannot bypass browser security rules. It remains subject to origin, CORS, CSP/security policies, and Fetch limits.

## 27. `keepalive` and requests when a page exits

Fetch has a `keepalive` option for small requests that can continue after a document begins unloading:

~~~js
fetch("/api/telemetry", {
  method: "POST",
  body: JSON.stringify({ event: "page_exit" }),
  headers: {
    "Content-Type": "application/json"
  },
  keepalive: true
});
~~~

`keepalive` has size limits and does not guarantee delivery in every situation. For small telemetry, `navigator.sendBeacon()` may be more suitable. Do not use `keepalive` to upload large files or guarantee transaction completion.

Do not rely on `beforeunload` as the sole mechanism to save critical data. Save drafts continuously during user interaction and confirm critical results via the server.

## 28. Debugging the Fetch API with DevTools

When a request does not work:

1. Open DevTools → Network.
2. Filter by Fetch/XHR.
3. Inspect the Request URL, method, and status.
4. Check Request Headers, Payload, and Response.
5. Check Initiator to find the code creating the request.
6. If cross-origin, look for `OPTIONS` preflight and CORS response headers.
7. If no request appears or the browser marks it blocked, check Console for CSP, mixed content, or CORS errors.
8. Inspect the redirect chain and final URL.
9. Check Timing and cache source when a response looks stale.
10. Check service worker interception and Cache Storage.
11. Verify the response body has the expected content type/schema.
12. Verify cookies/credentials in the Cookies tab without copying credential values into tickets.

### 28.1. Distinguishing common failures

| Symptom | Where to check |
| --- | --- |
| `fetch` rejects with no `Response` | Network/TLS, CORS, CSP, mixed content, `AbortSignal`. |
| `401` response | Session/token and authentication server. |
| `403` response | Authorization, CSRF, or server policy. |
| `404` response | URL, route, and API deployment. |
| `429` response | Rate limit and `Retry-After`. |
| `500` response | Server logs via request ID, without logging secrets. |
| `json()` rejects | Empty body, HTML error, or malformed JSON. |
| Stale response | HTTP cache, Cache Storage, and Service Worker. |

`curl` can help inspect the server and redirects, but does not enforce the full browser CORS, CSP, cookie, and mixed content policies. Use a real browser to verify client behavior.

## 29. Example of a controlled API client

The following example restricts the API to a configured HTTPS origin, sets a default `Accept` header, allows callers to abort requests, and handles 204/HTTP errors:

~~~js
function createApiClient(baseUrl) {
  const base = new URL(baseUrl);

  if (base.protocol !== "https:") {
    throw new TypeError("API must use HTTPS");
  }

  return async function apiFetch(path, options = {}) {
    const url = new URL(path, base);

    if (url.origin !== base.origin) {
      throw new TypeError("API URL exceeds configured origin");
    }

    const headers = new Headers(options.headers);
    if (!headers.has("Accept")) {
      headers.set("Accept", "application/json");
    }

    const response = await fetch(url, {
      ...options,
      headers,
      credentials: options.credentials ?? "same-origin",
      redirect: options.redirect ?? "error"
    });

    if (!response.ok) {
      throw new Error("API returned HTTP " + response.status);
    }

    if (response.status === 204) {
      return null;
    }

    const contentType = response.headers.get("content-type") || "";
    if (!contentType.toLowerCase().includes("application/json")) {
      throw new TypeError("API did not return JSON");
    }

    return response.json();
  };
}

const apiFetch = createApiClient("https://api.example.test");
~~~

This example is a starting point, not a complete library. If the API is on the same origin as the app rather than a separate host, use the corresponding base URL. If the API is cross-origin and needs cookies, design CORS/credentials explicitly rather than forcing `same-origin` as in the example. If retries, timeouts, schema validation, or idempotency are needed, add them per the endpoint contract.

## 30. Fetch API review checklist

- [ ] Check `response.ok`/`status`; do not assume 4xx/5xx makes `fetch` reject.
- [ ] Distinguish network/CORS/CSP/mixed-content failures from HTTP errors.
- [ ] Use `URL`/`URLSearchParams` instead of manual query string concatenation.
- [ ] Allowlist API origins and only send credentials to trusted hosts.
- [ ] Do not send bodies with `GET`/`HEAD`.
- [ ] Set appropriate `Content-Type` for JSON/form bodies.
- [ ] Do not manually set multipart `Content-Type` for `FormData`.
- [ ] Validate uploaded files on the server; do not trust client MIME/filenames.
- [ ] Check content type before parsing response JSON.
- [ ] Handle `204 No Content` without calling `json()`.
- [ ] Do not consume response/request bodies multiple times.
- [ ] Clone responses only when necessary and consider memory for large bodies.
- [ ] Use streams for large payloads and cancel when no longer needed.
- [ ] Manage Blob URLs and revoke them when finished.
- [ ] Choose an appropriate `credentials` mode; understand cookie policies still apply.
- [ ] Do not try to read `Set-Cookie` from JavaScript.
- [ ] Configure CORS accurately, especially credentials and `Vary: Origin`.
- [ ] Do not use `no-cors` to bypass CORS or mixed content.
- [ ] Do not treat preflight/CORS as a CSRF defense.
- [ ] Use CSP `connect-src` to allowlist necessary endpoints.
- [ ] Do not let user input arbitrarily choose URLs receiving tokens/data.
- [ ] Check redirects and disallow HTTPS-to-HTTP downgrades.
- [ ] Choose an appropriate `cache` mode and set `Cache-Control` server-side.
- [ ] Do not cache sensitive responses beyond controlled requirements.
- [ ] Use `AbortController` for cancel/timeout and distinguish `AbortError`.
- [ ] Use bounded retries; do not retry non-idempotent `POST` without server mechanisms.
- [ ] Respect `Retry-After` and use backoff/jitter where appropriate.
- [ ] Protect cookie-authenticated endpoints against CSRF.
- [ ] Do not log tokens, cookies, PII, or sensitive response bodies.
- [ ] Check service workers and DevTools when responses come from cache.
- [ ] Verify API authorization on the server for every request.

## 31. Common misconceptions

| Claim | Assessment | Explanation |
| --- | --- | --- |
| "HTTP 404 makes `fetch` reject." | **False** | Fetch usually resolves with a `Response`; check `ok`/`status`. |
| "`response.json()` never fails if the server returns 200." | **False** | The body can be empty, invalid JSON, or HTML. |
| "Fetch automatically sets `Content-Type: application/json`." | **False** | For JSON strings, the application must set the appropriate `Content-Type`. |
| "`FormData` requires setting `multipart/form-data` manually." | **False** | The browser must attach the generated boundary to `Content-Type`. |
| "A response body can be read multiple times." | **False** | The body stream is consumed once; clone first if two branches are needed. |
| "`no-cors` allows reading cross-origin APIs." | **False** | Responses are typically opaque and unreadable. |
| "CORS prevents all CSRF requests." | **False** | CORS primarily controls reading responses; simple requests can still be sent. |
| "`credentials: "include"` guarantees cookies are sent." | **False** | `SameSite`, `Secure`, domain, partitioning, and third-party policies still apply. |
| "JavaScript can read `Set-Cookie`." | **False** | `Set-Cookie` is a forbidden response header. |
| "Fetch has a default timeout." | **False** | Use `AbortController` or `AbortSignal.timeout` where supported. |
| "Abort means the server has not executed the operation." | **False** | The server may have received and processed the request before the client aborted. |
| "Any `POST` can be retried on network error." | **False** | The operation may already have been processed; use idempotency keys or transaction state checks. |
| "`redirect: "manual"` allows reading cross-origin `Location`." | **False** | The browser may return `opaqueredirect` and hide redirect details. |
| "`no-cache` means do not store the response." | **False** | `no-cache` requires revalidation; `no-store` is what disables HTTP cache storage. |
| "HTTPS ensures responses cannot be viewed in DevTools." | **False** | TLS protects transit; the browser still decrypts the response. |
| "CSP `connect-src` replaces CORS." | **False** | CSP restricts connection targets; CORS controls cross-origin response sharing. |
| "Service Worker cache is the HTTP cache." | **False** | Cache Storage and HTTP cache are separate mechanisms. |
| "Client-side validation is authorization." | **False** | The server must verify session, permissions, and resources. |

## 32. Summary

The Fetch API provides a unified Promise model for constructing requests and handling responses. The most important practices when using the API are distinguishing network errors from HTTP statuses, checking responses before parsing, managing body stream lifecycles properly, and configuring methods/headers/credentials to match actual needs.

Fetch operates within the browser's security boundaries. CORS does not replace authorization or CSRF defense; `no-cors` is not a way to read cross-origin responses; HTTPS and CSP do not replace each other; and Abort does not prove the server has not executed side effects. The backend must authenticate, authorize, validate data, and protect state-changing operations.

Three principles to remember:

1. **Handle responses intentionally:** check status, content type, body, and parse errors; remember 4xx/5xx usually still resolves the Promise.
2. **Respect the browser security model:** configure credentials, CORS, CSP, redirects, caching, and HTTPS properly; do not use `no-cors` or HTTP fallbacks to evade policy.
3. **Protect operations on the server:** enforce CSRF, authorization, and idempotency; cancelling a request does not roll back side effects that have already occurred.

When reviewing a Fetch call, ask: **which origin is the request going to, do method/body/headers match the contract, does the browser send cookies or tokens, do CORS/CSP/mixed content allow it, what are the response status and content type, has the body already been read, can redirects/caching alter the result, and does the server verify permissions as well as prevent duplicate requests?** Answering these questions helps build clear, debuggable, and secure API clients in the browser.
