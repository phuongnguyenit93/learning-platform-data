# Preserving Invariants and Data Limits When Constructing Objects

A deserializer does more than turn JSON into a Java object. It is also the boundary where external data enters the application's model. If a deserializer produces an object missing required fields, containing negative numbers where only positive numbers are allowed, holding an oversized collection, or breaking relationships between attributes, the error can propagate deep into services and databases before being detected.

With Jackson, a custom JsonDeserializer can control token reading, validate data, and construct the object only after verifying required conditions. However, important invariants should still be enforced in the domain model's constructor or factory. This guarantees the object stays valid whether created from JSON, from other Java code, or from another data source.

A solid design combines multiple layers of defense: request size limits at the HTTP boundary, depth and token-length limits in Jackson Core, element counts and cross-field constraints in the custom deserializer, and final invariant enforcement in the constructor/domain layer. Never rely on a single layer to block oversized payloads or invalid data.

## 1. What Is an Object Invariant?

An invariant is a condition that must always hold true for an object in a valid state. It can be a condition on a single attribute or a relationship across multiple attributes.

For example, for an order:

- Order ID must have a value and not exceed the allowed length.
- Item list must not be null or empty.
- Each item must have a valid SKU.
- Quantity of each item must be greater than 0 and not exceed business limits.
- Total number of units must not exceed the allowed threshold.
- Two items cannot share the same key if the contract requires unique SKUs.

These conditions differ from JSON being syntactically valid. The following payload is valid JSON:

```json
{
  "orderId": "",
  "items": [
    { "sku": "A-1", "quantity": -4 }
  ]
}
```

Yet it cannot produce a valid order. The JSON parser only validates syntax and tokens; the domain model knows the business conditions.

### 1.1. Classifying Conditions to Enforce

| Category | Example | Appropriate Check Layer |
|---|---|---|
| Structure | Root must be an object; items must be an array | Deserializer/parser |
| Presence | orderId and items must appear | Deserializer or creator validation |
| Data type | quantity must be an integer | Deserializer/databinding |
| Limits | SKU max 32 chars; max 100 items | Parser/deserializer and domain constructor |
| Relationships | Total quantity must not exceed 10,000 | Domain constructor/factory |
| Business rules | Order status can only transition by allowed rules | Service/domain method |
| Resources | Max request body bytes; bounded nesting depth | HTTP server and Jackson Core |

Placing validation in the right layer keeps error messages clear and stops invalid data from entering the rest of the system.

## 2. Enforcing Invariants in Constructors or Factories

A custom deserializer can validate before creating an object, yet it should not be the only place enforcing domain invariants. Another service might call the constructor directly without going through Jackson.

Example using a Java record:

```java
public record OrderItem(String sku, int quantity) {
    public OrderItem {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }

        sku = sku.trim();
        if (sku.length() > 32) {
            throw new IllegalArgumentException("sku is too long");
        }

        if (quantity < 1 || quantity > 1_000) {
            throw new IllegalArgumentException("quantity is outside the allowed range");
        }
    }
}
```

The record's compact constructor validates conditions before the object is created. Normalizing sku with trim() is done intentionally; if the contract requires preserving whitespace, do not normalize automatically.

Order:

```java
public record OrderCommand(String orderId, List<OrderItem> items) {
    public static final int MAX_ITEMS = 100;
    public static final long MAX_TOTAL_UNITS = 10_000;

    public OrderCommand {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }

        orderId = orderId.trim();
        if (orderId.length() > 64) {
            throw new IllegalArgumentException("orderId is too long");
        }

        if (items == null || items.isEmpty()) {
            throw new IllegalArgumentException("items must not be empty");
        }
        if (items.size() > MAX_ITEMS) {
            throw new IllegalArgumentException("too many items");
        }

        items = List.copyOf(items);

        long totalUnits = 0;
        Set<String> seenSkus = new HashSet<>();
        for (OrderItem item : items) {
            if (!seenSkus.add(item.sku())) {
                throw new IllegalArgumentException("duplicate sku");
            }
            totalUnits = Math.addExact(totalUnits, item.quantity());
            if (totalUnits > MAX_TOTAL_UNITS) {
                throw new IllegalArgumentException("total quantity is too large");
            }
        }
    }
}
```

