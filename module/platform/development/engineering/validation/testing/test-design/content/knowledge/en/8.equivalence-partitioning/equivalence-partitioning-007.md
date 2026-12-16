# Handling Null, Missing Fields, Empty Strings, and Whitespace

## Objective and Scope

When testing inputs, values that appear to have "no data" are often lumped into a single group. This grouping easily masks bugs because **missing fields**, **null values**, **empty strings**, and **whitespace-only strings** can carry different business meanings. The system may apply a default value when a field is omitted, clear data when receiving null, reject an empty string, or normalize whitespace before saving.

Within the scope of **VALIDATION_TESTING_TEST_DESIGN**, this lesson applies equivalence partitioning to distinguish these input forms. The goal is to identify input partitions that share the same behavior per the contract, choose representative data, and verify expected outcomes across UI, API, processing layer, and persisted data.

After this lesson, learners will be able to:

- Distinguish absent fields, null, empty strings, whitespace-only strings, and strings with content.
- Explain why the same value can carry different meanings during creation, update, or deletion.
- Determine required, optional, nullable, and blank rules for each field.
- Design equivalence partitions and choose appropriate representative values.
- Test leading, trailing, internal whitespace, and Unicode whitespace characters.
- Verify normalization, storage, response, and data consistency rules.
- Catch bugs as data flows through forms, APIs, serializers, business layers, and databases.
- State expected results clearly and link test cases to source rules.

## 1. Why Must "No Data" Forms Be Distinguished?

A data field can lack a value in multiple ways. These ways are not synonymous:

| Input form | Common meaning | JSON example |
|---|---|---|
| Missing / absent field | Property is not sent in the message. | Empty object: `{}` |
| Null | Property is sent and its value is null. | `middleName` property with value null |
| Empty string | String of length 0 is sent. | `middleName` is string `""` |
| Whitespace-only | String has characters, yet after stripping whitespace no content remains. | `middleName` is a string of three spaces |
| String with content | Has non-whitespace characters per chosen rule. | `middleName` is `"An"` |

Several other forms also need differentiation when relevant to the contract:

- String with leading or trailing whitespace, e.g., **" An "**.
- String with internal whitespace, e.g., **"Nguyen Van An"**.
- String containing tabs or newlines.
- String containing Unicode whitespace, e.g., non-breaking space.
- Literal string **"null"** or **"undefined"**; these are text strings, not null values or missing fields.
- Wrong-type values such as numbers, booleans, arrays, or objects when a string is expected.

If an API receives a `middleName` property with value null, the processing layer might interpret it as the user wanting to clear the middle name. If the API lacks the `middleName` property, the system might interpret it as no change requested. If an empty string is sent, the system might reject it or store an empty value per the contract. Merging these three cases into one partition eliminates the ability to test critical rules.

## 2. Distinguishing Required, Optional, Nullable, and Blank

These properties are frequently confused. They answer different questions:

- **Required:** must the property be present in the request?
- **Optional:** can the property be omitted?
- **Nullable:** if the property is present, is the value null accepted?
- **Blank allowed:** are empty strings or whitespace-only strings accepted?

An optional field is not automatically nullable. A required field can still be nullable if the contract mandates the property appear yet accepts null. A non-null string can still be empty or contain only whitespace.

### 2.1. Rule Matrix

| Rule | Missing field | Null | Empty string | Whitespace-only | String with content |
|---|---|---|---|---|---|
| Required, non-null, non-blank | Reject | Reject | Reject | Reject | Accept if other constraints pass |
| Optional, non-null, non-blank | Accept with default or keep unchanged | Reject | Reject | Reject | Accept |
| Required, nullable | Reject | Accept | Per separate rule | Per separate rule | Accept |
| Optional, nullable | Accept | Accept | Per separate rule | Per separate rule | Accept |
| Optional, blank allowed | Accept | Depends on nullable rule | Accept | Accept or normalize per contract | Accept |

This table describes independent dimensions, not a universal standard applied uniformly to every product. For numeric, boolean, date, or object fields, empty string and whitespace concepts do not apply directly. Rules must be defined per data type.

### 2.2. Example Per-Field Matrix

Suppose a user profile API has three fields:

- **displayName:** required on creation, non-null, non-blank; leading and trailing whitespace is trimmed.
- **middleName:** optional and nullable on update; missing means keep unchanged, null means clear, string with content means replace; empty strings and whitespace-only are rejected.
- **marketingConsent:** optional, non-nullable; missing means keep unchanged, true or false are valid values.

