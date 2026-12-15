# Do Not Store Raw Data Indefinitely — Controlling Size, Retention, and Reuse of Untrusted Data

> **Chapter:** Input and output relationship  
> **Lesson:** Do not store raw data indefinitely  
> **Scope:** Application Security — Injection Prevention  
> **Focus:** Raw data from users, APIs, webhooks, logs, files, or external systems must be ingested, retained, forwarded, and deleted under clear **resource limits, purpose, retention period, and trust boundaries**; storing data in a database does not make it trustworthy.

## Learning Objectives

After completing this lesson, you can:

1. Explain "raw data" in API/web systems and why **not storing indefinitely** covers **size**, **copy count**, and **retention duration**.
2. Distinguish raw data, parsed data, validated data, business records, truncated/summarized data, and audit information.
3. Identify risks of **resource exhaustion**, **stored/second-order injection**, **log forging**, sensitive data leakage, analytics manipulation, and long-term storage costs.
4. Design **size caps, field limits, per-tenant quotas, retention/TTL, cleanup, deletion, legal holds**, and policies against storing unnecessary secrets.
5. Understand why data in a DB, cache, object store, or audit log **does not automatically become safe to pass into HTML, SQL, shell, CSV, templates, or AI tools**.
6. Know when raw copies must be kept for signature verification/investigation and how to isolate them from business data or ordinary display interfaces.
7. Apply bounded ingestion architectures with streaming, backpressure, atomic state transitions, outbox/queues, and auditable cleanup.
8. Write illustrative examples in Node.js, Python, and SQL along with policies for logs, object storage, webhooks, or AI prompts.
9. Test over-quota requests, concurrent uploads, retention jobs, deleted data, and stored data reused across different output contexts.

## 1. What Does "Do Not Store Raw Data Indefinitely" Mean?

**Raw data** is data still carrying the original content supplied by a source, before or without being converted into a verified business representation. Examples:

- HTTP request body contents, query parameters, form fields.
- JSON strings, JSON objects, XML documents, webhook payloads.
- Comments, Markdown, rich text, filenames, prompts, search queries.
- Uploads, compressed archives, attachments, or document extraction results.
- Raw application logs, error stacks, HTTP headers, callback URLs.
- Third-party API responses, queue messages, or AI tool outputs.

"Do not store indefinitely" is not merely about putting a character limit on a `TEXT` column. It requires controlling at least three dimensions:

| Limit dimension | Design question | Illustrative example |
| --- | --- | --- |
| **Per-item size** | How large may each request/value/object be? | JSON body ≤ 64 KiB |
| **Total volume** | How many items or bytes may a user/tenant/service hold? | Max 5,000 records/tenant |
| **Retention duration** | Until when and for what purpose is the raw copy kept? | Quarantine payload deleted after 7 days |

These numbers are **product examples**, not universal security thresholds. They must be determined from data classification, business requirements, service agreements, and resource budgets.

**Principle:** Keep raw content only when genuinely needed, with **measurable limits and lifetimes**; if metadata, parsed data, or aggregated info suffices, do not store full payloads indefinitely.

## 2. Why Is This a Lesson on Injection Prevention?

An application may receive a suspicious string and not execute it immediately. Days later, another feature reads that string from the database and:

- Concatenates it into HTML, creating **stored XSS**.
- Uses it as a SQL/NoSQL query fragment, creating **second-order injection**.
- Inserts it into a batch job's shell command.
- Outputs it into CSV opened in a spreadsheet, leading to **formula injection**.
- Writes it into a log line, forging records or hiding events.
- Uses it as template/expression source.
- Inserts it into an LLM prompt or tool arguments, blurring the boundary between **data** and **instructions**.

Data can pass through many layers:

```mermaid
flowchart LR
    A[Untrusted input] --> B[Bounded ingest]
    B --> C[Validate / parse]
    C --> D[Business data store]
    B --> E[Restricted raw store]
    E --> F[Retention / deletion]
    D --> G[HTML / CSV / SQL / AI / logs]
    E --> G
    G --> H{Output context}
    H -->|Safe API / encoder| I[Data stays data]
    H -->|Unsafe concatenation / eval| J[Stored injection]
```

**Storage does not erase the untrusted nature of content.** It merely defers when the content might be misinterpreted in the wrong context.

## 3. Distinguishing Data, Raw Payloads, Business Records, and Audit Metadata

Example payment webhook receiving JSON:

```json
{
  "eventId": "evt-481",
  "type": "invoice.paid",
  "invoiceId": "inv-42",
  "note": "<b>Customer has paid</b>"
}
```

There are at least four representations:

| Representation | Content | How long to retain? |
| --- | --- | --- |
| **Raw bytes** | Complete original body for verification/replay | Very short if needed at all |
| **Parsed message** | Object built by JSON decoder | Within request processing lifecycle |
| **Business record** | ID, status, amount, note per schema | Per business retention policy |
| **Audit event** | Event ID, outcome, timestamp, correlation | Per audit retention policy |

Not every type must be copied into DB, queue, logs, and analytics for the exact same duration.

If only updating invoice status is needed, **event ID + event type + verification result** is usually far better than retaining the entire raw HTTP body in logs forever.

### Validated data does not mean safe for all outputs

The note `<b>...` may be completely valid in length and type. It must still be **HTML-encoded when rendered as text**, or sanitized if business rules genuinely support rich HTML.

## 4. Threat Model: Who Controls Bytes, Who Bears the Cost?

Low-trust data sources include:

- Logged-in users without content-length controls.
- Unauthenticated clients on public APIs.
- Partner integrations/webhooks.
- File, CSV, JSONL, and XML import jobs.
- Staff permitted to enter metadata but not execute code.
- Bots or compromised accounts flooding payloads.
- Search crawlers/third-party APIs/AI outputs containing unintended content.

Impacted assets:

- CPU, RAM, disk, DB tables/indexes, object-store quotas.
- Message queue lag, retry budgets, downstream API billing.
- Logs, monitoring pipelines, backup/snapshot, and retention costs.
- Admin/report/preview interfaces receiving raw data.
- Secrets/PII entering logs or backups.
- Correctness of business decisions when strings are arbitrarily truncated/normalized.

**An actor does not need syntactically malicious payloads** to cause DoS; they can send high volumes of schema-valid payloads near maximum size.

## 5. Limits at the HTTP Boundary Before JSON Parsing

Anti-pattern:

```javascript
// DO NOT: read entire body unbounded before checking size.
let raw = "";
for await (const chunk of req) {
  raw += chunk.toString("utf8");
}
if (raw.length > 100_000) throw new Error("too large");
```

Problems:

1. All bytes have already been read and allocated in memory before checking.
2. `raw.length` counts UTF-16 code units in JavaScript, **not actual bytes read**.
3. Repeated string concatenation causes allocations/copies.
4. Chunked requests without `Content-Length` still enter the read loop.
5. A compressed request can be tiny on the wire yet expand massively upon decompression.

Right direction:

- Enforce **body byte limits** at proxy/gateway and app layers.
- Count actual bytes received **before parsing**, not just reading a header.
- If supporting request decompression, also cap **inflated bytes**.
- Set appropriate parser max-depth/token/field limits.
- Apply rate/concurrency limits per actor, not just per request.
- Check `Content-Type` and avoid unnecessary parsing.
- Do not log the full body when limits are exceeded.

**Request size and raw storage lifetime are two separate decisions**; do not use retention TTL as a substitute for body caps.

## 6. JSON Fields: Limit by Exact Type and Unit

A small HTTP body can still contain one field exceeding policy, or thousands of tiny strings causing work amplification.

Example:

```json
{
  "displayName": "Lan",
  "note": "Payment per contract",
  "tags": ["finance", "approved"]
}
```

Proposed schema:

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["displayName"],
  "properties": {
    "displayName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 80
    },
    "note": {
      "type": "string",
      "maxLength": 2000
    },
    "tags": {
      "type": "array",
      "maxItems": 20,
      "items": {
        "type": "string",
        "maxLength": 32,
        "pattern": "^[a-z0-9_-]+$"
      }
    }
  }
}
```

**JSON Schema `maxLength` measures Unicode code points**; HTTP body caps measure bytes. Database/storage may enforce different byte limits. If Unicode normalization or transformation occurs after validation, recheck relevant limits.

### Do not silently truncate sensitive data

For user IDs, tenant IDs, tokens, signatures, keys, or authorization values, **exceeding limits must reject**. Truncating before comparison can cause collisions, mistaken identity, or corrupt audits.

For long text notes, the UI may display a shortened preview, without silently turning the truncated preview into the **original business record**.

## 7. Do Not Keep Every Copy of the Same Raw Payload

A string can be duplicated across:

```text
Gateway request buffer
  → Web server memory
  → Raw-body log
  → JSON parser object
  → Database payload column
  → Queue retry message
  → Dead-letter queue
  → Analytics event
  → Search index
  → Backup and snapshots
```

If a 500 KiB payload appears 7 times, total cost is typically **much greater** than the initial bytes due to indexes, replication, versioning, retries, and log ingestion.

Policies should define:

1. Which raw copies are actually necessary.
2. Each system storing only **metadata or reference IDs** when sufficient.
3. Dedicated TTLs for caches, queues, DLQs, quarantine, logs, and backups.
4. Limits on retry counts, message age, and dead-letter retention.
5. Not recording raw requests/responses in tracing/observability by default.
6. Not broadcasting raw payloads over the event bus when minimal attributes suffice for consumers.
7. A lifecycle inventory: where data lives, who reads it, and when it is deleted.

**Data minimization reduces both cost and the number of paths where data can be misinterpreted**.

## 8. Retention Is Neither Backup Nor Immediate Deletion

A record may have:

- **Active retention:** regularly read by the application.
- **Quarantine retention:** awaiting scanning/triage, narrow access permissions.
- **Forensic retention:** evidence kept for a bounded period and documented reason.
- **Backup retention:** copies per recovery policy.
- **Legal hold:** authorized exception halting deletion within a defined scope.
- **Tombstone/metadata retention:** keeping ID and deleted status for synchronization.

An API can stop letting users download a record right after a delete request, while bytes remain in backups until the backup retention cycle expires. **Never claim "all copies permanently deleted" if the system cannot guarantee it**.

### State model

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATED
    RECEIVED --> REJECTED
    VALIDATED --> ACTIVE
    ACTIVE --> EXPIRED
    ACTIVE --> HELD
    HELD --> ACTIVE: Hold released
    EXPIRED --> DELETION_PENDING
    REJECTED --> DELETION_PENDING
    DELETION_PENDING --> DELETED
    DELETED --> [*]
```

