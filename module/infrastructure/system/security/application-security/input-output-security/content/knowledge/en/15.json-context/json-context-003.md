# Do Not Return JSON as text/html

## Objectives

JSON is a data format, whereas HTML is a document format that can contain markup and content interpreted by browsers. If an endpoint returns JSON but declares Content-Type as text/html, browsers and intermediaries can process the response as an HTML document rather than JSON data. This can lead to XSS, corrupted rendering, incorrect caching behavior, integration failures, and difficulty controlling how data is consumed.

Every response must declare the exact content type it actually contains. For JSON APIs, use Content-Type application/json, with an appropriate charset if needed, and enable X-Content-Type-Options: nosniff to reduce the risk of browsers guessing the MIME type. Clients must also parse the response under the JSON contract instead of inserting the response into HTML as markup.

This lesson falls within the scope of protecting untrusted data entering and leaving an application. It explains the difference between request and response media types, how to configure headers, how to handle errors and caching, how to avoid placing JSON into HTML in the wrong context, and tests to confirm browsers and API clients receive the right format.

After this lesson, learners will be able to:

1. Explain why JSON responses must not be declared or served as text/html.
2. Distinguish Content-Type, Accept, and MIME sniffing.
3. Configure Content-Type application/json and X-Content-Type-Options: nosniff for APIs.
4. Use standard JSON serializers and parsers rather than manually concatenating or rendering JSON as HTML.
5. Ensure error responses, empty responses, downloads, and API versions maintain consistent media types.
6. Control caching, CORS, authentication, and access control without confusing them with MIME types.
7. Test headers, bodies, browser behavior, and paths through proxies or CDNs.

## 1. JSON and HTML Serve Different Purposes

### 1.1. JSON Is Data, HTML Is a Document

JSON represents values such as objects, arrays, strings, numbers, booleans, and null. JSON does not define a UI and does not instruct browsers to build a DOM. A typical JSON response might contain profile information:

    {
      "id": "u-1042",
      "displayName": "Lan",
      "active": true
    }

HTML is a structured document consisting of elements, attributes, and text nodes. Browsers parse HTML to build a DOM, load resources, and apply element behaviors. If the same JSON response is sent with Content-Type text/html, the browser may process the content under HTML parsing rules instead of treating it as API data.

This distinction matters when JSON contains user-controlled strings. A comment field might contain markup-like characters. When the response is properly parsed as JSON, those characters remain a string value. When the response is processed as HTML, the browser can create elements or interpret markup according to the actual content.

### 1.2. Content-Type Describes the Response Content Type

The Content-Type header specifies the media type and, when applicable, the charset of the response content. For JSON APIs, the standard type is:

    Content-Type: application/json

A UTF-8 charset may be specified per system convention, though JSON exchanged on the web should use UTF-8. Do not declare application/json and then send an HTML error page or other content in the same response; headers and body must agree.

Do not return JSON under the following types:

- text/html: causes the response to be treated as an HTML document.
- text/plain: may display text but fails to express a JSON contract; clients may mishandle it or rely on sniffing.
- application/octet-stream: appropriate for binary content without a dedicated media type, not as a default for JSON APIs.
- A custom media type not agreed upon by client and server: can cause parsing, caching, or integration errors.

If an API returns JSON, declare application/json consistently across every response path, including successes, validation errors, authorization errors, and system errors.

### 1.3. Content-Type Is Not Accept

These headers serve different roles:

| Header | Direction | Meaning |
|---|---|---|
| Content-Type | Request or response | The actual data type contained in the message body |
| Accept | Request from client | The media types the client can accept |
| X-Content-Type-Options | Response | Directs the browser not to guess the content type in supported cases |

For example, a client sends Accept: application/json to request JSON. The server must choose an appropriate response and declare the matching Content-Type. Accept does not turn a body into JSON on its own, nor does it protect the response if the server still sends text/html.

For requests with a JSON body, the client sends Content-Type: application/json to describe the request body. The server parses according to that media type, validates the schema, and returns a response with a separate Content-Type suited to the response body.

## 2. Why Does JSON Under text/html Create Risk?

### 2.1. Browsers May Parse the Body as HTML

When a response is declared text/html, browsers process the body according to the HTML parsing model. If the body contains strings capable of forming elements, attributes, or HTML structures, the content may be interpreted as a DOM.

