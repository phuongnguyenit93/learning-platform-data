# CRLF Injection: When Newline Data Is Interpreted as Header or Record Syntax

## 1. What is CRLF injection?

**CRLF injection** is a form of injection that occurs when untrusted data containing **Carriage Return (CR)** or **Line Feed (LF)** is placed into a context where these characters act as **line, header field, or record delimiters**. If the data passes through a parser or serializer that does not properly enforce the boundary, the user-supplied string may be interpreted as **protocol syntax**, rather than merely a value.

Two key characters:

- **CR** is `\r`, Unicode code point `U+000D`, byte `0x0D`.
- **LF** is `\n`, Unicode code point `U+000A`, byte `0x0A`.
- **CRLF** is the pair `\r\n`, bytes `0D 0A`, commonly separating lines in text-based protocols.

Example: an application wants to put a display name into a header:

```text
X-Display-Name: Lan
```

If the code builds the HTTP header via string concatenation and allows the display name to be:

```text
Lan\r\nX-Demo-Marker: inserted
```

then an insecure HTTP/1.x processor might see **two header lines**:

```http
X-Display-Name: Lan
X-Demo-Marker: inserted
```

`X-Demo-Marker` is merely a synthetic header used for illustration in a test environment. The security significance does not depend on the header name, but on the fact that **a data value controls header structure**.

In HTTP, this flaw may be called **HTTP header injection**; if it breaks the boundary between headers and body or multiple responses, it can lead to **HTTP response splitting** under suitable conditions. Outside HTTP, injecting line breaks can also affect **email headers, log records, and other text-based protocols**.

**Not every `%0D%0A` string creates a vulnerability.** Most modern web frameworks include protections when setting headers. You must accurately evaluate **source → decode → header-creation API → proxy → client** before determining exploitability.

This lesson belongs to the **Headers and CRLF** chapter of module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. The module introduces vulnerabilities where untrusted data is interpreted as commands, queries, or execution syntax in SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection; defensive techniques include parameterization, output encoding, testing, and context-aware controls. Here, the **sink** is the header/record parser and serialization layers, not a SQL parser or HTML parser.

### Learning Objectives

After this lesson, readers can:

1. Describe the meaning of CR, LF, and CRLF in HTTP/1.x, logs, and email.
2. Distinguish CRLF injection, HTTP header injection, response splitting, open redirect, request smuggling, and log forging.
3. Identify data containing CRLF after URL decoding, JSON decoding, data imports, or database retrieval.
4. Use **header APIs**, redirect/cookie/download builders, and logger serializers instead of concatenating raw protocol text.
5. Apply **per-field validation**, preventing user data from becoming unintended header names, redirect targets, or filename parameters.
6. Inspect the impact of proxies, caches, HTTP/2/3 translation, email senders, and asynchronous workers.
7. Design unit/integration tests for valid data, lone CR/LF, CRLF, percent-encoded values, and second-order sinks.
8. Combine CRLF controls with authorization, resource limits, secret hygiene, and output encoding.

## 2. How Does HTTP/1.x Delimit Headers with CRLF?

A simple HTTP/1.1 response has the structure:

```text
HTTP/1.1 200 OK\r\n
Content-Type: text/plain\r\n
X-Request-ID: req-42\r\n
Content-Length: 2\r\n
\r\n
OK
```

In the representation above, each `\r\n` represents two line-delimiter bytes. A **blank CRLF line** marks the end of the header section and the start of the body. The human-readable display commonly looks like:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
X-Request-ID: req-42
Content-Length: 2

OK
```

The second code block is only for human readability; the wire content must not be assumed to allow arbitrary lone LF in place of CRLF.

If a program builds the response using **raw string concatenation**:

```javascript
// UNSAFE: illustrative anti-pattern example.
const responseText =
  "HTTP/1.1 200 OK\r\n" +
  "X-Label: " + rawLabel + "\r\n" +
  "Content-Type: text/plain\r\n\r\n" +
  "OK";

// Do not write responseText directly to a raw socket.
```

then `rawLabel` sits in a position where `\r\n` characters can become a protocol delimiter. **Data is promoted into syntax** — the shared essence of injection.

### 2.1. Trust Boundary Model

```mermaid
flowchart TD
    A["HTTP request / DB / queue / webhook"] --> B["Parser decodes value"]
    B --> C["Service selects response value"]
    C --> D{"How is the header built?"}
    D -->|"Raw protocol concatenation"| E["CRLF may be interpreted as delimiter"]
    D -->|"Typed header API and field policy"| F["Keeps value in its data role"]
    E --> G["Proxy/cache/client receives response"]
    F --> G
    G --> H["Header/body/cookie/redirect/log"]
