# Designing Full Replacement and Partial Updates with Optional Data

## 1. Problem: What Does an Omitted Field Mean?

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is a **communication contract between systems**. For update operations, the contract must specify not only data types, but also **the meaning of sent data, unsent data, and when changes take effect**. If these rules are unclear, two systems can both send valid JSON yet interpret it differently, leading to accidental data deletion or overwriting each other's changes.

Suppose a sales application stores a customer's notification preferences:

~~~json
{
  "emailEnabled": true,
  "smsEnabled": false,
  "language": "vi",
  "digestFrequency": "weekly",
  "quietHours": {
    "start": "22:00",
    "end": "07:00"
  }
}
~~~

The user only wants to **disable email**, so the app sends:

~~~json
{"emailEnabled":false}
~~~

How should the server interpret this?

1. **Replace the entire configuration** with the new object containing only `emailEnabled`, dropping or defaulting the other fields?
2. **Update only one field**, preserving `smsEnabled`, `language`, `digestFrequency`, and `quietHours`?
3. **Reject** because not enough fields were provided for a full update?

All three behaviors can appear in different APIs; the contract must state **method, media type, schema, and absent-field handling rules**. You cannot conclude the intent solely from the body being a JSON object.

### Learning Outcomes

After this lesson, learners should be able to:

- Distinguish **PUT** for setting/replacing resource state from **PATCH** for applying partial updates.
- Explicitly express **keep unchanged, set value, remove field, assign null, and reset to default**.
- Choose among **JSON Merge Patch**, **JSON Patch**, and custom update request designs.
- Design validation, field-level authorization, conflict handling, and compatibility.
- Prevent **lost updates**, **mass assignment**, array update bugs, and duplicate side effects.

## 2. Distinguishing Resource State from Change Instructions

There are two ways of thinking about an update request:

| Mental model | Question the request answers | Example |
| --- | --- | --- |
| **Desired state / replacement** | “After the request, what representation must the resource have?” | PUT full notification preferences |
| **Change instruction / patch** | “Which changes must be applied to the current state?” | PATCH only disabling email |

Example before state:

~~~json
{
  "emailEnabled": true,
  "smsEnabled": false,
  "language": "vi"
}
~~~

When using **PUT** with a complete representation:

~~~http
PUT /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/json

{
  "emailEnabled": false,
  "smsEnabled": false,
  "language": "vi"
}
~~~

The intent is to **set the managed configuration state** to the submitted full representation.

When using **PATCH** with an appropriate patch document:

~~~http
PATCH /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json

{"emailEnabled":false}
~~~

The intent is to **change only `emailEnabled`**. Fields absent from the patch stay unchanged per **JSON Merge Patch** rules.

**It is not that PUT cannot update a few attributes on a dedicated resource.** For example, PUT `/customers/CUS-81/preferences/email` with a complete representation of the **email preference resource** is still valid PUT. What matters is matching **the target URI and that resource's representation**, not counting how many fields are in the body.

## 3. PUT: Setting/Replacing the Target Resource State

### 3.1. Core Semantics

In HTTP, **PUT** requests creating or replacing the state of the **target resource** with the state defined by the request representation. Under HTTP semantics, PUT is **idempotent**: repeating the same state-setting intent has the same intended effect as once, even if operational responses or side effects differ.

A well-designed PUT contract must clarify:

1. **Target:** which URI is being updated?
2. **Full representation:** which state fields may the client set?
3. **Required fields:** are missing fields rejected, removed from state, or given defaults?
4. **Non-writable fields:** how are IDs, creation timestamps, versions, balances, or server-controlled statuses handled?
5. **Outcome:** newly created, replaced successfully, constraint violation, or version conflict?

For example, a customer preferences API may define the full **client-managed** state as:

| Field | Type | PUT rule |
| --- | --- | --- |
| `emailEnabled` | boolean | Required, accepts both `true` and `false` |
| `smsEnabled` | boolean | Required |
| `language` | string enum | Required, accepts only supported values |
| `digestFrequency` | string enum | Required |
| `quietHours` | optional object | If absent, means this setting is not configured |

A valid PUT request:

~~~http
PUT /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/json
If-Match: "preferences-v7"

{
  "emailEnabled": false,
  "smsEnabled": false,
  "language": "vi",
  "digestFrequency": "weekly"
}
~~~

In **this illustrative contract**, `quietHours` is an optional field in the full representation: **omitting it removes the quiet-hours configuration**. The remaining fields are required; if `language` is omitted, the server should reject per contract instead of silently keeping the old `language`.

### 3.2. “Full Update” Does Not Mean Clients Write Every Database Column

The server may own fields such as:

- `id`, `createdAt`, `updatedAt`.
- `version`, ETag, or sync timestamps.
- Access permissions, risk scores, payment statuses.
- Values computed from other systems.

Those fields may appear in **responses**, yet need not appear in **PUT requests**. “Full” here means **the full client-replaceable representation of the published resource**, not a 1:1 mirror of an internal entity.

If you want clients to edit only a group of fields, designing **a sub-resource with clear boundaries** is often safer than forcing PUT on a huge object full of server-managed fields.

### 3.3. PUT Can Create New Resources If the Contract Allows

With a client-known URI:

~~~http
PUT /v1/customers/CUS-81/preferences HTTP/1.1
Content-Type: application/json

