# Required Fields, Optional Fields, Null, and Default Values

An API contract specifies more than just a field's name and data type. It must also clarify whether the field is required to appear, whether it may accept a `null` value, what happens when the client omits it, and whether the system applies any default value. These four concepts are interrelated, yet they are not synonymous.

A common mistake is treating an optional field as if it can always accept `null`, or assuming a default value documented in a schema is guaranteed to be enforced by the server. Both misconceptions can lead clients to send inconsistent requests, servers to behave inconsistently, and test cases to miss contract defects.

This lesson guides analyzing and testing required fields, optional fields, `null`, and default values in APIs. The focus is on distinguishing presence from value, defining expectations for every combination, checking request and response behavior, handling data updates, verifying errors, and maintaining traceability to the contract.

## 1. Four Concepts to Distinguish

An attribute in an API must be examined across at least four independent questions:

1. **Required:** Must the attribute appear in the payload?
2. **Optional:** Can the client omit the attribute?
3. **Nullable:** If the attribute appears, is a `null` value valid?
4. **Default:** When the attribute is omitted or not supplied, does the system apply a fallback value?

The first two questions deal primarily with attribute presence. The third addresses the transmitted value. The fourth addresses behavior when a value is missing per contract.

For example, a profile creation request might define:

- **fullName:** required, non-nullable.
- **nickname:** optional, non-nullable if present.
- **middleName:** optional and nullable.
- **status:** optional; if omitted, server assigns `pending`.

These rules yield different outcomes when the client omits the field, sends `null`, or sends a concrete value.

### 1.1. Required Does Not Mean Non-Nullable in Every Schema

A required field generally means the key must be present in the object. That alone does not determine whether the attribute's value can be `null`.

For instance, if the contract allows `middleName` to be required yet nullable, the request must contain the `middleName` key, though its value can be `null`. This pattern is uncommon in some product designs, yet completely valid in data modeling.

Conversely, an optional field can be non-nullable: the client may omit the field, but if sent, it must carry a valid typed value.

### 1.2. Optional Is Not Synonymous with Having a Default

A field can be optional without having a default. When the client omits it, the server might:

- Keep the field absent.
- Store `null` per internal rules.
- Use a business-determined value.
- Reject due to another condition even though the schema permits omission.
- Inherit a value from configuration or a related entity.

Never infer behavior merely from the word "optional." Read the contract to know what happens when the field is absent.

### 1.3. Null Is Not the Same as an Omitted Field

In JSON, these two payloads are different:

~~~json
{
  "nickname": null
}
~~~

~~~json
{}
~~~

The first payload contains the `nickname` property with value `null`. The second lacks that property altogether.

This difference can affect:

- Validation.
- Applying default values.
- Updating existing data.
- Field-clearing rules.
- Mapping between JSON and application data types.
- Compatibility between client and server.

Tests must create both cases separately whenever the contract distinguishes them.

## 2. State Model of an Attribute

To design tests systematically, view an attribute in terms of presence and value states.

| State | Meaning | Question to verify |
|---|---|---|
| Absent | Attribute does not appear | Is omission allowed? |
| Present with null | Attribute is present and value is null | Is null permitted? |
| Present with valid value | Present with a valid value | Is the value accepted and processed properly? |
| Present with invalid value | Present with wrong type or out-of-domain value | How does the server reject it? |
| Present with empty value | Present with empty string, empty array, or empty object | Is empty valid and distinct from null? |

Empty is not a single uniform state across data types. Empty strings, empty arrays, empty objects, numeric `0`, and Boolean `false` carry distinct meanings. Do not lump them together with `null` or `absent`.

### 2.1. Basic Test Matrix

Suppose `displayName` is required and non-nullable, type `string`, disallowing empty strings.

| Input | Classification | Expectation |
|---|---|---|
| Missing displayName | Absent | Reject for missing required field |
| displayName: null | Null | Reject as non-nullable |
| displayName: "Lan" | Valid value | Accept |
| displayName: "" | Empty string | Reject per non-empty rule |
| displayName: "   " | Whitespace only | Per contract trim/blank rules |
| displayName: 123 | Wrong type | Reject validation |

This matrix clarifies that a required field needs more tests than a single "data present" case. Present-but-wrong-type, `null`, or empty can trigger different rules.

### 2.2. Matrix for Optional Fields

Suppose `nickname` is optional, non-nullable, and if present must be a string:

| Input | Expectation |
|---|---|
| Missing nickname | Accept; remain absent per contract |
| nickname: "Mây" | Accept |
| nickname: null | Reject |
| nickname: "" | Accept or reject per empty-string rule |
| nickname: 25 | Reject wrong type |

This is why a single test cannot represent every optional field. At minimum, verify behavior when absent and when present with a valid value; add `null` and boundary values per contract.

## 3. Required Fields in Requests

Required fields typically represent data the server needs to execute the business operation. If missing, the server must reject the request per contract and return errors clear enough for the client to fix.

For example, a course enrollment API requires:

~~~json
{
  "studentId": "STU-1001",
  "courseId": "COURSE-200",
  "startDate": "2027-01-15"
}
~~~

Suppose all three fields are required and non-nullable.

