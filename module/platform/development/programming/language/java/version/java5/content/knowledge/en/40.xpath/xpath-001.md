# XPath in JAXP for Querying XML Documents

## 1. What Problem Does XPath Solve?

XPath is an expression language used to locate and query nodes in an XML document. Instead of traversing each DOM element with multiple loops, a program can describe the path to the element, attribute, or content to retrieve.

In Java, JAXP (Java API for XML Processing) provides the `javax.xml.xpath` package to compile and evaluate XPath expressions on an XML tree, typically a DOM `Node`. The standard XPath API has been available since Java 5 and is still used in modern Java.

For example, with XML containing multiple books, XPath can select all `book` elements, books with a specific `category` attribute, a title by `id`, the number of books matching a condition, or the value of a node.

XPath helps separate query criteria from tree traversal logic. This is useful when the XML structure has many nested levels or when the same query is used multiple times.

After this lesson, you will be able to:

- Create `XPath` using `XPathFactory` and compile expressions using `compile()`.
- Choose the appropriate result type using `XPathConstants`.
- Evaluate expressions on a `Document` or `Node` as the context.
- Query XML with namespaces using `NamespaceContext`.
- Pass dynamic data through `XPathVariableResolver` to avoid concatenating XPath strings.
- Distinguish XPath from XML parsing operations and parser security configuration.
- Manage expression lifecycle and avoid sharing XPath objects unsafely across multiple threads.

## 2. Role of XPath in JAXP

Typical workflow:

1. Parse XML into a DOM tree using `DocumentBuilder`.
2. Create `XPathFactory`, then create an `XPath` object.
3. Configure namespaces, variables, or extension functions if needed.
4. Compile the expression into an `XPathExpression`.
5. Evaluate the expression on a `Node` and receive the result in the desired type.

```text
XML bytes / InputStream
        |
        v
DocumentBuilderFactory
        |
        v
DocumentBuilder
        |
        v
DOM Document / Node
        |
        +--------------------------+
        |                          |
        v                          v
XPathFactory                  NamespaceContext
        |                          |
        v                          |
     XPath <-----------------------+
        |
        v
XPath.compile(expression)
        |
        v
XPathExpression
        |
        v
evaluate(contextNode, returnType)
        |
        v
Node / NodeList / String / Double / Boolean
```

XPath only queries an existing XML tree. It does not replace the parser, does not automatically ensure the input XML is safe, and is not a tool for modifying the DOM.

## 3. Main Classes and Interfaces

| API | Role |
| --- | --- |
| `XPathFactory` | Creates implementations of `XPath` |
| `XPath` | Configures namespaces, variable resolver, function resolver, and compiles/evaluates expressions |
| `XPathExpression` | A compiled expression that can be evaluated multiple times |
| `XPathConstants` | Standard result types such as `NODE`, `NODESET`, `STRING`, `NUMBER`, `BOOLEAN` |
| `NamespaceContext` | Maps prefixes in the expression to namespace URIs |
| `XPathVariableResolver` | Provides values for variables appearing in the expression |
| `XPathFunctionResolver` | Provides extension functions if supported by the implementation |
| `XPathExpressionException` | Reports errors when compiling or evaluating an expression |

Creating XPath:

```java
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathFactory;

XPathFactory factory = XPathFactory.newInstance();
XPath xpath = factory.newXPath();
```

`newInstance()` locates an implementation through the JAXP provider mechanism. In a typical Java runtime, the JDK provides a default implementation. There is no need to build a custom XPath engine if requirements stay within the standard JAXP API.

## 4. Sample XML Used in This Lesson

Suppose an application receives a book catalog document:

```xml
<catalog>
    <book id="b-101" category="fiction">
        <title>River and Stone</title>
        <price>18.50</price>
    </book>
    <book id="b-102" category="technology">
        <title>Reliable Java Services</title>
        <price>42.00</price>
    </book>
    <book id="b-103" category="fiction">
        <title>Quiet City</title>
        <price>21.00</price>
    </book>
</catalog>
```

An XPath expression can select all books in the fiction category:

```text
/catalog/book[@category='fiction']
```

Explanation:

- `/catalog` selects the `catalog` element at the root of the document.
- `/book` selects direct child `book` elements.
- `[@category='fiction']` keeps those `book` elements whose `category` attribute equals `fiction`.

XPath is case-sensitive for element names, attribute names, and string values.

## 5. Compiling and Evaluating Expressions

### 5.1. XPath.compile()

