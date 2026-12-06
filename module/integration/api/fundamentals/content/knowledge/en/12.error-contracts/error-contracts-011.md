# Error Message Language and Keeping Error Codes Independent of Translations

An API shared across a Vietnamese app, an English app, and partner systems must serve two distinct needs when failures happen: **humans need to understand what happened**, while **software needs to identify which error occurred for consistent handling**. If a developer writes `if (message === "Unable to cancel order")`, a tiny copy edit changing wording to "Order cannot be cancelled" breaks error handling.

Therefore, **error message language must never determine the identity or meaning of an error code**. Machine error codes must remain stable across languages and wording edits; user-facing messages can be translated, adjusted in tone, or enriched with context without altering how clients recognize errors.

This lesson belongs to the **Designing Errors as Part of the Contract** chapter of `INTEGRATION_API_FUNDAMENTALS`. Treating APIs as communication contracts between systems, we distinguish HTTP statuses, application error codes, message languages, and structured data; and design language negotiation, security, observability, retries, and compatibility testing for integration APIs.

All URIs, code names, extension structures, and language policies here are **illustrative contracts**. Never assume HTTP standardizes a universal list of enterprise error codes or a single shared translation catalog across APIs.

## 1. One Scenario, Two Languages, One Business Error

Suppose order `ord_2048` has already been handed to the carrier, so the buyer can no longer cancel it via normal actions.

A client in Vietnam sends:

```http
POST /v1/orders/ord_2048/cancel HTTP/1.1
Host: api.example.test
Accept: application/problem+json
Accept-Language: vi-VN
Content-Type: application/json

{"reason":"customer_changed_mind"}
```

Response:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Content-Language: vi-VN
Cache-Control: no-store
X-Request-ID: req_7f91

{
  "type": "https://api.example.test/problems/order-not-cancellable",
  "title": "Không thể hủy đơn hàng",
  "status": 409,
  "detail": "Đơn hàng đã bàn giao cho đơn vị vận chuyển.",
  "instance": "/v1/orders/ord_2048",
  "code": "ORDER_NOT_CANCELLABLE",
  "currentState": "shipped",
  "requestId": "req_7f91"
}
```

Under the same business condition, another client sends:

```http
POST /v1/orders/ord_2048/cancel HTTP/1.1
Host: api.example.test
Accept: application/problem+json
Accept-Language: en-US
Content-Type: application/json

{"reason":"customer_changed_mind"}
```

And receives:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Content-Language: en-US
Cache-Control: no-store
X-Request-ID: req_8a12

{
  "type": "https://api.example.test/problems/order-not-cancellable",
  "title": "Order cannot be cancelled",
  "status": 409,
  "detail": "The order has already been handed to the carrier.",
  "instance": "/v1/orders/ord_2048",
  "code": "ORDER_NOT_CANCELLABLE",
  "currentState": "shipped",
  "requestId": "req_8a12"
}
```

Across both responses:

- **`409`, `type`, `code`, and `currentState` stay unchanged** because the business error and order state are unchanged.
- **`title` and `detail` change by language**.
- `Content-Language` states the natural language of the response content, not the file format.
- `requestId` differs because these are two distinct requests; it aids tracing rather than classifying error types.
- The `type` path illustrates a problem-category URI. `code` and `currentState` are **API-defined extension fields**, not mandatory core Problem Details fields.

Clients can check `code === "ORDER_NOT_CANCELLABLE"` to hide the cancel button, offer a return workflow if eligible, and emit telemetry—regardless of whether the UI runs in Vietnamese, English, or another language.

**Never treat translated `title`/`detail` strings as program control keys.**

## 2. Four Semantic Layers to Separate in an Error Contract

An error response carries information across multiple layers with different stability expectations.

| Layer | Example | Primary Consumer | Can Change by Language? |
|---|---|---|---|
| **HTTP status** | `409 Conflict` | HTTP client, proxy, monitoring | **No**: numeric status code |
| **Problem type / application error code** | `https://.../order-not-cancellable`, `ORDER_NOT_CANCELLABLE` | Client logic, API docs, analytics | **No** |
| **Human-facing message** | `Không thể hủy đơn hàng`, `Order cannot be cancelled` | End users, operational support | **Yes** |
| **Structured error data** | `currentState: "shipped"`, `field: "/quantity"` | Form validation, workflows, logs | Keys, codes, enums **untranslated**; display labels translated separately |

The order of evaluation when handling errors should be:

1. Read **HTTP status** to determine the outcome class and baseline HTTP behavior.
2. Read stable **`type` or `code`** to pinpoint the specific business scenario.
3. Read **structured extension fields** when the client needs details like faulty fields, bounds, or current state.
4. Use **`title`/`detail` for display or diagnostics**, never string matching.

### Why Is HTTP Status Alone Insufficient?

Different causes can share `409 Conflict`:

- `ORDER_NOT_CANCELLABLE`: order passed the cancellable stage.
- `ORDER_ALREADY_SUBMITTED`: order cannot be resubmitted from its current state.
- `RESERVATION_ALREADY_RELEASED`: request to release stock hold is no longer valid.
- `DUPLICATE_OPERATION`: a business operation already ran or conflicts with another request.

From status `409`, the client knows there is a **state conflict**. Yet to pick the next step—reload, stop, guide the user to start a return—the client must identify **the problem category** via a stable code.

### Why Do Error Codes Not Replace Statuses?

An API may have `ORDER_NOT_CANCELLABLE`, yet must not return `200 OK` sometimes and `409 Conflict` other times for the same failure without explicit intent. Statuses drive HTTP clients, proxies, retry policies, and monitoring. **Application error codes add precision; they never excuse wrong HTTP semantics.**

## 3. Problem Details: Standard Envelope and Extensions

**Problem Details for HTTP APIs (RFC 9457)** defines how to represent errors in HTTP responses. The standard JSON media type is:

```http
Content-Type: application/problem+json
```

Common standard members:

| Member | Role | Design Rule |
|---|---|---|
| `type` | URI reference identifying **the problem category** | Choose a **stable** URI invariant across locales; defaults to `about:blank` when absent |
| `title` | Short, human-readable summary of the problem type | Essentially stable per problem type, **except for localization** |
| `status` | HTTP status of the occurrence | If present, must match the actual origin response status |
| `detail` | Human-readable explanation of this specific occurrence | May vary by context and language; **never meant for parsing** |
| `instance` | URI reference identifying the specific occurrence | Useful for tracing; **not** an error-type identifier |

