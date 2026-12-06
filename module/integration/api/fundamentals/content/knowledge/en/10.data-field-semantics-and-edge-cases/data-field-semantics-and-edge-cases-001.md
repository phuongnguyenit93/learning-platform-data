# Distinguishing Missing Fields, Null, Empty Strings, Empty Lists, and Zero

## 1. Why Can an “Empty” Value Break an API Contract?

In system integration, an API is a **communication contract**: the sender and the receiver must agree not only on field names and types, but also on the meaning of each data state. A field that is omitted from JSON, present with `null`, an empty string, an empty list, or the number `0` can lead to five completely different actions.

Suppose a CRM system allows updating a customer profile:

- Omitting the **nickname** field: keep the current nickname unchanged.
- Sending **"nickname": null**: the user intentionally clears the nickname.
- Sending **"nickname": ""**: invalid input because a submitted nickname must have content.
- Sending **"tags": []**: remove all customer tags.
- Sending **"creditLimit": 0**: set the limit to 0, rather than ignoring the change.
- Sending **"marketingOptIn": false**: opt out of marketing, rather than “no value”.

This is a **convention of the example API**, not an automatic rule that HTTP or JSON applies to every system. The contract must state the meaning explicitly for each field and each operation.

If the sender strips fields with value `0`, `false`, or empty values when building JSON, the server may misinterpret “wants to change” as “does not want to change”. If the server automatically turns `null` into an empty string, the data may lose the distinction between “not provided” and “intentionally left blank”. These discrepancies easily propagate across API gateways, queues, sync jobs, and databases.

**Lesson goal:** accurately read the state of a JSON field, design corresponding business rules, describe the rules with schemas, and test all edge cases before integrating.

## 2. Six States Commonly Confused

Consider a property named **field** in a JSON object. The examples below describe distinct objects.

| State | JSON Representation | What Is Actually in JSON | Possible Business Meaning |
| --- | --- | --- | --- |
| Missing field (*absent/missing*) | **{}** | Key **field** does not exist | No change, use default, or report missing required field |
| Null value | **{"field": null}** | Key exists; value is `null` | Unknown, not applicable, clear value, or return error |
| Empty string | **{"field": ""}** | Key exists; value is a zero-length string | Allowed to be blank or rejected |
| Empty list | **{"field": []}** | Key exists; array has 0 elements | Intentionally empty collection |
| Zero numeric value | **{"field": 0}** | Key exists; value is the number `0` | A valid number, e.g., credit limit 0 or quantity 0 |
| Boolean false value | **{"field": false}** | Key exists; value is Boolean `false` | An explicit negative choice |

Some foundational points:

1. **Absence of a field** is different from **presence of a field with `null`**. Key presence can be checked independently of its value.
2. **null** is a distinct JSON value, not synonymous with the text string **"null"**, the number `0`, or Boolean `false`.
3. **""** is a string; **[]** is an array; **{}** is an object; they have different types even though all may be “empty” in everyday language.
4. **0** is meaningful numeric data. The number `0` differs from the string **"0"** and also from `null`. Similarly, `false` differs from the string **"false"**.
5. JSON has no **undefined** token. In JavaScript, `undefined` values in an object may be omitted during serialization; this is library/language behavior and does not introduce another JSON state on the wire.

### 2.1. “Missing” Is a Structural Property, Not a Value

The following two bodies are not equivalent:

~~~json
{}
~~~

~~~json
{
  "nickname": null
}
~~~

In the first body, the **nickname** key does not exist at all. In the second body, the key exists and the submitted value is `null`. If an update API defines **missing = keep unchanged** and **null = clear**, losing information about key presence will cause unintended data modifications.

An empty object **{}** must also be distinguished from an empty list **[]**. An object uses named properties; a list uses ordered elements. They cannot be substituted for each other merely because both contain no content.

### 2.2. “Empty” Does Not Determine Validity

An empty string may be valid for an optional note, but is usually invalid for a display name, country code, or password. An empty list may be valid for a set of tags, but invalid for an order that requires at least one line item. The number `0` may be valid for stock on hand, but invalid for an order quantity if the minimum is `1`.

