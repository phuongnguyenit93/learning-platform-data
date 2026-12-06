# Case-Insensitive Field Names and Per-Value Rules

During an HTTP request–response exchange, client and server exchange **HTTP header fields** to describe content representations, negotiate formats, control caching, authenticate, and manage transport. There are two rules that are very easy to confuse:

1. **Field names are compared case-insensitively.**
2. **Field values must be understood according to *that specific field's* definition.** Some values are case-insensitive, some must be preserved character-for-character, some are numbers or lists, and some contain multiple components with different comparison rules.

This lesson belongs to the **HTTP Headers** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module, tied to the goal of accurately reading requests, responses, headers, bodies, protocol versions, caching, redirects, and content negotiation. You will learn how to identify field names consistently and avoid value-parsing bugs regardless of whether messages pass through a browser, Java HTTP client, server, or proxy.

## 1. One Example That Shows the Two Rules Differ

Here is the beginning of **one** HTTP/1.1 request; the example intentionally uses two different casings for the same field name:

~~~http
GET /articles HTTP/1.1
Host: api.example
Accept: application/json
aCcEpT: text/plain;q=0.4
If-None-Match: "ReleaseA"
~~~

- `Accept` and `aCcEpT` are **the same field name**. They are not two different data types because of capitalization.
- `application/json` and `text/plain;q=0.4` are **two values** of the `Accept` field. Because `Accept` has list syntax, the two lines can be interpreted equivalently as `Accept: application/json, text/plain;q=0.4` if order is preserved.
- With `If-None-Match`, the entity tag `"ReleaseA"` is **different from** `"releasea"`. The case-insensitivity rule for header *names* does not apply to version identifier strings inside *values*.

Another response snippet illustrates the same point:

~~~http
HTTP/1.1 200 OK
CONTENT-TYPE: APPLICATION/JSON; CHARSET=UTF-8
ETag: "BuildA"
Cache-Control: MAX-AGE=60
~~~

`CONTENT-TYPE` is the same name as `content-type`; the media type `APPLICATION/JSON` is equivalent to `application/json`, whereas `ETag: "BuildA"` is not equivalent to `ETag: "builda"`. `MAX-AGE` is a cache directive name and is handled according to the rules of `Cache-Control`.

> **Rule of thumb:** Normalize **field names for lookup**, then parse **values according to that field's syntax**. Do not write a single “convert all headers and values to lowercase” function for every purpose.

## 2. Field Name: What Exactly Is Case-Insensitive?

According to HTTP Semantics (RFC 9110), a field name is an ASCII **token**, and when comparing two field names, uppercase ASCII letters are treated as equivalent to lowercase letters.

~~~text
Content-Type   == content-type   == CONTENT-TYPE
ETag           == etag           == eTaG
Accept-Language == ACCEPT-LANGUAGE
Content-Type   != Content-Encoding
~~~

The `==` above denotes “same field name in HTTP”, **not** that strings in code are equal byte-for-byte.

### 2.1. Valid Field Names

Names are composed of characters allowed in `token` syntax: ASCII letters, digits, and certain special characters such as `-`, `_`, `.`. Two valid examples are `Content-Type` and `X-Request-ID`. The following cases are not valid HTTP/1.1 field names:

~~~text
Content Type: application/json     # invalid: name contains whitespace
Content-Type : application/json    # invalid: whitespace before colon
Content/Type: application/json     # invalid: "/" is not allowed in token
~~~

Not every **syntactically** valid name has standardized **semantics**. For example, `X-Request-ID` may be defined by system convention; to know its exact meaning, consult that system's contract. Do not assume an `X-` prefix is mandatory for custom headers.

From HTTP/1.1, a field line has the general form:

~~~text
field-name ":" OWS field-value OWS
~~~

`OWS` (*optional whitespace*) is optional whitespace (SP or HTAB) surrounding the value. When parsing an HTTP/1.1 field, optional whitespace at the start/end of the **value** is ignored per syntax rules; whitespace **inside** the value can carry meaning and must be preserved for the field's parser to handle.

### 2.2. Compare Names Using ASCII, Not Locale Settings

HTTP names have ASCII syntax. If you build your own parser or data structure, use ASCII case-insensitive comparison or a standards-compliant HTTP API. There is no need to transform names using Unicode rules for the user's locale.

Example at the logical level:

~~~text
lookupField("content-type") matches both "Content-Type" and "CONTENT-TYPE"
lookupField("etag") matches both "ETag" and "ETAG"
lookupField("content-type") does not match "Content-Encoding"
~~~

**A field's name does not change semantics when casing changes.** Therefore, if a server treats `Authorization` and `authorization` under two different authentication policies, or a proxy only blocks the exact string `Content-Length` while letting `content-length` pass, that is an implementation bug worth fixing.

### 2.3. HTTP/1.1 Differs from HTTP/2 and HTTP/3 in Wire Form

HTTP/1.1 allows field names in uppercase or lowercase, although names are still compared case-insensitively.

HTTP/2 and HTTP/3 require **field names to be lowercase when transmitted in a field block**. They also use dedicated **pseudo-headers**, such as `:method`, `:path`, `:authority`, and `:status`, rather than sending an HTTP/1.1 request line or status line.

Example of a *logical representation*, not raw frame data:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /articles
accept: application/json
if-none-match: "ReleaseA"
~~~

When reading HTTP/2 logs, seeing `accept` instead of `Accept` is **normal**. Conversely, sending uppercase field names in an HTTP/2/HTTP/3 field block is invalid. The leading colon in `:method` is part of the protocol's pseudo-header syntax, not part of a regular field name.

## 3. Field Value: No Universal Case-Conversion Rule

After the colon, each field has its own definition of **syntax** and **semantics**. The levels to distinguish are:

- **Case-insensitive keywords/tokens:** such as media type `application/json` or directive `max-age`.
- **Opaque values (identifier strings not meant to be interpreted):** such as entity tag `"RevisionA"` and bearer tokens; must be preserved exactly.
- **Numeric values:** such as `Content-Length: 100` or `max-age=60`; must be parsed as numbers and range-validated.
- **Structured values:** may contain lists, parameters, quotation marks, escapes, or components with differing comparison rules.
- **Values with specialized syntax:** HTTP-dates, URIs, cookies, authentication challenges, validators, etc.

You cannot accurately claim “all HTTP values are case-sensitive” or “all are case-insensitive”.

### 3.1. Rule Table for Common Fields

| Field | Example | Key Rule |
|---|---|---|
| `Content-Type` | `APPLICATION/JSON; CHARSET=UTF-8` | Media type/subtype and parameter names are case-insensitive; comparison of **parameter values** depends on the parameter definition. |
| `Accept` | `application/json, text/plain;q=0.5` | List syntax of media ranges; each item may have parameters and a `q` weight. |
| `Accept-Encoding` | `gzip, br;q=0.8` | Content coding names are case-insensitive; `q` is a weight. |
| `Content-Encoding` | `gzip` | Content coding names are recognized case-insensitively, but compressed content bytes must be decoded properly. |
| `Accept-Language` | `vi-VN, en;q=0.6` | Language tags are compared case-insensitively per language tag rules. |
| `Cache-Control` | `No-Store, max-age=60` | Directive names are case-insensitive; each directive defines its own parameter and meaning. |
| `ETag` | `"RevisionA"` | The opaque string of an entity tag is **case-sensitive**; strong/weak comparison rules apply. |
| `If-None-Match` | `W/"RevisionA"` | Contains entity tags or `*`; conditions are compared using HTTP validator rules. |
| `Authorization` | `Bearer REDACTED_TOKEN` | Authentication scheme name is case-insensitive; credentials data must be preserved verbatim. |
| `Cookie` | `session=AbC; theme=dark` | Cookie names/values must be handled per cookie syntax; do not automatically lowercase or split on commas. |
| `Set-Cookie` | `session=AbC; HttpOnly; Secure` | One field sets one cookie; cookie attribute names follow cookie rules; do not join multiple fields with commas. |
| `Content-Length` | `123` | Non-negative decimal integer indicating byte count per context; not an arbitrary token. |
| `Date` | `Sun, 29 Nov 2026 09:00:00 GMT` | Value uses HTTP-date syntax; not a list despite containing a comma. |
| `Location` | `/Docs/Start` | URI reference; comparison rules depend on individual URI components and the server. |
| `Vary` | `Accept-Language, Accept-Encoding` | List of **request field names**; names inside are compared case-insensitively. |

The following sections explain why each row cannot be replaced by a generic `toLowerCase` or `split(",")`.

## 4. Parsing Structured Values: Tokens, Parameters, Lists

### 4.1. `Content-Type`: One Part Case-Insensitive, Another Part Definition-Dependent

