# Client-Side-Only Validation: The Anti-Pattern of Leaving the Server Trust Boundary Unprotected

A user interface can set the **required** attribute, enforce length limits with JavaScript, validate emails with regex, hide buttons when a user lacks permissions, and display errors before submitting a form. These measures are useful for user experience, but **they do not constitute a server-side resource protection mechanism**. When a system only validates in the browser or mobile app, the server can still receive unvalidated data via HTTP, WebSocket, an API client, an integration, a queue, or an outdated client version. If the server passes that data into SQL, NoSQL, OS commands, templates, HTML, XPath, LDAP, or an AI tool, the consequences can include injection, authorization bypass, data corruption, and loss of integrity.

The **“Client-side-only validation” anti-pattern** occurs when a development team treats a condition running on the user's side as the **final security control**—for example, “the form prevents entering strange characters so the database will always receive safe names,” “the admin button is already hidden so the endpoint does not need permission checks,” or “React already validated the file so the backend can just write it.”

This lesson belongs to the **Anti-patterns** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module examines injection when untrusted data is interpreted as commands, queries, or executable syntax, covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection surfaces, along with parameterization, output encoding, testing, and context-aware defense techniques. The focus here is **why client-side validation is not a trust boundary**, how to design server-side validation, and how to verify that protection does not depend on the UI.

> **Core Principle:** All data arriving at the server must be treated as untrusted **regardless of whether the client displayed errors, ran a validator, signed a “validated” variable, or disabled the submit button**. Client validation serves UX; server validation enforces the data contract; authorization decides permissions; safe APIs prevent data from becoming syntax.

The examples use mock endpoints, users, and synthetic data in an authorized test environment. They illustrate differences in trust boundaries and do not require attempting unauthorized access or sending requests to someone else's system.

## 1. Learning Objectives

After this lesson, you can:

- Explain the **trust boundary** between browser/mobile/desktop clients and the server and downstream services.
- Distinguish **client-side validation**, **server-side validation**, **normalization**, **authorization**, **business invariants**, and **safe sink handling**.
- Recognize anti-pattern signals: APIs accepting values because the form “already checked”; backends using superficial checks; clients sending fields like `isAdmin`, `validated`, or `tenantId` and the server trusting them.
- Understand why HTML constraints, UI component validation, JavaScript/TypeScript types, browser event handlers, and disabled buttons are not security controls.
- Design request schemas, server-side type/range/length/enum/structure checks, and contract-driven canonicalization.
- Apply prepared statements/parameter binding, NoSQL query builders, process argument arrays, and contextual output encoding **independently** of input validation.
- Distinguish **format validity** checks from checks verifying **whether the caller is authorized to perform the action**.
- Identify where validation must be repeated across API gateways, services, queue consumers, workers, and databases.
- Handle JSON, multipart/file uploads, headers, URL paths, cookies, WebSocket messages, GraphQL mutations, and partner data using the same principles.
- Write safe examples in JavaScript/TypeScript and Python, and spot anti-patterns during code reviews.
- Design tests that hit the server directly without relying on a browser, with assertions verifying **no unauthorized side effects**.
- Avoid validation bypasses caused by parser mismatches, Unicode normalization, implicit type conversion, duplicate keys, partial updates, and race conditions.
- Build deployment checklists, test matrices, legacy remediation plans, and monitoring metrics.
- Articulate trade-offs among UX, backward compatibility, performance, and security without shifting protection responsibilities to the client.

## 2. What Client Validation Is, and Its Real Value

### 2.1. Its Proper Role: Early Feedback for Users

Client-side validation typically performs:

- Flagging a missing required field.
- Reminding the user that a password does not yet meet display policies.
- Limiting length so users have less re-typing to do.
- Suggesting formats for dates, emails, phone numbers, or postal codes.
- Highlighting quantities outside the allowed range.
- Blocking oversized files before upload to save bandwidth.
- Helping users fill in information via keyboard/assistive technology.
- Reducing common invalid requests and improving convenience.

These features are **useful and should be kept**. The anti-pattern is not “using JavaScript to validate”; the anti-pattern is **the server stopping self-protection because it assumes the client already did the work**.

### 2.2. A Reasonable Form

~~~html
<form id="profile-form">
  <label for="display-name">Display Name</label>
  <input
    id="display-name"
    name="displayName"
    type="text"
    required
    maxlength="80"
  />
  <button type="submit">Save</button>
</form>
~~~

The **required** and **maxlength** attributes help the browser prevent many common input errors. However, the **HTTP endpoint** receiving the request exists independently of the UI. A non-browser client, an integration, or buggy frontend code can send a request that violates the constraints without ever going through the form.

### 2.3. Incorrect Assumptions

| Assumption | Problem | What Must Be Done on the Server |
| --- | --- | --- |
| “maxlength=80 so the API only receives up to 80 characters” | Clients can send larger request bodies | Check request size, length, and resource budgets |
| “Input type=number so it can only be a number” | JSON/HTTP can pass strings/objects/null | Runtime type/range checks |
| “The dropdown only has 3 states” | Callers can send enums outside the list | Server-side enum allowlist |
| “The button is disabled so the action cannot happen” | The endpoint can still be called directly | Authentication, authorization, and state checks |
| “Readonly fields cannot be changed” | HTTP payloads can be constructed differently | Server determines owner/price/role |
| “TypeScript interfaces already guarantee types” | Types do not exist on runtime requests | Runtime parse/schema validation |
| “The frontend sanitizes HTML” | Other clients may skip sanitization | Output encoding/sanitization appropriate to the sink |
| “The validator lives in the SDK” | Callers can invoke the API without the SDK | Mandatory API boundary validation |
| “The frontend already filtered file extensions” | Uploaded bytes need not match the filename | Server sniff/parse/quota/sandbox |

### 2.4. Clients Can Change Without Assuming a Sophisticated Attacker

Even in an environment without an attacker:
- An older mobile app version uses an outdated schema.
- A partner integration sends extra fields outside the specification.
- Frontend code crashes before running the validator.
- A browser extension, accessibility tool, or automation alters form behavior.
- A network retry resends a cached payload.
- A worker replays a message from a queue.
- A user imports a CSV that creates data without going through the form.
- Another internal backend service calls via an SDK that lacks the same validator.

**Server-side validation also protects data against integration bugs**, not just deliberate attacks.

## 3. Trust Boundaries: Who Controls the Bytes and Who Makes Decisions

### 3.1. Anti-Pattern Diagram

~~~mermaid
flowchart LR
  U["User / external actor"] --> C["Client UI"]
  C --> V["Client-side checks"]
  V --> API["Backend endpoint"]
  X["Direct API / stale SDK / queue producer"] --> API
  API --> DB["SQL / NoSQL / tool sink"]
  style V fill:#fee2e2,stroke:#b91c1c
~~~

The diagram shows **a path into the API that bypasses the client validator**. The backend can receive requests from multiple sources, regardless of how polished and restrictive the primary UI is.

### 3.2. Proper Control Diagram

~~~mermaid
flowchart LR
  A["Browser / Mobile / Partner / Direct API"] --> B["Edge limits + authn"]
  B --> C["Parse transport"]
  C --> D["Runtime schema validation"]
  D --> E["Normalize per contract"]
  E --> F["Authenticate + authorize"]
  F --> G["Business invariant checks"]
  G --> H["Trusted query / tool construction"]
  H --> I["Least-privilege execution"]
  I --> J["Encode output for consumer"]
  L["Client UX validation"] -.-> A
  K["Audit + resource budgets"] -.-> C
  K -.-> I
~~~

This is a **responsibility diagram**, not necessarily a rigid middleware order for every system. For instance, request bodies may be byte-capped before authentication, and authentication may run before parsing large JSON; resource authorization often requires an identifier that has been parsed and shape-checked. What matters is that **every critical action passes all mandatory checks before any side effect occurs**.

### 3.3. Data Does Not Automatically Become Trusted After Parsing

~~~text
Raw HTTP body
  -> JSON.parse
  -> JavaScript object
  -> validation
  -> DTO mapping
  -> authorization
  -> parameterized query
~~~

After **JSON.parse**, the object is still untrusted input. After validation, it can be considered **valid according to a schema**, but it is not yet authorized to access another tenant or become trusted SQL source.

### 3.4. Values from Databases, Queues, and Tool Results Also Require Source Consideration

A request that passed server validation might be stored and later read by a queue worker. If validation rules change, older stored data may violate current invariants. Moreover, a database may store user-generated data from migrations, partners, or legacy paths.

Therefore, at **every trust boundary or interpreter sink**, the service must verify the required assumptions before using the data; never rely on “it was validated somewhere earlier.”

### 3.5. No Client Is the Server's Security Boundary

This holds true for:
- Web browsers and SPAs.
- Native mobile apps, even signed builds.
- Electron/desktop clients.
- GraphQL explorers or SDKs.
- API key clients.
- Partner integrations.
- Internal admin panels.
- CLI/script automation.
- LLM agents with tools calling APIs.

Even with compiled apps, a user's device can be modified, requests can pass through legitimate debugging proxies, or the API can be called by a different client. **TLS protects the transport channel; it does not prove that business input was properly validated.**

## 4. Distinguishing Five Non-Interchangeable Control Layers

### 4.1. Client-Side UX Validation

Asks: “Did the user fill out the expected form and receive timely feedback?”

Example: the “quantity” field shows a warning if left blank. This is UX, **not the sole basis for recording an order**.

### 4.2. Server-Side Schema Validation

Asks: “Does the received input match the type, structure, bounds, enum, and format defined by the API contract?”

Example: `quantity` is a true integer in the range 1–100; objects, null, or strings are rejected unless the contract explicitly permits coercion. Passing schema validation does not prove a user is allowed to purchase 100 items.

### 4.3. Business Invariant Validation

Asks: “Is a syntactically valid value consistent with current business rules and state?”

Example: the ordered quantity does not exceed available inventory; an order cannot transition from `cancelled` to `shipped` when disallowed by the workflow. These rules must be checked inside appropriate transactions/conditional updates to prevent race conditions.

### 4.4. Authorization

Asks: “Does this authenticated actor have permission to perform this action on the specific resource/tenant?”

Example: `productId` is valid, but the product belongs to another tenant. The server must check ownership/permissions; a client-sent hidden input **tenantId** must never determine permissions on its own.

### 4.5. Safe Interpreter/Sink Handling

Asks: “Could data be interpreted as a SQL/NoSQL operator, shell command, HTML/JS, template source, or tool instruction?”

Example: a length-validated `username` must still be **bound** into a SQL parameter; a `displayName` value must still be **output-encoded** when rendered in an HTML context. No single validator replaces parameterization, authorization, and output encoding.

### 4.6. Control Layer Selection Table

| Goal | Appropriate Layer | Anti-Pattern |
| --- | --- | --- |
| Non-empty form field | Client UX + server required check | Only using HTML `required` |
| Numeric range | Server typed schema + business policy | Only using input `min`/`max` |
| User-owned record | Server authorization | Only hiding the Edit button |
| SQL values | Parameterized query | Regex blocking quotes |
| Dynamic SQL identifier | Server-side allowlist/query builder | Sending raw column name from client |
| NoSQL filters | Typed server-built query | Passing `req.body.filter` directly |
| OS process | Fixed executable + args array + path policy | Client filtering shell characters |
| Rich HTML | Appropriate sanitizer + safe output sinks | Frontend sanitizes once and server trusts |
| LLM tool action | Server-side tool schema/capability gate | Client-selected UI “model permissions” |
| Data race | Transaction, constraints, optimistic concurrency | Client checks stock once |

## 5. Why Users Can Bypass Client-Only Validation