Therefore, **two separate questions** must be answered: “Which state is this data in?” and “Is that state allowed for this field in this operation?”

## 3. Meaning Depends on POST, PUT, PATCH, and Data Direction

A field can have different rules when **creating**, **fully replacing**, **partially updating**, and **returning data**. Rules should not be inferred from JSON type alone.

| Context | If Field Is Missing | If `null` Is Sent | If Empty Value or `0` Is Sent |
| --- | --- | --- | --- |
| POST create | May take default or return error if required | Allowed when field is nullable; otherwise error | Validated against field constraints |
| PUT replace resource | Must follow full representation contract; missing field may be removed/reset to default or rejected | Follows representation's nullable rules | Explicitly submitted value; must be validated |
| PATCH partial update | Usually means no change when the contract specifies so | Depends on the **patch format**; may remove field, set `null`, or error | Can be an explicit update operation |
| GET/response | May mean not applicable, not loaded, hidden, or older version without the field | Field is present with `null` value per response contract | Returned value with its exact type |

**There is no single PATCH rule across all media types.** For instance, JSON Merge Patch and JSON Patch have different semantics; Section 5 explains this clearly.

For responses, “key absent” sometimes reflects access permissions or field selection, but one **must not assume by default** that the data does not exist. An API with fields hidden due to authorization needs to document this behavior to prevent clients from accidentally overwriting unseen values.

## 4. End-to-End Scenario: Updating a Customer Profile

Suppose the current resource is:

~~~json
{
  "id": "cus_42",
  "displayName": "An",
  "nickname": "Na",
  "tags": ["vip", "email"],
  "creditLimit": 250000,
  "marketingOptIn": true
}
~~~

The example API contract defines:

| Field | Type and Constraints | Meaning on Create | Meaning in Custom Partial Update |
| --- | --- | --- | --- |
| **displayName** | String, required, non-empty after normalization | Must be sent; missing/`null`/empty is error | Not editable in this example endpoint |
| **nickname** | Non-empty string or `null` | If missing, may initialize to `null`; `null` allowed | Missing: keep unchanged; `null`: clear nickname; non-empty string: replace |
| **tags** | Array of unique, non-empty strings | Missing: default **[]** | Missing: keep unchanged; **[]**: replace list with empty; `null`: error |
| **creditLimit** | Integer greater than or equal to 0 | Missing: default **0** | Missing: keep unchanged; **0**: set to 0; `null`/string **"0"**: error |
| **marketingOptIn** | Boolean | Missing: default **false** | Missing: keep unchanged; **false**: set to `false`; `null`: error |

Suppose the service defines **PATCH /v1/customers/cus_42** with **Content-Type: application/json** and **custom partial update rules**: absent keys are left untouched; present keys are validated and applied according to the table above. The contract must explicitly publish that interpretation.

~~~http
PATCH /v1/customers/cus_42 HTTP/1.1
Content-Type: application/json
If-Match: "customer-v7"

{
  "nickname": null,
  "tags": [],
  "creditLimit": 0,
  "marketingOptIn": false
}
~~~

After a successful update, the expected state is:

~~~json
{
  "id": "cus_42",
  "displayName": "An",
  "nickname": null,
  "tags": [],
  "creditLimit": 0,
  "marketingOptIn": false
}
~~~

Interpretation:

- **displayName** was not sent, so it keeps the value **"An"**.
- **nickname** was sent as `null`, meaning clear the nickname per *this endpoint's custom contract*.
- **tags** is **[]**, meaning the user removed all tags.
- **creditLimit** is **0**, meaning the limit is explicitly set to `0`.
- **marketingOptIn** is **false**, meaning the marketing opt-in is withdrawn.

If the client side strips “falsy” values when constructing the body, the last three intentions disappear. The system may return success while the data remains unchanged — an integration bug harder to detect than a syntax error.

### 4.1. Distinguishing “Unchanged”, “Clear”, and “Set Value”

For an updatable field, at least three actions should be modeled:

~~~text
          Request state
                |
     +----------+-----------+
     |                      |
