# Inspecting Compression, Content Types, and Browser Content Interpretation

An endpoint returning user-uploaded data might emit HTTP `200 OK`, yet the browser opens that content as **active HTML** instead of plain text. Another API sends `Content-Type: application/json` as designed, while a reverse proxy compresses **secrets alongside caller-controlled strings** in the same response; the resulting ciphertext size can become an unintended observation channel. Conversely, scanner alerts reporting "missing compression", "wrong MIME", or "MIME sniffing" are not automatically vulnerabilities: you must understand **context**, **browser behavior**, **data sensitivity**, and **system policy**.

This lesson belongs to the **Application Configuration** chapter of the **DEVSECOPS_SAST_DAST** module. Its goal is reading the full chain **HTTP request → app/proxy → Content-Type/Content-Encoding → decompression and browser interpretation**, distinguishing misconfigurations from false positives, verifying via DAST (OWASP ZAP and real browsers), locating header/content emitters via SAST (Semgrep, CodeQL), and integrating checks into CI/CD.

> **Scope:** Test strictly in authorized lab/staging environments using harmless HTML markers and synthetic data. Never run measurement experiments aimed at extracting real user tokens or secrets; never fuzz or trigger heavy compression/decompression loads in production. Paths, domains, and numbers below are examples, not evidence from a live application.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain differences among **Content-Type**, **charset**, **Content-Encoding**, **Accept-Encoding**, **Transfer-Encoding**, **Accept**, and **Content-Disposition**.
2. Determine when `gzip`, `br`, or other compression improves performance versus when compressing responses risks creating a **compression side channel**.
3. Verify **MIME types** for HTML, JSON, JavaScript, CSS, SVG, text, and downloads across proper routes and statuses.
4. Understand how browsers handle **navigation**, **script/style subresources**, **images/iframes**, **fetch**, and **downloads** differently.
5. Audit `X-Content-Type-Options: nosniff` without attributing capabilities it lacks, such as HTML sanitization or blocking all navigation.
6. Design policies for **untrusted files**, including HTML/SVG uploads, download headers, and separate storage origins.
7. Use ZAP/proxies and browser tests to inspect both headers and live behavior; separate misconfigurations, false positives, false negatives, and coverage gaps.
8. Build CI/CD quality gates tied to **route × content type × status × browser context × auth**.

## 2. Mental Model: Two Independent "Transformations"

A response traveling from server to browser undergoes two fundamentally different steps:

- **HTTP-layer representation encoding:** the response body may be **compressed**. The client must decompress according to `Content-Encoding` to recover the content.
- **Data type interpretation:** the browser decides whether content is **HTML, JavaScript, CSS, JSON, text, an image, or a downloadable file** based on `Content-Type`, loading context, policies, and in some cases **MIME sniffing**.

```mermaid
flowchart TD
    A["Client sends request\nAccept / Accept-Encoding"] --> B["App/controller or static server"]
    B --> C["Response body + Content-Type\ncharset, Content-Disposition"]
    C --> D["Proxy/CDN/HTTP server\nmay compress or cache"]
    D --> E["Content-Encoding + Vary\nencoded bytes on the wire"]
    E --> F["Browser decompresses\nif coding is supported"]
    F --> G{"Request context?"}
    G -->|"Navigation/iframe"| H["Parse document by MIME\nand browser policies"]
    G -->|"Script/CSS/Image"| I["Enforce MIME checks,\nnosniff, and policies"]
    G -->|"Fetch/XHR"| J["JS reads decoded body\nand processes further"]
    H --> K["DOM / rendering / security outcome"]
    I --> K
    J --> K
```

**Common pitfall:** reading a single header and declaring safety. `Content-Encoding: gzip` describes **representation encoding**, not whether the decompressed payload is plain text or executable. `Content-Type: text/plain` states the declared media type, yet does not guarantee every middleware or browser handles it safely if another component rewrites headers or the frontend injects it into `innerHTML`.

### 2.1. An HTTP Example to Analyze

```http
GET /api/reports/qa-427 HTTP/1.1
Host: staging.example.test
Accept: application/json
Accept-Encoding: gzip, br
Authorization: Bearer <qa-token>
```

Simulated response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: private, no-store
X-Content-Type-Options: nosniff

<gzip-compressed-bytes>
```

Explanation:

- `Accept: application/json` expresses the client's **preferred representation type**, **not** the request's Content-Type.
- `Accept-Encoding` declares which content codings the client accepts; listing `br` **does not force** the server to choose Brotli.
- `Content-Type` declares JSON and charset; the server must still emit **valid JSON**.
- `Content-Encoding: gzip` indicates the wire body is gzipped; browsers normally **decompress automatically** before code calls `response.json()`.
- `Vary: Accept-Encoding` lets caches distinguish variants selected by this request header.
- `private, no-store` fits an example holding private data to restrict caching; verify against actual policy.
- `nosniff` adds a layer of MIME-type checking protection in specific contexts; it **does not replace** accurate `Content-Type`, authorization, or JSON data validation.

## 3. Distinguishing Core Headers and Concepts

| Component | Where It Comes From | Function | Misconception to Avoid |
|---|---|---|---|
| `Content-Type` | Response or request | Media type of **content**, e.g., `application/json`, `text/html` | Thinking `.json` filename decides media type |
| `charset` | Parameter on Content-Type where applicable | Character decoding scheme for certain media types | Thinking charset is gzip or an XSS filter |
| `Content-Encoding` | Response/request with encoded body | Indicates `gzip`, `br`, etc. applied to body | Confusing with how browsers parse HTML |
| `Accept-Encoding` | Request | List of content codings client accepts | Thinking this header forces compression on/off |
| `Accept` | Request | Media types desired by client | Thinking server must obey every value |
| `Transfer-Encoding` | HTTP message framing (where supported by protocol) | How message bodies are framed, e.g., `chunked` in HTTP/1.1 | Confusing chunked with gzip |
| `Content-Disposition` | Response | `inline`/`attachment` hint and download filename | Thinking `attachment` is a sanitizer |
| `X-Content-Type-Options` | Response | `nosniff` restricting MIME sniffing in specific request contexts | Thinking it blocks all HTML injection |
| `Vary` | Response | Identifies request headers affecting cache representation selection | Thinking it blocks cross-user leaks automatically |
| `Content-Length` | Response when present | Octet count of framed message content | Comparing directly against decompressed JSON length |
| `Cache-Control` | Response/request | Caching/revalidation directives | Thinking `Vary` replaces user permissions |

**Important:** `Content-Encoding` is not email/MIME's `Content-Transfer-Encoding`, not "HTML encoding", not URL encoding, and not `charset`. These transformations operate at **completely different layers**.

### 3.1. `Accept` Does Not Replace `Content-Type`

An API can receive `Accept: application/json` yet return an HTML login page because the session expired. If DAST only sees HTTP `200` after redirects and assumes valid JSON, the test looked at the wrong layer. Check **final URL, Content-Type, and JSON parse outcome**.

Likewise, servers may return `406 Not Acceptable` when unable to satisfy requested media types under negotiation rules; this is not a security flaw by itself.

### 3.2. Upload `Content-Type` Is Also Untrustworthy

`Content-Type` in multipart uploads or client headers can be forged by callers. The server **must not trust it as proof that a file is genuinely a safe image or PDF**. Validate file types per policy, size, and contents/magic bytes where fitting, and store files outside executable paths. Payloads can also be **polyglots** interpreted differently by different parsers.

## 4. HTTP Response Compression: Understand Correct Operation Before Claiming Flaws

### 4.1. Why Compression Helps

HTML, CSS, JavaScript, and JSON contain repetitive patterns; `gzip` or `br` shrinks transmitted bytes. Clients advertise supported codings, and servers pick one or return uncompressed (**identity**).

```text
Request A:
  Accept-Encoding: gzip, br
Response A:
  Content-Encoding: br
  body is Brotli bytes

Request B:
  Accept-Encoding: identity
Response B:
  No Content-Encoding (uncompressed body)

Logical content:
  Equivalent after decompression;
  wire byte size and cache variants differ.
```

Not every server supports `br` or compresses tiny payloads. Skipping compression on tiny responses or already-compressed formats like JPEG/PNG/ZIP **is not a vulnerability by default**.

### 4.2. `Content-Encoding` Must Match Actual Bytes

Broken example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip

{"ok":true}
```