`XPath.compile(expression)` validates and compiles the expression into an `XPathExpression`. When an expression is used multiple times, compiling once and evaluating multiple times avoids repeating expression parsing work.

```java
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import javax.xml.xpath.XPathConstants;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

XPath xpath = XPathFactory.newInstance().newXPath();
XPathExpression expression = xpath.compile(
        "/catalog/book[@category='fiction']");

NodeList books = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);

for (int i = 0; i < books.getLength(); i++) {
    System.out.println(
            books.item(i).getTextContent());
}
```

The first argument to `evaluate()` is the context item. Here `document` is a DOM `Document`, so the path starts from the document root.

### 5.2. Evaluating Directly with XPath

For simple one-off expressions, you can call `XPath.evaluate()`:

```java
String title = xpath.evaluate(
        "/catalog/book[@id='b-102']/title",
        document);

System.out.println(title);
```

The two-parameter overload returns a `String`. When you need a specific result type or expression reuse, use the overload taking a `QName` or compile into an `XPathExpression`.

### 5.3. Choosing the Context Node

The context node determines the starting point of evaluation:

```java
Node book = document.getElementsByTagName("book").item(0);

String title = xpath.evaluate("title", book);
String id = xpath.evaluate("@id", book);
```

Here `title` and `@id` are looked up relative to the `book` node. If you use an expression starting with `/`, XPath starts from the document root even when the context node is a child node.

## 6. Standard Result Types

XPath can return several kinds of results. You must request a type that matches the expression:

| Constant | Typical Java Type Received | Meaning |
| --- | --- | --- |
| `XPathConstants.NODESET` | `NodeList` | Matching node set |
| `XPathConstants.NODE` | `Node` | First single node or `null` if no node matches |
| `XPathConstants.STRING` | `String` | XPath string value |
| `XPathConstants.NUMBER` | `Double` | XPath numeric value |
| `XPathConstants.BOOLEAN` | `Boolean` | True/false result |

Example:

```java
int count = ((Double) xpath.evaluate(
        "count(/catalog/book)",
        document,
        XPathConstants.NUMBER)).intValue();

boolean hasFiction = (Boolean) xpath.evaluate(
        "boolean(/catalog/book[@category='fiction'])",
        document,
        XPathConstants.BOOLEAN);

String firstTitle = (String) xpath.evaluate(
        "string((/catalog/book/title)[1])",
        document,
        XPathConstants.STRING);
```

`NUMBER` maps to `Double`, not `Integer` or `BigDecimal`. If business logic requires an integer, validate and convert from `Double` after evaluation. Do not use XPath numbers for exact monetary calculations.

The return type must be compatible with the expression and the requested `QName`. If `NODESET` is requested for an expression that returns a string or number, the implementation may throw `XPathExpressionException`.

## 7. Common XPath 1.0 Syntax

Standard JAXP XPath in common JDKs supports XPath 1.0. The following expressions appear frequently in applications:

| Expression | Meaning |
| --- | --- |
| `/catalog/book` | `book` elements that are direct children of root `catalog` |
| `//book` | `book` elements at any descendant level |
| `book/@id` | `id` attribute of `book` in the current context |
| `book/title/text()` | Direct child text nodes of `title` |
| `book[@category='fiction']` | `book` whose `category` attribute equals `fiction` |
| `book[price > 20]` | `book` whose `price` value is greater than 20 |
| `book[position() = 1]` | `book` at the first position in the current context |
| `count(//book)` | Number of `book` elements |
| `contains(title, 'Java')` | `title` contains the string `Java` |
| `starts-with(title, 'Reliable')` | `title` starts with `Reliable` |
| `normalize-space(title)` | Normalizes whitespace in the string value |

Common XPath 1.0 functions include `count()`, `string()`, `number()`, `boolean()`, `not()`, `contains()`, `starts-with()`, `normalize-space()`, `position()`, and `last()`.

### 7.1. Distinguishing text() from an Element's String Value

`text()` selects direct child text nodes. The expression `string(title)` retrieves the string value of the element, including text content inside child elements according to XPath rules:

```xml
<title>Reliable <em>Java</em> Services</title>
```

With this example, `title/text()` can return multiple direct text nodes around the `em` element, whereas `string(title)` produces the concatenated string value of the element and its descendants' text content.

When you need the full text content of an element with nested structure, choose the appropriate way to obtain the string value instead of assuming `text()` always returns a single node.

### 7.2. Predicates and Position

Predicates inside square brackets filter a node set by a condition. Positions are 1-based:

```text
/catalog/book[1]
(/catalog/book)[1]
//book[@category='fiction'][last()]
```

