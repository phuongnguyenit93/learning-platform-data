# Preventing JSON Hijacking and Misinterpreted Responses

## Objectives

JSON is a ubiquitous data interchange format between browsers and servers. A JSON response can still carry risk if an endpoint returns sensitive data under inadequate authentication conditions, if the response is interpreted by a browser or client as JavaScript/HTML, or if an application uses a code-execution mechanism instead of a JSON parser. JSON hijacking is a class of techniques that abuse how browsers load and process responses to attempt to access JSON data from another origin. Misinterpreted responses can also lead to XSS, data exposure, or hard-to-detect processing bugs.

After this lesson, you will be able to:

- Explain JSON hijacking and the limits of the same-origin policy.
- Configure JSON responses with accurate content types and anti-MIME-sniffing protections.
- Produce and parse JSON safely, avoiding JSONP, `eval`, and data execution.
- Combine authentication, authorization, CORS, cookies, and CSRF defenses for their intended purposes.
- Test responses served with wrong MIME types, interpreted as scripts, or containing unauthorized data.

## 1. What Is JSON Hijacking?

JSON hijacking is a way of exploiting cross-site resource loading—often via HTML elements such as `<script>`—to attempt to access JSON data that an authenticated user is authorized to view. In historical browsers and techniques, an endpoint returning JSON with JavaScript-compatible structure—particularly a top-level array—could be loaded as a script. Older techniques abused array execution or element-access behaviors to leak data.

The Same-Origin Policy (SOP) restricts a page from reading data from another origin via browser APIs. However, SOP does not prevent a browser from sending requests or loading every kind of resource from another origin. For instance, a page can reference a resource using `<script src="...">`; the browser can fetch and process that resource under script rules, even though the calling page is not permitted to read the response as an ordinary response object.

A risk scenario may include:

1. A user logs into an application and the browser holds a valid session cookie.
2. The user opens a page controlled by an attacker in the same browser.
3. That page attempts to load the application's JSON endpoint using cross-origin resource embedding.
4. If the endpoint accepts requests carrying cookies and the response can be interpreted as a script under browser conditions, data may become accessible via an applicable exploitation technique.

Modern browsers have added multiple mitigations against historical JSON hijacking techniques. Exploitability depends on response structure, authentication mechanisms, browser behavior, and enabled protections. One should neither assume every JSON endpoint can be hijacked nor rely solely on a specific browser version's behavior to protect data.

## 2. Distinguishing JSON Hijacking, CSRF, CORS, and MIME Confusion

These concepts are related but address different problems:

| Concept | Core issue | Related controls |
| --- | --- | --- |
| JSON hijacking | Another site tries to make the browser load/interpret a session-protected JSON response | Non-executable responses, appropriate XSSI protection, authentication, and access control |
| CSRF | Another site causes the browser to send a state-changing request with automatically attached credentials | CSRF tokens, SameSite cookies, Origin/Referer checks, and Fetch Metadata |
| CORS | Policy permitting JavaScript on another origin to read responses via APIs such as `fetch` | Origin allowlist, restricting credentials, and required methods/headers |
| MIME confusion/sniffing | The browser or client interprets content as a different data type than the server intended | Accurate `Content-Type`, `X-Content-Type-Options: nosniff`, format-specific parser |
| XSS | Untrusted data is interpreted as executable HTML/JavaScript within the page | Context-aware output encoding, sanitizers when needed, and safe DOM APIs |

Do not use one control as a replacement for all others. CORS is not a general-purpose anti-CSRF mechanism; CORS primarily governs whether JavaScript on another origin can read a response. SameSite cookies can reduce certain cross-site credentialed requests, but they do not replace authorization. `nosniff` does not fix an endpoint that returns the wrong data or permits unauthorized access.

## 3. Returning JSON with the Correct Content Type

### 3.1. Use `application/json`

JSON responses should declare an appropriate content type, typically:

```http
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff
```

`Content-Type` informs the client that the body is JSON. `X-Content-Type-Options: nosniff` instructs the browser not to sniff the content type in supported contexts, helping reduce the risk of the response being interpreted as another resource type.

Do not return JSON APIs with content types like `text/html`, `text/plain`, or `application/javascript` merely because the body is human-readable text. In particular, do not declare a JSON response as JavaScript for convenient embedding in `<script>`.

### 3.2. Do Not Rely on Extensions or Content to Infer Response Type

