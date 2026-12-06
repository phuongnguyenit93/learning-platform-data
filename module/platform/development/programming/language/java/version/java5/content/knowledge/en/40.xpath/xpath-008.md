# Result Types via XPathConstants

## 1. XPathConstants determines the Java type of the XPath result

Java provides the XPath API in the `javax.xml.xpath` package for evaluating expressions on XML documents. When calling `XPath.evaluate()` or `XPathExpression.evaluate()`, an application can specify the desired result type using the constants in `XPathConstants`.

Five commonly used result types:

- `XPathConstants.STRING`: returns `java.lang.String`.
- `XPathConstants.NUMBER`: returns `java.lang.Double`.
- `XPathConstants.BOOLEAN`: returns `java.lang.Boolean`.
- `XPathConstants.NODE`: returns a DOM `org.w3c.dom.Node`.
- `XPathConstants.NODESET`: returns a DOM `org.w3c.dom.NodeList`.

These constants have the type `javax.xml.namespace.QName`. They are result type selectors for the JAXP XPath API, not XPath function names and not XML data types.

This lesson belongs to the **XPath** chapter of module **JAVA_VERSION_JAVA5**. The content focuses on result type mapping, data conversion under XPath 1.0, choosing between NODE and NODESET, namespace handling, expression compilation, type errors, and how to apply them in modern Java applications.

## 2. Mapping table from XPathConstants to Java types

| Constant | Returned Java type | When to use |
|---|---|---|
| `XPathConstants.STRING` | `String` | When text content is needed |
| `XPathConstants.NUMBER` | `Double` | When a numeric result is needed |
| `XPathConstants.BOOLEAN` | `Boolean` | When a true/false condition is needed |
| `XPathConstants.NODE` | `Node` | When a single node is needed |
| `XPathConstants.NODESET` | `NodeList` | When multiple nodes or iterating over a node set are needed |

Example:

~~~java
String title = (String) xpath.evaluate(
    "/catalog/book/title",
    document,
    XPathConstants.STRING
);

Double count = (Double) xpath.evaluate(
    "count(/catalog/book)",
    document,
    XPathConstants.NUMBER
);

Boolean exists = (Boolean) xpath.evaluate(
    "boolean(/catalog/book)",
    document,
    XPathConstants.BOOLEAN
);

Node firstBook = (Node) xpath.evaluate(
    "/catalog/book",
    document,
    XPathConstants.NODE
);

NodeList books = (NodeList) xpath.evaluate(
    "/catalog/book",
    document,
    XPathConstants.NODESET
);
~~~

The return type is the corresponding wrapper/object type, because the method accepting a return type returns `Object`. When used as primitives, Java automatically unboxes `Double` or `Boolean`; be mindful of the risk of `NullPointerException` if the object value is null in cases permitted by the API.

Do not cast a `NUMBER` result to `Integer`. XPath 1.0 represents numbers as IEEE 754 doubles, and JAXP maps this type to `Double`.

## 3. evaluate() without a specified return type defaults to String

The API has the overload:

~~~java
String value = xpath.evaluate(expression, document);
~~~

This overload returns `String`. It is equivalent to requesting the STRING result type, rather than inferring the Java type from the expression content.

Example:

~~~java
String result = xpath.evaluate(
    "count(/catalog/book)",
    document
);

System.out.println(result); // "3"
~~~

Even though the `count()` expression produces a numeric result in XPath, the overload without a return type still converts the result into a string.

If a number is needed for calculation or comparison, specify NUMBER:

~~~java
Double result = (Double) xpath.evaluate(
    "count(/catalog/book)",
    document,
    XPathConstants.NUMBER
);

System.out.println(result); // 3.0
~~~

Similarly, a condition-checking expression can return the string `"true"` if the default overload is used. Choose BOOLEAN if the code needs an actual boolean value.

This is an important rule to avoid bugs caused by manual string parsing or type-mismatched comparisons.

## 4. Preparing XPath and the XML document

The standard XPath API was introduced into JAXP in Java 5. Basic object creation:

~~~java
XPathFactory factory = XPathFactory.newInstance();
XPath xpath = factory.newXPath();
~~~

`XPathFactory` creates an `XPath` object. The XPath object can compile an expression into an `XPathExpression` or evaluate it directly with evaluate.

An XML document is typically parsed into a DOM `Document` first:

~~~java
DocumentBuilderFactory documentFactory =
    DocumentBuilderFactory.newInstance();

DocumentBuilder documentBuilder =
    documentFactory.newDocumentBuilder();

Document document = documentBuilder.parse(
    new InputSource(new StringReader(xmlText))
);
~~~

`XPath.evaluate()` takes a context object; in the DOM case, the context is typically a `Document` or a `Node` inside the document.

Key imports:

~~~java
import java.io.StringReader;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.xml.sax.InputSource;
~~~

In applications receiving XML from external sources, the parser must be configured securely before parsing. Do not enable external entities or external DTD loading arbitrarily. Parser protection policies must fit the data source and runtime; choosing XPathConstants does not by itself make the parser secure.

## 5. STRING: receiving a text result

Use `XPathConstants.STRING` when a single text value is needed:

~~~java
String name = (String) xpath.evaluate(
    "/catalog/book[1]/title",
    document,
    XPathConstants.STRING
);
~~~

If the expression returns a node-set, XPath 1.0 converts the node-set to a string using the string-value of the first node in document order. If the node-set is empty, the result is an empty string.

Example:

~~~java
String title = (String) xpath.evaluate(
    "string(/catalog/book[1]/title)",
    document,
    XPathConstants.STRING
);
~~~

The `string()` function makes the conversion intent explicit right in the XPath expression. When used on a node-set with multiple nodes, STRING does not concatenate the content of all nodes. It only takes the string-value of the first node according to XPath rules.

The string-value of an element is the text content of child text nodes in the tree, including text in descendants. It is not synonymous with HTML attributes or an attribute named `text`.

If all titles are needed, retrieve NODESET and iterate over each Node instead of requesting STRING.

## 6. NUMBER: receiving a numeric result as Double

Use `XPathConstants.NUMBER` for counting, arithmetic, and numeric functions:

~~~java
Double bookCount = (Double) xpath.evaluate(
    "count(/catalog/book)",
    document,
    XPathConstants.NUMBER
);

Double totalPrice = (Double) xpath.evaluate(
    "sum(/catalog/book/price)",
    document,
    XPathConstants.NUMBER
);
~~~

XPath 1.0 uses a double floating-point number model. Therefore, JAXP returns `Double`, not `Integer`, `Long`, or `BigDecimal`.

Common examples:

- `count(path)` returns the number of nodes in the node-set.
- `sum(path)` sums the numeric values extracted from the node-set.
- `number(expression)` converts an expression to a number.
- The operators `+`, `-`, `*`, `div`, and `mod` produce numeric results.

If a string cannot be converted to a number under XPath rules, the result can be `Double.NaN`. Check with `Double.isNaN(value)`, rather than comparing with the `==` operator against `Double.NaN`.

~~~java
Double price = (Double) xpath.evaluate(
    "number(/catalog/book[1]/price)",
    document,
    XPathConstants.NUMBER
);

if (price.isNaN()) {
    throw new IllegalArgumentException("Giá không phải số hợp lệ");
}
~~~

Do not use NUMBER for monetary data that requires exact decimal numbers. An XPath 1.0 number is a double; if exact decimal rules are required, retrieve the string with STRING and parse with `BigDecimal` according to the domain format.

## 7. BOOLEAN: receiving a true/false result

Use `XPathConstants.BOOLEAN` when a condition check is needed:

~~~java
Boolean hasBook = (Boolean) xpath.evaluate(
    "boolean(/catalog/book)",
    document,
    XPathConstants.BOOLEAN
);
~~~

XPath 1.0 has boolean conversion rules:

- An empty node-set converts to false.
- A node-set with at least one node converts to true.
- An empty string converts to false; a non-empty string converts to true.
- The number 0 and NaN convert to false; any non-zero number converts to true.
- A boolean retains its value.

