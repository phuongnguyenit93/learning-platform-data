# Distinguishing the JSON Model from the XML Element and Attribute Model

Both JSON and XML can represent structured data, but they organize information according to two different models. JSON revolves around objects, properties, arrays, and scalar values such as strings, numbers, booleans, or null. XML revolves around a document with a single root element, nested elements, attributes, text content, namespaces, and node ordering.

This difference directly affects how Jackson maps a Java class. With JSON, a property typically becomes a key inside an object. With XML, that same property might become a child element, an XML attribute, or text of the enclosing element. A Java `List` might be represented by a wrapper element containing multiple child elements, or by multiple same-named elements placed side by side.

The Jackson XML module provides `XmlMapper` and annotations such as `JacksonXmlRootElement`, `JacksonXmlProperty`, `JacksonXmlElementWrapper`, and `JacksonXmlText` to describe the XML shape. Understanding the XML model before writing DTOs helps avoid assuming that a JSON object and an XML element are one-to-one equivalent notations.

## 1. A JSON Object and an XML Element Are Not the Same Concept

A JSON object is a collection of named properties:

~~~json
{
  "id": 42,
  "name": "Mai",
  "active": true
}
~~~

The keys `id`, `name`, and `active` are all properties of the object. JSON has no dedicated syntax to distinguish whether a property is an attribute or an element. A property's value can be a scalar, object, array, or null.

XML uses elements to build a tree structure:

~~~xml
<user>
    <id>42</id>
    <name>Mai</name>
    <active>true</active>
</user>
~~~

Here `user` is the root element; `id`, `name`, and `active` are child elements. Each child element's value resides in the text content between the opening and closing tags.

XML also has attributes:

~~~xml
<user id="42" active="true">
    <name>Mai</name>
</user>
~~~

`id` and `active` are now attributes of the `user` element, while `name` remains a child element. Looking purely at business data, the two XML examples can represent the same information, yet their structures and processing rules differ.

JSON has no direct standard syntactic equivalent to an XML attribute. When converting XML to JSON or mapping XML into Java, the application must choose a convention to distinguish attributes from child elements.

## 2. The JSON Data Model

JSON has six basic value categories:

- Object: a collection of named properties.
- Array: an ordered list of values.
- String: a sequence of characters.
- Number: a numeric value.
- Boolean: `true` or `false`.
- Null: an explicitly represented empty/null value.

Example of an order:

~~~json
{
  "orderId": "ORD-100",
  "status": "PAID",
  "customer": {
    "id": 42,
    "name": "Mai"
  },
  "items": [
    {
      "sku": "BOOK-01",
      "quantity": 2
    },
    {
      "sku": "PEN-02",
      "quantity": 5
    }
  ]
}
~~~

The `order` object has a `customer` property that is a nested object and `items` that is an array of objects. Property names indicate each value's role. JSON objects have no concept of namespaces, attributes, text nodes, or comments like XML.

A JSON document is not required to have a root object; a JSON document can be an object, array, or scalar depending on context. However, many APIs choose a root object to represent a resource.

## 3. The XML Data Model

An XML document is a tree of nodes with a single document element. An element can contain:

- Attributes.
- Text content.
- Child elements.
- Comments or processing instructions in positions permitted by XML.
- Text nodes and elements interleaved in mixed content.

Example:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<order orderId="ORD-100" status="PAID">
    <customer id="42">
        <name>Mai</name>
    </customer>
    <items>
        <item sku="BOOK-01">
            <quantity>2</quantity>
        </item>
        <item sku="PEN-02">
            <quantity>5</quantity>
        </item>
    </items>
</order>
~~~

XML uses elements to organize the tree and attributes to attach metadata to an element. An element can contain child elements, text, or both. An attribute holds only a single text value and cannot contain a nested element tree.

XML also has namespaces to distinguish element/attribute names coming from different vocabularies. Two elements with the same local name but different namespace URIs are two different XML names.

## 4. Comparison Table: JSON vs. XML

| Concept | JSON | XML |
|---|---|---|
| Structural unit | Object and array | Element and document tree |
| Named property | Key in object | Typically child element or attribute |
| Scalar value | String, number, boolean, null | Text content or attribute value |
| List | Array | Multiple same-named elements, often with or without a wrapper |
| Root | Can be object, array, or scalar | A single document element |
| Name metadata | No standard namespaces | Namespace URI and prefix |
| Text content | String value | Text node inside an element |
| Attribute | No separate kind | Attribute on start tag |
| Mixed content | No text interleaved with properties in XML's sense | Can have text and child elements interleaved |
| Comment | Not part of standard JSON data | Can appear in an XML document |
| Ordering | Object property order should not carry business meaning | Child element order can carry schema meaning |
| Scalar types | Numbers and booleans represented directly | Usually lexical text, needing schema or target type to interpret |

The biggest difference for Jackson is that a Java property does not automatically have a single XML representation. You must decide whether that property will be an element, attribute, text content, or a collection structure.

## 5. Jackson Handles XML with a Separate Module

Jackson Databind provides `ObjectMapper` for JSON. To read and write XML, the project needs the `jackson-dataformat-xml` module and the `XmlMapper` class.

The Maven dependency typically looks like:

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.dataformat</groupId>
    <artifactId>jackson-dataformat-xml</artifactId>
    <version>Jackson-version-in-use</version>
</dependency>
~~~

Align the version of `jackson-dataformat-xml` with the remaining Jackson Core and Databind artifacts, typically via the Jackson BOM or the project's dependency management. Do not arbitrarily mix different versions.

Create a mapper:

~~~java
import com.fasterxml.jackson.dataformat.xml.XmlMapper;

XmlMapper xmlMapper = new XmlMapper();
~~~

`XmlMapper` uses the familiar databind API:

~~~java
String xml = xmlMapper.writeValueAsString(value);
User user = xmlMapper.readValue(xml, User.class);
~~~

`XmlMapper` does not turn JSON into XML by swapping brackets. It uses an XML parser/generator to read and write element, attribute, and text structures according to the XML module's rules.

## 6. One Java Class Can Have Different JSON and XML Representations

Consider the class:

~~~java
public class User {
    private long id;
    private String name;
    private boolean active;

    // Getters and setters
}
~~~

With JSON `ObjectMapper`, the output might be:

~~~json
{
  "id": 42,
  "name": "Mai",
  "active": true
}
~~~

With `XmlMapper`, the properties can become child elements:

~~~xml
<User>
    <id>42</id>
    <name>Mai</name>
    <active>true</active>
</User>
~~~

This is the default XML representation based on the mapper's introspection and current naming configuration. If the contract requires a specific root name, attributes, or wrappers, declare them explicitly using XML annotations.

A Java class does not self-declare that `id` must be an XML attribute. That is a decision of the XML contract.

## 7. Main XML Annotations in Jackson

The Jackson XML module provides annotations in the `com.fasterxml.jackson.dataformat.xml.annotation` package:

| Annotation | Purpose |
|---|---|
| `JacksonXmlRootElement` | Sets the name and namespace for the type's root element |
| `JacksonXmlProperty` | Sets local name, namespace, and indicates whether a property is an attribute |
| `JacksonXmlElementWrapper` | Controls the wrapper element surrounding a collection |
| `JacksonXmlText` | Maps a property to an element's text content |
| `JacksonXmlCData` | Requests writing text as CDATA where appropriate |

