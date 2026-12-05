# XPath Variables via XPathVariableResolver

## 1. Why Is XPathVariableResolver Needed?

An XPath expression often has a fixed structure but needs to receive data that changes with each query. For example, an application searches for books by a user-entered title or filters orders by a value threshold.

`XPathVariableResolver` is a JAXP callback for providing values for variables that appear in an XPath expression. Instead of concatenating data into the expression string, the application writes the expression with variables such as `$wantedTitle` or `$minimumPrice` and lets the resolver return the corresponding value.

This approach brings three benefits:

- Keeps XPath expressions stable, readable, and compilable for reuse.
- Passes data as typed values, without turning data into XPath syntax.
- Reduces the risk of XPath injection caused by directly concatenating input into the expression.

`XPathVariableResolver` belongs to the `javax.xml.xpath` package, was introduced in Java 5, and remains the standard API in modern JAXP. This lesson focuses on how to map variable names, value types, resolver lifecycle, handling non-existent variables, and security limitations. The examples use Java 5 syntax.

## 2. Variables in XPath Expressions

In XPath 1.0, variables are written with a dollar sign before the name:

```text
$variableName
$minimumPrice
$q:customerId
```

Variables can appear in predicates, comparisons, functions, and logical expressions:

```xpath
/catalog/book[price >= $minimumPrice]
/catalog/book[title = $wantedTitle]
/catalog/book[@id = $bookId]
/catalog/book[position() = $wantedPosition]
count(/catalog/book[price >= $minimumPrice])
```

A variable name is a QName. If there is a prefix, the prefix must be mapped via `NamespaceContext` just like how XPath resolves element and attribute names.

A variable is not a text snippet inserted into the expression. The resolver returns a data value so the XPath engine performs comparisons or conversions according to XPath rules.

### 2.1. Variables Differ from Functions and Node Names

The following syntaxes have different meanings:

| Syntax | Meaning |
| --- | --- |
| `$name` | References a variable named name |
| `name()` | Calls a function named name |
| `/catalog/book` | Selects book nodes under catalog |
| `@id` | Selects the id attribute |
| `contains(title, $keyword)` | Calls the contains function with the variable value |

The resolver only provides values for variables. It does not replace element names, attribute names, operators, axes, or function names in the expression structure.

If the application needs to select a different field per request, map that choice through an allowlist of predefined expressions. Do not take an arbitrary XPath snippet from a request and treat the variable resolver as a sandbox mechanism.

## 3. Role and Contract of XPathVariableResolver

The interface has one method:

```java
public interface XPathVariableResolver {
    Object resolveVariable(QName variableName);
}
```

When an XPath expression references a variable, the engine uses the configured resolver to look up the value by `QName`.

Points to remember:

- `variableName` is the full name of the variable as a QName.
- The resolver returns an object representing the variable value.
- Returning `null` means the variable is unresolved; during evaluation, JAXP throws `XPathExpressionException`.
- The variable value must not change during a single expression evaluation.
- The same expression can be evaluated multiple times with different variable values between evaluations.

`XPathVariableResolver` has no method to register a list of variables. The application itself decides which variables exist and how to map each QName to a value.

## 4. Configuring the Resolver Before Compiling

Create an `XPath` from `XPathFactory`, set the resolver, and only then compile the expression:

```java
XPathFactory factory = XPathFactory.newInstance();
XPath xpath = factory.newXPath();

xpath.setXPathVariableResolver(
        new XPathVariableResolver() {
            public Object resolveVariable(QName variableName) {
                if ("minimumPrice".equals(
                        variableName.getLocalPart())) {
                    return Double.valueOf(30.0);
                }

                return null;
            }
        }
);

XPathExpression expression = xpath.compile(
        "/catalog/book[price >= $minimumPrice]"
);
```

`XPath.compile()` uses the resolver in effect at compile time. Therefore, configure the resolver before compiling an expression containing variables. A compiled expression retains the resolver configuration bound at compile time; changing the resolver on the XPath object afterward is not a reliable way to change the resolver of an older expression.

When a different resolver policy is needed, create and compile a new expression with the corresponding configuration.