This is especially noteworthy when:

- JSON contains fields holding user-submitted content.
- The API returns previously stored data from a database.
- The endpoint is opened directly in a browser or navigated to.
- Another page embeds the response via a mechanism that causes the browser to treat it as an HTML document.
- A proxy, gateway, or framework alters Content-Type without altering the body correspondingly.

Do not assume that because a body "looks like JSON", browsers will always treat it as JSON. MIME type, navigation method, consumption mode, and browser rules all play a role.

### 2.2. Risk of XSS and Misinterpretation of Data

If JSON data contains markup or content with special meaning to an HTML parser, a response served as text/html can create XSS under certain conditions. The impact depends on the body, browser, origin, how the endpoint is accessed, and the page's security policies.

Some cases may merely cause display corruption or parse errors. Other cases can create an unintended DOM or cause the content to be processed as an HTML document. Do not rely on the current payload "only containing a JSON object" to justify an incorrect Content-Type; schemas and data can change over time.

An accurate Content-Type gives browsers and clients a basis to process the response in JSON format. X-Content-Type-Options: nosniff adds a defense layer to prevent certain MIME sniffing behaviors. Neither header replaces output encoding when the data is later displayed in HTML.

### 2.3. Integration and Operational Risks

An incorrect media type also causes consequences beyond XSS:

- Clients invoking a JSON parser may reject the response or fall into an error-handling branch.
- Some HTTP libraries, browser APIs, or gateways behave differently based on Content-Type.
- CDNs or proxies may cache and distribute content using inaccurate metadata.
- Monitoring tools may misclassify responses and overlook errors.
- API consumers may render data unexpectedly or log responses as plain text.
- HTML error responses from a reverse proxy may be mistaken by clients for JSON responses, losing structured error details.

A reliable API contract requires consistent body, status code, and headers. If the server cannot return JSON in some scenario, it must clearly declare the actual content type and ensure clients have a corresponding handling branch.

## 3. Configuring JSON Responses Safely

### 3.1. Setting the Correct Media Type on the Server

Use a response helper or framework API designed to serialize JSON. Conceptual example:

    const payload = {
      id: user.id,
      displayName: user.displayName
    };

    return response
      .status(200)
      .type("application/json")
      .json(payload);

The exact API name depends on the framework. What matters is that the response helper must:

- Serialize the object using a standard JSON serializer.
- Set Content-Type to application/json.
- Not render the object through an HTML template engine.
- Keep the status code and headers aligned with the response body.
- Not allow downstream middleware to overwrite Content-Type to text/html.

If the framework provides a json() helper that sets the media type automatically, use that helper instead of ambiguous render() or send() calls. Verify documentation and actual behavior for your framework version.

### 3.2. Adding X-Content-Type-Options: nosniff

For JSON API responses, configure:

    X-Content-Type-Options: nosniff

This header instructs browsers not to guess the MIME type in supported situations, respecting the declared Content-Type instead. It helps reduce the risk of a response with an imprecise media type being processed as another content type.

nosniff does not fix an incorrect Content-Type. If a JSON response is declared text/html, nosniff does not convert it into application/json. Fix the media type first, then use nosniff as an additional layer of defense.

Verify that the header is present on the final response after middleware, reverse proxies, CDNs, and gateways. If the application sets the header correctly but a proxy overwrites it, the client still receives wrong metadata.

### 3.3. Charset and Encoding

JSON exchanged between systems should be encoded in UTF-8. The server must serialize Unicode strings properly and the response body must contain UTF-8 bytes. Avoid constructing JSON by encoding individual fields in other charsets and arbitrarily concatenating bytes.

If the framework sets Content-Type to application/json; charset=utf-8, keep it consistent. Do not declare a charset that differs from the actual encoding. Clients should parse JSON with a standard library and avoid manually decoding bytes using a guessed charset.

### 3.4. Do Not Use an HTML Renderer for JSON Endpoints

A common architectural mistake is sharing a handler or template across multiple response types:

    // Do not render API data like an HTML page:
    return render("profile", userObject);

    // Use a JSON serializer for APIs:
    return jsonResponse(userObject);

