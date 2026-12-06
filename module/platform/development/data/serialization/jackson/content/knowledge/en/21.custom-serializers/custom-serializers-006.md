# Managing Null and Distinguishing It from Regular Value Serializers

In Jackson, serializing a normal Java value and serializing a `null` value follow two separate execution paths. When a property has a value, Jackson looks up the serializer for that data type and calls `JsonSerializer.serialize(...)`. When a property is `null`, Jackson typically uses a null value serializer managed by `SerializerProvider`; the regular serializer for that type is not invoked.

This distinction matters when writing custom serializers. Simply overriding `serialize()` in a `JsonSerializer<String>` does not mean that method will receive null values. To emit JSON null, omit the property entirely, or replace null with a different representation, you must choose the right mechanism.

## 1. JSON null and Java null

JSON has a null value:

~~~json
{
  "name": "An",
  "nickname": null
}
~~~

In Java, the corresponding value is typically represented by `null` on a reference type:

~~~java
public class User {
    private String name;
    private String nickname;

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getNickname() {
        return nickname;
    }

    public void setNickname(String nickname) {
        this.nickname = nickname;
    }
}
~~~

When serializing an object with `nickname == null`, Jackson by default may write:

~~~json
{"name":"An","nickname":null}
~~~

The JSON `null` value is not the string `"null"`:

| JSON | JSON type | Meaning |
|---|---|---|
| `null` | Null | No value |
| `"null"` | String | Four-character string |
| `""` | String | Empty string |
| `0` | Number | Zero |
| `false` | Boolean | False value |

If the API contract requires a real null, you must write a null token using the generator, not the string `"null"`.

## 2. Jackson handles null differently from regular serializers

A regular custom serializer typically looks like:

~~~java
public class UppercaseSerializer extends JsonSerializer<String> {
    @Override
    public void serialize(
            String value,
            JsonGenerator gen,
            SerializerProvider serializers) throws IOException {

        gen.writeString(value.toUpperCase(Locale.ROOT));
    }
}
~~~

For a property with a value like `"An"`, Jackson calls the serializer and writes `"AN"`.

However, when the property is null, Jackson normally does not call `UppercaseSerializer.serialize(null, ...)`. The bean property writer checks for null and branches to a separate null serializer. The default null serializer writes the JSON token `null`.

General flow:

~~~text
Java property
     |
     v
Is the value null?
     |
     +---- Yes ---> Null value serializer
     |                    |
     |                    v
     |                JSON null
     |
     +---- No ----> Data type serializer
                          |
                          v
                     serialize(value)
                          |
                          v
                    Corresponding JSON value
~~~

Consequently, checking `value == null` inside a regular serializer is not a reliable way to manage null properties. To alter the null-handling path, configure a null serializer or decide not to emit the property.

## 3. Default behavior: writing JSON null

Without custom inclusion settings or a custom null serializer, Jackson typically keeps null properties in the output and writes a JSON null token.

~~~java
ObjectMapper mapper = new ObjectMapper();

User user = new User();
user.setName("An");
user.setNickname(null);

String json = mapper.writeValueAsString(user);
~~~

Result:

~~~json
{"name":"An","nickname":null}
~~~

This behavior is appropriate when the API wants to make explicit that the property exists but currently has no value.

Inside a custom serializer, you can explicitly write null for a value the serializer is handling via:

~~~java
gen.writeNull();
~~~

However, this statement only takes effect when the serializer is actually invoked. For a bean property that is already null, Jackson routes through the separate null serializer as explained above.

## 4. Skipping null properties with @JsonInclude

Many APIs prefer not to emit a field when its Java value is null. Use `@JsonInclude(JsonInclude.Include.NON_NULL)`:

~~~java
import com.fasterxml.jackson.annotation.JsonInclude;

public class User {
    private String name;

    @JsonInclude(JsonInclude.Include.NON_NULL)
    private String nickname;

    // Getter/setter
}
~~~

