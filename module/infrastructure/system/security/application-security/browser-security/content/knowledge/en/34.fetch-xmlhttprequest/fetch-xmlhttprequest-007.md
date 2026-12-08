# Response Type: Distinguishing Fetch's Response Access Level from XMLHttpRequest's Data Type

> **Chapter:** Fetch and XMLHttpRequest  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzing security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practicing defense against XSS, CSRF, and clickjacking with CSP, Trusted Types, security headers, and verifying real-world behavior.

When receiving a response from a server, JavaScript needs to know two different things: which parts of the response the browser allows the script to see, and what data type the application wants to read the body as. Fetch represents the first question with the **`Response.type`** property. XMLHttpRequest represents the second question primarily with **`XMLHttpRequest.responseType`**.

These two similarly named properties are not interchangeable. `Response.type` reflects how Fetch filters responses along same-origin, CORS, and redirect boundaries. `XMLHttpRequest.responseType` asks the browser to convert the body into text, a JSON object, a `Document`, a `Blob`, or an `ArrayBuffer`. Selecting JSON or `Blob` does not grant permission to read cross-origin data; CORS still governs that permission.

This lesson analyzes the six `Response.type` values, which headers JavaScript can see, opaque responses and manual redirects, how to distinguish HTTP errors from network/CORS errors, how to read bodies safely, and how to map this against XHR's `responseType`. A two-origin localhost lab lets you observe each case with DevTools.

## Learning Objectives

After this lesson, you will be able to:

1. Explain that `Response.type` describes response filtering, not MIME type or body format.
2. Distinguish `basic`, `cors`, `default`, `error`, `opaque`, and `opaqueredirect`.
3. Explain why an opaque response has status `0`, empty headers, and a `null` body.
4. Distinguish network/CORS failures that cause Fetch to reject from HTTP 4xx/5xx returning a normal `Response`.
5. Understand CORS-safelisted response headers, `Access-Control-Expose-Headers`, and forbidden headers like `Set-Cookie`.
6. Predict response type based on request mode and redirect mode.
7. Use `Response` body methods and handle single-read body streams.
8. Distinguish Fetch's `Response.type` from `XMLHttpRequest.responseType`.
9. Choose the appropriate `responseType` for text, JSON, document, `Blob`, and `ArrayBuffer`.
10. Diagnose errors using Network, Console, and a two-origin lab.

## 1. Two concepts sharing the name "type" with different responsibilities

### 1.1 Fetch's `Response.type` is a security classification

Fetch returns a `Response` object. The `type` property indicates which filtering layer the browser applied when exposing the response to JavaScript.

Example:

~~~js
const response = await fetch('/api/profile');

console.log(response.type); // "basic" if same-origin response
console.log(response.status);
console.log(response.headers.get('content-type'));
~~~

If a request to another origin succeeds via CORS, `type` is typically `cors`. If a cross-origin request uses `no-cors`, `type` may be `opaque`. These values describe how much of the response is exposed to scripts, not whether the body is JSON or an image.

### 1.2 `XMLHttpRequest.responseType` selects the body representation

With XHR:

~~~js
const xhr = new XMLHttpRequest();

xhr.open('GET', '/api/profile');
xhr.responseType = 'json';

xhr.onload = () => {
  console.log(xhr.responseType); // "json"
  console.log(xhr.response);     // JavaScript object if parsing succeeds
};

xhr.send();
~~~

`responseType` is the application's choice for how the browser interprets the response body. It does not indicate whether the request is same-origin or CORS, and does not change the allowlist of headers JavaScript is permitted to read.

### 1.3 `Content-Type` is a third concept

An HTTP response has a `Content-Type` header, for example:

~~~http
Content-Type: application/json; charset=utf-8
~~~

`Content-Type` describes the media type of the representation. `Response.type` describes how the browser exposes the response. `XHR.responseType` describes the JavaScript type the application wants to receive.

| Property | Question it answers | Examples |
|---|---|---|
| `Response.type` | Across which boundary did the browser filter the response? | `basic`, `cors`, `opaque` |
| `XMLHttpRequest.responseType` | Into which data type is the body converted? | `json`, `blob`, `arraybuffer` |
| HTTP `Content-Type` | What media type does the server say the body is? | `application/json`, `image/png` |

Do not infer `Response.type` from `Content-Type`. A JSON response can be `basic`, `cors`, or `opaque` depending on the request and browser policies.

## 2. The six values of `Response.type`

The Fetch Standard defines six values: `basic`, `cors`, `default`, `error`, `opaque`, and `opaqueredirect`.

### 2.1 `basic`: response exposed in a same-origin context

A normal same-origin request receives a response with type `basic`:

~~~js
const response = await fetch('/api/status');

console.log(response.type); // "basic"
console.log(response.status); // e.g., 200
console.log(response.ok); // true if status is in 200–299
console.log(await response.json());
~~~

With a `basic` response, JavaScript sees most response headers, except forbidden response-header names. `Set-Cookie` and `Set-Cookie2` are not exposed to scripts, even when the response is same-origin.

`basic` does not mean all data returned by the server is safe. The application still needs to validate status, `Content-Type`, schema, access permissions, and input data before using it.

### 2.2 `cors`: cross-origin response that passed CORS

A request to another origin can return a `cors` response when the server permits the request via CORS:

~~~js
const response = await fetch('https://api.example.net/public-data');

console.log(response.type); // "cors" if CORS succeeds
console.log(response.status);
console.log(response.headers.get('content-type'));
~~~

A `cors` response exposes only CORS-safelisted response headers and headers explicitly exposed by the server using `Access-Control-Expose-Headers`.

The default safelisted response headers include:

- `Cache-Control`.
- `Content-Language`.
- `Content-Length`.
- `Content-Type`.
- `Expires`.
- `Last-Modified`.
- `Pragma`.

If the server wants JavaScript to read additional custom headers, it can return:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Expose-Headers: X-Request-Id, X-RateLimit-Remaining
~~~

Then the script can read:

~~~js
console.log(response.headers.get('x-request-id'));
console.log(response.headers.get('x-ratelimit-remaining'));
~~~

`Access-Control-Expose-Headers` cannot make `Set-Cookie` readable. `Set-Cookie` is a forbidden response-header name and is always hidden from JavaScript.

### 2.3 `default`: response constructed in JavaScript

A `Response` created directly via the constructor has type `default`:

~~~js
const response = new Response(
  JSON.stringify({ ok: true }),
  {
    status: 200,
    headers: { 'Content-Type': 'application/json' }
  }
);

console.log(response.type); // "default"
console.log(response.status); // 200
console.log(await response.json());
~~~

`default` commonly appears on `Response` objects created by an application or Service Worker. It is not a label for a cross-origin HTTP response that passed CORS. Do not use `default` to conclude a server request was same-origin.

`Response.json()`, `Response.redirect()`, and other `Response`-creating APIs should likewise be understood in the context of the created object; the type of a JavaScript-created `Response` is typically `default` unless the algorithm specifies another type.

### 2.4 `error`: explicitly constructed error `Response`

An error response can be created using:

~~~js
const response = Response.error();

console.log(response.type); // "error"
console.log(response.status); // 0
console.log(response.body); // null
~~~

This is a `Response` object of type `error`. However, when an actual `fetch` request encounters a network error, CORS error, or abort, the `fetch` Promise normally rejects rather than resolving to `Response.error()`.

Example:

~~~js
try {
  const response = await fetch('https://unavailable.example.net/data');
  console.log('Fetch resolved:', response.type);
} catch (error) {
  console.log('Fetch rejected:', error.name);
}
~~~

Therefore, do not wait for `fetch` to return `response.type === 'error'` to handle network errors. Use `try`/`catch` to catch Promise rejections.

### 2.5 `opaque`: cross-origin response in `no-cors` mode

When a cross-origin request uses `no-cors` mode, the browser can return an opaque filtered response:

~~~js
const response = await fetch('https://cdn.example.net/public-file', {
  mode: 'no-cors'
});

console.log(response.type); // "opaque"
console.log(response.status); // 0
console.log(response.ok); // false
console.log(response.headers); // Empty Headers
console.log(response.body); // null
~~~

An opaque response hides status, headers, and body. JavaScript cannot read the content via `text()`, `json()`, `blob()`, or `arrayBuffer()` because `body` is exposed as `null`.

`opaque` does not mean the server actually returned HTTP status 0. The server may have returned 200, 404, or another response; the browser intentionally withholds that information from the script.

Do not use `no-cors` to "fix" CORS errors if the application needs to read data. `no-cors` only restricts the request to a permitted set of methods/headers and makes the response opaque. It does not grant permission to read the response.

### 2.6 `opaqueredirect`: redirect in `manual` mode

When a request sets `redirect: 'manual'` and the server returns a redirect, Fetch exposes an `opaqueredirect` response:

~~~js
const response = await fetch('https://api.example.net/redirect', {
  redirect: 'manual'
});

console.log(response.type); // "opaqueredirect" on redirect
console.log(response.status); // 0
console.log(response.headers); // Empty Headers
console.log(response.body); // null
~~~

JavaScript cannot read status 302 or the `Location` header from this response. This is an intentional restriction to preserve redirect rules and origin boundaries.

If you need the final response, leave `redirect` at its default `follow`:

~~~js
const response = await fetch('https://api.example.net/redirect');

console.log(response.redirected);
console.log(response.url); // Final URL if request completes
~~~

If the application needs to control cross-origin redirects at the application layer, design a server-side endpoint/API that returns a URL or navigation data readable via CORS. Do not attempt to read `Location` from `opaqueredirect`.

### 2.7 Summary table

| `Response.type` | Common scenario | `status` / `ok` | Headers and body |
|---|---|---|---|
| `basic` | Same-origin request | Real HTTP status; `ok` per 2xx | Headers exposed except forbidden response headers; body readable |
| `cors` | Cross-origin request passing CORS | Real HTTP status; `ok` per 2xx | Safelisted and exposed headers; body readable |
| `default` | Response constructed in JavaScript | Per `ResponseInit` | Per the constructed `Response` object |
| `error` | `Response.error()` | `status` 0; `ok` false | Empty headers, `null` body |
| `opaque` | Cross-origin `no-cors` | `status` 0; `ok` false | Empty headers, `null` body |
| `opaqueredirect` | Redirect with `redirect: manual` | `status` 0; `ok` false | Empty headers, `null` body |

Do not look solely at `response.ok` to conclude a request failed. An opaque response has `ok` equal to `false` because its status is filtered to `0`, even though the request may have successfully fetched the resource at the browser layer. Check `response.type` and the request's purpose.

## 3. Request mode determines response exposure level

### 3.1 `cors`

`cors` is the standard mode for cross-origin Fetch requests. The browser sends the request per CORS rules; the server must return an appropriate `Access-Control-Allow-Origin`.

~~~js
const response = await fetch('https://api.example.net/items', {
  mode: 'cors'
});
~~~

If the request is a simple request, the browser can send it directly and then inspect the CORS headers on the response. If the request requires a preflight, the browser sends `OPTIONS` first to verify allowed methods/headers.

If CORS fails, JavaScript typically receives only a `TypeError` Promise rejection; the script cannot read the server's error response.

### 3.2 `same-origin`

`same-origin` requires the URL to share the same origin. If the URL is cross-origin, Fetch fails:

~~~js
await fetch('https://api.example.net/items', {
  mode: 'same-origin'
});
~~~

This mode is useful when an application only accepts same-origin endpoints. It is not a way to ask the server to grant CORS.

### 3.3 `no-cors`

`no-cors` restricts methods and request headers to safelisted values. For a successful cross-origin request, the response is exposed as `opaque`:

~~~js
const response = await fetch('https://cdn.example.net/image.png', {
  mode: 'no-cors'
});
~~~

