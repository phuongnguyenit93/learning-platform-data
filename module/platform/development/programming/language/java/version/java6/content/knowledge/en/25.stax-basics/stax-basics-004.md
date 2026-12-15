# Namespaces, QName, and Distinguishing Local Name from Prefix in StAX

## 1. The Problem: Same XML Name Does Not Necessarily Mean the Same Meaning

When processing XML with StAX, a Java application may receive documents from multiple providers. The exact same logical element can be written using two different prefixes:

~~~xml
<a:item xmlns:a="urn:example:order"/>
~~~

~~~xml
<b:item xmlns:b="urn:example:order"/>
~~~

These two elements share the **same XML namespace identity**, even though their displayed names differ. Conversely:

~~~xml
<p:item xmlns:p="urn:example:order"/>
~~~

~~~xml
<p:item xmlns:p="urn:example:inventory"/>
~~~

These two elements use the **same prefix** `p` and the same local name `item`, yet carry **two different identities** because their namespace URIs differ.

This is the core takeaway of the lesson:

> In namespace-aware XML, the identity of an element or attribute is its **expanded name = (namespace URI, local name)**. The prefix is merely a syntactic alias depending on the document and declaration scope.

StAX, short for *Streaming API for XML*, provides current APIs in the `java.xml` module:

- `javax.xml.stream.XMLInputFactory` creates namespace-aware parsers.
- `javax.xml.stream.XMLStreamReader` reads XML event by event (cursor API).
- `javax.xml.namespace.QName` stores the namespace URI, local part, and an optional prefix to preserve lexical info.
- `javax.xml.namespace.NamespaceContext` looks up prefixes within the current scope.
- `javax.xml.stream.XMLOutputFactory` and `XMLStreamWriter` write XML, including prefix/namespace bindings.
- `XMLEventReader`/`StartElement` provide the event-object API alternative if you prefer events decoupled from the cursor.

These APIs remain usable on **Java 17+**, without needing legacy XML libraries. This article moves from concepts to two standalone Java programs compiled and executed on JDK 24 with `javac --release 17`.

## 2. Four Terms You Must Distinguish

| Term | Example | Meaning |
| --- | --- | --- |
| **Prefix** | `o` in `o:item` | Short alias declared via `xmlns:o="..."` |
| **Local name / local part** | `item` | Name part after `:`; if unprefixed, the entire lexical name |
| **Namespace URI** | `urn:example:order` | String identifying the namespace, referenced by a prefix or default namespace |
| **Expanded name** | `{urn:example:order}item` | The pair **(namespace URI, local part)** used to distinguish logical names |

When writing:

~~~xml
<o:item xmlns:o="urn:example:order"/>
~~~

we have:

~~~text
Lexical QName:   o:item
Prefix:          o
Local name:      item
Namespace URI:   urn:example:order
Expanded name:   {urn:example:order}item
~~~

**A namespace URI is an identifier, not necessarily a URL to fetch over the network.** For example, `urn:example:order` is not an address to download an XML schema from. Even an HTTP-shaped namespace URI does not imply StAX must fetch content from that URL when identifying element names. Never perform network calls just to check which namespace an XML element belongs to.

W3C specifies that namespace URIs are compared as URI-reference strings per XML Namespaces rules (case-sensitive); do not normalize `http://...` with `https://...`, append slashes, or percent-decode. Two URIs that look related yet **differ as strings** remain two distinct namespaces.

### 2.1. A Prefix Is Not a Schema's Identity

In the document:

~~~xml
<inv:order xmlns:inv="urn:example:order">
  <inv:item/>
</inv:order>
~~~

`inv` is a prefix chosen by the document author. Another document might write:

~~~xml
<order xmlns="urn:example:order">
  <item/>
</order>
~~~

Both versions use the same URI and local names, so corresponding elements have identical expanded names. A namespace-aware reader recognizes this; code matching names via `reader.getPrefix().equals("inv")` will miss the second document.

### 2.2. Local Name Alone Is Also Insufficient

If a document contains:

~~~xml
<root xmlns:x="urn:example:order"
      xmlns:y="urn:example:product">
  <x:item/>
  <y:item/>
</root>
~~~

both have `getLocalName() == "item"`, yet mean different business concepts. Selecting "order item" elements must check **both namespace URI and local name**, e.g., `new QName("urn:example:order", "item")`.

## 3. Default Namespace: Why Unprefixed Names Still Have a Namespace

With:

~~~xml
<order xmlns="urn:example:order">
  <item/>
</order>
~~~

both `order` and `item` have no lexical prefix, yet belong to `urn:example:order`. When StAX reads the `item` element:

~~~text
reader.getLocalName()    -> item
reader.getNamespaceURI() -> urn:example:order
reader.getPrefix()       -> null or "" depending on provider/API contract
reader.getName()         -> {urn:example:order}item
~~~

An element's prefix value **is not guaranteed to be a meaningful non-null string**; the Javadoc allows `getPrefix()` to return `null` when there is no prefix. Use null-safe comparisons when printing prefixes. **Never** infer "empty prefix = empty namespace."

### 3.1. Default Namespaces Have Scope

An `xmlns="..."` declaration applies from the declaring element's start-tag to its matching end-tag, except inside child scopes that declare a new default namespace.

~~~xml
<root xmlns="urn:example:order">
  <item/>
  <other xmlns="urn:example:other">
    <item/>
  </other>
  <plain xmlns="">
    <item/>
  </plain>
</root>
~~~

The `item` elements have different expanded names:

| Path | Expanded Name |
| --- | --- |
| `root/item` | `{urn:example:order}item` |
| `root/other/item` | `{urn:example:other}item` |
| `root/plain/item` | `{}item`, meaning **no namespace** |

`xmlns=""` resets the default namespace to **no namespace** for unprefixed elements within that scope (per XML Namespaces 1.0). It **does not** remove explicitly declared prefixes—for instance, `xmlns:m` remains active for `m`-prefixed elements or attributes.

### 3.2. Very Important Rule: Default Namespace **Does Not Apply** to Unprefixed Attributes

Consider:

~~~xml
<order xmlns="urn:example:order"
       xmlns:m="urn:example:meta"
       id="R1"
       m:id="M1"/>
~~~

Here there are **two attributes with the same local name `id`** without colliding in identity:

| Component | Prefix | Namespace URI | Local Name |
| --- | --- | --- | --- |
| Element `order` | None | `urn:example:order` | `order` |
| Attribute `id` | None | **None** | `id` |
| Attribute `m:id` | `m` | `urn:example:meta` | `id` |

