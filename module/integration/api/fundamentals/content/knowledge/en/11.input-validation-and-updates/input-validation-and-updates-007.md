# Input Normalization and the Risk of Altering Caller Intent

## 1. “Cleaner Data” Is Not Always “More Accurate Data”

An order system receives a creation request from a partner:

```http
POST /v1/orders HTTP/1.1
Host: orders.example.org
Content-Type: application/json

{
  "externalOrderId": "000123",
  "couponCode": "SAVE10",
  "deliveryNote": "  Để tại quầy lễ tân  ",
  "quantity": 1
}
```

A developer writes a function to “normalize everything” before running business checks:

- Convert `"000123"` into number `123` because it looks numeric.
- Lowercase every string: `"SAVE10"` → `"save10"`.
- Trim leading and trailing whitespace from every string.
- Turn empty strings and `null` into default values.

Each step may be done hoping to improve data quality, yet they **do not automatically preserve caller intent**. `"000123"` may be a distinct order ID from `"123"`; coupon codes may be case-sensitive; whitespace in a note may be intentionally entered; and `null` may request deleting a field in an update operation.

**Input normalization is an API contract decision, not merely a string-manipulation trick.** If a transformation changes the target resource, monetary amount, filter condition, identifier, access permissions, or update semantics, it can cause integration bugs even while requests still return HTTP `200` or `201`.

In the **Input Handling, Validation, and Updates** chapter of `INTEGRATION_API_FUNDAMENTALS`, we learn how to distinguish **validation**, **normalization**, **type conversion**, **sanitization**, **encoding**, and **business rules**, and then build an API ingestion pipeline that is both safe and does not arbitrarily rewrite consumer requests.

## 2. Distinguishing Operations Often Lumped Together as “Sanitize”

| Operation | Goal | Example | Risk when applied without contract |
| --- | --- | --- | --- |
| **Parsing** | Decode message per media type into structured data. | JSON bytes → object with `quantity: 1`. | Parsers differ on duplicate keys, large numbers, or bad encoding. |
| **Validation** | Determine if input meets types, ranges, constraints, and permissions. | `quantity` must be an integer from 1 to 100. | Checking format only while forgetting business logic or tenant scope. |
| **Normalization** | Bring representations **deemed equivalent by the contract** into a single form. | Username *specified case-insensitive* → canonical key. | Two genuinely distinct values get merged into one. |
| **Canonicalization** | Produce a standard representation for comparison, identification, or signing per specific rules. | Canonical key for email/domain or JSON per signing spec. | Signature mismatches, wrong cache keys, or identifier collisions. |
| **Type coercion** | Convert from one type to another. | `"1"` → `1`. | Turns identifiers into numbers, loses leading zeros, loses precision. |
| **Sanitization** | Remove or replace data deemed unwanted by policy. | Strip disallowed control characters from display fields. | Strips intentional content or hides input errors. |
| **Encoding/escaping** | Represent data safely for a target sink. | Encode a path segment; escape text for HTML output. | Confusing encoding with normalization; double-encode/double-decode. |
| **Business transformation** | Apply defined business domain rules. | Convert price from minor units to storage format. | Miscalculates money or decides on consumer's behalf. |

A useful rule:

> Normalize automatically only when the contract has explicitly defined the input values as **semantically equivalent**. When in doubt, preserve verbatim, validate, and reject as needed—do not silently “fix” inputs for the consumer.

### 2.1. Normalization Differs from Authentication and Authorization

Suppose an API receives `customerId: "C-001"`. Even if the client fixes casing or the server normalizes it into a lookup key, the server must still verify **whether the caller is authorized to access customer C-001**. No normalization replaces authentication, authorization, or object-level access control.

Likewise, stripping single quotes from customer names is not SQL injection protection; use **parameterized queries**. Stripping `<` and `>` from text is not a complete XSS strategy; **contextually encode at output time for HTML/attribute/URL/script contexts**, paired with appropriate rendering policies.

## 3. The Contract Must Decide Per Field Whether Transformation Is Allowed

Do not write a global “trim/lowercase/replace null” filter for every field. Rules must follow **the meaning of each field**.

| Field | Illustrative input | Potentially reasonable contract decision | Why |
| --- | --- | --- | --- |
| `externalOrderId` | `"000123"` | Keep as string; validate length and allowed characters. | Leading zeros may be part of the identifier. |
| `displayName` | `"  Nguyễn An  "` | May trim if UI/API states so; or keep verbatim in legal names. | Whitespace may be a typo or original data. |
| `username` | `"Alice_09"` | Lowercase only if the identifier is designed case-insensitive. | Uniqueness and login rules must align. |
| `couponCode` | `"SAVE10"` | Do not change case unless coupon codes are published case-insensitive. | May apply the wrong promotion. |
| `postalCode` | `"00123"` | Keep as string. | Not an arithmetic measure; leading zeros are meaningful. |
| `amountMinor` | `125000` | Integer in defined currency units. | Never round decimals into different money amounts silently. |
| `quantity` | `1` | Integer; do not auto-accept `"1"` unless a compatibility rule exists. | Coercion can mask consumer bugs. |
| `occurredAt` | `"2026-11-27T15:20:00+07:00"` | Parse to instant yet retain source/offset if needed. | Converting to UTC preserves instant yet drops original offset info. |
| `shippingNote` | `"Không gọi điện"` | Preserve content, cap size, handle safely on display. | Free text is not an identifier for case folding or stripping diacritics. |
| `tags` | `["vip","new","vip"]` | Keep order/duplicates or deduplicate **per published resource model**. | An array may be a list, not necessarily a set. |

