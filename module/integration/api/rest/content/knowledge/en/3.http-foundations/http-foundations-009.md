# Reading Real HTTP Exchanges with curl or Developer Tools

A screen displaying "Could not load order" does not tell you where the problem lies. Did the browser even send a request? Did the API return `401` due to missing credentials, `404` from a wrong URI, or `200` with data the UI failed to understand? To answer that, you need to read the HTTP exchange between client and server.

Within the `INTEGRATION_API_REST` module, this skill connects HTTP foundations with resource design, URIs, methods, status codes, and data contracts. You will use `curl` to send controlled requests, use browser developer tools to observe application behavior, and compare both pieces of evidence. These steps apply to REST APIs built with Java/Spring or equivalent technologies.

After this lesson, you will be able to:

- Break an exchange into method, URL, request headers, request body, status code, response headers, and response body.
- Choose the right `curl` flags to inspect needed data while understanding what was actually sent.
- Read a data fetch in the Network panel, including redirects, caching, and CORS preflights.
- Distinguish connection errors, HTTP errors, data-contract errors, and browser policy enforcement.
- Record sufficient evidence to reproduce an issue without exposing tokens, cookies, or personal data.

## 1. Preparing the Observation Scenario

Suppose a retail service exposes these endpoints:

| Request | Meaning in Example |
| --- | --- |
| `GET /api/products/42` | Read product with ID `42` |
| `GET /api/products?limit=2&sort=id` | Read a page of the product list |
| `POST /api/orders` | Create an order |
| `GET /api/orders/ord-107` | Read the newly created order |

Addresses, resource IDs, tokens, and outputs in this lesson are illustrative data. These endpoints are not automatically started by the lesson. To practice, use a local API or test environment you have permission to access, substituting URLs and payloads matching its contract. Never assume an arbitrary API returns the exact headers shown in examples.

Commands in `bash` blocks use Bash syntax, suitable for Git Bash, WSL, or similar terminals. Check your tool with:

```bash
curl --version
```

On Windows PowerShell, invoke `curl.exe` explicitly to run the real curl binary, since some environments alias `curl` to a different command:

```powershell
curl.exe --version
curl.exe -sS -v "http://localhost:8080/api/products/42"
```

Multi-line commands and JSON quoting depend on your shell. Do not copy Bash `\` line continuations verbatim into PowerShell. When a URL contains `&`, always quote the entire URL so the shell does not split it into separate commands.

## 2. Look at Structure Before Reading Details

### 2.1. What Is in a Request?

A request represented in HTTP/1.1 text format might look like:

```http
GET /api/products/42 HTTP/1.1
Host: localhost:8080
Accept: application/json
X-Request-ID: demo-read-001

```

Read line by line:

1. `GET` is the method: the client wants to read a representation of the resource.
2. `/api/products/42` is the request target in ordinary direct-connection form. Scheme `http` and authority `localhost:8080` come from the URL used to connect; the `Host` header expresses authority in HTTP/1.1.
3. `HTTP/1.1` is the protocol version in this representation.
4. `Accept: application/json` expresses the representation type the client wishes to receive.
5. `X-Request-ID` is an application-convention header in this example used to correlate requests with logs.
6. The blank line terminates the header section. This GET request sends no body.

With the URL `http://localhost:8080/api/products?limit=2&sort=id`, `?limit=2&sort=id` is the query string. It is not a JSON body. When diagnosing pagination, check parameter names, values, and sort order as interpreted by the server.

### 2.2. What Is in a Response?

The server may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=60
ETag: "product-42-v7"
X-Request-ID: demo-read-001

