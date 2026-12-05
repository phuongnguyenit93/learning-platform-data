# String, Numeric, and Boolean Functions in XPath

## 1. Context and Objectives

XPath is an expression language for selecting nodes and computing values from an XML tree. In addition to paths such as `/catalog/product`, XPath also has string, numeric, boolean, and position-dependent functions. They are commonly used in predicates to filter nodes by content, state, or business conditions.

In Java 5, JAXP provides the `javax.xml.xpath` API to compile and evaluate XPath expressions. This standard API supports XPath 1.0 in the Java 5 environment. The functions in this lesson focus on XPath 1.0 because this is the scope that fits the foundational API introduced in Java 5 and is still present in many XML integration systems.

An XPath expression can:

- Normalize whitespace before comparing strings.
- Find nodes whose names start with a prefix or contain a keyword.
- Convert text to numbers for comparison, summing, or rounding.
- Check attributes, node existence, and boolean state.
- Filter by current position or the last node in a result set.

After this lesson, you can:

- Use common string functions in XPath 1.0.
- Understand how XPath converts between string, number, boolean, and node-set.
- Use numeric functions and recognize NaN values.
- Write predicates combining and, or, and not conditions.
- Understand position() and last() in a filtering context.
- Recognize important differences when comparing node-sets.
- Evaluate expressions using JAXP XPath in Java.
- Avoid mistakenly using functions that only exist in XPath 2.0 and later.

## 2. XML Data Used in Examples

The examples use a small catalog document:

~~~xml
<catalog>
  <product id="p-100" active="true">
    <name>  Java Fundamentals  </name>
    <category>book</category>
    <price>19.90</price>
    <stock>12</stock>
  </product>
  <product id="p-200" active="false">
    <name>XPath Pocket Guide</name>
    <category>book</category>
    <price>8.50</price>
    <stock>0</stock>
  </product>
  <product id="p-300" active="true">
    <name>XML Parser</name>
    <category>software</category>
    <price>49.95</price>
    <stock>5</stock>
  </product>
</catalog>
~~~

The path /catalog/product selects three product nodes. An expression has a predicate placed in square brackets to keep the nodes that satisfy the condition:

~~~xpath
/catalog/product[price >= 10]
~~~

The expression above selects products with price greater than or equal to 10. XPath automatically converts the text content of the price node to a number when performing a numeric comparison in this context.

## 3. String Functions in XPath 1.0

String functions take and return a string, or convert another value to a string according to XPath rules. Commonly used functions:

| Function | Purpose |
| --- | --- |
| `string(value)` | Converts a value to a string. |
| `concat(a, b, ...)` | Concatenates strings. |
| `starts-with(text, prefix)` | Checks whether a string starts with a prefix. |
| `contains(text, part)` | Checks whether a string contains a substring. |
| `substring-before(text, marker)` | Gets the part before the first occurrence of marker. |
| `substring-after(text, marker)` | Gets the part after the first occurrence of marker. |
| `substring(text, start, length?)` | Gets a substring by XPath position. |
| `string-length(text?)` | Counts the number of characters in a string. |
| `normalize-space(text?)` | Trims and collapses consecutive XML whitespace sequences into a single space. |
| `translate(text, from, to)` | Replaces each character according to a character mapping table. |

### 3.1. string and concat

`string(value)` converts a value to a string in the XPath type system. For a node-set, it takes the string-value of the first node in document order; it does not concatenate the text of all nodes in the set.

~~~xpath
string(/catalog/product[1]/name)
~~~

The result is the text of name in the first product, including leading/trailing whitespace if present. Use normalize-space if normalization is needed.

`concat` concatenates multiple strings:

~~~xpath
concat(normalize-space(/catalog/product[1]/name), ' (', /catalog/product[1]/@id, ')')
~~~

Result:

~~~text
Java Fundamentals (p-100)
~~~

concat requires at least two string arguments. If an argument is a node-set, XPath converts it according to the string conversion rules.

### 3.2. starts-with and contains

`starts-with(text, prefix)` is useful when filtering by prefix:

~~~xpath
/catalog/product[starts-with(normalize-space(name), 'Java')]
~~~

`contains(text, part)` searches for a substring:

~~~xpath
/catalog/product[contains(normalize-space(name), 'Guide')]
~~~

These checks are case-sensitive. XPath 1.0 does not have built-in lower-case() or upper-case(). You can use translate() for a limited ASCII character table, or normalize data at the application layer before storing XML.

### 3.3. substring-before and substring-after

These two functions split a string by the first marker:

~~~xpath
substring-before('user@example.com', '@')
substring-after('user@example.com', '@')
~~~

