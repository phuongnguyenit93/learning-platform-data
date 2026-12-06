# Compiling XPath Expressions for Reuse

## 1. Why Compile XPath Once?

When an application repeatedly queries XML using the same expression, creating XPath and parsing the expression on every call is redundant work. JAXP provides `XPath.compile(String)` to compile an expression into an `XPathExpression` object that can be evaluated multiple times.

Common processing flow:

1. Create `XPathFactory` and `XPath`.
2. Configure the necessary namespace, variable resolver, or function resolver.
3. Call `compile(expression)` once.
4. Use `XPathExpression.evaluate(...)` multiple times on different nodes or documents.

`javax.xml.xpath` was introduced in Java 5 and remains the standard API in modern Java. Java's built-in JAXP API supports XPath 1.0; if XPath 2.0 or 3.1 is needed, a separate engine supporting that version is required.

## 2. Distinguishing XPath, XPathExpression, and XPathFactory

The three main types have distinct responsibilities:

| Type | Responsibility |
|---|---|
| `XPathFactory` | Creates XPath objects for an object model, usually DOM |
| `XPath` | Holds namespace, variable resolver, and function resolver configuration, and compiles expressions |
| `XPathExpression` | Represents the compiled expression and performs evaluation |

Minimal example:

```java
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;

XPath xpath = XPathFactory.newInstance().newXPath();

XPathExpression expression =
        xpath.compile("/catalog/book/title");
```

After a successful compile, the expression can be evaluated on many different context nodes without calling compile again.

## 3. Compile Once, Evaluate Many Times

Suppose there are multiple XML documents with the same structure. The expression to retrieve book titles only needs to be compiled once:

```java
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import javax.xml.xpath.XPathConstants;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

XPath xpath = XPathFactory.newInstance().newXPath();

XPathExpression titles =
        xpath.compile("/catalog/book/title");

for (Document document : documents) {
    NodeList nodes = (NodeList) titles.evaluate(
            document, XPathConstants.NODESET);

    for (int i = 0; i < nodes.getLength(); i++) {
        System.out.println(nodes.item(i).getTextContent());
    }
}
```

`documents` is a collection of DOM Documents created from the application's XML sources. Each evaluation uses a different context while reusing the same compiled expression.

The main benefit is avoiding re-parsing the XPath string. The expression is still executed on each context; compiling does not store query results and does not turn DOMs into a cache.

## 4. Compile and Evaluate Have Different Costs

Costs can be separated by stage:

| Stage | Work |
|---|---|
| Create factory/XPath | Instantiate objects and select provider |
| Compile | Parse syntax and prepare expression |
| Evaluate | Traverse XML context and produce result |
| Convert result | Convert to NodeList, String, Number, or Boolean |

Reusing XPathExpression eliminates repeated compilation, but it does not eliminate DOM traversal cost. An expression selecting many nodes still has to find the matching nodes in each document.

If a query runs only once, the benefit of compiling once may be negligible. For fixed expressions run across many documents or many context nodes, reuse is usually clearer and more efficient.

## 5. Choosing Result Types with XPathConstants

`XPathExpression.evaluate(Object, QName)` lets you specify the result type. Common constants are in `XPathConstants`:

| Constant | Java type returned | Meaning |
|---|---|---|
| `XPathConstants.NODESET` | `NodeList` | Set of nodes |
| `XPathConstants.NODE` | `Node` | A single node or null |
| `XPathConstants.STRING` | `String` | String value |
| `XPathConstants.NUMBER` | `Double` | XPath numeric value |
| `XPathConstants.BOOLEAN` | `Boolean` | True/false value |

Example:

```java
XPathExpression expression = xpath.compile(
        "string(/catalog/book[1]/price)");

String priceText = (String) expression.evaluate(
        document, XPathConstants.STRING);

Double price = (Double) expression.evaluate(
        document, XPathConstants.NUMBER);

Boolean hasPrice = (Boolean) expression.evaluate(
        document, XPathConstants.BOOLEAN);
```

The result type is chosen at evaluation time; there is no need to recompile the same expression just to get the result in another type. The example above uses an expression returning a price string: NUMBER converts the numeric string to Double, while BOOLEAN checks whether the string is non-empty. Choose a return type matching the expression's intent; conversion does not automatically validate business data.

