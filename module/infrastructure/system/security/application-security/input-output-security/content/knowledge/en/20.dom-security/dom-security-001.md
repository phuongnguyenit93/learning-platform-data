# DOM Sources Such as URL, Storage, and Messages

This lesson belongs to the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** module, in the **DOM security** chapter. The content focuses on browser-side data sources commonly fed directly into UI logic: URLs, browser storage, and messages between windows or components. These sources can contain data left behind by users, other pages, external services, or previous sessions. When data reaches a DOM sink, template, or navigation API without context-appropriate handling, the application can suffer from DOM-based XSS, open redirect, state tampering, or data leakage.

The key point to remember is that data read from browser APIs is not automatically trustworthy. URLs parsed by the browser, `localStorage` residing on the same origin, and messages arriving from another window can all contain content controlled by an untrusted actor. Trace the **source → transformation → validation → sink** flow, verify the source and data structure, and then use an API appropriate for the target context.

## 1. What is a DOM source?

A DOM source is a point where JavaScript can read data from the browser environment or from outside the application. That value can be placed into a variable, object, or state and then passed through multiple functions. A source is not necessarily a vulnerability; risk arises when untrusted data is misinterpreted in a subsequent step.

Common source categories:

| Category | Examples | Characteristics |
|---|---|---|
| URL and navigation state | `location.search`, `location.hash`, `location.pathname`, `document.referrer`, `history.state` | Can be influenced by links, navigation, or a previous page. |
| Browser storage | `localStorage`, `sessionStorage`, `IndexedDB` | Data persists across page loads or sessions; can be stale, modified, or written by same-origin code. |
| Cross-window messaging | `window.postMessage` and the `message` event | Data arrives from another window, iframe, or application. |
| Channel messaging | `BroadcastChannel`, `MessagePort`, worker messages | Data travels over a channel; requires verifying the protocol and expected sender. |
| Network-backed client state | WebSocket, Server-Sent Events, API response | Data provided by the server or external systems; still requires schema and authorization checks. |

DOM sources are often referred to as data of untrusted origin or *tainted data*. You should not label it only once at the ingestion point and assume all subsequent functions preserve that label. A transformation can concatenate strings, decode, parse, normalize, or change types; you need to know the actual data at each step before using it.

## 2. Source, transformation, and sink

DOM-based XSS typically forms when data from a source is passed to a sink capable of interpreting the content as markup or code. The data flow can span multiple files and callbacks, so you must review the entire path rather than just a single line of code.

| Component | Role | Examples |
|---|---|---|
| Source | Where untrusted data enters. | Query parameter, storage item, `event.data`. |
| Transformation | Changes data representation or structure. | Decode, `JSON.parse`, string concatenation, normalize, format. |
| Validation | Checks type, value range, and business rules. | Length check, enum, ID, schema, origin. |
| Sink | Where data is rendered or interpreted. | `textContent`, `innerHTML`, `href`, template, navigation. |

Example of a risky flow:

~~~js
const params = new URLSearchParams(location.search);
const message = params.get("message") || "";

document.querySelector("#notice").innerHTML = message;
~~~

The query parameter is the source. `innerHTML` is the sink because the browser parses the string as HTML. If the goal is simply to display a notice, the data should be placed into a text node:

~~~js
const params = new URLSearchParams(location.search);
const message = params.get("message") || "";

document.querySelector("#notice").textContent = message;
~~~

Checking that `message` is a string or has a bounded length is still useful for business logic and resource protection, but it does not replace choosing a safe sink. A schema-valid string can still contain HTML syntax.

### How to trace the data flow

1. Find the source: URL, storage, message listener, API callback, or state initialized from them.
2. Track where data is copied, concatenated, decoded, parsed, or stored again.
3. Identify the final sink and its interpretation context.
4. Check whether there is a schema and business validation step.
5. Choose a rendering or navigation approach appropriate for the sink.
6. Write tests to verify the result in a browser, including malformed or unexpected inputs.

