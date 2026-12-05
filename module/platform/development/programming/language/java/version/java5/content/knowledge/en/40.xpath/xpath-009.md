# NamespaceContext and Prefix Mapping

## 1. Why does XPath need NamespaceContext?

XML namespaces allow multiple vocabularies to share a single document without colliding on element names. A namespaced name is identified by the pair **namespace URI + local name**; a prefix is only a shorthand alias for that URI.

Example:

```xml
<inv:invoice xmlns:inv="urn:example:invoice"
             xmlns:com="urn:example:common">
    <inv:line>
        <com:sku>BK-100</com:sku>
    </inv:line>
</inv:invoice>
```

In this document, `inv` is the prefix for namespace `urn:example:invoice`, and `com` is the prefix for `urn:example:common`.

When writing XPath in Java, the expression can also use prefixes:

```xpath
/inv:invoice/inv:line/com:sku
```

The XPath engine needs to know which namespace URI each prefix in the expression corresponds to. `NamespaceContext` supplies that mapping to XPath. It does not modify the XML, does not add namespace declarations to the DOM, and does not require the prefixes in the expression to match the prefixes used in the source document.

## 2. Namespace URI is the identifier; prefix is only an alias

The following two documents can describe the exact same element name:

```xml
<inv:invoice xmlns:inv="urn:example:invoice"/>
<doc:invoice xmlns:doc="urn:example:invoice"/>
```

The prefixes differ, but the namespace URI and local name are the same. In terms of namespaces, the two element names are equivalent.

Conversely, two different URIs form two different namespaces even if the same prefix is used:

```xml
<inv:invoice xmlns:inv="urn:example:invoice"/>
<inv:invoice xmlns:inv="urn:example:billing"/>
```

Do not match namespaces by prefix name or by display name string. Use the exact URI. Namespace URIs are compared as identifier strings; letter casing and trailing slashes in the URI can make them different.

In XPath, the prefixes used by the expression are mapped independently:

```xpath
/invoice:invoice/invoice:line/common:sku
```

The expression above can still select elements in the first XML example if the context maps:

| Prefix in XPath | Namespace URI |
| --- | --- |
| `invoice` | `urn:example:invoice` |
| `common` | `urn:example:common` |

The prefix name in XPath is chosen by the expression author. The condition is that the prefix must be declared in NamespaceContext before compiling the XPath.

## 3. Contract of NamespaceContext

`javax.xml.namespace.NamespaceContext` has three methods:

| Method | Role |
| --- | --- |
| `getNamespaceURI(String prefix)` | Looks up the namespace URI corresponding to prefix |
| `getPrefix(String namespaceURI)` | Returns one prefix representing the namespace URI |
| `getPrefixes(String namespaceURI)` | Returns an iterator of the prefixes mapped to the URI |

Important rules of the contract:

- Passing a `null` argument throws `NullPointerException`.
- An unknown prefix must return `XMLConstants.NULL_NS_URI`, i.e., the empty string.
- An unmapped namespace URI must cause `getPrefix()` to return `null`.
- An unmapped namespace URI must cause `getPrefixes()` to return an empty iterator.
- `xml` is always mapped to `http://www.w3.org/XML/1998/namespace`.
- `xmlns` is always mapped to `http://www.w3.org/2000/xmlns/`.

One namespace URI can have multiple prefixes. `getPrefix()` only returns one prefix; do not rely on it always returning a specific alias if multiple aliases exist. Use `getPrefixes()` when you need to list all of them.

Example:

```java
NamespaceContext context = ...;

String uri = context.getNamespaceURI("inv");
String onePrefix = context.getPrefix("urn:example:invoice");
Iterator<String> prefixes =
        context.getPrefixes("urn:example:invoice");
```

## 4. NamespaceContext does not automatically read prefixes from XML

A common misconception is thinking XPath automatically reads all namespace declarations in the document and uses those prefixes in the expression. With JAXP XPath, a NamespaceContext must be provided for the prefixes written in the XPath expression.