{
  "emailEnabled": true,
  "smsEnabled": false,
  "language": "vi",
  "digestFrequency": "weekly"
}
~~~

If the resource does not exist yet and the server **allows PUT creation**, the appropriate success response is **201 Created**. If it already existed and was replaced, return **200 OK** with a body or **204 No Content**. If the API **forbids clients from creating this resource**, publish how non-existent resources are handled.

### 3.4. Common Mistake: Using PUT Like PATCH Without Stating So

Do not design PUT to mean “any omitted field is kept unchanged” while calling it **full replacement**. That leaves clients uncertain whether omitting a field **keeps**, **deletes**, or **defaults** it, especially as the schema evolves.

If a legacy API has custom PUT rules, **document them accurately**, test them, and consider improving them in a later version. Never assume every PUT server implements full-replacement semantics identically.

## 4. PATCH: Describing and Applying Partial Changes

**PATCH** sends a document instructing how to modify the target resource. PATCH is not inherently idempotent; that depends on **the specific modification operations** defined.

Example:

~~~http
PATCH /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
If-Match: "preferences-v7"

{"emailEnabled":false}
~~~

Here `Content-Type` does not just say the body is JSON. It states **how to apply the patch**. Common formats:

| Format | Media type | Body represents | Highlights |
| --- | --- | --- | --- |
| **JSON Merge Patch** | `application/merge-patch+json` | An object describing structural changes; null means remove member | Easy to write when mostly updating fields |
| **JSON Patch** | `application/json-patch+json` | An array of `add`, `remove`, `replace`, `move`, `copy`, `test` ops | Separates delete from setting null; supports array ops and conditions |
| **Custom PATCH** | API-defined media type/contract | A custom schema, e.g., `set`/`unset`/field mask | Can fit domain needs yet requires full documentation |

Sending a JSON body with `Content-Type: application/json` **does not automatically make the server apply JSON Merge Patch**. Semantics must be explicitly agreed upon. If the server publishes support for only one patch media type and the client sends another, **415 Unsupported Media Type** is typically appropriate.

### 4.1. Publishing Supported Patch Formats

A server can use the `Accept-Patch` response header to advertise supported patch media types, for example:

~~~http
OPTIONS /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content
Allow: GET, PUT, PATCH, OPTIONS
Accept-Patch: application/merge-patch+json, application/json-patch+json
~~~

This example assumes the server genuinely supports both formats. Do not advertise `Accept-Patch` for unimplemented formats. Some APIs support only one patch format to reduce complexity.

## 5. Four States of an Optional Field: Omitted, Valued, Null, Deleted

The most frequent source of update-API bugs is failing to distinguish **a property's state** from **the intent to change that property**.

### 5.1. For Resource Representations

Suppose a `nickname` field can appear as:

~~~json
{"nickname":"An"}
~~~

~~~json
{"nickname":null}
~~~

~~~json
{}
~~~

These three representations are **has string**, **has JSON null value**, and **lacks the `nickname` property**. They only carry the same meaning if **the contract explicitly defines them so**.

### 5.2. For Update Requests, There Is Also the “Unchanged” Intent

A partial-update API often needs to distinguish:

| Caller intent | Example | Desired outcome |
| --- | --- | --- |
| **Keep unchanged** | Omit `nickname` in patch | Current nickname untouched |
| **Set a value** | `"nickname":"An"` | Assign nickname = “An” |
| **Remove/clear** | Deletion op defined by media type | No longer has nickname or reset to unset state |
| **Assign literal null** | Field present with JSON null value, if patch format distinguishes it | New state contains `"nickname":null` |

The two intents **remove property** and **set property to null** can differ. Not every patch format can express both.

### 5.3. “Optional in Schema” Does Not Mean “Unchanged When Absent”

In JSON Schema, `required` governs whether a property must appear in an object. Yet JSON Schema **does not itself define** how omitting a field in PUT/PATCH updates a resource.

Those semantics belong to **method, media type, and business contract**:

- For **PUT replacement**, an omitted optional field can be part of the desired state: **no longer having that property**.
- For **JSON Merge Patch**, an omitted property in the patch object usually means **keep the target field unchanged**.
- For **JSON Patch**, only paths referenced by operations are affected.

## 6. JSON Merge Patch: Omitted Field = Unchanged, Null = Remove

**JSON Merge Patch (RFC 7396)** expresses changes as a JSON document, usually an object. For **an object patch**:

1. If a key is not sent, the corresponding target member **remains unchanged**.
2. If a key has a non-null value, that value is applied; for nested objects, merge rules apply recursively.
3. If a key has `null`, the matching member in target **is removed** if present.
4. **Arrays are replaced as a single value**, not merged element-by-element by ID.

### 6.1. Updating One Field Without Losing Others

Before state:

~~~json
{
  "emailEnabled": true,
  "smsEnabled": false,
  "language": "vi",
  "digestFrequency": "weekly"
}
~~~

Patch:

~~~http
PATCH /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json

{"emailEnabled":false}
~~~

After state:

~~~json
{
  "emailEnabled": false,
  "smsEnabled": false,
  "language": "vi",
  "digestFrequency": "weekly"
}
~~~

Only `emailEnabled` changes because the other fields are absent from the patch.

