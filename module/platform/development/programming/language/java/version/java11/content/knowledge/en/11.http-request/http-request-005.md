# Multi-Value Headers and Name/Content Rules in HTTP Requests (Java 11+)

## 1. Why Must HTTP Requests Understand Multi-Value Headers?

An HTTP request often carries metadata as **header name/value** pairs, for example:

```http
GET /api/items HTTP/1.1
Accept: application/json
Accept: text/plain
X-Trace: request-123
```

Each line has a **header name** (to the left of the colon) and a **value** (to the right of the colon). Some headers, such as `Accept`, allow multiple values. However, not every header may be repeated arbitrarily: the meaning of each header depends on **that specific field's definition** under HTTP standards.

Since **Java 11**, the standard `java.net.http` module provides `HttpRequest`, `HttpRequest.Builder`, `HttpHeaders`, and `HttpClient`. This remains the current API for building HTTP requests.

```java
import java.net.URI;
import java.net.http.HttpRequest;

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"))
        .header("Accept", "application/json")
        .header("Accept", "text/plain")
        .build();
```

`HttpRequest.newBuilder(...)` constructs the request configuration; `build()` produces an immutable `HttpRequest`. **Calling `build()` alone does not send the request over the network.** Sending requires `HttpClient.send(...)` or `sendAsync(...)`; the verification examples in this lesson only build and inspect headers, so they run offline.

Lesson objectives:

1. Know when `header()` **adds** values and when `setHeader()` **replaces** values.
2. Use `headers(String...)` with proper name-value pair formatting.
3. Read `HttpHeaders.allValues`, `firstValue`, and `map`.
4. Understand that **header names are case-insensitive**, whereas **values are not automatically parsed/split**.
5. Follow **naming rules** and **content rules**, avoiding header injection and HTTP-client-managed headers.

## 2. Three Methods on HttpRequest.Builder

### 2.1. `header(String name, String value)` — Append One Value

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/data"))
        .header("Accept", "application/json")
        .header("Accept", "text/plain")
        .build();
```

Each `header("Accept", ...)` call **appends** a value to the list for the same name without replacing previous values. When read back:

```java
System.out.println(request.headers().allValues("Accept"));
// [application/json, text/plain]
```

Specifically, `header("X-Trace", "one")` and `header("x-trace", "two")` have the **same name in HTTP**. Header names are case-insensitive; do not assume different casing creates two independent logical keys.

### 2.2. `headers(String... headers)` — Multiple Name/Value Pairs

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/data"))
        .headers(
                "Accept", "application/json",
                "Accept", "text/plain",
                "X-Mode", "demo")
        .build();
```

`headers(...)` accepts a sequence of `String`s where **even indices are names and odd indices are values**, starting from the first element. To add multiple values for one name, you must **repeat the name in each pair**.

Correct:

```java
.headers("Accept", "application/json",
         "Accept", "text/plain")
```

Wrong argument count:

```java
// INTENTIONALLY WRONG: 3 strings, fails to form complete name-value pairs.
.headers("Accept", "application/json", "X-Mode")
```

With an odd number of arguments or an invalid name/value, the API throws `IllegalArgumentException`. There is no mechanism where `headers("Accept", "a", "b")` automatically treats `"b"` as the second value of `Accept`.

### 2.3. `setHeader(String name, String value)` — Replace Values of the Same Name

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/data"))
        .header("X-Trace", "one")
        .header("x-trace", "two")
        .setHeader("X-TRACE", "replacement")
        .build();