List.copyOf creates an unmodifiable snapshot from the returned reference and rejects null elements. Consequently, the object cannot change unexpectedly if the caller mutates the original list after creating the order.

For regular Java classes, apply the same principle in constructors or static factories. Never leave an object in a half-valid state and expect every caller to remember to call a validate() method afterward.

## 3. Why Use a Custom Deserializer?

Jackson can deserialize many models via constructors, record creators, or setters without custom code. Prefer standard databinding when mapping is simple and existing annotations/validation express the contract clearly.

A custom JsonDeserializer is useful when you need to:

- Stream data and cap element counts before allocating large collections.
- Distinguish missing fields, explicit null, and empty values.
- Check for duplicate properties.
- Enforce exact token types without unintended coercion.
- Check relationships across multiple fields before calling the constructor.
- Convert a specialized JSON schema into an immutable domain object.
- Return mapping errors at the JSON boundary with relevant field information.

Do not write a custom deserializer solely to replace simple mapping that JsonCreator, record constructors, or Bean Validation already handle cleanly. Custom code carries extra responsibilities: tracking tokens, handling nulls, unknown fields, syntax errors, limits, and parser state.

## 4. Custom Deserializer Pattern Reading an Object Token by Token

Suppose a request has the shape:

```json
{
  "orderId": "ord-2026-17",
  "items": [
    { "sku": "KEY-01", "quantity": 2 },
    { "sku": "MOUSE-02", "quantity": 1 }
  ]
}
```

The deserializer needs to:

1. Verify the root is an object.
2. Read properties by name regardless of order.
3. Reject missing or null required fields.
4. Cap element counts before adding to the list.
5. Check token types and ranges before converting to Java types.
6. Construct OrderCommand only after finishing reading the object.
7. Let the domain constructor re-verify overall invariants.

### 4.1. Custom Deserializer

The example below handles both OrderCommand and OrderItem in the same class so element limits can be enforced before constructing each item:

```java
public final class OrderCommandDeserializer
        extends JsonDeserializer<OrderCommand> {

    private static final int MAX_ORDER_ID_LENGTH = 64;
    private static final int MAX_SKU_LENGTH = 32;
    private static final int MAX_ITEMS = 100;
    private static final int MAX_QUANTITY = 1_000;
    private static final long MAX_TOTAL_UNITS = 10_000;

    @Override
    public OrderCommand deserialize(
            JsonParser parser,
            DeserializationContext context) throws IOException {

        if (parser.currentToken() != JsonToken.START_OBJECT) {
            throw JsonMappingException.from(parser, "order must be an object");
        }

        String orderId = null;
        List<OrderItem> items = null;
        boolean orderIdSeen = false;
        boolean itemsSeen = false;

        while (parser.nextToken() != JsonToken.END_OBJECT) {
            JsonToken token = parser.currentToken();
            if (token == null) {
                throw JsonMappingException.from(parser, "unexpected end of order");
            }
            if (token != JsonToken.FIELD_NAME) {
                throw JsonMappingException.from(parser, "expected an order field name");
            }

            String fieldName = parser.currentName();
            JsonToken valueToken = parser.nextToken();
            if (valueToken == null) {
                throw JsonMappingException.from(parser, "missing order field value");
            }

            switch (fieldName) {
                case "orderId" -> {
                    if (orderIdSeen) {
                        throw JsonMappingException.from(parser, "duplicate orderId field");
                    }
                    orderIdSeen = true;
                    orderId = readRequiredString(
                        parser, valueToken, "orderId", MAX_ORDER_ID_LENGTH
                    );
                }
                case "items" -> {
                    if (itemsSeen) {
                        throw JsonMappingException.from(parser, "duplicate items field");
                    }
                    itemsSeen = true;
                    items = readItems(parser, valueToken);
                }
                default -> throw JsonMappingException.from(
                    parser, "unknown order property: " + fieldName
                );
            }
        }

        if (!orderIdSeen) {
            throw JsonMappingException.from(parser, "missing required field: orderId");
        }
        if (!itemsSeen) {
            throw JsonMappingException.from(parser, "missing required field: items");
        }

        try {
            return new OrderCommand(orderId, items);
        } catch (IllegalArgumentException | ArithmeticException exception) {
            throw JsonMappingException.from(
                parser, "invalid order: " + exception.getMessage()
            );
        }
    }

    private List<OrderItem> readItems(
            JsonParser parser,
            JsonToken token) throws IOException {

        if (token == JsonToken.VALUE_NULL) {
            throw JsonMappingException.from(parser, "items must not be null");
        }
        if (token != JsonToken.START_ARRAY) {
            throw JsonMappingException.from(parser, "items must be an array");
        }

        List<OrderItem> result = new ArrayList<>();
        long totalUnits = 0;
        Set<String> seenSkus = new HashSet<>();

        JsonToken itemToken;
        while ((itemToken = parser.nextToken()) != JsonToken.END_ARRAY) {
            if (itemToken == null) {
                throw JsonMappingException.from(parser, "unexpected end of items array");
            }
            if (result.size() >= MAX_ITEMS) {
                throw JsonMappingException.from(parser, "too many items");
            }

            OrderItem item = readItem(parser);
            if (!seenSkus.add(item.sku())) {
                throw JsonMappingException.from(parser, "duplicate sku");
            }

            totalUnits = Math.addExact(totalUnits, item.quantity());
            if (totalUnits > MAX_TOTAL_UNITS) {
                throw JsonMappingException.from(parser, "total quantity is too large");
            }
            result.add(item);
        }

        if (result.isEmpty()) {
            throw JsonMappingException.from(parser, "items must not be empty");
        }
        return result;
    }

    private OrderItem readItem(JsonParser parser) throws IOException {
        if (parser.currentToken() != JsonToken.START_OBJECT) {
            throw JsonMappingException.from(parser, "each item must be an object");
        }

        String sku = null;
        Integer quantity = null;
        boolean skuSeen = false;
        boolean quantitySeen = false;

        while (parser.nextToken() != JsonToken.END_OBJECT) {
            JsonToken token = parser.currentToken();
            if (token == null) {
                throw JsonMappingException.from(parser, "unexpected end of item");
            }
            if (token != JsonToken.FIELD_NAME) {
                throw JsonMappingException.from(parser, "expected an item field name");
            }

            String fieldName = parser.currentName();
            JsonToken valueToken = parser.nextToken();
            if (valueToken == null) {
                throw JsonMappingException.from(parser, "missing item field value");
            }

            switch (fieldName) {
                case "sku" -> {
                    if (skuSeen) {
                        throw JsonMappingException.from(parser, "duplicate sku field");
                    }
                    skuSeen = true;
                    sku = readRequiredString(
                        parser, valueToken, "sku", MAX_SKU_LENGTH
                    );
                }
                case "quantity" -> {
                    if (quantitySeen) {
                        throw JsonMappingException.from(parser, "duplicate quantity field");
                    }
                    quantitySeen = true;
                    quantity = readQuantity(parser, valueToken);
                }
                default -> throw JsonMappingException.from(
                    parser, "unknown item property: " + fieldName
                );
            }
        }

        if (!skuSeen) {
            throw JsonMappingException.from(parser, "missing required field: sku");
        }
        if (!quantitySeen) {
            throw JsonMappingException.from(parser, "missing required field: quantity");
        }

        try {
            return new OrderItem(sku, quantity);
        } catch (IllegalArgumentException exception) {
            throw JsonMappingException.from(
                parser, "invalid item: " + exception.getMessage()
            );
        }
    }

    private static String readRequiredString(
            JsonParser parser,
            JsonToken token,
            String fieldName,
            int maxLength) throws IOException {

        if (token == JsonToken.VALUE_NULL) {
            throw JsonMappingException.from(parser, fieldName + " must not be null");
        }
        if (token != JsonToken.VALUE_STRING) {
            throw JsonMappingException.from(parser, fieldName + " must be a string");
        }
        if (parser.getTextLength() > maxLength) {
            throw JsonMappingException.from(parser, fieldName + " is too long");
        }

        String value = parser.getText();
        if (value.isBlank()) {
            throw JsonMappingException.from(parser, fieldName + " must not be blank");
        }
        return value;
    }

    private static int readQuantity(
            JsonParser parser,
            JsonToken token) throws IOException {

        if (token != JsonToken.VALUE_NUMBER_INT) {
            throw JsonMappingException.from(parser, "quantity must be an integer");
        }

        long value = parser.getLongValue();
        if (value < 1 || value > MAX_QUANTITY) {
            throw JsonMappingException.from(parser, "quantity is outside the allowed range");
        }
        return (int) value;
    }
}
```

