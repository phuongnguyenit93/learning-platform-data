# Header injection

## 1. When data becomes header structure

A report export API receives a filename from the user and places that name into a response header. Another service receives metadata from a partner and turns it into headers when calling an upstream service. In both cases, application data has reached a protocol boundary.

**Header injection** is a flaw allowing untrusted data to alter headers beyond the application's intended scope: creating new fields, modifying existing field structure, or affecting how receiving components interpret the message.

In HTTP/1.1, a typical cause is letting line-ending characters enter header values without safe handling. However, this topic is not just finding `%0d%0a` strings. You must control field names, values, sub-parameters, occurrence counts, header-setting authority, and how components translate protocols.

In security requirements design, the goal is maintaining an invariant:

> Data from clients, partners, or data stores must not create header structure or protocol control authority outside the server-permitted contract.

A syntactically valid header is also not inherently trustworthy in provenance. Hence, distinguish **structural safety** from **authority to decide header content**.

## 2. CR/LF injection mechanics in HTTP/1.1

Two characters are commonly referenced:

| Character | Name | Common representations |
|---|---|---|
| CR | Carriage return | `\r`, byte `0x0D`, percent-encoding `%0D` |
| LF | Line feed | `\n`, byte `0x0A`, percent-encoding `%0A` |

In the line-oriented HTTP/1.1 representation, each field is written in a structure similar to:

~~~text
Field-Name: field-value<CR><LF>
~~~

An empty line terminates the header section. If an untrusted value is concatenated directly into this representation, control characters can be interpreted as protocol boundaries.

Unsafe example in a hand-rolled HTTP writer:

~~~java
writer.write("X-Report-Label: " + requestedLabel + "\r\n");
~~~

If the value after application decoding steps is:

~~~text
monthly<CR><LF>X-Demo: injected
~~~

A vulnerable parser may see:

~~~http
X-Report-Label: monthly
X-Demo: injected
~~~

`<CR>` and `<LF>` in the illustration are descriptive notations, not literal text characters that an HTTP parser automatically turns into newlines. Exploitability depends on the writing component, parser, and intermediary layers.

