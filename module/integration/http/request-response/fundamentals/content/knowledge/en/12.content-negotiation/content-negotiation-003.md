# Quality Weight `q` and How to Read Caller Preferences

## Objectives

After this lesson, you will be able to:

- Read a list of choices in the `Accept`, `Accept-Language`, and `Accept-Encoding` headers of an HTTP request.
- Explain `q` (quality value, also known as **quality/preference weight**) on a scale from `0` to `1`, including the default value when omitted.
- Distinguish between **acceptance**, **preference**, **non-acceptance**, and **wildcards**, avoiding choosing the wrong representation by merely sorting on `q`.
- Determine the impact of **match specificity** in `Accept` and understand why a single ranking algorithm cannot be applied across all headers.
- Predict reasonable outcomes, inspect actual responses, and recognize when to consult the API contract, `Content-Type`, `Content-Language`, `Content-Encoding`, `Vary`, or `406 Not Acceptable`.

This lesson belongs to the **Content Negotiation** chapter of module *INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS*: the complete process of reading requests/responses from URL, method, status, headers, and body. The focus is on **accurately reading client intent sent via `q` weights**, then observing which **representation** the server selected for the resource. The examples in this lesson use a hypothetical server and do not assume any framework's default behavior.

## 1. What Question Does `q` Answer?

The same resource `/articles/42` can be provided in HTML, JSON, Vietnamese, English, or with different compressions. A client might support multiple variants but prefer some over others.

Example:

```http
GET /articles/42 HTTP/1.1
Host: api.example.test
Accept: application/json;q=1.0, text/html;q=0.6
```

The client announces:

- `application/json`: accepted, **high priority** (`q=1.0`).
- `text/html`: also accepted, but **lower priority** (`q=0.6`).

`q` is a **relative weight** in a negotiation, not a percentage probability that the server will pick a representation. `q=0.6` does not mean 60% of requests will return HTML or that HTML has an actual quality of 60%. It also does **not force** the server to support JSON.

The server compares those preferences against its list of available representations and its own policy. In the example above, if the server has both JSON and HTML, choosing JSON is a natural decision; if it only has HTML, the server can still return HTML because the client accepted HTML.

### Four Things to Keep Separate

| Question | Answered By | Example |
| --- | --- | --- |
| Which representations **can** the client receive? | Items and matching ranges in the request header | `Accept: application/json, text/html` |
| Which option does the client **prefer**? | `q` weights and corresponding matching rules | `application/json;q=1, text/html;q=0.5` |
| Which representations **can** the server produce/return? | Implementation capability, data, and API contract | Server has JSON, lacks XML |
| Which representation **did** the server return? | Response status, metadata, and body | `Content-Type: application/json` |

**Do not infer the response type solely from `Accept`.** Read the actual response.

## 2. Syntax and Limits of `q`

In negotiation headers, an item typically has the form:

```text
<choice>;q=<weight>
```

Examples:

```http
Accept: application/json;q=0.9, text/html;q=0.4
Accept-Language: vi;q=1, en;q=0.7
Accept-Encoding: br;q=1, gzip;q=0.8
```

Choices are separated by commas; each item can include the `;q=...` parameter.

| Value | Meaning When Reading | Notes |
| --- | --- | --- |
| `q` omitted | Defaults to `q=1` for that item | `Accept: application/json` is equivalent to `application/json;q=1` in weight |
| `q=1` or `q=1.000` | Highest priority level | Does not assert the server is forced to pick it |
| `q=0.8` | Accepted, lower priority than a matching item with `q=1` in the same criterion | Not a probability |
| `q=0.001` | Still accepted, but very low priority | Clearly distinct from `q=0` |
| `q=0` | **Not acceptable** for the matching item under the header's rules | Can be used to exclude an option |
| `q=1.2` or `q=-0.1` | Invalid | Outside the `0..1` scale |
| `q=0.1234` | Non-standard syntax | HTTP limits to at most **3 digits after the decimal point** |

Valid forms under HTTP quality syntax consist of values from `0` to `1`, with at most three decimal digits; if the integer part is `1`, trailing digits can only be `0`. Examples:

```text
Valid: 0, 0.2, 0.75, 0.750, 1, 1.0, 1.000
Invalid: -0.1, 0.1234, 1.001, 2
```

Write `q` strictly according to the standard so that proxies, servers, and HTTP libraries behave predictably. Do not expect a parser to automatically fix an invalid value to the nearest valid one.