The deserializer verifies that required fields appear exactly once. It rejects quantity as the string "2" or floating-point 2.0, even though some databinding configurations might support coercion. For command APIs, strict token-type checking prevents clients sending the wrong schema from being accepted.

getTextLength() allows checking the length of a string token before getText(). However, the parser still has to read the token from input; Jackson Core-level limits and request byte limits remain necessary to block oversized data before custom code runs.

### 4.2. Registering the Custom Deserializer

Register via SimpleModule:

```java
SimpleModule module = new SimpleModule("order-input");
module.addDeserializer(OrderCommand.class, new OrderCommandDeserializer());

ObjectMapper mapper = new ObjectMapper()
    .registerModule(module);
```

Then:

```java
OrderCommand command = mapper.readValue(json, OrderCommand.class);
```

The top-level custom deserializer reads each item itself, so there is no need to register a separate deserializer for OrderItem in this example. If you switch to context.readValue(parser, OrderItem.class), register OrderItem's deserializer so Jackson chooses the right implementation.

## 5. Limiting Data in Jackson Core

Checks inside a custom deserializer run only after the parser has read up to the corresponding token. Therefore, limit tokens at the parser layer to block oversized strings, numbers, or deeply nested structures.

Starting from Jackson Core 2.15, you can use StreamReadConstraints to cap several input properties:

```java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNestingDepth(32)
    .maxStringLength(4_096)
    .maxNumberLength(64)
    .build();

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(constraints)
    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

Meaning:

| Limit | Effect |
|---|---|
| maxNestingDepth | Caps the depth of nested objects/arrays. |
| maxStringLength | Caps the length of string tokens. |
| maxNumberLength | Caps the length of numeric representations. |
| STRICT_DUPLICATE_DETECTION | Reports an error when the same field name appears repeatedly in an object. |

These constraints allow the parser to reject out-of-bounds inputs before databinding instantiates objects. Exact API names and capabilities depend on the Jackson Core version; align compatible versions across jackson-core, jackson-databind, and related modules.

StreamReadConstraints does not replace limits on array element counts, map entry counts, objects per batch, or request body size. Those business limits must be checked in the deserializer/service and at the HTTP boundary.

## 6. Limiting Request Body Size at the HTTP Boundary

Parser limits do not equal limiting total bytes a client can send. A request can contain many small tokens while still having a huge total payload.

Enforce limits at the HTTP server or API gateway:

- Maximum request body bytes.
- Read timeout or request timeout.
- Concurrent request limits aligned with system capacity.
- Separate upload limits for endpoints receiving files/binaries.
- Appropriate client rate limits or quotas.

How request limits are configured in Spring Boot depends on endpoint type, servlet container, and framework version. Do not assume StreamReadConstraints.maxStringLength bounds the entire request body. Configure body size at the server/container/gateway using the mechanism your application uses.

For an InputStream, do not read the entire body into a byte[] just to check size if payloads can be large. Rely on server-level limits or a bounded stream to reject once the byte limit is exceeded.

## 7. Limiting Collections Before Memory Allocation

A common mistake is reading an entire array into a list and checking afterward:

```java
List<Item> items = mapper.readValue(
    parser,
    new TypeReference<List<Item>>() {}
);

