# Nested Data, Nesting Depth, and Maximum Payload Size

Many features accept structured payloads rather than a single scalar value. A request may contain nested objects, arrays of objects, child fields, or multi-level lists. When designing tests, testers must verify both content and data structure: whether the data has valid syntax, valid value domains, valid cross-field relationships, stays within depth limits, and does not exceed maximum size.

Nested data introduces different risks than flat data. One payload may be small in bytes yet deeply nested; another may be shallow yet contain thousands of elements or long strings. Therefore, at least three dimensions should be distinguished:

- **Nesting depth:** Number of levels of objects or arrays nested inside one another.
- **Structure and element count:** Number of objects, arrays, keys, items, or data nodes.
- **Payload size:** Volume of data measured in bytes or the specified unit.

This lesson explains how to analyze those data dimensions, design boundary test cases, test valid and invalid nested data, and trace results to requirements. The goal is to write test cases with concrete inputs, clear expectations, and risk-appropriate coverage.

## 1. Understanding Nested Data Structures

Nested data occurs when a value can itself contain another structure. In JSON, an object can hold child objects or arrays; each array element can in turn hold another object or array.

Example course enrollment payload:

~~~json
{
  "student": {
    "id": "STU-1042",
    "profile": {
      "name": "Nguyen An",
      "contacts": {
        "email": "an@example.test",
        "phone": "0900000000"
      }
    }
  },
  "course": {
    "code": "QA-101",
    "sessions": [
      {
        "date": "2026-12-15",
        "room": {
          "building": "A",
          "number": "204"
        }
      }
    ]
  }
}
~~~

This payload spans multiple layers: student info, profile, contacts, course, sessions, and room. Defects can arise when the parser stops reading deep structures, the validator skips a nested field, or business logic mishandles an element inside an array.

### 1.1. Common Structural Patterns

| Pattern | Example | Points to Verify |
|---|---|---|
| Object inside object | `student.profile.address` | Whether child fields have right types and are required |
| Object containing array | `course.sessions[]` | Element count, ordering, and content of each element |
| Array containing objects | `items[0].productId` | Whether every element conforms to schema |
| Nested arrays | `groups[].members[]` | Depth, group count, and member count |
| Mixed structures | `order.items[].options[]` | Relationships between parent and child levels |
| Nullable fields | `profile.middleName` | Distinguish null, missing, and empty values |

The structures to test must originate from the data contract or confirmed requirements. Do not assume every field is required, or that every array must contain at least one element.

### 1.2. Valid Syntax vs. Valid Structure

A payload can be syntactically valid JSON yet structurally or business-invalid.

Syntactically valid JSON example:

~~~json
{
  "student": {
    "id": 1042
  }
}
~~~

If the contract requires `student.id` to be a string, the payload above is schema-invalid even though the parser reads it cleanly.

Distinguish:

- **Syntax errors:** Misplaced brackets, commas, quotes, or invalid literal formats.
- **Structure / schema errors:** Missing required fields, wrong types, invalid nesting, or disallowed properties.
- **Domain errors:** Correctly typed values outside the allowed value range.
- **Business errors:** Syntactically and schema-valid data violating rules, such as a non-existent course code or ineligible student.

These error categories may be handled in different layers. Test cases must specify the target under test and the expected outcome per the API or UI contract.

## 2. Determining Data Depth

Nesting depth indicates how many levels a structure contains. However, different systems count depth using different conventions. Some count the root object as level 1; others treat the root as level 0. Therefore, requirements must define the counting convention before test design begins.

Example:

~~~json
{
  "a": {
    "b": {
      "c": "value"
    }
  }
}
~~~

If the root object is level 1, path `a` is level 2, `b` is level 3, and the value `c` sits at level 4 when counting the path including the root object. Another tool might count only child object transitions. When the limit is 4, this convention difference changes the outcome.

### 2.1. Defining the Depth Convention in Tests

Before generating data, document:

- What level the root object or array counts as.
- Whether each child object increments depth.
- Whether each array increments depth.
- Whether elements inside an array count as a separate level.
- Whether primitive values (strings, numbers, booleans, null) increment depth.
- Whether depth is measured along the deepest branch or by another rule.
- Whether the limit applies to the entire payload or per branch.

A common convention is: the root structure has depth 1; each nested child object or array adds 1; primitive values do not add depth. If a project uses a different convention, adjust test data construction and expectations accordingly.

### 2.2. Maximum Depth vs. Practical Depth

Suppose an API allows a maximum depth of 5 under the confirmed convention. Distinguish:

- Payload of depth 4: below limit.
- Payload of depth 5: at limit.
- Payload of depth 6: exceeds limit.

Testing only shallow payloads and extremely deep payloads can miss off-by-one bugs right at the boundary. Construct payloads with controlled depth and verify results.

| Test Case | Depth | Position Relative to Limit 5 | Expected Result |
|---|---:|---|---|
| TC-DEPTH-01 | 4 | Below limit | Accept if other conditions are valid |
| TC-DEPTH-02 | 5 | At limit | Accept |
| TC-DEPTH-03 | 6 | Exceeds limit | Reject with depth limit error |

The limit 5 is illustrative. In real projects, use the value confirmed from schema, configuration, or service contract.

### 2.3. Depth Is Not Element Count

A structure can be very deep while having only one field per level:

~~~json
{
  "node": {
    "node": {
      "node": {
        "value": "x"
      }
    }
  }
}
~~~

Another structure may be only two levels deep yet contain thousands of elements:

~~~json
{
  "items": [
    {"id": 1},
    {"id": 2},
    {"id": 3}
  ]
}
~~~

These two payloads test different limits. Do not infer depth from element count or vice versa. Design separate tests for each limit and add combined tests when interactions exist.

## 3. Determining Maximum Payload Size

Payload size is usually measured in bytes, yet it is essential to clarify at which layer and point in time it is measured. Size can differ among raw data, encoded data, compressed data, and decompressed data.

Limits may apply to:

- A single text field.
- A single element or child object.
- The entire request body.
- A single file attachment.
- Total size across all attachments.
- A queue message.
- Stored data after normalization or transformation.

### 3.1. Confirming Measurement Units

Do not confuse bytes, KB, KiB, MB, and MiB.

| Unit | Relationship |
|---|---:|
| 1 byte | 8 bits |
| 1 kB | 1,000 bytes |
| 1 KiB | 1,024 bytes |
| 1 MB | 1,000,000 bytes |
| 1 MiB | 1,048,576 bytes |

For example, a 1 MiB limit equals 1,048,576 bytes. If a requirement says "1 MB", clarify whether the system interprets it in decimal or binary units. Do not pick a unit arbitrarily when documentation is unclear.

### 3.2. Character Count vs. Byte Size

Character count does not equal byte count. An ASCII string typically uses one byte per character in UTF-8, whereas many accented Vietnamese characters or emojis require multiple bytes.

For instance, two strings with the exact same number of visible characters can have different UTF-8 byte sizes. Therefore:

- If a requirement limits text length by characters, test using the character counting rule.
- If a requirement limits payload size in bytes, measure bytes after encoding in the exact transmission format.
- If data is Base64-encoded, transmitted size will be larger than raw binary data.
- If data is compressed, clarify whether the limit applies before or after decompression.

Do not design byte-limit tests merely by counting characters in a text editor and assuming the payload hits the exact byte limit.

### 3.3. Payload Size Boundaries

Suppose an API accepts a request body up to 64 KiB, i.e., exactly 65,536 bytes inclusive. Cases to test:

| Test Case | Body Size | Expected Result |
|---|---:|---|
| TC-SIZE-01 | 65,535 bytes | Accept if content is valid |
| TC-SIZE-02 | 65,536 bytes | Accept |
| TC-SIZE-03 | 65,537 bytes | Reject for exceeding limit |

Construct payloads with exact byte sizes rather than estimating from character counts. In JSON, braces, commas, field names, quotes, whitespace, and escape characters all contribute to transmitted byte count.

### 3.4. At Which Layer Is Size Measured?

A request may traverse multiple components:

~~~text
Client
  |
  v
API Gateway / Reverse Proxy
  |
  v
HTTP Server / Parser
  |
  v
Schema Validation
  |
  v
Business Service
  |
  v
Database / Message Queue
~~~

Each layer can enforce its own limit. For example, the gateway limits body size to 64 KiB while the business service allows 128 KiB. Requests exceeding 64 KiB will be rejected before reaching the service. Test cases must state which limit they verify and observe the outcome at the corresponding layer.

Clarify:

- Does the limit include headers or only the body?
- Does it include multipart boundaries?
- Does it include metadata alongside binary data?
- Does it apply to decompressed data?
- Which component is responsible for returning the error?
- What error structure and status code are defined by the contract?

If the gateway rejects before the parser, do not expect an application-specific schema validation error message.

## 4. Partitioning by Depth and Size

