# 200 OK, 201 Created, and 204 No Content: Forms of Successful Completion

When a client sends an HTTP request, the status code in the HTTP response indicates the **outcome of the request according to HTTP semantics**. Within the `2xx` success class, the three most common codes are **`200 OK`**, **`201 Created`**, and **`204 No Content`**. All three denote success, yet they answer **three different questions**:

- **`200 OK`:** The server executed the request successfully; the result may be described in the **response body**, depending on the HTTP method.
- **`201 Created`:** The request succeeded and **at least one new resource was created**; the client often needs to know the address of that resource.
- **`204 No Content`:** The request succeeded, but the server **sends no response body**; the client may read response headers if present.

Choosing the right code tells the client whether to **read returned data, record a new resource's address, or finish without parsing a body**. This is part of the HTTP request–response journey: you should place the status code alongside the **URL, method, headers, body, protocol version, caching, and connection state** to understand accurately what happened.

## 1. Recognizing the Three Success Outcomes

| Status Code | Core Meaning | New Resource Created? | May Send a Response Body? | Typical Case |
|---|---|---|---|---|
| **`200 OK`** | Request processed successfully per the method | Not necessarily | **May have one**; `HEAD` is an exception with no body | `GET` fetching JSON, `PUT` updating and returning the new object |
| **`201 Created`** | Created one or more resources | **Yes** | **May have one**, not required | `POST` creating an order, `PUT` creating at a specified URL |
| **`204 No Content`** | Request completed and no content needs to be sent | Not a dedicated signal for creation | **No** | `DELETE` succeeding, `PUT` updating without returning data |

> **Key rule:** Do not choose a status code solely based on whether the body is empty. `201` carries the meaning of **creation** even with no body; `204` carries the meaning of **completion with no content**; `200` describes general success according to the method.

### Where the Status Code Appears in the Message

In HTTP/1.1, the server sends the status line, headers, a blank line, and then the body (if that response type permits one):

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: no-store

{"id":42,"name":"HTTP fundamentals"}
```

`200` is the status code; `OK` is the *reason phrase* meant only for human readers. Clients must rely on the numeric code, not on the string `OK`. In **HTTP/2 and HTTP/3**, the status resides in the `:status` pseudo-header (for example, `:status` with value `200`); those protocols do not transmit a literal text HTTP/1.1 status line, yet **the semantics of `200`, `201`, and `204` remain unchanged**.

## 2. `200 OK`: Successful Processing, Optionally Returning a Result

`200 OK` commonly appears when a client retrieves or acts on a resource and the server **has completed the request**. However, what success means is interpreted by the HTTP method, not by the number `200` alone.

| Method | What Does `200 OK` Usually Indicate? | Response Content |
|---|---|---|
| `GET` | Server provides a representation of the requested resource | Usually has a body: JSON, HTML, image, text, etc. |
| `HEAD` | Same retrieval semantics as `GET`, but **sends no response body** | Headers describing the data that `GET` would have returned |
| `POST` | Action has been processed; the processing result is returned | May be a report, calculation result, or completed task status |
| `PUT` | Created or replaced resource state per request; when **updating an existing resource**, `200` may be used to return the result | Usually contains the latest representation or a result message |
| `DELETE` | Processed the deletion and returns a status representation | May contain details of the deletion result |

With `PUT`, if the request successfully **creates a new resource at the target URL**, you should choose `201 Created`; if it modifies an existing resource and wants to return a representation of the outcome, `200` is appropriate. With `DELETE`, `204` can also be chosen if no result details need to be sent.

### Example: `GET` Returning a List of Data

The client sends:

```http
GET /api/products?category=books HTTP/1.1
Host: api.example.test
Accept: application/json

```

The server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: private, max-age=60

[
  {"id":10,"name":"HTTP Guide"},
  {"id":11,"name":"API Design"}
]
```

Here, `200` confirms the read succeeded, while `Content-Type` indicates the body is JSON. `Cache-Control` guides caching behavior; with `private`, shared caches must not store this response, whereas a private cache may store it according to permitted policies.

**An empty list is still a valid result:** if no products match, an API typically returns `200 OK` with `[]`. This gives the client a structured list and clearly distinguishes "query succeeded with 0 items" from "response intentionally has no body."

