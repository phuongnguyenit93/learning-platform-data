# Distinguishing Missing Fields, Null Values, and Empty Values

In contract testing, the following three JSON responses **do not have the same meaning**:

```json
{}
```

```json
{"deliveryNote": null}
```

```json
{"deliveryNote": ""}
```

In the first response, the `deliveryNote` property **does not exist**. In the second response, the property **exists with JSON value `null`**. In the third response, the property exists with a **zero-length string**. The consumer may handle these three cases along three different branches; if the contract lumps them together, a provider change can break integration while tests stay green.

Within the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module, this lesson belongs to the **Contract Design** chapter and focuses on identifying, expressing, and testing the difference between **missing**, **null**, and **empty** when automating contract testing in Java/Spring. Examples use Jackson, Pact, Pact Broker, and Spring Cloud Contract; they connect directly to interaction design, verification data isolation, and catching breaking changes through CI/CD.

## 1. Three Non-Interchangeable States

Consider a JSON object describing a customer's delivery note:

| JSON | Property present? | JSON value/type | Proper interpretation |
|---|---|---|---|
| `{}` | No | No value | **Missing**: key not found |
| `{"deliveryNote": null}` | Yes | `null` | **Explicit null**: key sent, value is null |
| `{"deliveryNote": ""}` | Yes | Empty string | **Empty string**: value is string, length 0 |
| `{"deliveryNote": []}` | Yes | Empty array | **Empty array**: zero elements |
| `{"deliveryNote": {}}` | Yes | Empty object | **Empty object**: no child properties |
| `{"deliveryNote": " "}` | Yes | String with space | **Blank string**, not an empty string |
| `{"deliveryNote": 0}` | Yes | Number 0 | Numeric value present, not missing/null/empty |
| `{"deliveryNote": false}` | Yes | Boolean false | Boolean value present, not missing/null/empty |

Domain-wise, `deliveryNote` is typically a string, so `[]` and `{}` in the table only illustrate different empty-value forms; they may constitute **type errors** in that API's contract.

Three axes to distinguish when designing a contract:

- **Presence:** does the key appear in the object?
- **Nullability:** if the key appears, is the value allowed to be JSON `null`?
- **Emptiness:** if the value belongs to a specific type, are `""`, `[]`, or `{}` valid?

A field can be *optional* (allowed to be missing) yet not *nullable* (if sent, must not be null). Conversely, a field can be *required* (must appear) yet *nullable* (allowed to send null). "Required" and "non-null" are two separate requirements.

### Business Meaning Must Be Agreed Upon

There is no universal rule that every API interprets missing as "unchanged", null as "delete", and empty as "clear content". For example, with `GET /customers/{id}/preferences`, one team may agree:

- **Missing:** the property is not yet provided by this API version.
- **Null:** the customer has not set a note.
- **Empty string:** the customer explicitly cleared the note content.

Another team may agree that missing and null are equivalent. When two states carry the same meaning, the consumer can normalize them; however, document that assumption explicitly and test the branches actually used by the application.

In update APIs, meaning also depends on HTTP method and patch format. Therefore, contract testing must be grounded in **each endpoint's conventions**, not guessed from an isolated JSON payload.

## 2. Inspect Consumer Code First, Do Not Guess from a Sample Response

Suppose `checkout-service` calls `customer-profile-service` to retrieve `deliveryNote` before generating a delivery slip. Handling code wants to distinguish:

1. Property absent: apply the legacy API version's default rule.
2. Property present with `null`: record that the customer has not provided a note.
3. Empty string present: customer actively cleared the note content.
4. Non-empty string present: print the note onto the slip.

If the consumer truly branches across these four cases, contract design must reflect those distinctions. If consumer code simply displays `deliveryNote` when non-blank and treats the first three states identically, an overly detailed contract can introduce unnecessary coupling.

A good traceability table before writing Pact:

| Consumer code branch | Related request | JSON expectation | What needs protection |
|---|---|---|---|
| Legacy API omits note | `GET /api/customers/CUS-42/preferences` | No `deliveryNote` | Consumer handles missing properly |
| Customer has not set note | Same endpoint | `deliveryNote: null` | Consumer recognizes explicit null |
| Customer cleared content | Same endpoint | `deliveryNote: ""` | Consumer recognizes empty string |
| Customer has a note | Same endpoint | `deliveryNote: "Gọi trước khi tới"` | Consumer reads non-empty string |
| Provider returns wrong type | Same endpoint | `deliveryNote: []` | Consumer rejects or handles error validly |

These rows are **business scenarios**, not five default contracts to write for every endpoint. Only add a scenario if the consumer genuinely supports or depends on that behavior.

## 3. Jackson: Reading the Difference Accurately in Java

### 3.1. Ordinary DTOs Can Lose Presence Information

Consider a DTO:

```java
record CustomerPreferences(String deliveryNote) {}
```

Under default Jackson deserialization settings, both of the following responses can yield `deliveryNote() == null`:

```json
{}
```

```json
{"deliveryNote": null}
```

Once mapped solely to a `String`, you cannot reliably tell backward whether the property was missing or sent as null. This must be considered if business logic wants to distinguish presence.

A similar trap occurs with Java primitives:

```java
record FeatureFlags(boolean enabled, int retryCount) {}
```

If a field is missing and Jackson settings permit default values, `enabled` can become `false` and `retryCount` can become `0`. Looking only at the object's values does not prove the provider sent `false` or `0`. Jackson settings for creator properties, null primitives, or validation can alter behavior; do not assume from a Java type alone that such cases will be automatically rejected.

### 3.2. Use JsonNode When Distinguishing Missing from Explicit Null

Jackson `JsonNode` preserves JSON structural information:

```java
ObjectMapper mapper = new ObjectMapper();

JsonNode missing = mapper.readTree("{}");
JsonNode explicitNull =
    mapper.readTree("{\"deliveryNote\":null}");
JsonNode emptyString =
    mapper.readTree("{\"deliveryNote\":\"\"}");

// Property is absent.
assertFalse(missing.has("deliveryNote"));
assertNull(missing.get("deliveryNote"));
assertTrue(missing.path("deliveryNote").isMissingNode());

// Property is present, JSON null value.
assertTrue(explicitNull.has("deliveryNote"));
assertTrue(explicitNull.get("deliveryNote").isNull());
assertFalse(explicitNull.hasNonNull("deliveryNote"));

// Property is present, value is empty string.
assertTrue(emptyString.has("deliveryNote"));
assertTrue(emptyString.hasNonNull("deliveryNote"));
assertTrue(emptyString.get("deliveryNote").isTextual());
assertEquals("", emptyString.get("deliveryNote").textValue());
```

Commonly confused APIs:

| Check | Missing | Explicit null | Empty string |
|---|---|---|---|
| `root.has("deliveryNote")` | `false` | `true` | `true` |
| `root.hasNonNull("deliveryNote")` | `false` | `false` | `true` |
| `root.get("deliveryNote")` | Java `null` | `NullNode` | `TextNode` |
| `root.path("deliveryNote")` | `MissingNode` | `NullNode` | `TextNode` |
| `root.path("deliveryNote").isMissingNode()` | `true` | `false` | `false` |

`JsonNode.get()` can return a **Java null reference** if the key does not exist. Meanwhile, a valid JSON `null` is typically represented by a `NullNode` object. Do not call `.isNull()` on the result of `get()` before checking for a Java null reference.

`hasNonNull()` is handy when you only need to know "has a non-null value"; however, it **does not distinguish missing from explicit null**. `path().asText(defaultValue)` and automatic type conversions can also accidentally collapse distinct states into the same value; to preserve semantics, inspect the node first and convert afterward.

