# StAX Basics: `next`, `nextTag`, `getElementText`, and Valid Preconditions

## Learning Objectives

**StAX (Streaming API for XML)** is the streaming XML parsing API in **`javax.xml.stream`**, part of the standard **`java.xml`** module. With **`XMLStreamReader`**, the application actively advances a **forward-only cursor** across XML events instead of building an entire DOM tree in the heap.

The three most important methods for driving the cursor are:

- **`next()`**: advances to the **next event** without automatically filtering text, comments, or processing instructions.
- **`nextTag()`**: advances to the next **`START_ELEMENT` or `END_ELEMENT`**, skipping only eligible **whitespace, `COMMENT`, and `PROCESSING_INSTRUCTION`** events; **throws `XMLStreamException`** if it encounters non-whitespace character data or a disallowed event type.
- **`getElementText()`**: when the cursor **is at `START_ELEMENT` of a text-only element**, reads the element's full text content, combines text segments as needed, and positions the cursor at the **matching `END_ELEMENT`**. If there is a child element, or the cursor is not at `START_ELEMENT`, the method **throws `XMLStreamException`**.

Keep in mind that these methods **do not merely return data**: they mutate **cursor state**. Calling the right method on the wrong event still breaks your program. After this lesson, you will be able to:

1. Understand the differences among **`XMLStreamReader`**, **`XMLEventReader`**, and DOM at the level needed here.
2. Read **`getEventType()`**, **`hasNext()`**, **`START_DOCUMENT`**, **`START_ELEMENT`**, **`CHARACTERS`**, **`CDATA`**, **`END_ELEMENT`**, and **`END_DOCUMENT`**.
3. Choose **`next()`** when detailed event handling and text/mixed content are needed.
4. Use **`nextTag()`** for **element-only content** separated by whitespace/comments/processing instructions.
5. Use **`getElementText()`** for **text-only leaf elements**, knowing its exact precondition and postcondition.
6. Understand that an XML empty element like **`<empty/>`** produces a `START_ELEMENT` followed by `END_ELEMENT` pair.
7. Check **`require(...)`**, **`isStartElement()`**, **`getLocalName()`**, and **`getText()`** on the proper events.
8. Handle XML with namespaces, attributes, and Unicode safely.
9. Construct **`XMLInputFactory`** with DTD/external-entity access locked down for untrusted XML.
10. Close **`XMLStreamReader` and the underlying `InputStream`/`Reader`** with proper ownership.
11. Compile and run a **standalone Java 17+ example**, verifying **19 deterministic stdout lines**, including both valid and rejected cases.
12. Avoid anti-patterns that skip data, misread cursor position, or exhaust heap via `getElementText()` on huge XML fields.

**Current scope:** `XMLStreamReader`, `XMLInputFactory`, and `XMLStreamConstants` remain supported in Java SE 17 and Java SE 26. The example was tested on **OpenJDK 24.0.2** with `javac --release 17`; no obsolete/legacy practices are used.

## 1. The StAX Cursor Model

Consider an XML document:

~~~xml
<catalog>
  <item id="7">Xin chào</item>
  <empty/>
</catalog>
~~~

When creating an `XMLStreamReader`, the initial current event per interface contract is normally **`START_DOCUMENT`**. Each `next()` call moves the cursor to the subsequent event:

~~~text
START_DOCUMENT
      │ next()
      ▼
START_ELEMENT catalog
      │ next()
      ▼
CHARACTERS whitespace
      │ next()
      ▼
START_ELEMENT item
      │ next()
      ▼
CHARACTERS "Xin chào"
      │ next()
      ▼
END_ELEMENT item
      │ ...
      ▼
START_ELEMENT empty
      │ next()
      ▼
END_ELEMENT empty
      │ ...
      ▼
END_ELEMENT catalog
      │ next()
      ▼
END_DOCUMENT
~~~

**Additional `COMMENT`, `PROCESSING_INSTRUCTION`, `SPACE`, or multiple `CHARACTERS` events may appear** depending on input, how the parser handles whitespace/CDATA, and coalescing settings. The sequence above illustrates one specific XML document, **not a promise that every parser splits text identically**.

The current event does not mean "the current tag has finished being read":

- At **`START_ELEMENT` item**, you are on the **opening tag** of `item`.
- At **`CHARACTERS`**, you are at text inside `item`.
- At **`END_ELEMENT` item**, you have reached the **closing tag** of `item`.
- At **`END_DOCUMENT`**, `hasNext()` returns false; do not call `next()` again.

### 1.1. Common Events

| Event | Constant | Content |
| --- | --- | --- |
| Document start | `XMLStreamConstants.START_DOCUMENT` | Cursor starting point |
| Opening tag | `START_ELEMENT` | Element name, namespace, attributes |
| Text | `CHARACTERS` | Content text or whitespace |
| CDATA | `CDATA` or `CHARACTERS` per parser/config | Text inside CDATA |
| Separately classified whitespace | `SPACE` | Whitespace event classified by parser |
| Comment | `COMMENT` | Comment content |
| Processing instruction | `PROCESSING_INSTRUCTION` | Processing instruction |
| Closing tag | `END_ELEMENT` | End of element |
| DTD | `DTD` | DTD event if reported by parser and allowed by config |
| Document end | `END_DOCUMENT` | No further events |

**Namespace declarations and attributes do not necessarily appear as separate sequential events** when reading ordinary XML via `XMLStreamReader`. Normally, you read them **immediately at `START_ELEMENT`** via `getAttributeCount()`, `getAttributeValue(...)`, `getNamespaceCount()`, and related methods.

### 1.2. APIs That Work Together

~~~java
// Illustrative snippet; reader is an already-created XMLStreamReader.
int current = reader.getEventType();
boolean more = reader.hasNext();
int nextEvent = reader.next();

