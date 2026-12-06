# Distinguishing Missing Fields, Null, Empty Values, and Defaults

## 1. Why does this distinction affect REST contracts?

Suppose a customer has the nickname `An`. The UI only wants to update the display name, so it sends:

```http
PATCH /customers/cus-104 HTTP/1.1
Content-Type: application/vnd.example.customer-update+json

{
  "displayName": "Nguyễn Minh An"
}
```

If the server binds JSON into a Java object with `nickname == null` and copies every property onto the entity, the nickname may be cleared unintentionally. The client never sent a request to clear it. The information of "whether this field appeared in the request" was lost during mapping.

The opposite mistake is equally dangerous: if the server ignores every `null` value, users can never clear their nickname even when explicitly sending `"nickname": null` under the API contract.

In the `INTEGRATION_API_REST` module, data representation is part of resource design and HTTP behavior. A solid contract must explain what the client sent, which operation the server infers, how resource state changes, and how the response reflects the result.

After this lesson, learners will be able to:

- Distinguish a field's presence from that field's value.
- Define distinct rules for missing fields, `null`, empty values, and default values.
- Preserve update intent when processing JSON in Java.
- Document contracts with schemas and choose necessary test cases.

## 2. Four concepts to keep separate

### 2.1. Missing field: no name/value pair exists

These two JSON payloads differ structurally:

```json
{}
```

```json
{
  "nickname": null
}
```

In the first JSON, the key `nickname` does not appear. This is the **missing field** state, often called *missing*, *absent*, or *omitted*. There is no JSON literal called `missing` that a client can send instead.

A missing field can carry different meanings depending on the operation:

- On resource creation: apply a default, leave unspecified, or report missing required data.
- On partial update: keep the existing value unchanged if the contract specifies so.
- On resource read: the field is outside the selected projection, withheld from the caller, or omitted from this response variant.

Therefore, clients cannot conclude that "field not present" always means "the resource has no data."

### 2.2. `null`: field is present with a dedicated JSON value

```json
{
  "nickname": null
}
```

`null` is a valid JSON value. Whether it is valid for a given field depends on the schema and business rules.

For example, a contract may state that `nickname: null` means "no nickname." Yet for `displayName`, `null` may be rejected because every customer must have a display name.

Avoid overloading the same `null` to silently represent multiple distinct states such as "not yet collected," "user declined to provide," "not applicable," and "deleted." When the domain needs to distinguish them, model that state explicitly:

```json
{
  "taxIdentifier": {
    "state": "NOT_APPLICABLE"
  }
}
```

Here `state` explains the business meaning. There is no need to guess from whether another property is missing or `null`.

### 2.3. Empty values: still typed and carrying semantic content

The following values cannot be substituted for one another arbitrarily:

| Representation | Observed state | Question to ask |
| --- | --- | --- |
| `""` | Zero-length string | Does the field allow an empty string? |
| `"   "` | Whitespace-only string | Is whitespace trimmed/normalized before checking? |
| `[]` | Array with zero elements | Does it mean a known empty list? |
| `{}` | Object with zero properties | Is it a valid empty object or a no-op update? |
| `null` | JSON null value | Is it permitted and does it mean clear/remove? |
| Missing field | Property not present | Apply default, keep unchanged, or return error? |

`0` and `false` are concrete values, not missing data. An order with `discountAmount: 0` can be completely valid; `marketingOptIn: false` is a preference that must be preserved.

The string `"null"` is a four-character string, distinct from JSON `null`. Likewise, `"false"` differs from boolean `false`, and `"[]"` differs from array `[]`. The contract must decide whether to accept type coercion or reject it at the API boundary.

### 2.4. Default: a rule for choosing a value when a condition holds

A default is not a fourth state encoded in JSON. It is a processing rule, for instance:

> When creating a customer, if `marketingOptIn` is omitted, the server uses `false`. If `null` is sent, the server rejects the request.

That rule has two distinct branches:

```text
marketingOptIn omitted  -> false
marketingOptIn: null    -> error
```

Another API might accept `null` and handle it differently. What matters is stating the exact condition for applying a default rather than letting framework configuration decide the contract accidentally.

## 3. Build a contract table before writing DTOs

