# Round-Trip Testing Data Through Mappers While Still Running Constructor Validation

> **Module:** `JAVA_VERSION_JAVA16` · **Chapter:** Record Applications. Records are well-suited for representing DTOs, commands, and value objects because components are populated via constructors, have clear accessors, and provide value-based equality. In real applications, data often passes through several layers: JSON is mapped to a DTO, a mapper converts the DTO to a domain model, and another mapper builds a response or persistence payload. This lesson shows how to round-trip test across those steps while proving that validation inside canonical or compact constructors still executes when mappers and libraries instantiate records.

## Objectives

After this lesson, you will be able to:

- Distinguish mapper round-trips from JSON round-trips.
- Design records with invariants and defensive copies inside their constructors.
- Write mappers converting DTOs to domain records and back.
- Verify round-trips using record `equals()` when semantics match.
- Verify JSON structurally rather than comparing raw JSON strings.
- Confirm constructor validation executes during deserialization and mapping.
- Test missing fields, nulls, type mismatches, out-of-range values, and nested collections.
- Avoid tests that prove serialization succeeds while missing deserialization or mapping bugs.

## 1. What Does Round-Trip Testing Actually Verify?

Round-trip testing sends data through a chain of transformations and checks whether the resulting data retains every piece of information required by the contract. In Java applications using records, at least three paths are common:

1. **Mapper round-trip:** domain record → DTO record → domain record.
2. **JSON round-trip:** record → JSON → record.
3. **Boundary round-trip:** JSON → request DTO → domain command/value object → response DTO → JSON.

These three paths verify different contracts. A mapper might convert cleanly while JSON annotations are wrong; JSON might parse cleanly while a mapper drops a component; serialization might succeed while deserialization fails to invoke the constructor or the constructor rejects the data.

Do not lump everything into a single test. Separating tests by boundary pinpoints exactly which layer corrupted or dropped data.

### 1.1. Records Support Value-Based Equality Checks

Records automatically generate `equals()` and `hashCode()` from their components. This helps verify whether a reconstructed value matches the original:

```java
record Coordinate(int x, int y) {}

Coordinate original = new Coordinate(10, 20);
Coordinate restored = new Coordinate(10, 20);

System.out.println(original.equals(restored)); // true
```

For records with `List`, `Set`, or `Map` components, record equality delegates to collection equality. For other object components, results depend on those objects' `equals()` semantics.

Equality does not guarantee that every object graph is deeply compared by content as desired. For instance, Java arrays use identity equality unless wrapped or compared explicitly. With `BigDecimal`, `equals()` distinguishes scale: `new BigDecimal("2.0")` does not equal `new BigDecimal("2.00")`, even though `compareTo()` returns 0. Tests must align with each type's actual contract.

### 1.2. Not Every Mapper Has a Perfect Inverse

A mapper may omit internal fields, normalize strings, convert currencies, or round numbers. In such cases:

- Domain → DTO → domain may preserve exposed components.
- DTO → domain → DTO may preserve the API contract.
- Two objects are not necessarily `equals()` if one direction intentionally discards or normalizes data.

Before writing assertions, determine which fields must be preserved and which are allowed to change. Never write `assertEquals(original, restored)` mechanically when a mapper intentionally normalizes or drops data.

## 2. Designing Records with Explicit Invariants

Let us use an order-placement example across multiple layers. Each order line has a SKU, quantity, and unit price. The domain record `OrderLine` enforces invariants: non-blank SKU, positive quantity, and unit price greater than 0.

```java
import java.math.BigDecimal;
import java.util.Objects;

public record OrderLine(
        String sku,
        int quantity,
        BigDecimal unitPrice
) {
    public OrderLine {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(unitPrice, "unitPrice");

        sku = sku.strip();

        if (sku.isEmpty()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (unitPrice.signum() <= 0) {
            throw new IllegalArgumentException("unitPrice must be positive");
        }
    }
}
```

The compact constructor runs whenever application code executes `new OrderLine(...)`. It also runs when a record-aware library instantiates the record via its canonical constructor. Thus, it acts as a consistent invariant gate for domain data.

A command containing multiple order lines:

```java
import java.util.List;
import java.util.Objects;

public record PlaceOrderCommand(
        String customerId,
        List<OrderLine> lines
) {
    public PlaceOrderCommand {
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(lines, "lines");

        customerId = customerId.strip();
        lines = List.copyOf(lines);

        if (customerId.isEmpty()) {
            throw new IllegalArgumentException("customerId must not be blank");
        }
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("order must contain at least one line");
        }
    }
}
```