`no-cors` cannot be used to read JSON, custom headers, status, or body. If reading the response is required, configure CORS on the target server and use `cors` mode.

### 3.4 `navigate`

`navigate` is a special mode used by the browser for document navigations. JavaScript cannot arbitrarily set `Request.mode` to `navigate` to gain permission to read navigation responses. Navigation is managed by the browser and governed by separate navigation rules.

### 3.5 Mode does not choose the body parser

`cors` mode does not mean the body is JSON. `no-cors` mode does not mean the body is an image. Once the response is exposed, the application still selects how to read the body according to its actual format:

~~~js
const response = await fetch('/api/items');

if (!response.ok) {
  throw new Error('HTTP ' + response.status);
}

const contentType = response.headers.get('content-type') || '';

if (contentType.includes('application/json')) {
  const data = await response.json();
  console.log(data);
} else {
  const text = await response.text();
  console.log(text);
}
~~~

`Content-Type` is the signal for choosing a parser; do not use `Response.type` in place of `Content-Type`.

## 4. CORS response filtering and response headers

### 4.1 `basic` responses also hide certain headers

A `basic` response exposes headers except forbidden response-header names. For example:

~~~js
const response = await fetch('/session');

console.log(response.headers.get('content-type'));
console.log(response.headers.get('set-cookie')); // null
~~~

The server may send `Set-Cookie` for the browser to process according to cookie rules, yet JavaScript cannot read the `Set-Cookie` value from the response.

### 4.2 `cors` responses expose only the allowed list

Server returns:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Expose-Headers: X-Request-Id
X-Request-Id: req-2026-001
X-Internal-Trace: node-17
~~~

The script can read `X-Request-Id` but not `X-Internal-Trace` because that header was not exposed:

~~~js
console.log(response.headers.get('x-request-id')); // req-2026-001
console.log(response.headers.get('x-internal-trace')); // null
~~~

The fact that a header appears in DevTools Network does not mean JavaScript has permission to read it. DevTools displays data from the developer-tools perspective, whereas the Fetch API applies response filtering before exposing it to scripts.

### 4.3 Wildcard in `Access-Control-Expose-Headers`

The server can use:

~~~http
Access-Control-Expose-Headers: *
~~~

For requests not using credentials, a wildcard can mean exposing all non-forbidden response headers. For credentialed requests, `*` does not act as a general wildcard; it is treated as a literal header name. List the headers to expose explicitly when requests carry credentials.

`Set-Cookie` and `Set-Cookie2` remain unexposed even with a wildcard.

### 4.4 Credentials do not determine `Response.type`

A request with credentials can still produce a `basic` or `cors` response. `Response.type` depends on how the request is made and how the response is filtered, not merely on whether cookies are present.

For a credentialed CORS request:

~~~js
const response = await fetch('https://api.example.net/account', {
  mode: 'cors',
  credentials: 'include'
});
~~~

The server needs a specific origin, not a wildcard:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Cookies remain subject to `SameSite`, `Secure`, third-party cookie policies, and other browser conditions. CORS permits scripts to read the response; it does not automatically supply cookies or authentication.

## 5. Redirects and `Response.type`

### 5.1 `follow` is the default behavior

Fetch defaults to following redirects. When a request moves from URL A to URL B and completes, `Response` typically describes the final response:

~~~js
const response = await fetch('/legacy-endpoint');

console.log(response.redirected); // true if a redirect was followed
console.log(response.url); // final URL
console.log(response.type);
~~~

For cross-origin redirects, CORS must be valid across the redirect chain per Fetch rules. An initial endpoint with CORS where the destination endpoint does not allow the origin can still cause the request to fail.

### 5.2 `manual` hides redirect responses

~~~js
const response = await fetch('/redirect', {
  redirect: 'manual'
});

console.log(response.type);
~~~

When receiving a redirect, the script may observe `opaqueredirect` instead of the status and `Location`. This is by design, not a server bug.

### 5.3 `error` from `redirect: 'error'`

~~~js
try {
  await fetch('/redirect', {
    redirect: 'error'
  });
} catch (error) {
  console.log('Redirect rejected:', error.name);
}
~~~

If the request encounters a redirect and the policy specifies `error`, Fetch rejects. The application does not receive a 3xx `Response` to handle itself.

### 5.4 Redirects are not HTTP errors

Redirects 301, 302, 303, 307, and 308 are valid HTTP statuses. With the default `follow`, the browser can follow and return the final response. With `manual`, the browser can return `opaqueredirect`. With `error`, the Promise rejects.

## 6. Reading the Fetch `Response` body

### 6.1 Response type and body parser are independent

Once a response is exposed, choose a method matching the representation:

| Method | Result |
|---|---|
| `response.text()` | Promise returning a string |
| `response.json()` | Promise parsing JSON into a JavaScript value |
| `response.blob()` | Promise returning a `Blob` |
| `response.arrayBuffer()` | Promise returning an `ArrayBuffer` |
| `response.formData()` | Promise returning `FormData` when the body is appropriate |
| `response.bytes()` | Promise returning a `Uint8Array` on supporting browsers |

Body-reading methods are asynchronous. If the body is not in the expected format, the parser can reject. For instance, `response.json()` rejects if the body cannot be parsed as JSON.

### 6.2 A body can only be read once

A `Response` body is a stream. After reading with `json()`, `text()`, or `blob()`, `bodyUsed` becomes `true` and the original body cannot be read again:

~~~js
const response = await fetch('/api/data');

const data = await response.json();
console.log(data);

// Calling response.text() afterward fails because the body has already been consumed.
~~~

If two ways of reading are needed, clone the response before consuming:

~~~js
const response = await fetch('/api/data');

const copy = response.clone();

const data = await response.json();
const rawText = await copy.text();

console.log(data, rawText);
~~~

Do not clone responses excessively when bodies are large. Branched streams can increase buffering and memory usage.

### 6.3 Check status before parsing

Fetch does not reject merely because the server returned 404 or 500:

~~~js
const response = await fetch('/api/missing');

