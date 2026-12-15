# Response Splitting: Preventing Untrusted Data from Splitting HTTP Responses

## 1. What is response splitting?

**HTTP response splitting** is a form of injection at the boundary between **application data → HTTP response structure**. The vulnerability arises when an untrusted string is placed into the response formatting region—particularly **HTTP header names or values**—and control characters within that string are processed by a component as **protocol delimiters** rather than ordinary data.

In HTTP/1.x, status and header lines are represented as text lines terminated by the **CRLF** rule:

- **CR** — carriage return, byte `0x0D`, commonly denoted `\r`.
- **LF** — line feed, byte `0x0A`, commonly denoted `\n`.
- **CRLF** — the two-byte sequence `\r\n`.
- A blank line `\r\n\r\n` marks the end of the headers section and the start of the body in the HTTP/1.x representation.

If an application concatenates raw input into a response header and a protocol layer processes `\r\n` as a line break, the sender can cause an **unintended additional header** to appear. If the headers/body or response boundary is also misinterpreted, this can become **response splitting** in the stricter sense.

Model example using only a harmless test value:

~~~text
Application intends:
  X-Preview: <user_value>

Client-supplied value (written in escape notation):
  ok\r\nX-Demo: injected

If the application concatenates raw and transport accepts the line breaks:
  X-Preview: ok
  X-Demo: injected
~~~

In this example, **the `X-Demo` header was not intentionally created by server code**. This illustrates *header injection*. Whether it escalates to full response splitting depends on **HTTP version, response-sending library, reverse proxy, cache, and message framing handling**; you must not conclude solely from a line break that an attacker can always create a second HTTP response.

**Defensive direction:** do not manually assemble HTTP response strings from external data; use the framework's header API, specify fixed **header names**, validate **values against a contract**, and reject CR/LF/control characters when invalid. For headers with specialized syntax such as `Location`, `Set-Cookie`, and `Content-Disposition`, use a builder/encoder matching **each header's semantics**, not a single generic escape function.

The lesson **"Response splitting"** belongs to the **"Headers and CRLF"** chapter of module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. The module studies injection vulnerabilities where external data is interpreted as commands, queries, or execution syntax in SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection. Here, the primary interpreter is the **HTTP message builder and parser**.

### Learning Objectives

After this lesson, you can:

1. Distinguish CR, LF, CRLF, and their role in HTTP/1.x.
2. Distinguish **header injection**, **response splitting**, **cache poisoning**, and **request smuggling**.
3. Identify untrusted data sources commonly flowing into `Location`, `Content-Disposition`, custom headers, and `Set-Cookie`.
4. Understand why modern HTTP APIs/frameworks typically reject newlines in headers yet still require business validation.
5. Design header names/values via allowlists, using APIs/builders and context-appropriate encoding.
6. Evaluate systems involving HTTP/2, HTTP/3, proxies, CDNs, and downgrades to HTTP/1.
7. Write safe tests for CRLF, URL decoding, Unicode, cookies, filenames, redirects, and cache policies.

## 2. Structure of an HTTP/1.1 Response

HTTP/1.1 can be illustrated as character lines:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Cache-Control: no-store
X-Request-Id: req_123

Hello
~~~

In this representation, **each line of the headers section ends with CRLF**, while the blank line between headers and body corresponds to `\r\n\r\n`. The display in the code block does not directly show CR/LF bytes; they are implied by the protocol format.

Key factors:

- The **status line** and HTTP headers have syntax defined by the protocol.
- A header field has a **name** and a **value** with distinct rules.
- An application may choose to add certain headers, but should not let client data decide framing structure.
- The body can be JSON, HTML, binary, or a stream, with corresponding encoding and message framing.
- Clients, reverse proxies, web servers, and CDNs may all participate in the processing chain of a response.

### 2.1. Why Does CRLF Matter?

In ordinary text, a newline is just data. However, if an HTTP/1.x parser uses that sequence to determine **the end of a header**, data has shifted roles to become a **protocol delimiter**.

This follows the same principle as other injection types:

| Context | Control Structure | Primary Defense |
| --- | --- | --- |
| SQL | Query syntax / operators | Parameter binding |
| OS command | Shell grammar / argv options | Direct APIs, argv, option policy |
| LDAP/XPath | Filter/expression grammar | Binding or context-appropriate escaping |
| HTML | Tags/attributes/script contexts | Contextual output encoding |
| Template/EL | Expression/template source | Trusted templates, variables |
| **HTTP response** | Header lines / message framing | Header APIs, field validation, no raw protocol concatenation |

### 2.2. CRLF vs. Lone LF

HTTP/1.x defines CRLF as the line terminator in canonical representation. Some historical servers/parsers or intermediary paths may handle lone LF differently. Therefore, **do not merely reject the exact `\r\n` pair** while letting lone `\r` or `\n` pass through.

For a custom header containing only an ASCII request ID, there is no reason to accept any control characters. Rejecting both standalone CR and LF is a simple, easily testable decision.

## 3. Header Injection and Response Splitting: Related but Not Identical

The two terms frequently appear together, yet should be distinguished accurately:

**Header injection** occurs when input causes an application or HTTP component to create/interpret an unintended additional header or alter a header value.

**Response splitting** is a more severe situation—or a broad historical term—where input causes the **boundaries between parts of an HTTP response** to be confused, potentially leading a recipient to decode it as multiple responses or attach unintended response content to a request. Feasibility depends on the framing behavior of the components involved.

A string containing a newline in `X-Preview` might trigger a validation error, be rejected by the framework, or in a weak implementation, create an additional header. **Not every such occurrence proves that a second HTTP response can be created**.

### 3.1. Potential Impacts

Depending on configuration and sink, consequences may include:

1. **Unintended headers:** altering fields that should only be decided by the server.
2. **Incorrect cache behavior:** an intermediary cache may interpret metadata or response boundaries differently from the origin server.
3. **Content-type confusion:** downstream browsers/tools may process the body under the wrong content type, depending on header modification capability.
4. **Cookie interference:** certain headers can affect how browsers store cookies if successfully injected.
5. **Redirect manipulation:** the `Location` path can have its structure or content corrupted; open redirect itself is a separate risk.
6. **Response body confusion:** a component may attach unintended content to the received response.
7. **Log/header spoofing:** metadata trusted by the application or proxy can be misled.
8. **Stored/second-order injection:** a value safely stored in the DB is later placed into an HTTP header unsafely.

**Do not assume all of these impacts automatically occur.** They depend on libraries, HTTP version, proxy topology, caching, browser behavior, and how messages are serialized.

## 4. Where Input Commonly Enters HTTP Headers

| Header or Component | Common Input Sources | Risks to Inspect |
| --- | --- | --- |
| `Location` | `next`, `return_url`, callback paths | CRLF injection, open redirect, URL parser mismatch |
| `Content-Disposition` | Download filename, report name | Header injection, filename ambiguity, path/name policy |
| `Set-Cookie` | Session value, cookie name, domain/path | Header grammar, cookie scope, security attributes |
| `X-Request-Id` / trace header | Request-provided correlation ID | Header spoofing, CRLF/control chars, log injection |
| `Content-Type` | Client-selected format | MIME confusion, content sniffing, output-context mismatch |
| `Cache-Control` / `Vary` | User preference or backend policy | Shared-cache misconfiguration, cross-user leakage |
| `Access-Control-Allow-Origin` | Request `Origin` | CORS policy; do not reflect arbitrarily |
| `Link` | Pagination URL, preload, canonical URL | Link header grammar and URL policy |
| `Refresh` | User-chosen URL/timer | Unintended navigation |
| `Content-Security-Policy` | Policy templates/presets | Loss of protection if user dictates policy |
| Custom response headers | User-entered names, labels, text | External data used in an inappropriate sink |

Not every header needs or should contain user input. If an application merely wants to send a user-entered message, a **JSON response body** is usually more appropriate than a custom header. Headers are for **protocol metadata**, not free-form text storage.

## 5. Trust Boundary from Request to Response

~~~mermaid
flowchart TD
    A["Request / DB / queue / webhook"] --> B["Untrusted data"]
    B --> C["Schema validation + authorization"]
    C --> D{"Where does the value go?"}
    D --> E["JSON/HTML response body"]
    D --> F["HTTP response header"]
    E --> G["Output encoding per body sink"]
    F --> H["Header-specific builder<br/>and typed policy"]
    H --> I["Framework response API"]
    I --> J["HTTP server serialization"]
    J --> K["Proxy / CDN / cache"]
    K --> L["Browser / client HTTP parser"]
    M["Raw string concatenation into header block"] -. "Do not use" .-> J
    N["HTTP/1, HTTP/2, HTTP/3<br/>and downgrade"] -.-> J
~~~

**Review rule:** data can be a valid string in JSON, a database, or a log yet **invalid as an HTTP header value**. Safety in one sink does not automatically transfer to another sink.

### 5.1. Sources "Stored in the Database" Are Still Untrusted

For example, an application saves a download filename from a CSV import using SQL parameter binding. The data cannot break the SQL query thanks to prepared statements, yet later it is retrieved and used in `Content-Disposition`. At that point, **header grammar and filename policy** must be checked as new data entering a new sink.

### 5.2. Headers from Upstream Also Need a Threat Model

An API gateway might send `X-Request-Id` or `X-Forwarded-*` to the application. If that header can be spoofed by a client, never trust the value by default. You need **trusted-proxy configuration**, rules to overwrite/strip client-supplied headers, and application checks when the value enters an output.

## 6. Vulnerability Mechanism: Raw String Concatenation Instead of Structured Header Creation

Pseudocode example for a custom-written HTTP server:

~~~python
# UNSAFE PSEUDOCODE; do not run in production.
value = request.query["ref"]

raw_response = (
    "HTTP/1.1 200 OK\r\n"
    "Content-Type: text/plain\r\n"
    "X-Preview: " + value + "\r\n"
    "\r\n"
    "Ready"
)

socket.sendall(raw_response.encode("utf-8"))
~~~

This snippet manually assembles **protocol syntax** using strings. If `value` contains CR/LF, that string can change how the receiver parses header lines. This is an easily recognizable flaw pattern, and most modern applications **do not need and should not manually build raw HTTP responses**.

Instead of writing socket-level headers:

~~~javascript
// Better approach: use the runtime's HTTP API.
res.setHeader("X-Preview", validatedPreview);
res.end("Ready");
~~~

Still, **calling `setHeader` does not replace business validation**. The runtime may reject invalid characters, yet a syntactically valid value can still violate application policy. For example, a cross-origin `Location` may satisfy header grammar while creating an **open redirect**.

### 6.1. Do Not "Fix" CRLF with an Arbitrary String Replace

~~~python
# DO NOT treat this as a complete fix.
safe = raw.replace("\r\n", "")
~~~

This fails to address standalone CR or LF, downstream layer transformations, header-specific syntax, or silent data alteration unknown to the caller. It can also cause two distinct values to collapse into one, causing collisions in tokens/IDs.

If the contract forbids newlines, **reject the input**. If business logic requires multiline text, place the text into the **response body** with the proper content type or encode it in an explicitly agreed-upon specialized format, rather than forcing multiline text into an arbitrary header value.

## 7. HTTP/2 and HTTP/3: Do Not Use CRLF Lines Like HTTP/1.x

To state accurately: **HTTP/2** transmits headers via binary framing/header compression, while **HTTP/3** uses HTTP semantics over QUIC with its own framing format. They **do not serialize header blocks as HTTP/1.1 CRLF text lines on the wire**.

However, that does not mean services running HTTP/2/3 **can never suffer header injection/response splitting**:

- A gateway may accept HTTP/2 and translate it to HTTP/1.1 toward the backend.
- CDNs, reverse proxies, edge functions, and application servers may normalize header values differently.
- A framework may build a response via header APIs and a final-hop serializer may emit HTTP/1.x.
- Data types and characters in HTTP headers must still conform to HTTP field grammar, even when transport lacks CRLF text framing.
- Parsers/clients may differ in accepting or rejecting non-compliant headers.

**Do not infer that HTTP/2 is automatically immune to injection**, nor assert that a CRLF payload will automatically split an HTTP/2 frame into two responses.

### 7.1. Risk at Protocol Translation Points

~~~mermaid
flowchart LR
    A["Client HTTP/2 or HTTP/3"] --> B["CDN / edge proxy"]
    B --> C["HTTP/1.1 upstream"]
    C --> D["Backend application"]
    D --> C
    C --> B
    B --> A
~~~

In such an architecture, you must test the **entire serialization/parsing path** of the response. Tests calling only the backend directly on localhost may not reflect how production proxies handle response fields.

## 8. Defense Layer 1: Fixed Header Names, Never Accepted from Clients

A header name is a **protocol structure**, not an appropriate place for user text. Do not write:

~~~javascript
// ANTI-PATTERN: client chooses header name.
res.setHeader(req.query.headerName, req.query.headerValue);
~~~

Even if the runtime rejects some malformed names, the client can still select a **valid yet semantically sensitive header name**, such as one affecting caching, security policy, or redirects.

Instead:

~~~javascript
// Header name decided by server code.
res.setHeader("X-Request-Reference", safeReferenceId);
~~~

If business logic truly lets the client pick a metadata type, use an enum:

~~~javascript
const HEADER_PRESETS = Object.freeze({
  trace: "X-Request-Reference",
  batch: "X-Batch-Reference",
});

function chooseCustomHeader(kind) {
  if (typeof kind !== "string" ||
      !Object.prototype.hasOwnProperty.call(HEADER_PRESETS, kind)) {
    throw new Error("Unsupported header kind");
  }
  return HEADER_PRESETS[kind];
}
~~~

**Note:** an allowlist like this is only appropriate for designed **custom metadata headers**. Never let users select `Set-Cookie`, `Content-Length`, `Transfer-Encoding`, `Access-Control-Allow-Origin`, `Content-Security-Policy`, or security-sensitive fields merely because their names are syntactically valid.

## 9. Defense Layer 2: Schema-Based Header Value Validation

A value such as a request reference typically only needs an ASCII slug:

~~~javascript
function validateReferenceId(value) {
  if (typeof value !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(value)) {
    throw new Error("Invalid reference ID");
  }
  return value;
}
~~~

This rule automatically excludes CR/LF, spaces, NUL, quotes, and other characters outside the ID contract. It is **far better** than a validator allowing "anything except CRLF" when the field is actually just a reference code.

### 9.1. What If a Field Genuinely Needs Broader Text?

For custom headers with longer text values, determine:

- Which RFC/contract defines that header?
- Is it a **structured field** or a header with parameters/multiple values?
- Are spaces and Unicode permitted by the wire format as unencoded values?
- Does the library provide an appropriate serialization API?
- Is there a byte limit to prevent oversized headers?
- Does this text actually need to reside in a header?

A conservative application policy can reject **CR, LF, NUL, and ASCII controls**; it can reject all C0 controls and DEL, including tabs if the field does not need them. Still, **do not treat that as a universal encoder** for putting arbitrary Unicode or syntax into every header type.

### 9.2. Do Not Search Only for the Exact CRLF Substring

~~~javascript
// INSUFFICIENT: lone CR or LF can be missed.
if (value.includes("\r\n")) {
  throw new Error("Invalid");
}
~~~

A good policy for a custom ID is a **character allowlist**. For a text field, check CR and LF individually and determine encoding/serialization rules based on the header definition.

### 9.3. Header Size Limits

Even values without CRLF can be huge. Reverse proxies, servers, and HTTP clients enforce different **header size limits**. Putting a 50 KB note into a header can cause 431/502 errors, loss of availability, or resource spikes.

Do not use response headers for **long body text**. Apply byte limits suitable for the API, not just Unicode character counts.

## 10. Node.js: Using `setHeader` and Contract Validation

Endpoint example with the Node.js HTTP API:

~~~javascript
import http from "node:http";

function validateReferenceId(value) {
  if (typeof value !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(value)) {
    throw new Error("Invalid reference ID");
  }
  return value;
}

const server = http.createServer((req, res) => {
  const requestUrl = new URL(req.url, "http://localhost");
  const input = requestUrl.searchParams.get("ref");

  let ref;
  try {
    ref = validateReferenceId(input);
  } catch {
    res.writeHead(400, {"Content-Type": "text/plain; charset=utf-8"});
    res.end("Invalid reference");
    return;
  }

  res.statusCode = 200;
  res.setHeader("Content-Type", "text/plain; charset=utf-8");
  res.setHeader("Cache-Control", "no-store");
  res.setHeader("X-Request-Reference", ref);
  res.end("Ready");
});

// In a real application, server lifecycle is managed by the process/host.
~~~

**Security highlights:**

1. The custom header name is an application-defined literal.
2. `ref` is validated against the schema before entering the header.
3. The HTTP runtime's API is used rather than concatenating raw CRLF lines.
4. Validation errors return status 400 without echoing raw input into another header.
5. `Cache-Control` is decided by code rather than chosen by the client.

**Modern Node.js usually validates header names and values** in its APIs and can throw errors for malformed characters. This is an **additional defense layer**; do not assume all proxies/runtimes and other APIs behave identically.

### 10.1. What Happens When a Query Parameter Contains CRLF?

In unit/integration tests, a value like `"ok\r\nX-Demo: one"` must be rejected by the validator before `setHeader`. If the runtime would also block that character, great; however, **the application should not let a RuntimeError/TypeError leak as an HTTP 500** when the contract can detect it upfront and return a controlled error.

### 10.2. Do Not Copy All Request Headers into the Response

Some debug code reflects `req.headers` or `Origin` directly into the response for visibility. This easily creates:

- Exposure of sensitive information.
- Flawed CORS policy.
- Header duplication or unapproved response metadata.
- Dependence on how proxies handle client-controlled fields.

Return only genuinely needed metadata, following a type- and authorization-checked allowlist.

## 11. Python Flask/Werkzeug: Header APIs and Error Handling

In Flask, you typically create responses via `make_response` or `jsonify` and set headers via the library API:

~~~python
from flask import Flask, make_response, request

app = Flask(__name__)

def validate_reference_id(value: object) -> str:
    if type(value) is not str:
        raise ValueError("Invalid reference ID")
    if not (1 <= len(value) <= 64):
        raise ValueError("Invalid reference ID")
    if not value.isascii():
        raise ValueError("Invalid reference ID")
    if not all(ch.isalnum() or ch in "_-" for ch in value):
        raise ValueError("Invalid reference ID")
    return value

@app.get("/preview")
def preview():
    try:
        ref = validate_reference_id(request.args.get("ref"))
    except ValueError:
        return {"error": "invalid reference"}, 400

    response = make_response({"result": "ready"})
    response.headers["X-Request-Reference"] = ref
    response.headers["Cache-Control"] = "no-store"
    return response
~~~

Frameworks and WSGI servers usually enforce HTTP header field grammar checks; **do not manually build a response block** and return it over a socket. The code also avoids moving an invalid value into a body without specifying Content-Type: the error response is JSON managed by Flask.

### 11.1. A Custom Validator Is Not a General Header Parser

The function above defines only **the reference ID schema**. Do not use it for `Content-Disposition`, cookies, `Location`, `Link`, or headers with other grammars. For those fields, use APIs matching their semantics.

### 11.2. Framework Exception Handling

If the library actively rejects a newline when setting a header, the application should treat that as a **signal to fix the data flow**, rather than catching the exception, deleting characters, and retrying. In production, convert validation failures into 400 and log safe metadata, avoiding stack traces or raw input strings.

## 12. Location Header: Separate URL and Redirect Controls

`Location` commonly appears when the server returns a redirect:

~~~http
HTTP/1.1 302 Found
Location: /dashboard
~~~

If user-supplied `next` or `return_to` goes straight into the header, there are **two distinct kinds of problems**:

1. **CRLF/header injection:** the value alters header structure when serialized improperly.
2. **Open redirect:** a syntactically valid URL points to an out-of-policy target, such as an unpermitted external website.

### 12.1. Good Design: Selecting a Route by Key

Client:

~~~json
{"return_to": "orders"}
~~~

Server:

~~~python
from flask import redirect, url_for

ROUTES = {
    "home": "home_page",
    "orders": "order_list",
    "profile": "profile_page",
}

def return_redirect(key: object):
    endpoint = ROUTES.get(key) if type(key) is str else None
    if endpoint is None:
        endpoint = ROUTES["home"]

    # Do not concatenate raw query URLs into Location.
    return redirect(url_for(endpoint), code=303)
~~~

The example assumes those endpoints are actually registered in Flask. Role/authorization checks are required at target endpoints and when choosing navigation flows if business logic demands it.

### 12.2. If Absolute URLs Must Be Accepted

Use a URL parser and **allowlist scheme/origin/path** per operation. Do not merely block `javascript:` with a denylist. A URL can contain userinfo or a spoofed hostname, and may be normalized differently across layers.

**URL validation and header encoding are two independent controls.** An HTTPS URL valid as to host still must not contain raw CR/LF characters; a safely serialized header can still contain an out-of-policy open redirect.

## 13. Content-Disposition: Filenames Are Not Raw Header Sources

A file-download endpoint typically needs the header:

~~~http
Content-Disposition: attachment; filename="report.csv"
~~~

If the client controls the filename and code concatenates manually:

~~~python
# ANTI-PATTERN: manually assembling Content-Disposition from an untrusted name.
response.headers["Content-Disposition"] = (
    'attachment; filename="' + user_filename + '"'
)
~~~

there are at least three problems:

1. **Header injection:** newlines or control characters may reach the header serializer.
2. **Parameter grammar:** quotes, semicolons, slashes, or Unicode may need handling per `Content-Disposition` rules.
3. **Filename safety:** the download name may cause confusion or be misused in subsequent file-saving/writing steps, independent of response splitting.

### 13.1. Use Built-In Download APIs

In Flask, use `send_file` or `send_from_directory` per contract; the download name is passed via a dedicated parameter:

~~~python
from flask import send_file

def download_authorized_report(actor, report_id, repository):
    # Illustrative business interface.
    report = repository.require_authorized_report(actor, report_id)

    return send_file(
        report.server_managed_path,
        as_attachment=True,
        download_name="report.csv",
        mimetype="text/csv",
    )
~~~

The snippet is illustrative: ensure the file path is server-managed, the actual asset is authorized, and the filename is validly defined. For user-chosen filenames, validate **basename, length, control characters, path separators, and extension**, then pass into a library API that supports header formatting.

### 13.2. Unicode Filenames and RFC Formatting

Filenames are not always ASCII. Libraries can use quoting or encoding forms suited to `Content-Disposition`, including the `filename*` extended syntax per relevant standards. Do not "URL-encode the entire header" with `quote` or `encodeURIComponent`; those functions do not make a composite header field valid.

**Do not use HTML escaping** like `&quot;` to handle `Content-Disposition`: a header value is not HTML markup.

## 14. Java Spring: Using a Builder for Content-Disposition

With Spring, use the structured API instead of manually creating a `Content-Disposition` string from a raw filename.

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;

public class DownloadHeaderExample {

    public static ResponseEntity<String> response(String filename) {
        if (filename == null ||
            !filename.matches("[A-Za-z0-9._-]{1,100}") ||
            filename.equals(".") || filename.equals("..")) {
            throw new IllegalArgumentException("Invalid filename");
        }

        ContentDisposition disposition =
            ContentDisposition.attachment()
                .filename(filename, StandardCharsets.UTF_8)
                .build();

        return ResponseEntity.ok()
            .header(HttpHeaders.CONTENT_DISPOSITION,
                    disposition.toString())
            .body("Demo content");
    }
}
~~~

