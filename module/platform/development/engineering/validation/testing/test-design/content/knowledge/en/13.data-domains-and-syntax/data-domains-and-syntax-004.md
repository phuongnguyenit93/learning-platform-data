# Testing JSON, XML, and Structured Files with Required and Optional Fields

Within **VALIDATION_TESTING_TEST_DESIGN**, exchanged data is frequently transmitted as JSON, XML, or another structured file format. A document can be syntactically valid yet still lack required fields, contain wrong data types, or violate business rules. Conversely, an optional field can be omitted validly, yet when provided it must still obey specified types, formats, and limits.

Test design for structured data must distinguish validation layers: syntax, structure/schema, field types and constraints, cross-field relationships, and finally business rules. For each field, the designer must establish whether it is required or optional, allowed to be absent or empty, whether it accepts null, and how the system handles unknown fields.

After this lesson, learners will be able to:

- Distinguish syntax errors, schema errors, data type errors, and business errors.
- Identify required, optional, repeating, and conditionally required fields.
- Distinguish missing fields, null, empty strings, whitespace, default values, and invalid values.
- Design tests for JSON, XML, and structured files based on a data contract.
- Test nested fields, arrays, XML attributes, namespaces, and element ordering when specified.
- Verify compatibility when extension fields or new schema versions are introduced.
- Record expected results and trace tests back to schemas, requirements, and business rules.

## 1. Validation Layers for a Structured File

A structured file passes through multiple verification layers. Successful parsing must not be treated as proof that data is valid.

| Validation Layer | Question | Example Failure |
|---|---|---|
| Syntax | Does the document follow format grammar? | JSON missing brace or unclosed XML tag |
| Structure / schema | Do fields, elements, attributes, and structure match the contract? | Missing required field or wrong element order per XSD |
| Type and field constraints | Do values match required type, format, domain, and limits? | Age is a string instead of an integer |
| Cross-field relationships | Are values consistent with one another? | End date is before start date |
| Business rules | Is the data valid in the business context? | Customer ID exists but is not permitted to order that item type |
| Integration and processing | Does the system store, transform, or reject the data properly? | Optional field dropped during forwarding or duplicate record created |

For example, the following JSON document is syntactically valid:

~~~json
{
  "orderId": "ORD-100",
  "quantity": "three"
}
~~~

However, if the contract requires `quantity` to be a positive integer, the document is invalid at the type or field-constraint layer. If `quantity` is a valid integer yet exceeds available inventory, the data may pass schema validation and still be rejected at the business layer.

### Why Separate the Layers?

Separating layers pinpoints the exact behavior under test:

- The parser must reject syntactically malformed documents.
- The validator must detect missing required fields or mismatched types.
- Business validators must evaluate relationships and policies.
- The processor must return errors, log, or persist data per contract.

If a test checks only for HTTP status 400, it may not prove the system rejected the input for the right reason or avoided partial writes. Expected results should specify the error layer and which side effects must or must not occur.

## 2. Required and Optional Fields

A required field is a field that must appear in the document under the contract. An optional field may be omitted while the document remains valid. Requiredness must be determined from the specific schema, version, and context.

Example order contract:

| Field | Required? | Type | Illustrative Rule |
|---|---|---|---|
| orderId | Yes | String | Non-empty, unique within request scope |
| customerId | Yes | String | Valid customer reference |
| quantity | Yes | Integer | Greater than 0 |
| note | No | String | If present, at most 500 characters |
| deliveryInstructions | No | String | If present, must satisfy content limits |
| requestedAt | Yes | Date-time string | Valid format and time zone per contract |
| giftWrap | No | Boolean | Default applies only if specified by contract |

Do not infer requiredness from field names, UI appearance, or sample payloads. A field present in every example is not necessarily required; a rarely seen field can still be required in a particular version or message type.

### Optional Does Not Mean Untested

For an optional field, test at least two branches:

1. Field absent: the system applies the default or ignores the field as defined by the contract.
2. Field present: the system validates type, format, limits, and semantics of the value.

