# `XMLStreamException` and Error Location Information in StAX

## 1. Objectives

StAX (Streaming API for XML) is Java's event-stream API for reading and writing XML. When XML is structurally invalid, missing a closing tag, using an invalid namespace, or when a parser operation fails, Java may throw **`javax.xml.stream.XMLStreamException`**. Rather than offering just a plain error message string, StAX also provides **`javax.xml.stream.Location`** to retrieve the approximate failure position: line, column, offset, and XML source identifier.

This lesson belongs to **StAX Basics**, focusing on **"`XMLStreamException` and error location information"**. After this lesson, you will:

- Understand that the exception is checked, its constructors, and nested cause.
- Handle `getLocation()` possibly returning `null`, and line/column/offset values possibly being unavailable.
- Distinguish `XMLStreamException.getLocation()`, `XMLStreamReader.getLocation()`, and `XMLEvent.getLocation()`.
- Capture a position snapshot before advancing the cursor with `next()` or `getElementText()`.
- Understand byte offset vs. character offset to avoid slicing strings incorrectly with coordinates.
- Attach business error details to a `Location` while preserving the underlying cause.
- Handle malformed XML, reject DTD/external entities, and close the parser and underlying input with proper ownership.
- Run a Java 17+ program with a real StAX parser and **35/35 checks PASS**.

**Scope:** The `javax.xml.stream` APIs remain current in Java SE 26, module `java.xml`. The example compiles with `javac --release 17` and ran successfully on OpenJDK 24. No external XML libraries are required.

## 2. What Is `XMLStreamException`?

`javax.xml.stream.XMLStreamException` extends `java.lang.Exception`, not `RuntimeException`. It is a **checked exception** used for unexpected processing errors and XML well-formedness errors.

```text
java.lang.Throwable
  └── java.lang.Exception
        └── javax.xml.stream.XMLStreamException
```

In StAX-processing programs, methods that may throw this exception include:

| API | Situation |
| --- | --- |
| `XMLInputFactory.createXMLStreamReader(...)` | Parser initialization from input fails |
| `XMLStreamReader.hasNext()` | Cannot determine next state |
| `XMLStreamReader.next()` | Encountered invalid XML while reading tokens |
| `XMLStreamReader.getElementText()` | Text-only element contains a nested element or hits unexpected EOF |
| `XMLStreamReader.require(...)` | Current event does not match expectations |
| `XMLStreamReader.close()` | Error while releasing parser resources |
| `XMLEventReader.nextEvent()` | Encountered invalid XML while reading events |
| `XMLEventReader.close()` | Error while releasing event reader resources |

Because it is a checked exception, any method calling those APIs must `catch (XMLStreamException ex)` or declare `throws XMLStreamException`.

### 2.1. Common Error Examples

```xml
<!-- Mismatched closing tag -->
<root>
  <item>Xin chào</wrong>
</root>
```

```xml
<!-- Duplicate attribute -->
<root id="1" id="2"/>
```

```xml
<!-- Undeclared prefix -->
<p:root/>
```

```xml
<!-- Premature end of document -->
<root><item>unfinished</item>
```

With a real StAX parser, the examples above can trigger `XMLStreamException` due to non-well-formed XML or invalid namespaces. Not every exception thrown while interacting with XML is of this type: `IllegalStateException`, `IllegalArgumentException`, `IOException`, or business exceptions can occur depending on the specific API.

### 2.2. Constructors

The Java SE 26 Javadoc defines these constructors:

```java
new XMLStreamException();
new XMLStreamException("message");
new XMLStreamException(cause);
new XMLStreamException("message", cause);
new XMLStreamException("message", location);
new XMLStreamException("message", location, cause);
```

These are illustrative calls, not a standalone Java file. `location` has type `javax.xml.stream.Location`; `cause` has type `Throwable`.

Information obtainable from the exception:

- `getMessage()`: error description, though formatting varies by parser.
- `getLocation()`: where the error was detected, **may be `null`**.
- `getNestedException()`: underlying `Throwable`, if any.
- `getCause()`: standard `Throwable` cause.
- `getSuppressed()`: secondary exceptions, such as a failure closing the reader after a primary parse error.

Never extract line/column via regex on `getMessage()`: different parsers, providers, and locales may vary message wording. `Location` is the standard contract.

## 3. Five Fields of `javax.xml.stream.Location`

