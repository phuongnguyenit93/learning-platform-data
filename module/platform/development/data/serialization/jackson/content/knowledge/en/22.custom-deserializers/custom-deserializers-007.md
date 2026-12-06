# Creating a Deserializer Contextual to Property or Generic Type

In Jackson, a custom deserializer sometimes needs to know **which property it is being used for** or **what the concrete generic type of the data being read is**. For example, the same `LocalDate` type may be read under two different rules depending on the field; or a `Box<T>` wrapper needs to know whether `T` is `User`, `Order`, or `List<Product>` to deserialize the inner value properly.

If a deserializer is written using only the raw Java type, it lacks enough information to distinguish those contexts. Jackson provides `ContextualDeserializer` to produce a deserializer variant tailored to each property or type being processed. This interface lets you receive `DeserializationContext` and `BeanProperty`, read property annotations/metadata, obtain the parameterized `JavaType`, and look up the deserializer for child types.

An important design principle is that a contextual deserializer should store its specific configuration in an immutable instance returned by `createContextual()`. Never mutate shared state of a deserializer after Jackson caches it, because the same deserializer can be reused across multiple properties and reads.

The examples below use Jackson 2.x with the `com.fasterxml.jackson` package. Code snippets illustrate implementation patterns; use the exact Jackson version managed by your project.

## 1. Why Does a Deserializer Need Context?

A regular deserializer is bound to a Java type. For instance, a `LocalDateDeserializer` reads a string into `LocalDate`. However, the same `LocalDate` type can appear in multiple properties:

```java
public class BookingRequest {
    private LocalDate bookingDate;
    private LocalDate birthDate;
}
```

The two fields may have different rules:

- `bookingDate` accepts only the ISO `yyyy-MM-dd` format.
- `birthDate` may treat an empty string as an unprovided value.

If the deserializer only looks at `LocalDate.class`, it cannot tell whether it is handling `bookingDate` or `birthDate`. Property context supplies the property name, full type, Java member, and associated annotations.

The second scenario is generic types:

```java
public class Box<T> {
    private T value;
}
```

When Jackson encounters `Box<User>`, the deserializer needs to read `value` as `User`. When it encounters `Box<List<Order>>`, it needs to read it as `List<Order>`. At runtime, `Box.class` does not retain `T` due to Java type erasure; the deserializer needs the `JavaType` Jackson builds from the generic declaration on the property or target type.

## 2. What Is `ContextualDeserializer`?

`ContextualDeserializer` is a Jackson Databind interface for deserializers that need to be configured according to their usage context.

```java
public interface ContextualDeserializer {
    JsonDeserializer<?> createContextual(
            DeserializationContext ctxt,
            BeanProperty property) throws JsonMappingException;
}
```

Two primary parameters:

- `DeserializationContext ctxt`: provides configuration and state for the current deserialization, lookup for other deserializers, current contextual type, and error-reporting mechanisms.
- `BeanProperty property`: describes the property being deserialized, including its name, `JavaType`, annotations, and member metadata. This parameter may be `null` when the deserializer is used at the root or is not attached to a specific bean property.

Jackson invokes `createContextual()` to obtain a deserializer adjusted for that context. The method usually returns a new instance containing specific configuration, or returns `this` if no changes are needed.

Overview diagram:

```text
Jackson looks up deserializer for a type
              |
              v
       createContextual(ctxt, property)
              |
       +------+------+
       |             |
       v             v
  Read metadata   Read JavaType
  / annotations   and generic args
       |             |
       +------+------+
              |
              v
   Create configured deserializer
              |
              v
   deserialize(parser, context)
```

`ContextualDeserializer` is not where JSON tokens are read. It prepares the deserializer beforehand; token reading still lives in `deserialize()`.

## 3. Property-Specific Example: Reading `LocalDate` by Annotation

Suppose the application has a rule allowing empty strings to become `null` on certain date fields, while other fields must reject empty strings.

