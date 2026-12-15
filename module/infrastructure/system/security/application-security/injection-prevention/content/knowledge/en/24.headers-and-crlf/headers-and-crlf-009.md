# Reject Control Characters: Rejecting Control Characters in HTTP Headers and CRLF

## Learning Objectives

After this lesson, learners can:

1. Explain **control characters**, distinguishing CR (`U+000D`), LF (`U+000A`), NUL, HTAB, DEL, and C0/C1 groups; understand why they are dangerous when an untrusted value is used in HTTP headers.
2. Distinguish **HTTP message framing** from **data values**: CRLF serves to separate header lines in HTTP/1.1, while user content is only permitted as a validated value.
3. Identify paths causing **CRLF injection**, **HTTP response splitting**, header injection, log forging, and potential impacts such as altering response headers or cache behavior.
4. Implement the **reject control characters** strategy at the appropriate boundary, rather than merely deleting characters, replacing with spaces, or escaping only certain marks.
5. Design checks **by field type and context**: header name, header value, redirect target, `Content-Disposition` filename, cookies, custom headers, and data that belongs solely in a JSON body.
6. Distinguish **URL/JSON decoding, Unicode normalization, HTTP/1.1–2–3** layers, and framework/proxy behaviors; never treat `%0d%0a` or `\\r\\n` strings as CRLF before actual decoding.
7. Write unit/integration tests proving invalid input **is rejected before setting headers**, creates no extra headers, and leaves HTTP response structure unchanged.

This lesson belongs to the **Headers and CRLF** chapter of module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. The module covers injection when untrusted data is interpreted as commands, queries, or execution syntax, including SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection; accompanied by parameterization, output encoding, testing, and context-aware defense techniques. The focus here is the **Reject control characters** principle: if a field is used as a **single-line header value**, data containing out-of-contract control characters must be rejected rather than promoted into protocol structure.

## 1. HTTP Headers and the Boundary Between Values and Protocol Syntax

In HTTP/1.1, a response on the wire can be illustrated as:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
X-Report-Id: report-42

{"ok":true}
~~~

The display above is a **textual illustration**, not directly showing CRLF bytes. On the HTTP/1.x wire, the start-line, field lines, and end-of-header-section boundary use the **CRLF** sequence, bytes `0x0D 0x0A`. The boundary between HTTP headers and body is a blank line per HTTP/1.x framing.

In application code, we typically write:

~~~javascript
res.setHeader("X-Report-Id", reportId);
~~~

`"X-Report-Id"` is the **header name** chosen by source code, while `reportId` is the **value**. Flaws occur when a value containing control characters is handed to a processing layer that can interpret them as **header delimiters** or when the application manually concatenates raw HTTP header lines.

**Invariant:** user-supplied data must never decide where a header line or a new header field starts or ends.

### Layers That Must Be Distinguished

~~~mermaid
flowchart TD
    A["Request, URL, JSON, database, webhook"] --> B["Decode per exact protocol"]
    B --> C["Validate type/format and reject controls"]
    C --> D{"Which header does the value belong to?"}
    D -->|Allowlisted typed value| E["Framework header/cookie/redirect API"]
    D -->|Text-only display| F["JSON/HTML body per context"]
    E --> G["HTTP server serialization"]
    G --> H["HTTP proxy / CDN / client"]
~~~

Users may control **data values**, yet must never control **header syntax** at any layer of the diagram.

## 2. What Are Control Characters?

In ASCII and Unicode character sets, there are characters not used to represent ordinary text, instead serving line, device, formatting, or protocol control.

| Character / Group | Code Point | Meaning | Issue in a Single-Line Header |
|---|---|---|---|
| **CR** | `U+000D` / `0x0D` | Carriage Return, `\\r` | HTTP/1.x line delimiter component |
| **LF** | `U+000A` / `0x0A` | Line Feed, `\\n` | Line delimiter component; can affect parsers |
| **NUL** | `U+0000` | Null | Can cause truncation/discrepancies across layers |
| **HTAB** | `U+0009` / `\\t` | Horizontal Tab | Valid in some HTTP syntax, yet usually violates app value contracts |
| **VT** | `U+000B` | Vertical Tab | Control character outside ordinary single-line content |
| **FF** | `U+000C` | Form Feed | Can cause parsing/log/display discrepancies |
| **DEL** | `U+007F` | Delete | Non-printable character |
| **C0** | `U+0000–U+001F` | First 32 control characters | Mostly invalid for a user-supplied label/header field |
| **C1** | `U+0080–U+009F` | Unicode C1 control group | Can confuse display/processing paths; app policy typically rejects |
| **LS/PS** | `U+2028` / `U+2029` | Unicode Line/Paragraph Separator | Not CR/LF, yet consider rejecting if contract requires a single line |

### Rule of This Lesson

For a **user-influenced single-line header value**, this lesson uses a policy **stricter than HTTP's minimum**:

~~~text
Reject: U+0000–U+001F, U+007F–U+009F,
        and U+2028/U+2029 if the contract requires a single line.
~~~

This is an **application input policy**, not a claim that every code point above is forbidden by HTTP RFCs in every position and protocol version.

For example, **HTAB** can be valid in whitespace positions within HTTP field syntax, and **obs-text** plays a compatibility role in HTTP/1.1. However, if an API only allows `reportId`, `locale`, `download filename`, or `theme`, there is no reason for users to embed tabs, NUL, or newlines in that field. A narrow policy reduces parser discrepancies and log forging risk.

## 3. CRLF Injection and HTTP Response Splitting

In HTTP/1.1, a string containing CRLF can mean **ending a field line** if the serialization layer fails to protect input. Suppose an app manually builds a response by concatenating raw strings:

~~~javascript
// WRONG: illustrates a custom HTTP serializer; never use in production.
const responseText =
  "HTTP/1.1 302 Found\r\n" +
  "Location: " + rawNext + "\r\n" +
  "Cache-Control: no-store\r\n" +
  "\r\n";
~~~

If `rawNext` contains actual CR/LF, it can **close the Location line** and open another line in a permissive parser environment. Data is no longer a single URL and alters header structure.

### Non-Destructive Test Value Illustration

~~~text
next = "/dashboard" + CR + LF + "X-Demo-Injected: yes"
~~~

Here `CR + LF` means **two actual control characters**, not the four visible characters `\\r\\n`. In a vulnerable app, this string can cause a new field to appear in the HTTP/1.x response.

**Note:** modern servers/frameworks generally check or block CR/LF in header values. For instance, Node.js `http.ServerResponse.setHeader()` validates and will not simply accept arbitrary strings. Do not infer that the pattern above is exploitable on every server. The lesson is avoiding allowing **lower-level serializers, proxies, or custom code** to interpret control characters as protocol syntax.

### Why Is It Called Response Splitting?

The term **HTTP response splitting** usually describes injection capable of altering HTTP response structure, potentially affecting:

- Response headers such as `Location`, `Set-Cookie`, or cache metadata.
- The boundary between headers and body in certain buggy HTTP/1.x parsers/serializers.
- How proxies, caches, or clients interpret bytes when multiple components parse inconsistently.

Actual impact depends heavily on the **specific stack**, how requests/responses traverse proxies, header validation, normalization, and caching. Do not equate every input containing `\\r\\n` with successful exploitation or with request smuggling.

## 4. Header Injection Differs from Request Smuggling and Open Redirect

Three easily confused concepts:

| Issue | Affected Boundary | Distinction |
|---|---|---|
| **CRLF/header injection** | Data interpreted as header delimiters or syntax | Can add/alter headers if generation/parsing layers are weak |
| **HTTP response splitting** | Response framing or multiple response parts | A potential impact stemming from header injection |
| **HTTP request smuggling** | HTTP parsers disagree on **request** message length/framing | Often involves `Content-Length`, `Transfer-Encoding`, HTTP downgrades; not automatically header injection via `Location` |
| **Open redirect** | App redirects to an unapproved destination | Can exist even if URL lacks CR/LF |
| **Log forging** | Data alters log entry structure | Can use CR/LF without ever entering HTTP headers |

A redirect URL like `https://unapproved.example/` can be an **open redirect** with no control characters. Conversely, a string containing CR/LF that is rejected by the framework will not automatically cause response splitting.

Therefore, two separate policies are needed:

1. **Reject controls** before placing data into a single-line header.
2. **Validate destination/format semantically** per field, e.g., permitting only relative routes or allowlisted hosts.

## 5. Data Sources That Can Lead to Header Sinks

Not only direct query strings create risk. Header fields often pull data from:

- Query parameters `next`, `redirect`, `filename`, `language`.
- JSON request bodies, form fields, multipart filenames.
- Copied or reflected HTTP request headers, such as custom correlation IDs.
- User-created database records: document names, download names, report titles.
- OAuth/SAML/SSO info or callback URLs supplied by config/partners.
- Webhooks and third-party metadata.
- Email subjects/from-names reused in HTTP download headers.
- Values found in logs, caches, queues, or file metadata.
- AI/agent-generated content later used by downstream code as a header or filename.

**Second-order** flaw example:

~~~text
POST /documents
  -> stores document.title = user data
  -> days later GET /documents/{id}/download
  -> Content-Disposition: attachment; filename=" + title
~~~

Even if prepared SQL statements were used when saving, **the `title` value remains untrusted for a header context**. You must re-validate on the download path, use a syntactically proper `Content-Disposition` encoder/API, and protect resource authorization.

## 6. Reject Before Data Reaches the Serializer

**Reject control characters** means refusing a value if it contains out-of-contract control characters, rather than silently fixing it to look valid.

~~~text
raw input
  -> parse per exact protocol
  -> validate type and value after decode
  -> contains control characters? YES => reject
  -> check schema/enum/allowlist/authorization
  -> call framework header-creation API
~~~

Desired behavior on invalid input:

- Return a controlled error, e.g., HTTP `400 Bad Request` for a malformed request parameter.
- Never call `setHeader`, `redirect`, `send_file`, or a generic header writer with invalid data.
- Never convert newline characters into spaces and use them as valid data.
- Never let rejected input fragments appear in other response headers, raw logs, or unencoded error pages.
- Record controlled audits: field name and error reason, without logging raw control chars that could forge logs.

### Why Not Just `replaceAll("\r", "").replaceAll("\n", "")`?

Example:

~~~javascript
// Not the default strategy to use.
const normalized = rawValue
  .replaceAll("\r", "")
  .replaceAll("\n", "");
~~~

**Silently stripping** has drawbacks:

1. Creates a **different** value from the sender's intent, potentially causing business-logic or authorization bugs.
2. Masks invalid-input signals, making regression tests harder to catch issues.
3. Misses NUL, tabs, DEL, C1, or Unicode separators when the app requires single-line input.
4. Easily introduces discrepancies between validation, signing/verification, and usage time.
5. A subsequent decode or normalization step can still generate new control characters.

If business logic genuinely wants to convert **multiline text** into one line (e.g., search result previews), that is an **explicitly contracted transformation** at the data layer. Never use it as an excuse to put arbitrary strings into headers; output after transformation must still validate against header policy.

## 7. Distinguishing Header Names and Header Values

In HTTP, field names have their own **token** syntax, not a free-form Unicode string. Application-decided header names are far safer than letting clients choose them.

~~~javascript
// RIGHT DIRECTION: fixed header name.
response.setHeader("X-Export-Mode", approvedMode);

// RISKY/unnecessary: user chooses header name too.
response.setHeader(request.headerName, request.headerValue);
~~~

Even if `request.headerName` matches valid token syntax, users still must not choose `Set-Cookie`, `Content-Length`, `Transfer-Encoding`, `Location`, or other security headers.

### Policy Proposal

| Field | Rule |
|---|---|
| Header name | **Hardcoded** or exact server-side allowlist |
| Header value | Reject controls + per-field schema |
| Free-form label text | Usually placed in JSON body/HTML text, not custom response headers |
| Redirect target | Pick approved route/URL; do not check only CRLF |
| Download filename | Constrain filename + serialize per `Content-Disposition` |
| Cookie | Use cookie/session API; never concatenate raw `Set-Cookie` |
| Response security headers | Values from trusted config, not from requests |

If a system emits dynamic custom headers from user configuration, it must enforce a **specific header schema**, not merely "no CRLF," because valid syntax does not prove authority to change HTTP behavior.

## 8. HTAB, Obs-Fold, and HTTP Rules to Understand Accurately

Do not teach that **every tab character violates HTTP syntax** in all cases. In HTTP/1.1, `SP` and `HTAB` play roles in optional whitespace (`OWS`) positions. Furthermore, HTTP RFCs describe historical compatibility rules like **obsolete line folding (obs-fold)**, though senders must not emit legacy folded field lines and recipients have rules to handle or reject them per protocol role.

However, when the source is a user-controlled **single-line business value**, a narrow rule applies:

~~~text
reportId       => [A-Za-z0-9_-] and length limit
locale         => approved locale set
exportMode     => one of {"summary", "detail"}
correlationId  => schema-valid UUID/opaque token
filename       => valid filename + RFC-compliant builder
~~~

Under that contract, `HTAB`, CR, LF, and other controls **all violate the contract**, even though some characters are allowed by the HTTP spec in other positions.

### Why Reject Obs-Fold?

Some older proxies/frameworks may treat **CRLF + SP/HTAB** sequences as header continuations, while other parsers treat them as malformed lines. Relying on differing interpretations creates parsing-ambiguity surfaces. For single-line business data, it is best **never to let this sequence reach the HTTP serializer**.

## 9. URL Decoding and JSON Decoding: Check the Value Actually Used

The same character can be represented across encoding layers:

| Representation Source | Visible Data | After Appropriate Parse/Decode |
|---|---|---|
| JSON string | `"a\\r\\nb"` | String with CR + LF |
| URL parameter | `name=a%0D%0Ab` | Can become CR + LF when URL-decoded |
| URL parameter | `name=a%250D%250Ab` | After one decode contains literal `%0D%0A` |
| Raw Unicode string | Code point `U+000A` | Actual LF |
| Literal text | Two chars backslash and `n` | **Not LF** unless an escape-interpretation step runs |

A payload containing `%0D%0A` **is not CRLF** if kept literally as percent, digits, and letters. Similarly, literal visible `\\r\\n` characters are not automatically newlines. Risk lies in the **value after the application/parser actually transforms it**.

### Pipeline Rules

1. Parse URL, JSON, or forms strictly once per standard at the boundary.
2. Validate the **post-parsing value** the application will use.
3. Never decode a second time after validation.
4. Never pass an already-validated string through a utility that unexpectedly turns `%0A`, `\\u000A`, or other escapes into control characters before setting headers.
5. If a contract requires nested URL-encoded payloads, define decoding at the exact layer and **re-validate after every transformation that can alter values**.

A **regex on raw request bytes** cannot determine whether the final string contains control characters. What matters is the data path to the **header-writing sink**.

## 10. Unicode: Check Exact Code Points, Not Just ASCII

A system may accept accented names, emojis, and diverse scripts. **Rejecting control characters** does not mean forbidding all Unicode.

Valid example for a **text field in a JSON body**:

~~~text
Trần Minh Anh
Lịch làm việc – Tháng 12
Báo cáo 🧩
~~~

However, strings used as HTTP headers carry added constraints on **byte representation and field syntax**. In HTTP/1.1, field values are defined at the octet level; `obs-text` does not mean any JavaScript Unicode string can be passed directly through every HTTP library. HTTP/2 and HTTP/3 have different representation mechanisms from HTTP/1.1.

Better decisions:

1. **Never put arbitrary user-visible text into custom headers** when a JSON body works.
2. For fields with Unicode standards like download filenames, use a **builder/encoder matching that field's standard**, never arbitrary raw Unicode.
3. For headers that are opaque IDs, locales, enums, or tokens, define a specific **ASCII allowlist**.
4. If a business contract permits a Unicode header value via an encoding, specify precisely how text turns into bytes and enforce limits after decoding/normalization.
5. When using `String.normalize("NFC")`, validate the final value; if a subsequent transform could introduce forbidden chars, validate after that transform.

### Unicode Line Separators Are Not CRLF

`U+2028` (LINE SEPARATOR) and `U+2029` (PARAGRAPH SEPARATOR) are **not** bytes `0x0D 0x0A`. Do not claim they create HTTP/1.1 header lines by default. Still, for a **single-line business field**, rejecting them is reasonable to prevent multiline content across display/logging systems.

Likewise, C1 code points `U+0080–U+009F` are Unicode control characters; blocking this group in this lesson is a **conservative application rule**, not a mandatory byte list from every HTTP version.

## 11. JavaScript: Explicit Function to Reject Control Characters

The following validation pattern expresses the **application's single-line policy**. It checks type, length, and control characters; it **does not replace per-header schemas**.

~~~javascript
// Strict policy for single-line business data.
const FORBIDDEN_SINGLE_LINE =
  /[\u0000-\u001F\u007F-\u009F\u2028\u2029]/u;