if (reader.isStartElement()) {
    String local = reader.getLocalName();
}

if (reader.isCharacters()) {
    String text = reader.getText();
}
~~~

`getEventType()` **does not advance the cursor**. `next()` and `nextTag()` do. `getElementText()` advances across multiple events through the matching closing tag.

## 2. `next()`: Reading Every Next Event

Signature:

~~~java
int next() throws XMLStreamException;
~~~

`next()` **moves the cursor** to the next event and returns an integer encoding the event type. This code matches the constants in **`XMLStreamConstants`**.

Basic pattern:

~~~java
// Illustrative snippet.
while (reader.hasNext()) {
    int event = reader.next();
    if (event == XMLStreamConstants.START_ELEMENT) {
        System.out.println("START " + reader.getLocalName());
    } else if (event == XMLStreamConstants.CHARACTERS) {
        System.out.println("TEXT " + reader.getText());
    } else if (event == XMLStreamConstants.END_ELEMENT) {
        System.out.println("END " + reader.getLocalName());
    }
}
~~~

The reason for checking `hasNext()` is that calling `next()` with no remaining events throws **`NoSuchElementException`**, while XML parsing errors throw **`XMLStreamException`**. After **`END_DOCUMENT`**, `hasNext()` must be `false` per contract.

### 2.1. `next()` Does Not Automatically Skip Comments or Text

With:

~~~xml
<a>hi<!-- comment --><b/>!</a>
~~~

Events may include:

~~~text
START_ELEMENT a
CHARACTERS hi
COMMENT
START_ELEMENT b
END_ELEMENT b
CHARACTERS !
END_ELEMENT a
END_DOCUMENT
~~~

If you only check `START_ELEMENT` and ignore text, you can **miss needed content**. When coalescing is configured, adjacent character segments may merge; otherwise, multiple `CHARACTERS` events may appear.

**Never write logic demanding an element have exactly one `CHARACTERS` event**, even for an element with a single text node from a DOM perspective.

### 2.2. Empty XML Elements Have Two Events

~~~xml
<empty/>
~~~

In the event model, an empty element is equivalent to:

~~~xml
<empty></empty>
~~~

It produces **`START_ELEMENT` empty** followed by **`END_ELEMENT` empty**; there may be **no `CHARACTERS` event** in between since there is no text.

If code expects a `CHARACTERS` event to terminate an element, it will fail on empty elements. Use `START`/`END` events or `getElementText()` if the element is strictly text-only.

### 2.3. Text Data May Be Split Across Multiple Chunks

With:

~~~xml
<message>Xin <![CDATA[chào]]> &amp; Việt Nam</message>
~~~

A parser may divide content along text/CDATA/entity boundaries into multiple events, or merge segments depending on `XMLInputFactory.IS_COALESCING`. To handle text chunk by chunk, use `next()` and append/copy each text event.

**If you only need the full `String` of a small element with no child elements**, `getElementText()` is usually cleaner. If text is very large, `getElementText()` materializes a `String` and can consume excessive memory; consider processing each text event with `next()`.

### 2.4. `getText()` Is Valid Only on Appropriate Events

`getText()` is intended for **text-like events**, such as `CHARACTERS`, `CDATA`, `SPACE`, `COMMENT`, and other states allowed by the API. Never call `getText()` at **`START_ELEMENT`** expecting the entire element's content.

Likewise, `getLocalName()` is valid only on named events, typically `START_ELEMENT` or `END_ELEMENT`. Calling a getter that is invalid for the current event state may throw **`IllegalStateException`** per contract.

## 3. `nextTag()`: Advancing Only Over Element-Only Content

Signature:

~~~java
int nextTag() throws XMLStreamException;
~~~

`nextTag()` is designed for reading XML whose **child elements are separated by whitespace, comments, or processing instructions**. Internally it calls `next()` and skips non-substantive events according to explicit rules.

### 3.1. Events `nextTag` Is Permitted to Skip

- `CHARACTERS` if **`isWhiteSpace() == true`**.
- `CDATA` if it contains only whitespace.
- `SPACE`.
- `COMMENT`.
- `PROCESSING_INSTRUCTION`.

Upon reaching **`START_ELEMENT` or `END_ELEMENT`**, the method **stops and returns that event**.

On **`CHARACTERS` containing non-whitespace content**, or another disallowed event, it throws **`XMLStreamException`**. It is not "skip everything until a tag." That strict check prevents silently dropping text.

### 3.2. Valid Example

~~~xml
<catalog>
  <!-- content structured by elements -->
  <?stage test?>
  <item/>
  <item/>
</catalog>
~~~

If the cursor is at `START_ELEMENT catalog`:

~~~java
// Illustrative snippet.
int e1 = reader.nextTag(); // First START_ELEMENT item.
int e2 = reader.nextTag(); // First END_ELEMENT item, from <item/>.
int e3 = reader.nextTag(); // Second START_ELEMENT item.
~~~

The second call does not jump straight to the next item, because `nextTag()` can return **`END_ELEMENT`** as well. To walk a tree accurately, handle both `START_ELEMENT` and `END_ELEMENT` rather than assuming every call returns an opening tag.

### 3.3. Invalid Example: Mixed Content

~~~xml
<p>Hello <em>world</em>!</p>
~~~

If the cursor is at `START_ELEMENT p` and you call `nextTag()`, it encounters **`CHARACTERS "Hello "`**, which is not whitespace-only, so it **throws `XMLStreamException`**. This is correct per contract: `nextTag()` is not meant for **mixed content**.

For mixed content, use **`next()`** to handle both text and nested elements.