First, create a marker annotation indicating a property may treat blank strings as no value:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.FIELD, ElementType.METHOD, ElementType.PARAMETER})
public @interface BlankAsNull {
}
```

Deserializer:

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.BeanProperty;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonDeserializer;
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.deser.ContextualDeserializer;
import com.fasterxml.jackson.databind.deser.std.StdDeserializer;

import java.io.IOException;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;

public final class FlexibleLocalDateDeserializer
        extends StdDeserializer<LocalDate>
        implements ContextualDeserializer {

    private final boolean blankAsNull;

    public FlexibleLocalDateDeserializer() {
        this(false);
    }

    private FlexibleLocalDateDeserializer(boolean blankAsNull) {
        super(LocalDate.class);
        this.blankAsNull = blankAsNull;
    }

    @Override
    public JsonDeserializer<?> createContextual(
            DeserializationContext ctxt,
            BeanProperty property) throws JsonMappingException {

        boolean allowBlank = property != null
                && property.getAnnotation(BlankAsNull.class) != null;

        return new FlexibleLocalDateDeserializer(allowBlank);
    }

    @Override
    public LocalDate deserialize(JsonParser parser,
                                 DeserializationContext ctxt) throws IOException {
        if (parser.currentToken() != JsonToken.VALUE_STRING) {
            return (LocalDate) ctxt.handleUnexpectedToken(LocalDate.class, parser);
        }

        String text = parser.getText().trim();
        if (text.isEmpty()) {
            if (blankAsNull) {
                return null;
            }
            return ctxt.handleWeirdStringValue(
                    LocalDate.class,
                    text,
                    "Expected an ISO date in yyyy-MM-dd format"
            );
        }

        try {
            return LocalDate.parse(text, DateTimeFormatter.ISO_LOCAL_DATE);
        } catch (DateTimeParseException ex) {
            return ctxt.handleWeirdStringValue(
                    LocalDate.class,
                    text,
                    "Expected an ISO date in yyyy-MM-dd format"
            );
        }
    }
}
```

`createContextual()` inspects the annotation on the property and returns a new instance with the corresponding `blankAsNull` flag. The default instance rejects blank strings; the instance bound to a property with `@BlankAsNull` converts blank strings to `null`.

Attaching the deserializer and annotation:

```java
import com.fasterxml.jackson.databind.annotation.JsonDeserialize;
import java.time.LocalDate;

public class PersonRequest {
    @JsonDeserialize(using = FlexibleLocalDateDeserializer.class)
    private LocalDate bookingDate;

    @BlankAsNull
    @JsonDeserialize(using = FlexibleLocalDateDeserializer.class)
    private LocalDate birthDate;

    // getters and setters
}
```

Input:

```json
{
  "bookingDate": "2026-11-12",
  "birthDate": ""
}
```

`bookingDate` parses into a normal date; `birthDate` is read as `null`. If `bookingDate` is an empty string, the deserializer reports an error according to that field's policy.

This example demonstrates the primary benefit of contextualization: the same Java type and the same deserializer class can receive different configurations per property.

## 4. What Information Does `BeanProperty` Provide?

Inside `createContextual()`, `BeanProperty` is usually the first place to inspect:

```java
String propertyName = property.getName();
JavaType propertyType = property.getType();
Class<?> rawType = propertyType.getRawClass();
BlankAsNull marker = property.getAnnotation(BlankAsNull.class);
```

Useful APIs:

| API | Meaning |
|---|---|
| `getName()` | Property name according to Jackson |
| `getType()` | Full `JavaType` of the property, possibly containing generic arguments |
| `getRawType()` | Raw Java class of the property |
| `getMember()` | Corresponding Java member if present |
| `getAnnotation(A.class)` | Retrieves an annotation on the property/member via Jackson metadata |
| `getContextAnnotation(A.class)` | Retrieves an annotation from the enclosing context of the property, such as the parent class |
| `getWrapperName()` | Wrapper property name if configured |

`property` may be `null`; therefore always check before calling methods on it. If the deserializer is used at the root, there is no field like `bookingDate` to query for annotations.

`getAnnotation()` and `getContextAnnotation()` serve two different scopes. For example, an annotation placed on a field can be obtained via `getAnnotation()`, whereas an annotation placed on the class containing the field can be read via `getContextAnnotation()`.

## 5. Extracting Generic Types from `JavaType`

Jackson uses `JavaType` to carry fuller type information than `Class<?>`. For a property declared as `Box<User>`, `property.getType()` describes both the raw class `Box` and the parameter `User`.

