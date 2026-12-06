# Handling Text and Limitations of Mixed XML Content

XML can contain several kinds of content inside an element: text, child elements, comments, processing instructions, and other special nodes. One important case is **mixed content** — content where text and child elements interleave in a specific order. For example:

```xml
<p>Jackson đọc <em>XML</em> và giữ phần văn bản còn lại.</p>
```

Inside the `p` element, there is the text `Jackson đọc `, the child element `em`, and then the text ` và giữ phần văn bản còn lại.`. This interleaved order carries content meaning. If you gather all text into one string and gather child elements into a separate list, you lose the position of each text segment relative to the child elements.

Jackson XML (`jackson-dataformat-xml`) supports mapping XML to POJOs, attributes, elements, and text content. The `@JacksonXmlText` annotation is useful for elements with simple text content, such as `<price currency="VND">125000</price>`. However, Jackson XML's property-based databinding model is not a general-purpose model for preserving arbitrary sequences of interleaved text/element nodes in mixed content. When interleaved order must be preserved accurately, use StAX or DOM and represent content as an ordered list of nodes/segments.

## 1. What Kinds of Content Can XML Have?

An XML element can contain:

- **Text nodes:** ordinary character sequences between markup.
- **Child elements:** nested elements inside.
- **Attributes:** metadata placed inside the start tag.
- **CDATA sections:** character regions written between `<![CDATA[` and `]]>`; content-wise, they still represent text.
- **Comments:** XML notes between `<!--` and `-->`.
- **Processing instructions:** directives intended for XML-processing applications.

Example:

```xml
<article id="A-100">
  <title>Jackson XML</title>
  <p>Đọc <strong>và ghi</strong> XML.</p>
  <note><![CDATA[A < B là biểu thức văn bản.]]></note>
  <!-- nội dung bổ sung -->
</article>
```

In this example:

- `id` is an attribute of `article`.
- `title`, `p`, and `note` are child elements.
- `p` contains text, a child element `strong`, and following text: this is mixed content.
- `note` contains a CDATA section.
- The comment is a separate node, not text of `note`.

Not every XML document uses mixed content. Many business XML documents have an element-only structure:

```xml
<order>
  <id>ORD-1001</id>
  <total>250.00</total>
  <status>PAID</status>
</order>
```

Each element holds simple text or child elements per schema. This model fits POJO databinding much better than documents mixing prose and markup.

## 2. Distinguishing Element-Only, Simple Content, and Mixed Content

Three common content forms:

### 2.1. Element-Only Content

The element contains child elements in a defined structure:

```xml
<person>
  <name>An</name>
  <age>28</age>
</person>
```

This can be mapped to a POJO:

```java
public class Person {
    private String name;
    private int age;
}
```

Jackson XML can map `name` and `age` to Java properties. Whitespace used for indentation typically carries no business meaning in an element-only model.

### 2.2. Simple Text Content

The element has a single simple text value, optionally accompanied by attributes:

```xml
<price currency="VND">125000.50</price>
```

The main content of the element is a single text value; `currency` is an attribute. This case fits `@JacksonXmlText`.

### 2.3. Mixed Content

The element contains text interleaved with child elements:

```xml
<p>Đọc <code>JsonParser</code> để xử lý <em>token</em>.</p>
```

The content has an order:

1. Text `Đọc `.
2. Element `code` with text `JsonParser`.
3. Text ` để xử lý `.
4. Element `em` with text `token`.
5. Text `.`.

To represent this accurately, the Java model must preserve the list of text segments and child elements in this exact order. A `String text` field paired with a separate `List<Code>` field cannot fully express the interleaved positions.

## 3. Jackson XML and @JacksonXmlText

Jackson XML provides `@JacksonXmlText` to mark the property representing an element's direct text content. This annotation is commonly used for simple content.

Example model:

```java
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlProperty;
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlRootElement;
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlText;

import java.math.BigDecimal;

@JacksonXmlRootElement(localName = "price")
public class Price {
    @JacksonXmlProperty(isAttribute = true, localName = "currency")
    private String currency;

    @JacksonXmlText
    private BigDecimal amount;

    public String getCurrency() {
        return currency;
    }

    public void setCurrency(String currency) {
        this.currency = currency;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public void setAmount(BigDecimal amount) {
        this.amount = amount;
    }
}
```

Reading XML:

```java
import com.fasterxml.jackson.dataformat.xml.XmlMapper;

XmlMapper xmlMapper = new XmlMapper();

String xml = "<price currency=\"VND\">125000.50</price>";
Price price = xmlMapper.readValue(xml, Price.class);

System.out.println(price.getCurrency()); // VND
System.out.println(price.getAmount());   // 125000.50
```

Writing XML:

```java
String output = xmlMapper.writeValueAsString(price);
```

Jackson writes `currency` as an attribute and `amount` as text content inside the `price` element. This is a natural mapping for types with one primary text region.

`@JacksonXmlText` does not turn a POJO into a general ordered list holding every text node and child element. A class normally has a single text property representing the element's text content. When text is split into multiple fragments by child elements, a single string is insufficient to preserve each fragment's position.

## 4. Why Is Mixed Content Hard to Map to Regular POJOs?

POJO databinding typically organizes data by properties:

```java
public class Paragraph {
    private String text;
    private List<Emphasis> emphasis;
}
```

Yet XML mixed content is an ordered sequence of nodes:

```xml
<p>Start <em>middle</em> end.</p>
```

If split into `text = "Start end."` and `emphasis = ["middle"]`, the model does not know where to insert `emphasis` between the two text parts. If concatenated into `"Start middle end."`, it no longer knows which part belonged to the `em` element.

The issue is not merely property names or field ordering during serialization. It is a data-model mismatch: XML permits multiple node types interleaved in an ordered list, whereas a POJO with separate fields generally cannot store that node sequence.

Jackson XML is well suited for XML with object/collection data structures and simple text properties. For mixed content requiring order-preserving round-trips, use an explicit node/segment model or a lower-level XML API.

## 5. Example of a POJO Model That Loses Text Positions

Consider the XML:

```xml
<p>Xin chào <strong>Jackson</strong>, hôm nay ta học XML.</p>
```

A POJO might describe the text part and child element separately:

```java
public class Paragraph {
    @JacksonXmlText
    private String text;

    @JacksonXmlProperty(localName = "strong")
    private String strong;
}
```

This model lacks a structure representing the three segments in exact order:

```text
Text("Xin chào ")
Element("strong", Text("Jackson"))
Text(", hôm nay ta học XML.")
```

A single text field cannot hold two separate positions around `strong`. A separate `strong` field also does not record its position within the content sequence. Therefore, do not rely on a POJO like the one above to preserve mixed content when reading and writing XML back.

If you only need an aggregated text value and do not care about markup positions, a POJO may still meet part of the requirement. However, if the XML is editorial content, documentation, XHTML, SVG, or a format where markup sits inline in prose, node order is usually essential data.

## 6. When Is @JacksonXmlText Still Useful?

This annotation fits when:

- The element has a single simple text value.
- The element has attributes describing that text value.
- The XML schema describes simple content, such as a code, measurement, price, or name with unit attributes.
- The application only needs the combined text content and does not need to retain child element positions.

Example:

```xml
<temperature unit="C">27.5</temperature>
```

```java
@JacksonXmlRootElement(localName = "temperature")
public class Temperature {
    @JacksonXmlProperty(isAttribute = true, localName = "unit")
    private String unit;

    @JacksonXmlText
    private BigDecimal value;
}
```

This is a single text value alongside an attribute. No child elements interrupt the text.

## 7. Text, Whitespace, and Content Meaning

In XML, whitespace can carry meaning. Example:

```xml
<p>Hello <em>world</em> again.</p>
```

The space after `Hello` and before `again.` is part of the text. If you strip or trim each segment arbitrarily, the content can turn into `Helloworldagain.`.

Conversely, in indented element-only XML:

```xml
<person>
  <name>An</name>
  <age>28</age>
</person>
```

Whitespace segments between child elements usually serve only formatting purposes. The application can ignore them if the schema specifies element-only content and they carry no textual meaning.

Do not apply a blanket trimming rule to all XML. Base it on the content model:

- For simple text content, decide whether whitespace is normalized per contract.
- For mixed content, preserve whitespace segments situated between text and elements.
- For element-only content, formatting whitespace can be ignored if the application does not need lexical preservation.

## 8. CDATA Is Text, Not a Separate Java Data Type

A CDATA section lets you write characters without escaping markup in the usual way:

```xml
<description><![CDATA[A < B && B > C]]></description>
```

In terms of XML content, CDATA still represents character data. After parsing, applications usually care about the character string `A < B && B > C`, not necessarily whether it was written using CDATA or entity escaping:

```xml
<description>A &lt; B &amp;&amp; B &gt; C</description>
```

Both notations can express equivalent text content. Jackson XML maps text content to Java types like `String`; reading into a `String` does not preserve CDATA boundaries or the original escaping style.

If the requirement is solely keeping the text value, this is usually not a problem. If preserving exact CDATA markers, entity spelling, or original lexical form is required, POJO databinding is insufficient; keep raw XML or use a parser/serializer with an appropriate lexical-preservation policy.

## 9. Using StAX When Node Order Must Be Preserved

StAX (Streaming API for XML) provides an event/stream reader to process XML in appearance order. With `XMLStreamReader`, an application can distinguish:

- `START_ELEMENT` and `END_ELEMENT`.
- `CHARACTERS` and `SPACE`.
- `CDATA` if the parser/provider emits separate events.
- Comments and processing instructions if processing them is needed.

This is a suitable way to read mixed content because each text segment and element is processed in order. There is no need to build a full DOM if sequential traversal suffices.

Example XML:

```xml
<p>Xin chào <strong>Jackson</strong>, hôm nay ta học XML.</p>
```

A Java model can keep the parts in order:

```java
sealed interface ContentPart permits TextPart, StrongPart {
}

record TextPart(String text) implements ContentPart {
}

record StrongPart(String text) implements ContentPart {
}

record Paragraph(List<ContentPart> content) {
}
```

When read, the list can be:

```java
List<ContentPart> content = List.of(
        new TextPart("Xin chào "),
        new StrongPart("Jackson"),
        new TextPart(", hôm nay ta học XML.")
);
```

Unlike a POJO with two fields `text` and `strong`, `List<ContentPart>` preserves the exact interleaved order. The example uses sealed interfaces/records requiring Java 17; on older Java versions, replace them with regular interfaces and classes.

## 10. Reading Mixed Content with XMLStreamReader

The following code illustrates a paragraph containing only text and `strong` elements with simple text:

```java
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamReader;
import java.io.StringReader;
import java.util.ArrayList;
import java.util.List;

String xml = "<p>Xin chào <strong>Jackson</strong>, hôm nay ta học XML.</p>";

XMLInputFactory inputFactory = XMLInputFactory.newFactory();
XMLStreamReader reader = inputFactory.createXMLStreamReader(
        new StringReader(xml)
);

List<ContentPart> parts = new ArrayList<>();

while (reader.hasNext() && reader.getEventType() != XMLStreamConstants.START_ELEMENT) {
    reader.next();
}

if (!"p".equals(reader.getLocalName())) {
    throw new IllegalArgumentException("Root element must be p");
}

while (reader.hasNext()) {
    int event = reader.next();

    if (event == XMLStreamConstants.CHARACTERS
            || event == XMLStreamConstants.CDATA
            || event == XMLStreamConstants.SPACE) {
        parts.add(new TextPart(reader.getText()));
    } else if (event == XMLStreamConstants.START_ELEMENT) {
        if (!"strong".equals(reader.getLocalName())) {
            throw new IllegalArgumentException("Unsupported child element");
        }

        // getElementText() reads strong's text and positions the reader at END_ELEMENT.
        String strongText = reader.getElementText();
        parts.add(new StrongPart(strongText));
    } else if (event == XMLStreamConstants.END_ELEMENT
            && "p".equals(reader.getLocalName())) {
        break;
    }
}

reader.close();
```