For a node-set, converting to string usually takes the string-value of the first node in document order.

## 6. Example Using One Expression for Multiple Result Types

A fixed expression can be evaluated with different return types if the conversion makes sense. The example below assumes the first stock text node contains a valid numeric string:

```java
XPathExpression expression =
        XPathFactory.newInstance()
                .newXPath()
                .compile("/catalog/stock/text()");

NodeList stockNodes = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);

Double firstStockValue = (Double) expression.evaluate(
        document, XPathConstants.NUMBER);

Boolean hasStock = (Boolean) expression.evaluate(
        document, XPathConstants.BOOLEAN);
```

For a node-set, converting to NUMBER takes the string-value of the first node and converts it to a number; converting to BOOLEAN checks whether the node-set is non-empty. `NODESET` remains the natural choice when you need to iterate through all nodes.

In production code, choose a return type that reflects your intent to avoid incorrect casts or loss of information.

## 7. Using evaluate(Object) When a String Is Needed

The `evaluate(Object item)` overload returns a String and is equivalent to requesting the `XPathConstants.STRING` type:

```java
XPathExpression title =
        xpath.compile("string(/catalog/book[1]/title)");

String value = title.evaluate(document);
```

Use this form when the expression intentionally returns a string, such as using the XPath `string(...)` function. If you need to obtain nodes to read attributes, parents, or child nodes, request NODE or NODESET.

Do not confuse the returned String with XML serialization of the node. This is the string-value according to XPath rules.

## 8. Evaluating on Document, Element, or Node

The context parameter of `evaluate(Object item, QName returnType)` can be a DOM Node. Therefore you can compile a relative expression and use it across multiple elements:

```java
XPathExpression code =
        xpath.compile("child::code/text()");

for (int i = 0; i < records.getLength(); i++) {
    Node record = records.item(i);

    String value = (String) code.evaluate(
            record, XPathConstants.STRING);

    System.out.println(value);
}
```

The expression `child::code/text()` is evaluated relative to each record. This approach is useful when you already have a parent NodeList and want to apply the same rule to each element.

Distinguish the context node from nodes selected in an absolute expression. Expressions starting with `/` normally start from the document root, while relative expressions start from the current context node.

## 9. Reusing an Expression Across Multiple Documents

An XPathExpression can evaluate sequentially across multiple DOM Documents:

```java
XPathExpression activeNames = xpath.compile(
        "/users/user[@active='true']/name/text()");

for (Document document : loadedDocuments) {
    NodeList names = (NodeList) activeNames.evaluate(
            document, XPathConstants.NODESET);

    for (int i = 0; i < names.getLength(); i++) {
        System.out.println(names.item(i).getNodeValue());
    }
}
```

The expression only describes how to query; each evaluation still uses the DOM tree passed in. Modifying the contents of a DOM can change the result of the next evaluation.

Do not store a NodeList from an earlier document and use it as the result of a later document. Each evaluation returns results tied to its corresponding context.

## 10. Relative Expressions Aid Context-Based Reuse

Absolute expressions are usually tied to the structure from the document root. Relative expressions can be applied to multiple types of nodes with the same role:

```java
XPathExpression email =
        xpath.compile("contact/email/text()");

NodeList customers = (NodeList) xpath.compile(
        "/customers/customer")
        .evaluate(document, XPathConstants.NODESET);

for (int i = 0; i < customers.getLength(); i++) {
    String address = (String) email.evaluate(
            customers.item(i), XPathConstants.STRING);

    System.out.println(address);
}
```

In this example, the email expression can be reused on each customer. The customer selection expression is compiled inline because it is used only once; if it is also run repeatedly, keep a separate XPathExpression.

Ensure the context node has a structure compatible with the relative expression.

## 11. Namespaces Must Be Configured Before Compiling

When XML uses namespaces, XPath expressions must reference namespaces using prefixes mapped via `NamespaceContext`:

```xml
<catalog xmlns="urn:example:catalog">
    <book>
        <title>Java</title>
    </book>
</catalog>
```

The prefix in XPath is chosen by the application and does not have to match the prefix or default namespace in the XML:

The DOM must also be parsed in namespace-aware mode. If `DocumentBuilderFactory` does not enable `setNamespaceAware(true)`, nodes may lack the namespace URIs required for prefixed expressions to match properly.

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;

