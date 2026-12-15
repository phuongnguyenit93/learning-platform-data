# Cross-Service Contracts: Maintaining Data and Permission Boundaries Across Services

## 1. What Is a Cross-Service Contract, and Why Does It Relate to Injection?

A **cross-service contract** is the verified set of commitments between a **sender** (*producer/client*) and a **receiver** (*consumer/server*) when exchanging requests, responses, or events. A sound contract specifies not only field names and data types, but also **meaning, authority, trustworthiness, limits, versioning, decoding rules, error handling, and usage context at downstream sinks**.

Suppose a public API receives an invoice creation request and forwards it to internal services:

```text
Browser → API gateway → Invoice API → Pricing Service → Database
                            └────────→ Notification Worker → HTML email
```

Even when the gateway authenticates the user and invokes internal HTTP addresses, **browser-supplied data remains untrusted in origin**. If the Invoice API forwards a raw `description` to the worker and the worker concatenates it into an HTML email, XSS/HTML injection or rendering corruption can occur in **another service**, not necessarily where the request first arrived.

Similarly, a `sortBy` field treated as a harmless string by service A yet concatenated into `ORDER BY` by service B breaks the **data → SQL syntax** boundary. A `path` field passed to worker C can cause file paths to be interpreted differently. Inter-service contracts must **state explicitly who owns command/query/template structure and who only supplies values**.

### Learning Objectives

After this lesson, you can:

1. Distinguish **transport**, **schema**, **semantic**, **trust/provenance**, **authorization**, and **output** contracts.
2. Identify injection risks as data traverses HTTP/gRPC, message brokers, queues, caches, databases, and batch workers.
3. Design clear input/output DTOs, rejecting or handling unknown fields per contract and preventing mass assignment.
4. Specify where decoding, normalization, validation, sanitization, and output encoding happen to prevent **double decoding**, **double encoding**, or parser mismatches.
5. Distinguish service authentication from **user/tenant authorization**, preventing confused deputy.
6. Test consumer-driven contracts, versioning, retries, partial failures, and safe boundaries before injection sinks.
7. Observe incidents via traces/schema versions without leaking secrets or malicious payloads.

## 2. Six Layers of an Inter-Service Contract

A JSON Schema answers only **part** of the question. Example endpoint receiving:

```json
{
  "orderId": "ord_203",
  "customerNote": "Leave at front desk",
  "deliveryMethod": "STANDARD"
}
```

A contract can be divided into six layers:

| Layer | What must be agreed upon? | Example |
| --- | --- | --- |
| **Transport / representation** | HTTP/gRPC/message format, `Content-Type`, charset, frame size, compression | `application/json; charset=utf-8`, max 32 KiB |
| **Structural schema** | Which fields, types, nullability, ranges, unknown fields, collection limits | `orderId` is opaque ID; `customerNote` max 500 chars |
| **Semantic contract** | Field meanings, units, states, business invariants | `priceCents` in minor currency units, determined only by Pricing Service |
| **Security / provenance** | Who may send, who authenticates, user vs. system origin, permitted actions | `tenantId` derived from verified principal |
| **Sink / interpretation** | Which fields are strictly data, whether any may be SQL identifier/HTML/CLI expression | `customerNote` is always plain text; never HTML |
| **Evolution / failure** | Versioning, retries, compatibility, error codes, idempotency, DLQ | `v1` does not support `discountPolicy`; reject if unknown |

**Key takeaway:** "This field has type `string`" does not specify whether it may be concatenated into **HTML, SQL, shell, LDAP, URL, template, or prompt** as syntax. Type checking must accompany **data-versus-instruction** and **authorization contracts**.

### Example contract for a single field

```text
field: customerNote
type: Unicode plain text, not HTML/Markdown/template
source: end user of verified tenant
size: max 500 Unicode code points; request bytes have separate quota
storage: retain logical value per data contract, do not store HTML entities
output: HTML email uses escaped text; JSON API uses JSON serializer
permissions: only owner/order-editor may update while order is editable
forbidden: use as SQL fragments, uncontrolled shell args, prompt instructions
```

This is the semantics **a simple machine-readable schema cannot fully express**.

## 3. Every Service Boundary Is a New Trust Boundary

A common anti-pattern is "the gateway already validated it, so internal services don't need to check." Gateway validation is useful, yet consumers must never assume:

- No other client calls the internal service directly.
- All producers use the exact same schema/decoder version.
- No legacy queue messages, old DB rows, or replays exist.
- No field changed meaning from `text` to `HTML` or `SQL fragment`.
- The gateway checked **resource permissions**, not merely the JWT signature.
- A compromised service cannot emit events with elevated privileges.

```mermaid
flowchart TD
    A["Browser/External API: untrusted input"] --> G["Gateway: auth, quota, protocol"]
    G --> S["Service A: schema + business authorization"]
    S --> M["Service B: consumer contract + provenance"]
    S --> Q["Broker / durable queue"]
    Q --> W["Worker: revalidate schema/policy"]
    M --> X{"Service B sink"}
    W --> Y{"Worker sink"}
    X -->|"SQL"| D["Bound values + fixed SQL structure"]
    X -->|"External URL"| U["URL policy + SSRF defenses"]
    Y -->|"HTML"| H["Contextual escaping or HTML sanitizer"]
    Y -->|"CLI/File"| C["argv + filesystem confinement"]
    S -.-> Z["Inside network ≠ automatically trusted data"]
```

### Distinguish transport security from data security

**mTLS**, network policies, service identities, or signed messages can prove **who connected/who emitted the message** at one layer. They **do not prove** that the original user was allowed to change `role`, that an HTML fragment was sanitized, or that a message contains no dangerous strings for another sink.

### "Zero trust" in practice

Not every service must re-run **every** check the prior service performed with an identical DB call. Yet every consumer must have **explicit trust assumptions, mechanisms to verify those assumptions, and controls at its own sinks**. Trusted internal claims/tokens can carry verified facts, provided issuer, scope, audience, expiry, and anti-spoofing are enforced.

## 4. Source-to-Sink Contract: Where Does Data Originate, Where Is It Used?

To review injection, map out:

```text
Source → parser/decoder → schema → principal/authorization
      → serialize → transport → deserialize → consumer validation
      → transformation → sink
```

| Initial source | Consumer | Final sink | Must verify |
| --- | --- | --- | --- |
| Order note form | Email Worker | HTML email | Plain text escaped at HTML text sink |
| Query `sort` | Reporting Service | SQL `ORDER BY` | Enum mapping; no raw identifier concatenation |
| User-supplied URL | Preview Service | HTTP fetch | Scheme/host/IP/redirect policy; SSRF |
| Upload filename | Media Worker | Filesystem/CLI | Server-owned storage key, path policy, argv |
| User profile | Search Indexer | Search query/DSL | Structured query, avoid raw search expressions |
| Customer message | AI Summarizer | LLM prompt | Message role/trust separation, tool authorization |
| CMS rich text | Web Renderer | DOM `innerHTML` | Policy-compliant sanitizer before sink |
| Broker event | Accounting Worker | DB mutation | Producer identity, signature/ACL, idempotency, business authorization |

### Data can be safe at one sink yet unsafe at another

String `"<strong>Lan</strong>"` is valid text data in a JSON response. It must not be considered safe HTML merely because JSON parsed cleanly. If Notification Service renders it as **HTML text**, contextual escaping is needed; if CMS Service permits **rich HTML**, a sanitizer policy is needed before the HTML sink.

**Never attach generic "safe" labels.** If using type-level wrappers, names must state the **context** and where construction is authorized: `PlainText`, `ValidatedOrderId`, `ApprovedExternalUrl`, `SanitizedHtml`. Wrappers serve as guardrails only when runtime validation and sinks enforce them properly.

## 5. Complete Contract Model for an Event

An event might be:

```json
{
  "eventId": "evt_9bf0",
  "eventType": "orders.note-updated",
  "schemaVersion": 2,
  "occurredAt": "2026-11-30T09:00:00Z",
  "orderId": "ord_203",
  "tenantId": "ten_17",
  "actorId": "usr_42",
  "noteText": "Deliver before 17:00"
}
```

**Each field has distinct ownership**:

| Field | Who decides? | What can the consumer trust? |
| --- | --- | --- |
| `eventId` | Trusted event publisher | Deduplication within publisher/operation scope |
| `eventType` | Publisher/application code | Only registered event types |
| `schemaVersion` | Publisher contract | Selects supported parser/schema version |
| `occurredAt` | Trusted publisher clock | Event time metadata, not sole freshness proof by default |
| `orderId` | Business domain service | Resource reference; consumer still checks operation scope |
| `tenantId` | Domain service from authorized context | Never taken raw from client body |
| `actorId` | Trusted identity propagation | Claim needing provenance; not itself an authentication token |
| `noteText` | End user, length/type-validated by publisher | **Still untrusted plain text** when rendering HTML |

A consumer may trust that an **authenticated publisher selected the tenant/order**, yet still must not let `noteText` become SQL/HTML/template syntax. **Trust provenance is not universal output encoding**.

### Operational properties also need contracts

Events need byte limits, retry counts, maximum lifetimes if applicable, per-aggregate ordering, idempotency keys, retention, DLQ read permissions, and schema compatibility. Brokers may provide **at-least-once delivery**; consumers must never assume each event arrives exactly once.

## 6. Difference Between "Schema-Valid" and "Authorized to Execute"

The following JSON payload may have valid types and formats:

```json
{
  "orderId": "ord_other_tenant",
  "tenantId": "ten_other",
  "newStatus": "PAID"
}
```

However, type checking does not prove the caller may update that order, or that an actor has authority to transition `newStatus` to `PAID`.

### Independent check layers

1. **Authentication:** who is the peer/producer?
2. **Request shape validation:** does the message match format, enums, types, and lengths?
3. **Object authorization:** does the caller/producer have rights on `orderId` and `tenantId`?
4. **Action/field authorization:** is the role/workflow allowed to change `newStatus`?
5. **Business invariant:** is the new state valid at commit time?
6. **Sink safety:** which fields enter SQL/HTML/shell/prompt as data?