This is valid: two attributes collide only if their expanded names are identical. Conversely, writing `a:id` and `b:id` on the same start-tag when `a` and `b` bind to the same URI **and same local name** creates identical expanded names, which namespace-conforming XML rejects.

**A very common bug:** because the element is in a default namespace, code assumes attribute `id` is in that namespace too and searches for `new QName("urn:example:order", "id")`. As a result, the attribute is not found.

## 4. Prefixes Can Change Meaning by Scope

A prefix is an **in-scope** mapping, not an immutable global keyword:

~~~xml
<root xmlns:p="urn:one">
  <p:item/>
  <section xmlns:p="urn:two">
    <p:item/>
  </section>
  <p:item/>
</root>
~~~

On the first and last `p:item`, `p` points to `urn:one`; inside `section` it points to `urn:two`.

~~~text
item 1: {urn:one}item
item 2: {urn:two}item
item 3: {urn:one}item
~~~

When the parser leaves `section`, the `p -> urn:two` binding expires and the outer binding is restored. **Do not** maintain a single `Map<String, String>` from the root for the whole document without pushing/popping namespace scopes.

The opposite case also occurs: **two different prefixes pointing to the same URI**. Then their expanded names are still equal, and `QName.equals` in Java treats them as equal.

### 4.1. Reserved Prefixes

Per XML Namespaces:

- `xml` is permanently bound to `http://www.w3.org/XML/1998/namespace`, used in standard attributes like `xml:lang` and `xml:space`.
- `xmlns` is reserved for namespace declarations, not an arbitrary user prefix for element names.
- Never bind `xml` or `xmlns` to another URI.
- Avoid using prefixes starting with "xml" in any case combination for custom purposes, as they are reserved by the specification.

For example, `xml:lang="vi"` is a **namespaced attribute** with the fixed URI `http://www.w3.org/XML/1998/namespace`. It is not determined by the parent element's default namespace.

## 5. `QName` in Java: Three Parts, but `equals` Ignores Prefix

The current class `javax.xml.namespace.QName` provides constructors such as:

~~~java
QName name = new QName(
        "urn:example:order", // namespaceURI
        "item",              // localPart
        "o"                  // prefix (optional)
);
~~~

This is a snippet. `QName` is *immutable* and provides:

- `getNamespaceURI()`: returns the namespace URI; if absent, typically the empty string `XMLConstants.NULL_NS_URI`.
- `getLocalPart()`: returns the local name.
- `getPrefix()`: returns the prefix stored in the object (may be `""`).
- `equals` and `hashCode`: **depend only on namespace URI and local part**, ignoring prefix.
- `toString()`: formats as `{namespaceURI}localPart` when a namespace URI exists; **omits the prefix**.
- `QName.valueOf(...)`: parses the format produced by `toString()`; **does not resolve lexical prefixes**.

Example:

~~~java
QName first = new QName("urn:example:order", "item", "a");
QName second = new QName("urn:example:order", "item", "b");
QName third = new QName("urn:example:other", "item", "a");

System.out.println(first.equals(second));
System.out.println(first.equals(third));
System.out.println(first.toString());
~~~

Output:

~~~text
true
false
{urn:example:order}item
~~~

**Explanation:** different prefixes `a` and `b` do not affect `equals`, whereas different namespace URIs are unequal. This is precisely how you should compare **logical names** when processing XML.

### 5.1. `new QName("urn:example:order", "item")` vs. `new QName("o:item")`

Code:

~~~java
QName correct = new QName("urn:example:order", "item");
QName wrong = new QName("o:item");
~~~

`correct` has the intended namespace URI and local part. `wrong` **does not split on the colon to resolve a namespace**; it constructs a `QName` with **literal `localPart` `"o:item"`** and an empty namespace URI. The `QName(String localPart)` constructor does not parse lexical QNames against an XML context.

Similarly:

~~~java
QName parsed = QName.valueOf("{urn:example:order}item");
~~~

`valueOf` uses Clark notation `{URI}local` and **does not** turn `"o:item"` into a URI without namespace context. To resolve a real lexical QName, split prefix/local part, look up the binding **in the exact element scope**, and build `QName(namespaceURI, localPart, prefix)`.

### 5.2. Do Not Equate `QName` with a Serialized XML Tag Name

`QName.toString()` returns `{urn:...}item`, useful for logging and logical comparisons, yet **not valid XML element tag syntax**. Never write:

~~~java
writer.writeStartElement(myQName.toString());
~~~

when `myQName` has a namespace, because XML tag names do not use `{URI}local` syntax. When writing XML, use the overload taking `prefix, localName, namespaceURI` and declare the binding properly; see section 10.

### 5.3. Prefix Can Be Lost When Converting `QName` to `String`

Because `toString()` omits the prefix, the round-trip:

~~~java
QName input = new QName("urn:example:meta", "item", "m");
QName output = QName.valueOf(input.toString());
~~~

produces `input.equals(output) == true`, yet `input.getPrefix()` is `"m"` while `output.getPrefix()` is usually `""`. If you must preserve the exact lexical prefix to recreate the document with identical spelling, **do not serialize `QName` using `toString()` alone**.

In many XML applications, the **expanded name** matters more than the original prefix. However, for digital signatures or canonical XML, namespace declaration and serialization have specialized requirements where `QName.equals` alone is insufficient.

## 6. StAX `XMLStreamReader`: APIs to Use

When `reader` points to a `START_ELEMENT` event:

~~~java
QName expanded = reader.getName();
String local = reader.getLocalName();
String uri = reader.getNamespaceURI();
String prefix = reader.getPrefix();
~~~

Meaningful methods:

| API | Return Value | Note |
| --- | --- | --- |
| `getName()` | `QName` | Contains expanded name + lexical prefix; use for `QName` comparisons |
| `getLocalName()` | `String` | Local name only; **insufficient** to distinguish namespaces |
| `getNamespaceURI()` | `String` or null | URI bound to current element / default namespace |
| `getPrefix()` | `String` or null | Lexical prefix; not identity |
| `hasName()` | `boolean` | Checks whether the event has a name; typically `START`/`END_ELEMENT` |
| `getNamespaceCount()` | `int` | Count of namespace declarations **directly on the current element**, not all in-scope bindings |
| `getNamespacePrefix(i)` | `String` or null | Prefix of the i-th declaration, null if default |
| `getNamespaceURI(i)` | `String` | URI of the i-th declaration |
| `getNamespaceURI(prefix)` | `String` or null | Looks up prefix binding **in the current state** |
| `getNamespaceContext()` | `NamespaceContext` | Read-only context **valid only until the next `next()` changes state** |

