# Mapping Records at the JSON Boundary and Verifying Library Support

> **Module:** `JAVA_VERSION_JAVA16` · **Chapter:** Record Applications. Records are value-based data types standardized in Java 16. When receiving or sending JSON, applications can use records as DTOs to express concise, typed data contracts without setters. However, the JSON library must understand records and be able to invoke the canonical constructor. This lesson shows how to check compatibility, map property names, validate data, and maintain a clean boundary between JSON and the domain model.

## Objectives

After this lesson, you will be able to:

- Explain how JSON libraries instantiate records via components and canonical constructors.
- Verify whether your Jackson or Gson version supports records.
- Map JSON property names that differ from Java component names.
- Handle missing fields, null values, unknown properties, and nested data.
- Enforce invariants in the constructor when data comes from JSON.
- Use records as DTOs at the API boundary and convert to domain types when needed.
- Write serialization/deserialization tests to catch compatibility regressions after dependency upgrades.

## 1. How Do Records Differ from JavaBeans at the JSON Boundary?

A record:

```java
public record CustomerDto(
        String customerId,
        String displayName,
        boolean active
) {}
```

has accessors `customerId()`, `displayName()`, and `active()`. Records do not automatically generate `getCustomerId()`, `getDisplayName()`, or setters. Components are stored in final fields and values are set through the canonical constructor.

Older libraries or frameworks relying strictly on JavaBeans conventions may expect:

- A no-argument constructor.
- Public setters to assign each property.
- Getters prefixed with `get` or `is`.

That model does not match records directly. A record-aware JSON library reads component metadata, matches properties to canonical constructor parameters, and creates an instance via the constructor. Setters are not needed to populate data.

### 1.1. The Canonical Constructor Is the Record Instantiation Point

For the record:

```java
public record CustomerDto(String customerId, String displayName) {}
```

the canonical constructor has a signature matching component order and types:

```java
public CustomerDto(String customerId, String displayName) {
    this.customerId = customerId;
    this.displayName = displayName;
}
```

This is the constructor Java implicitly generates if no explicit constructor is declared. Record-aware JSON libraries can use this constructor to instantiate records from JSON properties.

If the record defines a compact constructor to normalize or validate data, that constructor still executes when the library creates the record. Thus, invariants are never bypassed just because data arrives from JSON.

### 1.2. Do Not Add No-Args Constructors or Setters Just to Satisfy a Library

Records are designed around immutable data and constructors. Do not try to turn a record into a mutable JavaBean by adding setters or using code-generation tricks to mutate components after creation.

If your JSON library does not support records, check whether you can upgrade it or use a dedicated DTO class at the integration boundary. Never use reflection to mutate final fields or rely on undocumented internal library behavior.

## 2. Checking Whether Your JSON Library Supports Records

Support depends on the library version actually loaded at runtime, not just the version written in one build file. Transitive dependencies or framework dependency management can override the final resolved version.

Two widely used Java JSON libraries added record support in these version lines:

| Library | Record support milestone | Usage |
|---|---|---|
| Jackson Databind | Jackson 2.12 and later support records | Uses `ObjectMapper`/`JsonMapper` and canonical constructor |
| Gson | Gson 2.10 and later support records | Uses `Gson`/`GsonBuilder` and record components |

These mark the minimum versions that introduced record support, not a recommendation to adopt old versions for new dependencies. For current applications, choose a maintained release compatible with your Java runtime and framework; keep Jackson modules aligned on the same version line and prefer framework BOM/dependency management.

### 2.1. Checking the Actual Resolved Version

When mapping fails, inspect the dependency graph to see which library version actually resolves. With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

With Maven:

```bash
mvn dependency:tree
```

Look for relevant artifacts such as `jackson-databind`, `jackson-annotations`, `jackson-core`, or `gson`. If your framework manages versions, avoid manually bumping a single Jackson artifact and causing version skew across modules.

A project may compile cleanly yet load a different version at runtime due to transitive dependencies or packaging configuration. Checking runtime dependencies is essential when confirming support.

### 2.2. Do Not Rely Only on Serialization Succeeding

A library might write JSON via accessors yet fail to read JSON back into a record, or handle simple records yet fail on constructor validation, generic collections, or date/time types.