**Do not "fix" the error by catching and looping `nextTag` endlessly**: once the parser reports a structural/event error, the position after the exception cannot be assumed to be a reliable recovery point. Instead, reject the document as violating the parser contract or build a dedicated mixed-content pass.

### 3.4. Do Not Call `nextTag()` at the End of the Document

`nextTag()` advances across internal events. If no events remain, it may throw **`NoSuchElementException`**; if it hits `END_DOCUMENT` while looking for a tag, it may throw **`XMLStreamException`** because `END_DOCUMENT` is neither `START_ELEMENT` nor `END_ELEMENT`.

Never write:

~~~java
// WRONG: loop indefinitely until exception.
while (true) {
    reader.nextTag();
}
~~~

Instead, track **the depth and closing tag of the element being processed**, or check `hasNext()` and event types rather than using exceptions as normal loop termination.

## 4. `getElementText()`: Reading Text from a Leaf Element

Signature:

~~~java
String getElementText() throws XMLStreamException;
~~~

This convenience method has a **very strict precondition**:

**Before calling:** the cursor must be at **`START_ELEMENT`** of an element that **contains only text-like content, comments, or processing instructions**, with **no child elements**.

**After a successful call:** the cursor rests at the **matching `END_ELEMENT`** of the element just read. `getElementText()` neither leaves the cursor on `CHARACTERS` nor advances it to a sibling `START_ELEMENT`.

### 4.1. Valid Example: Text, CDATA, and Standard XML Entity

~~~xml
<item id="7">Xin <![CDATA[chào]]> &amp; Việt Nam</item>
~~~

When the cursor is at `START_ELEMENT item`:

~~~java
// Illustrative snippet.
String value = reader.getElementText();
// value: "Xin chào & Việt Nam"
// reader.getEventType(): END_ELEMENT
// reader.getLocalName(): "item"
~~~

Per Javadoc, `getElementText()` returns **coalesced** content **regardless of `XMLInputFactory.IS_COALESCING`**. Text, CDATA, `SPACE`, and entity-reference values are processed per XML semantics; comments and processing instructions are skipped.

If the XML contains **`&amp;`**, the parser returns the **`&`** character rather than the literal string `"&amp;"`. That does not mean arbitrary entities are permitted: for untrusted XML, block DTDs and external entities per security policy.

### 4.2. Valid Example: Empty Element

~~~xml
<empty/>
~~~

If the cursor is at `START_ELEMENT empty`, `getElementText()` returns the **empty string `""`** and leaves the cursor at **`END_ELEMENT empty`**.

Distinctions:

- **No text:** valid `""`.
- **Whitespace only:** result may contain whitespace, not auto-trimmed.
- **Text present:** returns combined text.
- **Child element present:** throws `XMLStreamException`.

If business logic requires trimming whitespace, do so **after reading** and verify whether whitespace is meaningful in the schema.

### 4.3. Invalid Example: Nested Element

~~~xml
<person>
  <name>Lan</name>
</person>
~~~

When the cursor is at **`START_ELEMENT person`**, calling `getElementText()` is wrong: inside `person` lies **`START_ELEMENT name`**. The method throws **`XMLStreamException`** because `person` **is not a text-only leaf element**.

The right approach is advancing with `nextTag()` to `START_ELEMENT name`, then calling `getElementText()` on `name` if `name` is genuinely text-only.

~~~java
// Illustrative snippet; reader is at START_ELEMENT person.
reader.nextTag();            // START_ELEMENT name.
String name = reader.getElementText(); // "Lan", stops at END_ELEMENT name.
reader.nextTag();            // END_ELEMENT person, skips whitespace.
~~~

Never call `getElementText()` on a container holding child elements expecting to collect all descendant text.

### 4.4. Invalid Example: Wrong Cursor Position

~~~java
// Illustrative snippet.
reader.nextTag();   // START_ELEMENT a.
reader.next();      // CHARACTERS inside a.
reader.getElementText(); // XMLStreamException: not at START_ELEMENT.
~~~

Even if the remaining content inside `a` is text-only, calling it at `CHARACTERS` fails because **the precondition mandates `START_ELEMENT`**.

After `getElementText()` succeeds, do not call it a second time immediately, because the current event is **`END_ELEMENT`**.

### 4.5. Resource Considerations

`getElementText()` constructs a **`String` containing the element's entire text**. For small or medium elements, this is very convenient. If the content could be hundreds of megabytes long, returning a `String` can spike heap usage and cause `OutOfMemoryError`. Use `next()` and handle text events incrementally if you do not need everything in RAM.

StAX is a streaming API, yet **not every StAX method uses O(1) memory**.

## 5. Comparing `next`, `nextTag`, and `getElementText`

| Aspect | `next()` | `nextTag()` | `getElementText()` |
| --- | --- | --- | --- |
| Returns | `int` event type | `int`: `START_ELEMENT` or `END_ELEMENT` | `String` |
| Advances cursor | 1 event | 1 or more events to a tag | Across entire text-only content |
| Used when | Detailed event/mixed-content handling needed | Element-only content with whitespace between tags | A text-bearing leaf element |
| Skips comments/PI | No, caller must handle | Yes | Yes, within text-only element |
| Non-whitespace text | Returns `CHARACTERS` | **`XMLStreamException`** | Collected into `String` |
| Child element | Returns `START_ELEMENT` for caller to handle | May return child's `START_ELEMENT` | **`XMLStreamException`** |
| Position after success | Event moved to | `START_ELEMENT`/`END_ELEMENT` | Matching `END_ELEMENT` |
| Can allocate huge `String` | Does not automatically allocate a full-element `String` | No | **Yes** |
| Specific event precondition | `hasNext()` before calling | XML must fit element-only | **Current event must be `START_ELEMENT`** |

**Quick selection rule:**

