# X-Content-Type-Options

## 1. Security objective: content must not be used in the wrong role

A web system returns many types of content: HTML pages, JavaScript, CSS, JSON, downloadable files, and user-generated text. If metadata and how the browser uses the content do not align, data intended only to be read can be placed into an executable context.

**`X-Content-Type-Options`** is an HTTP response header whose standard value used in practice is:

```http
X-Content-Type-Options: nosniff
```

This header participates in the browser checking content types instead of arbitrarily treating a resource as another type. In security requirements design, it must be paired with the requirement to **return an accurate `Content-Type`**, rather than treating the mere presence of a header string as proof that all content is safe.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Content-Type-Options: nosniff

{"status":"ready"}
```

This response describes JSON data. Adding `nosniff` does not perform authentication, check read permissions on data, or protect how application JavaScript uses the values after parsing.

A good requirement must state which resources are covered, who is responsible for setting the MIME type, which responses must carry the header, and how behavior is verified on supported browsers. [OWASP HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html#x-content-type-options) recommends setting the right `Content-Type` and using `X-Content-Type-Options: nosniff`.

## 2. MIME types, sniffing, and usage contexts

### 2.1. `Content-Type` describes the returned representation

Common responses:

| System-served content | Example `Content-Type` |
| --- | --- |
| Application HTML page | `text/html; charset=UTF-8` |
| Application-released JavaScript | `text/javascript` |
| Stylesheet | `text/css` |
| JSON data | `application/json` |
| Plain text note | `text/plain; charset=UTF-8` |
| Contract-governed binary download | Approved media type or `application/octet-stream` when appropriate |

These are design examples, not an exclusive list of all valid MIME types. In particular, browsers recognize a set of JavaScript MIME types; do not conclude every value other than `text/javascript` is wrong from this table alone.

`charset` and MIME type answer two different questions: what type the content belongs to and how characters are encoded. Do not attach `charset` arbitrarily to every format or binary file. Metadata must match the actual format and bytes.

### 2.2. MIME sniffing is receiver behavior

Historically, browsers could inspect content bytes alongside metadata to infer how to handle a resource. Mismatches between the server-supplied type and the receiver-used type can cause security issues. The relevant background and algorithms are described in the [WHATWG MIME Sniffing Standard](https://mimesniff.spec.whatwg.org/).

Applications should not rely on browsers "guessing right" to fix a deployment with mislabeled MIME types. A JavaScript bundle served as `text/plain` may be blocked; the proper fix is correcting the release pipeline or media type mapping, not dropping controls so the resource runs again via compatibility fallback.

### 2.3. The same URL can be requested in different contexts

A resource can be opened directly, fetched via `fetch()`, used as a script, or used as a stylesheet. These contexts do not share the same processing algorithm.

Example:

```html
<script src="/user-content/note"></script>
<link rel="stylesheet" href="/user-content/note">
```

If `/user-content/note` is originally user text, another page referencing it must not make the system turn the response into JavaScript or CSS. Data origin, MIME type, and usage context must be separated in the threat model.

## 3. Understanding the exact scope of `nosniff`

### 3.1. Blocking rules in Fetch

According to [WHATWG Fetch Standard, X-Content-Type-Options](https://fetch.spec.whatwg.org/#x-content-type-options-header), with `nosniff`, a response is blocked when the destination is script-like yet the MIME type is not JavaScript or cannot be determined; the `style` destination requires a MIME type whose essence is `text/css`.

| Usage destination | Response MIME type | Result under this `nosniff` check |
| --- | --- | --- |
| Script-like | Valid JavaScript MIME type | Not blocked by this check alone |
| Script-like | `text/plain` | Blocked |
| Stylesheet | `text/css` | Not blocked by this check alone |
| Stylesheet | `application/json` or missing matching MIME | Blocked |

"Not blocked by this check" does not guarantee the resource will run. CSP, CORS, module script rules, syntax errors, and other conditions can still prevent loading or execution.

Do not overgeneralize the table into a uniform blocking rule for every image, navigation document, or download. Requirements for those contexts must rely on supported, separately verified behavior.

### 3.2. The header does not fix bad content or wrong MIME types

Suppose the server returns untrusted HTML content with:

```http
Content-Type: text/html; charset=UTF-8
X-Content-Type-Options: nosniff
```

Metadata still states it is HTML. The header does not turn it into plain text and does not strip dangerous tags. If business logic only permits displaying a note as text, it must be served and consumed as text; if user-authored HTML is allowed, appropriate sanitization and isolation policies are needed.

Similarly, if an untrusted endpoint can serve arbitrary content under a JavaScript MIME type, `nosniff` does not know who authored that content. A `nosniff` value must not be treated as proof that only application-controlled code is executed.

### 3.3. This is a response header

A client adding:

```http
X-Content-Type-Options: nosniff
```

to a request does not replace the server's responsibility for the response. The header is also not a cookie attribute, a parameter of `Content-Type`, or a setting replaceable by an arbitrary HTML tag.

The application must emit the value on responses the browser actually receives. A header present in configuration but stripped by a proxy does not meet the requirement.

## 4. Turning the control into testable requirements

### 4.1. Defining the in-scope response set

For a hypothetical platform, the selected scope may be:

- HTML and API responses served to browsers.
- System-released JavaScript, CSS, and static assets.
- User text or files served by the system.
- Error responses with bodies generated by the application, gateway, or CDN.
- Cache and delivery paths actually used by clients.

This is the example's profile, not a claim that every HTTP response must share the same `Content-Type`. Bodyless responses, such as certain 204 or 304 responses, must be handled according to their semantics; do not force a fake content type just so an inspection tool has a field to read.

An organization may choose to emit `nosniff` uniformly on bodyless responses as well for operational simplicity. Criteria for a representation's MIME type must still distinguish responses with content from cases using cached metadata.

### 4.2. Illustrative requirement set

| ID | Requirement | Expected acceptance evidence |
| --- | --- | --- |
| XCTO-01 | Responses in profile must have the standard value `nosniff` at client boundary | Inspect response headers across delivery paths |
| XCTO-02 | Content-bearing responses must have MIME types matching contract and data | Cross-check endpoints, headers, bodies, and resource types |
| XCTO-03 | Untrusted data must not self-select an executable MIME type | Attempt modifying upload metadata or format-selection inputs |
| XCTO-04 | Valid application scripts and CSS continue working with `nosniff` | Positive cases on the supported browser matrix |
| XCTO-05 | Text resources used in script/style contexts are blocked as expected | Negative cases in browsers with controlled fixtures |
| XCTO-06 | Error responses and cache paths do not lose the profile | 4xx, 5xx, cache hit, and revalidation cases |
| XCTO-07 | Layers do not emit duplicate or conflicting headers outside policy | Read all headers on the final response |
| XCTO-08 | Changes to resource types or delivery paths require updated evidence | Checks after mapping, gateway, or CDN changes |

Insufficiently clear requirement:

> The website must prevent MIME sniffing.

More concrete requirement:

> Every content-bearing response in the application's HTTP profile must include `X-Content-Type-Options: nosniff` and a contract-compliant media type. User text must not be served under JavaScript or stylesheet MIME types based solely on client-supplied metadata. Valid assets must continue functioning; text resources loaded in script/style contexts must be blocked across the supported browser set.

This condition ties the security objective to both configuration checks and user behavior. It also prevents accepting a deployment that accidentally blocks all JavaScript yet passes simply because the header is present.

## 5. Selecting MIME types from a controlled source

### 5.1. Do not trust client metadata directly

Suppose the system stores a text note. If the client can send:

```json
{
  "content": "window.exampleMarker = true;",
  "responseContentType": "text/javascript"
}
```

and the server reflects `responseContentType` when serving the note, `nosniff` does not fix that design. The server itself declared the content to be JavaScript.

Requirements must mandate an appropriate control: fixed response type per endpoint, mapping from an allowlist of permitted formats, or a feature-defined file-type determination process. Do not let query parameters, filenames, or upload headers decide high-privilege content types.

Filename extensions are modifiable inputs. `/files/note.js` does not prove the data is application-released code. Conversely, a URL without a `.js` suffix can still legitimately serve JavaScript if it belongs to a controlled code endpoint with an appropriate media type.

### 5.2. Uploads, previews, and downloads need separate contracts

A platform may permit binary downloads, image previews, or displaying processed HTML. These features require separate content classification, display policies, and access controls.

For download-only files, an appropriate media type and `Content-Disposition: attachment` can be paired per contract. For untrusted active content, dedicated origins, sanitization, or sandboxing should be considered. Do not use `nosniff` in place of all those choices.

Illustrative download response template:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="report-export.bin"
X-Content-Type-Options: nosniff
```

