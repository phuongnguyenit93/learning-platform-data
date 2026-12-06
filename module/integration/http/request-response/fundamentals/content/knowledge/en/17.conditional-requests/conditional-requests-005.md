# If-Modified-Since and Its Relationship to the 304 Response

Suppose an application previously downloaded a document via `GET /guides/http`. When the user reopens the page a few minutes later, the document on the server may still be identical to before. If the server resends the entire JSON, HTML, or file every time, the system wastes bandwidth and time unnecessarily. HTTP supports **conditional requests**: the client sends `If-Modified-Since` to ask whether the **selected representation has been modified after a given timestamp**.

If the representation has not changed since that time and protocol conditions are met, the server can return **`304 Not Modified`**, meaning **no response content is resent**. The client/cache uses the appropriate stored representation and updates metadata if needed. If the representation has changed, the request typically receives **`200 OK` with the new representation**.

This is an important part of the HTTP request–response journey: the URL identifies the resource, the method determines the operation, header fields carry conditions and metadata, the status code reflects the outcome, and body/framing rules define what data is actually transmitted. This lesson analyzes that entire flow over HTTP/1.1 and compares it with HTTP/2–HTTP/3.

**After this lesson, you will:**

1. Understand how `Last-Modified` and `If-Modified-Since` differ in role.
2. Read a `GET -> 200 -> conditional GET -> 304/200` flow.
3. Know why `304` **has no body**, and does not mean an empty resource.
4. Apply the **"modified after timestamp?"** comparison rule, distinguishing it from `If-Unmodified-Since`.
5. Understand `If-None-Match` precedence, one-second precision limitations, `Vary`, and cache freshness.
6. Practice with `curl` commands, Java HttpClient, and HTTP trace-reading exercises.

## 1. Two different fields: Last-Modified and If-Modified-Since

**`Last-Modified`** is a **response field** provided by the server, indicating the time the origin server believes the **selected representation** was last modified. **`If-Modified-Since`** is a **request field**: the client sends a timestamp asking the server to evaluate the condition before sending the representation.

| Field | Transfer direction | Question it answers | Example |
| --- | --- | --- | --- |
| `Last-Modified` | Server → client | When was the selected representation last modified? | `Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT` |
| `If-Modified-Since` | Client → server | Has the representation been modified **after** this time? | `If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT` |
| `Date` | Usually server → client | When was the HTTP message generated? | `Date: Tue, 10 Nov 2026 09:05:00 GMT` |
| `ETag` | Server → client | Entity tag to validate the representation | `ETag: "guide-v3"` |
| `If-None-Match` | Client → server | Does the selected representation **not match** the known entity tags? | `If-None-Match: "guide-v3"` |

A resource may be modified at **09:00** yet returned to a client at **09:05**. Therefore, `Last-Modified` is **neither** `Date` **nor** the cache expiration time.

### 1.1. Which representation does the date belong to?

A single URI can have multiple representations: JSON or HTML, Vietnamese or English, compressed or uncompressed. The server chooses a representation based on request semantics and content negotiation. Time validators are interpreted in the **context of the selected representation**, not as a global timestamp that can be arbitrarily applied to every URI or variant.

For example:

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept-Language: vi
Accept: application/json

```

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:05:00 GMT
Content-Type: application/json
Content-Language: vi
Vary: Accept, Accept-Language
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Content-Length: 16

{"title":"HTTP"}
```

The JSON content is **16 ASCII bytes**. `Vary` informs caches that response selection depends on the `Accept` and `Accept-Language` request fields. Caches must inspect that information before reusing a stored representation.

## 2. Full workflow: initial GET, revalidation, receiving 304 or 200

Let us trace a document at `https://docs.example.test/guides/http`. In the example, the origin supports time-based validation.

### 2.1. Initial fetch: 200 OK carrying representation and modification time

**Initial request:**

```http
GET /guides/http HTTP/1.1
Host: docs.example.test
Accept: application/json

```