```

A well-defended system must identify **where data is passed into a header value**, and **which API or policy guarantees it cannot alter header structure**.

## 3. Terminology: Same Line Break, Different Impacts

| Concept | What Is Controlled | Distinction |
| --- | --- | --- |
| **CRLF injection** | Line or record delimiter of a protocol | General parser-oriented concept |
| **HTTP header injection** | Structure or semantics of HTTP headers | Does not necessarily split the entire response |
| **HTTP response splitting** | Header/body or response boundary | Depends on serializer, proxy, and connection |
| **Log forging** | Log lines/records | May not affect the HTTP response at all |
| **Email header injection** | Email message headers | Follows RFC 5322/MIME, distinct from HTTP |
| **Open redirect** | Navigation target | Can occur without CR/LF |
| **HTTP request smuggling** | HTTP request boundaries across multiple hops | Usually involves framing/parser disagreement |
| **XSS** | HTML/JavaScript/DOM sink | Not identical to adding an HTTP header |
| **BOLA/IDOR** | Object access permissions | A syntactically valid header value does not grant authorization |

For example, a `Location` set via a safe API can still point to an out-of-policy phishing site. That is a **redirect policy flaw**; no CRLF injection is needed. Conversely, a filename containing a newline can cause header serialization errors even though it is not a URL.

## 4. Potential Consequences

### 4.1. Adding or Corrupting Header Fields

A value containing CRLF can cause a vulnerable HTTP/1.x processor to treat the remainder as a new header. That header could affect caching, navigation, cookies, or how the response is interpreted.

Actual impact depends on **where the header is created, whether it is overwritten, whether middleware checks it, whether a proxy normalizes it**, and how the client handles duplicate/malformed fields.

### 4.2. Response Splitting

If a piece of input tricks a parser regarding the **end of headers** or splits multiple responses, the behavior can be more severe than injecting a single ordinary field. However, you cannot conclude response splitting solely from a value containing `\r\n`.

You must prove:
- The sequence actually enters the wire or downstream parser without being rejected.
- It alters message boundaries under the relevant HTTP version.
- Involved parties misinterpret the message in a security-impacting way.
- The outcome goes beyond legitimate framework/application behavior.

### 4.3. Cache Poisoning and Serving Information to the Wrong Recipient

If response metadata is misinterpreted and a cache stores a response under an incorrect key or policy, information can be served to someone else. This scenario **requires real caching conditions**, and is not an inevitable consequence of every CRLF injection.

### 4.4. Log Forging

An input string containing newlines written verbatim into a line-oriented log can make one event appear as multiple records. This misleads investigations, alerts, or log parsers.

### 4.5. Email Header Injection

If a mailer concatenates `Subject`, `To`, or `Cc` using raw strings, newline data can create unintended email fields. Modern mail libraries generally provide safer builders, though **who may receive mail** remains a separate business policy.

## 5. Sources of Data Containing CRLF

Input does not need to contain visible raw CRLF bytes initially. Values may pass through decoding steps:

- Query parameters or form values.
- JSON strings with `\r`, `\n`, or `\u000d`, `\u000a`.
- Multipart upload filenames.
- Request headers sent by clients/proxies.
- Data from CRM/CMS, databases, queues, or webhooks.
- Filenames, usernames, custom messages, redirect URLs.
- CSV/XML import data.
- Untrusted tool results or model-generated text.
- A record stored safely via SQL parameterization and later used as a header.

URL query example:

```text
?label=Lan%0D%0AX-Demo-Marker%3A%20inserted
```

The framework query parser may decode `%0D%0A` into CR + LF characters in the `label` string. If the application inspects the **raw URL** before decoding and then uses the **decoded value** to build a header, validation ran on **a non-equivalent representation**.

### 5.1. Double Encoding

```text
%0D%0A       -- after percent-decoding -> CRLF
%250D%250A   -- after one decode -> %0D%0A
             -- after next decode -> CRLF