NamespaceContext namespaceContext = new NamespaceContext() {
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
        return null;
    }

    public Iterator getPrefixes(String namespaceURI) {
        List prefixes = new ArrayList();
        String prefix = getPrefix(namespaceURI);
        if (prefix != null) {
            prefixes.add(prefix);
        }
        return prefixes.iterator();
    }
};

xpath.setNamespaceContext(namespaceContext);

XPathExpression title = xpath.compile("/c:catalog/c:book/c:title");
```

The NamespaceContext example uses raw collections to keep Java 5-compatible syntax; new code can use generic `Iterator<String>` and `List<String>`.

## 12. XML Default Namespaces Do Not Automatically Apply to XPath

A common mistake is writing unprefixed XPath even though XML elements belong to a default namespace:

```xml
<catalog xmlns="urn:example:catalog">
    <book/>
</catalog>
```

The expression `/catalog/book` does not select elements in the namespace above under XPath 1.0 rules. Unprefixed names in XPath are interpreted as names with no namespace.

An application-chosen prefix must be mapped:

```java
xpath.setNamespaceContext(namespaceContext);

XPathExpression books =
        xpath.compile("/c:catalog/c:book");
```

This is one reason namespace configuration must be set before compiling and is treated as part of the expression configuration.

## 13. Variable Resolvers Help Reuse Expressions Safely

If filtering by a value is needed, do not concatenate input strings into XPath. Use XPath variables and `XPathVariableResolver`:

```java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPathVariableResolver;

final String requiredStatus = "active";

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("status".equals(name.getLocalPart())) {
            return requiredStatus;
        }
        throw new IllegalArgumentException("Unknown XPath variable: " + name);
    }
});

XPathExpression byStatus =
        xpath.compile("/users/user[@status=$status]");
```

The resolver returns the Java value for the `$status` variable during evaluation. The value is treated as data and is not re-parsed as XPath syntax. This helps avoid XPath injection caused by untrusted string concatenation.

The resolver must be configured before compiling. Do not change the resolver or namespace configuration after compiling expecting the compiled expression to update; create a new XPath and compile a new expression when the static context changes.

## 14. Dynamic Variables per Evaluation

JAXP XPath 1.0 does not provide direct variable parameters on the `evaluate` method. Variable values are supplied through the resolver attached to XPath when compiling.

If each evaluation needs different variable values, a resolver with controlled state can be designed, but state must not be mutated while an evaluation is running. Since XPathExpression is not thread-safe, a simpler and safer approach is usually to create a separate resolver/XPathExpression per task or per value configuration.

Do not concatenate values into the expression to simulate parameter binding. If an expression with a different static context is genuinely needed, compile a corresponding expression and manage its lifecycle/cache clearly.

## 15. Function Resolvers and Extension Functions

`XPath.setXPathFunctionResolver` allows providing extension functions for namespaces/functions supported by the engine:

```java
import java.util.List;
import javax.xml.namespace.QName;
import javax.xml.xpath.XPathFunction;
import javax.xml.xpath.XPathFunctionResolver;

xpath.setXPathFunctionResolver(new XPathFunctionResolver() {
    public XPathFunction resolveFunction(
            QName functionName, int arity) {
        if ("urn:example:catalog".equals(
                functionName.getNamespaceURI())
                && "trimCode".equals(
                        functionName.getLocalPart())
                && arity == 1) {
            return new XPathFunction() {
                public Object evaluate(List arguments) {
                    String value = String.valueOf(arguments.get(0));
                    return value.trim();
                }
            };
        }
        return null;
    }
});

xpath.setNamespaceContext(namespaceContext);

XPathExpression normalized =
        xpath.compile("c:trimCode(string(@code))");
