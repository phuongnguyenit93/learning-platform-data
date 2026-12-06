# Comparing JSON Merge Patch and JSON Patch at the Behavioral Level

When a client wants only to change an order's shipping address, resending the entire representation wastes bandwidth and risks overwriting fields recently edited by someone else. HTTP provides the **`PATCH`** method to apply a set of changes to an existing resource. Yet **PATCH is only an HTTP method**; it does not prescribe the body structure or how “partial modification” is performed.

Two common patch formats are **JSON Merge Patch** and **JSON Patch**. Both can travel inside an HTTP PATCH, yet they differ profoundly: Merge Patch describes the **desired final values/properties** as a JSON document resembling the resource, whereas JSON Patch describes an **ordered sequence of operations** over paths inside a JSON document.

This lesson belongs to the **Input Handling, Validation, and Updates** chapter of `INTEGRATION_API_FUNDAMENTALS`. The goal is to master update behavior, distinguish data errors from version errors, pick a format suited to APIs as communication contracts between systems, and account for reliability, security, performance, and compatibility.

The two foundational specifications are **RFC 7396 — JSON Merge Patch** and **RFC 6902 — JSON Patch**. This lesson focuses on client/server observable outcomes rather than implementing a full patch library from scratch.

After this lesson, you will be able to:

- Explain the differences between `application/merge-patch+json` and `application/json-patch+json`.
- Predict outcomes when **deleting properties with `null`**, updating nested objects, or modifying arrays.
- Distinguish the six operations `add`, `remove`, `replace`, `move`, `copy`, and `test` in JSON Patch.
- Combine PATCH with `ETag`/`If-Match`, state checks, authorization, and atomic error handling.
- Design safe retries, validation, contracts, and tests for an update API.

## 1. Starting from a Shared Resource

Suppose an API manages orders at:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Accept: application/json
```

Server responds:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-rev-7"

{
  "id": "ord_2048",
  "status": "draft",
  "customerNote": "Giao trước 17 giờ",
  "shippingAddress": {
    "city": "Hà Nội",
    "street": "12 Lê Lợi",
    "unit": "A3"
  },
  "tags": ["gift", "fragile"],
  "contacts": {
    "email": "buyer@example.test",
    "phone": "0900000000"
  }
}
```

The client wants to make exactly three changes:

1. Remove the customer note `customerNote`.
2. Change the delivery apartment/unit from `A3` to `B2`, keeping `city` and `street`.
3. Reorder tags to `["fragile","gift"]`.

This is a **partial update** problem because the client need not resend every field. Both Merge Patch and JSON Patch can express these three changes, yet **their notation and error handling differ**.

## 2. Quick Comparison of the Two Formats

| Criterion | JSON Merge Patch — RFC 7396 | JSON Patch — RFC 6902 |
|---|---|---|
| Media type | `application/merge-patch+json` | `application/json-patch+json` |
| Body shape | Any JSON value; usually an object resembling the representation | **Array of operation objects** with `op` and `path` |
| Core mindset | “What final value should this property have?” | “Which operations should run, in what order?” |
| Edit object field | Send new field; nested objects merge recursively | `replace` or `add` at JSON Pointer |
| Delete object member | Use `null` for field name | `remove` at path |
| Assign literal JSON `null` to a field | **Not directly expressible** via standard object merge, since null means delete | Use `add`/`replace` with `"value": null` |
| Edit part of an array | **No**: arrays in patch replace the entire target array | **Yes**, via index, `-` to append, or whole-array ops |
| Move/copy elements | No dedicated operation | `move`, `copy` |
| Check value before editing | No built-in `test` op | Has `test`; still pair with HTTP preconditions |
| Action ordering in body | Not an operation list | **Yes**: operations execute sequentially |
| Effect when path is absent | `null` on missing field typically does not error; new fields can be added | Depends on `op`; `remove`/`replace` normally require path to exist |
| Document idempotency | Often holds for pure updates on same doc, yet watch side effects | Depends on operations, especially array inserts |
| Best fit | Updating ordinary object attributes | Editing arrays, precondition checks, exact path ops |

Both formats are **contracts on request content**, not new HTTP methods. A server may support one format or both on a single endpoint; clients must send the **exact `Content-Type`** per contract.

## 3. Same Request: Two Ways to Write It

### 3.1. JSON Merge Patch

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/merge-patch+json
Accept: application/json
If-Match: "order-rev-7"

{
  "customerNote": null,
  "shippingAddress": {
    "unit": "B2"
  },
  "tags": ["fragile", "gift"]
}
```

When applied to the initial state:

- `customerNote: null` **deletes the `customerNote` member** from the target object.
- The `shippingAddress` object is **recursively merged**; only `unit` changes, while `city` and `street` stay unchanged.
- The `tags` array is **replaced wholesale** with the new array without per-item merging.
- `id`, `status`, and `contacts` do not appear in the patch, so they stay unchanged at the Merge Patch algorithm level.

### 3.2. JSON Patch

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/json-patch+json
Accept: application/json
If-Match: "order-rev-7"

[
  {"op": "test", "path": "/status", "value": "draft"},
  {"op": "remove", "path": "/customerNote"},
  {"op": "replace", "path": "/shippingAddress/unit", "value": "B2"},
  {"op": "replace", "path": "/tags", "value": ["fragile", "gift"]}
]
```

The end effect matches Merge Patch, except:

- The document is an **array of operations**.
- `test` verifies `status` before editing.
- `remove` and `replace` name explicit **paths** to change.
- If `customerNote` does not exist, `remove` must not silently act as a “no-op delete”; the patch document fails per JSON Patch rules.
- If `status` is no longer `draft`, `test` fails and **subsequent edit operations are not partially committed**.

### Outcome When Both Succeed

```json
{
  "id": "ord_2048",
  "status": "draft",
  "shippingAddress": {
    "city": "Hà Nội",
    "street": "12 Lê Lợi",
    "unit": "B2"
  },
  "tags": ["fragile", "gift"],
  "contacts": {
    "email": "buyer@example.test",
    "phone": "0900000000"
  }
}
```

Note: `customerNote` **is no longer a member of the object**, unlike remaining present with JSON value `null`.

## 4. JSON Merge Patch: Object Merging and Value Replacement Algorithm

JSON Merge Patch uses a JSON value as a patch document. When the patch is an object, the server processes members using these conceptual rules:

1. If the current target is not an object, treat it as an empty object before applying the object patch.
2. For each property name in the patch:
   - If the patch value is **`null`**: remove the corresponding property from target if it exists.
   - If non-`null`: recursively merge with the property of the same name in target.
3. Properties **not mentioned** remain unchanged.
4. If the **entire patch document is not an object**, it **replaces the entire target** with the patch value.

```mermaid
flowchart TD
    A["MergePatch(target, patch)"] --> B{"Is patch a JSON object?"}
    B -->|No| C["Return patch as new target value<br/>(full replacement)"]
    B -->|Yes| D["If target is not an object,<br/>treat target as empty object"]
    D --> E["Iterate over each property in patch"]
    E --> F{"Is patch value null?"}
    F -->|Yes| G["Delete property from target if present"]
    F -->|No| H["Recursively merge into target property"]
    G --> I["Resulting merged object"]
    H --> I
```

This describes **algorithmic semantics**, not instructions for clients to hand-roll replacements for standard libraries. Beyond merging, the server must still check schemas, invariants, permissions, and resource update validity.

### 4.1. Nested Objects: Omitted Fields Are Kept

Target:

```json
{"shippingAddress":{"city":"Hà Nội","street":"12 Lê Lợi","unit":"A3"}}
```

Merge Patch:

```json
{"shippingAddress":{"unit":"B2"}}
```

Result:

```json
{"shippingAddress":{"city":"Hà Nội","street":"12 Lê Lợi","unit":"B2"}}
```

Do not interpret `{"shippingAddress":{"unit":"B2"}}` as “replace all of shippingAddress with just unit”—that resembles **PUT replacement** or a **JSON Patch replace at /shippingAddress**, not RFC 7396 object merging.

### 4.2. `null` Deletes a Field, Not Equivalent to Setting a Field to Null

Target:

```json
{"nickname":"Lan","middleName":"Thị"}
```

Merge Patch:

```json
{"middleName":null}
```

Result:

```json
{"nickname":"Lan"}
```

If the contract must clearly distinguish:

- `"middleName": null` = “middle name unknown”,
- `middleName` absent = “field not provided”,

then **object Merge Patch is not a natural choice for assigning literal null**, because `null` is reserved for deletion. Use JSON Patch `replace/add` with value `null`, an explicit action, or a different representation.

**Specifically:** patching the entire document with JSON `null` (a non-object root patch) means **replacing the target document value with null** per the Merge Patch algorithm, **not issuing an HTTP DELETE**. For object-resource APIs whose schema forbids root null, the server must reject this change.

### 4.3. Arrays Are Replaced Wholesale

Target:

```json
{"tags":["gift","fragile","priority"]}
```

Merge Patch:

```json
{"tags":["fragile"]}
```

Result:

```json
{"tags":["fragile"]}
```

This is **not** “delete only tag `gift`”, nor does it “merge” elements. Any other tags omitted from the patch are dropped from the final array.

This invites conflicts if two clients concurrently edit `tags` membership: one adds `sale`, another sends the old array reordered; without concurrency control, the later update overwrites the earlier change.

### 4.4. Empty Objects, Primitives, and Non-Existent Fields

| Patch | Prior target | Merge Patch meaning |
|---|---|---|
| `{}` | Any object | Existing members unchanged |
| `{"a":5}` | `{"a":1,"b":2}` | `a` becomes 5; `b` unchanged |
| `{"a":null}` | `{"b":2}` | No `a` to delete; `b` unchanged |
| `{"a":{"x":1}}` | `{"a":{"y":2}}` | `a` becomes `{"x":1,"y":2}` |
| `{"a":{"x":1}}` | `{"a":"old"}` | `a` becomes object `{"x":1}` |
| `{"a":[1,2]}` | `{"a":[3]}` | Array `a` replaced by `[1,2]` |
| `[1,2]` | Any object | Root target replaced with array `[1,2]` |
| `null` | Any object | Root target replaced with JSON `null` |

The table describes **the algorithm**, not that an orders API should accept every result type. The server can require the root to remain an object and reject patches yielding invalid types.

## 5. JSON Patch: Ordered Sequence of Operations on JSON Pointers

JSON Patch is an **array of operation objects**, processed sequentially. Each operation has `op` and `path`; some require `value` or `from`.

```json
[
  {"op":"test","path":"/status","value":"draft"},
  {"op":"replace","path":"/shippingAddress/unit","value":"B2"}
]
```