`type` and `instance` serve different roles. `type` like `https://api.example.test/problems/order-not-cancellable` identifies **the error category**. `instance` can point to a specific occurrence, e.g., `/problems/occurrences/occ_8a12`, or per contract a related request/resource URI; never use `instance` in place of `code`.

When `type` is absent or `about:blank`, the problem type relies on HTTP status and `title` typically mirrors the status reason phrase (which may be localized). For domain-specific errors needing distinct client logic, publish **dedicated type URIs** or stable contracted codes.

### `code` Is Not a Mandatory Standard Member

An API can add:

```json
{
  "type": "https://api.example.test/problems/order-not-cancellable",
  "title": "Order cannot be cancelled",
  "status": 409,
  "code": "ORDER_NOT_CANCELLABLE",
  "currentState": "shipped"
}
```

`code` and `currentState` are **extensions**. RFC 9457 standardizes neither the field name `code` nor a universal error-code taxonomy. Hence you must clearly publish naming conventions, scope, values, meanings, and version compatibility in OpenAPI/docs.

You can use **only a stable `type`** if your app does not need a separate `code`. If using both, enforce a **consistent mapping** so one `type` never pairs with contradictory codes or vice versa.

### Watch `title` Stability

`title` is a short summary per **problem type**; avoid turning it into a string packed with specific IDs, amounts, or inputs. Occurrence-specific details belong in `detail` or extensions. Although `title` can be translated, clients **must never** rely on its exact text to identify error categories.

## 4. Anti-Pattern: Treating Wording as the API Contract

Example of a broken client:

```typescript
function handleError(error: { message: string }) {
  if (error.message === "Unable to cancel order") {
    showReturnFlow();
  } else if (error.message.includes("try again")) {
    retryImmediately();
  } else {
    showGenericError();
  }
}
```

There are dozens of ways this breaks:

- Server edits punctuation, shifts tone, or rewords pronouns.
- App switches language.
- Service injects an ID or contextual note into the sentence.
- A translation happens to contain "try again" even though the error is non-retryable.
- An auth error message changes due to security policy.
- Staging and production use slightly different copy versions.

Replace with codes/machine fields:

```typescript
type ApiProblem = {
  type?: string;
  status?: number;
  code?: string;
  title?: string;
  detail?: string;
  currentState?: string;
  requestId?: string;
};

function handleProblem(problem: ApiProblem) {
  switch (problem.code) {
    case "ORDER_NOT_CANCELLABLE":
      showReturnFlowIfAllowed();
      break;
    case "STALE_RESOURCE":
      promptReloadBeforeRetry();
      break;
    case "RATE_LIMITED":
      followRetryPolicyAndRetryAfter();
      break;
    default:
      showGenericErrorWithReference(problem.requestId);
  }
}
```

This is illustrative TypeScript pseudocode. `RATE_LIMITED` is meaningful only under the example contract; `Retry-After` is a **response header** to parse when provided, never buried inside `detail`. Clients must still check **HTTP status, method, idempotency, retry limits, and permissions** before automatically resending requests.

**Principle:** Changing a translation must be a display-content update, never a business-logic update.

## 5. Designing a Stable Error Code Taxonomy

A good error code has a **stable identifier** and clear documentation so consumers know how to react.

Illustrative system-defined codes:

| Code | Illustrative HTTP Status | Stable Meaning | Typical Appropriate Client Behavior |
|---|---|---|---|
| `INVALID_INPUT` | `400` or `422` per convention | Request violates data rules | Show per-field errors, fix input |
| `ORDER_NOT_CANCELLABLE` | `409` | Order cannot be cancelled via this action | Stop action, steer to valid options |
| `STALE_RESOURCE` | `412` | `If-Match` condition failed | Re-GET, evaluate update |
| `PAYMENT_METHOD_REJECTED` | `422` or contract code | Payment method not accepted | Request another method if safe |
| `QUOTA_EXCEEDED` | `429` or `403` per quota policy | Plan/permission or rate quota exceeded | Inspect quota type before retrying |
| `RATE_LIMITED` | `429` | Temporarily rate-limited | Backoff/`Retry-After`, do not burst |
| `DEPENDENCY_TEMPORARILY_UNAVAILABLE` | `503` | Dependent service temporarily unresponsive | Bounded retry if operation is safe |
| `RESOURCE_NOT_FOUND` | `404` | Resource not found within caller's visibility | Verify ID/permissions, stop guessing |
| `ACCESS_DENIED` | `403` | Action denied by permissions | Do not retry endlessly with same permissions |

This table shows **one design option**; exact HTTP statuses depend on the contract. Never name error codes after a spoken language, such as `DON_HANG_KHONG_THE_HUY`, just because the main UI is Vietnamese. Pick **language-neutral identifiers** (typically ASCII uppercase snake case), then document exact meanings in every supported language.

### Code Naming Criteria

1. **Semantics over internal mechanics:** `ORDER_NOT_CANCELLABLE` beats `SERVICE_17_IF_421`.
2. **No translated phrases:** avoid `KHONG_THE_HUY_DON` and phrasing-dependent names.
3. **No dynamic values in codes:** use `ORDER_LIMIT_EXCEEDED` with `limit: 20`, never `ORDER_LIMIT_EXCEEDED_20`.
4. **Never repurpose codes for new meanings:** major policy shifts need new codes or versioning.
5. **One code — one describable handling condition:** do not lump auth, payment, and state conflicts into `SOMETHING_WRONG` if clients must distinguish them.
6. **Define scope:** API-wide, per-domain, or per-operation? Prevent colliding meanings.
7. **Documented and tested:** every published code lists trigger conditions, statuses, and handling guidance.

You do not need thousands of ultra-granular codes for transient quirks. Granularity should serve **rational consumer decisions**, not mirror every internal exception.

## 6. Separating Public Error Codes from Translation Keys

A system can maintain three distinct internal concepts:

```text
Public error code:     ORDER_NOT_CANCELLABLE
Problem type:          https://api.example.test/problems/order-not-cancellable
Internal message key:  errors.order.cancel.notAllowed
```