If bytes after headers are plain-text JSON instead of gzip, clients throw decompression errors. Conversely, sending compressed bytes without declaring `Content-Encoding` causes clients to parse binary garbage as invalid text.

Reverse proxies/CDNs may **compress, decompress, or re-compress** upstream responses. Reading app source code alone cannot reveal final wire headers. DAST must measure **at the client-facing edge**, not only direct backend calls.

### 4.3. `Transfer-Encoding: chunked` Is Not Compression

In HTTP/1.1, `Transfer-Encoding: chunked` is a **framing** mechanism; individual chunks can hold plain JSON or compressed data. Responses can carry `Content-Encoding: gzip` **alongside** chunked transfer where protocol rules allow.

In HTTP/2 and HTTP/3, framing differs from HTTP/1.1; do not expect `Transfer-Encoding: chunked` in standard HTTP/2 responses and report its absence as a bug. **HTTP header compression** in HTTP/2/3 is also distinct from **body compression**.

### 4.4. `Content-Length` vs. Decompressed Body

When `Content-Encoding: gzip`, `Content-Length` (when properly set) measures the encoded representation bytes on the wire; it **does not necessarily equal** the decompressed JSON/HTML string length. HTTP clients like browsers or `curl --compressed` decompress automatically before returning bodies to code.

To compare wire sizes, inspect **raw encoded bytes** rather than taking `response.text()` length and calling it compressed size.

### 4.5. Caching by Variant

If an origin serves two variants of one URL (gzip and identity), caches must distinguish them by `Accept-Encoding` whenever it influences the response:

```http
Vary: Accept-Encoding
```

Misconfigured caches can serve gzipped bytes to clients expecting plain text or invalid representations. Yet **`Vary: Accept-Encoding` does not isolate data across users/tenants**; sensitive responses need proper cache keys and policies, often `Cache-Control: private, no-store` per threat model.

### 4.6. Special Responses

- `HEAD` typically returns headers only with **no body** to decompress. Never test compression using HEAD alone.
- `304 Not Modified` carries no representation body; inspect revalidation semantics rather than claiming broken compression.
- `204 No Content` carries no content; never expect gzip bytes.
- `206 Partial Content` and Range requests interact subtly with encoded representations. Where range downloads are supported, verify byte ranges, content codings, and caching per design.
- Proxy errors may emit HTML instead of JSON; identify **which layer** produced the response.

## 5. Compression and Length Side Channels: The BREACH Model

**TLS encrypts content, not necessarily hiding exact message sizes or timing patterns.** If an app compresses both a **secret** and **attacker-controlled input** within the same response, variations in compression ratios can act as a secret-inference signal in certain attack models. This is the **compression side-channel** class, exemplified by BREACH against HTTP response compression over TLS.

### 5.1. Risk Conditions to Verify

An environment warrants concern when **all** of these hold:

1. Responses are **compressed** along the live path to the client.
2. Responses embed a **session/user-specific secret** (e.g., a sensitive token inside the body).
3. Unauthorized callers can **influence reflected content within that exact compressed response**.
4. Callers can **repeatedly trigger** similar requests/responses under the threat model.
5. Attackers can **observe ciphertext size signals** accurately enough to distinguish guesses without reading plaintext.
6. Randomization, padding, rate limits, caching architecture, and other mitigations do not render the model infeasible.

Never report "BREACH confirmed" solely because `Content-Encoding: gzip` is present. **Compressing static HTML containing zero secrets or reflections is completely different from compressing a response mixing a CSRF token with attacker-controlled input.**

### 5.2. Condition Flowchart

```mermaid
flowchart TD
    A["Body holds per-session secret?"] --> B{"Yes?"}
    B -->|"No"| L["Insufficient conditions for this BREACH class"]
    B -->|"Yes"| C["Body also includes untrusted\ncontrollable input?"]
    C --> D{"Present and reflected\nin same compression stream?"}
    D -->|"No"| L
    D -->|"Yes"| E["Response compressed over TLS"]
    E --> F["Size measurement channel\nand repeatable requests exist?"]
    F --> G{"All conditions met?"}
    G -->|"Unclear"| H["REVIEW_REQUIRED\nThreat-model + evidence"]
    G -->|"Yes"| I["Compression oracle risk\nMitigate and verify"]
```

This diagram is a **risk classification model**, not an exploitation playbook or an automated secret-extraction test.

### 5.3. Mitigations Driven by Threat Model

- **Avoid compressing secrets alongside untrusted controllable input** when unneeded; consider separating endpoints/representations.
- **Selectively disable response compression** on responses genuinely meeting risk conditions, both at the app and upstream proxies/CDNs that might re-compress.
- Restrict input reflection and minimize secrets embedded in HTML responses; omit tokens where unnecessary.
- Enforce CSRF/origin protections, rate limiting, and session policies to curb attack surface; **do not view them as direct cures for every compression oracle**.
- Consider randomization/padding/token rotation where appropriate, evaluating actual efficacy and side effects rather than assuming "adding padding fixes it".
- Keep compression enabled on safe static assets; **no need to disable gzip globally** without justification.

**Never verify by attempting to extract real secrets.** In labs, use synthetic strings to examine compression characteristics conceptually without extracting real credentials/tokens.

### 5.4. CRIME, BREACH, and Body Compression Differ

- **CRIME** historically targeted protocol/TLS-layer compression mechanisms.
- **BREACH** specifically targets **HTTP response body compression** combining secrets and attacker-controlled text with observable lengths.
- **HPACK/QPACK** compress HTTP headers in newer protocols, **distinct from response body `Content-Encoding`**; header compression side channels require separate threat models and controls.

Never convert a generic "gzip" finding into a TLS protocol or header compression vulnerability without verifying which layer compresses what.

## 6. `Content-Type`: Media Types and Interpretation Contexts

`Content-Type` declares the returned representation type. Common media types:

| Data | Expected Content-Type in Many Designs | Key Considerations |
|---|---|---|
| Web page | `text/html; charset=utf-8` | Browser parses HTML/DOM; can execute scripts per policy |
| Plain text | `text/plain; charset=utf-8` | Must not be interpreted as HTML when plain text is intended |
| JSON API | `application/json` | Does not become HTML on its own; frontend can still render unsafely |
| Problem detail JSON | `application/problem+json` | Never leak stack traces/secrets in errors |
| CSS | `text/css` | Browsers verify MIME, especially with `nosniff` |
| JavaScript | `text/javascript` | Use standard JS media type; avoid legacy/inconsistent types |
| SVG image | `image/svg+xml` | SVG is XML capable of active behavior in certain contexts |
| PNG | `image/png` | Bytes must match format |
| JPEG | `image/jpeg` | Never trust uploaded `.jpg` extension alone |
| PDF | `application/pdf` | May open inline; separate download/preview policy needed |
| Untrusted download | `application/octet-stream` in generic download models | Pair with `Content-Disposition: attachment` and isolated origin |
| CSV | `text/csv; charset=utf-8` | Formula/spreadsheet injection is a distinct risk when opened locally |
| XML | `application/xml` or specialized media type | XML parsers and browser/stylesheet rendering carry unique risks |

**A media type alone cannot determine risk without context.** For instance, `image/svg+xml` loaded inside `<img>` enforces tighter execution restrictions than an SVG **navigated to directly as a top-level document**. Do not label every SVG upload "script execution", yet never treat SVGs as harmless bitmaps either.

### 6.1. `Content-Type` Must Not Be Decided by Filename

`report.txt` can contain HTML; `avatar.png` can hold non-PNG bytes; `sample.svg` can hold unexpected markup. Extensions and uploader-declared `Content-Type` are **inputs to validate**, never final truth.

If an application returns:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
```

for a user-uploaded text file, browsers parse it as HTML upon navigation. This is a representation design bug if policy requires **plain display or download**.

### 6.2. Right JSON Type, Yet Frontend Uses an HTML Sink

```javascript
const response = await fetch("/api/comments");
const comments = await response.json();