{"id":42,"name":"Bàn phím","price":{"amount":450000,"currency":"VND"}}
```

Here:

- `200` reports request processing outcome per HTTP semantics.
- `Content-Type` describes the data type of the returned body.
- `Cache-Control` supplies caching directives; in this example, private caches may reuse the response while fresh during the allowed window, while shared caches must not store it.
- `ETag` is the representation's validator, useful for checking whether cached data is still valid.
- `X-Request-ID` helps locate matching logs if components propagate and record it.
- The blank line separates headers from the JSON body.

Request `Accept` and response `Content-Type` serve different roles. When a client sends JSON in a request, the request also needs `Content-Type` describing that JSON. Never infer the request body's type from `Accept`.

### 2.3. This Is a Human-Readable Display

HTTP/2 and HTTP/3 do not transmit those text lines verbatim in HTTP/1.1 format. Tools may re-render the details into readable form, such as `HTTP/2 200` or pseudo-headers `:method`, `:path`, `:authority`, `:scheme`, `:status`.

Therefore, do not treat quotes, letter casing, header ordering, or reason phrases like `OK` in a tool window as literal wire bytes. HTTP field names are case-insensitive; field values have their own rules. When reading a REST API, first identify method, target, status, meaningful headers, and the tool-decoded body.

## 3. Choosing curl Inspection Modes

Running the basic command usually prints only the response body:

```bash
curl 'http://localhost:8080/api/products/42'
```

To read the entire exchange, explicitly choose what to display.

| Option | Output or Behavior | Key Point to Remember |
| --- | --- | --- |
| `-i`, `--include` | Prepends response headers before the body output | Does not display request headers |
| `-v`, `--verbose` | Shows connection details plus request/response headers | Verbose info goes to stderr; body defaults to stdout |
| `-sS` | Hides progress meter while still showing curl errors | Does not turn HTTP `4xx` or `5xx` into non-zero exit codes |
| `-H`, `--header` | Adds or overrides a request header | Headers may contain sensitive data |
| `-I`, `--head` | Sends a HEAD request | May behave differently from GET; not "GET with hidden body" |
| `-D -` | Writes response headers to stdout | Pair with `-o` when separating body |
| `-o <dest>` | Writes response body to chosen destination | Destination can be a null device to discard output |
| `-L`, `--location` | Follows supported HTTP redirects | Can generate multiple requests; read each hop |
| `-w`, `--write-out` | Prints additional metrics after transfer | Pick specific fields to avoid mixing with body |
| `--data-binary` | Sends body data per this option's rules | Normally causes curl to choose POST unless another option changes method |

### 3.1. Reading Both Request and Response

```bash
curl -sS -v \
  -H 'Accept: application/json' \
  -H 'X-Request-ID: demo-read-001' \
  'http://localhost:8080/api/products/42'
```

Illustrative condensed output:

```text
* Connected to localhost (...) port 8080
> GET /api/products/42 HTTP/1.1
> Host: localhost:8080
> User-Agent: curl/...
> Accept: application/json
> X-Request-ID: demo-read-001
>
< HTTP/1.1 200 OK
< Content-Type: application/json
< Cache-Control: private, max-age=60
< ETag: "product-42-v7"
< X-Request-ID: demo-read-001
<
{"id":42,"name":"Bàn phím","price":{"amount":450000,"currency":"VND"}}
```

How to read the prefixes:

- `*`: information curl prints about connection, TLS, or transfer; not HTTP headers.
- `>`: request information displayed by the tool.
- `<`: response information displayed by the tool.
- Unprefixed JSON is the response body in the example.

Terminals usually display stdout and stderr together in the same pane. If you pipe only stdout into another tool, verbose output may still appear on the terminal. Under HTTP/2, display formatting may differ from this example; read for meaning rather than relying strictly on line format.

### 3.2. Viewing Only Response Headers and Body

```bash
curl -sS -i \
  -H 'Accept: application/json' \
  'http://localhost:8080/api/products/42'
```

Use `-i` when the question is "What status code, media type, and headers did the server return?" Use `-v` when you also need "Which method, path, and headers did the client send?" Enabling both unintentionally can print headers twice across two streams and hurt readability.

### 3.3. Checking a GET Without Printing the Body

In Bash:

```bash
curl -sS -D - -o /dev/null \
  'http://localhost:8080/api/products/42'
```

In Windows PowerShell:

```powershell
curl.exe -sS -D - -o NUL "http://localhost:8080/api/products/42"
```

Both commands still send GET and discard the body client-side. By contrast, `curl -I URL` sends HEAD. Servers, gateways, or security rules may handle HEAD differently from GET; checking with HEAD does not prove a GET with a body works. Nor does HEAD reduce server cost uniformly across implementations.

## 4. Reading a GET as a Data-Contract Check

For a product read request, walk through six questions in order:

1. **Can it connect?** Were there DNS, connection-refused, or TLS failures before receiving an HTTP response?
2. **Is the target right?** Do scheme, host, port, path, and query match the intended environment and resource?
3. **Is the method right?** Was the real request GET, or did a tool option or redirect alter what you thought was sent?
4. **What does the status say?** For example, `200`, `304`, `401`, `404`, and `503` require different interpretations.
5. **What do headers describe?** Check `Content-Type`, caching, auth, redirects, and trace headers.
6. **Does the body match the contract?** Are types, required fields, currency units, error structures, or pagination structures right?

For instance, both responses below might carry `200`, yet mean different things to an application:

```json
{"id":42,"price":{"amount":450000,"currency":"VND"}}
```

```json
{"id":"42","price":"450.000 đ"}
```

If the contract requires `id` to be a number and `price` to be an object, the second response breaks integration despite HTTP `200`. An HTML login page returned with `200` does not become product data just because the status is success either. Check `Content-Type`, final URL, and body before concluding.

For a paginated list, try:

```bash
curl -sS -i \
  -H 'Accept: application/json' \
  'http://localhost:8080/api/products?limit=2&sort=id'