### 3.3. Write a Decoder Expressing Each Branch Clearly

Example using Java 17 records to avoid losing presence:

```java
sealed interface DeliveryNoteState
    permits MissingNote, NullNote, EmptyNote, TextNote {}

record MissingNote() implements DeliveryNoteState {}
record NullNote() implements DeliveryNoteState {}
record EmptyNote() implements DeliveryNoteState {}
record TextNote(String text) implements DeliveryNoteState {}

final class DeliveryNoteDecoder {
    DeliveryNoteState decode(JsonNode response) {
        if (!response.isObject()) {
            throw new IllegalArgumentException("Expected JSON object");
        }

        if (!response.has("deliveryNote")) {
            return new MissingNote();
        }

        JsonNode note = response.get("deliveryNote");

        if (note.isNull()) {
            return new NullNote();
        }

        if (!note.isTextual()) {
            throw new IllegalArgumentException(
                "deliveryNote must be a string or null"
            );
        }

        String value = note.textValue();
        return value.isEmpty()
            ? new EmptyNote()
            : new TextNote(value);
    }
}
```

With this code, the response `{"deliveryNote":" "}` produces `TextNote(" ")` because the string contains one space character. If business logic wants whitespace-only strings treated as empty, you must **decide separately** how to normalize—for instance `value.isBlank()`; do not apply trimming automatically to every contract.

Key point: consumer code itself determines the required granularity. If the consumer has independent branches like above, interactions in contract tests must model those exact states to verify every branch.

## 4. Required, Nullable, and Empty in Schema Definitions

JSON Schema illustrates these three requirements clearly. The example below uses modern JSON Schema syntax:

```json
{
  "type": "object",
  "properties": {
    "deliveryNote": {
      "type": "string",
      "minLength": 1
    }
  },
  "required": ["deliveryNote"]
}
```

This schema requires:

- The `deliveryNote` property **must be present** because it is in `required`.
- The value **must not be null** because the type only allows `string`.
- The string **must not be empty** because of `minLength: 1`.
- `" "` is still valid by length; to forbid whitespace-only values, add an appropriate rule.

Some variants:

| Desired constraint | Illustrative schema declaration |
|---|---|
| Optional, non-null, allows `""` | `properties.deliveryNote.type = "string"`, omit from `required`, no `minLength` |
| Required, nullable | Include in `required`; `type: ["string", "null"]` |
| Optional, nullable | Omit from `required`; `type: ["string", "null"]` |
| Required, non-empty string | Include in `required`; `type: "string"`, `minLength: 1` |
| Required, non-empty array | Include in `required`; `type: "array"`, `minItems: 1` |

A nullable field can still restrict length when its value is a string:

```json
{
  "type": "object",
  "required": ["deliveryNote"],
  "properties": {
    "deliveryNote": {
      "type": ["string", "null"],
      "minLength": 1
    }
  }
}
```

In this schema, `null` is valid, `"ghi chú"` is valid, while `""` is invalid. Thus `required`, `nullable`, and `minLength` answer three separate questions.

Do not use a schema as the sole evidence of a consumer's behavior: schemas describe API conventions, whereas consumer-driven contract tests must protect the branches **consumer code actually depends on**.

## 5. Expressing Differences with Pact JVM

Pact describes interactions the consumer expects and allows creating mock responses to run consumer code. For the three `deliveryNote` states, name each scenario, write consumer tests running through the real HTTP adapter, and declare provider states for each case.

Examples use Pact JVM's Java DSL; imports and dependency configuration are omitted, and exact syntax must match the Pact version chosen by the project.

### 5.1. Response with Explicit Null Value

```java
@Pact(consumer = "checkout-service")
RequestResponsePact noteIsNull(PactDslWithProvider pact) {
    return pact
        .given("CUS-42 has an explicit null delivery note")
        .uponReceiving("checkout requests a null note")
        .path("/api/customers/CUS-42/preferences")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(new PactDslJsonBody()
            .stringValue("customerId", "CUS-42")
            .nullValue("deliveryNote"))
        .toPact();
}
```