**Notes:**

- This is an example to illustrate using the builder; exact serialization behavior depends on the Spring version.
- In a real application, `ResponseEntity<String>` is only suitable for the illustrative text body. For binary files, use `Resource`, streaming, and an appropriate Content-Type.
- The ASCII regex is **a restricted filename policy for this example**, not a rule for all Vietnamese filenames.
- Filename and resource read permissions are two different things. A syntactically safe filename does not prove the caller may download the file.

### 14.1. Header Builders Do Not Replace Security Policy

If the caller chooses an export report name, determine the extension/MIME type from the real data rather than letting them spoof a dangerous format. The builder protects header syntax; **content, permissions, and purpose** must still be controlled by the application.

## 15. Set-Cookie: Use Cookie APIs Instead of Raw Header Strings

`Set-Cookie` has its own grammar, with attributes like `Path`, `Domain`, `Secure`, `HttpOnly`, and `SameSite`. Never let clients send an entire raw cookie header and place it directly into the response.

~~~javascript
// DO NOT DO THIS: external input dictates the entire Set-Cookie field.
res.setHeader("Set-Cookie", req.query.cookie);
~~~

In Express, use the cookie API with a **fixed cookie name** and a server-generated token value:

~~~javascript
function issueSessionCookie(res, sessionId) {
  // sessionId must come from a trusted session manager.
  res.cookie("__Host-session", sessionId, {
    httpOnly: true,
    secure: true,
    sameSite: "lax",
    path: "/",
  });
}
~~~

This example is for an HTTPS origin supporting the `__Host-` prefix; do not set `Domain` when using this prefix. Configure TLS/trusted proxies, session rotation, expiry, CSRF defenses, and authentication according to the real application.

### 15.1. Do Not Treat Cookie Encoding as Authentication

Even when the framework encodes a cookie value validly, an unsigned/unsecured or client-chosen session value can still create session flaws. **Cookie serialization** and **session integrity** are two separate boundaries.

### 15.2. Multiple Set-Cookie Fields

`Set-Cookie` generally must be emitted as multiple separate fields when there are multiple cookies, rather than arbitrarily folded into a comma-separated string. Let the cookie API/framework handle this rule; do not manually manipulate CRLF to add a second cookie.

## 16. Headers with Special Semantics Should Not Accept Raw Input

### 16.1. Content-Type

Do not let users pick an arbitrary MIME string and place it directly into `Content-Type`. If an endpoint supports JSON or CSV, accept an enum:

~~~javascript
const EXPORT_CONTENT_TYPES = Object.freeze({
  json: "application/json; charset=utf-8",
  csv: "text/csv; charset=utf-8",
});

function contentTypeFor(format) {
  if (typeof format !== "string" ||
      !Object.prototype.hasOwnProperty.call(
        EXPORT_CONTENT_TYPES, format
      )) {
    throw new Error("Unsupported format");
  }
  return EXPORT_CONTENT_TYPES[format];
}
~~~

The MIME value is chosen by the server and must match the **actual body**, not merely avoid CRLF.

### 16.2. Cache-Control and Vary

Do not let clients decide raw `Cache-Control` or `Vary` via a free-form string. Cache policy determines whether responses can be stored/shared across users. For sensitive data, caching policies must be decided by the server based on authentication, resource type, and CDN config.

`Vary` also affects the cache key. A cache configuration flaw can cause **user data leakage** even without response splitting.

### 16.3. CORS Headers

Do not automatically reflect every `Origin` into `Access-Control-Allow-Origin`. CORS needs an **origin allowlist**, credential controls, and consistency across proxies/caches. Even when the runtime blocks newlines, an overly broad CORS policy remains an independent flaw.

### 16.4. Content-Security-Policy

CSP is a security header. Do not allow a request or low-privilege CMS record to dictate the entire policy string returned to browsers. Select from **server-approved policy templates**, using proper nonces/hashes if the application requires them.

### 16.5. Content-Length, Transfer-Encoding, and Hop-by-Hop Fields

Fields affecting **message framing/connection** must be managed by the HTTP server/runtime. Do not allow external input to alter them. When proxies translate HTTP versions or stream, manually manipulating these fields can cause parser disagreement.

**Response splitting and request smuggling may both involve message framing, yet they are two distinct flaw classes and processing paths.**

## 17. Input Decoding: Validate the Final Value Actually Used

A piece of data may pass through multiple steps:

~~~text
Raw HTTP request bytes
  -> URL percent-decoding
  -> Query parser / form parser
  -> JSON parsing / Unicode handling
  -> Business normalization
  -> Header value validation
  -> Framework response API
  -> HTTP serialization
~~~

For example, the string `%0D%0A` is how CRLF is percent-encoded in certain URL contexts. If the framework decodes it into CR/LF before the application reads `request.args`, the validator must check the **parsed value** rather than only the initial raw URL.

### 17.1. Do Not Validate First and Decode Afterward

Wrong order:

~~~text
1. Reject literal "\r\n" in the raw query string.
2. Decode percent escapes in another helper.
3. Pass the decoded result into the response header.
~~~

If a value is transformed after validation, the earlier check may not apply to the **actual value reaching the sink**. Normalize/decode **according to a clear contract**, then validate the exact value used. Avoid double-decoding or inconsistent multi-layer processing.

### 17.2. Unicode and Line-Break Characters

Besides ASCII CR/LF, text can contain Unicode line separators like U+2028/U+2029. In the HTTP/1.x protocol, they **are not automatically equivalent to CRLF bytes**; impact depends on encoding/parser. However, if data passes through a component that normalizes/converts line endings or is logged and re-read, they can take on different meanings.

A practical policy should define the **wire representation and header field grammar**, rather than arbitrarily blocking Unicode with an ungrounded denylist. For custom IDs like `X-Request-Reference`, an explicit ASCII allowlist is best.