Example:

```java
JavaType type = property.getType();

Class<?> rawClass = type.getRawClass();
JavaType firstArgument = type.containedType(0);
```

For container types, specialized APIs are more readable:

```java
JavaType listType = property.getType();
JavaType elementType = listType.getContentType();

JavaType mapType = property.getType();
JavaType keyType = mapType.getKeyType();
JavaType valueType = mapType.getContentType();
```

Examples show:

| Declared Type | `JavaType` to Retrieve |
|---|---|
| `Box<User>` | `containedType(0)` is `User` |
| `List<User>` | `getContentType()` is `User` |
| `Map<String, Order>` | `getKeyType()` is `String`, `getContentType()` is `Order` |
| `Map<String, List<Order>>` | `getContentType()` is `List<Order>`, inside the list the content type is `Order` |

Do not use `property.getType().getRawClass()` to infer generic arguments. `getRawClass()` only returns `Box.class` or `List.class`; it does not tell you what `T` is.

## 6. Custom Deserializer for a Generic Wrapper `Box<T>`

Suppose the JSON has the form:

```json
{
  "value": {
    "id": 10,
    "name": "An"
  }
}
```

Generic Java class:

```java
import com.fasterxml.jackson.databind.annotation.JsonDeserialize;

@JsonDeserialize(using = BoxDeserializer.class)
public final class Box<T> {
    private final T value;

    public Box(T value) {
        this.value = value;
    }

    public T getValue() {
        return value;
    }
}
```

The deserializer needs to know type `T` to read the `value` property. It extracts the generic argument from the wrapper's `JavaType` and looks up the corresponding deserializer via `DeserializationContext`.

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.BeanProperty;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JavaType;
import com.fasterxml.jackson.databind.JsonDeserializer;
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.deser.ContextualDeserializer;
import com.fasterxml.jackson.databind.deser.std.StdDeserializer;

import java.io.IOException;

