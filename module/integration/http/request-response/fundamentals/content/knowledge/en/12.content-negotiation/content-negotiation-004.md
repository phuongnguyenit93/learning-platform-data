# Accept-Language and Content-Language in Language Representations

## Lesson Objectives

After this lesson, you will be able to:

1. Clearly distinguish **`Accept-Language` in a request** from **`Content-Language` in a response**.
2. Read language tags such as `vi`, `vi-VN`, `en-US`, `zh-Hant` and priority weights `q`.
3. Analyze why the same URI can return representations in different languages while still representing the same resource.
4. Explain language selection when the server only has certain translations, including fallback handling and cases where the desired representation cannot be found.
5. Inspect the relationship between the selected language, `Content-Type`, body content, HTML's `lang` attribute, and the `Vary` header when caching is involved.
6. Practice reading HTTP request–response pairs and testing behavior via `curl`.

This is a lesson in the **Content Negotiation** chapter of module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. In the HTTP journey from URL, method, and headers to status code and body, language selection helps client and server communicate with accurate semantics: the client **states preferences**, the server **selects a representation**, and the response **describes the actual representation**. The focus of this lesson is the two language headers; no specific framework or negotiation algorithm needs to be assumed.

---

## 1. The Problem: One Resource, Multiple Languages

Suppose a lesson resource is identified by the URI:

```text
https://learn.example.test/lessons/42
```

The system provides this lesson in Vietnamese and English:

| Resource | Representation | Content Language | URI Used to Request |
| --- | --- | --- | --- |
| Lesson 42 | Vietnamese lesson | `vi` | `/lessons/42` |
| Lesson 42 | English lesson | `en` | `/lessons/42` |

The same URI can return two versions of the content because a **resource** is the identified object, whereas a **representation** is the data and metadata expressing the resource's state. Two translations can depict the same lesson while differing in prose, examples, and possibly update times.

The server needs to know **which language the client wants**; the client needs to know **which language the server actually returned**. Those two questions lead to two headers:

- `Accept-Language`: the language preferences **the caller wishes to receive** in the response.
- `Content-Language`: the language of the **intended audience for the representation**, declared by the sender of the representation.

**There is no rule that "a request written in Vietnamese must receive a Vietnamese response."** Negotiation depends on headers, variants the server has, user settings, and application policy.

## 2. Roles of the Two Headers in Request–Response

| Criterion | `Accept-Language` | `Content-Language` |
| --- | --- | --- |
| Primary role | Declares languages the client prefers to **receive back** | Describes the intended reader language of the **sent representation** |
| Typically appears in | Request | Response |
| Syntax | List of **language ranges**, optionally with `;q=...` | List of **language tags**, without `q` weights |
| Example | `Accept-Language: vi-VN, vi;q=0.9, en;q=0.5` | `Content-Language: vi` |
| Forces server to serve exact match? | No; server may lack a translation and apply fallback | Not a promise about every character string; describes representation metadata |
| Relation to caching | Can cause server to pick a different body | Metadata of the chosen variant; caches usually need `Vary: Accept-Language` when selection depends on request header |

Both headers are used according to **representation semantics**, not hard-locked to a single transfer direction. For example, a `POST` request containing a Vietnamese document can declare `Content-Language: vi` to describe the **request body**. That is **completely different from** `Accept-Language: vi`, which speaks about the preferred language of the **response**.

### Complete HTTP Example

The client prefers Vietnamese and accepts English at a lower level:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: text/html
Accept-Language: vi, en;q=0.6
```

Suppose the server has the Vietnamese version:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language

<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Hành trình HTTP</title></head>
  <body><h1>Hành trình HTTP</h1></body>
</html>
```

How to read this properly:

1. `GET /lessons/42` requests resource 42; the URI does not specify a language.
2. `Accept: text/html` requests an HTML representation; this is **format negotiation**, not language.
3. `Accept-Language: vi, en;q=0.6` announces preference for Vietnamese, then English.
4. `200 OK` indicates the server successfully returned a representation.
5. `Content-Language: vi` indicates the representation is intended for Vietnamese readers.
6. `Content-Type: text/html; charset=utf-8` indicates HTML format and character encoding; **UTF-8 does not mean Vietnamese**.
7. `Vary: Accept-Language` helps caches distinguish requests if the server's translation selection depends on that header.