These annotations describe how a Java type is represented in XML. They can be combined with standard Jackson Databind annotations such as `JsonIgnore`, `JsonProperty`, `JsonCreator`, or `JsonInclude` when supported by the target and version.

Do not assume every JAXB annotation or XML annotation from another library is understood by Jackson XML. Use the exact annotations supported by the XML module or configure the corresponding annotation introspector.

## 8. Naming the Root Element with JacksonXmlRootElement

In XML, the root element is the outermost element enclosing the document. You can declare the root name using `JacksonXmlRootElement`:

~~~java
@JacksonXmlRootElement(localName = "user")
public class User {
    private long id;
    private String name;

    // Getters and setters
}
~~~

Serialize:

~~~java
User user = new User();
user.setId(42);
user.setName("Mai");

String xml = xmlMapper.writeValueAsString(user);
~~~

The root element will be named `user` as configured. If no annotation is specified, Jackson XML infers the root name according to the module's default rules and the Java type. For published contracts, specify the name explicitly instead of relying on the class name.

Java class names can change due to package or class refactoring. The XML name is part of an external contract and should remain stable independently of the class name.

## 9. Naming Child Elements with JacksonXmlProperty

`JacksonXmlProperty` can specify `localName` for a property:

~~~java
public class User {
    @JacksonXmlProperty(localName = "display-name")
    private String displayName;

    // Getters and setters
}
~~~

XML:

~~~xml
<user>
    <display-name>Mai</display-name>
</user>
~~~

The annotation maps the Java name `displayName` to the XML name `display-name`. This is useful when the XML schema uses hyphenated names, uppercase names, or naming conventions different from Java.

`localName` is only the local part of the name. If the XML uses namespaces, also consider the `namespace` attribute.

## 10. Distinguishing Child Elements and XML Attributes

`JacksonXmlProperty` has an `isAttribute` attribute. By default, a property is represented as an element; setting `isAttribute = true` turns the property into an XML attribute.

~~~java
@JacksonXmlRootElement(localName = "user")
public class User {
    @JacksonXmlProperty(isAttribute = true, localName = "id")
    private long id;

    @JacksonXmlProperty(localName = "name")
    private String name;

    // Getters and setters
}
~~~

XML:

~~~xml
<user id="42">
    <name>Mai</name>
</user>
~~~

`id` resides inside the start tag as an attribute. `name` is a child element containing text content.

You can visualize it as:

~~~text
Java property id
    |
    +--> isAttribute = true
             |
             v
        user id="42"

Java property name
    |
    +--> normal property
             |
             v
        <name>Mai</name>
~~~

This is an important decision when integrating with an XML schema that explicitly specifies attributes and elements.

## 11. When Should You Use Attributes?

Attributes are generally well suited for short metadata attached directly to an element:

- An element's identifier.
- A type or status describing the element.
- A unit of measurement.
- A flag or classification code.
- Schema control attributes.

Example:

~~~xml
<price currency="VND" taxIncluded="true">250000</price>
~~~

`currency` and `taxIncluded` are attributes describing the price value; the amount is the text content of the `price` element.

An attribute holds only a single text value. It cannot contain child elements, has no nested structure, and cannot repeat multiple times with the same name on a single element.

Do not place a complex object or a long list into an attribute. Use child elements instead:

~~~xml
<customer>
    <address>
        <city>Ha Noi</city>
        <postalCode>100000</postalCode>
    </address>
</customer>
~~~

## 12. When Should You Use Child Elements?

Child elements fit structured or extensible data:

- Nested objects.
- Lists of items.
- Content that may contain long text.
- Values that may need their own attributes.
- Data with namespaces or complex schemas.

Example:

~~~xml
<order>
    <item sku="BOOK-01">
        <quantity>2</quantity>
        <price currency="VND">120000</price>
    </item>
</order>
~~~

The `item` element contains the `sku` attribute and the `quantity` and `price` elements. Each node can have its own metadata and structure.

For business data likely to evolve, child elements are usually more flexible than attributes. However, follow the partner system's XML schema or contract rather than choosing structures by personal preference.

## 13. XML Attributes Are Not Like JSON Properties

The following two XML snippets represent different structures:

~~~xml
<user id="42">
    <name>Mai</name>
</user>
~~~

~~~xml
<user>
    <id>42</id>
    <name>Mai</name>
</user>
~~~

In JSON, the corresponding two structures are commonly modeled as:

~~~json
{
  "id": 42,
  "name": "Mai"
}
~~~

Looking solely at JSON, there is no way to tell whether `id` in the original XML was an attribute or a child element. When converting XML to JSON, a converter needs a convention such as placing attributes under a special key, merging them into the object, or using a schema/DTO to preserve the distinction.

Therefore, do not design a JSON DTO and expect `XmlMapper` to automatically guess the exact attribute placement of every property. Declare `isAttribute` explicitly when the XML contract requires it.

## 14. Representing Text Content with JacksonXmlText

An XML element can contain text directly without needing a child element:

~~~xml
<message priority="high">Urgent</message>
~~~

Here:

- `priority` is an attribute.
- `Urgent` is the text content of the `message` element.

You can map it with `JacksonXmlText`:

~~~java
@JacksonXmlRootElement(localName = "message")
public class Message {
    @JacksonXmlProperty(isAttribute = true)
    private String priority;

    @JacksonXmlText
    private String content;

    // Getters and setters
}
~~~

The `content` property is written directly into the element's text content instead of creating a child element named `content`.

`JacksonXmlText` is useful with XML schemas that use simple content or complex types having attributes alongside a text value.

## 15. Text Content Differs from a Child Element

The following two XML snippets are not structurally equivalent:

~~~xml
<message>Urgent</message>
~~~

~~~xml
<message>
    <content>Urgent</content>
</message>
~~~

The first XML has direct text content. The second XML has a `content` child element.

With Jackson:

- Use `JacksonXmlText` if the property represents the text of the enclosing element.
- Use `JacksonXmlProperty` with `localName` if the property needs to be a child element.

Choosing wrongly can produce output that fails to match the XSD or cannot be read by the partner's receiving application.

## 16. XML with Mixed Content

XML supports mixed content, where text and child elements interleave:

~~~xml
<p>
    Hello <b>world</b>, welcome.
</p>
~~~

The `p` element has the text `"Hello "`, the child element `b`, and then the text `", welcome."`. This is not a regular object with independent properties. The interleaved order of text and elements is part of the content.

A POJO model with one `String text` field and one `List<Bold>` field usually cannot fully express the interleaved order without an intermediate node structure.

Jackson XML supports many common XML forms, but not every XML structure maps naturally to bean properties. For complex mixed content, consider:

- Using StAX to process events/nodes in order.
- Using DOM or a suitable XML tree model.
- Writing a custom deserializer/serializer.
- Representing content as a list of nodes with explicit types and order.

Do not assume `JacksonXmlText` combined with a `List` of child elements will preserve every interleaved text segment accurately.

## 17. Representing Collections with a Wrapper Element

A JSON array:

~~~json
{
  "roles": [
    "ADMIN",
    "EDITOR"
  ]
}
~~~