Cleanly separate HTML endpoints and JSON endpoints. If a single route supports multiple representations via content negotiation, determine the media type from Accept per policy, serialize in the proper format, and return Vary: Accept when response caching depends on that header.

Do not return the exact same body under arbitrary Content-Types. Each representation must be generated in the proper format with matching headers.

## 4. Ensuring Every Response Path Is Consistent

### 4.1. Success and Error Responses

Not only success endpoints need application/json. The following responses also require a clear contract:

- Validation errors, such as wrong field types or missing fields.
- Authentication and authorization errors.
- Non-existent resources.
- Rate limits or exceeded request limits.
- Business logic errors.
- Unexpected application errors.

Example JSON error structure:

    {
      "error": {
        "code": "VALIDATION_FAILED",
        "message": "Invalid request data",
        "requestId": "req-8f2c"
      }
    }

Do not return stack traces, SQL queries, server paths, tokens, secrets, or configuration details in the error body. Error content can be format-safe yet still leak data if it exposes internal details.

### 4.2. Errors from Proxies, Gateways, or Web Servers

An API may return JSON at the application layer while a request is blocked at a proxy or gateway. Intermediaries may return an HTML error page, such as when a request is too large, times out, or hits a nonexistent route.

Clients calling the API must check:

1. HTTP status code.
2. Response Content-Type.
3. Whether the body parses in the expected format.
4. Whether a Request ID or error code is available for investigation.

Do not assume every response from an API host is JSON. Clients must handle cases where a gateway returns HTML or plain text safely, without inserting that body into the DOM via innerHTML and without exposing sensitive content in error messages.

On the server side, configure proxy and gateway error handlers to return JSON for API routes if the product requires an end-to-end JSON contract. If that cannot be guaranteed, API documentation must clearly note cases where responses may carry a different media type.

### 4.3. Empty Responses and Special Status Codes

Some statuses have no response body, such as 204 No Content. Do not send a JSON string or an HTML page if the contract and status mandate an empty body. For HEAD, the server returns the headers corresponding to the GET representation without sending a body.

For redirects, the response may not be JSON; clients should handle it per redirect policy. Do not attach application/json to an HTML page or redirect document merely so every response shares the same header. Headers must describe the actual body.

### 4.4. JSON Downloads

If an endpoint provides a JSON file for download, the media type must still reflect JSON content, typically application/json. Content-Disposition: attachment with a safely constructed or validated filename can be used so browsers download the file instead of displaying it inline.

Filenames must not be arbitrarily concatenated into headers. Use a proper API to build Content-Disposition or encode the filename per applicable standards, restrict characters, and avoid CR/LF. If the response is an export containing sensitive data, apply proper authorization, cache controls, and retention policies.

## 5. Serializing JSON Properly

### 5.1. Do Not Manually Concatenate JSON Strings

Do not construct JSON via string concatenation or manual character replacement:

    // Do not manually assemble JSON:
    const body = '{"name":"' + userName + '"}';

This easily produces malformed JSON or lets data alter the structure. Use the language's or framework's JSON serializer:

    const body = JSON.stringify({
      name: userName
    });

The serializer is responsible for escaping strings according to the JSON grammar. However, JSON serialization only produces valid JSON; it is not HTML encoding and does not protect when a JSON string is inserted into an HTML document.

### 5.2. A JSON Response Is Not an HTML Template

If a client receives JSON, parse it as JSON:

    const response = await fetch("/api/profile", {
      headers: { "Accept": "application/json" }
    });

    if (!response.ok) {
      handleApiError(response.status);
    }

    const contentType = response.headers.get("content-type") || "";

    if (!contentType.toLowerCase().startsWith("application/json")) {
      throw new Error("Unexpected response media type");
    }

    const profile = await response.json();
    nameElement.textContent = profile.displayName;

In this example, the client verifies the media type, parses JSON using response.json(), and inserts a text field into the DOM via textContent. Do not insert the entire JSON string into innerHTML.

If the API uses a vendor media type such as application/vnd.example.profile+json, the client can accept that type per contract. Do not use overly broad string checks such as looking for the word json anywhere in the header; parse the media type or check against an allowlist of supported types.

### 5.3. JSON Parsing Does Not Replace Validation

A JSON parser validates JSON syntax, not schemas or business rules. After parsing, the client or server must verify types, required fields, limits, and access permissions per the contract.

