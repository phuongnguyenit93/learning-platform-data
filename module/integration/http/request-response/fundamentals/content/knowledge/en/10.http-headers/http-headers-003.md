# Repeated Fields, Value Lists, and Limits on Merging Fields

When reading HTTP request–response exchanges, we typically see a field appear once, such as `Accept: application/json`. However, the same **field name** can appear on multiple lines, sometimes with different values. Some fields are designed to represent **lists of values**, so multiple lines can be combined; others must keep each line separate; and for certain fields, repeating values improperly can cause clients, proxies, and servers to interpret messages inconsistently.

This lesson belongs to the **HTTP Headers** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Along the journey from request URL, method, headers, and body to response status code, headers, and body, understanding repeated fields properly helps analyze **content negotiation**, **caching**, **redirects**, **authentication**, **protocol versions**, and **transport errors**. The lesson focuses on the question: *When are multiple lines with the same name treated as a list, when must they be kept separate, and what limits prevent arbitrary merging?*

After this lesson, you will be able to:

- Distinguish **field name**, **field line**, **field value**, and **combined field value**.
- Explain HTTP Semantics rules and conditions for combining multiple lines with the same name.
- Recognize whether a comma acts as a list delimiter or merely as a data character inside a value.
- Handle fields properly such as `Accept`, `Cache-Control`, `Vary`, `Set-Cookie`, `Host`, and `Content-Length`.
- Avoid corrupting data, dropping credentials, or creating request-delimitation bugs when building clients, servers, or gateways.

## 1. Opening Example: Same Field Name, Two Different Handling Rules

Consider an HTTP/1.1 request with two `Accept` lines:

~~~http
GET /reports/7 HTTP/1.1
Host: api.example
Accept: application/json
accept: text/plain;q=0.5

~~~

`Accept` and `accept` are **the same field name**: HTTP compares field names case-insensitively. Because `Accept`'s definition permits a comma-separated **list of media ranges**, the two lines can be treated as equivalent to:

~~~http
Accept: application/json, text/plain;q=0.5
~~~

The order `application/json` before `text/plain;q=0.5` must be preserved when combining. The weight `q=0.5` makes `text/plain` less preferred than `application/json` (which defaults to quality 1).

Yet in a response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Set-Cookie: session=abc; Secure; HttpOnly; Path=/
set-cookie: theme=dark; Path=/
Content-Length: 2

OK
~~~

The two `Set-Cookie` lines still share **the same field name**, yet each line carries separate cookie-setting semantics. They must not be transformed into:

~~~http
Set-Cookie: session=abc; Secure; HttpOnly; Path=/, theme=dark; Path=/
~~~

Merging with a comma here can cause the client to misparse cookies. Similarly, duplicate `Content-Length` lines must not be treated as an arbitrary list: they are data determining message boundaries and require special validation.

> **Core rule:** Same name does not mean *always mergeable*. Proper merging must consider the **field definition**, **line order**, **value grammar**, and **specific rules for exceptions**.

## 2. Concepts You Must Distinguish

In HTTP, a message has a **header section** at the beginning, and in certain transport modes a **trailer section** at the end. Each section contains **field lines**. In HTTP/1.1, a field line is represented as a text line `name: value`.

For example, these three lines belong to a header section:

~~~http
Accept: application/json
Accept: text/csv
X-Request-ID: req-123
~~~

| Term | Meaning in the Example |
|---|---|
| **Field name** | `Accept` or `X-Request-ID`; case-insensitive field name |
| **Field line** | One specific occurrence, such as the line `Accept: text/csv` |
| **Field value** | Value of the line, such as `text/csv` |
| **Combined field value** | Logical value when multiple same-named lines are permitted to combine: `application/json, text/csv` |
| **Field section** | The set of field lines in the header or trailer section respectively |

**The number of lines does not necessarily equal the number of distinct field names.** The snippet above has three field lines, yet only two distinct field names.

HTTP/2 and HTTP/3 transmit fields inside **field blocks** instead of HTTP/1.1 text-line representation, but the distinction between field name, multiple values, and combining semantics still holds. Do not rely on seeing multiple lines in a debugging tool to infer wire encoding directly.

### 2.1. Why Can the Same Name Appear Multiple Times?

A system might emit multiple field lines because each component appends a value, because a client adds another accepted capability, or because multiple cookies are set. A proxy can also receive multiple lines from one source and forward them to another. However, **a sender may only generate multiple lines with the same name when that field's syntax allows list-based values or the field is a recognized exception**.