- If reading **mixed text + nested tags** → use **`next()`**.
- If stepping through **child tags separated by whitespace** → use **`nextTag()`**.
- If confirmed **current tag is a text-only leaf** → use **`getElementText()`**.
- If unsure whether the schema permits nested elements, **do not blindly call `getElementText`**.

## 6. Valid Preconditions for Other Getters

`XMLStreamReader` methods depend on cursor state:

| Method | Valid State or Precondition |
| --- | --- |
| `getEventType()` | Inspects current event without moving cursor |
| `hasNext()` | Checks remaining events; may throw `XMLStreamException` |
| `next()` | When events remain; typically guarded by `hasNext()` |
| `nextTag()` | Traverses element-only content per contract |
| `getElementText()` | **`START_ELEMENT`**, text-only element |
| `getLocalName()` | Named events such as `START_ELEMENT`/`END_ELEMENT`; not valid on text |
| `getText()` | Text-like events such as `CHARACTERS`/`CDATA`/`SPACE`/`COMMENT` |
| `getAttributeValue(...)` | **`START_ELEMENT`** |
| `getAttributeCount()` | **`START_ELEMENT`** (or `ATTRIBUTE` per API state table) |
| `getNamespaceURI()` | Requires understanding namespace context/current named element |
| `isStartElement()`/`isEndElement()` | Can guard before element-requiring getters |
| `isCharacters()` | Checks for text event |
| `require(type, namespace, name)` | Asserts current event/name without moving cursor |
| `getLocation()` | Current parser position for diagnostics; may not be exact on every source |

Per the Java SE 26 `XMLStreamReader` state table, calling a getter that is invalid on the current event may throw **`IllegalStateException`**. By contrast, violating `getElementText()`'s precondition is documented to throw **`XMLStreamException`**. Distinguish **API misuse** exceptions from exceptions caused by invalid XML input.

### 6.1. `require(...)` for Explicit Contract Checks

~~~java
// Illustrative snippet; reader is at START_ELEMENT person.
reader.require(XMLStreamConstants.START_ELEMENT, null, "person");
~~~

`require(eventType, namespaceURI, localName)` **does not advance the cursor**; it only verifies that the current event matches.

- Parameter `namespaceURI == null`: **skips namespace URI check**, does not enforce an empty namespace.
- Parameter `localName == null`: **skips local name check**.
- If event, namespace, or local name mismatches, throws **`XMLStreamException`**.

Never use `require(...)` as a search method; it will not call `next()` for you.

### 6.2. Namespaces and Prefixes

~~~xml
<r:root xmlns:r="urn:demo">
  <r:message lang="vi">Xin chào</r:message>
</r:root>
~~~

To verify `message`, match on **namespace URI + local name** instead of comparing raw prefix `r`. Prefixes can change while the namespace URI preserves semantics.

~~~java
// Illustrative snippet when cursor is at START_ELEMENT message.
reader.require(XMLStreamConstants.START_ELEMENT, "urn:demo", "message");
String lang = reader.getAttributeValue(null, "lang");
String text = reader.getElementText();
~~~

`getAttributeValue(null, "lang")` looks up the unnamespaced attribute in this example. **An element's default namespace does not automatically apply to unprefixed attributes**, so understand XML namespace rules when reading attributes.

## 7. Recipe for Reading a Simple Structure

XML example:

~~~xml
<user>
  <id>42</id>
  <name>Đặng</name>
</user>
~~~

Starting from `START_DOCUMENT`:

~~~java
// Illustrative snippet; requires reader from a securely configured XMLInputFactory.
reader.nextTag();  // START_ELEMENT user.
reader.require(XMLStreamConstants.START_ELEMENT, null, "user");

reader.nextTag();  // START_ELEMENT id.
reader.require(XMLStreamConstants.START_ELEMENT, null, "id");
String id = reader.getElementText();  // END_ELEMENT id.

reader.nextTag();  // START_ELEMENT name.
reader.require(XMLStreamConstants.START_ELEMENT, null, "name");
String name = reader.getElementText(); // END_ELEMENT name.

reader.nextTag();  // END_ELEMENT user.
reader.require(XMLStreamConstants.END_ELEMENT, null, "user");
~~~

**Conditions for this pattern to hold:**

1. `user` contains only child elements and whitespace/comments/PIs between them.
2. `id` and `name` contain only text (no nested elements).
3. Structure follows the exact expected order.
4. Namespaces are checked if the schema defines a namespace URI.
5. The parser blocks untrusted XML from accessing DTD/external entities.
6. Do not call an extra `nextTag()` after `END_ELEMENT user` once the target scope finishes.
7. Malformed XML must be treated as an input error, never silently skipped.

This illustrative code carries assumptions; for complex schemas, write a state machine or parser tracking depth and element names rather than forcing every XML into a rigid sequence of `nextTag` calls.

## 8. Complete Java 17+ Example: Testing Cursor Rules

To verify every rule accurately, the standalone example **`StaxCursorRulesDemo.java`** uses the standard JDK **`XMLInputFactory`**, **`XMLStreamReader`**, and in-memory XML strings. No Maven, Gradle, database, internet, or third-party libraries are required.

The program tests:

1. Initial state is `START_DOCUMENT`.
2. `nextTag` skips whitespace/comments to reach `catalog`/`item`.
3. Reads `id=7` at the right `START_ELEMENT`.
4. `getElementText()` merges text, CDATA, and XML entity **`&amp;`**, preserving Vietnamese text.
5. After `getElementText`, the current event is `END_ELEMENT` of `item`.
6. `<empty/>` returns text of length 0 and emits both `START_ELEMENT` and `END_ELEMENT`.
7. `next()` traverses the detailed `START`/`TEXT`/`END` sequence.
8. `hasNext()` is `false` after `END_DOCUMENT`.
9. `nextTag` from non-whitespace `CHARACTERS` throws `XMLStreamException`.
10. `getElementText` encountering a child element throws `XMLStreamException`.
11. `getElementText` at `CHARACTERS` instead of `START_ELEMENT` throws `XMLStreamException`.
12. `require(...)` verifies matching and mismatching `localName`.
13. XML containing `DOCTYPE`/external entity is rejected by the parser-security path on the tested JDK.

