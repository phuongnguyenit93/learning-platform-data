# If-None-Match for Revalidating a Stored Representation

A client fetches a list of books via HTTP `GET`, receives JSON, and stores it in cache. A few minutes later, the user reopens the page. If the data on the server has not changed, **why re-download the entire JSON?** HTTP provides a conditional query: the client sends **`If-None-Match`** with the entity tag (ETag) received previously. If the current representation still matches that tag, the request recipient can return **`304 Not Modified`** **without resending the representation content**.

What needs to be understood is not simply remembering "ETag leads to `304`." We must know that the ETag belongs to the **selected representation**, `If-None-Match` uses **weak comparison**, when `304` is allowed to appear, when new data must be sent, and how the cache must handle metadata. Without understanding these parts, an application can easily delete its stored body by mistake, serve the wrong language variant, or wait for a JSON body that does not exist in a `304` response.

**Lesson goals:** Read an end-to-end request–response round trip with `If-None-Match`; understand ETag syntax, comparison rules, and `200`/`304`/`412` statuses; select the right cached copy using `Vary`; practice with `curl` and Java HttpClient while separating cache errors from transport errors.

## 1. The problem: reloading a stored representation

Suppose the resource `https://api.example.test/books/7` has the following JSON representation:

```json
{"id":7,"name":"Book"}
```

This representation is **22 ASCII bytes** long. On the initial `GET`, the server may respond:

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Cache-Control: max-age=60
ETag: "book-7-v3"
Content-Length: 22

{"id":7,"name":"Book"}
```

If HTTP caching rules allow, the cache stores **both the content and metadata** of the response. The ETag is a **validator** that helps determine whether the current **selected representation** still corresponds to that stored copy.

| Component | Role in initial fetch |
| --- | --- |
| `GET /books/7` and `Host` | Identifies the target resource of the request |
| `200 OK` | Returns normal `GET` result |
| `Content-Type: application/json` | Describes the representation format transferred |
| `ETag: "book-7-v3"` | Validator provided by the server |
| `Cache-Control: max-age=60` | Directive for the cache to determine freshness per rules |
| `Content-Length: 22` | Byte length of the body transferred in this HTTP/1.1 example |
| JSON body | **Representation data** stored for reuse |

An ETag is **not** the JSON itself, a cache expiration time, a login token, or a globally unique Internet ID. Clients should preserve the exact validator value issued by the server, including double quotes and the `W/` prefix if present.

### 1.1. When is it necessary to ask the server again?

If a response is still **fresh**, the cache can reuse the stored copy **without sending a request to the origin**. `If-None-Match` is typically used when a cache must or wants to **revalidate** a response—for example, when it has become stale or a cache directive requires validation before use.

Two ways of avoiding unnecessary data transfer are not identical:

| Situation | Sends network request? | Re-downloads representation body? |
| --- | --- | --- |
| Stored copy is still fresh and reusable | Usually **no** | **No** |
| Copy needs revalidation, validator matches | **Yes**: conditional request | **No**: typically receives `304` |
| Copy needs revalidation, validator does not match | **Yes** | May receive a new representation in `200` |

Thus, **not every cache hit produces a `304`**. `304` is the response to a conditional validation exchange, not a generic label for every cache hit.

## 2. A full validation round trip with If-None-Match

Let us trace the same resource from the initial fetch to revalidation. The HTTP/1.1 code blocks below are formatted as readable lines; on the real wire, start-lines and field lines terminate with **CRLF**.

### 2.1. First time: client has no suitable stored copy

**Request:**

```http
GET /books/7 HTTP/1.1
Host: api.example.test
Accept: application/json

```

**Response:**

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
ETag: "book-7-v3"
Cache-Control: max-age=60
Content-Length: 22

{"id":7,"name":"Book"}
```

The client or cache stores the ETag **bound to the exact response received**. In systems with multiple variants, representation-selection metadata must also be stored/matched, not just a single URL–ETag pair.

### 2.2. Later: sending the stored representation's validator

Suppose revalidation is needed at 09:05:

```http
GET /books/7 HTTP/1.1
Host: api.example.test
Accept: application/json
If-None-Match: "book-7-v3"

```