```

This does not mean you should "decode repeatedly until no percent signs remain." Instead, define **what each layer decodes** and avoid having a downstream consumer re-decode a value already validated under a different contract.

### 5.2. JSON Escapes and Runtime Characters

In JSON source, `"Lan\u000d\u000aNext"` is a valid representation of a string containing CR and LF after parsing. After the JSON parser runs, the validator must inspect the **actual runtime characters**, not merely scan raw JSON bytes for `\r\n`.

### 5.3. Unicode and Visually Similar Newline Characters

Some Unicode characters affect line breaking or display direction in logs or UIs, but **are not automatically equivalent to CRLF bytes for an HTTP parser**. Define normalization/encoding per format and actual parser; do not assume every Unicode line separator causes HTTP header splitting.

## 6. HTTP/1.x Differs from HTTP/2 and HTTP/3

HTTP/1.x represents header fields as text lines delimited by CRLF. HTTP/2 and HTTP/3 use **different framing and header representations**, rather than transmitting raw HTTP/1.x lines on the wire.

Consequences:

1. A pattern that "injects CRLF as an HTTP/1.1 line" cannot be assumed equivalent over HTTP/2/3.
2. Header names/values still have **validity rules** in modern protocols.
3. A CDN or reverse proxy may **translate HTTP/2/3 on the frontend to HTTP/1.1 on the backend**.
4. An application library may construct text protocols/emails/logs outside HTTP.
5. Protocol translation or differing parsers can introduce specific bugs requiring end-to-end testing.

Thus, claiming "the frontend uses HTTP/2 so CRLF injection cannot happen anywhere" is overly broad. Likewise, do not report "HTTP/2 response splitting" just because a request contains `%0D%0A`: you must prove the **actual parser and impact**.

### 6.1. Do Not Confuse with Request Smuggling

Request smuggling typically involves **disagreement between HTTP components over message boundaries**, such as how `Content-Length`, `Transfer-Encoding`, or HTTP version transitions are interpreted. CRLF can relate to header syntax, but **is not sufficient to describe or prove request smuggling**.

## 7. First Rule: Never Concatenate Raw HTTP Header Strings

Anti-pattern:

```python
# DO NOT DO THIS: building protocol text with untrusted data.
raw = (
    "HTTP/1.1 200 OK\r\n"
    "X-User-Label: " + display_name + "\r\n"
    "Content-Type: text/plain\r\n\r\n"
    "OK"
)
```

Even with an `escape` function, this code forces developers to manually uphold numerous rules for serialization, byte encoding, line termination, header names, and framing.

**Prefer framework response/header APIs**, such as `res.setHeader` (Node.js), `HttpResponse` (Django), `HttpServletResponse.setHeader` (Java), `Response.Headers` (ASP.NET Core), or `http.ResponseWriter.Header()` (Go).

Modern frameworks typically include **header grammar checks**, but these do not replace:
- Field-specific validation.
- Authorization.
- URL/redirect policy.
- Cookie attributes and session policy.
- Filename handling.
- Log/email/queue safety.
- Size and resource limits.
- Proxy translation checks.

### 7.1. Header Names Must Be Decided by the Server

Do not do this:

```javascript
// DO NOT DO THIS: client gets to choose all header names and values.
for (const [name, value] of Object.entries(req.body.headers)) {
  res.setHeader(name, value);
}
```

Even when names/values are syntactically valid, the client can still request changes to `Cache-Control`, `Location`, `Content-Type`, CORS, or cookies in ways the application does not permit. This is **logical header injection** without needing CRLF.

Set **fixed header names** in code or use an explicit allowlist for the exact feature.

## 8. Per-Header Validation, Not a Single Universal Sanitizer

A function like:

```javascript
function removeNewlines(text) {
  return String(text).replace(/[\r\n]/g, "");
}
```

can cause two distinct inputs to collapse into the same value, mask bad data, and **fail to confirm whether semantics remain valid**. For IDs, URLs, tokens, filenames, or signatures, silently deleting characters can alter meaning.

Prefer **rejecting** out-of-contract values rather than trying to repair them.

| Header or Field | Value the App Actually Needs | Protection Approach |
| --- | --- | --- |
| `X-Request-ID` | A short ASCII ID | Regex/typed validator or server-generated ID |
| `Location` | URL per redirect policy | URL parser, origin/path allowlist, redirect API |
| `Set-Cookie` | Typed cookie name/value and attributes | Cookie API, policy attributes |
| `Content-Disposition` | Attachment and filename | Download/`Content-Disposition` builder |
| `Content-Type` | Server-chosen media type | Enum/allowlist; do not accept freely from client |
| `Cache-Control` | Server cache policy | Fixed configuration per route |
| `Access-Control-Allow-Origin` | Origin per CORS policy | Check against trusted origins; do not reflect arbitrarily |
| `X-Debug-Label` | Very narrow metadata, if truly needed | Do not put raw user comments into headers |
| `Server-Timing` | Metrics per specific syntax | Typed builder/values; no free-form text |

### 8.1. Request ID

A pattern `^[A-Za-z0-9_-]{1,64}$` works well to illustrate a request ID. There is no need for an ID to contain spaces, emojis, newlines, JSON, or URLs.

If the ID is only for tracing, **server-side generation** is a simple choice. If accepting an ID from the client, never use it as proof of identity or authorization.

### 8.2. Location

`Location` carries URL semantics, so beyond blocking CRLF it requires:
- Accepting only valid schemes.
- Same-origin/host/path policies per function.
- Rejecting network-path references `//other.example` when only internal redirects are allowed.
- Checking the URI after parser normalization.
- Never using `startsWith("https://trusted.example")` to validate a host.
- Never using a raw client URL string as `Location` without a policy.

**Open redirect can occur completely without CRLF.**

### 8.3. Set-Cookie

Cookies have their own syntax and many security-relevant attributes like `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain`. Do not write `"Set-Cookie: name=" + rawValue`. Use cookie APIs, fixed names, values encoded per library rules, and server-determined options.

Do not let clients choose authentication cookie names or critical attributes.

### 8.4. Content-Disposition

Download filenames may contain quotes, Unicode characters, CR/LF, path separators, or header-invalid characters. Do not interpolate a filename into a raw string:

```text
Content-Disposition: attachment; filename="<raw-filename>"
```

Use a **file response API** or `Content-Disposition` builder supporting `filename`/`filename*` parameters when appropriate, validating control characters and download names. The **display filename** differs from the **storage path**. Use server-issued metadata and check file permissions before streaming.

### 8.5. Content-Type/CORS/Cache-Control

These fields affect browser behavior, permissions, or caching. They must be **selected by the server according to policy**, not copied from a user parameter even if that parameter contains no CRLF.

## 9. Node.js/Express: ID Validation and Header APIs

Example route accepting a request ID and echoing it back:

```javascript
import express from "express";

const app = express();

function parseRequestId(value) {
  if (
    typeof value !== "string" ||
    !/^[A-Za-z0-9_-]{1,64}$/.test(value)
  ) {
    throw new TypeError("Invalid request ID");
  }
  return value;
}

app.get("/status", (req, res) => {
  let id;
  try {
    id = parseRequestId(req.get("X-Request-ID"));
  } catch {
    return res.status(400).json({ error: "Invalid request ID" });
  }

  res.setHeader("X-Request-ID", id);
  res.type("text/plain");
  return res.send("OK");
});
```

Key points:

1. The header name is owned by code.
2. The value is a short ID incapable of containing CR/LF.
3. `res.setHeader` handles serialization.
4. The response body is emitted via the framework API.
5. The ID is not treated as proof that the caller is authenticated.

**Modern Node.js typically rejects header values containing invalid CR/LF**, for instance throwing an error like `ERR_INVALID_CHAR` when setting the header. This is a good defensive layer, but you should not rely solely on exceptions to enforce URL policy, owner authorization, or business rules.

### 9.1. Do Not Swallow Invalid Header Errors and Continue

```javascript
// DO NOT DO THIS.
try {
  res.setHeader("X-Label", rawUserLabel);
} catch {
  // ignored
}
```