// Unsafe if a user controls comments[0].text:
document.querySelector("#comment").innerHTML = comments[0].text;
```

Even with `Content-Type: application/json` and `nosniff`, the frontend **explicitly parses the text as HTML**. This bug is a **DOM source→sink** issue, not HTTP MIME sniffing.

Safer handling for plain text:

```javascript
document.querySelector("#comment").textContent = comments[0].text;
```

If rich HTML is required, sanitize with context-aware controls; never change JSON media types and assume DOM XSS is fixed.

### 6.3. `charset` Differs from Media Type and Compression

`charset=utf-8` specifies character decoding where relevant to the media type. It **neither** compresses bodies **nor** HTML-escapes content. For HTML, conflicts across header charsets, BOMs, meta tags, and parser heuristics can alter how byte sequences are decoded.

Checks:

- Server declares a charset matching emitted bytes.
- Never assume all clients ignore `<meta charset>` when headers differ; verify target browsers.
- User input is encoded for its exact **output context** (HTML text, attributes, JS, URL, CSS), not merely "valid UTF-8".
- Proxies do not unexpectedly mutate `Content-Type`/charset on JSON/HTML APIs.
- Test Unicode/diacritics as a positive control to catch encoding bugs before claiming XSS.

## 7. MIME Sniffing and `X-Content-Type-Options: nosniff`

**MIME sniffing** refers to behaviors where user agents inspect raw bytes and request context to determine or override content types, particularly when `Content-Type` is missing, wrong, or ambiguous. Exact behavior depends on **specifications, browsers, contexts, and headers**.

### 7.1. Typical Risk

An app serves a user-uploaded file like:

```text
GET /uploads/qa-note.txt
Content-Type: (missing or wrong)
Body:
  <strong data-qa="marker-427">LAB_MIME_427</strong>
```

If the browser **interprets this as an HTML document** in a given context, untrusted bytes become DOM nodes. The `<strong>` marker above is completely harmless; it simply tests whether the browser renders **markup** or **plain text**.

**Creating an HTML node does not prove JavaScript execution.** Serious classification requires assessing execution capability under target browser policies, without using data-stealing scripts to prove type confusion.

### 7.2. What Does `nosniff` Do?

```http
X-Content-Type-Options: nosniff
```

In modern browsers, `nosniff` is critical for enforcing strict MIME checks on **script/style requests**, blocking resources served under mismatched media types. Several browsers also factor it into cross-origin resource protections.

**Essential limitations:**

- `nosniff` **does not sanitize user-supplied HTML** if the server deliberately emits `text/html`.
- It does not guarantee top-level navigation, iframes, or downloads behave identically to script/style subresources.
- It does not replace `Content-Security-Policy`, output encoding, HTML sanitizers, or authorization.
- It does not prove JavaScript ran or was blocked; test each context.
- It does not block all HTML injection; frontend `innerHTML` can still render JSON/text dangerously.

### 7.3. Loading Context Matrix

| Context | What to Verify | Why Contexts Differ |
|---|---|---|
| Top-level navigation to upload | Rendered as text, HTML, image, or downloaded? | Browsers apply dedicated document navigation rules |
| `<script src="...">` | Actual media type and `nosniff` behavior | Strict MIME enforcement for scripts |
| `<link rel="stylesheet">` | CSS media type and `nosniff` | Style loaders enforce rules distinct from HTML docs |
| `<img src="...">` | Valid image MIME/bytes; SVG embedding policy | SVG inside `<img>` has tighter limits than standalone docs |
| `<iframe src="...">` | Document type and sandbox/CSP | Frames carry execution/navigation contexts |
| `fetch()/XHR` | Response headers and which JS sink consumes data | `fetch` does not automatically render responses as HTML |
| Download link | `Content-Disposition`, filename, browser download | File download behaves differently from inline view |
| Cross-origin subresource | CORS/CORP/CORB/ORB or browser policies | Never replaces server-side authorization |

### 7.4. Broken Example: Serving Scripts as `text/plain`

```http
HTTP/1.1 200 OK
Content-Type: text/plain
X-Content-Type-Options: nosniff

console.log("lab-script");
```

If loaded via `<script src>` in browsers enforcing strict MIME checks, it gets blocked because the MIME is not JavaScript. This is a **functional bug from wrong `Content-Type`**, not an "XSS flaw caused by `nosniff`".

The fix is serving **accurate media types for trusted assets**, never removing `nosniff` so browsers guess.

## 8. `Content-Disposition`: Inline Rendering vs. Forced Download

Header:

```http
Content-Disposition: attachment; filename="report.txt"
```

instructs browsers to download the response as a file rather than opening it inline. This is a valuable defense when serving **user-controlled content** or formats that must not execute inside the application's origin.

### 8.1. Policy by Resource Type

| Resource Type | Desired Behavior | Approach |
|---|---|---|
| JSON API | Consumed by JS clients | `application/json`, `no-store` if private, `nosniff` |
| App-owned HTML page | Rendered as document | `text/html; charset=utf-8`, output encoding + CSP |
| User plain text | Text display or download | `text/plain` + `nosniff`; `attachment` if policy requires |
| Arbitrary uploaded file | Downloaded, never executed in app origin | `attachment` + safe media type, prefer separate file domain |
| User-uploaded SVG | Block active content execution in app origin | Stricter policy: reject/sanitize/rasterize or separate download |
| Trusted preview files | Inline if designed | Accurate `Content-Type`, sandbox/CSP/origin per threat model |

**`attachment` is not a sanitizer.** Users can open downloaded files in external apps, and browser behaviors vary by settings. Never host untrusted HTML under the main origin and rely solely on one header for absolute safety.

### 8.2. Filenames Require Safe Construction

`Content-Disposition` supports `filename` and `filename*` for Unicode names per spec. Never build the header by concatenating raw client filenames:

```java
// Unsafe pattern: client-supplied name concatenated straight into header.
response.setHeader(
    "Content-Disposition",
    "attachment; filename=\"" + originalFilename + "\""
);
```

Risks include special characters, improper header parsing, sensitive names/paths, and unexpected download behavior. Use a **proper header builder/library**, constrain display-name length/characters, and never use filenames as storage paths or authorization IDs.

### 8.3. Isolating Origins for Untrusted Uploads

A common architecture:

```text
app.staging.example.test       ← application origin, session auth
files.staging.example.test     ← dedicated origin serving user-generated files

File storage:
  server-generated storage key
  metadata + owner/tenant policy
  no execution/hosting under app paths
  download defaults and restrictive headers
```

**Origin separation** reduces the risk of uploaded HTML/SVG acting as same-origin documents against the main app, yet also requires:

- Not scoping session cookies broadly across both subdomains inadvertently.
- Ensuring the file domain cannot access sensitive app content or APIs per policy.
- Enforcing download authorization before streaming bytes.
- Configuring CORS/CORP/CSP per resource category.
- Cache policies preventing cross-user/cross-tenant exposure.
- Bounded lifetimes and scopes on signed URLs/capability links if used.

**Origin separation alone fails** if cookies use `Domain=.example.test` across both hosts and the app trusts untrusted subdomains.

## 9. Uploads and File Serving: Wrong `Content-Type` Becomes a Security Issue

### 9.1. Safer Lifecycle

```mermaid
flowchart TD
    A["Multipart upload\nfilename + claimed Content-Type"] --> B["Authentication + authorization"]
    B --> C["Policy validation\ntype, size, extension, content"]
    C --> D["Store object under server-generated key\noutside executable webroot"]
    D --> E["Owner/tenant metadata\nand allowed uses"]
    E --> F["Download request"]
    F --> G["Authorize object\nselect safe representation"]
    G --> H["Valid Content-Type\nnosniff + disposition"]
    H --> I["Browser handling\nin controlled origin/context"]
