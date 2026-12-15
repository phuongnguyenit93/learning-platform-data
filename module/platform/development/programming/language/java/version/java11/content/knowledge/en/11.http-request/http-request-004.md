# `header()`, `headers()`, and `setHeader()` in `HttpRequest.Builder` (Java 11+)

## 1. Lesson Objective

In the `java.net.http` module standardized since **Java 11**, `HttpRequest.Builder` prepares the URI, HTTP method, request body, and **request headers** before creating an `HttpRequest`. Three easily confused methods are:

- **`header(String name, String value)`:** **appends** a name-value pair; if the name already exists, **adds another value** to the list.
- **`headers(String... headers)`:** **adds multiple name-value pairs** in a single call, in the order `name, value, name, value, ...`. For repeated names, it also **adds multiple values** rather than replacing them.
- **`setHeader(String name, String value)`:** **replaces** all previously configured values of the **same header name** with the exact new value.

All three are current APIs on modern JDKs, not deprecated or legacy methods. They **configure the builder**; no network request is sent until the built `HttpRequest` is passed to `HttpClient.send(...)` or `sendAsync(...)`.

Key point: choosing to **add** or **overwrite** must be based on the HTTP contract of each header. Not every header is appropriate to have multiple values.

## 2. Why Can a Header Have Multiple Values?

An HTTP header consists of a name and a value, for example:

```http
Accept: application/json
X-Trace: first
X-Trace: second
```

Header names are **case-insensitive** (`X-Trace` and `x-trace` are the same name). Some names can appear multiple times or carry a list of values according to HTTP syntax rules. The fact that Java allows multiple values **does not guarantee** the server treats all duplicate fields identically; rely on the specification of the header and target API.

Example:

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"))
        .header("X-Trace", "first")
        .header("X-Trace", "second")
        .build();
```

When inspecting `request.headers().allValues("X-Trace")`, we get two values `[first, second]` in the order they were added.

**Illustrative code note:** the snippet above requires importing `java.net.URI` and `java.net.http.HttpRequest`, placed inside a valid class/method. The complete program in Section 5 includes full imports, compile commands, and exact output.

## 3. Direct Comparison of the Three Methods

| Method | Parameter Style | Behavior When Name Exists | Purpose |
| --- | --- | --- | --- |
| `header("X-Trace", "first")` | One `name` and one `value` | **Appends** the new value | Adds a single header pair to the builder |
| `headers("Accept", "application/json", "X-Trace", "first")` | A sequence of `name, value` pairs | **Appends** each pair; names may repeat | Configures multiple headers concisely in one call |
| `setHeader("X-Trace", "final")` | One `name` and one `value` | **Clears old values on the builder, replacing with one new value** | Updates or ensures only a single value remains |

All methods return **the builder being modified**, so calls can be chained:

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"))
        .header("Accept", "application/json")
        .headers("X-Trace", "first", "X-Mode", "demo")
        .setHeader("X-Trace", "final")
        .GET()
        .build();
```

Result in the final request:

- `Accept`: `[application/json]`.
- `X-Mode`: `[demo]`.
- `X-Trace`: `[final]`, because `setHeader` replaced the previous value.
- Method: `GET`.

### 3.1. `header(name, value)` Appends, Does Not Overwrite

```java
HttpRequest.Builder builder = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"));

builder.header("X-Trace", "first");
builder.header("X-Trace", "second");
HttpRequest request = builder.build();

// request.headers().allValues("X-Trace") = ["first", "second"]
```

If you need to **append** another value after calling `setHeader`, you can still call `header` again. `header` does not behave as "set only if absent"; it is always an operation that appends a value to the builder's header configuration.

### 3.2. `headers(String... headers)` Takes Alternating Pairs

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"))
        .headers("Accept", "application/json",
                 "X-Trace", "first",
                 "X-Trace", "second")
        .build();
