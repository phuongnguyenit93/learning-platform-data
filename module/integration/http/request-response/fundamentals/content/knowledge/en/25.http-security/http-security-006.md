# CRLF Injection and Risks of Corrupting HTTP Field Structure

## Learning Objectives

After this lesson, you will be able to:

1. Explain the two control characters **CR** (`\r`, byte `0x0D`) and **LF** (`\n`, byte `0x0A`), as well as the role of the **CRLF** pair in HTTP/1.1 syntax.
2. Read the structure **start-line → header fields → blank line → content** and show why improperly injecting CRLF can alter the boundaries of an HTTP message.
3. Distinguish **HTTP header injection**, **response splitting**, **request header injection**, **log injection**, and **request smuggling/desynchronization**.
4. Identify untrusted data sources that can enter `Location`, `Set-Cookie`, `Content-Disposition`, custom headers, filenames, and proxy-forwarded values.
5. Understand `%0D%0A` decoding from URLs, double decoding, and the danger of concatenating decoded data into raw headers.
6. Analyze syntax edge cases like invalid field names, whitespace around colons, **obs-fold**, duplicate headers, control characters, and ambiguously framed messages.
7. Understand why HTTP/2 and HTTP/3 do not use CRLF lines for framing like HTTP/1.1, yet **improper protocol translation** can still introduce vulnerabilities.
8. Design **output-context validation**, use validating HTTP APIs, and avoid building messages via string concatenation.
9. Write Java `HttpClient`/`HttpServer` examples demonstrating rejection of dangerous header values, redirect allowlists, safe logging, and unit tests.
10. Build a test suite covering CR, LF, CRLF, URL encoding, proxy normalization, cookies, caching, redirects, tracing, and error responses.

This lesson sits in the **HTTP Security** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module aims to explain the HTTP request–response journey via URLs, methods, status codes, headers, bodies, protocol versions, and connections; practicing caching, redirects, content negotiation, and transport errors semantically. In this topic, the key insight is not merely "strip two newline characters," but **preserving consistent message boundaries across every hop**.

> **Central Principle:** Business data may legitimately contain line breaks, yet **untrusted data must never become a structural delimiter of an HTTP message**. Use maintained library parsers/serializers, control output fields with allowlists, and reject control characters in header contexts where they are disallowed.

---

## 1. What Are CR and LF?

**CR** stands for *Carriage Return*:

- Common escape sequence: `\r`.
- ASCII byte value: `0x0D`.
- Decimal value: `13`.

**LF** stands for *Line Feed*:

- Escape sequence: `\n`.
- ASCII byte: `0x0A`.
- Decimal value: `10`.

**CRLF** is the two consecutive bytes:

```text
0D 0A
CR LF
\r \n
```

In HTTP/1.1, **CRLF** is the standard line terminator on the wire. A string written in Java code as:

```java
String line = "Host: api.example.test\r\n";
```

when encoded in an ASCII-compatible charset contains those two trailing control bytes.

### Distinguishing Representations

In this lesson:

- `\r\n` inside **Java code** is an escape sequence representing actual CR/LF characters in a runtime string value.
- `%0D%0A` in a URL represents literal percent and alphanumeric characters **in percent-encoded form**, not raw CRLF bytes before decoding.
- HTTP examples in code fences use separate visual lines for readability; **actual HTTP/1.1 wire encoding** requires protocol-defined line terminators.

## 2. Structure of an HTTP/1.1 Request

Conceptual layout:

```text
request-line CRLF
header-field CRLF
header-field CRLF
...
CRLF
optional message content
```

Example:

```http
GET /lessons/42 HTTP/1.1
Host: api.example.test
Accept: application/json
X-Request-ID: req-123

```

As byte lines:

```text
GET /lessons/42 HTTP/1.1\r\n
Host: api.example.test\r\n
Accept: application/json\r\n
X-Request-ID: req-123\r\n
\r\n
```

The blank line `\r\n` after the header fields marks **the end of the header section**.

### The Parser's Goal

An HTTP/1.1 parser must accurately identify:

1. Where the start-line ends.
2. Where each header field begins and ends.
3. Where the header section ends.
4. Whether a message body exists, and its exact length per framing rules.
5. At which byte the next request on a persistent connection starts.

Protocol-layer delimiters **must never be controllable by an untrusted parameter**.

## 3. Structure of an HTTP/1.1 Response

A typical response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
X-Request-ID: req-123

{"title":"Lesson"}
```

Structurally:

```text
status-line CRLF
header-field CRLF
header-field CRLF
CRLF
content bytes per framing
```

The CRLF bytes preceding the content carry **protocol-control meaning**. Hence, if an application can introduce new CRLFs by concatenating user input into raw response headers, the response structure can diverge wildly from the developer's intent.

### Role of `Content-Length`

`Content-Length`, transfer codings, and other HTTP/1.1 rules determine body length. Header CRLF injection and length framing errors are **related yet distinct classes of issues**.

## 4. What Is HTTP Header Injection?

**HTTP header injection** occurs when untrusted data alters **the structure or meaning of HTTP header fields** in an unauthorized way.

Conceptual example:

```text
Application intends to produce:
  X-Display-Name: <userInput>

userInput is inserted directly into a raw HTTP string:
  "An\r\nUnexpected-Field: new-value"
```

If the output serializer **allows** newline bytes to pass as HTTP/1.1 delimiters, a single value gets interpreted as multiple field lines.

### Possible Side Effects

- Creating or modifying unintended headers.
- Changing redirect destinations.
- Altering cache or cookie behavior if headers are injected.
- Causing parsing discrepancies between proxy and browser.
- Corrupting log or telemetry interpretation.
- In severe cases, breaking the boundary between headers and body.

The crucial condition is that **a component processed the data as HTTP syntax**, not merely that the character sequence `\r\n` existed in an application variable.

## 5. Types of Inputs That Must Not Be Trusted

Data sources can include:

- Query parameters `?name=...`.
- Path parameters `/users/{name}`.
- Request bodies (JSON, form, or multipart).
- `User-Agent`, `Referer`, and custom headers.
- `Host`, `Forwarded`, `X-Forwarded-Host`.
- Client-supplied cookie values.
- Uploaded filenames.
- Data previously stored in a database.
- Responses from third-party services.
- Tenant display names or admin-entered configuration.
- Caller-supplied request/trace IDs.
- Message queue metadata.

### Stored Input Is Still Untrusted

A username stored in a database **does not automatically become valid for use in an HTTP header**. When retrieved for `Content-Disposition` or a custom header, apply output-context validation at emission time.

### Do Not Validate Only Incoming Requests

A value stored yesterday might be reflected into a response today. This is why **output-context validation** is needed rather than relying solely on form input filters.

## 6. Trust Boundaries: Where Does Data Flow?

```mermaid
flowchart LR
    U[User input] --> A[Application]
    A --> B[Header builder / serializer]
    B --> E[Reverse proxy / CDN]
    E --> C[HTTP client / browser]
    A --> L[Logging / tracing]
    U --> D[Database]
    D --> A
```

Protections must exist at each checkpoint:

1. **Ingress parser:** prevent malformed requests from entering the app under divergent interpretations.
2. **Application validator:** check data per domain and target usage.
3. **HTTP serializer:** emit only valid field names/values, never writing raw header lines.
4. **Proxy/gateway:** never turn invalid headers into ambiguous raw messages when forwarding.
5. **Logs:** encode or allowlist so data cannot forge log entries.
6. **Tests:** verify behavior on actual wire paths across protocol hops.

Adding a regex only in the frontend leaves API clients outside browsers able to send raw inputs directly.

## 7. Raw CRLF vs. Displayed `\r\n` Strings Differ

These three inputs are not inherently equivalent:

```text
A. Four printable characters: \ r \ n
B. An actual carriage return followed by a line feed
C. Six characters: % 0 D % 0 A
```

### When Do They Become Dangerous?

- Form **B** can act as a real delimiter if concatenated into raw HTTP/1.1 header output.
- Form **C** becomes actual CR/LF only after percent decoding; when kept as **data** inside a properly encoded URI, it does not split headers on its own.
- Form **A** may be harmless literal text, unless a downstream layer actively interprets escape sequences into control bytes.

### Key Lesson

**Do not check only for literal `"%0D%0A"` at one checkpoint and declare CRLF injection solved.** Understand every decoding/parsing step and block control characters **after permitted normalization and before header insertion**.

## 8. Percent Encoding in URLs and CRLF

A URL can contain:

```text
https://app.example.test/search?q=hello%0D%0Aworld
```

As an HTTP request target on the wire, the request normally retains percent-encoded characters:

```http
GET /search?q=hello%0D%0Aworld HTTP/1.1
Host: app.example.test