Equivalence partitioning identifies groups of inputs expected to behave identically. For nested structures, create independent partitions for depth, size, and other structural limits.

### 4.1. Depth Partitions

Suppose maximum depth is 5:

| Partition ID | Depth Range | Category | Expected Behavior |
|---|---|---|---|
| EP-DEPTH-01 | From 1 to 5 | Valid | Can proceed to schema and business validation |
| EP-DEPTH-02 | Greater than 5 | Invalid | Reject for exceeding depth |

Add partitions for empty payloads or root-only structures if permitted or requiring special handling under the contract.

### 4.2. Size Partitions

Suppose maximum body size is 64 KiB:

| Partition ID | Size Range | Category | Expected Behavior |
|---|---|---|---|
| EP-SIZE-01 | From 0 to 65,536 bytes | Within limit | Proceed if content is valid |
| EP-SIZE-02 | Greater than 65,536 bytes | Exceeds limit | Reject per size rule |

If an empty body is business-invalid, it still falls within the size limit while being rejected for another reason. This illustrates why size checks and schema checks must be separated.

### 4.3. Element Count Partitions

A payload may cap array elements, such as at most 100 detail lines. Create separate partitions:

- Empty array.
- Single element.
- Element count within limits.
- Exact maximum element count.
- Exceeding limit.
- Duplicate elements if a uniqueness rule applies.

A shallow payload with thousands of elements can impose heavy processing load despite low depth. Test element count and total body size separately.

## 5. Designing Test Cases at Depth Boundaries

To test depth, build payloads with a known, verifiable structure rather than a single long JSON string or a flat payload with many sibling fields.

Assume the convention where the root object has depth 1, each nested child object or array increments depth by 1, primitives do not add depth, and the limit is 4.

### 5.1. Illustrative Data

Depth 3:

~~~json
{
  "a": {
    "b": {
      "value": "ok"
    }
  }
}
~~~

Depth 4:

~~~json
{
  "a": {
    "b": {
      "c": {
        "value": "ok"
      }
    }
  }
}
~~~

Depth 5:

~~~json
{
  "a": {
    "b": {
      "c": {
        "d": {
          "value": "too-deep"
        }
      }
    }
  }
}
~~~

Under the illustrative convention, the first payload is below the limit, the second is right at the limit, and the third exceeds the limit. In real tests, keep the same structure and vary only the number of levels to isolate the cause.

### 5.2. Depth Test Matrix

| Test Case | Actual Depth | Other Conditions | Expected Result |
|---|---:|---|---|
| TC-DEPTH-01 | 3 | Valid schema, small size | Accept |
| TC-DEPTH-02 | 4 | Valid schema, small size | Accept at boundary |
| TC-DEPTH-03 | 5 | Valid schema, small size | Reject for exceeding depth |
| TC-DEPTH-04 | 4 | One field has wrong type | Reject per schema |
| TC-DEPTH-05 | 5 | Payload also exceeds size limit | Verify limit applied per contract |

TC-DEPTH-05 triggers two errors simultaneously. Do not assume the system must report depth before size unless checking precedence is specified. If the goal is solely to verify the depth limit, keep payload size below the threshold.

### 5.3. Varying Depth Across Branches

A payload can contain multiple branches of different depths. Systems typically enforce the limit on the deepest branch, though exact rules must be verified.

Example:

~~~json
{
  "profile": {
    "name": "An"
  },
  "settings": {
    "notifications": {
      "email": {
        "enabled": true
      }
    }
  }
}
~~~

The `settings.notifications.email` branch is deeper than `profile.name`. Test cases should place the deepest branch right at the limit, then add one level to that branch alone to verify rejection. Keep other branches unchanged so results trace back to one cause.

## 6. Designing Test Cases at Size Boundaries

Construct payload size in bytes and measure using the exact encoding the system expects. For UTF-8 JSON, measure bytes after serializing the actual request body.

Cases to consider:

- Payload one byte below limit.
- Payload exactly at limit.
- Payload one byte above limit.
- Payload containing many multi-byte characters.
- Payload with varying whitespace or formatting if the parser preserves wire bytes.
- Payload size after Base64 encoding or compression.
- Payload growth caused by field names or metadata.
- Payload containing a large array of repeated elements.

### 6.1. Exact Size Test Case Example

**TC-SIZE-02 — Accept request body of exactly 64 KiB**