```

If the API publishes `items` and `nextCursor`, inspect both. Two elements inside `items` do not prove that is the entire list. Read how the API represents the next page; never assume every service uses Spring's `page`, `size`, or `totalElements`.

## 5. Observing Requests with Bodies and Resource Creation Outcomes

The following Bash example creates an order in a test environment:

```bash
curl -sS -v \
  -H 'Accept: application/json' \
  -H 'Content-Type: application/json' \
  -H 'X-Request-ID: demo-create-001' \
  --data-binary '{"productId":42,"quantity":2}' \
  'http://localhost:8080/api/orders'
```

In this invocation, `--data-binary` makes curl pick POST, so `-X POST` is unnecessary. `Content-Type: application/json` is declared explicitly; curl does not infer JSON merely because the string contains `{}`. Different data-sending flags can have different default media types, so inspect the actual request in verbose output.

Illustrative exchange:

```http
POST /api/orders HTTP/1.1
Host: localhost:8080
Accept: application/json
Content-Type: application/json
X-Request-ID: demo-create-001

{"productId":42,"quantity":2}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/orders/ord-107
X-Request-ID: demo-create-001

{"id":"ord-107","productId":42,"quantity":2,"status":"PENDING"}
```

Connect three pieces of evidence:

- The request went to the `/api/orders` collection with order creation data.
- `201` indicates the resource was created in this scenario.
- `Location` points to the new resource URI. The value here is a relative URI resolved against the request URI; curl does not automatically GET that URL upon seeing `201` and `Location`.

You can explicitly read the resource next:

```bash
curl -sS -i 'http://localhost:8080/api/orders/ord-107'
```

If the client times out after sending POST, you cannot conclude the server did not create the order. The request may have been processed while the response failed to reach the client. Record the timestamp, request ID, and server-side state; retry creation only per the API's idempotency contract or with controlled test data.

## 6. Reading Errors Across Information Layers

Suppose you send `quantity` equal to `0`, and the API returns:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
X-Request-ID: demo-create-002

{
  "type": "about:blank",
  "title": "Bad Request",
  "status": 400,
  "detail": "quantity phải lớn hơn 0",
  "instance": "/api/orders",
  "errors": [
    {"field": "quantity", "message": "phải lớn hơn 0"}
  ]
}
```

This is an illustrative error contract following Problem Details. The `errors` field is an application-defined extension, not something every API is guaranteed to include. The actual HTTP status is `400` on the response; a JSON field named `status` does not replace the protocol status.

Read status code, media type, error details, and request ID in sequence. Malformed JSON, validation errors, and business conflicts may be categorized differently by an API; verify against the published contract instead of guessing from a single message string.

| Observation | What to Check Next |
| --- | --- |
| `400 Bad Request` | Request target, parameters, JSON, data types, and published validation rules |
| `401 Unauthorized` | Whether credentials are missing, expired, or invalid; read `WWW-Authenticate` if present |
| `403 Forbidden` | Permission policy, access scope, or CSRF; do not assume swapping tokens alone fixes it |
| `404 Not Found` | Verify host, base path, resource ID, and environment; some APIs also return `404` to hide resources |
| `405 Method Not Allowed` | Which methods are supported on the resource; per HTTP semantics, this response must include `Allow` |
| `415 Unsupported Media Type` | Whether request `Content-Type` and payload format are accepted by the endpoint |
| `429 Too Many Requests` | Rate-limit policy, scope, and `Retry-After` if returned |
| `500`, `502`, `503`, `504` | Which component emitted the error, gateway, upstream, timestamp, and correlation ID |