public final class BoxDeserializer
        extends StdDeserializer<Box<?>>
        implements ContextualDeserializer {

    private final JavaType valueType;
    private final JsonDeserializer<Object> valueDeserializer;

    public BoxDeserializer() {
        this(null, null);
    }

    @SuppressWarnings("unchecked")
    private BoxDeserializer(JavaType valueType,
                            JsonDeserializer<?> valueDeserializer) {
        super(Box.class);
        this.valueType = valueType;
        this.valueDeserializer = (JsonDeserializer<Object>) valueDeserializer;
    }

    @Override
    public JsonDeserializer<?> createContextual(
            DeserializationContext ctxt,
            BeanProperty property) throws JsonMappingException {

        JavaType wrapperType = property != null
                ? property.getType()
                : ctxt.getContextualType();

        JavaType contentType = wrapperType == null
                ? null
                : wrapperType.containedType(0);

        if (contentType == null) {
            // Raw Box does not supply a generic argument; Object is the fallback.
            contentType = ctxt.constructType(Object.class);
        }

        JsonDeserializer<?> contentDeserializer =
                ctxt.findContextualValueDeserializer(contentType, property);

        return new BoxDeserializer(contentType, contentDeserializer);
    }

    @Override
    public Box<?> deserialize(JsonParser parser,
                              DeserializationContext ctxt) throws IOException {
        if (parser.currentToken() != JsonToken.START_OBJECT) {
            return (Box<?>) ctxt.handleUnexpectedToken(Box.class, parser);
        }

        Object value = null;
        boolean valueWasPresent = false;

        while (parser.nextToken() != JsonToken.END_OBJECT) {
            if (parser.currentToken() == null) {
                return (Box<?>) ctxt.handleUnexpectedToken(Box.class, parser);
            }

            if (parser.currentToken() != JsonToken.FIELD_NAME) {
                return (Box<?>) ctxt.handleUnexpectedToken(Box.class, parser);
            }

            String fieldName = parser.currentName();
            JsonToken valueToken = parser.nextToken();

            if ("value".equals(fieldName)) {
                valueWasPresent = true;
                value = valueToken == JsonToken.VALUE_NULL
                        ? valueDeserializer.getNullValue(ctxt)
                        : valueDeserializer.deserialize(parser, ctxt);
            } else {
                parser.skipChildren();
            }
        }

        // This example defines both missing field and null field as creating Box(null).
        // If the contract needs to distinguish the two cases, check valueWasPresent.
        return new Box<>(value);
    }
}
```

In this code:

1. `createContextual()` retrieves the wrapper type from the property or the current contextual type.
2. `containedType(0)` extracts the `T` parameter.
3. `findContextualValueDeserializer()` finds the deserializer matching `T`, while allowing Jackson to apply contextualization to the child type.
4. `deserialize()` reads the wrapper object, finds the `value` field, and delegates reading the content to `T`'s deserializer.
5. Unknown fields are skipped along with their nested contents using `skipChildren()`.

The `valueWasPresent` flag shows how to distinguish an absent field from a field present with null. The example chooses the same `Box(null)` result for both; if business logic needs to differentiate them, you can throw an error when the field is missing or store an additional flag in the wrapper.

### 6.1. Reading a Wrapper with a Concrete Generic Type

When a property is declared as:

```java
private Box<User> userBox;
```

Jackson supplies `Box<User>` to `createContextual()`. The deserializer obtains `User` as the content type and creates the value deserializer for `User`.

For a root value, supply the full generic type using `TypeReference`:

```java
Box<User> box = mapper.readValue(
        json,
        new TypeReference<Box<User>>() {}
);
```

If only `Box.class` is passed, Java no longer has `User` information at runtime. The deserializer will see only raw `Box` and may have to fall back to `Object`; nested objects will then typically become Jackson's natural map/list structures.

### 6.2. Nested Generics

With:

```java
Box<List<User>> usersBox;
```

`containedType(0)` is `List<User>`, not `User`. When the deserializer is looked up via `findContextualValueDeserializer()`, Jackson continues resolving the generic argument of `List<User>`.

You can read at the root:

```java
Box<List<User>> usersBox = mapper.readValue(
        json,
        new TypeReference<Box<List<User>>>() {}
);
```

The principle is to preserve the entire `JavaType` of `T` and let Jackson handle it recursively. Do not pull out the raw class and cast elements manually unless there is a special requirement.

## 7. Using Contextual Value Deserializers Properly

Inside `createContextual()`, look up deserializers through `DeserializationContext`:

```java
JsonDeserializer<?> valueDeserializer =
        ctxt.findContextualValueDeserializer(valueType, property);
```

This API lets Jackson select the deserializer according to `JavaType` and the current property while applying contextualization to the child type. This is the right approach when a custom deserializer wraps another type and wants to reuse Jackson's full Databind capabilities.

Avoid manually instantiating deserializers with `new SomeDeserializer()` for child types. Doing so can bypass modules, annotations, naming strategies, converters, mix-ins, or custom deserializers registered by the application.

If the child type has polymorphic type metadata, the custom deserializer must preserve and apply the appropriate `TypeDeserializer` to call `deserializeWithType()`. Do not assume a direct `deserialize()` call handles every type discriminator. For generic wrappers with polymorphic subtypes, test that path specifically.

## 8. Using Property Annotations to Select Custom Deserializers

`@JsonDeserialize` allows selecting deserializers at different levels:

| Annotation Attribute | Scope |
|---|---|
| `using` | Deserializer for the property/type itself |
| `contentUsing` | Deserializer for collection/array elements or values inside a matching container |
| `keyUsing` | Deserializer for map keys |
| `as` | Concrete Java type to map instead of declared type in certain cases |
| `contentAs` | Concrete type for container contents |
| `keyAs` | Concrete type for map keys |

For example, a property is `List<LocalDate>` and you only want the custom deserializer applied to each date:

```java
public class ScheduleRequest {
    @JsonDeserialize(contentUsing = FlexibleLocalDateDeserializer.class)
    private List<LocalDate> holidays;

