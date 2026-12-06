# Limiting Request Size, Item Counts, and Input Workload

An API can receive syntactically valid JSON with correctly typed fields from an authorized caller and still fail to process it safely. For example, a request containing 100,000 inventory adjustment lines can exhaust memory, lock thousands of records, or trigger hundreds of thousands of downstream service calls. Conversely, a compressed file of just a few kilobytes can expand into hundreds of megabytes upon decompression.

Therefore, **input limits are part of the API contract**, alongside request structure, HTTP status codes, and update rules. Clients need to know how much data and how many operations they can submit at once; servers must enforce limits before inputs consume resources beyond control.

This lesson belongs to the **Input Handling, Validation, and Updates** chapter of the **INTEGRATION_API_FUNDAMENTALS** module. It frames APIs as communication contracts between systems while addressing **security, reliability, performance, and compatibility** during integration.

After this lesson, learners will be able to define appropriate per-endpoint limits, distinguish bytes from item counts and processing costs, design consistent HTTP responses, select batch-processing strategies, and build boundary tests.

## 1. Why a Single Limit Is Not Enough

Consider an endpoint accepting multiple inventory adjustments:

```http
POST /v1/inventory-adjustment-batches HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: inventory-batch-20261127-001

{
  "adjustments": [
    {"sku": "SKU-001", "delta": 5, "reason": "Stock count"},
    {"sku": "SKU-002", "delta": -2, "reason": "Damaged"}
  ]
}
```

If you cap only JSON size at 1 MiB, a client can still send thousands of tiny objects. If you cap only at 100 objects, each object could hold a multi-megabyte `reason` string. And even with a small body, each line may trigger permission checks, stock reads, database writes, and event publishing.

Thus you must separate at least three **limit dimensions**:

| Dimension | What does it measure? | Goal |
|---|---|---|
| **Data size** | Body bytes on the wire, bytes after decoding or decompression | Protect bandwidth, buffers, parsers, memory |
| **Count and structural complexity** | Array element count, property count, nesting depth, per-field length | Keep parsing, validation, and traversal within reasonable bounds |
| **Operation workload** | DB writes, queries, service calls, affected rows, CPU time | Prevent one request from amplifying into excessive work |

Beyond these three dimensions, you also need **aggregate load limits over time and concurrent request caps**. For instance, 50-item requests can still overload the system if 1,000 arrive simultaneously.

### Same Payload, Different Defensive Layers

```mermaid
flowchart TD
    A["Client sends HTTP request"] --> B["Gateway/edge: header, body, rate limits"]
    B -->|Exceeds transport limit| X["413 / 431 / 429 by cause"]
    B --> C["Bounded decoding / decompression"]
    C -->|Decoded body too large| X413["413 Content Too Large"]
    C --> D["Parse JSON with depth and resource caps"]
    D -->|Malformed syntax| X400["400 Bad Request"]
    D --> E["Validate schema: items, properties, lengths, values"]
    E -->|Schema violation| X422["400 or 422 per contract"]
    E --> F["Authenticate, authorize, and estimate work"]
    F -->|Unauthorized or over work budget| Y["Error matching cause"]
    F --> G["Coordinate DB, services, queues within quotas"]
    G --> H["Response or job status"]
```

This diagram illustrates **control gates**, not a rigid rule forcing authentication after validation. In real deployments, authentication and authorization often run earlier to prevent data leaks and wasted work. What matters is that every request path passes through the corresponding limits.

## 2. Define Exactly Which “Request Size” Is Measured

Phrases like “max 1 MB request” cause confusion unless you state which part of the request and which unit.

### 2.1. Body Bytes, Not Necessarily the Entire HTTP Request

A request consists of the request line/pseudo-headers, headers, body, and possible transport framing. When publishing “max 1 MiB body”, clarify that it refers to **the HTTP payload body**, excluding headers.

- **1 kB** in decimal = 1,000 bytes.
- **1 KiB** in binary = 1,024 bytes.
- **1 MiB** = 1,048,576 bytes.

Unit mismatches cause boundary failures if documentation and enforcement count differently.

Example illustrative policy for the inventory endpoint:

| Limit | Example value | Meaning |
|---|---:|---|
| Encoded body on the wire | 256 KiB | Block oversized transfers right at ingress |
| Decoded/decompressed body | 1 MiB | Block excessive expansion before parsing |
| Each `reason` string | 250 Unicode characters | Keep business text compact and easy to validate |
| `adjustments` line count | 100 | Control batch size |
| Max JSON nesting depth | 10 levels | Prevent abnormal nesting structures |

**These numbers are illustrative, not universal standards for all APIs.** Real limits depend on the endpoint, typical payload sizes, infrastructure, SLOs, latency targets, processing strategy, and downstream capacity.

### 2.2. Do Not Rely Solely on `Content-Length`

`Content-Length` is helpful for rejecting oversized requests early **when present and valid**, yet it is not a complete safeguard:

- Requests can arrive using framing that does not declare total body length upfront.
- Untrusted clients can supply inaccurate metadata; HTTP tiers must validate and handle framing properly.
- Wire bytes can differ from decoded payload bytes.

Therefore, **count actual bytes while streaming the body**. Once exceeded, stop reading/processing per HTTP and framework mechanics; never buffer the entire body into memory before measuring size.

### 2.3. Compressed Bodies and Decompression Amplification Risks

If an API allows `Content-Encoding: gzip` on requests, cap both **compressed** and **decompressed** sizes. A tiny gzip body can expand into an enormous payload.

Example:

```text
Wire body:               40 KiB gzip
Decompressed body:       15 MiB JSON
Decoded body limit:      1 MiB
Result:                  reject once exceeding 1 MiB during decompression
```

Decompression must be stream-bounded or run through a quota-enforcing decoder; never decompress into one giant buffer before checking size. Also bound CPU and execution time, as crafted compressed data can incur heavy processing costs.

If an endpoint **does not support** a client-sent content encoding, reject per policy with `415 Unsupported Media Type` under HTTP semantics for unsupported content codings. The contract must state which request encodings are accepted.

### 2.4. JSON, UTF-8, and Character Sizes

`maxLength` in JSON Schema caps string length by Unicode characters as defined by the schema spec, **not UTF-8 byte count**. For example, accented Vietnamese strings can take more bytes than characters. Thus two independent layers are needed:

- `maxLength` to enforce semantic field length.
- Whole-body byte limits to protect memory and transfer/parse costs.

Furthermore, characters can be written as escapes like `"\u0061"`; JSON wire bytes do not necessarily equal post-parse string length. Never estimate payload limits with `length × 1 byte`.

### 2.5. Attachments and Multipart

For `multipart/form-data`, control **total body size**, **part count**, **individual file size**, **text field size**, and **total stored/decoded volume**. Capping only individual files fails against requests packing thousands of tiny files.

For large files, consider a dedicated upload workflow—such as direct-to-object-storage uploads via scoped, short-lived URLs or tokens followed by metadata confirmation via API. Size, format, expiration, access control, and content scanning limits still apply.

Embedding large files inside JSON via Base64 expands body size by roughly one-third over raw binary before counting JSON and buffering overhead; avoid it unless specifically needed.

## 3. Limiting Element Counts, Depth, and Structural Complexity

A body under the byte threshold can still overwhelm parsers and validators.

### 3.1. Array Element Counts

In JSON Schema, `minItems` and `maxItems` bound array lengths:

```json
{
  "type": "array",
  "minItems": 1,
  "maxItems": 100,
  "items": {
    "type": "object"
  }
}
```

For batch APIs, define these limits directly in the **request schema** and endpoint documentation. Caps may differ across operations: paginated reads, bulk updates, data imports, and uploads typically have different tolerances.

Never use a single item count across the entire platform. For instance, 100 rows updating one column are far cheaper than 100 rows each sending emails and calling three external services.

### 3.2. Property Counts, Depth, and Total Nodes

JSON can nest objects and arrays many levels deep. Useful constraints include:

- `maxProperties`: caps property count in an object per schema.
- `maxItems`: caps element count per array.
- `maxLength`: caps string fields.
- **Max depth** and **total parsed nodes/tokens**: typically configured on the parser or checked outside plain JSON Schema when whole-document caps are needed.

For instance, arrays capped at 100 items nested 5 levels deep can still generate massive node counts without an overall limit. Evaluate allowed shapes and avoid expanding nesting depth merely because “typical requests are small”.

### 3.3. Duplicates and the Cost of Uniqueness Checks