In Java/Spring, these observations map to different layers: controller mappings, binding and validation, Spring Security, exception handlers, or a gateway in front of the app. Without logs and configuration, these are investigation leads, not root-cause proof. An HTML `502` page may originate from a proxy; never assume every response came from your controller.

### curl Exit Code and HTTP Status Are Two Different Signals

By default, curl can exit with code `0` after fully receiving a `404` or `500` HTTP response. That means the transfer succeeded from the tool's perspective while the server returned an HTTP error status.

Conversely, DNS, connection, or TLS errors can make curl exit non-zero without any HTTP response from the API. A transfer can also fail mid-body after headers arrive. Therefore, inspect exit code, HTTP status, and body completeness together.

If you use `--fail` to alter how curl reports HTTP errors, note that it may suppress the error body you need to inspect. During interactive debugging, keep the full response first rather than checking only command success or failure.

## 7. Redirects: One Action Can Trigger Multiple Requests

Inspect redirects before following them automatically:

```bash
curl -sS -i 'http://localhost:8080/old-products/42'
```

Hypothetical response:

```http
HTTP/1.1 302 Found
Location: /api/products/42
Content-Length: 0

```

So far you have only seen the first request and the redirect response. To trace the chain:

```bash
curl -sS -v -L 'http://localhost:8080/old-products/42'
```

Record each hop:

```text
GET /old-products/42  -> 302, Location: /api/products/42
GET /api/products/42  -> 200, Content-Type: application/json
```

Common pitfalls when reading redirects:

- Looking only at the final `200` misses redirects elsewhere, such as to a login page.
- With POST, curl may switch to GET when following `301`, `302`, or `303` depending on case and options. `307` and `308` preserve the method across redirects.
- Using `-X` to force a method across a redirect chain can produce unexpected behavior. Check the actual method sent on each hop.
- Changing host, scheme, or port can change the trust target and how tools handle credentials. Do not enable flags forwarding credentials to other hosts just to silence an error.

When comparing two clients, compare the full redirect chain and final URL, not just the starting URL.

## 8. Reading Caching and Conditional Requests from Evidence

Opening the same page twice does not necessarily send two identical queries to the API. The client may serve from cache, revalidate a stored entry, or fetch a fresh body.

### 8.1. Capturing the Validator from the First Response

```bash
curl -sS -i 'http://localhost:8080/api/products/42'
```

Suppose the response is `200` with:

```http
Cache-Control: private, max-age=60
ETag: "product-42-v7"
```

Copy the ETag verbatim from the real response, including quotes and any `W/` prefix. Never try to compute an ETag yourself from JSON fields.

### 8.2. Sending a Conditional Revalidation Request

Bash example:

```bash
curl -sS -i \
  -H 'If-None-Match: "product-42-v7"' \
  'http://localhost:8080/api/products/42'
```

If the condition indicates the representation has not changed for GET, the server may return:

```http
HTTP/1.1 304 Not Modified
ETag: "product-42-v7"
Cache-Control: private, max-age=60

```

`304` has no response body. A client holding a valid cached entry updates metadata as needed and reuses the stored body. A standalone curl command does not magically possess the previous product body just because you called that URL before; the example is manually testing the validator.

If the resource changed and the validator no longer matches, the server can return `200` with the new body and ETag. Thus:

- `200` with body: the server sent the representation in this response.
- `304`: the conditional check received a response from the server or an intermediate handler, without carrying the product body.
- Labels like "from memory cache" or "from disk cache" in browsers: served locally from cache as recorded by the tool; not the same as receiving a `304` over the network.

Standard curl does not behave like a browser HTTP cache. Two identical GET calls in curl do not replicate the caching behavior of a running web app.

## 9. Observing the Same Operation in the Network Panel

This section uses Chrome or Edge's Network panel as an example. Label names and layouts vary across versions and browsers, yet the questions to answer remain the same.

### 9.1. Capturing One Clean Interaction

1. Open Developer Tools with the appropriate shortcut, usually `F12`, and select **Network**.
2. Ensure request recording is active. Clear the existing list so entries tie clearly to the action you are about to perform.
3. Start with the **All** filter. Switch to **Fetch/XHR** only once you know which API request you need; narrow filters can hide documents, redirects, or related assets.
4. Perform one action, such as opening product detail `42`.
5. Select requests by host, path, and timing—not just a short filename.
6. If the action navigates to another page, enable **Preserve log** before reproducing so history is retained.