**Initial response:**

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:05:00 GMT
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Cache-Control: max-age=60
Content-Length: 16

{"title":"HTTP"}
```

If caching rules allow storage, the client/cache retains the **representation data** `{"title":"HTTP"}` along with the response fields, especially `Last-Modified`. `Cache-Control: max-age=60` provides **freshness** information; it is separate from the question of whether the representation has been modified.

### 2.2. When revalidation is needed: sending GET with If-Modified-Since

Suppose later the cache must revalidate its stored copy:

```http
GET /guides/http HTTP/1.1
Host: docs.example.test
Accept: application/json
If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT

```

The client sends the **exact HTTP-date** it received, rather than replacing it with the device's current clock. The question sent to the server is: "Has the representation that will be selected for this request been modified **after 09:00:00 GMT**?"

### 2.3. Branch A: unmodified since timestamp — 304 Not Modified

If the current selected representation's Last-Modified is **earlier than or equal to the requested timestamp**, validation typically results in:

```http
HTTP/1.1 304 Not Modified
Date: Tue, 10 Nov 2026 09:07:00 GMT
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Cache-Control: max-age=60

```

**This response is complete immediately after the blank line ending the header section. There is no JSON body.**

What `304` indicates:

- The server **is not retransmitting representation content** because the validation condition applies.
- The client/cache needs to locate the **appropriate stored copy** to keep supplying application data.
- Metadata from the `304` response can be used to update the stored response per HTTP caching rules.
- A `304` response **does not mean the resource is 0 bytes long**, nor does it mean JSON `null` or `[]`.

### 2.4. Branch B: modified since timestamp — sending a new representation

If the content was modified at **09:06:00 GMT**, the server may return:

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:07:00 GMT
Last-Modified: Tue, 10 Nov 2026 09:06:00 GMT
Content-Type: application/json
Cache-Control: max-age=60
Content-Length: 19

{"title":"HTTP v2"}
```

The new body is **19 ASCII bytes**; the client/cache can update its stored representation and modification timestamp if storage is allowed.

**Do not infer that failing the condition always yields `200`.** If the resource was deleted, the request is unauthorized, or an error occurs, the server may still return another status under HTTP semantics. The `200` example illustrates only the case where a new representation is available to send.

### 2.5. Diagram of a revalidation round trip

```mermaid
sequenceDiagram
    participant C as Client / Cache
    participant S as Origin server
    C->>S: GET /guides/http
    S-->>C: 200 + Last-Modified 09:00 + JSON
    Note over C: Store body and validator if cacheable
    C->>S: GET + If-Modified-Since 09:00
    alt Unmodified since timestamp
        S-->>C: 304 + metadata, no body
        Note over C: Use matching stored copy
    else Modified since timestamp
        S-->>C: 200 + new Last-Modified + new JSON
    end
```

## 3. Against what timestamp is the condition evaluated?

Conceptually, for a selected representation with reliable modification information:

- **Last-Modified after `If-Modified-Since`:** the "modified after timestamp" condition is **true**; the server continues normal request processing, such as returning `200` with the new content.
- **Last-Modified equal to or before `If-Modified-Since`:** the representation is **not considered modified after that timestamp**; an appropriate conditional `GET`/`HEAD` can be answered with `304`.

| Current Last-Modified | Client's If-Modified-Since | Modified after timestamp? | Typical `GET` outcome |
| --- | --- | --- | --- |
| `09:00:00 GMT` | `09:00:00 GMT` | No | `304` |
| `08:59:00 GMT` | `09:00:00 GMT` | No | `304` |
| `09:01:00 GMT` | `09:00:00 GMT` | Yes | `200` with new representation |
| `09:00:01 GMT` | `09:00:00 GMT` | Yes | `200` with new representation |

The table assumes **a valid `GET`, a representation with an evaluated Last-Modified, no overriding preconditions, and a normal unconditional response of `200`**. RFC 9110 specifies precondition evaluation order and cases where the field must be ignored; do not treat the table as a rule forcing every response to `304`.