Example checking if there are books currently available:

~~~java
Boolean available = (Boolean) xpath.evaluate(
    "boolean(/catalog/book[@status='available'])",
    document,
    XPathConstants.BOOLEAN
);
~~~

An expression such as `/catalog/book[@status='available']` itself returns a node-set. When requesting BOOLEAN, XPath converts that node-set to true if there is at least one node. Writing `boolean(...)` explicitly helps readers recognize the existence-checking intent.

Do not use STRING and then compare `"true"` when the goal is a boolean condition. The BOOLEAN type keeps code clear and avoids uppercase/lowercase or empty-string bugs.

## 8. NODE: receiving a single DOM Node

`XPathConstants.NODE` is used when the application only needs one node:

~~~java
Node book = (Node) xpath.evaluate(
    "/catalog/book[@id='b2']",
    document,
    XPathConstants.NODE
);

if (book != null) {
    System.out.println(book.getNodeName());
}
~~~

When an expression selects multiple nodes, the NODE type returns only one node according to the provider's XPath result rules, typically the first node in document order. If no node matches, the result is null.

NODE is suitable for cases such as:

- Retrieving one element by ID or unique condition.
- Retrieving the first node from an XPath designed to have only one result.
- Accessing attributes, text, or the parent node from a specific match.

If business logic requires all matching results, use NODESET. Do not choose NODE and assume the API returns all nodes.

After obtaining a Node, you can call DOM APIs such as `getNodeName()`, `getNodeType()`, `getTextContent()`, or traverse child nodes. `getTextContent()` exists in DOM Level 3 and is suitable for modern Java runtimes.

## 9. NODESET: receiving a node list

`XPathConstants.NODESET` returns a `NodeList`:

~~~java
NodeList books = (NodeList) xpath.evaluate(
    "/catalog/book",
    document,
    XPathConstants.NODESET
);

for (int i = 0; i < books.getLength(); i++) {
    Node book = books.item(i);
    System.out.println(book.getNodeName());
}
~~~

`NodeList.getLength()` gives the number of nodes. `item(index)` returns the node at that position; if the index is out of bounds, the result is null.

When the list is empty, `getLength()` returns 0. This is a valid result, not an XPath error.

NODESET is suitable for:

- Retrieving multiple elements of the same kind.
- Iterating over a list of matching attributes or elements.
- Inspecting and processing each node.
- Combining XPath with DOM to modify or extract data.

Do not cast NODESET to `List<Node>`. The return type in JAXP is `org.w3c.dom.NodeList`. If the application needs a Java collection, convert NodeList to a List yourself and decide clearly whether to snapshot or hold references to DOM Nodes.

## 10. Distinguishing NODE and NODESET

| Need | Result type |
|---|---|
| Get a specific node | NODE |
| Get the first node when only one result is needed | NODE |
| Get all matching nodes | NODESET |
| Iterate over multiple elements | NODESET |
| Only check whether matching nodes exist | BOOLEAN |
| Get the string-value of the first node | STRING |

Example with the same XPath:

~~~java
Node first = (Node) xpath.evaluate(
    "/catalog/book",
    document,
    XPathConstants.NODE
);

NodeList all = (NodeList) xpath.evaluate(
    "/catalog/book",
    document,
    XPathConstants.NODESET
);
~~~

`first` references only one node; `all` allows iterating over all selected nodes. Do not use NODESET merely to check existence if BOOLEAN suffices for the requirement.

If an expression can return multiple nodes yet the code casts to Node, revisit the business objective. Choose the result type so that the code reflects the intended cardinality.

## 11. Combined example with a small XML

Suppose the XML is:

~~~xml
<catalog>
    <book id="b1" status="available">
        <title>Java Basics</title>
        <price>25.50</price>
    </book>
    <book id="b2" status="out-of-stock">
        <title>XML Guide</title>
        <price>18.00</price>
    </book>
    <book id="b3" status="available">
        <title>XPath in Practice</title>
        <price>32.00</price>
    </book>
</catalog>
~~~