When `nickname == null`, the output becomes:

~~~json
{"name":"An"}
~~~

It can be applied to an entire class:

~~~java
@JsonInclude(JsonInclude.Include.NON_NULL)
public class User {
    private String name;
    private String nickname;

    // Getter/setter
}
~~~

Or configured on the mapper:

~~~java
ObjectMapper mapper = new ObjectMapper();
mapper.setSerializationInclusion(JsonInclude.Include.NON_NULL);
~~~

Mapper configuration applies broadly to types serialized with that mapper. If only one DTO or property needs a different policy, narrower annotations are usually easier to understand.

### 4.1. ALWAYS, NON_NULL, and NON_EMPTY

Commonly used inclusion modes:

| Mode | General meaning |
|---|---|
| `ALWAYS` | Always include the property in output, even if null |
| `NON_NULL` | Omit properties with null values |
| `NON_ABSENT` | Omit null and absent values such as `Optional.empty()` |
| `NON_EMPTY` | Omit null and values considered empty, such as empty strings or empty collections |
| `NON_DEFAULT` | Omit values equal to their defaults according to Jackson rules |

For example:

~~~java
@JsonInclude(JsonInclude.Include.NON_EMPTY)
private List<String> tags;
~~~

If `tags` is null or an empty list, the property can be excluded from output. If the list contains elements, Jackson serializes it normally.

Do not use `NON_EMPTY` just to skip nulls if empty strings or empty collections still carry business meaning. Choose inclusion based on the JSON contract.

### 4.2. Null, empty, and absent are not the same

| Java state | Output with ALWAYS | Output with NON_NULL |
|---|---|---|
| `null` | `"nickname": null` | Property omitted |
| `""` | `"nickname": ""` | `"nickname": ""` |
| `"An"` | `"nickname": "An"` | `"nickname": "An"` |

With `NON_EMPTY`, empty strings are normally omitted as well. By contrast, a property unrecognized by Jackson or annotated with `@JsonIgnore` does not participate in serialization at all. That is distinct from a recognized property whose value happens to be null.

## 5. Writing a custom null serializer for a property

If the contract requires null to be represented by another value, you can attach a null serializer to the property writer through `BeanSerializerModifier`.

For example, when `nickname` is null, write the string `"(unknown)"`, while non-null properties use the standard serializer.

Null serializer:

~~~java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.JsonSerializer;
import com.fasterxml.jackson.databind.SerializerProvider;

import java.io.IOException;

public class UnknownNullSerializer extends JsonSerializer<Object> {
    @Override
    public void serialize(
            Object value,
            JsonGenerator gen,
            SerializerProvider serializers) throws IOException {

        gen.writeString("(unknown)");
    }
}
~~~

Modifier attaching the serializer to the exact property:

~~~java
import com.fasterxml.jackson.databind.BeanDescription;
import com.fasterxml.jackson.databind.SerializationConfig;
import com.fasterxml.jackson.databind.ser.BeanPropertyWriter;
import com.fasterxml.jackson.databind.ser.BeanSerializerModifier;

import java.util.List;

public class UserNullSerializerModifier extends BeanSerializerModifier {
    @Override
    public List<BeanPropertyWriter> changeProperties(
            SerializationConfig config,
            BeanDescription beanDesc,
            List<BeanPropertyWriter> beanProperties) {

        if (beanDesc.getBeanClass() == User.class) {
            for (BeanPropertyWriter writer : beanProperties) {
                if ("nickname".equals(writer.getName())) {
                    writer.assignNullSerializer(
                        new UnknownNullSerializer()
                    );
                }
            }
        }

        return beanProperties;
    }
}
~~~

Register the modifier via a module:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.module.SimpleModule;

SimpleModule module = new SimpleModule();
module.setSerializerModifier(new UserNullSerializerModifier());

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(module);
~~~

When `nickname == null`, the output looks like:

~~~json
{"name":"An","nickname":"(unknown)"}
~~~