For example, `note` may be omitted. If `note` is sent, it must be a string and not exceed 500 characters. Optional fields are not exempt from content validation.

### Conditionally Required Fields

Some fields are required only when another condition holds:

- `deliveryAddress` is required when delivery method is home delivery.
- `taxId` is required when customer type is business.
- `refundReason` is required when a refund request exceeds a threshold.
- `guardianId` is required when the registrant falls into an age group requiring a guardian.

These are conditionally required fields. Tests must cover both when the condition triggers and when it does not:

| Condition | Must Field Appear? | Expected |
|---|---|---|
| Home delivery | Yes | Reject if address is missing |
| Pickup at counter | No | Delivery address may be omitted |
| Business customer | Yes | Reject if `taxId` is missing |
| Individual customer | No | Corporate `taxId` is not required |

If a contract describes `required` only at schema level without expressing conditions, separate schemas per message type or an additional business validation step may be needed. Do not assume a schema automatically understands complex business conditions.

## 3. Distinguishing Missing, Null, Empty, and Default Values

These cases are frequently conflated during test design, yet they can carry distinct meanings.

### Missing Field

A missing (absent) field means the field name or element does not appear in the document.

~~~json
{
  "orderId": "ORD-100"
}
~~~

In this example, `note` is missing. If `note` is optional, the document may be valid. If `note` is required, the validator must reject it.

### Null Value

In JSON, `null` is a distinct value. It is not the same as omitting a field:

~~~json
{
  "orderId": "ORD-100",
  "note": null
}
~~~

A schema may allow `note` to appear with a `null` value, or it may permit only a string. Being optional does not automatically imply that a field accepts `null`.

### Empty String and Whitespace-Only String

~~~json
{
  "orderId": "ORD-100",
  "note": ""
}
~~~

~~~json
{
  "orderId": "ORD-100",
  "note": "   "
}
~~~

An empty string and a whitespace-only string are both string values, yet business rules may handle them differently. A notes field might permit an empty string, whereas an identifier or recipient name must contain meaningful characters.

### Default Values

A default value is applied when a field is omitted or when a defined condition occurs, per contract. For example, if `giftWrap` is omitted, the system defaults to `false`.

Do not treat `false`, `0`, or an empty string as a missing field. They are concrete values:

| Data | Meaning |
|---|---|
| Field omitted | No value sent |
| `null` | A `null` value sent |
| `""` | String of length 0 |
| `"   "` | String containing whitespace |
| `false` | Boolean false value |
| `0` | Numeric zero |
| `[]` | Empty array |
| `{}` | Empty object |

A system may define these cases as equivalent in certain contexts, but tests must follow the confirmed contract.

### Test Matrix for an Optional Field

Suppose `note` is optional, and if present must be a string up to 500 characters allowing empty strings:

| Test ID | `note` Data | Objective | Expected |
|---|---|---|---|
| TC-OPT-01 | Absent | Test missing optional field | Accept; apply default behavior per contract |
| TC-OPT-02 | `null` | Test null | Reject if schema allows string only |
| TC-OPT-03 | `""` | Test empty string | Accept per stated assumption |
| TC-OPT-04 | `"   "` | Test whitespace | Per confirmed trim or content rule |
| TC-OPT-05 | 500-char string | Test exact limit | Accept |
| TC-OPT-06 | 501-char string | Test exceeding limit | Reject |

This example shows how rules translate into tests; if policy forbids empty strings or trims automatically, adjust expected results to match the actual specification.

## 4. JSON: Syntax, Fields, and Structure

JSON represents data using objects, arrays, and `string`, `number`, `boolean`, and `null` values. JSON has no native date-time type; dates and times are typically transmitted as strings in a contract-defined format.

### JSON Syntax Errors

Syntax error example:

~~~json
{
  "orderId": "ORD-100",
  "quantity": 2,
}
~~~

A trailing comma after the final element is invalid in standard JSON. The parser must reject this document.

Syntax cases to check:

- Missing curly braces or square brackets.
- Missing colon between field name and value.
- Missing comma between field pairs or array elements.
- Using single quotes instead of double quotes around strings.
- Using non-JSON values such as `NaN` or `Infinity`.
- Strings with invalid escape sequences.
- Truncated documents.

Syntax tests should verify that the parser rejects the document and creates no partial business data.

### Checking Required Fields with JSON Schema

Simple schema example:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["orderId", "customerId", "quantity"],
  "properties": {
    "orderId": {
      "type": "string",
      "minLength": 1
    },
    "customerId": {
      "type": "string",
      "minLength": 1
    },
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    },
    "note": {
      "type": "string",
      "maxLength": 500
    },
    "giftWrap": {
      "type": "boolean"
    }
  },
  "additionalProperties": false
}
~~~

In this example:

- `required` specifies which field names must be present.
- `properties` describes field types and constraints.
- `note` and `giftWrap` are optional because they are absent from `required`.
- `additionalProperties: false` rejects undeclared fields.

Note: `required` checks only for presence of the field name. It does not ensure a non-empty string; `minLength` serves that purpose. An optional field can appear with an invalid value and must still be rejected.

### Testing Types and Limits

With `quantity` as an integer from 1 to 100, distinguish the following values:

| Value | Type or Position | Expected Under Example Schema |
|---|---|---|
| 1 | Integer, at lower boundary | Accept |
| 100 | Integer, at upper boundary | Accept |
| 0 | Integer below limit | Reject |
| 101 | Integer above limit | Reject |
| 2.5 | Non-integer number | Reject |
| `"2"` | String | Reject |
| `null` | Null | Reject |

Do not convert the string `"2"` into the number `2` unless the contract specifies coercion. Implicit coercion can hide sender bugs and cause inconsistent behavior across platforms.

### Nested Objects and Arrays

JSON can contain nested objects or arrays. Check required fields at the appropriate level:

~~~json
{
  "orderId": "ORD-100",
  "shipping": {
    "method": "HOME_DELIVERY",
    "address": {
      "city": "HCMC",
      "street": "Example Street"
    }
  },
  "items": [
    {
      "sku": "SKU-01",
      "quantity": 2
    }
  ]
}
~~~

Tests should verify:

- Whether `shipping` is present when the method requires home delivery.
- Whether `address` has both `city` and `street` per schema.
- Whether `items` is an array meeting the minimum element count.
- Whether every element in `items` has valid `sku` and `quantity`.
- Whether per-line `quantity` and total `quantity` obey their respective limits.

Do not merely check that the array exists. An array may be empty, contain an element of the wrong type, or contain structurally valid elements that fail business validation.

### Undeclared Fields

If the schema rejects additional fields, send a test with an unknown field to verify rejection. If the contract permits extensibility, verify that unknown fields are ignored, retained, or forwarded according to rules.

This is an important compatibility decision. Do not set `additionalProperties` to `false` or `true` out of habit; base it on the API's versioning and extensibility policy.

## 5. XML: Elements, Attributes, and Schema

XML represents data with elements, attributes, text content, and nesting. An XML contract may define element names, namespaces, ordering, occurrence counts, and data types.

Example:

~~~xml
<Order xmlns="urn:example:orders:v1">
  <OrderId>ORD-100</OrderId>
  <CustomerId>CUST-10</CustomerId>
  <Quantity>2</Quantity>
  <Note>Deliver during business hours</Note>
</Order>
~~~

### Required and Optional Elements

In XML Schema (XSD), `minOccurs` and `maxOccurs` determine how many times an element may appear:

- `minOccurs="1"` typically indicates the element must appear at least once.
- `minOccurs="0"` permits the element to be omitted.
- `maxOccurs="1"` limits occurrences to at most one.
- `maxOccurs="unbounded"` allows unlimited repetition per schema.

Example:

~~~xml
<xs:element name="OrderId" type="xs:string" minOccurs="1"/>
<xs:element name="Note" type="xs:string" minOccurs="0"/>
~~~

`OrderId` is required; `Note` may be absent. However, if `Note` appears, it must still conform to `xs:string` and any other declared constraints.