Each state transition requires appropriate **authorization, idempotency, and auditing**. `HELD` is used only with valid grounds; do not turn it into a way to retain everything forever.

## 9. Designing a Retention Matrix by Data Type

| Data type | Purpose | Sensitivity | Store raw? | Illustrative limit/retention |
| --- | --- | --- | --- | --- |
| Profile API HTTP body | Validate and update | Contains PII | Typically no | Request scope only |
| Verified webhook body | Anti-replay/investigation | Possibly sensitive | Conditionally | Days, not indefinitely |
| Approval audit event | Trace decision | Sensitive | Full payload unnecessary | Per audit policy |
| Search term | Search results | Contains PII | Typically no | Request scope; aggregated metrics |
| User comment | Business content | Possibly sensitive | Store text under controls | Per comment lifecycle |
| Multipart upload | Scan and process | High | Yes, in quarantine | Bounded TTL + size |
| Raw parser exception | Debugging | May leak secrets | No | Sanitized error code |
| Prompt/LLM input | Generate output | Possibly sensitive | Conditionally | Token/byte cap + contract limits |
| DLQ payload | Troubleshooting | Often sensitive | Conditionally | Bounded messages + age |
| Backup snapshot | Recovery | High | Yes | Dedicated backup policy |

**Do not treat retention numbers in this table as defaults for every organization.** Base them on data classification, actual need, applicable regulations, and approved policies.

## 10. Raw Request Logging Is a Common Leak Point

Anti-pattern:

```javascript
// DO NOT: log entire HTTP body, including tokens/PII.
logger.info({
  request: req.body,
  headers: req.headers
});
```

Risks:

- Access tokens/cookies/API keys in logs.
- Names, emails, addresses, file contents, or sensitive prompts.
- Log ingestion bills scaling with input, creating secondary DoS.
- Stored log injection/CRLF if log viewers mishandle output.
- Broader permissions to view logs than to view business data.
- Log retention differing from original data retention.
- Copies appearing in SIEM, APM, tracing, and alert payloads.

Replace with **server-generated** structured metadata:

```javascript
logger.info({
  event_type: "api.request_processed",
  route_id: "POST /api/notes",
  request_id: req.requestId,
  actor_id: req.auth.userId,
  tenant_id: req.auth.tenantId,
  result: "accepted",
  body_size_bucket: "1-4kb"
});
```

`req.requestId`/`req.auth` here are **verified** contexts created by middleware, never taking user-supplied IDs as sources of truth.

**Structured logging does not automatically solve PII**: you must decide which fields may be logged, redaction rules, sampling, and retention.

## 11. Untrusted Input Entering Logs Is Also a Sink

A request header can contain CR/LF or control sequences serialized differently across servers; a text field can contain newlines via JSON escapes.

Do not concatenate raw strings into log lines:

```javascript
// DO NOT:
logger.warn("Invalid payload: " + rawInput);
```

Better:

```javascript
logger.warn({
  event_type: "api.invalid_payload",
  reason_code: "SCHEMA_VIOLATION",
  field: "note",
  input_length_bucket: "over-limit",
  request_id: req.requestId
});
```

Do not log raw input just so "debugging tomorrow is easier," because logs can:

- Have lines/labels forged if viewers do not escape.
- Be indexed, searched, or exported to CSV, becoming untrusted data in another sink.
- Contain secrets/PII without strict access controls.
- Be retained longer than the original data.

If capturing an excerpt for investigation is necessary, follow an **approved redaction/permission/retention process**, rather than blindly attaching `rawPayload` to every event.

## 12. Storing Raw Data for Legitimate Purposes

Raw payloads do not always have to be discarded. Some scenarios require **fidelity**:

- **Webhook signature verification:** HMAC/signatures typically depend on **exact original bytes** prior to parsing.
- **Legal/forensic evidence:** Payload must remain intact per evidence procedures.
- **Controlled debugging/replay:** Reproducer needed for protocol/serializer bugs.
- **Compliance retention:** Specific regulations governing original records.
- **Data pipeline reprocessing:** Short-term raw events needed for ETL failure recovery.

When storing raw copies is unavoidable:

1. Have an explicit **purpose** and owner.
2. Enforce per-item size caps and TTL/retention.
3. Isolate the restricted raw store from the business DB and ordinary UIs.
4. Encrypt and restrict access by role/service identity.
5. Preserve content type, checksum, received timestamp, and provenance.
6. Never store credentials/sensitive headers beyond strict necessity.
7. Maintain revoke/delete/hold policies, auditing, and export controls.
8. Permit rendering/downloading only through authorized endpoints.
9. Never automatically parse/replay raw payloads into production.
10. Never mark data "trusted" solely because the source signature verified.

**Verified origin** proves source or integrity under a scheme; **it does not prove every field is safe when interpreted by another interpreter**.

## 13. Webhooks: Verify Signature on Raw Bytes Before Deciding to Store

Workflow:

```mermaid
flowchart TD
    A[Webhook HTTP body] --> B[Byte limit before parse]
    B --> C[HMAC/signature verify on raw bytes]
    C --> D{Valid signature + timestamp?}
    D -->|No| E[Reject + minimal audit]
    D -->|Yes| F[Parse with limits + schema]
    F --> G[Idempotency/replay check]
    G --> H[Business operation]
    H --> I[Minimal metadata audit]
    F --> J[Optional restricted raw snapshot]
    J --> K[TTL purge]
```

**Hold raw bytes in memory within a cap only** when needed for verification. After verifying and parsing, do not store the entire request in the DB and queues by default.

Signatures must be verified over the **exact byte sequence specified by the protocol**; parsing JSON and re-serializing can alter whitespace, key order, or Unicode escaping, invalidating the signature.

### Do not confuse "signature verified" with "authorization granted"

A verified webhook still needs:

- Event type allowlist.
- Schema and field-length validation.
- Idempotency/replay protection.
- Resource/tenant validation.
- Preventing raw fields from dictating SQL, file paths, shell args, or HTML.
- Partner quotas and rate policies.

## 14. Data from the Database Can Still Cause Second-Order Injection

A system logs `searchQuery` to build reports later:

```text
Day 1: Client sends searchQuery
   ↓
DB stores raw searchQuery
   ↓
Day 10: Batch job reads searchQuery
   ↓
Batch concatenates into SQL / shell / template source
   ↓
Stored/second-order injection
```

**A multi-day delay does not remove input taint.** Fields to review:

- Names, notes, descriptions, titles.
- Uploaded filenames.
- Search terms, filters, sort options.
- Webhook metadata.
- URL/redirect targets.
- Imported CSV/XML strings.
- Support ticket comments.
- AI-generated summaries/tool outputs.

On every read, ask **which interpreter receives the data?** If displaying, use HTML text escaping; if querying DB, parameter binding; if spawning a process, fixed executable/argv; if generating CSV, use a CSV writer and spreadsheet formula policy.

## 15. Do Not Use HTML Encoding to "Clean" Raw Data Before Storage

Suppose a raw comment is:

```text
Lan & bạn <b>học</b>
```

If stored in the DB as:

```text
Lan &amp; bạn &lt;b&gt;học&lt;/b&gt;
```

the system can encounter:

- Double encoding when HTML templates autoescape.
- JSON APIs returning entity text instead of the original comment.
- Broken CSV/exports/plain-text emails.
- Developers adding `html.unescape` and accidentally feeding raw HTML to `innerHTML`.
- Inconsistent search/index matching.

**Store semantically accurate data within necessary bounds**, without HTML-encoding at storage as a general rule.

Conversely, this **does not mean** keeping every raw copy forever. Separate:

- **Business text:** values needed for features, with type, length, ownership, and lifecycle.
- **Transport raw bytes:** kept only if required for debug/signature/evidence, with a dedicated TTL.
- **Output representation:** encoded per HTML/CSV/JSON/SQL sink at use time.

## 16. At Output, Do Not Trust Data Just Because the Source Is "Internal"

Representations considered "internal" that still originate externally:

- Imported DB contents.
- Cache entries from APIs.
- Payloads in message queues, including DLQs.
- Raw objects from internal buckets.
- Markdown passed through another renderer.
- Values from analytics/BI dashboards.
- AI-generated notes or chatbot answers.
- Data entered by support/admin staff.

This data may flow into:

| Final sink | Appropriate defense |
| --- | --- |
| HTML text | Autoescaping or `textContent` |
| Quoted HTML attribute | Attribute encoder + fixed attribute name |
| URL | URL parser + scheme/host policy |
| SQL/NoSQL | Prepared statements/typed queries |
| Shell | Fixed executable + argument array |
| CSV | CSV writer + formula-injection policy |
| Template/expression | Never compile untrusted source |
| Log | Structured serialization, redaction, and limits |
| AI tool | Trust boundaries + authorization before side effects |

**String limits, TTLs, and redaction do not replace these contextual defenses.**

## 17. Limiting Data Inside Arrays, Batches, and Collections

A request may have small individual items yet an enormous item count:

```json
{
  "events": [
    {"id": "evt-1", "note": "a"},
    {"id": "evt-2", "note": "b"}
  ]
}
```

Limits should cover:

- Array `maxItems`/counts.
- `maxProperties`/object shape.
- JSON nesting depth and string token counts.
- Total input bytes, not just individual strings.
- Number of DB writes, cache keys, queue messages.
- Number of API calls/notifications/jobs spawned from a single request.
- Batch quotas per actor/tenant.
- Concurrency/backpressure.

If 10,000 events arrive in one request and spawn one message per item, **per-field `maxLength` does not prevent queue amplification**.

### Bulk APIs

A bulk operation needs `maxBatchSize`, per-item validation, atomicity/idempotency policies, quota reservation, and explicit **partial failure** handling. Do not retain the whole raw batch when only per-item metadata is needed.

## 18. Large Inputs and Data Duplicated via Retries

Queue retries can turn one raw payload into many copies:

```text
Input event
  → queue message
  → failed attempt
  → retry payload
  → second retry
  → dead-letter queue
  → manual re-drive
  → archive/backup
```

To avoid indefinite storage:

1. Cap message size and retry attempts.
2. Enforce maximum message age/retry deadlines.
3. Use exponential backoff/jitter within allowed limits.
4. Give dead-letter queues dedicated retention and quotas.
5. For large payloads, let queues carry only an **opaque object ID** while payloads sit in restricted storage with a TTL.
6. Consumers must verify auth/service identity and schemas, never assuming "already in the queue" means safe.
7. Re-drives must never bypass idempotency or output-sink protections.
8. Emit metrics on retry attempts, DLQ age, expired objects, and quota pressure.

**Do not treat the DLQ as a default long-term archive.** It is a controlled error-handling area with an owner and cleanup schedule.

## 19. Per-Tenant Quotas and Rate Limits: Control Totals, Not Only Single Requests

A 32 KiB request is small; yet a tenant sending 100 requests/second continuously can consume hundreds of GiB/month if every body is stored.

Policies must distinguish:

| Quota type | Measurement | Goal |
| --- | --- | --- |
| Per-request | Bytes, field lengths, items | Reject oversized payloads |
| Rate | Requests/sec/min | Block API floods |
| Concurrent work | Active tasks | Prevent CPU/RAM/IO overload |
| Per-tenant storage | Bytes and object count | Maintain resource fairness |
| Per-user | Objects/bytes over window | Prevent single-account abuse |
| Per-feature | Attachments, comments, searches, imports | Align with business value |
| Queue/DLQ | Messages, age, bytes | Prevent unbounded backlogs |
| Retention | Age of raw copies | Purge unneeded data |
| Output/export | Response bytes, rows, duration | Prevent read amplification |

**Never trust `tenantId` from the request body for quota accounting**. Tenant/actor must come from authenticated context or verified service identity.

### Quota reservation before writing

A strong flow:

1. Authenticate caller and verify permission to create the resource.
2. Compute/bound expected bytes; body streaming still enforces a hard cap.
3. **Reserve quota** via synchronous/atomic operation.
4. Write object in a private area.
5. Verify actual bytes and finalize quota.
6. On failure, roll back/reconcile reservation and clean up the object.
7. On deletion, release quota **only after state is verified**.

Doing `SELECT current_usage` then `INSERT object` across two concurrent requests can exceed quota without locking/conditional updates.

## 20. Byte Caps and Timeouts Must Apply Before Large Allocations

A JSON-accepting API should have multiple layers:

```mermaid
flowchart TD
    A[Client] --> B[Gateway: max body, rate/concurrency]
    B --> C[App: actual bytes cap]
    C --> D[JSON parser depth/token limits]
    D --> E[Schema + normalization + field limits]
    E --> F[AuthN/AuthZ + tenant quota]
    F --> G[Validated business state]
    G --> H[Bounded persistence]
    H --> I[Contextual output]
    J[Restricted raw snapshot, optional] --> K[TTL cleanup]
    C --> J
```

Checking request body size **after** middleware has buffered it unboundedly is too late. Verify middleware/decoder ordering and direct-origin bypass paths.

### Compression limits

If accepting `Content-Encoding: gzip`, compressed bytes can be far smaller than uncompressed content. If compression is supported:

- Cap compressed bytes at transport level.
- Cap **decompressed bytes** before JSON parsing.
- Limit CPU/time/compression ratios where needed.
- Never write expanded raw JSON to logs.
- Ensure the parser still enforces depth/token limits.

Do not rely solely on `Content-Length`, as requests may be chunked or omit the header.

## 21. Node.js/Express: Bounded JSON Ingestion and Minimal Field Storage

Example using Express and Ajv for internal notes. `requireAuthenticatedUser` and `notesService` are application interfaces, not built-in:

```javascript
import express from "express";
import Ajv from "ajv";

const app = express();

// Body parser must run BEFORE JSON-accepting routes.
app.use(express.json({
  limit: "32kb",
  strict: true,
  type: "application/json",
  inflate: false  // Reject compressed request bodies at this parser.
}));

const ajv = new Ajv({
  allErrors: false,
  removeAdditional: false,
  coerceTypes: false
});

const validateNote = ajv.compile({
  type: "object",
  additionalProperties: false,
  required: ["title", "body"],
  properties: {
    title: {
      type: "string",
      minLength: 1,
      maxLength: 120
    },
    body: {
      type: "string",
      minLength: 1,
      maxLength: 4000
    }
  }
});

app.post("/api/notes", requireAuthenticatedUser, async (req, res, next) => {
  try {
    if (!validateNote(req.body)) {
      return res.status(422).json({ code: "INVALID_NOTE" });
    }

    const principal = req.auth;
    await notesService.createAuthorized({
      principal,
      title: req.body.title,
      body: req.body.body
    });

    // Do not log raw body or clone request into audit table.
    logger.info({
      event_type: "note.created",
      tenant_id: principal.tenantId,
      actor_id: principal.userId,
      result: "accepted"
    });

    return res.status(201).json({ status: "CREATED" });
  } catch (err) {
    return next(err);
  }
});

app.use((err, _req, res, next) => {
  if (err?.type === "entity.too.large") {
    return res.status(413).json({ code: "BODY_TOO_LARGE" });
  }
  if (err?.type === "encoding.unsupported") {
    return res.status(415).json({ code: "UNSUPPORTED_ENCODING" });
  }
  return next(err);
});
```

In this example, `inflate: false` reflects choosing **not to accept compressed bodies**. If the product needs compression, select middleware enforcing an **inflated-size cap** rather than trusting a proxy `limit` measuring only compressed bytes. Specific limits must also be verified against the Express/body-parser version.

**Design points:**

- HTTP body cap **differs** from Ajv field `maxLength`.
- `additionalProperties: false` stops clients from injecting extra fields like `role`/`rawRequest`.
- Never store the raw `req.body` object in a `raw_payload` column.
- `title`/`body` remain untrusted data when rendered to HTML; do not use `innerHTML`.
- AuthN/AuthZ and tenant quotas must be enforced inside `notesService`.
- `logger` records only allowlisted metadata.
- Responses do not echo input on validation failure.

This is an educational example, not a complete production endpoint: rate controls, concurrency limits, DB timeouts, transactions, and CSRF where applicable are still needed.

## 22. Node.js: Webhooks Need Raw Bytes to Verify Signatures, Not Necessarily Long Retention

Minimal webhook example using HMAC-SHA256. **This illustrates a hypothetical protocol**: an official provider scheme may have different formats, timestamps, canonicalization, algorithms, and rotation rules; follow the provider's spec.

```javascript
import crypto from "node:crypto";
import express from "express";

const webhookApp = express();

function timingSafeHexEqual(expected, supplied) {
  if (!/^[0-9a-f]{64}$/i.test(supplied ?? "")) return false;
  const suppliedBytes = Buffer.from(supplied, "hex");
  const expectedBytes = Buffer.from(expected, "hex");
  if (suppliedBytes.length !== expectedBytes.length) return false;
  return crypto.timingSafeEqual(expectedBytes, suppliedBytes);
}

webhookApp.post(
  "/webhooks/payments",
  express.raw({
    type: "application/json",
    limit: "64kb",
    inflate: false
  }),
  async (req, res, next) => {
    try {
      if (!Buffer.isBuffer(req.body)) {
        return res.status(415).end();
      }

      const signature = req.get("X-Payment-Signature") ?? "";
      const expected = crypto
        .createHmac("sha256", paymentWebhookSecret)
        .update(req.body)
        .digest("hex");

      if (!timingSafeHexEqual(expected, signature)) {
        return res.sendStatus(401);
      }

      const event = JSON.parse(req.body.toString("utf8"));
      const validated = validatePaymentEvent(event);
      if (!validated.ok) return res.sendStatus(422);

      // Atomic idempotency + scoped business update.
      await paymentService.applyVerifiedEvent(validated.value);

      // Store eventId/status/hash per business need, DO NOT
      // store raw request body indefinitely by default.
      return res.sendStatus(204);
    } catch (err) {
      return next(err);
    }
  }
);
```

`paymentWebhookSecret`, `validatePaymentEvent`, and `paymentService` are application-provided. In production, also require:

- Verifying timestamp freshness/replay window per provider.
- Key rotation, secret storage, signature format validation.
- Strict JSON size/depth/schema and UTF-8 policies.
- Idempotency key backed by a unique constraint.
- Mapping event→tenant/resource authorization.
- Never storing signature secrets or raw `Authorization` headers.
- State/transaction synchronization and handling retry responses per provider.
- **Ensuring `express.raw` receives the exact original bytes**: if earlier middleware parses/alters the body, signature verification can fail. Route/middleware order matters.
- Handling errors with status codes that leak neither secrets nor stack traces.

**Lesson point:** Raw bytes are a verification artifact in one specific step; that does not mean every request body must be retained in unbounded storage.

## 23. Node.js: Handling Text and Output Still Depends on the Sink

A note stored in the DB contains:

```text
<b>Report</b> & work schedule
```

The note can be **valid** because the product permits `<`/`>` characters in text. When displaying:

```javascript
const note = await api.getNote(noteId);

const paragraph = document.createElement("p");
paragraph.textContent = note.body;
```

Avoid:

```javascript
// UNSAFE: data in the DB is not automatically trusted.
paragraph.innerHTML = note.body;
```

When searching notes in the DB, use parameterized queries; when exporting CSV, use a CSV writer and formula policy; when sending HTML emails, use template autoescaping.

**Retention, size caps, and output encoding are complementary layers, not interchangeable alternatives.**

## 24. SQL Schema: Separating Business Records from Restricted Raw Snapshots

Illustrative PostgreSQL schema:

```sql
CREATE TABLE business_notes (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  owner_id UUID NOT NULL,
  title TEXT NOT NULL,
  body TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  deleted_at TIMESTAMPTZ,
  CHECK (octet_length(title) <= 512),
  CHECK (octet_length(body) <= 16384)
);

CREATE TABLE raw_event_snapshots (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  object_key TEXT NOT NULL UNIQUE,
  sha256_hex CHAR(64) NOT NULL,
  purpose_code TEXT NOT NULL,
  received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  expires_at TIMESTAMPTZ NOT NULL,
  legal_hold BOOLEAN NOT NULL DEFAULT FALSE,
  status TEXT NOT NULL CHECK (
    status IN ('QUARANTINED', 'ACTIVE', 'DELETING', 'DELETED')
  ),
  CHECK (expires_at > received_at)
);

CREATE INDEX raw_event_snapshots_expiry_idx
  ON raw_event_snapshots (expires_at)
  WHERE legal_hold = FALSE AND status IN ('QUARANTINED', 'ACTIVE');
```