The example assumes `strong` contains only text and no nested child elements. `getElementText()` is unsuitable for an element containing nested markup; if `strong` has children, traverse recursively or use a stack to maintain node structure.

In production code, close the reader using `try/finally` or manage `XMLStreamReader` according to the source's lifecycle. Not every `XMLStreamReader` implementation implements `AutoCloseable` identically for try-with-resources; you can call `close()` explicitly in `finally`.

### 10.1. Do Not Arbitrarily Discard Whitespace Text

The code above adds every text event to the list, including whitespace-only segments. This is intentional to avoid breaking mixed content. If the schema specifies that whitespace-only events are formatting only, the application can skip them after checking the content model; do not call `trim()` on every text segment.

### 10.2. Text Events Can Be Split

Parsers may emit a single text run as multiple `CHARACTERS` events. This does not necessarily mean the XML content has extra logical nodes. If the application only needs contiguous text strings, adjacent text events can be merged; however, keep boundaries when elements, comments, or events that the application must preserve appear between them.

## 11. Writing Mixed Content Back with XMLStreamWriter

Once you have an ordered list of segments, `XMLStreamWriter` can write the content back:

```java
import javax.xml.stream.XMLOutputFactory;
import javax.xml.stream.XMLStreamWriter;
import java.io.StringWriter;

StringWriter output = new StringWriter();
XMLStreamWriter writer = XMLOutputFactory.newFactory()
        .createXMLStreamWriter(output);

writer.writeStartElement("p");

for (ContentPart part : parts) {
    if (part instanceof TextPart text) {
        writer.writeCharacters(text.text());
    } else if (part instanceof StrongPart strong) {
        writer.writeStartElement("strong");
        writer.writeCharacters(strong.text());
        writer.writeEndElement();
    }
}

writer.writeEndElement();
writer.flush();
writer.close();

String result = output.toString();
```

`writeCharacters()` automatically escapes necessary characters in text content. For example, `<` is written safely in XML. Do not concatenate raw markup strings from input directly, as that easily creates malformed XML or markup injection.

This example preserves segment order at the XML content level, yet does not preserve the exact original lexical spelling such as spaces between attributes, single/double quotes, original entity references, or CDATA delimiters. XML parsers/writers typically normalize representation while preserving data meaning.

## 12. Using DOM When Tree Node Access and Child Ordering Are Needed

DOM represents XML as a node tree. An element has an ordered child-node list in which text nodes, element nodes, comments, and CDATA nodes can interleave.

Example traversing child nodes of `<p>`:

```java
NodeList children = paragraphElement.getChildNodes();

for (int i = 0; i < children.getLength(); i++) {
    Node child = children.item(i);

    switch (child.getNodeType()) {
        case Node.TEXT_NODE -> {
            String text = child.getNodeValue();
            // Add TextPart(text).
        }
        case Node.CDATA_SECTION_NODE -> {
            String text = child.getNodeValue();
            // Can retain CDATA type separately if application requires.
        }
        case Node.ELEMENT_NODE -> {
            Element element = (Element) child;
            // Process child element at its exact position in the list.
        }
        case Node.COMMENT_NODE -> {
            // Keep or discard comment per requirements.
        }
        default -> {
            // Handle other node types if needed.
        }
    }
}
```