This is not a recommendation to change every resource to `application/octet-stream`. If the application needs to run JavaScript or apply CSS, they must be served with their exact types rather than forced into downloads.

## 6. Syntax and values at the HTTP boundary

The standardized deployment value should be:

```http
X-Content-Type-Options: nosniff
```

HTTP header names are case-insensitive; HTTP/2 displaying lowercase names is not an error. The `nosniff` value is also checked case-insensitively per specification, though picking one canonical form eases operations and auditing.

The following configurations are not standard expressions of the example policy:

```http
X-Content-Type-Options: true
X-Content-Type-Options: no-sniff
Content-Type: text/plain; nosniff
```

Do not simply search for the substring `nosniff` in a response. For instance, it might appear in the body or in an out-of-policy combined value.

If both the application and proxy add the header, clients may see multiple fields or a combined value. Do not conclude every duplicate header causes browsers to drop protection identically; parsing follows specific rules. Still, a deployment profile may require a single clear, non-duplicate, non-conflicting value to avoid depending on processing order between layers.

Verification criteria should separate two questions: is the value recognized by user agents per standard, and does the response obey the product's stricter normalization rules? Do not call an internal normalization violation proof that browsers definitely executed unauthorized code.

## 7. Assigning responsibility between application and delivery layers

### 7.1. `Content-Type` and `nosniff` may be managed by different layers