- **Related requirement:** Request body must not exceed 65,536 bytes, inclusive.
- **Preconditions:** API is running; payload follows a valid schema; no lower limit is configured in the test environment.
- **Data:** UTF-8 encoded JSON body measuring exactly 65,536 bytes.
- **Execution steps:** Send the request with the prepared body and record the exact byte count transmitted.
- **Expected result:** Request passes size validation; business outcome depends on valid content; not rejected for exceeding size limit.
- **Evidence:** Measured body size at client or proxy, API response, and corresponding processing logs.

A payload of valid size yet invalid schema may still be rejected. To isolate the size limit, ensure the content satisfies all other validation rules.

### 6.2. Unicode and Byte Size

Suppose a `description` field is part of a body bounded in bytes. Create two payloads with the same character count yet different Unicode composition, then measure actual UTF-8 bytes.

Tests must verify:

- The system counts bytes as specified.
- Multi-byte characters are not split mid-sequence.
- Oversized payloads are rejected safely.
- In-bounds data is stored and read back without loss or corruption.

If the requirement bounds character count, do not use byte measurements to draw conclusions. Test both rules separately.

## 7. Combining Depth, Size, and Element Count

A payload can hit multiple limits simultaneously. For example, a group import API defines:

- Maximum depth: 5.
- Maximum elements per array: 100.
- Maximum total body size: 64 KiB.
- Maximum `name` length: 80 characters.

A payload might satisfy the depth limit yet exceed the element count; or stay within element count yet exceed byte size due to long strings. Test each dimension individually first, then design risky combinations.

| Test Case | Depth | Max Elements | Body Size | Objective |
|---|---:|---:|---:|---|
| TC-MULTI-01 | 4 | 10 | Less than 64 KiB | Normal valid case |
| TC-MULTI-02 | 5 | 10 | Less than 64 KiB | Exact depth boundary |
| TC-MULTI-03 | 6 | 10 | Less than 64 KiB | Exceeds depth |
| TC-MULTI-04 | 4 | 100 | Less than 64 KiB | Exact element count boundary |
| TC-MULTI-05 | 4 | 101 | Less than 64 KiB | Exceeds element count |
| TC-MULTI-06 | 4 | 10 | 65,536 bytes | Exact size boundary |
| TC-MULTI-07 | 4 | 10 | 65,537 bytes | Exceeds size |

Numbers in the table are illustrative assumptions and must match project requirements. Each isolated test keeps other limits comfortably within valid range to isolate the root cause.

### 7.1. When Should Combinations Be Tested?

Test combinations when there is reason to suspect limits interact, such as:

- The parser handles deep payloads worse when payloads are also large.
- Large element counts increase total depth or node count.
- Many long fields push total body size over the limit even when each field is individually valid.
- Gateway and application service enforce different limits.
- Decompression dramatically expands payload size.
- Processing large payloads risks timeouts or memory exhaustion.

There is no need to test every combination of every value. Choose combinations based on architecture, data dependencies, defect history, and failure impact.

## 8. Testing Valid and Invalid Nested Data

Beyond depth and size, verify the structure of each level.

### 8.1. Required Fields at Child Levels

Suppose the schema requires each `sessions` element to have `date` and `room`:

~~~json
{
  "sessions": [
    {
      "date": "2026-12-15",
      "room": {
        "building": "A",
        "number": "204"
      }
    }
  ]
}
~~~

Cases may include:

- All required fields present.
- Missing `date`.
- Missing entire `room` object.
- `room` is `null`.
- `room` is a string instead of an object.
- `sessions` is an object instead of an array.
- One array element violates the schema while other elements are valid.

Clarify whether the system rejects the whole payload or accepts valid items partially. Do not assume partial processing unless explicitly permitted by the contract.

### 8.2. Extra and Unsupported Fields

When a payload includes a field absent from the schema, the system may:

- Reject the request.
- Ignore the extra field.
- Preserve the field as extension data.
- Forward the field to another component.

Test per contract. In particular, test extra fields at deep nesting levels, as a validator may enforce strict rules on the root object yet overlook nested sub-schemas.

### 8.3. Null, Missing, and Empty Arrays

These representations can carry distinct meanings:

~~~json
{
  "profile": {}
}
~~~

~~~json
{
  "profile": {
    "address": null
  }
}
~~~

~~~json
{
  "profile": {
    "address": ""
  }
}
~~~

~~~json
{
  "profile": {
    "addresses": []
  }
}
~~~

A missing field may mean not supplied; `null` may mean no value; an empty string is a text value; an empty array means a list with zero items. Test cases must verify the exact business and API interpretation.

## 9. Testing Recursive Structures and Circular References