Tests to consider:

- Omitting each field individually.
- Omitting multiple fields simultaneously.
- Field present as `null`.
- Wrong data type.
- Empty or whitespace-only string if invalid.
- Correctly typed value that does not exist or falls outside the business domain.
- Boundary values for length, format, or range.

### 3.1. Omitting One Field at a Time

To identify which error comes from which field, start by keeping all other fields valid and omitting one target field.

| Test ID | Altered data | Expected result |
|---|---|---|
| TC-REQ-01 | Omit studentId | Reject for missing studentId |
| TC-REQ-02 | Omit courseId | Reject for missing courseId |
| TC-REQ-03 | Omit startDate | Reject for missing startDate |

If the API returns multiple validation errors at once, tests can verify the error set includes all missing fields. Base assertions on the contract regarding order, structure, and count of errors; do not assert only one error if the server is allowed to return multiple.

### 3.2. Omitting Multiple Fields Simultaneously

A test omitting multiple fields is useful for verifying error aggregation and handling incomplete payloads. However, it does not replace single-omission tests when precise traceability is needed.

Verify:

- Are all missing required fields listed?
- Do field names in errors match the schema?
- Can errors be machine-parsed by the client?
- Does the server avoid creating a partial enrollment?
- Do any side effects happen before validation finishes?

### 3.3. Required Fields Nested Inside Objects

A parent object may be optional, while fields inside that object become required when the object appears.

Example:

~~~json
{
  "contact": {
    "email": "learner@example.test",
    "phone": "0900000000"
  }
}
~~~

The contract may specify:

- `contact` is optional.
- If `contact` is present, `email` is required.
- `phone` is optional.
- Neither `email` nor `phone` may be `null` when present.

Then test separately:

- Omit `contact` entirely.
- `contact` is an empty object.
- `contact` has only `email`.
- `contact` is missing `email` but has `phone`.
- `contact` is `null`.
- `contact` has wrong type, e.g., string.
- `email` is `null`.
- `phone` is `null`.

Do not deduce that child fields remain required when the parent object is absent. Confirm conditional required rules from the contract.

## 4. Optional Fields in Requests

Optional fields let clients omit attributes in a valid request. This is helpful when:

- Data is only needed in certain flows.
- The server can derive the information.
- An attribute applies only to one kind of entity.
- The API must remain compatible with legacy clients.
- Attributes are updated independently.

For example, when creating a notification:

~~~json
{
  "recipientId": "USR-1001",
  "message": "Schedule has been updated",
  "channel": "email"
}
~~~

`channel` may be optional if the server has a default channel. `scheduledAt` may be optional if the notification sends immediately without a schedule.

### 4.1. Verifying When Optional Fields Are Omitted

Do not just check that the response succeeded. Determine:

- Is the field ignored completely?
- Does the server assign a default?
- Does the stored value differ from the response value?
- Is user or organization configuration used to derive it?
- Does behavior differ between POST and PATCH?
- Does omitting the field alter another field's behavior?

If the contract specifies `absent` means "no processing requested for attribute," tests must verify the server does not arbitrarily alter existing attributes.

### 4.2. Conditionally Optional Fields

A field may become required only when another field holds a specific value.

Examples:

- `deliveryMethod` is `courier` -> `deliveryAddress` is required.
- `deliveryMethod` is `pickup` -> `pickupLocationId` is required.
- `deliveryAddress` must not be sent in the `pickup` flow if forbidden by contract.

This can be modeled with a decision table:

| deliveryMethod | deliveryAddress | pickupLocationId | Expectation |
|---|---|---|---|
| courier | Present and valid | Not needed | Accept |
| courier | Missing | Any | Reject missing address |
| pickup | Not needed | Present and valid | Accept |
| pickup | Any | Missing | Reject missing pickup location |
| Unsupported value | Any | Any | Reject |

Conditions in the example must be replaced with the API's actual rules. Tests should cover both valid and invalid combinations, especially where optional fields become conditionally required.

## 5. Null and Nullable

In JSON, `null` is a distinct value. It is not the string `"null"`, an empty string, the number `0`, or an absent property.

| Payload | Value |
|---|---|
| Empty object | Property absent |
| middleName is null | Property present, value `null` |
| middleName is empty string | Property present, empty string |
| middleName is string "null" | Property present, four-character text |
| middleName is 0 | Property present, number `0` |
| middleName is false | Property present, Boolean `false` |

A nullable field permits `null` per contract. That does not mean every other value is valid; type and other constraints still apply.

### 5.1. When Null Has Business Meaning

`null` can signify:

- Value unknown.
- Not yet provided.
- Not applicable.
- Cleared/removed.
- Not determined by upstream source.
- No related data.

These meanings are not identical. Define `null` in the context of each field and avoid overloading a single `null` value with conflicting meanings.

For instance, `graduationDate` being `null` may mean the learner has not graduated yet. Meanwhile, `middleName` being `null` may mean no middle name or unknown. The system needs explicit rules if these meanings impact reports or business logic.

### 5.2. Null in Non-Nullable Fields

If a field is non-nullable, requests containing `null` for that property must be rejected per contract.

