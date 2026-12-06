# Handling Missing Elements, Multiple Results, and XPath Type Conversions

## 1. Why Must XPath Handling Start with "Result Cardinality"?

In **contract-first** **Spring Web Services (Spring-WS)**, the XSD/WSDL strictly specifies which elements a SOAP Body may contain, which are required, how many times they may repeat, and what data types they use. JAXB is the common choice for mapping XML to Java objects, yet some cases require **reading XML directly** via DOM/XPath: inspecting a node in a SOAP Header, handling a legacy partner payload, extracting a handful of fields, or inspecting a message before forwarding it to another processor.

XPath selects nodes concisely, yet an apparently simple statement like:

```java
String status = xpath.evaluate("./ord:status", orderElement);
```

can mask three distinct cases: *missing element*, *empty element*, and *multiple elements where only one is being read*. When converting to `double` or `boolean`, XPath 1.0's automatic coercion can easily introduce business bugs.

This lesson addresses three questions:

1. **Missing elements:** how do we distinguish absent, empty string, whitespace, and `xsi:nil="true"`?
2. **Multiple results:** when should we use `NodeList`, check cardinality, preserve order, and avoid reading only the first element?
3. **Type conversion:** how do XPath's `String`, `Double`, and `Boolean` values differ from XSD types such as `xs:decimal`, `xs:boolean`, `xs:date`, and Java's `BigDecimal`?

The material applies to Java JAXP XPath, DOM, and Spring-WS `@XPathParam`. It also connects to XSD validation, SOAP Faults, XML security, and interoperability testing, because syntactically valid XML is not automatically contract-compliant.

### Learning Outcomes

After completing this lesson, you will be able to:

- Configure namespace-aware XPath and use relative/absolute paths appropriately.
- Request `NODE` when expecting a single node and `NODESET` when multiple nodes are possible.
- Distinguish **absent / nil / empty / text** without losing information.
- Safely convert monetary amounts and quantities; detect `NaN` and misconverted booleans.
- Write a defensive XML reader with resource limits and schema validation.
- Use `@XPathParam` where appropriate without blindly relying on automatic type conversion for sensitive business data.
- Build a test matrix covering 0/1/N results, namespaces, XPath injection, XXE, and SOAP Faults.

## 2. Sample Data: Three Orders, Three States of `note`

Suppose the application receives a `SearchOrdersResponse` XML payload inside the SOAP Body:

```xml
<ord:SearchOrdersResponse
    xmlns:ord="https://example.org/orders/v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <ord:order>
    <ord:id>ORD-000123</ord:id>
    <ord:amount currency="VND">249000.00</ord:amount>
    <ord:paid>true</ord:paid>
    <ord:note xsi:nil="true"/>
  </ord:order>
  <ord:order>
    <ord:id>ORD-000124</ord:id>
    <ord:amount currency="USD">12.50</ord:amount>
    <ord:paid>false</ord:paid>
    <ord:note/>
  </ord:order>
  <ord:order>
    <ord:id>ORD-000125</ord:id>
    <ord:amount currency="VND">100000.00</ord:amount>
    <ord:paid>1</ord:paid>
    <!-- No note element -->
  </ord:order>
</ord:SearchOrdersResponse>
```

In this example, `ord:order` repeats three times. The first order's `note` carries `xsi:nil`; the second has an empty `note`; the third omits `note` completely. These are **three distinct data states** and often demand distinct business rules.

### 2.1. Corresponding XSD Definition

An excerpt of the XML Schema 1.0 contract could be written as:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="https://example.org/orders/v1"
           targetNamespace="https://example.org/orders/v1"
           elementFormDefault="qualified"
           attributeFormDefault="unqualified">

  <xs:complexType name="AmountType">
    <xs:simpleContent>
      <xs:extension base="xs:decimal">
        <xs:attribute name="currency"
                      type="xs:token"
                      use="required"/>
      </xs:extension>
    </xs:simpleContent>
  </xs:complexType>

  <xs:complexType name="OrderType">
    <xs:sequence>
      <xs:element name="id" type="xs:string"/>
      <xs:element name="amount" type="tns:AmountType"/>
      <xs:element name="paid" type="xs:boolean"/>
      <xs:element name="note"
                  type="xs:string"
                  minOccurs="0"
                  nillable="true"/>
    </xs:sequence>
  </xs:complexType>

  <xs:element name="SearchOrdersResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="order"
                    type="tns:OrderType"
                    minOccurs="0"
                    maxOccurs="unbounded"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

Key rules:

| Declaration | Meaning in XML |
|---|---|
| `order minOccurs="0" maxOccurs="unbounded"` | List may be empty or contain many orders |
| `id`, `amount`, `paid` default `minOccurs="1"` | Every order must contain exactly one of each element |
| `note minOccurs="0"` | The `note` element may be omitted |
| `note nillable="true"` | When present, `note` may carry `xsi:nil="true"` |
| `paid type="xs:boolean"` | Valid lexical values include `true`, `false`, `1`, `0` |
| `amount` extends `xs:decimal` | Text content is a decimal number, with attribute `currency` |
| `attributeFormDefault="unqualified"` | Local attribute `currency` in XML instances has no namespace prefix |

**Intentional boundary:** the schema above illustrates cardinality and types; it does not yet constrain `id` patterns, `currency` enums, or non-negative amounts. When those rules are needed, add XSD facets and manage contract changes—never claim a Java parser alone enforces all business policies.

## 3. XPath Context and Namespaces: Target the Right Node Before Reading Values

Standard Java JAXP XPath uses **XPath 1.0** semantics. With namespaced XML, an element's identity is not just its local name: the root QName is `{https://example.org/orders/v1}SearchOrdersResponse`.

If the context node is the **Document**, an absolute path can be:

```xpath
/ord:SearchOrdersResponse/ord:order
```

If the context node is the `SearchOrdersResponse` element itself passed by Spring-WS to a handler, the relative path should be:

```xpath
./ord:order
```

If the context node is a single `ord:order` element, the path for its order ID is:

```xpath
./ord:id
```

**Do not casually use `//ord:order`**: it searches all descendants under the context and may match identically named elements inside nested structures. In contracts with nested data, short explicit relative paths are easier to control.

