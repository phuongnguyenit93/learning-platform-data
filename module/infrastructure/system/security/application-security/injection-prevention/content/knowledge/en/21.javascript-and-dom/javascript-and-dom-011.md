# Client-side validation is not enough: protecting JavaScript, the DOM, and APIs at the right trust boundary

## 1. The most important message

**Client-side validation** checks data in the browser before sending it to the server: HTML `required`, `minlength`, `pattern`, JavaScript/TypeScript checks, instant error messages, or disabling a button. This is a **UX-improvement tool** helping users fix mistakes quickly and reducing ordinary invalid requests.

However, **the browser belongs to a caller-controlled environment**. An API cannot treat form validation as proof that data is genuinely valid, the caller is authorized, or a string cannot cause injection. Callers can send HTTP requests from other applications, modify payloads, bypass the UI, use a modified client, or submit data to endpoints/jobs that never went through the original form.

Therefore:

> **All data received from the client remains untrusted input on the server.** Client-side validation assists users; server-side validation, authentication, authorization, and interpreter protection determine security.

In the **Injection Prevention** module, this is especially vital when data reaches interpreters with distinct syntax: SQL, NoSQL filters, shell commands, LDAP/XPath, template engines, and HTML/DOM. A field checked in JavaScript via regex does not automatically become a **SQL parameter**, **HTML-safe content**, or a **safe OS command**.

### Learning Objectives

After this lesson, you can:

1. Explain why `required`, `pattern`, JavaScript validation, and disabled controls are not security boundaries.
2. Distinguish **client-side UX validation**, **server-side input contracts**, **authentication**, **object authorization**, and **output protection**.
3. Design APIs that trust data only after parsing and schema validation at **every entry point**.
4. Identify DOM-based XSS from `location`, fragments, messages, or API results to `innerHTML` and other DOM sinks.
5. Prevent injection using parameterization, output encoding, allowlists, and structured APIs tailored to each interpreter.
6. Write negative tests for UI-bypassing requests, mass assignment, cross-tenant access, URLs/DOM, and asynchronous data flows.

## 2. Trust boundary: browser checks do not mean the server may trust

A form processing flow:

```mermaid
flowchart TD
    U["User / device / browser"] --> C["HTML + JavaScript validation"]
    C --> R["HTTP request"]
    X["Other client / script / API caller"] --> R
    R --> S["Server: parse and validate schema"]
    S --> A["Authentication + authorization"]
    A --> B["Business rules and context-proper canonicalization"]
    B --> Q["DB / search / shell / template / service"]
    Q --> O["Response with output encoding"]
    O --> D["Browser: render with safe DOM API"]
```

Notably, the **other client → HTTP request** path never needs to run the webpage's JavaScript. Even a legitimate browser can run extensions, DevTools, automation scripts, or an outdated cached frontend version. The server can only rely on what it **independently verifies**.

| Layer | Primary responsibility | Cannot replace |
| --- | --- | --- |
| HTML input constraints | Helps users enter right types/lengths | Authenticating privileges, blocking requests crafted outside forms |
| JavaScript/TypeScript validation | Early feedback, UX alignment with expected schema | Proving the client sent valid or unmodified values |
| API schema validation | Parses types, structure, limits, formats, strips unexpected fields | Proving the caller holds rights to the object |
| Authentication | Identifies principal via valid session/token | Granting every action or resource requested by principal |
| Authorization | Checks principal + action + resource + tenant | Preventing injection in SQL/shell/HTML |
| Parameterization / encoding / safe APIs | Keeps data separate from interpreter syntax | Replacing all business validation or permissions |
| Monitoring / rate limits | Detects abuse, caps load | Proving a request was authorized |

**Defense in depth** does not mean repeating identical checks everywhere without clear purpose. Each layer must verify **what it has authority to verify**.

## 3. Why are HTML constraints insufficient?

Example account creation form:

```html
<form id="register">
  <label for="username">Username</label>
  <input
    id="username"
    name="username"
    type="text"
    required
    minlength="3"
    maxlength="24"
    pattern="[A-Za-z0-9_-]{3,24}"
  />
  <button type="submit">Register</button>
</form>
```

These attributes help **browser constraint validation**, yet:

- The browser does not prove the final request has `username` matching the pattern.
- An API client can send a body completely unlike the form, including objects, arrays, `null`, or huge strings.
- Older frontends or alternative entry paths might not use these HTML attributes.
- `maxlength` is not an HTTP body size limit or database column limit on the server.
- Patterns only check **shape**, not whether the username already exists, is banned, belongs to a tenant, or is authorized to register.
- Clients can send fields absent from the UI such as `role`, `isAdmin`, `tenantId`, or `price`.

For instance, the following body must not be automatically trusted merely because the form **has no** `role` field:

```json
{
  "username": "guest123",
  "role": "admin",
  "isAdmin": true
}
```

If the backend copies the entire request object into an entity, it can suffer **mass assignment/overposting**. This is not strictly a parser injection bug, yet shares the same root: **letting client data control properties the server ought to decide**.

### Disabled and hidden fields are purely UI

A `disabled` input may be omitted during normal form submission; a `hidden` input is not directly visible; a JS-disabled button can prevent clicking through the UI. **None of these mechanisms prove authorization.** The backend must never skip delete-permission checks just because "the delete button was hidden from normal users".

Likewise, `readonly` only affects how the browser lets users edit values. An `orderTotal` field disallowed from UI edits can still be submitted with a modified value; the server must **compute totals itself from authoritative pricing tables/configs**.

## 4. Illustrating the gap: frontend right, API still wrong

Suppose a React frontend restricts item quantity to 1–10:

```tsx
import { useState } from "react";

function QuantityForm() {
  const [quantity, setQuantity] = useState(1);

  async function submit() {
    if (!Number.isInteger(quantity) || quantity < 1 || quantity > 10) {
      alert("Quantity must be between 1 and 10");
      return;
    }
    await fetch("/api/orders", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ productId: "product-id-from-route", quantity }),
    });
  }

  return (
    <button onClick={submit}>Create order with quantity {quantity}</button>
  );
}
```

