# Combining 304 Response Metadata with Cached Content

A client previously downloaded a JSON document via `GET /manual` and kept it in a *cache*. When the document needs to be revalidated, the client sends a request with `If-None-Match` or `If-Modified-Since`. If the server determines the representation has not changed per the condition, it returns `304 Not Modified` with **HTTP fields but no response content**.

A question immediately arises: **which JSON should the application display when the new response has no body?** The answer is neither "read the body of `304`" nor "keep everything from the old copy unchanged." The recipient must **find the right stored response**, **update its metadata from the `304` response** per HTTP caching rules, and then **reuse the stored representation data** when reuse conditions are met.

That is the meaning of **combining/updating a `304` response with content already in cache**. This lesson moves from a concrete HTTP trace, through selecting and updating a stored response, to multi-ETag cases, `Vary`, freshness timing, HTTP/1.1–HTTP/3, and an illustrative Java implementation.

## 1. Distinguishing three entities before combining

| Entity | What does it contain? | Role |
| --- | --- | --- |
| **Stored response** | Status, response fields, representation body, and cache-related data | The previous `200 OK` copy that was stored |
| **Revalidation request** | Method, URI, selecting request fields, conditions such as `If-None-Match` | Asks origin whether the current representation still matches the stored copy |
| **`304 Not Modified` response** | Status `304` and appropriate response fields, **no body** | Revalidates and may update metadata of a stored response |

Example flow:

```mermaid
flowchart TD
    A["Stored response: 200, ETag v3, JSON body"] --> B["Cache needs to revalidate"]
    B --> C["GET + If-None-Match v3"]
    C --> D{"What does origin return?"}
    D -->|"304"| E["Locate the matching stored response"]
    E --> F["Update metadata per RFC 9111"]
    F --> G["Keep stored representation body"]
    D -->|"200 + new body"| H["Store/replace response if permitted"]
    G --> I["Serve data to eligible request"]
    H --> I
```

**Core principle:** A `304` response **is not a new 0-byte JSON copy**. It is a revalidation message that can supply information to **update an existing stored response**.

## 2. Running example: a cached 200 response with content

Suppose a client calls a resource at URI `https://docs.example.test/manual` and wants the Vietnamese version in JSON format.

**First request:**

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept: application/json
Accept-Language: vi

```

**First response from origin:**

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=60
Vary: Accept, Accept-Language
ETag: "manual-json-vi-v3"
Last-Modified: Tue, 10 Nov 2026 08:55:00 GMT
Content-Length: 16

{"title":"HTTP"}
```

Here, `{"title":"HTTP"}` is **16 ASCII bytes** long. `Content-Length: 16` describes the body length of this HTTP/1.1 response; the trailing newline of the code block does not count as an extra body byte.

### 2.1. What does the cache need to store?

In a simplified learning model, a cache might record:

| Stored property | Illustrative value |
| --- | --- |
| URI / method | `GET https://docs.example.test/manual` |
| Selecting request fields | `Accept: application/json`, `Accept-Language: vi` |
| Stored response status | `200 OK` |
| Content | 16 bytes `{"title":"HTTP"}` |
| Representation metadata | `Content-Type: application/json`, `Content-Language: vi` |
| Validator | `ETag: "manual-json-vi-v3"`, `Last-Modified: ...08:55:00 GMT` |
| Cache directives | `Cache-Control: public, max-age=60` |
| Response date | `Tue, 10 Nov 2026 09:00:00 GMT` |
| Variant header | `Vary: Accept, Accept-Language` |
| Additional timing info | Request/response timestamps, Age if present, data for computing age |

A real HTTP cache tracks additional state to compute **current age** and **freshness lifetime**, select the right copy, and apply the other rules of RFC 9111. Storing only `URL -> body` is **not enough**, nor is storing only `URL -> ETag`.

### 2.2. Fresh cache vs. cache needing revalidation

In the example, `max-age=60` specifies a freshness lifetime under caching rules. While the response is fresh and eligible for reuse, the cache can serve the stored copy **without asking origin**.

When revalidation is required (for instance, the copy became stale, the client forced revalidation, or a policy applies), the cache sends a conditional request. The `304` response appears during **revalidation exchanges**, not on every cache usage.