In XML, it can be represented with a `roles` wrapper element containing `role` elements:

~~~xml
<user>
    <roles>
        <role>ADMIN</role>
        <role>EDITOR</role>
    </roles>
</user>
~~~

Declaration:

~~~java
public class User {
    @JacksonXmlElementWrapper(localName = "roles")
    @JacksonXmlProperty(localName = "role")
    private List<String> roles;

    // Getters and setters
}
~~~

`JacksonXmlElementWrapper` specifies the element wrapping the collection. `JacksonXmlProperty` specifies the name of each item.

A wrapper helps group elements belonging to the same property, especially when the XML has multiple different collections or the schema dictates a specific container.

## 18. Collections Without a Wrapper

Another schema may require elements to repeat directly inside the parent:

~~~xml
<user>
    <role>ADMIN</role>
    <role>EDITOR</role>
</user>
~~~

In that case, use:

~~~java
public class User {
    @JacksonXmlElementWrapper(useWrapping = false)
    @JacksonXmlProperty(localName = "role")
    private List<String> roles;

    // Getters and setters
}
~~~

`useWrapping = false` indicates the collection has no separate container element. Each element is written as a repeated `role` element.

This is an important difference between JSON arrays and XML repeated elements. JSON has an explicit array token; XML often represents collections using sibling elements with the same name.

## 19. Distinguishing Wrapper and Item Elements

With a collection of objects:

~~~java
public class Order {
    @JacksonXmlElementWrapper(localName = "items")
    @JacksonXmlProperty(localName = "item")
    private List<OrderItem> items;
}
~~~

XML:

~~~xml
<order>
    <items>
        <item>
            <sku>BOOK-01</sku>
            <quantity>2</quantity>
        </item>
        <item>
            <sku>PEN-02</sku>
            <quantity>5</quantity>
        </item>
    </items>
</order>
~~~

Two annotations control two levels:

- `JacksonXmlElementWrapper` names the `items` container.
- `JacksonXmlProperty` names each `item` element.

If you only set the wrapper name without specifying the item name, Jackson may use a name inferred from the type or property according to configuration. For public XML schemas, declare both so output remains stable.

## 20. Empty Wrappers, Empty Collections, and Null Collections

XML shapes can vary:

~~~xml
<user>
    <roles/>
</user>
~~~

~~~xml
<user>
</user>
~~~

~~~xml
<user>
    <roles>
        <role>ADMIN</role>
    </roles>
</user>
~~~

These can respectively indicate an empty collection, an absent property, or a populated collection. `null` also depends on how the serializer represents it and the inclusion/null-handling configuration.

Do not assume `null`, missing, and empty lists have the same meaning. Inspect the actual generated XML and how the partner's reader interprets it.

If the schema requires a wrapper to always exist even with no items, test the empty list case. If the wrapper must be omitted when null, configure inclusion appropriately. Handling may depend on module version and annotations.

## 21. XML Has Element Ordering

A JSON object in terms of data is generally viewed as a set of properties, and key order should not carry meaning. XML is a document with node order. For some schemas and protocols, child element order is mandatory.

For example, an XSD might require:

~~~xml
<person>
    <firstName>Mai</firstName>
    <lastName>Nguyen</lastName>
</person>
~~~

If the consumer requires `firstName` before `lastName`, output in a different order may be invalid against the schema sequence.

Jackson generally relies on introspected/serialized property order, and order can be configured with annotations or an appropriate ordering mechanism. For XML contracts with strict ordering, verify the actual output and use `JsonPropertyOrder` or the corresponding configuration where appropriate.

Example:

~~~java
@JsonPropertyOrder({"firstName", "lastName"})
public class Person {
    private String firstName;
    private String lastName;
}
~~~

Do not rely on field declaration order in source code as a schema guarantee if the contract demands a specific order. Write tests checking the required sequence.

## 22. What Is a Namespace?

XML namespaces help distinguish element/attribute names when multiple systems or vocabularies use the same local name.

Example:

~~~xml
<order xmlns="urn:shop">
    <id>100</id>
</order>
~~~

The `order` and `id` elements belong to namespace URI `urn:shop` because the default namespace applies to unprefixed elements within that scope.

Another form uses prefixes:

~~~xml
<s:order xmlns:s="urn:shop">
    <s:id>100</s:id>
</s:order>
~~~

The prefix `s` is only an alias in the document. The identity of an XML name comes from the pair of namespace URI and local name, not the specific prefix. Two documents using different prefixes with the same URI and local name can still represent the same expanded name.

## 23. Declaring a Namespace on the Root Element

You can declare a namespace on the root:

~~~java
@JacksonXmlRootElement(
    localName = "order",
    namespace = "urn:shop"
)
public class Order {
    private String id;
}
~~~

Output may use a default namespace or a prefix chosen by the XML writer:

~~~xml
<order xmlns="urn:shop">
    <id>ORD-100</id>
</order>
~~~

What matters is the right namespace URI. Do not test by forcing the prefix to be a specific string if the contract only requires the namespace URI.

## 24. Namespaces on Properties

`JacksonXmlProperty` can also declare a namespace:

~~~java
public class Order {
    @JacksonXmlProperty(
        localName = "orderNumber",
        namespace = "urn:shop"
    )
    private String number;
}
~~~

When integrating multiple namespaces, elements can come from different vocabularies:

~~~xml
<s:order xmlns:s="urn:shop" xmlns:c="urn:common">
    <s:orderNumber>ORD-100</s:orderNumber>
    <c:currency>VND</c:currency>
</s:order>
~~~

Namespaces need to be declared on the proper properties. One class can contain elements belonging to multiple namespaces.

## 25. Default Namespaces and Attributes

In XML Namespaces, a default namespace applies to unprefixed elements, but does not automatically apply to unprefixed attributes.

Example:

~~~xml
<user xmlns="urn:people" id="42">
    <name>Mai</name>
</user>
~~~

The `user` and `name` elements belong to `urn:people`. The `id` attribute does not belong to that namespace because it has no prefix.

If the attribute needs a namespace:

~~~xml
<user xmlns="urn:people"
      xmlns:m="urn:metadata"
      m:id="42">
    <name>Mai</name>
</user>
~~~

When using `JacksonXmlProperty(namespace = ... , isAttribute = true)`, verify that the writer produces the appropriate namespace/prefix and the consumer receives the correct expanded name. Do not assume the root's namespace automatically applies to attributes.

## 26. XML Attributes and Namespaces in Java

Example class:

~~~java
@JacksonXmlRootElement(
    localName = "user",
    namespace = "urn:people"
)
public class User {
    @JacksonXmlProperty(
        isAttribute = true,
        localName = "id",
        namespace = "urn:metadata"
    )
    private String id;

    @JacksonXmlProperty(
        localName = "name",
        namespace = "urn:people"
    )
    private String name;
}
~~~

Mapping intent:

- Root `user` belongs to `urn:people`.
- Attribute `id` belongs to `urn:metadata`.
- Child element `name` belongs to `urn:people`.

Specific prefixes in the output may be auto-generated by the writer. When testing, parsing the XML and checking namespace URI/local name is more robust than comparing raw prefixes.

## 27. Distinguishing Local Name and Qualified Name