The frontend handles part of its UX job properly: it avoids sending out-of-range values **through its own handler**. Yet `POST /api/orders` must still handle direct requests from other clients, strings instead of numbers, negative numbers, huge numbers, or bodies with disallowed fields.

### Server-side anti-pattern

```js
// UNSAFE: assumes frontend already validated.
app.post("/api/orders", async (req, res) => {
  const order = await db.orders.create(req.body);
  res.json(order);
});
```

This risks accepting fields users must not control—such as `ownerId`, `unitPrice`, `discount`, or `status`—depending on ORM/model. **Schema validation** and explicitly specifying writable fields are required; prices and ownership must come from the server.

### Fix using typed data and business permissions

```ts
import { z } from "zod";

const CreateOrder = z.object({
  productId: z.string().uuid(),
  quantity: z.number().int().min(1).max(10),
}).strict();

// Pseudocode controller: req.user created by auth middleware,
// db is a service repository with proper auth checks and transactions.
app.post("/api/orders", requireAuth, async (req, res, next) => {
  const result = CreateOrder.safeParse(req.body);
  if (!result.success) {
    return res.status(400).json({ error: "INVALID_ORDER_INPUT" });
  }

  try {
    const product = await db.products.findById(result.data.productId);
    if (!product || !product.active) {
      return res.status(404).json({ error: "PRODUCT_NOT_FOUND" });
    }

    // Price and order owner come from server-authoritative sources.
    const order = await db.orders.create({
      ownerId: req.user.id,
      productId: product.id,
      quantity: result.data.quantity,
      unitPrice: product.currentPrice,
    });
    return res.status(201).json({ id: order.id });
  } catch (error) {
    return next(error);
  }
});
```

The example assumes application-defined services, request types, and authentication middleware; it is not a standalone runnable program. Production also requires checking inventory, other quotas, pricing consistency, CSRF if using cookie auth, and idempotency/transactions for payment orders. Key point: **the server selects fields, pricing, and principal, rather than taking everything from the body**.

## 5. Type validation, format validation, and business semantics differ

A value valid by JavaScript type is not necessarily valid by business contract, much less authorized:

| Field | Syntax/type check | Business/authoritative check |
| --- | --- | --- |
| `quantity` | Integer, 1–10 | Stock availability, user quotas, sales policy |
| `username` | Proper format, length, encoding | Uniqueness, reserved names, account state |
| `documentId` | UUID/string per contract | Does document exist and can caller read/edit it? |
| `redirectUrl` | Parseable URL | Allowed host/scheme, avoiding open redirects |
| `sortBy` | Enum of specific columns | Is that column exposed to the current role? |
| `price` | Properly formatted numeric | **Never trust client price**; look up server pricing source |
| `role` | Possibly string in enum | **Never let regular users set their own role** |
| `htmlBody` | String, byte limit | Whether rich HTML is allowed, sanitizer, and proper sink |
| `searchTerm` | String, length limit | Query must be parameterized and cost-bounded |

Do not write "input validation means stripping all dangerous characters". A comment containing `<`, an SQL lesson containing quotes, or a filename containing spaces **can be completely valid**. Primary injection defense is **preventing data from becoming executable syntax**, whereas input validation defines **which values fit the contract**.

## 6. JavaScript and TypeScript validation have their own limits

JavaScript is dynamically typed. Frontends can check `typeof`, use libraries like Zod, or validate forms. However, **client-side type checking is not binding on the HTTP server**.

### TypeScript does not validate JSON at runtime

```ts
type Profile = {
  displayName: string;
  age: number;
};

// UNSAFE as a runtime validation control:
const profile = (await response.json()) as Profile;
```

The `as Profile` operator is purely a **compile-time TypeScript assertion**; it inspects nothing in real JSON. Any JSON parser can return objects missing fields, holding wrong types, or carrying extra fields. Whenever data crosses network, storage, DOM, or message channels, **parse and validate at runtime** at the usage boundary.

```ts
import { z } from "zod";

const ProfileSchema = z.object({
  displayName: z.string().min(1).max(80),
  age: z.number().int().min(0).max(120),
}).strict();

const raw: unknown = await response.json();
const profile = ProfileSchema.parse(raw);
```

Here the schema helps the frontend validate API data for controlled display; **the backend must still validate its own requests**. Validating server responses on the client protects against data/contract bugs, yet never prevents attackers from sending direct requests to the server.

### `Number()`, `parseInt()`, and type coercion do not replace contracts

Type coercions can yield unexpected behaviors:

| Input | Watch out for |
| --- | --- |
| `"10"` | String, not a JSON number; backend must decide whether coercion is permitted |
| `"10abc"` | Some parsers accept the numeric prefix and drop the trailing part |
| `""` / whitespace-only string | Some coercions return unexpected results |
| `null` / `undefined` | Different meanings, especially in JSON and optional fields |
| `NaN` / `Infinity` | Not valid JSON numbers; block in internal JS numeric flows |
| Very large numbers | Exceed type/precision limits, especially JavaScript integers |

For instance, when handling money, use smallest integer units or proper decimal types rather than unchecked floats, and **authoritative prices/taxes/discounts must never come from the client**.

### Frontend regexes do not guarantee identical backend interpretation

Regular expressions in HTML `pattern`, JavaScript, and a backend language can differ in anchoring, Unicode, case folding, or flags. Never build a "validation security contract" around a regex maintained only on the frontend. **Shared schemas** can improve UX consistency, yet the server must independently verify and test encoding, length, normalization, and boundary values.

## 7. Server-side validation is necessary, yet alone still insufficient against injection