### Distinguishing Absent, Empty, and Nil Elements

These three cases are not identical:

~~~xml
<Order>
  <OrderId>ORD-100</OrderId>
</Order>
~~~

`Note` is absent.

~~~xml
<Order>
  <OrderId>ORD-100</OrderId>
  <Note/>
</Order>
~~~

`Note` is present with no text content; for string types, this is normally interpreted as an empty string.

~~~xml
<Order xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <OrderId>ORD-100</OrderId>
  <Note xsi:nil="true"/>
</Order>
~~~

`Note` is marked `nil`. This is valid only if the schema declares `nillable`. Do not treat an empty element as equivalent to `nil` or absent.

### Element Ordering

XML Schema can enforce element order using `xs:sequence`. If a schema uses `sequence`, changing element order can render the document invalid even when all elements are present.

~~~xml
<xs:sequence>
  <xs:element name="OrderId" type="xs:string"/>
  <xs:element name="CustomerId" type="xs:string"/>
  <xs:element name="Quantity" type="xs:positiveInteger"/>
</xs:sequence>
~~~

In this example, the order must be `OrderId`, `CustomerId`, `Quantity`. If the schema uses `xs:all` or another compositor, ordering rules differ. Tests must follow the actual XSD.

### Namespaces

Namespaces distinguish elements that share the same local name across different vocabularies. Tests must check:

- Correct namespace matching the contract version.
- Missing namespace.
- Wrong or unsupported namespace.
- Whether a different prefix bound to the same namespace URI is accepted.
- Whether child elements carry the correct namespace per schema.

Do not compare prefix strings alone. In XML, prefixes can change while the namespace URI preserves the exact meaning.

### XML Attributes

Attributes have their own rules, such as version identifiers or message types:

~~~xml
<Order version="1" source="web">
  <OrderId>ORD-100</OrderId>
</Order>
~~~

XSD can declare attributes as required or optional. Tests must check missing required attributes, invalid values, unknown attributes, and default values if specified by the schema.

## 6. Comparing Required and Optional Fields in JSON and XML

| Scenario | JSON | XML |
|---|---|---|
| Required field | Field name listed in schema `required` or contract | Element/attribute with minimum occurrence ≥ 1 or `use="required"` |
| Optional field | Not in `required`; still validated when present | `minOccurs="0"` or `use="optional"` |
| Missing field | Key/value pair absent | Element or attribute absent |
| Empty value | String `""` or empty object/array per type | Element present with empty content |
| Null | Value `null` if schema permits | `xsi:nil="true"` if declared `nillable` |
| Repetition | Array | Repeating element per `maxOccurs` |
| Ordering | Object property order is not significant in JSON | Can be significant per XSD structure, especially `xs:sequence` |
| Extension fields | `additionalProperties` and schema rules | Additional element/attribute rules, wildcards, and namespaces |

Do not map concepts mechanically between the two formats. For instance, a JSON array often maps to repeating XML elements, yet empty elements, null, and ordering behave differently. If a system converts JSON to XML or vice versa, test the mapping rules explicitly.

## 7. Testing Cross-Field Relationships

Schemas usually validate types and local constraints. Some rules span multiple fields or depend on external data and must be verified at the business layer.

Examples:

- `endDate` must be greater than or equal to `startDate`.
- `discountAmount` must not exceed `subtotal`.
- `quantity` times `unitPrice` must match `lineTotal` under rounding rules.
- `shippingAddress` is required when `deliveryMethod` is `HOME_DELIVERY`.
- `taxId` is required when `customerType` is `BUSINESS`.
- `currency` must match the account type or market.

### Test Matrix for Conditionally Required Fields

Suppose `deliveryAddress` is required only when `deliveryMethod` is `HOME_DELIVERY`:

| Test ID | `deliveryMethod` | `deliveryAddress` | Expected |
|---|---|---|---|
| TC-COND-01 | `HOME_DELIVERY` | Valid address present | Accept |
| TC-COND-02 | `HOME_DELIVERY` | Missing | Reject due to missing address |
| TC-COND-03 | `HOME_DELIVERY` | Empty string | Reject if address must be non-empty |
| TC-COND-04 | `PICKUP` | Missing | Accept if delivery address does not apply |
| TC-COND-05 | Unsupported method value | Address present | Reject invalid delivery method |

