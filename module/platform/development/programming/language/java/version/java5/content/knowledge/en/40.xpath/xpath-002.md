# Paths, Axes, Attributes, and XML Node Selection

## 1. Using XPath to Select Data in an XML Tree

XPath is an expression language for locating and selecting nodes in an XML document. Instead of traversing each element with multiple DOM loops, you can describe the target location with an expression such as `/orders/order[@status='OPEN']` or `//item[@sku='A-10']`.

Java provides the standard API in the `javax.xml.xpath` package since Java 5. This API allows creating an XPath evaluator, compiling expressions, selecting a single node or a node-set, and converting results to a string, number, or boolean. The default Java SE XPath provider implements XPath 1.0; the syntax and functions in this lesson are scoped to this version.

Key concepts:

- A location path defines a path through the XML tree.
- An axis specifies the direction of navigation from the context node, such as child, parent, or descendant.
- A node test selects the node type or node name at each step.
- A predicate filters nodes by attribute, content, position, or other conditions.
- A namespace context maps prefixes in the expression to namespace URIs.
- `XPathExpression` allows compiling an expression and evaluating it multiple times.

XPath 1.0 and JAXP remain useful in modern Java when working with structured XML. If XPath 2.0/3.1 features are required, an appropriate additional implementation must be chosen; do not assume the default JDK XPath provider supports those versions.

## 2. Sample XML Tree Used in This Lesson

Consider an orders document:

~~~xml
<orders>
  <order id="O-101" status="OPEN">
    <customer>
      <name>Lan</name>
    </customer>
    <item sku="KB-01" quantity="2">
      <name>Keyboard</name>
      <price>49.50</price>
    </item>
    <item sku="MS-02" quantity="1">
      <name>Mouse</name>
      <price>19.00</price>
    </item>
  </order>
  <order id="O-102" status="CLOSED">
    <customer>
      <name>Minh</name>
    </customer>
    <item sku="HD-03" quantity="1">
      <name>Headset</name>
      <price>79.00</price>
    </item>
  </order>
</orders>
~~~

Some XPath expressions that can be applied:

| Expression | Expected Result |
| --- | --- |
| `/orders` | Root `orders` element |
| `/orders/order` | Direct `order` elements |
| `//item` | All `item` elements at any depth |
| `/orders/order/@id` | The `id` attributes of orders |
| `//item[@sku='KB-01']` | Item with SKU KB-01 |
| `//order[@status='OPEN']/customer/name` | Customer name of OPEN orders |
| `count(//item)` | Number of `item` elements |

XPath operates on the XML tree, not on plain text strings. Node selection depends on structure, element names, namespaces, and position in the tree.

## 3. Absolute and Relative Location Paths

A location path consists of one or more steps separated by `/`.

- A path starting with `/` is an absolute path, starting from the document node.
- A path not starting with `/` is a relative path, starting from the context node.
- `.` represents the current context node.
- `..` selects the parent node.
- `//` is shorthand for traversing descendants at any depth.

~~~text
/orders/order
order/item
.
/..
 //item
~~~

Examples:

- `/orders/order/item` selects `item` elements that are direct children of `order` under `orders`.
- `order/item` looks up a relative path from the context node.
- `//item` finds all `item` elements at any depth beneath the context node.
- `./item` selects direct child `item` elements of the context node.
- `../order` moves up to the parent and selects child `order` elements of that parent.

`//` does not mean "every node named item anywhere in the entire file" in every context. It starts from the current context node; when the context is the document node, `//item` is commonly used to find items across the entire document.

## 4. Node Types in XPath

XPath 1.0 models XML as a tree consisting of several node types:

| Node Type | Example | Common Node Test |
| --- | --- | --- |
| Root/document node | The entire XML document | `/` |
| Element node | `<order>` | `order`, `*` |
| Attribute node | `id="O-101"` | `@id`, `@*` |
| Text node | Content `Lan` | `text()` |
| Comment node | `<!-- note -->` | `comment()` |
| Processing instruction | `<?target data?>` | `processing-instruction()` |
| Any node | Nodes of multiple types | `node()` |

The root node and the document element are two different concepts. `/` selects the document node; `/orders` selects the root element named `orders` inside the document node.

Attribute nodes are not child nodes of an element along the child/descendant axes. To select attributes, you must use the attribute axis, commonly abbreviated with `@`.

## 5. Selecting Elements by Name and Wildcard