### 3.1. XPath Prefixes Are Independent of Prefixes in the XML

A document might use `ord:order`, `o:order`, or a default namespace with the same URI. An XPath expression using `ord` works as long as we register:

```text
XPath prefix "ord" -> https://example.org/orders/v1
```

The XML source does not need to use the literal prefix `ord`. However, if you write `./order` **without a prefix**, XPath 1.0 searches for an **unnamespaced** element, which will not match namespaced business SOAP data.

The local attribute `currency` in our sample has no namespace, so use `@currency`. Attribute `xsi:nil` belongs to the XML Schema Instance namespace, so use `@xsi:nil` after registering prefix `xsi`.

### 3.2. Avoid `local-name()` as a Default Workaround

An expression like:

```xpath
//*[local-name()='order']
```

can match `order` elements from **other** namespaces; dropping the namespace constraint increases the risk of reading wrong data. Only consider `local-name()` for a defined compatibility strategy paired with explicit namespace checks. Use QNames by default.

### 3.3. Positional `[1]` Semantics

In XPath 1.0:

```xpath
(/ord:SearchOrdersResponse/ord:order)[1]
```

selects **the first order** across the entire result set. Meanwhile:

```xpath
//ord:order[1]
```

can select **the first `order` under each distinct parent** because predicates bind per step; it is not a general way to say "take the first overall match". When processing all orders, **do not attach `[1]`**.

## 4. Which Return Type Should You Request from Java XPath?

Java provides `javax.xml.xpath.XPath`, `XPathExpression`, and return types declared in `XPathConstants`. Even though JAXB in Spring Boot 3 uses `jakarta.xml.bind`, **XPath remains in the JDK's `javax.xml.xpath`**, not `jakarta.xml.xpath`.

| `XPathConstants` | Typical Java Object | When to Use |
|---|---|---|
| `NODE` | `org.w3c.dom.Node` or `null` | Need a single node and want to test whether it exists |
| `NODESET` | `org.w3c.dom.NodeList` | 0/1/many nodes possible; need to iterate or check count |
| `STRING` | `java.lang.String` | Cardinality already verified or evaluating an XPath string expression |
| `NUMBER` | `java.lang.Double` | XPath 1.0 `number()` math; **never use directly for currency** |
| `BOOLEAN` | `java.lang.Boolean` | Existence checks `boolean(node-set)`, XPath conditions, or explicit comparisons |

### 4.1. What Happens When the Result Is Empty?

Suppose an `ord:order` has no `note`:

```java
Node n = (Node) xpath.evaluate(
    "./ord:note", order, XPathConstants.NODE);        // null

NodeList list = (NodeList) xpath.evaluate(
    "./ord:note", order, XPathConstants.NODESET);     // length == 0

String text = (String) xpath.evaluate(
    "./ord:note", order, XPathConstants.STRING);      // ""

Double value = (Double) xpath.evaluate(
    "./ord:note", order, XPathConstants.NUMBER);      // NaN

Boolean exists = (Boolean) xpath.evaluate(
    "boolean(./ord:note)", order, XPathConstants.BOOLEAN); // false
```

For a `note` that **exists yet is empty**, `NODE` is **non-null** and `NODESET` has length 1, yet `STRING` still returns `""`. For `note xsi:nil="true"`, text content may also be `""`. Reading `String` alone conflates all three.

**Key conclusion:** whenever business semantics depend on element presence, fetch `NODE`/`NODESET` **before** reading text.

### 4.2. Coercing Multiple Results to a Scalar

In XPath 1.0, converting a node-set to a string takes the **string-value of the first node in document order**. Converting a node-set to a number parses that string into a number, yielding `NaN` for non-numeric text.

Example:

```java
String firstId = (String) xpath.evaluate(
    "./ord:order/ord:id", responseRoot, XPathConstants.STRING);
```

The result is `ORD-000123`, **not all three order IDs combined**. For a search response, reading a scalar silently drops the remaining orders.

**Rule:** use `NODESET` for collections; for a single-valued field, verify the node count is exactly 1 before reading text.

### 4.3. `BOOLEAN` Does Not Read an Element's Lexical Boolean Content

A dangerous mistake:

```java
Boolean paid = (Boolean) xpath.evaluate(
    "boolean(./ord:paid)", order, XPathConstants.BOOLEAN);
```

If `paid` exists with text `false`, this **still returns `true`**. That expression asks **whether the element exists**, not **whether it contains boolean true**.

You could write an explicit XPath comparison:

```xpath
normalize-space(./ord:paid) = 'true' or
normalize-space(./ord:paid) = '1'
```

However, that comparison returns `false` both for valid `false` and for invalid values. When clear error reporting is needed, read the text, validate the lexical value, and convert in Java as shown in Section 8/9.

## 5. Creating a Namespace-Aware DOM Parser That Blocks XXE

In Spring-WS, incoming SOAP messages are typically already parsed into XML by the framework before reaching the endpoint; not every handler needs its own DOM parser. However, when reading XML from files, integration adapters, or unit tests, use a hardened parser.

Java 17+ example:

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

public final class SafeXml {
    private SafeXml() {}

    public static Document parse(InputStream input) throws Exception {
        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl", true);
        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities", false);
        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities", false);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        return factory.newDocumentBuilder().parse(input);
    }
}
```

This example **fails closed**: if an XML parser/provider does not support a required security setting, it raises a configuration error instead of silently parsing unprotected XML. Test which features/properties are actually supported on your JDK/provider stack.

Also enforce protections outside the parser:

- Cap SOAP/HTTP body size, element count, nesting depth, and processing time at the gateway/server.
- Never fetch DTDs, external entities, or schema imports from untrusted locations.
- Never re-parse the entire Envelope just to read a few child elements when Spring-WS already gives you the payload XML.
- Never log raw XML containing personal data, credentials, or WS-Security headers.
- Enforce SOAP operation authorization and TLS/WS-Security verification separately; XPath does not secure messages on its own.

A hardened XML parser mitigates XXE, yet **does not replace XSD validation** or business validation.

## 6. Registering a `NamespaceContext` for XPath

JAXP does not infer prefixes like `ord` or `xsi` from the expression unless registered. You can create a fresh `XPath` per request.

```java
import java.util.Collections;
import java.util.Iterator;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathFactory;