A path ending in `.json` does not automatically guarantee the response has the right MIME type. Similarly, a JSON-looking body does not mean browsers or clients will process it as JSON. Configure headers at the server/framework for the specific endpoint and verify through integration testing.

Do not use the client-supplied `Content-Type` to decide how to format the response. The server must determine the response type based on the route and API contract. If an endpoint can return multiple formats, each branch must set headers matching the actual body.

### 3.3. Error Handling Must Also Use a Consistent Content Type

A common bug occurs when an endpoint normally returns JSON, yet upon an exception returns an HTML error page from a reverse proxy or framework. The client still calls `response.json()` and hits a parse failure, or other code inadvertently inserts the error HTML into the DOM.

Define error responses according to the API contract, such as a JSON object with an error code and appropriate details:

```json
{
  "error": {
    "code": "invalid_request",
    "message": "Invalid request"
  }
}
```

Do not return stack traces, internal paths, queries, tokens, or sensitive data in error responses. If a gateway or proxy generates its own error pages, configure it so clients can distinguish those responses and do not treat them as valid JSON.

## 4. Safe JSON Generation and Parsing

### 4.1. Use a Standard Serializer

Do not manually concatenate strings to build JSON. Use the framework's or standard library's serializer to handle quotes, backslashes, control characters, Unicode, numbers, and null values:

```javascript
const payload = {
  displayName: user.displayName,
  active: user.active
};

res.status(200);
res.type("application/json; charset=utf-8");
res.set("X-Content-Type-Options", "nosniff");
res.send(JSON.stringify(payload));
```

This is an Express-style illustration. In real frameworks, prefer built-in JSON response APIs so the framework serializes and sets headers consistently. Do not wrap values in quotes manually and do not replace a JSON serializer with HTML escaping.

### 4.2. Use a JSON Parser, Never `eval`

On the client side, parse JSON with a parser dedicated to JSON:

```javascript
const response = await fetch("/api/profile", {
  credentials: "same-origin",
  headers: { "Accept": "application/json" }
});

const contentType = response.headers.get("content-type") || "";
if (!contentType.toLowerCase().startsWith("application/json")) {
  throw new Error("Unexpected response content type");
}

if (!response.ok) {
  throw new Error("API request failed");
}

const profile = await response.json();
```

`response.json()` parses the body into data according to JSON rules. Do not use `eval(responseText)`, `Function(responseText)`, or inject the body into `<script>` to turn JSON into JavaScript. JSON is data only; it neither needs to be nor should be executed.

After parsing, values remain untrusted data. When inserting them into the DOM, use `textContent` or auto-escaping templates; when building URLs, parse and validate the URL; when using with SQL, bind parameters. Successful JSON parsing does not mean content is business-valid or safe for other output sinks.

## 5. Preventing XSSI and Responses Interpretable as Scripts

### 5.1. What Is XSSI?

Cross-Site Script Inclusion (XSSI) is a class of issues involving a page on another origin embedding a script resource from an application. If an endpoint returns content interpretable as JavaScript, an external page can leverage script-loading mechanisms and runtime characteristics to attempt to access data. XSSI is often discussed alongside JSON hijacking, though its scope is broader because it can involve script responses or embedded data.

One defensive technique is prepending an anti-XSSI prefix to sensitive JSON responses, for example:

```text
)]}',
{"account":{"displayName":"Example"}}
```

This prefix prevents the response from being JavaScript/JSON syntax that can be directly embedded and executed as a script in standard ways. The trusted API client strips the exact defined prefix before passing the remainder to the JSON parser. Do not strip prefixes arbitrarily or apply this step to responses outside the contract.

### 5.2. When Should a Prefix Be Used?

An anti-XSSI prefix can be useful for APIs returning sensitive data to browsers, especially when defense-in-depth is needed against script-inclusion techniques. It must be implemented consistently on server and client, clearly documented, and tested. If your framework or API platform already includes an XSSI protection mechanism, follow the platform guidance.

Do not treat a prefix as a substitute for authentication or authorization. An unauthorized user must still never receive the data; an authorized user must still receive responses via policy-compliant endpoints. A prefix also does not protect other endpoints that return data as JavaScript or JSONP.

### 5.3. JSON Object Wrappers vs. Top-Level Arrays

Some systems wrap data inside a top-level object rather than returning a raw array:

```json
{
  "data": [
    { "id": 1, "name": "Example" }
  ]
}
```

A wrapper object can reduce the likelihood of the response being usable as an array expression in certain historical techniques. However, a wrapper should not be viewed as the sole anti-hijacking control or as guaranteeing absolute safety across all browsers. Combine accurate content types, `nosniff`, authentication/authorization, CORS controls, and anti-XSSI prefixes where appropriate.

