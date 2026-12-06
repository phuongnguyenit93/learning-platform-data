# Distinguishing Absent Elements, Empty Elements, and Null Values

XML can represent missing data, elements with empty content, and null values in distinct ways. These three states are often conflated when an application only looks at Java values after deserialization. That easily causes bugs when updating data, reading messages from external systems, or converting XML into domain objects.

With Jackson XML, XmlMapper converts XML into POJOs through Jackson's databinding mechanism. An absent element typically triggers no setter call; an empty element may be read as an empty string or null depending on the target type and parser configuration; an explicit null value is commonly represented by the `xsi:nil="true"` attribute. Collections, attributes, and creator properties also have their own rules.

To preserve accurate semantics, first define the XML contract: when a field should be ignored, when it should be cleared, when it is an empty string, and when an empty collection differs from a null collection. Then configure XmlMapper, creators/setters, and null policies to match that contract, and test with real XML. Do not infer the XML state solely from a Java null value after deserialization.

## 1. Three States in XML

Suppose a model has a `nickname` property. XML can express three states:

### 1.1. Absent Element

```xml
<customer>
  <id>c-17</id>
</customer>
```

There is no `nickname` element. This is the **missing** state. In a mutable bean, Jackson normally does not invoke the setter for this property; the field keeps its initializer value or Java default value. With creator-based binding, the property may be treated as missing and subject to required/missing creator policies.

### 1.2. Empty Element

```xml
<customer>
  <id>c-17</id>
  <nickname/>
</customer>
```

Or the equivalent notation:

```xml
<customer>
  <id>c-17</id>
  <nickname></nickname>
</customer>
```

The element exists but has no text content. This is an **empty element**. When mapped to `String`, Jackson XML can represent it as an empty string; the `FromXmlParser.Feature.EMPTY_ELEMENT_AS_NULL` feature can change empty-element handling to null. Therefore, choose and test the configuration explicitly.

### 1.3. Explicit Null Value

XML Schema Instance defines the `xsi:nil` attribute to represent a null element:

```xml
<customer xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <id>c-17</id>
  <nickname xsi:nil="true"/>
</customer>
```

The `nickname` element is present, yet marked null. Jackson XML can process this marker via `FromXmlParser.Feature.PROCESS_XSI_NIL`. When enabled, `xsi:nil="true"` is turned into a null value for databinding.

The three XML forms are not synonymous:

| XML | Data Meaning | Desired State |
|---|---|---|
| No `nickname` element | Property not provided | Missing |
| `nickname` element with no content | Property present, empty text | Empty |
| `nickname` element with `xsi:nil="true"` | Property present, marked null | Explicit null |

In an API contract, missing can mean "do not change", empty can mean "set to empty string", and null can mean "clear the value". If the system does not need to distinguish them, they can be normalized under a single policy; however, that should be an intentional decision.

## 2. XmlMapper and Jackson XML

Jackson XML is provided by the `jackson-dataformat-xml` module. XmlMapper is the mapper dedicated to XML processing:

```java
import com.fasterxml.jackson.dataformat.xml.XmlMapper;

XmlMapper mapper = new XmlMapper();
Customer customer = mapper.readValue(xml, Customer.class);
```

Use the same compatible version train for `jackson-core`, `jackson-databind`, `jackson-annotations`, and `jackson-dataformat-xml`. XML features and token details can vary by version, so check the project's actual dependencies.

Models can use XML annotations to name elements, attributes, and wrappers:

```java
@JacksonXmlRootElement(localName = "customer")
public class Customer {
    private String id;
    private String nickname;

    @JacksonXmlProperty(localName = "id")
    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    @JacksonXmlProperty(localName = "nickname")
    public String getNickname() { return nickname; }
    public void setNickname(String nickname) { this.nickname = nickname; }
}
```

Jackson XML uses databinding annotations such as `JsonSetter`, `JsonCreator`, `JsonProperty`, and `JsonInclude` alongside specialized annotations like `JacksonXmlProperty`, `JacksonXmlElementWrapper`, and `JacksonXmlRootElement`.

## 3. Configuring Empty Elements and xsi:nil

Jackson XML provides XML-reading features related to empty elements and null markers. They can be configured explicitly when building the mapper:

```java
XmlMapper mapper = XmlMapper.builder()
    .enable(FromXmlParser.Feature.PROCESS_XSI_NIL)
    .disable(FromXmlParser.Feature.EMPTY_ELEMENT_AS_NULL)
    .build();
```

Meaning of the illustrated configuration:

- `PROCESS_XSI_NIL`: treats `xsi:nil` as a null signal in XML.
- `EMPTY_ELEMENT_AS_NULL`: when enabled, an empty XML element is interpreted as null instead of the parser's default empty value.

In the example above, `EMPTY_ELEMENT_AS_NULL` is disabled to preserve the ability to distinguish text empty elements from `xsi:nil` for `String` properties. If this feature is enabled, empty elements can go through the same null-handling path and erase the difference between empty and null.

Do not rely on library defaults without checking the version and mapper configuration. Write tests for both an empty `nickname` element and a `nickname` element with `xsi:nil` using the exact XmlMapper used by the application.

### 3.1. Example Reading the Three States

```java
XmlMapper mapper = XmlMapper.builder()
    .enable(FromXmlParser.Feature.PROCESS_XSI_NIL)
    .disable(FromXmlParser.Feature.EMPTY_ELEMENT_AS_NULL)
    .build();

Customer missing = mapper.readValue(
    "<customer><id>c-17</id></customer>",
    Customer.class
);

Customer empty = mapper.readValue(
    "<customer><id>c-17</id><nickname/></customer>",
    Customer.class
);

Customer nil = mapper.readValue(
    """
    <customer xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
      <id>c-17</id>
      <nickname xsi:nil="true"/>
    </customer>
    """,
    Customer.class
);
```

If `nickname` is a mutable field initialized to null, the values after binding can typically be:

| Input | Observable `nickname` Value |
|---|---|
| Missing | Keeps existing initial value; in the example, null |
| Empty element | Empty string |
| `xsi:nil="true"` | null |

Both missing and null yield Java `null` if the field was initially null. To tell them apart, track presence separately rather than only checking the getter after deserialization.

### 3.2. Explicit Null Requires the Correct Namespace

The standard null marker uses the XML Schema Instance namespace:

```xml
xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
```

Then use `xsi:nil="true"` on the element. The `xsi` prefix is only a conventional prefix name; the namespace URI defines the meaning. Another prefix may be used if mapped to the right URI, though keeping `xsi` makes XML readable and consistent.

`xsi:nil="false"` does not represent null. XML Schema booleans also allow lexical forms `1` and `0`, but to avoid discrepancies between producers and consumers, standardize on `true` and `false`.

## 4. An Empty Element Is Not the Same as a Whitespace-Only Element

The following two elements have different content:

```xml
<nickname/>
<nickname> </nickname>
```

The first element has no text. The second contains a space character. For `String`, the parser can preserve that space. Do not automatically treat whitespace-only as empty if the XML contract does not specify trimming.

Cases:

```xml
<nickname></nickname>
<nickname>   </nickname>
<nickname> An </nickname>
```

All require explicit policies:

- Empty text: may be an empty string.
- Whitespace-only: may be preserved, trimmed, or rejected.
- Text with leading/trailing whitespace: may be preserved or normalized per contract.

If trimming is needed, perform it explicitly in a creator/factory or validation step. Do not enable global processing that mutates every `String`'s content, because some fields might be passwords, symbolic codes, or text content where whitespace is significant.

## 5. Missing Elements in Mutable Beans

For a bean with a default constructor and setters, Jackson typically instantiates the object first and then assigns properties present in the XML. Absent properties are not assigned:

```java
public class Customer {
    private String nickname = "Guest";

    public String getNickname() {
        return nickname;
    }

    public void setNickname(String nickname) {
        this.nickname = nickname;
    }
}
```

If the XML has no `nickname`, the field can keep `"Guest"`. If the XML has `xsi:nil="true"` and the parser converts it to null, the setter may receive null and replace the default value.

You can use `JsonSetter(nulls = Nulls.SKIP)` to ignore explicit nulls:

```java
public class Customer {
    private String nickname = "Guest";

    @JsonSetter(value = "nickname", nulls = Nulls.SKIP)
    public void setNickname(String nickname) {
        this.nickname = nickname;
    }
}
```