Key absent             Key present
     |                      |
Keep unchanged       Validate value
                            |
                   +--------+---------+
                   |                  |
                  null           Other value
                   |                  |
           Clear or error       Set or error
           per contract         per constraints
~~~

For **nickname**, `null` is chosen as the clear action. For **tags**, `null` is rejected; **[]** is the action to remove all tags. Two fields in the same payload have different rules because their business semantics differ.

### 4.2. Requests Prone to Misinterpretation

~~~json
{}
~~~

Under the example contract, this body updates no fields. A service may reject an empty PATCH to avoid a no-op command, and should publish that rule.

~~~json
{
  "nickname": "",
  "tags": null,
  "creditLimit": "0",
  "marketingOptIn": "false"
}
~~~

This body contains four distinct errors: an empty nickname, a tag array sent as `null`, a credit limit as a string, and a marketing opt-in as a string. An API with strict type checking should respond with errors containing the field path, error type, and violated rule; it should not coerce values into “close enough” types.

~~~json
{
  "tags": []
}
~~~

The body above is **not the same** as an empty body. It requests setting the tag list to empty. If the record currently has tags, this is a real change.

## 5. Two Different PATCH Standards: JSON Merge Patch and JSON Patch

The **PATCH** method in HTTP does not itself define what `null` or a missing key means. The **media type** and processing rules must be specified.

### 5.1. JSON Merge Patch — RFC 7396

The **application/merge-patch+json** format describes changes based on object structure:

- Key **absent** from the patch: do not modify that key.
- Key with value **null**: request **removing the corresponding member** from the target object.
- Key with non-null value: replace or recursively update per Merge Patch rules.
- Arrays are treated as a single value to replace in full, not a list of per-element operations.

Initial resource:

~~~json
{
  "nickname": "Na",
  "tags": ["vip"],
  "creditLimit": 250000
}
~~~

Merge Patch request:

~~~http
PATCH /v1/customers/cus_42 HTTP/1.1
Content-Type: application/merge-patch+json

{
  "nickname": null,
  "tags": [],
  "creditLimit": 0
}
~~~

According to Merge Patch operations at the JSON level, the **nickname** member will be **removed from the object**; **tags** becomes an empty array and **creditLimit** becomes `0`. Resulting structure:

~~~json
{
  "tags": [],
  "creditLimit": 0
}
~~~

A critical point: with Merge Patch, **null does not mean “assign the JSON value null”**. If you need to store an actual `null` value in a field while also allowing deletion from the representation, consider another format or design the contract explicitly.

### 5.2. JSON Patch — RFC 6902

The **application/json-patch+json** format is an **array of operations**, with commands such as **add**, **remove**, **replace**, and **test**. It allows distinguishing member removal from setting a member to `null`.

~~~http
PATCH /v1/customers/cus_42 HTTP/1.1
Content-Type: application/json-patch+json

[
  {"op": "replace", "path": "/nickname", "value": null},
  {"op": "replace", "path": "/tags", "value": []},
  {"op": "replace", "path": "/creditLimit", "value": 0}
]
~~~

When the paths already exist and the value types are permitted by the resource contract, this example **sets `nickname` to `null`** (without removing the key). Using the **remove** operation on **/nickname** expresses the JSON-level structural intent to **remove the member**. The **replace** operation requires the target path to already exist; for a new path, an appropriate operation such as **add** must be used.

A PATCH does not automatically guarantee idempotency: for example, **replace tags = []** may yield the same result when repeated, whereas a command to “increment counter by 1” does not. When concurrent edits are a risk, combine it with a version-checking mechanism, such as **ETag/If-Match**, according to the API contract.