In this interaction, `.nullValue("deliveryNote")` describes **key present with JSON null**. It differs from omitting the key in the body.

### 5.2. Response with Empty String

```java
@Pact(consumer = "checkout-service")
RequestResponsePact noteIsEmpty(PactDslWithProvider pact) {
    return pact
        .given("CUS-42 has a deliberately cleared note")
        .uponReceiving("checkout requests an empty note")
        .path("/api/customers/CUS-42/preferences")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(new PactDslJsonBody()
            .stringValue("customerId", "CUS-42")
            .stringValue("deliveryNote", ""))
        .toPact();
}
```

`.stringValue("deliveryNote", "")` expresses **an exact empty string**. Do not switch to `.stringType("deliveryNote", "")` if the consumer depends on the string being empty: a type matcher only checks string type and can accept non-empty strings.

When the consumer wants any string regardless of whether it is empty, a type matcher is usually better than an exact-value matcher.

### 5.3. When a Key Is Missing: A Limitation to Understand

You can create a mock response without `deliveryNote` by declaring only `customerId`:

```java
@Pact(consumer = "checkout-service")
RequestResponsePact noteIsOmitted(PactDslWithProvider pact) {
    return pact
        .given("CUS-42 uses the legacy preferences format")
        .uponReceiving("checkout requests legacy preferences")
        .path("/api/customers/CUS-42/preferences")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(new PactDslJsonBody()
            .stringValue("customerId", "CUS-42"))
        .toPact();
}
```

**Important design warning:** under Pact's standard JSON response matching, a property **not declared in the expected body** is generally not required to be absent from the provider's actual response. The provider can return an extra `deliveryNote` and verification still passes, because the consumer side typically constrains only the fields it requires. Therefore:

- The `noteIsOmitted` interaction creates mock data to **verify how the consumer handles missing**.
- That interaction alone **is not enough to prove the real provider omits the key**.
- If "the key must be absent" is a meaningful contract rule, verify it using a matching mechanism that supports negative assertions or a provider integration test explicitly checking absence; do not infer that rule from omitting the key in a pact.

The difference between **"not requiring a field"** and **"requiring a field to be absent"** is one of the most common traps when designing Pact responses.

### 5.4. Consumer Tests Must Exercise Production Code

Example of the test goal:

```java
@Test
@PactTestFor(pactMethod = "noteIsNull")
void detectsExplicitNull(MockServer server) {
    CustomerPreferencesClient client =
        new CustomerPreferencesClient(server.getUrl());

    DeliveryNoteState actual = client.loadNote("CUS-42");

    assertInstanceOf(NullNote.class, actual);
}
```

In a real project, `CustomerPreferencesClient` must be the HTTP adapter and decoder used by checkout; the example assumes a constructor accepting a base URL, with imports and adapter definition omitted.

Similarly, tests for `MissingNote` and `EmptyNote` are needed if those branches are business requirements. Testing raw mocked JSON strings directly in decoder unit tests remains useful, yet does not prove the HTTP client parses responses under production configuration; contract tests should exercise end-to-end from the mock server through consumer code.

## 6. Empty Arrays, Empty Objects, and Blank Strings

"Empty value" takes many shapes:

```json
{
  "items": [],
  "metadata": {},
  "comment": "",
  "label": " "
}
```

These states can carry very different meanings:

- `items: []`: a valid list containing **0 elements**.
- `items: null`: no list value; array-iterating code may throw an exception.
- No `items`: key not sent; code may apply a default.
- `metadata: {}`: object present but with no child properties.
- `comment: ""`: string with exactly 0 characters.
- `label: " "`: string with 1 whitespace character, **not empty** by length.

Consider Java:

```java
JsonNode root = mapper.readTree(
    "{\"items\":[],\"comment\":\"\",\"label\":\" \"}"
);

assertTrue(root.get("items").isArray());
assertEquals(0, root.get("items").size());

assertEquals(0, root.get("comment").textValue().length());
assertEquals(1, root.get("label").textValue().length());
assertTrue(root.get("label").textValue().isBlank());
```

With Pact, wanting **an exact empty array** differs from wanting **an array of valid items**. Matchers like `arrayLike` or `eachLike` usually describe element structure with count conditions; do not use an "at least one element" matcher when the provider is allowed to return `[]`. Choose count rules (`min`/`max` or exact size per the appropriate DSL) based on what the code truly needs.

If the consumer calls `items.get(0)`, an empty array breaks the flow. If the consumer merely sums via a stream, `[]` may be valid while `null` can still fail. Focus on code impact rather than slapping on a generic "empty" label.

## 7. Request Bodies: Missing, Null, and Empty Can Change the Update Action Itself

The difference does not lie only in responses. When a consumer sends `PATCH`, three bodies can lead to three different behaviors depending on API conventions.

Suppose the profile-update endpoint uses **JSON Merge Patch (RFC 7396)** with media type `application/merge-patch+json`. In terms of merge semantics:

```http
PATCH /api/customers/CUS-42
Content-Type: application/merge-patch+json

{}
```

Since `deliveryNote` is not mentioned, the patch **requests no change** to this property.

```http
PATCH /api/customers/CUS-42
Content-Type: application/merge-patch+json

{"deliveryNote": null}
```

Under JSON Merge Patch, `null` requests **removing** the `deliveryNote` member from the target object, not simply "storing null" in every data model.

```http
PATCH /api/customers/CUS-42
Content-Type: application/merge-patch+json

{"deliveryNote": ""}
```

This patch sets `deliveryNote` to an **empty string**.

| Request under JSON Merge Patch | Desired operation |
|---|---|
| `{}` | Keep `deliveryNote` unchanged |
| `{"deliveryNote": null}` | Remove property |
| `{"deliveryNote": ""}` | Set to empty string |

These are the rules of **JSON Merge Patch**. A `PATCH` API using JSON Patch (`application/json-patch+json`) has a different `op/path/value` structure; an API using `application/json` with custom conventions may also interpret `null` differently. Do not apply Merge Patch semantics arbitrarily to `POST`, `PUT`, or every endpoint named PATCH.

If a consumer uses Merge Patch, contract tests must distinguish requests **omitting the key**, requests containing **null**, and requests containing **empty string**, because the provider processes them differently.

### 7.1. Jackson Serialization Can Accidentally Change the Request

For example:

```java
record UpdateCustomerRequest(String deliveryNote) {}
```

With a DTO having only a `String` field, an application struggles to express both "do not update" and "delete" if both are represented by Java `null`. Moreover, Jackson configuration determines the outgoing body:

- `@JsonInclude(JsonInclude.Include.ALWAYS)` can preserve null values in JSON.
- `@JsonInclude(JsonInclude.Include.NON_NULL)` omits properties whose Java value is null.
- `@JsonInclude(JsonInclude.Include.NON_EMPTY)` typically omits empty strings and empty collections as well as null, per Jackson's rules.
- `ObjectMapper` settings, per-field annotations, and custom serializers can alter this behavior.

Conceptual example:

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
record UpdateCustomerRequest(String deliveryNote) {}
```

If `deliveryNote == null`, the request may serialize as `{}`, turning the intended **delete property** operation into **no change** under JSON Merge Patch. That is a communication bug that must be caught by consumer contract tests inspecting the **actual serialized request body**.

To support three states, teams can use a patch model explicitly representing `Unspecified`, `ExplicitNull`, and `Present(value)`, or construct a controlled `ObjectNode`:

```java
ObjectMapper mapper = new ObjectMapper();