The results are user and example.com, respectively. If the marker does not appear, the result is an empty string.

They can be used to filter or extract part of a code:

~~~xpath
substring-before(/catalog/product[1]/@id, '-')
~~~

The result is p. For complex data, do not treat these functions as full format parsers; they only split by a marker string.

### 3.4. substring and 1-Based Indexing

XPath uses string positions starting from 1, unlike Java's 0-based index:

~~~xpath
substring('12345', 2, 3)
~~~

The result is 234. The position and length arguments are converted to number and follow XPath rounding rules. When writing expressions with dynamic positions, carefully check boundaries and negative values.

### 3.5. string-length

~~~xpath
string-length(normalize-space(/catalog/product[1]/name))
~~~

The expression measures the length of the name after normalizing whitespace. If normalize-space is omitted, leading/trailing whitespace is also counted.

### 3.6. normalize-space

normalize-space(text):

1. Removes leading XML whitespace from the string.
2. Removes trailing XML whitespace from the string.
3. Collapses each sequence of consecutive XML whitespace characters into a single ASCII space.

~~~xpath
normalize-space('  Java    Fundamentals  ')
~~~

The result is Java Fundamentals. When no argument is passed, the function uses the string-value of the current context node.

The function handles whitespace according to the XML definition, not every Unicode character considered whitespace in a user interface.

### 3.7. translate

translate(text, from, to) replaces each character appearing in from with the character at the same position in to. If a character appears in from but has no corresponding position in to, that character is removed.