**Important:** zero-argument `getNamespaceURI()` retrieves the namespace of the **current element**; `getNamespaceURI(String prefix)` queries the mapping for a prefix; `getNamespaceURI(int index)` reads the namespace declaration at that index. Same method name, three distinct overload meanings.

### 6.1. Calling Getters in the Valid Event State

`XMLStreamReader` starts at `START_DOCUMENT`, and `next()` advances through events. Calling `getName()` or `getAttributeCount()` on `CHARACTERS`, `COMMENT`, or `START_DOCUMENT` is invalid for that state and may throw `IllegalStateException`.

Pattern:

~~~java
while (reader.hasNext()) {
    int event = reader.next();
    if (event == XMLStreamConstants.START_ELEMENT) {
        QName name = reader.getName();
        // Read name/attributes/namespace declarations here.
    }
}
~~~

This is an in-method snippet with `XMLStreamReader reader`; import `javax.xml.stream.XMLStreamConstants` and `javax.xml.namespace.QName`. Use `getAttributeCount()`/`getAttributeName()` only when the event is `START_ELEMENT` (or `ATTRIBUTE` state if used by a provider per contract). `getName()` is also valid on `END_ELEMENT`.

### 6.2. `getNamespaceCount` vs. the In-Scope Namespace Map

Example:

~~~xml
<root xmlns:a="urn:one">
  <child>
    <a:item/>
  </child>
</root>
~~~

- At `root START_ELEMENT`: `getNamespaceCount()==1` because `xmlns:a` is declared on `root`.
- At `child START_ELEMENT`: `getNamespaceCount()==0` even though binding `a` **remains in scope**.
- At `a:item START_ELEMENT`: normally `getNamespaceCount()==0` even though prefix `a` resolves to `urn:one`.

Use `getNamespaceURI("a")` or `getNamespaceContext().getNamespaceURI("a")` when looking up an **active mapping**; use `getNamespaceCount`/`getNamespacePrefix`/`getNamespaceURI(i)` when enumerating **declarations on the current element**.

### 6.3. `NamespaceContext` Is Transient

The `XMLStreamReader.getNamespaceContext()` Javadoc states explicitly that the context is read-only and **transient**, remaining valid only until `reader.next()` alters state. To keep bindings after advancing the cursor, **copy the needed info at the event itself** rather than storing a long-lived reference to the context and querying it later.

In streaming XML parsers, this reflects a general principle: much event data is guaranteed only for the current event and internal objects should not be retained across `next()`.

## 7. Attributes in StAX: 0-Based Indexing and `QName`

On `START_ELEMENT`, use:

~~~java
for (int i = 0; i < reader.getAttributeCount(); i++) {
    QName attributeName = reader.getAttributeName(i);
    String value = reader.getAttributeValue(i);
    System.out.println(attributeName + " = " + value);
}
~~~

This is a snippet. **Attribute indexes start at 0 here**, unlike JDBC parameter/`ResultSet` column indexes (which start at 1). `getAttributeCount()` **excludes namespace declarations** (`xmlns` and `xmlns:p`), which are read via `getNamespaceCount()` and the dedicated namespace APIs.

### 7.1. Be Careful with `getAttributeValue(null, localName)`

Per the `XMLStreamReader.getAttributeValue(String namespaceURI, String localName)` Javadoc, **if `namespaceURI == null`, the namespace is not checked for equality**. It **does not mean** "match only an unnamespaced attribute."

With:

~~~xml
<order xmlns:m="urn:example:meta"
       id="R1"
       m:id="M1"/>
~~~

the call:

~~~java
String ambiguous = reader.getAttributeValue(null, "id");
~~~

is **not** a targeted lookup for the unnamespaced `id`, because both attributes share local name `id`. The result may depend on enumeration order or implementation; never rely on it when selecting business data.

To be certain, iterate attributes and compare `QName`:

~~~java
QName target = new QName("", "id");
String plainId = null;

for (int i = 0; i < reader.getAttributeCount(); i++) {
    if (target.equals(reader.getAttributeName(i))) {
        plainId = reader.getAttributeValue(i);
        break;
    }
}
~~~

Or use `getAttributeValue("", "id")` if the provider obeys the namespace-aware contract for an empty namespace string. **When handling two attributes with the same local name from different URIs**, a `QName`-based lookup is clearest.

### 7.2. Attribute Namespaces Do Not Inherit the Default Namespace

Suppose:

~~~xml
<item xmlns="urn:example:order" code="A" id="B"/>
~~~

- Element: `{urn:example:order}item`.
- Attribute `code`: `{}code`.
- Attribute `id`: `{}id`.

With:

~~~xml
<item xmlns="urn:example:order"
      xmlns:o="urn:example:order"
      code="A"
      o:code="B"/>
~~~

there are two attributes with the same local part `code` yet different expanded names: `{}code` and `{urn:example:order}code`. **They can coexist legally**, because the default namespace does not apply to unprefixed attributes.

### 7.3. Namespace Declarations Are Not Business Attributes

When reading `<item xmlns="urn:x" xmlns:m="urn:m" id="1"/>`, `getAttributeCount()` is normally 1 (only `id`), while `getNamespaceCount()` is 2 (default and `m`). Do not write custom logic scanning "all attributes whose name starts with `xmlns`" to parse namespaces yourself when StAX already provides standard namespace APIs.

## 8. Runnable Java 17+ Example: Same Expanded Names Despite Different Prefixes

### 8.1. Test Design

The program `StaxNamespaceDemo.java` creates two XML documents:

- Document **A** uses default namespace `urn:example:order` for `doc` and `item`, and prefix `m` for `urn:example:meta`.
- Document **B** uses prefix `o` for the same order URI and `info` for the same meta URI.
- Document A sets `xmlns="urn:example:other"` on one child and then `xmlns=""` on `raw` to demonstrate scope and default reset.
- Document B uses `x:item` for the other URI, while `raw/item` has no namespace.
- Both share the **same list of expanded element names**, despite differing lexical prefixes.
- Root has unnamespaced `id="R1"` and namespaced `m:id="M1"` or `info:id="M1"`.
- The program also uses `XMLStreamWriter` to write a document with explicit prefixes, parses it back, and verifies URIs/attributes.