A single source can flow into multiple different sinks. For example, a value read from a URL might be displayed in a heading, used as a query parameter for an API, and assigned to a link. Each usage requires its own policy.

## 3. URL sources: search, hash, path, and referrer

Properties of `window.location` provide information about the current URL:

- `location.search` contains the query portion starting with a question mark.
- `location.hash` contains the fragment starting with a hash mark.
- `location.pathname` contains the URL path.
- `location.href` is the current full URL.
- `document.referrer` indicates the URL of the document that led to the current page if the browser sends a referrer.

URL data can be crafted via shared links, bookmarks, emails, other websites, or direct user input. Do not assume a URL has been validated just because the browser displays it in the address bar.

### Parsing queries with URLSearchParams

Use a parser instead of manually splitting strings with `split("&")` or `split("=")`:

~~~js
const params = new URLSearchParams(window.location.search);
const tab = params.get("tab");
const tags = params.getAll("tag");
~~~

Determine how repeated parameters should be handled. `get()` returns the first value, while `getAll()` returns all values. If a sensitive parameter appears multiple times, reject it or apply a rule consistent with the backend. Avoid having a gateway use the first value while the application uses the last value.

Example of validating a tab against an allowlist:

~~~js
const allowedTabs = new Set(["overview", "activity", "settings"]);
const params = new URLSearchParams(window.location.search);
const requestedTab = params.get("tab");

const activeTab = allowedTabs.has(requestedTab)
  ? requestedTab
  : "overview";
~~~

The query value is used to select a UI state from a fixed set. It must not be turned into a selector, tag name, template source, or JavaScript snippet.

### Fragments and client-side routes

Fragments are typically processed client-side and are not sent in standard HTTP requests. SPAs may use them to select a tab, page, or state. Parse fragments according to an explicit schema, bound their length, and only accept supported routes or states.

Do not pass a fragment directly into `innerHTML` or use it as an arbitrary selector string. If a fragment contains an ID to look up in the DOM, use an ID lookup after validating the format; do not concatenate raw input into a CSS selector. If you need to escape an ID in a selector, `CSS.escape` only handles selector syntax and does not replace checking whether the ID belongs to a resource the user is authorized to access.

### Referrer is not authentication evidence

`document.referrer` can be empty, truncated by a Referrer Policy, or originate from an untrusted site. Do not use the referrer to authenticate users, grant permissions, prove payment origin, or decide whether a resource can be read. It can be used for analytics or navigation UX, but must be treated as optional and untrusted data.

## 4. Using URLs as navigation targets

Another case is taking a URL from a query parameter or storage and assigning it to `location.href`, `window.open`, `a.href`, or another URL property. This is a URL sink; simple prefix string checks are insufficient.

Unsafe example:

~~~js
const params = new URLSearchParams(location.search);
const next = params.get("next");

if (next) {
  window.location.href = next;
}
~~~

If the application only needs to navigate to a fixed set of internal pages, it is best to use a route key mapped to static paths:

~~~js
const routes = {
  home: "/home",
  profile: "/account/profile",
  help: "/help"
};

function navigateToRoute(routeKey) {
  const path = routes[routeKey] || routes.home;
  window.location.assign(path);
}
~~~

If URLs must be accepted, parse them with `URL` and verify scheme, origin, host, and path against policy:

~~~js
function approvedInternalDestination(rawValue) {
  let parsed;

  try {
    parsed = new URL(rawValue, window.location.origin);
  } catch {
    return null;
  }

  if (parsed.origin !== window.location.origin) return null;
  if (parsed.protocol !== "https:" && parsed.protocol !== "http:") return null;

  const allowedPaths = new Set([
    "/home",
    "/account/profile",
    "/help"
  ]);

  if (!allowedPaths.has(parsed.pathname)) return null;

  return parsed;
}

const params = new URLSearchParams(location.search);
const destination = approvedInternalDestination(params.get("next") || "");

if (destination) {
  window.location.assign(destination.href);
}
~~~