    // getters and setters
}
```

Here, `FlexibleLocalDateDeserializer` is used for each element of `holidays`; it does not replace the deserializer for the entire `List`.

Example with map values:

```java
public class CalendarRequest {
    @JsonDeserialize(contentUsing = FlexibleLocalDateDeserializer.class)
    private Map<String, LocalDate> datesByName;
}
```

If you need custom map keys, use `keyUsing` with an appropriate `KeyDeserializer`. `ContextualDeserializer` handles value deserializers; contextual mechanisms for keys have separate extension points depending on the Jackson version's API.

## 9. Property Context Can Access Annotations on the Enclosing Class

Some policies are placed on the enclosing class rather than individual fields—for instance, a DTO specifying that all dates in a payload use a particular timezone or format. `BeanProperty.getContextAnnotation()` can retrieve annotations from the context class:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface ApiDatePolicy {
    String pattern();
}
```

DTO class:

```java
@ApiDatePolicy(pattern = "dd/MM/uuuu")
public class LegacyDateRequest {
    @JsonDeserialize(using = ContextualDateDeserializer.class)
    private LocalDate createdDate;
}
```

Inside `createContextual()`:

```java
ApiDatePolicy policy = property == null
        ? null
        : property.getContextAnnotation(ApiDatePolicy.class);

String pattern = policy == null
        ? "uuuu-MM-dd"
        : policy.pattern();
```

The deserializer can create a formatter from `pattern` and store it in its own instance. `DateTimeFormatter` is immutable and thread-safe, making it suitable for reuse.

If a policy can be placed at multiple levels (field, getter, class, mix-in), define a clear precedence order. Do not leave a single property receiving two conflicting patterns without a rule.

## 10. Root Deserializers and the `property == null` Case

A custom deserializer can be used directly at the root:

```java
LocalDate date = mapper.readValue("\"2026-11-12\"", LocalDate.class);
```

When there is no specific bean property, `BeanProperty` passed into `createContextual()` can be `null`. Therefore:

- Do not call `property.getName()` before checking for null.
- Do not assume field annotations are present.
- You can use `ctxt.getContextualType()` if you need the current type during contextualization.
- If there is no property metadata, apply a safe default configuration.

For a generic root, the caller must pass `TypeReference<T>` or `JavaType` to preserve generic metadata. `Class<T>` is only sufficient for types without generic arguments.

## 11. Do Not Mutate Shared Deserializer State

Jackson can cache deserializers for reuse. If an instance is used across multiple properties, mutating configuration fields inside `createContextual()` can leak configuration between properties or across requests.

Unsafe design example:

```java
public class BadDeserializer extends StdDeserializer<LocalDate>
        implements ContextualDeserializer {

    private boolean blankAsNull;

    @Override
    public JsonDeserializer<?> createContextual(
            DeserializationContext ctxt,
            BeanProperty property) {
        this.blankAsNull = property != null
                && property.getAnnotation(BlankAsNull.class) != null;
        return this;
    }

    // deserialize() uses blankAsNull
}
```

If this instance is used for two fields with different policies, a later contextualization may overwrite the flag of an earlier one.

Safe design:

```java
@Override
public JsonDeserializer<?> createContextual(
        DeserializationContext ctxt,
        BeanProperty property) {
    boolean allowBlank = property != null
            && property.getAnnotation(BlankAsNull.class) != null;
    return new FlexibleLocalDateDeserializer(allowBlank);
}
```

The returned instance has final state that never changes afterward. The default constructor can hold general configuration; `createContextual()` returns a separate instance per property.

Do not store `JsonParser`, `DeserializationContext`, `BeanProperty`, or request data in deserializer fields for later reads. Those objects belong to a single execution.

## 12. Distinguishing Contextualization from Dependency Resolution

Jackson also has `ResolvableDeserializer`, used for deserializers that need to link or finalize dependencies after creation—for example, a deserializer depending on another deserializer in a recursive structure.

The two mechanisms have different goals:

| Interface | Purpose |
|---|---|
| `ContextualDeserializer` | Adjust the deserializer for a property/type context: annotations, format, generic type, property metadata |
| `ResolvableDeserializer` | Complete resolving deserializer dependencies after instantiation |

A class may need both interfaces in complex cases. However, for most custom deserializers scoped to a property or generic argument, `ContextualDeserializer` is the extension point to use.

Do not use `ResolvableDeserializer` merely to obtain property names or annotations; that information belongs to contextualization.

## 13. Combining a Contextual Deserializer with Module Registration