Reading the request part by part:

1. **`GET`** remains the method to retrieve a representation; adding a condition **does not turn the request into a new method**.
2. **`/books/7` and `Host`** still identify the target resource.
3. **`Accept`** affects choosing which representation format can be returned.
4. **`If-None-Match: "book-7-v3"`** requests processing under the condition: *no current selected representation matches the known tag*.
5. After the blank line ending the headers, this request has no body in the example.

### 2.3. Case A: representation unchanged — 304

Suppose the current selected representation still matches `"book-7-v3"`:

```http
HTTP/1.1 304 Not Modified
Date: Tue, 10 Nov 2026 09:05:00 GMT
ETag: "book-7-v3"
Cache-Control: max-age=60

```

**This is a complete response with no body.** The client must not wait for another 22 bytes of JSON after the blank line. Do not interpret `304` to mean the resource has become empty. The JSON content **already exists in the appropriate stored copy**; the `304` response provides information for the recipient to validate and update cache metadata per rules.

`304` can save large amounts of content bytes, yet still requires transmitting the request and response headers and incurring some network latency. If the cached copy was deleted and no suitable representation remains, **`304` alone does not provide enough data to display the resource**.

### 2.4. Case B: representation changed — new 200

If the book title changed, the server may select a new representation with a new ETag:

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:05:00 GMT
Content-Type: application/json
ETag: "book-7-v4"
Cache-Control: max-age=60
Content-Length: 25

{"id":7,"name":"Book v2"}
```

The new JSON consists of **25 ASCII bytes**. The client/cache uses the new representation per rules, instead of stitching bytes from the two bodies or keeping the old version just because the URL is the same.

**Note:** A failed match does not guarantee the final response is always `200`. The server still processes `GET` under normal semantics and may return a different status if the resource is gone, the request is rejected, or an error occurs. `200` is the common example when the resource remains readable and has a new representation.

```mermaid
sequenceDiagram
    participant C as Client/Cache
    participant S as Server
    C->>S: GET /books/7
    S-->>C: 200 + ETag "book-7-v3" + JSON
    Note over C: Store representation and validator if allowed
    C->>S: GET /books/7 + If-None-Match "book-7-v3"
    alt Validator matches under weak comparison
        S-->>C: 304 + metadata, no body
        Note over C: Reuse appropriate stored representation
    else Validator does not match
        S-->>C: 200 + ETag "book-7-v4" + new JSON
    end