TC-COND-04 verifies the conditionally optional case. TC-COND-02 and TC-COND-03 distinguish missing from present-but-empty.

### Testing Date Relationships

For `startDate` and `endDate`:

- Both valid and `endDate` after `startDate`: accept.
- `endDate` equal to `startDate`: per policy on whether zero-day intervals are allowed.
- `endDate` before `startDate`: reject.
- Missing `startDate`: reject if required.
- Missing `endDate`: handle per policy if optional.

Do not assume an optional date defaults to today's date. Default values must come from the contract.

## 8. Verification Matrix for Required and Optional Fields

For each field, create a minimum matrix so critical distinctions are not missed:

| Field State | Question to Verify |
|---|---|
| Valid value present | Does the system accept and use the value properly? |
| Missing | Is the field required in this context? |
| Null or nil | Does the contract allow null values? |
| Empty | Is an empty string or empty element allowed? |
| Whitespace-only | Does it trim or reject per rules? |
| Wrong type | Does the validator reject instead of coercing outside contract? |
| Wrong format | Are date, code, email, or enum formats checked? |
| Below limit | Does it respect the minimum valid domain? |
| At limit | Are boundary values handled properly? |
| Above limit | Are out-of-range values rejected? |
| Unknown field | Rejected, ignored, or forwarded per contract? |

Not every row applies to every type. For example, `null` is invalid for a JSON Schema field allowing only `integer`; `xsi:nil` applies only to XML elements declared `nillable`. Choose meaningful cases per contract.

### Example Matrix for an Order Object

Suppose the contract specifies:

- `orderId`: required, non-empty string.
- `quantity`: required, integer from 1 to 100.
- `note`: optional, string up to 500 characters; `null` not allowed.
- `giftWrap`: optional, Boolean; defaults to `false` if omitted.

| Test ID | `orderId` | `quantity` | `note` | `giftWrap` | Expected |
|---|---|---:|---|---|---|
| TC-OBJ-01 | Valid | 2 | Absent | Absent | Accept; `giftWrap` defaults to `false` |
| TC-OBJ-02 | Missing | 2 | Absent | `false` | Reject missing `orderId` |
| TC-OBJ-03 | Empty | 2 | Absent | `false` | Reject empty `orderId` |
| TC-OBJ-04 | Valid | 0 | Absent | `false` | Reject `quantity` below 1 |
| TC-OBJ-05 | Valid | 100 | `""` | `true` | Accept per rule allowing empty `note` |
| TC-OBJ-06 | Valid | 101 | Absent | `false` | Reject `quantity` above 100 |
| TC-OBJ-07 | Valid | 2 | `null` | `false` | Reject `null` `note` |
| TC-OBJ-08 | Valid | `"2"` | Absent | `false` | Reject wrong type for `quantity` |
| TC-OBJ-09 | Valid | 2 | 501-char string | `false` | Reject `note` exceeding limit |

Rows in the table vary multiple fields solely to illustrate isolated errors. In actual test cases, keep other fields valid to isolate a single cause; combine multiple errors only when testing multi-error reporting behavior.

## 9. Repeating Fields, Arrays, and Nested Elements

A field may repeat or contain a list of elements. Tests must verify both element counts and each individual element.

### Element Counts

If an array requires 1 to 10 items, test:

- Array or field missing.
- Empty array.
- One item.
- Exact 10 items.
- 11 items.

In JSON Schema, `minItems` and `maxItems` express element counts. In XML, `minOccurs` and `maxOccurs` typically govern element occurrences.

### Element Contents

Even when element count is valid, individual elements can be invalid:

- Element has wrong type.
- Missing required field inside an item object.
- Value outside domain.
- Duplicate elements when the contract requires uniqueness.
- Invalid relationship across elements.

