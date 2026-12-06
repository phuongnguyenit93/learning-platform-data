# XPathFactory, XPath, and XPathExpression

## 1. Three Components in Java's XPath API

Java provides the standard `javax.xml.xpath` API to query XML data using XPath expressions. The three main components have different roles:

- `XPathFactory` creates `XPath` objects for a supported object model, usually DOM.
- `XPath` configures resolvers and compiles or evaluates XPath expressions.
- `XPathExpression` is a compiled expression that can be evaluated multiple times on suitable nodes or documents.

Common workflow:

1. Parse XML into DOM using JAXP.
2. Create an `XPathFactory`.
3. Create an `XPath` from the factory.
4. Set up namespace, variable, or function resolvers if needed.
5. Compile the expression into an `XPathExpression`.
6. Evaluate the expression on a `Document` or a context node.
7. Convert the result according to the desired `QName` type.

The `javax.xml.xpath` API was introduced in Java 5 and remains the standard API in modern Java. Examples in this lesson use Java 5 syntax, without relying on lambdas, try-with-resources, or XPath APIs added in newer JDKs.

This lesson belongs to the **XPath** chapter of the `JAVA_VERSION_JAVA5` module. The module focuses on the Java 5 foundation that remains practical today; therefore, the content prioritizes JAXP, DOM, and the standard XPath API, while clearly stating XPath 1.0 limitations and security considerations when processing untrusted XML.

## 2. Preparing XML as DOM

XPath evaluates expressions over an object model. With Java's standard JAXP, the common approach is to parse XML into DOM and then pass the `Document` or `Node` into XPath.

Example XML:

```xml
<catalog>
    <book id="b-101">
        <title>Java Foundations</title>
        <price>29.50</price>
    </book>
    <book id="b-102">
        <title>XML Processing</title>
        <price>35.00</price>
    </book>
</catalog>
```

Parse into DOM:

```java
String xml =
        "<catalog>"
        + "<book id='b-101'>"
        + "<title>Java Foundations</title>"
        + "<price>29.50</price>"
        + "</book>"
        + "<book id='b-102'>"
        + "<title>XML Processing</title>"
        + "<price>35.00</price>"
        + "</book>"
        + "</catalog>";

DocumentBuilderFactory documentFactory =
        DocumentBuilderFactory.newInstance();

documentFactory.setNamespaceAware(true);

DocumentBuilder documentBuilder =
        documentFactory.newDocumentBuilder();

Document document = documentBuilder.parse(
        new InputSource(new StringReader(xml))
);
```

Required imports in a complete Java class:

```java
import java.io.StringReader;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.xml.sax.InputSource;
```

`setNamespaceAware(true)` is very important when XML has namespaces. If the parser is not namespace-aware, namespace-based queries may not work as expected.

### 2.1. Parsing XML from a File or Stream

In applications, XML often comes from a file, HTTP response, or message queue:

```java
Document document = documentBuilder.parse(
        new File("/srv/data/catalog.xml")
);
```

Or from a stream:

```java
Document document = documentBuilder.parse(inputStream);
```

XPath does not replace the parsing step. If parsing fails because the XML is malformed, the error occurs in the parser before the XPath expression is evaluated.

### 2.2. Protecting the Parser When Processing Untrusted XML

XXE and external resource access risks stem from how the parser handles DTDs, entities, and external resources. Using XPath does not automatically protect the application from these risks.

At a minimum, enable secure processing:

```java
DocumentBuilderFactory documentFactory =
        DocumentBuilderFactory.newInstance();

documentFactory.setNamespaceAware(true);
documentFactory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING,
        true
);
```

With modern JDKs, additionally configure restrictions on external DTD and schema access as supported by the JAXP implementation:

```java
documentFactory.setAttribute(
        XMLConstants.ACCESS_EXTERNAL_DTD,
        ""
);

documentFactory.setAttribute(
        XMLConstants.ACCESS_EXTERNAL_SCHEMA,
        ""
);
```