Validating a URL after parsing handles relative URLs and protocol-relative URLs under a single consistent rule. A URL can parse successfully and still be disallowed. If the server performs the redirect, the server must enforce the same policy; client-side checks alone cannot prevent open redirects.

For external links, use an approved host allowlist and only permit the necessary scheme, typically HTTPS. Compare hostnames on exact domain boundaries; do not use string checks like `includes` or `endsWith` without verifying domain boundaries.

## 5. Sources from localStorage and sessionStorage

`localStorage` and `sessionStorage` store string values per origin. Data can be written by the application itself, by a same-origin script, or modified by the user in developer tools. A stored value can outlive the login session or the application version that created it.

Principles:

- Treat every value read from storage as untrusted input.
- Parse and validate against a schema on every read.
- Check the schema version and handle legacy data.
- Bound the length before parsing to avoid unnecessary allocations.
- Never use storage data as authorization evidence.
- Do not store passwords, session secrets, or sensitive tokens in storage if a safer alternative exists.
- Never render storage values through an HTML sink.

Example of saving and reading a profile draft:

~~~js
const DRAFT_KEY = "profile-draft-v1";

function saveDraft(displayName) {
  const value = {
    version: 1,
    displayName
  };

  localStorage.setItem(DRAFT_KEY, JSON.stringify(value));
}

function readDraft() {
  const raw = localStorage.getItem(DRAFT_KEY);

  if (raw === null || raw.length > 16384) return null;

  let value;
  try {
    value = JSON.parse(raw);
  } catch {
    return null;
  }

  if (!value || typeof value !== "object" || Array.isArray(value)) {
    return null;
  }

  if (value.version !== 1) return null;
  if (typeof value.displayName !== "string") return null;
  if (value.displayName.length > 120) return null;

  return { displayName: value.displayName };
}
~~~

When rendering the draft:

~~~js
const draft = readDraft();
const nameNode = document.querySelector("#display-name");

nameNode.textContent = draft ? draft.displayName : "";
~~~

`JSON.parse` only parses JSON syntax; it does not verify the schema, business validity, or trustworthiness of values. Do not arbitrarily merge parsed data into configuration objects or access permissions. Extract only allowed fields, check their types, and construct a new object with a fixed structure.

### Same-origin storage is still untrusted

The Same-Origin Policy restricts other sites from directly reading storage, but it does not turn storage into a trusted vault. Same-origin JavaScript can read and write to it; XSS can access storage; extensions or compromised devices can alter the environment; and users can edit local data.

Do not store roles, admin privileges, payment amounts, or authentication state in storage and trust them when making access decisions. The server must authenticate and authorize on every request. Client state is only for UI experience.

### Stale data and migration

The application must handle cases where users keep tabs open for a long time or upgrade versions while storage still holds an old schema. Use a version field, bounded migrations, or discard incompatible data. Do not attempt to parse or guess old structures using uncontrolled branches. If data is invalid, delete the relevant key or prompt to recreate the draft according to product policy.

## 6. IndexedDB and other stored data

`IndexedDB` stores objects and records asynchronously, often used for offline data, caching, and data larger than `localStorage` limits. Data here is also not automatically trustworthy. A record may originate from an API, a file import, an older application version, or same-origin code.

When reading records:

- Validate the schema and version before use.
- Limit the number of records and field sizes loaded.
- Do not trust stored HTML as safe just because it resides in IndexedDB.
- Use text nodes or a dedicated sanitizer if the product genuinely supports rich HTML.
- Verify server permissions when syncing data; local records do not prove the user is authorized for the resource.
- Handle transaction errors, migrations, and corrupted records in a controlled manner.

The Cache API, service worker caches, and other offline mechanisms require the same mindset. Caches can hold stale responses or content modified by a previous version. Before inserting cached data into the DOM, apply the same validation and rendering rules as data freshly received from the network.

## 7. Message sources from postMessage

`window.postMessage` allows windows or iframes to exchange data. A page can receive messages from another window via the `message` event. The `event.data` field holds the message payload; `event.origin` indicates the sender's origin; `event.source` references the sending window.