`ORDER_NOT_CANCELLABLE` is **the contract with consumers**. `errors.order.cancel.notAllowed` is **an internal localization catalog key**; the backend can switch from JSON files to a localization platform, rename keys, or reorganize messages without touching the public code.

Example catalog:

```json
{
  "vi": {
    "errors.order.cancel.notAllowed.title": "Không thể hủy đơn hàng",
    "errors.order.cancel.notAllowed.detail": "Đơn hàng đã vượt qua giai đoạn cho phép hủy."
  },
  "en": {
    "errors.order.cancel.notAllowed.title": "Order cannot be cancelled",
    "errors.order.cancel.notAllowed.detail": "The order is beyond the stage where cancellation is allowed."
  }
}
```

Note: this is an illustrative catalog structure, **not** an API response. Clients receive `code` and translated text without knowing internal translation keys. If an app prefers **client-side translation**, it can map `code` to its own local resource keys; that is an **architectural choice**, not an HTTP constraint.

### One Code Can Have Several Valid Sentences

`ORDER_NOT_CANCELLABLE` could render as:

- Short summary: "Order cannot be cancelled."
- Detailed explanation: "The order has been handed to the carrier."
- Guidance: "You may request a return after delivery, if eligible."

These sentences serve **different display contexts**. Never change the code merely to adjust tone or placement. Conversely, if the error meaning shifts from "already shipped" to "insufficient permission," that cannot be treated as a mere copy change.

## 7. `Accept-Language`: Clients Express Language Preferences

`Accept-Language` is a request header stating which **content language** the client prefers when the server can choose. It **does not specify data format**.

Example:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi-VN, vi;q=0.9, en;q=0.5
```

Here:

- `Accept: application/json` specifies the response **media type**.
- `Accept-Language` states **preferred languages**, e.g., Vietnamese first, then English.
- Response `Content-Type` remains `application/json` or `application/problem+json`.
- If the response content uses Vietnamese, `Content-Language: vi` or `vi-VN` fits depending on the exact variant generated.

**`Accept-Language` is a preference, not identity, nationality, or an authorization mechanism.** Servers must never blindly infer roles, jurisdictions, access rights, or currency from a client-supplied header.

### Quality Value `q`

`Accept-Language` can list multiple language ranges with preference weights:

```http
Accept-Language: vi-VN, vi;q=0.8, en;q=0.6
```

- Omitting `q` normally defaults to **priority 1**.
- `q=0` indicates that range is **not acceptable** by preference.
- Servers should use **principled matching and locale selection**, rather than naively splitting on commas and taking the first token.
- Tags like `vi` and regional `vi-VN` are related yet not **always** identical; publish an explicit fallback policy.

For example, if the server supports `vi` and `en` and receives `vi-VN, vi;q=0.8, en;q=0.5`, it can fall back to `vi` when `vi-VN` is absent per defined rules.

### What If the Client Omits `Accept-Language`?

HTTP defines no single universal default language across all APIs. Servers pick via **contract or configuration**, such as defaulting to `en` or to the authenticated user's saved preference if published.

Never assume a Vietnamese IP always wants Vietnamese or that every client sends the header. Server-to-server background jobs may have no concept of end-user language.

## 8. `Content-Language`: Server Declares the Actual Language Used

`Content-Language` is a response header indicating the **natural language of the returned representation**. It need not copy `Accept-Language` verbatim when the server falls back.

Example:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Accept-Language: fr-CA, en;q=0.5
Accept: application/json
```

Suppose the API does not yet support French and falls back to English:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Content-Language: en
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/order-not-cancellable",
  "title": "Order cannot be cancelled",
  "status": 409,
  "code": "ORDER_NOT_CANCELLABLE"
}
```

`Content-Language: en` states **the actual translation returned is English**, not the client's top preference. When the server lacks reliable language info or the representation contains no natural-language content to specify, do not fabricate the header as filler.

### Mixed-Language Content

A response can contain both user-entered data and server error messages. `Content-Language` does not mean every string inside the JSON is translated. Example:

```json
{
  "code": "INVALID_INPUT",
  "title": "Invalid input",
  "fieldErrors": [
    {
      "field": "/profile/displayName",
      "code": "TOO_LONG",
      "message": "Display name must contain no more than 80 characters."
    }
  ],
  "submittedValue": "Ha Noi"
}
```

`"Ha Noi"` is user data, not a translatable catalog string. Identifiers such as `field`, `code`, `currentState`, SKUs, IDs, or currency codes **must never be translated** just because `Content-Language` is set.

## 9. Designing Predictable Fallback and Language Policies

An API must answer at least five questions:

1. **Which languages are supported?** E.g., `vi`, `en`.
2. **How do clients select language?** `Accept-Language`, user profile settings, or both in precedence order?
3. **What happens when a regional variant is missing?** `vi-VN → vi`, `en-AU → en` per policy.
4. **What happens for unsupported languages?** Pick the published default language.
5. **What happens if a translation key is missing?** Use the base/fallback language and emit an internal alert; never alter the error code.

Example selection flow:

```mermaid
flowchart TD
    A["Request has Accept-Language?"] --> B{"Supported acceptable<br/>language match found?"}
    B -->|Yes| C["Select locale per rules<br/>and matching catalog"]
    B -->|No| D["Apply fallback policy<br/>e.g., en"]
    C --> E{"All title/detail keys present?"}
    D --> E
    E -->|Yes| F["Build translated messages"]
    E -->|No| G["Use vetted fallback strings<br/>and log catalog gap"]
    F --> H["Keep status/type/code intact<br/>emit actual Content-Language"]
    G --> H