Suppose an API verifies a `searchTerm` string is valid type and at most 100 characters. If the backend then concatenates that string into SQL or shell source, injection vulnerabilities **can still exist**.

```js
// UNSAFE, even when searchTerm is a string <= 100 chars.
const sql = "SELECT * FROM products WHERE name = '" + searchTerm + "'";
await db.query(sql);
```

Replace with database driver parameterization:

```js
// Placeholder syntax illustrated in PostgreSQL style.
const result = await db.query(
  "SELECT id, name FROM products WHERE name = $1",
  [searchTerm]
);
```

A value containing quotes remains **parameter data**, never becoming part of SQL syntax. Similarly:

- **SQL/NoSQL:** use dialect-proper bindings/query builders; control operators, identifiers, and dynamic fields via allowlists.
- **OS command:** avoid shell strings, use fixed executables + argument lists; still guard against command option injection.
- **LDAP/XPath:** use language- and position-proper escaping/parameterization, never concatenating raw expressions.
- **Templates:** template source must be trusted; inputs are context values, never compiled from user strings.
- **HTML/DOM:** use text nodes/HTML escaping for text; dedicated sanitizers when rich HTML is permitted.
- **LLM/tools:** treat external content as data, never letting it decide unverified tool actions/permissions.

**Validation defines valid data; parameterization and contextual encoding ensure data cannot become commands.** Both belong in their proper places.

## 8. DOM-based XSS: data can become HTML right inside the browser

Some apps render little HTML on the server and use JavaScript to read URL fragments, query strings, `localStorage`, API responses, or `postMessage` to update the DOM. Note this: **a server can return a completely static HTML page yet DOM-based XSS still occurs client-side** if JavaScript passes data into an HTML parser.

Example of a page displaying a title from the URL:

```js
// UNSAFE if URL data is untrusted.
const titleFromUrl = new URLSearchParams(location.search).get("title") || "";
document.querySelector("#page-title").innerHTML = titleFromUrl;
```

`innerHTML` turns the string into an **HTML fragment** for the browser to parse. If the goal is simply displaying a title, there is no reason for input to dictate DOM structure.

Fix with a text sink:

```js
const titleFromUrl = new URLSearchParams(location.search).get("title") || "";
const title = document.querySelector("#page-title");

if (title instanceof HTMLElement) {
  title.textContent = titleFromUrl; // Data is not parsed as HTML.
}
```

Here `titleFromUrl` is URL-controlled data; `textContent` creates an appropriate text node. Users can enter `<`, `>`, quotes and see them displayed as text without needing a blacklist.

### Frequently overlooked sources

| JavaScript source | Why is it still untrusted? |
| --- | --- |
| `location.search`, `location.hash`, `location.pathname` | URLs can be crafted by others or edited by users |
| `document.referrer` | Navigation origin info is not data authorization |
| `localStorage` / `sessionStorage` | Data can be altered by scripts/programs in related contexts |
| API responses | Backend can return data created by other users, CMS, or partners |
| `postMessage` | Messages require checking `origin`, `source`, and matching schema |
| DOM attributes / `dataset` | May be produced from untrusted data or other components |
| WebSocket / SSE | Channels do not automatically make payloads HTML-safe |
| Markdown/editor output | Formatted content can carry raw HTML or off-policy URLs |

### Sinks needing review

| DOM/JS sink | Risk if value is untrusted |
| --- | --- |
| `innerHTML`, `outerHTML`, `insertAdjacentHTML` | Inserts string as HTML fragment |
| `document.write` | Feeds string to HTML parser in applicable contexts |
| `eval`, `Function`, string-code timers | Feeds string to JavaScript interpreter |
| `setAttribute("on...", value)` | Event handler attributes carry code semantics |
| URL-bearing attributes like `href`, `src` | Scheme, destination, redirects, and resources need control |
| Framework raw HTML directives | Bypasses framework default text rendering/escaping |
| Template source compilers | Can cause client/server template/expression injection |

Not every use of an API in the table is automatically a vulnerability; risk depends on **data source, processing, context, and privileges**. Trace from source to sink.

## 9. HTML, URL, and JavaScript contexts need distinct controls

### Plain text: prefer text nodes and framework interpolation

```tsx
function Comment({ content }: { content: string }) {
  return <p>{content}</p>;
}
```

React renders strings inside JSX interpolation as text by default, never parsing them as markup. Similarly, Vue `{{ text }}` and proper text bindings reduce the need for raw HTML APIs. Never swap in `dangerouslySetInnerHTML`, `v-html`, Svelte `{@html}`, or `|safe` when only displaying text.

### HTML rich text: sanitizer, not "frontend validated"

If content uses HTML formatting, apply a maintained sanitizer configured with a **tag/attribute/URL allowlist** and test against real DOM/browsers. Example using DOMPurify in a frontend with a suitable DOM environment:

```js
import DOMPurify from "dompurify";

function renderRichText(container, untrustedHtml) {
  const cleaned = DOMPurify.sanitize(untrustedHtml, {
    ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "br", "a"],
    ALLOWED_ATTR: ["href", "title"],
  });

  container.innerHTML = cleaned;
}
```

This illustrates a simple comment policy, **not a guarantee for every scenario**. Verify URL schemes, browser environments, sanitizer versions, Markdown/editor plugins, and never concatenate raw HTML onto sanitized fragments later. When using CSP Trusted Types, DOM sinks may require `TrustedHTML` created by a dedicated policy; never bypass enforcement with a passthrough policy.

### URLs are not verified by HTML escaping alone

A URL can be syntactically valid yet carry a disallowed scheme/destination. For a host-pinned documentation link:

```js
const ALLOWED_HOSTS = new Set(["docs.example.org"]);

function safeDocsUrl(raw) {
  const url = new URL(raw);
  if (url.protocol !== "https:" ||
      !ALLOWED_HOSTS.has(url.hostname) ||
      url.username !== "" || url.password !== "") {
    throw new Error("URL_NOT_ALLOWED");
  }
  return url.href;
}

function showDocsLink(parent, rawUrl, label) {
  const link = document.createElement("a");
  link.href = safeDocsUrl(rawUrl);
  link.textContent = label;
  link.rel = "noopener noreferrer";
  parent.replaceChildren(link);
}
```

