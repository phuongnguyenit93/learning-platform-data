# Length limit: limiting input length to protect applications

## 1. What is a length limit?

A **length limit** is a rule specifying the maximum (and sometimes minimum) amount of data a field or request is allowed to contain. It is a layer of **input validation**: data coming from clients, uploaded files, partner APIs, queues, or other low-trust sources must be checked before the application uses it.

In the **Injection Prevention** module, length limits help reduce the attack surface and control resource usage when untrusted data may reach SQL/NoSQL, OS commands, LDAP, XPath, templates, HTML/JavaScript, or prompts for language models. However, **length limits are not a standalone injection defense**. Very short strings can still cause injection if concatenated directly into statements or executable syntax.

For example, a note creation API allows:

- `title`: at most 80 Unicode code points and at most 256 UTF-8 bytes;
- `description`: at most 2,048 UTF-8 bytes;
- JSON request body: at most 32 KiB at ingestion.

These numbers are only an **illustrative contract**. A real system must select limits based on business requirements, data design, processing costs, storage, risk level, and user experience.

### Expected learning outcomes

Learners will be able to distinguish units of length measurement; design limits across multiple layers; identify bugs caused by overly long inputs; implement backend validation; test boundary cases; and combine length limits with parameterization, allowlists, output encoding, and access control.

## 2. What risks do length limits address?

Without input limits, a request can consume excessive bandwidth, memory, CPU, or storage. A JSON payload with a very long string, an array of millions of elements, or deeply nested objects can strain parsers and business logic. A large search expression fed into a poorly designed regex can spike CPU usage. A long passage fed into an LLM system can increase token costs, latency, and the amount of context containing untrusted data.

| Scenario | Potential harm | Role of length limits |
| --- | --- | --- |
| Oversized request body | Consumes bandwidth, memory, parse time | Block request size at gateway/server before business processing. |
| Overly long string | Exceeds column limits, raises write and processing cost | Set distinct limits per data type and field meaning. |
| Deeply nested array or object | Consumes CPU/memory, risks stack overflow | Limit element count, key count, depth, and total size. |
| Regex processing long input | Increases ReDoS risk if regex pattern has poor complexity | Reduce characters evaluated; also fix regex or use a safe parser. |
| Long search query | Consumes query, log, and index resources | Limit keywords, filter count, and query complexity. |
| Large template/HTML | Increases render time and response size | Limit data per business rules; still context-encode output. |
| Very long prompt or document | Increases token/cost, overloads context, dilutes instructions | Set byte/token budgets, chunk counts, and permissions; still defend against prompt injection. |

Two problems must be distinguished:

1. **Controlling data volume:** large data can cause failures or resource exhaustion even without malicious syntax.
2. **Controlling how data is interpreted:** a short string like `' OR 1=1 --` is still dangerous if concatenated directly into SQL. Use prepared statements for values, mapping/allowlists for structure, and defenses appropriate to each sink.

## 3. "Length" can be measured in different ways

A number cannot be chosen without specifying the **unit of measurement**. With Unicode, byte length, UTF-16 code units, Unicode code points, and user-perceived characters are not always identical.

| Unit | Meaning | Use case |
| --- | --- | --- |
| Byte | Actual number of bytes when encoded, e.g. UTF-8 | HTTP payloads, storage limits, record sizes, data transmission. |
| UTF-16 code unit | Unit JavaScript uses for `string.length` | Limits in some JavaScript APIs/libraries; does not automatically equal displayed characters. |
| Unicode code point | Unicode code unit; e.g., a single emoji can be one code point | Text field contracts when measuring by code point. |
| Grapheme cluster | User-perceived character unit, which may span multiple code points | UI limits on usernames, displayed content; requires Unicode segmentation algorithms. |
| Element/key count/depth | Size of data structure | JSON arrays/objects, filters, query expressions. |
| Token | Unit computed by each model's tokenizer | Context/cost quotas for LLMs; cannot be inferred accurately from character count alone. |

Example in JavaScript:

```ts
const a = "A";
const emoji = "🙂";
const combining = "e\u0301"; // e + combining acute accent

console.log(a.length);                    // 1 UTF-16 code unit
console.log(emoji.length);                // 2 UTF-16 code units
console.log(Array.from(emoji).length);   // 1 Unicode code point
console.log(Buffer.byteLength(emoji, "utf8")); // 4 bytes
console.log(combining.length);           // 2 UTF-16 code units
console.log(Array.from(combining).length); // 2 code points
```