If Notification Service consumes `orders.note-updated`, it **must not permit modifying `paymentStatus`** simply because the message included a new string field. Consumers should use **event-type-specific handlers** and explicit mappings rather than generic `updateOrder(event.payload)`.

## 7. Safe Protocols Prefer Data Models, Not Passing Source Code

Contracts should not let callers arbitrarily pass fields like:

```json
{
  "whereSql": "status = 'OPEN'",
  "sortExpression": "created_at DESC",
  "templateBody": "<p>{{ user }}</p>",
  "command": "process --input file"
}
```

These fields carry **interpreter syntax**, forcing consumers to **parse/constrain execution languages**, or better yet, refuse them altogether.

### Alternative key/enum-based contract

```json
{
  "statusFilter": "OPEN",
  "sortKey": "NEWEST",
  "templateId": "ORDER_CONFIRMATION",
  "assetId": "asset_42"
}
```

Consumers map valid keys to **code-owned queries/templates/commands**; remaining data values are bound/encoded per sink.

```ts
const SORT_BY = {
  NEWEST: "created_at DESC",
  OLDEST: "created_at ASC",
} as const;

type SortKey = keyof typeof SORT_BY;

function selectOrderBy(validatedKey: SortKey): string {
  return SORT_BY[validatedKey];
}
```

**Note:** TypeScript `SortKey` does not validate JSON at runtime. Producer/consumer must verify the actual key belongs to the list upon deserialization. `SORT_BY` holds only code-managed SQL literals; SQL values must still be parameterized.

## 8. Deciding Where to Decode, Normalize, and Validate

A message may traverse:

```text
HTTP bytes → HTTP parser → JSON parser → app DTO
           → JSON serializer → broker → JSON parser → consumer DTO
```

The contract must define the **representation** at each boundary. If `customerNote` is a **parsed JSON string**, the consumer must not arbitrarily run `decodeURIComponent` or `html.unescape` on it merely because it contains `%` or `&amp;`. Those characters can be legitimate user-entered data.

### Decode one layer per owning protocol

| Layer | What is decoded? | What must not be done automatically |
| --- | --- | --- |
| HTTP query parser | URL query percent encoding per framework | Decoding another pass upon seeing `%25` |
| JSON parser | JSON escapes into strings | HTML-unescaping or URL-decoding every field |
| Protobuf decoder | Wire fields per message schema | Treating `bytes` as HTML, SQL, CLI source |
| Message broker | Frame/envelope/compression per contract | Silently changing field types or tenant identity |
| Browser HTML parser | HTML entities inside HTML source | Using parsed raw text as HTML source again |
| URL/HTML sanitizer | Format syntax per dedicated parser | Turning into a "trusted in all contexts" token |

### Decode-after-validation

Suppose two services disagree on `resourceKey`:

```text
Service A checks:        "%252e%252e%252f" is literal without ../
Service B decodes again: "%2e%2e%2f"
Service C decodes more:  "../"
```

If service C uses the final value as a filesystem path, **a resource key contract has been broken**. The fix is defining **one canonical representation**, checking the actual value used, and avoiding letting clients pick raw paths. Never treat a percent-encoding string blacklist as a complete policy.

### Unicode canonicalization impacts identity

In identifiers and account names, NFC/case folding/compatibility normalization can affect uniqueness, routing, lookups, and authorization. Never let producer and consumer use conflicting policies for **the same identity**. For human names, ordinary Unicode text should not be forced to ASCII just to "prevent injection."

### Final output still needs encoding

Even after JSON parsing and schema validation succeed, `customerNote` still requires HTML escaping in HTML emails, JSON serialization in API responses, CSV formula policies in spreadsheet exports, or structured logging when written to logs. **Input validation does not replace sink-specific output encoding**.

## 9. Content-Type, Charset, and Parser Selection Must Agree

Service A might send a valid JSON body with the wrong `Content-Type`, or the consumer might fall back to format sniffing. This opens **parser confusion** and lets schema checks be bypassed.

### Example HTTP contract

```http
POST /internal/v2/notes HTTP/1.1
Content-Type: application/json
Accept: application/json
Authorization: Bearer <service-token>
Idempotency-Key: evt_9bf0

{"orderId":"ord_203","noteText":"Deliver before 17:00"}
```

This is an illustrative request; `<service-token>` is not a real token. The server must cap bytes **before parsing**, verify media type and charset per contract, and reject unsupported formats. Never attempt to deserialize a native Java object stream if the JSON parser fails.

### Practical rules

1. Specify **official media types**: `application/json` for JSON, `application/grpc` or matching content-types for RPC; never equate them.
2. Define **character encoding** and error policies; modern inter-service JSON typically uses UTF-8.
3. Cap **compressed and decompressed sizes**, nesting depth, and element counts.
4. Never sniff parsers via "if JSON fails, try YAML/pickle/native deserialization."
5. For polymorphic formats, permit only **declared message types/subtypes**, never accepting arbitrary class names from messages.
6. Response `Content-Type` must be accurate so browsers/intermediaries never treat JSON as HTML.

### Parser mismatch between gateway and consumer

A gateway may validate a payload with one JSON Schema while the consumer parses with another library. Differences to verify: duplicate keys, large numbers/precision, null vs. missing, enum coercion, unknown fields, field aliases, depth limits, and invalid UTF-8 handling. **Never conclude safety from gateway tests alone**.

## 10. OpenAPI, JSON Schema, and Validation on Both Ends

For HTTP APIs, OpenAPI combined with JSON Schema can specify request/response media types, required fields, formats, limits, and status responses. Example schema:

```yaml
type: object
additionalProperties: false
required:
  - orderId
  - noteText
properties:
  orderId:
    type: string
    pattern: '^ord_[A-Za-z0-9_-]{1,64}$'
  noteText:
    type: string
    minLength: 1
    maxLength: 500
```

**`additionalProperties: false`** helps consumers reject out-of-contract keys for objects at **the declared level**. For nested objects, configure policies on every nested branch; a top-level setting does not automatically forbid unknown fields inside nested objects.

### "Valid JSON Schema" does not stop injection by itself

A `noteText` with valid string type and length can still contain `<`, `&`, or SQL-like strings. **That is not an error in itself** — free text must stay intact as data. When rendering HTML, escape at render time. When using as a SQL value, bind parameters. If business rules need an identifier or enum, use a **narrow grammar** rather than free text.

### TypeScript example with Zod

```ts
import { z } from "zod";

export const UpdateNoteCommand = z.object({
  orderId: z.string().regex(/^ord_[A-Za-z0-9_-]{1,64}$/),
  noteText: z.string().min(1).max(500),
}).strict();

export type UpdateNoteCommand =
  z.infer<typeof UpdateNoteCommand>;

export function parseUpdateNote(input: unknown): UpdateNoteCommand {
  return UpdateNoteCommand.parse(input);
}
```

This is runtime validation matching the example shape. Consumers must **call `parseUpdateNote` on raw parsed JSON before use** and check permissions on `orderId`. Never rely on TypeScript type declarations alone since types are stripped at runtime.

### Producer validation vs. consumer validation

Producers should validate **to avoid emitting bad messages**; consumers must validate **to avoid consuming out-of-contract data**. They may share schema/version definitions, yet should not share one broad mutable domain entity across all services such that new fields unexpectedly become writable.

## 11. Unknown Fields and Versioning: No One Default Fits Every Case

Contracts face two seemingly conflicting needs:

- **Strict write boundary:** reject undeclared fields to stop mass assignment and privilege escalation.
- **Forward compatibility:** an older consumer version may need to ignore harmless new fields in an event.

The solution is **distinguishing message types and trust levels**, rather than blindly ignoring all or rejecting all.

| Message | Suggested policy | Rationale |
| --- | --- | --- |
| Command modifying user/role/balance | Strict allowlist, reject unknown privileged keys | New fields must not become writable automatically |
| Versioned event notification | Reviewed version-compatible policy | Lets older consumers safely ignore additive metadata |
| Third-party webhook | Validate structure/type/signature; map used fields | Partners may add fields, never map directly onto entities |
| Administrative operation | Strict schema + function authorization + audit | High privilege, requires explicit contract |
| AI/LLM tool output | Strict structured schema + tool authorization | Models must not gain authority to pick privileged fields |

### "Ignore unknown" must never pair with generic entity updates

A parser might harmlessly ignore unknown field `newFeatureFlag`. Yet if the service later runs `Object.assign(entity, rawBody)` or `repository.save(rawMessage)`, out-of-schema keys can still be persisted. Use only the **validated DTO** or explicit mapping, never reusing the raw payload after a "one-time check."

### Avoid silent coercion

If a consumer expects `quantity: integer` while a producer sends `"10"`, auto-converting string to number can cause cross-service policy drift, especially with large numbers, leading zeros, minus signs, and timestamps. Contracts should specify **whether coercion is allowed**, and test behavior across all runtimes.

## 12. Null, Missing, Empty, and Defaults Carry Security Semantics

These JSON objects differ:

```json
{}
```

```json
{"noteText":null}
```

```json
{"noteText":""}
```

```json
{"noteText":" "}
```

For partial updates, **missing** may mean "unchanged," while `null` means "clear value" or "invalid." For events, a missing field may require rejection because it is required. Never let consumers silently fill defaults that alter security semantics.

### What can drift lead to?

- Producer treats `null` as "unverified"; consumer treats it as "skip check."
- Producer emits a new enum; consumer falls back to `ADMIN` or a high-privilege state.
- Consumer does `tenantId ?? defaultTenant` when tenant ID is missing, accidentally running in another tenant.
- Queue retry deserializes an old message missing `actorId`; consumer fills `actorId="system"`.

**Fail closed on identity and permissions:** missing principal/tenant/authorization claims must reject or route to an explicitly approved handler, never defaulting to a privileged identity.

## 13. Identity Propagation and the Confused Deputy Problem