if (items.size() > MAX_ITEMS) {
    throw new IllegalArgumentException("too many items");
}
```

This check runs too late: Jackson has already created the whole list and every item before hitting the limit. For large payloads, the memory cost has already been incurred.

Instead, read element by element and check before adding:

```java
List<Item> items = new ArrayList<>();

while (parser.nextToken() != JsonToken.END_ARRAY) {
    if (items.size() >= MAX_ITEMS) {
        throw JsonMappingException.from(parser, "too many items");
    }

    Item item = context.readValue(parser, Item.class);
    items.add(item);
}
```

Do not pre-allocate using a size sent by the client if unverified. For example, new ArrayList<>(clientProvidedCount) can request a massive allocation immediately. When optimizing, use a small bounded initial capacity or a dynamically growing structure.

### 7.1. Limiting Total Elements Across Nested Structures

Capping each array at 100 elements can still allow huge object counts if a payload has many nested arrays or many records. An overall budget may be needed:

```java
final class ReadBudget {
    private int remainingItems;

    ReadBudget(int maxItems) {
        this.remainingItems = maxItems;
    }

    void consumeItem(JsonParser parser) throws JsonMappingException {
        if (remainingItems <= 0) {
            throw JsonMappingException.from(parser, "item budget exceeded");
        }
        remainingItems--;
    }
}
```

Before creating each element, call budget.consumeItem(parser). For large object graphs, you can also maintain overall budgets for node count, map entries, or nested objects. The budget should be scoped to a single deserialization/request; never use a static variable or mutable singleton since requests can run concurrently.

## 8. Limiting Strings and Numbers

String length can affect memory, processing time, database indexes, and logs. Limits should be based on the semantics of each field:

| Field | Example Limit | Reason |
|---|---:|---|
| Order ID | 64 characters | Identifier key |
| SKU | 32 characters | Item code |
| Display name | 120 characters | Displayed content |
| Free-text note | 2,000 characters | Long text field |

Do not apply one blanket limit to every string. Usernames, identifiers, descriptive text, and tokens have different rules.

### 8.1. Checking Before Materializing Large Strings

Inside a custom deserializer, while the parser is on VALUE_STRING, you can check getTextLength() before getText():

```java
if (parser.currentToken() != JsonToken.VALUE_STRING) {
    throw JsonMappingException.from(parser, "name must be a string");
}
if (parser.getTextLength() > MAX_NAME_LENGTH) {
    throw JsonMappingException.from(parser, "name is too long");
}

String name = parser.getText();
```

This is an extra field-layer check. The maxStringLength limit in StreamReadConstraints is still necessary so the parser rejects oversized tokens before field logic runs.

### 8.2. Checking Integers and Overflow

Do not convert arbitrary numbers to int without checking range:

```java
if (parser.currentToken() != JsonToken.VALUE_NUMBER_INT) {
    throw JsonMappingException.from(parser, "quantity must be an integer");
}

long value = parser.getLongValue();
if (value < 1 || value > 1_000) {
    throw JsonMappingException.from(parser, "quantity is out of range");
}