`uniqueItems: true` in JSON Schema requires array elements to differ by value, yet uniqueness checks over complex objects can be expensive depending on the validator. Nor does it **automatically know** that two objects with the same `sku` and different `reason` represent a duplicate product SKU.

For an inventory adjustment batch, business rules may forbid duplicate `sku` entries within one batch. The system should check this using a predictable-cost structure, such as a seen-keys set, and document how duplicate entries are handled.

### 3.4. String Complexity and Regular Expressions

A field under 250 characters can still stall if a validator uses a pattern prone to **catastrophic backtracking**. Pick simple patterns, enforce length limits before applying regexes, use safe regex engines/libraries, and test adversarial inputs.

Never let clients submit arbitrary regexes, XPath, JSONPath, or filter expressions for unbounded execution. For advanced search APIs, the contract must bound operator counts, expression depth, query cost, and data scope.

## 4. JSON Schema Example for a Batch Inventory Update Endpoint

Suppose business rules allow 1 to 100 inventory adjustments per request, bounded SKU and reason lengths, and deltas within ±1,000 units excluding 0.

Illustrative **JSON Schema Draft 2020-12**:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "CreateInventoryAdjustmentBatchRequest",
  "type": "object",
  "required": ["adjustments"],
  "properties": {
    "adjustments": {
      "type": "array",
      "minItems": 1,
      "maxItems": 100,
      "items": {
        "type": "object",
        "required": ["sku", "delta", "reason"],
        "properties": {
          "sku": {
            "type": "string",
            "minLength": 1,
            "maxLength": 64
          },
          "delta": {
            "type": "integer",
            "minimum": -1000,
            "maximum": 1000,
            "not": {"const": 0}
          },
          "reason": {
            "type": "string",
            "minLength": 1,
            "maxLength": 250
          }
        },
        "additionalProperties": false
      }
    }
  },
  "additionalProperties": false
}
```

A schema-valid payload:

```json
{
  "adjustments": [
    {"sku": "SKU-001", "delta": 5, "reason": "Stock count"},
    {"sku": "SKU-002", "delta": -2, "reason": "Damaged"}
  ]
}
```

Invalid cases:

| Submitted input | Problem | Check layer |
|---|---|---|
| `"adjustments": []` | Empty array | `minItems: 1` |
| 101 lines | Exceeds max items | `maxItems: 100` |
| `"delta": 0` | No actual change | `not: {"const": 0}` |
| `"delta": "5"` | Wrong type, string instead of integer | `type: "integer"` |
| 300-character `reason` | Exceeds field length | `maxLength: 250` |
| Two objects sharing `sku` | May make updates ambiguous | Separate business check |
| JSON body > 1 MiB decoded | Exceeds request size | Body limit outside schema |
| 80 lines, each calling 5 external services | Exceeds processing budget despite schema validity | Server-side cost/fan-out check |

**Schema does not replace business checks:** SKUs must exist and belong to the caller's organization scope; inventory counts must satisfy policy; adjustment permissions must be enforced at the object level. Never trust client-declared `tenantId`, access rights, or cost weights.

**Meaning of limits:** `maxItems: 100` is a fixed contract constraint in this example; body/depth limits and downstream operation caps must be configured alongside and aligned with infrastructure design.

## 5. How Does “Input Workload” Differ from “Item Count”?

A single input row can generate many units of work:

```text
1 adjustment
  → check warehouse permission
  → read inventory record
  → check business preconditions
  → update DB and audit history
  → emit event to sync systems
  → possibly update aggregate metrics