The parser enables namespace awareness, disables DTD and external entities, and attaches a resolver rejecting external references. Never parse untrusted XML documents with default settings.

### 8.2. Complete File `StaxNamespaceDemo.java`

~~~java
import java.io.StringReader;
import java.io.StringWriter;
import java.util.ArrayList;
import java.util.List;
import javax.xml.namespace.QName;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLOutputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;
import javax.xml.stream.XMLStreamWriter;

public final class StaxNamespaceDemo {
    private static final String ORDER = "urn:example:order";
    private static final String META = "urn:example:meta";

    record Scan(List<QName> names, int localItemCount,
                int qualifiedItemCount, String rootPrefix,
                int rootDeclarations, String plainId, String metaId) {}

    static Scan inspect(String xml) throws XMLStreamException {
        XMLInputFactory factory = XMLInputFactory.newFactory();
        factory.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
            throw new XMLStreamException("External XML resource forbidden");
        });

        XMLStreamReader reader =
                factory.createXMLStreamReader(new StringReader(xml));
        try {
            List<QName> names = new ArrayList<>();
            int localItems = 0;
            int orderItems = 0;
            String rootPrefix = "";
            int rootDeclarations = -1;
            String plainId = null;
            String metaId = null;

            while (reader.hasNext()) {
                if (reader.next() != XMLStreamConstants.START_ELEMENT) {
                    continue;
                }
                QName name = reader.getName();
                names.add(name);
                if ("item".equals(reader.getLocalName())) {
                    localItems++;
                }
                if (new QName(ORDER, "item").equals(name)) {
                    orderItems++;
                }
                if (new QName(ORDER, "doc").equals(name)) {
                    rootPrefix = reader.getPrefix();
                    rootDeclarations = reader.getNamespaceCount();
                    for (int i = 0; i < reader.getAttributeCount(); i++) {
                        QName attr = reader.getAttributeName(i);
                        if (new QName("", "id").equals(attr)) {
                            plainId = reader.getAttributeValue(i);
                        } else if (new QName(META, "id").equals(attr)) {
                            metaId = reader.getAttributeValue(i);
                        }
                    }
                }
            }
            return new Scan(names, localItems, orderItems,
                    rootPrefix, rootDeclarations, plainId, metaId);
        } finally {
            reader.close();
        }
    }

    static String writeXml() throws XMLStreamException {
        StringWriter chars = new StringWriter();
        XMLStreamWriter writer =
                XMLOutputFactory.newFactory().createXMLStreamWriter(chars);
        try {
            writer.setPrefix("o", ORDER);
            writer.setPrefix("m", META);
            writer.writeStartDocument("UTF-8", "1.0");
            writer.writeStartElement("o", "doc", ORDER);
            writer.writeNamespace("o", ORDER);
            writer.writeNamespace("m", META);
            writer.writeAttribute("id", "R1");
            writer.writeAttribute("m", META, "id", "M1");
            writer.writeStartElement("o", "item", ORDER);
            writer.writeEndElement();
            writer.writeEndElement();
            writer.writeEndDocument();
        } finally {
            writer.close();
        }
        return chars.toString();
    }

    public static void main(String[] args) throws Exception {
        String a = """
                <doc xmlns="urn:example:order" xmlns:m="urn:example:meta"
                     id="R1" m:id="M1">
                  <item/>
                  <m:item/>
                  <item xmlns="urn:example:other"/>
                  <raw xmlns=""><item/></raw>
                </doc>
                """;
        String b = """
                <o:doc xmlns:o="urn:example:order" xmlns:info="urn:example:meta"
                       id="R1" info:id="M1">
                  <o:item/>
                  <info:item/>
                  <x:item xmlns:x="urn:example:other"/>
                  <raw><item/></raw>
                </o:doc>
                """;

        Scan first = inspect(a);
        Scan second = inspect(b);
        System.out.println("Root A prefix: "
                + (first.rootPrefix().isEmpty() ? "<default>"
                                                : first.rootPrefix()));
        System.out.println("Root B prefix: " + second.rootPrefix());
        System.out.println("Root A local name: "
                + first.names().get(0).getLocalPart());
        System.out.println("Root A namespace URI: "
                + first.names().get(0).getNamespaceURI());
        System.out.println("Namespace declarations on root A: "
                + first.rootDeclarations());
        System.out.println("Unqualified attribute id: " + first.plainId());
        System.out.println("Qualified attribute meta:id: " + first.metaId());
        System.out.println("Attribute QNames distinct: "
                + !new QName("", "id").equals(new QName(META, "id")));
        System.out.println("Local item count: " + first.localItemCount());
        System.out.println("Expanded-name order item count: "
                + first.qualifiedItemCount());
        System.out.println("Expanded names equal after prefix rewrite: "
                + first.names().equals(second.names()));
        QName itemM = new QName(META, "item", "m");
        QName itemInfo = new QName(META, "item", "info");
        System.out.println("QName equality ignores prefix: "
                + itemM.equals(itemInfo));
        System.out.println("QName string: " + itemM);
        System.out.println("QName valueOf roundtrip: "
                + QName.valueOf(itemM.toString()).equals(itemM));

        Scan generated = inspect(writeXml());
        System.out.println("Writer element namespace correct: "
                + generated.names().get(0).equals(new QName(ORDER, "doc")));
        System.out.println("Writer attributes preserved: "
                + ("R1".equals(generated.plainId())
                    && "M1".equals(generated.metaId())));
    }
}
~~~

### 8.3. Compile and Run

Save with exact filename `StaxNamespaceDemo.java`. Use JDK 17 or newer:

~~~sh
javac --release 17 StaxNamespaceDemo.java
java StaxNamespaceDemo
~~~

**Exact stdout**, compiled with `javac --release 17` and run on JDK 24:

~~~text
Root A prefix: <default>
Root B prefix: o
Root A local name: doc
Root A namespace URI: urn:example:order
Namespace declarations on root A: 2
Unqualified attribute id: R1
Qualified attribute meta:id: M1
Attribute QNames distinct: true
Local item count: 4
Expanded-name order item count: 1
Expanded names equal after prefix rewrite: true
QName equality ignores prefix: true
QName string: {urn:example:meta}item
QName valueOf roundtrip: true
Writer element namespace correct: true
Writer attributes preserved: true
~~~