**Reference standards:** [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396), [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902), [RFC 5789 — HTTP PATCH](https://www.rfc-editor.org/rfc/rfc5789).

## 6. Expressing the Contract with OpenAPI and JSON Schema

A schema helps define **whether a field must appear**, **whether the value can be `null`**, and **whether an empty value is valid**. These are three independent dimensions.

### 6.1. A Required Field Can Still Be Nullable

Example JSON Schema snippet:

~~~yaml
type: object
required:
  - nickname
properties:
  nickname:
    type: [string, "null"]
    minLength: 1
~~~

This schema requires the **nickname** key to be present; its value can be `null` or a string of at least one character. Therefore:

- **{}**: invalid because the required key is missing.
- **{"nickname": null}**: valid.
- **{"nickname": ""}**: invalid because the string length is less than 1.
- **{"nickname": "Na"}**: valid.

Conversely, removing **nickname** from the **required** list only makes that key **optional in presence**. If the key's type remains **string**, then **{"nickname": null}** is still invalid. **Optional** is not synonymous with **nullable**.

### 6.2. Example Schemas for Create and Partial Update

OpenAPI 3.1 uses JSON Schema syntax for union types including `null`. The two schemas below intentionally separate create and patch because field presence rules differ:

~~~yaml
openapi: 3.1.0
info:
  title: Customer Integration API
  version: 1.0.0
components:
  schemas:
    CustomerCreate:
      type: object
      additionalProperties: false
      required:
        - displayName
      properties:
        displayName:
          type: string
          minLength: 1
        nickname:
          type: [string, "null"]
          minLength: 1
        tags:
          type: array
          uniqueItems: true
          items:
            type: string
            minLength: 1
        creditLimit:
          type: integer
          minimum: 0
        marketingOptIn:
          type: boolean

    CustomerPatch:
      type: object
      additionalProperties: false
      minProperties: 1
      properties:
        nickname:
          type: [string, "null"]
          minLength: 1
        tags:
          type: array
          uniqueItems: true
          items:
            type: string
            minLength: 1
        creditLimit:
          type: integer
          minimum: 0
        marketingOptIn:
          type: boolean
~~~

Meaning of the schemas above:

- **CustomerCreate** requires **displayName**. The remaining fields may be absent; **defaults when absent** are the service's responsibility to specify and implement, not guaranteed merely by writing a schema.
- **CustomerPatch** has no individually required fields, but **minProperties: 1** requires at least one update property.
- **nickname** allows `null` but disallows empty strings.
- **tags** allows **[]** because there is no **minItems: 1**, but disallows `null`.
- **creditLimit** accepts `0` and non-negative integers; it rejects `null` or the string **"0"**.
- **marketingOptIn** accepts `true`/`false`; it rejects `null`.
- **additionalProperties: false** rejects field names not listed in the schema; this is a design choice that should be weighed against contract extensibility.

The schema **does not fully express business actions** such as “nickname `null` = clear” or “tags `[]` = clear all”; those actions must appear in endpoint descriptions, request/response examples, and contract tests.

In **OpenAPI 3.0**, the common way to allow `null` is **type: string** with **nullable: true**. In **OpenAPI 3.1**, **type: [string, "null"]** can be used per JSON Schema. Do not copy syntax between the two versions without verifying tool support.

### 6.3. Schemas Do Not Replace Business Validation

**minLength: 1** rejects the string **""**, but the string **"   "** still has length greater than 0. A display name may need whitespace normalization and post-normalization validation. Conversely, a notes field or editorial content may need to preserve whitespace because it carries meaning.

**uniqueItems: true** checks for duplicate elements by JSON value. It does not automatically know whether **"VIP"** and **"vip"** represent the same tag under business rules. If case-insensitive comparison is needed, the service must specify normalization rules.

## 7. Handling Presence Without Losing Valid Values

### 7.1. Pitfalls in JavaScript/TypeScript

The following code fails for fields where `0`, `false`, or an empty string are valid:

~~~javascript
// Wrong: 0 and false are treated as "absent".
const limit = request.creditLimit || current.creditLimit;
const optIn = request.marketingOptIn || current.marketingOptIn;
~~~

The **||** operator checks *truthy/falsy* rather than whether the key is present. The **??** operator preserves `0` and `false` but still treats **null** and **undefined** equivalently; it is also insufficient if `null` means clear.

A safer modeling approach is to preserve **three distinct states** before type checking:

~~~typescript
type FieldInput<T> =
  | { kind: "missing" }
  | { kind: "null" }
  | { kind: "value"; value: T };

function readField<T>(
  body: Record<string, unknown>,
  fieldName: string
): FieldInput<T> {
  if (!Object.prototype.hasOwnProperty.call(body, fieldName)) {
    return { kind: "missing" };
  }

  const value = body[fieldName];
  if (value === null) {
    return { kind: "null" };
  }

  return { kind: "value", value: value as T };
}
~~~

Classification results:

~~~typescript
readField({}               , "creditLimit"); // missing
readField({creditLimit: null}, "creditLimit"); // null
readField({creditLimit: 0}  , "creditLimit"); // value(0)
readField({tags: []}        , "tags");        // value([])
readField({marketingOptIn: false}, "marketingOptIn"); // value(false)
~~~

This is only **state-classification code**, not a type-safety validator. The cast **as T** does not verify the actual body. After this step, validation/schema must be run to verify the exact type and constraints before deciding to keep, clear, assign, or return an error. In production code, one should also check that the body is an appropriate JSON object before calling the function.

### 7.2. Considerations When Mapping to Backend and Database

Languages, frameworks, and serialization libraries can lose the distinction between **missing** and **null** if both map into a plain nullable property. For example, a DTO with a **nickname** property that only holds `null` after parsing does not reveal whether the sender **omitted `nickname`** or **explicitly sent `nickname: null`**. For partial update APIs, use a key-presence tracking mechanism, a three-state wrapper type, or patch data that represents operations.

Do not perform updates using this pattern:

~~~sql
UPDATE customer
SET nickname = COALESCE(:incoming_nickname, nickname)
WHERE id = :customer_id;
~~~

For **nickname** in the example contract, `null` is a command to clear the nickname, yet **COALESCE** preserves the old data and loses the intent. Updates need to rely on a **presence/action flag** and then assign the appropriate value. For **creditLimit**, `null` is invalid input in the first place and must be blocked before querying.

Response serialization also needs control: a library that automatically **omits all `null` values** can turn **"nickname": null** into **missing `nickname`**, causing the client to misread the state. Choose a serialization policy consistent with the contract.

## 8. Edge Cases Common in Multi-System Integrations

### 8.1. Data from Forms and Legacy Systems

HTML forms typically submit data as strings. An input of **0** may arrive as **"0"**, an unchecked checkbox may be omitted in certain form submissions, while a JSON API expects **0** as a number and **false** as a Boolean. The conversion layer must specify rules explicitly rather than assuming all inputs share the same type.

A quantity-entry app must not automatically convert **"0"** into missing or `null`. Conversely, an API should not silently accept numeric strings where the contract requires numbers, unless the contract itself explicitly defines type coercion and corresponding errors.

### 8.2. Empty Strings, Whitespace, and Unicode

The strings **""**, **" "**, and **"\n"** are all different. A single-space string has non-zero length; a string containing a newline also differs from an empty string. **Trim** rules should be applied intentionally on a per-field basis.

Unicode text can have multiple representations that appear equivalent to a human reader; operations such as length measurement, name normalization, or tag comparison should be standardized across services. Do not strip characters merely because they “look like whitespace” if they are valid content.

### 8.3. Empty Arrays, Arrays Containing `null`, and Arrays Containing Empty Strings

The three values below are different:

~~~json
{
  "a": [],
  "b": [null],
  "c": [""]
}
~~~

- **a** has **0 elements**.
- **b** has **1 element**, and that element is `null`.
- **c** has **1 element**, and that element is an empty string.

If a tag list only allows non-empty strings, only **a** is valid; **b** and **c** are invalid. The sender should also not treat `null` elements in an array as element deletions unless the contract specifies so.

### 8.4. Zero, Negative Numbers, Numeric Types, and Domain Bounds

**0** can represent a zero balance, an unallocated limit, zero quantity, or a starting position. Yet item quantity on a purchase order may be required to be greater than 0. Checking **type: integer** only validates integer syntax; add **minimum**, **maximum**, and unit-specific business rules.

In JSON, **0** is a number, whereas **"0"** is a string. Standard JSON does not allow **NaN** and **Infinity** tokens as numbers. When integrating across languages, watch out for precision loss on very large integers or floating-point rounding errors; long identifiers should have an explicit representation decision rather than defaulting to `number`.

### 8.5. Nested Objects and Update Paths

Suppose a resource has **address.city** and **address.postalCode**. A payload **{"address": {}}** can have a completely different meaning from omitting **address**. Under JSON Merge Patch, an empty object works via recursive merge rules, whereas an empty array replaces the whole array. Under custom PATCH contracts, some services set **address** to an empty object while others only update present members; the rule must be documented clearly.

Similarly, an object **{"address": {"city": null}}** does not by itself indicate whether the address is deleted, the city is deleted, or the city is set to `null`; that is determined by the patch format and contract.

### 8.6. Duplicate Keys, Unknown Fields, and Version Differences

JSON can be sent with repeated property names. Parsers may handle this differently; do not rely on “last value wins” when receiving a body with duplicate keys. Define a consistent policy to reject or handle them, especially across gateway and backend layers.

An API should state its policy for **unknown fields**: reject, ignore, or preserve for forwarding. Rejecting helps catch typos; allowing extensibility can help compatibility with some clients but easily hides bugs. When adding new fields, avoid changing the meaning of old fields or suddenly requiring older clients to send new mandatory fields.

## 9. Error Design, Responses, and Data Preservation

When input does not meet the contract, return errors clear enough for the client to know **which field**, **what value/type was received**, and **how to fix it**. Example business validation error (HTTP 422 is one option; a system may also consistently standardize on HTTP 400):

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-field",
  "title": "Invalid update data",
  "status": 422,
  "errors": [
    {
      "path": "/creditLimit",
      "code": "expected_integer",
      "message": "creditLimit must be a non-negative integer; strings are not accepted."
    },
    {
      "path": "/tags",
      "code": "expected_array",
      "message": "tags must be an array; use [] to clear all tags."
    }
  ]
}
~~~