function assertSingleLineValue(value, fieldName, maxLength = 200) {
  if (typeof value !== "string") {
    throw new TypeError(fieldName + " must be a string");
  }
  if (value.length === 0 || value.length > maxLength) {
    throw new RangeError(fieldName + " length is invalid");
  }
  if (FORBIDDEN_SINGLE_LINE.test(value)) {
    throw new TypeError(
      fieldName + " contains control characters"
    );
  }
  return value;
}
~~~

### Why Not Check Only `includes("\\r\\n")`?

Checking only for the CRLF pair misses:

- Lone CR or lone LF.
- NUL, tab, vertical tab, form feed, or DEL.
- Other out-of-schema control code points.
- Cases where data is decoded further downstream.

The regex on the **parsed value** enforces policy here, yet should not be used as a "sanitizer for all header fields." After checking `assertSingleLineValue`, each field still needs a **business allowlist**.

### Header IDs or Enums Need Even Narrower Rules

~~~javascript
const REPORT_ID = /^[A-Za-z0-9_-]{1,48}$/;
const EXPORT_MODES = new Set(["summary", "detail"]);

function parseReportId(raw) {
  assertSingleLineValue(raw, "reportId", 48);
  if (!REPORT_ID.test(raw)) {
    throw new TypeError("Invalid report ID");
  }
  return raw;
}

function parseExportMode(raw) {
  assertSingleLineValue(raw, "exportMode", 16);
  if (!EXPORT_MODES.has(raw)) {
    throw new TypeError("Unsupported export mode");
  }
  return raw;
}
~~~

In this example, the ID regex or enum already excludes CR/LF. `assertSingleLineValue` remains useful as a **shared contract** providing clear error messages, though duplicate checking is not strictly necessary if a narrow schema already suffices. What matters is that **every path calling a header sink is checked**.

## 12. Node.js/Express: Creating Safe Custom Headers

Example endpoint returning a JSON report and an `X-Export-Mode` header from an approved value set:

~~~javascript
import express from "express";

const app = express();
app.use(express.json({ limit: "20kb" }));

app.get("/api/reports/:reportId", async (req, res) => {
  let reportId;
  let exportMode;
  try {
    reportId = parseReportId(req.params.reportId);
    exportMode = parseExportMode(
      req.query.mode === undefined
        ? "summary"
        : req.query.mode
    );
  } catch {
    return res.status(400).json({ error: "Invalid request" });
  }

  // Example: authz must check reportId belongs to user/tenant.
  const report = await loadAuthorizedReport(req, reportId);
  if (!report) {
    return res.status(404).json({ error: "Not found" });
  }

  // Field name decided by application; value is an enum.
  res.setHeader("X-Export-Mode", exportMode);
  res.setHeader("Cache-Control", "private, no-store");
  return res.json({
    id: reportId,
    mode: exportMode,
    data: report
  });
});
~~~

`loadAuthorizedReport` is a hypothetical business function that must verify report and tenant permissions. `parseExportMode` also rejects arrays/objects if the framework parses complex query forms. Never use `String(req.query.mode)` to coerce arbitrary values into seemingly valid strings.

### Can You Rely Solely on Node.js `setHeader`?

Modern Node.js versions validate header names/values; if invalid characters appear, the API can throw. This is a **useful final defense**, yet HTTP-layer exceptions should not serve as business validation:

- Errors may happen **after** service/database operations.
- Another framework/proxy or manual response builder may have different policies.
- Unhandled exceptions can produce HTTP 500 instead of 400.
- A string without controls can still violate field grammar, such as a URL to an external host.

Applications should validate at the appropriate boundary and continue using **framework header APIs**, never constructing HTTP lines manually.

## 13. Redirects: Rejecting CRLF and Checking Navigation Destinations

An endpoint `/continue?next=...` can harbor both issues: header injection if a weak processing layer exists, and **open redirect** if arbitrary URLs are permitted.

Pattern to avoid:

~~~javascript
// WRONG: client dictates the entire redirect target.
res.redirect(req.query.next);
~~~

Even when the framework blocks CR/LF, `next` can still point to an unapproved external destination. If the app only needs to navigate between certain pages, accept a **logical route key**:

~~~javascript
const NEXT_ROUTES = Object.freeze({
  dashboard: "/dashboard",
  reports: "/reports",
  settings: "/settings"
});

function approvedNextRoute(rawNext) {
  if (typeof rawNext !== "string" ||
      !Object.prototype.hasOwnProperty.call(
        NEXT_ROUTES, rawNext
      )) {
    throw new TypeError("Invalid next route");
  }
  return NEXT_ROUTES[rawNext];
}

app.post("/continue", (req, res) => {
  let location;
  try {
    location = approvedNextRoute(req.body?.next);
  } catch {
    return res.status(400).json({ error: "Invalid next" });
  }

  // res.redirect uses an application-owned path.
  return res.redirect(303, location);
});
~~~

In the example, `next` is an enum key. Strings with control characters or out-of-policy URLs have no matching key and are rejected. Route values are **constants**, never concatenated from user input.

If the product must accept customizable URLs, use a `URL` parser, scheme/host/port/path rules, handling of relative or protocol-relative URLs, and check redirect chains/ownership per feature. Checking controls remains necessary, yet **insufficient**.

## 14. Content-Disposition: Filenames Are Data, Not Raw Headers

An attack vector appears when the backend builds download headers:

~~~javascript
// WRONG: fileName comes from user document name and is concatenated into header syntax.
res.setHeader(
  "Content-Disposition",
  'attachment; filename="' + fileName + '"'
);
~~~

Even if Node blocks CR/LF, the filename can contain quotes, backslashes, path separators, or characters incompatible with the `filename` parameter unless serialized properly. A syntactically valid header also does not prevent **dangerous filenames** on the client side.

### Recommended Workflow

1. Client supplies **document ID**; backend checks permissions on the document.
2. Filename comes from schema-checked data, bounded in length, with control characters rejected.
3. Never let raw input dictate the file-reading path; map document ID to a server-managed resource.
4. Use a **`Content-Disposition` library/builder** handling quoted-strings, non-ASCII filename encoding, and field-compliant parameters.
5. Never concatenate header strings with raw input.

Node.js example with the approved and project-installed `content-disposition` library:

~~~javascript
import contentDisposition from "content-disposition";

function buildDownloadDisposition(rawName) {
  if (typeof rawName !== "string") {
    throw new TypeError("Invalid download filename type");
  }
  const name = assertSingleLineValue(
    rawName.normalize("NFC"),
    "downloadName",
    160
  );

  if (
    name === "." ||
    name === ".." ||
    name.includes("/") ||
    name.includes("\\")
  ) {
    throw new TypeError("Invalid download filename");
  }

  // Dedicated library handles Content-Disposition syntax.
  return contentDisposition(name, {
    type: "attachment"
  });
}

// After checking document download permission and filename:
res.setHeader(
  "Content-Disposition",
  buildDownloadDisposition(authorizedDocument.downloadName)
);
~~~

`content-disposition` is an example library name, **not a built-in Node.js module**. Manage versions and read the actual version's documentation. The function checks type before Unicode normalization and re-checks controls on the post-NFC value. An equivalent builder from your framework can be used; output must still pass through `setHeader`/framework APIs and be tested on product-supported browsers.

## 15. Unicode Filenames and RFC Field-Specific Encoding

Some HTTP fields have dedicated encoding rules. With `Content-Disposition`, the `filename*` parameter typically uses an extended value form with UTF-8 charset and percent-encoding per relevant RFCs.

Illustrative example:

~~~http
Content-Disposition: attachment; filename="report.pdf"; filename*=UTF-8''bao-cao.pdf
~~~

In implementation, a Unicode filename may require encoding different from the ASCII fallback; **never apply URL encoding or HTML encoding directly to the entire field** without understanding `Content-Disposition` grammar.

Do not manually build `filename*` using `encodeURIComponent` and consider it complete: some characters left untouched by `encodeURIComponent` have different meanings in extended parameter syntax. Using a standard header builder library reduces quoting, escaping, and browser-compatibility bugs.

### Best Option: Server-Generated Names

If the download name does not need to preserve a user-provided title, a simpler approach is:

~~~javascript
const downloadName = "report-" + parseReportId(reportId) + ".pdf";
res.setHeader(
  "Content-Disposition",
  contentDisposition(downloadName, { type: "attachment" })
);
~~~

The name is built from a safe ASCII ID and a constant suffix. This design has a smaller attack surface than putting arbitrary user filenames into headers.

## 16. Cookies and `Set-Cookie` Require Dedicated APIs

Cookies are not arbitrary header strings. Components like cookie name, value, `Path`, `Domain`, `SameSite`, `Secure`, and `HttpOnly` have distinct syntax and security impacts.

Flawed pattern to avoid:

~~~javascript
// WRONG: unchecked cookie value concatenated into Set-Cookie syntax.
res.setHeader(
  "Set-Cookie",
  "session=" + req.body.session + "; Path=/; HttpOnly"
);
~~~

Instead:

~~~javascript
// Session token must be server-generated, never taken from client.
const sessionToken = createCryptographicallySecureSessionToken();

res.cookie("session", sessionToken, {
  httpOnly: true,
  secure: true,
  sameSite: "lax",
  path: "/"
});
~~~

`createCryptographicallySecureSessionToken` is a hypothetical session-management function, not built into Express. `secure: true` requires proper HTTPS; development environments may need separate config. Cookie APIs handle serialization, yet **authorization/session lifecycle** still requires proper design.

Do not let clients pick cookie names, `Domain`, or security flags from requests without clear requirements and policies. Rejecting controls is a small layer; cookie injection, session fixation, and authority over cookie attributes are separate issues.

## 17. Headers with Complex Structures Need Dedicated Parsers or Builders

A header value is not simply plain text. Examples:

| Header | Meaning / Syntax | Handling Approach |
|---|---|---|
| `Location` | URI reference | Route/URL allowlist and framework redirect API |
| `Content-Disposition` | Disposition type and parameters | Builder with filename encoding |
| `Set-Cookie` | Cookie-pair and attributes | Cookie/session API |
| `Cache-Control` | Directive list | Constants or approved enum |
| `Content-Type` | Media type and parameters | Standard server-selected enum |
| `Access-Control-Allow-Origin` | Origin or wildcard per policy | Explicit CORS middleware/config; never reflect arbitrarily |
| `Content-Security-Policy` | Security directives | Static/server-trusted policy; no raw user text |
| `Vary` | Header field names | List of names decided by code |
| `Retry-After` | Delta seconds or HTTP date | Exact integer/date serialization |
| `X-Correlation-Id` | Opaque ID per contract | UUID/token validation; never reflect arbitrary request text |

A header value **containing no control characters** can still be syntactically malformed or violate configuration policies. For example, an arbitrarily reflected `Access-Control-Allow-Origin` is a **CORS policy** issue, not solved by a CR/LF-blocking regex.

## 18. HTTP/2 and HTTP/3 Do Not Use HTTP/1.1 CRLF Text Framing

HTTP/2 and HTTP/3 transmit header fields via binary/framed representations rather than raw status/header lines separated by CRLF as in HTTP/1.1.

That **does not** mean validation can be skipped:

- Header fields still have valid value/name rules.
- HTTP/2 requires lowercase header names and constrains pseudo-headers; libraries usually manage these.
- A proxy or load balancer can **translate protocols** between HTTP/2/3 and HTTP/1.1 at another hop.
- User data can be used to construct headers at multiple layers whose implementations check differently.
- Newlines in custom business values still violate contracts and can affect downstream logs or consumers.

Thus the **per-application-field reject controls** policy remains valuable even when clients use HTTP/2 or HTTP/3. Do not assume "HTTP/2 has no CRLF so any input is valid."

## 19. Reverse Proxies/CDNs and Layer Discrepancies

A request/response can traverse:

~~~text
Browser
  -> CDN/WAF
  -> reverse proxy
  -> API gateway
  -> application framework
  -> backend service
~~~

Each layer can:

- Normalize headers/whitespace differently.
- Reject, replace, or unify certain characters.
- Decode URLs at different points.
- Reconstruct `Location`, `Set-Cookie`, or cache fields.
- Translate HTTP/2 ↔ HTTP/1.1.
- Add headers via configuration or plugins.

**Never rely on an upstream layer having stripped CRLF** as proof that every internal header-creation point is safe. Values from databases/webhooks might not even pass through the WAF until written into a response.

### Cache Poisoning Does Not Happen Automatically Just Because CRLF Exists

If response splitting or header pollution affects how a shared cache interprets responses, cache-related impacts can arise. However, check the **cache key, caching directives, authentication state, and actual parser**. Do not assume every successful `X-Demo-Injected` leads to cache poisoning.

Prefer maintained framework/proxy versions, never manually concatenate wire-format HTTP responses, and test directly on a pipeline closely matching production.

## 20. Python: Checking Control Characters Before Creating Headers

In Python, a `str` value can contain CR, LF, NUL, C1, or Unicode separator code points. A strict validator for a single-line field:

~~~python
import re

CONTROL_CHAR = re.compile(
    r"[\x00-\x1f\x7f-\x9f\u2028\u2029]"
)
REPORT_ID = re.compile(r"[A-Za-z0-9_-]{1,48}\Z")


def require_single_line(value: str, field: str, limit: int = 200):
    if not isinstance(value, str):
        raise TypeError(f"{field} must be text")
    if not 1 <= len(value) <= limit:
        raise ValueError(f"{field} length is invalid")
    if CONTROL_CHAR.search(value):
        raise ValueError(f"{field} contains control characters")
    return value


def parse_report_id(value: str):
    require_single_line(value, "report_id", 48)
    if not REPORT_ID.fullmatch(value):
        raise ValueError("Invalid report ID")
    return value
~~~

Here `CONTROL_CHAR` describes **this lesson's strict policy**, not a general parser for all HTTP fields. Note `\Z` in Python regex anchors the true end of the string; `fullmatch` already constrains the entire content.

Do not mix Unicode normalization, HTML escaping, or URL decoding into a control-char validator without an explicit contract: each step solves a separate problem.

### Flask: Response Headers as Enums, Not Free-Form Strings

~~~python
from flask import Flask, jsonify, request

app = Flask(__name__)
ALLOWED_MODES = {"summary", "detail"}


@app.get("/reports/<report_id>")
def get_report(report_id):
    try:
        report_id = parse_report_id(report_id)
        raw_mode = request.args.get("mode", "summary")
        mode = require_single_line(raw_mode, "mode", 16)
        if mode not in ALLOWED_MODES:
            raise ValueError("Unknown mode")
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid request"}), 400

    # get_authorized_report is an app-implemented business function.
    report = get_authorized_report(request, report_id)
    if report is None:
        return jsonify({"error": "Not found"}), 404

    response = jsonify({
        "id": report_id,
        "mode": mode,
        "report": report,
    })
    response.headers["X-Export-Mode"] = mode
    response.headers["Cache-Control"] = "private, no-store"
    return response
~~~

`get_authorized_report` must check user/tenant/permissions. Flask/Werkzeug has its own header serialization/validation, yet **application-layer validation** prevents errors from reaching the framework and enforces the exact schema.

### Django

Django may raise `BadHeaderError` if a header value contains CR or LF. That is a useful safety catch, yet **does not replace** type, enum, authorization, and permitted-value checks for each header. Never catch `BadHeaderError` and try to "fix" it by stripping CRLF to continue.

## 21. Python: Downloading Files via Framework APIs Instead of Raw `Content-Disposition`

When returning a document, prefer the framework builder:

~~~python
from pathlib import Path
from flask import send_file


def send_authorized_pdf(user, report_id):
    report_id = parse_report_id(report_id)
    # Function below must return an authorized file belonging to tenant/user.
    allowed_path: Path = resolve_authorized_report_path(
        user, report_id
    )

    # Server-generated name; never accept raw filenames from query.
    safe_name = f"report-{report_id}.pdf"

    return send_file(
        allowed_path,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=safe_name,
    )
~~~

`resolve_authorized_report_path` is a hypothetical function. It must check resource authorization and constrain filesystem paths; **never** concatenate `report_id` directly into an absolute path without a policy.

Flask/Werkzeug's `send_file` manages headers through its defined API instead of developers manually serializing `filename="..."`. For user-supplied filenames, still verify controls, length, filename structure, and business assumptions.

Never use `send_file` to serve an untrusted path simply because the display filename was safely handled for the header.

## 22. Java: Unicode Validators and Typed Header Values

Java 17 example checking control code points before adding a custom response header:

~~~java
public final class HeaderInputPolicy {
    private HeaderInputPolicy() {}

    public static String singleLine(
            String value, String field, int maxChars) {
        if (value == null ||
                value.isEmpty() ||
                value.length() > maxChars) {
            throw new IllegalArgumentException(
                "Invalid " + field + " length"
            );
        }

        for (int offset = 0; offset < value.length();) {
            int cp = value.codePointAt(offset);
            if ((cp <= 0x1F) ||
                    (cp >= 0x7F && cp <= 0x9F) ||
                    cp == 0x2028 ||
                    cp == 0x2029) {
                throw new IllegalArgumentException(
                    "Invalid " + field + " characters"
                );
            }
            offset += Character.charCount(cp);
        }
        return value;
    }