public final class OrderXPath {
    public static final String NS =
        "https://example.org/orders/v1";

    private OrderXPath() {}

    public static XPath create() {
        XPath xpath = XPathFactory.newInstance().newXPath();
        xpath.setNamespaceContext(new NamespaceContext() {
            @Override
            public String getNamespaceURI(String prefix) {
                if (prefix == null) {
                    throw new IllegalArgumentException("prefix");
                }
                return switch (prefix) {
                    case "ord" -> NS;
                    case "xsi" ->
                        XMLConstants.W3C_XML_SCHEMA_INSTANCE_NS_URI;
                    case "xml" -> XMLConstants.XML_NS_URI;
                    case "xmlns" -> XMLConstants.XMLNS_ATTRIBUTE_NS_URI;
                    default -> XMLConstants.NULL_NS_URI;
                };
            }

            @Override
            public String getPrefix(String uri) {
                if (NS.equals(uri)) return "ord";
                if (XMLConstants.W3C_XML_SCHEMA_INSTANCE_NS_URI.equals(uri))
                    return "xsi";
                if (XMLConstants.XML_NS_URI.equals(uri)) return "xml";
                if (XMLConstants.XMLNS_ATTRIBUTE_NS_URI.equals(uri))
                    return "xmlns";
                return null;
            }

            @Override
            public Iterator<String> getPrefixes(String uri) {
                String prefix = getPrefix(uri);
                return prefix == null
                    ? Collections.emptyIterator()
                    : Collections.singleton(prefix).iterator();
            }
        });
        return xpath;
    }
}
```

The code above targets Java 17+ using switch expressions. On older Java versions, replace with `if/else`; namespace semantics stay identical.

Key notes:

- The prefix in the expression is **an alias chosen by the XML reader code**; it need not match the XML source prefix.
- `XPath` is stateful (holding resolver/namespace context) and the JDK does not guarantee thread-safety/reentrancy. To stay safe, never share a mutable singleton `XPath` across request threads.
- Pre-compiled `XPathExpression` benefits repeated fixed queries, yet thread-safety depends on the provider; never assume it is safe for cross-thread sharing by default.
- For fixed expressions and small payloads, creating an `XPath` per call is readable and easy to test. If optimizing with caching, measure and write concurrency tests.

## 7. Multiple Results: Using `NODESET` and Checking Cardinality

### 7.1. Listing All Orders

Suppose `responseRoot` is the `Element` for `SearchOrdersResponse`:

```java
XPath xpath = OrderXPath.create();

NodeList orders = (NodeList) xpath.evaluate(
    "./ord:order",
    responseRoot,
    XPathConstants.NODESET
);

for (int i = 0; i < orders.getLength(); i++) {
    Element order = (Element) orders.item(i);
    String id = (String) xpath.evaluate(
        "./ord:id", order, XPathConstants.STRING);
    System.out.println(id);
}
```

Sample output:

```text
ORD-000123
ORD-000124
ORD-000125
```

Never call `orders.item(0)` when the contract permits multiple results and your goal is processing all of them. When `NodeList` has length 0, the loop does not execute; explicitly decide whether an empty list is valid or a business error.

DOM's `NodeList` **is not a Java Collections `List<Node>`**: it exposes `getLength()` and `item(i)`, not `stream()` or `get(i)`.

### 7.2. Constraining 0, 1, or N Results

| XSD/Contract Expectation | XPath Result | Appropriate Handling |
|---|---|---|
| Exactly 1 (`minOccurs=1`, `maxOccurs=1`) | `NODESET` length 0 | Report missing required element |
| Exactly 1 | `NODESET` length 2 | Report duplicate outside contract |
| 0 or 1 | 0 matches | **Absent** state, not empty string |
| 0 or 1 | 1 match | Process text/nil per metadata |
| 0 or N (collection) | 0 matches | Return empty collection if permitted by business logic |
| 0 or N | N matches | Iterate, validate each node, and enforce resource limits |
| At least 1 | 0 matches | Cardinality error; do not silently fall back |

**Never use `XPathConstants.NODE` as a shortcut for "get one" when the contract requires exactly one element**: if malformed input has two elements, taking the first hides the cardinality violation. Use `NODESET`, check length, then read.

### 7.3. The XPath `count()` Function

```java
Double count = (Double) xpath.evaluate(
    "count(./ord:order)",
    responseRoot,
    XPathConstants.NUMBER
);
```

The result is `3.0` as a `Double`, not an `int`. To iterate over results in practice, `NodeList#getLength()` is cleaner and avoids floating-point conversion. `count()` works well in predicates or small summaries, not as a substitute for payload size limits.

### 7.4. Filtering by Condition Without Dropping Multiple Results

```xpath
./ord:order[ord:paid='true' or ord:paid='1']
```

This returns all orders whose `paid` text matches either lexical value; read them with `NODESET`. However, if the field could be missing, padded with whitespace, or schema-invalid, validate structure/lexical form first. An XPath predicate only filters matches; **it does not flag other elements with invalid data**.

### 7.5. Selecting by Explicit Index

```xpath
./ord:order[position() = 2]
```

XPath positions are **1-based**, whereas `NodeList#item(i)` is **0-based**. Only index by position when the contract and domain define ordering; never use "first order" in place of a stable lookup key.

## 8. Absent, Empty, Nil, Whitespace: Four Distinct States

An optional element can appear in the following states:

| XML | Node Present? | Text | `xsi:nil` | Recommended Interpretation |
|---|---|---|---|---|
| No `note` | No | N/A | No | **ABSENT** |
| `<ord:note/>` | Yes | `""` | No | **EMPTY** |
| `<ord:note> </ord:note>` | Yes | Single space | No | **TEXT/WHITESPACE**, per policy |
| `<ord:note xsi:nil="true"/>` | Yes | Usually empty | True | **NIL** |
| `<ord:note>Afternoon delivery</ord:note>` | Yes | Text content | No | **VALUE** |

A schema declaring `minOccurs="0" nillable="true"` allows both **absent** and **nil**; it does not say they mean the same thing in business logic. `xsi:nil="true"` is valid only if the element is declared `nillable="true"` and satisfies other XSD constraints.