You can enable **Disable cache** to test a load with standard caching bypassed by DevTools. In Chrome/Edge, this normally applies while DevTools is open. When studying real caching behavior, turn it off and note the test conditions. Service workers can introduce another caching layer, so do not assume that checkbox bypasses all caches.

### 9.2. Reading Each Information Pane

| Inspection Area | Questions to Answer |
| --- | --- |
| Request list | How many requests fired? Which went first? Were there OPTIONS, redirects, or retries? |
| General | What URL, method, status, and recorded data source appear? |
| Request Headers | Which `Accept`, `Content-Type`, `Origin`, cookies, or auth headers did the client send? |
| Payload / Request | Query, form data, or JSON body? Are the actual values accurate? |
| Response Headers | What are the media type, caching, CORS, redirect, and request ID values? |
| Preview / Response | Is the readable payload JSON, HTML, text, or absent? |
| Initiator | Which script or resource triggered the request? |
| Timing | Was time spent queuing, connecting, waiting for first byte, or downloading the body? |

Displayed request headers may be preliminary—for example, when the tool says "Provisional headers." That alone does not prove all those headers reached the server. To verify what the server received, check server-side logs or traces you are permitted to view.

### 9.3. Distinguishing Application Payload from Transfer Size

A large decompressed JSON payload can have a different size from the bytes transferred over the wire. Header compression, caching, protocol version, and tool accounting all affect displayed numbers. Read column headers and tooltips before comparing "Size" between curl and a browser.

Likewise, Time to First Byte (TTFB) is not solely controller execution time. It can include network latency, queuing, gateways, and upstream processing. DNS, TCP, or TLS phases may not show up as on the first call when browsers reuse connections. HTTP/2 also multiplexes multiple streams over one connection.

### 9.4. Seeing OPTIONS Before POST Does Not Mean Duplicate Orders

A cross-origin web app calling an API via POST with `Content-Type: application/json` or auth headers can trigger a CORS preflight. Example:

```http
OPTIONS /api/orders HTTP/1.1
Host: api.example.test
Origin: https://shop.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type, authorization

```

If the preflight passes and other conditions hold, the browser then sends the actual request. One OPTIONS and one POST are two requests serving two distinct purposes—not evidence of two order creations. Conversely, multiple actual POSTs must be investigated via Initiator, timestamps, bodies, and retry logic.

If preflight is rejected, the actual request may never be sent. If the actual request is sent yet the response fails CORS checks, the server may have executed the operation while JavaScript is blocked from reading the response. Those two outcomes have very different consequences and require Network/log evidence to tell apart.

## 10. Comparing Browser Requests with curl

A useful workflow is selecting a request in Network, using **Copy as cURL** matching your shell, and replaying it in an authorized environment. The copied command may contain tokens, cookies, user data, and session headers. Inspect its contents before saving, sharing, or pasting elsewhere.

Once you have a reproduction, change one factor at a time to isolate differences. Never delete batches of headers and treat what remains as the same request.

| Attribute | What to Watch When Comparing |
| --- | --- |
| Scheme, host, port | `localhost`, proxied domains, HTTP, and HTTPS can route to different components |
| Path and query | Trailing `/`, URL encoding, parameter names, cursors, and filters |
| Method | GET, POST, or a method changed while following redirects |
| Body | JSON structure, numbers vs. strings, `null`, missing fields, and actual values |
| Data-describing headers | `Accept`, `Content-Type`, encoding, and representation choices |
| Session and identity | Tokens, cookies, CSRF, credential mode, and account permissions |
| Caching and preconditions | `If-None-Match`, existing cache entries, service workers, and DevTools settings |
| Browser policies | CORS, mixed content, or other policies affecting sending/reading responses |

Curl does not enforce CORS the way browser JavaScript does. A curl call returning `200` only proves the request got a response under those CLI conditions—not that a browser is allowed to read the response from a given origin. Conversely, adding an `Origin` header manually to curl only lets you observe the server's response to that header; it does not turn curl into a browser enforcing full CORS policies.

Cookies and tokens are not automatically shared between a browser and a curl invocation either. If one is signed in and the other is not, differing results are expected.

## 11. Using Metrics for Their Intended Purpose

To print HTTP status and total time without printing the body, run in Bash:

```bash
curl -sS -o /dev/null \
  -w 'http_code=%{http_code}\ntime_total=%{time_total}s\n' \
  'http://localhost:8080/api/products/42'
```

