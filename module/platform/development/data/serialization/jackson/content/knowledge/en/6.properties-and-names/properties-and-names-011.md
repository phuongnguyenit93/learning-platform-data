# Determining Precedence When Annotations Appear on Multiple Members

In Jackson Databind, a single JSON property can be described by multiple members of the same Java class: a field, getter, setter, or constructor/factory parameter used to instantiate the object. Together, these members can represent one logical property. If Jackson annotations appear in multiple places, Jackson must combine metadata to decide how to read and write that property.

There is no single rule such as "field always wins" or "getter always wins." Precedence depends on the processing direction:

- When **serializing Java to JSON**, the getter usually takes precedence over the field.
- When **deserializing JSON to Java**, creator parameters (constructor/factory) take precedence over the setter, followed by the field; the getter can be a last-resort fallback under suitable configurations and property types.

This order helps Jackson pick the primary member for each processing direction. Annotations on the remaining members can still be merged as supplementary metadata. Therefore, you must distinguish primary accessor selection from individual annotation rules.

## 1. A Java property can have multiple members

Consider the following class:

```java
public class User {
    private String name;

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

Jackson can recognize `name` from three members:

| Member | Typical Role |
|---|---|
| `name` field | Stores the value in the object |
| `getName()` | Supplies the value during serialization |
| `setName(...)` | Receives the value during deserialization |

Jackson does not necessarily treat these three members as three separate JSON properties. Through introspection, they are normally grouped into one logical property named `name`.

A property can also include a constructor parameter:

```java
public class User {
    private final String name;

    @JsonCreator
    public User(@JsonProperty("name") String name) {
        this.name = name;
    }

    public String getName() {
        return name;
    }
}
```

In this case, the constructor parameter is a creator property used to construct the object during deserialization. The getter can still supply the value for serialization. Jackson must evaluate these members within the same property context to build the right metadata.

## 2. How does Jackson discover and group logical properties?

Before deciding which annotation has precedence, Jackson must discover which members qualify as readable or writable properties.

The high-level process includes:

1. **Introspection:** inspects fields, getters, setters, and constructor/factory creators in the Java type.
2. **Visibility:** determines which members are recognized based on default access rules, `@JsonAutoDetect`, and mapper configuration.
3. **Property naming:** determines logical names from JavaBean conventions or explicit names in `@JsonProperty`.
4. **Grouping:** groups members representing the same logical property.
5. **Annotation merging:** merges annotations from members according to the serialization or deserialization direction.
6. **Property construction:** creates metadata and picks the appropriate accessor/mutator to perform the operation.

Consequently, an annotation can only participate in processing if the member carrying it is recognized by Jackson. `@JsonAutoDetect`, default visibility, `MapperFeature.USE_ANNOTATIONS`, and `AnnotationIntrospector` settings can all affect this process.

For example, if an application disables Jackson annotations, annotations like `@JsonProperty` or `@JsonIgnore` will no longer be processed normally. When encountering unexpected results, check both mapper configuration and whether the property was detected, rather than looking only at annotation placement.

## 3. Precedence order during serialization

Serialization converts a Java object to JSON. Jackson must choose the member providing the property's value. The typical primary accessor order is:

| Priority | Member |
|---:|---|
| 1 | Getter |
| 2 | Field |

Constructor parameters and setters are not primary read accessors during serialization, yet their annotations can still be considered as supplementary metadata when Jackson merges annotations for a logical property.

### 3.1. Getter takes precedence over field

Example where both field and getter have `@JsonProperty`:

```java
public class Account {
    @JsonProperty("field_name")
    private String name;

