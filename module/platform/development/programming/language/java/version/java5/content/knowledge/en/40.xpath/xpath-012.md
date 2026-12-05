# Extension Functions via XPathFunctionResolver

## 1. When Are XPath Extension Functions Needed?

XPath 1.0 has standard functions such as `string()`, `contains()`, `starts-with()`, `normalize-space()`, and `count()`. When an application needs a domain-specific transformation, such as canonicalizing a product code or validating an internal format, a Java function can be registered for XPath expressions to call.

JAXP provides two interfaces:

- `XPathFunctionResolver` finds a function by full name and parameter count.
- `XPathFunction` executes the function with a list of arguments and returns the result.

Both APIs belong to `javax.xml.xpath` and have existed since Java 5. They remain the standard APIs in modern JDKs.

After this lesson, you will be able to register extension functions, map QNames and namespaces, validate arity and argument types, return suitable data types, and control the risks when XPath expressions can invoke Java code.

## 2. Two Interfaces and Responsibilities

`XPathFunctionResolver` is the lookup mechanism:

```java
public interface XPathFunctionResolver {
    XPathFunction resolveFunction(QName functionName, int arity);
}
```

`XPathFunction` represents the execution part:

```java
public interface XPathFunction {
    Object evaluate(List<?> args) throws XPathFunctionException;
}
```

The resolver only selects the implementation. The function object validates the arguments and runs the business logic.

```text
XPath expression: ext:canonical-code(string(@code))
                 |
                 v
resolveFunction(QName, arity)
                 |
          +------+------+
          |             |
       function        null
          |
          v
   evaluate(args)
          |
          v
    XPath value
```

## 3. QName and Arity Identify a Function

An extension function is identified by:

- **QName**: namespace URI and local name.
- **Arity**: number of arguments.

For the expression `ext:canonical-code(string(@code))`, the prefix is `ext`, the local name is `canonical-code`, and the arity is 1.

```java
QName functionName = new QName(
        "urn:example:functions",
        "canonical-code");
```

QName does not need to store the prefix. The resolver receives the name expanded into a namespace URI and local name. Two different prefixes mapped to the same URI still identify the same function if the local name and arity are the same.

### 3.1. Only Functions with an Explicit Prefix Are Handled by the Resolver

The resolver is used for extension functions in another namespace, invoked with a prefix. It does not replace or override standard XPath functions:

| Call | Handled by Resolver? |
| --- | --- |
| `contains(title, 'Java')` | No, this is a standard function |
| `string(@code)` | No, this is a standard function |
| `ext:canonical-code(@code)` | Possibly, if the QName and arity are registered |
| `canonical-code(@code)` | No namespace prefix |

`XPathFunctionResolver` cannot be used to add functions into the same namespace as built-in XPath 1.0 functions.

## 4. Coordinating NamespaceContext and Function Resolver

Prefixes in expressions need to be mapped using `NamespaceContext`:

```java
final String FUNCTION_NS = "urn:example:functions";

NamespaceContext namespaces = new NamespaceContext() {
    public String getNamespaceURI(String prefix) {
        if ("ext".equals(prefix)) {
            return FUNCTION_NS;
        }
        if ("xml".equals(prefix)) {
            return XMLConstants.XML_NS_URI;
        }
        return XMLConstants.NULL_NS_URI;
    }

    public String getPrefix(String namespaceURI) {
        if (FUNCTION_NS.equals(namespaceURI)) {
            return "ext";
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
```

The prefix in XPath is chosen by the application and does not need to appear in the XML document. The extension function's namespace is also independent of the XML elements' namespaces.

Configuring the resolver:

```java
XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(namespaces);
xpath.setXPathFunctionResolver(functionResolver);
```

Configure the namespace context and function resolver before compiling or evaluating expressions.

## 5. Registering a Code Canonicalization Function

Suppose the XML has product codes containing whitespace:

```xml
<catalog>
    <book code=" bk-001 ">
        <title>Reliable Java Services</title>
    </book>
    <book code="BK-002">
        <title>XML Processing</title>
    </book>
</catalog>
```

The application wants to trim leading/trailing whitespace and convert the code to uppercase. We register the `ext:canonical-code()` function:

```java
import java.util.List;
import java.util.Locale;
import javax.xml.namespace.QName;
import javax.xml.xpath.XPathFunction;
import javax.xml.xpath.XPathFunctionException;
import javax.xml.xpath.XPathFunctionResolver;

final QName CANONICAL_CODE = new QName(
        "urn:example:functions", "canonical-code");

XPathFunctionResolver resolver =
        new XPathFunctionResolver() {
            public XPathFunction resolveFunction(
                    QName name, int arity) {
                if (CANONICAL_CODE.equals(name) && arity == 1) {
                    return new XPathFunction() {
                        public Object evaluate(List<?> args)
                                throws XPathFunctionException {
                            if (args == null || args.size() != 1) {
                                throw new XPathFunctionException(
                                        "canonical-code expects one argument");
                            }
                            Object value = args.get(0);
                            if (!(value instanceof String)) {
                                throw new XPathFunctionException(
                                        "canonical-code expects a string");
                            }
                            String code = (String) value;
                            return code.trim().toUpperCase(Locale.ROOT);
                        }
                    };
                }
                return null;
            }
        };
```

The resolver only returns a function when both QName and arity match. The function checks the argument count and type before executing. `Locale.ROOT` keeps the case conversion rule independent of the machine's default locale; for ASCII identifiers, characters should also be validated against the code specification.

## 6. Calling the Function in an XPath Expression

After configuring the namespace context and resolver:

```java
XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(namespaces);
xpath.setXPathFunctionResolver(resolver);

XPathExpression expression = xpath.compile(
        "/catalog/book[ext:canonical-code(string(@code))"
        + " = 'BK-001']/title");

String title = expression.evaluate(document);
System.out.println(title);
```

For the first element, `string(@code)` converts the attribute to an XPath string. The function canonicalizes it to `BK-001`, and then the predicate keeps the matching book.

If no element matches, the `evaluate()` overload returning String produces an empty string. If you need to clearly distinguish a missing node, request `XPathConstants.NODE` and check for `null`.

## 7. Argument and Return Data Types

`XPathFunction.evaluate()` receives arguments in a `List<?>`. Each element corresponds to one argument in the exact order they appear in the expression.

With the JDK XPath engine and XPath 1.0, common types are:

| XPath Value | Common Java Form |
| --- | --- |
| Boolean | `Boolean` |
| Number | `Double` |
| String | `String` |
| Node-set | `NodeList` |

JAXP is designed to be independent of the object model; detailed conversion behavior may depend on the implementation. If a function needs a specific data type, explicitly convert it in the expression using a standard XPath function, such as `string(@code)`, or check the Java type received.

The return value must also be an XPath type supported by the implementation. With the JDK engine, use `String`, `Double`, `Boolean`, or `NodeList`. Do not return arbitrary services, streams, connections, or business objects.

### 7.1. Function Returning Boolean

```java
XPathFunction isKnownCode = new XPathFunction() {
    public Object evaluate(List<?> args)
            throws XPathFunctionException {
        if (args == null || args.size() != 1
                || !(args.get(0) instanceof String)) {
            throw new XPathFunctionException(
                    "is-known-code expects one string");
        }

        String code = ((String) args.get(0)).trim();
        return "BK-001".equalsIgnoreCase(code)
                || "BK-002".equalsIgnoreCase(code);
    }
};
```

The expression `/catalog/book[ext:is-known-code(string(@code))]` uses the Boolean result as a predicate.

### 7.2. Function Returning Number

```java
XPathFunction textLength = new XPathFunction() {
    public Object evaluate(List<?> args)
            throws XPathFunctionException {
        if (args == null || args.size() != 1
                || !(args.get(0) instanceof String)) {
            throw new XPathFunctionException(
                    "text-length expects one string");
        }
        String value = (String) args.get(0);
        return Double.valueOf(value.length());
    }
};
```