```

With 100 rows, the cost is not just 100 JSON validations. It can mean 100 queries, 100 writes, multiple locks, and hundreds of events. Calling external services sequentially in a loop increases latency linearly with row count; firing them all concurrently without bounds can saturate downstream dependencies.

### 5.1. Budgeting Work in “Work Units”

To illustrate the calculation, suppose a system assigns estimated weights:

| Work type | Example weight |
|---|---:|
| Validate one adjustment row | 1 |
| Read and lock one inventory record | 2 |
| Write one record and history | 3 |
| Emit one internal event | 1 |

One adjustment row carries an estimated cost of `1 + 2 + 3 + 1 = 7` units. An 80-row batch has an estimated cost of `80 × 7 = 560`. If the synchronous budget per request is 500 units, this batch **fits the 100-item limit yet exceeds the processing budget**.

These weights are an illustrative decision model. Real systems must calibrate from measured CPU, DB, latency, fan-out, and SLOs; no universal cost unit fits all APIs.

For complex operations, cap both **item counts** and **estimated work**. When volume is too high, the API can require splitting batches, restricting expensive input options, or switching to async processing.

### 5.2. Distinguish Per-Request Limits from Time-Window Quotas

Suppose each request allows up to 100 rows and a client sends 500 requests per minute. Peak input volume reaches 50,000 rows/minute even though no single request exceeds `maxItems`.

Combine:

- Per-request item/workload caps.
- **Rate limits** by trusted identity, application, tenant, or operation type.
- **Concurrency** caps for heavy tasks and downstream fan-out.
- Longer-term work quotas when business resources are constrained.
- Backpressure, queueing, or async offloading under load spikes.

Time-window limits must key off trusted identities, never a self-declared `userId` header.

### 5.3. Never Let Clients Dictate Heavy Work via Free Parameters

For example, an endpoint receives:

```json
{
  "query": {
    "includeHistory": true,
    "includeRelatedProducts": true,
    "expandDepth": 1000
  }
}
```

The body is tiny, yet `expandDepth` could trigger thousands of queries or huge data trees. Cap expansion depth, relation counts, field counts, filter depth, and estimated query cost. For paginated APIs, bound `pageSize` and total exportable rows; for report APIs, bound date ranges, grouping dimensions, and scanned rows.

## 6. Designing Multiple Limit Gates Along the Processing Path

A sound solution does not rely on a single validator.

| Layer | Controls | Why needed |
|---|---|---|
| Edge/load balancer/API gateway | Total headers, wire body, rate, timeouts, connections | Block excess load before entering app code |
| Body reader and decoder | Real byte counting, encoded/decoded caps, anti-decompression-bomb | Avoid allocating memory before parsing |
| Parser | Valid JSON, depth, token count, parse timeout | Stop pathological shapes or parser overload |
| Schema validator | Types, `maxItems`, `maxLength`, `maxProperties` | Enforce field and structural contract |
| Business layer | Duplicate SKUs, tenant scope, op count, work cost, state | Bound actual data impact |
| DB, queue, downstream services | Transactions, concurrency, batch I/O, timeouts | Prevent one request from starving shared resources |
| Monitoring and quotas | Track rejections, bytes, items, duration, CPU | Tune thresholds from observed traffic |

**Tiers must align policies:** if documentation states a 1 MiB body limit while the gateway allows only 256 KiB, clients get blocked before the app can return the documented error. You may set tighter gateway limits for protection, provided that tighter limit is what the endpoint contract publishes and downstream tiers still validate.

Do not publish an enormous number “just in case” without measuring capacity. Nor should you tighten caps so severely that ordinary valid traffic must split into excessive batches, inflating latency and integration overhead. Maximums are a product and operational decision backed by empirical data.

## 7. Bounded Body and Batch Processing Pattern

This **pseudocode** illustrates the control points, not production code for a specific framework:

```javascript
const LIMITS = {
  encodedBytes: 256 * 1024,
  decodedBytes: 1024 * 1024,
  maxDepth: 10,
  maxItems: 100,
  maxWorkUnits: 500
};