This is a **standalone Java SE program**, requiring no database or dependencies outside the JDK.

### 8.4. Analyzing Why the Output Has These Numbers

**Root A namespace declarations = 2:** root in A declares `xmlns="urn:example:order"` and `xmlns:m="urn:example:meta"`. These are the element's two declarations, not `getAttributeCount()`, and do not represent all namespace bindings across all descendants.

**Local item count = 4:** A contains four `item` elements by local name:

1. `<item/>` in namespace `urn:example:order`.
2. `<m:item/>` in namespace `urn:example:meta`.
3. `<item xmlns="urn:example:other"/>` in namespace `urn:example:other`.
4. `<item/>` under `<raw xmlns="">`, with no namespace.

**Expanded-name order item count = 1:** only the first element has expanded name `{urn:example:order}item`. Code filtering by local name alone would mistakenly pick three elements outside the target namespace.

**A/B element expanded names equal = true:** `List<QName>.equals` compares each `QName` using `QName.equals`, which ignores prefixes. Thus document A using default namespace + `m` and document B using `o` + `info` yield the same list of expanded names. The demo **does not conclude two arbitrary XML documents are semantically equivalent** merely from a list of names; XML may differ in attributes, text, child order, namespaces inside `QName`-typed content, or data structure.

**Attributes:** unnamespaced `id` and namespaced `m:id` differ, so both appear validly and are identified independently.

**Writer:** `XMLOutputFactory` creates `XMLStreamWriter`, code calls `setPrefix` and writes `writeNamespace` bindings followed by `writeStartElement`/`writeAttribute` with namespace URIs. The output is re-parsed to verify **exact expanded names and both attribute values**, rather than comparing raw bytes or specific prefixes.

## 9. Second Example: Same Prefix, Namespace URI Changes Across Scopes

It is not just **different prefixes sharing a URI**. A single prefix can also be **rebound** in a child scope. Second standalone compiled/run example:

### 9.1. File `NamespaceShadowDemo.java`

~~~java
import java.io.StringReader;
import javax.xml.namespace.QName;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

public final class NamespaceShadowDemo {
    public static void main(String[] args) throws XMLStreamException {
        String xml = """
                <root xmlns:p="urn:one">
                  <p:item/>
                  <section xmlns:p="urn:two"><p:item/></section>
                  <p:item/>
                </root>
                """;
        XMLInputFactory f = XMLInputFactory.newFactory();
        f.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
        f.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        f.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        f.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
            throw new XMLStreamException("External resource forbidden");
        });

        XMLStreamReader r = f.createXMLStreamReader(new StringReader(xml));
        try {
            int count = 0;
            while (r.hasNext()) {
                if (r.next() == XMLStreamConstants.START_ELEMENT
                        && "item".equals(r.getLocalName())) {
                    count++;
                    QName name = r.getName();
                    System.out.println("item " + count + ": prefix="
                            + r.getPrefix() + ", expanded=" + name);
                }
            }
        } finally {
            r.close();
        }
    }
}
~~~

### 9.2. Run and Verify

~~~sh
javac --release 17 NamespaceShadowDemo.java
java NamespaceShadowDemo
~~~

Exact stdout on JDK 24:

~~~text
item 1: prefix=p, expanded={urn:one}item
item 2: prefix=p, expanded={urn:two}item
item 3: prefix=p, expanded={urn:one}item
~~~

A parser classifying solely by the string prefix `p` will misclassify the second element. Because StAX resolves namespaces **at the current position**, `QName` is accurate for each scope. Once `section` closes, the outer mapping takes effect again.

## 10. Writing Namespace-Correct XML with `XMLStreamWriter`

Reading namespaces correctly is half the work; **writing** must also bind prefixes accurately. When calling:

~~~java
XMLStreamWriter writer =
        XMLOutputFactory.newFactory().createXMLStreamWriter(output);
writer.setPrefix("o", "urn:example:order");
writer.writeStartDocument("UTF-8", "1.0");
writer.writeStartElement("o", "order", "urn:example:order");
writer.writeNamespace("o", "urn:example:order");
writer.writeEndElement();
writer.writeEndDocument();
writer.close();
~~~

This is a snippet with `output` as a valid `Writer`/destination. `setPrefix` and `writeNamespace` are **not completely synonymous**:

- `setPrefix(prefix, uri)` sets the binding in the writer's namespace context.
- `writeNamespace(prefix, uri)` writes the namespace declaration to the XML output.
- `writeStartElement(prefix, localName, uri)` writes the element with its prefix and URI.
- `writeAttribute(prefix, uri, localName, value)` writes a namespaced attribute, requiring the prefix to be properly bound/declared in the output.

Some providers support **namespace repairing mode** (`XMLOutputFactory.IS_REPAIRING_NAMESPACES`), allowing the writer to generate declarations or adjust prefixes automatically. By default **do not assume repairing is always enabled**; the portable, predictable approach in this lesson is explicitly declaring prefixes and writing namespace declarations.

### 10.1. Default Namespace When Writing

To write unprefixed elements in a default namespace, call `setDefaultNamespace(uri)` and `writeDefaultNamespace(uri)` per the writer API, then `writeStartElement("", localName, uri)` in the appropriate context. Verify serialization on the specific provider, as namespace repairing and default bindings can affect output.

Target XML example:

~~~xml
<order xmlns="urn:example:order">
  <item code="A"/>
</order>
~~~

Although `order` and `item` have no prefix, both carry URI `urn:example:order`. Attribute `code` remains **unnamespaced**. If a namespaced attribute is needed, write an explicit prefix and corresponding declaration.

### 10.2. Watch Out for `writeAttribute("id", "...")`

The overload `writer.writeAttribute("id", "R1")` creates an **unprefixed** attribute, so it has no namespace even when the element is in a default namespace.

To write a namespaced attribute:

~~~java
writer.writeAttribute(
        "m", "urn:example:meta", "id", "M1");
~~~

This is a snippet inside a scope that has already declared `xmlns:m="urn:example:meta"`; do not include prefix `m` inside the local name. Never pass `"m:id"` into an overload expecting `localName`.

### 10.3. Compare Expanded Names After Writing Rather Than Forcing Input Prefixes

A serializer/transformer may rename `m:item` to `info:item` while keeping the expanded name intact. If the application cares about content and schema, tests should **re-parse and compare `QName(namespaceURI, localPart)`**. If the task requires XML signatures, canonicalization, or preserving exact lexical prefixes, that is a specialized serialization contract requiring proper XML signature/canonicalization tools.