### 4.1. Missing Resolver or Non-Existent Variable

If an expression contains a variable but XPath has no resolver, or the resolver returns `null` for the requested variable, evaluation throws `XPathExpressionException`.

Example of a resolver that does not recognize the variable:

```java
XPath xpath = XPathFactory.newInstance().newXPath();

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/catalog/book[price >= $minimumPrice]"
);

// evaluate sẽ thất bại vì resolver không cung cấp minimumPrice.
```

Do not use `null` to represent an empty string, the number zero, or boolean false. Return the actual value instead:

- Empty string: `""`.
- Number zero: `Double.valueOf(0.0)`.
- Boolean false: `Boolean.FALSE`.
- Empty node-set: an empty `NodeList` suitable for the object model.

If a required variable is missing, let the error surface clearly and handle it at the calling layer. Do not silently substitute a default value that could alter the meaning of the query.

## 5. QName: Resolving the Variable Name Correctly

The parameter of `resolveVariable` is `QName`, not a simple variable name string. A QName has a namespace URI, a local part, and optionally a prefix.

For a variable without a namespace:

```java
QName minimumPriceName = new QName(
        "",
        "minimumPrice"
);
```

QName can be compared directly:

```java
private static final QName MINIMUM_PRICE =
        new QName("", "minimumPrice");

public Object resolveVariable(QName variableName) {
    if (MINIMUM_PRICE.equals(variableName)) {
        return Double.valueOf(30.0);
    }

    return null;
}
```

Prefer comparing with `QName.equals()` rather than comparing only the local part. Two variables with the same local part but different namespace URIs are two different variables.

### 5.1. Prefix Is an Alias; Namespace URI Identifies the Name

Suppose the expression uses `$q:minimumPrice` and the namespace context maps prefix `q` to `urn:example:query`. The resolver receives a QName with the corresponding namespace URI and local part:

```java
QName minimumPriceName = new QName(
        "urn:example:query",
        "minimumPrice"
);
```

The resolver should not depend on the prefix written in the expression. Two different prefixes mapped to the same namespace URI represent the same expanded name.

### 5.2. Configuring NamespaceContext for Prefixed Variables

```java
xpath.setNamespaceContext(new NamespaceContext() {
    public String getNamespaceURI(String prefix) {
        if ("q".equals(prefix)) {
            return "urn:example:query";
        }

        if (XMLConstants.XML_NS_PREFIX.equals(prefix)) {
            return XMLConstants.XML_NS_URI;
        }

        return XMLConstants.NULL_NS_URI;
    }

    public String getPrefix(String namespaceURI) {
        if ("urn:example:query".equals(namespaceURI)) {
            return "q";
        }
        return null;
    }

    public Iterator getPrefixes(String namespaceURI) {
        List prefixes = new ArrayList();

        if ("urn:example:query".equals(namespaceURI)) {
            prefixes.add("q");
        }

        return prefixes.iterator();
    }
});

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        QName expected = new QName(
                "urn:example:query",
                "minimumPrice"
        );

        if (expected.equals(variableName)) {
            return Double.valueOf(30.0);
        }

        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/catalog/book[price >= $q:minimumPrice]"
);
```

In a complete class, add imports for `NamespaceContext`, `XMLConstants`, `Iterator`, `List`, and `ArrayList`. The example uses a raw collection in the `getPrefixes` method for compatibility with Java 5 syntax; generics can be declared when stricter type checking is desired.

XML's default namespace does not automatically apply to unprefixed variables. An unprefixed variable name has an empty namespace URI; a prefixed variable name must be mapped using XPath's namespace context.

## 6. Commonly Returned Value Types

The resolver returns `Object`, but the value must match the object model and the XPath engine. For JAXP XPath 1.0 over DOM, common types include:

| Java Type | Role in XPath |
| --- | --- |
| `String` | String value |
| `Boolean` | Boolean value |
| `Double` | XPath number value |
| `Node` | Single node |
| `NodeList` | Node-set |

Use `Double` for numeric values rather than returning `Integer` or `BigDecimal` by default. XPath 1.0 uses a floating-point number model; providers may reject objects that are not of a supported type.