```

Here `headers` receives **6 strings = 3 pairs**. Two pairs with the same name `X-Trace` produce **two values**, just like two calls to `header`.

**Wrong argument count:**

```java
// Runtime error: 3 strings do not form complete name/value pairs.
// HttpRequest.newBuilder(uri).headers("Accept", "application/json", "X-Trace");
```

`headers(...)` requires an **even number of strings**; an odd count throws `IllegalArgumentException`. Do not assume this is a way to pass a list of names without values.

### 3.3. `setHeader(name, value)` Replaces the Entire Previous List

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"))
        .header("X-Trace", "first")
        .header("x-trace", "second")
        .setHeader("X-TRACE", "final")
        .build();

// request.headers().allValues("x-trace") = ["final"]
```

Even with three different casings, the header name is recognized as **the same field**. `setHeader` replaces **all previous values** of the corresponding name, not just the first value.

**Call order matters:**

```java
HttpRequest req = HttpRequest.newBuilder(
        URI.create("https://example.com/"))
        .setHeader("X-Trace", "final")
        .header("X-Trace", "extra")
        .build();

// req.headers().allValues("X-Trace") = ["final", "extra"]
```

Reversing the two calls to `header(...).setHeader(...)` would leave only `["final"]` at the end.

## 4. Inspecting Headers on the Built `HttpRequest`

When `builder.build()` is called, a new `HttpRequest` is created. To inspect configured headers, call `request.headers()` — the result is an **`HttpHeaders`** object:

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"))
        .header("Accept", "application/json")
        .headers("X-Trace", "first", "X-Trace", "second")
        .build();

java.util.List<String> traces =
        request.headers().allValues("x-TRACE");

java.util.Optional<String> accept =
        request.headers().firstValue("ACCEPT");

java.util.Map<String, java.util.List<String>> all =
        request.headers().map();
```

Meaning:

- **`allValues(name)`:** returns the list of values for the header, matching the name **case-insensitively**; if the header is absent, returns an empty list.
- **`firstValue(name)`:** returns an `Optional<String>` of the first value (if any). Do not read only the first value when the contract requires processing **all** values.
- **`map()`:** reads all headers as a map from name to list of values. The `HttpHeaders` object is immutable; do not mutate the list/map expecting to modify the request.

Distinguish the method names: **`builder.headers("K","V")`** is a *write method for multiple pairs* on the builder, whereas **`request.headers()`** is a *read method* on the built request. The two methods have similar names but live on different object types and serve different functions.

A builder does not provide a no-arg `headers()` method to take a direct snapshot. To inspect the configured headers, create an `HttpRequest` with `build()` and read `HttpHeaders`.

## 5. Complete Java 11 Example: Adding, Replacing, and Checking Errors

This example runs **entirely in memory** and sends no Internet requests. It compares the outcomes of `header`, `headers`, and `setHeader`, and tests case-insensitive header names and invalid inputs.

Create file **`HeaderBuilderDemo.java`**:

```java
import java.net.URI;
import java.net.http.HttpRequest;