```

**This diagram is an illustrative policy**, not a mandatory `Accept-Language` parsing algorithm. Real implementations require proper language-range parsing, `q`-values, wildcards, standard library matching, and product rules.

### Missing Translations Must Never Mutate the Error Into Another Error

If the Vietnamese catalog lacks `errors.order.cancel.notAllowed.detail`, the server **must not** turn `ORDER_NOT_CANCELLABLE` into `INTERNAL_ERROR` just for a missing translation. Instead:

- Keep the original error's **status, type, and code**.
- Serve the approved fallback translation.
- Emit an internal metric like `missing_translation{locale="vi", code="ORDER_NOT_CANCELLABLE"}`, watching cardinality.
- Fix the catalog through the localization release pipeline.

If the entire translation catalog suffers a severe outage, serve a safe generic message without **leaking internal errors or arbitrarily changing business error identifiers**.

### Language Preferences and Authentication Errors

On authenticated endpoints, `401`/`403` messages must uphold consistent security policies. A Vietnamese response must not leak "this email account exists yet is unactivated" if the English version intentionally returns a generic message to stop account enumeration. **Every translation must preserve the exact authorized disclosure boundary**, not just sentence tone.

## 10. Two Localization Strategies: Server-Translated or Client-Translated?

Multiple valid architectures exist depending on consumers and product needs.

| Architecture | What Does Server Return? | Pros | Risks / Costs |
|---|---|---|---|
| **Server-side localization** | Stable code + translated `title`/`detail` | Simpler consumers, centralized translations | Server handles locales, caching, message standardization |
| **Client-side localization** | Code + structured data; client chooses app copy | Consistent, personalized UI; client controls language directly | Every client needs a catalog and must handle new codes |
| **Hybrid** | Code + server message + field data; client may override copy | Flexible across web/mobile/server-to-server | Needs source-of-truth rules and fallbacks to avoid contradictions |

### When Server Translates

```json
{
  "code": "ORDER_NOT_CANCELLABLE",
  "title": "Không thể hủy đơn hàng",
  "detail": "Đơn hàng đã bàn giao cho đơn vị vận chuyển."
}
```

The server owns the catalog and can update wording without altering codes. Partner systems typically read **`Content-Language`** to know which language arrived, while still basing program decisions on `code`.

### When Client Translates

```json
{
  "code": "ORDER_NOT_CANCELLABLE",
  "currentState": "shipped",
  "requestId": "req_7f91"
}
```

The client maps `code` into its own catalog for display. Still, if an API advertises `application/problem+json`, design responses around Problem Details required/recommended members with meaningful fields. Servers can provide safe default `type`/`title` alongside `code` while clients still translate from `code`.

### Choosing by Integration Environment

- **Multi-language web/mobile apps with rich UX copy:** often cleaner when clients own presentation copy.
- **Partner integrations or automation:** machine codes and structured metadata come first; human text aids ops yet shouldn't be required for logic.
- **Server-originated notifications (email, SMS, error pages):** server usually translates using the verified recipient's language.
- **Multi-team autonomous ecosystems:** hybrid works well, backed by a **shared error-code taxonomy** and strict governance.

Not every endpoint has to pick the exact same strategy, yet **the primary path for machine clients to identify errors must remain consistent**.

## 11. Per-Field Validation Errors: Keeping Field Codes and Paths Stable

Validation is where messages often hold highly specific info. Example:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/problem+json
Accept-Language: vi
```

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Content-Language: vi
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/input-invalid",
  "title": "Dữ liệu đầu vào không hợp lệ",
  "status": 422,
  "code": "INVALID_INPUT",
  "fieldErrors": [
    {
      "field": "/items/0/quantity",
      "code": "MUST_BE_POSITIVE",
      "message": "Số lượng phải lớn hơn 0.",
      "params": {"minimumExclusive": 0}
    },
    {
      "field": "/shippingAddress/postalCode",
      "code": "INVALID_FORMAT",
      "message": "Mã bưu chính không đúng định dạng."
    }
  ]
}
```

In this example:

- `fieldErrors` is a **custom extension array defined by this API**, not a standard RFC 9457 field.
- `field` uses **JSON Pointer syntax** locating the problematic data.
- Request-level `code` (`INVALID_INPUT`) identifies the **error category**.
- `fieldErrors[i].code` identifies the **specific violation type** (`MUST_BE_POSITIVE`, `INVALID_FORMAT`).
- `message` can be localized; `field`, `code`, and `minimumExclusive` are machine data and **never translated**.
- `params` supplies structured values so clients can format messages in their own locale.

### Avoid Using Prose Sentences to Identify Faulty Fields

Do not force clients to parse:

> "Product 1 quantity field must be greater than 0"

to extract index or rule type. The display sentence could change languages or rephrase "Product 1" as "First item."

Instead, clients rely on:

```json
{
  "field": "/items/0/quantity",
  "code": "MUST_BE_POSITIVE",
  "params": {"minimumExclusive": 0}
}
```

Paths remain tied to the **public request schema**; renaming `items` to `lines` requires compatibility review. If lists can be reordered or clients need to pinpoint lines by ID, consider including a business-meaningful `itemId` or `lineId` rather than relying solely on indices.

### Fields with Special Characters

Under JSON Pointer, property names containing `/` or `~` must be escaped:

```text
/metadata/a~1b   -> key "a/b"
/metadata/x~0y   -> key "x~y"
```

Servers must define `field` accurately, avoiding internal database column paths that do not match the consumer's request payload.

## 12. Parameterized Messages: Translate Structure, Not Arbitrary String Concatenation

A code `QUANTITY_LIMIT_EXCEEDED` may need to display the allowed maximum. Never mint distinct codes per number such as `QUANTITY_LIMIT_EXCEEDED_20`.

Structured data:

```json
{
  "code": "QUANTITY_LIMIT_EXCEEDED",
  "field": "/items/0/quantity",
  "params": {
    "maximum": 20,
    "requested": 35
  },
  "message": "Số lượng tối đa cho phép là 20."
}
```

When translated into English:

```json
{
  "code": "QUANTITY_LIMIT_EXCEEDED",
  "field": "/items/0/quantity",
  "params": {
    "maximum": 20,
    "requested": 35
  },
  "message": "The maximum allowed quantity is 20."
}
```

**`code`, `field`, and `params` retain identical semantics**; only `message` changes language. Apps can render their own message from `code` + `params`. Bound `params` values and sizes and name keys clearly to avoid injecting arbitrary client input.

### Pluralization and Locale Formatting

Never concatenate fixed fragments like:

```typescript
const message = count + " errors found";
```

English, Arabic, and many languages have distinct singular/plural rules. For display messages, use a localization framework supporting **plural rules**, **named placeholders**, locale-aware number/date/currency formatting, and phrase reordering—such as ICU MessageFormat or equivalent i18n tooling per organizational standards.

Example parameterized model:

```json
{
  "code": "VALIDATION_ERROR_COUNT",
  "params": {"count": 3}
}
```

Do not mash all three errors into one hard-to-parse sentence. Return separate `fieldErrors` so clients can highlight fields, group items, move keyboard focus, and support accessibility.

### Formatting Parameters Is Not Business Semantics

Amount `250000` and `currency: "VND"` are machine data. Display formatting ("250.000 ₫" or "₫250,000") varies by locale/audience without **altering the numeric value or currency**. Error code `AMOUNT_EXCEEDS_LIMIT` stays identical.

Likewise, exchange timestamps in clear timezone-aware machine formats while letting locale and context determine how dates render for users—never by translating field names or enum state values.

## 13. Language Must Not Drive Retries or Business Workflows

This is a vital boundary in integration APIs.

**Wrong:** client scans the message and auto-retries if it sees "please try again."

**Right:** client combines **HTTP status**, **error code**, **protocol headers**, and **operation safety/idempotency**.

Example:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Content-Language: vi
Retry-After: 30

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Đã vượt giới hạn yêu cầu",
  "status": 429,
  "code": "RATE_LIMITED",
  "detail": "Vui lòng thử lại sau."
}
```

