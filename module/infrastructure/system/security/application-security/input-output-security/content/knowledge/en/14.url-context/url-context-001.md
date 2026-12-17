# Percent Encoding for Parameter Values

## Objectives and Scope

Query parameters frequently carry client-controlled data: search keywords, display names, filters, reference codes, or a callback URL. If that value is concatenated directly into a query string, characters such as `&`, `=`, `#`, `?`, `%`, or spaces can be interpreted as delimiters or URL syntax rather than data. Percent encoding represents the bytes of a value as `%HH` sequences so the parser does not confuse the value's content with the query structure.

This lesson belongs to the **URL context** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. This domain guides the design of controls for untrusted data entering and leaving an application; distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts. Within this scope, it is necessary to know how to properly encode each parameter value, parse and decode exactly once, and avoid confusing percent encoding with URL validation, authorization checks, or HTML encoding.

Percent encoding is a data representation in a URL. It does not encrypt secrets, does not make a URL trustworthy, and does not by itself prevent XSS, open redirect, SSRF, or injection in other sinks. After the parser recovers the parameter value, the application must still validate against a schema, check authorization, and use safe APIs at the point of use.

## 1. Query String Structure and the Role of Parameter Values

A URL can contain a path, query, and fragment. A query usually starts with `?`; key/value pairs are usually separated by `&`, and keys and values are usually separated by `=`:

```text
https://app.example/search?q=coffee&page=2#results
                         │       │       └─ fragment
                         │       └─ parameter page = 2
                         └─ parameter q = coffee
```

In this example, `&` and `=` are structural query characters. If the value of `q` is `tea&role=admin` and it is concatenated directly into the URL:

```text
/search?q=tea&role=admin
```

the parser may interpret it as two parameters: `q=tea` and `role=admin`. If `&` belongs to the data of `q`, it must be encoded as `%26`; the `=` sign inside the value must also be encoded as `%3D`.

Correct example:

```text
/search?q=tea%26role%3Dadmin
```

After the query parser decodes once, the application receives the value `tea&role=admin` as the data of parameter `q`, not as a new parameter.

### 1.1. Parameter Values and Parameter Names

Both keys and values are data components and must be placed into the URL using the appropriate API. Do not let clients create privileged parameter names via string concatenation. For application-controlled parameter names, use fixed names. If the name is chosen by the client, restrict it with an allowlist and still use the URL API to serialize.

Do not use a raw query string to make authorization decisions. For example, `role=admin`, `tenantId=...`, or `isPaid=true` in a query is not proof of role, tenant, or payment status. The server must obtain identity from the authenticated principal and check permissions on the resource.

## 2. How Percent Encoding Works

Percent encoding represents a byte with a `%` sign followed by two hexadecimal digits. For example, byte `0x26` (the `&` character) is represented as `%26`; byte `0x20` (space) is `%20` in standard percent encoding.

For Unicode text, the process is:

1. Convert the value into bytes according to the encoding specified by the protocol, typically UTF-8.
2. Keep bytes/characters permitted in the component according to the API's rules.
3. Represent bytes that need escaping as `%HH`.

UTF-8 examples:

| Value | UTF-8 Bytes | Percent-encoded (illustrative) |
| --- | --- | --- |
| `A` | `41` | `A` |
| Space | `20` | `%20` |
| `&` | `26` | `%26` |
| `=` | `3D` | `%3D` |
| `+` | `2B` | `%2B` |
| `#` | `23` | `%23` |
| `ế` | `E1 BA BF` | `%E1%BA%BF` |

Both uppercase and lowercase hex digits in `%HH` are generally accepted by parsers; serializers typically produce uppercase for consistent representation. Each `%HH` represents one byte, not necessarily a complete Unicode character. A multi-byte UTF-8 character becomes multiple `%HH` sequences.

Percent encoding applies per component. Do not encode the entire URL because structural delimiters such as `:`, `/`, `?`, `&`, and `=` must remain in their appropriate positions for the URL structure to remain valid.

## 3. Query Parameters and form-urlencoded

In web practice, query parameters are commonly processed according to `application/x-www-form-urlencoded` rules, which is also the rule used by the browser's `URLSearchParams` when serializing queries:

- Spaces are serialized as `+`.
- Literal plus signs `+` are encoded as `%2B`.
- Delimiters such as `&` and `=` inside values are percent-encoded.
- UTF-8 bytes are represented with `%HH` sequences when needed.

This differs from how many people think of general percent encoding, where spaces are typically written as `%20`. Both `%20` and `+` can represent a space in a form-urlencoded context, but `+` does not always mean a space in every URI parser.

| Raw query | When parsed as form-urlencoded |
| --- | --- |
| `q=hello+world` | `q` is `hello world` |
| `q=hello%20world` | `q` is `hello world` |
| `q=C%2B%2B` | `q` is `C++` |
| `q=C++` | `q` is typically `C  ` under form-urlencoded rules |
| `q=A%26B` | `q` is `A&B` |

Therefore, if a value needs to contain a literal plus sign, it must be encoded as `%2B`. Do not manually replace spaces with `+` or `%20` via string manipulation when a URL API is available to manage serialization.

### 3.1. Using URLSearchParams in JavaScript

`URLSearchParams` accepts raw values and encodes them automatically during serialization:

```js
const url = new URL("https://app.example/search");
url.searchParams.set("q", "C++ & trà sữa");
url.searchParams.set("page", "2");

console.log(url.toString());
// https://app.example/search?q=C%2B%2B+%26+tr%C3%A0+s%E1%BB%AFa&page=2
```

Do not call `encodeURIComponent()` before passing a value into `searchParams.set()`. If the value has already become `C%2B%2B`, `URLSearchParams` will treat the `%` sign as data and encode it as `%25`, producing `C%252B%252B`. After one parse, the server receives the literal string `C%2B%2B` instead of `C++`.

### 3.2. Using URLSearchParams to Parse

On the receiving side, the parser also decodes parameters according to form-urlencoded rules:

```js
const url = new URL(request.url);
const query = url.searchParams;

const searchTerm = query.get("q");
const pageValues = query.getAll("page");
```

`get()` returns the first value if a key is repeated; `getAll()` returns all values. Applications must define how to handle duplicate parameters. For parameters affecting permissions, redirects, tenants, or business state, it is generally best to reject cases with multiple values rather than letting proxies, frameworks, and applications pick first/last differently.

## 4. Encode the Value Properly, Do Not Encode the Entire URL

Suppose you need to build a search URL with a value containing `&`, `#`, and spaces. Direct string concatenation easily alters the structure:

```js
// Unsafe: q may contain query or fragment delimiters.
const href = "/search?q=" + userInput;
```

Replace with the URL API:

```js
const url = new URL("/search", "https://app.example");
url.searchParams.set("q", userInput);
const href = url.toString();
```

The URL API is responsible for placing the value into the right component and serializing it. The application must still validate the base URL and navigation permissions if the URL is used as a redirect or external link.

### 4.1. When a Parameter Value Is Itself a URL

Sometimes a parameter carries another URL, such as a callback or return target. The inner URL is the value of the outer parameter; therefore, parse/validate the inner URL according to its own policy, then pass that URL string as the raw value to the outer URL API:

```js
const returnTarget = new URL(candidateReturnUrl);

if (returnTarget.protocol !== "https:" ||
    returnTarget.origin !== "https://portal.example") {
  throw new Error("Redirect target is not allowed");
}

const outer = new URL("https://app.example/continue");
outer.searchParams.set("returnTo", returnTarget.toString());
```

`URLSearchParams` will percent-encode `:`, `/`, `?`, `&`, and any necessary characters of the inner URL so it stays intact inside a single parameter value. When the server parses the outer URL once, `returnTo` reverts to the inner URL string. Then the application parses that URL and re-checks the allowlist before redirecting.

Percent encoding does not prove `returnTo` is trustworthy. An attacker can perfectly encode a URL pointing to a malicious domain. Redirect targets must be checked for scheme, host/origin, port, and path rules against an allowlist; prefer mapping an internal destination code to a preconfigured URL.

### 4.2. Path Segments Are Not Like Query Values

Query parameter values, path segments, and full URLs have different rules. `URLSearchParams` is for queries. If data needs to be placed into a path segment, encode the segment separately using the appropriate API; do not let `/` in input accidentally create extra segments.