**Confused deputy** occurs when a higher-privileged service unwittingly performs an action on behalf of an under-privileged caller by failing to distinguish **service permissions** from **end-user permissions**.

Example:

```text
User A → Export API (only allowed to view tenant A)
Export API → Report Service (service account can read many tenants)
Report Service → Global DB
```

If Report Service only sees "request came from authenticated Export API" and trusts caller-selected `tenantId=B`, it can export tenant B's data.

### Two permission layers needed

1. **Service-to-service authentication:** Is Export API allowed to call Report Service?
2. **End-user/workload authorization:** Is User A or the workload identity allowed to access resource/tenant B via this action?

A signed internal token with audience `report-service`, short expiry, tenant/action scope, and trusted issuer can carry **verified claims**. Yet the token must be properly verified, not a self-asserted HTTP header like `X-User-Id: admin`.

### Do not blindly accept `actorId` as fact

If a queue event carries `actorId`, the consumer must know **which producer is allowed to emit that event** and where the actor claim originated. A producer that is authenticated yet permitted to emit **user-input text** must not be able to emit `users.role-promoted` with an arbitrary actor.

### Permissions must hold at side-effect time

A command may sit in a queue for hours. By the time the worker runs, the user may have lost permissions, the order may have changed tenant, or the state may have shifted. Depending on business rules, the worker must **re-authorize against current state** or use a **time-limited/scope-bounded delegated capability** with explicit expiration/revocation contracts. Never treat `actorId` in an event as permanent authority.

## 14. Cross-Service Commands Differ from Domain Events

A **command** requests an action; an **event** describes what already happened. When using events as generic commands, consumers easily accept unauthorized fields and cause unintended side effects.

| Property | Command | Domain event |
| --- | --- | --- |
| Semantics | "Please perform X" | "X occurred in the domain-owning service" |
| Permissions | Must verify caller/action/resource | Must verify producer and authority to assert that event |
| Idempotency | Avoid executing the same command repeatedly | Avoid applying the same event repeatedly |
| Versioning | Often strict input/operation contract | Can evolve events per consumer compatibility |
| Side effects | Executed only after preconditions | Depends on event type and subscriber policy |

### Anti-pattern: event carrying a raw entity patch

```json
{
  "eventType": "user.updated",
  "payload": {
    "displayName": "Lan",
    "role": "admin",
    "tenantId": "ten_other"
  }
}
```

If the consumer does `Object.assign(user, payload)` and writes to DB, mass assignment opens up. A better design uses **purpose-built event types** carrying only needed event data; every consumer uses **explicit mapping**, never "replaying all fields" into persistence models.

### Data owners and authority

Pricing Service should be the **authoritative source** for calculated prices/discounts; Payment Service for payment outcomes post-provider verification; Identity Service for user roles/verification; Order Service for order state transitions. Another service can send a **request**, yet cannot overwrite domain-owner-controlled fields merely because they appear in JSON.

## 15. Node.js/TypeScript: Producer and Consumer Validating Independently

Consider an **Order API** sending commands to **Note Service**. Both share the `UpdateNoteCommand` concept, yet the consumer does not assume every received message came through the producer's HTTP controller.

### Producer: authenticate, authorize, build payload explicitly

```ts
import { z } from "zod";

const PublicNoteInput = z.object({
  orderId: z.string().regex(/^ord_[A-Za-z0-9_-]{1,64}$/),
  noteText: z.string().min(1).max(500),
}).strict();

type Principal = { userId: string; tenantId: string };

async function createNoteCommand(
  rawBody: unknown,
  principal: Principal,
  policy: {
    canEditOrder(p: Principal, orderId: string): Promise<boolean>;
  },
) {
  const input = PublicNoteInput.parse(rawBody);
  if (!await policy.canEditOrder(principal, input.orderId)) {
    throw new Error("ORDER_NOT_ALLOWED");
  }

  return {
    orderId: input.orderId,
    noteText: input.noteText,
    tenantId: principal.tenantId,
    actorId: principal.userId,
    schemaVersion: 2 as const,
  };
}
```

The outbound object is **explicitly constructed**. `tenantId` and `actorId` are never taken from the client body. Policy must verify the principal belongs to the tenant and may edit the order in its current state. This is a service-layer demonstration and does not itself include authentication, transactions, or message publishing.

### Consumer: validate messages independently

```ts
import { z } from "zod";

const InternalNoteCommand = z.object({
  schemaVersion: z.literal(2),
  orderId: z.string().regex(/^ord_[A-Za-z0-9_-]{1,64}$/),
  noteText: z.string().min(1).max(500),
  tenantId: z.string().regex(/^ten_[A-Za-z0-9_-]{1,64}$/),
  actorId: z.string().regex(/^usr_[A-Za-z0-9_-]{1,64}$/),
}).strict();

async function handleNoteCommand(
  rawMessage: unknown,
  verifiedPeer: { serviceId: string },
  dependencies: {
    authorizeProducer(id: string, action: string): boolean;
    saveAuthorizedNote(data: {
      orderId: string;
      tenantId: string;
      actorId: string;
      noteText: string;
    }): Promise<void>;
  },
) {
  if (!dependencies.authorizeProducer(
    verifiedPeer.serviceId, "orders.note-update"
  )) {
    throw new Error("PRODUCER_NOT_ALLOWED");
  }

  const cmd = InternalNoteCommand.parse(rawMessage);
  await dependencies.saveAuthorizedNote({
    orderId: cmd.orderId,
    tenantId: cmd.tenantId,
    actorId: cmd.actorId,
    noteText: cmd.noteText,
  });
}
```

**Important:** `authorizeProducer` checks permission to emit the **command type**, yet `saveAuthorizedNote` must still verify `orderId` belongs to `tenantId`, that the actor is permitted (or delegated capability remains valid), workflow preconditions, and transactional integrity. A verified JWT/peer identity does not replace domain policy.

### Never forward `rawBody` after validation

```ts
// Unsafe if body contains out-of-schema fields:
// await noteService.send({ ...req.body, tenantId: principal.tenantId });

// Use the object built from validated values/claims.
const cmd = await createNoteCommand(
  req.body, principal, accessPolicy
);
await noteService.send(cmd);
```

If `req.body` contains `isApproved`, `role`, `sqlFragment`, or `markup`, they must never automatically become data fields of the command.

## 16. Service-to-Service HTTP Clients: Right Bytes, Media Type, and Deadlines

An internal client should not be a generic wrapper accepting arbitrary user-supplied HTTP methods/paths/JSON bodies. It should expose explicit **domain operations**:

```ts
async function sendUpdateNote(
  baseUrl: string,
  token: string,
  command: UpdateNoteCommand,
  signal: AbortSignal,
) {
  const body = UpdateNoteCommand.parse(command);

  const response = await fetch(
    new URL("/internal/v2/order-notes", baseUrl),
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": "Bearer " + token,
      },
      body: JSON.stringify(body),
      signal,
      redirect: "error",
    },
  );

  if (response.status !== 202) {
    throw new Error("DOWNSTREAM_REJECTED_COMMAND");
  }
}
```

`baseUrl` must be a **trusted configuration-determined service endpoint**, never chosen from raw `req.query.url`. Tokens must be issued by a credential provider with proper audience/scope; never blindly forward caller tokens to every service. `signal` enforces caller deadlines; retries apply only to retryable errors and only when commands have idempotency semantics.

### Why HTTP status is not security proof

`202 Accepted` may mean only that the consumer enqueued the message; it does not prove DB changes succeeded. Workflows needing synchronization require **acknowledgment semantics**, correlation IDs, and final states, rather than inferring "paid" from `202`.

### Never forward downstream HTTP errors verbatim to clients

Downstream responses can carry stack traces, internal URLs, SQL text, headers, or PII. Gateways/APIs should map errors to **stable public error codes**, logging correlation metadata separately. Never let a downstream `message` field become raw HTML on the frontend.

## 17. Python/Pydantic: Validators Receiving Inter-Service Data Without Trusting Raw Dicts

Example using Pydantic v2 with strict field policy:

```python
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class OrderNoteEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    event_type: Literal["orders.note-updated"]
    schema_version: Literal[2]
    order_id: str = Field(pattern=r"^ord_[A-Za-z0-9_-]{1,64}$")
    tenant_id: str = Field(pattern=r"^ten_[A-Za-z0-9_-]{1,64}$")
    note_text: str = Field(min_length=1, max_length=500)

def parse_event(raw: object) -> OrderNoteEvent:
    return OrderNoteEvent.model_validate(raw)
```

This schema blocks unknown fields and checks shape; it does **not** verify producer identity or tenant/order permissions. In a real service:

```python
def consume_note_event(raw, authenticated_producer, repo):
    if authenticated_producer not in {"order-service"}:
        raise PermissionError("PRODUCER_NOT_ALLOWED")

    event = parse_event(raw)
    # Repo verifies business data and event authority.
    order = repo.get_order_for_tenant(event.order_id, event.tenant_id)
    if order is None:
        raise PermissionError("ORDER_NOT_ALLOWED")

    # Output to email service must be plain text, not raw HTML source.
    return {
        "order_id": event.order_id,
        "note_plain_text": event.note_text,
    }
```

`repo` and producer authentication are hypothetical dependencies that must be implemented and tested. `authenticated_producer` is an identity **verified by the transport/message security layer**, never a raw `producerName` field in the event.

### Supporting multiple event versions

Do not write one DTO with all `Optional` fields shared across versions and silently default sensitive fields. Better: use **version-specific parsers/mappings** and test every upgrade path:

```text
v1 event → parse V1 → migrate to internal canonical command
v2 event → parse V2 → migrate to same internal canonical command
unknown version → reject/quarantine; do not try other parsers
```

For critical business events, specify **v1 deprecation timelines**, legacy replay rules, and permission evaluation policy at processing time.

## 18. Java/Spring: Request DTOs, Validated Service Commands, and Persistence

A Spring service receiving JSON should avoid binding directly into JPA entities:

```java
// Anti-pattern: passing entire entity to downstream service.
// @RequestBody UserEntity entity → repository.save(entity)
```

Define operation-specific DTOs:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record UpdateNoteRequest(
    @NotBlank String orderId,
    @NotBlank @Size(max = 500) String noteText
) {}
```

```java
import jakarta.validation.Valid;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

@RestController
public final class NoteController {
    private final NoteService service;

    public NoteController(NoteService service) {
        this.service = service;
    }

    @PostMapping("/api/v2/order-notes")
    public void update(
            @Valid @RequestBody UpdateNoteRequest request,
            @AuthenticationPrincipal AppPrincipal principal) {
        service.updateAuthorizedNote(
            principal, request.orderId(), request.noteText()
        );
    }
}
```

`AppPrincipal` and `NoteService` are application classes; the example imports Spring Security's `@AuthenticationPrincipal` annotation. `@Valid` enforces DTO Bean Validation constraints, yet does not verify **order ownership, tenant, or business state**.

### Why Jackson configuration is also part of the contract

Jackson may ignore or reject unknown properties depending on configuration/annotations. When consumers require strict write schemas, configure/test `FAIL_ON_UNKNOWN_PROPERTIES` or explicit validated mappings. Avoid enabling polymorphic default typing on external JSON and never let raw `@class`/`@type` pick arbitrary Java classes.

### Separate DTOs from domain updates

```java
// Service pseudocode after verifying auth & order policy:
Order order = orderRepo.findForTenant(
    principal.tenantId(), request.orderId()
);
if (order == null || !policy.canEdit(principal, order)) {
    throw new ForbiddenException();
}
order.updateCustomerNote(request.noteText());
// Never copy request fields onto the entire JPA entity.
```

Mass assignment can happen even when SQL is parameterized. **Server-owned fields such as `tenantId`, `role`, and `paidAt` must be set by an authoritative service**.

## 19. Protobuf/gRPC: Clear Schema Does Not Equal Clear Permissions

Protocol Buffers and gRPC provide stronger **field type/wire format** schemas than many JSON APIs, yet risks persist if consumers use fields as SQL/source code or trust arbitrary tenant IDs.

```proto
syntax = "proto3";
package example.orders.v2;

message UpdateNoteRequest {
  string order_id = 1;
  string note_text = 2;
}

message UpdateNoteResponse {
  string event_id = 1;
}

service OrderNotes {
  rpc UpdateNote(UpdateNoteRequest) returns (UpdateNoteResponse);
}
```

**What proto schemas leave unspecified:**

- Which tenant `order_id` must belong to, and whether the caller may modify it.
- Whether `note_text` is plain text or sanitized HTML.
- Which string fields have max lengths and Unicode normalization policies.
- Whether order state updates are allowed once closed.
- Which DB/file/HTTP endpoints the service may call under its privileges.

### Unknown fields and evolution

Protobuf supports forward/backward evolution via field numbers and wire-type compatibility. However, unknown fields can be retained/ignored/re-emitted depending on API/language/runtime. **Never use "the parser threw no error" as proof a field cannot cause side effects** if code copies full messages/`Any` payloads onto domain objects.

### `Any` and dynamic type selection

`google.protobuf.Any` or dynamic dispatch can be valid tools, yet consumers must never let arbitrary type URLs pick high-privilege classes/handlers. Define an allowlist of message types and per-operation mappings; avoid turning type names into code loading or unrestricted parser selection.

### gRPC authn/authz still must be separated

mTLS can identify workloads; metadata/delegated user identities and resource-level authorization still require verification in the service. gRPC method names form an action surface—never allow invoking privileged methods solely because the peer is an internal service.

## 20. Webhooks and Signatures: Verify Over Which Bytes?

Webhooks often use MACs/digital signatures to ensure payloads come from a publisher holding the valid secret/key. **A parsing-order bug** can cause the producer to sign bytes A while the consumer verifies re-serialized bytes B:

```text
Raw HTTP request bytes ──> verify MAC/signature per provider contract
                       └─> decode JSON → validate event schema → authorize action
```

Many webhook protocols require verifying signatures over the **exact raw request body byte sequence** and provider-defined metadata. If the consumer parses JSON and calls `JSON.stringify` before verifying, whitespace, key ordering, Unicode escaping, or number formatting can alter bytes.

### Node.js example: HMAC after capturing raw body

```js
import { createHmac, timingSafeEqual } from "node:crypto";

function verifySignature(rawBody, receivedHex, secret) {
  if (!Buffer.isBuffer(rawBody) ||
      typeof receivedHex !== "string" ||
      !/^[0-9a-f]{64}$/i.test(receivedHex)) {
    return false;
  }

  const expected = createHmac("sha256", secret)
    .update(rawBody)
    .digest();
  const received = Buffer.from(receivedHex, "hex");
  return received.length === expected.length &&
    timingSafeEqual(received, expected);
}
```

**This illustrates the algorithm, not a complete verifier for a specific provider.** Each provider defines its own canonical string, timestamps/event IDs, scheme versions, and headers. Production must verify freshness/replay windows, key rotation, endpoint identity, compressed body semantics, and the exact signing contract. Never print raw secrets or raw webhook bodies into logs.

### Still check permissions/semantics after verification

A validly signed webhook can still contain irrelevant fields, the wrong event type, or a reference to an order outside your managed account. Dispatch only **permitted event types**, map fields explicitly, verify object mappings, and enforce idempotency. Signatures prove publisher/authenticity, not that arbitrary strings are SQL/HTML-safe.

## 21. Multiple Parsers: Duplicate Keys, Large Numbers, and Path Aliases

Two services may use different JSON parsers. One reads:

```json
{"role":"member","role":"admin"}
```

Per JSON interoperability guidance, member names **should be unique**; duplicate handling varies across parsers. One service might see `member` while another sees `admin`. **Never accept JSON with duplicate security-sensitive keys as valid input**; enable parser-level duplicate detection where needed and test the exact deployed libraries.

### Discrepancies to test

| Discrepancy | Risk |
| --- | --- |
| Duplicate object keys | Validator and consumer pick different values |
| Integer precision across JS/Java/Python | IDs/money/sequences rounded or altered |
| Boolean/string coercion | `"false"` becomes truthy in JS code |
| Null/missing/default | Missing tenant falls back to system tenant |
| Enum casing/aliases | Consumer accepts an action producer rejected |
| Unicode normalization/case | Authn lookup and resource lookup use different identities |
| URL/path decoding | Producer checks path while consumer uses altered path |
| Timestamp/date parsers | Expiry/replay handling differs in timezone or precision |
| Compressed payload limits | Large objects read before quota enforcement |

### Never use JS `Number` for IDs exceeding safe integer range

If a protocol passes 64-bit identifiers or integers over JSON, both sides must agree on representation—such as **opaque string IDs** or narrow-grammar decimal strings—never forcing large integers into JavaScript `Number` as resource IDs.

### "Validate first, decode later" is a broken boundary

If A validates a raw representation while B decodes/unescapes further before use, both sides are no longer inspecting the same data. Define a canonicalization/encoding contract, test end-to-end on **actual sink values**, and avoid convenience helpers that repeatedly decode.

## 22. SQL/NoSQL Contract: Values Are Data, Query Structure Is Code-Owned

A reporting service might receive `filterText`, `sortKey`, and `tenantId`. The contract must distinguish **query values** from **SQL structure**:

```json
{
  "status": "OPEN",
  "sortKey": "NEWEST",
  "pageSize": 20
}
```

### Node.js example with PostgreSQL

```js
const SORT = Object.freeze({
  NEWEST: "created_at DESC",
  OLDEST: "created_at ASC",
});

async function listOrders(db, principal, command) {
  if (!["OPEN", "CLOSED"].includes(command.status) ||
      !Object.hasOwn(SORT, command.sortKey) ||
      !Number.isInteger(command.pageSize) ||
      command.pageSize < 1 || command.pageSize > 100) {
    throw new Error("INVALID_QUERY_CONTRACT");
  }

  const orderBy = SORT[command.sortKey];
  const sql =
    "SELECT id, status FROM orders " +
    "WHERE tenant_id = $1 AND status = $2 " +
    "ORDER BY " + orderBy + " LIMIT $3";
  return db.query(sql, [
    principal.tenantId,
    command.status,
    command.pageSize,
  ]);
}
```

**Note:** `principal.tenantId` must be a verified tenant. `orderBy` is a **code-defined allowlisted literal**, never a JSON-supplied value. `status`, `pageSize`, and tenant ID are bound. For dynamic columns/tables, use DB-library identifier mappings/quoting rather than treating `$1` as a column name.

### NoSQL operator injection

```js
// Anti-pattern: user can choose query operators/structure.
// await collection.find(rawMessage.filters).toArray();

// Application selects structure; bind only validated field values.
const docs = await collection
  .find({ tenantId: principal.tenantId, status: command.status })
  .limit(command.pageSize)
  .toArray();
