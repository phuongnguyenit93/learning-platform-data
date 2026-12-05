# Evaluation Contexts and Input Source Types

## 1. XPath is always evaluated in a context

An XPath expression does not depend only on the expression string. The result also depends on the **evaluation context** passed by the application: which node is the starting point, how namespace prefixes are mapped, what values variables have, and what extension functions are provided.

For example, the relative expression `child/item` yields different results depending on whether the context node is a Document or an Element in the middle of the XML tree. The expression `.` returns the context node itself; `..` goes up to the parent; a path starting with `/` is evaluated from the document root.

In Java, the `javax.xml.xpath` package provides the XPath API starting from Java 5. The standard JAXP API processes XPath 1.0. When learning or designing queries, three components should be clearly separated:

- Expression: the rule for selecting nodes or computing values.
- Context: the node and environment in which the expression is evaluated.
- Input source: the XML data supplied to create the context.

## 2. What is a context node?

A context node is the current node that XPath uses as the reference point for an expression. In JAXP, an application typically passes a DOM `Node` into the `evaluate` method.

For example, with the XML:

~~~xml
<catalog>
  <book id="b1"><title>Java</title></book>
  <book id="b2"><title>XML</title></book>
</catalog>
~~~

If the context is Document, the expression `/catalog/book` selects two books. If the context is the `book` Element, the expression `title` selects the child title of that book; the expression `.` selects the current book itself.

A context is neither an XML string nor a file name. It is a specific node in the data model that the XPath engine is using.

## 3. Relative and absolute paths

XPath expressions depend on context:

| Expression | Meaning |
| --- | --- |
| `.` | The current context node |
| `..` | The parent of the context node |
| `title` | Direct child title elements of the context |
| `@id` | The id attribute of the context element |
| `book/title` | title under a direct child book |
| `/catalog/book` | Path from the document root |
| `//book` | Descendant books searched from the document root; this is an absolute path |

A `/` at the start of an expression denotes an absolute path from the document root. An expression without a leading slash is typically relative to the context node.

Do not change the context arbitrarily between evaluate calls if you want to compare results. A relative expression can return different results simply because the input node differs.

Note: `//book` starts from the document root because `//` begins an abbreviated absolute location path. If you want to find descendant books relative to the current Element, use `descendant::book` or `.//book`.

## 4. Choosing a context node in Java DOM

Example of parsing XML into DOM and then evaluating expressions on Document or Element:

~~~java
DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);

DocumentBuilder builder = factory.newDocumentBuilder();
Document document = builder.parse(inputStream);

XPath xpath = XPathFactory.newInstance().newXPath();

NodeList allBooks = (NodeList) xpath.evaluate(
        "/catalog/book",
        document,
        XPathConstants.NODESET);

Element firstBook = (Element) allBooks.item(0);

String title = (String) xpath.evaluate(
        "title",
        firstBook,
        XPathConstants.STRING);
~~~

On the first evaluate call, Document is the context, so the expression starts from the root. On the second call, the book Element is the context, so the expression `title` searches for a direct child of that book.

The example focuses on context; in a real application, parse exceptions, XPathExpressionException, and closing the source stream must be handled.

## 5. Context position and context size in predicates

Inside a predicate, XPath also has context position and context size:

- Context position is the current position in the node-set being examined, starting from 1.
- Context size is the number of nodes in the set being filtered by the predicate.
- `position()` returns the current position.
- `last()` returns the size of the current set.

Example:

~~~xpath
/catalog/book[1]
/catalog/book[position() = 1]
/catalog/book[last()]
/catalog/book[position() = last()]
~~~

The expressions above respectively select the first book, the first book by explicit position, the last book, and the node at the last position in the set of child books of catalog.

Predicates do not use zero-based indexing like Java arrays. The first element in XPath has position 1.

## 6. Nested predicates have their own context

Context position and context size are recomputed at each location path step. This explains the difference between:

~~~xpath
//book[1]
(//book)[1]
~~~

`//book[1]` selects the first book in each group of child books under each matching parent. `(//book)[1]` first builds the set of all books found, and then selects the first element in the overall set.

When a single node across the entire document is needed, parentheses can change the semantics significantly. Write expressions intentionally and test with XML that has multiple parents containing the same node type.

## 7. Namespace is part of the context

XPath compares element names by namespace URI and local name, not based on the prefix written in the XML document. Therefore, the document:

~~~xml
<catalog xmlns="urn:store">
  <book id="b1">Java</book>
</catalog>
~~~

cannot be queried with `/catalog/book` if the expression is evaluated by namespace-aware XPath. Unprefixed names in XPath 1.0 mean names in no namespace, rather than automatically referencing the XML default namespace.

The application must provide a mapping from the expression's prefix to the namespace URI using `NamespaceContext`. The prefix in the expression can differ from the prefix in the document, as long as both map to the intended URI.

## 8. Implementing NamespaceContext

Example mapping prefix `s` to namespace URI `urn:store`:

~~~java
final class StoreNamespaceContext implements NamespaceContext {
    public String getNamespaceURI(String prefix) {
        if (prefix == null) {
            throw new IllegalArgumentException("prefix is null");
        }
        if ("s".equals(prefix)) {
            return "urn:store";
        }
        if (XMLConstants.XML_NS_PREFIX.equals(prefix)) {
            return XMLConstants.XML_NS_URI;
        }
        if (XMLConstants.XMLNS_ATTRIBUTE.equals(prefix)) {
            return XMLConstants.XMLNS_ATTRIBUTE_NS_URI;
        }
        return XMLConstants.NULL_NS_URI;
    }

    public String getPrefix(String namespaceURI) {
        if ("urn:store".equals(namespaceURI)) {
            return "s";
        }
        return null;
    }

    public Iterator getPrefixes(String namespaceURI) {
        if ("urn:store".equals(namespaceURI)) {
            return Collections.singleton("s").iterator();
        }
        return Collections.emptyList().iterator();
    }
}
~~~

Types in `javax.xml.namespace` and `java.util` must be imported. The example uses raw Iterator for Java 5 syntax compatibility.

Attach the context to XPath before compiling the expression:

~~~java
XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(new StoreNamespaceContext());

XPathExpression expression =
        xpath.compile("/s:catalog/s:book[@id='b1']");
~~~

The namespace URI is the real identifier. Do not hard-code an input XML prefix such as `ns0` or `x` into the expression if that prefix might change.

## 9. Namespace-aware parser and NamespaceContext are two separate things

For DOM to retain namespace information properly, the parser must be configured as namespace-aware:

~~~java
DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);
~~~

This setting affects how the DOM builder creates nodes and stores namespace URI/local name. `NamespaceContext`, on the other hand, affects how the XPath expression interprets its own prefixes.

Enabling namespace-aware on the parser does not automatically create prefix mappings for XPath. Conversely, providing a NamespaceContext cannot fix a DOM that was parsed with incorrect namespaces.

When querying XML with namespaces, configure both sides and test with documents that have both a default namespace and explicit prefixes.

## 10. Common context node types

JAXP XPath accepts a context object; with the standard DOM model, the context is usually a `Node`:

| DOM node | Common usage |
| --- | --- |
| `Document` | Querying from the document root |
| `Element` | Querying relatively from an element |
| `Attr` | Querying from an attribute node when the expression fits |
| `Text` | Querying from a text node; rarely used as a business context |
| `DocumentFragment` | Querying on a fragment if the implementation supports that node context |

In typical applications, Document and Element are the clearest choices. Do not pass a `NodeList` as if it were a context node; if you want to process multiple nodes, iterate over each Node and evaluate on each one, or use an expression that returns NODESET.

If the context is a child Element, absolute paths are still evaluated against the document tree to which that node belongs; only relative expressions start at that element.

## 11. InputSource as an input form for the evaluate overload

JAXP provides overloads that accept `org.xml.sax.InputSource`:

~~~java
XPath xpath = XPathFactory.newInstance().newXPath();

InputSource source = new InputSource(inputStream);
NodeList books = (NodeList) xpath.evaluate(
        "/catalog/book",
        source,
        XPathConstants.NODESET);
~~~

With this overload, the XPath implementation parses InputSource into the XML model needed to evaluate the expression. This is convenient when the input is a byte stream or character stream and the application does not need to keep the DOM itself.

If you need explicit control over the parser, namespaces, entity resolver, or security policy, parse first with a configured parser and pass the DOM Node to the context object overload.

## 12. InputStream and Reader in InputSource

`InputSource` can accept a byte stream or a character stream:

~~~java
InputSource byteSource = new InputSource(inputStream);
InputSource charSource = new InputSource(reader);
~~~

Important differences:

- With a byte stream, the XML parser can determine the encoding from the BOM/XML declaration or encoding metadata according to XML rules.
- With a Reader, the data has already been decoded into characters; the parser no longer determines the encoding of the original bytes.
- If passing a Reader, the application is responsible for choosing the correct charset when creating the Reader.
- Do not supply both a byte stream and a character stream at the same time without a clear reason; the parser will prioritize the source according to the InputSource contract.