This is an **illustrative policy** for a documentation host, not a universal allowlist. If the backend fetches URLs itself, also control IP/DNS, redirects, ports, and network egress for SSRF risks. Never treat HTML escaping as proof that `javascript:` URLs, cross-tenant paths, or off-policy links were prevented.

### JavaScript/attributes/CSS are not HTML text

Do not concatenate input into JavaScript source, event handler attributes, or CSS strings assuming HTML escaping solves everything. When embedding data in script blocks, use context-proper serializers/helpers (handling closing script tags when needed), or avoid embedding source by using data binding. For colors/font sizes, accept enums/ranges and let code build DOM styles instead of letting users write arbitrary CSS/JS.

## 10. `postMessage`: valid sender origin does not prove valid payload

Webpages communicate across iframes, popups, or windows via `window.postMessage`. A loose listener can accept messages from unintended sources and use their content to update the DOM, navigate, or trigger actions.

Anti-pattern:

```js
// UNSAFE: neither verifies sender nor protects HTML sink.
window.addEventListener("message", event => {
  document.querySelector("#notice").innerHTML = event.data.html;
});
```

Here there are **two distinct flaws**: verifying sender/message type and protecting the DOM sink. Fixing only one is insufficient. Example for a message channel used solely to send text notices:

```js
const TRUSTED_ORIGIN = "https://widgets.example.org";
const trustedFrame = document.querySelector("#trusted-widget");

window.addEventListener("message", event => {
  if (event.origin !== TRUSTED_ORIGIN) return;
  if (!(trustedFrame instanceof HTMLIFrameElement)) return;
  if (event.source !== trustedFrame.contentWindow) return;

  const data = event.data;
  if (!data || typeof data !== "object" ||
      data.type !== "notice" ||
      typeof data.text !== "string" ||
      data.text.length > 200) {
    return;
  }

  const notice = document.querySelector("#notice");
  if (notice instanceof HTMLElement) {
    notice.textContent = data.text;
  }
});
```

Assuming the iframe URL is app-configured as trusted rather than user-chosen. `event.origin` requires exact origin matching per policy, `event.source` confirms the expected window, and schema guarantees type/length. For outgoing messages, set specific `targetOrigin` instead of `"*"` when recipients must be restricted.

Even when a message comes from a trusted origin, the payload can still contain untrusted data **received by the widget from other users or partner APIs**. Therefore `data.text` still renders via `textContent`, and **backend actions must never be authorized solely on an event message**.

## 11. Never use UI state as proof of authorization

The frontend can hide a button if `role !== "admin"`, use route guards, or store `isAdmin` in state. These checks assist UX, yet never replace **server authorization**.

```tsx
function AdminPanel({ canDelete }: { canDelete: boolean }) {
  return (
    <div>
      {canDelete && <button>Delete resource</button>}
    </div>
  );
}
```

That condition only decides **whether the button renders**. Backend `DELETE /api/documents/:id` still needs to resolve the principal from trusted credentials and verify the document belongs within permitted scope:

```ts
// Illustrative pseudocode: auth middleware and repository supplied by app.
app.delete("/api/documents/:id", requireAuth, async (req, res) => {
  const id = req.params.id;
  if (!isValidDocumentId(id)) {
    return res.status(400).json({ error: "INVALID_ID" });
  }

  const document = await db.documents.findById(id);
  if (!document) {
    return res.status(404).json({ error: "NOT_FOUND" });
  }

  const allowed = await accessPolicy.canDelete(req.user, document);
  if (!allowed) {
    return res.status(403).json({ error: "FORBIDDEN" });
  }

  await db.documents.deleteByIdWithPolicy(document.id, req.user);
  return res.status(204).end();
});
```

`deleteByIdWithPolicy` represents a persistence operation verifying permissions/constraints at write time, avoiding relying solely on an earlier read when resources can change concurrently. In multi-tenant systems, policies must verify **principal + action + resource + tenant + state**, never trusting client-sent `tenantId`. Where needed, use transactions, atomic predicates, or row-level security to prevent race conditions between authorization checks and updates.

### A syntactically valid ID can still be unauthorized

A syntactically flawless UUID carries zero information on whether the caller may read or delete that object. This is the classic cause of **broken object-level authorization (BOLA/IDOR)**. Never treat this flaw as "missing validation regex"; fix **authorization grounded in authoritative data and principal**.

### CORS is not API access control

**CORS** governs browser cross-origin response reading and preflight checks where applicable; it **does not authenticate users** and does not stop requests sent from other clients. Never use "only allow frontend origin" as grounds to omit API authentication/authorization.

For state-changing endpoints using cookie authentication, evaluate **CSRF**: SameSite cookies, anti-CSRF tokens, or Origin/Referer checks per architecture and policy, alongside server authentication/authorization. CSRF protection **does not** replace parameter binding, output encoding, or resource authorization.

## 12. Hidden inputs, localStorage, JWT payloads, and client-asserted data

These sources commonly cause confusion:

| Data | What can the server trust? | Correct design |
| --- | --- | --- |
| Hidden field `ownerId` | **Nothing**; value sent by client | Take owner from session/principal |
| Disabled `price` | **Nothing**; client can send another price | Fetch from catalog/pricing service |
| `localStorage.role` | **Nothing**; storage controlled by client environment | Server resolves roles from principal/policy |
| JWT claims on frontend | Only readable data on client | Server **verifies signature, issuer, audience, expiry, policy** before trusting token |
| `tenantId` in request | Carries no inherent authority | Check tenant permissions and resource link |
| `approved=true` in body | Carries no approval authority | Approval decided by authoritative actor/workflow |
| `clientValidated=true` | Proves no validation occurred | Server validates itself |
| Field `htmlSafe=true` | Proves no sanitization occurred | Sanitizer and HTML sink policy decided by app |