```http
HTTP/1.1 200 OK
Content-Type: application/json

[]
```

Do not automatically return `404 Not Found` just because the result list is empty: the list endpoint still exists and the request was processed. Of course, `GET /api/products/999` for a nonexistent ID can legitimately return `404`.

### Must `200` Always Have a Body?

No. Although `200` usually carries a result representation, **`HEAD` with `200` strictly has no response body**. Some successful responses may also have 0-byte content per the API contract. Thus, never conclude "`200` always contains JSON."

Example:

```http
HEAD /api/products/10 HTTP/1.1
Host: api.example.test

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-10-v3"

```

The client receives headers but **no body**. Calling `response.json()` unconditionally after every `200` can fail when the body is empty or not JSON.

## 3. `201 Created`: Succeeded and Created New Resource(s)

`201 Created` announces that the server fulfilled the request and **created one or more new resources**. This code is most common with `POST`; it can also be the right response for `PUT` when the client specifies a URL for a resource that does not yet exist and the server creates it there.

### Example: `POST` Creating an Order

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"customerId":7,"items":[{"productId":10,"quantity":2}]}
```

The server creates order `481`:

```http
HTTP/1.1 201 Created
Location: /api/orders/481
Content-Type: application/json; charset=utf-8
ETag: "order-481-v1"
Cache-Control: no-store

{
  "id":481,
  "customerId":7,
  "status":"new",
  "totalItems":2
}
```

Breaking down each component:

1. **`201 Created`:** At least one new resource was created. This is the semantic distinction.
2. **`Location: /api/orders/481`:** The address of the newly created primary resource, which may be a relative or absolute URI; the client must resolve relative URIs against the relevant request/response URI.
3. **`Content-Type: application/json`:** Describes the media type of the returned body. `Accept` in the request expresses the format the client wishes to receive.
4. **`ETag`:** Provides a validator for the representation version; the client can use it in conditional updates if the API supports them.
5. **Response body:** May provide a representation of the resource or information describing its state and next-step paths.

The `Location` header is **not required in every `201` response**, though it should be sent when the server knows the URI of the newly created primary resource. Under HTTP semantics, `Location` in `201` identifies the primary created resource; if `Location` is absent, the request's target URI is considered the URI identifying the primary resource. In a `POST` API creating a child resource like this example, explicitly returning `Location` makes the design easier to use.

### `Location` in `201` Is Not a Redirect

In a `201` response, `Location` **identifies the new resource**. The client is not required to automatically navigate there as with `3xx` redirect responses. The client can use this path later to view, edit, or delete the resource.

Compare:

```http
HTTP/1.1 201 Created
Location: /api/orders/481

```

```http
HTTP/1.1 303 See Other
Location: /orders/481/confirmation

```

The first response says "the order has been created"; the second directs the client to another resource to view the result via `GET`/`HEAD` per `303` semantics. `Location` is present in both, yet its function **differs because the status codes differ**.

### Does `201` Require a JSON Body?

No. This is still a valid response:

```http
HTTP/1.1 201 Created
Location: /api/orders/482
Cache-Control: no-store

```

Code `201` asserts creation; the body is a design choice. In an example with no body, the client should not attempt to parse JSON. Conversely, **do not use `204` merely because the server does not want to return JSON after creating a resource**: `201` expresses creation semantics more accurately.

### When Does `PUT` Return `201` Instead of `200` or `204`?

Suppose an API lets the client choose the ID:

```http
PUT /api/settings/teams/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"notifications":true}
```

- If `/api/settings/teams/42` **did not exist**, and the server creates it successfully → **`201 Created`**.
- If the resource **already existed**, the server replaces/updates it successfully, and returns a result representation → **`200 OK`**.
- If the resource **already existed**, updates successfully, and needs no body → **`204 No Content`**.

This is a very clear case showing that the status code must reflect the **actual outcome** of the method on the resource, not merely whether the request sent JSON.

### `201 Created` vs. `202 Accepted`

Do not return `201` when you have only placed work onto a queue and **have not yet created the intended resource**. `202 Accepted` is the signal that the request **has been accepted for processing, though processing is not yet complete**. If submitting an asynchronous task immediately creates a **job resource** with its own URI, the API may use `201` to confirm that the job resource itself was created; that does not mean the final result of the job is done. The API contract must be documented clearly.

## 4. `204 No Content`: Completed, Sending No Response Body

`204 No Content` confirms that the server processed the request successfully and **no content is sent in the response body**. This is a clean choice for operations where the client only needs to know **success or failure**.

### Example: Successful Resource Deletion

```http
DELETE /api/orders/481 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>