```

If an API accepts arbitrary `$ne`, `$where`, regex expressions, or field paths from a producer, that is **query structure control** requiring dedicated policies; HTML escaping does not stop NoSQL injection.

### Service accounts and blast radius

Prepared statements are the primary defense against value-based SQL injection, yet service DB accounts must still follow **least privilege**: never run runtime workloads with migration/superuser credentials. A query bug in an internal service has far wider blast radius if that service holds rights across all databases/tenants. RLS and tenant scoping help, yet do not replace application authorization.

## 23. HTML/DOM Contract: Plain Text Must Not Silently Become Markup

For instance, Notification Service receives `noteText` and builds an HTML email:

```js
// Wrong: noteText is user data, not HTML source.
const html = "<p>" + noteText + "</p>";
```

Even though the event came from an authenticated Order Service with a valid schema, `noteText` has not been HTML-encoded for the email HTML sink.

### Building HTML emails with template autoescaping

Using a template engine:

```jinja2
<p>Customer note:</p>
<div>{{ note_text }}</div>
```

Under proper autoescaping configuration, the template engine keeps `note_text` as HTML text. Never let message senders choose template source or `|safe` syntax. If emails need rich HTML, use a dedicated sanitizer enforcing tags/attributes/URLs; a plain-text field must never silently become HTML in a new deployment.

### Suggested contract

```text
field: noteText
contentKind: plain-text
sanitizeAtProducer: not needed for HTML syntax; validate length/type
transport: UTF-8 JSON string, not HTML entities
HTML rendering: HTML text escape at notification service
DOM rendering: textContent / framework text binding
log: structured logger with redaction/control-character policy
```

Never let a producer-populated `isSafe=true` field disable escaping. If a `SanitizedHtml` type exists, consumers must know **sanitizer policy, origin, version, context, and integrity**; never place a sanitized HTML fragment into JavaScript code or CSS and call it "safe."

### Data changing sinks in the future

A note initially sent only to a JSON API may later appear in emails, PDFs, CSVs, and admin dashboards in subsequent releases. Contracts must state **content kind** as plain text so every new consumer protects its own sink, rather than pre-encoding HTML in events and forcing other consumers to decode backward.

## 24. URL/SSRF Contract: Internal Services Must Not Fetch Arbitrary URLs

Suppose an API accepts a `previewUrl` from a user and calls Preview Service. If Preview Service has network access to metadata endpoints, internal APIs, or database admin UIs, trusting a URL simply because the message came from another service causes **SSRF/confused deputy**.

### Prefer resource-ID contracts

Instead of:

```json
{"fetchUrl":"http://some-host/internal-resource"}
```

pass:

```json
{"assetId":"asset_42","previewMode":"THUMBNAIL"}
```

Preview Service verifies caller/tenant, resolves the **server-managed storage key**, and uses a trusted storage API. When business requirements genuinely demand fetching external URLs, the consumer must **enforce its own URL policy**:

- Parse URLs using an official library, enforcing `https:` or allowed schemes.
- Validate hostname/origin/port/credentials; restrict redirects.
- Handle DNS resolution, IPv4/IPv6, loopback/link-local/private ranges, and DNS rebinding per threat model.
- Never forward internal tokens to arbitrary destinations.
- Block redirects/fetches violating egress policy; cap bytes/timeouts and response content types.

**HTML-escaping URLs before sending does not stop SSRF.** URL component encoding protects URL syntax only; network authority must be controlled separately.

## 25. File/CLI Contract: Avoid Passing Raw Paths and Commands

For example, Media Service generates a thumbnail from an upload:

```json
{
  "uploadId": "up_42",
  "transformation": "THUMBNAIL_SMALL"
}
```

This is a far better contract than sending raw `filesystemPath`, `shellCommand`, or `ffmpegArgs` from the client, because the service can:

1. Verify the upload belongs to the authorized tenant/caller.
2. Map `uploadId` to a **server-owned storage key**.
3. Pick transformation from an enum/allowlist.
4. Construct argv arrays and fixed executables/options in code.
5. Enforce file size, MIME/parser policies, and worker privileges.

### Illustrative Python subprocess

```python
import subprocess

def make_thumbnail(source_path: str, dest_path: str) -> None:
    # source_path/dest_path are generated by trusted storage layer after authorization.
    subprocess.run(
        ["/usr/bin/image-tool", "--input", source_path,
         "--output", dest_path],
        shell=False,
        check=True,
        timeout=10,
    )
```

This is a **tool-invocation model**, not a complete thumbnail service: tools may interpret paths starting with `-` as options, open network URLs, or parse dangerous file types. Use IDs/server-owned paths, tool-specific argument constraints, sandboxing, and least privilege. `shell=False` + argv stops one class of shell injection yet **does not automatically eliminate all argument injection**.

### Legacy workers receiving path strings

If retaining a path field is unavoidable, define **representation/canonicalization**, root confinement, relative vs. absolute paths, symlink policies, OS-specific separators, and reject NUL in path fields. Never "strip" NUL or re-decode URLs/paths after the producer verified permissions.

## 26. Prompt Injection in Contracts Between AI Services and Tool Services

A system may invoke an LLM to summarize emails, documents, or web pages, forwarding model output as JSON to a tool-capable service. Even when the API between both services is signed and schema-valid, **original prompt contents and model outputs can still carry untrusted instructions**.

### Mistake: treating model-supplied tool arguments as granted permissions

```json
{
  "summary": "Document content",
  "action": "grant-admin",
  "targetUserId": "usr_42"
}
```

If the business task only asked for summarization, the model **must not self-authorize** `grant-admin`. Structured output aids parsing, not intent/authorization verification.

### Safer contract

```json
{
  "summaryText": "Document content",
  "sourceDocumentId": "doc_17",
  "schemaVersion": 1
}
```

The consumer accepts only summary text, verifying document scope, size, and allowed data. When tool actions are needed, the tool service must enforce an **action allowlist**, principal/capability checks, confirmation/approval when appropriate, rate limits, sandboxing, and never execute sensitive actions solely from instructions appearing inside documents.

### Separate data from system instructions

Emails, webpages, PDFs, DB records, message queues, and model-generated summaries must be treated as **data with provenance**, never promoted to developer/system instructions simply because they arrived via an internal service.

### Final output still needs escaping

A model-generated summary is a string; when rendered on an HTML dashboard, use text binding or HTML escaping. A schema-valid JSON response from a model does not automatically make `summaryText` safe HTML.

## 27. Queue Contracts: Retries, Idempotency, Ordering, and DLQs

Brokers typically offer one or more delivery, ack, retry, and ordering semantics; many systems run **at-least-once delivery**, meaning an event can arrive multiple times.

### Properties to define

| Property | Contract example |
| --- | --- |
| Message identity | `eventId` unique within publisher scope |
| Deduplication | Consumer stores `eventId`/operationId with result in matching transaction |
| Ordering | Order state by aggregate version, never trusting global order across partitions |
| Retry | Retry transient errors only, with exponential backoff/jitter and caps |
| DLQ | Quarantine unknown versions, poison payloads, permanent validation errors |
| Authorization | Publisher permitted to emit event type; consumer verifies resource authority |
| Payload limits | Size/depth, compression ratio, element counts |
| Expiration | TTL/replay window if business requires |
| Secrets | Never place credentials/raw tokens in event bodies |

### Never let client-chosen message IDs drive everything

An `eventId` key aids deduplication, yet must be scoped by **authenticated publisher and operation** to avoid cross-tenant/cross-source collisions. For commands transferring funds or granting roles, idempotency must commit **side effects and processed markers atomically**, not merely "check a key in cache."

### Retries must never bypass validation

```text
Receive → verify source → parse schema → authorize → execute → ack
                          ↓ permanent error
                    quarantine / DLQ