RFC 9110 defines CR, LF, and NUL inside field values as invalid and dangerous; on the receiving side, the RFC permits rejecting or replacing them with SP before further processing. For application data about to be placed into headers, this lesson adopts the policy of **rejecting invalid input**, rather than silently altering values. [RFC 9110, Section 5.5](https://www.rfc-editor.org/rfc/rfc9110.html#section-5.5)

Do not check only for the `\r\n` pair. Standalone CR, standalone LF, or NUL must also be considered; parsers may react differently to each.

### Header injection and response splitting

Adding an unintended field is header injection. If data also breaks the header/body boundary or creates another response message in the processing stream, it can lead to **HTTP response splitting**.

OWASP describes response splitting as a situation where untrusted data enters a response header and the underlying platform lets control characters alter response structure. Therefore, verify the actual stack rather than inferring that a careless snippet is always exploitable on every container. [OWASP HTTP Response Splitting](https://community.owasp.org/attacks/HTTP_Response_Splitting)

Reproducing multiple responses is not required to establish an anti-header-injection requirement. Merely letting a client create headers outside permitted scope is already a contract violation needing remediation.

## 3. Distinguishing related risks

| Situation | Core issue | Why distinguish |
|---|---|---|
| CR/LF in value creates extra field | Structural header injection | Needs validation and proper header-writing APIs |
| Client sends `X-Internal-Role: admin` | Trust-spoofed header | Can be dangerous without newlines if backend trusts client |
| Client controls `Host` used to build links | Host header poisoning or URL construction bug | Needs trusted origin source, not just CR/LF filtering |
| Redirect to unintended URL | Open redirect | A single-line `Location` can still violate policy |
| Cookie value affects cookie attributes | Cookie grammar injection | Needs cookie API/structure and attribute policy |
| Proxies interpret request framing differently | Request smuggling | Involves parsers and headers, yet distinct from CR/LF reflection |
| Input forges fake log lines | Log injection | Needs separate log-format handling |
| Data enters email headers | Email header injection | MIME/email has different grammar and folding than HTTP |

A good security requirement can link these risks without using one measure to claim all are solved.

For instance, forbidding CR/LF does not stop a client from sending a completely syntactically valid `X-Tenant-ID`. If the backend uses it to decide the tenant without verifying provenance, the problem remains.

## 4. Identifying sources, sinks, and owners

Sources can include query parameters, JSON, path parameters, client headers, imported files, partner configs, and values stored in the database.

Sinks to control:

| Sink | Data that may enter | Decision required |
|---|---|---|
| Custom response headers | Request ID, label, metadata | Fixed name, value grammar, and length |
| `Content-Disposition` | Download filename | Parameterized API, filename policy |
| `Location` | Redirect target | URI validation and target authorization |
| `Set-Cookie` | Cookie value and attributes | Grammar-compliant value; server-managed attributes |
| Outbound HTTP client calls | Metadata and credentials | Header name mapping, forwarding rights, and destination binding |
| Gateway/proxy | Routing or identity headers | Trusted source and overwrite/remove policy |
| Background jobs | Previously stored metadata | Validate when creating header; do not trust stored data by default |
| Mail composer | Subject, address, and display name | Dedicated email API; no raw header concatenation |

Data flow model:

~~~mermaid
flowchart LR
    A[Client, partner, stored data] --> B[Parse and decode per contract]
    B --> C[Per-field validation]
    C --> D[Check authority to set or forward header]
    D --> E[Structured header API]
    E --> F[Server or HTTP client]
    F --> G[Proxy and final recipient]
~~~

Owners must be clearly specified:

- The application decides which business fields become headers.
- The HTTP server/client handles protocol serialization and applies library checks.
- The gateway manages infrastructure-owned headers.
- Operations verifies the deployed proxy chain, protocols, and limits.

Avoid vague contracts like “the framework will filter it” without specifying where rejection occurs, what gets modified, and error behavior.

## 5. Checking the right representation at the right time

A request may carry data in percent-encoded or JSON-escaped form. Searching solely for the literal `%0d%0a` substring on the raw request does not prove the final value is safe.

Example:

~~~text
Query parameter:
label=monthly%0D%0AX-Demo%3Ainjected

After appropriate framework decoder:
monthly<CR><LF>X-Demo:injected
~~~

With JSON:

~~~json
{
  "label": "monthly\r\nX-Demo: injected"
}
~~~

The JSON parser produces CR/LF in the resulting string. Data must be checked before use at the sink, even though the raw JSON contained backslash-escape characters rather than literal CR/LF.

Conversely:

~~~json
{
  "label": "%0D%0A"
}
~~~

JSON does not call for percent-decoding this string. If the contract treats this as literal text, do not decode further just because it looks like URI encoding. If a field permits only ASCII identifiers, `%` can be rejected by the grammar without invoking a new decoder.

### Double decoding

A variant like `%250D%250A` can become `%0D%0A` after one percent-decoding pass, then CR/LF after a second pass. Requirements must specify who decodes which layer and prohibit re-decoding the same layer outside contract.

The flow should be:

1. Enforce resource limits before parsing or decoding.
2. Parse/decode the exact published protocol layer.
3. Apply the grammar for data entering the header.
4. Build headers using framework APIs.
5. Do not transform values in ways that could introduce delimiters after validation.

Do not use “decode until unchanged” as an anti-injection algorithm.

### Characters other than newline

An ASCII identifier profile may reject all control characters, whitespace, and characters outside the permitted alphabet. This is a stricter application policy than general HTTP grammar.

Do not infer that every Unicode newline character is an HTTP delimiter identical to CR/LF. If a library might convert them, examine that conversion step; otherwise, apply field rules rather than claiming all Unicode representations share the same exploitation mechanism.

## 6. Three control layers when creating headers

### 6.1. Authority to choose field names

Do not expose a request map that clients can turn directly into arbitrary response headers:

~~~java
// Lacks control over authority to set header names and content.
for (var entry : requestedHeaders.entrySet()) {
    response.setHeader(entry.getKey(), entry.getValue());
}
~~~

Such an API can allow modifying security, cache, or cookie headers even without CR/LF.

If business logic needs finite options, map options to fixed field names owned by the server. HTTP field name comparisons must respect case-insensitivity; do not let `x-tenant-id` and `X-Tenant-ID` traverse two different policy branches.

### 6.2. Value grammar and length

Each field needs its own profile. For example:

| Illustrative header | Profile |
|---|---|
| `X-Correlation-ID` | 1–64 ASCII alphanumeric, dot, underscore, hyphen characters; first character alphanumeric |
| `X-Report-Version` | Server-generated value from typed version |
| `Content-Disposition` | Disposition and parameters built per dedicated grammar |
| `Location` | URI-reference compliant with redirect policy |
| `Authorization` for partner calls | Workload credential, never taken from arbitrary client input |

A function checking only “no CR/LF” is a useful baseline, but does not replace grammar for `Location`, cookies, or a parameter inside `Content-Disposition`.

Limits must consider values, field counts, and total header size after serialization. When parameters use Unicode encoding, encoded length can exceed input string length.

### 6.3. Header-building APIs

Use server or HTTP client header APIs instead of writing raw protocol lines to sockets. Business validation and header-name controls remain necessary.

Do not enable or create a fallback path that bypasses library checks on error. A builder rejecting a value is a signal to handle the input or configuration, not a reason to switch to writing raw bytes.

## 7. Java example with correlation ID

Suppose the system allows clients to provide a correlation ID for tracing. This ID is not used for authentication, authorization, or as a business idempotency key.

Illustrative profile:

- Field absent: server generates a new ID.
- Field present: single value only, matching alphabet and max 64 characters.
- Multiple values or invalid value: reject per contract.
- Returned header has a fixed name.
- After constructing the valid type, perform no further decoding or trimming.

~~~java
import java.util.List;
import java.util.Objects;
import java.util.UUID;
import java.util.regex.Pattern;

public record CorrelationId(String value) {
    private static final Pattern ALLOWED =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");

    public CorrelationId {
        if (value == null
                || value.length() > 64
                || !ALLOWED.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid correlation ID");
        }
    }

    public static CorrelationId fromExternal(List<String> values) {
        Objects.requireNonNull(values, "values");

        if (values.isEmpty()) {
            return new CorrelationId(UUID.randomUUID().toString());
        }

        if (values.size() != 1) {
            throw new IllegalArgumentException(
                    "Multiple correlation IDs are not accepted");
        }

        return new CorrelationId(values.get(0));
    }
}
~~~

The adapter reads the value list from the framework's header API, applies the contract, and passes the valid object into processing.

Writing the response using the Servlet API, before the response is committed:

~~~java
CorrelationId correlationId = CorrelationId.fromExternal(incomingValues);
response.setHeader("X-Correlation-ID", correlationId.value());
~~~

Jakarta Servlet provides APIs such as `setHeader`, `addHeader`, and cookie APIs. Choose the API matching field semantics; how the container validates and handles errors still needs verification on the deployed configuration. [Jakarta HttpServletResponse](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpServletResponse.html)

When calling upstream with Java HTTP Client:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;

HttpRequest upstreamRequest = HttpRequest.newBuilder()
        .uri(URI.create("https://reports.example.invalid/internal/status"))
        .header("X-Correlation-ID", correlationId.value())
        .GET()
        .build();
~~~

The URI in the example is an illustrative address. Real targets must come from controlled configurations or registries, never trusting client-sent URLs by default.

`HttpRequest.Builder` checks names/values and may restrict certain headers; `header` appends a value while `setHeader` replaces previously set values for that name. This API layer adds protocol protection, not a replacement for the application's forwarding policy. [Java HttpRequest.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html)

If a proxy in front of the application folds values with commas, the correlation ID profile above will reject commas. Still, verify how each hop reads duplicate headers; calling an API that returns only the first value can hide information about additional values.

## 8. Content-Disposition: filename is a parameter, not a raw header

Report download features commonly generate headers like:

~~~http
Content-Disposition: attachment; filename="report.csv"
~~~

A user-supplied filename poses risks beyond containing CR/LF. Quotes, semicolons, or improper encoding can alter how parsers interpret parameters.

Direct concatenation to avoid:

~~~java
String contentDisposition =
        "attachment; filename=\"" + requestedFileName + "\"";

response.setHeader("Content-Disposition", contentDisposition);
~~~

That a container may reject CR/LF does not prove all parameter and filename issues are solved.

### Simple option: server-generated download name

If business logic does not need arbitrary download filenames, generate one from a typed ID and fixed extension:

~~~java
long reportId = authorizedReport.id();
if (reportId <= 0) {
    throw new IllegalStateException("Invalid report metadata");
}

String downloadName = "report-" + reportId + ".csv";

response.setContentType("text/csv; charset=UTF-8");
response.setHeader(
        "Content-Disposition",
        "attachment; filename=\"" + downloadName + "\""
);
~~~

`authorizedReport` in the example must be an already-authorized resource. A positive ID guarantees only the grammar of the generated name, not that the caller is permitted to download the report.

### When Unicode names are required

If Vietnamese or user-provided names must be preserved, requirements should include:

- Filename profile: length, rejected control characters, separators/paths, and disallowed names.
- A dedicated header parameter builder or encoder, at a supported version.
- How to generate an ASCII fallback if needed.
- Policy for using `filename*` and the corresponding charset.
- Behavior for values containing quotes, backslashes, semicolons, and percent signs.
- Size limits after encoding.

Example representation using the extended parameter mechanism:

~~~http
Content-Disposition: attachment; filename="report.csv"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.csv
~~~

RFC 6266 specifies `Content-Disposition` and filename parameters; RFC 8187 describes charset/language representations for appropriate HTTP parameters. Do not use HTML escaping or form URL-encoding as a general substitute for this grammar. [RFC 6266](https://www.rfc-editor.org/rfc/rfc6266.html), [RFC 8187](https://www.rfc-editor.org/rfc/rfc8187.html)

Encoding the entire header string destroys required structure. Encode only the component per exact grammar, after the value satisfies policy. A control sequence must not be silently accepted simply because it can be percent-encoded inside a parameter.

Download names and server-side file paths are also two distinct pieces of data. Never use a client-sent filename directly as a path to open files.

## 9. Location: a valid single line is not safe enough

`Location` holds the redirect target. Two independent requirements are:

1. The value does not break header structure.
2. The redirect target falls within permitted scope.

Forbidding only CR/LF still permits an external URL if the application reflects raw `next` into `Location`. That is an open redirect issue, even without creating a new field.

With finite destinations, mapping is usually clearer than accepting arbitrary URIs:

~~~text
option "reports" -> /app/reports
option "home"    -> /app
~~~

The server can set a selected fixed destination:

~~~java
response.setStatus(HttpServletResponse.SC_SEE_OTHER);
response.setHeader("Location", "/app/reports");
~~~

If dynamic URIs must be accepted, a parser and policies for scheme, origin, userinfo, relative forms, and edge cases are needed. Checking “starts with a slash” is insufficient because a URI-reference like `//host/path` means something different from the intended local path.

When building absolute URLs for email, OAuth, or account recovery, public origins should come from trusted configuration or a defined proxy trust mechanism. Do not blindly trust client-sent `Host` or `X-Forwarded-Host` merely because they lack newlines.

## 10. Cookies and server-owned headers

### Cookies

`Set-Cookie` has its own grammar for values and attributes. A semicolon can carry attribute-level meaning, not merely plain text in every position.

Requirements should stipulate:

- Use appropriate cookie APIs or builders.
- Cookie names and security attributes remain under server management.
- Values satisfy chosen grammar and encoding.
- `Domain`, `Path`, `Secure`, `HttpOnly`, and `SameSite` are not taken directly from arbitrary input.
- Each cookie is emitted per API semantics; do not concatenate multiple `Set-Cookie` headers into a comma-separated list.

`Set-Cookie` is a special case when handling multiple fields with the same name; do not mechanically apply list-folding rules. [RFC 9110, Section 5.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-5.3)

That a cookie API produces valid syntax does not mean any sensitive data may be stored in cookies. Session scope, integrity, and cookie lifecycles still require separate design.

### Security and cache headers

Headers such as `Content-Security-Policy`, `Access-Control-Allow-Origin`, or `Cache-Control` have critical control semantics. Clients must not arbitrarily modify them through a metadata field.

For instance, reflecting any single-line `Origin` into `Access-Control-Allow-Origin` does not become safe simply by blocking CR/LF. A dedicated CORS policy is needed.

Similarly, a valid cache header set by an unauthorized party can cause sensitive responses to be improperly cached or shared. Ownership must clarify whether the application, gateway, or CDN owns the final value.

## 11. Outbound headers and trust boundaries through proxies

A service often receives a request and then calls another service. Do not forward all incoming headers verbatim:

~~~java
// Lacks forwarding policy and may forward inappropriate privileges.
incomingHeaders.forEach((name, values) -> {
    for (String value : values) {
        outboundBuilder.header(name, value);
    }
});
~~~

Even if the HTTP client blocks invalid characters, this can accidentally forward credentials, routing headers, or client-asserted identities.

A forwarding policy must define:

| Field group | Illustrative policy |
|---|---|
| Correlation metadata | Forward only permitted fields, per profile |
| `Authorization` | Supply credential for exact workload/target; do not forward client tokens by default |
| `Cookie` | Do not pass to out-of-scope upstreams by habit |
| Internal tenant/role headers | Build from authenticated context; do not trust client-sent versions |
| `Host` and authority info | Let HTTP client establish from controlled destination |
| Framing or connection-specific fields | Managed by protocol and HTTP layer |
| Unknown extension fields | Do not forward unless contract permits |

### Internal identity headers

Suppose the gateway adds `X-Internal-Tenant`. For the backend to trust it, all conditions are required:

- External requests cannot directly reach the trusted backend path.
- The gateway strips or overwrites client-supplied instances.
- The channel between components is properly authenticated.
- The backend trusts the header only when requests arrive from permitted sources.
- Internal jobs taking other paths have explicit contracts.

A syntactically valid header starting with `X-Internal-` is not proof of identity.

### Forwarded headers

`Forwarded` and `X-Forwarded-*` headers need a trust policy matching the actual proxy topology. Do not automatically trust the entire chain sent by the client. Deriving IP, scheme, or host must specify which hop may supply which information.

If this information participates in auditing, IP restrictions, or building security URLs, the trust requirement must be verified across the full proxy chain.

## 12. Duplicate headers and HTTP/1.1–HTTP/2 translation

A field with multiple values may be valid or invalid depending on the field definition. Do not apply a single rule of “take first,” “take last,” or “join with commas” to every field.

For application-defined singletons like the correlation ID in the example, rejecting multiple values may be chosen. For list-valued fields, a grammar-compliant list parser is needed. For framing headers, protocol parsers and proxies must enforce corresponding rules; do not hand-roll HTTP parsers with a few string operations.

### Obsolete line folding

Legacy line folding in HTTP/1.x can cause components to interpret messages differently. RFC 9112 forbids senders from generating obs-fold in ordinary messages outside defined exceptions. Applications should emit single-line fields via proper APIs; ingress may adopt a policy rejecting unsupported folding forms. [RFC 9112, Section 5.2](https://www.rfc-editor.org/rfc/rfc9112.html#section-5.2)

Do not rely on a “tolerant” parser as a basis for accepting data that downstream parsers may interpret differently.

### HTTP/2 does not use HTTP/1.1 line-oriented headers

HTTP/2 represents fields via protocol framing rather than CRLF-concatenated lines like the HTTP/1.1 example. Nonetheless, it still enforces field validity requirements and can pass through gateways translating to HTTP/1.1. [RFC 9113, Section 8.2.1](https://www.rfc-editor.org/rfc/rfc9113.html#section-8.2.1)

Therefore, “the client uses HTTP/2” does not suffice to conclude the entire chain has no header injection risk. Examine:

- Protocol at each hop.
- How fields are translated and validated.
- Which fields are generated after the initial check.
- Behavior for invalid data and duplicate fields.

Not every parser discrepancy automatically yields an exploit. Requirements must tie to actual configuration and behavioral evidence across relevant hops.

## 13. Stored data, email, and infrequent paths

### Headers constructed from stored data

A filename or label legitimately stored in the database may contain characters unsuitable for headers. Validation when creating the record does not replace validation for the later usage context.

Example:

~~~text
Report name entered
    -> stored as text
    -> export job reads back
    -> used as Content-Disposition
~~~

The job must apply the filename/header profile at the sink. Not all stored text can be assumed to be a valid HTTP field value.

### Email header injection

Email has its own headers, address lists, encoded-words, and folding standards. If the application concatenates raw subjects or recipient addresses into a message string, data can affect unintended structure.

Requirements should separate:

- Parsing addresses and bounding recipients per business logic.
- Using structured mail/MIME APIs.
- Not accepting raw header blocks from an ordinary subject input.
- Distinguishing actual recipient addresses, display names, and permitted fields.
- Not reusing the same escape function across HTTP headers and email headers.

This section marks an adjacent boundary to avoid misapplying controls; the HTTP policies in this lesson are not a complete specification for email systems.

### Error paths and retries

Error responses, post-login redirects, filenames in exports, and headers on retry requests are frequently overlooked. Every header-creating branch needs the same control rules; a safe helper on the happy path does not protect string concatenation inside an error handler.

## 14. Sample security requirements set

Suppose the platform has a report download API, correlation ID, and calls to a report service. Goals can be translated into the following requirements:

| ID | Requirement | Expected acceptance evidence |
|---|---|---|
| HDR-01 | No untrusted data is written as raw field lines | Audit of sinks, writers, and manual serialization paths |
| HDR-02 | Business header names come from constants or server-managed mappings | Tests for out-of-mapping options and mixed-case names |
| HDR-03 | Values satisfy profile after contract-defined parse/decode steps | Cases with CR, LF, NUL, JSON escapes, and encoded inputs |
| HDR-04 | No downstream decoder can turn validated values into delimiters | Tracing same data across adapter, service, client, and proxy |
| HDR-05 | `X-Correlation-ID` obeys 1–64 character profile and multi-value policy | Missing, valid, over-length, and duplicate cases |
| HDR-06 | Download filenames are server-generated or built via grammar-compliant parameter builder/encoder | Quote, semicolon, Unicode, and control-character cases |
| HDR-07 | `Location` target is controlled independently of header validity | Out-of-scope targets and special URI-reference cases |
| HDR-08 | Outbound requests carry only headers permitted by forwarding policy | Test upstream confirms no out-of-contract fields/credentials received |
| HDR-09 | Internal identity headers are never client-determined | Cases with client sending internal fields and access across examined network paths |
| HDR-10 | Duplicate headers and protocol conversion behave consistently per contract | Tests across actual ingress–gateway–service chain |
| HDR-11 | Invalid input does not enter error responses or logs in dangerous raw form | Inspection of error paths and observability data |
| HDR-12 | Value sizes and total headers have limits compatible across hops | Over-limit cases before and after encoding |

The example 64-character limit for correlation ID belongs solely to the illustrative contract. Quotas for other headers and total headers must match deployed features, servers, proxies, and HTTP clients.

A complete requirement can be written as:

> When receiving a correlation ID from a client, the adapter must enforce the multi-value policy and grammar prior to use. Only the fixed field name may be returned or forwarded. Rejected input must not appear in any header of the error response. Across supported proxy chains, clients cannot create out-of-contract fields or alter server-owned header values.

The evidence items in the table are an acceptance plan, not a claim that tests have been run for a specific system.

## 15. Verification test case matrix

The test environment should use dummy data and a test-controlled upstream. Real credentials or polluting shared user caches are unnecessary.

| Group | Input or event | Expected outcome |
|---|---|---|
| Valid | Correlation ID `req-123.ab` | One value matching contract, content unaltered |
| Absent field | No correlation ID | Server generates new ID matching profile |
| CR/LF | Post-parse value contains CR or LF | Rejected before constructing header from value |
| NUL | Value contains `\u0000` after JSON parse | Rejected per profile |
| Split pair | Standalone CR or standalone LF | Does not block only full CRLF cases |
| Percent encoding | Query value decodes to CRLF | Rejected on decoded representation |
| Double encoding | Value becomes CRLF only if decoded again | No out-of-contract decoder; non-grammar values rejected |
| JSON literal | Literal `%0D` in a field without percent-decoding | Not automatically converted to CR |
| Multiple values | Two correlation IDs | Rejected per application singleton policy |
| Case variation | Different casing on field name | Does not bypass ownership policy |
| Filename | Quotes, semicolons, Unicode | Rejected or represented per parameter contract, no new fields created |
| Redirect | Single-line target yet out of scope | Blocked per redirect policy |
| Internal header | Client sends self-declared tenant/role | Not trusted as authenticated identity |
| Stored data | Job reads back label containing newline | Raw label not placed into header |
| Protocol | HTTP/2 on one hop, HTTP/1.1 on another | Header stays contract-compliant at final recipient |
| Error | Builder rejects value | No raw-write fallback; error response does not reflect input |

### Response verification case

**Given:** an endpoint has an application field used to build a header per contract.

**When:** the post-parse field contains CR/LF and a benign marker field name such as `X-Demo`.

**Then:** input is rejected; client receives no `X-Demo` created by input, no extra body or unintended secondary response, and server-owned headers maintain policy.

If a client library refuses to construct the request in the first place, that proves only the client library's checks. It does not verify the server. Valid requests containing JSON escapes or query encodings can be used to traverse the exact parse path under test, within authorized environments.

### Outbound verification case

**Given:** the service calls a team-controlled test upstream.

**When:** the client sends headers outside the allowlist or invalid metadata.

**Then:** the upstream receives no out-of-contract headers; client-facing credentials are not accidentally forwarded; invalid data is not “fixed” and silently forwarded.

### Real parser verification case

When checking headers at the receiver, inspect the protocol-level field list and value counts, not just substring searches in a tool-reformatted dump.

With caches or gateways, isolate each test request's data and ensure shared traffic is unaffected. For framing/protocol issues, prepare dedicated harnesses and test scopes; do not turn a single validator unit test into a conclusion about the entire infrastructure.

## 16. Rejection behavior and observability data

Invalid new client input can return an appropriate application error code, such as 400 per contract. However, corrupted metadata read from the database is a different situation; do not blame the current client by default when the cause is internal data.

Requirements should state:

- Validate before committing the response or sending upstream requests.
- Do not emit part of a dangerous header and then raise an error.
- Do not put rejected input into the error header itself.
- Do not reflect raw values into messages or logs without escaping.
- Classify sources and owners to handle invalid stored data.
- Do not catch exceptions and call another API that skips validation.

An observability event can contain:

~~~json
{
  "eventType": "header_value_rejected",
  "fieldPolicy": "correlation-id-v1",
  "source": "client",
  "reason": "INVALID_CHARACTER",
  "requestId": "server-generated-event-id",
  "action": "REJECTED"
}
~~~

The event's request ID should not come from the rejected value itself. Logging full payloads, cookies, tokens, or Authorization headers is unnecessary to prove bad input occurred.

Metrics can track rejection counts by field policy, serializer errors, and header-related upstream errors. Avoid using raw input as metric labels since it may contain secrets and cause unbounded label cardinality.

A single rejection does not prove a deliberate attack. It may be a client bug, import issue, or misconfiguration; observability data must support triage without creating a new injection sink.

## 17. Insufficient fixes

| Fix attempt | Limitation or flaw |
|---|---|
| Only forbid raw `%0d%0a` | Misses post-decode representations and other encoding layers |
| Only check for exact `\r\n` pair | Can miss standalone CR, LF, or NUL |
| Strip newlines and continue | Silently mutates data, masks bugs, and misses other grammars |
| HTML-escape header values | Wrong context |
| URL-encode entire header | Can break structure and violate field grammar |
| Trust all setters enforce all policies | Serializers do not decide header-setting authority |
| Disable restricted header checks | Can break HTTP client safety assumptions |
| Block newlines but forward all fields | Still forwards unintended privileges or credentials |
| Use HTTP/2 so skip checks | Ignores field validity and translation hops |
| Test only the validator helper | Misses proxies, error paths, and background jobs |
| Ban all Unicode everywhere | Can break valid functionality instead of using proper parameter encoding |
| Join all duplicate headers with commas | Unsuitable for every field, especially cookies |

## 18. Requirement-design exercise

An export-generation API takes a report display name, post-completion redirect target, and correlation ID. The service also calls an upstream with tenant metadata.

Determine:

1. Which fields belong in the body and whether they truly need to go into headers?
2. Which header names are managed by the server?
3. What are the grammar, limits, and multi-value policy for each field?
4. Who decodes input, and does any component decode it again?
5. How are Unicode filenames represented without creating unintended structure?
6. Are redirect targets controlled even with zero CR/LF present?
7. From where is the outbound tenant header derived, and by what mechanism does upstream trust it?
8. What evidence confirms behavior across the exact deployed proxy, HTTP server, and HTTP client?

A sufficiently clear header injection specification connects data provenance, field-setting authority, grammar, and final recipients. When applications keep data inside defined components while structure and authoritative headers remain under server control, defense requirements can be consistently implemented and verified.
