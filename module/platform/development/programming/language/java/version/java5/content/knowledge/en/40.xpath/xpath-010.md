# Default XML Namespaces and Prefixes in Queries

## 1. The problem when querying XML with a default namespace

XML commonly declares a default namespace right on the root element:

```xml
<catalog xmlns="urn:example:catalog">
    <book id="b-101">
        <title>Java Concurrency</title>
    </book>
</catalog>
```

Looking at the document, it is tempting to write the XPath `/catalog/book/title` and expect to get the title element. However, with XPath 1.0 provided by JAXP in Java, an unprefixed element name in an XPath expression represents an element in the empty namespace. It does not automatically inherit the default namespace declared in the XML.

Therefore, the expression `/catalog/book/title` does not match the elements in the example above. The right approach is to declare a prefix for the query, map that prefix to the document's namespace URI, and use the prefix in XPath:

```text
/c:catalog/c:book/c:title
```

The prefix `c` is just a name chosen by the query. It does not need to match any prefix name in the XML, and the XML document does not even need to declare that prefix.

Java provides the `javax.xml.xpath` API since Java 5 to compile and evaluate XPath. This API remains useful in modern JDKs; the standard XPath implementation bundled with the JDK supports XPath 1.0. This lesson focuses on namespace-aware DOM, `NamespaceContext`, choosing the right namespace for elements and attributes, and common mistakes when querying XML.

After this lesson, you will be able to:

1. Explain why unprefixed names in XPath 1.0 do not automatically use the XML default namespace.
2. Enable namespace-aware mode when parsing XML into DOM.
3. Map query prefixes to namespace URIs using `NamespaceContext`.
4. Query documents with a default namespace, multiple namespaces, and different prefixes.
5. Distinguish element namespaces from unprefixed attributes.
6. Use XPath variables to pass external data into expressions without string concatenation.
7. Handle namespaces in queries, testing, and securing the XML parsing process.

## 2. Namespaces in XML are URIs, not prefix names

Namespaces help distinguish element and attribute names that share the same local name but belong to different vocabularies. A namespaced name is logically identified by the pair of namespace URI and local name.

For example, the following two elements can use two different prefixes while belonging to the same namespace:

```xml
<a:book xmlns:a="urn:example:catalog"/>
<c:book xmlns:c="urn:example:catalog"/>
```

Both have the same expanded name: namespace URI `urn:example:catalog` and local name `book`. The prefix is only an alias declared within the XML scope.

Conversely, two elements with the same local name but different namespace URIs are two distinct names:

```xml
<book xmlns="urn:example:catalog"/>
<book xmlns="urn:example:archive"/>
```

XPath namespace matching relies on the namespace URI mapped for the prefix in the expression. Do not match namespaces by comparing the prefix string appearing in the XML file.

### 2.1. A namespace URI is not necessarily a reachable address

A namespace URI typically takes URI form to identify a set of names. The parser does not need to fetch content from that URI just to determine the namespace. Do not treat a namespace URI as a URL that the application must call over the network.

A namespace URI is an identifier value and is matched strictly. Letter casing, hyphens, trailing slashes, or character differences can produce a different URI. Use the exact URI specified by the XML contract.

## 3. Default namespace applies to unprefixed elements

In XML Namespaces, an `xmlns` declaration without a prefix sets the default namespace for unprefixed elements within the declaration's scope:

```xml
<catalog xmlns="urn:example:catalog">
    <book>
        <title>Java</title>
    </book>
</catalog>
```

The `catalog`, `book`, and `title` elements all belong to namespace `urn:example:catalog`, even though the names written in XML have no prefix.

The default declaration can be changed or cancelled on a child element:

```xml
<catalog xmlns="urn:example:catalog">
    <book>
        <title>In catalog namespace</title>
        <note xmlns="">No namespace</note>
    </book>
</catalog>
```