### 3.1. Why is "after" different from "after or equal to"?

If a document was modified at `09:00:00` and the client already holds the copy from `09:00:00`, sending `If-Modified-Since: ... 09:00:00 GMT` means **asking whether any modification occurred after that time**. When the current timestamp equals that exact value, in principle the server does not need to resend content.

If date comparison logic is written as `>=` instead of `>` in this simple case, the server can return `200` and a body even with no change after the timestamp. However, real HTTP implementations must also account for **Last-Modified reliability**, other preconditions, and standard rules.

### 3.2. What if there is no Last-Modified or the time cannot be determined?

You must not blindly return `304` just because the request contains `If-Modified-Since`. When the server **lacks an appropriate basis to evaluate the time condition**, it must process the request under normal semantics rather than asserting nothing changed.

Similarly, `If-Modified-Since` is **not** a command to "retrieve the version of the resource as it existed at that point in time." It is a **condition on the current selected representation**, not a historical query API.

## 4. HTTP-date: valid format and one-second precision limit

The value of `If-Modified-Since` must be an **HTTP-date**. Senders generate values in **IMF-fixdate** format:

```http
If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT
```

| Component | Example | Meaning |
| --- | --- | --- |
| Abbreviated weekday | `Tue` | Tuesday |
| Day/month/year | `10 Nov 2026` | Calendar date |
| Hour/minute/second | `09:00:00` | Time with **one-second resolution** |
| Timezone | `GMT` | Required timezone form in sender format |

Do not arbitrarily send a string like `2026-11-10T09:00:00+07:00` in place of IMF-fixdate, even though it represents an ISO 8601 timestamp. Do not send `yesterday`, `now`, a Unix epoch number, or local time not properly encoded as an HTTP-date.

### 4.1. Same-second limitation

Suppose a database records two versions:

```text
09:00:00.120 GMT  Save v1
09:00:00.780 GMT  Save v2
```

Two events separated by **660 milliseconds** can both appear with the exact same:

```http
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
```

A client holding v1 sends `If-Modified-Since` matching `09:00:00 GMT`. If the origin relies solely on a timestamp truncated to seconds, it risks **missing v2** and returning `304` even though application data changed.

**Thus, Last-Modified is not an absolute version counter.** For APIs with frequent updates, a properly server-managed **strong ETag** generally distinguishes versions more accurately.

### 4.2. Clock skew and future timestamps

In multi-node systems, the clocks of content producers, response generators, and caches can drift apart. A future timestamp or unreliable timestamp is no basis to assert that the representation is unchanged.

**Practical handling:** Clients should take the `Last-Modified` timestamp **returned by the server** and send it back verbatim, rather than constructing `If-Modified-Since` from the client machine's clock. Origins should manage time metadata consistently and evaluate preconditions per RFC 9110.

An HTTP-date far earlier than the present **does not by itself guarantee** unchanged data or that the validator is always strong enough. HTTP also defines specific rules on time-validator strength/weakness, especially when used for byte ranges.

## 5. When must If-Modified-Since be ignored?

The presence of a field in a request does not mean the server must apply it. Important cases in RFC 9110:

| Case | Correct handling | Why? |
| --- | --- | --- |
| Method is `GET` | May evaluate the field if valid and applicable | Read method eligible for `304` |
| Method is `HEAD` | May evaluate the field if valid and applicable | `HEAD` has similar validation semantics without response content |
| Method is `POST`, `PUT`, or `DELETE` | **Ignore `If-Modified-Since`** | Field is defined for `GET`/`HEAD` |
| Request has both `If-None-Match` and `If-Modified-Since` | **Ignore `If-Modified-Since`** | ETag condition takes higher precedence |
| Value is not a valid HTTP-date | **Ignore the field** | No valid date condition to evaluate |
| Request could not yield an appropriate `200` response without conditions | Do not force into `304` | Preconditions must be evaluated per RFC order and rules |