In addition to `@JsonDeserialize(using = ...)`, a deserializer can be registered by type via `SimpleModule`:

```java
SimpleModule module = new SimpleModule("custom-dates");
module.addDeserializer(LocalDate.class, new FlexibleLocalDateDeserializer());

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(module);
```

When registered globally by type, the deserializer can still implement `ContextualDeserializer` to receive property metadata. However, its default policy must fit every unannotated property. If only a few fields need custom behavior, attaching `@JsonDeserialize` on those properties makes the scope of impact clearer.

If a module registers a global deserializer while a property also declares `using`, verify configuration precedence in the actual application. Avoid creating competing configuration sources without clear rules.

## 14. Handling Nested Generic Types and Containers

When `JavaType` describes a nested structure, pass the full `JavaType` to Jackson instead of dismantling too many layers manually.

Example:

```java
JavaType userListType = mapper.getTypeFactory()
        .constructCollectionType(List.class, User.class);

JavaType boxOfUsersType = mapper.getTypeFactory()
        .constructParametricType(Box.class, userListType);

Box<List<User>> result = mapper.readValue(json, boxOfUsersType);
```

Inside a custom `BoxDeserializer`, `containedType(0)` receives `List<User>`. `findContextualValueDeserializer()` then retrieves the deserializer for the whole list along with element type `User`.

With maps:

```java
JavaType mapType = mapper.getTypeFactory().constructMapType(
        Map.class,
        String.class,
        userListType
);

JavaType boxOfMapType = mapper.getTypeFactory()
        .constructParametricType(Box.class, mapType);
```

`T` here is `Map<String, List<User>>`. The custom wrapper does not need to understand every nesting level; it only needs to pass the full `JavaType` of `T` to Jackson.

## 15. Handling Polymorphic Generic Content

If `T` is a base type with subtypes configured via `@JsonTypeInfo`, a custom wrapper must ensure `T`'s type metadata is also applied. In custom deserializers that invoke a content deserializer directly, you may need to fetch `TypeDeserializer` from configuration and call `deserializeWithType()` for the value.

Conceptual example inside `createContextual()`:

```java
TypeDeserializer typeDeserializer =
        ctxt.getConfig().findTypeDeserializer(contentType);

if (typeDeserializer != null) {
    typeDeserializer = typeDeserializer.forProperty(property);
}
```

Inside `deserialize()`:

```java
Object value = typeDeserializer == null
        ? valueDeserializer.deserialize(parser, ctxt)
        : valueDeserializer.deserializeWithType(parser, ctxt, typeDeserializer);
```

This is only needed when the content type has polymorphic metadata. For concrete types such as `User` without a type discriminator, a regular `deserialize()` call suffices. Check the exact API of your Jackson version and test both valid and invalid subtype IDs.

## 16. Handling Errors with Property Context

A contextual deserializer knows which property is being read, yet it should let Jackson construct mapping errors with paths rather than throwing context-free exceptions.

Commonly used helpers:

- `ctxt.handleUnexpectedToken(...)`: reports a token not matching the expected type.
- `ctxt.handleWeirdStringValue(...)`: reports a string that cannot be converted into the target type.
- `ctxt.reportInputMismatch(...)`: reports input data failing contract requirements with format details.
- `JsonMappingException.from(parser, message)`: creates a mapping error tied to the current parser when needed.

Example:

```java
return ctxt.handleWeirdStringValue(
        LocalDate.class,
        text,
        "Property '%s' must use yyyy-MM-dd",
        property == null ? "<root>" : property.getName()
);
```

Do not include secrets or full sensitive payloads in error messages. Jackson usually appends the property/array-index path as the error propagates through mapping, making it easier to diagnose where invalid data occurred.

## 17. Testing Property-Specific Behavior

With the `BlankAsNull` example, verify that two properties of the same type yield different results:

```java
@Test
void appliesDifferentPolicyPerDateProperty() throws Exception {
    String json = """
            {
              "bookingDate": "2026-11-12",
              "birthDate": ""
            }
            """;

    PersonRequest request = mapper.readValue(json, PersonRequest.class);

    assertEquals(LocalDate.of(2026, 11, 12), request.getBookingDate());
    assertNull(request.getBirthDate());
}
```