`XPathConstants.STRING`, `NUMBER`, `BOOLEAN`, `NODE`, and `NODESET` are return types of the evaluate call. They are not variable name types and are not passed into the resolver.

### 6.1. Passing Strings

```java
final String wantedTitle = "XML Processing";

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        if ("wantedTitle".equals(variableName.getLocalPart())) {
            return wantedTitle;
        }
        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/catalog/book[title = $wantedTitle]"
);
```

String values are preserved even when containing single quotes, double quotes, or special characters. The XPath engine treats it as a string value and does not re-parse it as expression syntax.

### 6.2. Passing Numbers

```java
final Double minimumPrice = Double.valueOf(25.50);

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        if ("minimumPrice".equals(variableName.getLocalPart())) {
            return minimumPrice;
        }
        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/catalog/book[price >= $minimumPrice]"
);
```

If the data source is a string, parse and validate the number before passing it to the resolver. Do not let malformed data silently turn into an unintended filter threshold.

### 6.3. Passing Booleans

```java
final Boolean includeArchived = Boolean.FALSE;

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        if ("includeArchived".equals(variableName.getLocalPart())) {
            return includeArchived;
        }
        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/records/record[not(@archived = 'true') or $includeArchived]"
);
```

A boolean variable is used as a logical value. Do not pass the string `"false"` if the intent is boolean false, because string and boolean are two different data types.

### 6.4. Passing Node or NodeList

In a DOM application, a resolver can also supply a node or node-set as a variable value if the provider supports the corresponding object model.

Conceptual example:

```java
final Node selectedCategory = categoryNode;

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        if ("categoryNode".equals(variableName.getLocalPart())) {
            return selectedCategory;
        }
        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/catalog/book[category = $categoryNode]"
);
```

When passing a node or NodeList, ensure they belong to a compatible object model and are not modified while the expression is being evaluated. If only text comparison is needed, passing a String is usually simpler and easier to control.

## 7. Practical Example: Searching Books by User Input

Suppose a user enters a title that may contain quotes. You should not build the expression by string concatenation:

```java
String userTitle = "O'Reilly XML";

String unsafeExpression =
        "/catalog/book[title = '" + userTitle + "']";
```

This concatenation approach can cause syntax errors when the data contains quotes. If the input is crafted intentionally, it can also alter the structure of the XPath condition.

Using a variable:

```java
final String userTitle = "O'Reilly XML";

XPath xpath = XPathFactory.newInstance().newXPath();

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        if ("title".equals(variableName.getLocalPart())) {
            return userTitle;
        }
        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/catalog/book[title = $title]"
);

NodeList matches = (NodeList) expression.evaluate(
        document,
        XPathConstants.NODESET
);
```

The string is passed as data. Quotes inside `userTitle` cannot close the expression's string literal because the expression was compiled with a separate variable reference.

### 7.1. Comparing Multiple Fields

Multiple variables can be used in the same expression:

```java
final String wantedCategory = "technology";
final Double minimumPrice = Double.valueOf(20.0);

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        String localName = variableName.getLocalPart();

        if ("category".equals(localName)) {
            return wantedCategory;
        }

        if ("minimumPrice".equals(localName)) {
            return minimumPrice;
        }

        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/catalog/book[category = $category and price >= $minimumPrice]"
);
```

The resolver also needs to check the namespace URI if the expression uses namespaces. In an unprefixed example, the variables belong to the empty namespace.

## 8. Changing Values Between Evaluations

A compiled expression can be evaluated multiple times. The resolver can supply different values between evaluations, provided each variable's value does not change during a single evaluation.

Example of a resolver reading a snapshot of current values:

```java
final Map<String, Object> currentValues =
        new HashMap<String, Object>();

currentValues.put("minimumPrice", Double.valueOf(20.0));

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        return currentValues.get(variableName.getLocalPart());
    }
});

XPathExpression expression = xpath.compile(
        "/catalog/book[price >= $minimumPrice]"
);

// Trước lần evaluate thứ nhất, minimumPrice là 20.0.
NodeList firstResult = (NodeList) expression.evaluate(
        document,
        XPathConstants.NODESET
);

// Cập nhật giữa hai lần evaluate, không cập nhật trong lúc evaluate.
currentValues.put("minimumPrice", Double.valueOf(40.0));

NodeList secondResult = (NodeList) expression.evaluate(
        document,
        XPathConstants.NODESET
);
```