// No update: omit the key.
ObjectNode unchanged = mapper.createObjectNode();

// Delete: set JSON null.
ObjectNode removed = mapper.createObjectNode();
removed.putNull("deliveryNote");

// Set empty string: key present with "".
ObjectNode cleared = mapper.createObjectNode();
cleared.put("deliveryNote", "");
```

Do not rely on hand-written JSON in tests; invoke the consumer's real serializer/HTTP client to protect the exact payload the application sends.

## 8. Provider Verification: Checking Real Output and Isolating Data

Provider tests verify whether the running Spring service satisfies consumer-published interactions. For meaningfully distinct states, name provider states clearly:

| Provider state | Prepared data | Target response |
|---|---|---|
| `CUS-42 has no saved note` | Record has no note yet | `deliveryNote: null` if the API defines that convention |
| `CUS-42 cleared the note` | Note is `""` | `deliveryNote: ""` |
| `CUS-42 uses legacy representation` | Legacy response configuration/version | No `deliveryNote` key |
| `CUS-42 has a delivery note` | Note has content | Non-empty string |

Provider states are **test preconditions**, not production APIs. Prepare data in the exact database or mocked dependencies used by application tests, and clean up or use isolated transactions/databases so interactions do not interfere with each other.

A separate provider test can verify **mandatory absence** of a property, beyond Pact's default verification:

```java
@Test
void legacyResponseMustOmitDeliveryNote() throws Exception {
    mockMvc.perform(
            get("/api/customers/CUS-42/preferences")
                .accept(MediaType.APPLICATION_JSON))
        .andExpect(status().isOk())
        .andExpect(
            jsonPath("$.deliveryNote").doesNotExist());
}
```

This is a Spring MockMvc example for an endpoint whose convention is **never sending** `deliveryNote`; the test needs corresponding legacy fixture or setup data. With `jsonPath().doesNotExist()`, check how your library version's matcher handles null. If you must distinguish **key absent** from **key present with null** with absolute certainty, the reliable way is reading the response as a `JsonNode` and asserting `has("deliveryNote") == false`.

Direct check example:

```java
String json = mockMvc.perform(
        get("/api/customers/CUS-42/preferences"))
    .andReturn()
    .getResponse()
    .getContentAsString();