Some data models allow recursive structures, where an object contains child objects of the same type. For example, a category can contain subcategories, or a comment can contain nested replies.

Example:

~~~json
{
  "id": "CAT-01",
  "children": [
    {
      "id": "CAT-02",
      "children": [
        {
          "id": "CAT-03",
          "children": []
        }
      ]
    }
  ]
}
~~~

For recursive structures, clarify maximum depth and stopping conditions. Without bounds, overly deep inputs can cause the parser or recursive logic to hang or exhaust resources.

Verify:

- Recursive structures within allowed depth.
- Structures deeper than the limit.
- Empty branches at valid positions.
- A single node having multiple child nodes.
- Invalid parent-child relationships or references to non-existent nodes.
- Cyclic structures when the data model supports ID-based references.

Plain JSON text does not support direct object cycles; however, applications can express relationships via IDs. If business rules require an acyclic tree, test inputs whose ID references form a cycle. If the model permits cyclic graphs, do not impose tree-only rules arbitrarily.

### 9.1. Category Tree Testing Example

Suppose categories allow at most 4 levels and each node may have multiple subcategories:

| Test Case | Structure | Expected Result |
|---|---|---|
| TC-TREE-01 | 3-level tree | Accept |
| TC-TREE-02 | 4-level tree | Accept at boundary |
| TC-TREE-03 | 5-level tree | Reject for exceeding depth |
| TC-TREE-04 | Leaf node with empty `children` | Accept if empty array is valid |
| TC-TREE-05 | Child references parent creating a cycle | Reject if rules require an acyclic tree |
| TC-TREE-06 | Node with multiple children within limits | Accept |

## 10. Expected Results When Data Exceeds Limits

When a payload exceeds depth, size, or element count limits, test cases must verify both response and data side effects.

Items to verify:

- Request is rejected at the layer responsible under the contract.
- Status code or error code matches the API specification.
- Error content indicates the appropriate limit type if required by contract.
- No partial business records are created unintentionally.
- State or resources remain unmodified if the request is rejected.
- Logs or correlation IDs enable traceability without exposing sensitive data.
- The system continues serving valid requests after rejecting an oversized payload.

Do not expect identical detailed error messages from every layer. The gateway may return a size error before JSON parsing; the parser may return a depth error before schema validation runs. Tests must know which component is under verification.

### 10.1. Full Rejection vs. Partial Processing

If a request contains an array of elements and one element exceeds a limit, the system must define a clear rule:

- Reject the entire request.
- Skip invalid elements.
- Return per-element results.
- Accept valid elements and record failed ones.

This is a business and API contract decision. Test cases must assert exact counts of created records, skipped items, and corresponding responses. Do not infer from one valid element that the entire request must be accepted.

## 11. Writing Reproducible Test Cases

A test case for nested data must specify the structure, counting convention, and size measurement method. Recommended fields:

| Component | Content |
|---|---|
| Test case ID | Unique identifier |
| Requirement ID | Source requirement or schema |
| Target property | Depth, size, element count, or structure |
| Measurement convention | How levels, bytes, items, or nodes are counted |
| Limit | Confirmed maximum or minimum value |
| Input data | Concrete payload or deterministic generator recipe |
| Initial state | Required baseline data and resources |
| Execution steps | Send request or submit data |
| Expected result | Accept/reject, error code, data state, and side effects |
| Evidence | Measured size, depth, response, records, and logs |
| Links | Related equivalence partition and boundary test case IDs |

### 11.1. Maximum Depth Test Case Example

**TC-DEPTH-02 — Accept payload at exact depth limit**

- **Related requirement:** API accepts nested structures up to depth 5.
- **Measurement convention:** Root object is level 1; each nested child object or array adds 1 level; primitive values do not add levels.
- **Preconditions:** API is operational; payload has valid structure and data types; body size is below limit.
- **Data:** Payload whose deepest branch is exactly 5 levels.
- **Execution steps:** Submit payload and query the processing result.
- **Expected result:** Payload passes depth validation; system proceeds to schema and business validation; if all other conditions pass, request succeeds.
- **Evidence:** Submitted payload, depth measurement result, API response, and stored or returned data.

### 11.2. Exceeding Maximum Size Test Case Example

**TC-SIZE-03 — Reject payload one byte over maximum size**