Illustrative output:

```text
http_code=200
time_total=0.084123s
```

`time_total` is the duration curl measured for the transfer—not database query time or business logic time alone. With `-L`, total time also includes every redirect hop. When comparing against a browser, note caching, fresh vs. reused connections, target, runner location, and redirect chains.

`http_code=000` printed by curl is not a valid HTTP status from the server. It normally means curl observed no HTTP response code. Check error messages and exit code, keeping multi-hop proxies in mind.

A single sample is insufficient to draw performance conclusions. In this lesson, timings point to where to look next; load testing, percentiles, and capacity testing require dedicated test procedures.

## 12. A Short, Repeatable Investigation Workflow

When encountering a REST integration bug, follow this sequence:

```text
Reproduce one exact action
    -> Identify the real request and involved hops
    -> Check connection, URL, method, and sent payload
    -> Read received status, headers, and body
    -> Cross-check API contract and client preconditions
    -> Record evidence, then change one variable to test a hypothesis
```

Common premature conclusions:

| Premature Conclusion | Re-Reading the Evidence |
| --- | --- |
| "Curl finished, so the API succeeded" | Check HTTP status, body, and exit code separately |
| "Got `200`, so the frontend should handle it" | Check media type, data schema, and final URL |
| "No JSON means a broken response" | Check whether the request was HEAD or status was `204`/`304` |
| "Curl works, browser fails, so backend is fine" | Compare identity, request, caching, and browser policies |
| "Nothing in Network means code didn't send it" | Check when recording started, filters, navigations, and service workers |
| "High TTFB proves the controller is slow" | Separate network, proxy, queuing, and upstream effects with extra evidence |
| "Client timed out, so retry POST immediately" | Verify whether the prior call could have executed and check the deduplication contract |

## 13. Observation Exercises

Use a test API with a clear contract. The goal is collecting evidence, not altering the server just to match illustrative responses.

### Exercise A: Reading a Resource

1. Run a GET with curl using `-v` and the appropriate `Accept`.
2. Record URL, method, status, `Content-Type`, and body structure.
3. Perform the matching action in the web app if available, then locate the request in Network.
4. Compare identity, query, and key headers between both clients.

Expected deliverable: an accurate description of the HTTP exchange and observed differences. If there is no web app, finish the curl part and note that the browser part is N/A.

### Exercise B: Observing an Intentional Error

1. In a test environment, send an ID known not to exist or a payload violating the published contract.
2. Record the actual HTTP status, media type, error body, and request ID if any.
3. Distinguish which facts are direct evidence and which are root-cause hypotheses.

Expected deliverable: clear distinction between connection failures and HTTP error responses; never capture only a UI toast message.

### Exercise C: Observing Caching or Redirects If Supported

1. If the response includes an ETag, copy it verbatim and send a GET with `If-None-Match`.
2. If an endpoint redirects, inspect the first response first, then run `-L -v` to see the chain.
3. In the browser, record the Disable cache state and how the tool labels the data source.

Expected deliverable: explain whether the body came from a fresh response, revalidated cache entry, or local cache per available evidence. If the API does not support a scenario, mark it "not applicable" rather than fabricating results.

## 14. Recording an HTTP Exchange Report for Reproducibility

A concise report should capture these fields:

```text
Environment: local / test, app version if known
Timestamp: including timezone
Client: curl or browser, version if relevant
Action: open product detail 42
Request: GET http://localhost:8080/api/products/42
Query/body: none in this GET example
Identity: test account role; do not include token
Response: HTTP status, Content-Type, relevant headers
Key body: relevant fields or error excerpt with sensitive data removed
Redirects/cache: observed hops and tool cache state
Request ID: value if provided by system
Expected: based on which API contract
Actual: what was observed
Reproduction: sanitized command or UI steps
Unverified: missing details, such as upstream logs
```

Before sharing verbose output, Copy as cURL commands, screenshots, or HAR files, scrub `Authorization`, cookies, API keys, sensitive parameters, and personal data from both requests and responses. HAR files can capture many unrelated requests beyond the one under investigation. Keep only what is needed to reproduce; never substitute real data from other users.

The core skill of this lesson is tying an application action to its actual request and response. Reading method, URI, headers, status, and body together under exact client conditions gives you solid footing to verify REST contracts and pick the next diagnostic step.