The `combining` string usually renders much like `é`, yet uses two code points; `"é"` in NFC form is normally one code point. A composite emoji built with joiners or modifiers can also comprise multiple code points while remaining a single grapheme cluster. Thus `string.length <= 80` in JavaScript **does not inherently mean** the user can enter at most 80 visible characters.

If business rules specify code points, `Array.from(text).length` can be used. If bytes are needed, use `Buffer.byteLength(text, "utf8")` on a Node.js server. If counting graphemes, consider `Intl.Segmenter` with appropriate configuration and environment support; rules must align across UI, backend, and database.

### Normalizing Unicode before checking

For ordinary text fields, systems may choose to normalize Unicode (`normalize("NFC")`), trim leading/trailing whitespace, or normalize formatting per business rules. **Limits must be applied to the final value that will be stored or processed**, after a clearly defined transformation pipeline. At the same time, cap raw input size before normalization to avoid processing huge strings.

Do not arbitrarily normalize passwords, signatures, tokens, binary data, or identifiers with strict comparison rules: altering bytes can corrupt the value. Frontend, backend, and database layers must agree on measurement units and canonicalization policies.

## 4. At which layers must length limits appear?

```mermaid
flowchart LR
    A["Untrusted client"] --> B["Gateway: header/body/upload limit"]
    B --> C["Parser: JSON/multipart, depth, element count"]
    C --> D["API: schema, per-field length"]
    D --> E["Business: scope and resource limits"]
    E --> F["Sink: SQL bind, HTML encode, OS API, LLM policy"]
```

**Limits at each layer serve different purposes.** Limiting the `title` field does not protect the parser from a 100 MB JSON body; a 32 KiB body limit does not stop a small object containing thousands of keys or excessive nesting. Some parsers have default limits, but do not assume those defaults fit your application.

### Transport layer: request/header/body

- Limit body size per endpoint type (`application/json`, `application/x-www-form-urlencoded`, `multipart/form-data`). File uploads need separate policies for file size, file count, part count, and total size.
- Limit URLs, query strings, headers, and cookies per server/proxy capabilities; avoid mismatched limits across layers causing ambiguous handling.
- Do not trust `Content-Length` alone: requests may use chunked transfer or omit declared length; measure actual bytes received during streaming.
- If decompressing or decoding data, control both pre- and **post-decompression** size to prevent small payloads from expanding into huge data blocks.

### Parser layer: data structure

A JSON payload of only a few KiB can still contain complex nested structures. Enforce limits on array element count, allowed field count, maximum depth, query parameter count, deserialized content size, and appropriate timeouts. Use maintained parsers; do not hand-roll parsers using regex.

### API contract layer: each field

For every field, specify data type, length measurement unit, min/max, empty/null policy, enum, and Unicode allowance. Undeclared fields should be rejected or handled under an explicit policy. **Do not use database column limits as the user contract**: that limit is typically the last layer and may mismatch displayed characters or business requirements.

### Business and sink layers

Returned record counts, filter counts, service call counts, search complexity, or tokens sent to LLMs also need separate budgets. After validation, still control how data reaches databases, OS commands, LDAP/XPath, HTML/templates, and LLMs. Length limits reduce risk scale, whereas sink-level anti-injection controls govern whether data is interpreted as syntax.

## 5. Designing a sound limit policy

Instead of assigning the same `.max(255)` to every string, design contracts around how users and the backend use the data:

| Sample field | Suggested rule in example | Rationale |
| --- | --- | --- |
| `title` | 1–80 Unicode code points after NFC and trim; max 256 UTF-8 bytes | Balances content limits with storage cost. |
| `description` | Optional; max 2,048 UTF-8 bytes | Longer content than title, yet still bounded. |
| `sort` | Only `newest`, `name`, `price`; no arbitrary strings | Enum handles syntax control, not length alone. |
| `limit` | Integer from 1 to 100 | For numbers, validate **value range** rather than digit count. |
| `tags` | Max 10 elements, each tag 1–30 code points | Caps large arrays while bounding each element. |
| JSON body | Max 32 KiB at parser/gateway | Stops resource-heavy requests before field validation runs. |