### 17.3. Do Not HTML-Escape CRLF

`html.escape` or an HTML attribute encoder is solely for **HTML output**. HTTP headers are not decoded as HTML by an HTTP parser; replacing characters with `&amp;` or `&quot;` is not a header injection fix. Likewise, do not URL-encode an entire header field and assume browsers understand it properly.

## 18. Legacy Header Folding and Parser Inconsistency

Some historical format/header parsers accepted **line folding** (obs-fold), where a subsequent line starting with whitespace could be treated as a continuation of the value. Modern HTTP specs restrict or forbid generating obs-fold in new messages; parsers may handle legacy forms differently.

This matters because:

- One component may **reject** a header containing a newline.
- Another may **normalize** it to a space.
- A weak parser may interpret it as a new field.
- Proxies and backends may arrive at different interpretations.

**Never self-implement "allow CRLF if followed by a space"** to accommodate user data. For modern applications, using header APIs and rejecting line breaks incompatible with the field contract is much simpler.

## 19. Response Splitting and Cache Poisoning

Some systems include a **shared cache**, such as a reverse proxy or CDN. When cache and origin disagree on headers, response boundaries, or cache keys, the result can be a cached response that does not correspond to the expected request or user.

### 19.1. Risk Model

~~~text
Client request
     |
     v
Edge cache / reverse proxy
     |
     v
Backend creates response with input-dependent header
     |
     v
Proxy receives, parses, and decides whether to cache
     |
     v
Client receives cached response
~~~

If input controls a response header and a component accepts/interprets it in an unintended way, the cache can be affected. Still, **not every header injection causes cache poisoning**. You must check:

- What does the cache key include (URL, host, method, query, which headers)?
- Is the response cacheable?
- Does it contain per-session/tenant data?
- Does the proxy normalize/reject unusual headers?
- Are HTTP version/framing consistent?
- Does the browser/client accept that response?

### 19.2. Additional Defenses

- Do not let input decide `Cache-Control`, `Vary`, or raw response framing.
- For private data, use appropriate cache policies such as `private`/`no-store` when needed.
- Test through the **exact proxy/CDN config** in a test environment.
- Configure exact cache keys and never cache User A's response for User B.
- Regularly update HTTP servers/proxies and patch known parser discrepancies.

## 20. Distinguishing Response Splitting, Request Smuggling, and Log Injection

These three issues can all involve message delimiters/formatting, yet **they are not identical**.

| Issue | Primary Boundary | Model Example |
| --- | --- | --- |
| **Response splitting** | HTTP response structure | Untrusted value affects header/response framing |
| **HTTP request smuggling** | Hops' parsers interpret request framing differently | Front-end and back-end disagree on request boundaries |
| **Log injection / log forging** | Data entering a log format | Raw newline creates a forged log line |
| **Header injection** | Header name/value | Input causes an unintended field to appear |
| **Open redirect** | URL in `Location` | Valid URL leading outside policy |
| **Reflected XSS** | HTML/JS output | Input interpreted by browser as markup/script |

Multiple flaws can exist along the **same data flow**, yet each sink requires its own control. For instance, blocking newlines in `Location` does not stop an HTTPS open redirect to the wrong host; HTML-encoding the body does not stop header response splitting.

### 20.1. Logs Must Also Be Handled

If entire inputs containing CRLF are logged as raw text, the sender can corrupt logs. Use structured logging, escape control characters when rendering logs, attach a server-controlled request ID, and limit lengths. This strengthens investigation capability; it does not replace header validation.

## 21. Unit Tests: Rejecting CR/LF and Out-of-Contract Input

For a custom header containing a request reference ID, tests can use the Node.js test runner **without needing to craft an actual malformed HTTP response**.

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

function validateReferenceId(value) {
  if (typeof value !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(value)) {
    throw new Error("Invalid reference ID");
  }
  return value;
}

test("accepts a valid ASCII reference", () => {
  assert.equal(validateReferenceId("req_2026-11"), "req_2026-11");
});

test("rejects CRLF-shaped header input", () => {
  assert.throws(() => validateReferenceId(
    "req123\r\nX-Demo: one"
  ));
});

test("rejects lone CR and lone LF", () => {
  assert.throws(() => validateReferenceId("req123\r"));
  assert.throws(() => validateReferenceId("req123\n"));
});

test("rejects control characters and whitespace", () => {
  assert.throws(() => validateReferenceId("req\u0000one"));
  assert.throws(() => validateReferenceId("req\tone"));
  assert.throws(() => validateReferenceId("req one"));
});

test("rejects non-string, empty and oversized values", () => {
  for (const input of [
    null, 42, [], {}, "", "a".repeat(65)
  ]) {
    assert.throws(() => validateReferenceId(input));
  }
});
~~~

These assertions verify the **schema of the reference ID**. They do not by themselves prove that the application's `Location`, `Set-Cookie`, or `Content-Disposition` are built safely.

### 21.1. Why Test Lone CR and LF Separately?

An implementation checking only for the `\r\n` pair can miss a lone LF. A subsequent parser or proxy might treat the value differently from the current runtime. When a field needs no control characters, it is best to reject all out-of-allowlist values right at the boundary.

### 21.2. Do Not "Fix" Failing Tests by Stripping Characters

A test expecting rejection checks the **API contract**. If you change the function to `value.replace(...)`, the test might run differently or mask semantics, losing the ability to detect anomalous input and causing collisions.

## 22. Flask Integration Tests: An Input Must Not Create a New Header

Example using the Flask test client with the `/preview` endpoint from Section 11:

~~~python
def test_valid_reference_header(app):
    client = app.test_client()
    response = client.get(
        "/preview",
        query_string={"ref": "req_123"},
    )
    assert response.status_code == 200
    assert response.headers["X-Request-Reference"] == "req_123"

def test_crlf_is_rejected_before_header_creation(app):
    client = app.test_client()
    response = client.get(
        "/preview",
        query_string={"ref": "req\r\nX-Demo: one"},
    )

    assert response.status_code == 400
    assert "X-Demo" not in response.headers
    assert "X-Request-Reference" not in response.headers