This is very different from a message reader *receiving* arbitrary duplicate lines. A practical parser still has to cope with invalid or ambiguous messages; receiving repeated lines does not mean every form of repetition is valid to emit or forward.

### 2.2. Differently Cased Field Names Are Still Duplicates

~~~http
Vary: Accept-Language
vary: Accept-Encoding
VARY: Origin
~~~

In terms of name, all three are `Vary`. When the combining algorithm applies to a field with list syntax like `Vary`, **all three lines must be processed in order of appearance**, regardless of field-name capitalization.

Do not write logic that recognizes `Vary` while ignoring `vary`; nor should you alter the casing of *all values* just because you are normalizing field names.

## 3. A “List” in HTTP Is Not Just Any String with a Comma

Many fields use HTTP's list-based grammar. A common representation looks like:

~~~text
item-1, item-2, item-3
~~~

In specifications, the notation `#element` typically represents a comma-separated list of elements following HTTP syntax rules. Each field defines what its **element** is and whether it accepts a list. This is not an invitation to split *every* field value on commas.

Valid example for a list-based field:

~~~http
Accept-Encoding: gzip, br;q=0.8, identity;q=0.1
~~~

The value contains three elements: `gzip`, `br;q=0.8`, and `identity;q=0.1`. After splitting properly at the list level, the parser proceeds to interpret each element's coding and weight.

### 3.1. A Comma Can Be Either a Delimiter or Data

Compare these values:

~~~http
Accept: application/json, text/plain
Date: Tue, 15 Nov 1994 08:12:31 GMT
Content-Disposition: attachment; filename="report,a.csv"
If-None-Match: "release,1", "release,2"
~~~

| Field | Meaning of the Comma |
|---|---|
| `Accept` | Separates two media ranges at the list level |
| `Date` | Part of HTTP-date syntax; does **not** form a list |
| `Content-Disposition` | Comma sits **inside a quoted filename value** |
| `If-None-Match` | Comma between the two entity tags is a list delimiter; commas inside `"release,1"` are tag data |

Thus, code like `value.split(",")` can corrupt data: it fails to distinguish top-level delimiters from commas inside quotes, escapes, or non-list syntax. In particular, a value containing a comma **does not prove** that the field is list-valued.

### 3.2. Whitespace and Empty Values

In HTTP/1.1 syntax, OWS (*optional whitespace*, typically SP or HTAB) can appear around values or around delimiters where grammar permits. Even so, whitespace **inside** a quoted string or opaque string must not be stripped.

Some HTTP list grammars allow recipients to ignore empty elements in defined circumstances. For example, `Accept: text/plain, , application/json` is not a reason for every parser to accept arbitrary empty-list forms: **the specific field definition and element grammar** still govern validity.

### 3.3. Semicolons Do Not Replace Commas

~~~http
Accept: text/html;q=0.8, application/json;q=1
Cache-Control: private, max-age=60
Cookie: session=abc; theme=dark
~~~

- In `Accept`, commas separate media ranges; semicolons introduce parameters such as `q`.
- In `Cache-Control`, commas separate directives.
- In `Cookie`, semicolons separate cookie-pairs per cookie syntax; **do not** arbitrarily turn them into commas.

Do not design a field combiner by “picking one universal delimiter for HTTP”.

## 4. When Can Multiple Lines with the Same Name Be Merged?

HTTP Semantics defines the **combined field value** mechanism: when applicable, values from multiple same-named field lines are combined **in the order received**, separated by commas. The prerequisite is that **the field definition permits list syntax** or has a corresponding exception rule.

### 4.1. Conditions That Must Be Met

1. **Same field name:** name comparison is case-insensitive, e.g., `ACCEPT` and `Accept`.
2. **Field has valid combining syntax:** such as `Accept` or `Vary`, which allow comma-separated lists. Do not apply one field's property to another field.
3. **Preserve value order:** when concatenating, you must preserve the order in which same-named lines were received. Order can affect interpretation or priority.
4. **Preserve individual value content:** do not alter casing, add/remove quotes, percent-decode URIs, or modify escapes.
5. **Apply field-specific rules:** a list-valued field may still define valid elements, duplicate handling, special values, or per-directive conditions.

Example:

~~~http
Accept-Language: vi
accept-language: en;q=0.7
Accept-Language: fr;q=0.3
~~~

When combined per list syntax while preserving order:

~~~http
Accept-Language: vi, en;q=0.7, fr;q=0.3
~~~

`vi` is preferred over `en` and `fr` according to the weights here. Combining changes the **presentation form** and must not change **content negotiation meaning**.

### 4.2. Which Order Must Be Preserved?

Order **among field lines with the same name** can be crucial and must be preserved when combining. The order of field lines with **different** names in a header section generally does not alter overall HTTP semantics, though individual specs or protocols may add specific requirements; for instance, HTTP/2 pseudo-headers must precede regular fields.

An intermediary must not turn:

~~~http
Accept: text/html
Accept: application/json;q=0.5
~~~

into:

~~~http
Accept: application/json;q=0.5, text/html
~~~

just because an internal store sorts lists alphabetically. Case-insensitive field names **do not** mean values may be reordered.

### 4.3. Being Mergeable Does Not Mean Parsing with One Common Rule

Even fields with list syntax still have their own rules:

- `Accept`: each item is a media range, potentially carrying parameters and a `q` weight.
- `Accept-Encoding`: list of content codings and priorities.
- `Vary`: list of **request field names**, with the special value `*`.
- `Cache-Control`: list of directives; each directive has its own meaning and parameter interpretation.
- `If-None-Match`: set of entity tags or `*` per its own grammar; commas can appear inside quoted opaque tags.
- `WWW-Authenticate`: can represent multiple challenges, with rules for parsing schemes and auth parameters; cannot be split blindly on commas alone.

String combining is only one step in processing; afterward, a parser that understands **the exact value type** is required.

## 5. Common Examples of Valid Merging

### 5.1. `Accept`: Multiple Ways the Client Accepts a Response

~~~http
GET /data HTTP/1.1
Host: api.example
Accept: application/json
Accept: text/csv;q=0.6
Accept: application/xml;q=0.2

~~~

Combined value:

~~~http
Accept: application/json, text/csv;q=0.6, application/xml;q=0.2
~~~

The client prefers JSON, then CSV, then XML according to the stated weights. This field affects **response representation** selection; it does not describe the request body format. Outgoing content format is described by `Content-Type`.

### 5.2. `Cache-Control`: List of Cache Directives

~~~http
HTTP/1.1 200 OK
Cache-Control: private
Cache-Control: max-age=60
Content-Length: 0

~~~

The combined value can be represented as:

~~~http
Cache-Control: private, max-age=60
~~~

`private` and `max-age=60` are two directives with distinct meanings: this example prevents shared caches from storing the response under `private` conditions while setting a maximum freshness lifetime of 60 seconds for caches permitted to store it. Do not read `max-age=60` as the number of seconds to keep a TCP connection open.

When **duplicate or conflicting directives** exist, there is no universal “last wins” or “first wins” rule. For instance, two different `max-age` values must be handled according to HTTP caching validation requirements; do not arbitrarily pick one and treat it as valid.

### 5.3. `Vary`: A List Whose Elements Are Field Names

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Vary: Accept-Language
Vary: Accept-Encoding
Content-Length: 0

~~~

When merged:

~~~http
Vary: Accept-Language, Accept-Encoding
~~~

Caches must inspect the values of the listed **request fields** to determine whether a stored response matches a subsequent request. Because `Vary` elements are **field names**, `Accept-Language` is equivalent to `accept-language`. However, this does not allow a cache to automatically lowercase all field values; each request field's value still has its own rules.

`Vary: *` carries special meaning, not an actual field literally named `*`. Do not merge or interpret it as an ordinary element without understanding `Vary` rules.

### 5.4. `If-None-Match`: Multiple Validators in a Conditional Request

~~~http
GET /articles/7 HTTP/1.1
Host: api.example
If-None-Match: "revision-a"
If-None-Match: W/"revision-b"

~~~

When combined according to the field definition:

~~~http
If-None-Match: "revision-a", W/"revision-b"
~~~

In `If-None-Match`, entity tag values are **case-sensitive** in the opaque tag portion. Although commas delimit the list, an entity tag like `"rev,7"` can still contain a comma inside quotes. `If-None-Match` uses the weak comparison rule for validators; for `GET`, when an appropriate condition is satisfied, the response can be `304 Not Modified` with no response body.