Schema definitions specify data types, yet **cannot express all normalization rules**. APIs should state explicitly: “This field is case-sensitive”, “This field is trimmed at both ends”, “Phone numbers are returned in E.164”, “Clients must not send null”, or “null deletes a property in JSON Merge Patch”.

## 4. Ingestion Pipeline: Keeping Transformation Boundaries Clear

A suggested processing model:

```mermaid
flowchart TD
    A["Request bytes + HTTP metadata"] --> B["Size limits, media type, encoding"]
    B --> C["Verify signature over agreed representation"]
    C --> D["Parse and validate initial structure"]
    D --> E["Check each field and apply contract normalization rule"]
    E --> F["Validate normalized form: range, collision, ownership"]
    F --> G["Authentication / authorization and business rules"]
    G --> H["Transaction + persistence + side effects"]
    H --> I["Response reflecting canonical values and clear outcome"]
```

The diagram shows **logical controls**, not a single mandatory order for all architectures. For instance, authentication may run at the gateway **before** body parsing, whereas object-level authorization needs both an authenticated identity **and** a properly resolved resource ID. For signatures, verify over the **exact representation defined by the signing protocol** before any transform drops data needed for verification.

Principles to maintain:

1. **Bound early:** body size, nesting depth, item count, digit count, and parse timeout before processing arbitrary data.
2. **Decode consistently:** avoid gateways and apps percent-decoding or Unicode-converting differently at each layer.
3. **Never alter blindly:** every normalization rule must be per-field and published.
4. **Validate final values:** when canonicalization is applied, validate format, length, uniqueness, and permissions **on the representation actually used for lookup/storage**.
5. **Preserve source when needed:** retain original value/provenance when required for audit, reconciliation, or disputes; control storage of sensitive data.
6. **Respond transparently:** return the accepted or canonical value so consumers know what the server did.
7. **Do not mask errors:** auto-corrections must never turn an invalid request into an unexpected business side effect.

### 4.1. “Validate Then Normalize” or “Normalize Then Validate”?

This is not a binary choice. A safe pipeline typically has **two validation layers**:

- **Before normalization:** verify media type, JSON structure, data types, size bounds, and conditions where transformation is forbidden.
- **After permitted normalization:** verify constraints on the canonical value, uniqueness, permissions, monetary amounts, stored format, and business fitness.

For example, a username capped at 32 characters: if Unicode normalization or case folding applies, length may change; define which unit measures length and check **after the permitted transform**. For identifiers disallowing transformation, validate verbatim and reject mismatches.

## 5. Unicode, Vietnamese Diacritics, and Text Normalization

Two **visually identical** strings do not necessarily share the same code point sequence. Accented characters can be represented by a precomposed code point or a base character plus combining marks. Unicode defines normalization forms such as **NFC**, **NFD**, **NFKC**, and **NFKD**.

```javascript
const a = "é";                 // Precomposed character
const b = "e" + "\u0301";      // e + combining acute accent
console.log(a === b);          // false before normalize
console.log(a.normalize("NFC") === b.normalize("NFC")); // true
```

This snippet illustrates **Unicode representation differences**, not that every field needs automatic NFC. For fields used in search or name matching, NFC may make sense when both parties agree. For raw data requiring auditing or byte signatures, conversion can destroy the original representation and break verification.

### 5.1. NFC Differs from NFKC

- **NFC** normalizes via canonical equivalence; usually preferred when the goal is consistent text representation without merging compatibility characters.
- **NFKC** also folds *compatibility* characters that may differ in meaning in certain contexts, such as full-width characters or certain numeric/symbol variants.
- **NFD/NFKD** decompose Unicode components; they are not synonymous with “stripping Vietnamese diacritics”.

Do not apply NFKC system-wide by default to product codes, passwords, legal names, or digitally signed content. If folding equivalent characters to compare identifiers, the contract must specify the **exact rule, scope, and collision handling**.

### 5.2. Never Strip Diacritics and Alter People's Names

`"Đặng"`, `"Dang"`, and `"Dáng"` cannot be treated as identical merely because an app wants easier search. A system can build an **accent-stripped search index** to assist fuzzy lookup while still storing and displaying the exact original name.

A helpful architecture separates:

```text
displayName:       "Đặng Ngọc Ánh"      (original/verified value)
searchNameKey:     "dang ngoc anh"      (search key only per policy)
customerId:        "cus_81a"           (primary identifier, not name-based)
```

Search keys can produce **multiple matching results**, so never use them as the sole basis for identity verification or authorization.

### 5.3. Trimming and Whitespace

Whitespace is not limited to ASCII space. Data can include tabs, newlines, non-breaking spaces, and Unicode whitespace-like characters. Each platform's `trim()` follows specific rules; “trim everything” can:

- Strip indentation from multi-line notes.
- Alter a key string, signature, or connection token.
- Turn `"   "` into an empty string, unlike an omitted field.
- Cause discrepancies across client, gateway, and database if character sets differ.

For a field like `firstName`, the system may publish leading/trailing whitespace trimming; for free-form text, preserving content is usually more appropriate. If internal whitespace normalization occurs, specify whether multiple spaces, newlines, or tabs are collapsed.

### 5.4. Character Length Is Not Just Byte Count

`maxLength: 50` must be interpreted consistently with schema/tooling and product needs. UTF-8 byte count, Unicode code points, UTF-16 code units, and **grapheme clusters** can all differ. Do not treat byte count as “user-visible character count” without stating why.

Byte limits for infrastructure and display character limits for UX are **two separate constraints**; both may need checking.

## 6. Case Folding: Usernames, Emails, Coupon Codes, and Identifiers

A seemingly harmless change:

```text
Input:       "Alice_09"
Normalized:  "alice_09"
```

This is valid only when the API **commits to case-insensitive usernames**. If two accounts `Alice_09` and `alice_09` already exist in a legacy system, introducing lowercasing causes an **identifier collision**, routing logins to the wrong user.