- **Related requirement:** Request body maximum is 65,536 bytes.
- **Measurement convention:** Actual body byte count after UTF-8 encoding, prior to transport compression if specified by contract.
- **Preconditions:** JSON content is valid; depth and element count are within limits.
- **Data:** Body measuring exactly 65,537 bytes.
- **Execution steps:** Send request and record response from the component responsible for size enforcement.
- **Expected result:** Request is rejected for exceeding size limit; no business records are created or resources altered; response conforms to contract.
- **Evidence:** Actual bytes transmitted, response, post-request data state, and correlated logs.

## 12. Workflow for Designing Nested Data Tests

Follow this workflow:

1. **Gather the data contract:** Read schemas, API specs, business rules, and authoritative limit configurations.
2. **Diagram or describe the structure:** Identify root object, branches, arrays, child fields, and recursive relationships.
3. **Confirm measurement rules:** Define depth, byte size, element count, and the data layer being measured.
4. **Identify limits:** Record maximums, boundary inclusivity, and responsible components.
5. **Partition data:** Create valid, out-of-bounds, and missing/malformed structure classes.
6. **Select boundary values:** Construct inputs just below, at, and just above each limit.
7. **Isolate each dimension:** Keep other limits comfortably valid when testing a specific limit.
8. **Design risk-based combinations:** Test deep-and-large payloads, high element counts, or post-transformation payloads where justified.
9. **Write test cases:** Record payload, measurement conventions, steps, expected results, and evidence.
10. **Trace and review:** Link tests to requirements, schemas, data partitions, and risks; update when limits change.

### 12.1. Pre-Execution Checklist

- Are the data structure and nested branches identified?
- Is the depth-counting convention unambiguous?
- Are depth, element count, and payload size distinguished?
- Are size units and measurement points confirmed?
- Are inputs prepared just below, right at, and just above every limit?
- Is the payload syntactically and schema-valid when testing a structural/size limit?
- Are other limits held within valid ranges to isolate the cause?
- Are null, missing, empty, and wrong-type cases tested at child levels?
- Is absence of partial data or side effects verified upon rejection?
- Does the test case capture measurement evidence and requirement links?

## 13. Assessing Coverage

Coverage for nested data should not be measured solely by the number of payloads sent. Explicitly track the dimensions covered:

- **Structural coverage:** Key object, array, and nested combinations are represented.
- **Depth coverage:** Levels below, at, and above the depth limit are tested.
- **Size coverage:** Small, near-limit, exact-limit, and over-limit payloads are tested.
- **Cardinality coverage:** Empty arrays, single items, maximum counts, and over-limit counts are tested.
- **Schema coverage:** Required fields, extra fields, null, missing, and wrong types at child levels are covered.
- **Combinatorial coverage:** Risky interactions among depth, size, and element counts are tested.
- **Outcome coverage:** Acceptance, rejection, and post-processing data effects are verified.

A single payload may cover multiple dimensions at once, yet the test's objective must be stated explicitly. Do not count a limit as covered merely because a payload happened to touch it; matching expectations and evidence are required.

## 14. Common Mistakes

**Equating depth with size:** A tiny payload can be deeply nested; a huge payload can be completely flat. Design independent tests for each limit.

**Failing to define depth counting:** Whether root is level 0 or level 1 shifts boundary tests by one. Document the convention in requirements and test cases.

**Counting characters instead of bytes:** Unicode and encoding make wire byte size differ from character count. Measure actual body bytes in the specified format and layer.

**Testing only the root object:** Nested child schemas may be bypassed. Verify required fields, wrong types, and extra properties in nested branches.

**Validating individual items while ignoring aggregate limits:** Each element may be valid while the entire array or request exceeds bounds. Test both local and aggregate limits.

**Using schema-invalid payloads to test size or depth limits:** When multiple errors exist simultaneously, you cannot tell which cause triggered rejection. Keep other rules valid when isolating a limit.

**Not checking persisted state after rejection:** A rejected request can still leave orphaned records or partial side effects. Verify post-processing state.

**Overlooking recursive structures:** A tree may grow deeper than anticipated or form cycles via ID references. Test according to the data model's rules.

**Failing to update tests when schemas change:** Adding a nesting level, raising item limits, or changing body limits invalidates old tests. Review partitions, data, and expected results.

## Conclusion

Test design for nested data must account for structure, depth, element counts, and payload size together. Testers must confirm counting conventions, measurement units, endpoint inclusivity, and enforcing components; construct inputs just below, at, and just above each boundary; and check schemas at child levels along with post-rejection side effects. With reproducible payloads, explicit measurement evidence, and links to source requirements, teams can achieve meaningful coverage and uncover limit-handling defects early.