```js
const itemId = "folder/name?draft=true";
const url = new URL("https://app.example/items/");
url.pathname += encodeURIComponent(itemId);
```

In real applications, avoid appending to `pathname` in ways that alter existing encoding of other segments. Use an appropriate router/URL builder and test how the framework parses paths. Do not encode an entire path or an entire URL as a single value.

## 5. Decode Exactly Once and Avoid Double Decoding

Percent encoding is a byte representation within a component. When a parser receives a URL, it typically percent-decodes components according to the protocol/framework contract. After that step, the handler usually receives the decoded value.

Examples:

| Value | Meaning across steps |
| --- | --- |
| `A&B` | Original value containing `&`. |
| `A%26B` | URL representation of the value `A&B`. |
| `A%2526B` | URL representation of the literal string `A%26B`. |

One decode of `A%2526B` yields `A%26B`. If decoded a second time, the result becomes `A&B`. If the first layer validated the literal `%26` string but a later layer decodes again, the used value will differ from the checked value. This can cause parameter injection, path traversal, or allowlist bypass.

Rules:

1. Identify to what extent the framework has already parsed and decoded the query/path.
2. Use the parsed value from the framework; do not call `decodeURIComponent()` again unless an explicit contract requires decoding a nested data layer.
3. If a parameter value legitimately contains another percent-encoded string per business logic, treat the inner layer as a separate format after parsing the outer URL layer; validate before decoding that layer.
4. Do not decode in a loop until the string has no `%HH` left.
5. Check and reject malformed percent escapes according to the parser policy; do not repair invalid strings differently across layers.

Common mistake example:

```js
// The framework has already parsed the query parameter into a value.
const value = new URL(request.url).searchParams.get("path");

// Avoid: decoding a second time when there is no nested data contract.
const path = decodeURIComponent(value ?? "");
```

If a client sends a literal `%2F` as data, the serializer must encode `%` as `%25`, producing `%252F`. After one parse, the application receives the literal `%2F`. A second decode turns it into `/`, which can alter path boundaries.

## 6. Validate After Parsing and Decoding

Percent encoding only protects the syntactic boundary of a component. After the parser decodes the value, the server must still check:

- Data type and schema: string, number, enum, date, or identifier.
- Length, size, and parameter count limits.
- Allowed value set or specific grammar.
- Unicode, control characters, and normalization policy if required by the field.
- Business rules, such as positive page numbers and bounded page sizes.
- Access permissions on the resource referenced by the value.

Do not check an allowlist against the raw percent-encoded string and assume the decoded value stays the same. For example, an allowlist accepting only letters could be bypassed if the application checks before decoding while a later layer decodes into delimiters. The pipeline must be consistent: the parser decodes per contract, validation runs on the parsed/canonicalized value, and subsequent layers use that exact value.

### 6.1. Parameter Pollution and Duplicate Keys

A query may contain the same key multiple times:

```text
/transfer?account=100&account=200
```

One library might return the first value, another the last value, while another layer keeps an array. If a proxy checks `account=100` while the application uses `account=200`, security decisions can be bypassed.

For critical parameters:

- Define which keys are allowed to repeat (e.g., `tag`) and which must be unique.
- For single-valued keys like `redirect`, `tenant`, `role`, `amount`, or `account`, reject when multiple values are present.
- Use a consistent parser between gateway and application; do not parse raw queries under two different rule sets.
- Do not rely on parameter order as an authorization mechanism.

### 6.2. Invalid Percent Escapes and UTF-8

For example, `%`, `%2`, and `%GG` are not complete percent escapes. After decoding `%HH` into bytes, the byte sequence must conform to the encoding specified by the protocol, typically UTF-8 for text data.

Parsers may differ on whether they reject, preserve, or replace malformed escapes and invalid UTF-8. Choose a clear policy at the boundary; for parameters affecting identifiers, paths, permissions, or routing, reject malformed data instead of substituting another character. Do not let proxies and backends interpret them differently.

Do not use `decodeURIComponent()` as a generic validator and ignore errors. The function can throw exceptions on malformed escapes or invalid UTF-8 sequences; catch errors and return an appropriate validation response without leaking stack traces.