**JWT note:** decoding a JWT payload on the client or server **is not signature verification**. The server may rely on claims only after verifying the token under the deployed mechanism and checking required conditions; moreover, permissions can change after token issuance. Never use a plain JSON-body claim to replace a verified token.

### Never trust browser state even if initially server-sent

An SPA may initialize state from the server, yet state living in the client environment can be modified. It is appropriate for displaying buttons/modes, **not as final approval** for payments, deletions, or privilege grants.

## 13. Canonicalization and parser mismatch: validating the wrong representation stays dangerous

A request may pass through multiple layers: URL decoding, JSON parsing, Unicode normalization, business validation, database drivers, HTML encoders, and browser parsers. A system can break when **validating one representation while using another**:

```text
Client input
  → URL decode
  → API parser
  → Normalize/canonicalize per contract
  → Validate type and semantic constraints
  → Pass via interpreter-appropriate API
  → Output encode for exact browser context
```

Do not read this diagram as "decode as many times as possible". **Double decoding** or misordered canonicalization can produce new input variants after validation. Clearly establish at which boundary strings are decoded and ensure later steps **do not alter meaning while bypassing prior checks**.

### Path and Unicode example

If an API accepts filenames, the frontend might block `/` or `..`, yet the server still must:

- Avoid accepting raw filesystem paths from clients whenever possible; use internal IDs.
- Define roots/workspaces and verify permissions on real files.
- Account for URL decoding, OS-specific separators, Unicode normalization, symlinks, and race conditions.
- Never rely on browser-oriented regexes alone to prevent backend path traversal.

For usernames, a system might normalize case/Unicode to prevent lookalike accounts; canonicalization policies must remain **consistent across creation, login, lookup, and authorization**, without erasing meaningful data distinctions.

### Parser mismatch and injection

For example, a frontend allows only alphanumeric characters in `sortBy`, yet the backend interpolates `sortBy` as an SQL identifier. An alphanumeric regex can still expose an unauthorized column, such as an internal column. Use an **allowlist mapping from business enums to code-literal identifiers**, never putting a "clean-looking" string straight into query structure.

```ts
const SORT_COLUMNS = {
  newest: "created_at",
  price: "unit_price",
  name: "display_name",
} as const;

type SortKey = keyof typeof SORT_COLUMNS;

function resolveSortColumn(untrustedKey: unknown) {
  if (typeof untrustedKey !== "string" ||
      !Object.prototype.hasOwnProperty.call(SORT_COLUMNS, untrustedKey)) {
    throw new Error("INVALID_SORT");
  }
  return SORT_COLUMNS[untrustedKey as SortKey];
}
```

Here the application can select only **three code-controlled identifiers**; the query builder/driver must still be used properly. If columns vary by role or tenant data, add authorization policies. Never assume frontend string checks replace backend mapping.

## 14. File uploads and large data: frontend file pickers do not protect the backend

An upload form may have `accept="image/png,image/jpeg"`, cap file size in JavaScript, or show the upload button only to authorized users. **None of these are sufficient proof of file contents or upload permission.**

```html
<input type="file" accept="image/png,image/jpeg" />
```

The `accept` attribute assists file selection in the UI, yet another client can still send arbitrary bytes with any chosen filename or `Content-Type`. The server must inspect **actual bytes and metadata** per contract.

### Safer upload processing flow

1. Authenticate caller, verify upload action, and check quotas/target resource.
2. Cap **request bytes, file count, read timeout, and concurrency** at gateway/server without buffering entire files into RAM first.
3. Check content-type per policy, yet **never trust client-supplied MIME alone**; inspect file signatures/parse using libraries suited for allowed formats.
4. Store under **server-generated names/IDs**, in non-executable locations with proper filesystem permissions; keep original filenames strictly as metadata.
5. If generating thumbnails, extracting archives, converting formats, or reading metadata via external tools, isolate processes, restrict filesystem/network, and prevent command/argument injection.
6. If files become browser-viewed HTML, Markdown, SVG, PDF, or templates, define appropriate **serving and sanitization/encoding**; prevent uploaded content from running scripts on the application's origin.
7. When files are malicious or violate policy, never return raw parser exceptions or fall back to higher-privilege parsers.

**Never equate file extension with file type.** A `photo.png` path and `image/png` header can still carry invalid, oversized, or parser-exploiting contents. For complex formats (archives, SVG, office docs), enforce dedicated policies on parsers, macros/scripts, embedded content, decompression bombs, and egress. Frontend validation merely catches ordinary mistakes prior to upload.

### Filenames are also untrusted text

Uploaded filenames can be displayed in dashboards, stored in DBs, emailed, or passed to processing command lines. Never use them as raw HTML, shell arguments with unchecked option parsing, or arbitrary filesystem paths. A value stored safely via prepared SQL can still trigger **second-order injection** when a worker uses it later.

## 15. Workers, queues, and third-party APIs: validate at every authoritative entry point

Many systems span frontend, backend, and workers:

```mermaid
flowchart LR
    A["Frontend form validation"] --> B["HTTP API"]
    X["Automation / webhook / API client"] --> B
    B --> C["Schema + principal + business policy"]
    C --> D[("Queue / Database")]
    D --> E["Worker"]
    E --> F["Parser / renderer / command"]
    F --> G["HTML / email / PDF / storage"]
```

The backend must validate requests before accepting them. Yet workers must not assume every queue message has trusted provenance either, especially when:

- Queues receive data from webhooks/partners or multiple services with varying privileges.
- Records were stored by older frontend/backend versions.
- Databases contain content entered by other users or admins.
- Workers reuse a field in a new context—e.g., filename passed to a shell or text passed to a template source.
- Authorization changed since the message was queued.