Example:

~~~json
{
  "studentId": null
}
~~~

Tests should verify:

- Error code or error structure matches the contract.
- Error identifies the exact field and rule.
- Server does not silently replace `null` with an empty string or default unless specified by contract.
- No partial data creation or update occurs.
- `null` does not cause unhandled runtime exceptions.

### 5.3. Null in Nullable Fields

If a field is nullable, verify the system handles `null` with the intended meaning:

- Does the response return `null` or normalize it to another form?
- Does stored data distinguish `null` from `absent`?
- Does business logic handle `null` explicitly?
- Do calculations, filtering, and sorting handle `null` per contract?
- Can clients or consumers read `null` values?

For example, if `middleName` is nullable, sending `null` may be accepted and the response returns `middleName: null`. Do not assume the server will omit the property from the response.

## 6. Default Values and When They Apply

A default is a value used when the client does not supply an attribute under defined conditions. Distinguish server-applied defaults, client-populated defaults, and defaults merely documented in a schema.

For example, an enrollment creation API has a `status` field:

- If the client omits `status`, server sets `pending`.
- If the client sends `status: confirmed`, server still permits this state only per authorization and workflow rules.
- If the client sends `status: null`, server rejects because the field is non-nullable.

### 6.1. Schema-Documented Defaults Are Not Necessarily Automatic Behavior

A `default` value in JSON Schema or OpenAPI is often descriptive metadata indicating an assumed or suggested value when data is absent. Declaring it in the schema alone does not guarantee every validator or server automatically injects that value into payloads.

Distinguish:

- **Documented default:** value noted in schema documentation.
- **Client-side default:** client fills in before sending the request.
- **Server-side default:** server actually applies when the property is absent.
- **Persistence default:** database applies default on insert when column is omitted.
- **Derived default:** server derives from configuration, user, or context.

API tests must verify behavior at the API boundary. If you want to test database defaults, test at the appropriate layer and identify which cases trigger the database default.

### 6.2. Absent vs. Null When a Default Exists

Suppose `status` is optional, server-side default is `pending`, and `null` is disallowed.

| Request | Expected result |
|---|---|
| Omit status | Server assigns `pending` |
| status is pending | Accept `pending` |
| status is confirmed | Accept or reject per permissions and workflow |
| status is null | Reject |
| status is empty string | Reject if no empty enum value exists |

If the contract specifies `null` also triggers the default, that is a separate rule requiring its own test. Never treat `null` as equivalent to `absent` without confirmation.

### 6.3. Static Defaults vs. Dynamic Defaults

Static defaults can be `pending`, `false`, or a fixed enum. Dynamic defaults can be:

- Current timestamp.
- Language from user profile.
- Timezone from organization.
- Currency code from account.
- Quantity per policy.
- Values derived from related resources.

For dynamic defaults, tests should assert rules and value domains rather than matching a hardcoded constant. For instance, if the server sets `createdAt` using server clock, check that the timestamp falls within the request time window and adheres to the specified timezone or format.

### 6.4. Context-Dependent Defaults

If `language` is omitted, the server might use the user profile's language. If no profile language exists, it uses organization config or system language. This is a decision tree, not a simple constant default.

Enumerate the precedence order and test every branch:

1. User has a personal language: use user language.
2. User lacks one, organization has one: use organization language.
3. Neither has one: use published fallback.
4. Client sends an explicit value: handle per permissions and override policy.

Do not infer precedence order from a single case.

## 7. Required, Optional, and Nullable in Schemas

API schemas must independently describe presence, data type, and nullability. Representation syntax depends on the specification standard version used.

### 7.1. JSON Schema and OpenAPI

In JSON Schema, an object's `required` list specifies which properties must appear. Data type and nullability are declared separately.

JSON Schema example:

~~~json
{
  "type": "object",
  "required": ["studentId", "middleName"],
  "properties": {
    "studentId": {
      "type": "string"
    },
    "middleName": {
      "type": ["string", "null"]
    },
    "nickname": {
      "type": "string"
    }
  }
}
~~~

In this example:

- `studentId` is required and non-nullable.
- `middleName` is required yet nullable.
- `nickname` is optional and non-nullable.

OpenAPI 3.1 builds on JSON Schema and represents `null` types accordingly. OpenAPI 3.0 uses `nullable: true` in some cases. When reading or authoring schemas, verify the exact version rather than mixing syntaxes across versions.

Abbreviated OpenAPI 3.0 example:

~~~yaml
type: object
required:
  - studentId
properties:
  studentId:
    type: string
  middleName:
    type: string
    nullable: true
  nickname:
    type: string
~~~

Both `middleName` and `nickname` are outside the `required` list, so they may be omitted. `middleName` accepts `null`; `nickname` does not accept `null` per this schema.

### 7.2. Defaults in Schemas

Example:

~~~yaml
properties:
  status:
    type: string
    default: pending
~~~

The `default` line documents a default value in the schema. It does not prove the server actually applies that value when receiving requests. The API contract or implementation must specify real behavior, and tests must verify it at the endpoint.

### 7.3. Checking Schema-to-Implementation Alignment

Mismatches can happen:

- Schema marks `required` yet server still accepts missing field.
- Schema allows `nullable` yet server errors on `null`.
- Schema forbids `null` yet server silently converts `null` to default.
- Schema lists `default` yet server fails to apply it.
- Actual response omits a field promised to always appear.
- Client code generated from schema handles `absent` differently from the server.

Contract tests should compare published schemas against real requests/responses in representative scenarios. Do not merely check that the schema file itself is syntactically valid.

## 8. Requests and Responses Have Different Rules

A field may be optional in requests yet always appear in responses. For instance, clients do not need to send `createdAt`, while the server always returns `createdAt` after creating the resource.

Conversely, a field may be required in requests yet omitted from responses because it carries internal or sensitive data.

Describe request schemas and response schemas separately.

### 8.1. Request and Response Example

Request:

~~~json
{
  "studentId": "STU-1001",
  "courseId": "COURSE-200"
}
~~~

Response:

~~~json
{
  "registrationId": "REG-9001",
  "studentId": "STU-1001",
  "courseId": "COURSE-200",
  "status": "pending",
  "createdAt": "2027-01-10T09:30:00Z",
  "note": null
}
~~~

In this example:

- Client must send `studentId` and `courseId`.
- Server generates `registrationId`, `status`, and `createdAt`.
- `note` may always appear in the response yet be nullable.
- Client must not send `registrationId` itself if the contract forbids it.

### 8.2. Checking Responses When Data Is Absent

If a response contains a nullable field, tests must verify whether the server returns `null` or omits the key when data is unavailable. These two behaviors can affect generated-type clients, deserializers, and UI logic differently.

For instance, a response might promise `middleName` is always present as `null` when unknown. If the server omits the property completely, that can be a contract violation even if the client tolerates it.

### 8.3. Server-Managed Fields

Fields like `id`, `createdAt`, `updatedAt`, `status`, or `ownerId` are server-managed. Requests may forbid clients from sending them, or the server must ignore them and never trust client-supplied values.

Tests should verify:

- Is the field rejected, ignored, or accepted per contract?
- Can the client overwrite server-owned fields?
- Does the response reflect server-managed values?
- Does sending disallowed fields trigger any side effects?

This is also authorization and mass-assignment testing, not merely data-type validation.

## 9. Null, Absent, and Default During Data Updates

The difference between `absent` and `null` is especially critical in update APIs. Creation requests often interpret missing fields via defaults or initial states. Update requests often interpret missing fields as "keep the current value."

Suppose the current profile is:

~~~json
{
  "displayName": "An",
  "middleName": "Minh",
  "timezone": "Asia/Ho_Chi_Minh"
}
~~~

During updates, rules may specify:

- Absent: do not change the field.
- Null: clear the value if nullable and clearing is supported by the API.
- Concrete value: replace the current value.
- Empty value: store empty string or reject per contract.

### 9.1. PATCH

PATCH is commonly used for partial resource updates, though exact semantics depend on media type and contract.

For a custom PATCH API, the contract may specify:

- Omit `middleName`: keep existing value.
- `middleName` is `null`: clear the value.
- `middleName` is a valid string: update the value.

Tests must verify all three cases and check post-update persisted data.

### 9.2. JSON Merge Patch

Under JSON Merge Patch, `null` inside a patch object means removing the corresponding member from the target resource. This is a rule of the patch format, not a universal rule for all PATCH APIs.

A patch example:

~~~json
{
  "middleName": null
}
~~~

may instruct deleting the `middleName` member from the resource. If the API needs to represent an actual `null` value rather than deletion, choose an appropriate format or contract.

Arrays in JSON Merge Patch are typically replaced as a whole value; do not assume individual array items can be patched independently simply because PATCH is used.

### 9.3. JSON Patch

JSON Patch represents explicit operations such as `add`, `remove`, `replace`, `move`, `copy`, and `test`. In this format, deleting a property is expressed with `remove`, while setting a `null` value is a `replace` or `add` operation with value `null` if permitted by schema.

Example:

~~~json
[
  {
    "op": "remove",
    "path": "/middleName"
  }
]
~~~

and:

~~~json
[
  {
    "op": "replace",
    "path": "/middleName",
    "value": null
  }
]
~~~

These two requests have distinct meanings. Tests must match the exact patch format published by the endpoint.

### 9.4. PUT and Full Resource Replacement

PUT generally represents replacing the resource per contract. Fields omitted from the payload may be cleared, reset to default, or render the request invalid. Do not apply PATCH rules to PUT unless specified by the contract.

Tests must verify:

- Are omitted optional fields preserved or cleared?
- Are defaulted fields reapplied?
- Do missing required fields fail the request?
- Are nullable fields sent as `null` persisted properly?
- Are server-managed fields preserved?

## 10. Field and Data Structure Validation

Presence and nullability are just the first step. When a field is present, test its type, format, domain, and cross-field relationships.

### 10.1. Strings

Data partitions to consider:

- Standard valid string.
- Empty string.
- Whitespace-only string.
- Minimum-length string.
- Maximum-length string.
- Oversized string.
- Unicode and Vietnamese diacritics.
- Control characters or characters needing escaping.
- Strings with leading/trailing spaces.
- Strings resembling null (e.g., `"null"`) that are actual text.