Clients rely on `429` and `Retry-After: 30` per HTTP rules, never scraping seconds from `detail`. `Retry-After` can be seconds or an HTTP-date; clients must parse properly and enforce their own backoff/caps.

An English response may say "Please try again later," yet machine behavior **must remain identical**.

### Action Distinction Table

| Status / Code | What Can Be Done? | Notes |
|---|---|---|
| `400 / INVALID_INPUT` | Prompt to fix payload | Do not retry identical request indefinitely |
| `401` | Run proper authentication flow | Never rely on "token expired" text; follow auth contract |
| `403 / ACCESS_DENIED` | Stop or request valid permissions | Never switch to retrying just because translation says "try again" |
| `409 / ORDER_NOT_CANCELLABLE` | Suggest another flow if eligible | Never convert automatically into DELETE order |
| `412 / STALE_RESOURCE` | Re-GET then re-evaluate update | Never replay stale patch blindly |
| `429 / RATE_LIMITED` | Backoff, honor `Retry-After` | Avoid retry storms |
| `503 / DEPENDENCY_TEMPORARILY_UNAVAILABLE` | Conditional retry | Needs idempotency/reconciliation for POST/PATCH |

**No error code or translation automatically makes retries safe.** A payment-creating POST may have committed before the response dropped. Clients need idempotency keys, status queries, or reconciliation before resending.

## 14. Security: Translate Messages Without Translating Disclosure Levels

Error localization is not merely literal word translation. Every language must obey **the exact same security policy**.

### Do Not Expose Sensitive Data via `detail`

**Avoid:**

```json
{
  "code": "AUTHENTICATION_FAILED",
  "detail": "Password 'hunter2' for user alice@example.test is incorrect"
}
```

Such messages leak secrets into logs, analytics, crash reports, and screens. A safer response:

```json
{
  "type": "https://api.example.test/problems/authentication-failed",
  "title": "Authentication failed",
  "status": 401,
  "code": "AUTHENTICATION_FAILED",
  "detail": "The provided credentials could not be verified."
}
```

With HTTP authentication schemes, `401` responses must fulfill appropriate `WWW-Authenticate` requirements; Problem Details bodies do not replace auth protocols. Exact handling depends on the scheme and API policy.

### Account Enumeration and Divergent Messages

If one language says "Account does not exist" while another says "Incorrect password," the two translations disclose **different amounts of information** and enable account enumeration. Design **one shared public disclosure tier**, keeping wording consistently generic across all locales where security demands it.

### Never Reflect Unchecked Input

Never inject raw client-supplied strings directly into HTML/UI as trusted markup. Example `detail`:

```text
Invalid value: <script>alert(1)</script>
```

When rendering in browsers, clients must treat messages as **untrusted text**, escaping/sanitizing for the output context to prevent HTML injection. Servers should also cap lengths and redact sensitive inputs when building messages.

### Internal Errors Are Not User Copy

Database exception text, internal URLs, stack traces, hostnames, SQL, or tokens must never appear in public `detail`, even translated. Return stable codes and safe wording; use `requestId`/trace IDs so operations can inspect access-controlled internal logs.

## 15. Cross-Language Logs, Metrics, and Operational Support

Multi-language systems break down if incidents are aggregated by **message strings**.

Consider three sentences:

- "Không thể hủy đơn hàng."
- "Order cannot be cancelled."
- "Impossible d'annuler la commande."

Counting each sentence as a distinct error fragments one root issue across dashboards. Log and aggregate by **stable machine fields**.

Illustrative operational event:

```json
{
  "timestamp": "2026-11-27T08:45:00Z",
  "service": "order-api",
  "route": "POST /v1/orders/{orderId}/cancel",
  "httpStatus": 409,
  "errorCode": "ORDER_NOT_CANCELLABLE",
  "problemType": "https://api.example.test/problems/order-not-cancellable",
  "requestId": "req_7f91",
  "traceId": "8bc1a0d4c09e48d1a234a62f95a2a03c",
  "locale": "vi-VN"
}
```

Log schemas are not universally standardized. Specifically:

- Metrics should use **low-cardinality** labels like `errorCode`, `route template`, `httpStatus`.
- **Never use `detail`, raw URLs with IDs, user inputs, or `requestId`** as metric labels, which blow up cardinality and risk leaking sensitive data.
- `requestId`/`traceId` assist tracing in access-controlled logs; they are not business error identifiers.
- Measuring error rates by locale helps **when diagnosing i18n**, though never infer an error affects only one country if locale is an app setting.
- Avoid logging full `Accept-Language` headers needlessly, as they expose user preferences and increase personal data collection.

### Translation Quality Is Measurable Too

Metrics or build checks can catch:

- Missing translation keys for a published error code in a supported locale.
- Missing or mismatched placeholders like `maximum` or `count`.
- Translations exceeding UI length budgets.
- Broken punctuation, Unicode, or grammar.
- `401`/`403` translations leaking more information than the source text.

These are **content quality** issues, never reasons to alter `code`.

## 16. `Vary`, Caching, and Language Negotiation Boundaries

If the same URI can return different representations depending on `Accept-Language` and that response **is cached**, caches must know this header affects representation selection.

