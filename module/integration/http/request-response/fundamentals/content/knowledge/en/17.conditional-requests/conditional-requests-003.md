# Last-Modified and Time Precision Limitations

When a client requests a resource again, how does the server know whether it needs to resend all the data? When a user updates a record based on previously read data, how do we avoid overwriting a change just made by someone else? One checking mechanism in HTTP uses the **last modification time**, expressed via the `Last-Modified` response field and conditional request fields such as `If-Modified-Since` and `If-Unmodified-Since`.

For example, the server might send `Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT`. The client stores that timestamp and later asks: "Has the resource changed since this time?" If unchanged, a conditional `GET` request can receive **`304 Not Modified`** instead of re-downloading the full representation. However, if two edits happen **within the same second**, this timestamp may fail to distinguish them. That is an important limitation of time-based validators.

This lesson belongs to the **Conditional Requests** chapter of HTTP request–response fundamentals. We will read request/response pairs and analyze URLs, methods, statuses, fields, bodies, caching, byte ranges, and connections—learning **when timestamps are useful and when a stronger ETag is needed**.

## 1. What is Last-Modified?

`Last-Modified` is a **response field** containing the date and time at which the origin server believes the **selected representation** of the resource was last modified. It is a **time-based validator**, used to evaluate conditional HTTP requests.

Example HTTP/1.1 message pair:

**Request:**

```http
GET /guides/http HTTP/1.1
Host: docs.example.test
Accept: application/json

```

**Response:**

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:05:00 GMT
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Cache-Control: max-age=60
Content-Length: 16

{"title":"HTTP"}
```

In this example:

| Component | Value | Interpretation |
| --- | --- | --- |
| Method + target | `GET /guides/http` | Client requests a representation of the resource at the target URI |
| `Host` | `docs.example.test` | Host/authority in HTTP/1.1 |
| Status | `200 OK` | Request succeeded; response sends content |
| `Date` | `09:05:00 GMT` | Message generation time per `Date` field semantics |
| `Last-Modified` | `09:00:00 GMT` | Timestamp the server associates with the last modification of the selected representation |
| `Content-Type` | `application/json` | Returned data is a representation with JSON media type |
| `Cache-Control` | `max-age=60` | Metadata about how long the response may be considered fresh under caching rules |
| `Content-Length` | `16` | HTTP/1.1 response body has exactly **16 ASCII bytes** |

**Do not confuse `Date` with `Last-Modified`:** `Date` describes when the message was generated, whereas `Last-Modified` describes when the representation was modified. A document modified at 09:00 can still be returned in a response generated at 09:05, 10:00, or the next day.

**Not every response must include `Last-Modified`.** A server should send this field only when it has an appropriate basis for determining the modification time. It is not a method, status, body, authentication token, or client request timestamp.

## 2. HTTP-date syntax and one-second resolution

`Last-Modified` is represented as an **HTTP-date**. Senders generate dates in HTTP's IMF-fixdate format:

```text
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
               └───────────────────────────┘
                        an HTTP-date
```

| Part of value | Meaning |
| --- | --- |
| `Tue` | Abbreviated English weekday name |
| `10 Nov 2026` | Day, month, and year |
| `09:00:00` | Hours, minutes, **seconds** |
| `GMT` | HTTP-date timezone label; do not arbitrarily use local timezone names |

The example uses **Tuesday, November 10, 2026**, in HTTP-date format; do not replace `GMT` with `ICT`, `UTC+7`, or local time when constructing HTTP fields yourself.

**Most important point:** this time format has **one-second resolution**. It carries no milliseconds or nanoseconds, so it cannot by itself distinguish two changes occurring within the same second.

### 2.1. A one-second timestamp is not an absolute version clock

Suppose two updates are saved to the database:

| Event | Hypothetical internal time | Emitted Last-Modified |
| --- | --- | --- |
| A writes `v1` | `09:00:00.120 GMT` | `09:00:00 GMT` |
| B writes `v2` | `09:00:00.780 GMT` | `09:00:00 GMT` |

The two versions can **differ significantly in data** yet appear under the exact same `Last-Modified` value. If a system only compares one-second timestamps, it risks **failing to notice changes between two closely spaced writes**.

```mermaid
flowchart LR
    A["09:00:00.120 — write v1"] --> B["09:00:00.780 — write v2"]
    B --> C["Both may appear as 09:00:00 GMT in Last-Modified"]