If the contract includes trimming rules, tests must verify whether the server saves the trimmed value or rejects it. Never assume normalization happens automatically.

### 10.2. Numbers

Common partitions:

- Integers and decimals.
- `0` and `-0` if supported by type.
- Negative and positive values.
- Domain boundary values.
- Out-of-bounds numbers.
- Numeric strings.
- Oversized numbers causing overflow or precision loss.
- Values with many decimal places.

For monetary amounts, determine representation type, units, and rounding rules. JSON has no dedicated decimal type; servers may use integer, decimal, or floating-point internally.

### 10.3. Booleans

`false` is a valid value, not `absent`. A classic bug occurs when code uses truthy checks to decide whether a field was supplied, causing `false` to be ignored as if the field were missing.

Tests must distinguish:

- Absent.
- `null`.
- `false`.
- `true`.
- Wrong-type values like string `"false"` or number `0` when the schema requires strict Booleans.

### 10.4. Arrays and Objects

For arrays:

- Absent.
- Null.
- Empty array.
- Single element.
- Multiple elements.
- Null element.
- Wrong-type element.
- Duplicate elements.
- Counts near and over limits.

For objects:

- Absent.
- Null.
- Empty object.
- Complete fields.
- Missing required child field.
- Null child field.
- Undefined fields.
- Deeply nested structures.

Never assume an empty array equals `absent`. An empty array may mean "zero items," whereas `absent` means "list not supplied."

## 11. Undefined Fields and Extra Data

An API may define how properties outside the schema are handled:

- Reject the request.
- Ignore unknown fields.
- Retain fields in extension metadata.
- Allow fields under an extensibility policy.

Tests must verify this behavior because old and new clients may send differing payloads.

Example:

~~~json
{
  "studentId": "STU-1001",
  "courseId": "COURSE-200",
  "unexpectedField": "extra"
}
~~~

Do not assume the server always rejects extra fields. Some APIs ignore them to support compatibility. However, sensitive or server-managed fields must be protected from mass assignment.

Security tests should try sending fields like `role`, `isAdmin`, `ownerId`, or `status` if clients are not permitted to control them. Expected outcomes must follow the contract and authorization policy.

## 12. Designing a Per-Field Test Matrix

A matrix can be built across independent dimensions:

| Dimension | Cases |
|---|---|
| Presence | Absent, present |
| Nullability | Null, non-null |
| Type | Valid type, wrong type |
| Content | Valid, empty, boundary, out-of-domain |
| Default | No default, static default, dynamic default |
| Context | Dependent conditions true, false |
| Operation | Create, Read, Update, Replace |
| Permission | Authorized, unauthorized, changed permission |

You do not need the Cartesian product of every dimension. Use business rules and risk to select high-value cases.

### 12.1. Consolidated Matrix for a Single Field

Suppose `nickname` is optional, nullable, string, and has no default:

| Test ID | Payload | Expectation |
|---|---|---|
| TC-NICK-01 | Missing nickname | Accept; do not auto-generate a nickname |
| TC-NICK-02 | nickname is null | Accept null |
| TC-NICK-03 | nickname is "Mây" | Accept and store accurately |
| TC-NICK-04 | nickname is empty string | Per empty-string rules |
| TC-NICK-05 | nickname is number 10 | Reject wrong type |
| TC-NICK-06 | nickname exceeds maxLength | Reject per limit |

Suppose `status` is optional, non-nullable, enum, with default `pending`:

| Test ID | Payload | Expectation |
|---|---|---|
| TC-STATUS-01 | Missing status | Server applies `pending` |
| TC-STATUS-02 | status is pending | Accept |
| TC-STATUS-03 | status is confirmed | Per permissions and workflow |
| TC-STATUS-04 | status is null | Reject |
| TC-STATUS-05 | status is empty string | Reject invalid enum |
| TC-STATUS-06 | status is unknown | Reject unsupported value |

### 12.2. Testing Multi-Field Combinations

After checking individual fields independently, test key interactions:

- Field A absent makes Field B required.
- Does Field A being `null` change B's default?
- Value of A dictates the valid type or domain of B.
- Do two defaulted fields depend on ordering?
- Does one invalid field cause the server to skip validating another field?
- Does a `null` field affect totals or state calculations?

Decision tables help express combinations with distinct behavior. With many parameters, pairwise or t-way can cover general interactions, while mandatory rules and high-risk cases still receive direct tests.

## 13. Testing Validation Errors and Atomicity

When a request omits a field or sends disallowed `null`, the server must return an error per contract. Meanwhile, data must not be partially altered if the operation is specified as atomic.

Assertions can include:

- HTTP status code is accurate.
- Error code is stable.
- Offending field is accurately identified.
- Message or error detail leaks no sensitive info.
- No record created.
- No resource partially updated.
- No success events emitted.
- No money deducted or slots reserved.
- Retrying after fixing the request works normally.

For instance, an enrollment request missing `courseId` must not create an enrollment record with `courseId` null and only then return an error. Tests must check the authoritative persisted state after the request.