System.out.println(request.headers().allValues("x-trace"));
// [replacement]
```

`setHeader(...)` **overwrites all existing values for that name**, matching the name case-insensitively. If `header(...)` is called again after `setHeader`, the new value will continue to be **appended** to the list.

Use `setHeader` for business fields that must have **a single final value**; use `header` when the field's semantics allow multiple values. Do not assume an arbitrary header may carry multiple values merely because Java supports appending.

### 2.4. Quick Comparison Table

| Builder API | If Name Not Yet Present | If Name Already Present |
| --- | --- | --- |
| `header(name, value)` | Creates single-value list | **Appends** value |
| `headers(name1, value1, name2, value2, ...)` | Adds each pair | **Appends** each value by pair; names may repeat |
| `setHeader(name, value)` | Creates single-value list | **Replaces all** values for that name |

These are **methods for editing request configuration** before `build()`. After `build()`, the `HttpRequest` object is immutable; changing headers requires configuring a new request or working with another Builder. `HttpRequest.Builder` is mutable, but **not designed for concurrent modification by multiple threads without synchronization**.

## 3. HTTP Header Naming Rules (`field-name`)

Under **RFC 9110 §5.1**, an HTTP field name is a **token**, **case-insensitive**. The simplest, most interoperable names usually consist of **ASCII letters, digits, hyphens `-`, and dots `.`**, preferring clear descriptive names such as:

```text
Accept
Content-Type
X-Request-Id
Trace-Id
Cache-Control
```

The valid token set in HTTP is broader (per the `tchar` grammar). However, for clean interoperability with proxies, gateways, and logging systems, **there is no need to use obscure punctuation simply because the specification permits it**.

Examples of **invalid** names:

| Supplied Name | Problem |
| --- | --- |
| `Bad Name` | Contains a space in the name |
| `Bad:Name` | Contains a colon `:`, which separates name and value in HTTP/1.1 syntax |
| `Ten Có Dấu` | Name is not a valid ASCII token |
| Empty string `""` | Missing name |

`HttpRequest.Builder.header`, `headers`, and `setHeader` validate the supplied name. Invalid names throw `IllegalArgumentException`. When handling user-controlled strings, **never concatenate arbitrary input directly into a header name**; use a whitelist of application-defined names instead.

**Names are case-insensitive, so do not depend on a specific casing being stored or transmitted on the network.** `HttpHeaders.allValues("ACCEPT")` and `allValues("accept")` retrieve the same group of values. With HTTP/2, field names on the wire are encoded in lowercase; do not write tests depending on exact uppercase header name preservation.

## 4. Content Rules (`field-value`): Syntactic Validity Still Requires Semantic Correctness

Under **RFC 9110 §5.5**, each header has **its own value syntax**. Values may be media types, languages, numbers, token lists, credentials, etc. Therefore, beyond character checks, values must satisfy the **rules of each specific field**.

Examples:

```java
.header("Accept", "application/json")
.header("X-Request-Id", "req-42")
.header("Content-Type", "application/json; charset=utf-8")
```

All of these are clean ASCII value examples. However, `Content-Type` must **match the actual data type in the body**; labeling something JSON does not turn the body into JSON.

### 4.1. No CR, LF, or NUL in Values

Control characters such as:

- `\r`: carriage return (CR),
- `\n`: line feed (LF),
- `\0`: NUL,

are **invalid and dangerous in header content** because they can confuse header boundaries, leading to **HTTP header injection / response splitting** or HTTP parsing vulnerabilities.

Example rejected by Java:

```java
// INTENTIONALLY WRONG: contains CRLF, seemingly attempting header injection.
HttpRequest.newBuilder(URI.create("https://example.com"))
        .header("X-Note", "ok\r\nInjected: yes");
```

The Java test suite in Section 7 verifies `IllegalArgumentException` in this case.

**Do not handle headers by manually concatenating raw strings like `"X-Note: " + userInput + "\r\n"` and sending them over a socket.** Use the builder API, validate input per application policy, and **reject** invalid values rather than silently stripping dangerous characters in ways that alter data meaning.

### 4.2. Unicode and Encoding in Headers

HTTP headers are **not a place where arbitrary Unicode strings can be written by default** like a UTF-8 body. Fields needing non-ASCII text must follow the **encoding rules of that specific field** (e.g., extension mechanisms for certain field parameters). Do not assume passing emoji or accented Vietnamese characters directly into `header(name, value)` will transmit/decode uniformly across HTTP/1.1, HTTP/2, and all servers.

If you need to send accented UTF-8 text, normally put it in the **request body**, choose an appropriate `BodyPublisher`, and declare the corresponding `Content-Type`. If complex content must be placed in a **custom header**, specify a safe, unambiguous encoding for the receiver and enforce a reasonable length limit.

### 4.3. Do Not Misunderstand Whitespace and Commas

Per HTTP grammar, surrounding whitespace on values has specific handling rules. **Do not rely on leading/trailing whitespace as business data** in a header. For application data requiring whitespace preservation, the body is usually the right place.

More importantly, `HttpHeaders` **does not automatically split** values on commas:

```java
HttpRequest oneEntry = HttpRequest.newBuilder(
        URI.create("https://example.com"))
        .header("Accept", "application/json, text/plain")
        .build();