Here, the null serializer is invoked through the property writer's null-handling path. It does not replace the serializer for normal `String` values.

This example demonstrates a property-level rule. In large applications, scope modifiers to specific bean classes and property names so you do not accidentally alter null handling on other DTOs.

### 5.1. Why does a null serializer accept Object?

Null has no concrete runtime type. A null serializer typically declares the general type `JsonSerializer<Object>` so it can be used for configured null properties. Its `serialize` method is invoked with a null value in its role as a null serializer.

Do not write logic depending on a specific type of `value` inside a null serializer; its purpose is solely to define how null is emitted.

### 5.2. Do not replace null with a string if the schema expects null

The example above turns null into a JSON string:

~~~json
{"nickname":"(unknown)"}
~~~

This is no longer JSON null. Consumers receive a String and may handle it differently.

If the contract requires a null token, the null serializer should write:

~~~java
gen.writeNull();
~~~

If the contract requires omitting the property completely, use `@JsonInclude(NON_NULL)`. If the contract requires a placeholder, document the placeholder's type and value in the API schema.

## 6. Global null serializers and configuration scope

There are cases where an application wants every null value in a mapper to be serialized under the same policy. Jackson allows customizing the null value serializer at the `SerializerProvider` level or via version-appropriate serializer/module configuration mechanisms.

However, global configuration has a very wide scope:

- It can affect nulls across many unrelated DTOs.
- It can change the JSON types consumers expect.
- It can cause numeric or boolean fields to emit string placeholders that violate the schema.
- It can affect null data inside containers.

Therefore, prefer configuring null serializers on the specific property or DTO that needs them. Only use a global policy when the entire output contract of a mapper agrees on a single null representation.

Whether configured globally or locally, a null serializer remains a distinct component from regular value serializers.

## 7. Nulls in collections and Maps

Distinguish between null for the container property itself and null for elements inside it.

For example:

~~~java
public class Batch {
    private List<String> names;
    private Map<String, String> labels;

    // Getter/setter
}
~~~

An object may contain:

~~~java
Batch batch = new Batch();
batch.setNames(Arrays.asList("An", null, "Bình"));

Map<String, String> labels = new LinkedHashMap<>();
labels.put("primary", "blue");
labels.put("secondary", null);
batch.setLabels(labels);
~~~

Default output can preserve nulls in element or value positions:

~~~json
{
  "names": ["An", null, "Bình"],
  "labels": {
    "primary": "blue",
    "secondary": null
  }
}
~~~

Placing `@JsonInclude(NON_NULL)` alone on the `names` property controls emitting the entire property when the list itself is null. It does not necessarily remove individual null elements inside the list.

To control container contents, `JsonInclude` provides the `content` attribute:

~~~java
@JsonInclude(
    value = JsonInclude.Include.ALWAYS,
    content = JsonInclude.Include.NON_NULL
)
private Map<String, String> labels;
~~~

Content inclusion configuration applies to values inside containers according to supported types. Test separately with `List`, `Map`, and any container types your application uses; policy for a null property and policy for null elements are two different scopes.

### 7.1. Null Map values vs. null Map keys

JSON objects require property names to be strings. A `Map` with a null key cannot be represented as a normal JSON null key.

For example:

~~~java
Map<String, String> values = new HashMap<>();
values.put(null, "value");
~~~

By default, Jackson usually refuses to serialize a null map key because there is no valid JSON field name. The mechanism handling null keys is a null key serializer, separate from a null value serializer.

Distinguish:

- Null Map value: can write JSON `null` in the value position.
- Null Map key: requires a field name; by default typically fails if the key is null.
- Null of the entire Map property: handled by the property's null serializer or inclusion policy.

Do not use a null value serializer to fix a null map key error.

## 8. Null in serialization vs. null in deserialization

Null serializers only control Java object to JSON. When reading JSON into Java, Jackson has separate rules for handling properties with a null token.