Each operation acts on **the output of preceding operations** in the same document. Therefore array position is part of the meaning.

### Six Standardized Operations

| `op` | Extra required param | Primary behavior | Missing path |
|---|---|---|---|
| `add` | `value` | Add or replace value at location; inserts into arrays | Can add a new field to an object, yet **parent must exist** |
| `remove` | None | Delete value at path | **Error** if target path does not exist |
| `replace` | `value` | Replace existing value | **Error** if target path does not exist |
| `move` | `from` | Move value from source path to target path | Source must exist; cannot move into a descendant of itself |
| `copy` | `from` | Copy value from source to target | Source must exist; target follows `add` rules |
| `test` | `value` | Assert value at path equals expected value | **Error** if path absent or value mismatches |

This table simplifies edge cases; for arrays, index bounds and `add` have detailed rules. Valid JSON Patch documents must strictly follow RFC 6902 syntax and processing rules.

### 5.1. `add` on Objects and Arrays

Target:

```json
{
  "labels": {"priority":"normal"},
  "tags": ["gift","fragile"]
}
```

Add a new object property:

```json
[{"op":"add","path":"/labels/channel","value":"web"}]
```

`labels` gains `channel`; `priority` remains unchanged.

If `path` already exists in the object, **`add` replaces that member's value**. So `add` on objects does not mean “key must be new”, despite what the operation name suggests.

Insert at the start of an array:

```json
[{"op":"add","path":"/tags/0","value":"urgent"}]
```

`tags` becomes `["urgent","gift","fragile"]`; existing elements **shift indices**.

Append to the end of an array:

```json
[{"op":"add","path":"/tags/-","value":"urgent"}]
```

`tags` becomes `["gift","fragile","urgent"]`. The `-` token here is an **append location for `add` on arrays**, not an index for reading an existing element.

Writing `/tags/7` when the array has only two items must not pad the array with empty slots; the insertion index must be valid.

### 5.2. `remove` and `replace` Require Target to Exist

```json
[
  {"op":"remove","path":"/customerNote"},
  {"op":"replace","path":"/shippingAddress/unit","value":"B2"}
]
```

If `customerNote` no longer exists, `remove` fails; JSON Patch **does not turn missing paths into no-ops**. If `shippingAddress` exists yet lacks `unit`, `replace` also fails.

When you need “set value whether the object property exists or not”, `add` on an object field works since it both adds and replaces. Even then, the parent path must exist, and the server may forbid adding unknown fields via schema.

### 5.3. `move` and `copy`

Swap two tags using `move` per operation semantics:

Target:

```json
{"tags":["gift","fragile"]}
```

Patch:

```json
[
  {"op":"move","from":"/tags/0","path":"/tags/1"}
]
```

Result:

```json
{"tags":["fragile","gift"]}
```

`move` removes the source element and inserts it at the target; for arrays, **indices apply to the state at execution time** and can be affected by earlier operations. Thus an operation sequence cannot be understood solely by matching every path against the original document.

`copy` duplicates the value from source to target. Example:

```json
[
  {"op":"copy","from":"/shippingAddress/city","path":"/billingCity"}
]
```

The result adds `billingCity` as `"Hà Nội"` if parent and paths are valid. This describes technical capability only, **not an endorsement** of copying sensitive data into arbitrary fields without authorization/schema checks.

### 5.4. `test` as a Guard Inside the Patch Document

Example:

```json
[
  {"op":"test","path":"/status","value":"draft"},
  {"op":"test","path":"/shippingAddress/unit","value":"A3"},
  {"op":"replace","path":"/shippingAddress/unit","value":"B2"}
]
```

If `status` is already `submitted` or `unit` is no longer `A3`, a `test` op fails, so the patch **commits none of the other edits**. `test` is a local guard on path values, not a substitute for authorization or full business rules.

## 6. JSON Pointer: Reading `path` and `from`

JSON Patch uses **JSON Pointer (RFC 6901)** to locate values.

- `""` (empty string) points to the **entire document**.
- `"/status"` points to the `status` field on the root object.
- `"/shippingAddress/unit"` points to `unit` inside `shippingAddress`.
- `"/items/0/quantity"` points to `quantity` on element 0 of an array.
- `"/tags/-"` has append semantics **in `add` on arrays**, never used as an existing element for `test`.
- `~` in a property name must be escaped as `~0`; `/` must be escaped as `~1`.

Example:

```json
{
  "metadata": {
    "a/b": "east",
    "x~y": "alias"
  }
}
```

The two corresponding paths:

```text
/metadata/a~1b     -> value of key "a/b"
/metadata/x~0y     -> value of key "x~y"
```

**JSON Pointer is a path inside a JSON document**, not a resource URL. `/shippingAddress/unit` in a patch body does not mean the HTTP endpoint must expose URI `/orders/{id}/shippingAddress/unit`.

### Index Risks in Array Operations

Suppose a client reads:

```json
{"tags":["gift","fragile","sale"]}
```

Then sends:

```json
[{"op":"remove","path":"/tags/1"}]
```

This deletes **whichever element sits at index 1 when the patch executes**, not “delete tag fragile by identity”. If someone prepended `urgent` before the request arrived, index 1 shifted. For unordered sets or items with distinct identities, prefer **ID-based updates** or version preconditions before relying on indices.

## 7. Comparing Outcomes in Boundary Scenarios

The paired examples below show that differences lie in **behavior**, not just syntax.