Verify both directions:

1. Create a record and serialize it to JSON.
2. Deserialize the JSON back into a new record.
3. Compare component values after reading.
4. Test missing properties, nulls, unknown properties, and nested data according to the application contract.

## 3. Mapping Records with Jackson

Jackson 2.12 and newer support records out of the box. For simple DTOs, `ObjectMapper` or `JsonMapper` works without setters or no-arg constructors.

Example record:

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public record CustomerJson(
        @JsonProperty("customer_id") String customerId,
        @JsonProperty("display_name") String displayName,
        boolean active
) {}
```

Using `JsonMapper`:

```java
import com.fasterxml.jackson.databind.json.JsonMapper;

JsonMapper mapper = JsonMapper.builder().build();

String json = """
        {
          "customer_id": "C-100",
          "display_name": "Nguyen An",
          "active": true
        }
        """;

CustomerJson customer = mapper.readValue(json, CustomerJson.class);

System.out.println(customer.customerId());  // C-100
System.out.println(customer.displayName()); // Nguyen An
```

Serialization:

```java
String output = mapper.writeValueAsString(customer);
System.out.println(output);
```

`@JsonProperty` maps external property names to Java components. JSON names can use snake_case while Java uses camelCase. Explicit declarations keep the JSON contract stable even if internal component names change.

### 3.1. Mapping Names with a Naming Strategy

If an entire API uses a uniform naming convention, you can configure a naming strategy instead of annotating every component:

```java
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.json.JsonMapper;

JsonMapper mapper = JsonMapper.builder()
        .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
        .build();
```

With this strategy, component `customerId` maps to JSON property `customer_id` using snake_case rules. Pick one consistent naming approach: annotations for special names or a naming strategy across DTOs. When a property is part of an important public contract, explicit annotations help readers immediately see the JSON name.

### 3.2. Unknown Properties

When clients send extra properties not declared in the DTO, behavior depends on `ObjectMapper` configuration and annotations. If the API should ignore unknown properties to let clients evolve independently, declare:

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record CustomerJson(
        String customerId,
        String displayName
) {}
```

Only ignore unknown properties when the API contract allows it. In systems where catching client typos or mismatched schemas is desirable, strict checking surfaces errors earlier. Framework global configurations can alter defaults, so verify your actual mapper's behavior.

### 3.3. Date and Time Types in JSON

`java.time` types such as `LocalDate`, `Instant`, and `OffsetDateTime` are strong choices for record components. With Jackson, register the Java Time module:

```java
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

JsonMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .build();
```

The application needs the `jackson-datatype-jsr310` dependency matching your Jackson version line. Do not rely on reflective serialization of internal date/time fields. Let the dedicated module govern JSON representation.

Example:

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import java.time.LocalDate;

public record BookingJson(
        @JsonProperty("booking_id") String bookingId,
        @JsonProperty("start_date") LocalDate startDate
) {}
```

JSON can use ISO-8601 strings such as `"2026-11-27"` for `LocalDate`. The exact format should be part of the API contract and covered by tests.

## 4. Mapping Records with Gson

Gson 2.10 and later support Java records. Use `Gson` or `GsonBuilder` just as with other data types:

```java
import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.annotations.SerializedName;

public record CustomerJson(
        @SerializedName("customer_id") String customerId,
        @SerializedName("display_name") String displayName,
        boolean active
) {}
```

After declaring the record, create `Gson` and map JSON:

```java
Gson gson = new GsonBuilder().create();

String json = """
        {
          "customer_id": "C-100",
          "display_name": "Nguyen An",
          "active": true
        }
        """;

CustomerJson customer = gson.fromJson(json, CustomerJson.class);
String output = gson.toJson(customer);
```

`@SerializedName` maps JSON names to components. The record still needs no setters. When reading JSON, Gson uses its version's record support mechanism to instantiate the record.

### 4.1. Checking Date and Time Types with Gson

Do not assume every `java.time` type is automatically handled by Gson in your API's expected format. For date/time types, declare an appropriate `TypeAdapter` or `JsonSerializer`/`JsonDeserializer` and register it with `GsonBuilder`.

Example adapter for `LocalDate`:

```java
import com.google.gson.TypeAdapter;
import com.google.gson.stream.JsonReader;
import com.google.gson.stream.JsonWriter;
import java.io.IOException;
import java.time.LocalDate;