~~~http
Content-Type: APPLICATION/JSON; CHARSET=UTF-8
~~~

In the example:

- `APPLICATION/JSON` is the same media type as `application/json`.
- `CHARSET` is the same parameter name as `charset`.
- `UTF-8` and `utf-8` are the same character encoding name.

That does **not** mean every parameter of every media type has a case-insensitive value. Some parameters specified by a media type or specification define case-sensitive values, such as an identifier string. A parser must know the definition of the parameter being processed.

A semicolon `;` in `Content-Type` usually separates parameters. A semicolon appearing inside a quoted value may be **data**, not a delimiter. Use a grammar-compliant parser rather than naive string splitting.

### 4.2. `Accept` and `Accept-Encoding`: Lists with Weights

~~~http
Accept: application/json, text/html;q=0.5
Accept-Encoding: gzip, br;q=0.8
~~~

In `Accept`, the client indicates it wants JSON and also accepts HTML with lower priority. In `Accept-Encoding`, the client indicates which content codings it can receive.

`q` is a *quality value*, typically from `0` to `1`; HTTP syntax limits it to at most three decimal places. `q=0` means quality level 0, meaning that item is not acceptable within that field's rules. Do not treat `q=0.8` as an arbitrary identifier string, and do not reorder items when order can affect selection.

In particular, `Accept: application/json` does **not** declare that the request body is JSON. The field describing the media type **being sent** is `Content-Type`. The same distinction applies to `Accept-Encoding` and `Content-Encoding`.

### 4.3. `Cache-Control`: Case-Insensitive Directive Names

~~~http
Cache-Control: PRIVATE, Max-Age=60
~~~

`PRIVATE` and `private` are the same directive; `Max-Age` and `max-age` are as well. The value `60` must be understood as **60 seconds under `max-age` semantics**, not a free-form string or connection keep-alive duration.

Directives differ semantically even though they are all tokens:

- `no-cache`: a cache may store under permitted conditions, but must revalidate with the origin per rules before reusing.
- `no-store`: caches must not store the request/response within the scope of this directive.
- `private`: restricts storage in shared caches according to the directive's semantics.

Converting `NO-STORE` to `no-store` when **parsing directive names** can be valid. However, lowercasing the entire value before knowing which parts are directive names, parameters, or extension strings can corrupt application-extended fields.

### 4.4. `Vary`: Values That Are *Field Names*

~~~http
Vary: ACCEPT-LANGUAGE, Accept-Encoding
~~~

`Vary` tells caches that the listed **request** fields affect response selection. Because the values are **field names**, `ACCEPT-LANGUAGE` is equivalent to `accept-language`. However, after locating the right request field, a cache must still follow the appropriate selection/comparison rules for that field's value; it cannot assume all header values become equivalent after lowercasing.

`Vary: *` has special semantics: a cache cannot reuse the response for another request by matching a finite set of fields. Do not treat `*` as an ordinary request header name.

## 5. Values That Must Be Preserved or Handled Specially

### 5.1. `ETag` and `If-None-Match`: Case-Sensitive

An entity tag is a representation validator. The opaque identifier inside an entity tag is strictly case-sensitive:

~~~http
ETag: "RevisionA"
~~~

`"RevisionA"` differs from `"revisiona"`. If the client sends:

~~~http
If-None-Match: "revisiona"
~~~

Do not consider the condition to match `"RevisionA"` merely because the two strings look similar under case-insensitive comparison.

HTTP also has **weak ETags** prefixed with `W/`:

~~~http
ETag: W/"RevisionA"
~~~

In **strong** comparison, a weak validator is not considered equivalent to a strong validator. In **weak** comparison, `W/"RevisionA"` can match `"RevisionA"` because they share the opaque tag; however, `W/"revisiona"` still has a different opaque tag. `If-None-Match` uses the weak comparison rule for its condition under HTTP Semantics; for `GET`, a matching condition can typically result in `304 Not Modified`.

> **Remember:** The field names `ETag`/`etag` are the same. Characters **inside the quotation marks of an ETag value** must not be altered.

### 5.2. `Authorization`: Scheme and Credentials Are Two Different Parts

~~~http
Authorization: Bearer REDACTED_TOKEN
~~~

In HTTP authentication grammar, the **authentication scheme name** such as `Bearer` is case-insensitive. Thus `Bearer` and `bearer` refer to the same scheme. However, the credentials that follow are data defined by the scheme; a bearer token is an opaque value that must be preserved verbatim.