```

### Two Separate Layers

1. The HTTP parser reads the request target syntactically without turning `%0D%0A` into header-section delimiters.
2. The framework or application may decode the query into a string containing **actual CR and LF**.

A vulnerability arises only if the next step does:

```text
decodedQueryValue
    -> concatenated directly into a response header line
    -> serializer fails to block CR/LF
```

### Why Edge Filtering Alone May Fail

An edge filtering only **raw URIs** may miss data transformed inside the application. Conversely, an application decoding multiple times may see different content than the gateway.

**Consistent canonicalization and output validation policies are required.**

## 9. Double Decoding and Layer Discrepancies

A string can be percent-encoded multiple times:

```text
%250D%250A
```

When decoded once, part of the representation still contains `%`; if another layer decodes again, the value changes.

### Design Flaw

```text
Gateway:
    decodes once
    validates value A

Application:
    decodes a second time
    builds header from value B
```

If A and B differ regarding control characters or path separators, bypasses emerge.

### Defenses

- Designate which component owns decoding.
- Do not perform unnecessary repeated decodes.
- Validate against **the final value to be used** and its target context.
- Reject ambiguous inputs per contract.
- Use standard URI parsers, never custom ad-hoc decoders.
- Test both the path through the edge and direct origin calls if the origin is reachable.
- Never let routing, authorization, and caching operate on different representations.

## 10. Field Names and Field Values Are Two Separate Surfaces

An HTTP/1.1 field line has the conceptual form:

```text
field-name ":" OWS field-value OWS
```

**Field names** must follow valid `token` syntax. **Field values** follow their own rules and depend on each header's semantics.

### Anti-Pattern: User-Supplied Header Names

```java
// Never build arbitrary header names from query parameters.
String headerName = untrustedQueryValue;
```

Even if the header value is clean, letting users choose header names can introduce security-sensitive fields the API never intended.

### Good Practices

- Use **fixed, reviewed header names**.
- If dynamic selection is truly needed, map an enum/allowlist to fixed header names.
- Validate values against the specific field's schema.
- Never build field lines via string concatenation and `\r\n`.

**Validation for field names is not the same as validation for values.**

## 11. Why "Blocking Only CRLF" Is Sometimes Not Enough

Beyond CR and LF, other control bytes or characters can cause issues in specific environments:

- NUL (`0x00`) in flawed parsers.
- DEL (`0x7F`).
- Other C0 control characters.
- Horizontal tabs in unexpected contexts.
- Unicode line separators in logs or charset conversions.
- Colons and invalid whitespace inside field names.
- Bytes decoded under the wrong charset.

### Distinguishing Protocol Standards from Application Policy

Some characters (e.g., HTAB) have valid places in HTTP field-values per syntax rules. However, an **application-specific header** like `X-Client-Label` needing only `[A-Za-z0-9._-]` can adopt a much narrower policy.

**Do not try to write a regex filter for "every valid HTTP header."** The HTTP stack enforces grammar; the application **restricts what data is permitted inside a specific field**.

## 12. Whitespace Before the Colon

In HTTP/1.1, whitespace between the field name and colon is a notable syntax issue.

Invalid examples:

```text
Host : app.example.test
Content-Length : 123
```

### Why Is This Dangerous?

Parser A might trim the whitespace while Parser B rejects it; if components interpret a critical field differently, routing or message framing can diverge.

### Defensive Rules

- Senders must never emit invalid header lines.
- HTTP servers/proxies must follow modern parser rules and **reject invalid syntax at security boundaries**.
- Never "fix" dangerous syntax by arbitrarily trimming and forwarding verbatim.
- Never let applications construct header names/values with spaces around `:`.

Parser differences here can matter even more than the field value itself.

## 13. `obs-fold`: Legacy Header Line Folding

A historical header style allowed continuation lines starting with SP or HTAB:

```text
X-Description: first line
 second line
```

This is **obsolete line folding**, known as `obs-fold` in HTTP/1.1.

### Do Not Use

Modern senders must not generate `obs-fold` for ordinary field lines. Recipients have specific duties per HTTP parsing rules, such as rejecting or replacing with SP in certain cases, depending on role.

**A sound defensive policy at untrusted boundaries is rejecting requests with `obs-fold`**, avoiding one hop accepting what another parses differently.

### Distinction

A **folded line** does not mean "users are allowed to put CRLF in arbitrary header values." Never cite legacy syntax compatibility as a reason to accept newlines from untrusted data.

## 14. How Does Header Injection Differ from Response Splitting?

**Header injection** is the broader term: an attacker causes unexpected HTTP fields to be created/altered.

**HTTP response splitting** is a more severe case where response structure is split/misparsed such that the recipient misinterprets boundaries:

- The header section terminates prematurely.
- The body begins early.
- Or boundaries between responses desynchronize in weak raw-message handlers.

### Safe Illustration

```text
Application expects one header:
  X-Note: value

Untrusted data contains CRLF.
If the serializer uses raw text, a recipient may
see another field or the end of headers.
```

Not every CRLF inside a variable becomes response splitting. It requires **an unsafe path from that data to HTTP serialization/parsing**.

### Avoid Confusing with HTTP Status

A `200 OK` received over HTTPS can still carry malformed headers generated by the app. Conversely, a modern server library may **reject header values containing CRLF before sending**, so testing won't trigger response splitting.

## 15. Request Header Injection Differs from Request Smuggling

**Request header injection:** untrusted data alters HTTP request fields, e.g., via a client crafting malformed raw messages.

**HTTP request smuggling/desynchronization:** multiple components disagree on **request boundaries**; can involve `Content-Length`, `Transfer-Encoding`, header syntax, or protocol translation.

### Relationship

CRLF is an HTTP/1.1 delimiter, so parser leniency or CRLF injected into raw messages can contribute to ambiguous states.

However:

- Not every `%0D%0A` is request smuggling.
- Not every `Content-Length` bug comes from CRLF injection.
- An invalid header value doesn't automatically create a second request.
- Using a standard `HttpClient` is not equivalent to writing raw HTTP bytes.

### General Defense

**An HTTP message must be interpreted identically at every hop**, bounded properly, and parsers must never forward bytes whose boundaries cannot be safely determined.

## 16. Response Header `Location`: A Common Injection Point

An endpoint wants to redirect after login:

```http
HTTP/1.1 303 See Other
Location: /dashboard
```

If code uses an unchecked `next` parameter:

```java
// Conceptual anti-pattern, DO NOT USE:
String location = requestParameterNext;
responseHeaderRaw = "Location: " + location + "\r\n";
```

you simultaneously face:

1. **Open redirect:** `next` can point to another host.
2. **Header injection:** if a raw serializer accepts control characters.
3. **Credential leakage:** redirecting to another host can leak data or abuse auth flows.

### Proper Design

Never let clients supply an arbitrary `Location` line. Pick a valid route from an allowlist:

```text
next = "dashboard" -> Location: /dashboard
next = "lessons"   -> Location: /lessons
next = otherwise   -> reject
```

### Do Not Just Replace CRLF with Empty Strings

If you "strip CRLF" yet still allow an unintended `https://attacker.test` URL, open redirect remains. **Validation must match the semantics of `Location`**, not merely its syntax.