### 6.2. Deleting an Optional Field Using Null

Before state:

~~~json
{
  "language": "vi",
  "quietHours": {
    "start": "22:00",
    "end": "07:00"
  }
}
~~~

Patch:

~~~http
PATCH /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json

{"quietHours":null}
~~~

After state:

~~~json
{"language":"vi"}
~~~

In Merge Patch, `null` here **is not a request to assign JSON null**, but rather to **delete the `quietHours` member**. Therefore this format is unsuitable if you need to set a **meaningful standalone null** for a property that must remain in the representation.

### 6.3. Nested Objects Are Merged, Not Replaced Wholesale by Default

Before state:

~~~json
{
  "quietHours": {
    "start": "22:00",
    "end": "07:00"
  }
}
~~~

Patch:

~~~json
{"quietHours":{"start":"23:00"}}
~~~

Merge Patch result:

~~~json
{
  "quietHours": {
    "start": "23:00",
    "end": "07:00"
  }
}
~~~

**Do not assume** `end` is deleted merely because it is absent in the nested patch object. If business rules treat both times as always updated together, the server must validate the **post-merge** state and may define a dedicated operation.

### 6.4. Arrays Are Replaced Wholesale

Before state:

~~~json
{"notificationDays":["mon","wed","fri"]}
~~~

Patch:

~~~json
{"notificationDays":["tue","thu"]}
~~~

After state:

~~~json
{"notificationDays":["tue","thu"]}
~~~

There is no automatic element-level “change only Wednesday to Thursday” operation. For lists edited frequently by multiple clients, replacing the whole array risks **lost updates**; consider JSON Patch with version preconditions or dedicated sub-resources with their own IDs.

### 6.5. Merge Patch Need Not Always Have an Object at Root

Per RFC 7396, if the entire patch **is not an object**, it can represent **replacing the entire target** with that value. For APIs requiring the root resource to always be an object, the server should check and reject mismatched patch types rather than accidentally turning a config into a string or array.

## 7. JSON Patch: Explicit Operations on Data Paths

**JSON Patch (RFC 6902)** has a body that is an **array of operations**. Each operation specifies an op type and a **JSON Pointer** path.

Example:

~~~http
PATCH /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/json-patch+json
If-Match: "preferences-v7"

[
  {"op":"replace","path":"/emailEnabled","value":false},
  {"op":"remove","path":"/quietHours"}
]
~~~

Effect:

- `replace` replaces an existing field with a new value.
- `remove` deletes a field.

Here, **deleting a property** uses `remove`, not null. If the contract/schema permits null values:

~~~json
[
  {"op":"replace","path":"/nickname","value":null}
]
~~~

is a command to **set null** on an existing property; different from `remove`. If the property does not exist yet, `add` may be needed instead of `replace`, since `replace` requires the target path to exist.

### 7.1. Primary Operations

| Operation | Brief meaning | Example |
| --- | --- | --- |
| `add` | Add a value at path; for objects, creates or replaces member | `{"op":"add","path":"/nickname","value":"An"}` |
| `remove` | Remove value at path | `{"op":"remove","path":"/nickname"}` |
| `replace` | Replace existing value at path | `{"op":"replace","path":"/emailEnabled","value":false}` |
| `move` | Move value from `from` to `path` | Useful when reorganizing objects/arrays |
| `copy` | Copy value from `from` to `path` | Not suitable for every domain |
| `test` | Compare value at path against expected value; fail if mismatch | `{"op":"test","path":"/language","value":"vi"}` |

Not every structurally valid operation should be permitted on every business field. For instance, moving `customerId` or copying `role` may be forbidden by field-level authorization.

### 7.2. JSON Pointer and Nested Paths

A path like `/quietHours/start` targets the `start` field inside `quietHours`. In JSON Pointer:

- `~1` represents `/` inside a field name.
- `~0` represents `~` inside a field name.

For example, if an object has key `a/b`, the right path is `/a~1b`, not `/a/b`. The server must use a standards-compliant JSON Pointer parser instead of splitting paths on `/` and ignoring escaping.

### 7.3. Arrays and Idempotency

JSON Patch supports array operations by index and `-` to append to the end of an array:

~~~json
[
  {"op":"add","path":"/notificationDays/-","value":"sun"}
]
~~~

If this patch is re-applied, `sun` can be **appended again**. Thus PATCH is **not idempotent by default**, even though a patch containing only fixed-value `replace` ops often has repeatable effects.

Index-based operations like `/items/1` can hit the wrong item if someone else inserted, removed, or reordered the array. When items have business identities, consider a sub-resource endpoint:

~~~http
PATCH /v1/orders/ORD-42/items/LINE-2 HTTP/1.1
Content-Type: application/merge-patch+json

{"quantity":3}
~~~

This design does not fit every array type, yet is usually easier to control when multiple clients update individual items.

### 7.4. `test` and Atomic Application Requirements

Example:

~~~json
[
  {"op":"test","path":"/language","value":"vi"},
  {"op":"replace","path":"/language","value":"en"}
]
~~~

If `test` fails, the patch must not proceed leaving partial changes. Per PATCH semantics, the server must apply **the entire change set atomically** to the patched resource, never letting consumers observe a half-applied state. When workflows trigger side effects across multiple systems, atomicity of the resource update **does not by itself guarantee** external systems roll back.