int quantity = Math.toIntExact(value);
```

getLongValue() can throw an input/coercion error if the number exceeds long range. Do not catch it and substitute 0 or a default value, as that masks invalid data.

For money or exact decimals, use BigDecimal, enforce precision/scale limits per contract, and do not go through double. When summing total quantities or amounts, use Math.addExact or check for overflow before adding.

## 9. Limiting Depth and Avoiding Unbounded Recursion

Payloads can contain deeply nested objects/arrays:

```json
{
  "a": {
    "b": {
      "c": {
        "d": {
          "value": 1
        }
      }
    }
  }
}
```

For client-controlled structures, extreme depth can exhaust stack, CPU, and memory. StreamReadConstraints.maxNestingDepth lets the parser limit JSON structural depth.

If a custom deserializer invokes itself recursively to read nested nodes, maintain an explicit limit or rely on parser constraints. Never drive recursion depth from an unchecked number sent by the client.

When a schema has business-unbounded nesting, consider:

- Depth limit.
- Total node limit.
- Total string/number token limit.
- Per-collection element limit.
- Document-wide total element limit.

A single isolated limit is insufficient if other dimensions remain unbounded.

## 10. Duplicate Properties and Consistency

JSON may contain repeated property names:

```json
{
  "role": "user",
  "role": "admin"
}
```

If a parser or databinding allows duplicates with last-write-wins semantics, different layers of the system may interpret them differently. This is especially dangerous when a proxy, request signer, validator, and service disagree on which value wins.

Enable strict duplicate detection:

```java
JsonFactory factory = JsonFactory.builder()
    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
    .build();
```

Inside a custom deserializer, you can still maintain seen flags for required fields to report domain-specific error messages. Strict duplicate detection runs at the parser level and catches object-level duplicates; seen flags help deserializer code specify which property may not appear multiple times.

Do not use duplicate fields as a way to overwrite old values in a command. If the contract needs patching or merging, design dedicated fields/operations rather than relying on the order of repeated property names.

## 11. Missing, Null, and Default Must Not Be Conflated

When constructing an object, these three cases differ:

```json
{}
```

```json
{ "note": null }
```

```json
{ "note": "" }
```

- Missing: client did not send the property.
- Explicit null: client sent the property with no value.
- Empty: client sent an empty value.

In a custom deserializer, use a separate seen flag:

```java
boolean noteSeen = false;
String note = null;

// When reading field note:
noteSeen = true;
if (valueToken == JsonToken.VALUE_NULL) {
    note = null;
} else if (valueToken == JsonToken.VALUE_STRING) {
    note = parser.getText();
} else {
    throw JsonMappingException.from(parser, "note must be a string or null");
}
```

After reading:

- If noteSeen is false, keep the default or report an error per contract.
- If noteSeen is true and note is null, handle explicit null.
- If note is an empty string, handle empty per its own rule.

For PATCH commands, missing typically means leave unchanged; explicit null may mean clear the value; an empty string is an explicitly sent value. Collapsing all three to null can accidentally erase data.

## 12. Unknown Fields: Strict or Skip?

A custom deserializer must decide what happens when it encounters a property not in the contract.

### 12.1. Rejecting Unknown Fields

For commands that mutate state, rejecting unknown fields catches misspelled names or version mismatches early:

```java
default -> throw JsonMappingException.from(
    parser, "unknown property: " + fieldName
);
```

Do not put unknown field values into domain objects if the application has no semantics for them.

### 12.2. Skipping Unknown Fields

For consumers reading responses or events that require forward compatibility, you can skip the value:

```java
default -> parser.skipChildren();
```

skipChildren() consumes any nested object/array for the current value, returning the parser cleanly to the parent object boundary. Calling nextToken() once is not enough if the value is a nested structure.

If unknown fields must be retained, you can read the value as JsonNode and store it in an extension map. However, doing so allocates an object tree and increases memory; apply size, field-count, and node-count limits if the payload is untrusted.

### 12.3. Do Not Ignore Renamed Required Fields

Ignore-unknown does not mean every payload succeeds. If a producer renames orderId to id, an older deserializer may skip id and then report orderId missing. That is better than guessing that two fields share the same semantics. Use explicit aliases or version mapping if the contract supports both old and new names.

## 13. Supplemental Bean Validation After Deserialization

Bean Validation can verify constraints on an object after Jackson constructs it:

```java
public record CreateUserRequest(
    @NotBlank
    @Size(max = 80)
    String username,

    @Email
    @Size(max = 254)
    String email,

    @Min(1)
    @Max(150)
    int age
) {}
```

In Spring MVC, @Valid or @Validated can trigger validation for request DTOs depending on method signatures and framework configuration.

Bean Validation is helpful for property constraints and certain class-level constraints. However, validation runs after the object has been constructed; it does not replace request byte limits, parser string-length limits, or pre-allocation collection limits. For huge collections, deserializing everything first before running @Size(max = ...) will already have consumed memory.

They can be combined:

1. Jackson Core constraints to limit tokens and nesting.
2. Custom deserializers to cap collections while reading.
3. Constructors/domain factories to protect invariants across all creation paths.
4. Bean Validation to express constraints and return structured errors at the API layer.

Do not duplicate every rule at all layers unnecessarily. Pick one authoritative place for each invariant, and put only necessary resource-protection or error-translation guards in other layers.

## 14. Do Not Let Validation Leak Data or Bloat Logs

When data is invalid, errors should identify the field and violated condition without dumping the entire input value.

Appropriate messages:

```text
items: too many elements (maximum 100)
orderId: value is too long (maximum 64 characters)
quantity: must be between 1 and 1000
```

Avoid messages containing whole tokens or raw requests. Logging full payloads can expose tokens, personal data, or payment details, while very large payloads can overload logging systems. Log field name, error kind, request correlation ID, and relevant sizes/metadata. If payloads must be archived for investigation, apply separate data-protection, retention, and access-control policies.

## 15. Controlling Object Counts in Batches or Streams

An endpoint may receive an array of multiple orders:

```json
[
  { "orderId": "o-1", "items": [ ... ] },
  { "orderId": "o-2", "items": [ ... ] }
]
```

Limiting items inside each order is not enough. You must also cap the number of orders in the batch and total items across the entire batch.

Streaming root array example:

```java
List<OrderCommand> batch = new ArrayList<>();
long totalItems = 0;
final int maxOrders = 50;
final long maxBatchItems = 2_000;

