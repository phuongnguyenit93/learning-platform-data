# Predicates and Positional Filtering in XPath Expressions

XPath is an expression language for selecting nodes in an XML document. An expression can follow a path, filter by attributes or content, and select elements at a specific position within the current node set. The two functions `position()` and `last()` are the foundation for expressing conditions such as the first element, the last element, the first three elements, or elements at odd positions.

The most important point when writing a predicate is that position is always calculated within the **context node list** of the predicate currently executing. Therefore, `//book[1]` and `(//book)[1]` are not the same: the first expression selects the first book in each matching sibling group, whereas the second expression selects a single first book across the entire result in document order.

In Java, the standard `javax.xml.xpath` API has existed since Java 5 and provides XPath 1.0 through JAXP. The examples below use this API together with DOM; knowledge of predicates and positions still applies in modern XPath systems.

## 1. A Predicate Is a Filtering Condition

A predicate is an expression placed inside square brackets `[...]` after a path step or a node-set. A predicate retains those nodes that satisfy the condition:

```xml
<library>
  <section id="north">
    <book id="n1" lang="vi"><title>Java</title><price>120</price></book>
    <book id="n2" lang="en"><title>XML</title><price>80</price></book>
    <book id="n3" lang="vi" archived="true"><title>XPath</title><price>150</price></book>
  </section>
  <section id="south">
    <book id="s1" lang="en"><title>Collections</title><price>95</price></book>
    <book id="s2" lang="vi"><title>Concurrency</title><price>210</price></book>
  </section>
</library>
```

With the XML above, some common conditions:

| XPath | Meaning |
| --- | --- |
| `//book[@lang='vi']` | Books whose `lang` attribute equals `vi` |
| `//book[@id='n2']` | Book whose `id` equals `n2` |
| `//book[title]` | Books that have a `title` child element |
| `//book[not(@archived)]` | Books without an `archived` attribute |
| `//book[number(price) > 100]` | Books with a price greater than 100 |
| `//book[@lang='vi' and not(@archived)]` | Vietnamese books not marked `archived` |

Predicates can use attributes, child elements, comparisons, XPath functions, and logical operators. Conditions are evaluated against the current context node, so the same subexpression can yield different results when placed at different path steps.

## 2. Context Node, Context Position, and Context Size

When XPath evaluates a predicate, it has a context consisting of the node being tested and the list of nodes within which position is computed:

- **Context node:** the current node being evaluated.
- **Context position:** the position of the current node in the context node list, starting at 1.
- **Context size:** the total number of nodes in the context node list.

Two XPath 1.0 functions read positional information:

| Function | Return Value |
| --- | --- |
| `position()` | Current position, starting at 1 |
| `last()` | Number of nodes in the context node list |

For example, `/library/section/book[position() = 1]` gets the first book in each section. When the `book` step is evaluated for section `north`, the context list consists of `n1`, `n2`, `n3`; for section `south`, the context list consists of `s1`, `s2`.

`position()` and `last()` are not global sequence numbers of a node in the document. They only have meaning within the context list of the predicate being evaluated.

## 3. Numeric Predicates Are Shorthand for Position

In XPath 1.0, a predicate whose result is a number is interpreted as comparing that number to the context position. Thus:

| Predicate | Interpretation |
| --- | --- |
| `book[1]` | `book[position() = 1]` |
| `book[2]` | `book[position() = 2]` |
| `book[last()]` | Book at the last position |
| `book[position() = last()]` | Same meaning as `book[last()]` |
| `book[position() = 3]` | Book at the third position |

Positions start at 1, not 0 like Java array indices. `book[0]` does not select the first element; it matches no nodes because there is no context position equal to 0.

A predicate returning a boolean is retained when the value is `true`. A predicate returning a number is retained when that number equals the context position. This is an XPath 1.0 rule; you should not apply Java array-indexing intuition to XPath expressions.

## 4. Selecting the First and Last Elements

Common patterns:

```xpath
/library/section/book[1]
/library/section/book[last()]
/library/section/book[position() = 2]
/library/section/book[last() - 1]
```

With the sample XML:

- `/library/section/book[1]` selects `n1` and `s1`.
- `/library/section/book[last()]` selects `n3` and `s2`.
- `/library/section/book[2]` selects `n2` and `s2`.
- `/library/section/book[last() - 1]` selects `n2` and `s1`.

The reason is that each `section` creates its own context list for its direct child `book` elements. XPath does not merge all books in the document into a single list at this step.

## 5. Distinguishing //book[1] and (//book)[1]

This is a very important distinction:

```xpath
//book[1]
(//book)[1]
```

`//book[1]` applies the predicate at each step selecting child `book` elements during `descendant-or-self` expansion. The result is the books that come first within their respective parent's sibling book group. With the sample XML, the result includes `n1` and `s1`.

`(//book)[1]` first builds a node-set of all matching books in the document, and then the outer filter expression selects the first node in document order. The result contains only `n1`.

Similarly:

| XPath | Result on Sample XML |
| --- | --- |
| `//book[last()]` | `n3` and `s2`: the last book in each sibling group |
| `(//book)[last()]` | `s2`: the last book in the entire result |
| `//book[position() <= 2]` | The first two books in each section |
| `(//book)[position() <= 2]` | The first two books in the entire document |

When you want to limit a global result, use parentheses to filter the resulting node-set. When you want to filter per parent, place the predicate directly on the path step.

## 6. Predicates Are Applied Sequentially

Multiple predicates on the same step are applied from left to right. Each subsequent predicate receives the context list already filtered by the previous predicate:

```xpath
//book[@lang='vi'][1]
//book[1][@lang='vi']
```

These two expressions are different:

- `//book[@lang='vi'][1]`: filters Vietnamese books first, then selects the first Vietnamese book in each sibling group.
- `//book[1][@lang='vi']`: selects the first book in each sibling group first, then retains it only if `lang` equals `vi`.

With the sample XML, the first expression selects `n1` and `s2`. The second expression selects only `n1` because the first book of section `south` is `s1`, which has `lang` equal to `en`.

Another example:

```xpath
//book[position() <= 3][last()]
```

The first predicate keeps at most the first three books of each context list. The second predicate selects the last element in that filtered list, meaning the third book if there are at least three books, or the last book if the group has fewer than three.

Predicate order can change the result; read expressions from left to right and determine the new context size after each filtering step.

## 7. Selecting Elements by Odd, Even, or Range Positions

XPath 1.0 supports the arithmetic operator `mod`:

```xpath
//book[position() mod 2 = 1]
//book[position() mod 2 = 0]
//book[position() <= 3]
//book[position() >= 2 and position() <= 4]
```

Meaning:

- Odd positions: 1, 3, 5, ...
- Even positions: 2, 4, 6, ...
- First three elements: position not greater than 3.
- From the second to the fourth element: position within the range 2 to 4.

Positions are still computed per context list. Thus `//book[position() mod 2 = 1]` selects `n1`, `n3`, and `s1`, not books at odd positions in a single global list.

## 8. Filtering by Attributes and Content Before Selecting Position

Data conditions can be combined with positional conditions:

```xpath
//book[@lang='vi'][1]
//book[number(price) > 100][last()]
//book[normalize-space(title) != ''][position() <= 2]
```

The first example selects the first Vietnamese book in each group. The second example filters books with a price greater than 100 and then selects the last book in each filtered group. The third example retains only books whose `title` is non-empty after normalizing whitespace, and then takes at most the first two books.

In XPath 1.0:

- `@lang` references the `lang` attribute of the context node.
- `price` is the node-set of direct child `price` elements.
- `number(price)` converts the node's string-value to a number; if it cannot be converted, the result is `NaN`.
- `normalize-space(title)` strips leading/trailing whitespace and collapses consecutive whitespace sequences.
- `not(@archived)` checks that the `archived` attribute does not exist or the attribute node-set is empty.

If numeric data may contain locale-specific decimal commas or formats that are not valid XPath numbers, normalize the XML before querying. XPath 1.0 does not automatically understand all locale number formats.

## 9. Forward and Reverse Axes Affect Position

XPath has axes to navigate from the context node. Positional order depends on the axis direction:

- **Forward axis:** nodes are ordered in document order.
- **Reverse axis:** nodes are ordered in reverse document order.

Example with sibling books in the same section:

```xpath
following-sibling::book[1]
preceding-sibling::book[1]
```

`following-sibling::book[1]` selects the nearest next book after the current node. `preceding-sibling::book[1]` selects the book immediately before the current node, because `preceding-sibling` is a reverse axis and position 1 is the nearest node in the axis direction.

Some other reverse axes:

| Axis | Predicate Example | Meaning of Position 1 |
| --- | --- | --- |
| `ancestor::` | `ancestor::section[1]` | Nearest ancestor `section` |
| `preceding::` | `preceding::book[1]` | Nearest `book` preceding the context node |
| `preceding-sibling::` | `preceding-sibling::book[1]` | Nearest preceding sibling `book` |

If you need the farthest node along a reverse axis, you can use `last()` in that axis's context list. For example, `preceding-sibling::book[last()]` selects the farthest preceding sibling book.

Parentheses can change how order is interpreted when switching from an axis step to a filter expression. `preceding-sibling::book[1]` applies the predicate directly on the reverse axis, so it gets the nearest node. `(preceding-sibling::book)[1]` filters the node-set after evaluating the parenthesized expression in document order, so it gets the earliest node among the preceding siblings. When you need the nearest node, keep the predicate directly on the reverse axis.

## 10. Combining Multiple Logical Conditions

Predicates support `and`, `or`, and `not()`:

```xpath
//book[@lang='vi' and not(@archived)]
//book[@lang='vi' or @lang='en']
//book[number(price) >= 100 and position() <= 2]
```

Logical conditions are evaluated on the same context node. `position()` in a predicate combined with an attribute condition is still the node's position in the context list at the current step.

Do not use Java syntax such as `&&`, `||`, or `!` in XPath. XPath operators are the keywords `and`, `or`, and the function `not()`.

## 11. Using XPath in Java with JAXP

The `javax.xml.xpath` API provides ways to compile and evaluate expressions. The following example parses XML into a DOM and retrieves at most the first two Vietnamese books in each section:

```java
import java.io.StringReader;

import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;

import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;
import org.xml.sax.InputSource;

public class XPathPositionExample {
    public static void main(String[] args) throws Exception {
        String xml =
                "<library>" +
                "  <section id='north'>" +
                "    <book id='n1' lang='vi'><title>Java</title></book>" +
                "    <book id='n2' lang='en'><title>XML</title></book>" +
                "    <book id='n3' lang='vi'><title>XPath</title></book>" +
                "  </section>" +
                "  <section id='south'>" +
                "    <book id='s1' lang='en'><title>Collections</title></book>" +
                "    <book id='s2' lang='vi'><title>Concurrency</title></book>" +
                "  </section>" +
                "</library>";

        DocumentBuilderFactory dbf =
                DocumentBuilderFactory.newInstance();
        dbf.setNamespaceAware(true);
        DocumentBuilder builder = dbf.newDocumentBuilder();
        Document document = builder.parse(
                new InputSource(new StringReader(xml)));

        XPath xpath = XPathFactory.newInstance().newXPath();
        XPathExpression expression = xpath.compile(
                "/library/section/book[@lang='vi'][position() <= 2]");

        NodeList books = (NodeList) expression.evaluate(
                document, XPathConstants.NODESET);

        for (int i = 0; i < books.getLength(); i++) {
            Element book = (Element) books.item(i);
            System.out.println(book.getAttribute("id"));
        }
    }
}
```

The output is `n1`, `n3`, and `s2`. The first predicate filters by `lang` in each section; the second predicate retains at most two elements in the filtered Vietnamese list. In this example, section `north` has two Vietnamese books and section `south` has one.

`XPathFactory` creates the XPath provider, `XPath` compiles the expression into an `XPathExpression`, and `evaluate()` runs the expression on the context node. Use `XPathConstants.NODESET` when the result consists of multiple nodes; cast to `NodeList` to iterate.

Common result types:

| QName | Java Type on evaluate |
| --- | --- |
| `XPathConstants.NODESET` | `NodeList` |
| `XPathConstants.NODE` | `Node` |
| `XPathConstants.STRING` | `String` |
| `XPathConstants.NUMBER` | `Double` |
| `XPathConstants.BOOLEAN` | `Boolean` |

Example counting books:

```java
Double count = (Double) xpath.evaluate(
        "count(//book)", document, XPathConstants.NUMBER);
System.out.println(count);
```

Example checking whether any Vietnamese book exists:

```java
Boolean exists = (Boolean) xpath.evaluate(
        "//book[@lang='vi']",
        document,
        XPathConstants.BOOLEAN);
```

## 12. Namespaces and Element Names in XPath

If XML uses a default namespace, unprefixed element names in XPath will not automatically match that namespace. Example:

```xml
<library xmlns="urn:books">
  <book lang="vi"><title>Java</title></book>
</library>
```

The expression `//book` does not select `book` in this example because XPath 1.0 treats unprefixed names as belonging to no-namespace. You must bind a prefix in `NamespaceContext`:

```java
xpath.setNamespaceContext(new NamespaceContext() {
    public String getNamespaceURI(String prefix) {
        if ("b".equals(prefix)) {
            return "urn:books";
        }
        return XMLConstants.NULL_NS_URI;
    }

    public String getPrefix(String namespaceURI) {
        if ("urn:books".equals(namespaceURI)) {
            return "b";
        }
        return null;
    }

    public Iterator getPrefixes(String namespaceURI) {
        if ("urn:books".equals(namespaceURI)) {
            return Collections.singleton("b").iterator();
        }
        return Collections.emptyList().iterator();
    }
});

XPathExpression expression = xpath.compile(
        "/b:library/b:book[@lang='vi'][1]");
```

The snippet requires importing `javax.xml.namespace.NamespaceContext`, `javax.xml.XMLConstants`, `java.util.Collections`, and `java.util.Iterator`. The prefix `b` is an alias chosen by the application; it does not have to match the prefix in the XML document, it only needs to map to the right namespace URI.

Set `NamespaceContext` before compiling the expression. In expressions with namespaces, predicates still compute position within the matching node group after element name steps have been resolved via the namespace URI.

## 13. Passing Values with XPathVariableResolver

Do not concatenate user input directly into an XPath string. When filtering by a dynamic value, use a variable:

```java
final String requestedLanguage = "vi";

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        if ("lang".equals(variableName.getLocalPart())) {
            return requestedLanguage;
        }
        return null;
    }
});

XPathExpression expression = xpath.compile(
        "//book[@lang=$lang][position() <= 2]");
```

The example requires importing `javax.xml.xpath.XPathVariableResolver` and `javax.xml.namespace.QName`. The `$lang` variable is supplied by the resolver when the expression runs. This keeps data values separate from XPath syntax, avoiding quote bugs and reducing the risk of XPath injection from concatenating input into the expression.

The resolver must return a Java type appropriate for the XPath value needed. If an expression uses a variable not supported by the resolver, handle it explicitly instead of returning a default value that could make the query wrong.

## 14. XPath 1.0 Limitations and Java Versions

JAXP `javax.xml.xpath` standardizes XPath 1.0. The `position()`, `last()`, predicate, axis, and operator examples in this lesson all belong to XPath 1.0.

Points to distinguish:

- The JAXP XPath API has existed since Java 5 and remains present in modern JDKs.
- XPath 2.0 and XPath 3.x are not the languages provided by this standard JAXP XPath API.
- If an application needs newer XPath features such as sequences, a richer type system, or advanced functions, choose a compatible engine like Saxon and verify the library's version, license, and maintenance.
- Do not mix XPath 2.0/3.x syntax into expressions run by a provider that only supports XPath 1.0.

`javax.xml.xpath` is not a legacy API merely because it was introduced in Java 5. It remains the standard choice when requirements fit XPath 1.0 and JAXP.

## 15. Common Pitfalls