This example snippet illustrates the ability to change between two evaluations. In a multithreaded application, do not share a mutable map without synchronization. It is better to create a resolver bound to an immutable snapshot for each request or protect the entire update-and-evaluate cycle with an appropriate synchronization mechanism.

### 8.1. Do Not Change Values During a Single Evaluation

JAXP requires that a variable's value does not change during a single expression evaluation. A resolver should not return mutable objects and then modify them while the engine is reading them.

Safe practices:

- Create a data snapshot before evaluating.
- Return immutable String, Boolean, or Double when possible.
- Do not modify a DOM node used as a variable during evaluation.
- Do not read data from a source that may change between resolver calls within the same evaluation.

## 9. Configuration Scope and Resolver Lifecycle

`XPathVariableResolver` is attached to an `XPath` object via `setXPathVariableResolver`. The active resolver is used when compiling an expression that contains variables.

Therefore, organize the lifecycle in order:

1. Create XPath.
2. Set NamespaceContext if variables have prefixes.
3. Set XPathVariableResolver.
4. Compile expression.
5. Evaluate expression.
6. Keep resolver configuration and data stable during evaluation.
7. Create a new expression/resolver if a different configuration is needed.

Do not call `setXPathVariableResolver(null)` to clear the resolver; the API throws `NullPointerException` when null is passed. If a different resolver configuration is needed, create a new XPath object and re-establish the namespace context and resolver before compiling.

### 9.1. Distinguishing the Resolver from Request Data

The resolver is a variable-name mapping mechanism. Request data is the value the resolver supplies. You should not turn the resolver into a place that reads databases, makes HTTP calls, or performs side effects while the XPath engine is evaluating.

Prepare the data, validate types, and check permissions beforehand; the resolver should only return the already-determined value.

## 10. Thread-Safety and Sharing Expressions

`XPath` is neither thread-safe nor reentrant. `XPathExpression` is also neither thread-safe nor reentrant. Because the resolver is tied to the evaluation process, sharing a mutable resolver can also mix up values across requests.

Common options:

- Create XPath, resolver, and expression per request.
- Create a separate set per thread if the lifecycle and data are clearly managed.
- If sharing is unavoidable, synchronize all operations on XPathExpression and the resolver state, not just the individual map.

Do not use a singleton resolver holding user A's current variables and then update it to user B while A's expression may still be running. This is a cross-request data leak bug, not merely a performance issue.

## 11. Security: Variable Binding Is Not a Sandbox

Using variables prevents input data from being interpreted as XPath syntax when the expression is controlled by the application. However, a variable resolver is not a sandbox for untrusted expressions.

Maintain the following boundaries:

- Expressions should be defined by the application or selected from an allowlist.
- Do not let users submit arbitrary full expressions unless there is a dedicated permission model.
- Only provide the variables that the expression is allowed to access.
- Do not return secret data or objects that could escalate access.
- Do not register extension functions with side effects for untrusted expressions.
- Configure the XML parser separately to prevent XXE; the variable resolver does not address parser risks.

If users are allowed to choose criteria, let them pick an allowlisted field code and map it to a fixed expression. Do not concatenate arbitrary field names, operators, or axes into the expression.

### 11.1. Variables Do Not Replace Permission Checks

For example, the resolver may return the ID of the currently logged-in customer. That alone does not guarantee the query can only read that customer's data. The application must still check permissions at the business layer and ensure the document context does not contain data beyond what the user is permitted to access.

## 12. Common Mistakes and How to Handle Them