For example, XML declares `inv` while XPath uses `i`:

```xml
<inv:invoice xmlns:inv="urn:example:invoice">
    <inv:number>INV-2026-001</inv:number>
</inv:invoice>
```

XPath can still use a different alias:

```xpath
/i:invoice/i:number
```

As long as the context maps `i` to `urn:example:invoice`. This keeps the expression stable even when the input document changes its prefix from `inv` to `doc`.

NamespaceContext also does not make DOM namespace-aware. When parsing XML for XPath use, namespace awareness must be enabled on the DOM parser:

```java
DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);
```

If the DOM is built without enabling namespace awareness, nodes may lack namespace URI/local name as required by namespace-aware XPath; prefix mapping alone cannot fix parsing with the wrong namespace model.

## 5. Default namespace and unprefixed names in XPath

XML can declare a default namespace:

```xml
<invoice xmlns="urn:example:invoice">
    <line id="10">
        <sku>BK-100</sku>
    </line>
</invoice>
```

In this XML, the invoice, line, and sku elements belong to namespace `urn:example:invoice`. However, in XPath 1.0, an unprefixed QName in a node test is interpreted as a name in **no namespace**.

NamespaceContext can still map the default prefix (empty string) when the application needs to describe the XML default namespace. However, that mapping does not make unprefixed QNames in XPath 1.0 automatically select the default namespace; use an explicit prefix in the expression.

Therefore, the following expression will normally not select the invoice element above:

```xpath
/invoice/line/sku
```

Choose a prefix yourself in XPath and map it to the default namespace URI:

```xpath
/inv:invoice/inv:line/inv:sku
```

NamespaceContext does not require prefix `inv` to appear in the XML; it only needs to map `inv` to `urn:example:invoice`.

Another point: the default namespace applies to unprefixed element names, but does not automatically apply to unprefixed attribute names. In the example above, `@id` belongs to no namespace. If an attribute is declared with a prefix, XPath must also use a corresponding prefix:

```xml
<invoice xmlns="urn:example:invoice"
         xmlns:meta="urn:example:metadata"
         meta:source="import">
    <line id="10"/>
</invoice>
```

`@id` has no namespace; `@meta:source` belongs to namespace `urn:example:metadata`.

## 6. Creating NamespaceContext with a simple mapping

If an application only has a few fixed prefixes, NamespaceContext can be implemented from two maps:

- Prefix → namespace URI to serve `getNamespaceURI()`.
- Namespace URI → list of prefixes to serve `getPrefix()` and `getPrefixes()`.

Example of an immutable implementation, suitable for fixed namespace configurations:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;

public final class MapNamespaceContext implements NamespaceContext {
    private final Map<String, String> prefixToUri;
    private final Map<String, List<String>> uriToPrefixes;

