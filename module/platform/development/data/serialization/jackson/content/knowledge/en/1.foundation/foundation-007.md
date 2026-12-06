# Relationship Between Data Structure, Java Types, and Exchange Contracts

When a Java application sends or receives JSON, three layers should be distinguished:

1. **Data structure** describes how information is organized in a message: objects, arrays, scalar values, null values, and nesting levels.
2. **Java types** describe how the program represents and manipulates that information: classes, records, enums, `List`, `Map`, `BigDecimal`, `Instant`, etc.
3. **The exchange contract** specifies what both sides agree on regarding the data: field names, semantics, wire types, required vs. optional fields, formatting, value constraints, and how structural changes are handled.

Jackson sits between Java types and JSON representation. It converts data according to the configuration and metadata provided by the application. Jackson does not independently decide the full business semantics of a message; the contract still needs to be designed and enforced explicitly.

## 1. Three Layers Answer Three Different Questions

Consider a message describing an order:

~~~json
{
  "orderId": "ORD-2026-001",
  "customer": {
    "id": "C-17",
    "displayName": "Linh"
  },
  "items": [
    {
      "sku": "BOOK-01",
      "quantity": 2,
      "unitPrice": 125000.00
    }
  ],
  "status": "paid",
  "createdAt": "2026-11-12T08:15:30Z",
  "note": null
}
~~~

The JSON structure tells us the message has an outer object. That object contains scalar fields such as `orderId` and `status`, a `customer` object, an `items` array, a timestamp string `createdAt`, and a `null` value in `note`.

Java types tell us how the program will manipulate these values. For instance, `orderId` may be stored as `String`, `items` as `List<OrderItemResponse>`, `unitPrice` as `BigDecimal`, `status` as an enum, and `createdAt` as `Instant`.

The exchange contract adds semantics that JSON structure and Java types cannot fully express. For example:

- `orderId` is a stable order identifier, not a sequence number meant for arithmetic.
- `quantity` must be a positive integer.
- `unitPrice` is the unit price in an agreed currency.
- `status` accepts only status codes understood by both sides.
- `createdAt` is an absolute UTC instant transmitted in ISO-8601 format.
- `note` may have no content; both sides must agree on whether an absent note is represented by omitting the field or sending `null`.

Syntactically valid JSON is not necessarily a valid message under the contract. For example, a `quantity` of `-5` is still a valid JSON number, yet it may violate order rules.

## 2. How Do JSON Structures and Java Types Typically Map?

JSON has a small set of data types. Java has a richer type system, so a JSON structure can map to multiple Java types depending on purpose.

| JSON Structure | Common Java Types | Points to Watch |
|---|---|---|
| Object | class, record, `Map<String, T>`, `JsonNode` | Strongly typed DTOs fit stable contracts; `Map` is more flexible but offers fewer compile-time guarantees. |
| Array | `List<T>`, `Set<T>`, `T[]` | `List` preserves order and duplicates; `Set` deduplicates according to `equals`/`hashCode` rules. |
| String | `String`, enum, `UUID`, date/time types | Converting strings to specialized types requires formatting rules or appropriate converters. |
| Number | `int`, `long`, `Integer`, `Long`, `BigInteger`, `BigDecimal`, `double` | JSON does not label a value as a Java integer or floating-point number; the target type determines conversion. |
| Boolean | `boolean`, `Boolean` | `boolean` cannot represent `null`; `Boolean` can represent `true`, `false`, and `null`. |
| null | `null` in reference types | Primitive types like `int` and `boolean` cannot hold `null`. |

There are several important differences:

- JSON objects use string field names. Therefore, a `Map` with non-`String` keys requires key conversion rules when serializing and deserializing.
- JSON arrays can contain duplicate elements. When converted into a `Set`, duplicate elements may be collapsed.
- JSON numbers carry no information about the precision expected by business logic. Using `double` for money can introduce representation error; `BigDecimal` is generally more appropriate.
- A JSON string does not self-describe whether it represents a date, an instant, an identifier, or free text. The contract must define format and meaning.
- JSON has no dedicated types for `byte`, `char`, `Optional`, `LocalDate`, or enums. Jackson needs mapping rules to translate those Java types into available JSON types.

Therefore, do not choose a Java type solely because JSON can hold that value. Choose types that accurately reflect the data domain and uphold contract rules.

## 3. Representing a Contract with Java DTOs

In applications with APIs, DTOs are typically Java types dedicated to incoming or outgoing data. DTOs keep the external contract stable even when internal models change.