Illustration of the rule:

~~~text
Bearer AbCdEf  → scheme Bearer, credentials AbCdEf
bearer AbCdEf  → same scheme, same credentials
Bearer abcdef  → same scheme, different credentials
~~~

Do not put real tokens in documentation, logs, or client-facing error messages. Do not lowercase the entire `Authorization` value when checking permissions, and do not use case-insensitive comparison for credentials unless the specification of that specific authentication mechanism requires it.

### 5.3. `Cookie` and `Set-Cookie`: Matching the Field Name Is Not Enough

~~~http
Cookie: session=AbC123; theme=dark
~~~

`Cookie` and `cookie` are the same field name; however, cookie name `session`, value `AbC123`, and cookie components have their own rules. Do not lowercase `AbC123` to `abc123`, as doing so could turn a valid session into a different or invalid session.

The server may send:

~~~http
Set-Cookie: session=AbC123; Secure; HttpOnly; Path=/
Set-Cookie: theme=dark; SameSite=Lax; Path=/
~~~

- Two `Set-Cookie` lines create two cookie-setting instructions; **do not merge these two lines with a comma** like an `Accept` list.
- Attribute names like `Secure`, `HttpOnly`, `SameSite`, or `Path` are parsed per cookie syntax and may have different comparison rules from cookie names/values.
- `;` separates cookie components in the appropriate contexts; the comma inside cookie `Expires` is another example of why splitting every header on commas is wrong.

### 5.4. `Location`: URIs Have No Single Case Rule

~~~http
HTTP/1.1 302 Found
Location: https://EXAMPLE.com/Docs/Start
~~~

`Location` contains a URI reference. Domain names in the host are generally compared case-insensitively; the path `/Docs/Start` may **differ from** `/docs/start` depending on the resource-serving system. Query parameters and fragments also have their own semantics.

Therefore, do not lowercase the entire `Location` value just because the hostname is case-insensitive. Also, `Location` can appear alongside `201 Created` to point to the newly created resource; you must combine it with the **status code** to understand the semantics, rather than assuming every `Location` is a redirect.

### 5.5. `Date`, `Retry-After`, and `Content-Length`: Data Types Must Be Validated

~~~http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Retry-After: 120
Content-Length: 123
~~~

- `Date` uses HTTP-date syntax; the comma in `Sun, ...` does **not** turn it into a list of field values. Senders must follow the standard date format when generating values.
- `Retry-After` accepts a timestamp in HTTP-date syntax **or** a non-negative integer of seconds, depending on value form; `120` suggests a 120-second delay. This field can appear in responses such as `503` or `429`.
- `Content-Length` only accepts non-negative decimal integer digits; byte-count semantics depend on method, status, and message framing. `Content-Length: twelve` is invalid.

Do not determine an HTTP body solely from `Content-Length`: `HEAD` and `304 Not Modified` responses have special rules, and `204 No Content` carries no message content. Furthermore, in HTTP/1.1 you must check the interaction between `Content-Length` and `Transfer-Encoding` per framing rules to avoid misinterpreting message boundaries.

## 6. Same Name Appearing Multiple Times: Field Rules Decide Handling

Sometimes an HTTP field section contains two lines with different casing that are actually **the same field**:

~~~http
Accept: application/json
accept: text/plain;q=0.5
~~~

For `Accept`, this can be interpreted using list syntax, semantically equivalent to:

~~~http
Accept: application/json, text/plain;q=0.5
~~~

By contrast, the following two lines are **not** two different field types:

~~~http
Content-Length: 12
content-length: 17
~~~

These are two **conflicting values of the same `Content-Length` name**. Do not randomly pick one number, do not treat the lowercase line as “another header”, and do not silently edit it to match the body. It must be handled according to HTTP/1.1 validation and framing rules; disagreement between a proxy and server over length can cause severe bugs, including request smuggling.

In some situations, identical `Content-Length` values may be normalized or the message rejected according to applicable rules. This does **not** permit arbitrarily combining any duplicate-named fields.

### 6.1. Quick Decision Table