### 8.1. Do Not Read an Optional Element as `STRING` First

```java
// Insufficient when distinguishing absent from empty:
String note = xpath.evaluate("./ord:note", order);
```

Whether `note` is absent, empty, or nil, that expression returns `""`. Instead:

```java
NodeList found = (NodeList) xpath.evaluate(
    "./ord:note", order, XPathConstants.NODESET);

if (found.getLength() == 0) {
    // ABSENT
} else if (found.getLength() > 1) {
    throw new IllegalArgumentException("Duplicate note elements");
} else {
    Element noteElement = (Element) found.item(0);
    // Check xsi:nil before reading text.
}
```

### 8.2. Checking `xsi:nil` by Namespace

```java
String nil = noteElement.getAttributeNS(
    XMLConstants.W3C_XML_SCHEMA_INSTANCE_NS_URI, "nil");

boolean isNil = "true".equals(nil) || "1".equals(nil);
```

In XML Schema, lexical booleans are `true`, `false`, `1`, and `0`. For `xsi:nil`, `true` and `1` mean nil; `false` and `0` mean non-nil. If the attribute carries any other value, **reject it as schema-invalid XML** instead of silently treating it as false.

`getAttributeNS(...)` returns an empty string when the attribute is absent; if you need to distinguish "attribute absent" from "attribute present with empty string", use `hasAttributeNS(...)`.

### 8.3. Should You `trim()` Data?

Do not automatically trim every `xs:string`: whitespace may be meaningful. For `xs:token`, XML Schema normalizes whitespace using `collapse`, yet direct Java reading will not match schema-aware normalization automatically.

Best practices:

1. Preserve raw text when reading unless the contract requires normalization.
2. Apply type-specific rules: IDs might reject whitespace, while numbers might trim lexical input internally.
3. Distinguish **empty** (length 0) from **blank** (whitespace-only) when required by domain rules.
4. Rely on schema validation to verify contract lexical values rather than applying ad-hoc normalization that hides bugs.

## 9. XPath Type Conversions: Numbers, Booleans, Dates, and Enums

### 9.1. `NUMBER` Is `Double`, Not `BigDecimal`

```java
Double amount = (Double) xpath.evaluate(
    "./ord:amount", order, XPathConstants.NUMBER);
```

This returns a `Double`, prone to floating-point representation and precision errors. For money, **read the text from a verified element and parse with `BigDecimal`**:

```java
Element amountElement = requiredElement(
    xpath, order, "./ord:amount");

String lexical = amountElement.getTextContent().trim();
if (lexical.isEmpty()) {
    throw new IllegalArgumentException("Empty amount");
}

BigDecimal amount;
try {
    amount = new BigDecimal(lexical);
} catch (NumberFormatException e) {
    throw new IllegalArgumentException("Invalid decimal", e);
}
```

`requiredElement(...)` is the helper defined in Section 10. Using `BigDecimal` preserves decimal precision, yet **does not replace XSD validation**: Java's `BigDecimal` accepts some lexical forms disallowed by `xs:decimal` and does not enforce facets like `totalDigits`/`fractionDigits`/`minInclusive`.

When numeric values drive payment logic:

- Validate lexical format against XSD first.
- Use `BigDecimal` with explicit precision/scale and rounding policy.
- Validate currency, amount bounds, and business rules.
- Never parse with `Double.parseDouble` or `(double)` and convert back to `BigDecimal` expecting exact precision.

### 9.2. `NaN` Is Not a Safe "Missing Value"

When XPath `number()` receives non-numeric text or an empty node-set, XPath 1.0 returns `NaN` (*Not a Number*). In Java:

```java
Double n = (Double) xpath.evaluate(
    "number(./ord:amount)", order, XPathConstants.NUMBER);

if (n.isNaN() || n.isInfinite()) {
    throw new IllegalArgumentException(
        "Invalid numeric XPath result");
}
```

**Never** turn `NaN` into 0 and continue processing payments or totals. Nor should `Double.NaN` serve as a domain null sentinel. Distinguish missing elements from invalid lexical values before numeric conversion.

### 9.3. Booleans According to `xs:boolean`

XML Schema booleans allow `true`, `false`, `1`, and `0`. Java's `Boolean.parseBoolean("1")` returns `false`, so it is **not equivalent** to an `xs:boolean` parser.

Use an explicit helper:

```java
static boolean parseXsBoolean(String text) {
    return switch (text.trim()) {
        case "true", "1" -> true;
        case "false", "0" -> false;
        default -> throw new IllegalArgumentException(
            "Invalid xs:boolean value");
    };
}
```

This returns `true` for `1` and `false` for `0`; values like `yes`, `Y`, or `TRUE` are rejected rather than guessed. If the schema requires the element, verify `paid` is present **before** calling the helper.

### 9.4. Integers and Type Bounds

XPath `NUMBER` returns `Double`, not `Integer`/`Long`. If quantity is `xs:positiveInteger`, read text, validate against XSD first, then convert with:

```java
BigInteger quantity = new BigInteger(rawQuantity.trim());
if (quantity.signum() <= 0) {
    throw new IllegalArgumentException("Quantity must be positive");
}
```

Only call `quantity.intValueExact()` when business logic needs an `int` and the value is guaranteed in range; `intValue()` silently truncates overflow.

### 9.5. Date, DateTime, and Timezone

If the XML has:

```xml
<ord:createdDate xmlns:ord="https://example.org/orders/v1">2026-11-27</ord:createdDate>
<ord:createdAt xmlns:ord="https://example.org/orders/v1">2026-11-27T09:30:00Z</ord:createdAt>
```

you can parse:

```java
LocalDate date = LocalDate.parse(createdDateText);
OffsetDateTime timestamp =
    OffsetDateTime.parse(createdAtText);
```

This works when **the contract requires ISO dates and offset dateTimes**. XML Schema `xs:dateTime` permits omitted timezones and additional lexical forms; never assume `OffsetDateTime.parse` covers all valid XSD values. If full XML Schema semantics are required, use JAXB/`XMLGregorianCalendar` or a specialized parser with a clear timezone policy.

Never use `new Date(string)` or the system default timezone to guess when an order occurred. Timezones must be explicitly specified and tested.