| Field | Missing | Null | Empty / whitespace | Valid value |
|---|---|---|---|---|
| displayName on create | Reject | Reject | Reject after normalization | String with content |
| middleName on PATCH | Keep unchanged | Clear value | Reject | Replace with new string |
| marketingConsent on PATCH | Keep unchanged | Reject | Not applicable | Boolean true or false |

This example illustrates that rules belong to each field and each operation. Do not establish a blanket "all empty fields are the same" rule across an entire API.

## 3. Semantics Depend on Create, Update, and Replace Operations

The exact same payload can yield different results depending on the operation type.

### 3.1. Create

When creating, a missing field may:

- Be rejected because it is a required field.
- Receive a business-defined default value.
- Be stored as having no value.
- Be computed from another field or configuration.

Null may be rejected or accepted if the field is nullable. An empty string may be invalid even if the field is optional.

Example profile creation:

~~~http
POST /profiles
Content-Type: application/json

{
  "displayName": "Lan"
}
~~~

If `middleName` is optional, omitting the field may create a profile with no middle name yet. Sending `middleName` as null depends on the nullable contract. Sending an empty string may be rejected to avoid storing meaningless data.

### 3.2. Partial Update (PATCH)

In many PATCH contracts, a missing field means keep the current value. Null can mean clear the value; an empty string can mean empty data or be rejected.

Example profile currently having middle name "Minh":

| Payload | Expected meaning in illustrative contract |
|---|---|
| Empty object | Keep middle name "Minh". |
| middleName = null | Clear middle name. |
| middleName = empty string | Reject because empty string is invalid. |
| middleName = three spaces | Reject because whitespace-only. |
| middleName = "An" | Replace middle name with "An". |

This is an illustrative convention, not a mandatory meaning for every PATCH API. An API could specify null means unchanged, empty string means clear, or another behavior. The oracle must come from the specific contract.

### 3.3. Full Replacement (PUT)

PUT is typically used to send a full representation of a resource, yet handling of missing fields still depends on the API contract. Some systems treat missing fields as errors; others apply default values or clear current values.

Do not infer that PATCH and PUT share the same semantics. Design separate tests for each operation if the contract specifies differences.

### 3.4. Deleting Data

Deletion can be done via a dedicated endpoint, a business command, or a null value in PATCH. Clarify:

- Soft delete or hard delete?
- Is clearing a required field allowed?
- Does null mean delete, or is null stored as an actual value?
- Must an audit log be written?
- Are default values reapplied?
- Are related fields modified?

Do not use an empty string as a deletion signal unless the contract specifies so.

## 4. Semantics Across Different Data Layers

A value can be transformed before reaching business logic. When designing tests, understand which layer is responsible for distinguishing and normalizing data.

### 4.1. JSON

In JSON:

- An absent property differs from a property with value null.
- An empty string is a syntactically valid JSON string.
- The string `"null"` is text, not null.
- JSON has no `undefined` value.
- Properties with `undefined` values in some application-side serializers may be stripped from JSON when generating messages.

Example:

~~~json
{}
{"name": null}
{"name": ""}
{"name": "   "}
{"name": "null"}
~~~

The five payloads above must be treated as five separate input partitions when the contract specifies different handling.

### 4.2. HTML Forms and Form Data

Data from browsers can carry semantics different from JSON:

- A blank text input usually submits an empty string if the field is submitted.
- An unchecked checkbox usually does not appear in submitted data.
- A disabled control is usually not sent.
- A select with an empty option may submit an empty string.
- Forms do not natively represent null the same way JSON does; the conversion layer needs explicit rules.

Therefore, UI testing must inspect the actual transmitted payload. An input box appearing blank does not prove the API receives a missing field; it may receive an empty string.

### 4.3. Query Parameters and URLs

Distinguish:

- Parameter absent: `/search`
- Parameter with empty value: `/search?q=`
- Parameter with encoded spaces: `/search?q=%20%20`
- Parameter with text null: `/search?q=null`

Frameworks or reverse proxies may decode and normalize data before the application handles it. Tests should verify at the boundary specified by the contract, while confirming the actual value reaching business logic.

### 4.4. Databases

At the database layer, distinguish:

- SQL NULL: absence of value in the data model.
- Empty string: a text value of length 0 in DBMSs that store them distinctly.
- Whitespace-only string: a text value containing characters.
- Default value: applied when an INSERT statement omits a column or uses the DEFAULT keyword per DBMS rules.