`Location` is an interface containing:

```java
int getLineNumber();
int getColumnNumber();
int getCharacterOffset();
String getPublicId();
String getSystemId();
```

Per the Java SE 26 Javadoc, **all location information is optional**. Never assume every provider populates all five fields.

| Method | Meaning | When Unavailable |
| --- | --- | --- |
| `getLineNumber()` | Line number near the event/error, usually 1-based | `-1` |
| `getColumnNumber()` | Column number near the event/error | `-1` |
| `getCharacterOffset()` | Byte or character offset into input | `-1` |
| `getPublicId()` | XML public identifier | `null` |
| `getSystemId()` | XML system identifier, typically URI or document source | `null` |

**Note on offset:** Despite the method name `getCharacterOffset()`, the Javadoc states that when the input is a **file/byte stream**, the offset may be counted in **bytes**; when the input is a **character medium/`Reader`**, it is counted in **characters**. XML containing Vietnamese characters, emoji, or entity references can cause these counts to diverge. Never use this offset as a Java `String` index across all input types.

Line/column usually denote **the end of the event or the point where the parser detected the error**, not necessarily the first character that caused it. For a mismatched tag `</wrong>`, the parser might detect the error only upon reading the closing tag. Hence messages should say "near line/column" rather than promising exact character precision across all parsers.

### 3.1. Handling `null` and `-1`

Wrong:

```java
catch (XMLStreamException ex) {
    int line = ex.getLocation().getLineNumber();
    // May throw NullPointerException.
}
```

Right:

```java
catch (XMLStreamException ex) {
    Location loc = ex.getLocation();
    String line = loc != null && loc.getLineNumber() > 0
            ? Integer.toString(loc.getLineNumber())
            : "unknown";
    String column = loc != null && loc.getColumnNumber() > 0
            ? Integer.toString(loc.getColumnNumber())
            : "unknown";
    System.err.println(
            "Invalid XML near line " + line
            + ", column " + column);
}
```

This is a snippet inside a Java method with `javax.xml.stream.*` imports. Do not mistake `-1` for a valid line number; if `Location` is `null` or a field is unknown, display a fallback.

## 4. Distinguishing the Three Location Types in StAX

### 4.1. Location on the Exception

When the parser throws `XMLStreamException`, call `ex.getLocation()` to obtain the **error's** position if supplied by the provider. Check for `null` and `-1` fields. When wrapping the exception at another layer, preserve the cause and location/diagnostics.

### 4.2. Location of the Current Cursor

`XMLStreamReader` starts at `START_DOCUMENT` and advances via `next()`. `reader.getLocation()` returns the `Location` of the **current state**.

**Lifecycle:** The `XMLStreamReader.getLocation()` Javadoc notes this info is valid only **until the next `next()` call**. An implementation may mutate the referenced `Location` object in place. To save position for later use, **copy its fields** before advancing the reader.

Wrong:

```java
Location old = reader.getLocation();
reader.next();
System.out.println(old.getLineNumber()); // Not portable.
```

Right:

```java
Location loc = reader.getLocation();
int line = loc == null ? -1 : loc.getLineNumber();
int column = loc == null ? -1 : loc.getColumnNumber();
String systemId = loc == null ? null : loc.getSystemId();
reader.next();
// line, column, systemId are now a snapshot.
```

### 4.3. Location on `XMLEvent`

`XMLEventReader` returns `XMLEvent` objects. The `XMLEvent.getLocation()` Javadoc states the `Location` is **non-volatile**: the event retains its own position even as the reader continues parsing.

```java
XMLEvent event = eventReader.nextEvent();
Location atEvent = event.getLocation();
// Safe to retain event; its attached location remains stable.
```

This is a snippet with an already-declared `eventReader`. Do not confuse `XMLEvent`'s contract with the cursor's current `Location`.

| API | Position Described | What to Do |
| --- | --- | --- |
| `ex.getLocation()` | Parsing/processing error | Check nullable, display available fields |
| `reader.getLocation()` | Current cursor event | Snapshot before calling `next` |
| `event.getLocation()` | Specific event object | Non-volatile `Location` |
| App snapshot record | Copied values | Safe to store independently of reader |

## 5. Parsing XML Safely and Preserving Errors

For XML from users or external services, the application must defend against XXE, external entity resolution, DTD/entity expansion, and oversized inputs. Merely catching `XMLStreamException` does not make a parser secure.