def test_lone_line_breaks_are_rejected(app):
    client = app.test_client()
    for value in ("req\nextra", "req\rextra"):
        response = client.get(
            "/preview",
            query_string={"ref": value},
        )
        assert response.status_code == 400
~~~

`app` in the test is a pytest fixture providing the Flask app, or can be imported from the implemented module; this is a **test template to integrate**, not a test command executed while authoring this lesson.

This test checks:

- Invalid input is rejected before creating a custom header.
- The harmless synthetic header does not appear in the response.
- Controlled error status code.
- Lone CR/LF are also rejected.

### 22.1. Test Real Endpoints, Not Just Helpers

A unit test for `validate_reference_id` may pass while another endpoint still uses `request.args["name"]` directly in `Location` or `Content-Disposition`. List **all response header sinks** in the product and test where input actually flows.

## 23. Testing Through Reverse Proxies and HTTP Versions

A test calling the Flask/Node server directly may not observe real production behavior. A real system may involve:

- Clients connecting via HTTP/2 or HTTP/3 to a CDN.
- The CDN translating to HTTP/1.1 toward a load balancer.
- The load balancer forwarding to the web server/application.
- The application returning headers via the framework.
- The proxy adding/removing headers before sending to the client.

### 23.1. End-to-End Test Matrix

| Scenario | What to Verify |
| --- | --- |
| Input containing `\r\n` | Rejected; no unexpected header created |
| Input containing lone `\r` | Rejected per schema |
| Input containing lone `\n` | Rejected per schema |
| Input `%0D%0A` in query | Consistent decode/validation; no extra header appears |
| Unicode/line separators | Handled per contract; no unexpected normalization |
| Filename with quote/semicolon | `Content-Disposition` builder creates no unintended parameters |
| `Location` receives unknown route key | Does not redirect to out-of-allowlist URL |
| Cookie containing unusual data | Cookie API rejects/encodes properly without weakening protection |
| Very long header ID | Early validation; no unexpected 431/502 |
| Browser ↔ CDN HTTP/2 | No malformed headers or response confusion |
| CDN ↔ upstream HTTP/1.1 | Serialization prevents CRLF from entering header block |
| Shared cache | Does not cache private responses of another tenant |
| Duplicate headers | Cache/security policies not altered unintentionally |
| Header fallback/exception | Does not leak stack traces or raw input |
| Proxy upgrades | Regression tests continue to pass after HTTP stack changes |

### 23.2. Where to Observe?

When testing in an authorized environment, observe via:

- Framework response object, headers, and status.
- Raw HTTP response in a **test environment** if verifying HTTP/1.x serialization.
- Sanitized proxy/CDN logs containing no secrets.
- Cache hit/miss and policy for private content.
- Browser/client receiving the proper Content-Type and body.

There is no need to craft a destructive response or attack a real cache; harmless CRLF inputs and assertions on the header set suffice for regression testing defensive mechanisms.

## 24. Case Study: CSV Report Download and Post-Export Redirect

A multi-tenant application supports CSV downloads. The client sends:

~~~json
{
  "report_id": "rpt_123",
  "download_name": "sales-2026.csv",
  "return_to": "reports"
}
~~~

### 24.1. Flawed Design

Backend:

~~~python
# ANTI-PATTERN: multiple client values enter protocol metadata.
response.headers["Content-Disposition"] = (
    'attachment; filename="' + data["download_name"] + '"'
)
response.headers["X-Report-Reference"] = data["report_id"]

# Another endpoint:
response.headers["Location"] = data["return_to"]
~~~

Issues may include:

- `download_name` is concatenated raw into a header with parameter syntax.
- Unvalidated `report_id` could contain newlines or out-of-schema values.
- `return_to` may not be a valid URL/route.
- If the report is fetched by `report_id` without verifying the tenant, it may suffer from **broken object-level authorization**.
- If the response has private content and is cached improperly, data could leak across users.

### 24.2. Safer Design

1. **Authenticate actor and tenant** from a protected session.
2. **Look up the report** by ID and actor permissions; never accept an arbitrary file path.
3. **Select download name** from trusted metadata or strictly validate the basename.
4. **Use the framework's download API** to build `Content-Disposition` with proper grammar.
5. **Select redirect from an enum** (`reports`, `home`); avoid raw URLs if unnecessary.
6. **Fixed header names and cache policies** managed by code.
7. **Check CSV output separately** (spreadsheet formulas, cell escaping, sensitive data).
8. **Enforce resource limits** when exporting reports; log minimally.
9. **Test** CRLF, quotes, Unicode filenames, cross-tenant access, and caching.

### 24.3. Application-Level Code Model

~~~python
def export_report(actor, report_id, repository):
    # Hypothetical interface, must enforce permission/tenant checks.
    report = repository.require_authorized(actor, report_id)

    # Server-selected filename; framework handles header formatting.
    return send_file(
        report.server_managed_csv_path,
        as_attachment=True,
        download_name="report.csv",
        mimetype="text/csv",
        max_age=0,
    )
~~~

`send_file` is an illustrative Flask API. You must control file sources, cache/proxy policies, response headers, streaming, content encoding, and permissions in each real system. Do not assume `max_age=0` always equals `Cache-Control: no-store`; if data must not be cached, **configure appropriate cache directives** explicitly.

## 25. Common Misconceptions

**"Just HTML-escape to prevent response splitting."** No. An HTTP header parser is not an HTML parser; header APIs and field-specific validation are required.

**"Replacing `\r\n` with an empty string is enough."** No. Lone CR/LF, multiple decoding layers, and header-specific semantics may exist. If the schema forbids control characters, reject them.

**"Using framework `setHeader` is 100% safe."** The framework may stop newlines, yet a syntactically valid header value can still cause open redirect, broken CORS, cache leaks, or unintended `Content-Disposition` semantics.