| Situation | Automatically merge with comma? | What should be done? |
|---|---|---|
| Two `Accept` lines | Permitted, per list syntax | Preserve order and parse media ranges and quality values |
| Two `Cache-Control` lines | Permitted when following field definition | Parse each directive; handle conflicting directives per standard |
| Two `Set-Cookie` lines | **No** | Keep each cookie-setting instruction separate |
| Two `Content-Length` lines | **Do not treat as a general list** | Strictly validate duplicate/conflicting values and framing |
| `Date` containing a comma | **No** | Parse HTTP-date syntax |
| `Vary` containing multiple names | Per field-name list syntax | Compare the field names inside case-insensitively |

### 6.2. Why `split(",")` Is Often Wrong

Commas sometimes act as list delimiters, but can also be characters within another syntax:

~~~http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Content-Disposition: attachment; filename="report,a.csv"
Set-Cookie: sid=abc; Expires=Sun, 29 Nov 2026 09:00:00 GMT; Path=/
~~~

Those three commas do not play the same role as commas separating media ranges in `Accept`. A general parser must understand field structure and quoted-string syntax; better yet, use dedicated parsers provided by an HTTP library.

## 7. Implementing Header Lookup in Java

With Java 11+, `java.net.http.HttpHeaders` represents headers as a map of names to lists of values. Lookup methods such as `firstValue` and `allValues` use case-insensitive field names. The example below constructs headers locally and **sends no network requests**:

~~~java
import java.net.http.HttpHeaders;
import java.util.List;
import java.util.Map;

public class HeaderNamesDemo {
    public static void main(String[] args) {
        HttpHeaders headers = HttpHeaders.of(
            Map.of(
                "Content-Type", List.of("APPLICATION/JSON"),
                "ETag", List.of("\"RevisionA\""),
                "Accept", List.of("application/json", "text/plain;q=0.5")
            ),
            (name, value) -> true
        );

        // Field name lookup is case-insensitive.
        String mediaType = headers.firstValue("content-type").orElseThrow();
        String etag = headers.firstValue("ETAG").orElseThrow();
        List<String> acceptable = headers.allValues("aCcEpT");

        System.out.println(mediaType);  // APPLICATION/JSON
        System.out.println(etag);       // "RevisionA"
        System.out.println(acceptable); // two Accept values

        // This is valid specifically for a media type without parameters.
        System.out.println(mediaType.equalsIgnoreCase("application/json")); // true

        // Opaque validators preserve case sensitivity.
        System.out.println(etag.equals("\"revisiona\"")); // false
    }
}
~~~

The example uses `equalsIgnoreCase` specifically for a **simple media type without parameters**. Do not apply this method to “parse” every `Content-Type` field, because real values may contain parameters, quotes, and specific rules. When handling multi-valued `Accept`, keep the list and use a parser that understands quality values; when handling `Set-Cookie`, keep each line separate.

In application code, if you receive data from another HTTP framework, check the API contract: some APIs return the **first value**, some return **all values**, and some return a pre-joined string. Case-insensitive name lookup is not enough if duplicate values are lost.

## 8. Safe and Consistent Field Processing Workflow

When building parsers, middleware, gateways, or response-reading code, you can apply this workflow:

1. **Identify protocol version and field location.** In HTTP/1.1 read header lines after the start-line; in HTTP/2/HTTP/3 read the field block and pseudo-headers in context.
2. **Validate field name syntax.** For HTTP/1.1, names are ASCII tokens with no space before the colon; for HTTP/2/HTTP/3, regular field names must be lowercase.
3. **Look up names case-insensitively.** Use an HTTP API or ASCII case-insensitive rules; do not treat `Host` and `host` differently based on casing.
4. **Preserve the value until you know which field you are handling.** Strip surrounding whitespace when permitted by grammar; do not unconditionally alter casing, quotes, or delimiters.
5. **Parse using the field's definition.** Is it a list? What rules apply to token names and parameters? Is the value a number, date, URI, cookie, or opaque token?
6. **Handle repeated fields per field.** Do not merge `Set-Cookie`; reject or validly handle duplicate `Content-Length`; do not skip lines just because their names have different casing.
7. **Apply semantics according to method/status/request/response.** `Content-Type` describes content being sent, `Accept` is the preference to receive; `Location` depends on status; `ETag` interacts with conditional requests and caching.
8. **Maintain security boundaries.** Do not assemble header values from data containing arbitrary CR/LF, do not log credentials; proxies must agree on field name rules and strip connection-specific fields per standard.

For example, a proxy that applies a policy only to the exact string `Content-Length` while forwarding `content-length` verbatim can create a discrepancy between proxy and origin in how messages are parsed. **Every processing layer must share the same understanding of field names and framing rules.**