Do not process a message based solely on the contents of `event.data`. Verify at least:

1. Is the origin an exact match for an allowed origin?
2. Is the source the expected window or iframe?
3. Does the message match the expected schema, type, fields, and size limits?
4. Is the requested action permitted in the current state?
5. Is the data passed into a safe sink?

Example listener that verifies origin, source, and schema:

~~~js
const trustedOrigin = "https://partner.example.test";
const partnerFrame = document.querySelector("#partner-frame");

window.addEventListener("message", (event) => {
  if (event.origin !== trustedOrigin) return;
  if (event.source !== partnerFrame.contentWindow) return;

  const data = event.data;

  if (!data || typeof data !== "object" || Array.isArray(data)) return;
  if (data.type !== "PROFILE_LABEL") return;
  if (typeof data.label !== "string" || data.label.length > 120) return;

  document.querySelector("#partner-label").textContent = data.label;
});
~~~

Verify origins using exact comparison, including scheme, hostname, and port. Do not use `event.origin.includes("example.test")` because a string containing that domain is not guaranteed to be an allowed origin. Checking `event.source` ensures the message comes from the exact iframe or window with which the relationship was established.

Even when the origin is valid, the data still needs validation. A same-origin page could suffer from XSS or logic bugs; a message from a trusted origin does not guarantee every field and requested action is valid.

### Sending messages with a specific targetOrigin

When sending, specify the exact target origin if the destination origin is known:

~~~js
const partnerOrigin = "https://partner.example.test";

partnerFrame.contentWindow.postMessage(
  {
    type: "REQUEST_PROFILE",
    requestId: "req-123"
  },
  partnerOrigin
);
~~~

Do not use `"*"` as the target origin for sensitive data. A wildcard can deliver the message to whatever origin happens to be in the target window at the time of delivery. Only consider opaque-origin cases when required by the protocol, when data is non-sensitive, and when additional verification is in place.

Do not send tokens, session secrets, or personal data beyond what is strictly needed. Messages should have an explicit schema, type, and request ID to correlate responses with their corresponding requests.

## 8. BroadcastChannel, MessagePort, and worker messages

`BroadcastChannel` enables same-origin browsing contexts to exchange messages by channel name. Because multiple same-origin tabs or frames can participate, do not assume a message only comes from the specific tab the user just opened. Validate type, schema, size, and action permissions just as with other messages.

`MessagePort` and `MessageChannel` establish communication channels with dedicated endpoints. Holding a port handle acts as a capability to send/receive data, but payloads still require validation. Do not transfer ports to untrusted parties or treat holding a port as proof that a user is authenticated.

Web Workers and Service Workers also send messages via similar APIs. Only accept defined message types; bound message counts, sizes, and rates. Never let a message directly trigger a sensitive command without checking state and permissions at the appropriate layer.

A message schema can define:

~~~json
{
  "type": "PROFILE_LABEL",
  "version": 1,
  "requestId": "req-123",
  "payload": {
    "label": "Display Name"
  }
}
~~~

The application must validate `type`, `version`, `requestId`, and `payload` against the schema. Do not simply check `typeof data === "object"` and trust every property. If using JSON Schema or an equivalent validator, enforce input size limits, object depth, array element counts, and string lengths so the validator itself does not become a resource exhaustion vector.

## 9. Messages from WebSocket and API responses

WebSocket messages usually arrive as strings or binary payloads. If the payload is JSON, use `JSON.parse` inside an error-handling block, then validate the schema and check permissions. Do not concatenate messages into HTML.

~~~js
socket.addEventListener("message", (event) => {
  if (typeof event.data !== "string") return;
  if (event.data.length > 32768) return;

  let message;
  try {
    message = JSON.parse(event.data);
  } catch {
    return;
  }

  if (!message || typeof message !== "object") return;
  if (message.type !== "NOTICE") return;
  if (typeof message.text !== "string" || message.text.length > 500) return;

  noticeNode.textContent = message.text;
});
~~~