DOM is convenient when multiple passes, node edits, or XPath queries are needed. On the other hand, DOM typically holds the entire document in memory, making it unsuitable for very large XML files if the application only needs sequential processing.

If mixed-content order must be preserved and documents are moderate in size, DOM is an intuitive choice. If documents are large and processed sequentially, StAX usually uses less memory.

## 13. StAX and DOM Are Not Synonymous with Byte-for-Byte XML Preservation

There are two distinct requirements:

- **Structural/content preservation per XML model:** preserving text and element order, attribute values, namespaces, and necessary nodes.
- **Lexical form preservation:** keeping every exact character of the original document, including namespace prefixes, quote style, entity spelling, CDATA markers, whitespace, and line formatting.

StAX and DOM preserve structure/content at the XML model level, but do not guarantee output identical byte-for-byte to the input. Parsers may normalize line endings, resolve entity references to characters, merge or split text events, and writers may choose different escaping.

If you need to store the original XML verbatim for digital signatures, byte comparison, audit archiving, or unmodified forwarding, keep the original raw bytes/string. If you must edit part of a document while preserving lexical details of the rest, you need a tool capable of suitable lexical-preserving round-trips; normal POJO databinding does not meet that requirement.

## 14. Namespaces and Mixed-Content Ordering

XML namespaces identify expanded names via namespace URI and local name. A prefix is merely an alias inside the document:

```xml
<x:p xmlns:x="urn:example">Hello <x:em>world</x:em>.</x:p>
```

When reading with StAX, check the namespace URI and local name instead of comparing prefixes:

```java
String localName = reader.getLocalName();
String namespaceUri = reader.getNamespaceURI();
```

Two documents can use different prefixes with the same namespace URI and local name. When storing an event model, preserve the QName/namespace URI, the prefix if recreating exact notation is needed, and node order.

With Jackson XML, `@JacksonXmlProperty(namespace = "...")` or module namespace configuration can be used where supported. However, namespace annotations do not solve the limitation of representing mixed content as separate POJO properties.

## 15. Attributes Are Not Text Nodes

Attributes reside in start tags and are mapped separately with `@JacksonXmlProperty(isAttribute = true)`:

```xml
<measurement unit="kg">12.5</measurement>
```

```java
public class Measurement {
    @JacksonXmlProperty(isAttribute = true)
    private String unit;

    @JacksonXmlText
    private BigDecimal value;
}
```

Do not merge attributes into text strings or treat attributes as interleaved segments within mixed content. XML specifies that attributes belong to an element, and attribute order carries no meaning like child node order.

When using StAX, read attributes at `START_ELEMENT` via `getAttributeCount()`, `getAttributeLocalName(i)`, `getAttributeNamespace(i)`, and `getAttributeValue(i)`. Then continue processing text/element events in order.

## 16. Mapping Collection Elements Does Not Solve Mixed Content

Jackson XML supports collections and wrapper elements:

```xml
<paragraph>
  <segments>
    <segment>First</segment>
    <segment>Second</segment>
  </segments>
</paragraph>
```

You can map the collection using `@JacksonXmlElementWrapper` and `@JacksonXmlProperty`:

```java
public class Paragraph {
    @JacksonXmlElementWrapper(localName = "segments")
    @JacksonXmlProperty(localName = "segment")
    private List<String> segments;
}
```

This is an ordered list of elements, not mixed content. If the schema is redesigned so every piece of text sits inside a `segment` element, order can be represented via a collection. However, if you must read existing XML with direct text interleaved among markup elements, do not assume Jackson will automatically turn them into a uniform list of segments.

If you control the XML schema, an element-only design such as `<segment type="text">...</segment>` and `<segment type="emphasis">...</segment>` can simplify databinding. If you do not control the schema, use StAX/DOM to preserve the original structure.

## 17. When Should You Use a Custom Deserializer?