```

This is a provider- and configuration-dependent extension mechanism. Not every engine or environment supports the same set of extension functions. The resolver must be configured before compile; only enable necessary functions and do not let untrusted expressions call functions with system access permissions.

## 16. Compile Errors and Evaluate Errors Are Two Different Stages

`XPath.compile(String)` can throw `XPathExpressionException` when an expression has invalid syntax or cannot be compiled:

```java
try {
    XPathExpression expression = xpath.compile(
            "/catalog/book[");
} catch (XPathExpressionException e) {
    // Biểu thức XPath không hợp lệ.
}
```

Evaluate can also throw XPathExpressionException when the engine cannot execute the expression on the context or a resolver encounters an error. Therefore you must distinguish:

- Compile error: the expression is rejected.
- Evaluate error: the expression was compiled, but execution failed.
- Empty result: the expression is valid, but no matching nodes were found.
- Scalar false/empty/zero value: a valid result according to the return type, not a compile error.

Do not catch all exceptions and turn them into empty results; doing so hides syntax errors, data errors, and configuration errors.

## 17. Reuse Does Not Mean Thread-Safe

Neither `XPath` nor `XPathExpression` is guaranteed to be thread-safe or reentrant under the JAXP contract. Do not use a single instance concurrently to configure, compile, or evaluate from multiple threads; in particular, do not call evaluate concurrently on the same XPathExpression.

A simple strategy is for each thread to keep its own expression:

```java
private static final ThreadLocal<XPathExpression> EXPRESSION =
        new ThreadLocal<XPathExpression>() {
            protected XPathExpression initialValue() {
                try {
                    XPath xpath = XPathFactory.newInstance().newXPath();
                    return xpath.compile("/catalog/book/title");
                } catch (XPathExpressionException e) {
                    throw new IllegalStateException(e);
                }
            }
        };

static String findTitle(Document document)
        throws XPathExpressionException {
    return (String) EXPRESSION.get().evaluate(
            document, XPathConstants.STRING);
}
```

This pattern compiles once per thread and reuses sequentially within that thread. With an executor that has many workers, the number of created expressions corresponds to the number of threads using ThreadLocal.

You must also ensure the DOM Document is not modified concurrently while another thread is evaluating. Thread-safety of an expression does not automatically make the DOM thread-safe.

## 18. Creating Expressions per Request or per Worker

Common lifecycle management options:

| Management approach | When suitable | Notes |
|---|---|---|
| Compile on every call | Few queries or constantly changing expressions | Simple, but pays compile cost |
| Keep one expression and evaluate sequentially | One thread owns the expression | Easy to reuse |
| ThreadLocal expression | Multiple workers running in parallel | Each thread has its own instance |
| Expression pool | Explicit acquire/release management | More complex; no concurrent sharing |
| Expression cache | Many requests using the same configuration | Key must include static context; must limit size |

Do not use a single static XPathExpression for all concurrent requests just because the expression does not change.

If using a lock to serialize evaluate on one instance, consider contention. Creating instances per worker is usually easier to control.

## 19. Expression Caches Must Account for Static Context

If a cache only uses the XPath string as the key, it can mistakenly return an expression compiled with a different namespace or resolver.

A proper cache must account for at least:

- Expression string.
- Namespace mapping.
- Variable resolver configuration.
- Function resolver configuration.
- Provider/object model and settings affecting compilation.

Resolvers with dynamic state make caching harder to control. Prefer immutable resolvers and cache by a deterministic configuration. A cache needs a size limit or eviction to prevent dynamic expressions from growing memory unboundedly.

Do not cache XPathExpression objects and share them across threads. You can cache factory/configuration or cache per thread depending on requirements and provider characteristics, but each expression must have a clear owner.

## 20. Compiling Fixed Expressions into Constants with an Appropriate Lifecycle

For single-threaded applications or components that only process sequentially, expressions can be initialized when creating the component:

```java
public final class CatalogQueries {
    private final XPathExpression bookTitles;

    public CatalogQueries() {
        try {
            XPath xpath = XPathFactory.newInstance().newXPath();
            bookTitles = xpath.compile("/catalog/book/title/text()");
        } catch (XPathExpressionException e) {
            throw new IllegalStateException(
                    "Cannot compile catalog XPath", e);
        }
    }

    public NodeList findTitles(Document document)
            throws XPathExpressionException {
        return (NodeList) bookTitles.evaluate(
                document, XPathConstants.NODESET);
    }
}
```

This class is only suitable if the instance is used sequentially. If CatalogQueries is shared across multiple threads, create separate expressions per thread/request or synchronize access.

Compiling in the constructor helps detect expression errors early when the component is initialized, instead of waiting until the first request.

## 21. XPathExpression Does Not Cache Results and Does Not Freeze DOM

Compiling an expression only prepares how the expression is evaluated. It does not save a snapshot of the document and does not retain previous query results.

Example:

```java
XPathExpression names =
        xpath.compile("/users/user/name/text()");