public final class LocalDateAdapter extends TypeAdapter<LocalDate> {
    @Override
    public void write(JsonWriter out, LocalDate value) throws IOException {
        if (value == null) {
            out.nullValue();
        } else {
            out.value(value.toString());
        }
    }

    @Override
    public LocalDate read(JsonReader in) throws IOException {
        if (in.peek() == com.google.gson.stream.JsonToken.NULL) {
            in.nextNull();
            return null;
        }
        return LocalDate.parse(in.nextString());
    }
}
```

Registration:

```java
Gson gson = new GsonBuilder()
        .registerTypeAdapter(LocalDate.class, new LocalDateAdapter())
        .create();
```

This adapter uses the default ISO-8601 format of `LocalDate.toString()` and `LocalDate.parse()`. If the API uses a different format, define an explicit formatter and test both valid and invalid inputs. If a component must be non-null, the record's canonical constructor must still perform null checks.

## 5. Preserving Invariants When Instantiating Records from JSON

External JSON input must be treated as untrusted input. Mapping annotations only wire properties to components; they do not automatically guarantee all business rules are met.

A compact constructor is the right place to enforce basic invariants:

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.Objects;

public record CreateCustomerRequest(
        @JsonProperty("display_name") String displayName,
        @JsonProperty("email") String email
) {
    public CreateCustomerRequest {
        Objects.requireNonNull(displayName, "displayName");
        Objects.requireNonNull(email, "email");

        displayName = displayName.strip();
        email = email.strip();

        if (displayName.isEmpty()) {
            throw new IllegalArgumentException("displayName must not be blank");
        }
        if (email.isEmpty() || !email.contains("@")) {
            throw new IllegalArgumentException("email is invalid");
        }
    }
}
```

When Jackson constructs `CreateCustomerRequest` from JSON, the constructor validates data just as when application code calls `new CreateCustomerRequest(...)` directly. This prevents invalid data from entering downstream processing.

The email syntax check in this example is purely illustrative; real applications should validate according to business rules and applicable standards. Do not treat a simple string check as complete email validation.

### 5.1. Missing Fields vs. Explicit Null Fields

For reference-type components, a library may pass `null` either when a property is missing or when JSON explicitly specifies `null`, depending on configuration and adapters. The canonical constructor only sees the value passed in; it cannot tell whether that `null` came from an omitted property or an explicit `null` property.

If both states are invalid, `Objects.requireNonNull` is enough to reject them. If business logic must distinguish:

- Property omitted: use default value or "not provided" state.
- Property explicitly null: clearly mean "clear value" or "provided as empty".
- Property has a concrete value: update with that value.

Use a request DTO with an appropriate state representation, a custom deserializer, or a JSON structure with explicit status fields. Do not collapse all cases into a nullable component when the API needs to distinguish all three states.

For primitive components such as `int` and `boolean`, default values can erase the distinction between an omitted property and an explicit `0`/`false`. When detecting missing fields is required, use wrapper types like `Integer`/`Boolean` in the input DTO and validate before converting to the domain model.

### 5.2. Validation Annotations Do Not Run Automatically Just Because JSON Is Parsed

You can place Bean Validation annotations on record components, such as `@NotBlank` or `@NotNull`, if your application includes a Jakarta Bean Validation provider. However, deserializing with `ObjectMapper` does not automatically invoke the validator.

In Spring or similar frameworks, verify validation configuration at controller/service boundaries. In plain Java code, invoke `Validator` explicitly or validate invariants inside the constructor. Choose one explicit validation path so you never assume annotations were enforced when no provider actually ran.

## 6. Nested Records and Collections in JSON

Records can contain other records or collections of records. Example create-order request:

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