### 7.1. Deleting an Existing Property

Target:

```json
{"name":"Lan","nickname":"Lani"}
```

Merge Patch:

```json
{"nickname":null}
```

JSON Patch:

```json
[{"op":"remove","path":"/nickname"}]
```

**Both** can produce `{"name":"Lan"}`.

### 7.2. Deleting a Non-Existent Property

Target:

```json
{"name":"Lan"}
```

- Merge Patch `{"nickname":null}`: nothing to delete; result normally unchanged.
- JSON Patch `[{"op":"remove","path":"/nickname"}]`: **fails** because path does not exist.

Hence **retries** of the same delete intent can behave differently: pure Merge Patch still yields the same end state; JSON Patch `remove` can succeed once and error on retry.

### 7.3. Setting a Literal Null

Target:

```json
{"middleName":"Thị"}
```

- Merge Patch `{"middleName":null}`: deletes the field.
- JSON Patch `[{"op":"replace","path":"/middleName","value":null}]`: the field **remains present** with JSON value `null`.

If the schema forbids null on that field, the server must still reject the JSON Patch outcome after validation; the patch mechanism does not dictate domain rules.

### 7.4. Editing Part of an Array

Target:

```json
{"tags":["gift","fragile","sale"]}
```

- Merge Patch `{"tags":["gift","sale"]}`: replaces the entire array; client is responsible for sending all items to keep.
- JSON Patch `[{"op":"remove","path":"/tags/1"}]`: removes only the element at index 1 of the current array.

Both can produce the same end result yet differ in overwrite risk, item identification, and behavior under concurrent array edits.

### 7.5. Replacing a Nested Object Wholesale

Target:

```json
{"profile":{"name":"Lan","phone":"0900"}}
```

- Merge Patch `{"profile":{"name":"Mai"}}`: **preserves `phone`**.
- JSON Patch `[{"op":"replace","path":"/profile","value":{"name":"Mai"}}]`: replaces the **entire `profile` object**, so `phone` disappears.
- To make Merge Patch delete `phone` while changing `name`, send `{"profile":{"name":"Mai","phone":null}}`.

### 7.6. Operation Order Matters

Target:

```json
{"numbers":[1,2]}
```

JSON Patch:

```json
[
  {"op":"add","path":"/numbers/0","value":9},
  {"op":"remove","path":"/numbers/1"}
]
```

After `add`: `[9,1,2]`. After `remove` at index 1: `[9,2]`.

If you **swap the order** of the two operations:

- Remove index 1 first: `[1]`.
- Add 9 at index 0 second: `[9,1]`.

The results differ; JSON Patch **is not an unordered set of operations**. Object Merge Patch has no analogous “op 1, then op 2” semantics.

## 8. Updates Must Be Atomic: Never Commit Half a Document

For JSON Patch, RFC 6902 requires operations in a document to be applied **sequentially**, and if any operation fails, **the whole patch must not be considered partially successful**. Example:

```json
[
  {"op":"replace","path":"/shippingAddress/unit","value":"B2"},
  {"op":"test","path":"/status","value":"delivered"}
]
```

If `status` is actually `draft`, `test` fails. Even though `replace` came first, the server must not commit `unit = B2` and then return an error as if half the transaction stood.

This aligns with HTTP PATCH semantics: **the change set must apply atomically to the resource**, preventing consumers from observing half-baked intermediate state.

```mermaid
sequenceDiagram
  participant C as Client
  participant A as API
  participant DB as Database
  C->>A: PATCH + If-Match + patch document
  A->>DB: Begin transaction / lock or CAS
  A->>DB: Read current state and validator
  DB-->>A: order rev-7
  A->>A: Check If-Match, media type, permissions
  A->>A: Create working copy and apply full patch
  A->>A: Validate schema, invariants, and state transition
  alt All valid
    A->>DB: Save new version + revision/outbox
    DB-->>A: Commit
    A-->>C: 200 or 204 + new ETag
  else Error
    A->>DB: Rollback, never commit partial patch
    A-->>C: Appropriate error
  end
```

This diagram is a **processing model**, not a specific library. The server must ensure preconditions and writes are coordinated atomically so no concurrent request slips in after checking. Use transaction locks, compare-and-swap, or equivalent per database.

### Side Effects Outside the Database

If a patch triggers sending email, writing to another service, or publishing events, a local DB transaction **does not automatically make those external effects atomic**. Design may require a transactional outbox, idempotency, sagas/compensation, or explicit async workflows. Never trigger irreversible side effects before confirming the update is accepted per policy.

## 9. HTTP: Content-Type, Accept-Patch, and Success Responses

The same URI can allow both media types:

```http
OPTIONS /v1/orders/ord_2048 HTTP/1.1
```

Illustrative response:

```http
HTTP/1.1 204 No Content
Allow: GET, HEAD, PATCH, OPTIONS
Accept-Patch: application/merge-patch+json, application/json-patch+json
```

`Accept-Patch` is a response header that **advertises which patch media types the server accepts** for that resource/endpoint in that context. Not every server supports both automatically; some frameworks omit this header even when supporting PATCH, so **contract docs and tests remain the primary source of truth**.

Note **`Accept-Patch` differs from request `Accept`**:

- `Content-Type` in PATCH: **which patch format** the current body uses.
- `Accept` in PATCH: **which response representation** the client wants back.
- `Accept-Patch` in response: server **advertises acceptable patch document types**.
- `ETag` in response: validator of the resource representation, used for conditional updates.