With appropriate configuration, when XML has `xsi:nil="true"`, Jackson skips setting null and the initial value remains `"Guest"`. Missing also does not invoke the setter, so both cases can preserve the default. If business logic needs to distinguish them, presence must be tracked separately.

Key null policies:

| Nulls | Behavior When Parser Provides Null |
|---|---|
| SET | Assigns null |
| SKIP | Does not assign the property |
| FAIL | Raises an error |
| AS_EMPTY | Uses the empty value provided by the target type's deserializer |
| DEFAULT | Uses the default policy |

`Nulls` applies to explicit nulls received by Jackson. If `EMPTY_ELEMENT_AS_NULL` is enabled, empty elements may also become null and go through the null policy. Therefore, empty-element configuration and null policy must be evaluated together.

## 6. Missing Elements in Creator-Based Binding

With a constructor or static factory using `JsonCreator`, Jackson collects creator properties and then invokes the creator. A missing property differs from an explicit null:

```java
public final class CustomerName {
    private final String value;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public CustomerName(
            @JsonProperty(value = "value", required = true) String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("value is required");
        }
        this.value = value;
    }

    public String getValue() {
        return value;
    }
}
```

Features can be enabled to reject missing or null creator properties:

```java
XmlMapper mapper = XmlMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES)
    .enable(DeserializationFeature.FAIL_ON_NULL_CREATOR_PROPERTIES)
    .build();
```

- `FAIL_ON_MISSING_CREATOR_PROPERTIES` rejects properties absent from XML.
- `FAIL_ON_NULL_CREATOR_PROPERTIES` rejects creator properties receiving null, such as from `xsi:nil`.

This is mapper-scoped configuration and can affect every creator DTO. If only a few properties need to be required, validate inside the creator or use dedicated configuration for the corresponding boundary.

`JsonProperty(required = true)` primarily carries metadata meaning for creator properties; do not treat it as general validation for every mutable field or setter. With XML, test both absent elements and elements with `xsi:nil`.

## 7. Attributes Also Have Missing and Empty States

An XML attribute is not a child element:

```xml
<customer code="C-17"/>
```

It can be mapped with `JacksonXmlProperty(isAttribute = true)`:

```java
public class Customer {
    private String code;

    @JacksonXmlProperty(isAttribute = true, localName = "code")
    public String getCode() {
        return code;
    }

    public void setCode(String code) {
        this.code = code;
    }
}
```

An attribute can be missing:

```xml
<customer/>
```

Or present yet empty:

```xml
<customer code=""/>
```

These are two different states in XML. Attributes have no `xsi:nil` syntax equivalent to elements; `xsi:nil` is an attribute controlling the nullability of an element. If representing null is needed for an attribute-style value, define a different contract, such as omitting the attribute and using separate metadata or turning that value into a nillable child element.

With mutable beans, a missing attribute usually leaves the default; an empty attribute can assign an empty string. If empty attributes should be rejected, check in the setter/creator or via Bean Validation.

## 8. Collections: Missing Wrapper, Empty Wrapper, and Nil Wrapper

Collections are where the difference between missing, empty, and null is especially important. Suppose XML has an `items` wrapper and each element is `item`:

```xml
<order>
  <items>
    <item><sku>A-1</sku></item>
    <item><sku>B-2</sku></item>
  </items>
</order>
```

Explicit mapping:

```java
public class Order {
    private List<Item> items;

    @JacksonXmlElementWrapper(localName = "items")
    @JacksonXmlProperty(localName = "item")
    public List<Item> getItems() {
        return items;
    }

    public void setItems(List<Item> items) {
        this.items = items;
    }
}
```

Three XML forms:

**Absent wrapper**

```xml
<order/>
```

**Wrapper present with no items**

```xml
<order>
  <items/>
</order>
```

**Wrapper marked null**

```xml
<order xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <items xsi:nil="true"/>
</order>
```

Contract meaning might be:

| Form | Commonly Desired Semantics |
|---|---|
| No wrapper | List not provided; may keep default / do not update |
| Empty wrapper | Empty list |
| Wrapper with `xsi:nil` | Null list or request to clear list |

Actual Java results depend on the XML module, empty-element feature, null handling, collection type, and how the wrapper is configured. Use explicit wrapper annotations and test on the exact `jackson-dataformat-xml` version.