async function createInventoryBatch(req, principal) {
  // Check authentication/authorization at the appropriate boundary.
  requirePermission(principal, "inventory.adjust");

  // Stream-read and abort immediately if threshold exceeded.
  const encoded = await readBodyBounded(
    req.bodyStream,
    LIMITS.encodedBytes
  );

  // If Content-Encoding is supported, decode with bounded output.
  const decoded = await decodeBodyBounded(
    encoded,
    req.headers["content-encoding"],
    LIMITS.decodedBytes
  );

  // Parser must enforce depth limits and structural quotas.
  const input = parseJsonBounded(decoded, {
    maxDepth: LIMITS.maxDepth
  });

  validateRequestSchema(input); // minItems/maxItems, types, lengths...

  if (input.adjustments.length > LIMITS.maxItems) {
    throw validationError("TOO_MANY_ITEMS");
  }

  // Reject duplicate SKUs and check tenant/object scope.
  validateUniqueSku(input.adjustments);
  validateInventoryScope(principal, input.adjustments);

  const estimatedWork = estimateWork(input.adjustments);
  if (estimatedWork > LIMITS.maxWorkUnits) {
    throw validationError("WORK_LIMIT_EXCEEDED");
  }

  // Bound concurrency and execute transactions per policy.
  return processBatchWithBudget(input.adjustments, principal);
}
```

This snippet illustrates checkpoints and **does not define** implementations of `readBodyBounded`, `decodeBodyBounded`, `parseJsonBounded`, or `processBatchWithBudget`. In real frameworks, body decoding and buffering may run before middleware depending on setup; ensure quotas run **before or during** expensive work.

For large bodies, use streaming decoders with output counters and bounded memory. The pseudocode above holds bounded bodies in memory because thresholds are small; for large uploads, stream end-to-end without buffering into RAM.

### Check Ordering and Security

If a request lacks valid identity, the server may reject it before exposing detailed schema or limit errors. Still, byte limits, timeouts, and parser protections must exist at ingress even prior to authentication. Documentation and tests should reflect the observable error order when a request is both unauthenticated and malformed.

## 8. Choosing Appropriate HTTP Status Codes When Limits Are Exceeded

No single HTTP status fits every “too much” error.

| Situation | Common HTTP status | Meaning |
|---|---|---|
| Body larger than server is willing to process | **`413 Content Too Large`** | Request content size exceeds accepted limit |
| Valid JSON syntax yet `adjustments` has 101 items (limit 100) | **`400` or `422`** per contract | Violates input/schema rules |
| Invalid JSON syntax | **`400 Bad Request`** | Unable to read valid JSON representation |
| Unsupported Content-Type or Content-Encoding | **`415 Unsupported Media Type`** when applicable | Request type/coding unsupported |
| Total headers exceed limit | **`431 Request Header Fields Too Large`** | Request headers cannot be accepted |
| Caller sends too many requests within time window | **`429 Too Many Requests`** | Rate limit exceeded |
| Server temporarily overloaded | Possibly **`503 Service Unavailable`** | Service cannot process due to operational conditions |
| Background job accepted yet unfinished | **`202 Accepted`** | Accepted for async work, not yet claiming completion |

**Crucial distinction:** `413` is about **content size**, `422` (or `400`) is about **contract-violating input**, and `429` is about **request rate/quota**. If an input is schema-valid yet estimated work exceeds a fixed per-request endpoint budget, rejecting with `422` or `400` and a documented application code works well. If blocked by a windowed rate/volume quota, `429` fits per policy. Never switch status codes arbitrarily without updating the client contract.

### 8.1. Example Oversized Body: 413

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/request-too-large",
  "title": "Nội dung yêu cầu vượt giới hạn",
  "status": 413,
  "detail": "Body sau giải mã vượt giới hạn 1048576 byte.",
  "maxDecodedBodyBytes": 1048576
}
```

This error uses **Problem Details (RFC 9457)**; `maxDecodedBodyBytes` is an optional API-defined extension field. Only expose specific limits when safe and helpful for clients. A gateway tier might return a different error format, so harmonize formats if the contract requires uniform responses.

### 8.2. Example Array Exceeding Item Count: 422

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/input-validation",
  "title": "Dữ liệu yêu cầu không hợp lệ",
  "status": 422,
  "detail": "Số dòng điều chỉnh vượt giới hạn.",
  "errors": [
    {
      "pointer": "/adjustments",
      "code": "MAX_ITEMS_EXCEEDED",
      "maxItems": 100
    }
  ]
}
```

Clients can split the batch into smaller requests **if business rules allow splitting**. Never split automatically when the operation requires all-or-nothing atomicity across the whole set, such as transferring multiple items in one transaction.

### 8.3. Example Rate Limit Exceeded: 429

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Đã vượt giới hạn tần suất",
  "status": 429,
  "detail": "Hãy gửi lại sau thời gian được chỉ định."
}
```

`Retry-After: 30` advises waiting 30 seconds before retrying; this header can also carry an HTTP-date. Clients must apply backoff and avoid synchronized retry storms. This is a rate example—not a way to tell a client “wait 30 seconds and resend a 10 MiB body” when the fixed body cap is 1 MiB.

For `413`, HTTP permits servers to send `Retry-After` if refusal of that size is temporary, yet clients should not blindly retry the same body. In most fixed-limit cases, **reduce payload size or change the submission method**.

## 9. Batch Design: Splitting, Atomicity, and Idempotency

When a task has more items than one request allows, three main options exist:

| Approach | Suitable when | Constraints to document |
|---|---|---|
| Split into multiple small requests | Items are independent and results can be aggregated | Ordering, idempotency, retryability, per-batch results |
| One synchronous batch within limits | Items need a single transaction or immediate response | Item count, total cost, timeout, atomicity |
| Asynchronous job | Huge volume, long processing, or high fan-out | Job creation, status, progress, results, cancellation, retention TTL |

### 9.1. Atomic or Partial Success?

In a 50-item batch where row 31 fails authorization, what happens?

- **Atomic (all-or-nothing):** either every change commits, or zero changes commit. Fits strict consistency needs.
- **Partial success:** items can succeed/fail independently; responses must map outcomes back to each item for controlled retries.
- **Best-effort async:** accepts the task and processes gradually; must expose clear statuses so “accepted” is never mistaken for “completed”.

An endpoint must never silently switch from atomic to partial success when batch limits grow. That is a **breaking contract semantics change**, affecting data integrity and integrator reconciliation.

### 9.2. Idempotency When Clients Must Split Batches and Retry

Suppose a client must adjust 250 SKUs with a 100-item request cap. It splits into three batches: 100, 100, 50. If the second batch succeeded yet the response was lost, unguarded retries can **adjust stock twice**.

APIs need appropriate idempotency—such as one `Idempotency-Key` per batch, storing request fingerprints and outcomes for a published window. Replays with the same key and request must behave consistently; reusing an old key with a different payload must return a contract conflict error.

Idempotency keys only work if **enforced properly on the server**. Merely sending the header from the client does not make operations idempotent.

### 9.3. When to Switch to 202 Accepted

For importing 100,000 records, the API can accept a file via a dedicated upload mechanism, create a job, and return:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/import-jobs/job_204

{
  "jobId": "job_204",
  "status": "queued",
  "statusUrl": "/v1/import-jobs/job_204"
}
```

`202 Accepted` only states the request **was accepted for processing**, not that the job will succeed. Define states such as `queued`, `running`, `succeeded`, and `failed`, per-record outcomes or errors, retry/cancel policies, and result retention TTLs.

The system must still bound file sizes, record counts, concurrent jobs, storage usage, and processing cost. **Moving to async does not eliminate resource limits**; it changes work distribution and how clients monitor progress.

## 10. Interaction with PUT/PATCH Updates and Amplification Effects

Item count limits apply beyond creation endpoints. Update endpoints can carry huge change lists or instructions with broad impact.

Example:

```json
{
  "filter": {
    "warehouseIds": ["wh_1", "wh_2"],
    "status": "available"
  },
  "operation": "recalculate-stock"
}
```

This payload is tiny yet could select millions of records. If an API supports filter-based updates, bound:

- Matched record counts and actually updated record counts.
- Pagination or bounded job execution.
- Confirmation rules for wide-impact operations.
- Authorization over the target dataset; never rely on client-supplied filters to bypass permissions.
- Transaction duration, lock scope, and emitted event counts.

With JSON Patch, a body of 10,000 `replace` operations can be costly even when updating a single resource. Cap **operation counts**, JSON Pointer depth, and replacement value sizes. With JSON Merge Patch, cap object size and depth to avoid unintended bulk changes.

Whenever a request exceeds limits at any stage, the server should reject **before causing side effects** where feasible. With intentional partial processing, clearly report what applied and provide reconciliation or recovery mechanisms.

## 11. Performance, Reliability, and Security Under Heavy Load

### Avoid Consuming Resources Before Checking

If code runs `JSON.parse` on a 50 MiB body before checking `maxItems`, the request already burned substantial RAM and CPU prior to rejection. Likewise, querying the DB per SKU before checking item counts lets contract-invalid requests inflict real load.

Enforce limits **as early as reasonable**:

1. Reject oversized `Content-Length` upfront when available.
2. Count bytes while reading the body; cap post-decompression bytes.
3. Parse with quotas, aborting on excessive depth/tokens.
4. Validate schemas and item counts before fan-out.
5. Estimate work cost and verify permissions before expensive execution.
6. Apply concurrency/backpressure controls toward DBs and downstream services.

### Limits by Tenant, User, and Dependent Systems

When 20 tenants simultaneously send near-max batches, per-request body limits are insufficient. Enforce aggregate load quotas so one tenant cannot deny service to others. Expensive tasks may require dedicated queues, active-job caps, and fair scheduling.

Per-tenant quotas must be coordinated consistently across instances; if each instance maintains isolated counters, aggregate accepted load can exceed intended bounds. In distributed systems, design quota enforcement with accuracy proportional to risk.

### Preventing Work Amplification

Common amplification patterns include:

- One request triggering thousands of N+1 queries.
- One item firing multiple webhooks or emails.
- One small filter scanning huge datasets.
- One tiny archive decompressing into massive payloads.
- Nested arrays causing exponential item counts.
- Pathological patterns/transforms burning CPU on adversarial inputs.

Input limits, rate limits, work quotas, and efficient implementations reinforce one another. Simply “raising the body limit” whenever clients hit `413` can expose flawed batch-processing designs.

### Observability for Tuning Thresholds

Measure and aggregate safely by endpoint, tenant/tier, and operation type:

| Metric | Purpose |
|---|---|
| Encoded/decoded size percentiles | Pick limits based on real payload distributions |
| Batch item counts, depths, field counts | Spot anomalous payloads or legitimate growth |
| DB read/write counts, fan-out, execution time | Calibrate cost models |
| `413`, `422`, `429` rates | Distinguish oversized payloads, contract errors, and throttling |
| Downstream latency and errors by batch size | Spot thresholds degrading SLOs |
| Queued jobs, overdue jobs, retries, duplicates | Evaluate async processing and idempotency |

Error logs should record `requestId`, endpoint, error code, limit, and observed sizes/counts; **never log full bodies containing personal data, tokens, or secrets** just to analyze limits.

## 12. Publishing Limits as Part of the Contract

Integrating clients need to know limits **before calling**. Endpoint docs should state at least:

- Byte limits and how they are measured (encoded, decoded, multipart, KiB/MiB units).
- Item, depth, string, operation, and affected-record limits where relevant.
- Supported formats and whether compressed request encodings are accepted.
- Exceeded-limit policies: HTTP status, error codes, response structure, whether `Retry-After` applies.
- Whether batch splitting is allowed; whether batches are atomic; retry/idempotency rules.
- When to use async imports/jobs instead of synchronous requests.
- Time-window/concurrency quotas and retry guidance if published.

Example contract snippet:

```yaml
# Illustrates endpoint policy, not a standard structure
# automatically enforced by OpenAPI.
endpoint: POST /v1/inventory-adjustment-batches
requestContentType: application/json
limits:
  maxEncodedBodyBytes: 262144
  maxDecodedBodyBytes: 1048576
  maxAdjustments: 100
  maxJsonDepth: 10
  maxWorkUnits: 500