public record OrderRequest(
        @JsonProperty("order_id") String orderId,
        @JsonProperty("lines") List<OrderLineRequest> lines
) {
    public OrderRequest {
        Objects.requireNonNull(orderId, "orderId");
        orderId = orderId.strip();
        if (orderId.isEmpty()) {
            throw new IllegalArgumentException("orderId must not be blank");
        }

        lines = List.copyOf(Objects.requireNonNull(lines, "lines"));
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Order must contain at least one line");
        }
    }

    public record OrderLineRequest(
            @JsonProperty("sku") String sku,
            @JsonProperty("quantity") int quantity,
            @JsonProperty("unit_price") BigDecimal unitPrice
    ) {
        public OrderLineRequest {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(unitPrice, "unitPrice");
            sku = sku.strip();

            if (sku.isEmpty() || quantity <= 0 || unitPrice.signum() < 0) {
                throw new IllegalArgumentException("Invalid order line");
            }
        }
    }
}
```

Corresponding JSON:

```json
{
  "order_id": "ORD-100",
  "lines": [
    {
      "sku": "KB-01",
      "quantity": 2,
      "unit_price": 750000
    },
    {
      "sku": "MS-02",
      "quantity": 1,
      "unit_price": 250000
    }
  ]
}
```

`List.copyOf` creates a list snapshot and rejects `null` elements. Each `OrderLineRequest` also validates its own components. Nesting records keeps the request structure clean without creating mutable classes solely for JSON mapping.

### 6.1. Generic Collections Must Retain Type Information

When reading a single record, pass `CustomerJson.class` directly. When reading a generic collection like `List<CustomerJson>`, the runtime type `List.class` does not preserve the generic element type. Use your library's generic type-token mechanism.

With Jackson:

```java
import com.fasterxml.jackson.core.type.TypeReference;
import java.util.List;

List<CustomerJson> customers = mapper.readValue(
        json,
        new TypeReference<List<CustomerJson>>() {}
);
```

With Gson:

```java
import com.google.gson.reflect.TypeToken;
import java.lang.reflect.Type;
import java.util.List;

Type type = new TypeToken<List<CustomerJson>>() {}.getType();
List<CustomerJson> customers = gson.fromJson(json, type);
```

Do not deserialize to raw `List` and cast each element. Preserving generic type information tells the library which record type to instantiate and keeps code type-safe.

## 7. JSON DTOs and Domain Models Need Not Be the Same Type

Using a record directly as a DTO is convenient when the JSON layout closely matches application data. However, JSON contracts and domain models often evolve at different rates.

For example, JSON receives an amount as a decimal number and API-shaped property names:

```java
import java.math.BigDecimal;

public record PaymentRequest(
        String accountId,
        BigDecimal amount,
        String currency
) {}
```

The domain model can use a dedicated value object:

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
    }
}
```

Converting at the boundary:

```java
import java.util.Currency;

public final class PaymentMapper {
    private PaymentMapper() {}

    public static Money toMoney(PaymentRequest request) {
        return new Money(
                request.amount(),
                Currency.getInstance(request.currency())
        );
    }
}
```

The DTO is responsible for reflecting JSON; the value object is responsible for enforcing domain rules. Separating the two types lets you adjust property names, API structure, or JSON annotations without propagating changes into the domain.

You do not need to split DTOs and domain models for every small record. Split them when public APIs, validation, versioning, or business rules follow independent lifecycles.

## 8. What to Verify When Upgrading Libraries

When upgrading Jackson, Gson, or a framework bundling them, verify the behaviors your application actually relies on:

| Aspect | What to verify |
|---|---|
| Simple records | Serialize and deserialize successfully |
| Property naming | JSON names match annotations or naming strategy |
| Constructor validation | Compact constructor executes and exceptions are handled properly |
| Missing/null properties | Matches required, default, and nullable policies |
| Unknown properties | Rejected or ignored according to contract |
| Nested records | Child records are instantiated properly |
| Collection components | Null collection, null elements, and mutability are controlled |
| Generic collections | Elements are instantiated as the expected record type |
| Date/time types | Module/adapter produces the expected JSON format |
| Runtime dependencies | No conflicting library versions or framework overrides |

A round-trip test can start simply:

```java
CustomerJson original = new CustomerJson(
        "C-100",
        "Nguyen An",
        true
);

String json = mapper.writeValueAsString(original);
CustomerJson restored = mapper.readValue(json, CustomerJson.class);

if (!original.equals(restored)) {
    throw new AssertionError("Record round-trip failed");
}
```