Example using `@JsonSetter` and `Nulls`:

~~~java
import com.fasterxml.jackson.annotation.JsonSetter;
import com.fasterxml.jackson.annotation.Nulls;

public class Preferences {
    private String theme = "light";

    @JsonSetter(nulls = Nulls.SKIP)
    public void setTheme(String theme) {
        this.theme = theme;
    }

    public String getTheme() {
        return theme;
    }
}
~~~

With payload:

~~~json
{"theme": null}
~~~

`Nulls.SKIP` instructs Jackson to skip setting the value when the input value is null; the default `"light"` value is preserved.

Some `Nulls` options:

| Setting | Meaning when reading |
|---|---|
| `SET` | Assign null to the property under default rules |
| `SKIP` | Do not invoke assignment when input is null |
| `FAIL` | Reject null |
| `AS_EMPTY` | Use the empty value provided by the deserializer |
| `DEFAULT` | Use Jackson's or the property's default policy |

This is a deserialization policy. It does not determine how a serializer emits null on output.

### 8.1. Missing field vs. field with null

Consider two payloads:

~~~json
{}
~~~

~~~json
{"theme": null}
~~~

The first payload omits the `theme` property; the setter may not be called and the object's default value is retained.

The second payload includes the `theme` property with a null token; Jackson applies the property's null policy, such as `SET`, `SKIP`, or `FAIL`.

During serialization, Jackson only sees the current Java state. If `theme` is null, it applies the null serializer or inclusion policy. It cannot inherently know whether the object was created from a payload missing the key or one with an explicit null key, unless the application tracks that presence information separately.

If business logic needs to distinguish "not sent" from "sent null", you need a data model with explicit presence state, such as a wrapper/patch DTO or an `Optional` convention.

## 9. Primitives and wrapper types

Java primitives cannot hold null:

~~~java
private boolean active;
private int retryCount;
~~~

If unassigned, their default values are `false` and `0`, respectively. Wrapper types can hold null:

~~~java
private Boolean active;
private Integer retryCount;
~~~

When serializing:

- Primitives always have a concrete value, such as `false` or `0`.
- Wrappers can be null and go through the null serializer.
- When using `NON_NULL`, null wrappers can be omitted from output.

This affects the API contract. If you need to distinguish "not provided" from `false` or `0`, wrappers generally express the null state better than primitives. However, wrappers alone are not enough if you must distinguish a missing key from an explicit null key.

## 10. Regular custom serializers are not null serializers

Suppose you want to format currency:

~~~java
public class MoneySerializer extends JsonSerializer<BigDecimal> {
    @Override
    public void serialize(
            BigDecimal value,
            JsonGenerator gen,
            SerializerProvider serializers) throws IOException {

        gen.writeString(value.setScale(2, RoundingMode.HALF_UP).toPlainString());
    }
}
~~~

Attached to a property:

~~~java
@JsonSerialize(using = MoneySerializer.class)
private BigDecimal amount;
~~~

When `amount` has a value, `MoneySerializer` formats it as a JSON string. When `amount` is null, Jackson uses the separate null serializer or omits the property per inclusion rules. `MoneySerializer.serialize()` does not automatically receive null just because it is attached to the property.

If null for `amount` needs special handling, configure a dedicated null serializer via `BeanSerializerModifier` as in section 5, or choose an appropriate inclusion policy.

### 10.1. isEmpty() does not replace a null serializer

A custom serializer can override `isEmpty(...)` to define whether a non-null value is considered empty when `NON_EMPTY` applies.

For instance, a whitespace-only string can be treated as empty under custom rules. However, `isEmpty()` is not an API for deciding how to write a null token; it serves value inclusion and is separate from null serialization.

## 11. Testing null serialization

Test three cases separately: default null writing, omitting null, and custom null serializers.