### 8.1. Unwrapped Collections

If the XML schema uses directly repeated items:

```xml
<order>
  <item><sku>A-1</sku></item>
  <item><sku>B-2</sku></item>
</order>
```

Mark as unwrapped:

```java
@JacksonXmlElementWrapper(useWrapping = false)
@JacksonXmlProperty(localName = "item")
private List<Item> items;
```

In this form, there is no separate element to represent an empty collection other than having no items at all. Therefore, missing and empty lists may be indistinguishable from XML alone. If the contract needs to distinguish them, use a wrapper or a dedicated status attribute.

### 8.2. Empty Item Elements and Nil Items

Inside a wrapper, these forms also differ:

```xml
<items>
  <item/>
</items>
```

and:

```xml
<items xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <item xsi:nil="true"/>
</items>
```

An empty item element may instantiate a child object with default properties or an empty value depending on item type; `xsi:nil` represents a null item element if the parser processes the marker. If the list forbids null elements, you can use `JsonSetter(contentNulls = Nulls.FAIL)` on the collection property or check inside a custom deserializer.

## 9. Null Policy for Collection Content

`JsonSetter` can apply separate policies to the property and its elements:

```java
public class Order {
    private List<Item> items;

    @JsonSetter(
        value = "items",
        nulls = Nulls.FAIL,
        contentNulls = Nulls.FAIL
    )
    @JacksonXmlElementWrapper(localName = "items")
    @JacksonXmlProperty(localName = "item")
    public void setItems(List<Item> items) {
        this.items = items;
    }
}
```

- `nulls = Nulls.FAIL` rejects an `items` wrapper resolved as null.
- `contentNulls = Nulls.FAIL` rejects null items in the list.

If an empty wrapper is mapped by the parser to an empty list, this policy still permits an empty list. If `EMPTY_ELEMENT_AS_NULL` is enabled, an empty wrapper may be interpreted as null and rejected by the null policy. This illustrates why the two features must be configured together.

If a collection is required to be non-empty, `contentNulls = FAIL` is not enough; it only rejects null elements. Add constraints like `NotEmpty`, check in the constructor/factory, or use a custom deserializer to reject empty lists.

## 10. xsi:nil and XML Schema

`xsi:nil` belongs to the XML Schema Instance namespace. In an XSD schema, an element must be declared `nillable="true"` if a producer wants to use nil validly:

```xml
<xs:element name="nickname" type="xs:string" nillable="true" minOccurs="0"/>
```

These two schema attributes express two distinct capabilities:

- `minOccurs="0"` allows the element to be absent.
- `nillable="true"` allows the element to appear carrying nil.

If `minOccurs="1"`, the element must appear per the schema. If `nillable="false"`, `xsi:nil="true"` is invalid according to the schema.

Jackson XML focuses on parsing and databinding; it does not automatically enforce the entire XSD contract merely because the XML contains namespaces or schema locations. If XSD validation is needed, configure separate validation with an appropriate XML API or integrate a schema validator at the boundary.

Example schema:

```xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
  <xs:element name="customer">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="id" type="xs:string" minOccurs="1"/>
        <xs:element name="nickname" type="xs:string"
                    minOccurs="0" nillable="true"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

The schema above allows `nickname` to be missing or appear with `xsi:nil="true"`. It does not itself decide whether the application treats an empty string as null; that is a separate rule that must be stated explicitly.

## 11. Combining XmlMapper with Bean Validation

Bean Validation checks an object after Jackson constructs it:

```java
public class CustomerRequest {
    @NotBlank
    @Size(max = 80)
    private String displayName;

    @Email
    private String email;

    // Getters and setters
}
```

In Spring MVC:

```java
@PostMapping(
    path = "/customers",
    consumes = MediaType.APPLICATION_XML_VALUE
)
public CustomerView create(
        @Valid @RequestBody CustomerRequest request) {
    return customerService.create(request);
}
```

When an endpoint is configured with a Jackson XML-based XML message converter, `@Valid` can trigger Bean Validation after deserialization. Ensure the converter actually uses `XmlMapper` and the validation dependency is configured.

`@NotBlank` rejects null, empty strings, and whitespace-only strings. It fits when both empty and null are invalid. If the contract needs to distinguish missing from null or empty, Bean Validation on the final value alone may not suffice; track presence separately in the DTO or a custom deserializer.

Bean Validation does not replace XSD validation, request size limits, or business rules requiring database/actor context.

## 12. Tracking Presence When You Need to Distinguish Missing from Null

With a regular mutable bean, if a field starts out null, both missing and explicit nil can yield a null getter. You can keep a presence flag:

```java
public class CustomerPatch {
    private String nickname;
    private boolean nicknamePresent;