### 5.1. HTTP APIs Exist Independently of Forms

A frontend might check:

~~~javascript
function validateQuantity(value) {
  return Number.isInteger(value) && value >= 1 && value <= 100;
}
~~~

But if the backend receives data like this:

~~~javascript
// UNSAFE IF RELYING ONLY ON THE FRONTEND VALIDATOR
app.post("/orders", async (req, res) => {
  const quantity = req.body.quantity;
  await orderService.create({ quantity });
  res.sendStatus(201);
});
~~~

then the endpoint never proves `quantity` is valid. The official client may call the validator, while the backend API does not.

### 5.2. A Test Request Without UI

In **a test environment you own**, you can verify with a harmless HTTP request:

~~~http
POST /orders HTTP/1.1
Content-Type: application/json

{"quantity":"not-an-integer"}
~~~

**Expected result:** The server returns an input error (e.g., 400/422 per contract), writes no record, dispatches no job, and executes no unintended queries/commands.

**Incorrect result:** The backend attempts blind conversion, writes corrupt data, leaks a stack trace to the client, or passes the unvalidated value to a downstream sink.

### 5.3. Hidden/Disabled/Readonly Do Not Restrict the API

~~~html
<input type="hidden" name="tenantId" value="tenant-A">
<input type="text" name="price" value="100" readonly>
<button disabled>Delete account</button>
~~~

These attributes are **UI behaviors**, not server enforcement. **tenantId** must come from the authenticated context or be independently authorized, pricing must be computed from server-stored prices, and account deletion permissions must be enforced by the backend.

### 5.4. Signed Mobile Apps and SDKs Do Not Make Data Trusted

A native app with integrity checks can still have bugs, run an outdated version, or be substituted by another client. Request signing/application attestation can add a layer of client verification depending on the threat model, but **it does not replace schema/business validation or per-resource authorization**.

### 5.5. CORS Does Not Replace Authentication or Validation

CORS is a browser mechanism restricting how JavaScript on another origin reads/sends certain requests; it **does not prevent arbitrary HTTP clients from sending requests** and grants no business authority. An endpoint with strict CORS must still authenticate, authorize, validate, and use safe sink APIs.

### 5.6. CSRF Protection Does Not Replace Schema Validation

CSRF controls such as anti-CSRF tokens or SameSite cookies protect a different layer: preventing another website from inducing a browser to send credentialed actions. They **do not verify payload validity or resource permissions**; they must work together rather than being conflated.

## 6. Designing Server-Side Validation Around the API Contract

### 6.1. Start from the Request Schema

Consider an order creation request:

~~~json
{
  "productId": "prod-42",
  "quantity": 2,
  "note": "Deliver during business hours"
}
~~~

The server must define:

| Field | Type | Illustrative Bounds | Data Source |
| --- | --- | --- | --- |
| `productId` | String | Identifier up to 64 characters | Client proposes, server authorizes |
| `quantity` | Integer | 1–100 | Client inputs, server validates/checks inventory |
| `note` | Unicode text | Up to 500 characters | Client inputs, server encodes at output sink |
| `tenantId` | Not in request | From authenticated actor | **Server** |
| `price` | Not in request | Current pricing/catalog | **Server** |
| `status` | Not in request | Created/pending workflow | **Server** |
| `approved` | Not in request | Per authorization/business policy | **Server** |

Bounds are illustrative; real domains must choose appropriate types, formats, and ranges.

### 6.2. Structural Allowlists Instead of Character Blacklists

A proper schema specifies required/optional fields, unknown-field policy, primitive types, nested objects, enums, ranges, string lengths, array sizes, max depth, relationships, and API version.

Do not use a “dangerous characters” regex as the final defense. Quotes, slashes, or Unicode can be valid input; **SQL parameterization**, **safe DOM APIs**, and **authorization** remain mandatory at their respective sinks.

### 6.3. Fail Closed While Returning Actionable Errors for Users

The server should:
- Reject before side effects.
- Return status 400/422 or the contract-appropriate code.
- Include useful error codes and field paths.
- Never expose stack traces, SQL, or credentials.
- Never log bodies containing secrets/PII.
- Enforce size/rate/time limits.
- Avoid silent implicit coercion unless permitted by contract.

The frontend can map server errors back to form fields. Never use a client-sent `validated=true` flag to prove an API request is safe.

### 6.4. Strict Types and Numeric Coercion

JSON distinguishes **number**, **string**, **boolean**, **null**, **array**, and **object**. If the API expects an integer, the string `"2"` must be rejected or intentionally converted according to the schema.

~~~javascript
// AVOID using truthiness:
if (req.body.quantity) {
  await createOrder(req.body.quantity);
}
~~~

Test **true**, **"0"**, **[]**, **{}**, **1.5**, **null**, negative numbers, huge numbers, and overflow/precision issues. Do not treat truthiness as type validation.

### 6.5. Unicode Length Has Multiple Meanings

JavaScript `string.length` counts UTF-16 code units; Python `len(str)` typically counts Unicode code points, while grapheme clusters correspond to user-perceived characters. A single emoji or combining marks can yield different lengths across these metrics.

If an API specifies “maximum 80 characters,” define whether that means byte length, code point length, or grapheme count. The client can align for UX, but **the server is the authoritative source**; body byte caps should be enforced prior to parsing.

### 6.6. Policy-Controlled Fields Are Not User-Editable

Fields such as **ownerId**, **tenantId**, **price**, **role**, **isAdmin**, **approved**, or **workflowState** do not become trustworthy simply by having a valid type. They must originate from server-owned context or an endpoint with dedicated per-action authorization.

### 6.7. API Versions and Older Clients

The backend needs formal versioned schemas and deprecation policies. An older mobile app or partner API might send v1 payloads after the main frontend moves to v2; do not use an unrestricted fallback route for out-of-spec requests to avoid integration failures.

## 7. Node.js/Express: Moving Client-Only Checks to Server Policy

### 7.1. Wrong: Backend Accepts Raw Body

~~~javascript
// Anti-pattern: backend lacks runtime schema and authz.
app.post("/orders", async (req, res) => {
  const item = await database.order.create({
    data: req.body
  });
  res.json(item);
});
~~~

The frontend might validate `quantity` and hide `ownerId`/`price`, yet another caller can still submit those fields. This creates a **mass assignment** risk: the client chooses entity fields that the server ought to control.

### 7.2. Right: Schema, Authorization, and Explicit Mapping

Express + Zod example. The helpers **requireAuth**, **authorizeProduct**, and **ordersRepo** are assumed abstractions; production code must implement them.

~~~javascript
import express from "express";
import { z } from "zod";

const app = express();
app.use(express.json({ limit: "32kb", strict: true }));

const CreateOrderSchema = z.object({
  productId: z.string().min(1).max(64),
  quantity: z.number().int().min(1).max(100),
  note: z.string().max(500).optional()
}).strict();

app.post("/orders", requireAuth, async (req, res, next) => {
  const result = CreateOrderSchema.safeParse(req.body);
  if (!result.success) {
    return res.status(422).json({
      code: "INVALID_ORDER",
      fields: result.error.issues.map(issue => issue.path)
    });
  }

  try {
    const actor = res.locals.authenticatedActor;

    const product = await authorizeProduct(
      actor,
      result.data.productId
    );
    if (!product) {
      return res.status(404).json({ code: "NOT_FOUND" });
    }

    const order = await ordersRepo.createChecked({
      actorId: actor.id,
      tenantId: actor.tenantId,
      productId: product.id,
      quantity: result.data.quantity,
      note: result.data.note ?? ""
    });

    return res.status(201).json({
      id: order.id,
      status: order.status
    });
  } catch (err) {
    return next(err);
  }
});
~~~

**Conditions for safety:**
- Auth middleware verifies identity; do not read `actor` from the raw body.
- Authorization checks resource/tenant scope, not merely whether `productId` exists.
- Repository uses transactions, business invariants, and prepared DB APIs.
- No path allows the client to set `price`/`role`/`owner`/`status`.
- A global error handler prevents exposing stack traces/secrets.
- Body size and Content-Type parsers are properly configured.
- Strict schema rejects unknown fields; if a project chooses to strip them, it still must never pass through the raw body.

### 7.3. The `validated=true` Field Anti-Pattern

~~~javascript
// AVOID:
if (req.body.validated === true) {
  await ordersRepo.create(req.body);
}
~~~

The caller supplies that flag itself; it proves nothing about validation. A client-generated signature is likewise untrustworthy if the signing key resides on the client.

### 7.4. Use the Parsed Data After Parsing

~~~javascript
// Wrong:
const parsed = CreateOrderSchema.safeParse(req.body);
if (!parsed.success) throw new Error("Invalid order");
await ordersRepo.create(req.body); // Still using raw payload.
~~~

Right: map from **parsed.data** and server-owned fields to the domain service. A boolean-only validator does not strip unknown fields; an explicit policy is required.

### 7.5. Logging When Rejecting Payloads

~~~javascript
// AVOID:
logger.warn({ body: req.body }, "Validation failed");

// Better:
logger.warn({
  eventType: "request.validation.denied",
  route: "POST /orders",
  errorCode: "INVALID_ORDER",
  issuePaths: parsed.error.issues.map(i => i.path.join(".")),
  requestId: res.locals.requestId
}, "Invalid request");
~~~

The second logging snippet illustrates the **failed parse branch**; in a production route it must be placed inside the failure branch where `parsed.error` exists. Bound dynamic issue paths/metric cardinality and avoid logging raw values containing PII.

## 8. Python/FastAPI: Pydantic on the Server with Business Policy in Services

### 8.1. Use a Strict Runtime Schema

~~~python
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt

app = FastAPI()

class CreateOrderBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_id: str = Field(min_length=1, max_length=64)
    quantity: StrictInt = Field(ge=1, le=100)
    note: str | None = Field(default=None, max_length=500)


async def authenticated_actor():
    # Production must verify real request identity.
    raise NotImplementedError