API responses must also be treated as untrusted data on the client. The server could have a bug, database records could have been malformed on entry, an external service could be compromised, or the response might not match the schema version the client expects.

Use schema versioning, type checks, and range validation. For sensitive data, the server remains the enforcement point for authorization. Simply receiving a field in JSON on the client does not mean the user is authorized to perform every action associated with that field.

## 10. Choosing a sink based on data context

After reading and validating a source, select an API based on where the data will be used.

| Sink / destination | Preferred handling | Additional controls |
|---|---|---|
| Display text | `textContent`, `createTextNode` | Bound length and validate against schema. |
| DOM structure | `createElement`, `append`, `replaceChildren` | Application decides tag names and structure. |
| URL navigation | `URL` and scheme/origin/path checks | Route/host allowlist, prevent open redirects. |
| URL attribute | Assign `href`/`src` after parsing and checking URL | Scheme and destination must be permitted. |
| Rich HTML text | Dedicated sanitizer with allowlist | Only use when feature needs markup; never write regex sanitizers. |
| CSS/style | Class allowlist or fixed property with validated value | Do not accept arbitrary CSS. |
| JavaScript execution | Do not pass untrusted sources to `eval`, `Function`, or inline scripts | Pass data via JSON serialization and safe APIs. |
| Template source | Static templates; data passed via model | Never compile template sources from URL, storage, or messages. |

`textContent` is the default choice when only displaying text. `innerHTML`, `outerHTML`, and `insertAdjacentHTML` are HTML parsing sinks. A string that has been type-checked or retrieved from storage is still unsafe for these sinks unless processed by an appropriate sanitizer.

For URLs, use a URL parser and verify scheme and destination. For HTML attributes, ensure attribute names are fixed and do not use event handler attributes. For JavaScript, never concatenate input into code; pass data using proper serialization mechanisms. There is no single universal escaping function that works for all contexts.

## 11. Canonicalization, decoding, and validation

A source may contain percent-encoding, Unicode, JSON escapes, or different representations of the same value. Parse according to the format first, then validate against the representation the application will actually use.

- URL query: use `URLSearchParams` instead of manually decoding or splitting.
- Full URL: use `URL` and check origin/host/path after parsing.
- JSON: use `JSON.parse` then validate schema; do not re-parse with another interpreter.
- Unicode identifier: apply a normalization policy appropriate for the field type before comparison.
- Message: validate schema and protocol version; do not arbitrarily decode payloads multiple times.

Do not decode the same data across multiple layers. If a gateway decodes once and the application decodes again, encoded characters can turn into delimiters after validation. Clearly define which layer owns parsing/decoding and use the same interpretation across gateway, router, and application.

Validation should focus on business rules: allowed enums, properly formatted IDs, numbers within range, strings of reasonable length, and schema conformance. Blacklisting a few characters is not a reliable way to prevent injection. Even validated data must still be passed into a safe sink.

## 12. Do not confuse sources with authentication or authorization

URLs, storage, and messages often carry values like `userId`, `role`, `isAdmin`, `tenantId`, `returnTo`, or `accountId`. These are merely input data. Users can edit URLs or storage; messages can be sent from another context; API responses can be stale or inconsistent with current state.

Never use these client-side values to make authorization decisions:

- Do not trust `isAdmin` or `role` read from `localStorage`.
- Do not let `userId` in a query parameter determine the logged-in user.
- Do not accept `tenantId` in a message without verifying against the session and server permissions.
- Do not treat a message's referrer or origin as proof that a user is logged in.
- Do not let a URL containing a resource ID bypass ownership checks.

The server must authenticate identity and verify authorization for data operations. The client can show or hide buttons to improve UX, but it never replaces server-side authorization.

## 13. Size and rate limits for DOM sources

Data from browser sources can cause resource exhaustion or UI degradation even without injection. Enforce limits on:

- Length of query strings, fragments, and URL values read.
- Number of query keys and occurrences of a single key.
- Size of strings read from storage before parsing.
- Number of records fetched from IndexedDB and size per record.
- Message size and object depth being validated.
- Rate of messages or events processed.
- Number of DOM nodes created and render frequency within a time window.