## 6. Do Not Use JSONP for Sensitive Data

JSONP (JSON with Padding) returns data wrapped inside a JavaScript function call, for example:

```javascript
callback({ "name": "Example" });
```

Browsers can load JSONP responses via `<script src="...">` and execute the callback. This mechanism was used before CORS became widespread, but it turns response data into JavaScript code and lets any origin embedding the script receive the data. Do not use JSONP for personal data, account information, or session-protected responses.

Prefer `fetch`/XMLHttpRequest with JSON and explicit CORS configuration when cross-origin access is genuinely required. If legacy systems still support JSONP, remove or strictly restrict the endpoint, never return sensitive data, disallow arbitrary callbacks, and plan migration to a standard JSON API.

## 7. Authentication, Authorization, and Cookies

JSON hijacking cannot be solved with headers alone. Endpoints must verify whether the caller is authorized to receive the specific data:

- Require authentication for private data.
- Enforce object-level and tenant-scoped authorization; do not check only that the user is logged in.
- Return only permitted API fields; avoid serializing entire internal objects.
- Do not rely on hard-to-guess URLs or random IDs in place of authorization.
- Use session cookies with `Secure`, `HttpOnly`, and `SameSite` attributes suited to the application flow.

`HttpOnly` prevents JavaScript from reading cookies via APIs such as `document.cookie`, yet browsers may still automatically attach cookies on matching requests. `SameSite` controls certain ways cookies are sent in cross-site contexts; `Lax` or `Strict` typically reduces cookie transmission in cross-site scenarios, while `None` requires `Secure` and a clear business justification. Test login, callback, and integration flows before selecting a policy.

Do not view `SameSite` as a replacement for authorization or CSRF protection. It is a risk-reduction layer governing how browsers send cookies.

## 8. CORS and Cross-Origin Access Control

CORS allows the server to specify which origins JavaScript may read responses from. If an API does not require cross-origin access, do not enable broad CORS. If required, allow only trusted origins and the methods/headers actually needed.

Example response for an allowed origin:

```http
Access-Control-Allow-Origin: https://portal.example
Access-Control-Allow-Credentials: true
Vary: Origin
```

When using credentials, do not set `Access-Control-Allow-Origin: *`. You must respond with the specific origin validated against an allowlist and consider `Vary: Origin` when responses vary by Origin. Do not reflect arbitrary `Origin` values from requests without validation.

CORS is not authorization: it does not decide whether a user is allowed to view a record. Nor does CORS prevent all cross-origin requests from being sent; it primarily controls whether scripts on another origin can read responses through CORS-governed mechanisms. A form or certain simple requests can still be sent to the server, so state-changing operations need separate CSRF protection.

## 9. CSRF Protection for Cookie-Authenticated APIs

If a state-changing endpoint relies on session cookies, apply appropriate CSRF protection. Commonly combined controls include:

- Session-bound CSRF tokens or framework-supported token mechanisms.
- Checking `Origin` and, where needed, `Referer` against an exact origin allowlist.
- Using Fetch Metadata such as `Sec-Fetch-Site` to identify cross-site requests and apply an appropriate policy.
- Configuring `SameSite` on session cookies.
- Never using `GET` for state-changing operations.
- Requiring custom headers or non-simple content types where suitable, though never treating this alone as sufficient if the endpoint accepts other request formats.

Custom headers can trigger a CORS preflight for cross-origin requests, but the server must configure CORS properly and not permit arbitrary origins. CSRF tokens remain a standard and explicit choice for cookie-based applications. JSON hijacking focuses on reading/interpreting responses; CSRF focuses on forging impactful requests. An API may require both sets of controls.

## 10. Avoiding Misinterpreted Responses

The following scenarios should be reviewed:

| Scenario | Risk | Remediation |
| --- | --- | --- |
| JSON returned with `text/html` | Browsers may process it as HTML in certain contexts | Set `application/json`; use `nosniff` |
| JSON returned with a JavaScript MIME type | May be loaded as a script in matching embedding contexts | Do not use script MIME types; consider an XSSI prefix |
| API returns an HTML error page | Clients expecting JSON may fail parsing or insert HTML into the DOM | Standardize error responses and verify status/content type |
| Client uses `eval` to parse | JSON becomes executable code | Use a standard JSON parser |
| JSONP callback | Response executes as script in the embedding origin | Eliminate JSONP for sensitive data |
| Proxy alters content type | Response no longer matches the API contract | Check headers at the boundary and in integration tests |
| API returns entire ORM object | Exposes internal or secret fields | Use response DTO/schema allowlists |