console.log(response.type); // basic
console.log(response.status); // 404
console.log(response.ok); // false
~~~

The Promise still resolves with a `Response`. The application must check `response.ok` or `status` before treating it as successful data.

Conversely, DNS, TLS, CORS, network, or abort errors can cause the Promise to reject with no `Response` to inspect.

### 6.4 Do not read opaque bodies

Opaque responses have a `null` body. Do not call `json()` or `text()` expecting to retrieve content. If data is needed, change the endpoint to support CORS or route the fetch through a same-origin backend with proper authorization.

### 6.5 Do not insert response HTML directly into the DOM

Even when `response.type` is `basic` or `cors`, the body can still contain untrusted HTML. Do not assign response text to `innerHTML` without sanitizing. Use `textContent` when displaying plain text; if rich HTML is needed, use a dedicated sanitizer with an allowlist.

## 7. `XMLHttpRequest.responseType` in detail

### 7.1 Default value

XHR's default `responseType` is the empty string. An empty string means text behavior:

~~~js
const xhr = new XMLHttpRequest();

xhr.open('GET', '/api/message');
console.log(xhr.responseType); // ""
~~~

When the response completes, `xhr.response` is typically a string. You can use `xhr.responseText` to read the text.

### 7.2 `text`

~~~js
const xhr = new XMLHttpRequest();

xhr.open('GET', '/api/message');
xhr.responseType = 'text';

xhr.onload = () => {
  console.log(xhr.response); // string
  console.log(xhr.responseText);
};

xhr.send();
~~~

`responseText` can only be used when `responseType` is the empty string or `text`. If `responseType` is `json`, `blob`, `arraybuffer`, or `document`, accessing `responseText` can throw `InvalidStateError`.

### 7.3 `json`

~~~js
const xhr = new XMLHttpRequest();

xhr.open('GET', '/api/data');
xhr.responseType = 'json';

xhr.onload = () => {
  if (xhr.status >= 200 && xhr.status < 300) {
    console.log(xhr.response); // Object, Array, or JSON primitive
  } else {
    console.error('HTTP', xhr.status);
  }
};

xhr.send();
~~~

The browser parses JSON into a JavaScript value. If the response is not valid JSON or cannot be parsed, `xhr.response` is typically `null`. Check `status` and `response` before using it as an object.

### 7.4 `blob`

`Blob` suits files or binary data that need to be saved, displayed, or converted into an object URL:

~~~js
const xhr = new XMLHttpRequest();

xhr.open('GET', '/assets/photo.png');
xhr.responseType = 'blob';

xhr.onload = () => {
  if (xhr.status >= 200 && xhr.status < 300 && xhr.response) {
    const objectUrl = URL.createObjectURL(xhr.response);
    document.querySelector('img').src = objectUrl;
  }
};

xhr.send();
~~~

When the object URL is no longer in use, call `URL.revokeObjectURL()` to release resources.

### 7.5 `arraybuffer`

`ArrayBuffer` fits when the application needs byte-level manipulation:

~~~js
const xhr = new XMLHttpRequest();

xhr.open('GET', '/assets/data.bin');
xhr.responseType = 'arraybuffer';

xhr.onload = () => {
  if (xhr.status >= 200 && xhr.status < 300 && xhr.response) {
    const bytes = new Uint8Array(xhr.response);
    console.log('Byte count:', bytes.length);
  }
};

xhr.send();
~~~

`ArrayBuffer` does not automatically decode images, audio, or text. It only holds bytes; the application needs a decoder or appropriate API.

### 7.6 `document`

`responseType` `document` asks the browser to parse the response into an HTML `Document` or `XMLDocument` depending on MIME type and environment:

~~~js
const xhr = new XMLHttpRequest();

xhr.open('GET', '/documents/help.html');
xhr.responseType = 'document';

xhr.onload = () => {
  const doc = xhr.response;
  console.log(doc?.title);
};

xhr.send();
~~~

This value is primarily used in `Window` contexts; it is not an option for every worker context. Fetched document content must still be treated as untrusted data if inserted into the current page. Parsing into a `Document` does not sanitize HTML or eliminate XSS risks.

### 7.7 Setting `responseType` at the right time

Set `responseType` after `open()` and before `send()`:

~~~js
xhr.open('GET', '/api/data', true);
xhr.responseType = 'json';
xhr.send();
~~~

Do not wait until the request enters `LOADING` or `DONE` to change `responseType`. Changing it in an invalid state can throw `InvalidStateError`.

Synchronous XHR in a `Window` context has strict limitations; attempting to change `responseType` for a synchronous request can throw `InvalidAccessError`. Do not use synchronous XHR in new UI code. XHR is not supported in Service Workers.

### 7.8 `responseText` vs. `response`

- `xhr.response` is the value according to `responseType`.
- `xhr.responseText` is only valid when `responseType` is `""` or `text`.
- `xhr.responseXML` is the legacy interface for accessing XML documents in compatibility cases.
- `xhr.responseURL` gives the final URL after redirects when available.

Do not read `responseText` after selecting `json` or `blob`. Use `xhr.response` matching the declared type.

## 8. Fetch `Response.type` vs. XHR `responseType`: comparison

| Aspect | Fetch | XMLHttpRequest |
|---|---|---|
| Type property | `response.type` classifies response filtering | No equivalent property |
| Selecting body type | Call `json()`, `text()`, `blob()`, `arrayBuffer()`... | Set `xhr.responseType` before `send()` |
| CORS | `cors` mode and CORS response filtering | CORS enforced automatically for cross-origin requests |
| `no-cors` opaque | Can receive an opaque response with status 0/`null` body | No equivalent `no-cors` option for applications |
| CORS failure | `fetch` Promise rejects | Typically fires `error` event; status is usually 0 |
| HTTP 404/500 | Promise resolves; check `response.status`/`ok` | `load` event can still fire; check `xhr.status` |
| Re-reading body | Single-use stream; `clone` first if multiple branches needed | `response` already created by browser per `responseType` |
| Manual redirect | Can receive `opaqueredirect` | XHR handles redirects automatically; does not expose a manual redirect response this way |
| Cancelling request | `AbortController` | `xhr.abort()` |
| Download progress | Stream/API and suitable progress mechanisms | Built-in `progress` event |