For XML exchange protocols, agree on the encoding at the data ingestion boundary. Do not decode UTF-8 using the machine's default charset.

## 13. SystemId and external XML sources

`InputSource` can carry a system identifier:

~~~java
InputSource source = new InputSource();
source.setSystemId("file:/data/catalog.xml");
~~~

SystemId is commonly used as a source identifier and base URI for the parser to resolve relative references, such as external entities or related resources. It is not merely a harmless label: depending on configuration, the parser may access the referenced resource.

Do not accept an arbitrary systemId from a user and pass it directly into the parser. Doing so can open unintended local file or network access. For untrusted data, control external entities/DTDs and only allow sources approved by the application.

## 14. DOM Node, InputSource, and different Source types

Distinguish the input APIs:

| Type | Package | Accepted directly by XPath.evaluate? |
| --- | --- | --- |
| `org.w3c.dom.Node` | DOM | Yes, via the context object overload |
| `org.xml.sax.InputSource` | SAX | Yes, via the InputSource overload |
| `InputStream` | java.io | No; wrap in InputSource or parse yourself |
| `Reader` | java.io | No; wrap in InputSource or parse yourself |
| `DOMSource` | `javax.xml.transform.dom` | No; get the Node from the source |
| `StreamSource` | `javax.xml.transform.stream` | No; convert to InputSource or parse yourself |
| `SAXSource` | `javax.xml.transform.sax` | No; obtain InputSource/reader and handle in a pipeline |

`XPath.evaluate` does not accept every object implementing `javax.xml.transform.Source`. The Source types belong to the transformation API; they do not automatically become valid context objects for XPath.

If you have a DOMSource, retrieve the node with `getNode()`. With a StreamSource, transfer the byte stream/Reader/systemId to an InputSource or parse with a properly security-configured pipeline. Do not arbitrarily cast a Source to a Node.

## 15. XPathConstants and result types

XPath 1.0 has four basic value types: node-set, boolean, number, and string. JAXP represents result types with the constants in `XPathConstants`:

| QName | Java result |
| --- | --- |
| `XPathConstants.NODESET` | `org.w3c.dom.NodeList` |
| `XPathConstants.NODE` | `org.w3c.dom.Node` |
| `XPathConstants.STRING` | `String` |
| `XPathConstants.NUMBER` | `Double` |
| `XPathConstants.BOOLEAN` | `Boolean` |

Example:

~~~java
String title = (String) xpath.evaluate(
        "string(/catalog/book[1]/title)",
        document,
        XPathConstants.STRING);

Double count = (Double) xpath.evaluate(
        "count(/catalog/book)",
        document,
        XPathConstants.NUMBER);

Boolean hasBook = (Boolean) xpath.evaluate(
        "boolean(/catalog/book)",
        document,
        XPathConstants.BOOLEAN);
~~~

Choose the QName matching the Java type the application wants to receive. The `evaluate(expression, item)` overload without a return type defaults to returning String; if you need NodeList or Boolean, use the overload with an explicit QName.

## 16. NODE and NODESET have different semantics

If you need one node, use `XPathConstants.NODE`. If you need all matching nodes, use `XPathConstants.NODESET`.

~~~java
Node first = (Node) xpath.evaluate(
        "/catalog/book",
        document,
        XPathConstants.NODE);

NodeList all = (NodeList) xpath.evaluate(
        "/catalog/book",
        document,
        XPathConstants.NODESET);
~~~

NODE returns one node in document order when there are multiple matches; if no node matches, it returns null. NODESET returns an empty NodeList when there are no matches.

Do not cast a Node to a NodeList or vice versa. When all results are needed, request NODESET and iterate over the NodeList using a zero-based index.

## 17. XPath variables and input data

Do not concatenate user data directly into an expression:

~~~java
String expression =
        "/catalog/book[@id='" + userSuppliedId + "']";
~~~

If the data contains quotes or special characters, the expression can become syntactically invalid or have its meaning altered. JAXP supports `XPathVariableResolver` to supply variables:

~~~java
XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("id".equals(name.getLocalPart())
                && name.getNamespaceURI().length() == 0) {
            return userSuppliedId;
        }
        return null;
    }
});

XPathExpression expression =
        xpath.compile("/catalog/book[@id = $id]");

NodeList result = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);
~~~