`X-Content-Type-Options: nosniff` is a useful protective layer, but it is not a substitute for setting an accurate `Content-Type`. Nor does it make malicious HTML content safe if an endpoint is intentionally served as `text/html`.

## 11. Example of a Safe JSON Endpoint Design

Suppose `/api/profile` returns private profile information. A suitable design might include:

**Server:**

```text
authenticate session
authorize current user to read the requested profile
select only fields allowed by the profile response schema
serialize using the framework JSON serializer
set Content-Type: application/json; charset=utf-8
set X-Content-Type-Options: nosniff
optionally prepend the documented XSSI prefix for sensitive browser APIs
return the response
```

**Client:**

```javascript
const response = await fetch("/api/profile", {
  credentials: "same-origin",
  headers: { "Accept": "application/json" }
});

if (!response.ok) {
  throw new Error("Unable to load profile");
}

const type = response.headers.get("content-type") || "";
if (!type.toLowerCase().startsWith("application/json")) {
  throw new Error("Unexpected response type");
}

const body = await response.text();
const jsonText = removeExactDocumentedXssiPrefix(body);
const profile = JSON.parse(jsonText);
document.querySelector("#profile-name").textContent = profile.displayName;
```

`removeExactDocumentedXssiPrefix` is an illustrative function that strips only the exact documented prefix if present. If the API does not use a prefix, the client can call `response.json()` directly. Do not write functions that arbitrarily strip leading characters from responses, as that can mask malformed responses. The client must still handle network errors, status codes, content types, and data schemas per the contract.

## 12. Testing JSON Responses and Browser Behavior

Testing must inspect bodies, headers, and how browsers process responses:

| Test category | Scenario | Expected outcome |
| --- | --- | --- |
| Content type | Success and error responses | Both carry content types matching the body |
| MIME sniffing | JSON responses loaded in resource contexts | Includes `nosniff`; not unintentionally interpreted as HTML/script |
| Serialization | Quotes, backslashes, newlines, Unicode, null | Valid JSON, accurate round-trip |
| Parsing | Malformed body or HTML error page | Client rejects cleanly, does not use `eval` |
| XSSI prefix | Response has documented prefix | Client strips only the exact prefix before parsing JSON |
| Top-level shape | Array and object responses | Follows contract; does not rely on wrapper as sole defense |
| Authentication | Unauthenticated or expired session requests | Private data is not returned |
| Authorization | User requests out-of-scope profile | Rejected per policy, no data leak |
| CORS | Allowed, disallowed, and spoofed Origin | Only allowlisted origins can read responses |
| Credentials | Cross-site requests and SameSite cookies | Cookies are sent per configured policy |
| CSRF | State-changing requests from external origins | Blocked by token/Origin/Fetch Metadata policy |
| JSONP | Requests with callback parameter | Does not execute callback for sensitive data |

Test across supported browsers and versions. In particular, inspect responses passing through CDNs, reverse proxies, API gateways, and authentication middleware, since these layers can alter headers or produce error pages different from the origin application.

## 13. Deployment Review Checklist

- Do JSON endpoints return `Content-Type: application/json` matching the body?
- Is `X-Content-Type-Options: nosniff` set on applicable responses?
- Is JSON generated with a standard serializer and parsed with a JSON parser?
- Have `eval`, `Function`, JSONP, and script-embedded data patterns been eliminated?
- Do sensitive APIs enforce authentication and per-object authorization?
- Have anti-XSSI prefixes or wrapper objects been considered as defense-in-depth where appropriate?
- Does CORS use a specific origin allowlist and handle credentials properly?
- Do session cookies use appropriate `Secure`, `HttpOnly`, and `SameSite` settings?
- Do state-changing endpoints have CSRF protection and avoid GET?
- Do error responses, proxies, and gateways preserve accurate content types?
- Do clients verify status, content type, and treat JSON strictly as data?
- Do response schemas exclude internal fields and unnecessary sensitive data?

Preventing JSON hijacking and misinterpreted responses requires multiple layers of control. Returning JSON with the right MIME type, preventing sniffing, serializing/parsing via standard APIs, avoiding JSONP and data execution, and protecting endpoints with purpose-built authentication, authorization, CORS, and CSRF controls ensure data is handled strictly as data throughout the request lifecycle.