Error test:

```java
@Test
void rejectsBlankBookingDate() {
    String json = """
            {
              "bookingDate": "",
              "birthDate": ""
            }
            """;

    assertThrows(JsonMappingException.class,
            () -> mapper.readValue(json, PersonRequest.class));
}
```

Tests must use the mapper with the custom deserializer registered if annotations alone do not instantiate it. Also test properties with annotations on fields, getters, or constructor parameters as used by the model.

## 18. Testing Generic Type Preservation

With `Box<User>`, tests should verify that the inner object is actually `User`:

```java
@Test
void readsBoxWithConcreteGenericType() throws Exception {
    String json = """
            {
              "value": {
                "id": 10,
                "name": "An"
              }
            }
            """;

    Box<User> box = mapper.readValue(
            json,
            new TypeReference<Box<User>>() {}
    );

    assertInstanceOf(User.class, box.getValue());
    assertEquals(10L, box.getValue().getId());
}
```

Nested generic test:

```java
Box<List<User>> box = mapper.readValue(
        json,
        new TypeReference<Box<List<User>>>() {}
);

assertInstanceOf(List.class, box.getValue());
assertInstanceOf(User.class, box.getValue().get(0));
```

If read using only `Box.class`, the test may show `value` becoming a `LinkedHashMap`. This is a sign that the generic type was lost before the custom deserializer received its context.

## 19. Common Mistakes

| Symptom | Possible Cause | Solution |
|---|---|---|
| Same type on two fields cannot have different policies | Deserializer relies only on raw class | Implement `ContextualDeserializer`, read metadata from `BeanProperty` |
| Annotations are not visible | `property` is null or annotation is at another scope | Check for null; use `getAnnotation()`/`getContextAnnotation()` for the right scope |
| `Box<T>` reads as `LinkedHashMap` | Used raw `Box.class` or generic argument was not preserved | Use `TypeReference<Box<User>>` or `JavaType` |
| Child type's deserializer ignores registered modules | Instantiated deserializer manually with `new` | Use `ctxt.findContextualValueDeserializer()` |
| One property's config affects another property | Mutated mutable field on shared deserializer | Return a new immutable instance from `createContextual()` |
| Root deserialization throws NullPointerException | Assumed `BeanProperty` is always non-null | Add handling branch for `property == null` |
| Nested generics lose type info | Used only `getRawClass()` | Preserve and pass full `JavaType` |
| Generic subtype is not recognized | Custom deserializer called `deserialize()` skipping type metadata | Obtain `TypeDeserializer` and call `deserializeWithType()` when needed |
| Missing field and null field are accidentally treated identically | Not tracking whether the field appeared | Use a `seen` flag, validation, or a tri-state representation |

## 20. Workflow for Implementing a Contextual Deserializer

When you need a custom deserializer that depends on property or generic type, follow this sequence:

1. Create a base deserializer with a default constructor so Jackson can instantiate it.
2. Implement `ContextualDeserializer`.
3. In `createContextual()`, handle the `property == null` case.
4. Retrieve annotation/property metadata via `BeanProperty`.
5. Retrieve the full `JavaType` from `property.getType()` or the current contextual type.
6. For generic wrappers, extract `containedType(index)`, `getContentType()`, or `getKeyType()` as appropriate.
7. Look up the child type's deserializer with `ctxt.findContextualValueDeserializer()`.
8. Create and return a new instance holding final configuration without mutating shared state.
9. In `deserialize()`, read tokens and delegate the child value to the contextualized deserializer.
10. Test multiple properties, nested generics, root values, nulls, missing fields, and type errors.

## 21. Takeaways

`ContextualDeserializer` enables Jackson to adapt a custom deserializer to the property or generic type being processed. `BeanProperty` provides name, full type, and annotations; `JavaType` retains generic arguments; `DeserializationContext.findContextualValueDeserializer()` locates child-type deserializers according to application configuration.

Create immutable contextual instances instead of mutating shared deserializer state. Handle `property == null`, preserve full generic metadata, and apply type metadata when child types are polymorphic. This approach lets one deserializer be safely reused across many properties and generic structures while respecting the distinct policy of each context.