### 5.1. An invalid field is not a promise to return 400 in all cases

Example request:

```http
GET /guides/http HTTP/1.1
Host: docs.example.test
If-Modified-Since: yesterday

```

`yesterday` is not a valid HTTP-date. For `If-Modified-Since`, the rule is to **ignore an invalid value**, not to return `304` by default, nor is there a general rule mandating `400` specifically for this field.

### 5.2. POST with If-Modified-Since does not become conditional GET

```http
POST /jobs HTTP/1.1
Host: api.example.test
If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT
Content-Length: 0

```

`POST` remains `POST`. The server **ignores** `If-Modified-Since` during precondition evaluation and processes the method per endpoint semantics. If you want to guard a write based on a known version, look to **`If-Match`** with a strong ETag or **`If-Unmodified-Since`** where applicable; do not use `If-Modified-Since` as a substitute.

## 6. Precedence of If-None-Match when both ETag and time are present

Origins often return both validators:

```http
HTTP/1.1 200 OK
ETag: "guide-v8"
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 16

{"title":"HTTP"}
```

The client/cache may send:

```http
GET /guides/http HTTP/1.1
Host: docs.example.test
If-None-Match: "guide-v8"
If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT

```

**Mandatory rule:** When the request already includes **`If-None-Match`**, the recipient **must ignore `If-Modified-Since`**. It must not evaluate both and pick whichever result is convenient.

This precedence is especially important when data changes **multiple times within a second**: timestamps may collide even though the representation changed, whereas a properly managed ETag can distinguish versions.

| Situation | Condition that actually takes effect | Typical outcome on `GET` |
| --- | --- | --- |
| Only `If-Modified-Since` | Compare date if condition is valid | `304` or normal response |
| Only `If-None-Match` | Compare ETag via **weak comparison** | `304` if selected representation matches |
| Both present | **`If-None-Match`** | Date is ignored |
| `If-None-Match` does not match, date happens to equal | **Do not use date result** | Normal `GET` processing; possibly `200` |

### 6.1. Why does If-None-Match use weak comparison?

`If-None-Match` supports checking whether a selected representation is still equivalent enough to reuse a stored copy. It uses **weak comparison**:

```text
Current ETag "v8"    vs. If-None-Match "v8"     -> match
Current ETag W/"v8"  vs. If-None-Match "v8"     -> match
Current ETag "v9"    vs. If-None-Match "v8"     -> no match
```

The opaque tag part remains **case-sensitive**. A weak tag `W/"v8"` can suit cache validation, yet is not sufficient to prevent lost updates with `If-Match`, which uses **strong comparison**.

## 7. 304 has no body: processing the response and updating cache

A `304 Not Modified` response is the **outcome of a conditional `GET`/`HEAD`**, not a new 0-byte representation. It can carry HTTP fields that help caches update a stored response.

### 7.1. What not to do

- **Do not parse JSON in `304`.** There are no body bytes to parse into `{}`, `[]`, or `null`.
- **Do not delete the stored body** merely because the `304` response carries no content.
- **Do not reuse an arbitrary stored copy at the same URL** if the request targets a different variant per `Vary`.
- **Do not discard new metadata** in `304`; RFC 9111 rules govern how updates apply.
- **Do not treat `304` as a transport error** simply because a tool displays no content.

For example, a cache holds an older representation with `Cache-Control: max-age=60` and receives:

```http
HTTP/1.1 304 Not Modified
Date: Tue, 10 Nov 2026 09:07:00 GMT
Cache-Control: max-age=120
ETag: "guide-v8"

```

The cache can update the appropriate metadata of the stored response, then reuse the old content if conditions still hold. `max-age=120` in the example **does not mean** the representation body was sent inside `304`.

### 7.2. What if the client kept only the date and has no body?