Various result types can be evaluated:

~~~java
String firstTitle = (String) xpath.evaluate(
    "string(/catalog/book[1]/title)",
    document,
    XPathConstants.STRING
);

Double count = (Double) xpath.evaluate(
    "count(/catalog/book)",
    document,
    XPathConstants.NUMBER
);

Boolean hasAvailable = (Boolean) xpath.evaluate(
    "boolean(/catalog/book[@status='available'])",
    document,
    XPathConstants.BOOLEAN
);

Node oneBook = (Node) xpath.evaluate(
    "/catalog/book[@id='b2']",
    document,
    XPathConstants.NODE
);

NodeList allBooks = (NodeList) xpath.evaluate(
    "/catalog/book",
    document,
    XPathConstants.NODESET
);
~~~

Expected results:

| Variable | Java type | Value |
|---|---|---|
| `firstTitle` | String | `Java Basics` |
| `count` | Double | `3.0` |
| `hasAvailable` | Boolean | `true` |
| `oneBook` | Node | book element with id b2 |
| `allBooks` | NodeList | 3 book elements |

The example illustrates the difference between text content, number, boolean, a single node, and a node-set. In actual execution, `document` must be a DOM Document parsed from the corresponding XML.

## 12. Compiling XPathExpression and reusing it

If an expression is evaluated many times across different documents, it can be compiled once:

~~~java
XPathExpression countBooks = xpath.compile(
    "count(/catalog/book)"
);

Double count1 = (Double) countBooks.evaluate(
    document1,
    XPathConstants.NUMBER
);

Double count2 = (Double) countBooks.evaluate(
    document2,
    XPathConstants.NUMBER
);
~~~

`XPath.compile()` checks syntax and creates an `XPathExpression`. Syntax errors are usually reported as `XPathExpressionException` during compilation.

Compiling expressions is useful when the same expression is used repeatedly. It does not change the result type; each evaluate call still passes XPathConstants to specify the return type.

Separate expressions can be compiled for STRING, NUMBER, BOOLEAN, or NODESET if the application needs different kinds of queries. Do not use a single expression returning STRING and re-parse it for every purpose when XPath can return the right type directly.

## 13. Namespaces and NamespaceContext affect results

If XML has namespaces, XPath requires prefixes mapped to namespace URIs. The prefix in the XPath expression is chosen by the application; it does not have to match the prefix written in the XML document.

Example XML:

~~~xml
<catalog xmlns="urn:example:catalog">
    <book id="b1">
        <title>Java Basics</title>
    </book>
</catalog>
~~~

The XPath `/catalog/book` does not automatically match elements in the default namespace. Create a NamespaceContext:

~~~java
final class CatalogNamespaceContext implements NamespaceContext {