The response is still a valid HTTP message if the server lacks a Vietnamese version and decides to return the English version, with corresponding English metadata and content. The presence of `Accept-Language` does not create a translation by itself.

## 3. Reading Language Tags in Practice

HTTP uses **language tags** and **language ranges** based on the BCP 47 language tagging system. Some examples:

| Value | Common Interpretation |
| --- | --- |
| `vi` | Vietnamese |
| `vi-VN` | Vietnamese with Vietnam region information |
| `en` | English |
| `en-US` | English, United States region |
| `en-GB` | English, United Kingdom region |
| `zh-Hant` | Chinese, Traditional Han script |
| `zh-Hans` | Chinese, Simplified Han script |
| `fr-CA` | French, Canada region |

A language tag can contain language code, script, region, and other extension subtags. **A region does not necessarily imply a separate translation**: a server might only have a `vi` version shared between users in Vietnam and Vietnamese speakers elsewhere.

Example:

```http
Accept-Language: vi-VN, vi;q=0.9, en-US;q=0.6, en;q=0.4
```

The client expresses its order of preference:

1. `vi-VN`, default `q=1`.
2. `vi`, `q=0.9`.
3. `en-US`, `q=0.6`.
4. `en`, `q=0.4`.

**Distinguishing tags and ranges:** `Content-Language` declares *language tags* describing the sent representation; `Accept-Language` takes *language ranges* to find an appropriate representation. Ranges can match multiple tags, depending on matching rules. For instance, under RFC 4647 *Basic Filtering*, the range `en` matches `en` and `en-US`; the range `en-US` does not automatically match the tag `en`. Applications can add fallback policies, but shouldn't mistake fallback for exact matching.

Letter casing in tags does not alter semantics: `en-us` and `en-US` denote the same tag in case-insensitive comparison. The `en-US` capitalization is usually easier to read.

### Wildcard in `Accept-Language`

```http
Accept-Language: vi;q=1, en;q=0.7, *;q=0.2
```

`*` is the range for any remaining languages. Here the client prefers Vietnamese, accepts English, and also leaves room for other languages at low priority. The wildcard **does not mean** the server must support every language in the world.

Conversely, `Content-Language` is not a preference list. Do not send `Content-Language: vi;q=1, en;q=0.5`; `q` is not part of that header's syntax.

## 4. The `q` Weight: Preference, Not Probability

In `Accept-Language`, each range can carry a **quality value**:

```http
Accept-Language: vi;q=1.0, en;q=0.7, fr;q=0.2
```

| `q` Value | Meaning |
| --- | --- |
| `q` omitted | Defaults to `q=1` for that range |
| `q=1` | Highest priority level |
| `0 < q < 1` | Accepted with lower priority |
| `q=0` | Matching language range not accepted, under negotiation mechanism |
| Outside `0..1` | Invalid value |

At most **three digits** may be written in the fractional part of `q` per HTTP syntax; e.g., `q=0.875` is valid, while `q=1.2` and `q=0.1234` are invalid.

**`q=0.7` is not a 70% probability** of getting that language back, nor does it rate "translation quality" at 70%. The weight only helps the server understand the client's relative preferences.

Example:

```http
Accept-Language: ja;q=1, vi;q=0.8, en;q=0.5
```

If the server has all three translations `ja`, `vi`, and `en`, choosing `ja` is natural when no other factors apply. If the server only has `vi` and `en`, choosing `vi` fits the declared priorities. If the server only has `en`, it **can still return English** because the client accepted it.

### What About Equal Weights?

```http
Accept-Language: vi;q=0.8, en;q=0.8
```

Do not assume the earlier item will always win. Some clients intentionally use distinct weights to express priority, while servers might use order, application policy, or custom matching logic. HTTP does not force all origin servers to use a single algorithm to break ties.

### What Does `q=0` Mean?

```http
Accept-Language: vi;q=1, en;q=0
```

The client wants Vietnamese and declares English unacceptable according to the preference list. Still, server handling when a translation cannot be found must distinguish:

- Server has Vietnamese version: can return the Vietnamese version.
- Server only has English version: can choose **fallback** behavior per policy or return `406 Not Acceptable` if the system enforces strict language requirements.
- Rejecting every response just because no translation matches `Accept-Language` is often unfriendly to users; HTTP semantics do not require always returning `406` in this case.