For instance, a response may include a role or accountStatus field that the client should not rely on to make permission decisions. Authorization must be enforced on the server. A JSON response with the right media type does not mean the content is trusted or that the recipient is allowed to view every field.

## 6. Do Not Embed JSON into HTML in the Wrong Context

### 6.1. Valid JSON Is Not Automatically Safe Inside a script Tag

Some applications serialize an object to JSON and embed it directly into an HTML document:

    <script>
      const initialState = [JSON_DATA];
    </script>

This involves two nested contexts: JSON grammar and HTML script/raw-text parsing. A JSON serializer produces valid JSON, yet a JSON string can contain characters that affect how the HTML parser recognizes the contents of a script tag. Therefore, never assume that running JSON.stringify on an object and concatenating it into HTML is always safe.

Prefer loading data from a separate application/json endpoint and parsing it with response.json(). If initial state must be passed inside HTML, use a framework-verified serialization/embedding mechanism that specifically handles the HTML script context; do not manually concatenate JSON into templates.

### 6.2. Do Not Arbitrarily Use JSON Endpoints as Scripts or JSONP

Avoid legacy JSONP mechanisms, where the server wraps data in a JavaScript function call and the client loads the endpoint via a script tag. JSONP causes data to be executed as script and carries different access-control risks than JSON APIs.

Use fetch or XMLHttpRequest with JSON responses and CORS configured as needed. Do not set Content-Type application/javascript on JSON data just so a script tag can load it. If an endpoint is a JSON API, the body must be JSON and the media type must be application/json.

### 6.3. Output Encoding Is Still Needed at the Display Sink

After the client parses JSON, fields within the object can still be untrusted data. When displaying them in HTML, use textContent or template auto-escaping. When placing them into attributes, URLs, CSS, or JavaScript, apply controls appropriate for the target context.

Content-Type application/json only governs how the response is consumed. It does not mark every field inside the JSON as safe HTML, a safe URL, or safe JavaScript.

## 7. MIME Sniffing and X-Content-Type-Options

### 7.1. What Is MIME Sniffing?

Some user agents may guess the content type based on the body or context when headers are missing or ambiguous. This behavior can cause a response to be processed differently from the server's intent. MIME sniffing historically helped maintain compatibility with older web content, but it can introduce risks when untrusted data is served under an inaccurate type.

To reduce risk:

- Set an accurate Content-Type for every response that has a body.
- Enable X-Content-Type-Options: nosniff.
- Do not serve user data as text/html or an executable type unless that is the explicit purpose.
- Use an appropriate Content-Disposition for downloadable files.
- Set Content-Type consistently across the application, reverse proxies, gateways, and CDNs.
- Test browser behavior using responses with test payloads.

### 7.2. nosniff Does Not Replace Other Controls

nosniff is not a sanitizer, does not validate JSON, does not authenticate users, and does not guarantee every browser behaves identically in all scenarios. It also does not fix an invalid body or incorrect header.

Controls that remain necessary:

- Standard JSON serializer.
- Content-Type application/json.
- Schema validation and request/response limits.
- Authentication and authorization.
- Properly scoped CORS.
- Output encoding when data is displayed in other contexts.
- Cache policies and data leakage controls.
- Safe logging without recording tokens or sensitive data.

## 8. CORS, CSRF, and Access Control Are Separate Layers

JSON APIs are frequently accessed from browsers, so MIME types must be distinguished from cross-origin policies and permissions.

### 8.1. CORS

CORS determines whether a browser allows JavaScript on one origin to read a response from another origin. CORS does not change the media type and does not turn a text/html response into JSON.

Only allow trusted origins as needed. Avoid arbitrarily reflecting the Origin value into Access-Control-Allow-Origin. If responses vary by Origin, configure Vary: Origin so caches do not accidentally share representations across origins.

If an API uses credentials, do not combine Access-Control-Allow-Credentials: true with a wildcard origin. CORS configuration should rely on an explicit origin allowlist and handle preflight checks when required.

### 8.2. CSRF and JSON Requests

Do not assume JSON requests are automatically immune to CSRF. Browsers can send certain forms of cross-origin requests, and applications may expose endpoints accepting data across multiple content types. CSRF protection must rely on the authentication mechanism, appropriate SameSite cookies, CSRF tokens, or origin checks by design.