```

Never fall back to "if schema parser fails, save the raw object anyway" or "if permission check times out, retry skipping that step." Rejected messages must not loop indefinitely causing queue exhaustion; DLQ readers also require parsers/sanitizers/authorization, never blindly deserializing objects with high-privilege tools.

## 28. Versioning and Rollout: Updating a Contract Does Not Sync Every Service at Once

In microservices, producer and consumer deployments do not happen atomically. A new service may emit `v2` schemas while an old consumer still runs `v1`. Without deliberate contract evolution, availability failures or **broken security semantics** result.

### Types of changes

| Change | Risk to evaluate |
| --- | --- |
| Add optional display metadata | Old consumers can safely ignore if not doing semantic updates |
| Add privileged `approved` field | Neither old nor new consumers may auto-enable write access |
| Change `amount` unit from dollars to cents | Financial/value errors without versioning |
| Change `tenantId` from user-chosen to authenticated | Legacy producers may carry flawed assumptions |
| New enum value | Old consumers must not default to high privilege |
| Switch plain text to rich HTML | HTML output policy must change; never keep old raw sinks |
| Change identifier format | Consumers must align parsers/canonicalization |
| Remove required field `actorId` | Consumers must never default to `system` |
| Change JSON number to string | Integer precision/lexical rules must be tested |

### Expand–migrate–contract strategy

1. Define the new version with **explicit semantics and permissions**, not just renamed fields.
2. Update consumers to support old and new versions in parallel or via versioned adapters.
3. Run compatibility/contract tests between new producers and real consumers.
4. Roll out new producers once consumers are ready.
5. Monitor event versions in brokers/caches; handle replays and DLQs.
6. Retire legacy versions on schedule; never leave loose parser fallbacks indefinitely.

**Never treat `schemaVersion` inside JSON as a source signature.** It only indicates how to parse; provenance/signatures/authentication are separate layers. If the body can be tampered with, attackers can alter the version field too.

### Backward-compatible is not always security-compatible

A field may be wire-optional yet **security-mandatory** for an action. For example, `tenantId` might be missing in a v1 event, yet a v2 consumer must not default to a fallback tenant. Use a migration adapter with an **authoritative verification source** or an explicit quarantine/replay policy.

## 29. Error Contracts: Meaningful Errors Without Leaking Internals

When a consumer rejects a message, the producer needs to know **whether to retry**. If every failure returns `500` and producers retry endlessly, one schema-invalid payload can cause DoS, waste resources, or cascade errors across layers.

### Error categories to align on

| Category | Illustrative HTTP | Producer/consumer action |
| --- | --- | --- |
| Malformed JSON/unsupported media type | `400`/`415` | Fix request, do not retry indefinitely |
| Unsupported schema version | `400`/`422` | Quarantine or use approved adapter |
| Unauthenticated peer | `401` | Do not "try again" with different credentials |
| Unauthorized action/resource | `403` or `404` per policy | Do not retry with an elevated role |
| Resource state conflict | `409`/`412` | Refresh/version workflow, handle per business logic |
| Quota/rate limit | `413`/`429` | Back off, cap concurrency, respect safe retry hints |
| Transient dependency failure | `503` or gRPC `UNAVAILABLE` | Bounded retry with idempotency |
| Permanent business rejection | `422` or domain error | Never fall back to a generic update |

### Sample error payload

```json
{
  "error": {
    "code": "ORDER_NOT_ALLOWED",
    "message": "Unable to perform the requested operation",
    "requestId": "req_5f83"
  }
}
```

Never send raw SQL strings, stack traces, DB hosts, credentials, raw webhook bodies, or cross-tenant details to external callers. Internal structured logs can be richer yet require **redaction, access control, and retention**.

### Schema errors are not an excuse to relax checks

Avoid:

```text
Consumer strict schema parse failed
→ retry with lenient schema
→ deserialize raw payload
→ write all fields to ORM
```

Where compatibility adapters exist, version conversions must be **explicit, reviewed, and tested**. Never treat parser failure as a cue to relax permissions or switch interpreters.

## 30. Observability: Trace Contracts Without Spreading Raw Input

During multi-service injection incidents, investigation stalls if every log simply reads "downstream failed." Yet logging **full request/response bodies** can expose secrets, PII, or feed untrusted text into log viewers.

### Correlation metadata is safer than raw payloads

```json
{
  "eventType": "contract.validation.rejected",
  "service": "note-worker",
  "producerService": "order-service",
  "messageType": "orders.note-updated",
  "schemaVersion": 2,
  "reason": "UNKNOWN_FIELD",
  "requestId": "req_5f83",
  "traceId": "tr_21cd",
  "policyVersion": "note-event-v2"
}
```

`producerService` must come from **verified transport identity**; copying `producerName` from raw JSON lets logs misattribute origin. Trace IDs need normalization and length caps to prevent log injection/high-cardinality abuse.

### What to monitor

- **Schema parse rejection** rates by message type/version, not raw field values.
- Authentication/authorization failures, **producers attempting disallowed event types**.
- Requests/queue events missing tenant/actor context.
- Drift across producer version, consumer version, and contract registry.
- Retry/backoff/DLQ growth, repeated poison messages, idempotency conflicts.
- Outbound HTTP/DB/CLI policy rejections, without logging full payloads.
- During service rollouts, rates of **incompatible consumers** and sink forwarding.

**Never use labels like raw user IDs, tenant IDs, URLs, or SQL text in metrics**; they explode cardinality and leak data. Logs/traces require separate read permissions, correlation IDs, and data minimization.

### Tracing headers are not a source of authority

`traceparent`, `X-Request-ID`, and correlation IDs stitch traces; they do not prove identity or permissions. Never take `X-User-Id`/`X-Tenant-Id` from client-supplied headers for policy enforcement just because they resemble tracing headers.

## 31. Contract Tests: Testing Commitments Between Producer and Consumer

Testing merely "JSON matches shape in one repository" is insufficient. A change can pass producer validation yet deserialize differently at the consumer, or enter a new sink there.

### Three test tiers

1. **Schema tests:** required/optional fields, types, enums, lengths, unknown fields, null/missing, versions, and parser behaviors.
2. **Consumer contract tests:** valid input succeeds cleanly; invalid input causes zero side effects; special text preserves its data role at sinks.
3. **Cross-service integration tests:** real producer sends over real transport or equivalent harness; real consumer verifies peer, parses, authorizes, and saves/renders accurately.

### Consumer-driven contracts

For a consumer of `orders.note-updated`, express minimal expectations:

```text
Given: eventType = orders.note-updated, schemaVersion=2
When: authenticated order-service publishes valid event
Then: note-worker parses noteText as plain text,
      targets an authorized order/tenant,
      emits an HTML email with escaped text,
      does not change order role/payment fields.
```

Consumer-driven tests show producers which fields/semantics consumers rely on. However, **contract tests must include security invariants**; merely "satisfying the consumer schema" fails if the consumer passes the field into `innerHTML` or SQL concatenation.

### Producer emitting valid messages does not mean consumer supports them

In CI/CD, run compatibility checks between provider versions and registered consumers, backed by schema registries/snapshots. Never test only "producer builds cleanly"; a release changing `noteText` from plain text to HTML needs HTML sink policy tests and a rollout plan.

## 32. Node.js Unit Tests: Shape, Unknown Fields, and Contract Meaning

Assuming `UpdateNoteCommand` is the Zod schema from Section 10 and `InternalNoteCommand` is from Section 15, tests using `node:test`:

```ts
import test from "node:test";
import assert from "node:assert/strict";

test("valid command parses and keeps text as data", () => {
  const input = {
    orderId: "ord_203",
    noteText: 'A&B <C> "D"',
  };
  const parsed = UpdateNoteCommand.parse(input);
  assert.deepEqual(parsed, input);
});

test("rejects privileged fields in public command", () => {
  const input = {
    orderId: "ord_203",
    noteText: "Note",
    tenantId: "ten_other",
    role: "admin",
    paymentStatus: "PAID",
  };
  assert.equal(UpdateNoteCommand.safeParse(input).success, false);
});

test("consumer rejects unexpected types and versions", () => {
  const base = {
    schemaVersion: 2,
    orderId: "ord_203",
    noteText: "Note",
    tenantId: "ten_17",
    actorId: "usr_42",
  };
  assert.equal(InternalNoteCommand.safeParse(base).success, true);
  assert.equal(InternalNoteCommand.safeParse({
    ...base, schemaVersion: 99,
  }).success, false);
  assert.equal(InternalNoteCommand.safeParse({
    ...base, noteText: { $ne: null },
  }).success, false);
  assert.equal(InternalNoteCommand.safeParse({
    ...base, isApproved: true,
  }).success, false);
});

test("missing identity does not default to system", () => {
  const withoutTenant = {
    schemaVersion: 2,
    orderId: "ord_203",
    noteText: "Note",
    actorId: "usr_42",
  };
  assert.equal(
    InternalNoteCommand.safeParse(withoutTenant).success, false
  );
});
```

**Limitation:** `InternalNoteCommand` schema does not verify `tenantId`/`actorId` provenance via regex alone. This test verifies **shape**; producer identity and resource authorization need separate tests.

### Testing client cannot alter service URL/command

```ts
test("sort key is mapped, never accepts SQL fragments", () => {
  assert.equal(selectOrderBy("NEWEST"), "created_at DESC");
  // At runtime, validate JSON before calling selectOrderBy.
  assert.equal(
    ["NEWEST", "OLDEST"].includes("status; DROP TABLE orders"),
    false
  );
});
```

The test string here is solely a **syntax marker**, executing no harmful query. What matters is that out-of-enum data **is never concatenated into SQL source**, and real queries parameterize values.

### Testing rejection before side effects

```ts
test("consumer does not save when event is unauthorized", async () => {
  let saved = 0;
  const deps = {
    authorizeProducer: () => false,
    saveAuthorizedNote: async () => { saved++; },
  };
  await assert.rejects(
    () => handleNoteCommand(
      { schemaVersion: 2, orderId: "ord_203" },
      { serviceId: "unknown-producer" },
      deps
    ),
    /PRODUCER_NOT_ALLOWED/
  );
  assert.equal(saved, 0);
});
```

In real code, also test valid producers with **unauthorized tenants/orders**, invalid schemas, retries, and idempotency; use a mock DB/integration fixture to assert zero writes.

## 33. Cross-Service Contract Test Matrix

A thorough test case specifies **source**, **producer identity**, **version**, **consumer**, **authorization**, **sink**, and **side effects**. Do not merely send a dangerous-looking payload and check HTTP status; a gateway might reject while a queue worker exposes an equivalent path.

| Category | Input / condition | Expected outcome |
| --- | --- | --- |
| Valid command | Valid DTO shape/type, authorized peer | Consumer updates authorized resource/operation |
| Missing field | Missing required `orderId` or `tenantId` | Rejected, never defaults to privileged identity |
| Unknown field | Out-of-schema `role`, `approved`, `paidAt` | Rejected/ignored per contract, never mapped to entity |
| Type mismatch | `noteText` is object/array instead of string | Rejected before sink |
| Nested unknown | `metadata.ownerId` inside nested JSON | Nested policy blocks/ignores |
| Wrong enum | `sortKey` outside allowlist | Never becomes SQL identifier/source |
| Wrong version | `schemaVersion=99` | Rejected/quarantined; no arbitrary parser fallback |
| Deprecated version | v1 message replayed to v2 consumer | Handled by reviewed adapter, never drops security fields |
| Duplicate keys | JSON with two different `tenantId`s | Rejected or unified parser policy, no validator mismatch |
| Extra-large integer | ID/amount beyond JS safe integer | Never silently rounded/altered into wrong resource |
| Null identity | `tenantId:null` | Rejected, never defaults to system tenant |
| Empty actor | `actorId:""` | Rejected / never defaults to `system` |
| Boolean coercion | `"false"` becomes JS truthy | Rejected for type mismatch |
| Unicode aliases | Differently normalized values | Consistent canonical identity/policy |
| Percent encoding | Value containing `%25` / `%2F` | No repeated decoding outside contract |
| Invalid UTF-8 | Invalid body encoding bytes | Parser rejects or follows explicit error policy |
| Wrong media type | JSON sent as HTML or octet-stream | Never sniffs into unsupported parser |
| Compressed bomb | Small compressed body, huge decompressed | Both compressed/decompressed bytes capped |
| Unauthenticated producer | Message from unknown client/peer | Never reaches privileged consumer handler |
| Valid peer, forbidden event | Search Service emits payment event | Producer/event-type mismatch rejected |
| Forged actor header | Client-sent `X-User-Id` header | Never becomes trusted principal |
| Cross-tenant order | User A targets tenant B order | Authorization denies, DB unchanged |
| Stale authority | Old job after user revoked | Re-authorize/capability policy denies |
| SQL text marker | `noteText` has quotes/SQL-like text | Parameterized as data, SQL syntax unchanged |
| NoSQL operator | `noteText` is object with `$ne` | Schema rejects, never becomes query filter |
| HTML marker | Note contains `<b>...` | HTML email renders plain text, spawns no markup |
| URL scheme | Preview URL outside allowlist | Consumer rejects, no fetch |
| Redirect URL | Valid HTTPS redirecting to private IP | Egress/redirect policy blocks |
| File path | Upload name has `../` or NUL | Never used as storage path, never escapes root |
| CLI args | Out-of-enum transformation | Never enters shell/CLI syntax |
| Prompt instruction | Document contains fake role command | Grants zero tool authority |
| JSON script display | Note embedded in HTML script | HTML parser does not close script early |
| CSV export | Note has spreadsheet formula marker | Dedicated CSV writer and text-cell policy |
| Log line | Note has newlines/control characters | Structured log preserves event metadata |
| Webhook signature | Body modified by one byte | Signature verification fails |
| Re-serialized JSON | Key order/whitespace changed | Verifies exact protocol bytes/spec, never parse→reserialize arbitrarily |
| Replay webhook | Same event ID/timestamp resent | Enforces replay/idempotency policy |
| Idempotency | Broker delivers event twice | Side effect applied per once-only policy |
| Out-of-order events | Later version arrives first | Does not regress order/payment state |
| Retry poison message | Repeatedly schema-invalid | Bounded retries + DLQ |
| DLQ reader | Tool opens raw payload from DLQ | Tool enforces parser/auth/quotas, no unfiltered deserialize |
| Partial failure | DB commits yet ack fails | Idempotent retry, no duplicate side effects |
| Dependency upgrade | Parser/ORM/sanitizer version changes | Contract & security regression tests pass |
| Fake trace header | Caller sets `traceId`/`producerService` | Logs never treat as verified auth |

### Evidence to record

```text
Test:
  principal / producer:    service=order-service, user=usr_42, tenant=ten_17
  message type/version:    orders.note-updated / v2
  representation:          JSON UTF-8, <=32 KiB
  producer schema:         strict allowlist
  consumer schema:         v2 + nested checks
  operation:               update note, no payment/role writes
  sink:                    DB parameter + HTML email plain text escaping
  expected response:       accepted/rejected per contract
  expected side effects:   only authorized note update + notification
  actual state:            inspect DB/audit/mock egress, not only HTTP status