The external access restriction constants were added in Java 7. If the source needs to compile with Java 5, do not use this Java 7+ configuration snippet; use protective features compatible with the deployed parser and test the configuration on the actual JAXP provider. For new applications, you must verify that the parser actually rejects external entities according to system policy, rather than merely assuming enabling a single flag is enough.

## 3. XPathFactory: Creating the XPath Engine

`XPathFactory` is the starting point for creating `XPath`:

```java
XPathFactory factory = XPathFactory.newInstance();
XPath xpath = factory.newXPath();
```

`newInstance()` finds an XPath implementation suitable for the default object model. With JAXP DOM, this is the common choice.

### 3.1. Checking Supported Object Models

`XPathFactory` can check an object model URI:

```java
String domUri = XPathFactory.DEFAULT_OBJECT_MODEL_URI;

XPathFactory factory = XPathFactory.newInstance();

if (!factory.isObjectModelSupported(domUri)) {
    throw new IllegalStateException(
            "DOM XPath object model is not supported"
    );
}
```

The `DEFAULT_OBJECT_MODEL_URI` constant represents the API's default object model. Do not invent arbitrary URIs unless an implementation supports that URI.

### 3.2. Errors When Creating the Factory

`XPathFactory.newInstance()` can throw `XPathFactoryConfigurationException` if a suitable implementation cannot be found or configured.

Example converting the configuration error into an unchecked exception while preserving the cause:

```java
try {
    factory = XPathFactory.newInstance();
} catch (XPathFactoryConfigurationException e) {
    IllegalStateException wrapped =
            new IllegalStateException(
                    "No XPath implementation is available"
            );
    wrapped.initCause(e);
    throw wrapped;
}
```

In simple examples, the method calling `newInstance()` can declare throwing `XPathFactoryConfigurationException` for upper layers to handle.

### 3.3. Provider Lookup

`newInstance()` uses JAXP's implementation lookup mechanism. The result can depend on runtime configuration and installed providers.

In typical applications, using the default provider reduces implementation coupling. Only specify a particular provider when there is a clear reason, such as when the application needs an XPath engine with features beyond XPath 1.0 or needs to control the implementation in the deployment environment.

Do not hard-code internal JDK class names as a long-term contract. Rely on the standard API or an external provider managed as an application dependency.

## 4. XPath: Configuring and Evaluating Expressions

`XPath` lets you compile expressions, evaluate expressions directly, and configure resolvers.

Creating the object:

```java
XPathFactory factory = XPathFactory.newInstance();
XPath xpath = factory.newXPath();
```

Directly evaluating an expression:

```java
String title = xpath.evaluate(
        "/catalog/book[1]/title",
        document
);

System.out.println(title);
```

The overload without a return type returns the result as a String. If you need a Node, NodeList, Boolean, or Number, pass the QName return type explicitly.

### 4.1. evaluate with Result Types

Some standard result types in `XPathConstants`:

| QName | Java type returned | Used for |
| --- | --- | --- |
| `XPathConstants.STRING` | `String` | String value |
| `XPathConstants.NUMBER` | `Double` | Numeric value |
| `XPathConstants.BOOLEAN` | `Boolean` | True/false condition |
| `XPathConstants.NODE` | `Node` | A single node |
| `XPathConstants.NODESET` | `NodeList` | Set of nodes |

Example getting a list of titles:

```java
NodeList titles = (NodeList) xpath.evaluate(
        "/catalog/book/title",
        document,
        XPathConstants.NODESET
);

for (int i = 0; i < titles.getLength(); i++) {
    System.out.println(titles.item(i).getTextContent());
}
```

`getTextContent()` belongs to the DOM API and works in modern JDKs. If the source must run on older DOM implementations, check the DOM support level of the deployment environment.

### 4.2. Evaluating Boolean and Number

Example checking whether there is a book priced above 30:

```java
Boolean hasExpensiveBook = (Boolean) xpath.evaluate(
        "boolean(/catalog/book[price > 30])",
        document,
        XPathConstants.BOOLEAN
);

Double totalPrice = (Double) xpath.evaluate(
        "sum(/catalog/book/price)",
        document,
        XPathConstants.NUMBER
);

System.out.println(hasExpensiveBook);
System.out.println(totalPrice);
```