## 11. `XMLEventReader` and `StartElement`: Same Namespace Concepts

StAX offers two API families:

| API Family | Key Classes | How Names Are Retrieved |
| --- | --- | --- |
| Cursor | `XMLStreamReader` | `getName()`, `getLocalName()`, `getNamespaceURI()`, `getPrefix()` |
| Event | `XMLEventReader`, `StartElement`, `Attribute`, `Namespace` | `startElement.getName()`, `attribute.getName()` |

When using `XMLEventReader`, a start element's `StartElement.getName()` returns a `QName`; still compare by URI + local part, not by prefix.

A snippet:

~~~java
while (events.hasNext()) {
    XMLEvent event = events.nextEvent();
    if (event.isStartElement()) {
        QName name = event.asStartElement().getName();
        if (new QName("urn:example:order", "item").equals(name)) {
            // Matched item element in order namespace.
        }
    }
}
~~~

This is a snippet with an already-created `XMLEventReader events`; import `javax.xml.stream.events.XMLEvent` and `javax.xml.namespace.QName`. Choosing cursor vs. event API does not alter XML namespace semantics.

The event API fits well when passing events across layers; the cursor API may perform fewer object allocations depending on the provider. Performance depends on parser, document, and workload—do not treat one approach as always faster in every scenario.

## 12. Lexical QNames Inside Attribute Values or Text: Handle Separately

XML namespaces resolve **element and attribute names** in the XML structure. However, in certain XML vocabularies, an attribute value or text content **is itself defined by the schema as QName-typed**.

Conceptual example:

~~~xml
<request xmlns:t="urn:example:types"
         xsi:type="t:Order"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"/>
~~~

Here `xsi:type` is an attribute whose expanded name is in the XML Schema Instance namespace; its **value** `t:Order` is interpreted by the vocabulary/schema as a lexical QName. A normal XML parser simply returns the **string value `"t:Order"`** without converting it into a `QName`.

To resolve `"t:Order"` in context:

1. Split the lexical prefix `t` and local part `Order` **per the QName grammar**.
2. Look up `t` via the current namespace context (while the parser stands on the element carrying the attribute).
3. Verify the prefix has a binding and validate the local part per XML Names rules.
4. Construct `new QName("urn:example:types", "Order", "t")`.
5. Do not retain `reader.getNamespaceContext()` to query after the cursor advances, because the context is transient.

**Important:** not every string containing `:` is a QName-typed value. Resolve it as a QName only when the schema/vocabulary genuinely specifies it. Default namespaces and unprefixed QName-valued text may follow datatype/vocabulary-specific rules; do not mechanically apply element-name rules to arbitrary text content.

### 12.1. Why `QName.valueOf("t:Order")` Is Not Enough

`QName.valueOf` understands the format from `QName.toString`, such as `{urn:example:types}Order`. It **has no access to the StAX namespace context**, so it does not know which URI `t` is bound to in the current XML. Confusing the two causes code to drop the namespace or treat all of `"t:Order"` as a literal `localPart`.

## 13. StAX Security: Correct Namespaces Are Not Enough Without a Hardened Parser

Namespace challenges often arise in external XML: SOAP, RSS/Atom, import/export files, XML webhooks, XML configs, and business documents. Untrusted XML may contain DTDs, external entities, or oversized structures causing resource attacks (XXE/entity expansion/DoS).

A baseline configuration:

~~~java
XMLInputFactory factory = XMLInputFactory.newFactory();
factory.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(
        XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
    throw new XMLStreamException("External XML resource forbidden");
});
~~~

This is a Java 17+ snippet requiring imports for `javax.xml.stream.XMLInputFactory` and `XMLStreamException`. These flags reduce risk; additionally enforce limits on XML size, depth, event/attribute counts, processing time, and JAXP/provider limits as needed.

**Safety note:** `SUPPORT_DTD=false` does not mean every StAX provider is required to reject all documents containing `DOCTYPE`; DTD handling semantics depend on the contract and implementation. For untrusted input, combine disabling external entities, a deny-all resolver, resource limits, and tests using DTD/external-entity payloads against the active provider. If a parser cannot satisfy the required policy, **fail closed** instead of silently parsing with external resource access enabled.

A namespace URI **is not an external entity URI**: a namespace named `https://example.com/ns/order` does not cause the parser to fetch that URL merely because it is a namespace. XXE risk stems primarily from entities, DTDs, and other external references, not from namespace URI strings themselves.

### 13.1. `Reader`/`InputStream` and Encoding

When calling `factory.createXMLStreamReader(new StringReader(xml))`, the input is Java characters; the source is already decoded. When passing an `InputStream` of bytes, the parser can handle XML encoding declarations per the XML specification.

Do not blindly convert bytes using a default charset before parsing, especially for XML declaring `encoding="UTF-8"`. When the application needs encoding control, use a byte stream and a consistent contract; for untrusted XML input, enforce read limits even before the parser.

### 13.2. Closing `XMLStreamReader` and the Data Source

Safe pattern when the caller creates the source:

~~~java
try (Reader source = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    XMLStreamReader reader = factory.createXMLStreamReader(source);
    try {
        while (reader.hasNext()) {
            reader.next();
        }
    } finally {
        reader.close();
    }
}
~~~

This is a snippet with `path` and `factory` already available, requiring imports for `java.io.Reader`, `java.nio.file.Files`, and `StandardCharsets`. **Closing `XMLStreamReader` must not be treated as closing the source `Reader`**, so manage both resources. StAX `XMLStreamReader` is not `AutoCloseable` in Java 17; use `try/finally` for the parser.

## 14. Filtering Namespace-Correct Elements in Real Projects

A useful small helper:

~~~java
static boolean isElement(XMLStreamReader reader, QName wanted) {
    return reader.getEventType() == XMLStreamConstants.START_ELEMENT
            && wanted.equals(reader.getName());
}
~~~

This is a helper method snippet importing `XMLStreamReader`, `XMLStreamConstants`, and `QName`. Never call `getName()` on an event that has no name.

Usage:

~~~java
QName wanted = new QName("urn:example:order", "item");

while (reader.hasNext()) {
    reader.next();
    if (isElement(reader, wanted)) {
        // Matched <item>, <o:item>, <x:item>... with the same expanded name.
    }
}
~~~

