# Accept and Selecting the Response Data Type

## Lesson Objectives

In the HTTP request–response journey, the client does not merely request a resource via URL and method, but can also let the server know **which response data types** it can handle. This lesson focuses on the `Accept` header: how to read it, how to express priority levels, and how the server selects the response media type.

After this lesson, you will be able to:

- Explain the purpose of `Accept` and distinguish it from `Content-Type`.
- Read media types, media ranges, wildcards, parameters, and `q` weights in `Accept`.
- Determine suitable representations from available options, including `q=0` cases or multiple wildcard levels.
- Understand the server's responsibility with `200 OK`, `406 Not Acceptable`, and the `Vary: Accept` header.
- Test data type negotiation using HTTP request/response messages and `curl`.

## 1. Scenario: Same Resource, Multiple Response Data Types

A reporting system provides 2026 data at the URI:

```text
https://api.example.test/reports/2026
```

The same report can serve multiple clients:

| Client | Desired Data Type | Reason |
| --- | --- | --- |
| Web or mobile app | `application/json` | Parse into an object to render the UI |
| User opening the report in a browser | `text/html` | View a pre-rendered HTML page |
| Spreadsheet software | `text/csv` | Import row/column formatted data |

In all three cases, the **URI and logical resource can remain unchanged**. What differs is the **representation** chosen to be sent back in the HTTP response.

Client requests JSON:

```http
GET /reports/2026 HTTP/1.1
Host: api.example.test
Accept: application/json
```

The hypothetical server has JSON and returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept

{"year":2026,"orders":42}
```

Another client wants CSV:

```http
GET /reports/2026 HTTP/1.1
Host: api.example.test
Accept: text/csv
```

The server can choose a different representation:

```http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=utf-8
Vary: Accept

year,orders
2026,42
```

Both responses can carry `200 OK`, yet `Content-Type` and body differ. This selection is called **content negotiation** along the **media type** dimension, typically occurring based on the `Accept` header sent by the client.

> The `example.test` addresses and messages above are illustrative examples for a hypothetical server; they are not a live public API.

## 2. What Does `Accept` Say, and What Does `Content-Type` Say?

`Accept` is a request header describing **which media types the client can accept in the response**, and it can state preference levels among those types.

`Content-Type` describes **the media type of the content sent in the current message**. Therefore, `Content-Type` can appear in both requests and responses if the message has content.

| Location | Header | Interpretation |
| --- | --- | --- |
| Request | `Accept: application/json` | Client wants to receive the response as JSON |
| Request with body | `Content-Type: application/json` | The body the client is sending is JSON |
| Response | `Content-Type: application/json` | The body the server actually returned is JSON |

Example of a report creation operation:

```http
POST /reports HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: text/html