A request with an invalid header should receive an explicit contract error or a server-generated fallback **before committing the response**. Do not record the raw multiline input verbatim in error logs.

### 9.2. Internal Redirect via Parser and Allowlist

```javascript
const APP_ORIGIN = "https://app.example.com";

function approvedReturnPath(input) {
  if (
    typeof input !== "string" ||
    input.length > 1024 ||
    /[\r\n]/.test(input)
  ) {
    throw new TypeError("Invalid return URL");
  }

  let url;
  try {
    url = new URL(input, APP_ORIGIN);
  } catch {
    throw new TypeError("Invalid URL");
  }

  const paths = new Set([
    "/dashboard",
    "/profile",
    "/orders",
  ]);

  if (
    url.origin !== APP_ORIGIN ||
    !paths.has(url.pathname)
  ) {
    throw new TypeError("Redirect not allowed");
  }

  return url.pathname + url.search + url.hash;
}

app.get("/complete", (req, res) => {
  let target;
  try {
    target = approvedReturnPath(req.query.next ?? "/dashboard");
  } catch {
    return res.status(400).send("Invalid target");
  }

  return res.redirect(303, target);
});
```

Note: A URL parser may normalize certain characters in raw input. If the contract requires rejecting **any literal CR/LF**, check for them on the query-decoded value **before parsing the URL**, as in the example. If input passes through middleware that performs other decoding, still check at the final boundary.

This is a very narrow redirect policy; production must also verify the target route, authorization, and any subsequent redirect steps.

## 10. Python/Django: Header Assignment and File Responses

Django provides `HttpResponse` for setting headers, and modern versions reject newlines in header values, typically via `BadHeaderError`. Do not take that as license to pass arbitrary untrusted strings straight into headers.

```python
import re
from django.http import HttpResponse, HttpResponseBadRequest

ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")

def status_view(request):
    candidate = request.headers.get("X-Request-ID", "")

    if type(candidate) is not str or ID.fullmatch(candidate) is None:
        return HttpResponseBadRequest("Invalid request ID")

    response = HttpResponse(
        "OK",
        content_type="text/plain; charset=utf-8",
    )
    response["X-Request-ID"] = candidate
    return response
```

`response["X-Request-ID"]` goes through the header API. The regex checks the ID contract, not a general sanitizer configuration.

### 10.1. Download Filename

For file downloads, use `FileResponse` instead of manually writing `Content-Disposition`:

```python
from django.http import FileResponse, Http404

def download_report(request, report_id):
    # Illustrative business function must verify tenant/owner/action.
    report = lookup_authorized_report(request.user, report_id)
    if report is None:
        raise Http404()

    source = open(report.storage_path, "rb")
    return FileResponse(
        source,
        as_attachment=True,
        filename=report.download_name,
    )
```

Use a `filename` provided by the repository/server per policy. **Never use `filename` as the storage path**, and never use `as_attachment=True` as a substitute for authorization.

### 10.2. Django Negative Test

```python
import pytest
from django.http import HttpResponse
from django.core.exceptions import BadHeaderError

def test_newline_is_not_accepted_in_response_header():
    response = HttpResponse("OK")
    with pytest.raises(BadHeaderError):
        response["X-Demo"] = "hello\r\nX-Other: injected"
```

This test depends on the actual framework/version; it verifies **one header assignment path**, and is not sufficient to verify custom raw sockets or proxies.

## 11. Java Servlet and Spring: Typed Response APIs

Jakarta Servlet example:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.regex.Pattern;

public final class StatusHandler {
    private static final Pattern REQUEST_ID =
        Pattern.compile("[A-Za-z0-9_-]{1,64}");

    public void handle(
        HttpServletRequest request,
        HttpServletResponse response
    ) throws IOException {
        String value = request.getHeader("X-Request-ID");

        if (value == null || !REQUEST_ID.matcher(value).matches()) {
            response.sendError(400, "Invalid request ID");
            return;
        }

        response.setHeader("X-Request-ID", value);
        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().write("OK");
    }
}
```

Do not concatenate `"X-Request-ID: " + rawValue + "\r\n"`. Do not assume every servlet container/version behaves identically when given invalid values; test the real adapter.

In Spring MVC, the `ContentDisposition` builder is more appropriate than manually escaping filenames:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;

ContentDisposition disposition =
    ContentDisposition.attachment()
        .filename(approvedFileName, StandardCharsets.UTF_8)
        .build();

HttpHeaders headers = new HttpHeaders();
headers.setContentDisposition(disposition);
```

`approvedFileName` must pass naming policy and data-source checks; the builder does not verify whether the user is permitted to view the file. When Unicode filenames and different Spring versions are involved, test actual serialization/compatibility behavior.

## 12. ASP.NET Core and Go: Same Principles, Different APIs

### 12.1. ASP.NET Core

```csharp
using System.Text.RegularExpressions;
using Microsoft.AspNetCore.Http;

static IResult StatusEndpoint(HttpContext context)
{
    string id = context.Request.Headers["X-Request-ID"].ToString();

    if (!Regex.IsMatch(id, @"\A[A-Za-z0-9_-]{1,64}\z"))
    {
        return Results.BadRequest("Invalid request ID");
    }

    context.Response.Headers["X-Request-ID"] = id;
    return Results.Text("OK", "text/plain");
}
```

If an input header has multiple values, converting `StringValues` to a string may yield a combined representation; reject multiple values if the contract requires exactly one ID. For redirects, cookies, and file responses, prefer helpers provided by ASP.NET Core and verify field-specific policies.

### 12.2. Go `net/http`