The `note` element is in the empty namespace because `xmlns=""` cancels the default namespace within its scope. When querying, namespaced elements must be distinguished from unnamespaced elements.

## 4. Why doesn't XPath 1.0 automatically use the default namespace?

In XPath 1.0, an unprefixed QName in a node test is interpreted as a name in the empty namespace. This rule does not automatically reference the default namespace declared in the XML document.

For a document with the default namespace `urn:example:catalog`, the expression:

```text
/catalog/book/title
```

searches for `catalog`, `book`, `title` elements in no namespace. It does not match the DOM tree above.

A prefix must be used in the expression:

```text
/c:catalog/c:book/c:title
```

and the prefix `c` mapped to `urn:example:catalog` through `NamespaceContext`.

### 4.1. Prefixes in XPath do not need to appear in XML

An XML document can use a default namespace while XPath uses prefix `c`. This is completely valid:

```xml
<catalog xmlns="urn:example:catalog">
    <book id="b-101"/>
</catalog>
```

```text
/c:catalog/c:book
```

In the namespace context, `c` is mapped to `urn:example:catalog`. The prefix `c` belongs to the XPath expression, not a requirement to modify the input XML.

If XML uses prefix `x`, the query can still use `c` as long as both represent the same namespace URI.

## 5. Parsing DOM with namespace-aware mode

Before evaluating XPath on DOM, tell the parser to recognize namespaces:

```java
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();

factory.setNamespaceAware(true);

DocumentBuilder builder = factory.newDocumentBuilder();
Document document = builder.parse(inputStream);
```

`setNamespaceAware(true)` must be called before creating the `DocumentBuilder` and parsing the document. If DOM is parsed with namespace awareness turned off, namespace information in nodes may not be represented as the application expects; adding `NamespaceContext` to XPath afterward cannot recover metadata that the parser did not record.

With namespace-aware DOM, you can read:

- `Node.getNamespaceURI()` to get the namespace URI.
- `Node.getLocalName()` to get the local name.
- `Node.getPrefix()` to get the prefix currently used in the document, if any.

Do not rely on `Node.getNodeName()` to compare namespaces. That value can contain a document prefix such as `x:book`; the prefix can change while the expanded name remains the same.

## 6. Declaring NamespaceContext for XPath

`NamespaceContext` is the JAXP interface for providing mappings from prefixes in an XPath expression to namespace URIs. The XPath engine uses this context to resolve prefixed QNames.

Main methods:

| Method | Role |
| --- | --- |
| `getNamespaceURI(prefix)` | Returns the namespace URI corresponding to prefix |
| `getPrefix(namespaceURI)` | Returns one prefix representing the namespace URI |
| `getPrefixes(namespaceURI)` | Returns an iterator of prefixes representing the namespace URI |

Example of a simple mapping:

```java
import java.util.Collections;
import java.util.Iterator;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;

public final class CatalogNamespaceContext
        implements NamespaceContext {

    private static final String CATALOG_NS =
            "urn:example:catalog";

    public String getNamespaceURI(String prefix) {
        if (prefix == null) {
            throw new IllegalArgumentException("prefix must not be null");
        }
        if ("xml".equals(prefix)) {
            return XMLConstants.XML_NS_URI;
        }
        if ("xmlns".equals(prefix)) {
            return XMLConstants.XMLNS_ATTRIBUTE_NS_URI;
        }
        if ("c".equals(prefix)) {
            return CATALOG_NS;
        }
        return XMLConstants.NULL_NS_URI;
    }

    public String getPrefix(String namespaceURI) {
        if (namespaceURI == null) {
            throw new IllegalArgumentException(
                    "namespaceURI must not be null");
        }
        if (CATALOG_NS.equals(namespaceURI)) {
            return "c";
        }
        if (XMLConstants.XML_NS_URI.equals(namespaceURI)) {
            return "xml";
        }
        if (XMLConstants.XMLNS_ATTRIBUTE_NS_URI.equals(namespaceURI)) {
            return "xmlns";
        }
        return null;
    }

    public Iterator<String> getPrefixes(String namespaceURI) {
        String prefix = getPrefix(namespaceURI);
        if (prefix == null) {
            return Collections.<String>emptyList().iterator();
        }
        return Collections.singletonList(prefix).iterator();
    }
}
```