Core takeaway: Fetch `Response.type` is the security boundary of the response; XHR `responseType` is a representation choice. Setting `xhr.responseType = 'json'` does not make a cross-origin request bypass CORS. Setting fetch `mode = 'cors'` does not automatically parse JSON either; the application still calls `response.json()`.

## 9. CORS failure, HTTP error, and status 0

### 9.1 Three different situations

| Situation | Fetch | XHR |
|---|---|---|
| Server returns HTTP 404 | Resolves `Response`, status 404, `ok` false | `load` event may run, status 404 |
| CORS check fails | Rejects Promise, typically `TypeError` | `error` event; status typically 0 |
| Network/TLS/DNS failure | Rejects Promise | `error` event; status typically 0 |

Status `0` in Fetch typically appears on `opaque`, `opaqueredirect`, or `error` response objects. Status `0` in XHR can also appear before a request completes or when a request fails. Do not interpret status `0` as an HTTP status sent by the server.

### 9.2 Fetch error handling

~~~js
async function loadJson(url) {
  let response;

  try {
    response = await fetch(url);
  } catch (error) {
    throw new Error('Network/CORS/abort failure: ' + error.name);
  }

  if (response.type === 'opaque' || response.type === 'opaqueredirect') {
    throw new Error('Browser did not expose the response for the application to read.');
  }

  if (!response.ok) {
    throw new Error('HTTP error: ' + response.status);
  }

  return response.json();
}
~~~

In real applications, do not collapse all errors into a single message if users need actionable guidance. Log categorized errors safely without logging tokens or personal data.

### 9.3 XHR error handling

~~~js
function loadJsonWithXhr(url) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();

    xhr.open('GET', url, true);
    xhr.responseType = 'json';
    xhr.timeout = 10000;

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300 && xhr.response !== null) {
        resolve(xhr.response);
      } else {
        reject(new Error('HTTP/parse failure: ' + xhr.status));
      }
    };

    xhr.onerror = () => reject(new Error('Network/CORS failure'));
    xhr.ontimeout = () => reject(new Error('Request timed out'));
    xhr.onabort = () => reject(new Error('Request aborted'));

    xhr.send();
  });
}
~~~

XHR does not reveal detailed CORS failure causes to scripts via a response body; the browser intentionally hides responses that are not permitted to be read. Inspect Console and Network to diagnose server configuration.

## 10. How to inspect response type in DevTools

### 10.1 Network panel

Select the request and inspect:

- Request URL and origin.
- Request mode or related CORS information if shown by DevTools.
- Status code and redirect chain.
- Response headers in Network.
- Initiator and resource type.
- CORS errors in Console.
- Response body that DevTools can display.

DevTools may display headers that JavaScript is not permitted to read. This is not a contradiction: DevTools has developer-level visibility, while the Fetch API returns a filtered response to the page.

### 10.2 Logging `Response` metadata

~~~js
function inspectResponse(response) {
  console.table({
    type: response.type,
    status: response.status,
    ok: response.ok,
    statusText: response.statusText,
    url: response.url,
    redirected: response.redirected,
    bodyUsed: response.bodyUsed,
    hasBody: response.body !== null
  });

  console.log([...response.headers.entries()]);
}
~~~

For `opaque` or `opaqueredirect`, many fields will be empty or zero. Do not use those fields to infer what response the server returned.

### 10.3 Logging XHR metadata

~~~js
function inspectXhr(xhr) {
  console.table({
    readyState: xhr.readyState,
    status: xhr.status,
    statusText: xhr.statusText,
    responseType: xhr.responseType,
    responseURL: xhr.responseURL
  });
}
~~~

Only read the response after reaching an appropriate state, typically inside `load` or `loadend`. `getAllResponseHeaders()` and `getResponseHeader()` are also governed by CORS rules; unexposed headers will not appear in their results.

## 11. Practice: observing `Response.type` and `XHR.responseType` with Node.js

The lab creates two different origins by port:

- App page: `localhost:3000`.
- API/resource server: `localhost:3001`.

Different ports mean different origins. The API server provides endpoints for successful CORS, CORS without exposed custom headers, an endpoint without CORS, and a redirect. The lab uses mock data only.

### 11.1 Directory structure

~~~text
response-type-lab/
  server.mjs
  public/
    index.html
    app.js
~~~

### 11.2 Create `server.mjs`

~~~js
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';

const appOrigin = 'http://localhost:3000';
const publicRoot = new URL('./public/', import.meta.url);

function sendJson(res, data, headers = {}) {
  res.writeHead(200, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
    ...headers
  });
  res.end(JSON.stringify(data));
}

const appServer = createServer(async (req, res) => {
  const url = new URL(req.url || '/', appOrigin);

  if (url.pathname === '/same-origin') {
    return sendJson(res, {
      source: 'same-origin',
      message: 'Response type basic'
    }, {
      'X-Internal-Trace': 'same-origin-trace'
    });
  }

  if (url.pathname === '/') {
    try {
      const html = await readFile(new URL('index.html', publicRoot));
      res.writeHead(200, {
        'Content-Type': 'text/html; charset=utf-8',
        'Cache-Control': 'no-store'
      });
      return res.end(html);
    } catch {
      res.writeHead(500);
      return res.end('Cannot read index.html');
    }
  }

  if (url.pathname === '/app.js') {
    try {
      const js = await readFile(new URL('app.js', publicRoot));
      res.writeHead(200, {
        'Content-Type': 'text/javascript; charset=utf-8',
        'Cache-Control': 'no-store',
        'X-Content-Type-Options': 'nosniff'
      });
      return res.end(js);
    } catch {
      res.writeHead(500);
      return res.end('Cannot read app.js');
    }
  }

  res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
  res.end('Not found');
});