JsonNode body = mapper.readTree(json);
assertFalse(body.has("deliveryNote"));
```

Do not equate a consumer test using a mock response missing the key with proof that the real provider omits the key. The two tests answer two different questions.

### A Note on Database Data

SQL `NULL`, empty string `''`, and an absent JSON property are distinct concepts. If an entity has `deliveryNote = null`, Jackson may serialize `{"deliveryNote":null}` or omit the key depending on `JsonInclude`. If the database stores `""`, the serializer may retain or drop the key depending on configuration. Thus provider verification must observe the **actual HTTP response**, not merely assert entity values.

## 9. Spring Cloud Contract: Expressing Bodies Clearly and Generating Stubs

If a team uses Spring Cloud Contract, cases can be expressed as separate contracts so the plugin generates provider tests and consumer stubs. Groovy contract example for null:

```groovy
Contract.make {
    description "Customer note is explicitly null"

    request {
        method 'GET'
        url '/api/customers/CUS-42/preferences'
    }

    response {
        status 200
        headers {
            contentType(applicationJson())
        }
        body('{"customerId":"CUS-42","deliveryNote":null}')
    }
}
```

Example body with empty string:

```groovy
Contract.make {
    description "Customer note has been cleared"

    request {
        method 'GET'
        url '/api/customers/CUS-42/preferences'
    }

    response {
        status 200
        headers {
            contentType(applicationJson())
        }
        body('{"customerId":"CUS-42","deliveryNote":""}')
    }
}
```

Pay close attention to how Spring Cloud Contract handles JSON matching, provider test generation, and WireMock stub generation in **your project's specific version**. Writing a body without `deliveryNote` in a contract does not by itself guarantee the provider will fail if it returns the extra key, when comparison settings permit unexpected fields. The "key must be absent" case needs an explicit absence assertion or matcher, or a complementary provider test.

Stubs let consumers test their parsers, yet do not replace provider verification against the real application. For missing/null/empty branches, each stub must return the exact response the consumer branch must handle; avoid an overly generic stub that masks the distinction.

## 10. Designing a Test Matrix Around Business Behavior

Do not generate combinations of every value type for every field; case counts explode quickly and many cases are meaningless. Start with distinctions the consumer actually handles.

Example matrix for `deliveryNote`:

| Case | Mock/provider data | Consumer expectation | Appropriate test type |
|---|---|---|---|
| M1 | Key missing | Apply legacy API fallback | Consumer contract test with mock response omitting key |
| M2 | Key has JSON null | Select `NullNote` | Consumer contract test + provider verification `nullValue` |
| M3 | Key has `""` | Select `EmptyNote` | Consumer contract test + provider verification exact empty string |
| M4 | Key has text | Select `TextNote` | Consumer contract test + appropriate matcher |
| M5 | Key has `[]` | Report invalid data type | Decoder unit/integration test; contract test if an integration risk needing protection |
| M6 | Missing key must truly not appear | Do not receive extra key | Provider test explicitly checking absence |
| M7 | Patch request omits key | Do not alter note | Consumer request contract + provider integration test |
| M8 | Patch request has `null` | Remove note per Merge Patch | Consumer request contract + provider test |
| M9 | Patch request has `""` | Set empty string | Consumer request contract + provider test |

Separate three verification layers clearly:

1. **Consumer unit tests:** verify branching logic of decoders, mappers, and business services using concrete inputs.
2. **Consumer contract tests:** call the real HTTP client/adapter against the Pact mock server or stub to verify emitted requests and response handling.
3. **Provider verification / provider integration tests:** verify the real provider returns expected responses and handles requests properly; add absence assertions when absence is a mandatory requirement.

A good matrix covers meaningful differences while keeping contracts compact and stable.

## 11. Breaking Changes and Catching Them Before Deployment

Suppose the currently running checkout version relies on explicit null to represent "note not yet set". The provider changes its serializer from default to `NON_NULL`:

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
record PreferencesResponse(
    String customerId,
    String deliveryNote
) {}
```

Before change:

```json
{"customerId":"CUS-42","deliveryNote":null}
```

After change:

```json
{"customerId":"CUS-42"}
```

For a consumer distinguishing `NullNote` and `MissingNote`, this is a **semantic breaking change** even though the HTTP status remains `200` and JSON remains valid. If Pact has an interaction expecting `.nullValue("deliveryNote")`, provider verification will catch the missing field.

Changes worth checking:

| Provider change | Which consumer may be affected | Test evidence |
|---|---|---|
| `null` → missing | Consumer distinguishing null from absence | Pact interaction expecting explicit null |
| `""` → `null` | Consumer treating empty string as a separate state | Pact interaction expecting exact empty string |
| `[]` → `null` | Consumer iterating collection without null check | Array-type matcher and test |
| Missing → new field appears | Consumer strictly relying on absence or parser rejecting unknown fields | Provider absence test, consumer parser test |
| `" "` → `""` | Consumer with whitespace-preserving logic | Exact-value matcher or relevant unit test |
| Request `null` → request omits key | Provider using JSON Merge Patch | Consumer contract test verifying request body |
| Response `0` → missing | Consumer treating 0 as a business value | Numeric and presence matchers |

Pact pass/fail results are meaningful only when the contract contains the right constraints. A contract checking only HTTP `200` can miss null → missing; a contract using only type matchers fails to protect exact empty values.