Element names in XPath 1.0 select matching element nodes at the current step.

~~~text
/orders
/orders/order
/orders/order/item
/orders/*
/orders/order/*
~~~

- `order` selects elements named `order`.
- `*` selects all child elements at the current step.
- `/orders/*` selects all direct child elements of `orders`.
- `/orders/order/*` selects all direct child elements of `order`.
- `node()` selects all child node types, including element, text, comment, and processing instruction nodes.

The `*` wildcard applies only to elements in a node test without an axis prefix. For attributes, use `@*`.

Do not confuse `/orders/*` with `//orders/*`: the second expression finds all child elements of any `orders` element beneath the context node.

## 6. Selecting Attributes with @

Use `@name` to select an attribute of the context element:

~~~text
/orders/order/@id
//item/@sku
//order[@status='OPEN']
/orders/order/@*
~~~

Usages:

- `/orders/order/@id` returns the `id` attribute of each order.
- `//item/@sku` selects the `sku` attribute of every item.
- `//order[@status='OPEN']` selects orders whose `status` attribute equals `OPEN`.
- `/orders/order/@*` selects all attributes of the orders.

To check whether an attribute exists, use the predicate `[@id]`. This condition checks that the attribute node-set is non-empty; it differs from `[@id='']`, which checks that the attribute's string value is empty.

~~~text
//order[@id]
//order[not(@cancelled)]
//item[@quantity='2']
~~~

XML attributes always have string values. When comparing quantities or measurements, XPath 1.0 may convert strings to numbers; you need to understand XPath 1.0 type conversion rules and numeric precision limits.

## 7. Predicates for Filtering Nodes by Condition

Predicates are placed inside square brackets `[]` to filter nodes selected at the current step.

~~~text
/orders/order[@status='OPEN']
/orders/order[@id='O-101']
/orders/order[item]
/orders/order[item/@sku='KB-01']
//item[price > 20]
~~~

A predicate can check:

- Attribute value: `[@status='OPEN']`.
- Existence of a child node: `[item]`.
- Attribute of a child node: `[item/@sku='KB-01']`.
- Numeric value: `[price > 20]`.
- Combined conditions: `[@status='OPEN' and item]`.
- Negation: `[not(@cancelled)]`.

XPath 1.0 logical operators are `and` and `or`; comparison operators are `=`, `!=`, `<`, `<=`, `>`, and `>=`. Use `&lt;` when writing an expression containing `<` inside an XML attribute or XML document; in a normal Java XPath string, you can use `<` directly per Java syntax.

## 8. Position with position() and last()

Predicates can select nodes by position within the context node-set:

~~~text
/orders/order[1]
/orders/order[last()]
//item[position()=2]
//item[position() <= 2]
/orders/order[item][1]
~~~

- `[1]` selects the first node in the context node-set.
- `[last()]` selects the last node.
- `position()` returns the current position, starting from 1.
- `last()` returns the number of nodes in the context node-set.

A common point of confusion:

- `//item[1]` selects items that are the first `item` in each parent's child item list.
- `(//item)[1]` selects the first `item` in the entire node-set produced by `//item`, in document order.

Parentheses change the node-set to which the predicate applies. When you want "the first element in the entire document", `(//item)[1]` is commonly used to express that intent clearly.

## 9. Common Axes

An axis specifies the navigation direction from the context node. XPath 1.0 has the following commonly used axes:

| Axis | Meaning | Example |
| --- | --- | --- |
| `child` | Direct children | `child::item` |
| `parent` | Parent node | `parent::order` |
| `self` | The current node itself | `self::order` |
| `descendant` | Descendants at any depth | `descendant::item` |
| `ancestor` | Ancestors at any level | `ancestor::orders` |
| `descendant-or-self` | The node itself and descendants | `descendant-or-self::node()` |
| `ancestor-or-self` | The node itself and ancestors | `ancestor-or-self::order` |
| `attribute` | Attributes | `attribute::id` |
| `following-sibling` | Following siblings | `following-sibling::item` |
| `preceding-sibling` | Preceding siblings | `preceding-sibling::item` |
| `following` | Nodes after the context in document order, excluding descendants | `following::item` |
| `preceding` | Nodes before the context in document order, excluding ancestors | `preceding::item` |

The `ancestor`, `ancestor-or-self`, `preceding`, and `preceding-sibling` axes are reverse axes. The remaining axes in the table are forward axes. Axis direction affects how `position()` is interpreted in a predicate.

For example, `preceding-sibling::item[1]` selects the nearest sibling `item` before the context node because `preceding-sibling` is a reverse axis. Do not assume `[1]` is always the earliest node in document order.

## 10. Axis Abbreviations and Readable Paths

XPath has shorthand notations that keep expressions concise:

| Shorthand Syntax | Equivalent Axis Form |
| --- | --- |
| `item` | `child::item` |
| `@id` | `attribute::id` |
| `.` | `self::node()` |
| `..` | `parent::node()` |
| `//item` | `descendant-or-self::node()/child::item` |

Examples:

~~~text
/orders/order[@status='OPEN']/item[@quantity='2']
/orders/order/child::item
/orders/order/@id
//item/ancestor::order
//item/parent::order
~~~

Use shorthand syntax for ordinary expressions; use explicit axes when you need to clarify traversal direction or when an expression involves multiple structural relationships. Axis names and node tests are case-sensitive in XPath syntax.

## 11. Selecting Text Nodes and Element String Values

`text()` selects direct child text nodes. It is not synonymous with all text content nested deeply inside an element.

~~~xml
<customer>
  <name>Lan <middle>Thi</middle> Nguyen</name>
</customer>
~~~

With the structure above:

- `/customer/name/text()` selects the direct child text nodes of `name`.
- `/customer/name/middle/text()` selects the text inside `middle`.
- `string(/customer/name)` retrieves the string-value of the `name` element, combining descendant text content in document order.

In XPath 1.0, the string-value of an element is the concatenation of the element's descendant text nodes in document order. Thus, `string(name)` can return content including text inside child elements.

When you need a node's value in Java, use `string(...)` in the expression or request return type `STRING`. If you need to preserve nested markup structure, select the `Node` instead of converting the entire element to a string.

## 12. Common XPath 1.0 Functions

XPath 1.0 provides functions for inspecting nodes, strings, numbers, and positions.

| Group | Function | Meaning |
| --- | --- | --- |
| Node-set | `count(node-set)` | Counts nodes |
| Node-set | `name()`, `local-name()`, `namespace-uri()` | Reads node name and namespace |
| String | `string()`, `concat()` | Converts to string and concatenates strings |
| String | `contains()`, `starts-with()` | Checks substring/prefix |
| String | `normalize-space()` | Strips leading/trailing whitespace, collapses whitespace sequences |
| Number | `number()`, `sum()` | Converts/sums numbers |
| Boolean | `boolean()`, `not()` | Converts/negates condition |
| Context | `position()`, `last()` | Position and size of context node-set |

Examples:

~~~text
count(/orders/order)
/orders/order[starts-with(@id, 'O-')]
/orders/order[normalize-space(customer/name)='Lan']
string(/orders/order[1]/@status)
/orders/order[number(@priority) >= 2]
~~~

XPath 1.0 string functions are not full Unicode or locale processors. `normalize-space()` only handles whitespace groups per XPath rules; it does not replace Unicode NFC/NFD normalization and does not remove diacritics or perform locale-aware case-insensitive comparisons.

## 13. Combining Multiple Node-Sets with Union

The `|` operator forms the union of two node-sets. The result contains no duplicate nodes and is ordered in document order.

~~~text
/orders/order[@status='OPEN'] | /orders/order[@status='PENDING']
//item[@sku='KB-01'] | //item[@sku='MS-02']
~~~

Union can be used when you need to select multiple groups of nodes with different conditions and process them as a single result set. Each branch must be an expression returning a node-set; do not use union to concatenate strings or add numbers.

Example:

~~~java
XPathExpression expression = xpath.compile(
        "/orders/order[@status='OPEN']"
        + " | /orders/order[@status='PENDING']");

NodeList selected = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);
~~~

The result is a `NodeList` containing the matching orders in XML document order. If the same node is selected by both branches, that node appears only once.

## 14. Namespaces Directly Affect Node Selection

An XML element name with a namespace consists of a namespace URI and a local name. A prefix in the document is merely an alias bound to a URI; two different prefixes can point to the same namespace.

~~~xml
<s:orders xmlns:s="urn:shop" xmlns:p="urn:product">
  <s:order id="O-101" status="OPEN">
    <p:item sku="KB-01">
      <p:name>Keyboard</p:name>
    </p:item>
  </s:order>
</s:orders>
~~~

In XPath, expressions use prefixes declared by the application through `NamespaceContext`:

~~~text
/s:orders/s:order
/s:orders/s:order/p:item
//p:item[@sku='KB-01']
/s:orders/s:order/p:item/p:name
~~~

The prefix in the expression does not have to match the prefix in the XML. What matters is that the prefix in XPath is mapped to the right namespace URI.

If the parser does not enable namespace awareness, the DOM may not provide namespace URIs and local names as expected. Call `DocumentBuilderFactory.setNamespaceAware(true)` before creating the parser and parsing the document.

## 15. NamespaceContext Maps Prefixes in XPath

`XPath.setNamespaceContext()` takes a `NamespaceContext` to map prefixes in the expression to namespace URIs.

~~~java
import java.util.Collections;
import java.util.Iterator;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;

xpath.setNamespaceContext(new NamespaceContext() {
    public String getNamespaceURI(String prefix) {
        if ("s".equals(prefix)) {
            return "urn:shop";
        }
        if ("p".equals(prefix)) {
            return "urn:product";
        }
        if ("xml".equals(prefix)) {
            return XMLConstants.XML_NS_URI;
        }
        return XMLConstants.NULL_NS_URI;
    }

    public String getPrefix(String namespaceURI) {
        if ("urn:shop".equals(namespaceURI)) {
            return "s";
        }
        if ("urn:product".equals(namespaceURI)) {
            return "p";
        }
        return null;
    }

    public Iterator<String> getPrefixes(String namespaceURI) {
        if ("urn:shop".equals(namespaceURI)) {
            return Collections.singleton("s").iterator();
        }
        if ("urn:product".equals(namespaceURI)) {
            return Collections.singleton("p").iterator();
        }
        return Collections.<String>emptyList().iterator();
    }
});
~~~

After setting the namespace context, you can compile expressions such as `/s:orders/s:order/p:item`. `NamespaceContext` is a configuration on the `XPath` object; set it before compiling and evaluating expressions.

In real-world applications, you can create a reusable `NamespaceContext` class to map multiple prefixes from configuration. When given an unknown prefix, return `XMLConstants.NULL_NS_URI` instead of guessing a namespace.

## 16. The Default Namespace in XML Is Not XPath's Default Namespace

A common mistake is having a default namespace in XML while using unprefixed element names in XPath.

~~~xml
<orders xmlns="urn:shop">
  <order id="O-101"/>
</orders>
~~~

The expression `/orders/order` does not select the elements above in XPath 1.0, because unprefixed names in an XPath expression have an empty namespace URI. The XML default namespace is not automatically applied to unprefixed names in XPath.

Assign an arbitrary prefix in `NamespaceContext`, for example `s` mapped to `urn:shop`, then write:

~~~text
/s:orders/s:order
~~~

The prefix `s` only exists in the XPath expression and the application's namespace context; the XML does not need to use that same prefix. This approach also applies when the XML document uses different prefixes for the same namespace URI.

## 17. Parsing XML and Evaluating XPath in Java

The following example reads XML into a DOM, compiles an expression, and retrieves the list of open orders:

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

public class XPathExample {
    public static void main(String[] args) throws Exception {
        String xml =
                "<orders>"
                + "<order id='O-101' status='OPEN'/>"
                + "<order id='O-102' status='CLOSED'/>"
                + "</orders>";

        DocumentBuilderFactory dbf =
                DocumentBuilderFactory.newInstance();
        dbf.setNamespaceAware(true);

        DocumentBuilder db = dbf.newDocumentBuilder();
        Document document = db.parse(
                new InputSource(new StringReader(xml)));

        XPath xpath = XPathFactory.newInstance().newXPath();
        XPathExpression expression = xpath.compile(
                "/orders/order[@status='OPEN']");

        NodeList orders = (NodeList) expression.evaluate(
                document, XPathConstants.NODESET);

        for (int i = 0; i < orders.getLength(); i++) {
            System.out.println(
                    orders.item(i).getAttributes()
                            .getNamedItem("id").getNodeValue());
        }
    }
}
~~~

Output:

~~~text
O-101
~~~

`DocumentBuilderFactory` creates the DOM parser; `XPathFactory` creates the `XPath` object; `compile()` validates and compiles the expression. `evaluate()` executes the expression on the document context and returns the result in the requested type.

The example omits detailed exception handling to focus on the main flow. In applications, catch specific checked exceptions and report parse or XPath errors with appropriate context.

## 18. Selecting the Result Type with XPathConstants

`XPathConstants` defines the standard result types:

| Constant | Java Type Received | Use When |
| --- | --- | --- |
| `XPathConstants.NODESET` | `NodeList` | Multiple nodes are needed |
| `XPathConstants.NODE` | `Node` | A single node is needed |
| `XPathConstants.STRING` | `String` | A string-value is needed |
| `XPathConstants.NUMBER` | `Double` | An XPath numeric value is needed |
| `XPathConstants.BOOLEAN` | `Boolean` | A true/false result is needed |

Examples:

~~~java
String orderId = xpath.evaluate(
        "string(/orders/order[1]/@id)", document);

Boolean hasOpenOrder = (Boolean) xpath.evaluate(
        "boolean(/orders/order[@status='OPEN'])",
        document, XPathConstants.BOOLEAN);

Double itemCount = (Double) xpath.evaluate(
        "count(//item)", document, XPathConstants.NUMBER);
~~~

`XPath.evaluate(expression, item)` without a return type returns a `String`. When you need `Node`, `NodeList`, `Number`, or `Boolean`, use the overload accepting a `QName` return type or `XPathExpression.evaluate()` with the corresponding constant.

XPath 1.0 numbers are represented as IEEE 754 floating-point numbers. Do not use `NUMBER` for exact financial calculations; extract the XML string and convert to `BigDecimal` in Java when business logic requires exact decimals.

## 19. Evaluating on a Context Node Instead of the Whole Document

Not every expression has to start from the document node. You can evaluate a relative expression on each selected node:

~~~java
XPathExpression itemExpression =
        xpath.compile("item[@quantity='2']");

NodeList orders = (NodeList) xpath.evaluate(
        "/orders/order", document, XPathConstants.NODESET);

for (int i = 0; i < orders.getLength(); i++) {
    Node order = orders.item(i);

    NodeList matchingItems = (NodeList) itemExpression.evaluate(
            order, XPathConstants.NODESET);

    System.out.println(matchingItems.getLength());
}
~~~

Here `item[@quantity='2']` is evaluated relative to each `order`. This is useful when you need to process each branch of an XML tree using the same expression.

The context node affects the meaning of relative paths and expressions starting with `.` or `//`. Absolute paths starting with `/` still begin at the root of the document, even when the context node passed in is a child element.

## 20. XPath Variables and Avoiding Concatenating Untrusted Data into Expressions

Do not concatenate user data directly into an XPath string:

~~~java
String userStatus = inputFromUser;
String query = "/orders/order[@status='" + userStatus + "']";
XPathExpression expression = xpath.compile(query);
~~~

If the input contains quotes or XPath syntax, the expression can be altered unintentionally. This is a form of XPath injection.

Use `XPathVariableResolver` to pass values as variables:

~~~java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPathVariableResolver;

final String wantedStatus = inputFromUser;

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("wantedStatus".equals(name.getLocalPart())) {
            return wantedStatus;
        }
        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/orders/order[@status=$wantedStatus]");

NodeList matches = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);
~~~

Variables are resolved to values rather than interpreted as part of XPath syntax. Restrict expressions to templates controlled by the application; do not allow untrusted users to submit arbitrary full XPath expressions if they are not permitted to query all data areas.

## 21. Compile Once, Evaluate Many Times

`XPath.compile()` checks syntax and creates an `XPathExpression` that can be used to evaluate multiple documents or different context nodes.

~~~java
XPath xpath = XPathFactory.newInstance().newXPath();

XPathExpression openOrders = xpath.compile(
        "/orders/order[@status='OPEN']");

NodeList firstDocument = (NodeList) openOrders.evaluate(
        documentOne, XPathConstants.NODESET);

NodeList secondDocument = (NodeList) openOrders.evaluate(
        documentTwo, XPathConstants.NODESET);
~~~

Compiling once avoids repeating expression parsing work when the same query is used many times. If an expression runs only once, calling `XPath.evaluate()` directly can be simpler.

Do not share mutable `XPath` or `XPathExpression` objects across multiple threads. The API does not guarantee these objects are thread-safe or reentrant. Create instances per thread/request, or synchronize all access if there is a specific reason to share them. Also manage the DOM so concurrent threads do not modify the tree while XPath is evaluating.
## 22. Protecting the XML Parser Against Untrusted Data

XPath only evaluates an already-parsed XML tree. Risks of unintended file reads or network access usually lie in the XML parser configuration, especially when documents contain DTDs or external entities.

With JAXP on modern JDKs, enable secure processing and restrict external resource access. The following example uses the external-access attributes available in JAXP 1.5 (modern JDKs; not part of the Java 5 baseline):

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory dbf =
        DocumentBuilderFactory.newInstance();

dbf.setNamespaceAware(true);
dbf.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

// JAXP 1.5+ trên JDK hiện đại:
dbf.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
dbf.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
~~~

The attributes above restrict the parser from accessing external DTDs and schemas. XML providers may differ in feature support; if a required security setting is not supported by the provider, stop processing and fix the configuration rather than silently ignoring it.

`FEATURE_SECURE_PROCESSING` is one layer of defense, not a sole guarantee that all external entities are disabled across all providers. For older runtimes, configure anti-DTD/external-entity features according to the documentation of the parser provider in use and test the actual behavior. Do not rely solely on `setExpandEntityReferences(false)` to prevent XXE.

Do not allow untrusted XML to freely access files or URLs via DTDs/schemas. XPath expressions also need to be constrained; a secure parser does not prevent users from submitting overly expensive XPath expressions or querying data outside business scope.

## 23. Errors When Creating, Compiling, and Evaluating XPath

Different steps can raise different errors:

| Stage | Common Exception | Cause |
| --- | --- | --- |
| Creating XPathFactory | `XPathFactoryConfigurationException` | Provider cannot be found or configured |
| Compiling expression | `XPathExpressionException` | Invalid XPath syntax or unresolved prefix |
| Evaluating | `XPathExpressionException` | Error while evaluating expression or resolver |
| Creating DOM parser | `ParserConfigurationException` | Parser does not support requested configuration |
| Parsing XML | `SAXException`, `IOException` | Malformed XML or source read error |

Separate XML parsing errors from XPath errors. If the XML cannot be parsed, there is no DOM to evaluate. If the XPath syntax is invalid, the error occurs during compilation; if the expression is valid but matches no nodes, the result may be an empty `NodeList` rather than an exception.

~~~java
try {
    XPathExpression expression = xpath.compile(
            "/orders/order[@status='OPEN']");

    NodeList orders = (NodeList) expression.evaluate(
            document, XPathConstants.NODESET);

    System.out.println(orders.getLength());
} catch (XPathExpressionException e) {
    throw new IllegalArgumentException(
            "Invalid or failed XPath expression", e);
}
~~~

Do not catch `Exception` and return an empty result because that hides configuration, syntax, or data errors. If expressions are defined by the application, compile them during component initialization to detect errors early.

## 24. Limitations of XPath 1.0 in Java SE

Java SE's standard `javax.xml.xpath` API is based on XPath 1.0. Therefore, constructs such as sequences, `for` expressions, `let`, `if then else`, type constructors, or XPath 2.0/3.1 functions such as `lower-case()` do not exist in the default XPath 1.0 provider.

Key points to remember:

- XPath 1.0 only has the basic types node-set, string, number, and boolean.
- XPath 1.0 numbers use IEEE 754 double, not exact decimal.
- String functions do not provide full Unicode/locale handling.
- There are no sequence types or XPath 2.0+ expression syntax.
- Namespaces must be explicitly mapped in `NamespaceContext`.
- Alternative providers may support other XPath versions, but API, license, maintenance, and compatibility must be checked.

If you only need to select nodes by paths, attributes, namespaces, and predicates, XPath 1.0 is usually sufficient. If business requirements need XPath 2.0/3.1, choose an implementation with explicit support and write tests against that XPath version; do not write new expressions relying on syntax absent from default JAXP.

## 25. XPath Numbers Do Not Replace BigDecimal

In XPath 1.0, number conversion is based on binary64 floating-point numbers. This is suitable for simple filtering, but not suitable for financial calculations requiring exact decimals.

For example, expressions like:

~~~text
//item[number(price) > 20]
sum(//item/price)
~~~

can be useful for filtering or quick statistics. However, if an exact decimal sum of prices is needed, select the value nodes and convert their content to `BigDecimal`:

~~~java
NodeList prices = (NodeList) xpath.evaluate(
        "//item/price", document, XPathConstants.NODESET);

BigDecimal total = BigDecimal.ZERO;

for (int i = 0; i < prices.getLength(); i++) {
    String text = prices.item(i).getTextContent();
    total = total.add(new BigDecimal(text.trim()));
}
~~~

The example above uses `Node.getTextContent()`, available since DOM Level 3 and Java 5. If XML data has complex content, specify clearly which elements may contain text and validate the format before creating `BigDecimal`.

Do not use `Double.parseDouble()` and then convert to `BigDecimal` when the original data source is a decimal string. Construct `BigDecimal` directly from the string to preserve the exact digits carried in the XML.

## 26. Choosing DOM, XPath, or a Streaming Parser?

XPath is commonly used with DOM because DOM represents the entire XML as an in-memory tree. This is convenient when querying multiple locations or navigating back and forth between nodes.

| Approach | Suitable When | Limitations to Consider |
| --- | --- | --- |
| DOM + XPath | Moderately sized documents, need to query multiple paths | Keeps XML tree in memory |
| DOM traversal | Small structure, simple and fixed logic | Many manual loops if queries are complex |
| SAX | Sequential event-based processing, little need to retain full tree | Hard to revisit previously passed nodes |
| StAX | Streaming XML reading and controlling read progress | Does not evaluate XPath directly on the full tree |

SAX remains a standard API used for event-based processing. StAX has been in Java since version 6. For very large XML files, a streaming parser can be used to retain only needed data; if XPath across the whole tree is needed, DOM is usually simpler, though memory usage must be accounted for.

Do not choose XPath merely because expressions are short. Consider document size, query count, random-access needs, and memory requirements.

## 27. Performance and Maintainability of Expressions

Several principles help keep queries understandable and efficient:

- Compile repeated expressions; do not recompile inside every loop unnecessarily.
- Narrow the context node instead of always querying `//` across the whole document when the target branch is known.
- Avoid duplicating many similar expressions; define expressions as constants or named configuration.
- Use explicit namespace prefixes in documents with namespaces.
- Avoid building XPath strings by concatenating data; use a variable resolver.
- Check for empty results before accessing `item(0)`.
- Measure performance with realistic XML sizes and the actual system provider.

The expression `//item` may have to inspect many nodes. If you know items only live under `/orders/order`, writing a specific path makes intent clearer and narrows the search scope.

Do not optimize by writing unreadable XPath. An expression that is easy to inspect, tested, and descriptively named usually has higher maintainability value than a shortened but obscure expression.

## 28. Testing XPath for Structure and Namespaces

A good test suite should check both expressions and XML data:

1. XML with one matching node and multiple matching nodes.
2. No matching nodes; `NodeList` must be empty.
3. Missing, empty, and populated attributes.
4. Deeply nested nodes and sibling relationships.
5. Positional predicates `[1]`, `[last()]`, and `(//item)[1]`.
6. Namespace prefix in XML different from the prefix used in XPath.
7. XML using a default namespace.
8. Text nodes interleaved between child elements.
9. Values with leading/trailing whitespace and Unicode characters.
10. Syntactically invalid expressions must report a compile error.
11. XPath variables containing quotes and XPath-syntax-like strings.
12. XML with DTDs or external entities must obey security settings.
13. Large XML needs timing and memory checks.
14. The XPath provider on the deployment runtime must support the exact expression version.

When checking node counts, assert `NodeList.getLength()`. When checking a single node, verify non-null before reading attributes or text. When checking strings, clarify whether whitespace is trimmed; XPath `string()` does not trim automatically.

## 29. Common Pitfalls

| Mistake | Consequence | How to Handle |
| --- | --- | --- |
| Using XPath like XML string search | Fails to understand tree structure | Write location paths based on nodes |
| Confusing `/` with the document element | Wrong context selected | `/` is the document node; `/orders` is the element |
| Using `//` without considering context | Broader query than intended | Choose a specific context node and path |
| Using `@id` like a child element | Attribute not found | Use the attribute axis |
| Treating attributes as child nodes | Misunderstands XPath tree | Attributes have their own axis |
| Using `//item[1]` when wanting the first node in the whole document | Gets first item of each parent | Use `(//item)[1]` |
| Ignoring namespaces | Namespaced nodes are not selected | Enable namespace-aware and set `NamespaceContext` |
| Thinking XML default namespace automatically applies to XPath | Unprefixed path returns empty | Use an arbitrary prefix mapped to the URI |
| Concatenating input into XPath | XPath injection | Use `XPathVariableResolver` |
| Using XPath NUMBER for money | Rounding error from binary64 | Convert text to `BigDecimal` |
| Thinking default XPath supports 2.0/3.1 | Compilation fails | Use XPath 1.0 syntax or an appropriate provider |
| Ignoring parser security | XXE / external resource read risk | Configure parser against external access |
| Sharing XPathExpression across threads | Unsafe concurrent access | Separate instances or synchronize |
| Not distinguishing errors from empty results | Hides parse/compile errors | Catch exceptions at the appropriate stage |

## 30. Practice Exercises

An application receives an orders XML document with namespaces and needs to find open orders, select items by SKU, and compute the total price using `BigDecimal`.

**Questions:**

1. Write an XPath selecting all orders with status `OPEN`.
2. Write an XPath selecting the item with SKU `KB-01`.
3. Why is `NamespaceContext` needed when XML uses namespaces?
4. If the XML uses a default namespace, does `/orders/order` select the elements?
5. Write an expression selecting the first item of each order.
6. Write an expression selecting the first item across the entire document.
7. Which `XPathConstants` constant returns a `NodeList`?
8. Which Java type receives an XPath `NUMBER` result?
9. Why should monetary totals not be calculated using XPath `sum()`?
10. How do you pass `status` via `XPathVariableResolver`?
11. Why must input not be concatenated directly into an XPath expression?
12. What configuration is needed to restrict the parser from accessing external DTDs/schemas on modern JDKs?
13. When should StAX be chosen over DOM + XPath?
14. Why should an `XPathExpression` not be arbitrarily shared across threads?

### Guided Answers

1. `/s:orders/s:order[@status='OPEN']` with prefix `s` mapped to the correct namespace URI.
2. `//p:item[@sku='KB-01']` with prefix `p` mapped to the product namespace.
3. XPath needs to map expression prefixes to namespace URIs to match expanded names.
4. No, unprefixed names in XPath 1.0 have an empty namespace URI.
5. `/s:orders/s:order/p:item[1]`.
6. `(//p:item)[1]`.
7. `XPathConstants.NODESET`.
8. `Double`.
9. XPath 1.0 numbers are IEEE 754 doubles, not exact decimals.
10. Set an `XPathVariableResolver` and use the `$wantedStatus` variable in the expression.
11. Input can alter the query syntax and cause XPath injection.
12. Enable `FEATURE_SECURE_PROCESSING` and restrict `ACCESS_EXTERNAL_DTD`/`ACCESS_EXTERNAL_SCHEMA` on modern JAXP; verify provider support.
13. When XML is large and processed sequentially, without needing to hold the whole tree or perform random queries.
14. The API does not guarantee `XPathExpression` is thread-safe/reentrant.

## 31. Checklist When Writing XPath in Java

Before putting a query into an application, check:

1. **Model:** Has the XML been parsed into DOM with namespace-awareness properly configured?
2. **Context:** Does the expression run from the document node or a specific context node?
3. **Path:** Are absolute/relative paths and `//` properly scoped?
4. **Node type:** Are you selecting elements, attributes, text, or other nodes?
5. **Axis:** Do child, descendant, parent, or sibling axes match the intended relationship?
6. **Predicate:** Do conditions and `[1]`/`last()` positions have the intended semantics?
7. **Namespace:** Have all prefixes in XPath been mapped to URIs?
8. **Return type:** `NODE`, `NODESET`, `STRING`, `NUMBER`, or `BOOLEAN`?
9. **Variables:** Does dynamic data use `XPathVariableResolver`?
10. **Errors:** Are compile/parse/evaluate errors handled separately?
11. **Security:** Does the parser block external access appropriate for the runtime?
12. **Version:** Is the expression within XPath 1.0 if using the default provider?
13. **Precision:** Are monetary amounts converted to `BigDecimal` in Java?
14. **Concurrency:** Are `XPathExpression` and DOM shared mutably across threads?
15. **Performance:** Are expressions recompiled unnecessarily or searching `//` too broadly?
16. **Tests:** Are there tests for namespaces, empty nodes, positions, Unicode, and untrusted XML?

XPath provides a way to describe paths, axes, attributes, and node selection conditions in an XML tree. In Java, `javax.xml.xpath` lets you compile and evaluate XPath 1.0 expressions on a DOM, and return results as a node, node-set, string, number, or boolean. Handle namespaces explicitly, pass dynamic values using a variable resolver, configure parsers securely, and use `BigDecimal` when business logic requires exact decimals. These skills remain useful when integrating XML in modern Java.
