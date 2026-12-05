# XPathExpressionException and Evaluation Errors

## 1. Why Classify XPath Errors?

JAXP XPath helps applications select nodes and compute values from XML. When an expression has invalid syntax, a namespace is unmapped, a variable has no value, the return type is incompatible, or the input XML is invalid, evaluation can fail.

The `javax.xml.xpath` API was introduced into JAXP in Java 5, and this JAXP standard evaluates XPath 1.0. The exceptions in this lesson remain part of the current API; examples use Java 5-compatible syntax while separately noting parser configurations with newer version milestones.

Java represents most XPath compile/evaluate errors using `XPathExpressionException`. However, not every situation without results is an exception. A valid query can return an empty NodeList, a null Node, an empty string, or Boolean false.

An application needs to distinguish:

- Invalid or unevaluable expressions.
- Unparseable XML.
- XPath provider failing to initialize or configure.
- Expression running successfully but finding no nodes.
- Expression returning a different type than requested by the application.
- Errors in an extension function or resolver.

If all cases are lumped together as “data not found,” the application may hide configuration errors, security errors, or data errors.

## 2. What Is XPathExpressionException?

`javax.xml.xpath.XPathExpressionException` is a checked exception in JAXP, used when an XPath expression cannot be compiled or evaluated according to the API.

Operations that commonly throw this exception:

- `XPath.compile(String)`.
- `XPath.evaluate(String, Object, QName)`.
- `XPath.evaluate(String, InputSource, QName)`.
- `XPathExpression.evaluate(Object, QName)`.
- `XPathExpression.evaluate(InputSource, QName)`.

This class extends `XPathException`, and ultimately `Exception`. Because it is a checked exception, code must catch it or declare `throws`.

~~~java
try {
    XPathExpression expression = xpath.compile("/catalog/book[");
} catch (XPathExpressionException e) {
    // Expression không thể được compile.
    System.err.println(e.getMessage());
}
~~~

Do not catch the exception and silently return an empty result. A compile error is an expression/configuration error and must be handled separately from a situation with no matching nodes.

## 3. Compile-Time Failure and Evaluation-Time Failure

Errors can be divided by phase:

| Phase | Example | Appropriate Action |
| --- | --- | --- |
| Creating XPath engine | Provider not found or provider fails to initialize | Check runtime/deployment |
| Configuring XPath | Feature or resolver is not supported | Check configuration/provider |
| Compiling expression | Invalid XPath syntax, invalid prefix | Fix expression or namespace configuration |
| Evaluating expression | Unresolved variable/function, type conversion error | Check context and resolvers |
| Parsing input XML | Malformed XML or I/O error | Handle data source error |
| Processing result | Caller casts incorrectly or assumes a node exists | Check QName and empty results |

Compiling expressions before handling requests helps detect syntax errors early. However, successful compilation does not guarantee every evaluation will succeed: context, resolvers, data, and return types can still cause errors at runtime.

Some providers may detect certain issues at different phases. Do not rely on every namespace or resolver error necessarily occurring in a single exact phase; handle exceptions at both compile and evaluate.

## 4. Expression Syntax Errors

An XPath expression with invalid syntax is usually detected when calling `compile`:

~~~java
XPath xpath = XPathFactory.newInstance().newXPath();

try {
    xpath.compile("/catalog/book[");
} catch (XPathExpressionException e) {
    reportInvalidConfiguration("catalog-books", e);
}
~~~

Common errors:

- Missing closing bracket.
- Incomplete predicate.
- Misplaced operator.
- Unclosed quote in a string literal.
- Misspelled function name or location path syntax.
- Using XPath 2.0+ syntax on a JAXP XPath 1.0 engine.

Do not build expressions by directly concatenating user data. Use XPath variables to pass values; this avoids quoting errors and reduces the risk of altering expression structure.

## 5. Compile Once to Fail Fast

Fixed expressions should be compiled during application startup or configuration loading:

~~~java
private static XPathExpression compileBooks(XPath xpath)
        throws XPathExpressionException {
    return xpath.compile("/catalog/book[@active='true']");
}
~~~

If compilation fails, the application can refuse to start or mark the configuration invalid rather than waiting until the first request runs to discover the error.

For user- or tenant-configured expressions, do not compile and execute them without controls. Complexity, namespaces, extension functions, and data access permissions must be restricted; do not treat successful compilation as a safety check.

## 6. Errors When Evaluating an Expression

A valid expression can still fail during evaluation due to runtime context or data:

~~~java
try {
    NodeList nodes = (NodeList) expression.evaluate(
            document, XPathConstants.NODESET);
    process(nodes);
} catch (XPathExpressionException e) {
    handleEvaluationFailure(e);
}
~~~

Possible causes include:

- A variable is referenced, but the resolver does not provide a value.
- An extension function does not exist or fails execution.
- The result type cannot be converted to the QName requested by the caller.
- The provider cannot perform an operation in the expression.
- The context object or input source is incompatible with the implementation.

Do not assume every evaluation error is malformed XML. Classify by phase and exception cause to identify where fixes are needed.

## 7. Finding No Nodes Is Not an XPath Error

A valid expression may match no nodes. For a NODESET return type, this is an empty NodeList; for NODE, the result is null.

~~~java
NodeList nodes = (NodeList) xpath.evaluate(
        "/catalog/book[@id='missing']",
        document,
        XPathConstants.NODESET);

if (nodes.getLength() == 0) {
    // Truy vấn thành công nhưng không có node phù hợp.
}
~~~

This is a valid result, not an `XPathExpressionException`. Similarly, a boolean expression can return false; a string expression can return an empty string.

API design must clearly decide whether “no results” is a normal business state or a requirement violation. Do not turn an empty NodeList into a technical error if the contract allows absent data.

## 8. Distinguishing Null NODE from Empty NODESET

Two commonly used QNames have different results:

| Return type | No matching nodes |
| --- | --- |
| `XPathConstants.NODE` | `null` |
| `XPathConstants.NODESET` | NodeList with `getLength() == 0` |

~~~java
Node one = (Node) xpath.evaluate(
        "/catalog/book[@id='missing']",
        document,
        XPathConstants.NODE);

NodeList many = (NodeList) xpath.evaluate(
        "/catalog/book[@id='missing']",
        document,
        XPathConstants.NODESET);

System.out.println(one == null);       // true
System.out.println(many.getLength());  // 0
~~~

Do not call `getNodeName()` on a NODE result before checking for null. Do not access `item(0)` without checking that the NodeList has elements.

These checks are normal result handling, not exception catching.

## 9. Wrong Return Type Is an Evaluation Error

JAXP uses `XPathConstants` to request the result type. For example, the expression `count(...)` returns a number, so if the caller requests NODESET, it cannot be converted to that requested type.

~~~java
try {
    NodeList result = (NodeList) xpath.evaluate(
            "count(/catalog/book)",
            document,
            XPathConstants.NODESET);
} catch (XPathExpressionException e) {
    // Kiểu kết quả không phù hợp với expression.
}
~~~

Standard types:

| Constant | Java Type |
| --- | --- |
| `XPathConstants.NODE` | `Node` |
| `XPathConstants.NODESET` | `NodeList` |
| `XPathConstants.STRING` | `String` |
| `XPathConstants.NUMBER` | `Double` |
| `XPathConstants.BOOLEAN` | `Boolean` |

Choose the QName according to the XPath 1.0 value the expression actually returns. Do not rely on Java casts to turn a Node into a NodeList or a Double into a String; request the right conversion directly at the API.

## 10. XPath 1.0 Conversions Can Return NaN or Empty String

Some results are not exceptions:

- `number('abc')` returns NaN according to XPath 1.0 rules.
- `string(/catalog/missing)` may return an empty string.
- `boolean(/catalog/missing)` returns false.
- `count(/catalog/missing)` returns 0.

~~~java
Double number = (Double) xpath.evaluate(
        "number('abc')", document, XPathConstants.NUMBER);
String text = (String) xpath.evaluate(
        "string(/catalog/missing)", document, XPathConstants.STRING);
Boolean present = (Boolean) xpath.evaluate(
        "boolean(/catalog/missing)", document, XPathConstants.BOOLEAN);

System.out.println(number);  // NaN
System.out.println(text);    // chuỗi rỗng
System.out.println(present); // false
~~~

The application must check for NaN if the number is used in calculations or business decisions. Do not treat NaN as an automatic exception, and do not convert it to 0 by default.

## 11. Unresolved XPath Variables

If an expression uses a variable such as `$id`, the application needs to configure an `XPathVariableResolver`. The resolver must return an appropriate value; if it returns null for an unknown variable, the XPath processor reports an evaluation error under the JAXP contract.

~~~java
xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("id".equals(name.getLocalPart())
                && name.getNamespaceURI().length() == 0) {
            return requestedId;
        }
        return null;
    }
});
~~~

Common variable values include String, Boolean, Double, Node, and NodeList. Choose the type according to the expression's semantics.