```

Never let the client's upload `Content-Type` dictate how files are **served back**. Validate formats per business policy; active-capable formats like HTML, SVG, XML, and PDF demand dedicated policies.

### 9.2. Scenarios Requiring Review

| Behavior | Risk | Proper Verification |
|---|---|---|
| Upload `note.txt` with HTML marker and server returns `text/html` | Creates untrusted HTML document in app origin | Check real MIME, text/download behavior |
| Uploaded SVG opened directly via navigation | Active document context depending on browser | Reject/sanitize/separate serve policy; browser test |
| JSON endpoint returns HTML error page | Breaks frontend parser; misleads scanners | Test error statuses, redirects, response types |
| API accepts `Content-Type: image/png` on non-PNG bytes | Trusts client-supplied type | Server-side file validation |
| File download builds inline filename from input | Unsafe header/filename construction | Use `ContentDisposition` builder |
| CDN guesses type from extension differing from backend | Inconsistent MIME along path | DAST through final public URL |
| Private file cached publicly | Cross-user/tenant leak unrelated to MIME directly | `Cache-Control` and authorization tests |

### 9.3. Polyglots and Multiple Parsers

One file can be interpreted as different formats by **different parsers**. Checking magic bytes or extensions **helps**, yet does not sanitize arbitrary payloads. For uploads:

1. Restrict accepted formats strictly to business needs.
2. Parse/re-encode (e.g., rasterize images) where appropriate.
3. Store and serve from an isolated environment/origin.
4. Forbid code/HTML execution inside the application origin per policy.
5. Verify behavior in target browsers or viewers.
6. Add regression tests whenever converters, CDNs, or browsers change.

## 10. Java/Spring: Configuring Headers at the Right Layer

### 10.1. JSON APIs vs. File Downloads Are Distinct Response Types

Spring MVC example:

```java
@RestController
@RequestMapping("/api")
class ExampleResponseController {
    private final DocumentService documents;

    ExampleResponseController(DocumentService documents) {
        this.documents = documents;
    }

    @GetMapping(path = "/status", produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<Map<String, Object>> status() {
        return ResponseEntity.ok()
            .contentType(MediaType.APPLICATION_JSON)
            .body(Map.of("status", "ok"));
    }

    @GetMapping("/documents/{id}/download")
    ResponseEntity<Resource> download(@PathVariable String id,
                                      Principal principal) {
        // Must verify caller holds permission for this exact object.
        AuthorizedDownload file = documents.authorizedDownload(id, principal);

        String safeDisplayName = file.safeDisplayName();
        String disposition = ContentDisposition.attachment()
            .filename(safeDisplayName, StandardCharsets.UTF_8)
            .build()
            .toString();

        return ResponseEntity.ok()
            .contentType(MediaType.APPLICATION_OCTET_STREAM)
            .header(HttpHeaders.CONTENT_DISPOSITION, disposition)
            .header("X-Content-Type-Options", "nosniff")
            .cacheControl(CacheControl.noStore())
            .body(file.resource());
    }
}
```

This is a **structural example**, requiring appropriate imports, beans, error handling, and Spring versions. `AuthorizedDownload` is a project-defined illustrative type that must ensure:

- File paths/storage keys are **server-controlled**, never built straight from client URLs/filenames.
- Callers hold permissions on the exact object/tenant.
- `safeDisplayName()` enforces valid display characters without leaking sensitive data.
- Resources stream cleanly or enforce size caps without loading huge files into RAM.
- Middleware or error handlers never silently flip responses to `text/html`.
- Inline previews or alternate media types have **dedicated policies**, rather than forcing `application/octet-stream` onto everything indiscriminately.

**`Content-Disposition` and `nosniff` do not fix authorization flaws or path traversal.** These are independent boundaries requiring separate tests.

### 10.2. Spring Security Response Headers

In modern Spring Security Servlet configurations, standard security headers including `X-Content-Type-Options: nosniff` are included by default. Whenever projects customize headers/filter chains, verify **actual headers on live responses**.

Explicit configuration example:

```java
@Bean
SecurityFilterChain security(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**").permitAll()
            .anyRequest().authenticated()
        )
        .headers(headers -> headers
            .contentTypeOptions(Customizer.withDefaults())
        );

    return http.build();
}
```

**Never inspect the bean alone and assume headers cover every response.** Multiple `SecurityFilterChain`s with `securityMatcher`, reverse-proxy-generated errors, CDN/static hosts, or bypassed filters can emit responses outside that chain. Test **2xx, 3xx, 4xx, 5xx, and static/download responses** within scope.

### 10.3. Response Compression in Spring Boot

Many Spring Boot Servlet versions support properties like:

```properties
# Illustrative configuration only; verify against your Boot/container version.
server.compression.enabled=true
server.compression.mime-types=application/json,text/css,text/javascript,text/plain
server.compression.min-response-size=2KB
```

Notes:

- Exact behavior depends on **Boot/container version** and may be overridden by proxies/CDNs.
- This list does not guarantee `text/html` is uncompressed by an upstream server or proxy.
- Avoid blindly compressing all sensitive responses merely because `text/html` or `application/json` sits in a global list.
- Inspect whether bodies mix secrets with attacker-controlled reflections under an **endpoint-specific threat model**.
- Never view "enabling compression" as a security control; it is a **performance optimization** with security trade-offs.

### 10.4. Reverse Proxies/CDNs Can Alter Behavior

An origin may send `Content-Type: application/octet-stream` while a CDN guesses type by extension; or an origin sends identity while a proxy compresses responses. Trace the full path:

```text
Spring service → ingress → reverse proxy → CDN → browser

Compare:
  Origin response
  Proxy/CDN response
  Browser-observed headers/decoded DOM
```

**The client-facing path** is the key DAST surface. Calling a container directly can miss headers added or modified at public entry points. Conversely, when proxies emit custom error pages, identify the emitting layer before changing application code.

### 10.5. Illustrative Nginx Example

```nginx
# Layer illustration only, NOT a complete production config.
server {
    listen 443 ssl;
    server_name staging.example.test;

    # Compress appropriate content per policy, rather than blindly
    # compressing every sensitive response.
    gzip on;
    gzip_types text/css application/json application/javascript;

    location /api/private/ {
        # If required by threat model: disable compression at Nginx for this route.
        gzip off;
        proxy_pass http://app_upstream;
    }
}
```

**Important caveats:** `gzip off` in Nginx does not decompress a body **already compressed upstream**, and a downstream CDN can still compress it again. Full Nginx configs need TLS, upstreams, proxy headers, and policies. In Nginx, `text/html` is typically compressed by default when `gzip on`; never assume `gzip_types` lists only three types. Always check the **final wire response** of sensitive routes.

## 11. Testing with HTTP Clients: Inspect Headers Without Misleading Yourself

### 11.1. Two Requests Comparing Compression Variants

In an authorized test environment:

```bash
# Request identity response if supported by server.
curl --silent --show-error \
  -H "Accept-Encoding: identity" \
  -D - -o /dev/null \
  "https://staging.example.test/api/status"

# Request gzip; curl decompresses automatically with --compressed.
curl --silent --show-error --compressed \
  -H "Accept-Encoding: gzip" \
  -D - -o /dev/null \
  "https://staging.example.test/api/status"
```

Inspect:

- Does `Content-Type` match the representation?
- Does `Content-Encoding` accurately describe the encoded body?
- Is `Vary: Accept-Encoding` present for cache/negotiation?
- Did redirects or proxy errors intervene?
- Did the response serve the right principal/endpoint?
- Do sensitive-data compression risk conditions exist for the reviewed case?

**Test warning:** `--compressed` causes curl to negotiate and **decompress the response automatically**. File lengths written by curl reflect **decompressed** size—never report them as wire compressed lengths. Observing wire size requires raw network/proxy capture.

### 11.2. Do Not Rely Solely on HEAD

```bash
curl --head "https://staging.example.test/api/status"
```

HEAD inspects metadata if supported properly, yet returns no body. Divergent compression/headers between HEAD and GET in real deployments require investigation; **never use HEAD as sole evidence** of MIME sniffing or successful decompression.

### 11.3. Combine `Content-Type` Checks with Parsers

Example JSON API consumer:

```javascript
const response = await fetch("/api/status", { credentials: "include" });
const contentType = response.headers.get("content-type") || "";

if (!contentType.toLowerCase().startsWith("application/json")) {
  throw new Error("Unexpected media type");
}

const payload = await response.json();
if (payload.status !== "ok") {
  throw new Error("Unexpected response data");
}
```

This is **client-side** format validation, not server security. For vendor JSON types like `application/problem+json` or `application/vnd.example+json`, broaden the valid list per policy. A login HTML page after redirect breaks JSON parsing—classify it as **AUTH/REDIRECT** before calling it a MIME bug.

### 11.4. Headers Seen by Browsers May Differ from Proxies

Browsers/`fetch` decompress content encodings automatically and restrict header visibility across origins. DAST proxies see raw HTTP wire responses, whereas `fetch` JS sees **decompressed** bodies and CORS-filtered headers.

Therefore, to verify "is gzip sent on the wire?", use network/proxy evidence. To verify "did the browser parse an upload as HTML DOM?", use browser evidence. One tool rarely proves both.

## 12. Browser Testing with Harmless HTML Markers

### 12.1. Fixture to Verify MIME Interpretation

Create a synthetic file:

```text
Filename: qa-note.txt
Content:
<strong data-qa-marker="mime-427">LAB_MIME_427</strong>
```

The `<strong>` tag is **harmless HTML markup**. The goal is testing whether content **gets parsed as HTML** or displayed as plain text, with zero code execution.

Prepare two lab routes:

```text
GET /lab/plain-note
  Content-Type: text/plain; charset=utf-8
  X-Content-Type-Options: nosniff
  Body: <strong data-qa-marker="mime-427">LAB_MIME_427</strong>