public class HeaderBuilderDemo {
    public static void main(String[] args) {
        URI uri = URI.create("https://example.com/api/items");

        HttpRequest.Builder builder = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .header("X-Trace", "first")
                .headers("X-Trace", "second", "X-Mode", "demo");

        HttpRequest before = builder.GET().build();
        System.out.println("method: " + before.method());
        System.out.println("before traces: " +
                before.headers().allValues("x-trace"));
        System.out.println("before mode: " +
                before.headers().firstValue("X-MODE").orElse("missing"));
        System.out.println("before accept: " +
                before.headers().firstValue("accept").orElse("missing"));
        System.out.println("missing header: " +
                before.headers().allValues("X-Missing").size());

        builder.setHeader("x-TRACE", "final");
        builder.setHeader("Accept", "text/plain");
        HttpRequest after = builder.build();
        System.out.println("after traces: " +
                after.headers().allValues("X-TRACE"));
        System.out.println("after accept: " +
                after.headers().firstValue("ACCEPT").orElse("missing"));
        System.out.println("before unchanged: " +
                before.headers().allValues("X-Trace"));

        HttpRequest appended = builder.header("X-Trace", "extra").build();
        System.out.println("appended traces: " +
                appended.headers().allValues("x-trace"));

        try {
            HttpRequest.newBuilder(uri).headers("X-One", "ok", "X-Odd");
            System.out.println("odd count: unexpected");
        } catch (IllegalArgumentException expected) {
            System.out.println("odd count: IllegalArgumentException");
        }

        try {
            HttpRequest.newBuilder(uri).header("Bad Name", "ok");
            System.out.println("bad name: unexpected");
        } catch (IllegalArgumentException expected) {
            System.out.println("bad name: IllegalArgumentException");
        }

        try {
            HttpRequest.newBuilder(uri).header("X-Test", "ok\r\nInjected: yes");
            System.out.println("CRLF value: unexpected");
        } catch (IllegalArgumentException expected) {
            System.out.println("CRLF value: IllegalArgumentException");
        }
    }
}
```

Use JDK 11 or later. When compiling with a newer JDK, `--release 11` verifies that the code only uses language features and APIs available in Java 11:

```bash
javac --release 11 -encoding UTF-8 HeaderBuilderDemo.java
java HeaderBuilderDemo
```

**Exact verified output:**

```text
method: GET
before traces: [first, second]
before mode: demo
before accept: application/json
missing header: 0
after traces: [final]
after accept: text/plain
before unchanged: [first, second]
appended traces: [final, extra]
odd count: IllegalArgumentException
bad name: IllegalArgumentException
CRLF value: IllegalArgumentException
```

### Output Analysis

1. Initially `header("X-Trace","first")` adds one value; `headers("X-Trace","second",...)` adds a second value. Calling `allValues("x-trace")` returns `[first, second]`.
2. `firstValue("X-MODE")` reads `demo`, regardless of casing. `firstValue("accept")` gets `application/json`. A nonexistent header has `allValues(...).size() == 0`.
3. `setHeader("x-TRACE","final")` clears the two previous trace values **on the builder**, and `setHeader("Accept","text/plain")` replaces the Accept header. Request `after` holds the new values.
4. `before` **still** has `[first, second]` because `HttpRequest` after `build()` is immutable. Modifying the builder does not mutate already-created requests.
5. After `setHeader`, calling `header("X-Trace","extra")` **appends** to the list; the new request has `[final, extra]`.
6. `headers(...)` with three strings is an odd count; `"Bad Name"` with a space is invalid; a value containing `CRLF` (`\r\n`) risks header splitting. In all three cases, the builder throws `IllegalArgumentException`.

This verifies **builder** behavior, not a network response test. When a request is actually sent, client/server/proxies are also subject to specific HTTP rules and may manage or represent certain headers differently.

## 6. `build()` Finalizes the Request, Without Locking the Builder

The builder is **mutable**, and configuration methods return the builder itself:

```java
HttpRequest.Builder builder = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"));
builder.header("Accept", "application/json");

HttpRequest first = builder.build();

builder.setHeader("Accept", "text/plain");
HttpRequest second = builder.build();
```

Result:

- `first.headers().firstValue("Accept")` contains `application/json`.
- `second.headers().firstValue("Accept")` contains `text/plain`.
- Both are distinct `HttpRequest` instances and are not retroactively mutated when the builder is modified further.

According to the API documentation, `build()` returns **a new request on every call**. Do not assume `build()` clears old headers, resets the builder, sends data, or turns the builder immutable.

If you need to create variants without mutating the original builder, use `copy()`:

```java
HttpRequest.Builder base = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"))
        .header("Accept", "application/json");

HttpRequest requestA = base.copy()
        .setHeader("X-Mode", "A")
        .build();

HttpRequest requestB = base.copy()
        .setHeader("X-Mode", "B")
        .build();