The **errors** section is an extension field defined by the example API; it is not a mandatory part of the Problem Details standard. Provide stable error codes for programmatic client handling instead of forcing clients to parse localized messages.

Several operational principles:

- **Validate the entire request before mutating data** if the business logic requires atomic updates. Do not apply half the request and error on the rest without an explicit agreement.
- **Distinguish type errors, constraint errors, and concurrency errors.** For example, a string instead of a number is a type error, a negative number is a domain-range error, and an **If-Match** mismatch is a precondition error (typically HTTP 412).
- **Do not auto-fill `0` or `false` for missing fields during partial updates.** Otherwise, an older client version might inadvertently reset a newer field on the server.
- **Do not over-log sensitive data.** Logging field names, **missing/null/value** state, error types, and request IDs can be helpful, but values such as personal data should not be logged in full by default.
- **Control sync loops.** If system A outputs **null** while B omits the key, bidirectional sync can repeatedly write/clear or misinterpret states. A clear state-mapping table between A's and B's contracts is required.

A default rule on **POST** may fit resource initialization, whereas on **PATCH** the exact same rule can easily corrupt data. Separating “initialize with defaults” logic from “update based on present fields” logic is an important design decision.

## 10. Contract Test Matrix

Suppose we use the custom **CustomerPatch** contract from Section 4. Each test runs against a known initial state; the results below are the business expectations of the example.