**Limitations:** The example ran on **OpenJDK 24.0.2**. On other StAX providers, DTD reporting or `CHARACTERS` chunking may differ; security rules must be integration-tested against your factory implementation. The 19 stdout lines are verified for these inputs and runtime test, not a guarantee that every provider matches every detail.

### 8.1. File `StaxCursorRulesDemo.java`

~~~java
import java.io.StringReader;
import java.util.ArrayList;
import java.util.List;
import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

public final class StaxCursorRulesDemo {
    private static XMLInputFactory secureFactory() {
        XMLInputFactory f = XMLInputFactory.newFactory();
        f.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        f.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        f.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setXMLResolver((publicId, systemId, base, ns) -> {
            throw new XMLStreamException("External entity blocked");
        });
        return f;
    }

    private static XMLStreamReader from(String xml) throws XMLStreamException {
        return secureFactory().createXMLStreamReader(new StringReader(xml));
    }

    private static void validTagAndText() throws XMLStreamException {
        String doc = "<catalog><!--comment-->\n"
                + "<item id='7'>Xin <![CDATA[chào]]> &amp; Việt Nam</item>\n"
                + "<empty/>\n</catalog>";
        XMLStreamReader r = from(doc);
        try {
            System.out.println("initial=" + (r.getEventType() == XMLStreamConstants.START_DOCUMENT));
            System.out.println("root=" + name(r, r.nextTag()));
            System.out.println("item=" + name(r, r.nextTag()));
            System.out.println("itemId=" + r.getAttributeValue(null, "id"));
            System.out.println("itemText=" + r.getElementText());
            System.out.println("afterText=" + name(r, r.getEventType()));
            System.out.println("emptyStart=" + name(r, r.nextTag()));
            System.out.println("emptyTextLength=" + r.getElementText().length());
            System.out.println("emptyEnd=" + name(r, r.getEventType()));
            System.out.println("rootEnd=" + name(r, r.nextTag()));
            System.out.println("endDocument=" +
                    (r.next() == XMLStreamConstants.END_DOCUMENT));
        } finally {
            r.close();
        }
    }

    private static String name(XMLStreamReader r, int kind) {
        if (kind == XMLStreamConstants.START_ELEMENT) {
            return "START:" + r.getLocalName();
        }
        if (kind == XMLStreamConstants.END_ELEMENT) {
            return "END:" + r.getLocalName();
        }
        return String.valueOf(kind);
    }

    private static void nextEvents() throws XMLStreamException {
        XMLStreamReader r = from("<a>hi<b/>!</a>");
        List<String> events = new ArrayList<>();
        try {
            while (r.hasNext()) {
                int kind = r.next();
                if (kind == XMLStreamConstants.START_ELEMENT ||
                        kind == XMLStreamConstants.END_ELEMENT) {
                    events.add(name(r, kind));
                } else if (kind == XMLStreamConstants.CHARACTERS) {
                    events.add("TEXT:" + r.getText());
                } else if (kind == XMLStreamConstants.END_DOCUMENT) {
                    events.add("END_DOCUMENT");
                }
            }
            System.out.println("nextEvents=" + String.join("|", events));
            System.out.println("hasNextAfterEnd=" + r.hasNext());
        } finally {
            r.close();
        }
    }

    private static void invalidCases() throws XMLStreamException {
        XMLStreamReader a = from("<a>hello<b/></a>");
        try {
            a.nextTag(); // START_ELEMENT a
            boolean rejected = false;
            try {
                a.nextTag();
            } catch (XMLStreamException expected) {
                rejected = true;
            }
            System.out.println("nextTagTextRejected=" + rejected);
        } finally {
            a.close();
        }

        XMLStreamReader b = from("<a><b>child</b></a>");
        try {
            b.nextTag(); // START_ELEMENT a
            boolean rejected = false;
            try {
                b.getElementText();
            } catch (XMLStreamException expected) {
                rejected = true;
            }
            System.out.println("elementTextChildRejected=" + rejected);
        } finally {
            b.close();
        }

        XMLStreamReader c = from("<a>hello</a>");
        try {
            c.nextTag();
            c.next(); // CHARACTERS
            boolean rejected = false;
            try {
                c.getElementText();
            } catch (XMLStreamException expected) {
                rejected = true;
            }
            System.out.println("elementTextWrongStateRejected=" + rejected);
        } finally {
            c.close();
        }

        XMLStreamReader d = from("<a><b/></a>");
        try {
            d.nextTag();  // START_ELEMENT a
            d.require(XMLStreamConstants.START_ELEMENT, null, "a");
            System.out.println("requireMatched=true");
            boolean rejected = false;
            try {
                d.require(XMLStreamConstants.START_ELEMENT, null, "b");
            } catch (XMLStreamException expected) {
                rejected = true;
            }
            System.out.println("requireWrongNameRejected=" + rejected);
        } finally {
            d.close();
        }
    }

    private static void forbiddenDtd() throws XMLStreamException {
        String xml = "<!DOCTYPE a [<!ENTITY x SYSTEM 'file:///private/data'>]><a>&x;</a>";
        XMLStreamReader r = from(xml);
        boolean rejected = false;
        try {
            while (r.hasNext()) {
                int kind = r.next();
                if (kind == XMLStreamConstants.DTD) {
                    throw new XMLStreamException("DOCTYPE forbidden");
                }
            }
        } catch (XMLStreamException expected) {
            rejected = true;
        } finally {
            r.close();
        }
        System.out.println("dtdRejected=" + rejected);
    }