```

This is the standard pattern for building similar requests. `copy()` clones the state at the time of the call; modifying the copy does not mutate the source builder.

**Concurrency note:** `HttpRequest.Builder` is **not thread-safe** (its setters are unsynchronized). Do not let multiple threads concurrently write to a single builder without synchronization; the simpler approach is to create a separate builder per request or copy before modifying.

## 7. Practical Usage with JSON, Accept, and Content-Type

HTTP headers serve different roles; choose `header` or `setHeader` based on the **intended number of values**, not just syntax length.

### 7.1. GET Requesting a JSON Response

```java
HttpRequest get = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"))
        .setHeader("Accept", "application/json")
        .GET()
        .build();
```

`Accept` expresses the response type the client wants to receive. If you only want **one definite value**, `setHeader` expresses that intent clearly even if the builder is configured from multiple places.

### 7.2. POST Sending UTF-8 JSON

```java
String json = "{\"id\":7}";

HttpRequest post = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"))
        .setHeader("Accept", "application/json")
        .setHeader("Content-Type", "application/json; charset=utf-8")
        .POST(HttpRequest.BodyPublishers.ofString(
                json, java.nio.charset.StandardCharsets.UTF_8))
        .build();
```

- `Content-Type` describes the **outgoing request body**; `Accept` describes the desired response type.
- `BodyPublishers.ofString(..., UTF_8)` creates a publisher emitting UTF-8 bytes. **Do not assume** the publisher sets `Content-Type: application/json`; the builder sets the header explicitly.
- `setHeader` reduces the risk of leaving two conflicting values for the same header when configuration is assembled across multiple steps.
- Body creation and header must match the actual contract: writing `Content-Type: application/json` does not automatically turn an arbitrary string into valid JSON.

If a header requires multiple values according to its specification, you may call `header` multiple times or use `headers`. However, **do not arbitrarily split a structured HTTP value across multiple headers** if the API server does not expect it.

### 7.3. When Should You Use `headers(...)`?

When you already have a group of **fixed pairs** to add together:

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"))
        .headers("Accept", "application/json",
                 "X-Request-Id", "req-123",
                 "X-Mode", "demo")
        .GET()
        .build();
```

`headers` is a convenience method for *adding multiple pairs*; it does not split a string like `"Accept: application/json"` into two components. Each name and each value must be a separate `String` argument.

## 8. Name/Value Validation and Restricted Headers

### 8.1. Names and Values Must Be Valid

HTTP header names use token syntax; they cannot contain spaces, newlines, or illegal characters in the name. Header values must comply with the safety rules of the HTTP client and HTTP specification.

```java
// Error: invalid name because it contains a space.
// builder.header("Bad Name", "ok");

// Error: value contains CRLF, posing a header injection risk.
// builder.header("X-Test", "ok\r\nInjected: yes");
```

Per the Javadoc, `header`, `headers`, and `setHeader` may throw **`IllegalArgumentException`** when the name/value is invalid or restricted by the implementation. The Section 5 example directly verifies both invalid cases.

**Do not rely on the builder rejecting CRLF in place of input validation**: user-supplied values must still be validated against business requirements; do not write headers containing control content, secrets, or unvalidated data.

### 8.2. Headers Managed by HttpClient

**Not every header can be set by the application.** Some names/values are restricted by the implementation because the client must determine them itself. For instance, `Content-Length` is typically determined by the `BodyPublisher` and HTTP client; attempting to set it manually may throw `IllegalArgumentException`.

Some behaviors regarding authentication, cookies, redirects, or connections are handled by other `HttpClient` APIs and settings. Do not hardcode client-managed values or assume the list of restricted headers is identical across every JDK version/implementation.

Distinction: the builder methods store **request headers configured by the programmer**. When actually sending, the HTTP client may also add or adjust protocol-level headers; therefore `request.headers()` is not a promise about every exact header byte on the wire.

### 8.3. `null` Values and Argument Counts

`headers(name1, value1, ...)` requires an even number of strings; `header` and `setHeader` always require one name and one value. Avoid passing `null` references: null does not represent deleting a header. In Java 11, if you need to remove a previously added header without a remove API on the builder, the clean way is to **create a new builder without adding that header**, or determine the configuration before calling the builder.