```

The diagram is illustrative; a real server might use storage timestamps or another validator generation method. **Do not assume `Last-Modified` has millisecond precision just because the database stores millisecond timestamps.**

### 2.2. Clock skew and unreliable timestamps

In distributed systems, servers may have imperfectly synchronized clocks. Files copied across machines can retain old modification times; records can be updated without updating time metadata consistently. Such situations reduce the reliability of time-based validators.

Per HTTP principles, an origin server should not generate a `Last-Modified` representing a time **after the response generation time**; RFC 9110 rules require handling future modification times relative to message generation time. However, a non-future value **does not guarantee** detecting every change within a single second.

For clients, the safe practice is to **reuse the exact HTTP-date sent by the server**, rather than taking the client machine's current clock as `If-Modified-Since`. Client clocks may run ahead of or behind the origin server.

## 3. Role of Last-Modified in conditional requests

`Last-Modified` appears in the **response**. To turn this timestamp into a condition, the client places it into the **request** using different fields:

| Field | Direction | Question about the representation |
| --- | --- | --- |
| `Last-Modified` | Response | "When was the selected representation last modified?" |
| `If-Modified-Since` | Request | "Return `GET`/`HEAD` content only if the representation was modified **after** this time" |
| `If-Unmodified-Since` | Request | "Perform the operation only if the representation was **not modified after** this time" |
| `Date` | Usually response | "When was the message generated?" — not a request condition |

**Similar names do not mean identical behavior.** `If-Modified-Since` is typically used to **save bandwidth on reads**; `If-Unmodified-Since` can be used to **guard write operations**. Mixing up the two fields easily produces outcomes opposite to the client's intent.

```mermaid
flowchart TD
    A["Client knows Last-Modified from previous response"] --> B{"Purpose of next call"}
    B -->|"Re-read"| C["GET + If-Modified-Since"]
    C --> D{"Modified after that time?"}
    D -->|"Yes"| E["Typically 200 + new representation"]
    D -->|"No"| F["304 Not Modified, no body"]
    B -->|"Update if old copy unchanged"| G["PUT/PATCH + If-Unmodified-Since"]
    G --> H{"Modified after that time?"}
    H -->|"Yes"| I["Typically 412, write not performed"]
    H -->|"No"| J["Operation may proceed, subject to other conditions"]
```

The diagram describes only the basic cases. In practice, **evaluation order of multiple preconditions, resource state, authentication, and normal processing outcomes** also affect the final status.

## 4. Conditional GET: using If-Modified-Since to reduce transferred data

Suppose the client has stored JSON along with `Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT`. Once the stored copy needs revalidation, the client sends a conditional request.

### 4.1. Client sends the request

```http
GET /guides/http HTTP/1.1
Host: docs.example.test
Accept: application/json
If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT

```

Meaning: the client asks the origin server whether the **current representation has changed after that time**. `If-Modified-Since` is an appropriate condition for `GET` or `HEAD`. It does not mean the client is scheduling a download for 09:00, nor does it ask the server to return data created specifically at 09:00.

### 4.2. Unmodified case: 304 Not Modified

```http
HTTP/1.1 304 Not Modified
Date: Tue, 10 Nov 2026 09:06:00 GMT
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Cache-Control: max-age=60

```

A `304` response **has no response body**. The client/cache can reuse the **appropriate stored representation** after updating metadata per caching rules.

Note three things:

1. **Status `304` does not mean a 0-byte JSON body.** It means the server is not resending representation content in the revalidation response.
2. `Last-Modified` in the response is **metadata**, not a line of data after the headers.
3. A `304` is only useful for reusing content when the recipient has an **appropriate stored copy**. Without a stored copy, you must not parse a `304` response as `[]`, `{}`, or `null`.

### 4.3. Modified case: receiving a new representation

Suppose the document was modified at `09:04:00 GMT`. The server can return:

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:06:00 GMT
Last-Modified: Tue, 10 Nov 2026 09:04:00 GMT
Content-Type: application/json
Content-Length: 19

{"title":"HTTP v2"}
```

The body bytes `{"title":"HTTP v2"}` are **19 ASCII bytes**. The server sends the new representation data, and the client updates its stored body and timestamp validator if caching policy permits.

**Reading rule:** The `If-Modified-Since` condition means "modified **after** the sent timestamp"—**not** "modified after or equal to the timestamp." When the last modification time equals the request timestamp, the normal case is **not modified since that time**.