NodeList before = (NodeList) names.evaluate(
        document, XPathConstants.NODESET);

// Ứng dụng thêm một user vào DOM tại đây.

NodeList after = (NodeList) names.evaluate(
        document, XPathConstants.NODESET);
```

The later evaluation queries the DOM tree at that point in time. The result can differ if the DOM has changed.

Do not confuse XPathExpression with a compiled query that caches results. If result caching is needed, the application must define keys, invalidation, and consistency when XML data changes.

## 22. Protecting Input XML Before Running XPath

XPath evaluates on already-parsed XML. XXE and entity expansion risks lie primarily in the parser that creates the DOM, and are not solved merely by compiling XPath or enabling secure processing on the XPath engine.

When parsing untrusted XML, configure the parser to disable DTD/external entities according to provider capabilities and fail closed if security requirements are not supported:

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;

static DocumentBuilderFactory secureFactory()
        throws ParserConfigurationException {
    DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

    factory.setNamespaceAware(true);
    factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
    factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl", true);
    factory.setFeature(
            "http://xml.org/sax/features/external-general-entities", false);
    factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities", false);
    factory.setXIncludeAware(false);
    factory.setExpandEntityReferences(false);

    return factory;
}
```

Some feature URIs depend on the parser/provider; `setXIncludeAware(false)` may also not be supported by a provider. If a required configuration throws ParserConfigurationException or UnsupportedOperationException, do not silently ignore it when processing untrusted data. Check the documentation of the deployed parser.

After parsing safely, use XPathExpression on the DOM. Do not view XPath compilation as a barrier replacing XML parser hardening.

## 23. Avoiding XPath Injection and Untrusted Expressions

Do not concatenate input directly into the expression string:

```java
// Không an toàn khi userInput chứa dấu nháy hoặc cú pháp XPath.
String query = "/users/user[name='" + userInput + "']";
XPathExpression expression = xpath.compile(query);
```

Use XPath variables:

```java
xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("name".equals(name.getLocalPart())) {
            return userInput;
        }
        throw new IllegalArgumentException("Unknown XPath variable: " + name);
    }
});

XPathExpression expression =
        xpath.compile("/users/user[name=$name]");
```

The resolver turns the input value into expression data, not syntax. However, users should not be allowed to submit arbitrary full XPath expressions if the application does not want them querying out-of-scope data parts. Restrict expressions and context according to access permissions.

## 24. Limitations of Built-In JAXP XPath

The `javax.xml.xpath` API in the JDK provides the XPath 1.0 model. Do not assume that an XPath 2.0/3.1 expression or a specific library's feature will run on the default JAXP provider.

Some differences to know:

- XPath 1.0 has the types node-set, string, number, and boolean.
- Functions and syntax of XPath 2.0/3.1 are not available by default.
- Extension functions depend on the provider.
- NamespaceContext and resolvers must be configured according to the JAXP API.
- Internal engine optimization behavior can differ between providers.

If product requirements go beyond XPath 1.0, choose an engine that supports the desired version, and check its license, maintenance, and JAXP integration capabilities. Do not assume upgrading the JDK automatically upgrades the default XPath language.

## 25. Common Pitfalls

| Error | Consequence | Fix |
|---|---|---|
| Recompiling the same expression in a loop | Repeated parse/compile cost | Compile once then evaluate multiple times |
| Using the same XPathExpression concurrently across threads | Race conditions or undefined behavior | Separate instance per thread/request |
| Caching only by expression string | Using wrong namespace/resolver context | Cache key includes static context |
| Configuring namespaces after compiling | Compiled expression does not use the new configuration as expected | Configure before compiling |
| Using unprefixed names with an XML default namespace | Elements not found | Register a prefix in NamespaceContext |
| Concatenating input into XPath | XPath injection or quote errors | Use XPathVariableResolver |
| Confusing compile with result caching | Expecting old results to be reused automatically | Re-evaluate on the current context |
| Reading NODESET then casting to Node | ClassCastException | Choose the right XPathConstants |
| Using String expecting XML serialization | Receives string-value instead of markup | Retrieve Node/NodeList and serialize separately |
| Ignoring XPathExpressionException | Hides syntax or evaluation errors | Handle compile/evaluate separately |
| Using XPath to protect XML from XXE | XML parser can still load external entities | Harden DocumentBuilderFactory |
| Assuming JDK has XPath 2.0/3.1 | Compile errors or missing functions | Choose an engine with explicit support |
| Using a once-compiled expression as a multi-threaded singleton | Violates thread-safety constraints | ThreadLocal, pool, or separate instances |