Suppose an application saved the string `Tue, 10 Nov 2026 09:00:00 GMT` yet discarded the JSON. Sending a conditional `GET` can still receive `304` when the condition matches, yet the application **has no representation data to reuse**.

In that situation, resend a `GET` **without the stale validation condition** to obtain the full body, or delegate handling to a compliant HTTP cache. **Do not invent JSON** from a `304` response.

### 7.3. Cache freshness is not identical to Last-Modified

| Field or concept | Role |
| --- | --- |
| `Cache-Control: max-age=60` | Freshness lifetime under caching rules |
| `Age` | Estimated age of the response in cache |
| `Expires` | Freshness expiration time under applicable rules |
| `Last-Modified` | Validator for the selected representation based on modification time |
| `If-Modified-Since` | Condition sent by the client when checking for modification after a timestamp |
| `ETag` / `If-None-Match` | Entity-tag validator and condition |

A response that is still fresh can be served by a cache **without a network request**. A stale response may require revalidation and receive `304`. `Last-Modified` does not by itself define a TTL for every resource; caches must follow RFC 9111 rules, including heuristic freshness only where permitted.

## 8. Content negotiation and Vary: selecting the right representation before checking the date

A single URI can have multiple representations:

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept: application/json
Accept-Language: vi

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept, Accept-Language
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Content-Length: 16

{"title":"HTTP"}
```

On the next request, if the client switches to `Accept: text/html` or `Accept-Language: en`, the selected representation may be **different**. The stored Vietnamese JSON copy does not automatically become a valid representation for the new request.

**Separate roles:**

1. **`Vary`** tells caches which request fields affect reusing a stored response.
2. **`Last-Modified`** is tied to the modification time of the selected representation supplied by the server.
3. **`If-Modified-Since`** validates the date of the representation selected for the current request, not automatically querying every variant.
4. **`Content-Type`, `Content-Language`, `Content-Encoding`** describe the selected representation data, if content is present.

For instance, the English version of `/manual` may be updated after the Vietnamese version. You must not take the Vietnamese copy's Last-Modified and conclude that all HTML/English variants of the same URI are unchanged. An HTTP-compliant cache must select the appropriate stored response before evaluating reuse and updating upon `304`.

## 9. Distinguishing 304 from empty-body 200, 204, and 412

These statuses can all result in the client seeing no JSON, yet their semantics **differ**:

| Response / situation | Has response content? | Meaning |
| --- | --- | --- |
| `304 Not Modified` from conditional `GET` | **No** | Reuse matching stored representation; may update cache metadata |
| `200 OK`, `Content-Length: 0` | Body of **0 bytes** | A normal `200` carrying zero data bytes in the example |
| `204 No Content` | **No** | Request succeeded and returns no further content |
| `412 Precondition Failed` | May or may not | Request condition, such as `If-Match` or `If-Unmodified-Since`, failed |
| `404 Not Found` | May or may not | Not found or refusing to disclose a current representation |

In HTTP/1.1, a **`304` response has no body** even though some representation metadata may still appear. `Content-Length` in a `304`, when allowed, must reflect the **content length of the corresponding `200 GET` response**, **not** a number of bytes to read after the `304` blank line.

### 9.1. Do not confuse with If-Unmodified-Since

```http
If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT
```

means **if modified after that time, process the read request normally**. Meanwhile:

```http
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT
```

means **perform the operation only if unmodified after that time**. The second can be useful for write operations like `PUT`, though due to time-resolution limits, preventing **lost updates** accurately typically calls for **`If-Match` with a strong ETag**.

**`If-Modified-Since` is not a concurrency-control tool for writes.** A `PUT` does not become "write if unmodified" by adding an `If-Modified-Since` field.

## 10. HTTP/1.1, HTTP/2, and HTTP/3: same semantics, different representation

HTTP conditions are defined at the semantics layer, so `If-Modified-Since` and `304` **keep the same meaning** over HTTP/1.1, HTTP/2, and HTTP/3.

| Component | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method | `GET` in request line | Pseudo-header `:method: GET` | Similar pseudo-header |
| Path/authority | Request target and `Host` | `:path`, `:authority` | `:path`, `:authority` |
| Conditional field | `If-Modified-Since: ...` line | `if-modified-since` in HEADERS (HPACK) | `if-modified-since` in HEADERS (QPACK) |
| Status `304` | Status line `HTTP/1.1 304 Not Modified` | `:status: 304` | `:status: 304` |
| `304` response content | None | None | None |
| Body on `200` | Per HTTP/1.1 framing | DATA frames on stream | DATA frames on QUIC stream |
| Date resolution | Seconds | Seconds | Seconds |

HTTP/1.1 example at the byte level:

```text
GET /guides/http HTTP/1.1\r\n
Host: docs.example.test\r\n
If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT\r\n
\r\n
```

`\r\n` represents **two bytes, CR and LF**. The final `CRLF` line ends headers; the request has no body if no other framing fields define one.

In HTTP/2 and HTTP/3, there are no literal HTTP/1.1 text lines on the wire. Logical example:

```text
REQUEST HEADERS:
  :method: GET
  :scheme: https
  :authority: docs.example.test
  :path: /guides/http
  if-modified-since: Tue, 10 Nov 2026 09:00:00 GMT