Rules to remember:

- The `xml` and `xmlns` prefixes have namespace URIs reserved by the specification.
- Unknown prefixes return `XMLConstants.NULL_NS_URI`.
- Unknown namespace URIs in `getPrefix` can return `null`.
- Do not return the XML default namespace URI for the empty prefix expecting XPath 1.0 to apply it automatically.
- Prefixes used by XPath must be explicitly mapped.

### 6.1. Generic NamespaceContext from a Map

For applications with many namespaces, avoid writing an if branch for each prefix. A context can be built from a configuration map:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;

public final class MapNamespaceContext
        implements NamespaceContext {

    private final Map<String, String> prefixToUri;

    public MapNamespaceContext(Map<String, String> mappings) {
        Map<String, String> copy =
                new HashMap<String, String>(mappings);

        copy.put("xml", XMLConstants.XML_NS_URI);
        copy.put("xmlns", XMLConstants.XMLNS_ATTRIBUTE_NS_URI);
        this.prefixToUri = Collections.unmodifiableMap(copy);
    }

    public String getNamespaceURI(String prefix) {
        if (prefix == null) {
            throw new IllegalArgumentException("prefix must not be null");
        }
        if (prefix.length() == 0) {
            return XMLConstants.NULL_NS_URI;
        }

        String uri = prefixToUri.get(prefix);
        return uri == null ? XMLConstants.NULL_NS_URI : uri;
    }

    public String getPrefix(String namespaceURI) {
        if (namespaceURI == null) {
            throw new IllegalArgumentException(
                    "namespaceURI must not be null");
        }

        for (Map.Entry<String, String> entry : prefixToUri.entrySet()) {
            if (namespaceURI.equals(entry.getValue())) {
                return entry.getKey();
            }
        }
        return null;
    }

    public Iterator<String> getPrefixes(String namespaceURI) {
        if (namespaceURI == null) {
            throw new IllegalArgumentException(
                    "namespaceURI must not be null");
        }

        List<String> result = new ArrayList<String>();
        for (Map.Entry<String, String> entry : prefixToUri.entrySet()) {
            if (namespaceURI.equals(entry.getValue())) {
                result.add(entry.getKey());
            }
        }
        return result.iterator();
    }
}
```

When using a generic context, validate the input map: non-empty prefixes, no overriding reserved prefixes, non-null URIs, and no unintended conflicting configurations. The example above illustrates lookup; production code should validate the map upon initialization.

## 7. Querying a document with a default namespace

Combining namespace-aware DOM, XPath, and NamespaceContext:

```java
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

DocumentBuilderFactory documentFactory =
        DocumentBuilderFactory.newInstance();
documentFactory.setNamespaceAware(true);

Document document =
        documentFactory.newDocumentBuilder().parse(inputStream);

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(new CatalogNamespaceContext());

String expression =
        "/c:catalog/c:book/c:title/text()";

NodeList titles = (NodeList) xpath.evaluate(
        expression,
        document,
        XPathConstants.NODESET
);

for (int i = 0; i < titles.getLength(); i++) {
    System.out.println(titles.item(i).getNodeValue());
}
```

The expression uses prefix `c` even though XML declares a default namespace. NamespaceContext resolves the prefix to the URI and the XPath engine matches the expanded name.

The `NODESET` result is the set of matching nodes. If there are no nodes, `NodeList.getLength()` returns 0; that is not an XPath syntax error.

## 8. Prefixes in XML and prefixes in XPath can differ

Suppose XML uses prefix `x`:

```xml
<x:catalog xmlns:x="urn:example:catalog">
    <x:book>
        <x:title>Java</x:title>
    </x:book>