    public static String reportId(String raw) {
        singleLine(raw, "report ID", 48);
        if (!raw.matches("[A-Za-z0-9_-]{1,48}")) {
            throw new IllegalArgumentException(
                "Invalid report ID"
            );
        }
        return raw;
    }
}
~~~

Iterating over **code points** expresses the policy cleanly. Some supplementary Unicode characters are surrogate pairs in UTF-16; this code does not intentionally reject all supplementary characters, since the goal is blocking **control characters**. When a specific header only allows an ASCII ID, the `reportId` regex serves as the restricting layer.

### Spring MVC / ResponseEntity

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;

public class ReportController {
    @GetMapping("/api/reports/{id}/meta")
    public ResponseEntity<String> metadata(
            @PathVariable("id") String id,
            @RequestParam(defaultValue = "summary") String mode) {
        String reportId = HeaderInputPolicy.reportId(id);

        if (!("summary".equals(mode) || "detail".equals(mode))) {
            return ResponseEntity.badRequest()
                .body("Invalid mode");
        }

        // Resource authorization mandatory in service/controller:
        // reportAccess.requireCanRead(currentUser(), reportId);

        HttpHeaders headers = new HttpHeaders();
        headers.set("X-Export-Mode", mode);
        headers.setCacheControl("private, no-store");

        return ResponseEntity.ok()
            .headers(headers)
            .contentType(MediaType.TEXT_PLAIN)
            .body("Report metadata");
    }
}
~~~

This Java snippet illustrates header policy only and requires real **authorization**, mapping validation exceptions to `400` status codes, and verifying the report exists. Never call `HttpHeaders.add(request.getHeaderName(), request.getValue())` with arbitrary names.

### Spring's `Content-Disposition` Builder

In Spring Framework versions supporting the API:

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;

String safeName =
    "report-" + HeaderInputPolicy.reportId(reportId) + ".pdf";

ContentDisposition disposition =
    ContentDisposition.attachment()
        .filename(safeName, StandardCharsets.UTF_8)
        .build();

HttpHeaders headers = new HttpHeaders();
headers.setContentDisposition(disposition);
~~~

This is a builder example, excluding file reading. If the project uses a different Spring version or specialized HTTP clients, test actual APIs and serialization. **Never** concatenate an unchecked filename into `"attachment; filename=..."`.

## 23. Go `net/http`: Validate Before Calling `Header.Set`

In Go, `net/http` has its own header validation and canonicalization rules. Applications should still define an explicit **input policy**:

~~~go
package main

import (
    "errors"
    "net/http"
)

func validSingleLine(s string, maxRunes int) bool {
    if s == "" {
        return false
    }
    count := 0
    for _, r := range s {
        count++
        if count > maxRunes ||
            r <= 0x1F ||
            (r >= 0x7F && r <= 0x9F) ||
            r == 0x2028 || r == 0x2029 {
            return false
        }
    }
    return true
}

func parseMode(raw string) (string, error) {
    if !validSingleLine(raw, 16) ||
        (raw != "summary" && raw != "detail") {
        return "", errors.New("invalid mode")
    }
    return raw, nil
}

func reportHandler(w http.ResponseWriter, r *http.Request) {
    mode := r.URL.Query().Get("mode")
    if mode == "" {
        mode = "summary"
    }

    approved, err := parseMode(mode)
    if err != nil {
        http.Error(w, "Invalid request", http.StatusBadRequest)
        return
    }

    // Check authorization/report ID at the business layer.
    w.Header().Set("X-Export-Mode", approved)
    w.Header().Set("Cache-Control", "private, no-store")
    w.Header().Set("Content-Type", "text/plain; charset=utf-8")
    w.WriteHeader(http.StatusOK)
    _, _ = w.Write([]byte("Report metadata"))
}
~~~

Do not use `w.Header().Set(rawName, rawValue)` for arbitrary client-decided names/values. A Go HTTP server may strip/drop invalid header values when writing to the wire, yet that behavior does not replace the application **rejecting schema-violating input**.

## 24. C#/.NET: Header APIs and Business Field Validation

An ASP.NET Core endpoint can use typed or framework APIs to set headers, yet still needs to parse inputs into enums/IDs first:

~~~csharp
app.MapGet("/api/export-mode", (HttpContext context) =>
{
    string? rawMode =
        context.Request.Query["mode"].ToString();

    if (string.IsNullOrEmpty(rawMode))
    {
        rawMode = "summary";
    }

    if (rawMode != "summary" && rawMode != "detail")
    {
        return Results.BadRequest(
            new { error = "Invalid mode" }
        );
    }

    context.Response.Headers["X-Export-Mode"] = rawMode;
    context.Response.Headers["Cache-Control"] =
        "private, no-store";

    return Results.Ok(new { mode = rawMode });
});
~~~

This example uses an **exact enum**, leaving no path to accept CR/LF or other control chars. Production implementations must pair this with authentication/authorization when endpoints return private data, never assigning `Headers["..."] = requestString` arbitrarily. Exact framework/runtime APIs and validation behavior must still be tested on your deployed version.

## 25. Do Not Put Arbitrary User Text into Response Headers Unnecessarily

An API returning a user's display name may not need a custom header at all:

~~~javascript
// Not recommended when displayName is arbitrary Unicode text:
res.setHeader("X-Display-Name", profile.displayName);
~~~

Use a JSON body instead:

~~~javascript
res.setHeader("Content-Type", "application/json; charset=utf-8");
res.json({
  id: profile.id,
  displayName: profile.displayName
});
~~~

JSON responses have their own serialization and can carry Unicode/newlines per JSON rules. Still, that **does not prevent XSS** if the frontend assigns `displayName` to `innerHTML`; in the UI, use `textContent` or framework escaping.

Placing data into a properly typed body reduces the need for field-specific header encoding and avoids cramming arbitrary text into a single-line transport field.

### If Metadata Must Travel in Headers

Consider an **opaque ID** or schema-bound enum:

~~~text
X-Report-Id: report_42
X-Export-Mode: summary
~~~

Do not try to encode entire usernames containing line breaks into a custom header when the protocol/application contract does not define a safe representation.

## 26. Email Header Injection: Same Principle, Different Protocol

In email, fields like `Subject`, `To`, and `Cc` also have header syntax where newlines play a special role. If an application manually concatenates a user-provided subject/recipient into a raw SMTP message, data can become **email header injection** unless proper APIs are used.

However, HTTP headers and email headers **do not share identical grammar**:

- Email supports folding and encoded-words per mail header RFCs.
- Email addresses must be validated against **mailbox/address grammar**, not merely rejecting CRLF.
- Unicode email subjects must be encoded by a mail library, not an HTTP `Content-Disposition` encoder.
- `From`/`To`/`Bcc` have sender-authority semantics and anti-spoofing policies.

Use an email message/SMTP library with proper builders and boundary validation. Never write `subject.replace("\n", "")` and manually concatenate raw header lines.

The reusable principle is **preventing arbitrary data from controlling header syntax**, while serialization matches the **target protocol**.

## 27. Log Injection and Alerts When Logging Rejected Data

If a request contains CRLF and the application logs it verbatim:

~~~javascript
// WRONG: untrusted value can create forged log lines.
console.warn("Invalid header value: " + rawValue);
~~~

Newline characters in `rawValue` can split a plain-text log record into multiple lines. That is not HTTP response splitting itself, yet it is **log forging/log injection**, causing confusion during investigations.

Appropriate practices:

- Log **structured fields** with a maintained encoder/formatter.
- Record field name, error category, request ID, and verified user/tenant ID.
- Never log raw header values containing secrets, tokens, or personal data.
- If storing the value is mandatory for investigation, represent control code points as **visible escaped text** in an access-restricted log channel.
- Limit log field size and total log volume; an attacker must not generate unbounded logs simply by sending invalid input.

Example:

~~~javascript
logger.warn({
  event: "invalid_header_field",
  field: "reportId",
  reason: "control_character",
  requestId: validatedRequestId
});
~~~

`logger` is a hypothetical structured logging API. A logger that accepts `{key: value}` yet writes unescaped plain-text interpolation at the end can still be flawed; verify the **actual formatter and sink**.

## 28. Control Characters in HTML, CSV, and Bodies: Different Defenses from Headers

Do not **strip all newlines from every user input** just because HTTP headers must be single-line. Fields like `comment.body` or `message.text` may validly contain multiple lines. Distinguish:

| Target Data | Can Newlines Be Valid? | Primary Defense |
|---|---|---|
| ID-style custom header value | No, under strict policy | Reject + regex/enum |
| URL redirect target | No controls; separate URL policy | Route allowlist, URL parser |
| `Content-Disposition` filename | No, plus name/parameter grammar | Reject + header builder |
| JSON body `message` | Possibly, per schema | JSON serializer + DOM text API when displayed |
| HTML text | Possibly | Contextual HTML encoding or `textContent` |
| CSV cell | Possibly, but needs CSV/formula policy | CSV serializer, spreadsheet formula injection defense |
| Plain-text log entry | Usually checked/escaped to stop log forging | Structured logging |
| Email body | Possibly | Mail library, body encoding |
| Email header | Follows separate grammar | Email header builder |

**Never unconditionally impose header rules on every text field.** Good validation is **by type and where data is used**, rather than "banning weird characters" app-wide.

## 29. Node.js Unit Tests: Reject Controls, Preserve Valid Data

The tests below use `node:test` and `node:assert/strict`, assuming `assertSingleLineValue`, `parseReportId`, `parseExportMode`, and `approvedNextRoute` are exported/imported from the application module.

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

// import {
//   assertSingleLineValue,
//   parseReportId,
//   parseExportMode,
//   approvedNextRoute
// } from "./header-input-policy.js";

test("rejects C0, DEL, C1 and Unicode line separators", () => {
  const invalidValues = [
    "a\r\nb",
    "a\rb",
    "a\nb",
    "a\0b",
    "a\tb",
    "a\x0Bb",
    "a\x0Cb",
    "a\x7Fb",
    "a\u0085b",
    "a\u2028b",
    "a\u2029b"
  ];

  for (const value of invalidValues) {
    assert.throws(
      () => assertSingleLineValue(value, "sample", 200),
      /control characters/
    );
  }
});

test("accepts ordinary one-line values without rewriting", () => {
  for (const value of ["report-42", "O'Neil", "Tên báo cáo"]) {
    assert.equal(
      assertSingleLineValue(value, "sample", 200),
      value
    );
  }
});

test("rejects wrong types, empty and excessive length", () => {
  for (const value of [null, undefined, 123, [], {}]) {
    assert.throws(
      () => assertSingleLineValue(value, "sample")
    );
  }
  assert.throws(
    () => assertSingleLineValue("", "sample")
  );
  assert.throws(
    () => assertSingleLineValue("x".repeat(201), "sample")
  );
});

test("report IDs use a stricter ASCII grammar", () => {
  assert.equal(parseReportId("report_42"), "report_42");

  for (const input of [
    "id with spaces",
    "id/../other",
    "%0d%0a",
    "id\r\nX-Demo-Injected: yes",
    "định-danh"
  ]) {
    assert.throws(() => parseReportId(input));
  }
});

test("export mode and route keys are exact allowlists", () => {
  assert.equal(parseExportMode("summary"), "summary");
  assert.equal(parseExportMode("detail"), "detail");
  assert.equal(
    approvedNextRoute("dashboard"), "/dashboard"
  );

  assert.throws(() => parseExportMode("summary\nother"));
  assert.throws(() => parseExportMode("debug"));
  assert.throws(
    () => approvedNextRoute("https://unapproved.invalid/")
  );
  assert.throws(
    () => approvedNextRoute("dashboard\r\nX-Test: yes")
  );
});
~~~

Tests verify **policy on constructed strings**. Never use payloads that steal sessions or affect real resources; use only examples like `X-Demo-Injected` to verify header boundaries.

### Important Note

`assertSingleLineValue("Tên báo cáo")` may **pass** because it is a Unicode string without control chars. That **does not mean** this string can be placed into any raw HTTP header. An ASCII-only custom header needs its own validator; for filenames, use a `Content-Disposition` builder.

## 30. Testing Decoding: Literal Escapes and Control Characters Are Two Different Data Forms

Unit tests must clearly distinguish **pre-decode vs. post-decode values**:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("URL parser decodes percent-encoded CRLF", () => {
  const decoded = new URLSearchParams(
    "name=a%0D%0Ab"
  ).get("name");

  assert.equal(decoded, "a\r\nb");
  assert.throws(
    () => assertSingleLineValue(decoded, "name")
  );
});

test("literal percent signs are not CRLF by themselves", () => {
  const raw = "a%0D%0Ab";

  // Merely a string of printable characters at this stage.
  assert.equal(
    assertSingleLineValue(raw, "sample"),
    raw
  );

  // If a later step decodes it, the new value must be validated.
  const decoded = decodeURIComponent(raw);
  assert.throws(
    () => assertSingleLineValue(decoded, "sample")
  );
});

test("JSON parsing turns escape syntax into actual controls", () => {
  const value = JSON.parse('"a\\r\\nb"');
  assert.equal(value, "a\r\nb");
  assert.throws(
    () => assertSingleLineValue(value, "sample")
  );
});

test("literal backslash-r and backslash-n are not line breaks", () => {
  const literal = "a\\r\\nb";
  assert.equal(
    assertSingleLineValue(literal, "sample"),
    literal
  );
});
~~~

This is where **double decoding** bugs easily arise. One control layer might see only `%0D%0A`, while code uses the value after a `decodeURIComponent` pass. Tests should mirror the **real production pipeline**, not just a single decode written in isolation.

### Should `%0D` Strings Always Be Rejected?

If the schema is a **report ID**, `%` is not in the allowlist and gets rejected even before decoding. If the schema is a text snippet allowing percent signs, rejecting every `%0D` string merely because it "looks suspicious" may break legitimate business cases.

The better rule is **never decode again after validation**, and validate on the **final value** entering the header.

## 31. Python Unit Tests: Control Characters and ID Grammar

Example using `unittest`, assuming functions from Section 20 are imported into the test:

~~~python
import unittest

# from app.header_policy import (
#     require_single_line,
#     parse_report_id,
# )


class HeaderInputPolicyTests(unittest.TestCase):
    def test_rejects_control_characters(self):
        invalid = [
            "alpha\r\nbeta",
            "alpha\rbeta",
            "alpha\nbeta",
            "alpha\0beta",
            "alpha\tbeta",
            "alpha\x7fbeta",
            "alpha\u0085beta",
            "alpha\u2028beta",
            "alpha\u2029beta",
        ]
        for value in invalid:
            with self.subTest(value=repr(value)):
                with self.assertRaises(ValueError):
                    require_single_line(value, "sample")

    def test_preserves_valid_text(self):
        value = "Đã duyệt: O'Neil"
        self.assertEqual(
            require_single_line(value, "sample"),
            value,
        )

    def test_rejects_bad_types_and_lengths(self):
        for bad in (None, 7, [], {}):
            with self.assertRaises(TypeError):
                require_single_line(bad, "sample")
        with self.assertRaises(ValueError):
            require_single_line("", "sample")
        with self.assertRaises(ValueError):
            require_single_line("x" * 201, "sample")

    def test_report_id_exact_grammar(self):
        self.assertEqual(
            parse_report_id("report_42"),
            "report_42",
        )
        for bad in ("a b", "a/b", "%0A", "a\r\nX-T: y"):
            with self.assertRaises(ValueError):
                parse_report_id(bad)


if __name__ == "__main__":
    unittest.main()
~~~

These tests verify the validator, not the HTTP serializer or proxy. An integration test is still needed to prove **no extra response headers** appear in the real pipeline.

## 32. Integration Test: From Request to HTTP Response

For HTTP/1.1, a reasonable end-to-end test is:

~~~text
Request with query param containing URL-encoded CRLF
  -> framework decodes query
  -> application validation
  -> returns 400, sets no header from input
  -> browser/HTTP client receives a valid response
  -> no "X-Demo-Injected" header appears
~~~

Self-contained example with Node.js `node:http` and `fetch` (Node versions supporting global `fetch`):

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";

// This example uses assertSingleLineValue from Section 11.
// Import/declare it in the test module.