GET /lab/html-note
  Content-Type: text/html; charset=utf-8
  X-Content-Type-Options: nosniff
  Body: <strong data-qa-marker="mime-427">LAB_MIME_427</strong>
```

**Use strictly in team-owned environments.** When browsers open `/lab/plain-note` as text, no `strong` DOM node should be rendered as app HTML. On `/lab/html-note`, rendering the element is expected for `text/html`; never label it "XSS confirmed" simply because the harmless marker parsed.

### 12.2. Verifying with Playwright

```javascript
import { test, expect } from "@playwright/test";

test("plain text route does not interpret HTML markup", async ({ page }) => {
  await page.goto("https://staging.example.test/lab/plain-note");

  // Positive control: marker actually appears in visible text.
  const visibleText = await page.locator("body").innerText();
  expect(visibleText).toContain("LAB_MIME_427");

  // Must not build HTML DOM nodes from user markup in plain-text context.
  await expect(
    page.locator('[data-qa-marker="mime-427"]')
  ).toHaveCount(0);
});

test("HTML route parses harmless markup in the lab", async ({ page }) => {
  await page.goto("https://staging.example.test/lab/html-note");

  // Control showing identical bytes are interpreted differently under text/html.
  await expect(
    page.locator('[data-qa-marker="mime-427"]')
  ).toHaveCount(1);
});
```

**What this test proves:** behavioral difference in this exact browser/build across the two lab routes. **What it does not prove:** identical behavior across every browser, safety of all uploads, or script execution. On browsers presenting `text/plain` differently, inspect actual DOM structures and expectations.

### 12.3. Testing Download Behavior Separately from MIME

If the app provides a "Download lab file" button:

```javascript
test("untrusted file is downloaded instead of inline-rendered", async ({ page }) => {
  await page.goto("https://staging.example.test/lab/download-page");

  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download lab file" }).click();
  const download = await downloadPromise;

  expect(download.suggestedFilename()).toBe("qa-note.txt");
});
```

This test assumes a matching lab UI and endpoint. Pair it with HTTP assertions on `Content-Disposition: attachment` and `Content-Type`; **download events alone do not prove server headers are right across all browsers**. If the link carries a frontend `download` attribute, the event may stem from HTML rather than headers; test server policy by calling the endpoint directly or omitting the frontend attribute in dedicated tests.

### 12.4. Verifying Response Headers via API Tests

```javascript
test("download endpoint declares defensive response headers", async ({ request }) => {
  const response = await request.get(
    "https://staging.example.test/lab/download/qa-note.txt"
  );

  expect(response.status()).toBe(200);

  const headers = response.headers();
  expect(headers["x-content-type-options"]).toBe("nosniff");
  expect(headers["content-disposition"]).toContain("attachment");
  expect(headers["content-type"]).toContain("application/octet-stream");
});
```

Adjust expected type per **actual download policy**; this example assumes `application/octet-stream`. Returning `text/plain` with `attachment` per policy can equally be valid. For private files, supply test auth/authz without hardcoding real tokens in source.

## 13. ZAP/DAST: Measuring Both Headers and Behavior

### 13.1. Distinguishing Observation Modes

| Tool / Perspective | What It Observes | Limitations to Remember |
|---|---|---|
| ZAP proxy/history | HTTP headers, status, URL, decoded/encoded body per config | Cannot infer how client code will consume the response |
| ZAP passive scan | Missing/non-compliant header signals from seen traffic | Does not prove all routes/statuses were visited |
| ZAP active scan | Probes request variants in scope | May cause side effects; does not cover all browser contexts |
| Browser DevTools/network | Final headers, decoded contents, redirect chains | Does not automatically archive complete evidence |
| Playwright/Selenium | Navigation, download events, DOM, rendering | Hides raw wire-level compression by default |
| Semgrep/CodeQL | Config/header setters, file serving, data sources | Cannot see final proxy/CDN overrides |
| API integration tests | Status/headers/bodies per contract | Does not replace browser MIME parsing checks |

### 13.2. DAST Scope Contract

```yaml
service: document-portal
environment: staging
origin: https://staging.example.test
allowedRoutes:
  - GET /api/status
  - GET /api/private/report
  - GET /uploads/qa-note.txt
  - GET /downloads/qa-note.txt
  - GET /lab/plain-note
  - GET /lab/html-note
identities:
  - anonymous
  - qa-viewer-alpha
restrictions:
  - no-production
  - no-third-party-active-scan
  - no-large-compression-workload
  - no-secret-extraction-tests
  - fixture-only