### 4.4. Exchange timeline

```mermaid
sequenceDiagram
    participant C as Client/Cache
    participant S as Origin server
    C->>S: GET /guides/http
    S-->>C: 200 + Last-Modified 09:00 + JSON
    Note over C: Keep body and validator if cacheable
    C->>S: GET + If-Modified-Since 09:00
    alt Representation unchanged
        S-->>C: 304 + metadata, no content
        Note over C: Reuse appropriate stored copy
    else Representation changed
        S-->>C: 200 + new Last-Modified + new content
    end
```

## 5. Why can Last-Modified miss a change?

In practice, **a single second can contain many update transactions**. Consider a document modified a second time just 200 milliseconds after the first:

```text
09:00:00.200  Server saves {"title":"HTTP"}
09:00:00.400  Client calls GET and receives Last-Modified: 09:00:00 GMT
09:00:00.800  Server saves {"title":"HTTP v2"}
09:00:01.100  Client calls GET + If-Modified-Since: 09:00:00 GMT
```

If the server uses **only that one-second-resolution timestamp** as its sole indicator and both versions carry `09:00:00 GMT`, the system risks treating the new version as "unchanged" even though the content differs. This illustrates why a time-based validator can be **weaker than a validator based on actual data versions**.

Common causes:

- **One-second resolution:** multiple changes within a second are not distinguished in HTTP-date.
- **Storage resolution:** filesystem or database metadata may be coarser or rounded.
- **Distributed clocks:** two nodes generating responses and writing data may record different times.
- **Updates without metadata updates:** data changes while Last-Modified is not updated in sync or at all.
- **Multiple representations:** JSON, HTML, different languages, or content codings can have different modification lifecycles.

**Practical conclusion:** Do not use `Last-Modified` as an "absolute version number" to protect high-frequency write operations. When accurate detection of concurrent updates is needed, prefer a properly origin-managed **strong ETag** or an appropriate versioning/transaction mechanism.

## 6. Is Last-Modified always a weak validator?

**You cannot assume every Last-Modified is strong enough to prove two representations have identical bytes.** Under RFC 9110, a timestamp used as a validator is **generally considered weak unless there is evidence to treat it as strong**. However, under certain specific conditions, Last-Modified **can be considered a strong validator**.

Examples of relevant evidence include:

1. **The origin server knows for certain** that the representation could not have changed twice within the second in question, based on its own state management.
2. **The client/cache has additional reliable timing information** per RFC conditions, such as the `Last-Modified` time being **at least 60 seconds earlier than `Date`** in standard circumstances where strength inference is permitted.

This **60-second** threshold is a standard heuristic rule under appropriate circumstances, **not** a claim that any timestamp older than 60 seconds is guaranteed safe. You must consider the **specific relationship between the validator, Date, the stored representation, and the role of the comparing party**.

| Statement | True or false? | Explanation |
| --- | --- | --- |
| "Last-Modified is always accurate to milliseconds" | **False** | HTTP-date has one-second resolution |
| "Last-Modified is always a strong validator" | **False** | Evidence meeting strong criteria is required |
| "Last-Modified can never be strong" | **False** | RFC allows strong inference in specific cases |
| "A timestamp older than 60 seconds guarantees all race conditions are gone" | **False** | Does not replace concurrent update control |
| "Strong ETag is more useful for updates needing precise version control" | **Generally true** | Strong ETag comparison binds a specific representation |

Do not manufacture a strong validator by adding `W/`, removing `W/`, or editing dates on the client. Strength is determined by the **semantics and trustworthiness of the validator**, not by a formatting trick.

## 7. If-Unmodified-Since: checking before writing

The Last-Modified timestamp is also used in requests to **execute the method only if the representation has not been modified after a known time**. This is the purpose of `If-Unmodified-Since`.

### 7.1. Example: editing based on a stale version

The client previously received:

```http
HTTP/1.1 200 OK
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 16

{"title":"HTTP"}
```

The client edits and sends:

```http
PUT /guides/http HTTP/1.1
Host: docs.example.test
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 19

{"title":"HTTP v2"}
```

Meaning of `If-Unmodified-Since`: *"Perform this operation only if the representation has no modifications after the time I already know."*

If the server sees the representation was updated at `09:04:00 GMT`, the condition fails and the server typically returns:

```http
HTTP/1.1 412 Precondition Failed
Content-Length: 0

```