Do not use `setHeader("Name", null)` as a way to clear a value; that is not part of the API contract.

## 9. Header Names Are Case-Insensitive — What About Values?

Per HTTP, header **names** are case-insensitive:

```java
HttpRequest req = HttpRequest.newBuilder(
        URI.create("https://example.com/"))
        .header("X-Trace", "first")
        .setHeader("x-TRACE", "final")
        .build();

String val = req.headers().firstValue("X-TRACE").orElse("missing");
// val = "final"
```

However, header **values** have no universal rule that Java compares them case-insensitively. A value may be a token, structured string, URI, date/time, or protocol-specific data; comparison rules depend on **each specific header**.

Therefore, do not automatically lowercase all header values or assume `"Bearer TOKEN"` and `"bearer token"` are equivalent. In particular, authentication credentials can be case-sensitive and must be preserved accurately per contract.

### Do Multi-Element Values Equal Multiple Header Lines?

Not necessarily. Each header has its own structural rules, and middleware may treat multiple fields with the same name differently from a single comma-separated string. Only repeat a header when the specification/contract allows it. For headers requiring **a single value**, use `setHeader` to express the configuration intent and prevent accumulating old values.

The illustrative name `X-Trace` in this lesson is only used to avoid colliding with special client-managed headers, not as a recommendation to prefix all custom headers with `X-`. Real header names should follow the standards and API conventions of your system.

## 10. Common Errors and How to Handle Them

| Symptom | Cause | How to Handle |
| --- | --- | --- |
| A header unexpectedly has multiple values | Called `header`/`headers` multiple times with the same name | Use `setHeader` for a single value |
| Only one value remains when multiple were expected | Called `setHeader` after add calls | Use `header`/`headers` with multiple pairs, per contract |
| `headers(...)` throws `IllegalArgumentException` | Odd number of strings | Group properly as `name, value` pairs |
| Builder rejects header | Invalid name/value syntax or restricted header | Check RFC, header name, and client API; do not try to set `Content-Length` manually |
| Lowercase header not found due to literal string comparison | Code handling header names does not follow HTTP rules | Use `HttpHeaders.firstValue`/`allValues` (case-insensitive lookup) |
| Reading `firstValue` misses other values | Read only the first value | Use `allValues` if the header permits and requires handling multiple values |
| Modified builder, but built request did not change | `HttpRequest` is immutable | Build a new request after editing the builder |
| Builder retains old headers even after `build()` | `build` does not reset the builder | Create a new builder or `copy()` if a different configuration is needed |
| Called `header`, but server received nothing | Builder does not send network requests | Call `HttpClient.send/sendAsync` after `build` |
| API receives body in wrong format | `Content-Type` mismatch or improperly serialized body | Specify media type and charset; produce a valid body |
| Multiple threads mix up header values | Shared unsynchronized mutable builder | Create a separate builder per request or synchronize |
| Logs leak tokens, cookies, sensitive info | Logged entire request headers | Mask/redact sensitive data, limit logging |
| Value containing CRLF rejected | Unsafe header injection | Never concatenate strings containing control characters directly into headers |

**Specific security warning on access credentials:** If you must set `Authorization` or an API key, load secrets from a secure configuration source, do not hardcode them in sample code, do not print them in full in logs, and use HTTPS. Even though a request is only built in memory, sensitive data can still leak if the application logs an object containing headers.

## 11. Applying to Code Design

### 11.1. Default Configuration and Per-Request Override

In a request-building helper, you can set a default value and override it as needed:

```java
static HttpRequest makeRequest(URI uri, String accept) {
    return HttpRequest.newBuilder(uri)
            .setHeader("Accept", "application/json")
            .setHeader("Accept", accept)
            .GET()
            .build();
}
```