```

This is a **scope contract template**, not a verbatim ZAP Automation Framework schema. For private endpoints, verify the scanner authenticated and hit the real representation; never mistake a `200` `/login` HTML page for a wrong JSON/report type.

### 13.3. Interpreting `nosniff` Alerts Accurately

When ZAP flags missing `X-Content-Type-Options`:

1. Verify **URL, status, headers, endpoint owner, and responding layer**.
2. Did the response come from Spring, a CDN/static host, or a reverse proxy error page?
3. Do browsers load it as script, style, document, image, fetch, or download?
4. Does it hold untrusted data susceptible to misinterpretation?
5. Are sibling responses across hosts/statuses protected?
6. Inspect Spring Security/proxy settings and apply fixes; never close a finding just because source config exists when runtime omits the header.
7. If the resource poses minimal risk under policy, document severity/exceptions **with justification**.

**A missing header is a configuration finding**, not automatic proof of executable XSS. Conversely, if browsers interpret user-controlled files as HTML in the app origin, investigate risk even when `nosniff` is present.

### 13.4. Baseline DAST Misses Unvisited Contexts

If the crawler only visits `/index.html` and skips upload/download endpoints, the report says nothing about MIME handling on those endpoints. If only `HEAD` ran, you cannot prove browsers parsed bodies safely. Seed **routes, API contracts, authenticated URLs, file fixtures, and browser tests**.

### 13.5. Avoid Blind Active Fuzzing on Upload/Convert Endpoints

Scanners may try uploading multiple formats, large archives, or creating output files. Never allow generic active scans to hit file-processing endpoints without isolation, quotas, and cleanup. For MIME/sniffing, **standard requests to synthetic fixtures** and browser assertions usually suffice without dangerous payloads.

## 14. Mandatory Verification Matrix

For every critical response class, record **route, status, identity, Content-Type, Content-Encoding, nosniff, disposition, cache, and browser behavior**.

| ID | Test | Expected | Evidence |
|---|---|---|---|
| `CFG-01` | Successful JSON API | Proper JSON type, parseable body | Headers + JSON parser |
| `CFG-02` | Unauthenticated JSON API | Error/redirect per contract; no private JSON | Principal + chain |
| `CFG-03` | JSON API 4xx/5xx errors | Format/errors leak zero stacks/secrets | Headers + sanitized body |
| `CFG-04` | Plain text user fixture | Never parsed as HTML | Browser DOM marker |
| `CFG-05` | HTML lab fixture | Intentionally parsed per `text/html` | DOM positive control |
| `CFG-06` | User file download | Attachment behavior + policy MIME | Headers + browser download |
| `CFG-07` | JS/CSS static assets | Proper media types, `nosniff` breaks nothing | Browser load console + network |
| `CFG-08` | SVG upload | Active content blocked in app origin per policy | Browser context tests / serve policy |
| `CFG-09` | gzip/identity negotiation | Right representation, valid decoded body | Proxy headers + client parser |
| `CFG-10` | Cache variants | Proper `Vary`/cache controls | Two requests, cache evidence |
| `CFG-11` | Sensitive reflected response | Check side-channel conditions, compress per policy | Threat model + end-to-end headers |
| `CFG-12` | 304/204/HEAD | Body/headers match semantics | Protocol-aware assertions |
| `CFG-13` | Reverse proxy errors | Error page headers/MIME match policy | Requests via final origin |
| `CFG-14` | Signed/private downloads | Owner/tenant authorization and caching | A/B fixtures, response ownership |
| `CFG-15` | Browser fetch → DOM | No HTML sinks consuming JSON/text | Frontend SAST + browser tests |
| `CFG-16` | HTTP/2/3 | Do not confuse framing/header compression with gzip body | Protocol/network evidence |

For each case, distinguish **PASS**, **FAIL**, **INCONCLUSIVE**, **NOT_RUN**, and **COVERAGE_GAP**. Never flip `NOT_RUN` to PASS simply because ZAP logged zero alerts.

## 15. Inspecting MIME and Compression Across Status Codes, Not Just HTTP 200

A system may emit proper headers on `200` yet fail on error paths, redirects, or static hosts.

### 15.1. Status Code Matrix

| Response | What to Check | Pitfalls |
|---|---|---|
| `200 OK` | Proper type, body, content coding | Mistaking a 200 login page for API JSON |
| `201 Created` | Create endpoint response format | Broken body or wrong reference URL |
| `204 No Content` | Empty content; policy headers/cache | Demanding nonexistent gzip body |
| `206 Partial Content` | Range and representation semantics | Comparing compressed length to decoded data |
| `301/302/303/307/308` | `Location` and final origin | Inspecting only initial URL, ignoring third-party hosts |
| `304 Not Modified` | Revalidation/cache metadata | Claiming missing body means broken encoding |
| `401/403` | Zero data leaks; contract-compliant responses | Seeing a block and assuming zero MIME bugs |
| `404` | App/framework/proxy error type | API client choking on HTML error |
| `500/502/503` | Error bodies and headers leak no stacks/secrets | Proxy-generated response skipping security filters |

When `Content-Type` varies across layers, identify **who generated the response**. Spring Security adds `nosniff` to app responses, yet a CDN generating a `503 text/html` page may omit it. Fix at the right layer.

## 16. Cross-Origin Responses: CORS, CORP, and Browser Protections

MIME sniffing does not act in isolation: browsers enforce cross-origin policies limiting how resources load or are read. Distinguish these policies instead of equating all "cross-origin" headers.

### 16.1. CORS Does Not Authenticate Users

`Access-Control-Allow-Origin` and companion CORS headers control which origin's JavaScript browsers let **read responses** when applicable. CORS **never replaces** server-side authentication/authorization and must never serve as the sole guard for private documents.

When credentials are allowed, wildcard rules and origin values must obey browser/CORS specs; never echo arbitrary `Origin` headers without an allowlist check.

### 16.2. CORP, COEP, and CORB/ORB Serve Distinct Contexts

- `Cross-Origin-Resource-Policy` (CORP) restricts certain cross-origin resource loading contexts.
- `Cross-Origin-Embedder-Policy` (COEP) governs resource embedding policies where supported.
- **CORB/ORB** are browser protections preventing sensitive responses from leaking into cross-origin subresource loads; exact behavior varies by browser and context.

None of these **makes an unauthenticated JSON API safe**. Overly strict settings can also break legitimate image/font embedding, so test both functionality and security.

### 16.3. CORS and MIME Do Not Fix DOM XSS

A same-origin frontend can fetch a valid JSON API and feed a user-controlled field into `innerHTML`. CORS permits it, `Content-Type: application/json` is right, `nosniff` is present, yet **DOM XSS still happens**. SAST must audit source→sink, while browser DAST exercises the interaction.

### 16.4. CSP and Iframe Sandbox

- **CSP** restricts script execution and resource origins via directives, offering defense in depth against HTML/DOM injection.
- Iframe `sandbox` isolates embedded content when configured carefully; never combine `allow-scripts` + `allow-same-origin` without understanding the security model.
- Verify these policies in real target browsers. They do not replace proper MIME types, `Content-Disposition`, and isolated storage origins.

## 17. SAST: Locating Header Setters, File Storage, and Response Transformers

SAST (Semgrep/CodeQL) should trace **request sources → file/content generation → response sinks → framework/proxy layers**, rather than merely checking whether a header exists.

### 17.1. Key Code Locations

| Layer | Code / Config Indicator | Questions |
|---|---|---|
| Spring Controller | `ResponseEntity`, `produces`, `HttpServletResponse.setContentType` | Do content and `Content-Type` match? |
| File upload | `MultipartFile.getContentType`, `getOriginalFilename` | Is client metadata trusted blindly? |
| File download | `Resource`, `ContentDisposition`, `Content-Type` | Auth, attachment, `nosniff`, root containment enforced? |
| Static resources | `ResourceHandlerRegistry`, SPA asset pipeline | Proper JS/CSS types and response headers? |
| Error handlers | `@ControllerAdvice`, proxy fallbacks | Can JSON errors revert to HTML? |
| Spring Security | `headers().contentTypeOptions(...)` | Which chain actually runs? Is the header disabled? |
| Boot compression | `server.compression.*` | Which types compress; any secrets + reflection? |
| Reverse proxy | Authorized Nginx/ingress/CDN rules | Does it rewrite MIME, re-compress, or drop headers? |
| Frontend | `innerHTML`, `dangerouslySetInnerHTML`, `v-html` | Is JSON/text turned into active HTML? |
| Caching | `Vary`, `Cache-Control`, CDN rules | Are private responses or variants mis-shared? |

**SAST inspects source/configs** to surface suspicious patterns, yet cannot see live CDN overrides, actual browser navigation, or complete compression side-channel conditions. Pair with DAST/runtime evidence.

### 17.2. Semgrep Rule Auditing `Content-Type`

Illustrative rule spotting `text/html` assignments in Servlet responses:

```yaml
rules:
  - id: java-review-inline-html-response
    languages: [java]
    severity: WARNING
    message: >
      Review HTML response: is content user-controlled,
      properly output-encoded/sanitized, or should it be text/download?
    pattern: $RESPONSE.setContentType("text/html")
```

This is a **code review pattern**, not proof of XSS. It can:

- Flag valid, safely escaped server-rendered HTML pages (false positive as a vulnerability claim).
- Miss `ResponseEntity.contentType(...)`, template/view resolvers, Kotlin, or CDN configs.
- Miss overloads with `charset` or `MediaType.TEXT_HTML_VALUE` constants.
- Fail to distinguish attacker-controlled data from properly encoded HTML.

To raise precision, model sources (upload metadata, user input, filenames), propagators, sinks (response/body/headers), and real contextual guards/allowlists. Never dismiss findings solely because a method is named `sanitize`.

### 17.3. Rule Auditing Filename Assignment

```yaml
rules:
  - id: java-review-raw-content-disposition
    languages: [java]
    severity: WARNING
    message: >
      Inspect filename/header construction; use builders and
      verify client-supplied values are properly sanitized.
    pattern: $RESPONSE.setHeader("Content-Disposition", $VALUE)
```

This rule also generates **review candidates**; constant `$VALUE`s or builder outputs may be completely safe. Missing matches do not guarantee safe downloads because headers can be set via other APIs.

### 17.4. CodeQL: Tracing MIME Confusion Cases

Conceptual analysis model (do not assume default query packs ship this exact query):

```text
Source:
  MultipartFile.getOriginalFilename()
  MultipartFile.getContentType()
  RequestParameter / database-stored user content

Propagation:
  upload metadata / service / storage / ContentType resolver

Response sinks:
  HttpServletResponse.setContentType
  ResponseEntity.header(Content-Disposition)
  File/resource streaming
  UI raw-HTML rendering

Guards:
  validated allowed media type
  server-controlled storage key
  download/attachment policy
  output encoding and browser context