~~~xpath
translate('JAVA', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz')
~~~

The result is java. This is a simple character mapping, not full Unicode case conversion, does not handle locale, and does not replace regular expressions.

## 4. Type Conversion in XPath 1.0

XPath 1.0 has four basic value types:

- node-set: a set of selected nodes.
- string: a character string.
- number: a number according to the XPath 1.0 number model.
- boolean: true or false.

Explicit conversion functions:

| Function | Conversion |
| --- | --- |
| string(value) | To string. |
| number(value) | To number. |
| boolean(value) | To boolean. |

XPath also performs implicit type conversion in many operations and comparisons. When an expression mixes node-sets, strings, and numbers, write explicit conversion functions so readers understand the intent.

### 4.1. Converting Node Text to number

~~~xpath
number(/catalog/product[1]/price)
~~~

The result is the number 19.9. The node's text value is converted to a number so it can be compared or computed.

### 4.2. Converting Values to boolean

Important boolean conversion rules:

| Input type | False value | True value |
| --- | --- | --- |
| string | Empty string | Non-empty string |
| number | 0 or NaN | Non-zero and not NaN |
| node-set | Empty set | Set with at least one node |
| boolean | false | true |

Example:

~~~xpath
boolean(/catalog/product[@active='true'])
~~~

The expression returns true if there is at least one product whose active attribute equals the string true.

Note: the string false is still a non-empty string, so boolean('false') returns true. If XML stores state as true/false text, compare the content directly:

~~~xpath
/catalog/product[@active = 'true']
~~~

Do not use boolean(@active) to check whether the text value equals true; that expression only checks whether the attribute exists and has a non-empty string-value.

## 5. Numeric Functions in XPath 1.0

Common numeric functions:

| Function | Purpose |
| --- | --- |
| number(value?) | Converts to number; returns NaN if conversion fails. |
| sum(node-set) | Sums the numeric values of the string-values in the node-set. |
| floor(number) | Largest integer not greater than the input value. |
| ceiling(number) | Smallest integer not less than the input value. |
| round(number) | Rounds to the nearest integer according to XPath 1.0 rules. |

### 5.1. number and NaN

~~~xpath
number('19.95')
number('not-a-number')
~~~

The first expression returns 19.95. The second expression returns NaN (Not a Number), without throwing an XPath exception just because the content is non-numeric.

Numeric comparisons with NaN generally do not evaluate to true. For example:

~~~xpath
number('abc') > 0
~~~

The result is false. Therefore, if XML data may contain non-numeric text, do not just filter price > 0 and assume all remaining nodes have been numerically validated. Validate data at the application layer or design appropriate checks.

### 5.2. sum

~~~xpath
sum(/catalog/product/price)
~~~

The result is the sum of the numeric values of the price nodes. If the string-value of a node cannot be converted to a number, the sum result can be NaN.

You can use sum in a predicate or when evaluating with the NUMBER type in Java:

~~~xpath
sum(/catalog/product[category='book']/price)
~~~

### 5.3. floor, ceiling, and round

~~~xpath
floor(3.8)
ceiling(3.2)
round(3.5)
round(-1.5)
~~~

The results are 3, 4, 4, and -1, respectively. In XPath 1.0, exact half-way cases are rounded toward positive infinity; therefore round(-1.5) is -1.

Do not confuse XPath's round() with every rounding API in Java or monetary rules. When calculating money in Java, use BigDecimal and RoundingMode according to business policy; do not rely on XPath's round() to determine booked monetary amounts.

## 6. Conditions and Predicates

Predicates placed in square brackets filter nodes according to a boolean expression. Expressions can use:

- Comparisons: =, !=, <, <=, >, >=.
- Combinations: and, or.
- Negation: not(expression).
- Boolean constants: true(), false().
- Check functions: contains, starts-with, boolean, count, position, last.

Example selecting active books:

~~~xpath
/catalog/product[category='book' and @active='true']
~~~

Selecting out-of-stock products:

~~~xpath
/catalog/product[number(stock)=0]
~~~

Selecting products without the active attribute:

~~~xpath
/catalog/product[not(@active)]
~~~

A predicate is evaluated in the context of each node being tested. Inside a product predicate, the relative path price means the child price node of the current product.

### 6.1. and, or, and not

~~~xpath
/catalog/product[
  @active='true'
  and number(price) >= 10
  and number(stock) > 0
]
~~~

Selects active products with price at least 10 and in stock.

~~~xpath
/catalog/product[
  category='book' or category='software'
]
~~~

Selects books or software.

~~~xpath
/catalog/product[not(category='book')]
~~~

Selects products that do not have a category node with value equal to book. If category has multiple child nodes with the same name, you need to understand the node-set comparison rules in the next section.

### 6.2. Checking Node Existence Differs from Checking Value

~~~xpath
/catalog/product[stock]
~~~

This expression checks whether a stock node exists; it does not check whether stock is greater than 0. In the sample data, a product with stock equal to 0 still satisfies the predicate because the node exists.

To check for a positive quantity:

~~~xpath
/catalog/product[number(stock) > 0]
~~~

To check for non-empty text after normalization:

~~~xpath
/catalog/product[string-length(normalize-space(name)) > 0]
~~~

## 7. Node-Set Comparisons Have Special Rules

A node-set can contain multiple nodes. In XPath 1.0, comparing a node-set with a string or number usually has existential semantics: the expression is true if there is at least one node that satisfies the comparison after type conversion.

Example:

~~~xpath
/catalog/product/price = '19.90'
~~~

The result is true if there is at least one price node whose string-value equals 19.90.

Comparing a node-set with a number:

~~~xpath
/catalog/product/price > 10
~~~

The result is true if there is at least one price that, when converted to number, is greater than 10.

### 7.1. = and != Are Not Always Negations of Each Other for Node-Sets

Suppose a node-set has two values, 10 and 20:

- price = 10 is true because there is a node equal to 10.
- price != 10 is also true because there is a node not equal to 10 (the value 20).

Therefore, both expressions can be true at the same time when a node-set has multiple nodes. If you want to assert that no node equals 10, write:

~~~xpath
not(price = 10)
~~~

This is an important distinction when XML has repeating elements or a path returns multiple nodes. Do not assume != is always equivalent to not(=) in the case of node-sets.

### 7.2. Comparing a Node-Set with a Node-Set

~~~xpath
/catalog/product/category = /catalog/filter/category
~~~

The comparison returns true if there exists a pair of nodes from the two node-sets with equal string-values. It does not compare two sets like a Java set data structure and does not require the sets to have the same number of elements.

When more complex conditions are needed, explicitly express which nodes must exist using predicates or the count() function.

## 8. position() and last() in Predicates

position() returns the position of the context node in the current context node-set; last() returns the size of that context node-set. These two functions are commonly used to get the first node, last node, or a slice by position.

~~~xpath
/catalog/product[position() = 1]
/catalog/product[position() = last()]
/catalog/product[position() <= 2]
~~~

The expressions select the first product, the last product, and the first two products in the set of product children of catalog, respectively.

### 8.1. [1] and (path)[1] Can Differ

~~~xpath
//product[1]
(//product)[1]
~~~

//product[1] selects the product that is the first product element in the context node-set of each matching parent; if there are multiple parents, it can return multiple nodes. (//product)[1] selects the first product node in the entire result of the //product expression.

When the goal is to get a single node from the entire result, parentheses around the path help make the intent clear.

### 8.2. position Depends on Context

In:

~~~xpath
/catalog/product[price > 10][position() = 1]
~~~

The second predicate is evaluated on the remaining node-set after the first predicate. Therefore it selects the first product among the products with price greater than 10, not necessarily the original first product.

Predicate order and context can affect the result; break long expressions into smaller steps when debugging is needed.

## 9. Combining String, Numeric, and Conditional Functions

An expression can combine multiple function groups:

~~~xpath
/catalog/product[
  starts-with(normalize-space(name), 'Java')
  and category='book'
  and number(price) >= 10
  and number(stock) > 0
]
~~~

This expression selects books whose normalized name starts with Java, whose price is 10 or more, and that are in stock.

An example finding products whose code matches a prefix:

~~~xpath
/catalog/product[
  starts-with(@id, 'p-')
  and string-length(@id) > 4
  and not(@archived='true')
]
~~~

An expression checking that the name is non-empty and the price is within range:

~~~xpath
/catalog/product[
  string-length(normalize-space(name)) > 0
  and number(price) >= 10
  and number(price) <= 50
]
~~~

With untrusted numeric data, remember number(price) can be NaN. A numeric comparison predicate will not select that node, but this does not replace schema validation or input-layer data checks.

## 10. Evaluating XPath with JAXP in Java 5

Java 5 provides the javax.xml.xpath API. An expression can be compiled once and evaluated on an XML document:

~~~java
import java.io.StringReader;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;
import org.xml.sax.InputSource;

String xml =
        "<catalog>"
      + "<product active='true'><name>Java Basics</name>"
      + "<category>book</category><price>19.90</price><stock>12</stock></product>"
      + "<product active='false'><name>XPath Guide</name>"
      + "<category>book</category><price>8.50</price><stock>0</stock></product>"
      + "</catalog>";

DocumentBuilderFactory dbf = DocumentBuilderFactory.newInstance();
DocumentBuilder db = dbf.newDocumentBuilder();
Document document = db.parse(
        new InputSource(new StringReader(xml)));

XPath xpath = XPathFactory.newInstance().newXPath();
XPathExpression expression = xpath.compile(
        "/catalog/product[normalize-space(name)='Java Basics'"
      + " and number(price) >= 10 and number(stock) > 0]/name");

NodeList names = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);

for (int i = 0; i < names.getLength(); i++) {
    System.out.println(names.item(i).getTextContent());
}
~~~

The example illustrates how to connect XPath 1.0 with DOM:

1. Parse XML into a DOM Document.
2. Create XPath from XPathFactory.
3. Compile the expression into an XPathExpression.
4. Evaluate with the NODESET result type.
5. Iterate through the selected nodes.

These are Java 5 APIs. In a real application, configure the XML parser according to system security policy, restrict XML sources, and handle parse/compile/evaluate exceptions appropriately. The example above focuses on XPath and is not yet a production parser configuration.

### 10.1. Choosing the Result Type When Evaluating

JAXP defines common result types:

| XPathConstants | Java type returned |
| --- | --- |
| STRING | String |
| NUMBER | Double |
| BOOLEAN | Boolean |
| NODE | Node |
| NODESET | NodeList |

Example:

~~~java
String firstName = (String) xpath.evaluate(
        "normalize-space(/catalog/product[1]/name)",
        document, XPathConstants.STRING);

Double totalPrice = (Double) xpath.evaluate(
        "sum(/catalog/product/price)",
        document, XPathConstants.NUMBER);

Boolean hasActive = (Boolean) xpath.evaluate(
        "boolean(/catalog/product[@active='true'])",
        document, XPathConstants.BOOLEAN);
~~~

NUMBER is mapped to Double, not BigDecimal. If the value is used for currency or calculations requiring exact decimal precision, do not use this Double as the source for financial calculations; read the appropriate text and convert it to BigDecimal in Java with dedicated validation rules.

### 10.2. Using XPath Variables Instead of Concatenating Input into Expressions

If part of a condition comes from user input, do not concatenate the input directly into the XPath string. String concatenation can alter the structure of the expression and create XPath injection.

JAXP supports a variable resolver:

~~~java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPathVariableResolver;

final String requestedName = userSuppliedName;

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("productName".equals(name.getLocalPart())) {
            return requestedName;
        }
        return null;
    }
});