A current Java 17+ configuration:

```java
static XMLInputFactory secureFactory() {
    XMLInputFactory f = XMLInputFactory.newDefaultFactory();
    f.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
    f.setProperty(XMLInputFactory.SUPPORT_DTD, false);
    f.setProperty(
            XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
            false);
    f.setXMLResolver(
            (publicID, systemID, baseURI, namespace) -> {
                throw new XMLStreamException(
                        "External entities are forbidden");
            });
    return f;
}
```

- Enable namespace-aware parsing.
- Request disabling DTD processing.
- Disable external parsed entities.
- Use a resolver that **rejects** external entity requests.
- If a provider does not support a property, fail closed; never swallow `IllegalArgumentException` and parse with an unsafe configuration.

**Important:** `SUPPORT_DTD=false` does not necessarily force every parser to throw immediately upon seeing `DOCTYPE`. A provider might still emit an `XMLStreamConstants.DTD` event. If policy **forbids `DOCTYPE`**, explicitly reject that event:

```java
if (type == XMLStreamConstants.DTD) {
    throw new XMLStreamException(
            "DOCTYPE is prohibited",
            reader.getLocation());
}
```

This snippet sits inside the loop where `type` comes from `reader.next()`. It turns a security policy violation into an `XMLStreamException` with `Location` if available.

### 5.1. Preserving the Parse Error When `close` Also Fails

`XMLStreamReader.close()` can throw `XMLStreamException`. With a naive `finally { reader.close(); }`, a close exception can mask the original parse failure.

A deliberate pattern:

```java
XMLStreamException primary = null;
try {
    while (reader.hasNext()) {
        reader.next();
    }
} catch (XMLStreamException ex) {
    primary = ex;
    throw ex;
} finally {
    try {
        reader.close();
    } catch (XMLStreamException closeError) {
        if (primary == null) throw closeError;
        primary.addSuppressed(closeError);
    }
}
```

This is a snippet inside a method with a previously created `reader`. If creation itself failed, there is no reader to close; the caller still remains responsible for managing the input source.

**Ownership:** Per the `XMLStreamReader.close()` Javadoc, closing the parser **does not close the underlying `InputStream`/`Reader`**. If you opened an `InputStream` from a file or HTTP body, close it via try-with-resources in the owning layer.

## 6. `getElementText()` Changes Cursor Position

`XMLStreamReader.getElementText()` should be used only when the current event is `START_ELEMENT` and the element has text-only content. On success, the current event becomes the **corresponding `END_ELEMENT`**.

Example:

```java
if ("item".equals(reader.getLocalName())) {
    Location before = reader.getLocation();
    int startLine = before == null ? -1
            : before.getLineNumber();
    String text = reader.getElementText();
    // reader has moved to END_ELEMENT of item.
}
```

Do not assume `getElementText()` reads text while keeping the cursor at the start tag. If the element contains nested child elements, it throws `XMLStreamException` per contract. To handle mixed content, read `START_ELEMENT`, `CHARACTERS`, `CDATA`, and `END_ELEMENT` events sequentially.

This also relates to saving `Location`: if you want to report where `<item>` started, snapshot **before** calling `getElementText()`, not by reading `reader.getLocation()` afterward.

## 7. Constructing `XMLStreamException` with Location and Cause

An XML document can be well-formed yet contain invalid business values, such as a negative quantity. The application can throw an error preserving the current location:

```java
if (quantity < 0) {
    throw new XMLStreamException(
            "Quantity must be non-negative",
            reader.getLocation());
}
```

When an underlying parsing/conversion failure already has a cause:

```java
try {
    int number = Integer.parseInt(rawNumber);
} catch (NumberFormatException cause) {
    throw new XMLStreamException(
            "Invalid integer",
            reader.getLocation(),
            cause);
}
```

These snippets assume `reader`, `quantity`, and `rawNumber` exist in the proper scope. For complex business layers, you can also use a domain-specific exception carrying a position record. You do not need to use `XMLStreamException` for every validation error; just **avoid losing the position and root cause**.

### 7.1. Immutable Snapshot with a Java 17 Record

```java
record Position(
        int line,
        int column,
        int offset,
        String publicId,
        String systemId) {

    static Position copy(Location loc) {
        if (loc == null) {
            return new Position(-1, -1, -1, null, null);
        }
        return new Position(
                loc.getLineNumber(),
                loc.getColumnNumber(),
                loc.getCharacterOffset(),
                loc.getPublicId(),
                loc.getSystemId());
    }
}
```