### 9.6. Enums and Business Codes

If status is an enum, read `String` and check against the approved values:

```java
String status = requiredElement(
    xpath, order, "./ord:status").getTextContent();

switch (status) {
    case "NEW", "CONFIRMED", "CANCELLED" -> { /* valid */ }
    default -> throw new IllegalArgumentException(
        "Unsupported order status");
}
```

This assumes the contract XSD declares those three values. Never add a new enum value in Java and emit it in SOAP responses before checking compatibility with clients generated from the older WSDL/XSD.

## 10. Sample DOM/XPath Reader: Handling 0/1/N and Four Note States

Below is a Java 17+ example **self-contained at the DOM-reader level**. Input is a safely parsed (and preferably XSD-validated) `SearchOrdersResponse` element. The reader actively validates cardinality, numeric/boolean types, and `xsi:nil` metadata. It can be used in a SOAP client receiving `DOMSource` or an endpoint reading XML directly.

### 10.1. Illustrative Class

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import javax.xml.XMLConstants;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpressionException;
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import org.w3c.dom.NodeList;

public final class OrderXmlReader {
    private static final String NS =
        "https://example.org/orders/v1";

    private OrderXmlReader() {}

    public enum NoteState { ABSENT, NIL, EMPTY, VALUE }

    public record NoteValue(NoteState state, String text) {}

    public record OrderRow(
        String id,
        BigDecimal amount,
        String currency,
        boolean paid,
        NoteValue note
    ) {}

    public static List<OrderRow> read(Element responseRoot)
            throws XPathExpressionException {

        if (!NS.equals(responseRoot.getNamespaceURI())
                || !"SearchOrdersResponse"
                    .equals(responseRoot.getLocalName())) {
            throw new IllegalArgumentException(
                "Unexpected response root QName");
        }

        XPath xpath = OrderXPath.create();
        NodeList list = (NodeList) xpath.evaluate(
            "./ord:order", responseRoot, XPathConstants.NODESET);

        List<OrderRow> rows = new ArrayList<>();
        for (int i = 0; i < list.getLength(); i++) {
            Element order = (Element) list.item(i);

            String id = requiredElement(
                xpath, order, "./ord:id").getTextContent();

            Element amountNode = requiredElement(
                xpath, order, "./ord:amount");

            if (!amountNode.hasAttribute("currency")) {
                throw new IllegalArgumentException(
                    "Missing currency attribute");
            }
            String currency = amountNode.getAttribute("currency");
            if (currency.isBlank()) {
                throw new IllegalArgumentException(
                    "Blank currency attribute");
            }

            BigDecimal amount;
            try {
                amount = new BigDecimal(
                    amountNode.getTextContent().trim());
            } catch (NumberFormatException e) {
                throw new IllegalArgumentException(
                    "Invalid amount for " + id, e);
            }

            String paidText = requiredElement(
                xpath, order, "./ord:paid").getTextContent();
            boolean paid = parseXsBoolean(paidText);

            rows.add(new OrderRow(
                id, amount, currency, paid, readNote(xpath, order)));
        }

        return List.copyOf(rows);
    }

    private static Element requiredElement(
            XPath xpath, Node base, String expression)
            throws XPathExpressionException {

        NodeList nodes = (NodeList) xpath.evaluate(
            expression, base, XPathConstants.NODESET);

        if (nodes.getLength() != 1) {
            throw new IllegalArgumentException(
                expression + " must occur exactly once, found "
                    + nodes.getLength());
        }
        return (Element) nodes.item(0);
    }

    private static NoteValue readNote(XPath xpath, Element order)
            throws XPathExpressionException {

        NodeList matches = (NodeList) xpath.evaluate(
            "./ord:note", order, XPathConstants.NODESET);

        if (matches.getLength() == 0) {
            return new NoteValue(NoteState.ABSENT, null);
        }
        if (matches.getLength() > 1) {
            throw new IllegalArgumentException(
                "Duplicate optional note element");
        }

        Element element = (Element) matches.item(0);
        String nil = element.getAttributeNS(
            XMLConstants.W3C_XML_SCHEMA_INSTANCE_NS_URI, "nil");

        if ("true".equals(nil) || "1".equals(nil)) {
            return new NoteValue(NoteState.NIL, null);
        }
        if (!nil.isEmpty() && !"false".equals(nil) && !"0".equals(nil)) {
            throw new IllegalArgumentException("Invalid xsi:nil");
        }

        String text = element.getTextContent();
        if (text.isEmpty()) {
            return new NoteValue(NoteState.EMPTY, "");
        }
        return new NoteValue(NoteState.VALUE, text);
    }

    private static boolean parseXsBoolean(String text) {
        return switch (text.trim()) {
            case "true", "1" -> true;
            case "false", "0" -> false;
            default -> throw new IllegalArgumentException(
                "Invalid xs:boolean");
        };
    }
}
```

### 10.2. Rationale Behind Decisions in the Reader

- `read(...)` verifies the **root QName** before selecting `order` nodes. If a parser or endpoint sends XML from another namespace by mistake, it is rejected.
- `NodeList list` allows an empty list or many orders, matching XSD `minOccurs="0" maxOccurs="unbounded"`.
- `requiredElement` uses `NODESET` and enforces **exactly 1** element, rather than silently grabbing the first node when the contract is violated.
- `currency` is read as an **unnamespaced attribute**; `hasAttribute` distinguishes absent from empty.
- `amount` uses `BigDecimal`, preventing precision loss on currency.
- `paid` accepts all four lexical values of `xs:boolean`.
- `readNote` returns `ABSENT`, `NIL`, `EMPTY`, or `VALUE` rather than collapsing them all to `null`.
- Whitespace-only text is treated as `VALUE` here; if business logic treats blank specially, add an explicit state or validation check.
- `List.copyOf(rows)` returns an unmodifiable Java collection.

**Sample code limitations:** checking that `xsi:nil="true"` carries no child content per XSD must be enforced by a schema validator. This reader does not automatically verify `amount` `fractionDigits`, `id` regex patterns, or `currency` enums. Before trusting incoming XML, apply **XSD validation**, size limits, and safe error reporting. Trying to reimplement every schema constraint in Java duplicates the schema validator and risks missing rules.

### 10.3. Calling with a Safely Parsed Document

```java
Document xml = SafeXml.parse(inputStream);
List<OrderXmlReader.OrderRow> orders =
    OrderXmlReader.read(xml.getDocumentElement());