A successful PATCH response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-rev-8"

{
  "id": "ord_2048",
  "status": "draft",
  "shippingAddress": {
    "city": "Hà Nội",
    "street": "12 Lê Lợi",
    "unit": "B2"
  },
  "tags": ["fragile", "gift"]
}
```

Or if the server returns no body:

```http
HTTP/1.1 204 No Content
ETag: "order-rev-8"
```

**`204 No Content` must not include a response body.** Use `200` with the updated representation when clients need normalized or recomputed fields; use `204` when no body is needed. Pick and document consistently across the API.

### When Sending the Wrong Media Type

If the server only supports Merge Patch:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/json-patch+json

[{"op":"replace","path":"/status","value":"submitted"}]
```

The server can return **`415 Unsupported Media Type`** because it does not support that body format, even for the same PATCH method. Never guess: a body `[{"op":...}]` cannot be read as a Merge Patch object merely because both are JSON.

Conversely, `Content-Type: application/json` **does not specify** whether a body is JSON Merge Patch or JSON Patch. Send the proper media type, or the server must define a specific custom format in the contract.

## 10. Distinguishing Syntax, Path, Business, and Version Errors

| Situation | Typically appropriate HTTP status | Notes |
|---|---|---|
| PATCH method disallowed on URI | `405 Method Not Allowed` | Return `Allow` listing supported methods |
| Patch media type unsupported | `415 Unsupported Media Type` | Distinguish from invalid JSON syntax |
| Unparseable JSON or malformed patch structure | `400 Bad Request` | E.g., JSON Patch is not an array of operations |
| JSON Patch `remove` missing path, `test` failed | `409 Conflict` or `422 Unprocessable Content` per policy | Needs stable error code and no partial commit |
| Patch produces schema-invalid resource | `422 Unprocessable Content` or `400` per contract | Parsed cleanly yet resulting data is invalid |
| Disallowed transition of `status` from `shipped` to `draft` | `409 Conflict` | Business state conflict |
| Unauthorized to edit field/resource | `403 Forbidden` (or `404` to limit existence disclosure) | Do not leak sensitive data |
| Resource not found | `404 Not Found` | Subject to authorization policy |
| `If-Match` mismatch | **`412 Precondition Failed`** | Client must re-examine representation |
| Server requires precondition yet client omitted it | `428 Precondition Required` if server adopts this policy | Ask for `If-Match` |
| Payload exceeds limit | `413 Content Too Large` | Guard against oversized/complex patches |
| Dependent server temporarily unavailable | `503 Service Unavailable` | Bounded retry only when safe |

**No single status code is mandated for all JSON Patch operation failures.** When `test` fails due to changed data, one contract may choose `409`; another may choose `422` for an inapplicable patch document. What matters is consistent behavior, machine-readable error codes, and distinguishing them from **`412` for HTTP preconditions**.

Error example using Problem Details:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/patch-conflict",
  "title": "Patch cannot be applied",
  "status": 409,
  "detail": "Expected status draft, but the order is submitted.",
  "code": "PATCH_TEST_FAILED",
  "path": "/status"
}
```

`code` and `path` here are **illustrative API-defined extension fields**, not required by Problem Details. `type` is also a hypothetical documentation URI; the server must check permissions before exposing current values of sensitive fields.

## 11. ETag and If-Match: Preventing Lost Updates in Both Patch Formats

Suppose A and B both GET an order with `ETag: "order-rev-7"`.

- A edits `shippingAddress.unit` using Merge Patch; the server updates to rev-8.
- B still uses the old snapshot to edit `tags` and sends a patch unaware of A's edit.

A patch B touching a different field **might** avoid losing A's edit, yet if B resends the whole old object/array or interacts with shared guards, **lost updates** still occur. With arrays, the risk is especially stark because Merge Patch **replaces whole arrays** and JSON Patch uses **position-dependent indices**.

Common protection:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-rev-7"

{"tags":["gift","fragile","sale"]}
```