For example:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

import com.fasterxml.jackson.annotation.JsonProperty;

public record OrderResponse(
    @JsonProperty("orderId")
    String id,
    CustomerResponse customer,
    List<OrderItemResponse> items,
    OrderStatus status,
    Instant createdAt,
    String note
) {}

public record CustomerResponse(
    String id,
    String displayName
) {}

public record OrderItemResponse(
    String sku,
    int quantity,
    BigDecimal unitPrice
) {}
~~~

Here, the Java component name is `id` while the published JSON field name is `orderId` via `@JsonProperty`. That shows Java property names and contract field names do not have to be identical.

Records suit many DTOs because record components are explicitly declared and data is typically created once and then consumed. Regular classes remain suitable when constructors, setters, mutable state, or more complex creation logic are needed.

Enums should also be treated as part of the contract. Do not let enum declaration order become the exchange code, because inserting a new value can shift ordinals. Use stable string values:

~~~java
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonValue;

public enum OrderStatus {
    PENDING("pending"),
    PAID("paid"),
    CANCELLED("cancelled");

    private final String wireValue;

    OrderStatus(String wireValue) {
        this.wireValue = wireValue;
    }

    @JsonValue
    public String wireValue() {
        return wireValue;
    }

    @JsonCreator
    public static OrderStatus fromWireValue(String value) {
        for (OrderStatus status : values()) {
            if (status.wireValue.equals(value)) {
                return status;
            }
        }
        throw new IllegalArgumentException("Unsupported order status: " + value);
    }
}
~~~

`@JsonValue` specifies the value written to JSON. `@JsonCreator` specifies how Jackson constructs the enum from an incoming value. This decouples constant names in code from the stable codes observed by external systems.

## 4. Jackson Converts Between Java Types and JSON

In Jackson Databind, `ObjectMapper` is the common entry point for both conversion directions:

- **Serialize**: takes a Java object and produces JSON.
- **Deserialize**: reads JSON and produces a Java object.

For date/time data, register a module supporting Java time types and agree on formatting. Configuration example:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .build();
~~~

You can then convert a DTO:

~~~java
String json = mapper.writeValueAsString(orderResponse);

OrderResponse restored =
    mapper.readValue(json, OrderResponse.class);
~~~

In the example above, `createdAt` has type `Instant`. Disabling `WRITE_DATES_AS_TIMESTAMPS` directs Jackson to write timestamps as strings rather than numeric timestamps. The contract still needs to specify how that string includes time zone or offset information.

For generic types, passing only `List.class` is insufficient to preserve element type information due to Java type erasure. Supply the full target type with `TypeReference`:

~~~java
import com.fasterxml.jackson.core.type.TypeReference;

List<OrderResponse> orders = mapper.readValue(
    jsonArray,
    new TypeReference<List<OrderResponse>>() {}
);
~~~

If the JSON structure is unknown upfront or fields must be inspected before mapping to a DTO, you can read it into a `JsonNode` tree:

~~~java
import com.fasterxml.jackson.databind.JsonNode;

JsonNode root = mapper.readTree(json);
String orderId = root.path("orderId").asText();
JsonNode items = root.path("items");
~~~

`JsonNode` is useful when dealing with flexible data, changing structures, or step-by-step message inspection. For stable contracts, strongly typed DTOs usually catch errors earlier and make code easier to understand.

`ObjectMapper` should be configured centrally before use. Avoid creating multiple mappers with differing date/time, enum, field-naming, or null-handling rules within the same application if they serve the same contract.

## 5. Internal Java Types Are Not Necessarily Exchange Types

An entity in the persistence layer may contain:

- Database primary keys.
- Bidirectional relationships with other entities.
- Audit fields or internal state.
- Lazy proxies managed by an ORM.
- Data meaningful only inside the application.

If an entity is serialized directly, the JSON structure may accidentally depend on storage design. Bidirectional relationships can also cause circular references, redundant data, or serialization errors.

DTOs create a clear boundary:

~~~text
Entity / Domain Model
        |
        | deliberate mapping
        v
Request DTO / Response DTO
        |
        | Jackson
        v
Contract-compliant JSON
~~~

For example, an entity might have an `internalNote` field and a full `customer` association, whereas the response only exposes `customerId` and `displayName`. The DTO governs exactly what data is exposed externally.

Jackson annotations such as `@JsonProperty`, `@JsonIgnore`, `@JsonInclude`, and `@JsonFormat` can adjust how a Java type is represented. However, annotations are only a mapping mechanism. They do not replace contract documentation, business rules, or data validation.