const apiServer = createServer((req, res) => {
  const url = new URL(req.url || '/', 'http://localhost:3001');

  if (url.pathname === '/cors') {
    return sendJson(res, {
      source: 'cross-origin-cors',
      message: 'CORS response is readable'
    }, {
      'Access-Control-Allow-Origin': appOrigin,
      'Access-Control-Expose-Headers': 'X-Debug-Id',
      'Vary': 'Origin',
      'X-Debug-Id': 'cors-debug-001',
      'X-Internal-Trace': 'hidden-unless-exposed'
    });
  }

  if (url.pathname === '/cors-limited') {
    return sendJson(res, {
      source: 'cross-origin-cors',
      message: 'Only safelisted response headers are exposed'
    }, {
      'Access-Control-Allow-Origin': appOrigin,
      'Vary': 'Origin',
      'X-Debug-Id': 'not-exposed'
    });
  }

  if (url.pathname === '/opaque') {
    res.writeHead(200, {
      'Content-Type': 'text/plain; charset=utf-8',
      'Cache-Control': 'no-store'
    });
    return res.end('This body is hidden from no-cors fetch().');
  }

  if (url.pathname === '/redirect') {
    res.writeHead(302, {
      'Location': '/cors-final',
      'Access-Control-Allow-Origin': appOrigin,
      'Cache-Control': 'no-store',
      'Vary': 'Origin'
    });
    return res.end();
  }

  if (url.pathname === '/cors-final') {
    return sendJson(res, {
      source: 'redirect-final-response',
      message: 'Default redirect handling followed this endpoint'
    }, {
      'Access-Control-Allow-Origin': appOrigin,
      'Vary': 'Origin'
    });
  }

  if (url.pathname === '/no-cors-header') {
    return sendJson(res, {
      source: 'cors-failure',
      message: 'This response deliberately omits ACAO'
    });
  }

  res.writeHead(404, {
    'Content-Type': 'text/plain; charset=utf-8',
    'Access-Control-Allow-Origin': appOrigin
  });
  res.end('Not found');
});

appServer.listen(3000, 'localhost', () => {
  console.log('App: http://localhost:3000');
});

apiServer.listen(3001, 'localhost', () => {
  console.log('API: http://localhost:3001');
});
~~~

### 11.3 Create `public/index.html`

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Response type lab</title>
  <script src="/app.js" defer></script>
</head>
<body>
  <main>
    <h1>Fetch Response.type and XHR responseType</h1>
    <p>Page runs at localhost:3000; API runs at localhost:3001.</p>

    <section>
      <h2>Fetch</h2>
      <button id="basic">Same-origin basic</button>
      <button id="cors">CORS response</button>
      <button id="cors-limited">CORS headers limited</button>
      <button id="opaque">no-cors opaque</button>
      <button id="redirect-follow">Redirect follow</button>
      <button id="redirect-manual">Redirect manual</button>
      <button id="constructed">Constructed/default and error</button>
    </section>

    <section>
      <h2>XMLHttpRequest</h2>
      <button id="xhr-json">XHR responseType=json</button>
      <button id="xhr-cors-fail">XHR CORS failure</button>
    </section>

    <section>
      <h2>Results</h2>
      <pre id="output">No action yet.</pre>
    </section>
  </main>
</body>
</html>
~~~

### 11.4 Create `public/app.js`

~~~js
const output = document.querySelector('#output');

function show(value) {
  output.textContent = typeof value === 'string'
    ? value
    : JSON.stringify(value, null, 2);
}

function summarize(response) {
  return {
    type: response.type,
    status: response.status,
    ok: response.ok,
    statusText: response.statusText,
    url: response.url,
    redirected: response.redirected,
    bodyIsNull: response.body === null,
    bodyUsed: response.bodyUsed,
    contentType: response.headers.get('content-type'),
    debugId: response.headers.get('x-debug-id'),
    internalTrace: response.headers.get('x-internal-trace')
  };
}

async function runFetch(label, url, options = {}, readBody = true) {
  try {
    const response = await fetch(url, options);
    const result = {
      label,
      metadata: summarize(response)
    };

    if (readBody && response.body !== null) {
      result.body = await response.text();
    }

    show(result);
  } catch (error) {
    show({
      label,
      rejected: true,
      errorName: error.name,
      message: error.message
    });
  }
}

document.querySelector('#basic').addEventListener('click', () => {
  runFetch('basic', '/same-origin');
});

document.querySelector('#cors').addEventListener('click', () => {
  runFetch('cors', 'http://localhost:3001/cors');
});

document.querySelector('#cors-limited').addEventListener('click', () => {
  runFetch('cors-limited', 'http://localhost:3001/cors-limited');
});

document.querySelector('#opaque').addEventListener('click', () => {
  runFetch(
    'opaque',
    'http://localhost:3001/opaque',
    { mode: 'no-cors' },
    false
  );
});

document.querySelector('#redirect-follow').addEventListener('click', () => {
  runFetch('redirect-follow', 'http://localhost:3001/redirect');
});

document.querySelector('#redirect-manual').addEventListener('click', () => {
  runFetch(
    'redirect-manual',
    'http://localhost:3001/redirect',
    { redirect: 'manual' },
    false
  );
});

document.querySelector('#constructed').addEventListener('click', () => {
  const normal = new Response('Generated locally', {
    status: 200,
    headers: { 'Content-Type': 'text/plain' }
  });

  const error = Response.error();

  show({
    constructed: {
      type: normal.type,
      status: normal.status,
      bodyIsNull: normal.body === null
    },
    error: {
      type: error.type,
      status: error.status,
      ok: error.ok,
      bodyIsNull: error.body === null
    }
  });
});