```

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

The client understands that the deletion was carried out per the API's semantics, without needing JSON such as `{"success":true}`. If you want to return details about the deletion operation, the server can choose `200 OK` with an appropriate body; if it has only **queued the deletion request to run later**, `202 Accepted` may be appropriate.

### Example: `PUT` Updating and Returning an ETag

```http
PUT /api/profile/7 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Match: "profile-v4"

{"displayName":"An","language":"vi"}
```

```http
HTTP/1.1 204 No Content
ETag: "profile-v5"
Cache-Control: no-store

```

The server sends no body, yet **can still send useful headers**, such as the new `ETag`. The client knows the update succeeded and can save the new validator for subsequent requests. If the `If-Match` precondition no longer holds because the resource changed, the server typically returns `412 Precondition Failed` instead of `204`. **Note:** emitting an `ETag` after `PUT` must also obey HTTP validator constraints—for instance, not emitting a strong validator if the server transformed the stored representation relative to the `PUT` payload per HTTP rules.

### Body Rules for `204`

A `204` response **has no response body** and terminates immediately after the headers section. Under HTTP rules, a server **must not send `Content-Length` in a `204` response**, not even `Content-Length: 0`. Also avoid sending `Transfer-Encoding` to try to frame a body for `204`. The examples above therefore intentionally omit `Content-Length`.

Do not send:

```http
HTTP/1.1 204 No Content
Content-Type: application/json
Content-Length: 2

{}
```

The snippet above is a **bad example**: the `{}` body and `Content-Length` violate how a `204` response is framed. If you want to send `{}` or `{"ok":true}`, use a status that allows a body and carries the right semantics, such as `200`.

`204` does not mean the server has no data in its database, that the resource was deleted, or that the client must reset a form. It solely signals **no response content**. For instructing a client to reset a form after success, HTTP provides `205 Reset Content` with its own distinct meaning.

### `204` and `HEAD 200` Both Lack a Body — Are They the Same?

No:

- **`HEAD → 200`:** The client requested **only the metadata** of the resource without a body; status `200` still describes the representation that a corresponding `GET` would receive.
- **`PUT/DELETE → 204`:** The client executed **a successful action**; the server chose not to send a result representation.

What they share is that the client **must not invoke a JSON parser on a nonexistent response body**. Their business semantics, however, are different.

## 5. Choosing Codes by Method and Actual Outcome

### Decision Table for Common APIs

| Request | What Did the Server Actually Do? | Appropriate Code | Useful Body/Headers |
|---|---|---|---|
| `GET /books/42` | Successfully retrieved one book | `200 OK` | JSON with `Content-Type` |
| `GET /books?author=x` | Query succeeded, no matching books | `200 OK` | `[]`, not an error |
| `HEAD /books/42` | Checked metadata only | `200 OK` | Headers; no body |
| `POST /books` | Created a new book with a server-assigned ID | `201 Created` | `Location: /books/43` and optionally JSON |
| `POST /reports/summary` | Finished computation and returned report | `200 OK` | Report body |
| `POST /tasks` | Only queued the task | `202 Accepted` | Tracking/job status URL (if any) |
| `PUT /books/43` | Created new resource at the specified URL | `201 Created` | Optionally `Location` and representation |
| `PUT /books/43` | Replaced existing record, returned new copy | `200 OK` | Current representation |
| `PUT /books/43` | Replaced existing record, sent no data | `204 No Content` | Optionally `ETag` |
| `PATCH /books/43` | Partial update succeeded, no body needed | `204 No Content` | Optionally `ETag` |
| `DELETE /books/43` | Deleted and sent no result payload | `204 No Content` | No body |
| `DELETE /books/43` | Deleted and returned outcome details | `200 OK` | Descriptive body |

Methods and status codes are not a one-to-one mapping. For instance, **there is no rule that "`POST` always returns `201`"** : `POST` can trigger an action that creates no resource and return `200` with results, `204` if it completes with no body needed, or `202` if only accepted asynchronously. However, if the essence of the outcome is **resource creation**, `201` describes it more accurately.

### Quick Selection Flowchart

```mermaid
flowchart TD
    A[Request processed successfully] --> B{Was a new resource created?}
    B -->|Yes| C[201 Created]
    B -->|No| D{Need to return representation or result?}
    D -->|Yes| E[200 OK]
    D -->|No| F[204 No Content]
    C --> G[Location if primary resource URI is known]
    E --> H[Content-Type and body when appropriate]
    F --> I[Headers only, strictly no body]