`test` is useful when conditions live inside the document; **ETag/If-Match** remains the standard mechanism to guard **the entire resource version** against concurrent modification.

## 8. When to Choose PUT, Merge Patch, JSON Patch, or a Dedicated Command?

| Situation | Option to consider | Why |
| --- | --- | --- |
| Client manages a small config with clear representation | **PUT** | Transmits complete desired state; easy to reason about idempotency |
| Changing only a few scalar attributes | **JSON Merge Patch** | Concise body; omitted fields stay unchanged |
| Must distinguish setting null from deleting a field | **JSON Patch** or custom patch schema | `replace null` and `remove` are distinct operations |
| Must manipulate arrays with explicit preconditions | **JSON Patch** + precondition, or sub-resources | Fine-grained operations and overwrite protection |
| Client needs to replace a bounded list wholesale | **PUT** or Merge Patch replacing array | Clear post-update representation |
| Updating line items by ID | **PATCH/PUT** on sub-resource | Avoids brittle array indices |
| Cancel order, capture payment, close ledger, approve | **POST action/operation resource** | Conditioned operations with side effects, not plain field edits |
| Updating fields in protobuf/gRPC | Request with **FieldMask** or explicit presence semantics | Avoids treating omitted scalars as requests to write default values |

**Do not use a generic “edit any field” PATCH endpoint for workflow-controlled transitions.** Statuses such as `paid`, `approved`, or `shipped` may need to originate from dedicated business operations with their own authorization and validation.

## 9. Optional Fields Must Not Be Accidentally Cleared When Mapping to Code

Even with a sound contract, how the server decodes requests can erase the meaning of “field omitted”.

### 9.1. Bug: Turning Missing into Null

Suppose JSON Merge Patch:

~~~json
{"emailEnabled":false}
~~~

If code deserializes into an object with nullable fields and runs:

~~~text
preferences.emailEnabled = request.emailEnabled
preferences.smsEnabled = request.smsEnabled
preferences.language = request.language
preferences.quietHours = request.quietHours
~~~

where unsent fields default to `null`, the server can **accidentally wipe data**.

To handle this properly, the input layer must preserve **field presence**:

~~~text
if fieldIsPresent(patch, "emailEnabled"):
    preferences.emailEnabled = patch["emailEnabled"]

if fieldIsPresent(patch, "language"):
    validateAndAssign(patch["language"])
~~~

This is illustrative pseudocode; in Merge Patch, if a field is `null`, you must also apply **member deletion** rules rather than unconditionally assigning null.

### 9.2. Values `false`, `0`, and Empty String Are Not Missing

Wrong:

~~~text
if patch.emailEnabled:
    preferences.emailEnabled = patch.emailEnabled
~~~

When the caller sends `false`, the condition does not run and the server **never disables email**.

Similarly, truthiness-based defaulting can overwrite a valid `0` with another default. Check **whether the field is present**, then validate the value:

~~~text
if hasOwnField(patch, "emailEnabled"):
    requireBoolean(patch["emailEnabled"])
    preferences.emailEnabled = patch["emailEnabled"]
~~~

For empty strings, make a business decision: is it a valid value, a deletion request, or invalid? Never lump `""`, `null`, `false`, and `0` into one state.

### 9.3. Protobuf/gRPC and FieldMask

In RPC/gRPC, many Protobuf scalar fields return **default values** when omitted, depending on presence rules/edition/runtime. If an update request contains only a `Preferences` message, the server struggles to tell if the caller meant:

- Keep `email_enabled` unchanged.
- Or set `email_enabled = false`?

A common design uses **FieldMask** to specify which fields are updated:

~~~proto
syntax = "proto3";

import "google/protobuf/field_mask.proto";

message Preferences {
  bool email_enabled = 1;
  bool sms_enabled = 2;
  string language = 3;
}

message UpdatePreferencesRequest {
  string customer_id = 1;
  Preferences preferences = 2;
  google.protobuf.FieldMask update_mask = 3;
}
~~~

When `update_mask` lists `email_enabled`, the server knows the caller wants to **update that field**, even if the new value is `false`. When a field is absent from the mask, the server keeps it unchanged per contract. Clearly document semantics for defaults, nested paths, clear operations, and non-updatable fields.

**FieldMask does not perform validation or authorization**; the server must still enforce scope, field allowlists, and versions.

## 10. Validation: Checking Both the Patch Request and the Final State

For partial updates, validation must occur at **two points**:

1. **Before applying:** is the patch document syntactically and structurally valid? Are the fields/paths writable? Do changed values match expected types and formats?
2. **After applying:** does the resulting state satisfy **global business invariants**?

For example, a resource has:

~~~json
{
  "quietHours": {
    "start": "22:00",
    "end": "07:00"
  }
}
~~~

If the client sends Merge Patch:

~~~json
{"quietHours":{"end":null}}
~~~

the post-merge state lacks `end`. If the contract states “whenever `quietHours` exists, **both `start` and `end` must be present**”, the server must **reject the entire patch** rather than saving incomplete data merely because the patch JSON was valid.

### 10.1. Avoid Using Create-Schema to Force Patches to Include All Fields

If the creation schema requires:

~~~json
{
  "required": ["emailEnabled","smsEnabled","language"]
}
~~~

