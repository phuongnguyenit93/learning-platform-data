# URLs, Path Parameters, Query Strings, Request Bodies, and Content Types

## 1. Why Understand Every Component of an HTTP Request?

In a web application, user data can enter through the **URL path**, **query string**, **request body**, **HTTP headers**, cookies, and many other sources. Understanding each component accurately is the foundation for API design, input handling, and security testing:

- With **SAST (Static Application Security Testing)**, analysts need to identify where data enters the program (source), how it is validated or transformed, and the final sensitive operation (sink). Tools like Semgrep and CodeQL can assist with this.
- With **DAST (Dynamic Application Security Testing)**, testers need to understand where actual requests send data in order to observe responses, verify scan coverage, and explain alerts from tools like OWASP ZAP.
- In **CI/CD**, the same API may be called with many paths, parameters, bodies, and content types; test configurations must reflect the application's real behavior.

Lesson goal: read a URL and an HTTP request, distinguish path parameters from query strings and request bodies, understand the roles of **Content-Type** and **Accept**, and recognize input-handling mistakes that commonly lead to SAST/DAST findings. This knowledge applies to frontend, backend, and API applications alike.

## 2. The Big Picture: A Complete URL and Request

Consider an example URL:

~~~text
https://api.example.test:8443/v1/users/u42/orders?status=paid&limit=20#summary
\____/   \______________/\___/\_________________/\___________________/\_____/
 scheme         host      port       path               query          fragment
~~~

These components have distinct meanings:

| Component | Example Value | Role |
| --- | --- | --- |
| **Scheme** | https | Indicates the protocol used for access; HTTPS carries HTTP over TLS. |
| **Host** | api.example.test | Identifies the target server/domain name; routing also depends on DNS, reverse proxies, and system configuration. |
| **Port** | 8443 | Specified connection port; if omitted, HTTPS typically uses 443 and HTTP typically uses 80. |
| **Path** | /v1/users/u42/orders | Identifies a resource or route on the server. |
| **Query** | status=paid&limit=20 | Passes key-value pairs, typically used for filtering, pagination, searching, or processing options. |
| **Fragment** | summary | Used on the client side to reference a position/state within a document; **not sent in a normal HTTP request-target**. |

When a browser sends an HTTP/1.1 request to the URL above, the request looks like:

~~~http
GET /v1/users/u42/orders?status=paid&limit=20 HTTP/1.1
Host: api.example.test:8443
Accept: application/json
~~~

Note that **#summary** does not appear in the request sent to the server. The server cannot rely on a URL fragment to verify access permissions or make business decisions. In HTTP/2 and HTTP/3, requests are represented differently from HTTP/1.1 text lines, but the distinction between **path + query** and **client-side fragment** remains the same.

Another request can simultaneously use a path parameter, query string, **and** body:

~~~http
POST /v1/users/u42/orders?dry_run=true HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Authorization: Bearer <example-token>

{
  "items": [
    {"sku": "BK-101", "quantity": 2}
  ],
  "note": "Deliver during business hours"
}
~~~

In this example:

- **u42** is a path segment that the router may interpret as a user ID.
- **dry_run=true** is in the query string and may be interpreted by the application as a simulation request without saving the order.
- **items** and **note** are data in the JSON request body.
- **Content-Type: application/json** describes the media type of the body being sent; **Accept: application/json** indicates the response format desired by the client.
- **Authorization** is a separate header used to carry authentication credentials in the example; this header does not replace checking permissions for u42.

Route names, parameter names, and the meaning of **dry_run** are all defined by the application, not built-in features of HTTP. Data arriving from all of these sources must be treated as **untrusted** until validated according to the usage context.

## 3. URLs, Paths, and Path Parameters

### 3.1. Path and Path Parameter Are Not the Same Concept

HTTP transmits a **path**. The **path parameter** concept is how a framework defines variable segments in a route:

~~~text
Declared route: /v1/users/:userId/orders/:orderId
Request path:   /v1/users/u42/orders/o798
Framework reads: userId = "u42", orderId = "o798"
~~~

In an Express (Node.js) backend, you can picture this as:

~~~javascript
app.get("/v1/users/:userId/orders/:orderId", (req, res) => {
  const userId = req.params.userId;
  const orderId = req.params.orderId;
  // Look up the order and verify the caller is authorized to access it.
});
~~~

**req.params** is how Express represents data extracted from the path; there is no standalone HTTP header named "path parameters". Similarly, other frameworks may use function arguments, annotations, or separate objects.

Paths should be used to represent **resources or hierarchical relationships** with stable meaning, such as **/users/u42/orders/o798**. However, no HTTP rule requires every ID to be in the path; API design must be consistent and clear to consumers.

### 3.2. Path Encoding and Decoding

Some characters have structural meaning in a URL. **Percent-encoding** uses **%HH** (hexadecimal byte values) to represent data inside URI components, for example:

| Data | Common Representation | Meaning |
| --- | --- | --- |
| Space | %20 | Encodes a space byte in a URL |
| Slash `/` inside data | %2F | Some proxy/router layers may decode or block this; verify actual behavior |
| Question mark `?` inside data | %3F | Prevents being parsed as the start of the query |
| Hash `#` inside data | %23 | Prevents being parsed as the start of the fragment |
| Plus `+` inside data | %2B | Prevents confusion with a space in some form-decoding conventions |

When a Unicode value is percent-encoded, it is usually converted to UTF-8 bytes before encoding. Avoid arbitrary string concatenation for complex URLs; use the language/framework's URL builder APIs, encode each **component** properly, and avoid repeated encoding/decoding.

**Security perspective:** paths such as **/files/../../private** or percent-encoded variants can be related to **path traversal** when the backend uses user data to construct file paths. Checks must be enforced at the target application layer: canonicalize the path, restrict it to an allowed directory, and verify permissions. Discrepancies between how a reverse proxy and backend decode or normalize paths can create routing/authorization bypasses. That is why DAST scanning must be based on the actual deployment configuration.

## 4. Query Strings and Query Parameters

The query starts after **?** in a URL and ends before the **#** fragment, if one exists:

~~~text
/v1/products?q=security%20book&page=2&sort=price&tag=devops&tag=appsec
             |_______________query string___________________________|
~~~

Applications typically parse the query into parameters:

| Name | Value | Application-Defined Meaning |
| --- | --- | --- |
| q | security book | Search term |
| page | 2 | Page number |
| sort | price | Sort criterion |
| tag | devops, appsec | Two values with the same name, if the backend supports multi-valued keys |

A query string is a **string**, not automatically typed as a number, boolean, or array. The backend must clearly define how to interpret **page=2**, **page=abc**, **page=0**, **page=-1**, and maximum limits. Different frameworks handle duplicate keys differently: taking the first value, the last value, or returning an array. A case like **?role=user&role=admin** illustrates **HTTP parameter pollution** risk when a proxy, filter, and backend interpret it differently.

**Plus `+` and space:** in **application/x-www-form-urlencoded** data, **+** means space and **%2B** represents a literal plus sign. In general URI syntax, a plus sign is not automatically a space; exact behavior depends on the query parser. Therefore, verify the decoded result rather than relying on one universal assumption across all applications.

Distinguish these states:

~~~text
/search                  # parameter q is absent
/search?q=               # q is present, empty value
/search?q                # q is present, no '=' character
/search?q=one&q=two      # q appears twice
/search?q=%252e%252e     # string differs after one vs. two decodings
~~~

These states are **not necessarily equivalent**. The API design must specify which are accepted, what defaults apply, and what errors are returned.

**Do not put passwords, access tokens, account recovery codes, or sensitive data in query strings.** URLs can appear in browser history, server/proxy logs, analytics systems, and sometimes redirect/referrer info depending on policy. HTTPS protects traffic in transit against third parties on the network, but does not eliminate risks from URL storage and logs in connected systems.

## 5. Request Body: Data in the Payload of the Request

The body is the payload section following the HTTP request headers. The body **is not** the query string and is not part of the URL. A body can be JSON, form data, binary files, plain text, or another format.

In APIs, **POST**, **PUT**, and **PATCH** are commonly used with a body. Exact semantics depend on the method:

| Method | Broad HTTP Meaning | Notes on Body |
| --- | --- | --- |
| **GET** | Retrieve a representation of a resource; defined as a safe method | Do not design APIs that require a GET body to determine behavior; a GET body has no universally defined semantics and may be rejected by intermediaries. |
| **POST** | Request the server to process data according to the target resource's rules | Commonly uses JSON, form, or multipart. |
| **PUT** | Create/replace the state representation of a resource per PUT semantics | Usually sends a full resource representation per the API contract. |
| **PATCH** | Apply a set of changes to a resource | Change format is decided by the API, such as JSON Patch or JSON Merge Patch. |
| **DELETE** | Request removal of the association between the target URI and resource | A DELETE body has no universal semantics; do not rely on a body unless the contract and infrastructure explicitly support it. |

The **safe** property does not mean "no logs or side effects anywhere", rather that the client does not request a state change per method semantics. **Idempotent** means executing the same request multiple times has the same intended effect on server state as executing it once; GET, PUT, and DELETE are defined as idempotent, while POST is generally not guaranteed to be.

### 5.1. JSON Body

~~~http
POST /v1/products HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{
  "name": "Web Security Book",
  "price": 150000,
  "tags": ["web", "security"],
  "active": true,
  "discount": null
}
~~~

JSON has types **string, number, boolean, null, array, object**. The backend must check types, value constraints, size limits, and permission to update each field. For instance, **price** must be a valid non-negative number; **active** must be controlled by business permissions if a user can modify product status.

A common flaw is **mass assignment**: the backend accepts every field in JSON and writes it directly to a model, inadvertently letting the client set **isAdmin**, **role**, or **ownerId**. The fix is a **field allowlist** per operation, schema validation, and authorization independent of body contents.

### 5.2. URL-Encoded Form Body

~~~http
POST /login HTTP/1.1
Host: app.example.test
Content-Type: application/x-www-form-urlencoded

username=alice&remember=true&redirect=%2Fdashboard
~~~

In this example, the body uses syntax similar to a query string, but **sits after the headers**, not in the URL. `&`, `=`, `+`, and percent-encoding are interpreted according to form rules. An application can receive both query and form body at the same time; do not silently merge sources with the same parameter name without defining precedence.

### 5.3. multipart/form-data Body for File Uploads

~~~http
POST /v1/avatar HTTP/1.1
Host: app.example.test
Content-Type: multipart/form-data; boundary=----DemoBoundary

------DemoBoundary
Content-Disposition: form-data; name="description"

Profile picture
------DemoBoundary
Content-Disposition: form-data; name="avatar"; filename="photo.png"
Content-Type: image/png

<bytes-of-example-file>
------DemoBoundary--
~~~

The **boundary** separates multipart sections and must match the delimiters in the body. The example above illustrates structure for reading; for real files, use an HTTP client to construct proper multipart bytes and headers rather than building strings manually.

Both **filename** and per-part **Content-Type** are supplied by the client and are therefore **untrusted**. File upload checks must examine size, filename, extension, actual file format, storage location, access permissions, and whether the file can be executed.

## 6. Content-Type, Accept, and Easily Confused Headers

### 6.1. Content-Type Describes the Data Being Sent

**Content-Type** is a header describing the media type of the content in an HTTP message. In a **request**, it helps the server choose a parser and validate data. In a **response**, it tells the client how to interpret the content returned by the server.

| Media Type | Typical Use Case | What to Remember |
| --- | --- | --- |
| **application/json** | API sending/receiving JSON | The body must still be parsed and validated; the header does not guarantee the content is valid JSON. |
| **application/x-www-form-urlencoded** | Name-value forms | Uses form encoding rules; `+` typically represents a space. |
| **multipart/form-data** | Multi-part forms, commonly with uploads | Requires a proper boundary when exchanging parts. |
| **text/plain; charset=utf-8** | Plain text | Charset is a parameter describing character encoding; data still needs bounds checking. |
| **text/html; charset=utf-8** | HTML documents | When returning HTML, pay attention to contextual escaping to prevent XSS. |
| **application/octet-stream** | Generic binary data | Not sufficient to confirm a file actually has a safe format. |
| **application/xml** | XML payloads in APIs supporting XML | If XML is allowed, configure the parser safely, especially against external entities. |
| **application/json-patch+json** | JSON Patch documents in PATCH | Media type describes patch semantics, unlike arbitrary JSON. |