To ensure testable behavior, document the server's policy and how users switch languages clearly.

## 5. When `Accept-Language` Is Missing and When the Server Has No Translation

The following request **declares no language preference**:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: text/html
```

If `Accept-Language` is absent, the request **states no language restriction** through that header. The server may use a default language or another source of information (application configuration, URI, user choice). Absence of the header must not be inferred as `Accept-Language: en`.

Scenario table:

| Client Sends | Server Only Has | Acceptable Outcome per Policy |
| --- | --- | --- |
| `Accept-Language: vi` | `vi` version | Return `vi`, e.g., `200 OK` |
| `Accept-Language: vi, en;q=0.5` | `en` version | Return `en` since it is in the list |
| `Accept-Language: vi-VN` | `vi` version | May fall back to `vi` if configured by app; do not automatically treat as exact match |
| `Accept-Language: ja` | `vi` version | May return default `vi` or `406`, depending on policy |
| No `Accept-Language` | `vi` and `en` versions | Choose default or another preference source |

If no representation is deemed suitable, the server can use `406 Not Acceptable`. For `Accept-Language` specifically, this is often not the best choice for user interfaces because a person may understand additional languages that their browser has not declared. `406` is also not synonymous with `404 Not Found`: the resource may exist, just lacking a representation meeting the negotiation request.

## 6. How the Server Selects Language: Fallback Policy Must Be Clear

HTTP describes the meaning of headers; **it does not mandate a single language selection algorithm** for every application. Language range matching has methods such as *Basic Filtering* and *Lookup* in RFC 4647. Which method is used and how missing translations are handled are system design choices.

An example strategy for an application with a multi-language UI:

1. If the user **actively selected a language** in the UI, prioritize their saved preference.
2. If the URI specifies a language (e.g., `/vi/lessons/42`), use the language in the URI per the page's contract.
3. If no explicit choice exists, evaluate `Accept-Language` along with weights and configured matching.
4. If no suitable translation exists, use the published **fallback language**.
5. Return `Content-Language` matching the actual variant, while ensuring the body and other metadata remain consistent.
6. Configure caching in accordance with the factors that determined the variant.

This is an **illustrative policy**, not a mandatory order imposed by HTTP. If an application prioritizes URI over saved preferences, or has legal language requirements, the order can differ.

### Pseudocode Example

Suppose the server manages content under language codes `vi` and `en`:

```text
GET /lessons/42
    available = { vi: vietnameseArticle, en: englishArticle }

    if requestedLanguageInUri exists:
        chosen = resolveExplicitLanguage(requestedLanguageInUri, available)
    else if user'sSavedPreference exists:
        chosen = resolveExplicitLanguage(user'sSavedPreference, available)
    else:
        chosen = negotiateLanguage(request.Accept-Language, available)

    if chosen is absent:
        chosen = configuredFallbackLanguage

    response.status = 200
    response.Content-Language = chosen.tag
    response.Content-Type = "text/html; charset=utf-8"
    response.body = renderHtml(chosen.article)
```

The `negotiateLanguage` function must handle language tags, `q`, wildcards, and matching rules; pseudocode does not imply a standard function with that name exists in HTTP. If the system picks language based on an account, consider cache privacy rather than only setting `Vary: Accept-Language`.

### Same Resource, Changing the Header — What Changes?

Suppose the server has two variants and only uses `Accept-Language` to choose between them:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Language: en, vi;q=0.5
```

A reasonable response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: en
Vary: Accept-Language

<!doctype html>
<html lang="en">
  <body><h1>Understanding HTTP</h1></body>
</html>
```

At the same URI, another client sends:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Language: vi, en;q=0.5
```

Server returns:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language

<!doctype html>
<html lang="vi">
  <body><h1>Hiểu về HTTP</h1></body>
</html>
```

**What changes:** HTML text, `Content-Language`, and the `lang` attribute. **What stays the same:** URI, `GET` method, resource purpose, and interpretation of status `200`.

## 7. What Does `Content-Language` Actually Describe?

`Content-Language` is used to describe the natural language(s) of the **intended audience for the representation**. It does not necessarily identify the language of every single sentence, code snippet, or proper noun appearing in the body.

For example, a Vietnamese lesson containing an English quote:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi

<!doctype html>
<html lang="vi">
  <body>
    <h1>Bài học HTTP</h1>
    <p>Thuật ngữ tiếng Anh là <span lang="en">content negotiation</span>.</p>
  </body>
</html>
```

The `Content-Language: vi` header is still appropriate: the lesson targets Vietnamese readers. The `<span lang="en">...` segment is marked as English within the **HTML structure**, helping accessibility tools, screen readers, or typography processors recognize the language of each part correctly.

### Bilingual Representations

A response can declare multiple languages:

```http
Content-Language: vi, en
```

For example, a document **designed for readers who use both Vietnamese and English**. This is a list of language tags for the same representation, **not** a selection order, and **does not take `q`**. Do not equate this list with a request like `Accept-Language: vi;q=1, en;q=0.7`.

`Content-Language` does not always need to be set: a representation not directed at a specific natural language, such as raw image data, can omit this header. If the header is present, its value must accurately describe the sent representation.

### `Content-Language` Does Not Translate Content by Itself

If the server returns:

```http
Content-Language: vi
```

yet the body still contains the English version of the entire article, metadata and content are inconsistent. Changing the header alone does not alter the body's language. You must select the right translation, translate/generate content according to system policy, and then declare accurate metadata.

## 8. Do Not Confuse Language with Format and Character Encoding

The following three elements often appear together yet answer **three different questions**:

| Component | Example | Meaning |
| --- | --- | --- |
| `Content-Type` | `text/html` or `application/json` | What **format** is the body in? |
| `charset` parameter in `Content-Type` | `charset=utf-8` | How are characters **encoded**? |
| `Content-Language` | `vi` or `en-US` | Which **language** audience is the representation intended for? |

`UTF-8` can represent Vietnamese, English, and many other languages' characters. It does not mean the content is in any specific language.

With HTML, the `lang` attribute helps describe the language of the **document tree and individual elements**:

```html
<html lang="vi">
  <body>
    <h1>Đọc thông điệp HTTP</h1>
    <p>Tiếng Anh: <span lang="en">request and response</span>.</p>
  </body>
</html>
```

`Content-Language` is **HTTP representation metadata**; `lang` is metadata **inside HTML**. They usually align on a monolingual page but serve different purposes.

With JSON, there is no universal rule requiring every API to include a `language` property in the payload. If an API needs a dedicated language field, that is an **application contract**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept-Language

{
  "id": 42,
  "language": "vi",
  "title": "Đọc thông điệp HTTP"
}
```

`language` inside JSON is designed by the application; HTTP does not generate this field automatically. Likewise, `Accept-Language` and `Accept` are two separate negotiation dimensions. If a response depends on **both** headers, the server should consider declaring `Vary: Accept, Accept-Language`.

## 9. `Vary: Accept-Language` and the Risk of Caching the Wrong Language

Suppose a CDN/cache stored the Vietnamese HTML of `GET /lessons/42`. Another client requests the same URI with `Accept-Language: en`. If the cache does not know the language was chosen from a request header, it could **mistakenly return the Vietnamese version** to a user wanting English.

For a server that actually chooses language based on `Accept-Language`, a sample response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Cache-Control: public, max-age=600
Vary: Accept-Language

[Vietnamese HTML]
```

`Vary` tells caches they must account for the original request's `Accept-Language` value when deciding whether to reuse the stored response. It does not mean the cache will automatically translate content; the cache only stores and serves existing variants. `Vary` **does not by itself permit storing the response**: cacheability still depends on `Cache-Control`, method, status, and HTTP caching rules.

A sequence example:

```mermaid
sequenceDiagram
    participant A as Client A (vi)
    participant C as Shared cache
    participant S as Server
    participant B as Client B (en)
    A->>C: GET /lessons/42, Accept-Language: vi
    C->>S: No matching variant yet
    S-->>C: 200, Content-Language: vi, Vary: Accept-Language
    C-->>A: Vietnamese HTML
    B->>C: GET /lessons/42, Accept-Language: en
    Note over C: vi version does not match Vary key
    C->>S: Request matching variant
    S-->>C: 200, Content-Language: en, Vary: Accept-Language
    C-->>B: English HTML
```

### `Vary` Is Not the Solution for Every Preference Source

If the server picks language based on the **logged-in account**, a cookie, or session settings, `Vary: Accept-Language` is **insufficient** because that header's value may not reflect the actual choice. For personalized data, you usually need to control caching with an appropriate policy, such as `Cache-Control: private` or clear variant separation.

If each language has an explicit URI like `/vi/lessons/42` and `/en/lessons/42`, caching can be easier to manage because the URI already contains the distinguishing factor; `Vary: Accept-Language` is only necessary if the server still uses this header to pick the response at that URI.

Too many different preferred languages and long `Accept-Language` lists can leave a cache with many variants, lowering hit rates. Systems need to balance correctness, performance, and practical variant counts.

## 10. Where Is Language Selected From: Browser, Account, or URL?

Browsers typically build `Accept-Language` from language settings. This header describes **configuration or preferences sent by the client**, not proof of which country the user belongs to or which languages they can definitely read.

An application may need explicit selection to avoid surprises:

| Preference Source | Example | Advantage | Things to Note |
| --- | --- | --- | --- |
| `Accept-Language` | `vi, en;q=0.7` | Automatic initial selection by client | Does not always reflect current wishes |
| Language-scoped URI | `/vi/lessons/42` | Link sharing, caching, stable access | Extra URIs to manage |
| Account preference | `preferredLanguage=vi` | Retains user choice | Must handle login, security, and caching |
| Cookie or session | `locale=en` | Remembers preference within session | Shared caches must not leak personal data |
| Server default | `vi` | Provides fallback when header is missing | May not suit everyone |

Do not overwrite a user's chosen language solely because a browser sends a different `Accept-Language` after switching devices. Setting precedence order is a **product decision**; reverse proxies, CDNs, and backends should share a consistent understanding of that decision.

Additionally, `Accept-Language` can carry fairly detailed preference information. Applications should consider how much data is needed when logging or using the header as a client-identifying signal.

## 11. Reading Errors and Easily Confused Cases

### 11.1. Client Requests Japanese, Server Only Has Vietnamese

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Language: ja
```

A fallback option:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi

[Vietnamese HTML]
```

An application requiring strict language selection can return `406 Not Acceptable` instead of falling back. **Do not assume `406` is mandatory** from `Accept-Language: ja` alone. Policy and the API contract determine the specific behavior.

### 11.2. `Content-Language` Present in a Request

```http
POST /notes HTTP/1.1
Host: learn.example.test
Content-Type: text/plain; charset=utf-8
Content-Language: vi
Accept-Language: en

Đây là ghi chú tiếng Việt.
```

- `Content-Language: vi` describes the **request body** content as intended for Vietnamese readers.
- `Accept-Language: en` requests an **English response preference**.
- `Content-Type: text/plain; charset=utf-8` describes the format and character encoding of the request body.

Both language headers appear together without contradiction: they refer to **two directions of data**.

### 11.3. Confusing `Accept-Language` with `Content-Language`

| Misconception | Correct Understanding |
| --- | --- |
| "Having `Accept-Language: vi` guarantees the response is Vietnamese" | It is a client preference; the server needs a translation or fallback |
| "`Content-Language: en` is the server asking the client to send English" | The header describes the representation the server is sending, not a requirement for the next request |
| "`Content-Language: vi, en` means Vietnamese is prioritized higher" | This is language metadata of the representation, containing no weights and no priority order |
| "`charset=utf-8` means Vietnamese" | Charset only refers to character encoding |
| "`Accept-Language: vi-VN` always matches the `vi` version" | Depends on matching and fallback algorithms; not an exact match |
| "`q=0.7` means 70% of requests return that language" | `q` is a preference weight, not a probability |
| "`Content-Language` alone lets caches know how to pick translations" | Caches need `Vary` and appropriate storage configuration |
| "If the body has one English sentence, `Content-Language` must add `en`" | The header describes the intended reader language of the whole representation; HTML snippet languages are marked with `lang` as appropriate |

## 12. Practice Inspecting Request–Response

The commands below are **test examples for a server you deploy** at `http://localhost:8080`; they do not assert that an endpoint is running. To compare, the server needs at least one URI and a configured `Accept-Language` handling mechanism.

### Testing Two Language Preferences

```bash
# Request preferring Vietnamese
curl -i \
  -H 'Accept-Language: vi, en;q=0.5' \
  http://localhost:8080/lessons/42

# Request preferring English
curl -i \
  -H 'Accept-Language: en, vi;q=0.5' \
  http://localhost:8080/lessons/42

# Set regional preference and fallback language
curl -i \
  -H 'Accept-Language: vi-VN, vi;q=0.9, en;q=0.5' \
  http://localhost:8080/lessons/42

# Check fallback behavior when no translation exists
curl -i \
  -H 'Accept-Language: ja' \
  http://localhost:8080/lessons/42
```

### Observation Table

| Field to Check | Verification Question |
| --- | --- |
| Request `Accept-Language` | Which language ranges, `q` values, and fallbacks did the client declare? |
| Response status | Did the server return `200`, `406`, or another status? Why? |
| `Content-Language` | Does the declared language match the actual variant? |
| `Content-Type` | Is the body HTML, JSON, or another format? |
| Body and HTML `lang` | Is the text in the right language? Are segments marked with appropriate `lang`? |
| `Vary` | If language is chosen via request header, does the cache know the influential field? |
| Cache hit/miss | Does changing `Accept-Language` cause a cache to return the wrong variant? |

If headers look right yet the body is in the wrong language, inspect the **rendering** layer, translation data, and fallback configuration. If the body is right yet the client displays incorrectly or accessibility tools pronounce incorrectly, review HTML `lang`, charset, and client-side logic.

### Mini Exercise

Given two available variants: Vietnamese `text/html` and English `text/html`. The server has a policy: pick the language matching the highest-priority range among available variants; if no matching version exists, fall back to `vi`.

**Request A**

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Language: en;q=1, vi;q=0.4
```

**Request B**

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Language: fr;q=1, vi;q=0.7
```

**Request C**

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Language: ja
```

Determine which language is selected and a reasonable `Content-Language` value:

- **A:** selects `en`, because English is available and `q=1` is higher than `vi;q=0.4`.
- **B:** selects `vi` because `fr` is unavailable, while `vi` is accepted with `q=0.7`.
- **C:** selects `vi` according to the **stated fallback policy**. Without that policy, one cannot assert the response is definitely `vi`.

## 13. Self-Check Questions

1. Which side of the HTTP exchange does `Accept-Language` belong to, and what does it describe?
2. If a request is `Accept-Language: en;q=0.8, vi`, which language is **preferred**? Which language is the server **guaranteed** to have?
3. Why are `vi-VN` and `vi` not always synonymous in language range matching?
4. What does `Content-Language: vi, en` mean? Does it contain priority weights?
5. For an HTML body with Vietnamese content and an English quote, when is `Content-Language` used and when is the `lang` attribute used?
6. A server selects English or Vietnamese HTML via `Accept-Language` behind a shared cache: what bug can missing `Vary` cause?
7. If `Accept-Language: ja` while the server only has Vietnamese content, is `406` mandatory?
8. Do `Content-Language: vi` and `Accept-Language: en` in a `POST` request contradict each other?

**Answer Key:** (1) Request, response language preference; (2) `vi` is preferred because default `q=1`, no guarantee the server has either version; (3) region-specific tag requires matching/fallback algorithms; (4) the same representation targets readers of both languages, no `q`; (5) header for the representation, `lang` for HTML elements; (6) cache returning the wrong translation; (7) not mandatory, depends on fallback policy; (8) no, each header describes a different direction of data.

## Key Takeaways

- **`Accept-Language` is a client suggestion**, expressing desired languages and `q` priority levels.
- **`Content-Language` describes the representation**, indicating the intended reader language selected by the sender; it does not create translations automatically.
- **Language range, language tag, and fallback** are distinct concepts; do not infer the response language solely from order or regional codes in the request.
- **`Content-Type`, `charset`, and `Content-Language`** describe three separate aspects: format, character encoding, and language.
- When response language varies by `Accept-Language`, **`Vary: Accept-Language`** helps caches distinguish variants; when driven by cookies/accounts, a more appropriate caching policy is needed.
- Always read **request → server decision → response status/headers/body** as a unified journey for semantically accurate HTTP integration.