```

This diagram only applies to **completed successful operations** distinguishing among these three codes. You must also consider the method, HTTP preconditions, asynchronous processing (`202`), partial content (`206`), and error codes whenever they fit the situation.

## 6. How Headers, Content Negotiation, and Caching Affect This

The status code indicates the **kind of outcome**; headers provide metadata for the client to handle that outcome.

| Header | Often Related To | What to Read |
|---|---|---|
| `Content-Type` | `200` or `201` with body | Whether the body is JSON, HTML, an image, or another media type |
| `Accept` (request) | `GET`, `POST`, and responses with representations | What representation type the client wants; server may perform content negotiation |
| `Location` | Especially useful with `201` | URI of the newly created primary resource; **does not turn `201` into a redirect** |
| `Content-Location` | Responses with a representation | Identifies a URI associated with the body's representation; **not synonymous with `Location`** |
| `ETag` | `200`, `201`, and `204` when applicable | Validator identifying the representation version, supporting caching/conditional sync |
| `Cache-Control` | Any response per caching rules | Controls storage, freshness, and reusability |
| `Vary` | Responses chosen based on request headers | Helps caches distinguish variants by `Accept`, `Accept-Language`, etc. |

### How Does Request `Content-Type` Differ from `Accept`?

`Content-Type: application/json` in a **request** says **the client is sending JSON**. `Accept: application/json` in a **request** says **the client wants to receive JSON if the server can provide it**. `Content-Type: application/json` in a **response** says **the actual body is JSON**. If the response is `204`, even if the request included `Accept: application/json`, the client still **has no JSON body to read**.

When a server has multiple representations of a resource, `Accept` can affect which representation is chosen; `Vary: Accept` may be needed so caches store each version properly. If no suitable representation can be supplied, `406 Not Acceptable` is a possibility, depending on server policy. Content negotiation does not alter the rule that `204` sends no body.

### Distinguishing `200` and `204` from `304 Not Modified`

`304 Not Modified` belongs to class **3xx**, not "success with no content" in the sense of `204`. With a conditional `GET`, if the ETag has not changed, the server can return `304` so the client **reuses the cached representation**. Conversely, `204` indicates a successful action that **sends no response content**; it does not ask the client to pull a body from a previously cached response.

```http
GET /api/books/42 HTTP/1.1
Host: api.example.test
If-None-Match: "book-42-v6"

```

```http
HTTP/1.1 304 Not Modified
ETag: "book-42-v6"