`/catalog/book[1]` selects the first `book` among the child `book` elements of `catalog`. `(/catalog/book)[1]` applies the position to the entire result node-set of the parenthesized path. For complex queries, use explicit parentheses to express the intended meaning.

## 8. XML Namespaces and NamespaceContext

XML namespaces distinguish elements with the same local name that belong to different URIs. When a document uses namespaces, the parser must be configured as namespace-aware:

```java
DocumentBuilderFactory dbf =
        DocumentBuilderFactory.newInstance();
dbf.setNamespaceAware(true);
```

Sample XML:

```xml
<catalog xmlns="urn:example:books">
    <book id="b-101">
        <title>River and Stone</title>
    </book>
</catalog>
```

The expression `/catalog/book` does not match these elements because in XPath 1.0, unprefixed names in an expression refer to elements without a namespace. You must assign a prefix in the expression and map that prefix to the namespace URI:

```java
import java.util.Collections;
import java.util.Iterator;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;

final String BOOK_NS = "urn:example:books";

NamespaceContext namespaces = new NamespaceContext() {
    public String getNamespaceURI(String prefix) {
        if ("b".equals(prefix)) {
            return BOOK_NS;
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
        if (BOOK_NS.equals(namespaceURI)) {
            return "b";
        }
        if (XMLConstants.XML_NS_URI.equals(namespaceURI)) {
            return XMLConstants.XML_NS_PREFIX;
        }
        return null;
    }

    public Iterator<String> getPrefixes(String namespaceURI) {
        String prefix = getPrefix(namespaceURI);
        if (prefix == null) {
            return Collections.<String>emptyList().iterator();
        }
        return Collections.singleton(prefix).iterator();
    }
};

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(namespaces);

XPathExpression expression = xpath.compile(
        "/b:catalog/b:book/b:title");
```

The prefix `b` is a name chosen by the XPath expression. It does not have to match the prefix in the XML document; what matters is that the URI the prefix maps to is correct.

### 8.1. Default Namespaces Do Not Automatically Become XPath Prefixes

An XML document with a default namespace:

```xml
<catalog xmlns="urn:example:books">
    <book/>
</catalog>
```

still requires a prefixed XPath expression, such as `/b:catalog/b:book`. The XML default namespace does not make `/catalog/book` automatically match that namespace URI.

Unprefixed attributes normally do not belong to the element's default namespace. Therefore, for `id` in the example, `@id` still works if the attribute is declared without a prefix.

## 9. Passing Dynamic Data with XPathVariableResolver

Do not concatenate user-supplied data directly into an XPath string:

```java
String category = userInput;
String expression =
        "/catalog/book[@category='" + category + "']";
XPathExpression compiled = xpath.compile(expression);
```

If the data contains quotes or XPath syntax, it can alter the structure of the expression. This is a form of XPath injection.

JAXP provides `XPathVariableResolver` to supply values to an expression as variables:

```java
import java.util.HashMap;
import java.util.Map;
import javax.xml.namespace.QName;
import javax.xml.xpath.XPathVariableResolver;

final Map<QName, Object> variables =
        new HashMap<QName, Object>();
variables.put(new QName("category"), userInput);

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setXPathVariableResolver(
        new XPathVariableResolver() {
            public Object resolveVariable(QName name) {
                if (variables.containsKey(name)) {
                    return variables.get(name);
                }
                throw new IllegalArgumentException(
                        "Unknown XPath variable: " + name);
            }
        });

XPathExpression expression = xpath.compile(
        "/catalog/book[@category=$category]");
```

During evaluation, the resolver supplies the value of `$category` as a string value. User content is not concatenated into XPath syntax.

### 9.1. Configuring Resolvers Before Compile

The namespace context, variable resolver, and function resolver are configurations on the `XPath` object. Set them before compiling the expression. A compiled `XPathExpression` uses the configuration present at compile time.

If variables change between evaluations, the resolver can read from a controlled data source. Make sure that update mechanism does not create race conditions when the expression is used across multiple threads; it is best to create resolvers and expressions per request or per thread.

XPath variables are for data values, not for substituting element names, attribute names, axes, or operators. If you need to choose one of several paths, select the expression from a fixed allowlist rather than concatenating arbitrary strings.

## 10. Parsing XML Safely Before Running XPath

XPath does not protect an application from XML External Entity (XXE) attacks. The risk lies in the parser step that processes the XML, before XPath receives the DOM. If XML comes from an untrusted source, configure the parser to restrict DTDs and external resource access.