## 6. Critical Exception: `Set-Cookie` Is Not a Comma-Delimited List

`Set-Cookie` is a well-known exception in how multiple field lines are represented. A server may send **multiple `Set-Cookie` lines** to set multiple cookies:

~~~http
HTTP/1.1 200 OK
Set-Cookie: sid=AbC123; Secure; HttpOnly; Path=/
Set-Cookie: theme=dark; SameSite=Lax; Path=/
Content-Length: 0

~~~

**Each `Set-Cookie` line must be kept separate.** Do not create a single `Set-Cookie` value by inserting a comma between them. In some cookies, the `Expires` attribute has a date containing a comma:

~~~http
Set-Cookie: sid=AbC123; Expires=Tue, 15 Nov 1994 08:12:31 GMT; Path=/
~~~

The comma in the date further shows why combining or splitting `Set-Cookie` on commas can cause parsers to misread cookie boundaries.

### 6.1. Why Can't `Cookie` and `Set-Cookie` Be Handled the Same Way?

`Cookie` in a request lists cookie-pairs sent back by the client, usually separated by a **semicolon and space**:

~~~http
Cookie: sid=AbC123; theme=dark
~~~

`Set-Cookie` in a response carries individual instructions to create/modify a cookie. The two fields have different roles and grammars, even though both relate to cookies.

In **HTTP/2**, a special rule allows splitting the `cookie` value across multiple field lines to improve header compression; before translating to a non-HTTP/2 context (such as HTTP/1.1), those `cookie` values must be joined using `; ` per protocol rules. This is an **exception specific to `Cookie`**, never a default combining rule for `Set-Cookie` or all fields.

### 6.2. Real-World Behavior in Clients and Frameworks

When a library returns:

~~~text
set-cookie → [
  "sid=AbC123; Secure; HttpOnly; Path=/",
  "theme=dark; SameSite=Lax; Path=/"
]
~~~

pass this list intact to the cookie handler. If a framework automatically collapses multiple lines into a single comma-separated string, inspect that framework's API and limitations before using it for cookies. For responses carrying session data, mistakes can cause clients to lose cookies or misparse security attributes.

## 7. Dangerous Repeated Fields: `Content-Length` and `Host`

Not every repetition issue merely corrupts a list. Some fields affect **message boundaries** or **routing targets**.

### 7.1. `Content-Length` Is Not a General List

In HTTP/1.1, `Content-Length` relates to determining content length in bytes as well as method/status semantics. Consider:

~~~http
POST /upload HTTP/1.1
Host: api.example
Content-Length: 5
content-length: 9

hello
~~~

`Content-Length` and `content-length` are **the same field name**. The two values `5` and `9` conflict: one component might think the body is 5 bytes, while another thinks it is 9 bytes. Do not take the first line, the last line, or add the two numbers together. A message with conflicting length values must be handled under framing error rules.

Another case is **exact duplicate length values**:

~~~http
Content-Length: 5
Content-Length: 5
~~~

HTTP defines a narrow exception for certain cases of identical `Content-Length` values: the recipient may either reject or normalize them to **a single valid value** before determining length or forwarding, subject to the conditions of the specification. This does **not** turn `Content-Length` into a list field for applications to merge and process at will.

A value like `Content-Length: five` is invalid because it must be a non-negative decimal integer. For `HEAD`, `204`, and `304` responses, interpreting `Content-Length` also depends on context; never rely on the number alone to assert a body is always present.

### 7.2. `Transfer-Encoding` and `Content-Length` Must Be Handled Consistently

If an HTTP/1.1 request carries both `Transfer-Encoding` and `Content-Length` simultaneously, this is a sensitive **message framing** situation. `Transfer-Encoding` has its own framing rules; disagreement between processing layers on how boundaries are determined can be exploited in **HTTP request smuggling**.

Do not merge or “fix” them with generic string algorithms. Use a standards-compliant protocol parser and handle errors/normalization per HTTP/1.1 rules. Before forwarding, a proxy must strictly obey the requirements for messages carrying these fields; never let a backend receive an ambiguous combination.

### 7.3. Repeated `Host` Is Not a List of Domains

~~~http
GET /orders HTTP/1.1
Host: shop.example
host: admin.example

~~~

These are not two different header names; both are `Host`. In HTTP/1.1, a request containing **more than one `Host` line** must be rejected by the server with `400 Bad Request`. Do not combine them into `Host: shop.example, admin.example`, and do not pick one host using a “first wins/last wins” habit.