| # | Case | Expectation |
| --- | --- | --- |
| 1 | **nickname** absent from body, another valid field present | Keep nickname unchanged |
| 2 | **nickname: null** | Clear nickname; response represents `null` per contract |
| 3 | **nickname: ""** | Reject because string is empty |
| 4 | **nickname: " "** | Reject if rule requires non-empty name after normalization |
| 5 | **nickname: "Mây"** | Update nickname to “Mây” |
| 6 | **tags** absent, another valid field present | Keep tag array unchanged |
| 7 | **tags: []** | Set tag array to empty |
| 8 | **tags: null** | Reject due to wrong type / non-nullable |
| 9 | **tags: [null]** or **tags: [""]** | Reject due to invalid element |
| 10 | **creditLimit** absent, another valid field present | Keep credit limit |
| 11 | **creditLimit: 0** | Set credit limit to 0 |
| 12 | **creditLimit: "0"** | Reject because string sent instead of number |
| 13 | **creditLimit: -1** | Reject because less than 0 |
| 14 | **creditLimit: null** | Reject because non-nullable |
| 15 | **marketingOptIn: false** | Set opt-in to `false` |
| 16 | **marketingOptIn: "false"** or **null** | Reject due to wrong type / non-nullable |
| 17 | Body **{}** | Reject because at least one update field is required |
| 18 | Body contains **displayName** or undeclared field | Reject because field is not supported by this endpoint |
| 19 | Body contains one valid field and one invalid field | No partial update if atomic semantics apply |
| 20 | Two clients update the same version using **If-Match** | Client with stale version is rejected; prevents unintended overwrite |