The expression `ext:text-length(string(title)) > 10` uses the numeric value in a comparison. An XPath 1.0 number is of type double; do not use it for monetary calculations requiring decimal precision.

## 8. Resolver Selecting Functions by Arity

A QName can register different implementations based on the number of parameters:

```java
public XPathFunction resolveFunction(QName name, int arity) {
    if (!FUNCTION_NS.equals(name.getNamespaceURI())) {
        return null;
    }
    if ("join-code".equals(name.getLocalPart()) && arity == 2) {
        return joinTwoCodes;
    }
    if ("join-code".equals(name.getLocalPart()) && arity == 3) {
        return joinThreeCodes;
    }
    return null;
}
```

Arity is the number of arguments, not the number of different data types. The resolver does not receive the Java types of individual arguments to overload by type. If differentiation is needed, check the types inside `evaluate()` or use separate function names.

Returning `null` means the resolver does not provide a function for that QName and arity. If the expression actually calls an unresolved function, evaluation will fail; `null` is not an empty XPath result.

## 9. Handling Errors with XPathFunctionException

If arguments are invalid or the computation cannot be performed, the function should throw `XPathFunctionException`:

```java
XPathFunction parsePriority = new XPathFunction() {
    public Object evaluate(List<?> args)
            throws XPathFunctionException {
        if (args == null || args.size() != 1) {
            throw new XPathFunctionException(
                    "priority expects one argument");
        }

        Object value = args.get(0);
        if (!(value instanceof String)) {
            throw new XPathFunctionException(
                    "priority expects a string");
        }

        String text = ((String) value).trim();
        if ("high".equalsIgnoreCase(text)) {
            return Double.valueOf(3);
        }
        if ("normal".equalsIgnoreCase(text)) {
            return Double.valueOf(2);
        }
        if ("low".equalsIgnoreCase(text)) {
            return Double.valueOf(1);
        }
        throw new XPathFunctionException("Unknown priority value");
    }
};
```

Errors in a function may be wrapped or propagated as `XPathExpressionException` depending on the call site and implementation. Handle exceptions at the XPath evaluation boundary, log sufficient context, and avoid putting sensitive data into error messages.

Do not return an empty string or false for all errors. That causes the application to confuse invalid data with a valid non-matching result.

## 10. Designing Safe Extension Functions

An extension function can execute Java code inside the application process. The resolver is therefore an authorization boundary, not merely a syntax convenience.

### 10.1. Allowlist Function Names and Arities

Only register known QNames and arities:

```java
if (CANONICAL_CODE.equals(name) && arity == 1) {
    return canonicalCodeFunction;
}
return null;
```

Do not create functions that use names from XML to load arbitrary classes, use reflection to invoke arbitrary methods, or allow functions to arbitrarily access files, networks, processes, databases, and secret stores.

### 10.2. Avoid Side Effects

JAXP does not guarantee that the engine calls an extension function in a specific order or a specific number of times. The engine may re-evaluate expressions during processing.

Functions should produce deterministic results from input arguments and should not write files, send requests, mutate application state, increment business counters, or modify the DOM being queried. Functions for string normalization, format validation, and computing pure values are generally more suitable than functions that perform actions.

### 10.3. Resource Limits

Even pure functions can be abused if given excessively large strings or running CPU-intensive algorithms. Limit input lengths, the number of elements processed, and computational cost.

Do not let extension functions open resources directly using paths supplied by XML. If business logic requires external lookups, perform them in the application layer with separate authorization, timeouts, quotas, and resource controls.

## 11. Secure Processing and Extension Functions

JAXP has the Feature for Secure Processing (FSP). When FSP is enabled on `XPathFactory`, calling extension functions is disabled in the JDK:

```java
XPathFactory factory = XPathFactory.newInstance();
factory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING,
        true);

XPath xpath = factory.newXPath();
```

This is the appropriate choice when processing untrusted expressions or XML where running extension code is unnecessary. Do not disable protections just to make an untrusted expression run.

On modern JDKs, the `jdk.xml.enableExtensionFunctions` property also controls whether XPath/XSLT extension functions are allowed. The JDK 25 security documentation notes that this property defaults to `false`; FSP also disables extension functions. This is a JDK/provider configuration and must be verified against the deployment runtime.

If an internal application requires extension functions, allow them only when expressions come from a trusted source or a fixed allowlist, the resolver registers only approved functions, and functions have no dangerous side effects. Security configuration must be chosen deliberately and tested.

On a JDK that supports this property, an internal application that has assessed the risk can explicitly enable it on the specific factory:

```java
XPathFactory factory = XPathFactory.newInstance();
factory.setFeature("jdk.xml.enableExtensionFunctions", true);
XPath xpath = factory.newXPath();
```

This is a JDK-specific setting, not a portable feature across all JAXP providers. It may throw `XPathFactoryConfigurationException` if the provider does not support it. Do not use this setting alongside the goal of protecting against untrusted expressions; when FSP is enabled, the JDK actively disables extension functions.

Do not enable extension functions globally just to support a single query. A resolver allowlist does not replace parser hardening, input validation, or application access control.

## 12. How XPathFunctionResolver Differs from XPathVariableResolver

| API | Used For | Example |
| --- | --- | --- |
| `XPathVariableResolver` | Providing data values for variables | `$expectedCode` |
| `XPathFunctionResolver` | Providing named Java computations | `ext:canonical-code(@code)` |

If you only need to compare against a dynamic value, use a variable:

```java
xpath.setXPathVariableResolver(
        new XPathVariableResolver() {
            public Object resolveVariable(QName name) {
                if (new QName("expectedCode").equals(name)) {
                    return "BK-001";
                }
                return null;
            }
        });

XPathExpression expression = xpath.compile(
        "/catalog/book[@code = $expectedCode]");
```

If you need to transform data using custom Java rules, use an extension function. Do not create an extension function merely to replace passing a variable.

## 13. Thread-Safety and Scope of Use

`XPath` and `XPathExpression` are not guaranteed to be thread-safe or reentrant. Do not share the same instance across multiple concurrent requests without proper synchronization.

Application-written resolver and function objects also need to be designed carefully:

- Prefer stateless, immutable functions.
- Do not retain references to short-lived requests or DOMs inside a shared function.
- If a function holds a cache, use a thread-safe structure and bound its capacity.
- Do not store the current argument in a field and read it on a subsequent call.
- Create XPath, resolver, and expression per request or thread scope if that is simpler and safer.

An immutable function does not automatically make `XPathExpression` thread-safe.

## 14. Testing Extension Functions

**Unit testing the function independently:**

- Correct QName and correct arity.
- Correct function name but wrong arity.
- Wrong namespace URI even with the same local name.
- Null, wrong-type, or missing arguments.
- Empty strings, whitespace, and Unicode characters.
- Boundary values and strings exceeding limits.
- Function throws `XPathFunctionException` on invalid data.

**XPath integration testing:**

- Expressions with the correct namespace prefix.
- Namespace prefix mapped to the right URI.
- Function invoked inside a predicate and returning the right type.
- Unregistered function must cause an evaluation error.
- Built-in XPath functions such as `string()` and `contains()` retain their semantics.
- Behavior when secure processing or extension functions are disabled.
- Results do not depend on the order or number of times the engine calls the function.

Example of testing purity:

```java
String first = (String) canonicalCodeFunction.evaluate(
        Collections.<Object>singletonList(" bk-001 "));
String second = (String) canonicalCodeFunction.evaluate(
        Collections.<Object>singletonList(" bk-001 "));

if (!first.equals(second)) {
    throw new AssertionError("Function must be deterministic");
}
```