    public MapNamespaceContext(Map<String, String> mappings) {
        if (mappings == null) {
            throw new NullPointerException("mappings");
        }

        Map<String, String> forward =
                new LinkedHashMap<String, String>();
        forward.put(XMLConstants.XML_NS_PREFIX, XMLConstants.XML_NS_URI);
        forward.put(XMLConstants.XMLNS_ATTRIBUTE,
                XMLConstants.XMLNS_ATTRIBUTE_NS_URI);

        for (Map.Entry<String, String> entry : mappings.entrySet()) {
            String prefix = entry.getKey();
            String uri = entry.getValue();
            if (prefix == null) {
                throw new NullPointerException("prefix");
            }
            if (uri == null) {
                throw new NullPointerException("namespace URI");
            }

            if (XMLConstants.XML_NS_PREFIX.equals(prefix)
                    && !XMLConstants.XML_NS_URI.equals(uri)) {
                throw new IllegalArgumentException(
                        "The xml prefix has a reserved namespace URI");
            }
            if (XMLConstants.XMLNS_ATTRIBUTE.equals(prefix)
                    && !XMLConstants.XMLNS_ATTRIBUTE_NS_URI.equals(uri)) {
                throw new IllegalArgumentException(
                        "The xmlns prefix has a reserved namespace URI");
            }
            if (XMLConstants.XML_NS_URI.equals(uri)
                    && !XMLConstants.XML_NS_PREFIX.equals(prefix)) {
                throw new IllegalArgumentException(
                        "The XML namespace URI must use the xml prefix");
            }
            if (XMLConstants.XMLNS_ATTRIBUTE_NS_URI.equals(uri)
                    && !XMLConstants.XMLNS_ATTRIBUTE.equals(prefix)) {
                throw new IllegalArgumentException(
                        "The XMLNS namespace URI must use the xmlns prefix");
            }

            forward.put(prefix, uri);
        }

        Map<String, List<String>> reverse =
                new LinkedHashMap<String, List<String>>();
        for (Map.Entry<String, String> entry : forward.entrySet()) {
            List<String> prefixes = reverse.get(entry.getValue());
            if (prefixes == null) {
                prefixes = new ArrayList<String>();
                reverse.put(entry.getValue(), prefixes);
            }
            prefixes.add(entry.getKey());
        }

        Map<String, List<String>> immutableReverse =
                new LinkedHashMap<String, List<String>>();
        for (Map.Entry<String, List<String>> entry : reverse.entrySet()) {
            immutableReverse.put(
                    entry.getKey(),
                    Collections.unmodifiableList(
                            new ArrayList<String>(entry.getValue())));
        }

        this.prefixToUri = Collections.unmodifiableMap(forward);
        this.uriToPrefixes =
                Collections.unmodifiableMap(immutableReverse);
    }

    public String getNamespaceURI(String prefix) {
        if (prefix == null) {
            throw new NullPointerException("prefix");
        }
        String uri = prefixToUri.get(prefix);
        return uri == null ? XMLConstants.NULL_NS_URI : uri;
    }

    public String getPrefix(String namespaceURI) {
        if (namespaceURI == null) {
            throw new NullPointerException("namespaceURI");
        }
        List<String> prefixes = uriToPrefixes.get(namespaceURI);
        return prefixes == null || prefixes.isEmpty()
                ? null : prefixes.get(0);
    }

    public Iterator<String> getPrefixes(String namespaceURI) {
        if (namespaceURI == null) {
            throw new NullPointerException("namespaceURI");
        }
        List<String> prefixes = uriToPrefixes.get(namespaceURI);
        return prefixes == null
                ? Collections.<String>emptyList().iterator()
                : prefixes.iterator();
    }
}
```

The constructor copies the input data, builds the reverse map, and freezes the maps/lists. Callers cannot modify the namespace mappings after the context has been created. This gives XPath expressions stable behavior and avoids mutating the map while the application is using the context.

The implementation above also preserves the two reserved mappings `xml` and `xmlns`, rejects reassigning them to other URIs, and prevents reserved URIs from being assigned to arbitrary prefixes.

## 7. Configuring mappings and using with XPath

Once you have the context class, create the mapping for the expression:

```java
import java.util.LinkedHashMap;
import java.util.Map;
import javax.xml.namespace.NamespaceContext;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;

Map<String, String> mappings =
        new LinkedHashMap<String, String>();
mappings.put("inv", "urn:example:invoice");
mappings.put("common", "urn:example:common");

NamespaceContext context = new MapNamespaceContext(mappings);

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(context);

XPathExpression expression = xpath.compile(
        "/inv:invoice/inv:line/common:sku");
```

Order matters:

1. Create the prefix → URI mapping.
2. Attach the context using `setNamespaceContext()`.
3. Compile the XPath expression using those prefixes.
4. Evaluate the expression on the document.

Attach the context before compiling. A compiled XPathExpression should not be expected to automatically update its namespace mapping if the application later calls `setNamespaceContext()` on the XPath object.

## 8. Complete example: parsing DOM and querying namespaces

The following example uses prefixes in XPath that differ from the prefixes in XML. XML uses `inv` and `c`; the expression uses `doc` and `common`:

```java
import java.io.StringReader;
import java.util.LinkedHashMap;
import java.util.Map;
import javax.xml.namespace.NamespaceContext;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;
import org.xml.sax.InputSource;