On a modern JDK, you can enable secure processing and block external DTD/schema access:

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory dbf =
        DocumentBuilderFactory.newInstance();
dbf.setNamespaceAware(true);
dbf.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
dbf.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
dbf.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

DocumentBuilder builder = dbf.newDocumentBuilder();
Document document = builder.parse(inputStream);
```

The `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` attributes are part of the JAXP hardening additions introduced after Java 5 (Java 7). The basic XPath API has existed since Java 5; the secure parser configuration in the example targets modern JDKs.

If a provider does not support a required security setting, the application should stop processing and report a configuration error instead of silently continuing with an unprotected parser. For a specific parser provider, test the supported features and verify that external entities, DTDs, or network access are blocked according to policy.

`setExpandEntityReferences(false)` alone is not sufficient to prevent XXE. Likewise, you should not assume that merely enabling `FEATURE_SECURE_PROCESSING` replaces all external resource access restrictions.

### 10.1. Separating Parser and XPath Responsibilities

| Task | API/Measure |
| --- | --- |
| Block external DTD/schema access | Configure `DocumentBuilderFactory` |
| Enable secure processing mode | `XMLConstants.FEATURE_SECURE_PROCESSING` |
| Parse XML into a tree | `DocumentBuilder.parse()` |
| Select elements or attributes | `XPath` / `XPathExpression` |
| Prevent dynamic data from altering expressions | `XPathVariableResolver` |
| Limit size, depth, and processing time | Application policies and appropriate parser/runtime limits |

Do not use XPath to try to sanitize an XML document that was parsed unsafely. The parser must be configured properly from the beginning.

## 11. Recompilation, Reuse, and Performance

When the same expression is applied to multiple documents:

- Create the expression once with `compile()`.
- Re-evaluate the expression on different context nodes.
- Only create a `NodeList` when a node set is truly needed; use `STRING`, `NUMBER`, or `BOOLEAN` for scalar results.
- Avoid overly broad expressions like `//*` when only a specific branch is needed.
- Use explicit namespaces and predicates to narrow down the set of nodes to inspect.

Example:

```java
XPath xpath = XPathFactory.newInstance().newXPath();
XPathExpression countBooks =
        xpath.compile("count(/catalog/book)");

double count1 = (Double) countBooks.evaluate(
        firstDocument, XPathConstants.NUMBER);
double count2 = (Double) countBooks.evaluate(
        secondDocument, XPathConstants.NUMBER);
```

The expression is compiled once and evaluated on two different DOMs. Actual benefits depend on the implementation, document size, and expression complexity; measure on representative data when performance matters.

## 12. Thread-Safety and Scope of Use

By the JAXP API contract, `XPath` and `XPathExpression` are not guaranteed to be thread-safe or reentrant. A single instance should not be shared across multiple concurrent requests without proper synchronization.

Common ways to organize them:

- Create separate `XPath` and `XPathExpression` instances per request.
- Create per-thread instances using `ThreadLocal` when justified for performance and with clear lifecycle management.
- If sharing a single instance is unavoidable, synchronize all related operations and avoid nested/reentrant calls on the same object.

`NamespaceContext`, `XPathVariableResolver`, and custom application objects also need immutable state or synchronization if shared.

Do not assume that a compiled `XPathExpression` is automatically safe for all threads. Compiling once only eliminates repeated parsing; it does not change the thread-safety contract.

## 13. XPath 1.0 and Limitations of Standard JAXP

The standard `javax.xml.xpath` API in the JDK focuses on XPath 1.0. Constructs such as sequences, `for` expressions, `let`, `if` expressions, the type system, or XPath 2.0/3.1 functions are not part of the XPath 1.0 expression set.

If an application needs XPath 2.0 or 3.1, choose an external engine that supports that version and use that engine's corresponding API. Do not put XPath 2.0/3.1 syntax into default JAXP expressions and expect every JDK to handle them.

Keeping expressions within XPath 1.0 makes code more portable across JDK runtimes with standard JAXP implementations.

## 14. Error Handling and Empty Results

Common errors:

- Malformed syntax causes `compile()` to throw `XPathExpressionException`.
- Unmapped namespace prefixes can prevent the expression from selecting the intended nodes.
- An incompatible requested result type can cause an evaluation error.
- A valid XPath that finds no matching nodes can return `null`, an empty `NodeList`, an empty string, or boolean `false` depending on the result type.

Example checking for a node:

```java
Node title = (Node) xpath.evaluate(
        "/catalog/book[@id='missing']/title",
        document,
        XPathConstants.NODE);

if (title == null) {
    System.out.println("No matching title");
} else {
    System.out.println(title.getTextContent());
}
```