XPath 1.0 converts numbers in node text into number according to XPath rules. Non-numeric data can produce NaN; validate input data if the calculation has business significance.

### 4.3. Context Node

An XPath expression is evaluated within a context. If a `Document` is passed, absolute paths usually start from the document root. If a `Node` is passed, relative expressions are evaluated from that node.

```java
NodeList books = (NodeList) xpath.evaluate(
        "/catalog/book",
        document,
        XPathConstants.NODESET
);

Node firstBook = books.item(0);

String firstTitle = xpath.evaluate(
        "title",
        firstBook
);

System.out.println(firstTitle);
```

Using a context node allows querying children within each element without rewriting the path from the document root.

## 5. XPathExpression: Compile Once, Evaluate Many Times

`XPathExpression` represents a compiled XPath expression. Use `XPath.compile(String)` when the same expression will be evaluated multiple times.

Example:

```java
XPath xpath = XPathFactory.newInstance().newXPath();

XPathExpression titleExpression = xpath.compile(
        "/catalog/book/title"
);

NodeList titles1 = (NodeList) titleExpression.evaluate(
        document,
        XPathConstants.NODESET
);

NodeList titles2 = (NodeList) titleExpression.evaluate(
        anotherDocument,
        XPathConstants.NODESET
);
```

Compiling once avoids repeating the expression parsing step. It is especially useful when a fixed query is used for multiple documents or multiple context nodes.

### 5.1. Compile Can Fail

`compile(String)` throws `XPathExpressionException` if the expression is invalid or cannot be compiled.

```java
XPathExpression expression;

try {
    expression = xpath.compile(
            "/catalog/book[price >]"
    );
} catch (XPathExpressionException e) {
    System.err.println("Invalid XPath expression: " + e.getMessage());
    throw e;
}
```

A compile error differs from an empty result. A valid expression that finds no nodes usually returns a zero-length NodeList; a syntactically invalid expression throws an exception.

### 5.2. Evaluate Can Fail

Even when compile succeeds, evaluate can still throw `XPathExpressionException` due to errors during evaluation, resolver errors, or incompatible result types.

Example:

```java
try {
    NodeList nodes = (NodeList) expression.evaluate(
            document,
            XPathConstants.NODESET
    );

    System.out.println(nodes.getLength());
} catch (XPathExpressionException e) {
    System.err.println("XPath evaluation failed: " + e.getMessage());
}
```

Do not swallow the exception and assume the result is an empty list. Distinguish query errors from valid queries that find no nodes.

### 5.3. Choosing evaluate or compile

| Case | Suitable API |
| --- | --- |
| Single-use expression | `XPath.evaluate(...)` |
| Fixed expression used repeatedly | `XPath.compile(...)` then evaluate |
| Need to reuse the same query across multiple documents | `XPathExpression` |
| Expression changes per input | Redesign using a variable resolver or fixed queries if possible |

Do not compile a new expression from user data on every request if a fixed expression and separately bound variables can be used.

## 6. NamespaceContext: Querying XML with Namespaces

XML namespaces identify element names by a pair of namespace URI and local name. XPath uses prefixes in expressions; the XPath prefix does not have to match the prefix in the XML document, but it must be mapped to the exact namespace URI.

Example XML:

```xml
<store xmlns="urn:example:store">
    <item>
        <name>Notebook</name>
        <price>12.50</price>
    </item>
</store>
```

If you write `/store/item/name` without declaring a prefix, XPath 1.0 does not automatically interpret those names as belonging to the XML default namespace. The result can be empty.

### 6.1. Configuring NamespaceContext

```java
xpath.setNamespaceContext(new NamespaceContext() {
    public String getNamespaceURI(String prefix) {
        if ("s".equals(prefix)) {
            return "urn:example:store";
        }

        if (XMLConstants.XML_NS_PREFIX.equals(prefix)) {
            return XMLConstants.XML_NS_URI;
        }

        return XMLConstants.NULL_NS_URI;
    }

    public String getPrefix(String namespaceURI) {
        if ("urn:example:store".equals(namespaceURI)) {
            return "s";
        }
        return null;
    }

    public Iterator getPrefixes(String namespaceURI) {
        List prefixes = new ArrayList();

        if ("urn:example:store".equals(namespaceURI)) {
            prefixes.add("s");
        }

        return prefixes.iterator();
    }
});
```