On the server, accept only request Content-Types supported by the endpoint. If an endpoint requires application/json, reject form-urlencoded or text/plain when they are outside the contract. However, checking Content-Type does not replace CSRF tokens or authorization.

### 8.3. Authorization and Returned Data

An application/json response can still leak data if it returns too many fields or skips permission checks. Serialize only fields the caller is authorized to see. Do not rely on the client to hide sensitive fields. Do not include tokens, password hashes, secrets, internal details, or unnecessary personal data in JSON responses.

## 9. Caching, Proxies, and Content Negotiation

### 9.1. Caches Must Preserve Accurate Metadata and Representations

CDNs, reverse proxies, and browser caches can store responses along with headers. If the same URL returns HTML or JSON depending on Accept, proper content negotiation is required along with Vary: Accept. Otherwise, caches may serve the body or Content-Type of one representation to a client expecting another.

If a response contains personal or permission-dependent data, use an appropriate Cache-Control directive, such as private or no-store depending on the case. Do not cache sensitive responses in shared caches without an explicit design for cache keys and user isolation.

### 9.2. Do Not Let Proxies Silently Alter Content-Type

Audit intermediary layers:

- Does the reverse proxy add a default_type or MIME mapping?
- Does the API gateway turn JSON responses into text/html when handling errors?
- Does the CDN apply a content-type override or transform the response?
- Does compression or body transformation cause metadata to mismatch?
- Does middleware set Content-Type before the final representation is known?

Headers must be verified on the final response actually received by the client, not only in controller unit tests.

### 9.3. Accept and Vary

If an endpoint always returns JSON, the contract may specify that responses are application/json regardless of Accept, or return 406 Not Acceptable when the client does not accept JSON. If an endpoint supports multiple representations, select based on Accept and emit Vary: Accept.

Do not use Accept to decide whether authentication or authorization can be bypassed. Content negotiation selects a representation; it is not an access control mechanism.

## 10. Safe Logging and Error Handling

Improperly logging JSON responses or request bodies can expose sensitive information. Do not log full bodies by default. Select diagnostic fields, and mask tokens, cookies, passwords, personal data, and payment details.

For responses with an incorrect media type:

- Log the route identifier, status code, actual Content-Type, and request ID.
- Record which component altered the header if tracing is available.
- Do not log the full response body if it contains user data or secrets.
- Create metrics for the rate of JSON responses with wrong media types or unparseable bodies.
- Distinguish application errors from proxy/gateway errors.

Error handlers must not return stack traces or HTML debug pages in production APIs. If the API promises JSON, configure exception handlers to return a JSON error envelope with stable error codes. If an error occurs before a request reaches the application, proxies need an appropriate response policy or client documentation must specify safe handling of non-JSON media types.

## 11. End-to-End Example: User Profile Endpoint

Suppose the GET /api/profile endpoint returns the current profile information, consisting of display name, email, and account status.

Correct response:

    HTTP/1.1 200 OK
    Content-Type: application/json; charset=utf-8
    X-Content-Type-Options: nosniff
    Cache-Control: private, no-store

    {
      "displayName": "Lan",
      "email": "lan@example.test",
      "active": true
    }

Design steps:

1. Authenticate the caller and obtain the user ID from the verified identity.
2. Check profile access permissions.
3. Select only permitted fields to return.
4. Serialize using a JSON serializer.
5. Set Content-Type application/json and X-Content-Type-Options: nosniff.
6. Apply Cache-Control suited to personal data.
7. Client verifies the media type and parses using response.json().
8. Client displays the name and email via textContent or auto-escaping templates.

If a proxy returns an HTML error page due to a timeout, the client must detect that Content-Type is not JSON and display an appropriate generic error. Do not pass the error body into innerHTML and do not assume it is a JSON object.

## 12. Testing and Acceptance Criteria

### 12.1. Testing Headers and Bodies