Do not return null to represent “no data” if the expression requires a variable value. Define the behavior explicitly: reject the request, supply a valid default value, or design the expression not to reference the variable in that case.

## 12. Extension Functions and XPathFunctionException

JAXP allows registering an `XPathFunctionResolver`. The resolver returns an `XPathFunction` for a QName and arity. The function can throw `XPathFunctionException` if it cannot execute.

~~~java
XPathFunction function = new XPathFunction() {
    public Object evaluate(List args) throws XPathFunctionException {
        if (args.size() != 1) {
            throw new XPathFunctionException("Expected one argument");
        }
        return args.get(0).toString().trim();
    }
};
~~~

Register the function using the resolver before compiling/evaluating expressions that call that function:

~~~java
final XPathFunction trimFunction = function;
xpath.setXPathFunctionResolver(new XPathFunctionResolver() {
    public XPathFunction resolveFunction(QName name, int arity) {
        if ("urn:app".equals(name.getNamespaceURI())
                && "trim".equals(name.getLocalPart())
                && arity == 1) {
            return trimFunction;
        }
        return null;
    }
});
~~~

The expression needs to call the function with a prefix mapped to `urn:app`, for example `app:trim($value)`. The resolver provides the function only for the permitted namespace, local name, and arity.

If the resolver does not provide the requested function, the XPath processor may report `XPathExpressionException`. If the function is called but processing fails, `XPathFunctionException` provides the API way to report the error.

Extension functions increase both capability and attack surface. Do not let untrusted expressions arbitrarily call system functionality, files, networks, or access out-of-scope data.

## 13. Errors from Function Resolver and Variable Resolver

Resolvers are callbacks implemented by the application. They can fail due to configuration, data, or internal code.

Practical rules:

- Return the exact value type the expression expects.
- Do not use null as an ambiguous default value.
- Throw an error with a clear message when resolution fails.
- Do not let resolvers perform unnecessary side effects.
- Restrict permitted namespaces and function/variable names.
- Do not log secrets or full input XML in exception messages.

If a resolver throws RuntimeException, how the provider propagates the error outward may depend on the implementation and call site. Do not rely on a single wrapping pattern; preserve the cause when propagating errors across application layers and test against the target provider.

## 14. XML Parse Errors Differ from XPath Expression Errors

XML must be well-formed before XPath can evaluate on the data tree. If the application parses DOM itself, common exceptions are:

| Exception | Meaning |
| --- | --- |
| `ParserConfigurationException` | Cannot create parser with the requested configuration |
| `SAXException` | Malformed XML or parser encountered an XML error |
| `IOException` | Reading XML source failed |
| `XPathExpressionException` | XPath compile/evaluate failed |

~~~java
Document document;
try {
    DocumentBuilder builder = factory.newDocumentBuilder();
    document = builder.parse(inputStream);
} catch (ParserConfigurationException e) {
    throw new IllegalStateException("Parser configuration failed", e);
} catch (SAXException e) {
    throw new IllegalArgumentException("Invalid XML input", e);
} catch (IOException e) {
    throw new IllegalStateException("Cannot read XML input", e);
}

NodeList nodes = (NodeList) xpath.evaluate(
        "/catalog/book", document, XPathConstants.NODESET);
~~~

If using the `evaluate(InputSource, ...)` overload, the implementation is responsible for parsing the source and may represent errors via `XPathExpressionException`. If parse errors need to be classified independently, parse explicitly with DocumentBuilder first and then evaluate.

## 15. XPathFactory Initialization and Provider Configuration Errors

`XPathFactory.newInstance()` locates a suitable XPath provider. If the provider does not exist or cannot be initialized, the API may throw `XPathFactoryConfigurationException`.

~~~java
XPathFactory factory;

try {
    factory = XPathFactory.newInstance();
} catch (XPathFactoryConfigurationException e) {
    throw new IllegalStateException(
            "No usable XPath provider is available", e);
}
~~~

This error differs from invalid expression syntax. It is usually related to deployment, classpath, service providers, or runtime configuration.

If the application selects a specific provider, verify dependencies and classloaders in the production environment. Do not catch the error and silently fall back to another parser/provider if that change could affect security or semantics.

## 16. Secure Processing and Security Configuration Errors

JAXP XPathFactory can be configured with the secure processing feature:

~~~java
XPathFactory factory = XPathFactory.newInstance();

try {
    factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
} catch (XPathFactoryConfigurationException e) {
    throw new IllegalStateException(
            "XPath secure processing is unavailable", e);
}
~~~