In a complete class, add the imports `javax.xml.namespace.NamespaceContext`, `javax.xml.XMLConstants`, `java.util.Iterator`, `java.util.List`, and `java.util.ArrayList`. The example uses raw collections to keep Java 5-compatible syntax; generics can be used when declaring full types.

### 6.2. Compiling Expressions with Prefixes

```java
XPathExpression expression = xpath.compile(
        "/s:store/s:item/s:name"
);

NodeList names = (NodeList) expression.evaluate(
        document,
        XPathConstants.NODESET
);
```

The `s` prefix is merely an alias inside the XPath expression. What matters is that `NamespaceContext` maps it to the URI `urn:example:store`.

### 6.3. NamespaceContext Should Handle Standard Prefixes

When implementing NamespaceContext, handle reserved XML prefixes and return `XMLConstants.NULL_NS_URI` for unknown prefixes. Do not return null for every unrecognized prefix when the empty URI constant can be used per the API contract.

If the application handles multiple namespaces, create a clear NamespaceContext from namespace configuration instead of scattering many conditional checks throughout the code.

## 7. XPathVariableResolver: Passing Data Instead of Concatenating Strings

Do not concatenate user data directly into XPath expressions. Doing so easily causes syntax errors and XPath injection.

Use XPath variables:

```java
XPath xpath = XPathFactory.newInstance().newXPath();

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        if ("minimumPrice".equals(variableName.getLocalPart())) {
            return Double.valueOf(20.0);
        }

        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/catalog/book[price >= $minimumPrice]"
);
```

The resolver returns the variable's value by `QName`. Set the resolver before compiling the expression so the expression uses the proper configuration.

### 7.1. Variable Values Must Have Appropriate Types

Depending on the goal, the resolver can return:

- `String` for string data.
- `Boolean` for boolean values.
- `Double` for numeric values.
- `Node` or `NodeList` for a suitable node or node-set.

String example:

```java
xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        if ("wantedTitle".equals(variableName.getLocalPart())) {
            return "XML Processing";
        }
        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/catalog/book[title = $wantedTitle]"
);
```

Do not use a resolver to return an XPath syntax fragment entered by a user. Variables are data values, not a way to inject code into expressions.

## 8. XPathFunctionResolver: Extension Functions

`XPathFunctionResolver` allows providing extension functions by QName. This is an advanced capability and should only be used when expressions truly need custom business functions and the XPath implementation supports that mechanism.

Resolver skeleton example:

```java
xpath.setXPathFunctionResolver(new XPathFunctionResolver() {
    public XPathFunction resolveFunction(
            QName functionName,
            int arity) {

        if ("urn:example:functions".equals(
                functionName.getNamespaceURI())
                && "trimText".equals(functionName.getLocalPart())
                && arity == 1) {

            return new XPathFunction() {
                public Object evaluate(List arguments)
                        throws XPathFunctionException {

                    Object value = arguments.get(0);
                    return String.valueOf(value).trim();
                }
            };
        }

        return null;
    }
});
```

The example only illustrates the API structure. If implementing an extension function, clearly define argument types, return type, null handling, and error handling. Do not expose functions with access to files, networks, or sensitive data to untrusted expressions.

## 9. Result Types and Data Conversion

The XPath API uses `QName` to request a result type. Commonly supported types are STRING, NUMBER, BOOLEAN, NODE, and NODESET.

Example getting a single node:

```java
Node titleNode = (Node) xpath.evaluate(
        "/catalog/book[1]/title",
        document,
        XPathConstants.NODE
);

if (titleNode != null) {
    System.out.println(titleNode.getTextContent());
}
```

If no single node is found, the NODE result is null. With NODESET, the result is usually an empty NodeList rather than null.