> **Note:** the period in `q=0.7` is the decimal point per HTTP syntax; do not replace it with a comma as in some natural language number conventions.

## 3. Three Headers Commonly Using `q` Weights

Although all use `q`, **each header has its own option types and matching rules**.

| Request Header | Subject of Negotiation | Typical Options | Response Header to Verify |
| --- | --- | --- | --- |
| `Accept` | Media type of the received representation | `application/json`, `text/html`, `text/*`, `*/*` | `Content-Type` |
| `Accept-Language` | Preferred content language | `vi`, `vi-VN`, `en-US`, `*` | `Content-Language` |
| `Accept-Encoding` | Decodable content coding | `br`, `gzip`, `identity`, `*` | `Content-Encoding` (if coding is used) |

Therefore, you cannot combine `Accept: application/json;q=0.9` with `Accept-Language: en;q=0.8` and assume the multiplication `0.9 × 0.8` is the standard answer. HTTP provides the semantics of preferences; **how the server combines multiple dimensions** also depends on the system's representation selection algorithm.

## 4. Reading `Accept`: Weight Goes Together with Specificity

Look at the following request:

```http
Accept: application/json;q=0.9, text/html;q=0.5, */*;q=0.1
```

The client prefers JSON, accepts HTML at a lower level, and can receive other media types via `*/*` at a low level. The notation `*/*` is the **wildcard for any media type**; `text/*` is the wildcard for media types in the `text` group.

However, `q` **cannot be read separately from matching rules**. An important example:

```http
Accept: application/json;q=0.3, application/*;q=0.9, */*;q=0.1
```

Suppose the server evaluates three representations:

| Available Representation | Most Specific Matching Item | Effective Weight for Comparison |
| --- | --- | --- |
| `application/json` | `application/json;q=0.3` | `0.3` |
| `application/xml` | `application/*;q=0.9` | `0.9` |
| `text/html` | `*/*;q=0.1` | `0.1` |

**JSON is not automatically promoted to `q=0.9`** just because it also matches `application/*`. In media type negotiation via `Accept`, **higher specificity** takes precedence in matching: `type/subtype` is more specific than `type/*`, which is more specific than `*/*`; media parameters can make a media range even more specific.

Example with media type parameters:

```http
Accept: text/html;level=1;q=1, text/html;q=0.6, text/*;q=0.2
```

A `text/html;level=1` representation has a more specific match than plain `text/html`. Note that `level=1` is a **media parameter**, whereas `q=1` is a **quality weight parameter**: they serve two different roles. This example is only meaningful when the application actually defines and uses the `level` parameter of the media type.

### `q=0` and Specific Exceptions

```http
Accept: */*;q=1, application/json;q=0
```

The client generally accepts any media type, **except JSON**. The specific item `application/json;q=0` must be taken into account when matching JSON, even though the wildcard carries `q=1`. If the server only has JSON, no representation satisfies these declared preferences. The server may return `406 Not Acceptable` or handle it per API policy/contract.

Do not build a representation selector with just a "find the highest `q` in the header" step: doing so will inadvertently ignore higher-specificity exceptions.

## 5. Reading `Accept-Language`: Preference and Language Matching

Example:

```http
Accept-Language: vi-VN, vi;q=0.9, en-US;q=0.7, en;q=0.5
```

Interpreting the client's intent:

1. Prefers Vietnamese for Vietnam (`vi-VN`, default `q=1`).
2. Accepts general Vietnamese (`vi`) with `q=0.9`.
3. Accepts US English (`en-US`) with `q=0.7`.
4. Accepts general English (`en`) with `q=0.5`.

**A language tag is not a media type**: `vi-VN` expresses language/region; it does not guarantee the server has a separate translation from `vi`. The matching/fallback algorithm for language can be defined by the application, such as looking for an exact match first and then checking the base language. Do not assume every server automatically maps `vi-VN` to `vi` or that all clients want identical fallback behavior.

Another example:

```http
Accept-Language: fr;q=1, en;q=0.8, *;q=0.1
```

The client prefers French most, but if only English is available, the English representation can still be accepted. The wildcard `*` is a fallback for other languages with low priority.

### When Weights Are Equal

```http
Accept-Language: vi;q=0.8, en;q=0.8
```

The two options have the same weight. **There is no universal guarantee that the earlier item always wins**: some systems treat order as a preference cue, while others use custom policies or check availability. If language stability is a critical requirement, use explicit language selection in the application and test the fallback mechanism.

