# Custom Jackson serializers in Spring HATEOAS

Spring HATEOAS uses Jackson to convert representation models into JSON according to a media type such as HAL. Most data fields can be serialized using Jackson's default mechanism. However, sometimes a data type needs a custom JSON format: a monetary value object needs to expose `amount` and `currency`, a status type needs to be represented as a stable code, or a temporal field needs formatting dictated by the API contract.

Jackson allows creating custom serializers for a specific Java type or property. When used alongside Spring HATEOAS, you need to register the serializer on the exact `ObjectMapper` used by the HTTP message converter while keeping the modules that handle `Link`, `RepresentationModel`, `CollectionModel`, and `PagedModel` intact. This lesson explains how to write, register, scope, and test custom serializers without breaking the hypermedia structure.

## 1. What is a custom serializer?

A serializer is a component that converts a Java value into JSON content. Jackson has default serializers for common types like `String`, numbers, booleans, collections, records, and Java beans. When the default format does not fit the API contract, a custom serializer can be supplied.

For example, an application has a value object:

```java
public record Money(BigDecimal amount, Currency currency) {}
```

With the default serializer, the JSON can depend on how Jackson sees the record and its nested types. The API may want a stable, easy-to-understand structure:

```json
{
  "amount": 125000,
  "currency": "VND"
}
```

A custom serializer defines exactly how that structure is written. It is responsible for the `Money` value; other parts of the representation remain handled by Jackson and Spring HATEOAS.

## 2. When should you write a custom serializer?

Only write a custom serializer when simple Jackson configurations cannot satisfy the contract.

| Requirement | Approach to consider first |
| --- | --- |
| Rename a JSON property | `@JsonProperty` or a naming strategy. |
| Omit a property | `@JsonIgnore` or `@JsonInclude`. |
| Format dates/times | `@JsonFormat` and the Java Time module. |
| Serialize a value object into a custom JSON structure | Custom `JsonSerializer`. |
| Choose a serializer for a specific property | `@JsonSerialize(using = ...)`. |
| Apply a serializer for a type application-wide | Jackson `Module` or Spring Boot `@JsonComponent`. |
| Change how HAL links or relations are serialized | Corresponding Spring HATEOAS configuration, do not arbitrarily rewrite `Link` serializers. |

A custom serializer is useful when there is a structured conversion rule, such as `Money` always being emitted as `amount` and `currency`. If you only need renaming or simple formatting, annotations are usually easier to read and require less code.

## 3. Where a custom serializer fits in the hypermedia serialization flow

When a controller returns `EntityModel<OrderView>`, Spring HATEOAS is responsible for serializing the model and links according to the selected media type. Jackson serializes the values inside the payload, including types with registered custom serializers.

```mermaid
flowchart TD
    A[Controller returns EntityModel] --> B[HTTP message converter]
    B --> C[Spring HATEOAS Jackson support]
    C --> D[Serialize payload properties]
    D --> E[Custom serializer for Money]
    C --> F[Serialize _links and relations]
    E --> G[HAL JSON]
    F --> G
```

The custom serializer for `Money` formats the `total` field. Spring HATEOAS's HAL serializer still creates `_links`, `_embedded`, and other hypermedia elements. This is an important boundary: customizing a value inside the payload does not require replacing the serializer for the entire `EntityModel` or `Link`.

## 4. Writing a serializer with JsonSerializer or StdSerializer

Jackson provides `JsonSerializer<T>` as the base class. `StdSerializer<T>` is a more convenient class when you want to declare the data type the serializer handles.

Example serializer for `Money`:

```java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.SerializerProvider;
import com.fasterxml.jackson.databind.ser.std.StdSerializer;

import java.io.IOException;

public class MoneySerializer extends StdSerializer<Money> {

    public MoneySerializer() {
        super(Money.class);
    }

    @Override
    public void serialize(
            Money value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        generator.writeStartObject();
        generator.writeNumberField("amount", value.amount());
        generator.writeStringField(
                "currency",
                value.currency().getCurrencyCode()
        );
        generator.writeEndObject();
    }
}
```

`serialize(...)` receives the Java value, a `JsonGenerator` to write JSON, and a `SerializerProvider` to access other serialization services. Here the serializer writes a JSON object with two fields. `BigDecimal` is written as a JSON number; the currency code is written as an ISO string such as `VND`.