    public String getNamespaceURI(String prefix) {
        if ("c".equals(prefix)) {
            return "urn:example:catalog";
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
        if ("urn:example:catalog".equals(namespaceURI)) {
            return "c";
        }

        if (XMLConstants.XML_NS_URI.equals(namespaceURI)) {
            return XMLConstants.XML_NS_PREFIX;
        }

        if (XMLConstants.XMLNS_ATTRIBUTE_NS_URI.equals(namespaceURI)) {
            return XMLConstants.XMLNS_ATTRIBUTE;
        }

        return null;
    }

    public Iterator getPrefixes(String namespaceURI) {
        if ("urn:example:catalog".equals(namespaceURI)) {
            return Collections.singleton("c").iterator();
        }

        if (XMLConstants.XML_NS_URI.equals(namespaceURI)) {
            return Collections.singleton(
                XMLConstants.XML_NS_PREFIX
            ).iterator();
        }

        if (XMLConstants.XMLNS_ATTRIBUTE_NS_URI.equals(namespaceURI)) {
            return Collections.singleton(
                XMLConstants.XMLNS_ATTRIBUTE
            ).iterator();
        }

        return Collections.<String>emptyList().iterator();
    }
}
~~~

Configure and query:

~~~java
XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(new CatalogNamespaceContext());

NodeList books = (NodeList) xpath.evaluate(
    "/c:catalog/c:book",
    document,
    XPathConstants.NODESET
);
~~~

Imports needed for the namespace example:

~~~java
import java.util.Collections;
import java.util.Iterator;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;
~~~

The compact NamespaceContext example illustrates one application namespace. In a general implementation, `getPrefix()` and `getPrefixes()` must handle all supported namespaces; the iterator must return valid prefixes for the corresponding URI.

Incorrect namespaces often cause NODE/NODESET to return null or an empty list even when the XML contains the elements. When encountering unexpectedly empty results, check the namespace URI and prefix before changing the result type.

## 14. XPathConstants does not change the XPath language

`XPathConstants` only selects the Java type to receive the result. It does not change the syntax or XPath language version supported by the provider.

The traditional JAXP XPath API in Java SE implements XPath 1.0. Functions such as `count()`, `string()`, `number()`, `boolean()`, `contains()`, `starts-with()`, `normalize-space()`, and axes such as `child::`, `parent::` are commonly used elements.

Do not assume that XPath 2.0 or XPath 3.x is supported just because the application runs on a newer JDK. If features of a higher XPath version are required, select an appropriate provider and check the implementation contract; XPathConstants in JAXP does not automatically upgrade the engine.

For XPath 1.0 expressions, the NUMBER type remains Double. Do not expect XPathConstants to have custom Java types such as BigDecimal, LocalDate, or enums.

## 15. XPathEvaluationResult in Java 9+

Java 9 added the `XPath.evaluateExpression()` and `XPathEvaluationResult` APIs to receive typed results with type information via `XPathResultType`.

Example:

~~~java
XPathEvaluationResult<?> result =
    xpath.evaluateExpression(
        "count(/catalog/book)",
        document
    );

System.out.println(result.type());
System.out.println(result.value());
~~~

`XPathResultType` has corresponding kinds such as BOOLEAN, NUMBER, STRING, NODE, NODESET, and ANY. The new API makes it possible to read the result type from the returned object instead of only receiving `Object` from the evaluate overload taking a QName.

`XPathConstants` remains a standard API and continues to work in modern Java. When code must be compatible with Java 5 or Java 8, use the evaluate overload with XPathConstants. When targeting Java 9+, consider evaluateExpression if an API with result type metadata is desired.

Do not mix the two APIs in the same example without stating the minimum runtime. `XPathEvaluationResult` does not exist in Java 5.

## 16. Type errors and XPathExpressionException

Some common errors:

- XPath expression has invalid syntax.
- Namespace prefix is not mapped properly.
- Expression does not produce a data type compatible with the return type supported by the provider.
- Caller casts the returned object to the wrong Java type.
- Context node is not the expected node or does not belong to the appropriate document.

`XPathExpressionException` is used for errors during compile/evaluate. `ClassCastException` can appear when the caller casts the returned object contrary to the mapping.

Example of a correct cast:

~~~java
Double count = (Double) xpath.evaluate(
    "count(/catalog/book)",
    document,
    XPathConstants.NUMBER
);
~~~

Incorrect cast:

~~~java
Integer count = (Integer) xpath.evaluate(
    "count(/catalog/book)",
    document,
    XPathConstants.NUMBER
);
~~~

The NUMBER result is mapped to Double. If an integer is wanted in Java code, receive Double, then check the range and convert explicitly:

~~~java
Double countValue = (Double) xpath.evaluate(
    "count(/catalog/book)",
    document,
    XPathConstants.NUMBER
);

int count = countValue.intValue();
~~~

Only convert to int when you know the result is within the int range and no fractional part is needed. Do not use this conversion for an arbitrary XPath NUMBER that might contain NaN, infinity, or out-of-range values.

## 17. XPath and XML input safety

XPathConstants does not control how XML is parsed. If the document comes from a user or an external system, configure the parser to reduce the risk of XXE (XML External Entity), external DTD loading, or unintended external resource access.

Some principles:

- Enable secure processing if the parser supports it.
- Disable external general entities and external parameter entities when the application does not need them.
- Do not allow loading arbitrary external DTDs or schemas.
- Limit XML data size and depth according to system requirements.
- Do not concatenate user data directly into an XPath expression; use XPath variables via `XPathVariableResolver` to keep data separate from query syntax.
- Do not treat using NODESET or STRING as a data protection measure.

Example using an XPath variable instead of concatenating a user-supplied ID into the expression string:

~~~java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPathVariableResolver;

String inputBookId = userSuppliedBookId;
final String requestedBookId = inputBookId;

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("bookId".equals(name.getLocalPart())) {
            return requestedBookId;
        }