These are illustrative values, not universal standards for all products. Select limits based on real use cases, existing data, language characteristics, and system load. Consider whether both byte count and code point count must be capped; limiting only code points allows 80 emojis to consume far more bytes than 80 ASCII letters.

Validation errors must be clear and consistent. Typically, the server can return `413 Payload Too Large` for oversized bodies, `400 Bad Request` for fields violating the contract (some APIs use `422 Unprocessable Content`), `414 URI Too Long` for oversized URIs, and `431 Request Header Fields Too Large` for oversized headers. Actual codes depend on the gateway/framework and API contract. The client can display remaining characters, but server-side validation remains mandatory.

**Never silently truncate data** when users expect their exact input to be saved. Truncation can alter meaning, split Unicode improperly, create duplicate identifiers, or invalidate signatures/hashes. Clearly communicate limits and reject invalid inputs, unless business logic explicitly defines a specific truncation rule.

## 6. TypeScript example: backend byte and code point limits

The Express + Zod + PostgreSQL example below uses two layers: a 32 KiB JSON body limit on ingestion, followed by checking normalized values. Queries use bound parameters to prevent SQL injection. `requireAuthenticatedSession` is an assumed middleware that verifies the session and sets `res.locals.verifiedAccountId` from server-side information.

```ts
import express from "express";
import { z } from "zod";
import { Pool } from "pg";

const app = express();
const pool = new Pool();

// Applies to this endpoint; configure separately for forms and multipart if used.
app.use("/api/notes", express.json({ limit: "32kb", strict: true }));

const createNoteSchema = z.object({
  title: z.string(),
  description: z.string().optional(),
}).strict();

const countCodePoints = (text: string) => Array.from(text).length;

app.post("/api/notes", requireAuthenticatedSession, async (req, res, next) => {
  const result = createNoteSchema.safeParse(req.body);
  if (!result.success) {
    return res.status(400).json({ error: "INVALID_BODY" });
  }

  // Normalize per business contract before measuring field limits.
  const title = result.data.title.normalize("NFC").trim();
  const description = (result.data.description ?? "").normalize("NFC");

  const invalidTitle =
    title.length === 0 ||
    countCodePoints(title) > 80 ||
    Buffer.byteLength(title, "utf8") > 256;
  const invalidDescription = Buffer.byteLength(description, "utf8") > 2048;

  if (invalidTitle || invalidDescription) {
    return res.status(400).json({ error: "INPUT_LENGTH_OUT_OF_RANGE" });
  }

  // Obtain accountId from auth middleware, never from request body.
  const accountId = res.locals.verifiedAccountId;
  try {
    await pool.query(
      `INSERT INTO notes (account_id, title, description)
       VALUES ($1, $2, $3)`,
      [accountId, title, description],
    );
    return res.status(201).json({ created: true });
  } catch (error) {
    return next(error);
  }
});
```

In a real application, `requireAuthenticatedSession` must be implemented, parser errors (`entity.too.large`, invalid JSON, etc.) must be handled in error middleware, and limits must align with the gateway. The snippet illustrates only length limits; schemas may additionally require control-character checks, content rules, resource authorization, and rate limiting.

Explanation of defense layers:

1. `express.json({ limit: "32kb" })` lets the parser reject oversized JSON bodies **before** the handler manipulates data. This is not a rule for all content types.
2. Zod verifies exact types and rejects unexpected fields. An object, array, or number cannot substitute for `title`.
3. `normalize("NFC")` and `trim()` are applied before measuring per contract. `Array.from` counts code points; `Buffer.byteLength` counts UTF-8 bytes.
4. The query uses `$1`, `$2`, `$3` for **SQL values**. If `title` contains SQL-like syntax, the driver still handles it as data; length limits do not replace this step.
5. `verifiedAccountId` must come from a server-verified authenticated session. Length-valid input does not mean the caller has permission to modify arbitrary resources.

### If input is used to construct dynamic queries

A filter with `sort="price DESC"` is only 10 characters long yet must never be inserted directly into `ORDER BY ${sort}`. Instead, accept only enums such as `price_asc` or `price_desc` and map them to fixed SQL strings. For NoSQL queries, do not pass request objects into arbitrary filters; validate scalar types and construct allowed expressions on the server. For shell usage, use non-shell APIs or pass safe argument arrays. For HTML/templates, encode per display context. For prompt injection, separate data from authoritative instructions and control tool permissions.