Why this matters: `Host` affects the request's authority and virtual host selection. If a proxy and an origin decide differently, the request can be misrouted or bypass host-based policies.

### 7.4. Other Single-Valued Fields

`Content-Type` and `ETag` do not have a general list grammar like `Accept`. Two different `Content-Type` lines do not automatically form a valid list of media types. Nor should two `Authorization` lines be treated as a list of credentials and joined with commas.

Systems need policies that follow each field's standard or reject ambiguous inputs. Some frameworks still expose a “first value” helper for such fields; API behavior **does not prove** that the original request/response was valid.

## 8. Quick Classification Table for Repeated Fields

| Field Name | Can Multiple Lines Be Valid? | Can Be Merged with Commas as a List? | Notes |
|---|---|---|---|
| `Accept` | Yes | **Yes**, per list syntax | Preserve order of media ranges and `q` parameters |
| `Accept-Language` | Yes | **Yes** | Preserve language ranges and weights |
| `Accept-Encoding` | Yes | **Yes** | Parse content codings and weights |
| `Cache-Control` | Yes | **Yes**, per field rules | Duplicate/conflicting directives have specific rules |
| `Vary` | Yes | **Yes** | Elements are request field names; `*` is special |
| `If-None-Match` | Yes when matching list syntax | **Yes**, as an entity-tag list | Must understand quotes and validator comparison |
| `Set-Cookie` | **Yes, multiple lines are very common** | **No** | Keep each cookie separate |
| `Cookie` | Per specific protocol/context | **Not by general comma rules** | HTTP/2 has specific splitting/joining with `; ` |
| `Content-Length` | Can occur; requires strict validation | **Not as a general list** | Conflicting duplicates are errors; identical duplicates have a narrow exception |
| `Host` (HTTP/1.1) | **No**, request with more than one line is an error | **No** | Server must reject HTTP/1.1 requests with multiple Hosts |
| `Content-Type` | Not a list field | **No** | One media type for the corresponding message's content |
| `Authorization` | Not a list of credentials | **No** | Avoid arbitrarily picking between conflicting credentials |
| `Date` | Not a list field | **No** | Commas are part of date syntax |

This table guides **merging**; it does not replace specifications when validating a message. For application-custom fields, consult the contract defined by the application: only merge as a list when the grammar explicitly defines it as a list.

## 9. How Do HTTP Versions and Proxies Affect This?

### 9.1. HTTP/1.1: Field Lines Are Text Lines

In HTTP/1.1, the header section consists of `Name: value` lines, ending with a blank line (an empty CRLF on the wire). Proxies may read and reconstruct the header section when forwarding.

When reading multiple lines, a recipient may store them in a multi-value structure or a combined form if permitted. **You cannot assume** that all combined values can be reconstructed identically into the original lines; boundary information between lines may be lost. Therefore, libraries must preserve the meaning of each field and avoid losing critical data such as `Set-Cookie`.

### 9.2. HTTP/2 and HTTP/3: Field Blocks and Pseudo-Headers

These two protocols transmit field blocks using frames and their own compression mechanisms; regular field names on the wire must be lowercase. An HTTP/2 request can be logically displayed as:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /items
accept: application/json
accept: text/plain;q=0.5
~~~

`:method`, `:scheme`, `:authority`, and `:path` are protocol **pseudo-headers**; they are not regular fields that can be merged with commas. Pseudo-headers must appear before regular fields and obey HTTP/2/HTTP/3 rules. Having two `accept` entries must still be understood according to `Accept` semantics, not by applying a generic compression rule.

HTTP/1.1 connection-bound fields such as `Connection` and `Transfer-Encoding` must not be copied as-is into HTTP/2/HTTP/3 field blocks. Version translators must handle framing, message boundaries, and field rules properly.

### 9.3. What Must a Proxy Do Before Forwarding?

Suppose client → reverse proxy → origin server:

~~~mermaid
flowchart LR
    A[Client] --> B[Reverse proxy]
    B --> C[Origin server]
~~~

A proxy must decide based on **normalized field names and each field's syntax**. For example:

- If it receives two `Accept` lines, it may keep both values separately or combine them into a valid list.
- If it receives two `Set-Cookie` lines in a response, it must keep them separate when passing to the client.
- If it receives two conflicting `Content-Length` lines or multiple `Host` lines in an HTTP/1.1 request, it must apply error handling; never legitimize the data by arbitrarily picking one line.
- If translating HTTP/1.1 to HTTP/2 or vice versa, it must use the target protocol's representation/framing and obey exceptions like `Cookie` when applicable.

### 9.4. Header and Trailer Boundaries

HTTP supports **trailer fields** in appropriate transport modes. Trailers appear **after** the content, in a different field section from the initial header section. Having the same name appear in both header and trailer does **not** permit automatically moving all trailer values into headers or merging them if that field is not allowed in trailers. Fields needed early for routing, authentication, or request handling decisions cannot arbitrarily be moved to trailers.

When debugging, identify clearly: which header section or trailer section a value belongs to, and which layer transformed it.

## 10. Implementing Multi-Value Reading in Java

From Java 11 onward, `java.net.http.HttpHeaders` lets you access a field name via `firstValue(name)` and `allValues(name)`. The example below only creates headers in memory and generates no network requests:

~~~java
import java.net.http.HttpHeaders;
import java.util.List;
import java.util.Map;

public class RepeatedHeaderDemo {
    public static void main(String[] args) {
        HttpHeaders headers = HttpHeaders.of(
            Map.of(
                "Accept", List.of("application/json", "text/plain;q=0.5"),
                "Set-Cookie", List.of(
                    "sid=abc; Secure; HttpOnly; Path=/",
                    "theme=dark; Path=/")
            ),
            (name, value) -> true
        );

        // Name lookup is case-insensitive.
        List<String> accepts = headers.allValues("aCcEpT");
        List<String> cookies = headers.allValues("set-cookie");

        // Join only because Accept is defined with list syntax.
        String combinedAccept = String.join(", ", accepts);
        System.out.println(combinedAccept);
        // application/json, text/plain;q=0.5

        // Set-Cookie is an exception: keep multiple values separate.
        for (String cookie : cookies) {
            System.out.println("Set-Cookie: " + cookie);
        }
    }
}
~~~

**Two notes when applying this in production:**

1. `allValues` retrieves multiple values without losing information. `firstValue` returns only one value, so it is unsuitable if business logic needs all `Set-Cookie` headers or all `Accept` options.
2. `String.join(", ", ...)` in the example is used **deliberately for `Accept`** because it has list syntax. Do not copy that line for every header like `Set-Cookie`, `Authorization`, or `Content-Length`.

Real-world Java HTTP APIs may expose maps, lists, or typed parsers depending on the framework. Check the API contract: are field names compared case-insensitively, are all occurrences preserved, and are values automatically joined before reaching the application?

## 11. Common Implementation Mistakes

| Mistake | Possible Consequence | Proper Handling |
|---|---|---|
| Always joining same-named lines with `, ` | Breaks `Set-Cookie` or single-valued fields | Join only when the field definition permits it |
| Always keeping only the last or first line | Drops `Accept` choices, misses cookies, hides errors | Retain multiple values and parse per field |
| Splitting every value with `split(",")` | Breaks `Date`, filenames with commas, entity tags with commas | Use a parser matching the field's syntax |
| Reordering multiple same-named lines | Changes value-order meaning in certain fields | Preserve order of appearance when combining |
| Treating `Accept` and `accept` as two different names | Misses part of a list or performs incomplete checks | Normalize field names ASCII case-insensitively |
| Receiving two `Host` lines in HTTP/1.1 and picking one | Wrong request target, misrouting risk | Follow the `400 Bad Request` rule |
| Picking one of conflicting `Content-Length` values | Layers read different message boundaries | Parser must validate framing and report an error |
| Treating `no-cache`/`no-store` as standalone keywords without a parser | Caching behaves differently from expectations | Properly parse the `Cache-Control` directive set |
| Forwarding `Connection` from HTTP/1.1 to HTTP/2 | Protocol violation, communication failure | Handle connection-specific fields per protocol version |
| Injecting raw input containing CR/LF into headers | Risk of header injection or response splitting | Use an API that validates field values; reject invalid control characters |

From a security standpoint, two components processing a request while **disagreeing on how repeated fields are interpreted** is a major source of bugs. In particular, disagreements over `Content-Length` or `Transfer-Encoding` can create request smuggling conditions. Syntax validation must happen at the message-receiving layer before application business logic runs.

## 12. Practice Scenarios and Solutions