**`412`** indicates a precondition failed; it does not mean the server did not understand JSON, nor is it `404` or a connection error. The server does not perform the write that violated the condition, except in special cases specified by HTTP for requests whose effect has already been applied.

### 7.2. Why can If-Unmodified-Since still fail to prevent every lost update?

If two clients both rely on the timestamp `09:00:00 GMT` and writes occur within the **same second**, both can pass the time comparison even while working on different states, unless the server has a stronger checking mechanism.

In real application systems, **checking the condition and updating data** must also be executed **consistently/atomically** at the storage layer. If the server checks the timestamp, another transaction writes, and then the first request writes, a **lost update** can still happen. HTTP defines precondition semantics rather than executing database transactions on your behalf.

### 7.3. Choosing If-Match with a strong ETag when higher accuracy is needed

For frequently updated APIs, a useful flow is:

```text
GET /guides/http
-> 200 OK
   ETag: "guide-v8"

PUT /guides/http
If-Match: "guide-v8"
-> 204 No Content (if condition matches and update succeeds)
-> 412 Precondition Failed (if condition does not match)
```

`If-Match` uses **strong ETag comparison**. When properly managed by the server, it binds updates to a **specific representation version**, rather than only a one-second-resolution date.

**Note:** `If-Unmodified-Since` has a useful role when no suitable ETag is available; it is not a field to discard completely. Choose the mechanism based on your application's **data precision requirements and overwrite risk**.

## 8. Precedence order when both ETag and Last-Modified exist

A request can intentionally or unintentionally send both an ETag condition and a date condition. The server must follow HTTP's **precondition evaluation order**, rather than arbitrarily picking whichever condition is easier to process.

| Field pair in request | Key precedence rule |
| --- | --- |
| `If-None-Match` with `If-Modified-Since` | **Prioritize `If-None-Match`**; ignore `If-Modified-Since` |
| `If-Match` with `If-Unmodified-Since` | **Prioritize `If-Match`**; ignore `If-Unmodified-Since` |
| `If-Range` with `Range` | Apply specialized rules for byte-range validity and validator |

### 8.1. Example: GET with both fields

```http
GET /guides/http HTTP/1.1
Host: docs.example.test
If-None-Match: "guide-v8"
If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT

```

If the server currently has ETag `"guide-v9"` while the system's Last-Modified timestamp has not yet reflected the change accurately, **you must not use the date comparison result in place of the ETag**: `If-Modified-Since` is ignored, and `If-None-Match` is the condition to evaluate. This is a major reason to prefer ETags when the origin supports both validators.

### 8.2. Example: PUT with both fields

```http
PUT /guides/http HTTP/1.1
Host: docs.example.test
If-Match: "guide-v8"
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 19

{"title":"HTTP v2"}
```

In this case, `If-Match` governs the ETag check under applicable rules. `If-Unmodified-Since` is ignored when `If-Match` is present, rather than performing two independent comparisons and arbitrarily picking a result.

Note that the evaluation order also depends on **what the request's outcome would be without conditions** and other processing steps per RFC 9110. Sending a precondition does not grant access if authentication or authorization is missing.

## 9. Last-Modified, cache freshness, and Date: three different concepts

Validators often appear alongside cache fields, yet **last modification time is not synonymous with how long a copy may be stored or reused**.

| Field | Primary role | Question |
| --- | --- | --- |
| `Last-Modified` | Validator and representation metadata | "When was the representation last modified?" |
| `Date` | Message generation time | "When was the response created?" |
| `Cache-Control: max-age=60` | Freshness directive | "When can the cached copy still be fresh per rules?" |
| `Age` | Estimated age of the response in cache | "How old is the stored copy per cache calculation?" |
| `Expires` | Freshness expiration time via absolute date | "Per expiration metadata, when does the response become stale?" |
| `ETag` | Entity-tag validator | "Does the current representation match the known tag?" |

### 9.1. Cache is still fresh: no need to ask origin every time

If a cache holds a valid response with `Cache-Control: max-age=60` and its freshness lifetime has not expired under HTTP caching rules, it **can reuse the response without sending a conditional request**. Thus, not seeing `304` on the client does not mean `Last-Modified` was wrongly ignored.

### 9.2. Cache is stale: revalidation

When revalidation is needed, the cache can send `If-None-Match` or `If-Modified-Since` based on the stored validator. If the condition holds, `304` avoids retransmitting representation data. If the content changed, origin can return `200` with a new body.