if (parser.nextToken() != JsonToken.START_ARRAY) {
    throw JsonMappingException.from(parser, "expected an array of orders");
}

while (parser.nextToken() != JsonToken.END_ARRAY) {
    if (batch.size() >= maxOrders) {
        throw JsonMappingException.from(parser, "too many orders in batch");
    }

    OrderCommand order = context.readValue(parser, OrderCommand.class);
    totalItems += order.items().size();
    if (totalItems > maxBatchItems) {
        throw JsonMappingException.from(parser, "batch contains too many items");
    }

    batch.add(order);
}
```

This example caps the order count before deserializing each order. Total items is checked after each order is created; to stop even earlier, pass a per-read ReadBudget into the deserializer so budget is consumed for each item as tokens are read.

Never use static variables to count quotas across requests. Every request or batch must have its own budget to avoid race conditions or cross-request interference.

## 16. Testing Invariants and Limits

Tests should cover valid payloads, boundary payloads, and over-limit payloads.

### 16.1. Valid Payload Creates an Immutable Object

```java
@Test
void readsValidOrder() throws Exception {
    String json = """
        {
          "orderId": "ord-2026-17",
          "items": [
            {"sku": "KEY-01", "quantity": 2},
            {"sku": "MOUSE-02", "quantity": 1}
          ]
        }
        """;

    OrderCommand order = mapper.readValue(json, OrderCommand.class);

    assertEquals("ord-2026-17", order.orderId());
    assertEquals(2, order.items().size());
    assertThrows(
        UnsupportedOperationException.class,
        () -> order.items().add(new OrderItem("PAD-01", 1))
    );
}
```

### 16.2. Missing or Null Required Fields

Test separately:

- Missing orderId.
- orderId is null.
- orderId is empty string or whitespace-only.
- Missing items.
- items is null.
- items is an empty array.

Each case should produce the error matching the contract rather than collapsing into objects with Java defaults.

### 16.3. Testing Element Counts at Boundaries

Test with:

- Exactly 100 items: accepted if all other conditions hold.
- 101 items: rejected before adding the 101st item.
- Very large array: parser stops early when quota is exceeded.
- Batch with maximum orders and exceeding maximum.

### 16.4. Testing String Lengths and Numeric Ranges

Test:

- SKU of exactly 32 characters.
- SKU of 33 characters.
- Order ID of 64 and 65 characters.
- Quantity equal to 1 and 1,000.
- Quantity equal to 0, negative, or 1,001.
- Number outside long range.
- Decimal sent for a field requiring integer.

### 16.5. Testing Parser Constraints

Create a JsonFactory with small test limits and verify:

- String tokens exceeding maxStringLength are rejected.
- Number tokens exceeding maxNumberLength are rejected.
- Objects/arrays exceeding maxNestingDepth are rejected.
- Duplicate properties are rejected when strict duplicate detection is enabled.

These tests should run against the exact Jackson Core version managed in the project.

### 16.6. Testing Invariants When Constructing Objects Directly

Call constructors/factories from Java with invalid data to verify the domain model protects itself:

```java
assertThrows(
    IllegalArgumentException.class,
    () -> new OrderItem("SKU-1", 0)
);