RESPONSE HEADERS:
  :status: 304
  date: Tue, 10 Nov 2026 09:07:00 GMT
  last-modified: Tue, 10 Nov 2026 09:00:00 GMT
  [stream ends, no response content]
```

HTTP/2 uses HEADERS/DATA frames and HPACK over TCP; HTTP/3 uses HEADERS/DATA frames and QPACK over QUIC. Changing framing/transport **does not make Last-Modified accurate to milliseconds** or turn `304` into a response carrying JSON.

## 11. Practice with curl

The following commands target a test API you control at `localhost:8080`. Actual output depends on whether the endpoint supports `Last-Modified` and conditional requests.

### 11.1. Inspecting the first response

```bash
curl --http1.1 -i -v \
  -H 'Accept: application/json' \
  http://localhost:8080/guides/http
```

Look for `Last-Modified`, `Date`, `ETag`, `Cache-Control`, `Vary`, and `Content-Type`. If the server does not provide `Last-Modified`, do not fabricate a timestamp from the client's clock and assume it is an origin validator.

### 11.2. Sending a conditional GET

```bash
curl --http1.1 -i -v \
  -H 'Accept: application/json' \
  -H 'If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT' \
  http://localhost:8080/guides/http
```

If the representation has not changed after this time and other conditions hold, you can observe `304` with headers and **no body**. If it has changed, the server can send `200` and the new data.

Another option is `curl`'s conditional time flag:

```bash
curl --http1.1 -i -z 'Tue, 10 Nov 2026 09:00:00 GMT' \
  http://localhost:8080/guides/http
```

Depending on the `curl` version and how the argument is interpreted, `-z`/`--time-cond` generates a time condition; inspect the **actual request headers** in `-v` rather than guessing from the command. When you need to demonstrate the `If-Modified-Since` field explicitly, use `-H` as in the previous example.

### 11.3. Comparing the case with both validators

```bash
curl --http1.1 -i -v \
  -H 'If-None-Match: "guide-v8"' \
  -H 'If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT' \
  http://localhost:8080/guides/http