## 17. `Set-Cookie`: A Field with Its Own Security Semantics

A response:

```http
Set-Cookie: __Host-session=<opaque>; Secure; HttpOnly; Path=/; SameSite=Lax
```

If cookie names/values are concatenated from untrusted data into raw headers, risks include:

- Invalid cookie names/values.
- Unintended `Domain`/`Path` attributes.
- Losing `Secure` or `HttpOnly` via faulty logic.
- Header injection in weak serializers.
- Credential exposure if raw `Set-Cookie` is logged.

### Use Cookie APIs

- Cookie names should be constants or tightly controlled.
- Session IDs generated by a suitable CSPRNG, never taken directly from queries.
- `Secure`/`HttpOnly`/`SameSite`/`Domain`/`Path` set strictly by server policy.
- Never build `Set-Cookie` from a user-supplied raw string.
- Never log session IDs.

### Cookie Flags Do Not "Cure" CRLF Injection

`HttpOnly` restricts JavaScript reading cookies; `Secure` restricts transport; `SameSite` controls site context. Those attributes **do not replace validation during header serialization**.

## 18. `Content-Disposition` and Download Filenames

An endpoint returning a file:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="lesson.pdf"
```

Filenames may originate from:

- Uploaded filenames.
- Databases.
- Query parameters.
- External storage metadata.

### Anti-Pattern

```java
// Never insert raw user data into headers:
String header = "attachment; filename=\"" + userFilename + "\"";
```

A filename can contain:

- Quotation marks.
- Backslashes.
- Control characters.
- Path separators.
- Unicode/sequences unsuitable for header encoding.
- Excessive length.

### Safer Design

- Generate filenames server-side from validated IDs.
- If original filenames must be preserved, use a maintained **`Content-Disposition` builder** supporting standard filename encoding.
- Enforce character/length allowlists on names.
- Never include filesystem paths in the header.
- Set proper `Content-Type` and cache policies.
- Never let users alter the overall syntax of `Content-Disposition`.

**Blocking CRLF is necessary, yet does not solve filename escaping/quoting.**

## 19. Custom Headers and Display Data

Suppose an app wants to respond with:

```http
X-Display-Label: lesson-42
```

A straightforward approach:

- Fixed field name: `X-Display-Label`.
- Value restricted to a controlled alphabet: letters, digits, dots, underscores, hyphens.
- Explicit maximum length.
- Reject anything outside the rules; never trim to "fix" dangerous inputs.

Policy example:

```text
Allowed: [A-Za-z0-9._-]{1,64}
Rejected: CR, LF, NUL, HTAB, Unicode outside alphabet,
          spaces, empty values, over 64 characters
```

This is a **narrow application policy**, not the general grammar of all HTTP header values.

## 20. CORS Headers Are Output That Requires Control

An API may return:

```http
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
```

If a server echoes the request's `Origin` header into the response unchecked, two problems arise:

1. **Overly permissive CORS policy:** an unauthorized origin may be accepted.
2. **Header syntax/output injection:** if code uses an unsafe raw header serializer.

### Appropriate Practice

- Parse and compare origins against a managed allowlist.
- Return `Access-Control-Allow-Origin` only for permitted origins per contract.
- Never treat caller-sent `Origin` as proof the caller is trustworthy.
- Never reflect raw strings into custom-built field lines.
- Set `Vary: Origin` when responses genuinely vary by Origin and caching must distinguish them.

**CORS is not server-side authorization**, and CRLF controls do not replace allowing only legitimate origins.

## 21. Cache Headers and Response Splitting

Important fields such as:

```http
Cache-Control: private, no-store
Vary: Accept-Language
ETag: "lesson-42-v3"
```

carry semantics for browser/proxy caches.

If untrusted data controls raw response headers, a cache may see directives differing from application intent, risking:

- Improper caching of personalized content.
- Cache poisoning if values enter cache keys/response metadata wrongly.
- Serving one user/tenant's representation to another when cache isolation fails.

### Do Not Assume Every CRLF Automatically Causes Cache Poisoning

Whether a real cache vulnerability occurs depends on:

- Whether a shared cache exists.
- How cache keys and policies work.
- Whether headers are accepted or rejected by serializers/recipients.
- Whether personalized data and access rights are involved.

Therefore, test **the actual path through CDN/gateway/cache**, not just a single string unit test.

## 22. `Host` and `:authority` Are Not Values to Trust Blindly

HTTP/1.1 clients send:

```http
GET / HTTP/1.1
Host: app.example.test
```

In HTTP/2/HTTP/3, `:authority` plays the corresponding request-target/authority role.

### Risks to Distinguish

- **Host header injection:** an untrusted host value is used to generate redirects, email links, canonical URLs, or misrouting.
- **CRLF injection:** delimiters injected into unsafe header text.
- **Routing mismatch:** CDN/gateway and origin interpret the host differently.

### Design

- Validate host/authority at the entry point.
- Use canonical hostnames or allowlists for URL generation.
- Never trust `X-Forwarded-Host` outside trusted proxy boundaries.
- Never manually build header lines from `Host`.
- Align SNI, TLS certificate names, and HTTP authority per architecture.

**A host string free of CRLF can still be unauthorized.** Security requires syntax **and** authorization/routing policy.

## 23. `Forwarded` and `X-Forwarded-*` Across Multiple Proxy Layers

Proxies may add:

```http
Forwarded: for=192.0.2.20;proto=https;host=app.example.test
X-Forwarded-Proto: https
X-Forwarded-Host: app.example.test
```

### Two Risk Sources

1. External Internet clients can send these headers themselves if the entry proxy fails to strip/overwrite them.
2. A proxy concatenating untrusted input into header text can produce malformed field values.

### Principles

- Define a **trusted proxy list/hop count**.
- Strip forwarded headers claimed by untrusted sources.
- Have trusted proxies reconstruct values per valid schema.
- Applications must not infer scheme/canonical URLs from a raw string alone.
- Protect IPs and user data in logs.
- Prevent proxy and origin parsers from disagreeing on header boundaries.

## 24. `X-Request-ID` and Trace Metadata

A helpful request ID:

```http
X-Request-ID: 79b2182a-6bdc-4de0-8890-4b1685309a9f
```

Yet if a client-sent ID is used as a raw log prefix or echoed into response headers, an attacker can attempt control characters.

### Safe Design

- Generate correlation IDs at the trust boundary, or validate input against a fixed grammar.
- Bound length.
- Disallow CR/LF/control chars.
- Never use IDs as proof of authentication.
- Never put emails, tokens, or PII in IDs.
- Use structured logging encoding.

### Tracing Baggage

Baggage/trace attributes can traverse many services. Do not let untrusted input with newlines or tokens automatically propagate into headers/logs across every hop.

## 25. Log Injection Is Not the Same as HTTP Header Injection

An attacker might send a `User-Agent` or query containing newlines. If the application writes:

```java
// Anti-pattern: unescaped string concatenation logging:
logLine = "client=" + userAgent + " status=200";
```

then CR/LF in user-controlled text can forge fake log lines in text-based logging systems.

### Differences

| Type | Broken Boundary | Affected Target |
| --- | --- | --- |
| Header injection | HTTP field line | Client, proxy, gateway |
| Response splitting | HTTP response boundary | HTTP recipient/cache |
| Request smuggling | HTTP request boundary across parsers | Proxy/origin |
| Log injection/forging | Log record boundary | Analysts, SIEM, audits |
| HTML injection/XSS | HTML/DOM parser | Browser scripts/security |

### Log Defenses

- Emit JSON/structured logs.
- Use logging library encoders.
- Log route templates, not raw URLs.
- Never log `Authorization`, `Cookie`, or raw requests.
- Limit lengths of untrusted attributes.
- Replace control characters with escaped representations **at the log sink**, without feeding log-escaped strings back into HTTP headers.

## 26. Should Valid CRLF Inside Bodies Be Banned?

**No.** User content can legitimately contain newlines.

JSON example:

```json
{
  "message": "Line one\nLine two"
}
```

Once the JSON parser decodes escape sequences, `message` contains a newline—perfectly valid when the schema permits multiline notes.

### Principle of *Context-Sensitive Validation*

- **In bodies:** CRLF can be legitimate data.
- **In plain text files:** newlines are normal content.
- **In narrow header values:** reject CR/LF when outside permitted grammar.
- **In URL queries:** percent-encode for URI context; never pass decoded values straight into raw headers.
- **In logs:** encode properly to prevent forged records.
- **In HTML:** escape/encode for HTML context; never use "strip CRLF" to prevent XSS.

A blanket filter deleting every newline app-wide both corrupts data and **fails to resolve other parser risks**.

## 27. Do Not Use `replace("\r", "").replace("\n", "")` as the Sole Solution

A common workaround:

```java
// Not recommended as the sole measure:
String cleaned = value.replace("\r", "").replace("\n", "");
```

### Why Is It Insufficient?

- Can accidentally merge two inputs into a new value with altered business meaning.
- Fails to check other control characters.
- Fails to check length or data type.
- Fails to check semantic rules for Location/Origin/filename.
- May miss subsequent decoding steps.
- Does not guarantee the HTTP serializer handles all cases safely.
- Can hinder investigations by silently "repairing" input instead of rejecting clearly.

### When Is Normalization Appropriate?

If a field is **multiline display text**, you can normalize line endings at **the data layer** per contract. When placing data into a target header, convert it into an allowed representation for that field, never concatenating raw text.

### Safe Policy for Custom Headers

Use character/length allowlists and **reject** non-conforming values. For syntactically complex fields, use maintained builders/serializers.

## 28. HTTP/2: Headers Are Not Delimited by CRLF Like HTTP/1.1

HTTP/2 uses:

- Binary framing.
- HEADERS frames.
- Pseudo-headers (`:method`, `:scheme`, `:authority`, `:path`).
- HPACK header compression.
- DATA frames for content.

There is no HTTP/1.1-style start-line or CRLF-delimited field lines transmitted verbatim like text examples.

### Yet Field Validity Rules Still Apply

- Header field names must be lowercase in HTTP/2.
- Pseudo-headers have strict placement/count/syntax rules.
- HTTP/1.1 connection-specific headers must not appear arbitrarily.
- Values containing CR, LF, or NUL against rules constitute malformed messages.
- Header size/count and decode budgets still require limits.

### Translation Risk

```text
Browser -- HTTP/2 --> Gateway -- HTTP/1.1 --> Origin
```

The gateway must emit **valid HTTP/1.1 messages** from validated HTTP/2 representations, never letting an invalid field value become raw CRLF delimiters.

## 29. HTTP/3: QUIC Does Not Eliminate Field Validation Needs

HTTP/3 uses QUIC and QPACK for field sections. It does not transmit HTTP/1.1 CRLF-delimited field lines as a raw byte stream.

Nevertheless:

- Field values must still obey HTTP semantics/syntax.
- Pseudo-headers and connection-specific fields remain constrained.
- Decoded header sections after QPACK can be large despite small encoded wire bytes.
- Proxies translating HTTP/3 → HTTP/1.1 must serialize per standards and reject invalid fields.
- Apps can still pass client data unsafely into `Location`/`Set-Cookie` responses if unvalidated.
- Transport-layer TLS does not make user input syntactically valid.

### What to Avoid

Incorrect:

```text
HTTP/3 is binary + encrypted => header injection is impossible.
```

Accurate:

```text
HTTP/3 does not use CRLF to delimit fields on the wire,
yet HTTP field values and HTTP/1.1 translation still require
validation, and app output can still be flawed.
```

## 30. HTTP/2/3 → HTTP/1.1 Translation and Parser Differentials

A multi-tier system might look like:

```mermaid
flowchart LR
    C[Browser H2/H3] --> E[CDN edge]
    E --> G[Gateway H1.1]
    G --> A[Application H1.1]