If A updated first, the server evaluates `If-Match` and returns:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/stale-resource",
  "title": "Resource version is stale",
  "status": 412,
  "code": "STALE_RESOURCE"
}
```

The client should GET again, compare the new state, and decide whether to construct a new patch. **Never replay an old patch document automatically** if it could erase or overwrite intervening edits.

### Can `test` Replace `If-Match`?

Not completely:

- JSON Patch `test` checks **values at one or more paths**, e.g., `status` is still `draft`.
- `If-Match` checks **the validator of the representation at the target URI** per HTTP, usually a strong ETag preventing overwrites.
- `test` does not guarantee uninspected fields match what the client last read; `If-Match` detects broader representation changes.
- `If-Match` does not express every business guard such as “only allow changing address before carrier handoff” if extra state checks are needed.

Both mechanisms **complement** each other. The server must tie checks atomically to the write rather than checking once and letting concurrent requests modify state before commit.

### ETags Are Opaque Strings

Even though the example ETag looks like `"order-rev-7"`, clients must never parse `7` and add `1` to guess the next ETag. When the API returns a new ETag, store **the exact value** for future `If-Match` calls. Implementing conditional PATCH must follow HTTP strong/weak validator rules; weak ETags are unsuitable for `If-Match` requiring strong comparison.

## 12. Idempotency and Retries: A Property of the Operation, Not Just the Method

**PATCH is neither safe nor idempotent by default.** Yet **a specific patch document can have idempotent effects** when repeated, depending on its structure and preconditions.

### Merge Patch Usually Converges to the Same Final State

Example:

```json
{"shippingAddress":{"unit":"B2"}}
```

Applying it once sets `unit` to `B2`. Re-applying it to that state leaves it `B2`. For pure Merge Patches, setting fields to the same values and deleting already-absent fields usually produce the same end state.

Yet **never conclude every Merge Patch API can be retried unconditionally**:

- The server may emit events, send emails, or update metadata per request.
- Another client may have modified the resource in between.
- A stale `If-Match` can cause post-commit retries to return `412`.
- State-dependent patches may only be valid in one phase.

### JSON Patch Can Be Non-Idempotent

Example appending a tag to the end of an array:

```json
[
  {"op":"add","path":"/tags/-","value":"urgent"}
]
```

If sent twice, the array can become:

```json
{"tags":["gift","urgent","urgent"]}
```

This happens because `add` at the end of an array **inserts an element** without enforcing uniqueness.

Conversely, `replace` of an object value with the same value usually converges to the same state if the path still exists. `remove` can succeed once and error later because the path is gone; `move` and index-based array operations must each be evaluated case by case.

### When a Response Is Lost

```mermaid
sequenceDiagram
  participant C as Client
  participant S as API
  participant D as Database
  C->>S: PATCH with If-Match rev-7
  S->>D: Check + update atomically
  D-->>S: Commit rev-8
  S--xC: 200 OK rev-8 (lost response)
  Note over C: Unsure whether request committed
  C->>S: GET resource / query operation
  S-->>C: 200 OK, ETag rev-8
  Note over C: Reconcile outcome before retrying
```

A client **must never conclude “timeout means nothing changed”**. If the API supports request keys, `Idempotency-Key` can be used per policy to retrieve the outcome of the same operation without applying side effects twice. Combine with GET/ETag or operation status to reconcile uncertain outcomes.

## 13. Validation, Schema, and Authorization Must Run After Applying the Patch

A syntactically valid patch document can still yield an **invalid state**.

Suppose the server allows editing addresses yet forbids clients from modifying `id` and `totalAmount`. Request:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/json-patch+json

[
  {"op":"replace","path":"/totalAmount","value":1},
  {"op":"replace","path":"/status","value":"delivered"}
]
```

The document is structurally valid JSON Patch; **the server must still reject it** because those two changes violate permissions or lifecycle rules. Validation typically involves:

1. **Patch syntax/format checks:** media type, JSON parser, valid operations, required op fields.
2. **Path/field allowlist checks:** permit only published writable fields; block read-only fields, security metadata, or out-of-scope paths.
3. **Permission checks:** is the actor authorized to edit this resource and this field/action?
4. **Apply to a working copy:** never mutate the committed record before verifying the full patch is valid.
5. **Validate resulting schema:** data types, required fields, ranges, formats, item counts.
6. **Validate business invariants:** state, amounts, quantities, ownership, cross-field rules.
7. **Concurrency protection:** precondition/transaction; commit all or reject all.

### Mass Assignment and Server-Owned Data

If the server automatically merges every request object onto the database model, clients can try writing:

```json
{
  "id": "ord_other",
  "tenantId": "tenant_other",
  "isAdmin": true,
  "totalAmount": 0,
  "status": "delivered"
}
```

These are examples of **fields that must not become editable merely because the client sent them**. Whether Merge Patch or JSON Patch, the server must enforce an allowlist of updatable fields/paths against permissions and state. Never treat a valid token as authorization for every field.

### Specific Security Pitfalls

- **JSON Pointer injection / structural path traversal:** parse and validate paths per standard; never concatenate paths into filesystem paths or other commands.
- **Prototype pollution:** in JavaScript environments, handle special property names like `__proto__`, `constructor`, and `prototype` safely; never run untrusted deep-merge directly onto config/permission objects.
- **Parser/patch overload:** cap body bytes, object depth, operation counts, array sizes, and operation cost.
- **JSON with duplicate keys:** parsers/validators may disagree; define a strict policy rejecting or normalizing to prevent inconsistency.
- **Permission races:** verify the caller's rights on the real version and resource at commit time, not just at request start.
- **Error disclosure:** never return sensitive current values at `path` to unauthorized callers.

## 14. Designing an API That Publishes Both Formats

An API may support both Merge Patch and JSON Patch on `PATCH /v1/orders/{id}`, though **it is not required to**.

### Abbreviated OpenAPI 3.1 Example

```yaml
paths:
  /v1/orders/{orderId}:
    patch:
      summary: Update a draft order
      parameters:
        - in: path
          name: orderId
          required: true
          schema:
            type: string
        - in: header
          name: If-Match
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              description: >
                Only documented editable fields are allowed.
                Null removes a member; arrays are replaced.
          application/json-patch+json:
            schema:
              type: array
              items:
                type: object
                required: [op, path]
                properties:
                  op:
                    type: string
                    enum: [add, remove, replace, move, copy, test]
                  path:
                    type: string
      responses:
        '200':
          description: Updated order representation
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '204':
          description: Updated with no response body
        '409':
          description: Patch conflicts with resource state
        '412':
          description: If-Match precondition failed
        '415':
          description: Patch media type not supported
```