This is a configuration of the XPath processor. It does not replace XML parser security configuration. If the application parses untrusted XML, configure DocumentBuilderFactory/SAX parsers to block external entities and external DTDs according to policy.

If a required security feature is unsupported, do not ignore the exception and continue processing untrusted data as if it were safe. Fail closed or select a verified provider.

## 17. Analyzing Cause and Exception Messages

When catching `XPathExpressionException`, record:

- Logical expression name or configuration code.
- Compile/evaluate phase.
- Context type (Document or Element) if it contains no sensitive data.
- Provider/runtime version when needed for diagnosis.
- Exception cause and stack trace in the appropriate internal log.

`getCause()` is inherited from `Throwable`; its value may be null if the provider did not attach a cause. When a cause is present, preserve it when wrapping the exception so original information is not lost:

~~~java
catch (XPathExpressionException e) {
    Throwable cause = e.getCause();
    if (cause != null) {
        logger.error("Underlying XPath failure", cause);
    } else {
        logger.error("XPath failure without nested cause", e);
    }
    throw new DataAccessException("Cannot evaluate XML query", e);
}
~~~

~~~java
try {
    NodeList nodes = (NodeList) expression.evaluate(
            document, XPathConstants.NODESET);
    return nodes;
} catch (XPathExpressionException e) {
    logger.error("XPath evaluation failed for expressionId=books-by-id", e);
    throw new DataAccessException(
            "Cannot evaluate configured XML query", e);
}
~~~

The example uses `logger` and `DataAccessException` as application types; they do not belong to JAXP. When creating an exception in the business layer, pass the cause so original information is not lost.

Avoid directly logging expressions containing tenant data or sensitive values concatenated into the string. A better approach is a fixed expression plus a variable resolver, logging the expression ID and permitted metadata.

## 18. Distinguishing Exceptions from Programming Errors

Not every error is an `XPathExpressionException`:

- `NullPointerException` can occur when code passes null or uses a null result without checking.
- `ClassCastException` can occur when the caller casts to the wrong return type.
- `IllegalArgumentException` can occur with invalid arguments according to the API.
- `ParserConfigurationException`, `SAXException`, `IOException` belong to the XML creation/parsing step.
- `XPathExpressionException` belongs to XPath compile/evaluate.

Do not catch broad `Exception` everywhere and return an empty list. Doing so turns programming errors, parser errors, and XPath errors into a fake business result.

Catch exceptions close to where sufficient information exists to handle them; at higher layers, convert them into domain errors with an appropriate cause and message.

## 19. XPath and Thread-Safety When Reusing

JAXP does not guarantee that `XPath` and `XPathExpression` are thread-safe or reentrant. Sharing the same instance across multiple concurrent requests can produce undefined behavior, especially when resolvers or namespace contexts hold state.

Options:

- Create separate XPath/XPathExpression instances per thread or request.
- Keep expressions immutable, yet use separate instances if the implementation does not guarantee safety.
- Synchronize access if sharing is unavoidable.
- Do not change resolvers/contexts while the expression is in use.

Errors from concurrent access might not appear as `XPathExpressionException`; they can be races, unstable results, or implementation errors. Design safe object lifecycles rather than only catching exceptions to treat symptoms.

## 20. Phase-Based Error Handling Pattern

A simple structure separating compile, parse, and evaluate:

~~~java
XPathExpression expression;
try {
    expression = xpath.compile("/catalog/book[@id = $id]");
} catch (XPathExpressionException e) {
    throw new IllegalStateException("Invalid XPath configuration", e);
}

Document document;
try {
    document = builder.parse(inputStream);
} catch (SAXException e) {
    throw new IllegalArgumentException("Malformed XML", e);
} catch (IOException e) {
    throw new IllegalStateException("XML input unavailable", e);
}

try {
    NodeList result = (NodeList) expression.evaluate(
            document, XPathConstants.NODESET);
    if (result.getLength() == 0) {
        return Collections.emptyList();
    }
    return mapNodes(result);
} catch (XPathExpressionException e) {
    throw new IllegalStateException("XPath evaluation failed", e);
}
~~~

The example is a skeleton illustrating exception boundaries; `builder`, `xpath`, `mapNodes`, and domain exceptions belong to the application. In real code, manage closing streams and thoroughly check parse/configuration errors.

Key point: malformed XML is classified separately; expression compile/evaluate is classified separately; an empty result is still a success if business logic allows it.

## 21. Intentional XPath Error Testing

The test suite should include:

| Scenario | Expectation |
| --- | --- |
| Expression with invalid syntax | Compile/evaluate reports XPathExpressionException |
| Unmapped namespace prefix | Fails to evaluate or fails to match depending on configuration; check provider |
| Unresolved variable | XPathExpressionException |
| Missing extension function | Resolve/evaluate error |
| Function throws XPathFunctionException | Evaluation error preserving cause |
| Malformed XML during DOM parse | SAXException |
| Unreadable XML source | IOException |
| NODE with no results | null, not an exception |
| NODESET with no results | Empty NodeList, not an exception |
| NUMBER receives NaN | Succeeds regarding type; application checks NaN |
| Requesting NODESET for a number expression | XPath type conversion error |
| Unsupported provider/feature | XPathFactoryConfigurationException or corresponding configuration error |

Do not write tests that only check “an exception occurred.” Verify the exact phase, exception type, cause, and resource state after the error.

## 22. Common Mistakes

| Mistake | Consequence | How to Handle |
| --- | --- | --- |
| Treating an empty NodeList as an exception | Falsely reports an error for a valid query | Check getLength separately |
| Catching XPathExpressionException and returning an empty list | Hides configuration/runtime errors | Propagate error with cause |
| Only compiling without testing evaluate | Misses variable/context/return-type errors | Test both phases |
| Concatenating user input into expression | Quoting errors or XPath injection | Use XPathVariableResolver |
| Returning null for an unknown variable | Processor reports error during evaluation | Validate variables and return intentional values |
| Requesting NODESET for a number expression | Type conversion error | Use XPathConstants.NUMBER |
| Confusing SAXException with XPathExpressionException | Misclassifies the error layer | Parse DOM separately when classification is needed |
| Ignoring secure-processing errors | Continues processing untrusted XML unsafely | Fail closed |
| Logging full XML or expressions containing secrets | Sensitive data leak | Log expression ID and controlled cause |
| Sharing XPathExpression across threads | Races or nondeterministic results | Separate instances or synchronize |
| Catching generic Exception | Hides programming errors | Catch the exact exception per phase |
| Treating NaN as an XPath exception | Wrong XPath 1.0 semantics | Check NUMBER value after evaluate |

## 23. Practice Exercises

**Exercise 1 — Syntax error.** Compile an expression missing a bracket. Catch XPathExpressionException, record the phase and cause.

**Exercise 2 — Empty result.** Evaluate NODE and NODESET with a non-existent ID. Demonstrate that null/empty NodeList is a successful result.

**Exercise 3 — Wrong type.** Evaluate `count(/catalog/book)` with NODESET and then with NUMBER. Compare the results and exceptions.

**Exercise 4 — Unresolved variable.** Use XPathVariableResolver returning null for a variable. Check the evaluation error and fix the resolver to return a valid String.

**Exercise 5 — Failing function.** Register an XPathFunction that throws XPathFunctionException. Check how the error propagates through the target provider and preserves the cause.

**Exercise 6 — Malformed XML.** Parse an XML document missing a closing tag using DocumentBuilder. Distinguish SAXException from XPathExpressionException.

**Exercise 7 — Provider/feature.** Configure secure processing for XPathFactory and the parser. Simulate an unsupported feature; establish a fail-closed policy.

**Exercise 8 — Thread safety.** Create multiple requests sharing XPathExpression and compare with separate instances. Do not assume results are safe if the implementation does not guarantee it.

**Exercise 9 — Error contract.** Design a repository class distinguishing malformed XML, XPath configuration error, evaluation error, and no-match. Ensure technical errors are not converted into empty results.

## 24. Key Takeaways

- `XPathExpressionException` is the checked exception for XPath compile/evaluate errors in JAXP.
- Compile expressions early to detect configuration errors; evaluate can still fail due to context, variables, functions, or return types.
- Finding no matching nodes usually returns a null NODE or an empty NODESET; this is not an exception.
- XPath 1.0 can validly return NaN, an empty string, or false; the application checks semantics after evaluate.
- Use XPathConstants matching the actual result type; do not rely on Java casts to change types.
- Variable/function resolvers need clear contracts; extension function errors can use XPathFunctionException.
- Parsing XML and evaluating XPath are two separate phases; SAXException/IOException differ from XPathExpressionException.
- Provider or feature configuration can fail with XPathFactoryConfigurationException; do not silently ignore security.
- Record cause and error phase; avoid logging XML or expressions containing sensitive data.
- Do not assume XPath/XPathExpression are thread-safe; manage separate instances or synchronize.
- Do not catch technical errors and return an empty result; distinguish errors from no-match.
- JAXP XPath 1.0 and the exceptions above still apply in modern Java; no legacy API is needed to handle them.