batchPolicy:
  atomic: true
  idempotencyKeyRequired: true
onError:
  bodyTooLarge: 413
  invalidItemCount: 422
  rateLimited: 429
```

This is **illustrative policy YAML**, not valid OpenAPI Specification fields. In real OpenAPI, express schema limits with supported keywords and place operational caps in descriptions or agreed `x-*` extensions; configure gateways and backends separately to enforce them.

Limits may need adjustment as traffic grows. Lowering a cap from 100 items to 20 will break active clients sending 50 items even though those payloads were previously valid. This is a **potentially breaking contract change**; give notice, provide a transition period, and test SDKs.

## 13. Testing Boundary Cases

Test suites must cover values right at thresholds and easily overlooked paths.

| Category | Test case | Expectation |
|---|---|---|
| Body bytes | 1 byte under limit, exact limit, 1 byte over limit | Accepted or rejected strictly per byte rule |
| Body without `Content-Length` | Sent via valid protocol framing | Actual bytes still counted; limits never bypassed |
| Compression | Small encoded size, decoded exceeds limit | Rejected during decompression without unbounded buffering |
| Unicode | Multi-byte UTF-8 string with few characters | Byte limits and `maxLength` both serve their intended roles |
| Arrays | 0, 1, 100, 101 items | `minItems` and `maxItems` enforced |
| Nested JSON | At depth limit and over depth limit | Parser/validator exits cleanly |
| Excessive properties | Object with many extra keys outside schema | Rejected per policy |
| Duplicate SKUs | Two rows sharing the same SKU | Handled per published business rule |
| Work cost | 80 schema-valid rows exceeding work budget | Rejected early or routed properly |
| Fan-out | Multiple downstream calls with failures/timeouts | Concurrency remains bounded; controlled recovery |
| Rate | Rapid small requests back to back | Rate limits engage even when every request is valid |
| Concurrency | Multiple tenants submitting batches simultaneously | Tenant isolation and quotas hold |
| Retries | Client resends same batch after lost response | Does not apply twice if contract guarantees idempotency |
| Atomic batch | One failing item in batch | No partial commit if atomic is promised |
| Partial batch | One failing item when partial is allowed | Per-item statuses enable reconciliation |
| Async jobs | Create job, job fails or cancels | Clients distinguish `202` from completion |
| PUT/PATCH | Many update ops or broad filters | Actual modification counts and access rights capped |
| Error order | Both unauthorized and over-limit | Behavior matches defined security policy |
| Infrastructure | Gateway and app configured differently | No undocumented mismatches |

For performance testing, monitor latency, RAM/CPU usage, DB locks, connections, and dependency health near maximum limits. For `413` limit tests, verify the server **does not consume the entire oversized body** before responding.

## 14. Common Design Mistakes

**Using only `maxItems` without byte limits.** Individual elements can still be huge; cap body bytes and field lengths.

**Using only byte limits without item caps.** Thousands of tiny objects still generate heavy work, locks, and events.

**Measuring size after buffering/decompressing everything.** Safety gates fire too late.

**Assuming every small request is cheap.** Filters or `recalculate` commands can amplify into massive scans; budget processing work.

**Returning `429` for every limit breach.** Clients may wait and retry a permanently invalid payload. Separate size, validation, and rate limiting.

**Auto-splitting batches without considering atomicity.** Multiple independent requests produce partial states unlike one large transaction.

**Retrying write batches without idempotency.** On timeouts or drops, clients cannot tell if the commit ran; blind retries double the effect.

**Mismatched gateway and backend settings.** Clients hit 413 below documented limits, or gateways let oversized payloads deep into app servers.

**Treating limits as unversioned trivia.** Lowering caps without consumer impact analysis breaks live integrations.

**Logging entire payloads on limit errors.** Byte counts and item counts suffice for most debugging without copying sensitive data.

## 15. Pre-Release Endpoint Checklist

- [ ] Defined body byte limits, units, and encoded/decoded measurement rules.
- [ ] Bounded headers, streams, decompression, and parsers at appropriate layers.
- [ ] Arrays, objects, strings, depth, and operation counts have suitable constraints.
- [ ] Budgeted DB/downstream work and bounded concurrency/fan-out.
- [ ] Rate limits/quotas keyed on trusted identities or tenants.
- [ ] Selected batch strategy: atomic, partial success, or async job.
- [ ] Documented idempotency and retry rules for side-effecting operations.
- [ ] `413`, `400/422`, `429`, and related errors have consistent meanings and responses.
- [ ] Clients can discover limits upfront and have safe splitting guidance when needed.
- [ ] Gateway, application, and downstream infrastructure are configured per contract.
- [ ] Tested near-threshold values, compressed payloads, nested arrays, and high-cost requests.
- [ ] Metrics and safe logs exist to tune thresholds as traffic shifts.
- [ ] Compatibility impact assessed before changing limit values.

A solid API contract does not merely describe **what shape a valid request has**, but also defines **how much data and work the system is willing to accept**. Byte limits protect bandwidth and memory; structural limits protect parsers and validators; workload limits protect databases, downstream services, and overall reliability. When limits are published, consistently enforced, and boundary-tested, both clients and servers integrate safely without guessing load capacity.

### Reference Standards

- **RFC 9110 — HTTP Semantics**, codes `413 Content Too Large`, `415 Unsupported Media Type`, `422 Unprocessable Content`, and `503 Service Unavailable`: https://www.rfc-editor.org/rfc/rfc9110
- **RFC 6585 — Additional HTTP Status Codes**, codes `429 Too Many Requests` and `431 Request Header Fields Too Large`: https://www.rfc-editor.org/rfc/rfc6585
- **JSON Schema Draft 2020-12**, limits `maxItems`, `maxProperties`, `maxLength`, and validation keywords: https://json-schema.org/draft/2020-12
- **RFC 9457 — Problem Details for HTTP APIs**, error response model: https://www.rfc-editor.org/rfc/rfc9457
- **OWASP API Security Top 10 (2023) — API4: Unrestricted Resource Consumption**, API resource risks: https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/