A snapshot lets you retain position info after the parser advances. **Never** expose `systemId` directly to a UI if it could contain internal file paths or URLs with sensitive info.

## 8. Complete Java 17+ Example: 35 Real StAX Checks

The program `StaxLocationDemo.java` uses the JDK's `XMLInputFactory.newDefaultFactory()`, `XMLStreamReader`, and `XMLEventReader`. It:
- Reads multi-line XML containing Vietnamese text and an emoji.
- Verifies start/end element counts and `getElementText()`.
- Snapshots `Location` at the current event and checks `systemId` when passed.
- Catches mismatched tags, missing closing tags, duplicate attributes, and undeclared prefixes.
- Prohibits `DOCTYPE` and external entities.
- Creates an `XMLStreamException` with a custom `Location` and an `IOException` cause.
- Handles `null` `Location`, `-1` values, and optional IDs.
- Verifies non-volatile `XMLEvent.getLocation()`.
- Preserves parse failures when reader cleanup also fails.

### 8.1. File `StaxLocationDemo.java`

```java
import java.io.IOException;
import java.io.StringReader;
import javax.xml.stream.Location;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLEventReader;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;
import javax.xml.stream.events.XMLEvent;

public final class StaxLocationDemo {
    private static int passed;

    private static void check(String label, boolean ok) {
        if (!ok) throw new AssertionError("FAIL " + label);
        System.out.println("PASS " + label);
        passed++;
    }

    record Position(int line, int column, int offset,
                    String publicId, String systemId) {
        static Position copy(Location loc) {
            if (loc == null) return new Position(
                    -1, -1, -1, null, null);
            return new Position(loc.getLineNumber(),
                    loc.getColumnNumber(),
                    loc.getCharacterOffset(),
                    loc.getPublicId(),
                    loc.getSystemId());
        }

        String safeText() {
            return "line=" + (line > 0 ? line : "?")
                    + ",column=" + (column > 0 ? column : "?")
                    + ",offset=" + (offset >= 0 ? offset : "?");
        }
    }

    record StaticLocation(int line, int column, int offset,
                          String publicId, String systemId)
            implements Location {
        @Override public int getLineNumber() { return line; }
        @Override public int getColumnNumber() { return column; }
        @Override public int getCharacterOffset() { return offset; }
        @Override public String getPublicId() { return publicId; }
        @Override public String getSystemId() { return systemId; }
    }

    record Scan(int starts, int ends, String itemText,
                Position root, Position item) { }

    private static XMLInputFactory secureFactory() {
        XMLInputFactory f = XMLInputFactory.newDefaultFactory();
        f.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
        f.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        f.setProperty(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
                false);
        f.setXMLResolver(
                (publicID, systemID, baseURI, namespace) -> {
                    throw new XMLStreamException(
                            "External entities are forbidden");
                });
        return f;
    }

    static Scan read(String xml, String systemId)
            throws XMLStreamException {

        XMLStreamReader reader =
                secureFactory().createXMLStreamReader(
                        systemId, new StringReader(xml));
        XMLStreamException failure = null;

        try {
            int starts = 0;
            int ends = 0;
            Position root = null;
            Position item = null;
            String itemText = null;

            while (reader.hasNext()) {
                int type = reader.next();

                if (type == XMLStreamConstants.DTD) {
                    throw new XMLStreamException(
                            "DOCTYPE is prohibited",
                            reader.getLocation());
                }

                if (type == XMLStreamConstants.START_ELEMENT) {
                    starts++;
                    if ("root".equals(reader.getLocalName())) {
                        root = Position.copy(reader.getLocation());
                    } else if ("item".equals(
                            reader.getLocalName())) {
                        item = Position.copy(reader.getLocation());
                        itemText = reader.getElementText();
                        ends++; // Reader now at END_ELEMENT.
                    }
                } else if (type == XMLStreamConstants.END_ELEMENT) {
                    ends++;
                }
            }

            return new Scan(starts, ends, itemText, root, item);
        } catch (XMLStreamException ex) {
            failure = ex;
            throw ex;
        } finally {
            try {
                reader.close();
            } catch (XMLStreamException closeFailure) {
                if (failure == null) throw closeFailure;
                failure.addSuppressed(closeFailure);
            }
        }
    }

    static XMLStreamException thrownFrom(String xml) {
        try {
            read(xml, "urn:demo:broken");
        } catch (XMLStreamException failure) {
            return failure;
        }
        throw new AssertionError("Expected XMLStreamException");
    }

    public static void main(String[] args) throws Exception {
        final String good = "<root>\n"
                + "  <item>Xin chào 🌿</item>\n"
                + "</root>";

        Scan ok = read(good, "urn:demo:valid");
        check("starts-count", ok.starts() == 2);
        check("ends-count", ok.ends() == 2);
        check("unicode-item-text",
                ok.itemText().equals("Xin chào 🌿"));
        check("root-location-reported",
                ok.root() != null
                && ok.root().line() == 1
                && ok.root().column() > 0);
        check("item-on-second-line",
                ok.item() != null
                && ok.item().line() == 2);
        check("source-system-id",
                "urn:demo:valid".equals(ok.item().systemId()));
        check("snapshot-independent-root",
                ok.root().line() == 1
                && ok.item().line() == 2);
        check("snapshot-has-position",
                ok.root().safeText().contains("line=1"));

        XMLStreamException malformed = thrownFrom(
                "<root>\n  <item>x</wrong>\n</root>");
        Location problem = malformed.getLocation();
        check("mismatched-tags-throws", malformed != null);
        check("parser-error-has-location", problem != null);
        check("malformed-second-line",
                problem != null
                && problem.getLineNumber() == 2);
        check("malformed-column-available",
                problem != null
                && problem.getColumnNumber() > 0);
        check("error-position-copied",
                Position.copy(problem).line() == 2);
        check("malformed-has-message",
                malformed.getMessage() != null
                && !malformed.getMessage().isBlank());

        XMLStreamException missingEnd = thrownFrom(
                "<root><item>unfinished</item>");
        check("missing-close-throws", missingEnd != null);
        check("missing-close-location",
                missingEnd.getLocation() != null);

        XMLStreamException duplicate = thrownFrom(
                "<root a='1' a='2'/>");
        check("duplicate-attribute-rejected",
                duplicate != null);

        XMLStreamException badPrefix = thrownFrom("<p:root/>");
        check("undeclared-prefix-rejected", badPrefix != null);

        XMLStreamException dtd = thrownFrom(
                "<!DOCTYPE root [<!ENTITY secret SYSTEM "
                + "\"file:///dummy\">]><root>&secret;</root>");
        check("doctype-rejected", dtd != null);
        check("doctype-location",
                dtd.getLocation() != null);

        StaticLocation at = new StaticLocation(
                7, 15, 84, null, "urn:demo:custom");
        IOException rootCause = new IOException("I/O failure");
        XMLStreamException domain = new XMLStreamException(
                "Invalid item value", at, rootCause);

        check("custom-location-preserved",
                domain.getLocation() == at);
        check("custom-line-column",
                domain.getLocation().getLineNumber() == 7
                && domain.getLocation().getColumnNumber() == 15);
        check("custom-offset-preserved",
                domain.getLocation().getCharacterOffset() == 84);
        check("nested-exception",
                domain.getNestedException() == rootCause);
        check("cause-recoverable",
                domain.getCause() == rootCause);
        check("checked-exception",
                domain instanceof Exception);
        check("custom-system-id", "urn:demo:custom".equals(
                domain.getLocation().getSystemId()));

        XMLStreamException noLocation =
                new XMLStreamException("No source location");
        check("location-may-be-null",
                noLocation.getLocation() == null);
        check("unknown-line-fallback",
                Position.copy(null).safeText().contains("line=?"));

        StaticLocation unknown =
                new StaticLocation(-1, -1, -1, null, null);
        check("unknown-values-are-optional",
                Position.copy(unknown).safeText().equals(
                        "line=?,column=?,offset=?"));
        check("public-id-optional",
                unknown.getPublicId() == null);
        check("system-id-optional",
                unknown.getSystemId() == null);

        XMLInputFactory factory = secureFactory();
        XMLEventReader events = factory.createXMLEventReader(
                new StringReader(good));
        XMLEvent savedRoot = null;
        Position eventPosition = null;
        int startEvents = 0;

        try {
            while (events.hasNext()) {
                XMLEvent event = events.nextEvent();
                if (event.isStartElement()) {
                    startEvents++;
                    if (savedRoot == null) {
                        savedRoot = event;
                        eventPosition =
                                Position.copy(event.getLocation());
                    }
                }
            }
        } finally {
            events.close();
        }

        check("event-api-start-elements", startEvents == 2);
        check("event-location-nonvolatile",
                savedRoot != null
                && Position.copy(savedRoot.getLocation())
                        .equals(eventPosition));
        check("event-position-line-one",
                eventPosition != null
                && eventPosition.line() == 1);

        System.out.println("passed=" + passed);
    }
}
```