Consider a customer resource with four writable fields:

- `displayName`: string that after trimming/normalization must be 1 to 80 characters.
- `nickname`: no nickname, or a string that after normalization is 1 to 40 characters.
- `tags`: list of non-empty strings; the list itself may contain zero items.
- `marketingOptIn`: boolean representing marketing opt-in preference.

The illustrative API chooses the following rules. These are **decisions of this lesson's API**, not rules that apply automatically to every REST API.

### 3.1. Creation via `POST /customers`

| Field | Missing field | `null` | Empty | Valid value |
| --- | --- | --- | --- | --- |
| `displayName` | Error | Error | `""` or whitespace-only: error | Normalize and store |
| `nickname` | No nickname | No nickname | `""` or whitespace-only: error | Normalize and store |
| `tags` | Use `[]` | Error | `[]`: valid | Store list |
| `marketingOptIn` | Use `false` | Error | No "empty boolean" form | Store both `true` and `false` |

Minimal request example:

```json
{
  "displayName": "Minh An"
}
```

A successful response can return `201 Created`, `Location: /customers/cus-104`, and the representation with defaults applied:

```json
{
  "id": "cus-104",
  "displayName": "Minh An",
  "nickname": null,
  "tags": [],
  "marketingOptIn": false
}
```

The client sees the exact state the server actually stored, without guessing whether documented defaults were applied.

### 3.2. Partial update via custom format

For `PATCH /customers/{id}` with media type `application/vnd.example.customer-update+json`, the illustrative API defines:

| Field | Missing field | `null` | Empty | Valid value |
| --- | --- | --- | --- | --- |
| `displayName` | Keep unchanged | Error | `""` or whitespace-only: error | Replace name |
| `nickname` | Keep unchanged | Clear nickname | `""` or whitespace-only: error | Replace nickname |
| `tags` | Keep unchanged | Error | `[]`: remove all elements | Replace entire list |
| `marketingOptIn` | Keep unchanged | Error | Not applicable | Update preference, including `false` |

Do not reapply creation defaults to omitted fields in this request. If a customer currently has `marketingOptIn: true`, a request changing only `displayName` must not reset that preference to `false`.

Starting from state:

```json
{
  "displayName": "An",
  "nickname": "An at home",
  "tags": ["java", "spring"],
  "marketingOptIn": true
}
```

The following request expresses three explicit actions:

```json
{
  "nickname": null,
  "tags": [],
  "marketingOptIn": false
}
```

Result:

```json
{
  "displayName": "An",
  "nickname": null,
  "tags": [],
  "marketingOptIn": false
}
```

The display name stays unchanged because the field was omitted. The nickname is cleared because of `null`. The list is emptied because of `[]`. The marketing opt-in becomes `false` because the client explicitly sent that value.

## 4. HTTP method and update format together define semantics

### 4.1. Do not infer the entire contract from the word `PATCH`

`PATCH` indicates a request to modify a resource, but the meaning of each value also depends on the request format. Sending `Content-Type: application/json` alone does not define "missing means keep" or "null means delete." The API must publish its rules or adopt a standardized patch format.

The example in this lesson uses a custom media type to make clear that `nickname: null` follows this specific contract. Do not call every JSON partial-update payload JSON Merge Patch.

### 4.2. JSON Merge Patch