For example, `items` may contain 3 lines where one line has `quantity = 0`. Schema validation must check each item; business logic checks SKU existence, sellable status, and total quantity.

### Empty Array vs. Missing Field

An empty array `[]` differs from omitting the `items` field. If `items` is required and needs at least one line, both cases may be rejected for different reasons:

- Missing `items`: missing required field error.
- `items = []`: field is present yet fails `minItems`.

If `items` is optional, omitting the field may be valid while an empty array may be accepted or rejected under separate rules.

## 10. Extension Fields and Version Compatibility

Structured files evolve over time. A new version may add fields, rename fields, or change requiredness rules. Tests must establish how old and new versions interact.

### Unknown Fields

When receiving a field absent from the schema:

- The system rejects it if the contract is closed.
- The system ignores it if the contract allows extensibility and the field is non-impacting.
- The system retains or forwards it if the contract requires preserving extension fields.

Do not pick a universal default behavior. The decision must be documented in the contract.

### Schema Versions

Tests should cover:

- Document matching the current version.
- Document using an older still-supported version.
- Document using a newer unsupported version.
- Missing version metadata if that field is required.
- New fields permitted only in the new version.
- Deprecated fields removed or kept compatible per policy.

### Changes in Requiredness

If a field optional in version 1 becomes required in version 2, tests must verify:

- v1 documents continue to be processed per compatibility policy.
- v2 documents missing the new field are rejected.
- v2 documents providing the new valid field are accepted.
- Adapters or migrations handle legacy data properly.

### New Enum Values

If a field has a closed value set, a new value can cause older consumers to reject it. If the contract permits extensible values, consumers may need to handle unknown values safely. Compatibility tests must verify the agreed behavior rather than assuming every consumer accepts new enum values.

## 11. Safe File and Parser Testing

For uploaded or externally received files, test size, encoding, and abnormal structures in addition to syntax and schema.

Cases to consider based on contract and risk:

- Empty or truncated files.
- Unsupported encoding or declared encoding mismatching actual bytes.
- Files larger than allowed limits.
- Excessively deep nesting or excessive element counts.
- Content containing control characters or invalid characters.
- File extension mismatching actual content.
- XML containing DTDs or external entity references.
- JSON containing duplicate keys.

For XML, configure parsers according to the system's security policy. Do not allow unrestricted loading of external entities or resources; test that malicious documents cannot cause the parser to read local files or access network resources. Disabling DTDs or external entities is a common configuration choice when the application does not need them, subject to system compatibility requirements.

JSON syntax permits duplicate object member names, yet duplicate-key handling varies across parsers. A system may keep the first value, keep the last value, or reject. If input data could contain duplicate keys, the contract and tests must specify the behavior to avoid inconsistent interpretation.

## 12. From Data Contract to Test Cases

A practical workflow:

1. Identify format, version, and source schema.
2. List fields, types, requiredness, occurrence counts, and limits.
3. Identify conditional fields and cross-field relationships.
4. Distinguish absent, null, empty, default, and unknown.
5. Partition valid and invalid classes for each field.
6. Choose representative and boundary values.
7. Create targeted syntax, schema, business, and integration tests.
8. Verify both responses and data side effects.
9. Link tests to fields, rules, schemas, and versions.
10. Review when the contract changes.

### What Should a Test Case Record?

| Field | Content |
|---|---|
| Test ID / Name | Data behavior under test |
| Objective | Syntax, schema, type, relationship, or business rule |
| Schema / Version | Contract identifier and version |
| Target Field | JSON path or XML element path |
| Field State | Populated, missing, null, empty, or repeating |
| Input | Concrete file or payload |
| Preconditions | State, account, configuration, or reference data |
| Action | Upload, parse, validate, import, or send API request |
| Expected | Accept/reject, specific error, stored data, and side effects |
| Source | Requirement ID, Schema ID, Rule ID, and Risk ID |

### Example Test Case for a Required Field

~~~text
Test ID: TC-JSON-REQ-01
Name: Order - Reject JSON when customerId is missing

Objective:
Verify required customerId field is validated before creating an order.