```

Checkpoints to control:

1. Never convert pseudo-headers into invalid raw text.
2. Validate `:authority`/`Host` and routing.
3. Strip prohibited connection-specific fields.
4. Do not emit ambiguous duplicate framing fields.
5. Reject values containing protocol-violating CR/LF/NUL.
6. Re-serialize `Content-Length` and transfer codings per rules.
7. Enforce limits on header count and decoded header bytes.
8. Handle trailers per protocol.
9. Never forward a request the parser already flagged as malformed.
10. Test across your system's actual proxy/gateway/origin chain.

**CRLF injection is one example of a broader risk: divergent message parsing across layers.**

## 31. `Content-Length`, `Transfer-Encoding`, and Message Framing

HTTP/1.1 uses related framing mechanisms:

```http
Content-Length: 123
```

and:

```http
Transfer-Encoding: chunked
```

If a request has **conflicting length directives**, or proxy and origin interpret them differently, request desynchronization can occur.

### Role of CRLF

CRLF marks the boundaries of **field lines and the header section**, whereas `Content-Length`/`Transfer-Encoding` governs reading **content bytes**. One flaw can trigger another when parsers process ambiguous structures.

### Defensive Policy

- Reject malformed header names/values.
- Reject conflicting length fields.
- Enforce strict rules when `Transfer-Encoding` and `Content-Length` coexist.
- Never repair framing via ad-hoc text splitting.
- Never reuse connections once the parser loses sync.
- Keep HTTP servers/proxies updated and run integration tests.

This section covers **conceptual defense**, without needing to craft raw smuggling payloads.

## 32. Why Doesn't HTTPS Prevent CRLF Injection?

An HTTPS connection protects requests/responses **on the TLS hop**:

```text
Client --TLS--> Gateway --TLS/HTTP--> Application
```

Yet if the legitimate application constructs a malformed header from untrusted data, TLS will **encrypt and faithfully deliver those exact malformed bytes** on the subsequent hop.

### Distinguishing Two Control Types

| Question | Primary Mechanism |
| --- | --- |
| Were bytes altered in transit? | TLS integrity |
| Is the endpoint the right host? | TLS certificate/hostname verification |
| Is data placed into headers valid? | Parser/serializer and validation |
| Is the caller authorized to access? | Authentication/authorization |
| Is the response cached safely? | `Cache-Control`/cache keys |
| Can logs be forged? | Structured logging/output encoding |

**Transport security does not replace application output validation.**

## 33. HSTS, Cookie Flags, and CSP Also Do Not Replace Header Validation

- **HSTS:** Keeps policy-aware user agents on HTTPS; does not parse `Location` or `X-Note` values.
- **`Secure` cookies:** Restricts cookies to secure transport; does not ensure a raw `Set-Cookie` string was safely built.
- **`HttpOnly`:** Restricts JavaScript reading cookies; does not stop raw response header splitting.
- **`SameSite`:** Governs cross-site cookie sending; not a syntax filter.
- **CSP:** Restricts browser content sources per policy; does not replace HTTP serializers.
- **CORS:** Browser cross-origin access policy; not a control-character filter.

A system with all security headers enabled must still **prevent user data from breaking header structure**.

## 34. Java: Helper to Validate Custom Header Values

If `X-Client-Label` by contract accepts only ASCII alphanumerics and a few punctuation characters, a helper can enforce it:

```java
import java.util.Objects;
import java.util.regex.Pattern;

public final class SafeHeaderLabel {
    private static final Pattern LABEL =
        Pattern.compile("[A-Za-z0-9._-]{1,64}");

    private SafeHeaderLabel() {}

    public static String requireValid(String candidate) {
        Objects.requireNonNull(candidate, "candidate");

        if (!LABEL.matcher(candidate).matches()) {
            throw new IllegalArgumentException(
                "Invalid X-Client-Label value");
        }
        return candidate;
    }