```

## 3. If-None-Match syntax and comparison rules

`If-None-Match` is a **request field**. Its value can be a **list of one or more entity tags** or an asterisk `*`:

```http
If-None-Match: "book-7-v3"
```

```http
If-None-Match: "book-7-v2", "book-7-v3", W/"book-7-preview"
```

```http
If-None-Match: *
```

These are **three example choices across three separate requests**, not advice to send all three lines in one request.

### 3.1. With a list of ETags, a single matching tag suffices

When the value is a list, the recipient compares the **selected representation** against the entity tags in the list using **weak comparison**:

- If **at least one tag matches**, the "none match" condition **fails** (evaluates to false).
- If **no tag matches**, the condition **succeeds** and the request proceeds under the remaining rules.

For `GET` or `HEAD`, when the condition fails because a tag matched, the response is typically **`304 Not Modified`**. For other methods, failure of `If-None-Match` typically results in **`412 Precondition Failed`**.

You must not strip double quotes, insert spaces inside the opaque tag, or normalize value casing to perform the comparison.

### 3.2. Why is it called weak comparison?

ETags have two syntaxes:

```http
ETag: "v3"
```

```http
ETag: W/"v3"
```

`W/` marks a **weak entity tag**. `If-None-Match` uses **weak** comparison: it only requires the **opaque tag** part to be identical, regardless of whether one or both tags have the `W/` prefix.

| Selected representation ETag | ETag in `If-None-Match` | Weak comparison | With `GET`, if other conditions allow |
| --- | --- | --- | --- |
| `"v3"` | `"v3"` | Match | `304` |
| `W/"v3"` | `W/"v3"` | Match | `304` |
| `W/"v3"` | `"v3"` | Match | `304` |
| `"v3"` | `W/"v3"` | Match | `304` |
| `"v3"` | `"v4"` | No match | Normal `GET` processing |
| `"V3"` | `"v3"` | No match | Normal `GET` processing |

**Weak comparison is still case-sensitive in the opaque tag part.** `"V3"` and `"v3"` are not the same validator. The **case-insensitivity of HTTP field names** does not arbitrarily apply to field values.

### 3.3. Weak validation differs from strong validation in intended goal

A server may treat two JSON payloads differing only in whitespace as **semantically equivalent**, and issue the same weak ETag for them. This can suit cache revalidation, yet **does not prove all representation bytes are identical**.

Conversely, `If-Match` uses **strong comparison** because it is commonly used to protect updates against being based on the wrong version. A weak ETag `W/"v3"` **cannot match** when `If-Match` requires strong comparison. Do not strip `W/` to turn a weak tag into a strong tag.

**Conclusion:** `If-None-Match` is suited to asking "does a suitable representation need to be resent?", not for proving that two byte ranges from two points in time are completely identical. When resuming a byte-range download, evaluate `If-Range` with a strong validator.

## 4. What does the asterisk If-None-Match: * mean?

`If-None-Match: *` is a special form of the condition, **not a literal ETag string named `"*"`**:

```http
If-None-Match: *
```

It checks the **existence of a current representation** for the target resource:

| Target resource state | `If-None-Match: *` | If method is `GET`/`HEAD` | If method is `PUT` |
| --- | --- | --- | --- |
| Has a current representation | Condition **fails** | Typically `304` | Typically `412`, no overwrite |
| No current representation | Condition **holds** | Normal `GET`/`HEAD` processing (possibly `404`) | May create resource per `PUT` semantics if other conditions permit |

For **creating a resource only when it does not yet exist**, the request can be:

```http
PUT /configs/team-a HTTP/1.1
Host: api.example.test
If-None-Match: *
Content-Type: application/json
Content-Length: 15

{"name":"Book"}
```

The sample JSON is **15 ASCII bytes** long. If the URI already has a current representation, the condition fails and typically returns `412`. If none exists, the server can process the creation request and return `201 Created` per HTTP semantics.

**Distinguishing goals:** The asterisk form is usually useful to **prevent overwrites on create**, whereas the ETag-list form on `GET` is usually used to **revalidate a stored representation**. Both use the `If-None-Match` field, with different interpretations.

## 5. Selected representation and Vary: not every ETag applies to every copy

A single URI does not necessarily correspond to a single byte sequence. The server can choose a **JSON or HTML representation**, **Vietnamese or English**, **identity or gzip** based on content negotiation and resource state.

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept: application/json
Accept-Language: vi

```

The server may return a Vietnamese version with:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept, Accept-Language
ETag: "manual-json-vi-v5"
Content-Length: 16

{"title":"HTTP"}
```

If another request has `Accept-Language: en`, the server can pick a **different representation**, with corresponding metadata, body, and validator. Therefore:

1. **`If-None-Match` is compared against the selected representation** in the current request context, not a "global ETag" for any response sharing the same URI.
2. **`Vary`** tells caches **which request fields affect reusing a stored response**. Caches must evaluate those fields and other caching conditions when selecting a stored copy.
3. **ETags do not replace `Vary`.** If there are variants differing by language or content coding, a cache must not mistakenly serve another variant's body just because it spots a familiar ETag string.
4. **Strong ETags** must distinguish representation data that truly differs in bytes, such as a gzipped version and an identity version. Weak ETags may be used for byte-different representations that the server deems semantically equivalent within an appropriate scope.

Example variant management table:

| Selecting request | Selected representation data | Illustrative validator |
| --- | --- | --- |
| `Accept: application/json`, `Accept-Language: vi` | Vietnamese JSON | `"manual-json-vi-v5"` |
| `Accept: application/json`, `Accept-Language: en` | English JSON | `"manual-json-en-v5"` |
| `Accept: text/html`, `Accept-Language: vi` | Vietnamese HTML | `"manual-html-vi-v5"` |

The tags in the table are **hypothetical values**, not mandatory naming rules. Clients must use the **actual** tag from the server and ensure revalidation requests include the selection headers matching the copy being used.

### 5.1. Do not transfer an ETag from one URI to another to infer identical data

Suppose `/manual` and `/help` both return `ETag: "v5"`. That **is not sufficient to prove** they are the same resource or have identical content bytes. An ETag is an **opaque validator within the context of the selected representation and resource**; it is not a globally unique Internet identifier.

## 6. How should 304 Not Modified be handled?

A `304` response has a very specific role: **do not resend representation content** because the condition of a `GET`/`HEAD` failed per rules. However, it can carry certain **response fields** to update the stored response's metadata.

For example:

```http
HTTP/1.1 304 Not Modified
Date: Tue, 10 Nov 2026 09:05:00 GMT
ETag: "book-7-v3"
Cache-Control: max-age=120