XPathExpression byName = xpath.compile(
        "/catalog/product[name = $productName]");
~~~

Variables are passed as data values and are not interpreted as XPath syntax. In systems with multiple expressions or multiple sets of values, manage the resolver per request or per evaluator to avoid using the wrong values across executions.

## 11. XPath 1.0 Limitations and Unavailable Functions

Java 5's javax.xml.xpath API targets XPath 1.0. Do not assume functions from XPath 2.0 or 3.1 are available by default:

| Function/syntax | Standard XPath 1.0 | Notes |
| --- | --- | --- |
| contains, starts-with, normalize-space | Yes | Use directly. |
| translate | Yes | Simple character mapping. |
| matches() | No | Regular expression function from XPath 2.0+. |
| ends-with() | No | XPath 2.0+. |
| lower-case(), upper-case() | No | XPath 2.0+. |
| if (...) then ... else ... | No | Conditional expression from XPath 2.0+. |
| distinct-values() | No | XPath 2.0+. |
| Sequences and the ! operator | No | XPath 2.0/3.1 syntax. |

If these capabilities are needed, you must choose an XPath engine that supports the corresponding version and verify the deployment contract. Do not pass XPath 2.0 expressions into JAXP XPath 1.0 and expect every JDK to behave the same way.

## 12. Common Pitfalls