However, **matching an element's name alone is not enough for every business rule**: a valid `item` might appear at an invalid schema location (e.g., outside `order`). To parse accurately, track depth, parent path/expected state, or use securely configured XML Schema validation. Never compare `QName` while ignoring document structure.

### 14.1. Using `XMLStreamReader.require` Properly

`reader.require(eventType, namespaceURI, localName)` checks the event type and (when non-null) the namespace URI and local name:

~~~java
reader.require(
        XMLStreamConstants.START_ELEMENT,
        "urn:example:order",
        "item");
~~~

This is a snippet with `reader` currently positioned on the desired start element. **Do not pass a `null` `namespaceURI` when you intend to assert no namespace**: per the Javadoc, `null` in `require` means **do not check the namespace URI**. To assert no-namespace explicitly, compare `reader.getName()` against `new QName("", "item")`.

Similarly, `reader.getAttributeValue(null, "id")` matches any namespace with local name `id`, not specifically no-namespace. Overloads where `null` acts as a wildcard are a common source of subtle logic bugs.

### 14.2. Do Not Hardcode a Partner's Prefix

Avoid:

~~~java
if ("o".equals(reader.getPrefix())
        && "item".equals(reader.getLocalName())) {
    // May miss valid documents using a default namespace.
}
~~~

Prefer:

~~~java
if (new QName("urn:example:order", "item")
        .equals(reader.getName())) {
    // Matches by expanded name.
}
~~~

These are snippets at `START_ELEMENT`. A partner's prefix may change when they refactor their XML serializer, switch to a default namespace, or rebind a prefix in a child scope, while schema semantics remain identical.

## 15. Tests You Should Have

| Test Case | Input | Expected Result |
| --- | --- | --- |
| Prefix change | `a:item` → `b:item` with same URI | Same expanded `QName` |
| Default namespace change | `xmlns="urn:one"` → `xmlns="urn:two"` | Different `QName` |
| Default reset | `<raw xmlns=""><item/></raw>` | Child `item` has no namespace |
| Same local name | `o:item`, `m:item` | Distinguished by URI |
| Prefix shadowing | `xmlns:p` on child differs from root | Expanded name changes with scope |
| Unprefixed attribute | `id="R1"` on default-ns element | `id` has no namespace |
| Namespaced attribute | `m:id="M1"` | `QName` has META namespace |
| Two `id` attributes | `id` and `m:id` on same tag | Allowed because expanded names differ |
| Duplicate expanded attr | `a:id` and `b:id` with same URI/local | Namespace-conforming XML rejects it |
| `getAttributeValue(null, "id")` | Two `id` attributes with different URIs | Not used as a targeted lookup |
| `getNamespaceCount` on child | Binding declared only on parent | 0 if child declares no new bindings |
| `QName.equals` | Different prefix, same URI/local | `true` |
| `QName.toString` | `QName` with prefix | String omits prefix |
| Unbound prefix | `<p:item/>` without declaring `p` | Namespace-aware parser throws XML error |
| Wrong event | `getAttributeCount` on text event | `IllegalStateException` per API |
| XML input with DTD/XXE | External entity payload | Blocked per security policy |
| Very large stream | Multi-MB XML | Bounded memory/time, resources closed |
| Writer round-trip | `XMLStreamWriter` then `XMLStreamReader` | Same expanded names & attributes |
| QName-typed value | `xsi:type="p:Order"` | Resolve prefix in event scope per schema |
| Similar-looking URIs | `urn:one` and `URN:one` | Unequal because strings differ |
| Invalid XML path | `item` under invalid parent | Structural validator rejects it |

### 15.1. Exercise A: Filter Only One Kind of Item

With XML `A` from the main example, change the condition:

~~~java
if ("item".equals(reader.getLocalName())) {
    count++;
}
~~~

to:

~~~java
QName expected = new QName("urn:example:order", "item");
if (expected.equals(reader.getName())) {
    count++;
}
~~~

Expected output from the program:

~~~text
Local item count: 4
Expanded-name order item count: 1
~~~

Explain why the other three `item` elements do not belong to the order namespace. When encountering identical local names from different vocabularies, checking only the local name can cause processing the wrong data.

### 15.2. Exercise B: Change Prefixes While Preserving Meaning

Change Document B from `o` to `booking` and `info` to `metadata`, keeping the namespace URIs intact. The parser must still print:

~~~text
Expanded names equal after prefix rewrite: true
~~~

Condition: update **both the element/attribute names and their corresponding `xmlns` declarations**. If you rename tags without updating the prefix declarations, the XML is no longer namespace-well-formed.

### 15.3. Exercise C: Change URI While Keeping the Prefix

In `NamespaceShadowDemo`, change the child binding `xmlns:p="urn:two"` to `xmlns:p="urn:three"`. Expect the middle line to become:

~~~text
item 2: prefix=p, expanded={urn:three}item
~~~

The first and last lines stay `urn:one`. This proves the prefix is not a unique identifier.

### 15.4. Exercise D: Retrieve Attributes Accurately

Try the document:

~~~xml
<doc xmlns="urn:example:order"
     xmlns:m="urn:example:meta"
     id="R1" m:id="M1"/>
~~~

Find both `id` attributes using `getAttributeCount` + `getAttributeName` compared via `QName`, and verify their values differ. Do not use `getAttributeValue(null, "id")` because a `null` namespace is a wildcard in that API.