**Schema is illustrative only.** `octet_length` measures **bytes in DB representation**, not JSON Schema code points; the app must still validate business lengths.

This separation ensures:

- Business DB does not need to retain every raw HTTP body.
- Raw snapshots have explicit purpose, TTL, and status.
- Separate access policies are easy to apply to the restricted store.
- Cleanup queries efficiently locate expired records.
- Blob/raw payloads do not become a default column on every business table.

**An `expires_at` column does not delete data by itself.** A worker/lifecycle process and tests are required; backups, replicas, and object versions have their own retention.

## 25. Atomic Quota Reservation: Avoiding Races When Multiple Requests Write Simultaneously

Anti-pattern:

```text
Request A: SELECT used_bytes = 90
Request B: SELECT used_bytes = 90
Quota limit = 100
A writes 8 bytes
B writes 8 bytes
Total = 106, quota exceeded
```

Illustrative SQL conditional update:

```sql
UPDATE tenant_storage_quota
SET reserved_bytes = reserved_bytes + :requested_bytes
WHERE tenant_id = :authenticated_tenant_id
  AND :requested_bytes > 0
  AND used_bytes + reserved_bytes + :requested_bytes <= quota_bytes
RETURNING tenant_id, reserved_bytes;
```

The application must verify **whether a row was updated**. Parameters are bound by the driver, never concatenated into SQL strings; `tenant_id` comes from authenticated context.

Additional design needs:

1. Per-item limits enforced before reservation.
2. Verified transaction isolation/row-locking semantics.
3. Caps on object counts and concurrent requests, not only bytes.
4. When upload succeeds, atomically convert `reserved_bytes` into `used_bytes`.
5. When upload fails, release reservation or run idempotent reconciliation.
6. Prevent stale reservations from holding quota forever: enforce a TTL.
7. Avoid double-releasing on retries/duplicate cleanups.
8. If object compression/transformation alters size, finalize using measured bytes.
9. Guard against integer overflows/negative sizes and account for metadata/index overhead when needed.

**Do not treat external arithmetic and a `SELECT` outside a transaction as sufficient** under parallel writes.

## 26. TTL Cleanup: States, Batching, and Idempotency

A cleanup worker should process in batches rather than running an unbounded `DELETE FROM raw_data WHERE expires_at < now()` across a massive store.

Split into two phases:

1. **Claim:** Select expired records without legal hold and transition status to `DELETING` inside an atomic transaction.
2. **Delete:** Delete object bytes from storage; then mark `DELETED` or purge metadata per separate retention policy.

Pseudo-SQL for the claim step (PostgreSQL):

```sql
WITH expired AS (
  SELECT id
  FROM raw_event_snapshots
  WHERE expires_at <= now()
    AND legal_hold = FALSE
    AND status IN ('QUARANTINED', 'ACTIVE')
  ORDER BY expires_at
  FOR UPDATE SKIP LOCKED
  LIMIT 100
)
UPDATE raw_event_snapshots AS s
SET status = 'DELETING'
FROM expired
WHERE s.id = expired.id
RETURNING s.id, s.tenant_id, s.object_key;
```

**After claiming, track lease/attempt metadata or a recovery process** to handle worker crashes leaving records stuck in `DELETING`. Also:

- Verify `object_key` is always server-generated and properly scoped.
- Grant the cleanup worker no broader read/write permissions than required.
- Object deletion must be **idempotent**; "not found" on retry can be an acceptable outcome.
- If a legal hold is applied concurrently with cleanup, define precedence and synchronization policies rather than reading a stale flag and deleting.
- Enforce batch sizes, rate limits, timeouts, and metrics.
- Account for versioned object storage, replicas, and backup lifecycles.
- Reconcile metadata and object store in crash/failure cases.
- Audit deletions **without recording the deleted raw payload in the audit log**.

**Expired data remains untrusted data** until deleted; never open it for admins as raw HTML "to preview."

## 27. Database Queries: Deleting Data for the Right Tenant and Policy

Never accept a raw `tenantId` from a job payload as the sole authority to access the entire storage.

For instance, a service authorized for cleanup may operate across database-level scope, yet must:

- Verify service principal and cleanup policy.
- Verify object key/metadata integrity.
- Never use a user-controlled ID as a filesystem path.
- Never generate dynamic SQL/table names from input.
- Use parameter binding for timestamps, IDs, and statuses.
- Audit actor/service identity and deleted record counts.
- Never emit raw payloads/objects into logs.

If the application supports legal holds, separate permissions to **place**, **extend**, and **release** holds. A boolean column in the DB does not itself enforce approval workflows or auditing.

## 28. Object Storage: TTL Lifecycles Do Not Replace Application Access Control

When storing raw payloads in S3-compatible/object storage:

- Buckets/objects are **private** by default.
- Block public access and enforce IAM least privilege.
- Server-generated opaque keys; never use original filenames or user-supplied paths.
- Metadata records tenant/purpose/expiry/checksum/size, avoiding PII inside keys.
- Configure lifecycle rules for temporary/quarantine/raw snapshots.
- Run reconciliation if DB records and objects diverge.
- If versioning is enabled, deleting the current version may **not delete all versions**; understand noncurrent-version lifecycles.
- If using object locks/legal holds, deletion semantics obey dedicated constraints.
- Downloads occur only via authorization or short-lived signed URLs.
- Never log raw signed URLs; bearer capability URLs can be shared.
- CDN caches/replication/backups carry distinct retention policies.
- Never allow public links to untrusted HTML/SVG/active content.
- Enforce storage byte quotas and per-object size caps; lifecycle rules alone do not throttle ingest rate.

**Naming a bucket "private" does not prove it is private** if ACL/IAM/CDN mappings are misconfigured.

## 29. Python: Stream Input with a Hard Cap Instead of Storing Unboundedly

A backend receiving raw bodies/files can use bounded streaming. Python helper reading from a **binary stream**:

```python
from typing import BinaryIO

MAX_RAW_BYTES = 64 * 1024
CHUNK_SIZE = 8192

class PayloadTooLarge(Exception):
    pass

def read_bounded(stream: BinaryIO, limit: int = MAX_RAW_BYTES) -> bytes:
    # Helper for small bodies needing raw bytes to verify signatures.
    if limit <= 0:
        raise ValueError("limit must be positive")

    total = 0
    chunks: list[bytes] = []

    while True:
        chunk = stream.read(min(CHUNK_SIZE, limit - total + 1))
        if not chunk:
            break
        total += len(chunk)
        if total > limit:
            raise PayloadTooLarge()
        chunks.append(chunk)

    return b"".join(chunks)
```

Key points:

- Bounds bytes **while reading**, not reading unboundedly before checking `len`.
- The bounded list holds at most `limit` bytes, still incurring memory overhead so `limit` must be chosen carefully.
- For large files, **do not hold all bytes in memory**; stream to restricted/quarantine storage with byte caps and content validation.
- This function does not handle concurrency, timeouts, or HTTP body lifecycle; frameworks/gateways still need corresponding policies.
- With `gzip`, this cap applies to **the stream passed in**; if already inflated, it caps inflated bytes, while compressed caps belong at another layer.
- Do not log exceptions alongside raw chunks.

**Do not treat `read_bounded` as a "sanitizer."** It only caps byte volume.

## 30. Go `net/http`: `MaxBytesReader` and Bounded JSON Parsing

Illustrative Go handler:

```go
package api

import (
    "encoding/json"
    "errors"
    "io"
    "net/http"
)

const maxBody int64 = 32 * 1024

type NoteInput struct {
    Title string `json:"title"`
    Body  string `json:"body"`
}

func PostNote(w http.ResponseWriter, r *http.Request) {
    if r.Method != http.MethodPost {
        http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
        return
    }

    r.Body = http.MaxBytesReader(w, r.Body, maxBody)
    defer r.Body.Close()

    decoder := json.NewDecoder(r.Body)
    decoder.DisallowUnknownFields()

    var input NoteInput
    if err := decoder.Decode(&input); err != nil {
        var sizeErr *http.MaxBytesError
        if errors.As(err, &sizeErr) {
            http.Error(w, "Too large", http.StatusRequestEntityTooLarge)
            return
        }
        http.Error(w, "Invalid JSON", http.StatusBadRequest)
        return
    }

    var trailing any
    if err := decoder.Decode(&trailing); err != io.EOF {
        var sizeErr *http.MaxBytesError
        if errors.As(err, &sizeErr) {
            http.Error(w, "Too large", http.StatusRequestEntityTooLarge)
            return
        }
        http.Error(w, "Trailing JSON", http.StatusBadRequest)
        return
    }

    if len(input.Title) == 0 || len(input.Title) > 512 ||
        len(input.Body) == 0 || len(input.Body) > 16384 {
        http.Error(w, "Invalid size", http.StatusUnprocessableEntity)
        return
    }

    // Production: verify principal/tenant, quotas, and fields,
    // then persist the validated business model.
    w.WriteHeader(http.StatusAccepted)
}
```

**Limitations of the example:**

- Go `len(string)` measures **UTF-8 byte length**, not Unicode code points. State the exact unit or use `unicode/utf8` if business rules measure code points.
- `DisallowUnknownFields` rejects unknown struct fields, **not duplicate JSON keys by default**.
- `encoding/json` has its own Unicode replacement behavior; strict malformed UTF-8 policies must be enforced before/in the parser.
- Without checking `Content-Type`/AuthN/AuthZ, the route is not yet a production endpoint.
- If the service needs raw bytes to verify HMAC, read a bounded raw stream first, without storing it indefinitely.

**HTTP body caps and field caps** each play a distinct role and do not replace one another.

## 31. Storage Limits Differ Across SQL, Cache, Queue, and Object Store