| Component | Illustrative responsibility |
| --- | --- |
| Application | Choose media types per feature and actual content |
| Static asset store | Map MIME accurately to released artifacts |
| Gateway or reverse proxy | Preserve or normalize headers per edge profile |
| CDN | Deliver accurate metadata with body version and cache variants |
| Error page generator | Return consistent error bodies and metadata |
| Verification team | Verify client-received responses and browser behavior |

Do not let a proxy assign `Content-Type: text/html` to every response just to have one uniform header. MIME types must reflect the representation; JSON, CSS, and binaries cannot share an arbitrary value.

A deployment decision may make the application emit `nosniff`, or designate the edge layer as the normalization point across multiple origins. Either way, someone must be accountable for the final response and paths bypassing that layer.

### 7.2. Proxy-generated responses may skip the application

Errors such as payload too large, backend unavailable, or rate limits may be generated before the application receives the request. A Java filter does not cover those responses.

Therefore, the acceptance catalog should include both application and edge responses. Do not infer from a `200 OK` controller test that all error responses carry the header.

Static assets may also be served directly by a CDN or object storage. Policy on the application server does not automatically alter metadata on objects stored elsewhere.

### 7.3. Avoid losing headers during local config edits

A change adding cache headers or creating a new location block can affect security header inheritance. Evaluate effective configuration rather than just finding a directive in a parent block.

When multiple teams manage multiple layers, document which layer adds, preserves, or may replace headers. "Every layer adds it just to be safe" can create duplicate values hard to reconcile while still failing to fix body MIME bugs.

## 8. Java and Spring Security examples

### 8.1. Set the right text type before writing the body

With Servlets, the following snippet illustrates serving an authorized note as text:

```java
// Placed in a handling flow that already verified read permission on the note.
// The note variable is business data, not trusted HTML.
response.setHeader("X-Content-Type-Options", "nosniff");
response.setContentType("text/plain");
response.setCharacterEncoding("UTF-8");
response.getWriter().write(note);
```

Metadata must be set before the response is committed and before obtaining the writer per the Servlet encoding contract. The example only illustrates a text response; it does not provide authentication, authorization, size limits, or full error handling.

If an endpoint actually returns JSON, use an appropriate JSON serializer and JSON media type rather than string concatenation or labeling as text to evade errors. If this data is later placed into an HTML UI, the consumer must still use text rendering or context-appropriate protection.

### 8.2. Header writer in the security filter chain

Spring Security Servlet supports Content Type Options in its response header system. Configuration can be expressed in an existing chain as:

```java
import org.springframework.security.config.Customizer;

// Excerpt within an existing HttpSecurity configuration.
http.headers(headers -> headers
        .contentTypeOptions(Customizer.withDefaults()));
```

This is a header configuration excerpt, not a complete security configuration. Check the version in use and the application's actual filter chains. Documentation for this support is at [Spring Security Servlet: Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html#servlet-headers-content-type-options).

A route not traversing the chain containing the header writer will not be covered by that writer. Multiple chains, ignored resources, or disabled default headers can alter expected results. Do not fix this by removing permission checks from a route just so the header appears; fix the configuration scope properly.

If both endpoints and filters manage headers, inspect the merged result on the final response. Assign clear responsibility instead of assuming every way of adding headers behaves identically.

## 9. NGINX example and configuration inheritance

An illustrative directive in an appropriate block:

```nginx
add_header X-Content-Type-Options nosniff always;
```