## 3. Revalidation request: asking origin about the exact representation

Suppose at 09:03:00 GMT the cache decides to validate the stored copy. The request may be:

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept: application/json
Accept-Language: vi
If-None-Match: "manual-json-vi-v3"

```

Reading the request by semantic layers:

1. `GET` continues requesting a representation of the target resource, not a new HTTP method.
2. `/manual` and `Host` identify the target URI alongside the connection's scheme context.
3. `Accept` and `Accept-Language` preserve selection of the corresponding **Vietnamese JSON representation**.
4. `If-None-Match` carries the **stored validator** to ask whether the current representation still matches.
5. This is a bodyless request in the example; the blank line ends the header section.

Because `If-None-Match` uses **weak comparison**, a matching entity tag can yield `304` on `GET`, even when the ETag is weak (`W/"..."`). Do not alter validator values or strip quotes yourself.

### 3.1. A 304 response with updated metadata

Origin determines that the selected representation still matches that ETag, and returns:

```http
HTTP/1.1 304 Not Modified
Date: Tue, 10 Nov 2026 09:03:00 GMT
Cache-Control: public, max-age=300
ETag: "manual-json-vi-v3"
Vary: Accept, Accept-Language

```

**What can be observed:**

- Status is now **`304 Not Modified`**; this is the outcome of the validation request.
- `Date` indicates the timestamp of the new response.
- `Cache-Control` is supplied again by origin with `max-age=300`; it can affect the freshness of the stored response after updating.
- `ETag` still identifies the matching selected representation.
- `Vary` continues describing the request fields affecting representation selection.
- After the blank line, **there is no body**. Origin did not resend the 16 bytes of JSON.

**The recipient cannot serve content merely by parsing this response.** It must find the matching stored response, update metadata per RFC 9111, and then use the **stored 16 bytes of JSON**.

## 4. Combining part by part: new metadata and old body

To see this clearly, compare the stored response before validation with the data after updating.

| Component | Stored copy before 304 | 304 response from origin | Stored response after combining |
| --- | --- | --- | --- |
| **Stored status** | `200 OK` | `304 Not Modified` | **Remains the stored `200` response** |
| **Date** | `09:00:00 GMT` | `09:03:00 GMT` | Updated from new metadata |
| **Cache-Control** | `public, max-age=60` | `public, max-age=300` | Updated from new field |
| **ETag** | `"manual-json-vi-v3"` | Same tag | Continues using corresponding validator |
| **Vary** | `Accept, Accept-Language` | Same value | Keep/adjust selection per new field |
| **Content-Type** | `application/json` | Absent in 304 example | **Retained from stored response** |
| **Content-Language** | `vi` | Absent in 304 example | **Retained from stored response** |
| **Last-Modified** | `08:55:00 GMT` | Absent in 304 example | **Retained from stored response** |
| **Representation body** | `{"title":"HTTP"}` | **Absent** | **Retains exact stored 16 bytes** |

### 4.1. How the stored response can be visualized

After updating, a cache can represent the **revalidated stored copy** as:

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:03:00 GMT
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=300
Vary: Accept, Accept-Language
ETag: "manual-json-vi-v3"
Last-Modified: Tue, 10 Nov 2026 08:55:00 GMT
Content-Length: 16

{"title":"HTTP"}
```

This illustrates a **stored response after its metadata has been updated**, not a `200` response resent by origin at 09:03. In reality origin sent only **`304` with no body**; the cache kept the content from the initial fetch.

### 4.2. Field replacement rules do not mean "copy every header arbitrarily"

Per RFC 9111, a cache updates stored header fields with corresponding fields from the `304` response according to stored-response update rules. In this lesson:

- A field present in `304` such as `Cache-Control` can **replace the old value** in the stored response per HTTP rules, rather than blindly concatenating `max-age=60` and `max-age=300` as two coexisting policies.
- Fields absent from `304` such as `Content-Type` can **continue to be taken from the stored response** in the example.
- **The representation body is not replaced by the empty body of `304`.**
- **Exceptions and field-specific semantics** must be applied, especially for framing, freshness, validators, and cases where `Vary` changes.

A bodyless `304` response **cannot by itself recover** content if the cache lost or could not locate a matching copy.