    public static void main(String[] args) {
        System.out.println(requireValid("lesson-42"));

        // All examples below must be rejected:
        // requireValid("line1\r\nline2");
        // requireValid("line1\nline2");
        // requireValid("label\twith-tab");
        // requireValid("label with spaces");
    }
}
```

### Safety Properties

- **Fixed field name** and concrete value grammar.
- Rejects CR/LF/control characters as outside the allowlist.
- Never echoes invalid input into the exception message.
- Bounds length.
- Does not silently strip characters and continue.

### Limitations

If a header requires Unicode values or complex syntax (e.g., filenames), this helper is **unsuitable**. In such cases use the standard format/encoding/builder for that specific header rather than loosening the regex arbitrarily.

## 35. Java `HttpClient`: Never Write Raw HTTP Header Lines Manually

Java 11+ example:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Set;

public class ValidatedHeaderClient {
    static HttpRequest buildRequest(
            URI target, String clientLabel) {

        if (!"https".equalsIgnoreCase(target.getScheme())) {
            throw new IllegalArgumentException(
                "HTTPS required");
        }
        if (!Set.of("api.example.test")
                .contains(target.getHost())) {
            throw new IllegalArgumentException(
                "Unapproved destination");
        }
        if (target.getRawUserInfo() != null) {
            throw new IllegalArgumentException(
                "Credentials in URI are forbidden");
        }

        String safeLabel =
            SafeHeaderLabel.requireValid(clientLabel);

        return HttpRequest.newBuilder(target)
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .header("X-Client-Label", safeLabel)
            .GET()
            .build();
    }

    public static void main(String[] args) {
        HttpRequest request = buildRequest(
            URI.create(
                "https://api.example.test/lessons/42"),
            "lesson-42"
        );

        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        // Example constructs HttpRequest only; does not send.
        System.out.println("Method: " + request.method());

        // Use client.send(...) with a real test server,
        // while verifying TLS/redirect/auth policies.
    }
}
```

### Why Use High-Level APIs?

`HttpRequest.Builder.header` delegates header serialization and syntax validation to the library. Nothing concatenates raw strings like:

```java
// Anti-pattern:
"X-Client-Label: " + untrustedText + "\r\n"
```

### Remember

- Library APIs do not replace **application semantic allowlists**.
- `HttpClient` can throw `IllegalArgumentException` on invalid field names/values.
- `Authorization` headers still require log-leakage prevention and target/redirect validation.
- Never disable TLS peer verification just to make requests succeed.
- `example.test` is an illustrative hostname and does not imply a live API.

## 36. Java `HttpServer`: Server-Controlled Headers

Java SE sample for **localhost testing**:

```java
import com.sun.net.httpserver.Headers;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;

public final class SafeResponseHeaderDemo {
    private static final Map<String, String> ROUTES =
        Map.of(
            "dashboard", "/dashboard",
            "lessons", "/lessons"
        );

    static void handle(HttpExchange exchange)
            throws IOException {

        String key = exchange.getRequestURI().getRawQuery();
        // Example accepts raw query only as a fixed token.
        // Do not combine an unvalidated query parser here.
        String destination = ROUTES.get(key);

        if (destination == null) {
            sendProblem(exchange, 400, "Invalid redirect choice");
            return;
        }

        Headers response = exchange.getResponseHeaders();
        response.set("Location", destination);
        response.set("Cache-Control", "no-store");
        response.set("X-Request-ID", UUID.randomUUID().toString());

        // 303: redirect client to the corresponding resource.
        exchange.sendResponseHeaders(303, -1);
        exchange.close();
    }

    static void sendProblem(
            HttpExchange exchange, int status, String title)
            throws IOException {

        byte[] body = (
            "{\"title\":\"" + title + "\",\"status\":" +
            status + "}"
        ).getBytes(StandardCharsets.UTF_8);

        // title in demo is a server-chosen constant.
        // Never concatenate user input into JSON or headers.
        exchange.getResponseHeaders().set(
            "Content-Type",
            "application/problem+json; charset=utf-8");
        exchange.getResponseHeaders().set(
            "Cache-Control", "no-store");

        exchange.sendResponseHeaders(status, body.length);
        try (var out = exchange.getResponseBody()) {
            out.write(body);
        } finally {
            exchange.close();
        }
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8080), 0);
        server.createContext(
            "/choose", SafeResponseHeaderDemo::handle);
        server.start();

        System.out.println(
            "Demo only: http://127.0.0.1:8080/choose?dashboard");
    }
}
```

### How to Read This Example

- `ROUTES` is a constant allowlist.
- `Location` is always a server-selected relative route.
- No raw header concatenation occurs.
- `X-Request-ID` is server-generated.
- Error titles are constants; raw queries are never echoed.
- Java `HttpServer` relies on its underlying HTTP parser; it does not prove every malformed message reaches the handler.
- The server is **loopback HTTP demo only**, with no auth/TLS; never expose publicly or send real credentials.
- Query parsing here is deliberately minimal to highlight the allowlist, not a general URL query parser pattern.
- Production requires frameworks/gateways with header byte/count/timeout limits and compliant serializers.

## 37. Java Test: Rejecting CR, LF, CRLF, and Control Characters

Pure Java unit tests can run **without sending raw traffic to any website**.

```java
public final class HeaderLabelTests {
    private static void accept(String value) {
        SafeHeaderLabel.requireValid(value);
    }

    private static void reject(String value) {
        try {
            SafeHeaderLabel.requireValid(value);
            throw new AssertionError(
                "Expected rejection");
        } catch (IllegalArgumentException expected) {
            // PASS: invalid input was rejected.
        }
    }

    public static void main(String[] args) {
        accept("lesson-42");
        accept("request_123");

        reject("");
        reject("a\r\nb");
        reject("a\rb");
        reject("a\nb");
        reject("a\tb");
        reject("a\u0000b");
        reject("a b");
        reject("a".repeat(65));

        System.out.println("Header label validation passed.");
    }
}
```

### Expectations

- Valid values pass the helper.
- Non-conforming values are rejected.
- No network requests are sent.
- Tests require no real exploit payloads or credentials.

### Also Test at the Integration Layer

HTTP/server libraries may reject invalid values **before handler code executes**. Hence unit tests and integration tests measure different layers.

## 38. Testing Percent-Decoded Values Before Header Insertion

Example processing a query value:

```java
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

public final class QueryToHeaderPolicy {
    static String validatedLabel(String encodedValue) {
        // URLDecoder applies application/x-www-form-urlencoded rules.
        // Use only when input matches form/query context handled by this API.
        String decoded = URLDecoder.decode(
            encodedValue,
            StandardCharsets.UTF_8
        );

        return SafeHeaderLabel.requireValid(decoded);
    }

    public static void main(String[] args) {
        System.out.println(validatedLabel("lesson-42"));

        try {
            validatedLabel("hello%0D%0Aworld");
            throw new AssertionError("Must reject");
        } catch (IllegalArgumentException expected) {
            System.out.println(
                "Decoded control characters rejected");
        }
    }
}
```

### Important Notes

- `URLDecoder` follows form-encoding rules: `+` becomes space; do not use it as a universal URI path decoder.
- In real frameworks, query parameters are often **already decoded**. Do not decode a second time.
- Validate **the value that will actually be used** before inserting into headers.
- Never log raw URLs/queries containing secrets.
- Percent-encoded CRLF in a URL does not break HTTP framing itself; the danger is when the application misuses **the decoded value**.

## 39. Frameworks and Header APIs: Verify, Do Not Blindly Trust

Common header mechanisms in Java web frameworks:

- Spring `ResponseEntity` / `HttpHeaders`.
- Jakarta Servlet `HttpServletResponse.setHeader`.
- JAX-RS `Response.ResponseBuilder`.
- Netty/Vert.x or other HTTP frameworks.
- Java `HttpClient`.
- Maintained reverse proxies/gateways.

### Questions to Verify

1. Are header names/values checked for CR/LF/NUL?
2. Does the request parser reject malformed headers?
3. Does the `Location` builder control schemes/hosts?
4. How does the cookie builder handle escaping and flags?
5. Do any routes write raw HTTP bytes directly to sockets?
6. Did older versions of the framework perform silent normalization?
7. Do proxies transform/rewrite headers?
8. Does HTTP/2 → HTTP/1.1 translation reject invalid fields?
9. Is raw user input logged when validation fails?
10. Are tests re-run after every runtime/framework/proxy upgrade?