### Can `q=0` Exclude a Language?

```http
Accept-Language: vi;q=1, en;q=0
```

The client does not want English according to the declared list; the server still has to consider availability and appropriate policy. In many situations, the server may return a default language rather than treating `Accept-Language` as a hard requirement that cannot be violated. This handling should be documented clearly in the application contract.

## 6. Reading `Accept-Encoding`: Compression Priority and the Meaning of `identity`

A client might send:

```http
Accept-Encoding: br;q=1, gzip;q=0.8, identity;q=0.5
```

It can decode Brotli (`br`), gzip, or accept uncompressed data (`identity`). If the server supports `br`, choosing `br` is reasonable; if it only supports gzip, gzip is still accepted. If the server does not use content coding, `identity` is the uncompressed choice.

A response with gzip might look like this:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

[body is gzip-compressed bytes]
```

`Content-Type` is still JSON; the client needs to **decompress gzip before parsing JSON**. Do not confuse `Content-Encoding` with `Transfer-Encoding` or the `Content-Type` header.

### Easily Misread Cases

| Request Header | Primary Interpretation |
| --- | --- |
| `Accept-Encoding` omitted | Under HTTP semantics, no content coding limit is declared by this header; do not automatically infer "only accepts identity" |
| `Accept-Encoding:` with empty value | Client **does not want** a response with content coding |
| `Accept-Encoding: gzip;q=1` | Client accepts gzip; `identity` is generally still accepted if not excluded |
| `Accept-Encoding: gzip;q=0` | Gzip must not be used according to this match |
| `Accept-Encoding: gzip;q=1, identity;q=0, *;q=0` | Only gzip is accepted among content codings; uncompressed data is excluded |
| `Accept-Encoding: gzip;q=0, *;q=0.5` | Gzip is explicitly excluded; wildcard applies to codings not explicitly listed |

**Specifically regarding `identity`:** if not explicitly excluded via `identity;q=0` or via wildcard `*;q=0` without a separate `identity` entry, an uncompressed representation is usually still accepted. Therefore, **`Accept-Encoding: gzip` does not mean "gzip compression is mandatory."**

Some client libraries automatically add `Accept-Encoding` and automatically decompress responses. When debugging, inspect the **actual request sent over the network** and check whether the library already transformed the received body.

## 7. A Method for Reading Choice Lists Without Falling into Traps

A good analysis workflow for API developers is:

1. **Identify which header is being parsed.** `Accept` items are media ranges; `Accept-Language` items are language ranges; `Accept-Encoding` items are content codings.
2. **Split items by commas and read `q`.** If `q` is omitted, apply default `1`; preserve `0` because it is an exclusion signal.
3. **Evaluate matching for each available representation.** Use the header's specific syntax and rules; for `Accept`, account for `type/subtype` specificity, wildcards, and media parameters.
4. **Separate still-acceptable choices from excluded ones.** Do not let a high-priority wildcard mask a specific item with `q=0`.
5. **Consider other factors.** If negotiating format, language, and compression simultaneously, the server needs a consistent policy to combine criteria.
6. **Verify the actual response.** Cross-check status, `Content-Type`, `Content-Language`, `Content-Encoding`, body, and `Vary`.

This is an **analysis and design workflow**, not a mandatory standard algorithm for all servers. HTTP does not prescribe a single way for servers to combine weights coming from different headers.

### An Illustration of Server-Side Decision Making

Suppose the same resource has two variants:

| Variant | Media type | Language |
| --- | --- | --- |
| A | `application/json` | `en` |
| B | `text/html` | `vi` |

Client sends:

```http
Accept: application/json;q=1, text/html;q=0.7
Accept-Language: vi;q=1, en;q=0.6
```

- Looking at **media type**, A is preferred (`1` vs `0.7`).
- Looking at **language**, B is preferred (`1` vs `0.6`).
- **There is no single answer from the two headers alone** without knowing server policy. The server might prioritize media type, language, or a published composite scoring strategy.

Do not claim `1 × 0.6 < 0.7 × 1` so B must be chosen. Multiplication can be an **internal rule of one system**, not a formula every HTTP server must obey.

If a system needs predictable behavior, define clear criteria: e.g., an API guarantees JSON first, then picks a language among available JSON versions; or a web UI guarantees language first, then picks display format. Language/format-specific URIs can be used if users should control the selection directly.

## 8. What Does Omitting a Header Mean?

Put three cases side by side to avoid confusing **header absent**, **`q` omitted**, and **`q=0`**.

| Case | `Accept` | `Accept-Language` | `Accept-Encoding` |
| --- | --- | --- | --- |
| Header **absent** | Places no media type restriction via this header | Declares no language preference | Declares no content coding restriction |
| Item **without `q`** | Item has `q=1` | Item has `q=1` | Item has `q=1` |
| Item with **`q=0`** | Excludes matching media range | Excludes matching language range under preference semantics | Excludes matching content coding |
| With **wildcard** | `*/*` or `type/*` widens media scope | `*` acts as a fallback language option | `*` applies to unlisted codings; special rules exist for `identity` |

**Distinct** examples:

```http
# Request A: no Accept
GET /articles/42 HTTP/1.1
Host: api.example.test

# Request B: has Accept, but q omitted
GET /articles/42 HTTP/1.1
Host: api.example.test
Accept: application/json

# Request C: explicitly rejects JSON
GET /articles/42 HTTP/1.1
Host: api.example.test
Accept: application/json;q=0, text/html;q=1
```

- A does not declare wanting only one specific media type.
- B only states JSON is acceptable via the `Accept` header.
- C states HTML is acceptable, while JSON is rejected.

Key takeaway: **an item missing `q`** is not the same as **the entire header missing**.

## 9. A Request–Response Journey with `q`

Suppose a server can return JSON and HTML in Vietnamese or English, and supports gzip. The client sends:

```http
GET /articles/42 HTTP/1.1
Host: api.example.test
Accept: application/json;q=1, text/html;q=0.4
Accept-Language: vi;q=1, en;q=0.6
Accept-Encoding: gzip;q=0.9, identity;q=0.5
```

A reasonable response if the server has Vietnamese JSON and chooses to compress is:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Content-Encoding: gzip
Vary: Accept, Accept-Language, Accept-Encoding

[gzip-compressed Vietnamese JSON body]
```

How to read the result:

- Server chose **JSON**: read `Content-Type`, do not infer solely from the first position of `Accept`.
- Server chose **Vietnamese**: read `Content-Language`, do not assume solely from `Accept-Language`.
- Server chose **gzip**: read `Content-Encoding`; the client must decode it to obtain JSON.
- `Vary` tells caches that response selection in this example depended on the listed request headers; caches need to check them when reusing the response.

Note that `Vary` does not by itself make a response cacheable: storing and reusing a response still depends on `Cache-Control`, status, and other HTTP caching rules. A server that only depends on `Accept-Encoding` may only need `Vary: Accept-Encoding`. Do not arbitrarily add headers to `Vary` when they do not affect selection.

The messages above use HTTP/1.1 syntax for readability. With HTTP/2 and HTTP/3, message framing changes, but `q` weights in negotiation fields retain their corresponding HTTP semantics.

## 10. What Happens If No Representation Fits?

Suppose an endpoint only returns JSON, while the client sends:

```http
GET /articles/42 HTTP/1.1
Host: api.example.test
Accept: application/xml;q=1, application/json;q=0
```

No JSON is acceptable per `Accept` in this example; the server can respond:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json

{"title":"Not Acceptable","detail":"No acceptable representation is available."}
```

`406 Not Acceptable` relates to **failing to select a suitable response representation**. Depending on HTTP semantics and the API contract, a server may also ignore preferences sent in `Accept` and return a default representation; the application needs to clearly define the expected behavior. The illustrative error message body may use a different media type from what the client expected because it is used to convey an error.

Do not confuse `406` with `415 Unsupported Media Type`:

```http
POST /articles HTTP/1.1
Host: api.example.test
Content-Type: application/xml
Accept: application/json;q=1

<article><title>HTTP</title></article>
```

If the server only accepts JSON request bodies, the issue is that the **request's `Content-Type` is unsupported**, which can lead to `415`. Even though the client accepts a JSON response with `q=1`, that does **not** turn the XML request body into JSON.

Similarly, `404 Not Found` means the resource does not exist, and `300 Multiple Choices` can relate to letting the client choose in some designs; they are not mechanical consequences of `q`.

## 11. Common Mistakes When Reading and Implementing `q`

| Misconception | Correct Rule to Apply |
| --- | --- |
| "`q=0.8` means an 80% chance of being selected." | `q` is a preference weight; unrelated to probability |
| "The item with the highest `q` must be returned by the server." | Only **available and matching representations** are considered; server policy still decides |
| "`application/*;q=1` beats `application/json;q=0` when selecting JSON." | For `Accept`, the more specific media range determines the weight applied to JSON |
| "Omitting `q` means `q=0`." | Omitting `q` for an item means `q=1` |
| "Not sending `Accept-Encoding` means only uncompressed bodies are accepted." | HTTP imposes no such content coding restriction when the header is absent |
| "The order of equal-weight items always decides the result." | There is no universal order-wins rule across all servers/headers |
| "Multiplying `Accept` and `Accept-Language` weights always yields the standard score." | That can only be an application-chosen algorithm |
| "`q=0` means temporarily low priority." | `q=0` denotes **non-acceptance** for the matching item |
| "If the server picks JSON, no need to check `Content-Type`." | The client must rely on response metadata and handle cases where the server picks/writes differently from expectations |
| "Having `Vary` guarantees the response will be cached." | `Vary` affects reuse conditions, not replace `Cache-Control` |

In addition, some HTTP clients automatically generate negotiation headers. When testing, inspect the **full request on the wire** rather than only the headers you wrote in application code.

## 12. Practice with Sample Requests

If you have built a test API supporting multiple representations at `http://localhost:8080/articles/42`, you can observe responses with the following commands:

```bash
# Prefer JSON, still accept HTML
curl -i \
  -H 'Accept: application/json;q=1, text/html;q=0.5' \
  http://localhost:8080/articles/42

# Exclude JSON, allow other media types
curl -i \
  -H 'Accept: */*;q=1, application/json;q=0' \
  http://localhost:8080/articles/42