String xml =
        "<inv:invoice xmlns:inv='urn:example:invoice' "
      + "xmlns:c='urn:example:common'>"
      + "  <inv:line><c:sku>BK-100</c:sku></inv:line>"
      + "  <inv:line><c:sku>BK-200</c:sku></inv:line>"
      + "</inv:invoice>";

DocumentBuilderFactory dbf =
        DocumentBuilderFactory.newInstance();
dbf.setNamespaceAware(true);
Document document = dbf.newDocumentBuilder().parse(
        new InputSource(new StringReader(xml)));

Map<String, String> mappings =
        new LinkedHashMap<String, String>();
mappings.put("doc", "urn:example:invoice");
mappings.put("common", "urn:example:common");

NamespaceContext context = new MapNamespaceContext(mappings);
XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(context);

XPathExpression expression = xpath.compile(
        "/doc:invoice/doc:line/common:sku");

NodeList nodes = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);

for (int i = 0; i < nodes.getLength(); i++) {
    System.out.println(nodes.item(i).getTextContent());
}
```

Output:

```text
BK-100
BK-200
```

The XPath engine matches the namespace URI mapped in the context against the namespace URI of the DOM nodes. Prefixes in XML and prefixes in XPath can differ and the query still works accurately.

## 9. Multiple prefixes mapped to the same namespace URI

A namespace URI can have multiple aliases:

```java
Map<String, String> mappings =
        new LinkedHashMap<String, String>();
mappings.put("inv", "urn:example:invoice");
mappings.put("invoice", "urn:example:invoice");
mappings.put("doc", "urn:example:invoice");
```

In that case:

- `getNamespaceURI("inv")`, `getNamespaceURI("invoice")`, and `getNamespaceURI("doc")` all return the same URI.
- `getPrefix("urn:example:invoice")` returns one of the registered prefixes.
- `getPrefixes("urn:example:invoice")` returns all the prefixes.

Do not write logic that depends on the prefix order returned by an arbitrary implementation. If a specific prefix is needed for output, manage that choice in application configuration rather than relying on `getPrefix()`.

## 10. Default namespace in XML: complete example

With the XML:

```xml
<invoice xmlns="urn:example:invoice">
    <line id="10">A</line>
</invoice>
```

Create the context:

```java
Map<String, String> mappings =
        new LinkedHashMap<String, String>();
mappings.put("i", "urn:example:invoice");
NamespaceContext context = new MapNamespaceContext(mappings);

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(context);

XPathExpression expression =
        xpath.compile("/i:invoice/i:line[@id='10']");
```

This expression correctly selects the line element in the default namespace. The condition `@id` has no prefix because the id attribute has no namespace. If the attribute belonged to another namespace, a prefix would have to be declared and a prefixed node test written for the attribute.

Do not try to use `setNamespaceContext` to make XPath treat unprefixed names as belonging to the XML default namespace. With XPath 1.0, the clear and reliable approach is to attach an explicit prefix in the expression.

## 11. Verifying the NamespaceContext contract

The context can be tested before using it in XPath:

```java
import javax.xml.XMLConstants;

NamespaceContext context = new MapNamespaceContext(mappings);

String invoiceUri = context.getNamespaceURI("inv");
if (!"urn:example:invoice".equals(invoiceUri)) {
    throw new IllegalStateException("Incorrect invoice namespace");
}

String unknown = context.getNamespaceURI("missing");
if (!XMLConstants.NULL_NS_URI.equals(unknown)) {
    throw new IllegalStateException("Unknown prefix must map to empty URI");
}