```

A client holding a cached `200` copy can reuse that representation under HTTP caching rules. Do not replace `304` with `204` to signify "resource unchanged."

### Can `200`, `201`, and `204` Be Cached?

**You cannot decide based on the status code alone.** `200` and `204` are codes that can be cached under *heuristic freshness* when there are no directives or rules to the contrary, yet actual storage and reuse depend on the **HTTP method**, headers, access permissions, freshness conditions, and protocol caching rules. `201` does not automatically carry the same default cacheability; cacheable cases must meet the applicable conditions.

For example, `GET` returning `200` with `Cache-Control: public, max-age=120` may be suitable for caching public data. A `204` response to `DELETE` does not thereby become a reusable response for future requests: **a `DELETE` response is not cacheable content**; a successful deletion can also invalidate related cached entries. For personal data or orders, `Cache-Control: no-store` is typically the right choice to restrict storage.

## 7. Handling Responses Correctly in a JavaScript Client

In browsers, `fetch()` normally **does not reject its Promise just because the server returns HTTP `4xx` or `5xx`**. Check `response.ok` (true for `200`–`299`) and `response.status` before deciding to read the body.

For example, updating a profile might return `200` (returning data), `201` (creating per API contract), or `204` (no body):

```js
async function saveProfile(profile) {
  const response = await fetch('/api/profiles/7', {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/json'
    },
    body: JSON.stringify(profile)
  });

  if (!response.ok) {
    throw new Error('HTTP error: ' + response.status);
  }

  const etag = response.headers.get('ETag');

  if (response.status === 204) {
    // 204 has no body: do not call response.json().
    return { status: 204, resource: null, etag };
  }

  const type = response.headers.get('Content-Type') || '';
  const raw = await response.text();
  const resource = raw && type.includes('application/json')
    ? JSON.parse(raw)
    : (raw || null);

  const location = response.headers.get('Location');
  const resourceUrl = response.status === 201 && location
    ? new URL(location, response.url).href
    : null;

  return { status: response.status, resource, resourceUrl, etag };
}
```

Notable points:

1. **Check the status before parsing the body.** `204` has no body; `201` and `200` may have a body, though not always JSON.
2. **Only parse JSON when it matches the API contract.** This example checks `Content-Type` and guards against empty strings to avoid `JSON.parse('')`. Production apps should handle malformed JSON per API conventions.
3. **Use `Location` when receiving `201`.** If the value is a relative URI, `new URL(location, response.url)` resolves it to a full URI against the response URL. In browsers, reading certain headers on cross-origin responses is also governed by CORS: the server may need `Access-Control-Expose-Headers` for JavaScript to read `Location` or `ETag`.
4. **Do not assume a rejected `fetch()` means the server returned `500`.** DNS, TLS, connection drops, CORS, or aborted requests can leave JavaScript without a readable HTTP response.

With `HEAD`, also avoid reading a body even if status is `200`. With `204`, safe approaches are showing a local success indicator, updating client state if sufficient data is already available, or proactively sending a subsequent `GET` if the UI needs to reload the record.

### When a Successful Response Is Lost in Transit

Suppose `POST /api/orders` created an order and the server sent `201 Created`, but the connection dropped before the client received the status. The client **cannot know for sure whether the operation ran**. Resending `POST` unconditionally risks creating a second order. For operations with side effects, APIs can support an **idempotency key** to prevent duplicate processing; clients should rely on the API contract and verify state rather than assuming "not seeing `201` means it wasn't created."

`PUT` has idempotent semantics at the HTTP layer, so repeating the same request aims at the same desired state; nonetheless, applications must still consider side effects and concurrency controls. A lost `204` response likewise warrants consideration before retrying.

## 8. Observing in Practice with `curl` and Developer Tools

The URLs below are illustrative only; replace them with your actual API:

```bash
# Inspect both response headers and body for GET.
curl -i -H 'Accept: application/json' \
  https://api.example.test/api/products

# Create a new resource: inspect 201, Location, and body if any.
curl -i -X POST \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -d '{"name":"HTTP Guide"}' \
  https://api.example.test/api/products

# Update a resource: may be 200 or 204 depending on the API.
curl -i -X PUT \
  -H 'Content-Type: application/json' \
  -d '{"name":"HTTP Guide v2"}' \
  https://api.example.test/api/products/10

# Delete a resource: if 204, only headers appear, no body.
curl -i -X DELETE \
  https://api.example.test/api/products/10