Schema:
OrderRequest v1

Input:
{
  "orderId": "ORD-100",
  "quantity": 2
}

Action:
Send payload to the order creation API.

Expected:
- Request is rejected due to missing customerId.
- Response specifies the field path or error code per contract.
- No order or partial business record is created.
~~~

### Example Test Case for an Optional Field

~~~text
Test ID: TC-JSON-OPT-01
Name: Order - Accept payload when optional note is omitted

Objective:
Verify note can be absent without causing a valid request to be rejected.

Input:
{
  "orderId": "ORD-101",
  "customerId": "CUST-10",
  "quantity": 2
}

Expected:
- Payload passes schema validation.
- Order is created per remaining business rules.
- note is handled per published default; no content is fabricated.
~~~

## 13. Distinguishing Fail-First vs. Multi-Error Reporting

A validator may stop at the first error or return a list of multiple errors. This is contract behavior that must be clarified.

If stopping at the first error:

- Tests should isolate one error to verify error code and path.
- When multiple errors exist, expected results must state which error takes precedence if ordering is part of the contract.

If reporting multiple errors:

- Tests can submit multiple invalid fields together.
- Expected results verify the error set, field paths, and corresponding rules.
- Do not depend on the order of the error list if the contract does not specify ordering.

Do not merge error-isolation tests with multi-error tests when their objectives differ. Isolated tests verify the validator detects each rule individually; multi-error tests verify error aggregation.

## 14. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Treating optional fields as needing no tests | Misses type and limit checks when field is present | Test both absent and populated branches |
| Treating missing, null, and empty as identical | Expected results mismatch contract | Create separate cases for each state |
| Testing parser success only | Misses schema and business checks | Separate verification layers |
| Implicitly coercing data types | Hides sender bugs and creates cross-system differences | Validate exact types per contract |
| Testing only the top-level object | Misses errors in arrays and nested elements | Test recursively across every level |
| Skipping conditionally required fields | Misses branches by transaction type or role | Use decision tables for trigger conditions |
| Assuming JSON property order matters | Fragile tests tied to serialization | Do not assert object key ordering |
| Ignoring XML ordering when schema requires it | Accepts invalidly structured documents | Verify `xs:sequence` and XSD rules |
| Comparing XML prefixes instead of namespace URIs | False failures when prefix changes without changing namespace | Verify namespaces by URI |
| Skipping schema versions | Consumers may misprocess old/new documents | Cover supported and unsupported versions |
| Checking error response only | Partial data may still be written | Verify no unintended persistence side effects |
| Leaving extension field policy undefined | New and old consumers become incompatible | Specify reject, ignore, or forward clearly |

## 15. Checklist Before Approving a Structured Data Test Suite

- [ ] Schema format and version are identified.
- [ ] Required, optional, and conditionally required fields are listed.
- [ ] Data types, value domains, formats, and limits are documented.
- [ ] Missing, null, empty, and whitespace-only states are distinguished.
- [ ] Default values trace back to the contract.
- [ ] Arrays and nested elements are tested for both count and content.
- [ ] Cross-field relationships are tested at the appropriate layer.
- [ ] JSON is tested for syntax, `required`, types, limits, and extension fields.
- [ ] XML is tested for elements, attributes, namespaces, ordering, and XSD min/max occurrences.
- [ ] Unknown fields have defined behavior.
- [ ] Old, new, and unsupported versions are considered.
- [ ] Empty, truncated, wrong-encoding, and oversized files are considered when relevant.
- [ ] Parsers process untrusted XML under secure configuration.
- [ ] Expected results specify errors, paths, and data side effects.
- [ ] Every test links to schema, requirement, rule, and risk.

## Conclusion

Testing JSON, XML, and structured files must cover syntax, schema, data types, cross-field relationships, and business rules. Required fields must appear; optional fields may be absent yet must still be valid when sent. Distinguishing absent, null, empty, and default prevents false conclusions. By combining field matrices, boundary values, nested-structure checks, version compatibility, and traceability, teams can design clear and reliable data tests.