```

A cache already holding the JSON from before can update appropriate metadata—such as freshness under `max-age=120`—and serve the stored data if eligible.

**Do not do the following:**

- Do not parse the body of a `304` as a new JSON document: **it has no content**.
- Do not replace the cached object with an empty string, `null`, or `[]` simply because the response carries no body.
- Do not treat the stored copy as valid for every request without checking URI, method, `Vary`, cache directives, and related conditions.
- Do not mix any arbitrary old body with new `304` metadata: you must identify the exact **matching stored response**.

### 6.1. The network may return 304 while the application receives a stored representation

For example, an HTTP cache or browser receives `304` from the origin, validates its stored copy, and then supplies the representation to the calling application layer. Thus network inspection tools may show **status `304` for the validation exchange**, while the application still receives cached content.

You should not rely on a status number in an application UI to assert "the origin just transferred the entire JSON again." Distinguish between **the response on the wire** and **the response/content reused by the cache**.

### 6.2. What if you have If-None-Match but no longer have a stored copy?

If a client still holds an ETag in a variable, yet lost the stored body (for instance after clearing cache), a conditional request **can** still receive `304` when the tag matches. In that case the client **has no representation data to reuse**. The safe handling is to issue a `GET` without that validator to retrieve the full data again, or rely on the library's HTTP cache mechanism.

Do not fabricate fake JSON from a `304`; receiving `304` **is not** evidence that a body will arrive later in the same message.

## 7. If-None-Match and If-Modified-Since: which field takes precedence?

HTTP also supports date-based validation via `Last-Modified` and `If-Modified-Since`. A server may send both an ETag and a modification time:

```http
HTTP/1.1 200 OK
ETag: "book-7-v3"
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 22

{"id":7,"name":"Book"}
```

A client may inadvertently or deliberately send both conditions:

```http
GET /books/7 HTTP/1.1
Host: api.example.test
If-None-Match: "book-7-v3"
If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT

```

**Mandatory rule:** If `If-None-Match` is present, the recipient **ignores `If-Modified-Since`** when evaluating HTTP preconditions. These are not two equal conditions from which the server may pick whichever result is convenient.

Practical reason: HTTP-date timestamps have **one-second resolution**, which can miss closely spaced edits. An ETag is generally a better option for distinguishing server-managed representation versions.

### 7.1. Position of If-None-Match in precondition precedence

Under RFC 9110 evaluation rules, conditions have a defined order:

1. Evaluate `If-Match` first when appropriate; if `If-Match` is present, `If-Unmodified-Since` is ignored.
2. If `If-Match` is absent, evaluate `If-Unmodified-Since` where applicable.
3. Then evaluate **`If-None-Match`**; when this field is present, **`If-Modified-Since` is ignored**.
4. Evaluate `If-Modified-Since` when appropriate for `GET`/`HEAD` and `If-None-Match` is absent.
5. For `Range`/`If-Range`, separate evaluation rules apply for sending byte ranges.

The server must also consider **what the request result would be without preconditions**. For instance, a request that would already be denied as unauthorized does not turn into `304` simply because the client sent a tag that happens to match.

## 8. If-None-Match on write methods: different from If-Match

The name `If-None-Match` leads many to think it is only for `GET` and caching. In fact, this field can also be used with other methods, especially to **prevent overwrites when creating**.

| Goal | Suitable field | Check method | When unsatisfied |
| --- | --- | --- | --- |
| Avoid re-downloading stored representation | `GET` + `If-None-Match: "v3"` | **Weak comparison** | `304` |
| Create resource only if it does not exist | `PUT` + `If-None-Match: *` | Check whether current representation exists | Typically `412` |
| Avoid lost updates when editing a read copy | `PUT/PATCH` + `If-Match: "v3"` | **Strong comparison** | Typically `412` |

**Do not use `If-None-Match` as a check for "update only if still the old version."** With a specific ETag, `If-None-Match` means **process only if it does not match**. To update the exact version the client read, `If-Match` with an appropriate strong validator is the usual choice.

`412 Precondition Failed` indicates an unsatisfied precondition under HTTP semantics; it does not by itself prove the JSON body is malformed, the server disconnected, or the user lacks permission. Access rights must still be checked independently.

## 9. HTTP lines, framing, and HTTP/2–HTTP/3 differences

In HTTP/1.1, a conditional `GET` request is represented as:

```text
GET /books/7 HTTP/1.1\r\n
Host: api.example.test\r\n
If-None-Match: "book-7-v3"\r\n
\r\n
```

Each `\r\n` represents **two bytes, CR and LF**, not literal printed characters. The blank `CRLF` line ends the header section. This request has no body under HTTP/1.1 framing rules when neither `Content-Length` nor `Transfer-Encoding` is declared.

For a `304` response, **the status specifies no response content**. Do not expect the `Content-Length: 22` bytes of the old body. If `Content-Length` is sent in a `304` response under HTTP-permitted conditions, that value describes only the content length of the corresponding `200 GET` response, **not a body of `304`**.

### 9.1. HTTP/2 and HTTP/3 still use the exact same If-None-Match

| Component | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method / target | Text request line | Pseudo-headers `:method`, `:scheme`, `:authority`, `:path` | Similar pseudo-headers |
| Conditional field | `If-None-Match: ...` line | `if-none-match` field in HEADERS block (HPACK) | `if-none-match` field in HEADERS block (QPACK) |
| Response status | `HTTP/1.1 304 Not Modified` | `:status: 304` | `:status: 304` |
| `304` body | None | None | None |
| Transport boundary | HTTP/1.1 framing | HTTP/2 frames, stream termination | HTTP/3 frames on QUIC request stream |
| Weak ETag comparison semantics | Per RFC 9110 | **Unchanged** | **Unchanged** |

Logical illustration of a conditional `GET` in HTTP/2 or HTTP/3 (not wire bytes):

```text
REQUEST HEADERS:
  :method: GET
  :scheme: https
  :authority: api.example.test
  :path: /books/7
  if-none-match: "book-7-v3"

RESPONSE HEADERS:
  :status: 304
  etag: "book-7-v3"
  cache-control: max-age=120
  [stream ends, no response DATA content]
```

HTTP/2/3 do not use start-lines or `Name: value\r\n` field lines on the wire. Yet moving to HEADERS/DATA frames, TCP, or QUIC **does not alter entity tag comparison**.

## 10. Hands-on observation with curl

The following examples are for a **test API you manage** at `http://localhost:8080/books/7`. Without a real server at that address, the commands will not succeed on their own.

### 10.1. Fetching the ETag initially

```bash
curl --http1.1 -i -v \
  -H 'Accept: application/json' \
  http://localhost:8080/books/7
```

Inspect status `200`, the response fields, and the **actual** ETag issued by the server. If the response has no ETag, do not fabricate a validator from the body or current date and assume the server understands it.

### 10.2. Sending a revalidation request

```bash
curl --http1.1 -i \
  -H 'Accept: application/json' \
  -H 'If-None-Match: "book-7-v3"' \
  http://localhost:8080/books/7
```

Replace `"book-7-v3"` with the ETag value actually received. If the tag matches and applicable conditions hold, the `GET` request can receive `304` with no body; if the data changed, the server can return `200` with the new representation.

Try sending a list:

```bash
curl --http1.1 -i \
  -H 'If-None-Match: "book-7-v1", "book-7-v3"' \
  http://localhost:8080/books/7
```