```go
package handlers

import (
    "fmt"
    "net/http"
    "regexp"
)

var requestID = regexp.MustCompile("^[A-Za-z0-9_-]{1,64}$")

func Status(w http.ResponseWriter, r *http.Request) {
    value := r.Header.Get("X-Request-ID")
    if !requestID.MatchString(value) {
        http.Error(w, "Invalid request ID", http.StatusBadRequest)
        return
    }

    w.Header().Set("X-Request-ID", value)
    w.Header().Set("Content-Type", "text/plain; charset=utf-8")
    w.WriteHeader(http.StatusOK)
    _, _ = fmt.Fprint(w, "OK")
}
```

This code uses `Header.Set` rather than writing HTTP status/header lines manually. With Go, still test `net/http` behavior on invalid header values and how middleware/proxies interact with them. To set cookies, use `http.SetCookie` with `http.Cookie`; for redirects, use `http.Redirect` after applying a URL policy.

**All examples are scoped:** an ID validation approach cannot simply be reused for URLs, cookies, filenames, or MIME types.

## 13. Email Header Injection

Email headers such as `From`, `To`, `Cc`, and `Subject` also have line-based structure. Concatenating raw email messages is an anti-pattern:

```python
# DO NOT DO THIS: raw email message from input.
raw = (
    "From: noreply@example.com\r\n"
    "To: " + recipient + "\r\n"
    "Subject: " + subject + "\r\n\r\n"
    "Email body"
)
```

A safer approach uses a structured email library:

```python
from email.message import EmailMessage

def build_confirmation(verified_recipient: str, subject: str):
    if (
        type(subject) is not str or
        len(subject) > 160 or
        "\r" in subject or
        "\n" in subject
    ):
        raise ValueError("Invalid subject")

    if (
        type(verified_recipient) is not str or
        "\r" in verified_recipient or
        "\n" in verified_recipient
    ):
        raise ValueError("Invalid recipient")

    message = EmailMessage()
    message["From"] = "noreply@example.com"
    message["To"] = verified_recipient
    message["Subject"] = subject
    message.set_content("Order confirmed.")
    return message
```

`verified_recipient` must be **verified and authorized to receive the information** at the service layer. Do not send financial data to an arbitrary mailbox merely because the address lacks CRLF.

Do not reuse HTML escaping to construct RFC 5322 headers; MIME/email serializers follow their own rules.

## 14. Log Injection / Log Forging

An audit system might record:

```text
2026-11-30T00:00:00Z level=WARN event=login_failed user=alice
```

If the logger concatenates raw user input into the line, CR/LF from input can appear as another line. Consequences include forging event ordering, misleading SIEM field parsers, or causing log amplification.

### 14.1. Structured Logging

Prefer a logger/handler that serializes in a structured format like JSON, with **control characters escaped inside string values**:

```python
import json
import logging

logger = logging.getLogger(__name__)

def log_rejected_login(event_id: str, user_agent: str):
    record = {
        "event": "login_rejected",
        "event_id": event_id,
        "user_agent": user_agent[:512],
    }
    logger.warning(
        "%s",
        json.dumps(
            record,
            ensure_ascii=True,
            separators=(",", ":"),
        ),
    )
```

`json.dumps` ensures newlines in `user_agent` are represented as JSON string data. Verify the **entire logging pipeline**: formatter, collector, SIEM, truncation, metadata fields, and secret redaction.

Structured logging **does not automatically protect sensitive data**: do not log session tokens, cookies, API keys, or unnecessary private request contents.

### 14.2. Legacy Text Sinks Accepting Only One Line

If a system genuinely requires single-line log values, control characters can be rendered in escape notation:

```python
def single_line(value: str, max_chars: int = 256) -> str:
    if type(value) is not str:
        raise TypeError("Text required")

    out = []
    for char in value[:max_chars]:
        if char == "\r":
            out.append("\\r")
        elif char == "\n":
            out.append("\\n")
        elif ord(char) < 0x20 or ord(char) == 0x7F:
            out.append("?")
        else:
            out.append(char)
    return "".join(out)
```

This is a **serializer for log display**, not a function to sanitize all HTTP headers, emails, URLs, or SQL queries. Also consider Unicode bidi/line separators if the log viewer is susceptible to misleading rendering.

## 15. URL Encoding, HTML Encoding, and Header Encoding Are Three Different Things

Do not run `encodeURIComponent` on an arbitrary HTTP header value and declare it safe. That function is for **a URL component**, not the grammar of `Set-Cookie`, `Content-Disposition`, or `X-Request-ID`.

Similarly:
- **HTML escaping** protects values entering HTML source.
- **URL component percent-encoding** preserves `&`/`?`/`#` inside URL data.
- **Header builders/field validation** keep values inside HTTP header grammar.
- **JSON encoding** keeps data inside JSON strings.
- **Email MIME encoding** handles email message headers/bodies.
- **Log serializers** preserve record boundaries.

**Data safe for one sink can still be dangerous for the next sink.** An HTML-escaped field is not automatically a valid request ID; a properly encoded URL does not prove it belongs to an allowed origin.

## 16. Header Values with Control Characters and Backward Compatibility

HTTP field values follow specific syntactic rules; CR/LF are not arbitrary data allowed in value positions. Legacy HTTP had forms of **folded header lines (obs-fold)**, but backward compatibility is not a reason to let clients put multiline values into a field.

Avoid building policies such as:
- "Allow CRLF if followed by a space or tab."
- "Only block `\r\n` but allow lone LF."
- "Only block `%0d%0a` in the raw request URI."
- "If invalid, strip newlines and try sending the header anyway."
- "Adding quotes around input will fix HTTP grammar."

