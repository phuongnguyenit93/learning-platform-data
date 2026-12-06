# Variable Binding vs. Concatenating Untrusted Input into Expressions

## 1. Context and Objectives

When an application builds an XPath expression based on user data or external data, two approaches are often confused:

- **String concatenation:** appending input into the XPath expression text itself.
- **Variable binding:** keeping the expression fixed and supplying input as the value of an XPath variable.

String concatenation can allow input data to alter the expression structure. An attacker can inject quotes, operators, or predicates to expand the selected node-set. This vulnerability is commonly called XPath injection.

With Java 5, JAXP provides the XPathVariableResolver interface to bind variables in an XPath expression to Java values. Variables are treated as data and are not re-parsed as XPath syntax. This is the appropriate approach when search values, identifiers, statuses, or filter criteria come from a request.

This lesson focuses on XPath 1.0 and the javax.xml.xpath API available since Java 5. The parameter binding principle still applies in modern Java applications.

After this lesson, you can:

- Identify expressions vulnerable to XPath injection due to input concatenation.
- Use $name variables and XPathVariableResolver to pass values.
- Map String, Boolean, Double, and node values into XPath types.
- Handle unbound variables, null input, and variable namespaces.
- Understand the limitation: variables replace values, not node names or path syntax.
- Use an allowlist when the application needs to dynamically select part of an XPath structure.
- Design tests for input containing quotes, operators, and injection payloads.

## 2. The XPath Expression Is the Program; Input Is Data

Suppose an application needs to find a product by name in XML:

~~~xml
<catalog>
  <product><name>Java Basics</name></product>
  <product><name>XPath Guide</name></product>
</catalog>
~~~

Fixed expression:

~~~xpath
/catalog/product[name = 'Java Basics']
~~~

Here, the syntax /catalog/product[name = ...] is controlled by the application; the string Java Basics is the value to compare.

When the search value changes per request, you should not create a new XPath program by inserting request text into the expression. Keep the syntax part stable and bind the value via a variable:

~~~xpath
/catalog/product[name = $productName]
~~~

The expression above remains the same query. Only the value of $productName changes between requests.

## 3. Unsafe String Concatenation and XPath Injection

An error-prone implementation:

~~~java
String userInput = request.getParameter("name");
String expression =
        "/catalog/product[name = '" + userInput + "']";

XPath xpath = XPathFactory.newInstance().newXPath();
NodeList result = (NodeList) xpath.evaluate(
        expression, document, XPathConstants.NODESET);
~~~

With normal input Java Basics, the generated expression looks valid:

~~~xpath
/catalog/product[name = 'Java Basics']
~~~

However, input can contain quotes and XPath operators. For example, input:

~~~text
x' or '1'='1
~~~

When concatenated directly, the expression becomes:

~~~xpath
/catalog/product[name = 'x' or '1'='1']
~~~

The condition or '1'='1' is always true, so the query may return every product instead of only the product with the requested name. Depending on the original expression, other payloads can also alter predicates, select additional branches, or expose nodes outside the intended scope.

The problem is not that XPath does not support quotes. The problem is that input was placed in a syntactic position and can change the meaning of the expression.

### 3.1. Manual Escaping Is Not a General Solution

XPath 1.0 has string literals using single quotes or double quotes. There is no simple SQL-like escaping rule to place any arbitrary string inside a literal of the same quote type. A value containing both kinds of quotes must be represented using an expression like concat(...) or handled separately.

Writing your own quote/escape function easily misses edge cases, especially when an expression has multiple input positions. Even when an escape function is correct for one literal context, it does not protect against input being concatenated into function names, paths, operators, or other predicates.

When the engine supports XPath variables, bind data instead of building literals manually.

## 4. Using XPathVariableResolver to Bind Values

JAXP defines the XPathVariableResolver interface with the method:

~~~java
Object resolveVariable(QName variableName);
~~~

The resolver receives the variable name as a QName and returns the corresponding Java value. Example using a variable without a namespace:

~~~java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import javax.xml.xpath.XPathVariableResolver;
import org.w3c.dom.NodeList;

final String requestedName = validateProductName(userInput);

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("productName".equals(name.getLocalPart())
                && name.getNamespaceURI().length() == 0) {
            return requestedName;
        }
        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/catalog/product[name = $productName]");