XML names are typically understood through:

- Namespace URI.
- Local name.

For example, `{urn:shop}order` is the expanded name of the `order` element in the `urn:shop` namespace. The prefix `s` in `s:order` is just the notation inside the document.

When reading XML from a partner, do not only check the tag string `s:order` because the partner may change the prefix to `ord:order` without changing the namespace URI. Compare the namespace URI and local name.

With Jackson annotations, `localName` sets the local part; `namespace` sets the URI. Prefixes are typically managed by the XML writer. If a contract demands a fixed prefix because a legacy system mishandles namespaces, that is a special requirement to handle at the XML writer/namespace configuration layer rather than confusing the prefix with the namespace identity.

## 28. XML Scalars Are Text; No Direct Number/Boolean Types in Syntax

JSON:

~~~json
{
  "quantity": 2,
  "active": true
}
~~~

XML:

~~~xml
<product>
    <quantity>2</quantity>
    <active>true</active>
</product>
~~~

In XML, the content of `quantity` and `active` is text. Integer or boolean types are interpreted based on the target Java type, XSD schema, or application rules.

XML Schema has types like `xs:int`, `xs:decimal`, and `xs:boolean`, but an XML document itself usually does not carry direct type annotations on individual text nodes unless a schema is referenced or applied.

With Jackson XML, a Java `int` property can receive the text `"2"` and be converted to a number. If the text is `"two"`, mapping may fail.

Do not confuse an XML parser reading text with that value being valid for the Java type. Parsing an XML document and binding XML into a DTO are two distinct conceptual steps.

## 29. Number Formatting in XML

XML text contains numeric values in lexical representation:

~~~xml
<amount>1250.50</amount>
~~~

Do not arbitrarily use thousands separators or UI locales:

~~~xml
<amount>1.250,50</amount>
~~~

unless the schema/contract mandates that format. Some XML Schema datatypes use specific canonical lexical forms. For decimals, a dot is typically the decimal separator per `xs:decimal`.

If a different format is needed, use a custom serializer or deliberate conversion at the DTO layer. Do not rely on the runtime machine's default locale.

## 30. Booleans and Lexical Values in XML

XML Schema booleans accept lexical forms such as `true`, `false`, `1`, and `0`. However, consumers may only support a subset or have specific rules.

Example:

~~~xml
<active>true</active>
~~~

~~~xml
<active>1</active>
~~~

When integrating with a system that has strict requirements, verify what values the writer emits and the reader accepts. Jackson typically writes booleans in text form according to the serializer/type handling; custom serializers can change the representation.

Do not assume arbitrary XML boolean strings like `yes`/`no`/`on`/`off` are all converted into Java booleans.

## 31. Distinguishing Empty Elements, Empty Text, and Nil

XML has several ways to represent the absence of content:

~~~xml
<name/>
~~~

~~~xml
<name></name>
~~~

The two forms above are equivalent in terms of empty XML element content.

Another case:

~~~xml
<name xsi:nil="true"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"/>
~~~

This is the nil representation per XML Schema Instance when the schema allows `nillable`. It differs from an empty element being present.

Absent element:

~~~xml
<user/>
~~~

differs from a `name` element that is present yet empty. With Java DTOs, these cases may be converted to `null`, empty string, or default depending on the mapper, annotations, and configuration.

Test separately:

- Property without an element.
- Element present with no text.
- Element with empty text.
- Element with `xsi:nil`.

Do not automatically treat them as the same business state.

## 32. Null in JSON and Nil in XML

JSON has a direct `null` value:

~~~json
{
  "name": null
}
~~~

XML has no literal `null` in basic syntax. XML Schema uses `xsi:nil` to represent an element marked nil when allowed by the schema; alternatively, an empty element or omitted element may be used per contract.

Example:

~~~xml
<user xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
    <name xsi:nil="true"/>
</user>
~~~

Jackson XML has specific rules when serializing/deserializing null and empty values. Exact behavior can depend on version, inclusion rules, XML module features, and property configuration. Therefore, verify output on the exact dependency version.

If a partner distinguishes missing from `xsi:nil`, test both directions. Do not just verify that the Java property is null and assume the XML output already matches the contract.

## 33. Using JsonInclude for Inclusion While Understanding XML Limits

Jackson Databind has `JsonInclude` to control which properties are written:

~~~java
@JsonInclude(JsonInclude.Include.NON_NULL)
public class User {
    private String name;
    private String email;
}
~~~

With `XmlMapper`, this annotation can affect property inclusion through the Databind mechanism. However, whether a null property is omitted, written as an empty element, or represented as nil also depends on the XML module and configuration.

If the schema explicitly requires:

- Omitting the element when null.
- Emitting an empty element when null.
- Emitting `xsi:nil` when null.

check the corresponding XML feature of the Jackson version in use and write output tests. Do not extrapolate solely from JSON behavior.

## 34. What Is CDATA?

CDATA is a way in XML to mark a text region so the parser does not interpret characters like angle brackets as markup syntax:

~~~xml
<description><![CDATA[<strong>Special offer</strong>]]></description>
~~~

The content inside CDATA is still text, not a `strong` child element.

Jackson XML has `JacksonXmlCData` to request serializing text as CDATA in supported cases:

~~~java
public class Description {
    @JacksonXmlCData
    private String content;

    // Getters and setters
}
~~~

CDATA does not alter the meaning of text data after the parser reads it. It primarily affects how text is written out in XML. If the content contains the CDATA closing sequence, the XML writer must handle it according to XML rules.

Do not use CDATA as a way to embed child XML if the application expects the parser to create child nodes. CDATA is just text.

## 35. Attributes Cannot Replace Text Content

Example:

~~~xml
<price currency="VND">250000</price>
~~~

Here `amount` is the text content of `price`, while `currency` is an attribute. You can map it as:

~~~java
public class Price {
    @JacksonXmlProperty(isAttribute = true)
    private String currency;

    @JacksonXmlText
    private BigDecimal amount;
}
~~~

If you use `JacksonXmlProperty(isAttribute = true)` for `amount`, the output becomes:

~~~xml
<price currency="VND" amount="250000"/>
~~~

That is a different schema. Choose annotations based on the XML structure required by the partner.

## 36. XML Can Have Repeated Elements with the Same Name

JSON arrays represent lists explicitly:

~~~json
{
  "phoneNumbers": [
    "0900000001",
    "0900000002"
  ]
}
~~~

XML can use:

~~~xml
<contact>
    <phoneNumber>0900000001</phoneNumber>
    <phoneNumber>0900000002</phoneNumber>
</contact>
~~~

XML does not need separate array syntax. Repeating elements with the same name within the same parent represents multiple values.

Jackson XML needs to know the Java property is a collection and how to name the element. If there is only one item, the XML may still contain just one `phoneNumber` element; the reader still needs to know the property is a `List` rather than a scalar.

This is a good reason to declare complete Java types and clear collection annotations.

## 37. XML Wrappers and Nested Collection Structures

A collection can have a wrapper:

~~~xml
<contact>
    <phoneNumbers>
        <phoneNumber>0900000001</phoneNumber>
        <phoneNumber>0900000002</phoneNumber>
    </phoneNumbers>
</contact>
~~~

Or no wrapper:

~~~xml
<contact>
    <phoneNumber>0900000001</phoneNumber>
    <phoneNumber>0900000002</phoneNumber>
</contact>
~~~

The two shapes hold the same data but have different schemas. With `JacksonXmlElementWrapper`, specify `useWrapping` explicitly so as not to rely on the module default.

## 38. Configuring the Module's Default Wrapper

Jackson XML has a mechanism to configure default collection wrapping through `JacksonXmlModule`. If a project needs a shared convention, you can configure the module before creating `XmlMapper`.

Example:

~~~java
JacksonXmlModule module = new JacksonXmlModule();
module.setDefaultUseWrapper(false);

XmlMapper xmlMapper = new XmlMapper(module);
~~~

This setting affects how collections without dedicated wrapper annotations are represented. Annotations on properties can explicitly specify wrapper or non-wrapper as needed.

For important XML contracts, declaring `JacksonXmlElementWrapper` directly on properties is usually easier to read and less dependent on global configuration.

## 39. Root Element and XML Documents

An XML document has a single document element. A JSON value can be an array or scalar at the root, whereas XML needs an element enclosing the content.

JSON root array:

~~~json
[
  {"id": 1},
  {"id": 2}
]
~~~

XML typically needs a wrapper:

~~~xml
<users>
    <user id="1"/>
    <user id="2"/>
</users>
~~~

When serializing a `List` directly with `XmlMapper`, the module may create a root/wrapper according to its XML mechanism and current configuration. If the contract requires a specific root name, create a wrapper class:

~~~java
@JacksonXmlRootElement(localName = "users")
public class Users {
    @JacksonXmlElementWrapper(useWrapping = false)
    @JacksonXmlProperty(localName = "user")
    private List<User> users;
}
~~~

A wrapper class clarifies the root element and repeated element name. It also avoids depending on how a particular version of the mapper handles root collections.

## 40. Complete Example: Mapping Order to XML

Model:

~~~java
@JacksonXmlRootElement(localName = "order")
public class Order {
    @JacksonXmlProperty(isAttribute = true, localName = "orderId")
    private String orderId;

    @JacksonXmlProperty(isAttribute = true, localName = "status")
    private String status;

    @JacksonXmlProperty(localName = "customer")
    private Customer customer;

    @JacksonXmlElementWrapper(localName = "items")
    @JacksonXmlProperty(localName = "item")
    private List<OrderItem> items;

    // Getters and setters
}
~~~

~~~java
public class Customer {
    @JacksonXmlProperty(isAttribute = true, localName = "id")
    private long id;

    @JacksonXmlProperty(localName = "name")
    private String name;

    // Getters and setters
}
~~~

~~~java
public class OrderItem {
    @JacksonXmlProperty(isAttribute = true, localName = "sku")
    private String sku;

    @JacksonXmlProperty(localName = "quantity")
    private int quantity;

    // Getters and setters
}
~~~

Illustrative XML:

~~~xml
<order orderId="ORD-100" status="PAID">
    <customer id="42">
        <name>Mai</name>
    </customer>
    <items>
        <item sku="BOOK-01">
            <quantity>2</quantity>
        </item>
        <item sku="PEN-02">
            <quantity>5</quantity>
        </item>
    </items>
</order>
~~~

In this example:

- `order` is the root element.
- `orderId` and `status` are attributes of `order`.
- `customer` is a child element.
- `id` is an attribute of `customer`.
- `name` is a child element of `customer`.
- `items` is the wrapper element.
- `item` is the repeated element inside the wrapper.
- `sku` is an attribute of each item.
- `quantity` is a child element of `item`.

The Java model and XML do not need the exact same count of classes or properties as XML nodes. Annotations determine how conversion occurs between them.

## 41. Reading and Writing XML with XmlMapper

Write:

~~~java
XmlMapper xmlMapper = new XmlMapper();

String xml = xmlMapper.writeValueAsString(order);
~~~

Read:

~~~java
Order restored = xmlMapper.readValue(xml, Order.class);
~~~

You can read from a file or stream:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    Order order = xmlMapper.readValue(input, Order.class);
}
~~~

~~~java
try (OutputStream output = Files.newOutputStream(path)) {
    xmlMapper.writeValue(output, order);
}
~~~

`XmlMapper` still uses Jackson's exceptions and databind machinery. XML syntax errors, type mapping errors, I/O errors, and configuration errors need to be distinguished just like when working with JSON, even though XML parser exceptions may differ from JSON parser exceptions.

## 42. A Property Can Use Different Names in JSON and XML

There are cases where a JSON API uses camelCase while an XML schema uses hyphenated or uppercase names. JSON and XML annotations can be combined so the same Java model serves both formats, though annotation introspection and the Jackson version must be tested.

Example:

~~~java
public class User {
    @JsonProperty("displayName")
    @JacksonXmlProperty(localName = "display-name")
    private String displayName;
}
~~~

JSON:

~~~json
{
  "displayName": "Mai"
}
~~~

XML:

~~~xml
<User>
    <display-name>Mai</display-name>
</User>
~~~

This is a benefit of decoupling the Java model from wire format names. However, when the two contracts evolve independently or diverge more deeply in structure, separate DTOs are usually easier to maintain.

## 43. Should You Share One DTO for JSON and XML?

Sharing is viable if:

- Business structures are relatively similar.
- Differences mainly involve property names or attribute/element representation.
- There is no complex mixed content.
- Collections and namespaces can be clearly described with annotations.
- Both contracts evolve together or are tightly governed.

Separate DTOs are preferable if:

- XML has many specialized attributes, namespaces, or wrappers.
- JSON has a significantly different object/array shape.
- XML has mixed content or strict schema sequences.
- The two systems have different semantics.
- Format annotations make the Java class hard to read or cause conflicts.

One option is a shared domain model and two DTO layers at the boundaries:

~~~text
              Domain model
               /       \
              v         v
        JSON DTO      XML DTO
              |         |
         ObjectMapper  XmlMapper
              |         |
              v         v
          JSON API    XML partner
~~~

Separate DTOs clarify each format's contract and prevent XML annotations from dictating JSON API design.

## 44. Do JSON Annotations Work with XmlMapper?

Jackson XML builds on Jackson Databind, so many common annotations like `JsonProperty`, `JsonIgnore`, `JsonCreator`, and `JsonInclude` can be used in XML mapping.

However:

- `JsonProperty` primarily describes property names in Databind; the XML module also has its own `localName`/`namespace`.
- `JsonIgnore` can exclude a property from both JSON and XML if the same model is shared.
- `JsonInclude` affects inclusion, though null/empty representation in XML must be verified separately.
- `JsonTypeInfo` can participate in polymorphic mapping, though XML shape differs from JSON.
- Dedicated XML annotations control attributes, wrappers, text, and roots.

Do not assume every JSON annotation has an equivalent meaning in XML. Inspect the XML output and test deserialization using `XmlMapper` itself.

## 45. Do Not Use JSON ObjectMapper to Read XML

JSON `ObjectMapper` and `XmlMapper` have different parsers/generators:

~~~java
ObjectMapper jsonMapper = new ObjectMapper();
XmlMapper xmlMapper = new XmlMapper();
~~~

JSON:

~~~java
User user = jsonMapper.readValue(json, User.class);
~~~

XML:

~~~java
User user = xmlMapper.readValue(xml, User.class);
~~~

Do not call the JSON `ObjectMapper` expecting it to automatically recognize XML. XML has document syntax and namespaces different from the JSON grammar.

If an application supports both formats, identify the media type or source format first and pick the corresponding mapper. Do not guess the format by trying to parse sequentially if the protocol already supplies `Content-Type`.

## 46. XML Declaration and Encoding

An XML document may have a declaration:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
~~~

The declaration describes the XML version and encoding. JSON has no equivalent declaration inside the document content; encoding is usually defined by the protocol or byte transport.

When writing XML for a partner, check:

- Whether an XML declaration is required.
- Whether the encoding must be UTF-8 or another encoding.
- Whether the output stream and declaration are consistent.
- Whether a BOM is expected per integration requirements.

When reading from an `InputStream`, the XML parser can rely on the byte order mark and declaration to determine encoding. When reading from a `Reader`, the application has already decoded bytes into characters and is responsible for choosing the right charset.

Do not simply convert an XML string to bytes using the JVM's default charset. Use UTF-8 explicitly if the contract requires UTF-8.

## 47. XML Comments and Processing Instructions Are Not Normal POJO Properties

XML can contain comments:

~~~xml
<!-- generated by billing service -->
<invoice>
    <id>INV-100</id>
</invoice>
~~~

And processing instructions:

~~~xml
<?xml-stylesheet type="text/xsl" href="invoice.xsl"?>
~~~

These nodes belong to the XML document structure, but do not automatically become ordinary properties of a JavaBean. If an application must preserve comments, processing instructions, or lexical details, POJO databinding may not suffice.

Use an appropriate parser/tree API or handle the XML document directly if non-business nodes must be kept.

## 48. XML Schemas and Mandatory Ordering

An XSD can specify a sequence:

~~~xml
<xs:sequence>
    <xs:element name="id" type="xs:string"/>
    <xs:element name="name" type="xs:string"/>
    <xs:element name="active" type="xs:boolean"/>
</xs:sequence>
~~~

This requires child elements to appear in the order `id`, `name`, `active` in schema-valid XML.

Jackson `XmlMapper` does not automatically replace a full XSD validator. It focuses on parsing/generating XML and mapping data. If you need to confirm that a document complies with an XSD, run a separate XML Schema validator after serialization or before binding as appropriate in the pipeline.

For instance, Java might produce well-formed XML that is still invalid against the XSD due to a missing required element, wrong order, or wrong namespace.

## 49. Well-Formed XML vs. Valid XML

A well-formed document follows XML syntax:

- Has a single root element.
- Opening/closing tags match.
- Attributes are enclosed in quotes.
- Elements nest properly.
- Names and characters follow XML rules.

An XSD-valid document must also satisfy the schema:

- Required elements are present.
- Data types match.
- Cardinality is correct.
- Element order is right if a sequence requires it.
- Attributes and namespaces are correct.

`XmlMapper` can read well-formed XML that violates an XSD if the Java type permits the mapping. If the contract requires schema validation, run a separate validation step.

## 50. XML Tree Model and JsonNode

Jackson has the `JsonNode` tree model. `XmlMapper` can also read XML into a Jackson tree:

~~~java
JsonNode root = xmlMapper.readTree(xml);
~~~

This tree is still Jackson's node model, not a full XML DOM. How attributes, repeated elements, text, and namespaces are represented in the tree depends on the Jackson XML module's rules.

For example, when XML has multiple elements with the same name, the module may represent them as an array-like node. Attributes and text may follow module-specific conventions. Therefore, do not guess internal keys inside `JsonNode` without inspecting the output on the version in use.

If you need to work with XML by QName, node type, comments, or mixed content, DOM/StAX usually express the XML model more directly and clearly.

## 51. How Do DOM and StAX Differ from XmlMapper?

`XmlMapper` is suitable when you want to map XML into POJOs in a way similar to JSON Databind.

DOM builds a document tree in memory:

- Easy to access any node.
- Can modify document structure.
- Can consume significant memory for large files.

StAX is a streaming/event API:

- Reads or writes sequentially.
- Suitable for large documents.
- Can handle mixed content and node order clearly.
- Requires writing more detailed event-handling logic.

Choices:

| Need | Suitable Tool |
|---|---|
| Structured XML mapped to DTOs | `XmlMapper` |
| XML tree for querying/editing many nodes | DOM |
| Large files or sequential processing | StAX |
| Complex mixed content needing text/element order | StAX or DOM |
| XSD verification needed | XML Schema Validator with appropriate parser |

Do not force every XML document into POJOs if its nature is actually markup-oriented document content.

## 52. Can an XML Attribute and Element Share the Same Name?

An element can have an attribute and a child element with the same local name:

~~~xml
<item code="A1">
    <code>Display code</code>
</item>
~~~

Syntactically in XML, the `code` attribute and the `code` child element are two different nodes. In a Java class, mapping two properties with the same `localName` can cause conflicts or require careful configuration.

If a schema has such a structure, use Java properties with distinct names and explicit XML annotations. Then test how the Jackson XML version handles that metadata; if it cannot be expressed cleanly, a custom serializer/deserializer or StAX may be more suitable.

## 53. An Element Can Have Both Attributes and Child Elements

Example:

~~~xml
<product sku="BOOK-01" category="books">
    <name>Jackson Guide</name>
    <price currency="VND">250000</price>
</product>
~~~

`Product` has `sku` and `category` attributes, as well as `name` and `price` child elements. `Price` also has a `currency` attribute and text content.

Java model:

~~~java
public class Product {
    @JacksonXmlProperty(isAttribute = true)
    private String sku;

    @JacksonXmlProperty(isAttribute = true)
    private String category;

    @JacksonXmlProperty(localName = "name")
    private String name;

    @JacksonXmlProperty(localName = "price")
    private Price price;
}
~~~

~~~java
public class Price {
    @JacksonXmlProperty(isAttribute = true)
    private String currency;

    @JacksonXmlText
    private BigDecimal amount;
}
~~~

Every element can combine attribute metadata with text or child elements. This is not equivalent to a simple JSON property without an explicit conversion convention.

## 54. Handling Hyphenated XML Names

XML names can use hyphens:

~~~xml
<customer-info>
    <first-name>Mai</first-name>
    <last-name>Nguyen</last-name>
</customer-info>
~~~

Java conventions usually use camelCase. You can map it as:

~~~java
@JacksonXmlRootElement(localName = "customer-info")
public class CustomerInfo {
    @JacksonXmlProperty(localName = "first-name")
    private String firstName;

    @JacksonXmlProperty(localName = "last-name")
    private String lastName;
}
~~~

Do not assume a JSON naming strategy like `SNAKE_CASE` will automatically generate every XML name expected by the schema. When an XML contract uses specialized names, explicit `localName` annotations are easier to control.

## 55. Namespaces and Property Names During Deserialization

When reading XML, prefixes are not stable identifiers. For example, two documents:

~~~xml
<s:order xmlns:s="urn:shop">
    <s:id>100</s:id>
</s:order>
~~~

~~~xml
<ord:order xmlns:ord="urn:shop">
    <ord:id>100</ord:id>