document.querySelector('#xhr-json').addEventListener('click', () => {
  const xhr = new XMLHttpRequest();

  xhr.open('GET', 'http://localhost:3001/cors', true);
  xhr.responseType = 'json';

  xhr.onload = () => {
    show({
      kind: 'XMLHttpRequest',
      responseType: xhr.responseType,
      status: xhr.status,
      responseURL: xhr.responseURL,
      response: xhr.response,
      debugId: xhr.getResponseHeader('X-Debug-Id'),
      internalTrace: xhr.getResponseHeader('X-Internal-Trace')
    });
  };

  xhr.onerror = () => {
    show({
      kind: 'XMLHttpRequest',
      event: 'error',
      status: xhr.status
    });
  };

  xhr.send();
});

document.querySelector('#xhr-cors-fail').addEventListener('click', () => {
  const xhr = new XMLHttpRequest();

  xhr.open('GET', 'http://localhost:3001/no-cors-header', true);
  xhr.responseType = 'json';

  xhr.onload = () => {
    show({
      kind: 'XMLHttpRequest',
      event: 'load',
      status: xhr.status,
      response: xhr.response
    });
  };

  xhr.onerror = () => {
    show({
      kind: 'XMLHttpRequest',
      event: 'error',
      status: xhr.status,
      note: 'CORS failure: JavaScript cannot inspect the server response.'
    });
  };

  xhr.send();
});
~~~

### 11.5 Run the lab

From the `response-type-lab` directory:

~~~bash
node server.mjs
~~~

Open:

~~~text
http://localhost:3000
~~~

No external packages are required; the lab uses Node.js's built-in HTTP server. Two ports create two origins so the browser enforces CORS.

### 11.6 Test the `basic` response

Click **Same-origin basic**.

Expected results:

- `type` is `basic`.
- `status` is 200 and `ok` is `true`.
- `X-Internal-Trace` is readable because this is a same-origin response and the header is not forbidden.
- The body contains JSON from the same-origin endpoint.

### 11.7 Test the `CORS` response

Click **CORS response**.

Expected results:

- `type` is `cors`.
- `status` is 200.
- `X-Debug-Id` is readable because the server includes `Access-Control-Expose-Headers`.
- `X-Internal-Trace` is `null` because the server did not expose that header.
- The body is readable because CORS succeeded.

Click **CORS headers limited**. The response still has type `cors` and a readable body, but `X-Debug-Id` is not exposed so the script receives `null`.

### 11.8 Test the `opaque` response

Click **no-cors opaque**.

Expected results:

- `type` is `opaque`.
- `status` is 0 and `ok` is `false`.
- `headers` has no readable values for scripts.
- `bodyIsNull` is `true`.

The server may have returned 200, yet the browser does not expose status or body. This is not the way to fetch cross-origin JSON.

### 11.9 Test redirects

Click **Redirect follow**. The browser follows 302 to `/cors-final`; the final response has type `cors` and a readable body.

Click **Redirect manual**. Expected results are `opaqueredirect`, status `0`, empty headers, and `null` body. The script cannot read `Location` from this response.

### 11.10 Test JavaScript-constructed `Response`

Click **Constructed/default and error**.

- `new Response(...)` creates a response with type `default`.
- `Response.error()` creates a response with type `error`, status `0`, and `null` body.

Contrast with real network errors: Fetch rejects the Promise rather than resolving to `Response.error()`.

### 11.11 Test XHR `responseType`

Click **XHR responseType=json**.

- `xhr.responseType` is `json`.
- `xhr.response` is the parsed JavaScript object.
- `X-Debug-Id` is readable because the server exposed the header.
- `X-Internal-Trace` is unreadable because it was not exposed.

Click **XHR CORS failure**. XHR fires the `error` event and status is typically `0`. JavaScript cannot read the response body or the endpoint's real HTTP status.

### 11.12 Stop the lab

After testing, stop the Node server with `Ctrl+C` in the terminal. The lab uses only demo data, with no accounts or personal information.

## 12. Common error diagnosis

| Symptom | Possible cause | Resolution |
|---|---|---|
| `Response.type` is `opaque` | Cross-origin request used `no-cors` | Configure CORS and use `cors` if reading the body is required |
| `status` is `0` and `body` is `null` | `opaque`, `opaqueredirect`, or `error` response | Check `response.type`; distinguish from Promise rejection |
| CORS response has status 200 but custom header is `null` | Header is not in `Access-Control-Expose-Headers` | Add the required exposed header on the server |
| DevTools shows `Set-Cookie` but script gets `null` | `Set-Cookie` is a forbidden response-header name | Handle cookies via the browser cookie mechanism, do not read from JavaScript |
| Fetch rejects while server logs 200 | CORS check failed or error in redirect chain | Check ACAO, credentials, and each redirect step |
| Fetch 404 does not enter `catch` | HTTP error is a valid `Response` | Check `response.ok` or `status` |
| `redirect: 'manual'` cannot read `Location` | Response type is `opaqueredirect` | Use `follow` or design an API returning a readable URL |
| `response.json()` rejects | Body is not valid JSON or stream error | Check `Content-Type` and actual payload |
| Calling `response.text()` a second time fails | Body has already been consumed | Clone before reading multiple times |
| XHR `response` is `null` with `responseType=json` | JSON could not be parsed or request incomplete/failed | Check `status`, `readyState`, and server response body |
| Reading `responseText` throws `InvalidStateError` | `responseType` is not `text` or empty string | Use `xhr.response` per `responseType` |
| XHR `status` is `0` | Request not finished, CORS/network failure, or abort | Check `load`/`error`/`abort`/`timeout` and `readyState` |
| XHR CORS response lacks custom header | Server has not exposed the header | Add `Access-Control-Expose-Headers` |
| XHR `document` response is `null` | MIME type or context incompatible | Check `Content-Type` and `Window` environment |
| `responseType` changed too late | Request already entered a state disallowing changes | Set after `open()` and before `send()` |

## 13. Response type test matrix