### 6.1. Case-Insensitive Does Not Mean Always Calling toLowerCase()

Unicode case folding and locale-specific rules can be subtle. Some languages have special casing rules, such as the Turkish letter I. An API identifier needs to:

1. Define the accepted character set.
2. Define a **stable, uniform** locale or matching algorithm across systems.
3. Specify which canonical form governs uniqueness, routing, and authorization.
4. Check for collisions prior to migration and under concurrency.

For simple technical identifiers, choosing a clear ASCII alphabet and explicit casing rules reduces ambiguity. Yet never apply ASCII-only rules to **human names** or free text.

### 6.2. Emails Need Their Own Policy

Email domains follow DNS rules, which are case-insensitive, yet the **local-part** of an email address can carry provider-specific semantics; no single rule stripping dots, stripping `+tag` suffixes, or lowercasing the entire local-part applies safely across every provider.

Example:

```text
User.Name+news@example.org
username@example.org
```

Do not assume those two addresses belong to the same mailbox. If an API uses email as an account identifier, establish uniqueness policies, email ownership verification, and account recovery mechanisms rather than relying solely on provider-guessing canonicalization.

### 6.3. Promo Codes Can Be Case-Sensitive

`SAVE10` and `save10` may be two distinct codes or one code depending on the contract. If one system intends case-sensitive codes while another uppercases before lookup, the API may apply the **wrong promotion**.

To prevent this, state explicitly:

```text
couponCode:
  type: string
  matching: case-sensitive
  whitespace: exact
  normalization: none
```

This is an **illustrative rule description, not standard JSON Schema/OpenAPI keywords**. In OpenAPI, place it in `description` or an agreed extension, and enforce it in actual logic.

## 7. Identifiers and “Numeric-Looking” Data

`"000123"` and `123` belong to two different types. If a field is an **identifier**, leading zeros, hyphens, letter case, or fixed length can carry meaning.

| Field | Example | Appropriate handling |
| --- | --- | --- |
| Partner order ID | `"000123"` | String; preserve verbatim within allowed scope/format. |
| Postal code | `"00123"` | String; never convert to number. |
| Membership card number | `"00004567"` | String; no arithmetic operations. |
| Item quantity | `3` | Integer; validate range and unit. |
| Price in minor units | `125000` | Integer or published decimal type; never treat as an ID. |
| Boolean value | `true` | Boolean; never coerce from `"yes"`, `"false"`, or `1` unless supported. |

### 7.1. JSON Numbers Have Precision Limits in Some Runtimes

JSON distinguishes strings and numbers, yet some environments (like JavaScript `Number`) cannot accurately represent all large integers. For an 18-digit ID, converting `"9007199254740993"` to a JavaScript Number loses precision.

If IDs can exceed clients' safe integer bounds, publish **IDs as strings** and validate appropriate lengths/characters. If an API transmits very large integers, ensure consumers agree on exact parsing.

### 7.2. Money, Units, and Rounding

Payment request:

```json
{"amountMinor":125001,"currency":"VND"}
```

If the contract says `amountMinor` is an integer in a defined unit, the server **must not** silently turn `125001` into `125000` “to round it”. Likewise, if an API accepts decimals:

```json
{"unitPrice":"1.005","currency":"USD"}
```

the server must publish scale, unit, rounding mode, range, and rounding point. Silently rounding `1.005` to `1.01` or `1.00` without a policy can change totals, taxes, or reconciliation outcomes.

**Principle:** monetary amounts are **semantic business data**, not strings to “clean up”. Prefer exact decimal types or integer minor units per contract, avoiding binary floating point for exact monetary math.

## 8. Dates and Times: UTC Is a Representation, Not the Entire Meaning

For a timestamp (*instant*):

```json
{
  "clientOccurredAt":"2026-11-27T15:20:00+07:00",
  "serverReceivedAt":"2026-11-27T08:32:03Z"
}
```

The string `2026-11-27T15:20:00+07:00` corresponds to instant `2026-11-27T08:20:00Z`. Converting to UTC may preserve the point in time, yet **do not discard the original offset/zone** if business logic or audits need to know what the client provided.

Distinguish carefully:

- **Instant**: a point on the timeline; expressible in RFC 3339 with offset or UTC.
- **Local date**: birth date, expected delivery date, contract start date on a local calendar; not necessarily represented as a UTC timestamp.
- **Local time + time zone**: a schedule like “09:00 daily local time” requires an IANA timezone and DST rules where applicable.
- **Client event time** vs. **server received/processed time**: can diverge due to offline mode and clock skew; never conflate by default.

A common bug is coercing `"2026-11-27"` (a local date) into `"2026-11-27T00:00:00Z"` when the contract specifies no timezone. For users in negative UTC offsets, displaying it back can become **Nov 26**, altering the chosen date.

### 8.1. Timestamps Are Meaningless Without Source and Policy

Never silently replace a bad or stale client timestamp with `now()`. Validate clock skew, offline delay, and business time windows; when appropriate store both `clientOccurredAt` and `serverReceivedAt`. User-entered dates may also require edit/backdating authorization, not merely syntactic date parsing.

## 9. Absent, Null, Empty String, and Default Values

A JSON contract may encounter:

```json
{}
```

```json
{"phone":null}
```

```json
{"phone":""}
```

```json
{"phone":" "}
```

These are **four distinct situations**. Never collapse them into a generic “blank value” and apply defaults automatically.