for (OrderXmlReader.OrderRow order : orders) {
    System.out.println(order.id() + " / " + order.amount());
}
```

Place the helper classes in appropriate packages, add imports for `org.w3c.dom.Document`, `java.io.InputStream`, and `java.util.List`, and ensure XSD validation before trusting data. The snippet omits obtaining `inputStream` from an HTTP request and is not a full Spring Boot project.

## 11. Spring-WS `@XPathParam`: Convenient, Yet Watch Type Coercion

Spring-WS supports `@XPathParam` to bind XPath evaluation results to `@Endpoint` method parameters. The `@Namespace` annotation declares prefixes used in XPath expressions.

Example **illustrating a one-way SOAP operation** (the WSDL must actually declare a one-way operation):

```java
import org.w3c.dom.NodeList;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.Namespace;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.XPathParam;

@Endpoint
public class BatchOrdersEndpoint {
    private static final String NS =
        "https://example.org/orders/v1";

    @PayloadRoot(namespace = NS, localPart = "BatchOrdersRequest")
    @Namespace(prefix = "ord", uri = NS)
    public void receive(
        @XPathParam("/ord:BatchOrdersRequest/ord:order")
        NodeList orderNodes,
        @XPathParam("count(/ord:BatchOrdersRequest/ord:order)")
        double count) {

        // Map NodeList to domain objects and verify
        // count/cardinality per XSD before business execution.
        if (orderNodes.getLength() != count) {
            throw new IllegalArgumentException(
                "Inconsistent order count");
        }
    }
}
```

This snippet only illustrates XPath parameter injection; a real endpoint requires a business service, fault mapping, and likely a response per contract. Never use `void` for a SOAP operation whose WSDL declares a business response.

Core parameter types supported by `@XPathParam` include `boolean/Boolean`, `double/Double`, `String`, `Node`, and `NodeList`; Spring-WS can also convert additional types from strings via `ConversionService` when configured. **Do not assume** the annotation automatically distinguishes missing/nil/empty or safely converts every `xs:decimal` to `BigDecimal` in all setups.

### 11.1. Choosing Between `@XPathParam` and `@RequestPayload Element`

| Need | Reasonable Choice |
|---|---|
| Extract a simple XPath boolean/count/node | `@XPathParam` when processor supports the signature |
| Iterate a `NodeList` with straightforward logic | `@XPathParam NodeList` or direct DOM reading |
| Distinguish absent, nil, empty | `@RequestPayload Element` + explicit DOM/XPath |
| Many fields requiring strict cardinality and conversion | DOM reader with helpers or JAXB generated from XSD |
| Strict WSDL/XSD compliance and validation | JAXB + schema validation are usually easier to maintain |
| Very large payloads unsuitable for DOM | Consider StAX/streaming rather than building a full tree |

An endpoint can accept `@RequestPayload Element` when your Spring-WS adapter supports DOM payload types:

```java
@PayloadRoot(
    namespace = "https://example.org/orders/v1",
    localPart = "BatchOrdersRequest")
public void receive(@RequestPayload Element payload) {
    // Evaluate relative XPath from the payload root itself.
}
```

A `void` return only fits when the WSDL defines a one-way operation. If the operation expects a response, add `@ResponsePayload` with a Spring-WS-supported return type matching the contract. Never register two endpoints with duplicate `@PayloadRoot` in the same context without a clear routing strategy.

### 11.2. Do Not Confuse XPath Context in `@XPathParam`

The example uses the absolute path `/ord:BatchOrdersRequest/ord:order` based on the payload document model Spring-WS passes to the XPath resolver. If instead you accept `Element payload` and call JAXP directly with relative path `./ord:order`, evaluate on the **payload element**—never mix up absolute and relative paths interchangeably.

Test expressions on your **exact Spring-WS version** and verify QNames/namespaces with XML fixtures, especially when the SOAP Body contains multiple elements, custom payload roots, or interceptors transforming payloads.

## 12. XSD Validation, Business Logic, and SOAP Faults: Three Non-Interchangeable Layers

XPath returns **queries over an XML tree**. It does not prove the XML satisfies the contract.

| Layer | Checks | Does Not Automatically Check |
|---|---|---|
| XML parser | Well-formed XML, namespaces, DTD/entity policy | Full XSD constraints, business logic |
| XPath/DOM extractor | Which nodes match, code-checked cardinality and conversions | Full XSD facets, WS-Security |
| XSD validator | Elements, namespaces, order, cardinality, lexical rules, facets | Whether order exists or caller is authorized |
| Domain service | Business rules, existence, permissions, idempotency | SOAP Envelope/transport security unless integrated |
| Spring-WS security/transport | TLS/mTLS, WS-Security, signatures, tokens, timestamps per policy | Business correctness of monetary amounts |

Spring-WS provides `PayloadValidatingInterceptor` to validate the SOAP Body against XSD before invoking the endpoint, and optionally validate responses. Do not rely solely on `readOrders(...)`, since XPath can ignore elements your code never queried.

### 12.1. Standalone JAXP Schema Validation

You can validate an XML payload before running XPath:

```java
SchemaFactory schemaFactory = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI);

schemaFactory.setFeature(
    XMLConstants.FEATURE_SECURE_PROCESSING, true);
schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

Schema schema = schemaFactory.newSchema(
    new File("orders.xsd"));
Validator validator = schema.newValidator();
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

validator.validate(
    new DOMSource(document.getDocumentElement()));