</x:catalog>
```

XPath can use prefix `c`:

```text
/c:catalog/c:book/c:title
```

If `c` and `x` both represent `urn:example:catalog` in their respective contexts, the query still matches. XPath does not compare the prefix names written in the document; it compares namespace URIs and local names.

This keeps queries independent of how XML providers choose prefixes. When a document changes from prefix `x` to `doc` while the URI remains the same, XPath using query prefix `c` continues to work.

## 9. Documents with multiple namespaces

An XML document can use a default namespace for business elements and another namespace for metadata:

```xml
<catalog xmlns="urn:example:catalog"
         xmlns:m="urn:example:metadata">
    <book id="b-101" m:status="published">
        <title>Java</title>
        <m:reviewed>true</m:reviewed>
    </book>
</catalog>
```

Declare two prefixes for the query:

```java
Map<String, String> mappings =
        new HashMap<String, String>();

mappings.put("c", "urn:example:catalog");
mappings.put("m", "urn:example:metadata");

xpath.setNamespaceContext(new MapNamespaceContext(mappings));
```

Then query elements in the catalog namespace and metadata namespace:

```text
/c:catalog/c:book[m:reviewed = 'true']/c:title
```

Prefixes `c` and `m` are aliases in XPath. They can differ from the prefixes in the XML document, but the URIs must match exactly.

If the same namespace URI is mapped with multiple prefixes, those prefixes all represent the same expanded name. Choose readable and consistent prefix names in code so expressions remain maintainable.

## 10. Default namespace does not apply to unprefixed attributes

An easy point to confuse: the default namespace in XML applies to unprefixed elements, but does not apply to unprefixed attributes.

With the XML:

```xml
<book xmlns="urn:example:catalog"
      xmlns:m="urn:example:metadata"
      id="b-101"
      m:status="published"/>
```

The namespaced names:

| Node | Namespace URI | Local name |
| --- | --- | --- |
| Element `book` | `urn:example:catalog` | `book` |
| Attribute `id` | Empty namespace | `id` |
| Attribute `m:status` | `urn:example:metadata` | `status` |

Therefore, the correct XPath to select the attributes:

```text
/c:book/@id
/c:book/@m:status
```

`@id` needs no prefix because that attribute belongs to the empty namespace. `@m:status` needs a prefix because the attribute is declared with a namespace URI.

Do not write `@c:id` just because the parent element belongs to the catalog namespace. An element's namespace does not automatically propagate to its attributes.

## 11. Elements that reset the default namespace

XML can cancel the default namespace on a subtree:

```xml
<catalog xmlns="urn:example:catalog">
    <book>
        <title>In catalog</title>
        <note xmlns="">Outside catalog namespace</note>
    </book>