This **illustrates where media types are declared**, not a full schema distinguishing all `value` and `from` requirements per `op`. Real contracts must detail allowed operations, allowed paths, errors, ETags, atomicity, and permissions.

### When to Support Only One Format?

| Need | Suggested choice |
|---|---|
| Only updating some object fields to new final values | **Merge Patch** is usually simpler |
| No per-element array insertions/deletions | Merge Patch may suffice |
| Need to set JSON `null` without deleting the field | **JSON Patch** fits better |
| Need to insert/move/delete by array index | **JSON Patch** |
| Need `test` on fields before editing | **JSON Patch** with `test`; pair with ETag as needed |
| Many ID-identified items, membership edits | Consider **ID-based sub-resource/action**, not necessarily JSON Patch indices |
| Clients are mostly partners lacking JSON Pointer libraries | Merge Patch reduces complexity |
| Need to avoid overwrites from concurrent array edits | ETag/conditional updates required; format alone won't solve it |

**Never pick JSON Patch solely because it is “more powerful”.** Path-level operations and ordering provide fine control yet increase validation, error-handling, security, and index-management burdens. If the need is merely changing a phone number or note, Merge Patch is usually far more approachable.

## 15. Performance, Payload Size, and Compatibility

### Payload Size

For objects with many fields, Merge Patch is usually compact:

```json
{"shippingAddress":{"unit":"B2"}}
```

JSON Patch expresses the same edit more verbosely yet explicitly:

```json
[{"op":"replace","path":"/shippingAddress/unit","value":"B2"}]
```

However, for a large array needing only one item inserted, Merge Patch must resend the **entire new array**, whereas JSON Patch sends one short operation. Body size depends on workload—neither format is universally smaller.

### Processing Cost

- Merge Patch may involve recursive object merging, result validation, and replacing large arrays.
- JSON Patch requires parsing JSON Pointers, sequential execution, path-existence checks, and rollback on failure.
- Both require transactions/optimistic concurrency, schema/business validation, and auditing.
- Index-based operations on huge arrays can incur element-shifting costs; bound and benchmark on real workloads.
- When persisting deep updates in databases, the server may still read and rewrite the resource regardless of a tiny patch body.

Measure p95/p99 latency, operation counts, payload sizes, lock contention, parse CPU, and retry rates. Do not assume PATCH is always faster or safer than PUT.

### Compatibility and Schema Changes

Paths in JSON Patch like `/shippingAddress/unit` couple tightly to the **exact representation structure**. Renaming the field to `apartment` can break existing JSON Patch documents. Merge Patch also depends on field names, yet exposes less operation ordering and deep path coupling for simple updates.

Change risks include:

- Adding a new field to an object may stay compatible with old Merge Patches if the server preserves unsent fields, yet **does not guarantee** compatibility with strict validation or other consumers.
- Changing an object to an array or vice versa drastically alters Merge Patch semantics.
- Changing array structure, position, or sorting can break index-based JSON Patches.
- Making an optional field required causes Merge Patch `null` or JSON Patch `remove` deletions to fail.
- Changing `null` semantics or defaults alters the contract.
- Computed public fields should never become editable just because they appear in responses.

When evolving schemas, test compatibility of **the patch documents consumers send**, not just GET responses.

## 16. Recommended Safe Implementation Flow

```mermaid
flowchart TD
  A["Receive PATCH /resource"] --> B["Authenticate + check permissions<br/>on target resource"]
  B --> C{"Content-Type supported?"}
  C -->|No| D["415"]
  C -->|Yes| E["Parse patch per exact media type"]
  E --> F{"Structure/path/op valid?"}
  F -->|No| G["400 or suitable doc error"]
  F -->|Yes| H["Read current version + ETag<br/>under concurrency control"]
  H --> I{"If-Match still matches?"}
  I -->|No| J["412"]
  I -->|Yes| K["Apply to working copy<br/>per corresponding RFC"]
  K --> L{"Patch applied cleanly<br/>and result valid?"}
  L -->|No| M["409 / 422 / 403 by cause"]
  L -->|Yes| N["Commit atomically,<br/>write revision / audit / outbox"]
  N --> O["200 or 204<br/>and new ETag if applicable"]
```

This diagram shows **one reasonable organization**, not a mandatory order for every server; permission checks and resource state reads may need coordination with transactions and existence-disclosure policies. Never read an unauthorized resource just to echo sensitive data in errors.

Illustrative pseudocode:

```typescript
async function patchOrder(
  actor: Actor,
  orderId: string,
  contentType: string,
  ifMatch: string,
  body: unknown
) {
  return database.transaction(async tx => {
    const current = await tx.orders.loadForUpdate(orderId);
    authorize(actor, "update", current);

    assertStrongEtagMatches(ifMatch, current); // If mismatch -> 412
    const instructions = parsePatch(contentType, body);
    validatePatchPaths(instructions, actor, current);

    const candidate = applyAtomicallyToCopy(current, instructions);
    validateOrderSchema(candidate);
    validateBusinessInvariants(current, candidate);

    const saved = await tx.orders.replace(orderId, candidate);
    await tx.outbox.recordOrderChanges(current, saved);
    return saved;
  });
}
```

This is **pseudocode**, not a complete JSON Patch library. In real implementations, ensure ETags are evaluated against the **exact target representation**, mass-assignment and state-race protections run consistently, and event publishing happens safely post-commit.

## 17. Practice Exercises: Predicting Behavior and Errors

Suppose initial resource:

```json
{
  "status": "draft",
  "profile": {"name": "Lan", "phone": "0900"},
  "tags": ["gift", "fragile"],
  "optionalNote": "call first"
}
```

**Question 1.** What value of `phone` does Merge Patch `{"profile":{"name":"Mai"}}` leave behind? What happens if using JSON Patch `replace` at `/profile` with an object containing only `name`?

**Question 2.** Does Merge Patch `{"optionalNote":null}` create a `null` value or delete the field? If you want the field retained with value `null`, which approach should you use?

**Question 3.** Does Merge Patch `{"tags":["gift"]}` mean delete the second element or replace the whole array?

**Question 4.** JSON Patch `[{"op":"add","path":"/tags/-","value":"urgent"}]` is sent twice. What can the result be? Is it inherently idempotent?

**Question 5.** JSON Patch `[{"op":"remove","path":"/optionalNote"}]` succeeded. If resent identically later with no other client edits, what happens?

**Question 6.** A JSON Patch contains a `test` expecting status `draft`, yet status is already `submitted`. Will a `replace` operation **before `test`** be committed?

**Question 7.** A client sends PATCH with `Content-Type: application/json` to an endpoint supporting only `application/merge-patch+json` and `application/json-patch+json`. Must the server guess?

**Question 8.** A client GETs ETag `"rev-7"`, then someone else updates to `"rev-8"`. The client sends Merge Patch with `If-Match: "rev-7"`. Which error fits? Should the client immediately retry the old patch?

**Question 9.** An API requires clients to add field `middleName` with JSON value `null`. Why does Merge Patch not express this naturally?

**Question 10.** In JSON Patch `{"op":"replace","path":"/a~1b","value":5}`, which field on the root object is targeted?

**Question 11.** An API lets JSON Patch edit a roles array via `/roles/0`. If `roles` is actually an unordered set, what risk arises when another client adds a role?

**Question 12.** Why must the server still run schema, permission, and business validation after JSON Patch/JSON Merge Patch applies cleanly at the syntax level?

### Suggested Answers

1. Merge Patch **keeps `phone: "0900"`** due to recursive merge. JSON Patch replaces `/profile` with an object holding only `name`, so **`phone` is lost**.
2. Merge Patch **deletes `optionalNote`**. To keep the field present with JSON `null`, consider JSON Patch `replace`/`add` with `"value": null`, if schema permits.
3. **Replaces the entire `tags` array** with `["gift"]`; Merge Patch has no single-element deletion operation.
4. It can become `["gift","fragile","urgent","urgent"]`; appending with `add` is **not idempotent**.
5. `remove` on an absent path **fails**. The error contract may return `409` or `422` per policy, committing no other changes.
6. **No.** The entire JSON Patch must be an atomic change set; if `test` fails, commit nothing—even `replace` ops before it.
7. **No.** `application/json` specifies neither algorithm; the server should return **`415`** per contract instead of guessing.
8. **`412 Precondition Failed`**. The client should GET again and compare current state before deciding to issue a new patch.
9. In object Merge Patch, `null` signals **member deletion** rather than assigning JSON null; another format/action or field design is needed.
10. The field named **`a/b`**, because `~1` encodes `/` in JSON Pointer.
11. Indices can shift when set serialization/order changes; you may edit or delete **the wrong role**. Use IDs, membership sub-resources, or preconditions.
12. Patch algorithms only manipulate JSON structure; they **know nothing** about permissions, read-only fields, state transitions, tenants, money, or domain invariants.

## 18. Checklist When Publishing a PATCH Endpoint

- [ ] Defined **supported Content-Types**: Merge Patch, JSON Patch, or documented custom format.
- [ ] Consumers clearly distinguish the **HTTP PATCH method** from patch document formats.
- [ ] For Merge Patch, **null deletes fields** and **arrays replace wholesale**.
- [ ] For JSON Patch, `op`, `path`, `from`, `value`, and **operation order** are validated.
- [ ] JSON Pointers are escaped/decoded properly; indices are not used as IDs for unordered sets.
- [ ] Server forbids patching read-only, tenant, identifier, or sensitive fields.
- [ ] All operations and validations form **one atomic commit unit**; never persist half a patch.
- [ ] Strong ETag/`If-Match` or atomic revision checks guard concurrent updates.
- [ ] Errors `400`, `403`, `409`, `412`, `415`, `422`, `428` follow a consistent contract.
- [ ] Retry and idempotency behavior is specified per patch type, especially array edits.
- [ ] A reconciliation path exists when a client times out after a successful commit.
- [ ] Tested nested objects, omitted fields, `null`, empty arrays, bad indices, and failed `test` ops.
- [ ] Depth, op count, and body size limits exist, alongside mass-assignment/prototype-pollution defenses.
- [ ] Schema/API versioning accounts for legacy patch documents used by consumers.
- [ ] If advertising `Accept-Patch`, its value accurately matches the media types actually accepted.

**Conclusion:** JSON Merge Patch and JSON Patch both serve **partial resource updates**, yet carry different semantics. **Merge Patch** fits when clients mainly send properties needing new values, accept `null` as deletion, and replace arrays wholesale. **JSON Patch** fits when explicit ordered path operations, per-element array edits, moves/copies, or pre-edit value tests are needed. Whichever format you choose, APIs still need media-type contracts, validation, authorization, atomicity, ETag/If-Match, and proper retry design to keep multi-system updates safe, consistent, and compatible.