Define a **short, explicit schema**. For fields that must be IDs, accept only IDs. For filenames/URLs, use specialized serializers.

### 16.1. Controlling Header Sizes

A value can lack CRLF yet still be megabytes long or generate many duplicate fields, leading to proxy errors, memory/log growth, and DoS. Depending on the endpoint:
- Limit request header count/byte size.
- Limit response metadata/filename/redirect URL sizes.
- Do not reflect unnecessary headers.
- Limit cookie counts.
- Distinguish HTTP header errors from business errors in telemetry.
- Enforce quotas/throttling for repeatedly failing requests.

**Blocking CRLF is only one part of header security and availability.**

## 17. Second-Order CRLF Injection: Stored Data Is Still Untrusted

Example:

```text
Step 1: User creates a report name in a form.
Step 2: Backend stores it via prepared statement in the database.
Step 3: Background worker reads the report name.
Step 4: Worker builds a download file or email from that name.
Step 5: The name is placed into Content-Disposition/Subject/log.
```

Storing via SQL parameterization prevents SQL injection at step 2, **not turning the report name into a valid HTTP/email header** at step 5.

Defenses:
- Define a metadata schema at data entry.
- Never assume data from DB/queue/CMS automatically becomes trusted.
- Apply validation/serialization **at the final sink**.
- Use a consistent builder across all web/worker endpoints.
- Test filenames, Unicode, newlines, and legacy stored data.
- Check preview/email/PDF/render paths, each of which has its own serializer.
- Avoid logging the entire input when rejected.

## 18. Proxy/CDN, Caching, and Protocol Translation

A response often travels through:

```mermaid
flowchart LR
    A["Client"] --> B["CDN/WAF"]
    B --> C["Reverse proxy"]
    C --> D["Application server"]
    D --> E["Header builder"]
    E --> C
    C --> B
    B --> A
    F["Log/APM"] --- C
    F --- D
```

Questions to answer:
1. Does the client use HTTP/1.1, HTTP/2, or HTTP/3?
2. Which version does the CDN/proxy use when calling the backend?
3. Are header names/values re-encoded or normalized?
4. Does the proxy accept, merge, or reject duplicate/malformed fields?
5. Does the application create files/redirects/cookies via the right APIs?
6. Does the CDN cache responses containing private data or `Set-Cookie`?
7. Do logs store raw values from clients or responses?
8. If middleware modifies headers after validation, does the policy still hold?

A test run only against the local framework cannot prove safety across the entire production path. At the same time, do not assume every reverse proxy is susceptible to response splitting; test actual behavior.

## 19. CRLF Injection Does Not Replace Authorization Checks

A valid request ID does not prove a user is authenticated. A valid `/orders/O-123` URL does not grant permission to read that order. A filename with proper header escaping does not permit downloading another tenant's file.

**Subject/action/resource/tenant authorization** is required:
- Who has permission to request the download?
- Which files belong to the user/tenant?
- Who is allowed to receive the email?
- Who has permission to set redirect targets or change cookies?
- Which data is allowed to be cached?
- What security attributes do cookies/sessions have?
- Are any secrets unnecessarily placed in URLs/headers/logs?

A header injection flaw fixed while the feature still sends private data to the wrong recipient is **not secure overall**.

## 20. Testing: Unit Tests for Value Schemas

### 20.1. Node.js

```javascript
import test from "node:test";
import assert from "node:assert/strict";

function parseRequestId(value) {
  if (
    typeof value !== "string" ||
    !/^[A-Za-z0-9_-]{1,64}$/.test(value)
  ) {
    throw new TypeError("Invalid request ID");
  }
  return value;
}

test("accepted IDs", () => {
  assert.equal(parseRequestId("req-42"), "req-42");
  assert.equal(parseRequestId("abc_123"), "abc_123");
});

test("rejects newline and non-ID syntax", () => {
  const bad = [
    "req\r\nX-Demo: added",
    "req\nnext",
    "req\rnext",
    "req%0D%0AX-Demo",
    "",
    "with space",
    "a".repeat(65),
    null,
    ["req-42"],
  ];
  for (const value of bad) {
    assert.throws(() => parseRequestId(value), TypeError);
  }
});
```

This test protects the contract of **one header value type**. It does not prove `Location` or `Content-Disposition` are safe: each header needs tests for its own grammar.

### 20.2. Django

```python
import re
import pytest

ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")

def is_valid_request_id(value):
    return (
        type(value) is str and
        ID_PATTERN.fullmatch(value) is not None
    )

@pytest.mark.parametrize("value", [
    "req\r\nX-Demo: added",
    "req\nnext",
    "req\rnext",
    "req%0D%0A",
    "a" * 65,
    "",
    None,
])
def test_invalid_request_ids(value):
    assert not is_valid_request_id(value)
```

### 20.3. Django Header Guard

```python
import pytest
from django.http import HttpResponse
from django.core.exceptions import BadHeaderError

def test_header_api_rejects_crlf():
    response = HttpResponse("OK")
    with pytest.raises(BadHeaderError):
        response["X-Demo"] = "hello\r\nX-Other: added"
```

Specific exceptions may vary by framework/version; tests must verify **on the deployed version**. If a framework rejects every header due to misconfiguration and a test catches a generic exception, a broken configuration could slip through; always include **positive tests** with valid values.

## 21. Test Matrix by Usage Point