**"HTTP/2 doesn't use CRLF so header injection is impossible."** Incorrect. Header semantics still have constraints, and proxy downgrades to HTTP/1.1 or parser differences may exist.

**"Injecting an `X-Demo` header guarantees two responses can be created."** No. That is a sign of header injection, not sufficient proof of message-framing response splitting.

**"Values from the DB are already controlled."** No. Stored data can still be untrusted when entering an HTTP header sink.

**"`Location` is valid because line breaks were encoded."** No. You still must prevent open redirects or navigation to out-of-policy origins/paths.

**"The filename was HTML-sanitized so it's safe in `Content-Disposition`."** No. Filename formatting in headers follows a different grammar than HTML; use a dedicated builder.

**"A header name is just text."** No. Header names are protocol structures and can affect privileges/security/caching. Hardcode literal names in code.

**"Because the cookie value is encoded, the session is secure."** No. Token integrity, HttpOnly, Secure, SameSite, expiry, and separate auth/CSRF policies are needed.

**"CSP prevents all CRLF bugs."** CSP is a browser resource-execution protection header; it does not replace serialization/validation of HTTP response headers.

**"Flaws only happen with direct request input."** No. Input can arrive via DBs, queues, webhooks, logs, CSV imports, upstream proxies, or AI-generated text.

**"Seeing the right body in the browser test means response headers are safe."** Insufficient. You must inspect response headers, status, cache/proxy behavior, and framing across multiple HTTP hops.

## 26. Code Review Checklist

1. Does any external data source flow into **HTTP header names/values**, status, `Location`, or `Content-Disposition`?
2. Does any code manually construct **raw HTTP response text** or concatenate header lines with `\r\n`?
3. Are header names completely server-controlled or from a very narrow allowlist?
4. Does every value have a **business/header-grammar schema** and length/byte limits?
5. Are CR, LF, NUL, and disallowed control characters for the field rejected?
6. Does validation run **after all necessary decoding/normalization**, on the exact final value?
7. Is code "stripping/replacing newlines to fix it" instead of rejecting?
8. Does the framework/runtime validate headers, and are validation errors handled cleanly?
9. Does `Location` use a route enum/URL builder and anti-open-redirect policy?
10. Does `Content-Disposition` use a download API/builder, filename/basename policy, and authorization?
11. Does `Set-Cookie` use a cookie API, literal names, session integrity, and security attributes?
12. Does `Content-Type` reflect the real body and come from an approved enum?
13. Are `Cache-Control`/`Vary` decided by the server based on data type/tenant?
14. Can CORS/CSP/security headers be influenced by external input or proxy headers?
15. Are there HTTP/2/HTTP/3 or proxy/CDN-to-HTTP/1.1 translation paths requiring testing?
16. Is the header normalization order consistent across the app server, reverse proxy, and cache?
17. Could a shared cache store private responses or cache under a key missing tenant/user?
18. Are `\r\n`, lone CR/LF, URL-encoded newlines, quotes, Unicode, and oversized values tested?
19. Are actual response headers observed rather than only comparing body strings?
20. Do logs/errors escape control chars and avoid leaking raw tokens/secrets?
21. When data flows onward to HTML, CSV, shell, SQL, or AI tools, is it validated for the new sink?

## 27. Practice Exercises

### Exercise 1 — Identify the Trust Boundary

~~~python
response.headers["X-Preview"] = request.args["message"]
~~~

**Task:** Identify the input source and sink; explain why a multiline note should not reside in a custom header. Propose using a JSON body or a validated reference code.

### Exercise 2 — Header Injection or Response Splitting?

A test passes `"ok\r\nX-Demo: one"` into a header value. The tool observes a new `X-Demo` header on a legacy mock server.

**Task:** State what has been proven and what has **not** been proven regarding creating a second response or cache poisoning. Identify the HTTP/proxy layers needing further testing.

### Exercise 3 — Safe Redirect

An endpoint accepts `return_to` to redirect users after login.

**Task:** Design an allowlist `home`/`orders`/`profile`, use a URL builder to create `Location`, and explain why blocking CRLF does not fix all open redirects.

### Exercise 4 — Unicode File Download

An application supports user-specified Unicode filenames.

**Task:** Use a `Content-Disposition` builder/download API, define basename, extension, and length policies, and explain how to encode the filename per header grammar. Why is HTML escaping not a solution?

### Exercise 5 — Reverse Proxy and Shared Cache

A CDN accepts HTTP/2 from clients, communicates via HTTP/1.1 with the backend, and caches reports.

**Task:** Create a CRLF/header test matrix, check `Cache-Control`/`Vary` and tenant policies, and distinguish response splitting from independent cache-key bugs.

### Exercise 6 — Data Stored in the Database

A CSV import inserts `display_name` into the DB via prepared SQL. A later endpoint reads `display_name` and puts it into `X-Display-Name`.

**Task:** Explain why prepared SQL does not protect the HTTP header sink; redesign the flow if usernames contain newlines or Unicode and do not belong in protocol metadata.

## 28. Summary

**Response splitting** occurs when external data alters how a component interprets **HTTP response boundaries or structure**, typically stemming from placing CR/LF into an HTTP header in an implementation or proxy chain that mishandles it. Distinguish **header injection** from actually splitting boundaries into multiple responses, while accounting for both HTTP/1.x and HTTP/2/3 and protocol translation points.

Core defenses are **never manually concatenating raw HTTP header text**, using maintained response APIs, keeping header names fixed, validating values against **per-field contracts**, rejecting out-of-policy newlines/control characters, and using **URL/cookie/download builders** for `Location`, `Set-Cookie`, and `Content-Disposition`. Alongside this, control caching, CORS/CSP, resource permissions, logs, and all proxy/CDN layers along the transmission path.

Like other injection topics in this module, a string safe in SQL or JSON **is not automatically safe** when it becomes an HTTP header. The fundamental boundary remains: **untrusted data must never become protocol syntax or instructions for another interpreter; every sink must have its own appropriate schema, encoder/API, and authorization**.