| Mistake | Consequence | How to Handle |
| --- | --- | --- |
| Concatenating input into the XPath string | Quote errors or XPath injection | Use variables and a resolver |
| Forgetting to configure a resolver | Evaluating an expression with variables fails | Set the resolver before compiling |
| Returning null for a required variable | JAXP throws XPathExpressionException | Validate variables and supply a value |
| Using null for an empty string | The variable is treated as unresolved | Return an empty string |
| Comparing only localPart | Confuses variables in different namespaces | Compare the full QName |
| Using a prefix without configuring NamespaceContext | QName in the expression is not resolved properly | Map the prefix to the namespace URI |
| Returning Integer or BigDecimal without checking the provider | The variable type may not be supported | Use Double for XPath number |
| Thinking XPathConstants.NUMBER is a variable type | Confuses result type with resolver value | Use Double as the numeric value |
| Changing the resolver after compile and expecting the old expression to change | The expression remains bound to the compile-time resolver | Compile a new expression with the new resolver |
| Changing values during a single evaluation | Violates the stable variable contract | Use an immutable snapshot |
| Sharing XPathExpression across threads | Race conditions and unstable results | Create separate instances or synchronize |
| Treating the variable resolver as a sandbox | Untrusted expressions can still query unintended data | Restrict expressions and access permissions |
| Putting side effects into the resolver | Unpredictable evaluation; repeated calls may trigger side effects | Prepare data beforehand and have the resolver only look up |
| Using XPath number for exact money | Loss of decimal precision | Read text and process with BigDecimal in the business layer |

## 13. Complete Example: Finding Books Using Two Variables

The following example creates XML in memory, parses it into DOM, sets up a resolver for category name and minimum price, compiles the expression, and retrieves matching nodes.

```java
import java.io.StringReader;
import javax.xml.namespace.QName;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import javax.xml.xpath.XPathVariableResolver;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;
import org.xml.sax.InputSource;

public class XPathVariableDemo {

    public static void main(String[] args) throws Exception {
        String xml =
                "<catalog>"
                + "<book>"
                + "<title>Java Basics</title>"
                + "<category>technology</category>"
                + "<price>29.50</price>"
                + "</book>"
                + "<book>"
                + "<title>XML Guide</title>"
                + "<category>technology</category>"
                + "<price>18.00</price>"
                + "</book>"
                + "<book>"
                + "<title>History Notes</title>"
                + "<category>history</category>"
                + "<price>45.00</price>"
                + "</book>"
                + "</catalog>";

        DocumentBuilderFactory documentFactory =
                DocumentBuilderFactory.newInstance();

        DocumentBuilder documentBuilder =
                documentFactory.newDocumentBuilder();

        Document document = documentBuilder.parse(
                new InputSource(new StringReader(xml))
        );

        final String wantedCategory = "technology";
        final Double minimumPrice = Double.valueOf(20.0);

        XPath xpath = XPathFactory.newInstance().newXPath();

        xpath.setXPathVariableResolver(
                new XPathVariableResolver() {
                    public Object resolveVariable(QName variableName) {
                        String localName = variableName.getLocalPart();

                        if ("category".equals(localName)) {
                            return wantedCategory;
                        }

                        if ("minimumPrice".equals(localName)) {
                            return minimumPrice;
                        }

                        return null;
                    }
                }
        );

        XPathExpression expression = xpath.compile(
                "/catalog/book[category = $category"
                + " and price >= $minimumPrice]"
        );

        NodeList matches = (NodeList) expression.evaluate(
                document,
                XPathConstants.NODESET
        );

        for (int i = 0; i < matches.getLength(); i++) {
            String title = xpath.evaluate(
                    "title",
                    matches.item(i)
            );

            System.out.println(title);
        }
    }
}
```

The result is books in the technology category priced 20 or higher. The expression is compiled once; the category and minimumPrice data are supplied by the resolver by variable name.

The example uses internal XML to demonstrate variables. When parsing XML from external sources, configure the parser securely according to the application's JAXP policy.

## 14. Testing XPathVariableResolver

Both valid and error cases should be tested:

1. String variable with a normal value.
2. String containing single quotes, double quotes, and special characters.
3. Double variable with zero, negative, and positive values.
4. Boolean variables true and false.
5. Non-existent variable causing evaluation to report an error.
6. Resolver returning null for a referenced variable.
7. Two QNames with the same local part but different namespace URIs.
8. Different prefixes with the same namespace URI.
9. Value changing between two evaluations.
10. Value remaining unchanged during a single evaluation.
11. Multiple concurrent requests not sharing mutable state.
12. Fixed expression not being replaced by user input.