In some cases **without explicit freshness**, RFC 9111 allows caches to compute **heuristic freshness** from metadata, including `Last-Modified`. This is a **conditional estimation policy**, not a rule saying "if Last-Modified was 5 minutes ago, the cache is always fresh for 5 minutes."

### 9.3. Vary and selected representations

```http
HTTP/1.1 200 OK
Content-Type: text/html
Content-Language: vi
Vary: Accept-Language
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
```

This block **illustrates response headers only**, not a complete response with a body. `Vary: Accept-Language` tells caches which request fields affect selecting an appropriate stored copy. A URI with Vietnamese and English versions **does not necessarily share the same modification time or representation data**. Do not take the `Last-Modified` of one arbitrary variant and assume all variants are unchanged.

## 10. Last-Modified and byte ranges: be careful with If-Range

A client downloading a large file may want to resume downloading just the missing bytes. HTTP supports `Range` and `If-Range` to avoid stitching pieces of **two different representation versions**.

For example, the full representation is `HelloWorld` (**10 ASCII bytes**), and the client has a partial copy and wants the first 5 bytes:

```http
GET /files/sample.txt HTTP/1.1
Host: files.example.test
Range: bytes=0-4
If-Range: Tue, 10 Nov 2026 09:00:00 GMT

```

Suppose the date in `If-Range` **qualifies as a strong validator** per RFC and the representation has not changed. The server can return:

```http
HTTP/1.1 206 Partial Content
Content-Type: text/plain
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Content-Range: bytes 0-4/10
Content-Length: 5

Hello
```

`Content-Range` indicates the response sends bytes 0 through 4 of the 10-byte representation; `Content-Length: 5` is the byte count of the current response body.

**Critical constraint:** A client **must not generate `If-Range` with a weak HTTP-date**. If there is no basis for treating that date as a strong validator, use an appropriate **strong ETag** in `If-Range` or re-download the full representation safely. For ETag-form `If-Range`, weak ETags (`W/"..."`) must likewise not be used.

If `If-Range` does not match, the server ignores `Range` and processes `GET` as a full retrieval request; the response is typically `200 OK` with the new representation, **not `412` solely because `If-Range` mismatched**.

## 11. HTTP/1.1, HTTP/2, and HTTP/3: date semantics do not change

`Last-Modified`, `If-Modified-Since`, and `If-Unmodified-Since` belong to **shared HTTP semantics** under RFC 9110. They do not depend on whether requests/responses are serialized as text or frames:

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method/status | Request line and status line | Pseudo-headers such as `:method`, `:status` | Similar pseudo-headers |
| `Last-Modified` | Field line in header section, terminated with CRLF | `last-modified` field in HEADERS block (HPACK) | `last-modified` field in HEADERS block (QPACK) |
| `If-Modified-Since` | Request field line | Request HEADERS | Request HEADERS |
| `304` response | No message body | No response content | No response content |
| Body for `200` | Per HTTP/1.1 framing | DATA frames on stream | DATA frames on QUIC stream |
| HTTP-date resolution | **Seconds** | **Seconds** | **Seconds** |

HTTP/1.1 uses `CRLF`, `Content-Length`, or transfer codings like chunked when applicable; HTTP/2 and HTTP/3 use frames and streams. **Changing protocol version does not automatically increase `Last-Modified` precision to milliseconds.**

When a CDN, reverse proxy, or gateway is involved, the HTTP version at each hop may differ. Compare the HTTP fields and statuses **actually transmitted across each hop**, along with intermediary cache behavior, rather than assuming every issue is caused by HTTP/2 or QUIC.

## 12. Practice with curl and Java HttpClient

The addresses below are an **illustrative environment**. Commands only run if you have a test API at `localhost:8080` with matching data and behavior.

### 12.1. Inspecting and revalidating with curl

```bash
# 1. Fetch response and inspect Last-Modified, Date, ETag
curl --http1.1 -i -v http://localhost:8080/guides/http

# 2. Conditional GET using the exact HTTP-date provided by the server
curl --http1.1 -i \
  -H 'If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT' \
  http://localhost:8080/guides/http

# 3. Conditional PUT - only run against test data
curl --http1.1 -i -X PUT \
  -H 'If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT' \
  -H 'Content-Type: application/json' \
  --data-binary '{"title":"HTTP v2"}' \
  http://localhost:8080/guides/http
```