### Never Say "The Framework Is Safe So We Don't Need to Validate"

Even if a framework blocks CRLF during header serialization, code can still introduce **open redirects, wrong CORS policies, overly broad cookie scopes, or cache poisoning** using syntactically valid yet semantically wrong values.

## 40. Reverse Proxy/CDN: "One Correct Parser" Is Not Enough

Example architecture:

```mermaid
flowchart LR
    C[Client] -- "HTTP/2 or HTTP/3" --> E[CDN]
    E -- "HTTP/1.1" --> G[Gateway]
    G -- "HTTP/1.1" --> A[App]
    E --> EL[(Edge log)]
    G --> GL[(Gateway log)]
```

### Minimum Policies

- Keep proxy/server versions patched for security.
- Reject malformed header names/values.
- Bound total header bytes/count.
- Prevent untrusted input from becoming raw `Location`/`Set-Cookie`.
- Normalize `Host`/`Forwarded` per trusted proxy policy.
- Never forward ambiguous framing.
- Test across HTTP/1.1, HTTP/2, and HTTP/3 paths equally.
- Never log raw malformed requests containing tokens/PII.
- Monitor parser errors and invalid upstream responses.

### NGINX/Envoy/HAProxy Share No Universal Syntax

Never copy directives blindly across proxies. Check **version, modules, HTTP mode, and rewrite/header manipulation behaviors**, and test live responses.

A reverse proxy can block many bad inputs, yet **cannot validate the semantics of application-generated header values** without explicit policies.

## 41. Appropriate Status Codes and Errors

CRLF injection has no single dedicated status code. Outcomes vary depending on where detection occurs.

| Case | Potentially Appropriate Result |
| --- | --- |
| Syntactically invalid request header field | `400 Bad Request` |
| Request header fields too large | `431 Request Header Fields Too Large` |
| Request target too long | `414 URI Too Long` |
| Application input fails field schema | `400` or `422` per API contract |
| Caller tries redirecting to disallowed target | `400`/`403` per policy |
| Server app tries creating invalid response header | Server error/exception requiring fix; do not echo raw value |
| Reverse proxy receives malformed upstream response | May return `502 Bad Gateway` per implementation |
| Parser cannot recover framing state | May close connection/reset stream without always sending an HTTP response |

### Distinguishing `400` and `500`

If a client sends a malformed request, `400` fits. If the server receives a valid request and **generates an invalid response itself** due to a bug, that is a **server-side error** to fix—never blame the client.

### Safe Error Response

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Invalid header-related input","status":400}
```

Never echo raw CRLF/queries/tokens into error responses or logs.

## 42. Behavior When Encountering Malformed Headers

When a parser sees syntactically invalid request headers, the principle is **never process under an ambiguous interpretation**.

### Servers and Proxies Should Consider

- Reject early per HTTP protocol.
- Never let malformed messages reach business handlers.
- Never forward raw bytes upstream after "partially fixing" them.
- Never keep reusable connections alive once framing is untrusted.
- Bound header read bytes/duration.
- Return a concise error status if a valid response can still be emitted.
- Log sanitized error details.
- Test parser behaviors guaranteed by the framework.

### Do Not Ignore Invalid Characters

An overly "lenient" parser may appease old clients yet diverge from upstream/downstream layers. **Consistency across recipients outweighs trying to tolerate every malformed request.**

## 43. Data Transformed Across Multiple Encoding Layers

A string might pass through:

```text
User input
  -> JSON escaping
  -> HTTP body
  -> JSON parsing
  -> URL percent decoding
  -> header construction
  -> HTTP serialization
  -> gateway forwarding
```

### Each Layer Has Its Own Grammar

- JSON string escape: `\r`/`\n` can be valid content.
- URI query: `%0D%0A` is percent encoding.
- HTTP/1.1 headers: CRLF acts structurally.
- HTML: `<`/`>` need HTML-context escaping.
- Logs: newlines can terminate records.
- SQL: use parameterization, not "strip CRLF."

### Conclusion

**Escape for the specific output context and validate per field contract.** A JSON-escaped string is not inherently safe for HTTP headers, nor is a URL-encoded string automatically safe for HTML.

## 44. Ordered Safe Control Model

```mermaid
flowchart TD
    A[Untrusted input] --> B[Parse with standard library]
    B --> C[Decode/normalize once per policy]
    C --> D{Schema and length pass?}
    D -- No --> X[400/422 sanitized error]
    D -- Yes --> E{Does target header need this input?}
    E -- No --> F[Keep in body/data context]
    E -- Yes --> G[Validate per field-specific grammar]
    G -- No --> X
    G -- Yes --> H[HTTP header builder/serializer]
    H --> I[Proxy/gateway verifies field validity]
    I --> J[Client receives valid message]