NodeList products = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);
~~~

The expression contains only the variable name $productName. The content of requestedName is returned by the resolver as a string value. If the user sends a string containing quotes or the fragment or '1'='1, it remains data compared against the text node; it is not concatenated into the expression to become an operator.

The resolver is registered on the XPath object before compiling/evaluating. The example uses a resolver bound to the current request, which helps avoid sharing input state between requests.

### 4.1. The Resolver Receives the Variable Name as a QName

The parameter of resolveVariable is a QName, consisting of a namespace URI, local part, and prefix. Do not compare only the display string if the expression uses namespaces. For a non-namespaced variable like $productName, the local part is productName and the namespace URI is empty.

If the expression uses a variable with a prefix:

~~~xpath
/catalog/product[name = $q:productName]
~~~

the resolver must identify the QName by namespace URI and local part. The prefix is only an alias in the expression; the namespace URI is the meaningful namespace identifier.

For an expression with prefix q to be parsed, the XPath object must also be configured with a NamespaceContext mapping q to the corresponding namespace URI before compiling. The resolver then matches the QName by namespace URI and local part; do not rely solely on the prefix.

If there is no value for a variable, the resolver returns null to indicate the variable is unresolved. Do not use null as an ambiguous business input value; validate input beforehand and decide explicitly whether null is allowed.

## 5. Types of Values That Can Be Bound

XPath 1.0 has four basic data types: node-set, boolean, number, and string. JAXP maps common Java values:

| Java type returned by resolver | Corresponding XPath type |
| --- | --- |
| String | string |
| Boolean | boolean |
| Double | number |
| Node | node-set containing that node |
| NodeList | node-set |

For number, use Double per the JAXP contract. XPath 1.0 uses a floating-point number model; do not use XPath number as an exact monetary calculation type.

### 5.1. Binding Strings

~~~java
final String categoryValue = "book";

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("category".equals(name.getLocalPart())) {
            return categoryValue;
        }
        return null;
    }
});

XPathExpression byCategory = xpath.compile(
        "/catalog/product[category = $category]");
~~~

The string book is compared as a value. If the string is book' or '1'='1, the entire content remains a string value.

### 5.2. Binding Booleans

~~~java
final Boolean activeOnly = Boolean.TRUE;

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("activeOnly".equals(name.getLocalPart())) {
            return activeOnly;
        }
        return null;
    }
});

XPathExpression activeProducts = xpath.compile(
        "/catalog/product[boolean(@active = 'true') = $activeOnly]");
~~~

In this example, the left side is the boolean result of the text comparison @active = 'true', so the Boolean variable is compared to a boolean value. If you want an exact text comparison using a variable, bind the String "true" and use @active = $activeText.

### 5.3. Binding Numbers

~~~java
final Double minimumPrice = Double.valueOf(10.0);

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("minimumPrice".equals(name.getLocalPart())) {
            return minimumPrice;
        }
        return null;
    }
});

XPathExpression expensiveProducts = xpath.compile(
        "/catalog/product[number(price) >= $minimumPrice]");
~~~

Numeric input must be parsed and validated in Java before binding. If the input is not a valid number, return a validation error instead of passing an undefined value into the expression.

XPath 1.0 represents number using floating-point numbers. For monetary values, do not rely on Double to ensure exact decimal precision; retrieve the XML content and process it with BigDecimal according to the application's monetary policy.

### 5.4. Binding a Node or Node-Set

JAXP also allows the resolver to return a Node or NodeList when comparing against another node or node-set. This is node data in the XML model, not an XPath snippet to execute.

Only bind nodes retrieved from documents and scopes permitted by the application. Do not turn text input into an XPath path and evaluate it to find nodes; if you need to select nodes by condition, write a fixed expression and bind values.

## 6. Fixed Expression, Changing Values

Example filtering by name and category:

~~~xpath
/catalog/product[
  name = $productName
  and category = $category
]
~~~

The resolver provides both values:

~~~java
final String productName = userName;
final String category = userCategory;

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("productName".equals(name.getLocalPart())) {
            return productName;
        }
        if ("category".equals(name.getLocalPart())) {
            return category;
        }
        return null;
    }
});
~~~

When input changes, the expression remains unchanged. This helps:

- Keep XPath syntax inside reviewed code.
- Prevent input from becoming a new operator or predicate.
- Reduce quoting and escaping bugs.
- Make it easy to test the expression and data separately.
- Improve observability by logging the expression name or query ID without logging sensitive raw input.

## 7. Variables Cannot Replace Node Names or Syntax

An XPath variable replaces a value in an expression. It is not a macro to substitute any arbitrary XPath text.

Conceptually invalid example:

~~~xpath
/catalog/product/$elementName
~~~

$elementName cannot act as a path step name like name or price. Similarly, you cannot bind a variable to replace a function name, operator, axis, or an entire predicate.

If users are allowed to choose a filter field, use an allowlist mapping choices to fixed expressions:

~~~java
Map<String, String> allowedFields =
        new HashMap<String, String>();
allowedFields.put("name", "name");
allowedFields.put("category", "category");
allowedFields.put("sku", "@id");

String selectedField = allowedFields.get(requestedField);
if (selectedField == null) {
    throw new IllegalArgumentException("Unsupported search field");
}

String expressionText =
        "/catalog/product[" + selectedField + " = $searchValue]";
~~~

In this example, the concatenated part is a fragment taken from an application-defined allowlist, not raw input. The search value is still bound using a variable. The allowlist must contain verified fixed names/paths; do not put requestedField directly into the expression.

If there are multiple query structures, you can map a business key to an entire predefined expression, then bind the corresponding values. Do not allow clients to send arbitrary XPath fragments for the server to evaluate if the client is not a trusted source with explicit authorization.

## 8. Checking Null, Empty, and Input Limits

Binding prevents input from becoming syntax, but it does not replace business validation. Before evaluating:

- Check that required input is not null.
- Decide whether empty or whitespace-only strings are accepted.
- Limit length to avoid oversized requests.
- Normalize Unicode or whitespace if required by the contract.
- Parse and validate numbers before binding the Double type.
- Verify the caller's access permissions for the document and result set.

Example:

~~~java
public static String validateProductName(String value) {
    if (value == null) {
        throw new IllegalArgumentException("Product name is required");
    }
    if (value.length() == 0) {
        throw new IllegalArgumentException("Product name is empty");
    }
    if (value.length() > 200) {
        throw new IllegalArgumentException("Product name is too long");
    }
    return value;
}
~~~

Do not automatically trim or change casing if doing so alters the search meaning. Normalization rules must align with how the XML data was generated.

## 9. Do Not Share Mutable Resolvers Between Requests

A resolver holding input values in mutable fields can cause cross-request data leakage bugs if shared across multiple threads:

~~~java
// Thiết kế nguy hiểm nếu nhiều request cùng sửa currentName.
class MutableResolver implements XPathVariableResolver {
    private String currentName;

    public void setCurrentName(String value) {
        currentName = value;
    }

    public Object resolveVariable(QName name) {
        if ("productName".equals(name.getLocalPart())) {
            return currentName;
        }
        return null;
    }
}
~~~

If request A sets name A, and then request B overwrites name B before A evaluates, query A may mistakenly use B's value.

Safer alternatives:

- Create a separate XPath and resolver per request.
- Use an immutable resolver bound to a fixed set of values.
- If stateful objects must be reused, synchronize the entire update and evaluate process, and also consider the thread-safety of XPath/XPathExpression per provider.

Do not assume XPath objects or custom resolvers are automatically thread-safe. Separating instances per request is usually simpler and easier to control.

## 10. Variable Binding Does Not Solve Every XML Problem

Variable binding protects the boundary between XPath syntax and input values. It does not automatically:

- Verify whether the user has permission to view the selected nodes.
- Limit XML document size or the cost of an overly broad expression.
- Protect the XML parser from XXE or entity expansion.
- Sanitize input data according to business rules.
- Validate the schema or data type of XML content.
- Turn XPath 1.0 into XPath 2.0/3.1.

The XML parser must be configured according to dedicated security requirements when processing untrusted documents. After XPath returns results, the application still needs to check authorization on the actual resources.

## 11. Testing Against XPath Injection

You should test at least the following input groups:

| Input | Test objective |
| --- | --- |
| Java Basics | Normal valid value. |
| Empty string | Required/empty input rules. |
| O'Reilly | Single quote is still treated as data. |
| A "quoted" name | Double quotes are still treated as data. |
| x' or '1'='1 | Payload must not alter the predicate. |
| x'] \| /catalog/product \| /catalog/product[name='x | Payload must not expand the path or union. |
| Unicode string | Encoding and normalization handling per contract. |
| Oversized string | Validation rejects before evaluate. |
| Null value | Clear validation error, not bound as an undefined value. |

For a safe query, tests should confirm that input x' or '1'='1 only matches nodes whose text equals that exact entire string; it does not return all products. This is an important check to prove input is not interpreted as syntax.

A test should compare the returned node-set against the expected result, rather than only checking that evaluate does not throw an exception. Injection can succeed without causing a syntax error.

## 12. Common Mistakes

| Wrong assumption | Reality |
| --- | --- |
| Simply replacing quotes prevents XPath injection. | String concatenation is still error-prone across quote types and other syntactic positions; variable binding is a clearer boundary. |
| XPathVariableResolver returns an XPath snippet to execute. | The resolver returns a value; data is not re-parsed into expression syntax. |
| You can bind a variable as an element name or operator. | XPath variables replace values, not NameTests, axes, functions, or operators. |
| boolean('false') is false. | A non-empty string is true; bind Boolean or compare String as intended. |
| Number values should arbitrarily return Integer or BigDecimal. | JAXP XPath 1.0 uses Double for the number type; handle currency with BigDecimal separately. |
| A resolver that does not find a variable can return an arbitrary default value. | Unbound variables must be handled explicitly; returning null indicates unresolved, rather than pretending a value exists. |
| Sharing a mutable resolver is safe. | Concurrent requests can overwrite each other's data; use separate resolvers/instances or synchronize properly. |
| Variable binding replaces validation and authorization. | It only prevents input from becoming syntax; access control and validation are still required. |
| XPath binding prevents XXE. | XXE is an XML parser configuration issue, independent of XPath injection. |
| Clients can be allowed to send raw XPath for flexibility. | Raw expressions can access unintended nodes or exhaust resources; use fixed expressions and allowlists. |

## 13. Self-Check Exercises

**Question 1.** What is the core difference between concatenating input into XPath and variable binding?

**Answer:** String concatenation places input into the expression syntax; variable binding passes input as a data value in a fixed expression.

**Question 2.** What can the payload x' or '1'='1 cause when concatenating strings?

**Answer:** It can close the string literal and add an always-true condition, causing the predicate to return unintended nodes.

**Question 3.** Which interface does JAXP use to supply values for XPath variables?

**Answer:** XPathVariableResolver.

**Question 4.** What type does the resolver receive for the variable name?

**Answer:** QName, consisting of a namespace URI, local part, and prefix.

**Question 5.** Can $fieldName be bound to replace an element name in a path?

**Answer:** No. Variables replace values; node names or path structures must be controlled by fixed expressions or allowlists.

**Question 6.** Why should a mutable resolver not be shared across concurrent requests?

**Answer:** One request's value can overwrite another request's value before evaluation, leading to wrong queries or data leakage.

**Question 7.** Does variable binding prevent XXE?

**Answer:** No. XXE belongs to XML parser configuration and requires separate measures.

## Key Takeaways

Do not concatenate external data into XPath text. Keep expressions fixed and use XPathVariableResolver to bind String, Boolean, Double, or node values according to the appropriate XPath type. Variables replace values, not element names, operators, or path structures; if dynamic structural selection is needed, use an allowlist of fixed expressions/paths. Validate null, length, types, and access permissions before/after evaluation. Stateful resolvers and XPath objects must be managed per request or explicitly synchronized. Binding prevents XPath injection, but does not replace XML parser security, authorization, or business validation.

### References

- [Java SE API — XPathVariableResolver](https://docs.oracle.com/javase/8/docs/api/javax/xml/xpath/XPathVariableResolver.html): XPath variable resolution contract.
- [Java SE API — XPath](https://docs.oracle.com/javase/8/docs/api/javax/xml/xpath/XPath.html): setting a variable resolver, compiling, and evaluating expressions.
- [W3C XPath 1.0 Recommendation](https://www.w3.org/TR/1999/REC-xpath-19991116/): variable references, data types, and XPath 1.0 expression semantics.