## 5. Mandatory step before combining: selecting the right stored response

A cache may hold **multiple stored responses for the same URI**. They may differ by `Accept`, `Accept-Language`, `Accept-Encoding`, or other factors. Hence combining is not "look up the URL and update everything."

### 5.1. Example with three variants in cache

| Stored response | Matching selection request | Validator | Body |
| --- | --- | --- | --- |
| A | `Accept: application/json`, `Accept-Language: vi` | `"manual-json-vi-v3"` | Vietnamese JSON |
| B | `Accept: application/json`, `Accept-Language: en` | `"manual-json-en-v2"` | English JSON |
| C | `Accept: text/html`, `Accept-Language: vi` | `"manual-html-vi-v7"` | Vietnamese HTML |

Suppose a `304` revalidates representation A and carries ETag `"manual-json-vi-v3"`. **You must not mistakenly update B or C** and treat those bodies as validated merely because all three share the URI `/manual`.

```mermaid
flowchart LR
    A["GET /manual + Accept JSON + lang vi"] --> B{"Select matching stored response per Vary"}
    B --> C["A: JSON vi, ETag vi-v3"]
    B --> D["B: JSON en, ETag en-v2"]
    B --> E["C: HTML vi, ETag html-v7"]
    C --> F["Revalidate If-None-Match vi-v3"]
    F --> G["304: select matching copy to update"]
    G --> H["Keep JSON vi body, update metadata"]
```

### 5.2. Role of validators when selecting which copies to update

RFC 9111 §4.3.4 sets out the rules determining **which stored responses are validated and updated by a 304**. Practical reading:

1. If the `304` contains a **strong validator**, use the strong validator to identify stored responses matching the validated representation.
2. If the `304` contains a **weak validator**, apply the stored-response selection rules appropriate to weak validators, rather than assuming every copy with a similar string is updated as if a strong validator were present.
3. If the `304` contains **no validator**, updates may occur only when stored-response selection is **unambiguous** per RFC 9111; do not arbitrarily pick one copy sharing the URL.
4. If **no valid stored response can be identified**, **do not combine** `304` metadata with an unrelated body.

This is why caches must store validator, request-selection, and timing metadata. **Multiple stored entries for one URI does not mean a single `304` validates them all.**

### 5.3. Strong and weak ETags differ

```http
ETag: "manual-json-vi-v3"
```

is syntactically a strong entity tag. Meanwhile:

```http
ETag: W/"manual-json-vi-v3"
```

is a weak entity tag. Both can be used in `If-None-Match` since that field uses **weak comparison**, yet **how a cache selects stored responses to update after `304`** must follow RFC 9111 rules, rather than being inferred solely from the request using weak comparison.

**Do not strip `W/`**, alter casing in the opaque tag, or turn an ETag into a system-wide unique resource key.

### 5.4. 304 without an ETag or without a stored response

An origin may send a valid `304` response without an ETag in appropriate contexts. However, a cache must not **combine blindly** based solely on URL name. RFC 9111 specifies rules for the no-validator case to avoid confusing distinct stored responses.

If an application kept only a `Last-Modified` date yet deleted the body from memory, then even though a request with `If-Modified-Since` can receive `304`, the application still **has no representation to display**.

**Typical solution:** Send an unconditional `GET` to retrieve the full response, or let a genuine HTTP cache handle selection and revalidation rules. Do not fabricate JSON or merge metadata from `304` into an unrelated body.

## 6. Which metadata fields need to be updated?

A `304` response may carry fields necessary for reusing a stored response. Typical examples include:

| Field | When present in 304 | Why it matters |
| --- | --- | --- |
| `Date` | Can replace the old value in stored metadata | Evaluates response age together with timing fields |
| `Cache-Control` | Updates cache directives | Affects freshness and storage/reuse conditions |
| `Expires` | Updates expiration info where applicable | Can determine when the response ceases to be fresh |
| `ETag` | Helps identify and maintain the validator | Supports subsequent validations |
| `Last-Modified` | Can continue reflecting modification time | Supports date-based conditions when appropriate |
| `Vary` | Affects stored response selection rules | Prevents serving a body with wrong language/media type/encoding |
| `Content-Location` | Representation-related metadata when provided | Do not confuse with `Location` used in redirects |
| `Age` | Response age data under cache semantics | Needed to compute freshness/age per rules; do not ignore |