Media types can carry parameters after **;**, such as **charset=utf-8** or **boundary=...**. Do not use filenames instead of checking **Content-Type**, and do not blindly trust client-sent headers.

### 6.2. Accept Requests the Desired Response Format

~~~http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
~~~

**Accept** indicates which response formats the client accepts, optionally with preferences. Response **Content-Type** indicates the actual format returned:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"name":"Web Security Book"}
~~~

These two headers operate in **opposite directions**:

| Header | Information Direction | Question Answered |
| --- | --- | --- |
| **Request Content-Type** | Client -> Server | "What format am I sending the body in?" |
| **Request Accept** | Client -> Server | "What formats do I want to receive in the response?" |
| **Response Content-Type** | Server -> Client | "What format is the returned body actually in?" |

A server may return **415 Unsupported Media Type** when it does not support the body format sent by the client; it may return **406 Not Acceptable** when it cannot produce a representation matching **Accept**. Specific status codes depend on the API contract and error-handling strategy. **400 Bad Request** or **422 Unprocessable Content** may be used for different data error categories; clarify their meaning in the API rather than assuming all parse or validation errors are identical.

**Content-Encoding** (e.g., gzip) describes compression/encoding for transport and **differs** from the media type in Content-Type. **Transfer-Encoding** relates to message framing in HTTP versions that support it; it is also not a classification of JSON or multipart.

### 6.3. Wrong Content-Type and Differences Across Layers

Two requests with the same character data but different Content-Type values can be handled completely differently by parsers:

~~~http
POST /v1/items HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"count":2}
~~~

~~~http
POST /v1/items HTTP/1.1
Host: api.example.test
Content-Type: text/plain

{"count":2}
~~~

An API that only accepts JSON should reject the second request per policy, rather than guessing the content and bypassing the contract. Misconfiguration can cause a gateway, WAF, and backend to choose different parsers. In DAST, testers observe **actual requests/responses**, status codes, headers, and how the system rejects malformed formats; in SAST, analysts inspect middleware/parsers and post-parse processing paths.

## 7. Same Field Name in Multiple Places: Distinguish the Source

Consider a request containing **id** in multiple places:

~~~http
PATCH /v1/users/u42?id=u43 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"id":"u44","displayName":"Alice"}
~~~

For an Express route **/v1/users/:id**:

~~~javascript
app.use(express.json());

app.patch("/v1/users/:id", (req, res) => {
  const pathId = req.params.id;   // "u42"
  const queryId = req.query.id;   // "u43"
  const bodyId = req.body.id;     // "u44"
  // Only use the source specified by the API contract; check permissions on the target resource.
});
~~~

These values are **not automatically identical**, nor is there any universal HTTP rule dictating which value a system prioritizes. The choice must be defined in the API design. In this example, the server may decide the resource ID to update comes solely from the **path**, reject or strip unexpected **id** fields in the body, and verify the caller's access rights to **u42**.

If application code mixes **req.params**, **req.query**, and **req.body**, a user may find ways to influence resource selection, authentication logic, or authorization. In SAST reports, state the exact source (path/query/body/header) rather than vaguely writing "user input".

## 8. Direct Connection to SAST, DAST, and Web Security Testing

### 8.1. Identifying Sources, Sinks, and Handling Rules

| HTTP Source | Common Backend Source | Sink / Risk if Mishandled | Typical Control |
| --- | --- | --- | --- |
| Path parameter | Route params | Path traversal, unauthorized object access (IDOR/BOLA), SQL injection | Validate identifier, check object permissions, use parameterized query APIs |
| Query string | Query parser | SQL injection, XSS, SSRF, open redirect, parameter pollution | Validate type/bounds/allowlist, context-aware encoding, control destination URLs |
| JSON body | JSON parser / model binding | Mass assignment, injection, business logic flaws | Schema validation, field allowlist, authorization and business constraints |
| Form body | Form parser | Injection, duplicate keys, value overwriting | Define parser and duplicate-key handling rules, validate against schema |
| Multipart body | Upload parser | Dangerous file write, path traversal via filename, resource exhaustion | Check actual content type, size, filename, and storage location |
| Header/Cookie | Request headers, cookie parser | Trusting client-set headers, session/auth flaws | Validate trusted header origin, authenticate and control sessions |