A function receiving the same data must return the same result and must not mutate shared state.

## 15. Common Mistakes

| Mistake | Cause | How to Handle |
| --- | --- | --- |
| Resolver is not called for unprefixed function | Extension functions require an explicit namespace | Use a prefix and map the namespace URI |
| Matching only by local name | Functions in different namespaces may share a name | Match both QName and arity |
| Returning a function for every arity | Function receives an argument count violating its contract | Check arity in the resolver |
| Thinking the resolver overrides `contains()` | Built-ins are not replaced by the resolver | Use an extension function name in a dedicated namespace |
| Using a different prefix and thinking it is a different function | QName relies on URI and local name | Match URI, not prefix spelling |
| Casting arguments without checking | Providers may convert types differently than expected | Convert types in XPath or check instanceof |
| Returning arbitrary business objects | The XPath engine does not know how to convert that object | Return a suitable XPath type |
| Function writes files or makes network calls | The engine does not guarantee call order/count | Avoid side effects and separate I/O from XPath |
| Concatenating input into function or class names | Expands arbitrary code execution surface | Use a QName and arity allowlist |
| Extension function is rejected | FSP or JAXP property is disabled | Check policy; do not disable protections for untrusted expressions |
| Sharing stateful functions across requests | Can cause race conditions or data leaks | Use stateless functions or isolate state |

## 16. Self-Check Exercises

1. State the different roles of `XPathFunctionResolver` and `XPathFunction`.
2. Why does an extension function need a namespace prefix in XPath?
3. What components does `QName` use to identify a function?
4. What is arity and why must the resolver check arity?
5. Write a resolver that registers only `ext:canonical-code()` taking one argument.
6. Write a function that checks the argument is a String and throws `XPathFunctionException` if the type is wrong.
7. Why should `string(@code)` be used before passing an attribute to a function?
8. Name the common Java types when passing XPath boolean, number, string, and node-set.
9. Write a function returning Boolean to be used in a predicate.
10. Why should extension functions avoid side effects?
11. How does FSP affect calling extension functions on the JDK?
12. Distinguish `XPathVariableResolver` from `XPathFunctionResolver`.
13. Why should reflection not be used to call arbitrary methods based on a function name from XML?
14. Propose test cases for arity, namespace, and data types.

## 17. Principles for Modern Java

- Use `XPathFunctionResolver` to register a small set of extension functions with dedicated names and namespaces.
- Match QName together with arity; do not rely solely on local name or prefix.
- Handle only functions with an explicit prefix in an extension namespace; keep standard XPath functions intact.
- Use `XPathFunction.evaluate()` to validate arguments and return suitable XPath data types.
- Prefer pure, deterministic functions without side effects and without modifying the DOM.
- Use XPath variables for dynamic data; use extension functions for genuinely needed Java computations.
- Do not let untrusted XML or expressions decide which classes, methods, or resources a function can access.
- Understand FSP and the `jdk.xml.enableExtensionFunctions` configuration before deploying on modern JDKs.
- Do not enable extension functions for untrusted expressions; maintain allowlists and resource limits.
- Isolate stateful resolvers/functions and do not share XPathExpression concurrently when the API does not guarantee thread-safety.

## References

- [Java SE 25 API – XPathFunctionResolver](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPathFunctionResolver.html) — resolving functions by QName and arity.
- [Java SE 25 API – XPathFunction](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPathFunction.html) — function evaluation contract, argument list, and side-effect restriction requirements.
- [Java SE 25 API – XPath](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPath.html) — configuring the function resolver for the XPath environment.
- [Java SE 25 API – NamespaceContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/namespace/NamespaceContext.html) — mapping prefixes to namespace URIs.
- [Java API for XML Processing (JAXP) Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html) — secure processing and controlling extension functions.
- [W3C XPath 1.0 Recommendation](https://www.w3.org/TR/1999/REC-xpath-19991116/) — XPath 1.0 function and expression model.