System.out.println(oneEntry.headers().allValues("Accept").size()); // 1
```

A single value containing a comma remains **one `String` in Java's `List<String>`**. Calling `header("Accept", ...)` twice yields **two elements** in `allValues`. Both representations may be semantically equivalent in HTTP for a list-based header like `Accept`, but they **differ in the structure stored inside `HttpHeaders`**. Splitting values must follow the header's own syntax, not an arbitrary `split(",")`.

## 5. Multi-Value Headers Do Not Mean Every Header Can Be Repeated

**RFC 9110 §5.3** only permits sending multiple field lines with the same name in a way that can be combined into a comma-separated list **when the field's definition allows it**. Thus distinguish:

- **List-based headers:** `Accept` permits multiple media ranges; multiple values can be declared semantically.
- **Single-value headers:** fields like `Content-Type` represent a single media type; conflicting values should not be sent.
- **Fields with special semantics:** `Set-Cookie` normally appears **in HTTP responses**, with one field line per cookie, and **must not be arbitrarily folded with commas**. This is an example exception on the **response** side, not an instruction to add `Set-Cookie` to requests.

Example `Accept` list:

```java
HttpRequest req = HttpRequest.newBuilder(
        URI.create("https://example.com/api"))
        .headers("Accept", "application/json",
                 "Accept", "text/plain")
        .build();
```

`req.headers().allValues("Accept")` has two elements. However, when actually sent, the HTTP client or HTTP version may encode field lines in any protocol-equivalent manner. **Do not write tests asserting an exact number of raw text lines on the wire just because `allValues` has two elements.**

### Preserving Order Within Same-Name Value Groups

`HttpHeaders` preserves the **insertion order of values sharing the same name** when constructing the request. That order can matter for list-based headers. Conversely, `HttpHeaders.map()` **does not guarantee iteration order across different header names**.

For example, calling `header("Accept", "application/json")` followed by `header("Accept", "text/plain")` causes `allValues("Accept")` to return them in insertion order. Do not assume that printing the whole `map()` will always show `Accept` before `X-Mode`.

## 6. Restricted Headers and HTTP-Client-Managed Headers

Not every syntactically valid header name is allowed to be set directly via `HttpRequest.Builder`. The Java HTTP Client may determine or manage certain fields itself.

In the standard JDK HTTP Client implementation, names commonly **restricted by default** include:

- `Connection`
- `Content-Length`
- `Expect`
- `Host`
- `Upgrade`

For example, `Content-Length` depends on how the `BodyPublisher` sends the request body; forcing an incorrect length can break message framing. Under default configuration, the following usually throws `IllegalArgumentException`:

```java
// INTENTIONALLY WRONG under default JDK configuration:
HttpRequest.newBuilder(URI.create("https://example.com"))
        .header("Content-Length", "5");
```

Other headers such as `Authorization`, redirects, and cookies may be managed by dedicated APIs or restricted **depending on `HttpClient` configuration** (such as when an `Authenticator` is set). Do not conclude every JDK and every request allows editing these fields merely because the names are valid.

The implementation property `jdk.httpclient.allowRestrictedHeaders` can allow **certain** otherwise restricted headers, but JDK documentation explicitly states this property is for **testing** and is **not recommended for production** because it can lead to protocol errors or undefined behavior. This lesson does not use it to bypass restrictions.

For headers carrying authentication material (`Authorization`, cookies, tokens), avoid logging raw values and avoid putting sensitive data into error messages. Configuring authentication at the proper layer is generally better than manually injecting all related fields.

## 7. Complete Java 11 Program Verifying All Mechanisms

Create file **`HttpRequestHeadersDemo.java`**. The code only **constructs a request and inspects headers** without sending requests to `example.com`, so it needs no network or external libraries.

```java
import java.net.URI;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.util.List;

public class HttpRequestHeadersDemo {
    private static void expectInvalid(String name, Runnable operation) {
        try {
            operation.run();
            throw new AssertionError(name + " unexpectedly accepted");
        } catch (IllegalArgumentException expected) {
            System.out.println(name + " = rejected");
        }
    }