        return null;
    }
});

Node book = (Node) xpath.evaluate(
    "/catalog/book[@id = $bookId]",
    document,
    XPathConstants.NODE
);
~~~

The resolver in the example is configured for a variable named `bookId`. In a real application, clearly define the allowed variables and how unknown variables are handled; do not return arbitrary data for any variable name.

Properties restricting external DTDs/schemas were standardized in JAXP in Java versions newer than Java 5. When supporting older runtimes, identify the capabilities of the parser in use and configure supported features; do not swallow security configuration errors and continue parsing as if it were safe.

## 18. Sharing XPath and XPathExpression across threads

`XPath` and `XPathExpression` are not guaranteed to be thread-safe or reentrant. Do not share a single instance across multiple concurrent threads without explicit synchronization.

Common safe implementation approaches:

- Create a separate XPath per request or per thread.
- Compile expressions per thread when performance is needed.
- Synchronize access if sharing a single instance is unavoidable.
- Do not share a mutable DOM Document across multiple threads if the application lacks appropriate protection mechanisms.

`XPathFactory` should also not be assumed thread-safe. Create factory/XPath within clear usage scopes, avoiding keeping a global instance and calling it concurrently without control.

Reusing XPathExpression avoids recompiling expressions, but that does not mean the expression can be shared concurrently across all threads. Performance and thread safety are two separate concerns.

## 19. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking evaluate without returnType infers the type | Receives string instead of number or boolean | Pass XPathConstants explicitly |
| Casting NUMBER to Integer | ClassCastException | Cast to Double and convert with checks |
| Using STRING to count nodes | Must parse string, error-prone | Use NUMBER with count() |
| Using NODE when all results are needed | Misses remaining nodes | Use NODESET |
| Using NODESET and casting to List | ClassCastException | Receive NodeList or convert manually |
| Thinking STRING concatenates text of the whole node-set | Receives only string-value of the first node | Use NODESET and iterate |
| Forgetting namespace | Empty result even though XML has nodes | Configure NamespaceContext |
| Thinking XPathConstants upgrades XPath to 2.0 | Uses expressions unsupported by the provider | Check XPath/provider version |
| Thinking wait/parse result is a single step | Overlooks parser or expression errors | Separate XML parsing, compiling, and evaluating |
| Sharing XPathExpression concurrently | Behavior is not guaranteed | Create per-thread instances or synchronize |
| Concatenating arbitrary input into XPath expressions | Risk of XPath injection or unintended queries | Use resolver/validate input |
| Thinking XPathConstants protects XML from XXE | XML parser can still load external entities | Harden parser independently |

## 20. Practical example: querying a catalog with multiple result types

The following example demonstrates using the constants in a single processing flow:

~~~java
import java.io.StringReader;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.Node;
import org.w3c.dom.NodeList;
import org.xml.sax.InputSource;

public final class XPathConstantsExample {