assertThrows(
    IllegalArgumentException.class,
    () -> new OrderCommand("order-1", List.of())
);
```

This test proves invariants do not depend on the object being created through Jackson.

## 17. Common Mistakes

| Symptom | Cause | Solution |
|---|---|---|
| Invalid objects reach services | Only checked JSON syntax | Verify required fields and domain invariants before returning the object. |
| Huge lists spike memory | Deserialized everything before checking size | Count and reject before adding elements past the limit. |
| Massive strings pressure memory | Checked length only after calling getText() | Use parser constraints and check getTextLength() first. |
| Numbers overflow or coerce unexpectedly | Used getIntValue()/coercion unchecked | Check token type, read wider type, and validate range. |
| Null and missing are conflated | Checked only final Java value | Maintain separate seen flags for fields requiring distinction. |
| Duplicate fields overwrite data | Parser did not enable duplicate detection | Enable strict duplicate detection and/or track seen fields. |
| Constructors can create half-valid objects | Validation lived outside domain constructors | Enforce invariants in constructors/factories. |
| Request bodies still too large despite token limits | Confused token limits with whole-request limits | Set body size/time limits at HTTP server or gateway. |
| One request consumes another request's quota | Used static counters/budgets | Create a separate budget per deserialization/request. |
| Logs contain sensitive data | Logged full payload on mapping errors | Log metadata and field errors, not raw bodies by default. |

## 18. Implementation Workflow

1. List object invariants: required fields, ranges, cross-field relationships, and valid states.
2. Put core invariants in constructors or factories so every object creation path is protected.
3. Write a custom deserializer only when you need control over tokens, presence, collections, or complex schemas.
4. Validate root token, field names, token types, missing, explicit null, and duplicates.
5. Limit strings, numbers, collections, batches, and total node counts before allocating beyond thresholds.
6. Configure StreamReadConstraints for nesting, string length, and number length in Jackson Core.
7. Configure request body limits and timeouts at the HTTP server/gateway.
8. Pick a clear unknown-field policy: reject, skip, or capture.
9. Construct domain objects only after required input conditions have been verified.
10. Combine Bean Validation at the API boundary when appropriate, without using it as a substitute for pre-deserialization resource limits.
11. Return errors identifying fields and constraints clearly without logging sensitive raw payloads.
12. Test boundary values, over-limit payloads, duplicates, null/missing, and direct object construction.

Preserving invariants during deserialization requires multiple coordinated layers of defense. Jackson Core constrains token shapes and sizes; custom deserializers control field and collection reading; constructors/factories ensure domain objects remain valid; the HTTP boundary caps overall requests. Putting each rule in its proper layer and rejecting out-of-bounds data before building large objects preserves domain correctness while reducing the risk of excessive resource consumption.