**Not every `304` contains all of these fields.** When updating, evaluate which fields are present, conditions allowing updates, and cache-specific rules. A `304` response is not a copy of every header from the previous `200` response.

### 6.1. 304 and Content-Length: a trap when reading traces

Per HTTP semantics, `304` **has no response content**, even if it carries a valid `Content-Length` under special rules.

For example:

```http
HTTP/1.1 304 Not Modified
ETag: "manual-json-vi-v3"
Content-Length: 16

```

In permitted situations, `Content-Length: 16` states the content length **that the corresponding `200 OK` response would have**, not asking the client to read 16 bytes after the `304` blank line. The body on the wire for `304` remains **absent**.

Therefore:

- **Wrong:** waiting for 16 new body bytes on `304`, then treating the connection as truncated when none appear.
- **Wrong:** using `Content-Length: 0` to conclude the old representation was 0 bytes without checking semantics/status.
- **Right:** determining the body length of `304` from its **status code**; applying field and stored-response rules when updating metadata.

An old stored `200` response still holds its stored **16-byte body**. When serving content again, the newly constructed response must use framing matching the actual bytes being sent.

### 6.2. Content-Type and Content-Encoding are not the body

If `304` omits `Content-Type`, that does not mean the old representation lost its media type. The cache can retain the old metadata under the update rules.

If the previous `200` response had `Content-Encoding: gzip`, the stored body may be **gzip-applied representation data**. You must not decompress it yourself while still keeping `Content-Encoding: gzip` and the compressed `Content-Length`, as that causes metadata to mismatch the served content.

**Consistency rule:** When a cache serves a stored representation, content-describing fields must be compatible with **the exact bytes being sent**.

## 7. Freshness after 304: not simply "resetting to 0"

A `304` response can update `Cache-Control: max-age=...`, `Date`, `Expires`, or `Age`. However, a cache must not treat "just received 304" as grounds to discard all age information and grant a full new lifetime without calculation.

RFC 9111 defines how to compute **current age** and **freshness lifetime**. Participating inputs may include:

- Response `Date`.
- `Age` if present and data related to current age.
- Timestamps when the cache sent the request and received the response.
- `Cache-Control: max-age`, `s-maxage`, or `Expires` as applicable.
- Other cache rules, such as `no-cache`, `must-revalidate`, and cases eligible only for heuristic freshness.

### 7.1. Example: changing Cache-Control

Before revalidation:

```http
Cache-Control: public, max-age=60
Date: Tue, 10 Nov 2026 09:00:00 GMT
```

After `304` arrives:

```http
Cache-Control: public, max-age=300
Date: Tue, 10 Nov 2026 09:03:00 GMT
```

The cache can update the corresponding fields to determine the new freshness. **Do not** keep both `max-age=60` and `max-age=300` simultaneously as two independent values of the same directive.

### 7.2. Cache directives whose meaning must not be lost

| Directive | What to remember |
| --- | --- |
| `max-age=N` | Limits freshness by duration, computed with current age |
| `no-cache` | May be stored, but must be revalidated before reuse within the directive's scope |
| `no-store` | Prohibits storing the response per rules, not "store and check later" |
| `private` | Restricts shared caches from storing the response per directive semantics |
| `must-revalidate` | Must not serve stale copies outside permitted conditions merely to avoid network traffic |
| `Vary` | Governs which requests are allowed to share the same stored response |

**Common mistake:** Treating a `304` response as an "unconditional renewal ticket" for everything in cache. It assists only **properly validated stored responses** and does not bypass other cache constraints.

## 8. 304 is unlike empty-body 200 or 204 No Content

| Status / situation | Body in current response? | How does it combine with a stored copy? |
| --- | --- | --- |
| `304 Not Modified` | **No response content** | Validates matching stored response and updates metadata per HTTP caching |
| `200 OK`, `Content-Length: 0` | May have a **0-byte** body | This is a new `200` response; do not reuse the old `200` body |
| `200 OK`, JSON `[]` | Has **2 ASCII bytes** | Empty JSON array is new content, not `304` |
| `204 No Content` | **No content** | Returns success with no response body; do not treat as `304` revalidation |
| `206 Partial Content` | May have **part** of representation data | Apply range rules; do not merge with cache like `304` |
| `412 Precondition Failed` | May or may not | Precondition failed; not a directive to keep old body like `304` |