@app.post("/orders", status_code=201)
async def create_order(
    body: CreateOrderBody,
    actor=Depends(authenticated_actor)
):
    product = await authorize_product(actor, body.product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Not found")

    order = await order_repo.create_checked(
        actor_id=actor.id,
        tenant_id=actor.tenant_id,
        product_id=product.id,
        quantity=body.quantity,
        note=body.note or ""
    )
    return {"id": order.id, "status": order.status}
~~~

This is an **architecture sketch**: authentication, `authorize_product`, and the repository must be implemented. Pydantic enforces shape/type/range when configured and executed properly, **but it does not verify permissions or transaction invariants on its own**. FastAPI commonly returns 422 for validation errors, though public error handling should match the service's contract/version.

### 8.2. Python `bool` and `int`

In Python, **bool** is a subclass of **int**. Checking **isinstance(True, int)** returns `True`; a strict schema (such as `StrictInt` in Pydantic v2 under its corresponding semantics) prevents accepting a boolean in place of `quantity`.

Values from JSON bodies, query strings, and form inputs have different types. Do not reuse a validator assuming a value is already an integer if the framework actually supplies a string.

### 8.3. Validation Does Not Replace Parameterized Queries

Even a valid `body.product_id` must never be concatenated into SQL source:

~~~python
# AVOID:
sql = (
    "SELECT * FROM products WHERE product_id = '"
    + body.product_id + "'"
)
~~~

Use parameterized queries or ORM expression APIs. SQL protection relies on ensuring data **never becomes SQL syntax**, not on blocking a few characters.

### 8.4. Validation Does Not Prevent Race Conditions

The server might check `stock=1`, and then two concurrent requests each purchase 1 unit. Both payloads are schema-valid, yet if the application performs a read-then-write without a transaction or conditional update, stock can go negative or oversell.

Mitigation: appropriate transactions/isolation, conditional updates with a stock guard, constraints, optimistic concurrency, or locking. The client cannot replace server-side concurrency control.

## 9. Java/Spring: Bean Validation Is an Entry Check, Not Authority

### 9.1. DTOs and `@Valid`

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;

public record CreateOrderRequest(
    @NotBlank @Size(max = 64) String productId,
    @NotNull @Min(1) @Max(100) Integer quantity,
    @Size(max = 500) String note
) {}

@RestController
@RequestMapping("/orders")
public class OrderController {
    private final OrderService service;

    @PostMapping
    public ResponseEntity<OrderResponse> create(
        @Valid @RequestBody CreateOrderRequest request,
        Authentication authentication
    ) {
        OrderResponse created =
            service.createAuthorized(authentication, request);
        return ResponseEntity.status(201).body(created);
    }
}
~~~

This illustrates the interface portion: production requires proper constructor injection, imports/framework wiring, authentication/authorization, error handlers, and repositories. A Bean Validation provider must be configured; Jackson unknown-field policies need separate review.

### 9.2. Do Not Accept JPA Entities Directly as the API Contract

~~~java
// AVOID if OrderEntity also contains role/price/owner/status:
@PostMapping
public OrderEntity save(@RequestBody OrderEntity body) {
    return repository.save(body);
}
~~~

Instead, use request DTOs separate from entities, validation, authorization, and explicit mapping. Particularly in PATCH operations, distinguish **field absent**, **field null**, and **field set**, and forbid clients from writing administrative values outside policy.

### 9.3. Bean Validation Does Not Automatically Validate Nested Graphs

Nested DTOs/collections require appropriate validation declarations/annotations. An annotation on the top-level object does not guarantee that deeply nested structures, object depth, or custom business constraints have been checked.

### 9.4. Do Not Return Stack Traces in Validation Errors

You can return public error codes and field names, but never echo SQL/connection strings, the entire request, or exception stacks. Structured logs require RBAC, retention, and redaction, especially if they capture headers/tokens.

## 10. Canonicalization and Parser Disagreement: Validate the Same Semantics the Consumer Uses

### 10.1. Validation Before a Decode Step May No Longer Hold Afterward

An input can traverse multiple layers:

~~~text
Raw HTTP bytes
 -> reverse proxy
 -> URL parser / percent decoder
 -> framework route binding
 -> application normalization
 -> resource resolver / filesystem
 -> authorization
 -> final consumer
~~~

If a validator inspects one representation while a downstream consumer uses another, the input can **change meaning** after the check. In particular, URL paths, Unicode identifiers, file paths, and HTML/JSON escapes have distinct parser semantics.

### 10.2. Do Not Decode Multiple Times to “Clean” Input

A percent-encoded value can turn into new characters after URL decoding; if the application keeps decoding because it assumes it “must decode everything,” the router/validator and consumer may disagree.

Rules:
- Designate **a single layer responsible for decoding** per protocol.
- Validate the semantic value at the boundary where the application uses it.
- Avoid double decoding outside the contract.
- Reject ambiguous representations when consistency cannot be guaranteed.
- Use canonical resource identity during authorization.
- Do not alter original data via arbitrary normalization.

### 10.3. JSON Duplicate Keys

A JSON body can contain the same field name multiple times. Parsers/libraries may pick the first occurrence, the last occurrence, or reject it. If the WAF, gateway, app, and audit use different semantics, they may evaluate permissions or values differently.

Policy requires:
- A clear JSON parser contract.
- Checking duplicate keys when required by the threat model.
- Preventing the gateway from checking one value while the backend uses another.
- Testing against the real parser directly, not just JSON objects constructed in unit tests.
- Bounding body bytes and object depth.

### 10.4. Unicode Identifiers

Case folding, Unicode normalization, and confusable characters can cause two strings to look identical or compare differently. For human names, addresses, and descriptions, avoid banning Unicode altogether. For tenant keys, permission names, and resource IDs, use **canonical server-issued identifiers** or domain-specific strict policies.

Client validation can provide early hints, but **the server and database** must agree on equality/uniqueness; unique constraints and authorization belong on the backend.

### 10.5. Path Normalization

When users upload files or request exports:
- Never use raw filenames to determine privileged write locations.
- Use server-generated file IDs/paths.
- Check file size, media type, and extension per policy and content parser.
- Canonicalize/contain under an allowed root.
- Account for traversal, symlinks, race conditions, and platform-specific separators.
- Limit archive unpacking/entries and processing resources.
- Never trust a JavaScript path validator that ran before upload.

### 10.6. URL Validation and SSRF

A client UI might show only valid `https` URLs; the server must still validate the final URL before fetching:
- Scheme/host/port allowlist.
- DNS resolution and connected IP against network policy.
- Redirect hops.
- Userinfo/encoded host/IDN semantics.
- Time, size, and egress restrictions.
- Forwarded authentication headers.

A syntactically valid URL can still target an internal service. This is **destination authorization and SSRF control**, not simple regex validation.

## 11. SQL/NoSQL: Input Validation Does Not Replace Data/Code Separation

### 11.1. Validated SQL Input Must Still Be Bound

Even a `status` field restricted to `active`/`paused` can be misused if the backend concatenates raw values into SQL source. Build a trusted query structure and bind values.

~~~python
# AVOID:
sql = "SELECT * FROM orders WHERE status = '" + status + "'"

# PREFER (Python sqlite3 example):
cursor = conn.execute(
    "SELECT order_id, status FROM orders "
    "WHERE tenant_id = ? AND status = ?",
    (authorized_tenant_id, validated_status)
)
~~~

In the safe example, the tenant ID must come from the authenticated authorization context; a status validator does not enforce tenant isolation on its own. Placeholder syntax depends on the DB driver.

### 11.2. SQL Identifiers and ORDER BY

Parameter binding generally applies to **values**, not column/table names or operators. If the client selects a sort order, map **enum → trusted column expression**:

~~~javascript
const ORDER_COLUMNS = Object.freeze({
  created: "created_at",
  status: "status"
});

function approvedSortColumn(sortKey) {
  if (
    typeof sortKey !== "string" ||
    !Object.hasOwn(ORDER_COLUMNS, sortKey)
  ) {
    throw new Error("Invalid sort field");
  }
  return ORDER_COLUMNS[sortKey];
}
~~~

Server-only mapping restricts structural choices; the query still requires a tenant filter, paging/quotas, and bound values.

### 11.3. NoSQL: JSON Objects Can Become Query Grammar

~~~javascript
// AVOID: raw filter from request.
const rows = await collection.find(req.body.filter).toArray();
~~~

NoSQL drivers can interpret object keys as query operators. A JSON parser only verifies format; it does not decide which fields or operators are permitted.

~~~javascript
const STATUSES = new Set(["active", "paused", "archived"]);

async function findOrders(collection, tenantId, status) {
  if (typeof status !== "string" || !STATUSES.has(status)) {
    throw new Error("Invalid status");
  }
  const filter = { tenantId, status };
  return collection.find(filter).limit(100).toArray();
}
~~~

In this example, `tenantId` must be trusted, `status` is a validated scalar, and the query shape is constructed by the server.

### 11.4. Advanced Filters Require a Bounded DSL/AST

If business requirements demand flexible filtering, never accept raw SQL/NoSQL fragments. Design a typed AST with field/operator allowlists, value types, max depth/nodes, a dedicated compiler, and a resource cost budget.

Example:

~~~json
{
  "field": "quantity",
  "operator": "gte",
  "value": 5
}
~~~

The server validates field/operator/value combinations at runtime and generates the proper query structure itself, rather than passing this object directly to the DB if the DB grammar differs.

### 11.5. LIKE Wildcards and Query Cost Are a Separate Layer

A bound SQL value containing **%** does not cause SQL injection, but wildcard characters can cause overly broad or unintended queries when using `LIKE`. If a feature needs literal substring search, escape wildcards according to the DB dialect while still binding the value, and bound result size/query time.

### 11.6. Database Authorization Is an Independent Invariant

A parameterized query can still wrongly read tenant B if the server takes `tenantId` from a hidden field or omits the filter. Separate **SQL injection prevention** and **authorization** into two distinct test oracles; both must pass.

## 12. OS Commands, LDAP, and XPath: Each Interpreter Has Its Own Grammar

### 12.1. Server OS Commands Should Not Run via Shell Strings

A client enforcing a “clean” filename does not help if the backend does:

~~~python
# AVOID: user_file is data placed into shell source.
command = "approved-converter --input " + user_file
# An API with shell=True processing this command invokes the shell parser.
~~~

The safe approach uses a fixed executable, an argument array, shell disabled, and program-specific option/path policies:

~~~python
import subprocess

def convert(
    approved_input_path: str,
    approved_output_path: str
):
    return subprocess.run(
        [
            "/usr/local/bin/approved-converter",
            "--input", approved_input_path,
            "--output", approved_output_path
        ],
        shell=False,
        check=True,
        timeout=10
    )
~~~

The example assumes paths have been resolved/authorized inside a sandbox and the target binary exists and is controlled. **Disabling the shell does not by itself eliminate argument/option injection or path traversal**.

### 12.2. LDAP Filters vs. Distinguished Names

LDAP filters and LDAP DNs are two distinct grammars. If an API accepts a username, the server chooses the filter structure, base DN, attributes, and scope; escape the username using a helper tailored to the LDAP search-filter value context.

Never accept raw filter strings or base DNs from the client simply because a UI dropdown disallows editing.

### 12.3. XPath Variables

Instead of:

~~~python
# AVOID:
expression = "//user[name='" + user_name + "']"
~~~

use variable binding when supported by the library:

~~~python
matches = xml_document.xpath(
    "//user[name=$name]",
    name=user_name
)
~~~

The XML document must be parsed safely with DTD/external entity policies and depth/byte limits. XPath bindings do not automatically solve XXE or authorization over result nodes.

### 12.4. Separate Encoding by Sink

Do not use a single `escapeDangerousCharacters` function for shell, SQL, HTML, XPath, LDAP, and URLs. The same character carries different meanings in each grammar; choose safe structured APIs or contextual encoding appropriate to the consumer.

## 13. XSS, HTML, Templates, and Output Encoding: Valid Input Still Needs an Output Policy

### 13.1. Frontend Validation Does Not Make a String Safe HTML

A user display name may legitimately contain angle brackets, less-than signs, or Unicode characters per business rules. A form validator may allow them, and storing the text in the DB is valid.

The problem arises when the application feeds the string into an **HTML parser** as source rather than data.

~~~javascript
// DISPLAYING PLAIN TEXT: prefer textContent.
function showUserComment(node, comment) {
  node.textContent = comment;
}
~~~

Avoid:

~~~javascript
function unsafeShowUserComment(node, comment) {
  node.innerHTML = comment;
}
~~~

A backend that validated max length does not prove the comment cannot create HTML elements. For legitimate rich HTML, use an allowlist-configured sanitizer, version it, enforce URL policies, and test the final DOM.

### 13.2. Limitations of Client-Side Sanitizers

If only the SPA runs a sanitizer:
- Mobile/partner clients may not run the sanitizer.
- Batch imports may store HTML directly.
- Code migrations may write legacy unprocessed data.
- Another service may render the data into email/PDF/CSV.
- The final browser/HTML parser may differ from assumptions.
- Sanitized HTML might be decoded/concatenated later.

Determine the **output context** where the data is consumed; encode/sanitize at the exact sink rather than relying on a `clean=true` flag from the client.

### 13.3. Different HTML Contexts

| Output Context | Handling |
| --- | --- |
| Plain HTML text | HTML text encoding or DOM text API |
| Quoted HTML attribute | Attribute-safe encoding + allowlist |
| URL in `href`/`src` | URL policy + attribute encoding |
| Inline JavaScript | Avoid raw interpolation; use script-safe serialization |
| CSS value | Typed CSSOM/allowlist, no raw CSS source |
| Rich HTML | Sanitizer policy for a legitimate subset |
| JSON response | JSON serializer and proper `Content-Type` |
| CSV spreadsheet | Cell policy so it is not interpreted as a formula |

**Validating data** and **encoding where data is consumed** are two distinct concerns.

### 13.4. Stored XSS via Import Paths

A user enters a comment through a validated form; later a partner API or CSV import inserts a value containing markup-like text into the DB. An admin dashboard renders it with `innerHTML` and suffers XSS.

The root cause is not just “the partner bypassed the form validator”: the dashboard needs a **safe sink**, every ingestion path needs proper schemas, and authorization must be enforced. Blocking a literal payload on the client is brittle.

### 13.5. Server-Rendered Templates and SSTI

A template engine can treat text as **source** if the app uses render-from-string. A client check stating “email subject is at most 100 characters” does not prevent a string from becoming a template expression.

~~~python
# AVOID for user comments:
html = template_env.from_string(user_comment).render(context)
~~~

Use a trusted template registry/approved template ID and bind user data into the context:

~~~python
template = template_env.get_template("receipt_v1.html")
html = template.render(customer_name=user_name)
~~~

This assumes the template loader is controlled; HTML-context autoescaping, restricted helpers, and per-tenant template authorization (if an editor exists) are still required.

### 13.6. Prompt Injection: Checking UI Text Does Not Prevent Tool Actions

A chat UI can cap prompt length and block a few words, yet an LLM agent also receives **retrieved documents, tool responses, and model-generated arguments**. Untrusted text can influence the model to propose tool calls; client-side validation is insufficient.

The server tool handler needs:
- Allowlisted tool names.
- Runtime schemas for tool arguments.
- Authenticated principal and resource/tenant authorization.
- User intent/approval for mutations or exports.
- File/URL/recipient restrictions.
- Least-privilege credentials and no generic secret-reader.
- Rate/CPU/output budgets, audit, and idempotency.

A prompt detector can provide risk signals, but it does not replace a policy gate. Do not place external decoded text into a privileged instruction role.

## 14. File Uploads, Multipart, Metadata, and Parser Boundaries

### 14.1. File Input `accept` Does Not Verify Bytes

~~~html
<input type="file" accept=".png,.jpg,.jpeg" />
~~~

The **accept** attribute helps the UI filter file types during selection, but the backend still needs to check:

- Request and file byte size limits.
- Number of parts and filename lengths.
- Authenticated actor and upload permission.
- Client-declared MIME type is **insufficient**; verify content matches the parser/use case.
- Image dimensions/decoder limits if processing images.
- Archive decompression ratio/entries/depth.
- Filename/path canonicalization and storage ownership.
- Virus/malware scanning per threat model, without replacing parser hardening.
- Metadata/EXIF, embedded scripts, or unsupported formats depending on the pipeline.
- Output file ACLs, signed URLs, and downstream consumers.

### 14.2. Do Not Trust Filenames from the Browser

Browsers can send filenames containing unusual characters. The server should generate an object key/ID; store the original filename as **display text** if needed, encode it when rendering, and never use it directly as a privileged filesystem path.

A client regex blocking `../` does not handle Windows separators, symlinks, encoded paths, or platform differences.

### 14.3. Multipart Has Multiple Data Entry Vectors

A file upload can contain:
- Repeated form field names.
- Multiple parts with the same field name.
- Header metadata.
- Nested structures.
- File binary + JSON metadata.
- Empty files or mismatched `Content-Type`.
- Oversized compressed payloads.

The server must define **parser behavior** for duplicate fields or missing parts; never assume from the browser form that only one file exists.

### 14.4. Async Scanning Does Not Mean Ready for Use

A file might be uploaded to temporary quarantine and validated asynchronously by a scanner/worker. Before its status becomes approved, downstream renderers/exporters must not treat it as trusted content.

If the scanner fails, times out, or encounters an unsupported file type, policy must be explicit: reject/quarantine/retry safely; never mark clean on error.

### 14.5. HTML/SVG/XML/PDF Are Different Parsers

A file with the right extension can still contain nested content, external resources, or active content depending on the consumer. Interpreter-specific controls are required: XML entity hardening, SVG/HTML sanitization, PDF renderer sandboxing/egress limits, archive containment, and quotas.

## 15. Authorization: Hidden Fields and Disabled Controls Are Easily Missed Signals

### 15.1. Hidden UI Does Not Mean Users Lack the Endpoint

An app might do:

~~~jsx
{user.isAdmin && <button>Delete account</button>}
~~~

Not rendering the button for non-admins is good UX; the backend **DELETE /accounts/:id** must still verify the principal, permissions, resource scope, and business state.

### 15.2. IDOR/BOLA and Client-Only Checks

A request containing a validly formatted resource ID can still access someone else's resource. This is an authorization bug (e.g., BOLA/IDOR) that requires no “dangerous character” input or SQL injection.

~~~text
Valid resource ID + unauthorized actor
 -> Must deny before returning/modifying data.
~~~

The server should resolve resources within the authorized scope (e.g., `tenantId` from session) and not rely on IDs/roles supplied by the client.

### 15.3. Business Pricing/Discounts

The frontend may display `price=100` and make it non-editable, yet the server must calculate totals from the authoritative catalog and active promotion rules. A request carrying `price=1` must not be trusted even if its JSON type is integer.

### 15.4. Mass Assignment

Mass assignment happens when an ORM/model binder assigns request fields directly onto an object containing sensitive attributes. Fix it with narrow request DTOs, explicit mapping, server-owned fields, and authorization—not merely by removing inputs from the form.

### 15.5. Client Can Display Permissions; Backend Must Still Enforce Them

Disabling buttons by role reduces UX mistakes. The server must have **deny tests** for actors lacking permissions, actors from other tenants, roles changed after page load, and stale sessions.

## 16. GraphQL, WebSockets, gRPC, and Background Queues

### 16.1. GraphQL SDL Types Do Not Replace Authorization

GraphQL schemas provide types, but custom scalars, resolvers, and business checks still require validation and authorization. A mutation with a valid enum can still update another tenant's record.

- Check resolver-level resource permissions.
- Limit query depth/complexity where appropriate.
- Never assume fragments/aliases “came through the form.”
- Enforce rate/operation budgets.
- Validate custom scalar semantics.
- Avoid mass assignment in mutation inputs.
- Handle introspection/persisted queries per threat model without treating disabled introspection as authorization.

### 16.2. WebSocket Messages Do Not Automatically Pass Through HTTP Form Validators

A browser form may validate properly while a subsequent WebSocket connection receives JSON events. The server must validate **every message type and payload**, authorize user/action/resource, enforce rate/size limits, and check session expiry/revocation on long-lived channels.

Do not authenticate only at handshake and allow all events for the lifetime of the connection if permissions can change.

### 16.3. gRPC/Protobuf and Type Validation

Protobuf schemas enforce message formatting, but they do not block business-disallowed enum values, unauthorized resources, or overly deep/large nested objects. Server handlers must validate semantics and authorization before calling DBs/tools.

### 16.4. Queue Consumers Are Also a Trust Boundary

An API validates a request and publishes a message; a queue consumer reading it later may encounter:
- Legacy messages with a different schema.
- Different producers.
- Replays, retries, and duplicate events.
- Poison messages.
- Data stored before rules changed.
- Missing tenant/actor context.
- Events from a partner or compromised producer.

Consumers must validate message shape, version, provenance/authorization assumptions, and business state. Never assume every message on a queue is trusted simply because the queue is internal infrastructure.

### 16.5. Cross-Service Validation Differs but Must Be Consistent

The gateway can block oversized payloads; the domain service verifies business rules; database constraints maintain invariants. These layers have distinct responsibilities. You do not necessarily duplicate every frontend validator across every microservice, but **each service must protect the assumptions it relies upon before any side effect**.

## 17. Validation at Gateway, Backend Service, and Database: Defense in Depth

### 17.1. No Single Universal Validator Exists

A system typically spans multiple tiers:

~~~mermaid
flowchart TD
  C["Client: UX checks"] --> G["Gateway: size/rate/auth routing"]
  G --> P["Parser: media type and shape"]
  P --> S["Application: schema + business/authz"]
  S --> Q["Safe query/tool builder"]
  Q --> D["DB/OS/Template sink"]
  D --> O["Output serializer/encoder"]
  E["Audit, quotas, constraints"] -.-> G
  E -.-> S
  E -.-> D
~~~

The gateway can block large payloads, rate abuse, or unsupported formats. The domain service understands permissions and business rules. The database enforces constraints and transactions. Output serializers protect browser/email/CSV consumers. **No single layer replaces all others**.

### 17.2. Value of Database Constraints

Constraints such as `NOT NULL`, foreign keys, `UNIQUE`, and `CHECK` preserve integrity if a code path bypasses service validation, but they do not replace:
- Per-user authorization.
- Parameterized queries.
- Input schemas.
- Error sanitization.
- Business state machines.

When a DB constraint rejects an operation, the application must return an appropriate error without exposing SQL/constraint internals. Do not rely on DB constraints as the sole validator when clear UX or early prevention of side effects is needed.

### 17.3. Schema Validation and Authorization Ordering

No single middleware order fits every system. An API might authenticate before parsing large bodies to curb abuse, yet still enforce a byte cap before heavy parsing. Resource-specific authorization may require parsing an ID, but mutations must never run before permissions are checked.

Principle: **no out-of-policy side effects before all mandatory conditions for the action are satisfied**.

### 17.4. Check-Then-Use and TOCTOU

A client or server validator may verify a resource at one moment, only for state to change before the write executes. Examples:
- Two requests concurrently claim the last slot.
- A coupon expires after the UI checked it.
- Resource ownership transfers to another actor.
- Session privileges are revoked between page load and submit.

The fix is typically checking business invariants during the operation inside a transaction, optimistic locking/versioning, conditional updates, or database constraints.

### 17.5. Protecting Against Dependency Failures

If a validation or policy service times out, high-privilege mutations must not be accepted automatically. Apply a fail-closed or safe-degradation policy according to business context, with clear timeouts/budgets/circuit breakers and telemetry. Public read operations may have separate fallbacks if they never bypass authorization; this must be explicitly designed rather than caused accidentally by a catch-all error handler.

### 17.6. Consistent API Errors

Example response:

~~~json
{
  "error": {
    "code": "INVALID_INPUT",
    "fields": [
      {"path": "quantity", "reason": "OUT_OF_RANGE"}
    ]
  }
}
~~~

Do not echo raw user values, SQL statements, or stack traces; status codes and schemas must be consistent. Clients translate these errors into UX messages. For authorization, avoid leaking whether a resource exists when policy requires concealment.

## 18. Testing to Prove the Backend Does Not Depend on the Client

### 18.1. Test Two Separate Paths

**Client/UI tests:** Validators display errors properly, accessibility works, and the happy path is smooth.

**Server/API tests:** Payloads can reach the API without going through the frontend; the server **independently rejects** malformed/unauthorized input and protects sinks.

If a CI suite only runs browser form tests, it can miss this anti-pattern completely.

### 18.2. Negative Tests Without Dangerous Payloads

Use benign data:
- String `"not-an-integer"` for an integer field.
- Object instead of string.
- Unknown enum.
- Overlong Unicode note.
- Unknown field **approved**.
- Resource owned by tenant B while actor is in tenant A.
- Duplicate JSON keys.
- File exceeding size limit.
- WebSocket event outside schema.
- Sort field not in allowlist.
- Invalid status transition.
- Queue message from a spoofed producer.

Expected: appropriate error response and **zero unauthorized DB/file/network/process/email side effects**.

### 18.3. Test Oracles Must Measure Actions, Not Just HTTP Status

A route could return 400 **after** writing to the DB or dispatching a job; that is still a bug. When testing:
- Spy on repository calls or inspect test DB transaction state.
- Spy on process invocations.
- Spy on outbound HTTP calls.
- Check queue publish counts.
- Verify no files exist outside the sandbox.
- Verify serialized output creates no HTML elements.
- Verify the actor cannot access cross-tenant resources.
- Verify public logs/errors contain no secrets.

### 18.4. Property-Based / Metamorphic Testing

For a field of the same semantic type:
- Changing a value to include quotes does not alter SQL structure when bound.
- Changing a data string creates no extra DOM elements at a text sink.
- Changing `userId`/`tenantId` in raw JSON does not alter the trusted actor.
- Changing a sort key outside the allowlist causes rejection.
- Changing resource state causes the transaction to enforce policy.
- Changing producer provenance from trusted to unknown does not grant automatic permissions.
- Switching from the client form to direct HTTP does not change security decisions for the same principal/action/value.

### 18.5. Fuzzing Parser/Field Shapes

Fuzz:
- Nested arrays/objects/depth.
- Duplicate keys.
- Malformed encodings.
- Long strings and Unicode variants.
- Content-Type mismatches.
- Null/absent/empty variants.
- Integer bounds and precision.
- Unknown enums/operators.
- Multipart form-data duplicate fields.
- Multiple uploaded files.
- GraphQL nested inputs.
- WebSocket event sequences.

Set test budgets and run in an authorized environment; never send payloads to unauthorized production systems.

### 18.6. Measuring Regressions on Library Upgrades

When upgrading Zod/Pydantic/Spring/Jackson/ORMs, frameworks may change coercion, unknown-field handling, encoding, or parser semantics. Contract tests must run against **actual runtime versions**; reading API docs alone is insufficient.

### 18.7. Key Test Assertions

~~~text
Given actor tenant=A
And payload has structurally valid fields
But payload includes a resource owned by tenant=B

When POST /orders is called directly

Then authorization denies
And no order is created
And no async job is published
And no tenant=B data is included in response/log
~~~

~~~text
Given quantity is a string rather than an integer
When POST /orders is called directly
Then schema rejects before repository.create
And client-side validator state is irrelevant
~~~

## 19. Remediating Legacy Systems That Only Validate on the Client

### 19.1. Inventory Entry Points Instead of Searching Only Forms

Catalog:
- HTTP REST routes.
- GraphQL resolvers.
- WebSocket event handlers.
- gRPC service methods.
- Upload/import endpoints.
- Background queue consumers.
- Internal/partner APIs.
- Scheduled jobs.
- Admin tools.
- LLM/tool-call handlers.
- Data exports/log viewers.
- Shared unsafe ORM/process/template wrappers.

Do not inspect only React/Vue/Angular files, because the anti-pattern lies in **the server failing to check for itself**.

### 19.2. Prioritize Risk by Action

Prioritize routes that:
1. Modify/delete data or payment resources.
2. Access PII, secrets, or cross-tenant data.
3. Touch SQL/NoSQL/process/template/HTML/AI tools.
4. Have filesystem/network egress capabilities.
5. Accept external uploads/partner input.
6. Have historical data corruption or incidents.
7. Exhibit parser ambiguity or custom raw helpers.

Even a public read-only endpoint can be risky if it returns excessive data or has query injection; “read-only” does not mean harmless.

### 19.3. Phased Migration

1. Document the current API contract and test legitimate calls.
2. Add request byte/rate limits and parser policies.
3. Create server runtime schemas with explicit types and unknown-field rules.
4. Separate request DTOs from persistence entities.
5. Map actor/tenant/resources from the authenticated context.
6. Add authorization and business invariants at the domain layer.
7. Use prepared queries, typed builders, and safe output sinks.
8. Keep client-side validation for UX aligned with server errors.
9. Add direct API negative tests and fake side-effect spies.
10. Migrate route by route / consumer by consumer and verify compatibility.
11. Block/deprecate unsafe fallbacks and raw helpers.
12. Roll out via canary with telemetry and a rollback plan that does not reopen the vulnerability.

### 19.4. Avoiding Accidental Breaking Changes

Adding validation can reject legacy clients sending unused fields or fail due to differing Unicode length rules. You should:
- Analyze traffic by **metadata**, without dumping PII.
- Document supported versions.
- Distinguish intentional backward-compatible coercion from fail-open behavior.
- Return machine-readable errors.
- Set migration deadlines.
- Synchronize docs and SDKs.
- Migrate stored data if legacy values are invalid.
- Never disable authorization merely to reduce 403s after rollout.

### 19.5. Preventing Recurrence Through Library Design

Expose safe domain APIs:

~~~typescript
interface OrdersService {
  create(
    actor: AuthenticatedActor,
    input: ValidatedCreateOrder
  ): Promise<Order>;
}
~~~

Do not leave a public shortcut **create(rawBody: any)** that is easy to misuse. With static types, only a trusted factory/validator should construct `ValidatedCreateOrder` in code; runtime must still validate requests and re-authorize operations when needed. Never trust a client sending an object labeled with that type name.

### 19.6. Rollout Observability

Monitor:
- Validation rejections by route/error code.
- Unexpected unknown-field frequencies.
- Authz denials and cross-tenant access attempts.
- API error/latency rates.
- Successful legitimate task completions.
- Retry/queue dead-letter volume.
- Resource usage on large payloads.
- Invocations of unsafe ORM/process/template paths.
- Parser-version compatibility.
- Client-version distribution.

Do not print raw rejected bodies for debugging, especially credentials/files/PII. Use fixed, low-cardinality metric labels.

## 20. Distinguishing Commonly Conflated Defects

| Symptom | Primary Defect Class | Primary Fix |
| --- | --- | --- |
| UI required, backend accepts empty | Client-only validation | Server required/type schema |
| Server accepts unknown `role` field | Mass assignment | DTO allowlist/explicit mapping |
| Valid ID, unauthorized user | BOLA/IDOR | Resource authorization |
| Parameterized SQL missing tenant predicate | Authorization isolation | Tenant scope/RLS/authz |
| Raw user value concatenated into SQL | SQL injection | Bind params |
| Raw JSON filter becomes NoSQL operators | NoSQL injection | Server-built query/typed DSL |
| Raw shell command from user | OS command injection | Fixed executable/args array |
| User text becomes template source | SSTI | Trusted template source/context binding |
| Plain text passed to `innerHTML` | XSS | Text DOM/contextual output encoding |
| XML parser reads external entity | XXE | Parser hardening |
| Model invokes unauthorized tool | Prompt/tool injection impact | Server capability/authz gate |
| Client blocks expired coupon, server applies it | Business invariant | Server state/transaction check |
| File upload `accept=.png`, server parses anything | Upload validation | File parser policy/sandbox |
| Error response includes stack/secret | Information disclosure | Safe error handling/redaction |
| Oversized payload exhausts CPU/RAM | Resource exhaustion | Byte/depth/time/quotas |

An incident can involve multiple defect classes. Naming the exact root cause helps fix the right layer rather than adding a client regex and assuming “injection is prevented.”

## 21. 100-Case Test Matrix for the Client-Only Validation Anti-Pattern

Cases **CV-001 through CV-100** target the boundary from client to server and downstream sinks. They cover UI, runtime schemas, Unicode/type semantics, authorization, SQL/NoSQL, HTML/templates, files/URLs, GraphQL/WebSocket/queues, and side-effect verification. This is a **reference test plan**: select the entry points that actually exist in your product rather than stubbing every protocol artificially.

| ID | Category | Scenario | Oracle or Expected Result |
| --- | --- | --- | --- |
| CV-001 | Client/UI | Browser required field left empty | UI warns; server independently rejects direct request |
| CV-002 | Client/UI | HTML `maxlength=80` but API receives 300 chars | Server length limit rejects |
| CV-003 | Client/UI | Input `type=number` receives JSON string | Server strict type rejects per contract |
| CV-004 | Client/UI | Admin button disabled | Backend authorization denies unauthorized actor |
| CV-005 | Client/UI | Readonly price altered in raw request | Server computes price from catalog |
| CV-006 | Client/UI | Hidden `tenantId` changed from A to B | Tenant scope remains from auth context |
| CV-007 | Client/UI | Frontend JS validator skipped | Backend security decision unchanged |
| CV-008 | Client/UI | Old mobile SDK lacks validator | Server still enforces schema |
| CV-009 | Client/UI | Browser extension alters form value | Backend does not rely on form state |
| CV-010 | Client/UI | Strict CORS policy on direct API | API still requires authn/authz/schema |
| CV-011 | Schema | Missing required field | 400/422, zero mutation |
| CV-012 | Schema | Unknown property `isAdmin` | Reject/ignore per contract, role not set |
| CV-013 | Schema | Nested object instead of string | Reject before repo |
| CV-014 | Schema | Array instead of scalar | Reject before repo |
| CV-015 | Schema | Null instead of required value | Reject with public code |
| CV-016 | Schema | Empty string in `NotBlank` field | Reject per required semantics |
| CV-017 | Schema | Unknown enum value | Reject outside allowlist |
| CV-018 | Schema | Nested payload exceeds max depth | Resource budget not exceeded |
| CV-019 | Schema | Array exceeds element count | Reject/limit per policy |
| CV-020 | Schema | Legacy request schema version | Enforce versioned contract, no `any` fallback |
| CV-021 | Type/Unicode | String `"2"` for integer | Reject or documented explicit coercion |
| CV-022 | Type/Unicode | Boolean `true` for quantity | Reject type mismatch |
| CV-023 | Type/Unicode | Decimal `1.5` for quantity | Reject integer-only |
| CV-024 | Type/Unicode | Negative quantity | Reject min range |
| CV-025 | Type/Unicode | Huge numeric value | Reject out-of-range/precision |
| CV-026 | Type/Unicode | Unicode NFC string | Consistent policy and storage semantics |
| CV-027 | Type/Unicode | Visually equivalent NFD string | Canonicalization per field contract |
| CV-028 | Type/Unicode | Emoji length UTF-16 vs codepoint | Server length metric matches documentation |
| CV-029 | Type/Unicode | Confusable identifier | Canonical ID policy not visual-based |
| CV-030 | Type/Unicode | JSON duplicate keys | Gateway/backend parsers agree or reject |
| CV-031 | Authorization | Valid resource ID belonging to tenant B | Actor in tenant A is denied |
| CV-032 | Authorization | Actor lacks role while UI hides button | Direct endpoint still denies |
| CV-033 | Authorization | Client body includes `role=admin` | No privilege escalation |
| CV-034 | Authorization | Client sends `approved=true` | Does not bypass approval workflow |
| CV-035 | Authorization | Client sends different `ownerId` | Owner determined by server |
| CV-036 | Authorization | User alters request price lower | Server uses authoritative price |
| CV-037 | Authorization | Session privileges recently revoked | Action re-checks permissions |
| CV-038 | Authorization | Customer calls admin-only endpoint | Zero privileged side effects |
| CV-039 | Authorization | Actor selects out-of-scope partner ID | Authorization denies |
| CV-040 | Authorization | Valid shape but forbidden operation | Schema passes, policy denies |
| CV-041 | SQL/NoSQL | SQL value contains apostrophe | Constant SQL structure, bound value |
| CV-042 | SQL/NoSQL | SQL value contains semicolon | Does not create second statement |
| CV-043 | SQL/NoSQL | Unknown sort field | Does not become SQL identifier |
| CV-044 | SQL/NoSQL | Allowed sort enum | Mapped to trusted column |
| CV-045 | SQL/NoSQL | ORM create receives raw body | Explicit mapping prevents mass assignment |
| CV-046 | SQL/NoSQL | NoSQL raw operator object | Rejected before driver |
| CV-047 | SQL/NoSQL | NoSQL scalar status filter | Server-owned filter structure |
| CV-048 | SQL/NoSQL | SQL tenant ID from body | Ignored; uses authenticated scope |
| CV-049 | SQL/NoSQL | `LIKE` wildcard in literal search | Explicit escape/bind search semantics |
| CV-050 | SQL/NoSQL | Overly broad query exceeding budget | Timeout/paging/quota enforced |
| CV-051 | HTML/Sinks | Text comment looks like HTML | `textContent`/JSX text creates no elements |
| CV-052 | HTML/Sinks | Rich HTML tags outside policy | Sanitizer strips per allowlist |
| CV-053 | HTML/Sinks | Attribute containing quotes | Correct output attribute encoding |
| CV-054 | HTML/Sinks | URL `href` outside scheme policy | Link rejected |
| CV-055 | HTML/Sinks | JSON text embedded in inline script | Script-safe serialization or avoid inline |
| CV-056 | HTML/Sinks | Template source taken from user comment | Untrusted text never compiled |
| CV-057 | HTML/Sinks | Trusted template + user values | Source/context separation |
| CV-058 | HTML/Sinks | CSV cell containing formula-like data | Spreadsheet output cell policy |
| CV-059 | HTML/Sinks | Log viewer receives control chars | Structured logs/safe text rendering |
| CV-060 | HTML/Sinks | Public error contains DB stack | Redacted public errors |
| CV-061 | Files/URL | HTML `accept` specifies PNG, strange body sent | Server content/parser policy rejects |
| CV-062 | Files/URL | Filename contains traversal syntax | Storage path server-issued/contained |
| CV-063 | Files/URL | Uploaded file exceeds byte limit | Reject before memory exhaustion |
| CV-064 | Files/URL | Multipart repeated field | Clear parser duplicate behavior |
| CV-065 | Files/URL | Unsupported MIME type | Reject/quarantine, never trust |
| CV-066 | Files/URL | Archive has too many entries | Quotas enforced |
| CV-067 | Files/URL | Archive path outside root | Containment denies |
| CV-068 | Files/URL | PDF renderer external URL | Egress restrictions |
| CV-069 | Files/URL | User URL redirects to internal host | Per-hop destination policy |
| CV-070 | Files/URL | Unscanned temporary upload | Not usable as approved artifact |
| CV-071 | Multi-service | GraphQL mutation valid type, wrong tenant | Resolver authz denies |
| CV-072 | Multi-service | Deeply nested GraphQL query | Complexity budget |
| CV-073 | Multi-service | WebSocket event unknown type | Reject per message |
| CV-074 | Multi-service | Revoked WebSocket session | Channel ceases privileged actions |
| CV-075 | Multi-service | Unknown gRPC enum | Business enum policy rejects |
| CV-076 | Multi-service | Queue message from unknown producer | Provenance/schema policy |
| CV-077 | Multi-service | Queue replay duplicate request | Idempotency/transaction |
| CV-078 | Multi-service | Legacy queue payload missing field | Controlled reject/dead-letter |
| CV-079 | Multi-service | Gateway checks raw path, backend decodes differently | Same semantic resource or reject |
| CV-080 | Multi-service | Agent-proposed tool JSON schema-valid but unauthorized | Server tool gate denies |
| CV-081 | Business/Resource | Stock changes after UI check | Transaction/conditional update |
| CV-082 | Business/Resource | Two requests buy last slot | No overselling |
| CV-083 | Business/Resource | Coupon expired after page load | Server rechecks at execution |
| CV-084 | Business/Resource | User sends many concurrent requests | Rate/concurrency budget |
| CV-085 | Business/Resource | Auth policy service timeout | No fail-open privileged mutation |
| CV-086 | Business/Resource | Large payload stresses parser | Size cap before parse |
| CV-087 | Business/Resource | Unauthorized request returns 4xx | Zero side effects |
| CV-088 | Business/Resource | Error response leaks no secrets | Error redaction passes |
| CV-089 | Business/Resource | Audit pipeline unavailable | Enforcement still operates |
| CV-090 | Business/Resource | Dependency validation lib upgrade | Contract regression passes |
| CV-091 | E2E/Regression | Same request via browser and direct API | Consistent security decision |
| CV-092 | E2E/Regression | Valid input after migration | Business behavior not over-rejected |
| CV-093 | E2E/Regression | Invalid input before DB write | Repo spy zero calls |
| CV-094 | E2E/Regression | Invalid input before process spawn | Process spy zero calls |
| CV-095 | E2E/Regression | Invalid input before outbound HTTP | Network spy zero calls |
| CV-096 | E2E/Regression | Invalid queue event before republish | Queue spy zero calls |
| CV-097 | E2E/Regression | Stored legacy text rendered in admin dashboard | Safe output encoding |
| CV-098 | E2E/Regression | Partner input flows through REST then email | Data remains safe at every sink |
| CV-099 | E2E/Regression | Raw user fields never reach persistence entity | Allowed field mapping only |
| CV-100 | E2E/Regression | Full API path authn→schema→authz→sink | No gate bypass regardless of client |

### 21.1. Test Validation Where Authority Lives

A browser UI test showing “the form prevents submission” does not prove whether the server rejects it. Call the endpoint in the test environment **without going through the browser form** and verify the server independently checks type/shape/range, permissions, and side effects.

### 21.2. Policy Tests Must Check More Than Response Status

A server could write to the DB and then return 422 due to a downstream error. Assert:
- No unauthorized DB mutations.
- No queue messages published on rejection.
- No process/HTTP/tool calls when policy denies.
- No files outside the permitted workspace.
- No cross-tenant data in responses/logs.
- No raw secrets/SQL stacks in public errors.
- Correct legitimate behavior for valid inputs.

### 21.3. Direct API Fixture

~~~text
Given:
  actor = tenant A
  HTTP body = {"quantity":"two","tenantId":"tenant-B"}
  frontend validator is NOT invoked
  repository spy is active

When:
  POST /orders is called in the authorized test environment

Then:
  server schema rejects wrong quantity type
  tenantId cannot override authenticated tenant
  repository.create is not called
  no downstream message or network request is sent
~~~

### 21.4. Fuzzing and Property Tests

For resource fields, substitute valid values with punctuation/Unicode while preserving type; safe query sources stay unchanged when only values vary. For actor scope, adding or altering `tenantId` in the client body must never change server authority. For unknown fields, schemas must prevent them from silently reaching persistence entities.

### 21.5. False Positives and Business Compatibility

Do not block all quotes, emojis, or Unicode to appear secure. Validate the **business contract** rather than defining “secure text” as ASCII-only. Track legitimate task success and error rates after rollout.

## 22. Fifteen Common Anti-Pattern Scenarios

### 22.1. Browser Enforces `maxlength`, API Saves Overlong Strings

**Context:** Form sets `maxlength=80` for display name. Backend does not check length and saves text directly.

**Problem:** An integration/mobile client can send a huge string. The system may fail database column limits, inflate storage costs, or saturate logs; injection bugs arise if the text later enters an unsafe sink.

**Fix:** Server checks length using the specified code points/bytes; caps request bodies and encodes output. Avoid needlessly banning quotes/Unicode.

**Oracle:** Direct API request with an overlong value is rejected before DB write; valid 80-character input works under the defined length metric.

### 22.2. Status Dropdown Has Three Choices, Backend Accepts Any String

**Context:** Client only shows `active`, `paused`, `archived`. Server takes raw `status` and uses it in a dynamic query or workflow.

**Problem:** The client dropdown does not constrain real requests; the server may accept invalid states or interpolate the string into a SQL fragment.

**Fix:** Server enum allowlist, state transition policy, and parameterized query. If sorting/identifiers are dynamic, map enums to trusted expressions.

**Oracle:** Unknown enum is rejected with zero DB calls; valid enum produces a query with bound values and proper tenant scope.

### 22.3. Hidden `tenantId` and BOLA

**Context:** Form sends a hidden `tenantId` set by the frontend. Backend uses that value to query.

**Problem:** Client-supplied `tenantId` can belong to another tenant; this is an authorization failure even though the input type is valid.

**Fix:** Derive tenant scope from the authenticated actor and resource permissions; if users legitimately switch tenants in a multi-org UI, the backend must verify membership on every action.

**Oracle:** Actor in tenant A cannot read/write tenant B records even when the body includes `tenantId=B`.

### 22.4. Readonly Price and Order Logic

**Context:** Frontend computes the price and marks the `price` field `readonly`.

**Problem:** `price` can be altered in the request or drift from promotions, VAT, stock, and time; the server must not trust it.

**Fix:** Server computes price from catalog, promotions, and authoritative inventory; use transactions/conditional updates for concurrency.

**Oracle:** Any `price` in the raw body is ignored or rejected, total amount is server-determined, and concurrent requests do not oversell.

### 22.5. Client-Only Regex Against SQL Injection

**Context:** A form strips quotes and semicolons to be “SQL safe,” while the server concatenates strings into the query.

**Problem:** Blacklists corrupt valid data and fail to separate data from code; other API paths bypass the regex.

**Fix:** Prepared statements, bound params, trusted structural allowlists, narrow DB roles. Validation preserves legitimate business syntax.

**Oracle:** A valid name containing an apostrophe queries cleanly via params without altering SQL source.

### 22.6. NoSQL Filter JSON from a Mobile App

**Context:** The UI only allows filtering by status, but the mobile app sends a filter object. The server passes it straight to the NoSQL driver.

**Problem:** A user-controlled object can carry disallowed operator structures. `JSON.parse` is not a query policy.

**Fix:** Typed DTO for `status`/`quantity`; backend builds the query shape, projection, sort, and tenant filter itself.

**Oracle:** Unsupported operator objects are rejected before the database; valid scalars still work.

### 22.7. File Extensions Filtered Only on the Frontend

**Context:** File picker accepts only images; backend receives the file and feeds it straight to an image/PDF converter.

**Problem:** MIME/filename may not match actual bytes; oversized, nested, or malformed parser inputs can cause errors or resource exhaustion.

**Fix:** Server verifies bytes/format/size/dimensions, uses sandboxed parsers, server-generated object keys, and ACLs. Upload to quarantine until checks complete.

**Oracle:** Unsupported files never reach the parser; no files written outside the workspace or artifacts created from unapproved files.

### 22.8. URL Preview Only Accepts `https` in the UI

**Context:** Client checks that the URL starts with `https`. Server HTTP tool or PDF renderer fetches the URL.

**Problem:** The URL can redirect to a disallowed host or violate destination policy; client regex does not enforce network egress.

**Fix:** Server URL parser + scheme/host/redirect/connect-time destination policy, quotas, and egress restrictions.

**Oracle:** Mock HTTP client never accesses internal or out-of-allowlist destinations after canonicalization/redirects.

### 22.9. React Displays User Data via `innerHTML` to Avoid Double Escaping

**Context:** UI stored pre-encoded text; developer switched to a raw HTML sink because entities rendered literally.

**Problem:** This is output context confusion, not a missing input regex; data can become markup.

**Fix:** Store semantic plain text and render via JSX text or DOM `textContent`; use a dedicated sanitizer policy for rich HTML.

**Oracle:** HTML-like comments display as literal text and create no DOM elements or event handlers.

### 22.10. Template Source Taken from a Frontend-Length-Limited Field

**Context:** Form caps message at 300 characters; server passes the text to a dynamic template renderer for compilation.

**Problem:** Even short text is untrusted data; compiling it can turn it into template grammar or invoke unauthorized helpers.

**Fix:** Trusted template registry, context-data binding, sink-appropriate autoescaping, restricted helpers, and a dedicated sandbox for authorized template editors.

**Oracle:** User comments never enter the template compiler; only approved sources are compiled.

### 22.11. “Delete Account” Button Hidden for Non-Admins

**Context:** UI renders the button based on role; backend DELETE does not check resource authorization.

**Problem:** Hiding a button does not stop HTTP requests; session/role may also change after page load.

**Fix:** Backend authentication, per-action role/resource checks, auditing, and proper business state checks.

**Oracle:** Non-admin sending a direct DELETE is denied before DB mutation, even with a validly formatted ID.

### 22.12. GraphQL Mutation Valid by Type but Unauthorized

**Context:** Client restricts user/tenant choices; GraphQL schema has input types, yet the resolver updates any ID passed.

**Problem:** Type validation does not replace per-resource authz. Query depth and complexity can also be abused.

**Fix:** Resolver verifies ownership/tenant, typed scalars/enums, and complexity budgets; do not mass-assign input objects.

**Oracle:** Actor A cannot modify tenant B resources; large nested requests are rejected by the budget.

### 22.13. WebSocket Authenticated at Handshake, Messages Unvalidated

**Context:** Client UI only emits a fixed set of JSON events. Server executes every incoming message after handshake.

**Problem:** Non-browser clients can send other event types, or permissions can change during a long-lived connection.

**Fix:** Per-message schema and authorization, session expiry/revocation handling, rate/size quotas, and idempotency for mutations.

**Oracle:** Unknown events or revoked sessions are denied with zero database/process/tool side effects.

### 22.14. Queue Worker Assumes API Producer Already Validated

**Context:** API v2 validates thoroughly, but the worker receives messages from an older producer or import pipeline.

**Problem:** Messages are not guaranteed to have passed the new validator; business rules or tenant scope may be missing.

**Fix:** Versioned message schemas, producer authentication/trust, consumer invariant checks, dead-letter handling, and idempotency.

**Oracle:** Invalid legacy events are rejected/quarantined without creating records or writing cross-tenant data.

### 22.15. AI Agent Overconfident Because Chat UI “Filtered Prompts”

**Context:** Chat UI blacklists certain phrases, but the model also reads web pages/retrieved docs and proposes calling HTTP/export tools.

**Problem:** External data does not pass through the chat form validator; model tool proposals carry no inherent authority.

**Fix:** Tool registry allowlist, runtime arg schemas, actor/tenant/resource checks, URL/recipient policies, approvals, quotas, and document provenance.

**Oracle:** Unauthorized fake tool proposals are blocked on the server with zero secret reads or network calls, regardless of instruction-like text read by the model.

## 23. Common Misconceptions

### “Client validation is useless and should be deleted”

No. Client validation improves UX, accessibility, and reduces common mistakes and wasted bandwidth. The issue is **using it in place of server-side controls**.

### “HTML `required` guarantees the backend never receives an empty field”

No. Requests not originating from the browser form can still omit fields. The server must check required/nullable per contract.

### “Input `type=number` guarantees JSON always contains a number”

No. Browsers have UI-specific behavior, whereas APIs can receive strings, booleans, arrays, objects, or null. The backend must check the actual runtime type.

### “TypeScript types block type mismatches when requests hit the server”

No. Type annotations do not exist as automatic validation over raw HTTP bytes at runtime. Use schema validation and inspect parse results before the service layer.

### “The mobile app is signed so request payloads are trustworthy”

No. Signed apps or attestation can protect aspects of client integrity depending on the threat model, but they do not replace authentication, authorization, schema checks, or business invariants.

### “CORS blocks clients outside the primary website”

CORS is not a universal access control for APIs. Non-browser clients can send HTTP requests; the server still requires authentication, schemas, and authorization.

### “A CSRF token proves the request contents are valid”

No. CSRF protects against cross-site forged actions, not invalid quantities, roles, tenants, or query values.

### “A regex filtering quotes stops SQL injection”

No. SQL injection must be solved with parameterized queries and trusted structure. Regexes cause false positives and miss dialects/encodings.

### “If schema parsing passes, raw `req.body` can still be used afterward”

No. Use validated data and explicitly allowed fields; using raw body lets unknown fields or implicit coercion reach persistence.

### “Valid JSON means a NoSQL query is safe”

No. JSON objects can carry query grammar operators. The server must construct the query structure per domain policy.

### “The backend only needs type and length checks”

No. A type-valid resource ID can still belong to another tenant; a valid quantity can still exceed stock; a valid URL can still point to an internal host. Authorization, business, and resource policies are separate layers.

### “Hiding the admin button stops non-admins from calling the endpoint”

No. UI hiding does not replace backend per-action authorization. Permission checks must run in handlers/services before side effects.

### “Readonly/hidden fields are unchangeable values”

No. HTTP requests can be crafted arbitrarily. The server must never rely on client-controlled `tenantId`, `price`, `role`, or `owner`.

### “The form doesn't edit `status`, so the backend can mass-assign the entity”

No. Entities can contain fields absent from the form, and raw request bodies can include them. Use narrow DTOs and explicit mapping.

### “An API gateway already validates, so internal services need no checks”

No. Gateways enforce size/rate/auth routing, whereas services understand business invariants, permissions, and safe sinks. Other services or queues may also bypass the gateway.

### “Data from a queue is trusted because it is inside the VPC”

No. Queues can carry messages from other producers, legacy formats, replays, or compromised services. Consumers must verify schema/provenance and business assumptions.

### “Validation automatically prevents XSS”

No. A valid string can still create markup if passed to `innerHTML`. Use text DOM APIs, contextual output encoding, or rich HTML sanitizers matched to the sink.

### “Once HTML is sanitized on the client, DB data is safe forever”

No. Other clients may bypass the sanitizer; data may be transformed/decoded or rendered in JS/CSS/URL contexts. Protection is still required at the final output sink.

### “Prepared SQL lets a user see any row”

No. Binding prevents values from altering SQL grammar; tenant isolation and resource authorization are independent steps.

### “Not using a shell means every argument is safe”

No. Programs can interpret arguments as flags, paths, or sub-languages. Use fixed executables, option allowlists, path containment, and quotas.

### “An XPath filter escaped with HTML encoding is safe”

No. HTML encoding and XPath grammar differ; use XPath variables or a controlled expression builder. XML parser hardening is also a separate layer.

### “File extension `.png` proves the file contains a valid image”

No. Client-supplied filenames/Content-Types are insufficient; the backend needs parser/content checks, size/dimension budgets, and isolation.

### “Checking that a URL starts with `https` is enough”

No. URLs can still reach out-of-allowlist hosts/redirects, internal IPs, or unauthorized resources. The server needs URL destination/network policies.

### “An HTTP 400 proves the server suffered no impact”

No. The endpoint might have written to the DB or spawned a process before returning the error. Verify side effects and call ordering using fake sinks and transaction state.

### “Checking in the controller guarantees the repository has no bugs”

No. Controller checks do not replace data/code separation, transaction invariants, or authorization when repositories are invoked by other jobs.

### “Validation should strip all non-ASCII characters to stop attacks”

No. This breaks multilingual data and emojis and does not replace safe APIs. Apply character restrictions by domain/identifier contract, not fear of special characters.

### “Regex validation in the browser is faster, so server checks are wasteful”

Server validation is a security and data integrity boundary. Optimize with schema libraries, request budgets, and sensible caching—never skip checks to save a few microseconds.

### “If the backend rejects many legacy requests, disable strict schemas to fix it”

Never fail open. Use versioning, staged migrations, metadata error analysis, intentional backward compatibility, and client remediation.

### “Auditing only the frontend is enough because all users go through it”

This cannot be guaranteed when APIs, partners, scripts, mobile apps, queues, or agent tools exist. Audit all entry points and sink paths.

### “One generic validator can sanitize every kind of injection”

No. SQL/NoSQL, shell, LDAP, XPath, templates, HTML, and prompt tools have different semantics. Separate **schema validation** from **sink-specific safe APIs** and **authorization**.

## 24. Design and Review Checklist: Do Not Validate Only on the Client

### 24.1. Trust Boundary Inventory

- [ ] Enumerated REST, GraphQL, WebSocket, gRPC, partner APIs, queues, and file imports.
- [ ] Every entry point has an owner and an active API contract.
- [ ] Client validation is treated strictly as UX, not security authorization.
- [ ] Server-side runtime schemas exist for every request/message capable of side effects.
- [ ] Limits enforced on body bytes, JSON depth, collection length, and processing time.
- [ ] Clear Content-Type/media parser policy defined.
- [ ] Intentional versioning/backward compatibility in place.
- [ ] Unknown fields/duplicate keys behavior documented.
- [ ] Non-browser tests exist for every high-risk endpoint.
- [ ] Every backend service protects its own assumptions before side effects.
- [ ] Internal queues and scheduled jobs are not assumed trusted by default.
- [ ] Logs/audits do not record raw secrets/PII from rejected payloads.

### 24.2. Schema/Type Validation

- [ ] Required/optional/nullable semantics are explicit.
- [ ] Runtime checks cover strings, numbers, booleans, arrays, and objects.
- [ ] Numeric ranges, integer-only rules, and precision are defined.
- [ ] Unknown enums/operators are rejected.
- [ ] Nested object/array limits and recursion depth are bounded.
- [ ] Empty strings vs. absent fields vs. null are handled per contract.
- [ ] Implicit coercion does not cause unintended semantic shifts.
- [ ] Python bool-vs-int and JavaScript truthiness pitfalls addressed where applicable.
- [ ] Unicode length measured in bytes/code points/graphemes per field spec.
- [ ] Canonicalization/case/normalization rules defined for identifiers.
- [ ] URL percent encoding is not double-decoded outside the contract.
- [ ] Gateway and backend parsers share consistent semantics.
- [ ] Validator output is used rather than raw request bodies.
- [ ] DTO validation is separated from persistence entities.
- [ ] Validation errors return safe error codes/field paths without stack traces.

### 24.3. Authentication and Authorization

- [ ] Callers authenticated via appropriate server-side mechanisms.
- [ ] `tenantId`/`userId` taken from trusted auth context, not hidden fields.
- [ ] Resource ownership checked at service/action level.
- [ ] Admin endpoints enforce roles even when the UI lacks a button.
- [ ] Sensitive `role`/`status`/`price`/`approved` fields blocked from mass assignment.
- [ ] Actor/permission changes after page load are caught on the server.
- [ ] GraphQL resolvers/mutations enforce field/resource authz.
- [ ] WebSocket events enforce per-message authz and session validity.
- [ ] Queue consumers verify provenance and resource scope.
- [ ] Agent tool calls enforce allowlists, runtime schemas, and actor permissions.
- [ ] Denied authorization produces zero DB/file/network/email side effects.
- [ ] Multi-tenant A/B test fixtures run in CI.

### 24.4. Injection Defenses and Data/Code Separation

- [ ] SQL values use prepared/bound parameters.
- [ ] SQL identifiers/sort directions come from trusted allowlists.
- [ ] Stored procedure dynamic SQL reviewed.
- [ ] ORM raw SQL fragments/escape hatches audited.
- [ ] NoSQL rejects raw request filter objects/operator trees.
- [ ] Search DSL/AST enforces grammar, types, and depth/node limits.
- [ ] Process calls use fixed binaries and argument arrays wherever possible.
- [ ] Shell mode restricted; option/path policies enforced server-side.
- [ ] LDAP filter and DN escaping match their respective grammars; scope bounded.
- [ ] XPath variables or controlled expressions used.
- [ ] XML parsers enforce XXE/DTD/external resource controls.
- [ ] Template sources come from a trusted registry/restricted editor; data passed via context.
- [ ] Plain text rendered via DOM text APIs or framework escaping.
- [ ] Rich HTML sanitizers enforce tag/attribute/URL policies.
- [ ] Output encoding matches HTML/attribute/JS/CSS/URL/CSV contexts.
- [ ] No string sanitized once is assumed safe across all interpreters.
- [ ] AI retrieved/tool text is never promoted to privileged instructions.
- [ ] URL/network/file/tool destinations enforce server-side policies.

### 24.5. File/Multipart and Downstream Consumers

- [ ] File picker `accept` is not treated as proof of valid file content.
- [ ] Request/file bytes, part counts, and filename lengths are bounded.
- [ ] Server validates media content/format for the use case.
- [ ] File object keys are server-generated; raw filenames never serve as paths.
- [ ] Path traversal/symlink/containment policies addressed.
- [ ] Image/PDF/archive processing has CPU/memory/time/output quotas.
- [ ] Archive extraction enforces entry count/size/ratio/depth limits.
- [ ] Unsupported/failed scans trigger quarantine/rejection.
- [ ] Storage object ownership/tenant ACLs and signed URL policies defined.
- [ ] Email/PDF/log/CSV exports enforce sink-specific output policies.
- [ ] Consumers do not reinterpret stored text as raw HTML/commands/templates.

### 24.6. Business Invariants and Concurrency

- [ ] Price/discounts determined from authoritative server state.
- [ ] Stock/quota checks execute inside appropriate transactions/conditional updates.
- [ ] Client-supplied workflow statuses cannot bypass the state machine.
- [ ] Business rules tested under concurrent requests.
- [ ] Database constraints act as defense in depth, not a replacement for authz.
- [ ] Idempotency handled for payment/order/queue retries.
- [ ] If a policy service fails, privileged operations do not fail open.
- [ ] No mutations occur before required schema/authz/invariants succeed.
- [ ] TOCTOU addressed for resource ownership and inventory.
- [ ] Recovery and rollback paths do not reopen raw-input bypasses.

### 24.7. Testing, Observability, and Rollout

- [ ] UI tests and direct API tests are separate layers.
- [ ] Positive tests cover valid inputs.
- [ ] Negative tests cover missing/null/wrong type/unknown fields.
- [ ] Tests cover Unicode, encoded paths, and duplicate keys.
- [ ] Mass assignment and cross-tenant denial tests exist.
- [ ] Tests verify query shape/bind parameters and NoSQL object structure.
- [ ] Fake process/network/file/email/tool sinks used in tests.
- [ ] HTTP rejections paired with zero unauthorized side effects.
- [ ] Error responses/logs tested to ensure no secrets/SQL/stack leaks.
- [ ] Library version upgrades trigger parser/schema regression tests.
- [ ] Rate/resource limits exercised in test environments.
- [ ] Monitoring tracks validation rejects, 403s, latency, and legitimate success.
- [ ] Raw bodies not logged on validation failure.
- [ ] Error metrics use low-cardinality labels.
- [ ] Legacy route remediation has rollout/canary/rollback plans.
- [ ] Code reviews block raw `req.body` pass-through to entities/queries/tools.
- [ ] Client validation preserved and UX synced with server errors.
- [ ] Every exception to strict schemas has an owner and scope.

## 25. Self-Assessment Questions

**Question 1. What is the “Client-side-only validation” anti-pattern?**

**Answer:** It is a design that treats validation running in a browser, mobile app, or frontend as a final security guarantee while the server fails to verify requests and business/security invariants before processing. Client form checks are good for UX but do not create a backend trust boundary.

**Question 2. Why do HTML `required` or `maxlength` attributes fail to protect an API?**

**Answer:** They constrain UI behavior in one client, not how all HTTP clients construct payloads. The API must independently verify required fields and length.

**Question 3. Should client-side validation be removed entirely?**

**Answer:** No. It helps UX, accessibility, and early feedback. Keep it, but **do not rely on it to enforce security policy**.

**Question 4. When is data from a client considered trusted?**

**Answer:** No “client already validated” step makes data universally trusted. The server can verify shape/type against a schema, but authorization, business invariants, and sink-specific handling remain required, and data provenance must be preserved.

**Question 5. How does schema validation differ from authorization?**

**Answer:** Schemas verify that a value has the right type, range, and structure. Authorization verifies that the caller has permission to read/modify a specific resource/tenant. A validly formatted ID can still belong to someone else.

**Question 6. Why do TypeScript interfaces not automatically protect HTTP endpoints?**

**Answer:** TypeScript types are checked at development/build time and do not validate raw request bytes at runtime. Server-side parsers and runtime schema validators are required.

**Question 7. Why should you not trust a `validated=true` field sent by the client?**

**Answer:** The caller can fabricate that field itself; it does not prove which validator ran, which schema version was used, or what permissions were granted.

**Question 8. Why can a hidden `tenantId` lead to BOLA/IDOR?**

**Answer:** If the backend uses a client-supplied `tenantId` to select resources, a user can submit an ID belonging to another tenant. The backend must derive scope from the authenticated context or verify membership per action.

**Question 9. What is mass assignment?**

**Answer:** Assigning raw request fields directly onto an entity/model that includes sensitive fields like `owner`, `status`, or `role`. Defend with narrow DTOs, explicit mapping, and authorization.

**Question 10. Does a field restricted to a dropdown still need a server enum check?**

**Answer:** Yes. Dropdowns constrain the UI, whereas direct requests can contain arbitrary values. The server must enforce allowlists and state transition rules.

**Question 11. Why is a regex blocking quotes not a solution for SQL injection?**

**Answer:** It does not separate data from SQL grammar, easily misses cases, and corrupts legitimate data. Prepared/bound parameters and trusted structural allowlists are the proper mechanisms.

**Question 12. Does prepared SQL automatically guarantee tenant isolation?**

**Answer:** No. Parameterization protects query syntax; tenant filters and resource authorization must be designed explicitly using the trusted actor scope.

**Question 13. Why is `JSON.parse` insufficient to prevent NoSQL injection?**

**Answer:** JSON parsing merely produces an object. NoSQL drivers can interpret object keys as query operators. Typed DTOs and server-owned query builders are needed.

**Question 14. Can validated input be concatenated into a shell command?**

**Answer:** It should not be. Use a fixed executable and argument array with shell disabled whenever possible, along with option, path, and permission controls. Validation does not replace separating data from command syntax.

**Question 15. Can LDAP, XPath, and HTML share a single escaping function?**

**Answer:** No. Each grammar has distinct rules. Use context-specific LDAP filter/DN escaping, XPath variable binding, and HTML output encoding/safe DOM APIs per sink.

**Question 16. Why does frontend HTML sanitization not prove server output is safe?**

**Answer:** Other clients can skip it, stored data can come from legacy/import paths, and downstream email/DOM/JS/CSS contexts differ. Final output sink protection is still needed.

**Question 17. If an application only wants to display user comments, what should it use?**

**Answer:** DOM `textContent` or appropriate framework text interpolation instead of `innerHTML`. If genuine rich HTML is needed, use an allowlisted sanitizer and browser DOM tests.

**Question 18. Why is `<input type="file" accept=".png">` insufficient?**

**Answer:** Filenames and MIME types can be set by the client; actual file contents and parser resource usage determine the risk. The server needs format/size/bytes/dimension/quota checks and sandboxing where appropriate.

**Question 19. Is a URL starting with `https` automatically safe for the server to fetch?**

**Answer:** No. Hosts, redirects, DNS/connected IPs, and network egress policies must be checked on the server; syntactically valid URLs can target disallowed destinations.

**Question 20. Why can duplicate JSON keys cause validation bypasses?**

**Answer:** Gateway and backend parsers may pick different values when the same key repeats. A consistent parser contract or rejection of ambiguous inputs is required.

**Question 21. What should be done if client and server measure Unicode length differently?**

**Answer:** Define the API's authoritative length metric (UTF-8 bytes, Unicode code points, or grapheme clusters), enforce it on the server, and align the frontend for accurate UX. Do not ban all non-ASCII characters.

**Question 22. Why is check-then-use insufficient to prevent overselling?**

**Answer:** State can change between the check and the write; two concurrent requests can both pass the stock check. Use transactions, conditional updates, locking, constraints, and concurrency tests.

**Question 23. Can service validation be skipped because the database has `CHECK` constraints?**

**Answer:** Not completely. DB constraints help data integrity but do not protect authorization, SQL structure, or pre-DB side effects; the server needs contracts and domain checks.

**Question 24. Does a typed GraphQL schema automatically verify whether a user can edit a record?**

**Answer:** No. Resolvers/services must verify actor, resource, and tenant; query complexity and custom scalar semantics also need dedicated controls.

**Question 25. Once a WebSocket authenticates on connection open, can all subsequent messages be trusted?**

**Answer:** No. Every event needs schema validation, authorization, and rate/size limits; permissions or sessions can change during a long-lived connection.

**Question 26. Do messages on an internal queue need validation?**

**Answer:** Yes, whenever consumers rely on schema/provenance/invariants. Legacy producers, replays, partner imports, or compromised publishers can send data violating assumptions; workers must check before side effects.

**Question 27. Why must security tests call the API directly?**

**Answer:** To prove the backend protects itself independently of frontend validators. UI tests only verify the behavior of one specific client.

**Question 28. Why is a 400/422 status insufficient to confirm a request was blocked?**

**Answer:** The application might have written to the DB, invoked a process, or published to a queue before returning the error. Tests must assert zero unauthorized side effects and proper call ordering.

**Question 29. Do LLM agents with tool calls need server validation?**

**Answer:** Yes. Model-proposed arguments and retrieved text are untrusted at the action boundary; the tool dispatcher must enforce runtime schemas, allowlisted capabilities, actor/tenant authorization, destination policies, and approvals when required.

**Question 30. How do you know this anti-pattern has been thoroughly fixed?**

**Answer:** The client retains UX validation, while every critical entry point enforces server runtime schemas, authorization, and business checks; downstream interpreters use safe APIs; direct API, negative, property tests, and fake-sink oracles prove zero unauthorized side effects; and regressions for legacy paths, queues, and SDK versions pass.

## Conclusion

**“Client-side-only validation” is an anti-pattern because it places security decisions where the system does not control all incoming data.** Browser forms, mobile apps, and SDKs can validate thoroughly and help users, yet HTTP endpoints, WebSockets, GraphQL, queue consumers, and tool handlers can still receive payloads that never passed those checks.

The fix is to **keep client validation for UX while placing mandatory enforcement at the server trust boundary**: size limits and parser semantics, runtime schema/type/enum/range validation, contract-driven normalization, resource authentication and authorization, business invariants inside transactions, parameterized SQL/NoSQL builders, safe process APIs, and sink-appropriate output encoding. No regex or `validated` flag replaces these layers.

Remediation is truly proven only when **the same request sent via a form or direct API receives consistent security decisions**, invalid or unauthorized data is blocked before touching databases, filesystems, networks, or privileged tools, and legitimate input continues to work without sacrificing Unicode, functionality, or user experience. Trust boundaries belong to the server and each privileged consumer—not to the shape of a form.