    public static void main(String[] args) throws Exception {
        validTagAndText();
        nextEvents();
        invalidCases();
        forbiddenDtd();
    }
}
~~~

### 8.2. Compile and Run

Save the file with exact name **`StaxCursorRulesDemo.java`**, in its directory and with **JDK 17 or newer**:

~~~bash
javac -encoding UTF-8 --release 17 StaxCursorRulesDemo.java
java StaxCursorRulesDemo
~~~

Both commands also work in Windows PowerShell. No dependencies outside the JDK are needed; StAX belongs to the standard **`java.xml`** module.

### 8.3. Exact Verified Stdout

~~~text
initial=true
root=START:catalog
item=START:item
itemId=7
itemText=Xin chào & Việt Nam
afterText=END:item
emptyStart=START:empty
emptyTextLength=0
emptyEnd=END:empty
rootEnd=END:catalog
endDocument=true
nextEvents=START:a|TEXT:hi|START:b|END:b|TEXT:!|END:a|END_DOCUMENT
hasNextAfterEnd=false
nextTagTextRejected=true
elementTextChildRejected=true
elementTextWrongStateRejected=true
requireMatched=true
requireWrongNameRejected=true
dtdRejected=true
~~~

**Ran and verified all 19 stdout lines on OpenJDK 24.0.2** with `--release 17`. The line **`dtdRejected=true`** reflects the parser-security path on the tested JDK, which does not imply every StAX provider emits the same DTD event under every configuration.

### 8.4. Meaning of Key Lines

- **`initial=true`**: `XMLStreamReader` starts at `START_DOCUMENT`.
- **`root`/`item`**: `nextTag()` skips whitespace and `COMMENT` to reach the next `START_ELEMENT`.
- **`itemId=7`**: attribute retrieved while cursor is at `START_ELEMENT item`.
- **`itemText`**: `getElementText()` combined **Xin**, CDATA **chào**, entity **`&amp;`**, and Vietnamese text.
- **`afterText=END:item`**: required postcondition after `getElementText()` succeeds.
- **`emptyStart`/`emptyEnd`**: XML empty element has both `START`/`END`; text length is 0.
- **`rootEnd=END:catalog`**: `nextTag()` **can return `END_ELEMENT`**, not solely `START`.
- **`endDocument=true`** and **`hasNextAfterEnd=false`**: stops cleanly at end-of-document.
- **`nextEvents=...`**: `next()` does not drop text in mixed-content `<a>hi<b/>!</a>`.
- **`nextTagTextRejected=true`**: non-whitespace text is invalid for `nextTag()`.
- **`elementTextChildRejected=true`**: nested elements are invalid for `getElementText()`.
- **`elementTextWrongStateRejected=true`**: `getElementText()` may only be called at `START_ELEMENT`.
- **`requireMatched=true`**, **`requireWrongNameRejected=true`**: verifies current contract without moving the cursor.
- **`dtdRejected=true`**: XML containing `DOCTYPE`/external entity is rejected in the JDK test.

## 9. Security: Never Use Default StAX for Untrusted XML

XML may contain **DTDs, external entity references, entity expansion**, or oversized structures causing memory exhaustion. StAX does not automatically provide complete protection merely because it is a streaming parser.

For XML from uploads, APIs, partners, or untrusted sources:

1. **Disable DTD support** when business logic does not require it.
2. **Disable external entities**.
3. **Block external DTD access** using `XMLConstants.ACCESS_EXTERNAL_DTD`.
4. Configure an **`XMLResolver` rejecting network/file access**.
5. If the parser emits a **DTD event** when input has `DOCTYPE`, **actively reject it** per policy.
6. Enforce limits on **size, depth, number of elements, attributes, and total text**.
7. Catch **`XMLStreamException`** and never swallow the error to continue parsing the remainder.
8. Do not ignore **`IllegalArgumentException`** if the factory rejects a security property; fail closed or switch to a verified provider.
9. Never assume `getElementText()` is safe on elements with multi-GB text: it still allocates a `String`.
10. Test the configuration against the **actual StAX provider and JDK runtime** your application runs in production.

### 9.1. Factory Pattern

~~~java
XMLInputFactory factory = XMLInputFactory.newFactory();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setXMLResolver((publicId, systemId, base, namespace) -> {
    throw new XMLStreamException("External XML entity blocked");
});
~~~

This is an illustrative snippet using imports from the complete example. **Do not catch and ignore `setProperty` errors** when the provider does not support a required security setting.

Note: `XMLConstants.FEATURE_SECURE_PROCESSING` is commonly used on other JAXP parser/transformer factories, whereas **StAX uses its own external-access restrictions and properties**. Do not blindly copy DOM/SAX configuration and assume StAX is locked down.

### 9.2. Do Not Rely on a Single DTD Event Check Alone

Disabling DTD support and external entities is the foundational defense. Actively rejecting `XMLStreamConstants.DTD` when emitted by the parser is an extra layer. Another provider might **throw an error before emitting DTD**, or report it differently. Test fail-closed behavior for **`DOCTYPE`, internal entities, external files/URLs, and entity expansion** on your exact runtime/provider.

**Never put dangerous XML pointing to real private resources into production tests.** Use dummy paths, sandboxes, and controlled inputs.

## 10. Resource Management

`XMLStreamReader.close()` releases parser-associated resources, yet **does not close the underlying input source** per Javadoc. For file/network streams, the application must own and close both.

### 10.1. Example Handling a UTF-8 File