### 8.1. How are 304 and conditional GET related?

`304` is used for **conditional `GET` or `HEAD`**, when an appropriate condition lets the server avoid resending representation content.

Clients can use:

```http
If-None-Match: "manual-json-vi-v3"
```

or:

```http
If-Modified-Since: Tue, 10 Nov 2026 08:55:00 GMT
```

`If-None-Match` takes higher precedence than `If-Modified-Since` if both are sent. `If-None-Match` uses weak ETag comparison, while `If-Modified-Since` evaluates the condition against the modification timestamp of the selected representation.

**Neither guarantees `304` will always occur.** If the representation changed, the condition does not apply, or the request conflicts with preconditions, the server may return another status per HTTP semantics.

## 9. Intermediate caches can serve 200 after receiving 304

Do not confuse the status of the **origin–cache exchange** with the status of the **cache–client exchange**.

Example: A client sends a plain `GET` to a reverse proxy. The proxy holds a stored response that needs revalidation. The proxy sends a conditional `GET` to the origin:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Shared cache / proxy
    participant O as Origin
    C->>P: GET /manual
    Note over P: Has stored 200 + JSON but needs revalidation
    P->>O: GET /manual + If-None-Match "v3"
    O-->>P: 304 + metadata, no body
    Note over P: Select matching stored response, update fields
    P-->>C: 200 + stored JSON body (if eligible)
```

Here, origin truly transferred only `304` and metadata, yet the client can receive **`200 OK` with a body** because the cache served the validated response. If the client **itself sends a conditional request** to the proxy, the proxy must also evaluate the client's condition and may return `304` when appropriate.

**You cannot infer from DevTools or logs of one hop that every hop saw the same status.** Clearly identify **who sent the request, who sent the response, and where the cache sits**.

## 10. Safe processing workflow when receiving 304

A readable algorithm for cache design:

```text
1. Receive 304 from origin for conditional GET/HEAD.
2. Identify request context and candidate stored responses.
3. Select validated stored response per RFC 9111 validator rules.
4. If no valid stored response exists: DO NOT merge with an arbitrary body.
5. If found: update response header fields per RFC 9111 rules.
6. DO NOT replace representation body with the empty body of 304.
7. Recompute Age, freshness, and check Vary/storage and reuse conditions.
8. Fulfill client request with appropriate status, fields, and content.
```

### 10.1. Short pseudocode

```text
stored = findMatchingStoredResponse(
    request.uri, request.method, request.selectionFields, response304
)

if stored == null:
    doNotCombine304WithArbitraryBody()
    fetchFullRepresentationIfNeeded()
else:
    updatedHeaders = updateStoredHeadersPerRFC9111(
        stored.headers, response304.headers
    )
    updated = StoredResponse(
        status = stored.status,
        headers = updatedHeaders,
        body = stored.body,
        cacheTiming = recomputeTiming(...)
    )
    serveIfEligible(updated, clientRequest)