```

If the request has both, **`If-None-Match` governs; the date is ignored**. You must replace the example ETag with the value actually issued by the server.

**Environment:** Examples use Bash syntax. With Windows PowerShell, use `curl.exe` and adjust quotes. Before sharing traces, strip `Authorization`, cookies, or sensitive data.

## 12. Java 11+: reusing Last-Modified to send conditional GET

The following Java snippet fetches the representation and `Last-Modified` header on the first call, then sends a second call with `If-Modified-Since`. This is only a **two-call demo**, not a full HTTP cache.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class IfModifiedSinceExample {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("http://localhost:8080/guides/http");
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
            System.out.println("Initial GET: HTTP " + first.statusCode());
            return;
        }

        String storedBody = first.body();
        String modified = first.headers()
                .firstValue("Last-Modified")
                .orElse(null);

        if (modified == null) {
            System.out.println("Server did not provide Last-Modified.");
            return;
        }

        // Use exact HTTP-date from origin; do not replace with client clock.
        HttpRequest revalidate = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .header("If-Modified-Since", modified)
                .GET()
                .build();
        HttpResponse<String> second = client.send(
                revalidate,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (second.statusCode() == 304) {
            System.out.println("No new response content.");
            System.out.println("Using stored copy: " + storedBody);
        } else if (second.statusCode() == 200) {
            System.out.println("Received new representation: " + second.body());
            // A real application must update stored body and metadata.
        } else {
            System.out.println("HTTP " + second.statusCode());
        }
    }
}
```

**Limitations:** The example stores a single string in memory and does not handle full freshness, `Age`, `Vary`, `ETag`, `Content-Encoding`, access rights, or `304` metadata updates. Real applications should use an appropriate HTTP cache or implement RFC 9111. `304` is meaningful for reuse only when a **matching stored response** exists, which is not always available after a restart.

## 13. Diagnostic checklist when results are unexpected

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Sent `If-Modified-Since` but still received `200` | Representation changed, condition was validly ignored, or server handled differently per context | Method, date, selected representation, other preconditions |
| Received `304` yet application has no data | Failed to retain old body | Check cache; re-fetch with unconditional `GET` |
| Received `304` and thought body was truncated | Confusing status with transport error | `304` **has no response content** per semantics |
| Sent ISO 8601 date or `yesterday` | Not a valid HTTP-date | Use IMF-fixdate from server's `Last-Modified` |
| Document changed twice in one second yet got `304` | Time-based validator may lack precision | Check metadata resolution; use strong ETag when suitable |
| Server returned `304` for an unauthorized request | Auth/precondition check flow needs review | Authentication, authorization, and condition evaluation order |
| Client sent both `If-None-Match` and `If-Modified-Since` | Date is ignored per rules | Compare ETag; do not force both to apply |
| Cache returned wrong-language copy | Ignored `Vary` or request selection fields | `Accept-Language`, `Accept`, matching stored response |
| HTTP/2 lacks `If-Modified-Since: ...\r\n` line | HEADERS use binary framing, not HTTP/1.1 text | Header block and pseudo-headers |
| `200` response missing bytes compared to `Content-Length` | Framing or connection error | HTTP parser, TCP/QUIC stream, reset, timeout |
| No `304` observed despite active cache | Cached copy is still fresh so it does not revalidate | `Cache-Control`, `Age`, whether a network request occurred |
| `PUT` with `If-Modified-Since` still updated | Field does not apply to write methods | Use `If-Match` / `If-Unmodified-Since` when needed |

**Short trace-reading flow:** Identify URI and method → check original `Last-Modified` → verify `If-Modified-Since` syntax → check whether `If-None-Match` is present → match selected representation and `Vary` → read `200`/`304` status → handle body per rules → check cache and transport if errors remain.

## 14. Self-check exercises with answers

**Question 1.** Is `Last-Modified` in the request or response? Where is `If-Modified-Since`?

**Answer:** `Last-Modified` is a **response field**, while `If-Modified-Since` is a **request field** containing the validation timestamp sent by the client.

**Question 2.** A client holds `Last-Modified: ... 09:00:00 GMT` and sends `GET` with `If-Modified-Since: ... 09:00:00 GMT`. The current representation was also modified at 09:00:00. What is the typical outcome?

**Answer:** If the condition is evaluated appropriately and no other condition overrides it, the server typically returns **`304 Not Modified`**, with no content.

**Question 3.** If the current Last-Modified is 09:03:00 while If-Modified-Since is 09:00:00, should the server return `304`?