**SQL injection example:** if the backend concatenates **req.query.name** into a SQL string, SAST can detect a path from source to sink. Fix it with a parameterized query:

~~~javascript
// Example using a PostgreSQL driver.
const name = req.query.name;
const result = await pool.query(
  "SELECT id, name FROM products WHERE name = $1",
  [name]
);
~~~

Parameterization prevents user data from becoming SQL syntax. You still need to validate the type/length of **name**, query limits, and resource access permissions. For an **ID in the path**, even when the SQL query is parameterized, the server must still check whether the caller is permitted to view/edit the target resource; parameterization does not fix authorization flaws.

### 8.2. DAST Needs to See Real Requests

When using **OWASP ZAP** against an authorized lab/staging application, determine:

1. Did the scanner reach the right **paths** and endpoints? Are any routes only accessible after login?
2. Did the scanner send all required **query parameters** as well as empty and invalid cases?
3. Does the endpoint expect a **JSON, form, or multipart** body? Did the tool send the right Content-Type and body?
4. Do the test token/session have appropriate permissions? Without authentication, results may cover only the login screen.
5. Is there evidence in **requests/responses** for a finding, or is it merely a hypothesis needing further verification?

A DAST scan returning few alerts when all POST requests were sent without bodies or with the wrong Content-Type **does not prove the application is secure**. It only shows the scan did not interact properly with the branches that needed testing. Conversely, an alert triggered when sending a malformed request might reflect intended behavior (such as **415**); verify the context before concluding a vulnerability exists.

### 8.3. Things Easily Missed During Result Verification

- **Authorization on path IDs:** swap IDs in a lab environment using two authorized accounts and verify the server returns data only to the right owner.
- **Duplicate query keys:** test behavior with two values having the same name and ensure proxy/backend interpret them consistently.
- **Decoding differences:** check how the router and application handle percent-encoded characters, `/` characters, and multiple decodings.
- **JSON data types:** test contract-valid values alongside wrong types, **null**, arrays instead of strings, or fields outside the allowlist.
- **Content-Type mismatch:** verify whether requests with the wrong body format are explicitly rejected.
- **Uploads:** verify size limits, filenames, actual content types, and storage locations in an isolated environment.
- **Logs and evidence:** redact tokens, cookies, personal info, and sensitive content before saving results or including them in CI/CD reports.

Only test these scenarios against applications and accounts you are authorized to test; automated tests or active scans must respect scope, rate limits, and test data constraints.

## 9. Hands-On: Reading Requests and Correlating with the Backend

### 9.1. Practice with DevTools or a Proxy

Open a test application under your control. In the browser's **Network** tab or ZAP's HTTP History, pick an API request and record:

1. The full method and URL, then break out **scheme**, **host**, **port**, **path**, and **query**.
2. Parsed parameters, repeatable fields, optional fields, and default values.
3. Request headers, especially **Content-Type**, **Accept**, and the authentication mechanism.
4. Request body: is the content valid for the declared data type?
5. Response status, **Response Content-Type**, and returned body.
6. The data flow in the backend and where validation, authorization, encoding, or parameterization is needed.

To practice cross-checking, mark three distinct sources in this example:

~~~http
POST /v1/users/u42/orders?coupon=SALE10 HTTP/1.1
Host: localhost:3000
Content-Type: application/json
Accept: application/json

{"items":[{"sku":"BK-101","quantity":2}],"coupon":"SALE20"}
~~~

Here user ID **u42** is in the path; coupon in the query is **SALE10**, while coupon in the body is **SALE20**. The API contract must specify where coupon comes from, or reject extra/conflicting fields. Do not assume the framework will automatically pick the "right" source for security purposes.

### 9.2. Practice Sending HTTP Requests

Once a demo application is running at **http://localhost:3000**, you can use cURL in a shell compatible with the syntax below:

~~~bash
# GET with query URL-encoded according to form rules.
curl -i --get \
  --data-urlencode "q=web security" \
  --data-urlencode "page=2" \
  "http://localhost:3000/v1/products"

# POST with JSON body and desired response format.
curl -i "http://localhost:3000/v1/products" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json" \
  --data '{"name":"Demo","price":150000}'

# POST with the same body but intentionally using a different media type to observe the API contract.
curl -i "http://localhost:3000/v1/products" \
  -H "Content-Type: text/plain" \
  --data '{"name":"Demo","price":150000}'
~~~

These commands are examples for a **self-built lab app** and may return 404/405 if the demo does not define the corresponding endpoints; match them to actual routes. In PowerShell, quoting syntax differs from POSIX shells and **curl** may be an alias in older environments; use **curl.exe** and adjust quoting if needed.

Compare the three results: URL/request-target, headers, parsing behavior, and returned status. A well-designed API generally returns clear error messages for missing/invalid data and does not write data violating the contract. Do not infer whether a vulnerability exists or not from a single response code.

### 9.3. Sample Result Logging Table

| Test | Input | Expected per API Contract | Observation and Evidence |
| --- | --- | --- | --- |
| Valid query | page=2 | Page 2 | URL, response, status code |
| Wrong query type | page=abc | Reject or handle with defined error | Error message, test logs if available |
| Duplicate query key | role=user&role=admin | Consistent handling rule | Value received by backend, authorization decision |
| Valid JSON | price=150000 | Parser accepts number and checks constraints | Status, data written in lab |
| Wrong JSON type | price="abc" | Validation error returned | Redacted request/response |
| Wrong Content-Type | text/plain with JSON text | Reject if API only supports JSON | Status 415 or documented error policy |
| Unauthorized path ID | /users/u99 | Access denied if caller lacks permission | Result using authorized test account |

## 10. Self-Check Exercises

**Exercise 1.** Given the URL:

~~~text
https://shop.example.test:9443/api/items/123?color=blue&color=red#reviews
~~~

Answer: what is the port value? What is the path? How many **color** parameters are there? Does the server receive **reviews** in the HTTP request-target?

**Exercise 2.** A **POST /register** endpoint expects a JSON body, but the client sends **application/x-www-form-urlencoded**. Does a body that looks like JSON force the server to parse it as JSON? Which HTTP status is commonly used to reflect an unsupported media type?

**Exercise 3.** An API uses the route **/users/:id**, and the backend also accepts an **id** field in the JSON body. State the risk if the code picks the ID from the body to determine which object to modify, and how to prevent the flaw.

**Exercise 4.** A ZAP scan finds no flaws in a post-login API, but the scanner had no test user and all authenticated endpoints returned 401. Why can you not conclude the API was thoroughly tested?

**Suggested Answers:**

1. Port **9443**; path **/api/items/123**; two color values; fragment **reviews** is not sent in the standard HTTP request-target.
2. No. The server may reject an unsupported content type with **415 Unsupported Media Type** per the API contract.
3. It could update the wrong resource or bypass authorization checks on the path ID. Select the ID source per the contract, disallow unauthorized ID fields in the body, and verify permissions on the target resource.
4. The scanner never traversed authenticated flows; there is no evidence of coverage for privileged functionality. Configure authentication and authorized test scenarios before evaluating.

## 11. Takeaways for Continuing SAST/DAST Studies

- **URLs** describe location and parameters in **path/query**; **fragments** serve the client and are not included in the standard outgoing request-target.
- **Path parameters** are extracted by the framework from the path; **query parameters** are parsed from the string after **?**; the **request body** is a separate HTTP message payload.
- **Content-Type** declares the media type of the body being sent/received; **Accept** describes the response media types the client accepts.
- All input sources require syntax, type, bounds, and contextual access-control validation. Use safe APIs at sinks, such as parameterized SQL queries or contextual HTML escaping.
- **SAST** helps locate data paths from source to sink in code; **DAST** helps test how the running application handles real requests. Both depend on scope, configuration, and result verification.
- When designing checks in **CI/CD**, send requests with the exact path, query, body format, Content-Type, and authentication state of the API; record what was and was not tested.