If receiving continuous messages, apply throttling/debouncing or a bounded queue as required. Do not accumulate unbounded messages or records into the DOM. When limits are exceeded, drop or reject the message per contract, record necessary metrics, and avoid logging entire payloads.

## 14. Logging and privacy

URLs and messages can contain tokens, emails, transaction IDs, search queries, or personal data. `document.referrer` may also carry the previous page's query string depending on the Referrer Policy. Storage can contain user-entered data.

When logging or collecting telemetry:

- Do not log full URLs if queries might contain secrets; redact sensitive keys.
- Do not log raw message payloads or storage values by default.
- Log source type, request/correlation ID, event type, and validation outcome as needed.
- Restrict log retention and access permissions.
- Encode data when writing into log formats to prevent log injection.
- Do not use raw URLs or messages as metric labels with unbounded cardinality.

Referrer Policy can reduce the amount of URL information shared with other origins. Use a policy suited to the product and avoid placing secrets in query strings or fragments. Queries can be recorded in browser history, proxy logs, analytics, and observability systems; fragments are generally not sent to servers but can still appear client-side and in history.

## 15. Combined example: rendering notices from URL, draft, and message

Suppose a page has three features: displaying a tab from the URL, restoring a display name from a draft, and receiving notices from a partner iframe. All three sources are parsed and validated separately before being inserted into text nodes.

~~~js
const allowedTabs = new Set(["overview", "activity"]);
const tabParams = new URLSearchParams(location.search);
const requestedTab = tabParams.get("tab");
const activeTab = allowedTabs.has(requestedTab)
  ? requestedTab
  : "overview";

const draftRaw = localStorage.getItem("profile-draft-v1");
let displayName = "";

if (draftRaw && draftRaw.length <= 16384) {
  try {
    const draft = JSON.parse(draftRaw);

    if (
      draft &&
      typeof draft === "object" &&
      !Array.isArray(draft) &&
      draft.version === 1 &&
      typeof draft.displayName === "string" &&
      draft.displayName.length <= 120
    ) {
      displayName = draft.displayName;
    }
  } catch {
    // Corrupted data: fall back to default value.
  }
}

document.querySelector("#active-tab").textContent = activeTab;
document.querySelector("#display-name").textContent = displayName;

const partnerFrame = document.querySelector("#partner-frame");
const partnerOrigin = "https://partner.example.test";

window.addEventListener("message", (event) => {
  if (event.origin !== partnerOrigin) return;
  if (event.source !== partnerFrame.contentWindow) return;

  const data = event.data;
  if (!data || typeof data !== "object" || Array.isArray(data)) return;
  if (data.type !== "NOTICE") return;
  if (typeof data.text !== "string" || data.text.length > 300) return;

  document.querySelector("#partner-notice").textContent = data.text;
});
~~~

This example illustrates that each source has its own validation workflow:

- URL parameters are parsed with `URLSearchParams` and selected from an allowlist.
- Storage is size-bounded, JSON-parsed with error handling, and checked for schema/version.
- Messages are checked for origin, source, type, and length.
- All displayed content goes into `textContent`.

In a real application, server-side permission checks must be added for all data actions. If a message requests an account update or transaction, checking origin and schema only validates the format and protocol; the server must still authenticate the user, check CSRF if applicable, and authorize the action.

## 16. Testing and source-to-sink review

A good test suite must verify individual sources, transformations, and final sinks.

### URL tests

- Missing, empty, repeated, and oversized query parameters.
- Unicode values, delimiters, and malformed percent-encoding.
- Fragments containing unsupported routes or states.
- Relative, absolute, protocol-relative redirect URLs, and origins outside the allowlist.
- Empty referrer or referrer from an untrusted origin.
- Verify query/fragment values are never passed to HTML parser sinks.

### Storage tests

