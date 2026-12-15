# Hands-On Practice: Processing Large XML with StAX Under Resource Limits

## Introduction and Objectives

When a Java application must process XML containing thousands to millions of elements, building an entire DOM tree or accumulating every record in a `List` can consume large amounts of RAM. **StAX (Streaming API for XML)** lets the application pull XML events sequentially via `XMLStreamReader.next()`, validate the schema, and process one item at a time without retaining the full document.

**However, streaming does not automatically mean completely safe.** Untrusted XML can contain DTDs/external entities, huge text nodes, millions of empty elements, oversized attributes, excessive nesting depth, compressed bombs, and stalled network streams. Therefore, this lesson combines **XXE hardening, an input byte cap, event/record/depth/attribute/text quotas, elapsed time checks, schema validation, resource ownership, and transaction boundaries**.

After studying this lesson, you can:

1. Choose StAX over DOM when data is too large to hold as an in-memory tree.
2. Understand the stream of `START_DOCUMENT`, `START_ELEMENT`, `CHARACTERS`, `CDATA`, `SPACE`, `END_ELEMENT`, `DTD`, `ENTITY_REFERENCE`, and `END_DOCUMENT`.
3. Configure `XMLInputFactory` to block DTDs and external entity resolution per current OWASP and Oracle guidance.
4. Write an `InputStream` wrapper rejecting documents exceeding `maxBytes` before the parser reads further.
5. Enforce `maxRecords`, `maxEvents`, `maxDepth`, `maxAttributes`, `maxAttributeChars`, `maxFieldChars`, `maxTextChars`, and `maxMillis`.
6. Use `getTextCharacters()`, `getTextStart()`, and `getTextLength()` to avoid unbounded string concatenation.
7. Maintain a state machine retaining only one XML item at a time.
8. Validate XML structure, namespaces, field ordering, types, and values before accepting a record.
9. Handle quota errors, `XMLStreamException`, truncated files, I/O errors, and timeouts.
10. Close **both the reader and the underlying stream** on success and failure paths.
11. Run a Java 17+ example generating and importing **10,000 records**, producing 15 deterministic stdout lines.
12. Design real-world ingestion with bounded batching, backpressure, staging, idempotency, and rollback.
13. Recognize an intrinsic caveat: **a StAX provider may buffer a text token before returning an event**, so app-level quotas alone do not guarantee O(1) heap usage.

**Foundation:** `javax.xml.stream` lives in the **`java.xml`** module and remains a standard supported API in Java 17 and Java SE 26. The example was **compiled and run on OpenJDK 24.0.2 with `javac --release 17`**. This lesson uses only current APIs and practices, without relying on default security settings of legacy parsers.

---

## 1. The Large XML Problem and Its Solution

Sample input:

~~~xml
<catalog>
  <item id="1">
    <name>Java</name>
    <amount>12</amount>
  </item>
  <item id="2">
    <name>Java</name>
    <amount>12</amount>
  </item>
</catalog>
~~~

If code reads the whole file:

~~~java
// ANTI-PATTERN for very large XML.
String xml = java.nio.file.Files.readString(path);
java.util.List<String> allItems = new java.util.ArrayList<>();
~~~

application memory grows with document size. With StAX instead:

~~~text
Source InputStream
        │
        ▼
Byte cap, network I/O timeout
        │
        ▼
Hardened XMLInputFactory
        │
        ▼
XMLStreamReader.next()
        │
        ▼
Event counter, depth, attribute checks
        │
        ▼
Bounded text accumulator for one item
        │
        ▼
Validate and process item on END_ELEMENT
        │
        ▼
Clear item state and continue
~~~

At the application layer, item count does not grow a `List` because no `List` exists. Still, the parser maintains its own buffers; for a single giant token, the parser may allocate memory before application quotas execute. **Defense in depth** is mandatory when XML arrives from untrusted clients or partners.

### 1.1. DOM, SAX, and StAX

| Tool | Model | Strengths | Limitations |
| --- | --- | --- | --- |
| DOM | Builds tree | Random access and node editing | Keeps whole tree in memory |
| SAX | Push callbacks | Sequential processing without full tree | Parser drives callback pace |
| StAX | Pull events | App calls `next()` actively, pairs easily with backpressure | Requires custom state machine, still must harden |

No parser automatically defends against every XML DoS vector. DOM is completely fine for small XML; StAX fits large sequential processing; SAX also fits when handlers avoid retaining the full document.

### 1.2. StAX Is a Pull Parser

~~~java
XMLStreamReader reader = factory.createXMLStreamReader(input);
while (reader.hasNext()) {
    int event = reader.next();
    // Handle current event.
}
~~~

On `XMLStreamReader`, an initial event is already positioned upon creation (typically `START_DOCUMENT`). Therefore a general-purpose loop inspects `getEventType()` first and advances with `next()` until `END_DOCUMENT`. Never assume one `next()` call equals one record or one complete text field.

---

## 2. Threat Model: Valid XML Can Still Exhaust Resources

### 2.1. XXE and DTDs

~~~xml
<!DOCTYPE catalog [
  <!ENTITY external SYSTEM "file:///some/local/file">
]>
<catalog>&external;</catalog>
~~~

If a resolver is permitted to fetch entities, it can access local files or network endpoints. XXE enables local file disclosure, SSRF, or resource exhaustion. When DTDs are not required, configuring the factory to **forbid DTD processing** and **forbid external entities** is the right baseline; the resolver also rejects any external reference.

### 2.2. XML with Excessive Elements

A file with millions of `<item>` tags or millions of empty elements burns CPU/time even if `textChars` is near 0. `maxTextChars` alone is insufficient; enforce `maxEvents`, `maxRecords`, input byte caps, and overall runtime budgets.

### 2.3. Deeply Nested XML

~~~xml
<a><b><c><d><e><f>...</f></e></d></c></b></a>
~~~

Excessive depth can bog down parsers or overflow stacks in recursive app logic. This lesson maintains an explicit **depth counter** without building a tree and rejects immediately when `maxDepth` is exceeded.

### 2.4. Oversized Text Tokens and Attributes