**Answer:** No. The representation was modified **after** the timestamp; `GET` is processed normally, typically returning **`200` with the new representation** if the resource remains readable.

**Question 4.** Does a `304` response with no JSON body mean the resource's JSON is `null`?

**Answer:** No. `304` **has no response content**, not an empty JSON document. The client/cache must use the appropriate stored representation.

**Question 5.** A client sends `If-Modified-Since: yesterday`. Should the server return `304` to report no change?

**Answer:** No. That is not a valid HTTP-date; the recipient **ignores this condition** and processes the request under the remaining rules.

**Question 6.** Does a `POST` with `If-Modified-Since` have this time condition applied?

**Answer:** No. `If-Modified-Since` is defined for **`GET`/`HEAD`**; for other methods, the recipient must ignore it.

**Question 7.** A client sends both `If-None-Match` and `If-Modified-Since`. Which field is used to evaluate the condition?

**Answer:** **`If-None-Match`**; `If-Modified-Since` is ignored per precondition order in RFC 9110.

**Question 8.** Why can two updates within the same second create a problem for Last-Modified?

**Answer:** HTTP-date has **one-second** resolution; two different versions can share the same timestamp, making time-based validation insufficiently accurate.

**Question 9.** A cache holds a fresh copy and does not send a request to the origin. Will a `304` response be received?

**Answer:** No, because **no network revalidation occurs**. The cache can reuse the stored response per rules without needing `304`.

**Question 10.** If a `304` response carries `Cache-Control: max-age=120`, should the cache replace its stored body with an empty string?

**Answer:** No. It must **update the metadata** of the matching stored response per RFC 9111 and keep the stored representation data if reuse is valid.

**Question 11.** Why is `If-Modified-Since` not a suitable condition for preventing lost updates when sending `PUT`?

**Answer:** This field is not evaluated for `PUT`. To update based on a read version, typically use **`If-Match` with a strong ETag**, or `If-Unmodified-Since` when appropriate.

**Question 12.** A single URI has Vietnamese JSON and English HTML. Can you take the Vietnamese JSON's Last-Modified to conclude the English HTML is unchanged?

**Answer:** No. You must evaluate the **selected representation** along with selection metadata like `Vary`; variants can be updated at different times.

**Question 13.** When moving from HTTP/1.1 to HTTP/3, does `If-Modified-Since` gain millisecond precision?

**Answer:** No. The fields preserve the **same HTTP semantics**; dates still use HTTP-date with one-second resolution, even though framing changes to HEADERS/DATA on QUIC streams.

## Key takeaways

- **`Last-Modified`** describes the modification time of the selected representation; **`If-Modified-Since`** uses that time in conditional `GET`/`HEAD` to ask whether changes occurred **after** the known time.
- When unmodified after the timestamp and the condition is valid, the server can return **`304 Not Modified`** **with no response content**. When modified, the request typically receives `200` with the new representation.
- **`304` serves revalidation**, not meaning an empty resource; caches/clients use the **appropriate stored copy** and update metadata per RFC 9111.
- HTTP-date has **one-second resolution**; clock skew and multiple edits within one second can make time validators insufficiently precise.
- If a request has **`If-None-Match`**, the recipient **ignores `If-Modified-Since`**. For methods other than `GET`/`HEAD` or invalid dates, `If-Modified-Since` is also ignored.
- **Cache freshness, Vary, and validators are distinct concerns**. Switching HTTP/1.1 to HTTP/2/3 does not alter the semantics of `If-Modified-Since` or `304`.

### Authoritative references

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): §8.8.2 on `Last-Modified`, §13.1.3 on `If-Modified-Since`, §13.2 on precondition evaluation order, and §15.4.5 on `304 Not Modified`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): freshness, cache validation, updating stored responses upon `304`, `Vary`, and `Age`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): field lines, CRLF, and message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP fields in HEADERS, DATA, and streams.