### 9.1. Converting string and number

XPath 1.0 has its own type conversion rules. For example, `string(number(...))` can produce a numeric string following XPath rules, not necessarily the application's currency format.

```java
Double price = (Double) xpath.evaluate(
        "number(/catalog/book[1]/price)",
        document,
        XPathConstants.NUMBER
);

if (price != null && !price.isNaN()) {
    System.out.println(price.doubleValue());
}
```

If exact monetary amounts need to be processed, retrieve the node text and parse it into `BigDecimal` from the string instead of using Double:

```java
String priceText = xpath.evaluate(
        "/catalog/book[1]/price",
        document
);

BigDecimal price = new BigDecimal(priceText.trim());
```

XPath numbers use floating-point; do not use them as an exact decimal calculation mechanism for financial business logic.

### 9.2. NodeList and DOM Lifecycle

`NodeList` is a set of nodes provided by DOM. When processing results, read the needed nodes and values before mutating the DOM in ways that could affect the list.

`NodeList` can reflect DOM changes depending on the collection type and implementation. If a stable snapshot is needed, copy the needed nodes or values into a separate data structure before modifying the document.

## 10. XPath 1.0 and Standard API Limitations

Java's standard JAXP XPath API provides the XPath 1.0 language. Syntax and functions belonging to XPath 2.0 or 3.x are not supported by default by the standard implementation.

Examples of needs beyond XPath 1.0:

- Sequences and richer data types.
- Operators and functions available only in XPath 2.0/3.x.
- XQuery or schema-aware processing.
- Advanced XML processing requiring compatibility with a specific XPath processor.

If the application needs these features, choose a dedicated XPath processor managed as a dependency, such as an implementation supporting XPath 2.0/3.x. Do not write expressions using newer syntax and assume default `XPathFactory.newInstance()` understands them.

### 10.1. Do Not Confuse JAXP with Every XPath Feature

`XPathFactory` is an extension point for choosing an implementation; the API does not guarantee every provider supports the same extended language or extension functions. Explicitly document XPath version requirements and test on the actual deployment provider.

## 11. Thread-Safety and Object Lifecycle

`XPathFactory`, `XPath`, and `XPathExpression` objects are not designed to be arbitrarily shared concurrently across multiple threads; the API describes them as not thread-safe and not reentrant.

Safe organization approaches:

- Create factory/XPath/expression per thread or per task.
- Or guard usage with synchronization if sharing is genuinely required.
- Do not let multiple threads concurrently modify resolvers or namespace context on the same XPath.
- Do not share a single XPathExpression across multiple threads without application-provided synchronization guarantees.

Simple example creating XPath per task:

```java
static String findTitle(Document document)
        throws XPathExpressionException,
               XPathFactoryConfigurationException {

    XPath xpath = XPathFactory.newInstance().newXPath();

    XPathExpression expression = xpath.compile(
            "/catalog/book[1]/title"
    );

    return expression.evaluate(document);
}
```

For heavy workloads, you can use per-thread objects or an explicitly designed pool. Do not create a singleton XPathExpression and use it concurrently from all requests without considering the thread-safety contract.

## 12. Performance and Maintainability

Several principles help keep queries maintainable and reduce unnecessary overhead:

1. Compile fixed expressions once in an appropriate usage scope.
2. Query on a smaller context node once the target section is identified.
3. Avoid overly broad descendant searches when a specific path can be used.
4. Request the right result type instead of fetching a string and re-parsing unnecessarily.
5. Use a variable resolver instead of concatenating values into expressions.
6. Build NamespaceContext from unified configuration.
7. Measure on documents with representative size and structure.
8. Do not cache expressions unboundedly by user input; bound the cache and number of expressions.

Example instead of re-evaluating a string expression inside a loop:

```java
XPath xpath = XPathFactory.newInstance().newXPath();

XPathExpression priceExpression = xpath.compile("price");

NodeList books = (NodeList) xpath.evaluate(
        "/catalog/book",
        document,
        XPathConstants.NODESET
);

for (int i = 0; i < books.getLength(); i++) {
    String price = priceExpression.evaluate(books.item(i));
    System.out.println(price);
}
```