do not reuse that exact schema to force **Merge Patch** to send all three fields; a patch modifying only `emailEnabled` is valid under partial-update semantics.

A controllable architecture:

~~~text
parse request media type
    |
    v
validate patch syntax + allowed paths
    |
    v
load current resource + check If-Match
    |
    v
apply patch to a working copy
    |
    v
validate final resource + business invariants
    |
    v
commit atomically + generate ETag
    |
    v
return response
~~~

This diagram is simplified; in practice, ensure version checks and commits occur within **an appropriate concurrency boundary** to avoid race conditions.

### 10.2. Validation Beyond Schema

Examples:

- `language` must belong to the supported set.
- `quietHours.start` and `quietHours.end` must follow time formatting and business rules.
- Digest frequency may be restricted by user or region.
- Disallow disabling mandatory security notifications via general preferences.
- Disallow one tenant from updating another tenant's resource.
- `paid` status must come from payment verification, not arbitrary requests.

JSON Schema validates **data shape**; it cannot replace business validation, consistency checks, or object-level authorization.

## 11. Error Responses and HTTP Status Codes on Updates

| Status | Possible situation | How client handles it |
| --- | --- | --- |
| **200 OK** | PUT/PATCH completed, returning new representation | Use new body and ETag |
| **204 No Content** | Update completed, no body needed | Do not parse JSON body; use new headers if any |
| **201 Created** | PUT created a previously absent resource, when contract permits | Record URI and resource state |
| **400 Bad Request** | Malformed JSON/patch document syntax | Fix request |
| **401/403** | Missing auth or unauthorized to update | Handle auth and permissions |
| **404 Not Found** | Target not found or policy hides existence | Check URI/permissions |
| **405 Method Not Allowed** | Endpoint does not support PUT/PATCH | Check contract and `Allow` |
| **409 Conflict** | Business state conflict | Re-read state and handle |
| **412 Precondition Failed** | `If-Match` does not match current version | Re-read, compare, and re-decide |
| **415 Unsupported Media Type** | PATCH sent an unsupported format | Use published media type |
| **422 Unprocessable Content** | Syntactically valid body violates content constraints | Fix values or field relationships |
| **428 Precondition Required** | API requires conditional requests yet client omitted precondition | Fetch ETag and send `If-Match` |
| **429/503** | Quota or overload | Bounded retry per policy; watch side effects |

Never collapse all invalid cases into **500**. Error responses should cite **field/path and stable error codes** without exposing sensitive data.

Example validation response using Problem Details:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/invalid-preferences",
  "title":"Invalid preferences",
  "status":422,
  "errors":[
    {
      "path":"/quietHours/end",
      "code":"REQUIRED_WHEN_QUIET_HOURS_PRESENT",
      "message":"end is required when quietHours is configured."
    }
  ]
}
~~~

`errors` and `path` here are **API-defined extensions**; they are not mandatory Problem Details fields. For patches, error paths may point into the **resulting state** rather than a path literally present in the patch body, so clarify how paths are interpreted.

## 12. Concurrent Updates: Preventing Lost Updates with ETag and If-Match

### 12.1. Overwrite Bug Between Two Clients

Initial state:

~~~json
{"emailEnabled":true,"language":"vi"}
~~~

Clients A and B both read version `v7`:

1. A wants `emailEnabled = false`.
2. B wants `language = en`.
3. A sends PUT from snapshot v7 and succeeds.
4. B sends PUT from snapshot v7, still carrying `emailEnabled = true`, **overwriting** A's change.

This is a **lost update**. PATCH changing only relevant fields reduces risk on disjoint edits, yet **does not eliminate all conflicts**. Two PATCHes editing `language` or replacing the same array still overwrite each other.

### 12.2. Conditional Updates with Strong ETags

Server responds to GET:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "preferences-v7"

{"emailEnabled":true,"language":"vi"}
~~~

A sends:

~~~http
PATCH /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
If-Match: "preferences-v7"

{"emailEnabled":false}
~~~

Server validates matching ETag, applies change, and returns new ETag:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "preferences-v8"

{"emailEnabled":false,"language":"vi"}
~~~

B still uses `If-Match: "preferences-v7"`; server detects the change and can return:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "title":"Resource version changed",
  "status":412,
  "detail":"Read the current resource and re-evaluate the update."
}
~~~

B should read the new state, compare against its original intent, and issue an appropriate request against the current version.

### 12.3. Details to Get Right

- ETag is a **server-issued validator**, not a client-chosen version number.
- `If-Match` uses **strong comparison**; weak ETags cannot satisfy strong match preconditions.
- ETag checking and writing must be coordinated **atomically at an appropriate storage boundary**, avoiding “checked first, then someone else updated before commit”.
- If the server requires conditional updates and the client omits `If-Match`, use **428 Precondition Required** per API policy.
- `If-None-Match: *` can enforce **create only if absent**, if supported by the endpoint.
- **412** means an HTTP precondition failed; **409** usually covers other business-state conflicts—do not conflate the two.

**ETag does not automatically resolve conflicts across multiple downstream systems.** It controls versions of the resource exposed by the endpoint and guards against concurrent updates per contract.

## 13. Idempotency, Retries, and Uncertain Outcomes