    @JsonProperty("getter_name")
    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

When Jackson recognizes these two members as the same logical property and both provide the same annotation type with conflicting values, the getter is the prioritized source in the serialization context. However, placing two different JSON names on the same property is confusing configuration and can make property grouping or read/write outcomes unpredictable.

Do not use name conflicts as a technique to control an API. Give a property one consistent JSON name, or intentionally design separate read/write contracts using appropriate annotations.

### 3.2. Field acts as fallback when there is no getter

If a class has no recognized getter, the field can be the member supplying the value during serialization:

```java
public class ApiKey {
    @JsonProperty("key")
    private String value;

    public ApiKey(String value) {
        this.value = value;
    }
}
```

Here, `@JsonProperty` helps Jackson recognize the field and use the JSON name `key`, even when the field is not public under default visibility. Accessibility and member detection still depend on Jackson configuration and the Java modules in use.

## 4. Precedence order during deserialization

Deserialization converts JSON into a Java object. Jackson must choose the member that receives the value or constructs the object. The typical primary mutator/creator order is:

| Priority | Member | Role |
|---:|---|---|
| 1 | Creator parameter | Passes value to the constructor or factory method chosen by Jackson |
| 2 | Setter | Assigns value through the setter method |
| 3 | Field | Assigns directly to an accessible field |
| 4 | Getter | Last-resort option in cases where Jackson permits using a getter as a mutator, typically involving mutable collections/maps |

This order describes primary member selection when accessors represent the same property. Whether Jackson can actually deserialize the property also depends on constructors, visibility, mutability, annotations, and related settings.

### 4.1. Setter takes precedence over field

```java
public class Account {
    @JsonProperty("field_value")
    private String name;

    public String getName() {
        return name;
    }

    @JsonProperty("setter_value")
    public void setName(String name) {
        this.name = name;
    }
}
```

During deserialization, when the setter is the selected mutator, metadata from the setter has higher priority than the field. This example intentionally puts two different names to illustrate a conflict; in application code, keep names consistent between field and setter.

If no setter exists or none is recognized by Jackson, the field can become the mutator. For example, a private field can be used via annotation or configured visibility:

```java
public class Account {
    @JsonProperty("name")
    private String name;
}
```

### 4.2. Creator parameter takes precedence before setter

For immutable classes, Jackson usually receives data through a constructor or factory method. If a property is declared in the creator, the corresponding parameter is a key member for deserialization:

```java
public class Customer {
    private String name;

    @JsonCreator
    public Customer(@JsonProperty("name") String name) {
        this.name = name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getName() {
        return name;
    }
}
```

When instantiating `Customer` from JSON, Jackson can pass the `name` value into the constructor marked `@JsonCreator`. The fact that a setter also exists does not mean the setter is always used instead of the creator parameter. The creator parameter has higher priority in mutator selection for the property.

This is especially important for records and immutable DTOs: constructor parameters or record components can be the primary path to instantiate the object, with no setters available to reassign values afterward.

## 5. Annotations are merged per processing direction

Jackson does not simply select one member and discard all remaining members entirely. For a logical property, annotations can be merged across multiple accessors. The prioritized member acts as the primary source; annotations from other members can supplement metadata when that annotation type is not supplied by the prioritized source.

The primary source order can be summarized as follows:

```text
SERIALIZATION
    getter
      ↓
    field
      ↓
    constructor parameter / setter (supplementary metadata)

DESERIALIZATION
    creator parameter
      ↓
    setter
      ↓
    field
      ↓
    getter (suitable fallback)
```

When the same annotation type appears on multiple members with conflicting values, the higher-priority source in that processing direction usually determines the metadata used. When different annotations appear across members, they can coexist; the final meaning depends on each annotation and the phase in which Jackson consumes the metadata.

Do not generalize the order above into a rule that "every annotation always wins by a single table." Some annotations have special semantics, some apply only to serialization or deserialization, and some are handled by specialized logic rather than simply picking a single value.

## 6. Example of @JsonFormat on field, getter, and setter

`@JsonFormat` is an easy example to observe because date formats can differ between reading and writing. To handle `LocalDate`, you need the `jackson-datatype-jsr310` dependency and a registered `JavaTimeModule`.

```java
public class Booking {
    @JsonFormat(pattern = "yyyy-MM-dd")
    private LocalDate date;

    @JsonFormat(pattern = "dd/MM/yyyy")
    public LocalDate getDate() {
        return date;
    }

    @JsonFormat(pattern = "MM-dd-yyyy")
    public void setDate(LocalDate date) {
        this.date = date;
    }
}
```

For accessors recognized by Jackson as the same `date` property:

- When serializing, the getter is the primary accessor, so the format on the getter takes precedence.
- When deserializing, the setter is the primary mutator, so the format on the setter takes precedence.
- The annotation on the field can supply metadata when the prioritized member for the respective direction does not declare that annotation.

Example illustrating bidirectional reader/writer:

```java
ObjectMapper mapper = new ObjectMapper()
        .registerModule(new JavaTimeModule());

ObjectReader bookingReader = mapper.readerFor(Booking.class);
ObjectWriter bookingWriter = mapper.writerFor(Booking.class);

Booking booking = bookingReader.readValue(
        "{\"date\":\"12-31-2026\"}"
);

String json = bookingWriter.writeValueAsString(booking);
```

In this example, the reader parses the date according to the setter's annotation, and the writer formats the date according to the getter's annotation. This is why annotations should be evaluated per serialization/deserialization direction rather than merely asking "which annotation is closer to the field?"

When bringing this example into a real project, ensure getters/setters share the same property name under Jackson rules and that no naming strategy or mix-in changes property grouping.

## 7. Special annotations: @JsonIgnore and @JsonProperty

`@JsonIgnore` has property-level semantics. When placed on one accessor of a multi-accessor property, it can typically cause the property to be ignored for both reading and writing. Therefore, do not assume placing `@JsonIgnore` on a getter simply hides the getter while the field and setter automatically keep working as before.

If the goal is to allow only one direction, prefer `@JsonProperty(access = ...)` to express the contract clearly:

```java
public class Credential {
    private String password;

    @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
    public String getPassword() {
        return password;
    }

    public void setPassword(String password) {
        this.password = password;
    }
}
```

`WRITE_ONLY` means the property is accepted when deserializing JSON into Java, yet not emitted when serializing Java to JSON. Conversely, `READ_ONLY` means the property is emitted during serialization, yet not accepted to write into the object during deserialization.

If you need to split getter and setter strictly across two directions, Jackson also supports a split-property pattern combining `@JsonIgnore` on one accessor with `@JsonProperty` on the other accessor. However, this approach must be used deliberately and tested in both directions. `JsonProperty.Access` is usually easier to read when the goal is simply specifying read-only or write-only behavior.

## 8. Explicit property names and name conflicts

`@JsonProperty("...")` can define the external JSON name of a property. If a field, getter, setter, or creator parameter represents the same property, keep explicit names consistent:

```java
public class Profile {
    @JsonProperty("display_name")
    private String displayName;

    @JsonProperty("display_name")
    public String getDisplayName() {
        return displayName;
    }

    @JsonProperty("display_name")
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

Do not put `@JsonProperty("field_name")` on the field and `@JsonProperty("getter_name")` on the getter merely to rely on accessor precedence. Different explicit names can alter how Jackson recognizes or splits properties, causing output and input to stop expressing the same contract.

If an API must accept multiple input names yet emit only one canonical name, use `@JsonAlias` for alternative names during deserialization:

```java
public class Profile {
    @JsonProperty("display_name")
    @JsonAlias({"name", "full_name"})
    private String displayName;
}
```

In the example, `display_name` is the canonical property name; `name` and `full_name` are aliases accepted when reading. Aliases do not produce multiple output names during serialization.

## 9. Other factors that can affect the result

Accessor precedence is an important principle, yet the final outcome is also influenced by other configurations:

- **Visibility:** whether the field/getter/setter is detected by Jackson. `@JsonAutoDetect` and visibility checkers can change the set of accessors.
- **Naming strategy:** a Java name like `firstName` can be mapped to `first_name`; this is a naming step, not accessor precedence.
- **Annotation introspector:** a mapper can use Jackson annotations, a custom introspector, or paired introspectors to read metadata.
- **Mix-ins:** annotations from mix-ins can supplement or replace metadata for types the application cannot modify directly.
- **Features and modules:** module configuration, custom serializers/deserializers, and features can affect how annotations are interpreted.
- **Processing direction:** the same property can select a getter when serializing and a setter/creator when deserializing.

Therefore, when actual output differs from expectations, inspect how the property is discovered, what the target type is, which processing direction is running, and which configuration the mapper uses.

## 10. How to design annotations to avoid conflicts

Several principles keep models readable and avoid relying on implicit precedence:

1. Place `@JsonProperty` consistently across accessors of the same property when an explicit JSON name is needed.
2. Place annotations only on the intended member. If an annotation controls only output, prefer the getter or appropriate serialization config; if it controls only input, prefer the setter/creator or appropriate deserialization config.
3. For immutable classes, declare creators clearly and use parameter names matching the JSON contract.
4. For read-only or write-only properties, consider `@JsonProperty(access = READ_ONLY/WRITE_ONLY)` instead of combining confusing annotations.
5. Avoid placing the same annotation type with conflicting values across field, getter, setter, and constructor parameter.
6. When mix-ins or custom introspectors are required, document their purpose and write tests for both serialization and deserialization.

## 11. Verifying results in both directions

When a property has multiple accessors or annotations, a test checking only serialization can miss differing deserialization behavior. Verify both the generated JSON and objects built from JSON.

Example testing property name and date format:

```java
ObjectMapper mapper = new ObjectMapper()
        .registerModule(new JavaTimeModule());

ObjectReader reader = mapper.readerFor(Booking.class);
ObjectWriter writer = mapper.writerFor(Booking.class);

Booking booking = reader.readValue(
        "{\"date\":\"12-31-2026\"}"
);

String output = writer.writeValueAsString(booking);
JsonNode tree = mapper.readTree(output);

assertEquals("31/12/2026", tree.get("date").asText());
```

Tests must reflect the contract the application expects. If a property is designed as write-only, tests must verify input JSON can assign the value and output JSON omits that property. If a JSON name has aliases, tests should confirm aliases are accepted on read while the canonical name is used on write.

When you want to see which property and accessors Jackson selects, enable appropriate logging for introspection or write a small test with concrete input/output JSON. Do not rely on printing the Java object to conclude annotations took effect properly; inspect the actual JSON.

## 12. Key takeaways

When annotations appear on multiple members of the same logical property, Jackson merges metadata and selects the primary accessor per processing direction. Serialization typically prioritizes getters over fields; deserialization typically prioritizes creator parameters, setters, and then fields, with getters as fallback in suitable cases. Annotations on higher-priority accessors usually decide values when the same annotation type conflicts, though individual annotations still have their own rules.

To avoid unpredictable behavior, keep property names consistent across accessors, place annotations in the right usage direction, use `JsonProperty.Access` for read-only/write-only properties, and test both serialization and deserialization. Understanding how Jackson groups properties and picks accessors makes annotation placement deliberate rather than guesswork.