Typically, omitting a column on INSERT causes the database to apply DEFAULT; passing NULL explicitly stores NULL if the column allows it. However, details depend on DBMS, schema, and actual SQL statements. Some DBMSs handle empty strings distinctly; for example, Oracle treats zero-length character strings as NULL in standard character types. Verify the behavior of the data platform in use.

Do not infer stored data solely from API responses. If requirements need to distinguish missing, null, and empty, tests should verify both the persisted value and how it is returned on subsequent reads.

### 4.5. ORMs and Data Mappers

An ORM or serializer may transform values:

- Omit `undefined` properties.
- Convert null to SQL NULL.
- Assign default values when fields are absent.
- Trim strings before saving.
- Convert empty strings to null.
- Ignore non-updatable fields.

These behaviors must be verified under actual configuration and versions. A unit test for a validator might pass while the serializer already transformed the payload before the validator received the data.

## 5. Equivalence Partitioning for Null, Missing, Empty, and Whitespace

Equivalence partitioning divides the input domain into partitions where values within the same partition are expected to produce similar behavior. For text fields, do not simply split into "has data" and "no data."

### 5.1. Common Input Partitions

For a string field, you can start with the following partitions:

| Partition | Example | Test question |
|---|---|---|
| E1 – Missing field | Property absent | Does it apply a default, keep unchanged, or return an error? |
| E2 – Null | null | Is it nullable? Does it mean clear? |
| E3 – Empty string | String `""` | Is it accepted or rejected? |
| E4 – ASCII whitespace only | Three spaces | Is it trimmed to empty? |
| E5 – Tabs / newlines | Tab or newline | Does the validator recognize them as whitespace? |
| E6 – Unicode whitespace | NBSP, EM SPACE, IDEOGRAPHIC SPACE | Does the trim rule cover supported characters? |
| E7 – Leading/trailing whitespace | `" Lan "` | Is it normalized before saving or comparing? |
| E8 – Internal whitespace | `"Nguyen Van An"` | Is internal whitespace preserved? |
| E9 – Normal string with content | `"Lan"` | Is it accepted? |
| E10 – String resembling keyword null | `"null"` | Is it confused with a null value? |
| E11 – Wrong data type | `42`, `true`, `[]` | Does it return the proper type error? |

This is an initial partition set. Not every field needs all partitions tested. Base selection on data type, contract, and risk.

### 5.2. Defining Equivalence Partitions Based on Behavior

Two values should only sit in the same partition if they are expected to share the same handling per the contract.

For example, if rules state any string that is empty after trimming will be rejected, an empty string, a string of spaces, and a tab-only string can belong to the same "blank rejected" partition at the business layer. Nevertheless, pick at least a few distinct representative examples to verify the trimmer recognizes each character properly.

Conversely, missing and null should not be merged if missing means keep unchanged while null means clear. They might both result in an empty displayed value yet exert different effects on data.

### 5.3. Valid and Invalid Partitions

For the `displayName` field in the example:

| Partition | Representative value | Valid? | Result |
|---|---|---|---|
| Missing | Omitted | Invalid on create | Report required field error |
| Null | null | Invalid | Report type or null-value error |
| Empty | String `""` | Invalid | Report cannot be empty error |
| Blank | Three spaces | Invalid | After trim no content remains |
| Leading/trailing spaces | `" Lan "` | Valid after normalization | Save or return `"Lan"` |
| Normal string | `"Lan"` | Valid | Accept |
| Wrong type | 42 | Invalid | Report data type error |
| Literal null text | `"null"` | Per naming rules | Do not auto-convert to null |

The string `"null"` is not automatically a valid or invalid name; that depends on content policy. The critical point is not interpreting it as JSON null merely because the two values are written similarly.

## 6. Detailed Whitespace Analysis

Whitespace is not just the ASCII space. Languages, libraries, and runtimes may define different whitespace character sets.

### 6.1. Leading, Trailing, and Internal Whitespace

For the string `"  Nguyen Van An  "`:

- Leading whitespace may be removed.
- Trailing whitespace may be removed.
- Whitespace between words usually must be preserved.
- Some products may specify collapsing multiple consecutive internal spaces into one; only do so if required.

Distinguish transformations:

| Transformation | Example | Effect |
|---|---|---|
| Trim ends | `" Lan "` → `"Lan"` | Strips whitespace at both ends |
| Collapse whitespace | `"Nguyen   Van"` → `"Nguyen Van"` | Collapses consecutive whitespace sequences |
| Remove all whitespace | `"Nguyen Van"` → `"NguyenVan"` | Removes internal whitespace as well |
| Preserve exactly | `" Lan "` → `" Lan "` | Keeps original data unchanged |

Do not interchange these policies. For human names, addresses, or free-form content, removing all whitespace can alter meaning.

### 6.2. Whitespace Characters Often Needing Consideration

| Character | Unicode code point | Description |
|---|---|---|
| Space | U+0020 | ASCII space |
| Tab | U+0009 | Horizontal tab |
| Line feed | U+000A | Newline |
| Carriage return | U+000D | Carriage return |
| No-break space | U+00A0 | Non-breaking space |
| En space | U+2002 | En-width space |
| Em space | U+2003 | Em-width space |
| Ideographic space | U+3000 | Ideographic full-width space |

This list exemplifies common characters, not the entire Unicode `White_Space` set. Choose the character set based on the contract and processing libraries used.

The zero-width space U+200B is commonly used for text formatting and does not belong to the common Unicode `White_Space` definition. Do not default to treating it like a space; if the product must strip or reject this character, specify it clearly in rules and test separately.

### 6.3. Whitespace-Only Strings

A validator might check that string length is greater than 0, yet still accept three spaces because that string has three characters. If the requirement is "cannot be blank", define blank via explicit trim rules rather than merely checking `length > 0`.

Example:

~~~text
Input             Raw length    Length after trim
""                0             0
" "               1             0
"   "             3             0
"\t"              1             0
" Lan "           5             3
"Lan"             3             3
~~~

This table assumes trim recognizes spaces and tabs. If a library does not handle Unicode whitespace, results can differ. Therefore, specify the character set the validator must recognize.

### 6.4. Unicode Normalization Is Not Trimming

Two strings can look identical yet have different encodings. For example, an accented character can be represented as a precomposed character or a base character plus a combining mark. This is a Unicode normalization (NFC/NFD) concern, distinct from whitespace handling.

If the system compares names, identifiers, or search strings, clarify whether Unicode normalization is performed. Do not automatically treat every visually identical string as equal if the contract does not specify it.

## 7. Selecting Representative Data for Each Partition

After identifying partitions, pick representative data to test both business behavior and how data passes through the system.

### 7.1. Minimal Dataset

For an optional, nullable text field with a trim rule, an initial test set might include:

| ID | Payload | Objective |
|---|---|---|
| TC-FLD-001 | Omit field | Verify missing semantics |
| TC-FLD-002 | Value null | Verify nullable / clear |
| TC-FLD-003 | Empty string | Verify empty |
| TC-FLD-004 | Single space | Verify blank |
| TC-FLD-005 | Multiple spaces | Verify blank of different length |
| TC-FLD-006 | Tab | Verify control whitespace |
| TC-FLD-007 | NBSP | Verify Unicode whitespace |
| TC-FLD-008 | Leading/trailing whitespace around content | Verify trim |
| TC-FLD-009 | Internal whitespace between words | Verify content preservation |
| TC-FLD-010 | String `"null"` | Verify string is not confused with null |
| TC-FLD-011 | Number or boolean | Verify data type |

This set is not a mandatory checklist for every field. It can be trimmed down or expanded per contract. For example, a password field with an exact-preservation policy needs different tests than a trimmed display name field.

### 7.2. Choosing Representatives by Risk

Prioritize partitions capable of causing significant consequences:

- Missing may trigger wrong defaults or skip updates.
- Null may accidentally wipe data.
- Empty may bypass validators checking only field presence.
- Whitespace may bypass validators checking only length.
- Unicode whitespace may create visually duplicate data that differs on comparison.
- Wrong type may crash processing or bypass validation.
- The string `"null"` may be misconverted by integration layers.

If a field impacts permissions, identity, money, personal data, or search keys, consider deeper testing.

### 7.3. Distinguishing Representative Values and Boundary Checks

Equivalence partitioning selects one or a few representative values from each partition. Boundary value analysis checks points near limits, such as:

- Minimum string of one character with content.
- Maximum-length string.
- Whitespace-only string at maximum length.
- String with one valid character preceded by many spaces.
- Case where trimming drops length below the minimum limit.