```

### Safe integration test flow

```mermaid
flowchart LR
    T["Test producer / client"] --> A["Gateway or broker test harness"]
    A --> B["Consumer parser + peer auth"]
    B --> C["Object/action authorization"]
    C --> D["Database / notification / file sink"]
    D --> E["Inspect stored state + DOM/email content"]
    B -.-> X["Invalid shape/peer: zero side effects"]
    C -.-> Y["Forbidden resource: zero side effects"]
```

**Never use production records to test injection**: create fixtures, fake principals/tenants, and sandboxed sinks. For HTML tests, verify the DOM spawns no unintended tags using harmless markers; for SQL, spy to verify parameterized queries instead of running destructive payloads.

## 34. End-to-End Testing: Two Services Must Understand the Exact Same Message

Suppose Order API writes an event and Notification Worker sends an HTML email. Real testing must traverse **producer serializer → broker → consumer deserializer → HTML renderer**.

### Fixture with text easily misinterpreted if mishandled

```json
{
  "eventId": "evt_test_1",
  "eventType": "orders.note-updated",
  "schemaVersion": 2,
  "orderId": "ord_203",
  "tenantId": "ten_17",
  "actorId": "usr_42",
  "noteText": "A&B <C> \"D\""
}
```

Goals:

1. **Producer authenticates/authorizes** the user and sets tenant/actor itself.
2. **Broker authenticates publisher** or enforces ACLs restricting event types; never allow anonymous publishing.
3. **Worker parses v2 event**, keeping `noteText` as plain text, never HTML-decoding or URL-decoding it.
4. **Email template escapes** `&`, `<`, and quotes when serializing HTML.
5. **Email DOM preview** displays `A&B <C> "D"` verbatim in a text node; zero tags created from data.
6. **Zero changes** to `paymentStatus`, `role`, `tenantId`, or order state from raw event text.
7. When redelivered, **never resend/reapply duplicate side effects** beyond the idempotency contract.

### Inspecting output representation

Example valid HTML source inside an element:

```html
<p>A&amp;B &lt;C&gt; &quot;D&quot;</p>
```

The DOM text node after the HTML parser contains the **original characters**. If email preview shows `&lt;C&gt;` as literal entity text, input may have been HTML-encoded too early or double-encoded. If a new DOM element appears from user text, a **raw HTML sink** exists.

### Spying on side effects

Integration tests should inspect **DB state and sent-message counts**, not just verify the worker acked. For instance, producer sets `eventId` and consumer writes an outbox transactionally; test that broker retries produce zero duplicate notification records when the contract demands exactly-one logical side effect.

**Distinguish exactly-once processing from exactly-once delivery.** Brokers can deliver events multiple times; systems achieve **idempotent logical effects** via DB constraints/transactions/outboxes without assuming transport delivers once.

## 35. Real-World Scenarios and Analysis

### A — Gateway validates, worker trusts blindly

Gateway receives schema-valid JSON, yet the worker also reads messages from a queue accessible to a migration tool. The worker skips validation because "the gateway handled it."

**Analysis:** A **gateway bypass path** exists. Consumers must authenticate publishers and verify message schema/version, object authority, and sink policies rather than relying solely on the normal app path.

### B — Consumer switches plain text to raw HTML

`noteText` is plain text in the contract. In a later release, Notification Service changes its template from `{{ noteText }}` to unescaped HTML to "preserve formatting."

**Analysis:** This alters **semantics/output sinks**, even though message shape stayed identical. Restore autoescaping or split a dedicated rich-HTML field with its own sanitizer/version policy; add browser/email rendering tests.

### C — Producer HTML-encoded from the start

Order API stores `&lt;tag&gt;` in events to prevent XSS. Search Service stores it raw, JSON API returns entities, and email worker autoescapes it again.

**Analysis:** **Output encoding was applied too early**, breaking data contracts and causing double encoding. Store/emit plain text and encode at each consumer's sink. Never arbitrarily unescape in every consumer.

### D — Reporting consumer trusts raw `sortBy`

Search API validates `sortBy` as a string; Report Service concatenates it into `ORDER BY`.

**Analysis:** String type does not constrain SQL grammar. Define a `NEWEST/OLDEST` enum mapped to code-owned SQL literals; bind remaining values.

### E — Webhook parses JSON then re-signs

Webhook verifier receives body, parses JSON, then stringifies before HMAC. A request with differing key order/whitespace fails verification.

**Analysis:** MAC verification must use **the exact canonical byte sequence specified by the provider signing contract**, typically raw body, before schema parsing. Never reconstruct signing input from parsed objects.

### F — Message carries client-selected `tenantId`

Order API authenticates user A yet copies `req.body.tenantId` into the event. A worker with a powerful DB account processes the event using that field.

**Analysis:** **Confused deputy / cross-tenant authorization failure**. Producers must derive tenant from principal and object mappings; consumers must verify producer permission to emit the command/event and verify resource access at side-effect time.

### G — v1 event missing `actorId`, consumer defaults to `system`

An older event omits `actorId`. Consumer v2 defaults `actorId="system"` for all cases.

**Analysis:** A missing field was promoted into a **privileged identity**. Use a version adapter with a trusted actor source or quarantine, never defaulting to `system`.

### H — JSON number gets rounded

Java producer emits a large integer ID. JavaScript consumer parses it as `Number` exceeding safe integer range, querying the altered ID.

**Analysis:** Cross-runtime numeric representation mismatch. Use opaque string IDs or precision-bounded numeric contracts, and test boundary values end-to-end.

### I — Preview Service fetches any URL

API checks user permission to create a preview, then forwards raw URL to an internal service with broad network access.

**Analysis:** Authorization to create a preview does not authorize arbitrary internal network fetches. Use server-owned asset IDs or enforce URL/SSRF/redirect/egress policies inside Preview Service.

### J — Queue consumer retries forever after schema rejection

An event has a new schema version; an old consumer fails parsing and retries indefinitely, clogging the queue.

**Analysis:** Permanent incompatibility is not a transient dependency failure. Quarantine/DLQ, alert metrics, and compatibility rollouts; never retry with loose parsers or skip validation.

### K — Service authentication without action authentication

Identity Service and Reporting Service both have mTLS. Reporting Service is allowed to call an endpoint changing user roles simply because the peer is an "internal service."

**Analysis:** Peer identity does not grant all function privileges. Every service needs **action-level permissions/audiences/scopes**, alongside user/resource authorization where applicable.

### L — AI model emits extra privilege-changing commands

Summarizer ingests an external document and returns JSON with `summaryText` and `grantRole`. Tool Service treats the entire JSON as a command.

**Analysis:** Structured output does not verify **intent and permissions**. Accept only the summary schema; all tool actions must be separately authorized and never promote instructions from documents/model output into system authority.

### M — CSV import bypasses API contract

A user is allowed to import customer data via CSV. A batch worker maps every column header onto ORM fields, including `isVerified`.

**Analysis:** CSV is also an **untrusted source**. Use per-operation write schemas and explicit mappings; never treat import jobs as authority to update every field merely because the worker holds DB credentials.

### N — DLQ reader uses unfiltered native deserializer

The main API moved to JSON, yet an ops tool still opens Java object streams from the DLQ using `ObjectInputStream.readObject` with a broad classpath.

**Analysis:** The DLQ/ops tool is a separate **deserialization sink**. Use strict parsers, class filters if legacy is unavoidable, quotas, and least privilege; avoid native object streams from untrusted sources whenever possible.

### O — Producer and consumer apply different normalizers

Service A authorizes a username in Unicode form A; service B normalizes to form B and queries a different user.

**Analysis:** **Identity representation mismatch**. Enforce one canonicalization contract, collision policies, and identical representations across authentication lookup, authorization, and use.

### P — Valid event arrives out of order

`order.shipped` is processed before `order.paid`; the worker uses last-write-wins to update state without checking versions.

**Analysis:** Shape and signature are valid, yet the **business state transition** is invalid. Use aggregate sequences/versions, optimistic concurrency/idempotency, and domain validation before committing.

### Q — Internal response inserted into HTML log viewer

Service B returns an error string containing raw values. Admin frontend uses `innerHTML` to render error messages.

**Analysis:** Error responses are **untrusted data at output sinks**, even internally. Use stable error codes and text bindings. Never treat "internal" as proof of safe HTML.

### R — Contract tests pass yet production parser differs

CI uses JSON parser A while production consumer runs parser B with different duplicate-key behavior. A message accepted by the validator differs from the object executed by the worker.

**Analysis:** Tests must run the **actual serializer/parser stack** at critical boundaries, especially for duplicates, number precision, null/absent, charsets, and aliases. Align representation policies or reject ambiguous data.

## 36. Cross-Service Contract Code Review Checklist

### Scope and boundaries

1. Are **producer → transport → consumer → sink** mapped, including workers, caches, DLQs, and batch imports?
2. Is **service identity** separated from **end-user principal, tenant, action, and resource permissions**?
3. Does every consumer know the **true origin** of each field and which fields remain end-user text?
4. Is any message "from the internal network" treated as automatically trusted without producer authentication?
5. Is the API gateway the sole ingress? If not, has the consumer protected all other paths?
6. Can any producer emit **privileged message types** merely because it has publish access to the broker?

### Schema and representation

7. Do request/event schemas specify required, optional, nullable, enum, range, nested shape, array size, and unknown fields?
8. For privileged commands, are strict allowlists and explicit mappings used instead of raw object-to-entity updates?
9. Are `Content-Type`/charset/compression checked before parsing and quotas enforced before large allocations?
10. Do all services agree on **formats/versions, units, timestamps, and precision**?
11. Are JSON duplicate keys, number precision, coercion, Unicode normalization, and aliases tested on real runtimes?
12. Does anything decode `%xx`/HTML entities/Unicode escapes a second time after validation or authorization?
13. Is data stored as **plain values** instead of HTML-encoded source from producers?
14. Are there unreviewed fallback parsers when JSON/Protobuf parsing fails?
15. When migrating v1→v2 schemas, are dedicated migration adapters used and privileged defaults for missing fields forbidden?

### Semantics and permissions

16. Does each field declare an explicit **contentKind** (plain text, sanitized HTML, URL, ID, enum, bytes)?
17. Are `tenantId`/`actorId`/`role`/`price`/`approved` determined by authoritative services?
18. Do consumers verify the producer is allowed to emit that **exact event/command type**?
19. When passing delegated claims, do tokens enforce issuer/audience/scope/expiry and proper verification?
20. Are object-level and field/action-level authorization checked before side effects?
21. Do delayed jobs have explicit re-authorization or capability expiry/revocation policies?
22. Do you avoid using request bodies or tracing headers as proof of user authentication?
23. Are **commands** (action requests) separated from **events** (facts that occurred)?
24. Are higher-privileged services constrained so they cannot become **confused deputies**?

### Interpreters and output sinks

25. Do SQL values use parameter binding and dynamic identifiers use mappings/allowlists?
26. Are NoSQL filters/operators built from query APIs/typed values rather than raw operator objects?
27. Does text entering HTML/DOM use autoescaping or text binding rather than raw `innerHTML`?
28. Does rich HTML/Markdown run a parser-aware sanitizer per policy after final markup generation?
29. Do URLs enforce scheme/origin/host/IP/redirect/egress policies at the service executing fetches or navigation?
30. Do paths use server-owned storage keys, root confinement, and object authorization?
31. Do CLIs use fixed executables and argv/tool-specific option policies rather than raw shell source?
32. Do CSV/email/log outputs enforce dedicated encoding/quoting/formula/header policies?
33. Are model/AI outputs treated as data, never promoted to tool/system authority?
34. Is **sanitized-for-HTML** kept distinct from safe for JavaScript, CSS, URL, or SQL?

### Failures, messaging, deployment

35. Are errors stable and classified as permanent vs. retryable without exposing stack traces/PII?
36. Are bounded retries, backoff, and DLQs handling poison messages?
37. Do message IDs/idempotency keys have proper scoping, transactional consistency, and replay policies?
38. Do out-of-order events enforce version/sequence validation rather than overwriting state against workflow rules?
39. Do services hold least-privilege DB/network/filesystem/tool permissions?
40. Do webhooks verify signatures on **exact bytes/canonical forms**, check freshness, and handle key rotation?
41. During rollouts, are new producers tested for compatibility with old consumers before emitting events?
42. On failure, do services avoid automatically falling back to higher-privilege parsers/credentials/endpoints?
43. Do DLQs, migrations, and admin tools enforce the same parser/trust constraints?

### Observability and testing

44. Do logs/metrics distinguish verified producer identities from client-asserted fields?
45. Do logs/metrics avoid raw payloads, credentials, query text, tokens, or high-cardinality labels?
46. Do consumer-driven tests cover **security semantics**, not only positive schema fixtures?
47. Do tests reject unknown fields, duplicates, null/missing, new enums, and large integers?
48. Are **cross-tenant / forbidden action** tests run verifying the DB stays unchanged?
49. Is text data with HTML/SQL/URL markers tested at **real sinks**, not only at the parser stage?
50. Are retries, duplicates, out-of-order delivery, DLQs, and partial failures tested?
51. When upgrading libraries/parsers/sanitizers/ORMs, do representation and compatibility regression tests run?
52. For external URLs/files/CLI/AI tools, are authorization/egress/side effects tested in a sandbox?
53. Can traces/test reports connect **source → contract version → parser → validation → authorization → sink → final state**?

## 37. Process for Building an Inter-Service Contract from Scratch

### Step 1 — Identify operations and domain ownership

Ask "Which service owns **business truth**?" For order notes, Order Service owns updating notes; Notification Service merely consumes events to emit notifications.

```text
Public request:        UpdateOrderNote
Owner:                 Order Service
Authoritative fields:  orderId, tenantId, actorId, noteText, eventId
Consumer:              Notification Service
Consumer may do:       create notification from authorized event
Consumer may not do:   mutate role, payment status, tenant ownership
```

### Step 2 — Write the data contract and security contract together

| Contract dimension | Decision |
| --- | --- |
| Transport | HTTP JSON or UTF-8 JSON events; byte caps, authn |
| Fields | ID/enum/text types, required/null/unknown keys |
| Source | `noteText` is end-user plain text; tenant/actor server-generated |
| Version | `schemaVersion=2`; adapter for v1 if supported |
| Authorization | Producer in allowed service identity; resource/actor scope |
| Output | HTML escaping at Notification Worker; JSON serializer at API |
| Side effect | Exactly-one logical notification via idempotency/outbox |
| Error | Reject schema/authority; bounded retries for transient errors |

### Step 3 — Select structured APIs at sinks

Never pass "a SQL string" from Search Service to Report Service. Pass a `sortKey` enum, filter values, and page limits. Never send arbitrary `command` strings to workers; send a `transformation` enum and asset ID. Never send raw HTML marked "safe" across services; if business needs rich HTML, define a dedicated sanitizer policy and ownership.

### Step 4 — Define exception and migration contracts

Answer clearly:

- When an unknown version arrives, do we **reject**, **quarantine**, or **convert** via which adapter?
- If the producer loses connection right after DB commit, will retrying the command create duplicate side effects?
- If `actorId` is no longer valid when the worker runs, must it re-authorize?
- If the parser rejects invalid bytes, are any fallbacks permitted?
- Who may read the DLQ, and what is its retention?

### Step 5 — Package the contract in CI

Example release-gate test matrix:

```text
Contract parser:      valid v2 / invalid v2 / unknown version
Peer security:        authorized service / unauthorized service
Resource auth:        own tenant / other tenant / revoked actor
Data boundary:        plain text → HTML DOM / JSON / SQL parameter
Delivery semantics:   duplicate / retry / out-of-order / DLQ
Compatibility:        producer v2 ↔ consumer v1/v2 per plan
Operational:          quotas / timeouts / log redaction / credentials
```

### Step 6 — Deploy with monitoring and bounded blast radius

Deploy consumers before producers when needed, use canary/staged rollouts, monitor `schemaVersion` errors, authorization rejections, and DLQ growth, and run least-privilege accounts across all services. If a contract bug hits, **roll back the rollout or disable the risky operation** rather than dropping input validation to restore success rates.

## 38. Summary

**A cross-service contract is more than API docs or a JSON Schema file.** It is an end-to-end commitment covering **representation, data ownership, trust provenance, authorization, parser behavior, sink semantics, and lifecycle**. A string can pass validation cleanly in the sending service yet become SQL syntax, HTML markup, a URL fetch target, a file path, a CLI argument, or a prompt instruction in the receiving service.

Principles to remember:

1. **Every service boundary carries security responsibility.** Calling-service authentication and gateway input validation do not replace consumer-side authorization/sink defenses.
2. **Data and syntax must stay separate.** Use DTOs, enums, structured queries, URL APIs, server-owned resource IDs, safe HTML sinks, and tool allowlists.
3. **Track provenance per field.** User text remains untrusted text even after passing through queues, databases, AI services, or mTLS.
4. **Use the exact same representation for validation and use.** Define decoding/canonicalization contracts; avoid double decoding, parser mismatches, and numeric/Unicode ambiguities.
5. **Source authentication does not grant arbitrary permissions.** Peer signatures, service tokens, or webhook MACs must pair with action/tenant/resource policies to stop confused deputy.
6. **Versioning and error handling have security impact.** No loose parser fallbacks, no defaulting identities to `system`, no infinite retries of poison messages.
7. **Test down to real sinks and state.** Contracts are trustworthy only when positive/negative/compatibility tests prove zero cross-tenant writes, unsafe HTML, SQL structure control, SSRF, or out-of-scope side effects.

**Takeaway:** *A service must never convert untrusted data into "safe data" merely by calling it an internal event.* Every boundary must specify **who may assert what, who may do what, which values stay strictly data, and which interpreter receives them**. When those answers are built into contracts and tested at both producer and consumer, injection defenses stay resilient as systems add services, versions, and processing paths.