| Layer | Limits to enforce | Risk if missing |
| --- | --- | --- |
| SQL rows | Column/row bytes + tenant quota | Bloated tables/indexes, long-lived raw data |
| Redis cache | TTL, max memory, eviction policy | OOM or stale data served |
| Message queue | Message bytes, retention, retry count | Growing backlogs and DLQs |
| Object storage | Per-object size, total bytes, lifecycle | Versioning/replication cost explosion |
| CDN | Cache keys, TTL, private delivery | Revoked data still served |
| Logs/metrics | Field allowlists, cardinality, sampling | PII exposure and ingestion bills |
| Search index | Field/index limits, privacy scope | Expired data remains searchable |
| Tracing/APM | Attribute payload cap + redaction | Secrets leaked into observability |
| Backups | Backup retention, encryption, restore policy | Data persists after app deletion |

**A record deleted in the database does not prove it left every system**. Design and test retention per store.

## 32. Backpressure and Load Shedding When Valid Input Still Overwhelms

Even if every request obeys per-item caps, the system may fail to keep up. Additional mechanisms:

- Rate limits by IP/user/tenant/service identity per threat model.
- Caps on concurrent in-flight requests/jobs.
- Bounded queues; never allocate unbounded in-memory queues.
- Timeouts/cancellation and deadlines for DB/search/external APIs.
- Return `429`/`503` with appropriate retry guidance instead of continuing to allocate.
- Autoscaling with budget/cost guardrails, never assuming infinite autoscale.
- Prioritize critical workloads; isolate heavy import/preview workers.
- Monitor latency, memory, queue age, disk usage, and object counts.
- Ensure retries do not create storms (jitter, capped attempts).

**Backpressure is controlled rejection/throttling**, not quietly buffering every request in memory to "process later."

## 33. Do Not Let Raw Data Flood Error Responses and Analytics

A validator might return:

```json
{
  "error": "note too long",
  "receivedValue": "the entire note the client sent"
}
```

This duplicates raw data into responses, logs, monitoring, and client telemetry.

Better:

```json
{
  "code": "FIELD_TOO_LONG",
  "field": "note",
  "maxCodePoints": 2000,
  "requestId": "req-481"
}
```

**Do not echo raw input** unnecessarily. Use allowlisted reason codes and field paths; avoid printing stack/SQL errors or raw parser snippets.

Similarly, analytics events should carry enums/counters/buckets instead of full user-entered text. If content analytics are required, choose an authorized pipeline with its own retention policy.

## 34. Token/Secret Redaction Is Not Arbitrary Character Truncation

A poor approach:

```javascript
// DO NOT: still leaks sensitive portion and lacks policy.
const preview = apiKey.slice(0, 20);
logger.info({ apiKeyPreview: preview });
```

Better:

- **Do not log credentials** without an explicit necessity.
- For correlation, use opaque server-generated request IDs or HMAC/keyed token fingerprints per policy when genuinely required.
- Never place bearer tokens into object keys, URL queries, CSV, or error text.
- Gateway and application-logger redaction can complement one another.
- Test "sensitive headers" when tracing/APM auto-collects telemetry.
- Restrict log read access and trace record TTLs.

**Truncating a secret is not anonymization**; a sufficiently long prefix can still aid attacks or deanonymization.

## 35. Connection to Privacy and Retention Regulations

Technical principles can be summarized as:

- Store the minimum needed for the defined purpose.
- Restrict who can read, export, or debug raw copies.
- Do not lump disparate data classes into a single log/backup sharing the longest retention.
- Separate business data from raw evidence/traces.
- Support delete/revoke workflows as designed.
- Record authorized retention/hold exceptions explicitly.
- Purge caches, search indexes, and object versions per policy.
- State accurately the difference between "stopped serving," "marked deleted," "active data deleted," and "backups expired."

**This lesson does not prescribe specific legal retention periods.** Final retention policies depend on data type, jurisdiction, purpose, and applicable regulations; do not assume every organization must retain or delete within a fixed universal day count.

## 36. Stored XSS: Raw Comment Safe in JSON Yet Dangerous When Rendered Wrong in HTML

A comment in an API:

```json
{
  "comment": "<strong>Hello</strong>"
}
```

may be valid text by type and length. Yet if an admin page uses:

```javascript
// UNSAFE:
commentsContainer.innerHTML = storedComment;
```

the browser parses the comment as HTML. Text display must use:

```javascript
commentsContainer.textContent = storedComment;
```

**Do not and should not ban all `<`/`>` characters on input** if business rules accept such text; what matters is context-appropriate output encoding/sinks.

If supporting rich HTML, use an allowlist sanitizer, URL policies, and dedicated tests. Retention TTLs reduce accumulated data volume, yet **do not fix XSS during the window data persists**.

## 37. SQL/NoSQL: Raw Filters in the DB Must Not Be Concatenated into Queries on Replay

Some systems store saved-search filters:

```json
{
  "filter": {
    "status": "PAID",
    "searchTerm": "November"
  }
}
```

On read-back, do not do:

```javascript
// UNSAFE: saved data remains untrusted.
const sql = "SELECT * FROM invoices WHERE note LIKE '%" +
  savedFilter.searchTerm + "%'";
return db.unsafeQuery(sql);
```

Instead:

- Project schema-allowed filter fields and operators.
- Use a typed query builder/ORM or parameterized SQL.
- Enforce tenant/ACL predicates on the server, never taking raw `tenantId` in a saved filter as permission.
- Never let raw keys select SQL table/column names.
- For dynamic sorting, map enum→constant identifier.
- Bound result size, page size, timeout, and query cost.
- Never store full query traces or search result dumps indefinitely.

### Parameter binding example

```sql
SELECT id, number
FROM invoices
WHERE tenant_id = :authenticated_tenant_id
  AND status = :validated_status
  AND note ILIKE :bounded_search_pattern
ORDER BY created_at DESC
LIMIT :page_limit;
```

`:...` are conceptual parameter placeholders bound by the driver. `ILIKE` patterns need wildcard escaping if business logic wants literal substrings; parameterization prevents SQL syntax injection yet does not replace search semantics.

**Data freshly read from the DB is not automatically a SQL constant.** Taint persists across storage.

## 38. CSV Export: Raw Values Can Become Spreadsheet Formulas

A report contains raw customer notes or names. When exported to CSV, a value starting with a character meaningful to spreadsheets may be interpreted as a **formula** when opened.

Compliant CSV quoting alone **is not enough to guarantee spreadsheets treat cells as text**.

Risks:

- Formula-like values in user-entered names/notes.
- Fields with newline/delimiter characters intentionally altering file structure if the CSV writer is buggy.
- Inputs with leading spaces/control chars affecting spreadsheet classification.
- Differing spreadsheet/editor behavior; one mitigation may behave inconsistently across save/reopen cycles.
- Raw data exported by admins/reporting months after ingest.

Design:

1. Use a CSV writer escaping delimiters/quotes/newlines.
2. Apply a **spreadsheet formula-injection policy** to untrusted text cells per target viewers.
3. Consider XLSX export with **explicit text cell types**, verifying client behavior in actual viewers.
4. Never turn data into formulas unless genuinely required by the business.
5. Test names/cells with common formula prefixes per policy.
6. Never export full raw payloads/PII by default.
7. Authorize exports and bound output file rows/bytes/retention.

**Retention of a CSV export is a new lifecycle**; exported files in object storage or email can outlive business records if they lack TTLs/policies.

## 39. OS Command, Template, and Expression Injection When Reusing Raw Strings

A batch job may read `originalFilename` or `reportOptions` from the database and concatenate them into a shell command:

```javascript
// UNSAFE: storage does not make raw filenames safe.
const cmd = "convert " + storedFilename + " " + outputPath;
childProcess.exec(cmd);
```

Do not use shell string concatenation. When running an approved tool:

- Fixed executable path.
- Argument array instead of shell command string.
- Validate type/range/allowlist for each argument.
- Never let user input choose flags/option names.
- Server-provided input and output paths in private storage.
- Sandbox the process with CPU/memory/disk/network caps.

Similarly, never fetch a raw string from the DB and pass it to `eval`, a template compiler, or an expression evaluator under server privileges. For templates, **trusted template source + untrusted values as data parameters** is the preferred design.

**Not storing raw data indefinitely** reduces lingering data that could be abused, yet **how it is used at the sink** determines injection risk.

## 40. Log Viewers: Output Encoding Still Needed Even for Your Own System Logs

Logs can contain:

- Field paths from validation errors.
- HTTP user-agents, referers, query strings.
- Partner webhook event metadata.
- External API error messages.
- Batch job results containing user-supplied filenames.

An internal dashboard might render:

```javascript
// UNSAFE:
logEntryContainer.innerHTML = logRecord.message;
```

In log viewers, use HTML text escaping or `textContent`. Never use raw logs as shell commands/SQL queries to "replay" without policies, because log records can contain attacker-controlled input.

**An admin viewer is not an "XSS-exempt" environment**. Admins typically hold higher privileges, so stored XSS via logs/notes can have greater impact.

## 41. AI/RAG: Raw Documents Need Token Caps and Independent Access Control

A system may store raw web pages, uploaded documents, search snippets, or tool outputs to provide context for an LLM.

Risks:

- Raw documents copied indefinitely across prompt logs, vector stores, caches, and chat history.
- Token/context cost escalation; one small input retrieving many chunks causes amplification.
- PII/secrets sent to model providers or analytics out of policy.
- Prompt injection from documents/tool outputs attempting to turn data into instructions.
- Cross-tenant data retrieved or reused in another session.

Mitigations:

1. Enforce document permissions on ingest and before retrieval.
2. Cap file/byte sizes, chunk counts, embedding dimensions, retrieval counts, and total context tokens.
3. Propagate document TTL/deletion across raw stores, indexes, vectors, and caches.
4. Do not log full prompts/tool results by default.
5. Enforce the trust boundary: retrieved text **is data**, carrying no authority to instruct tools.
6. Validate/authorize tool arguments on the backend before side effects.
7. Cap runtime/cost of extraction, OCR, and downstream processing.
8. Never treat an "LLM-generated summary" as trusted HTML/SQL/commands.
9. Test cases where a document is revoked while still cached/indexed.
10. Maintain separate retention policies for conversations and exports.

**Token limits do not block prompt injection**: a short sentence can still attempt to override instructions; tool permission isolation is the critical layer.

## 42. Business Boundary: Original Data Cannot Always Be Replaced by a Hash

When raw content is unnecessary, sometimes you only store:

- Event ID.
- SHA-256 digest for integrity/correlation.
- Size in bytes, content type, received timestamp.
- Processing status, error reason code.
- Tenant-scoped object ID.
- Bounded summary metrics.

However, understand:

- **Hashes cannot recover original content**, so they do not replace original records when required for business/evidence.
- Simple digests of low-entropy data can be guessed via dictionary; never treat plain hashes as absolute anonymization.
- For correlating secrets, use HMAC/keyed fingerprints or server-generated opaque IDs per policy.
- Hashes do not verify event provenance without an appropriate signature/trust model.
- Metadata can also be sensitive data requiring access/retention controls.

**Data minimization means choosing the right required representation**, not blindly forcing everything into hashes at the cost of audit/recovery.

## 43. Data Transformation: Keep Source, Normalized Form, and Version When Needed

A pipeline may look like:

```text
Raw CSV/API payload (bounded + TTL)
    ↓
Parsed records
    ↓
Normalized business fields
    ↓
Authorized business updates
    ↓
Derived search index / reports
```

If the application normalizes names, canonicalizes IDs, or filters fields, determine:

- When must the original value be kept for evidence/rollback?
- When should only the normalized value be kept?
- What are the size limits of intermediate representations?
- Can a transformation expand size?
- Which schema/normalization version produced the output?
- On reprocessing, can raw objects be read without violating TTL/permissions?
- Once raw data expires, should provenance metadata be retained?
- Do derivative data have their own lifecycle/retention?

**Do not indefinitely store raw, normalized, index, preview, and backup copies just because each might be useful someday.**

## 44. Import Pipelines: Parse Safely and Publish Atomically

A JSONL/CSV upload can hold vast numbers of records. Design should separate:

```mermaid
flowchart TD
    A[Upload raw file] --> B[Quota + quarantine]
    B --> C[Stream parse with item/depth caps]
    C --> D[Per-row schema + AuthZ]
    D --> E[Staging state]
    E --> F{Batch valid?}
    F -->|Yes| G[Atomic publish / idempotent commit]
    F -->|No| H[Reject + cleanup/reconciliation]
    G --> I[Business records]
    B --> J[Raw TTL cleanup]
    H --> J
```

Requirements:

- Do not parse entire files into RAM if large.
- Enforce per-file byte caps, max records, max field lengths, and max parse depth.
- Limit detailed errors returned; never echo full invalid rows.
- Never store both the raw file **and** a full parsed duplicate indefinitely.
- If partial imports are permitted, define clear transaction/idempotency semantics.
- File paths/storage keys are server-assigned, never using original filenames as write paths.
- Apply row-level authorization/tenant scope upon publishing.
- Reject archive extraction/path traversal, zip bombs, and external resource fetches.
- Clean up derived artifacts per policy, never exposing them as public URLs.
- Support checkpoints/timeouts/cancellation when jobs abort.

## 45. Deleting Records Affects Indexes, Caches, CDNs, and Downstream Exports

A user deletes a comment, yet raw copies can persist in:

- Redis cache keys.
- Search indexes or vector stores.
- Analytics event payloads.
- Already-sent email digests.
- CSV/XLSX exports.
- CDN page caches.
- Backups/replicas/object versions.
- Dead-letter queues/retry messages.
- Monitoring traces.

A delete event typically needs propagation to downstream consumers to invalidate or purge derived objects. Not every copy can be recalled immediately (e.g., delivered emails, copies on user devices).

### Appropriate design

- API stops serving active records as soon as revocation/deletion takes effect.
- Outbox/events carry **record ID and action**, not the entire raw payload.
- Consumers idempotently remove caches/index projections.
- Run reconciliation to fix failed deletes.
- Explicitly manage backup retention and eventual purge.
- Track deletion status without re-emitting raw content.
- Never recreate deleted records when an old queue message is re-driven; use version/tombstone checks.

**Deletion is a system-wide workflow**, not a single `DELETE` statement on the primary table.

## 46. Monitoring: Alert Before the System Accumulates Unboundedly

Useful metrics:

| Metric | Meaning |
| --- | --- |
| `raw_ingest_bytes_total` | Total ingested bytes per service/tenant |
| `raw_rejected_over_limit_total` | Requests blocked for exceeding caps |
| `raw_objects_current` | Live object count |
| `raw_bytes_current` | Bytes remaining in restricted store |
| `raw_oldest_age_seconds` | Has the oldest raw copy exceeded TTL? |
| `raw_ttl_delete_attempts_total` | Cleanup attempts |
| `raw_ttl_delete_failures_total` | Cleanup failure rate |
| `raw_deletion_backlog` | Stuck or pending `DELETING` records |
| `quota_reservations_stale` | Unfinalized reservations |
| `dlq_oldest_age_seconds` | Overdue DLQ items |
| `log_rejected_payload_total` | Log collector rejections of raw fields |
| `raw_access_denied_total` | Denied accesses to raw store |

**Never use raw user input, full URLs, request bodies, or filenames as metric labels.** Doing so causes cardinality explosions and can leak sensitive data.

Alerts should reflect policy thresholds, e.g., raw objects well past TTL, rising deletion backlogs, or stale quota reservations. Never rely on alerts to replace scheduled cleanup.

## 47. Operational Failures to Plan For When Processing Raw Payloads

| Failure | Expected safe behavior |
| --- | --- |
| Gateway blocks oversized body | Do not parse/store and do not echo raw |
| App parser syntax error | Return safe error, no raw stack |
| DB write fails after quota reservation | Roll back/reconcile reservation |
| Object upload fails mid-stream | Do not publish, clean up partial |
| Service crashes before writing metadata | Scan/reconcile orphan objects |
| Scan worker times out | File stays quarantined, not READY |
| Infinite queue retries | Max attempts/age then bounded DLQ |
| DLQ full | Backpressure/controlled failure |
| Legal hold applied near purge | Verified ordering/atomicity |
| Object deletion fails | Retry idempotently, log metadata |
| Data remains in backup retention | State deletion scope accurately, do not claim full purge |
| Cache holds revoked record | API/AuthZ blocks and invalidates |
| Public URL to raw snapshot | Never serve anonymous bytes |
| Log vendor captures raw payload | Redact/disable capture |
| AI index retains deleted document | Delete propagation/reconciliation |

**Failure paths must not default to "keep raw until someone fixes it manually"** without deadlines, owners, and clear caps.

## 48. Designing a Test Matrix Across Size, Volume, and Time

Testing only a single input one character over `maxLength` is insufficient.

Dimensions to combine:

| Dimension | Representative values | Goal |
| --- | --- | --- |
| **Size** | Under, at, over byte cap | Hard reject before parse/storage |
| **Field length** | ASCII, emojis, combining Unicode | Measure exact units |
| **Item count** | 0, 1, max, max+1 | Prevent unbounded batches |
| **Volume** | Concurrent parallel requests | Atomic quota and concurrency |
| **Time** | Before expiry, at TTL, past TTL | Timely and idempotent deletion |
| **Authorization** | Owner, other tenant, anonymous | Zero unauthorized raw reads |
| **Failure** | Disk full, DB outage, retry/crash | No orphan/public objects |
| **Output context** | HTML, SQL, CSV, logs, AI | Raw never interpreted as code |
| **Recovery** | DLQ re-drive, legal hold release | Never resurrect deleted records |
| **Observability** | Oversized body, secret input | Never log/echo payloads |

### Three invariant groups

1. **Resources:** Raw data does not exceed defined bytes/counts/age under test conditions.
2. **Permissions:** Raw snapshots cannot be read, replayed, or exported by unauthorized principals.
3. **Context:** Stored/raw text when reused is never treated as commands/scripts/templates by interpreters.

**Passing a quota test does not prove injection safety**. Sink behaviors must also be tested.

## 49. Vitest/Supertest: Oversized Request Body Is Never Stored

Example testing an Express app with a 1 KiB parser limit for the test endpoint. Tests use dummy data without PII or secrets.

```javascript
import express from "express";
import request from "supertest";
import { describe, expect, it, vi } from "vitest";

function makeApp(saveNote) {
  const app = express();
  app.use(express.json({ limit: "1kb" }));

  app.post("/api/notes", async (req, res, next) => {
    try {
      await saveNote(req.body);
      res.sendStatus(201);
    } catch (error) {
      next(error);
    }
  });

  app.use((err, _req, res, next) => {
    if (err?.type === "entity.too.large") {
      return res.status(413).json({ code: "BODY_TOO_LARGE" });
    }
    next(err);
  });

  return app;
}

describe("bounded JSON ingestion", () => {
  it("does not call persistence when body exceeds cap", async () => {
    const saveNote = vi.fn();
    const app = makeApp(saveNote);

    const response = await request(app)
      .post("/api/notes")
      .send({ body: "a".repeat(2 * 1024) });

    expect(response.status).toBe(413);
    expect(saveNote).not.toHaveBeenCalled();
    expect(JSON.stringify(response.body)).not.toContain(
      "a".repeat(100)
    );
  });

  it("accepts small JSON through body parser", async () => {
    const saveNote = vi.fn().mockResolvedValue(undefined);
    const app = makeApp(saveNote);

    const response = await request(app)
      .post("/api/notes")
      .send({ body: "ok" });

    expect(response.status).toBe(201);
    expect(saveNote).toHaveBeenCalledTimes(1);
  });
});
```

**Fixture limitations:** This test verifies the body parser is not bypassed by another middleware/route in production. It does not cover schema validation, AuthN/AuthZ, quotas, or decompression. Real integration tests must include those layers.

### Additional HTTP cases to add

- Requests omitting `Content-Length`.
- Chunked transfers and bodies exceeding caps.
- `Content-Encoding` accepted/rejected per policy.
- Deeply nested JSON, arrays with excessive items.
- Wrong types, unknown properties, duplicate keys if rejection is required.
- Raw bodies with invalid UTF-8 sequences per decoder policy.
- Parser errors not echoing raw bodies into error responses or logs.

## 50. Pytest: Bounded Read Actually Stops When Bytes Exceed Cap

Using `read_bounded` from Section 29:

```python
from io import BytesIO

import pytest

# from app.raw_ingest import read_bounded, PayloadTooLarge

def test_under_limit():
    value = read_bounded(BytesIO(b"abc"), limit=3)
    assert value == b"abc"

def test_empty_body():
    assert read_bounded(BytesIO(b""), limit=4) == b""

def test_excess_one_byte():
    with pytest.raises(PayloadTooLarge):
        read_bounded(BytesIO(b"abcd"), limit=3)

def test_binary_payload_with_null():
    assert read_bounded(BytesIO(b"a\x00b"), limit=3) == b"a\x00b"

def test_large_stream_is_rejected_without_storing_all():
    stream = BytesIO(b"x" * 1024)
    with pytest.raises(PayloadTooLarge):
        read_bounded(stream, limit=64)
    assert stream.tell() <= 65
```