| False assumption | Reality |
| --- | --- |
| string(node-set) concatenates text of all nodes. | It takes the string-value of the first node in document order. |
| boolean('false') is false. | A non-empty string always converts to true. |
| boolean(@active) checks whether text equals true. | It checks whether the attribute exists and has a non-empty string; compare @active='true'. |
| normalize-space removes all Unicode whitespace. | It handles whitespace according to the XML definition. |
| substring uses a 0-based index. | XPath uses 1-based string positions. |
| translate is regex replace or Unicode case folding. | It maps each character using two table strings. |
| number('abc') throws an exception. | XPath returns NaN; regular numeric comparisons with NaN do not evaluate to true. |
| sum skips non-numeric text. | A non-convertible value can make the sum become NaN. |
| round(-1.5) returns -2. | XPath 1.0 rounds half-way cases toward positive infinity, resulting in -1. |
| node-set != value is always the negation of node-set = value. | With multiple nodes, both can be true because each comparison can match a different node. |
| [1] is always the first node in the entire // result. | Context and predicate position determine the evaluated set; (//x)[1] means something different from //x[1]. |
| XPathConstants.NUMBER returns BigDecimal. | JAXP returns Double; controlled conversion is needed if business logic requires decimal. |
| JAXP XPath 1.0 has matches or lower-case. | These are XPath 2.0+ functions; an engine supporting the corresponding version is required. |
| Concatenating input into an XPath string is safe. | Input can alter syntax; use a variable resolver. |

## 13. Self-Check Exercises

**Question 1.** Which function removes leading/trailing whitespace and collapses consecutive XML whitespace sequences?

**Answer:** normalize-space().

**Question 2.** What does boolean('false') return?

**Answer:** true, because a non-empty string converts to true.

**Question 3.** What does number('abc') return in XPath 1.0?

**Answer:** NaN, not an exception just because the string is non-numeric.

**Question 4.** Why can price != 10 be true at the same time as price = 10?

**Answer:** If the node-set has multiple nodes, one node can equal 10 and another node can not equal 10; both comparisons are true under existential semantics.

**Question 5.** What does substring('12345', 2, 3) return?

**Answer:** 234; XPath positions start from 1.

**Question 6.** What does round(-1.5) return according to XPath 1.0?

**Answer:** -1, because exact half-way cases are rounded toward positive infinity.

**Question 7.** Which Java type does JAXP XPathConstants.NUMBER return?

**Answer:** Double.

**Question 8.** Why should you use an XPath variable instead of concatenating user input into an expression?

**Answer:** Variables keep input as data, preventing input from altering the expression structure and reducing the risk of XPath injection.

## Key Takeaways

XPath 1.0 provides string functions such as normalize-space, contains, starts-with, substring, and translate; numeric functions such as number, sum, floor, ceiling, and round; along with boolean conversions and predicates using and, or, not, position, and last. You must clearly understand type conversions, NaN, and node-set comparison rules. In Java 5, JAXP javax.xml.xpath evaluates XPath and maps results to String, Double, Boolean, Node, or NodeList. Use a variable resolver for dynamic input and do not assume XPath 2.0+ functions are available in an XPath 1.0 engine.

### References

- [Java SE API — javax.xml.xpath](https://docs.oracle.com/javase/8/docs/api/javax/xml/xpath/package-summary.html): JAXP API for compiling and evaluating XPath.
- [Java SE API — XPathConstants](https://docs.oracle.com/javase/8/docs/api/javax/xml/xpath/XPathConstants.html): result types STRING, NUMBER, BOOLEAN, NODE, and NODESET.
- [W3C XPath 1.0 Recommendation](https://www.w3.org/TR/1999/REC-xpath-19991116/): data types, string functions, numeric functions, booleans, predicates, and comparison rules.