| Value | Possible meaning | Risk of auto-normalization |
| --- | --- | --- |
| Field absent | Client did not provide / does not want to update. | Applying a default can overwrite an existing value. |
| `null` | “No value”, “delete”, or nullable value per contract. | Unintentional deletion or confusion with “no update”. |
| `""` | Valid zero-length string, if schema allows. | Converting to null loses the distinction. |
| `" "` | A string containing whitespace. | Trimming to empty when user meant to keep it. |
| `0` | Numeric zero. | “Falsy → default” logic swaps it for another number. |
| `false` | Boolean false. | “Falsy → true” logic inverts intent. |
| `[]` | Intentionally empty collection. | Ignoring update or treating as “no input”. |

### 9.1. Mistake with Truthy/Falsy Defaulting

```javascript
const input = { quantity: 0, notify: false, nickname: "" };

const wrongQuantity = input.quantity || 1;       // 1: altered 0
const wrongNotify = input.notify || true;        // true: altered false
const wrongNickname = input.nickname || "guest"; // "guest": altered empty string

// Check presence, nullability, and validation per contract.
const quantity = Object.hasOwn(input, "quantity")
  ? input.quantity : undefined;
```

`??` fixes some cases where `||` treats `0` or `false` as falsy, yet `??` **still conflates null and undefined**. When `null` and “field absent” differ in meaning, check presence using a mechanism suited to the parser/language.

### 9.2. Default Values Must Have Clear Business Meaning

On resource creation, the server may default `status="draft"` if omitted by the client. Yet if the request explicitly sends `status:null`, silently turning it into `"draft"` can hide bugs or distort intent. The contract must specify whether defaults apply **only when absent** or also on null, and whether the client may send that field at all.

## 10. Especially Dangerous in Partial Updates: PATCH

In update operations, “normalization” can accidentally alter **the action**.

### 10.1. JSON Merge Patch: Null Has Member-Deletion Semantics

With `Content-Type: application/merge-patch+json` per RFC 7396, a patch:

```http
PATCH /v1/customers/C-19 HTTP/1.1
Host: api.example.org
Content-Type: application/merge-patch+json
If-Match: "customer-v7"

{"phone":null}
```

Per object merge patch semantics, `phone: null` requests **removing the `phone` member** from the target object. If “normalizing” middleware strips all null fields before processing, the request becomes `{}` and **no longer deletes the phone number**. If middleware converts null to an empty string, it becomes **set phone = ""** (when schema permits).

Conversely:

```http
PATCH /v1/customers/C-19 HTTP/1.1
Content-Type: application/merge-patch+json

{}
```

For the target object, an empty patch typically requests no member changes. Thus **absent vs. null** is part of the semantics, not just a data difference.

**Note:** JSON Merge Patch is ill-suited for expressing “set an object property to literal null” simply, because null signals member deletion. If the domain must distinguish setting null from deleting a member, design a different media type/operation such as JSON Patch.

### 10.2. JSON Patch: Operations and Values Must Be Preserved

With `Content-Type: application/json-patch+json` per RFC 6902:

```http
PATCH /v1/customers/C-19 HTTP/1.1
Content-Type: application/json-patch+json

[
  {"op":"replace","path":"/phone","value":null}
]
```

Here `replace` sets **the value to JSON null** if the path is valid, distinct from:

```json
[
  {"op":"remove","path":"/phone"}
]
```

The two operations must not be “normalized” into one. In JSON Patch, operation order matters; never reorder patch arrays by path or strip duplicate operations just to “tidy data”.

### 10.3. PUT Also Carries Risks from Adding Defaults

PUT seeks to create/replace the target resource's state with the submitted representation. If a client sends an object with chosen fields while the server silently adds or changes defaults in a new version, repeating PUT can drop existing attributes or cause unintended side effects.

The provider must publish which representation fields PUT replaces, which server-owned fields clients cannot write, required fields, and default rules. For concurrent updates, consider `ETag`/`If-Match` to prevent lost updates; that is separate from text normalization.

## 11. URLs, Paths, Queries, and Multi-Tier Normalization Risks

HTTP requests traverse browsers, proxies, CDNs, gateways, routers, and applications. Each layer can handle percent-encoding, `/`, `.`, `?`, or Unicode differently.

Suppose an API exposes:

```text
GET /v1/files/{fileId}
```

Client sends:

```text
/v1/files/A%2FB
```

`%2F` represents a percent-encoded slash. If one layer decodes it to `/v1/files/A/B` before routing, the router may see **two path segments** instead of one file ID. When gateway and backend disagree, clients can access the wrong resource or bypass security checks.

### 11.1. Decode Exactly Once at the Defined Layer

- Never call URL decode repeatedly on a value already decoded by the framework/router.
- Never concatenate raw input into URIs; use APIs that encode **a single path segment** or query parameter properly.
- Do not rely on “the gateway already sanitized it” if the backend might decode/normalize differently.
- Test `..`, encoded slashes, encoded percents, and Unicode consistently from the public entry point to downstream services.
- To forbid special characters in IDs, choose an explicit ID alphabet and **reject** out-of-scope input rather than trying to fix it into another ID.

```javascript
const fileId = "A/B";
const url = "/v1/files/" + encodeURIComponent(fileId);
console.log(url); // /v1/files/A%2FB
```

That output only shows the client encoded one path segment per JavaScript; it **does not guarantee** the gateway/server accepts encoded slashes. That must be tested along the real request path.

### 11.2. Duplicate and Reordered Query Parameters

```text
GET /v1/products?tag=red&tag=blue
GET /v1/products?tag=blue&tag=red
GET /v1/products?tag=red,blue
```

These three requests can carry different meanings. Frameworks may take the first value, last value, or a list when a query key repeats. If signing/caching/routing reads parameters one way while the application reads another, **bypasses or cache poisoning** can occur.

The contract must specify which names may repeat, whether order matters, the array format, and how ambiguous input is rejected. Never auto-sort queries or merge values without knowing semantics, especially for signed requests.