Because records generate `equals()` from components, this comparison works well for DTOs with value-based component equality. For components such as arrays or identity-equality objects, assert according to the intended semantics rather than assuming round-trip always yields `equals()`.

### 8.1. Testing Schema and Invalid Data

In addition to round-trips, include tests for:

- JSON missing a required component.
- JSON sending `null` for a non-nullable component.
- Blank strings or out-of-range values.
- Negative numbers or out-of-bounds values.
- Collections containing `null` elements.
- Unknown properties.
- Malformed date/time strings.
- JSON with invalid nested structures.

These cases verify that the constructor and mapper configuration work together to enforce the data contract.

## 9. Security Considerations at the JSON Boundary

Incoming JSON may come from untrusted clients. Record immutability does not replace size limits, nesting depth limits, validation, and type control.

- Enforce request size and nesting depth limits supported by your framework/parser.
- Deserialize only into DTO types explicitly allowed by the application.
- Avoid enabling unrestricted polymorphic typing on untrusted input; if polymorphism is needed, use an explicit subtype allow-list.
- Validate data before performing side effects such as database writes, fund transfers, or downstream service calls.
- Never expose internal error messages, stack traces, or sensitive data directly in JSON responses.

Annotations or constructor validation are one part of input control, not the sole security boundary.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using a JavaBeans-only library version | Fails to instantiate records or misses properties | Use a version with record support or an intermediate DTO |
| Checking only compile dependencies | Runtime loads a different version | Check runtime dependencies and framework BOM |
| Expecting records to have `getX()` getters | Method references or introspection fail to find them | Use `x()` accessors and a record-aware library |
| Assuming JSON annotations auto-validate data | Invalid data enters the application | Use constructor invariants or invoke Bean Validation explicitly |
| Failing to distinguish missing and null | Loses input state information | Design DTO/decoder with explicit state representation |
| Reading `List.class` for `List<Record>` | Loses generic element type | Use Jackson `TypeReference` or Gson `TypeToken` |
| Using `LocalDate` without module/adapter setup | Mapping errors or unexpected format | Configure Jackson `JavaTimeModule` or Gson `TypeAdapter` |
| Ignoring unknown properties across every API | Masks client field-name typos | Enable ignore-unknown only when the contract permits |
| Using domain records as JSON contracts everywhere | API changes leak into the domain model | Define request/response DTOs and mappers at the boundary |

## 11. Checklist for Integrating Records with JSON

Before exposing a record in an API, check:

1. Does your actual JSON library version support Java records?
2. Are runtime dependencies aligned with the framework's dependency management?
3. Do JSON property names match component names or annotations?
4. Does the canonical constructor enforce required invariants?
5. Are missing, null, default, and unknown-property policies clear?
6. Do collection components have defensive copying and an appropriate null policy?
7. Do generic collections preserve concrete element types?
8. Do date/time types have explicit modules/adapters and formats?
9. Should the JSON DTO be separated from domain value objects?
10. Are there both round-trip tests and invalid-data tests?

## 12. Practice Exercises

**Exercise 1 — Customer DTO:** Create `CustomerJson(customerId, displayName, active)`. Map snake_case properties using Jackson `@JsonProperty` or Gson `@SerializedName`. Serialize and deserialize, then compare components.

**Exercise 2 — Constructor checks:** Create a request record with required components. Test JSON with missing fields, `null`, and blank strings. Determine which errors are caught by the parser versus the canonical constructor.

**Exercise 3 — Nested order:** Create `OrderRequest` containing `List<OrderLineRequest>`. Copy the list in the constructor, validate each line, and test nested JSON.

**Exercise 4 — Generic collection:** Read `List<CustomerJson>` using Jackson `TypeReference` and Gson `TypeToken`. Explain why passing `List.class` alone lacks generic type information.

**Exercise 5 — Domain boundary:** Create `PaymentRequest` as a JSON DTO and `Money` as a value object. Write a mapper converting DTO to domain, ensuring currency and amount are valid before business processing.

---

**Remember:** Records work well as JSON DTOs when your library understands records and instantiates them through the canonical constructor. Verify runtime versions, property names, modules for special types, and missing/null behavior. Enforce invariants in constructors, test both mapping directions, and separate DTOs from domain models when API contracts evolve independently.