The example assumes `amount` and `currency` are non-null per the invariant of `Money`. If the data type permits nulls, define clearly how nulls are represented and handled rather than letting an error occur when calling `getCurrencyCode()`.

## 5. Registering a serializer with Spring Boot JsonComponent

If the application uses Spring Boot, the serializer can be annotated with `@JsonComponent`. Spring Boot discovers and registers the serializer with the Jackson configuration it manages.

```java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.SerializerProvider;
import org.springframework.boot.jackson.JsonComponent;
import com.fasterxml.jackson.databind.ser.std.StdSerializer;

import java.io.IOException;

@JsonComponent
public class MoneyJsonSerializer extends StdSerializer<Money> {

    public MoneyJsonSerializer() {
        super(Money.class);
    }

    @Override
    public void serialize(
            Money value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        generator.writeStartObject();
        generator.writeNumberField("amount", value.amount());
        generator.writeStringField("currency", value.currency().getCurrencyCode());
        generator.writeEndObject();
    }
}
```

`@JsonComponent` fits when the serializer belongs to a Spring Boot application and should be registered via Boot's Jackson mechanism. Both a serializer and a deserializer can be placed in the same component if the application needs both directions.

Do not register the same serializer via multiple mechanisms simultaneously without a specific reason. Pick one registration mechanism to avoid hard-to-trace configuration.

## 6. Registering a serializer via a Jackson Module

Another option is creating a `SimpleModule` and adding the serializer to the module. This is helpful when grouping multiple related serializers or when avoiding Spring Boot annotations on the serializer class.

```java
import com.fasterxml.jackson.databind.Module;
import com.fasterxml.jackson.databind.module.SimpleModule;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class JacksonConfiguration {

    @Bean
    Module moneyModule() {
        SimpleModule module = new SimpleModule("money-module");
        module.addSerializer(Money.class, new MoneySerializer());
        return module;
    }
}
```

In a standard Spring Boot setup, Jackson `Module` beans are applied to customize the mapper built by Boot. If the application configures a custom HTTP message converter or a dedicated `ObjectMapper` for HAL, ensure the module is registered on the mapper that actually serializes hypermedia responses.

Do not create a standalone `ObjectMapper` inside a service and expect its serializers to automatically affect responses from controllers. HTTP responses are written by the message converter, so the mapper/converter in the HTTP pipeline must be configured properly.

## 7. Applying a serializer to a single property with JsonSerialize

If only one property needs special formatting, `@JsonSerialize` can be used on the field or accessor:

```java
public class OrderView {

    private UUID id;
    private String status;

    @JsonSerialize(using = MoneySerializer.class)
    private Money total;

    // Constructors and getters.
}
```

This scopes the serializer to the `total` property of this model. `Money` properties on other classes continue using the default serializer or a globally registered serializer.

Choose between the annotation and a module based on the desired scope:

- Use `@JsonSerialize` when the rule belongs solely to one property.
- Use a module or `@JsonComponent` when all values of that type need the same format.

Avoid both annotating and globally registering a serializer for the same purpose unless precedence and scope are clearly established. A consistent configuration is easier to test.

## 8. Using a custom serializer inside EntityModel

Suppose the output DTO contains `Money`:

```java
public record OrderView(
        UUID id,
        String status,
        Money total
) {}
```

The assembler wraps the DTO in `EntityModel` and adds a self link:

```java
@Component
class OrderModelAssembler {

    EntityModel<OrderView> toModel(Order order) {
        OrderView view = new OrderView(
                order.getId(),
                order.getStatus().name(),
                order.getTotal()
        );

        return EntityModel.of(
                view,
                linkTo(methodOn(OrderController.class)
                        .one(order.getId())).withSelfRel()
        );
    }
}
```

When the `Money` serializer is registered on the mapper handling the response, the HAL JSON can look like:

```json
{
  "id": "42",
  "status": "PENDING",
  "total": {
    "amount": 125000,
    "currency": "VND"
  },
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  }
}
```

The `total` field is handled by the custom serializer. `_links.self` is still serialized by Spring HATEOAS. This lets you customize the formatting of a value object without losing hypermedia metadata.

## 9. Do not arbitrarily rewrite RepresentationModel or Link serializers