Workers need **message contracts**, provenance authentication where architecture requires, schema versioning, task authorization, and resource limits. Whenever invoking a new interpreter, guard that interpreter's boundary. The API validating `description` as a string helps nothing if a worker treats `description` as template code.

### Avoid treating data fetched from your own server as trusted HTML

An internal API can return a comment stored in the DB. The frontend receives it via `fetch` and uses `innerHTML`: DOM XSS occurs at client rendering even though the server verified `comment` was a string of at most 1,000 characters. **Text rendering or an HTML sanitizer** is needed, not just a backend string schema.

Thus the complete statement is:

> **Client-side validation does not replace server validation, and server validation does not replace output encoding/authorization at the point of use.**

## 16. Error handling, quotas, and retries: never "loosen" rules so requests succeed

When input is invalid or the backend cannot verify permissions, the system should return clear errors rather than switching to a check-bypassing mode.

| Failure | Appropriate behavior | Anti-pattern |
| --- | --- | --- |
| Mistyped JSON body or extra fields | `400`/`422` per API contract, halt processing | Coercing object to string and accepting |
| Unauthenticated | `401` per auth mechanism | Relying on `isLoggedIn=true` on client |
| Unauthorized for resource | `403` or hiding resource existence per policy | "Frontend hid button so server skips check" |
| Object does not exist | `404` when appropriate | Using user ID for unbounded queries |
| File too large | `413` or quota error | Reading entire file into memory before checking |
| Dependency error/timeout | Controlled service error | Allowing operation without authz |
| HTML sanitizer error | Render plain text or reject per contract | Rendering raw HTML to preserve formatting |
| Expensive query | Limits, timeouts, rate limits | Dropping all limits on client retries |

**Rate limiting** should be enforced at the server/gateway by identity, IP, or appropriate policy to curb abuse; counters placed solely in JavaScript can be bypassed. For sensitive writes, consider idempotency keys and transactions so retries do not create duplicate side effects. Yet client-sent idempotency keys **grant no privileges** and must be scoped by principal/resource.

### Avoid sending sensitive diagnostics to the frontend

Error responses should use stable error codes and optional correlation IDs instead of raw SQL, LDAP, shell stderr, stack traces, internal paths, or other users' data. Clients can display helpful messages mapped from error codes. Server logs must also restrict PII, tokens, raw HTML/scripts, and strings enabling log forging.

### Client UX should still remain good

There is no need to remove frontend validation. It improves UX, reduces failed requests, and aids accessibility when implemented cleanly. Share contract definitions where appropriate, yet **never place any final privilege decision in the browser**. The server always verifies independently.

## 17. Testing matrix: bypassing UI and checking sink protections

Effective testing must **send requests directly to APIs** and inspect side effects, rather than merely clicking through forms. Distinguish three groups: **input contracts**, **authorization/business invariants**, and **interpreter/output safety**.

| Scenario | Input/condition | Expected result |
| --- | --- | --- |
| Form submits valid data | Username or quantity fits contract | Succeeds if authorized |
| Direct request bypassing JS | Body skips form | Backend still validates completely |
| Missing required field | No `productId` | Rejected before DB write |
| Wrong JSON type | `quantity = "3"` when schema requires number | Rejected or coerced per explicit contract; never trust TS types |
| Out-of-range number | `quantity = -1` or huge | Rejected at backend |
| Extra field | `isAdmin = true`, `unitPrice = 0` | Strict schema/explicit assignment; extra fields never saved |
| Tampered hidden field | `ownerId` differs from principal | Server uses trusted identity |
| Disabled action called directly | Normal user sends delete request | Authorization denies, nothing deleted |
| Cross-tenant UUID | Valid ID, wrong owner | Denied/no data leakage |
| Disallowed sort field | `sortBy = internalSecret` | Backend allowlist mapping |
| Text with SQL chars | Quotes, semicolons | Treated as data; parameterized query |
| Text with HTML | `<b>Sample</b>` | Rendered as text if no rich HTML feature |
| DOM source from URL | `title` contains HTML-like text | `textContent` creates no unintended elements |
| Message from wrong origin | `postMessage` from foreign origin | Handler ignores |
| Message valid origin, bad schema | `text` is object or too long | Rejected before DOM update |
| Disallowed URL | Out-of-policy scheme/host | Never assigned to navigation/link sinks |
| Wrong uploaded file type | Header says image, bytes mismatch | Server distrusts MIME/extension |
| Oversized file | Huge body | Quotas applied immediately at streaming/gateway |
| Content from DB/queue | Raw user text read back later | Never elevated to template/shell/HTML source |
| Backend sanitizer failure | Rich HTML uncleaned | Never falls back to raw HTML |
| Server auth/authz failure | Dependency timeout | Never defaults to ALLOW |
| Weird Unicode/encoding JSON | Strings normalized across steps | Never validate before decoding into different value |
| API succeeds yet wrong side effect | DB records off-policy owner/price | Test fails on unauthorized writes |
| Frontend lacks validation | Legacy browser or disabled JS | Backend still protects all critical paths |

### Context-aware response testing

An API can return schema-valid data yet remain dangerous if the frontend uses `innerHTML`. Include **browser integration tests** verifying the final DOM contains no unintended elements or event handlers. Simultaneously test server-side that rejected requests never trigger DB writes, queue publishes, emails, or dangerous shell/DB queries.

## 18. Writing practical regression tests

### 18.1. Unit-testing server contracts, not just UI validation

A small unit test with Node.js + Zod demonstrating **client-built request bodies must not be trusted**:

```ts
import assert from "node:assert/strict";
import test from "node:test";
import { z } from "zod";

const CreateOrder = z.object({
  productId: z.string().uuid(),
  quantity: z.number().int().min(1).max(10),
}).strict();

const id = "912c18e3-89a3-437c-9f0f-a7b74aa0d3c1";

test("accepts contract-valid body", () => {
  assert.equal(CreateOrder.safeParse({
    productId: id, quantity: 2,
  }).success, true);
});

test("rejects extra fields even if frontend never sends them", () => {
  assert.equal(CreateOrder.safeParse({
    productId: id,
    quantity: 2,
    isAdmin: true,
  }).success, false);
});

test("rejects mistyped/out-of-range values", () => {
  assert.equal(CreateOrder.safeParse({
    productId: id, quantity: "2",
  }).success, false);
  assert.equal(CreateOrder.safeParse({
    productId: id, quantity: -5,
  }).success, false);
});
```

This tests **schema**, not yet verifying product/owner permissions, server pricing, or DB transactions. To verify those, test controllers/services with matching principals and repositories.

### 18.2. API integration test: direct calls and zero side effects

Illustrative test structure using an HTTP test client like Supertest (app-dependent pseudocode):

```ts
// Pseudocode: app and testDb/testAuth initialized in test harness.
const response = await request(app)
  .post("/api/orders")
  .set("Authorization", "Bearer " + testUserToken)
  .send({
    productId: validProductId,
    quantity: 3,
    unitPrice: 0,
    ownerId: anotherUserId,
  });

assert.equal(response.status, 400);
assert.equal(await testDb.orders.count(), 0);
```

The key point is sending a **payload the form would never generate**, requiring the backend to reject extra fields and verifying **zero orders were written**. If the API's contract chooses to "strip extra fields" rather than reject, tests must assert `unitPrice` and `ownerId` are **never saved with client-supplied values**; strict/reject vs strip depends on contract, yet off-policy prices/owners must never be saved accidentally.

For authorization, create two test accounts: user A owns document A, user B owns document B; call update/delete on B using A's credentials, then assert the database remained untouched. An API returning `403` after already mutating the DB is still a failing test.

### 18.3. DOM test with HTML-like data

JavaScript running inside a browser test:

```js
const target = document.createElement("div");
const untrusted = "<strong>Hello</strong>";

target.textContent = untrusted;

if (target.textContent !== untrusted) {
  throw new Error("TEXT_CHANGED");
}
if (target.querySelector("strong") !== null) {
  throw new Error("UNTRUSTED_INPUT_BECAME_MARKUP");
}
```

Similar tests can run on React/Vue/Svelte components using DOM assertions, ensuring user content displays as text. For rich HTML, test sanitizers per policy and **DOM after browser parsing**, rather than comparing sanitized strings alone.

### 18.4. Spying on data flows

When server handlers invoke repositories, query builders, command runners, or template renderers, use spies/fakes to verify:

- Unauthorized requests **never invoke** write operations.
- Client text is passed solely as SQL **parameters/values**, never interpolated into query structure.
- Uploaded filenames never control executables, flags, or working directories.
- User comments never enter **template source** or unsanitized raw HTML sinks.
- Wrong-origin/wrong-schema messages trigger no DOM updates or network requests.
- When dependencies fail, authorization evaluates to ERROR/deny per policy, **never defaulting to ALLOW**.

Tests should never execute destructive commands or read real secrets to "prove" injection. For parsers and sandboxes needing deep verification, use isolated test fixtures and harmless payloads; prioritize **data flow + side effects** evidence over specific exploit strings.

## 19. Common misconceptions

| Misconception | Accurate explanation |
| --- | --- |
| "Form has `required` and `pattern` so requests are trusted." | Those attributes only drive browser UX |
| "Delete button is disabled so users cannot delete." | Server must check permissions at the API; UI is not authorization |
| "Role saved in `localStorage` by app is trusted." | Client state can be modified; server verifies principal/policy |
| "TypeScript declared types so JSON is always valid." | Compile-time TypeScript does not validate runtime input |
| "CORS blocks invalid API callers." | CORS does not replace auth/authz and cannot block non-browser HTTP clients |
| "Backend checked the string so SQL/XSS injection is impossible." | String type does not separate data from interpreter syntax |
| "Using parameterized SQL means comments are safe in `innerHTML`." | SQL safety does not protect browser DOM sinks |
| "Data from internal APIs is always trusted HTML." | APIs can return data created by other users/partners |
| "MIME/extension matched on frontend so file is safe." | Server must verify bytes/format/quotas and processing steps |
| "Valid UUID means user is authorized to access." | Object-level authorization is required |
| "Server validation is enough for DOM XSS." | Browsers still need safe DOM APIs and output handling |
| "Blocking a few special characters solves injection." | Defenses must fit each parser/context, not rely on blacklists |
| "Sanitize HTML once and reuse everywhere." | HTML fragments are not automatically safe for JS/CSS/URL contexts |
| "WAF/rate limits fix validation bugs." | Those are supporting layers, not replacing server contracts and safe sinks |
| "Request went through a queue so workers need no checks." | Content can still be untrusted and enter new contexts |

### Pitfall: "Just share the same schema across frontend and backend"

Sharing schemas is great for reducing UX drift and maintenance overhead. Yet even when frontend and backend share Zod/JSON Schema:

- The backend must still **actually execute validation** before using data.
- Authentication and authorization cannot be replaced by schemas.
- Prices, roles, owners, and business states must still come from authoritative sources.
- SQL/HTML/shell/template sinks must still apply context-safe APIs.
- Other ingress paths like webhooks/queues/files still require input contracts.

A schema is an important tool, not a **certificate that the entire request is authorized and injection-proof**.

## 20. Self-assessment scenarios

### Scenario A — Is hiding the delete button enough?

Frontend shows the delete button only when `user.role === "admin"`. Backend handles `DELETE /api/items/:id` without checking role or ownership.

**Analysis:** Users can call the API directly without the button. Server authentication and authorization on action/resource, verified at write time, are required. Frontend role guards are purely UX.

### Scenario B — Frontend regex stripped quotes