A client sending an update request may hit a **timeout after the server already committed**. Not receiving a response **does not prove** the change did not happen.

### 13.1. PUT and Certain PATCHes Can Retry More Safely

With PUT setting a fixed configuration:

~~~http
PUT /v1/customers/CUS-81/preferences HTTP/1.1
Content-Type: application/json

{"emailEnabled":false,"smsEnabled":false,"language":"vi","digestFrequency":"weekly"}
~~~

Repeating the same request usually has the **same desired effect** on the managed state. However, when using `If-Match`, a retry after commit may receive **412** because the ETag changed; clients must query the outcome rather than assuming 412 proves the change never happened.

With Merge Patch setting a scalar to a fixed value:

~~~json
{"emailEnabled":false}
~~~

repeating usually keeps false. Yet PATCH **has no general idempotency guarantee**: a custom patch `{"incrementBy":1}` or JSON Patch appending to an array can increment/append multiple times.

### 13.2. Business Side Effects Can Make “Writing Identically” Dangerous

If changing `notificationEnabled` also triggers:

- Sending a welcome email.
- Creating a recurring schedule.
- Calling a marketing system.
- Publishing events to update downstream consumers.

then the server must define when events fire: **per HTTP request**, or **only on actual state transitions**? If an operation has non-repeatable side effects, deduplication or a dedicated action model is needed.

### 13.3. Policy-Guided Retries

Before retrying, verify:

1. Is the specific method/patch safe to reapply?
2. Did the prior request include **If-Match**, operation ID, or a supported idempotency key?
3. Might the server have committed while the response was lost?
4. Is there an endpoint to query current state, audit logs, or operation outcomes?
5. Are backoff, jitter, deadlines, rate limits, and retry caps in place?

**Never retry infinitely**, as it adds load when the server is already slow. For payments, approvals, or cancellations, consider an **operation resource** with explicit idempotency and status instead of letting clients patch an arbitrary field.

## 14. Field-Level Authorization and Preventing Mass Assignment

An API must not let clients PATCH any path merely because the parser understands JSON Patch.

Example account read response:

~~~json
{
  "id":"CUS-81",
  "displayName":"Nguyen An",
  "emailVerified":true,
  "creditLimitMinor":5000000,
  "loyaltyTier":"silver"
}
~~~

The client may be allowed to edit `displayName`, yet **must not self-write** `emailVerified`, `creditLimitMinor`, or `loyaltyTier`.

Danger if the server binds every JSON field onto the entity:

~~~http
PATCH /v1/customers/CUS-81 HTTP/1.1
Content-Type: application/merge-patch+json

{"displayName":"An","creditLimitMinor":999999999}
~~~

Proper design requires:

- **Allowlisting writable fields** per endpoint and caller permissions.
- **Separate schemas** for PUT, Merge Patch, and JSON Patch requests when supported.
- Validating JSON Patch paths before applying, including nested paths.
- Preventing **null/remove** from deleting required or administrative fields.
- Enforcing **tenant and object-level authorization** before reading/writing the target resource.
- Never serializing the full database model and reusing it as the update input schema.

For JSON Patch, also control `from` in `move`/`copy` to avoid reading or moving data from restricted regions. Some paths may be valid JSON Pointers yet **forbidden by business rules**.

## 15. Arrays, Nested Objects, and Updates That Need Remodeling

### 15.1. Replacing Whole Arrays Can Overwrite Others' Intent

Suppose:

~~~json
{"tags":["priority","gift"]}
~~~

A wants to add `fragile`; B wants to remove `gift`. If both build new arrays from the stale snapshot and send patches replacing the whole array, the later request drops the earlier one's change.

Design options:

1. Use `If-Match` to catch stale versions and require client reconciliation.
2. When elements have durable identities, expose **sub-resources** such as `/orders/ORD-42/items/LINE-2`.
3. If an array is a simple set, expose **add/remove operations by value ID** with clear idempotency; do not treat array indices as identity.
4. For index-based JSON Patch, use preconditions to avoid mutating shifted positions.

### 15.2. Nested Objects Need Validation Boundaries

With Merge Patch:

~~~json
{"shippingAddress":{"city":"Hanoi"}}
~~~

if `shippingAddress` already exists, other child fields are normally **preserved**. Yet if business rules require an address to have `line1` and `countryCode`, the server must validate the **post-merge object**; when `shippingAddress` did not exist yet, this patch lacks enough data to create a valid object.

### 15.3. When an Update Is Actually a Command

Example:

~~~http
PATCH /v1/orders/ORD-42 HTTP/1.1
Content-Type: application/merge-patch+json

{"status":"paid"}
~~~

This design lets clients **self-declare payment succeeded**. To collect funds, expose an operation such as creating a `payment capture` or payment-provider confirmation, with its own permissions, state machine, and idempotency.

**Do not force every business operation into PATCH just to “keep the API CRUD-like”.** Resource/operation models must reflect actual semantics.

## 16. Version Compatibility with Optional Fields and Update Semantics

Schema changes can break consumers even when only adding an optional field.

### 16.1. Adding a New Field Under PUT Replacement

Version 1 has:

~~~json
{"emailEnabled":true,"smsEnabled":false}
~~~

A new version adds:

~~~json
{"emailEnabled":true,"smsEnabled":false,"language":"vi"}
~~~