## 26. Hands-on Practice

**Context:** A service receives many XML documents sharing the same schema and frequently queries customer codes, order status, and product lists.

### Exercise A — Compile and reuse

1. Create XPathFactory and XPath.
2. Compile an expression to fetch order codes.
3. Evaluate the expression across multiple Documents.
4. Count the number of compiles and evaluates.
5. Explain which part of the work is reused and which part still runs again.

### Exercise B — Result types

1. Use NODESET to fetch the list of orders.
2. Use STRING to fetch a single code.
3. Use NUMBER to count or convert numbers.
4. Use BOOLEAN to check a condition.
5. Compare evaluate(Object) with evaluate(Object, XPathConstants.STRING).

### Exercise C — Namespaces and variables

1. Create XML with a default namespace.
2. Configure NamespaceContext with an application-chosen prefix.
3. Compile a prefixed expression.
4. Configure XPathVariableResolver and filter by status.
5. Test input containing quotes to verify there is no XPath string concatenation.

### Exercise D — Thread safety and caching

1. Test sequential evaluation on one expression.
2. Create separate expressions for each worker.
3. Do not share expressions concurrently between threads.
4. Design a cache that includes namespace mapping in the key.
5. Measure compile/evaluate with a representative number of documents.

### Exercise E — Secure XML and errors

1. Parse XML with DTD/external entities disabled.
2. Test XML containing DOCTYPE and verify the parser rejects it according to policy.
3. Test a syntactically invalid expression to catch compile errors.
4. Test a valid expression that finds no nodes.
5. Distinguish parser errors, compile errors, evaluate errors, and empty results.

**Completion criteria:** compile XPath once and reuse sequentially properly, choose the right return type, configure namespaces/variables before compile, avoid concurrent expression sharing, understand XPath 1.0 limitations, and protect the input XML parser.

## 27. Key Takeaways

- `XPath.compile(String)` compiles an expression into an `XPathExpression` for reuse.
- Compiling once avoids re-parsing the expression; each evaluation still runs on the XML context passed in.
- `XPathExpression.evaluate(Object, QName)` supports NODESET, NODE, STRING, NUMBER, and BOOLEAN.
- `evaluate(Object)` returns String; this is the XPath string-value, not XML serialization.
- Reusing an expression across multiple Documents or Nodes sequentially is supported.
- Configure NamespaceContext, XPathVariableResolver, and XPathFunctionResolver before compiling.
- XPath prefixes are chosen by the application; an XML default namespace does not automatically apply to unprefixed XPath names.
- Use XPath variables instead of concatenating user data into expressions.
- XPathExpression is not guaranteed to be thread-safe or reentrant; create separate instances per thread/request or serialize access.
- The DOM passed in must also be managed safely if multiple threads access or modify it concurrently.
- Expression caches must account for static context and have size limits.
- Compiling does not cache results and does not freeze the DOM.
- Harden the XML parser against XXE; XPath does not replace parser security.
- Built-in JAXP XPath in Java provides XPath 1.0; XPath 2.0/3.1 requires a separate engine.
- `javax.xml.xpath` is an API from Java 5 and still applies in modern Java.

### Standard References

- [Java SE API — XPath](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPath.html)
- [Java SE API — XPathExpression](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPathExpression.html)
- [Java SE API — XPathFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPathFactory.html)
- [Java SE API — XPathConstants](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPathConstants.html)
- [Java SE API — NamespaceContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/namespace/NamespaceContext.html)
- [Java SE API — DocumentBuilderFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html)
- [W3C — XML Path Language (XPath) 1.0](https://www.w3.org/TR/1999/REC-xpath-19991116/)