### 13.1. Validation Order and Aggregated Errors

Contracts may specify returning the first error or returning a list of all errors. Tests must align with the policy.

If error order is not guaranteed, do not assert an exact ordered list comparison. Compare sets of error codes and field paths. If precedence order matters to clients, specify it clearly.

### 13.2. Do Not Let Validation Errors Become Server Errors

`null` or wrong-type data is expected invalid input. The server must handle it per contract without raising uncontrolled 500 errors or internal stack traces.

Tests should distinguish:

- Expected validation errors.
- Business errors.
- Authentication or authorization errors.
- Infrastructure errors.
- Unexpected programming bugs.

## 14. Compatibility Across Client and Server Versions

As an API evolves, fields may be added, changed from required to optional, or have defaults altered. Such changes can impact existing clients.

### 14.1. Adding Optional Fields

Adding optional fields is usually less disruptive than adding required fields, yet can still break clients if:

- Server rejects unknown fields and a new client sends the new field to an old server.
- New response has a different type or structure.
- Generated clients do not handle `null` or new fields.
- A new default alters business behavior.

Compatibility tests should test old clients against new responses and new servers against old requests within the supported window.

### 14.2. Adding Required Fields

Adding a required field to a request can cause legacy clients omitting that field to be rejected. This is typically a breaking change unless managed via versioning or a migration path.

Options to consider:

- Add the field as optional first.
- Apply a well-justified server-side default.
- Support versions in parallel.
- Announce a transition period.
- Measure clients still sending legacy payloads.
- Flip to required only once clients are updated and the new contract takes effect.

### 14.3. Changing Defaults

Changing a default can make clients omitting the field receive different behavior even with unchanged payloads. This is a behavioral change and must be evaluated as a contract change.

For example, changing default visibility from `private` to `public` impacts data access permissions. Regression tests must verify field-omitting requests before and after the change under the right API version.

### 14.4. Changing Nullability

Changing a nullable field to non-nullable can cause legacy requests to be rejected or new responses to become incompatible with clients. Changing the reverse can also expose clients to `null` where generated types forbid it.

Check schema diffs, generated clients, existing stored data, and response consumers.

## 15. Complete Example: Student Profile Creation

Suppose a profile creation API has this contract:

- `studentId`: required, string, non-nullable.
- `fullName`: required, string, non-empty.
- `middleName`: optional, nullable string.
- `email`: required, valid format string.
- `language`: optional, non-nullable; default from user profile, fallback `vi`.
- `notificationsEnabled`: optional, Boolean; default `true`.

### 15.1. Rules Table

| Field | Required | Nullable | Default | Other rules |
|---|---|---|---|---|
| studentId | Yes | No | No | Must exist and caller authorized to use |
| fullName | Yes | No | No | Non-empty; length limits |
| middleName | No | Yes | No | Null preserved per contract |
| email | Yes | No | No | Valid format and unique if required by rules |
| language | No | No | From profile, fallback `vi` | Accepts only supported languages |
| notificationsEnabled | No | No | `true` | Strict Boolean |

### 15.2. Representative Test Suite

| Test ID | Variation | Expected result |
|---|---|---|
| TC-STU-01 | Full valid payload | Profile created successfully |
| TC-STU-02 | Missing studentId | Reject missing field |
| TC-STU-03 | studentId is null | Reject null |
| TC-STU-04 | fullName is empty string | Reject per non-empty rule |
| TC-STU-05 | Omit middleName | Create profile; do not auto-fill middle name |
| TC-STU-06 | middleName is null | Accept and preserve null |
| TC-STU-07 | Omit language, profile has en | Use `en` |
| TC-STU-08 | Omit language, profile has no value | Use `vi` |
| TC-STU-09 | language is null | Reject |
| TC-STU-10 | Omit notificationsEnabled | Apply `true` |
| TC-STU-11 | notificationsEnabled is false | Preserve `false`, do not replace with default |
| TC-STU-12 | notificationsEnabled is string "false" | Reject wrong type |

### 15.3. Detailed Test Cases

**TC-STU-11 — `false` Value Is Not Overwritten by Default `true`**

- **Requirement ID:** REQ-STU-NOTIFY-02.
- **Objective:** Verify the server distinguishes Boolean `false` from an omitted field.
- **Preconditions:** Caller has permission to create profiles; required fields valid; profile has no override config.
- **Input:** `notificationsEnabled` is `false`.
- **Steps:** Send profile creation request, then read back the resource using the returned ID.
- **Expected result:** Profile is created; `notificationsEnabled` is `false` in both response and persisted data.
- **Assertions:** Value is not turned into `true`; no default applied when field is explicitly present as `false`.
- **Potential defect detected:** Code using truthy checks treats `false` as `absent`.

**TC-STU-07 — Language Default Taken from User Profile**

- **Requirement ID:** REQ-STU-LANGUAGE-01.
- **Objective:** Verify context-aware default when client omits `language`.
- **Preconditions:** Current user has `language` set to `en`; system fallback is `vi`.
- **Input:** Request lacks `language` field.
- **Steps:** Create profile using current user, read resource back.
- **Expected result:** New profile language is `en`.
- **Assertions:** Server consults user profile before system fallback; response and persisted data match.
- **Potential defect detected:** Server always uses fallback or pulls wrong language from unrelated config.