A search form disallows entering quotes, while the backend still concatenates product names into SQL source and queries.

**Analysis:** Other clients can send quotes or strings altering the query. Even if the server kept the regex, SQL string concatenation remains an anti-pattern. Use **parameterized queries** and validate size/contract separately.

### Scenario C — API validates body yet saves all fields

Server checks `username` is 3–24 characters, then passes intact `req.body` to the repository. The request includes `role="admin"`.

**Analysis:** Validation checked one field without restricting **writable fields**. Use strict schemas or explicit field mappings, and allow only authoritative services to modify roles.

### Scenario D — Page receives API data and uses `innerHTML`

Backend returns JSON `{"message":"<strong>Hello</strong>"}`; frontend inserts `message` into `innerHTML` to display a heading.

**Analysis:** API data can be controlled by others. If only a heading, use `textContent` or framework interpolation. There is no need to strip angle brackets or ban all HTML characters at the API to fix this display issue.

### Scenario E — Validation placed in a React Hook

React restricts uploads to images under 2 MB, yet the multipart endpoint enforces no size or type limits and feeds files to an image converter.

**Analysis:** Another client can upload arbitrary bytes. Enforce server quotas/streaming limits, inspect actual formats, store safely, and isolate converters. HTML `accept` and frontend size checks are only UX layers.

### Scenario F — Token decoded in browser

Frontend decodes a JWT, stores `isAdmin` in state, and sends `{"approved":true}` to the server to perform a privileged operation.

**Analysis:** Backend must never trust state/fields asserted by the browser. It must verify the token and check real permissions on the action/resource, never relying on client-decoded claims.

### Scenario G — Message from a trusted iframe

A valid-origin iframe sends `{"type":"notice","text":"<b>Hello</b>"}`. The parent page verified origin, yet passes `text` to `innerHTML`.

**Analysis:** Origin verification does not turn payloads into trusted HTML; widgets can forward user data. Parent should validate schema and use `textContent` since the contract is text. If intentionally allowing rich HTML, apply a dedicated sanitizer and policy.

### Scenario H — Worker reads "already validated" data

API validates filename as a string of max 100 chars and saves to DB. A worker reads that name and concatenates it into a shell command processing files.

**Analysis:** Server schema validation does not protect shell parsers. Workers should use authorized file IDs/paths, fixed executables/argv, and option/path controls. This is a case of **data changing context** after storage.

## 21. Implementation and review checklist

1. Does every HTTP endpoint, WebSocket, webhook, message queue, file import, and worker have an appropriate **server-side input contract**?
2. Is frontend validation treated strictly as **UX**, never as proof of privilege or grounds to bypass backend checks?
3. Does the backend parse JSON/multipart/query/path against schema, types, formats, lengths/bytes, and quotas prior to use?
4. Are unexpected or server-managed fields (`role`, `ownerId`, `price`, `status`) intentionally rejected/ignored instead of mass-assigned?
5. Does the principal come from a server-verified session/token rather than forms/`localStorage`/body?
6. Are **action + resource + tenant + state** checked, and check-then-write races addressed?
7. Are dynamic SQL/NoSQL operators/identifiers, shell options, template sources, and LDAP/XPath expressions controlled per specific parser?
8. Does plain text use escaping/framework interpolation/`textContent` instead of raw HTML sinks?
9. Does rich HTML use a sanitizer, tag/attribute/URL allowlist, browser tests, and avoid appending raw input post-sanitization?
10. Do URLs in `href`, navigation, `fetch`, or redirects have schema/host/scheme policies and egress controls for backend fetches?
11. Do `postMessage` listeners check `origin`, `source`, type/schema, and insert text safely into the DOM?
12. Are CORS, CSRF, CSP, and Trusted Types treated as **purpose-built supporting layers**, not replacing authentication/authorization/sanitizers?
13. Do file uploads check byte sizes, actual formats, filenames/paths, permissions, and handle converters/archives safely?
14. Are Unicode/URL decoding/normalization consistent between validation and usage, avoiding double decoding?
15. Do API errors, dependency timeouts, or sanitizer failures **fail closed**, never falling back to broader permissions or raw rendering?
16. Are rate limits/resource quotas and request/output bounds enforced at the server/gateway?
17. Do integration tests **call APIs bypassing the UI** with extra fields, wrong types, missing authz, cross-tenant IDs, large files, and HTML-like text?
18. Do browser tests inspect the **post-render DOM**, not merely response bodies or HTML source?
19. Do negative tests assert **zero DB writes, job publishes, emails, shell calls, or unauthorized mutations** when requests are rejected?
20. Is data read back from DB, queues, external APIs, or AI treated as untrusted at every interpreter/sink?
21. Do logs and public errors avoid raw secrets, stack traces, query internals, tokens, and personal data?

## 22. Summary

**Client-side validation is not enough because the browser is not a backend security boundary.** HTML constraints, React/Vue/Angular validation, TypeScript types, or hidden buttons affect only UX and normal UI flows. Any HTTP client can still send arbitrary payloads straight to the API.

A solid design requires:

- **Client:** validation to assist users; render text via safe DOM APIs, avoiding uncontrolled JavaScript/HTML injection sinks.
- **Server:** schema validation and resource limits; authenticated principals; per-action and per-object authorization; never trusting client-asserted fields.
- **Interpreters:** SQL parameterization, command argv, query/filter builders, trusted template sources, and context-appropriate output encoding at point of use.
- **Downstream:** queues, databases, workers, external services, emails, and PDFs continue enforcing trust boundaries whenever data changes context.
- **Tests:** direct UI-bypassing requests, negative permission and data tests, inspecting side effects and post-render DOM.

**Remember:** *Frontend validation helps users submit valid data; the backend and each sink decide which data is permitted and how it may be interpreted.* By combining server-side validation, authorization, and context-aware injection defenses, the system no longer depends on whether a particular browser ran JavaScript validation.