A custom deserializer can help when turning part of XML into a custom Java model. However, when using `XmlMapper`, a custom deserializer still works through Jackson XML's token abstraction. If that abstraction does not fully expose the boundaries and mixed-content order you need to keep, a custom deserializer cannot recover information already lost at the parser/databinding layer.

Consider:

- If you only need simple text, use `@JacksonXmlText`.
- If you need normal element/attribute mapping, use POJOs and Jackson XML annotations.
- If you need an ordered list of mixed-content nodes, use StAX or DOM.
- If you need a unified domain model, read with StAX and convert events/nodes into a DTO/segment model.
- If integrating into a Jackson pipeline is mandatory, test the actual token stream emitted by the `jackson-dataformat-xml` version in use before designing a custom deserializer.

Do not write a custom deserializer assuming interleaved text nodes will always arrive as separate tokens in the desired manner. Inspecting real inputs and the module version is mandatory.

## 18. Choosing a Java Model for Mixed Content

A general model can use a list of content nodes:

```java
sealed interface XmlContent permits XmlText, XmlElement {
}

record XmlText(String value) implements XmlContent {
}

record XmlElement(
        String namespaceUri,
        String localName,
        Map<QName, String> attributes,
        List<XmlContent> children
) implements XmlContent {
}
```

The parent element holds:

```java
record XmlParagraph(List<XmlContent> content) {
}
```

With XML:

```xml
<p>Hello <em>world</em> and <code>Jackson</code>.</p>
```

The content list can hold:

```text
XmlText("Hello ")
XmlElement(localName="em", children=[XmlText("world")])
XmlText(" and ")
XmlElement(localName="code", children=[XmlText("Jackson")])
XmlText(".")
```

This model can represent nested mixed content because each element also has a list of child content. If comments, processing instructions, or CDATA distinctions must be preserved, add corresponding node types rather than collapsing everything into `XmlText`.

This is an application model, not a POJO type that Jackson XML automatically maps with full mixed-content fidelity. You can use StAX/DOM to construct and serialize this model.

## 19. Information That Can Be Lost During POJO Round-Trips

When reading XML into a POJO and writing it back with `XmlMapper`, identify which information must be preserved:

| Component | Normal POJO Databinding | Handling If Preservation Is Needed |
| --- | --- | --- |
| Explicitly mapped attributes | Can be preserved via property | `@JacksonXmlProperty(isAttribute = true)` |
| Explicitly mapped child elements | Can be preserved via property/collection | `@JacksonXmlProperty`, `@JacksonXmlElementWrapper` |
| Simple text content | Can be preserved via `@JacksonXmlText` | Use a single text property |
| Text interleaved with child elements | Cannot fully preserve order with separate fields | StAX/DOM and ordered segment list |
| Meaningful whitespace in mixed content | May be normalized/merged if model omits segments | Retain text events and avoid arbitrary trimming |
| CDATA delimiters | Usually preserves text value only, not CDATA notation | Specialized parser/event handling if needed |
| Comments/processing instructions | Not ordinary POJO properties | DOM/StAX and dedicated node model |
| Original namespace prefixes | Not guaranteed to remain unchanged | Store prefixes if lexical form matters |
| Quote style and entity spelling | Not preserved byte-for-byte | Keep raw XML if lexical fidelity is required |

Not every application needs to retain all information. For example, a service reading only a price value does not need to keep comments or CDATA syntax. Conversely, a document management system may need to keep markup order and whitespace intact.

## 20. Testing Mixed Content

When using Jackson XML with text content, create tests clearly demonstrating requirements:

1. Element with text only.
2. Element with attributes and text.
3. Element-only content with multiple children.
4. Text before a child element.
5. Text between two child elements.
6. Text after a child element.
7. Text with leading/trailing whitespace.
8. CDATA and entity-escaped text.
9. Deeply nested child elements.
10. Namespaces and differing prefixes.