    public static void main(String[] args) throws Exception {
        String xml =
            "<catalog>"
          + "<book id='b1'><title>Java Basics</title><price>25.50</price></book>"
          + "<book id='b2'><title>XML Guide</title><price>18.00</price></book>"
          + "</catalog>";

        DocumentBuilderFactory documentFactory =
            DocumentBuilderFactory.newInstance();

        documentFactory.setNamespaceAware(true);

        DocumentBuilder documentBuilder =
            documentFactory.newDocumentBuilder();

        Document document = documentBuilder.parse(
            new InputSource(new StringReader(xml))
        );

        XPath xpath = XPathFactory.newInstance().newXPath();

        String title = (String) xpath.evaluate(
            "string(/catalog/book[1]/title)",
            document,
            XPathConstants.STRING
        );

        Double count = (Double) xpath.evaluate(
            "count(/catalog/book)",
            document,
            XPathConstants.NUMBER
        );

        Boolean hasBook = (Boolean) xpath.evaluate(
            "boolean(/catalog/book)",
            document,
            XPathConstants.BOOLEAN
        );

        Node firstBook = (Node) xpath.evaluate(
            "/catalog/book[1]",
            document,
            XPathConstants.NODE
        );

        NodeList allBooks = (NodeList) xpath.evaluate(
            "/catalog/book",
            document,
            XPathConstants.NODESET
        );

        System.out.println("title=" + title);
        System.out.println("count=" + count);
        System.out.println("hasBook=" + hasBook);
        System.out.println("first=" + firstBook.getNodeName());

        for (int i = 0; i < allBooks.getLength(); i++) {
            Node book = allBooks.item(i);
            System.out.println(book.getAttributes()
                .getNamedItem("id").getNodeValue());
        }
    }
}
~~~

Expected output:

~~~text
title=Java Basics
count=2.0
hasBook=true
first=book
b1
b2
~~~

The example uses the XPath API available since Java 5. In a production application, harden the parser according to the XML source, handle specific exceptions, and do not process untrusted documents without resource limits.

## 21. Self-check exercises

### Exercise 1 — NUMBER

What Java type does the expression `count(/catalog/book)` return when evaluated with `XPathConstants.NUMBER`?

**Answer:** `Double`.

### Exercise 2 — Default evaluate

Does `xpath.evaluate("count(/catalog/book)", document)` return String or Double?

**Answer:** String. To receive Double, `XPathConstants.NUMBER` must be passed.

### Exercise 3 — BOOLEAN

To check whether a node-set has elements, which type should be chosen?

**Answer:** `XPathConstants.BOOLEAN`; the expression can be written explicitly with `boolean(path)`.

### Exercise 4 — NODE and NODESET

To iterate over all book elements, which type should be chosen?

**Answer:** `XPathConstants.NODESET`, receiving `NodeList`.

### Exercise 5 — STRING

If an expression returns a node-set with three titles and STRING is requested, does XPath concatenate all three titles?

**Answer:** No. XPath 1.0 converts the string-value of the first node in document order; if the node-set is empty, it returns an empty string.

### Exercise 6 — Invalid NUMBER

If a string cannot be converted to a number under XPath 1.0 rules, what can the NUMBER result be?

**Answer:** `Double.NaN`. Check using `Double.isNaN()`.

### Exercise 7 — Namespace

Why might `/catalog/book` fail to find elements when XML uses a default namespace?

**Answer:** XPath does not automatically apply the XML default namespace to unprefixed names. A prefix must be mapped in NamespaceContext and used in the expression.

### Exercise 8 — Java 9+

Which API adds XPathEvaluationResult to evaluate expressions with type metadata?

**Answer:** `XPath.evaluateExpression()`, added in Java 9. XPathConstants can still be used.

## 22. Takeaways when applying in modern Java

**XPathConstants is the mapping contract between XPath result types and Java object types.** STRING returns String, NUMBER returns Double, BOOLEAN returns Boolean, NODE returns Node, and NODESET returns NodeList. The evaluate overload without a return type defaults to returning String, so specify the constant when a number, boolean, or node is needed.

Choose NODE when only one node is needed; choose NODESET when iterating over multiple nodes; choose BOOLEAN when only checking existence. XPath 1.0 converts a node-set to string using the string-value of the first node and uses Double for numbers. NamespaceContext must be configured if the XML has namespaces.

The XPathConstants API has existed since Java 5 and remains supported. Java 9 adds evaluateExpression along with XPathEvaluationResult; this is a newer option when type metadata is desired. Whichever API is used, parse/compile/evaluate errors must still be handled, the XML parser hardened, and XPath/XPathExpression managed in a thread-safe manner.