    @JsonSetter("nickname")
    public void setNickname(String nickname) {
        this.nicknamePresent = true;
        this.nickname = nickname;
    }

    public boolean isNicknamePresent() {
        return nicknamePresent;
    }

    public String getNickname() {
        return nickname;
    }
}
```

When `xsi:nil` is converted to null and the setter is called, `nicknamePresent` becomes `true`. When the element is absent, the setter is not invoked and the flag stays `false`.

If `EMPTY_ELEMENT_AS_NULL` is enabled, an empty element may also be converted to null and invoke the setter with null. In that case the presence flag distinguishes missing from present, yet cannot distinguish empty from nil. If all three states are needed, store an additional state kind or disable empty-as-null and verify parser behavior.

### 12.1. Using an Explicit State Type

A wrapper type can represent this clearly:

```java
public sealed interface XmlField<T> {
    record Missing<T>() implements XmlField<T> {}
    record Nil<T>() implements XmlField<T> {}
    record Empty<T>() implements XmlField<T> {}
    record Value<T>(T value) implements XmlField<T> {}
}
```

A custom deserializer or adapter can construct one of the four states. The service can then apply:

| State | Example Meaning in PATCH |
|---|---|
| Missing | Keep old value |
| Nil | Clear value |
| Empty | Set empty string |
| Value | Set submitted value |

This is an application pattern, not a default type automatically produced by Jackson XML. You must write a custom deserializer/adapter to convert each XML form into this wrapper.

### 12.2. Tracking State in a Custom Deserializer

When complete control is required, a custom deserializer can inspect an appearing field and its tokens:

```java
public final class CustomerPatchValueDeserializer
        extends JsonDeserializer<CustomerPatchValue> {

    @Override
    public CustomerPatchValue deserialize(
            JsonParser parser,
            DeserializationContext context) throws IOException {

        // XML module exposes the element through Jackson tokens.
        // Verify the exact token sequence with the XmlMapper version in use.
        if (parser.currentToken() == JsonToken.VALUE_NULL) {
            return CustomerPatchValue.nil();
        }
        if (parser.currentToken() == JsonToken.VALUE_STRING
                && parser.getText().isEmpty()) {
            return CustomerPatchValue.empty();
        }
        if (parser.currentToken() == JsonToken.VALUE_STRING) {
            return CustomerPatchValue.value(parser.getText());
        }

        throw JsonMappingException.from(
            parser, "nickname must be text or nil"
        );
    }
}
```

This snippet illustrates handling a value after the parser recognizes the property; it does not detect missing on its own because a property's deserializer is not called when the element is absent. To represent Missing, the containing class must initialize the wrapper to Missing and change it only when the property appears, or a parent-level deserializer must read the entire element and track seen flags.

Jackson XML may expose an empty element as different tokens depending on features/versions and property types. Before deploying token-level logic to production, write a small test to observe the actual tokens emitted by the running XmlMapper.

## 13. Elements with Both Text and Attributes

XML can contain both attributes and text:

```xml
<label lang="vi">Xin chào</label>
```

Mapping:

```java
public class Label {
    @JacksonXmlProperty(isAttribute = true, localName = "lang")
    private String language;

    @JacksonXmlText
    private String text;
}
```

In this case:

- A missing `lang` attribute differs from an empty `lang`.
- Empty text differs from whitespace-only text.
- `xsi:nil` applies to the `label` element, not separately to the text property alone.

XML mixed content can be more complex when text and child elements interleave. Jackson XML does not always preserve every lexical detail of mixed content the way a DOM model does. If the contract depends on text/node order or needs raw XML preserved, consider direct StAX/DOM instead of relying solely on POJO binding.

## 14. Empty Elements During Serialization

The serialization direction also requires consistent semantics. A null `String` may be omitted, written as an empty element, or written as `xsi:nil`, depending on inclusion policies and XML generator configuration.

You can use `JsonInclude` to omit nulls:

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
public class Customer {
    private String nickname;
}
```