If the selected representation has ETag `"book-7-v3"`, **a single matching tag in the list suffices** to make `If-None-Match` fail.

**Environment note:** In Windows PowerShell, use `curl.exe` and verify shell quoting rules; in Bash, single quotes preserve the header string literally. Before sharing traces, strip tokens, cookies, and sensitive data.

## 11. Java 11+: demonstrating validation with HttpClient

The following code performs an initial `GET` to retrieve the ETag and body, then performs a `GET` with `If-None-Match`. Upon receiving `304`, the program **uses the body kept from the first response**; it does not attempt to parse the `304` response as new JSON.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class IfNoneMatchExample {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("http://localhost:8080/books/7");
        HttpClient client = HttpClient.newHttpClient(); // Java 11+

        HttpRequest firstRequest = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> first = client.send(
                firstRequest,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );
        if (first.statusCode() != 200) {
            System.out.println("First request: HTTP " + first.statusCode());
            return;
        }

        String storedBody = first.body();
        String etag = first.headers().firstValue("ETag").orElse(null);
        if (etag == null) {
            System.out.println("Server did not provide an ETag.");
            return;
        }

        // Use exact ETag value, including W/ and double quotes.
        HttpRequest revalidation = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .header("If-None-Match", etag)
                .GET()
                .build();

        HttpResponse<String> result = client.send(
                revalidation,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (result.statusCode() == 304) {
            System.out.println("No new content.");
            System.out.println("Using stored copy: " + storedBody);
        } else if (result.statusCode() == 200) {
            System.out.println("Received new representation: " + result.body());
            // A real application must update stored metadata and cache.
        } else {
            System.out.println("Status: " + result.statusCode());
        }
    }
}
```

**Demo limitations:** This illustrates a **validation request pair**, not a full HTTP cache library. A real cache must evaluate `Cache-Control`, `Vary`, freshness lifetime, storability conditions, `304` metadata, and the matching URI/representation. Running at different times may yield different server statuses; there is no guarantee of always receiving `304`.

## 12. Common pitfalls when using If-None-Match

| Symptom | Common mistake | Correct check |
| --- | --- | --- |
| `304` yet screen is blank | Parsing `304` response as new JSON | Retrieve appropriate stored representation; `304` has no body |
| Sent `If-None-Match` but still received `200` | Assuming the field was ignored | ETag/selected representation may have changed or other conditions applied |
| A weak tag still leads to `304` | Thinking only strong ETags can revalidate | `If-None-Match` uses **weak comparison** |
| `"V3"` does not match `"v3"` | Normalizing entire header value yourself | Opaque tags are case-sensitive |
| Received `304` without a cached copy | Thinking server will send body afterwards | Re-send `GET` without validator, or handle cache properly |
| Vietnamese copy replaced by English | Keying cache only by URL/ETag | Check `Vary`, `Accept-Language`, and selected representation |
| gzip and identity copies mixed up | Thinking one ETag describes all encodings | Check `Content-Encoding`, `Accept-Encoding`, `Vary`, variant validator |
| PUT with `If-None-Match` returns `412` | Assuming `If-None-Match` always returns `304` | `304` is for `GET`/`HEAD`; other methods typically get `412` |
| Sending both `If-None-Match` and `If-Modified-Since` | Expecting server to evaluate both independently | `If-None-Match` takes precedence; date is ignored |
| No 304 appears even though cache works | Thinking every cache hit must revalidate | Fresh copy can be reused **without a network request** |
| JSON missing bytes or stream reset | Blaming ETag | Check `Content-Length`, HTTP framing, connection/stream, and transport |
| Server returns auth error despite matching tag | Thinking ETag grants access | Authentication/authorization is independent of validators |

**Diagnostic flow:** Identify method and URI → identify selected representation → verify exact ETag syntax → check list or asterisk → apply weak comparison → check precondition precedence → read status `200`/`304`/`412` → handle body and cache metadata per proper semantics.

## 13. Self-check exercises with answers

**Question 1.** Is `If-None-Match` in the request or response? Where does the initial ETag usually come from?

**Answer:** `If-None-Match` is a **request field**; the server provides the validator via the **`ETag` response field**. The client/cache uses the received value in a later request.

**Question 2.** A client has `ETag: "v3"` and sends `GET` with `If-None-Match: "v3"`. If the selected representation still matches, what is the typical status?

**Answer:** **`304 Not Modified`**, with no response content. The cache/client can use the appropriate stored representation.

**Question 3.** Why must you not parse the body of a `304` into JSON `null` or `[]`?

**Answer:** `304` **has no content**. JSON `null` and `[]` are payloads containing bytes; `304` carries only metadata to validate a stored copy.

**Question 4.** The current ETag is `W/"v3"` and the client sends `If-None-Match: "v3"`. Do they match?

**Answer:** **Yes** under weak comparison, because the opaque part `v3` is identical even though one tag is weak and the other is strong.

**Question 5.** The current ETag is `"V3"` and the client sends `If-None-Match: "v3"`. Do they match?

**Answer:** **No**. The opaque part of an entity tag is **case-sensitive**.

**Question 6.** A client sends `If-None-Match: "v1", "v3"` and the selected representation has ETag `"v3"`. Do both tags need to match?

**Answer:** **No.** **One matching tag** suffices for the "none match" condition to fail. For `GET`, the typical result is `304`.

**Question 7.** What does `If-None-Match: *` on a `PUT` request mean if the URI already has a current representation?

**Answer:** The condition **fails**; typically the server returns **`412 Precondition Failed`** and does not perform creation/overwriting against the condition.

**Question 8.** For a `PUT` intended to prevent lost updates based on the version the client read, should you use `If-None-Match` or `If-Match`?

**Answer:** Typically **`If-Match` with a strong ETag**, because you need to require that the current representation **still matches the old version**, not that it differs from that version.

**Question 9.** If a request includes both `If-None-Match` and `If-Modified-Since`, which field is used?

**Answer:** **`If-None-Match`** takes precedence; `If-Modified-Since` is ignored according to precondition evaluation order.

**Question 10.** A cache holds a fresh copy and reuses it without sending a request. Why is no `304` observed?

**Answer:** Because **there is no revalidation exchange with the origin** in that case. A cache hit while fresh avoids both the network request and body transfer.

**Question 11.** A `304` carries `Cache-Control: max-age=120` with no body. What should the cache do?

**Answer:** Identify the exact matching stored response, update metadata per RFC 9111 rules, and reuse the stored representation if caching conditions are satisfied. Do not create a new body from `304`.

**Question 12.** Why is an ETag of a Vietnamese JSON version not automatically suitable for an English HTML version?

**Answer:** Because they can be **two different selected representations** of the same URI. Caches must inspect `Vary` and selection metadata; validators are not globally unique IDs.

## Key takeaways

- **`If-None-Match` is a request field that uses entity tags to evaluate the selected representation.** It commonly appears in conditional `GET` requests to revalidate a stored representation without resending an unchanged body.
- With a list of ETags, **one matching tag** under **weak comparison** suffices for the condition to fail; for `GET`/`HEAD`, the response is typically **`304 Not Modified`**.
- **`304` has no content.** Clients/caches must reuse the exact stored representation and may update metadata; do not replace the old body with empty JSON.
- If the validator does not match, `GET` is processed normally, typically resulting in **`200` and a new representation** if the resource remains available.
- **`If-None-Match: *`** checks the existence of a current representation; useful with `PUT` for create-if-absent, where a failed precondition typically returns **`412`**.
- **`If-None-Match` takes precedence over `If-Modified-Since`**, yet does not replace `If-Match` for concurrent update control.
- Caches must evaluate **URI, selected representation, `Vary`, freshness, and RFC 9111 rules**, not merely a single ETag. These semantics remain unchanged across HTTP/1.1, HTTP/2, and HTTP/3.

### Authoritative references

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): entity tags, strong/weak comparison, `If-None-Match` (§13.1.2), conditional requests, `304`, and precondition evaluation order.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): selecting stored responses, `Vary`, freshness, validation, and updating metadata upon `304`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): field lines, CRLF, message framing, and body.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP fields in HEADERS frames and content on streams.