Example checking output with `JsonNode` instead of comparing field order in strings:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class NullSerializationTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void writesNullByDefault() throws Exception {
        User user = new User();
        user.setName("An");

        JsonNode json = mapper.readTree(
            mapper.writeValueAsString(user)
        );

        assertTrue(json.has("nickname"));
        assertTrue(json.get("nickname").isNull());
    }

    @Test
    void omitsNullWhenNonNullInclusionIsConfigured() throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        mapper.setSerializationInclusion(JsonInclude.Include.NON_NULL);

        User user = new User();
        user.setName("An");

        JsonNode json = mapper.readTree(
            mapper.writeValueAsString(user)
        );

        assertFalse(json.has("nickname"));
    }
}
~~~

When testing a custom null serializer, verify that the output has the exact expected JSON type: a null token, a string placeholder, or an omitted property. Those three outcomes are not equivalent.

Include tests for:

- Null properties at the bean level.
- Null elements inside `List`.
- Null values inside `Map`.
- Null `Map` keys.
- Null properties with `NON_NULL`/`NON_EMPTY` inclusion.
- Custom serializer for real values.
- Custom null serializer for a property.
- Null input and missing-property input on the deserialization side.

## 12. Choosing a null policy per the API contract

| Goal | Appropriate mechanism |
|---|---|
| Keep property and write JSON null | Default null serializer behavior |
| Omit null properties | `@JsonInclude(NON_NULL)` |
| Omit empty strings/empty collections too | `@JsonInclude(NON_EMPTY)` if business-appropriate |
| Write a placeholder instead of null on one property | Dedicated null serializer via `BeanSerializerModifier` |
| Write a placeholder for all nulls | Mapper-wide null serializer policy, only when the contract is uniform |
| Ignore null input on deserialize | `@JsonSetter(nulls = Nulls.SKIP)` |
| Reject null input | `@JsonSetter(nulls = Nulls.FAIL)` or corresponding configuration |
| Keep default value when input is null | `Nulls.SKIP` on the appropriate property |

Do not turn null into the string `"N/A"` across an entire mapper if there are numeric, boolean, or object properties. Doing so changes JSON types and can break consumers.

## 13. Common pitfalls

**Only overriding `serialize()` and expecting it to handle null.** Jackson usually routes through a separate null serializer, so the regular value serializer method is not called for null properties.

**Confusing null with the string `"null"`.** JSON `null` and a JSON string containing `"null"` are two different types.

**Using `NON_EMPTY` instead of `NON_NULL` without considering empty strings.** `NON_EMPTY` can drop empty values that business logic still needs to keep.

**Using `@JsonSetter` to control output.** `JsonSetter` and `Nulls` control deserialization; output uses null serializers and `JsonInclude`.

**Assuming `NON_NULL` strips nulls inside a `List`.** Container property inclusion and content inclusion are two different scopes.

**Using a null value serializer for null Map keys.** Keys must be converted to field names; null key serializers are a separate mechanism.

**Writing a placeholder of the wrong type.** A numeric property whose null serializer writes a string can cause consumers to fail parsing. Agree on the schema first.

**Overly broad global configuration.** Mapper-wide null serializers can change many unrelated DTOs; scope to the necessary properties whenever possible.

## 14. Key takeaways

- Jackson handles null properties through a separate null value serializer; a data type's regular serializer does not automatically receive null.
- The default null serializer writes a JSON null token.
- Use `@JsonInclude(NON_NULL)` to omit null properties; use `NON_EMPTY` when you also want to omit empty values.
- To replace null with a placeholder on a single property, assign a null serializer to `BeanPropertyWriter` via `BeanSerializerModifier`.
- `gen.writeNull()` writes JSON null; `gen.writeString("null")` writes a string.
- Null properties, null collection elements, null Map values, and null Map keys are distinct cases.
- `@JsonSetter(nulls = ...)` controls reading; it does not control serialization.
- Distinguish missing fields, fields with null, empty values, and primitive defaults.
- Test both token types and property presence, not just JSON string comparisons.