test("invalid control chars never become response headers", async () => {
  const server = createServer((req, res) => {
    const url = new URL(req.url, "http://127.0.0.1");
    const value = url.searchParams.get("value");

    try {
      assertSingleLineValue(value, "value");
    } catch {
      res.writeHead(400, {
        "Content-Type": "text/plain; charset=utf-8"
      });
      res.end("Invalid input");
      return;
    }

    res.setHeader("X-Demo-Value", value);
    res.end("ok");
  });

  await new Promise((resolve) => {
    server.listen(0, "127.0.0.1", resolve);
  });

  try {
    const address = server.address();
    const probe = "ok\r\nX-Demo-Injected: yes";
    const url = "http://127.0.0.1:" + address.port +
      "/?value=" + encodeURIComponent(probe);

    const response = await fetch(url);
    assert.equal(response.status, 400);
    assert.equal(response.headers.has("x-demo-injected"), false);
    assert.equal(response.headers.has("x-demo-value"), false);
    assert.equal(await response.text(), "Invalid input");
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
});
~~~

This tests a **simple server with a validator**. In a real app, send the same cases to **real endpoints** through a staging environment configured similarly to production reverse proxies/CDNs, and also test paths consuming stored data. A test using `fetch` will not reveal every raw wire byte detail; if verifying HTTP/1.x parser ambiguity, use authorized wire-level testing in an isolated environment.

### Do Not Test Production by Sending Dangerous Payloads

To test a design flaw, use harmless marker values like `X-Demo-Injected: yes` and a team-owned server/fixture. Avoid testing real endpoints holding sensitive accounts or data unless authorized for testing.

## 33. Testing Frameworks and Multiple Hops

A value might be rejected at one API yet still consumed elsewhere:

~~~text
HTTP POST /documents
  -> database
  -> PDF export worker
  -> Content-Disposition generation service
  -> gateway translates HTTP/2 to HTTP/1.1
  -> browser
~~~

Testing should cover:

1. **New writes:** are control inputs rejected before storage if schema disallows them?
2. **Legacy data:** are pre-existing filenames in the database containing CR/LF re-checked on download?
3. **Queues/jobs:** are messages from third parties checked before generating headers?
4. **Proxies/caching:** are backend-set headers altered or duplicated at the gateway?
5. **Clients:** are download filenames, redirects, and cookies rendered/handled properly?
6. **Errors:** when input is rejected, did any previously set header already contain unsafe data?
7. **Logs:** are lines split or raw control characters leaked when logging rejection reasons?
8. **HTTP versions:** run across all HTTP/1.1 and HTTP/2/3 configurations supported by the product, including downgrade hops.

### Appropriate Observation Tools

- Unit tests on validators and field serializers.
- HTTP framework integration tests via `supertest`, Flask test client, Spring `MockMvc`, or Go `httptest`.
- Raw HTTP/1.x framing tests in a lab when verifying message boundaries; tools must stay within authorized scope.
- Proxy access logs, tracing, and response header snapshots.
- Test cases on stored data, filenames, redirect targets, and reflected request headers.

Do not conclude "no CRLF injection exists" just because `curl -I` on a single request showed no unexpected header. Outcomes also depend on the decode pipeline and specific processing paths.

## 34. Reject Control Characters Test Matrix

| ID | Input / Condition | Expectation |
|---|---|---|
| RC-01 | `"report-42"` | Schema-compliant ASCII value accepted |
| RC-02 | `"a\\r\\nb"` with **actual CR/LF** after JSON decode | Rejected |
| RC-03 | `"a\\rb"` | Lone CR rejected |
| RC-04 | `"a\\nb"` | Lone LF rejected |
| RC-05 | String containing `U+0000` | NUL rejected |
| RC-06 | String containing `U+0009` | HTAB rejected per strict policy |
| RC-07 | `U+000B` / `U+000C` | VT/FF rejected |
| RC-08 | `U+007F` | DEL rejected |
| RC-09 | `U+0085` | C1 NEL rejected |
| RC-10 | `U+2028` or `U+2029` | Rejected per single-line contract |
| RC-11 | Undecoded literal `"%0D%0A"` | Not yet CR/LF; field-specific allowlist decides |
| RC-12 | URL-encoded `%0D%0A` via query parser | Rejected on **post-decode** value |
| RC-13 | Double-encoded `%250D%250A` | Not re-decoded after validation; test downstream |
| RC-14 | Two literal characters `\\n` | Not confused with actual LF; schema decides |
| RC-15 | JSON `\\u000D\\u000A` | JSON parses to CRLF, rejected |
| RC-16 | Empty string | Rejected if field is required |
| RC-17 | `null`, object, array | Wrong type rejected |
| RC-18 | String exceeding max length | Rejected |
| RC-19 | Opaque ID containing accented Unicode | Rejected if ID allows only ASCII |
| RC-20 | Unicode display name in JSON body | Accepted per text schema; never put raw into headers |
| RC-21 | Custom header name from request | Not granted authority to choose header names |
| RC-22 | `Location` with out-of-allowlist URL | Rejected even without controls |
| RC-23 | Route key `"constructor"` | Prototype/unknown key lookup prevented |
| RC-24 | Filename with CR/LF | Rejected before `Content-Disposition` builder |
| RC-25 | Filename with valid quotes/Unicode | Standard builder used, browser behavior checked |
| RC-26 | Filename with path separators | Rejected or handled via separate safe schema |
| RC-27 | Cookie value from client | Never write raw `Set-Cookie` |
| RC-28 | Correlation ID from inbound header | Opaque ID format verified before reflecting |
| RC-29 | Legacy stored DB data containing LF | Re-validated at download/job |
| RC-30 | Error occurs after setting an unsafe header | Test confirms validation runs **first** |
| RC-31 | Invalid header in HTTP/2/3 | App still rejects per contract |
| RC-32 | Proxy downgrade HTTP/2 → HTTP/1.1 | No extra headers/wire ambiguity emitted |
| RC-33 | Logs containing control chars | Formatter creates no fake log entries |
| RC-34 | Security header `CSP`/CORS with user-controlled value | App policy blocks raw input control |
| RC-35 | User lacks permission for report | Resource denied even when `reportId` is valid |

### Mandatory Assertions for Integration Tests

- **Header names** on the response belong strictly to the expected list; no data-created headers exist.
- Header values are serialized by the framework per contract, containing no input CR/LF.
- On invalid input, the response does not accidentally reflect input into an error header, `Location`, or cookie.
- No fake log entries appear and no secrets leak in error responses.
- With caches/proxies, responses are not cached when private user data must not be shared.
- Resource authorization is checked per user/tenant on both write and read paths.

## 35. Anti-Patterns and Replacements

| Anti-Pattern | Problem | Replacement |
|---|---|---|
| `header = "X: " + raw + "\\r\\n"` | Data enters header line structure | Framework header API with validated value |
| `res.setHeader(userName, userValue)` | User picks header name and value | Fixed name or exact allowlist |
| `raw.replace("\\r", "").replace("\\n", "")` | Silent strip, misses other controls | Reject all out-of-contract values |
| Search only for `"%0d%0a"` | Misses post-decode string | Standard parse then validate |
| Call `decodeURIComponent` after validation | Can produce CRLF late | No double decode; re-validate on transforms |
| Put any Unicode name into raw headers | Serializer/field grammar issues | JSON body or header builder |
| `redirect(req.query.next)` | Open redirect and input typing | Logical route enum, URL policy |
| `filename="' + title + '"` | Quoting/Unicode/header grammar | `Content-Disposition` builder |
| Use `send_file` with raw path | Path traversal/file disclosure | Resource ID + authorization |
| `Set-Cookie: session=` + client value | Cookie/header injection, session fixation | Session API, server-generated token |
| Reflect `Origin` arbitrarily | Flawed CORS policy even without CRLF | Origin allowlist + CORS middleware |
| Rely solely on Node/Django throwing | 500 errors / stack differences | Boundary validation + framework safeguard |
| Reject on POST without checking old DB data | Second-order header injection | Re-validate at every header sink |
| Log raw rejected values | Log forging or token exposure | Safe structured logging |
| Ban newlines on every form | Breaks valid textarea/email bodies | Validate per field and sink |
| Test only single-hop HTTP/1.1 responses | Misses proxies/gateways, downgrades | Test real pipeline/versions |

## 36. Code Review Checklist for Headers and CRLF

1. **Sources:** where does every header-setting value originate — request, query, body, file metadata, database, queue, webhook, or AI output?
2. Is there any path manually writing HTTP response lines or concatenating header strings?
3. Are `setHeader`, `Header.Set`, `HttpHeaders.set`, or `response.headers[` called anywhere with a user-supplied name?
4. For every custom header, is a **field-specific grammar** defined?
5. For single-line data, are CR, LF, NUL, HTAB, DEL, and other controls rejected per contract?
6. Is the application's strict rule clearly distinguished from RFC syntax (especially HTAB and `obs-text`)?
7. Is input parsed/decoded once per protocol before validation?
8. Does any utility decode/normalize values **after validation** before placing them into headers?
9. Is URL `%0D%0A` checked after the query parser decodes it?
10. Are literal `\\r\\n` strings distinguished from actual CRLF?
11. Is Unicode normalization applied consistently and re-checked on the final value?
12. Are silent control stripping/splitting tricks avoided when trying to pass validation?
13. Does redirect `Location` enforce a route key/URL allowlist rather than only blocking CRLF?
14. Are download filenames checked for controls, path components, and length, and passed through a field builder?
15. Are filenames prevented from becoming filesystem paths?
16. Are cookie/session headers generated via cookie APIs and server-managed tokens?
17. Are security headers (CSP/CORS/cache) exclusively under backend control?
18. Are request headers like `X-Request-Id` reflected without format checks?
19. Is framework/server header validation treated as a **supplemental layer**, not the sole defense?
20. For shared services, are proxy/CDN/HTTP versions and header normalization configs verified?
21. Are HTTP/2/3-to-HTTP/1.1 proxy downgrade risks tested?
22. Is data from DBs/caches/queues re-validated before creating headers?
23. Are validation errors returned in responses with constant headers, carrying no raw input?
24. Does logging escape/structure controls and avoid leaking secrets?
25. Do unit tests cover CR, lone LF, CRLF, NUL, tab, DEL, C1, LS/PS, and wrong types?
26. Do tests cover percent-encoded, double-encoded, JSON-escaped, and literal backslash cases?
27. Do HTTP integration tests assert **no extra headers appear**, rather than only checking `400` status?
28. Are authorization/tenant/resource checks verified independently of header schemas?
29. When a field requires multiline text, is it placed in the body instead of stuffed into a header?
30. Are there signs of using a single "sanitize everything" function instead of per-grammar handling?

## 37. Case Exercise: Report Downloads in a Multi-Tenant Platform

A reporting platform has three endpoints:

~~~text
POST /reports
GET  /reports/{id}/download?format=pdf
POST /continue
~~~

Users can supply:

- `report.title` — Unicode text displayed in the UI.
- `reportId` — server-issued opaque ID.
- `format` — only `pdf` or `csv`.
- `next` — a post-confirmation route key.

The development team currently does:

~~~javascript
// WRONG: illustrates combining multiple flaws.
app.get("/reports/:id/download", async (req, res) => {
  const report = await getReport(req.params.id);
  res.setHeader(
    "Content-Disposition",
    'attachment; filename="' + report.title + '.pdf"'
  );
  res.setHeader("X-Report-Title", report.title);
  res.send(await buildPdf(report));
});

app.post("/continue", (req, res) => {
  res.redirect(req.body.next);
});
~~~

### Requirements Analysis

1. **Authorization:** `getReport(id)` must verify the caller is allowed to read/export the resource within their tenant, not merely that the ID exists.
2. **Title:** `title` is text; it does not need to appear in a custom header. Return it via JSON metadata when the UI needs to display it.
3. **Content-Disposition:** use a name generated from `reportId` or a dedicated builder for validated Unicode filenames.
4. **Format:** enum `pdf/csv`; never let clients choose arbitrary MIME types, extensions, or serializers.
5. **Redirect:** accept only route keys `dashboard/reports/settings`, mapped to fixed paths.
6. **Control characters:** reject control characters in header-used fields; never silently delete them.
7. **Legacy data:** a title with a newline may still be valid as **display content**; never place it into an arbitrary header. If the product needs a download name from the title, apply a separate **filename contract** before building headers.
8. **Logs:** on invalid requests, never write raw title/query directly into text logs.
9. **Headers:** `Content-Type`, `Cache-Control`, `Content-Disposition`, and `X-Report-Id` are decided by the server and serialized by the framework.
10. **Testing:** test titles containing quotes, `<`, Unicode, CR/LF; wrong-type report IDs; external redirects; cross-tenant access; and filenames stored from legacy versions.

### Proposed Request Design

~~~json
{
  "reportId": "report_2048",
  "format": "pdf",
  "next": "reports"
}
~~~

The title is returned by the metadata API in a **JSON body**, not used to build arbitrary headers:

~~~json
{
  "id": "report_2048",
  "title": "Báo cáo năm 2026",
  "canDownload": true
}
~~~

### Implementation Direction

~~~javascript
async function downloadReport(req, res) {
  let reportId;
  try {
    reportId = parseReportId(req.params.id);
    if (req.query.format !== "pdf") {
      throw new TypeError("Invalid format");
    }
  } catch {
    return res.status(400).json({ error: "Invalid request" });
  }

  // Hypothetical function must verify user/tenant and document.
  const report = await getAuthorizedReport(
    req.auth,
    reportId
  );
  if (!report) {
    return res.status(404).json({ error: "Not found" });
  }

  // Download filename built from valid opaque ID.
  const filename = "report-" + reportId + ".pdf";

  res.setHeader("Content-Type", "application/pdf");
  res.setHeader(
    "Content-Disposition",
    contentDisposition(filename, { type: "attachment" })
  );
  res.setHeader("Cache-Control", "private, no-store");

  return res.send(await buildAuthorizedPdf(report));
}
~~~

`getAuthorizedReport` and `buildAuthorizedPdf` are business functions to be implemented; `contentDisposition` is the previously mentioned library. **This illustrative handler handles only the PDF branch**; supporting `csv` requires a separate branch or handler with its own defined renderer, MIME type, filename extension, and permissions. In practice, also verify data sizes, streaming/error handling, and header-sending timing. This illustrates a **typed data flow** for the lesson's purpose.

### Test Inputs

~~~text
reportId = "report_2048"               -> valid
reportId = "report_2048\nX-Test: yes"  -> rejected
format = "pdf"                         -> valid
format = "pdf\r\nX-Test: yes"          -> rejected
next = "reports"                       -> fixed mapping
next = "https://unapproved.invalid/"   -> rejected
title = "Báo cáo <Q4>"                -> valid JSON text per schema
title = "Báo cáo\ntháng 12"           -> valid as text,
                                          but not as a header value
~~~

The `\n`/`\r\n` lines above represent **escape notation** for newlines in test data; real tests must distinguish literal strings from post-parse control code points.

### Evaluation Criteria

A satisfactory solution explains **why CRLF must not be stripped and continued**, designs **enums/route mappings/filename builders**, enforces resource authorization, and includes integration tests proving **no new headers arise even when data traverses the database or proxies**.

## 38. Self-Check Questions

1. What code points/bytes are CR and LF?
2. Why is the CRLF pair important in HTTP/1.1 framing?
3. Is `U+2028` CR or LF? Why can it still be rejected under a single-line contract?
4. Does HTAB always violate HTTP syntax in every position?
5. How do C0, C1, and DEL differ?
6. Why might an application choose a stricter controls policy than the RFC minimum?
7. How does response splitting differ from open redirect and request smuggling?
8. Why might `"a%0D%0Ab"` not yet contain CR/LF?
9. How does JSON string `"a\\r\\nb"` after `JSON.parse` differ from before parsing?
10. Why can validating raw URL bytes fail to protect data after URL decoding?
11. Why should you not decode a second time after validation?
12. What risks does silently stripping newlines carry besides missing other characters?
13. Why must HTTP header names be decided by the backend?
14. Is rejecting controls enough to stop open redirects?
15. Can any arbitrary filename be made a `Content-Disposition` value via string concatenation?
16. How does `filename*` relate to representing Unicode?
17. Which risks do cookie APIs reduce that raw `Set-Cookie` strings fail to address?
18. Why should arbitrary `displayName` values usually go into a JSON body?
19. How does configuring `X-Export-Mode` from an enum help compared to a raw user string?
20. If Node.js `setHeader` validates headers, is backend input validation still needed?
21. Do HTTP/2/3 eliminate the need for single-line business value policies?
22. What role do reverse proxies and protocol downgrades play in header validation?
23. Can database data stored via SQL parameter binding cause second-order header injection?
24. Why can logging raw invalid input cause log forging?
25. If an app rejects Unicode in an opaque ID, how should type/format be checked?
26. Why does a header-safe filename not prove the file path is authorized to be read?
27. What different evidence do unit tests and HTTP integration tests provide?
28. Why is asserting only HTTP status `400` insufficient to prove no extra headers appeared?
29. If a textarea needs valid newlines, how should the content be transmitted?
30. When a field is later used in HTML/SQL/Email, are separate defenses needed?

## Conclusion

**Reject control characters** is a foundational protective layer at the boundary between **untrusted data** and **HTTP header syntax**. For user-influenced single-line header values, CR, LF, NUL, and out-of-contract control code points must be rejected **on the actually parsed/decoded value**, rather than silently deleting newlines, incompletely checking raw bytes, or relying solely on framework exceptions. Yet **blocking control characters is only one layer**: `Location` also needs a URL/route allowlist, `Content-Disposition` needs a filename builder, cookies need a session API, and header names/security policies must be backend-owned. Distinguishing HTTP/1.1 from HTTP/2/3, bodies from headers, and header injection from other flaws enables designing context-accurate controls. Test the entire path **source → decode → validate → create header → proxy/client**, including stored data, and confirm **no unintended header is ever emitted**. Keeping data in its authorized value role—never allowing it to dictate protocol structure—is the core goal of Header/CRLF injection prevention.