### 8.2. Compile and Run Commands

```bash
javac --release 17 -encoding UTF-8 StaxLocationDemo.java
java StaxLocationDemo
```

These commands work on Linux/macOS or Windows PowerShell with JDK 17+ on `PATH`. The program needs no database, H2, or external XML libraries.

### 8.3. Exact Stdout on OpenJDK 24

```text
PASS starts-count
PASS ends-count
PASS unicode-item-text
PASS root-location-reported
PASS item-on-second-line
PASS source-system-id
PASS snapshot-independent-root
PASS snapshot-has-position
PASS mismatched-tags-throws
PASS parser-error-has-location
PASS malformed-second-line
PASS malformed-column-available
PASS error-position-copied
PASS malformed-has-message
PASS missing-close-throws
PASS missing-close-location
PASS duplicate-attribute-rejected
PASS undeclared-prefix-rejected
PASS doctype-rejected
PASS doctype-location
PASS custom-location-preserved
PASS custom-line-column
PASS custom-offset-preserved
PASS nested-exception
PASS cause-recoverable
PASS checked-exception
PASS custom-system-id
PASS location-may-be-null
PASS unknown-line-fallback
PASS unknown-values-are-optional
PASS public-id-optional
PASS system-id-optional
PASS event-api-start-elements
PASS event-location-nonvolatile
PASS event-position-line-one
passed=35
```