## 7. Percent Encoding Is Not Protection for Every Sink

Once parsed, a parameter value becomes data again. When using it elsewhere, the protection mechanism of that specific sink must be applied:

| Usage Sink | Handling Approach | Why percent encoding is insufficient |
| --- | --- | --- |
| HTML text/attribute | Template auto-escaping or DOM APIs like `textContent`/`setAttribute` | URL decoding restores characters; the HTML parser has its own grammar. |
| JavaScript | Avoid embedding into source; use JSON/APIs and DOM APIs | Percent encoding is not JavaScript string escaping. |
| URL redirect | Parse URL, allowlist scheme/host/origin/path, and apply redirect policy | Malicious URLs can still be completely valid percent-encoded strings. |
| SQL | Prepared statements/parameterized queries | Query values can contain quotes or SQL characters after decoding. |
| Shell/process | Dedicated APIs passing arguments separately; avoid shell | Percent encoding does not prevent the shell from interpreting characters after decoding. |
| Log | Structured logger, escape control characters, and redact secrets | Newline/control characters can be valid after decoding and forge logs. |

For example, a query value `q=%3Cscript%3E` is parsed into `<script>`. If displayed in HTML, HTML text encoding or `textContent` is required. Do not assume that because it went through percent encoding, it can be assigned to `innerHTML`.

## 8. End-to-End Example

Suppose a search API receives `q` and `page`. A safe processing flow could be:

```ts
function parseSearchRequest(requestUrl: string) {
  const url = new URL(requestUrl, "https://app.example");
  const params = url.searchParams;

  // q is a single value; reject repeated parameters to avoid parser ambiguity.
  const qValues = params.getAll("q");
  if (qValues.length !== 1) {
    throw validationError("q_must_appear_once");
  }

  const pageValues = params.getAll("page");
  if (pageValues.length > 1) {
    throw validationError("page_must_appear_at_most_once");
  }

  const q = qValues[0];
  if (q.length > 200) throw validationError("q_too_long");

  const rawPage = pageValues[0] ?? "1";
  if (!/^[0-9]+$/.test(rawPage)) {
    throw validationError("invalid_page");
  }
  const page = Number(rawPage);
  if (!Number.isSafeInteger(page) || page < 1 || page > 100) {
    throw validationError("page_out_of_range");
  }

  return { q, page };
}
```

The illustrative example assumes `requestUrl` has been provided by the framework as a valid URL; real applications should use the request's URL object and the standard parser configured by the framework. `URLSearchParams` has already decoded the parameters. Do not call `decodeURIComponent(q)` again. Then, when querying the database, use parameterized queries; when rendering `q`, use text APIs or template auto-escaping.

Building the corresponding link:

```ts
function buildSearchUrl(q: string, page: number): string {
  const url = new URL("/search", "https://app.example");
  url.searchParams.set("q", q);
  url.searchParams.set("page", String(page));
  return url.toString();
}
```

The builder accepts raw values. Do not pass `encodeURIComponent(q)` into `set()` because `URLSearchParams` will encode the `%` sign again.

## 9. Testing Percent Encoding

Tests should verify both directions: the serializer generates a structurally valid URL and the parser restores the exact value. Abnormal inputs and actual framework parser behavior must also be tested.

| Original value | Expected query value under form-urlencoded | Value after parsing |
| --- | --- | --- |
| `hello world` | `hello+world` | `hello world` |
| `C++` | `C%2B%2B` | `C++` |
| `A&B` | `A%26B` | `A&B` |
| `x=y` | `x%3Dy` | `x=y` |
| `100%` | `100%25` | `100%` |
| `a#b` | `a%23b` | `a#b` |
| `trà sữa` | `tr%C3%A0+s%E1%BB%AFa` | `trà sữa` |
| Literal `%2F` | `%252F` | `%2F` |

Tests should include:

- Delimiters `&`, `=`, `?`, `#`, plus sign `+`, percent sign `%`, and spaces.
- Vietnamese Unicode, emojis, and multi-byte UTF-8 strings.
- Malformed escapes such as `%`, `%2`, `%GG`; invalid UTF-8 after percent decoding.
- Values containing literal `%2F`, `%26`, or `%25` to verify decoding occurs only once.
- Duplicate query keys, unknown keys, empty parameters, and missing parameters.
- Nested URLs in parameters, including off-allowlist hosts, unsupported schemes, and unusual ports/paths.
- Comparing behavior across gateway, framework, service, and cache key.
- Checking parsed values when passed into HTML, SQL, redirects, and logs.