## 9. Practice Scenarios with Solutions

### Scenario A — Two Names or Two Fields?

~~~http
Accept-Language: vi
accept-language: en;q=0.5
~~~

**Question:** Did the client send one field or two completely different fields?

**Answer:** The same *field name* (`Accept-Language`) appears twice, with two values. Because its syntax is a list, the values can be combined equivalently to `vi, en;q=0.5` while respecting order and syntax.

### Scenario B — Can ETag Be Lowercased for Easier Comparison?

~~~http
ETag: "ReleaseA"
If-None-Match: "releasea"
~~~

**Question:** Do the two validators match?

**Answer:** No. The opaque part of an entity tag is case-sensitive. Moreover, seeing both fields in this single illustrative snippet does not form a complete conditional flow: in practice `ETag` is usually in a response and `If-None-Match` in a subsequent request. You must check both directions and conditional semantics properly.

### Scenario C — Media Type and Path

~~~http
Content-Type: APPLICATION/JSON
Location: /Docs/Intro
~~~

**Question:** Can both values be converted to lowercase?

**Answer:** When comparing media types, `APPLICATION/JSON` is equivalent to `application/json`. However, `/Docs/Intro` may point to a different resource from `/docs/intro` on the server. Do not arbitrarily lowercase the `Location` value.

### Scenario D — Two Conflicting Length Fields

~~~http
Content-Length: 5
content-length: 9
~~~

**Question:** Pick the value on the first line because its capitalization looks “standard”?

**Answer:** No. Both lines have the same HTTP field name and conflicting values. An HTTP/1.1 parser must handle invalid messages per framing rules; never pick a line arbitrarily.

### Scenario E — Merge Set-Cookie with a Comma?

~~~http
Set-Cookie: session=Aa1; HttpOnly; Path=/
set-cookie: theme=dark; Path=/
~~~

**Question:** Can they be merged into `Set-Cookie: session=Aa1; ..., theme=dark; ...`?

**Answer:** No. The two `Set-Cookie` lines must be kept separate so the client processes each cookie. Different casing on the field name does not change this exception rule.

### Scenario F — Authorization Scheme and Token

~~~text
Bearer AbC12
bearer AbC12
Bearer abc12
~~~

**Question:** Which pairs share the same scheme? Which pairs share the same credentials?

**Answer:** All three use the same scheme `Bearer`. The first two lines share the same credentials `AbC12`; the third line has different credentials. The case-insensitivity rule of the scheme name does not extend to the bearer token.

## 10. Takeaways

| Question When Reading Headers | Correct Answer |
|---|---|
| Are `Content-Type` and `content-type` the same field name? | **Yes.** Field names are compared case-insensitively. |
| Can HTTP/2 or HTTP/3 transmit `Content-Type` with uppercase `C` and `T`? | **No.** Field names on the wire must be lowercase. |
| Can every field value be `toLowerCase()`-ed before reading? | **No.** Each field has its own syntax and value rules. |
| Is `APPLICATION/JSON` the same as `application/json`? | **Yes** as a media type. Accompanying parameters must be handled according to their definitions. |
| Are `"RevisionA"` and `"revisiona"` the same in `ETag`? | **No.** Opaque tags are case-sensitive. |
| Can all lines with the same name be joined with a comma? | **No.** `Set-Cookie` is a critical exception; `Content-Length` requires special validation. |
| Can every field value be split at commas? | **No.** `Date`, quoted values, and cookies have their own rules. |

To understand HTTP request–response exchanges accurately, remember the processing chain: **identify field name → look up case-insensitively → parse value per field specification → cross-check against method, status, body, cache, redirect, and protocol version**.

### Normative References

- [RFC 9110 — HTTP Semantics, Section 5: Fields](https://www.rfc-editor.org/rfc/rfc9110.html#section-5): field names, values, field sections, and combining rules.
- [RFC 9110 — Content-Type](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.3), [ETag](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.8.3), [Authorization](https://www.rfc-editor.org/rfc/rfc9110.html#section-11.6.2): examples of values with different semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): message syntax, field lines, and framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): field blocks, pseudo-headers, and lowercase name requirements.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Cache-Control`, `Vary`, and validators.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): `Cookie` and `Set-Cookie` syntax; consult newer updates as well when implementing cookies.
- [IANA HTTP Field Name Registry](https://www.iana.org/assignments/http-fields/http-fields.xhtml): look up field names and defining specifications.