## 16. Complete Example: Profile Update via PATCH

Suppose the existing profile has `middleName` equal to `Minh`, and the PATCH API specifies:

- Absent: keep unchanged.
- Null: clear value.
- Valid string: replace value.
- Empty string: reject.

Tests:

| Test ID | Patch payload | Expected result |
|---|---|---|
| TC-PATCH-01 | Empty object | middleName stays `Minh` |
| TC-PATCH-02 | middleName is null | middleName is cleared or set to null per contract |
| TC-PATCH-03 | middleName is Quang | middleName becomes `Quang` |
| TC-PATCH-04 | middleName is empty string | Reject; existing data unchanged |
| TC-PATCH-05 | middleName is number 10 | Reject wrong type; existing data unchanged |

### 16.1. Detailed Test Cases

**TC-PATCH-01 — Omitting a Field Leaves Current Value Unchanged**

- **Requirement ID:** REQ-PROFILE-PATCH-01.
- **Objective:** Distinguish `absent` from `null` in a partial update operation.
- **Preconditions:** Profile exists; `middleName` is `Minh`; caller has update permission.
- **Input:** PATCH body is an empty object.
- **Steps:** Send PATCH and read back the profile.
- **Expected result:** Request processed per contract; `middleName` remains `Minh`.
- **Assertions:** Field is not deleted, set to null, or reset to a default.
- **Evidence:** Request, response, pre-update and post-update data.

**TC-PATCH-02 — Null Clears Value per API Rules**

- **Requirement ID:** REQ-PROFILE-PATCH-02.
- **Objective:** Verify `null` means clearing the value on this endpoint.
- **Preconditions:** Profile has `middleName`; API permits clearing this field with `null`.
- **Input:** `middleName` is `null`.
- **Expected result:** Middle name value cleared or represented as `null` per response contract.
- **Assertions:** Old value is not retained; not replaced with empty string or another default.
- **Evidence:** Request, response, and persisted state.

These expectations apply only to this example's hypothetical PATCH contract. If an endpoint uses JSON Merge Patch or JSON Patch, follow the exact semantics of that media type.

## 17. Checking Defaults and Nulls at the Storage Layer

An API may map `absent` and `null` to the same or different representations in the database. Know which layer is responsible for applying defaults.

Example:

- Client omits `status`.
- API layer applies `pending`.
- Database receives value `pending`.

Or:

- API layer does not set `status`.
- Database defaults to `pending` when inserting without the column.

Both implementations can yield identical responses yet differ across transactions, triggers, migrations, and alternative write paths.

Tests at the API layer verify the observable contract. Integration or persistence tests verify database defaults if that is a responsibility needing protection.

### 17.1. Null and SQL NULL

SQL `NULL` is not the same as an empty string or `0`. When mapping from JSON, determine:

- Is JSON `null` stored as SQL `NULL` or rejected?
- Does `absent` cause the column to receive a default?
- Does the column have a `NOT NULL` constraint?
- Does the ORM auto-assign defaults or skip `null`?
- How do queries and aggregates handle `NULL`?

Never infer API behavior solely from the database schema. The public contract is the authority for API tests.

### 17.2. Verifying No Partial Data Writes

If a request has multiple fields and one is invalid, verify the transaction leaves no partial data behind. For example, missing `email` must not insert a profile without an email if `email` is required.

Verify record counts before and after, foreign-key relationships, audit logs, and emitted events. Choose evidence matching the architecture and committed atomicity.

## 18. Contract Testing and Schema Testing

Contract testing verifies that provider and consumer adhere to a shared contract. For required, optional, nullable, and default fields, test both sides.

### 18.1. Provider Contract Tests

The provider must verify:

- Requests missing required fields are rejected.
- Optional fields can be absent.
- `null` is accepted where permitted.
- `null` is rejected where disallowed.
- Defaults apply under the right conditions.
- Responses adhere to published required and nullability rules.
- Unknown fields are handled per policy.
- Error schemas are consistent.

### 18.2. Consumer Contract Tests

The consumer must verify:

- It can omit optional fields when appropriate.
- It does not send `null` into non-nullable fields.
- It handles responses containing `null`.
- It handles new fields or missing response fields if allowed by contract.
- It does not rely on defaults the server has not committed to.
- It preserves distinctions among `false`, `0`, empty, and `absent` when serializing requests.

### 18.3. Checking Serialization and Deserialization

A client can lose the distinction between `absent` and `null` when serializing an internal object to JSON. For example, a serializer library might drop `null` fields, or always emit keys with `null`.

Inspect the actual payload on the wire, not just the pre-serialized object. For responses, verify consumer deserialization preserves optional or null states properly.

## 19. Tracing Data Fields to Requirements and Tests

Each important field should have a rule record clear enough to generate tests and maintain them as the schema evolves.