## 6. Distinguishing Missing Fields, Nulls, and Empty Values

The following three states are not synonymous:

~~~json
{}
~~~

~~~json
{ "note": null }
~~~

~~~json
{ "note": "" }
~~~

- **Missing**: the sender did not include the `note` field in the message.
- **null**: the sender included the field and declared it has no value.
- **Empty string**: the sender included a string value of length zero.

Similarly, `0`, `false`, empty array `[]`, and empty object `{}` are all distinct from omitting the field.

This distinction directly affects data updates. In a partial-update API, an omitted field may mean "keep the current value," whereas `null` may mean "clear the value." Without explicit specification, the two sides can easily interpret this differently.

During deserialization, a missing field may receive a default value depending on Java type, constructor, and Jackson configuration. Reference types can usually hold `null`; primitive types have defaults like `0` or `false`. Settings such as `FAIL_ON_MISSING_CREATOR_PROPERTIES` and `FAIL_ON_NULL_FOR_PRIMITIVES` can cause reading to fail in the corresponding cases.

During serialization, `@JsonInclude(NON_NULL)` can skip fields with `null` values. This setting only affects how JSON is written; it does not prove that the field is optional in the contract.

You can use `@JsonSetter` with `Nulls.FAIL` to reject `null` on a specific property. Whether using annotations or mapper settings, clearly separate three concerns:

1. Whether Jackson can parse and instantiate the object.
2. Whether the data satisfies contract conditions.
3. Whether the data satisfies business rules.

For example, `@NotNull`, `@NotBlank`, or `@Positive` are validation constraints. Jackson does not automatically enforce all validation annotations simply because it constructed the DTO. The application must invoke the appropriate validation mechanism, such as Bean Validation via `@Valid` in a Spring endpoint.

## 7. Choosing Java Types by Data Semantics

Certain type choices directly affect accuracy and compatibility:

### Quantities and money

- Use `int` or `long` for quantities within appropriate bounds.
- Use `Integer` or `Long` when an additional `null` state must be represented.
- Use `BigInteger` for large integers exceeding `long` range.
- Use `BigDecimal` for monetary amounts or decimals requiring precision control.
- Only use `double` when floating-point inaccuracies are acceptable in the business domain.

Do not use `String` for every number merely to avoid parse errors. Doing so forces the receiver to convert manually, validate ranges, and align arithmetic rules.

If a unit price is sent as a JSON number, the contract must define the currency unit, decimal places, and rounding rules. If multiple currencies exist, `amount` alone is insufficient; include `currency` or an explicit monetary structure.

### Dates and times

Time types represent different concepts:

- `LocalDate`: a calendar date, with no time of day or time zone.
- `LocalTime`: time of day, with no date or time zone.
- `LocalDateTime`: local date and time, which does not identify an absolute instant on its own.
- `OffsetDateTime`: date and time with a UTC offset.
- `Instant`: a point on the UTC timeline.

If a `createdAt` field represents when an event occurred, `Instant` is usually appropriate. If a `birthday` field represents a birth date, `LocalDate` is better suited. Using `LocalDateTime` for a global instant without time-zone conventions creates ambiguity.

### Collections and Maps

`List` fits when element order is meaningful. `Set` fits when elements must be unique under Java equality rules. `Map` fits when data is looked up by key, though JSON objects only have string field names.

If array order is part of the contract, do not arbitrarily map it into a collection that does not preserve order. If both order and uniqueness must be maintained, define duplicate checking explicitly rather than relying on implicit `Set` behavior.

### Enums and categorical values

Exchanged enum values should be stable, meaningful, and documented codes. Avoid letting ordinals or Java constant names become accidental contracts. Decide whether the application rejects or accepts a newly introduced enum value unknown to the current version.

## 8. The Exchange Contract Governs Compatibility

A contract typically covers at least the following:

| Aspect | Questions to Agree On |
|---|---|
| Field names | Does JSON use `orderId` or `id`? Is it case-sensitive? |
| Types and structure | Is the field string, number, object, or array? What shape do nested objects have? |
| Requiredness | Must the field always be present? |
| Nullability | May the field accept `null`? |
| Value range | Must quantities be positive? Do strings have length limits? |
| Formatting | Do timestamps use ISO-8601 or another format? Which currency code standard applies? |
| Categorical values | Which enum codes exist? May new codes appear? |
| Errors | How are wrong-type, missing, or invalid-value fields reported back? |
| Versioning | Which changes are backward compatible and which require a new contract version? |