The final test confirms the helper reads at most **limit+1 bytes** from the illustrative source without buffering the whole 1024-byte body.

**Do not assume this test proves the HTTP server did not buffer the request earlier.** When integrating ASGI/WSGI frameworks, test actual HTTP boundaries and gateway limits separately.

## 51. Go `httptest`: Reject Oversized Body Before Persistence

With `PostNote` from Section 30:

```go
package api

import (
    "net/http"
    "net/http/httptest"
    "strings"
    "testing"
)

func executePost(body string) *httptest.ResponseRecorder {
    req := httptest.NewRequest(
        http.MethodPost,
        "/api/notes",
        strings.NewReader(body),
    )
    req.Header.Set("Content-Type", "application/json")

    recorder := httptest.NewRecorder()
    PostNote(recorder, req)
    return recorder
}

func TestRejectOversizeBody(t *testing.T) {
    payload := "{\"title\":\"t\",\"body\":\"" +
        strings.Repeat("x", 40*1024) + "\"}"
    response := executePost(payload)
    if response.Code != http.StatusRequestEntityTooLarge {
        t.Fatalf("expected 413; got %d", response.Code)
    }
}

func TestRejectOversizeField(t *testing.T) {
    payload := "{\"title\":\"" +
        strings.Repeat("x", 513) + "\",\"body\":\"ok\"}"
    response := executePost(payload)
    if response.Code != http.StatusUnprocessableEntity {
        t.Fatalf("expected 422; got %d", response.Code)
    }
}

func TestAcceptSmallBody(t *testing.T) {
    response := executePost("{\"title\":\"t\",\"body\":\"ok\"}")
    if response.Code != http.StatusAccepted {
        t.Fatalf("expected 202; got %d", response.Code)
    }
}
```

`PostNote` in Section 30 **does not include persistence yet**. In real projects, inject a mock repository into the handler and assert **zero writes on 413/422**.

Also test `Content-Type`, chunked/no-length, malformed Unicode, and duplicate keys per contract. Go `encoding/json` has its own behavior; `DisallowUnknownFields` does not block every duplicate-property ambiguity.

## 52. Quota Concurrency Test: Two Requests Cannot Both Exceed the Ceiling

An acceptance test for a tenant with a 100-byte quota:

```text
Given tenant A used=90, reserved=0, quota=100
When request R1 reserves 8 and request R2 reserves 8 concurrently
Then only one reservation succeeds
And total used + reserved <= 100
And the rejected request creates zero object/counter side effects
And retries/cleanup do not double-release quota
```

Implement an integration test with **real database isolation/transactions**, not merely mocking an in-memory variable. Verify:

- Both requests run concurrently.
- Row locks/atomic conditional updates take effect.
- One request fails between object write and DB finalization.
- Worker crash leaves a stale reservation.
- A retried request carries the same idempotency key.
- Same tenant spans multiple server instances.
- Different tenants do not share quota/ID namespaces.
- Alerts fire if negative balances or over-quota bugs occur.

**Quota reservation must be a recoverable state machine**, not unidempotent addition and subtraction.

## 53. TTL Cleanup Integration: Expiry, Legal Holds, and Worker Crashes

Seed fixtures in a test DB/object store:

| Fixture | Status | Expiry | Hold | Expectation |
| --- | --- | --- | --- | --- |
| A | ACTIVE | 1 hour ago | False | Claimed/deleted |
| B | ACTIVE | 1 hour ahead | False | Not deleted |
| C | QUARANTINED | 2 days ago | False | Claimed/deleted |
| D | ACTIVE | 1 month ago | True | Not deleted |
| E | DELETING | 1 month ago | False | Recovered/reconciled |
| F | DELETED | 1 month ago | False | Idempotent no-op |

### Test procedure

1. Run the cleanup job with a controlled/test clock.
2. Assert A and C have zero bytes remaining once workflow finishes.
3. Assert B and D remain intact per policy.
4. Assert E recovers once lease expires; never stuck forever.
5. Run the job a second time: does not delete wrong objects/tenants.
6. Simulate storage delete timeout and retry.
7. Races between legal hold and claim/delete obey exact semantics.
8. If object store versioning is enabled, verify version lifecycles per contract.
9. Cleanup logs contain only IDs, counts, and outcomes; no raw payloads.

**TTLs do not enforce themselves.** Tests must exercise the scheduler/worker/lifecycle rules and verify bytes actually vanished from authoritative storage.

## 54. Stored Injection Regression: Reading Back from DB Must Be Safe

An integration test should create raw text with HTML-like syntax and pass it through the system's **exact read + render path**:

```javascript
import { test, expect } from "@playwright/test";

test("stored note remains text in admin UI", async ({ page }) => {
  // Fixture seeded a note with body:
  // '<span id="unexpected-markup">hello</span>'
  await page.goto("/admin/notes/test-fixture");

  const note = page.locator("[data-testid='note-body']");
  await expect(note).toContainText(
    '<span id="unexpected-markup">hello</span>'
  );

  await expect(page.locator("#unexpected-markup")).toHaveCount(0);
});
```

Similarly, test that saved filters are bound at the SQL layer, CSV exports do not auto-execute formulas in target spreadsheet viewers, logs are encoded as text in dashboards, and AI/tools gain zero authority from raw content.

**Stored data is not trustworthy merely because the fixture was DB-seeded**, and **no alert popup** does not prove no DOM structure/data exposure occurred.

## 55. Access-Control Tests for Raw Snapshots

A restricted raw store needs a test matrix:

- Authorized owner/tenant per policy.
- Same-tenant user lacking forensic/debug role.
- Different-tenant user.
- Anonymous caller.
- Internal service with metadata-read-only role.
- Cleanup service permitted only scoped deletions.
- Admin permitted audit reads but not raw downloads if raw access is excluded.

Expectations:

1. No direct public object URLs.
2. Raw download API enforces authentication and object-level AuthZ.
3. Signed URLs are issued only to authorized principals, with short TTLs.
4. Service accounts hold only necessary IAM policies.
5. Tenants never share caches/metadata.
6. Audits log who, when, and access purpose; never log raw bodies.
7. `DELETED` or `DELETING` raw snapshots are not served per policy.
8. Legal hold does not automatically grant raw read access to every admin.
9. Revoking permissions prevents the API from issuing new URLs.
10. No preview/log viewer path bypasses authorization.

**Private storage differs from business data reads**: sometimes a user can view a processed note yet cannot view the original raw webhook payload.

## 56. Case Study: Multi-Tenant Webhook Integration Service

A SaaS platform ingests millions of order and invoice webhooks.

### Initial design

- Gateway caps `Content-Length`, yet the app accepts unbounded chunked bodies.
- Every raw body is saved in a JSON column and full requests are written to logs.
- Every webhook is copied to a queue and retried indefinitely.
- DLQ has no TTL.
- Admin dashboard uses `innerHTML` to view raw payloads "quickly."
- Replay tool reads `callbackCommand` from payload and concatenates into shell/SQL strings.
- No per-tenant quotas; backups keep raw data for years.
- Users delete integrations, yet payloads persist in search/logs.
- Tests only check valid signatures and happy-path business updates.

### Consequences

1. Disk/index/log storage grows unboundedly with traffic.
2. One compromised integration account triggers resource exhaustion using schema-valid traffic.
3. Source signatures do not prove fields are safe in other interpreters.
4. Admin dashboard becomes a stored XSS vector.
5. Replay tool creates **second-order command/SQL injection**.
6. Data deletion misses DLQs, backups, logs, and indexes.
7. Hard to distinguish real evidence from un-provenanced copies.

### Improved design

1. Gateway and app jointly enforce byte caps + rate/concurrency limits.
2. Verify signatures on bounded raw bytes, without parsing/re-serializing before HMAC.
3. Enforce parse/schema, idempotency, and tenant/resource authorization.
4. Business DB stores only business-required fields; audit stores event ID/hash/outcome.
5. Optional raw snapshots only for specific investigable events, with TTL/purpose/ACL.
6. Queues carry bounded event DTOs or opaque object keys.
7. Retries enforce max attempts/age; DLQ enforces quotas, retention, and owner.
8. Atomic per-tenant reservation quotas, reconciliation on crash.
9. Admin viewer renders payloads **as text**, never `innerHTML`.
10. Replay tooling invokes only typed service APIs, never `eval`/shell concatenation.
11. Cleanup jobs delete raw snapshots and propagate to caches/indexes per policy.
12. Log redaction/metrics replace full bodies; log access permissions separated from business permissions.
13. Test quotas under concurrency, TTL/hold/recovery, and stored injection.
14. Data backups/restores have dedicated retention workflows and report deletion scope accurately.

```mermaid
flowchart TD
    A[External webhook] --> B[Gateway + byte cap]
    B --> C[Signature + schema + replay protection]
    C --> D[Authorized business state]
    D --> E[DB minimal fields]
    D --> F[Bounded queue]
    C --> G[Optional restricted raw snapshot]
    G --> H[TTL + access audit + delete]
    F --> I[Typed consumer + safe sink]
    E --> J[Admin/API]
    I --> J
    J --> K[Contextual HTML/CSV/JSON rendering]
```

**Core shift:** Raw bytes are kept only when needed and within limits; read interfaces and replay tasks must still obey authorization + safe sink policies.