{"year":2026}
```

This request means:

- The client **sends up** a JSON document (`Content-Type: application/json`).
- The client wants the server to **return** HTML if the creation operation succeeds (`Accept: text/html`).

There is no contradiction: input data and output data of the same operation can use two different media types.

**Distinguishing errors:** Failing to satisfy a **response** type accepted by the client may lead to `406 Not Acceptable`; not supporting the media type of the **request body** may lead to `415 Unsupported Media Type`.

## 3. Basic Syntax of `Accept`

An `Accept` header can contain one or more **media ranges**, separated by commas:

```http
Accept: application/json, text/html;q=0.8, text/plain;q=0.5
```

Each media range specifies a range of media types the client accepts, sometimes accompanied by a **quality value** (`q`) expressing priority. Basic structure of a media type:

```text
type/subtype
```

Examples:

| Media type | Common Data Type |
| --- | --- |
| `application/json` | JSON |
| `text/html` | HTML |
| `text/plain` | Plain text |
| `text/csv` | CSV |
| `application/xml` | XML |
| `image/png` | PNG image |
| `application/problem+json` | Error description document in Problem Details format |

`application/problem+json` and `application/json` are **two different media types**; even though the contents of both can be processed as JSON, `Accept: application/json` does not automatically match `application/problem+json`.

### 3.1. Accepting One Specific Type

```http
Accept: application/json
```

The client only declares acceptance for the `application/json` media type. If the server has JSON, that choice fits. If only HTML exists, the server needs to handle it according to the application's negotiation policy (see section 6).

### 3.2. Accepting Multiple Types

```http
Accept: application/json, text/html
```

When `q` is omitted, each item has a default weight of `1`. The example above does **not** mean JSON comes first so it must always be chosen. The server can consider both equally accepted types and decide based on capability, configuration, or the endpoint's contract.

### 3.3. Wildcard: Accepting an Entire Group or Any Type

```http
Accept: text/*
```

The client accepts subtypes belonging to the `text` group, such as `text/html` and `text/plain`.

```http
Accept: */*
```

The client places no restriction on media type in the `Accept` header.

```http
Accept: application/json, text/*;q=0.5, */*;q=0.1
```

The example above prefers JSON, then allows a text group, and finally remaining media types at a low level.

**Syntax note:** Standard wildcard media ranges take the form `*/*` or `type/*`. Do not assume `application/*+json` is a standard wildcard matching every subtype with a `+json` suffix. If you need to accept multiple media types of that kind, list the supported types explicitly or use a negotiation strategy defined by the API.

## 4. The `q` Weight: Expressing Client Priority

`q` (quality value) is a number in the range **`0` to `1`**. If `q` is omitted, the default value is `1`.

```http
Accept: application/json;q=1.0, text/html;q=0.8, text/plain;q=0.3
```

Here the client prefers JSON over HTML, and HTML over plain text if other conditions fit.

| Value | Meaning for the Corresponding Media Range |
| --- | --- |
| `q=1` | Highest priority level |
| `q=0.8` | Acceptable, but lower priority than `q=1` |
| `q=0.1` | Accepted at low priority |
| `q=0` | Not acceptable for that media range, after applying matching rules |
| `q` omitted | Equivalent to `q=1` |

`q` is a **priority weight**, not a probability, percentage of data sent, or network quality guarantee. Under HTTP syntax, `q` uses at most **three decimal digits** (e.g., `q=0.875`); do not use `q=1.5`.

### 4.1. Example Selecting from Available Variants

Suppose an endpoint has three representations: JSON, HTML, and CSV. Request:

```http
Accept: application/json;q=0.9, text/html;q=0.6, text/csv;q=0.2
```

If the server has all three, choosing JSON is reasonable because the client rates it highest. If the server **does not have JSON** but has HTML and CSV, HTML is the more reasonable choice according to the declared priorities.

HTTP does not impose a single scoring algorithm on every server. Besides `q`, the server can also consider available variants and application policy.

### 4.2. `q=0` Is Rejection, Not Just "Less Preferred"

```http
Accept: application/json;q=0, text/html;q=1
```

The client does not accept JSON and accepts HTML. If the endpoint has HTML, the server should choose HTML according to the negotiated content.

A more important example:

```http
Accept: application/json;q=0, application/*;q=0.9
```

Here `application/json` is specifically excluded; that must not be ignored just because the broader rule `application/*` has `q=0.9`.

## 5. How Important Is Media Range Specificity?

When multiple media ranges match a single content type, the **more specific item** usually determines the priority applied to that type. An exact type is more specific than `type/*`; `type/*` is more specific than `*/*`. A media range with matching parameters can be more specific than one without parameters.

Consider the request:

```http
Accept: text/*;q=0.8, text/html;q=0.4, */*;q=0.1
```

Suppose the server has three variants:

| Variant Server Has | Most Specific Matching Media Range | Applicable `q` |
| --- | --- | --- |
| `text/html` | `text/html;q=0.4` | `0.4` |
| `text/plain` | `text/*;q=0.8` | `0.8` |
| `application/json` | `*/*;q=0.1` | `0.1` |

Because `text/html` is specified explicitly, it takes `q=0.4` **rather than** `q=0.8` from `text/*`. Considering only the client's stated preferences when the server has all options, `text/plain` is the highest-priority candidate.

This is why negotiation should not be implemented with the simplistic rule "pick the media range with the highest `q` and return any type in that range." You need to process **matching against actual representations** first.

### 5.1. Media Type Parameters

Some media types have **parameters** to express additional characteristics:

```http
Accept: text/html;level=1;q=0.9, text/html;q=0.7
```

In this illustrative example, `level=1` is a media type parameter and `q` is the negotiation weight. Not every media type defines a `level` parameter; applications must rely on valid conventions of the media types they support.

```http
Content-Type: text/html; charset=utf-8
```

In the response, `charset=utf-8` describes the character encoding of HTML. When designing an API, do not arbitrarily add parameters to `application/json` to represent versioning without a clear contract; if versioning is needed, define a stable mechanism and test compatibility.

### 5.2. What About Ties?

```http
Accept: application/json;q=1, text/html;q=1
```

Both are accepted at the same weight. The server can choose an internally preferred variant, such as JSON as the API's default. Do not assume that appearing earlier or later in the header is always the final deciding criterion.

## 6. If No Representation Fits: `406 Not Acceptable`

Suppose an endpoint only provides JSON and HTML, while the client sends:

```http
GET /reports/2026 HTTP/1.1
Host: api.example.test
Accept: application/xml
```

The server does not have XML. There are two approaches permitted by HTTP semantics:

1. **Respect the selection preference:** return `406 Not Acceptable` to report that no representation matches the stated media types.
2. **Do not apply the negotiation constraint:** choose a default representation according to server policy. Therefore, not every request with a non-matching `Accept` is required to return `406`.

An illustrative `406` response:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: text/plain; charset=utf-8

No acceptable representation is available.
```

The error body is diagnostic information; it does not prove the server satisfied the XML media type requested by the client. When designing an integration API, **specify clearly** whether an endpoint returns `406` or falls back, so clients handle it consistently.

Distinguish this from an unsupported request body:

```http
POST /reports HTTP/1.1
Host: api.example.test
Content-Type: application/xml
Accept: application/json

<report year="2026"/>
```

If the API only accepts JSON as **input**, the server may return `415 Unsupported Media Type` because of `Content-Type: application/xml`; this is a different issue from the client wanting to receive JSON via `Accept`.

### When the `Accept` Header Is Missing

```http
GET /reports/2026 HTTP/1.1
Host: api.example.test
```

If `Accept` is absent, under HTTP semantics the client declares no media type restriction via this header. The server can choose a default representation; for instance, an API returns JSON or a web page returns HTML.

It must not be inferred that "not sending `Accept`" means "the client only understands JSON." If a client **truly cannot handle** a format, it should declare that clearly with `Accept` and still inspect the actual response.

## 7. Media Type Selection Must Be Reflected in the Response

Even when the server parses `Accept` properly, the response must reflect the choice consistently:

- **Status code** indicates whether processing succeeded or not (e.g., `200`, `406`).
- **`Content-Type`** indicates the actual media type of the representation; the client uses it to choose a parser or renderer.
- **Body** must actually have syntax matching `Content-Type`.
- **`Vary`** must list `Accept` when the server selects variants for the same URI based on that request header and the response can be cached.

Example of an inconsistency bug:

```http
HTTP/1.1 200 OK
Content-Type: application/json

<html><body>Report</body></html>
```

The body is HTML while the metadata says JSON. A client trusting `Content-Type` and parsing JSON will fail. This is a response contract bug, regardless of what `Accept` the client sent earlier.

### 7.1. `Vary: Accept` Prevents Caches from Returning the Wrong Variant

A cache can store the response of `GET /reports/2026`. If request A asks for JSON and request B asks for HTML, yet the cache mistakenly reuses the JSON response for B, the client will receive the wrong data type.

When the server's selection depends on `Accept`, a cacheable response needs to announce:

```http
Vary: Accept
```

The cache must compare the `Accept` value in the new request against the request used to store the response, according to HTTP caching rules, before reusing the stored response.

`Vary` **does not automatically make every response cacheable**. Storage and reuse rules also depend on `Cache-Control`, method, status code, and related conditions. If the server also negotiates by `Accept-Language` or `Accept-Encoding`, the `Vary` value needs to additionally reflect those request headers that actually affect representation selection.

### 7.2. Media Type Negotiation Differs from Compression and Language

The three types of headers have distinct roles:

| Aspect to Select | Request Header | Descriptive Response Header |
| --- | --- | --- |
| **Data type**: JSON, HTML, CSV | `Accept` | `Content-Type` |
| **Language**: Vietnamese, English | `Accept-Language` | `Content-Language` |
| **Content coding**: gzip, Brotli | `Accept-Encoding` | `Content-Encoding` |

For example, gzip-compressed JSON still has media type `application/json`; compression does not turn it into another media type. This lesson focuses on **`Accept` and media types**, though when inspecting the full request–response journey you need to distinguish all three dimensions.

## 8. Step-by-Step Illustration with Test Examples

Suppose a server on your machine has the endpoint `http://localhost:8080/reports/2026` and supports JSON, HTML, and CSV. The commands below only work when **you are running a server with the corresponding endpoint**.

### Step 1: Request JSON

```bash
curl -i \
  -H 'Accept: application/json' \
  http://localhost:8080/reports/2026
```

Check `Content-Type: application/json` and see whether the body is valid JSON. `-i` makes `curl` display both the status line and response headers.

### Step 2: Switch to HTML, Keeping URL and Method Unchanged

```bash
curl -i \
  -H 'Accept: text/html' \
  http://localhost:8080/reports/2026
```

Compare the response with step 1: if the server supports HTML and negotiates on `Accept`, `Content-Type` and body must change accordingly.

### Step 3: State Priority Levels

```bash
curl -i \
  -H 'Accept: application/json;q=0.5, text/csv;q=0.9' \
  http://localhost:8080/reports/2026
```

When both JSON and CSV are available, CSV is the higher-priority choice from the client's perspective. If the result differs, check the server's negotiation policy.

### Step 4: Deliberately Exclude JSON

```bash
curl -i \
  -H 'Accept: application/json;q=0, text/html;q=1' \
  http://localhost:8080/reports/2026
```

Check whether the server chooses HTML or handles it according to the published contract; do not rely solely on status `200` to draw conclusions.

### Step 5: Request an Unsupported Format

```bash
curl -i \
  -H 'Accept: application/xml' \
  http://localhost:8080/reports/2026
```

If the endpoint does not have XML, observe whether the server returns `406` or applies a fallback. Record both the status code and the actual `Content-Type`, since each API can have a different policy.

### How to Record Results

| Request `Accept` | Server-Selected Media Type | Status | Result to Evaluate |
| --- | --- | --- | --- |
| `application/json` | JSON, if available | Usually `200` | Body parses as JSON |
| `text/html` | HTML, if available | Usually `200` | Body parses/renders as HTML |
| `text/csv;q=0.9, application/json;q=0.5` | Usually CSV if both exist | Usually `200` | Priorities were respected |
| `application/json;q=0, text/html;q=1` | HTML, if available | Usually `200` | Explicitly rejected JSON was not chosen |
| `application/xml` | No XML | `406` or fallback | Matches endpoint contract |

Testing should not rely solely on "what `Accept` the request sent"; conclusions must be based on **status, response headers, and body**.

## 9. Real-World Scenarios and Common Errors

### 9.1. Client Declares Too Broadly

```http
Accept: */*
```

The client actually can only parse JSON yet claims to accept every media type. If the server returns HTML, a parse error is a predictable consequence. The client should send `Accept: application/json` if that is its real constraint, and then handle the response appropriately.

### 9.2. Server Always Returns JSON Despite Negotiation Parameters

If an API decides to **only support JSON**, that is a valid design. However, the endpoint contract must be consistent: when encountering an incompatible `Accept`, the server needs clear behavior (e.g., `406` or a documented fallback) and should not pretend it selected another media type.

### 9.3. Confusing Item Order with `q`

```http
Accept: text/html;q=0.2, application/json;q=0.9
```

HTML appearing first does not make it prioritized over JSON. When priority needs to be expressed, look at `q` along with media range specificity.

### 9.4. Confusing the JSON Family with the Exact Media Type

```http
Accept: application/json
```

You cannot automatically infer that the client accepted all types ending with `+json`. An endpoint can return errors in `application/problem+json`, yet the client needs to handle it according to the contract and the media type returned by the server; do not assume all JSON-related media types match `application/json` exactly.

### 9.5. Choosing the Right Body but Forgetting `Vary`

If an endpoint uses `Accept` to choose JSON or HTML at the same URI, caches need to know about that factor. Otherwise, a later user may receive the wrong representation requested by an earlier user.

### 9.6. Believing `Accept` Controls the Request Body

This is a common confusion during API integration. `Accept` talks about the **response** media type; to know whether a request sends JSON or XML, read the request's `Content-Type`. A request can perfectly well send JSON and request HTML back.

## 10. Reinforcement Exercises with Answers

**Question 1.** The server has `application/json` and `text/html`. The client sends:

```http
Accept: text/html;q=0.3, application/json;q=0.9
```

**Answer:** JSON is given higher priority by the client. If the server has both and applies no other policy, it should choose JSON.

**Question 2.** The server has `text/html`, `text/plain`, and `application/json`. The client sends:

```http
Accept: text/*;q=0.8, text/html;q=0.2, */*;q=0.1
```

**Answer:** `text/plain` gets weight `0.8` from `text/*`; `text/html` gets `0.2` from the more specific item; JSON gets `0.1` from the wildcard. Based solely on client priority, `text/plain` is highest.

**Question 3.** The client sends:

```http
POST /items HTTP/1.1
Content-Type: application/xml
Accept: application/json

<item/>
```

The API only accepts JSON on input. **Which error code is more appropriate: `406` or `415`?**

**Answer:** `415 Unsupported Media Type` is appropriate because the **request body** media type is not supported. `Accept` does not determine the data type uploaded.

**Question 4.** `Accept` is omitted completely in a request. Is the server required to return JSON?

**Answer:** No. If the `Accept` header is absent, it does not restrict accepted media types. The server can choose a default representation.

**Question 5.** The server relies on `Accept` to return JSON or HTML, and responses can be cached. Which header needs attention?

**Answer:** `Vary: Accept` so caches distinguish requests with different `Accept` values; add other request headers to `Vary` if they also actually determine representation selection.

## Summary

- **`Accept`** lets the client express media types it can receive in the **response**.
- A **media range** can be a specific type (`application/json`), a group (`text/*`), or any type (`*/*`).
- **`q`** expresses priority, with `q=0` meaning unacceptable; media range **specificity** affects the value applied to each representation.
- The response's **`Content-Type`** indicates the format the server **actually sent**, whereas the request's `Content-Type` describes the data the client sent up.
- **`406`** relates to response representation selection; **`415`** usually relates to an unsupported request body data type.
- When the same URI can return multiple media types based on `Accept`, **`Vary: Accept`** helps caches properly evaluate response reusability.

Mastering `Accept` helps you accurately check "what did the client request, what did the server choose, and what does the response actually contain" throughout the entire HTTP client–server communication.