Spring HATEOAS registers dedicated Jackson components to convert `Link`, relations, `EntityModel`, `CollectionModel`, `PagedModel`, and affordances into the media type's structure. If you replace the serializers for these types with custom-written ones without reproducing every HATEOAS rule, responses can lose `_links`, `_embedded`, page metadata, or HAL-FORMS structure.

For example, do not write a custom serializer for `EntityModel<?>` just to change how a `Money` field is displayed. Serialize `Money` independently as shown in previous sections. Likewise, do not manually write `_links` inside a serializer for `OrderView`; links are the responsibility of hypermedia models and Spring HATEOAS.

If the goal is to change how relations are named, how links are rendered, or a specific HAL rule, look for Spring HATEOAS's dedicated configuration such as relation providers, `HalConfiguration`, or affordance models. Custom Jackson serializers should only be used when you need to control the JSON of an actual data type.

## 10. Global serializers can affect multiple media types

A serializer registered for `Money` at the `ObjectMapper` level can affect every response using that mapper, not just HAL. If the same DTO is returned for both `application/json` and `application/hal+json`, the `Money` field may have the same structure in both responses.

This is usually desirable if the `Money` format is a stable part of the data contract. However, if you only want to change presentation in one media type, scope the serializer to the corresponding mapper/converter or use a separate DTO representation for that media type.

When an application has multiple converters or multiple `ObjectMapper` instances, do not assume they all share the same modules. Test each actual content negotiation path and confirm the serializer is present on the mapper handling the response.

## 11. Combining with other Jackson features

Custom serializers can work alongside other Jackson configurations, provided you understand what each feature solves:

- `@JsonProperty` renames properties.
- `@JsonInclude` controls conditions for including properties in JSON.
- `@JsonFormat` formats certain date/time types or supported values.
- `@JsonSerialize` selects a serializer for a type or property.
- Jackson `Module` registers serializers, deserializers, mixins, or extensions.
- `@JsonComponent` is Spring Boot's mechanism for discovering serializers/deserializers.

If a serializer writes an entire object manually, some annotations on inner properties of that object may not apply as expected because the serializer decides the JSON output itself. When you want to reuse the default serializer for a nested value, you can use `SerializerProvider.defaultSerializeValue(...)` instead of handling every data type manually.

Example:

```java
generator.writeStartObject();
generator.writeFieldName("amount");
provider.defaultSerializeValue(value.amount(), generator);
generator.writeStringField("currency", value.currency().getCurrencyCode());
generator.writeEndObject();
```

## 12. Avoiding recursion and bugs in custom serializers

A common bug is invoking the currently executing serializer again for the same value. For example, inside `MoneySerializer`, calling `provider.defaultSerializeValue(value, generator)` looks up the serializer for `Money` again and can cause infinite recursion.

Only serialize child components such as `amount` or `currency`, or delegate to the serializer of a different type. Never call `ObjectMapper.writeValueAsString(value)` on the same object from inside that object's own serializer.

Some safety rules:

- Always write balanced `writeStartObject()`/`writeEndObject()` pairs or valid matching JSON structures.
- Avoid writing duplicate field names unintentionally.
- Handle nulls according to the contract; Jackson normally uses a separate null serializer rather than calling `serialize(...)` for null values.
- Throw `IOException` or an appropriate serialization exception when data cannot be represented.
- Do not perform database queries or network calls inside a serializer.
- Do not store per-request mutable state in a singleton serializer.
- Keep serialization output deterministic so caches and clients behave predictably.

A serializer should only convert existing data to JSON. Business logic, authorization, and data loading should be handled beforehand in the service or assembler.

## 13. Custom serializer vs. custom deserializer

A serializer handles the Java-object-to-JSON direction. A deserializer handles the JSON-to-Java-object direction. The two directions are not automatically symmetric.

For example, the API may serialize `Money` as:

```json
{
  "amount": 125000,
  "currency": "VND"
}
```

However, an input request might use a different DTO, such as `MoneyInput`, or accept a string like `125000 VND`. Do not assume a custom serializer automatically enables Jackson to read the corresponding format.

If you need to receive JSON in a custom structure, write a `JsonDeserializer<Money>` or use an input DTO and convert it in the service. In REST APIs, separating input DTOs from output representations typically helps control writable fields and prevents clients from accidentally updating read-only data.