A `<name>` holding one million characters consumes heap if a `StringBuilder` appends unboundedly. An `<item>` carrying thousands of attributes exhausts parser resources. Enforce `maxFieldChars`, `maxTextChars`, `maxAttributes`, `maxAttributeChars`, and **provider-specific XML processing limits** where appropriate. The input byte cap acts as the first line of defense before the parser consumes excessive bytes.

### 2.5. Compressed Bombs and Slow Input

A tiny `.gz` file can decompress into massive XML; a slow peer can drip-feed bytes over the network. Enforce quotas on the **decompressed XML stream** alongside compressed byte/ratio limits; configure **network read/response timeouts** outside StAX; and enforce cancellation and concurrency limits. Never trust `Content-Length` blindly.

---

## 3. Quota Matrix

In the example, `Limits` sets these thresholds:

| Quota | Demo Value | Unit | Enforced Where |
| --- | ---: | --- | --- |
| `maxBytes` | 1,000,000 | raw XML bytes | Bounded `InputStream` |
| `maxRecords` | 10,000 | `item` elements | `START_ELEMENT item` |
| `maxEvents` | 120,000 | XML events | Every parse loop iteration |
| `maxTextChars` | 100,000 | UTF-16 chars | Every text event |
| `maxDepth` | 3 | nesting levels | `START_ELEMENT` |
| `maxAttributes` | 1 | attributes/element | `START_ELEMENT` |
| `maxAttributeChars` | 8 | UTF-16 chars/value | Reading attributes |
| `maxFieldChars` | 16 | UTF-16 chars/field | Before append |
| `maxMillis` | 60,000 | milliseconds | After each event |

These are **illustrative thresholds for `<catalog>` XML**, not universal defaults for every service. A complex invoice schema may require more attributes, yet still needs limits sized to SLAs, concurrency, and memory/CPU budgets.

**No single quota replaces the others:**

- `maxBytes` does not cap expanded characters if a parser allows DTD entity expansion.
- `maxTextChars` does not cap millions of empty elements.
- `maxDepth` does not cap attribute counts.
- `maxRecords` does not cap giant text inside a single item.
- `maxMillis` is checked between events and **cannot interrupt a `next()` call blocked** on network I/O.
- `maxFieldChars` is checked before `StringBuilder.append`, yet **the parser may already have buffered the token**.

Under concurrent requests, per-document caps must be paired with **global concurrency and memory budgets**.

### 3.1. Limits and Integer Overflow

Adding `used + current > limit` can overflow when `used` or `current` is huge. Write the check as:

~~~java
if (current > limit - used) {
    throw new LimitExceeded("quota");
}
~~~

This form assumes contracts guarantee `limit >= used` and non-negative values. In production, validate all `Limits` fields are positive before use.

### 3.2. Never Let the Document Request Higher Quotas

Input such as `<catalog maxRecords="999999999">` must never dictate server quotas. Limits must come from **server configuration, authenticated account policies, resource budgets, and schema contracts**.

---

## 4. Configuring `XMLInputFactory` Securely

### 4.1. Built-In Default Provider

~~~java
XMLInputFactory factory = XMLInputFactory.newDefaultFactory();
~~~

`newDefaultFactory()` (available since Java 9) picks the system's **built-in implementation** rather than relying on `newFactory()/newInstance()` provider lookup. That keeps the Java 17+ example reproducible. If you use a different provider in production, verify its hardening properties, behavior, and memory limits separately.

### 4.2. Disabling DTDs and External Entities