| Traceability field | Question |
|---|---|
| API / Operation ID | Which endpoint or operation? |
| Field path | Where is the field located in the payload? |
| Direction | Request, response, or both? |
| Required | Is presence mandatory? |
| Nullable | Is `null` allowed? |
| Default | What value and who applies it? |
| Validation | Which types, formats, domains, and limits? |
| Conditional rule | Does it depend on another field or state? |
| Update semantics | What do absent, null, and value mean during updates? |
| Requirement / Rule ID | Which source business rule? |
| Test IDs | Which tests verify each case? |
| Evidence | Which response, record, log, or schema diff? |

### 19.1. Bidirectional Traceability

From a schema or requirement, teams must locate tests verifying:

- Required fields.
- Optional fields.
- Nullability.
- Defaults.
- Conditional dependencies.
- Update behavior.
- Response contract.

From a test, teams must trace back to the field, endpoint, rule, and contract version it protects.

If a field changes from optional to required, a traceability matrix identifies impacted clients and tests. If a default changes, you can locate tests sending requests without that field.

## 20. Test Design Process for API Fields

You can apply the following workflow:

1. **Identify the operation:** pick the endpoint and request/response schemas.
2. **List field paths:** note nested fields and server-managed fields alike.
3. **Read required rules:** determine which fields must appear.
4. **Read nullability:** determine which fields allow `null`.
5. **Determine defaults:** record values, sources, and when they apply.
6. **Read validation rules:** types, enums, formats, lengths, ranges, and cross-field constraints.
7. **Determine update semantics:** distinguish `absent`, `null`, and values for POST, PUT, PATCH.
8. **Build the matrix:** select absent, null, valid, invalid, empty, and boundary cases.
9. **Identify the oracle:** which schema, requirement, or contract defines the result.
10. **Write assertions:** verify response, persisted state, and relevant side effects.
11. **Check compatibility:** review old clients, new clients, and server versions.
12. **Trace:** link tests to field paths, operations, and requirements.
13. **Review:** ensure documented defaults are never mistaken for enforced defaults.

### 20.1. Test Case Template

| Field | Content |
|---|---|
| Test ID | Test identifier |
| API / Operation | Endpoint and method |
| Requirement ID | Source requirement |
| Field path | Attribute path |
| Required / Optional | Presence rule |
| Nullable | Null rule |
| Default | Default value and source |
| Initial state | Resource state if an update |
| Request payload | Exact payload |
| Expected status | HTTP status or operation outcome |
| Expected response | Schema and values to verify |
| Persistence assertion | Stored state if in scope |
| Side effects | Events, transactions, or notifications |
| Evidence | Request, response, records, and logs |

## 21. Contract Review Checklist

Before finalizing test design, verify:

- Are `required` and `nullable` described independently?
- Is `absent` distinguished from `null`?
- Are empty strings, empty arrays, empty objects, `0`, and `false` considered separately?
- Is a default schema-descriptive, client-side, or server-side?
- Are default sources and precedence order clear?
- Do nested fields have conditional required rules?
- Are server-managed fields protected?
- How are unknown fields handled?
- Are distinct semantics defined for POST, PUT, and PATCH?
- Does `null` in PATCH mean clear or assign `null`?
- Do error responses follow structure and leak no data?
- Do failing requests leave partial data or partial side effects?
- Do responses maintain required and nullability guarantees?
- Do client serialization and deserialization preserve `absent`/`null` differences?
- Do schema and implementation match?
- Are tests linked to operations, field paths, and requirements?

## 22. Common Pitfalls

**Equating required with non-nullable:** Required only states the key must appear; nullability is a separate rule. Test both dimensions independently.

**Equating optional with nullable:** Optional allows omitting the field. If provided, `null` may still be invalid.

**Treating null as absent:** The two payloads carry different semantics and can yield different update outcomes. Write separate tests.

**Treating false or 0 as missing:** Truthy logic can drop valid values. Verify serialization and handling of Boolean or numeric values.

**Assuming schema defaults apply automatically:** A default may merely be an annotation. Verify the server actually applies it at the endpoint.

**Checking only success responses:** Servers may return the right response while saving wrong data or creating side effects. Verify authoritative state.

**Skipping nested fields:** An optional parent object does not mean all child fields are optional when the parent appears. Model nested conditions.

**Using one rule across all HTTP methods:** `absent` in POST, PUT, and PATCH can carry different meanings. Follow endpoint semantics.

**Assuming null in PATCH always means delete:** This holds only for specific formats or contracts. Confirm media type and semantics.

**Ignoring server-managed fields:** Clients may try sending `role`, `ownerId`, or `status`. Test mass-assignment protection and authorization.

**Not verifying validation failures:** 500 errors or partial writes can slip past if tests only check that a request was rejected.

**Skipping compatibility review when changing required/default/nullability:** Schema updates can break old clients or alter behavior. Assess consumers and API versions.

## Conclusion

Designing tests for API fields requires separating presence, nullability, and default behavior. Required fields can be nullable; optional fields can be non-nullable; `null` differs from `absent`; defaults documented in schemas do not guarantee server enforcement. Testers must identify these rules individually for requests, responses, and each update method, then build appropriate data matrices, assertions, and traceability. By checking validation, defaults, persisted state, side effects, and client-server compatibility, test suites uncover contract mismatches that are easily overlooked.