This is an **illustrative method** to be placed in a class importing `java.net.URI` and `java.net.http.HttpRequest`. Only the `accept` value remains at the end; if `header("Accept", accept)` were used in the second step, the builder would have **two** potentially conflicting values.

In practice, if there is only one final value, you can compute that value first and call `setHeader` once. Structuring the configuration pipeline this way reduces redundant operations.

### 11.2. Separating Configuration and Sending

Common workflow:

```java
// Illustrative, not a standalone program:
HttpRequest request = HttpRequest.newBuilder(uri)
        .setHeader("Accept", "application/json")
        .GET()
        .build();

HttpClient client = HttpClient.newHttpClient();
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
```

The code above requires importing `java.net.http.HttpClient` and `HttpResponse`, and handling `IOException` and `InterruptedException`; it also requires a real network endpoint. Do not guess status codes or `response.body()` content before sending the request.

Advantage of separating request creation and sending: you can unit test header configuration via `request.headers().allValues(...)` **without making network calls**, as shown in the complete example in Section 5. In applications making many requests, reuse `HttpClient` appropriately, while keeping configuration builders independent per request.

### 11.3. Quick Selection Guide

- **Want to add one pair:** `header(name, value)`.
- **Want to add multiple pairs in one call:** `headers(name1, value1, name2, value2, ...)`.
- **Want only one final value for the same name:** `setHeader(name, value)`.
- **Want to read all values:** `request.headers().allValues(name)`.
- **Want to read an optional single value:** `request.headers().firstValue(name)`.
- **Want to change a built request:** edit the builder and `build()` a new request; the old request cannot be mutated.

## 12. Self-Check Exercises

**Question 1.** What is the final result of the snippet below?

```java
builder.header("X-Mode", "A")
       .header("X-Mode", "B")
       .setHeader("X-Mode", "C");
```

**Answer:** `X-Mode` has only `["C"]`, because `setHeader` replaces all old values. `builder` is a valid `HttpRequest.Builder` declared in context.

**Question 2.** What happens if `builder.header("X-Mode","D")` is called afterward?  
**Answer:** The request built afterward has `["C", "D"]`.

**Question 3.** Is the call `headers("Accept","application/json","X-Mode")` valid?  
**Answer:** No, odd number of arguments; throws `IllegalArgumentException` at runtime.

**Question 4.** Does `request.headers().allValues("x-trace")` find a header added as `"X-Trace"`?  
**Answer:** Yes, HTTP header names are case-insensitive.

**Question 5.** Can you make an already-built request change its header value by calling `setHeader` on the old builder?  
**Answer:** No; the old request is immutable. Only requests built **after** editing the builder receive the new configuration.

**Question 6.** For a JSON POST, should you set `Accept` or `Content-Type`?  
**Answer:** The two headers serve different purposes: `Accept` describes the desired response, while `Content-Type` describes the outgoing body. Both can be set if consistent with the API contract.

**Question 7.** Why shouldn't you set `Content-Length` manually via `header`?  
**Answer:** It is typically managed by the publisher/client and may be restricted by the implementation; setting it manually can cause errors or mismatch the body.

## 13. Summary

- **`header(name,value)`**: adds **one** pair; repeated names accumulate additional values.
- **`headers(name1,value1,...)`**: adds **multiple** pairs; requires an even number of `String`s and does not automatically overwrite duplicate names.
- **`setHeader(name,value)`**: replaces **all old values of the same name** with a single new value.
- Header names are **case-insensitive**; inspect `HttpHeaders.allValues/firstValue` after `build()`.
- The builder is **mutable and not thread-safe**; a built request is **immutable**, and `build()` **does not send** HTTP requests.
- Not every header should have multiple values; always follow the HTTP/API contract, avoid restricted headers, CRLF inputs, and secret leaks.

**Official Documentation (Java 11 APIs Still Current):** [Oracle JDK 11 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html), [Oracle JDK 11 — HttpHeaders](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpHeaders.html), [Oracle Java 26 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html), [JEP 321 — HTTP Client (Standard)](https://openjdk.org/jeps/321).