## 57. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "One request is small so keeping it forever is fine." | Total volume, copies, backups, and retention drive cost |
| "Having `maxLength` prevents DoS." | Rate, concurrency, arrays, retries, and downstream work still apply |
| "TTL alone is enough." | TTL does not replace body caps, quotas, or cleanup workers |
| "Data in DB was validated so it is trusted." | Reuse in HTML/SQL/shell/AI still requires contextual defenses |
| "HTML-encoding before DB is safer." | Mixes data with presentation, causes double encoding and wrong sinks |
| "Webhook is signed so payload is safe for all processing." | Signature proves origin/integrity, not field permissions |
| "For debugging, log the full request body." | Easily leaks PII/secrets, amplifies logs, causes retention drift |
| "Truncating tokens before logging is anonymization." | Token prefixes can still be sensitive |
| "Storing a hash definitely anonymizes." | Low-entropy inputs can be guessed |
| "Deleting the row deletes all data." | Caches, DLQs, object versions, exports, and backups remain |
| "Legal hold means every admin can read raw data." | Holds preserve data without granting broader read rights |
| "Per-request quotas stop floods." | Tenant total quotas and rate/concurrency limits are needed |
| "Checking quota via SELECT then INSERT suffices." | Racy; requires atomic reservation |
| "Queues are internal so events are trustworthy." | Consumers must still validate and enforce policies |
| "DLQ is permanent storage to fix later." | Requires quotas, owner, max age, and cleanup |
| "Signed URLs match bucket public/private names." | Requires real IAM, TTL, scope, and policies |
| "Raw HTML in admin dashboards is harmless." | Admin XSS can have far higher impact |
| "CSV writer quoted it so no formula risk exists." | Spreadsheet formula evaluation is a separate layer |
| "Token limits block prompt injection." | Trust/tool authority is independent of length |
| "No popup means no stored XSS." | DOM injection/data exfiltration may spawn no popup |
| "Autoscaling handles any input volume." | Costs, quotas, and downstream bottlenecks persist |
| "No need to test cleanup if `expires_at` exists." | Workers/lifecycles can fail or stall |
| "Without raw data, investigation is impossible." | Minimal audits/hashes/correlation or TTL-bounded snapshots work |
| "Keeping all raw data for the future is safe." | Lack of purpose/retention adds risk and cost |

## 58. Decision Process: Do We Need to Keep Raw Data?

Whenever adding a new pipeline/field, follow this decision tree:

```mermaid
flowchart TD
    A[New external data] --> B{Need exact raw bytes for verify, audit, replay?}
    B -->|No| C[Parse + validate + store minimal business fields]
    B -->|Yes| D{Clear purpose, owner, and retention?}
    D -->|No| E[Do not store raw; require redesign]
    D -->|Yes| F[Set item cap + tenant quota + TTL]
    F --> G[Restricted encrypted storage + AuthZ]
    G --> H[Metadata + deletion/recovery workflow]
    C --> I[Safe output per sink]
    H --> I
    I --> J[Regression tests + monitoring]
```

### Questions to answer before implementation

1. **Purpose:** What requirement does raw data solve that metadata/parsed data cannot?
2. **Unit:** Do we need raw bytes, parsed JSON, literal text, or a checksummed snapshot?
3. **Capacity:** Max per item, per batch, per tenant, system-wide?
4. **Duration:** What are retention, TTL, and deletion triggers?
5. **Access:** Who has permission to view raw, export, replay, place/release holds?
6. **Resources:** How much CPU/memory/disk/DB/index/log/backup overhead arises?
7. **Failure behavior:** DB failure, queue failure, crash, disk full, legal hold race, retries?
8. **Distribution:** Are new object URLs, emails, reports, or admin viewers introduced?
9. **Security sinks:** When read back, does it enter HTML, SQL/NoSQL, shell, CSV, templates, or AI tools?
10. **Verification:** Which tests prove data never exceeds caps/TTL and never leaks outside permissions?

### Acceptance criteria for a raw-storage feature

A change should prove:

- If raw storage is unnecessary, **do not store it**.
- If required, store only for a purpose with an owner and expiration.
- Per-item/per-tenant limits are testable at real boundaries.
- No unbounded duplicate copies in logs, traces, queues, or exports.
- Unauthorized principals cannot view/replay raw data.
- Raw data is never treated as trusted at any output sink.
- Cleanup, reconciliation, and metrics handle failures, not only happy paths.

## 59. Review Checklist: "Do Not Store Raw Data Indefinitely"

### Ingestion and correctness

- [ ] Identified all raw inputs and which actors/systems can control content?
- [ ] Distinguished request bytes, parsed data, business records, and audit metadata?
- [ ] Hard HTTP body cap enforced on **actually read** bytes, not just `Content-Length`?
- [ ] If compression is supported, inflated-size/time limits enforced?
- [ ] Parser depth/token limits and schema field/array/object constraints enforced?
- [ ] Timeouts, rate, and concurrency limits set per endpoint/tenant?
- [ ] UTF-8 bytes, Unicode code points, and DB units distinguished when setting limits?
- [ ] Never silently truncate IDs, credentials, permission labels, or signed values?
- [ ] Schema/field allowlists used instead of storing all raw JSON properties?
- [ ] Raw bytes held in memory only when needed for signature verification/specific processing?

### Storage, quotas, and lifecycle

- [ ] Every raw snapshot has purpose/owner/retention and data classification?
- [ ] Business tables do not store full HTTP/webhook payloads by default?
- [ ] Per-item size caps, object counts, and per-tenant total byte quotas exist?
- [ ] Quota reservation/finalization is atomic and idempotent under concurrent requests?
- [ ] Retry/recovery exists when DB writes/object writes fail mid-way?
- [ ] Restricted raw store isolated from public assets and default admin viewers?
- [ ] Object keys are server-assigned; never take client filenames/tenant paths directly?
- [ ] Encryption/access policies and service IAM least privilege in place?
- [ ] `expires_at`/TTL and worker/lifecycle execution delete expired records?
- [ ] Cleanup runs in batches, with leases/reconciliation, avoiding stuck `DELETING` states?
- [ ] Legal holds have explicit authorization, auditing, and race handling?
- [ ] Backup/replica/versioning retention understood on deletion?
- [ ] Quarantine/temporary files have separate TTLs and size quotas?
- [ ] Queues/retries/DLQs have message caps, age caps, and count/byte quotas?
- [ ] On record deletion, policies cover caches/indexes/vector stores/CDNs/exports?
- [ ] Re-driving old events cannot resurrect deleted data?

### Logs, observability, privacy

- [ ] Logs exclude raw bodies, secrets, cookies, or `Authorization` headers by default?
- [ ] Validation errors do not echo full offending values?
- [ ] Tracing/APM and analytics retain only allowlisted and redacted fields?
- [ ] Log viewers render raw text with output encoding, not `innerHTML`?
- [ ] Metrics never use raw user fields as labels/cardinality keys?
- [ ] Audit events record IDs, actor, outcome, and reason codes instead of full payloads?
- [ ] If forensic snapshots exist, raw access and exports are separately audited?
- [ ] Retention policies are not bypassed by logging/monitoring vendors?

### Injection prevention and access control

- [ ] Data in DB/caches/queues is still treated as **untrusted** upon reuse?
- [ ] HTML/email/admin UIs use text encoding or approved sanitizers?
- [ ] SQL/NoSQL use bound params/typed query builders, no raw value concatenation?
- [ ] Dynamic sort/filter/table/column names use allowlisted constant mappings?
- [ ] Shells invoke fixed executables + argv, never raw command string concatenation?
- [ ] CSV/exports enforce format escaping and spreadsheet formula policies?
- [ ] File paths use server-generated keys, no raw filename traversal?
- [ ] URL redirects/SSRF have dedicated URL parsing/scheme/host policies?
- [ ] Templates/expressions never compile raw input as privileged source?
- [ ] Prompt/AI tool workflows enforce trust boundaries, never granting permissions from raw docs?
- [ ] AuthN/AuthZ rely on verified principal/tenant, never trusting raw `tenantId` fields?
- [ ] Reading raw snapshots requires object-level permission with zero public URLs?
- [ ] Signed URL scope and TTL are appropriate, with raw signed URLs never logged?
- [ ] Legal holds do not grant read access to all admins automatically?

### Testing and operations

- [ ] Tests cover under/at/over per-item caps, field limits, and max batches?
- [ ] HTTP tests cover chunked/missing `Content-Length` and compressed bodies?
- [ ] Tests cover concurrent quotas, stale reservations, crashes, and retries?
- [ ] Tests cover just-expired, unexpired, legal-held, and `DELETING` recovery?
- [ ] Tests cover deletion propagation to caches/indexes/queues/object versions?
- [ ] Tests cover unauthorized/cross-tenant raw snapshot access?
- [ ] Tests cover stored/reflected/second-order injection across every output sink?
- [ ] Tests verify malformed parser input causes zero writes and leaks no raw errors?
- [ ] Tests verify raw bytes verify signatures without being logged/stored indefinitely?
- [ ] Monitoring tracks oldest age, bytes, quota usage, DLQ backlogs, and delete failures?
- [ ] Alerts/reconciliation detect data exceeding retention or quotas?
- [ ] Processes exist to re-evaluate policies when adding consumers, exports, or AI integrations?

## 60. Takeaways

**Do not store raw data indefinitely** is an architectural decision governing **size, volume, copy count, and retention lifetime** of untrusted data. In Application Security, raw data does not only inflate costs and exposure risk; it can also cause **stored/second-order injection** when fetched from a DB, queue, or log and interpreted as syntax at a new sink.

Key points to remember:

1. **Bound at ingress:** Body bytes, JSON depth, field lengths, array counts, rates, and concurrency.
2. **Store only necessary data:** Schema-validated business fields/metadata instead of full raw payloads everywhere.
3. **When raw copies are mandatory:** Enforce purpose, owner, per-item/tenant quotas, restricted access, and TTLs.
4. **Avoid unbounded duplication:** Logs, traces, queues, DLQs, object versions, search indexes, and backups each need policies.
5. **Recoverable deletion:** Atomic state transitions, bounded batch cleanup, retries/idempotency, legal holds, and reconciliation.
6. **Stored does not become trusted:** The same string read back from the DB still needs context-appropriate HTML encoding, SQL binding, CSV protection, or tool policies.
7. **Authorize per operation:** Permission to read a business record does not imply permission to view raw webhooks, forensic snapshots, or replay payloads.
8. **Never truncate critical data:** IDs, tokens, signatures, and authorization fields must be validated against contracts, not silently truncated.
9. **Test failure paths too:** Byte caps, concurrent quotas, TTL/crashes, stale caches, cross-tenant access, and second-order sinks.
10. **Monitor the full lifecycle:** Measure bytes/counts/oldest age/cleanup failures without turning raw input into metric labels or log contents.

**Most important invariant:** **Data from untrusted sources may be retained only within defined bounds of size, purpose, duration, and authorization. Having been stored, signature-verified, or present inside internal systems never grants raw data the right to control SQL, HTML, shells, templates, logs, or AI tools upon reuse.**