```

This requires imports from `javax.xml.validation`, `javax.xml.transform.dom.DOMSource`, `javax.xml.XMLConstants`, and `java.io.File`. If the schema uses `xs:import`/`xs:include`, provide a trusted resolver/catalog so it never fetches arbitrary internet URLs. If the provider does not support security properties, fail closed and fix the environment configuration.

When validation rejects invalid XML, classify the input error and map it to a policy-compliant SOAP Fault. Never return raw parser exceptions, file paths, stack traces, or personal data to clients.

### 12.2. Which Errors Should Map to Which SOAP Faults?

Examples:

- Payload missing required element, invalid `xsi:nil`, or wrong namespace → schema/request error.
- XPath finds 2 elements where contract requires exactly 1 → contract/request error.
- Unparseable amount or invalid currency → schema/request or business rule depending on constraints.
- Order ID valid in format yet not found → business error.
- Runtime XPath expression fails due to developer prefix typo → **internal implementation error**, never disguised as a client error.
- Missing WS-Security signature or rejected TLS client certificate → handled by security policy/transport before reaching business logic.

SOAP 1.1 and SOAP 1.2 use different Fault structures; fault codes, HTTP status codes, and detail XML must follow the binding/contract. Let fault resolvers and the transport pipeline handle this—never assemble error XML via string concatenation.

## 13. Performance and Security When Using XPath Directly

### 13.1. DOM and NodeList Consume Memory Proportional to XML Size

DOM materializes the full tree. For SOAP responses with a few dozen orders, that is straightforward. For hundreds of thousands of lines or unbounded payloads, DOM/XPath causes heavy allocation, GC pressure, and high latency.

Guidelines:

- Bound body size and order counts per contract.
- Use streaming XML (StAX/SAX) for very large documents.
- Compile/evaluate only the XPath expressions needed; avoid rescanning the entire tree per item.
- Enforce limits at the gateway/transport before building DOM; do not rely purely on `NodeList#getLength()` after memory is already allocated.
- Avoid `//*` or `//ord:order` on large trees when an explicit path works.

### 13.2. Never Build XPath Expressions from Untrusted Strings

Dangerous example:

```java
String expression =
    "./ord:order[ord:id='" + userSuppliedId + "']";
```

If `userSuppliedId` contains quotes or XPath operators, the expression's semantics can be altered. This is **XPath injection**, analogous to SQL injection.

Safer alternatives:

1. Use a fixed XPath `./ord:order`, read `id`, and compare in Java against validated input.
2. If dynamic XPath is necessary, pass variable values via `XPathVariableResolver` instead of concatenating strings; restrict variable names and namespaces.
3. Maintain a whitelist of allowed field names/expressions when flexible queries are truly required.
4. Cap result counts, payload size, and execution resources.

Similarly, **never** splice external values directly into XML strings to build SOAP Faults/responses without a safe serializer.

### 13.3. Thread Safety and Caching

An `XPath` instance carries internal resolver state and must not be used concurrently by multiple request threads. The simplest pattern is creating one per extractor call. If caching compiled expressions, check the provider's thread-safety contract and consider `ThreadLocal` or bounded pooling—benchmark before optimizing. Never assume compiling once makes global sharing thread-safe.

## 14. Required Test Matrix

Starting from the XML in Section 2, create variants to test the parser, schema validator, extractor, and SOAP endpoint:

| Case | Data / XML | Expected Outcome |
|---|---|---|
| Happy path | Three valid `order`s | Returns 3 rows in order with exact amounts |
| Empty list | `<SearchOrdersResponse/>` with valid namespace | `NodeList` length 0, empty list |
| Single order | Only `ORD-000123` | Returns exactly one row |
| Multiple orders | Three or more orders | Does not drop items after the first |
| Missing required `id` | Omit `ord:id` in one order | Validator/extractor rejects |
| Duplicate required `id` | Two `ord:id` inside one order | Validator/extractor rejects; never takes first only |
| Missing `note` | Omit `ord:note` | `NoteState.ABSENT` |
| Empty `note` | `<ord:note/>` | `NoteState.EMPTY` |
| Nil `note` | `xsi:nil="true"` | `NoteState.NIL` |
| Text `note` | `<ord:note>abc</ord:note>` | `NoteState.VALUE` with text `abc` |
| Whitespace `note` | `<ord:note> </ord:note>` | Not silently turned into `ABSENT`/`NIL` |
| Duplicate `note` | Two `note`s in one order | Validator/extractor rejects |
| Invalid `xsi:nil` lexical value | `xsi:nil="yes"` | Validator/extractor rejects |
| `xsi:nil=true` with text | Nil combined with text content | XSD validator rejects |
| `paid=true` | Text `true` | Java boolean `true` |
| `paid=1` | Text `1` | Java boolean `true` |
| `paid=false` | Text `false` | Java boolean `false` (not `boolean(node)`) |
| `paid=0` | Text `0` | Java boolean `false` |
| `paid=YES` | Invalid boolean value | Rejected, never silently `false` |
| `amount=12.50` | USD amount | `BigDecimal("12.50")` |
| `amount=bad` | Non-decimal text | Rejected, never turns `NaN` into 0 |
| Missing `currency` | Attribute absent | Rejected |
| Wrong `currency` namespace | `ord:currency="USD"` instead of `currency` | Validator/extractor rejects |
| Wrong root namespace | `https://wrong.example/v1` | Rejected by QName; never matched by local-name |
| Large payload | Element count exceeds limit | Blocked by transport/parser limits |
| XXE / `DOCTYPE` | XML with DTD/external entity | Parser rejects |
| XPath injection | ID containing quotes and XPath syntax | Does not alter evaluated expression |
| Schema-invalid SOAP response | Wrong element order | XSD validation rejects |
| Cross-platform client | Contract-first WSDL and valid response | Client reads 0/1/N results cleanly |

### 14.1. JUnit Example for the Four States

```java
@Test
void distinguishesMissingNilEmptyAndText() throws Exception {
    Document doc = SafeXml.parse(
        new ByteArrayInputStream(xmlFixture.getBytes(StandardCharsets.UTF_8)));

    List<OrderXmlReader.OrderRow> rows =
        OrderXmlReader.read(doc.getDocumentElement());

    assertEquals(3, rows.size());
    assertEquals(OrderXmlReader.NoteState.NIL,
                 rows.get(0).note().state());
    assertEquals(OrderXmlReader.NoteState.EMPTY,
                 rows.get(1).note().state());
    assertEquals(OrderXmlReader.NoteState.ABSENT,
                 rows.get(2).note().state());
    assertEquals(0,
        rows.get(0).amount()
            .compareTo(new BigDecimal("249000.00")));
    assertTrue(rows.get(0).paid());
    assertFalse(rows.get(1).paid());
    assertTrue(rows.get(2).paid()); // "1" per xs:boolean
}
```