- Missing keys, malformed JSON, and outdated schema versions.
- Wrong object types, missing fields, extra fields, and oversized values.
- Client-modified role/permission values do not alter server privileges.
- Storage data containing markup is rendered as text.
- Outdated or incompatible IndexedDB records are handled according to migration policy.

### Message tests

- Wrong origin, different scheme/port, and origins with deceptive lookalike domain strings.
- Source is a different iframe/window than expected.
- Wrong message type, missing fields, wrong field types, or oversized payloads.
- Repeated messages, out-of-order delivery, or messages arriving after component unmount.
- Payloads containing markup are rendered as text; messages cannot invoke actions outside the allowlist.

### Sink tests

- Verify text nodes contain the expected content.
- Verify no unexpected elements or event handlers are created.
- Verify URL attributes only accept allowed schemes, hosts, and routes.
- Audit `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, `Function`, and framework raw HTML APIs.
- Verify CSP/Trusted Types if the application deploys these layers.

Tests should not merely assert that a response contains a string. Inspect the DOM tree, actual attributes, parsed URLs, and navigation behavior in a browser. Use benign test data to verify the data/code boundary.

## 17. Additional defense-in-depth layers

Safe DOM APIs and source-to-sink validation are the core focus. Additional layers help reduce impact and catch remaining bugs:

- **Content Security Policy (CSP):** restricts script sources and prefers nonces/hashes; reduces the likelihood of unintended script execution.
- **Trusted Types:** can require data entering certain DOM injection sinks to pass through a controlled policy.
- **Referrer Policy:** restricts URL information sent to other sites.
- **Iframe sandbox:** limits capabilities of embedded content; configure origin and permissions to the minimum required.
- **Origin isolation:** separate untrusted content or user-uploaded content from sensitive application origins when appropriate.
- **Server-side authorization:** every sensitive action is verified on the server regardless of client state.
- **Dependency updates:** keep frameworks, sanitizers, and URL/message handling libraries up to date.

CSP and Trusted Types are defense-in-depth layers. They do not replace keeping template sources static, validating URLs, checking message origin/schema, and using safe DOM APIs.

## 18. Implementation checklist

- [ ] Inventoried DOM sources: URL, storage, messages, APIs, and offline data.
- [ ] Every source is treated as untrusted with explicit schema and validation.
- [ ] URLs are parsed with `URL`/`URLSearchParams`; repeated keys, lengths, and routes are handled per policy.
- [ ] URLs/referrers are never used as authentication or authorization evidence.
- [ ] Navigation URLs are validated for scheme, origin, host, and path; redirects only go to permitted destinations.
- [ ] `localStorage`, `sessionStorage`, `IndexedDB`, and caches are validated on every read.
- [ ] Storage contains no sensitive secrets if safer options exist; storage data does not determine permissions.
- [ ] Messages verify exact origin, expected source, type, schema, version, and size.
- [ ] `postMessage` uses a specific `targetOrigin`; avoid wildcards for sensitive data.
- [ ] `BroadcastChannel`, `MessagePort`, worker, and WebSocket payloads are also validated.
- [ ] Text data goes into `textContent`/`createTextNode`; rich HTML only goes through a dedicated sanitizer.
- [ ] URLs, CSS, HTML attributes, and JavaScript have separate context-specific controls.
- [ ] Size, rate, and node limits are enforced to protect resources.
- [ ] Logs redact query secrets, storage values, and message payloads; log formats prevent injection.
- [ ] Source-to-sink tests exist for URL, storage, message, and DOM sinks in a real browser.
- [ ] CSP, Trusted Types, Referrer Policy, and iframe sandboxing are configured where appropriate.

## 19. Conclusion

URLs, browser storage, and messages are common DOM sources, yet none of them is automatically trustworthy. Parse URLs using dedicated APIs, validate routes and navigation targets; check schemas/versions and bound storage data; verify message origin, source, and payload. Trace flows from source through transformation to sink, and use `textContent` or structured DOM APIs for text content. URLs, HTML, CSS, JavaScript, and rich HTML each require dedicated handling. Authorization must still be enforced on the server.