- `-i` displays response headers; `-v` adds request/response trace logs; `--http1.1` requests HTTP/1.1.
- If the current version has not changed, the second example can return `304`. If it has changed, it can return `200` with the new representation.
- The third example has a **19-ASCII-byte** JSON body and can return `412` if the precondition fails.
- On Windows PowerShell, invoke `curl.exe` and adjust quoting for your actual shell.

Do not replace the HTTP-date with your machine's current clock to "test harder"; take the timestamp provided by the origin. When sharing traces, strip `Authorization`, cookies, tokens, and sensitive data.

### 12.2. Java 11+: reusing the exact Last-Modified value

The Java HttpClient example uses an initial `GET` to retrieve the time validator, then sends a conditional `GET`. The program does not assume the server is required to return `Last-Modified`.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class LastModifiedExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient(); // Java 11+
        URI uri = URI.create("http://localhost:8080/guides/http");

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

        String lastModified = first.headers()
                .firstValue("Last-Modified")
                .orElse(null);
        if (lastModified == null) {
            System.out.println("Server did not provide Last-Modified.");
            return;
        }

        // Keep exact HTTP-date from server, do not replace with client clock.
        HttpRequest conditionalRequest = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .header("If-Modified-Since", lastModified)
                .GET()
                .build();
        HttpResponse<String> result = client.send(
                conditionalRequest,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (result.statusCode() == 304) {
            // Demo has no real cache: do not parse body as JSON.
            System.out.println("No new body. Use the appropriate stored copy.");
        } else if (result.statusCode() == 200) {
            System.out.println("Received representation: " + result.body());
        } else {
            System.out.println("HTTP " + result.statusCode());
        }
    }
}
```

**Limitations of the example:** The program only illustrates fields and statuses and **does not implement a complete HTTP cache**. To handle `304` in a real application, the client must hold the corresponding stored representation, respect `Cache-Control`, `Vary`, and metadata, and never read `304` as a new JSON document.

### 12.3. Separating condition errors from transport errors

| Observation | Scope to check |
| --- | --- |
| `304` with no JSON body | Conditional GET/cache semantics — normal when appropriate |
| `412` on `PUT` | Precondition failed; must reload/resolve conflict |
| `200` despite client sending `If-Modified-Since` | Representation may have changed, condition was validly ignored, or server handled it differently per context |
| Client sees `Last-Modified` jump backward/unexpectedly | Metadata, clock skew, origin implementation, proxies/caches |
| JSON is missing bytes compared to `Content-Length` | Framing or connection error, **not** an HTTP-date precision bug |
| Response is reset on HTTP/2/3 | Stream/transport issue; do not assume the validator changed |

## 13. Design mistakes to avoid

| Mistake | Potential consequence | Right approach |
| --- | --- | --- |
| Using `Last-Modified` as a per-write incrementing version | Two edits within one second can share the same timestamp | Use strong ETag/version concurrency control when needed |
| Generating `If-Modified-Since` from the client clock | Client clock differs from origin; request may get unexpected results | Keep the exact date issued by the server |
| Thinking `Date` is the last modification date | Misinterpreting why the server returned `304` | Distinguish Date and Last-Modified |
| Converting `09:00:00 GMT` to a non-standard local date | Request field is not a valid HTTP-date | Use IMF-fixdate with `GMT` |
| Sending both ETag and date and expecting the server to enforce both | Miscalculating the condition | Follow `If-None-Match` / `If-Match` precedence |
| Assuming every Last-Modified is strong | Downloading wrong byte ranges or missing rapid changes | Treat as strong only when grounded per RFC |
| Building `If-Range` with a weak timestamp | May stitch bytes from two different representations | Use a valid strong validator or download in full |
| On `304`, replacing the cache with an empty body | Loss of stored representation | Reuse the appropriate stored copy |
| Relying on `If-Unmodified-Since` without transactions | Race conditions, lost updates | Perform condition checking and writing consistently/atomically |
| Treating `Last-Modified` as a TTL | Incorrect cache freshness | Use `Cache-Control`, `Expires`, `Age`, and RFC 9111 |

**Short debugging workflow:** (1) inspect URI/method; (2) record `Last-Modified` and `Date` from the prior response; (3) confirm the request sent `If-Modified-Since` or `If-Unmodified-Since` accurately; (4) check whether higher-precedence `If-None-Match`/`If-Match` is present; (5) check selected representation, cache, and `Vary`; (6) verify status and body/framing; (7) if writing, inspect transaction and versioning mechanisms.

## 14. Self-check exercises with answers

**Question 1.** Does `Last-Modified` appear in requests or responses? What does it describe?

**Answer:** Usually a **response field**. It states the time at which the server believes the **selected representation** was last modified.

**Question 2.** Do `Date: Tue, 10 Nov 2026 09:05:00 GMT` and `Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT` contradict each other?

**Answer:** No. A message can be generated at 09:05 while the representation was last modified at 09:00.

**Question 3.** Can two writes at `09:00:00.120` and `09:00:00.780` share the same HTTP-date?

**Answer:** Yes. HTTP-date has **one-second resolution**, so the sent timestamp may not distinguish the two changes.

**Question 4.** A client sends `GET` with `If-Modified-Since` and the representation has not changed since that time. What is the typical status, and is there a body?

**Answer:** **`304 Not Modified`**, with no response content; the recipient can use the appropriate stored representation.

**Question 5.** A client sends `PUT` with `If-Unmodified-Since`, and the origin detects the representation was modified after that time. What is the typical result?

**Answer:** **`412 Precondition Failed`**; the write violating the condition is not performed under HTTP rules.

**Question 6.** If a request has both `If-None-Match` and `If-Modified-Since`, how must the server handle it?

**Answer:** **Prioritize `If-None-Match`** and ignore `If-Modified-Since` according to the precondition evaluation order.

**Question 7.** If a request has both `If-Match` and `If-Unmodified-Since`, which field takes precedence?

**Answer:** **`If-Match`**; `If-Unmodified-Since` is ignored when `If-Match` is present.

**Question 8.** Is Last-Modified always weak and never strong?

**Answer:** No. By default caution is needed because of time precision, yet under **specific conditions** the RFC permits treating a time validator as strong. Do not infer strength merely because a timestamp looks old.

**Question 9.** Is it safe to use any arbitrary HTTP-date in `If-Range` to resume byte-range downloads?

**Answer:** No. An HTTP-date in `If-Range` must satisfy **strong validator** conditions; otherwise, use an appropriate strong ETag or re-download in full.

**Question 10.** Does `Cache-Control: max-age=60` have the same meaning as `Last-Modified: ...`?

**Answer:** No. `max-age` is a **freshness** directive; `Last-Modified` is metadata/a validator about **modification time**.

**Question 11.** Why should a frequently updated API consider strong ETags rather than relying only on `If-Unmodified-Since`?

**Answer:** A strong ETag can bind a specific version more accurately, whereas HTTP-date has only one-second resolution and risks missing very closely spaced updates.

**Question 12.** Does switching from HTTP/1.1 to HTTP/3 automatically increase Last-Modified resolution?

**Answer:** No. **HTTP semantics do not change across versions**: Last-Modified still uses HTTP-date; differences lie in how HEADERS/DATA and streams are transmitted.

## Key takeaways

- `Last-Modified` is a **validator based on the modification time of the selected representation**; it differs from `Date` (message time) and `Cache-Control` (cache directives).
- HTTP-date has **one-second resolution**, so multiple updates in the same second, clock skew, or unsynchronized metadata can make time-based validators insufficiently precise.
- `If-Modified-Since` on `GET`/`HEAD` can return **`304 Not Modified` with no content** to avoid resending unchanged data.
- `If-Unmodified-Since` helps guard write operations; failed conditions typically return **`412 Precondition Failed`**, though consistent updates must still be designed at the storage layer.
- When both **ETag and date** are present, `If-None-Match` takes precedence over `If-Modified-Since`; `If-Match` takes precedence over `If-Unmodified-Since`.
- **Last-Modified is usually weak, though it may be considered strong under standard-permitted conditions.** When exact byte ranges or lost-update prevention are required, prefer a properly managed **strong ETag**.
- HTTP/1.1, HTTP/2, and HTTP/3 **preserve the same validator semantics**; header, body, and stream encodings change, while HTTP-date resolution remains one second.

### Authoritative references

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): §8.8.2 `Last-Modified` and validator strength, §13.1.3 `If-Modified-Since`, §13.1.4 `If-Unmodified-Since`, §13.2 on precondition precedence, §13.1.5 `If-Range`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): freshness, heuristic expiration, revalidation, `Age`, and `304`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): header section, CRLF, message framing, and body.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): representing HTTP fields in HEADERS and data in DATA frames/streams.