When a property is null, `NON_NULL` omits the property from the output. The result differs from writing an element with `xsi:nil`.

Jackson XML has a feature to write nulls using the XSI nil marker:

```java
XmlMapper mapper = XmlMapper.builder()
    .enable(ToXmlGenerator.Feature.WRITE_NULLS_AS_XSI_NIL)
    .build();
```

With this feature, null properties can be written as nil elements per the XML generator's mechanism. If the feature is disabled, null output may have a different representation depending on serializer/inclusion config. Verify generated XML with tests instead of assuming null always produces an empty element.

### 14.1. Empty String vs. Null When Writing

Empty string:

```xml
<nickname></nickname>
```

Nil:

```xml
<nickname xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:nil="true"/>
```

Missing:

```xml
<customer/>
```

If downstream clients distinguish the three states, output must preserve the contract. `NON_EMPTY` can drop empty strings/empty collections, losing the empty state; `NON_NULL` only excludes null. Pick the inclusion policy based on desired semantics.

### 14.2. Collection Wrappers When Writing

An empty collection may need to be written as an empty wrapper:

```xml
<order>
  <items/>
</order>
```

A null collection can be omitted or written as nil depending on configuration. If `NON_EMPTY` is used, the wrapper may be removed when the list is empty. This prevents clients from distinguishing an empty list from a missing wrapper.

For contracts requiring that distinction, avoid applying `NON_EMPTY` broadly to wrappers. Test null, empty list, populated list, and list with null items separately.

## 15. Do Not Confuse a Null XML Element with the Literal String "null"

The following XML snippets have different meanings:

```xml
<nickname>null</nickname>
<nickname xsi:nil="true"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"/>
<nickname/>
```

- Text `null` is a four-character string `n`, `u`, `l`, `l`.
- `xsi:nil="true"` is null per XML Schema Instance.
- Empty element has no text.

Jackson should not automatically interpret the string `"null"` as Java `null` in ordinary XML text. If a legacy system uses a special `"null"` string, write an explicit mapping and handle it as a separate convention without confusing it with XML nil.

## 16. XML Parsers and Schema Validation

XmlMapper typically relies on a StAX parser to read XML. Protect both the parser and the binding layer:

- Accept only XML needed by the application.
- Configure the parser safely per the StAX implementation's guidance.
- Disable external entities/DTD processing if unneeded and ensure no path opens external resource reads.
- Limit request body size and read timeout.
- Limit nesting depth, text length, and element count per parser/binding capabilities.
- Use separate XSD validation if the contract requires `minOccurs`, `nillable`, type/range, and element order.

Do not assume XmlMapper automatically validates XSD just because `xsi:nil` or `xsi:schemaLocation` is present. Well-formed XML and schema-valid XML are two different verification levels.

For untrusted XML, pay special attention to XXE (XML External Entity). Configuration depends on the StAX factory used; check the implementation documentation and test that DTD/external entities cannot read files or make unintended network calls.

## 17. Testing the Three States with XmlMapper

Tests should run against the exact mapper configured in the application. Example:

```java
class CustomerXmlTest {
    private final XmlMapper mapper = XmlMapper.builder()
        .enable(FromXmlParser.Feature.PROCESS_XSI_NIL)
        .disable(FromXmlParser.Feature.EMPTY_ELEMENT_AS_NULL)
        .build();

    @Test
    void distinguishesEmptyFromNilForString() throws Exception {
        Customer empty = mapper.readValue(
            "<customer><nickname/></customer>",
            Customer.class
        );

        Customer nil = mapper.readValue(
            """
            <customer xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
              <nickname xsi:nil="true"/>
            </customer>
            """,
            Customer.class
        );

        assertEquals("", empty.getNickname());
        assertNull(nil.getNickname());
    }
}
```

The test above demonstrates `empty-element-as-null` disabled so an empty String stays empty. Verify behavior on the project's Jackson XML version and add a test for the absent element.

### 17.1. Testing That Missing Does Not Invoke the Setter

A setter that tracks presence can be used:

```java
public class PresenceProbe {
    private String value = "initial";
    private boolean setterCalled;

    public String getValue() { return value; }

    @JsonSetter("value")
    public void setValue(String value) {
        setterCalled = true;
        this.value = value;
    }

    public boolean isSetterCalled() { return setterCalled; }
}
```

Read a probe without a `value` child and verify `setterCalled` is false; read a probe with an empty `value` or nil element and verify the setter is called per the chosen parser behavior. Do not use real side effects in a setter for testing; a local boolean flag is sufficient.

### 17.2. Testing Collection Wrappers

Write separate tests for:

- `items` wrapper missing.
- `items` wrapper empty.
- `items` wrapper with `xsi:nil`.
- Wrapper containing an empty item.
- Wrapper containing an item with `xsi:nil`.
- Wrapper with multiple items.

Check both the list value and its elements. If distinguishing missing from empty is needed in PATCH, inspect the presence flag or wrapper state rather than only comparing lists.

### 17.3. Testing Attributes

Check:

- Missing attribute.
- Attribute with a value.
- Attribute with an empty string.
- Attribute with whitespace.

Do not assume `xsi:nil` can be used for attributes.

### 17.4. Testing Serialization/Deserialization Round-Trips

Create objects with null `nickname`, empty string, and normal value; serialize and then parse back. Confirm XML output uses the specified representation and the round-tripped object preserves the intended semantics. If using `NON_NULL`, `NON_EMPTY`, or `WRITE_NULLS_AS_XSI_NIL`, test each configuration separately.

## 18. Common Mistakes

| Symptom | Common Cause | How to Handle |
|---|---|---|
| Both missing and nil become Java null | Field starts null with no presence flag | Track setter/presence or use a state wrapper. |
| Empty element unexpectedly becomes null | `EMPTY_ELEMENT_AS_NULL` is enabled | Disable feature if empty string must be kept; test specific version. |
| `xsi:nil` read as unknown property | XSI nil processing not enabled/supported as expected | Check `PROCESS_XSI_NIL`, namespace, and Jackson XML version. |
| Whitespace treated as empty | Code trims all text automatically | Normalize only fields per contract. |
| Empty list turns into null or missing | Wrapper and empty-element policies misaligned | Use explicit wrapper and test all three cases. |
| Cannot distinguish empty list from missing | Using unwrapped collection | Use a wrapper or separate state in XML contract. |
| Null output becomes empty element | XML generator null feature/inclusion policy | Configure `WRITE_NULLS_AS_XSI_NIL` or intentionally omit nulls. |
| `NotBlank` fails to distinguish missing from nil | Validation looks only at final value | Keep presence metadata when contract requires distinction. |
| XSD allows missing but forbids nil | `minOccurs` and `nillable` are two distinct rules | Declare both properly in schema. |
| XML parses fine yet violates schema | Only using XmlMapper, not running XSD validation | Add schema validation at the boundary. |

## 19. Workflow for Designing an XML Contract

1. List each property that can be missing, empty, or null.
2. Specify the meaning of missing, empty text, and `xsi:nil` in the XML contract.
3. For elements needing nil, declare `nillable="true"` in XSD if schema validation is used.
4. For elements allowed to be absent, declare `minOccurs="0"` per schema.
5. Configure `PROCESS_XSI_NIL` and `EMPTY_ELEMENT_AS_NULL` to match desired semantics.
6. Use explicit XML annotations for root, elements, attributes, and collection wrappers.
7. Use creator/setter null policies for required, explicit null, and collection content.
8. Track presence separately if the application must distinguish missing from null after binding.
9. Use Bean Validation for object constraints and XSD validation when required by the contract.
10. Enforce request size, parser security, and collection limits at the boundary.
11. Test empty, nil, missing, whitespace, attributes, wrappers, and round-trips using the exact production XmlMapper.
12. Document semantics for producers/consumers so both sides interpret them identically.

XML can represent absent elements, empty elements, and explicit nulls, yet those states are preserved only if both the contract and Jackson's configuration protect them. `xsi:nil` is the standard null representation in XML Schema Instance; an empty element is an element with no content; missing means the element does not appear. When updating data or synchronizing across multiple systems, retain presence metadata and test each XML form so you do not inadvertently turn "not sent", "clear", and "set empty" into the same operation.