**35/35 PASS** with `javac --release 17`, executed on OpenJDK 24. The example uses a real StAX parser without faking exceptions by manually throwing in the malformed XML tests (apart from the explicit policy blocking DTD). Still, another provider may report different columns/offsets or omit `Location` for certain errors.

### 8.4. Explaining Result Groups

| Group | Checks | Meaning |
| --- | --- | --- |
| Basic XML parsing | `starts-count`, `ends-count` | Two start elements and two end elements |
| Unicode | `unicode-item-text` | `getElementText` preserves Vietnamese text and emoji |
| Current position | `root-location-reported`, `item-on-second-line` | Line/column reported by the current provider |
| Source identity | `source-system-id` | Passes input URI and reads it back from `Location` |
| Snapshot | `snapshot-independent-root` | Root position is unaffected by reading `item` |
| Malformed tags | `mismatched-tags-throws`, `malformed-second-line` | StAX error includes line near the mistake |
| Other XML errors | `missing-close-throws`, `duplicate-attribute-rejected`, `undeclared-prefix-rejected` | Detects EOF, duplicates, namespaces |
| Security | `doctype-rejected` | DTD is rejected |
| Custom exception | `custom-location-*` | Constructor with custom `Location` |
| Causes | `nested-exception`, `cause-recoverable` | Preserves underlying `IOException` |
| Missing fields | `location-may-be-null`, `unknown-values-are-optional` | Does not fail when position is absent |
| Event API | `event-location-nonvolatile` | Event position stays stable after traversal |

**Do not conclude** "every parser reports malformed XML at line 2, column X." This is output tested on one specific provider/JDK; production code must still handle `null`/`-1` `Location` values and provider differences.

## 9. Integration Code: Handling a Real `InputStream`

For XML from HTTP uploads, files, object storage, or message brokers:
1. Limit **input byte count** before parsing (not only `Content-Length`).
2. Create a securely configured StAX factory.
3. Create the parser from `InputStream` or `Reader`.
4. Read sequentially, enforcing limits on event count, depth, and total text.
5. Catch `XMLStreamException`, extract `Location` if available, and return a domain diagnostic.
6. Close the parser separately, and close the underlying input via the owning scope.
7. Never log raw XML containing secrets; never expose raw `systemId` containing internal paths.

Skeleton example:

```java
import java.io.InputStream;
import javax.xml.stream.*;

static void readUploadedXml(InputStream input)
        throws XMLStreamException {
    XMLInputFactory factory = XMLInputFactory.newDefaultFactory();
    factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
    factory.setProperty(
            XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
            false);
    factory.setXMLResolver((pub, sys, base, ns) -> {
        throw new XMLStreamException("External reference forbidden");
    });

    XMLStreamReader reader = factory.createXMLStreamReader(input);
    XMLStreamException primary = null;

    try {
        while (reader.hasNext()) {
            int kind = reader.next();
            if (kind == XMLStreamConstants.DTD) {
                throw new XMLStreamException(
                        "DOCTYPE forbidden",
                        reader.getLocation());
            }
            // Process bounded events and track depth.
        }
    } catch (XMLStreamException ex) {
        primary = ex;
        throw ex;
    } finally {
        try {
            reader.close();
        } catch (XMLStreamException closeError) {
            if (primary == null) throw closeError;
            primary.addSuppressed(closeError);
        }
    }
}
```

**This is an illustrative method**: byte/event/depth limits must be enforced at the application layer. The caller is responsible for closing `input`, since `XMLStreamReader.close()` does not close the underlying input source. Never pass input from untrusted URLs into a resolver or enable external entities.

When returning an XML error from an HTTP API, return a code like `INVALID_XML`, a line/column if available, and a safe document identifier—never the full stacktrace, raw XML, or private URIs.

## 10. Distinguishing StAX Exceptions from SAX/DOM

| API | Common Exception | How to Get Position |
| --- | --- | --- |
| StAX cursor | `XMLStreamException` | `ex.getLocation()`, `reader.getLocation()` |
| StAX event | `XMLStreamException` | `ex.getLocation()`, `XMLEvent.getLocation()` |
| SAX | `SAXParseException` | `getLineNumber()`, `getColumnNumber()` directly |
| DOM via `DocumentBuilder` | `SAXException` / `SAXParseException` | If `SAXParseException`, read position via SAX |

Never cast `XMLStreamException` to `SAXParseException`. If a service uses multiple XML parsers, normalize them into an **application diagnostic record** instead of trying to invoke the same getters across unrelated exception classes.

StAX excels at sequential event-by-event processing, yet if you collect every event into a list or append all text into a `StringBuilder`, the application can still consume heavy RAM. `Location` is not a memory-protection mechanism.

## 11. Common Mistakes

**1. Not checking for `null` from `getLocation()`.**  
Causes an NPE right inside the error handler. Always provide a fallback.

**2. Printing line `-1` as a valid location.**  
`-1` means no info is available; display "unknown."

**3. Assuming `getCharacterOffset` is always a Java `String` index.**  
It may be a byte offset for `InputStream` or a character offset for `Reader`.

**4. Extracting line/column via regex from `XMLStreamException.getMessage`.**  
Message formatting varies across providers; use `Location`.

**5. Holding a reference to current `reader.getLocation()` across multiple `next()` calls.**  
Current event `Location` is valid only before the next advance. Copy its fields.

**6. Assuming `XMLEvent.getLocation()` also mutates after `nextEvent`.**  
No. The Javadoc specifies `XMLEvent` `Location` is non-volatile.

**7. Forgetting `getElementText()` moves the reader to the matching `END_ELEMENT`.**  
Easily causes off-by-one tag counting or skipped events.

**8. Catching `XMLStreamException` and continuing to process a malformed document.**  
Parser state may no longer be trustworthy; fail fast.

**9. Assuming every parser exception has positive line/column numbers.**  
Information may be missing or reported at a different position.

**10. Hardcoding error column numbers in golden tests across all StAX implementations.**  
Not portable; verify the error occurs and that location is reasonable when provided.

**11. Creating a new exception with only a message, losing the cause.**  
Use constructors taking `Location` and `Throwable` when appropriate.

**12. Not attaching location to business errors while parsing events.**  
Snapshot the current `Location` so users can fix the right field.

**13. Using `catch (Exception)` and treating encoding, I/O, and domain failures all as XML syntax errors.**  
Categorize failures and causes accurately.

**14. Assuming `SUPPORT_DTD=false` always throws on `DOCTYPE`.**  
It may only disable processing; add a `DTD` event check if you want outright rejection.

**15. Leaving external entities enabled or omitting a blocking resolver.**  
XML from untrusted sources can trigger XXE/SSRF/local-file access.