If the application needs mixed-content round-trips, do not only compare concatenated text values. Compare segment/node order after parsing and after re-serializing. If lexical form preservation is required, comparing original bytes/strings is a separate criterion requiring appropriate tooling.

Example test for a segment model:

```java
assertEquals(5, paragraph.content().size());
assertEquals(new XmlText("Hello "), paragraph.content().get(0));
assertTrue(paragraph.content().get(1) instanceof XmlElement);
assertEquals(new XmlText(" and "), paragraph.content().get(2));
assertEquals(new XmlText("."), paragraph.content().get(4));
```

This test verifies content ordering, which concatenated string comparisons could miss.

## 21. Security When Reading Untrusted XML

When using StAX or DOM for external XML, configure parsers safely. XML can contain DTDs or external entity references; if the parser allows external resource access, the application risks XXE or unintended internal resource reads.

With StAX, disable DTDs and external entities according to provider capabilities:

```java
XMLInputFactory inputFactory = XMLInputFactory.newFactory();
inputFactory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
inputFactory.setProperty(
        "javax.xml.stream.isSupportingExternalEntities",
        false
);
```

Some providers may not support a property or may behave differently; check and test the actual configuration. If security properties cannot be set, fail closed or choose a provider configured securely. Do not enable DTDs/external entities merely to get one document parsing.

Beyond XXE, still limit document size, nesting depth, node count, and parse duration. StAX saves memory over DOM while streaming, yet does not automatically enforce application resource limits.

## 22. Choosing Jackson XML, StAX, or DOM?

| Need | Suitable Choice |
| --- | --- |
| XML with clear object/collection schemas | `XmlMapper` and POJOs |
| Element with attributes and one text value | `@JacksonXmlText` combined with `@JacksonXmlProperty(isAttribute = true)` |
| XML with mixed content needing text/element order | StAX or DOM with ordered node model |
| Very large document, sequential processing | StAX |
| Moderate document, repeated tree access/editing | DOM |
| Need only text value regardless of markup position | `XmlMapper`/`@JacksonXmlText` may suffice |
| Need exact original byte/lexical spelling preserved | Keep raw XML or use dedicated lexical-preserving solution |
| Want to map mixed content into business DTOs | Read via StAX/DOM then map to domain model |

Jackson XML is not the wrong choice for every document containing text. The limitation lies in representing text interleaved with child elements via separate POJO properties. Choose the tool based on the fidelity required for the XML content.

## 23. Key Takeaways

- An XML element can contain text, child elements, attributes, CDATA, comments, and processing instructions.
- Simple text content like `<price currency="VND">125000</price>` fits `@JacksonXmlText` well.
- Mixed content is text and child elements interleaved in order, e.g., `<p>Hello <em>world</em> again.</p>`.
- One `String` field plus one element-list field cannot express the positions of multiple text segments around child elements.
- Jackson XML POJO databinding fits object/collection structures and simple text; do not rely on it to round-trip full mixed-content ordering.
- For mixed content, use a StAX event stream or DOM child-node list to preserve order; represent content as an ordered list of segments/nodes.
- Do not trim or discard whitespace arbitrarily in mixed content because spaces can be part of the prose.
- CDATA is a notation for character data; mapping to `String` typically retains the text value rather than CDATA delimiters or entity spelling.
- StAX/DOM preserve node structure at the XML level, yet do not guarantee byte-for-byte lexical preservation.
- Namespaces should be identified by namespace URI and local name; prefixes can vary.
- When reading untrusted XML with StAX/DOM, disable DTDs/external entities per provider capability and enforce resource limits.

When XML contains prose interleaved with markup, decide upfront whether the application needs only text values or must preserve the exact order of each text segment and element. `@JacksonXmlText` handles simple content well; for true mixed content, StAX or DOM with an ordered segment model preserves the structure that ordinary POJO databinding cannot fully express.