### Exercise A — Merging for Content Negotiation

~~~http
Accept: application/json
ACCEPT: text/plain;q=0.4
~~~

**Question:** Can the two lines become a single value? May their order be reversed?

**Solution:** They can be merged because `Accept` has list syntax: `application/json, text/plain;q=0.4`. The original value order must be preserved; reversing the order arbitrarily violates combining rules.

### Exercise B — Merging Response Cookies

~~~http
Set-Cookie: sid=A1; HttpOnly; Path=/
set-cookie: ui=compact; Path=/
~~~

**Question:** Can they be combined into a single line with a comma?

**Solution:** No. `Set-Cookie` is an exception requiring two separate field lines so the cookie handler receives both instructions.

### Exercise C — Body Length

~~~http
POST /events HTTP/1.1
Host: api.example
Content-Length: 4
content-length: 7

DATA
~~~

**Question:** The body in the example is 4 ASCII bytes long, so can we just delete the line saying 7 and proceed?

**Solution:** You should not resolve the conflict by measuring the body visible in the example. Two differing lengths make the framing invalid; an HTTP parser must handle it per error rules. On a real stream, you cannot determine boundaries by “peeking” at bytes after the headers while skipping header validation.

### Exercise D — Field Names Inside `Vary` Values

~~~http
Vary: Accept-Language
VARY: accept-encoding
~~~

**Question:** Is the cache receiving two different fields? What is the combined form?

**Solution:** This is the same `Vary` name appearing twice. The combined value is `Accept-Language, accept-encoding`; the elements represent request field names and should be compared case-insensitively according to field-name semantics.

### Exercise E — Commas Inside Quoted Values

~~~http
If-None-Match: "rev,1", "rev,2"
~~~

**Question:** Are there four elements if `split(",")` is applied?

**Solution:** No. There are **two entity tags**: `"rev,1"` and `"rev,2"`. The commas inside quotation marks are part of the opaque tags; only the comma at the list level separates the two elements.

### Exercise F — Two `Host` Lines and Differently Cased Header Names

~~~http
GET /account HTTP/1.1
Host: users.example
HOST: admin.example

~~~

**Question:** Can we use the first host to select the route?

**Solution:** No. An HTTP/1.1 server must reject a request with multiple `Host` lines. Two different casings do not create two different fields, and merging them into a list produces an invalid `Host` value.

### Exercise G — HTTP-Date Containing a Comma

~~~http
Date: Tue, 15 Nov 1994 08:12:31 GMT
~~~

**Question:** Are there two elements in the `Date` field?

**Solution:** No. This is **one** HTTP-date value. The comma belongs to the date syntax and does not represent a list.

## 13. Takeaways and Reference Materials

When encountering multiple lines with the same name, ask in order:

1. **Do the names actually match?** Compare case-insensitively.
2. **Does the field definition permit list syntax?** If not, do not merge by default.
3. **Is there a specialized exception?** Especially `Set-Cookie`, `Cookie` in HTTP/2 contexts, and special rules for `Host` and `Content-Length`.
4. **If merging, are order and content preserved?** Insert commas at the permitted field-line level without “cleaning up” element data.
5. **Has the value been parsed according to the field?** `Accept` grammar differs from `Cache-Control`, `Date`, `If-None-Match`, and `WWW-Authenticate`.
6. **Does message context matter?** Read alongside URL, method, status, body, cache, proxy, and HTTP version; immediately handle errors affecting framing.

**Right mindset:** “Multiple lines with the same name” is a property of representation; “list-valued” is a property **determined by each field's definition**. The two are related, not identical.

Standards to consult during implementation:

- [RFC 9110 — HTTP Semantics, Section 5: Fields](https://www.rfc-editor.org/rfc/rfc9110.html#section-5): field lines, combined field value, and list syntax.
- [RFC 9110 — Section 5.3: Field Order](https://www.rfc-editor.org/rfc/rfc9110.html#section-5.3): restrictions on generating multiple lines with the same name and order-preservation requirements.
- [RFC 9110 — Section 8.6: Content-Length](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.6): content length and duplicate values.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): field representation, `Host`, determining message body length, and framing errors.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): field blocks, pseudo-headers, and forwarding across versions.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Cache-Control`, `Vary`, and serving responses from cache.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): `Cookie` and `Set-Cookie` syntax; consult newer updates if implementing modern cookies.