| Mistake | Why It Is Wrong | How to Handle |
| --- | --- | --- |
| Thinking position starts at 0 | XPath numbers positions starting at 1 | Use `[1]` for the first element |
| Thinking `//book[1]` is the first book in the whole document | Predicate runs within each matching context group | Use `(//book)[1]` if a single global first node is needed |
| Thinking `//book[last()]` is the last book in the whole document | `last()` applies within each context list | Use `(//book)[last()]` for the global last result |
| Reordering predicates arbitrarily | Subsequent predicates use the previously filtered list | Determine filtering order and position explicitly |
| Using `[0]` to get the first element | There is no context position 0 | Use `[1]` |
| Confusing forward and reverse axes | `[1]` on a reverse axis gets the nearest node in the reverse direction | Understand axis order before using position |
| Using `&&` or `||` | Not XPath operators | Use `and`, `or`, `not()` |
| Using unprefixed element names with XML that has a default namespace | XPath 1.0 does not apply the default namespace automatically | Configure `NamespaceContext` and use a prefix |
| Casting `evaluate` result to the wrong type | `QName` determines the Java result type | Use the right `XPathConstants` and cast type |
| Concatenating input into the XPath expression | Can cause quote errors or XPath injection | Use `XPathVariableResolver` |
| Assuming JAXP provides XPath 2.0/3.x | This standard API defines XPath 1.0 | Choose another engine if a newer language version is needed |

## 16. Practice Exercises

### Exercise 1 — Where Does Position Start?

In XPath, which elements does `/library/section/book[1]` select?

**Answer:** the first book in each section, because position starts at 1 and a separate context list is created for each section.

### Exercise 2 — A Single Global First Element

To get the single first book in the entire document, should you use `//book[1]` or `(//book)[1]`?

**Answer:** use `(//book)[1]`. The expression without parentheses selects the first book in each sibling group.

### Exercise 3 — Sequential Predicates

With the sample XML, how do the results of `//book[@lang='vi'][1]` and `//book[1][@lang='vi']` differ?

**Answer:** the first expression selects `n1` and `s2`; the second expression selects only `n1` because the first book of section `south` is `s1`, which has `lang=en`.

### Exercise 4 — Selecting the Last Element

What is the difference between `//book[last()]` and `(//book)[last()]`?

**Answer:** the first expression selects the last book in each sibling group (`n3`, `s2`); the second expression selects the last book of the entire result (`s2`).

### Exercise 5 — Reverse Axis

Why does `preceding-sibling::book[1]` select the nearest book preceding the current node?

**Answer:** `preceding-sibling` is a reverse axis, so context position 1 is the nearest node in the axis direction.

### Exercise 6 — Filtering by Odd Positions

Write an XPath selecting books at odd positions in each section.

**Answer:** `/library/section/book[position() mod 2 = 1]`.

### Exercise 7 — Java evaluate

When an expression returns multiple elements, which `XPathConstants` value should be used and what type should it be cast to?

**Answer:** use `XPathConstants.NODESET` and cast the result to `NodeList`.

### Exercise 8 — Dynamic Values

Why should `XPathVariableResolver` be used when filtering by a user-selected language?

**Answer:** the resolver passes the value as separate data rather than concatenating it into the expression syntax; this avoids quote errors and reduces the risk of XPath injection.

## Key Takeaways

- Predicate `[...]` filters nodes by condition; `position()` is the current position and `last()` is the context list size, both starting at 1.
- `book[1]` is shorthand for `book[position() = 1]`; `book[0]` selects no nodes.
- Predicates are applied sequentially from left to right; each subsequent predicate uses the filtered context list.
- `//book[1]` selects the first book in each sibling group; `(//book)[1]` selects the first book of the entire result.
- `last()` is also context-dependent: `//book[last()]` per group, `(//book)[last()]` globally.
- On reverse axes such as `preceding-sibling::` and `ancestor::`, position 1 is the nearest node in the axis direction.
- JAXP `javax.xml.xpath` has been available since Java 5 and standardizes XPath 1.0; use `NamespaceContext` for XML with namespaces.
- Use `XPathVariableResolver` for dynamic values; do not concatenate user input directly into expressions.
- If XPath 2.0/3.x is needed, choose a separate supporting engine; do not assume the JAXP XPath 1.0 provider includes that syntax.