</ord:order>
~~~

Both use the same namespace URI `urn:shop` and local names `order`/`id`. A compliant reader cares about the expanded name, not the prefix string.

When using `JacksonXmlRootElement` and `JacksonXmlProperty`, declare the necessary namespace URI. Test with documents using different prefixes to verify that the reader does not depend on a specific prefix alias.

## 56. Do Not Equate XML Attributes with the JsonProperty Annotation

`JsonProperty` specifies a property name in the Databind mechanism. It does not automatically turn a property into an XML attribute.

Example:

~~~java
public class User {
    @JsonProperty("user_id")
    private long id;
}
~~~

With JSON, the key can be `user_id`. With XML, the property still needs an XML annotation if you want it to be an attribute:

~~~java
public class User {
    @JsonProperty("user_id")
    @JacksonXmlProperty(isAttribute = true, localName = "userId")
    private long id;
}
~~~

JSON and XML can use two different names while mapping to the same Java field `id`. Test both mappers because annotations and property introspection can interact.

## 57. XML Polymorphism Differs from JSON Polymorphism

JSON typically puts the type discriminator inside the object:

~~~json
{
  "kind": "card",
  "amount": 250000
}
~~~

XML can use an attribute:

~~~xml
<payment kind="card">
    <amount>250000</amount>
</payment>
~~~

Or use an element:

~~~xml
<payment>
    <kind>card</kind>
    <amount>250000</amount>
</payment>
~~~

These two XML structures are different. When using `JsonTypeInfo` with `XmlMapper`, verify the shape of the type metadata generated by the XML module and what the partner's reader expects. If the XML schema has a specific discriminator attribute, you may need to configure XML type properties/annotations or a custom type resolver.

Do not extrapolate that `include = PROPERTY` in JSON will always create the exact same property shape in XML. Write actual XML tests for each subtype.

## 58. XML Element Ordering and Collection Ordering

A collection in XML is typically represented by repeated elements. Element order can carry meaning:

~~~xml
<steps>
    <step>Validate</step>
    <step>Authorize</step>
    <step>Capture</step>
</steps>
~~~

A Java `List` preserves element order, so Jackson can write in list order. Do not use a `Set` if order in the XML is meaningful.

For object properties, pay attention to child element order if the XSD uses a `sequence`. You can use `JsonPropertyOrder` or an appropriate sorting mechanism to guarantee output order.

## 59. XML Attribute Order Should Not Carry Meaning

Two start tags:

~~~xml
<user id="42" active="true"/>
~~~

~~~xml
<user active="true" id="42"/>
~~~

Are equivalent in XML. Attribute order does not carry semantic meaning the way child element order does in a sequence.

Therefore, XML tests should not fail just because the writer changes attribute order, unless testing a legacy system with non-standard behavior and special requirements.

## 60. XML Parsers and Data Source Security

XML has features such as DTDs and entities. When reading XML from untrusted sources, ensure the parser is configured according to the application's security policy, especially regarding external entities and external resource access.

Jackson XML uses a StAX implementation underneath. Security behavior can depend on the StAX provider and factory configuration. Do not assume all runtimes share the same defaults.

For untrusted data:

- Use an updated parser library version.
- Verify DTD/external entity configuration per the StAX provider.
- Do not allow XML documents to arbitrarily access local files or external URLs.
- Limit size, depth, and processing time if sources can impose heavy load.
- Test using the production runtime configuration.

This is parser configuration at the XML layer, separate from choosing whether a property is an attribute or element, yet essential to examine whenever XML enters the system.

## 61. Testing XML by Structure Rather Than Raw Strings

Raw XML string comparisons are easily affected by:

- Whitespace and line breaks.
- Attribute order.
- Namespace prefixes.
- XML declarations.
- Text escaping style.
- How the writer chooses prefixes.

If the contract does not require byte-for-byte equality, parse the XML and inspect nodes:

~~~java
DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);

DocumentBuilder builder = factory.newDocumentBuilder();
Document document = builder.parse(
    new InputSource(new StringReader(xml))
);

Element root = document.getDocumentElement();
assertEquals("order", root.getLocalName());
assertEquals("ORD-100", root.getAttribute("orderId"));
~~~

In real applications, parsers used in tests must also be configured securely and namespace-aware. For namespaced XML, verify `localName` and namespace URI instead of only `tagName`.

## 62. Round-Trip Testing XML

A basic test:

~~~java
Order original = createOrder();

String xml = xmlMapper.writeValueAsString(original);
Order restored = xmlMapper.readValue(xml, Order.class);

assertEquals(original.getOrderId(), restored.getOrderId());
assertEquals(original.getStatus(), restored.getStatus());
assertEquals(
    original.getItems().size(),
    restored.getItems().size()
);
~~~

Round-trip tests verify the mapper can read its own output. However, that alone is not enough to prove compatibility with a partner's XML. Both directions can fail in the same way.

Add XML fixtures supplied by the partner or sample XML matching the XSD:

~~~java
Order order = xmlMapper.readValue(partnerFixture, Order.class);
~~~

Then verify properties, namespaces, attributes, collections, and text values are correct.

## 63. Testing Attributes and Elements Separately

If the schema requires `id` to be an attribute:

~~~java
JsonNode tree = xmlMapper.readTree(xml);
~~~

The tree model can help check output at the Jackson level, though attribute representation in the tree has its own conventions. For XML contracts, DOM or XPath is often clearer:

~~~java
XPath xpath = XPathFactory.newInstance().newXPath();
String id = xpath.evaluate("/user/@id", document);
String name = xpath.evaluate("/user/name/text()", document);
~~~

Tests confirm:

- `id` appears as an attribute.
- `name` appears as a child element.
- There is no unintended `id` child element.
- Namespaces are correct if present.

## 64. Testing Wrapped and Unwrapped Collections

With a wrapper:

~~~xml
<user>
    <roles>
        <role>ADMIN</role>
        <role>EDITOR</role>
    </roles>
</user>
~~~

Tests should confirm there is a `roles` node and `role` nodes inside it.

With unwrapped:

~~~xml
<user>
    <role>ADMIN</role>
    <role>EDITOR</role>
</user>
~~~

Tests should confirm the `role` nodes are direct children of `user` with no `roles` wrapper.

Test lists with 0, 1, and multiple items. The single-item case is especially important because some XML tools or schemas may misinterpret it if the reader does not know the property is a collection.

## 65. Testing Namespaces by URI

With namespaces, check:

~~~java
assertEquals("urn:shop", root.getNamespaceURI());
assertEquals("order", root.getLocalName());
~~~

Do not only do:

~~~java
assertEquals("s:order", root.getTagName());
~~~

because the prefix can change while the namespace URI remains unchanged.

Include fixtures using different prefixes with the same namespace URI to confirm the reader recognizes expanded names properly.

## 66. Testing Null, Empty, and Missing

For an XML property that may be absent, empty, or nil, create separate fixtures:

~~~xml
<user/>
~~~

~~~xml
<user>
    <name/>
</user>
~~~

~~~xml
<user xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
    <name xsi:nil="true"/>
</user>
~~~

Verify that the Java property receives `null`, empty string, or default per the contract. If distinguishing all states is necessary, a DTO/data type representing presence separately may be needed rather than just a nullable String.