Distinguish "no results" from "broken expression". Do not catch all exceptions and return an empty list, because doing so hides syntax errors, namespace configuration mistakes, or parser errors.

## 15. Common Pitfalls

| Mistake | Cause | How to Handle |
| --- | --- | --- |
| Traversing DOM manually for all deeply nested queries | Long and hard-to-maintain search logic | Use XPath for appropriate location criteria |
| Calling `evaluate()` with the wrong return type | XPath expression returns a different type | Choose the right `XPathConstants` value |
| Using `/catalog/book` with XML that has a default namespace | XPath 1.0 does not automatically use the XML default namespace | Configure `NamespaceContext` and use a prefix in the expression |
| Assuming the XPath prefix must match the prefix in XML | A prefix is only an alias for the URI in the expression | Map the prefix to the right namespace URI |
| Concatenating data into the XPath string | Can cause XPath injection | Use `XPathVariableResolver` |
| Relying on XPath to prevent XXE | XXE happens at the XML parsing step | Harden `DocumentBuilderFactory` before evaluating |
| Disabling entity expansion alone and treating it as safe | That setting does not replace external access restrictions | Block external DTD/schema and test the provider |
| Compiling expressions inside every loop | Repeated parsing overhead | Compile once and reuse within a safe scope |
| Sharing an XPathExpression across threads | API is not guaranteed thread-safe/reentrant | Create separate instances or synchronize properly |
| Using XPath 2.0/3.1 syntax with default JAXP | Standard JDK API targets XPath 1.0 | Choose an engine supporting the required version |
| Confusing `text()` with full element content | `text()` selects only direct child text nodes | Use `string(element)` or an appropriate content retrieval approach |

## 16. Self-Check Exercises

1. Create an `XPath` from `XPathFactory` and compile an expression selecting all `book` elements.
2. Use `XPathConstants.NODESET` to retrieve the result list.
3. Write an expression counting `book` elements using `count()`.
4. Select `title` by the `id` attribute and return the result as `STRING`.
5. Explain the difference between a context node and a path starting with `/`.
6. Query XML with a default namespace using `NamespaceContext`.
7. Why does the prefix in an XPath expression not need to match the prefix in the XML?
8. Use `XPathVariableResolver` to pass the category value instead of string concatenation.
9. Explain XPath injection and why XPath variables reduce this risk.
10. Configure a modern parser to block external DTDs and schemas before running XPath.
11. Why is `setExpandEntityReferences(false)` insufficient to protect the parser?
12. Why should a single `XPathExpression` not be shared concurrently across multiple threads?
13. State the differences between XPath 1.0 and XPath 2.0/3.1 features.
14. Distinguish an expression with no matching results from a syntactically invalid expression.

## 17. Guidelines for Modern Java

- Use JAXP `XPathFactory`, `XPath`, and `XPathExpression` for XPath 1.0 queries on DOM.
- Compile expressions when reuse is needed; select specific return types via `XPathConstants`.
- Enable namespace awareness when parsing XML with namespaces and configure `NamespaceContext` for prefixes in XPath.
- Use `XPathVariableResolver` for dynamic data; do not concatenate untrusted input into expressions.
- Configure the parser against XXE before building the DOM; XPath does not replace parser security.
- Restrict external DTDs/schemas using JAXP attributes on modern JDKs and fail closed if required settings are unsupported.
- Do not share `XPath` or `XPathExpression` concurrently across threads without proper synchronization.
- Keep expressions XPath 1.0-compatible when using the default JAXP implementation; choose another engine if XPath 2.0/3.1 is required.
- Handle result types, missing-node cases, and exceptions separately.
- Only use XPath when structural XML querying makes the code clearer; do not turn every simple DOM operation into a hard-to-read expression.

## References

- [Java SE 25 API – javax.xml.xpath](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/package-summary.html) — XPath classes and interfaces in JAXP.
- [Java SE 25 API – XPath](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPath.html) — creating, configuring, and evaluating expressions.
- [Java SE 25 API – XPathExpression](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPathExpression.html) — compiling and evaluating expressions.
- [Java SE 25 API – DocumentBuilderFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html) — configuring the DOM parser and external access limits.
- [W3C XPath 1.0 Recommendation](https://www.w3.org/TR/1999/REC-xpath-19991116/) — XPath 1.0 syntax, data model, and standard functions.
- [OWASP XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html) — guidance on mitigating XXE risks when parsing XML.