The resolver returns variable values by QName. Using variables separates the expression from data, reduces quoting errors, and avoids building expressions from untrusted strings.

## 18. Extension functions and the evaluation environment

XPath 1.0 has standard functions such as `contains`, `starts-with`, `normalize-space`, `substring`, `count`, `string`, `number`, `boolean`, `position`, and `last`.

JAXP also has `XPathFunctionResolver` to provide extension functions for implementations that support them. However, extension functions are not a portable way to extend every XPath engine; invocation capability and registration depend on the implementation.

Do not use arbitrary extension functions to execute sensitive logic on user-controlled expressions. Keep the allowed set of functions small and fixed; if complex business processing is required, consider handling it after retrieving nodes/values from XPath.

## 19. Compiling and reusing expressions

If an expression is used multiple times, it can be compiled once into an `XPathExpression`:

~~~java
XPath xpath = XPathFactory.newInstance().newXPath();
XPathExpression expression =
        xpath.compile("/catalog/book[@id = $id]");

NodeList first = (NodeList) expression.evaluate(
        documentOne, XPathConstants.NODESET);
NodeList second = (NodeList) expression.evaluate(
        documentTwo, XPathConstants.NODESET);
~~~

Compiling detects syntax errors early and avoids repeated compilation. NamespaceContext, variable resolver, and function resolver should be configured on XPath before compiling the expression.

Do not assume XPath or XPathExpression is thread-safe/reentrant. JAXP does not guarantee these objects are safe for concurrent use. Use separate instances per thread or synchronize access; do not share expressions across threads without verifying the contract of the specific implementation.

## 20. Parser security with untrusted input

XPath is an expression evaluator; the XML parser is the component that reads bytes/characters and builds the XML tree. When using the InputSource overload, the XPath implementation may parse the source itself. If protection against XXE and external resource access is needed, control the parser before passing data into XPath.

A safe approach is to parse explicitly using a configured DocumentBuilderFactory, and then evaluate on the Document:

~~~java
DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature(
        "http://xml.org/sax/features/external-general-entities", false);
factory.setFeature(
        "http://xml.org/sax/features/external-parameter-entities", false);
factory.setFeature(
        "http://apache.org/xml/features/nonvalidating/load-external-dtd",
        false);

DocumentBuilder builder = factory.newDocumentBuilder();
Document document = builder.parse(untrustedInputStream);

XPath xpath = XPathFactory.newInstance().newXPath();
NodeList result = (NodeList) xpath.evaluate(
        "/catalog/book",
        document,
        XPathConstants.NODESET);
~~~

Features against external entities are common, but support levels can depend on the parser provider. If the parser does not support a required security configuration, do not silently ignore the error and proceed to parse untrusted data; fail closed or choose a supported provider.

`XMLConstants.FEATURE_SECURE_PROCESSING` has existed since Java 5. The JAXP properties `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` have existed since Java 7; on newer baselines they can be set to the empty string to block external protocol access per policy. Test the configuration on the actual runtime parser.

## 21. Direct InputSource or parsing DOM first?

Choose the approach according to application requirements:

| Need | Choice |
| --- | --- |
| Small data, trusted source, fast evaluation needed | The InputSource overload may be suitable |
| Explicit parser/XXE configuration needed | Parse first with a hardened DocumentBuilderFactory and pass Node |
| Multiple expressions on the same document | Parse once, reuse DOM, and compile expressions |
| Input is already DOM | Pass Node directly |
| Data is a binary stream | InputSource with byte stream |
| Data is already decoded to characters | InputSource with Reader |
| Have a Source from a transformation pipeline | Convert to an appropriate Node or InputSource |

DOM keeps the entire tree in memory, so it is not suitable for every very large document. Standard JAXP XPath 1.0 typically operates on a data model requiring tree access; if documents are too large, consider a streaming pipeline or other XML tools suited to the requirement instead of assuming DOM XPath has constant overhead.

## 22. Expression errors and input errors

`XPath.compile` and `evaluate` can throw `XPathExpressionException` when an expression has invalid syntax or cannot be evaluated by the implementation. XML parsing can throw SAXException or IOException depending on the source.

Categorizing errors helps the application respond accurately:

- Invalid expression syntax: configuration error or expression input error.
- NamespaceContext missing mapping: the expression may fail to find expected nodes.
- Malformed XML: parse error before or during InputSource evaluation.
- Wrong result type: cast error caused by choosing an inappropriate QName.
- Node does not exist: null NODE or empty NODESET result, not necessarily an exception.