For example, if `displayName` must be 1 to 50 characters after trimming, test length post-normalization, not only raw string length. Values of 0, 1, 50, and 51 characters post-normalization can form critical partitions or boundaries.

## 8. Designing Tests by Field Contract

Before writing test cases, create a rule table for each field or group of fields sharing semantics.

Illustrative contract example for a profile PATCH endpoint:

| Field | Can be omitted? | Nullable? | Blank allowed? | Normalization | Behavior when missing |
|---|---|---|---|---|---|
| displayName | Yes | No | No | Trim both ends | Keep unchanged |
| middleName | Yes | Yes | No | Trim both ends | Keep unchanged |
| marketingConsent | Yes | No | Not applicable | None | Keep unchanged |
| biography | Yes | Yes | Yes | Preserve exact | Keep unchanged |

Specific outcomes:

- displayName missing: do not update.
- displayName null: reject.
- displayName empty or whitespace-only: reject.
- displayName with content and leading/trailing spaces: trim then update.
- middleName missing: keep unchanged.
- middleName null: clear.
- middleName empty or whitespace-only: reject.
- marketingConsent missing: keep unchanged.
- marketingConsent null: reject.
- marketingConsent false: update to false, do not treat false as missing.
- biography null: clear.
- biography empty: store empty string if contract permits.
- biography whitespace: preserve exact whitespace if policy does not trim.

This table is a policy example. In a real product, each rule must trace to a requirement or business decision. Do not adopt illustrative tables as defaults for every API.

### 8.1. Decision Table for a PATCH Field

For the `middleName` field in the example:

| Property present in payload? | Value | Expected action |
|---|---|---|
| No | Not applicable | Keep unchanged |
| Yes | null | Clear |
| Yes | Empty string | Reject |
| Yes | Whitespace-only | Reject |
| Yes | Valid string | Update after trim |
| Yes | Wrong type | Reject |

A decision table prevents confusing "property absent" with "property present yet without content." Each column or row can translate into a test condition or test case.

### 8.2. Error Outcomes Must Be Specific

Do not merely write "validation failed." Expected results should specify per contract:

- Response code or error code.
- Field name flagged with error.
- Error category: required, null-not-allowed, blank-not-allowed, or invalid-type.
- Observable message if message content is part of requirements.
- Whether existing data remains unchanged.
- Whether an audit event or side effect is emitted.

Do not mandate a specific HTTP status or message if the contract has not defined one. While awaiting confirmation, mark the test case pending clarification for unclear attributes.

## 9. Hands-On Example: Updating a User Profile

Suppose the existing profile is:

~~~json
{
  "displayName": "Lan",
  "middleName": "Minh",
  "marketingConsent": true,
  "biography": "Likes reading books"
}
~~~

The PATCH API has the illustrative policy:

- Missing field: keep unchanged.
- displayName: non-nullable, non-blank; trim leading/trailing whitespace.
- middleName: nullable; null clears; empty strings and whitespace-only rejected.
- marketingConsent: boolean only; false is a valid value.
- biography: nullable; null clears; empty strings allowed; whitespace preserved.

### 9.1. Representative Test Cases

| Test case ID | Payload | Expected result |
|---|---|---|
| TC-PROF-001 | Empty object | Profile unchanged. |
| TC-PROF-002 | middleName = null | middleName cleared; other fields unchanged. |
| TC-PROF-003 | middleName = empty string | Rejected; profile unchanged. |
| TC-PROF-004 | middleName = three spaces | Rejected after blank check; profile unchanged. |
| TC-PROF-005 | middleName = " An " | middleName updated to "An". |
| TC-PROF-006 | displayName = " Lan " | displayName updated to "Lan". |
| TC-PROF-007 | displayName = null | Rejected because displayName is non-nullable. |
| TC-PROF-008 | displayName = three spaces | Rejected because empty after trim. |
| TC-PROF-009 | marketingConsent = false | Updated to false; false not treated as missing. |
| TC-PROF-010 | marketingConsent = null | Rejected because field is non-nullable. |
| TC-PROF-011 | biography = empty string | Empty string stored per illustrative policy. |
| TC-PROF-012 | biography = null | Clear biography. |

### 9.2. What to Observe

Each test case should inspect multiple layers when in scope:

1. **Request:** does the actual sent payload preserve the distinction between missing, null, and empty?
2. **Response:** does the API return codes and body matching the contract?
3. **Persisted state:** is stored data matching the expected result?
4. **Read-back:** does querying the resource again return the right value?
5. **Side effects:** are unintended events emitted, audit logs written, or other fields updated?