~~~java
// Illustrative snippet with an application-validated Path inputFile.
try (java.io.Reader input =
        java.nio.file.Files.newBufferedReader(
                inputFile, java.nio.charset.StandardCharsets.UTF_8)) {
    XMLStreamReader reader = secureFactory().createXMLStreamReader(input);
    try {
        while (reader.hasNext()) {
            int event = reader.next();
            if (event == XMLStreamConstants.DTD) {
                throw new XMLStreamException("DOCTYPE forbidden");
            }
            // Process event per schema and safety limits.
        }
    } finally {
        reader.close();
    }
}
~~~

This is an illustrative snippet using the `secureFactory()` helper from the complete example. The input file must come from an authorized source and size; never accept an unchecked client-supplied path arbitrarily.

**In Java 17, `XMLStreamReader` does not implement `AutoCloseable`**, so call `close()` in `finally` as above. The underlying `Reader` is `AutoCloseable`, so use try-with-resources. If `parser.close()` also throws `XMLStreamException` after parsing already failed, use a policy preserving the primary failure and suppressed error rather than masking the main error.

### 10.2. Do Not Retain the Internal Text Array After `next`

`XMLStreamReader.getTextCharacters()` may return a **temporary, read-only internal array**, valid only until the cursor moves to the next event. Never modify that array and never cache a reference across `next()`.

To keep text, **copy** the relevant slice into an application-owned buffer. For huge XML, prefer incremental processing and quotas over accumulating all text.

### 10.3. Do Not Share One `XMLStreamReader` Across Multiple Threads

`XMLStreamReader` holds a **mutable cursor**. If two threads concurrently call `next()`/`nextTag()`/`getElementText()`, they corrupt each other's position and easily trigger invalid-state errors. Each parser scope should have a clear single owner; never assume thread safety unless guaranteed by the provider.

## 11. Common Pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| `nextTag()` throws `XMLStreamException` | XML has non-whitespace text between tags | Use `next()` for mixed content |
| `getElementText()` throws on container | Nested `START_ELEMENT` present | Use only on text-only leaves; advance to children with `nextTag` |
| `getElementText()` throws at `CHARACTERS` | Cursor not at `START_ELEMENT` | Check `getEventType()`/`isStartElement()` |
| Calling `nextTag` and missing `END_ELEMENT` | Assuming `nextTag` only returns `START` | Handle both `START` and `END` |
| Calling `next()` after `END_DOCUMENT` | No events remaining | Check `hasNext()` and manage scope |
| Reading `<empty/>` receives no text event | Empty element needs no `CHARACTERS` | Handle `START`/`END` or `getElementText()` returning `""` |
| Partial text missing | Parser splits text into multiple `CHARACTERS` events | Append/copy all text events in scope |
| `getText()` throws `IllegalStateException` | Called on wrong event | Check current event before getter |
| `getLocalName()` on text event | Text has no element name | Query name only at `START`/`END` |
| `getAttributeValue` at wrong state | Not at `START_ELEMENT` | Read attributes before advancing |
| Misreading namespace | Comparing prefixes instead of URI/local name | Use `require`/`namespaceURI`/`localName` |
| `getElementText()` returns whitespace | XML contains actual whitespace text | Trim only when schema allows |
| XML entity `&amp;` becomes `&` | Parser decodes standard entities | Correct semantics; do not double-escape |
| DTD/external entities processed | Default parser configuration is unsafe | Disable DTD/entities, block external access |
| `parser.close()` leaves file open | `close` does not close underlying source | Close `Reader`/`InputStream` separately |
| Large XML causes heap pressure | Accumulating text with `StringBuilder`/`getElementText` | Stream incrementally with limits |
| Parser fails yet code continues | Swallowing `XMLStreamException` | Stop, return input error, close resources |
| `require` reports mismatch | Event/name/namespace differs from expected | Check schema; do not ignore |
| Tests pass on JDK, fail on another provider | Differences in coalescing/security behavior | Run integration tests on real provider |

### 11.1. Distinguishing Input Errors from API Misuse Errors

- **`XMLStreamException`** can stem from malformed XML, missing closing tags, forbidden DTDs, or calling `nextTag`/`getElementText` violating contract.
- **`IllegalStateException`** typically involves calling a getter in an invalid event state.
- **`NoSuchElementException`** can occur when calling `next()`/`nextTag()` after events are exhausted.
- **`IllegalArgumentException`** can occur if a factory rejects a property value.
- **`IOException`** comes from the underlying `InputStream`/`Reader` when reading files or networks; depending on the parser it may be wrapped in `XMLStreamException`.

Do not turn everything into "XML invalid" when the actual bug is code calling the API in the wrong state. Internal logging should distinguish invalid input from parser misuse or implementation limits.

## 12. Designing Tests for Valid Conditions

| Test | Expected Behavior |
| --- | --- |
| Initial parser | `getEventType() == START_DOCUMENT` |
| `next()` mixed content | Preserves text and child tags |
| `next()` + `hasNext()` | Stops at `END_DOCUMENT` |
| `nextTag()` with whitespace | Skips whitespace to `START`/`END` |
| `nextTag()` with comments and PI | Skips eligible event types |
| `nextTag()` hitting non-whitespace text | `XMLStreamException` |
| `nextTag()` stepping over empty element | `START_ELEMENT` then `END_ELEMENT` |
| `getElementText()` at text-only leaf | Returns text |
| `getElementText()` with CDATA/escaped ampersand | Combines per XML semantics |
| `getElementText()` at empty leaf | Returns empty string |
| `getElementText()` with child element | `XMLStreamException` |
| `getElementText()` at `CHARACTERS` | `XMLStreamException` |
| `require(...)` matching type/name | Does not move cursor |
| `require(...)` mismatching type/name | `XMLStreamException` |
| `getAttributeValue` at `START_ELEMENT` | Returns exact value |
| Vietnamese Unicode | Preserves diacritics and text |
| Namespace URI | Uses expanded name instead of prefix |
| DTD/external entity | Does not read filesystem/network; rejected per policy |
| Parser close | No resource leaks; input stream closed by caller |
| Large XML | Bounded bytes, depth, elements, memory |
| Multiple StAX providers | Security properties and event behavior verified |