```

**Pseudocode is not a complete standard cache algorithm.** The functions represent many RFC 9111 rules, including stored response selection, age/freshness, field combination, and other cache conditions.

### 10.2. Key details to watch in real applications

- **Distinguish URL from selected representation:** do not merge `vi` and `en` copies.
- **Do not replace the body:** `304` provides no new content.
- **Do not invert Content-Encoding:** a gzip body must stay paired with metadata describing those exact stored bytes.
- **Do not treat ETag as authentication:** access rights must still be checked by security controls.
- **Do not bypass cache directives:** if `no-store` or another restriction forbids storage/reuse, do not try to "merge temporarily."
- **Do not reuse incomplete copies:** a truncated `200` response missing body bytes does not magically become a complete representation just because `304` arrived.

## 11. Java 11+ example: keeping the body, updating metadata from 304

The example below is a **demo with a single URI and a single variant**: `GET` fetches JSON, stores the body and a few fields, then sends revalidation using ETag. When the server returns `304`, the program **does not overwrite `body`** and only updates the displayed metadata.

The code **does not implement a full RFC 9111 HTTP cache** (no `Vary` selection, Age, full validator handling, authorization, concurrency, or storage policies).

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class Merge304Example {

    static final class Stored {
        final byte[] body;
        String etag;
        String date;
        String cacheControl;
        String contentType;

        Stored(HttpResponse<byte[]> response) {
            this.body = response.body().clone();
            this.etag = response.headers().firstValue("ETag").orElse(null);
            this.date = response.headers().firstValue("Date").orElse(null);
            this.cacheControl = response.headers()
                    .firstValue("Cache-Control").orElse(null);
            this.contentType = response.headers()
                    .firstValue("Content-Type").orElse(null);
        }

        void mergeForDemonstration(HttpResponse<byte[]> response304) {
            if (response304.statusCode() != 304) {
                throw new IllegalArgumentException("Not a 304");
            }

            // Only update fields actually present in 304.
            // DO NOT assign body = response304.body()!
            response304.headers().firstValue("Date")
                    .ifPresent(value -> date = value);
            response304.headers().firstValue("Cache-Control")
                    .ifPresent(value -> cacheControl = value);
            response304.headers().firstValue("ETag")
                    .ifPresent(value -> etag = value);
            response304.headers().firstValue("Content-Type")
                    .ifPresent(value -> contentType = value);
        }
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient(); // Java 11+
        URI uri = URI.create("http://localhost:8080/manual");

        HttpRequest initialRequest = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .header("Accept-Language", "vi")
                .GET()
                .build();

        HttpResponse<byte[]> initial = client.send(
                initialRequest, HttpResponse.BodyHandlers.ofByteArray());
        if (initial.statusCode() != 200) {
            System.out.println("HTTP " + initial.statusCode());
            return;
        }

        Stored stored = new Stored(initial);
        if (stored.etag == null) {
            System.out.println("Server did not provide an ETag.");
            return;
        }

        HttpRequest conditionalRequest = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .header("Accept-Language", "vi")
                .header("If-None-Match", stored.etag)
                .GET()
                .build();
        HttpResponse<byte[]> checked = client.send(
                conditionalRequest, HttpResponse.BodyHandlers.ofByteArray());

        if (checked.statusCode() == 304) {
            // Demo assumes ETag uniquely selects the single stored response.
            stored.mergeForDemonstration(checked);
            System.out.println("Updated Date: " + stored.date);
            System.out.println("Cache-Control: " + stored.cacheControl);
            System.out.println("Stored body: "
                    + new String(stored.body, StandardCharsets.UTF_8));
        } else if (checked.statusCode() == 200) {
            stored = new Stored(checked);
            System.out.println("New body: "
                    + new String(stored.body, StandardCharsets.UTF_8));
        } else {
            System.out.println("HTTP " + checked.statusCode());
        }
    }
}
```

**Important academic limitation:** `mergeForDemonstration` illustrates only the principle of **new fields updating, old body preserved**. It does not fully verify that the 304 matches the stored response, does not handle all field values/multiple values, `Vary`, age/freshness, `private`/`no-store` classification, or the detailed update rules in RFC 9111. Do not use this class as a production HTTP cache.

## 12. Hands-on observation with curl

Requires a test origin supporting `ETag` and revalidation at `http://localhost:8080/manual`. Example:

```bash
# Initial GET to observe ETag, body, and Cache-Control
curl --http1.1 -i -v \
  -H 'Accept: application/json' \
  -H 'Accept-Language: vi' \
  http://localhost:8080/manual

# Revalidate using the actual ETag sent by the server
curl --http1.1 -i -v \
  -H 'Accept: application/json' \
  -H 'Accept-Language: vi' \
  -H 'If-None-Match: "manual-json-vi-v3"' \
  http://localhost:8080/manual
```

When reading the output:

1. The first call can return `200`, fields, and the JSON body.
2. The second call can return `304` **with no body** if the corresponding ETag still matches.
3. Use `curl -i` to see response headers and `-v` to inspect the request.
4. You must replace the example ETag with the value actually provided by the server; do not invent an ETag and expect `304`.
5. These two commands **do not create a cache for your application by themselves**; to see metadata/body combination in action, you need an HTTP cache or demonstration code that retains stored responses.