When automating tests, verify **HTTP status**, **error codes**, **persisted content after processing**, and **response representation**. Checking only that the server returns 2xx is insufficient: bugs that drop `0`, `false`, or `[]` can still return success.

### 10.1. Testing Cross-System Mapping

For example, CRM A allows **nickname = null**, while CRM B has a string property **alias** and specifies **"" = no nickname**. The integration layer needs a business-approved mapping table, such as:

| CRM A | CRM B | What to Verify |
| --- | --- | --- |
| **nickname** missing in update event | Omit **alias** field in B update | Does B interpret missing as keep unchanged? |
| **nickname: null** | **alias: ""** | Does B treat empty string as a clear command? |
| **nickname: "Na"** | **alias: "Na"** | Is whitespace/Unicode normalization needed? |

This mapping applies **only if it matches CRM B's contract**. One cannot extrapolate that every system treats an empty string as clearing a value. If B has no way to represent a clear operation, the integrator must use the appropriate delete endpoint/command or return an actionable error; it must never silently drop the request.

## 11. Decision Workflow When Designing an API Field

For each field in requests and responses, the designer should decide in sequence:

1. **Name and type:** Is this a string, number, Boolean, array, object, or union type? Are domain bounds needed?
2. **Presence:** Is the field required on creation? In a partial update, what does omitting the field mean?
3. **Nullability:** Is `null` accepted? If accepted, does it mean unknown, not applicable, store `null`, or request deletion?
4. **Empty values:** Are **""**, **[]**, **{}**, **0**, and **false** valid for this exact field? What action does each valid value trigger?
5. **Method-specific behavior:** Do POST, PUT, PATCH, and GET share the same rules or differ? Which media type does PATCH use?
6. **Defaults and normalization:** Do defaults apply only on creation or also on read? Are strings trimmed, units converted, or tags normalized?
7. **Compatibility:** When adding fields or changing nullability, how will older clients and servers behave?
8. **Errors and testing:** Which cases return type errors, business errors, or concurrency errors? Are there tests for missing/`null`/empty/`0`/`false`?

Write a **field rules table** in the API documentation, illustrate it with valid and invalid payloads, and put those exact examples into contract tests. That way, frontend, backend, gateway, SDK, and sync implementers share the same understanding.

## 12. Takeaways

- **Missing field** is the absence of a key; **null** is an explicitly transmitted JSON value.
- **Empty string**, **empty array**, **number 0**, and **false** are typed values that can carry valid business meaning; do not lump them together as “no data”.
- **Optional**, **nullable**, and **allow empty** are three distinct decisions in schemas and validation.
- **PATCH must explicitly state format and behavior**: JSON Merge Patch uses `null` to remove members; JSON Patch has separate remove and assign-`null` operations; a custom PATCH API may use other rules if fully documented.
- Integrated systems must **preserve field presence information** through parsing, validation, updating, storage, and serialization. This is essential to avoid turning “no change” into “clear” or dropping intentional `0`/`false`/`[]` values.

When these semantics are defined directly in the API contract, HTTP data exchange becomes easier to test, data-loss bugs are reduced, and future API extensions remain more compatible with integrated systems.