| Scenario | Boundary | Expectation |
| --- | --- | --- |
| Short ASCII ID | Custom header | Single field with exact value |
| ID with CRLF | Header value | Rejected |
| ID with lone LF | Header value | Rejected |
| ID with lone CR | Header value | Rejected |
| Query with `%0D%0A` | URL parser → header | Does not create another field |
| Query with `%250D%250A` | Multi-stage decoding | Does not change semantics via repeated decode |
| JSON escape `\u000d\u000a` | JSON parser → header | Rejected on runtime value |
| Input with Unicode line separator | Log/HTTP output | Per-parser policy applied |
| DB data containing newline | Second-order use | Same validation applied |
| Filename with newline | Content-Disposition | Builder handles/rejects |
| Unicode filename | Content-Disposition | Header-compatible encoding |
| Filename with path separator | Download | Does not affect storage path |
| `next=/dashboard` | Redirect | Permitted |
| `next=//outside.example` | Redirect | Rejected under same-origin policy |
| `next=javascript:...` | Redirect | Rejected |
| Client chooses header name | Header map | Disallowed if outside allowlist |
| Cookie value with unusual delimiter | Cookie API | No raw `Set-Cookie` concatenation |
| Local HTTP/1.1 | Serializer | No unintended headers/body added |
| HTTP/2 frontend, HTTP/1.1 backend | Proxy translation | Consistent semantics |
| Duplicate header | Proxy/framework | Clear contract |
| Oversized header | Availability | Size-limited |
| User-Agent with CRLF | Audit log | Does not create forged record |
| Email subject with newline | Email API | Rejected |
| File belonging to another tenant | Authorization | File not streamed |
| Cached response | CDN/cache | Never serves wrong principal's data |
| Library/proxy upgrade | Regression | End-to-end tests re-run |

Tests on **response output** must check header names, counts, values, and semantics; do not assert "no `\r\n` exists anywhere in the entire HTTP/1.1 response" because CRLF is the valid delimiter of a real response.

## 22. Integration Tests: End-to-End Verification Instead of Regex Only

For a real endpoint, test in sequence:

1. **Positive:** normal request returns expected status, body, and headers.
2. **Negative:** URL-decoded values containing CR, LF, or CRLF are rejected or not reflected into headers.
3. **Header count:** no unintended `X-Demo-Marker` field exists.
4. **Boundary:** content body and response framing remain unaltered.
5. **Redirect:** `Location` has only valid destinations; no open redirect.
6. **Download:** compliant `Content-Disposition` with Unicode/quoted/newline filenames and no leaked storage path.
7. **Cookie:** no unexpected cookies; attributes follow policy.
8. **Proxy:** verify HTTP/1.1, HTTP/2/3 routes, and real CDN/gateway/proxy translation.
9. **Logs:** raw multiline input does not create forged events in collector/SIEM.
10. **Email:** subject/recipient cannot be concatenated into unintended headers.
11. **Second-order:** values from database/queue still go through the header builder.
12. **Authorization:** another tenant's data is never served even with completely valid headers.
13. **Quota:** header size, response size, rate limits, and error request counts do not cause DoS.
14. **Regression:** re-run after changing servers, HTTP clients, proxies, loggers, or mail libraries.

Use only synthetic data in authorized environments. CRLF test cases do not require accessing private documents or disrupting a production cache.

## 23. Synthesis Scenario: Report Download System

A dashboard has an API:

```text
GET /reports/R-42/download
```

Users can set a display name for a report. The application needs to return a CSV file with `Content-Disposition` and record an access log.

**Risky design:**

```javascript
// Flawed pseudocode: report name and redirect data concatenated raw.
const headers =
  "Content-Disposition: attachment; filename=\"" +
  report.displayName + "\"\r\n" +
  "Location: " + req.query.returnTo + "\r\n";

rawSocket.write(headers);
```

Flaws:
- The filename becomes part of raw header grammar.
- No encoding for Unicode names or quotes.
- `returnTo` can arbitrarily change the redirect target.
- A file-download response does not necessarily need `Location`.
- Report permissions and storage directory checks may be missing.
- Logging the report name may contain newlines from the DB.

**Appropriate design:**

```mermaid
flowchart TD
    A["GET /reports/{id}/download"] --> B["Authenticate principal"]
    B --> C["Lookup report + tenant/ACL"]
    C --> D{"Allowed to download?"}
    D -->|"No"| E["403/404 per policy"]
    D -->|"Yes"| F["Select internal storage key"]
    F --> G["Download name with schema/fallback"]
    G --> H["Framework file response API"]
    H --> I["Valid header + file stream"]
    B --> J["Audit event with server-generated ID"]
    J --> K["Structured log without forged CRLF records"]
```

Steps:
1. Authenticate and check download permissions.
2. Look up storage path from repository; never take a raw file path from the query.
3. Determine MIME type from allowed file types, not from user-supplied name.
4. Choose download filename per policy or server-issued name.
5. Use a file response/`Content-Disposition` builder.
6. Never concatenate raw headers; never let input pick header names.
7. If the UI needs to return, handle redirects on a separate route with an origin/path allowlist.
8. Record structured audits; do not log raw multiline metadata.
9. Prevent caches from serving private files to others.
10. Test CR/LF, Unicode, quotes, path separators, storage ownership, and proxies.

**CRLF injection is only one boundary.** If the file response is syntactically valid yet a user can still download someone else's report, authorization is still broken.

## 24. Anti-Patterns and Alternatives