If running on PowerShell, use `curl.exe` and adjust quoting for the shell. For traces containing cookies, `Authorization`, or tokens, redact sensitive details before sharing.

## 13. Same semantics across HTTP/1.1, HTTP/2, and HTTP/3

| Component | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| `GET` request | Request line `GET /manual HTTP/1.1` | `:method: GET` and pseudo-headers | Similar pseudo-headers |
| Validator | `If-None-Match: ...` line with CRLF | Field in HEADERS block, HPACK-compressed | Field in HEADERS block, QPACK-compressed |
| Response status | `HTTP/1.1 304 Not Modified` | `:status: 304` | `:status: 304` |
| 304 response content | **None** | **None** | **None** |
| Stored response content | Body bytes per HTTP/1.1 framing | DATA frames when 200 was sent | DATA frames on QUIC stream when 200 was sent |
| Cache merge | Semantics per RFC 9111 | **Unchanged** | **Unchanged** |

HTTP/1.1 uses `CRLF` lines, `Content-Length`, or transfer codings like chunked where applicable. HTTP/2 and HTTP/3 use HEADERS/DATA frames and streams instead of HTTP/1.1 raw text structure. **You must not assume an HTTP/2/3 `304` response had content merely because a stream just closed.**

When a CDN/proxy translates HTTP/3 from the client into HTTP/2 or HTTP/1.1 toward the origin, a cache may sit at an intermediate hop. Therefore, a `304` status and a `200` response with body from cache can be observed on different hops.

## 14. Common pitfalls when combining 304 and stored responses

| Symptom | Common mistake | Right fix |
| --- | --- | --- |
| Application displays blank after 304 | Replacing stored body with 304's body | **Preserve representation data** from valid stored response |
| Cache keeps `max-age=60` despite 304 having `max-age=300` | Not updating stored metadata | Apply header field update rules |
| Cache keeps both `max-age` values | Concatenating old/new fields indiscriminately | Replace field values properly per standard |
| English JSON appears after revalidating Vietnamese copy | Selecting stored response by URL alone | Check `Vary` and selected representation |
| Returning 200 from cache with no body | Storing only ETag without representation | Fetch full response or use proper HTTP cache |
| Receiving 304 with `Content-Length: 16` and waiting for 16 bytes | Misreading body length of 304 | Status 304 mandates **no content** |
| Client receives 200 even though proxy got 304 | Confusing two HTTP hops | Proxy can serve the validated stored 200 |
| Cache reuses old response despite `no-store` | Ignoring cache restrictions | Obey cache directives |
| 304 lacks validator while multiple stored copies exist | Merging blindly with the "latest" copy | Apply RFC 9111 stored response matching rules |
| Serving gzip body bytes while claiming identity Content-Encoding | Metadata mismatches stored data | Keep representation metadata and body consistent |
| Assuming receiving 304 sets Age = 0 | Ignoring HTTP cache age calculations | Compute freshness/age per RFC 9111 |
| Truncated stored 200 still served after 304 | Treating 304 as a "fix" for missing bytes | Does not replace message completeness checks |

**Diagnostic checklist:** (1) inspect request URI/method and selecting fields; (2) check ETag/Last-Modified from stored response; (3) determine whether `304` came from origin or cache; (4) select the exact stored response; (5) check which metadata fields update; (6) confirm old body is preserved; (7) recompute freshness and check cache restrictions; (8) verify actual status and content served to client.

## 15. Self-check exercises with answers

**Question 1.** Why does `304 Not Modified` carry no JSON body, yet the application can still display JSON?

**Answer:** Because the client/cache **already stored the representation body** from a prior response. `304` validates that copy and can update metadata; application content comes from the **appropriate stored response**.

**Question 2.** A cache holds a `200` with `Content-Length: 16` and body `{"title":"HTTP"}`. `304` returns only new `Date` and `Cache-Control`. What is the body after combining?

**Answer:** Still the **16 bytes** `{"title":"HTTP"}`; update appropriate metadata, **do not delete the body**.

**Question 3.** Stored response has `Cache-Control: max-age=60`, and the `304` response has `max-age=300`. Should the cache keep both directives at once?