~~~java
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(
    XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
~~~

Per OWASP and the Oracle JAXP Security Guide, **both settings** are needed when DTDs are unnecessary. If an implementation rejects a required security property, never catch the error and silently parse unprotected XML: **fail closed**.

### 4.3. `XMLResolver` Rejecting External References

~~~java
factory.setXMLResolver(
    (publicId, systemId, baseURI, namespace) -> {
        throw new XMLStreamException("external resolution forbidden");
    });
~~~

**Never return `null` to signal denial**; returning `null` may fall back to the provider's default resolution.

### 4.4. Verifying Settings Took Effect

~~~java
if (!Boolean.FALSE.equals(
            factory.getProperty(XMLInputFactory.SUPPORT_DTD))
        || !Boolean.FALSE.equals(
            factory.getProperty(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES))) {
    throw new IllegalStateException("required StAX hardening not applied");
}
~~~

Providers can still have bugs or divergent semantics; write **security integration tests** on the actual deployment JVM.

### 4.5. Disabling DTDs Does Not Always Mean Rejecting `DOCTYPE`

OWASP warns that some StAX providers **ignore DTDs** when `SUPPORT_DTD=false` instead of raising an error. In our code, **if a `DTD` event appears, we explicitly reject it**; the negative DTD test passed on JDK 24. However, that **does not prove every implementation/JDK emits a `DTD` event**.

If business policy requires **rejecting every `DOCTYPE`**, verify parser/JDK deny settings explicitly. Modern JDKs offer **`jdk.xml.dtd.support=deny`**, though the Oracle JAXP Guide documents precedence rules: when StAX `SUPPORT_DTD=false` is set, it may take precedence over the system DTD property. Never copy a newer-JDK flag assuming identical behavior on Java 17; test on your exact runtime, provider, and DTD fixtures.

### 4.6. Do Not Copy DOM/SAX `FEATURE_SECURE_PROCESSING` to StAX

`XMLConstants.FEATURE_SECURE_PROCESSING` is not a universal security property supported on StAX `XMLInputFactory` the way it is on DOM/SAX. Use StAX properties, resolvers, JAXP/provider processing limits, and input quotas. If you also run XML Schema validation or XSLT, harden **`SchemaFactory`/`TransformerFactory`** separately.

---

## 5. Event Cursor and Bounded Text Handling

### 5.1. Illustrative Event Sequence

~~~xml
<catalog><item id="1"><name>Java</name><amount>12</amount></item></catalog>
~~~

~~~text
START_DOCUMENT
START_ELEMENT catalog
START_ELEMENT item
START_ELEMENT name
CHARACTERS "Java"
END_ELEMENT name
START_ELEMENT amount
CHARACTERS "12"
END_ELEMENT amount
END_ELEMENT item
END_ELEMENT catalog
END_DOCUMENT
~~~

A parser may split text across **multiple `CHARACTERS` events**, or emit `CDATA` separately. Never assume "one field = one event."

### 5.2. Avoid `getElementText` on Unbounded Fields

~~~java
// ANTI-PATTERN: materializes the full String before checking length.
String note = reader.getElementText();
if (note.length() > maxFieldChars) {
    throw new IllegalArgumentException("too long");
}
~~~

`getElementText()` gathers all text inside a leaf element. It is convenient when leaf sizes are known small, yet risky on untrusted oversized inputs.

Instead:

~~~java
int count = reader.getTextLength();
if (count > maxFieldChars - builder.length()) {
    throw new LimitExceeded("maxFieldChars");
}
builder.append(reader.getTextCharacters(),
        reader.getTextStart(), count);
~~~

`getTextCharacters()` returns a transient array for the **current event**; never mutate it or retain a reference across `next()` calls. Copy for each event **only while quota permits**.

### 5.3. `nextTag` vs `next`

`nextTag()` skips ignorable whitespace/comments/PIs expecting `START_ELEMENT`/`END_ELEMENT`. Encountering non-whitespace text throws `XMLStreamException`. For documents containing text fields or mixed content, calling `next()` and switching on event types is clearer.

### 5.4. Text, CDATA, Entities, and Unicode

- `CHARACTERS`, `CDATA`, and `SPACE` all count toward text quotas.
- `ENTITY_REFERENCE` events are rejected in the demo because custom entity expansion is disallowed.
- Predefined XML entities such as `&amp;` are normal XML; test how your provider chunks decoded text.
- `StringBuilder.length()` and `getTextLength()` measure **UTF-16 code units**, not UTF-8 bytes or Unicode code points. Emojis can take two UTF-16 units.
- Never call `getText()` to accumulate all text across an entire document.
- On a giant single text event, the parser may allocate its own buffer before application checks run; maintain defense in depth.

---

## 6. Designing the State Machine for the Practice Schema

The demo accepts XML shaped like:

~~~xml
<catalog>
  <item id="1">
    <name>Java</name>
    <amount>12</amount>
  </item>
</catalog>
~~~

Contract:

1. Only root `<catalog>` with zero attributes.
2. `<item>` is a direct child of root, with exactly one attribute named `id` whose value is non-blank.
3. `<item>` has two fields in order: `<name>`, then `<amount>`.
4. No unexpected namespaces, no unknown tags.
5. `<name>` is non-blank text within the per-field limit.
6. `<amount>` is a non-negative decimal `int`.
7. No non-whitespace text outside fields.
8. Return success only after reaching `END_DOCUMENT` with the root cleanly closed.

~~~text
START_DOCUMENT: depth=0
<catalog>: depth=1
<item>: depth=2, openedRecords++
<name>: depth=3, reset bounded StringBuilder
CHARACTERS/CDATA: check quota before appending
</name>: capture name
<amount>: depth=3
CHARACTERS/CDATA: check quota before appending
</amount>: capture amountText
</item>: validate, parse int, Math.addExact, records++
</catalog>: depth=0 after END_ELEMENT
END_DOCUMENT: verify rootSeen/rootClosed/depth and return
~~~

**Keep state for the current item only.** Upon `</item>`, the code updates the sum and discards item state. When persisting items to a database, use **transactions or staging**, because a file can fail malformed near the end after earlier items were written.

### 6.1. Never Silently Ignore Unknown Tags

~~~xml
<catalog><unexpected/></catalog>
~~~

The example **rejects** this rather than ignoring it and reporting import success. If business rules allow extension tags, allowlist them explicitly and keep counting all events, depth, and text in the skip-subtree logic.

### 6.2. Namespaces

The demo expects namespace-less XML to stay compact and clear. Real-world XML should validate `QName` (**namespace URI + local name**), not just `getLocalName()`. Prefixes can vary, while the namespace URI identifies the vocabulary.

---

## 7. Complete and Verified Java 17+ Code

**Filename:** `BoundedStaxImport.java`

The program creates a temporary XML file containing 10,000 items, streams it, enforces quotas, runs negative tests, and cleans up the file. It never calls `Files.readAllBytes`, builds no DOM, and holds no `List` of all records.

~~~java
import java.io.ByteArrayInputStream;
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.atomic.AtomicLong;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

public final class BoundedStaxImport {
    record Limits(long maxBytes, long maxRecords, long maxEvents,
                  long maxTextChars, int maxDepth, int maxAttributes,
                  int maxAttributeChars, int maxFieldChars, long maxMillis) {}

    record Result(long records, long textChars, int maxDepthSeen,
                  long inputBytes, long amountSum) {}

    static final class LimitExceeded extends RuntimeException {
        LimitExceeded(String name) { super(name); }
    }

    static final class CountingLimitedInput extends FilterInputStream {
        private final long maximum;
        long bytes;

        CountingLimitedInput(InputStream delegate, long maximum) {
            super(delegate);
            this.maximum = maximum;
            if (maximum <= 0) throw new IllegalArgumentException("maxBytes");
        }

        @Override public int read() throws IOException {
            int next = in.read();
            if (next < 0) return -1;
            if (bytes >= maximum) throw new LimitExceeded("maxBytes");
            bytes++;
            return next;
        }

        @Override public int read(byte[] b, int off, int len)
                throws IOException {
            if (len == 0) return 0;
            long left = maximum - bytes;
            int requested = (int) Math.min((long) len, left + 1);
            int read = in.read(b, off, requested);
            if (read < 0) return -1;
            if (read > left) throw new LimitExceeded("maxBytes");
            bytes += read;
            return read;
        }

        @Override public long skip(long n) throws IOException {
            byte[] scratch = new byte[4096];
            long skipped = 0;
            while (skipped < n) {
                int read = read(scratch, 0,
                        (int) Math.min(scratch.length, n - skipped));
                if (read < 0) break;
                skipped += read;
            }
            return skipped;
        }
        @Override public boolean markSupported() { return false; }
        @Override public synchronized void mark(int readlimit) {}
        @Override public synchronized void reset() throws IOException {
            throw new IOException("mark/reset disabled");
        }
    }

    static XMLInputFactory hardenedFactory() {
        // Since Java 9, default = built-in provider, not provider lookup.
        XMLInputFactory f = XMLInputFactory.newDefaultFactory();
        f.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        f.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        f.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
            throw new XMLStreamException("external resolution forbidden");
        });
        if (!Boolean.FALSE.equals(f.getProperty(XMLInputFactory.SUPPORT_DTD))
                || !Boolean.FALSE.equals(
                        f.getProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES))) {
            throw new IllegalStateException("required StAX hardening not applied");
        }
        return f;
    }

    static Result parse(InputStream ownedInput, Limits limits) throws Exception {
        long begin = System.nanoTime();
        long records = 0;
        long opened = 0;
        long events = 0;
        long textChars = 0;
        long sum = 0;
        int depth = 0;
        int maxDepthSeen = 0;
        String itemId = null;
        String currentField = null;
        String name = null;
        String amountText = null;
        StringBuilder fieldValue = new StringBuilder();
        boolean rootSeen = false, rootClosed = false;
        boolean seenName = false, seenAmount = false;
        try (CountingLimitedInput input =
                    new CountingLimitedInput(ownedInput, limits.maxBytes())) {
            XMLStreamReader r = null;
            try {
                r = hardenedFactory().createXMLStreamReader(input);
                while (true) {
                    if ((System.nanoTime() - begin) / 1_000_000L >
                            limits.maxMillis()) {
                        throw new LimitExceeded("maxMillis");
                    }
                    events++;
                    if (events > limits.maxEvents()) {
                        throw new LimitExceeded("maxEvents");
                    }
                    int event = r.getEventType();
                    switch (event) {
                        case XMLStreamConstants.DTD ->
                            throw new LimitExceeded("noDTD");
                        case XMLStreamConstants.ENTITY_REFERENCE ->
                            throw new LimitExceeded("noEntityReference");
                        case XMLStreamConstants.START_ELEMENT -> {
                            depth++;
                            if (depth > limits.maxDepth()) {
                                throw new LimitExceeded("maxDepth");
                            }
                            maxDepthSeen = Math.max(maxDepthSeen, depth);
                            String ns = r.getNamespaceURI();
                            if (ns != null && !ns.isEmpty()) {
                                throw new LimitExceeded("unexpectedNamespace");
                            }
                            int attrs = r.getAttributeCount();
                            if (attrs > limits.maxAttributes()) {
                                throw new LimitExceeded("maxAttributes");
                            }
                            for (int j = 0; j < attrs; j++) {
                                if (r.getAttributeValue(j).length()
                                        > limits.maxAttributeChars()) {
                                    throw new LimitExceeded("maxAttributeChars");
                                }
                            }
                            String element = r.getLocalName();
                            if (depth == 1) {
                                if (rootSeen || !"catalog".equals(element)) {
                                    throw new LimitExceeded("invalidRoot");
                                }
                                rootSeen = true;
                                if (attrs != 0) throw new LimitExceeded("rootAttributes");
                            } else if (depth == 2) {
                                if (!"item".equals(element) || currentField != null) {
                                    throw new LimitExceeded("invalidItem");
                                }
                                opened++;
                                if (opened > limits.maxRecords()) {
                                    throw new LimitExceeded("maxRecords");
                                }
                                if (attrs != 1 || !"id".equals(r.getAttributeLocalName(0))) {
                                    throw new LimitExceeded("invalidItemId");
                                }
                                itemId = r.getAttributeValue(0);
                                if (itemId.isBlank()) throw new LimitExceeded("blankId");
                                name = null;
                                amountText = null;
                                seenName = false;
                                seenAmount = false;
                            } else if (depth == 3) {
                                if (attrs != 0 || currentField != null) {
                                    throw new LimitExceeded("invalidField");
                                }
                                if ("name".equals(element) && !seenName && !seenAmount) {
                                    currentField = "name";
                                    seenName = true;
                                } else if ("amount".equals(element) && seenName && !seenAmount) {
                                    currentField = "amount";
                                    seenAmount = true;
                                } else {
                                    throw new LimitExceeded("invalidFieldOrder");
                                }
                                fieldValue.setLength(0);
                            } else {
                                throw new LimitExceeded("unexpectedDepth");
                            }
                        }
                        case XMLStreamConstants.CHARACTERS,
                             XMLStreamConstants.CDATA,
                             XMLStreamConstants.SPACE -> {
                            int count = r.getTextLength();
                            if (count > limits.maxTextChars() - textChars) {
                                throw new LimitExceeded("maxTextChars");
                            }
                            textChars += count;
                            if (currentField != null) {
                                if (count > limits.maxFieldChars()
                                        - fieldValue.length()) {
                                    throw new LimitExceeded("maxFieldChars");
                                }
                                fieldValue.append(r.getTextCharacters(),
                                        r.getTextStart(), count);
                            } else if (!r.isWhiteSpace()) {
                                throw new LimitExceeded("textOutsideFields");
                            }
                        }
                        case XMLStreamConstants.END_ELEMENT -> {
                            String element = r.getLocalName();
                            if (depth == 3) {
                                if (!element.equals(currentField)) {
                                    throw new LimitExceeded("invalidEndField");
                                }
                                if ("name".equals(element)) {
                                    name = fieldValue.toString();
                                } else {
                                    amountText = fieldValue.toString();
                                }
                                fieldValue.setLength(0);
                                currentField = null;
                            } else if (depth == 2) {
                                if (!"item".equals(element) || itemId == null
                                        || !seenName || !seenAmount
                                        || name == null || name.isBlank()
                                        || amountText == null) {
                                    throw new LimitExceeded("incompleteItem");
                                }
                                try {
                                    int amount = Integer.parseInt(amountText);
                                    if (amount < 0) throw new NumberFormatException();
                                    sum = Math.addExact(sum, amount);
                                } catch (NumberFormatException | ArithmeticException e) {
                                    throw new LimitExceeded("invalidAmount");
                                }
                                records++;
                                itemId = null;
                            } else if (depth == 1) {
                                if (!"catalog".equals(element)) {
                                    throw new LimitExceeded("invalidEndRoot");
                                }
                                rootClosed = true;
                            }
                            depth--;
                        }
                        default -> {
                            // START_DOCUMENT, END_DOCUMENT, comments and PI.
                        }
                    }
                    if (event == XMLStreamConstants.END_DOCUMENT) break;
                    if (!r.hasNext()) break;
                    r.next();
                }
                if (!rootSeen || !rootClosed || depth != 0) {
                    throw new LimitExceeded("incompleteDocument");
                }
                return new Result(records, textChars, maxDepthSeen, input.bytes, sum);
            } finally {
                if (r != null) r.close();
            }
        }
    }

    static Result parseText(String xml, Limits limits) throws Exception {
        return parse(new ByteArrayInputStream(xml.getBytes(StandardCharsets.UTF_8)),
                limits);
    }

    static boolean hasMarker(Throwable t, String marker) {
        int guard = 0;
        while (t != null && guard++ < 12) {
            if (t instanceof LimitExceeded && marker.equals(t.getMessage())) return true;
            if (t.getMessage() != null && t.getMessage().contains(marker)) return true;
            if (t instanceof XMLStreamException xse && xse.getNestedException() != null
                    && xse.getNestedException() != t.getCause()) {
                if (hasMarker(xse.getNestedException(), marker)) return true;
            }
            t = t.getCause();
        }
        return false;
    }

    static boolean rejects(Path p, Limits limits, String marker) {
        try {
            parse(Files.newInputStream(p), limits);
            return false;
        } catch (Exception | LinkageError ex) {
            return hasMarker(ex, marker);
        }
    }

    static boolean rejectsText(String xml, Limits limits, String marker) {
        try {
            parseText(xml, limits);
            return false;
        } catch (Exception | LinkageError ex) {
            return hasMarker(ex, marker);
        }
    }

    static Limits standard() {
        return new Limits(
                1_000_000L, 10_000L, 120_000L,
                100_000L, 3, 1, 8, 16, 60_000L);
    }

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("stax-items-", ".xml");
        try {
            try (Writer w = Files.newBufferedWriter(file, StandardCharsets.UTF_8)) {
                w.write("<catalog>");
                for (int i = 1; i <= 10_000; i++) {
                    w.write("<item id=\"" + i
                            + "\"><name>Java</name><amount>12</amount></item>");
                }
                w.write("</catalog>");
            }
            Limits limits = standard();
            Result result = parse(Files.newInputStream(file), limits);
            System.out.println("records=" + result.records());
            System.out.println("amountSum=" + result.amountSum());
            System.out.println("textChars=" + result.textChars());
            System.out.println("maxDepth=" + result.maxDepthSeen());
            System.out.println("bytesWithinLimit="
                    + (result.inputBytes() <= limits.maxBytes()));

            System.out.println("recordsLimitRejected=" + rejects(file,
                    new Limits(1_000_000, 100, 120_000, 100_000, 3, 1, 8, 16, 60_000),
                    "maxRecords"));
            System.out.println("depthLimitRejected=" + rejects(file,
                    new Limits(1_000_000, 10_000, 120_000, 100_000, 2, 1, 8, 16, 60_000),
                    "maxDepth"));
            System.out.println("textLimitRejected=" + rejects(file,
                    new Limits(1_000_000, 10_000, 120_000, 100_000, 3, 1, 8, 3, 60_000),
                    "maxFieldChars"));
            System.out.println("byteLimitRejected=" + rejects(file,
                    new Limits(100, 10_000, 120_000, 100_000, 3, 1, 8, 16, 60_000),
                    "maxBytes"));
            System.out.println("eventLimitRejected=" + rejects(file,
                    new Limits(1_000_000, 10_000, 100, 100_000, 3, 1, 8, 16, 60_000),
                    "maxEvents"));
            String tooManyAttributes =
                    "<catalog><item id=\"1\" extra=\"x\"><name>Java</name>" +
                    "<amount>12</amount></item></catalog>";
            System.out.println("attributeLimitRejected=" + rejectsText(
                    tooManyAttributes, limits, "maxAttributes"));
            String unexpected =
                    "<catalog><unexpected/></catalog>";
            System.out.println("unexpectedElementRejected=" + rejectsText(
                    unexpected, limits, "invalidItem"));
            String doctype =
                    "<!DOCTYPE catalog [<!ENTITY external SYSTEM " +
                    "\"file:///definitely-not-an-existing-file\">]>" +
                    "<catalog></catalog>";
            System.out.println("doctypeRejected=" + rejectsText(
                    doctype, limits, "noDTD"));
            String malformed =
                    "<catalog><item id=\"1\"><name>Java</name>" +
                    "<amount>12</amount></catalog>";
            boolean malformedRejected;
            try {
                parseText(malformed, limits);
                malformedRejected = false;
            } catch (XMLStreamException ex) {
                malformedRejected = true;
            }
            System.out.println("malformedRejected=" + malformedRejected);
            System.out.println("boundedMemoryModel=true");
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

### 7.1. Compile and Run

Save with the exact name **`BoundedStaxImport.java`**, using JDK 17+:

~~~bash
javac -encoding UTF-8 --release 17 BoundedStaxImport.java
java BoundedStaxImport
~~~

No database, Maven, or Gradle needed. `XMLInputFactory` resides in **module `java.xml`**; JPMS applications need `requires java.xml` in `module-info.java`.

### 7.2. Exact Stdout

~~~text
records=10000
amountSum=120000
textChars=60000
maxDepth=3
bytesWithinLimit=true
recordsLimitRejected=true
depthLimitRejected=true
textLimitRejected=true
byteLimitRejected=true
eventLimitRejected=true
attributeLimitRejected=true
unexpectedElementRejected=true
doctypeRejected=true
malformedRejected=true
boundedMemoryModel=true
~~~

**Verified in practice:** `javac 24.0.2 --release 17`, OpenJDK 24.0.2, 15 output lines matched verbatim. Temporary XML files and compiled test `.java`/`.class` files were cleaned up. `boundedMemoryModel=true` is only an **illustrative label for the application's bounded-memory model**, **not a heap measurement and not a proof of O(1) memory across every StAX provider**.

---

## 8. Program Analysis

### 8.1. `Limits` and `Result`

`Limits` is a record holding quotas. In production, validate all quotas are positive, guard against overflow, and apply per-tenant/account policies; the demo hardcodes constants.

`Result` retains only five scalar fields: record count, decoded text chars, max depth, bytes read, and total amount. Never retains 10,000 item objects.

### 8.2. `CountingLimitedInput`

In `read(byte[],off,len)`, the wrapper requests at most `remaining + 1` bytes:

~~~java
long left = maximum - bytes;
int requested = (int) Math.min((long) len, left + 1);
int read = in.read(b, off, requested);
if (read > left) throw new LimitExceeded("maxBytes");
bytes += read;
~~~

This catches over-quota inputs before passing huge byte chunks to the parser. `read()` and `skip()` are also guarded. The demo wrapper disables `mark/reset` so re-reading bytes cannot skew the byte counter.

For production, add full **`InputStream` contract tests**, validate `off`/`len`, handle negative `skip`, blocking sources, and cancellation. This is a **teaching example**, not a formally verified general-purpose library.

### 8.3. Quotas Before Processing

In `START_ELEMENT`:

- Increment depth and reject if over max.
- Check namespace.
- Check attribute count and value lengths.
- Validate root/item/field against schema.
- When opening `item`, increment `opened` and reject if over `maxRecords`.
- When opening a field, reset `StringBuilder`.
- Never emit records or call a database until schema and quotas validate.

In `CHARACTERS`/`CDATA`/`SPACE`:

- Increment total decoded text chars after checking quota.
- Append only when inside a valid field.
- Reject non-whitespace text outside fields.

In `END_ELEMENT`:

- Capture `fieldValue` into `name`/`amountText`.
- On closing `item`: validate, `Integer.parseInt`, `Math.addExact`, increment `records`.
- On closing root: mark `rootClosed`.
- Never hold a collection of all items.

### 8.4. `Math.addExact` to Prevent Sum Wrap-Around

~~~java
int amount = Integer.parseInt(amountText);
if (amount < 0) throw new NumberFormatException();
sum = Math.addExact(sum, amount);
~~~

If `amountText` is non-integer or exceeds `int` range, the parser rejects it. If the `long` sum overflows, `Math.addExact` throws and the code maps it to `invalidAmount`. For real money, use minor currency units or `BigDecimal` with explicit precision/scale policies; avoid `double` for monetary values.

### 8.5. Closing Reader and Stream

`XMLStreamReader.close()` **releases XML reader resources without closing the underlying `InputStream`** per the Javadoc. The code wraps `CountingLimitedInput` in try-with-resources around a `try/finally` calling `r.close()`. Under this ownership model, `parse()` **owns and closes the `InputStream`** on both success and failure.

If callers retain stream ownership, design the API explicitly and document the contract. Never leak an open `InputStream` on failure (FD/socket leak).

### 8.6. Deadline Is Cooperative, Not a Hard Timeout

`System.nanoTime()` measures elapsed milliseconds. The code checks the deadline between events; it **cannot interrupt a blocked `next()` or `InputStream.read()`**. Over HTTP or sockets, configure read/response timeouts, cancellation, and job supervision at the transport layer.

### 8.7. Accept Only After Parsing the Entire Document

Results are returned only after reaching `END_DOCUMENT` and verifying root closure with `depth=0`. If XML is malformed near the end, the program does not return a partially successful `Result`.

However, if a production adapter writes each item to a DB immediately, a late error can still leave partial writes. Use **staging tables/transactions published after validation**, or establish an explicit partial-import contract.

---

## 9. Test Results and Meaning

| Case | Result | Interpretation |
| --- | --- | --- |
| Valid 10,000 items | `records=10000` | All records processed |
| Sum | `amountSum=120000` | 10,000 × 12 |
| Text | `textChars=60000` | 4 + 2 chars per item |
| Depth | `maxDepth=3` | `catalog` → `item` → field |
| Bytes | `bytesWithinLimit=true` | Input under 1,000,000 bytes |
| `maxRecords=100` | `recordsLimitRejected=true` | Stopped when opening item 101 |
| `maxDepth=2` | `depthLimitRejected=true` | Field sits at depth 3 |
| `maxFieldChars=3` | `textLimitRejected=true` | `"Java"` has length 4 |
| `maxBytes=100` | `byteLimitRejected=true` | Exceeded input size |
| `maxEvents=100` | `eventLimitRejected=true` | Exceeded event count |
| Item with extra attribute | `attributeLimitRejected=true` | 2 attrs > 1 |
| Unknown tag | `unexpectedElementRejected=true` | Schema violation |
| Input with DTD | `doctypeRejected=true` | Demo/JDK parser blocked DTD |
| Malformed closing tag | `malformedRejected=true` | `XMLStreamException` |

**Test limitations:** Cases ran on JDK 24.0.2 and do not prove identical behavior across every StAX provider. Run real runtime tests with DTD/entity fixtures. `boundedMemoryModel=true` only labels the demo convention, without heap profiling.

### 9.1. Additional Error Paths to Test

In production, add tests for:

1. Field lengths at exact limit 16 and at 17.
2. Byte caps at exact file length and file length + 1.
3. Multiple split whitespace/CDATA events.
4. `&amp;` and standard escaped entities.
5. Negative, non-numeric, and out-of-range `int` amounts.
6. Missing or duplicate root/fields.
7. Empty XML and truncated inputs.
8. Attribute values exceeding max length.
9. Millions of empty tags containing zero text.
10. Long text token memory pressure.
11. Deep nesting and extremely long XML names.
12. Compressed input expansion ratios.
13. Slow network I/O and cancellation.
14. Multiple concurrent imports.
15. Stream closure on exception.

### 9.2. Security Must Be Tested with Controlled Inputs

For XXE, test `file:` and HTTP references **inside an isolated sandbox lacking external access**. Never attack production with uncontrolled payloads. Verify **no external resource is fetched**, no contents leak, and the process does not exhaust resources.

---

## 10. Database Integration and Backpressure

### 10.1. Per-Item Callback

Instead of summing amounts, an importer can invoke:

~~~java
// ILLUSTRATIVE SNIPPET, not part of the runnable file above.
interface ItemConsumer {
    void accept(String id, String name, int amount) throws Exception;
}
~~~

On `</item>`, after validation, call the consumer. Yet if XML fails at the end, earlier side effects persist unless wrapped in transactions or staging.

### 10.2. All-or-Nothing Import Policy

One strategy:

~~~text
Open upload → stream parse → validate → write staging rows
       │
       ▼
END_DOCUMENT + all quotas pass?
       ├── NO → rollback/delete staging, report FAILED
       └── YES → publish staging as committed import
~~~

If staging exceeds DB/memory budgets, write bounded DB batches rather than collecting all items in a `List`. If total volume is too large for a single long transaction, design checkpoints/compensation while documenting that semantics are no longer all-or-nothing.

### 10.3. Backpressure

If the downstream writer slows down, the parser must not enqueue records into an unbounded queue. Options:

- Write bounded batches synchronously.
- Use a **bounded-capacity `BlockingQueue`**.
- Do not call `next()` while the queue is full.
- Define cancellation, timeouts, and shutdown contracts.
- On downstream failure, stop parsing and close both stream and reader.

### 10.4. Duplicate IDs

The demo requires non-blank IDs without **checking duplicate IDs**, because doing so can require state proportional to record count. If unique IDs are required by contract:

- Enforce a unique constraint on the staging table.
- Use a disk-backed index.
- Use a bounded set if `maxRecords` is small enough for your memory budget.
- Define duplicate policy: reject, merge, or last-wins.

Never maintain an unbounded `HashSet` that defeats streaming's memory benefits.

---

## 11. Beyond the Parser: Compressed Files, Encoding, Concurrency

### 11.1. Compressed Bytes vs Decompressed Bytes

When the source is `.gz`:

~~~text
Compressed InputStream
       │
       ▼
Compressed-byte cap (if needed)
       │
       ▼
GZIPInputStream
       │
       ▼
Decoded-XML byte cap
       │
       ▼
XMLStreamReader
~~~

The decoded-XML byte cap must sit **after** the decompressor. For ZIP archives, bound entry counts, total expanded bytes, and compression ratios, and block path traversal when extracting entries.

### 11.2. Charset

`maxBytes` counts bytes on the XML `InputStream` (post-decompression). `maxTextChars` counts decoded UTF-16 chars. One Vietnamese character can span multiple UTF-8 bytes yet one char unit, while an emoji can take two char units. Never treat these two units as interchangeable.

If input carries an XML encoding declaration, StAX handles it per XML rules; never wrap a byte stream in a `Reader` with the wrong charset and trust the XML declaration afterward. If only UTF-8 is permitted, validate encoding policies explicitly.

### 11.3. Network Timeouts

`System.nanoTime()` cannot abort a blocked socket read; configure HTTP client timeouts, cancellation, or a supervisor. For strict memory/CPU isolation of untrusted XML at scale, run parsing inside isolated worker processes/containers with quotas and watchdogs.

### 11.4. Concurrency Budget

Each XML document has its own quotas, yet 100 simultaneous imports still consume large aggregate memory/CPU. Use a bounded worker pool/semaphore and admission control tied to total resource budgets.

---

## 12. Error Handling and Observability

### 12.1. Error Classification

| Category | Example | Desired Response |
| --- | --- | --- |
| XML syntax | Malformed closing tag | Reject document |
| Security | DTD/XXE attempt | Reject and audit |
| Input quota | `maxBytes`/`maxEvents`/`maxRecords` | Quota error code |
| Field quota | `maxFieldChars`/`maxAttributes` | Validation/quota error |
| Business data | Invalid `amount` | Validation error |
| I/O | Connection reset/timeout | Transport failure |
| Resource exhaustion | Heap/CPU budget | Job failed/isolated |
| DB writer | Transaction error | Rollback/recovery |

Never collapse all errors into `malformed XML` and discard root causes. Never catch `Throwable` broadly to swallow `OutOfMemoryError` or severe JVM errors.

### 12.2. `XMLStreamException`

StAX can throw `XMLStreamException` carrying line/column locations. Use that metadata appropriately, yet **never log full XML payloads or raw secrets** or echo them back to clients.

### 12.3. Application Quota Exception

`LimitExceeded` in the example is a **custom exception**, not a standard JDK class. In real systems, emit structured error codes:

~~~text
documentId = ...
reason = MAX_BYTES
configuredLimit = ...
observed = ...
locationLine = ...
retryable = false
~~~

Never log raw XML or PII. Quota violations are typically **non-retryable unless input or policy changes**.

### 12.4. Recommended Metrics

~~~text
xml.import.started_total
xml.import.succeeded_total
xml.import.rejected_total{reason="MAX_BYTES"}
xml.import.failed_total{reason="IO_ERROR"}
xml.import.bytes_total
xml.import.records_total
xml.import.duration_seconds
xml.import.active_jobs
~~~

This is only a suggested schema, not demo output. Keep label cardinality low; never attach unbounded `userId`/`uploadId` tags as metric labels.

---

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reading whole XML via `Files.readString` | Memory scales with file | `InputStream` + StAX |
| Collecting every item into a `List` | Still consumes RAM | Process item and discard |
| Trusting `Content-Length` alone | Can be missing or forged | Count actual bytes read |
| Bounding only compressed bytes | Decompression bomb | Enforce decoded-byte cap |
| Leaving DTD enabled | Entity expansion/XXE | Set `SUPPORT_DTD` false/deny |
| Blocking only external entities | Internal DTD risks | Disable DTD entirely if unneeded |
| Resolver returning `null` to deny | Default resolution may run | Throw `XMLStreamException` |
| Ignoring unsupported security property | Unhardened parser runs | Fail closed |
| Assuming `SUPPORT_DTD=false` always rejects `DOCTYPE` | Provider may ignore | Test deny policy explicitly |
| Using DOM FSP flag for StAX | Wrong API semantics | Use StAX controls |
| Calling `getElementText` on unbounded text | Huge `String` allocated | Chunked bounded reads |
| Holding `getTextCharacters` buffer past `next` | Transient data overwritten | Bounded copy within event |
| Skipping `CDATA`/`SPACE` | Quota bypass | Count all text events |
| Counting only records | Millions of empty tags | Enforce `maxEvents`/`maxDepth` |
| Bounding only fields | Too many attributes | Enforce attribute quotas |
| Ignoring unknown tags | Silent data loss | Schema validation |
| Not checking malformed EOF | Partial data treated as valid | Require `END_DOCUMENT` |
| Not checking namespaces | Confused tag identity | Validate `QName`/URI |
| Checking deadline only between events | Socket read can hang | Transport timeout/cancel |
| Calling `reader.close` without closing input | Resource leak | Try-with-resources on owned `InputStream` |
| Writing to DB before checking quotas | Partial external side effects | Validate/stage first |
| Unbounded downstream queue | Memory grows unboundedly | Bounded queue/backpressure |
| Unbounded concurrent jobs | Aggregate OOM | Admission control |
| Confusing bytes with UTF-16 chars | Incorrect quotas | Track explicit units |
| Treating `boundedMemoryModel` as a heap benchmark | False confidence | Load test and profile peak heap |
| Logging XML on error | Leaks PII/credentials | Safe error codes and redaction |

---

## 14. Practice Exercises

1. Compile and run `BoundedStaxImport.java`; explain all 15 lines of stdout.
2. Lower `maxRecords` to 9,999 and verify the 10,000th item is rejected.
3. Set `maxBytes` to the exact file size and to file size minus one.
4. Create a field `<name>` of 17 UTF-16 chars and confirm `maxFieldChars=16` rejects it.
5. Parse `<name>Ja<![CDATA[va]]></name>` and verify it assembles `"Java"`.
6. Use `Ja&amp;va` and verify XML entity decoding and text quota accounting.
7. Add `maxElementNameChars` and `maxAttributeNameChars` for extended schemas.
8. Test document-wide `maxTextChars` vs per-field `maxFieldChars`.
9. Generate 10,000 empty fields and analyze the event budget.
10. Test negative, non-numeric, and out-of-range `int` amounts.
11. Test an item with duplicate fields, missing `name`, or missing `amount`.
12. Add a namespace URI allowlist and validate `QName`s.
13. Place a mismatched end tag on the final item and verify failure without partial success.
14. Use an `InputStream` that throws `IOException` mid-stream.
15. Verify the source stream closes when parsing fails.
16. Measure actual parser peak heap on a 1 MB long text token.
17. Write a JUnit test checking the byte cap at the exact boundary.
18. Test thousands of attributes to measure provider buffer overhead.
19. Test a DTD with internal/external entities in an isolated sandbox.
20. Test an HTTP `InputStream` with read timeouts and cancellation.
21. Decompress gzip before applying the decoded-byte cap.
22. Design a bounded queue between the parser and a batch DB writer.
23. Use a staging table so results publish only after `END_DOCUMENT`.
24. Enforce unique IDs via a DB unique constraint instead of an in-memory `HashSet`.
25. Add metrics for duration, bytes, records, and `quotaRejectReason`.
26. Run 10 parallel imports gated by a semaphore and measure aggregate heap.
27. Test Vietnamese Unicode and emojis to distinguish bytes, code points, and UTF-16 units.
28. Compare DOM/SAX/StAX on a 10 MB XML file with identical business logic.
29. Swap the `XMLInputFactory` provider and re-run all security regression tests.
30. Write a runbook for investigating sudden spikes in XML quota rejections in production.

---

## 15. Production Deployment Checklist

- [ ] XML schema contract, namespaces, and field types explicitly defined.
- [ ] Large XML never loaded into `String`, `byte[]`, or DOM.
- [ ] `XMLInputFactory` hardened **before** creating `XMLStreamReader`.
- [ ] DTD/external entities disabled when unneeded; resolver rejects external lookups.
- [ ] Security settings never fail silently.
- [ ] `DOCTYPE` rejection policy tested on exact deployment JDK/provider.
- [ ] Decoded XML input byte cap enforced, not just `Content-Length`.
- [ ] Compressed size/ratio caps enforced for gzip/zip inputs.
- [ ] `maxRecords`, `maxEvents`, and `maxDepth` enforced.
- [ ] `maxAttributes` and `maxAttributeChars` enforced.
- [ ] `maxTextChars` and `maxFieldChars` enforced.
- [ ] Text appended only while quota permits.
- [ ] `getElementText` avoided on untrusted unbounded fields.
- [ ] `getTextCharacters` array never retained across events.
- [ ] UTF-16 chars never confused with UTF-8 bytes.
- [ ] Root, items, fields, namespaces, and numeric amounts validated.
- [ ] Unknown tags rejected, or skipped under strict quota if schema permits.
- [ ] Success returned only after reaching `END_DOCUMENT`.
- [ ] External side effects deferred past validation/transaction boundaries.
- [ ] Bounded batching and backpressure implemented.
- [ ] Input/network timeouts enforced alongside cooperative deadlines.
- [ ] Global concurrency budget enforced.
- [ ] Both reader and owned `InputStream` closed on all paths.
- [ ] Logs exclude full XML, secrets, and PII.
- [ ] Quota errors emit safe structured error codes and audits.
- [ ] Parser/JAXP-specific limits configured as needed.
- [ ] Tested against long tokens, deep nesting, many attributes, and entity payloads.
- [ ] Peak memory and GC measured on real deployment runtimes.
- [ ] Never claim streaming alone guarantees O(1) memory.
- [ ] Positive and negative tests executed on target Java version.
- [ ] Only current supported Java APIs and security controls used.

## Conclusion

**StAX processes large XML as an event stream**, eliminating the need to keep an entire XML tree in memory. However, resource protection must be **multi-layered**: disable DTDs and external references, bound input bytes, events, records, depth, attributes, decoded text, and field lengths, and enforce timeouts and stream cleanup. When ingestion produces side effects, combine it with staging, rollback, and backpressure so late document errors never produce partial imports.

The Java 17+ demo **processed 10,000 records**, summed amounts to 120,000, counted 60,000 UTF-16 text chars, and properly rejected quota overruns, invalid structures, DTDs, and malformed XML; **all 15 output lines were verified on OpenJDK 24.0.2**. This forms a solid foundation to extend, rather than replacing parser security and load testing on real infrastructure.

**Current Official Documentation and Guides:**

- [XMLInputFactory — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html)
- [XMLInputFactory — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html)
- [XMLStreamReader — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html)
- [XMLStreamReader — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html)
- [XMLStreamConstants — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamConstants.html)
- [XMLStreamException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamException.html)
- [XMLResolver — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLResolver.html)
- [Oracle JAXP Security Guide — Java SE 26](https://docs.oracle.com/en/java/javase/26/security/java-api-xml-processing-jaxp-security-guide.html)
- [OWASP XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html)