`always` ensures the header addition applies regardless of `add_header`'s restricted default status-code set when omitted. Inheritance rules also depend on child-level directives and the running version's config. See [NGINX ngx_http_headers_module](https://nginx.org/en/docs/http/ngx_http_headers_module.html#add_header).

Example of a location with its own headers under typical inheritance rules that must be checked alongside security headers:

```nginx
location /assets/ {
    add_header X-Content-Type-Options nosniff always;
    add_header Cache-Control "public, max-age=3600";
    # Asset-serving directives belonging to the actual application config.
}
```

Do not apply this isolated snippet as a complete server configuration. It does not define asset sources, TLS, MIME mappings, or proxy policies. Versions with inheritance-tuning mechanisms must be read via effective config rather than assuming identical behavior across all systems.

`add_header` adds a header; it does not automatically remove an upstream value. If the edge layer is chosen as the normalization point, design how existing values are handled and test both upstream-generated and proxy-generated responses.

MIME issues on `/assets/app.js` must still be fixed where media types are determined. Adding `nosniff` may only make the mismatch clearer, rather than turning an HTML fallback response into valid JavaScript.

## 10. Caching, redirects, and easily missed responses

### 10.1. Caches must pair the right metadata with the right body

An asset with a new body yet stale metadata can be blocked even after the origin is fixed. When changing media types or delivery policies, review cache keys, variants, TTLs, and how stored content is invalidated.

Do not test only cache misses. CDN cache hits and browser-reused data may follow different paths. Evidence must indicate whether origin or client-delivered responses are being observed.

For 304 responses, the browser uses the stored representation and updates metadata per caching mechanisms. Do not require 304 responses to carry bodies or fake media types like a fresh 200 response. Test cases should observe the actual load result after revalidation, including metadata of the reused representation.

### 10.2. Redirects do not transfer policy to the final target

A 302 response carrying `nosniff` does not prove the final resource has it. If `/assets/app.js` redirects to a CDN host or a login page, inspect the post-redirect response.

A common case is a script request receiving login HTML or an SPA fallback page. If blocked due to MIME, determine why the asset route returned the wrong content; dropping the header may hide a symptom without fixing the data path.

### 10.3. Error bodies also need classification

A JSON endpoint may return JSON on success yet return an HTML page generated by another layer on error. This must be documented or standardized per contract, especially for script/style resources.

Do not force every error body to use the success response's media type if the actual format differs. HTML error bodies must have an appropriate type; meanwhile, asset loading paths must not treat error HTML as valid application code.

If the application has a service worker generating or transforming responses, that path must also be reviewed within scope. Checking only at origin does not prove responses served from application cache share the same metadata.

## 11. HTTP acceptance and browser behavior acceptance

### 11.1. Two distinct verification layers

HTTP checks answer: is the header present, what is its value, is `Content-Type` correct, and which layer produced the response? Browser checks answer: is a resource used in a specific context blocked or functioning as expected?

Both are required. A DevTools screenshot showing the header does not prove every route is covered. A script failing to run also does not prove `nosniff` was the cause, as CSP, network errors, or syntax errors can produce the same symptom.

Do not use HEAD requests alone to represent all GET requests. Servers or delivery layers may produce different metadata; when checking resources, verify GET paths and appropriate bodies while handling bodyless semantics properly.

### 11.2. Safe, controlled script fixtures

In an authorized test environment, harmless content can be used:

```javascript
window.mimeProbeRuns = (window.mimeProbeRuns || 0) + 1;
```

Create two fixture responses with the same body:

```text
Fixture A:
  Content-Type: text/javascript
  X-Content-Type-Options: nosniff

Fixture B:
  Content-Type: text/plain
  X-Content-Type-Options: nosniff
```

When loaded as a classic script in a test page with other conditions controlled, A is the positive case and B is the negative case. Observe actual headers, load errors or MIME notices, and the marker variable in each clean context.

Do not use a module script blocked for wrong MIME to conclude the header's effect on its own: modules have their own strict MIME rules. Nor should you require a headerless fixture to definitely run across all browsers, as other controls and current behaviors may still block it.

Fixtures do not need to read cookies, exfiltrate data, or perform dangerous actions. The goal is proving whether the resource is used or blocked in the right context.

### 11.3. Stylesheet fixtures

A simple CSS rule changing a marker element's color can be used. A `text/css` response is the positive case; the same body served with `text/plain` and `nosniff` is the negative case when loaded as a stylesheet.

Check computed styles and resource loading paths rather than just visually inspecting the page. Test page conditions must permit valid stylesheets, avoiding a CSP or broken path that accidentally causes both cases to fail.

### 11.4. Illustrative acceptance matrix

The cases below form a verification plan, not a report already run on a specific product:

| Case | Condition | What to observe |
| --- | --- | --- |
| Properly typed JSON | Successful API returns JSON | Correct media type and standard header at boundary |
| User-generated text | Note contains script-like string | Served as text, not turned into code |
| Valid script | Application-released artifact | Valid JavaScript MIME type, loads when other conditions pass |
| Wrongly typed script | Text fixture used as classic script | Blocked by MIME check with `nosniff` |
| Valid CSS | `text/css` stylesheet | Styles applied as expected |
| Wrongly typed CSS | Same body but `text/plain` | Not applied as stylesheet in test case |
| Wrong header value | Value `true` or `no-sniff` | Detect profile violation, not just header name |
| Client-controlled metadata | Upload declares out-of-policy executable type | Server does not reflect as an executable response |
| Application error | Body-bearing 4xx/5xx response | Error body MIME and header match profile |
| Edge error | Proxy/CDN generates error body | Policy not lost by bypassing application |
| Cache hit | Resource served from cache | Metadata matches served body |
| Revalidation | Browser receives 304 and reuses body | Effective representation remains consistent |
| Redirect | Resource goes through redirects | Check final response, not just first hop |
| Multiple values | App and proxy both emit header | Detect duplicates/conflicts per deployment rules |
| Bodyless | Response with no-content semantics | Not forced into fake Content-Type to pass checks |

Supported browsers and versions must be recorded in evidence. Behavior proven in one version should not be described as an absolute guarantee for every user agent, HTTP library, or non-browser application.

## 12. Related controls that must not be conflated

| Control | Primary question |
| --- | --- |
| `Content-Type` | What type is this representation declared to be? |
| `X-Content-Type-Options` | Is resource usage by MIME type constrained in relevant contexts? |
| Output encoding / sanitization | Is untrusted data represented or cleaned properly for context? |
| CSP | Which content sources and behaviors is the page allowed to load or execute per policy? |
| CORS | Are certain cross-origin browser accesses permitted to read responses? |
| `Content-Disposition` | Is content presented inline or via a designated download flow? |
| Authentication and authorization | Is the principal permitted to receive or act on this data? |

Do not use `nosniff` in place of CORS or authorization for sensitive data. A client not enforcing browser rules can still receive bytes if the server permits it. The header does not encrypt content and does not stop someone who downloaded a file from saving or analyzing it with other tools.

The header also does not stop application code from interpreting data itself. If an API-fetched string is passed to `eval()` or inserted into HTML via an unsafe sink, that is a new usage boundary requiring separate protection.

The design goal is combining controls by function, not using one header as an "XSS-proof" label for the whole system.

## 13. Deployment and handling when enabling the header breaks functionality

If enabling `nosniff` stops JavaScript or CSS from loading, investigate actual media types and bodies. Causes can include wrong static resource mappings, proxies returning error pages, login redirects, stale cached assets, or SPA fallback routes catching asset paths by mistake.

A remediation workflow aligned with designed requirements:

```text
Identify the resource and final response
    -> compare actual body against Content-Type
    -> identify the component creating or altering metadata
    -> fix mapping / route / artifact / cache per root cause
    -> verify positive and negative cases within affected scope
```

Do not fix by assigning `text/javascript` to every blocked resource. That can grant an execution role to untrusted text or error responses. If a temporary exception is needed, restrict route, owner, expiration, and compensating controls per product process.

When switching CDNs, adding file types, or changing build pipelines, re-evaluate body–metadata pairs on the delivery path. An origin patch is insufficient if clients still receive an old variant.

Monitoring MIME errors can help detect misconfigurations, yet "zero error reports" does not prove the header is always present. Proactive, scoped test cases and inventory data across relevant assets, hosts, and routes are needed.

## 14. A concise requirement record for HTTP design

```text
ID: HTTP-XCTO-001
Asset: how browsers interpret content served by the system.

Threat:
  Data or mis-typed responses used in script/style roles;
  policy lost at proxies, errors, caches, or other delivery paths.

Requirements:
  - Responses in profile must carry nosniff at the client boundary.
  - Content must have accurate, server-controlled media types.
  - Clients do not self-select executable media types for data
    intended only as text or downloads.
  - Valid scripts/CSS keep working; wrong-type cases are blocked
    per defined contexts and browser set.

Verification scope:
  - Application, static resources, user content, and error responses.
  - Proxy/CDN, cache hits, revalidation, and post-redirect responses.
  - Complete headers, matching MIME/body, and browser behavior.

Limitations:
  Does not replace authorization, output encoding, sanitization, CSP,
  upload protections, or active content isolation policies.
```

The value of `X-Content-Type-Options` comes from constraining content usage alongside a correct MIME contract. When requirements specify response scope, media-type decision sources, and behavioral evidence, `nosniff` becomes a testable HTTP control rather than a header added merely to check a box.