## 16. Common Mistakes

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Using `getPrefix()` as identity | Changing alias breaks parser logic | Compare expanded `QName` |
| Comparing only `getLocalName()` | Mixes vocabularies sharing a local name | Compare namespace URI too |
| Treating empty prefix as no-namespace | Default namespace is ignored | Check `getNamespaceURI`/`getName` |
| Applying default namespace to attribute `id` | Attribute not found or mis-mapped | Unprefixed attributes have **no namespace** |
| Using `getAttributeValue(null, "id")` for no-ns | `null` acts as namespace wildcard | Match `QName("", "id")` or empty namespace |
| Treating `xmlns` as a business attribute | Miscounts or misparses config | Use the namespace APIs |
| Assuming `getNamespaceCount()` is in-scope count | Misses ancestor declarations | Distinguish local declarations from `NamespaceContext` |
| Storing `NamespaceContext` across `next()` | Transient context yields wrong results | Copy needed bindings at the event |
| Assuming `QName.equals` checks prefix | Breaks when prefix changes | `equals` uses URI + local part |
| Expecting `QName.valueOf("m:item")` to resolve `m` | Produces wrong namespace on `QName` | Look up in scope's namespace context |
| Treating `new QName("m:item")` as qualified | It is just a literal `localPart` | Use constructor taking URI |
| Writing `QName.toString()` as a tag name | Invalid XML output | Use writer overload with prefix/local/URI |
| Calling `writeStartElement` without `writeNamespace` | Unbound prefix in output | Bind and declare explicitly |
| Assuming writer always auto-repairs namespaces | Output lacks declarations depending on provider | Enable repairing or declare explicitly |
| Calling `getName()` on `CHARACTERS` | `IllegalStateException` | Check event state |
| Confusing attribute index with JDBC index | Off-by-one error | StAX attr index is 0-based |
| Thinking namespace URI must resolve to a webpage | Unnecessary network calls | URI is an identifier |
| Using default `XMLInputFactory` for untrusted input | XXE/DoS risk | Disable DTD/entities, deny resolver, add limits |
| Closing only `XMLStreamReader` | May leak source `Reader`/`InputStream` | Close the source too |
| Comparing only name lists to claim XML equivalence | Ignores text/attrs/paths/order/typed values | Validate entire structure per schema |
| Hardcoding prefixes from sample documents | Partner changes prefix, parser breaks | Define `QName` constants from URI/local |

## 17. Self-Check Questions

**Q1.** Is the `prefix` in `p:item` a permanent identity of the element?

**Answer:** No. A prefix is a scoped alias that can change between documents or be rebound in a child scope. Identity is namespace URI + local part.

**Q2.** Do `<item xmlns="urn:one"/>` and `<x:item xmlns:x="urn:one"/>` have the same `QName`?

**Answer:** Yes; both are `{urn:one}item`, even though one is unprefixed and the other is prefixed.

**Q3.** Do `<p:item xmlns:p="urn:one"/>` and `<p:item xmlns:p="urn:two"/>` have the same `QName`?

**Answer:** No, because their namespace URIs differ even though lexical prefix and local name match.

**Q4.** What does `getLocalName()` return when reading `m:title`?

**Answer:** `"title"`. It includes neither `m` nor `m`'s URI.

**Q5.** Does `QName.equals` consider the prefix?

**Answer:** No. It considers only namespace URI and local part. Prefix preserves lexical information and is excluded from `equals`/`hashCode`.

**Q6.** Why does `id` inside an element with `xmlns="urn:one"` still have no namespace?

**Answer:** Per W3C Namespaces, default namespaces apply to **unprefixed element names**, not to unprefixed attribute names.

**Q7.** When is `getNamespaceCount()` equal to 0 even though a prefix is in use?

**Answer:** When the current element declares no new namespaces and inherits the binding from an ancestor. The count only reflects declarations on the current element.

**Q8.** How do you look up the URI for prefix `p` at the cursor's current position?

**Answer:** `getNamespaceURI("p")` or `getNamespaceContext().getNamespaceURI("p")` at the current event. Never retain the transient `NamespaceContext` across `next()`.

**Q9.** Why is `getAttributeValue(null, "id")` unsuitable for finding an unnamespaced `id`?

**Answer:** Because the Javadoc states a `null` `namespaceURI` **skips namespace checking**, so it can match an attribute in another namespace sharing the local name. Use a `QName`-based lookup for precision.

**Q10.** For `QName("urn:one", "item", "p")`, what does `getPrefix()` return?

**Answer:** `"p"`. However, `toString()` normally returns `"{urn:one}item"`, dropping the prefix.

**Q11.** Does `QName.valueOf("p:item")` look up `xmlns:p`?

**Answer:** No. It has no namespace context. To resolve a lexical QName, look up the binding in the proper scope.

**Q12.** Can `XMLStreamReader.getName()` be called on every event?

**Answer:** No. It is primarily valid on `START_ELEMENT` and `END_ELEMENT`; calling it in an invalid state throws `IllegalStateException` per the API.

**Q13.** Does namespace URI `https://example.com/ns` force StAX to download that URL?

**Answer:** No. A namespace URI is an identifying name; external entity/DTD lookups are a separate mechanism requiring their own protections.

**Q14.** Why is `writeNamespace` needed when writing with `XMLStreamWriter`?

**Answer:** Because registering a binding in the writer context and **writing the declaration into the XML output** are two separate steps; for valid output, prefixes must be declared in the right scope.

**Q15.** Does a `:` inside an attribute value mean the value is definitely a `QName`?

**Answer:** No. Only fields defined as QName-valued by the vocabulary/schema need prefix resolution; ordinary text is not automatically converted to `QName` by StAX.

**Q16.** Besides namespace-awareness, what protections does an XML parser accepting user documents need?

**Answer:** Disable DTD/external entity resolution, attach a deny-all resolver, enforce size/depth/time limits, test the provider, and close parser/source resources; fail closed if policy cannot be met.

**Summary:** StAX distinguishes **local name**, **prefix**, and **namespace URI**. The logical name of an element or attribute is its expanded name **(URI, local name)**. `QName.equals` ignores prefixes; default namespaces apply to **unprefixed elements** but not to **unprefixed attributes**. Prefix mappings are scoped and can be rebound; `XMLStreamReader.getNamespaceCount()` counts only declarations on the current element, and `NamespaceContext` is transient. Compare `QName` when identifying elements, bind and declare namespaces explicitly when writing XML, and always configure StAX securely for untrusted XML.

### Current Official References

- [Oracle Java SE 26 — XMLStreamReader](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html): `getName`, `getLocalName`, `getNamespaceURI`, attributes, transient `NamespaceContext`.
- [Oracle Java SE 26 — QName](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/namespace/QName.html): `equals` ignoring prefix, `toString`, and `valueOf`.
- [Oracle Java SE 26 — XMLInputFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): namespace-aware parser and security properties.
- [Oracle Java SE 26 — XMLStreamWriter](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamWriter.html): `setPrefix`, `writeNamespace`, `writeStartElement`, `writeAttribute`.
- [Oracle Java SE 26 — XMLOutputFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLOutputFactory.html): namespace repairing mode.
- [Oracle Java SE 26 — XMLEventReader](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLEventReader.html): StAX event API.
- [W3C — Namespaces in XML 1.0 (Third Edition)](https://www.w3.org/TR/xml-names/): expanded names, default namespace, prefix scope, attribute uniqueness.
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): StAX/`XMLInputFactory` parser hardening.