| ID | Request/Response | Condition | Expected result |
|---|---|---|---|
| R01 | Same-origin Fetch | Endpoint returns 200 | `basic` |
| R02 | Cross-origin Fetch | CORS succeeds | `cors` |
| R03 | Cross-origin Fetch | `mode: "no-cors"` | `opaque` |
| R04 | Redirect Fetch | `redirect: "follow"` | Final response; `redirected` true |
| R05 | Redirect Fetch | `redirect: "manual"` | `opaqueredirect` on redirect |
| R06 | `Response` constructor | `new Response()` | `default` |
| R07 | `Response.error()` | Explicitly create error response | `error` |
| R08 | Fetch HTTP 404 | Server returns 404 | Promise resolves, `ok` false |
| R09 | Fetch CORS failure | Invalid/missing ACAO | Promise rejects |
| R10 | CORS response custom header | Header not exposed | `headers.get()` returns `null` |
| R11 | CORS response custom header | Header exposed | JavaScript can read header |
| R12 | Fetch body | Read `text` then read `json` | Second read fails |
| R13 | XHR `responseType=json` | Valid JSON | `xhr.response` is an object |
| R14 | XHR `responseType=json` | Malformed JSON | `xhr.response` is typically `null` |
| R15 | XHR `responseType=blob` | Binary response | `xhr.response` is a `Blob` |
| R16 | XHR `responseType=arraybuffer` | Binary response | `xhr.response` is an `ArrayBuffer` |
| R17 | XHR CORS failure | Server lacks ACAO | `error` event, status typically 0 |
| R18 | XHR `responseText` | `responseType=json` | `InvalidStateError` when reading `responseText` |

## 14. Self-check questions

**Question 1.** What does `Response.type` describe?

**Answer:** It describes how the browser exposes/filters a response to JavaScript under Fetch and origin rules, not the MIME type or body data type.

**Question 2.** How do `basic` and `cors` differ?

**Answer:** `basic` is typically a same-origin response exposing most headers except forbidden response headers; `cors` is a cross-origin response passing CORS and exposes only safelisted headers plus headers permitted by the server.

**Question 3.** Why does an `opaque` response have status `0`?

**Answer:** The browser intentionally filters status, headers, and body so scripts cannot inspect cross-origin responses loaded via `no-cors`.

**Question 4.** Does an `opaque` response mean the server returned HTTP status 0?

**Answer:** No. Status `0` is the value exposed after filtering; the server may have returned a normal HTTP status.

**Question 5.** How does a Fetch network error differ from `Response.error()`?

**Answer:** `Response.error()` creates a `Response` with type `error`. A network/CORS failure in `fetch` normally causes the Promise to reject rather than resolving to a `Response`.

**Question 6.** What is `Access-Control-Expose-Headers` used for?

**Answer:** It lets JavaScript read additional response headers beyond CORS-safelisted response headers; it cannot expose `Set-Cookie`.

**Question 7.** Why can `redirect: 'manual'` return `opaqueredirect`?

**Answer:** The browser hides the redirect status and `Location` to preserve security boundaries and redirect rules; applications cannot read a 302 response like a normal response.

**Question 8.** How does `XMLHttpRequest.responseType` differ from `Response.type`?

**Answer:** `responseType` selects the body representation as text, JSON, `Document`, `Blob`, or `ArrayBuffer`. `Response.type` classifies the level of response exposure granted to scripts.

**Question 9.** Why does Fetch not automatically reject when the server returns 404?

**Answer:** 404 is a valid HTTP response. The `fetch` Promise resolves with a `Response`, and the application must inspect `response.ok` or `response.status`.

**Question 10.** Why must XHR status `0` be diagnosed via events?

**Answer:** It can occur before a request completes or when network/CORS/abort failures happen; it is not an HTTP status sent by the server.

## 15. Implementation checklist

Before processing a response in an application, check:

1. **Response filtering:** identify `basic`, `cors`, `opaque`, `opaqueredirect`, `default`, or `error`.
2. **Request mode:** understand `cors`, `same-origin`, and `no-cors`; do not use `no-cors` to read data.
3. **CORS:** server returns matching ACAO origin and ACAC if credentials are used.
4. **Header exposure:** declare `Access-Control-Expose-Headers` for custom headers that must be read.
5. **Forbidden headers:** do not try to read `Set-Cookie` or `Set-Cookie2` from JavaScript.
6. **Status:** distinguish HTTP 4xx/5xx from network/CORS rejections.
7. **Redirects:** choose `follow`/`manual`/`error` per requirements and understand `opaqueredirect`.
8. **Body parser:** pick `json`/`text`/`blob`/`arrayBuffer` per `Content-Type` and API contract.
9. **Body lifecycle:** clone the response beforehand if multiple reads are needed.
10. **XHR `responseType`:** set after `open()` and before `send()`; use `response` instead of `responseText` when not text.
11. **XHR errors:** handle `load`, `error`, `abort`, and `timeout` separately.
12. **Data safety:** validate schemas and sanitize HTML before inserting into the DOM.
13. **Credentials:** do not assume CORS automatically grants cookies or authentication.
14. **Observability:** use DevTools Network/Console and log metadata without secrets.
15. **Regression:** test same-origin, CORS, `no-cors`, redirects, HTTP errors, and network failures on target browsers.

**Key takeaway:** Fetch's `Response.type` indicates the response boundary the browser exposes to JavaScript. `XMLHttpRequest.responseType` is the body data-type choice. Handle CORS before reading responses, distinguish `opaque` from network errors, check HTTP statuses, and parse bodies only according to their actual representations.

## References

- [WHATWG — Fetch Standard: Responses and filtered responses](https://fetch.spec.whatwg.org/#responses)
- [MDN — Response.type](https://developer.mozilla.org/en-US/docs/Web/API/Response/type)
- [MDN — Using the Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch)
- [MDN — Response](https://developer.mozilla.org/en-US/docs/Web/API/Response)
- [MDN — XMLHttpRequest.responseType](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest/responseType)
- [MDN — XMLHttpRequest.response](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest/response)
- [MDN — XMLHttpRequest](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest)
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
- [MDN — Forbidden response header name](https://developer.mozilla.org/en-US/docs/Glossary/Forbidden_response_header_name)