| Case | Expected outcome |
|---|---|
| Success response | Content-Type is application/json; body parses with a JSON parser |
| Validation error | JSON error body, accurate media type, and no internal details |
| Authorization error | Appropriate status, JSON error envelope per contract |
| System error | No stack trace; consistent media type if the API guarantees JSON |
| Empty body | Status and body follow HTTP rules; no dummy body sent |
| HEAD | No body sent; headers describe the corresponding representation |
| JSON download | application/json and safely constructed Content-Disposition |
| Mismatched Accept | Behavior per contract: consistent JSON or 406 |
| Proxy/gateway error | Client detects actual media type and does not render body as HTML |
| Cache | Does not share personal responses or mix up representations |

### 12.2. Testing Browsers and Clients

- Open the endpoint directly in a browser and confirm the response is recognized as JSON.
- Verify X-Content-Type-Options: nosniff on the final response.
- Verify JSON bodies containing HTML-like strings are still parsed as data.
- Confirm the client does not pass JSON strings or error bodies into innerHTML.
- Confirm text/html responses are rejected by the client when the endpoint requires JSON.
- Test supported JSON media types, including vendor +json types if applicable.
- Test CORS, credentials, and preflight against allowed origins.
- Verify proxies, CDNs, compression, and caches do not corrupt Content-Type.

### 12.3. Regression Testing

Every MIME mismatch bug or case where JSON was rendered as HTML should have a regression test on the corresponding response path. Whenever changing frameworks, middleware, API gateways, or CDNs, re-verify Content-Type and nosniff on the final response.

Automated checks can be added to integration tests: for every JSON API route, verify status, Content-Type, parseable body, and protective headers. The route list must include error handlers and legacy API versions still in support.

## 13. Common Mistakes

- **Returning JSON as text/html:** allows browsers to parse data as an HTML document.
- **Thinking a JSON-looking body is enough:** clients and browsers require an accurate media type.
- **Using text/plain as a default:** fails to express the JSON contract and leads to inconsistent handling.
- **Assuming nosniff fixes a wrong Content-Type:** this header does not convert HTML into JSON.
- **Setting headers only in controllers:** middleware, proxies, or CDNs may overwrite them.
- **Testing only success responses:** error handlers may return HTML on the same API route.
- **Manually concatenating JSON:** easily creates malformed data; use a serializer.
- **Inserting JSON into innerHTML:** JSON is data, not markup.
- **Embedding JSON directly into script tags:** requires handling the HTML script context; prefer a separate JSON endpoint.
- **Using JSONP to avoid CORS:** turns data into executable script and expands risk.
- **Trusting Content-Type as authorization:** MIME types do not verify identity or permissions.
- **Assuming JSON requests have no CSRF:** CSRF controls are required based on authentication and cookie mechanisms.
- **Ignoring caching and Vary:** can distribute wrong representations or personal data.
- **Logging full JSON payloads:** can leak tokens, personal information, or secrets.
- **Testing only controllers:** fails to inspect final responses after proxies and CDNs.

## 14. Review Checklist

Before releasing a JSON API, verify:

- [ ] JSON bodies are produced with a standard serializer.
- [ ] All JSON responses have Content-Type application/json and proper UTF-8.
- [ ] JSON responses include X-Content-Type-Options: nosniff.
- [ ] No middleware or proxy overrides the media type to text/html.
- [ ] Success and error responses follow the same media type contract.
- [ ] Bodyless statuses such as 204 and HEAD are handled properly.
- [ ] Clients check the media type and parse with a standard JSON parser.
- [ ] JSON is never passed into innerHTML or rendered as markup.
- [ ] If state is embedded in HTML, a script-context-safe embedding mechanism is used.
- [ ] JSONP is not used for standard data APIs.
- [ ] Schema validation, authorization, and data minimization are enforced.
- [ ] CORS, CSRF, and cookies are configured independently per the threat model.
- [ ] Cache-Control and Vary match the representation and data sensitivity.
- [ ] Proxies, gateways, and CDNs preserve the accurate Content-Type.
- [ ] Logs do not store tokens, cookies, secrets, or unnecessary sensitive payloads.
- [ ] Integration tests verify headers and bodies on final responses.

JSON must be served as JSON data. Setting application/json on responses, enabling nosniff, serializing with standard libraries, and verifying headers end-to-end align browsers, clients, proxies, and caches on how content is interpreted. When JSON data is placed into a UI, continue handling each field according to HTML, URL, or target contexts; a correct media type is a consumption boundary, not a guarantee that all contents inside are safe.