When integrating Pact Broker, consumers publish pacts with versions and providers publish matching verifications. Before deployment, pipelines can use `can-i-deploy` with environment metadata to assess whether a new version is compatible with running consumers. If no interaction reflects missing/null/empty differences, the Broker cannot infer this business risk on its own.

## 12. Common Mistakes When Writing Contract Tests

**Calling `hasNonNull()` to distinguish missing and null.** Both return `false`. Call `has()` first or inspect `get()` and `NullNode` properly.

**Treating Java `null` as JSON `null`.** Java `null` in a DTO can originate from a missing field or explicit null; serialization may also drop keys.

**Using `stringType` to protect empty strings.** A type-checking matcher does not replace requiring exact `""`.

**Omitting a field from the pact response and concluding the provider cannot return it.** Under standard response matching, Pact allows extra fields unconstrained by the consumer.

**Assuming every `PATCH` follows null = delete.** True only under appropriate rules, such as JSON Merge Patch; determine exact media type and API contract.

**Treating `[]` and `null` as identical.** The two values have different types and can make consumer code behave completely differently.

**Ignoring whitespace.** `""`, `" "`, and `"\n"` are not the same. Normalize only when business logic requires it.

**Testing only hand-built responses.** Fixture checks are insufficient if the application's HTTP adapter or Jackson config produces/reads JSON differently. Run tests through the real client.

**Not isolating provider states.** One interaction leaving an empty string in the database can affect the next interaction expecting null, causing flaky tests.

## 13. Practice Exercise and Reasoning

An ordering app calls a provider to read a discount code:

```json
{"couponCode": null}
```

Consumer code rules:

- If `couponCode` is absent, treat as a legacy API version response and skip discount.
- If `couponCode: null`, treat as no coupon attached yet.
- If `couponCode: ""`, display "Coupon has been removed".
- If string `"SAVE10"`, ask the system to apply that discount code.

Answer for yourself:

1. How many distinct business states exist? Which state requires checking **presence**?
2. If using `record CouponDto(String couponCode)`, is all information preserved?
3. Which matcher should Pact choose when protecting `couponCode: ""`?
4. If the pact response does not declare `couponCode`, does provider verification automatically guarantee the key is missing?
5. If the provider changes `null` to missing while keeping `200`, which contract can catch the change?
6. If the consumer sends `{"couponCode":null}` under JSON Merge Patch, what is the provider asked to do?

**Hint:** The four states listed are four business branches. A DTO using only `String` typically collapses missing and null. An exact-value matcher distinguishes empty string from any string. Omitting a field from expected JSON does not create a mandatory-absence assertion. An interaction expecting explicit null catches null → missing. In JSON Merge Patch, a null value requests deleting the member from the target document.

## 14. Checklist Before Finalizing a Contract

- [ ] Identified which fields are **required to appear** and which may be missing.
- [ ] Identified which fields **permit JSON null** and the business consequence of null.
- [ ] Distinguished `""`, whitespace-only strings, `[]`, `{}`, `0`, and `false`.
- [ ] Checked Jackson serialization/deserialization configuration and how DTOs handle missing fields.
- [ ] Traced the branches the consumer actually uses, instead of copying the entire API schema.
- [ ] Selected proper Pact matchers: exact value, type matcher, null matcher, or array constraints.
- [ ] Understood that **not declaring a field** in an expected response usually does not mean **requiring the field to be absent**.
- [ ] Added explicit absence tests when absence is a mandatory rule.
- [ ] Distinguished update methods and media types, especially JSON Merge Patch.
- [ ] Prepared dedicated provider states for each data case.
- [ ] Verified the real provider and linked results to contract versions in the pipeline.

Distinguishing **missing**, **null**, and **empty** is a contract design decision, not merely a JSON syntax detail. By pinpointing exactly what consumer code depends on, expressing it accurately with appropriate matchers or assertions, and verifying against the real provider application, teams catch integration-breaking changes early while keeping contracts flexible toward changes that do not affect the consumer.