Do not catch every exception and return an empty result. That hides configuration errors and causes the application to confuse "data not found" with "expression could not be evaluated".

## 23. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking expressions are independent of context | Relative paths return different results | Pass the right Document/Element |
| Mistaking position as starting at 0 | Selects the wrong node in predicates | XPath position starts at 1 |
| Using `//item[1]` instead of `(//item)[1]` | Selects first item of each group instead of overall first item | Understand predicate context size |
| Ignoring the default namespace | Expression does not find elements | Enable namespace-aware and use a prefix via NamespaceContext |
| Thinking XML prefix must match XPath prefix | Expression depends on XML serialization style | Map the expression prefix by namespace URI |
| Passing InputStream directly to evaluate | Does not match API overloads | Wrap in InputSource or parse DOM |
| Passing DOMSource/StreamSource directly | Source is not a context Node/InputSource | Extract Node or convert to InputSource |
| Using Reader but forgetting charset | Characters decoded wrongly before parsing | Specify charset explicitly |
| Using an arbitrary systemId | May open unintended file/network access | Restrict sources and harden the parser |
| Concatenating user input into expressions | Quoting errors or altered XPath logic | Use XPathVariableResolver |
| Sharing XPathExpression across threads | Race conditions or unguaranteed behavior | Use separate instances or synchronize |
| Choosing NODE when multiple results are needed | Receives only one node | Use NODESET |
| Treating node-not-found as a parse error | Mishandles empty cases | Check null/NodeList length separately |
| Ignoring parser security feature errors | Untrusted XML can trigger external access | Fail closed and test the provider |

## 24. Practice exercises

**Exercise 1 — Document and Element context.** Parse a catalog into DOM. Evaluate `/catalog/book` on Document and `title` on a book Element; explain why the results differ.

**Exercise 2 — Predicate position.** Compare `//book[1]` with `(//book)[1]` on XML with multiple catalog sections. Note the context position and context size in each predicate.

**Exercise 3 — Namespace.** Create XML with a default namespace. Write a NamespaceContext mapping prefix `s`, enable a namespace-aware parser, and query `/s:catalog/s:book`.

**Exercise 4 — InputSource.** Read the same XML from an InputStream and a Reader. Set the encoding on the Reader and compare with the parser reading the byte stream itself.

**Exercise 5 — Source types.** Take a DOMSource and a StreamSource. Convert them to a valid Node or InputSource before evaluating XPath.

**Exercise 6 — Result QNames.** Use NODE, NODESET, STRING, NUMBER, and BOOLEAN on corresponding expressions. Check for null and empty NodeList when there are no matches.

**Exercise 7 — XPath variables.** Replace concatenating a user ID into an expression with XPathVariableResolver. Test values containing quotes and Unicode characters.

**Exercise 8 — Secure parser.** Configure DocumentBuilderFactory against external entities. Use a test XML referencing an external DTD/entity and verify the parser does not access external resources.

**Exercise 9 — Reusing expressions.** Compile an expression once and evaluate on multiple Documents. Design a way to manage separate instances per thread.

## 25. Takeaways

- XPath is evaluated within a context; the same expression can return different results when the context node changes.
- In predicates, position starts at 1 and size is the number of nodes in the current set; `//item[1]` differs from `(//item)[1]`.
- JAXP `javax.xml.xpath` provides XPath 1.0 since Java 5; configuring namespace, variable, and function resolvers is part of the evaluation environment.
- DOM `Node` and SAX `InputSource` are the two input forms directly supported by XPath.evaluate; InputStream/Reader must be wrapped or parsed.
- DOMSource, StreamSource, and SAXSource belong to the transformation API and cannot be passed directly into XPath.evaluate.
- InputSource has a byte stream, character stream, and systemId; a Reader is already decoded, whereas a byte stream lets the parser determine the encoding.
- Use NamespaceContext by namespace URI; XPath 1.0 does not automatically bind unprefixed names to the XML default namespace.
- Choose XPathConstants matching Node, NodeList, String, Double, or Boolean.
- Use XPathVariableResolver to pass data instead of concatenating input into expressions.
- Compiling expressions detects syntax errors early; do not assume XPath/XPathExpression are thread-safe.
- XPath does not replace parser security. For untrusted XML, harden the parser, block external entities/DTDs per policy, and fail closed if required features are unsupported.
- Note the JDK baseline: FEATURE_SECURE_PROCESSING since Java 5; ACCESS_EXTERNAL_DTD/SCHEMA since Java 7; avoid using newer APIs in code that must run on Java 5.