With `application/merge-patch+json`, omitted properties are unchanged; properties set to `null` are removed from the target object. Arrays are replaced in full. This format cannot set a property to an explicit `null` value. These are the semantics of [RFC 7396](https://www.rfc-editor.org/rfc/rfc7396.html).

```json
{
  "nickname": null,
  "tags": []
}
```

If choosing this format, define how removing a property from the target document maps onto the business model.

### 4.3. JSON Patch

`application/json-patch+json` expresses individual operations. The following example sets `nickname` to null, assuming the property exists:

```json
[
  { "op": "replace", "path": "/nickname", "value": null }
]
```

The `remove` operation deletes the property:

```json
[
  { "op": "remove", "path": "/nickname" }
]
```

Both `replace` and `remove` require the target location to exist. Choose this format when distinguishing setting null from removing a property is needed; still validate permissions and post-update state. Operations are defined in [RFC 6902](https://www.rfc-editor.org/rfc/rfc6902.html).

### 4.4. Be careful with `PUT`

A contract using `PUT` to replace the writable portion of state must specify which fields belong to the replacement representation. For example, an API may require `displayName`, `tags`, and `marketingOptIn`, allow `nickname` to be omitted to represent no nickname, and exclude server-managed fields like `id` from input.

Do not reuse PATCH's "missing means keep" table for PUT just because they share a DTO. Nor assume every omitted field in PUT turns into `null`; required properties, derived values, and defaults must be defined in the replacement contract.

## 5. When should defaults be applied?

A controllable processing pipeline is:

```text
Parse JSON preserving field presence
    -> validate structure and types
    -> interpret missing / null / value per operation
    -> normalize fields allowed to be normalized
    -> apply defaults when conditions are met
    -> validate candidate state against business rules
    -> persist inside transaction
    -> build response
```

Steps may be arranged differently in a specific application, but presence signals must never be discarded before they are used to decide behavior.

### 5.1. Defaults in documentation do not execute themselves in code

In JSON Schema, `default` is an annotation; validators do not populate missing fields merely because a schema declares that value. The server must execute the published default rules. See [JSON Schema annotations documentation](https://json-schema.org/understanding-json-schema/reference/annotations).

For example, writing `default: false` for `marketingOptIn` in a schema does not prove the controller, service, or database uses `false` when a client omits the field.

### 5.2. Defaults across layers can conflict

Suppose API documentation announces a default `pageSize` of `20`, the service uses `50`, and the UI always sends `10`. As long as requests always include `pageSize=10`, the mismatch can stay hidden for a long time.

Assign one clear layer to own defaults and test requests that genuinely omit the field. If the database also defines defaults, verify whether the application omits the column in write statements or always passes a value. Do not assume "the column has DEFAULT so any null will be replaced."

### 5.3. Do not use "falsy" conditions to decide defaults

A common JavaScript client mistake:

```javascript
const enabled = input.marketingOptIn || true;
```

When the client supplies `false`, the expression evaluates to `true`. It overrides the user's intent.

If the contract requires defaulting only when the property is missing, check presence explicitly:

```javascript
const supplied = Object.prototype.hasOwnProperty.call(
  input, "marketingOptIn"
);

const enabled = supplied ? input.marketingOptIn : false;

if (typeof enabled !== "boolean") {
  throw new Error("marketingOptIn must be a boolean");
}
```

The `??` operator preserves `false` and `0`, yet still groups `null` with `undefined`. It is suitable only if the contract allows both cases to share the same default.

## 6. Preserving presence information in Java

### 6.1. Why ordinary DTOs may be insufficient

Consider an input class:

```java
public final class CustomerUpdateRequest {
    public String nickname;
    public Boolean marketingOptIn;
}
```

With standard Jackson binding into uninitialized reference fields, both `{}` and `{"nickname": null}` can yield `nickname == null`. Inspecting only the Java field value cannot tell whether the client omitted the field or sent null.

Changing `Boolean` to primitive `boolean` does not solve the presence problem either. An unassigned field defaults to Java's initial `false`; how JSON null is handled depends on deserializer settings.

Similarly, do not assume `Optional<T>` is a three-state update model out of the box. You need a design that distinguishes:

```text
ABSENT          -> client did not send the field
PRESENT_NULL    -> client sent null
PRESENT_VALUE   -> client sent a value, including [] or false
```

You can use a JSON tree, a wrapper type with a `present` flag, or a specialized deserializer. The section below uses a JSON tree to keep input semantics explicit.

### 6.2. Example handler preserving all three states

The example uses Java 17 and Jackson 2.x with `com.fasterxml.jackson.databind`. This is data-interpretation logic, not a complete controller. Do not use this algorithm as a generic JSON Merge Patch processor.

```java
import com.fasterxml.jackson.databind.JsonNode;

import java.util.ArrayList;
import java.util.List;
import java.util.Set;

public final class CustomerUpdates {
    private static final Set<String> WRITABLE = Set.of(
        "displayName", "nickname", "tags", "marketingOptIn"
    );

    public record CustomerState(
        String displayName,
        String nickname,
        List<String> tags,
        boolean marketingOptIn
    ) {
        public CustomerState {
            tags = List.copyOf(tags);
        }
    }

    public static CustomerState apply(
        CustomerState current, JsonNode patch
    ) {
        if (patch == null || !patch.isObject()) {
            throw invalid("body", "must be a JSON object");
        }

        var names = patch.fieldNames();
        while (names.hasNext()) {
            String name = names.next();
            if (!WRITABLE.contains(name)) {
                throw invalid(name, "is not a writable field");
            }
        }

        String displayName = current.displayName();
        String nickname = current.nickname();
        List<String> tags = current.tags();
        boolean marketingOptIn = current.marketingOptIn();

        if (patch.has("displayName")) {
            displayName = readNonBlankText(
                patch.get("displayName"), "displayName", 80
            );
        }

        if (patch.has("nickname")) {
            JsonNode value = patch.get("nickname");
            nickname = value.isNull()
                ? null
                : readNonBlankText(value, "nickname", 40);
        }

        if (patch.has("tags")) {
            JsonNode value = patch.get("tags");
            if (!value.isArray()) {
                throw invalid("tags", "must be an array, null not allowed");
            }
            List<String> replacement = new ArrayList<>();
            for (int i = 0; i < value.size(); i++) {
                replacement.add(readNonBlankText(
                    value.get(i), "tags[" + i + "]", 30
                ));
            }
            tags = List.copyOf(replacement);
        }

        if (patch.has("marketingOptIn")) {
            JsonNode value = patch.get("marketingOptIn");
            if (!value.isBoolean()) {
                throw invalid("marketingOptIn", "must be a boolean");
            }
            marketingOptIn = value.booleanValue();
        }

        return new CustomerState(
            displayName, nickname, tags, marketingOptIn
        );
    }

    private static String readNonBlankText(
        JsonNode node, String field, int maxCodePoints
    ) {
        if (node == null || !node.isTextual()) {
            throw invalid(field, "must be a string, null not allowed");
        }
        String value = node.textValue().strip();
        int length = value.codePointCount(0, value.length());
        if (value.isBlank() || length > maxCodePoints) {
            throw invalid(
                field, "must be 1 to " + maxCodePoints + " characters"
            );
        }
        return value;
    }

    private static IllegalArgumentException invalid(
        String field, String message
    ) {
        return new IllegalArgumentException(field + ": " + message);
    }
}
```

Key decisions in this example:

- `has(...)` checks presence even when the JSON value is null. Only after confirming presence does the code check type and value.
- The boolean branch uses `isBoolean()` before `booleanValue()`, avoiding accidental coercion of strings or numbers into a business preference.
- An empty array creates a new empty list; it is not misinterpreted as "no update requested." Null or blank elements are rejected.
- The method returns a new candidate state without mutating `current` mid-validation. An error on the final field never leaves the entity partially updated.
- String length here is measured in Unicode code points after `strip()`. That is neither byte count nor grapheme cluster count; projects must align rules between API and storage.

When integrating with Spring, the controller accepts the JSON tree and declared media type, the service checks authorization and cross-field invariants, and then persists the candidate state inside a transaction. Never let `IllegalArgumentException` surface as a raw HTTP response: the error-handling layer must map input failures to consistent status codes and error structures.

## 7. Schemas must separate "required to be present" from "nullable"

These two dimensions are independent:

| Required to be present? | Nullable? | Example for `nickname` alone |
| --- | --- | --- |
| No | No | Accepts omitted field or valid string |
| Yes | No | Must send valid string |
| No | Yes | Accepts omitted field, null, or valid string |
| Yes | Yes | Must include field; value may be null |

In a schema, you cannot infer "nullable" from a field not being in `required`.

The following example is a creation request schema in OpenAPI 3.1 syntax:

```yaml
type: object
additionalProperties: false
required:
  - displayName
properties:
  displayName:
    type: string
    minLength: 1
    maxLength: 80
  nickname:
    type: [string, "null"]
    minLength: 1
    maxLength: 40
  tags:
    type: array
    default: []
    items:
      type: string
      minLength: 1
      maxLength: 30
  marketingOptIn:
    type: boolean
    default: false
```

`required` governs presence; `type` governs accepted values. The union-with-null syntax above is used in [OpenAPI 3.1 Schema Object](https://spec.openapis.org/oas/v3.1.0.html#schema-object).

This schema snippet does not fully express whitespace trimming. The string `"   "` still has length greater than 0. The rule "trim then reject whitespace-only strings" must be documented in the field description and enforced in code.

For the illustrative PATCH request, use a separate schema: drop presence requirements on updatable fields and drop creation-only defaults. Nullability of each field still follows the contract table. Beyond the schema, document that omitted fields remain unchanged, `nickname: null` clears the nickname, and `tags` replaces the whole array.

Do not use a single under-documented schema to represent POST, PUT, PATCH, and responses simultaneously when those operations follow different rules.

## 8. Responses also need stable conventions

Requests and responses can use different conventions, provided differences are explained.

In the illustrative API, a full GET returns `nickname: null` when a customer has no nickname. The API does not drop the field from responses via a global serializer rule omitting nulls. If serializer configuration changes and makes the field vanish, clients could mistake a full response for a field-filtered response.

For a queried collection with zero items, `[]` is usually straightforward to consume:

```json
{
  "items": [],
  "total": 0
}
```

`items: null` requires a distinct documented meaning if supported by the API, such as results not yet computed in a specific contract. Never alternate between `null` and `[]` just because two code paths build two object types.

A field hidden due to access permissions should also not automatically be presented as "the actual value is null." When clients need to distinguish those states, the response contract must convey the distinction without leaking restricted data.

For caching and change detection, applications need a consistent canonical representation. Do not strip nulls or reorder structures arbitrarily in an intermediary layer if conditional checks, signatures, or caches depend on representation content.

## 9. Query parameters: missing, empty, and the literal string `"null"`

The following URIs carry distinct inputs:

```text
GET /customers
GET /customers?nickname=
GET /customers?nickname=null
```

- The first URI omits the `nickname` parameter.
- The second sends an empty string under typical query-parameter parsing.
- The third sends the string `null`; it does not automatically become JSON null because query strings are not JSON objects.

To filter customers without a nickname, publish an explicit parameter like `hasNickname=false` instead of making clients guess between an empty string and the word `null`.

For pagination, a contract may state: missing `pageSize` uses `20`; `pageSize=` or `pageSize=null` is an error; `pageSize=0` is an error because the allowed range is 1 to 100. Here `0` is rejected due to range constraints, not treated as missing data.

Also check framework parameter binding. If the binding layer converts empty strings into defaults, the downstream service may no longer know which input case originally arrived.

## 10. Errors must reflect the violated rule

The API should return errors distinguishing these causes:

| Input | Reportable cause |
| --- | --- |
| Missing `displayName` in POST | `FIELD_REQUIRED` |
| `displayName: null` | `NULL_NOT_ALLOWED` |
| `displayName: "   "` | `BLANK_NOT_ALLOWED` |
| `marketingOptIn: "false"` | `TYPE_MISMATCH` |
| `tags: null` | `NULL_NOT_ALLOWED` |
| `tags: [null]` | Error at element `/tags/0` |
| Sending `id` in write request | `FIELD_NOT_WRITABLE` per illustrative contract |

Example API-defined error structure:

```json
{
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "path": "/displayName",
      "code": "NULL_NOT_ALLOWED",
      "message": "Display name must not be null."
    }
  ]
}
```

You may choose `400 Bad Request` for input errors, or distinguish malformed JSON syntax with `400` and syntactically valid contract violations with `422 Unprocessable Content`. What matters is publishing the policy and applying it consistently. Never let the same null error return `400` in one path and `500` in another because it goes through two different binders.

If the API supports only one update media type, requests with another media type must follow the content negotiation policy rather than silently applying different patch semantics to the same JSON.

## 11. Write permissions and integrity on update

Distinguishing missing from null does not replace authorization checks. Someone allowed to edit a nickname is not necessarily allowed to modify roles or verification status.

The update layer should use an allowlist of writable fields. Out-of-contract fields, even sent as null, must still go through the published handling rule. For example, `{"role": null}` must not bypass authorization checks simply because code skips null values.

For cross-field constraints, validate the state resulting from merging the request with current data. Suppose enabling email notifications requires a verified email. A request omitting the email field does not bypass that condition; the server must check the email already stored on the resource.

Likewise, "missing means keep" only resolves data semantics. It does not prevent two clients from overwriting each other's changes. When concurrency control is required, add versioning or conditional update headers and apply updates only against the checked state.

## 12. Test matrix aligned with client intent

Do not test only one happy-path payload. Select cases so every contract branch is observable via HTTP requests and resulting resource state.

| Scenario | Observable outcome |
| --- | --- |
| POST missing `displayName` | Rejected; resource not created |
| POST missing `marketingOptIn` | New resource has `false` |
| POST sending `marketingOptIn: false` | Persisted accurately as `false` |
| POST sending `marketingOptIn: null` | Rejected; default not applied |
| PATCH with only `displayName` | Nickname, tags, and marketing preference unchanged |
| PATCH sending `nickname: null` | Nickname cleared |
| PATCH sending `nickname: ""` | Rejected per illustrative contract |
| PATCH sending `nickname: "   "` | Rejected after trimming |
| PATCH sending `tags: []` | All elements removed |
| PATCH sending `tags: null` | Rejected |
| PATCH sending `tags: [null]` | Rejected with element position |
| PATCH sending `marketingOptIn: false` when currently true | Switched to false |
| PATCH sending `marketingOptIn: "false"` | Rejected for type mismatch |
| PATCH with one valid field and one invalid field | No partial change persisted |
| PATCH sending `{}` | No state change per illustrative contract |
| PATCH sending root JSON `null` | Rejected because body must be an object |
| GET after clearing nickname | Returns `nickname: null` per response convention |

In particular, tests for missing fields must send raw JSON that genuinely omits the key. Building a DTO and letting a serializer decide whether to emit null can inadvertently turn a "missing" test into a "null" test.

Testing at the HTTP boundary exercises the JSON parser, binding, validation, service, persistence, and serialization together. Once rules are isolated in a function like `CustomerUpdates.apply`, unit tests can also cover the full rule matrix without booting the entire application.

For assignment-style updates, resending the same payload under the same conditions typically produces the same final state. However, do not conclude every PATCH is idempotent: append operations, emitted events, and retry deduplication rules require dedicated design.

## 13. Common design mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| DTO collapses missing and null into one value | Cannot distinguish keeping from clearing | Preserve presence information at the API boundary |
| Reapplying defaults to missing fields in PATCH | Overwrites data not requested to change | Apply defaults only per published operation semantics |
| Globally converting all empty strings to null | Loses representation choices and masks data errors | Normalize per field |
| Treating `false` or `0` as missing data | Flips preferences or alters client numbers | Check field presence and data type explicitly |
| Assuming `required` also forbids null | Schema accepts unintended inputs | Design presence and nullability separately |
| Only declaring schema defaults | Docs and runtime diverge | Execute defaults and test requests omitting fields |
| Copying request directly onto entity | Overwrites unintended fields or mutates partially on error | Use writable field allowlists and candidate state |
| Configuring responses to omit nulls without checking contract | Clients cannot tell why a field is absent | Specify serialization rules per response type |
| Sharing one rule across all patch media types | Null gets interpreted as two conflicting actions | Tie semantics to the specific request format |

## 14. How to apply when designing a new field

Before implementing a new field in a REST API, write concrete answers to these questions:

1. Is the field required to appear in create, replace, and partial-update requests?
2. If the field is present with `null`, does the server store null, clear data, apply a default, or return an error?
3. Which empty forms are valid: empty string, whitespace string, empty array, or empty object?
4. If a default exists, what are the conditions and timing for applying it, and which layer owns it?
5. Does the DTO or input model preserve presence until the operation decision is made?
6. How does the response represent "no value," and can clients distinguish it from an omitted field?
7. Which HTTP tests prove each rule and ensure no unintended data loss occurs?

A clear design preserves the client's intent from incoming JSON to persisted state. Missing, null, and empty values should be merged only when the contract intentionally defines them as equivalent; defaults should be applied only under the operation's exact conditions.