```

`curl -i` prints response headers; `curl -v` adds connection and request–response exchange details. To inspect only a resource's metadata, use `curl -I URL` to send `HEAD` (if supported by the server), and do not confuse it with a `GET` returning an empty body.

In the browser's **Network** tab, inspect simultaneously:

- **Request Method and Request URL:** Which resource is being accessed, created, updated, or deleted?
- **Status / Protocol:** `200`, `201`, `204`, and the HTTP version in use.
- **Response Headers:** `Location`, `ETag`, `Content-Type`, `Cache-Control`, `Vary`.
- **Response / Preview:** If there is no body, do not treat an empty preview as an error.
- **Timing / Failed requests:** If the request failed at the connection layer with no HTTP response, do not arbitrarily assign one of the `2xx` codes.

## 9. Common API Design Mistakes

| Confusing Practice | Problem | Fix |
|---|---|---|
| Returning `200` with body `{"error":"Permission denied"}` when actually denied | Clients and monitors see success even though the operation failed | Use an appropriate error code such as `401`/`403` and an explanatory body if needed |
| `POST` creates a resource but always returns `200` with no info | Hard for clients to know a resource was **created** and where it lives | Use `201` and include `Location` if the URI is known |
| Sending `201` when a task is only queued and no resource has been created yet | Client thinks the target resource was already created | Consider `202 Accepted`; if a job resource was created, document clearly which resource that is |
| `204` accompanied by JSON `{"ok":true}` | Violates `204` semantics and response framing | Remove the body or use `200` |
| `204` accompanied by `Content-Length: 0` | Does not conform to HTTP rules for `204` | Do not emit `Content-Length` in `204` |
| Client calls `response.json()` after every `2xx` | `204`/`HEAD` and empty responses cause parse errors | Check method, status, and API contract before reading the body |
| `GET` empty list returns `204` while the client always expects a JSON array | Complicates the output data contract | Consider `200 OK` with `[]` |
| Using `204` instead of `304` when ETag has not changed | Loses the meaning of reusing a cached representation | Use `304 Not Modified` for proper revalidation |

## 10. Practice Scenarios

**Scenario 1 — Creating an article:** A client sends `POST /articles`; the server saves the article with ID `51` and does not want to return JSON. Which code should it return?

**Answer:** `201 Created` with `Location: /articles/51`; the body can be empty. Do not switch to `204` just because there is no returned payload.

**Scenario 2 — Empty list:** `GET /articles?tag=unknown` succeeds with 0 articles. Choose `200 []` or `204`?

**Answer:** `200 OK` with JSON body `[]` is usually more sensible for list APIs, because it keeps the data structure consistent.

**Scenario 3 — Updating a profile:** `PUT /profiles/7` successfully updates an existing resource; the server returns no JSON but supplies a new `ETag`. What should be chosen?

**Answer:** `204 No Content` with the `ETag` header when the validator is valid; the client does not parse a body. If the server wants to return the new profile representation, use `200 OK`.

**Scenario 4 — Queued deletion:** `DELETE /exports/88` is received, but physical deletion is awaiting asynchronous processing. Should it return `204`?

**Answer:** `202 Accepted` usually reflects the situation more accurately because the work was only accepted, not finished. If the server has already completed deletion per application semantics, `204` can be appropriate.

**Scenario 5 — Empty response:** A server returns `HTTP/1.1 204 No Content`, `Content-Type: application/json`, and `Content-Length: 2`, followed by `{}`. Right or wrong?

**Answer:** Wrong. `204` must not send a body and must not contain `Content-Length`; if you want to send `{}`, use a response that permits a body per the API contract, typically `200`.

**Scenario 6 — `201` not received:** A client times out after sending `POST /orders`. Is it safe to retry immediately because no response arrived?

**Answer:** Cannot be assumed safe. The prior request may already have created the order; use an idempotency mechanism or verify state as defined by the API.

## 11. Quick Reference

| Question Before Choosing a Status | If the Answer Is… | Code to Consider |
|---|---|---|
| Did the request complete successfully? | Yes | Class `2xx`, then inspect the specific outcome |
| Did the server create a new resource? | Yes | **`201 Created`** |
| Does the client need a representation or result body? | Yes, and not a creation case | **`200 OK`** |
| Did the operation finish and need no body? | Yes, not a case for `201` | **`204 No Content`** |
| Was the request only accepted, not yet finished? | Yes | **`202 Accepted`** instead of assuming completion |
| Is the client revalidating a cached entry? | Resource unchanged and preconditions match | **`304 Not Modified`**, not `204` |

When reading HTTP logs, go from **method and URI → status code → response headers → body → client behavior**. This approach consistently distinguishes "read or processed successfully," "created a new resource," and "completed without sending content."

### References

- [RFC 9110 — HTTP Semantics, `200 OK`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.1), [`201 Created`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.2), [`204 No Content`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.5): formal semantic definitions.
- [RFC 9110 — Location](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.2) and [Content-Length](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.6): meaning of newly created resource address and framing rules.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): storage, freshness, validation, and response reuse principles.
- [MDN — Response: json()](https://developer.mozilla.org/en-US/docs/Web/API/Response/json): reading and parsing bodies when working with the Fetch API.