## 7. Boundary cases to test

Testing length limits should not just send one long string and check whether the API returns an error. Test suites should cover boundary values, measurement units, and behavior when limits are exceeded.

| Test case | Illustrative input | Expectation |
| --- | --- | --- |
| Minimum valid field | `title="A"` | Accepted if other conditions hold. |
| Empty after trim | `title="   "` | Rejected; an empty title has no content. |
| Exact code point boundary | `title` with exactly 80 ASCII chars | Accepted when byte count also satisfies limit. |
| Exceeds code point boundary | `title` with 81 ASCII chars | Rejected with length error. |
| Multi-byte Unicode | 80 single emojis, 4 UTF-8 bytes each | Exceeds 256 bytes despite code points <= 80; rejected. |
| Combining Unicode sequence | `e\u0301` and `é` | Result after NFC matches policy; verify bytes and code points post-normalization. |
| Description at exact limit | UTF-8 string of exactly 2,048 bytes | Accepted if other constraints pass. |
| Description over limit | UTF-8 string of 2,049 bytes | Rejected. |
| Oversized body | JSON exceeding 32 KiB | Rejected by parser/gateway before handler, typically 413. |
| Wrong data type | `title` as array/object/number | Schema rejects without implicit coercion. |
| Extra field | Adding `role` or `accountId` | Strict schema rejects. |
| Complex JSON | Deeply nested objects/massive arrays, many keys | Structural limits enforced when endpoint supports nested structures. |
| Short injection payload | `title="' OR 1=1 --"` | If content-valid, still stored strictly as data via SQL binding. |
| Structure-controlling input | `sort="price DESC; ..."` | Rejected by enum/allowlist even when shorter than max length. |

At boundary `N`, test **N−1, N, N+1** in the exact published unit. For UTF-8 bytes, use multi-byte data; for Unicode, test combining marks, emojis, surrogates, and characters that normalize differently. When a frontend exists, check whether displayed notifications align with the backend.

Beyond HTTP status, verify the system writes no over-limit records, executes no unintended commands, alters no SQL structure, returns no unauthorized data, and leaks no stack traces when the parser rejects a request. Test using an HTTP client capable of sending large bodies/chunked requests, not just through browser forms.

## 8. Common mistakes

- **Using only `maxlength` in HTML:** callers can bypass the UI; server-side validation is mandatory.
- **Confusing measurement units:** JavaScript `.length`, code points, graphemes, and UTF-8 bytes are not equivalent.
- **Limiting fields while forgetting body size:** huge requests still consume resources before field validation runs.
- **Limiting body size while forgetting structure:** a small payload can still contain excessive branches, filters, or depth.
- **Relying solely on `Content-Length`:** actual received data must still be bounded during streaming or decompression.
- **Assuming short input is safe:** strings carrying SQL, OS command, template, or prompt instructions can be very short.
- **Using complex regexes and thinking length limits cure ReDoS:** limits reduce scale, but catastrophic patterns must be fixed.
- **Silently truncating data:** can cause identifier collisions, data loss, or broken Unicode rendering.
- **Ignoring post-transformation data:** decoding, normalization, or deserialization can alter length/meaning; maintain consistent validation policies at each stage.

## 9. Checklist for a new endpoint

1. Does every field have min/max limits, a measurement unit, and empty/null rules suited to business logic?
2. Do the gateway/parser cap body, headers, URL, multipart, JSON depth, element count, and decompressed size?
3. Are normalization, percent-decoding, transcoding, and length measurement consistent across frontend, backend, and database?
4. Is data validated after decoding/normalization and before reaching sinks?
5. Do SQL/NoSQL, shell, LDAP/XPath, HTML/templates, and LLMs have context-appropriate anti-injection controls independent of length limits?
6. Are error messages understandable, consistent, free of internal details, and free of silent content loss?
7. Are there tests for `N−1 / N / N+1`, multi-byte UTF-8, invalid types, large bodies, deep structures, and short injection payloads?

**Core principle:** length limits control **how much data** an application accepts and processes; input validation, authentication/authorization, and sink defenses control **meaning, usage rights, and how data is interpreted**. These layers must be designed together to reduce injection and resource abuse risks.