If an older client reads partially or sends PUT with only the representation it knows, `language` may be omitted. Under replacement semantics, the server might **delete/default the new field**. This risks **older clients accidentally erasing newer data**.

Pick a strategy:

- Version the new PUT and schema explicitly, with a migration plan.
- Let clients edit stable **sub-resources**.
- Use PATCH for independent field updates, keeping absent fields untouched.
- Require `If-Match` to catch stale snapshots.
- Clearly document server-managed vs. client-settable fields.

Do not merely add a field and assume it is safe for older PUT clients because it is optional.

### 16.2. Adding an Optional Field to PATCH

In an object Merge Patch, **omitting the new field** keeps it unchanged. This is usually friendlier to older consumers, yet still verify:

- Do older clients have overly strict response parsers?
- Did the server add cross-field validation that breaks legacy patches?
- Does the new field alter the meaning of existing fields?
- Does a new default introduce side effects or change behavior?

### 16.3. Changing Null Semantics Is a Breaking Change

If `"nickname":null` in a custom PATCH initially meant “delete nickname”, and a later version turns it into “keep unchanged”, older clients will misbehave. Never change **missing/null/clear** rules without announcements and versioning plans.

### 16.4. Keep Media Types and Formats Stable

Clients sending Merge Patch cannot automatically be interpreted as JSON Patch. When changing formats, announce media types, update OpenAPI/SDKs, and test across consumer versions. Never accept `application/json` indiscriminately and guess formats from uncontracted body shapes.

## 17. Complete Example: Notification Preferences Update Contract

### 17.1. Resource Model

URI:

~~~text
/v1/customers/{customerId}/preferences
~~~

Read representation:

~~~json
{
  "emailEnabled": true,
  "smsEnabled": false,
  "language": "vi",
  "digestFrequency": "weekly",
  "quietHours": {
    "start": "22:00",
    "end": "07:00"
  }
}
~~~

Conventions:

- `emailEnabled`, `smsEnabled`, `language`, and `digestFrequency` are **required fields** of the replaceable representation.
- `quietHours` may be **absent**; when present, it must include valid `start` and `end`.
- Clients must not edit `customerId`, `createdAt`, or permission fields.
- Server supports PUT and **JSON Merge Patch**. Do not assume JSON Patch unless published.
- Write operations require **If-Match**; missing precondition can return **428** per policy.

### 17.2. Current GET

~~~http
GET /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "preferences-v7"

{
  "emailEnabled": true,
  "smsEnabled": false,
  "language": "vi",
  "digestFrequency": "weekly",
  "quietHours": {"start":"22:00","end":"07:00"}
}
~~~

### 17.3. PUT Full Desired State

~~~http
PUT /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/json
If-Match: "preferences-v7"

{
  "emailEnabled": false,
  "smsEnabled": false,
  "language": "vi",
  "digestFrequency": "daily"
}
~~~

`quietHours` is omitted, so it is **removed from the new state** per this PUT contract. `emailEnabled` and `digestFrequency` take new values. Appropriate response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "preferences-v8"

{
  "emailEnabled": false,
  "smsEnabled": false,
  "language": "vi",
  "digestFrequency": "daily"
}
~~~

### 17.4. PATCH Changing Only One Field

Another client GETs ETag `"preferences-v8"` and wants only to enable SMS:

~~~http
PATCH /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
If-Match: "preferences-v8"

{"smsEnabled":true}
~~~

The server verifies permissions, ETag, and validation, then updates `smsEnabled`; all other fields stay unchanged. If no body is needed, return:

~~~http
HTTP/1.1 204 No Content
ETag: "preferences-v9"
~~~

**204 has no response body.** Clients use the new ETag per convention or GET again to fetch the updated representation.

### 17.5. Invalid Requests

Type mismatch:

~~~http
PATCH /v1/customers/CUS-81/preferences HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "preferences-v9"

{"smsEnabled":"false"}
~~~

`"false"` is a **string**, not JSON boolean `false`. The server must report a validation error rather than silently coercing types unless permitted by contract.

Deleting a required field:

~~~http
PATCH /v1/customers/CUS-81/preferences HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "preferences-v9"

{"language":null}
~~~

Under Merge Patch, this command **deletes `language`**; because the representation always requires a language, **the resulting state is invalid** and the server must reject the entire patch rather than saving a resource missing a required field.

### 17.6. Incomplete PUT Rule

~~~http
PUT /v1/customers/CUS-81/preferences HTTP/1.1
Content-Type: application/json
If-Match: "preferences-v9"

{"emailEnabled":false}
~~~

Under the published contract, this PUT request is **incomplete** because required fields are missing. It must be rejected, **never secretly processed like PATCH**. That ensures clients clearly understand which method to use.

## 18. Contract Testing with Optional Data and Concurrency