This test uses JUnit 5; `xmlFixture` loads the XML from Section 2; add imports for `ByteArrayInputStream`, `StandardCharsets`, `Document`, `BigDecimal`, `List`, and JUnit assertions. Notice the test uses `BigDecimal.compareTo` to verify numeric value; if scale must also match currency rules, add an assertion on `scale()`.

### 14.2. End-to-End Testing with Spring-WS

A complete test suite covers:

- **Unit:** XPath helpers against `Document`/`Element` fixtures.
- **Schema:** XML with invalid cardinality, lexical values, or namespaces must be rejected.
- **Spring-WS pipeline:** `MockWebServiceClient` or equivalent sends SOAP payloads and verifies responses/faults.
- **HTTP integration:** POST to servlet/gateway with exact endpoint, `SOAPAction`, and SOAP version.
- **Security:** requests with bad signatures, timestamps, or certs/tokens must never reach the domain handler.
- **Interoperability:** a client on another stack generated from the WSDL reads 0/1/N responses properly.

**Distinguish payload context:** in DOM/JAXP unit tests, you may evaluate against a `Document`; inside a Spring-WS endpoint, you may only receive the SOAP Body payload root `Element`. XPath results differ if you mix up absolute and relative expressions.

## 15. Comprehensive Exercise

Design the `SearchOrders` SOAP operation returning a response per the XSD in Section 2 and verify:

1. Accept `SearchOrdersResponse` with 0, 1, or multiple `ord:order` elements without dropping data.
2. Build a Java structure preserving all four `note` states: `ABSENT`, `NIL`, `EMPTY`, `VALUE`.
3. For `amount`, preserve exact decimals and the `currency` attribute; never use `double`.
4. For `paid`, support `true/false/1/0` and reject `yes`.
5. Intentionally omit `id`, duplicate `amount`, and change the namespace; verify cardinality/QName errors trigger before business logic.
6. Test XPath `boolean(./ord:paid)` on an element with text `false`; explain why it returns `true`.
7. Test XPath `./ord:order/ord:id` with `STRING` vs. `NODESET`; explain why only the latter returns the full list.
8. Add `@XPathParam` for a simple field and compare it with direct JAXP `Element` reading on missing/nil cases.
9. Enable schema validation, cap request size, block DTD/XXE, and review XPath injection risks.
10. Write unit/integration tests, verify contract-compliant SOAP Faults, and test with a client from another technology stack.

### Self-Check Questions

1. Why does `XPathConstants.STRING` fail to distinguish `<note/>` from an omitted `note`?
2. How does `XPathConstants.NODE` differ from `NODESET` for checking cardinality?
3. When does `number(...)` produce `NaN`, and why is turning `NaN` into 0 dangerous?
4. Does XPath `boolean(./paid)` read the lexical value `false`?
5. Why is `BigDecimal` better than `Double` for monetary `xs:decimal` values?
6. Can an XPath expression using prefix `ord` match an element carrying prefix `o` in XML?
7. Why do `@XPathParam` parameters of type `String`/`double` not enforce XSD rules automatically?
8. Why is `xsi:nil="true"` not equivalent to "element omitted"?
9. Does a SOAP endpoint need to re-parse the whole Envelope just to read an element already supplied by Spring-WS?
10. Why test against independent XML fixtures instead of only round-tripping your own implementation?

## 16. Enterprise Adoption Checklist

- [ ] Clearly understand XSD `minOccurs`, `maxOccurs`, `nillable`, and data types for every field read.
- [ ] Configure accurate XPath namespace mappings, pick the right context node, and avoid overly broad `local-name()`.
- [ ] For single-valued fields, verify node count equals 1; for collections, read the full `NODESET`.
- [ ] For optional elements, distinguish `ABSENT`, `NIL`, `EMPTY`, and `VALUE` when domain semantics require it.
- [ ] Never use `boolean(node-set)` to read an element's `xs:boolean` value.
- [ ] Never use `Double` for currency or large integers; enforce lexical rules and facets via XSD.
- [ ] Block DTD/XXE and external resources in XML parsers; cap payload size and processing resources.
- [ ] Never concatenate untrusted data into XPath expressions; use variable resolvers or filter in Java.
- [ ] Schema-validate XML before business processing; ensure SOAP Faults never leak sensitive data.
- [ ] Test Spring-WS endpoints, JAXB/clients, interceptors, WSDL, and SOAP bindings on the real execution path.
- [ ] Cover 0/1/N, namespaces, nil/empty, bad numbers, duplicate results, security, and cross-stack clients in tests.

**Key takeaway:** XPath is a tool for **selecting nodes and coercing types per XPath semantics**, not a complete SOAP data validator. For reliable integration, **check node presence and count first**, read explicit lexical values, convert to appropriate Java types, and use XSD/WS-Security alongside tests to protect the approved contract.

## 17. References

- [W3C — XML Path Language (XPath) Version 1.0](https://www.w3.org/TR/xpath-10/): node-sets, strings, numbers, booleans, position/predicates, and conversion rules.
- [Oracle JDK — `XPathConstants` API](https://docs.oracle.com/en/java/javase/21/docs/api/java.xml/javax/xml/xpath/XPathConstants.html): `NODE`, `NODESET`, `STRING`, `NUMBER`, `BOOLEAN` result types.
- [Oracle JDK — `XPath` API](https://docs.oracle.com/en/java/javase/21/docs/api/java.xml/javax/xml/xpath/XPath.html): expressions, namespace context, result conversion, and thread safety.
- [Spring Web Services — `@XPathParam` API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/endpoint/annotation/XPathParam.html): supported parameter types.
- [Spring Web Services — `@Namespace` API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/endpoint/annotation/Namespace.html): prefix mappings for endpoint XPath.
- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): contract-first, `XPathParam`, endpoint methods, validation, SOAP Faults, and security.
- [W3C — XML Schema Part 1: Structures](https://www.w3.org/TR/xmlschema-1/) and [Part 2: Datatypes](https://www.w3.org/TR/xmlschema-2/): cardinality, `nillable`, boolean/decimal, and schema validation.
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): preventing XXE in XML parsers.