    public static void main(String[] args) {
        URI uri = URI.create("https://example.com/api/items");

        HttpRequest request = HttpRequest.newBuilder(uri)
                .header("X-Trace", "first")
                .header("x-trace", "second")
                .headers("Accept", "application/json",
                         "Accept", "text/plain",
                         "X-Mode", "demo")
                .setHeader("X-TRACE", "replaced")
                .header("X-Trace", "last")
                .GET()
                .build();

        HttpHeaders h = request.headers();
        System.out.println("trace = " + h.allValues("x-TrAcE"));
        System.out.println("accept = " + h.allValues("ACCEPT"));
        System.out.println("first accept = " + h.firstValue("accept").orElse("<none>"));
        System.out.println("x-mode = " + h.firstValue("X-MODE").orElse("<none>"));
        System.out.println("missing = " + h.allValues("X-Missing"));
        System.out.println("case insensitive map = "
                + h.map().get("X-trace").equals(List.of("replaced", "last")));

        try {
            h.allValues("Accept").add("application/xml");
            throw new AssertionError("header list mutated");
        } catch (UnsupportedOperationException expected) {
            System.out.println("values immutable = true");
        }

        expectInvalid("space in name",
                () -> HttpRequest.newBuilder(uri).header("Bad Name", "ok"));
        expectInvalid("colon in name",
                () -> HttpRequest.newBuilder(uri).header("Bad:Name", "ok"));
        expectInvalid("newline in value",
                () -> HttpRequest.newBuilder(uri).header("X-Note", "a\r\nInjected: yes"));
        expectInvalid("odd header arguments",
                () -> HttpRequest.newBuilder(uri).headers("X-A", "1", "X-B"));
        expectInvalid("restricted Content-Length",
                () -> HttpRequest.newBuilder(uri).header("Content-Length", "5"));
        System.out.println("ALL CHECKS PASSED");
    }
}
```

Compile and run on JDK 11 or later. `--release 11` ensures the code is checked against Java 11 APIs/language level even on a newer JDK:

```bash
javac --release 11 HttpRequestHeadersDemo.java
java HttpRequestHeadersDemo
```

**Verified output on a standard JDK with default configuration:**

```text
trace = [replaced, last]
accept = [application/json, text/plain]
first accept = application/json
x-mode = demo
missing = []
case insensitive map = true
values immutable = true
space in name = rejected
colon in name = rejected
newline in value = rejected
odd header arguments = rejected
restricted Content-Length = rejected
ALL CHECKS PASSED
```

**Analysis of each test group:**

1. `X-Trace` is added twice via `header`, case-insensitively; `setHeader("X-TRACE", "replaced")` replaces both. Finally `header("X-Trace", "last")` appends, resulting in `[replaced, last]`.
2. `headers(...)` adds two `Accept` values in order `application/json` then `text/plain`; `firstValue` retrieves the first value.
3. Lookups with `ACCEPT`, `accept`, `X-MODE`, and `x-TrAcE` all work **case-insensitively**.
4. Missing header `X-Missing` yields an empty list `[]`, not `null`.
5. `HttpHeaders.map()` provides case-insensitive key lookup, but is an **immutable view**. Attempting to add to the returned list throws `UnsupportedOperationException`.
6. Names with spaces, colons, values with CRLF, and odd-length argument lists are rejected with `IllegalArgumentException`.
7. Under default JDK HTTP Client configuration, `Content-Length` is restricted and therefore rejected as well. If an environment explicitly enables the testing property for restricted headers, this case may differ; **do not use that configuration** when learning production request code.

**Note:** `expectInvalid` is written to throw `AssertionError` if an operation expected to be rejected is accepted instead. A test failure under a non-default restricted-header setup reflects the runtime environment; the other four syntax checks rely on API name/value/argument rules.

## 8. Reading Multiple Values via HttpHeaders

After `build`, retrieve:

```java
HttpHeaders h = request.headers();
```

`HttpHeaders` is an **immutable object** providing a read-only view. It is also used for `HttpResponse` headers. Methods to remember:

| Method | Returns | When to Use |
| --- | --- | --- |
| `allValues(String name)` | Immutable `List<String>`; may be empty | Need all values for the same name |
| `firstValue(String name)` | `Optional<String>` | Only need the first value (if present) |
| `firstValueAsLong(String name)` | `OptionalLong` | Want to parse the first value as a long integer when the field has numeric semantics |
| `map()` | Immutable `Map<String, List<String>>` | Inspect all name–value-list entries |

Example:

```java
List<String> accept = h.allValues("accept");
String first = h.firstValue("ACCEPT").orElse("not-specified");