| Scenario | What to verify |
| --- | --- |
| PUT with all fields | Resource after update matches desired representation per contract |
| PUT missing required field | Rejected; old field not silently preserved |
| PUT omitting optional field | Field removed/reset per published semantics |
| Merge Patch omitting field | Old field kept unchanged |
| Merge Patch sending `false` | False applied; not treated as missing |
| Merge Patch sending `0` | Zero range-checked and applied if valid |
| Merge Patch sending `null` on optional field | Field removed per Merge Patch |
| Merge Patch sending `null` on required field | Patch rejected due to invalid resulting state |
| Merge Patch nested object updating one field | Omitted nested fields kept unchanged |
| Merge Patch array | Array replaced as a single value |
| JSON Patch `replace null` vs. `remove` | Setting null differs from deleting field if JSON Patch supported |
| JSON Patch with forbidden path/operation | No partial changes committed |
| Two clients using same ETag | One succeeds; the one using stale ETag rejected per precondition |
| Write request missing If-Match when required | Returns `428` or contract-defined response |
| Timeout after commit | Client can query/verify outcome; retries create no duplicate side effects |
| Updating server-managed field | Rejected even though field appears in GET response |
| Updating another tenant's resource | Does not bypass object-level authorization |
| Server adds new field; old client PUT/PATCH | No unplanned data loss under compatibility plan |

Verify **response codes, new ETags, final persisted state, side effects, and audit events**. Checking only HTTP 200 without verifying which fields were kept/deleted is insufficient for update logic.

## 19. Self-Check Exercises

### Question 1 — PUT or PATCH?

A client reads a 5-field config and wants to change only `emailEnabled`. When should PUT be used and when PATCH?

**Hint:** If the client holds the full representation and intends to set the entire state, PUT fits. If changing only one field while keeping others intact, PATCH with an explicit media type and contract is usually safer.

### Question 2 — Missing vs. Null

With Merge Patch, do these two bodies differ?

~~~json
{}
~~~

~~~json
{"nickname":null}
~~~

**Hint:** Yes. An empty object makes no changes; `nickname:null` requests deleting the `nickname` member from the target.

### Question 3 — Assigning Literal Null

An API needs to store `"nickname":null` as a state distinct from nickname deleted. Should Merge Patch `{"nickname":null}` be used to assign null?

**Hint:** No; in Merge Patch, null signals member removal. Use JSON Patch `replace`/`add` with `value:null` or a custom schema separating set/unset.

### Question 4 — False Bug

A server checks `if (request.emailEnabled)` before updating. Why can clients never turn off email?

**Hint:** `false` fails truthiness checks; check **field presence** first, then process the boolean.

### Question 5 — Nested Object Validation

`quietHours` requires both `start` and `end`. A client sends Merge Patch `{"quietHours":{"start":"23:00"}}` on a resource that already has both fields. Is the result valid?

**Hint:** Under recursive merge, `end` is preserved; the state can be valid if time rules allow. If `quietHours` did not exist before, post-merge validation must run and may reject missing `end`.

### Question 6 — Lost Update

A and B read ETag `v7`. A updates email successfully and receives `v8`. B sends PUT with `If-Match: v7`. What must the server do?

**Hint:** The precondition fails, so return **412 Precondition Failed**, prompting B to re-read and re-evaluate against the new version.

### Question 7 — Arrays and Retries

A JSON Patch `add` to `/tags/-` times out. Should the client blindly resend the same patch?

**Hint:** No. The first attempt may have added the element; retrying can append a duplicate. Check current state, use preconditions, or expose an idempotent operation by explicit ID.

### Question 8 — Field Update Security

A Merge Patch body is valid JSON containing `{"creditLimitMinor":999999999}`. Can it be accepted because the schema parser reads it?

**Hint:** No. The server needs a writable-field allowlist, authorization, and business rules—never letting clients edit server-managed fields.

## 20. Update API Design Checklist

- [ ] Clearly defined **target resource**, replaceable representation, and client write permissions.
- [ ] Selected **PUT** for full desired-state replacement or **PATCH** for partial changes with a published media type.
- [ ] For PUT, all required fields are checked; omitted optional fields have clear semantics.
- [ ] For PATCH, **omitted**, **set value**, **delete**, and **assign null** are distinguished when needed by contract.
- [ ] Never confuse **JSON Merge Patch null = remove** with assigning JSON null.
- [ ] If using JSON Patch, valid ops/paths, array replacement behavior, and atomic application are enforced.
- [ ] Parsers/servers preserve **field presence**; handle `false`, `0`, and empty strings accurately.
- [ ] Separate schemas and validations for create, replacement, and patch; validate state **after update**.
- [ ] Disallow editing server-managed fields; enforce **field-level and object-level authorization**.
- [ ] Enforce **concurrency** control via ETag/`If-Match` or equivalent when needed.
- [ ] Distinguish validation errors, missing preconditions, version conflicts, and business conflicts.
- [ ] Array/nested-object updates avoid accidental deletions or lost updates; consider ID-addressed sub-resources.
- [ ] Retries and timeouts never trigger duplicate side effects; status verification paths exist after network drops.
- [ ] Changes to optional fields, defaults, null semantics, and schemas have legacy compatibility plans.
- [ ] Tested **missing/null/value/clear**, concurrent updates, post-commit errors, and disallowed payloads.

---

**Key takeaway:** **PUT** expresses the full desired state of the target resource; **PATCH** expresses partial changes per a **published patch format**. With optional data, what matters is not only whether a property may be missing or null, but **what missing means, what null means, and whether the client intends deletion**. Sound design combines **post-update schema and business validation, write authorization, ETag/If-Match, idempotency, and compatibility rules**, so small edits never silently lose data or trigger business bugs across integrated systems.