</catalog>
```

`c:catalog`, `c:book`, and `c:title` belong to the catalog namespace. `note` belongs to no namespace.

Note can be selected using an unprefixed name:

```text
/c:catalog/c:book/note
```

Or by checking the namespace explicitly:

```text
/c:catalog/c:book/*[local-name() = 'note'
                    and namespace-uri() = '']
```

Do not use unprefixed names to query elements in the default namespace; only use them when the element actually belongs to the empty namespace.

## 12. Using local-name() and namespace-uri()

XPath can be written without prefixes by checking local name and namespace URI:

```text
//*[local-name() = 'book'
   and namespace-uri() = 'urn:example:catalog']
```

This approach is useful when handling documents whose prefixes are unknown or when diagnosing namespace structures. However, it has drawbacks:

- Expressions are longer and harder to read.
- Easy to omit the namespace URI condition and accidentally select multiple elements sharing the same local name.
- Harder to maintain when expressions have many steps and multiple namespaces.
- May force the XPath engine to inspect more nodes than a specific path.

Prefer prefixes with NamespaceContext when the namespace URI is known. Use `local-name()` and `namespace-uri()` when flexible querying is genuinely required, and always check both conditions.

## 13. Using XPathVariableResolver for input data

Do not concatenate external data directly into an XPath string. String concatenation can break syntax, alter expression meaning, or introduce XPath injection.

Unsafe example:

```java
String userId = request.getParameter("id");

String expression =
        "/c:catalog/c:book[@id='" + userId + "']";

Node node = (Node) xpath.evaluate(
        expression, document, XPathConstants.NODE);
```

If the value contains quotes or XPath syntax, the expression can be altered. JAXP provides `XPathVariableResolver` to resolve variables in expressions:

```java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPathVariableResolver;

final String requestedId = validatedId;

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        if (new QName("bookId").equals(variableName)) {
            return requestedId;
        }
        return null;
    }
});

XPathExpression expression =
        xpath.compile("/c:catalog/c:book[@id = $bookId]");

Node selected = (Node) expression.evaluate(
        document, XPathConstants.NODE);
```

The XPath expression is compiled with variable `$bookId`. The resolver supplies the data value according to the API contract. The value is passed as data rather than concatenated into the XPath grammar.

Points to note:

- Configure the resolver before compiling the expression.
- Only resolve variable QNames expected by the application.
- Check null and variable data types.
- Variables replace values, not element names, attribute names, operators, or XPath syntax fragments.
- If dynamic node names must be selected, use a QName allowlist or construct the expression from controlled structures.

## 14. Compiling and reusing XPathExpression

`XPath.compile(String)` compiles an expression into an `XPathExpression`. When a query is used multiple times, compiling once can avoid repeated syntax parsing:

```java
XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(new CatalogNamespaceContext());

XPathExpression findTitles =
        xpath.compile("/c:catalog/c:book/c:title");

NodeList titles = (NodeList) findTitles.evaluate(
        document, XPathConstants.NODESET);
```

The same expression can be used for multiple DOM documents with matching namespace structures. NamespaceContext is part of the XPath configuration at compile time; build the proper context before compiling.

Do not assume every XPath object is thread-safe. `XPathFactory`, `XPath`, and `XPathExpression` objects are not designed to be shared arbitrarily across threads or invoked concurrently in nested calls. Create instances per request/thread or synchronize properly if there is a reason to reuse them. Do not share a single global mutable XPath across multiple requests.

## 15. Choosing result types and handling missing nodes

JAXP defines common result types via `XPathConstants`:

| Type | Purpose |
| --- | --- |
| `NODESET` | Node set |
| `NODE` | Single node |
| `STRING` | String value |
| `NUMBER` | Numeric value |
| `BOOLEAN` | Boolean value |

Example checking whether any books exist:

```java
Boolean hasBook = (Boolean) xpath.evaluate(
        "/c:catalog/c:book",
        document,
        XPathConstants.BOOLEAN
);
```

Example retrieving a string:

```java
String firstTitle = xpath.evaluate(
        "string((/c:catalog/c:book/c:title)[1])",
        document
);
```

With a `NODE` result, the return value can be `null` if no node matches. With `NODESET`, check the NodeList length. With `STRING`, an empty string can be a valid result; do not equate it with a syntax error.

Choose the return type fitting the purpose. If only checking existence, a boolean type usually expresses intent more clearly than fetching the entire NodeList.

## 16. Securing the XML parser before running XPath

XPath only evaluates an already parsed data tree. XML External Entity (XXE) risks and external resource loading mainly arise while the parser reads XML, before XPath is evaluated.

For untrusted XML, configure the parser according to the application's security policy. Example with JAXP on modern JDKs:

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();

factory.setNamespaceAware(true);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

// Chặn truy cập external DTD và schema theo JAXP.
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

// Với parser hỗ trợ các feature này, từ chối DOCTYPE và external entities.
factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true);
factory.setFeature(
        "http://xml.org/sax/features/external-general-entities",
        false);
factory.setFeature(
        "http://xml.org/sax/features/external-parameter-entities",
        false);
factory.setFeature(
        "http://apache.org/xml/features/nonvalidating/load-external-dtd",
        false);
```

Specific feature URIs depend on the parser provider; the application must check support and handle configuration errors with a fail-closed policy. Do not silently ignore an important security setting when the parser does not support it.

`setExpandEntityReferences(false)` is not a complete XXE safeguard on its own. DOCTYPE, external entities, and external resource access permissions must be controlled. The `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` attributes belong to modern JAXP; check the target runtime if maintaining applications on older JDKs.

Do not disable protections just so an untrusted document can fetch DTDs or entities over the network. If business requirements need DTDs, design an allowlist resolver and trusted resource store rather than allowing arbitrary access.

## 17. Testing namespaces and XPath

Tests should construct small XMLs covering default namespaces, changing prefixes, and multiple namespaces. Do not test only on a single sample file.

Important cases:

| Case | Expectation |
| --- | --- |
| Element with default namespace | XPath needs a query prefix mapped to the URI |
| Element without namespace | Unprefixed XPath name test can match |
| XML prefix renamed while URI stays the same | Query continues to work |
| Namespace URI changed | Query with old mapping no longer matches |
| Unprefixed attribute under default namespace | Attribute belongs to empty namespace |
| Prefixed attribute | Needs prefix mapped to corresponding URI |
| Child element using `xmlns=""` | Child element belongs to empty namespace |
| No matching nodes | Empty NODESET or null NODE |
| XPath variable containing quotes | Value passed as variable, does not alter grammar |
| XML with DOCTYPE/external entity | Parser rejects or handles per security policy |

Simple test example with an XML string:

```java
String xml =
        "<catalog xmlns='urn:example:catalog'>" +
        "<book id='b-1'><title>Java</title></book>" +
        "</catalog>";

DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);

Document document = factory.newDocumentBuilder().parse(
        new org.xml.sax.InputSource(
                new java.io.StringReader(xml)));

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(new CatalogNamespaceContext());

Double count = (Double) xpath.evaluate(
        "count(/c:catalog/c:book)",
        document,
        XPathConstants.NUMBER
);

if (count.doubleValue() != 1.0d) {
    throw new AssertionError("Expected one book");
}
```

In real tests, use JUnit or the project's existing framework. Tests should fix namespace URIs and verify results by expanded name, rather than relying on incidental prefixes in XML.

## 18. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `/catalog/book` with a default namespace | Fails to select desired elements | Pick a prefix in XPath and map the URI |
| Thinking XPath prefix must match XML prefix | Query depends on document serialization style | Use a separate prefix, same URI |
| Forgetting `setNamespaceAware(true)` | DOM lacks expected namespace information | Enable before parsing |
| Comparing `getNodeName()` | Breaks when document prefix changes | Compare namespace URI and local name |
| Mapping prefix to the wrong URI | Nodes are not selected | Verify exact URI |
| Assuming default namespace applies to attributes | Queries wrong attribute | Unprefixed attributes belong to empty namespace |
| Using empty prefix to map default namespace for XPath 1.0 | Unprefixed name tests still have no namespace | Use an explicit prefix |
| Using `local-name()` while omitting `namespace-uri()` | Wrongly selects nodes with same local name in another namespace | Check both |
| Concatenating user data into XPath | XPath injection or syntax errors | Use XPathVariableResolver |
| Using one global mutable XPath | Race conditions or undefined behavior under concurrent access | Use separate instances or synchronize |
| Parsing untrusted XML without hardening parser | XXE or external resource access | Configure parser before parsing |
| Thinking XPath handles XXE after parsing | Misses risks located in the parser | Secure DocumentBuilderFactory |
| Treating null NODE and empty NODESET as syntax errors | Mishandles valid results | Check return type and no-node cases |

## 19. Self-assessment exercises

### Exercise 1. Default namespace

XML declares `xmlns="urn:shop"` on root. Does XPath 1.0 `/shop` select root?

**Answer:** No. The unprefixed `shop` name test searches for an element in the empty namespace. A query prefix such as `s:shop` must be used with `s` mapped to `urn:shop`.

### Exercise 2. Different prefixes

XML uses `x:book` with URI `urn:book`. Can XPath using `b:book` select the node?

**Answer:** Yes, if NamespaceContext maps `b` to the exact `urn:book`. Prefixes are not namespace identities.

### Exercise 3. Attribute

In `<book xmlns="urn:book" id="1"/>`, which namespace does attribute `id` belong to?

**Answer:** Empty namespace. The default namespace does not apply to unprefixed attributes.

### Exercise 4. DOM

Which method must be called on DocumentBuilderFactory before parsing XML so DOM recognizes namespaces?

**Answer:** `setNamespaceAware(true)`.

### Exercise 5. NamespaceContext

Which method maps a query prefix to a namespace URI?

**Answer:** `NamespaceContext.getNamespaceURI(String prefix)`.

### Exercise 6. Input data

Should a user ID be concatenated into an XPath literal?

**Answer:** No. Use XPath variables and `XPathVariableResolver` to pass the value as data.

### Exercise 7. No results

How should XPath evaluate with `XPathConstants.NODESET` finding no nodes be handled?

**Answer:** Check that `NodeList.getLength()` equals 0; this is a valid empty result.

### Exercise 8. XML security

Why must the parser be hardened before running XPath?

**Answer:** External entities and DTD access occur while parsing XML. XPath evaluates DOM afterward, so it does not replace parser protection.

## 20. Checklist when querying XML with namespaces

1. Is namespace-aware enabled on DocumentBuilderFactory before parsing?
2. Are namespace URIs determined from the XML contract rather than guessed from prefixes?
3. Does XPath use explicit prefixes for elements belonging to the default namespace?
4. Does NamespaceContext map query prefixes to the right URIs?
5. Are xml/xmlns prefixes and unknown prefixes handled properly?
6. Are unprefixed elements and unprefixed attributes distinguished?
7. Are child elements resetting the namespace with `xmlns=""` accounted for?
8. Are URIs together with local names used instead of comparing nodeName containing prefixes?
9. Is XPathVariableResolver used instead of concatenating external data into expressions?
10. Are appropriate result types NODE/NODESET/STRING/BOOLEAN checked?
11. Is unsafe sharing of mutable XPath across threads avoided?
12. Is the parser hardened against untrusted XML?
13. Are security features tested on the deployed parser provider?
14. Do tests cover default namespaces, renamed prefixes, attributes, and the empty namespace?
15. Are JAXP XPath 1.0 limitations confirmed when choosing expressions?

## 21. References

- [Java SE 26 API — javax.xml.xpath](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/xpath/package-summary.html): JAXP XPath API, XPathFactory, XPath, XPathExpression, and resolvers.
- [Java SE 26 API — NamespaceContext](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/namespace/NamespaceContext.html): contract for mapping prefixes and namespace URIs.
- [Java SE 26 API — DocumentBuilderFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html): namespace-aware, secure processing, and DOM parser configuration.
- [W3C — XML Namespaces](https://www.w3.org/TR/xml-names/): namespace URI, prefix, default namespace, and attribute namespace rules.
- [W3C — XML Path Language (XPath) Version 1.0](https://www.w3.org/TR/1999/REC-xpath-19991116/): QName, node test, and namespaces in XPath 1.0.
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): secure parser configuration when processing untrusted XML.

**Takeaway:** Default namespaces in XML apply to unprefixed elements, but XPath 1.0 does not automatically adopt that namespace for unprefixed name tests. Enable namespace-aware when parsing DOM, map an arbitrary query prefix to the namespace URI via NamespaceContext, and use that prefix in XPath. Unprefixed attributes still belong to the empty namespace; external data should be passed via XPath variables instead of string concatenation.