Do not only check the result of one expression; verify that the resolver does not accidentally return the same variable for QNames in different namespaces.

## 15. Pre-Deployment Checklist

- Is the expression controlled by the application or selected from an allowlist?
- Is dynamic input passed via variables rather than string concatenation?
- Is the resolver set before compiling?
- Do all referenced variables have non-null values?
- Does the resolver compare full QNames when namespaces are used?
- Do returned values have types compatible with the XPath object model?
- Are variable values stable during a single evaluation?
- Is request data isolated between evaluations?
- Are XPath and XPathExpression shared concurrently in an unsafe way?
- Does the resolver have side effects or unnecessary resource access?
- Is data access permission checked outside the resolver?
- Is the XML parser configured securely separately?
- Are monetary or exact decimal values handled outside XPath number?
- Are strings containing quotes and QNames with different namespaces tested?

## 16. Self-Check Exercises

1. What is the role of XPathVariableResolver?
2. What symbol is an XPath variable written with?
3. What parameter type does resolveVariable receive?
4. Why does the resolver return Object instead of String?
5. Why must the resolver be set before compiling?
6. Which resolver does a compiled expression use?
7. How does JAXP handle a missing resolver?
8. What happens if the resolver returns null for a referenced variable?
9. Why cannot null be used to represent an empty string?
10. What information does a QName contain?
11. Why not compare only localPart when namespaces are present?
12. Which object resolves prefixes in XPath variables?
13. Why does passing data via variables reduce XPath injection?
14. Can variables replace element names or XPath operators?
15. Can variable values change between evaluations?
16. May variable values change during a single evaluation?
17. Why should XPathExpression not be arbitrarily shared across multiple threads?
18. Is XPathVariableResolver a sandbox for user-entered expressions?
19. Which Java type is commonly used to pass a number to XPath 1.0?
20. Why not use XPath number for currency that requires exact decimals?

**Suggested Answers:**

1. Provides values for variables referenced in the expression.
2. Dollar sign, for example `$minimumPrice`.
3. QName.
4. Because a variable can be a string, boolean, number, or node depending on the object model.
5. Expression compilation uses the resolver in effect at compile time.
6. The resolver in effect when that expression was compiled.
7. Evaluation throws XPathExpressionException if the expression references a variable without a resolver.
8. Evaluation throws XPathExpressionException.
9. Null means the variable is unresolved; an empty string is a valid String value.
10. Namespace URI, local part, and an optional prefix.
11. Because the same local part in different namespaces represents two different variables.
12. NamespaceContext.
13. Values are passed as data and are not re-parsed as XPath syntax.
14. No. Variables only supply values; expression structure must be controlled separately.
15. Yes, between evaluations if the resolver provides a new snapshot.
16. No. Values must remain stable during a single evaluation.
17. Because XPathExpression is not thread-safe and a mutable resolver can mix up request data.
18. No. Expressions, resolvers, and data access permissions must be restricted.
19. Double.
20. XPath 1.0 number uses floating-point; handle exact decimals with BigDecimal in the business layer.

## 17. References

- [Java SE API — XPathVariableResolver](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/xpath/XPathVariableResolver.html): QName and variable value resolution contract.
- [Java SE API — XPath](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/xpath/XPath.html): resolver configuration, expression compilation, and variable resolution rules.
- [Java SE API — XPathExpression](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/xpath/XPathExpression.html): evaluating compiled expressions and variable value stability requirements.
- [Java SE API — QName](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/namespace/QName.html): expanded name, namespace URI, and local part.
- [XML Path Language (XPath) 1.0 — W3C](https://www.w3.org/TR/1999/REC-xpath-19991116/): XPath 1.0 variable syntax, expressions, and data type rules.

**Key takeaway:** XPathVariableResolver maps a variable's QName to a typed value. Configure the resolver before compiling, return non-null values for every referenced variable, and keep values stable during each evaluation. Variable binding helps pass data safely into fixed expressions; it does not replace expression allowlists, permission checks, or XML parser protection.