Example with cacheable public error docs, if language actually varies by request:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept-Language
Cache-Control: public, max-age=300

{"code":"HELP_EXAMPLE","message":"Ví dụ bằng tiếng Việt"}
```

`Vary: Accept-Language` lets caches segregate appropriate variants rather than serving Vietnamese responses to English requests.

However, **most business error responses carry personal or permission-scoped data** and must not be publicly cached merely because `Vary` is present. For errors carrying order/user data, `Cache-Control: no-store` is generally the safer choice here. `Vary` never substitutes for cache security or authorization policies.

### Independent Negotiation Dimensions

| Header | Role |
|---|---|
| `Accept` (request) | Which media type client desires, e.g. `application/problem+json` |
| `Accept-Language` (request) | Which content language client prefers |
| `Content-Type` (response) | Actual format of the body |
| `Content-Language` (response) | Actual natural language used in content |
| `Vary` (response) | Which request headers affect representation selection and cache keys |

An `application/problem+json` response remains JSON even when `Content-Language: vi`. Machine fields such as `code`, `type`, `status`, and `field` do not change under language negotiation.

When `Accept` does not support the error format, servers need predictable fallback rules; never assume every client parses Problem Details JSON if a client only accepts XML. You can document that **error responses use `application/problem+json`** and clients must support it, or support alternative error representations carrying identical stable machine codes.

## 17. Contract Versioning: Copy Edits vs. Changing Error Code Semantics

Define compatibility tiers prior to release:

| Change | Usually Affects Client Logic? | Handling Guidance |
|---|---|---|
| Fixing a typo in Vietnamese `detail` | **No**, if clients obey contract | Safe to update translation |
| Rewording English `title` | No for clients not parsing strings | Check UI/snapshot tests |
| Adding a new language | Usually no | Add catalog entries, test fallback |
| Adding optional `requestId` field | Usually no if consumers accept extensions | Publish field, avoid breaking old schemas |
| Adding a new error code | Possibly for clients locked to fixed lists | Anticipate unknown codes and fall back |
| Renaming `ORDER_NOT_CANCELLABLE` to another code | **Yes** | Requires migration/deprecation/versioning |
| Keeping old code while changing business meaning | **Yes**, dangerous | Never reuse; create a new code/type instead |
| Changing `409` to `200` with error in body | **Yes**, breaks HTTP semantics | Avoid; treat as a versioned breaking change |
| Changing `fieldErrors` structure or field path syntax | Yes | Assess client forms/SDKs, version/migrate |
| Changing status mapped to a code due to new policy | Possibly | Announce and test with consumers |
| Changing public `type` URI | Possibly | Maintain redirects/docs and migration if needed |

### Clients Must Handle Unknown Codes

You can never assume every client upgrades the instant an API adds an error code. A resilient client:

```typescript
function renderApiError(p: ApiProblem) {
  const messageByCode: Record<string, string> = {
    ORDER_NOT_CANCELLABLE: "Unable to cancel order.",
    STALE_RESOURCE: "Data has changed. Please reload."
  };

  return (p.code && messageByCode[p.code])
    ?? p.detail
    ?? "An error occurred. Please try again or contact support.";
}
```

This snippet illustrates display fallback in an app. In practice, **never display untrusted `detail` blindly** if the server is untrusted or content could be sensitive; sanitize and render strictly as plain text. Separate action logic from display-string selection. On unknown codes, clients should fall back safely by HTTP status rather than guessing business actions.

## 18. Implementation Example: Separating Catalog, Codes, and Responses

Framework-agnostic TypeScript pseudocode illustrating a mapping layer:

```typescript
type PublicErrorCode =
  | "ORDER_NOT_CANCELLABLE"
  | "STALE_RESOURCE"
  | "INVALID_INPUT";

type ErrorDefinition = {
  status: number;
  problemType: string;
  titleKey: string;
  detailKey: string;
};

const ERROR_DEFINITIONS: Record<PublicErrorCode, ErrorDefinition> = {
  ORDER_NOT_CANCELLABLE: {
    status: 409,
    problemType: "https://api.example.test/problems/order-not-cancellable",
    titleKey: "errors.order.cancel.title",
    detailKey: "errors.order.cancel.detail"
  },
  STALE_RESOURCE: {
    status: 412,
    problemType: "https://api.example.test/problems/stale-resource",
    titleKey: "errors.stale.title",
    detailKey: "errors.stale.detail"
  },
  INVALID_INPUT: {
    status: 422,
    problemType: "https://api.example.test/problems/invalid-input",
    titleKey: "errors.invalidInput.title",
    detailKey: "errors.invalidInput.detail"
  }
};

// Pseudocode: resolveLocale must use a reliable language-range/q parser
// and the application's locale/fallback policy.
function makeProblem(
  code: PublicErrorCode,
  acceptLanguage: string | undefined,
  requestId: string
) {
  const definition = ERROR_DEFINITIONS[code];
  const locale = resolveLocale(acceptLanguage, ["vi", "en"], "en");
  const title = translate(definition.titleKey, locale);
  const detail = translate(definition.detailKey, locale);

  return {
    httpStatus: definition.status,
    headers: {
      "Content-Type": "application/problem+json",
      "Content-Language": locale,
      "Cache-Control": "no-store",
      "X-Request-ID": requestId
    },
    body: {
      type: definition.problemType,
      title,
      status: definition.status,
      detail,
      code,
      requestId
    }
  };
}
```

`resolveLocale` and `translate` here are **conceptual stubs**, not built-in helpers. When implementing:

- Use a proper language parser/matcher handling `q`, wildcards, supported lists, and fallbacks.
- Validate catalogs at build/deploy time; never crash public responses over a missing key.
- Emit only **codes from the public catalog**; map unhandled technical exceptions to a safe generic error.
- Never let locale change `status`, `problemType`, or `code`.
- When returning occurrence-specific data, add clearly typed fields and data-hiding policies.
- Drive retry/auth logic strictly from statuses and headers, never `title`/`detail`.

### Error Message Sequence Diagram

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Domain service
    participant L as Localization catalog
    C->>A: Request + Accept-Language: vi-VN
    A->>D: Execute operation and check rules
    D-->>A: Domain error: ORDER_NOT_CANCELLABLE
    A->>A: Map code -> 409 + stable type
    A->>L: Fetch title/detail by locale and fallback
    L-->>A: Vetted Vietnamese strings
    A-->>C: 409 Problem Details<br/>stable code, Vietnamese text
    Note over C: Logic uses code/status<br/>UI displays title/detail
```