```

### Order Matters

1. Parse the request via the HTTP stack.
2. Decode/normalize per contract (never repeat arbitrarily).
3. Validate types, lengths, characters, and business semantics.
4. When emitting headers, apply field-specific grammars/allowlists.
5. Use HTTP builder APIs; never raw concatenation.
6. Validate protocol translation at proxies.
7. Test serialization end-to-end.
8. Log error codes/route templates, never raw inputs.

## 45. Threat Model for a Learning Website

Suppose a system has:

- A login page redirecting to `/dashboard`.
- An API serving lesson files with `Content-Disposition`.
- A profile page reflecting the learner's name in a custom debug header.
- A gateway attaching `X-Request-ID`.
- A CDN caching certain lesson responses.
- Centralized logging/tracing.

### Assets

- Session cookies.
- Access tokens.
- Private link URLs.
- Unpublished lesson materials.
- Account/tenant access permissions.
- Integrity of HTTP responses and audit logs.

### Surfaces to Evaluate

| Location | Untrusted Value | Potential Consequence | Defense |
| --- | --- | --- | --- |
| Login redirect | `next` | Open redirect/header injection | Target allowlist and builder |
| Download response | Filename from DB | Broken header syntax | `Content-Disposition` builder |
| Cookie issuance | Session metadata | Wrong cookie scope | Cookie API and fixed policy |
| CORS | Client-sent `Origin` | Overly broad origin reflection | Allowlist and CORS middleware |
| Gateway | Forwarded headers | Routing/scheme spoofing | Trusted proxy filter |
| Proxy translation | H2/H3 fields | Malformed H1 output | Validate and re-serialize |
| Access logs | `User-Agent`, raw URL | Log forging | Structured logs/allowlist |
| Cache | User-controlled response fields | Wrong cache policy/key | Fixed `Cache-Control` and partitioning |

### Limits of TLS

Even when client and CDN use proper TLS, a response with malformed headers generated by the app can still break **the receiver after TLS terminates**. Protocol safety must be enforced inside the application/proxy.

## 46. 50-Case Test Matrix

| Case | Input/Scenario | Result to Verify |
| --- | --- | --- |
| T1 | Custom header value contains allowlist chars only | Accepted |
| T2 | Value contains CR followed by LF | Rejected |
| T3 | Value contains CR only | Rejected |
| T4 | Value contains LF only | Rejected |
| T5 | Value contains NUL | Rejected |
| T6 | Value contains HTAB disallowed by narrow schema | Rejected |
| T7 | Empty header value in required field | Rejected |
| T8 | Value exceeds max length | Rejected |
| T9 | Field name violates token grammar | HTTP API/parser rejects |
| T10 | Whitespace between field name and colon | HTTP/1.1 parser rejects per rule |
| T11 | Header line uses `obs-fold` | Not forwarded ambiguously; rejected per policy |
| T12 | Query containing `%0D%0A` gets decoded | Final validation rejects CRLF |
| T13 | Pre-decoded query decoded again | Double decoding bypass prevented |
| T14 | Literal text `\r\n` without raw CRLF | Representation distinguished properly |
| T15 | JSON body contains valid newlines | Body content not needlessly banned |
| T16 | DB data containing CRLF enters custom header | Validated at output boundary |
| T17 | `Location` from route allowlist | Redirects only to approved target |
| T18 | `Location` contains disallowed external host | Open redirect rejected |
| T19 | `Location` receives value with control chars | Rejected, not reflected |
| T20 | `Set-Cookie` value from raw user text | Never raw-concatenated; cookie builder used |
| T21 | Invalid cookie name | Rejected |
| T22 | Filename contains CRLF | Raw `Content-Disposition` not emitted |
| T23 | Filename contains quotes/path separators | Escaped/sanitized per file policy |
| T24 | `Access-Control-Allow-Origin` reflects input | Only allowlisted origins allowed |
| T25 | User-controlled `Cache-Control` | Prevented from altering cache policy |
| T26 | Spoofed `Host`/`X-Forwarded-Host` | Trusted host/proxy validation |
| T27 | Client sends `X-Request-ID` with newlines | Generate/validate ID independently |
| T28 | Logging raw `User-Agent` with newlines | JSON encoding prevents forged log records |
| T29 | Error response for malicious raw query | Sanitized problem response |
| T30 | Java `HttpRequest.Builder.header` receives invalid value | Rejects, never emits raw CRLF |
| T31 | Java client enforces HTTPS host allowlist | Never sends secrets to wrong target |
| T32 | Malformed HTTP/1.1 start-line | Parser rejects before handler |
| T33 | HTTP/1.1 header section exceeds limit | `431`/appropriate parser rejection |
| T34 | HTTP/1.1 request target too long | `414`/appropriate parser rejection |
| T35 | Conflicting HTTP/1.1 framing | Rejected, no desync |
| T36 | HTTP/2 uppercase field name | Malformed message handled properly |
| T37 | HTTP/2 value contains CR/LF/NUL | Malformed field rejected |
| T38 | HTTP/2 pseudo-header wrong order/count | Rejected |
| T39 | HTTP/3 large QPACK decoded headers | Budget enforced, rejected per policy |
| T40 | H2/H3 → H1 translation | Never creates raw invalid field lines |
| T41 | CDN and origin run different parsers | End-to-end tests show no differentials |
| T42 | Invalid upstream response headers | Proxy rejects/never forwards bad response |
| T43 | HTTP 400 error | Does not leak raw headers/tokens |
| T44 | HSTS/TLS enabled | Not treated as header validation substitute |
| T45 | `Authorization`/`Cookie` in malformed request | Raw secrets not logged |
| T46 | Response has `Content-Disposition` | Safe download filename |
| T47 | Unicode/newlines in display name | Kept in body; headers use permitted representation only |
| T48 | Data double-decoded between edge/app | Cannot bypass validation/canonicalization |
| T49 | Proxy normalizes `obs-fold` while origin disagrees | Consistently rejected/normalized per protocol |
| T50 | Framework/proxy upgraded | Regression tests continue passing |

### Suggested Assertions

```text
rejectsCrLfInApplicationHeaderValue()
rejectsStandaloneCrAndLf()
rejectsControlCharactersForCustomHeader()
rejectsUntrustedHeaderNames()
doesNotDoubleDecodeQueryBeforeHeader()
doesNotReflectRawNextInLocation()
doesNotExposeRawFilenameInContentDisposition()
doesNotEchoRequestIdWithoutValidation()
doesNotLogForgedNewlineRecords()
rejectsMalformedH2HeadersBeforeH1Translation()
doesNotForwardAmbiguousH1Framing()
usesSanitizedErrorsForMalformedRequests()
```

These lines are **test ideas**, not function names from an existing library.

## 47. Practicing Safe Testing in Owned Environments

You can learn CRLF injection **without sending malformed traffic to unauthorized services**.

### Lab 1: Java Unit Tests

1. Implement `SafeHeaderLabel.requireValid` from Section 34.
2. Pass `"lesson-42"`.
3. Pass values containing `\r`, `\n`, `\r\n`, `\t`, and NUL.
4. Verify only valid values are accepted.
5. Verify error messages never include the raw input.

### Lab 2: Response Header Builder

1. Run `SafeResponseHeaderDemo` on localhost.
2. Access an allowlisted route.
3. Observe `Location` selected from the fixed route table.
4. Send a choice outside the allowlist.
5. Verify `400` and no unexpected headers emitted.
6. Never use real credentials in demos.

### Lab 3: Query Decoding

1. Run `QueryToHeaderPolicy` from Section 38.
2. Verify `hello%0D%0Aworld` is rejected **after decoding**.
3. Test inputs containing `+` to understand form-decoding semantics.
4. Never re-decode queries already decoded by the framework.
5. Never copy decoded data into raw header strings.

### Lab 4: Test Proxy Integration

1. Use an authorized test harness in staging.
2. Test parser limits and malformed header rejection per protocol.
3. Test both HTTP/1.1 and HTTP/2/3 paths if supported.
4. Verify the edge never forwards ambiguous messages to the backend.
5. Verify error logs contain no tokens or raw inputs.
6. Never probe public production endpoints with desynchronization payloads.

## 48. Checklist for Java Developers

### Receiving Requests

- [ ] HTTP parser/container is updated and strictly configured.
- [ ] Request target, header count/bytes, and timeouts are bounded.
- [ ] Malformed field names/values are rejected.
- [ ] Ambiguous `obs-fold` between proxy/origin is rejected.
- [ ] Single clear URI decoding/normalization policy exists.
- [ ] Queries/paths are never arbitrarily decoded multiple times.
- [ ] `Host`/`Forwarded` are trusted only from authorized sources.
- [ ] Raw malformed requests are never printed to logs.

### Emitting Responses

- [ ] Header names are controlled constants/enums.
- [ ] Header values are validated against **field-specific grammars**.
- [ ] Never raw-concatenate `"Header: " + value + "\r\n"`.
- [ ] `Location` is derived from route/host allowlists.
- [ ] `Set-Cookie` uses cookie builders with proper flags.
- [ ] `Content-Disposition` uses appropriate filename builders/encoding.
- [ ] CORS origins are allowlisted, never reflected blindly.
- [ ] Cache policy is server-controlled.
- [ ] Error responses never echo raw headers/queries/credentials.

### Multi-Hop Deployment

- [ ] HTTP/2/3 → HTTP/1.1 translation is tested.
- [ ] Proxies reject malformed fields and conflicting framing.
- [ ] TLS termination points are mapped.
- [ ] Host/authority/SNI routing is consistent.
- [ ] Connections are never reused after uncertain framing.
- [ ] CDN/gateway/app enforce matching header limits.
- [ ] Tests re-run after proxy/runtime/library upgrades.
- [ ] Telemetry tracks parser errors without leaking secrets.

## 49. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "All newlines in an app are dangerous." | Bodies/text can legitimately contain newlines |
| "Deleting CR and LF from all inputs suffices." | Requires field-specific validation and standard parsers/serializers |
| "Java HTTP libraries automatically fix business bugs." | They handle syntax; redirect/cookie/CORS semantics still need review |
| "User-chosen header names are safe if values are clean." | Header names must also be controlled |
| "Field names with spaces before the colon are fine." | Invalid under HTTP/1.1 syntax |
| "obs-fold is the modern standard for multiline headers." | Obsolete; senders must not emit it |
| "A CRLF inside a JSON body always breaks headers." | Body framing is separate; injection requires flawed output/parsing |
| "Response splitting and XSS are the same." | Protocol boundaries and HTML parsers differ |
| "Request smuggling is just injecting CRLF." | Involves broader parser differentials/framing causes |
| "`Location` only needs CRLF blocked." | Still have open redirects, schemes/hosts, and credential forwarding |
| "If a cookie has Secure, raw Set-Cookie strings are safe." | Cookie flags don't replace serialization validation |
| "`Content-Disposition` filenames are trusted data." | Client/DB filenames need validation/encoding |
| "A syntactically valid CORS origin is authorized." | Needs a policy allowlist |
| "Proxies trust any `X-Forwarded-Host`." | Trust only trusted proxies |
| "Trace IDs can echo any client-sent value." | Needs grammar/length limits or server-generated IDs |
| "Log injection is header injection." | Different boundaries are corrupted |
| "HTTP/2 lacks CRLF framing so needs no field validation." | Still has field validity and H1 translation |
| "HTTP/3 uses TLS so header injection can't happen." | TLS doesn't validate application output |
| "An edge WAF is enough; origin can parse differently." | Parser consistency is mandatory |
| "Gateways can forward malformed headers for backend cleanup." | Increases differential/desync risks |
| "Oversized headers always return 413." | `431` is dedicated to oversized header fields |
| "Malformed upstream responses are client 400 errors." | Upstream/server fault; proxies return `502` |
| "Always log the raw request on parser errors." | May leak tokens and allow log forging |
| "Enabling HSTS and CSP solves everything." | They address separate security layers |
| "Data fetched from the database is already trusted." | Must validate at the output boundary |
| "One HTTP/1.1 integration test covers H2/H3." | Translation/field rules differ |
| "Sanitizing with `replace` guarantees total safety." | Can alter semantics and miss other conditions |
| "Seeing HTTP 200 means no parser ambiguity." | Must inspect all hops and framing |

## 50. Self-Check Questions and Exercises

**Question 1.** What ASCII byte values do CR and LF have?

**Question 2.** In HTTP/1.1, which components does CRLF separate?

**Question 3.** What does the blank CRLF line after fields signify?

**Question 4.** Why should user data never be concatenated directly into raw header lines?

**Question 5.** Is `%0D%0A` in a request target automatically raw CRLF in the header section?

**Question 6.** How can double decoding create discrepancies between gateway and application?

**Question 7.** Why is validation needed **after decoding** and right before header output?

**Question 8.** How do checks for field names and field values differ?

**Question 9.** What is `obs-fold` and how should security boundaries handle it?

**Question 10.** Why is whitespace before `:` in an HTTP/1.1 field name dangerous?

**Question 11.** How does response splitting differ from broader header injection?

**Question 12.** How does request smuggling differ from merely having an invalid custom header value?

**Question 13.** What risks can `Location` carry even without CRLF?

**Question 14.** Why should you not concatenate raw cookie values into `Set-Cookie`?

**Question 15.** How should filenames in `Content-Disposition` be handled?

**Question 16.** Should `Access-Control-Allow-Origin` reflect every `Origin`?

**Question 17.** How should a client-supplied `X-Request-ID` containing newlines be handled?

**Question 18.** Does log injection cause HTTP header injection? Distinguish their primary effects.

**Question 19.** Should all newlines inside JSON bodies be prohibited?

**Question 20.** Why is `replace("\r","").replace("\n","")` insufficient to guarantee safety?

**Question 21.** Do HTTP/2/3 use raw CRLF line delimiters like HTTP/1.1?

**Question 22.** What must H2/H3 → H1 translation verify?

**Question 23.** Does HTTPS/TLS prevent applications from generating invalid headers?

**Question 24.** Name three security-sensitive headers needing field-specific validation.

**Question 25.** Why is Java `HttpRequest.Builder.header` safer than raw socket concatenation?

**Question 26.** Which status should a request with malformed field syntax usually receive if the server can respond?

**Question 27.** Is a malformed raw response header created by the server a client `400` error?

**Question 28.** Why should raw malformed requests not be written to logs?

**Question 29.** When a server parser loses its ability to determine message boundaries, should it reuse the connection?

**Question 30.** Name at least six controls to prevent CRLF injection on a Java API behind a CDN/gateway.

### Suggested Answers

1. CR is `0x0D`; LF is `0x0A`.
2. Terminates the start-line and header field lines in HTTP/1.1.
3. Marks the end of the header section; content begins per applicable message framing.
4. Untrusted CRLF can act as delimiters if a raw serializer lacks checks.
5. No; it is percent-encoded data until a layer decodes it.
6. Two layers can operate on different representations, making validation/routing/output inconsistent.
7. Because control characters may surface only after decoding; target fields also have specific grammars.
8. Field names need token grammar and allowed names; values need field-specific format/length.
9. Legacy header line folding; senders should not emit it, and security boundaries should reject it to prevent differentials.
10. Different parsers may trim or reject, causing divergent field interpretation.
11. Header injection creates/alters invalid fields; response splitting is a more severe boundary failure across response/header/body.
12. Smuggling requires components disagreeing on request boundaries, not just any invalid header.
13. Open redirects, host/scheme changes, credential leaks, redirect loops.
14. Can corrupt syntax/cookie attributes and leak sessions or create unintended headers.
15. Use appropriate builders/encoders, check chars/length, prefer server-generated filenames.
16. No; allow only origins on a policy allowlist.
17. Reject or generate a fresh correlation ID; never echo/log raw values.
18. Not synonymous. Log injection breaks log record boundaries; header injection breaks HTTP fields.
19. No; JSON/text can legitimately contain newlines, banned only when entering incompatible header contexts.
20. Misses other controls/decoding/semantics and can alter data meaning.
21. No; they use binary/framed representations and their own field validity rules.
22. Pseudo-headers, names/values, prohibited fields, Host/authority, framing, header limits, serialization.
23. No; TLS protects wire bytes, not business/header semantics.
24. For example: `Location`, `Set-Cookie`, `Content-Disposition`, `Access-Control-Allow-Origin`.
25. The library enforces serialization/syntax; code still needs semantic allowlists.
26. `400 Bad Request` when the HTTP parser can still emit a response.
27. No; invalid server output is a server/upstream fault, handled as a server failure.
28. Can contain credentials/control bytes/PII and enable log forging.
29. No, once framing is untrusted; close/reset per protocol.
30. For example: standard HTTP parser, consistent URI normalization, header name/value validation, `Location` allowlist, cookie builder, `Content-Disposition` builder, safe H2/H3 translation, proxy rejecting malformed fields, structured logging, regression tests.

## Key Takeaways

- **CR = `0x0D`, LF = `0x0A`; CRLF separates lines and terminates the header section in HTTP/1.1.** These control bytes are protocol structure, never harmless text at raw message boundaries.
- **CRLF injection happens when untrusted data is interpreted as HTTP syntax**, typically via manual header string concatenation or weak parsers/serializers.
- **`%0D%0A` in a URL does not create a new HTTP header by itself.** Risk arises if a layer decodes it to CR/LF and passes it unvalidated into headers.
- **Header injection, response splitting, request smuggling, and log injection differ** in which boundary they corrupt, even when all involve control characters.
- **Header names must be valid, and values must obey field-specific grammars**; reject invalid input instead of stripping CR/LF and continuing.
- **`Location`, `Set-Cookie`, `Content-Disposition`, CORS, and caching headers** need both syntax and semantic checks—especially redirect hosts, cookie scope, and cache policies.
- **Java code should use HTTP header/cookie/redirect builders** instead of raw socket strings, keep route/host allowlists, and validate data at output boundaries.
- **HTTP/2 and HTTP/3 do not use CRLF as HTTP/1.1 framing**, yet field validity and H2/H3 → H1 translation remain critical security boundaries.
- **HTTPS, HSTS, CSP, cookie flags, and WAFs do not replace header validation**; they protect distinct layers.
- **Never log raw malformed requests**, as tokens/PII and newlines can leak secrets or forge log records.
- **Maintain consistent parsing across every hop** from CDN to gateway and application; never forward malformed messages or reuse desynchronized connections.

Whenever an input may appear in an HTTP header, ask: **"Has this value been parsed/decoded exactly once? Which field's grammar does it belong to? Are there CR/LF/control characters or out-of-policy redirect/cookie/cache targets? Which serializer builds the field? Do proxy and origin interpret the message identically?"** Answering all of these preserves HTTP request–response boundaries and stops CRLF injection from becoming a real vulnerability.