For instance, TC-PROF-001 does not merely check that the API returns success. It must verify `middleName` remains "Minh", `marketingConsent` remains true, and other fields are not wiped because a serializer emitted default values.

### 9.3. Distinguishing False, Zero, and Empty

A common bug is using generic truthy/falsy checks across all data types. This can cause:

- `false` to be treated as omitted.
- `0` to be treated as having no value.
- Empty strings to be treated as null.
- Empty arrays or empty objects to be mishandled.

Check property presence and data type separately. For `marketingConsent`, `false` is a valid business value; for quantity, `0` may be valid or invalid depending on rules, yet must not be treated as missing simply because its value is 0.

## 10. Testing Whitespace and Normalization Across Field Types

Trimming should not be applied to every field. Rules must match the meaning of the data.

| Field type | Potentially appropriate handling | Risks to test |
|---|---|---|
| Display name | Trim both ends; may preserve internal spaces | Whitespace-only strings, Unicode, length after trim |
| Email | May trim outer whitespace per policy; normalize casing per defined rule | Do not alter local-part outside policy |
| Password | Usually must be preserved verbatim per auth contract | Trimming can alter user-entered password |
| OTP code | Clarify whether copy-pasted whitespace is accepted | Dropping leading zeros, Unicode chars, length |
| Product code | May strip outer whitespace or normalize per code convention | Case sensitivity, hyphens, internal spaces |
| Address | May trim and normalize whitespace per policy | Do not strip meaningful components or punctuation |
| Free-form text | Usually preserves user-entered content | Losing newlines or formatting |
| Phone number | Has rules normalizing spaces, plus signs, and separators | Altering country codes or leading zeros |

Treatments in the table are common design choices only. Actual product requirements determine expected behavior. In particular, never trim passwords or digitally signed content if the contract requires preserving exact bytes or characters.

### 10.1. Testing Leading and Trailing Whitespace

Example data:

| Input | Expectation if trimming both ends |
|---|---|
| `"Lan"` | `"Lan"` |
| `" Lan"` | `"Lan"` |
| `"Lan "` | `"Lan"` |
| `"  Lan  "` | `"Lan"` |
| `"Nguyen Van"` | `"Nguyen Van"` |
| `"Nguyen  Van"` | Keep double space or collapse to one per policy |

### 10.2. Testing Unicode Whitespace

Include representative tests for characters supported by the contract, such as NBSP or EM SPACE. Test across positions:

- Containing only whitespace characters.
- Leading and trailing whitespace around content.
- Whitespace inside content.
- Mixing ASCII spaces with Unicode whitespace.

Results can vary between validators, runtimes, and databases. Test at actual processing boundaries rather than assuming every library trims identically.

### 10.3. Control Characters and Invisible Characters

Tab, CR, and LF may be considered whitespace; certain invisible formatting characters do not belong to the same set. Determine whether newlines are permitted in the field. For names, identifiers, or single-line fields, control characters may need rejection.

Do not rely on a single "blank string" test to conclude all invisible characters are handled. Pick representative values from the specific character set and policy.

## 11. Organizing Test Cases by Equivalence Partitioning

A good test case table clearly shows which partition is being tested and why.

### 11.1. Partitioning Table for an Optional Nullable Field

| Partition | Data | Objective | Illustrative result |
|---|---|---|---|
| E1 | Missing | Verify no update | Keep unchanged |
| E2 | Null | Verify clear request | Clear value |
| E3 | Empty | Verify empty string | Reject |
| E4 | Whitespace | Verify blank | Reject |
| E5 | Unicode whitespace | Verify trim set | Reject if in blank set |
| E6 | Valid string | Verify update | Trim and save |
| E7 | Wrong type | Verify data type | Reject |
| E8 | Literal `"null"` | Verify text string | Process as string per content rules |

### 11.2. Avoiding Unnecessary Test Case Duplication

If multiple fields share the exact same contract, a parameterized or data-driven test suite can be reused. However, confirm they genuinely share the same:

- Data type.
- Nullable and blank rules.
- Behavior when missing.
- Normalization.
- Storage outcome.
- Side effects.

Do not merge fields with different semantics merely because both are string types. A password field and a displayName field may share the same data type yet have completely different whitespace rules.

### 11.3. Testing Multiple Fields in the Same Payload

When multiple fields are sent together, test interactions:

- One valid field and one invalid field: is the entire request atomically rejected?
- Does a null field clear data before another field fails validation?
- Is a missing field accidentally reset to default when updating another field?
- Does JSON property order alter outcomes?
- Is an un-updatable field silently ignored?

If the contract requires atomic updates, a failing request must leave no partial updates. If the system processes fields independently, expected results must reflect that rule.

## 12. Testing Across Multiple Layers

A test suite checking only an isolated validator can miss data conversion bugs. Choose layers matching the risk.

### 12.1. Unit Tests for Validators

Test validation or normalization functions against data partitions:

- How is missing represented in code?
- Is null recognized separately?
- Are empty and blank properly rejected?
- Does trim use the right whitespace set?
- Are wrong types caught before business logic?

Unit tests are fast and well suited for pure rules. However, they do not prove actual payloads survive parsers and serializers with semantics intact.

### 12.2. API Integration Tests

Send real payloads through endpoints to verify:

- Does the parser distinguish missing properties from null?
- Does middleware or schema validation alter values?
- Are error codes and responses accurate?
- Is persisted data accurate?
- Does PATCH preserve omitted fields?

This layer is critical for catching bugs between JSON parser, DTO, mapper, service, and persistence.

### 12.3. UI End-to-End Tests

Test user actions:

- Clear an input field and save.
- Leave an optional field untouched.
- Check false or uncheck a checkbox.
- Paste a string with leading/trailing spaces.
- Enter a whitespace-only string.
- Inspect the outgoing request and the value after reload.

The UI might convert blank fields to empty strings or omit the property. Verify against the exact contract agreed upon between UI and API.

### 12.4. Persistence and Read-Back Checks

Cross-check data after writes:

- Is NULL turned into an empty string?
- Is an empty string converted by the database or ORM into NULL?
- Are default values erroneously applied on updates?
- Are missing fields reset?
- Does read-back return the right type and value?

If direct database access is unavailable in the test environment, use read APIs or authorized observability tools to verify persisted state.

## 13. Designing Expected Results and Error Messages

Expected results must precisely describe each attribute, not just state "success" or "fail."

A test case can specify:

| Component | What to verify |
|---|---|
| Acceptance / rejection | Whether request is accepted or rejected |
| Error identity | Error code or error type per contract |
| Field path | Field causing the error |
| Normalized value | Post-normalization value if accepted |
| Persisted value | Stored value |
| Read-back value | Value returned on subsequent read |
| Side effects | Events, audit logs, or related updates |
| Existing state | Whether old data is preserved or altered |

Example:

~~~text
Test case ID: TC-PROF-004
Objective: Reject whitespace-only middleName.

Preconditions:
- Existing profile has middleName = "Minh".

Input:
- PATCH with middleName = three spaces.

Expected result:
- Request is rejected under blank-not-allowed rule.
- Error references the middleName field.
- Current middleName value remains "Minh".
- No partial update or profile-changed event is emitted.
~~~

Specific error codes and structures must come from the API contract. If error messages are allowed to vary by locale, verify stable error codes alongside display content under separate criteria.

## 14. Risks and Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Merging missing, null, and empty into one partition | Misses distinction between keep, clear, and empty value | Define semantics per operation |
| Checking only string length greater than 0 | Whitespace-only strings still get accepted | Check blank using defined whitespace set |
| Trimming all fields | Alters passwords, codes, or user content | Define normalization per field type |
| Treating string `"null"` as null | Loses text data or misinterprets payload | Check type and value separately |
| Treating false or 0 as missing | Cannot update valid false or zero values | Check property presence, do not rely on truthiness |
| Not testing Unicode whitespace | Validator and runtime may behave inconsistently | Pick representative Unicode characters per policy |
| Checking only blank UI display | Unknown whether request sent missing or empty | Inspect payload and test API |
| Checking only the response | Misses mis-stored data or side effects | Check persistence, read-back, and side effects |
| Sharing one validator across all string fields | Applies wrong rules across passwords, names, codes, and free text | Define contract per field |
| Not testing multi-field updates | Partial updates violating contract may occur | Test atomicity and post-error state |
| Assuming databases handle empty strings identically | Discrepancies across environments or DBMSs | Verify actual DB and ORM characteristics |

## 15. Practical Workflow

Apply the following sequence to each input field:

1. **Identify operation:** create, partial update, full replacement, or delete.
2. **Identify data type:** string, number, boolean, array, object, or specialized type.
3. **Read contract:** required, optional, nullable, blank allowed, and default values.
4. **Clarify missing semantics:** reject, keep unchanged, use default, or ignore.
5. **Clarify null semantics:** invalid, clear value, or store null.
6. **Clarify empty and blank:** accept, reject, or normalize.
7. **Determine whitespace set:** ASCII, control whitespace, and Unicode per requirement.
8. **Determine normalization:** trim, collapse, preserve, or other rules.
9. **Divide equivalence partitions:** list valid, invalid, and special partitions.
10. **Select representatives:** include typical values and risky boundaries.
11. **Write expected results:** specify response, state, persisted value, and side effects.
12. **Select test layers:** unit, API integration, UI end-to-end, or persistence.
13. **Attach traceability:** link to requirements, field rules, and test case IDs.
14. **Review interactions:** test multi-field payloads and mid-update failure cases.

## 16. Field Specification and Test Case Templates

### 16.1. Field Rule Template

| Field | Operation | Required | Nullable | Blank policy | Normalization | Missing behavior |
|---|---|---|---|---|---|---|
| fieldName | Create / PATCH / PUT | Yes / No | Yes / No | Reject / Allow / Convert | Trim / Preserve / Other | Reject / Default / Keep / Clear |

Add requirement source, contract version, confirmer, and risks if rules change.

### 16.2. Equivalence Partitioning Template

| Class ID | Partition | Test data | Validity | Expected behavior | Requirement |
|---|---|---|---|---|---|
| EQ-01 | Missing | Property absent | Per contract | Per operation semantics | REQ-FIELD-01 |
| EQ-02 | Null | null | Per nullable | Reject / clear / store null | REQ-FIELD-01 |
| EQ-03 | Empty | Length-0 string | Per blank policy | Accept / reject | REQ-FIELD-02 |
| EQ-04 | Whitespace | Space, tab, or Unicode | Per blank policy | Normalize / reject / preserve | REQ-FIELD-02 |
| EQ-05 | Valid | String with content | Valid | Update per contract | REQ-FIELD-03 |
| EQ-06 | Wrong type | Number / boolean / array | Invalid | Data type error | API-SCHEMA-01 |

### 16.3. Test Case Template

| Field | Content |
|---|---|
| Test case ID | TC-FIELD-001 |
| Title | Reject required field when missing |
| Requirement ID | REQ-FIELD-01 |
| Preconditions | Resource and access permissions prepared |
| Operation | POST / PATCH / PUT |
| Test data | Payload lacking the property under test |
| Steps | Submit request per contract |
| Expected response | Specified response code and structure |
| Expected state | Data unchanged or receives default per contract |
| Oracle | Approved field rule and API contract |
| Evidence | Request, response, before/after state, and relevant logs |

## 17. Pre-Handoff Review Checklist

Before finalizing test design for fields that may be missing or empty, confirm:

- [ ] Missing, null, empty, whitespace-only, and valid string are distinguished.
- [ ] Required and optional are defined separately from nullable.
- [ ] Blank policy is defined for each field.
- [ ] Semantics are tested separately for create, PATCH, PUT, and delete when relevant.
- [ ] Whether missing means default, keep unchanged, reject, or ignore is clarified.
- [ ] Whether null means reject, clear, or store null is clarified.
- [ ] Empty strings and whitespace-only strings have clear expected results.
- [ ] Specific whitespace set and trim rules are selected.
- [ ] Unicode whitespace and control characters are considered when appropriate.
- [ ] Fields needing exact preservation are not trimmed or normalized.
- [ ] False, zero, and empty collection values are distinguished from missing.
- [ ] Actual payloads are verified through parser, validator, and serializer.
- [ ] Persisted state and read-back are checked if in scope.
- [ ] Side effects and atomicity are tested when requests contain multiple fields.
- [ ] Expected results are drawn from an authoritative oracle.
- [ ] Test cases have IDs and traceability links to source rules.

## Conclusion

Missing, null, empty strings, and whitespace-only strings are distinct input partitions. Their meaning depends on data type, specific field, and the operation being performed. Test design must clarify required, optional, nullable, blank, and normalization rules before selecting representative values.

When equivalence partitioning is grounded in actual behavior, test cases can uncover defects across validation, data conversion, partial updates, and persistence. Verifying end-to-end from payload to post-update state ensures the system preserves the exact distinction between "omitted", "cleared", "empty", and "has content."