Translation affects **representation only**, never the conditions under which the domain service raises an error. Switching locale to `en` must yield the exact same business decision.

## 19. OpenAPI: Publishing Stable Codes and Localizable Fields

An abbreviated OpenAPI spec can declare Problem Details and extensions as follows:

```yaml
components:
  schemas:
    ApiProblem:
      type: object
      description: >
        Problem response. Codes and type URIs are stable identifiers
        and MUST NOT be translated. Title/detail may be localized.
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri-reference
          description: Stable public problem-type identifier
        title:
          type: string
          description: Localized human-readable summary
        status:
          type: integer
          description: HTTP status of the original error response
        detail:
          type: string
          description: Localized human-readable occurrence detail
        instance:
          type: string
          format: uri-reference
        code:
          type: string
          description: Stable machine-readable application error code
          example: ORDER_NOT_CANCELLABLE
        requestId:
          type: string
          description: Diagnostic reference; not an error type
    FieldError:
      type: object
      required: [field, code]
      properties:
        field:
          type: string
          description: JSON Pointer into the request document
        code:
          type: string
          description: Stable per-field validation error code
        message:
          type: string
          description: Optional localized presentation text
        params:
          type: object
          additionalProperties: true
paths:
  /v1/orders/{orderId}/cancel:
    post:
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
        - name: Accept-Language
          in: header
          schema:
            type: string
      responses:
        '409':
          description: Order cannot be cancelled in its current state
          headers:
            Content-Language:
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
```

This is an **illustrative skeleton**, not complete production OpenAPI: a full contract needs request bodies, authentication, other responses, `fieldErrors` wiring, locale selection/fallback rules, code catalogs, and compatibility docs. `format: uri-reference` helps only if schema tooling validates it as expected; never rely on schemas alone to enforce semantics.

### Write Error Code Entries as Behavioral Contracts

For each public code, include an entry:

```text
Code: ORDER_NOT_CANCELLABLE
Problem type: https://api.example.test/problems/order-not-cancellable
HTTP status: 409
Meaning: An order cannot be cancelled through this operation
         in its current lifecycle state.
When: The server rejects a cancel action due to order state.
Client action: Do not blindly retry; refresh order state and
               show alternatives if available.
Localized text: vi, en (server chooses fallback per policy).
Stable extensions: currentState, requestId.
```

The documentation prose can be written in any language, provided **identifiers and public meanings remain unchanged** when translating docs.

## 20. Testing Localization and Error Contracts

A multi-language API requires **two-way testing**: translation correctness and machine-behavior invariance.

### Recommended Test Matrix

| Scenario | Expectation |
|---|---|
| Same error under `Accept-Language: vi` and `en` | Identical HTTP status, `type`, `code`, and machine extensions; translated text valid |
| Reword Vietnamese `detail` | Client still takes the exact same branch via `code` |
| Empty `Accept-Language` | Selects published default |
| Unsupported locale, e.g. `fr-CA` | Consistent fallback; `Content-Language` reflects actual returned copy |
| `q=0` and multiple language ranges | Parser/matcher honors acceptability per policy |
| Missing catalog key | Does not mutate business error into another code; falls back and emits metric |
| Field errors across multiple languages | `field`, `code`, `params` stay identical; `message` translates |
| Long Unicode values or special characters | Valid UTF-8 JSON, safe UI rendering, no broken string truncation |
| Input containing HTML/script tags | No XSS; no sensitive data leaked |
| `401`/`403` across every locale | Identical security disclosure limits and required headers |
| Retryable errors `429`/`503` | Client follows status/headers, never the words "try again" |
| Unknown error code | Client falls back safely without crashing |
| Accidental change to problem type/`code` | Contract tests flag breaking change |
| Public cache with locale variants | `Vary` and cache policies prevent serving wrong language |
| Errors carrying orderId/userId | Never publicly cached or leaked across users |
| External service throws technical exception | API maps to safe public code without leaking stack trace |

### Property-Based Test: Invariance Across Locales

When a business condition has a fixed error outcome, assert invariants like:

```typescript
for (const locale of ["vi", "vi-VN", "en", "en-US"]) {
  const response = await cancelShippedOrder({
    orderId: "ord_2048",
    acceptLanguage: locale
  });

  assert(response.status === 409);
  assert(response.body.code === "ORDER_NOT_CANCELLABLE");
  assert(
    response.body.type ===
      "https://api.example.test/problems/order-not-cancellable"
  );
  assert(response.body.currentState === "shipped");
  // title/detail may differ per translation and fallback.
  // Verify Content-Language matches the ACTUALLY selected locale.
}
```

This is pseudocode; each request may carry a distinct `requestId`, so **never assert exact full-body equality**. If the server falls back `vi-VN → vi`, tests must not force `Content-Language` to mirror the raw client header verbatim.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using message text in `if` checks | Translation edits break logic | Use stable code/type |
| Translating `code` to `DON_HANG...` | Multi-language clients must handle multiple codes per error | Never translate machine identifiers |
| Using `title` as error identifier | Breaks Problem Details localization | Use `type` or extension `code` |
| Returning `500` with localized prose for all errors | Clients cannot separate validation, auth, conflict, server errors | Use proper HTTP statuses and error taxonomy |
| Mapping the same `code` to different statuses per locale | Breaks retry and SDK behavior | Keep status/code independent of translations |
| Changing error codes just for copyedits | Needless breaking changes | Separate public codes from translation keys |
| Embedding dynamic quantities/IDs in codes | Code and telemetry explosion | Put dynamic values into structured `params` |
| Returning prose validation errors without paths/codes | Clients must parse natural language | Return `fieldErrors` with field/code/params |
| Echoing `Accept-Language` blindly into `Content-Language` | Header lies during fallbacks | Return the actual selected language |
| Inferring permissions/currency from IP or locale | Wrong business logic, security risk | Separate locale from auth, tax, and business policy |
| Publicly caching user/order errors because `Vary` is set | Information leak | Enforce proper `Cache-Control` and auth policies |
| Aggregating logs/metrics by translated `detail` | Dashboards split by language and leak data | Count by status/type/code and route templates |
| Lacking fallback when new codes appear | Old clients crash | Safe default handling branch |
| `401`/`403` translation leaks more than source | Account enumeration | Audit identical disclosure levels across all locales |
| Passing external exceptions straight to users | Exposes hosts, queries, tokens, stack traces | Map to public errors plus internal correlation IDs |