```

CodeQL supports AST/dataflow/taint for Java/JavaScript, yet **lacks visibility into browser MIME quirks and external CDN configs**. Organizational queries often require custom modeling for Spring MVC, reverse proxies, and upload libraries.

### 17.5. Assessing BREACH Properly via Static Review

Finding `server.compression.enabled=true` or `gzip on` statically **does not prove** a compression oracle. You must check **secrets inside response bodies** alongside **reflections/attacker control in that same response**, wire delivery, triggering capabilities, and size observability.

SAST can locate endpoints combining HTML tokens with reflected inputs, while DAST normally verifies **compression policies** and response behavior in sandboxes without extracting real secrets.

## 18. Triaging False Positives, False Negatives, and Coverage Gaps

### 18.1. Common False Positives

**Case A — ZAP flags "missing compression".** The endpoint serves PNG images or tiny responses already compressed or too small to benefit. This is an inapplicable performance recommendation, **not a security flaw**.

**Case B — Semgrep rule flags `setContentType("text/html")`.** The endpoint renders server templates with proper escaping and no unsafe untrusted rendering. Audit patterns alone do not prove XSS.

**Case C — Missing `nosniff` on alternate contexts.** Static exports or downloads from an isolated origin may carry lower risk than script/style loads. Evaluate global policy and browser context before setting severity rather than blindly dismissing "just a file".

**Case D — SVG rendered inside `<img>`.** Script execution is blocked in modern browsers' `<img>` context unlike standalone document navigation. Never equate every SVG MIME with "confirmed script execution".

**Case E — `Content-Length` smaller than decompressed body.** Expected when **compressed** representations travel over the wire. Never mistake this gap for response splitting.

### 18.2. False Negatives / Coverage Gaps

**Case F — Spring Security sends `nosniff`, yet CDN error pages omit it.** SAST reads app config and passes, while CDN-generated errors skip the filter chain.

**Case G — DAST sends only HEAD.** Observes neither body bytes nor browser rendering, leaving MIME sniffing untested.

**Case H — Upload endpoint outside Context.** ZAP logs 0 findings while never fetching `/uploads/qa-note.txt`, leaving a **coverage gap**.

**Case I — Checking headers without opening a browser.** A `text/html` response holding user markup in the app origin goes untested if scanners never navigate the route.

**Case J — Compression off in app yet re-enabled by CDN.** SAST passes and direct container tests pass, yet public responses stay compressed.

**Case K — API returns JSON while JS uses `innerHTML`.** Valid MIME keeps header scanners green while frontend DOM XSS goes unchecked.

### 18.3. Classification Rules

| Status | When Used |
|---|---|
| `PASS` | Verified build, route, principal, representation, and browser context with assertions executed |
| `FAIL_CONFIRMED` | Policy-violating evidence on test files/routes: unintended HTML rendering, impactful MIME/compression flaw, or confirmed vuln |
| `REVIEW_REQUIRED` | Suspicious headers/patterns lacking sufficient context to confirm impact |
| `FALSE_POSITIVE` | Specific allegation refuted by concrete evidence and policy |
| `INCONCLUSIVE` | Insufficient response/body/proxy/browser/auth visibility to decide |
| `NOT_RUN` | Test unexecuted or skipped with reason |
| `COVERAGE_GAP` | Mandatory route, status, content type, identity, or browser context omitted |
| `AUTH_NOT_VERIFIED` | Scanner failed to establish principal for private responses |

For "data leaks via compression", seeing `gzip` alone without verifying threat-model prerequisites warrants **REVIEW_REQUIRED** rather than confirmed vulnerability.

## 19. CI/CD: Quality Means More Than Counting Headers

### 19.1. Proposed Pipeline

```mermaid
flowchart TD
    A["PR/commit"] --> B["SAST Semgrep/CodeQL\nheader setters, upload/download,\nconfig, DOM sinks"]
    A --> C["Build + unit/integration tests\ncontent types, response formats"]
    C --> D["Deploy staging\nproxy/CDN test config"]
    D --> E["Seed fixtures\nplain text, HTML marker, JSON,\nSVG policy, private download"]
    E --> F["HTTP client tests\nAccept-Encoding, Content-Encoding,\nVary, nosniff, cache"]
    E --> G["Browser tests\nnavigation, image/script/style,\ndownload, DOM"]
    F --> H["Compare evidence vs policy\nroute/status/identity"]
    G --> H
    B --> I["Triage code findings"]
    H --> J["Coverage and risk gate"]
    I --> J
    J --> K["Assess PASS/FAIL/INCONCLUSIVE\ncleanup + redact artifacts"]
```

### 19.2. Layered Verification Schedule

| Stage | Activity | Non-Negotiable Condition |
|---|---|---|
| Every PR | SAST on upload/header/DOM sinks, media-type unit tests | Log any key source files skipped from scans |
| Build integration | MockMvc JSON API and download checks | Both 2xx and error paths follow policy |
| Preview/staging | Responses through proxy/ingress/CDN | Headers/compression tested **at final origin** |
| Browser CI | Text vs. HTML markers, script/style loads, downloads | Positive controls and browser versions recorded |
| Pre-release DAST | Scoped/authenticated ZAP over target routes | Never treat missing routes as zero safe findings |
| Scheduled | Browser matrix, CDN rule changes, sensitive endpoint compression reviews | Re-examine all active exceptions |

### 19.3. Two-Axis Quality Gate

**Axis A — Integrity / Coverage:**

- Verified build/commit and final host.
- Inventoried route × status × content type × auth responses.
- JSON/scripts/styles/static assets/downloads/error pages checked per scope.
- Browser navigation and download tests genuinely executed.
- `Content-Encoding`/`Content-Type` match decoded representations.
- `nosniff` and disposition evaluated per policy.
- Cache variants and private data never improperly shared.
- Zero out-of-scope active requests.
- Missing tests logged as `NOT_RUN`/`COVERAGE_GAP` with owners.

**Axis B — Security Findings:**

- Zero confirmed unsafe inline rendering from untrusted uploads violating policy.
- Zero confirmed unauthorized file access/cache leaks.
- Triaged response compression involving secrets + attacker-controlled reflection where applicable.
- SAST findings mapped to routes/configs and runtime evidence.
- `REVIEW_REQUIRED` never deleted merely to report "0 criticals".
- Proxy/CDN/Boot version upgrades trigger regression tests before release.

### 19.4. Sample CI Report

```yaml
assessment:
  service: portal-api
  environment: staging
  buildId: preview-427
  commit: abc1234
  publicOrigin: https://staging.example.test
  policyVersion: header-and-download-policy-v2

sast:
  engines: [Semgrep, CodeQL]
  pathsReviewed: [controllers, file-storage, frontend-renderers]
  scopeVerified: true
  candidatesReviewed: true

httpChecks:
  - id: CFG-01
    route: GET /api/status
    expectedType: application/json
    decodedBodyParsed: true
    status: PASS
  - id: CFG-06
    route: GET /downloads/qa-note.txt
    expectedDisposition: attachment
    expectedNosniff: true
    status: PASS
  - id: CFG-11
    route: GET /api/private/report
    threatModel: secret-and-user-reflection
    finalProxyCompressionChecked: false
    status: NOT_RUN

browserChecks:
  - id: CFG-04
    route: GET /lab/plain-note
    markerRenderedAsHtml: false
    positiveControl: PASS
    status: PASS

coverage:
  requiredCases: 16
  executedCases: 15
  missingCases: 1
  scopeVerified: false

decision:
  securityReview: INCONCLUSIVE
  reason: sensitive endpoint compression check pending
evidence: redacted/response-representation-report.json
```

This is an **illustrative report**, not real execution output. Never store cookies, tokens, secret responses, user files, or raw private HTML in CI artifacts. Counts must be generated from test outputs rather than edited manually for prettier dashboards.

## 20. Practice Exercises and Suggested Answers

### Exercise 1 — Reading Headers Accurately

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
X-Content-Type-Options: nosniff
```

**Question:** Are wire bytes plain JSON or gzipped? After what step does browser `fetch` parse `response.json()`? Does `nosniff` stop JS from inserting JSON fields into `innerHTML`?

**Guidance:** Wire bytes are a gzip-encoded representation; browsers decompress before JSON parsing. `nosniff` does not stop dangerous DOM sinks invoked intentionally by frontend code.

### Exercise 2 — Wrong Content Type on a Text File

`qa-note.txt` holds a harmless HTML marker; the download endpoint emits `Content-Type: text/html` and allows inline navigation.

**Task:** Classify the risk and propose fixes.

**Guidance:** Browsers can parse the file as a same-origin HTML document. If policy intends plain text/download, serve `text/plain` or `application/octet-stream` with `attachment`, `nosniff`, and an isolated storage/serving origin; verify via browser DOM tests. Never claim executable XSS solely because `strong` rendered.

### Exercise 3 — Header Present Yet Still Insecure