The `price` expression is compiled once and evaluated on each book node. This is an easy-to-understand example; for very large documents, measure parse, compile, evaluate times, and DOM cost across the entire pipeline.

## 13. Complete Example: Querying a Book List

The example below parses XML, creates XPathFactory, compiles expressions, and reads the required fields:

```java
import java.io.StringReader;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.Node;
import org.w3c.dom.NodeList;
import org.xml.sax.InputSource;

public class XPathBookDemo {

    public static void main(String[] args) throws Exception {
        String xml =
                "<catalog>"
                + "<book id='b-101'>"
                + "<title>Java Foundations</title>"
                + "<price>29.50</price>"
                + "</book>"
                + "<book id='b-102'>"
                + "<title>XML Processing</title>"
                + "<price>35.00</price>"
                + "</book>"
                + "</catalog>";

        DocumentBuilderFactory documentFactory =
                DocumentBuilderFactory.newInstance();

        documentFactory.setNamespaceAware(true);

        DocumentBuilder documentBuilder =
                documentFactory.newDocumentBuilder();

        Document document = documentBuilder.parse(
                new InputSource(new StringReader(xml))
        );

        XPathFactory xpathFactory = XPathFactory.newInstance();
        XPath xpath = xpathFactory.newXPath();

        XPathExpression booksExpression = xpath.compile(
                "/catalog/book"
        );

        NodeList books = (NodeList) booksExpression.evaluate(
                document,
                XPathConstants.NODESET
        );

        XPathExpression titleExpression = xpath.compile("title");
        XPathExpression priceExpression = xpath.compile("price");

        for (int i = 0; i < books.getLength(); i++) {
            Node book = books.item(i);

            String title = titleExpression.evaluate(book);
            String price = priceExpression.evaluate(book);

            System.out.println(title + " : " + price);
        }
    }
}
```

The example illustrates compiling the list expression once, then using relative expressions on each book node. In a real application, add parse error handling, secure parser configuration, and checks for missing or mistyped data.

## 14. Error Handling by Stage

Do not collapse all XML/XPath errors into a single "query failed" message. Each stage has different exceptions:

| Stage | Common exception | Meaning |
| --- | --- | --- |
| Create parser | `ParserConfigurationException` | Parser cannot be configured |
| Parse XML | `SAXException` | Malformed XML or parser rejected content |
| Read XML source | `IOException` | Error reading file or stream |
| Create XPath factory | `XPathFactoryConfigurationException` | Provider not found or cannot be configured |
| Compile expression | `XPathExpressionException` | Invalid XPath expression |
| Evaluate expression | `XPathExpressionException` | Error during evaluation |

Error messages should include the stage, task code, and sanitized data source. Do not log full XML or sensitive data just for diagnostics.

## 15. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Confusing XPathFactory with XPathExpression | Misunderstanding the compile/evaluate lifecycle | Factory creates XPath; XPath compiles expressions |
| Recompiling the same expression in a loop | Unnecessary overhead | Reuse the expression within an appropriate thread scope |
| Using non-namespace-aware XPath | Cannot properly query XML with namespaces | Enable namespace-aware when parsing |
| Using unprefixed names for default namespace | XPath 1.0 does not automatically match XML default namespace | Configure NamespaceContext |
| Concatenating user input into XPath | XPath injection or syntax errors | Use XPathVariableResolver |
| Sharing XPathExpression across threads | Race conditions or unstable results | Create per thread or synchronize |
| Assuming standard XPath supports XPath 2.0/3.x | Expression fails to compile | Use a processor supporting the required version |
| Using NUMBER for exact monetary values | Receives Double with binary precision error | Fetch text then parse BigDecimal |
| Treating empty NodeList as a compile error | Misclassifying the situation | Separate expression errors from zero-node results |
| Not restricting external entities when parsing XML | Risk of XXE and external resource access | Configure parser securely |
| Catching XPathExpressionException and ignoring it | Loses root cause and produces fake results | Record errors by stage |
| Using dynamic expressions as an unbounded cache key | Memory growth and DoS risk | Bound the cache and use fixed expressions |