System.out.println(accept); // [application/json, text/plain]
System.out.println(first);  // application/json
```

This snippet belongs within the scope of the program containing variable `h` from Section 7 and importing `java.util.List`. With `firstValueAsLong(...)`, a present value that is not a valid long integer may throw `NumberFormatException`; it should not be applied to arbitrary headers.

**Do not attempt to mutate the results of `allValues` or `map`.** They are immutable views. To change headers, modify the Builder before building a new request.

### Commas Remain Part of a Single String Value

Example:

```java
HttpRequest onlyOne = HttpRequest.newBuilder(
        URI.create("https://example.com"))
        .header("Accept", "application/json, text/plain")
        .build();

System.out.println(onlyOne.headers().allValues("Accept"));
// [application/json, text/plain] yet the List has only ONE element
System.out.println(onlyOne.headers().allValues("Accept").size()); // 1
```

**Do not rely on `List.toString()` to judge element count**, as its printed representation can mislead. When checking how many values the builder stored, use `size()`. `HttpHeaders` does not parse comma-delimited values automatically.

### Request Headers Are Not Necessarily Every Byte on the Wire

`HttpRequest.headers()` shows the headers represented by the request and accessible to the application. When **sending**, the HTTP Client may manage or add protocol-level fields such as body length or connection headers. Do not assert that `request.headers().map()` is an **exact snapshot of all headers transmitted on the network**, or rely on it to test HTTP/2 casing or wire formatting.

## 9. Techniques for Using Headers Properly in Applications

### 9.1. A Single Final Value for Single-Value Headers

When the application knows a header should have only one value, `setHeader` states that intent clearly:

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com"))
        .setHeader("Content-Type", "application/json; charset=utf-8")
        .build();
```

Setting `Content-Type` like this only makes sense when the body is actually UTF-8 JSON. On a bodyless `GET`, a `Content-Type` header is normally unnecessary; the snippet merely illustrates the Builder operation.

### 9.2. A Preference List for List-Based Headers

`Accept` supports multi-media-range syntax. You can use:

```java
.header("Accept", "application/json")
.header("Accept", "text/plain")
```

Or, when explicitly preferring to represent it as **one value**, use:

```java
.setHeader("Accept", "application/json, text/plain")
```

Both can express a media-range list, though the resulting `HttpHeaders.allValues` structure differs. Choose one consistent convention for easier testing and maintenance.

### 9.3. Dynamic Headers: Whitelist Names, Validate Values

If an application receives header names or values from configuration or external input:

1. Allow only **known names** or names satisfying application constraints (usually stricter than the full token grammar).
2. Reject control characters, especially `CR`, `LF`, and `NUL`; never build raw headers via string concatenation.
3. Bound header size and count; servers/proxies usually enforce **practical limits** even though HTTP sets no single global cap.
4. Check each header's specification to decide whether multiple values are permitted.
5. Never put passwords, tokens, cookies, or secrets into logs or exception messages.

Even when the `Builder` validates syntax, **business semantics** must still be validated: e.g., numbers must be valid, media types must match, and tokens must fit the application's expected format. The request-building API **does not replace user input validation**.

## 10. Common Errors and Fixes