### 11.3. URL Normalization Does Not Solve SSRF or Path Traversal

Normalizing a path or hostname does not replace checking allowed target endpoints, DNS/redirects, and resolved IPs when the server fetches client-supplied URLs. For SSRF, enforce egress policies, allowlists, post-canonicalization URL checks per contract, and redirect/blocked-IP-range handling—not mere input string matching.

For file paths, resolve paths safely inside an allowed base directory rather than concatenating URL values onto filesystem paths hoping `replace("../","")` blocks directory escapes.

## 12. Signatures, Webhooks, HMAC, and Idempotency: Never Alter Input Before Verification

A webhook may carry a signature computed over **raw request body bytes**:

```http
POST /v1/webhooks/provider HTTP/1.1
Host: api.example.org
Content-Type: application/json
X-Signature: <signature-of-raw-body>

{"eventId":"E-19","displayName":"Đặng An"}
```

If middleware parses JSON, trims names, changes Unicode forms, sorts keys, or re-serializes JSON **before verification**, the byte sequence can change and verification will fail. Conversely, if signing relies on a **specified canonical representation**, both sides must use **that exact canonicalization algorithm**.

Specifically:

1. **Signature verification:** verify over the data defined by the signing rules—raw bytes, canonical request, or canonical JSON. Never guess.
2. **After verification:** still parse, validate, authenticate source, check permissions, and apply business rules; a valid signature does not make payload data business-valid.
3. **Replay protection:** valid messages can be replayed; use event IDs, timestamp tolerances, nonces, or deduplication per contract.
4. **Audit:** if integrity proof is needed, retain a hash of raw bytes or original copy with proper storage/retention controls without dumping secrets into logs.

### 12.1. Do Not Treat Different Payloads as the Same Request Automatically

```json
{"externalOrderId":"000123","quantity":1}
```

and

```json
{"externalOrderId":"123","quantity":1}
```

If the API treats `externalOrderId` as a string sensitive to leading zeros, these are **two distinct requests**. A layer that “normalizes all JSON” before computing a dedup hash can wrongly merge two business operations.

For `Idempotency-Key`, the provider must define namespace, TTL, handling of **same key + different payload**, and concurrency. Never assume two payloads are equivalent merely because uncontracted type coercion makes them match.

**RFC 8785 (JSON Canonicalization Scheme)** is one example of canonical JSON for suitable use cases; it does not authorize arbitrarily Unicode-normalizing string values by default. Before designing hashes/signatures, decide whether you need equivalence at the **byte representation**, **JSON structure**, or **business meaning** level—those are three distinct levels.

## 13. Security: Wrong Normalization Can Create Authorization Bugs

A gateway receives `/tenants/A/orders/000123`, while the backend app lowercases the tenant and casts the order ID to a number. If permission and identifier rules diverge, the API may query the wrong record.

```mermaid
flowchart LR
    C["Caller request"] --> G["Gateway auth / routing"]
    G --> A["API parse and normalize"]
    A --> L["Lookup / Authorization"]
    L --> DB[("Database")]
    L --> R["Response"]
```

Risks emerge when:

- The gateway checks permissions on the **raw value**, while the backend queries using the **canonicalized value**.
- Service A computes uniqueness keys differently from Service B, causing the same identifier to map to two or more resources.
- A cache keys on raw URLs while the backend serves the same resource for multiple URLs, or vice versa; sensitive data can be mis-cached across tenants.
- Requests are decoded multiple times, producing different paths and access outcomes.
- Parsers accept **duplicate JSON object keys**, while validator and business handler pick different first/last values.

### 13.1. Check Permissions Against the Exact Identity Used for Data Access

If a contract allows case-insensitive usernames, compute a canonical key using the **exact same rule** for:

1. Uniqueness index.
2. Account lookup.
3. Ownership/authorization checks.
4. Audit/reconciliation when needed.

Even so, access control must rest on the **authenticated identity** and authoritative resource, not merely a client-entered username. If a collision occurs or identity is ambiguous, **reject and resolve the data** rather than picking the first match arbitrarily.

### 13.2. Use Parameterized Queries and Output Encoding

For example, a customer name with an apostrophe like `O'Connor` is valid data. Do not strip apostrophes for “SQL safety” and store `OConnor`. Use prepared statements/bind parameters; at the rendering tier, apply appropriate output encoding to prevent XSS. **Security does not require sacrificing user-name integrity by recklessly deleting characters.**

## 14. Collision Detection, Concurrency Control, and Migration

An API publishes case-insensitive usernames:

```text
displayUsername  canonicalUsername
Alice_09         alice_09
alice_09         alice_09
```

Two distinct inputs share the same canonical key. If both are created concurrently, checking “does not exist” with `SELECT` followed by `INSERT` is not enough. Enforce a **UNIQUE constraint on the canonical key within the appropriate scope**, transactions, or an equivalent mechanism.

```sql
CREATE TABLE accounts (
  id                 VARCHAR(80) PRIMARY KEY,
  tenant_id          VARCHAR(80) NOT NULL,
  display_username   VARCHAR(100) NOT NULL,
  canonical_username VARCHAR(100) NOT NULL,
  UNIQUE (tenant_id, canonical_username)
);
```

This is an illustrative model: the canonical key must be computed strictly per the published rule. If relying on database collation for comparison, verify the collation is **truly equivalent** to the application rule, especially for Unicode and locales. Never assume all DBs and libraries share the same algorithm.

### 14.1. Changing Normalization Rules Can Be a Breaking Change

Suppose a provider initially treats `A-001` and `a-001` as two distinct IDs, and later wants to switch to case-insensitive. Changes to address:

- Which existing records collide?
- Do issued URIs and links become ambiguous?
- Could tokens, permissions, or cache keys point to the wrong resource?
- Do existing clients rely on case preservation?
- If transitioning, are mappings/aliases/redirects and deprecation notices planned?

Changing Unicode normalization algorithms, accent stripping, trimming, or whitespace collapsing can all **alter semantics** even when the JSON schema still reads `type: string`. Migrations, compatibility tests, and impact audits are required.

## 15. Designing a Concrete API: Controlled Username Normalization

Suppose a product **explicitly commits** that usernames are case-insensitive ASCII identifiers allowing `a-z`, `0-9`, and underscores, length 3–32, rejecting leading/trailing whitespace. Unlike display names, this identifier can have a canonical form:

```http
POST /v1/accounts HTTP/1.1
Host: accounts.example.org
Content-Type: application/json

{
  "username": "Alice_09",
  "displayName": "Đặng Ngọc Ánh"
}
```

The server stores `canonicalUsername = "alice_09"` and keeps `username = "Alice_09"` for display if permitted by the contract.

```http
HTTP/1.1 201 Created
Location: /v1/accounts/acc_81a
Content-Type: application/json

{
  "id": "acc_81a",
  "username": "Alice_09",
  "canonicalUsername": "alice_09",
  "displayName": "Đặng Ngọc Ánh"
}
```

### 15.1. Illustrative Pseudocode

```typescript
function canonicalizeUsername(value: unknown): string {
  if (typeof value !== "string") {
    throw validationError("USERNAME_MUST_BE_STRING");
  }

  // Do not trim silently: contract forbids whitespace.
  if (!/^[A-Za-z0-9_]{3,32}$/.test(value)) {
    throw validationError("USERNAME_INVALID_FORMAT");
  }

  // ASCII-only already verified, so lowercasing is well-defined.
  return value.toLowerCase();
}

async function createAccount(input: AccountInput, caller: AuthContext) {
  authorizeCreateAccount(caller);
  validateDisplayName(input.displayName);
  const key = canonicalizeUsername(input.username);

  // Storage must enforce UNIQUE(tenantId, canonicalUsername).
  return transaction(async (tx) => {
    const account = await tx.insertAccount({
      tenantId: caller.tenantId,
      displayUsername: input.username,
      canonicalUsername: key,
      displayName: input.displayName
    });
    return account;
  });
}
```

This is **learning pseudocode**. A real implementation must catch unique-constraint errors, define `409 Conflict` responses on collisions, and enforce rate limits, authentication, authorization, and auditing. Never take a self-declared `tenantId` from the body as the source of permissions.

### 15.2. When to Reject Instead of Auto-Fix?

Under the example contract:

| Input | Semantically right outcome |
| --- | --- |
| `"Alice_09"` | Valid; canonical key `alice_09`. |
| `"alice_09"` | Valid; same canonical key, must check collision. |
| `" Alice_09 "` | **Reject** because whitespace is outside the alphabet; do not auto-trim. |
| `"Ánh"` | **Reject** because the identifier is ASCII-restricted (even though display names allow Unicode). |
| `"A"` | **Reject** because too short. |
| `null` | **Reject** because required string. |
| `123` | **Reject** because wrong type; do not turn into `"123"`. |

This example does not claim every username should be ASCII-only. It demonstrates that **an explicit, intentional, uniformly enforced rule** beats “automatically trying to clean up every string”.

## 16. Clear Feedback When Inputs Are Transformed or Rejected

Not every problem should return the same status code:

| Situation | Typically appropriate HTTP status | Meaning |
| --- | --- | --- |
| Malformed JSON syntax, unparseable format | `400 Bad Request` | Request cannot be processed as a valid message. |
| Type/schema or semantic validation failed | `400` or `422 Unprocessable Content` per API convention | Client must fix input; apply consistently. |
| Canonical key collides with another resource | `409 Conflict` | Conflict with current resource state. |
| Version precondition `If-Match` failed | `412 Precondition Failed` | Must not overwrite modified resource. |
| Missing authentication or unauthorized | `401` / `403` / `404` per semantics and policy | Must not auto-normalize into another resource to pass checks. |
| Payload too large | `413 Content Too Large` | Reject oversized data. |
| Unsupported media type | `415 Unsupported Media Type` | Client must send the right content type. |

Errors can use **Problem Details** per RFC 9457:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.org/problems/invalid-username",
  "title": "Định danh không hợp lệ",
  "status": 422,
  "code": "USERNAME_INVALID_FORMAT",
  "detail": "username chỉ chấp nhận a-z, A-Z, 0-9, _ và dài 3–32 ký tự.",
  "invalidParams": [
    {"name": "username", "reason": "Không được chứa khoảng trắng."}
  ]
}
```

`code` and `invalidParams` are **API-defined extensions**, not mandatory members of RFC 9457. APIs should publish stable error codes rather than letting clients parse prose `detail` for business logic.

### 16.1. When the Server Intentionally Normalizes, Publish the Result

If an API allows normalizing phone numbers or usernames, responses should reflect the **accepted value** when relevant. For potentially surprising changes, the API may let clients preview via a validation/preview operation or return clear warning details. However, not every endpoint needs a warning schema; what matters is that callers have a way to **predict and verify** outcomes.

## 17. Documenting Rules in OpenAPI 3.1

OpenAPI can describe schemas, media types, status codes, and normalization explanations. Abbreviated example:

```yaml
openapi: 3.1.0
info:
  title: Accounts API
  version: 1.0.0
servers:
  - url: https://accounts.example.org/v1