## 22. Scenario Exercises

Suppose an order API uses Problem Details supporting Vietnamese and English, where public codes `ORDER_NOT_CANCELLABLE`, `INVALID_INPUT`, `STALE_RESOURCE`, and `RATE_LIMITED` carry the meanings from earlier sections.

**Q1.** A client writes `if (error.detail === "Không thể hủy đơn hàng")` to open the return workflow. When copy updates to "Đơn hàng này không được phép hủy", what fails and how do you fix it?

**Q2.** Two responses share `status: 409`, `type`, and `code`, yet have Vietnamese vs. English `title`s. Are they two different error types?

**Q3.** When translating messages to Vietnamese, should `code: "STALE_RESOURCE"` change to `"DU_LIEU_CU"`? Why or why not?

**Q4.** A client sends `Accept-Language: fr-CA, en;q=0.5`; the API lacks French and supports English. If fallback selects English, what language should the response declare?

**Q5.** A form submits `quantity = -1`. The API returns "Số lượng phải lớn hơn 0" without any field code/path. How can the contract improve?

**Q6.** Client receives `429`, `Retry-After: 30`, and Vietnamese body saying "Vui lòng thử lại sau." Where should the client get the wait duration?

**Q7.** A team renames `ORDER_NOT_CANCELLABLE` to `CANNOT_CANCEL_ORDER` for naming consistency while keeping the message unchanged. Is this just a wording edit?

**Q8.** For a nonexistent account, the English app returns "Invalid credentials" while the Vietnamese app returns "Không tìm thấy email này." What is the risk?

**Q9.** An API must communicate a maximum quantity of 20. Is `QUANTITY_LIMIT_EXCEEDED_20` or `QUANTITY_LIMIT_EXCEEDED` with `params.maximum = 20` better?

**Q10.** A response has `Content-Type: application/problem+json` and `Content-Language: vi`. Should the client translate `code` and `currentState` into Vietnamese?

**Q11.** A dashboard counts errors by `detail` strings. After launching 5 locales, displayed error categories quintuple for a single business condition. How should telemetry change?

**Q12.** An old client encounters an unfamiliar error code with `status = 409`. Which fallback is safer: crash, parse `detail`, or handle generically by status and show a valid message?

### Suggested Answers

1. Wrong because **logic depends on translatable prose**. Match `code === "ORDER_NOT_CANCELLABLE"` or stable problem `type`; UI renders its own translation.
2. **No.** They are the exact same error type represented in different languages; per-occurrence `requestId`/`instance` may differ.
3. **No.** `STALE_RESOURCE` is a machine contract identifier; translation applies only to `title`/`detail` and human-facing labels.
4. `Content-Language: en` (or the actual English variant produced), **never** fake `fr-CA`. Fallback policy must be documented.
5. Return `INVALID_INPUT` with `fieldErrors`, each having `field: "/quantity"`, `code: "MUST_BE_POSITIVE"`, `params.minimumExclusive: 0`, and a localized message.
6. Rely on **`Retry-After`** alongside retry policy/backoff/idempotency, never parsing "try again later."
7. **No.** That is a **breaking change to a public error code**; maintain the old code, provide transition support, or version and migrate clients.
8. **Account enumeration / information disclosure**: the Vietnamese translation leaks whether the email exists. All locales must enforce the exact same safe disclosure level.
9. `QUANTITY_LIMIT_EXCEEDED` + `params.maximum = 20`: keeps the code stable, parameterizes data, and renders per locale.
10. **No.** `code` and `currentState` are machine values; `Content-Language` describes only the natural language of human text in the response.
11. Count by **`errorCode`/`type`, HTTP status, and route template**; treat locale as an optional analytical dimension and never use `detail` as a metric label.
12. **Apply safe fallback** by status/class and show an appropriate message; never crash or parse `detail` to guess actions.

## 23. Checklist Before Releasing a Multi-Language Error Contract

- [ ] Clearly separates **HTTP status**, `type`/`code`, human messages, and structured metadata.
- [ ] `code` and problem `type` are **untranslated stable identifiers** with documented meanings and versioning policy.
- [ ] `title`/`detail` are human-readable content, **never used as logic conditions**.
- [ ] All locales preserve identical semantics, statuses, permissions, and disclosure limits.
- [ ] Clear policies for `Accept-Language`, supported locales, `q`/fallback/default, and accurate `Content-Language`.
- [ ] Clients never infer auth, nationality, currency, or tax logic from `Accept-Language`.
- [ ] Validation errors provide `field`/`code` and `params`; per-field `message` is display text only.
- [ ] Translation templates use named placeholders, pluralization/locale formatting, and Unicode tests.
- [ ] `401`/`403`/`404` never leak sensitive details; unsafe input is never reflected raw into UIs.
- [ ] Retry behavior relies on status, code, headers, and idempotency; never parses words like "try again."
- [ ] Logging/metrics key on stable error codes; never log PII or create metric labels from raw messages.
- [ ] Caching uses `Vary` when appropriate and `Cache-Control` suitable for personal/permissioned data.
- [ ] OpenAPI documents `application/problem+json`, extension codes/`fieldErrors`, and response headers.
- [ ] Changes to `code`/`type`/error meanings undergo compatibility review; clients fall back on unknown codes.
- [ ] Contract tests verify identical error conditions across locales yield identical codes, statuses, and types.
- [ ] Missing translations never mutate business errors or leak stack traces to consumers.

**Conclusion:** In multi-language APIs, **error messages serve humans while error codes serve the contract between systems**. `title`, `detail`, and instructions can be translated into the user's actual language; **HTTP status, problem `type`, `code`, and machine fields must stay independent of translations**. Adding clear language negotiation, fallbacks, stable public error codes, structured field errors, and explicit security/retry rules enables an API to serve diverse clients and languages while staying reliable and compatible long-term.