Round-trip test with the URL API:

```js
const samples = [
  "hello world",
  "C++ & trà sữa",
  "100%",
  "a#b?c=d",
  "%2F",
  "<script>alert(1)</script>"
];

for (const sample of samples) {
  const url = new URL("https://app.example/search");
  url.searchParams.set("q", sample);
  const parsed = new URL(url.toString());
  if (parsed.searchParams.get("q") !== sample) {
    throw new Error("Query value round-trip mismatch");
  }
}
```

A round-trip test only verifies encoding/decoding of the component; it does not prove that a redirect target is safe, that data is valid for business logic, or that the final sink is protected.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Concatenating input directly into `?q=` | `&`, `#`, or `=` can alter query structure. | Use URL API/`URLSearchParams`. |
| Encoding the entire URL | Structural delimiters are encoded, breaking the URL. | Encode individual parameter values or path segments. |
| Encoding before passing to `URLSearchParams` | `%` is encoded as `%25`, causing double encoding. | Pass raw values to the URL API. |
| Decoding parameters twice | `%252F` can turn into `/` after an unintended second decode. | Trust the parser boundary and decode exactly once. |
| Assuming `+` is always a plus sign | In form-urlencoded, `+` is usually parsed as a space. | Use `%2B` for literal plus signs and understand parser rules. |
| Using percent encoding to "sanitize" redirect URLs | Malicious URLs can still be validly encoded. | Parse the URL and allowlist scheme/host/origin/path. |
| Not handling duplicate keys | Proxies and applications may pick different values. | Reject duplicates for single-valued keys; define rules clearly for multi-valued keys. |
| Validating raw strings before parser decoding | The decoded value may differ from the checked value. | Parse once and validate on the parsed/canonicalized value. |
| Trusting parameters to determine permissions | Clients can tamper with `role`, `tenant`, `account`, or `price`. | Obtain the principal from the server and check authorization independently. |
| Assuming URL-encoded values are safe for HTML/SQL/shell | Sinks will interpret decoded data under their own grammars. | Use output encoding or safe APIs at the sink. |

## 11. Review Checklist

- [ ] URLs are constructed using standard parsers/builders; queries are not concatenated from input strings.
- [ ] Parameter names and values are set via the appropriate component APIs.
- [ ] Non-ASCII text is encoded as UTF-8; percent triplets represent the exact bytes.
- [ ] Form-urlencoded rules (`+` as space) are distinguished from general percent encoding; literal plus signs are represented as `%2B` when needed.
- [ ] The entire URL is not encoded when only a query value or path segment needs encoding.
- [ ] Framework/parser decodes exactly once; there is no repeated decoding in middleware/services.
- [ ] Malformed escapes and invalid UTF-8 are handled consistently, preferring rejection on sensitive data.
- [ ] Validation runs on parsed and canonicalized values according to policy.
- [ ] Duplicate parameters have clear policies; single-valued keys do not suffer ambiguous first/last selection by parsers.
- [ ] Redirect targets are parsed and checked against an allowlist independently of percent encoding.
- [ ] Parameters are not used as identity, roles, or permissions without server-side verification.
- [ ] Decoded data is protected again for HTML, JavaScript, SQL, shell, and log sinks.
- [ ] Round-trip tests exist for delimiters, `%`, `+`, Unicode, literal percent sequences, malformed escapes, and duplicate parameters.

## Conclusion

Percent encoding keeps parameter values intact within a query by representing bytes that need escaping as `%HH`; for web text, Unicode bytes are typically generated from UTF-8. Use `URLSearchParams` or a URL builder to set raw values, understand form-urlencoded rules where `+` represents a space, and decode only once at the parser boundary. After decoding, you must still validate schemas, handle duplicate parameters, check permissions, and protect the appropriate sinks. Percent encoding preserves URL structure; it does not validate redirect targets and does not replace HTML encoding, parameterized SQL, or safe process APIs.