# Swap language priority order
curl -i \
  -H 'Accept-Language: vi;q=0.4, en;q=1' \
  http://localhost:8080/articles/42

# Allow gzip and let curl handle compressed body automatically
curl -i --compressed \
  -H 'Accept-Encoding: gzip;q=1, identity;q=0.5' \
  http://localhost:8080/articles/42
```

These are **test commands for an endpoint you deploy yourself**, and do not assert that a server is running on your machine. After each command, note:

1. Which choices and `q` values did the request contain?
2. What status code did the server actually return?
3. What do `Content-Type`, `Content-Language`, and `Content-Encoding` describe?
4. If the response is cached, does `Vary` reflect the criteria used to choose the variant?

Change **one header at a time** to isolate which factor actually affects the output. If you observe unexpected results, check the variants the server supports, the fallback policy, headers added automatically by the library, and the endpoint contract.

## 13. Self-Check Exercises

**Question 1.** With `Accept: application/json;q=0.8, text/html;q=1`, the server has both JSON and HTML. Which media type is preferred higher by the client?

**Question 2.** With `Accept: application/*;q=1, application/json;q=0`, is JSON accepted? Why can't you simply choose the highest `q` value?

**Question 3.** What does `Accept-Language: vi, en;q=0.5` say about the default weight of `vi`? Does it guarantee the server has a Vietnamese translation?

**Question 4.** With `Accept-Encoding: gzip;q=1`, can the server return uncompressed data if the client has not declared an exclusion for `identity`?

**Question 5.** A request has `Accept` favoring JSON and `Accept-Language` favoring Vietnamese; the server only has English JSON and Vietnamese HTML. Is there any standard formula mandating one over the other?

**Question 6.** Why must you inspect `Content-Type` and `Vary` after reading the `q` values in a request?

### Answer Hints

1. HTML (`q=1`) is preferred over JSON (`q=0.8`) by the client, all else being equal.
2. JSON is excluded by the specific item with `q=0`. A wildcard must not override that exclusion when computing acceptability for JSON.
3. `vi` has `q=1`; the header only states preference and does not provide translations on its own.
4. Yes. `identity` is generally still accepted unless an explicit exclusion rule is present.
5. No. The algorithm combining multiple dimensions is a server/application policy.
6. `Content-Type` confirms the actual variant; `Vary` helps caches distinguish responses generated from influential request headers.

## Key Takeaways

`q` weights help clients express **acceptability and preference order** in content negotiation, but `q` does not select the response by itself. You must read **syntax**, **match specificity**, **wildcards**, **`q=0`**, **server-available representations**, and **fallback policy** together. Then inspect **status, descriptive headers, and response body** to know what the server actually sent. Reading this way prevents format, language, decompression, and caching bugs in HTTP client–server communication.