**Answer:** **No.** The cache must update stored header fields per RFC 9111; do not blindly concatenate two `max-age` values into one policy.

**Question 4.** There are two variants of `/manual`: Vietnamese JSON and English HTML. `304` validates the Vietnamese JSON ETag. Can the English HTML copy be updated from the same `304`?

**Answer:** **Not automatically.** Caches must select stored responses according to validators and selection rules, including `Vary`; do not merge solely based on identical URIs.

**Question 5.** If `304` has `Content-Length: 16`, how many extra bytes of response body must be read?

**Answer:** **0 bytes.** That field in a `304`, when allowed, describes the length of the corresponding `200 GET` response, not the current body.

**Question 6.** A client keeps the ETag yet deleted the body. Origin returns `304`. Can the client recover the JSON from `304`?

**Answer:** No. You need an appropriate stored response with content or must send an unconditional `GET` to retrieve the full representation.

**Question 7.** A `304` response has a new `Date`. Can you automatically set Age = 0 on all stored responses?

**Answer:** No. Current age and freshness must be computed per HTTP caching rules; receiving `304` is no reason to ignore Age or other timing data.

**Question 8.** A client sends a normal `GET` to a proxy; the proxy revalidates with origin and receives `304`. What status can the client receive?

**Answer:** It can receive **`200 OK` with cached content** after the proxy combines metadata; the client does not necessarily see `304` from the proxy–origin hop.

**Question 9.** How does `Vary: Accept-Language` affect combining metadata?

**Answer:** It helps determine which requests match a stored response. A cache must not serve the English copy to a Vietnamese request if selection conditions are not met.

**Question 10.** `304` has strong ETag `"v3"`, while the cache only has a copy tagged `"v4"`. Can metadata be combined into the `v4` copy?

**Answer:** **No.** Without a stored response properly identified by a matching validator, you must not update an arbitrary body.

**Question 11.** Can `304` change `Content-Type` or `Vary` of a stored response?

**Answer:** Header fields may be updated per HTTP caching rules when `304` carries new values; however, consistency with the **stored representation body** and response selection conditions must be preserved.

**Question 12.** Should `200` with a 0-byte body be treated like `304` with no body?

**Answer:** No. `200` is a normal response (which may have 0-length content); `304` validates a stored representation and **has no response content**.

**Question 13.** If the stored body is gzipped and the cache serves that body, may it drop `Content-Encoding: gzip` without decompressing?

**Answer:** No. Metadata must correspond to the **representation bytes being served**. To change encoding, you must transform both content and metadata properly.

**Question 14.** Is ETag comparison in `If-None-Match` always strong comparison?

**Answer:** No. `If-None-Match` uses **weak comparison**. Yet **selecting stored responses to update after `304`** must still follow the RFC 9111 algorithm, rather than merging simply by matching URLs.

## Key takeaways

- A **`304 Not Modified` response has no body**. Reusing content relies on an **appropriate stored response** already present in the cache.
- Combining 304 involves **two distinct tasks**: **selecting the right stored response** and **updating metadata** per RFC 9111, while **preserving the stored representation body**.
- Response fields like `Date`, `Cache-Control`, `ETag`, and `Vary` can affect freshness, validators, or stored response reusability; do not concatenate fields arbitrarily.
- **`Content-Length` in 304 does not mean 304 sends a body**. Do not replace the old body with an empty string, and do not serve a body from a different variant.
- **`Vary`, selected representation, Age, and cache directives** must still be evaluated after revalidation. `304` does not make every cached copy fresh automatically.
- A proxy can receive **`304` from origin** while sending **`200` with stored body** to the client; distinguish HTTP hops when analyzing traces.
- HTTP/1.1, HTTP/2, and HTTP/3 differ in framing, yet **304 semantics and HTTP caching rules remain unchanged**.

### Authoritative references

- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): §3 on storing/evaluating responses and updating header fields; §4.2 on freshness; §4.3 on validation, especially **§4.3.4 Updating Stored Responses upon Validation**.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `304 Not Modified`, `ETag`, `If-None-Match`, `If-Modified-Since`, and request conditions.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message framing, `Content-Length`, and response body delimitation.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): representing HTTP messages using HEADERS/DATA frames and streams.