An endpoint sends `X-Content-Type-Options: nosniff` and `Content-Type: text/html` for user-uploaded HTML.

**Question:** Does `nosniff` make this safe?

**Guidance:** No. The header never "sanitizes" responses explicitly declared as HTML. Enforce file policies, download/isolated origins, sanitization if previews are required, and CSP as defense in depth.

### Exercise 4 — BREACH or Plain Gzip?

A static public HTML page is compressed. Another page contains a simulated CSRF token plus caller-controlled query reflection in the same compressed body.

**Task:** Classify both threat models, identify missing evidence, and suggest mitigations.

**Guidance:** The static public page lacks secrets and reflections. The second page warrants compression side-channel review, checking triggering feasibility, observability, and final wire responses. Separate secrets/inputs or selectively disable compression; never extract real tokens during testing.

### Exercise 5 — DAST Flags Missing Compression

ZAP flags an 800-byte PNG lacking gzip and a large private JSON endpoint using gzip.

**Question:** Should gzip be enabled across all responses to clear findings?

**Guidance:** No. Small/already-compressed PNGs rarely benefit from gzip; private JSON needs checking for secrets + attacker-controlled reflection. Compression is a performance/security trade-off, not a mandatory security header.

### Exercise 6 — Proxy Generates HTML Errors

A Spring API declares `@GetMapping(produces="application/json")`, yet CDN 502s return HTML. Frontend `response.json()` crashes.

**Task:** Identify the responding layer and recommend checks.

**Guidance:** Test the final public URL, statuses, Content-Type, redirect/error bodies, and CDN/proxy error pages; clients must handle non-JSON errors safely. Adding `nosniff` in the controller won't fix responses generated outside the app.

### Exercise 7 — Distinguishing `Content-Encoding` from `chunked`

An HTTP/1.1 response has `Transfer-Encoding: chunked` without `Content-Encoding`.

**Question:** Can you conclude the body is compressed? What should you inspect?

**Guidance:** No. `chunked` describes message framing; the body may be plain JSON. Check representation bytes, `Content-Encoding`, and client decoding. HTTP/2 and HTTP/3 do not use HTTP/1.1 `chunked` framing.

### Exercise 8 — Checking Browser Downloads

A file API sends `attachment`, and the UI link has a `download` attribute. Playwright captures a download event.

**Question:** Does this prove the server headers are right?

**Guidance:** Not yet. The frontend link attribute can trigger the download; verify headers via direct API requests alongside separate browser tests checking final URL, MIME, and origin.

### Exercise 9 — Client-Supplied Upload `Content-Type`

A client uploads `invoice.png` declaring `Content-Type: image/png`; bytes are not PNG. The server stores and serves it back under the client-declared type.

**Task:** Analyze trust sources and needed checks.

**Guidance:** Filenames and upload `Content-Type` are untrusted; validate allowed formats/contents server-side, store under server-generated keys, separate origins, emit types/dispositions per policy, and test both invalid and valid files.

### Exercise 10 — Gate Design

A release requires 20 response checks; ZAP hit 14 and browser tests ran 10; two private download tests lost authentication. Reports show 0 high alerts.

**Question:** Can we mark "response security PASS"?

**Guidance:** No. Coverage, auth verification, and browser testing are incomplete. Record `AUTH_NOT_VERIFIED`, `COVERAGE_GAP`, and unexecuted tests; fix fixtures and identities before concluding.

## 21. Pre-Conclusion Operational Checklist

- [ ] Authorized to test target URLs/environments, accounts, fixtures, and relevant proxies/CDNs.
- [ ] Confirmed exact build/commit and final public origin used by browsers.
- [ ] Distinguished `Content-Type`, `charset`, `Content-Encoding`, `Accept-Encoding`, `Transfer-Encoding`, and `Content-Disposition`.
- [ ] Verified JSON/HTML/CSS/JS/image/download endpoints emit valid media types matching decoded bodies.
- [ ] Tested target routes with matching `Accept-Encoding` (identity/gzip where supported).
- [ ] Verified `Content-Encoding` matches final wire bytes without confusing decompressed lengths for `Content-Length`.
- [ ] Verified `Vary: Accept-Encoding` when negotiation impacts caching; kept private responses governed by cache policy.
- [ ] Avoided flagging missing compression as a vulnerability absent a concrete threat model.
- [ ] Reviewed compressed responses mixing secrets with attacker-controlled reflection.
- [ ] Avoided attempting real token/secret extraction to probe side channels.
- [ ] Inspected `Content-Type` across 2xx, 3xx, 4xx, 5xx, plus proxy/CDN-generated error pages.
- [ ] Checked `X-Content-Type-Options: nosniff` on responses requiring protection.
- [ ] Avoided treating `nosniff` as an HTML sanitizer or replacement for CSP/authorization.
- [ ] Distinguished navigation, script, style, image, iframe, fetch, and download contexts.
- [ ] Tested plain-text markers as text and HTML markers as HTML **strictly in labs**.
- [ ] Verified file uploads distrust client MIME/filenames and never execute in the app origin.
- [ ] Evaluated SVG/HTML/polyglots, origin separation, and download/preview permissions per policy.
- [ ] Validated `Content-Disposition` via safe builders without sensitive data in filenames.
- [ ] Verified CORS/CORP/CSP/iframe sandbox in their proper roles rather than replacing object authorization.
- [ ] Verified frontends do not pass JSON/text responses straight into raw HTML sinks unsafely.
- [ ] Confirmed ZAP scope/auth accuracy without mistaking login or error pages for target endpoints.
- [ ] Backed browser automation with positive controls proving DOM/render/download flows executed.
- [ ] Scanned header setters, upload/download logic, frontend sinks, and in-scope proxy configs with Semgrep/CodeQL.
- [ ] Verified external header sources (CDN/proxy/static hosts) with runtime evidence.
- [ ] Clearly separated false positives, false negatives, `REVIEW_REQUIRED`, and `COVERAGE_GAP`.
- [ ] Never turned `INCONCLUSIVE`, `NOT_RUN`, or `AUTH_NOT_VERIFIED` into PASS.
- [ ] Reports document route, status, identity, media type, content encoding, browser context, and expected vs. actual.
- [ ] Excluded tokens/cookies, secrets, and private data from logs and CI artifacts.
- [ ] Cleaned up file fixtures, test accounts, and artifacts per procedure.

**Conclusion:** Response security requires understanding **how data travels** (compression and caching), **what type the server declares** (`Content-Type`, `charset`), and **how browsers interpret it by context** (navigation, subresources, fetch, download). A `nosniff` header never neutralizes user-uploaded HTML; a `gzip` response is not automatically BREACH; a properly typed JSON API can still suffer DOM XSS through unsafe frontend sinks. SAST with **Semgrep/CodeQL** locates code/config to review, DAST with **ZAP and browser tests** verifies live HTTP paths, and **CI/CD** must preserve evidence, policies, and per-response-type coverage rather than simply counting alerts.

## References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — media types, content codings, negotiation, representations, and message semantics.
- [MDN — Content-Type](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Type) — media types and charsets.
- [MDN — Content-Encoding](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Encoding) and [Accept-Encoding](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Accept-Encoding) — response compression/negotiation.
- [MDN — X-Content-Type-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Content-Type-Options) — MIME sniffing defense and limits.
- [MDN — Content-Disposition](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Disposition) — inline/attachment and filenames.
- [WHATWG MIME Sniffing Standard](https://mimesniff.spec.whatwg.org/) — MIME classification mechanisms and sniffing cases.
- [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) — upload controls, types, storage, and file serving.
- [OWASP HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html) — interpreting security headers in context.
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) — output encoding/sanitization and header limits.
- [BREACH — Compression Side Channel](https://breachattack.com/) — risk model for compressing content containing secrets and reflections.
- [Spring Security Reference — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html) — response headers in Spring Security Servlet.
- [Spring Boot Reference](https://docs.spring.io/spring-boot/reference/) — server/compression configuration by version.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — proxy, passive/active scanning, Context, and authentication.
- [Playwright API Testing](https://playwright.dev/docs/api-testing) and [Playwright Downloads](https://playwright.dev/docs/downloads) — API header assertions and browser navigation/downloads.
- [Semgrep Documentation](https://semgrep.dev/docs/) and [CodeQL Documentation](https://codeql.github.com/docs/) — SAST rules, dataflow, and triage.