| Anti-pattern | Why Is It Wrong? | Replace With |
| --- | --- | --- |
| Manually concatenating raw HTTP responses | CRLF is interpreted as protocol delimiter | Framework header/response APIs |
| Stripping newlines and accepting any string | Changes values, lacks semantics | Reject + field-specific schema |
| Only searching for `%0D%0A` in raw requests | Decoding happens at other layers | Validate parsed value before sink |
| Arbitrarily URL-decoding multiple times | Can change meaning after check | Consistent parse/validate/serialize pipeline |
| HTML-escaping header values | Wrong encoder for context | Header-specific builder |
| `encodeURIComponent` for every header | URL encoding does not solve cookie/header grammar | Typed header API |
| Manually concatenating `Set-Cookie` | Cookie grammar includes attributes | Cookie builder |
| Manually concatenating filename into `Content-Disposition` | Quotes/Unicode/CRLF are complex | File response builder |
| `Location` from raw client URL | Open redirect | URL parser + origin/path policy |
| Client chooses header names | Syntactically valid headers can still violate privileges | Header-name allowlist |
| Logging raw `User-Agent` directly | Multiline log forging | Structured/single-line logging |
| Manually concatenating RFC 5322 emails | Email has its own line structure | `EmailMessage`/MIME builder |
| Testing only local backend | Proxies have separate parsers | End-to-end integration |
| Thinking HTTP/2 eliminates all header risks | Gateways may translate HTTP versions | Test translation/consumers |
| Treating CRLF as automatic request smuggling | Smuggling requires framing disagreement | Distinguish threat models |
| Reflecting secrets in headers/logs | Encoding is not secret protection | Data minimization |
| Skipping authz because header value is valid | Syntax does not grant permission | Subject/action/resource ACL |

## 25. Code Review Checklist

When reviewing a flow involving headers, email, or logs:

1. **Source:** does the value come from query, JSON, request headers, uploads, DB, queue, or a third party?
2. **Decode:** does validation run on the final string after parsing/normalization?
3. **CR/LF:** are `\r`, `\n`, and out-of-schema control characters controlled?
4. **Header names:** are they fixed or allowlisted?
5. **Header values:** do they have specific types, lengths, charsets, and semantics?
6. **Raw protocol:** is any code concatenating HTTP/1.x lines, SMTP headers, or custom text protocols?
7. **API:** are `setHeader`, cookie builders, redirect APIs, and file response builders used?
8. **Location:** is the URL parsed and checked against scheme/origin/path?
9. **Cookie:** are attributes decided by the server?
10. **Content-Disposition:** are filename, Unicode, quotes, and path separators handled?
11. **Duplicate fields:** how do the framework/proxy handle them?
12. **HTTP versions:** is there HTTP/2/3→HTTP/1.1 translation or another reverse proxy?
13. **Logs:** is there a structured serializer and control over raw line breaks?
14. **Email:** are multiline `Subject`/`To`/`Cc`/`From` prevented and recipients authorized?
15. **Second-order:** is data from DB/queue validated at the point of use?
16. **Authorization:** are syntactically valid IDs and files/routes checked for owner/tenant/role?
17. **Secret hygiene:** are session/API tokens or private info placed into headers/logs?
18. **Limits:** are header counts/sizes and request quotas clear?
19. **Testing:** are there positive/negative tests on real servers and proxies?
20. **Upgrades:** are there regression tests when updating frameworks/loggers/mailers/proxies?

Do not stop at the question "have newlines been stripped?" Answer **which field this value belongs to, which parser processes it next, and who has authority to influence it**.

## 26. Self-Assessment Questions

1. Which bytes correspond to CR, LF, and CRLF?
2. Where does HTTP/1.x use CRLF as a delimiter?
3. After which step can `%0D%0A` become real CRLF?
4. Why can validating the raw query before decoding fail?
5. How does header injection differ from response splitting?
6. Why does HTTP/2 not use raw CRLF headers yet still require proxy translation testing?
7. What vulnerability can `Location` without CRLF still suffer from?
8. Why does a `Content-Disposition` filename need a dedicated builder?
9. How does a download filename differ from a storage path?
10. Why does a request ID need a strict regex rather than stripping CRLF?
11. Why must clients not choose cookies and CORS even with valid header syntax?
12. What difficulties can multiline logs cause for audits?
13. Does structured logging automatically mask tokens/secrets?
14. Why does XML/SQL/HTML escaping not automatically make data safe for HTTP headers?
15. How can header values cause DoS even without containing CRLF?
16. A valid HTTP response contains CRLF, so why is testing "no CRLF in response" flawed?
17. How can a stored report name cause CRLF injection during download?
18. Is CRLF injection always synonymous with request smuggling?
19. In a download route, how do owner/tenant checks relate to header safety?
20. Which layers need testing beyond the web framework?

## 27. Summary

**CRLF injection** occurs when newline characters supplied by an untrusted source become **line, header field, or record delimiters** in a downstream parser. In HTTP/1.x, it can cause header injection, and under specific conditions can lead to response splitting. The same principle of data being interpreted as syntax can affect **email headers and logs**, even though each format has its own rules.

Core defenses consist of **never manually creating raw protocol strings**, using **header/redirect/cookie/download/email APIs**, rejecting values outside **per-field schemas**, validating at the **boundary after data is decoded**, and testing the actual parsers/frameworks/proxies along the production path. Do not use HTML escaping or URL encoding as a generic header encoder.

Finally, **valid header syntax does not replace authorization**. A valid filename can still belong to a document the user is not allowed to download, a valid redirect URL can still point to the wrong origin, and a regex-compliant request ID does not prove identity. Data permissions, cache policy, output encoding, and log hygiene must be combined.

The most important question during review: **"Is there any place where user data containing CR/LF will be interpreted as a *header or record boundary* instead of remaining a *value*, and which API and validation enforce that boundary?"**