## 16. Checklist Before Using XPath in Applications

- Has the XML been parsed with a parser configured with appropriate security settings?
- Does the parser have namespace-aware enabled when the document uses namespaces?
- Does XPathFactory have a provider suitable for the object model?
- Does the expression match the XPath version supported by the provider?
- Are fixed expressions compiled and reused appropriately?
- Does the return type match the query goal?
- Does NamespaceContext map prefixes to the right URIs?
- Is user data bound via a variable resolver instead of string concatenation?
- Are resolvers and extension functions restricted in permissions?
- Are XPath/XPathExpression instances shared concurrently in an unsafe way?
- Are parse, compile, and evaluate errors distinguished?
- Do numeric results need BigDecimal instead of Double?
- Do large documents need size and processing time limits?
- Does the expression cache have capacity and lifetime limits?

## 17. Self-Check Exercises

1. What is the role of XPathFactory?
2. How does XPath differ from XPathExpression?
3. When should XPath.compile() be called?
4. What types of objects can XPathExpression.evaluate() accept as context?
5. What Java type does XPathConstants.NODESET return?
6. Why must namespace-aware be enabled when parsing XML?
7. Based on what information does NamespaceContext map prefixes?
8. Why does an unprefixed XPath name not automatically match an XML default namespace?
9. What problem does XPathVariableResolver solve?
10. Why should user input not be concatenated into an XPath expression?
11. How does the standard XPath 1.0 API differ from XPath 2.0/3.x?
12. Why should XPathFactory, XPath, and XPathExpression not be arbitrarily shared concurrently?
13. How does a compile error differ from evaluate finding no nodes?
14. What Java type does XPathConstants.NUMBER usually return?
15. Why should Double not be used as an exact monetary amount?
16. At which step are XXE risks handled?
17. When should XPathFunctionResolver be used?
18. Why must a dynamic expression cache be bounded?

**Suggested answers:**

1. Creates XPath for a supported object model.
2. XPath configures and compiles/evaluates; XPathExpression is the compiled expression.
3. When a fixed expression is used repeatedly.
4. A suitable Document or Node context.
5. NodeList.
6. So the parser recognizes namespace URIs and local names.
7. Prefixes in XPath are mapped to namespace URIs.
8. XPath 1.0 requires prefixes in expressions to query names belonging to a namespace.
9. Passing data values into an expression without string concatenation.
10. To avoid XPath injection and syntax errors.
11. Standard JAXP XPath provides XPath 1.0; newer syntax requires a suitable processor.
12. Because these objects are not thread-safe and not reentrant.
13. A compile error throws XPathExpressionException; a valid query finding no nodes returns an empty/null result depending on the type.
14. Double.
15. Because Double is binary floating-point; use BigDecimal from decimal strings for monetary logic.
16. At the XML parsing step and parser configuration, not solely in XPath.
17. When controlled extension functions are needed and supported by the provider.
18. To avoid unbounded memory consumption and DoS.

## 18. References

- [Java SE API — XPathFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPathFactory.html): creating XPath and selecting an object model.
- [Java SE API — XPath](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPath.html): compile, evaluate, and resolvers.
- [Java SE API — XPathExpression](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPathExpression.html): evaluating compiled expressions.
- [Java SE API — XPathConstants](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPathConstants.html): standard XPath result types.
- [Java SE API — NamespaceContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/namespace/NamespaceContext.html): mapping prefixes and namespace URIs.
- [Java SE API — DocumentBuilderFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html): configuring the DOM parser and secure processing.

**Key takeaway:** XPathFactory creates XPath; XPath configures namespaces/resolvers and compiles; XPathExpression evaluates compiled expressions on a document or node. Use QName to choose the result type, NamespaceContext for XML with namespaces, and a variable resolver to pass data safely. Standard JAXP XPath focuses on XPath 1.0; XML parsing must have separate security configuration, and XPath objects should not be shared concurrently across multiple threads.