if (context.getPrefix("urn:example:unknown") != null) {
    throw new IllegalStateException("Unexpected namespace mapping");
}
```

Check additional cases:

| Case | Expected result |
| --- | --- |
| Declared prefix | Returns the exact namespace URI |
| Undeclared prefix | Returns `XMLConstants.NULL_NS_URI` |
| Declared URI | Returns one prefix |
| Undeclared URI | `getPrefix()` returns `null` |
| URI with multiple prefixes | `getPrefixes()` lists the prefixes |
| Null argument | Throws `NullPointerException` |
| Prefix `xml` | Always returns XML namespace URI |
| Prefix `xmlns` | Always returns XMLNS namespace URI |

These checks help detect namespace configuration errors before XPath returns an empty NodeList, which could be mistaken for a document containing no data.

## 12. Compiling and reusing XPathExpression

If the same query is run on multiple documents sharing the same namespace structure, the expression can be compiled once and evaluated multiple times:

```java
XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(context);

XPathExpression findSku =
        xpath.compile("/inv:invoice/inv:line/com:sku");

NodeList firstResult = (NodeList) findSku.evaluate(
        firstDocument, XPathConstants.NODESET);
NodeList secondResult = (NodeList) findSku.evaluate(
        secondDocument, XPathConstants.NODESET);