`List.copyOf()` creates an unmodifiable collection and rejects `null` elements. The constructor validates the collection reference, elements, and business rules of the command. If the source list is mutated after creating the command, the internal list structure inside the command remains unaffected.

## 3. DTOs and Mappers at the Boundary

DTOs reflect data received from the API. A DTO can validate input structure, while domain records enforce stricter business invariants.

Example request DTO:

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import java.math.BigDecimal;
import java.util.Objects;

public record CreateOrderLineRequest(
        @JsonProperty("sku") String sku,
        @JsonProperty("quantity") int quantity,
        @JsonProperty("unit_price") BigDecimal unitPrice
) {
    public CreateOrderLineRequest {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(unitPrice, "unitPrice");

        sku = sku.strip();

        if (sku.isEmpty()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}
```

In this example, the DTO validates basic conditions. The positive unit price rule is enforced in `OrderLine`, demonstrating that the mapper must construct domain records through their constructors and never bypass domain invariants.

Order-level request:

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;
import java.util.Objects;

public record CreateOrderRequest(
        @JsonProperty("customer_id") String customerId,
        @JsonProperty("lines") List<CreateOrderLineRequest> lines
) {
    public CreateOrderRequest {
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(lines, "lines");

        customerId = customerId.strip();
        lines = List.copyOf(lines);

        if (customerId.isEmpty()) {
            throw new IllegalArgumentException("customerId must not be blank");
        }
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("lines must not be empty");
        }
    }
}
```

Mapper converting request DTO to domain command and back:

```java
import java.util.Objects;

public final class OrderMapper {
    private OrderMapper() {}

    public static PlaceOrderCommand toCommand(CreateOrderRequest request) {
        Objects.requireNonNull(request, "request");

        var lines = request.lines().stream()
                .map(line -> new OrderLine(
                        line.sku(),
                        line.quantity(),
                        line.unitPrice()
                ))
                .toList();

        return new PlaceOrderCommand(request.customerId(), lines);
    }

    public static CreateOrderRequest toRequest(PlaceOrderCommand command) {
        Objects.requireNonNull(command, "command");

        var lines = command.lines().stream()
                .map(line -> new CreateOrderLineRequest(
                        line.sku(),
                        line.quantity(),
                        line.unitPrice()
                ))
                .toList();

        return new CreateOrderRequest(command.customerId(), lines);
    }
}
```

Key observation: `toCommand()` invokes `new OrderLine(...)` for each line. The mapper does not assign fields directly or use reflection to bypass constructors. If an invalid value slips past the DTO, the `OrderLine` constructor still rejects it.

`Stream.toList()` was introduced in Java 16 and returns an unmodifiable list. `PlaceOrderCommand`'s constructor still makes a defensive copy via `List.copyOf()`, ensuring the command's contract does not depend on the mapper's collection implementation.

## 4. Mapper Round-Trip Testing with JUnit 5

Mapper tests should prove that:

- Every component transfers accurately.
- Nested lines are not dropped.
- The reverse conversion preserves data per contract.
- The mapper constructs objects through validating constructors.

Example test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.math.BigDecimal;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderMapperTest {
    @Test
    void mapsRequestToCommandAndBackWithoutLosingData() {
        CreateOrderRequest request = new CreateOrderRequest(
                "C-100",
                List.of(
                        new CreateOrderLineRequest(
                                "KB-01", 2, new BigDecimal("750000.00")),
                        new CreateOrderLineRequest(
                                "MS-02", 1, new BigDecimal("250000.00"))
                )
        );

        PlaceOrderCommand command = OrderMapper.toCommand(request);
        CreateOrderRequest restored = OrderMapper.toRequest(command);

        assertNotNull(command);
        assertEquals(request, restored);
        assertEquals(2, command.lines().size());
        assertEquals("C-100", command.customerId());
    }
}
```

This test uses record `equals()` to check both top-level components and the nested collection. `BigDecimal` values are created with matching scale so `equals()` comparison behaves appropriately.

If the domain cares only about numerical value and not scale, compare using `compareTo()` or normalize scale in the constructor. Never alter domain semantics solely to make tests pass easily.

### 4.1. Testing the Domain → DTO → Domain Direction

When preserving the command is the goal, test the reverse direction:

This is an additional method inside `OrderMapperTest` above; reuse that class's imports and fixtures.

```java
@Test
void roundTripsDomainCommandThroughRequestDto() {
    PlaceOrderCommand original = new PlaceOrderCommand(
            "C-200",
            List.of(
                    new OrderLine("BOOK-01", 3, new BigDecimal("19.90")),
                    new OrderLine("PEN-02", 5, new BigDecimal("2.50"))
            )
    );

    CreateOrderRequest dto = OrderMapper.toRequest(original);
    PlaceOrderCommand restored = OrderMapper.toCommand(dto);

    assertEquals(original, restored);
}
```

This test proves both mapper directions preserve all data represented by both the command and request DTO. If the DTO omits a domain component, assert only the components intended to survive rather than demanding full-object `equals()`.

### 4.2. Testing Defensive Collection Copying

A mapper might map values accurately initially yet accidentally leave a mutable collection shared. Test both source isolation and immutability:

```java
@Test
void commandKeepsItsOwnUnmodifiableList() {
    OrderLine line = new OrderLine(
            "BOOK-01", 1, new BigDecimal("19.90"));

    var source = new java.util.ArrayList<>(List.of(line));
    PlaceOrderCommand command = new PlaceOrderCommand("C-300", source);

    source.clear();

    assertEquals(1, command.lines().size());
    assertEquals(line, command.lines().get(0));
}
```

You can also verify the accessor rejects modifications:

This is also an additional method inside `OrderMapperTest`.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void commandDoesNotExposeMutableList() {
    PlaceOrderCommand command = new PlaceOrderCommand(
            "C-300",
            List.of(new OrderLine("BOOK-01", 1, new BigDecimal("19.90")))
    );

    assertThrows(
            UnsupportedOperationException.class,
            () -> command.lines().add(
                    new OrderLine("PEN-02", 1, new BigDecimal("2.50")))
    );
}
```

These two tests verify collection structure. `List.copyOf()` does not automatically make mutable elements deeply immutable; if components contain mutable objects, decide whether to convert them into dedicated snapshots.

## 5. JSON Round-Trip Testing with Jackson

Mapper round-trips do not test JSON annotations, naming strategies, or whether the library invokes constructors properly during deserialization. A dedicated test for the JSON path is necessary.

Jackson Databind 2.12 and later support records. Example explicit mapper configuration:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;

JsonMapper mapper = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
        .build();
```

Test serializing and then deserializing:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import java.math.BigDecimal;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderJsonRoundTripTest {
    private final JsonMapper mapper = JsonMapper.builder()
            .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
            .build();

    @Test
    void serializesAndDeserializesNestedRecordComponents() throws Exception {
        CreateOrderRequest original = new CreateOrderRequest(
                "C-100",
                List.of(new CreateOrderLineRequest(
                        "KB-01", 2, new BigDecimal("750000.00")))
        );

        String json = mapper.writeValueAsString(original);
        CreateOrderRequest restored =
                mapper.readValue(json, CreateOrderRequest.class);

        assertEquals(original, restored);
    }
}
```

During deserialization, Jackson creates `CreateOrderRequest` and its child records through their corresponding constructors. Each record's compact constructor runs, keeping validation and defensive copying active.

### 5.1. Do Not Compare Raw JSON Strings When Property Order Is Not Contracted

A test like `assertEquals(expectedJson, actualJson)` can fail due to whitespace or property ordering differences even when both JSON payloads share the exact same structure and values.

If property order is not part of the contract, add a JSON tree assertion in the same test method after creating `json` and `mapper`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.fasterxml.jackson.databind.JsonNode;

JsonNode expected = mapper.readTree("""
        {
          "customer_id": "C-100",
          "lines": [
            {
              "sku": "KB-01",
              "quantity": 2,
              "unit_price": 750000.00
            }
          ]
        }
        """);

JsonNode actual = mapper.readTree(json);

assertEquals(expected, actual);
```

This checks JSON structure, property names, array length, and values. If exact numeric or string formatting is part of the contract, write a dedicated assertion for that field.

## 6. Proving Constructor Validation Is Not Bypassed

A round-trip using only valid inputs does not prove constructor validation is protecting your data. Create invalid inputs and verify they are rejected.

### 6.1. Testing the Constructor Directly

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class OrderLineValidationTest {
    @Test
    void rejectsNonPositiveUnitPrice() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new OrderLine("KB-01", 1, BigDecimal.ZERO)
        );
    }
}
```

This test confirms the invariant on the domain record. However, it does not prove that mappers or JSON libraries actually route through that constructor.

### 6.2. Testing Validation Through the Mapper

In the example above, the DTO checks SKU and quantity, while leaving zero unit price unchecked to demonstrate that the mapper does not bypass domain invariants. When the mapper creates `OrderLine`, the domain constructor must throw:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderMapperValidationTest {
    @Test
    void domainConstructorRejectsInvalidValueDuringMapping() {
        CreateOrderRequest request = new CreateOrderRequest(
                "C-100",
                List.of(new CreateOrderLineRequest(
                        "KB-01", 1, BigDecimal.ZERO))
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> OrderMapper.toCommand(request)
        );
    }
}
```

This test matters: the mapper does more than copy fields—it must build valid domain objects. If someone later replaces the mapper with reflection or an instantiation mechanism that skips constructors, this test catches the regression.

### 6.3. Testing Validation When Deserializing JSON Directly into a Domain Record

If the application deserializes JSON directly into a domain record, test constructor validation along that path:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.json.JsonMapper;
import org.junit.jupiter.api.Test;

class OrderLineJsonValidationTest {
    private final JsonMapper mapper = JsonMapper.builder().build();

    @Test
    void rejectsInvalidDomainValueDuringDeserialization() {
        String json = """
                {
                  "sku": "KB-01",
                  "quantity": 1,
                  "unitPrice": 0
                }
                """;

        JsonMappingException exception = assertThrows(
                JsonMappingException.class,
                () -> mapper.readValue(json, OrderLine.class)
        );

        assertTrue(hasCause(exception, IllegalArgumentException.class));
    }

    private static boolean hasCause(
            Throwable error,
            Class<? extends Throwable> expectedType
    ) {
        for (Throwable current = error; current != null; current = current.getCause()) {
            if (expectedType.isInstance(current)) {
                return true;
            }
        }
        return false;
    }
}
```

Jackson typically wraps constructor exceptions inside a mapping exception. Therefore, the test asserts the outer mapping exception type and checks the cause chain for `IllegalArgumentException`. This avoids coupling the test to exact library error message wording.

In complete test code, declare `mapper` just as in the JSON round-trip test above. If your application framework translates errors into custom exceptions, assert the exception type at the application boundary rather than tying tests to Jackson's internal exceptions.

## 7. Testing Missing Fields, Nulls, and Nested Collections

Incoming JSON may omit properties or explicitly contain `null`. For reference components, both cases can pass `null` into the constructor depending on mapper settings. For primitives, missing fields may become defaults like `0` or `false`.

The test methods below are added to a test class with a `mapper` field. Minimal declaration example:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.json.JsonMapper;
import org.junit.jupiter.api.Test;

class CreateOrderRequestBindingTest {
    private final JsonMapper mapper = JsonMapper.builder().build();
    // Place subsequent test methods before the closing brace of the class.
}
```

For example, `CreateOrderRequest` requires `customerId` and `lines` to be non-null. Test both input forms:

```java
@Test
void rejectsNullRequiredComponent() {
    String json = """
            {
              "customer_id": null,
              "lines": []
            }
            """;

    assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(json, CreateOrderRequest.class)
    );
}
```

Missing property:

```java
@Test
void rejectsMissingRequiredCollection() {
    String json = """
            {
              "customer_id": "C-100"
            }
            """;

    assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(json, CreateOrderRequest.class)
    );
}
```

Collection present with an explicit `null` value:

```java
@Test
void rejectsNullRequiredCollection() {
    String json = """
            {
              "customer_id": "C-100",
              "lines": null
            }
            """;

    assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(json, CreateOrderRequest.class)
    );
}
```

These tests rely on the constructor using `Objects.requireNonNull`. If your API normalizes missing collections to empty lists, adjust the constructor contract and tests accordingly. Never let a library's default behavior silently dictate business semantics.

### 7.1. Testing Missing Primitive Fields

With `int quantity`, missing JSON properties may pass `0` into the constructor. `CreateOrderLineRequest`'s constructor rejects non-positive quantities, so a test verifies that missing fields are caught:

```java
@Test
void rejectsMissingPrimitiveQuantity() {
    String json = """
            {
              "sku": "KB-01",
              "unit_price": 750000
            }
            """;

    assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(json, CreateOrderLineRequest.class)
    );
}
```

If you need to distinguish "quantity omitted" from "quantity is 0", use `Integer` in the input DTO and check for `null` explicitly. Primitives carry only numeric values, not whether a property was present.

### 7.2. Testing Child Collections and Null Elements

`List.copyOf()` rejects `null` elements. When a request contains a `null` element inside `lines`, the constructor must reject it:

```java
@Test
void rejectsNullElementInsideLines() {
    String json = """
            {
              "customer_id": "C-100",
              "lines": [null]
            }
            """;

    assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(json, CreateOrderRequest.class)
    );
}
```

This test differs from testing a `null` collection reference. A list can exist yet contain `null` elements; the record's contract should govern both cases explicitly.

## 8. Organizing Tests for Maintainability

A well-structured test suite separates tests by boundary:

| Test group | Target | What it proves |
|---|---|---|
| Constructor tests | Domain records | Invariants and defensive copying |
| Mapper tests | DTO ↔ domain | Components map accurately without data loss |
| JSON round-trip | Jackson/Gson and DTOs | Property names, serialization, deserialization |
| JSON validation tests | JSON → record | Constructors reject invalid inputs |
| Boundary tests | Full flow | Errors translate into appropriate responses |

Not every test needs to boot an entire Spring context or database. Use unit tests for constructors and mappers; reserve integration tests for verifying real framework configuration, custom modules, dependency injection, or exception translation.

### 8.1. Avoid Tests Over-Coupled to Implementation Details

Avoid:

- Comparing raw JSON strings when whitespace and property order are not contracted.
- Asserting constructor invocation by inspecting internal library reflection.
- Asserting full stack traces or exact exception message strings.
- Using `assertEquals()` on objects whose equality semantics do not match.
- Testing a mapper by calling that same mapper to build the expected value.
- Testing serialization without testing deserialization.
- Testing only valid inputs without testing violated invariants.

Construct expected objects independently, assert critical components, and verify failures at application-declared boundaries.

### 8.2. Verifying Library Versions in the Test Environment

Jackson requires a version with record support and aligned modules. Tests run inside an IDE may resolve a different classpath than the application runtime if dependency management is misaligned.

When upgrading dependencies, re-run round-trip tests against the proper test and runtime classpaths. With Jackson, keep `jackson-databind`, `jackson-core`, `jackson-annotations`, and the Java Time module aligned under the version line managed by your BOM/framework.

If the application uses Gson, write analogous tests using `Gson.fromJson()` and `Gson.toJson()`. For `java.time` types, register adapters with explicit formats; do not assume the library picks your business JSON representation automatically.

## 9. Checklist for Round-Trips and Constructor Validation

Before considering a mapper or DTO record tested, confirm:

1. Have you defined which data must survive the round-trip?
2. Are there separate tests for mappers and JSON serialization/deserialization?
3. Are all nested components and collections covered?
4. Do record constructors check nulls, blanks, value ranges, and defensive copying?
5. Do tests prove the mapper constructs domain records through valid constructors?
6. Are invalid JSON inputs tested, including checking the exception cause chain?
7. Are missing fields, nulls, and primitive defaults tested separately?
8. Do tests avoid depending on property ordering or unstable error strings?
9. Is equality verified appropriately for component types like `BigDecimal`, arrays, and collections?
10. Do tests run with the exact library versions and runtime configuration used by the application?

## 10. Practice Exercises

**Exercise 1 — Mapper round-trip:** Complete `OrderMapper.toCommand()` and `toRequest()`. Build multi-line test data and verify domain → DTO → domain with `assertEquals()`.

**Exercise 2 — Constructor invariants:** Add the rule requiring unit price to be greater than 0 to `OrderLine`. Write a direct constructor test and a mapper test passing a DTO with unit price 0.

**Exercise 3 — JSON round-trip:** Use Jackson to serialize and deserialize `CreateOrderRequest`. Compare both the deserialized record and the JSON tree to verify property names.

**Exercise 4 — Missing and null:** Write tests for missing `customer_id`, `null` `customer_id`, `null` `lines`, a `null` line element, and missing `quantity`. Explain which tests fail in the DTO constructor versus the domain constructor.

**Exercise 5 — Scaled values:** Replace unit prices with `BigDecimal("2.0")` and `BigDecimal("2.00")`. Compare `equals()` with `compareTo()` and decide whether scale is part of the application's contract.

---

**Remember:** Round-trip testing is meaningful only when you specify clearly what data must be preserved. Test mappers, JSON, and application boundaries separately. Valid inputs must reconstruct records with accurate values; invariant-violating inputs must be rejected by constructors whether called directly, through a mapper, or via library deserialization.