paths:
  /accounts:
    post:
      summary: Create account
      description: >
        username is case-insensitive per ASCII rules.
        Server derives canonicalUsername via ASCII lowercase.
        No trimming, auto type conversion, or accent stripping. Collisions
        within a tenant are rejected with 409.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [username, displayName]
              properties:
                username:
                  type: string
                  pattern: "^[A-Za-z0-9_]{3,32}$"
                  description: >
                    ASCII identifier, 3–32 characters; server matches
                    case-insensitively and preserves original display form.
                displayName:
                  type: string
                  minLength: 1
                  maxLength: 120
                  description: >
                    Unicode display name; not accent-stripped or
                    lowercased; this field is not a login key.
      responses:
        "201":
          description: Account created
          headers:
            Location:
              schema:
                type: string
        "409":
          description: Canonical username already exists in tenant
        "422":
          description: Input failed validation rules
```

`pattern` and `type` check syntax, yet **do not automatically enforce** uniqueness, case folding, concurrent collisions, object-level authorization, or migrations. Those require application logic, data constraints, and integration tests. For nullable/default semantics, document POST/PUT/PATCH and each media type separately—especially JSON Merge Patch vs. JSON Patch.

## 18. Testing Normalization Must Check Both Data and Side Effects

Essential tests include:

| Test group | Input/simulation | Expectation |
| --- | --- | --- |
| Preserve leading zeros | `externalOrderId="000123"` and `"123"` | Not merged if field is a case-sensitive string ID. |
| Distinguish Unicode forms | Precomposed strings and combining marks | Follows field's exact Unicode policy; do not apply search rules to legal names. |
| Case collision | `"Alice_09"`, `"alice_09"` in same tenant | Single canonical identity, uniqueness constraint, clear error. |
| Case scope | Same username in **different tenants** | Matches published uniqueness scope; no tenant data leak. |
| Whitespace | `" Alice "`, `"Alice"`, and `"Alice  Bob"` | Reject/normalize per field policy without altering free text unintentionally. |
| Data types | `quantity:"1"`, `quantity:1`, `quantity:null` | Handled per schema, no silent coercion. |
| Falsy values | `0`, `false`, `""`, `[]` | Not accidentally defaulted. |
| Missing vs. null | PATCH `{}` and `{"phone":null}` | No-update vs. member deletion yield different outcomes under Merge Patch. |
| Patch order | JSON Patch operations in different orders | Not auto-sorted/deduped; verify actual effect. |
| Money | `1.005`, large integers, currency units | No precision loss or silent rounding. |
| Dates/times | Different offsets for same instant; date-only | Does not alter local calendar dates into UTC instants. |
| URL encoding | `%2F`, `%252F`, dot segments, repeated queries | Gateway/backend interpret consistently or reject ambiguous input. |
| Signatures | Raw bodies with differing whitespace/Unicode yet equivalent parsed JSON | Verified per exact bytes/canonical scheme; integrity preserved. |
| Concurrency | Two POSTs with same canonical key | Does not create two equivalent accounts due to races. |
| Backward compatibility | Legacy clients sending differently cased IDs | Normalization changes do not misroute accounts or accidentally delete data. |

### 18.1. Property-Based and Fuzz Testing

Beyond fixed cases, generate varied Unicode strings, boundary lengths, control characters, huge numbers, duplicate JSON keys, and deeply encoded strings to verify:

- **Idempotence of normalize itself** per contract: normalize(normalize(x)) = normalize(x), when designed that way.
- **No unintended collisions:** two distinct IDs do not merge when the contract treats them as different.
- **Controlled round-tripping:** serializing/parsing does not alter critical data.
- **Cross-layer consistency:** gateway, API, database, and cache follow the same identity rules.
- **No permission shift:** normalization never lets a caller access another tenant's resources.

Normalization testing **must not only compare JSON responses**; also verify which resources were created/updated, transaction counts, idempotency keys, events, and audit trails for unintended changes.

## 19. Case Study: Order ID Ambiguity and Phone Number Updates

### 19.1. Background

Two integrated systems:

- Partner A has `externalOrderId="000123"`.
- Partner B has `externalOrderId="123"`.
- The order platform stores `externalOrderId` as a string, unique per `(partnerId, externalOrderId)`.

New middleware coerces `externalOrderId` to a number and back to a string. At the same time, the middleware strips all null fields before forwarding PATCHes to the application.

### 19.2. Consequences

**Problem 1 — Altered identifier:** `"000123"` becomes `"123"`, preventing the caller from identifying the order by its original key. If middleware also loses partner scope, the system risks attaching orders to the wrong partner or raising false collisions.

**Problem 2 — Altered update intent:** a client sends Merge Patch `{"phone":null}` to delete a phone number; middleware strips null fields so the backend receives `{}` and deletes nothing.

**Problem 3 — Masked integration bugs:** the API may still return `200` or `204` because the handler processed the altered request, leaving HTTP success metrics looking healthy while business outcomes are wrong.

### 19.3. Remediation

1. Keep `externalOrderId` as a string; validate length/format without numeric coercion.
2. Enforce partner/tenant from trusted identity and uniqueness within the committed scope.
3. Separate normalization policies by endpoint, field, and media type.
4. Process JSON Merge Patch **per its semantics**, preserving missing vs. null.
5. Expand contract tests from client through gateway to database, including timeouts and retries.
6. Log enough audit trail to reconcile original requests and accepted values, per data protection policies.
7. When recovering wrongly canonicalized data, reconstruct mappings using business evidence; **never guess** whether `"123"` was previously `"000123"` or something else.

**Case takeaway:** an API that looks “clean” in types and casing is not automatically right. Integration quality comes from **preserving meaning**, catching bad inputs, and returning clear outcomes rather than silently mutating business data.

## 20. Practice Exercises

**Exercise 1.** An API receives `{"externalOrderId":"000007"}`. Middleware converts it to number `7`. Why can this be wrong even though both are “just one number”?

**Exercise 2.** Two users have `displayName` `"Đặng An"` and `"Dang An"`. Should Vietnamese diacritics be stripped to merge them into one customer record? How can accent-insensitive search still be supported?

**Exercise 3.** A username API allows ASCII and is case-insensitive. Two concurrent requests create `Alice_09` and `alice_09`. Why is checking upfront with `SELECT` insufficient?

**Exercise 4.** On `PATCH /customers/C-1`, distinguish:

```json
{}
```

```json
{"phone":null}
```

```json
{"phone":""}
```

Assume Content-Type is `application/merge-patch+json`.

**Exercise 5.** An application uses `quantity || 1` as a default. What happens when a request sends `quantity:0`? What is the right fix?

**Exercise 6.** Two systems represent the same instant as `2026-11-27T15:20:00+07:00` and `2026-11-27T08:20:00Z`. Can they be normalized to UTC? When must the original offset/timezone still be stored?

**Exercise 7.** A webhook carries a signature over the raw body. The gateway parses JSON and sorts keys before verifying. What risk arises?

**Exercise 8.** Why can normalizing `/files/A%2FB` into `/files/A/B` at the gateway cause security/compatibility issues? What must router and backend agree on?

**Exercise 9.** The API returns `409 Conflict` when a canonical username collides with an existing key. Should the consumer retry the same username? To change normalization rules to allow a new name, what must be checked?

**Exercise 10.** A service automatically turns every `null` input into an omitted field. How does this alter update semantics for JSON Patch, Merge Patch, and POST?

<details>
<summary>Suggested answers</summary>

1. `"000007"` is a string ID; leading zeros may carry meaning. Coercion destroys information and can mis-map resources, breaking reconciliation.
2. Do not merge customers solely by unaccented names. Build a separate unaccented search index, keep the original displayName, and rely on customerId plus other evidence for identity.
3. Both requests can observe “not found” and then insert. Enforce UNIQUE on the canonical key within tenant scope and handle conflicts atomically.
4. `{}` requests no member change; `{"phone":null}` requests deleting the `phone` member per RFC 7396; `{"phone":""}` sets phone to an empty string if contract/schema permits.
5. `0` is falsy so it turns into `1`; distinguish an omitted field from value `0`, then validate whether `0` is business-valid.
6. Both representations convert to the same UTC instant. However, if you need to interpret the user's entered local time, original offset, IANA zone, or audit history, preserve the source metadata.
7. Verified bytes may differ from signed bytes, breaking valid signatures or opening discrepancies if components disagree. Verify against the representation defined by the signing scheme and then validate content.
8. An encoded slash can be data inside a single path segment; decoding early turns it into a slash that alters routing. Agree on URL handling, allowed alphabet, decode count, and object-level authorization on the final resource.
9. Do not infinitely retry the same input; collision is a data condition needing modification/resolution. Before changing rules, check legacy collisions, URIs, uniqueness, auth, caches, client compatibility, and migration.
10. Merge Patch loses the member-deletion signal; JSON Patch can lose the null value in `replace`; in POST, conflating null/absent alters defaults and validation. Handle per media type and field contract.

</details>

## 21. Pre-Production Checklist for Normalization

1. **Identify each field's meaning:** identifier, display text, monetary amount, timestamp, boolean, collection, or business operation?
2. **Publish equivalence rules:** which values count as equal; what Unicode form, case, whitespace, locale, timezone, or precision applies?
3. **Separate purposes:** are validation, normalization, sanitization, type conversion, search keys, signature canonicalization, and output encoding kept distinct?
4. **Preserve update intent:** are missing, null, empty, false, 0, array order, and POST/PUT/PATCH semantics preserved?
5. **Never alter identifiers unexpectedly:** do leading zeros, Unicode, casing, encoded slashes, and external references keep exact identity?
6. **Align security boundaries:** do gateway, API, database, cache, and auth agree on canonical identity; are permissions checked on the real resource?
7. **Preserve integrity:** what representation do request signatures, hashes, idempotency keys, and audits rely on; is anything mutated before verification?
8. **Control errors and concurrency:** is uniqueness/collision enforced atomically; do validation errors, conflicts, and preconditions return accurate statuses?
9. **Retain source data when needed:** are privacy, retention, and transformation traceability protected?
10. **Ensure compatibility:** could changing normalization rules alter IDs, links, queries, cache keys, or business outcomes?
11. **Test the full real path:** test parsers, Unicode, query/path decoding, media types, PATCH, proxies, storage, and retries.
12. **Be transparent with consumers:** responses reflect accepted values; valid non-obvious transformations are documented.

## 22. References and Key Takeaways

- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259): JSON strings, numbers, object members, and parser interoperability risks.
- [RFC 8785 — JSON Canonicalization Scheme (JCS)](https://www.rfc-editor.org/rfc/rfc8785): canonical JSON for scenarios needing stable representation.
- [Unicode Standard Annex #15 — Unicode Normalization Forms](https://www.unicode.org/reports/tr15/): NFC, NFD, NFKC, and NFKD.
- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URIs, percent-encoding, and path/query boundaries.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, request/response, status codes, preconditions, and resource semantics.
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396): meaning of null, omitted fields, and merge-patch updates.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902): `add`, `remove`, `replace`, `test` operations and operation ordering.
- [RFC 3339 — Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): instant representation with offset/UTC.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured validation and conflict errors.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): schemas, request/response, descriptions, and published contract rules for consumers.

**Key takeaway:** Normalization is valid only when **the contract treats those values as equivalent**. In integration data, a space, uppercase letter, leading zero, `null`, timezone offset, or Unicode character can carry meaning. **Preserve caller intent, validate against the representation actually used, enforce permissions, and publish every transformation.** When you cannot prove a transformation preserves meaning, rejecting explicitly is usually safer than silently altering data.