Compatibility depends on both sender and receiver:

- **Adding an optional field** is usually compatible with consumers that ignore unknown fields. This holds only if the consumer is configured to accept unknown fields.
- **Adding a required field** can break older producers that do not yet send that field.
- **Renaming or removing a field** can break consumers reading the old name.
- **Changing type** from number to string or object to array is generally a breaking change.
- **Adding an enum value** can fail older consumers if they reject any unknown value.
- **Changing the meaning of a field while keeping its name and type** is still a contract change, even though the JSON looks unchanged.

Jackson can be configured to reject or ignore unmapped JSON properties. The `FAIL_ON_UNKNOWN_PROPERTIES` option controls part of that behavior. Choose the policy deliberately: consumers needing strict detection of contract mismatches may reject unknown fields; consumers needing independent evolution may ignore new fields. No single setting fits every system.

## 9. Deserialization Is Not Validation

Suppose the following JSON can be mapped into a DTO because every field has a compatible type:

~~~json
{
  "orderId": "ORD-2026-001",
  "items": [
    {
      "sku": "BOOK-01",
      "quantity": -2,
      "unitPrice": -100.00
    }
  ]
}
~~~

Jackson can read `quantity` as an `int` and `unitPrice` as a `BigDecimal`. That only proves the data can be converted into the corresponding Java types. It does not prove the order is valid.

A processing pipeline typically includes these steps:

1. Read JSON and check syntax.
2. Deserialize into a request DTO.
3. Validate structural and data constraints, such as required fields, length, and positive quantities.
4. Execute business rules, such as whether the SKU is available for sale or whether the order status allows updates.
5. Convert the DTO into a domain model and perform the operation.
6. Convert the result into a response DTO and serialize according to the output contract.

Each step has its own responsibility. Do not treat the absence of an `ObjectMapper` exception as sufficient proof that the request is valid.

## 10. Testing the Contract in Both Directions

Serialization tests ensure Java objects are emitted with the exact field names, types, formats, and values consumers expect. Deserialization tests ensure contract-valid JSON can be read into the expected Java types.

A contract test suite can include:

- Verifying JSON field names, especially when Java properties differ from wire names.
- Verifying types and shapes of nested objects, arrays, and scalars.
- Verifying enums are written as stable codes.
- Verifying timestamps have the agreed format and offset.
- Verifying `BigDecimal` is not converted through floating-point types causing precision loss.
- Verifying handling of missing fields, `null`, and unknown fields.
- Using sample JSON fixtures agreed upon by both sides to catch unintended changes.

Exact character-by-character comparison of JSON strings is not always necessary. Property order in a JSON object generally carries no contract meaning; you can parse JSON and compare the data tree or assert individual properties. Conversely, element order in a JSON array is usually meaningful and should be checked if required by the contract.

Round-trip tests—serializing and then deserializing—are useful for catching certain mapping bugs, but insufficient to prove contract compatibility. Two code versions can round-trip fine with each other while emitting JSON with wrong field names or meanings relative to an external system. Thus, fixtures or checks independent of the current DTO itself are necessary.

## 11. How to Think When Designing an Exchange Field

When adding a new field, follow this sequence:

1. Determine the business meaning of the field. Does it represent an identifier, quantity, money, calendar date, or instant?
2. Determine its JSON representation. Should it use string, number, boolean, object, array, or null?
3. Determine the Java type that faithfully expresses that meaning. Consider precision, nullability, collections, and extensibility.
4. Define the wire name, requiredness, format, and value range in the contract.
5. Configure Jackson when the Java type requires specific conversion rules.
6. Add validation for constraints that types alone cannot guarantee.
7. Test actual JSON in both serialization and deserialization directions, including missing, null, and unknown-value cases.

For example, if an `eventTime` field represents when an event occurred, good design agrees that this is an absolute instant, uses `Instant` in Java, uses an ISO-8601 string with UTC or offset in JSON, configures `JavaTimeModule`, and tests sample payloads. Simply declaring `eventTime` as `String` might let JSON parse, but it provides no guarantee that all producers send the same format or mean the same thing.

## Conclusion

Data structure indicates how a message is organized. Java types indicate how the application represents and manipulates data. The exchange contract defines what both sides must consistently understand about that data.

Jackson performs mapping between Java and JSON based on types, annotations, and configuration. Good design starts from data semantics and the contract, and only then selects Java types and Jackson settings. When these three layers align, data is easier to read, easier to verify, and can evolve across application versions with fewer integration errors.