## 67. Common XML Mapping Errors

| Symptom | Common Cause | How to Handle |
|---|---|---|
| Wrong root element name | Relying on class name/default | Use `JacksonXmlRootElement` |
| Property becomes element when schema needs attribute | `isAttribute` not set | Use `JacksonXmlProperty(isAttribute = true)` |
| Collection has extra or missing wrapper | Default wrapping differs from contract | Declare `JacksonXmlElementWrapper` explicitly |
| Wrong item name | Configured only the wrapper | Set `JacksonXmlProperty` for items |
| Text created as child element | Missing `JacksonXmlText` | Map text content properly |
| Unexpected namespace prefix | Confusing prefix with namespace URI | Verify URI/local name |
| XML reads fine but fails XSD | Wrong order, namespace, or cardinality | Validate with XSD |
| Reader drops unknown fields | POJO retains only declared properties | Use `JsonNode`, extension map, or parser tree |
| Mixed content loses order | POJO cannot express interleaved text/elements | Use StAX/DOM or custom mapping |
| Null and empty merged into one | XML representation not defined | Test missing/empty/`xsi:nil` |

## 68. Workflow for Designing XML DTOs

When given an XML schema or sample XML, analyze in order:

1. Identify the root element and namespace URI.
2. List direct child elements.
3. List attributes of each element.
4. Identify which elements contain direct text.
5. Determine whether collections use wrappers or repeated siblings.
6. Note child element order if the schema has a sequence.
7. Identify the namespace of each element and attribute.
8. Distinguish missing elements, empty elements, and `xsi:nil`.
9. Determine scalar types and lexical formats.
10. Check for mixed content, comments, or nodes requiring preservation.
11. Choose POJO/`XmlMapper` or DOM/StAX.
12. Write fixture tests for both reading and writing.

Diagram for analyzing an element:

~~~text
XML Element
    |
    +--> Attribute?
    |       |
    |       +--> Java property with isAttribute = true
    |
    +--> Child element?
    |       |
    |       +--> Nested Java property/POJO
    |
    +--> Repeated child?
    |       |
    |       +--> List + wrapper or unwrapped
    |
    +--> Text content?
    |       |
    |       +--> JacksonXmlText
    |
    +--> Interleaved text and elements?
            |
            +--> Consider StAX/DOM/custom mapping
~~~

## 69. When Should You Choose a Separate XML DTO?

A dedicated DTO is often worthwhile if the XML structure differs greatly from the domain model:

~~~java
public class Order {
    private String id;
    private Customer customer;
    private List<OrderItem> items;
}
~~~

The domain model can be mapped to an XML DTO:

~~~java
@JacksonXmlRootElement(localName = "PurchaseOrder")
public class PurchaseOrderXml {
    @JacksonXmlProperty(isAttribute = true, localName = "OrderNo")
    private String orderNumber;

    @JacksonXmlProperty(localName = "Buyer")
    private BuyerXml buyer;

    @JacksonXmlElementWrapper(localName = "Lines")
    @JacksonXmlProperty(localName = "Line")
    private List<OrderLineXml> lines;
}
~~~

A service converts the domain model into the XML DTO and then uses `XmlMapper`. Domain classes do not need to carry annotations of a partner's schema.

Separate DTOs also prevent XML annotations from accidentally altering JSON output if the same class were used with `ObjectMapper`.

## 70. Distinguishing Mapping from XML Schema Validation

`XmlMapper` handles conversion between XML and Java. It does not automatically guarantee all of a partner's XSD rules are checked.

For example, an XSD might stipulate:

- Element `orderId` is required.
- Attribute `status` accepts only a specific set of values.
- `items` must have at least one item.
- `quantity` must be a positive integer.
- `price` must appear before `tax`.
- Element `customer` belongs to namespace `urn:customer`.

A Java DTO can receive well-formed XML that misses an XSD rule. If validation is needed, use `javax.xml.validation` or the JDK's corresponding XML Schema API:

~~~java
SchemaFactory schemaFactory =
    SchemaFactory.newInstance(XMLConstants.W3C_XML_SCHEMA_NS_URI);

Schema schema = schemaFactory.newSchema(xsdPath.toFile());
Validator validator = schema.newValidator();
validator.validate(new StreamSource(new StringReader(xml)));
~~~

After validation succeeds, `XmlMapper` can bind the XML into POJOs. Alternatively, organize the pipeline so the same byte source is safely parsed/validated before databinding.

## 71. Do Not Use Annotations to Mask an Unsuitable Schema

If a partner's XML uses mixed content or complex node ordering, piling annotations onto a POJO can make the model hard to follow while still failing to preserve the full document.

Example:

~~~xml
<paragraph>
    Intro
    <emphasis>important</emphasis>
    continuation
    <link href="https://example.test">details</link>
    ending
</paragraph>
~~~

This is markup document content with text/element ordering. If the application needs to keep content intact for editing or replay, DOM/StAX or a dedicated node model is usually more suitable.

## 72. Choosing Between JSON and XML Based on the Integration Contract

JSON is often convenient for application APIs because:

- Object/array structures are clear.
- Scalar types are represented directly.
- It maps easily with JavaScript and modern web APIs.
- It has less syntax for common object data.

XML is often appropriate when:

- Partner systems already have an XSD or SOAP/XML contract.
- Namespaces are a major part of the schema.
- Attributes and elements are needed per document structure.
- Mixed content or markup is present.
- The integration ecosystem mandates XML.

Do not choose XML just because attributes can be represented, or choose JSON just because POJO mapping is simpler. Use the format required by the protocol and consuming systems.

## 73. Practical Principles

- Treat JSON objects and XML elements as two different data models.
- Specify the root element with `JacksonXmlRootElement` when the contract requires a stable name.
- Use `JacksonXmlProperty` to set local names, namespaces, and distinguish attributes.
- Only use `isAttribute` for scalar values suitable for XML attributes.
- Use `JacksonXmlText` for direct text content of an element.
- Use `JacksonXmlElementWrapper` to control collection wrappers.
- Name items with `JacksonXmlProperty`.
- Declare namespace URIs instead of relying on specific prefixes.
- Distinguish attribute namespaces from element default namespaces.
- Check child element order if the XSD uses a sequence.
- Distinguish missing, empty, and `xsi:nil`.
- Do not assume `JsonInclude` behaves identically in XML as in JSON across all cases.
- Do not use `JsonProperty` as a substitute for attribute/element configuration.
- Use separate XML DTOs when schemas differ significantly from domain or JSON models.
- Use DOM/StAX for mixed content, complex node order, or large documents.
- Validate XSD separately if required by the contract.
- Test output with a parser/XML tree and verify namespace URIs/local names.
- Use partner fixtures to verify the deserialization direction.
- Configure encoding and safe parser settings according to the XML source.

JSON describes data with objects, properties, and arrays; XML describes documents with elements, attributes, text, and namespaces. `XmlMapper` lets Jackson map XML into Java, yet does not erase the differences between the two models. By explicitly identifying which properties are attributes, elements, text, or collections, declaring namespaces and wrappers clearly, and testing against the actual XML schema, your DTOs will accurately reflect the contract instead of merely producing XML that looks valid.