**16. Swallowing security property configuration errors.**  
If a provider does not support a setting, fail closed.

**17. Not bounding size/depth/event count.**  
StAX streaming alone does not prevent every form of resource exhaustion.

**18. Assuming `reader.close()` also closes `FileInputStream`.**  
Javadoc specifies it does not close the underlying source; the caller must close it.

**19. Letting a close failure overwrite a parse failure.**  
Keep the original exception and attach the close failure via `addSuppressed`.

**20. Returning raw `systemId`/stacktraces to the UI.**  
May leak internal paths, internal URLs, or secrets. Redact and use a safe document identifier.

**21. Treating `XMLStreamException` as unchecked.**  
It is a checked exception extending `Exception`.

**22. Thinking StAX `Location` can seek/backtrack inside `XMLStreamReader`.**  
The cursor API is forward-only; `Location` is metadata only.

**23. Comparing `getLineNumber()` against line numbers of a file after normalization/transformation without mapping.**  
The position corresponds to the source fed to the parser, not necessarily the original displayed file.

**24. Testing only valid XML.**  
Also test mismatched tags, missing closing tags, duplicates, undeclared namespaces, and DTD/external cases.

## 12. Self-Check Questions

**1. What is the standard StAX exception class?**  
`javax.xml.stream.XMLStreamException`.

**2. Is it a checked exception?**  
Yes; it extends `Exception`.

**3. How do you get line/column from `XMLStreamException`?**  
Via `Location loc = ex.getLocation()`, checking for `null`, then calling `loc.getLineNumber()`/`getColumnNumber()`.

**4. What if `Location` is `null`?**  
Display unknown position while preserving the exception/cause.

**5. What does `-1` in `Location` mean?**  
The position is not provided.

**6. How does offset differ between `Reader` and `InputStream`?**  
Character sources use character offsets; byte sources may use byte offsets.

**7. Is `XMLStreamReader.getLocation()` stable once the parser calls `next` again?**  
Do not rely on it. Snapshot before calling `next`.

**8. What about `XMLEvent.getLocation()`?**  
Non-volatile, tied to the event.

**9. How do you construct a business error with cause and `Location`?**  
`new XMLStreamException(message, reader.getLocation(), cause)`.

**10. Should you regex-parse the exception message to obtain coordinates?**  
No; use `Location`.

**11. Where does `getElementText()` leave the reader on success?**  
At the matching `END_ELEMENT`.

**12. Why must DTD/external entities be rejected for untrusted XML?**  
To prevent XXE, unintended file/network access, and entity abuse.

**13. Is `SUPPORT_DTD=false` enough to always reject `DOCTYPE`?**  
Not necessarily; check `DTD` events per security policy.

**14. Does `XMLStreamReader.close()` close the underlying `InputStream`?**  
No. The input owner must close it.

**15. Why use `addSuppressed` if `close` also throws?**  
To preserve the primary parse failure while still recording the cleanup failure.

**16. Why doesn't 35 PASS in the fixture guarantee all providers report identical error positions?**  
Because implementations may detect errors at different positions or omit optional `Location` fields.

## 13. Current Official Documentation

- [Java SE 26 — `XMLStreamException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamException.html): constructors, `getLocation`, nested cause, and checked exception.
- [Java SE 26 — `Location`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/Location.html): optional line/column/offset/`publicId`/`systemId`, byte vs. character offset.
- [Java SE 26 — `XMLStreamReader`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html): current cursor, `next`, `getElementText`, `Location` lifecycle, and `close`.
- [Java SE 26 — `XMLInputFactory`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): XML reader factories and DTD/external entity properties.
- [Java SE 26 — `XMLResolver`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLResolver.html): external reference resolution.
- [Java SE 26 — `XMLEventReader`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLEventReader.html): event reader.
- [Java SE 26 — `XMLEvent`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/events/XMLEvent.html): non-volatile event location.
- [Java SE 26 — `XMLStreamConstants`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamConstants.html): `START_ELEMENT`, `END_ELEMENT`, `DTD`, and event types.
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): protecting parsers against XXE and external resources.

**Remember:** When StAX throws `XMLStreamException`, use **`getLocation()`** for line/column/offset info **if available**, without parsing messages or assuming exact identical positions across all parsers. Snapshot `XMLStreamReader` before calling `next()`, preserve causes, reject external entities/DTDs for untrusted XML, and close parser/input with proper ownership.