```

XPathExpression retains the compiled expression along with the static context at compile time. When namespace mappings change, compile a new expression with the new context.

Do not arbitrarily share the same XPath or XPathExpression object across multiple threads. JAXP makes no general thread-safety guarantees for these objects; create separate instances per task/thread or synchronize according to application design.

If only the source document changes while the namespace mapping and expression stay the same, reusing the expression can reduce expression parsing overhead. Measure performance in real workloads before adding complex caching.

## 13. Diagnosing empty XPath results

When an expression is valid yet selects no nodes, check in order:

1. Was `setNamespaceAware(true)` enabled on the DOM parser?
2. Is the namespace URI in NamespaceContext strictly exact?
3. Are the prefixes appearing in the XPath expression registered?
4. Is the XML default namespace being confused with unprefixed names in XPath?
5. Does the attribute being queried actually belong to a namespace?
6. Does the namespace URI have a trailing slash or different casing compared to the configuration?
7. Does the expression accidentally use the parent or child element's namespace?

To inspect a node, you can check:

```java
System.out.println(node.getNodeName());
System.out.println(node.getLocalName());
System.out.println(node.getNamespaceURI());
```

`getNodeName()` usually includes the prefix in the qualified name; `getLocalName()` and `getNamespaceURI()` help determine the expanded name when DOM is parsed namespace-aware.

Avoid fixing bugs by stripping namespaces from the expression or only matching local-name() for all nodes. That approach can accidentally select elements with the same local name belonging to a different vocabulary.

## 14. Security and untrusted namespace data

NamespaceContext is XPath's name-resolution configuration, not an XML security mechanism. When processing untrusted XML:

- Configure the DOM parser to restrict external entities and external DTDs per application security policy.
- Only allow namespace URIs and prefixes within the set of vocabularies supported by the application.
- Do not take a namespace URI from input and automatically fetch the corresponding URL; a namespace URI is an identifier, not by default a network address to access.
- Do not concatenate user data directly into XPath expressions; use XPath variables if the API/provider supports them or validate data according to context.
- Limit XML size, depth, and processing time if data can be large or externally controlled.

If namespace mappings are loaded from external configuration, validate prefixes/URIs and keep the context immutable after creation. Do not let a request mutate mappings shared across requests.

## 15. Common mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Using XML's prefix directly in XPath without configuring context | XPath engine does not know that prefix | Attach NamespaceContext before compiling |
| Thinking XML and XPath prefixes must be identical | Prefix is only an alias | Map expression prefix to the right URI |
| Comparing by prefix instead of URI | Prefixes can change across documents | Use namespace URI + local name |
| Using `/invoice/line` on XML with default namespace | XPath 1.0 treats unprefixed names as no-namespace | Create a dedicated prefix in XPath |
| Thinking unprefixed attributes belong to the default namespace | Default namespace does not apply to unprefixed attributes | Query `@id` without prefix if attribute has no namespace |
| Forgetting to enable namespace awareness when parsing DOM | DOM nodes lack required namespace metadata | Call `setNamespaceAware(true)` |
| Returning `null` for unknown prefix in getNamespaceURI | Violates NamespaceContext contract | Return `XMLConstants.NULL_NS_URI` |
| Returning empty string for getPrefix when URI is unknown | Violates contract | Return `null` |
| Returning only one prefix when caller needs all | A URI can have multiple aliases | Implement getPrefixes completely |
| Modifying mapping after compiling XPath | Expression retained static context at compile time | Create new context and compile new expression |
| Using local-name() for all queries | Can mix nodes from different namespaces | Use exact prefix mapping |
| Thinking NamespaceContext prevents XXE | It only maps prefixes, does not configure parser | Harden XML parser separately |

## 16. Self-check exercises

### Exercise 1: Different prefixes

XML uses prefix `inv`, XPath uses prefix `i`. What condition lets the expression still select the right nodes?

**Answer:** NamespaceContext must map `i` to the exact URI that the `inv` elements in the XML are using. The prefixes do not need to match.

### Exercise 2: Default namespace

XML declares `<invoice xmlns="urn:example:invoice">`. Why does XPath `/invoice` not select this element in XPath 1.0?

**Answer:** Unprefixed QNames in XPath 1.0 belong to no namespace. Declare a prefix in NamespaceContext and use `/i:invoice`.

### Exercise 3: Unprefixed attribute

In `<line xmlns="urn:example:invoice" id="10"/>`, what namespace URI does attribute `id` have?

**Answer:** No namespace URI. The default namespace does not apply to unprefixed attribute names.

### Exercise 4: Nonexistent prefix

What must `getNamespaceURI("unknown")` return?

**Answer:** `XMLConstants.NULL_NS_URI`, i.e., the empty string, not `null`.

### Exercise 5: Multiple prefixes

A URI has three prefixes. Must `getPrefix(uri)` return all three?

**Answer:** No. It returns one prefix; `getPrefixes(uri)` returns an iterator listing all of them.

### Exercise 6: Namespace-aware DOM

NamespaceContext is configured properly, yet XPath still finds no nodes. What important parser setting should be checked?

**Answer:** `DocumentBuilderFactory.setNamespaceAware(true)` must be enabled before parsing XML.

### Exercise 7: Namespace URI

Are `urn:example:invoice` and `urn:example:invoice/` considered the same URI?

**Answer:** No. URIs are compared strictly; a trailing slash makes the identifier strings different.

### Exercise 8: Changing mapping

After compiling XPathExpression, the application changes NamespaceContext on the XPath object. Will the compiled expression automatically use the new mapping?

**Answer:** That should not be expected. The static context is used at compile time; create and compile a new expression with the new mapping.

## 17. Reference documentation

- [Java SE 25 API — NamespaceContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/namespace/NamespaceContext.html): contract for mapping prefixes and namespace URIs.
- [Java SE 25 API — XMLConstants](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/XMLConstants.html): reserved namespace URIs for `xml`, `xmlns`, and the empty namespace value.
- [Java SE 25 API — XPath](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPath.html): configuring NamespaceContext, compiling, and evaluating XPath.
- [Java SE 25 API — XPathExpression](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPathExpression.html): compiled XPath expression.
- [Java SE 25 API — DocumentBuilderFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html): enabling namespace awareness when parsing DOM.
- [W3C — Namespaces in XML](https://www.w3.org/TR/xml-names/): namespace URI, prefix, default namespace, and expanded name.

**Takeaway:** XPath matches names by namespace URI and local name; prefixes are only aliases. Use NamespaceContext to map prefixes in XPath to exact URIs, even when XML uses different prefixes or a default namespace. Enable namespace awareness when parsing DOM, follow the getNamespaceURI/getPrefix/getPrefixes contract, and create a new expression when mappings change.