The example's concrete tests already verify many items in the table. Complex namespaces, file/network size limits, and provider-specific behaviors require dedicated integration tests.

## 13. Practice Exercises

1. Run the example and explain why `itemText` contains `&` rather than `"&amp;"`.
2. Replace `nextTag()` with `next()` when searching for `item`, observe whitespace/`COMMENT` events, and inspect event types manually.
3. Change `<item>` to `<item><strong>Xin</strong> chào</item>` and explain why `getElementText()` must throw.
4. At `START_ELEMENT item`, call `getElementText()` twice in a row and predict the exception on the second call.
5. Test `<empty/>` and `<empty></empty>`, comparing `START`/`END` events.
6. Test `<item>   </item>`, distinguishing a whitespace `String` from an empty `String`.
7. Remove the comment in `catalog`, add a processing instruction, and verify `nextTag` skips it.
8. Add non-whitespace text between two items and observe `nextTag` throwing `XMLStreamException` at that spot.
9. Add a CDATA section with text and compare `next()` events with `IS_COALESCING` `true`/`false`.
10. Call `getEventType()` before/after `getElementText()` and record the exact states.
11. Use `require` `START_ELEMENT` with a wrong local name to actively flag structural errors.
12. Switch XML to namespace `urn:example`, checking URI/local name and unprefixed attributes.
13. Write a method reading a document with multiple `<item>` elements via `nextTag()`, handling root `END_ELEMENT` properly.
14. Write a mixed-content parser for `<p>Hello <em>world</em>!</p>` using `next()` without dropping text.
15. Use `next()` and a bounded `StringBuilder` to read multi-event text without calling `getElementText()` on huge XML.
16. Simulate XML with `DOCTYPE` and an external entity; verify the factory rejects it without actually reading a secret file.
17. Remove `ACCESS_EXTERNAL_DTD` and explain why production results cannot be trusted based on a single machine alone.
18. Create a UTF-8 file with Vietnamese text; close both `Reader` and `XMLStreamReader` according to ownership.
19. Check `hasNext()` after `END_DOCUMENT`; avoid using exceptions as loop termination.
20. Contrast `XMLStreamException` from malformed XML against `IllegalStateException` from calling a getter improperly.

## 14. Pre-Production Checklist

- [ ] Using `XMLStreamReader` for streaming pull parsing without assuming every API saves RAM.
- [ ] Aware that the cursor starts at `START_DOCUMENT` and `next()` advances one event.
- [ ] Checking `hasNext` before `next`, handling `END_DOCUMENT` within proper scope.
- [ ] Not assuming text is always a single `CHARACTERS` event.
- [ ] Not dropping required `CHARACTERS`/`CDATA` in mixed-content XML.
- [ ] Using `nextTag()` only for element-only content with eligible whitespace/comment/PI.
- [ ] Handling both `START_ELEMENT` and `END_ELEMENT` when using `nextTag`.
- [ ] Calling `getElementText()` only at `START_ELEMENT` of a text-only leaf.
- [ ] Remembering that after `getElementText`, the cursor rests at the matching `END_ELEMENT`.
- [ ] Never calling `getElementText` on a container with nested elements.
- [ ] Never calling `getText`/`getLocalName`/`getAttributeValue` in an invalid event state.
- [ ] Using `require(event, namespaceURI, localName)` when explicit contract verification is needed.
- [ ] Never inferring namespaces from raw prefixes; using URI/local name.
- [ ] Locking down DTD, external entities, and external DTD access for untrusted XML.
- [ ] Failing closed if an `XMLInputFactory` security property is unsupported.
- [ ] Enforcing quotas for XML length, depth, elements, attributes, and handling timeouts/cancellation.
- [ ] Closing both `parser.close()` and the underlying input per ownership.
- [ ] Never caching the `getTextCharacters()` array after advancing the cursor.
- [ ] Never sharing an `XMLStreamReader` across threads without an appropriate contract.
- [ ] Testing Unicode, empty elements, comments, whitespace, mixed text, and nested elements.
- [ ] Testing on the actual StAX provider/runtime, especially security and event behavior.

## Conclusion

**`next()`** reads **one event at a time** and is the most general choice when handling text, comments, or mixed content. **`nextTag()`** is a conditional convenience: it skips only whitespace/comments/processing instructions to find `START_ELEMENT` or `END_ELEMENT`, and **does not skip meaningful text**. **`getElementText()`** is valid only at **`START_ELEMENT` of an element with text-only content**, returns a combined `String`, and **leaves the cursor at the matching `END_ELEMENT`**.

To use StAX effectively, design around **cursor state** rather than tag names alone. At the same time, for untrusted XML, **lock down DTD/external entities, enforce limits, and close resources**. Everything uses currently supported StAX APIs, and the Java 17+ example has been empirically verified.

**Current official documentation:**

- [XMLStreamReader — Java SE 26 (`next`, `nextTag`, `getElementText`, state table)](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html)
- [XMLStreamReader — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html)
- [XMLInputFactory — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html)
- [XMLInputFactory — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html)
- [XMLStreamConstants — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamConstants.html)
- [XMLStreamException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamException.html)
- [XMLConstants — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/XMLConstants.html)
- [JAXP Security Guide — Java SE 17](https://docs.oracle.com/en/java/javase/17/security/java-api-xml-processing-jaxp-security-guide.html)