## 14. Testing a custom serializer in isolation

First, test the serializer with an `ObjectMapper` in a unit test to verify the data type's JSON structure:

```java
@Test
void serializesMoneyAsAmountAndCurrency() throws Exception {
    ObjectMapper mapper = new ObjectMapper();
    SimpleModule module = new SimpleModule();
    module.addSerializer(Money.class, new MoneySerializer());
    mapper.registerModule(module);

    String json = mapper.writeValueAsString(
            new Money(new BigDecimal("125000"), Currency.getInstance("VND"))
    );

    JsonNode node = mapper.readTree(json);
    assertThat(node.path("amount").decimalValue())
            .isEqualByComparingTo("125000");
    assertThat(node.path("currency").asText()).isEqualTo("VND");
}
```

This unit test only verifies the serializer logic. It does not prove that the module is registered in Spring Boot or on the mapper used by the HAL converter.

## 15. Testing a custom serializer through a HAL response

Add integration tests to confirm that both the payload and hypermedia links are still serialized properly:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.total.amount").value(125000))
    .andExpect(jsonPath("$.total.currency").value("VND"))
    .andExpect(jsonPath("$._links.self.href")
            .value(endsWith("/orders/" + orderId)));
```

If the API also supports plain JSON, additionally test `Accept: application/json` to determine whether the global serializer affects that response. If you have HAL collections or `PagedModel`, verify that `_embedded`, `_links`, and `page` still exist after adding the module.

When a test fails:

1. Verify the serializer works in a unit test.
2. Verify the module or `@JsonComponent` is discovered by Spring.
3. Verify the HTTP message converter uses the mapper containing that module.
4. Verify the request selects the right media type.
5. Check that HAL structure and links are not overridden by another serializer.

## 16. Common mistakes

**Writing a serializer when an annotation is sufficient.** Use `@JsonFormat`, `@JsonProperty`, or `@JsonInclude` for simple changes.

**Registering a module on an ObjectMapper not used by the HTTP converter.** Unit tests may pass while real responses remain unchanged. Check the mapper in the HTTP pipeline.

**Replacing the serializer of EntityModel or Link.** This can break HAL structure. Customize data types inside the payload instead of rewriting hypermedia serializers.

**Calling defaultSerializeValue on the object currently being serialized.** That can invoke the same serializer again and cause recursion. Only delegate for child values.

**Assuming a serializer also handles request bodies.** Reading JSON in a custom format requires a deserializer or an appropriate input DTO.

**Not checking impact on other media types.** A globally registered serializer can affect both JSON and HAL. Test every supported representation.

**Putting business logic in a serializer.** Serializers should only format data; loading data and deciding permissions belong to other layers.

**Not testing hypermedia structure after changes.** Verify that `_links`, `_embedded`, and page metadata still serialize accurately.

## 17. Practice exercise and completion criteria

Customize how monetary values are serialized in an order API:

1. Create a `Money` value object with `amount` and `currency`.
2. Write `MoneySerializer extends StdSerializer<Money>` to write a JSON object.
3. Register the serializer via `@JsonComponent` or a Jackson `Module` bean.
4. Use `Money` in `OrderView` and wrap the DTO with `EntityModel`.
5. Return a HAL JSON response with the order's self link.
6. Verify `total` has the `amount` and `currency` structure per the contract.
7. Verify `_links.self` is still serialized by Spring HATEOAS.
8. Test `application/json` if the API supports that media type.
9. Write a deserializer or separate input DTO if the API needs to accept monetary payloads in the corresponding structure.
10. Test nulls, invalid values, and collection or page responses.

You have mastered custom Jackson serializers when you can choose the right customization scope, write a `JsonSerializer` or `StdSerializer`, register it on the mapper actually used by the HTTP converter, keep Spring HATEOAS's hypermedia serializers intact, and test both the JSON payload and HAL structure. This approach formats data according to the API contract without sacrificing representation navigability.

## Official references

- [Jackson Databind – JsonSerializer API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/JsonSerializer.html)
- [Jackson Databind – SimpleModule API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/module/SimpleModule.html)
- [Spring Boot – Customize the Jackson ObjectMapper](https://docs.spring.io/spring-boot/reference/features/json.html)
- [Spring HATEOAS Reference Documentation – HAL](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal)