| Symptom / Mistake | Cause | Fix |
| --- | --- | --- |
| Header unexpectedly has multiple values | Called `header` multiple times for the same name | Use `setHeader` when only one final value is needed |
| Previous values disappeared | Used `setHeader` instead of `header` | Choose `header` if the field allows multiple values |
| `IllegalArgumentException` with `headers(...)` | Passed an odd number of `String`s | Pass pairs of name and value |
| `IllegalArgumentException` on name | Contains space, `:`, illegal characters, or restricted name | Use a valid token name and check the restricted list |
| `IllegalArgumentException` on value | Contains CR/LF, control characters, or restricted content | Validate and reject bad input; never build raw headers manually |
| `allValues("accept")` returns a single-element list containing a comma | Java does not auto-split comma-separated lists | Parse per the header's own syntax if needed |
| Lookup with different casing seemed to fail | Used a separate case-sensitive `Map` | Use `HttpHeaders` / its map view; lookups are case-insensitive |
| Cannot `add`/`put` into header map | `HttpHeaders` is immutable | Edit the Builder before `build` |
| `Content-Length` rejected | HTTP client determines body length itself | Let `BodyPublisher` and HTTP client manage it; do not enable overrides in production |
| Duplicate `Content-Type` or single-value header | Appended multiple values to a single-structure field | Use `setHeader` and ensure body/semantics match |
| Expecting exact header line count over HTTP/2 | Confused `HttpHeaders` with wire encoding | Test semantics rather than wire casing/line layout |
| Merging `Set-Cookie` with commas | Misunderstood the exception for this response field | Keep each response `Set-Cookie` value separate; do not merge arbitrarily |

## 11. Self-Check

**Exercise 1.** What does `allValues("X-Id")` return for the snippet below?

```java
HttpRequest req = HttpRequest.newBuilder(
        URI.create("https://example.com"))
        .header("X-Id", "1")
        .header("x-id", "2")
        .setHeader("X-ID", "3")
        .header("X-Id", "4")
        .build();
```

**Answer:** `[3, 4]`. `setHeader` replaced `1` and `2`, and the final `header` appended `4`.

**Exercise 2.** Is `headers("Accept", "application/json", "X-Mode")` valid?

**Answer:** No. There are **three** `String`s, not complete pairs; throws `IllegalArgumentException`.

**Exercise 3.** Is the name `Bad Name` valid? Is `X-Correlation-Id` valid?

**Answer:** `Bad Name` is not, because it contains a space. `X-Correlation-Id` is a syntactically valid token name; business conventions should still be checked.

**Exercise 4.** Why is `.header("X-Note", "ok\r\nOther: 1")` rejected?

**Answer:** A value containing CRLF can break field boundaries and cause header injection. CR/LF/NUL must never be placed in values.

**Exercise 5.** How many elements does `.header("Accept", "application/json, text/plain")` create in `allValues("Accept")`?

**Answer:** **One** `String` element containing the comma. `HttpHeaders` does not split strings automatically.

**Exercise 6.** Should you add `Content-Length` using `header(...)` to control request body length?

**Answer:** Normally no. The JDK HTTP Client restricts it by default because length is determined from `BodyPublisher` and the protocol; do not use testing configurations to bypass restrictions in production environments.

## 12. Key Takeaways

For HTTP Requests in Java 11+:

- `header(name, value)` **appends** one value.
- `headers(name1, value1, ...)` **appends multiple** name-value pairs; the argument count must be **even**.
- `setHeader(name, value)` **replaces all old values** of the corresponding name.
- Header **names** are case-insensitive and must be valid tokens; avoid names with spaces or `:`.
- **Values** must be valid both in characters and in **per-header semantics**; never include CR/LF/NUL.
- `HttpHeaders.allValues` returns an **immutable** list preserving value order for the same name and **does not split comma-separated strings**.
- Do not arbitrarily duplicate single-value fields; in particular, never merge response `Set-Cookie` headers as CSV.
- Let the HTTP client manage restricted headers, notably `Content-Length`; do not depend on exact wire representation.

### Official References

- [Java 11 — HttpRequest.Builder: header, headers, setHeader](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html)
- [Java 11 — HttpHeaders: allValues, firstValue, map](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpHeaders.html)
- [Java 11 — HttpRequest.headers()](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html)
- [Java 25 — HttpRequest.Builder (API continues to be supported)](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html)
- [Java 25 — HttpHeaders (current API)](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpHeaders.html)
- [RFC 9110 — HTTP Semantics, §5.1–5.5: names, multiple values, and field syntax](https://www.rfc-editor.org/rfc/rfc9110.html#section-5)
- [Java 11 Networking — jdk.httpclient.allowRestrictedHeaders and restrictions](https://docs.oracle.com/en/java/javase/11/core/java-networking.html)